# Đệm tại ứng dụng, runtime, hệ điều hành và thiết bị

## Mục tiêu học tập

Trong chương **Nhập xuất** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích vì sao dữ liệu nhập/xuất thường đi qua nhiều lớp buffer trước khi tới ứng dụng hoặc thiết bị.
2. Phân biệt buffer do ứng dụng, thư viện/runtime, kernel và thiết bị quản lý.
3. Mô tả đường đi dữ liệu khi đọc và ghi tệp, mạng hoặc thiết bị.
4. Hiểu buffering khác caching như thế nào, và vì sao nhiều lớp đệm có thể cùng tồn tại.
5. Phân biệt ghi vào buffer, flush, đồng bộ với hệ điều hành và bảo đảm dữ liệu bền vững.
6. Nhận diện partial read/write, backpressure, buffer exhaustion, copy overhead và các vấn đề hiệu năng.
7. Chọn kích thước, số lượng và chính sách buffer dựa trên workload và phép đo thực tế.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể. Các lớp buffer có thể xuất hiện trong ứng dụng, thư viện, runtime, kernel, driver, controller và thiết bị. Không phải mọi đường I/O đều đi qua đủ các lớp này; chi tiết phụ thuộc API, hệ điều hành, filesystem, driver và phần cứng.

## 1. Vì sao I/O thường cần buffer?

Thiết bị nhập/xuất và chương trình thường hoạt động với nhịp độ, kích thước dữ liệu và đơn vị xử lý khác nhau. Một ứng dụng có thể tạo từng byte hoặc từng record nhỏ, trong khi thiết bị lưu trữ hoặc mạng hoạt động hiệu quả hơn với các khối dữ liệu lớn hơn.

**Buffer (bộ đệm)** là vùng nhớ tạm giữ dữ liệu trong lúc dữ liệu đang được tạo, chuyển giao, nhận hoặc xử lý. Buffer giúp tách thời điểm và kích thước hoạt động giữa các thành phần.

Ví dụ:

- Ứng dụng ghi từng dòng log, nhưng thư viện gom nhiều dòng rồi mới gửi xuống hệ điều hành.
- Kernel giữ các trang dữ liệu tệp trong page cache để giảm việc đọc lặp từ thiết bị.
- Driver gom dữ liệu hoặc mô tả yêu cầu trước khi gửi cho thiết bị.
- Bộ điều khiển thiết bị có FIFO hoặc cache riêng để hấp thụ chênh lệch tốc độ.
- Ứng dụng nhận dữ liệu mạng theo từng khối, rồi parser xử lý thành message hoàn chỉnh.

Buffer có thể giúp:

- Giảm số lần gọi API hoặc system call.
- Gom nhiều thao tác nhỏ thành thao tác lớn hơn.
- Hấp thụ dao động ngắn về tốc độ producer và consumer.
- Cho phép producer và consumer hoạt động không cần đồng bộ chính xác từng byte.
- Hỗ trợ I/O bất đồng bộ và pipeline.
- Giảm chi phí sao chép hoặc chuyển đổi trong một số thiết kế.

Nhưng buffer không tạo ra năng lực xử lý vô hạn. Nếu tốc độ dữ liệu đi vào lâu dài lớn hơn tốc độ tiêu thụ, buffer sẽ đầy. Khi đó hệ thống cần backpressure, từ chối dữ liệu, ghi ra nơi khác hoặc làm giảm tốc độ producer.

## 2. Buffer và cache khác nhau như thế nào?

Hai khái niệm thường cùng dùng RAM nhưng có mục tiêu khác nhau:

| Khái niệm | Mục tiêu chính | Ví dụ |
| --- | --- | --- |
| **Buffer** | Giữ dữ liệu tạm để chuyển giao, gom nhóm hoặc cân bằng tốc độ | Buffer nhận dữ liệu mạng trước khi parser xử lý |
| **Cache** | Giữ bản sao dữ liệu đã có để phục vụ truy cập lặp nhanh hơn | Page cache giữ nội dung tệp đã đọc |

Một vùng nhớ có thể vừa đóng vai trò buffer vừa có đặc điểm cache, tùy cách sử dụng. Tuy nhiên, cần hỏi rõ mục tiêu:

- Nếu dữ liệu đang chờ được chuyển sang thành phần kế tiếp, đó thường là buffering.
- Nếu dữ liệu được giữ để lần truy cập sau có thể dùng lại mà không phải lấy từ nguồn chậm hơn, đó thường là caching.

Ví dụ, page cache của hệ điều hành vừa giữ các trang tệp đã đọc, vừa có thể chứa các trang dirty đang chờ writeback. Nó có chức năng cache khi phục vụ đọc lặp và tham gia đường ghi khi giữ dữ liệu cần được ghi xuống filesystem.

Không nên gọi mọi vùng nhớ tạm là cache hoặc cho rằng xóa cache đồng nghĩa xóa buffer đang giữ dữ liệu chưa xử lý.

## 3. Các lớp buffer trong một hệ thống I/O

Một đường I/O có thể có nhiều lớp:

1. **Application buffer:** vùng nhớ do logic ứng dụng quản lý, ví dụ mảng byte, ring buffer hoặc hàng đợi message.
2. **Library/runtime buffer:** vùng đệm do thư viện hoặc runtime quản lý, ví dụ buffer của stream, formatter, serializer hoặc I/O framework.
3. **Kernel buffer:** vùng nhớ do hệ điều hành quản lý, ví dụ socket buffer, pipe buffer, page cache hoặc buffer trong subsystem I/O.
4. **Driver buffer:** vùng nhớ và cấu trúc trung gian do driver quản lý để chuẩn bị, theo dõi hoặc hoàn tất yêu cầu thiết bị.
5. **Device/controller buffer:** FIFO, cache hoặc vùng nhớ nội bộ của bộ điều khiển và thiết bị.

~~~mermaid
flowchart LR
    A["Application buffer"] --> R["Library / runtime buffer"]
    R --> K["Kernel buffer / page cache"]
    K --> D["Driver buffer"]
    D --> H["Device / controller buffer"]
    H --> S["Thiết bị hoặc nguồn I/O"]
~~~

Sơ đồ mô tả một đường khái niệm có thể gặp, không phải mọi thao tác đều đi qua đủ năm lớp hoặc theo đúng một chiều. Một API có thể bỏ qua buffering của thư viện; direct I/O có thể thay đổi tương tác với page cache; DMA có thể cho thiết bị truy cập vùng nhớ được chuẩn bị mà không cần CPU sao chép từng byte.

### Bảng vai trò từng lớp

| Lớp | Ai quản lý? | Tồn tại để làm gì? | Vòng đời thường gặp |
| --- | --- | --- | --- |
| Application | Ứng dụng | Gom record, parse, batch, pipeline | Theo request, task hoặc cấu trúc ứng dụng |
| Runtime/library | Thư viện hoặc runtime | Giảm lời gọi nhỏ, định dạng, quản lý stream | Theo stream, handle hoặc đối tượng I/O |
| Kernel | Hệ điều hành | Cache dữ liệu, quản lý socket/pipe/I/O queue | Theo file, socket, trang cache hoặc request kernel |
| Driver | Driver thiết bị | Chuẩn bị descriptor, theo dõi DMA và completion | Theo request hoặc vòng đời thiết bị |
| Device/controller | Phần cứng | Hấp thụ chênh lệch tốc độ và điều phối thiết bị | Theo hoạt động nội bộ của thiết bị |

Các lớp có thể được gộp, thay thế hoặc không xuất hiện trong một hệ thống cụ thể. Không nên giả định một buffer luôn tương ứng với một lần sao chép.

## 4. Đường đi dữ liệu khi ghi

Giả sử ứng dụng ghi một số dữ liệu vào tệp bằng API có buffering:

~~~text
Ứng dụng tạo record
    -> ghi vào application/library buffer
    -> buffer đầy hoặc được yêu cầu flush
    -> gọi API ghi xuống kernel
    -> kernel tiếp nhận dữ liệu và cập nhật page cache/filesystem
    -> writeback đưa dữ liệu tới driver
    -> driver gửi yêu cầu tới controller/thiết bị
    -> thiết bị xử lý và xác nhận theo giao thức
~~~

Đường thực tế có thể khác. Ví dụ, thư viện có thể không có buffer riêng; kernel có thể ghi bất đồng bộ sau khi API đã trả về; thiết bị có thể xác nhận dữ liệu đã vào cache nội bộ trước khi dữ liệu được lưu vào môi trường không mất điện.

### Ghi xong ở lớp nào?

Từ “ghi xong” có thể mang nhiều nghĩa:

1. Dữ liệu đã được copy vào buffer của ứng dụng hoặc thư viện.
2. Thư viện đã chuyển dữ liệu xuống kernel.
3. Kernel đã tiếp nhận dữ liệu và cập nhật cache hoặc metadata.
4. Filesystem/driver đã gửi yêu cầu ghi xuống thiết bị.
5. Thiết bị đã xác nhận hoàn tất theo giao thức của nó.
6. Dữ liệu đã đạt mức bền vững cần thiết trước sự cố mất điện hoặc hệ thống.

Các mốc này không tương đương. Một lời gọi ghi trả về thành công thường chỉ xác nhận một mức tiếp nhận theo hợp đồng API, không tự chứng minh dữ liệu đã bền vững trên vật mang cuối cùng.

## 5. Đường đi dữ liệu khi đọc

Khi ứng dụng đọc dữ liệu, nhiều lớp buffer cũng có thể tham gia:

~~~text
Thiết bị cung cấp dữ liệu
    -> controller/driver tiếp nhận
    -> kernel I/O hoặc page cache
    -> dữ liệu được trả cho runtime/library buffer
    -> ứng dụng đọc và xử lý
~~~

Nếu dữ liệu đã có trong page cache hoặc buffer của thư viện, thao tác đọc có thể không cần truy cập thiết bị ở lần đó. Đây là một lý do vì sao hai lần đọc cùng tệp có thể có thời gian khác nhau.

### Đọc ít dữ liệu và đọc theo khối

Nếu ứng dụng yêu cầu từng byte hoặc từng record nhỏ, thư viện có thể đọc trước một khối lớn hơn vào buffer rồi phục vụ nhiều lần đọc từ vùng nhớ đó. Cách này giảm số lần đi xuống kernel.

Nếu ứng dụng đọc một khối lớn trực tiếp, số lần gọi có thể giảm nhưng cần cân nhắc dung lượng buffer, latency và bộ nhớ.

### Read-ahead

Kernel hoặc runtime có thể dự đoán dữ liệu kế tiếp sẽ được đọc và nạp trước. Read-ahead có lợi với truy cập tuần tự, nhưng có thể lãng phí I/O và cache nếu ứng dụng chỉ dùng một phần dữ liệu được nạp.

## 6. Buffer tại ứng dụng

Application buffer do chính ứng dụng quyết định cách tổ chức và sử dụng. Một số dạng thường gặp:

- **Linear buffer:** vùng byte liên tiếp, ghi nối tiếp rồi đọc/xử lý.
- **Ring buffer:** vùng vòng tròn có vị trí đầu/cuối, phù hợp producer-consumer.
- **Batch buffer:** gom nhiều record trước khi gửi hoặc xử lý.
- **Double buffer:** luân phiên hai vùng để một vùng được xử lý trong lúc vùng kia tiếp tục nhận dữ liệu.
- **Pool of buffers:** tái sử dụng các buffer có kích thước hoặc vai trò xác định.

### Ring buffer

~~~mermaid
flowchart LR
    P["Producer"] --> W["Vị trí ghi"]
    W --> R["Các slot trong ring buffer"]
    R --> Q["Vị trí đọc"]
    Q --> C["Consumer"]
~~~

Ring buffer có thể giảm cấp phát lặp và phù hợp với luồng dữ liệu liên tục. Nhưng cần xác định:

- Buffer có một hay nhiều producer/consumer?
- Khi buffer đầy, producer block, drop dữ liệu hay ghi đè?
- Khi buffer rỗng, consumer chờ bằng cách nào?
- Cách đồng bộ vị trí đọc/ghi và công bố dữ liệu là gì?
- Làm sao phân biệt buffer đầy và buffer rỗng nếu chỉ dùng head/tail?

Ring buffer đa luồng cần quy tắc atomic và memory ordering phù hợp. Một sơ đồ head/tail không tự bảo đảm thread safety.

### Double buffering

Với double buffering, producer ghi vào buffer A trong khi consumer xử lý buffer B. Khi một bên hoàn tất, vai trò hai buffer được hoán đổi theo một giao thức đồng bộ.

~~~mermaid
flowchart TD
    A["Buffer A: producer ghi"] --> X["Đổi vai trò sau khi hoàn tất"]
    B["Buffer B: consumer xử lý"] --> X
    X --> C["A và B đổi vai"]
~~~

Kỹ thuật này giúp chồng lấp hoạt động nhận và xử lý. Tuy nhiên, nếu consumer xử lý chậm hơn producer, cả hai buffer có thể đầy hoặc không còn vùng trống. Hệ thống vẫn cần backpressure hoặc thêm buffer có giới hạn.

## 7. Buffer tại runtime và thư viện

Runtime hoặc thư viện có thể cung cấp abstraction như stream, reader/writer, formatter, serializer, socket client hoặc file API. Các abstraction này có thể dùng buffer nội bộ để:

- Gom nhiều lần ghi nhỏ thành một lần ghi lớn hơn.
- Đọc trước dữ liệu để phục vụ các lần đọc tiếp theo.
- Chuyển đổi encoding hoặc định dạng.
- Giữ dữ liệu chưa hoàn chỉnh cho tới khi đủ một record/message.
- Quản lý framing, compression hoặc batching.

Ví dụ, ứng dụng gọi thao tác ghi một dòng log. Thư viện có thể giữ dòng trong buffer và chỉ chuyển xuống kernel khi buffer đầy, gặp newline theo chế độ line-buffered, hoặc được flush.

### Các chế độ buffering thường gặp

| Chế độ | Hành vi thường thấy | Trường hợp sử dụng |
| --- | --- | --- |
| **Unbuffered** | Mỗi thao tác được chuyển tiếp ngay qua lớp API tiếp theo theo hợp đồng | Tương tác cần phản hồi tức thời hoặc API tự quản lý buffering |
| **Line-buffered** | Buffer được flush khi gặp dấu kết thúc dòng trong các điều kiện được quy định | Console hoặc luồng văn bản tương tác |
| **Fully/block-buffered** | Gom dữ liệu tới khi buffer đầy hoặc có yêu cầu flush/close | Ghi tệp, stream hoặc batch |

Đây là các chế độ thường gặp ở thư viện stream; không phải quy tắc chung cho mọi runtime hay mọi API. Một lần ghi vào thư viện vẫn có thể được buffer ngay cả khi kernel hoặc thiết bị có buffering riêng.

## 8. Buffer của hệ điều hành

Kernel quản lý nhiều loại buffer tùy subsystem:

- **Page cache:** giữ nội dung trang tệp để phục vụ đọc và ghi.
- **Socket send buffer:** giữ dữ liệu đang chờ được gửi qua mạng.
- **Socket receive buffer:** giữ dữ liệu đã nhận nhưng ứng dụng chưa đọc hết.
- **Pipe buffer:** giữ dữ liệu giữa writer và reader.
- **Block I/O queue/buffer:** quản lý yêu cầu và dữ liệu liên quan tới thiết bị khối.

### Page cache và dirty pages

Khi ứng dụng ghi tệp trên hệ thống dùng page cache, kernel có thể cập nhật trang cache và đánh dấu trang bẩn. Writeback sau đó ghi các thay đổi xuống filesystem và thiết bị theo chính sách của OS.

Điều này giúp gom nhiều lần ghi nhỏ, nhưng cũng có nghĩa thao tác ghi của ứng dụng có thể hoàn tất trước khi dữ liệu được ghi bền vững.

### Socket buffer

Khi ứng dụng gửi dữ liệu qua socket, dữ liệu có thể được giữ trong send buffer của kernel cho tới khi network stack và thiết bị mạng xử lý. Khi buffer đầy, thao tác ghi có thể block, trả về trạng thái would-block hoặc chỉ chấp nhận một phần dữ liệu tùy API.

Ở chiều nhận, dữ liệu có thể đã tới kernel receive buffer nhưng ứng dụng chưa đọc. Nếu ứng dụng đọc chậm, receive buffer đầy và có thể tạo backpressure tới sender theo cơ chế của giao thức và transport.

## 9. Buffer tại driver và thiết bị

Driver thường quản lý cấu trúc mô tả yêu cầu, vùng nhớ trung gian, queue và trạng thái hoàn tất. Thiết bị hoặc controller có thể có FIFO, cache hoặc RAM nội bộ.

Các mục tiêu:

- Khớp kích thước block hoặc descriptor mà thiết bị hỗ trợ.
- Giữ dữ liệu trong lúc thiết bị đang bận.
- Cho phép nhiều yêu cầu được xếp hàng.
- Tách tốc độ bus, thiết bị và CPU.
- Hỗ trợ DMA hoặc truyền dữ liệu không cần CPU copy từng byte.

### DMA

**Direct Memory Access (DMA)** cho phép thiết bị hoặc controller đọc/ghi vùng RAM được cấu hình mà không cần CPU thực hiện từng thao tác copy dữ liệu. CPU vẫn tham gia thiết lập descriptor, mapping, quyền truy cập, đồng bộ và xử lý completion.

DMA không có nghĩa dữ liệu tự động đi thẳng từ thiết bị tới biến ứng dụng mà không qua quản lý hệ thống. Hệ thống vẫn phải bảo đảm:

- Vùng nhớ được cấp phát và giữ sống trong suốt thao tác.
- Địa chỉ vật lý hoặc I/O virtual address được thiết bị sử dụng hợp lệ.
- Căn chỉnh, kích thước và ranh giới vùng đáp ứng yêu cầu thiết bị.
- Cache coherency được xử lý đúng trên kiến trúc cần thiết.
- CPU và thiết bị quan sát dữ liệu theo thứ tự được quy định.
- Buffer không bị tái sử dụng trước khi DMA hoàn tất.

### Device cache không đồng nghĩa durability

Thiết bị lưu trữ có thể xác nhận dữ liệu đã vào cache nội bộ trước khi dữ liệu được ghi vào vùng lưu trữ không mất điện. Để đạt durability, hệ điều hành, filesystem, driver và thiết bị phải phối hợp các lệnh flush/barrier theo hợp đồng nền tảng.

Vì vậy, không nên kết luận “thiết bị đã nhận dữ liệu” đồng nghĩa “dữ liệu chắc chắn sống sót sau mất điện”.

## 10. Flush, sync và durability

Ba khái niệm thường bị gộp:

- **Flush buffer:** yêu cầu một lớp đệm đẩy dữ liệu đang giữ sang lớp tiếp theo.
- **Sync:** yêu cầu hệ thống đồng bộ một số dữ liệu hoặc metadata theo hợp đồng API.
- **Durability:** dữ liệu đã đạt mức bền vững cần thiết trước những sự cố được xét, chẳng hạn process crash, OS crash hoặc mất điện.

### Flush không nhất thiết là ghi xuống thiết bị

Ví dụ, flush buffer của thư viện stream có thể chỉ chuyển dữ liệu sang kernel. Kernel có thể giữ dữ liệu trong page cache và writeback sau. Flush một buffer ứng dụng không tự động gọi flush thiết bị hoặc bảo đảm dữ liệu qua mất điện.

Một chuỗi có thể cần:

~~~text
Application/runtime buffer
    -> flush thư viện
Kernel page cache / filesystem
    -> sync theo API của OS
Driver và thiết bị
    -> flush cache thiết bị theo hợp đồng
Storage media
~~~

Không phải ứng dụng nào cũng cần durability tới mức mất điện. Với log chẩn đoán có thể chấp nhận mất một số dòng cuối; với dữ liệu giao dịch đã xác nhận cho người dùng, yêu cầu có thể nghiêm ngặt hơn.

### Ví dụ về hợp đồng API

- API flush của thư viện có thể chỉ đẩy dữ liệu khỏi buffer của thư viện.
- Trên POSIX, fsync/fdatasync yêu cầu đồng bộ dữ liệu và/hoặc metadata theo hợp đồng hệ thống; nếu tạo hoặc đổi tên tệp, có thể cần xem xét đồng bộ thư mục theo yêu cầu durability.
- Trên Windows, FlushFileBuffers yêu cầu hệ thống đẩy buffer của tệp theo hợp đồng API.
- Direct I/O có thể bỏ qua một số tầng cache nhưng vẫn không tự bảo đảm mọi cache của controller/thiết bị đã được flush.

Chi tiết và mức bảo đảm còn phụ thuộc filesystem, mount option, driver, thiết bị và khả năng tuân thủ flush/barrier. Khi thiết kế lưu trữ quan trọng, cần đọc hợp đồng nền tảng và kiểm thử trên cấu hình triển khai thực tế.

## 11. Buffering, copying và zero-copy

Nhiều lớp buffer có thể đồng nghĩa dữ liệu được sao chép qua nhiều vùng nhớ, nhưng không phải luôn như vậy.

### Copying

Trong một đường I/O thông thường, dữ liệu có thể được copy:

- Từ buffer ứng dụng vào buffer kernel.
- Từ buffer kernel sang buffer thư viện.
- Từ buffer nhận sang cấu trúc dữ liệu đã parse.
- Giữa các buffer khi đổi định dạng hoặc căn chỉnh.

Copy có chi phí CPU và memory bandwidth, đặc biệt với dữ liệu lớn hoặc tốc độ cao.

### Zero-copy

**Zero-copy** là tên gọi cho các kỹ thuật giảm hoặc loại bỏ một số lần copy dữ liệu giữa các lớp. Ví dụ, kernel có thể tham chiếu vùng dữ liệu đã có, ánh xạ trang vào process hoặc dùng DMA để thiết bị truy cập vùng nhớ phù hợp.

Tên gọi zero-copy không bảo đảm tuyệt đối không có bản sao ở mọi tầng. Có thể vẫn cần:

- Copy khi chuyển từ buffer không phù hợp alignment.
- Copy khi mã hóa, giải mã, nén hoặc biến đổi dữ liệu.
- Copy do thiết bị hoặc driver không hỗ trợ đường truyền trực tiếp.
- Copy nội bộ trong controller hoặc phần cứng.

Zero-copy có thể giảm CPU và memory bandwidth nhưng tăng yêu cầu về lifetime, pinning, alignment, ownership và đồng bộ. Nó không phải lựa chọn mặc định tốt nhất cho mọi workload.

## 12. Partial read và partial write

Một thao tác đọc/ghi không phải lúc nào cũng xử lý toàn bộ số byte ứng dụng yêu cầu.

### Partial read

API đọc có thể trả về ít byte hơn số byte yêu cầu vì:

- Dữ liệu hiện có ít hơn.
- Stream đã tạm thời cung cấp lượng dữ liệu đang sẵn sàng.
- Đã đọc tới EOF.
- Thao tác bị interrupt hoặc API bất đồng bộ hoàn tất một phần.
- Socket hoặc thiết bị chỉ có một phần dữ liệu trong buffer.

Ứng dụng phải dựa vào số byte thực tế được trả về và trạng thái lỗi/EOF theo API.

### Partial write

API ghi có thể chấp nhận một phần dữ liệu. Phần còn lại cần được gửi tiếp hoặc xử lý lỗi. Điều này thường gặp với nonblocking socket, pipe, thiết bị hoặc API cho phép hoàn tất một phần.

~~~text
offset = 0
while offset < total_length:
    n = write(data[offset:])
    nếu n > 0:
        offset = offset + n
    nếu cần chờ:
        đợi writable rồi thử lại
    nếu lỗi không thể phục hồi:
        xử lý lỗi
~~~

Đây là mã giả; xử lý interrupt, would-block, cancellation và timeout phụ thuộc API. Không được giả định một lần write luôn gửi hết toàn bộ buffer.

### Buffer không đồng nghĩa message

Một lần read từ stream có thể trả về một phần message hoặc nhiều message nối tiếp. Ứng dụng phải tự xử lý framing, chẳng hạn độ dài, delimiter hoặc protocol header. Ranh giới buffer và ranh giới message là hai khái niệm khác nhau.

## 13. Backpressure và buffer đầy

Buffer giúp hấp thụ chênh lệch tốc độ trong ngắn hạn. Nếu producer liên tục nhanh hơn consumer, lượng dữ liệu tồn đọng tăng:

~~~mermaid
flowchart LR
    P["Producer nhanh"] --> B["Buffer / queue"]
    B --> C["Consumer chậm"]
    B --> F{"Buffer đầy?"}
    F -->|Không| B
    F -->|Có| R["Backpressure / drop / reject"]
~~~

Các chính sách khi buffer đầy:

- **Block producer:** producer chờ cho tới khi có chỗ.
- **Reject:** từ chối dữ liệu mới và trả lỗi.
- **Drop newest:** bỏ dữ liệu mới đến.
- **Drop oldest:** bỏ dữ liệu cũ nhất để ưu tiên dữ liệu mới.
- **Overwrite:** ghi đè theo chính sách của ring buffer.
- **Spill to storage:** chuyển dữ liệu tồn đọng sang lưu trữ khác nếu phù hợp.
- **Rate limit:** giảm tốc độ producer.

Chính sách phụ thuộc tính chất dữ liệu. Log telemetry có thể chấp nhận drop theo mức ưu tiên; giao dịch tài chính thường không thể bỏ dữ liệu đã xác nhận.

### Buffer vô hạn là rủi ro

Queue không giới hạn có thể khiến ứng dụng giữ ngày càng nhiều object, buffer và metadata. Khi consumer không theo kịp, RAM tăng, GC hoạt động nhiều hơn hoặc process bị hệ điều hành kết thúc vì cạn bộ nhớ.

Bounded buffer giúp giới hạn memory footprint và buộc hệ thống thể hiện backpressure. Dung lượng phải đủ hấp thụ dao động ngắn nhưng không được dùng để che giấu tình trạng consumer chậm kéo dài.

## 14. Kích thước buffer và batching

Buffer nhỏ:

- Dùng ít RAM.
- Có thể giảm latency khi dữ liệu được xử lý ngay.
- Tăng số lần gọi API, system call hoặc thao tác thiết bị.
- Có thể làm tăng overhead nếu dữ liệu đến từng mảnh nhỏ.

Buffer lớn:

- Có thể gom nhiều dữ liệu và giảm số lần chuyển giao.
- Có thể cải thiện throughput tuần tự.
- Chiếm nhiều RAM hơn.
- Có thể tăng latency nếu phải đợi buffer đầy mới flush.
- Có thể gây cache pollution hoặc tạo bản sao lớn.

### Batch size và latency

Gom nhiều record thành một batch giúp giảm overhead trên mỗi record, nhưng record đầu tiên phải chờ lâu hơn nếu hệ thống đợi batch đầy hoặc hết thời gian gom.

| Mục tiêu | Cách cân nhắc |
| --- | --- |
| Throughput cao | Thử buffer/batch lớn hơn và đo điểm bão hòa |
| Latency thấp | Flush theo deadline hoặc ngưỡng nhỏ hơn |
| Bộ nhớ hạn chế | Dùng buffer bounded, tái sử dụng và backpressure |
| Dữ liệu có kích thước biến động | Dùng pool theo lớp kích thước hoặc giới hạn tổng dung lượng |
| Nhiều producer | Xem xét queue phân vùng hoặc batching theo producer nếu giảm contention |

Không có kích thước buffer tối ưu chung. Cần đo theo phân bố kích thước message, tốc độ producer/consumer, API và thiết bị.

## 15. Buffer pool và tái sử dụng

Một buffer pool giữ sẵn một số buffer để cấp phát lại, giảm chi phí tạo và giải phóng vùng nhớ liên tục.

Lợi ích:

- Giảm allocation churn.
- Có thể tái sử dụng vùng nhớ đã căn chỉnh phù hợp.
- Giới hạn tổng dung lượng buffer đang cấp.
- Hữu ích với pipeline xử lý dữ liệu lớn hoặc tốc độ cao.

Rủi ro:

- Buffer không được trả lại pool gây leak hoặc cạn pool.
- Buffer bị tái sử dụng khi I/O hoặc consumer cũ chưa hoàn tất.
- Dữ liệu cũ còn sót lại nếu không reset đúng cách.
- Một consumer giữ buffer quá lâu làm producer hết buffer trống.
- Pool quá lớn giữ RAM ngay cả khi tải giảm.

Phải có hợp đồng ownership rõ: ai nhận buffer, ai được ghi/đọc, thời điểm trả lại và cách xác định I/O đã hoàn tất. Với DMA hoặc I/O bất đồng bộ, không tái sử dụng buffer trước completion.

## 16. Buffering và I/O bất đồng bộ

Async I/O cho phép ứng dụng khởi tạo thao tác rồi tiếp tục làm việc khác trong lúc chờ completion. Buffer thường phải sống đủ lâu cho tới khi thao tác hoàn tất.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Runtime
    participant K as Kernel/driver
    participant D as Thiết bị
    A->>R: Gửi yêu cầu cùng buffer
    R->>K: Đăng ký I/O
    K->>D: Thực hiện thao tác
    A->>A: Làm công việc khác
    D-->>K: Hoàn tất
    K-->>R: Completion event
    R-->>A: Callback/task tiếp tục
    A->>A: Đọc kết quả và trả buffer
~~~

Trong thời gian I/O đang chạy, buffer có thể đang được kernel hoặc thiết bị sử dụng. Ứng dụng không được sửa, giải phóng hoặc tái sử dụng buffer nếu API không cho phép.

Một số API copy dữ liệu vào vùng nội bộ trước khi trả về; một số API yêu cầu caller giữ buffer tới completion. Phải đọc hợp đồng cụ thể để biết ownership và lifetime.

## 17. Đồng bộ dữ liệu giữa các lớp buffer

Khi nhiều lớp buffer cùng giữ dữ liệu, có thể tồn tại nhiều phiên bản hoặc trạng thái:

- Ứng dụng đã ghi dữ liệu mới vào buffer riêng.
- Runtime chưa flush xuống kernel.
- Kernel đã cập nhật page cache nhưng chưa writeback.
- Driver đã gửi yêu cầu nhưng thiết bị chưa completion.
- Thiết bị đã xác nhận vào cache nội bộ nhưng chưa bảo đảm durability.

Khi đọc lại, ứng dụng có thể lấy dữ liệu từ một lớp cache thay vì nguồn lưu trữ cuối cùng. Điều này có thể đúng và mong muốn, nhưng cần hiểu coherence giữa các đường truy cập.

### Tránh trộn nhiều đường truy cập không phối hợp

Ví dụ, một process ghi vào file bằng buffered stream trong khi process khác đọc cùng tệp qua memory mapping hoặc direct I/O. Nếu không phối hợp flush, sync, lock và cache invalidation theo hợp đồng nền tảng, bên đọc có thể quan sát dữ liệu cũ hoặc trạng thái chưa đồng bộ.

Không nên giả định hai API khác nhau luôn chia sẻ cùng một buffer hoặc tự động đồng bộ với nhau. Cần kiểm tra semantics của filesystem, OS và API.

## 18. Đo lường và chẩn đoán

Để biết buffer đang giúp hay làm hệ thống chậm, hãy đo nhiều lớp:

| Chỉ số | Cho biết điều gì? |
| --- | --- |
| **Buffer occupancy** | Mức sử dụng buffer theo thời gian |
| **Queue depth** | Số phần tử hoặc yêu cầu đang chờ |
| **Producer/consumer rate** | Tốc độ tạo và tiêu thụ dữ liệu |
| **Flush frequency** | Tần suất buffer được đẩy sang lớp tiếp theo |
| **Batch size** | Số byte/record trung bình trong mỗi lần chuyển giao |
| **Copy bytes / copy count** | Lượng dữ liệu và số lần sao chép |
| **I/O throughput** | Dữ liệu đọc/ghi mỗi giây |
| **I/O latency p50/p95/p99** | Độ trễ thao tác ở các phân vị |
| **Blocked time / would-block count** | Mức độ producer hoặc consumer bị chặn |
| **Dropped/rejected records** | Dữ liệu bị loại do buffer đầy hoặc chính sách tải |
| **Dirty page/writeback metrics** | Dữ liệu kernel đang chờ ghi lại |
| **Device queue/cache metrics** | Tình trạng hàng đợi và cache ở thiết bị nếu có metric |

### Quy trình điều tra

1. Xác định API và các lớp buffer thực sự có trong đường I/O.
2. Đo kích thước và occupancy của từng buffer quan sát được.
3. So sánh tốc độ producer với consumer để tìm nơi backlog tăng.
4. Kiểm tra số lần gọi API/system call và kích thước mỗi lần đọc/ghi.
5. Đo thời gian copy, parse, flush, sync và chờ completion riêng biệt.
6. Theo dõi partial I/O, would-block, timeout và lỗi.
7. Đánh giá memory footprint khi tải tăng và khi consumer bị chậm.
8. Thử thay đổi một yếu tố như buffer size, batch size hoặc concurrency limit rồi benchmark lại.

Nếu buffer occupancy tăng liên tục, tăng kích thước buffer chỉ trì hoãn thời điểm đầy. Cần xử lý nguyên nhân consumer không theo kịp hoặc giới hạn tốc độ producer.

## 19. Ví dụ thực tế

### Ví dụ A — Ghi log theo dòng

Ứng dụng ghi từng log event. Nếu mỗi event đều gọi xuống kernel, overhead có thể cao. Một stream buffer có thể gom nhiều dòng trước khi ghi.

Nếu log cần xuất hiện ngay trên console khi có lỗi, line buffering hoặc flush có chủ đích có thể phù hợp. Nếu log được ghi theo batch vào tệp, block buffering có thể tăng throughput. Với log cần durability sau mỗi giao dịch, phải xem xét sync riêng; flush thư viện là chưa đủ.

### Ví dụ B — Sao chép tệp lớn

Ứng dụng đọc và ghi theo từng khối. Buffer quá nhỏ làm tăng số lần gọi I/O; buffer quá lớn chiếm RAM và có thể làm tăng latency. Page cache của OS có thể tham gia cả đường đọc và ghi.

Cần đo throughput, cache state, kích thước block, CPU copy và yêu cầu sync. Nếu chỉ cần sao chép tệp, API copy chuyên dụng hoặc cơ chế kernel-assisted có thể giảm copy, tùy nền tảng.

### Ví dụ C — Máy chủ nhận message qua socket

Kernel receive buffer giữ dữ liệu đã tới; runtime có thể đọc vào application buffer; parser chờ đủ header và payload mới xử lý message.

Một lần read có thể chỉ nhận một phần message hoặc nhiều message. Ứng dụng cần framing, giới hạn kích thước message và backpressure khi consumer xử lý chậm.

### Ví dụ D — Pipeline camera hoặc âm thanh

Thiết bị tạo frame/sample theo nhịp. Driver hoặc runtime đưa dữ liệu vào buffer queue; ứng dụng xử lý từng frame rồi trả buffer.

Nếu xử lý chậm, queue tăng và latency tích lũy. Double buffering hoặc pool có thể giúp chồng lấp nhận và xử lý, nhưng cần chính sách drop frame, giảm tốc hoặc tăng năng lực consumer phù hợp với yêu cầu.

### Ví dụ E — I/O bất đồng bộ với buffer pool

Ứng dụng gửi nhiều yêu cầu đọc bất đồng bộ bằng các buffer lấy từ pool. Mỗi buffer chỉ được trả lại sau khi completion tương ứng tới. Nếu trả buffer sớm, yêu cầu đang chạy có thể ghi dữ liệu vào vùng đã được cấp cho request khác, gây hỏng dữ liệu khó tái hiện.

## 20. Nguyên tắc thực hành

1. **Vẽ đường đi dữ liệu:** xác định buffer nào thuộc ứng dụng, runtime, kernel, driver và thiết bị.
2. **Phân biệt buffer với cache:** buffer chờ chuyển giao; cache giữ dữ liệu để tái sử dụng.
3. **Xác định semantics flush:** biết flush chỉ đẩy dữ liệu tới lớp nào.
4. **Tách flush khỏi durability:** dùng sync/flush theo hợp đồng OS và thiết bị khi cần bảo đảm lưu trữ.
5. **Xử lý partial I/O:** luôn kiểm tra số byte thực tế và trạng thái trả về.
6. **Đặt giới hạn buffer/queue:** tránh tăng RAM vô hạn khi producer nhanh hơn consumer.
7. **Quản lý ownership và lifetime:** không sửa, giải phóng hoặc tái sử dụng buffer trước khi consumer/I/O hoàn tất.
8. **Đo copy và batching:** giảm số lần gọi hoặc copy chỉ khi không làm latency và memory footprint xấu đi.
9. **Tôn trọng DMA và alignment:** theo đúng hợp đồng driver/device; không suy ra zero-copy tuyệt đối.
10. **Benchmark trên thiết bị thật:** page cache, controller cache, filesystem và driver ảnh hưởng kết quả.

## 21. Bài tập tự kiểm tra

**Câu 1.** Vì sao một hệ thống thường có nhiều lớp buffer?

**Gợi ý trả lời:** Các thành phần có tốc độ, kích thước dữ liệu và đơn vị xử lý khác nhau; buffer giúp gom dữ liệu, giảm số lần chuyển giao và hấp thụ dao động ngắn.

**Câu 2.** Buffer khác cache ở mục tiêu chính nào?

**Gợi ý trả lời:** Buffer giữ dữ liệu tạm để chuyển giao hoặc xử lý; cache giữ bản sao để phục vụ truy cập lặp nhanh hơn.

**Câu 3.** Flush buffer của thư viện có bảo đảm dữ liệu đã nằm trên thiết bị lưu trữ không?

**Gợi ý trả lời:** Không. Nó có thể chỉ đẩy dữ liệu xuống kernel; còn writeback, driver và cache thiết bị.

**Câu 4.** Vì sao một lần read có thể trả ít byte hơn số byte yêu cầu?

**Gợi ý trả lời:** Stream có thể chỉ có một phần dữ liệu sẵn sàng, đã tới EOF, bị interrupt hoặc API chỉ hoàn tất một phần.

**Câu 5.** Buffer vô hạn có giải quyết được consumer chậm không?

**Gợi ý trả lời:** Không. Nó chỉ trì hoãn thời điểm đầy và có thể làm RAM tăng tới mức cạn tài nguyên. Cần backpressure hoặc giới hạn tải.

**Câu 6.** Zero-copy có nghĩa không có bất kỳ lần sao chép nào trong toàn bộ hệ thống không?

**Gợi ý trả lời:** Không. Nó thường chỉ giảm một số lần copy cụ thể; alignment, chuyển đổi dữ liệu, driver hoặc thiết bị vẫn có thể cần copy.

**Câu 7.** Vì sao không được trả buffer về pool ngay sau khi gửi yêu cầu I/O bất đồng bộ?

**Gợi ý trả lời:** Kernel hoặc thiết bị có thể vẫn đang sử dụng buffer. Chỉ trả lại sau completion hoặc theo hợp đồng API.

**Câu 8.** Khi buffer occupancy tăng liên tục, nên chỉ tăng kích thước buffer không?

**Gợi ý trả lời:** Không. Cần so sánh producer/consumer rate, tìm nút thắt, đặt backpressure và chỉ điều chỉnh kích thước sau khi đo.

**Câu 9.** Vì sao cùng một tệp có thể đọc nhanh hơn ở lần thứ hai?

**Gợi ý trả lời:** Dữ liệu có thể đã nằm trong page cache hoặc cache của thư viện/ứng dụng, giảm nhu cầu truy cập thiết bị.

## 22. Ghi nhớ

Buffer có thể xuất hiện ở ứng dụng, runtime/thư viện, kernel, driver và thiết bị. Mỗi lớp phục vụ mục tiêu riêng như gom dữ liệu, giảm số lần chuyển giao, hấp thụ chênh lệch tốc độ hoặc quản lý I/O. Nhiều lớp buffer không nhất thiết đồng nghĩa với nhiều lần copy; DMA và zero-copy có thể giảm một số lần chuyển dữ liệu nhưng vẫn cần quản lý lifetime, ownership, alignment và đồng bộ.

Hãy phân biệt **buffering, caching, flush, sync và durability**. Flush một lớp chỉ nói dữ liệu được đẩy sang lớp tiếp theo theo hợp đồng của API; nó không tự chứng minh dữ liệu đã bền vững trên thiết bị. Buffer phải có giới hạn, xử lý partial I/O và backpressure, đồng thời chỉ được tái sử dụng khi mọi thao tác đọc/ghi liên quan đã hoàn tất.
