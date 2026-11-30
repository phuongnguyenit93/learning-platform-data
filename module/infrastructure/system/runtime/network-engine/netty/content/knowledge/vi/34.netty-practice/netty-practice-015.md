# Rà soát giao thức, tài nguyên và viết runbook vận hành

Một client/server Netty chạy được đường đi thành công vẫn có thể thất bại khi nhận frame sai, gặp khách đọc chậm, mất kết nối giữa request, hoặc dừng trong lúc reconnect. Bài thực hành này đưa thiết kế từ trạng thái “đã chạy thử” đến trạng thái có thể giải thích, kiểm chứng và vận hành: giao thức được mô tả rõ, tài nguyên có chủ sở hữu, lỗi có chính sách xử lý, và người trực có runbook để hành động dựa trên bằng chứng.

Ba đầu ra cần tạo là:

1. **Hợp đồng giao thức:** hai phía thống nhất byte trên đường truyền, thứ tự trạng thái và ý nghĩa kết quả.
2. **Bản kiểm kê tài nguyên:** xác định phạm vi, giới hạn, quyền sở hữu và đường cleanup của từng loại tài nguyên.
3. **Runbook vận hành:** hướng dẫn phát hiện, khoanh vùng, giảm tác động và xác minh phục hồi cho những sự cố có khả năng xảy ra.

Bài tập lấy một dịch vụ TCP bất đồng bộ có TLS tùy chọn làm ví dụ. Các nguyên tắc áp dụng cho hệ thống Netty khác, nhưng phần giao nhận và xử lý lỗi phải điều chỉnh nếu dùng UDP hoặc một giao thức có sẵn như HTTP. Không đưa tiền tố độ dài riêng vào một giao thức chuẩn trừ khi chính đặc tả của giao thức đó yêu cầu.

## 1. Xác định đối tượng sẽ được rà soát

Trước khi đọc từng handler, ghi lại bức tranh hệ thống ở mức đủ để một người khác hiểu request đi đâu:

```mermaid
flowchart LR
    C[Client và bảng request đang chờ] --> NET[Mạng TCP]
    NET --> TLS[TLS nếu bật]
    TLS --> FRAME[Giải mã frame có giới hạn]
    FRAME --> PROTO[Kiểm tra và giải mã giao thức]
    PROTO --> ADMIT[Giới hạn và nhận công việc]
    ADMIT --> WORK[Thực thi nghiệp vụ]
    WORK --> OUT[Mã hóa và điều tiết ghi]
    OUT --> NET
```

Các câu hỏi phải có câu trả lời cụ thể:

- Ai là client, ai là server, ai khởi tạo kết nối?
- Có bao nhiêu kết nối và request đang xử lý được phép tồn tại cùng lúc?
- Một kết nối có thể mang nhiều request đồng thời hay phải xử lý tuần tự?
- TLS kết thúc ở Netty hay ở một thành phần phía trước?
- Handler nào chạy trên event loop, handler nào chạy trên executor khác?
- Dịch vụ bên ngoài nào có thể làm đường xử lý chậm hoặc thất bại?
- Một instance dừng có ảnh hưởng đến event loop group hay executor dùng chung không?

Vẽ cả đường request thành công, đường lỗi và đường đóng kết nối. Sơ đồ chỉ có mũi tên chiều đi mà không có timeout, từ chối hoặc cleanup thường bỏ sót phần gây sự cố thực tế.

### Chốt phiên bản và cấu hình hiệu lực

Ghi phiên bản ứng dụng, JDK, Netty, transport, TLS provider và cấu hình triển khai. Phân biệt giá trị mặc định, giá trị mong muốn và giá trị thực sự được áp dụng.

Ví dụ, tài liệu ghi giới hạn frame 1 MiB nhưng decoder khởi tạo với 8 MiB là một sai lệch cần giải quyết. Runbook không được giả định rằng người trực biết giá trị nào đang chạy chỉ từ một đoạn cấu hình trong kho mã.

## 2. Viết hợp đồng giao thức trước khi rà code

Giao thức là cam kết giữa hai phía. Tên lớp Java hoặc chữ ký handler không đủ mô tả cam kết đó.

Một bảng giao thức tối thiểu cần nêu:

| Mục | Nội dung cần chốt |
|---|---|
| Transport | TCP hoặc UDP; địa chỉ, cổng và cách thiết lập kết nối |
| Framing | Cách xác định một thông điệp, byte order, giới hạn tối đa |
| Phiên bản | Cách nhận biết và xử lý phiên bản chưa hỗ trợ |
| Kiểu thông điệp | Request, response, error, heartbeat và các loại được phép |
| Trường định danh | Kiểu, phạm vi duy nhất và thời gian được phép tái sử dụng request ID |
| Mã hóa nội dung | Binary, UTF-8 hoặc định dạng cụ thể; quy tắc nội dung không hợp lệ |
| Trạng thái kết nối | Trước/sau handshake, xác thực, trạng thái dừng |
| Thứ tự | Phản hồi theo thứ tự hay có thể đảo thứ tự giữa các request |
| Timeout | Mốc bắt đầu, deadline và ý nghĩa khi hết hạn |
| Retry | Trường hợp được retry, giới hạn và yêu cầu idempotency |
| Giới hạn | Kích thước, số request đang chờ, tốc độ và hàng đợi |
| Lỗi | Error response hay đóng kết nối; có giữ được ranh giới frame hay không |

### Ví dụ hợp đồng TCP cho bài tập

Dùng một giao thức nhị phân nhỏ, mỗi frame gồm:

```text
[length: uint32, big-endian][payload: length byte]

payload:
[version: uint8]
[opcode: uint8]
[flags: uint16, big-endian]
[requestId: uint64, big-endian]
[body: các byte còn lại]
```

Quy ước cho ví dụ:

- `length` chỉ tính payload, không tính bốn byte tiền tố.
- Payload có tối thiểu 12 byte và tối đa 1.048.576 byte, tương đương 1 MiB.
- Tổng frame lớn nhất trên tầng giao thức là 1.048.580 byte.
- `version = 1` là phiên bản được hỗ trợ.
- `opcode` có ba giá trị trong bài tập: `0x01` là request ECHO, `0x02` là response ECHO, `0x7F` là error response.
- `flags = 0` trong phiên bản này; bit chưa định nghĩa không được tự diễn giải.
- `requestId = 0` được dành riêng; request hợp lệ phải có ID khác 0 và không trùng với một request còn đang chờ trên cùng kết nối.
- ECHO response giữ nguyên ID và body của request.
- Phản hồi giữa các request có thể đảo thứ tự; client ghép bằng ID.
- Body ECHO là byte tùy ý, không tự giải mã thành chuỗi.
- Body error có định dạng riêng được hai phía thống nhất, chẳng hạn mã lỗi số cùng thông điệp UTF-8 có giới hạn; không trả stack trace nội bộ.

`uint64` là cách diễn giải trên đường truyền. Java dùng `long` có dấu để giữ cùng 64 bit; nếu cần hiển thị giá trị unsigned phải dùng cách biểu diễn phù hợp. Một lựa chọn đơn giản khác là giới hạn không gian ID của client trong miền số dương và quy định rõ điều đó trong đặc tả.

Không cần chọn giao thức này cho sản phẩm thật. Mục đích của bảng là làm cho những giả định ngầm trở thành điều có thể đối chiếu và kiểm thử.

## 3. Rà framing, parser và trạng thái kết nối

TCP bảo toàn thứ tự byte, không bảo toàn ranh giới mỗi lần `write()`. Một frame có thể đến qua nhiều lần đọc, và nhiều frame có thể đến trong cùng một lần đọc. Parser phải xử lý cả hai trường hợp.

Với hợp đồng trên, phần tách frame có thể cấu hình như sau:

```java
static final int MAX_PAYLOAD = 1024 * 1024;
static final int LENGTH_BYTES = 4;

// length = số byte payload; đầu ra đã bỏ tiền tố 4 byte.
new LengthFieldBasedFrameDecoder(
    MAX_PAYLOAD + LENGTH_BYTES,
    0,
    LENGTH_BYTES,
    0,
    LENGTH_BYTES,
    true
);
```

Ở cấu hình này, `maxFrameLength` tính toàn bộ frame theo phép tính của decoder, nên bao gồm bốn byte tiền tố. Tham số cuối chọn báo lỗi sớm khi phát hiện frame quá lớn. Tầng xử lý ngoại lệ vẫn phải có chính sách cụ thể, ví dụ ghi nhận metric rồi đóng kết nối khi nhận `TooLongFrameException`.

Sau khi tách frame, parser giao thức còn phải kiểm tra tối thiểu 12 byte, phiên bản, opcode, flags, request ID và giới hạn body riêng nếu có. Decoder độ dài không biết body là JSON hợp lệ hay một thông điệp nghiệp vụ có ý nghĩa.

### Những trường hợp phải duyệt bằng byte cụ thể

| Đầu vào | Cần xác minh |
|---|---|
| Chưa đủ bốn byte length | Chờ thêm byte, không đọc vượt phần có sẵn |
| Đủ length nhưng thiếu payload | Chưa phát thông điệp hoàn chỉnh |
| Hai frame liền nhau | Phát đúng hai thông điệp và không lẫn request ID |
| `length < 12` | Parser từ chối theo hợp đồng |
| `length` vượt giới hạn | Không cấp phát một body khổng lồ theo dữ liệu không tin cậy |
| Phiên bản/opcode không hỗ trợ | Xử lý lỗi nhất quán; không tiếp tục với giả định sai |
| Flags có bit chưa định nghĩa | Áp dụng chính sách đã ghi trong đặc tả |
| Kết nối đóng giữa frame | Dọn phần tích lũy và phân loại request bị ảnh hưởng |

Khi đã mất đồng bộ ranh giới frame, tiếp tục đọc như chưa có gì xảy ra thường không an toàn. Với giao thức ví dụ, có thể chọn đóng kết nối cho lỗi framing hoặc header không hợp lệ. Với lỗi nghiệp vụ trên một request hợp lệ, có thể trả error response và giữ kết nối. Chính sách phải được thống nhất, thay vì phụ thuộc handler nào bắt ngoại lệ trước.

### Trạng thái và thứ tự pipeline

Một kết nối có thể chuyển qua các trạng thái:

```text
CONNECTING -> TLS_HANDSHAKE -> READY -> DRAINING -> CLOSED
                     \-> FAILED
```

Nếu có xác thực ở tầng ứng dụng, thêm trạng thái xác thực trước `READY`. Chỉ nhận request nghiệp vụ ở những trạng thái được phép. `channelActive` phản ánh channel đã active; khi dùng TLS, nó không tự chứng minh TLS handshake và xác minh danh tính đã thành công.

Pipeline cần có thứ tự hợp lý theo chiều dữ liệu:

```text
inbound:  TLS -> frame decoder -> message decoder -> admission -> business
outbound: business -> message encoder -> length encoder -> TLS
```

Inbound và outbound duyệt pipeline theo hai chiều khác nhau. Ngoài thứ tự add handler, vị trí gọi `ctx.write()` hoặc `channel.write()` còn quyết định outbound event bắt đầu duyệt từ đâu. Rà đường đi thực tế để chắc rằng encoder độ dài và TLS không bị bỏ qua.

Handler có trạng thái tích lũy, trạng thái xác thực hoặc thông tin session cần được tạo riêng cho channel. `@Sharable` là hợp đồng thiết kế của handler, không phải cơ chế đồng bộ tự động.

## 4. Rà request, timeout và retry

Một request gửi đi có thể kết thúc bằng thành công, error response, timeout, lỗi ghi, mất kết nối hoặc bị hủy. Mỗi request chỉ được có một kết quả kết thúc đối với API của client.

### Bảng chuyển trạng thái tối thiểu

| Sự kiện | Hành động ở client |
|---|---|
| Nhận response hợp lệ với ID đang chờ | Xóa khỏi bảng pending, hủy timeout, hoàn tất kết quả |
| Nhận error response với ID đang chờ | Xóa pending, hủy timeout, hoàn tất bằng lỗi ứng dụng |
| Deadline hết hạn | Xóa pending và báo timeout đúng một lần |
| Ghi thất bại | Hoàn tất request liên quan bằng lỗi nếu nó còn pending |
| Channel đóng | Thất bại hóa các request còn chờ của channel |
| Response đến sau timeout | Ghi nhận phản hồi muộn, không hoàn tất thành công lần nữa |
| ID không xác định hoặc response trùng | Áp dụng chính sách giao thức và metric đã quy định |

Nếu timeout và response có thể được xử lý từ hai luồng, thao tác giành quyền kết thúc phải an toàn. Một cách đơn giản là điều phối trạng thái request trên event loop của channel. Nếu không thể làm vậy, cần cấu trúc đồng thời và một thao tác chuyển trạng thái kết thúc có tính nguyên tử.

Bảng pending phải có giới hạn. Không có giới hạn đồng nghĩa một phía phản hồi chậm có thể giữ promise, timeout task và dữ liệu của ứng dụng vô hạn.

### Timeout không chứng minh request chưa được thực thi

Nếu client hết hạn sau khi gửi, server có thể đã nhận và hoàn thành công việc nhưng response bị trễ hoặc bị mất do kết nối đóng. Retry mù một thao tác tạo giao dịch có thể thực hiện tác động hai lần.

Runbook cần phân biệt:

- Request không được nhận vào xử lý tại client.
- Ghi thất bại với thông tin hiện có.
- Không biết server đã thực thi hay chưa.
- Server trả lỗi xác định.
- Server trả kết quả thành công.

Request ID dùng để ghép phản hồi trên kết nối không tự tạo ra idempotency xuyên reconnect. Nếu nghiệp vụ cần retry an toàn, thiết kế khóa idempotency, miền duy nhất, nơi lưu kết quả và thời gian lưu phù hợp. Nêu rõ hành vi khi hết thời gian lưu.

### Định nghĩa timeout theo giai đoạn

Không dùng một timeout chung rồi gọi mọi lỗi là “mạng chậm”. Cần phân biệt connect, TLS handshake, xác thực, deadline request, idle và drain khi dừng. Với phép đo khoảng thời gian trong một JVM, dùng nguồn thời gian đơn điệu; không trừ mốc đơn điệu giữa hai máy.

Heartbeat cũng cần định nghĩa. Không nhận được ứng dụng data trong một khoảng thời gian không luôn có nghĩa peer chết; có thể giao thức cho phép kết nối nhàn rỗi. Nếu gửi heartbeat, phải chốt thế nào là phản hồi hợp lệ và khi nào quyết định đóng/reconnect.

## 5. Kiểm kê tài nguyên và quyền sở hữu

Một bản kiểm kê hữu ích ghi cả tài nguyên “lớn” như thread pool và tài nguyên giữ gián tiếp như promise, timeout task, buffer trong queue.

| Tài nguyên | Chủ sở hữu ví dụ | Giới hạn hoặc chính sách | Cleanup |
|---|---|---|---|
| Listener channel | Server instance | Số cổng và địa chỉ bind | Đóng khi ngừng nhận kết nối |
| Accepted channel | Server instance hoặc session manager | Tổng kết nối và kết nối theo tenant | Đóng khi phiên kết thúc hoặc server dừng |
| Client channel/connect attempt | Client instance | Số kết nối và số connect đồng thời | Đóng hoặc hủy theo trạng thái dừng |
| `EventLoopGroup` | Application runtime | Ngân sách luồng và transport tương thích | Owner shutdown sau các bên mượn |
| Executor nghiệp vụ | Application runtime hoặc miền cách ly | Worker, queue, chính sách từ chối | Dừng sau công việc phụ thuộc |
| `ByteBuf` | Thành phần đang giữ reference | Kích thước, số buffer, thời gian giữ | Release theo từng reference |
| Pending request | Client instance | Tổng số và deadline | Xóa, hủy timer, hoàn tất đúng một lần |
| Reconnect/heartbeat task | Instance hoặc channel | Một lịch hợp lệ theo chính sách | Hủy và ngăn callback đặt lịch tiếp |
| `SslContext` | TLS configuration owner | Theo chính sách chứng chỉ/trust | Theo API provider và vòng đời thực tế |
| `SslHandler`/engine | Một kết nối | Một bộ trạng thái cho kết nối | Theo pipeline/kết nối |
| Dữ liệu session/cache | Session hoặc cache owner | TTL, kích thước, eviction | Xóa và giải phóng tài nguyên bên trong |

Một object được truyền qua constructor có thể là tài nguyên mượn. Hãy ghi rõ hợp đồng. Một client được mượn group chung không được shutdown group khi riêng nó dừng hoặc kết nối lỗi.

### ByteBuf: duyệt từng nhánh của dòng dữ liệu

Vẽ đường đi của một buffer:

```text
allocate/read -> parse -> forward hoặc retain -> xử lý -> write/release
                         \-> lỗi/từ chối/hủy -> cleanup
```

Với mỗi điểm giữ dữ liệu, trả lời:

1. Có giữ quá thời gian callback hiện tại không?
2. Có tạo thêm một bên sở hữu reference không?
3. Bên nhận có tự release theo hợp đồng handler/pipeline không?
4. Nhánh executor từ chối, request timeout hoặc channel đóng giải phóng ở đâu?
5. Có release trùng vì cả callback và `finally` cùng xử lý một reference không?

`SimpleChannelInboundHandler` mặc định auto-release thông điệp đã nhận xử lý. Nếu giữ buffer để làm việc sau callback, cần quyền sở hữu bổ sung hợp lệ. `ChannelInboundHandlerAdapter` không tự thực hiện cùng cơ chế auto-release; handler tiêu thụ một message phải quản lý nghĩa vụ của mình hoặc chuyển tiếp message đúng hợp đồng.

Khi chuyển một message outbound cho pipeline, không release thêm chính reference đã chuyển chỉ vì write future hoàn tất. Nếu cần giữ cho mục đích khác, bên giữ phải có quyền sở hữu riêng.

`retain()` giải quyết số reference, không làm buffer an toàn cho nhiều luồng cùng sửa. Slice và duplicate có thể chia sẻ vùng nhớ; retained variant vẫn chia sẻ dữ liệu dù giữ thêm reference. Nếu thiết kế cần dữ liệu độc lập, cân nhắc copy và ghi nhận chi phí bộ nhớ/CPU tương ứng.

### Offload ra executor không kết thúc trách nhiệm vòng đời

Đưa nghiệp vụ chặn ra khỏi event loop là cần thiết khi nghiệp vụ có thao tác chặn, nhưng phải thêm giới hạn và cleanup cho executor:

- Task được nhận vào queue có còn hữu ích khi deadline đã hết không?
- Queue đầy thì trả lỗi, đóng kết nối hay giảm tốc?
- Task giữ buffer nào và ai release khi bị từ chối?
- Khi task hoàn tất sau channel đóng, kết quả được hủy hoặc giải phóng ra sao?
- Tác vụ trở về event loop bị từ chối lúc shutdown thì ai hoàn tất promise?

Không đặt lời gọi database đồng bộ, `sleep`, chờ future hoặc ghi file chậm trên event loop. Một event loop thường phục vụ nhiều channel, nên một handler bị chặn có thể gây trễ trên nhiều kết nối.

## 6. Kiểm tra giới hạn và backpressure

`WRITE_BUFFER_WATER_MARK` làm thay đổi trạng thái writable theo lượng ghi đang chờ. Nó không phải giới hạn cứng tự từ chối mọi lệnh ghi sau ngưỡng. Nếu producer bỏ qua tín hiệu và tiếp tục tạo message, bộ nhớ vẫn có thể tăng.

Bản rà soát cần xác định một chính sách cho từng tầng:

| Tầng | Ví dụ giới hạn | Phản ứng khi chạm giới hạn |
|---|---|---|
| Kết nối | Tổng và theo nguồn/tenant | Từ chối nhận thêm theo chính sách |
| Frame | Payload tối đa | Đóng hoặc lỗi theo giao thức |
| Pending client | Số request đang chờ | Từ chối sớm hoặc queue có giới hạn |
| Nghiệp vụ | Worker và số task xếp hàng | Trả lỗi quá tải, giảm nhận công việc |
| Ghi outbound | Queue ứng dụng và trạng thái writable | Tạm ngừng producer, giảm tốc hoặc ngắt khách chậm |
| Reconnect | Backoff, jitter, số lần đồng thời | Không tạo bão kết nối khi dịch vụ phục hồi |
| Toàn tiến trình | Direct memory, heap, CPU, file descriptor | Cảnh báo, giảm nhận tải hoặc scale theo kế hoạch |

`AUTO_READ = false` có thể là một phần của cơ chế điều tiết inbound. Nó không trực tiếp giới hạn outbound và không thu hồi dữ liệu đã nằm trong queue. Nếu dùng, phải xác định ai bật lại đọc và kiểm tra giao thức có bị kẹt vì đang chờ một thông điệp điều khiển hay không.

Giới hạn theo channel cũng chưa đủ. Nhiều channel mỗi cái giữ một lượng vừa phải vẫn có thể vượt ngân sách toàn tiến trình. Cần cả giới hạn cục bộ và tổng.

## 7. Rà TLS và dữ liệu vận hành

Nếu TLS kết thúc tại Netty, kiểm tra:

- Ai cung cấp và cập nhật chứng chỉ, private key và trust material?
- Client có kiểm tra danh tính peer theo yêu cầu, ngoài việc xác minh chuỗi chứng chỉ không?
- Nếu có mTLS, quy tắc nhận diện và phân quyền client là gì?
- Có handshake timeout và metric kết quả handshake không?
- Mỗi channel có `SslHandler`/engine riêng không?
- Cập nhật chứng chỉ ảnh hưởng đến kết nối mới và kết nối đang mở như thế nào?
- Khi dùng tài nguyên TLS native có reference counting, ai giữ và giải phóng phần ownership tương ứng?

Không khắc phục lỗi TLS bằng cách tắt xác minh chứng chỉ hoặc hostname trong cấu hình chạy thật. Runbook cần dẫn tới chuỗi tin cậy, danh tính, thời gian hiệu lực, thời gian hệ thống và cấu hình đã triển khai.

Log không được chứa private key, token, mật khẩu hoặc body nhạy cảm. Với payload binary, ghi opcode, kích thước, request ID và mã lỗi thường hữu ích hơn dump toàn bộ dữ liệu. Request ID là công cụ tương quan; vẫn cần xem chính sách dữ liệu khi ID có thể gắn với người dùng hoặc giao dịch.

Giới hạn cả lượng log của một lỗi lặp nhanh. Nếu mỗi frame sai tạo một stack trace lớn, một kết nối lỗi có thể làm đầy ổ đĩa hoặc tăng chi phí I/O trong lúc hệ thống đang quá tải.

## 8. Rà vòng đời khởi động và dừng

Một server “đã bind” chưa chắc đã sẵn sàng nhận nghiệp vụ. Readiness cần phản ánh những điều kiện tối thiểu đã xác định, chẳng hạn cấu hình hợp lệ, pipeline sẵn sàng và phụ thuộc bắt buộc có thể phục vụ.

Phân biệt:

- **Liveness:** tiến trình còn hoạt động theo định nghĩa của hệ thống giám sát.
- **Readiness:** có nên đưa công việc mới đến instance này hay không.
- **Drain:** instance ngừng nhận việc mới và xử lý công việc còn lại trong giới hạn thời gian.
- **Termination:** channel, task và tài nguyên do instance sở hữu đã được cleanup theo hợp đồng.

### Trình tự dừng có thể dùng làm cơ sở

1. Chuyển trạng thái sang dừng để chặn connect/reconnect và request mới.
2. Gỡ readiness hoặc ngừng điều phối tải mới theo cơ chế triển khai thực tế.
3. Đóng listener và gửi thông báo dừng theo giao thức nếu giao thức hỗ trợ.
4. Drain request trong thời hạn; khi hết hạn, hoàn tất các request còn lại bằng lỗi xác định ở phía ứng dụng.
5. Đóng các channel thuộc instance, bao gồm channel đang connect.
6. Hủy timer và task không còn hữu ích; release dữ liệu còn giữ.
7. Dừng executor và group do đúng thành phần này sở hữu, theo thứ tự phụ thuộc.
8. Chờ các future kết thúc trên luồng điều phối phù hợp và ghi kết quả shutdown.

Không gọi `sync()` hoặc chờ termination ngay trên event loop đang cần thực hiện cleanup. Dùng phối hợp bất đồng bộ trong callback, hoặc chờ trên luồng quản lý độc lập.

`shutdownGracefully()` của event loop group không tự biết điều kiện hoàn tất nghiệp vụ và không thay thế việc dừng các bên sử dụng group. Nếu group dùng chung, shutdown nó chỉ sau khi tất cả instance mượn group đã dừng.

### Race cần kiểm tra

- Stop xảy ra giữa lúc tạo channel và ghi nhận channel vào tập quản lý.
- Reconnect callback đã bắt đầu trước khi timer bị hủy.
- Response đến cùng lúc deadline hết hạn.
- Task nghiệp vụ hoàn tất sau khi channel đã đóng.
- Khởi tạo tài nguyên thứ hai thất bại sau khi tài nguyên thứ nhất đã hoạt động.

Chỉ kiểm tra `stopping` một lần rồi thực hiện nhiều thao tác không phối hợp có thể vẫn để lọt công việc mới. Chọn một cơ chế nhất quán, chẳng hạn điều phối vòng đời trên một executor hoặc đồng bộ hóa các bước tạo/ghi nhận/dừng cần tính nguyên tử.

## 9. Bộ kiểm chứng trước khi bàn giao

Không cần viết nhiều kiểm thử giống nhau. Chọn các tình huống chứng minh những cam kết dễ bị phá vỡ.

| Nhóm | Tình huống | Bằng chứng cần có |
|---|---|---|
| Framing | Header/payload bị chia nhỏ; hai frame cùng lần đọc | Đúng số message, đúng nội dung, không đọc sớm |
| Parser | Payload ngắn, version/opcode/flags sai | Mã lỗi hoặc đóng kết nối đúng hợp đồng |
| Giới hạn | Frame quá lớn, queue đầy, quá nhiều pending | Không nhận công việc vô hạn; metric đúng |
| Request | Timeout sát response, response muộn, ID trùng | Mỗi request kết thúc một lần; pending được xóa |
| Buffer | Thành công, lỗi, hủy, executor từ chối | Reference được giải phóng theo ownership |
| TLS | Danh tính đúng/sai, trust sai, handshake chậm | Chấp nhận/từ chối đúng và có phân loại lỗi |
| Quá tải | Khách đọc chậm, nghiệp vụ chậm | Bộ nhớ có giới hạn và cơ chế phục hồi |
| Vòng đời | Stop khi connect/reconnect, stop hai lần | Không còn tài nguyên bị bỏ sót |
| Chia sẻ | Dừng A khi B mượn cùng group | B tiếp tục hoạt động |
| Mạng thật | Ngắt kết nối, thay đổi độ trễ có kiểm soát | Phân loại request và reconnect đúng chính sách |

### Ví dụ EmbeddedChannel cho frame bị chia nhỏ

Ví dụ dùng JUnit 5 và Netty 4.1. Nó kiểm tra riêng framing: decoder chưa phát message khi thiếu payload, sau đó phát đúng payload khi đủ byte. Nó chưa kiểm tra parser của toàn bộ giao thức.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class FrameDecoderTest {
    @Test
    void waitsForTheWholeFrame() {
        int maxPayload = 1024 * 1024;
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                maxPayload + 4, 0, 4, 0, 4, true));

        // 12 byte header của payload và 3 byte body ECHO.
        byte[] payload = new byte[] {
            1, 1, 0, 0,
            0, 0, 0, 0, 0, 0, 0, 1,
            10, 20, 30
        };
        ByteBuf wire = Unpooled.buffer(4 + payload.length);
        ByteBuf decoded = null;
        try {
            wire.writeInt(payload.length).writeBytes(payload);

            // Chỉ chuyển 4 byte length và 1 byte payload trước.
            assertFalse(channel.writeInbound(wire.readRetainedSlice(5)));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(
                wire.readRetainedSlice(wire.readableBytes())));
            decoded = channel.readInbound();
            assertNotNull(decoded);
            assertArrayEquals(payload, ByteBufUtil.getBytes(decoded));
            assertNull(channel.readInbound());
        } finally {
            if (decoded != null) {
                decoded.release();
            }
            wire.release();
            channel.finishAndReleaseAll();
        }
    }
}
```

Các retained slice chuyển cho inbound pipeline có reference riêng. Buffer đọc ra khỏi inbound queue được kiểm thử sở hữu và release. Buffer gốc còn reference riêng nên cũng được release; những gì còn trong channel được dọn bằng `finishAndReleaseAll()`.

`EmbeddedChannel` hữu ích cho handler/codec và nhiều đường lỗi, nhưng không mô phỏng đầy đủ kernel, NIC, TLS deployment hay lịch thực thi của event loop ngoài môi trường tích hợp. Không dùng kết quả này để kết luận ứng dụng chịu được tải hoặc đã dừng hết thread thật.

Với trường hợp frame quá lớn hoặc parser lỗi, viết kiểm thử riêng theo hợp đồng ngoại lệ/đóng kết nối đã chọn. Khi một API nhận ownership của buffer, không thêm release vô điều kiện cho cùng reference trong `finally` của bên gửi.

## 10. Chuẩn bị quan sát để runbook có thể thực hiện

Một hướng dẫn “kiểm tra bộ nhớ” quá chung để người trực hành động. Cần chỉ rõ tên dashboard hoặc truy vấn, phạm vi metric, đơn vị và khoảng thời gian. Trong bài tập, có thể dùng tên logic, sau đó thay bằng liên kết và tên thực tế của môi trường triển khai.

Bộ quan sát tối thiểu nên bao gồm:

| Mảng | Chỉ số hoặc sự kiện |
|---|---|
| Lưu lượng | Kết nối active, connect/accept, request nhận và hoàn tất |
| Kết quả | Thành công, timeout, từ chối, lỗi giao thức, đóng bất thường |
| Độ trễ | Phân phối end-to-end và thời gian từng giai đoạn khi có |
| Pending | Request đang chờ, task trong queue, tuổi của công việc |
| Event loop | Độ trễ thực thi tác vụ nhẹ; quan sát thread khi cần |
| Outbound | Số lần/thời gian không writable; queue ứng dụng nếu có |
| Bộ nhớ | Heap, direct/allocator phù hợp, RSS, GC và xu hướng theo tải |
| TLS | Handshake thành công/thất bại, thời gian và phân loại nguyên nhân |
| Vòng đời | Trạng thái instance, reconnect, drain và thời gian shutdown |
| Hệ thống | CPU/quota, mạng, lỗi socket, file descriptor theo nền tảng |

Tên metric phụ thuộc triển khai. Không gọi một giá trị là “outbound bytes toàn hệ thống” nếu nó chỉ là bộ đếm của một channel. Không lấy trung bình p99 của nhiều instance rồi coi đó là p99 tổng; cần cách tổng hợp phân phối phù hợp.

### Tương quan và cardinality

Log sự kiện có thể chứa timestamp, mã instance, channel ID, request ID, peer đã được xử lý theo chính sách dữ liệu, opcode, mã lỗi và phiên bản cấu hình. Các trường này giúp nối đường đi của một sự cố.

Không dùng request ID hoặc channel ID làm label metric có số lượng tổ hợp tăng không giới hạn. Dùng log/tracing hoặc cơ chế tương quan phù hợp cho định danh chi tiết; metric nên có số chiều được kiểm soát.

### Ngưỡng cảnh báo cần đi kèm tải và mục tiêu

Không chọn một ngưỡng p99 hoặc direct memory tùy ý rồi áp dụng cho mọi dịch vụ. Xác định ngưỡng từ yêu cầu và baseline đã đo. Runbook cần ghi giá trị của môi trường cụ thể, cửa sổ đánh giá, điều kiện kích hoạt và điều kiện kết thúc sự cố.

Nên kết hợp tác động tới người dùng với tín hiệu nguyên nhân. Ví dụ, timeout tăng cùng pending tăng và event-loop lag giúp khoanh vùng hơn một cảnh báo CPU đứng riêng.

## 11. Cấu trúc một runbook có thể bàn giao

Runbook cần ngắn đủ để dùng trong sự cố nhưng đủ cụ thể để không phải đoán. Mỗi mục xử lý nên có một điểm vào, bằng chứng phân nhánh, hành động và điều kiện dừng hành động.

Mẫu cơ sở:

```text
Tên dịch vụ và phạm vi môi trường:
Chủ sở hữu, người trực và kênh escalation:
Phiên bản giao thức/cấu hình áp dụng:
Dashboard, log và nơi xem cấu hình hiệu lực:
Mục tiêu phục vụ và ngưỡng kích hoạt:

Triệu chứng/tác động:
Kiểm tra ban đầu theo thứ tự:
Các nhánh nguyên nhân và bằng chứng tương ứng:
Hành động giảm tác động, phạm vi ảnh hưởng:
Cách hoàn tác từng thay đổi:
Điều kiện xác minh đã phục hồi:
Khi nào dừng thử và chuyển cấp xử lý:
Thông tin cần lưu sau sự cố:
```

Các mục như dashboard, nhóm chịu trách nhiệm và lệnh quản lý deployment phải trỏ đến thông tin thật trước khi bàn giao. Bài tập không thể suy ra chúng từ thư viện Netty.

Một hành động thay đổi cấu hình phải có giá trị cũ, giá trị mới, instance áp dụng, thời điểm và người thực hiện. Đừng sửa nhiều biến cùng lúc nếu chưa có lý do khẩn cấp và khả năng theo dõi tác động.

## 12. Runbook: timeout hoặc độ trễ tăng

**Điểm vào:** tỷ lệ hoàn tất đúng hạn giảm hoặc độ trễ vượt ngưỡng đã chốt trong cửa sổ quan sát của dịch vụ.

### Kiểm tra ban đầu

1. Xác định phạm vi: mọi instance hay một instance, mọi client hay một nhóm, mọi opcode hay một nghiệp vụ.
2. Đối chiếu thời điểm thay đổi phiên bản, cấu hình, chứng chỉ, topology hoặc tải.
3. So tải đến, tải nhận xử lý, tải hoàn tất, pending và timeout. Nếu client cũng có queue, kiểm tra độ trễ trước khi gửi.
4. Tách connect/TLS timeout khỏi request timeout; xác định mốc thời gian đang được báo.
5. Kiểm tra máy phát tải hoặc phía client có tự bão hòa không.

### Các nhánh xử lý

| Bằng chứng | Giả thuyết cần kiểm tra | Hành động phù hợp theo kế hoạch đã chuẩn bị |
|---|---|---|
| Event-loop lag tăng, nhiều channel cùng chậm | Handler chặn, CPU thiếu, GC hoặc scheduling | Thu thập bằng chứng thread/CPU/GC; giảm nhận tải hoặc rollback thay đổi liên quan |
| Queue nghiệp vụ tăng, phụ thuộc chậm | Năng lực xử lý hoặc dịch vụ ngoài không theo kịp | Áp dụng giới hạn, timeout và từ chối sớm theo chính sách |
| Không writable kéo dài, peer đọc chậm | Dữ liệu phản hồi tích lũy | Dừng producer, giới hạn queue, xử lý khách chậm |
| Connect/TLS lỗi tăng nhưng handler ít tải | Vấn đề thiết lập hoặc danh tính kết nối | Chuyển sang runbook connect/TLS |
| Một client chậm, server bình thường | Client, đường mạng hoặc workload riêng | Kiểm tra phía client và tuyến mạng tương ứng |

Một stack trace tại một thời điểm không đủ chứng minh event loop bị chặn kéo dài. So sánh các mẫu theo thời gian và đối chiếu tác động. Việc event loop chờ trong selector khi ít tải cũng có thể là bình thường.

Không tăng số worker hoặc kéo dài timeout như phản xạ đầu tiên. Worker thêm không sửa handler chặn một kết nối, còn timeout dài hơn có thể giữ thêm pending và bộ nhớ. Chỉ áp dụng thay đổi đã có cơ sở và kế hoạch hoàn tác.

**Xác minh phục hồi:** tỷ lệ hoàn tất, độ trễ, tuổi queue và pending trở lại vùng chấp nhận dưới tải đại diện; không còn backlog tiếp tục tăng. Một lần request thành công chưa đủ để kết thúc sự cố.

## 13. Runbook: direct memory hoặc RSS tăng

**Điểm vào:** sử dụng bộ nhớ vượt ngưỡng của môi trường, tăng qua nhiều chu kỳ tải hoặc xuất hiện lỗi cấp phát.

### Phân biệt ba tình huống

1. **Bộ nhớ đang phục vụ công việc:** nhiều kết nối, request hoặc outbound message còn chờ.
2. **Pool giữ vùng nhớ để tái sử dụng:** sử dụng của tiến trình không giảm ngay sau khi tải giảm.
3. **Tài nguyên bị giữ ngoài ý định hoặc rò rỉ reference:** buffer, queue, cache hoặc task không được cleanup.

RSS tăng một mình không xác nhận leak `ByteBuf`; heap ổn định cũng không loại trừ vấn đề ngoài heap. Đối chiếu allocator metric, direct memory theo công cụ, số kết nối, pending, outbound queue và task queue.

### Các bước thực hiện

1. Chụp trạng thái metric và phiên bản/cấu hình trước khi thay đổi.
2. Kiểm tra bộ nhớ có tăng cùng tải rồi ổn định hay tiếp tục tăng khi tải đã giảm.
3. Xác định instance, channel nhóm hoặc nghiệp vụ giữ backlog lớn.
4. Rà đường giữ buffer qua executor, retry, cache, timeout và hủy tác vụ.
5. Nếu cần bật leak detection/profiling, dùng phạm vi và thời gian phù hợp; ghi lại overhead và khôi phục cấu hình quan sát sau khi đủ dữ liệu.
6. Giảm tác động bằng giới hạn đã thiết kế: giảm nhận tải, giới hạn pending/queue hoặc ngắt nhóm khách chậm theo chính sách.

Không gọi `release()` lên các buffer không rõ ownership để “giải phóng nhanh”. Việc này có thể chuyển sự cố bộ nhớ thành truy cập sau release hoặc giải phóng trùng.

Nếu phải restart để khôi phục khả năng phục vụ, lưu bằng chứng cần thiết trước khi mất trạng thái khi điều kiện cho phép, và restart có kiểm soát từng phần theo kế hoạch triển khai. Restart là biện pháp giảm tác động, không tự chứng minh nguyên nhân đã được sửa.

**Xác minh phục hồi:** bộ nhớ ổn định theo tải, pending và queue giảm có giới hạn, không có lỗi reference-count mới, và hệ thống duy trì trạng thái ổn định qua nhiều chu kỳ đại diện.

## 14. Runbook: lỗi giao thức hoặc lỗi ByteBuf

**Điểm vào:** tăng lỗi giải mã, frame quá lớn, phiên bản không hỗ trợ, `IllegalReferenceCountException` hoặc dữ liệu phản hồi sai.

### Lỗi giao thức

1. Xác định bên gửi và phiên bản giao thức/config của hai phía.
2. So framing, byte order, việc length có bao gồm header và giới hạn payload.
3. Kiểm tra dữ liệu được ghi nhận có qua đúng TLS termination và đúng cổng dịch vụ không.
4. Xem lỗi xảy ra từ đầu kết nối hay sau một số message; kiểm tra việc decoder có bị dùng chung sai phạm vi không.
5. Dùng một mẫu tối thiểu đã loại bỏ dữ liệu nhạy cảm để tái hiện trong kiểm thử codec.

Không tăng max frame chỉ để làm biến mất `TooLongFrameException`. Trước hết phải xác định đó là payload hợp lệ, sai giao thức, sai byte order hay dữ liệu không mong đợi. Nếu thực sự cần đổi giới hạn, đánh giá lại ngân sách bộ nhớ và tương thích của hai phía.

### Lỗi reference count

1. Xác định nơi nhận và nơi dùng buffer cuối cùng trong stack trace.
2. Rà hợp đồng auto-release của handler và điểm chuyển ownership cho pipeline.
3. Tìm phần xử lý bất đồng bộ dùng buffer sau callback.
4. Đối chiếu nhánh exception, timeout, executor từ chối và hủy tác vụ.
5. Tái hiện bằng đường đi nhỏ nhất; không thêm `retain()` rải rác chỉ để trì hoãn lỗi.

**Giảm tác động:** cô lập phiên bản client không tương thích, rollback phiên bản gây lỗi hoặc tạm ngừng đường xử lý bị ảnh hưởng theo cơ chế đã chuẩn bị.

**Xác minh phục hồi:** mẫu gây lỗi được xử lý đúng hợp đồng; các trường hợp chia/gộp frame, lỗi và cleanup đều qua kiểm chứng; metric lỗi không tiếp tục tăng dưới tải đại diện.

## 15. Runbook: lỗi connect, TLS hoặc bão reconnect

**Điểm vào:** số lần kết nối/handshake thất bại tăng, active channel dao động hoặc hệ thống tạo kết nối mới liên tục.

### Khoanh vùng theo giai đoạn

| Giai đoạn | Bằng chứng cần xem |
|---|---|
| Tìm địa chỉ | Địa chỉ hiệu lực, DNS nếu dùng và thay đổi gần đây |
| TCP connect | Refused, timeout, route, firewall, listener và giới hạn kết nối |
| TLS handshake | Trust, danh tính, chứng chỉ, thời gian hiệu lực, giao thức/cipher tương thích |
| Xác thực ứng dụng | Credential, quyền và quy tắc của giao thức |
| Sau khi sẵn sàng | Idle/heartbeat, lỗi parser, deadline và chính sách server đóng |

Không gộp mọi trường hợp vào “kết nối bị reset”. Cần thời điểm đóng, bên quan sát và sự kiện trước đó. Một lỗi phía client có thể là hệ quả của server chủ động từ chối theo giới hạn.

### Khi reconnect tăng mạnh

1. Kiểm tra có nhiều scheduler hoặc callback cùng lên lịch cho một instance không.
2. Kiểm tra reconnect vẫn chạy sau stop không.
3. Xem backoff, jitter, giới hạn connect đồng thời và việc reset backoff sau một kết nối rất ngắn.
4. Giảm tốc độ reconnect theo cấu hình đã được thiết kế, tránh đồng loạt retry khi server vừa hồi phục.
5. Kiểm tra pending request cũ đã được phân loại và dữ liệu giữ cho retry có giới hạn không.

Không tắt TLS hoặc xác minh peer để khôi phục kết nối. Khi nghi cấu hình chứng chỉ mới gây lỗi, đối chiếu cấu hình hiệu lực và dùng phương án rollback hợp lệ của môi trường.

**Xác minh phục hồi:** các giai đoạn connect/handshake/ready thành công ổn định, số lần reconnect giảm, active channel ổn định và không xuất hiện đợt tăng tải mới do request retry tồn đọng.

## 16. Runbook: instance không dừng hoặc shutdown quá lâu

**Điểm vào:** instance đã nhận lệnh dừng nhưng vẫn còn channel/task, tiếp tục reconnect hoặc không terminate trong ngân sách đã đặt.

### Kiểm tra theo thứ tự phụ thuộc

1. Xác nhận trạng thái dừng đã được đặt và request mới không còn được nhận.
2. Kiểm tra listener đã đóng và tập accepted/client channel đã được quản lý đầy đủ chưa.
3. Xem request pending, tuổi request và điều kiện hết drain.
4. Kiểm tra reconnect/heartbeat có bị hủy và callback có chặn tạo việc mới không.
5. Xem task nghiệp vụ đang chặn, queue chưa dọn hoặc callback còn cần event loop.
6. Xác định group/executor còn sống là tài nguyên do instance sở hữu hay tài nguyên chung phải tiếp tục sống.
7. Kiểm tra có chờ `sync()`/termination từ chính event loop đang cần chạy cleanup không.

Với group dùng chung, việc group vẫn chạy sau khi một instance dừng có thể là đúng. Ngược lại, tiến trình đã thoát không chứng minh request được drain đúng; cần metric và kết quả của các request đang thực hiện.

**Giảm tác động:** hết drain deadline thì áp dụng chính sách đã chốt để thất bại hóa công việc và đóng channel. Nếu cơ chế triển khai cần cưỡng bức kết thúc sau thời hạn, phải ghi rõ khả năng mất kết quả của request và cách hệ thống phía trên đối soát/retry an toàn.

**Xác minh phục hồi:** instance không tạo việc mới, channel và task riêng đã kết thúc, promise được hoàn tất; tài nguyên chung còn hoạt động cho những bên mượn khác, hoặc terminate khi toàn runtime dừng.

## 17. Thực hành diễn tập và hoàn thiện runbook

Runbook chưa được diễn tập thường chứa những bước tưởng rõ nhưng không thực hiện được. Chọn môi trường kiểm thử phù hợp và tạo lỗi có kiểm soát, mỗi lần một nhóm nguyên nhân.

Các bài diễn tập gợi ý:

- Gửi frame hợp lệ bị chia nhỏ và frame vượt giới hạn.
- Dùng client đọc chậm để quan sát outbound pressure và giới hạn queue.
- Làm đường nghiệp vụ chậm để quan sát pending, deadline và từ chối.
- Làm handshake thất bại bằng cấu hình kiểm thử không khớp trust/danh tính.
- Đóng kết nối giữa request để xem timeout, cleanup và reconnect.
- Dừng instance khi đang connect và khi callback reconnect chuẩn bị chạy.
- Dừng một client mượn group chung trong khi client khác vẫn gửi/nhận.

Với mỗi lần diễn tập, ghi:

```text
Giả thuyết và lỗi được tạo:
Tác động dự kiến:
Tín hiệu nào xuất hiện đầu tiên:
Nhánh runbook đã đi qua:
Thời gian phát hiện, khoanh vùng và phục hồi:
Hành động đã làm và giá trị cấu hình trước/sau:
Bằng chứng xác minh cleanup và phục hồi:
Bước còn mơ hồ hoặc thiếu quyền/công cụ:
Thay đổi cần đưa lại vào code, quan sát hoặc tài liệu:
```

Sau diễn tập, sửa các bước thiếu thông tin và xác định người chịu trách nhiệm cho việc còn lại. Một hướng dẫn yêu cầu dashboard chưa tồn tại hoặc lệnh chưa được thử trong môi trường liên quan chưa đủ điều kiện bàn giao.

### Bài tập bàn giao cuối

Bộ hồ sơ hoàn thành cần có:

1. Đặc tả wire format và trạng thái kết nối, kèm ví dụ byte hoặc message dễ kiểm tra.
2. Sơ đồ pipeline theo hai chiều và vị trí chuyển executor.
3. Bảng lỗi cho request, kết nối và TLS, gồm chính sách retry/idempotency.
4. Bản kiểm kê tài nguyên có owner, người mượn, giới hạn và cleanup.
5. Bằng chứng kiểm chứng framing, lỗi, backpressure, ByteBuf và vòng đời.
6. Dashboard/log đủ dùng cùng các ngưỡng của môi trường thực tế.
7. Runbook có hành động, hoàn tác, điều kiện phục hồi và escalation cụ thể.
8. Kết quả ít nhất một lần diễn tập đường lỗi và một lần dừng khi còn công việc.

Người rà soát nên chọn ngẫu nhiên một tình huống, chẳng hạn “request timeout đúng lúc channel đóng”, rồi lần theo cả giao thức, trạng thái request, reference buffer và metric. Nếu có một đoạn không biết ai chịu trách nhiệm, đó là chỗ cần làm rõ trước khi vận hành.

## 18. Điều chỉnh khi dùng UDP

UDP thay đổi những giả định quan trọng của runbook:

- Một datagram channel có thể phục vụ nhiều peer; đóng socket có thể ảnh hưởng toàn bộ peer đó.
- Không có bảo đảm giao nhận, thứ tự hoặc chống trùng lặp do UDP tự cung cấp.
- Timeout không tự phân biệt mất datagram, peer chậm hay response mất.
- Nếu ứng dụng cần retry, chống trùng, sequence hoặc phiên logic, chính giao thức ứng dụng phải định nghĩa.
- Kích thước datagram liên quan đến MTU và phân mảnh; không áp dụng nguyên framing TCP một cách máy móc.

Bảng tài nguyên cần thêm phiên logic theo peer nếu có, kèm TTL và giới hạn để dữ liệu peer không tăng vô hạn. Quan sát cần phân biệt datagram phát, nhận, mất theo cách đo của ứng dụng, trùng lặp và sai thứ tự; không dùng metric retransmission TCP để suy ra hành vi UDP.

Runbook TCP không được sao chép nguyên xi rồi chỉ thay tên channel. Cần rà lại điều kiện thành công, reconnect, ownership socket và chính sách quá tải theo transport thực tế.

## Tự kiểm tra trước khi kết thúc

- Hai đội triển khai độc lập có thể tạo cùng byte trên đường truyền chỉ từ đặc tả không?
- Khi parser gặp dữ liệu sai, có biết chắc connection tiếp tục hay đóng không?
- Mọi request có đường kết thúc khi timeout, write thất bại và channel đóng không?
- Mọi buffer giữ sau callback có owner và đường release cho cả hủy/từ chối không?
- Chạm watermark có làm producer giảm tốc thật hay chỉ đổi một metric?
- Dừng một instance có vô tình tắt group hoặc executor của instance khác không?
- Người trực có thể phân biệt lỗi connect, TLS, parser, nghiệp vụ và khách đọc chậm không?
- Sau hành động giảm tác động, có bằng chứng cụ thể để biết hệ thống đã ổn định không?

Một runbook đáng tin cậy bắt đầu từ giao thức và ownership được thiết kế rõ trong code. Tài liệu vận hành mô tả cách quan sát và điều khiển những cơ chế đó; những lỗ hổng về giới hạn, cleanup hoặc trạng thái cần được sửa trong hệ thống để hướng dẫn có thể thực hiện được.