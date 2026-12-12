# Quan sát và so sánh bắt tay TLS một chiều với mTLS

## Mục tiêu

TLS bảo vệ kênh truyền bằng mã hóa, kiểm tra tính toàn vẹn và xác thực các bên theo chế độ được thương lượng. Trong cách triển khai phổ biến gọi là **TLS một chiều**, máy chủ trình chứng chỉ để máy khách xác minh danh tính máy chủ. Máy chủ không yêu cầu chứng chỉ máy khách trong bắt tay; ứng dụng vẫn có thể xác thực người dùng hoặc thiết bị bằng một cơ chế khác sau khi kết nối được thiết lập.

Với **mutual TLS (mTLS)**, cả hai phía xác thực bằng chứng chỉ trong TLS: máy khách xác minh máy chủ, còn máy chủ yêu cầu và xác minh chứng chỉ máy khách. mTLS thường được dùng giữa dịch vụ, workload, gateway, thiết bị hoặc các hệ thống cần danh tính mật mã ở cả hai đầu kết nối.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung tập trung vào giao thức TLS và thiết kế bảo mật chung, không phụ thuộc ngôn ngữ lập trình hoặc nền tảng triển khai.

Sau bài học, bạn có thể:

- Phân biệt TLS xác thực máy chủ với mTLS xác thực cả máy chủ và máy khách.
- Đọc trình tự thông điệp xác thực chứng chỉ trong bắt tay TLS 1.2 và TLS 1.3.
- Nhận biết vai trò của CertificateRequest, Certificate, CertificateVerify và Finished.
- Giải thích vì sao yêu cầu chứng chỉ không đồng nghĩa chứng chỉ đã được gửi hoặc đã được chấp nhận.
- Quan sát trace bắt tay và xác định giới hạn của việc phân tích gói tin.
- Phân biệt xác minh chứng chỉ, chứng minh quyền sử dụng khóa riêng, ánh xạ danh tính và ủy quyền.
- Thiết kế chính sách mTLS bắt buộc hoặc tùy chọn theo ranh giới bảo mật.
- Xây dựng ma trận kiểm thử cho chứng chỉ hợp lệ, sai mục đích, sai CA, hết hạn và bị thu hồi.

## 1. TLS một chiều và mTLS giải quyết điều gì?

### TLS xác thực máy chủ

Trong kết nối TLS dùng xác thực máy chủ bằng chứng chỉ, máy chủ gửi chứng chỉ của mình trong bắt tay. Máy khách kiểm tra chứng chỉ và xác minh tên dịch vụ mà nó định kết nối. Khi kiểm tra thành công, hai bên hoàn tất bắt tay và dùng khóa phiên để bảo vệ dữ liệu.

Mô hình này phù hợp với nhiều dịch vụ công khai. Ví dụ, trình duyệt xác minh chứng chỉ của website để tránh gửi dữ liệu tới một máy chủ giả. Máy chủ không nhất thiết cần biết danh tính mật mã của từng trình duyệt hoặc người dùng ở tầng TLS.

Sau khi TLS hoàn tất, ứng dụng có thể xác thực người dùng bằng mật khẩu, token, passkey hoặc cơ chế khác. Vì vậy, “TLS một chiều” chỉ mô tả việc xác thực chứng chỉ ở tầng TLS; nó không có nghĩa ứng dụng không xác thực máy khách ở tầng khác.

### Mutual TLS

Trong mTLS, máy chủ gửi CertificateRequest để yêu cầu chứng chỉ máy khách. Máy khách chọn chứng chỉ phù hợp và gửi lại trong bắt tay. Máy khách cũng tạo bằng chứng mật mã bằng khóa riêng tương ứng, thường qua thông điệp CertificateVerify. Máy chủ xác minh chuỗi chứng chỉ, mục đích, định danh và bằng chứng sở hữu khóa trước khi chấp nhận danh tính máy khách.

Ví dụ sử dụng:

- Một dịch vụ thanh toán chỉ nhận kết nối từ workload đã đăng ký.
- Gateway xác thực thiết bị IoT trước khi nhận dữ liệu.
- Hai dịch vụ nội bộ xác minh danh tính của nhau trước khi trao đổi thông tin.
- Một hệ thống quản trị chỉ chấp nhận kết nối từ thiết bị hoặc tác nhân có chứng chỉ được cấp theo profile riêng.

### So sánh ở mức khái niệm

| Thuộc tính | TLS xác thực máy chủ | mTLS |
|---|---|---|
| Máy khách xác minh chứng chỉ máy chủ | Có | Có |
| Máy chủ yêu cầu chứng chỉ máy khách | Không trong bắt tay ban đầu thông thường | Có |
| Máy chủ xác minh chứng chỉ máy khách | Không ở tầng TLS | Có |
| Danh tính máy khách ở tầng TLS | Không được xác lập bằng chứng chỉ máy khách | Được xác lập sau khi kiểm tra thành công |
| Xác thực người dùng tại ứng dụng | Có thể cần | Vẫn có thể cần |
| Quản lý chứng chỉ máy khách | Không bắt buộc | Cần cấp phát, gia hạn, thu hồi và ánh xạ danh tính |
| Quyết định quyền truy cập | Thuộc chính sách ứng dụng | Vẫn thuộc chính sách ứng dụng |

mTLS không thay thế mã hóa TLS hoặc tạo ra một loại mã hóa mạnh hơn. Hai mô hình dùng cùng giao thức TLS và bộ mật mã được thương lượng; điểm khác biệt chính là máy chủ có yêu cầu và xác minh danh tính máy khách bằng chứng chỉ hay không.

## 2. Các thông điệp quan trọng khi xác thực bằng chứng chỉ

| Thông điệp | Vai trò |
|---|---|
| ClientHello | Máy khách đề xuất phiên bản, thuật toán và tham số TLS hỗ trợ |
| ServerHello | Máy chủ chọn tham số cho phiên TLS |
| EncryptedExtensions | TLS 1.3: máy chủ gửi các extension đã thương lượng sau khi thiết lập khóa bắt tay |
| CertificateRequest | Máy chủ yêu cầu máy khách trình chứng chỉ |
| Certificate | Bên gửi trình chứng chỉ và chuỗi cần thiết |
| CertificateVerify | Bên gửi chứng minh quyền sử dụng khóa riêng bằng chữ ký gắn với transcript bắt tay |
| Finished | Bên gửi xác nhận tính toàn vẹn của transcript và hoàn tất phần bắt tay của mình |
| ChangeCipherSpec | Trong TLS 1.2, thông điệp chuyển sang trạng thái bảo vệ bằng khóa đã thương lượng; TLS 1.3 giữ thông điệp này chủ yếu vì tương thích trong một số luồng |

### CertificateRequest

CertificateRequest là thông điệp do máy chủ gửi khi muốn xác thực máy khách bằng chứng chỉ. Nó có thể nêu các thuật toán chữ ký, CA hoặc tiêu chí giúp máy khách chọn chứng chỉ thích hợp.

Thông điệp này chỉ thể hiện yêu cầu. Nó không chứng minh máy khách có chứng chỉ, đã gửi chứng chỉ hoặc đã được xác thực thành công.

### Certificate

Certificate mang chứng chỉ của bên gửi. Trong mTLS, máy khách gửi Certificate sau khi máy chủ yêu cầu. Nếu không có chứng chỉ phù hợp, máy khách có thể gửi Certificate với danh sách rỗng theo quy tắc của phiên bản TLS.

Một danh sách chứng chỉ không rỗng cũng chưa đủ để xác thực. Máy chủ phải kiểm tra chuỗi, mục đích, định danh, thời hạn, trạng thái và bằng chứng sở hữu khóa.

### CertificateVerify

CertificateVerify chứng minh bên gửi có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Chữ ký được gắn với transcript bắt tay hiện tại, giúp ngăn việc lấy một chữ ký ở phiên khác rồi dùng làm bằng chứng cho phiên này.

Trong xác thực máy khách bằng chứng chỉ có khóa ký, máy khách gửi CertificateVerify. Máy chủ kiểm tra chữ ký bằng khóa công khai trong chứng chỉ máy khách. Chứng chỉ có thể được công khai; khóa riêng mới là yếu tố cần được bảo vệ.

### Finished

Finished bảo vệ tính toàn vẹn của phần bắt tay đã diễn ra và xác nhận bên gửi có các khóa phiên cần thiết. Finished không thay thế kiểm tra danh tính hoặc quyết định ủy quyền. Nó giúp xác nhận các bên đã thống nhất cùng một transcript và khóa phiên theo giao thức.

## 3. Bắt tay TLS 1.2 với xác thực máy chủ

Một bắt tay TLS 1.2 đầy đủ, phổ biến với xác thực máy chủ bằng chứng chỉ, có trình tự khái quát:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate máy chủ
    S-->>C: ServerKeyExchange nếu bộ mật mã yêu cầu
    S-->>C: ServerHelloDone
    C->>S: ClientKeyExchange
    C->>S: ChangeCipherSpec
    C->>S: Finished
    S-->>C: ChangeCipherSpec
    S-->>C: Finished
    Note over C,S: Kênh TLS được thiết lập
~~~

Trong mô hình này, máy chủ trình chứng chỉ để máy khách xác minh. Không có CertificateRequest và máy khách không gửi chứng chỉ trong bắt tay ban đầu.

Các thông điệp cụ thể có thể khác theo bộ mật mã và phương thức trao đổi khóa. Sơ đồ là luồng điển hình, không phải danh sách bắt buộc cho mọi cấu hình TLS 1.2.

### Máy khách xác minh điều gì?

Máy khách thường kiểm tra:

1. Có thể xây dựng đường dẫn chứng chỉ tới trust anchor được chấp nhận không?
2. Chữ ký của chứng chỉ và các CA trung gian có hợp lệ không?
3. Chứng chỉ đang trong thời hạn hiệu lực không?
4. Tên dịch vụ mà máy khách mong đợi có khớp SAN phù hợp không?
5. Key Usage và Extended Key Usage có phù hợp với vai trò máy chủ không?
6. Thuật toán và tham số khóa có đáp ứng chính sách không?
7. Trạng thái thu hồi có được kiểm tra theo chính sách không?

Một chứng chỉ có chữ ký CA hợp lệ nhưng SAN không khớp tên dịch vụ vẫn phải bị từ chối cho kết nối đó. Tin CA không có nghĩa mọi chứng chỉ do CA phát hành đều hợp lệ cho mọi tên hoặc mọi mục đích.

## 4. Bắt tay TLS 1.2 với mTLS

Khi máy chủ yêu cầu xác thực máy khách, CertificateRequest xuất hiện trong phần thông điệp của máy chủ trước ServerHelloDone. Máy khách phản hồi bằng Certificate, sau đó tiếp tục các thông điệp bắt tay.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate máy chủ
    S-->>C: ServerKeyExchange nếu cần
    S-->>C: CertificateRequest
    S-->>C: ServerHelloDone

    C->>S: Certificate máy khách hoặc danh sách rỗng
    C->>S: ClientKeyExchange
    C->>S: CertificateVerify nếu cần
    C->>S: ChangeCipherSpec
    C->>S: Finished

    S-->>C: ChangeCipherSpec
    S-->>C: Finished
    Note over C,S: Máy chủ chỉ chấp nhận danh tính sau khi xác minh thành công
~~~

### Nội dung CertificateRequest trong TLS 1.2

CertificateRequest TLS 1.2 có thể chứa:

- **certificate_types:** loại chứng chỉ hoặc kiểu khóa/chữ ký máy chủ chấp nhận.
- **supported_signature_algorithms:** thuật toán chữ ký được chấp nhận cho xác thực máy khách.
- **certificate_authorities:** danh sách tên CA hỗ trợ máy khách lựa chọn chứng chỉ có đường dẫn phù hợp.

Máy khách dùng các thông tin này cùng chính sách cục bộ để chọn chứng chỉ. Danh sách CA trong yêu cầu là gợi ý hoặc tiêu chí lựa chọn; máy chủ vẫn phải xác minh chuỗi tới trust anchor của chính nó.

### Máy khách không có chứng chỉ phù hợp

Máy khách có thể gửi Certificate với danh sách rỗng nếu không có chứng chỉ phù hợp hoặc không thể trình chứng chỉ. Máy chủ quyết định kết quả theo chính sách:

- Nếu xác thực máy khách là bắt buộc, máy chủ từ chối hoàn tất bắt tay.
- Nếu xác thực máy khách là tùy chọn, máy chủ có thể tiếp tục nhưng không có danh tính máy khách được xác thực bằng chứng chỉ.

Do đó, khi quan sát trace, cần phân biệt ba sự kiện: máy chủ gửi CertificateRequest, máy khách gửi Certificate, và máy chủ chấp nhận chứng chỉ đó. Đây là ba bước khác nhau.

### CertificateVerify trong TLS 1.2

Với cơ chế xác thực dựa trên chữ ký, máy khách gửi CertificateVerify để chứng minh quyền sử dụng khóa riêng. Thông điệp này ký dữ liệu bắt tay theo quy tắc TLS 1.2.

Một chứng chỉ máy khách có chuỗi hợp lệ nhưng không thể tạo bằng chứng chữ ký cần thiết không chứng minh được rằng bên kết nối kiểm soát khóa riêng. Máy chủ không nên chấp nhận danh tính chỉ dựa trên việc nhận được file chứng chỉ.

## 5. Bắt tay TLS 1.3 với xác thực máy chủ

TLS 1.3 thay đổi trình tự bắt tay và bảo vệ phần lớn thông điệp sau ServerHello bằng khóa lưu lượng bắt tay.

Luồng đầy đủ phổ biến với xác thực máy chủ:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Hai bên thiết lập khóa lưu lượng bắt tay
    S-->>C: EncryptedExtensions
    S-->>C: Certificate máy chủ
    S-->>C: CertificateVerify máy chủ
    S-->>C: Finished máy chủ
    C->>S: Finished máy khách
    Note over C,S: Kênh TLS được thiết lập
~~~

Certificate, CertificateVerify và Finished của máy chủ được gửi trong phần bắt tay đã được bảo vệ. Máy khách vẫn kiểm tra chuỗi, SAN, thời hạn, mục đích và chính sách chứng chỉ.

TLS 1.3 có thể sử dụng các chế độ PSK hoặc tiếp tục phiên, trong đó không phải lúc nào cũng gửi lại chứng chỉ máy chủ. Khi so sánh bắt tay xác thực chứng chỉ, cần chắc chắn đang quan sát một phiên đầy đủ dùng chứng chỉ, không phải phiên tiếp tục dựa trên PSK.

## 6. Bắt tay TLS 1.3 với mTLS

Trong xác thực máy khách ngay trong bắt tay ban đầu, máy chủ gửi CertificateRequest sau EncryptedExtensions và trước Certificate của máy chủ. Các thông điệp sau ServerHello được mã hóa bằng khóa bắt tay.

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Thiết lập khóa lưu lượng bắt tay
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest
    S-->>C: Certificate máy chủ
    S-->>C: CertificateVerify máy chủ
    S-->>C: Finished máy chủ

    C->>S: Certificate máy khách hoặc danh sách rỗng
    C->>S: CertificateVerify máy khách nếu có chứng chỉ
    C->>S: Finished máy khách
    Note over C,S: Máy chủ xác minh chứng chỉ và bằng chứng khóa riêng
~~~

### Cấu trúc CertificateRequest trong TLS 1.3

CertificateRequest TLS 1.3 có:

- **certificate_request_context:** ngữ cảnh liên kết phản hồi với yêu cầu. Trường này rỗng trong bắt tay ban đầu.
- **extensions:** các extension mô tả thuật toán và tiêu chí chọn chứng chỉ.

Các extension có thể gồm:

- **signature_algorithms:** thuật toán chữ ký được chấp nhận cho CertificateVerify; đây là extension bắt buộc trong CertificateRequest TLS 1.3.
- **signature_algorithms_cert:** thuật toán chữ ký được chấp nhận khi xác minh chữ ký trên chứng chỉ, nếu được sử dụng.
- **certificate_authorities:** tên CA có thể giúp máy khách chọn chuỗi phù hợp.
- **oid_filters:** bộ lọc theo OID extension để giới hạn loại chứng chỉ được yêu cầu.

Không phải yêu cầu nào cũng có tất cả extension tùy chọn. Máy khách và máy chủ phải xử lý theo quy tắc TLS 1.3 và profile đã cấu hình.

### Phản hồi không có chứng chỉ

Nếu máy khách không có chứng chỉ phù hợp, nó gửi Certificate với danh sách rỗng. Nếu máy chủ yêu cầu xác thực bắt buộc, nó có thể từ chối bằng lỗi phù hợp, chẳng hạn certificate_required. Nếu chính sách cho phép tùy chọn, kết nối có thể tiếp tục mà không có danh tính máy khách được xác thực bằng chứng chỉ.

### CertificateVerify trong TLS 1.3

CertificateVerify của máy khách ký transcript bắt tay với ngữ cảnh xác thực máy khách được TLS 1.3 quy định. Điều này ràng buộc bằng chứng khóa riêng với đúng phiên và vai trò. Máy chủ xác minh chữ ký bằng khóa công khai trong chứng chỉ máy khách.

CertificateVerify hợp lệ vẫn chưa đủ để chấp nhận danh tính nếu chứng chỉ không có đường dẫn tin cậy, sai mục đích, hết hạn, bị thu hồi hoặc ánh xạ sang chủ thể không được phép.

## 7. So sánh trình tự TLS 1.2 và TLS 1.3

| Khía cạnh | TLS 1.2 | TLS 1.3 |
|---|---|---|
| Vị trí CertificateRequest | Trước ServerHelloDone trong bắt tay đầy đủ điển hình | Sau EncryptedExtensions và trước Certificate máy chủ |
| Cấu trúc yêu cầu | certificate_types, thuật toán chữ ký và danh sách CA | certificate_request_context và extensions |
| Bảo vệ thông điệp | Các thông điệp ban đầu thường hiển thị trước ChangeCipherSpec trong bắt tay đầy đủ | Thông điệp sau ServerHello được bảo vệ bằng khóa bắt tay |
| Certificate của máy khách | Được gửi sau ServerHelloDone nếu được yêu cầu | Được gửi sau Finished của máy chủ trong bắt tay ban đầu |
| CertificateVerify | Chứng minh quyền sử dụng khóa theo transcript TLS 1.2 | Chữ ký transcript có ngữ cảnh riêng theo TLS 1.3 |
| Xác thực sau bắt tay | Có thể liên quan đến renegotiation theo quy tắc TLS 1.2 | Có post-handshake authentication nếu được thương lượng |
| Tiếp tục phiên | Bắt tay rút gọn có thể không gửi lại toàn bộ chứng chỉ | PSK resumption có thể không gửi lại chứng chỉ trong lần bắt tay tiếp tục |

### Những điểm không nên suy diễn

- Không thấy CertificateRequest trong một trace không đủ chứng minh server không bao giờ dùng mTLS. Có thể đang quan sát phiên tiếp tục, một endpoint khác hoặc một chế độ xác thực sau bắt tay.
- Không thấy Certificate của máy khách không tự chứng minh máy chủ không yêu cầu nó; cần xác định phiên bản, khả năng giải mã và kết quả bắt tay.
- Một trace TLS 1.3 không giải mã được có thể chỉ hiển thị các record mã hóa, không cho biết thông điệp bắt tay bên trong.
- Một kết nối TLS thành công không chứng minh máy khách đã được xác thực bằng chứng chỉ nếu ứng dụng dùng TLS một chiều và xác thực bằng token ở tầng ứng dụng.

## 8. Thực hành quan sát một trace TLS

Mục tiêu thực hành là thu thập hai trace có thể so sánh: một kết nối chỉ xác thực máy chủ và một kết nối mTLS. Dùng môi trường kiểm thử được kiểm soát, chứng chỉ thử nghiệm và dữ liệu không nhạy cảm.

### Chuẩn bị hai endpoint

Tạo hoặc chọn hai endpoint:

- Endpoint A dùng TLS xác thực máy chủ, không gửi CertificateRequest trong bắt tay ban đầu.
- Endpoint B yêu cầu chứng chỉ máy khách; cấu hình chính sách required hoặc optional được ghi nhận rõ.

Cả hai endpoint nên có chứng chỉ máy chủ hợp lệ cho tên được dùng trong bài thực hành. Máy khách cần trust anchor phù hợp để xác minh máy chủ. Endpoint mTLS cần có trust store và profile dành cho chứng chỉ máy khách.

### Tạo kết nối mới

Mỗi lần thử nên dùng một kết nối mới để giảm nhầm lẫn do session resumption. Ghi lại:

- Thời điểm bắt đầu.
- Địa chỉ và cổng hai đầu.
- Tên dịch vụ được truy cập.
- Phiên bản TLS thương lượng.
- ALPN nếu có.
- Phiên có phải full handshake hay resumed handshake.
- Kết quả cuối cùng: hoàn tất, bị từ chối hay bị đóng.

Nếu mục tiêu là quan sát đầy đủ các thông điệp chứng chỉ, cần kiểm soát hoặc tắt session resumption trong môi trường thử nghiệm. Không thay đổi cấu hình production chỉ để phục vụ bài thực hành.

### Các điểm cần đánh dấu trong trace

1. ClientHello và phiên bản TLS được thương lượng.
2. ServerHello.
3. CertificateRequest có xuất hiện không?
4. Certificate của máy chủ có xuất hiện không?
5. Certificate của máy khách có xuất hiện không?
6. CertificateVerify của từng bên có xuất hiện không?
7. Finished của hai phía có hoàn tất không?
8. Có alert hoặc đóng kết nối trước khi bắt tay hoàn tất không?
9. Dữ liệu ứng dụng bắt đầu sau khi bắt tay hoàn tất hay không?

### Giới hạn quan sát TLS 1.2

Trong bắt tay TLS 1.2 đầy đủ thông thường, các thông điệp CertificateRequest và Certificate của máy khách được gửi trước ChangeCipherSpec. Vì vậy, nội dung các thông điệp này thường có thể quan sát trong packet capture không giải mã.

Tuy nhiên, phiên tiếp tục, renegotiation, bộ mật mã và cách bắt gói có thể làm trace khác đi. Hãy ghi rõ loại phiên và ngữ cảnh trước khi kết luận.

### Giới hạn quan sát TLS 1.3

Trong TLS 1.3, sau ServerHello, các thông điệp bắt tay được bảo vệ bằng khóa lưu lượng bắt tay. Một packet capture thông thường có thể cho thấy record mã hóa nhưng không cho biết bên trong có CertificateRequest hay Certificate nào.

Để đọc nội dung TLS 1.3, cần một nguồn giải mã hợp lệ trong môi trường thử nghiệm, chẳng hạn session secrets được xuất từ endpoint kiểm thử hoặc log chẩn đoán ở hai đầu. Bảo vệ các file chứa session secrets như dữ liệu nhạy cảm và xóa chúng theo quy trình sau bài thực hành. Không chia sẻ chúng cùng trace ra ngoài môi trường kiểm soát.

### Mẫu bảng ghi nhận quan sát

| Dấu hiệu | Endpoint TLS một chiều | Endpoint mTLS |
|---|---|---|
| ServerHello | Ghi nhận | Ghi nhận |
| CertificateRequest | Không có trong bắt tay ban đầu thông thường | Có nếu yêu cầu xác thực máy khách |
| Certificate máy chủ | Có trong full handshake chứng chỉ | Có trong full handshake chứng chỉ |
| Certificate máy khách | Không có trong bắt tay ban đầu | Có thể có hoặc rỗng tùy phản hồi |
| CertificateVerify máy khách | Không có | Có khi máy khách trình chứng chỉ ký |
| Kết quả xác thực máy khách ở TLS | Không được xác lập bằng chứng chỉ | Có nếu kiểm tra thành công |
| Finished | Xác nhận hoàn tất bắt tay | Xác nhận hoàn tất bắt tay nếu không bị từ chối |

## 9. Cách diễn giải kết quả quan sát

### Trường hợp A: TLS một chiều thành công

Trace cho thấy máy khách và máy chủ hoàn tất bắt tay, máy khách xác minh chứng chỉ máy chủ và không có CertificateRequest trong bắt tay ban đầu.

Kết luận phù hợp: kết nối đã thiết lập TLS với xác thực máy chủ theo cấu hình quan sát được. Không thể kết luận người dùng hoặc client không được xác thực ở tầng ứng dụng; ứng dụng có thể dùng token, cookie hoặc cơ chế khác.

### Trường hợp B: mTLS thành công

Trace cho thấy máy chủ yêu cầu chứng chỉ, máy khách trình chứng chỉ và bằng chứng khóa riêng, máy chủ chấp nhận rồi hai bên hoàn tất bắt tay.

Kết luận phù hợp: máy chủ đã xác thực máy khách bằng chứng chỉ trong phiên đó, theo trust store và chính sách áp dụng. Cần xem log phía máy chủ để biết chứng chỉ được ánh xạ thành Device ID, workload hoặc principal nào.

### Trường hợp C: Máy chủ yêu cầu nhưng máy khách không gửi chứng chỉ

Trace hoặc log giải mã cho thấy CertificateRequest nhưng phản hồi Certificate rỗng.

- Nếu policy required, máy chủ từ chối bắt tay.
- Nếu policy optional, máy chủ có thể tiếp tục nhưng không xác thực danh tính máy khách bằng chứng chỉ.

Không nên gọi kết nối optional là mTLS đã xác thực thành công chỉ vì máy chủ có gửi CertificateRequest.

### Trường hợp D: Máy khách gửi chứng chỉ nhưng bị từ chối

Có thể có nhiều nguyên nhân:

- Chuỗi không dẫn tới trust anchor được chấp nhận.
- Chứng chỉ hết hạn hoặc chưa đến thời điểm hiệu lực.
- Chứng chỉ bị thu hồi hoặc không kiểm tra được trạng thái theo chính sách.
- EKU hoặc Key Usage không phù hợp.
- Thuật toán hoặc chữ ký không được chấp nhận.
- SAN không ánh xạ tới danh tính thiết bị/workload đã đăng ký.
- CertificateVerify không hợp lệ.
- Principal đã bị khóa hoặc không còn được phép kết nối.

Trace thường chỉ cho thấy bắt tay thất bại hoặc alert; log phía máy chủ và CA mới giúp phân biệt nguyên nhân cụ thể.

## 10. Xác minh chứng chỉ máy khách ở phía máy chủ

mTLS chỉ có ý nghĩa khi máy chủ kiểm tra chứng chỉ theo profile và chính sách. Quy trình có thể chia thành các lớp.

### Xác minh đường dẫn

- Phân tích chứng chỉ và các chứng chỉ trung gian được cung cấp.
- Xây dựng đường dẫn tới trust anchor được phép.
- Xác minh chữ ký trên từng chứng chỉ.
- Kiểm tra Basic Constraints, path length, Name Constraints và critical extension nếu áp dụng.
- Không tin trust anchor chỉ vì máy khách gửi kèm trong chuỗi.

### Xác minh thời hạn và trạng thái

- Kiểm tra notBefore và notAfter.
- Dùng nguồn thời gian đủ tin cậy.
- Kiểm tra trạng thái thu hồi qua CRL, OCSP hoặc cơ chế nội bộ theo chính sách.
- Kiểm tra độ mới và chữ ký của thông tin trạng thái.
- Xác định hành vi khi không thể truy vấn trạng thái.

Chứng chỉ còn thời hạn vẫn có thể đã bị thu hồi. Hai kiểm tra này độc lập.

### Xác minh mục đích và khóa

- EKU phải phù hợp với client authentication nếu profile yêu cầu.
- Key Usage phải cho phép thao tác chữ ký cần thiết.
- Thuật toán và tham số khóa phải được chấp nhận.
- CertificateVerify phải hợp lệ với khóa công khai trong chứng chỉ và transcript phiên hiện tại.

### Ánh xạ danh tính

Sau khi xác minh PKI, máy chủ cần xác định chứng chỉ đại diện cho chủ thể nào. Có thể dùng URI SAN, otherName hoặc một thuộc tính được profile quản trị. Quy tắc ánh xạ cần xét trust domain, loại SAN, namespace, tenant và trạng thái principal.

Không nên lấy Subject CN hoặc SAN đầu tiên làm danh tính một cách mặc định. Không nên ánh xạ chỉ dựa trên chuỗi nếu nhiều CA hoặc tenant có thể cấp cùng giá trị.

## 11. Xác thực máy chủ ở phía máy khách vẫn bắt buộc

mTLS không loại bỏ yêu cầu máy khách xác minh máy chủ. Trong một kết nối mTLS thông thường, hai phía đều cần xác thực danh tính của bên kia.

Máy khách nên kiểm tra:

- Chuỗi máy chủ kết thúc tại trust anchor được cấu hình.
- Tên endpoint khớp SAN phù hợp với tên mà client định truy cập.
- Chứng chỉ còn hiệu lực và trạng thái thu hồi đáp ứng chính sách.
- EKU và Key Usage phù hợp với server authentication.
- Thuật toán và tham số khóa được chấp nhận.
- CertificateVerify của máy chủ chứng minh quyền sử dụng khóa riêng tương ứng trong phiên.

Nếu máy khách bỏ qua kiểm tra máy chủ nhưng vẫn gửi chứng chỉ của mình, nó có thể tiết lộ danh tính và cung cấp bằng chứng xác thực cho endpoint giả. Vì vậy, mTLS phải bảo vệ cả hai chiều theo chính sách.

## 12. Phân biệt xác thực TLS với ủy quyền ứng dụng

Chứng chỉ máy khách xác định chủ thể có thể kết nối. Nó không tự cấp quyền truy cập mọi tài nguyên.

Ví dụ, một workload có chứng chỉ hợp lệ và được ánh xạ thành principal inventory-reader. Ứng dụng có thể cho phép đọc dữ liệu tồn kho nhưng từ chối cập nhật giá hoặc quản lý tài khoản.

Sau khi xác thực, ứng dụng cần quyết định:

- Principal được truy cập tenant nào?
- Được gọi những API hoặc chức năng nào?
- Có thể đọc, ghi hay điều khiển tài nguyên nào?
- Quyền có phụ thuộc trạng thái thiết bị hoặc workload không?
- Khi chứng chỉ bị thu hồi hoặc principal bị khóa, phiên hiện tại có bị kết thúc không?

Một chứng chỉ hợp lệ không nên trở thành quyền quản trị rộng chỉ vì nó được CA nội bộ ký.

### TLS connection và application request

TLS xác thực ở mức kết nối. Một kết nối có thể được tái sử dụng cho nhiều request ứng dụng. Vì vậy, nếu một proxy hoặc service xử lý nhiều request trên cùng kết nối, cần bảo đảm danh tính TLS được gắn đúng với từng request và không bị nhầm giữa các tenant hoặc người dùng.

Nếu ứng dụng cần xác thực từng người dùng cuối, mTLS của workload hoặc gateway có thể là một lớp danh tính máy; người dùng cuối vẫn có thể cần xác thực riêng.

## 13. TLS kết thúc tại proxy hoặc gateway

Trong kiến trúc có load balancer, API gateway hoặc service mesh, TLS có thể kết thúc tại proxy. Khi đó, proxy là bên trực tiếp xác minh chứng chỉ máy khách. Dịch vụ phía sau có thể chỉ nhìn thấy kết nối từ proxy.

Nếu proxy chuyển danh tính đã xác minh sang dịch vụ phía sau, cần:

- Dùng kênh nội bộ được bảo vệ và xác thực giữa proxy với dịch vụ.
- Chỉ tin thông tin danh tính do proxy được ủy quyền tạo ra.
- Xóa hoặc ghi đè header danh tính do client tự gửi.
- Ràng buộc thông tin danh tính với đúng kết nối hoặc request.
- Ghi log issuer, serial hoặc fingerprint theo nhu cầu kiểm toán.
- Giới hạn proxy được phép đại diện cho tenant và nhóm workload nào.

Không nên tin một trường X-Client-Certificate hoặc X-Device-ID chỉ vì nó xuất hiện trong request. Nếu client có thể tự đặt header đó và dịch vụ phía sau không xác minh nguồn, kẻ tấn công có thể tự khai báo danh tính khác.

## 14. Quyết định khi mTLS là bắt buộc hay tùy chọn

### Dùng mTLS bắt buộc

Phù hợp khi mọi client hợp lệ đều có thể được cấp chứng chỉ và danh tính máy khách là điều kiện để mở kết nối hoặc thực hiện chức năng.

Ví dụ:

- Kết nối giữa workload nội bộ đã đăng ký.
- Thiết bị công nghiệp được quản lý.
- API quản trị chỉ dành cho client có chứng chỉ.
- Kênh trao đổi giữa các gateway thuộc cùng trust domain.

Cần có quy trình cấp phát, gia hạn, thay khóa, thu hồi và hỗ trợ thiết bị trước khi bật chính sách required. Nếu chưa có khả năng cấp chứng chỉ cho mọi client hợp lệ, có thể gây gián đoạn diện rộng.

### Dùng mTLS tùy chọn

Phù hợp khi cùng endpoint cần phục vụ nhóm có chứng chỉ và nhóm không có chứng chỉ, hoặc danh tính bổ sung chỉ cần cho một số chức năng.

Tuy nhiên, ứng dụng phải giữ trạng thái xác thực rõ ràng. Kết nối không có chứng chỉ không được mặc định nhận quyền giống kết nối đã xác thực mTLS. Các endpoint hoặc chức năng nhạy cảm cần kiểm tra principal đã được xác minh.

### Chọn endpoint riêng

Trong một số kiến trúc, tách endpoint mTLS và endpoint TLS thông thường giúp chính sách dễ hiểu hơn. Ví dụ, endpoint công khai phục vụ người dùng và endpoint nội bộ chỉ nhận workload đã đăng ký.

Cách này có thể tăng số lượng endpoint và yêu cầu quản lý cấu hình, DNS, chứng chỉ máy chủ và giám sát riêng. Quyết định cần dựa trên ranh giới tin cậy và nhu cầu vận hành.

## 15. Hiệu năng, khả năng tương thích và quyền riêng tư

### Chi phí bắt tay

mTLS thêm việc máy chủ gửi yêu cầu, máy khách gửi chuỗi chứng chỉ và tạo chữ ký xác thực. Điều này có thể làm tăng kích thước dữ liệu bắt tay, chi phí xử lý chữ ký và công việc xác minh chuỗi.

Trong bắt tay TLS 1.2 hoặc TLS 1.3 ban đầu thông thường, chứng chỉ máy khách có thể được trao đổi trong cùng lượt bắt tay đã có; mTLS không nhất thiết thêm một round trip riêng chỉ vì có client certificate. Post-handshake authentication có thể tạo thêm trao đổi sau khi bắt tay chính đã hoàn tất.

Các chuỗi chứng chỉ dài, thiết bị yếu hoặc truy vấn trạng thái thu hồi từ xa có thể làm tăng độ trễ đáng kể. Cần đo trong môi trường thực tế thay vì chỉ suy luận từ số thông điệp.

### Khả năng tương thích

Client cần có chứng chỉ phù hợp, khóa riêng có thể sử dụng và trust store đúng. Thiết bị cũ, trình duyệt, gateway hoặc thư viện TLS có thể hỗ trợ khác nhau về thuật toán, profile và post-handshake authentication.

Cần xác minh khả năng tương thích của toàn bộ hai đầu kết nối và các proxy trung gian.

### Quyền riêng tư danh tính

Chứng chỉ máy khách có thể tiết lộ định danh tổ chức, thiết bị hoặc người dùng.

Trong bắt tay TLS 1.2 đầy đủ thông thường, Certificate của máy khách được gửi trước ChangeCipherSpec nên nội dung có thể quan sát trên đường truyền. TLS 1.3 bảo vệ các thông điệp bắt tay sau ServerHello, nên Certificate của máy khách trong luồng này được mã hóa.

Dù giao thức bảo vệ nội dung, log, proxy, hệ thống cấp phát và kho chứng chỉ vẫn có thể lưu thông tin định danh. Hãy giới hạn dữ liệu SAN ở mức cần thiết và kiểm soát quyền truy cập log.

### Session resumption

Phiên tiếp tục có thể không trao đổi lại toàn bộ chứng chỉ. Vì vậy, không nên giả định mỗi kết nối mới đều thực hiện lại đầy đủ các bước xác thực chứng chỉ. Hệ thống cần xác định trạng thái xác thực nào được kế thừa khi tiếp tục phiên, thời gian hiệu lực của trạng thái đó và cách áp dụng thu hồi hoặc khóa principal.

## 16. Post-handshake authentication trong TLS 1.3

TLS 1.3 hỗ trợ yêu cầu chứng chỉ máy khách sau khi bắt tay chính hoàn tất, nếu khả năng này đã được thương lượng. Máy khách báo hỗ trợ post_handshake_auth trong ClientHello. Sau đó máy chủ có thể gửi CertificateRequest với context không rỗng để yêu cầu xác thực bổ sung.

Cơ chế này hữu ích khi dịch vụ chỉ cần danh tính máy khách ở một giai đoạn sau. Tuy nhiên:

- Nó không phải renegotiation kiểu TLS 1.2.
- Ứng dụng cần kiểm soát chức năng nào được phép trước khi xác thực bổ sung.
- Phản hồi cần được liên kết với đúng context của yêu cầu.
- Cần xác minh khả năng hỗ trợ ở cả hai đầu và các thành phần trung gian.
- Không nên xem kết nối đã hoàn tất bắt tay chính là đã có danh tính mTLS nếu client certificate chưa được xác minh.

Với nhiều hệ thống, xác thực trong bắt tay ban đầu hoặc dùng endpoint riêng sẽ dễ vận hành và kiểm thử hơn.

## 17. Ma trận kiểm thử so sánh TLS một chiều và mTLS

Hãy dùng cùng một máy khách thử nghiệm và thay đổi một điều kiện mỗi lần. Ghi kết quả ở cả phía máy khách và máy chủ.

| Ca kiểm thử | Cấu hình/đầu vào | Kết quả mong đợi |
|---|---|---|
| 1. TLS một chiều hợp lệ | Server cert đúng tên, chuỗi tin cậy | Kết nối hoàn tất; máy chủ không có client identity từ chứng chỉ TLS |
| 2. mTLS hợp lệ | Client cert đúng profile, khóa riêng sử dụng được | Máy chủ xác minh và ánh xạ đúng principal |
| 3. Không gửi client cert | Server yêu cầu required | Bắt tay bị từ chối |
| 4. Không gửi client cert | Server cấu hình optional | Kết nối có thể hoàn tất nhưng không có client identity bằng chứng chỉ |
| 5. Client cert từ CA lạ | Trust anchor không được chấp nhận | Máy chủ từ chối xác thực |
| 6. Client cert hết hạn | notAfter đã qua | Máy chủ từ chối theo chính sách thời gian |
| 7. Client cert chưa có hiệu lực | Chưa tới notBefore | Máy chủ từ chối theo chính sách thời gian |
| 8. Sai EKU | Không phù hợp client authentication | Máy chủ từ chối theo profile |
| 9. Sai Key Usage | Không cho phép thao tác chữ ký cần thiết | Máy chủ từ chối |
| 10. SAN không ánh xạ | Chứng chỉ hợp lệ nhưng principal không được đăng ký | Máy chủ từ chối hoặc giới hạn theo chính sách |
| 11. CertificateVerify sai | Bằng chứng chữ ký không hợp lệ | Bắt tay thất bại |
| 12. Chứng chỉ bị thu hồi | Trạng thái thu hồi đã được công bố và kiểm tra | Máy chủ từ chối theo chính sách trạng thái |
| 13. Server cert sai tên | SAN không khớp endpoint | Máy khách từ chối |
| 14. Server cert từ CA lạ | Trust anchor không được chấp nhận | Máy khách từ chối |
| 15. TLS 1.3 trace không giải mã | Chỉ có packet capture thông thường | Không kết luận thiếu CertificateRequest chỉ từ record mã hóa |
| 16. Session resumption | Phiên tiếp tục thay vì full handshake | Ghi nhận việc chứng chỉ có thể không được gửi lại; kiểm tra chính sách kế thừa xác thực |

### Ghi nhận bằng chứng

Mỗi ca kiểm thử nên lưu:

- Phiên bản TLS và loại handshake.
- Cấu hình required/optional.
- Chứng chỉ và profile thử nghiệm.
- Kết quả xác minh chuỗi và trạng thái.
- Log quyết định của máy chủ.
- Trace gói tin đã loại bỏ dữ liệu nhạy cảm.
- Kết quả mong đợi và kết quả thực tế.
- Lý do chấp nhận hoặc từ chối.

Không đưa khóa riêng hoặc session secrets vào báo cáo kiểm thử. Nếu cần file giải mã trace, lưu trong vùng kiểm soát và xóa theo quy trình.

## 18. Checklist đánh giá thiết kế

### Ranh giới xác thực

- [ ] Đã xác định máy chủ cần xác thực máy khách ở tầng TLS hay ở tầng ứng dụng?
- [ ] Đã xác định endpoint nào yêu cầu mTLS?
- [ ] Chính sách required hoặc optional được mô tả rõ?
- [ ] Kết nối không có client cert có bị giới hạn đúng chức năng?
- [ ] Danh tính TLS được phân biệt với danh tính người dùng cuối?

### Chứng chỉ và khóa

- [ ] Client certificate có profile riêng và SAN được quản trị?
- [ ] EKU và Key Usage phù hợp client authentication?
- [ ] Máy chủ kiểm tra trust chain, thời hạn và trạng thái thu hồi?
- [ ] CertificateVerify được kiểm tra để chứng minh quyền sử dụng khóa riêng?
- [ ] Có quy trình gia hạn, rekey và thu hồi?
- [ ] Có chính sách xử lý khi không thể kiểm tra trạng thái thu hồi?

### Quan sát và vận hành

- [ ] Trace được phân loại là full handshake hay resumed handshake?
- [ ] Có phân biệt TLS 1.2 và TLS 1.3 khi đọc vị trí thông điệp?
- [ ] Có nguồn giải mã hoặc log endpoint khi cần quan sát TLS 1.3?
- [ ] Có theo dõi lỗi xác thực theo issuer, profile và nguyên nhân?
- [ ] Có bảo vệ thông tin định danh và session secrets?
- [ ] Nếu TLS kết thúc tại proxy, danh tính được chuyển tiếp qua kênh tin cậy?

### Ủy quyền và sự cố

- [ ] Principal được ánh xạ sang quyền tối thiểu?
- [ ] Có cơ chế khóa principal và kết thúc phiên khi thiết bị bị thu hồi?
- [ ] Có xử lý riêng cho tenant và trust domain?
- [ ] Có kiểm thử chứng chỉ sai CA, sai EKU, hết hạn, bị thu hồi và chữ ký sai?
- [ ] Có phương án chuyển đổi khi CA hoặc khóa ký bị xâm phạm?

## 19. Bài tập phân tích trace

Một dịch vụ nội bộ có hai endpoint. Endpoint A dùng TLS xác thực máy chủ và xác thực workload bằng token ở tầng ứng dụng. Endpoint B yêu cầu mTLS với chứng chỉ client được cấp từ PKI nội bộ. Một nhóm vận hành thu được hai packet capture: trace A hoàn tất bắt tay TLS 1.3; trace B có ServerHello rồi các record bắt tay mã hóa, sau đó kết nối bị đóng. Không có session secrets để giải mã trace B.

Hãy phân tích:

1. Vì sao trace A hoàn tất không chứng minh workload đã được xác thực bằng chứng chỉ máy khách?
2. Với trace B, có thể kết luận CertificateRequest đã được gửi hay chưa chỉ từ packet capture không giải mã?
3. Cần thu thập dữ liệu nào từ máy chủ để biết nó đã yêu cầu chứng chỉ và vì sao kết nối bị đóng?
4. Nếu log cho thấy client gửi Certificate rỗng, chính sách required và optional dẫn tới kết quả khác nhau thế nào?
5. Nếu client gửi chứng chỉ có chuỗi hợp lệ nhưng SAN không ánh xạ tới registry, máy chủ nên xử lý ra sao?
6. Vì sao CertificateVerify cần thiết khi máy khách trình chứng chỉ có khóa ký?
7. Nếu trace B thực ra là phiên tiếp tục, vì sao có thể không thấy toàn bộ thông điệp chứng chỉ?
8. Nếu proxy kết thúc mTLS rồi chuyển request tới dịch vụ phía sau, dịch vụ cần bảo vệ thông tin principal như thế nào?
9. Nếu workload bị thu hồi trong khi kết nối TLS đang mở, hệ thống cần cân nhắc những hành động nào?
10. Nếu cần quan sát nội dung bắt tay TLS 1.3, làm thế nào thu thập bằng chứng mà không làm lộ session secrets?

**Gợi ý tự kiểm tra:**

- Endpoint A xác thực workload bằng token ở tầng ứng dụng; TLS chỉ xác thực máy chủ trong mô hình đã mô tả.
- Record mã hóa sau ServerHello của TLS 1.3 không cho biết nội dung thông điệp nếu không giải mã.
- Dùng log TLS ở server, log xác minh chứng chỉ, log ứng dụng và cấu hình endpoint để xác định nguyên nhân.
- Required từ chối khi không có chứng chỉ phù hợp; optional có thể tiếp tục nhưng không có client identity bằng chứng chỉ.
- SAN không ánh xạ thì không cấp principal hoặc quyền dựa trên danh tính đó.
- CertificateVerify chứng minh khả năng sử dụng khóa riêng và ràng buộc bằng chứng với phiên hiện tại.
- Session resumption có thể không gửi lại toàn bộ chứng chỉ; cần ghi nhận loại handshake.
- Proxy cần xác minh client, xóa header do client tự khai báo và chuyển principal qua kênh nội bộ được xác thực.
- Thu hồi có thể yêu cầu chặn request mới, đóng hoặc giới hạn phiên hiện tại và cập nhật trạng thái principal theo chính sách.
- Chỉ giải mã trong môi trường thử nghiệm được kiểm soát, giới hạn quyền truy cập và xóa session secrets sau khi dùng.

TLS một chiều xác thực máy chủ bằng chứng chỉ; mTLS bổ sung xác thực máy khách bằng chứng chỉ trong cùng kết nối TLS. Khi quan sát, hãy tìm CertificateRequest, Certificate, CertificateVerify và kết quả Finished, đồng thời phân biệt phiên đầy đủ với phiên tiếp tục. TLS 1.2 và TLS 1.3 khác nhau về vị trí và khả năng quan sát các thông điệp bắt tay. Cuối cùng, chứng chỉ hợp lệ chỉ xác lập danh tính theo PKI; ứng dụng vẫn phải ánh xạ principal, áp dụng ủy quyền và quản lý vòng đời chứng chỉ.
