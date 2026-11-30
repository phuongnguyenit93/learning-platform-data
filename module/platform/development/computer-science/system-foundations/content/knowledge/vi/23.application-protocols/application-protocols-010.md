# RPC, mã hóa thông điệp và tương thích khi thay đổi giao thức

Trong mô-đun **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học kết nối kiến thức về tiến trình, mạng, hệ điều hành và hệ phân tán để giải thích cách các thành phần trao đổi dữ liệu và duy trì độ tin cậy. Trong chương **Giao thức ứng dụng**, bài này tập trung vào lời gọi thủ tục từ xa (Remote Procedure Call, RPC), cách biểu diễn thông điệp trên đường truyền và cách thay đổi hợp đồng giao tiếp mà không làm hỏng các phiên bản dịch vụ đang hoạt động.

RPC cho phép một chương trình yêu cầu một chương trình khác thực hiện thao tác thông qua mạng, với giao diện có hình thức gần giống lời gọi hàm. Sự tương đồng này giúp lập trình viên dễ sử dụng, nhưng một lời gọi RPC chịu ảnh hưởng của độ trễ, mất kết nối, lỗi máy chủ, timeout và thay đổi phiên bản. Thiết kế giao thức cần làm rõ những tình huống đó thay vì giả định lời gọi từ xa luôn hoàn tất giống lời gọi hàm trong cùng tiến trình.

## 1. RPC là gì và một lời gọi đi qua những bước nào?

**RPC (Remote Procedure Call)** là cơ chế cho phép client yêu cầu server thực hiện một thủ tục hoặc thao tác thông qua một giao thức truyền thông. Client gọi một hàm proxy hoặc stub. Thành phần này đóng gói tên phương thức và tham số thành thông điệp, gửi qua mạng rồi nhận phản hồi để chuyển kết quả về cho chương trình gọi.

Một lượt RPC thường có các bước:

1. Client gọi phương thức trên stub hoặc client library.
2. Bộ tuần tự hóa (serializer) chuyển tham số thành biểu diễn có thể truyền qua mạng.
3. Lớp giao vận gửi thông điệp tới server. Giao thức cần xác định cách phân định ranh giới thông điệp, chẳng hạn độ dài thông điệp hoặc dấu phân cách.
4. Server nhận dữ liệu, xác định phương thức, giải mã tham số và kiểm tra dữ liệu đầu vào.
5. Server thực hiện thao tác nghiệp vụ, có thể truy cập cơ sở dữ liệu hoặc dịch vụ khác.
6. Server mã hóa kết quả hoặc lỗi thành phản hồi và gửi về client.
7. Client giải mã phản hồi và trả kết quả cho chương trình gọi.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / Stub
    participant N as Mạng
    participant S as RPC Server
    participant A as Ứng dụng / Dữ liệu
    C->>P: Gọi phương thức với tham số
    P->>P: Serialize request
    P->>N: Gửi thông điệp
    N->>S: Chuyển request
    S->>S: Decode và kiểm tra
    S->>A: Thực hiện thao tác
    A-->>S: Kết quả hoặc lỗi
    S->>S: Serialize response
    S->>N: Gửi phản hồi
    N->>P: Chuyển response
    P->>P: Decode response
    P-->>C: Trả kết quả hoặc lỗi
~~~

Trong hệ thống thực tế, các bước có thể được tối ưu hoặc gộp lại. Ví dụ, client và server có thể dùng kết nối lâu dài, ghép nhiều RPC trên cùng một kết nối hoặc truyền dữ liệu theo luồng. Tuy nhiên, các trách nhiệm cơ bản vẫn tồn tại: xác định phương thức, mã hóa dữ liệu, phân định thông điệp, truyền tải, kiểm tra và biểu diễn kết quả.

### Các thành phần của một hợp đồng RPC

Một hợp đồng RPC (RPC contract) thường mô tả:

- **Tên dịch vụ và phương thức:** thao tác mà server cung cấp, ví dụ GetOrder hoặc CreatePayment.
- **Request:** trường dữ liệu client cần gửi, kiểu dữ liệu và ý nghĩa của từng trường.
- **Response:** dữ liệu trả về khi thao tác thành công.
- **Lỗi:** các mã lỗi ổn định và thông tin bổ sung mà client được phép sử dụng.
- **Quy tắc vận hành:** deadline, giới hạn kích thước, xác thực, phân quyền, retry và tính idempotent.
- **Phiên bản và quy tắc tương thích:** cách client và server khác phiên bản vẫn hiểu được thông điệp.

Hợp đồng là ranh giới giữa hai thành phần có thể được phát triển và triển khai độc lập. Nếu client phụ thuộc vào chi tiết nội bộ của server thay vì hợp đồng công khai, việc thay đổi triển khai có thể vô tình làm hỏng tích hợp.

## 2. RPC khác lời gọi hàm cục bộ ở điểm nào?

Lời gọi hàm cục bộ thường truyền tham số trong cùng không gian tiến trình và nhận kết quả qua bộ nhớ. RPC phải chuyển dữ liệu qua một ranh giới tiến trình hoặc máy tính, vì vậy xuất hiện các dạng lỗi mà lời gọi hàm cục bộ không gặp theo cùng cách.

| Khía cạnh | Lời gọi hàm cục bộ | RPC |
|---|---|---|
| Độ trễ | Thường rất thấp | Có thêm thời gian mã hóa, mạng, hàng đợi và xử lý ở server |
| Bộ nhớ | Có thể truyền tham chiếu trong cùng tiến trình | Thường truyền bản sao dữ liệu đã mã hóa |
| Lỗi | Lỗi chương trình hoặc ngoại lệ trong tiến trình | Có thêm timeout, mất kết nối, server dừng và phản hồi không tới nơi |
| Kết quả | Hàm trả về hoặc ném ngoại lệ trong cùng tiến trình | Client có thể không biết thao tác ở server đã chạy hay chưa |
| Phiên bản | Các thành phần thường được build và triển khai cùng nhau | Client và server có thể chạy phiên bản khác nhau |
| Bảo mật | Có thể dựa vào ranh giới tiến trình và quyền cục bộ | Cần xác thực, phân quyền và bảo vệ dữ liệu trên đường truyền |

Một tình huống quan trọng là **kết quả không xác định đối với client**. Client gửi yêu cầu tạo đơn hàng. Server đã lưu đơn hàng, nhưng kết nối bị đứt trước khi phản hồi tới client. Client nhận timeout nên không biết thao tác đã thành công hay chưa. Nếu tự động gửi lại, client có thể tạo đơn hàng thứ hai.

Vì vậy, timeout không chứng minh rằng server chưa thực hiện thao tác. Client cần thiết kế retry dựa trên ngữ nghĩa thao tác, mã yêu cầu và khả năng phát hiện yêu cầu trùng lặp.

## 3. Mã hóa thông điệp: serialization và framing

Để truyền một lời gọi RPC, hai đầu phải thống nhất cách biểu diễn dữ liệu. Quá trình chuyển đối tượng trong chương trình thành chuỗi byte được gọi là **serialization** hoặc mã hóa/tuần tự hóa. Quá trình ngược lại là **deserialization** hoặc giải tuần tự hóa.

Ví dụ, một đối tượng logic có thể gồm:

- order_id: mã đơn hàng dạng chuỗi.
- customer_id: mã khách hàng dạng chuỗi.
- total: tổng tiền.
- currency: loại tiền tệ.
- items: danh sách sản phẩm.

Serializer chuyển các trường này thành byte theo một định dạng cụ thể. Server phải dùng quy tắc tương ứng để giải mã chúng.

### Serialization chưa đủ để phân định thông điệp

Một luồng TCP là luồng byte có thứ tự, không bảo toàn ranh giới từng lần gửi. Một lần send ở phía client có thể được nhận qua nhiều lần recv; ngược lại, dữ liệu từ nhiều lần gửi có thể được đọc cùng lúc. Do đó, nếu RPC chạy trên TCP, giao thức ứng dụng cần quy định **framing** (cách phân định ranh giới thông điệp).

Các phương pháp framing phổ biến:

| Cách framing | Cách hoạt động | Ưu điểm và giới hạn |
|---|---|---|
| Độ dài cố định | Mỗi thông điệp có kích thước đã biết | Đơn giản khi mọi bản tin cùng kích thước; lãng phí hoặc khó mở rộng với dữ liệu biến đổi |
| Tiền tố độ dài (length prefix) | Header cho biết số byte của phần nội dung | Dễ đọc thông điệp có kích thước biến đổi; cần giới hạn độ dài để chống cấp phát quá mức |
| Dấu phân cách (delimiter) | Kết thúc thông điệp bằng ký tự hoặc chuỗi quy ước | Dễ dùng với văn bản; cần escaping nếu nội dung có thể chứa dấu phân cách |
| Đóng khung theo cấu trúc giao thức | Header và quy tắc của giao thức xác định các frame | Có thể hỗ trợ nhiều loại frame, ghép kênh hoặc streaming; phức tạp hơn |

Ví dụ một giao thức length-prefixed có thể đặt số byte của phần payload trong header 4 byte theo thứ tự byte mạng (big-endian), rồi gửi payload ngay sau đó:

~~~text
+----------------------+------------------------------+
| Độ dài payload (4 B) | Payload (N byte)             |
+----------------------+------------------------------+
~~~

Nếu header biểu diễn số 42, bên nhận đọc đúng 42 byte tiếp theo để lấy một thông điệp. Trong triển khai, cần xác định rõ header có bao gồm chính nó hay không, thứ tự byte, giới hạn tối đa và hành vi khi nhận header không hợp lệ. Không được tin một giá trị độ dài tùy ý từ mạng để cấp phát bộ nhớ không giới hạn.

### Một số định dạng serialization

**JSON** là định dạng văn bản, dễ đọc và thường được dùng trong API HTTP. Ví dụ:

~~~json
{
  "order_id": "ORD-1042",
  "customer_id": "CUS-81",
  "total": 125000,
  "currency": "VND"
}
~~~

JSON thuận tiện khi gỡ lỗi và tương thích với nhiều ngôn ngữ. Đổi lại, tên trường và ký tự văn bản làm tăng kích thước so với một số định dạng nhị phân; kiểu số, giá trị null, trường thiếu và quy tắc ép kiểu cần được thống nhất rõ.

**Protocol Buffers (Protobuf)** là định dạng nhị phân dựa trên schema. Mỗi trường được gán một số hiệu (field number) trong schema. Thông điệp truyền đi không cần lặp lại tên trường như JSON, nhờ vậy thường nhỏ gọn và có quy tắc tiến hóa schema được định nghĩa rõ.

~~~proto
syntax = "proto3";

message OrderRequest {
  string order_id = 1;
  string customer_id = 2;
  int64 total_minor_units = 3;
  string currency = 4;
}

message OrderResponse {
  string order_id = 1;
  bool accepted = 2;
}
~~~

Ở ví dụ trên, total_minor_units biểu diễn số tiền theo đơn vị nhỏ nhất của loại tiền, chẳng hạn đồng đối với VND hoặc xu đối với USD. Dùng số nguyên theo đơn vị nhỏ nhất tránh sai số làm tròn khi biểu diễn tiền bằng số thực dấu phẩy động.

Các định dạng khác như Avro, MessagePack hoặc CBOR cũng có thể được dùng. Lựa chọn phụ thuộc vào khả năng đọc của con người, kích thước thông điệp, tốc độ mã hóa/giải mã, quản lý schema và yêu cầu tương thích. Không có định dạng nào tự giải quyết mọi vấn đề của giao thức.

### Serialization và schema là hai trách nhiệm liên quan

Serializer quy định cách chuyển giá trị thành byte. Schema quy định các trường, kiểu dữ liệu, ý nghĩa và quy tắc diễn giải của thông điệp. Hai phiên bản có thể cùng giải mã được một số byte nhưng hiểu khác ý nghĩa của trường. Vì vậy, tương thích không chỉ là khả năng phân tích cú pháp thành công; hai phía còn phải thống nhất ngữ nghĩa.

Ví dụ, nếu trường timeout ban đầu tính bằng mili giây nhưng phiên bản mới hiểu cùng trường theo giây, thông điệp vẫn có thể được giải mã mà hành vi thay đổi hàng nghìn lần. Thay đổi đơn vị hoặc ý nghĩa trường cần được xem như thay đổi hợp đồng.

## 4. Giao thức RPC phổ biến

Một số hệ thống RPC dùng các giao thức và định dạng khác nhau:

| Công nghệ | Đặc điểm thường gặp | Trường hợp sử dụng |
|---|---|---|
| JSON-RPC | Quy ước request/response dựa trên JSON; có phương thức, tham số, mã yêu cầu và lỗi | Tích hợp đơn giản, công cụ và dịch vụ cần thông điệp dễ đọc |
| gRPC | RPC dựa trên HTTP/2, thường dùng Protobuf, hỗ trợ unary và streaming | Giao tiếp giữa dịch vụ, hợp đồng schema rõ và client đa ngôn ngữ |
| XML-RPC | RPC dùng XML để biểu diễn request và response | Hệ thống cũ hoặc tích hợp cần tương thích với giao thức XML-RPC |
| API REST/HTTP | Tổ chức tài nguyên và thao tác qua HTTP; không nhất thiết là RPC theo nghĩa chặt | API công khai, tích hợp web và dịch vụ hướng tài nguyên |

gRPC hỗ trợ nhiều kiểu giao tiếp:

- **Unary RPC:** một request và một response.
- **Server streaming:** một request, server gửi nhiều thông điệp.
- **Client streaming:** client gửi nhiều thông điệp, server trả một response.
- **Bidirectional streaming:** hai phía có thể gửi nhiều thông điệp trên cùng một luồng.

Streaming hữu ích khi truyền sự kiện, dữ liệu lớn hoặc cập nhật liên tục. Tuy nhiên, nó cần quy tắc về thứ tự, backpressure, hủy luồng, timeout và xử lý khi kết nối đứt. Không nên coi streaming là một chuỗi RPC độc lập mà không xác định trạng thái của luồng.

## 5. Lỗi RPC, timeout, retry và idempotency

Giao thức cần phân biệt lỗi nghiệp vụ với lỗi truyền thông.

- **Lỗi nghiệp vụ:** yêu cầu hợp lệ về mặt giao thức nhưng không thể thực hiện, ví dụ mã đơn hàng không tồn tại hoặc tài khoản không đủ số dư.
- **Lỗi xác thực hoặc phân quyền:** client không được phép gọi phương thức hoặc truy cập tài nguyên.
- **Lỗi đầu vào:** thông điệp thiếu trường bắt buộc, sai kiểu hoặc vượt giới hạn.
- **Lỗi vận hành:** server quá tải, phụ thuộc phía sau không sẵn sàng hoặc xảy ra lỗi nội bộ.
- **Lỗi truyền thông:** timeout, reset kết nối, DNS lỗi hoặc phản hồi bị mất.

Một hợp đồng tốt cung cấp mã lỗi ổn định và thông tin đủ để client quyết định có nên thử lại hay không. Không nên buộc client phân tích câu thông báo lỗi tự do để suy ra hành vi.

### Timeout và deadline

**Timeout** giới hạn thời gian client chờ một thao tác. **Deadline** là thời điểm tuyệt đối mà thao tác phải hoàn tất. Deadline có thể được truyền từ client qua các dịch vụ trung gian để tránh một yêu cầu tiếp tục tiêu tốn tài nguyên sau khi người gọi đã hết thời gian chờ.

Nếu một yêu cầu đi qua nhiều dịch vụ, mỗi dịch vụ nên tôn trọng thời gian còn lại của deadline. Nếu không, service A có thể chờ service B lâu hơn thời gian mà client cho phép, dẫn tới công việc vô ích và tích tụ tài nguyên.

Timeout cần được đặt dựa trên đặc tính thao tác, độ trễ bình thường, độ trễ ở đuôi phân phối và yêu cầu trải nghiệm. Một timeout quá ngắn gây retry không cần thiết; timeout quá dài khiến tài nguyên bị giữ lâu khi hệ thống gặp sự cố.

### Retry không đồng nghĩa với thực thi đúng một lần

Khi client timeout, có ít nhất hai khả năng:

1. Server chưa nhận hoặc chưa thực hiện thao tác.
2. Server đã thực hiện thao tác nhưng phản hồi không tới client.

Do đó, retry một thao tác ghi có thể tạo tác động lặp. Chỉ retry tự động khi chính sách của phương thức cho phép và client có cơ chế bảo vệ khỏi trùng lặp.

Ở cấp ứng dụng, cần phân biệt hai mục tiêu thường gặp. **At-most-once** hạn chế việc thực thi lặp nhưng có thể bỏ lỡ thao tác nếu yêu cầu không tới server. **At-least-once** tiếp tục thử cho đến khi nhận được kết quả hoặc hết giới hạn, nhưng một yêu cầu có thể được server xử lý nhiều lần. Chỉ riêng TCP hay việc client nhận được response không tạo ra bảo đảm hiệu ứng nghiệp vụ được thực hiện đúng một lần. Muốn đạt hiệu ứng tương đương exactly-once, hệ thống thường phải kết hợp mã yêu cầu duy nhất, lưu dấu đã xử lý bền vững và cập nhật dấu đó cùng giao dịch nghiệp vụ; tác động tới hệ thống bên ngoài vẫn cần cơ chế phối hợp riêng.

**Idempotency (tính lặp an toàn)** là thuộc tính mà việc thực hiện cùng một thao tác nhiều lần có cùng hiệu ứng cuối cùng như thực hiện một lần, trong phạm vi điều kiện được định nghĩa. Ví dụ, SetUserStatus(user_id, "active") có thể idempotent nếu luôn đặt trạng thái thành active. Ngược lại, IncrementBalance(100) không idempotent nếu mỗi lần gọi đều cộng thêm 100.

Một cách bảo vệ thao tác ghi là dùng **idempotency key**:

- Client tạo một mã duy nhất cho ý định nghiệp vụ, ví dụ request_id.
- Client gửi lại cùng mã đó nếu phải retry.
- Server lưu mã cùng kết quả đã xử lý trong phạm vi lưu trữ phù hợp.
- Khi nhận lại cùng mã, server trả kết quả đã lưu hoặc trạng thái xử lý, thay vì thực hiện hiệu ứng nghiệp vụ lần nữa.

Idempotency key cần có phạm vi, thời hạn lưu, ràng buộc với nội dung yêu cầu và chính sách xử lý khi cùng key nhưng payload khác nhau. Chỉ lưu key trong bộ nhớ server sẽ không đủ nếu server khởi động lại hoặc request được chuyển sang instance khác.

### Backoff và giới hạn retry

Nếu nhiều client retry ngay lập tức khi server quá tải, số yêu cầu có thể tăng mạnh và làm sự cố nghiêm trọng hơn. Một chiến lược phổ biến là **exponential backoff**: tăng khoảng chờ giữa các lần thử, thường kèm jitter để các client không đồng loạt gửi lại cùng thời điểm.

Ví dụ, client có thể chờ khoảng 100 ms, 200 ms, 400 ms rồi tăng dần, với giới hạn tối đa và số lần retry hữu hạn. Chính sách thực tế phải xét deadline còn lại, mã lỗi, tải hệ thống và khả năng retry an toàn.

Không nên retry mọi lỗi:

- Lỗi đầu vào hoặc không đủ quyền thường không tự hết khi thử lại.
- Lỗi server quá tải có thể cho phép retry sau khoảng chờ.
- Lỗi kết nối có thể có kết quả không xác định; thao tác ghi cần idempotency hoặc cơ chế truy vấn trạng thái.
- Nếu deadline đã hết, gửi thêm retry thường chỉ làm tăng tải.

## 6. Tương thích khi thay đổi giao thức

Một dịch vụ thường không thể nâng cấp tất cả client và server cùng một lúc. Trong giai đoạn chuyển đổi, các phiên bản cũ và mới có thể cùng hoạt động. **Tương thích giao thức (protocol compatibility)** là khả năng các phiên bản vẫn trao đổi và diễn giải dữ liệu đúng theo hợp đồng.

Hai hướng tương thích thường được nhắc đến:

- **Tương thích ngược (backward compatibility):** phiên bản mới của reader/server vẫn hiểu thông điệp được tạo bởi writer/client phiên bản cũ.
- **Tương thích xuôi (forward compatibility):** reader/server cũ vẫn xử lý được thông điệp có thêm trường hoặc tính năng do writer/client phiên bản mới tạo ra, trong giới hạn quy tắc của định dạng.

Tên gọi cụ thể đôi khi được dùng theo góc nhìn writer/reader của từng hệ sinh thái. Khi đánh giá một thay đổi, nên ghi rõ phiên bản nào gửi và phiên bản nào nhận thay vì chỉ nói chung chung “tương thích”.

### Thay đổi thường tương thích

Các thay đổi sau thường dễ duy trì tương thích nếu schema và implementation tuân theo quy tắc của định dạng:

- Thêm một trường tùy chọn mới, có giá trị mặc định hoặc có cách xử lý khi thiếu.
- Thêm một phương thức mới mà client cũ không cần gọi.
- Thêm một giá trị enum nếu reader cũ có cách xử lý giá trị chưa biết.
- Thêm metadata không bắt buộc mà bên nhận cũ có thể bỏ qua.

Ví dụ, một phiên bản mới thêm delivery_note vào request tạo đơn hàng. Client cũ không gửi trường này; server mới xử lý trường thiếu bằng giá trị mặc định. Client mới gửi trường này tới server cũ; khả năng hoạt động phụ thuộc server cũ có bỏ qua trường chưa biết hay từ chối thông điệp. Phải kiểm tra hành vi cụ thể của parser và giao thức.

### Thay đổi dễ phá vỡ tương thích

Những thay đổi sau thường có rủi ro cao:

- Xóa trường mà client hoặc server đang sử dụng.
- Đổi kiểu dữ liệu, đơn vị hoặc ý nghĩa của một trường.
- Đổi tên phương thức hoặc thay đổi cách diễn giải mã lỗi.
- Biến trường tùy chọn thành bắt buộc mà không có giá trị mặc định hoặc bước chuyển tiếp.
- Đổi thứ tự hoặc ý nghĩa tham số trong giao thức positional.
- Thu hẹp miền giá trị hợp lệ khiến dữ liệu trước đây bị từ chối.
- Thay đổi ý nghĩa của một giá trị enum hoặc mã trạng thái đang tồn tại.

Một thay đổi có thể không làm hỏng serialization nhưng vẫn phá vỡ ngữ nghĩa. Ví dụ, trường amount trước đây tính bằng đồng nhưng được đổi sang đơn vị nghìn đồng mà không đổi tên hoặc version. Hai phía vẫn đọc được một số nguyên, nhưng phép tính nghiệp vụ sai.

### Quy tắc tiến hóa schema với Protobuf

Protobuf dùng field number để nhận diện trường trong wire format. Khi thay đổi message:

- Không thay đổi field number của trường đã công bố.
- Không tái sử dụng field number của trường đã xóa.
- Đánh dấu các field number và tên đã xóa là reserved để tránh dùng lại về sau.
- Ưu tiên thêm trường mới với số hiệu mới.
- Chọn kiểu dữ liệu có quy tắc wire-compatible và ngữ nghĩa phù hợp; việc đổi kiểu không phải lúc nào cũng an toàn.
- Reader cần có cách xử lý trường chưa biết và giá trị enum chưa biết phù hợp với ngôn ngữ, runtime và phiên bản thư viện đang dùng.

Ví dụ, nếu xóa customer_id có field number 2, không được gán số 2 cho trường region sau này:

~~~proto
syntax = "proto3";

message OrderRequest {
  string order_id = 1;

  reserved 2;
  reserved "customer_id";

  int64 total_minor_units = 3;
  string currency = 4;
  string delivery_note = 5;
}
~~~

Giữ lại số hiệu đã xóa dưới dạng reserved giúp tránh trường hợp một bản tin cũ được giải mã theo ý nghĩa hoàn toàn khác trong phiên bản mới.

### Trường thiếu, null và giá trị mặc định

Các định dạng không nhất thiết xử lý trường thiếu giống nhau. Trong JSON, trường không xuất hiện, trường có giá trị null và trường có giá trị mặc định có thể mang ý nghĩa khác nhau theo schema và logic ứng dụng. Trong Protobuf, quy tắc presence phụ thuộc cú pháp, kiểu trường và phiên bản ngôn ngữ/runtime; với một số trường scalar trong proto3, giá trị mặc định có thể không phân biệt được với việc trường không được gửi nếu không dùng cơ chế presence phù hợp.

Nếu nghiệp vụ cần phân biệt “không cập nhật trường”, “xóa giá trị” và “đặt giá trị thành rỗng”, hợp đồng phải biểu diễn ba trạng thái này rõ ràng. Không nên dựa vào giả định rằng mọi ngôn ngữ hoặc serializer đều phân biệt chúng giống nhau.

### Enum và giá trị chưa biết

Khi thêm một giá trị enum mới, client cũ có thể nhận giá trị mà nó chưa biết. Một thiết kế bền vững cần định nghĩa cách xử lý trường hợp này, chẳng hạn giữ nguyên giá trị số chưa biết, ánh xạ về UNKNOWN hoặc từ chối với lỗi có thể chẩn đoán. Không nên mặc định rằng giá trị chưa biết luôn có thể được coi là một giá trị hợp lệ tương đương.

Đối với trạng thái quan trọng về an toàn hoặc tiền bạc, reader không hiểu một trạng thái mới có thể cần dừng xử lý thay vì đoán. Quy tắc fallback phải theo nghiệp vụ.

## 7. Triển khai phiên bản mới mà không làm gián đoạn dịch vụ

Tương thích schema cần đi cùng thứ tự triển khai. Một quy trình **expand and contract** thường được dùng khi nâng cấp hệ thống có nhiều phiên bản chạy đồng thời.

1. **Expand:** triển khai server có thể đọc cả định dạng cũ và mới, đồng thời chưa yêu cầu client cũ gửi trường mới.
2. **Migrate:** triển khai client mới hoặc chuyển dần traffic để bắt đầu sử dụng trường/method mới. Theo dõi lỗi và dữ liệu thực tế.
3. **Observe:** xác nhận không còn client cũ phụ thuộc vào trường hoặc phương thức sắp loại bỏ.
4. **Contract:** chỉ sau khi đã loại bỏ mọi phụ thuộc cũ mới xóa trường hoặc đường xử lý cũ trong một lần phát hành tiếp theo.

~~~mermaid
flowchart TD
    A["Hợp đồng phiên bản N đang hoạt động"] --> B["Expand: server hỗ trợ N và N+1"]
    B --> C["Triển khai client N+1 theo từng đợt"]
    C --> D["Theo dõi lỗi và mức sử dụng trường cũ"]
    D --> E{"Còn client phụ thuộc hợp đồng cũ?"}
    E -->|Có| D
    E -->|Không| F["Contract: loại bỏ phần cũ trong đợt sau"]
    F --> G["Hợp đồng mới ổn định"]
~~~

Trong thời gian rollout, cần kiểm thử ít nhất các cặp giao tiếp quan trọng:

| Client | Server | Câu hỏi cần kiểm tra |
|---|---|---|
| Cũ | Cũ | Hành vi hiện tại có tiếp tục hoạt động? |
| Cũ | Mới | Server mới có xử lý request cũ và phản hồi theo cách client cũ hiểu được? |
| Mới | Cũ | Client mới có gửi trường hoặc gọi phương thức mà server cũ không hỗ trợ? |
| Mới | Mới | Hợp đồng mới có hoạt động đúng và giữ ngữ nghĩa dự kiến? |

Nếu client mới không thể hoạt động với server cũ, rollout phải điều phối thứ tự nâng cấp hoặc dùng version negotiation/capability detection. Không nên để client gửi tính năng mới trước khi server đích hỗ trợ nó.

### Versioning ở mức API

Có nhiều cách quản lý phiên bản:

- **Phiên bản trong URL:** ví dụ /v1/orders và /v2/orders. Dễ nhận biết và vận hành, nhưng có thể tạo nhiều nhánh API phải duy trì.
- **Phiên bản trong header hoặc metadata:** cho phép cùng endpoint nhưng chọn hợp đồng theo yêu cầu.
- **Tiến hóa schema tương thích:** giữ một endpoint và mở rộng trường theo quy tắc không phá vỡ client cũ.
- **Capability negotiation:** client và server trao đổi khả năng được hỗ trợ để chọn tính năng chung.

Versioning không thay thế việc thiết kế tương thích. Tạo /v2 có thể giúp tách hợp đồng, nhưng hệ thống vẫn cần kế hoạch chuyển traffic, duy trì client cũ và ngừng phiên bản cũ có kiểm soát.

## 8. Bảo mật và độ tin cậy của thông điệp RPC

Thông điệp từ mạng phải được xem là dữ liệu đầu vào không đáng tin cậy, kể cả khi kết nối chỉ dùng giữa các dịch vụ nội bộ.

Một RPC server nên:

- Xác thực danh tính client và kiểm tra quyền gọi từng phương thức hoặc truy cập từng tài nguyên.
- Bảo vệ dữ liệu khi truyền bằng TLS hoặc cơ chế bảo vệ tương đương theo môi trường.
- Giới hạn kích thước request, độ sâu cấu trúc, số phần tử danh sách và thời gian giải mã.
- Kiểm tra kiểu, miền giá trị, trường bắt buộc và quan hệ giữa các trường trước khi thực hiện thao tác.
- Không giải tuần tự hóa đối tượng tùy ý từ nguồn không tin cậy bằng cơ chế có thể thực thi mã.
- Tránh ghi token, thông tin xác thực hoặc dữ liệu cá nhân nhạy cảm vào log.
- Dùng mã tương quan (correlation ID) hoặc trace context để nối các log qua nhiều dịch vụ, đồng thời không dùng ID này làm bằng chứng xác thực.

Giới hạn kích thước đặc biệt quan trọng với length prefix. Nếu client khai báo payload dài hàng gigabyte, server không nên cấp phát toàn bộ bộ nhớ chỉ dựa trên giá trị header. Server cần kiểm tra giới hạn trước khi đọc hoặc cấp phát, và có thể giới hạn theo phương thức hoặc danh tính client.

Đối với RPC có tác động ghi dữ liệu, nên kiểm tra quyền trước khi thực hiện thao tác, kiểm soát giao dịch và ghi nhận mã yêu cầu để hỗ trợ điều tra, chống trùng lặp và phục hồi.

## 9. Thiết kế hợp đồng RPC dễ tiến hóa

Một hợp đồng bền vững thường tuân theo các nguyên tắc:

- **Đặt tên theo ngữ nghĩa ổn định:** tên phương thức và trường thể hiện mục đích, tránh tên gắn với chi tiết triển khai.
- **Ghi rõ kiểu, đơn vị và miền giá trị:** ví dụ thời gian tính bằng mili giây, tiền tính bằng đơn vị nhỏ nhất, ID có định dạng nào.
- **Phân biệt trường bắt buộc và tùy chọn:** định nghĩa hành vi khi trường thiếu, null hoặc mang giá trị mặc định.
- **Thiết kế lỗi như một phần của hợp đồng:** dùng mã lỗi ổn định, phân biệt lỗi có thể retry và lỗi không thể retry.
- **Đặt giới hạn tài nguyên:** kích thước request/response, số phần tử, thời gian xử lý và số luồng đồng thời.
- **Bảo đảm retry an toàn:** xác định thao tác nào idempotent, thao tác nào cần idempotency key.
- **Ưu tiên mở rộng tương thích:** thêm trường mới có giá trị mặc định, giữ nguyên field number và không tái sử dụng mã đã xóa.
- **Kiểm thử các tổ hợp phiên bản:** kiểm thử client cũ với server mới và client mới với server cũ trước khi rollout.
- **Theo dõi mức sử dụng hợp đồng:** đo số client, phiên bản, trường và phương thức đang được sử dụng trước khi loại bỏ.

Một thay đổi giao thức cần được đánh giá ở ba lớp: byte có giải mã được không, schema có được diễn giải đúng không và nghiệp vụ có giữ nguyên ý nghĩa không. Cả ba lớp đều phải đúng thì hai phiên bản mới thực sự tương thích.

RPC tạo ra một giao diện thuận tiện cho giao tiếp giữa các tiến trình và dịch vụ. Serialization cùng framing giúp hai đầu thống nhất cách trao đổi byte; schema xác định ý nghĩa của dữ liệu; deadline, retry và idempotency xử lý những bất định của mạng; còn quy tắc tiến hóa và triển khai nhiều phiên bản giúp dịch vụ thay đổi theo thời gian mà vẫn duy trì khả năng giao tiếp.
