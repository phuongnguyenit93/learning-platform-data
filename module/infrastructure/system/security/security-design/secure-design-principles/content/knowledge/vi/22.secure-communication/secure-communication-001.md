# Thiết kế kênh giao tiếp an toàn

Một ứng dụng SaaS có cổng HTTPS, API nội bộ, hàng đợi xử lý tác vụ và webhook từ đối tác thanh toán. Người dùng đăng nhập bằng trình duyệt, gửi yêu cầu xuất hóa đơn, worker đọc dữ liệu từ database rồi gửi file tới object storage. Nhóm phát triển kết luận rằng hệ thống đã an toàn vì “toàn bộ bên ngoài đều đi qua HTTPS”.

Trong thực tế, HTTPS ở ranh giới internet chỉ là một phần của câu chuyện. Nếu load balancer giải mã TLS rồi gửi plaintext đến service qua mạng chia sẻ, dữ liệu còn một đoạn không được bảo vệ bởi TLS. Nếu worker dùng token không giới hạn quyền hoặc queue cho mọi producer publish lệnh hoàn tiền, việc mã hóa đường truyền không ngăn leo thang đặc quyền. Nếu webhook có chữ ký hợp lệ nhưng bị phát lại nhiều lần, một giao dịch có thể bị xử lý trùng. Nếu lỗi xác minh chứng chỉ bị bỏ qua để “tránh downtime”, kết nối có thể bị chuyển đến một máy chủ không đáng tin.

**Thiết kế kênh giao tiếp an toàn** là lựa chọn và kết hợp các cơ chế giúp **đúng chủ thể trao đổi đúng dữ liệu với đúng bên nhận**, ngăn đọc trộm, giả mạo, sửa đổi, phát lại và lạm dụng khả năng điều khiển ở những ranh giới liên quan. Thiết kế phải làm rõ **các điểm đầu và cuối của từng lớp bảo vệ**, quyền của các bên tham gia, vòng đời khóa và chứng chỉ, hành vi khi lỗi, dữ liệu đi qua trung gian và bằng chứng có thể kiểm thử.

Bài học **“Thiết kế kênh giao tiếp an toàn”** thuộc chương **Secure communication** của mô-đun **Secure Design Principles**. Nội dung kết nối nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, nhận diện ranh giới tin cậy, giảm attack surface và đánh giá quyết định kiến trúc trước khi triển khai.

**Mục tiêu học tập:** Sau bài này, người đọc có thể vẽ đường giao tiếp và các điểm kết thúc bảo vệ; phân biệt mã hóa, xác thực bên giao tiếp, phân quyền và bảo vệ ở mức message; thiết kế giao thức cho browser/API, service-to-service, queue, webhook và bên thứ ba; lập checklist, ma trận kiểm thử và ADR cho một kiến trúc thực tế.

## 1. “Kênh giao tiếp an toàn” nghĩa là gì?

Một **kênh giao tiếp (communication channel)** là đường trao đổi dữ liệu hoặc lệnh giữa hai hay nhiều chủ thể. Đường này có thể bao gồm nhiều hop: trình duyệt → CDN → load balancer → API gateway → backend → broker → consumer → database. Dữ liệu không nhất thiết được bảo vệ bằng cùng một cơ chế từ đầu đến cuối.

Đối với mỗi kênh, cần làm rõ các thuộc tính:

| Thuộc tính | Câu hỏi bảo mật | Ví dụ |
|---|---|---|
| **Confidentiality – bí mật** | Ai có thể đọc nội dung trong quá trình truyền? | TLS bảo vệ dữ liệu ứng dụng giữa các endpoint TLS, với giả định cấu hình và endpoint phù hợp. |
| **Integrity – toàn vẹn** | Dữ liệu/lệnh có thể bị sửa trên đường đi mà không bị phát hiện? | Cơ chế xác thực bản ghi của TLS hoặc chữ ký/MAC của message. |
| **Peer authentication – xác thực bên giao tiếp** | Ta thực sự đang nói chuyện với server/workload nào? | Kiểm tra chứng chỉ server, hostname; mTLS/workload identity khi cần. |
| **Authorization – phân quyền** | Bên đã xác thực có quyền yêu cầu action trên resource này không? | User A không được tải hóa đơn tenant B dù token hợp lệ. |
| **Freshness/replay resistance** | Một message cũ được gửi lại có thể gây tác động mới không? | Event ID, timestamp/nonce, trạng thái và idempotency. |
| **Availability – sẵn sàng** | Một bên có thể làm cạn kết nối, quota hoặc tài nguyên chung không? | Timeout, hạn mức request, backpressure và quota theo tenant. |
| **Auditability – truy vết** | Khi có thao tác, có xác định được ai yêu cầu, bên nào thực hiện và kết quả? | Correlation ID, principal, action, resource, outcome không chứa secret. |

**Không có một giao thức duy nhất thay thế tất cả thuộc tính.** TLS có thể cung cấp bảo mật cho kết nối đã thiết lập, nhưng không tự xác định người dùng có quyền hoàn tiền, không tự ngăn retry một lệnh nghiệp vụ ở tầng ứng dụng và không bảo vệ bản sao dữ liệu đã được gửi đến endpoint hợp lệ nhưng bị chiếm.

### 1.1. Xác thực kênh không phải phân quyền nghiệp vụ

mTLS có thể xác minh service kết nối là report-worker-prod. Điều đó **không chứng minh** worker được phép đọc mọi báo cáo, sử dụng mọi KMS key hoặc chuyển dữ liệu của tenant A sang B. Hệ thống cần kiểm tra **subject, action, resource, tenant và context** tại điểm sử dụng.

Tương tự, access token được ký đúng chưa chắc hợp lệ cho API này: bên nhận còn phải xem issuer, audience, thời hạn, loại token, quyền/scope và quy tắc riêng theo API.

### 1.2. Dữ liệu hợp lệ về schema chưa chắc đáng tin

Một HTTP request được mã hóa qua TLS và có JSON đúng schema vẫn có thể chứa invoiceId của người khác. Một webhook có chữ ký đúng vẫn có thể mang sự kiện cũ, không còn phù hợp trạng thái thanh toán hiện tại. **Xác minh nguồn, tính toàn vẹn, độ mới và quyền nghiệp vụ là các quyết định khác nhau.**

## 2. Threat model: giả định kẻ tấn công có thể làm gì?

Trước khi chọn TLS hay ký message, cần mô tả ai có thể tác động kênh và tài sản nào cần bảo vệ.

Các khả năng cần xem xét tùy hệ thống:

1. **Quan sát mạng:** đọc traffic trên mạng Wi-Fi, internet hoặc mạng nội bộ không kiểm soát.
2. **Chặn và sửa đường truyền:** giả phản hồi, đổi đích, chèn message, làm rớt gói hoặc ép kênh kém an toàn nếu giao thức cho phép.
3. **Giả một bên giao tiếp:** dựng server giả, sử dụng credential bị lộ hoặc chiếm một service hợp lệ.
4. **Phát lại:** gửi lại webhook, request hoặc message hợp lệ trước đó để kích hoạt side effect lần nữa.
5. **Lạm dụng quyền hợp lệ:** user tenant A gọi tài nguyên tenant B, producer ít quyền gửi lệnh cho worker có quyền cao.
6. **Chiếm endpoint hoặc runtime:** đánh cắp token/secret từ máy chủ, trình duyệt, plugin hoặc CI/CD; sau đó dùng kênh đã mã hóa như một caller hợp lệ.
7. **Làm gián đoạn kênh:** gửi quá nhiều handshake, request, message lớn, retry storm hoặc giữ kết nối lâu.
8. **Quan sát metadata:** IP, DNS, hostname, thời điểm, kích thước traffic hoặc URL có secret dù payload được mã hóa.

Không phải mọi hệ thống phải chống toàn bộ kịch bản với cùng cường độ. **Mối đe dọa và mức nhạy cảm tài sản** quyết định có cần mTLS, mã hóa ở mức message, cô lập tenant, chống replay mạnh, hoặc một đường phân phối dữ liệu khác.

### 2.1. Bất biến bảo mật nên viết trước

Với một dịch vụ export tài liệu nhiều tenant:

- User A không thể dùng bất kỳ kênh nào để đọc dữ liệu tenant B ngoài phạm vi được cấp.
- Không service nào nhận một kết nối chỉ vì caller tự khai là “internal” hoặc “admin”.
- Không có protected side effect nếu chưa có bằng chứng về authorization hợp lệ tại điểm thực thi.
- Một message bị replay không được tạo thêm tác động nghiệp vụ trái chính sách.
- Khi không xác minh được danh tính đối tác hoặc độ tin cậy của kênh, không gửi dữ liệu nhạy cảm qua đường yếu hơn.
- Secret, private key và raw access token không bị ghi vào log, URL hoặc message không cần thiết.
- Các lớp bảo vệ vẫn có giới hạn rõ khi CDN, API gateway, broker, vendor hoặc control plane bị chiếm.

Bất biến càng cụ thể càng dễ chuyển thành test.

## 3. Vẽ data flow và đánh dấu điểm kết thúc bảo vệ

Một sơ đồ chỉ ghi “mọi thứ dùng HTTPS” thường bỏ qua câu hỏi: **TLS kết thúc ở đâu?** Ai có thể nhìn plaintext sau điểm giải mã? Có hop nào khác dùng credential hay quyền riêng?

~~~mermaid
flowchart LR
    U["Browser / mobile client"]
    CDN["CDN / edge TLS endpoint"]
    GW["API gateway / identity"]
    API["Document API / PEP"]
    Q["Broker / export queue"]
    W["Worker / distinct identity"]
    DB[("Multi-tenant DB")]
    OBJ[("Private object storage")]
    V["External webhook/provider"]
    U -->|"TLS 1: browser to edge"| CDN
    CDN -->|"TLS 2: edge to gateway"| GW
    GW -->|"TLS 3: gateway to service"| API
    API -->|"Broker auth + TLS"| Q
    Q -->|"Consumer identity + TLS"| W
    W -->|"DB TLS + scoped DB role"| DB
    W -->|"HTTPS + workload IAM"| OBJ
    V -->|"Authenticated webhook ingress"| GW
~~~

Sơ đồ này mô tả **các hop có bảo vệ riêng**, không phải TLS end-to-end từ browser đến database. Edge và gateway có thể thấy nội dung sau khi giải mã, trừ khi có cơ chế mã hóa payload bổ sung từ đầu đến cuối ở lớp ứng dụng. Nếu gateway chuyển dữ liệu plaintext vì mạng bên trong bị coi là trusted, phải ghi rõ rủi ro đó và lý do chấp nhận.

### 3.1. Thông tin cần gắn vào mỗi mũi tên

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| Nguồn và đích | report-api-prod → export-broker-prod. |
| Protocol/transport | HTTPS, gRPC over TLS, AMQPS, database TLS hoặc Unix socket. |
| Ai xác thực ai | Client xác minh server certificate; broker xác minh workload credential. |
| Dữ liệu | jobId, báo cáo, PII, token, object key, event ID. |
| Quyền | Producer được publish topic nào; consumer được đọc job/tenant nào. |
| Điểm plaintext | CDN, API gateway, consumer, proxy hoặc vendor. |
| Quản lý khóa | Nơi lưu private key, trust roots, rotation và revoke. |
| Failure policy | Lỗi cert, timeout, message duplicate, policy unavailable. |
| Kiểm thử | Test TLS verification, producer ACL, object authorization, replay. |

### 3.2. Bản đồ kênh phải bao gồm đường phụ

Đừng chỉ vẽ user-facing API. Các đường thường bị bỏ quên: health/admin/debug endpoint, metrics exporter, backup, migration, database replication, WebSocket, callback, support tool, webhook retry, dead-letter queue, CI/CD deployment, secret distribution và telemetry gửi vendor.

Nếu một dữ liệu có thể rời service bằng **bất kỳ đường nào**, đường đó phải thuộc phạm vi review phù hợp.

## 4. Chọn cơ chế bảo vệ theo nhu cầu, không theo khẩu hiệu

| Nhu cầu | Cơ chế thích hợp thường gặp | Cơ chế đó **không** thay thế |
|---|---|---|
| Bảo vệ browser ↔ web server | HTTPS với TLS cấu hình và xác minh chứng chỉ đúng. | Quyền đọc đối tượng, bảo vệ dữ liệu ở endpoint. |
| Xác thực cả hai workload trên một kết nối | mTLS hoặc giao thức xác thực workload đã được kiểm chứng. | User authorization và ràng buộc từng request. |
| Bảo vệ message qua nhiều broker/trung gian | Chữ ký/MAC, hoặc mã hóa payload ở mức ứng dụng khi threat model cần. | Kiểm tra state, replay và dữ liệu sau khi endpoint giải mã. |
| Cấp quyền truy cập API | Access token/scope/capability có issuer, audience và TTL phù hợp. | Transport encryption và authorization resource. |
| Bảo vệ dữ liệu lưu trữ | Encryption at rest, KMS/secret policy, access control. | An toàn trên đường truyền và quyền nghiệp vụ. |
| Ngăn xử lý trùng command | Event ID, idempotency key, ledger/state guard. | Xác thực sender và kiểm tra caller được phép. |
| Giảm rò metadata | Giảm dữ liệu ở URL/log, kiến trúc mạng/privacy phù hợp. | Chỉ TLS, vì một phần metadata vẫn có thể lộ. |
| Giữ availability | Timeout, hạn mức, quota, backpressure, bulkhead. | Confidentiality và xác thực danh tính. |

### 4.1. Không tự xây thuật toán mật mã

Ưu tiên TLS stack, crypto primitives và thư viện được duy trì/kiểm chứng trong hệ sinh thái phù hợp. Không tự thiết kế một “giao thức mã hóa riêng” bằng cách ghép hash, XOR hoặc phương thức ký không chuẩn. Một lựa chọn thuật toán mạnh vẫn có thể thất bại nếu **khóa, nonce, xác thực bên nhận, phân quyền hoặc vòng đời token** bị xử lý sai.

## 5. TLS bảo vệ những gì và dừng ở đâu?

**Transport Layer Security (TLS)** giúp hai endpoint thiết lập kênh có bảo mật mật mã, thường cung cấp bảo mật nội dung và tính toàn vẹn truyền qua kết nối đó cùng xác thực server khi client xác minh chứng chỉ đúng. TLS có thể dùng chứng chỉ phía client khi cần xác thực hai chiều.

### 5.1. TLS 1.3 và TLS 1.2

Ưu tiên **TLS 1.3** khi client, server và nền tảng hỗ trợ; một số hệ thống vẫn cần **TLS 1.2** để tương thích theo chính sách bảo mật. Tránh cho phép các phiên bản và bộ thuật toán lỗi thời không đáp ứng yêu cầu hiện hành. Những lựa chọn cụ thể nên dựa trên chính sách và thư viện TLS được duy trì, không tự suy luận rằng một cipher suite có tên quen thuộc luôn an toàn.

- Không tắt xác minh chứng chỉ để xử lý lỗi phát hành.
- Không cho phép downgrade xuống plaintext khi kênh được yêu cầu bảo vệ.
- Quản lý TLS versions, cipher configuration và cập nhật thư viện ở cấu hình nền tảng, có test thực tế.
- Lưu ý client cũ, reverse proxy, ingress controller, database driver và kết nối từ worker có thể dùng chính sách khác nhau.

### 5.2. TLS bảo vệ từng kết nối, không bảo vệ mọi bản sao

Một mô hình:

~~~text
Browser --[TLS A]--> CDN --[TLS B]--> API --[TLS C]--> Worker/API

Nội dung được giải mã tại CDN và API tùy kiến trúc.
CDN có thể ghi cache/log; API có thể phát event hoặc file.
TLS B và TLS C có phiên xác thực và trust configuration riêng.
Không tự gọi toàn bộ đường trên là mã hóa đầu-cuối giữa Browser và Worker.
~~~

Nếu CDN cần inspect/cache, việc nhìn plaintext ở CDN có thể là **quyết định có chủ đích**. Nhưng bên thiết kế phải biết rõ bên trung gian nào được tin cậy, quyền của nó với dữ liệu và những biện pháp bảo vệ khi dữ liệu tiếp tục đi vào hệ thống.

### 5.3. TLS không che hết metadata

Tùy giao thức và cấu hình, bên quan sát vẫn có thể biết địa chỉ IP, thông tin định tuyến, thời gian, lưu lượng và một số tín hiệu về đích; DNS có thể xảy ra bên ngoài kênh HTTPS. Dùng TLS không bảo đảm tính ẩn danh hay che toàn bộ metadata. Đừng đặt token, session hoặc dữ liệu cá nhân vào URL/query string khi chúng dễ xuất hiện trong log, browser history và telemetry.

### 5.4. TLS 1.3 early data / 0-RTT

Một số triển khai có thể hỗ trợ early data để giảm độ trễ khi nối lại phiên, nhưng **early data có đặc tính liên quan đến replay**. Không mặc định cho phép early data thực hiện operation tạo side effect không idempotent như hoàn tiền, chuyển tiền, cấp quyền hoặc tạo đơn hàng. Khi thực sự dùng, cần policy replay và kiểm thử cụ thể của stack/proxy.

## 6. Xác minh danh tính server: certificate và hostname

Một client kết nối tới https://api.example.test không chỉ cần thấy kết nối được mã hóa. Nó phải biết **đang nói chuyện với đúng endpoint được phép**.

Quy trình xác minh server thường bao gồm:

1. Chứng chỉ và chuỗi chứng chỉ phù hợp trust anchors được cấu hình.
2. Certificate còn trong thời hạn hiệu lực và phù hợp mục đích sử dụng.
3. Hostname/identity mong đợi khớp với các định danh trong chứng chỉ theo quy tắc của stack.
4. Khóa và thuật toán/chính sách đáp ứng yêu cầu hiện tại.
5. Các cơ chế quản lý trust/revocation thích hợp với loại PKI và sản phẩm.
6. Khi xác minh thất bại, không âm thầm bỏ qua hoặc chuyển sang kênh không xác thực.

**Một chứng chỉ còn hạn không đủ** nếu đó là chứng chỉ cho hostname khác. Ngược lại, một domain name trông giống tên service nội bộ cũng không phải bằng chứng tin cậy.

### 6.1. Anti-pattern: bỏ xác minh để “fix” môi trường

~~~typescript
// KHÔNG AN TOÀN: ví dụ minh họa ý tưởng, tuyệt đối không dùng production.
const insecureClientOptions = {
  rejectUnauthorized: false
};
// Nếu TLS client không xác minh chứng chỉ/hostname, kết nối có thể
// bị chuyển đến bên thứ ba mà ứng dụng không phát hiện.
~~~

Môi trường test có thể dùng private CA; cách đúng là **cấp và cấu hình trust anchor/identity hợp lệ** cho test, không tắt xác minh rồi đem cấu hình đó sang production. Cần tránh cả việc gán biến môi trường hoặc global setting làm tắt certificate verification cho toàn tiến trình.

### 6.2. Private CA và chứng chỉ nội bộ

Với mTLS/service mesh hoặc internal API, private PKI có thể phù hợp nếu quản lý:

- Quy trình phát hành và thu hồi chứng chỉ, không để một service tự nhận danh tính service khác.
- Trust roots được phân phối, cập nhật và giới hạn đúng miền.
- Danh tính trong chứng chỉ khớp với service/workload được cấp phép.
- Private key được bảo vệ, không đóng vào container image hoặc source code.
- Thời hạn, rotation và khả năng xử lý clock skew.
- RBAC/IAM cho người có thể cấp chứng chỉ, sửa trust policy hoặc thay ingress config.

### 6.3. Certificate pinning cần kế hoạch vận hành

Pinning không phải lựa chọn mặc định cho mọi ứng dụng. Nó có thể tăng chi phí rotation và nguy cơ làm client mất kết nối khi đổi key/CA, đặc biệt với ứng dụng mobile khó cập nhật. Nếu threat model đòi pinning, phải thiết kế backup pin/rotation/recovery phù hợp và test quy trình trước khi triển khai.

## 7. Xác thực client và mTLS trong service-to-service

Với **mutual TLS (mTLS)**, hai phía sử dụng cơ chế TLS để xác thực danh tính phù hợp với cấu hình PKI, thay vì chỉ client kiểm tra server. mTLS hữu ích khi nhiều workload nội bộ cần xác minh nhau trước khi trao đổi dữ liệu hoặc gọi API nhạy cảm.

### 7.1. mTLS giải quyết phần nào?

- Bên nhận có thể xác minh client sở hữu private key tương ứng chứng chỉ hợp lệ của danh tính đã cấp.
- Bên gửi có thể xác minh server theo cấu hình trust và identity.
- Kênh có bảo vệ mật mã ở cấp transport.
- Chính sách có thể giới hạn kết nối đến những workload identities được phép.

mTLS **không tự quyết định** user được refund bao nhiêu, tenant nào sở hữu resource, hoặc message trong queue có approved=true thật không.

### 7.2. Phân biệt workload identity và end-user identity

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Report API
    participant W as Export worker
    participant DB as Data service

    U->>API: Authenticated request for report A-17
    API->>API: Check user action/resource permission
    API->>W: Approved job reference over authenticated channel
    W->>DB: mTLS as export-worker-prod
    DB->>DB: Authorize workload + scoped data operation
    DB-->>W: Rows within allowed scope
    Note over W,DB: mTLS confirms workload, not user's object permission
~~~

Thông tin requester nên được lưu hoặc ràng buộc vào **job registry/server-side context có thẩm quyền**, không chỉ gắn dưới dạng header userId tự khai rồi gửi qua mTLS. Consumer phải xác minh job/scope/state phù hợp trước khi thực thi.

### 7.3. Không coi mạng nội bộ là quyền

Cần tránh quy tắc “nếu IP thuộc cluster thì cho phép” làm kiểm soát duy nhất. DNS, host hoặc mạng có thể bị cấu hình sai; một container bị chiếm có thể tiếp cận service khác. Network segmentation giúp giảm đường tấn công, nhưng **xác thực workload + authorization trên operation/resource** mới liên kết được lời gọi với quyền cụ thể.

### 7.4. Service mesh không thay review chính sách

Service mesh có thể tự động hóa identity, TLS và routing. Tuy nhiên cần xác minh đường nào đi qua sidecar/proxy, có bypass port/localhost/direct IP không, control plane có quyền đổi policy gì, và ứng dụng có tiếp tục kiểm tra authorization nghiệp vụ không. **“Đã bật mesh” không phải bằng chứng mọi luồng đều được bảo vệ**.

## 8. Browser ↔ API: HTTPS, session và nội dung trình duyệt

Một kênh web an toàn cần phối hợp bảo mật transport với quản lý phiên và bảo vệ tương tác của browser.

### 8.1. HTTPS-only và HSTS

- Chuyển mọi endpoint nhạy cảm sang HTTPS và tránh mixed content.
- Cấu hình chuyển hướng từ HTTP sang HTTPS một cách an toàn; không xử lý credential nhạy cảm qua HTTP trước chuyển hướng.
- Khi triển khai HTTPS-only nhất quán, cân nhắc **HTTP Strict Transport Security (HSTS)** để browser ghi nhớ chính sách truy cập HTTPS.
- Thận trọng khi dùng includeSubDomains/preload: cần chắc chắn toàn bộ miền liên quan hỗ trợ HTTPS và có kế hoạch khôi phục.
- WebSocket nên dùng wss:// trên trang HTTPS cho nội dung nhạy cảm.

### 8.2. Cookie và token là năng lực cần bảo vệ

Với session cookie, thuộc tính Secure giúp giới hạn truyền qua kênh HTTPS; HttpOnly hạn chế JavaScript đọc cookie; SameSite hỗ trợ giảm một số bối cảnh CSRF. Những thuộc tính này **không thay thế toàn bộ CSRF defense, XSS defense hoặc authorization**.

Với bearer access token:

- Giới hạn audience, scope, thời hạn và cách cấp phát.
- Không ghi token trong URL, log hoặc error.
- Không truyền token cho frontend/plugin hoặc bên thứ ba nếu không cần.
- Bảo vệ token storage theo môi trường và mô hình đe dọa.
- Thiết kế thu hồi, rotation và hành vi khi token bị lộ.

Một request có cookie hợp lệ nhưng bị khai thác CSRF hoặc lỗi object authorization vẫn có thể gây tác động. Kênh TLS chỉ là một lớp.

### 8.3. CORS không phải cơ chế xác thực

**Cross-Origin Resource Sharing (CORS)** điều chỉnh những tình huống browser cho JavaScript từ một origin đọc phản hồi cross-origin. Nó không bảo vệ API khỏi những client không phải browser và **không thay access control trên server**. Một cấu hình CORS hẹp giúp giảm bề mặt đọc chéo trên browser, nhưng server vẫn phải xác thực và phân quyền request.

### 8.4. Browser, extension, iframe và postMessage

Content script, iframe và trang web có thể có các mức tin cậy khác nhau. Khi trao đổi bằng postMessage, bên nhận cần kiểm tra origin, source, schema và ý nghĩa nghiệp vụ; tránh gửi secret qua wildcard targetOrigin hoặc DOM mà script khác có thể quan sát. Một message đúng origin vẫn **không tự chứng minh user có quyền với resourceId**.

## 9. API authentication: token, scope và authorization

Một kênh HTTPS có thể được thiết lập đến đúng API nhưng vẫn thiếu chính sách ai được thực hiện gì.

### 9.1. Token validation đúng ngữ cảnh

Nếu API nhận access token, cần kiểm tra theo giao thức/cấu hình: chữ ký hoặc cách xác minh token phù hợp, issuer, audience, expiry/not-before, scopes/claims liên quan và trạng thái thu hồi theo yêu cầu. Không dùng **ID token dành cho client** làm access token của API nếu thiết kế giao thức không cho phép.

### 9.2. Không chấp nhận danh tính tự khai

~~~typescript
// KHÔNG AN TOÀN: caller điều khiển trực tiếp danh tính và tenant.
async function readInvoice(req: HttpRequest) {
  const userId = req.headers["x-user-id"];
  const tenantId = req.headers["x-tenant-id"];
  return db.findInvoice(req.params.invoiceId, tenantId, userId);
}
~~~

Gateway có thể bổ sung header danh tính sau xác minh, nhưng phải **loại/ghi đè header do client cung cấp** và bảo vệ gateway → backend để bên ngoài không gọi thẳng backend với header giả. An toàn hơn là xây verified request context qua middleware được tin cậy và kiểm tra quyền tại PEP.

### 9.3. Một kiểm tra quyền phải gắn với tài nguyên

~~~typescript
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

async function getInvoicePdf(
  principal: VerifiedPrincipal,
  invoiceId: string
) {
  const meta = await invoices.getAuthorizationMetadata(invoiceId);
  if (!meta) return { status: 404 };

  const decision = await policy.evaluate({
    subjectId: principal.userId,
    action: "invoice.downloadPdf",
    resourceId: meta.id,
    resourceTenantId: meta.tenantId,
    requesterTenantId: principal.tenantId,
    resourceVersion: meta.version
  });

  if (decision === "DENY") return { status: 404 };
  if (decision !== "ALLOW") return { status: 503 };

  return invoiceFiles.readScopedPdf({
    invoiceId: meta.id,
    tenantId: principal.tenantId,
    expectedVersion: meta.version
  });
}
~~~

**Mã minh họa:** VerifiedPrincipal phải được tạo từ kênh xác thực thực sự; repository phải được giới hạn quyền, xử lý exception/TOCTOU, output masking, audit và các đường khác. Một TLS connection hợp lệ không làm cho tenantId tự khai trở thành nguồn có thẩm quyền.

## 10. Mã hóa ở mức message khác TLS như thế nào?

TLS bảo vệ **mỗi hop được thiết lập**. Trong kiến trúc có broker, CDN, proxy, object storage hoặc nhiều subscriber, payload có thể được giải mã và lưu tại các điểm trung gian. Đôi khi cần bảo vệ **chính message** độc lập với transport.

### 10.1. Khi cần chữ ký/MAC ở mức message?

- Message được lưu trong queue, retry, DLQ hoặc chuyển qua nhiều service.
- Có yêu cầu kiểm chứng nguồn và tính toàn vẹn sau khi message rời phiên TLS ban đầu.
- Bên nhận không thể chỉ dựa vào transport identity của hop cuối.
- Có nhu cầu gắn event với issuer, audience, loại nghiệp vụ và thời hạn.

Chữ ký số hoặc MAC có thể bảo vệ tính toàn vẹn và xác thực nguồn theo mô hình quản lý khóa; **không mặc nhiên giữ bí mật nội dung**. Khi chỉ cần chống sửa message, không nên tuyên bố dữ liệu được ẩn chỉ vì đã có chữ ký.

### 10.2. Khi cần mã hóa payload?

- Broker hoặc bên trung gian không được phép xem plaintext theo threat model.
- Dữ liệu cần giữ bí mật trong khi lưu/đợi xử lý tại điểm trung gian.
- Một số consumer không được thấy nội dung dù cùng sử dụng transport.

Khi đó, cân nhắc **authenticated encryption** với key management và ràng buộc mục đích phù hợp. Encryption chỉ có ý nghĩa nếu phía không được phép không có khóa giải mã, và endpoint nhận cuối được bảo vệ.

### 10.3. Quy tắc cho message cryptography

- Dùng thư viện và primitive được duy trì; không tự ghép “encrypt rồi hash” tùy ý.
- Bảo vệ key; phân biệt signing key với encryption key theo mục đích.
- Ràng buộc metadata quan trọng như issuer/audience/event type/tenant vào phạm vi được xác thực phù hợp.
- Quản lý nonce/IV theo yêu cầu cụ thể của thuật toán; không tái sử dụng nonce trái quy tắc.
- Có key ID/version, rotation, revoke/disable và cách xử lý message cũ.
- Giới hạn kích thước, định dạng, schema và thuật toán chấp nhận.
- Không để client tự chọn chế độ bảo vệ yếu hoặc bypass xác minh.
- Xem xét khả năng replay, vì chữ ký hợp lệ **không chứng minh message chỉ được gửi một lần**.

### 10.4. Không lẫn lộn JWS, JWE và TLS

Ở mức khái niệm, chữ ký/MAC cho token/message nhằm kiểm tra nguồn/toàn vẹn, mã hóa payload nhằm giữ bí mật, còn TLS bảo vệ một kết nối. Các cơ chế có thể được kết hợp theo nhu cầu nhưng **không thay cho authorization, state validation và replay/idempotency**.

## 11. Freshness, replay và idempotency ở tầng ứng dụng

Một request có thể hợp lệ khi được tạo nhưng nguy hiểm nếu bị gửi lại nhiều lần hoặc trễ so với trạng thái hiện tại.

### 11.1. Đừng nhầm ba vấn đề

| Vấn đề | Cần chứng minh | Ví dụ |
|---|---|---|
| **Authenticity** | Message đến từ nguồn/key được chấp nhận. | Webhook có MAC/chữ ký đúng. |
| **Freshness/replay** | Message đủ mới, không bị lạm dụng do phát lại. | Timestamp/nonce/event ID và replay store. |
| **Idempotency** | Một logical operation không tạo tác động không mong muốn khi retry. | Refund operation ID chỉ thực hiện một lần theo contract. |

Bên nhận có thể xác minh chữ ký đúng nhưng vẫn bị replay event cũ. Một consumer có idempotency cũng có thể xử lý **một lệnh hoàn tiền trái quyền lần đầu** nếu thiếu authorization.

### 11.2. Thiết kế replay check

Tùy giao thức, có thể dùng timestamp, nonce, sequence number, event ID và trạng thái bền vững. Phải định nghĩa:

1. Cửa sổ thời gian chấp nhận và clock skew.
2. Phạm vi duy nhất của event ID/nonce theo issuer hoặc tenant.
3. Nơi lưu dấu “đã xử lý”, đặc biệt khi có nhiều instance.
4. Phân biệt receipt/validation với business operation đã commit.
5. Hành vi với event đến trễ hợp lệ hoặc out-of-order.
6. Cách xử lý khi replay store không sẵn sàng; không mặc định cho phép action nhạy cảm.

### 11.3. Idempotency cho side effect

Một operation ID có thể được gắn vào refund request, với sổ ledger/unique constraint hoặc khả năng idempotency do provider hỗ trợ. Khi kết nối timeout, không giả định side effect chưa xảy ra; cần tra cứu kết quả hoặc đối soát trước khi gửi lại.

## 12. Webhook: xác thực nguồn, độ mới và nghiệp vụ

Webhook đi từ hệ thống bên ngoài tới API của bạn và thường có nguy cơ **một message ít tin cậy kích hoạt worker có quyền mạnh**.

### 12.1. Các lớp kiểm tra cần tách

1. **Ingress:** HTTPS với xác minh server đúng ở phía client khi giao thức hỗ trợ; giới hạn size, rate và thời gian xử lý.
2. **Provenance:** xác minh MAC/chữ ký đúng giao thức của provider, trên đúng bytes và metadata quy định.
3. **Freshness:** kiểm tra timestamp/cửa sổ/nonce/event ID khi provider hỗ trợ, hạn chế replay.
4. **Schema:** chỉ chấp nhận event types/versions/field phù hợp.
5. **Business mapping:** tra cứu bản ghi của mình bằng providerRef, merchant/account/tenant; không tin tenantId do payload tự khai.
6. **State authorization:** chỉ chuyển trạng thái nếu thao tác phù hợp trạng thái thực và quyền nghiệp vụ.
7. **Idempotency:** một event hoặc logical operation không tạo tác động không mong muốn do duplicate.
8. **Audit/recovery:** có cách phân biệt lỗi tạm với event không hợp lệ, retry và DLQ giới hạn.

### 12.2. Ví dụ endpoint webhook có contract rõ

~~~typescript
async function handleProviderWebhook(
  rawBody: Uint8Array,
  headers: Headers
) {
  if (rawBody.byteLength > MAX_WEBHOOK_BYTES) {
    return { status: 413 };
  }

  // Dùng verifier chính thức/được thẩm định; không tự parse rồi
  // serialize lại trước bước xác minh nếu giao thức ký raw bytes.
  const verified = await providerSignatureVerifier.verify(rawBody, headers);
  if (!verified.valid) return { status: 401 };

  const event = providerEventSchema.safeParse(verified.payload);
  if (!event.success) return { status: 400 };
  if (!ALLOWED_EVENT_TYPES.has(event.data.type)) return { status: 400 };

  const payment = await paymentRegistry.findByProviderReference(
    event.data.providerReference
  );
  if (!payment || payment.providerAccountId !== verified.accountId) {
    return { status: 202 };
  }

  const outcome = await paymentWorkflow.applyVerifiedEventOnce({
    paymentId: payment.id,
    providerEventId: event.data.id,
    verifiedIssuer: verified.accountId,
    expectedVersion: payment.version
  });

  await audit.recordProviderOutcome(payment.id, outcome);
  return { status: 200 };
}
~~~

**Mã giả:** verifier cần thực hiện kiểm tra thời gian/replay theo provider hoặc phải bổ sung bước đó ở tầng thích hợp; applyVerifiedEventOnce phải có transaction/state guard/idempotency thực sự. Cần quyết định hành vi khi audit lỗi và cách provider hiểu status để retry. Chữ ký không thể thay bằng việc so sánh một secret string trong request body tùy ý.

### 12.3. Không chuyển tiếp toàn bộ webhook payload qua topic

Một raw webhook có thể chứa PII hoặc metadata nhạy cảm; nếu publish toàn bộ vào topic cho nhiều subscriber, dữ liệu vượt miền kiểm soát cần thiết. Ưu tiên event nội bộ tối thiểu chứa event ID, payment reference đã xác minh và scope server-side, để consumer cần thêm dữ liệu phải lấy từ API/registry có quyền.

## 13. Queue, broker và giao tiếp bất đồng bộ

Một queue là một **kênh giao tiếp có nhiều bên và nhiều thời điểm**, không chỉ một đường socket.

### 13.1. Những boundary cần vẽ

~~~mermaid
flowchart LR
    P["Producer / API"]
    BROKER["Broker: transport + ACL"]
    Q[("Topic + retention")]
    C["Consumer / privileged worker"]
    JOB[("Trusted job registry")]
    DB[("Scoped DB role")]
    DLQ[("Dead-letter queue")]
    P -->|"Authenticated publish"| BROKER
    BROKER --> Q
    Q -->|"Authenticated consume"| C
    Q --> DLQ
    DLQ -->|"Controlled replay"| C
    C --> JOB
    C --> DB
~~~

Khi review, cần biết ai có quyền publish và subscribe, broker dùng TLS thế nào, message nằm lại bao lâu, ai truy cập DLQ, công cụ replay có thể sửa payload không và consumer chạy với quyền gì.

### 13.2. Cơ chế kiểm soát theo lớp

- **Transport:** kết nối client-broker và broker-consumer được mã hóa/xác thực theo yêu cầu.
- **ACL:** danh tính producer/consumer chỉ được quyền trên đúng topic/queue và operation.
- **Message contract:** schema/version/type/size, provenance nếu đi qua trung gian không tin cậy.
- **Business authorization:** consumer đối chiếu requester/job/tenant/resource với nguồn có thẩm quyền.
- **State/time:** quyền còn hiệu lực hay job đã bị hủy/revoke, version và idempotency.
- **Storage:** retention, message encryption nếu cần, secret không bị ghi thừa.
- **Availability:** quota, backpressure, retry with bounds, DLQ.
- **Audit:** producer, requester, consumer identity, jobId và outcome.

### 13.3. Ví dụ anti-pattern

~~~json
{
  "eventType": "ExportReport",
  "tenantId": "tenant-b",
  "reportId": "B-93",
  "approved": true,
  "accessToken": "example-token-never-put-real-tokens-here"
}
~~~

Một consumer không được tin approved=true hoặc tenantId trong message như bằng chứng quyền. Tránh đưa access token của user vào queue vì token có thể hết hạn, sai audience, bị lộ qua retention/subscriber hoặc được dùng lại ngoài ngữ cảnh.

### 13.4. Thiết kế tốt hơn

Message chỉ mang jobId hoặc capability được thiết kế hẹp và kiểm chứng. Consumer lấy job registry: requester, tenant, resource, allowed fields, version, expiry, trạng thái và provenance; kiểm tra quyền thực thi phù hợp chính sách; dùng IAM/DB role giới hạn. **Nguồn tin cậy nằm ở dữ liệu đã được server tạo và điểm enforcement**, không phải ở việc queue được gọi là nội bộ.

### 13.5. Retry/DLQ vẫn phải kiểm tra quyền

Một message từng bị DENY không trở thành hợp lệ khi được operator replay. Quyền sửa payload, replay và bypass policy là các capability khác nhau; thao tác khẩn cấp cần quy trình cấp quyền/audit riêng, không phải cờ force=true mà caller tùy ý chỉ định.

## 14. Service-to-service và API gateway: tránh confused deputy

Một API Gateway thường xác thực người dùng bên ngoài. Nhưng backend hoặc worker có thể có quyền rộng hơn caller. Khi một service nhận request và hành động bằng chính quyền của mình, nó có nguy cơ trở thành **confused deputy**.

### 14.1. Ví dụ nguy cơ

~~~text
User tenant A → HTTPS → Report API
Report API → mTLS → Generic Worker
Generic Worker → DB admin credential → mọi tenant

Nếu Report API hoặc worker tin reportId/tenantId tự khai,
user A có thể khiến worker đọc report của tenant B dù mọi hop dùng TLS.
~~~

### 14.2. Kiểm soát cần đặt đúng nơi

- API kiểm tra quyền requester trên action/resource trước khi tạo công việc.
- Worker xác minh nguồn job, job registry, state và business scope tại điểm thực thi.
- DB role/RLS giới hạn quyền kỹ thuật của worker và dữ liệu đọc được.
- Không đưa raw DB client, KMS Sign hoặc token rộng cho caller ít tin cậy.
- Gateway loại các header danh tính giả và backend có trust boundary riêng.
- Token audience phù hợp từng service; không dùng một bearer token cho mọi backend.
- Kênh gọi dịch vụ có TLS/mTLS hoặc bảo mật transport theo mô hình đe dọa.

### 14.3. Tách decision khỏi enforcement

Policy decision point (PDP) có thể trả ALLOW/DENY theo subject, action, resource và context. Policy enforcement point (PEP) **phải bảo đảm** không có side effect khi DENY/INDETERMINATE, kể cả ở worker, download broker, webhook consumer hoặc đường quản trị. TLS không cung cấp PEP cho nghiệp vụ.

## 15. Database, storage và kết nối hạ tầng

Kết nối từ application tới database, cache, object storage, secret manager và telemetry là các kênh có thể mang dữ liệu hoặc capability nhạy cảm.

### 15.1. Database TLS và role scope

- Xác minh endpoint/database identity bằng cấu hình certificate phù hợp; không dùng chế độ “encrypt nhưng tin mọi certificate” như giải pháp mặc định.
- Không dùng DB superuser cho workload chỉ cần đọc báo cáo.
- Áp dụng quyền theo schema/table/row hoặc RLS khi phù hợp, kiểm tra bypass roles.
- Không log raw SQL parameters nếu chứa secret/PII.
- Quản lý credential/rotation qua secret manager hoặc identity được hỗ trợ.
- Kiểm tra connection pool có mang tenant/session state từ request A sang B không.

TLS bảo vệ đường đi; **DB authorization vẫn quyết định ai được xem/sửa dữ liệu nào**.

### 15.2. Object storage

Kết nối HTTPS/SDK hợp lệ không tự cho user quyền tải mọi object. Bucket policy, object ACL, workload IAM, prefix/tenant scope, private-by-default và download broker phải được thiết kế riêng. Presigned URL là một dạng capability có hạn sử dụng và nguy cơ lộ qua log/email/analytics.

### 15.3. Cache và search

Dữ liệu riêng trong cache/CDN có thể bị trả chéo user nếu cache key chỉ dựa vào URL hoặc resourceId. Search có thể làm lộ tên file, snippet, count/facet của tài liệu ngoài quyền. Review phải bao gồm **tập dữ liệu được phép** và các quyết định cache theo subject/tenant/context, không chỉ mã hóa transport.

## 16. Quản lý khóa, chứng chỉ và secret của kênh

Một kênh có mã hóa chỉ an toàn khi **vật liệu mật mã và quyền quản trị** được kiểm soát.

### 16.1. Danh mục cần quản lý

| Vật liệu | Quyền tối thiểu | Vòng đời cần thiết |
|---|---|---|
| **TLS private key** | Chỉ endpoint được cấp identity cần dùng; hạn chế đọc/export. | Phát hành, lưu bảo mật, rotation, revoke và thay khi nghi lộ. |
| **CA/trust roots** | Chỉ người/hệ thống quản trị trust được thay. | Phân phối, version, deprecate và rollover. |
| **Client certificate/workload identity** | Gắn service/role cụ thể, không dùng chung tùy tiện. | Cấp phát, TTL, tự động gia hạn và thu hồi. |
| **Webhook signing secret/key** | Chỉ receiver/provider phù hợp; không đẩy cho plugin/log. | Rotation có overlap/dual-key khi giao thức hỗ trợ. |
| **Access token/API key** | Audience, scope, TTL; không ghi vào URL/log. | Issue, revoke, rotate, incident response. |
| **Message encryption/signing key** | Theo mục đích, tenant hoặc consumer khi cần. | Key ID/version, rotation, xử lý message tồn đọng. |
| **KMS policy/grant** | Quyền Sign/Decrypt/Encrypt giới hạn theo nhiệm vụ. | Audit, revoke, key policy review và recovery. |

### 16.2. Rotation phải được thiết kế, không chỉ ghi “rotate thường xuyên”

Cần trả lời: ai khởi tạo key mới, cấp cho endpoint nào, client nào chấp nhận trust mới, bao lâu hai khóa cũ/mới cùng tồn tại, message cũ được xử lý thế nào, có rollback an toàn không và khi nghi rò secret thì buộc hủy quyền ra sao. Một thay key quá nhanh có thể làm gián đoạn dịch vụ; một khóa cũ được chấp nhận vô thời hạn có thể kéo dài hậu quả sự cố.

### 16.3. Quyền sửa trust policy cũng là quyền đặc quyền

Một developer không có private key nhưng có thể sửa image của signing proxy hoặc trust roots của service có thể gián tiếp chiếm kênh. Phải xem CI/CD, deployment, secret manager, CA administration, KMS policy và quyền sửa gateway config như **control plane nhạy cảm**.

### 16.4. Không để secret đi qua interface không cần thiết

Thay vì getProviderApiKey() trả plaintext cho mọi caller, cung cấp operation hẹp qua connector giữ key, ví dụ submitApprovedPayment(paymentId). Nhưng nếu operation cho gửi amount/keyId tùy ý mà không xác minh quyền, connector vẫn có thể bị lạm dụng. **Giấu secret và giới hạn nghiệp vụ phải đi cùng nhau**.

## 17. Bảo vệ giao tiếp ra bên thứ ba và chống SSRF

Một backend có network access rộng nhưng nhận URL do user/plugin kiểm soát có thể bị dùng để gọi endpoint nội bộ, metadata service hoặc hệ thống không được phép. Đó là đường **server-side request forgery (SSRF)**; HTTPS trên đường bị lạm dụng không ngăn service kết nối sai đích.

### 17.1. Hạn chế API HTTP tổng quát

~~~typescript
// KHÔNG AN TOÀN khi URL do user quyết định và client có egress rộng.
async function fetchForUser(url: string) {
  return privilegedHttpClient.get(url);
}
~~~

Đối với một chức năng lấy hóa đơn từ đối tác, interface phù hợp hơn có thể là fetchInvoiceFromApprovedPartner(partnerId, invoiceRef), trong đó host xác định endpoint từ cấu hình server-side.

### 17.2. Kiểm soát egress theo threat model

- Chỉ cho phép provider/host/protocol/method cần thiết.
- Xác minh DNS, địa chỉ kết nối thực, redirect và biến đổi hostname theo chính sách; ngăn tới metadata/private/internal network khi không được phép.
- Không forward Authorization header, cookie hoặc secret tới domain không được duyệt.
- Giới hạn response size, timeout, redirect count và tài nguyên xử lý.
- Xác minh TLS server identity của provider; không bỏ kiểm tra hostname.
- Xác thực/validate nội dung nhận về trước khi đưa vào xử lý nghiệp vụ.
- Ghi audit với metadata tối thiểu, tránh URL chứa token.

### 17.3. Một nhà cung cấp hợp lệ vẫn là một ranh giới tổ chức

Khi gửi dữ liệu sang vendor, cần biết hợp đồng dữ liệu, field/purpose được phép, retention, khả năng thu hồi/xóa, nơi log và ai bên vendor truy cập. TLS chỉ bảo vệ đường đi đến endpoint: **bên nhận hợp lệ có thể lưu hoặc phân phối lại dữ liệu sau khi giải mã**.

## 18. Giao thức khác: WebSocket, email, file transfer và DNS

Thiết kế kênh không chỉ giới hạn HTTPS request-response.

### 18.1. WebSocket và server-sent events

- Sử dụng WSS khi kênh đi qua mạng không tin cậy hoặc mang dữ liệu nhạy cảm.
- Xác thực session/connection và phân quyền **mỗi subscription hoặc resource**.
- Kiểm tra origin/cookie handling khi browser có thể thiết lập kết nối cross-site.
- Recheck hoặc xác định hành vi khi quyền/tenant đổi trong phiên dài.
- Giới hạn message size, connection count, timeout, heartbeat và quota.
- Không broadcast dữ liệu của tenant A cho room/topic mà tenant B subscribe được.

### 18.2. Email và outbound notification

Email qua các máy chủ chuyển tiếp không mặc nhiên là kênh mã hóa đầu-cuối cho nội dung khách hàng. Khả năng TLS giữa các mail server có thể phụ thuộc cơ chế cấu hình/khả năng của hai bên. Với dữ liệu rất nhạy cảm, cân nhắc gửi **thông báo tối thiểu và link vào cổng có xác thực**, thay vì đính kèm toàn bộ dữ liệu; link cũng cần TTL/scope và kiểm soát forward.

### 18.3. File transfer

SFTP/SSH, HTTPS upload/download hoặc các cơ chế truyền file chuyên dụng có thể phù hợp tùy tích hợp. Cần xác minh host key/certificate, credential, quyền file, thư mục/prefix, filename/path, integrity/checksum theo mục đích, retention và retry. Không kết luận kênh an toàn chỉ vì có password được gửi qua một kết nối “nội bộ”.

### 18.4. DNS và service discovery

Tên host được phân giải qua DNS hoặc service discovery có thể ảnh hưởng đích kết nối. **DNS name hoặc service label không thay xác thực server identity**. Khi cần ngăn SSRF hoặc kết nối trái policy, kiểm tra địa chỉ thực và đường chuyển hướng là phần của thiết kế egress. DNS encryption có thể giảm một số hình thức quan sát/can thiệp DNS, nhưng không tự giải quyết quyền endpoint và metadata còn lại.

## 19. Fail secure: điều gì xảy ra khi kênh không đáng tin hoặc bị lỗi?

Thiết kế kênh cần quy định lỗi ngay từ đầu thay vì để caller tự chọn fallback.

| Sự cố | Anti-pattern | Hành vi an toàn theo ngữ cảnh |
|---|---|---|
| **Certificate hết hạn/hostname sai** | Tắt certificate verification. | Không gửi secret trên kết nối chưa xác minh; sửa cert/trust/config. |
| **mTLS handshake thất bại** | Chuyển sang HTTP hoặc cho phép mọi service nội bộ. | Không mở quyền; dùng đường dự phòng đã được đánh giá và xác thực nếu có. |
| **PDP timeout** | Gateway/worker bỏ qua authorization. | Không thực hiện protected action khi chưa có ALLOW phù hợp. |
| **Webhook signature invalid** | Tin event vì đến từ IP “quen”. | Từ chối side effect; quan sát, xử lý retry theo protocol. |
| **Replay store unavailable** | Mặc định event chưa từng xử lý. | Không tạo side effect nhạy cảm không thể kiểm chứng; lỗi/retry giới hạn. |
| **KMS/key rotation lỗi** | Chuyển sang plaintext hoặc hard-coded key. | Không làm yếu bảo vệ; lỗi tạm/khôi phục có kiểm soát. |
| **Broker redelivery** | Thực hiện lại side effect không điều kiện. | Kiểm tra idempotency/state và đối soát. |
| **Audit sink unavailable** | Bỏ log và tiếp tục mọi hành động nhạy cảm. | Theo policy: buffer bền, hạn chế chức năng hoặc dừng action đòi audit. |
| **Provider timeout sau gửi request** | Gửi lại lệnh thanh toán bằng operation ID mới. | Xử lý UNKNOWN_OUTCOME và đối soát/idempotency. |
| **Rate limit service lỗi** | Cho phép vô hạn request/handshake. | Áp dụng giới hạn cục bộ/cấu hình an toàn nếu có. |

### 19.1. Không phải mọi lỗi đều cần dừng toàn hệ thống

Fail secure nghĩa là **không tạo quyền mới hoặc giảm mức bảo vệ ngoài quyết định đã duyệt**. Một trang nội dung công khai có thể tiếp tục khi authorization service cho chức năng thanh toán lỗi, nếu hai đường độc lập. Những tính năng phụ thuộc vào danh tính/khóa không xác minh được phải bị hạn chế tương ứng.

### 19.2. Phân biệt retryable và permanent errors

Một cert invalid hoặc signature invalid thường không nên được retry liên tục mà không thay đổi điều kiện. Một timeout tạm có thể retry với backoff, giới hạn số lần, deadline và idempotency. Retry storm vào dịch vụ dùng chung có thể trở thành denial of service cho các tenant khác.

## 20. Availability: kênh an toàn cũng phải chống lạm dụng tài nguyên

Confidentiality và authentication không chặn một user đã đăng nhập gửi hàng triệu request. Với kênh có TLS handshake, WebSocket hoặc broker, cần:

- Giới hạn số kết nối đồng thời, handshake và request theo actor/tenant/workload.
- Timeout hợp lý cho header, body, idle connection, downstream call.
- Kích thước body, file, message và độ phức tạp query.
- Quota, backpressure, priority hoặc bulkhead cho worker pool dùng chung.
- Circuit breaker và retry được kiểm soát; không biến chúng thành đường bypass quyền.
- Giám sát saturation, error rate, handshake failures, queue lag và drop.
- Cơ chế giảm công suất an toàn khi provider/KMS/PDP không khả dụng.

**Availability là một phần của thiết kế an toàn.** Một tenant gửi hàng loạt export qua kênh TLS hợp lệ vẫn có thể làm cạn pool của các tenant khác nếu thiếu giới hạn và cô lập.

## 21. Case study: thiết kế secure communication cho SaaS export và payment webhook

Một nền tảng có hai tenant A và B. User A chỉ được đọc report A-17, không được đọc B-93. Browser gọi Report API qua CDN, job được xử lý qua broker, worker lấy dữ liệu DB, ghi file vào object storage. Một provider thanh toán gửi webhook; một plugin xuất PDF chỉ được đọc tài liệu user chọn.

### 21.1. Thiết kế ban đầu và lỗ hổng

~~~text
Browser -- HTTPS --> CDN -- HTTP --> Report API
Report API -- plaintext queue --> Shared Worker
Shared Worker -- DB admin role --> Multi-tenant DB
Worker -- static storage API key --> Object storage
External provider -- HTTPS --> Webhook endpoint
Plugin -- raw host token --> DB and network

Những giả định sai:
- Có HTTPS ở ngoài => mọi hop đều an toàn.
- Queue nội bộ => message được phân quyền.
- Static token mạnh => ít lỗi vận hành, không cần role riêng.
- Webhook có chữ ký => event không thể bị replay.
- Plugin nằm trong container => có thể trao credential host.
~~~

Thiết kế này có thể thỏa yêu cầu functional demo nhưng không giữ được boundary khi có producer bị chiếm, thông tin xuất sai tenant hoặc token bị lộ.

### 21.2. Kiến trúc đề xuất

~~~mermaid
flowchart TD
    U["User tenant A"]
    EXT["Provider webhook"]
    subgraph EDGE["Edge / ingress"]
      CDN["CDN: TLS endpoint + security config"]
      GW["API gateway: authenticate caller"]
      WEB["Webhook receiver: signature + replay check"]
    end
    subgraph APP["Application trust boundaries"]
      API["Report API: object authorization"]
      REG[("Approved job registry / outbox")]
      POL["Policy service"]
      DL["Download broker"]
    end
    subgraph ASYNC["Async identity and transport"]
      Q["Broker: TLS + topic ACL"]
      W["Worker: short-lived identity + scoped job"]
    end
    subgraph DATA["Data / secret boundaries"]
      DB[("Tenant-scoped DB access")]
      OUT[("Private output objects")]
      KEY[("KMS / managed keys")]
    end
    PLUG["Isolated plugin + capability broker"]
    AUD[("Protected audit / sanitized observability")]
    U -->|"HTTPS + verified cert"| CDN
    CDN -->|"Authenticated TLS"| GW
    GW --> API
    EXT -->|"HTTPS callback"| WEB
    WEB -->|"Verified event reference"| REG
    API --> POL
    API -->|"Persist approved job"| REG
    REG --> Q
    Q -->|"Authenticated delivery"| W
    W --> REG
    W -->|"DB TLS + least privilege"| DB
    W -->|"HTTPS + IAM scope"| OUT
    W -->|"Restricted operation"| KEY
    U -->|"Authorized download"| DL
    DL --> OUT
    PLUG -->|"Selected document capability"| API
    API --> AUD
    WEB --> AUD
    W --> AUD
~~~

Sơ đồ là **mô hình thiết kế**, không chứng minh thực tế mọi đoạn có TLS/mTLS. Trong triển khai cần xác minh TLS termination, direct backends, broker/client policy, IAM, cert lifecycle, plugin egress và đường replay.

### 21.3. Ma trận an toàn theo từng kênh

| Kênh | Danh tính cần xác minh | Bảo vệ dữ liệu | Quyền và side effect | Rủi ro còn lại |
|---|---|---|---|---|
| Browser → CDN | Server cert/hostname, phiên user ở ứng dụng. | HTTPS, policy cookie/HSTS và hạn chế log. | User read/export theo object. | Browser bị chiếm, extension và metadata. |
| CDN → API | Peer/ingress identity và đường vào được bảo vệ. | TLS hoặc phương án đã đánh giá, không tin header giả. | PEP API cho report/tenant. | Edge có plaintext và quyền cấu hình. |
| API → broker | Producer workload identity/ACL. | TLS, event schema tối thiểu. | Chỉ publish job được phê duyệt. | Producer bị chiếm hoặc replay. |
| Broker → worker | Consumer identity/ACL và job provenance. | TLS, retention/quyền DLQ. | Recheck registry, state và idempotency. | Worker runtime compromise. |
| Worker → DB | DB identity + workload DB role. | TLS, không log PII; role hạn quyền. | Query chỉ đúng tenant/report/fields. | Sai RLS/context hoặc role rộng. |
| Worker → storage | Storage identity/IAM. | HTTPS, private object, TTL khi cấp URL. | Ghi/đọc đúng job output. | Link bị chia sẻ, object copy. |
| Provider → webhook | Signature/MAC và account mapping. | HTTPS, replay defense, schema. | Chuyển trạng thái chỉ khi hợp lệ. | Khóa signing bị lộ, provider compromise. |
| Plugin → host | Plugin/installation/invocation identity. | IPC/broker phù hợp + isolation. | Capability đúng selected document. | Runtime escape, dữ liệu đã cho phép. |
| Service → audit/vendor | Workload identity + provider endpoint. | TLS và data minimization. | Chỉ metadata được phê duyệt. | Vendor retention/bản sao dữ liệu. |

### 21.4. Các bước triển khai theo mức ưu tiên

1. Lập inventory mọi hop và chỗ TLS kết thúc; xử lý những đoạn plaintext mang dữ liệu nhạy cảm không được chấp thuận.
2. Chuẩn hóa xác minh peer và danh tính workload, bỏ các đường bypass certificate verification.
3. Kiểm tra API token/session và object-level authorization cho user/tenant.
4. Giới hạn quyền broker, DB, storage, KMS và service account theo nhiệm vụ.
5. Xây job registry/server-side scope, replay defense và idempotency cho async/provider.
6. Loại raw secret khỏi plugin, log, event, URL; giới hạn egress.
7. Thiết kế vòng đời cert/token/key và fail-secure fallback.
8. Kiểm thử negative, chaos/fault injection, rotation và audit; ghi ADR và owner.

## 22. Kiểm thử secure communication: đừng dừng ở “kết nối thành công”

Một test chỉ chứng minh HTTPS trả 200 không chứng minh có xác minh peer đúng, không có path downgrade, quyền theo object chính xác hoặc message replay bị chặn.

### 22.1. Kiểm thử transport identity

- Cert server đúng và còn hạn → kết nối thiết lập.
- Cert sai hostname → từ chối.
- Cert chain không được tin → từ chối.
- Cert hết hạn hoặc chưa hiệu lực → từ chối theo xác minh.
- Client certificate thiếu/sai identity ở mTLS-required path → từ chối.
- Không thể truy cập trực tiếp backend bằng HTTP/plaintext ngoài policy.
- Không có cấu hình production tắt TLS verification, kể cả fallback.
- Rotation/trust bundle rollover diễn ra với kết quả mong đợi.

### 22.2. Kiểm thử quyền và data exposure

- Token sai issuer/audience/expiry/scope → không cấp quyền.
- User A gọi reportId của tenant B → không có dữ liệu/side effect trái quyền.
- Producer không được cấp ACL không publish job nhạy cảm.
- Consumer không dùng approved=true trong message làm bằng chứng.
- Workload bị giới hạn IAM không truy cập DB/storage/KMS ngoài scope.
- Logs/trace/webhook/topic không chứa secret hoặc PII không cần thiết.
- Presigned URL không mở rộng object/method/TTL đã cấp.
- Plugin không nhận raw host credentials hay dữ liệu tenant khác.

### 22.3. Fault injection

Giả lập PDP timeout, broker redelivery, mất kết nối khi provider đã xử lý, cert rotation lỗi, KMS unavailable, cache stale và DLQ replay. Kiểm tra **phản hồi lẫn trạng thái cuối**: DB, file, external provider call, queue, audit và quyền thật của runtime.

## 23. Ma trận kiểm thử chi tiết

Dùng tài khoản, domain, certificate và dữ liệu test thuộc phạm vi được cho phép. Không chủ động thử trên host hoặc tenant của bên thứ ba ngoài quyền.

| ID | Boundary | Tình huống | Tiêu chí đạt |
|---|---|---|---|
| **SC-01** | Client → HTTPS server | Server certificate hợp lệ, đúng identity. | Client kết nối theo chính sách. |
| **SC-02** | Client → HTTPS server | Sai hostname/SAN. | Client từ chối; không gửi credential. |
| **SC-03** | Client → HTTPS server | CA không tin cậy hoặc certificate hết hạn. | Kết nối bị từ chối, không fail-open. |
| **SC-04** | HTTPS config | Thử protocol/cipher không được cho phép theo policy. | Không thương lượng chế độ yếu ngoài policy. |
| **SC-05** | Gateway → backend | Thử truy cập thẳng backend hoặc plaintext path. | Network/service policy chặn đường ngoài dự kiến. |
| **SC-06** | Service-to-service | Client mTLS không có cert hoặc dùng identity khác. | Server từ chối hoặc không cấp operation. |
| **SC-07** | Token → API | Token sai audience/issuer/expiry. | Không được authenticate cho API này. |
| **SC-08** | Browser → API | Tự gửi X-User-Id/X-Tenant-Id: admin/B. | Backend chỉ tin context được xác minh. |
| **SC-09** | API → data | User A đọc report của tenant B. | Không có dữ liệu/side effect ngoài quyền. |
| **SC-10** | API → output | ALLOW preview nhưng không export. | Không cấp full PDF/CSV ngoài quyền. |
| **SC-11** | Service → DB | DB TLS peer identity sai. | Client không bỏ verification để kết nối. |
| **SC-12** | Worker → DB | Report worker dùng role thực để đọc bảng payment. | DB policy chặn khi không thuộc nhiệm vụ. |
| **SC-13** | API → broker | Producer ít quyền publish topic nhạy cảm. | Broker/consumer từ chối, không tạo tác động. |
| **SC-14** | Broker → worker | Message có tenant=B/approved=true giả. | Consumer dùng registry và authorization có thẩm quyền. |
| **SC-15** | Retry/DLQ | Replay event đã xử lý. | Không tạo side effect ngoài logical operation. |
| **SC-16** | Webhook ingress | Signature bị sửa/sai key. | Không áp dụng business event. |
| **SC-17** | Webhook replay | Gửi lại eventId/timestamp cũ. | Replay/state checks xử lý theo contract. |
| **SC-18** | Webhook mapping | Chữ ký đúng nhưng paymentRef không thuộc account. | Không sửa payment/tenant khác. |
| **SC-19** | Payload encryption | Tamper ciphertext/tag/message metadata. | Không giải mã/xử lý thành công ngoài chính sách. |
| **SC-20** | Key rotation | Message từ key cũ trong overlap đã duyệt. | Xử lý đúng key version/expiry; không accept vô thời hạn. |
| **SC-21** | Browser session | Cookie thiếu Secure hoặc lộ qua URL/log. | Policy/cấu hình phát hiện và sửa; không truyền secret trái phạm vi. |
| **SC-22** | WebSocket | User tenant A subscribe topic của B. | Subscription/event authorization chặn. |
| **SC-23** | Cache/CDN | A tạo response riêng, B gọi cùng URL. | Không nhận dữ liệu A; cache policy đúng. |
| **SC-24** | Object download | URL ký sẵn đổi method/object hoặc hết hạn. | Không dùng được ngoài scope/hạn đã ký. |
| **SC-25** | SSRF/egress | Input URL trỏ vào private/metadata endpoint test. | Service không kết nối đích trái policy. |
| **SC-26** | Plugin/host | Plugin thử gọi host API hoặc đọc dữ liệu ngoài job. | Capability broker/identity chặn. |
| **SC-27** | Logging | Request có sentinel token/PII. | Log/trace không chứa dữ liệu bị cấm. |
| **SC-28** | Policy outage | PDP không thể đánh giá operation nhạy cảm. | Không có protected side effect trước ALLOW. |
| **SC-29** | Cert expiry/rotation | Chứng chỉ cũ bị thu hồi hoặc hết hạn. | Kênh xử lý theo trust/revoke policy, không downgrade. |
| **SC-30** | Provider timeout | Provider xử lý nhưng response thất lạc. | Reconcile/idempotency ngăn side effect trùng. |
| **SC-31** | Shared availability | Tenant A flood job/connection ở mức test. | Quota/bulkhead bảo vệ tenant B theo mục tiêu. |
| **SC-32** | CI/CD/control plane | Role deploy ít quyền sửa trust roots/IAM rộng. | Không được nâng quyền; change control/audit đúng. |
| **SC-33** | Early data | Non-idempotent request thử qua TLS early data nếu bật. | Không thực hiện side effect bị replay trái policy. |
| **SC-34** | Good path | User B được quyền đọc B, webhook hợp lệ xử lý một lần. | Luồng hợp lệ hoạt động; negative tests không PASS giả. |

### 23.1. Test chứng minh “không side effect”

HTTP 403 hoặc lỗi handshake chỉ là một phần chứng cứ. Với lệnh thanh toán, export, quyền admin hoặc sign KMS, cần xác minh rằng **không có job trái quyền, object bị tạo, DB thay đổi, provider call, chữ ký hoặc audit gap**. Với test transport, cần chứng minh client **không gửi secret trước khi xác minh thành công** theo semantics giao thức và library.

### 23.2. Mã giả test replay webhook

~~~typescript
test("webhook replay không làm tăng số lần thực thi refund", async () => {
  const fixture = fixtures.validSignedProviderEventForTestPayment();
  const first = await webhookHarness.deliver(fixture);
  const second = await webhookHarness.deliver(fixture);

  expect(first.accepted).toBe(true);
  expect(second.duplicateOrNoOp).toBe(true);
  expect(await payments.providerRefundCallCount(fixture.paymentId)).toBe(1);
  expect(await audit.hasInvalidStateTransition(fixture.paymentId)).toBe(false);
});
~~~

Đây là mã giả cho kiểm thử có quyền. Test thật phải xác minh event đã tới consumer và side effect thực sự được xử lý; nếu worker không chạy, việc “không có double refund” có thể chỉ là PASS giả.

## 24. Checklist security design review cho từng kênh

Một checklist hữu ích đi từ **đường đi → danh tính → nội dung → quyền → thời gian → vận hành**:

- [ ] Mọi hop, proxy, TLS termination và consumer có mặt trong sơ đồ DFD chưa?
- [ ] Đã phân loại dữ liệu, secret, capability và metadata đi trên từng hop?
- [ ] Mỗi peer có danh tính mong đợi và cơ chế xác minh độc lập với dữ liệu caller tự khai?
- [ ] TLS/mTLS hoặc cơ chế bảo vệ transport được áp dụng đúng endpoint, không có downgrade/bypass?
- [ ] Certificate hostname/chain/expiry, trust roots và crypto policy được xác minh?
- [ ] Quyền cấp/phát hành/thu hồi chứng chỉ, key, token và trust policy đã bị giới hạn?
- [ ] Access token/session đúng issuer, audience, expiry, scope và cách lưu?
- [ ] Có PEP theo action/resource/tenant, kể cả queue/worker/download và đường phụ?
- [ ] Các header identity do client gửi đã bị loại, và backend direct path được kiểm soát?
- [ ] Message đi qua broker có provenance, schema, TTL/retention và replay/idempotency?
- [ ] Webhook có xác thực nguồn **và** mapping/state authorization?
- [ ] Mã hóa payload hoặc chữ ký ở mức message có cần thiết với trung gian không được tin không?
- [ ] Plaintext và dữ liệu lưu lại có được kiểm soát tại CDN, cache, logs, DLQ và vendor?
- [ ] HTTP clients, redirects, egress và DNS có hạn chế đích phù hợp để chống SSRF?
- [ ] Secret và presigned URL không bị đặt vào URL/log/error hoặc gửi cho plugin không cần?
- [ ] HSTS, cookie, WebSocket, CORS và CSRF/XSS defenses được xét theo phạm vi browser?
- [ ] Timeout, rate, connection quota, backpressure và retry có giới hạn?
- [ ] Khi xác minh cert/policy/key thất bại, không fallback sang plaintext/ALLOW?
- [ ] Kịch bản revocation, key rotation, cert rollover, incident và restore đã được thử?
- [ ] Có test âm, fault injection, đối chứng thành công và audit của kết quả thật?
- [ ] Owner của từng kênh, chính sách, credential và rủi ro còn lại đã rõ?

Không cần áp dụng mọi biện pháp ở cùng độ sâu cho một kênh public static content và kênh payment signing. Checklist là công cụ tạo câu hỏi, **threat model và yêu cầu kinh doanh quyết định lựa chọn cuối cùng**.

## 25. Mẫu ADR: Secure communication cho hệ thống export và webhook

~~~text
Tiêu đề:
  Kênh giao tiếp bảo vệ dữ liệu và command trong SaaS nhiều tenant

Vấn đề:
  HTTPS ở edge nhưng các hop nội bộ, queue, DB, plugin và webhook
  có các ranh giới quyền và bảo mật không được định nghĩa đầy đủ.

Tài sản:
  Report tenant A/B, PII, file export, API token, signing keys,
  payment state, object storage, job registry, audit và control plane.

Threat model:
  Attacker có thể quan sát/điều khiển một phần mạng;
  user tenant A có token hợp lệ nhưng ít quyền;
  producer/plugin/worker có thể bị chiếm;
  webhook có thể đến trùng hoặc muộn;
  chưa giả định attacker có quyền root/cloud admin.

Thiết kế:
  Browser/edge/backend dùng TLS xác minh đúng peer theo từng hop.
  Service-to-service dùng workload identity/mTLS khi phù hợp.
  API xác thực access token đúng audience và phân quyền resource.
  Queue dùng TLS, producer/consumer ACL và approved job registry.
  Webhook verify signature, replay, mapping và business state.
  DB/storage/KMS sử dụng identity, secret/key và quyền tối thiểu.
  Private output, download broker và TTL/scope cho URL tải.
  Plugin dùng capability broker, không raw host credential.

Ranh giới và dữ liệu:
  B1 browser→edge; B2 edge→API;
  B3 API→broker→worker; B4 worker→DB/storage/KMS;
  B5 vendor→webhook; B6 plugin→host;
  B7 runtime→audit/vendor; B8 CI/CD→trust/IAM.
  Ghi nơi có plaintext và bản sao dữ liệu.

Bất biến:
  User A không đọc/export tài nguyên tenant B.
  Không có protected side effect trước ALLOW có hiệu lực.
  TLS/cert failure không trở thành insecure fallback.
  Message replay không tạo tác động nghiệp vụ ngoài policy.
  Internal channel không tự cấp user/business authorization.
  Token/secret không bị phát vào log/URL/event/plugin.

Khóa và vòng đời:
  CA trust roots, cert issue/expiry/revocation/rotation;
  API/session token TTL, issuer/audience/scope/revoke;
  webhook key rollover và xử lý sự kiện còn lưu;
  KMS policy và audit quyền cấp/cập nhật.

Failure policy:
  Invalid cert/signature -> từ chối.
  PDP/KMS unavailable -> không thực hiện action phụ thuộc quyền/key.
  Provider unknown outcome -> reconciliation trước retry.
  Retry/backpressure và quota có giới hạn, không fail-open.

Kiểm thử:
  SC-01..SC-34, gồm TLS identity, token, tenant A/B,
  broker ACL, replay, SSRF, logs, URL scope, fail-secure,
  cert rotation và side effects, có good-path đối chứng.

Đánh đổi:
  Tăng số TLS hop, credential, policy và overhead vận hành;
  đổi lại giảm kênh plaintext/giả danh/chia sẻ quyền không chủ đích.
  Tính sẵn sàng được hỗ trợ qua automation, timeout và recovery
  an toàn thay vì bỏ xác minh.

Rủi ro còn lại:
  Endpoint/CDN/vendor bị chiếm, traffic metadata,
  control plane privilege, dữ liệu đã phát không thu hồi hoàn toàn,
  token hoặc cert còn hiệu lực trong giới hạn chấp nhận được.

Owner và review:
  Platform, Security, API/worker domain owner, SRE.
  Review lại khi thêm endpoint, broker consumer, provider, CA,
  plugin, CDN, network route, token policy hoặc IAM mới.
~~~

## 26. Những hiểu lầm cần tránh

**“Đã dùng HTTPS thì toàn bộ hệ thống an toàn.”** HTTPS chỉ bảo vệ hop kết nối phù hợp. Dữ liệu sau TLS termination, queue, DB, storage, log và quyền nghiệp vụ vẫn cần thiết kế.

**“TLS encryption đủ để biết server là ai.”** Nếu client không xác minh certificate chain/hostname/identity, kênh được mã hóa có thể dẫn tới sai server. Mã hóa không tự thay xác thực peer.

**“Nội bộ không cần TLS hoặc authorization.”** Workload nội bộ có thể bị chiếm, network route có thể sai và quyền giữa services khác nhau. Thiết kế theo threat model và ranh giới thực.

**“mTLS đã chứng minh user được đọc mọi resource.”** mTLS xác thực workload ở kênh; user-level object authorization là bước khác.

**“Có chữ ký webhook thì message không thể bị replay.”** Chữ ký không tự ngăn gửi lại message cũ; cần xử lý freshness/state/idempotency.

**“Idempotency giúp chặn lệnh trái quyền.”** Idempotency chỉ giúp kiểm soát tác động do retry/duplicate theo contract; lần thực thi đầu có thể vẫn trái quyền nếu thiếu authorization.

**“Có KMS thì ai dùng Sign/Decrypt cũng an toàn.”** KMS có thể bảo vệ key, nhưng operation phải bị giới hạn theo chủ thể, key, mục đích và nghiệp vụ.

**“CORS là cơ chế bảo vệ API khỏi mọi caller.”** CORS là cơ chế browser, không thay authentication, authorization hoặc network policy.

**“Tắt verify cert là ổn nếu chỉ trong test.”** Cấu hình đó dễ bị sao chép vào production và không cung cấp bảo đảm peer identity; dùng trust root/fixture hợp lệ.

**“Tập trung mọi cert/token vào một service account mạnh sẽ đơn giản hóa.”** Dùng chung quyền rộng tăng blast radius khi bị chiếm; cần identity và privilege theo nhiệm vụ.

**“Mã hóa message thì không cần kiểm tra tenant.”** Message có thể được giải mã đúng tại endpoint nhưng chứa request cho tenant khác; authorization vẫn bắt buộc.

**“Bật service mesh là mọi đường phụ đã an toàn.”** Có thể có đường bypass mesh, control plane sai policy, hoặc service thiếu object authorization.

**“TLS ngăn rò token qua logs.”** Log, URL, browser storage và telemetry là các kênh ngoài transport encryption. Data minimization và access control cần áp dụng riêng.

**“Không phản hồi từ provider nghĩa là chưa thực hiện.”** Side effect có thể đã xảy ra trước timeout; cần trạng thái unknown và đối soát/idempotency.

**“Một phiên WebSocket được login là được subscribe mọi topic mãi mãi.”** Quyền theo topic/resource và policy thu hồi có thể thay đổi trong phiên dài.

## 27. Câu hỏi tự đánh giá

1. Thiết kế kênh giao tiếp an toàn khác việc “bật HTTPS” ở điểm nào?
2. Confidentiality, integrity, peer authentication và authorization giải quyết những câu hỏi khác nhau thế nào?
3. Vì sao TLS ở browser → CDN không đồng nghĩa dữ liệu được mã hóa đầu-cuối tới backend/DB?
4. Tại sao xác minh hostname và certificate chain là quan trọng ngay cả khi kết nối có encryption?
5. Khi certificate hết hạn, việc tắt verification để giữ uptime vi phạm nguyên tắc secure design nào?
6. mTLS xác minh điều gì? Vì sao worker đã mTLS vẫn không tự được đọc dữ liệu tenant khác?
7. Access token đúng chữ ký nhưng sai audience có nên được API chấp nhận không?
8. Tại sao một gateway phải loại/ghi đè header identity do client gửi?
9. CORS có bảo vệ API khỏi curl, script và service khác ngoài browser không?
10. Cookie Secure, HttpOnly và SameSite giúp gì, và chúng không thay thế kiểm soát nào?
11. Khi dùng TLS 1.3 early data cho request hoàn tiền, có nguy cơ nào cần phân tích?
12. Phân biệt chữ ký/MAC và mã hóa ở mức message. Khi nào mỗi cơ chế phù hợp?
13. Chữ ký webhook đúng có ngăn replay, thay đổi tenant hoặc lệnh không hợp lệ về nghiệp vụ không?
14. Idempotency khác replay protection và authorization ở điểm nào?
15. Vì sao một message trong queue có approved=true không đủ để worker thực hiện job?
16. Những quyền nào cần áp dụng cho producer, consumer và DLQ operator?
17. Khi worker dùng DB role admin qua kết nối TLS đúng, nguy cơ gì còn lại?
18. Một presigned URL có thể trở thành bearer capability ra sao? Cần xem TTL/scope/thu hồi thế nào?
19. Vì sao HTTP client nhận URL do user chọn vẫn có thể SSRF dù kết nối tới đích dùng HTTPS?
20. Một webhook nhận event từ nhà cung cấp có chữ ký hợp lệ nhưng providerRef sai account. Quy trình xử lý nên làm gì?
21. Nếu KMS tạm ngừng, fallback sang plaintext có phải phương án an toàn không?
22. Quyền sửa CA trust root hoặc deploy signing service có ảnh hưởng gì đến kênh giao tiếp?
23. So sánh bảo vệ giao tiếp trong REST, WebSocket, queue và email đối với dữ liệu riêng tư.
24. Một CDN có thể thấy plaintext ở điểm TLS termination. Cần review những quyền và bản sao dữ liệu nào?
25. Vì sao rate limit và backpressure thuộc secure communication chứ không chỉ performance?
26. Khi provider xử lý request nhưng client timeout, nên thiết kế retry như thế nào?
27. Những bài kiểm thử nào chứng minh client không chấp nhận server certificate giả?
28. Vì sao một test HTTPS trả 200 không chứng minh không có đường HTTP trực tiếp?
29. Hãy lập trust-boundary record cho kênh worker → KMS, gồm identity, operation, key, failure và test.
30. Vẽ một DFD cho SaaS có browser, CDN, API, broker, worker, DB và webhook; chỉ rõ mọi TLS termination, credential và PEP.
31. Viết ba invariants và ba negative tests cho kênh API → queue → privileged worker.
32. Trong ADR, cần ghi những quyết định về cipher/protocol policy, key rotation, fail-secure behavior và rủi ro còn lại nào?

**Kết luận:** **Thiết kế kênh giao tiếp an toàn** là thiết kế toàn bộ **đường truyền, danh tính, quyền, dữ liệu, thời gian và hành vi khi lỗi** cho mỗi tương tác có ý nghĩa bảo mật. TLS/mTLS, xác minh chứng chỉ và crypto primitives là nền tảng để bảo vệ kết nối; nhưng secure communication còn đòi **authorization theo action/resource/tenant, chống replay, idempotency, quản lý credential, hạn chế dữ liệu qua trung gian, kiểm soát egress, fail secure và phòng vệ chiều sâu**. Khi vẽ đúng các hop và điểm TLS kết thúc, đánh dấu trust boundary và kiểm thử cả đường chính lẫn đường phụ bằng danh tính thực, nhóm có thể bảo vệ thông tin và side effect **trước khi triển khai**, thay vì chỉ tin một biểu tượng ổ khóa trên trình duyệt.
