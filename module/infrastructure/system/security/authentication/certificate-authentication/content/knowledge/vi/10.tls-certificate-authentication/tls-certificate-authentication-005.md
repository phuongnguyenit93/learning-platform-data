# Phạm vi bảo vệ của TLS khi kết nối đi qua nhiều chặng

Một kết nối ứng dụng có thể đi qua nhiều thành phần trung gian như CDN, bộ cân bằng tải, reverse proxy, cổng API, service mesh hoặc gateway bảo mật trước khi tới dịch vụ đích. Khi nhìn thấy biểu tượng kết nối TLS ở phía máy khách, không thể mặc định rằng dữ liệu được mã hóa và xác thực xuyên suốt tới ứng dụng cuối cùng. Phạm vi bảo vệ phụ thuộc vào nơi TLS được thiết lập, nơi TLS bị kết thúc và cách từng chặng được bảo vệ tiếp theo.

TLS bảo vệ một phiên giao tiếp giữa hai đầu TLS của phiên đó. Nếu một proxy kết thúc TLS, giải mã dữ liệu rồi tạo một kết nối TLS mới tới máy chủ phía sau, hệ thống đã có hai phiên TLS độc lập. Proxy có thể đọc và thay đổi dữ liệu ở ranh giới giữa hai phiên. Nếu proxy chỉ chuyển tiếp luồng TLS mà không giải mã, máy khách và máy chủ gốc vẫn là hai đầu của cùng phiên TLS, dù đường truyền vật lý đi qua nhiều thiết bị.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Xác thực trong TLS`. Nội dung tập trung vào phạm vi bảo vệ, ranh giới tin cậy và xác thực giữa các chặng trong kiến trúc nhiều thành phần; các nguyên tắc áp dụng độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích TLS bảo vệ dữ liệu giữa hai đầu phiên TLS như thế nào.
- Phân biệt TLS passthrough, TLS termination và TLS re-encryption.
- Xác định nơi dữ liệu ở dạng rõ và nơi một thành phần trung gian trở thành điểm tin cậy.
- Thiết kế xác thực chứng chỉ và mTLS riêng cho từng chặng.
- Phân biệt danh tính máy khách, danh tính proxy và danh tính dịch vụ đích.
- Đánh giá rủi ro khi truyền danh tính người dùng qua header hoặc metadata.
- Xây dựng sơ đồ luồng dữ liệu và bộ kiểm thử cho kết nối nhiều chặng.

## 1. TLS bảo vệ một phiên giao tiếp giữa hai đầu

TLS cung cấp các thuộc tính bảo mật cho dữ liệu được trao đổi trong một phiên:

- **Bí mật:** nội dung ứng dụng được mã hóa khi truyền giữa hai đầu TLS.
- **Toàn vẹn:** thay đổi dữ liệu trên đường truyền bị phát hiện.
- **Xác thực đối tác:** tùy chế độ, một hoặc cả hai bên chứng minh danh tính bằng chứng chỉ hoặc cơ chế xác thực khác.
- **Ràng buộc phiên:** các thông điệp bắt tay và khóa phiên gắn với quá trình thương lượng cụ thể.

Phạm vi của những thuộc tính đó được xác định bởi hai đầu thực sự tham gia phiên TLS. Một thiết bị nằm giữa đường truyền không tự động trở thành đầu TLS. Nếu thiết bị chỉ chuyển tiếp các bản ghi TLS mà không kết thúc phiên, nó thường không thể đọc nội dung ứng dụng được bảo vệ. Nếu thiết bị giải mã TLS, nó trở thành một điểm mà dữ liệu có thể xuất hiện ở dạng rõ và phải được tin cậy để xử lý dữ liệu.

Ví dụ, máy khách kết nối tới một dịch vụ qua địa chỉ công khai. Đường đi mạng có thể gồm router, firewall, CDN và load balancer. Nếu tất cả chỉ chuyển tiếp gói tin hoặc bản ghi TLS, phiên TLS vẫn có thể chạy trực tiếp giữa máy khách và máy chủ gốc. Số lượng thiết bị mạng trên đường đi không nhất thiết làm tăng số phiên TLS.

Ngược lại, nếu CDN nhận kết nối TLS từ máy khách, giải mã HTTP rồi gửi yêu cầu tới origin, CDN là đầu TLS của phiên phía máy khách. Nếu CDN thiết lập một phiên TLS khác tới origin, đó là một ranh giới bảo mật thứ hai. Hai phiên có thể dùng chứng chỉ, khóa, thuật toán, danh tính và chính sách khác nhau.

Cần phân biệt **đường đi mạng** với **các phiên bảo mật**. Một kết nối có thể đi qua nhiều mạng nhưng chỉ có một phiên TLS. Một yêu cầu ứng dụng cũng có thể đi qua nhiều phiên TLS độc lập, mỗi phiên kết thúc tại một thành phần khác nhau.

## 2. Xác định ranh giới TLS trong kiến trúc nhiều chặng

Hãy bắt đầu bằng cách vẽ các thành phần xử lý kết nối và đánh dấu nơi TLS được thiết lập hoặc kết thúc.

Ví dụ một kiến trúc phổ biến:

```text
Máy khách
   |
   | TLS phiên 1
   v
CDN / Edge Proxy
   |
   | TLS phiên 2
   v
Load Balancer
   |
   | TLS phiên 3
   v
Reverse Proxy / API Gateway
   |
   | TLS phiên 4
   v
Dịch vụ ứng dụng
```

Sơ đồ trên giả định mỗi thành phần kết thúc phiên TLS phía trước và tạo một phiên mới phía sau. Một kiến trúc khác có thể dùng TLS passthrough ở một hoặc nhiều điểm, hoặc có thành phần chỉ chuyển tiếp lưu lượng. Vì vậy, không thể suy ra số phiên TLS chỉ từ số hop hoặc số thiết bị trong sơ đồ mạng.

Với mỗi chặng, cần xác định:

1. Thành phần nào là client của phiên TLS?
2. Thành phần nào là server của phiên TLS?
3. Client kiểm tra chứng chỉ và danh tính của server nào?
4. Có xác thực ngược chiều bằng chứng chỉ client hay không?
5. Dữ liệu được giải mã ở đâu?
6. Thành phần nào có thể đọc, ghi, ghi log hoặc biến đổi dữ liệu?
7. Khóa riêng và chứng chỉ được quản lý bởi ai?
8. Chính sách khi xác thực chặng đó thất bại là gì?

Một bảng ranh giới giúp tránh nhầm lẫn:

| Kiểu thành phần trung gian | Có kết thúc TLS? | Có thể đọc nội dung ứng dụng? | Vai trò tin cậy |
|---|---|---|---|
| Router hoặc firewall chuyển tiếp gói | Không | Không, nếu không có cơ chế giải mã riêng | Hạ tầng truyền dẫn |
| TCP load balancer chuyển tiếp TLS nguyên vẹn | Không | Không | Chuyển tiếp kết nối |
| TLS-terminating load balancer | Có | Có, tại điểm kết thúc TLS | Đầu cuối TLS và điểm xử lý dữ liệu |
| Reverse proxy giải mã rồi kết nối lại | Có hai phiên | Có | Trung gian tin cậy giữa hai phiên |
| API gateway xử lý HTTP | Thường có | Có | Điểm kiểm soát API và danh tính |
| Proxy TLS inspection | Có thể giải mã và tạo phiên thay thế | Có | Điểm kiểm tra nội dung có khả năng giải mã |

Các tên gọi sản phẩm không quyết định hành vi bảo mật. Một load balancer có thể hoạt động ở chế độ chuyển tiếp TLS hoặc kết thúc TLS tùy cấu hình. Cần kiểm tra cấu hình thực tế và quan sát bắt tay ở từng chặng.

## 3. TLS passthrough: chuyển tiếp phiên TLS nguyên vẹn

TLS passthrough là cách một thành phần trung gian chuyển tiếp kết nối hoặc luồng TLS tới máy chủ đích mà không giải mã nội dung TLS. Trong trường hợp này, máy khách và máy chủ gốc vẫn là hai đầu TLS.

```text
Máy khách                       Proxy chuyển tiếp                Máy chủ gốc
   |                                  |                               |
   |========== TLS handshake ========================================>|
   |                                  |                               |
   |========== TLS application data ================================>|
   |                                  |                               |
```

Proxy có thể định tuyến dựa trên thông tin kết nối hoặc metadata mà nó được phép quan sát. Tuy nhiên, proxy không có khóa phiên và không kết thúc TLS nên không thể đọc nội dung ứng dụng được bảo vệ chỉ bằng cách chuyển tiếp luồng.

**Ưu điểm:**

- Giữ xác thực chứng chỉ máy chủ đầu cuối giữa máy khách và origin.
- Proxy không cần giữ khóa riêng của chứng chỉ máy chủ nếu nó chỉ chuyển tiếp.
- Nội dung ứng dụng vẫn được bảo vệ bởi cùng phiên TLS qua đoạn đường mạng có proxy.
- Giảm số điểm mà dữ liệu phải xuất hiện ở dạng rõ.

**Giới hạn:**

- Proxy không thể xử lý nội dung HTTP đã mã hóa để áp dụng các chính sách ở tầng ứng dụng.
- Không thể chèn header ứng dụng hoặc thực hiện kiểm tra nội dung thông thường nếu không kết thúc TLS.
- Việc định tuyến theo hostname có thể phụ thuộc thông tin ClientHello như SNI, trừ khi thông tin đó được bảo vệ hoặc không khả dụng theo cấu hình giao thức.
- Máy chủ gốc phải trực tiếp cung cấp chứng chỉ phù hợp và có khả năng phục vụ tên đích.

TLS passthrough không có nghĩa toàn bộ metadata đều được mã hóa. Địa chỉ IP, cổng, kích thước và thời điểm gói tin vẫn có thể quan sát được; một số thông tin bắt tay như SNI có thể hiển thị tùy phiên bản và tính năng được thương lượng. Cần đánh giá metadata theo mô hình đe dọa riêng.

Passthrough phù hợp khi muốn giữ xác thực đầu cuối và không cần proxy đọc nội dung. Tuy nhiên, nếu tổ chức cần kiểm tra HTTP, xác thực ở tầng ứng dụng, lọc nội dung hoặc định tuyến theo đường dẫn URL, thường phải kết thúc TLS ở một thành phần được tin cậy.

## 4. TLS termination: kết thúc TLS tại proxy

TLS termination xảy ra khi proxy hoặc gateway nhận kết nối TLS từ máy khách, xác minh và giải mã dữ liệu, sau đó xử lý nội dung ở tầng ứng dụng. Tại thời điểm đó, proxy là server TLS đối với máy khách.

```text
Máy khách                       TLS-terminating proxy
   |                                      |
   |--------- TLS handshake ------------>|
   |<-------- Certificate ----------------|
   |<-------- CertificateVerify ---------|
   |<-------- Finished ------------------|
   |                                      |
   |======= HTTP / dữ liệu dạng rõ ======>|
   |                                      |
   |            Proxy xử lý nội dung      |
```

Máy khách xác thực proxy hoặc edge endpoint dựa trên chứng chỉ mà proxy trình bày. Máy khách không trực tiếp xác minh chứng chỉ của dịch vụ phía sau trong phiên này. Nếu proxy sau đó chuyển dữ liệu tới origin qua HTTP thuần, TLS chỉ bảo vệ chặng máy khách đến proxy.

Tại proxy, nội dung có thể xuất hiện ở dạng rõ trong bộ nhớ hoặc trong quá trình xử lý. Proxy có thể đọc header, body, cookie, token, dữ liệu cá nhân và thông tin nghiệp vụ. Điều này cho phép áp dụng WAF, kiểm tra API, cache, nén hoặc định tuyến, nhưng cũng làm proxy trở thành thành phần có quyền truy cập dữ liệu nhạy cảm.

Các yêu cầu bảo vệ proxy bao gồm:

- Bảo vệ khóa riêng dùng cho chứng chỉ phía máy khách.
- Giới hạn người và dịch vụ có quyền đọc dữ liệu đã giải mã.
- Bảo vệ bộ nhớ, file tạm, cache và vùng xử lý nội dung.
- Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào log nếu không cần.
- Giới hạn và kiểm toán quyền quản trị proxy.
- Cập nhật, giám sát và kiểm thử cấu hình TLS.
- Kiểm soát kết nối từ proxy tới backend.

Termination không tự động là sai. Đây là một thiết kế phổ biến và có thể an toàn nếu proxy được xác định là một điểm tin cậy, được bảo vệ phù hợp và có kiểm soát rõ ràng cho chặng tiếp theo. Rủi ro xuất hiện khi tổ chức cho rằng TLS ở phía ngoài đồng nghĩa dữ liệu vẫn được mã hóa tới ứng dụng, trong khi proxy đã giải mã và chuyển tiếp qua mạng nội bộ không bảo vệ.

## 5. Re-encryption: TLS riêng cho chặng phía sau

Sau khi kết thúc TLS từ máy khách, proxy có thể thiết lập một phiên TLS mới tới backend. Cách này thường được gọi là TLS re-encryption hoặc TLS bridging.

```text
Máy khách                 Proxy / Gateway                    Backend
   |                            |                               |
   |======= TLS phiên 1 =======>|                               |
   |                            |                               |
   |                       Giải mã dữ liệu                      |
   |                       xử lý yêu cầu                        |
   |                            |                               |
   |                            |======= TLS phiên 2 ==========>|
   |                            |                               |
   |                            |  Backend trả dữ liệu qua TLS  |
   |<===========================|<===============================|
```

Hai phiên TLS độc lập:

- Phiên 1 bảo vệ dữ liệu giữa máy khách và proxy.
- Phiên 2 bảo vệ dữ liệu giữa proxy và backend.

Re-encryption bảo vệ dữ liệu trên mạng nội bộ hoặc giữa các vùng hạ tầng sau khi proxy đã xử lý yêu cầu. Tuy nhiên, proxy vẫn nhìn thấy dữ liệu ở dạng rõ giữa hai phiên. Đây không phải mã hóa đầu cuối xuyên suốt qua proxy.

### Xác minh chứng chỉ backend

Proxy phải xác minh chứng chỉ backend như một TLS client thực thụ. Việc bật mã hóa TLS tới backend nhưng bỏ qua kiểm tra chứng chỉ không đủ để xác thực backend.

Proxy cần kiểm tra:

- Đường dẫn chứng chỉ tới trust anchor được phê duyệt cho backend.
- Danh tính backend, thường là tên DNS hoặc URI định danh phù hợp.
- Thời hạn và trạng thái thu hồi theo chính sách.
- Key Usage, EKU, thuật toán và tham số.
- Chứng chỉ có phù hợp vai trò server của chặng upstream không.

Nếu proxy kết nối tới địa chỉ IP nội bộ nhưng chứng chỉ đại diện cho tên DNS, cần xác minh theo danh tính dự kiến của dịch vụ và quy tắc chứng chỉ; không tắt kiểm tra tên chỉ vì backend dùng địa chỉ nội bộ.

### Xác thực proxy với backend

Nếu backend cần xác minh proxy, có thể dùng mutual TLS (mTLS). Proxy trình bày chứng chỉ client; backend xác minh chuỗi, danh tính và mục đích của chứng chỉ đó. Điều này giúp backend chỉ chấp nhận các proxy hoặc workload được phép.

mTLS không thay thế xác minh chứng chỉ backend ở phía proxy. Trong một phiên mTLS, cả hai bên đều xác minh danh tính đối tác theo chính sách của mình.

### Mỗi chặng có chính sách riêng

Chứng chỉ phía client-facing và chứng chỉ backend có thể được phát hành bởi CA khác nhau, có thời hạn khác nhau và đại diện cho danh tính khác nhau. Ví dụ, proxy có thể trình bày chứng chỉ `api.example.test` cho máy khách nhưng dùng danh tính workload `gateway-prod` khi kết nối backend. Không nên dùng chung một danh tính nếu hai vai trò có phạm vi tin cậy khác nhau.

## 6. So sánh passthrough, termination và re-encryption

| Tiêu chí | TLS passthrough | TLS termination | TLS re-encryption |
|---|---|---|---|
| Số phiên TLS liên quan | Một phiên đầu cuối qua proxy | Một phiên tới proxy | Ít nhất hai phiên độc lập |
| Proxy giải mã nội dung | Không | Có | Có, giữa hai phiên |
| Máy khách xác thực ai? | Máy chủ gốc | Proxy/edge endpoint | Proxy/edge endpoint |
| Proxy xác thực backend? | Không ở tầng TLS nếu chỉ chuyển tiếp | Không nếu backend dùng HTTP; cần cơ chế khác | Có, nếu xác minh chứng chỉ upstream đúng cách |
| Bảo vệ dữ liệu sau proxy | Cùng phiên TLS tới origin | Không có nếu chuyển tiếp plaintext | Có phiên TLS riêng tới backend |
| Proxy có thể kiểm tra HTTP? | Không | Có | Có |
| Rủi ro chính | Metadata và định tuyến; bảo mật origin | Proxy trở thành điểm giải mã; backend có thể plaintext | Proxy là điểm tin cậy; cấu hình xác minh upstream có thể sai |
| Trường hợp sử dụng | Giữ TLS đầu cuối | Cần xử lý nội dung tại edge | Cần xử lý tại proxy và bảo vệ mạng backend |

Không có lựa chọn duy nhất phù hợp mọi kiến trúc. Quyết định cần dựa trên nơi cần kiểm tra nội dung, ai được phép nhìn thấy dữ liệu, mức độ nhạy cảm, mô hình tin cậy và khả năng vận hành chứng chỉ ở từng chặng.

## 7. Nhiều chặng TLS không đồng nghĩa với xác thực người dùng xuyên suốt

Một phiên mTLS giữa proxy và backend xác thực danh tính của proxy đối với backend. Nó không tự chứng minh danh tính người dùng ban đầu đang gửi yêu cầu qua proxy.

Ví dụ:

1. Người dùng xác thực với edge gateway bằng chứng chỉ người dùng hoặc cơ chế đăng nhập khác.
2. Gateway xác thực chính nó với backend qua mTLS bằng danh tính workload.
3. Backend nhìn thấy chứng chỉ client của gateway.
4. Backend không tự biết người dùng ban đầu là ai nếu gateway không chuyển tiếp một thông tin danh tính đáng tin cậy.

Cần phân biệt:

- **Danh tính TLS peer:** chủ thể được chứng minh bằng chứng chỉ trong phiên TLS hiện tại.
- **Danh tính người dùng:** cá nhân hoặc tài khoản đã được xác thực ở lớp ứng dụng hoặc lớp truy cập.
- **Danh tính workload:** dịch vụ hoặc thành phần tự động đang gọi dịch vụ khác.
- **Danh tính thiết bị:** thiết bị đã được quản lý và xác thực trong một miền tin cậy.

Một backend không nên suy ra người dùng từ chứng chỉ mTLS của gateway. Chứng chỉ đó xác thực gateway, không phải người dùng cuối.

### Truyền danh tính qua proxy

Nếu backend cần biết người dùng ban đầu, gateway có thể truyền một assertion, token hoặc thông tin danh tính đã được xác thực. Cơ chế này cần được bảo vệ:

- Gateway phải xóa hoặc ghi đè các header danh tính do máy khách tự gửi trước khi chèn giá trị đã xác minh.
- Backend chỉ chấp nhận thông tin danh tính từ gateway được xác thực, qua kênh được bảo vệ.
- Assertion cần có issuer, audience, thời hạn và phạm vi phù hợp.
- Nếu dùng chữ ký, backend phải xác minh chữ ký và chính sách của issuer.
- Không chấp nhận header như `X-User` hoặc `X-Identity` chỉ vì tên header có vẻ đáng tin.
- Thông tin danh tính cần được giới hạn ở mức cần thiết và ghi log có kiểm soát.

Kênh mTLS giúp backend biết yêu cầu đến từ gateway được phép. Token hoặc assertion có thể giúp backend biết người dùng hoặc chủ thể gốc. Hai lớp này bổ sung cho nhau, không thay thế nhau.

## 8. Chuỗi nhiều proxy và sự lan truyền ranh giới tin cậy

Một yêu cầu có thể đi qua CDN, load balancer, API gateway và service mesh sidecar. Nếu mỗi thành phần kết thúc TLS, mỗi thành phần đều trở thành điểm giải mã và có thể tác động tới dữ liệu hoặc danh tính được chuyển tiếp.

Ví dụ:

```text
Client
  |
  | TLS A: client xác thực edge
  v
CDN
  |
  | TLS B: CDN xác thực origin
  v
Load Balancer
  |
  | TLS C: gateway xác thực backend
  v
API Gateway
  |
  | mTLS D: workload xác thực workload
  v
Service
```

Ở mỗi chặng, cần ghi nhận danh tính của hai đầu, CA được tin cậy, chứng chỉ, mục đích, trạng thái thu hồi và chính sách lỗi. Nếu một proxy được phép kết nối tới mọi backend bằng cùng một chứng chỉ client, backend có thể không phân biệt được quyền gọi của từng dịch vụ. Có thể cần danh tính workload riêng, audience hoặc quyền theo dịch vụ.

Một proxy trung gian có thể chuyển tiếp header `Forwarded`, `X-Forwarded-For` hoặc thông tin định danh khác. Các trường này chỉ đáng tin khi có quy tắc rõ về proxy nào được phép ghi, proxy nào phải loại bỏ giá trị do client cung cấp và backend nào được phép sử dụng. Header có thể bị giả mạo nếu ranh giới tin cậy không được kiểm soát.

Càng nhiều điểm kết thúc TLS, càng nhiều nơi cần quản lý khóa, chứng chỉ, cập nhật, log, truy cập và phản ứng sự cố. Kiến trúc cần tránh thêm các điểm termination không có lý do nghiệp vụ hoặc không có chủ sở hữu vận hành rõ ràng.

## 9. TLS tunnel và TLS inspection

Một số proxy tạo tunnel bằng cách chuyển tiếp kết nối TCP sau khi xử lý yêu cầu tạo tunnel, chẳng hạn cơ chế CONNECT. Khi đó, máy khách có thể thiết lập TLS bên trong tunnel trực tiếp với máy chủ đích. Proxy vận chuyển luồng nhưng không nhất thiết giải mã TLS bên trong.

TLS inspection hoạt động khác: một thiết bị trung gian kết thúc phiên TLS từ máy khách, sau đó tạo phiên TLS khác tới máy chủ. Trong một số môi trường được quản trị, thiết bị có thể dùng CA nội bộ để cấp chứng chỉ thay thế cho tên đích, khiến máy khách tin thiết bị inspection như một điểm trung gian có quyền giải mã.

TLS inspection làm thay đổi mô hình xác thực đầu cuối. Máy khách không còn xác minh trực tiếp chứng chỉ gốc của dịch vụ đích trong phiên TLS bên ngoài; nó xác minh chứng chỉ do hệ thống inspection trình bày theo miền tin cậy nội bộ. Thiết bị inspection phải được bảo vệ như một hệ thống có quyền đọc dữ liệu nhạy cảm.

Nếu dùng inspection, cần:

- Phê duyệt rõ phạm vi người dùng, thiết bị, ứng dụng và loại dữ liệu được kiểm tra.
- Quản lý CA nội bộ và khóa ký inspection với mức bảo vệ cao.
- Bảo vệ log, nội dung giải mã và dữ liệu lưu tạm.
- Xác minh chứng chỉ máy chủ upstream của thiết bị inspection.
- Có cơ chế loại trừ hoặc xử lý riêng cho ứng dụng nhạy cảm và pinning theo chính sách.
- Giới hạn quyền quản trị và ghi nhận mọi thay đổi.
- Có quy trình thu hồi CA inspection khi thiết bị hoặc khóa bị xâm phạm.

Không nên triển khai inspection bằng cách cài một CA tin cậy rộng rãi mà không kiểm soát ai có quyền dùng khóa ký, thiết bị nào được phép giải mã và dữ liệu nào được phép quan sát.

## 10. Các rủi ro thường gặp trong kiến trúc nhiều chặng

### Mã hóa chỉ tới proxy nhưng tưởng là tới origin

Máy khách thấy TLS thành công, nhưng proxy chuyển tiếp plaintext tới backend. Dữ liệu có thể bị đọc hoặc sửa trên mạng phía sau proxy. Cần xác định rõ chặng backend và dùng TLS hoặc cơ chế bảo vệ khác theo mức rủi ro.

### Re-encryption nhưng không xác minh chứng chỉ backend

Proxy dùng TLS tới backend nhưng bỏ qua xác minh CA hoặc hostname. Kẻ tấn công có thể giả mạo backend trong mạng nội bộ. Mã hóa mà không xác thực đúng peer không đủ để ngăn kết nối tới sai dịch vụ.

### Dùng chung chứng chỉ cho nhiều vai trò

Một chứng chỉ hoặc khóa được dùng cho edge, proxy và workload có thể làm tăng phạm vi ảnh hưởng khi khóa bị lộ. Nên tách danh tính và quyền theo vai trò, đồng thời giới hạn mục đích sử dụng.

### Backend tin header do client gửi

Nếu proxy không xóa header định danh đầu vào, máy khách có thể tự khai một người dùng hoặc vai trò khác. Gateway phải tạo thông tin danh tính từ nguồn đã xác minh và backend phải chỉ tin các nguồn được phép.

### mTLS bị hiểu nhầm là xác thực người dùng

mTLS giữa gateway và backend chứng minh danh tính workload của gateway. Nếu backend cần quyền của người dùng, phải có cơ chế truyền và xác minh danh tính người dùng riêng.

### Tin cậy quá rộng giữa các dịch vụ

Một CA chung cho toàn bộ hạ tầng có thể khiến nhiều dịch vụ chấp nhận chứng chỉ của nhau ngoài dự kiến. Cần dùng namespace, EKU, policy và authorization để giới hạn peer nào được phép gọi dịch vụ nào.

### Khóa riêng bị phân phối tới quá nhiều proxy

Mỗi bản sao khóa làm tăng nguy cơ bị truy cập trái phép và khó thu hồi đồng bộ. Ưu tiên khóa riêng theo thành phần, lưu trong môi trường bảo vệ phù hợp và luân chuyển theo vòng đời.

### Log hoặc cache chứa dữ liệu đã giải mã

Proxy có thể ghi token, cookie, dữ liệu cá nhân hoặc body vào log và cache. Cần giảm thiểu dữ liệu, che thông tin nhạy cảm, giới hạn truy cập và thời hạn lưu giữ.

### Không kiểm soát kết nối sau khi thu hồi

Một proxy hoặc backend có thể tiếp tục dùng chứng chỉ cũ do cache hoặc cấu hình không được cập nhật. Cần giám sát trạng thái chứng chỉ, luân chuyển khóa và cập nhật các điểm xác thực theo chính sách.

## 11. Thiết kế chính sách cho từng chặng

Với mỗi phiên TLS, hãy định nghĩa một chính sách riêng thay vì dùng một cấu hình chung cho toàn bộ kiến trúc.

| Thuộc tính chính sách | Câu hỏi cần xác định |
|---|---|
| Vai trò client/server | Thành phần nào khởi tạo và thành phần nào nhận phiên? |
| Danh tính server | Client phải xác minh tên hoặc định danh nào? |
| Danh tính client | Server có yêu cầu chứng chỉ client/mTLS không? |
| Trust anchor | CA nào được phép cấp chứng chỉ cho peer của chặng này? |
| Mục đích | Key Usage/EKU nào phù hợp với vai trò? |
| Thuật toán | Phiên bản TLS, scheme và tham số nào được chấp nhận? |
| Trạng thái thu hồi | CRL/OCSP được kiểm tra thế nào và xử lý khi không khả dụng ra sao? |
| Dữ liệu dạng rõ | Thành phần nào có thể đọc nội dung và vì sao? |
| Truyền danh tính | Danh tính người dùng/workload được truyền qua chặng ra sao? |
| Quyền truy cập | Peer đã xác thực được phép làm gì? |
| Vòng đời khóa | Ai sở hữu, luân chuyển và thu hồi khóa? |
| Quan sát và log | Sự kiện nào được ghi và dữ liệu nào phải được loại bỏ? |

Một chính sách mTLS có thể xác thực peer ở tầng kết nối nhưng vẫn cần authorization ở tầng ứng dụng. Ví dụ, gateway được xác thực không đồng nghĩa gateway được phép gọi mọi API hoặc đọc mọi dữ liệu. Backend cần ánh xạ danh tính peer sang quyền và phạm vi cụ thể.

Đối với các chặng trong cùng một tổ chức, có thể dùng CA nội bộ hoặc hệ thống danh tính workload. Đối với kết nối tới đối tác, cần xác định trust anchor, quy trình cấp phát, danh tính và trách nhiệm thu hồi giữa hai tổ chức. Không mặc định rằng chứng chỉ được một CA tin cậy công khai cấp sẽ phù hợp cho xác thực workload nội bộ.

## 12. Ví dụ phân tích một yêu cầu qua nhiều chặng

Giả sử một người dùng gửi yêu cầu tới `portal.example.test`. Kiến trúc gồm CDN, API gateway và dịch vụ tài khoản.

- Người dùng kết nối TLS tới CDN. CDN trình bày chứng chỉ cho `portal.example.test`; máy khách xác minh chuỗi, tên, thời hạn và bằng chứng sở hữu khóa.
- CDN kết thúc TLS và đọc yêu cầu HTTP. CDN thiết lập TLS mới tới API gateway, xác minh chứng chỉ gateway và tên dịch vụ.
- CDN xác thực với gateway bằng mTLS nếu gateway cần giới hạn peer được phép gọi.
- Gateway xác thực danh tính người dùng từ phiên hoặc token đã được kiểm tra; không tin header tùy ý do client gửi.
- Gateway thiết lập mTLS tới dịch vụ tài khoản. Dịch vụ xác minh danh tính workload của gateway.
- Gateway chuyển tiếp assertion hoặc token có audience phù hợp để dịch vụ tài khoản biết người dùng nào đang được đại diện.
- Dịch vụ tài khoản kiểm tra quyền của người dùng đối với tài nguyên trước khi trả dữ liệu.

Sơ đồ:

```text
Người dùng
   | TLS: xác minh CDN
   v
CDN / Edge
   | TLS + mTLS: xác minh API Gateway và CDN
   v
API Gateway
   | mTLS + assertion người dùng
   v
Dịch vụ tài khoản
```

Ở đây có nhiều lớp danh tính:

- Máy khách xác thực CDN bằng chứng chỉ máy chủ.
- Gateway xác thực CDN như một workload peer.
- Dịch vụ tài khoản xác thực gateway.
- Dịch vụ tài khoản xác minh assertion hoặc token để biết người dùng gốc.
- Authorization quyết định người dùng có được phép đọc tài khoản hay không.

Nếu chứng chỉ CDN hợp lệ nhưng CDN chuyển tiếp sai danh tính người dùng, lỗi nằm ở cơ chế truyền danh tính hoặc kiểm soát gateway, không phải ở xác minh chứng chỉ máy chủ phía ngoài. Nếu gateway dùng TLS tới dịch vụ tài khoản nhưng không kiểm tra hostname backend, ranh giới TLS phía trong vẫn có thể bị giả mạo.

## 13. Kiểm thử phạm vi bảo vệ TLS nhiều chặng

Kiểm thử cần xác minh nơi TLS kết thúc, dữ liệu nào có thể đọc ở mỗi điểm và danh tính nào được xác thực trên từng phiên.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| TLS passthrough | Proxy chuyển tiếp luồng TLS nguyên vẹn tới origin | Máy khách xác minh chứng chỉ origin; proxy không giải mã nội dung |
| TLS termination | Proxy kết thúc phiên TLS từ client | Máy khách xác minh proxy; proxy được xem là điểm giải mã |
| Re-encryption hợp lệ | Proxy tạo phiên TLS mới và xác minh chứng chỉ backend | Cả hai chặng có bảo vệ và xác thực peer theo chính sách |
| Backend certificate sai CA | Backend trình bày chứng chỉ ngoài trust store upstream | Proxy từ chối kết nối backend |
| Backend certificate sai tên | Chứng chỉ hợp lệ nhưng không khớp danh tính backend dự kiến | Proxy từ chối |
| Backend TLS bị tắt | Proxy được cấu hình gửi dữ liệu plaintext ngoài dự kiến | Kiểm thử phát hiện vi phạm chính sách chặng sau |
| mTLS thiếu chứng chỉ client | Backend yêu cầu mTLS nhưng proxy không trình bày chứng chỉ | Backend từ chối kết nối |
| mTLS sai danh tính | Proxy trình bày chứng chỉ không được phép | Backend từ chối |
| Header giả mạo | Client gửi header chứa danh tính quản trị | Gateway xóa/ghi đè; backend không chấp nhận giá trị giả |
| Assertion sai audience | Token được phát hành cho dịch vụ khác | Backend từ chối assertion |
| Proxy không được phép | Workload ngoài danh sách cố kết nối backend | mTLS hoặc authorization từ chối |
| Chứng chỉ bị thu hồi | Chứng chỉ một chặng bị thu hồi | Peer tương ứng bị từ chối theo chính sách trạng thái |
| Khóa proxy bị luân chuyển | Chứng chỉ mới được triển khai, chứng chỉ cũ hết thời gian chuyển tiếp | Các chặng chuyển sang khóa mới và từ chối khóa cũ theo kế hoạch |
| TLS inspection | Proxy inspection được cấu hình trong miền quản trị | Máy khách xác minh CA inspection; upstream certificate cũng được proxy xác minh |
| CA inspection không được tin | Máy khách không có trust anchor inspection | Kết nối bị từ chối |
| Log dữ liệu nhạy cảm | Gửi token hoặc dữ liệu nhạy cảm qua proxy | Log/cache không lưu bí mật ngoài chính sách |
| Nhiều điểm kết thúc TLS | Một hop có cấu hình TLS yếu hoặc bỏ xác minh | Kiểm thử xác định đúng chặng và từ chối |
| Sự cố một hop | Backend TLS không khả dụng | Không tự chuyển sang plaintext nếu chính sách yêu cầu TLS |

Ngoài các ca trên, nên kiểm tra:

- Mỗi chặng có danh tính và chủ sở hữu chứng chỉ rõ ràng.
- Proxy không tự động tin chứng chỉ backend chỉ vì kết nối đi qua mạng nội bộ.
- Cấu hình xác minh tên backend được bật và kiểm thử.
- Các header định danh do client gửi bị loại bỏ trước khi gateway thêm thông tin đã xác minh.
- Backend phân biệt danh tính workload với danh tính người dùng.
- Quyền truy cập được kiểm tra riêng sau xác thực TLS.
- Log, trace và cache không làm lộ token hoặc nội dung nhạy cảm.
- Khi thu hồi hoặc thay chứng chỉ, tất cả điểm kết thúc TLS liên quan được cập nhật đúng hạn.
- Không có fallback tự động từ TLS sang plaintext hoặc từ mTLS sang kết nối không xác thực.

## 14. Checklist thiết kế kiến trúc

Trước khi triển khai một hệ thống đi qua nhiều chặng, hãy trả lời:

1. Đường truyền có bao nhiêu phiên TLS thực sự, và mỗi phiên kết thúc ở đâu?
2. Thành phần nào giải mã nội dung ứng dụng?
3. Máy khách xác thực proxy hay máy chủ gốc?
4. Proxy có xác minh chứng chỉ và hostname của backend không?
5. Có dùng mTLS cho các chặng dịch vụ nội bộ không?
6. Danh tính người dùng được truyền qua proxy bằng cơ chế nào?
7. Backend có phân biệt danh tính proxy/workload với người dùng cuối không?
8. Header hoặc metadata do client gửi có được xóa trước khi chèn giá trị tin cậy không?
9. Trust store và CA được phân tách theo vai trò hoặc miền quản trị như thế nào?
10. Khóa riêng của từng proxy được bảo vệ, luân chuyển và thu hồi ra sao?
11. Có chặng nào truyền plaintext ngoài phạm vi được phê duyệt không?
12. Log, cache và vùng xử lý dữ liệu dạng rõ được bảo vệ thế nào?
13. Khi một responder hoặc chặng TLS không khả dụng, hệ thống có fallback không an toàn không?
14. Có kiểm thử chứng chỉ sai tên, sai CA, mTLS sai peer, assertion sai audience và header giả mạo không?
15. Ai chịu trách nhiệm vận hành và ứng phó sự cố tại mỗi ranh giới?

## Kết luận

TLS bảo vệ dữ liệu giữa hai đầu của từng phiên TLS. Khi proxy chỉ chuyển tiếp luồng TLS, máy khách có thể duy trì phiên đầu cuối với origin. Khi proxy kết thúc TLS, nó trở thành điểm giải mã và máy khách xác thực proxy; nếu proxy kết nối lại bằng TLS, đó là một phiên độc lập cần xác minh backend riêng. Mã hóa chặng sau không xóa bỏ việc proxy đã nhìn thấy dữ liệu ở dạng rõ.

Trong kiến trúc nhiều chặng, cần lập bản đồ từng phiên, xác định peer và trust anchor, xác minh chứng chỉ ở cả hai chiều khi dùng mTLS, và phân biệt danh tính workload với danh tính người dùng. Thông tin danh tính chuyển tiếp phải được tạo từ nguồn đã xác minh, có ràng buộc phạm vi và được bảo vệ qua các chặng. Cuối cùng, TLS xác thực và bảo vệ kênh; authorization vẫn phải quyết định peer hoặc người dùng được phép làm gì.
