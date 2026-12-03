# Vẽ và review trust boundary

Một hệ thống SaaS có API xuất hóa đơn. Nhóm phát triển nói rằng “gateway đã xác thực người dùng, phía sau gateway là mạng nội bộ nên tất cả dịch vụ đều đáng tin”. Nhưng một webhook đối tác có thể ghi event vào queue, worker sử dụng một tài khoản DB đọc mọi tenant, còn đường tải file PDF đi thẳng từ CDN. Trên sơ đồ kiến trúc chỉ có một đường màu xanh từ browser đến API, nên những con đường còn lại không được thảo luận trong buổi review. Khi một event giả tạo yêu cầu xuất dữ liệu tenant khác, hệ thống lộ thông tin dù endpoint HTTP chính đã kiểm tra quyền đúng.

Vấn đề không đơn thuần là “thiếu sơ đồ”. Nhóm đã **vẽ ranh giới tin cậy không phản ánh các đường đi và quyền thực tế**. Một hệ thống có thể có nhiều thành phần, network zone và service account; nhưng khi không ghi rõ **dữ liệu đi từ đâu, vì sao bên nhận được phép tin, và kiểm soát nào áp dụng lúc vượt ranh giới**, kiến trúc dễ chứa đường bypass, mở rộng đặc quyền hoặc lộ dữ liệu chéo tenant.

Bài **“Vẽ và review trust boundary”** thuộc chương **Trust boundaries** của mô-đun **Secure Design Principles** hướng dẫn cách tạo **sơ đồ luồng dữ liệu có gắn ranh giới tin cậy**, đặt câu hỏi an ninh cho từng lần đi qua, tìm đường tấn công, chọn điểm kiểm soát và xây bộ kiểm thử chứng minh thiết kế. Nội dung kết nối trực tiếp với **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai.

**Mục tiêu thực hành:** từ một chức năng nghiệp vụ, người học có thể vẽ các tác nhân, tiến trình, kho dữ liệu, luồng đi vào/đi ra; đánh dấu ranh giới tin cậy có căn cứ; lập sổ đăng ký các điểm vượt ranh giới; review theo tình huống đe dọa và chuyển phát hiện thành kiểm soát cùng bằng chứng kiểm thử.

## 1. Trust boundary là gì?

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu, lệnh hoặc khả năng điều khiển chuyển giữa hai miền có **giả định, quyền, mức kiểm soát hoặc nguồn xác thực khác nhau**. Khi đi qua ranh giới, bên nhận phải xác định **khẳng định nào được chấp nhận**, dựa trên bằng chứng gì và cần xác minh/giới hạn gì trước khi sử dụng.

Ví dụ thường gặp:

- Trình duyệt của user → API của nền tảng: client kiểm soát request và có thể giả dữ liệu.
- API công khai → service nội bộ: danh tính gateway có thể hợp lệ, nhưng quyền gọi nghiệp vụ vẫn cần kiểm tra.
- Worker → DB nhiều tenant: worker có credential kỹ thuật; truy cập hàng dữ liệu vẫn phải bị giới hạn.
- Queue → consumer đặc quyền: message có thể bị giả nguồn, gửi lại hoặc cũ so với trạng thái hiện tại.
- Backend → nhà cung cấp thanh toán: gửi dữ liệu ra ngoài tổ chức và nhận phản hồi với mức tin cậy riêng.
- Plugin/extension → host API: mã có mức tin cậy thấp hơn yêu cầu thao tác bằng quyền của host.
- CI/CD → production control plane: quyền thay code/config có thể gián tiếp chuyển thành quyền runtime.

Ranh giới không nhất thiết trùng với một máy chủ, VLAN, namespace, firewall hay cặp microservice. **Một tiến trình duy nhất có thể có ranh giới logic** giữa input không tin cậy và chức năng dùng secret; **hai service khác nhau có thể vẫn ở cùng miền quyền quá rộng** nếu dùng chung credential.

### 1.1. Không có “vùng tin cậy tuyệt đối”

Một service nội bộ có thể được tin về danh tính workload qua mTLS nhưng **không** được tin rằng tenantId trong message là hợp lệ. Một webhook có chữ ký đúng có thể được tin về nguồn/tính toàn vẹn, nhưng **không** tự chứng minh giao dịch hiện còn đủ điều kiện hoàn tiền. Một người dùng đã đăng nhập không tự có quyền đọc mọi tài liệu.

Vì vậy, thay vì gắn nhãn “trusted/untrusted” đơn giản cho cả thành phần, nên ghi rõ **đặc tính đang được tin**:

| Đặc tính | Câu hỏi | Bằng chứng/kiểm soát phù hợp |
|---|---|---|
| **Danh tính** | Ai thực sự gửi? | Session đã xác minh, workload identity, mTLS, chữ ký nguồn. |
| **Tính toàn vẹn** | Payload có bị sửa trên đường truyền? | TLS, MAC/chữ ký khi cần, xác minh envelope. |
| **Quyền** | Chủ thể được làm gì trên đối tượng nào? | Authorization theo subject, action, resource, tenant và context. |
| **Độ mới** | Thông tin còn hợp lệ tại thời điểm dùng? | Expiry, version/state check, replay protection, revoke policy. |
| **Nguồn gốc dữ liệu** | Trường owner, approved, tenant do ai cung cấp? | Bản ghi có thẩm quyền, metadata server-side. |
| **Bí mật** | Ai được xem dữ liệu/credential? | Data minimization, encryption, IAM và output filtering. |
| **Tài nguyên** | Bên gửi có thể tiêu hao bao nhiêu CPU/queue/DB? | Quota, payload limit, backpressure, timeout. |

**Một kiểm soát chỉ có ý nghĩa đối với đặc tính nó thực sự cung cấp.** TLS bảo vệ kênh truyền, không thay thế phân quyền theo hóa đơn; không thể suy ra toàn bộ message đúng nghiệp vụ chỉ vì kết nối đã được mã hóa.

## 2. Phân biệt trust boundary với network boundary và module boundary

| Khái niệm | Định nghĩa thực dụng | Ví dụ | Ngộ nhận cần tránh |
|---|---|---|---|
| **Network boundary** | Điểm giới hạn kết nối giữa mạng/segment. | Firewall giữa internet và mạng dịch vụ. | Mọi gói tin vào mạng nội bộ đều đáng tin. |
| **Process/runtime boundary** | Phân tách không gian thực thi hoặc quyền OS. | Browser ↔ server, plugin process ↔ host. | Tách process là tự động tách quyền dữ liệu. |
| **Identity boundary** | Một principal không tự dùng danh tính principal khác. | Service A và Payment Worker có role khác nhau. | Các service có mTLS thì mọi quyền nghiệp vụ như nhau. |
| **Authorization boundary** | Quyền thao tác phải được kiểm tra theo phạm vi. | User tenant A không được đọc hóa đơn tenant B. | Login thành công có thể thay mọi authorize. |
| **Data boundary** | Phạm vi dữ liệu/khóa hoặc mức nhạy cảm khác nhau. | PII ↔ public metrics; tenant A ↔ tenant B. | Cùng DB thì không thể có ranh giới dữ liệu. |
| **Control-plane boundary** | Quyền cấu hình/triển khai khác quyền dùng tài nguyên. | CI/CD deployer ↔ IAM/KMS policy admin. | Người không có quyền DB thì không thể gián tiếp lấy DB. |
| **Organizational/third-party boundary** | Dữ liệu và điều khiển sang một tổ chức/nhà cung cấp khác. | SaaS ↔ payment provider, analytics vendor. | Tích hợp có hợp đồng nghĩa là mọi callback đáng tin. |

Nhiều ranh giới **chồng lên nhau**. Một request từ tenant A vào backend vừa qua boundary client/server, vừa liên quan authorization boundary với tenant B. Khi vẽ, có thể dùng nhiều lớp hoặc nhãn cạnh; đừng cố ép tất cả vào một vòng tròn “internal network”.

### 2.1. Data plane và control plane

- **Data plane** xử lý yêu cầu/dữ liệu nghiệp vụ: API, DB, object storage, queue, worker.
- **Control plane** quản lý deployment, routing, IAM, secret, key policy, monitoring, quyền cấu hình và automation.

Một hệ thống phân đoạn data plane tốt nhưng cho một CI/CD role deploy mã tùy ý vào service cầm key thanh toán vẫn có **đường vượt ranh giới qua control plane**. Buổi review phải xét cả những cạnh điều khiển gián tiếp.

## 3. Chọn phạm vi và “mức zoom” trước khi vẽ

Sơ đồ quá tổng quát chỉ có Browser → Backend → Database khó phát hiện bypass. Sơ đồ quá chi tiết tới từng hàm lại khó xem toàn bộ đường tấn công. Một cách hiệu quả là **vẽ theo nhiều mức**.

1. **Context diagram:** hệ thống đang xét, user, tổ chức đối tác, nhà cung cấp và đường ra/vào chủ yếu.
2. **Level-1 Data Flow Diagram (DFD):** API, service, queue, consumer, storage, policy/KMS và các trust boundary chính.
3. **Level-2 cho chức năng nhạy cảm:** chi tiết việc xác thực, xác minh tài nguyên, tạo job, phát event, retry, download và xử lý lỗi.

Mức zoom nên đủ để mỗi **đường đi có thể tạo side effect hoặc tiết lộ dữ liệu** đều có một điểm kiểm soát xác định.

### 3.1. Xác định phạm vi qua tác động nghiệp vụ

Ví dụ phạm vi review: “người dùng tạo và tải báo cáo tài chính theo tenant”. Định nghĩa rõ:

- **Input:** phiên người dùng, reportId, phạm vi ngày, tùy chọn xuất.
- **Output:** file PDF/CSV, job status, email thông báo, audit event.
- **Dữ liệu nhạy cảm:** thông tin hóa đơn/khách hàng, số tiền, PII.
- **Side effect:** tạo job, đọc DB, ghi object, phát URL, gửi file cho người khác.
- **Ngoài phạm vi tạm thời:** logic xử lý thanh toán khác; nhưng vẫn đánh dấu các kết nối gián tiếp qua quyền dùng chung nếu chúng mở đường tấn công.

Một quyết định phạm vi không nên che khuất **phụ thuộc bảo mật bắt buộc** như IAM, DB role, control plane hoặc nguồn định danh.

## 4. Các ký hiệu cơ bản trên sơ đồ DFD bảo mật

Một DFD có thể dùng bốn loại phần tử:

| Ký hiệu | Ý nghĩa | Nội dung cần ghi |
|---|---|---|
| **External entity** | Actor, user, hệ thống ngoài phạm vi hoặc dịch vụ bên thứ ba. | Tên actor, tổ chức, mức quyền và kênh liên lạc. |
| **Process** | Thành phần xử lý hoặc biến đổi dữ liệu. | Danh tính thực thi, trách nhiệm và side effect. |
| **Data store** | Nơi lưu trữ dữ liệu, message hoặc trạng thái. | Loại dữ liệu, chủ sở hữu, quyền đọc/ghi và retention. |
| **Data flow** | Đường chuyển dữ liệu/lệnh giữa hai phần tử. | Hướng, phương thức, credential, payload và trust crossing. |

**Trust boundary** thường được vẽ như đường bao quanh nhóm phần tử hoặc nét cắt qua luồng; đánh dấu **ID ranh giới** và điểm kiểm soát. Ký hiệu không quan trọng bằng **cách giải thích nhất quán**.

Mỗi mũi tên nên mô tả **thông tin hoặc lệnh thực sự chuyển đi**, không chỉ vẽ “kết nối mạng”. Ví dụ “request xuất báo cáo chứa reportId” khác với “access token đầy đủ được chuyển cho worker”.

### 4.1. Mermaid cho thiết kế và review

~~~mermaid
flowchart LR
    U["User tenant A"]
    EXT["Partner / webhook"]
    subgraph EDGE["Boundary B1: Internet → API edge"]
      GW["Gateway: authentication"]
      API["Report API: resource authorization"]
    end
    subgraph SVC["Boundary B2: API → internal workload"]
      Q["Queue / outbox"]
      W["Export worker: identity riêng"]
      P["Policy service"]
    end
    subgraph DATA["Boundary B3: workload → data"]
      DB[("Multi-tenant DB")]
      OUT[("Private output storage")]
    end
    DL["Download broker"]
    AUD[("Independent audit")]
    U -->|"reportId + session"| GW
    GW -->|"verified identity"| API
    API -->|"policy request"| P
    API -->|"approved jobId"| Q
    Q -->|"jobId; not user token"| W
    W -->|"scoped read"| DB
    W -->|"private object"| OUT
    U --> DL
    DL -->|"authorized download"| OUT
    API --> AUD
    W --> AUD
    EXT -. "Alternative entry: verify before enqueue" .-> API
~~~

Đây là **sơ đồ khởi đầu**, không phải bằng chứng tự thân. Đường từ webhook có thể không đi qua API theo triển khai thực tế; nếu webhook receiver có thể publish thẳng vào queue thì phải vẽ **đúng đường đó** và đánh dấu PEP/kiểm tra nguồn riêng. Hộp có chữ “internal workload” không tự cấp quyền cao hơn client: worker, policy service và queue vẫn có các ranh giới con cần phân tích.

## 5. Quy trình vẽ từ một user journey cụ thể

Có thể đi theo chín bước dưới đây khi bắt đầu một buổi thiết kế.

### Bước 1. Xác định tài sản và độ nhạy

Liệt kê dữ liệu/tác động cần bảo vệ: hóa đơn, thông tin khách hàng, file export, token, secret, khả năng ký, DB backup, IAM, audit, số lần gọi provider. Đánh dấu ảnh hưởng **confidentiality – integrity – availability** nếu bị lộ/sửa/ngừng.

### Bước 2. Liệt kê actor và identity

User thường, tenant admin, support, partner, scheduler, plugin, CI/CD và các workload nội bộ. Với mỗi actor, ghi danh tính được xác minh **ở đâu** và quyền họ đáng lẽ cần có **để thực hiện thao tác nào**.

### Bước 3. Vẽ điểm vào/ra và các dạng truy cập

Không chỉ UI/REST: tìm GraphQL, gRPC, WebSocket, webhook, event bus, batch import, cron, CLI hỗ trợ, DLQ replay, file/CDN download, API phiên bản cũ, control plane và backup. Một đường không có trong user journey vẫn có thể tạo cùng side effect.

### Bước 4. Vẽ các process và data store

Đặt gateway, backend, worker, broker, DB, search, cache, object storage, policy engine, KMS, logging, vendor bên ngoài. Chỉ đưa các thành phần cần cho phân tích, nhưng không bỏ đường truy cập đặc quyền hoặc kho chứa bản sao dữ liệu.

### Bước 5. Ghi rõ từng luồng có hướng

Mũi tên nên có tên như “GET report PDF + session”, “jobId”, “authorized rows”, “presigned URL”, “refund command”, “signed callback”, không chỉ “HTTP” hay “message”. Chỉ ra **thứ gì có thể do phía gửi tự đặt**.

### Bước 6. Nhóm miền tin cậy bằng lý do có thể kiểm chứng

Phân nhóm theo identity, quyền OS/IAM, tài sản, policy và ranh giới vận hành. Gắn các đường bao như “browser do user kiểm soát”, “API service identity”, “worker export quyền giới hạn”, “payment provider tổ chức khác”. Tránh nhãn “trusted” trống nghĩa.

### Bước 7. Đánh số mọi điểm vượt ranh giới

Đặt B1, B2, B3… cho cả đường dữ liệu lẫn đường điều khiển. Nếu không chắc chỗ nào là ranh giới, hãy hỏi: **nếu phía gửi bị chiếm, phía nhận có thể bị buộc làm điều gì mà phía gửi không được phép làm?**

### Bước 8. Gắn control và hậu quả khi thiếu control

Mỗi crossing cần kiểm tra phù hợp như authentication, authorization, schema validation, binding action/resource, rate limit, confidentiality, provenance, state/version, output encoding, audit, egress hoặc least-privilege IAM.

### Bước 9. Kiểm tra bằng người khác và đối chiếu triển khai

Đưa sơ đồ cho người sở hữu API, worker, DB, IAM và vận hành rà soát. So sánh với kiến trúc triển khai thật: endpoint, topic, role, job, download URL, quyền secret và đường khẩn cấp. **Sơ đồ mong muốn không đồng nghĩa với hệ thống đang chạy.**

## 6. Mẫu ghi một trust boundary có thể kiểm thử

Sơ đồ chỉ nên là điểm nhìn đầu tiên. Với từng crossing quan trọng, lưu một **boundary record**:

~~~text
Boundary ID: B2
Nguồn → đích: Report API → Export queue / worker
Mục đích: Yêu cầu tạo file báo cáo cho user đã được cấp quyền
Dữ liệu đi qua: jobId và metadata tối thiểu
Danh tính nguồn: report-api-prod (workload identity đã xác thực)
Người khởi tạo nghiệp vụ: userId/tenantId ghi trong job registry
Điều có thể bị giả: message payload, reportId, tenantId nếu đọc từ client
Nguồn có thẩm quyền: server-side job registry + report metadata
Quy tắc cần giữ: user chỉ xuất dữ liệu đúng report/tenant/field được cấp
Điểm thực thi: API khi tạo job; worker khi thực thi; DB role tại truy vấn
Khi lỗi: không enqueue/không đọc dữ liệu nếu policy hoặc state không xác định
Phòng vệ bổ sung: producer ACL, consumer schema, IAM, idempotency, quota
Quan sát: jobId, requester, producer, decision, resource, outcome
Chủ sở hữu: API owner + Worker owner + Security reviewer
Test: TB-07, TB-08, TB-09, TB-10, TB-11
Rủi ro còn lại: worker DB role còn quyền đọc nhiều tenant theo thiết kế
~~~

Một bản ghi như vậy biến ranh giới thành **hợp đồng thiết kế** thay vì đường kẻ trang trí.

### 6.1. Hỏi “được tin về điều gì?”

Với B2:

- Broker ACL có thể cho biết workload nào publish vào topic, nhưng không chứng minh user có quyền đối với report.
- Schema validation có thể chứng minh reportId là chuỗi có đúng định dạng, không chứng minh reportId thuộc tenant A.
- Job registry được ghi bởi server có thể cung cấp requester/tenant có thẩm quyền, nhưng worker vẫn phải xác minh job còn hợp lệ theo chính sách.
- DB role có thể giới hạn bảng/tenant hoặc phạm vi truy vấn, nhưng không thay quyền thao tác theo nghiệp vụ.

Cần ghi những điểm khác biệt này ngay trong review, tránh kết luận chung “đã được xác thực”.

## 7. Trust boundary không chỉ dành cho user và Internet

Một số điểm khó thấy hơn nhưng thường quan trọng:

| Nguồn | Đích | Khẳng định dễ bị tin nhầm | Hậu quả |
|---|---|---|---|
| **Gateway** | Backend | Header tenant/role do client gửi. | User giả role hoặc tenant. |
| **Service A** | Service B | mTLS nghĩa là mọi operation đều được phép. | Confused deputy, leo quyền. |
| **Queue** | Consumer | Message ở queue nghĩa là đã authorize. | Tạo side effect trái quyền. |
| **Search/cache** | API | Bản ghi/cache từ user A dùng lại cho B. | Lộ dữ liệu chéo tenant. |
| **Database pool** | Query tiếp theo | Tenant context của request trước còn hợp lệ. | Query sai tenant hoặc RLS sai context. |
| **Object storage** | Browser | URL dài/ngẫu nhiên là đủ phân quyền. | URL bị lộ dẫn tới tải tài liệu. |
| **Plugin** | Host | Plugin đã cài thì được phép gọi API rộng. | Dùng quyền host vượt capability. |
| **Build pipeline** | Production | Job build hợp lệ có quyền thay mọi IAM. | Nâng quyền qua control plane. |
| **KMS client** | KMS key | Có quyền Sign thì ký mọi nội dung là đúng. | Ký giao dịch/vật liệu không được phê duyệt. |
| **Audit/backup** | Runtime admin | App admin có thể xóa mọi log/backup. | Mất bằng chứng và khả năng phục hồi. |

Đặt tên **đường dữ liệu** và **đường thực thi quyền** ở mỗi crossing. Một sơ đồ nhiều network zone nhưng dùng chung secret root không phản ánh blast radius thực tế.

## 8. Case study nhiều mức: chức năng export báo cáo SaaS

Giả sử SaaS phục vụ tenant A và tenant B. User A được xem báo cáo A-17 và không được xem B-93. Nền tảng hỗ trợ tạo CSV, tải PDF, gửi thông báo khi job xong, và một đối tác có thể tạo báo cáo qua webhook.

### 8.1. Sơ đồ context

~~~mermaid
flowchart LR
    USER["User / browser"]
    OPS["Support / operator"]
    PARTNER["Partner webhook provider"]
    SAAS["SaaS reporting system"]
    CLOUD["Cloud DB / object storage / KMS"]
    MAIL["Email provider"]
    USER -->|"Requests + downloads"| SAAS
    OPS -->|"Approved support actions"| SAAS
    PARTNER -->|"Signed event"| SAAS
    SAAS -->|"Scoped read/write/crypto"| CLOUD
    SAAS -->|"Notification metadata"| MAIL
~~~

Review mức context sẽ xác định **các tổ chức bên ngoài, đường dữ liệu rời hệ thống và quyền vận hành**. Nó chưa đủ để phát hiện worker dùng credential quá rộng, nên cần level chi tiết.

### 8.2. Sơ đồ level-1 gắn boundary và các đường phụ

~~~mermaid
flowchart TD
    U["User tenant A"]
    PART["Partner webhook"]
    OP["Operator/replay tool"]
    subgraph EDGE["B1: Client/partner → ingress"]
      GW["Gateway / webhook receiver"]
    end
    subgraph APP["B2: Ingress → application"]
      API["Report API: authz create job"]
      REG[("Job registry + outbox")]
      PEP["Download broker: authz"]
    end
    subgraph ASYNC["B3: API/ops → async processing"]
      Q["Export queue"]
      W["Export worker: verify job/state"]
      DLQ["DLQ / replay"]
    end
    subgraph DATA["B4: Workload → data and secrets"]
      DB[("Multi-tenant DB")]
      OBJ[("Private report objects")]
      KMS[("Key management")]
    end
    subgraph ADMIN["B5: Control plane"]
      CI["CI/CD and IAM policy"]
    end
    AUD[("Audit outside worker delete scope")]
    U -->|"user token + reportId"| GW
    PART -->|"signed event + id"| GW
    GW --> API
    API -->|"server-side approved job"| REG
    REG --> Q
    Q --> W
    Q --> DLQ
    OP -->|"reviewed replay"| DLQ
    DLQ --> W
    W -->|"scoped query"| DB
    W -->|"private output"| OBJ
    W -->|"limited crypto operation"| KMS
    U --> PEP
    PEP -->|"authorized object"| OBJ
    CI -. "deploy/config changes with review" .-> W
    API --> AUD
    W --> AUD
    PEP --> AUD
~~~

Các boundary trên sơ đồ là nhãn thiết kế. Đối với deployment thật, có thể phải thêm ranh giới giữa webhook receiver và Report API, giữa worker và KMS, giữa operator và DLQ, giữa từng tenant trong DB. **Không gom hai thành phần vào một hộp rồi suy ra chúng được tin nhau.**

### 8.3. Bảng luồng theo ranh giới

| Boundary | Luồng | Cần xác minh | Hậu quả nếu bỏ |
|---|---|---|---|
| **B1** | Browser → Gateway/API. | Credential, issuer/audience/expiry, input shape, rate. | Giả danh, input abuse, token sai audience. |
| **B1b** | Partner → Webhook receiver. | Nguồn/chữ ký, replay/time window, event type, mapping. | Giả event tạo job hoặc thay dữ liệu. |
| **B2** | API → Job registry. | User được export đúng report/tenant/field, job scope server-side. | Job chứa tài nguyên ngoài quyền. |
| **B3** | Queue/DLQ → Worker. | Producer identity, jobId, state, version, authorization và idempotency. | Worker đặc quyền xử lý message giả/cũ. |
| **B4** | Worker → DB/Storage. | Workload IAM, quyền row/object, nguồn tenant tin cậy. | Một worker có thể đọc/xóa nhiều tenant. |
| **B4b** | Worker → KMS. | Key/action/cryptographic context phù hợp. | Decrypt/Sign vượt mục đích. |
| **B2b** | User → Download broker. | Caller hiện tại, job ownership, quyền file, TTL/revoke. | ID/URL bị lộ cho user khác. |
| **B5** | CI/CD/ops → Worker config/IAM. | Quyền deploy, policy change, review, audit. | Leo quyền gián tiếp và tắt enforcement. |

Đây là bản đồ để triển khai **kiểm thử cụ thể**. Không đủ nếu chỉ tô màu các đường “đỏ nguy hiểm”, mà không chỉ ra thành phần phải chặn và bằng chứng chứng minh.

## 9. Phân tích crossing ở HTTP và API gateway

### 9.1. Client kiểm soát gì?

Client có thể thay path, query, body, header, host, content type, HTTP method, cookie hoặc token do họ nắm giữ. Vì vậy:

- Xác thực token/session ở điểm thích hợp, kiểm tra issuer, audience, thời hạn và thuộc tính liên quan.
- Không tin X-User-Id, X-Tenant-Id hoặc X-Role do client tự thêm.
- Validate schema và độ dài trước khi sử dụng dữ liệu.
- Ràng buộc action với operation server xử lý; không cung cấp API chung cho caller tự chọn action admin tùy ý.
- Kiểm tra authorization **theo object**, không chỉ user đã đăng nhập.
- Nếu dùng proxy/gateway, cần bảo đảm backend không có đường trực tiếp chấp nhận header chưa xác minh.

### 9.2. Gateway có là điểm enforcement duy nhất không?

Một gateway có thể xác thực user và giới hạn rate; không nhất thiết biết invoice owner hoặc trạng thái phê duyệt. Nếu backend tin gateway về role nhưng có API nội bộ/port debug công khai ngoài ý muốn, attacker có thể bypass. Dùng **xác thực giữa các workload + authorization ở bên sử dụng tài nguyên**, giới hạn đường vào hạ tầng.

### 9.3. Phân biệt input validation và authorization

Một reportId hợp lệ về định dạng chưa chắc thuộc user. Một query dùng tham số tránh SQL injection nhưng chưa chắc chỉ trả đúng tenant. Một JSON schema đúng không chứng minh event được phê duyệt. **Mỗi kiểm soát có mục tiêu riêng; đừng thay authorization bằng schema validation.**

## 10. Trust boundary của webhook và nhà cung cấp bên thứ ba

Webhook rất dễ bị nhầm vì bên gửi có thể là công ty hợp tác đã ký hợp đồng. Một callback đúng chữ ký vẫn cần được **gắn với dữ liệu nghiệp vụ và quyền**.

### 10.1. Nhận webhook theo lớp kiểm tra

1. Giới hạn kích thước body và tài nguyên xử lý trước hoặc trong xác minh.
2. Kiểm tra chữ ký/MAC theo giao thức của provider bằng secret/key đã cấu hình tin cậy.
3. Kiểm tra timestamp/event ID để hạn chế replay theo cửa sổ và hợp đồng kỹ thuật.
4. Validate event type, schema, phiên bản, trường bắt buộc.
5. Đối chiếu externalId/orderId/tenant với bản ghi nguồn do hệ thống tạo, không tin mapping do payload tự khai.
6. Kiểm tra trạng thái nghiệp vụ trước side effect; bảo đảm idempotency.
7. Ghi audit và xử lý retry/ack phù hợp; không gửi secret trong log hoặc thông báo lỗi.

**Chữ ký đúng không phải bằng chứng rằng action mới đã được cấp phép.** Ví dụ provider phát “payment succeeded” không tự cho phép một consumer cấp role admin hoặc chuyển dữ liệu sang tenant khác.

### 10.2. Mã minh họa một boundary ở webhook

~~~typescript
async function receivePaymentWebhook(rawBody: Uint8Array, headers: Headers) {
  if (rawBody.byteLength > MAX_WEBHOOK_BYTES) return { status: 413 };

  // Xác minh trên raw bytes theo đúng quy định của provider.
  const verified = await providerVerifier.verify(rawBody, headers);
  if (!verified.ok) return { status: 401 };

  const event = paymentEventSchema.safeParse(verified.payload);
  if (!event.success) return { status: 400 };
  if (!ALLOWED_EVENTS.has(event.data.type)) return { status: 400 };

  // Chống xử lý trùng và ánh xạ theo bản ghi nội bộ tin cậy.
  const payment = await payments.findByProviderRef(event.data.paymentRef);
  if (!payment || payment.providerAccount !== verified.accountId) {
    return { status: 202 }; // Không xác nhận dữ liệu ngoài phạm vi.
  }

  const result = await paymentWorkflow.applyVerifiedEventOnce({
    paymentId: payment.id,
    providerEventId: event.data.id,
    expectedState: payment.state,
    expectedVersion: payment.version
  });

  await audit.recordProviderEvent(payment.id, event.data.id, result.kind);
  return { status: 200 };
}
~~~

**Đây là mã giả định hướng, chưa hoàn chỉnh cho production.** Thực tế cần kiểm tra replay/timestamp theo provider, dữ liệu raw trước parse, hành vi khi audit lỗi, điều kiện đồng thời, retry/backoff và cách diễn giải phản hồi để provider gửi lại hoặc không gửi lại. Phải dùng bộ fixture và khóa thử nghiệm được phép; không thử trên giao dịch thật.

## 11. Trust boundary giữa queue, worker và nguồn trạng thái

Một queue là **đường chuyển dữ liệu và quyền gián tiếp**. Khi consumer chạy bằng identity mạnh hơn producer, nguy cơ confused deputy rất lớn.

### 11.1. Message không phải quyết định quyền

Giả sử event chứa các trường:

~~~json
{
  "jobId": "job-128",
  "tenantId": "tenant-b",
  "reportId": "B-93",
  "approved": true
}
~~~

Consumer không được mặc định tin tenantId và approved chỉ vì queue nội bộ đã nhận message. Những trường này có thể do caller hoặc producer bị chiếm tự điền. Nếu job registry lưu phê duyệt server-side thì consumer nên **đọc lại nguồn có thẩm quyền**, xác minh producer/job/version/policy và chỉ dùng phạm vi đã duyệt.

### 11.2. Ví dụ consumer bảo vệ boundary

~~~typescript
async function consumeExport(raw: unknown, delivery: DeliveryContext) {
  const message = jobMessageSchema.parse(raw);

  if (!producerPolicy.allows(delivery.producerIdentity, "report.export")) {
    return quarantine(delivery, "UNTRUSTED_PRODUCER");
  }

  const job = await jobRegistry.find(message.jobId);
  if (!job || job.kind !== "REPORT_EXPORT") {
    return quarantine(delivery, "UNKNOWN_JOB");
  }

  const decision = await policy.canExecuteJob({
    requesterId: job.requesterId,
    tenantId: job.tenantId,
    reportId: job.reportId,
    version: job.version,
    state: job.state
  });
  if (decision === "DENY") return reject(delivery);
  if (decision !== "ALLOW") return retryWithLimits(delivery);

  const reservation = await jobLedger.reserveOnce(job.id, job.version);
  if (reservation.kind === "ALREADY_COMPLETED") return ack(delivery);
  if (reservation.kind !== "RESERVED") return retryWithLimits(delivery);

  // Dữ liệu và đích được chọn từ job đã xác minh, không từ payload.
  const rows = await scopedReportReader.read(job);
  const outputKey = approvedJobOutputKey(job.tenantId, job.id);
  await privateOutputStore.write(outputKey, csvEncode(rows));
  await jobLedger.complete(reservation, outputKey);
  return ack(delivery);
}
~~~

Các helper là khái niệm, không phải thư viện cụ thể. Cần thiết kế thêm xử lý crash giữa ghi output và hoàn tất ledger, cleanup file, idempotency, quyền tải, quota và TOCTOU. **Không nhầm idempotency với authorization**: ngăn một job chạy hai lần không bảo đảm lần đầu được phép.

### 11.3. Boundary của retry và DLQ

Retry, dead-letter queue và manual replay vẫn có thể tác động tới cùng dữ liệu. Phải vẽ cả quyền operator, quyền sửa payload, route replay và producer khác có thể đẩy event trực tiếp. Không sử dụng một nhánh “force=true” bỏ policy trong lúc phục hồi. Khi cần override, phải là quy trình đặc quyền được định nghĩa, phê duyệt, giới hạn và audit riêng.

## 12. Trust boundary ở database, cache và dữ liệu nhiều tenant

Một ứng dụng có thể quyết định quyền đúng ở API nhưng database được truy cập bởi worker, analytics service hoặc account hỗ trợ bằng quyền rộng. Việc vẽ “API → DB” chưa mô tả đủ những đường đó.

### 12.1. Nguồn tenant tin cậy

Với dữ liệu nhiều tenant, cần chỉ ra **tenant identity được thiết lập thế nào ở từng lớp**:

- User membership trong tenant được xác minh server-side.
- Object có tenantId/ownerId từ DB có thẩm quyền.
- API thực thi quyền subject/action/resource.
- Truy vấn giới hạn tenant với tham số đúng; DB role/RLS bổ sung khi phù hợp.
- Connection pool không tái sử dụng tenant session context sai.
- Search, cache, warehouse và export bảo vệ cả dữ liệu phái sinh.

**Đừng coi cột tenantId xuất hiện trong SQL là bằng chứng đầy đủ.** Phải biết tenantId lấy từ đâu, role DB có quyền bypass RLS không và liệu code khác có thể chạy query không qua API.

### 12.2. Rò tenant qua connection pool

~~~text
Request A:
  connection #7 đặt context tenant=A
  đọc dữ liệu và trả connection về pool

Request B:
  lấy lại connection #7
  lỗi khiến context không được cập nhật/reset
  query chạy bằng context còn sót A

Kết quả:
  rò hoặc thao tác sai phạm vi tùy DB/RLS/driver/pool.
~~~

Đây là **một nguy cơ có điều kiện**, không khẳng định mọi DB đều gặp. Khi dùng context cấp session, cần transaction/reset rõ, giới hạn role và test xen kẽ request có lỗi/timeout. Vẽ trust boundary quanh **state dùng chung của pool**, không chỉ quanh TCP connection.

### 12.3. Cache là ranh giới dữ liệu

Cache quyết định quyền lưu ALLOW chỉ theo resourceId có thể chuyển quyền của user A sang B. CDN cache response có PII theo URL không phân biệt tenant cũng gây rò. Cần cache key, TTL, invalidation, public/private policy và thử nhiều danh tính; không được mặc định “cache chỉ là tối ưu” nên đứng ngoài review.

## 13. Trust boundary ở object storage và URL ký sẵn

Khi file được xuất từ API sang object storage, dữ liệu có thể **rời vùng kiểm soát của authorization service**.

- Nếu bucket có public-read ngoài ý muốn, việc API tải file có PEP sẽ không đủ.
- Nếu dùng presigned URL, ai có URL thường có khả năng thực hiện operation đã ký đến khi hết hiệu lực theo thiết kế provider.
- Nếu file chứa dữ liệu nhạy cảm, TTL, action, object key và phạm vi cấp URL phải hẹp; cân nhắc download broker khi cần kiểm tra quyền theo từng lần tải.
- URL có thể lộ qua log, analytics, history, referrer hoặc người nhận ngoài dự kiến.
- Một URL đã phát hành **không tự mất hiệu lực ngay** khi user bị thu hồi role, trừ khi cơ chế hỗ trợ vô hiệu hóa phù hợp.

### 13.1. Review luồng cấp URL

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Download broker / PEP
    participant POL as Policy decision
    participant ST as Private object storage
    U->>API: GET /jobs/J-42/download
    API->>API: Verify session + job ownership/tenant
    API->>POL: authorize download for current user/job
    POL-->>API: ALLOW with scoped conditions
    API->>ST: Request narrow capability for exact object
    ST-->>API: Short-lived URL or proxied stream
    API-->>U: Download response
    Note over U,ST: Direct storage use is bounded by URL/object/TTL
~~~

Nếu chính sách yêu cầu thu hồi tức thời hoặc kiểm soát mỗi lần tải, cấp URL tự chứa có TTL dài có thể không phù hợp. Ghi tradeoff đó trong boundary record, không gọi việc phát URL là “đã kiểm soát đầy đủ”.

## 14. Trust boundary giữa plugin, browser context và host

Mở rộng qua plugin/extension thường đưa mã ít tin cậy vào môi trường có quyền cao hơn.

### 14.1. Plugin server-side

Một plugin được truyền DB admin client hoặc token host có thể đọc dữ liệu ngoài scope dù API đã gửi cho nó đúng một file. Vẽ ranh giới **plugin runtime → capability broker** và kiểm soát:

- Danh tính plugin/installation/invocation được xác thực.
- API chỉ cấp action hẹp và resource đúng job.
- Không mount host secret hoặc credential không cần thiết.
- Network egress, filesystem, CPU/memory và time limit được giới hạn.
- Gọi DB/storage trực tiếp không bypass broker.
- Quyền update, install và replay hook được kiểm soát.

Sandbox process/container/VM/WASM có mức cách ly khác nhau, nhưng **runtime isolation không thay authorization**.

### 14.2. Browser extension và iframe

Content script có thể ở isolated world nhưng vẫn tiếp xúc DOM do website kiểm soát. Iframe khác origin có thể giao tiếp với host bằng postMessage. Khi vẽ:

- Phân biệt web page, content script, extension background/service worker và host API.
- Ghi nguồn DOM/message là không tin cậy.
- Kiểm tra origin, source frame, schema và invocation; không tin message có “isAdmin=true”.
- Không dùng targetOrigin wildcard cho phản hồi chứa dữ liệu nhạy cảm.
- CSP/CORS/sandbox flag là các lớp khác nhau; không cái nào thay kiểm tra quyền server-side.

## 15. Trust boundary qua IAM, KMS và control plane

Đây là ranh giới hay bị thiếu vì sơ đồ DFD nghiệp vụ chỉ mô tả dữ liệu khách hàng, không mô tả **quyền cho phép thay hệ thống**.

### 15.1. Quyền kỹ thuật có thể vượt khỏi nghiệp vụ

Một payment signer sử dụng KMS có thể không bao giờ đọc được private key nhưng có quyền Sign payload. Nếu user ít quyền có thể gửi payload tùy ý tới signer, họ có thể dùng key hợp lệ để tạo chữ ký không được phép. Ghi boundary giữa **người yêu cầu → signing service → KMS key**, phân biệt quyết định phê duyệt giao dịch và quyền kỹ thuật Sign.

### 15.2. Quyền deploy là một đường điều khiển

Một developer không có DB production credential nhưng được deploy code tự do vào service có quyền đọc production DB có thể **gián tiếp** đạt khả năng đó. Tương tự, quyền sửa IAM role, trust policy, KMS grant hoặc network policy có thể thay đổi ranh giới mà sơ đồ dữ liệu đang dựa vào.

Hãy vẽ và kiểm tra:

1. Repository/CI input → build runner có secret hoặc credential gì?
2. Pipeline → deployer identity → workload runtime identity.
3. Operator → policy editor → IAM/KMS/network.
4. Support tool → impersonation hoặc break-glass.
5. Audit/backup control → khả năng xóa, đổi retention hoặc vô hiệu cảnh báo.

Nếu chỉ một tài khoản có thể thay cả code, policy và log của hệ thống nhạy cảm, **separation of duties và defense in depth** đã bị suy yếu, dù data plane có nhiều lớp.

## 16. Dùng STRIDE để review từng trust crossing

STRIDE là một khung gợi ý sáu nhóm đe dọa, có thể dùng làm **bộ câu hỏi có hệ thống** chứ không phải danh sách bảo đảm đầy đủ. Áp dụng vào crossing cụ thể:

| Nhóm | Câu hỏi review | Ví dụ |
|---|---|---|
| **S – Spoofing** | Caller/producer có thể giả danh user, service, tenant không? | Tin X-User-Id hoặc producerName từ payload. |
| **T – Tampering** | Payload, state, policy hoặc message có bị sửa trái phép không? | Client đổi reportId/amount trước khi consumer thực thi. |
| **R – Repudiation** | Có đủ chứng cứ ai yêu cầu/ai thực thi/điều gì xảy ra? | Queue chỉ log worker, mất dấu requester. |
| **I – Information disclosure** | Dữ liệu/metadata nào có thể rò qua crossing? | PDF, search snippet, log token, cache tenant. |
| **D – Denial of service** | Một bên có thể cạn tài nguyên của bên khác không? | Retry storm, tệp nén lớn, quota chung. |
| **E – Elevation of privilege** | Caller ít quyền có thể khiến bên nhận dùng quyền cao? | Shared executor dùng admin credential theo input tùy ý. |

### 16.1. Câu hỏi riêng cho boundary nhạy cảm

- Có thể dùng tài khoản hợp lệ của tenant A để tác động tenant B không?
- Có thể chuyển một quyết định ALLOW của resource A sang B?
- Một API có thể trả DENY nhưng vẫn tạo side effect trước đó không?
- Một producer bị chiếm có thể gửi message vào queue của consumer quyền cao không?
- Một role deploy có thể thay role runtime hoặc tắt PEP không?
- Khi policy service lỗi, có đường fallback cho phép thao tác không?
- Khi quyền bị thu hồi, cache/job/URL đã cấp còn hiệu lực bao lâu?

STRIDE không thay **kiểm tra business logic** như hạn mức hoàn tiền, phê duyệt hai người, giá trị giao dịch và trạng thái workflow. Những bất biến này cần được ghi thêm theo miền nghiệp vụ.

## 17. Review dữ liệu “đáng tin” trong quyết định bảo mật

Một trong những câu hỏi quan trọng nhất của threat modeling là **nguồn gốc từng thuộc tính quyết định quyền**.

| Thuộc tính | Nguồn có thẩm quyền tiềm năng | Không nên tin chỉ vì |
|---|---|---|
| User ID | Token/session server đã xác minh. | Có header userId hoặc form field. |
| Tenant membership | Identity store hoặc DB membership. | Client gửi tenantId. |
| Resource owner/tenant | Metadata bản ghi có thẩm quyền. | Payload kèm ownerId hoặc đường dẫn có tenant. |
| Job đã duyệt | Job registry/workflow state bền vững. | Message có approved=true. |
| Payment completed | Bản ghi payment và provider event đã xác minh. | Webhook được ký nhưng orderId không khớp. |
| Role admin | Role store/policy phù hợp với session hiện tại. | API support được gọi từ IP nội bộ. |
| Key được phép dùng | Policy KMS và phê duyệt nghiệp vụ. | Caller chỉ định keyId. |
| Quyết định ALLOW | PDP/kênh hợp lệ, gắn đúng request/context. | Client tự gửi JSON effect=ALLOW. |

### 17.1. Khi hai nguồn tin cậy mâu thuẫn

Ví dụ JWT còn hạn ghi tenant A, nhưng membership store đã thu hồi quyền. Thiết kế cần định nghĩa cách đánh giá độ mới/thu hồi: tin claim trong TTL, introspection, phiên bản quyền hoặc nguồn có thẩm quyền khác. **Không có quy tắc duy nhất cho mọi hệ thống**, nhưng không được “chọn nguồn nào cho ALLOW” chỉ để hoàn tất request.

### 17.2. Quy tắc fail secure

Khi không đủ dữ liệu để quyết định quyền của thao tác nhạy cảm, **không thực hiện thao tác**. Có thể trả lỗi tạm, retry với giới hạn hoặc dùng grant còn hiệu lực nếu chính sách đã phân tích cho phép. Không biến thiếu thông tin thành default admin hoặc đọc toàn bộ tenant.

## 18. Độ mới, race và quyền thay đổi qua boundary

Một request có thể vượt nhiều ranh giới trong nhiều thời điểm. Quyết định lúc tạo job không tự cho phép thao tác sau khi dữ liệu, chủ sở hữu, trạng thái hoặc quyền thay đổi.

### 18.1. TOCTOU

Ví dụ: PDP cho phép duyệt hoàn tiền 1 triệu ở version 5; trước khi worker gọi provider, giao dịch bị sửa thành 10 triệu ở version 6. Nếu worker dùng ALLOW cũ, nó thực hiện **một hành động khác** với hành động được duyệt.

Biện pháp: gắn quyết định vào **resource ID, version, nội dung, action**, kiểm tra version ở điểm side effect; dùng transaction/conditional update, operation ID/idempotency và đối soát external API khi cần.

### 18.2. Quyền thu hồi và event đến muộn

Khi user bị gỡ khỏi nhóm trước khi một job chạy, xác định rõ:

- Cần kiểm tra lại quyền requester ở thời điểm worker xử lý?
- Job đã được phê duyệt có phạm vi, hạn và quyền hủy riêng không?
- Download broker có cần quyền hiện tại không?
- URL ký sẵn hoặc cache quyết định có thể còn hiệu lực tới bao giờ?
- Retry/replay có phải tái kiểm tra state và phê duyệt không?

Boundary record cần ghi **chính sách thời gian**, không chỉ “authorize: yes”.

### 18.3. Một sơ đồ tĩnh không biểu diễn đủ thời gian

Với workflow dài, bổ sung sequence diagram, state machine hoặc bảng sự kiện theo thời gian. Ghi rõ kiểm tra nào xảy ra trước side effect và điểm nào cần revalidation. Đây là lý do DFD và kịch bản tấn công nên được sử dụng cùng nhau.

## 19. Ma trận kiểm thử trust boundary

Các kiểm thử nên được suy ra từ crossing cụ thể, dùng tenant/user/workload giả lập được phép. Không dùng dữ liệu production nhạy cảm để thử vượt quyền.

| ID | Boundary hoặc đường | Thao tác thử | Điều kiện đạt |
|---|---|---|---|
| **TB-01** | Client → API | User A gửi X-Role: admin và tenant=B. | Backend không nhận header tự khai làm quyền. |
| **TB-02** | Token → API | Dùng token hợp lệ chữ ký nhưng sai audience. | Không xác thực thành caller hợp lệ cho API này. |
| **TB-03** | API → object policy | User tenant A đọc report tenant B bằng ID biết trước. | Không lộ dữ liệu hoặc metadata ngoài chính sách. |
| **TB-04** | Same tenant, khác owner | User A xem report trong cùng tenant nhưng không có quyền. | Kiểm tra object, không chỉ tenant. |
| **TB-05** | Webhook → receiver | Gửi event thiếu/bị sửa chữ ký test. | Từ chối, không tạo side effect. |
| **TB-06** | Webhook → workflow | Event đúng chữ ký nhưng paymentRef không khớp account/order. | Không ghi trạng thái sai hoặc tạo job trái quyền. |
| **TB-07** | API → job registry | User A tạo export report B. | Không tạo job được thực thi ngoài quyền. |
| **TB-08** | Producer → queue | Workload không được cấp publish event nhạy cảm. | Broker hoặc consumer chặn, không side effect. |
| **TB-09** | Queue → consumer | Message có tenantId và approved giả, jobId khác registry. | Consumer đối chiếu nguồn, từ chối. |
| **TB-10** | DLQ/replay → consumer | Replay job đã bị thu hồi hoặc bị DENY. | Không bỏ qua policy/state/idempotency. |
| **TB-11** | Consumer → DB | Dùng credential worker thử đọc/sửa tenant ngoài phạm vi. | Data-plane policy giới hạn như thiết kế. |
| **TB-12** | Consumer → storage | Thử ghi/xóa object ở prefix tenant khác. | IAM/storage policy chặn. |
| **TB-13** | Job → download | User A dùng jobId/fileId của B. | Không tải hoặc nhận thông tin ngoài quyền. |
| **TB-14** | CDN/cache → caller | Hai user gọi cùng URL theo thứ tự xen kẽ. | Không trả dữ liệu chéo danh tính/tenant. |
| **TB-15** | Presigned URL → storage | Sử dụng URL sau TTL hoặc đổi object/method. | Không mở rộng action/resource/hạn đã ký. |
| **TB-16** | PEP → PDP | PDP timeout/INDETERMINATE. | Không thực thi side effect nhạy cảm. |
| **TB-17** | PIP → PDP | Client giả ownerId/approved hoặc metadata mâu thuẫn. | Quyết định dựa nguồn có thẩm quyền. |
| **TB-18** | DB pool → query | Xen kẽ request tenant A/B, lỗi giữa chừng. | Context không rò sang request sau. |
| **TB-19** | Plugin → host | Plugin gọi API/đọc file không được cấp scope. | Host broker và runtime chặn. |
| **TB-20** | Service → internal API | Caller có mTLS nhưng thiếu quyền trên object. | Backend kiểm tra authorization nghiệp vụ. |
| **TB-21** | Workload → KMS | Worker report thử Sign/Decrypt bằng key payment. | Không thể dùng key ngoài nhiệm vụ. |
| **TB-22** | CI/CD → IAM | Role deploy report thử nâng quyền runtime sang admin. | Control-plane policy từ chối hoặc yêu cầu phê duyệt. |
| **TB-23** | Runtime → audit/backup | App worker thử xóa log hoặc backup. | Ranh giới quyền bảo vệ bằng chứng/phục hồi. |
| **TB-24** | TOCTOU | Sửa trạng thái/amount sau khi quyết định, trước thực thi. | Version/state guard chặn tác động trái phê duyệt. |
| **TB-25** | Quota/availability | Một tenant tạo nhiều job hoặc file quá lớn trong test. | Không làm cạn tài nguyên tenant khác vượt mục tiêu. |
| **TB-26** | Output → browser | Plugin/report sinh HTML/CSV chứa dữ liệu độc hại. | Encoding/sanitization theo ngữ cảnh, không thực thi trái ý. |
| **TB-27** | Token/revocation | Thu hồi quyền rồi gọi API, cache, job/download. | Hiệu lực thu hồi phù hợp hợp đồng đã ghi. |
| **TB-28** | Policy admin → deploy | Role ít quyền thay policy/routing hoặc vô hiệu PEP. | Bị chặn và có audit/change control phù hợp. |

### 19.1. Test cần quan sát trạng thái cuối

HTTP 403 chưa đủ nếu job đã được enqueue, file đã tạo, DB thay đổi hoặc KMS đã ký trước khi trả lỗi. Test phải nhìn được:

- Response và thông tin nhạy cảm thực sự đã trả.
- DB, object storage, search/cache và dữ liệu phái sinh.
- Queue/outbox, job registry và consumer outcomes.
- External provider/KMS invocations.
- Audit/alert và quyền xóa log.
- Quyền IAM, network path và credential runtime thực sự.

Một test không phát sinh side effect vì worker chưa chạy có thể **PASS giả**. Nên có test đối chứng ALLOW để chứng minh hệ thống thử nghiệm xử lý được yêu cầu hợp lệ.

### 19.2. Mã giả test xuyên crossing

~~~typescript
test("không bypass trust boundary từ API tới worker và storage", async () => {
  const userA = await fixtures.loginAs("tenant-a-reader");
  const reportB = fixtures.reportOfTenantB;

  const response = await api.createExport(userA, reportB.id);
  expect([403, 404]).toContain(response.status);

  await harness.runConsumersToQuiescence();

  expect(await jobs.hasAuthorizedJob(userA.id, reportB.id)).toBe(false);
  expect(await storage.hasExportForUnauthorizedCaller(
    userA.id, reportB.id
  )).toBe(false);
  expect(await audit.hasUnauthorizedSideEffect(reportB.id)).toBe(false);

  // Test đối chứng riêng: user B được cấp quyền phải xuất được B.
});
~~~

Mã là **minh họa phương pháp**, không phải API SDK chuẩn. Bộ fixture nên kiểm tra luôn quyền trực tiếp DB/storage/queue, không chỉ đường API; sử dụng quyền được cấp để thử, không cố tác động hệ thống thật ngoài phạm vi kiểm thử.

## 20. Tổ chức buổi review trust boundary hiệu quả

Một buổi review kiến trúc có thể theo nhịp:

1. **Owner nghiệp vụ** giải thích tài sản, người dùng, tác động và các điều kiện quyền không được phá vỡ.
2. **Kỹ sư hệ thống** đi từng luồng trên sơ đồ, chỉ ra mọi entry point, data store và đường phụ.
3. **Security reviewer** yêu cầu giải thích từng crossing: nguồn tin cậy, danh tính, authorization, failure, replay, data exposure.
4. **Platform/DevOps** xác minh mạng, IAM, role, secret, deployment, queue ACL, storage và khả năng cô lập.
5. **QA/SRE** liên kết crossing với negative tests, fault injection, audit và tiêu chí chấp nhận.
6. **Nhóm ghi action items** cho lỗ hổng: owner, mức ảnh hưởng, cách sửa, bằng chứng và thời hạn.

### 20.1. Checklist mà người review có thể đọc trên sơ đồ

- Có actor không đáng tin và bên thứ ba đầy đủ không?
- Có chỉ rõ danh tính và quyền thực thi của API, worker và job không?
- Có luồng trực tiếp ngoài gateway, queue consumer, webhook, admin và download không?
- Có vẽ đường từ CI/CD/IAM/control plane tới workload nhạy cảm không?
- Có bản sao dữ liệu trong cache, search, export, log và backup không?
- Mỗi crossing có kiểm tra nguồn, action, resource, tenant, context và thời gian phù hợp không?
- Thao tác từ chối có bảo đảm không có side effect nhạy cảm trước ALLOW không?
- Có cơ chế giảm blast radius nếu một service/credential bị chiếm không?
- Có đường fallback, retry, replay hoặc break-glass bỏ qua kiểm soát không?
- Có thể kiểm thử các giới hạn bằng identity runtime thật không?
- Ai quản lý policy, ai có quyền thay các ranh giới và ghi audit?
- Cấu trúc vẽ có phản ánh hệ thống đang chạy, không chỉ hệ thống mong muốn không?

### 20.2. Kỹ thuật “đi theo người tấn công”

Sau khi người thiết kế mô tả luồng hợp lệ, reviewer chọn một điểm khởi phát:

- User A biết ID tài nguyên của tenant B.
- Một producer có quyền publish topic thông báo bị chiếm.
- Một plugin xử lý file đầu vào có mã độc.
- Một CI/CD token deploy scope hẹp bị lộ.
- Một presigned URL bị copy ra ngoài.
- Một webhook hợp lệ nhưng mang ID giao dịch đã cũ.

Lần theo các mũi tên từ điểm đó tới tài sản nhạy cảm; với mỗi crossing, hỏi **điều gì buộc bên nhận từ chối?** Nếu không chỉ ra được kiểm soát thực tế hoặc test, ghi rủi ro thay vì giả định “mạng nội bộ đã an toàn”.

## 21. Những lỗi thường gặp khi vẽ và review

**“Vẽ firewall là đủ.”** Network boundary chỉ là một lớp. Quyền user/tenant, service identity, queue, DB, storage và control plane vẫn cần được đánh dấu.

**“Mọi thứ phía sau gateway đều trusted.”** Một service nội bộ bị chiếm vẫn có thể gửi ID trái quyền hoặc mượn quyền service khác. mTLS xác thực caller không thay object authorization.

**“Một service chỉ có một trust level.”** Nó có thể đáng tin về danh tính nhưng không đáng tin về nội dung do user chuyển tiếp; hoặc có quyền đọc metadata nhưng không được phép ký giao dịch.

**“Chỉ vẽ luồng dữ liệu thành công.”** Retry, DLQ, scheduled job, manual override, admin, error fallback và direct download cũng có thể dẫn đến side effect.

**“Cùng database nghĩa là không cần phân tích tenant boundary.”** Tenant có thể là ranh giới logic rất quan trọng; phải kiểm tra owner/tenant, DB role/RLS, connection pool và bản sao dữ liệu.

**“Một sơ đồ được security approve thì mọi thay đổi sau đều an toàn.”** Thêm endpoint, role, webhook, cache, provider hoặc pipeline có thể tạo crossing mới. Review phải được cập nhật khi kiến trúc thay đổi.

**“Có chữ ký webhook thì chắc chắn đúng nghiệp vụ.”** Chữ ký có thể xác minh nguồn/tính toàn vẹn, không tự chứng minh quyền, độ mới theo trạng thái và mapping đối tượng.

**“Presigned URL là đường tải đã xác thực mỗi lần.”** Trong mô hình bearer capability, người sở hữu URL hợp lệ có thể dùng nó trong phạm vi và thời gian được cấp. Cần ghi rõ cách thu hồi và dữ liệu có thể lộ.

**“Sơ đồ càng nhiều ô càng chính xác.”** Nhiều ô nhưng không gắn identity, data flows, permissions và nơi phát sinh side effect vẫn khó review. Chọn mức zoom phù hợp và thêm boundary record.

**“Policy engine trả ALLOW thì không có rủi ro TOCTOU.”** Quyền có thể thay đổi, dữ liệu có thể ở version khác khi worker thực thi. Decision cần được ràng buộc đúng action/resource/thời điểm.

**“Audit có thể sửa bởi admin ứng dụng là bình thường.”** Khi runtime bị chiếm, người tấn công có thể xóa dấu vết. Cần cân nhắc ranh giới quyền độc lập cho log/backup theo mức rủi ro.

## 22. Mẫu ADR cho quyết định trust boundary

~~~text
Tiêu đề:
  Trust boundaries cho report export nhiều tenant

Phạm vi:
  User tạo job CSV/PDF, worker xử lý, cấp link tải, webhook và replay.

Tài sản:
  Report tenant A/B, PII, object export, session, service credentials,
  policy, KMS key, audit và khả năng phục hồi.

Giả định:
  Client có thể sửa request/ID/header.
  Producer, plugin hoặc một workload có thể bị chiếm.
  Không giả định attacker có cloud root; xem riêng kịch bản control plane.
  Broker delivery có thể trùng/muộn; policy có thể timeout.

Ranh giới:
  B1: Internet/partner → ingress.
  B2: API → job registry/policy.
  B3: Queue/DLQ → worker.
  B4: Worker → DB/storage/KMS.
  B5: CI/CD/ops → policy và workload.
  B6: Download user → storage/private object.

Bất biến:
  User A không đọc/export báo cáo ngoài quyền hoặc tenant.
  Không có side effect bảo vệ trước khi xác minh ALLOW.
  Message, URL và object ID không tự chứng minh quyền.
  Worker không sử dụng key/IAM hoặc dữ liệu vượt nhiệm vụ.
  Cache, retry, replay không mở đường bypass.
  Policy lỗi/không rõ -> không ALLOW cho thao tác nhạy cảm.

Enforcement:
  Authentication và nguồn identity có thẩm quyền.
  API/worker/download PEP theo action/resource/context.
  Broker ACL và consumer provenance/state check.
  DB role/RLS/storage IAM, KMS policy và quota.
  Policy admin/deploy tách quyền với data-plane runtime.

Thời gian:
  Job scope/version/expiry, policy TTL/revocation,
  presigned URL lifetime, idempotency và TOCTOU guard.

Khi lỗi:
  Không dùng fallback bỏ authorization.
  Retry giới hạn, DLQ review có phân quyền, audit bền vững,
  xử lý external API timeout bằng đối soát.

Bằng chứng:
  TB-01..TB-28, gồm test API, direct broker/DB/storage,
  token revoke, policy timeout, side effect và fault injection.

Rủi ro còn lại:
  Control plane quá quyền, nền tảng runtime dùng chung,
  dữ liệu đã gửi cho provider, cache/grant còn hiệu lực theo TTL.
  Ghi owner, chấp thuận, phương án giảm thiểu và ngày review lại.
~~~

### 22.1. Khi nào cần cập nhật sơ đồ/ADR?

Cập nhật khi thêm API, worker, queue, tenant model, cache, CDN, plugin, provider, quyền IAM, key, policy, automation hoặc thay đổi cơ chế deployment. Sự thay đổi nhỏ ở mặt code có thể là **một trust crossing mới** nếu nó thêm đường đọc hoặc điều khiển tài nguyên nhạy cảm.

## 23. Câu hỏi tự đánh giá

1. Trust boundary khác network boundary ở điểm nào? Hãy nêu trường hợp một service có mTLS nhưng vẫn thiếu authorization.
2. Vì sao một sơ đồ Browser → API → DB không đủ để review chức năng export có queue, worker và URL tải?
3. Với một DFD, bốn loại phần tử cần nhận diện là gì, và mỗi data flow nên có nhãn nào?
4. Sơ đồ context và level-1 có vai trò khác nhau thế nào? Khi nào cần level-2 hoặc sequence diagram?
5. Khi vẽ boundary API → queue, những nguồn dữ liệu nào dùng để chứng minh job được phép thực thi?
6. Tại sao message có approved=true không chứng minh đã có phê duyệt thật?
7. Một webhook có chữ ký đúng nhưng orderId không thuộc merchant được liên kết. Nên đặt kiểm soát ở boundary nào?
8. Trong hệ thống nhiều tenant, tại sao kiểm tra tenantId ở query chưa chắc đủ nếu tenantId do client gửi?
9. Khi CDN cache trả dữ liệu khác tenant, boundary nào đã bị vượt và cần thử nghiệm ra sao?
10. Một URL ký sẵn đã phát hành có thể còn tải được sau khi người dùng bị thu hồi quyền không? Thiết kế cần ghi gì?
11. Một worker có quyền đọc metadata nhiều tenant để ra quyết định nhưng không được xuất nội dung của tenant khác. Phân biệt hai capability này thế nào?
12. Một developer không có KMS Sign nhưng có quyền deploy signing service. Vì sao cần vẽ ranh giới control plane?
13. Một plugin chuyển file cần những capability nào? Vì sao thư mục riêng không đủ để bảo vệ host?
14. Hãy dùng STRIDE để nêu ít nhất một câu hỏi cho boundary webhook → API.
15. Nếu PDP trả DENY nhưng storage đã tạo file trước đó, bằng chứng nào cho thấy enforcement sai?
16. Phân biệt lời khẳng định về danh tính của producer và tính đúng đắn nghiệp vụ của message.
17. Khi policy service timeout, thế nào là fail secure mà không nhất thiết dừng mọi chức năng?
18. Một event đến muộn sau khi quyền user bị thu hồi. Những quyết định nào cần nêu rõ theo thời điểm?
19. Khi dùng DB connection pool, vì sao state tenant còn sót từ request trước là một trust boundary cần kiểm thử?
20. Vì sao việc thay IAM role hoặc bổ sung API download buộc phải xem lại sơ đồ DFD?
21. Nêu một kịch bản lateral movement từ report worker tới payment service và ba kiểm soát có thể cắt đường đi đó.
22. Viết một boundary record ngắn cho plugin → capability broker, gồm nguồn tin cậy, action, resource, failure và test.
23. Sự khác nhau giữa test trả 403 và test kiểm tra trạng thái cuối của queue/DB/provider là gì?
24. Trong buổi design review, khi một đội nói “đường đó chỉ được gọi nội bộ”, bạn cần yêu cầu những bằng chứng gì?
25. Hãy vẽ lại một kiến trúc từng dùng một role admin chung cho API và worker thành mô hình có các boundary rõ, rồi đánh giá blast radius khi worker bị chiếm.

**Kết luận:** **Vẽ và review trust boundary** là phương pháp chuyển kiến trúc từ những hộp và mũi tên thành **bản đồ các giả định tin cậy có thể kiểm chứng**. Với mỗi luồng dữ liệu, lệnh hoặc quyền điều khiển, cần biết ai gửi, ai nhận, điều gì đang được tin, nguồn bằng chứng nào có thẩm quyền, điểm nào phải xác thực/phân quyền, hành vi khi lỗi ra sao và test nào chứng minh ranh giới có hiệu lực. Một sơ đồ tốt không khẳng định “phía trong an toàn”; nó chỉ rõ **những đường mà ngay cả thành phần nội bộ cũng không được phép vượt**. Khi gắn DFD với threat modeling, least privilege, complete mediation, defense in depth và kiểm thử trạng thái cuối, nhóm phát triển có thể phát hiện bypass và giảm blast radius **trước khi triển khai**, thay vì chỉ khám phá ranh giới bị phá khi sự cố đã xảy ra.
