# Mã hóa lại kết nối giữa proxy và dịch vụ phía sau

Trong nhiều kiến trúc, proxy hoặc gateway nhận kết nối từ máy khách, xử lý TLS ở phía trước rồi mở một kết nối TLS mới đến dịch vụ phía sau. Cách triển khai này thường được gọi là TLS termination kết hợp re-encryption (kết thúc TLS và mã hóa lại). Nó tạo ra hai chặng bảo vệ riêng: máy khách đến proxy và proxy đến dịch vụ backend.

Mã hóa lại giúp bảo vệ dữ liệu trên mạng nội bộ, xác thực dịch vụ backend và giới hạn việc giả mạo giữa các thành phần. Tuy nhiên, kết nối thứ hai là một phiên TLS mới. Proxy trở thành bên TLS client đối với backend và phải xác minh chứng chỉ máy chủ của backend; backend có thể yêu cầu proxy trình chứng chỉ máy khách để xác thực proxy. Danh tính TLS của máy khách ban đầu không tự động được chuyển thành danh tính TLS ở chặng sau. Nếu backend cần biết người dùng hoặc thiết bị ban đầu, proxy phải chuyển tiếp danh tính qua một cơ chế ứng dụng được xác thực và bảo vệ.

Bài học trình bày các nguyên tắc thiết kế bảo mật cho kết nối proxy-to-backend, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao cần mã hóa lại sau proxy?

Một proxy thường đứng giữa máy khách và dịch vụ phía sau để định tuyến, cân bằng tải, kiểm soát truy cập, chấm dứt kết nối hoặc áp dụng chính sách. Nếu proxy giải mã TLS ở phía trước rồi gửi dữ liệu đến backend qua kết nối không mã hóa, dữ liệu sẽ đi dưới dạng rõ trên chặng mạng nội bộ.

Mạng nội bộ không mặc nhiên là vùng an toàn. Lưu lượng có thể đi qua nhiều switch, router, mạng dùng chung, vùng cloud, overlay hoặc hạ tầng do nhiều nhóm quản trị. Một thiết bị bị xâm phạm, cấu hình định tuyến sai hoặc người có quyền quan sát mạng có thể đọc hoặc sửa dữ liệu nếu chặng sau không được bảo vệ.

Mã hóa lại tạo một phiên TLS riêng từ proxy đến backend. Chặng này có thể cung cấp:

- **Bí mật:** dữ liệu được mã hóa khi truyền qua mạng giữa proxy và backend.
- **Tính toàn vẹn:** thay đổi trái phép trên đường truyền bị phát hiện bởi cơ chế bảo vệ TLS.
- **Xác thực backend:** proxy kiểm tra backend có đúng dịch vụ mà nó định kết nối hay không.
- **Xác thực proxy:** backend có thể yêu cầu chứng chỉ máy khách của proxy bằng mutual TLS (mTLS).
- **Ranh giới chính sách rõ:** mỗi chặng có trust store, chứng chỉ, khóa và quy tắc riêng.

TLS bảo vệ dữ liệu trên đường truyền giữa hai đầu TLS. Nó không bảo vệ dữ liệu khi proxy đang xử lý ở dạng rõ, cũng không tự quyết định người dùng được phép thực hiện hành động nghiệp vụ nào.

## 2. Phân biệt TLS passthrough, termination và re-encryption

Ba mô hình thường gặp có đặc điểm khác nhau:

| Mô hình | Hành vi của proxy | Bảo vệ chặng proxy đến backend |
| --- | --- | --- |
| TLS passthrough | Chuyển tiếp luồng TLS mà không giải mã nội dung TLS. | Phiên TLS đầu cuối chạy giữa client và backend; proxy không tạo phiên TLS mới. |
| TLS termination, backend không mã hóa | Kết thúc TLS phía client và chuyển dữ liệu rõ đến backend. | Không có TLS trên chặng sau. |
| TLS termination và re-encryption | Kết thúc phiên TLS phía client, xử lý yêu cầu rồi tạo phiên TLS mới đến backend. | Có phiên TLS riêng giữa proxy và backend. |

### 2.1. TLS passthrough

Trong passthrough, proxy chủ yếu định tuyến kết nối dựa trên thông tin có thể quan sát mà không giải mã nội dung TLS. Client và backend duy trì một phiên TLS đầu cuối. Backend trình chứng chỉ trực tiếp cho client và có thể xác thực client theo cấu hình.

Mô hình này giữ TLS đầu cuối giữa hai bên, nhưng proxy có ít khả năng đọc nội dung để áp dụng chính sách ở tầng ứng dụng. Nó cũng không phù hợp nếu proxy cần sửa header, kiểm tra nội dung HTTP hoặc thực hiện các chức năng đòi hỏi giải mã.

### 2.2. TLS termination

Khi termination, proxy là TLS server đối với client. Proxy trình chứng chỉ của mình và giải mã dữ liệu nhận được sau khi xác thực phiên. Nếu proxy gửi dữ liệu rõ đến backend, chặng nội bộ không có bảo vệ TLS.

Mô hình này có thể được dùng trong một mạng được kiểm soát rất chặt hoặc khi có một lớp bảo vệ khác được đánh giá đầy đủ, nhưng không nên mặc định rằng lưu lượng nội bộ an toàn chỉ vì nó nằm trong cùng trung tâm dữ liệu hoặc cùng mạng riêng.

### 2.3. TLS termination kết hợp re-encryption

Với re-encryption, proxy thực hiện hai phiên TLS độc lập:

1. Phiên phía trước: client là TLS client, proxy là TLS server.
2. Phiên phía sau: proxy là TLS client, backend là TLS server.

```text
        Chặng 1: TLS                         Chặng 2: TLS
Client ==================> Proxy ======================> Backend
       xác minh proxy        giải mã, xử lý,             xác minh backend
       và chứng chỉ          định tuyến yêu cầu          và có thể xác minh
       của proxy                                        chứng chỉ proxy

        TLS session A                          TLS session B
```

Hai phiên có khóa phiên, transcript, chứng chỉ peer và trạng thái riêng. Proxy giải mã dữ liệu của phiên A rồi dùng phiên B để gửi yêu cầu đến backend. Vì vậy, proxy là một điểm tin cậy có thể nhìn thấy nội dung dữ liệu và phải được bảo vệ tương xứng.

## 3. Proxy phải xác minh chứng chỉ backend

Khi mở kết nối TLS mới, proxy phải hoạt động như một TLS client có trách nhiệm xác minh danh tính máy chủ backend. Chỉ bật mã hóa mà không xác minh chứng chỉ backend sẽ tạo ra mã hóa tới một peer có thể là kẻ giả mạo.

Proxy cần kiểm tra ít nhất:

- Chuỗi chứng chỉ kết thúc tại trust anchor được cấu hình và chấp nhận.
- Chữ ký chứng chỉ và các ràng buộc CA hợp lệ.
- Chứng chỉ còn trong thời hạn hiệu lực.
- SAN khớp với danh tính backend mà proxy dự định kết nối.
- Key Usage và Extended Key Usage phù hợp với xác thực máy chủ theo profile.
- Thuật toán, loại khóa và tham số đáp ứng chính sách.
- Trạng thái thu hồi được kiểm tra theo chính sách CRL/OCSP hoặc cơ chế tương ứng.

### 3.1. Xác minh đúng tên backend

Proxy cần một danh tính tham chiếu (reference identity) ổn định cho backend. Nếu proxy định kết nối đến `orders.internal.example`, chứng chỉ backend phải đại diện cho tên đó trong SAN theo quy tắc xác minh DNS. Địa chỉ IP mà DNS phân giải đến không tự thay thế hostname ban đầu.

Ví dụ:

```text
Backend được cấu hình: orders.internal.example
Certificate SAN:       DNS:orders.internal.example
Kết quả:               tên khớp
```

Nếu chứng chỉ chỉ chứa `inventory.internal.example`, proxy phải từ chối dù cả hai dịch vụ dùng chung một cụm máy chủ hoặc cùng CA. Không nên tắt kiểm tra hostname để khắc phục lỗi cấu hình chứng chỉ.

### 3.2. SNI và danh tính tham chiếu

Proxy có thể gửi Server Name Indication (SNI) để backend chọn đúng chứng chỉ khi phục vụ nhiều hostname. SNI hỗ trợ chọn chứng chỉ, nhưng không thay thế việc proxy xác minh SAN sau khi nhận chứng chỉ.

Giá trị SNI, hostname dùng để xác minh và địa chỉ mạng kết nối cần được cấu hình nhất quán. Không nên lấy một giá trị do backend trả về để thay đổi danh tính tham chiếu mà proxy đã xác định.

### 3.3. Trust store nội bộ

Backend nội bộ có thể dùng chứng chỉ do CA riêng của tổ chức phát hành. Proxy cần được cấu hình trust anchor phù hợp với miền backend đó. Không nên tự động tin bất kỳ chứng chỉ nào được backend gửi kèm hoặc thêm root lạ vào trust store chỉ để kết nối thành công.

Nếu nhiều nhóm dịch vụ có CA riêng, có thể phân tách trust store hoặc ràng buộc CA với namespace dịch vụ. Điều này giúp chứng chỉ của một nhóm không tự động được chấp nhận để mạo danh dịch vụ thuộc nhóm khác.

## 4. Backend xác thực proxy bằng mTLS

TLS phía sau có thể chỉ xác thực máy chủ backend, hoặc dùng mTLS để backend cũng xác thực proxy. Với mTLS, proxy trình chứng chỉ máy khách và chứng minh quyền kiểm soát khóa riêng tương ứng trong bắt tay TLS.

Backend cần kiểm tra:

- Chuỗi chứng chỉ proxy nối đến CA hoặc trust anchor được phép.
- Chứng chỉ còn hiệu lực và chưa bị thu hồi theo chính sách.
- EKU phù hợp với xác thực máy khách nếu profile sử dụng EKU, thường là `clientAuth`.
- Key Usage cho phép thao tác chữ ký mà TLS yêu cầu.
- SAN hoặc định danh trong chứng chỉ ánh xạ đến đúng proxy, gateway hoặc workload được đăng ký.
- Proxy được phép kết nối đến dịch vụ cụ thể, không chỉ được phép kết nối đến bất kỳ backend nào.

Chứng chỉ proxy xác định danh tính của proxy trên chặng thứ hai. Nó không chứng minh người dùng ban đầu là ai. Nếu nhiều proxy hoặc nhiều tenant dùng chung một chứng chỉ, backend có thể không phân biệt được nguồn yêu cầu; nên cấp danh tính riêng hoặc phân vùng rõ theo phạm vi cần thiết.

### 4.1. Danh tính proxy và quyền truy cập backend

Backend nên ánh xạ chứng chỉ proxy sang một principal có phạm vi rõ, ví dụ `edge-proxy-prod` hoặc một định danh workload cụ thể. Sau đó backend áp dụng chính sách cho phép principal đó gọi các API và thao tác được chỉ định.

Không nên cấp quyền quản trị toàn bộ backend chỉ vì kết nối đến từ một proxy đã xác thực. Quyền có thể giới hạn theo dịch vụ, endpoint, phương thức, tenant hoặc loại công việc. Nếu một proxy phục vụ nhiều nhóm ứng dụng, cần kiểm soát riêng từng luồng yêu cầu và danh tính người dùng được chuyển tiếp.

## 5. Danh tính client ban đầu không tự động đi qua chặng TLS thứ hai

Đây là điểm quan trọng nhất khi thiết kế re-encryption. Trong phiên TLS đầu tiên, proxy có thể xác thực chứng chỉ client và biết danh tính của client. Khi proxy mở phiên TLS mới đến backend, peer ở phía client của phiên mới chính là proxy. Backend nhìn thấy chứng chỉ proxy nếu mTLS được bật; nó không tự nhìn thấy chứng chỉ client ban đầu.

Nếu backend cần danh tính người dùng hoặc thiết bị ban đầu, proxy phải chuyển tiếp thông tin đó qua một cơ chế ở tầng ứng dụng. Cơ chế cần bảo đảm backend có thể tin rằng thông tin đến từ proxy đã xác thực và không bị client giả mạo.

Các lựa chọn có thể gồm:

- Token hoặc assertion được ký, chứa subject, issuer, audience, thời hạn và phạm vi.
- Header danh tính được proxy loại bỏ giá trị do client gửi rồi tự thiết lập sau khi xác thực.
- Một cơ chế ủy quyền có chữ ký hoặc bảo vệ toàn vẹn, được backend xác minh theo trust domain.
- Một giao thức truyền danh tính được thiết kế rõ cho kiến trúc nhiều proxy.

### 5.1. Không tin header danh tính do client tự gửi

Client có thể gửi header như `X-User`, `X-Client-Cert`, `X-Forwarded-Client-Cert` hoặc `X-Tenant`. Nếu proxy chuyển nguyên các header này đến backend, client có thể tự khai một danh tính khác và backend có thể nhầm dữ liệu đó là thông tin đã xác minh.

Một quy trình an toàn cần:

1. Xóa hoặc ghi đè các header danh tính nhạy cảm nhận từ phía client.
2. Xác minh chứng chỉ client và ánh xạ danh tính bằng nguồn có thẩm quyền.
3. Chỉ tạo header/assertion từ dữ liệu đã xác minh.
4. Bảo vệ chặng proxy-backend bằng TLS và ưu tiên mTLS để backend xác thực proxy.
5. Ràng buộc assertion với audience, thời hạn và phạm vi dịch vụ đích.
6. Backend chỉ chấp nhận thông tin danh tính từ proxy hoặc issuer được tin cậy.

Nếu có nhiều proxy nối tiếp, cần quy định proxy nào được phép thiết lập hoặc chuyển tiếp từng trường. Không nên tin mọi header có tiền tố `X-Forwarded-` chỉ vì tên của nó.

### 5.2. Ràng buộc danh tính với đúng backend

Một assertion được tạo cho dịch vụ A không nên được sử dụng lại ở dịch vụ B. Audience hoặc trường đích cần xác định đúng backend nhận thông tin. Thời hạn ngắn, mã định danh giao dịch và giới hạn phạm vi giúp giảm nguy cơ phát lại hoặc dùng sai ngữ cảnh.

Backend cần kiểm tra chữ ký hoặc cơ chế bảo vệ toàn vẹn, issuer, audience, thời hạn và các thuộc tính bắt buộc trước khi sử dụng subject để phân quyền. Việc kết nối mTLS thành công chỉ xác thực proxy ở tầng kết nối; nó không tự xác minh mọi claim ứng dụng được proxy gửi.

## 6. Hai chặng TLS là hai ranh giới tin cậy

Mỗi chặng có peer, khóa và chính sách riêng:

| Thuộc tính | Client đến proxy | Proxy đến backend |
| --- | --- | --- |
| TLS server | Proxy | Backend |
| TLS client | Client ban đầu | Proxy |
| Danh tính server cần xác minh | Proxy/gateway | Backend/service |
| Chứng chỉ client (nếu mTLS) | Client ban đầu | Proxy |
| Trust store xác minh client | Proxy | Backend |
| Trust store xác minh server | Client | Proxy |
| Danh tính ứng dụng | Có thể là người dùng/thiết bị ban đầu | Proxy, cùng danh tính được ủy quyền nếu có |
| Khóa phiên | Riêng phiên phía trước | Riêng phiên phía sau |

Không nên dùng chung mọi trust anchor hoặc khóa chỉ để đơn giản hóa cấu hình. Mỗi bên cần tin đúng CA và danh tính cần thiết cho vai trò của mình. Nếu proxy có thể kết nối đến mọi backend bằng một chứng chỉ client quá rộng, việc chiếm quyền proxy có thể tạo phạm vi ảnh hưởng lớn.

## 7. Bảo vệ khóa riêng tại proxy

Proxy thường giữ ít nhất một khóa riêng để trình chứng chỉ máy chủ ở chặng client-proxy. Nếu backend yêu cầu mTLS, proxy còn cần khóa riêng cho chứng chỉ client-proxy-backend. Hai khóa có thể có mục đích, profile và phạm vi tin cậy khác nhau; cần quản lý rõ để tránh dùng nhầm.

Các nguyên tắc bảo vệ:

- Chỉ tiến trình proxy hoặc thành phần bảo mật được ủy quyền mới có quyền sử dụng khóa.
- Giới hạn quyền đọc, ghi, thay thế và sao lưu nếu khóa được lưu dưới dạng tệp.
- Ưu tiên kho khóa hoặc phần cứng bảo mật khi mức độ ảnh hưởng yêu cầu.
- Không nhúng khóa riêng vào ảnh triển khai, gói cấu hình hoặc kho mã nguồn.
- Không dùng cùng một khóa cho nhiều proxy độc lập nếu cần thu hồi và kiểm toán riêng.
- Theo dõi thao tác ký, thay đổi quyền và truy cập khóa bất thường.
- Có quy trình cấp mới, luân chuyển, thu hồi và xử lý khóa bị lộ.

Khóa không xuất được vẫn có thể bị lạm dụng nếu tiến trình proxy bị chiếm quyền và được phép yêu cầu ký tùy ý. Vì vậy, cần giới hạn quyền gọi khóa, quyền quản trị proxy và các đường điều khiển cấu hình.

## 8. Cấu hình kết nối backend an toàn

Mỗi backend hoặc nhóm backend nên có cấu hình kết nối xác định rõ:

- Tên dịch vụ hoặc reference identity dùng để xác minh chứng chỉ.
- Địa chỉ mạng và SNI nếu cần.
- Trust anchor hoặc trust domain được phép.
- Phiên bản TLS, bộ mật mã và thuật toán được chấp nhận theo chính sách.
- Có yêu cầu mTLS hay không và profile chứng chỉ proxy tương ứng.
- Quy tắc kiểm tra thời hạn, trạng thái thu hồi và cache.
- Thời gian timeout, giới hạn kết nối và chính sách thử lại.
- Danh tính ứng dụng được phép chuyển tiếp và cách bảo vệ assertion/header.

Không nên dùng một cấu hình “bỏ qua xác minh chứng chỉ” chung cho các backend. Nếu backend dùng CA riêng, hãy cài đặt trust anchor và chứng chỉ đúng cách. Nếu một dịch vụ có nhiều endpoint, từng endpoint phải đáp ứng danh tính tham chiếu được cấu hình.

### 8.1. TLS version và thuật toán

Proxy và backend cần thương lượng phiên bản TLS và bộ mật mã đáp ứng chính sách hiện hành. Không nên hạ xuống phiên bản hoặc thuật toán yếu chỉ để tương thích với một backend cũ mà không có đánh giá rủi ro, giới hạn phạm vi và kế hoạch khắc phục.

Hai chặng có thể có chính sách TLS khác nhau do năng lực và vai trò khác nhau. Tuy nhiên, chặng nội bộ không nên bị coi là ít quan trọng đến mức chấp nhận thuật toán lỗi thời hoặc bỏ xác thực peer.

### 8.2. ALPN và giao thức ứng dụng

Nếu sử dụng HTTP/2 hoặc một giao thức có thương lượng qua ALPN, proxy và backend cần thống nhất giao thức ứng dụng trên phiên TLS thứ hai. Không nên giả định giao thức được thương lượng ở chặng client-proxy tự động áp dụng cho chặng proxy-backend. Mỗi phiên có thương lượng và trạng thái riêng.

Proxy cần bảo đảm nội dung yêu cầu được chuyển tiếp theo đúng ngữ nghĩa ứng dụng, không làm mất hoặc thay đổi dữ liệu bảo mật quan trọng. Các header hop-by-hop, thông tin định tuyến và metadata danh tính cần được xử lý theo quy tắc của giao thức.

## 9. Connection pooling, tái sử dụng kết nối và cô lập danh tính

Proxy thường duy trì pool kết nối TLS đến backend để giảm độ trễ và chi phí bắt tay. Việc tái sử dụng kết nối có thể an toàn nếu các yêu cầu trong cùng pool có cùng phạm vi tin cậy và chính sách. Nhưng nếu proxy phục vụ nhiều tenant hoặc nhiều danh tính, cần tránh để ngữ cảnh của yêu cầu trước ảnh hưởng yêu cầu sau.

Các điểm cần kiểm soát:

- Pool phải được phân vùng theo backend, trust domain, chứng chỉ client và phạm vi bảo mật liên quan.
- Không dùng kết nối đã xác thực cho một backend để gửi dữ liệu đến backend khác chỉ vì chúng cùng địa chỉ IP hoặc cùng cụm.
- Không giữ header, assertion hoặc thông tin danh tính của yêu cầu trước trong trạng thái kết nối dùng chung.
- Danh tính người dùng phải gắn với từng yêu cầu, không được suy ra chỉ từ danh tính proxy trên kết nối TLS.
- Khi chứng chỉ proxy hoặc backend thay đổi, phải có chính sách loại bỏ kết nối cũ và tạo kết nối mới.
- Giới hạn thời gian sống, số yêu cầu hoặc điều kiện tái sử dụng theo rủi ro và chính sách.

Nếu backend chỉ xác thực proxy qua mTLS, mọi yêu cầu đi qua cùng kết nối đều đến từ cùng principal proxy ở tầng TLS. Backend vẫn phải xác minh assertion hoặc thông tin danh tính theo từng yêu cầu khi cần phân biệt người dùng hoặc tenant.

## 10. Timeout, retry và xử lý lỗi xác minh

Nếu proxy không thể xác minh chứng chỉ backend, nó phải từ chối thiết lập kết nối bảo mật. Không được tự động chuyển sang HTTP rõ hoặc tắt xác minh hostname để thử lại.

Một số lỗi thường gặp:

- Không xây dựng được chuỗi do thiếu intermediate hoặc trust anchor.
- SAN không khớp hostname backend.
- Chứng chỉ hết hạn hoặc chưa có hiệu lực.
- Chứng chỉ bị thu hồi hoặc nguồn trạng thái không đáp ứng chính sách.
- Backend yêu cầu mTLS nhưng proxy không gửi chứng chỉ phù hợp.
- Backend từ chối chứng chỉ proxy do CA, EKU, KU hoặc danh tính không hợp lệ.
- Thuật toán hoặc phiên bản TLS không tương thích.
- SNI hoặc ALPN không phù hợp cấu hình backend.
- Backend không sẵn sàng hoặc bắt tay vượt timeout.

Chính sách retry cần tránh tạo tải lớn khi backend đang lỗi. Có thể dùng giới hạn số lần thử, backoff và circuit breaker, nhưng không được thay đổi quyết định bảo mật. Timeout không có nghĩa chứng chỉ hợp lệ; lỗi xác minh không phải lỗi có thể bỏ qua.

## 11. Vòng đời chứng chỉ và luân chuyển khóa

Re-encryption tạo nhu cầu quản lý chứng chỉ ở cả hai phía của proxy:

1. Chứng chỉ máy chủ của proxy cho client.
2. Chứng chỉ máy khách của proxy cho backend nếu dùng mTLS.
3. Chứng chỉ máy chủ của từng backend mà proxy xác minh.

Mỗi nhóm có chủ sở hữu, CA, profile, thời hạn và kế hoạch thay mới riêng. Một quy trình luân chuyển an toàn nên:

- Cấp chứng chỉ mới và xác minh SAN, KU, EKU, thuật toán cùng chuỗi.
- Cài đặt khóa mới vào vùng lưu trữ được bảo vệ.
- Kiểm tra quyền sử dụng khóa của đúng tiến trình proxy.
- Cập nhật cấu hình và kiểm thử bắt tay trước khi chuyển toàn bộ lưu lượng.
- Cho phép giai đoạn chồng lấp có kiểm soát nếu cần để tránh gián đoạn.
- Loại bỏ chứng chỉ, khóa và kết nối cũ sau khi chuyển đổi thành công.
- Thu hồi chứng chỉ khi khóa bị lộ hoặc danh tính không còn được phép.
- Cập nhật trust store và kiểm kê ở proxy/backend theo kế hoạch.

Khi CA được thay đổi, cần xác định thứ tự cập nhật trust store để tránh gián đoạn nhưng không tạo khoảng thời gian tin cậy quá rộng. Có thể triển khai trust anchor mới trước, cấp chứng chỉ mới, chuyển lưu lượng rồi loại bỏ trust anchor cũ sau khi xác nhận không còn phụ thuộc.

## 12. Quan sát và kiểm toán hai chặng

Để điều tra sự cố, cần phân biệt phiên TLS phía trước và phiên TLS phía sau. Một yêu cầu ứng dụng có thể đi qua cả hai phiên, nhưng mỗi phiên có peer, chứng chỉ và lỗi riêng.

Thông tin hữu ích gồm:

| Nhóm sự kiện | Dữ liệu nên ghi |
| --- | --- |
| Client-proxy TLS | Phiên bản TLS, kết quả xác minh chứng chỉ client (nếu mTLS), dấu vân tay, issuer và danh tính đã ánh xạ. |
| Proxy-backend TLS | Backend đích, reference identity, SNI, phiên bản TLS, kết quả xác minh backend, chứng chỉ client proxy và kết quả mTLS. |
| Yêu cầu ứng dụng | Request/trace ID, principal người dùng đã xác minh hoặc assertion, tenant, hành động và tài nguyên. |
| Quyết định chính sách | Allow/deny, policy ID/version, reason code và thời điểm đánh giá. |
| Lỗi kết nối | Giai đoạn lỗi, mã lỗi, timeout, lỗi trust/name/eku hoặc trạng thái backend. |

Không ghi khóa riêng, TLS traffic secret, session key, token bí mật hoặc nội dung nhạy cảm không cần thiết. Nhật ký cần được bảo vệ khỏi sửa đổi và liên kết hai chặng bằng request ID hoặc trace ID có kiểm soát.

### 12.1. Phân biệt lỗi chặng trước và chặng sau

Nếu client không tin chứng chỉ proxy, lỗi nằm ở chặng client-proxy. Nếu proxy không tin chứng chỉ backend, lỗi nằm ở chặng proxy-backend. Nếu cả hai TLS session thành công nhưng backend từ chối quyền, vấn đề nằm ở ánh xạ danh tính hoặc phân quyền ứng dụng.

Không nên gộp mọi lỗi thành “TLS failed”. Mã lỗi và log theo từng chặng giúp xác định đúng thành phần cần sửa mà không phải nới lỏng toàn bộ chính sách.

## 13. Ví dụ: proxy nội bộ gọi dịch vụ backend bằng mTLS

Một tổ chức có client bên ngoài gọi `api.example.org`. Proxy tiếp nhận TLS, xác minh chứng chỉ client theo CA được phép, ánh xạ danh tính client và kiểm tra quyền gọi API. Sau đó proxy mở TLS mới đến `orders.internal.example`.

Quy trình:

1. Client xác minh chứng chỉ máy chủ của proxy và thiết lập phiên TLS thứ nhất.
2. Proxy xác minh chứng chỉ client, kiểm tra trạng thái và proof of possession nếu mTLS được yêu cầu.
3. Proxy ánh xạ chứng chỉ client sang principal và quyết định yêu cầu có được chuyển tiếp không.
4. Proxy kết nối đến `orders.internal.example`, gửi SNI phù hợp và xác minh chuỗi cùng SAN của backend.
5. Backend yêu cầu mTLS; proxy trình chứng chỉ client riêng của proxy và chứng minh kiểm soát khóa riêng.
6. Backend xác minh chứng chỉ proxy, ánh xạ proxy sang principal dịch vụ được phép.
7. Proxy chuyển tiếp danh tính client ban đầu qua assertion được bảo vệ, có audience là dịch vụ orders và thời hạn phù hợp.
8. Backend xác minh assertion, phân quyền yêu cầu theo client/tenant và xử lý nghiệp vụ.
9. Proxy và backend ghi sự kiện riêng cho TLS session và quyết định ứng dụng, liên kết bằng trace ID.

Trong ví dụ này, backend xác thực proxy ở tầng TLS và xác thực danh tính client ban đầu ở tầng ứng dụng. Hai danh tính có vai trò khác nhau. Nếu proxy gửi header `X-User` do client tự cung cấp mà không loại bỏ hoặc xác minh, backend có thể bị đánh lừa dù mTLS chặng sau hoàn toàn hợp lệ.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Mã hóa client-proxy nhưng gửi rõ proxy-backend | Dữ liệu bị lộ trên mạng nội bộ. | Tạo phiên TLS riêng đến backend. |
| Chỉ bật encryption, bỏ xác minh chứng chỉ backend | Proxy có thể kết nối đến backend giả mạo. | Xác minh chain, SAN, thời hạn, EKU và trạng thái. |
| Tin SNI thay cho xác minh hostname | Backend có thể trình chứng chỉ sai danh tính. | Dùng reference identity độc lập và so khớp SAN. |
| Nghĩ chứng chỉ client ban đầu tự đi qua phiên thứ hai | Backend hiểu nhầm danh tính proxy là người dùng. | Phân biệt danh tính TLS proxy với danh tính caller được ủy quyền. |
| Chuyển tiếp nguyên header danh tính từ client | Client có thể giả mạo user, tenant hoặc certificate identity. | Xóa header không tin cậy và tạo assertion từ dữ liệu đã xác minh. |
| Backend chấp nhận mọi chứng chỉ từ CA rộng | Proxy hoặc workload không liên quan có thể gọi backend. | Giới hạn trust, principal và quyền theo dịch vụ. |
| Dùng một chứng chỉ proxy cho mọi dịch vụ/tenant | Tăng phạm vi ảnh hưởng khi khóa bị lộ. | Phân tách chứng chỉ theo vai trò hoặc trust domain. |
| Pool kết nối không phân vùng | Có thể trộn ngữ cảnh bảo mật hoặc danh tính giữa backend/tenant. | Phân vùng pool và giữ danh tính ứng dụng theo từng request. |
| Retry bằng HTTP rõ khi TLS lỗi | Làm mất bảo vệ đúng lúc có sự cố. | Fail closed khi xác minh peer không đạt. |
| Không luân chuyển kết nối sau khi đổi chứng chỉ | Kết nối cũ tiếp tục dùng trạng thái xác thực cũ. | Có chính sách drain/close pool và thiết lập phiên mới. |
| Ghi khóa hoặc session secret vào log | Tạo điểm rò rỉ bí mật. | Chỉ ghi metadata và mã lỗi cần thiết. |

## 15. Danh sách kiểm tra thiết kế re-encryption

Trước khi đưa mô hình proxy-to-backend TLS vào vận hành, hãy xác nhận:

1. Đã xác định rõ proxy kết thúc TLS và tạo phiên TLS mới đến backend.
2. Chặng client-proxy và proxy-backend có trust store, peer identity và chính sách riêng.
3. Proxy xác minh chuỗi chứng chỉ, SAN, thời hạn, mục đích và trạng thái backend.
4. SNI và reference identity được cấu hình nhất quán; SNI không thay thế kiểm tra SAN.
5. Backend yêu cầu mTLS khi cần và xác minh chứng chỉ proxy theo CA/profile được phép.
6. Chứng chỉ proxy được ánh xạ đến principal có phạm vi tối thiểu cho backend cụ thể.
7. Danh tính client ban đầu được chuyển tiếp qua assertion/header được proxy thiết lập từ dữ liệu đã xác minh.
8. Header danh tính do client tự gửi bị loại bỏ hoặc ghi đè trước khi chuyển tiếp.
9. Assertion được ràng buộc với issuer, audience, thời hạn và phạm vi phù hợp.
10. Khóa riêng proxy được bảo vệ, không nhúng trong gói triển khai và chỉ đúng tiến trình được phép sử dụng.
11. Connection pool được phân vùng theo backend và trust context; danh tính ứng dụng được xử lý theo từng request.
12. Không có fallback sang kết nối rõ hoặc bỏ xác minh khi TLS thất bại.
13. Có quy trình cấp mới, luân chuyển, thu hồi và loại bỏ kết nối cũ.
14. Có kiểm tra trạng thái chứng chỉ và chính sách cho phiên đang hoạt động.
15. Log phân biệt hai chặng TLS, ánh xạ danh tính và quyết định phân quyền, không chứa bí mật.
16. Đã kiểm thử backend giả mạo, SAN sai, CA không tin cậy, chứng chỉ proxy bị thu hồi, header giả, assertion sai audience và lỗi pool.

Mã hóa lại kết nối giữa proxy và backend tạo ra một chặng TLS mới với danh tính và khóa riêng của proxy. Proxy phải xác minh đúng backend; backend nên xác thực proxy bằng mTLS khi cần; danh tính client ban đầu phải được chuyển tiếp qua cơ chế ứng dụng có thể xác minh. Khi tách rõ hai phiên TLS, bảo vệ khóa proxy, giới hạn quyền backend, cô lập connection pool và ghi dấu vết từng chặng, hệ thống vừa bảo vệ dữ liệu trên mạng nội bộ vừa tránh nhầm lẫn giữa danh tính proxy và danh tính người dùng hoặc thiết bị ban đầu.
