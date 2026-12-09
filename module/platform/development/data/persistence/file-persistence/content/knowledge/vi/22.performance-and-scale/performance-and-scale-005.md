# Gom nhiều yêu cầu ghi để giảm chi phí đồng bộ

Trong kho lưu trữ dạng tệp, mỗi lần gọi force() hoặc thao tác đồng bộ tương đương có thể tạo ra chi phí đáng kể: ứng dụng phải chờ filesystem và thiết bị lưu trữ hoàn tất công việc trước khi tiếp tục. Nếu mỗi record đều ghi rồi force riêng, chi phí đồng bộ có thể lớn hơn chi phí serialize và ghi payload, đặc biệt khi record nhỏ nhưng tần suất ghi cao.

Gom nhiều yêu cầu ghi (write batching) và group commit giúp nhiều request dùng chung một lần ghi hoặc một lần đồng bộ. Thay vì force sau từng record, writer thu thập một nhóm record, ghi theo thứ tự, ghi ranh giới commit rồi force một lần. Khi force thành công, ứng dụng mới xác nhận các request trong nhóm đã đạt durability level đã cam kết.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, batching phải phối hợp với append-only log, record framing, sequence, checksum, khóa liên tiến trình, backpressure và crash recovery. Mục tiêu là tăng throughput mà vẫn giữ thứ tự, ranh giới transaction và ngữ nghĩa xác nhận dữ liệu rõ ràng.

## 1. Chi phí của việc force sau từng record

Một writer đơn giản có thể làm như sau:

~~~text
Request A -> encode -> write -> force -> ACK A
Request B -> encode -> write -> force -> ACK B
Request C -> encode -> write -> force -> ACK C
~~~

Mỗi request phải chờ một vòng đồng bộ riêng. Với workload nhiều record nhỏ, writer liên tục trả chi phí chờ thiết bị thay vì tận dụng khả năng ghi liên tục.

Một mô hình gần đúng để suy nghĩ về throughput:

~~~text
Throughput tối đa do sync giới hạn
    ≈ số record trong mỗi group commit / thời gian một lần sync
~~~

Đây chỉ là mô hình trực giác. Throughput thực tế còn phụ thuộc thời gian serialize, lượng byte, filesystem, cache, thiết bị, contention, queueing và thời gian force. Batching không làm cho thiết bị nhanh hơn; nó phân bổ chi phí đồng bộ cho nhiều request.

## 2. Phân biệt write batching và group commit

Hai kỹ thuật thường được dùng cùng nhau nhưng giải quyết hai chi phí khác nhau:

| Kỹ thuật | Việc được gom | Lợi ích chính |
|---|---|---|
| Write batching/coalescing | Nhiều frame thành một buffer lớn hoặc ít lần ghi hơn | Giảm số lần gọi write và chi phí xử lý từng record |
| Group commit | Nhiều giao dịch dùng chung một lần force | Giảm số lần chờ đồng bộ storage |

Có thể coalesce byte nhưng vẫn force sau mỗi request; khi đó giảm write-call nhưng chưa giảm số lần sync. Ngược lại, có thể ghi nhiều buffer liên tiếp rồi force một lần; khi đó đã group commit dù số lần write vẫn nhiều.

Một thiết kế tốt thường giới hạn batch theo cả số record và tổng byte, sau đó dùng một lần force cho nhóm đã được commit.

## 3. Luồng group commit

Một kiến trúc phổ biến có nhiều producer và một writer tuần tự:

~~~text
Producer A ----\
Producer B -----+--> Bounded queue --> Single writer
Producer C ----/                         |
                                         v
                                  Collect a batch
                                         |
                                         v
                                Encode framed records
                                         |
                                         v
                                  Append commit data
                                         |
                                         v
                                     force()
                                         |
                                         v
                               Complete request futures
~~~

Producer tạo request và đưa vào queue. Writer lấy một request đầu tiên, sau đó gom thêm request cho đến khi đạt một ngưỡng hoặc hết thời gian chờ. Writer serialize/kiểm tra dữ liệu, ghi các frame theo thứ tự, ghi commit marker theo protocol, gọi force một lần rồi mới hoàn tất các future đang chờ.

Single writer giúp thứ tự append rõ ràng và tránh nhiều thread cùng thay đổi channel position. Nếu cần nhiều writer, phải partition log hoặc có cơ chế serialization/locking rõ ràng; chỉ tăng số thread không tự tăng throughput của một file đơn.

## 4. Xác định ranh giới commit trước khi gom batch

Gom request không tự tạo ra transaction. Định dạng lưu trữ cần xác định byte nào chứng minh một record hoặc giao dịch đã commit.

Một batch log có thể dùng:

~~~text
Batch:
  record frame 1
  record frame 2
  record frame 3
  batch commit marker
~~~

Commit marker nên chứa đủ metadata để recovery xác minh:

- Batch ID duy nhất.
- Số lượng record.
- Sequence đầu và cuối.
- Tổng số byte hoặc độ dài batch.
- Digest/checksum bao phủ các frame thuộc batch.
- Format version và loại marker.

Khi recovery đọc log, chỉ áp dụng batch có đầy đủ frame, marker hợp lệ, count/sequence khớp và digest đúng. Phần đuôi thiếu marker hoặc không vượt qua xác minh được coi là chưa commit hoặc cần quarantine theo policy.

## 5. Batch atomicity khác transaction atomicity

Có hai cách tổ chức:

**Một commit marker cho toàn batch:** toàn bộ record trong batch được replay như một nhóm. Nếu marker hợp lệ, áp dụng tất cả; nếu batch không hoàn chỉnh, không áp dụng phần nào. Cách này đơn giản khi các record độc lập và có thể cùng một ranh giới commit.

**Một commit marker cho mỗi transaction, một lần force cho nhiều transaction:** mỗi transaction giữ ranh giới riêng; writer ghi frame và marker của nhiều transaction liên tiếp rồi force một lần. Recovery có thể xác định từng transaction theo marker riêng, còn các caller cùng chia sẻ một lần sync.

Ví dụ:

~~~text
Transaction A: frames A1, A2, COMMIT-A
Transaction B: frames B1, COMMIT-B
Transaction C: frames C1, C2, C3, COMMIT-C
                         |
                         v
                    force() once
~~~

Cách thứ hai thường phù hợp khi request của nhiều caller có transaction boundary riêng. Không gộp nhiều transaction thành một batch atomic nếu nghiệp vụ yêu cầu chúng commit độc lập.

## 6. Ngữ nghĩa ACK: khi nào được trả thành công?

Group commit chỉ giữ durability nếu ứng dụng xác nhận đúng thời điểm:

~~~text
enqueue request
    |
    v
write frames
    |
    v
write commit marker
    |
    v
force succeeds
    |
    v
complete future / ACK
~~~

Nếu ACK trước force, ứng dụng đang cung cấp chế độ buffered/asynchronous durability: crash có thể làm mất request mà caller đã nhận thành công. Điều đó có thể hợp lệ với một số workload, nhưng phải được đặt tên và mô tả rõ.

Các mức xác nhận thường gặp:

| Chế độ | Thời điểm ACK | Rủi ro mất dữ liệu |
|---|---|---|
| SYNC_PER_REQUEST | Sau force riêng của request | Thấp nhất theo policy, nhưng sync cost cao |
| GROUP_COMMIT | Sau force chung của nhóm | Các request trong nhóm được xác nhận sau cùng một lần sync |
| ASYNC_BUFFERED | Sau khi vào queue hoặc buffer | Có cửa sổ mất dữ liệu đến lần force tiếp theo |

Không gọi ASYNC_BUFFERED là durable commit. API nên thể hiện durability mode để caller chọn đúng yêu cầu.

## 7. Chọn kích thước batch và thời gian chờ

Batch quá nhỏ làm số lần force vẫn cao. Batch quá lớn làm tăng latency, bộ nhớ chờ, thời gian phục hồi và lượng dữ liệu có thể bị ảnh hưởng khi batch lỗi.

Các ngưỡng thường được kết hợp:

- maxRecords: số request tối đa trong một batch.
- maxBytes: tổng kích thước encoded frame tối đa.
- maxDelay: thời gian tối đa chờ thêm request sau request đầu tiên.
- maxQueueDepth: giới hạn request đang chờ trong hệ thống.

Ví dụ các giá trị khởi đầu để benchmark, không phải cấu hình đúng cho mọi ứng dụng:

| Tham số | Khoảng thử nghiệm minh họa | Tác động |
|---|---:|---|
| maxRecords | 32–256 | Batch lớn hơn chia sẻ force cho nhiều request hơn |
| maxBytes | 256 KiB–2 MiB | Giới hạn bộ nhớ và lượng dữ liệu ghi mỗi đợt |
| maxDelay | 1–5 ms | Giới hạn thời gian request đầu tiên phải đợi gom |
| maxQueueDepth | Theo ngân sách bộ nhớ | Ngăn producer làm đầy RAM khi storage chậm |

Đo p50/p95/p99 latency, throughput, batch size thực tế, force duration, queue wait và số lần queue đầy. Chọn cấu hình theo SLA và workload thật, không chỉ theo throughput trung bình.

## 8. Chính sách flush khi batch chưa đầy

Writer không nên chờ batch đủ maxRecords mới ghi. Nếu lưu lượng thấp, request đầu tiên có thể bị giữ quá lâu.

Quy tắc thường dùng:

1. Khi queue đang rỗng, request đầu tiên bắt đầu thời hạn maxDelay.
2. Gom request cho đến khi đạt maxRecords, maxBytes hoặc hết maxDelay.
3. Nếu request kế tiếp làm vượt maxBytes, giữ nó cho batch tiếp theo.
4. Khi shutdown, ngừng nhận request mới và flush batch còn lại.
5. Nếu queue có request ưu tiên hoặc deadline, áp dụng policy riêng nhưng vẫn giữ thứ tự commit đã công bố.

Không reset timer vô hạn mỗi khi có request mới; nếu traffic liên tục, batch có thể không bao giờ flush. Deadline nên được tính từ lúc request đầu tiên vào batch.

## 9. Coalesce nhiều frame thành một buffer

Nếu mỗi record được encode thành một ByteBuffer riêng, writer có thể copy các frame vào một buffer batch đã giới hạn dung lượng:

~~~text
ByteBuffer batch:
  [length][header][payload][checksum]
  [length][header][payload][checksum]
  [length][header][payload][checksum]
~~~

Việc coalesce giúp giảm số lần gọi write. Phải tính tổng size bằng phép cộng có kiểm tra overflow và từ chối batch vượt giới hạn trước khi cấp phát. Không cấp phát buffer dựa vào tổng length không tin cậy từ request.

Nếu batch quá lớn cho một ByteBuffer, có thể ghi theo nhiều chunk hoặc dùng gathering write. Dù có nhiều lần write, vẫn có thể gọi force một lần sau khi đã ghi toàn bộ batch và commit marker.

## 10. Ví dụ Java ghi batch rồi force một lần

Ví dụ sau giả định:

- Có một writer duy nhất đang sở hữu channel.
- Recovery và writer đã phối hợp bằng lock ở lớp bên ngoài.
- recordBytes chứa các frame đã encode và kiểm tra.
- commitMarker đã được tạo với batch ID, count, sequence range và digest đúng.
- Channel được mở READ/WRITE và position được quản lý bởi writer.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}

static long appendBatchAndSync(
        FileChannel channel,
        ByteBuffer recordBytes,
        ByteBuffer commitMarker) throws IOException {

    long startOffset = channel.size();
    channel.position(startOffset);

    writeFully(channel, recordBytes);
    writeFully(channel, commitMarker);

    // Một lần đồng bộ cho toàn bộ byte của batch và marker.
    channel.force(true);
    return channel.position();
}
~~~

force(true) yêu cầu đồng bộ nội dung và metadata của file theo hợp đồng FileChannel. force(false) chỉ yêu cầu đồng bộ nội dung; dùng nó khi metadata không cần được đồng bộ theo durability policy. Với append làm thay đổi file size, ví dụ dùng true để yêu cầu đồng bộ metadata. Bảo đảm của API còn phụ thuộc loại storage; tài liệu Java không hứa cùng một mức bảo đảm cho filesystem từ xa. Tạo file mới hoặc rename file còn cần xem xét durability của directory entry theo nền tảng.

Đoạn code là phần lõi minh họa, không phải một writer hoàn chỉnh. Phải giữ exclusive writer lock xuyên suốt thao tác lấy size, đặt position, ghi frame, ghi marker và force. Không cho thread khác dùng cùng channel để ghi xen vào batch.

## 11. Ghi nhiều transaction rồi force một lần

Nếu mỗi request là một transaction riêng, writer có thể ghi frame và commit marker của từng transaction rồi force sau khi đã ghi hết nhóm:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.util.List;

static void appendGroup(
        FileChannel channel,
        List<CommittedUnit> units) throws IOException {

    channel.position(channel.size());
    for (CommittedUnit unit : units) {
        writeFully(channel, unit.recordFrames());
        writeFully(channel, unit.commitMarker());
    }
    channel.force(true);
}
~~~

Ví dụ cần có kiểu CommittedUnit do ứng dụng định nghĩa, chứa buffer đã encode và marker tương ứng. Hàm writeFully ở ví dụ trước được dùng lại. Recovery kiểm tra từng marker theo transaction ID và digest. Các caller chỉ được ACK sau khi lần force chung thành công; marker riêng giúp giữ ranh giới transaction khi replay.

Nếu marker của transaction sau hợp lệ nhưng transaction trước bị hỏng, recovery không được tùy tiện nhảy qua phần hỏng để áp dụng transaction sau trong cùng log. Cần dừng tại tail không hợp lệ hoặc áp dụng quy tắc repair đã thiết kế.

## 12. Xử lý partial write

Một lần FileChannel.write(buffer) không được giả định luôn ghi hết buffer. Code phải tiếp tục ghi khi buffer.hasRemaining() còn true.

Nếu write ném IOException giữa batch:

- Không ghi commit marker cho transaction chưa ghi đủ frame.
- Không ACK request trong batch.
- Đánh dấu writer/store ở trạng thái cần recovery nếu không xác định được tail.
- Không tiếp tục append vào cùng offset mà chưa xác minh tail.
- Giữ transaction ID để caller có thể tra cứu outcome sau restart.

Với file channel blocking, vòng lặp write thường tiến triển; nếu dùng abstraction khác có thể cần xử lý trường hợp write trả 0 theo contract của provider. Không dùng một lời gọi write đơn lẻ rồi giả định toàn bộ bytes đã được lưu.

## 13. Lỗi force và outcome không xác định

Nếu force() ném IOException, không thể luôn kết luận batch chắc chắn chưa commit. Một phần hoặc toàn bộ dữ liệu có thể đã đến storage dù ứng dụng không nhận được xác nhận hoàn tất.

Quy tắc:

1. Không ACK thành công khi force chưa trả về thành công.
2. Không tự động append lại cùng request bằng ID mới.
3. Giữ batch ID và idempotency key.
4. Đánh dấu writer cần recovery hoặc kiểm tra lại trước khi nhận ghi tiếp.
5. Khi khởi động lại, quét log, kiểm tra frame, marker, count và digest.
6. Nếu transaction đã commit, trả lại kết quả đã commit khi caller retry cùng idempotency key.
7. Nếu không có commit hợp lệ, cho phép retry theo policy.

Đây là lý do idempotency key cần được lưu bền vững cùng record hoặc transaction metadata. Không thể bảo đảm exactly-once chỉ bằng cách retry một lời gọi write.

## 14. Crash recovery cho batch

Một crash matrix đơn giản:

| Điểm crash | Dữ liệu có thể còn | Recovery |
|---|---|---|
| Trước khi ghi frame | Không có batch bytes | Request chưa commit; retry bằng cùng ID |
| Giữa các frame | Tail không hoàn chỉnh | Dừng tại batch chưa có marker hợp lệ |
| Sau frame, trước marker | Record bytes có thể đầy đủ nhưng chưa commit | Không áp dụng batch; quarantine/truncate tail theo policy |
| Giữa marker | Marker không hợp lệ | Không áp dụng batch |
| Sau marker, trước force | Byte có thể còn một phần hoặc toàn bộ | Xác minh marker, digest và durability protocol; outcome chưa được caller xác nhận |
| Force trả về thành công, trước ACK | Batch đã đạt durability policy | Recovery nhận diện commit; retry cùng ID trả kết quả cũ |
| Sau ACK | Batch đã được xác nhận | Replay bình thường |

Recovery không dựa riêng vào file size hoặc marker magic. Nó xác minh length, count, sequence, transaction ID và digest. Nếu log dùng batch marker chung, tất cả frame trong batch phải vượt qua xác minh trước khi áp dụng.

## 15. Một lần force có bảo đảm mọi byte ghi trước đó đều atomic không?

Không. force() yêu cầu đồng bộ thay đổi xuống storage; nó không biến nhiều byte hoặc nhiều record thành một thao tác nguyên tử. Crash có thể để lại tail bị ghi dở hoặc trạng thái không đầy đủ.

Ranh giới commit phải được thể hiện bằng format:

- Frame có length và checksum.
- Transaction/batch có ID và sequence.
- Commit marker chứa count và digest.
- Recovery chỉ áp dụng đơn vị có marker hợp lệ.
- Tail không hoàn chỉnh được dừng, quarantine hoặc cắt bỏ theo protocol.

Checksum phát hiện byte không khớp; commit marker xác định ranh giới logic. Hai thứ giải quyết vấn đề khác nhau và thường cần dùng cùng nhau.

## 16. Giữ thứ tự giữa các request

Nếu request A được enqueue trước B, writer tuần tự thường ghi A trước B. Nhưng nhiều producer có thể gửi đồng thời, nên hệ thống cần định nghĩa thứ tự:

- Thứ tự writer lấy request khỏi queue.
- Sequence được cấp khi enqueue hay khi writer bắt đầu xử lý.
- Transaction phụ thuộc nhau có được phép vào cùng batch không.
- Caller có cần read-your-writes sau ACK không.
- Nhiều partition có thứ tự độc lập hay thứ tự toàn cục.

Nếu sequence được cấp trước khi vào queue, request có thể bị đảo thứ tự khi producer bị pause. Nếu cần thứ tự toàn cục, cấp sequence tại điểm serialization hoặc dùng sequencer riêng.

## 17. Backpressure: không để queue tăng vô hạn

Batching có thể tăng throughput, nhưng khi storage chậm hơn tốc độ producer, queue sẽ tăng. Queue vô hạn biến vấn đề I/O thành vấn đề hết heap.

Một queue bounded cần policy khi đầy:

- Block producer đến khi có chỗ.
- Trả lỗi overload để caller retry có backoff.
- Áp dụng deadline và reject request hết hạn.
- Giới hạn bytes đang chờ, không chỉ số request.
- Dành quota cho request quan trọng nếu có priority rõ ràng.

Không âm thầm drop request đã được chấp nhận. Nếu request bị reject trước khi vào queue, trả kết quả rõ để caller biết chưa được commit.

## 18. Điều chỉnh latency và throughput

Batching tạo trade-off:

| Tăng tham số | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| maxRecords | Chia sẻ một lần force cho nhiều request | Request đầu batch đợi lâu hơn |
| maxBytes | Giảm số lần sync cho cùng tổng byte | Buffer lớn và recovery tail dài hơn |
| maxDelay | Tăng cơ hội gom request khi traffic thưa | Tăng latency thấp tải |
| queue capacity | Hấp thụ burst ngắn | Tăng memory footprint và thời gian chờ |

Đo latency end-to-end của request, không chỉ thời gian force(). Một batch lớn có thể giảm force count nhưng làm p99 tăng do queue wait hoặc serialization.

Nếu workload có cả request latency-sensitive và bulk import, cân nhắc queue/priority riêng nhưng vẫn phải xác định thứ tự commit và tránh starvation.

## 19. Batch size theo byte quan trọng hơn số record

100 record mỗi record 100 byte khác xa 100 record mỗi record 1 MiB. Vì vậy chỉ giới hạn record count là chưa đủ.

Writer nên:

1. Ước lượng encoded size trước khi nhận request vào batch.
2. Từ chối request đơn lẻ vượt max record size.
3. Không thêm request nếu tổng bytes vượt maxBytes; giữ request cho batch tiếp.
4. Tính tổng bằng Math.addExact hoặc phép kiểm tra overflow tương đương.
5. Giới hạn cả queue bytes và batch bytes.

Nếu payload cần nén, giới hạn phải áp dụng cả kích thước trước và sau nén để tránh memory pressure hoặc decompression bomb khi đọc lại.

## 20. Đồng bộ nhiều process

Single writer thread chỉ bảo đảm serialization trong một JVM. Nếu hai process cùng append vào một file:

- Cả hai có thể đọc cùng channel.size() rồi ghi đè cùng offset.
- Frame của hai process có thể xen kẽ.
- Commit marker không còn bao phủ đúng nhóm byte.
- Force của process này không định nghĩa thứ tự commit với process kia.

Các lựa chọn:

- Một process sở hữu file và nhận request qua IPC.
- Dùng FileLock độc quyền quanh position/write/marker/force.
- Chia log thành partition riêng với một writer cho mỗi partition.

FileLock phải được mọi process tuân theo. Trong cùng JVM, cần thêm khóa nội bộ để tránh OverlappingFileLockException. Không xóa lock file trong khi các process có thể đang giữ lock trên file đó.

## 21. Force theo batch và tạo file mới

Khi append vào một file đã tồn tại, FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của file theo contract. Khi rotation tạo segment mới, có thêm thay đổi namespace:

1. Tạo segment mới với tên duy nhất.
2. Ghi header và dữ liệu đầu tiên.
3. Force segment.
4. Công bố segment trong manifest theo protocol.
5. Đồng bộ directory entry theo khả năng nền tảng nếu durability yêu cầu.

Force nội dung segment không tự bảo đảm rename/create của directory entry đã bền vững. Java SE không có API directory sync khả chuyển cho mọi filesystem; cần implementation theo nền tảng hoặc công bố giới hạn.

## 22. Shutdown và flush

Khi ứng dụng shutdown bình thường:

1. Ngừng nhận request mới.
2. Từ chối hoặc chờ producer đang enqueue theo deadline.
3. Flush batch hiện tại.
4. Force theo durability policy.
5. Hoàn tất future của request đã commit.
6. Đóng channel và release lock.

Nếu shutdown bị timeout, không ACK request chưa force. Ghi log các transaction ID chưa có kết quả chắc chắn để caller có thể retry bằng idempotency key.

Hook shutdown không thay thế crash recovery; process có thể bị kill hoặc máy mất điện mà hook không chạy.

## 23. Metrics để đánh giá batching

Theo dõi tối thiểu:

- Số request được commit.
- Số batch và số request trung bình mỗi batch.
- Byte trung bình và tối đa mỗi batch.
- Số lần force và thời gian force p50/p95/p99.
- Thời gian request nằm trong queue.
- End-to-end latency p50/p95/p99.
- Queue depth và queued bytes.
- Số lần queue đầy/reject/backpressure.
- Số partial write và force failure.
- Số transaction outcome unknown sau lỗi.
- Số tail recovery, batch bị quarantine hoặc rollback.

Nếu batch size trung bình luôn bằng 1, batching chưa có tác dụng. Nếu batch size lớn nhưng p99 latency vượt SLA, cần giảm maxDelay/maxBytes hoặc phân loại workload.

## 24. Ví dụ mô hình batch policy

Một cấu hình có thể được biểu diễn:

~~~java
import java.time.Duration;

record BatchPolicy(
        int maxRecords,
        long maxBytes,
        Duration maxDelay,
        int maxQueueRecords,
        long maxQueueBytes) {

    BatchPolicy {
        if (maxRecords <= 0
                || maxBytes <= 0
                || maxDelay == null
                || maxDelay.isNegative()
                || maxDelay.isZero()
                || maxQueueRecords <= 0
                || maxQueueBytes <= 0) {
            throw new IllegalArgumentException("Batch policy không hợp lệ");
        }
        if (maxBytes > maxQueueBytes) {
            throw new IllegalArgumentException(
                    "maxBytes không được lớn hơn maxQueueBytes");
        }
    }
}
~~~

Đây là model cấu hình, không phải implementation scheduler. Lớp writer cần bảo đảm deadline tính từ request đầu tiên, queue bounded theo cả count và bytes, và shutdown có flush rõ ràng.

## 25. Kiểm thử group commit

Các trường hợp nên kiểm tra:

1. Một request đến một mình được flush sau maxDelay.
2. Nhiều request đến nhanh được gom thành batch.
3. Batch flush khi đạt maxRecords.
4. Batch flush khi đạt maxBytes.
5. Request vượt maxRecordBytes bị reject trước khi ghi.
6. Queue đầy kích hoạt backpressure/reject theo policy.
7. Mọi request chỉ được ACK sau force thành công.
8. Force failure không ACK và outcome được đánh dấu chưa rõ.
9. Crash giữa frames và commit marker không làm replay record dở.
10. Crash sau force nhưng trước ACK; retry cùng idempotency key không tạo duplicate.
11. Transaction riêng giữ đúng commit marker khi nhiều transaction dùng chung một force.
12. Partial write được xử lý bằng write loop.
13. Nhiều process không ghi xen kẽ khi dùng lock protocol.
14. Shutdown flush batch đang chờ.
15. Segment rotation và manifest publication có durability test riêng.
16. Batch lớn không làm vượt ngân sách bộ nhớ.
17. Thứ tự sequence và dependency giữa request được giữ đúng.

Đo throughput và p50/p95/p99 latency trước và sau batching trên cùng filesystem, cùng thiết bị và cùng dữ liệu. Test trên filesystem tạm không đại diện đầy đủ cho storage production.

## 26. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Force sau mỗi record dù workload nhiều record nhỏ | Chi phí sync lặp lại | Group commit |
| Ghi batch nhưng không có commit marker | Recovery không biết tail nào hợp lệ | Frame, digest và commit boundary |
| ACK trước force nhưng gọi là durable | Caller tin nhầm mức bảo vệ | ACK sau force hoặc công bố async mode |
| Coi một batch luôn là một transaction | Phá ranh giới transaction độc lập | Marker riêng cho từng transaction nếu cần |
| Gọi write một lần và giả định ghi đủ | Partial write làm hỏng frame | Loop khi buffer còn bytes |
| Queue không giới hạn | Heap tăng khi storage chậm | Bounded queue và backpressure |
| Chỉ giới hạn record count | Một record lớn làm batch phình | Giới hạn theo bytes |
| Force lỗi rồi append lại bằng ID mới | Có thể tạo duplicate | Recovery và idempotency key |
| Nhiều process cùng lấy channel.size() | Ghi đè hoặc xen kẽ frame | Single owner hoặc FileLock |
| Dùng force như transaction atomicity | Tail có thể bị ghi dở | Commit marker và recovery |

## 27. Checklist triển khai

- [ ] Định nghĩa durability mode và thời điểm ACK.
- [ ] Xác định transaction boundary trước khi gom request.
- [ ] Dùng single writer hoặc protocol serialization tương đương.
- [ ] Giới hạn batch theo record count, bytes và maxDelay.
- [ ] Dùng queue bounded và backpressure.
- [ ] Coalesce frame khi có lợi, kiểm tra overflow trước cấp phát.
- [ ] Ghi frame và commit marker theo thứ tự đã định.
- [ ] Force một lần cho group commit theo durability policy.
- [ ] ACK chỉ sau force thành công nếu cam kết durable.
- [ ] Có idempotency key cho retry sau outcome không xác định.
- [ ] Recovery xác minh count, sequence, length và digest.
- [ ] Xử lý partial write, force failure và tail không hoàn chỉnh.
- [ ] Phối hợp nhiều process bằng single owner hoặc FileLock.
- [ ] Flush batch khi shutdown bình thường.
- [ ] Đo throughput, queue wait và latency p99 trên storage mục tiêu.

## 28. Tự kiểm tra

1. Write batching khác group commit ở điểm nào?
2. Vì sao force sau từng record có thể giới hạn throughput?
3. Khi nào caller được ACK nếu API cam kết durable write?
4. Batch commit marker và transaction commit marker khác nhau ra sao?
5. Vì sao force không làm nhiều record trở thành một thao tác atomic?
6. Recovery cần xác minh những trường nào trước khi replay batch?
7. Điều gì xảy ra nếu force ném IOException sau khi marker đã được ghi?
8. Idempotency key giúp giải quyết retry sau outcome không xác định như thế nào?
9. Vì sao queue cần giới hạn cả số request lẫn tổng byte?
10. Vì sao single writer thread không đủ để phối hợp nhiều process?

Gom nhiều yêu cầu ghi giúp chia sẻ chi phí write và force, nhưng chỉ an toàn khi hệ thống định nghĩa rõ transaction boundary, commit marker và thời điểm ACK. Hãy giới hạn batch theo số record, byte và thời gian chờ; dùng queue bounded để tạo backpressure; ghi frame cùng marker rồi force theo durability policy. Khi force lỗi hoặc crash xảy ra trước ACK, recovery và idempotency key phải xác định transaction đã commit hay chưa để caller retry mà không tạo duplicate.
