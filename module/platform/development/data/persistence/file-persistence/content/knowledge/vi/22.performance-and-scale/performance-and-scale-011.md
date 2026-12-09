# Đo hiệu năng trong khi tạo bản chụp, sao lưu và hợp nhất

Snapshot, backup và merge giúp hệ thống lưu trữ tệp phục hồi nhanh, giữ dữ liệu an toàn và kiểm soát số lượng file hoặc log segment. Tuy nhiên, các thao tác này tiêu thụ CPU, RAM, dung lượng I/O và băng thông; chúng cũng có thể tranh chấp khóa với writer và làm tăng độ trễ của request đang chạy. Một snapshot hoàn tất nhanh nhưng khiến writer bị dừng lâu, hoặc một backup đạt throughput cao nhưng làm p99 latency tăng gấp nhiều lần, chưa chắc là thiết kế tốt.

Đo hiệu năng của các thao tác nền cần xem cả thời gian hoàn tất lẫn ảnh hưởng đến workload chính. Với snapshot, cần tách thời gian tạo consistent cut, sao chép/serialize, force và publish. Với backup, cần đo lượng dữ liệu nguồn phải đọc, lượng dữ liệu truyền, nén, checksum và thời gian khôi phục. Với merge, cần đo bytes đọc/ghi, write amplification, mức độ tranh chấp I/O và thời gian dữ liệu nằm trong trạng thái chưa được hợp nhất.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Đo snapshot, backup và merge phải phối hợp với ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, recovery và kiểm thử để tối ưu hiệu năng mà vẫn giữ được durability và tính nhất quán.

Sau bài học, người học có thể:

- Thiết lập baseline cho workload đọc/ghi trước khi bật tác vụ nền.
- Đo thời gian từng giai đoạn của snapshot, backup và merge.
- Phân biệt pause time, total duration, throughput và tail latency.
- Đo lượng dữ liệu logic, byte thực đọc/ghi và write amplification.
- Đánh giá ảnh hưởng của snapshot/backup đến writer và reader.
- So sánh full backup, incremental backup và backup dựa trên snapshot.
- Đo chi phí checksum, compression, encryption và truyền dữ liệu.
- Đánh giá merge theo số segment, dữ liệu trùng, bytes rewrite và mức reclaim.
- Thiết kế benchmark cold/warm cache và concurrency có kiểm soát.
- Dùng Java instrumentation để ghi nhận latency, byte count và lỗi.
- Đặt ngưỡng vận hành dựa trên SLA, RPO, RTO và ngân sách tài nguyên.

## 1. Đo cả tác vụ nền và workload chính

Một snapshot có thể hoàn tất trong 12 giây, nhưng nếu nó giữ write lock trong 8 giây thì request ghi có thể bị chặn trong phần lớn thời gian đó. Một backup có thể truyền 400 MiB/s nhưng làm ổ đĩa bận đến mức request đọc ngẫu nhiên tăng latency. Chỉ đo thời gian tác vụ nền sẽ bỏ qua ảnh hưởng quan trọng nhất.

Mỗi lần chạy nên có hai nhóm số liệu:

**Số liệu tác vụ nền**

- Tổng thời gian và thời gian từng stage.
- Bytes/file/record được đọc, ghi, nén, hash và truyền.
- CPU time, memory peak và temporary disk usage.
- Thời gian chờ lock, thời gian giữ lock.
- Số lần retry, lỗi I/O và thời gian cleanup.

**Số liệu workload chính**

- Request throughput trước, trong và sau tác vụ nền.
- Latency p50, p95, p99 và maximum.
- Tỷ lệ timeout/error.
- Lock wait của request.
- Queue depth hoặc backlog nếu ứng dụng có hàng đợi.
- Độ trễ đọc/ghi bền vững, bao gồm force nếu commit path yêu cầu.

Kết quả cần trả lời hai câu hỏi: tác vụ nền tốn bao nhiêu tài nguyên, và người dùng/consumer chịu ảnh hưởng gì trong lúc nó chạy?

## 2. Thiết lập baseline trước khi đo

Trước khi chạy snapshot, backup hoặc merge, đo cùng workload khi không có tác vụ nền. Baseline là điểm so sánh để tính phần suy giảm do công việc nền.

Ghi nhận:

- Cùng dataset và cùng trạng thái dữ liệu.
- Cùng tỷ lệ đọc/ghi và kích thước record.
- Cùng số thread/process và concurrency.
- Cùng buffer size, cache policy và durability policy.
- Cùng filesystem, mount options, thiết bị và JDK.
- Cùng thời lượng warmup và khoảng đo.

Không so sánh baseline chạy với page cache nóng với lượt backup chạy ngay sau reboot. Nếu trạng thái cache khác nhau, ghi rõ và chạy thêm các trường hợp tương ứng.

Một baseline hữu ích nên bao gồm cả workload bình thường và workload gần giới hạn: tải trung bình, tải cao, burst ghi, đọc ngẫu nhiên và commit có force.

## 3. Các mốc thời gian cần phân biệt

Không gộp toàn bộ thao tác thành một con số duration. Một quy trình snapshot điển hình có thể có:

    request snapshot
       |
       v
    wait for lock/barrier
       |
       v
    capture consistent state
       |
       v
    serialize/copy data
       |
       v
    write temporary files
       |
       v
    force and validate
       |
       v
    publish generation/pointer
       |
       v
    cleanup old artifacts

Đo riêng:

| Metric | Ý nghĩa |
| --- | --- |
| Queue delay | Thời gian chờ tác vụ nền được bắt đầu |
| Lock wait | Thời gian chờ lấy khóa |
| Capture/pause time | Thời gian writer bị chặn hoặc state được đóng băng |
| Copy/serialize time | Thời gian tạo payload snapshot |
| Write time | Thời gian ghi file tạm |
| Force time | Thời gian yêu cầu đồng bộ dữ liệu |
| Validate time | Thời gian kiểm tra checksum/manifest/invariant |
| Publish time | Thời gian công bố generation hoặc pointer |
| Cleanup time | Thời gian dọn file cũ/temp |
| End-to-end duration | Tổng thời gian từ yêu cầu đến khi hoàn tất |

Với snapshot copy-on-write ở tầng filesystem, capture time có thể ngắn nhưng chi phí copy vật lý có thể xuất hiện dần khi dữ liệu nguồn tiếp tục bị ghi. Vì vậy cần theo dõi cả chi phí phát sinh sau thời điểm tạo snapshot.

## 4. Latency, throughput và pause time

Ba chỉ số trả lời các câu hỏi khác nhau:

- **Latency:** một thao tác hoặc một stage mất bao lâu.
- **Throughput:** có bao nhiêu byte/record được xử lý trong một đơn vị thời gian.
- **Pause time:** writer hoặc reader bị dừng/chặn bao lâu do snapshot/backup/merge.

Ví dụ:

    backup throughput = 600 MiB / 20 s = 30 MiB/s
    writer pause       = 120 ms
    end-to-end backup  = 20 s

Trong ví dụ, backup chạy 20 giây nhưng writer chỉ bị chặn 120 ms ở giai đoạn capture. Nếu chỉ báo “snapshot mất 20 giây”, người vận hành có thể hiểu nhầm writer bị pause toàn bộ 20 giây.

Với latency, báo percentile thay vì chỉ average. Một tác vụ merge có thể không làm tăng nhiều latency trung bình nhưng tạo ra những khoảng I/O saturation khiến p99 tăng mạnh.

## 5. Đo lock wait và lock hold

Snapshot thường cần một consistent cut. Một số thiết kế giữ lock để sao chép state; thiết kế khác chỉ giữ lock trong thời gian tạo bản sao bất biến rồi serialize ngoài lock.

Đo ít nhất:

- Thời gian chờ lấy lock.
- Thời gian giữ lock.
- Số writer phải chờ.
- Tổng thời gian request bị block.
- Số lần timeout/retry.

Ví dụ instrumentation:

    long waitStart = System.nanoTime();
    lock.lock();
    long acquiredAt = System.nanoTime();
    try {
        SnapshotInput input = captureImmutableState();
        metrics.recordLockWait(acquiredAt - waitStart);
        metrics.recordLockHold(System.nanoTime() - acquiredAt);
        enqueueSerialization(input);
    } finally {
        lock.unlock();
    }

Đặt mốc thời gian bằng System.nanoTime() vì đây là đồng hồ đơn điệu phù hợp đo duration. Không dùng Instant.now() để trừ hai thời điểm nếu đồng hồ hệ thống có thể được điều chỉnh.

Mẫu trên chỉ đúng nếu captureImmutableState() thực sự tạo bản sao không còn bị writer sửa. Nếu nó chỉ trả tham chiếu đến mutable collection, việc serialize sau khi nhả lock vẫn có thể tạo snapshot không nhất quán.

## 6. Đo kích thước và write amplification

Một tác vụ có thể xử lý ít dữ liệu logic nhưng đọc/ghi nhiều byte vật lý do copy, merge, rewrite, metadata, checksum và compression.

Các đại lượng:

- Logical bytes: kích thước dữ liệu hữu ích theo format.
- Bytes read: tổng byte ứng dụng đọc từ file.
- Bytes written: tổng byte ứng dụng ghi ra file.
- Temporary bytes: dung lượng tạm trong lúc xử lý.
- Physical I/O bytes: byte storage thực tế đọc/ghi nếu hệ điều hành/thiết bị cung cấp số liệu.

Một chỉ số đơn giản:

    writeAmplification = bytesWritten / logicalBytesChanged

Nếu cập nhật logic 100 MiB nhưng merge ghi lại 900 MiB, write amplification là 9x. Cần ghi rõ mẫu số: dữ liệu thay đổi, dữ liệu mới commit hay dữ liệu hữu ích sau compaction. Không so sánh tỷ lệ giữa các hệ thống nếu định nghĩa khác nhau.

Read amplification cũng hữu ích:

    readAmplification = bytesRead / logicalBytesNeeded

Backup incremental có thể giảm bytes cần truyền nhưng vẫn phải scan metadata hoặc đọc nhiều segment để tìm phần thay đổi. Vì vậy đo cả bytes đọc và bytes gửi đi.

## 7. Đo snapshot theo từng chiến lược

Các kiểu snapshot có profile hiệu năng khác nhau:

| Chiến lược | Chi phí chính | Metric cần theo dõi |
| --- | --- | --- |
| Serialize state vào file mới | CPU serialize và bytes ghi | Capture pause, serialize CPU, bytes written, force |
| Copy file sang generation mới | Read/write toàn bộ file | Bytes read/written, copy throughput, temp space |
| Immutable generation + pointer | Tạo generation và publish pointer | Prepare duration, validate, pointer commit latency |
| Filesystem/volume snapshot | Metadata snapshot và copy-on-write sau đó | Snapshot creation time, COW growth, storage reserve |
| Incremental snapshot | Xác định và ghi phần thay đổi | Scan cost, changed bytes, metadata overhead |

Không so sánh chỉ bằng thời gian tạo pointer. Một filesystem snapshot có thể tạo rất nhanh nhưng làm tăng dung lượng copy-on-write trong nhiều giờ tiếp theo. Một logical snapshot có thể mất lâu hơn lúc tạo nhưng chi phí sau đó ổn định và dễ dự đoán.

## 8. Đo capture pause và serialization riêng

Nếu ứng dụng có thể capture một immutable copy dưới lock rồi serialize ngoài lock, cần đo riêng:

1. Lock wait.
2. Lock hold/capture pause.
3. Kích thước bản sao trong RAM.
4. Serialization CPU time.
5. Ghi và force.

Một capture nhanh nhưng tạo bản sao gấp đôi heap có thể gây GC pause hoặc OutOfMemoryError. Theo dõi heap occupancy, allocation rate, GC pause và native memory trong lúc snapshot.

Nếu dùng copy-on-write data structure, đo cả chi phí phát sinh khi writer tiếp tục sửa dữ liệu trong lúc snapshot giữ tham chiếu đến phiên bản cũ. Snapshot lâu có thể khiến nhiều page/segment cũ không được reclaim.

## 9. Đo backup full và incremental

**Full backup** đọc và sao chép toàn bộ dữ liệu thuộc backup set. Nó đơn giản để restore nhưng thường tốn I/O, thời gian và dung lượng.

**Incremental backup** chỉ lưu phần thay đổi kể từ một checkpoint/backup trước. Nó giảm dữ liệu truyền và lưu, nhưng cần xác định chính xác phần thay đổi và phụ thuộc vào chuỗi backup khi restore.

Đo các chỉ số:

- Source bytes scanned.
- Logical bytes selected.
- Bytes compressed.
- Bytes transmitted.
- Bytes stored sau compression/deduplication.
- Hash/checksum CPU time.
- Network throughput và retry.
- Backup duration.
- Restore duration.
- Số dependency trong backup chain.

Tỷ lệ nén:

    compressionRatio = sourceBytes / compressedBytes

Tỷ lệ dedup:

    dedupRatio = uniqueStoredBytes / inputBytes

Định nghĩa cách tính rõ ràng; một hệ thống có thể báo compression ratio lớn hơn 1, còn dedup ratio theo công thức trên thường nhỏ hơn hoặc bằng 1. Không dùng cùng một nhãn “backup ratio” cho hai phép đo.

## 10. Backup consistency và hiệu năng ứng dụng

Backup cần chụp một trạng thái nhất quán. Nếu backup copy từng file khi writer đang thay đổi store, kết quả có thể ghép các phiên bản khác nhau.

Các chiến lược:

- Quiesce writer trong thời gian ngắn, tạo consistent snapshot rồi copy ngoài lock.
- Dùng filesystem/volume snapshot có semantics đã kiểm chứng.
- Dùng immutable generation và backup generation đã publish.
- Dùng WAL/checkpoint để backup online rồi replay phần log cần thiết khi restore.

Đo thời gian writer pause riêng với thời gian copy/transfer. Nếu backup online dựa trên WAL, đo lượng WAL phát sinh trong lúc backup và thời gian cần replay khi restore.

Backup nhanh nhưng tạo log backlog quá lớn có thể làm RTO xấu đi. Vì vậy phải đo cả backup duration và restore/replay duration.

## 11. Đo checksum, compression và encryption

Backup thường thực hiện nhiều stage CPU:

    read -> checksum -> compress -> encrypt -> transfer -> verify

Đo thời gian và throughput của từng stage. Nếu CPU saturation xảy ra ở compression, tăng tốc storage sẽ không giúp nhiều. Nếu encryption hoặc hashing chiếm phần lớn CPU, cần đánh giá thuật toán, buffer size và mức song song.

Không bỏ checksum để cải thiện throughput nếu integrity là yêu cầu. Có thể đo checksum riêng và chọn thuật toán phù hợp với threat model:

- CRC32C phát hiện lỗi ngẫu nhiên với chi phí thấp.
- SHA-256 tạo digest mạnh hơn để xác minh nội dung.
- MAC/chữ ký dùng khi cần xác thực nguồn gốc hoặc chống sửa đổi có chủ đích.

Compression có thể giảm bytes truyền nhưng tăng CPU và latency. Với dữ liệu đã nén hoặc encrypted, nén thêm có thể không đem lại lợi ích. Đo trên dữ liệu đại diện, không chỉ file text dễ nén.

## 12. Đo merge và compaction

Merge kết hợp nhiều file/segment thành một tập dữ liệu mới. Nó có thể:

- Đọc nhiều segment.
- Sắp xếp hoặc hợp nhất record.
- Loại record đã bị thay thế hoặc tombstone.
- Ghi segment mới.
- Cập nhật manifest/pointer.
- Xóa segment cũ sau khi reader không còn dùng.

Merge có thể giảm số file và số lần lookup nhưng tạo write amplification lớn. Đo:

- Số segment đầu vào.
- Tổng bytes và record đầu vào.
- Số record giữ lại/bỏ đi.
- Bytes output.
- CPU time sort/merge.
- Bytes read/written.
- Temporary disk peak.
- Lock wait/hold và publish time.
- Số segment được reclaim.

Nếu merge có thể chạy nền, giới hạn tốc độ đọc/ghi để không chiếm hết I/O của workload chính. Đo latency ứng dụng trong khi merge và sau khi merge hoàn tất.

## 13. Đo mức giảm dữ liệu và hiệu quả merge

Một số tỷ lệ:

    retainedRecordRatio = outputRecords / inputRecords
    spaceReduction      = 1 - outputBytes / inputBytes
    mergeWriteAmp       = bytesWritten / logicalBytesRetained

Các tỷ lệ này chỉ có ý nghĩa khi định nghĩa đầu vào/đầu ra nhất quán. Nếu output được nén còn input không nén, spaceReduction phản ánh cả compression chứ không chỉ merge.

Đo thêm số record stale/tombstone bị loại bỏ và số byte index được xây dựng lại. Merge có thể làm output nhỏ hơn nhưng tốn rất nhiều CPU và I/O; quyết định chạy cần dựa trên lợi ích truy vấn so với chi phí merge.

## 14. Merge có thể ảnh hưởng đến reader đang hoạt động

Với immutable segment, reader có thể tiếp tục dùng segment cũ trong khi merge tạo segment mới. Sau khi manifest mới được publish, reader mới dùng generation mới; reader cũ vẫn cần segment cũ cho đến khi hoàn tất.

Đo:

- Thời gian publish manifest mới.
- Số reader đang pin generation cũ.
- Thời gian segment cũ được giữ sau publish.
- Dung lượng overlap giữa generation cũ và mới.
- Thời gian cleanup.

Nếu reader pin lâu, disk usage có thể tăng dù merge đã hoàn tất. Đừng xem thời gian publish là thời gian giải phóng dung lượng. Theo dõi cả reclaim lag.

## 15. Ảnh hưởng của cache đến phép đo snapshot/backup/merge

Snapshot/backup/merge có thể làm nóng hoặc đẩy dữ liệu khỏi page cache:

- Backup scan toàn bộ file có thể đưa nhiều trang vào page cache.
- Merge đọc nhiều segment có thể làm evict working set của ứng dụng.
- Snapshot copy có thể tạo thêm I/O và tăng cache pressure.
- Checksum scan đọc lại file có thể làm lượt đọc sau nhanh hơn do cache.

Một benchmark sau khi chạy backup có thể cho thấy read latency giảm vì cache nóng, hoặc tăng vì working set ứng dụng đã bị evict. Cần ghi cache state trước/sau và đo workload chính độc lập.

Nếu OS cung cấp công cụ quan sát page fault, cache hit/miss hoặc memory pressure, thu thập chúng cùng benchmark. Không suy ra page cache nóng chỉ từ việc process đã chạy lâu.

## 16. Kiểm soát concurrency và I/O budget

Tăng số worker backup hoặc merge có thể tăng throughput đến một điểm, sau đó làm giảm hiệu năng tổng:

- Storage queue bị bão hòa.
- Random I/O tăng.
- CPU bị chiếm bởi checksum/compression.
- Memory pressure và GC tăng.
- Lock contention tăng.
- Request foreground bị chậm.

Đo theo concurrency level, ví dụ 1, 2, 4, 8 worker. Mỗi mức cần cùng dataset và workload foreground. Tìm điểm throughput nền tăng ít nhưng p99 latency foreground bắt đầu tăng mạnh.

Có thể giới hạn tác vụ nền theo:

- Số worker đồng thời.
- Bytes/s đọc và ghi.
- CPU budget.
- Thời gian chạy trong giờ cao điểm.
- Disk free space reserve.
- Lock acquisition timeout.

Backpressure tốt giúp workload nền tiến triển ổn định mà không làm hệ thống chính mất khả năng phục vụ.

## 17. Đo ảnh hưởng đến RPO và RTO

Hiệu năng backup và snapshot có liên hệ với mục tiêu phục hồi:

- RPO: lượng dữ liệu tối đa có thể mất theo thời gian hoặc checkpoint.
- RTO: thời gian mục tiêu để khôi phục dịch vụ.

Đo:

- Tuổi của backup mới nhất.
- Khoảng cách giữa checkpoint và log tail.
- Kích thước WAL cần replay.
- Thời gian restore snapshot.
- Thời gian replay log.
- Thời gian validate và cutover.

Backup nhanh nhưng chỉ chạy mỗi tuần có thể không đáp ứng RPO. Snapshot thường xuyên nhưng restore/replay quá lâu có thể không đáp ứng RTO. Không tối ưu riêng duration của một tác vụ mà bỏ qua mục tiêu phục hồi tổng thể.

## 18. Thiết kế workload benchmark đại diện

Một bộ benchmark nên có:

| Workload | Mục đích |
| --- | --- |
| Snapshot khi idle | Đo chi phí nền tối thiểu |
| Snapshot khi ghi cao | Đo lock/pause và copy-on-write |
| Full backup khi đọc cao | Đo tranh chấp read I/O |
| Incremental backup sau burst ghi | Đo scan và changed-byte detection |
| Merge nhiều segment nhỏ | Đo metadata và số file |
| Merge vài segment lớn | Đo throughput tuần tự và memory |
| Backup + merge đồng thời | Đo contention tổng hợp |
| Restore + replay | Đo RTO thực tế |
| Cold-cache | Đo storage path khi cache ít hỗ trợ |
| Warm-cache | Đo vận hành khi dữ liệu thường dùng đã cache |

Dataset cần có phân bố record, tỷ lệ update/delete, mức trùng lặp, kích thước file và số segment giống production. File toàn số 0 hoặc dữ liệu lặp có thể nén/deduplicate bất thường và làm kết quả thiếu đại diện.

## 19. Đo cold-cache và warm-cache đúng cách

Cold-cache không đồng nghĩa với process mới hoặc FileChannel mới. OS page cache có thể vẫn chứa dữ liệu từ lần chạy trước.

Để benchmark:

- Warm-cache: đọc trước dataset theo cùng access pattern rồi chạy phép đo.
- Cold/low-cache: dùng môi trường cô lập, dataset lớn hơn cache hữu dụng hoặc quy trình reset cache được kiểm soát trên máy thử nghiệm.
- Không xóa page cache trên production chỉ để tạo một lượt benchmark.
- Ghi rõ trạng thái cache không kiểm soát nếu không thể xác minh.

Với backup incremental, warm-cache có thể làm metadata scan nhanh hơn nhưng không nhất thiết giảm bytes phải truyền. Đo riêng scan time, data transfer và storage writes.

## 20. Java instrumentation: đo stage duration

Dùng System.nanoTime() cho duration:

    static long timedNanos(Runnable action) {
        long start = System.nanoTime();
        action.run();
        return System.nanoTime() - start;
    }

Trong code production, nên ghi stage name, operation ID, outcome và exception; không chỉ trả một số duration. Với checked exception, dùng functional interface riêng:

    @FunctionalInterface
    interface IoAction {
        void run() throws IOException;
    }

    static long timedIo(IoAction action) throws IOException {
        long start = System.nanoTime();
        try {
            action.run();
            return System.nanoTime() - start;
        } catch (IOException e) {
            metrics.recordFailure();
            throw e;
        }
    }

Ví dụ là khung instrumentation. Metrics implementation cần thread-safe và không nên tạo quá nhiều allocation trên hot path.

## 21. Java instrumentation: đếm byte và record

Có thể dùng LongAdder cho bộ đếm được cập nhật đồng thời:

    final class TransferMetrics {
        final LongAdder bytesRead = new LongAdder();
        final LongAdder bytesWritten = new LongAdder();
        final LongAdder recordsRead = new LongAdder();
        final LongAdder recordsWritten = new LongAdder();

        void onRead(long bytes, long records) {
            bytesRead.add(bytes);
            recordsRead.add(records);
        }

        void onWrite(long bytes, long records) {
            bytesWritten.add(bytes);
            recordsWritten.add(records);
        }
    }

LongAdder phù hợp cho thống kê nhiều writer nhưng snapshot sum() không phải một transaction nhất quán giữa nhiều counter. Nếu cần một bộ số liệu atomic cho một transaction cụ thể, gom số liệu trong context cục bộ rồi publish một event hoàn chỉnh.

Không chỉ đếm bytes logical. Nếu cần write amplification, phải lấy số byte thực tế đã ghi vào file tạm/segment, gồm header và metadata theo định nghĩa metric.

## 22. Đo latency distribution

Average có thể che giấu một số lần force hoặc lock wait rất chậm. Dùng histogram hoặc metrics library hỗ trợ percentile:

- p50: mức điển hình.
- p95: tail phổ biến.
- p99: tail cao.
- max: sự kiện chậm nhất trong cửa sổ đo.

Không tự tính percentile bằng cách lưu mọi request duration trong một list vô hạn. Dùng histogram có giới hạn hoặc reservoir sampling với semantics đã hiểu.

Tách histogram cho:

- Snapshot capture pause.
- Snapshot total duration.
- Backup total duration.
- Merge total duration.
- Force latency.
- Lock wait/hold.
- Foreground request latency khi tác vụ nền chạy.

Không gộp mọi loại operation vào một histogram duy nhất vì phân bố và mục tiêu khác nhau.

## 23. Ví dụ Java: đo một pipeline snapshot

Một pipeline có thể ghi duration từng stage:

    SnapshotInput input;
    long captureStart = System.nanoTime();
    input = captureConsistentState();
    metrics.recordCaptureNanos(System.nanoTime() - captureStart);

    long serializeStart = System.nanoTime();
    byte[] payload = serialize(input);
    metrics.recordSerializeNanos(System.nanoTime() - serializeStart);

    long writeStart = System.nanoTime();
    writeTempFile(payload);
    metrics.recordWriteNanos(System.nanoTime() - writeStart);

    long forceStart = System.nanoTime();
    forceTempFile();
    metrics.recordForceNanos(System.nanoTime() - forceStart);

    long validateStart = System.nanoTime();
    validateTempFile();
    metrics.recordValidateNanos(System.nanoTime() - validateStart);

    long publishStart = System.nanoTime();
    publishSnapshotPointer();
    metrics.recordPublishNanos(System.nanoTime() - publishStart);

Đây là minh họa cách đặt mốc. Code production cần try/finally hoặc event wrapper để vẫn ghi nhận duration và outcome khi stage ném exception. Không giữ một lock dài chỉ để gom số liệu; record metric sau khi nhả lock nếu điều đó không làm mất thông tin cần thiết.

## 24. Đo backup restore, không chỉ backup write

Backup chỉ hữu ích khi restore được. Một lần backup có thể ghi rất nhanh nhưng tạo ra chain nhiều incremental phụ thuộc lẫn nhau, làm restore chậm và dễ lỗi.

Đo:

- Backup creation duration.
- Restore duration từ thiết bị lưu backup.
- Số file/object phải mở.
- Bytes đọc từ backup.
- Số incremental phải áp dụng.
- WAL/log replay duration.
- Integrity verification duration.
- Thời gian cutover và mở writer.

Thử restore định kỳ trên môi trường cô lập. Không dùng một lần backup thành công làm bằng chứng rằng recovery sẽ đạt RTO.

## 25. Đo temporary disk usage và dung lượng dự phòng

Snapshot/merge thường cần giữ cả dữ liệu cũ và mới trước khi publish hoặc cleanup. Peak disk usage có thể cao hơn nhiều so với kích thước cuối cùng.

Đo:

- Kích thước generation mới.
- Dung lượng staging/temp.
- Dung lượng generation cũ còn được reader pin.
- Backup staging và retry artifacts.
- Free space thấp nhất trong suốt operation.
- Số lần cleanup thất bại.

Không chỉ kiểm tra free space lúc bắt đầu. Nếu nhiều tác vụ chạy đồng thời, chúng có thể cùng tiêu thụ reserve. Đặt quota/concurrency limit và dừng prepare trước khi filesystem hết dung lượng.

## 26. Kiểm soát sai lệch benchmark

Các yếu tố dễ làm kết quả sai:

- JIT warmup và class loading.
- GC pause hoặc allocation burst.
- Antivirus/indexer và backup agent khác.
- Page cache nóng/lạnh khác nhau.
- Dataset không đại diện hoặc dễ nén bất thường.
- Storage device có background garbage collection.
- Network congestion với remote backup.
- Tác vụ nền khác chạy cùng thời điểm.
- Chỉ đo một lần hoặc bỏ các outlier không giải thích.

Ghi cấu hình máy, JDK, filesystem, mount options, storage device, cache state, dataset size, worker count và workload foreground. Chạy nhiều lần, báo median và percentile. Nếu một lượt bất thường, ghi lại thay vì âm thầm xóa kết quả.

## 27. Đọc kết quả và tìm nút thắt

| Dấu hiệu | Khả năng cần kiểm tra |
| --- | --- |
| Capture pause cao, copy time thấp | Lock scope quá rộng hoặc snapshot capture sao chép nhiều state dưới lock |
| Serialize CPU cao | Format/serializer, object allocation, compression |
| Write time cao, force thấp | Storage throughput hoặc write amplification |
| Force latency cao | Flush/writeback, storage device hoặc remote filesystem |
| Backup scan cao, bytes transfer thấp | Metadata traversal, checksum hoặc changed-file detection |
| Transfer cao nhưng CPU cao | Compression/encryption/checksum |
| Merge read/write cao | Write amplification, segment overlap hoặc compaction policy |
| Foreground p99 tăng khi merge | I/O saturation, queue depth hoặc lock contention |
| Disk peak cao | Generation overlap, temp files hoặc reader pin lâu |
| Restore chậm | Backup chain dài, nhiều file nhỏ hoặc replay backlog |

Đây là giả thuyết để điều tra, không phải kết luận chỉ từ một metric. Đối chiếu CPU, I/O, lock và application metrics trước khi thay đổi thuật toán.

## 28. Ngưỡng vận hành và lịch chạy

Chọn ngưỡng theo SLA và ngân sách tài nguyên:

- Capture pause tối đa.
- p99 request latency tối đa khi tác vụ nền chạy.
- I/O bandwidth dành cho backup/merge.
- CPU budget cho checksum/compression.
- Free disk reserve tối thiểu.
- WAL backlog tối đa.
- Thời gian restore tối đa.
- Tuổi backup/checkpoint tối đa theo RPO.

Có thể giảm concurrency hoặc tạm dừng merge khi foreground latency vượt ngưỡng. Có thể trì hoãn backup không khẩn cấp khi storage gần đầy, nhưng cần bảo đảm vẫn đáp ứng RPO. Mọi policy pause/resume cần có metric và log để operator hiểu vì sao tác vụ chưa chạy.

## 29. Ma trận kiểm thử hiệu năng và tính đúng đắn

| Kịch bản | Metric chính | Điều kiện đúng đắn |
| --- | --- | --- |
| Snapshot khi writer idle | Total/capture/force | Snapshot có checksum và applied position hợp lệ |
| Snapshot khi write load cao | Pause, lock wait, p99 | Không mất record; reader thấy generation nhất quán |
| Full backup | Read/write/transfer bytes | Restore được và hash khớp |
| Incremental backup | Scan time, changed bytes | Chain đủ và replay đúng |
| Merge nhiều segment | Write amplification, temp peak | Không bỏ record còn hiệu lực |
| Merge khi reader pin cũ | Reclaim lag, disk peak | Reader cũ hoàn tất trước cleanup |
| Backup và merge đồng thời | I/O contention, foreground p99 | Không vượt disk reserve hoặc timeout |
| Force chậm | Force latency, queue | Commit chỉ được báo sau durability point |
| Crash trong publish | Recovery time | Pointer cũ hoặc mới hợp lệ, không trạng thái pha trộn |
| Restore + replay | RTO, log bytes | State và invariant khớp kỳ vọng |

Benchmark chỉ có giá trị nếu mỗi lần chạy xác minh output. Tác vụ nền chạy nhanh nhưng làm mất record hoặc tạo snapshot không nhất quán là một kết quả thất bại.

## 30. Checklist đo snapshot, backup và merge

- [ ] Đo baseline workload chính trước khi bật tác vụ nền.
- [ ] Ghi rõ dataset, access pattern, JDK, OS và filesystem.
- [ ] Tách queue delay, lock wait, capture pause và total duration.
- [ ] Đo serialize/copy, write, force, validate, publish và cleanup.
- [ ] Đếm logical bytes, bytes read/written và temporary bytes.
- [ ] Tính read/write amplification với định nghĩa rõ ràng.
- [ ] Đo CPU, memory peak, GC, page faults và I/O.
- [ ] Đo foreground throughput và p95/p99 trong lúc tác vụ chạy.
- [ ] So sánh full và incremental backup.
- [ ] Đo checksum, compression, encryption và network riêng.
- [ ] Đo merge theo input/output records, segments và reclaim lag.
- [ ] Đo restore và WAL replay để xác minh RTO.
- [ ] Thử cold-cache, warm-cache và trạng thái cache không kiểm soát.
- [ ] Thử nhiều mức concurrency và backpressure.
- [ ] Theo dõi temporary disk peak và free-space reserve.
- [ ] Fault-inject ở các điểm force/publish/cleanup.
- [ ] Xác minh checksum, checkpoint và invariant sau mỗi lần chạy.

Đo hiệu năng snapshot, backup và merge cần kết hợp thời gian tác vụ nền với ảnh hưởng lên workload chính. Khi tách stage latency, pause, lock contention, bytes read/write, write amplification, cache state và restore duration, đội phát triển có thể xác định nút thắt thực sự và điều chỉnh concurrency hoặc chiến lược lưu trữ. Mọi cải thiện throughput phải được đánh giá cùng checksum, commit point, durability, RPO và RTO để hệ thống vẫn bảo vệ dữ liệu khi xảy ra sự cố.
