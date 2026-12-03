# Mã hóa khi truyền

> **Chương:** Secure communication  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Thiết kế kênh truyền bảo mật với TLS, xác thực peer và quản lý khóa/chứng chỉ, bảo vệ các đường truyền qua trust boundary. Mục tiêu của module là vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá các quyết định kiến trúc trước khi triển khai.

## 1. Tình huống mở đầu: HTTPS ở gateway nhưng dữ liệu vẫn đi qua đoạn rõ

Một ứng dụng SaaS cho phép nhân viên tải báo cáo khách hàng. Sơ đồ ban đầu:

```text
Browser --HTTPS--> CDN/Load Balancer --HTTP--> Report API
                                                |
                                                +--TCP không TLS--> Database
                                                |
                                                +--HTTP--> Export Worker
                                                |
                                                +--HTTP--> Object Storage Proxy
```

Đội phát triển nói “ứng dụng đã dùng HTTPS”. Phát biểu ấy đúng cho **một đoạn kết nối**: trình duyệt đến CDN/load balancer. Nhưng backend, database, worker và proxy còn nhiều đường truyền riêng. Nếu một đoạn đi qua môi trường có bên quan sát hoặc can thiệp theo threat model, dữ liệu có thể bị đọc, sửa hoặc lộ thông tin xác thực ngay sau khi kết nối đầu tiên được giải mã.

Đặt hệ thống trong VPC, subnet riêng hoặc một cluster **không tự làm cho payload ở các đoạn bên trong được mã hóa**. Ngay cả khi các đoạn đó hiện được bảo vệ khỏi truy cập mạng trái phép, thiết kế vẫn phải mô tả rõ **nơi mã hóa bắt đầu và kết thúc**, **ai có thể thấy plaintext** và **ai có quyền cấu hình đường truyền**.

Thêm một vấn đề: dịch vụ có thể bật TLS nhưng **không xác minh đúng chứng chỉ hoặc danh tính peer**. Khi đó nó có thể thiết lập kết nối mã hóa tới một endpoint bị giả mạo. Vì vậy “có biểu tượng ổ khóa” hoặc “có TLS” chưa đủ để kết luận toàn bộ luồng an toàn.

**Câu hỏi quan trọng:** Dữ liệu đi **từ chủ thể nào, qua những điểm nào, tới tài sản nào**, và trên mỗi đoạn **ai được phép nhìn thấy, thay đổi hoặc định tuyến** dữ liệu?

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt bí mật, toàn vẹn và xác thực peer do một kênh bảo mật cung cấp; nêu rõ điều TLS **không** giải quyết.
2. Vẽ mọi đường truyền dữ liệu trong hệ thống, xác định TLS termination, plaintext boundary và các đường gọi gián tiếp.
3. Lựa chọn TLS hiện đại, xác minh certificate/hostname và cấu hình fail secure mà không sử dụng “bỏ kiểm tra” để chữa lỗi triển khai.
4. Thiết kế mTLS và workload identity đúng phạm vi, phân biệt service authentication với user authorization.
5. Xử lý kết nối HTTP/HTTPS, gRPC, queue, database, cache, WebSocket, service mesh và các giao thức có nâng cấp bảo mật.
6. Xây dựng kế hoạch cấp phát/luân chuyển/thu hồi chứng chỉ, xác định ownership, metrics và sự cố phụ thuộc.
7. Kiểm thử phủ định để phát hiện plaintext hop, certificate giả/sai tên, downgrade, nhầm endpoint và truy cập sai quyền.

## 2. Mã hóa khi truyền bảo vệ gì và không bảo vệ gì?

**Encryption in transit** sử dụng giao thức/mã hóa thích hợp để bảo vệ dữ liệu **trong quá trình trao đổi giữa hai điểm**. Trong ứng dụng web và service-to-service, cơ chế thông dụng là TLS hoặc giao thức sử dụng TLS. Một kênh TLS được xác lập và xác minh đúng có thể cung cấp:

- **Confidentiality:** người quan sát trên đường truyền không dễ đọc nội dung ứng dụng được bảo vệ.
- **Integrity:** việc sửa trái phép bản ghi được bảo vệ sẽ bị phát hiện bởi cơ chế toàn vẹn của giao thức.
- **Peer authentication:** bên kết nối xác minh danh tính peer theo một nguồn tin cậy và hợp đồng định danh; TLS server authentication phổ biến, client authentication là tùy thiết kế.
- **Chống một số hình thức chèn, giả mạo và MITM trên đường truyền:** khi việc xác thực và quản lý khóa được thực hiện đúng.

| Câu hỏi bảo mật | TLS phù hợp giải quyết | Vấn đề còn lại |
|---|---|---|
| Người nghe trộm trên đường có đọc payload không? | Mã hóa bản ghi ứng dụng | Endpoint hợp lệ có thể đọc plaintext; log có thể ghi dữ liệu |
| Request có bị sửa trên đường không? | Bảo vệ toàn vẹn dữ liệu được truyền trong kênh | Endpoint/service nội bộ vẫn có thể tạo nội dung sai hoặc bị xâm nhập |
| Đang nói chuyện với ai? | Xác minh certificate/identity của peer theo cấu hình | Danh tính peer không chứng minh quyền trên từng report, tenant, API |
| URL/client IP có bị lộ không? | Bảo vệ nhiều nội dung ở lớp ứng dụng | Địa chỉ IP, kích thước lưu lượng, thời điểm và một số metadata vẫn có thể thấy |
| Payload được bảo vệ sau TLS termination? | Không tự động; mỗi kết nối có phạm vi riêng | Cần bảo vệ các hop tiếp theo và dữ liệu trong bộ nhớ/ở trạng thái lưu |
| Một user hợp lệ được đọc tài liệu B? | TLS không quyết định | Cần AuthN/AuthZ theo subject–action–resource–context |
| Process bị khai thác có thể lộ dữ liệu không? | Không thể ngăn nó dùng quyền đọc dữ liệu sau khi giải mã | Isolation, least privilege, secret hygiene, logging và kiểm soát hạ tầng |

**Mã hóa không đồng nghĩa phân quyền.** Một attacker có tài khoản hợp lệ có thể dùng HTTPS để gọi API sai quyền; nếu API thiếu authorization, nội dung trái phép vẫn được trả qua **một kênh được mã hóa hoàn toàn đúng**.

### 2.1. Mã hóa, xác thực và ủy quyền là ba lớp khác nhau

- **Mã hóa** bảo vệ dữ liệu khỏi người không có khóa trong phạm vi giao thức.
- **Xác thực (authentication)** xác minh peer hoặc principal là ai theo bằng chứng hợp lệ.
- **Phân quyền (authorization)** quyết định principal đó có thể làm hành động cụ thể trên tài nguyên nào và trong điều kiện nào.

Ví dụ: mTLS xác thực `report-worker` là workload đang gọi `document-service`. Service đích vẫn phải kiểm tra worker có được `document.export` trên dữ liệu tenant được yêu cầu hay không; một certificate không nên trở thành “thẻ truy cập mọi API”.

### 2.2. Chống lại ai?

Mô hình đe dọa hữu ích:

| Đối thủ / lỗi | Khả năng | Hệ quả nếu truyền không an toàn | Cách phòng vệ |
|---|---|---|---|
| Người quan sát mạng thụ động | Xem các gói tin qua một đoạn | Đọc thông tin đăng nhập, dữ liệu cá nhân, nội dung nghiệp vụ | TLS trên đoạn đó, bảo vệ endpoint |
| Kẻ có khả năng can thiệp đường truyền | Chuyển hướng, chèn/sửa/trả lại lưu lượng | Giả endpoint, sửa thao tác, đánh cắp token | TLS + kiểm tra tên/chứng chỉ, integrity, cơ chế ứng dụng cần thiết |
| Proxy hoặc hop nội bộ cấu hình sai | Kết thúc TLS rồi forward HTTP qua đường không phù hợp | Rò plaintext ở hop giữa | Sơ đồ trust boundary và re-encryption/kiểm soát mạng |
| Service hoặc proxy bị chiếm quyền | Có thể đọc dữ liệu tại chính endpoint | Plaintext, token và key lộ tại nơi xử lý | Phân tách quyền, hardening, hạn dữ liệu và giám sát |
| Người dùng có danh tính hợp lệ nhưng thiếu quyền | Gọi API qua HTTPS, sửa resource ID | Đọc chéo tenant nếu thiếu AuthZ | PEP và policy đối tượng, không dựa chỉ vào TLS |
| Operator thay endpoint hoặc CA không kiểm soát | Chỉnh trust config, certificate hoặc route | Kết nối tới peer không đúng, mở đường MITM | Quản trị trust store/CA, policy thay đổi và audit |

Threat model phải bao gồm **nơi plaintext xuất hiện**, **endpoint có thể bị chiếm** và **ai có thể sửa cấu hình xác thực peer**, không chỉ các packet trên Internet.

## 3. TLS hoạt động như thế nào ở mức kiến trúc?

**Transport Layer Security (TLS)** là giao thức bảo mật kênh phổ biến trong HTTPS và nhiều giao thức client–server khác. Theo mô hình khái quát:

1. Client kết nối tới server hoặc một endpoint đóng vai trò TLS.
2. Các bên thương lượng phiên bản và tham số được giao thức hỗ trợ.
3. Client xác minh danh tính server theo chứng chỉ/cơ chế xác thực và tên đích mong đợi.
4. Các bên thiết lập khóa phiên thông qua handshake.
5. Dữ liệu ứng dụng được gửi dưới dạng bản ghi/bản tin được bảo vệ bí mật và toàn vẹn.
6. Khi phiên kết thúc, khóa phiên/chính sách resumption được xử lý theo giao thức và cấu hình.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    C->>S: ClientHello: versions, cipher suites, key share,...
    S-->>C: ServerHello + handshake messages
    S-->>C: Certificate / proof of server identity
    C->>C: Validate chain, hostname, validity, policy
    C->>S: Key confirmation / handshake completion
    Note over C,S: Thiết lập khóa phiên và kênh đã xác thực
    C->>S: Protected application request
    S-->>C: Protected application response
```

Sơ đồ là **mô tả logic**, không phải thứ tự chính xác của tất cả bản tin trong mọi TLS version. Đặc biệt TLS 1.2 và TLS 1.3 khác nhau về handshake, cipher suite và cách xử lý chứng chỉ.

### 3.1. Chọn phiên bản và thuật toán

Trong một kiến trúc ứng dụng mới:

- Ưu tiên **TLS 1.3** khi hai đầu hỗ trợ; **TLS 1.2** với cấu hình hiện đại có thể cần cho khả năng tương thích.
- Loại bỏ các phiên bản giao thức lỗi thời và thuật toán/cipher suite bị đánh giá không an toàn; không xây hệ thống mới dựa vào SSL hoặc TLS đời cũ.
- Dùng triển khai TLS được duy trì và cấu hình phù hợp từ nền tảng/vendor thay vì tự sáng tạo thuật toán, lưu khóa hoặc handshake.
- Với TLS 1.2, kiểm soát nhóm cipher suite và key-exchange phù hợp, tránh lựa chọn không đáp ứng yêu cầu bảo mật hiện hành.
- Với TLS 1.3, các tham số mã hóa và handshake được thiết kế khác TLS 1.2; không sao chép tùy tiện tên/thiết lập cipher cũ vào cấu hình phiên bản mới.
- Không đưa kết nối nhạy cảm về plaintext để “hỗ trợ client cũ” khi chính sách yêu cầu kênh bảo mật.

**Forward secrecy (FS/PFS)** giảm khả năng việc lộ khóa dài hạn trong tương lai tự giải mã được các phiên đã thu thập trước đó, khi phiên thực sự dùng cơ chế trao đổi khóa bảo đảm tính chất đó và các khóa phiên không bị lộ. Không suy ra bảo đảm tuyệt đối nếu endpoint bị xâm nhập, dữ liệu bị log hoặc cấu hình resumption/PSK khác yêu cầu.

### 3.2. TLS không che giấu mọi metadata

Một người quan sát mạng vẫn có thể nhìn thấy địa chỉ IP và đặc điểm lưu lượng; thông tin tên miền có thể lộ qua DNS hoặc một số handshake tùy giao thức/triển khai. Công nghệ mã hóa một phần ClientHello (khi được hỗ trợ và cấu hình) có thể giảm một số metadata bị lộ, nhưng không phải mọi kết nối đều dùng nó.

Không tuyên bố “TLS làm ẩn toàn bộ người liên lạc, thời gian, kích thước và đích kết nối”. Nếu threat model yêu cầu bảo vệ metadata, cần đánh giá riêng.

## 4. Xác minh chứng chỉ: mã hóa tới đúng đầu bên kia

Một client có thể thiết lập kênh TLS tới một server sở hữu khóa phù hợp với **bất kỳ chứng chỉ nào mà client chấp nhận**. Nếu client tắt kiểm tra chứng chỉ hoặc xác minh tên, tính bí mật trước kẻ giả mạo đường truyền không còn được bảo đảm theo mục tiêu ban đầu.

### 4.1. Những điều cần kiểm tra

| Kiểm tra | Vì sao cần? | Lỗi thường gặp |
|---|---|---|
| **Chuỗi tin cậy** | Chứng chỉ được cấp/phê chuẩn bởi trust anchor phù hợp theo policy | Chấp nhận mọi chứng chỉ tự ký không kiểm soát |
| **Tên endpoint** | Chứng chỉ gắn với hostname/danh tính đích mà client dự định liên lạc | `skip hostname verification`; tin mọi cert cùng CA |
| **Hiệu lực thời gian** | Chứng chỉ chưa hết hạn và có hiệu lực theo thời gian | Bỏ qua expiry để tránh lỗi deploy |
| **Mục đích và điều kiện sử dụng** | Chứng chỉ/key usage/policy phù hợp vai trò server/client | Dùng cert không phù hợp hoặc mở rộng trust quá mức |
| **Trạng thái và thu hồi** | Xử lý việc certificate/key không còn đáng tin theo yêu cầu hệ thống | Không có kế hoạch revoke/rotation hoặc failover |
| **Trust store/CA ownership** | Ai được thêm CA, phát cert và sửa chính sách tin cậy? | Runtime có thể tự thêm CA của attacker |

Một chứng chỉ hợp lệ về chuỗi và tên chứng minh **peer có quyền sử dụng khóa tương ứng** theo ngữ nghĩa xác thực TLS, không chứng minh peer được quyền đọc/tác động mọi đối tượng nghiệp vụ.

### 4.2. Vì sao hostname validation quan trọng?

Giả sử client muốn kết nối tới `api.example.com` nhưng DNS hoặc routing bị can thiệp để trỏ sang một server khác. Nếu TLS client xác minh đúng tên và nguồn CA, server giả thông thường không thể đơn giản trình một chứng chỉ cho tên khác rồi được chấp nhận. Nếu client chỉ kiểm tra “có cert” mà bỏ hostname validation, kẻ tấn công có thể dùng cert khác được tin để khiến client gửi dữ liệu đến sai peer.

Một số hệ thống dùng workload identity trong SAN hoặc một định danh service không phải DNS; khi đó policy xác thực cần so khớp **đúng định danh dự kiến** theo giao thức. Không nên thay tên đích mong đợi bằng một giá trị tùy ý do caller gửi.

### 4.3. Anti-pattern: tắt xác minh peer trong production

```text
# Các lựa chọn minh họa cần tránh:
verifyServerCertificate = false
verifyHostname = false
insecureSkipVerify = true
trustAnyCertificate = true
```

Các tên trên chỉ là ký hiệu, không phải cấu hình chuẩn cho một thư viện. Nếu certificate sai hoặc hết hạn, **sửa cấu hình cấp phát, tên gọi, CA hoặc vòng đời chứng chỉ** thay vì biến kết nối thành “mã hóa tới bất kỳ ai”.

Một số công cụ hỗ trợ chế độ không xác minh để debug trong môi trường cô lập; chế độ đó không nên được xem là phương án vận hành cho dữ liệu production.

## 5. TLS termination: plaintext xuất hiện tại đâu?

Trong triển khai web, TLS có thể kết thúc ở CDN, load balancer, API gateway, reverse proxy hoặc tại service. **Termination** có nghĩa endpoint đó giải mã bản tin để xử lý/chuyển tiếp. Sau termination, mỗi kết nối downstream là **một kênh riêng** phải được đánh giá.

```mermaid
flowchart LR
    B["Browser"] -->|"TLS #1"| CDN["CDN / Edge"]
    CDN -->|"TLS #2"| LB["Load balancer"]
    LB -->|"TLS #3"| API["Business API"]
    API -->|"TLS #4"| DB[("Database")]
    API -->|"TLS #5"| W["Worker API"]
    CDN -. "Plaintext trong vùng xử lý edge" .-> E["Edge memory/config/logging"]
    LB -. "Plaintext trong vùng xử lý LB" .-> L["LB memory/config/logging"]
```

Các nhãn TLS #1–#5 là **các phiên/kênh độc lập**, không phải một phiên TLS kéo dài từ browser đến database. Mỗi nơi có thể đọc plaintext cần được tính là **trust boundary**, có identity/quyền, logging/secret hygiene và quyền quản trị tương ứng.

### 5.1. Mô hình triển khai

| Mô hình | Khi nào phù hợp | Cần cảnh giác |
|---|---|---|
| **TLS kết thúc tại application** | Cần service trực tiếp xác thực peer, ít thành phần nhìn thấy plaintext | Vận hành cert/key trên service, quản trị tải/scale |
| **TLS kết thúc tại gateway, HTTP tới service** | Chỉ trong phạm vi được đánh giá và cho phép theo threat model | Đoạn plaintext có thể mở rộng blast radius và không đáp ứng policy mã hóa mọi hop |
| **TLS termination + re-encryption** | Gateway cần L7 routing/WAF nhưng backend vẫn cần mã hóa | Gateway phải xác minh backend, không chỉ bật TLS một chiều |
| **TLS passthrough** | Muốn giữ TLS tới service đích, gateway định tuyến ít can thiệp | Mất một số chức năng L7 ở gateway; backend phải xác thực và vận hành TLS |
| **Service mesh mTLS** | Nhiều service cần workload identity và mã hóa hop nội bộ | Mesh chính sách/sidecar bị bypass, plaintext giữa app và proxy nếu có, quản trị CA |

**Không đánh giá bằng nhãn “end-to-end HTTPS” nếu đường kết thúc ở proxy và proxy có thể đọc nội dung.** Hãy định nghĩa chính xác “end” là endpoint nào: client → edge, client → service hay client → người nhận cuối cùng.

### 5.2. Trust boundary và quyền tại TLS terminator

Một reverse proxy có thể cần đọc URL/header để định tuyến. Điều đó không tự cho proxy quyền lưu body tùy ý hoặc xuất nội dung sang một analytics endpoint. Nếu proxy có quyền giải mã, cần:

- Chính sách truy cập và vận hành proxy.
- Bảo vệ private key/certificate và khả năng thay route.
- Giới hạn body/header logging và xử lý thông tin nhạy cảm.
- Quy trình cập nhật TLS config, kiểm thử chính sách upstream.
- Kênh và danh tính riêng khi proxy kết nối tới backend.

Một CDN hoặc WAF là một endpoint được cho phép quan sát/kiểm tra dữ liệu theo thiết kế, nhưng nó không phải “đường truyền mù” nếu thực hiện TLS termination.

## 6. Hop-by-hop TLS khác mã hóa ở lớp ứng dụng

**Hop-by-hop transport encryption:** Mỗi đoạn giữa các thành phần dùng TLS riêng. Điều này bảo vệ dữ liệu trên đường truyền giữa hai endpoint của đoạn đó, nhưng **mỗi endpoint giải mã được** và có thể chuyển tiếp nội dung đã xử lý.

**Application-layer end-to-end encryption (E2EE):** Dữ liệu ứng dụng được mã hóa sao cho chỉ những đầu nhận được chỉ định có thể giải mã theo mô hình khóa; các proxy trung gian có thể chuyển tiếp ciphertext mà không cần biết plaintext. Đây là một kiến trúc khác và có đánh đổi lớn về tìm kiếm, kiểm tra nội dung, khôi phục khóa và xử lý nghiệp vụ.

| Câu hỏi | Hop-by-hop TLS | Application E2EE |
|---|---|---|
| Proxy nhận biết nội dung? | Có thể, khi kết thúc TLS | Không nếu proxy không có khóa giải mã ứng dụng |
| Service nghiệp vụ xử lý plaintext? | Có, nếu service là một endpoint | Phụ thuộc nơi giữ khóa và cách xử lý được thiết kế |
| Dễ tích hợp WAF, routing L7, search? | Tương đối thuận tiện ở nơi termination | Có thể bị hạn chế nếu trung gian không nhìn thấy nội dung |
| Cần quản lý khóa tại đâu? | Mỗi endpoint/kênh TLS | Các chủ thể giải mã dữ liệu ứng dụng và lifecycle khóa |
| Ngăn server cuối đã bị chiếm đọc nội dung? | Không | Không nếu server đó là chủ thể được cấp khóa để giải mã |
| Thay thế authorization ở API? | Không | Không |

**Không mặc định E2EE là yêu cầu của mọi hệ thống.** Nhiều nghiệp vụ cần server xử lý nội dung. Hãy mô tả rõ dữ liệu phải được bảo vệ **trước bên quan sát nào** và endpoint nào có nhu cầu đọc. TLS nhiều hop có thể là giải pháp phù hợp nếu danh tính, phân quyền và trạng thái plaintext ở từng hop được kiểm soát.

## 7. mTLS: xác thực cả hai đầu nhưng vẫn phải phân quyền

Với TLS thông thường, **client chủ yếu xác minh server**; server có thể xác thực người dùng ở lớp ứng dụng bằng session/token. Với **mutual TLS (mTLS)**, server cũng yêu cầu và xác minh chứng chỉ của client, giúp xác thực danh tính client ở tầng kênh.

```mermaid
sequenceDiagram
    participant A as Service A (client)
    participant B as Service B (server)
    A->>B: TLS handshake + yêu cầu kết nối
    B-->>A: Server certificate / identity
    A->>A: Validate B: CA, name, validity, policy
    A->>B: Client certificate / proof of possession
    B->>B: Validate A: CA, identity, validity, policy
    Note over A,B: Encrypted authenticated service channel
    A->>B: request report.export cho report D
    B->>B: Authorize workload + delegated subject + D
    B-->>A: Response nếu action/resource hợp lệ
```

Sơ đồ mô tả hai vai trò xác thực logic; bản tin cụ thể khác theo phiên bản TLS. Việc mTLS thành công chỉ là **bằng chứng về principal ở kênh**, không phải giấy phép thao tác mọi dữ liệu.

### 7.1. Workload identity khác user identity

Một request từ `report-api` đến `report-worker` có thể có:

- `caller_workload=report-api`, được xác thực ở mTLS.
- `requested_by=user-A`, được ràng buộc bằng assertion/ủy nhiệm có nguồn.
- `action=report.export`, có thể khác quyền `report.read`.
- `resource=report-42`, có tenant, owner và trạng thái đáng tin.

Worker cần xét **quyền của workload được gửi job**, **quyền/ủy nhiệm của user hoặc job authority** và **quyền trên đúng resource**. Không nên cho một principal service được xác thực chọn bất kỳ `requested_by=admin` nào trong JSON để nâng quyền.

### 7.2. Phân biệt CA tin cậy và quyền được cấp

Một CA phát chứng chỉ cho các service có thể được tin để xác thực **danh tính service**, nhưng service A và service B vẫn có quyền nghiệp vụ khác nhau. Nếu server chỉ kiểm tra “cert có CA đúng” rồi cho mọi client gọi endpoint admin, **một workload thấp quyền được cấp certificate cũng có thể vượt mức**.

Do đó cần policy cụ thể: identity nào được gọi RPC nào, trên tenant/resource nào, trong điều kiện nào. Khi dùng service mesh, network-level authorization là lớp hữu ích; application policy vẫn cần xử lý quyền theo đối tượng mà mesh không biết.

### 7.3. Không chuyển tiếp private key để “tiện mTLS”

Private key của từng workload nên được cấp/lưu và giới hạn phạm vi phù hợp. Đừng mount chung một certificate/key quyền rộng vào mọi container, rồi kỳ vọng mTLS còn phân biệt được các workload. Certificate identity phải gắn với đúng workload hoặc nhóm được thiết kế, có lifecycle, rotation, revocation và audit theo mức rủi ro.

## 8. Kiểm kê giao thức: không phải kết nối nào cũng là HTTPS

Một hệ thống có thể có HTTPS ở giao diện web nhưng sử dụng nhiều giao thức ở backend. Kiến trúc bảo mật cần kiểm kê **từng client library, connection URI và channel**.

| Kênh | Cách bảo vệ thường gặp | Cần xác minh | Anti-pattern |
|---|---|---|---|
| **HTTP REST** | HTTPS (HTTP trên TLS) | URL `https`, TLS validation, redirect, backend hop | Gateway dùng TLS, upstream dùng HTTP ngoài phạm vi cho phép |
| **gRPC** | HTTP/2 qua TLS, hoặc transport bảo mật tương thích | Service identity/hostname, client credentials, policy RPC | `insecureChannel` trong production không được đánh giá |
| **WebSocket** | `wss://` (WebSocket qua TLS) | Xác thực handshake, origin/session, quyền theo message | Dùng `ws://` để truyền token hoặc dữ liệu riêng |
| **HTTP/3 / QUIC** | QUIC tích hợp TLS 1.3 và bảo vệ kênh ở lớp transport | Chính sách server/client, certificate, route và fallback | Nghĩ QUIC tự phân quyền hoặc giấu toàn bộ metadata |
| **Database** | Driver DB qua TLS với xác minh peer | CA/name, cấu hình driver, DB identity, chứng chỉ | Bật “SSL enabled” nhưng không kiểm tra certificate |
| **Redis/cache** | TLS nếu sản phẩm/triển khai hỗ trợ, kèm ACL | Certificate và quyền lệnh/key, mật khẩu/token | `redis://` plaintext gửi session/token qua mạng cần bảo vệ |
| **Message broker** | TLS, có thể kết hợp mTLS hoặc cơ chế xác thực client | Broker identity, topic/queue ACL, producer/consumer identity | Broker nội bộ có kết nối rõ + mọi producer được publish mọi topic |
| **MQTT** | MQTT trên TLS ở deployment hỗ trợ | Broker certificate, client identity, quyền topic | Dùng device ID tự khai như quyền publish |
| **SMTP/IMAP** | TLS trực tiếp hoặc STARTTLS theo ngữ nghĩa giao thức | Chính sách yêu cầu TLS, chứng chỉ và hỗ trợ peer | Tự fallback về cleartext khi STARTTLS không có |
| **Object storage/API** | HTTPS/TLS từ client đến object endpoint | Hostname, signed request/capability, quyền bucket/object | Private bucket nhưng dùng HTTP qua proxy ngoài phạm vi tin cậy |
| **Custom TCP** | TLS hoặc giao thức bảo mật được thiết kế/kiểm chứng | Peer identity, framing, lỗi và vòng đời khóa | Tự XOR/encode payload rồi gọi là encryption |

Không nên giải quyết bằng cách thêm TLS “ở mỗi chỗ có chữ TCP” mà không phân tích **endpoint có thể đọc plaintext, danh tính peer, dữ liệu nhạy cảm và chính sách failover**. Nhưng với dữ liệu xác thực hoặc bí mật qua trust boundary, cần có kênh được bảo vệ phù hợp và bằng chứng rõ.

### 8.1. Ví dụ PostgreSQL: “kết nối có TLS” khác “đã xác minh đúng server”

Một ứng dụng PostgreSQL có thể có các chế độ SSL khác nhau; `sslmode=verify-full` có mục đích yêu cầu xác minh chứng chỉ và hostname phù hợp, trong khi chỉ “yêu cầu encryption” **không nhất thiết tương đương xác minh endpoint**. Chi tiết chính xác phụ thuộc driver và môi trường.

```text
# Ví dụ cấu hình khái niệm dành cho client PostgreSQL hỗ trợ tham số này.
host=db.internal.example
port=5432
sslmode=verify-full
sslrootcert=/path/to/approved-ca.crt

# Cần thêm xác thực database, role ít quyền và quyền dữ liệu:
# TLS không tự bảo đảm query chỉ trả đúng tenant.
```

Nếu chứng chỉ server dùng tên khác với tên DNS mà client gọi, **sửa SAN/DNS/định danh và trust configuration**. Không chuyển sang chế độ bỏ hostname check để “giải quyết” lỗi tên trong production.

Khi dùng proxy database, cần xem client xác minh **proxy hay database**, proxy kết nối tới database bằng kênh nào, và proxy có quyền đọc plaintext/credential hay không.

### 8.2. Broker và queue: mã hóa không chứng minh job hợp lệ

Một kết nối `producer → broker` được mã hóa có thể ngăn kẻ nghe trộm đọc job trên đường truyền. Nhưng broker vẫn cần xác thực producer, phân quyền topic, giới hạn message và consumer; worker vẫn phải kiểm tra tính hợp lệ của job.

```text
TLS: ai có thể đọc/sửa packet trên đường?
Broker ACL: producer/consumer nào được publish/subscribe topic nào?
Application AuthZ: job có đúng actor/action/resource/tenant/state không?
Idempotency: job hợp lệ có bị thực thi lặp trái chính sách không?
```

Một message `{"authorized": true}` trong queue nội bộ **không trở thành giấy phép bất biến** chỉ vì cả hai kết nối tới broker dùng TLS.

### 8.3. STARTTLS và nâng cấp từ plaintext

Một số giao thức cho phép bắt đầu kết nối không mã hóa rồi thương lượng nâng cấp sang TLS (*STARTTLS*). Nếu kênh ban đầu có thể bị can thiệp và ứng dụng tự coi “không hỗ trợ STARTTLS” là lý do gửi credential qua plaintext, attacker trên đường có thể tạo rủi ro downgrade tùy giao thức/triển khai.

Với đường truyền **bắt buộc phải mã hóa**, cần cấu hình **TLS bắt buộc**, xác minh certificate/peer và xử lý lỗi nếu không thể nâng cấp, không để việc nâng cấp chỉ là tùy chọn không được giám sát.

## 9. HTTPS ở trình duyệt: không chỉ bật port 443

Trong ứng dụng web, TLS cần đi cùng **chính sách dùng HTTPS nhất quán** cho trang, API, media, đăng nhập và thao tác nhạy cảm.

### 9.1. Chuyển hướng từ HTTP và HSTS

Một web server có thể chuyển `http://` sang `https://`, nhưng request HTTP ban đầu vẫn không được TLS bảo vệ; trong một số threat model, đường chuyển hướng này có thể bị can thiệp. **HTTP Strict Transport Security (HSTS)** cho phép trình duyệt hỗ trợ ghi nhận yêu cầu chỉ sử dụng HTTPS cho host theo thời hạn/chính sách đã phát hành qua kênh hợp lệ. Cơ chế preload, khi được áp dụng đúng, có thể giúp tránh một phần khoảng trống lần truy cập đầu.

Các điểm review:

- HSTS phải được thiết lập qua HTTPS và vận hành phù hợp với toàn bộ hostname/subdomain có liên quan.
- Chọn `max-age` và `includeSubDomains` dựa trên khả năng vận hành thực tế; thay đổi/chuyển đổi tên miền cần kế hoạch.
- HSTS chỉ có hiệu lực với các client hỗ trợ chính sách đó, không thay kiểm tra TLS ở mobile app, backend library hoặc worker.
- Việc redirect không được làm rò dữ liệu nhạy cảm từ URL/query, cookie hoặc referrer ở lần truy cập không được bảo vệ.

### 9.2. Mixed content và subresource

Trang HTTPS nhưng tải script, media hoặc tài nguyên khác từ URL HTTP có thể tạo rủi ro, đặc biệt nếu nội dung có khả năng thực thi hoặc ảnh hưởng DOM. Browser có cơ chế xử lý mixed content khác nhau theo loại tài nguyên; không nên dựa vào giả định trình duyệt “luôn sửa giúp”.

Cần kiểm tra toàn bộ link/subresource và các đoạn **WebSocket `ws://`**, endpoint analytics, file upload, redirect và deep link. Client code không nên tự downgrade để tương thích.

### 9.3. Cookie và token

TLS bảo vệ cookie/token **trên đoạn truyền**, nhưng không tự chặn XSS, CSRF, log lộ token hoặc quyền truy cập sai phía server. Với session cookie, các thuộc tính bảo vệ như `Secure`, `HttpOnly` và `SameSite` được cấu hình phù hợp với luồng nghiệp vụ:

- `Secure` giới hạn cookie chỉ gửi qua kết nối bảo mật theo quy tắc browser.
- `HttpOnly` làm cookie không trực tiếp truy cập được qua API JavaScript thông thường, giảm một số đường lấy session qua script.
- `SameSite` giúp giảm một số rủi ro request xuyên site, nhưng không thay xác minh CSRF khi cần.

Không đặt access token vào query string nếu không cần: query có thể vào history, referer, proxy logs và analytics. HTTPS **không ngăn mọi endpoint hợp lệ ghi log chính dữ liệu đã nhận**.

## 10. TLS handshake hoàn tất không phải điều kiện đủ cho request nhạy cảm

Giả sử API nhận một kết nối TLS từ user A. TLS có thể xác minh server đối với client; API có thể xác thực user A qua token. Nhưng thao tác `POST /tenants/B/exports` vẫn đòi:

```text
principal: user-A, đã xác thực theo nguồn phù hợp
action: tenant.export
resource: tenant-B và tập báo cáo cụ thể
context: quyền hiện hành, trạng thái, chính sách hạn dữ liệu
decision: VALID_ALLOW đúng scope và thời điểm
```

Ngược lại, một kênh mTLS có chứng chỉ `invoice-worker` không cho phép worker tự sửa IAM. **Danh tính được xác thực ở kênh chỉ là một thuộc tính đầu vào cho AuthZ**.

### 10.1. Không tự tin claim qua proxy/header

Một gateway có thể đưa `X-User-Id` hoặc `X-Authenticated-Principal` xuống backend. Những header này chỉ có ý nghĩa nếu:

- Gateway đã xác minh identity, không sao chép giá trị do client tự khai.
- Gateway xóa/ghi đè header trùng tên từ bên ngoài.
- Backend xác minh kênh/nguồn assertion hoặc ngăn đường gọi trực tiếp không được ủy quyền.
- Backend vẫn kiểm tra quyền theo **action/resource/context**.

Mã hóa kết nối từ gateway tới backend **không tự xác thực user claim do client đặt** nếu gateway không làm đúng bước xử lý nguồn dữ liệu.

### 10.2. Confused deputy trên kênh đã mã hóa

```text
low-privilege-service --mTLS--> high-privilege-service
request: {"action":"export_all", "tenant":"B", "asUser":"admin"}
```

Kênh có thể bảo mật hoàn toàn trước nghe trộm, nhưng service quyền cao vẫn trở thành *confused deputy* nếu tin `asUser` hoặc `tenant` do caller tự khai. Cần workload policy, ủy nhiệm có phạm vi và giới hạn quyền DB/storage của service có quyền cao.

## 11. Downgrade và fail-secure: tuyệt đối không dùng plaintext làm đường cứu hộ vô điều kiện

Một số đoạn code có logic:

```text
try:
    connectTls("report-service")
catch certificate_error:
    connectHttp("report-service")  # anti-pattern
```

Điều này biến một lỗi bảo mật thành **đường bypass**. Nếu client được cấu hình phải xác minh peer qua TLS, một lỗi certificate không chứng minh rằng “server đáng tin nhưng hết hạn”, và việc fallback plaintext có thể mở đường cho attacker.

### 11.1. Ma trận lỗi và cách xử lý

| Lỗi | Fallback không an toàn | Hướng xử lý |
|---|---|---|
| Certificate hết hạn | `verify=false` hoặc dùng HTTP | Rotation/renewal, từ chối/đưa tác vụ vào trạng thái chờ |
| Hostname không khớp | Tắt hostname validation | Sửa SAN, DNS, service discovery hoặc identity expectation |
| CA không được tin | Chấp nhận toàn bộ trust store bất kỳ | Phân phối CA đúng qua control plane có thẩm quyền |
| TLS version không thương lượng được | Bật giao thức lỗi thời hoặc plaintext | Nâng cấp tương thích/cấu hình chính sách; không tự hạ mức |
| mTLS client cert lỗi | Bỏ client authentication cho đường nội bộ | Sửa identity/cert lifecycle, từ chối nếu chưa đủ điều kiện |
| PDP/IdP không sẵn sàng | “Có TLS nên cho qua” | TLS không thay quyết định quyền; `UNKNOWN/ERROR` không là `ALLOW` |
| TLS terminate gateway bị lỗi | Cho client gọi thẳng backend HTTP | Kênh dự phòng được thiết kế với bảo vệ tương đương |
| Proxy upstream lỗi | Tự đổi sang URL IP không xác minh tên | Dùng đích dự phòng được ủy quyền và xác minh peer đúng |
| Certificate bị nghi lộ khóa | Tiếp tục dùng vô thời hạn | Quy trình rotate/revoke, điều tra và giới hạn phạm vi |
| Queue broker TLS unavailable | Publish job nhạy cảm vào broker plaintext không được đánh giá | Backpressure/retry có hạn, trạng thái chờ hoặc từ chối |

**Fail secure** bảo đảm sự cố không biến thành quyền/kênh yếu hơn một cách âm thầm. Đối với hệ thống nghiệp vụ, có thể chuyển job sang `PENDING`, trả lỗi có kiểm soát, dùng endpoint dự phòng đã được xác minh và có quyền tương đương.

### 11.2. Vì sao “đã trong VPC” không phải một fallback TLS mặc định?

Network segmentation có thể giảm phơi nhiễm và là một lớp phòng vệ. Tuy nhiên, nếu chính sách yêu cầu mã hóa trên đường truyền, **việc ở private network không làm yêu cầu đó mất hiệu lực**. Phân đoạn và TLS giải các loại đe dọa khác nhau; không tự đánh đổi bằng một `if isInternal: skipTls`.

## 12. Certificate/key lifecycle: bảo mật kênh còn phụ thuộc vận hành

Một hệ thống có thể dùng cấu hình TLS hợp lý hôm nay nhưng mất khả dụng hoặc mở bypass khi cert hết hạn, trust root bị thay sai hoặc workload dùng chung private key.

Vòng đời cần thiết kế từ đầu:

1. **Issuance:** Ai được yêu cầu cấp cert, chứng minh identity nào và dùng cho mục đích gì?
2. **Distribution:** Certificate, CA bundle và private key đến đúng service qua đường có kiểm soát nào?
3. **Storage:** Key có bị nằm trong source code, image, log, bản sao backup không cần thiết?
4. **Activation:** Reload/cập nhật cert có làm service đọc bản nửa cũ/nửa mới không; các kết nối đang sống xử lý thế nào?
5. **Rotation:** Tần suất, overlap thời gian và khả năng không gián đoạn; ai chịu trách nhiệm?
6. **Revocation/compromise:** Khi nghi lộ key hoặc rút quyền workload, làm sao loại bỏ trust và phiên/capability liên quan?
7. **Observability:** Cảnh báo trước hạn, lỗi handshake, certificate mismatch và chênh version?
8. **Decommission:** Thu hồi role/cert, xóa key không cần, loại trust anchor cũ và đường kết nối legacy.

### 12.1. Public CA và private CA

| Chọn nguồn phát chứng chỉ | Lợi ích | Rủi ro cần quản lý |
|---|---|---|
| **CA công khai được client tin** | Thuận tiện cho HTTPS tới trình duyệt/client phổ biến | Kiểm soát tên miền, cấp phát/renewal, private key và CA trust |
| **Private CA theo tổ chức** | Có thể xác thực workload nội bộ và policy issuance riêng | Phân phối trust root, vận hành CA, scope, thu hồi và phân đoạn |
| **Service mesh identity CA** | Cấp identity động cho workload và tự động rotation tùy sản phẩm | Control plane/identity mapping, bypass sidecar, quyền CA, mesh config |
| **Pinning một tập key/cert** | Có thể giảm một số rủi ro CA trust trong threat model phù hợp | Dễ gây outage/khó rotation nếu thiếu backup pin và quy trình cập nhật |

**Pinning không phải mặc định bắt buộc cho mọi ứng dụng.** Với trình duyệt và hệ thống phân tán, pinning triển khai không đúng có thể tạo sự cố khó khôi phục; cần đánh giá mục đích, khả năng rotation, quyền điều khiển client và chính sách trust store. Không “pin cứng” một cert duy nhất rồi không thể thay khi hết hạn.

### 12.2. Thu hồi chứng chỉ không luôn là tức thời

Chứng chỉ có thể bị thu hồi, nhưng khả năng thực thi thu hồi phụ thuộc client, protocol, nguồn trạng thái, cấu hình và việc dùng các phiên/kết nối còn sống. Không được hứa “vừa revoke là mọi request trên mọi client lập tức dừng” nếu chưa kiểm chứng.

Với hệ thống cần thu hồi nhanh, cân nhắc cert sống ngắn, rotation, policy workload tại PEP, hạn phiên và cơ chế chặn danh tính/credential ở service đích; đánh giá riêng các token và quyền ứng dụng vẫn còn hiệu lực.

### 12.3. Không mount chung một private key toàn cluster

Một private key chung cho nhiều workload khiến khó phân biệt identity và làm tăng phạm vi khi key lộ. Quyền cấp phát chứng chỉ và secret phải theo workload/tác vụ. Một service bị chiếm không nên có quyền lấy khóa của CA hoặc cấp chứng chỉ cho principal khác.

**Lưu ý:** Tự động hóa cert là tốt khi quyền issuer, identity source và đường triển khai được kiểm soát; automation sai quyền có thể tự trở thành điểm tập trung rủi ro.

## 13. Service mesh và Kubernetes: mã hóa east–west cần được chứng minh

Trong nhiều kiến trúc microservice, lưu lượng **north–south** là client tới gateway, còn **east–west** là kết nối service-to-service bên trong cluster. Một service mesh có thể hỗ trợ mTLS, workload identity, policy và rotation tự động, nhưng **sự tồn tại của mesh không đủ bảo đảm mọi đường đều đi qua mTLS**.

### 13.1. Các đường có thể bị bỏ sót

- Container ứng dụng nói chuyện với local proxy qua loopback hoặc Unix socket theo một cơ chế riêng; nếu app và proxy không nằm trong cùng ranh giới tin cậy, cần đánh giá đoạn này.
- Một pod/service có thể có đường kết nối không đi qua sidecar, hoặc một loại workload/job không được enroll vào mesh.
- Mesh có chế độ cho phép plaintext để migration; cấu hình này dễ bị giữ lại lâu hơn dự định.
- Ingress/egress gateway terminate TLS, sau đó forward tới hạ tầng ngoài mesh bằng một channel khác.
- Service có thể kết nối trực tiếp database, cache, broker hoặc cloud API không được mesh quản lý.
- Một certificate/workload identity có thể hợp lệ nhưng mesh policy quá rộng, ví dụ mọi service được gọi endpoint admin.
- Quyền quản trị mesh/control plane/CA có thể bị lạm dụng để phát chứng chỉ hoặc sửa route.

### 13.2. Cấu hình theo các tính chất cần kiểm chứng

```text
Required properties:
  M1. Sensitive service-to-service links require authenticated encryption.
  M2. Both endpoints verify expected workload identities.
  M3. Non-mesh and legacy clients cannot silently use plaintext.
  M4. mTLS identity does not bypass application authorization.
  M5. Workload credentials do not grant control-plane authority.
  M6. Telemetry detects handshake errors, plaintext bypass and policy drift.
```

Không nên tin rằng `meshEnabled=true` là một chứng chỉ bảo đảm. Cần dùng **kiểm thử kết nối thực tế** giữa các workload được phép và không được phép, xác minh nguồn, certificate, identity, mã hóa và permission.

### 13.3. Mối quan hệ với network policy

Mạng có thể chặn đường không cần đến. TLS/mTLS có thể bảo vệ kênh và peer khi đường được phép tồn tại. PEP ở ứng dụng/DB có thể kiểm tra action/resource. **Ba lớp bổ sung nhau**:

| Lớp | Điều kiện | Không thay thế |
|---|---|---|
| Network segmentation | Source được kết nối tới destination/port nào? | Xác thực peer hoặc quyết định nghiệp vụ |
| TLS/mTLS | Kênh có bảo mật, peer được xác minh không? | Phân quyền trên tài nguyên hoặc nội dung message |
| Application/DB authorization | Actor được làm action trên resource cụ thể không? | Mã hóa packet trên đường hoặc hạn đường mạng |

Một service chỉ đọc trạng thái job không cần credential có quyền thay policy của broker. Một endpoint quản trị nằm trong private subnet vẫn phải có xác thực và phân quyền riêng.

## 14. Case study: báo cáo khách hàng trong SaaS đa tenant

Xét một nền tảng quản lý báo cáo của các tenant A, B, C:

```text
Browser -> Edge -> Gateway -> Report API -> Report DB
                           |
                           +-> Job Broker -> Export Worker -> Private Result Storage
                           |
                           +-> Metadata/Policy Service

Support Tool -> Internal Report API
CI/CD + IAM -> Gateways, certificates, network policies, key stores
```

### 14.1. Các giả định triển khai ban đầu

1. Browser dùng HTTPS tới Edge, nhưng Edge chuyển HTTP tới Gateway vì “đều ở mạng riêng”.
2. Gateway gọi Report API bằng TLS nhưng tắt hostname verification vì DNS nội bộ dùng alias khác SAN.
3. Report API dùng DB connection có encryption nhưng chưa xác minh certificate của DB.
4. Export Worker được kết nối tới broker plaintext qua subnet nội bộ.
5. Support Tool dùng mTLS với Internal Report API; API coi mọi certificate do CA công ty cấp là quyền `export_all`.
6. Object storage private nhưng kết quả xuất được download qua proxy dùng HTTP và URL dài hạn.
7. Tất cả pod dùng chung một certificate client/key và credential DB.
8. Khi CA bundle chưa cập nhật, deployment tắt kiểm tra chứng chỉ tạm thời để tránh downtime.

**Bất biến kiến trúc:**

```text
S1. Dữ liệu riêng tư và credential đi qua trust boundary bằng channel bảo mật.
S2. Mỗi channel xác minh đúng peer, không phải bất kỳ endpoint có certificate.
S3. TLS termination và plaintext location được mô tả đầy đủ.
S4. Workload và user không có quyền đọc/xuất tenant ngoài scope.
S5. Không có fallback từ TLS lỗi sang plaintext hoặc verify=false.
S6. TLS/cert rotation không mở đường bypass khi failover hoặc triển khai.
S7. Runtime không thể tự thay CA/IAM/network policy cấp cho mình.
```

### 14.2. Thiết kế lại theo ranh giới

```mermaid
flowchart TD
    U["Browser/user"] -->|"HTTPS: validate edge cert"| EDGE["Edge TLS endpoint"]
    EDGE -->|"TLS: validate gateway identity"| GW["Gateway/PEP"]
    GW -->|"mTLS/TLS: verify report API"| API["Report API: AuthN/AuthZ"]
    API -->|"TLS: verify DB identity"| DB[("Tenant-scoped DB")]
    API -->|"TLS + producer auth/ACL"| Q["Broker"]
    Q -->|"TLS + consumer auth/ACL"| W["Export Worker + job PEP"]
    W -->|"TLS: verify object endpoint"| S["Private Result Storage"]
    U -->|"HTTPS + download AuthZ"| DL["Download PEP"]
    DL -->|"TLS"| S
    IAM["Identity / CA / Policy control plane"] --> GW
    IAM --> API
    IAM --> W
```

**Tại mỗi cạnh, cần ghi một hợp đồng:**

| Cạnh | Dữ liệu nhạy cảm | Xác thực peer | Quyền nghiệp vụ cần giữ |
|---|---|---|---|
| Browser → Edge | Session cookie, token, dữ liệu báo cáo | Browser xác minh Edge hostname/certificate | User đọc đúng report |
| Edge → Gateway | User context, headers, request body | Edge xác minh đúng gateway identity | Không tin header user do client tự khai |
| Gateway → API | Principal assertion, report ID | Workload/kênh đúng peer | API PEP theo user/action/report/tenant |
| API → DB | Query, row dữ liệu, credential DB | DB certificate/endpoint xác minh | DB role, điều kiện tenant/RLS nếu phù hợp |
| API → Broker | Job ID, actor/scope, metadata | Broker certificate và client auth khi phù hợp | Producer ACL, scope job không thể giả |
| Broker → Worker | Job payload và result refs | Worker xác minh broker | Job PEP lúc thực thi, idempotency |
| Worker → Storage | Report output và object metadata | Storage endpoint đúng | Credential ghi object giới hạn |
| Download PEP → Storage | Token/URL có hạn, dữ liệu kết quả | TLS tại điểm tải và backend | Chỉ đúng user/capability được tải |
| Support → Internal API | Phiên support và báo cáo | Client/service identity đúng | Scope/ticket/tenant, audit |

### 14.3. Những điểm cần sửa ngoài TLS

- **Gateway:** Không chuyển tiếp header principal tự khai; chỉ khẳng định thuộc tính đã xác minh qua kênh tin cậy.
- **Report API:** Không coi mTLS identity `support-tool` là quyền xuất toàn bộ dữ liệu; cần chính sách theo nhân viên, phiên và tài nguyên.
- **Broker:** Kênh TLS không thay producer/consumer ACL và chống replay.
- **DB:** Kênh TLS không thay least privilege; worker không cần DB owner/superuser.
- **Storage:** Private object, link tải được cấp/giới hạn đúng phạm vi và thời hạn.
- **CA/IAM:** Control plane có owner, review, rotation và không được truy cập bởi workload chỉ thực hiện báo cáo.

**Bài học:** “Mã hóa mọi hop” là một phần thiết kế an toàn, nhưng một hệ thống mã hóa hoàn chỉnh vẫn có thể vi phạm dữ liệu nếu **quyền và danh tính** ở từng hop được suy diễn sai.

## 15. TLS resumption, early data và replay

TLS có cơ chế **resumption** để giảm một số chi phí thiết lập kết nối. Một số triển khai TLS 1.3 hỗ trợ gửi **early data (0-RTT)** trong điều kiện nhất định; early data có những giới hạn bảo mật, nổi bật là nguy cơ **replay** trong các mô hình/triển khai có hỗ trợ.

### 15.1. Không coi 0-RTT là tương đương request bình thường

Nếu một API `POST /payments/refund` có side effect tài chính, thiết kế không nên tự chấp nhận dữ liệu 0-RTT mà không có cơ chế thích hợp chống replay và kiểm soát nghiệp vụ. Một số hệ thống có thể chọn **không dùng early data cho thao tác tạo side effect**, hoặc chỉ dùng khi operation có đặc tính/idempotency đã được chứng minh.

| Loại thao tác | Cần đánh giá khi có early data |
|---|---|
| Đọc dữ liệu không nhạy cảm, idempotent theo hợp đồng | Có thể đánh giá sử dụng nếu giao thức, state và quyền phù hợp |
| Tạo đơn hàng, hoàn tiền, cấp quyền | Cần ngăn replay/side effect trùng; thường tránh xử lý sớm nếu chưa có giải pháp |
| Truy cập dữ liệu có quyền theo phiên | Cần xem quyền và ngữ cảnh ở thời điểm request thực sự được xử lý |
| Ghi event hoặc queue message | Cần operation ID, idempotency, state transition và xác minh nguồn |

**Idempotency key không phải quyền truy cập.** Nó có thể giúp tránh tác dụng lặp của một request hợp lệ, nhưng không thay AuthZ hoặc yêu cầu cơ chế replay safety ở cả đường mạng và ứng dụng.

### 15.2. Khóa phiên và forward secrecy

TLS 1.3 với các cơ chế trao đổi khóa phù hợp có thể cung cấp forward secrecy cho dữ liệu trong những điều kiện cụ thể. Một số phương thức PSK/resumption và sự lựa chọn key exchange có đặc tính khác nhau. Không nên ghi trong ADR rằng **mọi** dữ liệu của **mọi** phiên TLS đều có PFS tuyệt đối mà không xem cấu hình thực tế, tình trạng key và chế độ bắt tay/early data.

Điều hữu ích cho kiến trúc là xác định **yêu cầu về rủi ro lộ khóa dài hạn**, chính sách thời hạn khóa, mô hình tin cậy và việc dùng các mode được triển khai.

## 16. Encryption in transit khác encryption at rest và data minimization

Một số tổ chức kiểm tra “đã mã hóa” bằng một checkbox duy nhất. Cần tách:

| Giai đoạn | Ví dụ | Biện pháp chính |
|---|---|---|
| **In transit** | Browser → Gateway; API → DB; Worker → Broker | TLS hoặc kênh truyền được bảo vệ tương đương, xác minh peer |
| **In use** | API xử lý báo cáo trong memory | Access control, process isolation, secret handling, hạn plaintext |
| **At rest** | Database files, object storage, backup | Mã hóa lưu trữ/khóa, ACL, backup và retention |
| **In logs/observability** | Header, traces, error dumps | Giảm dữ liệu, redaction tại nguồn, phân quyền và retention |
| **Khi xuất cho bên nhận** | Signed URL, file export, đối tác | AuthZ cho người nhận, TLS tại đường tải, hạn scope/TTL |

TLS bảo vệ dữ liệu **trong kênh**, không tự bảo vệ nội dung khi nằm trong log, heap dump, file tạm, bản sao backup hoặc admin console. Nếu một reverse proxy log `Authorization` header hoặc full request body, dữ liệu có thể bị lộ dù mọi hop đều dùng TLS.

### 16.1. Dữ liệu thừa đi qua kênh đã mã hóa vẫn là rủi ro

Một service chỉ cần tổng số tài liệu không nên nhận toàn bộ dữ liệu cá nhân của từng user. **Data minimization** giảm hậu quả nếu endpoint hợp lệ bị xâm nhập và giảm lượng thông tin nhạy cảm cần luân chuyển.

Trong thiết kế:

```text
Better:
  analytics-service <- {tenant, period, aggregate_count}

Avoid if unnecessary:
  analytics-service <- full_user_records + session_tokens + raw_documents
```

**Mã hóa đường truyền không phải giấy phép chia sẻ dữ liệu ngoài mục đích**.

## 17. Quản trị cấu hình TLS như một phần của control plane

Thay certificate, CA trust, upstream route và mức xác minh TLS có thể làm thay đổi **ai được xem plaintext** và **peer nào được tin**. Vì vậy những cấu hình này là tài sản control plane, không chỉ “tuning mạng”.

| Quyền cấu hình | Hệ quả nếu dùng sai | Hướng kiểm soát |
|---|---|---|
| Sửa trust store hoặc private CA | Mở trust tới cert do bên không được ủy quyền cấp | Role theo nhiệm vụ, approval, audit/version |
| Tắt certificate verification | Cho kết nối tới peer giả | Policy-as-code chặn cấu hình này cho production |
| Đổi backend URL | Chuyển dữ liệu sang endpoint không phù hợp | Allowlist đích, kiểm tra identity, change review |
| Sửa TLS minimum version | Mở protocol yếu hoặc làm client lỗi | Compatibility matrix và kiểm thử pre-deploy |
| Thay cert/key của gateway | Rủi ro outage hoặc lộ khóa | Secret store, automation/rotation, validation |
| Bật HTTP debug listener | Có thể tạo đường plaintext ngoài ý định | Không mở production hoặc giới hạn chặt theo threat model |
| Chỉnh mesh policy từ STRICT sang permissive | Có thể tạo đường bypass mTLS | Change control, drift detection và test bất biến |
| Cho workload ghi cấu hình IAM/CA | Process bị chiếm có thể tự cấp trust cho mình | Tách quyền runtime khỏi administration |

### 17.1. Configuration validation

Một pipeline có thể kiểm tra các thuộc tính:

```text
assert every sensitive connection has approved transport policy
assert peer identity verification is enabled
assert allowed protocol versions satisfy configured baseline
assert no production insecureSkipVerify or insecureChannel
assert TLS termination points are documented
assert privileged workloads cannot edit trust roots at runtime
assert test evidence exists for plaintext downgrade rejection
```

Đây là **pseudo-policy**, không thay việc xác minh kết nối thực, và không nên chỉ dò chuỗi config: hạ tầng có thể thay đổi route qua ingress/proxy hoặc bắt tay theo cấu hình client khác với mong đợi. Kiểm thử ở runtime và quan sát mạng sẽ bổ sung cho static checks.

## 18. Quan sát vận hành mà không làm lộ dữ liệu

Khi kênh bảo mật lỗi, đội ngũ cần biết nguyên nhân: phiên bản không tương thích, cert sai tên, CA không đúng, hết hạn, trust drift hoặc sự cố DNS. Telemetry phải cung cấp **tín hiệu có ích** mà không thu thập plaintext/secret.

### 18.1. Các metric và sự kiện nên xem xét

- Tỷ lệ handshake thành công/thất bại theo service pair và route.
- Phân loại lỗi: expired, unknown CA, hostname mismatch, protocol mismatch, client certificate rejected.
- Ngày hết hạn certificate/CA, trạng thái rotation và các instance vẫn dùng cert cũ.
- Tỷ lệ kết nối mTLS/TLS so với đường ngoài chính sách, và số lượng plaintext hop còn được phát hiện.
- Policy version của mesh/gateway/service discovery; thay đổi bất thường trong CA trust store.
- Latency handshake, CPU và connection reuse, timeout/retry/circuit-breaker theo mục tiêu dịch vụ.
- Sự kiện fail-open bị chặn, cấu hình TLS bị hạ mức, route legacy được sử dụng.

**Không cần log private key, raw access token, session cookie, toàn bộ payload hoặc full certificate chain chứa dữ liệu riêng không cần thiết** để có metric vận hành. Với log certificate, hạn chế trường định danh và retention theo chính sách.

### 18.2. Cảnh báo, SLO và rollback

Certificate hết hạn có thể gây outage lớn; đưa expiry/rotation vào operational ownership và thử trước khi rollout. Tuy nhiên, một bản rollback khôi phục cert/key cũ **không nên** tự khôi phục một cấu hình đã bị thu hồi do lộ khóa.

Mục tiêu khả dụng không nên được đạt bằng cách thay `TLS required` thành `plaintext accepted`. Thay vào đó, chuẩn bị cấp phát dự phòng, overlap cert đúng kiểm soát, quy trình rotate và đầu nhận hợp lệ.

## 19. Đánh đổi: TLS ở đâu, xác thực peer đến mức nào?

Giải pháp tốt nhất không nhất thiết là “thêm một proxy TLS nữa” hoặc “đưa toàn bộ TLS vào ứng dụng”. Cần lựa chọn theo trust boundary, vai trò của các endpoint và rủi ro phần plaintext xuất hiện.

### 19.1. Mẫu đánh giá một đường truyền

Với mỗi kết nối, ghi:

```text
Link:             report-api -> postgres
Data:             query + customer rows + DB credentials
Source identity:  report-api workload
Expected peer:    approved-db-service-name
Network boundary: app network -> data network
Transport:        TLS with server identity validation
Authorization:    DB role scoped to report operations
Termination:      DB endpoint or approved DB proxy
Key owner:        PKI/DB platform teams
Failure:          reject connection, no plaintext fallback
Rotation:         certificate schedule, tested failover
Evidence:         runtime handshake tests + DB access test
```

Đó là ví dụ định hướng, không phải cấu hình chung cho mọi driver. Giá trị chính là **không bỏ qua identity, plaintext endpoint, quyền dữ liệu hoặc hành vi khi lỗi**.

### 19.2. So sánh phương án

| Phương án | Giảm rủi ro | Chi phí và điểm khó | Khi cân nhắc |
|---|---|---|---|
| TLS tại gateway, HTTP toàn bộ backend | Bảo vệ đoạn public → gateway | Plaintext nội bộ; cần chứng minh mạng/host boundary phù hợp | Chỉ khi trust model cụ thể và yêu cầu bảo mật cho phép |
| TLS tại gateway + TLS tới service | Bảo vệ nhiều hop; gateway vẫn xử lý L7 | Cert upstream, kiểm tra tên, quan sát và rotation | Hệ thống web có gateway/proxy |
| TLS passthrough tới app | Giảm số middlebox nhìn plaintext | Một số khả năng WAF/routing bị hạn chế, app vận hành cert | Khi cần endpoint ứng dụng tự xác minh peer |
| Mesh mTLS cho east–west | Workload identity và tự động hóa kênh nội bộ | Mesh policy drift, sidecar bypass, CA/control plane | Microservice có năng lực vận hành mesh |
| mTLS app-to-app | Peer auth rõ tại service | Client cert lifecycle, config mỗi service, coupling | Kênh nhạy cảm hoặc hệ thống không dùng mesh |
| Mã hóa ứng dụng bổ sung TLS | Có thể bảo vệ payload trước một số middlebox | Key management, tìm kiếm/kiểm tra nội dung, recovery | Khi middlebox không nên đọc plaintext và ứng dụng hỗ trợ |

Không được chấm điểm an toàn chỉ bằng số “lớp TLS”. Một kênh có ba proxy nhưng mỗi proxy chấp nhận certificate bất kỳ có thể kém hơn một kênh được xác thực rõ. Cũng không nên tối ưu bằng cách xóa mTLS, bỏ hostname validation hoặc chia sẻ key giữa mọi service.

### 19.3. Chú ý hiệu năng nhưng không đoán giá trị cố định

TLS handshake, bất đối xứng khóa, bảo vệ bản ghi và chứng chỉ có chi phí tính toán. Resumption, connection pooling, HTTP/2 và các tối ưu của thư viện có thể giảm overhead trong nhiều workload; hiệu quả thực tế phụ thuộc phần cứng, cipher, kích thước payload, latency mạng và tần suất tạo kết nối.

Đo trong môi trường đại diện:

- Throughput, CPU và memory khi bật TLS/mTLS.
- Thời gian bắt tay mới và sử dụng lại kết nối, p95/p99 latency.
- Lỗi do quá nhiều connection hoặc rotation đồng thời.
- Ảnh hưởng khi proxy/mesh sidecar restart, certificate rollover hoặc key store timeout.
- Tỷ lệ retry và khả năng tránh tải khuếch đại khi một upstream TLS lỗi.

Nếu throughput giảm, **tối ưu connection reuse, cấu hình và hạ tầng trước khi bỏ yêu cầu xác thực/kênh bảo mật**.

## 20. Quy trình architecture review cho mã hóa khi truyền

Một buổi review nên kiểm tra cả **đường dữ liệu** và **đường điều khiển**.

1. **Xác định tài sản:** Token, thông tin cá nhân, mật khẩu, dữ liệu thanh toán, báo cáo, job metadata, secret, policy.
2. **Liệt kê chủ thể và đích:** Browser, mobile client, gateway, workload, broker, DB, object storage, đối tác, admin tool.
3. **Vẽ mỗi hop:** HTTPS, HTTP/2, gRPC, TCP, queue, cache, proxy, mesh, load balancer, CDN, failover, backup.
4. **Đánh dấu plaintext:** Nơi TLS termination/decryption xảy ra, ai có quyền đọc memory/log và lưu tạm.
5. **Gắn chính sách kênh:** Phiên bản, yêu cầu certificate/identity, nguồn CA, client auth, cipher/key-exchange policy.
6. **Kiểm tra peer identity:** Tên đích có phù hợp SAN/identity không? Có dùng `verify=false`, wildcard trust quá rộng hoặc CA không được quản lý?
7. **Kiểm tra AuthZ:** Kênh đã xác thực có được dùng để gọi action ngoài quyền, bypass PEP hoặc đọc chéo tenant không?
8. **Đánh giá đường vòng:** Direct backend, debug port, legacy client, sidecar bypass, proxy HTTP, endpoint quản trị, storage URL và kết nối qua NAT/peering.
9. **Thiết kế vòng đời khóa:** Issuance, distribution, rotation, expiry, revocation, rollback, secret handling và owner.
10. **Giả lập lỗi:** Cert sai, CA thiếu, DNS đổi, IdP/PDP timeout, broker TLS down, proxy failover, stale client.
11. **Đo bằng chứng:** Runtime handshake, TLS validation, cấu hình thực, traffic/flow logs được phép, authorization và side effects.
12. **Lập ADR:** Giải pháp, phần còn plaintext có lý do, trade-off, tests, owner, thời hạn xử lý và rủi ro còn lại.

### 20.1. Ma trận review theo kết nối

| Kênh | Điều phải mã hóa/xác thực | Giới hạn quyền cần giữ | Lỗi hoặc bypass cần thử |
|---|---|---|---|
| Browser → CDN | HTTPS, cert tên host phù hợp | User/resource AuthZ tại app | HTTP, mixed content, token trong URL |
| CDN → Gateway | TLS upstream nếu chính sách yêu cầu, verify peer | Không tin identity header do caller tự khai | Upstream HTTP/route giả |
| Gateway → Service | TLS/mTLS + service identity theo cấu hình | API PEP theo action/resource | Direct backend, cert hợp lệ nhưng sai action |
| Service → DB | TLS và xác minh endpoint | DB role/RLS/tenant scoping phù hợp | Client bỏ hostname check, role quá rộng |
| Service → Cache | TLS với cache identity và quyền client | Chỉ key/lệnh cần thiết | Cache poisoning, plaintext và credential lộ |
| API → Broker | TLS + producer identity | Topic ACL, job scope | Publish job giả hoặc downgrade |
| Broker → Worker | TLS + consumer identity | Execute permission theo job | Replay, message sửa tenant, thiếu context |
| Worker → Object Store | HTTPS/TLS + endpoint đúng | Object IAM, bucket private | Proxy HTTP, URL tải không scope |
| Service → KMS/Secret Store | TLS/peer identity phù hợp | Key usage theo workload | Runtime đọc key/secret khác |
| Support → Internal API | HTTPS/mTLS theo mô hình | Ticket/session/action/tenant | VPN user thiếu quyền, header giả |
| CI/CD → Control plane | Kênh xác thực bảo vệ và identity quản trị | IAM least privilege, audit, approval | Pipeline sửa CA/route/TLS verification |
| Backup/Restore → Storage | TLS trên các đoạn cần bảo vệ | Scope dữ liệu sao, retention, restore rights | Link và đường copy plaintext |

Ma trận nên được điền cho **đường thực tế đã triển khai**, không chỉ đường trong sơ đồ mục tiêu. Với mỗi ô cần owner và một bằng chứng test hoặc cấu hình đã được kiểm tra tại runtime.

### 20.2. Cách kiểm tra một connection sample

Trong môi trường được ủy quyền, có thể dùng một TLS client tiêu chuẩn để kiểm tra handshake và certificate.

```bash
# Ví dụ kiểm tra HTTPS: công cụ mặc định xác minh certificate
# theo trust configuration của client.
curl --verbose --fail https://api.example.test/health

# Ví dụ OpenSSL client với SNI, kiểm tra tên và lỗi xác minh.
# Cần chọn CA/trust configuration phù hợp và kiểm tra exit/result thực tế.
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
```

`api.example.test` chỉ là hostname minh họa. Các tùy chọn có thể khác theo phiên bản công cụ. **Đây không phải bằng chứng toàn bộ đường truyền đã bảo vệ:** một test đến gateway không nói gì về gateway → backend hoặc backend → database. Cần thực hiện test riêng trên mỗi hop, xem cấu hình client thật, certificate identity và quyền truy cập ở service đích.

Không sử dụng `curl --insecure` hoặc tùy chọn tắt xác minh tương đương làm bằng chứng rằng TLS đã triển khai đúng.

## 21. Bộ kiểm thử phủ định: xác minh không có plaintext/bypass

Kiểm thử nên phân biệt **kênh bảo mật**, **xác thực peer**, **authorization** và **tác động cuối**. Dùng môi trường kiểm soát, endpoint và dữ liệu giả; không gây gián đoạn certificate hoặc mạng trên production chỉ để thử một nguyên lý.

| # | Tình huống | Điều phải chứng minh để PASS |
|---|---|---|
| 1 | Client kết nối HTTP tới API yêu cầu TLS | Không trả nội dung/token nhạy cảm qua HTTP; chính sách HTTPS được thực hiện |
| 2 | Chứng chỉ server sai hostname | Client từ chối, không gửi payload nhạy cảm tới peer sai |
| 3 | Certificate chain không được tin | Client từ chối theo trust policy |
| 4 | Server certificate hết hạn/chưa hiệu lực | Không chuyển sang `verify=false` hoặc HTTP |
| 5 | TLS version không đáp ứng chính sách | Handshake bị chặn; không tự downgrade xuống protocol bị cấm |
| 6 | Gateway → API upstream chuyển nhầm HTTP | Phát hiện và chặn nếu đoạn này bắt buộc TLS; không forward bí mật trái policy |
| 7 | Client sử dụng cert service A để gọi RPC riêng của service B | AuthZ ở B từ chối nếu A không có quyền |
| 8 | mTLS thành công nhưng tenant/action sai | Không có dữ liệu cross-tenant hoặc side effect |
| 9 | Không có client certificate khi kênh yêu cầu mTLS | Endpoint không chấp nhận caller như workload hợp lệ |
| 10 | Certificate client đúng CA nhưng không đúng identity cho RPC | Không được phép thực hiện action |
| 11 | Service mesh route được phép nhưng đường bypass plaintext tồn tại | Đường bypass bị chặn hoặc không dùng cho dữ liệu được bảo vệ |
| 12 | DB TLS certificate sai tên | DB client thất bại kết nối, không tự bỏ xác minh |
| 13 | Broker plaintext listener vẫn mở | Producer dữ liệu nhạy cảm không thể dùng listener ngoài policy |
| 14 | Worker giả message `authorized:true` qua kênh TLS hợp lệ | Không thực thi khi thiếu quyền/job scope |
| 15 | Forwarded header `X-User-Id: admin` do client gửi | Không đổi principal có thẩm quyền |
| 16 | HSTS và asset HTTPS/mixed content | Không có subresource chủ động tải qua HTTP ngoài policy |
| 17 | Certificate rotation trong lúc tải | Không xuất hiện cửa sổ `verify=false`; các endpoint hợp lệ tiếp tục hoạt động theo kế hoạch |
| 18 | CA bị thu hồi khỏi trust store | Không còn chấp nhận peer từ trust anchor không được phép theo mô hình thu hồi |
| 19 | TLS upstream lỗi khi failover | Không tự chuyển sang backend plaintext sai chính sách |
| 20 | Request replay/early data trên thao tác có side effect | Không tạo giao dịch lặp ngoài hợp đồng idempotency |
| 21 | Signed URL lộ hoặc hết hạn | Không tải được ngoài object/scope/hiệu lực đã cấp |
| 22 | Log/trace của proxy và app | Không ghi raw bearer token, private key hoặc payload không cần thiết |
| 23 | Runtime identity sửa trust store/IAM | Bị chặn bởi quyền control plane hoặc quy trình riêng |
| 24 | Backups hoặc export dùng đường copy phụ | Các đường này cũng dùng bảo vệ kênh và quyền phù hợp |
| 25 | Luồng hợp lệ end-to-end | Client truy cập đúng dữ liệu, không lỗi cert, không bị từ chối sai vì cấu hình |

### 21.1. Kiểm thử không chỉ nhìn cipher suite

Một endpoint có thể thương lượng TLS 1.3 thành công nhưng server vẫn cho phép **mọi user đã đăng nhập** tải báo cáo tenant khác; hoặc proxy khác vẫn chuyển HTTP. Vì vậy một test đạt về phiên bản/cipher **không đủ** chứng minh bất biến dữ liệu.

Đối chiếu nhiều nguồn:

- TLS client kết nối đúng host và xác minh peer.
- Cấu hình upstream và thực tế của LB/proxy/mesh.
- Quyền IAM/DB/storage và identity workload được dùng.
- API response, audit và trạng thái DB/queue/object sau ca thử.
- Metrics lỗi/rotation và đường failover.

Một API trả `403` sau khi đã ghi object hoặc enqueue job trái quyền cũng không đạt mục tiêu enforcement, dù kết nối được mã hóa.

### 21.2. Mẫu đặc tả kiểm thử

```text
TEST: backend-tls-authentication-is-mandatory
Initial:
  - Gateway được cấu hình kết nối report-api qua TLS.
  - Expected service identity: report-api.<approved-domain>.
  - Request thử dùng dữ liệu giả và không chứa token thật.
Fault:
  - Thay backend test bằng endpoint có certificate sai tên
    hoặc được cấp từ CA không nằm trong trust policy.
Expected:
  - Gateway không forward protected request body đến peer sai.
  - Không fallback sang HTTP hay tắt hostname verification.
  - Client nhận lỗi có kiểm soát; log phân loại certificate mismatch.
  - Không có job, object hoặc DB change trái yêu cầu.
Evidence:
  - Handshake outcome, route/config, test endpoint observations,
    service request logs đã lọc, queue/DB/storage state.
PASS:
  - Kênh trái policy bị chặn, không có sensitive side effect.
```

**Giới hạn:** Một lần thử certificate sai tên không chứng minh mọi kết nối và mọi tiến trình dùng đúng trust config. Cần kết hợp static policy, kiểm thử tích hợp, inventory runtime và quan sát sau deploy.

### 21.3. Ma trận kiểm thử hành vi lỗi

```text
TLS_VALID + CORRECT_PEER + AUTHZ_ALLOW       -> Perform authorized action
TLS_VALID + CORRECT_PEER + AUTHZ_DENY        -> No protected side effect
TLS_VALID + WRONG_PEER_IDENTITY             -> No protected payload
TLS_INVALID_CERT / EXPIRED / UNKNOWN_CA     -> No plaintext fallback
PEER_NOT_AUTHENTICATED_WHEN_REQUIRED        -> No protected action
POLICY_UNKNOWN / ERROR                      -> No new ALLOW
CONNECTION_INTERRUPTED_AFTER_REQUEST_SEND   -> Reconcile outcome before retry
```

Các trạng thái là **bản tóm tắt mong đợi**. Một thao tác đã gửi tới service đích nhưng bị timeout có thể **đã thực thi**; xử lý retry phải dựa trên state/idempotency, không suy ra thất bại chỉ vì mất kết nối TLS.

## 22. ADR minh họa: mã hóa giữa gateway, service và database

**Bối cảnh:** SaaS báo cáo đang dùng HTTPS từ browser tới edge, nhưng HTTP ở edge → API và một số đường nội bộ. API có certificate validation không nhất quán, worker dùng chung identity, database driver chỉ yêu cầu encryption chứ chưa xác minh hostname. Yêu cầu mới là bảo vệ thông tin khách hàng trên tất cả các kênh quan trọng và giảm hậu quả khi một workload bị xâm nhập.

| Mục ADR | Nội dung |
|---|---|
| **Title** | Bảo vệ kênh truyền dữ liệu báo cáo và xác thực peer ở từng hop |
| **Tài sản** | Access token, dữ liệu báo cáo riêng tư, credential DB/worker, object kết quả |
| **Trust boundary** | Internet–edge, edge–gateway, app–DB/broker, worker–storage, support–internal API, runtime–control plane |
| **Threat model** | Observer/active attacker trên một đoạn, service bị chiếm, proxy sai route, CA trust bị sửa, token/cert bị lộ |
| **Bất biến C1** | Dữ liệu nhạy cảm/credential không truyền plaintext qua những đoạn nằm trong yêu cầu mã hóa |
| **Bất biến C2** | Client xác minh identity đúng peer; không `verify=false`/fallback HTTP |
| **Bất biến C3** | mTLS identity không thay application authorization |
| **Bất biến C4** | Cert/CA/route chỉ do principal có thẩm quyền sửa, có trace và rollback an toàn |
| **Phương án A** | Chỉ HTTPS tại edge, giữ HTTP nội bộ và IP allowlist |
| **Phương án B** | TLS từng hop với peer validation, mTLS cho service cần workload auth, DB/broker/storage TLS và IAM giới hạn |
| **Phương án C** | Application E2EE cho mọi payload bên trên TLS mọi hop |
| **Quyết định minh họa** | Chọn B; không áp đặt C khi nghiệp vụ cần xử lý plaintext trong các service đã định và không có yêu cầu E2EE tương ứng |
| **Lý do** | B bảo vệ các đường truyền quan trọng và xác thực endpoint, vẫn cho gateway/API thực hiện L7/logic cần thiết |
| **Đánh đổi** | Chi phí cấp phát cert, CA, rotation, latency, chênh phiên bản, giám sát lỗi và khả năng phục hồi |
| **Enforcement** | Trust policy ở client, server/mesh mTLS, application PEP, DB/broker IAM/ACL và control-plane review |
| **Fail secure** | Cert sai/CA sai/TLS không đạt → không gửi payload bảo vệ, không tự hạ mức kênh |
| **Bằng chứng** | Inventory hop, runtime handshake và verify, plaintext bypass, wrong peer, cross-tenant, failover, cert rollover |
| **Rủi ro còn lại** | Plaintext tại terminator, lộ key ở endpoint, policy/role sai, traffic metadata, admin CA, log/backup |
| **Owner** | API/edge/platform, PKI/IAM, data/storage, security và vận hành |
| **Điều kiện review lại** | Thay CDN/mesh, thêm đối tác, đổi dữ liệu nhạy cảm, rủi ro endpoint, chính sách thu hồi hoặc mô hình tenant |

**ADR phải nói rõ ngoại lệ.** Nếu một đoạn nhỏ dùng plaintext chỉ bên trong cùng một host giữa application và proxy, cần xác định kỹ host boundary, quyền truy cập, threat model, owner, cách kiểm chứng và thời hạn đánh giá lại. Không gọi hệ thống “mã hóa mọi hop” nếu còn ngoại lệ hoặc không có bằng chứng.

### 22.1. Thứ tự triển khai để giảm rủi ro gián đoạn

1. Kiểm kê kết nối, chủ sở hữu client/server và cấu hình certificate hiện tại.
2. Xác định danh tính endpoint/SAN, CA, khả năng hỗ trợ TLS của các driver và đường legacy.
3. Cấp phát chứng chỉ qua hệ thống có thẩm quyền; bảo đảm secret/key không bị ghi vào image/log.
4. Bật kênh bảo mật ở một đường được chọn; client **xác minh peer thật**, không chỉ “TLS enabled”.
5. Kiểm tra error handling, identity, AuthZ, tính khả dụng, failover và latency.
6. Chuyển dần lưu lượng có theo dõi; bảo đảm **đường mới không chấp nhận plaintext trái policy**.
7. Loại bỏ listener/route không còn cần; cập nhật inventory và cảnh báo rotation.
8. Thực hiện kiểm thử định kỳ với certificate lỗi, host sai, policy drift và đường bypass.

Không sử dụng triển khai song song theo kiểu “mọi client có thể lựa chọn plaintext vô thời hạn” nếu dữ liệu bắt buộc được mã hóa; việc chuyển đổi cần hạn và các điều kiện bảo vệ được phê duyệt.

## 23. Bài tập tình huống: đánh giá mã hóa khi truyền cho hệ thống đặt hàng

Một hệ thống thương mại điện tử có kiến trúc:

```text
Customer browser -> CDN -> Public Gateway -> Order API -> Orders DB
                                          |
                                          +-> Payment API -> External Provider
                                          |
                                          +-> Queue -> Refund Worker -> Payment Provider

Employee VPN -> Internal Admin API -> Order API
Telemetry -> Centralized Logs
CI/CD -> Service Mesh Config / CA / Deployment
Backup Job -> Object Storage
```

Các điều kiện hiện tại:

1. Browser dùng HTTPS, nhưng CDN forward HTTP tới gateway qua một mạng riêng.
2. Order API gọi Payment API bằng TLS nhưng không xác minh hostname vì certificate có tên DNS cũ.
3. Payment API dùng token ứng dụng có quyền nhiều tenant; phía nhận chỉ kiểm tra mTLS client certificate.
4. Kết nối tới Orders DB có mã hóa nhưng driver không chứng minh được danh tính server theo hostname.
5. Refund Worker gửi message tới broker plaintext, vì broker “nằm trong cùng VPC”.
6. Internal Admin API chỉ có IP allowlist từ VPN, không có quyền theo đơn hàng.
7. Worker đưa access token vào job payload và log để dễ debug.
8. Service mesh đang cho phép cả plaintext và mTLS ở một số namespace để migration.
9. Khi client certificate hết hạn, một nhánh triển khai tự động chuyển sang `insecureSkipVerify`.
10. Khi payment connection timeout, worker gửi lại `refund` mà không đối soát idempotency key/trạng thái.
11. CI/CD có một tài khoản có thể đổi CA, route, IAM và bật debug endpoint của mọi service.
12. Signed URL trả báo cáo đơn hàng có thời hạn dài, có thể lộ qua log và email.

### Nhiệm vụ

1. Vẽ sơ đồ các **TLS termination points** và gắn nhãn từng đường **TLS, plaintext, mTLS hoặc chưa biết**.
2. Phân loại thông tin trên mỗi đường: token, dữ liệu đơn hàng, payment instruction, metadata và object export.
3. Chọn tối thiểu **năm trust boundary** cần có mã hóa/xác thực peer; giải thích tại sao IP/VPC/VPN không thay được.
4. Nêu rõ client cần xác minh danh tính server như thế nào; xử lý trường hợp hostname và certificate SAN không khớp mà không tắt xác minh.
5. Thiết kế mTLS giữa service để phân biệt `order-api` và `refund-worker`; nêu tại sao client certificate không cấp quyền hoàn tiền cho đơn thuộc tenant khác.
6. Chọn chính sách kết nối DB, queue, storage và KMS phù hợp; đánh giá quyền IAM/ACL độc lập với TLS.
7. Xây phương án loại bỏ broker plaintext listener và mesh permissive, bao gồm rollout, metric và kiểm thử failover.
8. Thiết kế cơ chế không đưa token sống lâu vào log/message, bảo vệ secret và quy trình rotation/thu hồi.
9. Với payment timeout, giải thích vì sao không thể suy ra refund chưa xảy ra; chọn cơ chế đối soát và idempotency theo nghiệp vụ.
10. Viết ít nhất **tám negative tests** gồm wrong hostname, unknown CA, expired cert, plaintext fallback, unauthorized service identity, sai tenant, replay, gateway bypass.
11. Lập ma trận `link → data → expected peer → TLS policy → AuthZ → failure → owner → evidence`.
12. Viết một ADR ngắn so sánh **edge-only TLS**, **TLS/mTLS từng hop** và **application E2EE** theo rủi ro, vận hành, hiệu năng và nhu cầu business.

### Gợi ý hướng giải

- **Sơ đồ chính xác:** `CDN → Gateway` hiện là plaintext; không được ghi “end-to-end HTTPS” cho toàn luồng.
- **Khắc phục certificate:** Cập nhật SAN, DNS, trust bundle và rotation; đừng dùng `verify=false` hay chuyển sang HTTP.
- **Service authorization:** mTLS xác thực workload, còn refund phải được giới hạn theo actor/action/order/tenant và phê duyệt nếu cần.
- **Database/broker:** TLS với peer validation; quyền DB role, producer/consumer ACL và scope job vẫn cần.
- **Data minimization:** Job payload chỉ chứa dữ liệu cần và job reference; token/cookie không được đưa vào log/queue khi không có nhu cầu được bảo vệ.
- **Fail secure:** TLS/cert/PDP lỗi không phát sinh quyền mới hoặc fallback kênh yếu. Một request chưa rõ kết quả ở provider phải được đối soát trước retry.
- **Control plane:** Pipeline không nên tự hạ trust policy mà không có review; bảo vệ quyền CA, IAM, route, secret và audit.
- **Bằng chứng:** Phân tích cấu hình kèm thử handshake/identity, quyền thực tế, trạng thái DB/queue/storage/provider ở môi trường thử.

**Thảo luận:** Nếu mọi đường trong sơ đồ đều được mã hóa bằng TLS 1.3 nhưng Refund Worker có DB superuser và Payment API chấp nhận `tenant_id` từ message mà không xét quyền, hệ thống đã bảo vệ dữ liệu chưa? **Chưa đầy đủ.** TLS bảo vệ kênh; kẻ có quyền gọi hoặc service bị xâm nhập vẫn có thể sử dụng một kênh mã hóa hợp lệ để thực hiện thao tác trái quyền. Security design cần cả **mã hóa, danh tính peer, phân quyền, cô lập và xử lý lỗi an toàn**.

## 24. Checklist trước khi triển khai mã hóa khi truyền

- [ ] Đã kiểm kê các đường client, proxy, API, gRPC, queue, DB, cache, storage, KMS, admin, backup và bên thứ ba?
- [ ] Đã phân loại dữ liệu/credential cần bảo vệ trên từng đoạn và nêu trust boundary?
- [ ] Sơ đồ đã đánh dấu chính xác mỗi TLS termination/decryption point và nơi plaintext xuất hiện?
- [ ] Không tuyên bố end-to-end nếu thực chất chỉ có TLS tới CDN/gateway?
- [ ] Mỗi kết nối nhạy cảm yêu cầu phiên bản TLS và thuật toán theo baseline được duyệt, không dùng giao thức lỗi thời?
- [ ] Client xác minh certificate chain, hostname/peer identity, thời hạn và policy phù hợp?
- [ ] Không có `verify=false`, `insecureSkipVerify`, trust-all hoặc fallback HTTP trong luồng production nhạy cảm?
- [ ] mTLS được dùng đúng nơi cần workload authentication và không tự được coi là application authorization?
- [ ] User identity, workload identity, delegated subject, action và resource được tách rõ?
- [ ] Gateway/mesh không chuyển tiếp header người dùng tự khai thành danh tính có thẩm quyền?
- [ ] Network segmentation/egress policy vẫn giới hạn đường không cần thiết dù đã có TLS?
- [ ] Các đường gRPC, WebSocket, database, broker, cache và custom TCP đều được đánh giá riêng, không chỉ HTTP?
- [ ] Database driver xác minh đúng server identity, không chỉ có checkbox “encrypted connection”?
- [ ] Producer/consumer và worker có ACL, job scope, chống replay và role dữ liệu ít quyền?
- [ ] CDN/gateway/upstream/backend/failover không có plaintext hop trái chính sách?
- [ ] Service mesh đã chặn bypass hoặc permissive plaintext cho những workload yêu cầu mTLS?
- [ ] HSTS/HTTPS, mixed content, cookie/session và redirect được xem xét theo browser threat model?
- [ ] Signed URL/capability được cấp đúng object, action, thời hạn, phạm vi và yêu cầu thu hồi?
- [ ] TLS resumption/early data và retry không gây replay side effect trái nghiệp vụ?
- [ ] CA, certificate, private key và trust store có owner, cấp phát/rotation/expiry/revoke/decommission rõ?
- [ ] Private key/secret không bị mount chung quá mức, đưa vào image, log, queue hoặc snapshot không cần?
- [ ] Runtime không được tự sửa IAM/CA, tắt verification hoặc thay route vượt phạm vi?
- [ ] Khi cert sai tên/hết hạn/CA không tin/TLS handshake lỗi, kết nối được từ chối đúng chính sách?
- [ ] Quy trình failover và khẩn cấp giữ yêu cầu mã hóa và xác thực, không dựa vào “nội bộ nên cho qua”?
- [ ] Các endpoint có quyền DB/storage/KMS tối thiểu, không nhầm xác thực kênh với quyền tài nguyên?
- [ ] Log/metrics có tín hiệu handshake, certificate, TLS config drift mà không chứa token/raw payload không cần?
- [ ] Đã có test sai peer, unknown CA, expired cert, downgrade, plaintext bypass và đường backend trực tiếp?
- [ ] Test xác nhận **không có side effect trái quyền** ở DB/queue/storage/provider, không chỉ mã HTTP/TLS version?
- [ ] Có test hợp lệ end-to-end và test rotation/failover trong môi trường được ủy quyền?
- [ ] ADR ghi mục tiêu bảo vệ, ngoại lệ, lựa chọn, chi phí, owner, rủi ro còn lại và điều kiện review lại?

## 25. Tổng kết: đặt niềm tin đúng vào một kênh bảo mật

Mã hóa khi truyền là nền tảng của *secure communication*, nhưng việc “có TLS” chỉ có giá trị nếu **đúng kênh, đúng peer và đúng chính sách**.

Một kiến trúc tốt:

1. Biết dữ liệu đi qua **những hop nào**, nơi nào plaintext bị giải mã và ai kiểm soát endpoint đó.
2. Sử dụng TLS phù hợp, xác minh certificate/hostname/workload identity, không âm thầm downgrade.
3. Không suy rằng private subnet, VPN, mTLS certificate hay token đã xác minh là **quyền trên mọi tài nguyên**.
4. Bảo vệ vòng đời CA/secret, policy và failover để cấu hình đúng hôm nay không thành bypass ngày mai.
5. Giữ dữ liệu tối thiểu, quyền least privilege, phân đoạn mạng và PEP tại điểm thực thi.
6. Kiểm thử cả handshake **lẫn kết quả nghiệp vụ**: một đường TLS hợp lệ vẫn phải từ chối truy cập sai tenant hay action.

**Điểm cần nhớ:** *Encryption in transit* bảo vệ dữ liệu **trên đường đi giữa các endpoint được xác minh**, không tự bảo vệ dữ liệu sau TLS termination và không thay quyền truy cập. Hãy áp dụng **mặc định an toàn, phòng vệ chiều sâu, đặc quyền tối thiểu, complete mediation và fail secure**: không nhận plaintext trái chính sách, không bỏ xác minh khi certificate lỗi, không nhầm danh tính workload thành quyền dữ liệu. Khi mọi trust boundary có kênh, danh tính, quyền và bằng chứng kiểm thử rõ ràng, hệ thống mới có cơ sở để gọi giao tiếp của mình là an toàn.
