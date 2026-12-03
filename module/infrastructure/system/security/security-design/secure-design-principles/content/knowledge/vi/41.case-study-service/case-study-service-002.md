# Mutual TLS giữa service

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích **mutual TLS (mTLS)**: cả bên gọi và bên nhận đều trình bằng chứng danh tính bằng chứng chỉ trong quá trình thiết lập kết nối TLS, thay vì chỉ client xác minh server như mô hình HTTPS thông dụng.
- Phân biệt **mã hóa kênh**, **xác thực workload**, **phân quyền gọi API** và **quyền nghiệp vụ của người dùng cuối**; không nhầm “kết nối mTLS thành công” với “mọi thao tác được cho phép”.
- Phân tích trust boundary, nguồn phát hành chứng chỉ, trust anchor, danh tính trong SAN, vòng đời khóa bí mật và chính sách chấp nhận peer của một kiến trúc service-to-service.
- Thiết kế phương án triển khai mTLS trực tiếp hoặc qua proxy/service mesh, xác định rõ những chặng thực sự có bảo vệ TLS và những chặng còn tồn tại plaintext.
- Xây dựng cơ chế **deny by default**, đặc quyền tối thiểu và phòng vệ chiều sâu khi workload thiếu chứng chỉ, sai identity, hết hạn, không được ủy quyền hoặc control plane lỗi.
- Đánh giá xoay vòng chứng chỉ, tách môi trường, migration từ kết nối cũ, quan sát sự cố, hiệu năng và khả năng rollback mà không mở lại đường không xác thực.
- Thực hành kiểm thử chứng chỉ, policy, đường bypass, kết nối trực tiếp và API nghiệp vụ, rồi ghi nhận bằng chứng cho một quyết định kiến trúc trước khi phát hành.

**Bối cảnh module:** Bài thuộc chương *Case study service* trong mô-đun *Secure Design Principles*. Trọng tâm của module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện trust boundary, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai. mTLS là một kiểm soát hữu ích cho giao tiếp nội bộ, nhưng chỉ bảo vệ đúng phần kết nối và chính sách được thiết kế, cấu hình và kiểm chứng.

## 1. Bối cảnh case study: ba service xử lý đơn hàng

Một nền tảng SaaS đa tenant có ba workload chính:

- **Order Service** nhận lệnh tạo đơn từ API Gateway, kiểm tra actor và điều phối nghiệp vụ.
- **Inventory Service** kiểm tra tồn kho và giữ chỗ hàng hóa.
- **Payment Service** tạo yêu cầu thanh toán hoặc hoàn tiền với nhà cung cấp bên ngoài.

Các service chạy trên hạ tầng container. Ban đầu nhóm phát triển dùng HTTP giữa các service vì tất cả nằm trong cùng mạng nội bộ. Một vài endpoint nhận header `X-Service-Name` để phân biệt caller, còn network policy cho phép gần như mọi workload kết nối vào các cổng service.

```mermaid
flowchart LR
    U["Client / tenant user"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> D1[("Inventory DB")]
    P --> D2[("Payment DB")]
    X["Unrelated workload"] -. "Có thể gọi trực tiếp?" .-> P
    O -. "HTTP, X-Service-Name" .-> P
```

Nhóm được giao tăng cường bảo vệ kết nối service-to-service. Đề xuất là “bật mutual TLS giữa các service”.

Câu hỏi design review không dừng ở “đã bật TLS hay chưa”:

1. Ai phát chứng chỉ cho từng service, ai được tin cậy để phát và xác minh?
2. Trong chứng chỉ, **danh tính chính xác của workload** nằm ở đâu?
3. Payment Service có thể phân biệt Order Service với một workload không được phép khác không?
4. Nếu một workload hợp lệ bị chiếm quyền, mTLS có ngăn nó gọi API hoàn tiền không được phép không?
5. Khi chứng chỉ hết hạn hoặc chính sách cấp phát bị lỗi, hệ thống có tự quay về HTTP để giữ uptime không?
6. Nếu TLS chỉ kết thúc tại sidecar, chặng sidecar → ứng dụng còn nguy cơ gì?
7. Khi rollout chỉ một phần, service cũ và mới có thể tạo đường bypass nào?
8. Có thể thử bằng chứng chỉ/identity thật và chứng minh không có side effect trái quyền không?

Mục tiêu của case study là **biến mTLS thành một phần có thể xác minh của hợp đồng an ninh**, không coi nó là một công tắc làm toàn bộ mạng “đáng tin”.

## 2. mTLS là gì và bảo vệ điều gì?

### 2.1. TLS một chiều và mutual TLS

Với HTTPS thông dụng, client kiểm tra chứng chỉ server để có cơ sở tin rằng mình đang kết nối tới đúng đích. Client có thể xác thực người dùng ở lớp ứng dụng bằng cookie, token hoặc cách khác. **mTLS bổ sung việc server yêu cầu và xác minh chứng chỉ client trong quá trình bắt tay TLS**.

```mermaid
sequenceDiagram
    participant A as Order Service - TLS client
    participant B as Payment Service - TLS server
    A->>B: Bắt đầu kết nối TLS, tham số phiên
    B-->>A: Chứng chỉ server và bằng chứng sở hữu khóa
    A->>A: Xác minh chuỗi tin cậy, tên/danh tính đích, hiệu lực
    B-->>A: Yêu cầu chứng chỉ client
    A->>B: Chứng chỉ client và bằng chứng sở hữu khóa
    B->>B: Xác minh chuỗi tin cậy, danh tính client, chính sách chấp nhận
    Note over A,B: Chỉ sau handshake thành công mới gửi dữ liệu ứng dụng
    A->>B: Request nghiệp vụ trên kênh được bảo vệ
    B->>B: Authorization trên workload + action + resource
    B-->>A: Response được phép
```

Sơ đồ trên diễn giải về mặt khái niệm, không mô tả thứ tự chính xác từng thông điệp TLS 1.2/1.3. Chi tiết handshake, trao đổi khóa và yêu cầu chứng chỉ khác nhau theo phiên bản TLS và chế độ triển khai.

### 2.2. Những bảo đảm có thể đạt

Khi được cấu hình và vận hành đúng, mTLS giúp:

- **Bảo mật kênh truyền:** hạn chế bên không có quyền đọc được dữ liệu trên chặng TLS.
- **Toàn vẹn dữ liệu trên chặng:** phát hiện thay đổi bản tin trong quá trình truyền trên phiên TLS.
- **Xác thực hai peer:** xác minh bên sở hữu khóa riêng phù hợp với chứng chỉ được một hệ thống tin cậy cấp, theo chính sách danh tính đã cấu hình.
- **Giảm khả năng giả mạo caller:** một tiến trình không có credential hợp lệ khó được nhận là workload được cấp chứng chỉ.
- **Tạo đầu vào mạnh hơn cho policy:** service có thể dùng danh tính workload được xác minh từ kết nối để quyết định phương thức nào được gọi.

**mTLS không tự bảo đảm:**

- Người dùng cuối đã đăng nhập hoặc được phép mua/hoàn tiền.
- Mọi service có chứng chỉ đều được gọi mọi endpoint.
- Dữ liệu còn được mã hóa sau khi TLS kết thúc hoặc khi lưu trong database.
- Service không bị chiếm quyền, không lộ khóa riêng, không có logic lỗi.
- Không thể replay thao tác nghiệp vụ đã được cho phép, hoặc bảo vệ chống mọi loại lạm dụng bên trong ứng dụng.
- Chứng chỉ hợp lệ đồng nghĩa đúng **tenant**, đúng action hoặc đúng resource.

### 2.3. Một service có hai tư cách khi giao tiếp

Khi Order Service gọi Payment Service:

- Order Service là **TLS client** của kết nối tới Payment Service.
- Payment Service là **TLS server** của kết nối đó.
- Ở kết nối khác, Payment Service có thể là TLS client của một service khác.

Mỗi endpoint phải có chính sách rõ về **danh tính đích được kỳ vọng** và **danh tính caller được cho phép**. Không nhất thiết mọi service vừa đóng vai trò client vừa mở cổng server, nhưng mọi kết nối có yêu cầu mTLS phải kiểm chứng đúng cả hai bên.

## 3. Mô hình danh tính: chứng chỉ chứng minh ai?

### 3.1. Certificate, public key và private key

Thông thường, danh tính TLS được thể hiện bằng chứng chỉ X.509 gắn một public key với thông tin nhận dạng cùng chữ ký của nhà phát hành tin cậy. Workload giữ **private key** tương ứng để chứng minh quyền sở hữu khóa trong quá trình bắt tay.

Các thành phần liên quan:

| Thành phần | Ý nghĩa | Rủi ro cần kiểm |
| --- | --- | --- |
| Private key | Bí mật chứng minh sở hữu danh tính | Bị lộ, copy sang workload khác hoặc ghi vào image/log |
| Leaf certificate | Chứng chỉ trình cho peer | Sai danh tính, sai mục đích, hết hạn |
| Intermediate CA | Nhà phát hành trung gian trong chuỗi tin cậy | Cấp sai danh tính hoặc bị lạm dụng |
| Trust anchor/root | Điểm tin cậy cấu hình phía xác minh | Trust quá rộng hoặc sai môi trường |
| SAN | Trường chứa danh tính/tên đích theo profile sử dụng | Chỉ dựa vào CN hoặc match không chặt |
| Validity window | Khoảng hiệu lực chứng chỉ | Clock drift, không xoay vòng trước hạn |
| Key usage/EKU | Những mục đích sử dụng khóa/chứng chỉ khi profile yêu cầu | Dùng cert không được phép cho TLS client/server |
| Revocation/expiry | Cách ngừng chấp nhận credential | Chứng chỉ bị thu hồi nhưng phiên/kết quả cache còn sống |

**Trust anchor không phải danh sách toàn bộ service được phép gọi một API.** Nó cho biết chuỗi chứng chỉ có xuất phát từ nguồn tin cậy hay không; chính sách gọi API còn phải kiểm **danh tính cụ thể** và quyền tương ứng.

### 3.2. Cần có workload identity ổn định

Một danh tính như `order-service` hữu ích hơn một địa chỉ IP pod thay đổi liên tục. Một hệ thống có thể dùng SAN dạng DNS hoặc URI theo hồ sơ định danh workload. Ví dụ **URI minh họa theo kiểu SPIFFE**:

```text
spiffe://prod.example.test/ns/commerce/sa/order-api
spiffe://prod.example.test/ns/commerce/sa/inventory-api
spiffe://prod.example.test/ns/payments/sa/payment-api
```

Đây là **các giá trị giả lập**. Việc có URI trong SAN chỉ hữu ích khi hệ thống cấp phát, xác minh và ánh xạ identity thực sự tin cậy URI này. Không thể tự viết một chuỗi `spiffe://...` vào request header rồi coi đó là chứng minh danh tính.

Một điểm quan trọng: **định danh workload không phải end-user identity**. Khi Payment Service nhận yêu cầu từ `order-api`, mTLS có thể chứng minh peer workload là Order API theo chính sách. Nó không chứng minh user `alice` có quyền hoàn tiền đơn `ord_123`. Cần authorization theo actor, action, resource và tenant.

### 3.3. Đừng dùng địa chỉ IP hoặc header làm identity duy nhất

IP/port chỉ là thông tin định tuyến. Một địa chỉ có thể được tái sử dụng; reverse proxy có thể làm thay đổi địa chỉ nguồn; workload có thể bị di chuyển.

Header như:

```http
X-Service-Name: order-api
X-User-Role: administrator
X-Tenant-Id: tenant_B
```

đều có thể do caller đặt, trừ khi tồn tại cơ chế xác thực và bảo vệ nguồn của chúng. Nếu service chỉ dựa vào các header này để cấp quyền, bật TLS mã hóa dữ liệu **không tự ngăn giả mạo ở tầng ứng dụng**.

## 4. Thiết kế trust boundary cho case study

Để đánh giá đúng tác dụng của mTLS, không gom mọi thành phần trong một cluster vào cùng một miền tin cậy.

```mermaid
flowchart LR
    C["Client bên ngoài"] --> G["Gateway public TLS"]
    G --> O["Order Service / sidecar"]
    O <-->|"mTLS nội bộ"| I["Inventory Service / sidecar"]
    O <-->|"mTLS nội bộ"| P["Payment Service / sidecar"]
    P --> D[("Payment DB")]
    P --> V["Payment Provider"]
    U["Unrelated workload"] -. "Không có quyền" .-> P
    CP["Identity control plane"] -. "Cấp chứng chỉ / trust bundle" .-> O
    CP -.-> I
    CP -.-> P
```

Các ranh giới chính:

1. **Client → Gateway:** xác thực server phía public và xác thực người dùng theo API; không mặc định dùng chứng chỉ client của người dùng cuối.
2. **Gateway → Order Service:** gateway là workload caller; cần biết có mTLS giữa gateway và backend hay chỉ TLS một chiều/HTTP, và vì sao.
3. **Order → Inventory:** identity của Order được Inventory xác minh; thao tác giữ chỗ cần policy theo method.
4. **Order → Payment:** yêu cầu có thể ảnh hưởng tiền, nên cần caller identity, phân quyền ứng dụng và giới hạn giao dịch.
5. **Service → DB/Provider:** có thể là giao thức/boundary khác, cần kiểm soát riêng; mTLS giữa Order và Payment không bảo vệ tự động kết nối Payment → Database.
6. **Identity control plane → Workload:** quy trình phát chứng chỉ và trust bundle là boundary **cực kỳ nhạy cảm**. Nếu bị lạm dụng, attacker có thể tạo danh tính được nhiều service tin cậy.
7. **Observability/control plane:** telemetry và quản trị không được tự thừa hưởng quyền thực thi nghiệp vụ.

Một bản DFD đầy đủ cần thêm DNS/service discovery, ingress trực tiếp, luồng gọi từ worker, đường admin và dữ liệu không đồng bộ nếu tồn tại. Không nên bỏ qua một kết nối chỉ vì “nằm trong cluster”.

## 5. Security invariant trước khi bật mTLS

Nhóm thiết kế thống nhất các điều **phải luôn đúng**:

| ID | Security invariant | Phạm vi |
| --- | --- | --- |
| **INV-MTLS-01** | Kênh yêu cầu mTLS không chấp nhận peer thiếu chứng chỉ hoặc không xác minh được | Kết nối inbound/outbound |
| **INV-MTLS-02** | Service gọi kiểm tra đúng danh tính đích dự kiến, không chỉ kiểm “cert do CA nào đó ký” | Order → Payment/Inventory |
| **INV-MTLS-03** | Payment/Inventory chỉ chấp nhận **workload caller** thuộc tập được cấp phép cho từng operation | Service authorization |
| **INV-MTLS-04** | Dù caller workload hợp lệ, action nghiệp vụ còn cần actor, resource, tenant và điều kiện phù hợp | Business authorization |
| **INV-MTLS-05** | Không có đường plaintext, direct port hoặc route legacy cho phép bypass policy bắt buộc | Mesh/ingress/network |
| **INV-MTLS-06** | Khi cert hết hạn/sai/trust bundle lỗi, hệ thống không chuyển thành allow hoặc HTTP không bảo vệ | Fail securely |
| **INV-MTLS-07** | Khóa bí mật không được phát tán ngoài workload được cấp; danh tính dev không dùng tại prod | Issuance, runtime, environment |
| **INV-MTLS-08** | Xoay vòng, rolling deployment, tái kết nối và rollback duy trì các invariant trên | Lifecycle/rollout |
| **INV-MTLS-09** | Hành động nhạy cảm có audit actor và workload thực, không ghi private key hoặc raw token | Observability |

Mỗi invariant nên có **owner, điểm thực thi, negative test, hành vi khi lỗi và bằng chứng runtime**. Chỉ thấy biểu tượng ổ khóa trong dashboard không đủ chứng minh rằng INV-MTLS-01 đến INV-MTLS-09 được đáp ứng.

### 5.1. Nối principle với decision

| Principle | Decision tương ứng | Evidence cần có |
| --- | --- | --- |
| Least privilege | Workload identity riêng; Payment chỉ cho `order-api` gọi `payment:create` | Caller khác có chứng chỉ hợp lệ bị từ chối |
| Secure defaults | Inbound Payment yêu cầu peer cert; không cấu hình không tự mở HTTP | Thiếu client cert và config lỗi đều không vào handler |
| Defense in depth | mTLS + authorization tại service + DB credential hẹp | Caller hợp lệ nhưng user sai quyền không tạo giao dịch |
| Minimize attack surface | Đóng direct public port và plaintext listener không cần | Reachability test ở mọi boundary |
| Fail securely | Chứng chỉ, trust hoặc policy không đáng tin → không thực thi | Fault injection vào identity/policy plane |
| Complete mediation | Kiểm mọi đường gRPC/HTTP/worker tới thao tác nhạy cảm | Route/method matrix và side-effect tests |
| Accountability | Audit chứa verified workload identity và quyết định nghiệp vụ | Kết quả audit khớp action/outcome thực |

## 6. PKI và trust policy: ai có quyền cấp danh tính?

### 6.1. Tách issuance khỏi authorization

Một CA phù hợp có thể ký chứng chỉ của nhiều service. Nhưng **cùng tin một CA** không có nghĩa Inventory Service được phép thực hiện refund hoặc một workload staging được phép gọi Payment production.

Một thiết kế PKI cần trả lời:

- Ai cấp chứng chỉ và bằng gì chứng minh workload yêu cầu đúng identity?
- Workload có thể tự yêu cầu chứng chỉ mang tên một service khác không?
- Identity được ràng buộc với namespace/service account/workload attestation ra sao?
- Các môi trường **development, staging, production** có trust domain và quyền tách biệt thế nào?
- Trust bundle được phân phối từ đâu, có cách kiểm tính toàn vẹn và xoay vòng không?
- CA/intermediate bị lộ hoặc phát sai cần được phản ứng thế nào?
- Chứng chỉ và private key được lưu trong secret store, bộ nhớ proxy hay filesystem; ai có thể đọc?
- Khi chứng chỉ hết hạn hoặc bị thu hồi, thời gian tối đa mà hệ thống còn có thể chấp nhận phiên cũ là bao nhiêu?

**CA là hạ tầng định danh đặc quyền cao.** Mô hình threat cần tính đến việc một người có quyền cấp certificate tùy ý có thể giả mạo workload trong trust domain.

### 6.2. Xác minh chuỗi chứng chỉ chưa phải toàn bộ kiểm tra

Tối thiểu, thiết kế phải bảo đảm **theo profile và thư viện sử dụng**:

1. Chuỗi chứng chỉ hợp lệ tới trust anchor được cấu hình phù hợp.
2. Chứng chỉ còn hiệu lực về thời gian, key usage/EKU phù hợp khi được yêu cầu.
3. Bên xác minh kiểm tra danh tính peer từ SAN theo chính sách, thay vì chỉ chấp nhận bất kỳ cert nào từ CA.
4. Bên gọi xác minh **server identity** mong đợi, không bỏ hostname/identity verification.
5. Bên nhận yêu cầu và kiểm tra **client certificate** khi mTLS là bắt buộc.
6. Identity xác minh được còn phải được ánh xạ sang authorization policy của endpoint.
7. Có quy trình xử lý credential bị thu hồi/lộ, bao gồm vòng đời phiên kết nối.

Các cơ chế revocation như CRL/OCSP hoặc hệ thống phân phối cert ngắn hạn tùy vào PKI và nền tảng; **không giả định tất cả stack mTLS tự kiểm tra thu hồi theo cùng một cách**. Chứng chỉ ngắn hạn giảm cửa sổ tác động nhưng không thay thế quy trình phản ứng khi khóa riêng bị lộ.

### 6.3. Tránh trust quá rộng

Một anti-pattern là “mọi chứng chỉ do công ty cấp đều gọi được mọi service”. Điều này làm mTLS chỉ còn một bộ nhận dạng công ty rộng. Cần xác định:

- **Trust domain** nào được chấp nhận.
- **Peer identity** cụ thể hoặc tập identity có lý do.
- **Destination service** tương ứng.
- **Operation** được phép với peer đó.
- **Context** bổ sung của tác vụ nếu yêu cầu.

Chính sách ví dụ: `order-api` được gọi `inventory:reserve`; `order-api` được gọi `payment:create`; `analytics-worker` không được gọi `payment:refund` dù có chứng chỉ do cùng hạ tầng cấp.

## 7. Chọn nơi kết thúc TLS: trực tiếp hay qua proxy/service mesh?

### 7.1. mTLS trực tiếp trong ứng dụng

Mỗi service tự cấu hình TLS listener và client connection. Ưu điểm:

- Ứng dụng trực tiếp thấy thông tin kết nối đã xác minh.
- Có thể kiểm soát hành vi tương đối rõ nếu số service nhỏ.
- Không cần tin một proxy trung gian để truyền peer identity vào ứng dụng.

Thách thức:

- Mỗi runtime cần xử lý certificate, trust bundle, rotation, retry và telemetry nhất quán.
- Dễ lệch cấu hình giữa ngôn ngữ và framework.
- Có thể ảnh hưởng deployment khi đổi trust anchor hoặc nâng version TLS.

### 7.2. mTLS qua sidecar hoặc service mesh

Service mesh thường đưa TLS handshake vào proxy của workload, giảm nhu cầu mỗi ứng dụng tự cài đặt mTLS.

```mermaid
flowchart LR
    subgraph A["Order Pod"]
        OA["Order App"] --> OS["Outbound Proxy"]
    end
    subgraph B["Payment Pod"]
        IS["Inbound Proxy"] --> PA["Payment App"]
    end
    OS <-->|"mTLS giữa proxy"| IS
    SP["Workload identity control plane"] -. "Certificates + policy" .-> OS
    SP -. "Certificates + policy" .-> IS
```

**Mối nguy cần nhận diện:** chặng `Order App → outbound proxy` và `inbound proxy → Payment App` có thể là kết nối local plaintext tùy mô hình. Điều đó có thể được chấp nhận trong một trust boundary hẹp nếu proxy/app không bị truy cập trái phép, nhưng **không được quảng bá là end-to-end TLS giữa hai tiến trình ứng dụng nếu thực tế chỉ có mTLS giữa proxy**.

Cần kiểm tra:

- Sidecar/proxy có bắt buộc hiện diện ở mọi pod không?
- App port có thể được gọi trực tiếp, bỏ qua inbound proxy không?
- Egress có thể đi ra ngoài proxy hoặc tới đích không được kiểm soát không?
- Proxy xác minh peer identity và áp dụng authorization ở mức phù hợp chưa?
- Peer identity được truyền cho app bằng kênh nào, ai có thể giả mạo header?
- Traffic nội bộ trong cùng pod/node và giữa proxy–app có nằm trong boundary được bảo vệ không?
- Nếu proxy hoặc control plane lỗi, hệ thống có chuyển sang plaintext không?

### 7.3. Điểm quyết định khác nhau theo kiến trúc

| Yếu tố | mTLS trong app | mTLS qua proxy/mesh |
| --- | --- | --- |
| Chỗ xử lý TLS handshake | Ứng dụng | Proxy |
| Chỗ giữ private key | Runtime/app hoặc thành phần được ủy quyền | Proxy/agent theo thiết kế |
| Cách app biết caller | Từ verified TLS session | Từ proxy đáng tin, metadata/assertion có bảo vệ |
| Rủi ro cấu hình lệch | Giữa các service/framework | Giữa proxy policy, injection, workload config |
| Chặng cần review thêm | Service → DB/vendor | App ↔ proxy và direct pod ports |
| Quản lý rotation | SDK/app/hạ tầng | Mesh/identity agent |
| Authorization nghiệp vụ | Vẫn bắt buộc ở app | Vẫn bắt buộc ở app |
| Phương án hợp lý | Tùy kiểm soát/ops capacity | Tùy mesh maturity và boundary |

**Không có mặc định “service mesh luôn tốt hơn”.** Cần chọn theo rủi ro, khả năng vận hành, mức độ kiểm chứng và chi phí, thay vì số công nghệ.

## 8. Bảo vệ kết nối Order → Payment trong case study

### 8.1. Hợp đồng kết nối cần rõ

Ví dụ một hợp đồng giả lập:

| Trường | Giá trị mong đợi |
| --- | --- |
| Caller workload identity | `spiffe://prod.example.test/ns/commerce/sa/order-api` |
| Destination workload identity | `spiffe://prod.example.test/ns/payments/sa/payment-api` |
| Connection security | TLS bắt buộc, có xác thực client và server |
| Accepted trust domain | Production trust domain và trust anchor được duyệt |
| Operation được phép | `payment:create` cho giao dịch thuộc phạm vi |
| Operation không được phép | `payment:refund` nếu caller thiếu grant riêng |
| User/delegation | Cần bằng chứng người dùng/tác vụ tương ứng khi nghiệp vụ yêu cầu |
| Resource scope | Order, tenant, amount, payment reference được xác minh |
| Failure behavior | Không có verified identity/policy → không tạo giao dịch |
| Audit | Verified caller, actor, action, resource ref, policy version và outcome |

### 8.2. Authorization sau handshake

Pseudocode độc lập thư viện:

```typescript
type VerifiedTransportPeer = {
  workloadIdentity: string;
  trustDomain: string;
};

type VerifiedBusinessContext = {
  actorId: string;
  tenantId: string;
  delegatedScopes: ReadonlySet<string>;
};

async function createPayment(
  peer: VerifiedTransportPeer,
  ctx: VerifiedBusinessContext,
  request: CreatePaymentRequest
) {
  // peer chỉ được lấy từ TLS session / trusted proxy assertion.
  if (peer.workloadIdentity !== EXPECTED_ORDER_WORKLOAD) {
    throw new ForbiddenServiceCallerError();
  }

  // ctx phải xuất phát từ user/delegation đã xác minh,
  // không từ X-User-ID hoặc X-Tenant-ID do caller tự khai.
  const order = await orders.loadWithinTenant({
    orderId: request.orderId,
    tenantId: ctx.tenantId
  });
  if (!order) throw new PublicNotFoundError();

  const decision = await policy.authorize({
    callerWorkload: peer.workloadIdentity,
    actorId: ctx.actorId,
    action: "payment:create",
    resourceId: order.id,
    resourceTenantId: order.tenantId,
    scopes: [...ctx.delegatedScopes],
    amount: request.amount
  });

  if (!decision.valid || !decision.allowed) {
    throw new ForbiddenError();
  }

  // Bảo vệ thêm amount/order state và idempotency.
  return payments.createWithinApprovedScope({
    order,
    amount: decision.approvedAmount,
    idempotencyKey: request.idempotencyKey
  });
}
```

Trong code thật, `VerifiedTransportPeer` không thể do request body tự khởi tạo mà được tin. Với proxy, cần bảo vệ đường chuyển tiếp identity và **loại header mạo danh từ caller**. `VerifiedBusinessContext` cũng cần có nguồn ủy quyền đáng tin, hạn sử dụng và audience phù hợp.

**mTLS xác thực service; business authorization quyết định thao tác.** Payment Service không được cho phép refund chỉ vì peer là Order Service.

### 8.3. Rủi ro confused deputy

Nếu Payment Service có credential provider cho phép hoàn tiền, Order Service bị xâm nhập có thể cố dùng endpoint `/refund`. mTLS chứng minh caller thực sự là Order workload, **không chứng minh yêu cầu refund do người có quyền đưa ra**.

Biện pháp:

- Method-level authorization: `payment:create` và `payment:refund` có quyền riêng.
- Kiểm actor, order, tenant, trạng thái, giới hạn số tiền và điều kiện duyệt.
- Không cho workload token có quyền refund nếu service không cần.
- Hạn chế credential của Payment Service với provider trong phạm vi hợp đồng.
- Dùng idempotency và audit giao dịch; không xem transport security như cơ chế chống xử lý trùng.

## 9. Policy cấu hình minh họa: require mTLS và allow theo identity

Đoạn sau là **policy pseudocode**, không phải schema chuẩn của một service mesh hoặc gateway cụ thể.

```yaml
service: payment-api
environment: production

inbound_transport:
  require_tls: true
  require_client_certificate: true
  verify_certificate_chain: true
  trusted_workload_domain: prod.example.test
  plaintext_fallback: false

allowed_peer_operations:
  - peer_identity: spiffe://prod.example.test/ns/commerce/sa/order-api
    methods:
      - payment.create
  - peer_identity: spiffe://prod.example.test/ns/payments/sa/refund-approver
    methods:
      - payment.refund

default: deny

business_authorization:
  actor_required: true
  resource_tenant_check: true
  denied_if_policy_unavailable: true

observability:
  record_verified_peer_identity: true
  record_policy_version: true
  do_not_log_private_key_or_tokens: true
```

Khi chuyển thành cấu hình thực tế phải xác minh:

- Nền tảng hiểu danh tính URI/SAN và trust domain theo cách nào.
- Rule từ chối có được áp dụng tại ingress, proxy hay app; có đường bypass không?
- Policy áp dụng ở tầng L4, L7 hay cả hai; một rule “cho phép kết nối” có thể không biết method nghiệp vụ.
- Khi trust bundle không tải được hoặc control plane lỗi, listener thực sự phản ứng thế nào.
- Có conflict hoặc rule rộng nào cho phép thêm peer hay không.
- Kết quả thực thi được test với identity workload thật.

**Policy mẫu không thể được coi là sản phẩm đã an toàn chỉ vì thể hiện `default: deny`.**

## 10. Chống hạ cấp xuống plaintext và các đường bypass

### 10.1. Fallback HTTP là anti-pattern quan trọng

Một mẫu nguy hiểm:

```text
Attempt 1: HTTPS/mTLS Payment Service
TLS failure: certificate validation failed
Fallback: HTTP http://payment.internal:8080
Outcome: request is forwarded without mutual authentication
```

Nếu TLS thất bại vì chứng chỉ không hợp lệ, chuyển sang HTTP có thể đưa dữ liệu và quyền nghiệp vụ qua kênh không đáp ứng invariant. Hướng xử lý:

- Không tự động retry bằng giao thức không bảo vệ khi mTLS được yêu cầu.
- Phân biệt lỗi cấu hình/trust với lỗi ứng dụng để xử lý vận hành.
- Dừng hoặc đưa công việc nhạy cảm vào trạng thái chờ theo runbook, **không** mở thêm quyền.
- Test cả thư viện HTTP client, service discovery, fallback host và proxy routing.
- Chặn đường plaintext tại network/ingress nếu không còn mục đích hợp lệ.

### 10.2. Chế độ permissive và strict trong migration

Một số mesh có thể hỗ trợ giai đoạn nhận cả mTLS và plaintext để nâng cấp dần. Chế độ này hữu ích cho **quan sát/chuyển đổi có kiểm soát**, nhưng không đáp ứng INV-MTLS-01 cho các đường vẫn nhận plaintext.

Cần phân biệt:

- **Shadow/observe:** đo ai còn dùng plaintext, chưa tuyên bố tất cả traffic được bảo vệ.
- **Permissive migration:** chỉ dùng khi được phê duyệt rủi ro trong phạm vi và thời hạn xác định; áp dụng lớp khác để hạn chế tác động.
- **Strict enforcement:** yêu cầu mTLS tại boundary mục tiêu, không có fallback không xác thực.
- **Post-migration:** xóa listener, rule, port và credential cũ không còn cần.

Trong một hệ thống có dữ liệu thanh toán nhạy cảm, không nên kéo dài permissive mode không có owner và sunset date.

### 10.3. Direct-to-pod và đường ngoài proxy

Một attacker chiếm một workload ở cùng cluster có thể thử gọi trực tiếp app port của Payment, bỏ qua sidecar, dù dashboard mesh hiển thị traffic chính đang mTLS.

Cần kiểm tra:

1. Network policy chặn caller không được phép vào app port.
2. Listener của ứng dụng chỉ chấp nhận traffic qua proxy/sidecar theo boundary đã định, hoặc tự có kiểm soát phù hợp.
3. Không có host port, NodePort, debug listener hoặc service thứ hai bỏ qua policy.
4. Authorization không tin header peer identity do bên ngoài giả mạo.
5. Các thành phần chạy cùng node/pod được đưa vào threat model.

**Một biểu đồ thể hiện 100% request có TLS không chứng minh không tồn tại đường bypass không được giám sát.**

## 11. Chứng chỉ ngắn hạn, cấp phát và xoay vòng khóa

### 11.1. Vòng đời danh tính

```mermaid
flowchart TD
    A["Workload được scheduler/identity plane xác minh"] --> B["Cấp keypair + certificate theo identity"]
    B --> C["Phân phối cert/trust bundle an toàn"]
    C --> D["Thiết lập mTLS, xác minh hai peer"]
    D --> E["Theo dõi thời hạn và sức khỏe identity"]
    E --> F{"Sắp hết hạn hoặc cần rotate?"}
    F -->|Có| G["Cấp cert mới và thay đổi an toàn"]
    G --> H["Kiểm tra phiên/connection pool"]
    H --> D
    F -->|Không| E
    E --> I["Thu hồi/đóng workload, xử lý lộ khóa"]
```

Những yêu cầu vận hành:

- Private key cần được tạo, lưu và phân phối theo boundary đã duyệt. Tránh nhúng vào source code, container image hoặc secret dùng chung nhiều service.
- Chứng chỉ ngắn hạn giúp giảm thời gian credential còn hữu ích khi bị lộ, nhưng yêu cầu control plane và cơ chế renew đáng tin.
- Rotation phải có **khoảng chồng lấn có kiểm soát** giữa chứng chỉ/trust anchor cũ và mới khi cần, tránh đồng thời làm mọi kết nối lỗi.
- Một số kết nối được giữ lâu qua connection pool; việc đổi cert trên disk không tự buộc mọi phiên đang mở xác thực lại. Phải xác định cách quay vòng kết nối và giới hạn phiên.
- Khi thay CA, thứ tự phân phối trust bundle và cấp lại leaf certificate cần được thiết kế để tránh downtime hoặc mở trust quá rộng.

### 11.2. Thay đổi trust anchor an toàn

Ví dụ tổ chức thay intermediate CA hoặc root:

1. Chuẩn bị trust bundle mới và xác minh quyền phân phối.
2. Phân phối bundle phù hợp đến các verifier theo thứ tự được lập kế hoạch.
3. Cấp certificate mới cho workload, xác nhận SAN/identity và EKU đúng.
4. Test cross-version connections: cert cũ/mới với verifier cũ/mới trong cửa sổ hỗ trợ.
5. Cập nhật client/server theo nhóm có giám sát.
6. Thu hẹp trust sau khi mọi workload hợp lệ đã chuyển.
7. Kiểm tra không còn trust anchor cũ bị giữ vô hạn hoặc chia sẻ không cần thiết.

**Chấp nhận hai CA tạm thời** có thể cần cho migration, nhưng đồng thời mở tập nguồn phát hành được tin. Phải có hạn và kiểm tra identity chặt ở cả hai giai đoạn.

### 11.3. Khi chứng chỉ bị lộ

Không có một cơ chế thu hồi duy nhất giải quyết mọi môi trường. Một phương án ứng phó có thể gồm:

- Cô lập workload bị nghi lộ.
- Dừng phát hành mới từ nguồn bị nghi xâm phạm khi phù hợp.
- Vô hiệu credential theo khả năng của hệ thống hoặc chờ hiệu lực ngắn nhất trong policy đã định.
- Cấp identity/keypair mới cho workload hợp lệ.
- Xem xét trust bundle và policy nếu CA hoặc tầng attestation bị ảnh hưởng.
- Đóng/khởi tạo lại connection có thể còn dùng credential cũ.
- Kiểm audit theo verified peer identity, thời điểm và thao tác; không đăng private key vào ticket điều tra.

Việc đổi chứng chỉ **không tự xóa những quyền nghiệp vụ đã được thực thi** trước thời điểm phát hiện. Cần điều tra dữ liệu/tác động và xử lý hậu quả tương ứng.

## 12. Migrate từ HTTP nội bộ sang mTLS không phá chức năng

### 12.1. Không đổi toàn hệ thống trong một bước thiếu kiểm chứng

Một kế hoạch thực tế cho case study:

| Giai đoạn | Hành động | Gate bảo mật |
| --- | --- | --- |
| **0. Inventory** | Liệt kê service-to-service connections, port, protocol, caller, identity | Không bỏ sót batch, worker, admin, legacy |
| **1. PKI foundation** | Thiết kế issuance, trust domain, SAN, private key storage, renewal | Workload không thể xin danh tính service khác |
| **2. Observe** | Đo plaintext/mTLS, mapping caller→callee và network path | Có dữ liệu representative, không log credential |
| **3. Configure peers** | Cấp cert và xác minh server identity ở client | Không disable certificate verification |
| **4. Enforce inbound** | Yêu cầu client cert ở service đích cho nhóm canary | Invalid/missing cert thực sự bị từ chối |
| **5. Enforce caller authz** | Rule cho workload cụ thể và method nhạy cảm | Caller có cert nhưng sai service vẫn bị deny |
| **6. Close bypass** | Chặn direct port, plaintext listener và route legacy | Reachability tests xác nhận |
| **7. Full rollout** | Mở rộng từng vùng/service với guardrails | Mixed-version không vi phạm invariant |
| **8. Cleanup** | Thu hồi cert/grant cũ, xóa exception, test rotation | Không còn permissive không có owner |

Cần đặc biệt thận trọng khi chuyển tới Payment Service. Nếu chỉ Order Service được nâng cấp nhưng background refund worker còn chạy HTTP, một thay đổi strict có thể làm chức năng hoàn tiền ngừng hoạt động. Tuy nhiên, không vì thế mà để listener HTTP mở vô hạn.

### 12.2. Xử lý client không tương thích

Đối với caller chưa hỗ trợ mTLS:

- Xác định có đúng là caller hợp lệ và còn cần hoạt động không.
- Có thể nâng SDK/runtime, đặt proxy được quản lý phù hợp boundary hoặc chuyển sang kênh mới với cơ chế kiểm soát tương đương trong giai đoạn tạm thời đã phê duyệt.
- Không tự động cấp private key của Order Service cho mọi caller cũ để “đỡ sửa code”.
- Không kéo dài `allow_unauthenticated=true` khi không có thời hạn và owner.
- Nếu caller không thể nâng cấp mà dữ liệu quá nhạy cảm, cần cân nhắc dừng hoặc hạn chế chức năng cho đến khi có phương án đáp ứng invariant.

### 12.3. Cửa sổ phiên bản hỗn hợp

Trong rolling deployment, cần thử cả:

- Order phiên bản mới → Payment phiên bản cũ.
- Order phiên bản cũ → Payment phiên bản mới.
- Worker không có cert → Payment đã bật strict mTLS.
- Service tại vùng A dùng trust bundle mới → vùng B vẫn dùng bundle cũ.
- Kết nối đã mở trước rotation → request tiếp theo trên connection pool.
- Quay về version cũ sau khi policy đã siết.

**Một phiên bản cũ không hỗ trợ mTLS không thể được rollback nguyên trạng nếu làm mở lại đường plaintext trái invariant.** Có thể roll forward hoặc tắt một tính năng nhạy cảm thay vì bỏ bảo vệ.

## 13. Authorization theo service: chứng chỉ hợp lệ vẫn có thể bị từ chối

### 13.1. Bảng quyết định mTLS và quyền gọi API

| Kết nối / caller | TLS handshake | Workload authorization | Business authorization | Kết quả |
| --- | --- | --- | --- | --- |
| Order cert hợp lệ → Payment đúng identity | Thành công | Được gọi `payment:create` | User/order hợp lệ | Tạo payment trong scope |
| Order cert hợp lệ → Payment đúng identity | Thành công | Không được `payment:refund` | Không cần xét tiếp | Deny refund |
| Analytics cert hợp lệ cùng CA → Payment | Có thể thành công nếu trust policy chấp nhận cert | Không được gọi Payment API | Không cần xét tiếp | Deny |
| Client không có cert → Payment bắt buộc mTLS | Thất bại | Không chạy | Không chạy | Không có request nghiệp vụ |
| Cert giả từ CA không tin cậy | Thất bại | Không chạy | Không chạy | Không có request nghiệp vụ |
| Cert hợp lệ nhưng sai SAN/identity đích | Client phải từ chối server | Không chạy | Không chạy | Không gửi dữ liệu nghiệp vụ |
| Caller Order hợp lệ, user tenant A yêu cầu đơn tenant B | Thành công | Được gọi method | Không đủ quyền resource | Deny; không lộ B |
| Caller Order hợp lệ, policy service timeout | Thành công | Có thể đúng | Không có allow đáng tin | Không tạo giao dịch |
| Cert hết hạn hoặc ngoài validity window | Thất bại khi handshake xác minh | Không chạy | Không chạy | Không thực thi |

Bảng nhấn mạnh một điều thường bị bỏ quên: **mTLS thành công chỉ vượt được cổng xác thực transport**. Các lớp còn lại có thể và nên trả deny.

### 13.2. Mutual TLS không chứng minh mục đích của user

Nếu người dùng tạo đơn, Order Service có thể gọi Payment Service với token người dùng được trao đổi cho đúng audience hoặc một delegated grant có thẩm quyền. Cần phân biệt:

- **Workload identity:** service nào đang gọi?
- **End-user identity:** user nào đã xác thực?
- **Delegated authority:** quyền thực thi thay user có scope/hạn nào?
- **Business policy:** hành động đối với đơn hàng/tenant nào có hợp lệ?

Không sao chép access token của gateway tới mọi service bất kể audience, và không dùng `X-User-ID`/`X-Tenant-ID` do caller tự khai làm bằng chứng. mTLS bảo vệ kênh, **không bảo vệ logic phân quyền nếu logic tin input sai nguồn**.

## 14. Kiểm thử negative cases tại từng lớp

### 14.1. Test matrix cho chứng chỉ và trust

| Test | Input / môi trường thử | Kết quả bắt buộc |
| --- | --- | --- |
| Client không trình cert | Kết nối tới Payment yêu cầu mTLS | Không thiết lập phiên được chấp nhận để xử lý request |
| Cert do CA lạ ký | Leaf hợp định dạng nhưng chain không tin | Không được chấp nhận |
| Cert đã hết hạn | Thời gian kiểm thử thích hợp | Bị từ chối theo profile TLS |
| Cert chưa có hiệu lực | `notBefore` ở tương lai | Bị từ chối |
| Cert không đúng client purpose | EKU/profile không phù hợp khi chính sách yêu cầu | Bị từ chối |
| Cert không đúng SAN | Analytics identity được trình cho Payment | Không được coi là Order |
| Cert staging ở production | Trust/identity thuộc staging | Không có quyền production |
| Server cert sai identity | Order kết nối đích giả | Client không gửi request nghiệp vụ |
| CA hợp lệ, caller sai role | Caller có cert nhưng không có action | Authorization từ chối |
| Trust bundle lỗi | Verifier không xác minh được chain | Không tự chuyển sang plaintext/allow |
| Private key không khớp certificate | Client/sidecar cấu hình sai | Không bắt tay thành công |
| Cert bị thu hồi theo cơ chế đã chọn | Credential không còn được chấp nhận theo policy | Không vượt cửa sổ thu hồi quy định |
| Cơ chế rotation lỗi | Cert mới chưa cấp kịp | Không mở cổng không xác thực để cứu uptime |

Chính sách TLS profile, revocation và hành vi phiên đang mở phụ thuộc nền tảng. Test cần ghi **library/proxy version, cơ chế xác minh, thời điểm, trust bundle và trạng thái kết nối** để kết quả có ý nghĩa.

### 14.2. Test matrix cho authorization và side effect

| Test | Mong đợi |
| --- | --- |
| Order identity gọi `payment:create` cho đơn hợp lệ | Chỉ thực thi trong scope |
| Order identity gọi `payment:refund` thiếu grant | Deny, không gọi provider |
| Inventory identity gọi endpoint Payment không được phép | Deny dù có TLS cert hợp lệ |
| Workload lạ thử gọi Payment port trực tiếp | Không bypass proxy/authz |
| Caller hợp lệ nhưng user sai tenant | Không tạo payment cho tenant khác |
| Header `X-Service-Name: order-api` từ workload lạ | Không biến thành identity được xác minh |
| mTLS được bật nhưng policy engine timeout | Không thực thi action nhạy cảm |
| Message queue giả làm Order | Worker không tin message làm chứng cứ caller |
| Reconnect sau cert rotation | Dùng identity hợp lệ mới; connection cũ xử lý theo policy |
| Retry sau lỗi handshake | Không hạ cấp HTTP; không tạo giao dịch trùng |

**Kiểm chứng side effect:** Một HTTP 403 không đủ nếu Payment Service đã gửi yêu cầu thanh toán đến provider trước khi trả lỗi. Test phải đối chiếu DB, provider mock/sandbox, queue, audit và trạng thái job để xác nhận hành động chưa xảy ra.

### 14.3. Các điểm lỗi thường không có trong unit test

- Sidecar chưa được inject cho một workload.
- Rule mesh chỉ áp dụng một namespace, namespace khác vẫn permissive.
- Một backend port còn mở qua host networking.
- Header peer identity từ proxy không bị loại bỏ khi client tự đặt.
- Proxy kết nối mTLS nhưng app gọi thẳng service khác qua HTTP.
- Chứng chỉ client được chấp nhận nhưng app map sai identity do case/namespace mismatch.
- Library client tắt hostname verification vì môi trường thử dùng chứng chỉ không khớp.
- Một vùng mới chưa nhận trust bundle/policy cập nhật.

Những lỗi này đòi **integration test, runtime inventory, reachability test và fault injection** bên cạnh unit test.

## 15. Fault injection: mTLS lỗi phải giữ fail securely

### 15.1. Các kịch bản cần mô phỏng

| Lỗi | Nguy cơ | Hành vi an toàn |
| --- | --- | --- |
| Certificate hết hạn | Tắt TLS để khôi phục nhanh | Không gửi dữ liệu nhạy cảm qua plaintext |
| Certificate authority không cấp cert | Dùng secret/cert của service khác | Không mượn danh tính và quyền rộng |
| Trust bundle cập nhật thiếu | Client tắt xác minh server | Từ chối kết nối sai trust, cảnh báo và khôi phục cấu hình |
| TLS handshake timeout | Retry vô hạn làm cạn tài nguyên | Retry có giới hạn, backoff và circuit breaker phù hợp |
| Sidecar restart | App direct-connect backend | Không có đường bypass không bảo vệ |
| Mesh control plane mất kết nối | Policy runtime không đồng bộ | Áp dụng chính sách vận hành đã duyệt, không tự mở quyền |
| Workload identity bị mạo danh | Service lạ trình tên giống Order trong header | Không tin header, chỉ dùng identity đã xác minh |
| PDP timeout sau mTLS | Service thực thi theo mặc định allow | Không thực hiện thao tác nghiệp vụ nhạy cảm |
| Provider thanh toán lỗi | Retry tạo khoản thu nhiều lần | Idempotency và audit, tách bảo mật transport khỏi logic giao dịch |
| Audit sink lỗi | Hoàn tiền cao rủi ro không có dấu vết | Theo chính sách bắt buộc: dừng/chờ hoặc dùng cơ chế audit bền vững đã phê duyệt |

**Fail securely không nhất thiết bằng một mã HTTP duy nhất.** Có thể trả lỗi tạm thời hoặc giữ job chờ theo nghiệp vụ, nhưng không được tăng đặc quyền hay hạ cấp kết nối để duy trì tỷ lệ thành công.

### 15.2. Quy tắc retry và circuit breaker

Khi handshake thất bại:

- Phân biệt lỗi tạm thời như kết nối không ổn định với lỗi cấu hình như sai SAN hoặc CA.
- Lỗi identity/trust không nên được “chữa” bằng cách thử peer tùy ý hoặc disable verification.
- Giới hạn retry, backoff và thời gian chờ; không để worker chờ vô hạn.
- Nếu request có side effect tài chính, dùng idempotency key và kiểm trạng thái giao dịch trước retry.
- Circuit breaker có thể dừng lưu lượng đến dependency lỗi, nhưng không có quyền bỏ qua authorization.

Một hệ thống có thể đạt mTLS nghiêm ngặt mà vẫn kém khả dụng do hết cert đồng loạt. **Giải pháp đúng là quản trị vòng đời chứng chỉ**, không hạ thấp chính sách tin cậy.

## 16. Giám sát mTLS nhưng không làm lộ bí mật

### 16.1. Phân loại telemetry

Các chỉ số hữu ích:

- Tỷ lệ kết nối thành công/thất bại theo service và trust domain.
- Lỗi `certificate_expired`, `unknown_authority`, `identity_mismatch` hoặc trạng thái tương đương do stack hỗ trợ.
- Thời gian còn lại trước khi certificate hết hạn và tình trạng renewal.
- Số workload không có proxy/identity đúng cấu hình.
- Traffic plaintext còn tồn tại tại những boundary sẽ phải strict mTLS.
- Tỷ lệ denied do sai peer identity, thiếu workload permission hoặc business authorization.
- Sự khác biệt policy/trust bundle giữa vùng hoặc phiên bản.
- Hành động nhạy cảm sau handshake: actor, workload, policy version và outcome.

Không đưa private key, raw access token, certificate chứa dữ liệu nhạy cảm, payload thanh toán hoặc địa chỉ cá nhân vào log/metric label. Có thể dùng **verified workload identity** và mã tham chiếu certificate/serial khi phù hợp cùng quyền truy cập có kiểm soát.

### 16.2. Audit một giao dịch mẫu

```json
{
  "event": "payment.create.authorization",
  "time": "2026-12-03T07:15:00Z",
  "request_ref": "req_opaque_52",
  "verified_peer_identity": "spiffe://prod.example.test/ns/commerce/sa/order-api",
  "actor_ref": "user_opaque_17",
  "tenant_ref": "tenant_opaque_A",
  "operation": "payment:create",
  "resource_ref": "order_opaque_91",
  "transport": "mtls",
  "policy_version": "v6",
  "decision": "allow",
  "outcome": "provider_request_accepted"
}
```

Sự kiện là dữ liệu giả lập. `provider_request_accepted` không chứng minh tiền đã được thu hoặc trạng thái giao dịch cuối cùng thành công. Audit nên phân biệt **quyết định cho phép** với **hành động thực tế**, và liên kết chúng qua request/payment reference mà không để lộ thông tin nhạy cảm.

### 16.3. Đừng suy peer identity từ log header

Nếu service ghi `caller=order-api` vì request chứa `X-Service-Name: order-api`, audit có thể bị giả. Cần phân biệt:

- Identity đã xác minh từ kết nối TLS/sidecar đáng tin.
- Actor/end user được xác minh từ hệ thống identity/delegation.
- Claim chưa tin cậy do caller gửi, nếu bắt buộc phải lưu thì gắn nhãn và kiểm soát.
- Route/method và action được service thực sự xử lý.

Một sự kiện “mTLS success” chỉ chứng minh lớp transport tại thời điểm đó, không tự chứng minh resource authorization hoặc toàn bộ hệ thống không còn bypass.

## 17. Trade-off: bảo vệ, độ trễ, khả dụng và vận hành

### 17.1. Chi phí của mTLS

mTLS tạo chi phí quản lý credential, handshake, xác minh chứng chỉ và đôi khi thêm hop proxy. Tác động thực tế phụ thuộc connection reuse, TLS version, thuật toán, phần cứng, lưu lượng, kiến trúc proxy và lifecycle.

Một số kỹ thuật vận hành:

- Dùng connection pooling/keep-alive phù hợp, nhưng xử lý đúng vòng đời cert và phiên kết nối lâu.
- Theo dõi handshake latency, error rate và resource consumption trong môi trường tải đại diện.
- Quản trị certificate rotation chủ động thay vì mở rộng thời hạn vô hạn để tránh lỗi.
- Dùng SDK/proxy được hỗ trợ và cấu hình TLS an toàn; tránh tự triển khai giao thức mật mã.
- Đặt timeouts và retry phù hợp với tác vụ tài chính/khả dụng.

Không suy “mTLS luôn quá chậm” hoặc “service mesh không có chi phí”. Cần đo **trong kiến trúc và tải thực tế**.

### 17.2. Tối ưu không được phá invariant

| Áp lực | Phương án dễ làm nhưng nguy hiểm | Hướng tối ưu cần xét |
| --- | --- | --- |
| Handshake latency tăng | Tắt xác minh chứng chỉ | Connection reuse, profile TLS và đo đúng phạm vi |
| Cert hết hạn hàng loạt | Mở lại HTTP listener | Renewal, alert sớm, overlap có kiểm soát |
| Sidecar lỗi | Cho direct access đến app port | Khôi phục proxy, giới hạn blast radius |
| Thêm service mới | Dùng chung private key Order Service | Cấp identity mới, rule cụ thể và test |
| Trust-domain federation phức tạp | Tin mọi CA của mọi môi trường | Trust policy hẹp và danh tính peer cụ thể |
| Sự cố policy | Mặc định allow để giữ SLO | Degraded mode an toàn, thao tác nhạy cảm dừng/chờ |
| Nhiều operator cần debug | Cấp full CA/admin quyền thường trực | Cơ chế break-glass có hạn và audit |

Khả dụng quan trọng, nhưng một quyết định kiến trúc an toàn cần **thiết kế cách khôi phục mà không chuyển từ “không xác minh được” sang “được phép”**.

## 18. Bài tập thực hành: Payment Service chấp nhận quá nhiều caller

### 18.1. Đề bài

Nhóm kỹ thuật bật mTLS qua service mesh cho nền tảng SaaS:

1. Tất cả workload production dùng cùng CA.
2. Payment Service bật `require_client_certificate=true` nhưng policy cho phép **mọi cert hợp lệ** gọi endpoint.
3. `POST /refund` chỉ kiểm header `X-User-Role: finance`.
4. Một số namespace còn ở chế độ permissive để hỗ trợ HTTP legacy.
5. Payment App có cổng HTTP trực tiếp, có thể gọi từ workload khác trong cluster.
6. Proxy truyền peer identity qua `X-Verified-Workload`, nhưng không loại header có tên tương tự từ request bên ngoài.
7. Client Order Service tắt kiểm tra danh tính server vì DNS service và SAN của certificate không khớp.
8. Mọi chứng chỉ có hạn sử dụng dài, chưa có cơ chế tự động rotation.
9. Khi Payment không truy cập được, client retry sang `http://payment.internal:8080`.
10. Dashboard cho biết “99,9% traffic có mTLS”, nên nhóm muốn phát hành ngay.

### 18.2. Câu hỏi

1. Chỉ ra ít nhất **tám điểm** có thể vi phạm security invariant.
2. Bật mTLS có đủ ngăn `analytics-worker` gọi API refund không? Vì sao?
3. Chứng chỉ client hợp lệ từ CA chung chứng minh điều gì, và còn cần kiểm gì?
4. Chặng nào thực sự được mã hóa khi dùng sidecar, và chặng nào cần threat model riêng?
5. Nếu peer identity được truyền qua header, làm sao ngăn client giả mạo?
6. Viết một policy cho phép Order Service tạo payment nhưng không refund; chỉ workload có thẩm quyền được gọi refund.
7. Nêu các negative tests và fault injection phải đạt trước khi deploy.
8. Khi cert hết hạn hoặc control plane lỗi, hệ thống nên xử lý ra sao?
9. Lập kế hoạch migration từ permissive sang strict, bao gồm đường HTTP cũ và khả năng rollback.
10. Dashboard “99,9% traffic có mTLS” thiếu bằng chứng gì để kết luận hệ thống an toàn?

### 18.3. Hướng phân tích tham khảo

**Các điểm yếu:** cùng CA nhưng không hạn chế identity; method refund thiếu business authorization; namespace permissive; direct app port; header giả mạo; client không xác minh server; certificate không rotate; fallback HTTP; metric chỉ theo request đã quan sát, không chứng minh đường bypass không tồn tại.

**Policy cần thiết:** xác thực đúng server identity ở client, xác thực client cert ở Payment, kiểm workload peer identity cụ thể ở điểm thực thi, phân quyền theo method/action và yêu cầu actor/resource/tenant/transaction scope. `order-api` chỉ được `payment:create`; refund cần grant riêng, phê duyệt hoặc business policy phù hợp.

**Kiểm thử:** cert thiếu/sai/expired, workload hợp lệ sai identity, workload từ staging, client kết nối server cert sai SAN, gọi trực tiếp app port, giả `X-Verified-Workload`, method refund từ caller ít quyền, policy timeout, cert rotation, rollout mixed-version, downgrade sang plaintext và replays giao dịch. Mỗi test còn phải xác minh **không có yêu cầu provider hoặc thay đổi trạng thái thanh toán trái quyền**.

**Migration:** inventory caller → thiết kế identity/issuance → thử cert/trust bundle → observe traffic → bật strict cho phạm vi kiểm soát → đóng HTTP/direct access → áp dụng method-level authz → kiểm thử cross-service/rollback → thu hồi exemption cũ và giám sát rotation. Nếu phiên bản cũ không giữ invariant, phải roll forward hoặc giới hạn chức năng thay vì rollback mở HTTP.

**Dashboard:** thiếu thông tin về direct port, namespace permissive, request bị bỏ qua proxy, danh tính peer, permission theo API, lỗi chứng chỉ, độ mới của policy và đường retry/fallback. Tỷ lệ TLS thành công không chứng minh đầy đủ bảo mật kiến trúc.

## 19. Checklist review mTLS giữa service trước triển khai

- [ ] Đã lập danh mục service-to-service call, workload, ingress, port, protocol, trust boundary, owner và đường legacy.
- [ ] Có security invariant về identity, quyền, tenant, đường bypass, fail securely và audit.
- [ ] Mọi workload liên quan có identity riêng phù hợp nhiệm vụ và môi trường.
- [ ] Quy trình issuance/attestation ngăn một workload tự xin chứng chỉ mang identity của service khác.
- [ ] Private key không nằm trong image, source, log hoặc secret dùng chung ngoài phạm vi.
- [ ] Client xác minh đúng certificate chain **và** server identity dự kiến; không tắt verification để sửa lỗi DNS/SAN.
- [ ] Service đích yêu cầu và xác minh client cert tại những inbound boundary bắt buộc mTLS.
- [ ] Trust domain, SAN identity, key usage/EKU và thời hạn được kiểm theo profile thực tế.
- [ ] Một cert hợp lệ không đồng nghĩa mọi API được phép; có method-level workload authorization.
- [ ] End-user/delegation và resource/tenant policy vẫn được kiểm với thao tác nghiệp vụ.
- [ ] Có lựa chọn rõ nơi TLS kết thúc, chặng app ↔ proxy và đường trực tiếp đã được kiểm chứng.
- [ ] Không có fallback plaintext, permissive không hạn hoặc direct port bypass sau khi bật strict.
- [ ] Có inventory/thử nghiệm network, gateway, mesh, service router và worker, không chỉ dashboard tổng hợp.
- [ ] Cấu hình lỗi, trust bundle thiếu, cert hết hạn và PDP timeout không mở quyền.
- [ ] Có certificate rotation, trust anchor migration, cảnh báo expiry và runbook khi lộ khóa.
- [ ] Connection pooling, retry và idempotency được xét cho giao dịch nhạy cảm.
- [ ] Negative tests bao phủ cert sai/thiếu/hết hạn, server identity sai, caller hợp lệ sai quyền và tenant khác.
- [ ] Fault injection bao phủ sidecar/control plane lỗi, mixed-version, retry HTTP và luồng trực tiếp.
- [ ] Audit phân biệt verified workload, actor, action, resource, policy decision và outcome, không lộ private key/token.
- [ ] Canary, điều kiện dừng và rollback/roll forward giữ mọi invariant trong trạng thái quá độ.
- [ ] Rủi ro còn lại, chủ sở hữu, điều kiện chấp nhận và bằng chứng runtime được ghi vào ADR/review.

## 20. Kết luận

**Mutual TLS giữa service** là mẫu bảo vệ giao tiếp nội bộ bằng **xác thực hai chiều và mã hóa kênh**, giúp service biết rõ hơn mình đang nói chuyện với workload nào và giảm nguy cơ giả mạo trên các hop được bảo vệ. Nhưng **mTLS không thay thế authorization**: một service có certificate hợp lệ vẫn có thể là caller sai quyền, một yêu cầu hợp lệ ở tầng transport vẫn có thể truy cập sai tenant, và một proxy có mTLS vẫn có thể bị bypass qua đường plaintext hoặc ứng dụng nội bộ cấu hình sai.

Để thiết kế an toàn theo *Secure Design Principles*, hãy bắt đầu từ **trust boundary và security invariant**, thiết kế issuance/trust policy hẹp, xác minh cả client lẫn server identity, phân quyền theo workload và nghiệp vụ, đóng những đường bypass, xử lý lỗi theo hướng không tăng quyền và quản trị vòng đời chứng chỉ. Chỉ khi negative tests, fault injection, kiểm chứng runtime, rotation và rollout đều giữ đúng các điều kiện đó, mTLS mới trở thành **một lớp phòng vệ thực sự trong kiến trúc service**, thay vì một dấu kiểm cấu hình.

