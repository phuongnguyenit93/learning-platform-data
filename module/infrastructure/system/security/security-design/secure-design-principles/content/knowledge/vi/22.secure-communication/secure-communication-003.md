# Xác thực hai đầu của kênh

## 1. Kênh đã mã hóa nhưng vẫn kết nối nhầm đối tượng

Một nền tảng học tập triển khai API nhận bài, dịch vụ chấm điểm và worker xuất bảng điểm. Các nhóm đã bật HTTPS để “bảo vệ đường truyền”. Một developer viết HTTP client gọi hệ thống chấm điểm:

```ts
// PHẢN VÍ DỤ: tắt xác minh server trong HTTPS client Node.js.
import https from "node:https";
https.request("https://grades.internal.example", {
  rejectUnauthorized: false // KHÔNG dùng trong triển khai thực.
});
```

Ở một môi trường khác, service `grades-api` nhận tất cả request từ mạng nội bộ; chỉ cần request đến đúng port thì service coi bên gọi là worker đáng tin. Kết quả có hai lỗ hổng khác nhau:

1. **Worker không chắc mình đang nói chuyện với đúng server** nếu bỏ xác minh danh tính phía server.
2. **Server không chắc bên gọi là workload nào** nếu chỉ dựa vào việc request đến từ mạng nội bộ hoặc có header tự khai.

Mã hóa có ích nhưng chưa đủ. Nếu gửi dữ liệu nhạy cảm đến một endpoint giả mạo, hoặc cho một client không được xác thực đi vào API nội bộ, hệ thống vẫn có thể bị lộ điểm và bị thao túng kết quả.

**Xác thực hai đầu của kênh** nghĩa là hai phía của giao tiếp phải có cách xác minh **đúng danh tính bên đối diện theo vai trò, mục đích và mô hình đe dọa**, thay vì chỉ tin địa chỉ IP, DNS, vị trí mạng hoặc một chuỗi được gửi qua request. Trong TLS, xác thực server là cơ chế phổ biến; với **mutual TLS (mTLS)**, cả client và server trình bày bằng chứng danh tính ngay trong quá trình bắt tay TLS. Với browser/API client thông thường, phía client có thể được xác thực **ở lớp ứng dụng** bằng session hoặc token chạy trên kênh TLS đã xác thực server.

Bài học thuộc chương **Secure communication**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nội dung phục vụ mục tiêu vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn**, đồng thời xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **mã hóa kênh**, **xác thực danh tính hai đầu** và **phân quyền nghiệp vụ**.
2. Mô tả cách TLS xác thực server và cách mTLS bổ sung xác thực client, cũng như khi nào nên dùng từng mô hình.
3. Liệt kê các điều kiện xác minh chứng chỉ: **trust anchor, chuỗi chứng chỉ, danh tính kỳ vọng, SAN, thời hạn, key usage và chính sách thu hồi**.
4. Phân tích rủi ro khi TLS kết thúc ở proxy, service mesh hoặc API gateway rồi chuyển tiếp request đến backend.
5. Thiết kế workload identity, phân quyền service-to-service, vòng đời chứng chỉ và hành vi fail-secure.
6. Xây ma trận kiểm thử chứng minh bên sai danh tính, sai audience, sai chứng chỉ hoặc trái quyền bị chặn trước mọi side effect nhạy cảm.

## 2. Trước hết phải xác định “hai đầu” là ai

Không phải kênh nào cũng có cùng loại client và server. Hãy lập bản đồ các kết nối thực:

| Kênh | Đầu chủ động kết nối | Đầu nhận | Cần xác thực điều gì? |
| --- | --- | --- | --- |
| Browser → Learning API | Trình duyệt | HTTPS API | Trình duyệt xác minh server; API xác thực user/session theo nghiệp vụ |
| Mobile app → API | Ứng dụng mobile | HTTPS API | Mobile xác minh server; API xác thực user hoặc device khi cần |
| Export worker → Grades API | Workload export | Workload grades | Cả hai workload theo danh tính đã cấp; quyền của worker trên API |
| API → Job broker | API producer | Broker | API xác minh broker; broker xác minh producer và quyền publish |
| Worker → Database | Worker | DB server | Client xác minh DB; DB xác thực client/workload và grants |
| Webhook partner → Gateway | Hệ thống đối tác | Gateway | Đối tác xác minh gateway; gateway xác minh đối tác bằng cơ chế phù hợp |
| CI/CD → Artifact registry | Build/deploy runner | Registry | Hai phía xác thực đúng endpoint và workload/credential |
| Download service → Object storage | Download service | Storage API | TLS endpoint và workload IAM; quyền truy cập object |

Trong thực tế có thể nhiều **hop**: browser → load balancer → gateway → backend → worker → DB. **Mỗi hop là một quan hệ tin cậy riêng**. Xác thực tốt ở browser → gateway không tự chứng minh kết nối gateway → backend cũng đã được bảo vệ.

### Bốn câu hỏi bắt buộc cho một kết nối

1. Bên gọi mong muốn kết nối **đến danh tính nào**, chứ không chỉ địa chỉ nào?
2. Bên nhận biết **ai đang gọi** bằng chứng gì và bằng chứng đó có thể bị giả mạo không?
3. Sau khi xác thực, bên gọi được phép làm **hành động nào trên tài nguyên nào**?
4. Khi thiếu bằng chứng, chứng chỉ hết hạn hoặc dịch vụ xác minh lỗi, kênh sẽ **đóng/từ chối** hay tự mở quyền?

## 3. Ba thuộc tính không được đánh đồng

### 3.1. Confidentiality: bí mật trên đường truyền

Mã hóa giúp chống bên quan sát đường truyền đọc nội dung. Nó không tự trả lời “bên nhận có đúng là service cần gọi không?”.

### 3.2. Integrity: toàn vẹn của thông điệp trên kênh

TLS hiện đại giúp phát hiện sửa đổi trái phép dữ liệu trên kết nối đã thiết lập đúng. Nhưng một server đã được xác thực vẫn có thể nhận **payload sai nghiệp vụ** do client gửi.

### 3.3. Authentication: danh tính phía đối diện

Xác thực server giúp client xác minh đang kết nối với endpoint có bằng chứng phù hợp cho tên được yêu cầu. Xác thực client giúp server biết principal/workload nào đang mở kênh.

### 3.4. Authorization: quyền hành động

Sau khi xác thực, `export-worker` có thể được phép gọi `grades.readForExport` nhưng không được `grades.edit`. Một service có danh tính hợp lệ **không có nghĩa** được quyền thực hiện mọi thao tác.

| Nhận định | Có thể đúng | Không được tự suy ra |
| --- | --- | --- |
| Kênh HTTPS đang mã hóa | Traffic trên hop được bảo vệ theo TLS | Danh tính server đã được kiểm tra nếu verification bị tắt |
| Chứng chỉ server hợp lệ cho hostname | Client kết nối đúng danh tính hostname theo chính sách | API dữ liệu không có lỗi phân quyền |
| Client mTLS đã được xác thực | Bên gọi sở hữu khóa tương ứng chứng chỉ được chấp nhận | Có quyền đọc mọi tenant |
| Token user đã được xác minh | Server biết chủ thể theo giao thức | Chủ thể được sửa mọi bảng điểm |
| mTLS mesh hoạt động | Proxy hai đầu có thể xác thực workload trên hop | Backend chắc chắn chỉ có đường qua proxy hoặc đã check business authz |

**Xác thực hai đầu là nền tảng của trust boundary, không thay thế kiểm tra actor–action–resource–context.**

## 4. TLS server authentication hoạt động ra sao?

Khi browser hoặc một HTTP client kết nối tới `https://grades.example.test`, phía client cần kiểm tra bằng chứng server cung cấp theo chính sách cấu hình:

1. Bắt tay TLS với server.
2. Nhận chứng chỉ server và chuỗi liên quan.
3. Xác minh đường tin cậy tới một **trust anchor** mà client chấp nhận.
4. Kiểm tra chứng chỉ còn hiệu lực và phù hợp mục đích sử dụng.
5. Xác minh **tên server mong đợi** khớp danh tính trong chứng chỉ theo quy tắc áp dụng, thường là **Subject Alternative Name (SAN)** cho DNS/IP.
6. Hoàn tất xác minh bằng chứng sở hữu private key trong quá trình handshake, sau đó dùng kênh TLS đã thiết lập.

Chi tiết handshake khác giữa phiên bản TLS nhưng nguyên tắc không đổi: **không chỉ kiểm tra rằng chứng chỉ được một CA nào đó ký; phải xác minh đúng tên và mục đích của endpoint đang kết nối**.

```mermaid
sequenceDiagram
    participant C as Export worker (TLS client)
    participant S as Grades API (TLS server)
    participant T as Trust configuration của client
    C->>S: Kết nối tới grades.internal.example
    S-->>C: Chứng chỉ server + handshake proof
    C->>T: Kiểm tra chain, trust anchor, SAN/hostname, hiệu lực
    T-->>C: Chấp nhận hoặc từ chối
    alt Xác minh hợp lệ
        C->>S: Gửi API request trên kênh được xác thực
    else Sai danh tính hoặc chứng chỉ
        C-->>S: Không gửi dữ liệu nhạy cảm; đóng kết nối
    end
```

Một DNS record trỏ đúng IP không tự chứng minh server. Một chứng chỉ hợp lệ cho `reports.example.test` cũng không tự hợp lệ cho `grades.example.test`.

## 5. SAN, hostname và trust anchor: điều gì thực sự được tin?

**Trust anchor** là gốc tin cậy mà client cấu hình hoặc hệ điều hành cung cấp. Với server công khai, trình duyệt thường dựa vào các CA gốc được hệ thống/trình duyệt tin. Với service nội bộ, tổ chức có thể dùng CA riêng hoặc hệ thống phát hành workload identity.

### Những kiểm tra cần tách biệt

| Thành phần | Cần xác minh | Lỗi phổ biến |
| --- | --- | --- |
| Chuỗi chứng chỉ | Có chuỗi hợp lệ tới root/anchor được chấp nhận | Tin mọi CA tự ký hoặc bỏ kiểm tra chain |
| Tên endpoint | SAN phù hợp DNS/IP thực sự mong đợi | Bỏ hostname verification hoặc chỉ so IP của kết nối |
| Thời gian | `notBefore`, `notAfter` và đồng hồ phù hợp | Cho phép certificate hết hạn |
| Key usage / EKU | Mục đích sử dụng certificate phù hợp theo chính sách | Chấp nhận chứng chỉ không được phép cho vai trò ấy |
| CA constraints | CA/intermediate có quyền ký phù hợp với chuỗi | Tin mọi certificate trong chuỗi là CA |
| Revocation/rotation | Cơ chế phù hợp yêu cầu của hệ thống | Dùng certificate/khóa bị thu hồi vô thời hạn |
| Trust anchor set | Chỉ các CA/issuer mà hệ thống thật sự cần | Thêm CA rộng không kiểm soát vào mọi workload |

**Không dùng Common Name (CN) như một cách thay thế tùy tiện cho SAN**. Với kết nối HTTPS hiện đại, hệ thống nên dựa vào cơ chế kiểm tra hostname do TLS library chuẩn thực hiện, tránh tự viết so sánh chuỗi đơn giản.

### Private CA không tự tạo quyền nghiệp vụ

Nếu CA nội bộ có thể phát hành chứng chỉ cho nhiều service, một chứng chỉ hợp lệ dưới CA đó chưa đủ để cho phép gọi mọi endpoint. Bên nhận phải ràng buộc danh tính client từ chứng chỉ với **danh sách principal/workload được cấp quyền và policy cụ thể**.

## 6. Mutual TLS (mTLS) bổ sung điều gì?

TLS thông thường xác thực **server** ở tầng kênh; client có thể được xác thực bằng session, OAuth token hoặc cơ chế ứng dụng. Với **mTLS**, trong handshake:

- Server xuất trình chứng chỉ để client xác minh đúng server.
- Client cũng xuất trình chứng chỉ, chứng minh sở hữu private key tương ứng.
- Server xác minh chứng chỉ client theo tập trust anchor/issuer, thời hạn, mục đích và chính sách danh tính.
- Hai phía quyết định chỉ tiếp tục trao đổi dữ liệu khi việc xác minh cần thiết thành công.

```mermaid
sequenceDiagram
    participant A as Export worker / TLS client
    participant B as Grades API / TLS server
    participant CA as Trust configurations
    A->>B: ClientHello, SNI/ALPN phù hợp
    B-->>A: Server certificate + handshake proof
    A->>CA: Verify server identity & certificate policy
    CA-->>A: Server verified
    B-->>A: Yêu cầu chứng chỉ client
    A->>B: Client certificate + proof of private key
    B->>CA: Verify client certificate, issuer, usage, identity
    CA-->>B: Client verified
    Note over A,B: Hai phía đã xác thực danh tính trên hop
    A->>B: Request action=grades.readForExport
    B->>B: Service policy + business authz
    B-->>A: Response theo quyền thực tế
```

Sơ đồ là khái niệm: trình tự thông điệp thực trong TLS 1.3 khác TLS 1.2. Điều cần hiểu là **mTLS bảo vệ hai danh tính ở tầng kênh nhưng không tự quyết định quyền theo đối tượng**.

### Khi nào mTLS hữu ích?

- Giao tiếp giữa các microservice có danh tính workload được quản lý.
- Kết nối tới cơ sở dữ liệu hoặc broker yêu cầu xác thực client bằng certificate.
- Một số webhook/B2B integration với khả năng quản lý certificate của đối tác.
- Các kênh có yêu cầu hạn chế client được chấp nhận ngay trước khi xử lý HTTP.

### Khi nào mTLS không nhất thiết phù hợp?

Browser của học viên thường dùng server-authenticated HTTPS cùng xác thực ở lớp ứng dụng. Cấp, lưu, thu hồi chứng chỉ client cho mọi thiết bị/người dùng có chi phí lớn và không tự giải quyết login, session, role hay quyền truy cập.

**Xác thực hai đầu** có thể được xây ở các lớp khác nhau theo threat model. Không nên bắt mọi hệ thống dùng mTLS chỉ để có một biểu tượng bảo mật.

## 7. Xác thực kênh khác với xác thực người dùng cuối

Trong chuỗi:

```text
Browser người dùng -> API Gateway -> Grades API -> Grade DB
```

gateway có thể xác minh **session của giảng viên**, trong khi Grades API nhận request từ **workload gateway** qua mTLS.

Hai danh tính song song:

1. **Workload identity:** thành phần kết nối là `api-gateway`, `export-worker` hay dịch vụ khác?
2. **End-user identity:** request thay mặt học viên, giảng viên hoặc cán bộ nào?

```text
mTLS xác thực:
  peer workload = api-gateway

Application authentication:
  end user = teacher-7

Authorization:
  grades.export trên course-42 của school-a?
```

Không được biến “gateway đã mTLS” thành “mọi yêu cầu qua gateway đều có quyền”. Nếu gateway chuyển context về user, nguồn của context phải được bảo vệ và backend phải biết gateway **được ủy quyền xác nhận điều gì**.

### Trường hợp service gọi thay mặt user

Backend không nên tùy tiện chuyển bearer token của user cho mọi downstream service, đặc biệt service có audience khác. Hãy thiết kế cách truyền user context đáng tin, token exchange hoặc delegation có **audience, scope, thời hạn và resource** rõ khi cần, cộng service-to-service authentication độc lập.

## 8. Khóa riêng là một phần của danh tính, không phải metadata

Certificate thường có thể công bố; **private key** là bí mật dùng để chứng minh sở hữu danh tính tương ứng. Nếu private key của workload bị lộ, kẻ tấn công có thể mạo danh workload trong phạm vi và thời hạn mà hệ thống vẫn chấp nhận chứng chỉ.

### Bảo vệ private key

- Không đưa key vào source code, image build, URL, log hoặc telemetry.
- Cấp certificate/key theo workload, không tái dùng một private key cho nhiều service chỉ vì tiện.
- Giới hạn quyền đọc file/secret hoặc quyền gọi signer/KMS.
- Có quy trình phát hành, rotation, thu hồi và ứng phó khi nghi ngờ lộ khóa.
- Tránh copy toàn bộ bộ khóa sang queue, job hoặc mọi container phụ.
- Theo dõi certificate sẽ hết hạn và khả năng gia hạn trước khi kết nối bị gián đoạn.

Đối với hệ thống có workload identity tự động (chẳng hạn service mesh hoặc certificate manager), cần xác minh **ai được yêu cầu/phát hành danh tính nào**. Một thành phần được phép tự lấy chứng chỉ cho tên tùy ý là rủi ro cấp quyền tại control plane.

## 9. Mutual authentication và trust boundary giữa các hop

Đường truyền thực không nhất thiết end-to-end:

```mermaid
flowchart LR
    C["Browser / client"] -->|"TLS 1: server auth"| L["Load balancer / edge"]
    L -->|"TLS 2 hoặc mTLS"| G["API gateway"]
    G -->|"mTLS 3"| A["Grades API"]
    A -->|"TLS/mTLS 4"| DB[("Grade DB")]
    W["Export worker"] -->|"mTLS 5"| A
```

**Mỗi số là một hop khác nhau**. Khi TLS được kết thúc tại load balancer:

- Load balancer có thể nhìn thấy plaintext ở điểm kết thúc TLS.
- Kết nối phía sau cần chính sách bảo vệ riêng (TLS/mTLS, mạng riêng, identity/authorization).
- Nếu backend có thể bị gọi trực tiếp không qua gateway, kiểm soát tại gateway có thể bị bypass.
- Một proxy có thể xác thực peer ở hop của nó nhưng backend cần nhận bằng chứng danh tính đáng tin bằng cơ chế được thiết kế.

Không nên nói “đã có HTTPS” khi chỉ biết browser → edge có TLS mà không biết đường edge → app, app → DB hoặc worker → app được bảo vệ thế nào.

## 10. Chuyển danh tính sau TLS termination: đừng tin header tự khai

Một gateway có thể thêm header `X-Client-Identity`, `X-User-Id` hoặc `X-Forwarded-Client-Cert`. Nếu client có thể gửi header tương tự, backend có thể bị mạo danh.

```http
GET /internal/grades/export HTTP/1.1
X-Client-Identity: export-worker
X-User-Id: administrator
X-Internal: true
```

**Header không có chữ ký/đường truyền tin cậy không phải chứng chỉ.** Cần:

1. Xác minh gateway là endpoint tin cậy tại hop downstream.
2. Xóa/ghi đè header do client tự gửi trước khi sinh header danh tính mới.
3. Ngăn truy cập trực tiếp từ mạng ngoài hoặc workload không được phép tới backend.
4. Nếu dùng header chứa certificate/identity, chuẩn hóa và xác minh theo policy chứ không parse tùy tiện rồi coi là admin.
5. Backend chỉ tin các claim mà gateway thật sự được ủy quyền cung cấp; tiếp tục business authorization.

### Tách hai câu hỏi

- **Có phải gateway đáng tin gọi backend không?** → mTLS/identity/network.
- **Người dùng của request có quyền sửa bảng điểm lớp X không?** → policy theo actor, action, resource, tenant.

Giải quyết câu đầu không miễn trả lời câu sau.

## 11. Service identity cần đủ hẹp để áp dụng least privilege

Một anti-pattern là mọi service sử dụng chung certificate `platform-service` hoặc chung token `internal`. Server sẽ không thể phân biệt workload export với notification hoặc parser.

### Thiết kế danh tính theo workload

| Workload | Danh tính dự kiến | Quyền cần | Không nên được phép |
| --- | --- | --- | --- |
| `upload-api` | `upload-api` | Ghi job upload đúng scope | Sửa điểm, lấy secret KMS quản trị |
| `document-parser` | `document-parser` | Đọc input job và ghi kết quả tạm | Đọc toàn bộ Grade DB |
| `grading-worker` | `grading-worker` | Gửi kết quả cho job hợp lệ | Quản trị IAM, sửa mọi tenant tùy ý |
| `export-worker` | `export-worker` | Đọc điểm cho báo cáo đã cấp | Phê duyệt/sửa điểm |
| `notification-worker` | `notification-worker` | Truy cập API thông báo | Truy cập API sửa điểm |
| `admin-console` | Principal vận hành riêng | Năng lực cụ thể có kiểm toán | Bỏ qua mọi ràng buộc mặc định |

Danh tính tách biệt hỗ trợ **service-level authorization** và giảm blast radius. Nếu tất cả dùng chung cert/identity, mTLS có thể xác thực “một thành viên của hệ thống” nhưng không phân biệt được dịch vụ nào đang gọi.

### Tránh tin mỗi namespace hoặc tên DNS

Một workload trong cùng Kubernetes namespace không tự là bên gọi đáng tin. DNS name, namespace, IP hoặc nhãn deployment có thể hỗ trợ định tuyến và chính sách, nhưng danh tính được dùng để cấp quyền phải đến từ cơ chế có thẩm quyền, được bảo vệ ở runtime.

## 12. Certificate Subject/SAN của client: ánh xạ vào danh tính như thế nào?

Khi server xác minh chứng chỉ client, bước tiếp theo là **ánh xạ chứng chỉ đã được kiểm tra** vào workload identity được chấp nhận.

Ví dụ, một PKI nội bộ có thể định nghĩa SAN dạng URI cho workload:

```text
spiffe://learning.example/ns/production/sa/export-worker
```

Đây là **ví dụ định dạng danh tính**, không phải yêu cầu mọi hệ thống phải dùng SPIFFE. Quy tắc thực phải dựa vào trust domain/issuer và certificate profile của tổ chức.

### Những điều không nên làm

- Chấp nhận mọi certificate do cùng private CA ký cho mọi action.
- Dùng chuỗi `CN=admin` mà không kiểm tra issuer, usage và nguồn cấp.
- Tin header `X-Client-Cert` do client gửi giống như cert từ TLS handshake.
- Mapping certificate identity dựa trên substring, chẳng hạn `subject.includes("worker")`.
- Cấp quyền cho principal không tồn tại trong inventory chỉ vì string SAN trông hợp lệ.

### Hợp đồng ánh xạ

```text
Verified TLS peer:
  trusted issuer/chain = PASS
  client certificate purpose = PASS
  SAN identity = export-worker trong trust domain được duyệt
  certificate current = PASS

Service policy:
  export-worker có quyền gọi grades.readForExport?

Business policy:
  job J thuộc tenant/course nào; có được xuất ở thời điểm này?
```

**Peer identity là input đã xác minh cho phân quyền, không phải chính kết quả phân quyền.**

## 13. Thiết kế vòng đời certificate: cấp, gia hạn, thu hồi

Kênh có hai đầu được xác thực chỉ bền vững nếu danh tính tiếp tục được quản lý trong suốt vòng đời.

| Giai đoạn | Quyết định cần có | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Enrollment** | Workload nào được yêu cầu identity nào? | Workload quyền thấp lấy cert quyền cao |
| **Issuance** | CA, profile, SAN, EKU, TTL | Phát hành cert sai mục đích hoặc sai tenant |
| **Storage** | Key nằm ở đâu, quyền đọc/gọi ký? | Secret bị sao chép và lộ |
| **Distribution** | Cert/key đến workload nào, theo kênh nào? | Cấp nhầm key cho service |
| **Rotation** | Đổi key/cert không gián đoạn, có overlap kiểm soát | Cert hết hạn gây outage |
| **Revocation** | Phản ứng khi key lộ, service bị xóa hoặc mất quyền | Danh tính bị mạo danh vẫn được chấp nhận |
| **Removal** | Thu hồi quyền, xóa key và trust metadata | “Ghost workload” vẫn truy cập |
| **Monitoring** | Cảnh báo expiry, issuer lạ, authentication failure | Mất kết nối hoặc bị giả mạo không được phát hiện |

**Certificate ngắn hạn** có thể giảm thời gian lộ nếu khóa bị chiếm, nhưng không thay thế cơ chế thu hồi khi yêu cầu chặn tức thời. Ngược lại, revocation qua CRL/OCSP hoặc cơ chế PKI riêng có các giới hạn khả dụng/hiệu lực; chính sách phải phù hợp môi trường thay vì tuyên bố luôn có chặn ngay.

## 14. Chứng chỉ còn hạn chưa chắc còn được phép

Một service `old-export-worker` đã được gỡ khỏi production nhưng certificate cũ còn hạn. Nếu server chỉ kiểm tra chain và SAN hợp lệ, nó có thể tiếp tục chấp nhận workload đã bị ngừng cấp quyền.

Cần phân biệt:

- **Certificate validity:** bằng chứng danh tính ở tầng TLS còn hợp lệ theo các kiểm tra được áp dụng.
- **Identity lifecycle:** workload còn thuộc tập principal được quản lý hay không.
- **Authorization lifecycle:** workload còn được phép thực hiện action này không.

Một cách giảm rủi ro là quản lý danh tính ngắn hạn, kiểm soát cấp mới, cập nhật policy cho workload bị xóa, sử dụng cơ chế thu hồi theo khả năng hạ tầng và kiểm tra policy tại thời điểm truy cập.

**Không nên dùng `certificate.notAfter` làm thời hạn duy nhất cho quyền nghiệp vụ.**

## 15. Fail-secure khi xác thực kênh gặp lỗi

Một kênh an toàn cần mô tả hành vi lỗi rõ trước khi triển khai.

| Tình huống | Anti-pattern | Hành vi phù hợp |
| --- | --- | --- |
| Certificate server không tin cậy | `rejectUnauthorized=false` để kết nối được | Không gửi dữ liệu nhạy cảm; sửa CA/hostname đúng |
| Hostname không khớp SAN | Bỏ kiểm tra hostname | Từ chối và điều tra cấu hình endpoint |
| Certificate client thiếu/hết hạn | Cho qua vì “mạng nội bộ” | Từ chối hoặc chỉ cho đúng public endpoint được thiết kế |
| Client cert issuer sai | Tin vì SAN trùng tên service | Từ chối nếu issuer/trust domain không được phép |
| Workload identity hợp lệ nhưng trái quyền | Coi mọi mTLS peer là admin | Service authz `DENY`; không có side effect |
| IdP/PDP không khả dụng | Tin header role/tenant tự khai | Không thực hiện hành động nhạy cảm |
| Certificate rotation lỗi | Bật plaintext tạm thời | Dừng thao tác hoặc dùng đường dự phòng vẫn có bảo vệ |
| Kho trust anchor lỗi | Chấp nhận mọi cert | Không mở rộng tập trust tùy tiện |
| Gateway/backend auth lỗi | Gọi trực tiếp backend bỏ qua proxy | Không dùng đường bypass mất kiểm soát |
| Clock bị lệch | Bỏ kiểm tra hiệu lực vô thời hạn | Sửa đồng hồ và xử lý lỗi theo chính sách |

**Từ chối một kết nối không đáng tin khác với làm hệ thống không sẵn sàng vĩnh viễn.** Cần thiết kế độ sẵn sàng, giám sát expiry, rollout/rotation trước khi sự cố xảy ra, nhưng không dùng fallback plaintext hoặc vô hiệu hóa verification để giữ KPI.

## 16. Xác thực channel tại gateway, service mesh và ứng dụng

Trong service mesh, sidecar/ambient proxy hoặc gateway có thể thực hiện mTLS thay application. Khi đó:

- Proxy nhận trách nhiệm xác thực peer theo cấu hình mesh.
- Application có thể chỉ thấy HTTP từ một local hop.
- Identity đã xác minh có thể được chuyển qua metadata/header/đường nội bộ có hợp đồng.
- Policy mesh có thể giới hạn **workload nào gọi workload nào**, còn app vẫn giữ quyền nghiệp vụ.

**Sai lầm thường gặp:** thấy cấu hình “mTLS enabled” rồi cho rằng mọi đường đến ứng dụng đều được bảo vệ. Cần xem:

1. Workload có bắt buộc đi qua proxy không?
2. Có port ngoài mesh, hostNetwork, job đặc biệt hoặc ingress bypass không?
3. Policy chọn đúng namespace/workload/port không?
4. Mode là bắt buộc xác thực hay vẫn chấp nhận plaintext cho một số đường?
5. Service-level authorization có giới hạn peer và method cần thiết không?
6. Kết quả identity có bị spoof tại hop proxy → app không?

**Cấu hình khai báo không phải bằng chứng hiệu lực.** Cần thử bằng một workload không có chứng chỉ, chứng chỉ sai và workload có danh tính hợp lệ nhưng không được phép.

## 17. Ví dụ Node.js: server yêu cầu chứng chỉ client

Đoạn mã dưới đây minh họa **vị trí đặt xác thực kênh và service authorization**. Đây là pseudocode TypeScript theo API `node:https`; các hàm `resolveVerifiedWorkload`, `policy`, `readReport` và quản lý certificate cần được hiện thực thực tế.

```ts
import https from "node:https";
import fs from "node:fs";
import type { TLSSocket } from "node:tls";

const server = https.createServer({
  key: fs.readFileSync("/run/secrets/grades-api.key"),
  cert: fs.readFileSync("/run/secrets/grades-api.crt"),
  ca: [fs.readFileSync("/run/trust/client-ca.crt")],
  requestCert: true,
  rejectUnauthorized: true,
  minVersion: "TLSv1.2"
}, async (req, res) => {
  const socket = req.socket as TLSSocket;

  // Thường client không hợp lệ bị chặn ngay trong TLS handshake.
  // Kiểm tra thêm để bảo vệ hợp đồng ở tầng ứng dụng.
  if (!socket.authorized) {
    res.writeHead(401).end();
    return;
  }

  // Chỉ ánh xạ danh tính từ chứng chỉ client ĐÃ xác minh.
  // Helper phải đối chiếu SAN/trust domain và inventory chính xác;
  // không cho phép "CN chứa worker" hoặc header do client tự khai.
  const peer = socket.getPeerCertificate();
  const workload = resolveVerifiedWorkload(peer);
  if (!workload) {
    res.writeHead(403).end();
    return;
  }

  if (req.method !== "POST" ||
      req.url !== "/internal/grades/read-for-export") {
    res.writeHead(404).end();
    return;
  }

  let allowed = false;
  try {
    allowed = await policy.mayCallEndpoint({
      workloadId: workload.id,
      action: "grades.readForExport"
    });
  } catch {
    res.writeHead(503).end();
    return;
  }

  if (!allowed) {
    res.writeHead(403).end();
    return;
  }

  // Phía sau vẫn phải kiểm tra job, tenant, resource và
  // phạm vi quyền nghiệp vụ trước khi đọc dữ liệu.
  await readReportWithAuthorizedJob(req, res, workload);
});

server.listen(8443);
```

### Phân tích từng lớp

1. `key`/`cert`: server trình bày chứng chỉ cho client.
2. `ca`: tập trust anchor dùng để xác minh chứng chỉ **client** theo cấu hình server; không nên đặt bất kỳ CA không kiểm soát nào vào đây.
3. `requestCert: true`: server yêu cầu certificate của client.
4. `rejectUnauthorized: true`: không tiếp tục kênh khi xác minh chứng chỉ client không hợp lệ.
5. `resolveVerifiedWorkload`: ánh xạ chứng chỉ đã xác minh sang principal được quản lý; không dựa vào header tự khai.
6. `policy.mayCallEndpoint`: kiểm tra **dịch vụ nào được phép gọi API nào**.
7. `readReportWithAuthorizedJob`: tiếp tục **phân quyền nghiệp vụ theo job/tenant/resource**, không tự tin mọi request từ một workload đã được cấp quyền truy cập method.

### Giới hạn quan trọng

- Chỉ đặt `minVersion` không cấu thành toàn bộ TLS policy. Cần cấu hình giao thức, cipher, certificate profile, key management và thư viện đã được hỗ trợ/cập nhật theo môi trường.
- `getPeerCertificate()` cho biết thông tin certificate; việc parse SAN và ánh xạ principal cần hàm được kiểm thử chặt. Không dùng phép tìm chuỗi thiếu kiểm chứng.
- Ví dụ không có đầy đủ parser body, quota, timeout, audit, xử lý exception từ use case hoặc shutdown/rotation.
- Nếu TLS được kết thúc ở service mesh/proxy, application có thể không nhận được client certificate trực tiếp. Khi ấy phải dùng hợp đồng identity/proxy phù hợp, không sao chép đoạn mã vào nơi không có TLS peer thật.

## 18. Ví dụ Node.js: client xác minh đúng server và trình bày danh tính

Phía client cần dùng trust anchor dành cho **server** và tên endpoint chính xác, đồng thời giữ private key client an toàn.

```ts
import https from "node:https";
import fs from "node:fs";

const options: https.RequestOptions = {
  hostname: "grades.internal.example",
  port: 8443,
  path: "/internal/grades/read-for-export",
  method: "POST",
  ca: [fs.readFileSync("/run/trust/server-ca.crt")],
  cert: fs.readFileSync("/run/secrets/export-worker.crt"),
  key: fs.readFileSync("/run/secrets/export-worker.key"),
  rejectUnauthorized: true,
  minVersion: "TLSv1.2",
  timeout: 5000,
  headers: {
    "content-type": "application/json"
  }
};

const req = https.request(options, (res) => {
  // Response phải được giới hạn, kiểm tra status/schema/size.
  // Server authn và mTLS không khiến response tự hợp lệ về nghiệp vụ.
  res.resume();
});

req.on("timeout", () => req.destroy(new Error("TIMEOUT")));
req.on("error", (err) => handleTransportFailure(err));
req.end(JSON.stringify({ jobId: "example-job-reference" }));
```

Client dùng hostname thực trong URL/connection để TLS library kiểm tra **hostname/SAN** theo mặc định; không tự tắt `checkServerIdentity` hoặc `rejectUnauthorized`. Nếu connect theo IP nhưng muốn xác thực tên DNS khác, cần cấu hình `servername` và hostname verification đúng theo library; không sửa bằng cách bỏ kiểm tra tên.

### Khi endpoint không đáp ứng chứng chỉ

Nếu CA cấu hình sai, server certificate hết hạn hoặc SAN không khớp, **client phải báo lỗi xác minh**. Việc sửa đúng là điều chỉnh certificate, trust bundle hoặc tên endpoint theo chính sách, không phải chuyển sang `http://` hay `verify=false`.

### Các yêu cầu ngoài TLS

- Giới hạn kết nối, response body size, redirect và thời gian chờ.
- Kiểm tra status code và schema response trước khi coi là dữ liệu đáng tin.
- Ngăn client nhận URL tùy ý từ request rồi chuyển sang endpoint nội bộ ngoài allowlist (rủi ro SSRF).
- Không ghi private key/token vào exception.
- Có chiến lược retry an toàn, idempotency và quan sát lỗi hợp lý.

## 19. Một ví dụ policy service mesh (minh họa, không phải cấu hình hoàn chỉnh)

Trong một triển khai tương thích với Istio, hai resource dưới đây diễn đạt ý tưởng: **yêu cầu mTLS** tới workload `grades-api` và **chỉ cho workload `export-worker` gọi một endpoint cụ thể**.

```yaml
# Ví dụ minh họa cho môi trường có Istio được cấu hình đúng.
# namespace, trust domain, proxy injection và policy khác
# phải được kiểm tra theo phiên bản và triển khai thực tế.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: grades-api-strict-mtls
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  mtls:
    mode: STRICT
---
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: grades-api-export-reader
  namespace: learning
spec:
  selector:
    matchLabels:
      app: grades-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/learning/sa/export-worker"
      to:
        - operation:
            methods: ["POST"]
            paths: ["/internal/grades/read-for-export"]
```

### Diễn giải chính xác

- `PeerAuthentication` ở chế độ `STRICT` hướng tới việc yêu cầu mTLS đối với traffic chịu sự quản lý của mesh theo selector.
- `AuthorizationPolicy` chỉ cho những request phù hợp principal/method/path được mô tả vào workload được chọn; cú pháp principal phụ thuộc trust domain và mô hình danh tính mesh.
- Nếu chọn sai workload label, namespace hoặc có đường bypass không qua proxy, policy có thể không bảo vệ đúng API mong muốn.
- NetworkPolicy, RBAC/IAM, cấu hình ingress và quyền DB vẫn cần được đánh giá riêng.
- Quan trọng nhất, policy trên **chỉ kiểm soát service-to-service call**, không trả lời `jobId` có thuộc người yêu cầu và tenant hợp lệ hay không.

**Đừng sao chép manifest vào production mà chưa xác minh** phiên bản CRD, mô hình workload identity, port, trust domain, độ phủ của proxy và kết quả negative tests trong chính cluster đó.

## 20. Database, broker và object storage cũng phải xác thực hai phía

Không chỉ HTTP API mới có ranh giới cần mutual authentication.

### Worker → Database

DB client cần xác minh đúng DB server, tránh kết nối tới máy chủ giả. DB cũng phải xác thực workload/client bằng cơ chế được thiết kế: certificate, mật khẩu chuyên biệt, IAM DB auth hoặc phương án khác. Sau đó còn cần **grants, schema/row scope và quyền SQL** phù hợp.

```text
TLS client:
  "Tôi đang nói chuyện với DB server đúng danh tính?"

DB authentication:
  "Workload nào đang đăng nhập?"

DB authorization:
  "Workload này được SELECT/UPDATE những tài nguyên nào?"
```

Việc bật TLS cho DB **không tự bảo đảm** client đã xác minh certificate server nếu driver vẫn ở chế độ không xác thực hostname/chain. Cần xem cấu hình driver, trust bundle và kết quả test thực.

### API → Queue/Broker

Broker phải có danh tính endpoint để producer/consumer xác minh; broker xác thực principal dùng để publish/consume, rồi giới hạn quyền theo topic/queue. Nếu mọi workload có cùng credential producer/admin, mã hóa kết nối không giúp hạn chế ai có thể tạo job giả.

### Workload → Object storage

Storage endpoint xác thực bằng TLS; workload chứng minh danh tính qua IAM/credential phù hợp. Quyền đọc/ghi object, prefix và bucket policy phải được giới hạn. `https://` không thay cho quyền object storage.

### Tác động của proxy

Một database proxy hoặc broker gateway có thể kết thúc TLS và tạo hop khác. Khi đó phải xác định rõ identity ở hai hop, không mặc định certificate của client được DB cuối nhìn thấy.

## 21. Webhook đối tác: mTLS, HMAC hay chữ ký payload?

Giả sử đối tác chấm bài gọi `POST /grading/webhook` để cập nhật kết quả.

Ba lớp có mục đích khác nhau:

| Cơ chế | Xác minh | Phạm vi/giới hạn |
| --- | --- | --- |
| HTTPS server authentication | Đối tác xác minh đúng gateway của nền tảng | Nền tảng chưa biết bên gọi là ai chỉ từ HTTPS |
| mTLS client certificate | Gateway xác minh danh tính client/đối tác theo PKI | Không tự chứng minh payload/job có quyền |
| HMAC/chữ ký payload | Xác minh nguồn và toàn vẹn payload theo giao thức, hỗ trợ chống replay khi thiết kế đúng | Không thay thế object/business authorization |

Không nhất thiết phải dùng cả mTLS và HMAC với mọi tích hợp. Chọn dựa trên mô hình đe dọa, hạ tầng đối tác, điểm kết thúc TLS và nhu cầu bảo vệ payload xuyên các hop.

### Kịch bản dễ hiểu

Đối tác A có client certificate hợp lệ và gửi:

```json
{
  "jobId": "job-of-partner-b",
  "tenantId": "school-b",
  "submissionId": "submission-b-9",
  "score": 100
}
```

Gateway có thể **xác thực thành công đối tác A tại kênh**. Nhưng worker vẫn phải đối chiếu job store: đối tác A không được giao job của B. Nếu chỉ dựa vào mTLS để cho ghi điểm, service trở thành **confused deputy** dùng đặc quyền của mình thay caller trái quyền.

### Cần gì để xử lý đúng?

1. Đối tác xác minh đúng server qua TLS.
2. Server xác minh đối tác qua client cert/credential/chữ ký theo giao thức.
3. Thông điệp được chống replay, kiểm tra schema và giới hạn kích thước.
4. Tra job có thẩm quyền và kiểm tra đúng partner, tenant, submission, state.
5. Chỉ cho update khi chính sách nghiệp vụ cho phép.
6. Worker dùng quyền DB hẹp và thao tác idempotent phù hợp.

## 22. Browser và mobile: xác thực phía client ở lớp nào?

Đối với ứng dụng web thông thường, browser xác minh server certificate/hostname qua HTTPS, còn API xác thực **người dùng** bằng cookie session hoặc token.

### Cookie và session

Server cần quản lý session hợp lệ, thời hạn, thu hồi và phân quyền action/resource. Cookie có thể cấu hình `Secure`, `HttpOnly`, `SameSite` theo nhu cầu. Khi cookie được browser gửi tự động, cần đánh giá và bảo vệ **CSRF** cho các thao tác thay đổi trạng thái.

### Bearer token

API cần xác minh nguồn phát, audience, thời hạn, chữ ký/thuật toán, scope và quyền hiện hành phù hợp. Một token có chữ ký đúng nhưng dành cho API khác không tự hợp lệ.

### CORS không phải authentication

CORS là cơ chế của **trình duyệt** liên quan đọc response cross-origin, không xác minh user trên mọi API client và không thay object-level authorization. Không dùng CORS thay cho xác thực kênh hoặc phân quyền.

### Mobile app và certificate pinning

Pinning có thể giảm một số rủi ro trong mô hình đe dọa cụ thể nhưng tăng nguy cơ ứng dụng mất kết nối khi xoay vòng key/certificate. Không coi pinning là yêu cầu phổ quát cho mọi ứng dụng. Nếu dùng, cần quản lý pin dự phòng, vòng đời cập nhật và quy trình khôi phục, đồng thời vẫn kiểm tra TLS certificate theo chính sách.

**Không nhúng private key/secret server trong frontend/mobile** và coi đó là bí mật độc quyền để xác thực mọi client. Phần mềm được phân phối cho người dùng không phải nơi giữ private key của server.

## 23. Xác thực endpoint đích và nguy cơ SSRF

Ngay cả TLS verification đúng vẫn có thể đưa một server đến **endpoint không được phép về nghiệp vụ** nếu bên gọi được tùy ý chọn URL.

Ví dụ, một API nhận `callbackUrl` từ client rồi gửi dữ liệu học viên đến URL đó. TLS có thể xác minh thành công hostname do attacker kiểm soát, nhưng ứng dụng vẫn lộ dữ liệu vì **đích đến chưa được phê duyệt**.

### Hợp đồng kết nối outbound

- Đối tượng đích phải được xác định từ cấu hình/trust registry hoặc allowlist theo mục đích.
- Kiểm tra scheme, host, port, redirect và kết quả DNS theo mô hình SSRF.
- Ngăn truy cập đích nội bộ/metadata nhạy cảm bằng policy mạng và route phù hợp.
- Xác minh TLS hostname với **tên đích đã được phê duyệt**, không với string tự khai tùy ý.
- Không truyền bearer token, cookie hoặc client certificate có quyền rộng cho endpoint không có thẩm quyền.
- Giới hạn thời gian, kích thước response và số redirect.

**TLS trả lời “đây có phải endpoint sở hữu danh tính hostname này?”; authorization outbound trả lời “ứng dụng có được phép gửi dữ liệu tới hostname này không?”.**

## 24. Nguy cơ downgrade và các lựa chọn “tiện cho dev”

Các lối tắt khiến xác thực kênh bị bỏ qua thường xuất hiện trong quá trình phát triển:

```text
verifyTLS=false
rejectUnauthorized=false
insecureSkipVerify=true
curl -k
http:// thay cho https://
"accept any certificate"
"skip hostname verification"
"trust all internal IPs"
```

Một vài công cụ có cờ như trên để chẩn đoán; **không xem chúng là cấu hình an toàn cho sản xuất** và không dùng làm giải pháp cố định cho lỗi certificate.

### Cách xử lý khi môi trường test dùng private CA

1. Phát hành certificate server có SAN đúng tên mà client sử dụng.
2. Cấu hình client tin **CA được phê duyệt** hoặc trust bundle phù hợp.
3. Giữ hostname verification và chain validation bật.
4. Nếu dùng mTLS, cấp client cert đúng workload và trust domain.
5. Kiểm tra ngày giờ, certificate chain, rotation và thời hạn.
6. Chạy test từ chính workload/image/network thực tế, không chỉ từ laptop.

### Cấu hình phiên bản TLS

Ưu tiên phiên bản TLS và cipher suite được môi trường/chuẩn bảo mật hiện hành hỗ trợ; loại bỏ các phiên bản/cấu hình cũ yếu. Trong hệ sinh thái hỗ trợ, TLS 1.3 thường là lựa chọn tốt, TLS 1.2 có thể vẫn cần vì tương thích theo chính sách. Không tự triển khai giao thức mã hóa hoặc dùng chế độ “tạm chấp nhận plaintext” làm phương án dự phòng.

## 25. Threat model cho xác thực hai đầu

### Tài sản

Điểm, bài nộp, thông tin học viên, phiên đăng nhập, khóa chứng chỉ, job xuất/chấm điểm và quyền truy cập dữ liệu nhiều tenant.

### Năng lực đối thủ cần xét

- Điều khiển DNS, proxy hoặc một segment mạng trong phạm vi threat model.
- Tự viết client gọi API nội bộ có thể truy cập.
- Chiếm certificate/private key hoặc token của một workload quyền thấp.
- Gửi request trực tiếp bypass gateway/proxy nếu có đường mở.
- Khai thác cấu hình sai SAN/hostname/CA hoặc chuyển tiếp identity header.
- Phát lại message/webhook, lợi dụng policy thiếu object scope.
- Tận dụng thời điểm rotation hoặc outage để tìm đường fallback không an toàn.

### Risk–control–verification

| Risk | Kiểm soát thiết kế | Bằng chứng cần có |
| --- | --- | --- |
| Server giả mạo | Certificate chain + hostname/SAN validation | Client từ chối cert sai tên/issuer |
| Client giả mạo | mTLS/credential đúng loại, mapping principal | Server từ chối thiếu/sai client cert |
| Cert có CA đúng nhưng sai mục đích | EKU/usage, identity policy | Cert sai profile không được chấp nhận |
| Service hợp lệ vượt quyền | Workload authorization + business PEP | Notification worker không sửa điểm |
| Bypass qua proxy | Chặn direct path; identity propagation có bảo vệ | Request tới backend trực tiếp không có quyền |
| Trust domain quá rộng | CA/issuer/identity allowlist | Cert của domain không liên quan bị chặn |
| Key bị lộ hoặc service bị xóa | Rotation/revocation/identity inventory | Quyền bị thu hồi theo hợp đồng |
| TLS lỗi được fallback plaintext | Fail-secure | Không tạo request/side effect qua đường không bảo vệ |
| mTLS ở hop 1 nhưng hop 2 plaintext | Rà soát từng hop, policy tương ứng | Quan sát/kịch bản runtime có phủ đúng hop |
| Job message dùng certificate của producer như quyền nghiệp vụ | PEP theo job, tenant, state | Signed/mTLS-valid but wrong-job bị từ chối |
| Lộ cert/key qua log | Secret handling và log allowlist | Traces/errors không chứa private key |
| Rotation làm outage | Cert monitoring/overlap đã kiểm soát | Rehearsal với cả key cũ/mới theo policy |

## 26. Ma trận kiểm thử positive, negative và fault

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| C-01 | Client đúng CA, server đúng SAN, cert client hợp lệ | Thiết lập kênh và chỉ được action đã cấp |
| C-02 | Server cert đúng CA nhưng SAN cho hostname khác | Client từ chối kết nối |
| C-03 | Server cert do CA chưa tin cậy ký | Client từ chối |
| C-04 | Server cert hết hạn hoặc chưa có hiệu lực | Client từ chối theo policy |
| C-05 | Không có client cert trên endpoint mTLS bắt buộc | Không vào use case nhạy cảm |
| C-06 | Client cert tự ký hoặc issuer sai | Không có workload identity hợp lệ |
| C-07 | Client cert hợp lệ nhưng identity không nằm trong allowlist | Bị từ chối ở service authorization |
| C-08 | Client cert hợp lệ của notification worker gọi API sửa điểm | Không sửa DB |
| C-09 | Giả header `X-Client-Identity: export-worker` | Không thay danh tính thật |
| C-10 | Gọi trực tiếp backend bỏ qua gateway/proxy | Không có đường bypass cấp quyền |
| C-11 | API gateway chỉ có TLS ở hop 1, hop 2 chưa được kiểm soát | Kiểm tra cấu hình phát hiện thiếu bảo vệ |
| C-12 | Token user đúng chữ ký nhưng sai audience | Không được chấp nhận ở API này |
| C-13 | Partner mTLS hợp lệ nhưng `jobId` thuộc partner khác | Không cập nhật điểm |
| C-14 | Hết hạn client cert khi kết nối mới | Kết nối mới bị từ chối theo chính sách |
| C-15 | Mất trust bundle/CA hoặc kết nối PDP lỗi | Không bật `verify=false` hoặc fallback admin |
| C-16 | Xoay vòng certificate hợp lệ có overlap | Kết nối mới hoạt động đúng; cert bị thu hồi không còn được phép theo policy |
| C-17 | Worker tenant A gửi course tenant B | Business PEP và DB chặn đọc ngoài scope |
| C-18 | Signed URL tải report còn hạn sau thu hồi quyền | Hành vi khớp hợp đồng thu hồi đã thiết kế |
| C-19 | Direct HTTP/plaintext tới endpoint chỉ được TLS | Bị từ chối, không xử lý request |
| C-20 | Một request bị từ chối ở TLS hoặc authorization | Không có job/DB/storage side effect |
| C-21 | Chuyển tiếp header cert bị giả sau reverse proxy | Backend không cấp identity từ header chưa bảo vệ |
| C-22 | Workload có identity đúng nhưng API path/action khác | Service authz từ chối đường không được cấp |

### Positive baseline là bắt buộc

Một test kết nối thất bại vì DNS không phân giải, port đóng hoặc backend bị down **không chứng minh xác thực certificate** đã hoạt động. Cần chứng minh:

1. Cùng môi trường, danh tính **đúng** thực sự kết nối được.
2. Chỉ thay chứng chỉ/tên/identity của đối tượng test, điều kiện khác giữ nguyên.
3. Lỗi xảy ra ở lớp xác minh dự kiến, không phải do timeout/ngẫu nhiên.
4. Kênh được xác thực vẫn bị service/business authorization từ chối khi trái quyền.
5. Không có side effect sau các ca bị từ chối.

## 27. Ví dụ kiểm thử hợp đồng bằng TypeScript

Đây là **pseudocode theo phong cách Jest/Vitest**, không phải bộ test có thể chạy nếu thiếu fixture và PKI test. Các helper phải thực hiện handshake thật trong môi trường kiểm thử riêng.

```ts
describe("Mutual channel authentication", () => {
  let fx: MtlsTestFixture;

  beforeEach(async () => {
    fx = await createMtlsFixture({
      serverIdentity: "grades.internal.example",
      trustedClientIdentities: ["export-worker"]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("chấp nhận đúng hai đầu và đúng action", async () => {
    const res = await fx.connectAs("export-worker")
      .requestGradesForJob(fx.authorizedJob.id);

    expect(res.status).toBe(200);
    expect(res.scope).toEqual(fx.authorizedJob.scope);
  });

  it("không chấp nhận server cert sai tên", async () => {
    await fx.replaceServerCertificate({
      issuer: "trusted-server-ca",
      dnsSan: "wrong.internal.example"
    });

    await expect(
      fx.connectAs("export-worker")
        .requestGradesForJob(fx.authorizedJob.id)
    ).rejects.toMatchObject({ category: "TLS_IDENTITY_FAILURE" });
  });

  it("client cert hợp lệ nhưng sai principal bị từ chối", async () => {
    const before = await fx.grades.snapshot(fx.tenantA);
    const res = await fx.connectAs("notification-worker")
      .tryEditGrade(fx.gradeA.id, 100);

    expect([401, 403]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.tenantA)).toEqual(before);
  });

  it("partner đúng mTLS nhưng sai job không được sửa điểm", async () => {
    const before = await fx.grades.snapshot(fx.tenantB);
    await fx.connectAs("partner-a")
      .postGradingResult({
        jobId: fx.jobOfPartnerB.id,
        score: 100
      });
    await fx.waitForGradingConsumerDecision();

    expect(await fx.grades.snapshot(fx.tenantB)).toEqual(before);
  });
});
```

### Các điều kiện để test có giá trị

- Fixture phải cấp cert hợp lệ và cert sai tên/issuer **theo chủ đích**, không dùng cert hết hạn cho ca đang test hostname.
- Test authorization cần kết nối TLS thành công trước; nếu client cert chưa được tin, kết quả không chứng minh service policy.
- Test partner sai job phải dùng job thật của partner khác và chứng chỉ đúng của A.
- Không chỉ dựa vào HTTP status; kiểm tra job, DB, queue, storage và log.
- Nếu mesh/proxy xử lý mTLS, test phải đi qua **đúng datapath triển khai**, không chỉ kết nối tới localhost mock.

## 28. Kiểm tra TLS thủ công: hữu ích nhưng không thay integration test

Một người vận hành có thể dùng công cụ TLS để xem chuỗi chứng chỉ, tên và chính sách xác minh. Ví dụ minh họa, chạy trong môi trường được phép:

```bash
openssl s_client \
  -connect grades.internal.example:443 \
  -servername grades.internal.example \
  -verify_hostname grades.internal.example \
  -verify_return_error \
  -CAfile trusted-server-ca.pem
```

Lệnh này hữu ích để khảo sát **server certificate chain và hostname** đối với CA được cấu hình. Nó không chứng minh client cert/identity được kiểm tra ở server, không chứng minh business authorization và không cho biết toàn bộ route/proxy đang áp policy.

Nếu endpoint yêu cầu mTLS, có thể cần certificate/key **test** cho client khi kiểm thử riêng. Không đưa private key production vào lệnh chẩn đoán rồi chia sẻ transcript; output của công cụ/log phải được xử lý phù hợp.

### Không dùng kết quả sai để kết luận PASS

- `CONNECTED` chỉ có nghĩa một socket được mở, chưa chứng minh hostname/chain đúng nếu kiểm tra bị bỏ qua.
- Dòng hiển thị certificate chưa chứng minh policy server xác thực client.
- Một kết nối fail do firewall chưa chứng minh mTLS chặn sai principal.
- Kết nối thành công tới API đọc không chứng minh API ghi đã được phân quyền.

**Bằng chứng tốt** phải liên kết cấu hình, handshake identity, policy service và hành vi của chính API cần bảo vệ.

## 29. Case study: Export worker và Grades API trong nền tảng đa tenant

### 29.1. Bối cảnh

Một nền tảng có nhiều trường. Học viên nộp bài qua API, giảng viên yêu cầu xuất bảng điểm, `export-worker` gọi `grades-api` để đọc điểm rồi lưu CSV vào private storage.

Thiết kế ban đầu:

```text
Web API tạo job theo courseId, tenantId từ request.
Export worker -> Grades API: HTTPS nhưng bỏ xác minh hostname.
Grades API chấp nhận tất cả IP trong mạng nội bộ.
Worker dùng chung một token "internal" với grading/notification.
Grades API cho mọi internal token đọc nhiều tenant.
Private report URL được tải chỉ bằng jobId.
```

### 29.2. Những lỗi trust boundary

| Risk | Vấn đề | Tác động |
| --- | --- | --- |
| R1 | Worker bỏ hostname verification | Có thể kết nối tới endpoint giả mạo |
| R2 | Grades API tin IP/network thay identity | Client nội bộ trái quyền có thể được chấp nhận |
| R3 | Chia sẻ token/cert giữa các worker | Không phân biệt năng lực từng workload |
| R4 | mTLS hoặc HTTPS bị xem là business `ALLOW` | Worker đọc dữ liệu ngoài job/tenant |
| R5 | Tenant từ request tự khai | Caller mượn worker để xuất dữ liệu trường khác |
| R6 | Job không được xác minh lúc chạy | Quyền hết hạn/thu hồi vẫn tiếp tục |
| R7 | URL tải chỉ dựa vào jobId | Rò dữ liệu ở đường tải phụ |
| R8 | Xoay vòng certificate thủ công, không giám sát | Outage hoặc cấu hình `verify=false` tạm thời |

### 29.3. Thiết kế mục tiêu

```mermaid
flowchart LR
    U["Giảng viên / Client"] -->|"HTTPS + session"| API["Export API: authn + PEP"]
    API -->|"Job đã scope"| JOB[("Job store")]
    API -->|"jobId"| Q[("Queue")]
    Q --> W["Export worker: identity riêng"]
    W -->|"mTLS client/server + service authz"| G["Grades API"]
    G -->|"Business authz theo job/tenant"| JOB
    G --> DB[("Grade DB")]
    W -->|"TLS + IAM scope"| S[("Private storage")]
    U -->|"HTTPS + download authz"| DL["Download API"]
    DL --> S
```

**Điều kiện để luồng đúng:**

1. API xác thực người dùng, kiểm tra quyền `grades.export` trên lớp thuộc tenant đã xác minh.
2. API tạo job record có actor, action, resource, scope, state và hiệu lực theo chính sách.
3. `export-worker` có certificate/workload identity riêng và xác minh server `grades-api` qua TLS.
4. `grades-api` xác thực client workload và chỉ cho principal `export-worker` gọi method đọc phù hợp.
5. Business PEP kiểm tra job và tenant trước truy vấn; không lấy tenant từ client/header chưa kiểm chứng.
6. DB role/row scope và storage IAM giới hạn quyền hiệu lực.
7. Download API kiểm tra quyền người tải trên report theo chính sách; `jobId` không tự là quyền.
8. Certificate được gia hạn/thu hồi và quan sát đúng vòng đời.

### 29.4. Hai kiểm thử quan trọng nhất

**Ca A – Đúng TLS nhưng sai quyền:** `notification-worker` có certificate hợp lệ được CA nội bộ phát hành, gọi `grades-api` yêu cầu sửa điểm. Handshake có thể thành công nếu CA được tin, nhưng **service policy hoặc PEP phải từ chối**. Không có bản ghi DB bị thay đổi.

**Ca B – Đúng workload nhưng sai tenant:** `export-worker` có mTLS hợp lệ nhưng xử lý `jobId` được giả mạo nhằm đọc lớp của school-B từ yêu cầu của school-A. **Business policy và data scope phải từ chối**; không có báo cáo vượt tenant.

Nếu chỉ chạy ca “certificate sai bị từ chối”, nhóm mới chứng minh **kênh**, chưa chứng minh **phân quyền**.

### 29.5. Đánh đổi

- Hệ PKI/workload identity, cấp cert và rotation làm tăng trách nhiệm vận hành.
- mTLS có chi phí handshake và quản lý trust bundle; connection pooling và cấu hình an toàn cần được xem xét.
- Policy theo service và business thêm bước kiểm tra; có thể cần cache có scope và độ mới được quy định.
- Nếu dùng mesh, việc chẩn đoán cần hiểu proxy, identity, port/traffic capture và policy hiệu lực.
- Thiết kế mới giúp phân biệt nguồn kết nối, ngăn worker bị dùng như confused deputy và giới hạn tác động của một workload bị chiếm.

## 30. Vòng đời và ứng phó sự cố danh tính kênh

Giả sử nghi ngờ private key của `export-worker` bị lộ. Đây không chỉ là chuyện “phát lại cert mới”.

### Các bước ứng phó cần cân nhắc

1. Xác định principal, certificate serial/fingerprint và trust domain bị ảnh hưởng bằng dữ liệu đã được bảo vệ.
2. Cô lập workload/credential bị nghi ngờ và hạn chế quyền service/DB theo cơ chế vận hành đã phê duyệt.
3. Thu hồi hoặc vô hiệu hóa identity/quyền theo khả năng PKI và policy; không chỉ chờ hết hạn nếu rủi ro không chấp nhận được.
4. Phát hành key mới qua quy trình enrollment được kiểm soát; không tái dùng private key đã nghi ngờ lộ.
5. Kiểm tra bản ghi truy cập, yêu cầu bất thường, job và side effect đã xảy ra trong cửa sổ rủi ro.
6. Đảm bảo certificate cũ không tiếp tục được chấp nhận theo chính sách và môi trường thực.
7. Rà soát đường xuất secret qua log/image/CI/volume và khắc phục gốc rễ.
8. Chạy test mTLS và service/business authorization sau khi phục hồi.

### Quản lý rotation an toàn

Trong quá trình xoay vòng bình thường, có thể cần giai đoạn client và server cùng tin hai thế hệ certificate/CA. Giai đoạn này phải được **giới hạn thời gian và scope**, không được để trust bundle mở rộng vô thời hạn. Sau khi chuyển đổi, gỡ CA/key cũ theo kế hoạch và test lại.

**Lưu ý:** nếu kẻ tấn công đã có private key còn hiệu lực, chỉ thay certificate trên server không bảo đảm bên nhận đã từ chối key cũ. Phải xử lý trust/revocation/authorization ở nơi cấp quyền.

## 31. Quan sát lỗi kênh mà không làm lộ secret

Logs và metrics nên giúp phân biệt:

- Không xác minh được server certificate chain.
- Hostname/SAN không khớp.
- Client cert thiếu, hết hạn, issuer sai hoặc không được tin.
- mTLS được chấp nhận nhưng service principal bị từ chối quyền.
- User/job hợp lệ về channel nhưng bị business policy từ chối.
- Certificate sắp hết hạn hoặc rotation thất bại.
- Kết nối retry/timeout tăng bất thường.

### Những gì nên tránh ghi

- Private key, token, cookie, Authorization header.
- Raw request chứa điểm/dữ liệu học viên nếu không cần.
- Toàn bộ client certificate/subject ngoài nhu cầu, vì có thể chứa thông tin nhận dạng.
- Full TLS debug transcript vào hệ thống log có người truy cập rộng.

Có thể ghi **mã lỗi chuẩn hóa, tên workload được quản lý, correlation ID, thời gian và phiên bản cấu hình** ở mức cần thiết. Cần bảo vệ log và áp dụng retention/allowlist theo chính sách dữ liệu.

### Đặt cảnh báo cho lỗi bảo mật và lỗi vận hành

Một loạt lỗi `certificate_unknown` có thể do rotation sai, cấu hình trust bundle hoặc nỗ lực kết nối không được phép. Không nên mặc định mỗi lỗi TLS là tấn công; cũng không nên coi các đợt tăng lỗi client authentication là bình thường nếu không điều tra.

## 32. Quy trình thiết kế kênh giao tiếp trước khi triển khai

1. **Vẽ mọi hop:** browser, LB, gateway, mesh, API, queue, worker, DB, storage và đối tác.
2. **Ghi principal ở mỗi đầu:** hostname/service identity/user/partner nào được mong đợi?
3. **Xác định cơ chế:** server-authenticated TLS, mTLS, application credential, session, workload IAM hay kết hợp.
4. **Chọn trust anchor và danh tính:** issuer/CA, SAN/hostname, client principal, certificate profile.
5. **Đặt quyền:** workload nào được gọi action/method nào; user/job/tenant nào có quyền nghiệp vụ?
6. **Kiểm tra đường bypass:** direct backend, port khác, legacy API, plaintext path, queue producer.
7. **Thiết kế private key lifecycle:** nơi cấp, lưu, rotate, revoke và monitor.
8. **Xác định lỗi:** certificate sai, CA lỗi, PDP timeout, clock skew, rotation thất bại → fail-secure.
9. **Thiết kế observability:** thông tin cần cho troubleshooting mà không lộ key/token/PII.
10. **Chạy positive baseline:** cert/identity đúng và action hợp lệ hoạt động.
11. **Chạy negative/fault tests:** wrong SAN, wrong issuer, missing client cert, unauthorized workload, cross-tenant, policy lỗi.
12. **Xác minh runtime:** test qua network path thật, TLS terminator/proxy và đúng workload identity.
13. **Ghi bằng chứng:** cấu hình, phiên bản, phạm vi test, residual risks, owner, kế hoạch rotation.

## 33. Mẫu quyết định kiến trúc (ADR)

```text
ADR ID: COMM-003
Title: Xác thực hai đầu kênh Export worker -> Grades API.

Context:
  Kênh nội bộ xử lý bảng điểm nhiều tenant.
  Chỉ dựa vào private network hoặc HTTPS thiếu server verification
  không đủ để xác định peer và quyền.

Expected endpoints:
  Client identity: export-worker trong trust domain production.
  Server identity: grades-api.internal.example.

Channel authentication:
  - Worker xác minh server certificate chain + DNS SAN.
  - Grades API/mesh yêu cầu client certificate hợp lệ.
  - Workload identity được ánh xạ từ SAN theo trust policy.
  - Không cho verify=false, plaintext fallback hoặc header spoof.

Authorization:
  - Chỉ export-worker được gọi method đọc cho export.
  - Business PEP kiểm tra job, tenant, resource và thời điểm.
  - DB/storage có quyền workload tối thiểu.

Certificate lifecycle:
  - Cấp từ authority được phê duyệt.
  - Key không xuất vào log/image.
  - Gia hạn tự động, cảnh báo expiry.
  - Quy trình thu hồi/rotation/incident đã thử.

Failures:
  - Wrong SAN, issuer, expiry, missing client cert -> deny.
  - Policy/job store unavailable -> không truy cập dữ liệu.
  - Không có đường bypass qua gateway/proxy.

Verification:
  - TLS positive/negative tests qua deployed datapath.
  - Valid peer nhưng unauthorized action -> DENY.
  - Valid peer nhưng wrong-tenant job -> DENY.
  - DB/queue/storage side effects checked.
  - Rotation rehearsal và kiểm tra effective policy.

Trade-offs:
  - PKI/mesh complexity, lifecycle monitoring, latency.

Residual risks:
  - Key compromise trong thời gian còn chấp nhận.
  - Sai business policy, config drift, token bị lộ.

Owner/review triggers:
  Platform + Backend + Security.
  Khi thêm workload, issuer/CA, ingress, port, method,
  identity provider, token flow hoặc thay trust domain.
```

## 34. Bài tập thực hành: kiểm tra hai đầu của chuỗi chấm bài

Một hệ thống có đường truyền:

```text
Browser -> API Gateway -> Submission API -> Queue
Queue -> Parser worker -> Grading API -> Grade DB
Partner Grading -> Webhook Gateway -> Grading worker
```

Thiết kế hiện tại:

- Browser dùng HTTPS tới gateway nhưng gateway → Submission API là HTTP trên mạng nội bộ.
- Parser worker gọi Grading API bằng HTTPS với `rejectUnauthorized=false`.
- Grading API coi mọi `X-Internal: true` là service được tin.
- Parser, notification và export worker dùng chung một certificate.
- Partner webhook dùng mTLS nhưng worker tin `tenantId`/`jobId` trong payload.
- Khi certificate client hết hạn, gateway tạm cho request không có client cert.
- Download endpoint trả báo cáo khi có `jobId` mà không xét quyền user.

### Yêu cầu

1. Vẽ **ít nhất sáu kênh** và đánh dấu đầu nào được xác thực bằng gì.
2. Chỉ ra **bảy vấn đề** về xác thực kênh, trust boundary và phân quyền trong mô tả.
3. Đề xuất identity riêng cho parser, grading, export, notification và đối tác.
4. Thiết kế kiểm tra chứng chỉ, CA, SAN/hostname, client policy và fail-secure cho Parser → Grading.
5. Giải thích tại sao mTLS của partner không tự cho phép ghi `score` cho mọi job.
6. Viết **hai positive tests, tám negative/fault tests** và các side effect cần đo.
7. Nêu chiến lược rotation và rủi ro còn lại khi một private key bị lộ.

### Hướng giải tham khảo

**Các vấn đề:** hop gateway → API plaintext; worker bỏ kiểm tra server; `X-Internal` bị giả; cert dùng chung; partner mTLS bị coi là quyền ghi mọi job; fallback bỏ client cert khi hết hạn; đường tải chỉ tin jobId. Ngoài ra cần kiểm tra quyền DB/queue, certificate lifecycle và các đường trực tiếp bypass.

**Thiết kế:** mọi hop nhạy cảm có kênh bảo vệ và xác thực peer; Parser → Grading yêu cầu server-authenticated TLS và client identity phù hợp; service authorization giới hạn method; Grading worker kiểm tra job/tenant/state theo nguồn có thẩm quyền; DB grants/NetworkPolicy giới hạn thêm. Browser tiếp tục dùng HTTPS và xác thực user/session ở tầng ứng dụng. Các workload khác nhau nhận identity và quyền riêng.

**Positive tests:** parser đúng identity gọi đúng method trong phạm vi; partner được giao job thực sự gửi kết quả hợp lệ và được xử lý.

**Negative/fault tests:** server SAN sai; CA không tin; client cert thiếu/hết hạn; notification worker gọi Grading API; header `X-Internal` giả; direct backend plaintext; partner đúng mTLS nhưng sai job/tenant; parser đổi ID để đọc tenant khác; PDP timeout; key bị thu hồi nhưng còn certificate trong cache.

**Side effects:** DB điểm, job state, event, object storage và URL tải không thay đổi trái phép trong mọi ca bị từ chối. **Residual risks:** key bị chiếm trong khoảng còn được chấp nhận, policy sai, config drift hoặc người có quyền hợp lệ lạm dụng chức năng.

## 35. Những ngộ nhận thường gặp

**“HTTPS là mã hóa nên không cần kiểm tra certificate.”** Không xác minh server khiến client có thể gửi dữ liệu đến endpoint giả mạo.

**“Chỉ cần chain có CA hợp lệ, hostname không quan trọng.”** Một cert cho tên khác không chứng minh danh tính server đang được yêu cầu.

**“mTLS nghĩa là có phân quyền.”** mTLS xác thực peer; service/business authorization vẫn cần action/resource/tenant.

**“Mạng nội bộ không có kẻ giả mạo.”** Một workload bị chiếm, cấu hình sai hoặc đường bypass có thể phát request nội bộ.

**“CA nội bộ ký certificate thì certificate nào cũng được gọi API.”** Phải kiểm tra identity, issuer/trust domain, usage và quyền cụ thể.

**“Gateway có mTLS nên backend có thể tin mọi header.”** Header có thể bị giả nếu không có hợp đồng nguồn và đường chuyển tiếp được bảo vệ.

**“Client cert chính là danh tính giảng viên.”** Workload identity và end-user identity là hai lớp khác nhau; không được gộp.

**“Client cert hết hạn thì cho qua tạm cho hệ thống khỏi lỗi.”** Fallback không xác thực phá vỡ boundary, thường nguy hiểm hơn outage được xử lý có kế hoạch.

**“Service mesh bật STRICT là toàn bộ hệ thống không có bypass.”** Cần test độ phủ traffic, label, port, gateway và quyền của ứng dụng.

**“Token ký hợp lệ có thể dùng ở mọi API.”** Audience/scope/issuer/expiry và quyền tài nguyên cần phù hợp.

**“CORS bảo vệ API khỏi mọi client trái phép.”** CORS là cơ chế của browser, không thay authentication/authorization.

**“Pin certificate là luôn tốt hơn.”** Pinning sai có thể gây outage và làm rotation phức tạp; chỉ áp dụng theo threat model.

**“Chứng chỉ còn hạn nghĩa là workload vẫn còn quyền.”** Quyền có thể bị thu hồi hoặc workload đã rời hệ thống trước `notAfter`.

**“Test thất bại kết nối là bằng chứng mTLS đã chặn.”** Có thể do DNS/firewall; phải có baseline và biết nơi từ chối.

**“Xác thực hai đầu một lần là đủ cho job bất đồng bộ.”** Quyền/job/tenant có thể thay đổi giữa tạo, xử lý và tải báo cáo.

## 36. Checklist review xác thực hai đầu của kênh

- [ ] Đã vẽ mọi hop có dữ liệu nhạy cảm, kể cả proxy, gateway, queue, DB và storage?
- [ ] Mỗi kênh có hai danh tính mong đợi và cơ chế xác thực tương ứng?
- [ ] Client xác minh server chain, SAN/hostname, thời hạn và mục đích phù hợp?
- [ ] Có trust anchor/issuer được phê duyệt, không “trust all” vì tiện?
- [ ] TLS library giữ bật certificate verification và hostname validation?
- [ ] Đã xác định nơi cần mTLS thực sự và nơi dùng user auth ở lớp ứng dụng?
- [ ] Server yêu cầu, kiểm tra client certificate đúng đối tượng khi policy cần?
- [ ] Workload identity được ánh xạ bằng SAN/trust domain có nguồn tin cậy?
- [ ] Certificate/credential không dùng chung tùy tiện giữa service có quyền khác nhau?
- [ ] mTLS peer có service authorization theo method/action/endpoint?
- [ ] End-user/job/resource/tenant vẫn được business PEP kiểm tra?
- [ ] Header danh tính ở gateway được bảo vệ, loại bỏ nguồn client tự khai?
- [ ] Backend không có direct path bỏ qua gateway/mesh mà vẫn cấp quyền?
- [ ] Có rà soát traffic không đi qua proxy, legacy port và fallback plaintext?
- [ ] Certificate/key được cấp đúng principal, lưu an toàn và có rotation/expiry monitoring?
- [ ] Có chính sách thu hồi key/identity khi lộ khóa hoặc workload bị xóa?
- [ ] TLS failure không được fallback `rejectUnauthorized=false`, admin token hoặc HTTP?
- [ ] Token/session user được xác minh issuer/audience/expiry và CSRF khi cần?
- [ ] CORS, mTLS và business authorization được phân biệt vai trò?
- [ ] Có giới hạn outbound destination/redirect để ngăn SSRF và gửi nhầm dữ liệu?
- [ ] DB, queue, object storage dùng transport auth và IAM/grants phù hợp?
- [ ] Positive baseline chứng minh identity đúng, action hợp lệ thực sự hoạt động?
- [ ] Negative tests bao gồm sai SAN, CA, expiry, thiếu client cert, principal không có quyền?
- [ ] Có test valid mTLS nhưng wrong-tenant job/unauthorized business action?
- [ ] Negative tests xác minh không có DB, queue, job hoặc storage side effect?
- [ ] Test chạy qua datapath triển khai thực, không chỉ mock policy hoặc localhost?
- [ ] Có kiểm tra vòng đời cert, rotation rehearsal và lỗi giữa hai thế hệ?
- [ ] Logs/traces không chứa private key, bearer token, cookie hoặc dữ liệu cá nhân không cần?
- [ ] Có owner, bằng chứng, cấu hình hiệu lực, trade-off và residual risks?
- [ ] Thay CA, trust domain, service, ingress, route hoặc policy có trigger review?

## 37. Điểm cần ghi nhớ

**Xác thực hai đầu của kênh** là bảo đảm mỗi bên giao tiếp đang tương tác với **đúng đối tượng được kỳ vọng**, qua một cơ chế có thể kiểm chứng. TLS giúp client xác thực server và bảo vệ kênh; mTLS có thể xác thực thêm client/workload ở tầng transport; session, token hoặc credential ứng dụng cũng có thể xác thực client trong những mô hình khác. Nhưng **xác thực không đồng nghĩa phân quyền**: một service có certificate hợp lệ không tự có quyền sửa bảng điểm, đọc mọi tenant hay xử lý job của đối tác khác. Thiết kế an toàn cần xác minh chain, SAN, issuer, thời hạn, bảo vệ private key, kiểm soát đường proxy/gateway, cấp workload identity hẹp, phân quyền đúng actor–action–resource–context và **từ chối an toàn** khi không xác minh được. Bằng chứng cuối cùng phải đến từ **kiểm thử trên đường kết nối thực**, bao gồm trường hợp **đúng certificate nhưng sai quyền**, chứ không chỉ từ nhãn “HTTPS/mTLS enabled” trên sơ đồ.
