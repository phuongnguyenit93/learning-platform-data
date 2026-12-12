# CertificateRequest và vị trí yêu cầu chứng chỉ máy khách trong bắt tay TLS

## Mục tiêu

Trong TLS, máy khách thường xác minh chứng chỉ của máy chủ để biết mình đang kết nối đúng dịch vụ. Một số hệ thống cần xác thực hai chiều: máy chủ cũng phải xác minh danh tính của máy khách trước khi cho phép kết nối hoặc cấp quyền truy cập. Cơ chế này thường được gọi là xác thực máy khách bằng chứng chỉ (client certificate authentication) hoặc mutual TLS (mTLS).

Thông điệp **CertificateRequest** là cách máy chủ yêu cầu máy khách trình chứng chỉ trong quá trình bắt tay TLS. Vị trí của thông điệp, cấu trúc yêu cầu và cách máy khách phản hồi có khác biệt giữa TLS 1.2 và TLS 1.3. Hiểu đúng trình tự giúp tránh nhầm CertificateRequest với CSR, hiểu khi nào chứng chỉ máy khách được gửi và xác định các bước máy chủ phải kiểm tra trước khi tin danh tính.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung tập trung vào nguyên tắc giao thức và bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Giải thích mục đích của CertificateRequest trong TLS.
- Phân biệt CertificateRequest với Certificate, CertificateVerify và CSR.
- Xác định vị trí CertificateRequest trong bắt tay TLS 1.2 và TLS 1.3.
- Giải thích các thông tin máy chủ có thể đưa vào yêu cầu để hướng dẫn chọn chứng chỉ.
- Mô tả cách máy khách phản hồi khi có hoặc không có chứng chỉ phù hợp.
- Phân biệt xác thực máy khách trong bắt tay ban đầu với xác thực sau bắt tay của TLS 1.3.
- Nêu các bước máy chủ cần thực hiện để xác minh chứng chỉ và bằng chứng sở hữu khóa.
- Phân biệt xác thực chứng chỉ với quyết định ủy quyền truy cập.

## 1. CertificateRequest dùng để làm gì?

TLS hỗ trợ xác thực máy chủ và, khi cần, xác thực máy khách. Trong một kết nối TLS thông thường chỉ có xác thực máy chủ, máy khách kiểm tra chứng chỉ máy chủ và máy chủ không yêu cầu chứng chỉ của máy khách. Với mTLS, hai phía xác thực danh tính của nhau bằng chứng chỉ hoặc cơ chế xác thực được giao thức cho phép.

**CertificateRequest là thông điệp do máy chủ gửi để yêu cầu máy khách cung cấp chứng chỉ.** Nó xuất hiện trong bắt tay khi máy chủ muốn xác thực máy khách bằng chứng chỉ. Thông điệp này có thể chỉ ra các thuật toán chữ ký, CA hoặc tiêu chí chứng chỉ mà máy chủ chấp nhận để máy khách lựa chọn một chứng chỉ phù hợp.

CertificateRequest không phải là chứng chỉ, không chứa khóa riêng của máy khách và không phải yêu cầu cấp chứng chỉ gửi đến CA. Nó chỉ là một phần của trao đổi TLS giữa hai đầu kết nối.

### Phân biệt các khái niệm dễ nhầm

| Thành phần | Ai gửi? | Mục đích |
|---|---|---|
| CertificateRequest | Máy chủ TLS gửi cho máy khách | Yêu cầu máy khách trình chứng chỉ để xác thực |
| Certificate | Máy chủ hoặc máy khách gửi | Trình chứng chỉ và có thể cả chuỗi chứng chỉ cần thiết |
| CertificateVerify | Bên trình chứng chỉ gửi khi cần | Chứng minh khả năng sử dụng khóa riêng tương ứng bằng chữ ký trên transcript bắt tay |
| CSR (Certificate Signing Request) | Chủ thể xin cấp chứng chỉ gửi CA | Đề nghị CA phát hành chứng chỉ cho khóa công khai và định danh được yêu cầu |

CSR thuộc quy trình đăng ký và cấp phát chứng chỉ. CertificateRequest thuộc quy trình bắt tay TLS. Một máy khách có thể đã được CA cấp chứng chỉ từ trước; khi máy chủ gửi CertificateRequest, máy khách chọn và trình chứng chỉ hiện có nếu đáp ứng yêu cầu.

### CertificateRequest không tự xác thực máy khách

Việc máy chủ gửi CertificateRequest không có nghĩa máy khách đã được xác thực. Máy chủ mới chỉ yêu cầu thông tin xác thực. Máy khách phải gửi chứng chỉ và, trong cơ chế xác thực bằng chữ ký, tạo CertificateVerify bằng khóa riêng tương ứng. Sau đó máy chủ mới xác minh chuỗi chứng chỉ, mục đích, định danh, chữ ký và chính sách.

Nếu máy khách gửi một chứng chỉ có chữ ký CA hợp lệ nhưng không chứng minh được quyền sử dụng khóa riêng, máy chủ không thể kết luận máy khách kiểm soát khóa. Tương tự, nếu máy khách chứng minh được khóa riêng nhưng chứng chỉ không được máy chủ tin cậy hoặc không phù hợp mục đích, xác thực vẫn thất bại.

## 2. Vị trí trong bắt tay TLS 1.2

Trong một bắt tay TLS 1.2 điển hình có xác thực máy chủ bằng chứng chỉ và có yêu cầu xác thực máy khách, máy chủ gửi CertificateRequest sau khi trình bày chứng chỉ máy chủ và các thông điệp liên quan, nhưng trước ServerHelloDone.

Trình tự khái quát:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate (chứng chỉ máy chủ)
    S-->>C: ServerKeyExchange (nếu cần)
    S-->>C: CertificateRequest
    S-->>C: ServerHelloDone

    C->>S: Certificate (chứng chỉ máy khách hoặc danh sách rỗng)
    C->>S: ClientKeyExchange
    C->>S: CertificateVerify (nếu trình chứng chỉ ký)
    C->>S: ChangeCipherSpec
    C->>S: Finished

    S-->>C: ChangeCipherSpec
    S-->>C: Finished
~~~

Sơ đồ thể hiện luồng phổ biến. Một số thông điệp như ServerKeyExchange phụ thuộc bộ mật mã và phương thức trao đổi khóa; trình tự chi tiết cũng chịu ảnh hưởng của chế độ bắt tay được thương lượng. Điểm cần nhớ là CertificateRequest nằm trong phần thông điệp của máy chủ, trước ServerHelloDone, và máy khách phản hồi bằng thông điệp Certificate trong phần bắt tay của mình.

### Nội dung CertificateRequest trong TLS 1.2

CertificateRequest của TLS 1.2 có thể chứa các thông tin như:

- **certificate_types:** những loại chứng chỉ hoặc kiểu khóa/chữ ký máy chủ chấp nhận cho xác thực máy khách.
- **supported_signature_algorithms:** các thuật toán chữ ký được chấp nhận trong TLS 1.2.
- **certificate_authorities:** danh sách tên Distinguished Name của các CA mà máy chủ chấp nhận hoặc muốn dùng làm gợi ý chọn chuỗi chứng chỉ.

Trường thuật toán chữ ký được bổ sung trong TLS 1.2; các phiên bản TLS cũ hơn có cấu trúc yêu cầu khác. Không nên lấy cấu trúc của TLS 1.2 áp dụng nguyên trạng cho TLS 1.3.

### Máy khách phản hồi trong TLS 1.2

Sau khi nhận CertificateRequest, máy khách tìm chứng chỉ phù hợp với các yêu cầu và chính sách của mình. Nếu có chứng chỉ phù hợp, máy khách gửi thông điệp Certificate chứa chứng chỉ đầu cuối và các chứng chỉ trung gian cần thiết theo quy tắc giao thức.

Nếu không có chứng chỉ phù hợp hoặc không muốn trình chứng chỉ theo chính sách, máy khách có thể gửi thông điệp Certificate với danh sách chứng chỉ rỗng. Máy chủ sẽ quyết định yêu cầu này là bắt buộc hay tùy chọn. Nếu chứng chỉ là bắt buộc, máy chủ có thể kết thúc bắt tay; nếu tùy chọn, máy chủ có thể tiếp tục nhưng không có danh tính máy khách được xác thực bằng chứng chỉ.

Khi máy khách trình chứng chỉ có khả năng ký, nó gửi CertificateVerify để chứng minh quyền sử dụng khóa riêng. Thông điệp này ký dữ liệu bắt tay theo quy tắc TLS 1.2, giúp liên kết bằng chứng khóa riêng với chính phiên bắt tay đang diễn ra.

## 3. Vị trí trong bắt tay TLS 1.3

TLS 1.3 thay đổi cấu trúc và trình tự bắt tay. Trong bắt tay ban đầu có yêu cầu xác thực máy khách, CertificateRequest được máy chủ gửi sau EncryptedExtensions và trước Certificate của máy chủ.

Trình tự khái quát:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello
    S-->>C: ServerHello
    Note over C,S: Hai bên thiết lập khóa lưu lượng bắt tay
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest (nếu yêu cầu xác thực máy khách)
    S-->>C: Certificate (chứng chỉ máy chủ)
    S-->>C: CertificateVerify
    S-->>C: Finished

    C->>S: Certificate (chứng chỉ máy khách hoặc danh sách rỗng)
    C->>S: CertificateVerify (nếu có chứng chỉ)
    C->>S: Finished
~~~

Trong TLS 1.3, các thông điệp sau ServerHello trong phần bắt tay chính được bảo vệ bằng khóa lưu lượng bắt tay. Vì vậy, CertificateRequest ở vị trí này được mã hóa và xác thực ở tầng TLS. Việc bảo vệ thông điệp giúp hạn chế quan sát nội dung yêu cầu bởi người nghe thụ động trên đường truyền.

Máy chủ gửi CertificateRequest trước khi hoàn tất phần xác thực máy chủ của nó. Máy khách nhận yêu cầu, lựa chọn chứng chỉ nếu có và gửi phản hồi sau các thông điệp của máy chủ. CertificateVerify của máy khách ký transcript bắt tay theo ngữ cảnh dành riêng cho xác thực máy khách, qua đó chứng minh quyền sử dụng khóa riêng và ràng buộc chữ ký với phiên TLS hiện tại.

### Cấu trúc CertificateRequest trong TLS 1.3

CertificateRequest của TLS 1.3 có hai phần chính:

- **certificate_request_context:** chuỗi byte xác định ngữ cảnh của yêu cầu. Trong bắt tay ban đầu, trường này rỗng. Trong xác thực sau bắt tay, trường này không rỗng và được dùng để liên kết phản hồi với yêu cầu tương ứng.
- **extensions:** các extension mô tả tiêu chí chọn chứng chỉ và thuật toán.

Các extension có thể bao gồm:

- **signature_algorithms:** danh sách thuật toán chữ ký mà máy chủ chấp nhận cho CertificateVerify; đây là extension bắt buộc trong CertificateRequest TLS 1.3.
- **signature_algorithms_cert:** khi được sử dụng, mô tả các thuật toán chữ ký được chấp nhận để xác minh chữ ký trên chứng chỉ.
- **certificate_authorities:** danh sách tên CA có thể giúp máy khách chọn chứng chỉ và chuỗi phù hợp.
- **oid_filters:** bộ lọc theo OID extension, giúp giới hạn loại chứng chỉ mà máy chủ muốn nhận.

Không phải mọi yêu cầu đều chứa tất cả extension tùy chọn. Máy khách cần xử lý các extension theo quy tắc TLS 1.3 và chính sách chứng chỉ của mình.

### Vì sao có certificate_request_context?

Trong bắt tay ban đầu, context rỗng vì chỉ có một yêu cầu xác thực máy khách thuộc luồng bắt tay đó. Với xác thực sau bắt tay, context được dùng để phân biệt yêu cầu và phản hồi, tránh nhầm một phản hồi Certificate với một yêu cầu khác. Máy khách phải đưa lại context tương ứng trong thông điệp Certificate phản hồi.

Context không phải định danh người dùng, không phải nonce dùng thay thế toàn bộ cơ chế chống phát lại và không phải bằng chứng quyền sở hữu khóa. Nó là thành phần giao thức để liên kết đúng các thông điệp xác thực.

## 4. Máy chủ đưa ra tiêu chí chọn chứng chỉ như thế nào?

CertificateRequest có thể cung cấp thông tin để máy khách chọn chứng chỉ phù hợp. Máy chủ cần hiểu rằng những thông tin này hỗ trợ lựa chọn, còn việc chấp nhận cuối cùng vẫn do quy trình xác minh chứng chỉ và chính sách máy chủ quyết định.

### Thuật toán chữ ký

Máy chủ thông báo những thuật toán chữ ký mà nó chấp nhận. Máy khách cần chọn chứng chỉ có khóa và khả năng chữ ký tương thích. Nếu chứng chỉ phù hợp về danh tính nhưng khóa không thể thực hiện thuật toán được chấp nhận, máy khách không thể hoàn thành xác thực theo yêu cầu đó.

Cần phân biệt:

- Thuật toán dùng để ký CertificateVerify trong phiên TLS.
- Thuật toán dùng để ký các chứng chỉ trong chuỗi CA.
- Thuật toán khóa công khai và tham số của khóa trong chứng chỉ.

Các nhóm thuật toán này có thể có chính sách khác nhau. TLS 1.3 có thể dùng signature_algorithms và signature_algorithms_cert để biểu đạt các yêu cầu liên quan.

### Danh sách CA được chấp nhận

Extension certificate_authorities có thể chứa các Distinguished Name của CA mà máy chủ chấp nhận. Máy khách có thể dùng danh sách này như một gợi ý để chọn chứng chỉ có đường dẫn phù hợp.

Ví dụ, một tổ chức có nhiều CA nội bộ và máy chủ chỉ chấp nhận chứng chỉ từ một số CA. Danh sách CA giúp máy khách tránh trình một chứng chỉ không có khả năng tạo đường dẫn được máy chủ chấp nhận.

Tuy nhiên, danh sách CA trong CertificateRequest không tự tạo ra niềm tin. Máy chủ vẫn phải xây dựng và xác minh đường dẫn đến trust anchor đã cấu hình. Một tên CA xuất hiện trong yêu cầu không chứng minh chữ ký của CA đó hợp lệ, không chứng minh chứng chỉ chưa bị thu hồi và không cấp quyền truy cập.

### Bộ lọc OID

Trong TLS 1.3, oid_filters có thể được dùng để chỉ ra các OID extension và giá trị mà máy chủ yêu cầu chứng chỉ phải đáp ứng. Cơ chế này có ích trong môi trường có profile chứng chỉ chuyên biệt. Máy khách cần xem bộ lọc như tiêu chí chọn chứng chỉ; máy chủ vẫn xác minh extension thực tế trong chứng chỉ được gửi.

### CertificateRequest không chỉ định toàn bộ danh tính ứng dụng

CertificateRequest không nhất thiết nói rằng máy chủ muốn một tên người dùng cụ thể hoặc một vai trò ứng dụng cụ thể. Nó chủ yếu yêu cầu chứng chỉ thỏa các tiêu chí mật mã và PKI. Sau khi chứng chỉ được xác minh, ứng dụng cần ánh xạ định danh trong SAN, Subject hoặc extension chuyên biệt sang danh tính và quyền truy cập theo chính sách.

## 5. Cách máy khách chọn chứng chỉ để gửi

Khi nhận CertificateRequest, máy khách cần tìm một chứng chỉ đáp ứng đồng thời các điều kiện kỹ thuật và chính sách.

Một quy trình lựa chọn có thể gồm:

1. Xác định yêu cầu thuộc bắt tay ban đầu hay xác thực sau bắt tay.
2. Đọc danh sách thuật toán chữ ký và các bộ lọc được cung cấp.
3. Tìm chứng chỉ có khóa công khai và loại chữ ký tương thích.
4. Kiểm tra chứng chỉ có mục đích client authentication phù hợp hay không.
5. Kiểm tra chứng chỉ và chuỗi có thể xây dựng đường dẫn tới CA mà máy chủ có thể chấp nhận hay không.
6. Kiểm tra khóa riêng tương ứng có sẵn và được phép sử dụng không.
7. Áp dụng chính sách cục bộ để chọn chứng chỉ đại diện đúng người dùng, thiết bị hoặc workload.
8. Gửi chứng chỉ và bằng chứng sở hữu khóa theo trình tự TLS.

### Mục đích sử dụng của chứng chỉ

Nếu chứng chỉ có Extended Key Usage, nó cần cho phép mục đích client authentication khi hồ sơ và chính sách yêu cầu. Nếu EKU không có mặt, cách diễn giải tuân theo quy tắc chứng chỉ và chính sách của bên xác thực; không nên tự suy ra mọi chứng chỉ đều dùng được cho mọi mục đích.

Nếu Key Usage có mặt, nó phải cho phép thao tác chữ ký cần thiết cho CertificateVerify. Với xác thực TLS dựa trên chữ ký, quyền digitalSignature thường là điều kiện liên quan. Chứng chỉ chỉ được phép mã hóa hoặc thỏa thuận khóa không tự động phù hợp để ký bằng chứng xác thực máy khách.

### Danh tính và phạm vi

Máy khách nên chọn chứng chỉ đại diện cho đúng danh tính và phạm vi được phép. Ví dụ, chứng chỉ thiết bị không nên được chọn thay cho chứng chỉ cá nhân chỉ vì cả hai cùng được một CA ký. Chứng chỉ của một workload ở môi trường thử nghiệm không nên được trình cho dịch vụ production nếu chính sách phân tách môi trường không cho phép.

Một chứng chỉ có thể thỏa điều kiện thuật toán nhưng sai chủ thể hoặc sai mục đích. Máy khách cần chính sách lựa chọn rõ ràng để tránh gửi nhầm chứng chỉ.

### Khóa riêng phải sử dụng được

Có chứng chỉ trong kho không có nghĩa máy khách có thể chứng minh quyền kiểm soát khóa. Khóa riêng có thể nằm trong phần cứng bảo mật, kho khóa hoặc dịch vụ ký. Máy khách cần có quyền sử dụng khóa theo chính sách và tạo được chữ ký CertificateVerify. Khóa không cần xuất ra dạng thô để thực hiện thao tác ký.

## 6. Máy khách không có chứng chỉ phù hợp

CertificateRequest có thể được gửi trong một môi trường mà không phải mọi máy khách đều có chứng chỉ. Giao thức cho phép máy khách phản hồi bằng một thông điệp Certificate với danh sách chứng chỉ rỗng khi không có chứng chỉ phù hợp hoặc không trình chứng chỉ.

Máy chủ phải xác định trước yêu cầu là bắt buộc hay tùy chọn:

- **Bắt buộc (required):** nếu máy khách không cung cấp chứng chỉ hợp lệ, máy chủ kết thúc bắt tay hoặc từ chối kết nối theo quy tắc giao thức.
- **Tùy chọn (optional):** máy chủ có thể tiếp tục kết nối mà không có danh tính máy khách được xác thực bằng chứng chỉ; ứng dụng cần quyết định có cho phép chức năng tiếp theo hay không.

Không nên nhầm “máy khách đã gửi Certificate message” với “máy khách đã được xác thực”. Một danh sách chứng chỉ rỗng không cung cấp danh tính. Một danh sách có chứng chỉ cũng chưa đủ cho đến khi máy chủ xác minh chuỗi và CertificateVerify.

### Vì sao không nên mặc định mọi máy khách đều có chứng chỉ?

Trong hệ thống mở hoặc dịch vụ phục vụ nhiều nhóm người dùng, chứng chỉ máy khách có thể không được cài đặt cho mọi chủ thể. Máy chủ có thể cần cơ chế xác thực thay thế hoặc endpoint riêng cho nhóm có mTLS.

Với hệ thống nội bộ yêu cầu mTLS bắt buộc, quy trình cấp phát, gia hạn và thu hồi chứng chỉ máy khách phải được vận hành trước khi bật chính sách required. Nếu không, các máy khách hợp lệ có thể bị khóa khỏi dịch vụ do thiếu chứng chỉ hoặc không thể sử dụng khóa riêng.

## 7. CertificateVerify chứng minh quyền sử dụng khóa riêng

Certificate chứa khóa công khai và định danh được CA ký. Nó không tự chứng minh bên gửi hiện tại đang kiểm soát khóa riêng tương ứng. CertificateVerify cung cấp bằng chứng mật mã trong phiên TLS.

Trong TLS 1.3, bên gửi chứng chỉ tạo chữ ký trên transcript bắt tay với cấu trúc đầu vào và ngữ cảnh được giao thức quy định. Chữ ký này gắn bằng chứng sở hữu khóa với đúng phiên và đúng vai trò. Máy chủ xác minh chữ ký bằng khóa công khai trong chứng chỉ máy khách.

Trong TLS 1.2, CertificateVerify cũng chứng minh quyền sử dụng khóa riêng bằng cách ký dữ liệu bắt tay đã được quy định. Cấu trúc và chi tiết tính toán khác TLS 1.3; không được dùng công thức của phiên bản này cho phiên bản kia.

### Vì sao chỉ gửi chứng chỉ là chưa đủ?

Nếu máy khách chỉ gửi một chứng chỉ công khai mà không chứng minh được quyền sử dụng khóa riêng, bất kỳ bên nào sao chép chứng chỉ cũng có thể trình nó. Chứng chỉ có thể được công khai và thường không phải bí mật.

CertificateVerify giúp chứng minh bên gửi có khả năng sử dụng khóa riêng tương ứng trong phiên hiện tại. Máy chủ vẫn cần xác minh chữ ký, chuỗi và chính sách trước khi chấp nhận danh tính.

### Liên kết với transcript

Chữ ký CertificateVerify được gắn với transcript bắt tay, nên một chữ ký được tạo cho phiên khác không thể tùy ý tái sử dụng như bằng chứng cho phiên hiện tại. Đây là một phần của cơ chế bảo vệ tính toàn vẹn và ràng buộc phiên trong TLS.

CertificateVerify không thay thế xác minh chứng chỉ. Nếu chứng chỉ không đáng tin cậy, đã hết hạn, sai mục đích hoặc định danh không được chấp nhận, chữ ký hợp lệ vẫn không làm chứng chỉ trở nên hợp lệ.

## 8. Máy chủ xác minh chứng chỉ máy khách

Sau khi nhận phản hồi, máy chủ cần thực hiện xác minh theo cấu hình và chính sách của mình. Có thể chia thành các nhóm kiểm tra:

### Kiểm tra cấu trúc và chuỗi chứng chỉ

- Phân tích chứng chỉ và chuỗi được gửi.
- Xác minh chữ ký của từng chứng chỉ bằng khóa công khai issuer phù hợp.
- Xây dựng đường dẫn đến trust anchor mà máy chủ chấp nhận.
- Kiểm tra Basic Constraints của CA trung gian.
- Kiểm tra path length, name constraints và certificate policies nếu áp dụng.
- Xử lý critical extensions theo quy tắc.

Máy chủ không nên tin một chuỗi chỉ vì máy khách gửi nó. Máy khách có thể cung cấp các chứng chỉ trung gian hỗ trợ xây dựng đường dẫn, nhưng trust anchor và chính sách tin cậy thuộc cấu hình của máy chủ.

### Kiểm tra thời hạn và trạng thái

- Chứng chỉ phải nằm trong khoảng notBefore và notAfter theo chính sách thời gian.
- Đồng hồ máy chủ cần đủ tin cậy để kiểm tra thời hạn.
- Trạng thái thu hồi phải được xử lý theo chính sách CRL, OCSP hoặc cơ chế được tổ chức sử dụng.
- Các phản hồi trạng thái cần được đánh giá về chữ ký và độ mới.

Không nên coi chứng chỉ còn thời hạn là đương nhiên chưa bị thu hồi. Validity và trạng thái thu hồi là hai kiểm tra riêng.

### Kiểm tra mục đích và định danh

- EKU phải phù hợp với client authentication nếu được yêu cầu.
- Key Usage phải cho phép thao tác chữ ký cần thiết.
- SAN, Subject hoặc extension định danh phải được ánh xạ theo profile.
- Chứng chỉ phải thuộc namespace, tổ chức hoặc loại thiết bị mà dịch vụ chấp nhận.
- Các ràng buộc CA và chính sách nội bộ phải được tuân thủ.

Nếu ứng dụng yêu cầu một danh tính cụ thể, máy chủ cần kiểm tra đúng định danh đó. Việc chứng chỉ được một CA tin cậy ký không chứng minh nó đại diện cho bất kỳ tài khoản nào mà ứng dụng mong muốn.

### Xác minh CertificateVerify

Máy chủ xác minh chữ ký CertificateVerify bằng khóa công khai trong chứng chỉ máy khách và kiểm tra nó được tạo trên transcript đúng của phiên TLS hiện tại. Nếu chữ ký không hợp lệ, máy chủ không có bằng chứng quyền sử dụng khóa riêng và phải từ chối xác thực theo quy tắc.

### Tách xác thực và ủy quyền

Sau khi chứng chỉ và bằng chứng sở hữu khóa được xác minh, ứng dụng có thể xác định danh tính máy khách. Bước tiếp theo là quyết định danh tính đó được phép làm gì.

Ví dụ, chứng chỉ xác định một workload thuộc dịch vụ thanh toán. Điều đó không tự động cho phép workload truy cập mọi tài nguyên tài chính. Ứng dụng cần kiểm tra vai trò, tenant, phạm vi, trạng thái tài khoản và chính sách ủy quyền.

## 9. Xác thực máy khách trong bắt tay ban đầu và sau bắt tay

TLS 1.3 hỗ trợ xác thực máy khách trong bắt tay ban đầu và, khi được thương lượng, xác thực sau bắt tay (post-handshake authentication). Hai cách này có vị trí và điều kiện khác nhau.

### Xác thực trong bắt tay ban đầu

Máy chủ gửi CertificateRequest trong phần bắt tay trước khi hoàn tất Finished của máy chủ. Máy khách gửi Certificate và CertificateVerify trong phần phản hồi của mình, sau đó hoàn tất Finished.

Ưu điểm của cách này là danh tính máy khách được xác minh trước khi bắt tay hoàn tất và trước khi ứng dụng bắt đầu trao đổi dữ liệu ứng dụng theo phiên đã xác thực. Đây là cách phù hợp khi máy chủ cần biết danh tính máy khách ngay từ đầu kết nối.

### Post-handshake authentication trong TLS 1.3

TLS 1.3 cho phép máy chủ yêu cầu chứng chỉ máy khách sau khi bắt tay chính đã hoàn tất, nhưng chỉ khi máy khách đã báo hỗ trợ bằng extension post_handshake_auth trong ClientHello. Nếu không có khả năng này được thương lượng, máy chủ không thể tùy ý gửi yêu cầu xác thực sau bắt tay theo cơ chế này.

Luồng khái quát:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ

    C->>S: ClientHello (có post_handshake_auth)
    S-->>C: Các thông điệp bắt tay máy chủ
    C->>S: Finished
    Note over C,S: Bắt tay chính hoàn tất
    S-->>C: CertificateRequest (context không rỗng)
    C->>S: Certificate (context tương ứng)
    C->>S: CertificateVerify (nếu có chứng chỉ)
    C->>S: Finished
    Note over C,S: Máy chủ xác minh danh tính bổ sung
~~~

Post-handshake authentication có thể hữu ích khi ứng dụng chỉ cần danh tính máy khách ở một giai đoạn sau khi kết nối đã được thiết lập. Tuy nhiên, máy chủ và ứng dụng phải xác định rõ dữ liệu ứng dụng nào được phép trao đổi trước khi danh tính bổ sung được xác minh.

Một kết nối đã hoàn tất bắt tay mà chưa xác thực máy khách không nên được xem như đã có danh tính mTLS. Ứng dụng cần giữ trạng thái xác thực rõ ràng và chỉ mở chức năng yêu cầu danh tính sau khi xác minh post-handshake thành công.

### TLS 1.3 không dùng renegotiation như TLS 1.2

TLS 1.3 loại bỏ cơ chế renegotiation của TLS 1.2. Post-handshake authentication là một cơ chế riêng với context và trình tự riêng, không phải cách gọi lại nguyên vẹn bắt tay cũ.

Trong TLS 1.2, xác thực máy khách có thể xuất hiện trong bắt tay ban đầu hoặc trong một lần renegotiation được bảo vệ theo quy tắc phiên bản và extension liên quan. Renegotiation có lịch sử phức tạp và cần xử lý đúng cơ chế bảo vệ. Khi thiết kế mới, cần ưu tiên mô hình xác thực rõ ràng, dễ kiểm soát và tương thích với phiên bản TLS đang sử dụng.

## 10. CertificateRequest và mTLS trong kiến trúc dịch vụ

mTLS thường được sử dụng khi cả hai phía cần xác thực danh tính bằng chứng chỉ, chẳng hạn giữa các dịch vụ nội bộ, thiết bị với gateway hoặc workload với API.

Một luồng khái quát:

~~~mermaid
flowchart TD
    Start["Máy khách kết nối dịch vụ"]
    Hello["Thương lượng TLS"]
    Request["Máy chủ gửi CertificateRequest"]
    Select["Máy khách chọn chứng chỉ phù hợp"]
    Cert["Máy khách gửi Certificate"]
    Verify["Máy khách gửi CertificateVerify"]
    Validate["Máy chủ xác minh chuỗi, mục đích và chữ ký"]
    Identity["Ánh xạ chứng chỉ sang danh tính"]
    Authz["Áp dụng chính sách ủy quyền"]
    Allow["Cho phép chức năng được cấp"]
    Deny["Từ chối kết nối hoặc yêu cầu"]

    Start --> Hello --> Request --> Select --> Cert --> Verify --> Validate
    Validate -->|"Hợp lệ"| Identity --> Authz
    Validate -->|"Không hợp lệ"| Deny
    Authz -->|"Được phép"| Allow
    Authz -->|"Không được phép"| Deny
~~~

### Chọn ranh giới xác thực

CertificateRequest nên được gửi ở nơi phù hợp với ranh giới bảo mật. Nếu mọi yêu cầu tới dịch vụ đều cần danh tính máy khách, xác thực trong bắt tay ban đầu thường rõ ràng hơn. Nếu chỉ một nhóm chức năng yêu cầu danh tính bổ sung, có thể xem xét kết nối hoặc endpoint riêng, hoặc post-handshake authentication khi cả hai phía hỗ trợ và ứng dụng kiểm soát được trạng thái.

Không nên trì hoãn xác thực rồi vô tình cho phép dữ liệu nhạy cảm được xử lý trước khi danh tính được xác minh.

### Chuyển tiếp danh tính qua proxy

Trong kiến trúc có proxy hoặc gateway kết thúc TLS, chứng chỉ máy khách thường được xác minh tại điểm kết thúc TLS. Nếu proxy chuyển danh tính sang dịch vụ phía sau, thông tin danh tính cần được truyền qua kênh nội bộ được bảo vệ và chỉ được tin khi đến từ proxy đã xác thực.

Không nên cho phép client tự gửi một header hoặc trường dữ liệu tùy ý để khai báo rằng nó đã được mTLS xác thực. Gateway cần xóa giá trị do client tự cung cấp, tạo thông tin danh tính sau khi xác minh và bảo vệ kênh chuyển tiếp. Dịch vụ phía sau cần giới hạn ai được phép cung cấp thông tin đó.

## 11. Các lỗi thường gặp khi xử lý CertificateRequest

**Nhầm CertificateRequest với CSR.** CertificateRequest yêu cầu chứng chỉ máy khách trong bắt tay TLS; CSR xin CA phát hành chứng chỉ. Hai thông điệp thuộc hai quy trình khác nhau.

**Cho rằng máy khách gửi Certificate là đã được xác thực.** Chứng chỉ phải được xác minh và máy khách phải chứng minh quyền sử dụng khóa riêng bằng CertificateVerify khi cơ chế yêu cầu.

**Bỏ qua việc kiểm tra danh sách CA.** Máy khách có thể chọn chứng chỉ không có đường dẫn được máy chủ chấp nhận. Tuy nhiên, danh sách CA trong CertificateRequest chỉ là tín hiệu lựa chọn; máy chủ vẫn phải xác minh đường dẫn theo trust store của nó.

**Dùng chứng chỉ máy chủ cho xác thực máy khách.** Chứng chỉ cần có mục đích và định danh phù hợp với client authentication theo profile. Việc cùng được CA tin cậy ký không làm hai vai trò hoán đổi cho nhau.

**Coi CertificateRequest là bắt buộc trong mọi trường hợp.** Máy chủ có thể cấu hình yêu cầu bắt buộc hoặc tùy chọn. Cần xác định hành vi khi máy khách gửi danh sách chứng chỉ rỗng.

**Không phân biệt TLS 1.2 và TLS 1.3.** Vị trí thông điệp, cấu trúc yêu cầu và cơ chế xác thực sau bắt tay khác nhau. Dùng nhầm giả định của một phiên bản có thể làm triển khai sai.

**Gửi yêu cầu post-handshake khi chưa thương lượng hỗ trợ.** Trong TLS 1.3, máy khách phải báo hỗ trợ post_handshake_auth trong ClientHello trước khi máy chủ sử dụng cơ chế đó.

**Cho phép ứng dụng dùng danh tính trước khi xác minh xong.** Với post-handshake authentication, ứng dụng cần kiểm soát rõ trạng thái trước và sau khi chứng chỉ được xác minh.

**Ánh xạ danh tính quá rộng.** Chấp nhận một CA hoặc một chứng chỉ không có nghĩa mọi Subject/SAN do CA đó phát hành đều có cùng quyền truy cập. Cần ánh xạ định danh sang chính sách cụ thể.

## 12. Quy trình review cấu hình CertificateRequest

Khi review một dịch vụ sử dụng xác thực máy khách bằng chứng chỉ, hãy thực hiện theo các bước:

1. Xác định phiên bản TLS và các chế độ bắt tay mà dịch vụ cho phép.
2. Xác định CertificateRequest được gửi trong bắt tay ban đầu hay post-handshake.
3. Nếu dùng TLS 1.3 post-handshake authentication, xác nhận client có thương lượng post_handshake_auth.
4. Kiểm tra thuật toán chữ ký và các tiêu chí chứng chỉ mà máy chủ đưa vào yêu cầu.
5. Xác định certificate_authorities hoặc bộ lọc OID có cần thiết và có phù hợp với PKI không.
6. Xác định xác thực máy khách là bắt buộc hay tùy chọn.
7. Xác định hành vi khi client không có chứng chỉ hoặc gửi Certificate rỗng.
8. Kiểm tra trust anchor, đường dẫn CA, thời hạn, trạng thái thu hồi và extension mục đích.
9. Xác minh CertificateVerify được liên kết với transcript của đúng phiên.
10. Kiểm tra cách ánh xạ SAN, Subject hoặc định danh chuyên biệt sang danh tính ứng dụng.
11. Kiểm tra quyền truy cập được cấp sau xác thực và cách thu hồi quyền khi chứng chỉ bị thu hồi.
12. Kiểm thử các trường hợp không có chứng chỉ, chứng chỉ sai CA, sai mục đích, hết hạn, bị thu hồi và chữ ký CertificateVerify không hợp lệ.

Review cần chỉ rõ lỗi nằm ở tầng nào: thương lượng TLS, lựa chọn chứng chỉ, xác minh chuỗi, bằng chứng khóa riêng, ánh xạ danh tính hay ủy quyền ứng dụng. Điều này giúp sửa đúng chính sách mà không nới lỏng toàn bộ xác thực.

## 13. Bài tập phân tích

Một API nội bộ yêu cầu mọi workload phải xác thực bằng chứng chỉ máy khách. Máy chủ gửi CertificateRequest với danh sách CA nội bộ và các thuật toán chữ ký được chấp nhận. Một workload gửi chứng chỉ có chuỗi chữ ký hợp lệ nhưng EKU chỉ cho phép server authentication. Một workload khác gửi chứng chỉ clientAuth đúng nhưng không tạo được CertificateVerify.

Hãy phân tích:

1. Vì sao CertificateRequest được gửi từ máy chủ tới workload?
2. Danh sách CA trong yêu cầu giúp workload lựa chọn chứng chỉ như thế nào?
3. Vì sao chứng chỉ có EKU chỉ dành cho server authentication không phù hợp cho vai trò client?
4. Máy chủ nên kết luận thế nào khi CertificateVerify không hợp lệ?
5. Nếu workload không có chứng chỉ phù hợp, nó phản hồi ra sao và máy chủ phải xử lý thế nào khi mTLS là bắt buộc?
6. Nếu kết nối dùng TLS 1.3 và ứng dụng muốn yêu cầu chứng chỉ sau khi bắt tay, điều kiện thương lượng nào cần có?
7. Sau khi chứng chỉ được xác minh, vì sao API vẫn cần bước ủy quyền riêng?
8. Nếu proxy kết thúc TLS rồi chuyển danh tính sang dịch vụ phía sau, cần bảo vệ thông tin danh tính đó ra sao?

**Gợi ý tự kiểm tra:**

- CertificateRequest là yêu cầu xác thực máy khách trong bắt tay TLS, không phải yêu cầu cấp chứng chỉ.
- Danh sách CA hỗ trợ chọn chứng chỉ nhưng không thay thế trust store và xác minh đường dẫn phía máy chủ.
- EKU phải phù hợp với mục đích client authentication theo profile.
- CertificateVerify thất bại nghĩa là máy chủ chưa có bằng chứng hợp lệ về quyền sử dụng khóa riêng trong phiên.
- Với xác thực bắt buộc, thiếu chứng chỉ phù hợp dẫn đến từ chối bắt tay hoặc kết nối theo quy tắc giao thức.
- TLS 1.3 post-handshake authentication yêu cầu client báo post_handshake_auth trong ClientHello.
- Chứng chỉ xác định danh tính; ứng dụng vẫn phải áp dụng quyền theo vai trò, phạm vi và chính sách.
- Proxy phải loại bỏ dữ liệu danh tính do client tự khai báo và chỉ chuyển tiếp danh tính do chính nó xác minh qua kênh nội bộ được bảo vệ.

## 14. Checklist review CertificateRequest và xác thực máy khách

Trước khi triển khai mTLS hoặc xác thực máy khách bằng chứng chỉ, hãy kiểm tra:

- [ ] Đã xác định rõ phiên bản TLS và trình tự bắt tay tương ứng?
- [ ] CertificateRequest được gửi đúng vị trí trong TLS 1.2 hoặc TLS 1.3?
- [ ] Đã phân biệt CertificateRequest với CSR và Certificate?
- [ ] Thuật toán chữ ký trong yêu cầu tương thích với chứng chỉ và khóa máy khách?
- [ ] Danh sách CA và OID filter (nếu có) phản ánh đúng profile?
- [ ] Máy khách có chính sách chọn chứng chỉ theo danh tính, mục đích và môi trường?
- [ ] Máy chủ xác định rõ client authentication là bắt buộc hay tùy chọn?
- [ ] Hành vi khi máy khách gửi Certificate rỗng đã được kiểm thử?
- [ ] Chuỗi chứng chỉ, trust anchor, thời hạn, thu hồi và extension được xác minh?
- [ ] CertificateVerify chứng minh quyền sử dụng khóa riêng và gắn với đúng transcript?
- [ ] TLS 1.3 post-handshake authentication chỉ được dùng khi client đã thương lượng hỗ trợ?
- [ ] Ứng dụng không cấp quyền trước khi trạng thái xác thực hoàn tất?
- [ ] Danh tính từ proxy hoặc gateway được chuyển tiếp qua kênh được bảo vệ?
- [ ] Xác thực chứng chỉ được tách khỏi quyết định ủy quyền?
- [ ] Có quy trình gia hạn, thay khóa, thu hồi và xử lý chứng chỉ máy khách bị lộ?

CertificateRequest là điểm khởi đầu của yêu cầu xác thực máy khách bằng chứng chỉ trong TLS. Vị trí và cấu trúc của nó khác giữa TLS 1.2 và TLS 1.3, nhưng mục đích chung là hướng dẫn máy khách trình chứng chỉ phù hợp. Máy chủ chỉ có thể tin danh tính sau khi xác minh đường dẫn, mục đích, thời hạn, trạng thái và CertificateVerify. Sau đó, ứng dụng vẫn cần ánh xạ danh tính sang quyền truy cập theo chính sách riêng.
