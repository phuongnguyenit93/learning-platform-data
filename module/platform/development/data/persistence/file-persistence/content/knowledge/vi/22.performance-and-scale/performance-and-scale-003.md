# Đánh giá ảnh hưởng của bộ đệm và dữ liệu đã được hệ điều hành lưu đệm

Hiệu năng đọc/ghi tệp không chỉ phụ thuộc vào tốc độ thiết bị lưu trữ. Dữ liệu có thể đi qua nhiều lớp bộ đệm: buffer do ứng dụng quản lý, cache dữ liệu hoặc object do ứng dụng giữ, page cache của hệ điều hành và cache bên trong thiết bị. Một lần đọc nhanh có thể là do dữ liệu đã nằm trong RAM, không phải do ổ đĩa có thể đọc với tốc độ đó. Một lần ghi hoàn tất ở API Java cũng chưa chắc đã bền vững trên thiết bị.

Để đánh giá đúng hiệu năng, cần phân biệt lớp nào đang giữ dữ liệu, lớp nào giảm số lần gọi hệ thống, lớp nào phục vụ page fault và lớp nào quyết định durability. Cùng một chương trình có thể chạy nhanh trong lần đọc thứ hai vì OS page cache đã nóng, nhưng chậm hơn nhiều sau reboot hoặc khi working set vượt RAM. Buffer lớn hơn cũng không luôn nhanh hơn: nó có thể giảm số lần đọc nhưng tăng bộ nhớ, độ trễ và chi phí copy.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Việc đánh giá buffer và OS cache phải đi cùng cách đọc tuần tự/ngẫu nhiên, page cache, ghi bền vững, force, concurrency, memory pressure và benchmark trên filesystem triển khai.

Sau bài học, người học có thể:

- Phân biệt application buffer, application data cache, OS page cache và device cache.
- Giải thích vì sao lần đọc đầu và lần đọc sau có thời gian khác nhau.
- Đánh giá ảnh hưởng của buffer size và cách truy cập dữ liệu.
- So sánh BufferedInputStream, BufferedOutputStream và FileChannel.
- Hiểu direct ByteBuffer không đồng nghĩa với direct I/O bỏ qua page cache.
- Phân biệt flush, close và force về mặt durability.
- Nhận diện dirty pages, writeback và giới hạn của cache khi mất điện.
- Thiết kế benchmark phân biệt cold-cache và warm-cache.
- Đo throughput, latency, CPU, page faults, I/O và bộ nhớ.
- Chọn buffer và chiến lược cache dựa trên workload thực tế.

## 1. Các lớp lưu đệm trong đường đi của dữ liệu

Một thao tác đọc có thể đi qua nhiều lớp:

    Ứng dụng
      |
      +-- Application data cache (object/record đã parse)
      |
      +-- Application I/O buffer (byte[] / ByteBuffer)
      |
      +-- Java I/O hoặc NIO
      |
      +-- OS page cache
      |
      +-- Storage controller / device cache
      |
      +-- Thiết bị lưu trữ

Không phải mọi đường đi đều sử dụng mọi lớp theo cùng cách. Ví dụ, nếu ứng dụng tìm thấy record trong một Map cache, nó có thể không gọi filesystem. Nếu ứng dụng đọc qua BufferedInputStream, byte có thể đã nằm trong buffer Java. Nếu buffer Java hết dữ liệu nhưng OS page cache đã có trang, lần đọc tiếp theo không cần lấy dữ liệu từ thiết bị.

Khi phân tích hiệu năng, hãy hỏi dữ liệu được phục vụ từ lớp nào. Nếu không, rất dễ so sánh một lần đọc cold-cache với một lần đọc warm-cache rồi kết luận sai về thay đổi code.

## 2. Phân biệt bốn khái niệm thường bị gọi chung là cache

| Lớp | Nội dung được giữ | Chủ thể quản lý | Ví dụ |
| --- | --- | --- | --- |
| Application data cache | Object, record đã parse hoặc kết quả truy vấn | Ứng dụng | Map từ ID đến Customer |
| Application I/O buffer | Byte đang chờ đọc/ghi hoặc đã đọc trước | Thư viện/ứng dụng Java | BufferedInputStream, ByteBuffer |
| OS page cache | Các trang nội dung file được hệ điều hành cache | Kernel | File data pages |
| Device/controller cache | Dữ liệu và lệnh I/O đang được thiết bị xử lý hoặc cache | Storage device/controller | DRAM cache trên SSD/HDD |

Các lớp này có thể cùng chứa dữ liệu liên quan nhưng không có cùng semantics. Application data cache có thể giữ một object cũ dù file đã thay đổi. Application buffer chủ yếu gom byte để giảm overhead. OS page cache giữ các trang file dùng chung theo cơ chế hệ điều hành. Device cache nằm dưới filesystem và có chính sách flush riêng.

Không gọi mọi vùng nhớ là “page cache”. Buffer Java không tự động trở thành OS page cache và direct buffer cũng không có nghĩa là dữ liệu đi thẳng xuống đĩa.

## 3. Application data cache khác với I/O buffer

Application data cache giữ dữ liệu ở mức ngữ nghĩa:

- Object đã deserialize.
- Record đã parse.
- Kết quả truy vấn theo khóa.
- Metadata đã tính toán.

Ví dụ, ứng dụng giữ Customer có ID 42 trong một ConcurrentHashMap. Lần truy vấn tiếp theo có thể trả object đó mà không đọc file.

I/O buffer giữ byte:

- BufferedInputStream giữ byte đọc trước từ stream.
- BufferedOutputStream giữ byte chưa chuyển xuống stream bên dưới.
- ByteBuffer giữ vùng byte mà code đang đọc/ghi.

Hai loại cache có mục tiêu khác nhau. Data cache giảm cả I/O lẫn parse; I/O buffer giảm số lần gọi read/write và gom thao tác byte. Data cache cần chính sách invalidation/versioning để tránh dữ liệu stale. I/O buffer cần quy tắc flush và quản lý vòng đời.

## 4. OS page cache là gì?

OS page cache là cơ chế hệ điều hành giữ nội dung file trong bộ nhớ để các lần truy cập sau không phải đọc lại từ thiết bị. Với các thao tác file I/O thông thường trên nhiều hệ điều hành, dữ liệu file được cache qua cơ chế này.

Khi ứng dụng đọc một vùng file:

1. Kernel kiểm tra trang tương ứng có sẵn trong page cache không.
2. Nếu có, dữ liệu có thể được cung cấp từ RAM.
3. Nếu không, hệ điều hành yêu cầu storage đọc trang.
4. Trang được đưa vào page cache rồi trả dữ liệu cho tiến trình.
5. Các lần đọc sau có thể dùng lại trang đó.

Đây là mô hình khái niệm; chi tiết phụ thuộc OS, filesystem, mount options và kiểu I/O. Page cache có thể dùng chung giữa nhiều tiến trình truy cập cùng file, trong khi application data cache thuộc riêng logic ứng dụng.

## 5. Cold cache và warm cache

Cold-cache thường chỉ trạng thái dữ liệu chưa có sẵn trong cache liên quan đến phép đo. Warm-cache là trạng thái dữ liệu đã được đọc hoặc ghi gần đây và có thể được phục vụ từ RAM.

Hai trạng thái này không tuyệt đối:

- Application data cache có thể lạnh trong khi OS page cache nóng.
- Buffer Java có thể rỗng trong khi OS page cache vẫn nóng.
- OS page cache có thể chứa một phần working set nhưng không chứa toàn bộ file.
- Device cache có thể nóng ngay cả khi OS page cache không có dữ liệu.
- Sau reboot, một số cache bị mất nhưng cache của storage controller có thể vẫn tồn tại.

Vì vậy, báo cáo benchmark cần ghi rõ cách tạo trạng thái cache, kích thước dữ liệu, số lần lặp và những gì đã được đo. Đừng dùng từ cold-cache nếu chỉ tạo một ByteBuffer mới.

## 6. Vì sao lần đọc thứ hai thường nhanh hơn?

Ví dụ ứng dụng đọc file 500 MiB hai lần:

- Lần đầu, OS có thể phải đọc nhiều trang từ storage.
- Trong quá trình đọc, các trang được đưa vào page cache.
- Lần thứ hai, nhiều hoặc tất cả trang có thể đã ở RAM.

Thời gian lần thứ hai có thể giảm mạnh dù code Java không thay đổi. Nếu file lớn hơn RAM hoặc hệ thống có nhiều workload khác, một phần trang có thể bị đẩy ra trước lần đọc tiếp theo.

Để đo hiệu năng thiết bị, cần có phép đo cold hoặc working set đủ lớn để tránh chỉ đo cache hit. Để đo hiệu năng ứng dụng trong vận hành bình thường, warm-cache lại có thể là kịch bản quan trọng hơn. Cần đo cả hai nếu cả hai đều xảy ra trong thực tế.

## 7. BufferedInputStream và BufferedOutputStream

BufferedInputStream đọc một khối byte từ stream bên dưới vào buffer nội bộ, sau đó phục vụ các lần read nhỏ từ buffer này. BufferedOutputStream gom nhiều lần write nhỏ rồi gửi theo khối lớn hơn khi buffer đầy, khi gọi flush() hoặc khi đóng stream.

Ví dụ:

    try (InputStream in = new BufferedInputStream(
            Files.newInputStream(path), 64 * 1024)) {
        byte[] buffer = new byte[16 * 1024];
        int count;
        while ((count = in.read(buffer)) != -1) {
            consume(buffer, count);
        }
    }

Buffer ngoài 16 KiB và buffer bên trong 64 KiB có vai trò khác nhau. Có thể dùng một trong hai hoặc chọn kích thước khác dựa trên API và workload. Việc bọc thêm nhiều lớp buffer không tự động tăng hiệu năng; đôi khi chỉ tăng copy và bộ nhớ.

### 7.1. Buffer đọc

Buffer đọc có thể:

- Giảm số lần gọi read xuống stream bên dưới.
- Đọc trước nhiều byte khi parser xử lý từng byte hoặc từng record nhỏ.
- Tăng locality khi workload tuần tự.

Với truy cập ngẫu nhiên theo offset, BufferedInputStream có thể không phù hợp vì stream thường có vị trí tuần tự. FileChannel positional read hoặc memory mapping có thể dễ kiểm soát hơn.

### 7.2. Buffer ghi

Buffer ghi có thể gom nhiều lần write nhỏ thành các lần ghi lớn hơn. Tuy nhiên, dữ liệu chưa rời application buffer cho đến khi buffer đầy, flush hoặc close. Nếu process chết trước đó, dữ liệu còn trong buffer Java có thể mất.

BufferedOutputStream.close() thường flush buffer xuống stream bên dưới rồi đóng stream. Điều đó không tương đương với force dữ liệu xuống thiết bị lưu trữ.

## 8. BufferedReader và BufferedWriter cho dữ liệu văn bản

Với văn bản, BufferedReader/BufferedWriter thêm buffering ở lớp ký tự. Chúng phối hợp với Reader/Writer để giảm thao tác nhỏ và chuyển đổi charset.

Ví dụ:

    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processLine(line);
        }
    }

BufferedReader xử lý ký tự và dòng; nó không thay thế việc xác định encoding, giới hạn độ dài dòng hoặc kiểm tra format record. Một dòng quá lớn vẫn có thể làm tăng bộ nhớ đáng kể.

Với dữ liệu nhị phân, dùng InputStream/OutputStream hoặc FileChannel/ByteBuffer thay vì Reader/Writer để tránh decode/encode ngoài ý muốn.

## 9. FileChannel và ByteBuffer

FileChannel cho phép đọc/ghi theo vị trí, làm việc với ByteBuffer và yêu cầu force. Nó hữu ích khi format có offset, record cố định hoặc cần kiểm soát batch.

Ví dụ đọc tuần tự bằng direct buffer:

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(256 * 1024);
        while (channel.read(buffer) != -1) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

Đoạn mã rút gọn này giả định consumer xử lý hết buffer trước khi clear. Trong code production cần xử lý trường hợp read trả 0, giữ lại byte cuối của record chưa hoàn chỉnh và không gọi clear khi consumer còn cần dữ liệu.

allocateDirect() cấp buffer ngoài Java heap theo cơ chế của JVM. Nó không đồng nghĩa với mở file bằng direct I/O hoặc bỏ qua OS page cache. FileChannel thông thường vẫn có thể dùng page cache của hệ điều hành.

## 10. Direct ByteBuffer không phải direct I/O

Hai khái niệm thường bị nhầm:

- Direct ByteBuffer: vùng nhớ byte được cấp phát ngoài heap Java theo API NIO.
- Direct I/O: cơ chế I/O của hệ điều hành/filesystem có thể bỏ qua hoặc hạn chế page cache theo cách riêng.

Java không biến FileChannel thông thường thành direct I/O chỉ vì buffer được tạo bằng allocateDirect(). Việc sử dụng direct I/O thường phụ thuộc API/provider hoặc thư viện native và có yêu cầu alignment, kích thước và offset riêng.

Direct buffer có thể giảm một số lần copy giữa heap và vùng native trong một số đường I/O, nhưng chi phí cấp phát/giải phóng, native memory pressure và GC cleaner vẫn cần được xem xét. Không chọn direct buffer chỉ vì tên có chữ direct.

## 11. Buffer size ảnh hưởng thế nào?

Buffer nhỏ:

- Dùng ít bộ nhớ.
- Có thể tăng số lần gọi read/write.
- Phù hợp record nhỏ hoặc nhiều luồng với ngân sách bộ nhớ hạn chế.

Buffer lớn:

- Có thể giảm số lần gọi hệ thống trong workload tuần tự.
- Có thể cải thiện throughput khi I/O request quá nhỏ.
- Tăng bộ nhớ mỗi stream/thread.
- Có thể tăng latency trước khi buffer đầy hoặc khi phải copy dữ liệu.
- Có thể làm cache CPU và working set kém hiệu quả.

Không có một kích thước buffer tối ưu cho mọi ứng dụng. Hãy thử một dải giá trị, ví dụ 8 KiB, 32 KiB, 64 KiB, 256 KiB và 1 MiB, trên workload thật. Đây là các điểm thử nghiệm, không phải khuyến nghị cố định.

## 12. Tác động của access pattern

| Mẫu truy cập | Buffer/cache có thể giúp | Rủi ro |
| --- | --- | --- |
| Tuần tự, đọc một lần | Read-ahead và buffer lớn hơn có thể giảm overhead | Đọc quá nhiều byte nếu dừng sớm |
| Tuần tự, đọc lặp lại | OS page cache có thể phục vụ từ RAM | Benchmark chỉ đo warm-cache |
| Ngẫu nhiên, vùng nhỏ | Data cache theo khóa hoặc mapping có thể giảm I/O | Buffer tuần tự có thể đọc thừa |
| Ngẫu nhiên, working set lớn | Page cache giữ vùng thường dùng | Cache miss và page fault tăng |
| Ghi nhiều record nhỏ | Buffered output gom write | Dữ liệu chờ trong app buffer |
| Ghi batch lớn | Channel/large buffer giảm overhead | Cần force và quản lý memory |

Buffer cần khớp với access pattern. Nếu ứng dụng đọc 4 KiB ngẫu nhiên ở nhiều offset, một buffer tuần tự 1 MiB có thể gây read amplification. Nếu ứng dụng scan file tuần tự, buffer 1 KiB có thể tạo quá nhiều lần gọi read.

## 13. OS read-ahead và writeback

### 13.1. Read-ahead

Hệ điều hành có thể nhận ra truy cập tuần tự và đọc trước các trang tiếp theo vào page cache. Điều này giúp ứng dụng có dữ liệu sẵn khi tiếp tục đọc.

Read-ahead là một tối ưu của kernel; ứng dụng không nên giả định luôn được kích hoạt hoặc có kích thước cố định. Truy cập ngẫu nhiên hoặc nhảy offset có thể làm dự đoán kém chính xác.

### 13.2. Writeback

Khi ứng dụng ghi file qua đường I/O thông thường, dữ liệu có thể được cập nhật vào page cache trước. Các trang bị sửa trở thành dirty pages và được kernel ghi xuống storage sau đó theo chính sách writeback.

Do đó, thời gian write() trả về có thể chủ yếu phản ánh việc dữ liệu được chấp nhận vào cache, không phải toàn bộ thời gian ghi vật lý. Nếu benchmark không gọi force hoặc fsync theo mục tiêu durability, nó có thể đo tốc độ đưa dữ liệu vào cache thay vì tốc độ ghi bền vững.

## 14. Flush, close và force không giống nhau

| Thao tác | Phạm vi chính | Không bảo đảm |
| --- | --- | --- |
| BufferedOutputStream.flush() | Đẩy byte từ buffer Java xuống stream bên dưới | Dữ liệu đã bền vững trên thiết bị |
| OutputStream.close() | Đóng stream; thường flush buffer trước khi đóng | Tương đương fsync |
| FileChannel.force(false) | Yêu cầu đồng bộ nội dung file đã sửa theo provider | Đồng bộ mọi metadata thư mục |
| FileChannel.force(true) | Yêu cầu đồng bộ nội dung và metadata file | Transaction nhiều file hoặc mọi directory entry |

Nếu cần đảm bảo một record đã bền vững trước khi báo commit, hãy dùng protocol phù hợp và gọi force tại đúng ranh giới. Nếu dùng BufferedOutputStream bọc FileOutputStream, flush buffer Java trước, sau đó cần cơ chế đồng bộ file descriptor/channel tương ứng nếu durability yêu cầu.

FileChannel.force() được định nghĩa cho file được truy cập qua channel. Với storage không phải local, Java không bảo đảm cùng semantics như thiết bị local. Cần xác minh trên filesystem và provider thực tế.

## 15. Đường đi của một lần ghi và các mức hoàn tất

Có thể hình dung:

    Application byte buffer
          |
          | flush/write
          v
    OS page cache (dirty pages)
          |
          | writeback / force request
          v
    Storage stack and controller
          |
          v
    Persistent medium

Mỗi tầng có thể báo hoàn tất ở một mức khác nhau. Ứng dụng phải định nghĩa “đã ghi” là:

- Đã copy vào buffer Java?
- Đã được stream/channel chấp nhận?
- Đã nằm trong page cache?
- Đã được force theo API?
- Đã được bảo đảm qua power loss theo semantics của thiết bị và filesystem?

Không báo “durable” nếu chỉ mới flush buffer Java. Cũng không hứa mức bảo đảm cao hơn điều storage stack thực sự cung cấp.

## 16. Khi nào buffer làm tăng latency?

Buffer ghi có thể chờ đủ byte mới flush. Điều này cải thiện throughput nhưng làm tăng thời gian từ lúc ứng dụng tạo record đến lúc record được gửi xuống lớp dưới.

Ví dụ, buffer 1 MiB trong workload chỉ ghi 2 KiB mỗi giây có thể giữ dữ liệu lâu nếu ứng dụng không flush theo ranh giới. Ngược lại, flush sau từng byte làm mất lợi ích gom batch và có thể tăng số lần gọi hệ thống.

Chọn policy:

- Flush theo batch size.
- Flush theo thời gian tối đa.
- Flush khi kết thúc transaction.
- Force tại commit point theo durability contract.

Flush và force có chi phí khác nhau. Không gọi force sau mọi byte nếu nghiệp vụ không yêu cầu; cũng không trì hoãn force vượt quá cửa sổ mất dữ liệu cho phép.

## 17. Application cache và stale data

OS page cache phối hợp với filesystem để quản lý nội dung file. Application data cache lại có thể giữ object đã parse lâu sau khi file bị thay thế.

Ví dụ:

1. Process A đọc generation 10 và cache object Order 42.
2. Process B publish generation 11 với Order 42 đã cập nhật.
3. Process A tiếp tục trả object từ cache generation 10.

OS page cache không tự invalidation object trong Map của process A. Ứng dụng cần version/generation key, TTL có chủ đích, notification hoặc đọc lại pointer để biết cache còn hợp lệ.

Nếu nhiều process cùng dùng store, version của cache nên gắn với generation hoặc record version. Không dùng timestamp file đơn lẻ làm cơ chế invalidation đáng tin cậy.

## 18. Cache coherence và writer đồng thời

Nhiều process đọc cùng file có thể dùng chung OS page cache, nhưng điều đó không tạo transaction hoặc bảo đảm một snapshot logic nhất quán khi writer sửa file.

Một reader có thể đọc header trước khi writer cập nhật, rồi đọc payload sau khi writer cập nhật. Dữ liệu được cache không giải quyết race này.

Để giữ consistency:

- Dùng immutable generation và pointer.
- Hoặc dùng lock protocol chung cho reader/writer.
- Gắn sequence/version và checksum vào record.
- Chỉ publish record sau khi commit marker hợp lệ.
- Reader xác minh version trước khi dùng dữ liệu.

Cache tối ưu tốc độ; synchronization protocol bảo vệ tính đúng đắn. Hai nhiệm vụ phải được thiết kế riêng.

## 19. Buffer và memory pressure

Mỗi stream hoặc channel có thể giữ buffer riêng. Nếu có hàng nghìn kết nối và mỗi kết nối giữ buffer 1 MiB, tổng bộ nhớ có thể tăng đến mức gây GC pressure hoặc native memory pressure.

Hãy tính ngân sách:

    total_buffer_memory
      = active_readers * read_buffer_size
      + active_writers * write_buffer_size
      + shared/application cache

Đây chỉ là ước lượng; còn có object overhead, parser state, page cache, direct memory và native structures.

Buffer pool có thể giảm chi phí cấp phát lặp lại, nhưng phải có giới hạn, ownership rõ ràng và trả buffer đúng cách. Không giữ buffer lớn vô hạn trong ThreadLocal hoặc cache chỉ vì muốn tránh cấp phát.

OS page cache thường được hệ điều hành quản lý và có thể reclaim, nhưng nó vẫn cạnh tranh tài nguyên với heap, direct memory và workload khác. Trong container, memory limit có thể làm hành vi reclaim và pressure khác với máy host.

## 20. Đo hiệu năng: những gì phải ghi nhận

Một benchmark hữu ích nên ghi:

- Throughput (MiB/s hoặc record/s).
- Latency trung vị và các percentile như p95/p99.
- CPU time và số lần gọi read/write nếu đo được.
- Số byte đọc/ghi thực tế.
- Page faults, phân biệt major/minor nếu nền tảng cung cấp.
- I/O throughput và queue depth.
- Heap, direct memory, RSS và số buffer đang dùng.
- Thời gian flush/force riêng.
- Trạng thái cache và cách chuẩn bị dữ liệu.

Không chỉ đo tổng thời gian của một vòng lặp. Nếu có thể, tách thời gian mở file, map, đọc, parse, flush và force để biết chi phí nằm ở đâu.

## 21. Thiết kế benchmark cold-cache và warm-cache

### 21.1. Warm-cache

Để đo warm-cache:

1. Đọc trước dataset một hoặc nhiều lần.
2. Chạy workload đo sau khi cache đã nóng.
3. Giữ cùng dataset và access pattern.
4. Ghi rõ ứng dụng có application data cache hay chỉ OS page cache.

Warm-cache thường phản ánh workload lặp lại trên server đang chạy lâu.

### 21.2. Cold-cache

Cold-cache khó tạo và kiểm soát hơn. Một process mới không đồng nghĩa OS page cache lạnh. Mở một FileChannel mới cũng không xóa cache của hệ điều hành.

Các cách gần đúng:

- Dùng dataset lớn hơn RAM hoặc lớn hơn cache hữu dụng, nếu phù hợp.
- Dùng file/dataset khác nhau giữa các lần đo.
- Dùng môi trường benchmark cô lập và quy trình quản lý cache của OS.
- Khởi động lại máy trong phép thử riêng khi cần đo cold-start thực sự.

Không chạy lệnh xóa page cache trên máy production để làm benchmark. Các thao tác đó có thể ảnh hưởng toàn hệ thống và không mô phỏng chính xác workload thực.

Nếu không kiểm soát được cache, ghi kết quả là “cache state không kiểm soát” thay vì gọi cold-cache.

## 22. Tránh benchmark sai do JIT và đo một lần

Java có JIT compilation, warmup và GC. Một phép đo duy nhất có thể chịu ảnh hưởng của:

- Class loading.
- JIT compilation.
- Buffer allocation.
- GC pause.
- OS page cache warming.
- Background writeback.
- Antivirus/indexer hoặc tác vụ nền.

Tách warmup của JVM khỏi warmup của OS cache. Có thể dùng JMH cho phần CPU/parsing hoặc benchmark micro-level, nhưng I/O end-to-end cần kiểm soát dataset, process, cache state và durability.

Chạy nhiều iteration, nhiều fork/process khi phù hợp, báo median và percentile, ghi cấu hình máy/JDK/filesystem. Không bỏ các lần chạy chậm mà không giải thích lý do.

## 23. Ví dụ Java: so sánh buffer đọc theo kích thước

Một harness đơn giản có thể đo thời gian scan file theo buffer size. Đây là công cụ quan sát thô, không thay thế benchmark chuẩn:

    static long scan(Path path, int bufferSize) throws IOException {
        byte[] buffer = new byte[bufferSize];
        long total = 0;
        try (InputStream in = new BufferedInputStream(
                Files.newInputStream(path), bufferSize)) {
            int count;
            while ((count = in.read(buffer)) != -1) {
                total += count;
            }
        }
        return total;
    }

Gọi hàm với các kích thước khác nhau, kiểm tra total luôn bằng kích thước dữ liệu dự kiến và đo nhiều lần. Ghi riêng lần đầu và các lần sau để thấy tác động warm-cache.

Để tránh kết quả bị JIT/GC chi phối, đặt harness trong benchmark framework hoặc chạy nhiều process độc lập. Không dùng kết quả một lần trên máy phát triển làm giá trị buffer mặc định cho mọi môi trường.

## 24. Ví dụ Java: đọc bằng FileChannel và direct buffer

    static long scanChannel(Path path, int bufferSize)
            throws IOException {
        long total = 0;
        ByteBuffer buffer = ByteBuffer.allocateDirect(bufferSize);

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            while (true) {
                int count = channel.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    continue;
                }
                total += count;
                buffer.clear();
            }
        }
        return total;
    }

Ví dụ giả định regular file channel luôn tiến triển khi còn dữ liệu. Trong code production cần giới hạn lần read liên tiếp trả 0 để tránh busy loop trên provider đặc biệt. Nếu parser cần record framing, phải giữ byte dư giữa các lần read thay vì clear toàn bộ buffer ngay sau mỗi lần đọc.

Direct buffer cần được benchmark cùng heap buffer. Nó có thể giảm copy trong một số đường đi, nhưng không mặc nhiên nhanh hơn hoặc bỏ qua OS page cache.

## 25. Đo chi phí durability riêng

Benchmark ghi cần có ít nhất hai chế độ:

- Throughput ghi không force: đo tốc độ ứng dụng đưa dữ liệu qua API và cache.
- Throughput ghi có force theo commit batch: đo gần hơn chi phí durability mà ứng dụng cần.

Ví dụ:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(payload);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

Đo riêng thời gian write loop và force. Nếu ứng dụng force mỗi transaction, benchmark phải phản ánh đúng tần suất đó. Nếu force theo batch, ghi rõ batch size và cửa sổ dữ liệu có thể mất khi crash.

Không so sánh một benchmark có force với một benchmark không force rồi kết luận buffer nào nhanh hơn. Chúng đang đo hai mức hoàn tất khác nhau.

## 26. Quan sát OS page cache trên môi trường triển khai

Các công cụ hệ điều hành có thể giúp xác định cache và I/O:

- Linux: công cụ như vmstat, iostat, pidstat hoặc perf có thể cung cấp thông tin về page fault, I/O, CPU và hoạt động hệ thống.
- Windows: Performance Monitor, Resource Monitor và các counters bộ nhớ/I/O có thể cho thấy cache, page fault và throughput.
- Container: cần xem cả giới hạn cgroup/container và số liệu host; RSS của process không phản ánh toàn bộ page cache dùng chung.

Tên counter và cách diễn giải phụ thuộc phiên bản OS. Ghi lại công cụ, counter, đơn vị và khoảng lấy mẫu. Không so sánh trực tiếp số liệu khác đơn vị hoặc khác phạm vi.

## 27. Chọn buffer và cache policy theo workload

Một quy trình chọn:

1. Xác định access pattern: tuần tự, ngẫu nhiên, lặp lại hay batch.
2. Đo kích thước record và kích thước request.
3. Đặt ngân sách memory cho mỗi reader/writer.
4. Chọn một vài buffer size ứng viên.
5. Đo warm-cache và trạng thái cache gần cold.
6. Đo latency, throughput, CPU và memory.
7. Đo force theo durability contract.
8. Thử concurrency và working set lớn.
9. Chọn cấu hình đáp ứng cả latency và memory budget.

Nếu workload chủ yếu là đọc lại cùng một record, application data cache có thể hiệu quả hơn tăng buffer byte. Nếu workload scan tuần tự, I/O buffer và OS read-ahead có thể đã đủ. Nếu workload random trên file lớn, hãy cân nhắc index, layout dữ liệu hoặc mapping thay vì chỉ tăng buffer.

## 28. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi process mới là cold-cache | OS page cache vẫn có thể nóng | Định nghĩa và kiểm soát cache state |
| Tăng buffer mà không đo | Tốn memory, có thể tăng latency | Benchmark nhiều kích thước |
| Nhầm direct ByteBuffer với direct I/O | Hiểu sai đường đi dữ liệu | Phân biệt native buffer và OS I/O mode |
| Coi flush là durable | Mất dữ liệu còn trong page cache | Dùng force theo commit protocol |
| Coi close là fsync | Đánh giá sai durability | Kiểm tra semantics force/sync |
| Chỉ benchmark warm-cache | Không biết cold-start | Đo cả trạng thái cache phù hợp |
| Chỉ benchmark cold-cache | Không phản ánh server chạy lâu | Đo cả warm-cache |
| Bỏ qua force trong benchmark | Throughput cao nhưng không cùng mức bảo đảm | Đo write và force riêng |
| Giữ buffer lớn cho mọi thread | Memory pressure | Ngân sách và pool có giới hạn |
| Cache object không có version | Trả dữ liệu stale | Gắn cache với generation/version |
| So sánh heap và direct buffer một lần | Kết luận không ổn định | Lặp lại, warmup và kiểm soát môi trường |

## 29. Checklist đánh giá buffer và OS cache

- [ ] Phân biệt application data cache và application I/O buffer.
- [ ] Xác định OS page cache và device cache có thể ảnh hưởng phép đo.
- [ ] Ghi access pattern và working set.
- [ ] Đo cold-cache, warm-cache hoặc ghi rõ cache state không kiểm soát.
- [ ] Thử nhiều buffer size thay vì mặc định buffer lớn nhất.
- [ ] Phân biệt heap ByteBuffer và direct ByteBuffer.
- [ ] Không gọi direct ByteBuffer là direct I/O.
- [ ] Đo read/write và force riêng.
- [ ] Xác định flush, close và force theo durability contract.
- [ ] Theo dõi page fault, I/O, CPU, heap, direct memory và RSS.
- [ ] Tính memory budget theo số reader/writer đồng thời.
- [ ] Kiểm tra stale application cache khi file/generation thay đổi.
- [ ] Chạy benchmark trên đúng OS, JDK và filesystem.
- [ ] Lặp lại phép đo và báo cáo median/percentile.
- [ ] Không xóa page cache trên production chỉ để tạo benchmark.

Buffer của ứng dụng và page cache của hệ điều hành có thể cùng làm một lần đọc/ghi nhanh hơn, nhưng chúng hoạt động ở các tầng khác nhau. Khi phân biệt được byte buffer, object cache, dirty pages và cache của thiết bị, đồng thời đo cả trạng thái cold/warm và chi phí force, người phát triển có thể chọn cấu hình phù hợp với workload mà không đánh đổi nhầm durability hoặc tính nhất quán để lấy throughput.
