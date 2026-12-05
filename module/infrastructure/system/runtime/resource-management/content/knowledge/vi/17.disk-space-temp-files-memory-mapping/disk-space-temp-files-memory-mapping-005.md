# Spill-to-disk khi dữ liệu vượt ngân sách heap

Một tác vụ có thể cần xử lý dữ liệu lớn hơn lượng heap mà ứng dụng được phép sử dụng. Nếu đọc toàn bộ dữ liệu vào List, Map, byte array hoặc object graph rồi mới xử lý, heap có thể tăng đột biến, GC chạy dày hơn và cuối cùng phát sinh OutOfMemoryError. Tăng -Xmx không giải quyết được mọi trường hợp: container vẫn có giới hạn memory, nhiều request có thể cùng giữ dữ liệu lớn và dữ liệu đầu vào có thể tăng ngoài dự kiến.

**Spill-to-disk** là chiến lược chuyển một phần dữ liệu trung gian từ heap sang tệp tạm khi dữ liệu vượt ngưỡng bộ nhớ đã định. Ứng dụng giữ một phần nhỏ trong memory, ghi phần vượt ngưỡng xuống đĩa, rồi đọc lại theo luồng hoặc theo từng chunk để hoàn tất công việc. Cách này đổi áp lực heap thành I/O, dung lượng đĩa và chi phí quản lý tệp; nó không làm dữ liệu trở nên miễn phí hoặc vô hạn.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, người học cần biết cách đặt memory threshold và disk budget, chọn thuật toán xử lý ngoài bộ nhớ, quản lý vòng đời temp file, xử lý disk full và cancellation, bảo vệ dữ liệu tạm, cùng theo dõi tài nguyên trong JVM và container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích khi nào cần spill-to-disk thay vì giữ toàn bộ dữ liệu trong heap.
- Phân biệt heap budget, memory threshold, disk budget và giới hạn dung lượng từng tác vụ.
- Chọn xử lý streaming, chunking, external sort hoặc partitioned aggregation.
- Tạo tệp tạm an toàn và quản lý ownership/cleanup.
- Đọc và ghi dữ liệu theo luồng để không nạp lại toàn bộ tệp vào heap.
- Xử lý giới hạn đĩa, quota, inode exhaustion và lỗi ENOSPC.
- Phối hợp disk budget với concurrency limit, queue và backpressure.
- Đảm bảo temp file được dọn khi thành công, lỗi, timeout hoặc cancellation.
- Hiểu ảnh hưởng của tmpfs, ephemeral storage và memory-mapped file trong container.
- Theo dõi heap, GC, disk usage, spill rate, I/O latency và orphan temp files.

## 1. Vì sao dữ liệu lớn gây áp lực heap?

Một file 200 MB không nhất thiết chỉ chiếm 200 MB heap khi được parse thành object. Mỗi record có thể tạo String, collection node, wrapper, array và reference. Object header, alignment, capacity dư của collection và dữ liệu tạm trong lúc parse làm footprint tăng thêm.

Nếu ứng dụng đồng thời xử lý 20 request, mỗi request giữ một object graph 150 MB, tổng memory giữ bởi các request đã lên khoảng 3 GB, chưa tính heap của phần còn lại, native memory, thread stack và page cache. Tác vụ có thể vượt budget dù từng request riêng lẻ tưởng như chấp nhận được.

### 1.1. Phân biệt các ngân sách

| Ngân sách | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Heap budget | Phần heap dành cho một workload hoặc service | Còn bao nhiêu heap sau baseline và headroom? |
| Per-task memory threshold | Ngưỡng giữ dữ liệu của một tác vụ trong heap | Khi nào task bắt đầu spill? |
| Per-task max input | Dung lượng tối đa một task được phép xử lý | Khi nào phải reject dữ liệu quá lớn? |
| Disk budget | Dung lượng tạm được phép dùng | Tổng temp data có thể chiếm bao nhiêu? |
| Concurrency budget | Số tác vụ spill đồng thời | Bao nhiêu tác vụ có thể cùng ghi/đọc đĩa? |

Không đặt memory threshold bằng toàn bộ heap còn trống. Phải chừa chỗ cho object graph khác, buffer I/O, GC headroom, request context và biến động do nhiều task chạy cùng lúc.

### 1.2. Công thức ước lượng ban đầu

Một cách lập ngân sách:

**Heap dành cho spill workload = heap budget - baseline - safety headroom - phần dành cho workload khác**

Nếu có N tác vụ chạy đồng thời và mỗi tác vụ được giữ tối đa M byte trong heap, tổng memory cho các vùng tích lũy có thể lên gần N × M, chưa tính overhead và bản sao khi chuyển dữ liệu.

Vì vậy, per-task threshold phải được đặt cùng với concurrency limit. Ví dụ, threshold 8 MiB không an toàn nếu service cho phép 1.000 task cùng giữ buffer đó.

## 2. Chọn chiến lược xử lý trước khi spill

Spill-to-disk không nên là lựa chọn đầu tiên nếu bài toán có thể xử lý bằng streaming. Hãy ưu tiên cách không cần giữ toàn bộ dữ liệu trong heap.

### 2.1. Streaming

Đọc record, xử lý và ghi kết quả ngay khi có thể. Bộ nhớ cần thiết gần với buffer và trạng thái thuật toán thay vì kích thước toàn bộ input.

Ví dụ:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        inputPath, StandardCharsets.UTF_8);
     BufferedWriter writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(transform(line));
        writer.newLine();
    }
}
~~~

Streaming phù hợp với transform từng record, lọc, parse tuần tự và copy. Nếu thuật toán cần truy cập lại dữ liệu cũ hoặc sắp xếp toàn bộ tập dữ liệu, cần chiến lược khác.

### 2.2. Chunking

Chia input thành chunk có kích thước giới hạn, xử lý từng chunk rồi ghi kết quả trung gian. Ví dụ, xử lý 100.000 record mỗi lượt thay vì parse hàng triệu record thành một List.

Chunking giảm peak heap nhưng cần xác định:

- Kích thước chunk theo byte hoặc footprint ước lượng.
- Cách xử lý record lớn hơn chunk budget.
- Format và thứ tự của dữ liệu trung gian.
- Cách resume hoặc cleanup nếu chunk thất bại.

### 2.3. External merge sort

Khi cần sắp xếp tập dữ liệu lớn hơn heap:

1. Đọc từng chunk vừa memory budget.
2. Sort chunk trong heap.
3. Ghi mỗi chunk thành một sorted run trên đĩa.
4. Mở các run và merge theo thứ tự bằng priority queue nhỏ.
5. Ghi output tuần tự.

Memory chủ yếu dùng cho chunk hiện tại và một record/buffer từ mỗi run. Số file mở trong bước merge cần được giới hạn; nếu có hàng nghìn run, dùng nhiều pass merge để tránh vượt file descriptor limit.

~~~mermaid
flowchart TD
    A["Input lớn"] --> B["Đọc chunk trong memory budget"]
    B --> C["Sort chunk"]
    C --> D["Ghi sorted run xuống đĩa"]
    D --> E{"Còn input?"}
    E -->|Có| B
    E -->|Không| F["Mở các run theo nhóm giới hạn"]
    F --> G["K-way merge bằng priority queue"]
    G --> H["Ghi output tuần tự"]
    H --> I["Xóa run tạm"]
~~~

### 2.4. Partitioned aggregation

Với aggregation theo key, có thể chia record vào partition dựa trên hash(key), ghi từng partition xuống đĩa rồi xử lý lần lượt từng partition. Mỗi partition phải đủ nhỏ để aggregation state nằm trong memory budget.

Hash skew có thể làm một partition lớn bất thường. Cần có giới hạn kích thước partition, cách chia nhỏ lại và chính sách cho key nóng.

## 3. Thiết kế ngưỡng spill và giới hạn dữ liệu

### 3.1. Ngưỡng theo byte

Không chỉ đếm số record. Một record có thể là vài byte hoặc nhiều megabyte. Dùng byte count thực tế khi đọc/ghi và giới hạn chiều dài record khi parse.

Một chính sách thường có:

- Memory threshold: vượt ngưỡng này thì bắt đầu spill.
- Max bytes per task: vượt ngưỡng này thì từ chối hoặc chuyển sang workflow khác.
- Global temporary disk budget: tổng byte được phép giữ trên đĩa.
- Max concurrent spill tasks: giới hạn tải I/O và file descriptor.

### 3.2. Threshold cần tính overhead

Byte trong input không bằng heap footprint. ByteArrayOutputStream có thể tăng capacity theo cấp số nhân và toByteArray() tạo thêm một bản sao. Khi parse text, String và object graph có thể chiếm nhiều hơn byte gốc.

Đặt threshold bảo thủ và đo heap histogram/GC dưới workload thực tế. Nếu cần giới hạn chính xác hơn, quản lý buffer theo byte và tránh copy không cần thiết.

### 3.3. Không cho input vô hạn

Spill chỉ chuyển áp lực từ heap sang disk. Nếu input không có max size, một request có thể ghi đầy volume tạm. Luôn có giới hạn dung lượng cho từng task và toàn service.

## 4. Temp file: tạo, ghi và ownership

Tệp tạm là resource cần owner rõ như stream hoặc socket. Tác vụ tạo tệp chịu trách nhiệm xóa nó sau khi kết quả đã được tiêu thụ hoặc operation bị hủy.

### 4.1. Tạo tệp tạm an toàn

~~~java
Path tempFile = Files.createTempFile(
        tempDirectory,
        "spill-",
        ".bin");
~~~

Dùng API tạo tên ngẫu nhiên thay vì tự ghép tên từ request ID hoặc timestamp. Thư mục temp nên do service quản lý, không cho user khác ghi tùy tiện. Trên hệ thống hỗ trợ POSIX, có thể chỉ định permission hạn chế ngay lúc tạo bằng PosixFilePermissions.

Không ghép trực tiếp tên file từ input của người dùng. Nếu cần phân vùng theo tenant, dùng ID nội bộ đã chuẩn hóa và vẫn để API tạo tên file ngẫu nhiên.

### 4.2. Ghi theo luồng

~~~java
Path tempFile = Files.createTempFile(tempDirectory, "spill-", ".bin");
try (OutputStream output = new BufferedOutputStream(
        Files.newOutputStream(tempFile))) {
    input.transferTo(output);
}
~~~

Ví dụ trên ghi streaming, không nạp toàn bộ input vào heap. Tuy nhiên, production code còn phải kiểm tra max bytes, disk budget và xóa temp file nếu ghi thất bại.

### 4.3. Owner của temp file

Một abstraction như SpillResult hoặc TempArtifact có thể sở hữu Path tạm và cung cấp openInputStream(). Caller dùng stream trong scope rồi đóng artifact để xóa file.

Quy tắc:

- Owner tạo file.
- Owner đóng writer trước khi mở reader.
- Reader được mở phải được đóng trước khi owner xóa file.
- Owner xóa file trên cả đường thành công và lỗi.
- Không chuyển Path cho code khác mà không nói rõ ai chịu trách nhiệm xóa.

Trên Windows, xóa file đang mở thường thất bại. Trên Unix, unlink có thể thành công khi file descriptor còn mở nhưng dung lượng chỉ được giải phóng sau khi handle cuối cùng đóng. Hãy đóng stream trước khi cleanup để hành vi nhất quán.

## 5. Ví dụ hybrid memory/disk có giới hạn

Ví dụ sau minh họa một SpillResult: dữ liệu được giữ trong byte array nếu chưa vượt threshold; khi vượt ngưỡng, dữ liệu cũ được chuyển sang temp file và phần còn lại ghi tiếp xuống đĩa. API đọc nguồn theo luồng, giới hạn tổng byte, không đóng InputStream do caller sở hữu và xóa file khi SpillResult.close() được gọi.

~~~java
final class SpillResult implements AutoCloseable {
    private final byte[] memory;
    private final Path tempFile;
    private boolean closed;

    private SpillResult(byte[] memory, Path tempFile) {
        this.memory = memory;
        this.tempFile = tempFile;
    }

    static SpillResult read(
            InputStream source,
            Path tempDirectory,
            long memoryThreshold,
            long maxBytes) throws IOException {

        if (memoryThreshold < 0
                || memoryThreshold > Integer.MAX_VALUE
                || maxBytes < memoryThreshold) {
            throw new IllegalArgumentException("Invalid spill limits");
        }

        ByteArrayOutputStream memory = new ByteArrayOutputStream(
                (int) Math.min(memoryThreshold, 8192));
        Path tempFile = null;
        OutputStream disk = null;
        long total = 0;
        byte[] buffer = new byte[8192];

        try {
            int count;
            while ((count = source.read(buffer)) != -1) {
                if (count == 0) {
                    continue;
                }
                if (count > maxBytes - total) {
                    throw new IOException("Input exceeds per-task limit");
                }

                if (disk == null && total + count > memoryThreshold) {
                    tempFile = Files.createTempFile(
                            tempDirectory, "spill-", ".bin");
                    disk = Files.newOutputStream(tempFile);
                    disk = new BufferedOutputStream(disk);
                    memory.writeTo(disk);
                    memory = null;
                }

                if (disk == null) {
                    memory.write(buffer, 0, count);
                } else {
                    disk.write(buffer, 0, count);
                }
                total += count;
            }

            if (disk != null) {
                OutputStream completed = disk;
                disk = null;
                completed.close();
            }

            return new SpillResult(
                    memory == null ? null : memory.toByteArray(),
                    tempFile);
        } catch (IOException | RuntimeException | Error failure) {
            if (disk != null) {
                try {
                    disk.close();
                } catch (IOException closeFailure) {
                    failure.addSuppressed(closeFailure);
                }
            }
            if (tempFile != null) {
                try {
                    Files.deleteIfExists(tempFile);
                } catch (IOException deleteFailure) {
                    failure.addSuppressed(deleteFailure);
                }
            }
            throw failure;
        }
    }

    InputStream openInputStream() throws IOException {
        if (closed) {
            throw new IllegalStateException("SpillResult is closed");
        }
        return tempFile == null
                ? new ByteArrayInputStream(memory)
                : Files.newInputStream(tempFile);
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        if (tempFile != null) {
            Files.deleteIfExists(tempFile);
        }
        closed = true;
    }
}
~~~

Sử dụng:

~~~java
try (InputStream source = Files.newInputStream(inputPath);
     SpillResult result = SpillResult.read(
             source, tempDirectory,
             8L * 1024 * 1024,
             512L * 1024 * 1024)) {

    try (InputStream data = result.openInputStream()) {
        consumeStreaming(data);
    }
}
~~~

Trong ví dụ:

- 8 MiB là memory threshold cho một tác vụ.
- 512 MiB là giới hạn input tối đa của tác vụ.
- InputStream nguồn do caller mở và đóng.
- SpillResult sở hữu temp file và xóa nó khi đóng.
- Stream đọc kết quả được đóng trước SpillResult.

Đây là mẫu minh họa cho vòng đời và giới hạn. Production implementation cần thêm global disk reservation, permission policy, metrics, xử lý retry/cleanup khi xóa thất bại và bảo đảm không chia sẻ một SpillResult mutable giữa nhiều thread. ByteArrayOutputStream.toByteArray() tạo bản sao, nên peak heap thực tế có thể cao hơn threshold; hãy tính overhead này khi đặt budget.

## 6. Disk budget và xử lý hết dung lượng

### 6.1. Per-task và global budget

Per-task max bytes ngăn một input chiếm toàn bộ volume. Global disk budget bảo vệ tổng dung lượng của service khi nhiều task cùng spill.

Ví dụ:

- Mỗi task tối đa 512 MiB.
- Toàn service dành 20 GiB cho spill.
- Tối đa 16 task spill đồng thời.
- Giữ lại một phần volume cho log, crash dump và hoạt động hệ thống.

Các con số cần dựa trên volume thật, số replica và workload; đây chỉ là ví dụ.

### 6.2. Reservation theo byte

Nếu biết trước kích thước input, reserve dung lượng trước khi spill. Nếu kích thước chưa biết, reserve tăng dần trước mỗi lần ghi chunk:

1. Tính số byte sắp ghi.
2. Yêu cầu global disk budget cấp reservation.
3. Chỉ ghi khi reservation thành công.
4. Nếu ghi thất bại, hoàn lại phần reservation chưa sử dụng.
5. Khi xóa temp file thành công, trả toàn bộ reservation còn giữ.

Semaphore chỉ đếm slot, không đếm byte. Với file có kích thước khác nhau, dùng weighted byte budget hoặc một bộ quản lý reservation đồng bộ; không giả định một permit tương ứng một lượng disk cố định.

### 6.3. FileStore usable space không phải bảo đảm

Có thể quan sát dung lượng khả dụng:

~~~java
FileStore store = Files.getFileStore(tempDirectory);
long usableBytes = store.getUsableSpace();
~~~

Giá trị này hữu ích để preflight và metrics nhưng có thể thay đổi ngay sau khi đọc do process khác, container khác hoặc quota. Không dùng phép kiểm tra này thay cho reservation và xử lý lỗi khi write.

### 6.4. ENOSPC, quota và inode exhaustion

Ghi file có thể thất bại vì:

- Volume hết byte.
- User/project/container quota bị vượt.
- Hết inode dù vẫn còn byte trống.
- Filesystem read-only hoặc permission thay đổi.
- Storage backend mất kết nối hoặc trả lỗi I/O.

Khi gặp lỗi ghi:

- Dừng ghi artifact hiện tại.
- Đóng stream và xóa file chưa hoàn chỉnh nếu có thể.
- Trả lại reservation tương ứng với phần dung lượng đã giải phóng.
- Ghi nhận disk-full/quota error riêng với lỗi parse hoặc lỗi nghiệp vụ.
- Từ chối hoặc backpressure các task spill mới.
- Không fallback sang heap vô hạn vì disk đã đầy.

## 7. Temp directory trong container và tmpfs

Đường dẫn /tmp không nhất thiết là disk vật lý. Trong container, nó có thể là tmpfs hoặc mount có giới hạn ephemeral storage. Nếu tmpfs nằm trong memory budget, spill vào đó vẫn tiêu thụ memory của container và có thể khiến cgroup memory pressure tăng.

Trước khi chọn temp directory, xác minh:

- Mount type và filesystem thực tế.
- Dung lượng/quota được cấp cho container.
- Ephemeral storage limit của orchestrator.
- Temp directory có bị chia sẻ giữa replica hoặc workload khác không.
- Dữ liệu temp có bị xóa khi container restart hay không.
- Volume có đủ IOPS và throughput cho spill workload không.

Không chọn /tmp chỉ vì tên thư mục. Cấu hình temp directory rõ ràng theo deployment và theo dõi dung lượng mount đó.

## 8. Cleanup, cancellation và crash recovery

### 8.1. Cleanup khi thành công hoặc lỗi

Temp file cần được xóa sau khi kết quả đã được tiêu thụ. Dùng try-with-resources cho owner và reader:

~~~java
try (SpillResult result = createSpillResult()) {
    try (InputStream input = result.openInputStream()) {
        consumeStreaming(input);
    }
}
~~~

Nếu consumeStreaming() ném exception, reader đóng trước rồi result xóa file. Nếu xóa thất bại, cần log path/operation ID ở mức phù hợp và phát metric cleanup failure để xử lý.

### 8.2. Cancellation

Khi task bị cancel:

- Dừng đọc nguồn nếu API hỗ trợ interruption.
- Đóng output đang ghi.
- Đóng reader đang tiêu thụ.
- Xóa file tạm.
- Trả disk reservation sau khi xác nhận file đã được giải phóng.

Future.cancel(true) không bảo đảm mọi file I/O hoặc native call dừng tức thì. Owner của file phải tiếp tục giữ trách nhiệm cleanup tới khi worker thực sự kết thúc. Không trả reservation chỉ vì caller đã timeout nếu file vẫn còn tồn tại.

### 8.3. Process crash và orphan temp files

finally và try-with-resources không chạy khi process bị kill -9, máy mất điện hoặc container bị xóa đột ngột. Có thể còn orphan temp files.

Thiết kế recovery:

- Dùng thư mục riêng cho service hoặc instance.
- Đặt prefix/metadata để nhận diện file do ứng dụng tạo.
- Ghi operation ID và thời điểm tạo ở metadata an toàn.
- Khi startup, quét file quá hạn nhưng phải xác định chúng không còn thuộc task đang chạy.
- Có janitor định kỳ với giới hạn số file và thời gian xử lý.
- Không xóa file chỉ dựa vào tên pattern nếu thư mục có thể bị user khác ghi.

deleteOnExit() không thay thế cleanup chủ động trong service dài hạn: file chỉ được xóa khi JVM shutdown bình thường, hook có thể tích lũy và không chạy khi process bị kill đột ngột.

## 9. Bảo mật dữ liệu tạm

Temp file có thể chứa dữ liệu nhạy cảm giống input gốc. Cần áp dụng chính sách bảo vệ tương đương với dữ liệu lưu trữ chính.

- Dùng thư mục riêng có quyền truy cập hạn chế.
- Tạo file bằng API sinh tên an toàn, tránh tên đoán được.
- Không đưa path từ user vào thao tác tạo/xóa file mà thiếu kiểm tra.
- Không follow symlink tùy tiện trong cleanup.
- Tránh ghi secret hoặc payload nhạy cảm vào log.
- Dùng encryption at rest nếu yêu cầu bảo mật dữ liệu lưu trữ.
- Xóa file ngay khi không còn cần; không coi delete thông thường là secure erase trên SSD hoặc copy-on-write filesystem.

Nếu temp file có thể chứa dữ liệu tenant khác nhau, cân nhắc tách thư mục/quota và áp dụng authorization trước khi mở lại file.

## 10. Ghi output hoàn chỉnh và atomic publish

Nếu spill tạo ra một file kết quả cuối cùng, không ghi trực tiếp vào đường dẫn mà consumer đang đọc. Hãy ghi vào temp file trong cùng filesystem, đóng và xác minh xong rồi mới publish:

~~~java
Path temp = Files.createTempFile(outputDirectory, "result-", ".tmp");
boolean published = false;
try {
    try (OutputStream output = new BufferedOutputStream(
            Files.newOutputStream(temp))) {
        writeFinalResult(output);
    }

    Files.move(temp, finalPath, StandardCopyOption.ATOMIC_MOVE);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
~~~

Ví dụ giả định finalPath chưa tồn tại. Khi đích đã tồn tại, cách xử lý thay thế phụ thuộc provider nếu dùng ATOMIC_MOVE; hãy định nghĩa rõ overwrite/versioning trước khi triển khai. ATOMIC_MOVE chỉ được hỗ trợ khi filesystem/provider đáp ứng điều kiện. Nếu không hỗ trợ, Files.move() có thể ném AtomicMoveNotSupportedException; quyết định fallback phải dựa trên yêu cầu consistency của ứng dụng, không âm thầm giả định thao tác luôn atomic.

Nếu cần bảo đảm dữ liệu tồn tại qua sự cố mất điện, close stream chưa đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị. Đánh giá FileChannel.force() và semantics của filesystem/storage backend theo yêu cầu durability.

## 11. Spill-to-disk và memory-mapped file

Memory-mapped file cho phép ánh xạ vùng file vào không gian địa chỉ và truy cập qua MappedByteBuffer hoặc API liên quan. Nó có thể hữu ích cho truy cập ngẫu nhiên hoặc cấu trúc dữ liệu lớn, nhưng không phải cách biến đĩa thành heap miễn phí.

Mapped pages có thể chiếm resident memory/page cache, chịu giới hạn virtual address space và có lifecycle mapping riêng. Việc unmap và xóa file phụ thuộc JDK/API; không giả định đóng một stream bất kỳ sẽ giải phóng mapping.

Chọn:

- Streaming/sequential file I/O cho pipeline đọc-ghi tuần tự.
- External sort hoặc partitioned processing khi thuật toán cần nhiều lượt.
- Memory mapping khi workload truy cập ngẫu nhiên có lợi rõ ràng và team hiểu giới hạn mapping, page cache, unmap và file lifecycle.

Không dùng memory mapping chỉ để tránh thiết kế spill budget.

## 12. Hiệu năng và chi phí I/O

Spill-to-disk có thể tăng latency đáng kể. Để kiểm soát:

- Ghi/đọc theo chunk đủ lớn, tránh syscall quá nhỏ.
- Dùng buffered streams hoặc FileChannel theo workload.
- Ưu tiên sequential I/O khi thuật toán cho phép.
- Giảm số lần serialize/deserialize và copy buffer.
- Cân nhắc compression khi tiết kiệm disk nhiều hơn chi phí CPU.
- Giới hạn số task spill đồng thời theo throughput của volume.
- Tránh mở quá nhiều file cùng lúc; merge theo nhóm nếu cần.
- Đo p95/p99 I/O latency và thời gian chờ disk reservation.

SSD nhanh vẫn có giới hạn IOPS, bandwidth và write endurance. Một workload ghi temp file rồi đọc lại nhiều lượt có thể làm volume bão hòa và ảnh hưởng log, database hoặc các service cùng node.

## 13. Quan sát và cảnh báo

Theo dõi cả heap và disk để biết spill đang bảo vệ memory hay chỉ chuyển sự cố sang volume.

| Metric | Ý nghĩa |
|---|---|
| Spill task count | Số tác vụ đang spill |
| Spill bytes total | Tổng byte đã ghi xuống đĩa |
| Spill rate | Byte/giây được ghi và đọc |
| Memory threshold hit count | Số lần task vượt ngưỡng heap |
| In-memory vs spilled task ratio | Tỷ lệ task ở memory và disk |
| Temp files count/bytes | Số file và dung lượng tạm đang tồn tại |
| Disk budget available | Reservation còn khả dụng |
| FileStore usable space | Dung lượng volume quan sát được |
| Spill write/read latency | Thời gian I/O |
| ENOSPC/quota errors | Lỗi hết dung lượng hoặc quota |
| Cleanup failure/orphan count | File không được xóa hoặc còn sót |
| Heap/GC metrics | Mức giảm peak heap và tác động GC |

### 13.1. Dấu hiệu spill quá muộn

- Heap đã tăng cao hoặc GC pause kéo dài trước khi file tạm bắt đầu được ghi.
- Nhiều task cùng vượt threshold trong một khoảng ngắn.
- Buffer copy làm peak heap vượt threshold danh nghĩa.
- OOM xảy ra trong lúc materialize dữ liệu trước khi spill.

Giảm threshold, giảm concurrency hoặc chuyển sang streaming sớm hơn.

### 13.2. Dấu hiệu disk trở thành bottleneck

- Temp bytes tăng liên tục và không giảm sau khi task kết thúc.
- Disk reservation hết dù task mới không có dữ liệu lớn bất thường.
- Write latency và queue wait tăng.
- ENOSPC hoặc quota errors xuất hiện.
- Cleanup failure hoặc orphan file count tăng.

Kiểm tra owner/lifecycle, disk budget, volume capacity và janitor. Không tăng heap threshold để né disk full nếu heap budget không cho phép.

## 14. Các lỗi thường gặp

- **Chỉ tăng -Xmx:** không xử lý concurrency và container memory limit.
- **Spill sau khi đã materialize toàn bộ input:** heap đã bị tiêu thụ trước khi chuyển xuống disk.
- **Không đặt max input size:** một task có thể lấp đầy volume.
- **Không có global disk budget:** nhiều task cùng ghi vượt dung lượng.
- **Dùng /tmp là tmpfs mà không biết:** spill vẫn tiêu thụ memory của container.
- **Chỉ kiểm tra getUsableSpace():** dung lượng có thể bị process khác chiếm ngay sau khi kiểm tra.
- **Không đóng output trước khi đọc:** buffer chưa flush và dữ liệu chưa hoàn chỉnh.
- **Không xóa file khi exception/cancel:** temp file tích lũy.
- **Dựa vào deleteOnExit():** không xử lý crash/kill và service chạy dài hạn.
- **Trả disk reservation trước khi file được xóa:** budget báo còn chỗ dù file vẫn chiếm đĩa.
- **Dùng tên temp file đoán được:** tăng nguy cơ path/symlink attack.
- **Nạp lại toàn bộ temp file vào heap:** mất lợi ích của spill.
- **Mở mọi sorted run cùng lúc:** có thể vượt file descriptor limit.
- **Dùng memory mapping như heap thứ hai:** page cache và mapping vẫn tiêu thụ tài nguyên.
- **Xem close là durability guarantee:** cần force/sync theo yêu cầu lưu bền.

## 15. Quy trình thiết kế spill-to-disk

**1. Xác định bài toán.** Xem có thể streaming hoặc chunking mà không cần spill không.

**2. Đo footprint.** Đo heap thực tế của record/object graph, buffer và số task đồng thời.

**3. Đặt memory threshold.** Chừa headroom cho GC, request context và workload khác.

**4. Đặt max bytes per task.** Reject hoặc chuyển workflow nếu input vượt giới hạn.

**5. Đặt global disk budget.** Reservation theo byte, tính replica và volume quota.

**6. Chọn thuật toán ngoài bộ nhớ.** External merge sort, partitioned aggregation hoặc pipeline chunk.

**7. Xác định temp owner.** Owner tạo, đóng, mở lại và xóa temp file; quy định transfer ownership rõ ràng.

**8. Xử lý lỗi I/O.** Bao gồm ENOSPC, quota, permission, cancellation và close failure.

**9. Bảo vệ dữ liệu.** Thư mục riêng, permission hạn chế, encryption khi cần và cleanup an toàn.

**10. Kiểm thử dưới tải.** Bao gồm nhiều task spill đồng thời, disk full, process crash, cancellation và restart.

**11. Theo dõi vận hành.** Đối chiếu heap/GC với disk usage, I/O latency, reservation và orphan files.

## 16. Checklist vận hành

- [ ] Đã ưu tiên streaming/chunking trước khi giữ toàn bộ dữ liệu trong heap.
- [ ] Đã đặt memory threshold theo byte và heap headroom.
- [ ] Đã tính concurrency khi lập per-task memory budget.
- [ ] Đã đặt max bytes cho từng input/task.
- [ ] Đã có global disk budget và reservation theo byte.
- [ ] Đã xác minh temp directory không phải tmpfs ngoài dự kiến.
- [ ] Đã kiểm tra volume quota, inode và ephemeral storage limit.
- [ ] Temp file được tạo bằng API an toàn trong thư mục riêng.
- [ ] Owner đóng stream trước khi mở reader hoặc xóa file.
- [ ] File được xóa khi thành công, lỗi và cancellation.
- [ ] Disk reservation chỉ được trả khi dung lượng đã được giải phóng.
- [ ] Đã xử lý ENOSPC, quota và cleanup failure.
- [ ] Đã có recovery cho orphan temp files sau process crash.
- [ ] Đã bảo vệ dữ liệu temp theo chính sách quyền truy cập và encryption.
- [ ] Không nạp lại toàn bộ file vào heap sau khi spill.
- [ ] Đã giới hạn số file/run mở đồng thời.
- [ ] Đã theo dõi spill bytes, temp file count, I/O latency, heap/GC và disk budget.
- [ ] Đã kiểm thử disk full, cancellation, crash và restart.

Spill-to-disk giữ heap trong giới hạn bằng cách chuyển dữ liệu trung gian sang tệp tạm khi vượt memory threshold. Thiết kế an toàn cần giới hạn cả byte theo task và toàn service, xử lý dữ liệu theo luồng, xác định owner của temp file, dọn file trong mọi lifecycle và theo dõi dung lượng volume thực tế. Disk là một ngân sách runtime hữu hạn; nếu không có reservation, backpressure và cleanup, spill chỉ chuyển nguy cơ OOM thành disk full.
