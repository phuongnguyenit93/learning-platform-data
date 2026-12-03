# Non-repudiation ở mức phù hợp: xây bằng chứng đáng tin cho hành động quan trọng

## 1. Bài toán: “Tôi không thực hiện giao dịch đó”

Một hệ thống SaaS quản lý tài chính cho nhiều doanh nghiệp cho phép nhân viên tạo yêu cầu thanh toán và quản lý phê duyệt. Sau khi hệ thống chuyển 500 triệu đồng, một quản lý phản ánh: **“Tôi chưa bao giờ phê duyệt giao dịch này.”**

Ứng dụng có một dòng log:

~~~text
2026-12-03 10:15:25 | admin@example.test | approve | payment-1042
~~~

Log này **chưa đủ** để kết luận quản lý đã tự mình phê duyệt. Nó có thể được tạo bởi một tài khoản dùng chung, một phiên đăng nhập bị chiếm, một script vận hành, lỗi mapping hoặc người có quyền sửa log. Quan trọng hơn, log không thể hiện **người ấy đã thấy nội dung gì**: có thể lúc bấm nút số tiền là 5 triệu, nhưng đến lúc thực thi đã đổi thành 500 triệu.

**Non-repudiation** (khả năng chống chối bỏ) là mục tiêu bảo mật hướng tới việc tạo và giữ **bằng chứng đủ đáng tin** để một chủ thể không thể dễ dàng phủ nhận một hành động, thông điệp hoặc sự chấp thuận đã được gắn với họ. Trong thực tế, bằng chứng có thể làm cho lời phủ nhận **không có cơ sở hợp lý**, nhưng **không tự bảo đảm chứng minh tuyệt đối ai đã hành động** hay kết luận pháp lý trong mọi tình huống.

Điều quan trọng nằm ở cụm **“ở mức phù hợp”**: không phải mỗi lượt xem trang hay bấm nút đều cần chữ ký số cá nhân và quy trình chứng cứ chuyên sâu. Mức bảo đảm cần tương xứng với:

- **Hậu quả:** giá trị tiền, ảnh hưởng tới quyền, độ nhạy cảm dữ liệu, khả năng phục hồi.
- **Khả năng tranh chấp:** ai có lợi ích trong việc phủ nhận, khi nào và vì sao?
- **Mô hình đe dọa:** chia sẻ tài khoản, chiếm phiên, insider, log tampering, key compromise.
- **Điều kiện vận hành:** trải nghiệm người dùng, độ trễ, chi phí lưu giữ và khôi phục.
- **Yêu cầu tổ chức/pháp lý:** loại chứng cứ và thời hạn lưu theo bối cảnh đã được xác định bởi bộ phận có trách nhiệm.

Bài thuộc chương **Accountability** của module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Phạm vi module: vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail securely**, nhận diện trust boundary, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication, authorization, accountability, auditability, integrity và non-repudiation**.
2. Xây threat model cho **tranh chấp hành động hoặc chấp thuận**, nêu rõ điều chứng cứ thực sự chứng minh và không chứng minh.
3. Lựa chọn mức bảo đảm tương xứng: **audit thông thường, audit chống sửa đổi, transaction confirmation, chữ ký số có xác minh**.
4. Thiết kế bằng chứng gồm **actor, intent, resource, content version, transaction ID, result, thời gian, khóa/danh tính và chuỗi xử lý**.
5. Phân biệt **HMAC/shared secret, chữ ký bất đối xứng, service signature, user signature, mTLS** và giới hạn của từng loại.
6. Bảo vệ **log, khóa, timestamp, chuỗi lưu giữ chứng cứ, privacy và retention** trước sai sót và insider abuse.
7. Kiểm thử các tình huống **giả mạo, thay nội dung sau phê duyệt, replay, sửa log, thu hồi quyền, lỗi audit và tranh chấp**.

## 2. Khái niệm và giới hạn: không đánh đồng các thuộc tính bảo mật

### 2.1. Sáu câu hỏi khác nhau

| Thuộc tính | Câu hỏi chính | Ví dụ bằng chứng | Không tự bảo đảm |
|---|---|---|---|
| **Authentication** | Đang giao tiếp với danh tính/tài khoản nào? | Session, MFA, client certificate | Người thật đã hiểu/chấp thuận nội dung |
| **Authorization** | Danh tính đó được làm gì trên tài nguyên nào? | Policy decision theo actor/action/resource | Hành động đã được thực hiện thật |
| **Integrity** | Nội dung có bị thay đổi không được phép? | AEAD tag, hash/chữ ký, version constraint | Ai thực sự tạo nội dung |
| **Accountability** | Có thể quy trách nhiệm về hành động tới chủ thể/quy trình nào? | Audit actor–action–resource–result | Chứng cứ đủ mạnh trước tranh chấp độc lập |
| **Auditability** | Có thể tái dựng và kiểm tra chuỗi sự kiện? | Event log, trace, immutable archive | Log đúng, đầy đủ hay không bị người quản trị giả |
| **Non-repudiation** | Có bằng chứng phù hợp để phản bác một lời phủ nhận? | Transaction-bound confirmation, chữ ký và hồ sơ chứng cứ | Kết luận pháp lý tuyệt đối hoặc chứng minh người đang cầm thiết bị là ai |

**Một hệ thống có authentication tốt chưa chắc có non-repudiation tốt.** Việc người dùng đăng nhập bằng MFA lúc 09:00 không tự chứng minh họ phê duyệt chính giao dịch 500 triệu lúc 10:15.

### 2.2. Những loại phủ nhận cần mô hình hóa

- **Phủ nhận nguồn gốc:** “Tôi không phát lệnh/message này.”
- **Phủ nhận chấp thuận:** “Tôi không đồng ý với số tiền/người nhận/phiên bản này.”
- **Phủ nhận đã nhận:** “Tôi không nhận thông báo/bàn giao đó.”
- **Phủ nhận đã thực hiện:** “Service của tôi không thực hiện mutation này.”
- **Phủ nhận thời điểm:** “Tôi không làm trước hạn hoặc sau khi bị thu hồi quyền.”

Đây là những yêu cầu chứng cứ **khác nhau**. Một HTTP `200 OK` từ server chỉ cho thấy một phản hồi đã được quan sát, **không mặc định chứng minh người nhận đã đọc và hiểu nội dung**. Một email delivery receipt cũng không tự chứng minh con người đã mở hoặc chấp thuận.

### 2.3. “Chống chối bỏ” không có nghĩa con người không bao giờ có thể phủ nhận

Một người có thể phủ nhận bất kỳ việc gì. Câu hỏi kỹ thuật là **độ tin cậy, tính độc lập và khả năng kiểm tra của bằng chứng**, không phải cấm phát biểu phủ nhận. Cũng có những khả năng hợp lý cần điều tra:

- Thiết bị hoặc khóa bị đánh cắp.
- Tài khoản dùng chung, trợ lý/đại diện được ủy quyền.
- Phishing hoặc session hijack.
- UI hiển thị nội dung khác nội dung được ký.
- Nhà cung cấp hoặc quản trị hệ thống giả/làm mất audit.
- Thời gian máy chủ không chính xác.
- Lỗi xác thực chủ thể hoặc quy trình khôi phục tài khoản.

Không đưa ra tuyên bố “không thể chối bỏ về mặt pháp lý” chỉ vì hệ thống sử dụng hash, HMAC, khóa KMS hoặc log append-only.

## 3. Threat model cho bằng chứng hành động

Để xác định mức độ phù hợp, hãy bắt đầu bằng một **tranh chấp cụ thể**, không bắt đầu bằng câu hỏi “nên dùng RSA hay Ed25519?”.

### 3.1. Ai kiểm soát những thành phần nào?

| Tác nhân | Khả năng giả định | Điều cần bảo vệ |
|---|---|---|
| User hợp lệ | Có thể bấm nút, tạo request và sau đó phủ nhận | Ý định, nội dung chấp thuận, thời điểm |
| Kẻ chiếm tài khoản/phiên | Có thể gọi API như user ở một mức nào đó | Ràng buộc xác thực mới với giao dịch cụ thể |
| Admin ứng dụng | Có thể sửa DB hoặc cấu hình hệ thống | Tách quyền tạo hành động khỏi quyền sửa chứng cứ |
| Admin log/storage | Có thể xóa, sửa hoặc giấu log nếu cấp quyền rộng | Integrity, completeness và independent storage |
| Workload/worker bị chiếm | Có thể phát event hoặc sử dụng service credential | Producer identity, scope, job authority |
| Đối tác bên ngoài | Có thể phủ nhận request/response hoặc cung cấp log khác | Chữ ký/protocol receipts và đối chiếu hai phía |
| Nhà quản trị khóa | Có thể cấp, thu hồi hoặc dùng khóa tùy policy | Key governance, audit và separation of duties |
| Người điều tra | Cần thu và kiểm chứng chứng cứ nhiều tháng sau | Chain of custody, retention, reproducible verification |

### 3.2. Tài sản cần bảo vệ

**Tài sản nghiệp vụ** có thể là payment intent, quyết định duyệt, thay đổi role, công bố dữ liệu, thay cấu hình hạ tầng, ký hợp đồng, phát hành phần mềm hoặc yêu cầu xóa dữ liệu.

**Tài sản chứng cứ** gồm:

- Bản chụp/snapshot của nội dung thực sự được xem và phê duyệt.
- Danh tính và mức bảo đảm của người/hệ thống thực hiện.
- Thông tin xác thực/ủy quyền liên quan tại thời điểm hành động.
- Event ID, transaction ID, revision, kết quả đã commit và chain-of-events.
- Chữ ký, khóa công khai, certificate/attestation và metadata xác minh.
- Timestamp, nguồn thời gian, chính sách retention và hồ sơ kiểm soát truy cập.
- Dữ liệu phục vụ truy xuất và kiểm chứng lại về sau.

Không phải mọi event cần lưu tất cả các trường trên. **Giảm dữ liệu và bằng chứng vừa đủ** là phần của security design.

### 3.3. Attack tree minh họa

~~~mermaid
flowchart TD
    GOAL["Làm một hành động trái phép trông như được phê duyệt"] --> A["Giả danh actor"]
    GOAL --> B["Đổi nội dung sau confirm"]
    GOAL --> C["Sửa hoặc xóa chứng cứ"]
    GOAL --> D["Lợi dụng replay và thời điểm"]
    GOAL --> E["Lạm dụng người đại diện/worker"]
    A --> A1["Account/Session takeover"]
    A --> A2["Shared credentials"]
    B --> B1["Approve v7, execute v8"]
    B --> B2["UI khác nội dung được ký"]
    C --> C1["DB admin sửa audit"]
    C --> C2["Key admin giả service signature"]
    D --> D1["Copy chữ ký cũ sang intent mới"]
    D --> D2["Stale job sau revoke"]
    E --> E1["Queue tự khai actor/tenant"]
~~~

Một biện pháp như MFA chỉ hạn chế một số nhánh của cây. Cần **defense in depth** tương xứng với hậu quả của action.

## 4. Chọn mức non-repudiation theo rủi ro

Không có một thang mức độ được áp dụng thống nhất cho mọi ngành. Bảng dưới đây là **khung thiết kế minh họa**, để thảo luận yêu cầu trước triển khai.

| Mức minh họa | Hành động thường gặp | Control tối thiểu cần xem xét | Điều có thể lập luận |
|---|---|---|---|
| **A — Audit cơ bản** | Xem dashboard, sửa preference ít rủi ro | Authn, authz, structured audit, request ID, retention ngắn theo policy | Hệ thống ghi nhận account/session đã thực hiện thao tác |
| **B — Audit có integrity** | Sửa cấu hình nhóm, import dữ liệu hạn chế | Tamper-evident log, phiên bản trước/sau, actor–action–resource–result, clock policy | Có chuỗi chứng cứ nội bộ được bảo vệ tốt hơn |
| **C — Xác nhận giao dịch mạnh** | Cấp quyền nhạy cảm, xuất nhiều PII, phê duyệt khoản chi lớn | Step-up auth, nội dung được trình bày rõ, transaction binding, approval snapshot, SoD, independent audit | Có bằng chứng mạnh hơn về ý định cụ thể và kết quả đã commit |
| **D — Chữ ký/chứng cứ bảo đảm cao** | Hợp đồng hoặc giao dịch có yêu cầu chứng cứ độc lập cao | Chữ ký bất đối xứng do chủ thể kiểm soát theo mô hình, định danh/PKI, trusted time khi cần, long-term validation, custody | Một verifier độc lập có thể kiểm chữ ký và hồ sơ theo trust model đã định |

### 4.1. Không tự động chọn mức D cho mọi sự kiện

Nếu một hệ thống áp dụng chữ ký số cá nhân cho mỗi thao tác thay đổi một checkbox, tác động có thể là:

- UX phức tạp, nhiều lần xác thực không tạo thêm giá trị.
- Tăng quản lý khóa/certificate và rủi ro mất khóa.
- Lưu quá nhiều thông tin nhạy cảm.
- Khó migrate và phục hồi khi khóa hết hạn.
- User fatigue, dẫn tới việc người dùng phê duyệt mà không đọc nội dung.

**Mục tiêu là bằng chứng phù hợp với quyết định cần bảo vệ**, không phải tối đa hóa số lượng chữ ký.

### 4.2. Ma trận quyết định theo rủi ro

Một tổ chức có thể cân nhắc các tiêu chí:

| Tiêu chí | Thấp | Cao |
|---|---|---|
| Mức ảnh hưởng tài chính | Thay preference | Chuyển khoản lớn hoặc cấp quyền rút tiền |
| Tác động dữ liệu | Sửa nhãn riêng | Export hồ sơ khách hàng hàng loạt |
| Tính đảo ngược | Có thể hoàn tác đơn giản | Chuyển tiền/tiết lộ dữ liệu ra ngoài khó đảo ngược |
| Khả năng tranh chấp | Ít bất đồng | Phê duyệt nội bộ, hợp đồng, giao dịch đối tác |
| Năng lực attacker | Người dùng thông thường | Insider có quyền DB/log/KMS |
| Thời gian cần chứng cứ | Vài ngày | Nhiều năm theo nghĩa vụ được xác định |
| Khả năng xác minh độc lập | Chỉ nội bộ | Cần tổ chức hoặc bên thứ ba đánh giá |

Từ đó chọn control theo **risk acceptance và yêu cầu được phê duyệt**, không gán mức mạnh nhất một cách máy móc.

### 4.3. Một bảng mapping theo chức năng

| Chức năng | Mức tham khảo | Lý do và ngoại lệ |
|---|---|---|
| Thay theme ứng dụng | A | Ảnh hưởng thấp; structured audit có thể đủ |
| Sửa cấu hình SMTP gửi email | B hoặc C | Có thể gây exfiltration, tùy quyền và người nhận |
| Cấp role tenant admin | C | Ảnh hưởng quyền rộng, cần approval/step-up và audit |
| Phê duyệt thanh toán lớn | C hoặc D | Content/amount binding và tranh chấp cao |
| Ký hợp đồng điện tử | Theo yêu cầu riêng, có thể D | Điều kiện pháp lý và nhận dạng cần được đánh giá cụ thể |
| Deploy production | B/C | Provenance artifact, người phê duyệt, môi trường, diff |
| Tạo bản nháp wiki | A/B | Tùy nhạy cảm và khả năng đảo ngược |

**Không dùng bảng này như xác nhận tuân thủ luật hoặc quy định trong một quốc gia cụ thể.** Yêu cầu pháp lý và hiệu lực chữ ký phải được kiểm tra trong bối cảnh triển khai.

## 5. Chuỗi chứng cứ: ai, làm gì, với nội dung nào và kết quả ra sao?

Một event chứng cứ có ý nghĩa nên phân biệt **request được gửi**, **quyết định cho phép**, **hành động đã commit** và **side effect bên ngoài**.

### 5.1. Những thành phần cốt lõi

| Thành phần | Vai trò | Lưu ý |
|---|---|---|
| `event_id` | Định danh sự kiện | Dùng chống nhầm/trùng, không tự chứng minh quyền |
| `transaction_id` / `operation_id` | Liên kết request–approval–execution | Gắn chặt với một intent, không chia sẻ giữa các intent khác |
| `actor_id` | Danh tính account/workload được hệ thống nhận diện | Không phải tự khai từ body/header không tin cậy |
| `authentication_context` | Mức xác thực, phương thức, thời điểm gần nhất | Không cần lưu bí mật/codes hoặc raw MFA token |
| `authorization_context` | Action, resource, scope và policy/version | Policy decision phải dựa trên nguồn có thẩm quyền |
| `intent_snapshot_ref/digest` | Nội dung cụ thể được chấp thuận | Chuẩn hóa đúng và ràng buộc với UX/hiển thị |
| `resource_version` | Revision tại lúc quyết định/commit | Giảm TOCTOU và approval stale |
| `result` | DENIED, COMMITTED, FAILED, PARTIAL... | Không đánh đồng “đã bấm” với “đã thực thi” |
| `occurred_at/recorded_at` | Dấu thời gian sự kiện và lúc ghi | Clock provenance và sai số cần được hiểu |
| `service_identity` | Workload ghi/thi hành | Khác với người dùng ủy quyền hành động |
| `evidence_integrity` | Bảo vệ chống sửa đổi | Hash chain, chữ ký, WORM theo threat model |
| `tenant_scope` | Phạm vi tổ chức/khách hàng | Không cho event A nhận danh tính/đối tượng của B |

Không nên ghi password, access token, private key, OTP, raw session cookie hoặc toàn bộ payload PII chỉ để “bằng chứng đầy đủ”.

### 5.2. Tách các sự kiện trong lifecycle

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Application API
    participant ID as Identity/Policy
    participant DB as Transaction DB
    participant AUD as Audit writer
    participant ARCH as Protected evidence store
    U->>API: Xem chi tiết giao dịch v12
    API->>ID: Authn/authz context
    ID-->>API: Quyền được xác định
    U->>API: Confirm intent-bound approval(v12)
    API->>DB: Conditional commit + outbox
    DB-->>API: Committed revision + operation ID
    API->>AUD: Record accepted/committed evidence
    AUD->>ARCH: Append protected record
    API-->>U: Result + receipt reference
~~~

**Quan trọng:** sơ đồ mô tả trách nhiệm, không mặc định việc gửi audit sau commit là nguyên tử với DB. Thiết kế thực cần **transactional outbox hoặc cơ chế durable audit tương đương** để tránh tình trạng business commit thành công nhưng audit event mất do crash/network failure.

### 5.3. Event “attempted” khác “committed”

~~~json
{
  "event_type": "role.grant.attempted.v1",
  "operation_id": "op-A108",
  "actor_ref": "tenant-A/user-17",
  "resource_ref": "tenant-A/user-42",
  "requested_role": "admin",
  "decision": "DENIED",
  "reason_code": "MISSING_APPROVER"
}
~~~

Event trên chỉ chứng minh theo trust model rằng **hệ thống ghi nhận một lần thử**; nó không chứng minh role đã được cấp. Một event `role.grant.committed.v1` phải có bằng chứng mutation đã commit tại nguồn dữ liệu có thẩm quyền. Nếu có external side effect, cần một event riêng cho kết quả provider đã xác minh.

### 5.4. Bằng chứng không nên phụ thuộc vào dữ liệu đã bị sửa

Nếu audit chỉ lưu `document_id=17` rồi sau đó người dùng thay nội dung tài liệu, reviewer sẽ không biết **phiên bản nào được duyệt**. Có thể cần giữ:

- **Immutable snapshot** theo phân quyền/retention.
- **Digest của canonical representation** cộng reference tới bản gốc được bảo vệ.
- Revision và schema/canonicalization version.
- Metadata hành động: actor, approver, tenant, policy và result.

Chỉ lưu hash mà không còn nội dung nguồn/khả năng xác minh lại có thể làm bằng chứng **khó dùng trong tranh chấp**; retention phải đủ cho mục tiêu đã đặt ra.

## 6. Ràng buộc ý định và nội dung được trình bày: WYSIWYS

Trong những thao tác rủi ro cao, một vấn đề cốt lõi là **“What You See Is What You Sign” (WYSIWYS)** — nội dung người dùng nhìn thấy và xác nhận phải tương ứng với nội dung mà hệ thống ghi nhận, ký và thực thi.

### 6.1. Tranh chấp do TOCTOU giữa preview và execute

~~~text
T0  Client xem transfer v9:
    recipient=ACME, amount=10.000.000 VND.

T1  Người dùng xác nhận trên màn hình.

T2  Attacker hoặc một luồng khác sửa transfer thành v10:
    recipient=ATTACKER, amount=100.000.000 VND.

T3  Worker thực thi dựa trên ID hiện hành, không kiểm phiên bản.

T4  Audit ghi "user approved transfer" nhưng không thể chứng minh
    việc phê duyệt gắn với giá trị thực thi.
~~~

Để xử lý:

1. Tạo **transaction intent** chứa người nhận, số tiền, đơn vị, phí, ngày hiệu lực và những trường ảnh hưởng quyết định.
2. Dựng giao diện confirmation từ snapshot/representation **mà server xác định có thẩm quyền**.
3. Ràng buộc xác nhận với `intent_id` + `intent_version/digest` + actor + action + expiry.
4. Step-up authentication hoặc digital signature trên **đúng nội dung/canonical digest**, theo mức rủi ro.
5. Commit/execute chỉ nếu snapshot đã xác nhận **vẫn còn đúng và hợp lệ**.
6. Ghi bằng chứng phiên bản và kết quả đã commit.

### 6.2. Nội dung được nhìn thấy không phải luôn bằng JSON request thô

Hai JSON object có thể tương đương về ngữ nghĩa nhưng khác thứ tự key, whitespace, Unicode escaping; một biểu diễn tiền tệ có thể phụ thuộc locale hoặc tỷ giá. Vì vậy cần mô hình hóa **representation/canonicalization**:

- Tập trường có ý nghĩa cố định theo schema version.
- Kiểu số rõ ràng, ví dụ `amount_minor` là integer và `currency` là mã tiền tệ theo hợp đồng.
- Normalization chuỗi/Unicode có quy tắc nhất quán.
- Thời gian ở dạng UTC/offset có semantics rõ, timezone hiển thị được mô tả.
- Không bỏ qua phí, tài khoản nhận, điều kiện hoặc trường lồng có ảnh hưởng.
- Phiên bản template hiển thị và cách map từ domain intent tới UI.

**Hash JSON.stringify một object tùy ý không tự là ký nội dung người dùng đã nhìn thấy.** Verifier phải biết canonicalization scheme nào đã được dùng và có khả năng tái tạo đúng bytes.

### 6.3. Challenge theo giao dịch

Một cơ chế xác nhận mạnh có thể đưa challenge ràng buộc:

~~~text
challenge_id
  actor / device binding
  operation_id
  tenant + resource + action
  canonical_intent_digest
  expires_at
  random challenge nonce
~~~

Challenge phải **khó đoán khi cần, chỉ dùng trong scope/hạn cho phép, không thể sao chép sang giao dịch khác** và được kiểm tra tại thời điểm commit. Một mã OTP chung được nhập sau khi user xem màn hình không mặc định chứng minh OTP đã được dùng cho **đúng amount/recipient**, trừ khi protocol bind cụ thể.

### 6.4. Biết có chữ ký chưa chắc biết ai bấm nút

Ngay cả khi khóa ký thuộc tài khoản người dùng, chữ ký có thể được tạo từ:

- Thiết bị bị nhiễm phần mềm độc hại.
- Khóa lưu trong service có quyền ký thay.
- Quá trình ủy quyền ký hợp lệ.
- Khôi phục tài khoản không đủ kiểm soát.

Vì vậy **key custody, enrollment, signer authentication và intent presentation** phải đi cùng cryptographic verification.

## 7. Audit log: nền tảng accountability nhưng không mặc định là non-repudiation mạnh

Log là dữ liệu mô tả hành vi hệ thống; chất lượng log phụ thuộc **nguồn sự kiện, tính đầy đủ, khả năng sửa và chuỗi lưu giữ**.

### 7.1. Anti-pattern: log tự khai và không có kết quả commit

~~~python
# KHÔNG AN TOÀN về giá trị chứng cứ.
def grant_role_bad(request):
    logger.info("approved_by=%s", request.json["approved_by"])
    database.grant_role(request.json["target"], request.json["role"])
~~~

Các lỗi:

- `approved_by` tự khai từ client, không phải từ identity có thẩm quyền.
- Không ghi principal thực, action, tenant, policy hoặc operation ID.
- Không có precondition hoặc xác minh kết quả đã commit.
- Một developer/admin có thể sửa hoặc xóa dòng log trong cùng hệ thống.
- Không liên kết nội dung được duyệt với sự kiện grant.

### 7.2. Structured audit cho sự kiện đã commit

~~~json
{
  "schema_version": 2,
  "event_id": "evt-7bd0",
  "operation_id": "op-176",
  "event_type": "member.role_granted.v2",
  "actor_ref": "tenant-A/user-17",
  "actor_type": "human",
  "tenant_ref": "tenant-A",
  "resource_ref": "tenant-A/user-42",
  "action": "member:grant_role",
  "requested_change": {
    "role": "editor"
  },
  "resource_version_before": 8,
  "resource_version_after": 9,
  "authorization_decision": "ALLOW",
  "result": "COMMITTED",
  "server_recorded_at": "2026-12-03T03:15:25Z",
  "source_service": "member-service"
}
~~~

Đây là **schema minh họa**, không phải cấu trúc chuẩn được hệ thống nào mặc định hỗ trợ. Những trường định danh này có thể chứa dữ liệu cá nhân; phải phân quyền audit và quản lý retention. Nếu event chỉ được ghi **sau DB commit** mà không có outbox/durable linkage, có thể vẫn mất event khi process crash.

### 7.3. Audit completeness là vấn đề riêng

Một log có hash chain chỉ chứng minh tương đối rằng những event **có mặt trong chain** không dễ bị sửa mà không bị phát hiện. Nó **không tự chứng minh mọi sự kiện đáng lẽ phải ghi đều được đưa vào chain**.

Ví dụ service có thể bị chiếm và **không gọi audit logger** khi thực hiện một mutation. Cần:

- Ràng buộc audit intent/event với domain commit khi có thể.
- Kiểm kê mọi đường mutation, kể cả batch, import, admin và worker.
- Detection cho gaps, lag, sequence discontinuity và reconciliation.
- So sánh đối chiếu DB transaction, outbox, provider receipt và audit.
- Chính sách khi pipeline audit không khả dụng.

### 7.4. Không log mọi thứ để “khỏi thiếu chứng cứ”

Ghi raw request body, password, access token, MFA code hoặc full payment details có thể biến hệ thống audit thành **kho thông tin nhạy cảm lớn** và làm tăng attack surface.

Lựa chọn phù hợp là **evidence schema có chủ đích**: giữ các trường đủ kiểm chứng action, với snapshot/digest/reference được bảo vệ và retention chính xác.

## 8. Bằng chứng có integrity: hash, hash chain, WORM và chữ ký

Mỗi cơ chế hỗ trợ một mức bảo vệ khác nhau và có **trust assumptions** riêng.

| Cơ chế | Lợi ích | Giới hạn |
|---|---|---|
| **Cryptographic hash** | Phát hiện khác biệt bytes khi có digest tin cậy để đối chiếu | Ai có quyền sửa cả file lẫn hash có thể tính lại hash |
| **HMAC** | Kiểm tra tính toàn vẹn/xác thực bên biết shared key | Cả hai bên có key đều có thể tạo MAC, không có non-repudiation độc lập giữa họ |
| **Hash chain** | Ràng buộc thứ tự/bất biến tương đối giữa các bản ghi | Người kiểm soát toàn chain có thể tính lại nếu không có checkpoint độc lập |
| **Merkle tree/root** | Chứng minh một bản ghi thuộc một tập có root tin cậy | Root phải được bảo vệ/publish/anchor đúng |
| **Chữ ký bất đối xứng** | Verifier với public key kiểm chữ ký do private key tạo | Phải tin key ownership/custody và policy ký |
| **WORM/immutable storage** | Hạn chế sửa/xóa trong retention window theo cấu hình | Admin/control plane và điều kiện platform vẫn cần review |
| **External timestamp/anchor** | Tạo điểm kiểm chứng thời điểm hoặc trạng thái ở miền độc lập | Phải đánh giá trust service, semantics và retention |
| **Independent audit pipeline** | Giảm quyền một service tự sửa chứng cứ của chính nó | Vẫn phải bảo vệ ingestion và tính đầy đủ |

### 8.1. Hash chain minh họa

~~~text
Event_1 -> h1 = H(domain || seq_1 || canonical(Event_1) || h0)
Event_2 -> h2 = H(domain || seq_2 || canonical(Event_2) || h1)
Event_3 -> h3 = H(domain || seq_3 || canonical(Event_3) || h2)

Periodic checkpoint:
  (stream_id, last_sequence=3, root=h3, time)
  -> signed / stored in independently controlled evidence store
~~~

Ở đây `H` là hash mật mã phù hợp; `domain` giúp tránh dùng nhầm cùng digest cho loại dữ liệu khác, `seq` phải có semantics chặt. Không tự đưa một ví dụ vào production mà bỏ canonical encoding, recovery sau mất event, concurrency ordering, chống branch/fork và checkpoint rotation.

### 8.2. Hash chain chưa chắc chống người quản trị đủ quyền

Nếu admin có thể xóa cả event 3 và checkpoint, rồi ghi lại chain từ event 2, verifier không còn nguồn độc lập để biết dữ liệu đã bị viết lại. Vì thế có thể cần **checkpoint ký và lưu ở boundary khác**, immutable retention, replication độc lập hoặc công bố root vào hệ thống xác minh được.

### 8.3. WORM không tự bảo đảm nội dung đầu vào đúng

Ghi một event giả vào immutable store giúp bảo vệ event giả khỏi bị sửa — **không biến nó thành bằng chứng sự thật**. Cần xác minh source identity, mapping request-to-commit và policy trước khi ghi; WORM giải quyết phần **sửa/xóa sau ghi**.

### 8.4. Cân nhắc lỗi và khôi phục chain

- Event bị gửi trùng hoặc đến sai thứ tự phải có sequence policy.
- Checkpoint/stream rotation phải giữ link tới epoch trước.
- Nếu một node crash sau commit nhưng trước khi append audit, phải có reconciliation.
- Truy cập checkpoint/root phải được phân quyền.
- Dữ liệu cũ cần verifier có đủ schema, canonicalization và thuật toán đã dùng.
- Không công bố log chứa PII chỉ để tạo bằng chứng; có thể công bố root/checkpoint khi phù hợp.

## 9. Chữ ký số, HMAC, service identity và định danh con người

### 9.1. Chữ ký bất đối xứng chứng minh điều gì?

Với scheme chữ ký được sử dụng đúng, một verifier có thể kiểm tra rằng **một private key tương ứng với public key đã tạo chữ ký hợp lệ cho thông điệp bytes cụ thể**, trong giới hạn giả định về tính an toàn và quản lý khóa.

Điều đó **không tự chứng minh**:

- Private key chỉ một người có thể sử dụng.
- Người sử dụng khóa nhìn thấy đúng nội dung.
- Người đó còn quyền ký hành động trong tổ chức.
- Khóa chưa bị đánh cắp tại thời điểm ký.
- Chữ ký có một hiệu lực pháp lý cụ thể.
- Hệ thống đã commit kết quả nghiệp vụ.

### 9.2. HMAC/shared secret khác chữ ký số

Giả sử server A và server B biết cùng một secret `K`. B nhận payload cùng `HMAC_K(payload)`; B có thể kiểm chứng payload đến từ **một bên có K**, nhưng **B cũng có thể tạo MAC như vậy**. Khi A và B tranh chấp, MAC **không tự phân định nguồn gốc độc lập**.

HMAC vẫn hữu ích cho **webhook authentication, integrity và replay control**, nhưng không nên giới thiệu nó như bằng chứng non-repudiation mạnh giữa các bên cùng giữ khóa.

### 9.3. Service signature khác user signature

Một backend dùng KMS sign mỗi audit record có thể tạo **bằng chứng rằng dịch vụ có key đã ký record**. Nếu service ký:

~~~text
actor = user-17
action = approve invoice
~~~

chữ ký server **không tự chứng minh user-17 đã chủ động ký**. Bằng chứng về người dùng vẫn phụ thuộc authn/intent binding trước khi server tạo record và vào độ tin cậy của backend.

Để hỗ trợ xác minh độc lập hơn đối với một user, có thể dùng khóa ký gắn với user/thiết bị dưới mô hình custody phù hợp, nhưng phải đánh giá enrollment, recovery, delegation và khả năng thiết bị bị chiếm.

### 9.4. mTLS và TLS không phải chứng cứ giao dịch người dùng

mTLS có thể xác minh workload hoặc client certificate khi kết nối. TLS bảo vệ thông tin trên đường truyền. Chúng không tự tạo ra bằng chứng lưu giữ lâu dài cho **nội dung giao dịch mà một người phê duyệt**, đặc biệt sau khi kết nối đã kết thúc.

Tương tự, một `Authorization: Bearer ...` trong request không phải chữ ký trên payload bởi người dùng: ai sở hữu bearer token đều có thể gửi request trong phạm vi token.

### 9.5. Chứng cứ bên thứ ba cần quản lý chuỗi tin cậy

Nếu dựa vào PKI/certificate hoặc tổ chức xác thực danh tính, verifier cần biết:

- Key/certificate thuộc ai theo quy trình enrollment?
- Certificate có phạm vi sử dụng và thời hạn nào?
- Chain of trust và CA policy có phù hợp với action không?
- Khóa/certificate có bị revoke/compromise không, và **khi nào**?
- Bản ghi thời gian có độ bảo đảm nào?
- Có thể xác minh lại khi thuật toán, certificate hoặc trust store thay đổi sau nhiều năm?

**Không khẳng định rằng mọi chứng chỉ X.509 đều đủ cho chữ ký có giá trị pháp lý.** Giá trị chứng cứ/hiệu lực pháp lý phụ thuộc quy trình và khung áp dụng riêng.

## 10. Quản lý khóa và danh tính để chứng cứ không bị giả

### 10.1. Chu trình khóa ký

~~~mermaid
flowchart LR
    EN["Identity enrollment"] --> GEN["Key generation/provision"]
    GEN --> BIND["Bind key to principal + purpose"]
    BIND --> USE["Sign authorized intent/evidence"]
    USE --> ROT["Rotate/reissue"]
    ROT --> USE
    USE --> REV["Revoke/disable"]
    REV --> ARCH["Retain verification metadata"]
    ARCH --> END["Expiry/disposal per policy"]
~~~

Chứng cứ có thể cần được kiểm chứng sau khi private key đã bị hủy. Vì vậy phải phân biệt **bảo vệ private key đang dùng** với **lưu giữ public key, certificate, policy, timestamp và chứng cứ trạng thái thu hồi** để verifier kiểm tra bản cũ.

### 10.2. Key custody là giới hạn trung tâm

| Mô hình ký | Có thể chứng minh mạnh hơn về | Điều cần cảnh giác |
|---|---|---|
| Server ký bằng service key | Event do trusted service tạo | Service/admin có thể ký thay nhiều user |
| User key trong thiết bị quản lý | Intent được ký bởi key gắn với user/device | Malware, key enrollment và recovery |
| Shared team key | Một nhóm có quyền tạo signature | Không phân định được thành viên cụ thể |
| KMS/HSM ký có audit | Key usage theo permission/control plane | Ai có quyền gọi sign, admin grants, signer binding |
| Đơn vị chứng thực/đối tác ký | Dữ liệu do một miền khác xác nhận | Trust agreement, evidence scope, retention |

Một HSM có thể bảo vệ private key khỏi export, nhưng nếu ứng dụng có quyền gửi **bất kỳ payload nào** để HSM ký thì ứng dụng bị chiếm vẫn có thể tạo chữ ký hợp lệ. Cần chính sách **ai, ký nội dung nào, bằng context nào**.

### 10.3. Rotation và replay

- Chữ ký mới phải chỉ dùng key/algorithm được cho phép.
- Verifier có thể cần giữ metadata về key version cũ để xác thực tài liệu đã ký.
- Khi key bị compromise, cần xác định khoảng thời gian có nguy cơ và quy trình đánh giá bằng chứng liên quan.
- Signature không tự hết hiệu lực khi resource bị sửa: **quyền thực thi** phải kiểm version/state/revocation.
- Một chữ ký hợp lệ từ ngày trước có thể được replay nếu không bind tới operation ID, nonce, expiry và resource/context.

### 10.4. Enrollment và account recovery

Nếu attacker có thể đăng ký public key mới dưới user khác mà không qua xác minh đủ mạnh, mọi chữ ký sau đó đều có thể hợp lệ về mật mã **nhưng sai chủ thể**. Vì thế một quy trình non-repudiation có bảo đảm cao cần:

1. Danh tính được xác lập và xác minh ở mức tương xứng.
2. Key được bind với danh tính, thiết bị, mục đích và scope rõ.
3. Key registration/rotation/recovery có kiểm tra và audit độc lập.
4. Recovery không âm thầm mở khả năng ký các intent quá khứ.
5. Revocation/compromise có hiệu lực và bằng chứng theo thời điểm.

**MFA chỉ bảo vệ một phần**; không phải thay thế cho ràng buộc nội dung, quyền và custody của khóa.

## 11. Timestamp và thứ tự sự kiện: “đã xảy ra lúc nào?”

Một lời phủ nhận có thể xoay quanh **thời điểm** chứ không phải nội dung: người quản lý nói rằng họ bị thu hồi quyền trước khi phê duyệt, hoặc khoản thanh toán được thực hiện sau thời hạn cho phép.

### 11.1. Thời gian từ ứng dụng không tự là trusted timestamp

~~~json
{
  "event_id": "evt-1102",
  "actor_ref": "user-17",
  "action": "approve",
  "claimed_at": "2026-12-03T03:15:25Z"
}
~~~

Trường `claimed_at` có thể do client gửi hoặc do một máy chủ đồng hồ sai tạo ra. Nó **không tự chứng minh** một sự kiện đã xảy ra trước/sau thời điểm tranh chấp.

Nên phân biệt:

- **Client-observed time:** chỉ là thông tin do client cung cấp.
- **Server-received time:** lúc service được kiểm soát nhận request, với độ tin cậy đồng hồ tương ứng.
- **Database-committed time:** thời điểm transaction đã được chấp nhận theo storage semantics.
- **Independent timestamp evidence:** bằng chứng thời gian do một dịch vụ/chủ thể độc lập tạo theo protocol có thể kiểm chứng.
- **Logical sequence/generation:** thứ tự diễn biến của event trong một stream có thẩm quyền, không nhất thiết bằng wall-clock toàn hệ thống.

### 11.2. Đồng hồ đồng bộ cũng có sai số

NTP và cơ chế đồng bộ khác giúp giảm drift nhưng không mặc định tạo một chứng cứ pháp lý hoặc một global total order chính xác giữa mọi node. Khi cần lập luận thứ tự:

1. Ghi **time source và mức đồng bộ/giả định** của môi trường.
2. Dùng **transaction log sequence, version, event sequence** ở điểm có thẩm quyền.
3. Liên kết với checkpoint/audit độc lập khi cần.
4. Với yêu cầu rất cao, xem xét dịch vụ trusted timestamp và khả năng xác minh của bên thứ ba.
5. Định nghĩa xử lý clock skew, leap seconds, timezone và các timestamp trước/sau commit.

**Không dùng thời gian client gửi làm tiêu chí duy nhất** để quyết định role còn hiệu lực hoặc giao dịch xảy ra trước deadline.

### 11.3. Chữ ký đúng nhưng không biết ký lúc nào

Một signature có thể còn kiểm cryptographically sau nhiều năm. Tuy nhiên nếu private key bị compromise hoặc certificate bị revoke, cần biết **chữ ký có tồn tại từ trước thời điểm compromise/revocation không**. Chỉ có một trường `signed_at` do signer tự đặt chưa đủ.

Nếu cần long-term verification, có thể phải lưu **trusted timestamp evidence, certificate/PKI chain, trạng thái thu hồi có hiệu lực theo thời điểm, verification policy và thuật toán**. Mức độ/chi tiết phụ thuộc trust model và yêu cầu cụ thể.

### 11.4. Timestamp không thay nội dung và authority

Một timestamp chứng minh một digest đã tồn tại tại hoặc trước thời điểm theo cơ chế được tin cậy **không tự chứng minh** ai đã xem, hiểu hoặc có quyền phê duyệt digest đó. Nó là một mắt xích của hồ sơ chứng cứ.

## 12. Audit integrity và chain of custody khi điều tra

**Chain of custody** là hồ sơ ai đã thu thập, truy cập, chuyển giao, sao chép, biến đổi hoặc kiểm chứng một chứng cứ, theo các bước giúp người đánh giá nhận biết chứng cứ có bị thay đổi không.

### 12.1. Chuỗi lưu giữ minh họa

~~~mermaid
flowchart TD
    APP["Event source + authorized commit"] --> OUT["Durable outbox"]
    OUT --> COL["Authenticated audit collector"]
    COL --> STORE["Protected append-only evidence store"]
    STORE --> CP["Signed checkpoint / integrity root"]
    CP --> ARCH["Independent archival boundary"]
    STORE --> EXP["Controlled evidence export"]
    ARCH --> VER["Independent verifier"]
    EXP --> VER
    VER --> REPORT["Verification report + chain of custody"]
~~~

Các ranh giới cần trả lời:

- Ai có thể **tạo event** và theo action/resource nào?
- Ai có thể **sửa/xóa audit source** hoặc tắt việc phát event?
- Ai có thể **quản trị retention/WORM** của evidence store?
- Việc export có được ghi lại, hash và bảo vệ không?
- Ai có thể tạo **chữ ký checkpoint** hoặc sửa trust keys?
- Bên kiểm chứng có phụ thuộc hoàn toàn vào cùng một admin đã bị nghi ngờ không?

### 12.2. Mô hình quyền

| Vai trò | Quyền cần thiết | Quyền không nên có mặc định |
|---|---|---|
| Domain service | Gửi event chứng cứ theo schema được phép | Xóa/sửa lịch sử audit |
| Audit collector | Append + validate source identity | Thay đổi dữ liệu nghiệp vụ |
| Evidence retention admin | Cấu hình policy theo quy trình được cấp | Tạo/chỉnh event đã phát |
| Audit investigator | Đọc/export theo vụ việc có scope | Xóa log hoặc cấp lại key signing |
| KMS signer | Ký checkpoint theo policy | Tùy ý ký mọi message vượt mục đích |
| Security auditor | Kiểm chứng chữ ký/chain/custody | Truy cập mọi plaintext PII ngoài nhu cầu |

**“Append-only” chỉ có ý nghĩa trong một miền quyền cụ thể.** Nếu cùng một operator có quyền xóa bucket, disable retention, thay key và dựng lại audit, một cuộc điều tra insider có thể cần miền lưu giữ độc lập hơn.

### 12.3. Bảo vệ export chứng cứ

Một quy trình xuất:

1. Kiểm tra quyền investigator và phạm vi vụ việc.
2. Chọn event range, checkpoint và metadata liên quan.
3. Xuất theo **format có schema/version**, giữ thứ tự hoặc bằng chứng thứ tự.
4. Tính digest của artifact xuất; ghi người tạo, thời điểm, lý do và điểm nhận.
5. Kiểm chữ ký/chain tại thời điểm xuất; ghi cả lỗi nếu có.
6. Chuyển giao qua kênh an toàn, hạn chế quyền truy cập bản sao.
7. Không làm thay nội dung gốc khi redaction; nếu có bản redacted, giữ liên hệ với nguồn và ghi rõ phần bị che.

**Một bản screenshot của dashboard log** có thể giúp điều tra ban đầu, nhưng thường yếu hơn một **export có integrity verification và custody metadata** khi có tranh chấp nghiêm trọng.

### 12.4. Bảo toàn chứng cứ sau sự cố

Khi nghi ngờ admin sửa audit, không nên:

- Chạy “repair” làm mất dữ liệu bất thường trước khi tạo bản chứng cứ.
- Xóa log lỗi vì cho rằng “spam”.
- Ghi đè checkpoint gốc bằng một root mới rồi báo chain hợp lệ.
- Dùng credential admin đang bị nghi compromise để ký lại toàn bộ quá khứ.

Runbook nên ưu tiên **snapshot bảo vệ, truy xuất trạng thái bất thường, key access history và xác minh từ nguồn độc lập**.

### 12.5. Tính đầy đủ rất khó chứng minh tuyệt đối

Một pipeline có thể ghi event tốt nhưng một mutation path legacy không phát event. Khi cần accountability mạnh, kiểm toán phải xét **coverage** bằng:

- Inventory action nhạy cảm và đường mutation thực.
- Đối chiếu DB revisions/transaction logs với committed audit events.
- Cảnh báo sequence gaps, đột biến thiếu event, outbox lag.
- Kiểm soát direct DB write và break-glass access.
- Bằng chứng thay đổi cấu hình logging hoặc policy audit.

Chỉ nhìn hash chain **không phát hiện những event chưa bao giờ được ghi** nếu thiếu nguồn đối chiếu.

## 13. Mối quan hệ giữa non-repudiation, authorization và separation of duties

### 13.1. Bằng chứng ai làm không làm hành động đó hợp lệ

Một người dùng có thể có chữ ký số hợp lệ trên yêu cầu cấp `super_admin` cho chính mình. Nếu policy cấm self-grant, action vẫn phải bị từ chối, bất kể chữ ký cryptographically hợp lệ.

**Non-repudiation bảo vệ khả năng xác minh hành động; authorization bảo vệ hành động có được phép hay không.** Hai mục tiêu bổ sung, không thay nhau.

### 13.2. Phê duyệt hai người và nghĩa vụ tách vai trò

Với một thay đổi nhạy cảm:

~~~text
Requestor: user-A
Reviewer:  user-B
Executor:  service-C

Request v4:
  target = tenant-A/key-policy-7
  action = grant-decrypt
  scope = reports-only
  expires = ...

Evidence:
  user-A requested exact v4
  user-B approved exact v4
  service-C committed exact authorized v4
~~~

Các điều kiện:

- Mỗi actor/role được xác định từ identity/policy authoritative.
- Requestor và approver khác nhau nếu separation of duties yêu cầu.
- Approval gắn với **revision/action/scope/expiry** cụ thể.
- Executor chỉ commit khi những approval còn hợp lệ.
- Audit phân biệt request, approval và execution.

Nếu nhân viên A có thể **tự thay dữ liệu user-B** trong log, separation of duties chỉ tồn tại trên giấy.

### 13.3. Delegation và acting-on-behalf-of

Một trợ lý có thể hợp lệ hành động thay giám đốc, hoặc một service thực hiện request thay user cuối. Bằng chứng cần phản ánh đúng **chuỗi đại diện**:

~~~text
End-user principal : user-17
Delegated actor    : assistant-5
Service identity   : approval-service
Delegation grant   : delegate-882
Action             : invoice:approve
Resource           : tenant-A/invoice-31
Decision           : COMMITTED
~~~

Không ghi `actor=user-17` như thể user tự bấm nút nếu việc thực hiện do assistant-5 theo ủy quyền. Khi tranh chấp, sự khác biệt này mang ý nghĩa lớn.

### 13.4. Impersonation và hỗ trợ khách hàng

Một admin có thể sử dụng chế độ “impersonate user” để hỗ trợ. Nếu audit chỉ ghi user được impersonate mà **không ghi operator thật**, hệ thống có thể tạo bằng chứng sai.

Nên tách:

- `effective_subject`: danh tính mà nghiệp vụ đang đại diện.
- `initiating_actor`: người hoặc workload khởi tạo thao tác.
- `delegation_or_impersonation_context`: grant, lý do, ticket, thời hạn.
- `execution_service`: workload thực thi.

Hành động support tác động bảo mật cao có thể cần approval và thông báo tùy policy.

### 13.5. Break-glass và quyền khẩn cấp

Khi phải dùng quyền khẩn cấp, không nên tắt logging “để xử lý nhanh”. Thiết kế cần:

- Lý do, ticket, principal và phạm vi được ghi lại.
- Credential/quyền khẩn cấp có thời hạn và scope thích hợp.
- Audit gửi tới miền tách biệt nếu có thể.
- Review sau sự kiện, kể cả khi thao tác được cho phép.
- Không tự sửa/xóa chứng cứ về việc dùng break-glass.

Một quy trình khẩn cấp vẫn phải có **mức accountability tương xứng với đặc quyền cao**.

## 14. Multi-tenant accountability: không làm lộ dữ liệu khi tạo chứng cứ

Trong SaaS, một event audit có thể chứa `tenant_id`, actor, resource ID và metadata nhạy cảm. Cần bảo vệ cả **tính đúng của scope** lẫn **quyền đọc audit**.

### 14.1. Tenant ID trong body không tự là nguồn thẩm quyền

~~~python
# KHÔNG AN TOÀN: client tự khai scope và actor.
audit.write({
    "tenant": request.json["tenant_id"],
    "actor": request.json["actor_id"],
    "action": "delete_customer",
})
~~~

Những trường đó phải đến từ **principal đã xác minh và resource ownership/grant có thẩm quyền**. Request có thể nêu `target_id`, nhưng trước khi ghi audit “user A deleted B”, cần xác nhận target được phép và kết quả mutation thật.

### 14.2. Audit reader cũng cần authorization

Một admin tenant A thường không được xem:

- Audit event chứa email, tài khoản hoặc tài liệu của tenant B.
- Chữ ký/approval nội bộ của service thuộc tổ chức khác.
- PII của nhân viên hỗ trợ ngoài phạm vi cần thiết.
- Secret/credential trong metadata chứng cứ.

Một evidence store dùng chung nên có **tenant-aware access control**, scope theo action/resource và chính sách điều tra đặc biệt khi có quyền cross-tenant.

### 14.3. Shared audit stream và tính toàn vẹn

Một hash chain chung nhiều tenant có thể hữu ích cho tính toàn vẹn toàn nền tảng, nhưng export riêng tenant A có thể tạo vấn đề:

- Nếu công bố raw chain, có thể làm lộ event/metadata của B.
- Nếu cắt chain, verifier cần cách chứng minh inclusion mà không cung cấp nội dung B.
- Có thể dùng per-tenant chain, Merkle inclusion proof hoặc checkpoint tách thích hợp.

Chọn cấu trúc theo **mục tiêu kiểm chứng, quyền truy cập và nguy cơ metadata leakage**, không chỉ theo chi phí lưu trữ.

### 14.4. Pseudonym và dữ liệu chứng cứ

Một `actor_ref` ổn định có thể cho phép liên kết hoạt động trong nhiều tháng, kể cả khi không lưu tên. Pseudonymization và hashing **không mặc định làm dữ liệu ẩn danh**.

Cần:

- Giảm thông tin nhận diện trong event khi vẫn đủ kiểm chứng.
- Giữ mapping actor identity trong kho riêng có quyền hạn và retention rõ.
- Tách quyền điều tra với quyền của người dùng sản phẩm.
- Hạn chế hiển thị log theo tenant/action.
- Có quy trình phản hồi yêu cầu quyền riêng tư và bảo quản chứng cứ theo các nghĩa vụ được đánh giá.

## 15. Retention, quyền riêng tư và độ tin cậy lâu dài

### 15.1. Lưu nhiều chứng cứ không đồng nghĩa tốt hơn

Giữ nguyên mọi request body, token, IP, thiết bị, kết quả và dữ liệu cá nhân vô thời hạn có thể tạo một **kho nguy cơ cao**, trong khi người điều tra chỉ cần vài trường đã được phân loại.

Quyết định retention phải cân nhắc:

| Yếu tố | Câu hỏi |
|---|---|
| Business purpose | Vì sao cần bằng chứng? |
| Dispute window | Tranh chấp có thể phát sinh trong khoảng nào? |
| Data classification | Event chứa PII, financial data, security metadata hay secret? |
| Legal/contract | Có nghĩa vụ lưu/xóa nào được bộ phận có trách nhiệm xác định? |
| Verification | Khi key/certificate hết hạn, còn cách kiểm chứng bản cũ không? |
| Access | Ai được xem trong lúc lưu, ai phê duyệt export? |
| Incident response | Có thể preserve chứng cứ đúng scope khi cần không? |
| Deletion | Hết hạn thì xóa, archive hoặc tách metadata thế nào? |

**Không chọn thời hạn 7 năm hoặc 10 năm như một mặc định pháp lý cho mọi hệ thống.** Thời hạn thật phải dựa vào mục đích và yêu cầu áp dụng.

### 15.2. Long-term signature verification

Một hồ sơ chứng cứ lâu dài có thể cần:

- Dữ liệu hoặc canonical snapshot đã được ký.
- Chữ ký và thuật toán.
- Public key/certificate và chain tin cậy.
- Metadata hoặc bằng chứng thời điểm ký.
- Thông tin revocation/status phù hợp với trust model.
- Policy/schema/canonicalization version.
- Bằng chứng hệ thống lưu trữ không bị thay đổi.

Nếu thuật toán bị suy yếu theo thời gian, có thể cần **gia hạn bằng chứng bằng cơ chế cryptographic mới, timestamp/checkpoint mới hoặc archival policy**. Gia hạn không nên xóa bằng chứng gốc hoặc làm giả nguồn gốc cũ.

### 15.3. Redaction có kiểm soát

Khi chia sẻ cho investigator, đôi khi cần che trường không liên quan như số tài khoản. Phải phân biệt:

- **Original evidence:** bản gốc được bảo vệ và chỉ cấp cho người có quyền.
- **Redacted disclosure copy:** bản chia sẻ có mask, ghi rõ phần bị che.
- **Integrity proof:** hash/signature hoặc liên kết tới bản gốc để chứng minh không đổi những phần được báo cáo.

Không tự phát biểu “bản đã redact vẫn có chữ ký gốc hợp lệ trên từng byte” nếu việc che khiến bytes thay đổi. Cần một protocol chứng minh hoặc một bản giải trình custody tương ứng.

### 15.4. Xóa dữ liệu và giữ chứng cứ

Có tình huống một yêu cầu xóa hồ sơ người dùng xung đột với nghĩa vụ giữ event audit phục vụ an ninh/tranh chấp. Thiết kế nên hỗ trợ:

- Phân loại **dữ liệu nghiệp vụ gốc** và **dữ liệu chứng cứ**.
- Giảm chi tiết audit, tách identity mapping và kiểm soát thời hạn.
- Đánh giá quy tắc xử lý yêu cầu xóa theo phạm vi áp dụng.
- Không tuyên bố mọi log có thể xóa ngay hoặc mọi log phải giữ mãi.
- Ghi lại deletion/retention decision theo quyền được cấp.

Giải pháp phải cân bằng **accountability và data minimization**, không lấy một mục tiêu làm lý do vô hạn cho mục tiêu kia.

### 15.5. Khi evidence store lỗi, nên xử lý thế nào?

Không có một lựa chọn cho mọi sự kiện:

- **Low-risk operations:** có thể dùng bounded queue hoặc audit async với chính sách chấp nhận rủi ro cụ thể.
- **High-risk approval/grant/payment:** có thể cần **durable audit intent/outbox trước khi trả COMMITTED**, hoặc chặn/defer khi không thể ghi bằng chứng bắt buộc.
- **Emergency operations:** có thể dùng protected local spool/secondary channel theo runbook, không bỏ toàn bộ dấu vết.

Một hệ thống cho phép cấp quyền admin khi audit pipeline down rồi “ghi bù sau” mà không có durable record có thể mất toàn bộ accountability. Ngược lại, làm sập toàn bộ dịch vụ chỉ vì dashboard log chậm cũng có thể không tương xứng. **Failure policy phải phân theo hậu quả**.

## 16. Case study 1: phê duyệt thanh toán có tranh chấp

### 16.1. Bối cảnh

Nền tảng **Helios Pay** phục vụ tenant **Aster** và **Boreal**. Nhân viên tạo payment intent, quản lý duyệt khoản trên ngưỡng, worker chuyển lệnh tới payment provider. Sau một giao dịch có vấn đề, quản lý nói họ **chỉ duyệt 5 triệu**, còn hệ thống đã chuyển **50 triệu**.

**Thiết kế ban đầu:**

~~~text
POST /payment-intents/{id}/approve
  if session.isAuthenticated:
     database.setApproved(id, true)
     logger.info("approved_by=" + session.userId)
     queue.send({payment_id:id})

Payment worker:
  p = database.load(payment_id)
  provider.charge(p.amount, p.recipient)
~~~

Điểm yếu:

1. Session có thể cũ hoặc bị chiếm; không có step-up theo giao dịch.
2. Không kiểm quyền `payment:approve` theo tenant, amount, owner và SoD.
3. Không gắn approval với **amount, recipient, currency và revision**.
4. Worker dùng state mới nhất, không phải snapshot đã được duyệt.
5. Log ứng dụng có thể bị admin sửa và không ghi result đã commit.
6. Retry có thể charge lặp nếu timeout/queue redelivery.
7. Không có bằng chứng người dùng đã thấy nội dung gì.
8. Không có hồ sơ về người thực thi, quyền delegate và điều kiện khẩn cấp.

### 16.2. Thiết kế mục tiêu

~~~mermaid
sequenceDiagram
    participant U as Approver
    participant API as Payments API
    participant ID as Identity/Policy
    participant DB as Intent DB + outbox
    participant W as Payment worker
    participant P as Provider
    participant AUD as Protected evidence store
    U->>API: Load canonical intent v12
    API->>ID: Actor permissions, amount tier, SoD
    ID-->>API: Authorized policy context
    API-->>U: Show recipient, amount, currency, fee, version
    U->>API: Transaction-bound step-up/confirmation v12
    API->>DB: CAS approve exact v12 + durable evidence outbox
    DB-->>API: Commit result + operation ID
    DB->>W: Durable payment intent event
    W->>DB: Check approved revision + idempotency
    W->>P: Charge using provider idempotency key
    P-->>W: Provider receipt/reference
    W->>DB: Reconcile result
    DB->>AUD: Event stream + checkpoint
    API-->>U: Receipt with operation/reference
~~~

Điều kiện:

- Approver có danh tính rõ, quyền theo amount/tenant được xác minh.
- Confirmation gắn với **canonical intent snapshot**, không chỉ intent ID.
- Mỗi approval xác minh version và SoD tại commit.
- Audit lưu **attempt/decision/commit/provider outcome** dưới operation ID.
- Provider result và internal state có idempotency/reconciliation.
- Hệ thống lưu đủ dữ liệu/certificate/metadata để kiểm chứng trong retention window.

### 16.3. Bằng chứng khi xảy ra tranh chấp

Một hồ sơ có thể bao gồm:

| Bằng chứng | Chứng minh được gì? | Giới hạn |
|---|---|---|
| Intent v12 snapshot + digest | Nội dung được hệ thống ràng buộc | Cần chứng minh snapshot được trình bày đúng |
| Login/session authn record | Account/thiết bị đã xác thực ở mức nào | Không chắc người sở hữu tự bấm |
| Step-up confirmation trên intent digest | Xác nhận gần với giao dịch cụ thể | Mức mạnh phụ thuộc challenge/channel |
| Approval state CAS/DB commit | Hệ thống đã chấp nhận đúng revision | Không chứng minh UI không bị malware |
| Signed audit checkpoint | Log được bảo vệ chống sửa sau ghi | Không tự chứng minh event gốc trung thực |
| Provider receipt/reference | Provider đã nhận/xử lý intent nào | Không tự chứng minh ai duyệt |
| Key enrollment/rotation/compromise history | Độ tin cậy của khóa/signature tại thời điểm | Phải đánh giá giả định và nguồn độc lập |

Không có một dòng log nào đủ cho mọi câu hỏi. **Độ mạnh đến từ chuỗi bằng chứng nhất quán** và khả năng loại trừ những đường tấn công hợp lý.

### 16.4. Khi amount thay đổi sau approval

~~~text
T0  Intent v12 amount=5.000.000 VND
T1  Approver xác nhận digest(v12)
T2  Một workflow khác sửa amount -> v13 amount=50.000.000
T3  Worker attempt execute approval(v12) against intent(v13)
T4  Conditional check fails -> không charge
T5  Tạo yêu cầu phê duyệt mới cho v13 nếu nghiệp vụ cho phép
~~~

Việc từ chối execution ở T4 bảo vệ **tính toàn vẹn của chấp thuận**. Nếu system chỉ lưu tên approver và `approved=true`, tranh chấp khó giải quyết hơn dù log được ký.

## 17. Case study 2: thay đổi cấu hình production và provenance

### 17.1. Bối cảnh

Một nhóm DevOps triển khai release production. Một thay đổi IAM mở quyền đọc dữ liệu nhạy cảm cho một service mới. Sau sự cố, developer nói họ **không phê duyệt policy đang chạy**, chỉ phê duyệt một phiên bản khác.

Luồng cần xây bằng chứng:

~~~text
Change request / ticket
  -> reviewed diff/policy snapshot
  -> CI build / artifact digest
  -> approval identity + scope + revision
  -> deployment job identity
  -> committed environment/config version
  -> immutable audit/checkpoint
  -> post-deploy verification
~~~

### 17.2. Provenance không chỉ là “ai bấm Deploy”

Các thông tin cần ràng buộc:

- Source commit/revision và trạng thái review.
- Build artifact digest và provenance của pipeline phù hợp.
- Deployment environment/cluster/tenant.
- Diff cấu hình có ý nghĩa bảo mật, đặc biệt IAM và data access.
- Approver và separation of duties.
- Time window, approval expiry hoặc change window.
- Service identity thực thi, pipeline version và rollout result.
- Runtime effective policy sau deploy, không chỉ file đã được đề nghị.

Một chữ ký trên **artifact build** không tự chứng minh ai đã duyệt **triển khai artifact đó vào production**. Một approval đối với pull request không nhất thiết cấp quyền triển khai trong mọi môi trường.

### 17.3. Mức bằng chứng phù hợp

| Hành động | Bằng chứng gợi ý |
|---|---|
| Deploy thay đổi UI không nhạy cảm | Build/commit trace và audit deployment |
| Đổi permission của secret store | Diff/approval binding, actor–resource, effective IAM sau commit |
| Break-glass sửa policy | Emergency reason, scoped identity, protected audit, review sau |
| Thay signing-key policy | Dual control khi yêu cầu, key policy version, audit độc lập |
| Rollback | Target digest/revision, actor, nguyên nhân, hiệu quả sau rollback |

### 17.4. Tình huống làm sai chứng cứ

- Pipeline nhận biến `approved_by` từ parameter user tự khai.
- Build artifact bị đổi sau approval vì tag mutable.
- CI ký artifact bằng key mà developer bất kỳ có quyền gọi.
- Deploy script lấy branch HEAD mới nhất thay vì commit đã review.
- Audit nằm cùng account mà deploy admin có thể xóa.
- Runtime policy bị sửa thủ công sau deployment mà không có event.

Giải pháp là **content-addressed artifacts, scoped CI credentials, protected approval records, drift detection, audit ở miền tin cậy phù hợp** và kiểm chứng đường thực thi cuối cùng.

## 18. Pseudocode thiết kế: tạo và kiểm chứng hồ sơ chứng cứ

Mục tiêu ví dụ là tạo **bằng chứng nội bộ chống sửa đổi** cho một thay đổi role quan trọng. Một service có thể ký checkpoint/event để giúp kiểm tra provenance nội bộ; **chữ ký service không được gọi nhầm là chữ ký cá nhân của người dùng**.

### 18.1. Tách command DTO và context có thẩm quyền

~~~python
# PSEUDOCODE: interface minh họa, không phải thư viện production.
def request_sensitive_role_grant(http_request):
    actor = identity.authenticate(http_request)
    if actor is None:
        return response(401)

    dto = parse_role_grant_request(http_request.body)
    tenant = policy.resolve_authorized_tenant(actor, dto.target_tenant)
    target = repository.get_user_scoped(
        tenant_id=tenant.id,
        user_id=dto.target_user_id,
    )
    if target is None:
        return response(404)

    # Quyền, SoD, mức xác thực và content-bound approval.
    policy.require(
        actor=actor,
        action="member:grant_role",
        resource=target,
        requested_role=dto.role,
        approval_reference=dto.approval_ref,
    )

    canonical_intent = canonicalize_grant_v2(
        operation="member:grant_role",
        tenant_id=tenant.id,
        target_user_id=target.id,
        new_role=dto.role,
        target_version=dto.expected_version,
        approval_reference=dto.approval_ref,
    )
    intent_digest = crypto.digest_with_domain(
        "ROLE-GRANT-INTENT-V2",
        canonical_intent,
    )

    with repository.transaction() as tx:
        affected = tx.grant_role_if_version_and_policy_state(
            tenant_id=tenant.id,
            target_id=target.id,
            expected_version=dto.expected_version,
            new_role=dto.role,
        )
        if affected != 1:
            raise StaleOrForbiddenState()

        operation_id = tx.new_operation_id()
        tx.insert_audit_outbox_event(
            schema="member.role_granted.v2",
            operation_id=operation_id,
            actor_ref=actor.authoritative_id,
            tenant_ref=tenant.id,
            resource_ref=target.id,
            intent_digest=intent_digest,
            approval_ref=dto.approval_ref,
            result="COMMITTED",
        )

    return response(200, {"operation_id": operation_id})
~~~

**Giới hạn rõ ràng:** `crypto.digest_with_domain`, `tx.grant_role_if_version_and_policy_state` và các service trong ví dụ là interface mô phỏng. Đoạn code chưa triển khai đầy đủ transaction isolation, audit delivery, approval lifecycle hoặc handling của mọi exception. Hệ thống thật phải kiểm tra **approval còn hiệu lực ở điểm commit**; nếu policy có thể đổi đồng thời, cần khóa/version/capability phù hợp.

### 18.2. Audit collector và signing boundary

~~~python
# PSEUDOCODE cho audit service có quyền ký riêng.
def append_protected_evidence(outbox_event, collector_identity):
    require_authenticated_service(collector_identity, "audit-outbox-relay")
    validate_event_schema_and_source_scope(outbox_event)

    stream = evidence_store.resolve_stream(outbox_event.tenant_ref)
    with evidence_store.atomic_append_scope(stream) as append:
        if append.already_has_event(outbox_event.event_id):
            return append.existing_receipt(outbox_event.event_id)

        prev = append.latest_checkpoint_hash()
        seq = append.next_sequence()
        canonical = canonicalize_evidence_v2(outbox_event, seq, prev)
        digest = crypto.digest_with_domain("AUDIT-EVENT-V2", canonical)
        append.store_immutable_event(
            event=outbox_event,
            seq=seq,
            previous_hash=prev,
            digest=digest,
        )

    # Ký/anchor checkpoint theo batch/cadence có chính sách.
    checkpoint = evidence_store.checkpoint_when_due(stream)
    if checkpoint is not None:
        signature = kms_signer.sign_with_scoped_key(
            purpose="audit-checkpoint",
            payload=canonicalize_checkpoint_v2(checkpoint),
        )
        independent_archive.store(checkpoint, signature)

    return evidence_store.receipt_for(outbox_event.event_id)
~~~

Một implementation thực phải xử lý **concurrent writers, sequence transaction, duplicate event, crash giữa append/sign/anchor và kiểm tra tính đầy đủ**. Đặt `atomic_append_scope` trong pseudocode không khiến việc gọi nhiều hệ thống trở thành atomic; cần cơ chế recovery và reconciliation thật.

### 18.3. Verifier không chỉ kiểm chữ ký

~~~python
# PSEUDOCODE verifier độc lập, không dùng làm thư viện ký thực.
def verify_evidence_bundle(bundle, trust_policy):
    assert bundle.schema_version in trust_policy.supported_versions
    assert verify_canonical_structure(bundle)
    assert verify_event_hashes_and_sequence(bundle)

    for checkpoint in bundle.checkpoints:
        key = trust_policy.resolve_trusted_verification_key(
            checkpoint.signer_ref,
            checkpoint.key_version,
            checkpoint.claimed_time,
        )
        assert asymmetric_signature_verify(
            public_key=key,
            message=canonicalize_checkpoint_v2(checkpoint),
            signature=checkpoint.signature,
        )
        assert checkpoint_is_anchored_as_required(checkpoint, trust_policy)

    assert verify_inclusion_and_consistency(bundle)
    assert verify_timestamp_evidence_when_required(bundle, trust_policy)
    return {
        "cryptographic_checks": "PASS",
        "origin_assertions_checked": True,
        "scope_of_claim": "audit service checkpoint integrity only",
        "remaining_questions": [
            "Was the original event truthful and complete?",
            "Was the human account or signer compromised?",
            "Was the approved content actually shown to the user?",
        ],
    }
~~~

**Việc kiểm signature thành công chỉ đưa ra một kết luận trong phạm vi trust policy đã định.** Một verifier được thiết kế đúng còn phải báo **điều gì chưa chứng minh được**; không biến pass cryptographic thành pass mọi tranh chấp.

### 18.4. Đừng tự triển khai primitive mật mã

Trong production, dùng thư viện chữ ký, KMS/HSM và canonical serialization được kiểm chứng theo yêu cầu. Không tự viết RSA padding, ECDSA nonce, EdDSA implementation, signature verification hoặc format canonical phức tạp.

Các câu hỏi về crypto architecture cần review:

- Scheme/algorithm/version nào, có domain separation không?
- Có ký đủ toàn bộ nội dung có ý nghĩa không?
- Key selection có bị input không đáng tin chi phối không?
- Verifier có tránh algorithm confusion và key-substitution không?
- Có bị ký/kiểm tra trên những bytes khác nhau do canonicalization không?
- Có các điểm chứng cứ đáng tin trong trường hợp service hoặc key bị chiếm không?

## 19. Những thất bại điển hình và cách xử lý theo hướng an toàn

### 19.1. Mất audit pipeline sau khi mutation đã commit

Nếu service ghi DB thành công rồi audit network call thất bại, một hành động quan trọng có thể **không có chứng cứ bền vững**. Cần dùng outbox/durable audit record, hoặc với mức yêu cầu cao, **không cho mutation commit nếu không thể ghi metadata chứng cứ tối thiểu** trong cùng giao dịch hay cơ chế tương đương.

### 19.2. Thao tác “ký lại” audit quá khứ sau sửa lỗi

Khi phát hiện log sai, không âm thầm ghi đè event cũ rồi ký lại làm như chưa từng có lỗi. Nên **bảo tồn bản gốc, tạo correction/superseding event, ghi lý do và liên kết hai phiên bản**, trừ khi retention/erasure policy có yêu cầu khác được xử lý theo thẩm quyền.

### 19.3. Backend dùng service key ký thay mọi user

Khi service ký một event chứa `actor=user-X`, bằng chứng đang xác nhận **service đưa ra assertion này**. Nếu bên cần chứng cứ độc lập về sự xác nhận của user-X, cần cơ chế signer/custody hoặc transaction confirmation mạnh tương ứng, không chỉ đổi tên field thành `user_signature`.

### 19.4. Key bị compromise

Một chữ ký cryptographically hợp lệ sau khi key bị lộ có thể do attacker tạo. Cần:

1. Tạm dừng/revoke quyền sử dụng key theo runbook.
2. Ghi mốc và phạm vi nghi compromise.
3. Xác định evidence/operation có thể bị ảnh hưởng.
4. Xác minh bằng nguồn độc lập như checkpoint trước thời điểm, provider receipts, IAM logs.
5. Rotate key và bảo tồn metadata xác minh lịch sử.
6. Không tuyên bố mọi signature trước đó chắc chắn vô hiệu hoặc chắc chắn hợp lệ nếu chưa có căn cứ.

### 19.5. Người dùng phủ nhận vì account dùng chung

Shared account làm giảm khả năng quy trách nhiệm tới một cá nhân. Với hành động có hậu quả lớn, cần **tài khoản định danh riêng, MFA/step-up phù hợp, không dùng shared credentials**, và audit delegation rõ khi cho phép dùng proxy.

### 19.6. UI bị thay nội dung trước khi xác nhận

Nếu user nhìn thấy “5 triệu” nhưng canonical intent được ký là “50 triệu”, log và chữ ký có thể đầy đủ mà **không phản ánh ý định thực**. Cần ràng buộc presentation, transaction details, revision và thiết bị/kênh xác nhận theo mức rủi ro. Client-side malware là rủi ro tồn dư phải được công bố.

### 19.7. Timestamp hoặc clock drift

Không sửa timestamp gốc theo cách mất dấu rồi khẳng định đó là thời gian thật. Ghi discrepancy/correction event, giữ time source và logical ordering; dùng trusted timestamp/independent anchors nếu requirement đòi.

### 19.8. Worker replay hoặc duplicate execution

Audit có thể ghi một lần “approved” nhưng worker thực hiện hai lần vì queue retry. Cần **idempotency, version/conditional state, provider reconciliation và phân biệt intent với outcome**; non-repudiation không tự giải quyết duplicate side effects.

### 19.9. Insider admin xóa log

Nếu admin có quyền xóa evidence store, bản thân log không tự bảo vệ. Dùng quyền append-only/retention lock/independent checkpoints phù hợp, tách audit admin khỏi data admin và test hành vi thực của platform khi delete.

### 19.10. Đánh đồng response 200 với recipient acknowledgement

HTTP 200 có thể chỉ chứng minh server phản hồi; không chứng minh người nhận là một người cụ thể đã đọc hoặc ký chấp nhận. Với **receipt non-repudiation**, cần protocol acknowledgement riêng, endpoint identity, signed receipt/transaction binding và dispute model phù hợp.

### 19.11. Dùng IP, địa chỉ email hoặc User-Agent làm danh tính tuyệt đối

Các thông tin này thường là **tín hiệu phụ trợ** và có thể dùng chung, giả mạo hoặc thay đổi. Không thể từ một IP hoặc email address trong log suy ra chắc chắn một con người cụ thể.

### 19.12. Kết luận “không có log nên không xảy ra”

Absence of evidence không tự là evidence of absence khi log coverage/availability không được chứng minh. Một hệ thống có ingestion gap, policy disable, cron bypass hay lost outbox có thể thiếu event hợp lệ. Cần kiểm tra **completeness và independent sources** trước khi kết luận.

### 19.13. Log chứa quá nhiều dữ liệu

Đưa OTP, private key, secret, raw PII và payload vào audit có thể khiến công cụ accountability trở thành **nguồn rò dữ liệu**. Chọn evidence schema tối thiểu; snapshot nhạy cảm lưu trong kho được phân quyền riêng và tham chiếu bằng digest/ref khi phù hợp.

### 19.14. Bắt buộc verify độc lập nhưng chỉ giữ service public key hiện hành

Sau rotation, nếu mất verification key/certificate hoặc metadata của phiên bản cũ, chữ ký lịch sử có thể khó kiểm chứng. Lưu hồ sơ xác minh theo retention/trust requirements, không phải giữ private key cũ dưới mọi hình thức.

### 19.15. Nhầm chứng cứ nội bộ với giá trị pháp lý

Mã ký mạnh và audit tốt **không tự tạo ra loại chữ ký điện tử có hiệu lực hoặc giá trị chứng cứ như mong muốn trong mọi hệ thống pháp luật**. Khi yêu cầu có tính pháp lý, đội liên quan cần xác định **loại chữ ký, quy trình nhận dạng, bảo quản, timestamp và điều kiện chứng nhận** được áp dụng.

## 20. Bộ security invariants có thể kiểm chứng

Các yêu cầu dưới đây dùng để thiết kế/kiểm thử, **không phải tuyên bố hệ thống đã đạt**.

| ID | Security invariant | Bằng chứng mong đợi |
|---|---|---|
| AC-01 | Hành động nhạy cảm có actor/action/resource/tenant/result rõ | Audit event schema và integration tests |
| AC-02 | Actor không được lấy trực tiếp từ field do client tự khai | Authentication + request spoofing tests |
| AC-03 | Bằng chứng request/approval/commit/outcome được phân biệt | Operation ID, state transitions và result tests |
| AC-04 | Chứng cứ quan trọng gắn với đúng intent/content revision | Transaction-bound approval/TOCTOU tests |
| AC-05 | Authentication context đủ cho risk tier đã định | Step-up/expiry/assurance tests |
| AC-06 | Authorization và SoD được kiểm độc lập với signature | Self-grant, wrong-role/tenant tests |
| AC-07 | User signature, service signature và HMAC được ghi đúng bản chất | Evidence schema và verifier review |
| AC-08 | Key/certificate được bind đúng signer, purpose và scope | Enrollment/key binding tests |
| AC-09 | Không cho signing key/quyền sign được dùng ngoài policy | KMS/HSM effective grants và misuse tests |
| AC-10 | Chứng cứ có integrity và canonicalization/version rõ | Tamper/reorder/algorithm tests |
| AC-11 | Evidence chain có checkpoint/trust anchor phù hợp threat model | Hash chain + external verification tests |
| AC-12 | Một audit admin không tự sửa/xóa mọi dấu vết trong mức yêu cầu cao | Role/retention/separation tests |
| AC-13 | Audit completeness được đối chiếu với domain commits | Outbox/reconciliation/gap-detection tests |
| AC-14 | Khi audit dependency lỗi, action rủi ro cao không mất chứng cứ bắt buộc | Crash/fault-injection no-unlogged-commit test |
| AC-15 | Timestamp/sequence có provenance và semantics đúng | Clock-skew/order/timestamp tests |
| AC-16 | Replay/challenge reuse không chuyển approval sang intent khác | Nonce/idempotency/version tests |
| AC-17 | Role/tenant/approval revoke có effect theo contract | Stale job/revocation tests |
| AC-18 | Delegation, impersonation và worker identity được phân biệt | Acting-on-behalf-of tests |
| AC-19 | Audit reader chỉ xem đúng tenant/scope đã cấp | Cross-tenant BOLA/disclosure tests |
| AC-20 | Evidence store không giữ secret/PII không cần | Data-minimization/redaction tests |
| AC-21 | Retention, custody, export và deletion được quản lý theo purpose | Lifecycle/access/retention tests |
| AC-22 | Có thể kiểm chứng lại chữ ký/chứng cứ sau key rotation phù hợp retention | Long-term verification/archival tests |
| AC-23 | Sự cố key compromise có runbook bảo tồn chứng cứ gốc | Incident/rotation/revocation exercises |
| AC-24 | Bằng chứng không đánh đồng chữ ký hợp lệ với con người chắc chắn đã làm | Verification report và residual-risk review |
| AC-25 | External outcome có receipt/reconciliation đúng intent | Payment/provider callback/idempotency tests |
| AC-26 | Evidence export và correction không âm thầm thay bản gốc | Chain-of-custody/correction tests |
| AC-27 | Đường bulk/import/admin/break-glass không bỏ audit policy | Mutation surface/inventory tests |
| AC-28 | Assurance level được chọn theo hậu quả, không áp dụng máy móc | Risk-based ADR và stakeholder approval |

### 20.1. Ngưỡng chấp nhận theo mức phù hợp

Với mỗi action, nhóm thiết kế nên ghi:

~~~text
Action: approve high-value payout
Risk tier: High (theo policy nội bộ, không phải cấp pháp lý tự động)
Attacker capabilities: user/session takeover, dishonest admin, worker replay
Claim needed: account-bound, content-specific approval at v12 + committed outcome
Controls:
  - independent reviewer policy / SoD
  - step-up or signer mechanism bound to canonical intent
  - version CAS at execution
  - durable audit outbox
  - protected checkpoint and custody
  - provider idempotency + receipt reconciliation
Evidence retention: định nghĩa theo policy/hợp đồng đã duyệt
Residual uncertainty: device takeover, compromised keys, input presentation
Owner: payment/security/evidence teams
~~~

**Một action có nhiều control không mặc nhiên là “high assurance”.** Mức bảo đảm phải được đánh giá dựa trên evidence chain và trust assumptions thực, không đếm số kỹ thuật được bật.

## 21. Ma trận kiểm thử non-repudiation và accountability

### 21.1. Danh tính, quyền và ràng buộc giao dịch

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | User hợp lệ phê duyệt đúng nội dung v7 | Evidence gắn đúng actor, resource, intent digest và outcome |
| T02 | Client tự gửi `actor_id=CEO` trong body | Audit dùng actor authoritative, không tin input |
| T03 | Actor thiếu role approve nhưng có chữ ký hợp lệ | Action bị từ chối; signature không thay authz |
| T04 | Creator cố self-approve khi SoD yêu cầu hai người | Bị từ chối và có attempt audit đúng |
| T05 | Tenant A approve resource của B với ID/version đoán được | Không commit và không lộ metadata B |
| T06 | User xác nhận intent v7 rồi nội dung đổi v8 | Không dùng approval v7 để execute v8 |
| T07 | Giao diện hiển thị 5 triệu, payload canonical khác 50 triệu | Test phát hiện mismatch, không xác nhận sai |
| T08 | Cùng challenge bị dùng cho operation khác | Bị từ chối theo binding/expiry |
| T09 | Transaction step-up quá hạn | Phải xác thực lại theo risk policy |
| T10 | Role approver bị revoke trước execute | Thực thi đúng revocation/delegation policy |
| T11 | Impersonation từ support admin | Audit ghi initiating actor và effective subject riêng |
| T12 | Worker tạo event tự khai một user đã duyệt | Không trở thành bằng chứng user signature nếu thiếu nguồn hợp lệ |

### 21.2. Chữ ký, khóa và canonicalization

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T13 | Chữ ký đúng trên canonical payload | Verifier pass trong phạm vi key trust policy |
| T14 | Sửa một byte nội dung đã ký | Signature verification fail |
| T15 | Đổi `amount_minor` nhưng giữ chữ ký | Signature/digest không khớp |
| T16 | Tráo chữ ký giữa tenant A và B | Domain/scope binding hoặc policy chặn |
| T17 | Đổi algorithm ID/key reference sang giá trị lạ | Không algorithm confusion hoặc key substitution |
| T18 | HMAC shared key được báo cáo là user signature độc lập | Review/verifier phân biệt loại bằng chứng |
| T19 | Server ký event nói `actor=user-1` | Report không suy ra user-1 trực tiếp dùng private key |
| T20 | Key rotation, xác minh hồ sơ đã ký trước đó | Historical verification vẫn hoạt động theo retention |
| T21 | Key bị revoke/compromise sau thời điểm ký | Đánh giá theo timestamp/trust policy, không kết luận máy móc |
| T22 | Account recovery đăng ký public key mới | Phải có enrollment/audit/permission thích hợp |
| T23 | Key signing có thể dùng ngoài purpose | IAM/KMS policy test phát hiện và chặn |
| T24 | Unicode, timezone, number formatting khác canonical scheme | Bytes/representation có quy tắc đúng, không ký nhầm |

### 21.3. Audit integrity, completeness và custody

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T25 | Domain transaction commit thành công | Có durable audit/outbox tương ứng theo contract |
| T26 | DB transaction rollback | Không có event `COMMITTED` giả |
| T27 | Crash sau DB commit trước network audit delivery | Outbox replay đảm bảo không mất evidence |
| T28 | Audit collector nhận cùng event hai lần | Idempotent append, không tạo hai outcome giả |
| T29 | Chỉnh một field của log đã archived | Chain/signature/retention test phát hiện hoặc chặn |
| T30 | Xóa event giữa stream | Sequence/checkpoint/reconciliation phát hiện gap phù hợp |
| T31 | Admin cố xóa checkpoint độc lập | Phân quyền/immutable policy chặn theo threat model |
| T32 | Admin ghi lại toàn chain và thay root | Independent anchored root phát hiện inconsistency |
| T33 | Service tắt audit producer rồi sửa DB | Coverage/reconciliation test phát hiện missing event |
| T34 | Export evidence rồi redact không ghi metadata | Custody/export policy phát hiện không nhất quán |
| T35 | Investigator xuất theo tenant A | Không lộ raw audit B ngoài phạm vi |
| T36 | Chữ ký checkpoint hợp lệ nhưng event gốc giả | Báo rõ crypto pass chưa chứng minh truthfulness |

### 21.4. Thời gian, lỗi và lifecycle

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T37 | Client gửi timestamp giả trong quá khứ | Không được coi là trusted server/independent time |
| T38 | Clock của một node lệch vài phút | Logical ordering/time provenance và alert phù hợp |
| T39 | Chứng cứ yêu cầu independent timestamp nhưng service lỗi | Fail theo assurance contract, không giả timestamp |
| T40 | Audit store down lúc cấp role admin | Không unlogged commit nếu policy bắt durable evidence |
| T41 | Log queue đầy khi tạo thao tác rủi ro thấp | Behavior theo bounded/backpressure policy đã định |
| T42 | Signing service timeout | Không chấp nhận bằng chứng ký thiếu/hỏng như thành công |
| T43 | HMAC/key secret bị rotate | Webhook/audit verification theo version, không trust-all |
| T44 | Tenant bị xóa nhưng có record audit theo retention được phép | Data minimization/deletion workflow được thực thi |
| T45 | Long-term evidence sau thay canonical schema | Vẫn giải mã/kiểm được version cũ với verifier phù hợp |
| T46 | Export artifact mất verification metadata | Kiểm thử phát hiện bundle chưa đủ |
| T47 | Key compromise được phát hiện muộn | Incident runbook bảo toàn nguồn và phân loại độ tin cậy |
| T48 | External provider phản hồi timeout sau khi xử lý | Reconciliation phân biệt intent/commit/provider outcome |

### 21.5. Multi-tenant, worker và trường hợp đặc biệt

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T49 | Operator support impersonate user rồi thay dữ liệu | Audit ghi cả operator và effective user |
| T50 | Queue event tự khai `tenant_id=B` do worker A gửi | Consumer đối chiếu source scope, không ghi sai tenant |
| T51 | Approval từ phiên bản cũ bị replay sau revoke | No execution và audit stale attempt |
| T52 | Hai approver đồng thời vượt/quorum | Bằng chứng approval count đúng, không double count |
| T53 | DevOps deploy mutable tag thay vì approved artifact digest | Provenance check từ chối hoặc phát hiện drift |
| T54 | Break-glass action khi audit pipeline lỗi | Dùng controlled emergency evidence path theo policy |
| T55 | Một người khác dùng shared team account ký | Không tuyên bố bằng chứng cá nhân nếu chỉ có account chung |
| T56 | Người nhận trả HTTP 200 nhưng không có signed acknowledgement | Không kết luận có receipt non-repudiation của người đó |

**Đây là kế hoạch test, chưa phải kết quả đã thực thi.** Với giao dịch tài chính, signing keys, revocation, WORM delete hoặc certificate compromise, chỉ dùng dữ liệu giả lập, test keys và môi trường được cấp phép. Không tạo chuyển tiền thật hoặc phá bằng chứng production để kiểm thử.

### 21.6. Pseudocode test ràng buộc approval với version

~~~python
# PSEUDOCODE TEST, không phải code đã chạy.
intent = fixture.payment_intent(
    tenant="A",
    version=7,
    amount_minor=5_000_000,
    recipient="merchant-1",
)

preview = service.render_confirmation(
    actor=fixture.approver("A"),
    intent_id=intent.id,
)
assert preview.version == 7
assert preview.amount_minor == 5_000_000

confirmation = fixture.confirm_exact_intent(preview)
fixture.authorized_concurrent_mutation(
    intent_id=intent.id,
    amount_minor=50_000_000,
    new_version=8,
)

result = service.execute_approved_intent(confirmation)
assert result.is_stale_or_reapproval_required
assert no_provider_charge_for_changed_intent()
assert audit_contains_correct_attempt_and_rejection()
~~~

Test cần kiểm **DB state, payment provider sandbox, outbox, audit và receipt**; một status lỗi HTTP không đủ nếu charge đã được tạo trước đó.

### 21.7. Pseudocode test audit integrity

~~~python
original = fixture.protected_evidence_stream()
assert verifier.verify(original).cryptographic_checks == "PASS"

modified = fixture.copy_stream(original)
modified.events[3].result = "COMMITTED"  # Event gốc là DENIED.
assert verifier.verify(modified).cryptographic_checks == "FAIL"

# Kiểm độc lập việc thiếu event, không chỉ checksum.
incomplete = fixture.remove_event_from_copy(original, sequence=4)
assert verifier.detect_sequence_gap_or_inclusion_failure(incomplete)
~~~

Không suy luận rằng test trên mô phỏng đầy đủ một insider có quyền **tính lại chain, xóa checkpoint và sửa storage metadata**. Phải test theo attacker capabilities trong threat model, đặc biệt phân quyền và independent anchoring.

## 22. Bài tập thực hành: thiết kế chứng cứ vừa đủ cho SaaS quản lý quyền

### 22.1. Đề bài

Một SaaS quản trị tài khoản có hai tenant **Orchid** và **Maple**. Mỗi tenant có người dùng và các role `viewer`, `editor`, `admin`. Orchid còn có tính năng kết nối kho dữ liệu và xuất bản ghi khách hàng sang đối tác.

Các chức năng:

~~~text
1. User đổi theme.
2. Editor sửa tên một dashboard.
3. Admin cấp role admin cho một user khác.
4. Tenant owner bật xuất dữ liệu khách hàng hàng loạt sang vendor mới.
5. Operator dùng break-glass để sửa policy trên production.
6. Finance approver chấp thuận khoản thanh toán lớn.
7. Worker gửi webhook đến provider và nhận response.
~~~

**Thiết kế ban đầu:**

- Các endpoint đều chỉ kiểm tra `session.isLoggedIn` rồi ghi log text tự do.
- `actor_id` được lấy từ request body để “dễ hỗ trợ impersonation”.
- Một bảng `audit_log` nằm cùng DB, admin sản phẩm có quyền UPDATE/DELETE.
- Một shared service KMS key ký mọi log và mọi “chữ ký user”.
- Log chỉ giữ `resource_id`, không giữ revision hoặc bản chụp nội dung.
- Lúc gửi webhook, worker không đối chiếu tenant/registration đã được phê duyệt.
- Provider trả `HTTP 200` được báo cáo là “đối tác đã đọc và đồng ý”.
- Khi audit bị lỗi, tất cả endpoint tiếp tục hoạt động không có durable fallback.
- Team muốn lưu mọi raw body, auth header và user IP vô thời hạn để “chống chối bỏ”.

### 22.2. Nhiệm vụ

1. Phân loại **mức bằng chứng tham khảo A/B/C/D** cho từng action; giải thích không chọn mức cao cho mọi thao tác.
2. Vẽ data flow từ **principal/intent/approval/commit/outbox/evidence store/verifier** cho action cấp role admin.
3. Đề xuất một **evidence schema** vừa đủ cho hành động cấp role và export dữ liệu.
4. Nêu **ít nhất tám đường tấn công hoặc lỗi** trong thiết kế ban đầu.
5. Phân biệt bằng chứng **người dùng chấp thuận**, **service thực thi**, **đối tác nhận**.
6. Đề xuất cách quản lý user identity, delegation, break-glass và separation of duties.
7. Thiết kế bảo vệ log trước admin DB, đồng thời hạn chế quyền/retention của audit reader.
8. Đề xuất cơ chế binding `actor–action–resource–revision–intent digest–expiry` cho phê duyệt thanh toán.
9. Viết **tám test âm tính, hai test fault injection, một test long-term verification**.
10. Lập hồ sơ **residual risk**: thiết bị user bị chiếm, key compromise, audit omissions và ràng buộc pháp lý chưa xác minh.

### 22.3. Gợi ý mức bảo đảm

| Hành động | Mức tham khảo | Bằng chứng |
|---|---|---|
| Đổi theme | A | Authenticated account, preference changed, audit cơ bản |
| Sửa tên dashboard | A/B | Object version, actor, old/new value hoặc digest, commit |
| Cấp role admin | C | Strong confirmation/SoD theo policy, target role/scope, protected audit |
| Export nhiều PII ra vendor mới | C | Recipient account, scope, approval, data contract, result |
| Break-glass đổi production IAM | C, có thể cao hơn theo threat model | Actor thật, reason/ticket, diff, checkpoint và review độc lập |
| Phê duyệt thanh toán giá trị lớn | C/D tùy yêu cầu cụ thể | Transaction-bound approval, stronger signing/timestamp khi cần |
| Webhook provider | Mức phụ thuộc event | Service identity, event ID, payload digest, provider response/receipt theo protocol |

Đây không phải kết luận pháp lý hay quy trình bắt buộc cho mọi tổ chức; nó giúp nhóm **đề xuất và bảo vệ lựa chọn** trước design review.

### 22.4. Những rủi ro cần chỉ ra

- `actor_id` tự khai có thể giả danh người khác.
- Shared KMS service key chỉ chứng minh **dịch vụ ký**, không chứng minh một cá nhân đã ký.
- Audit lưu cùng DB có quyền UPDATE/DELETE nên dễ bị insider chỉnh.
- Không có revision/digest khiến approval áp vào nội dung đã đổi.
- Session-only login không phản ánh mức xác thực theo giao dịch.
- Shared team credentials không thể quy trách nhiệm cá nhân rõ.
- Webhook sai tenant có thể gửi dữ liệu đến người nhận không được cấp.
- HTTP 200 không chứng minh bên nhận là con người đã đồng ý.
- Audit outage làm hành động quan trọng không còn chứng cứ.
- Log raw credential/PII vô thời hạn gây rủi ro riêng tư.
- Không có kiểm tra completeness giữa DB commit và audit.
- Chữ ký có thể bị replay nếu không bind nonce/intent/expiry.

### 22.5. Một evidence schema tối giản cho role grant

~~~json
{
  "schema": "role.grant.evidence.v1",
  "operation_ref": "op-19",
  "actor_ref": "Orchid/user-7",
  "actor_type": "human",
  "tenant_ref": "Orchid",
  "target_ref": "Orchid/user-9",
  "requested_action": "member:grant_role",
  "new_role": "admin",
  "target_version_before": 4,
  "target_version_after": 5,
  "approval_ref": "approval-92",
  "authorization_policy_ref": "member-policy-v8",
  "intent_digest": "DIGEST_OF_CANONICAL_GRANT",
  "result": "COMMITTED",
  "operation_time_ref": "server-event-time",
  "evidence_checkpoint_ref": "checkpoint-32"
}
~~~

**Lưu ý:** `DIGEST_OF_CANONICAL_GRANT` và các reference chỉ là placeholder minh họa trong dữ liệu mẫu, không phải kết quả hash/chữ ký thật. Một triển khai cần thuật toán, canonicalization version, thông tin kiểm chứng và bảo vệ nguồn nội dung tương ứng.

### 22.6. Test gợi ý

| Scenario | Tiêu chí pass |
|---|---|
| User body tự nhận là tenant owner | Actor thực dùng từ identity, không phải body |
| Role không đúng quyền nhưng ký hợp lệ | Authorization từ chối |
| Approver v2, resource đã v3 | Không cấp role/không thực thi stale approval |
| Admin DB sửa audit record | Tamper detection hoặc storage policy từ chối |
| Audit collector bị lỗi khi cấp admin | Không mất durable evidence bắt buộc |
| HMAC do cả sender/receiver cùng giữ | Report không coi là chữ ký cá nhân độc lập |
| Queue webhook bị replay | Không gửi duplicate effect ngoài hợp đồng |
| Evidence export tenant Orchid | Không lộ audit Maple |
| KMS signer bị disabled | Fail theo policy, không trust-all |
| Old certificate rotation | Verifier kiểm được bằng metadata lịch sử |
| Provider chỉ trả 200 | Không khẳng định người nhận đã đọc/chấp thuận |

### 22.7. Tiêu chí đánh giá lời giải

Lời giải tốt phải nêu rõ **một verifier có thể khẳng định điều gì, dựa trên nguồn nào, với giả định nào và điểm không chắc chắn nào**. Việc chỉ bổ sung `signed=true` vào JSON hoặc log “user clicked approve” không chứng minh được những claim đó.

## 23. Quy trình review kiến trúc, triển khai và vận hành

### 23.1. Trước khi viết code

1. **Liệt kê hành động có khả năng tranh chấp:** payment, role grant, export PII, ký hợp đồng, release, break-glass.
2. **Xác định claim cần chứng minh:** nguồn gốc, nội dung được xác nhận, việc nhận, thời điểm hay kết quả thực thi.
3. **Mô tả attacker capabilities:** user dishonest, session theft, insider admin, service compromise, key theft.
4. **Chọn assurance tier tương xứng** với hậu quả, thời gian lưu và khả năng xác minh độc lập.
5. **Vẽ trust boundary** từ identity, UI, policy, domain, audit, KMS, archive đến verifier.
6. **Thiết kế evidence schema** gắn với actor, action, resource, tenant, intent revision, result và source.
7. **Chọn cơ chế integrity**: log protection, append-only, signature, checkpoint, independent timestamp theo nhu cầu.
8. **Tách quyền** signer, domain admin, log admin, investigator và retention control.
9. **Quy định custody và privacy**: metadata nào cần, ai được xem, bao lâu, cách export/redact.
10. **Định nghĩa failure contract** khi audit/KMS/timestamp/proxy hoặc external provider không khả dụng.

### 23.2. Review code và API

| Review point | Dấu hiệu cần kiểm tra |
|---|---|
| Actor source | Có lấy actor từ request body/header thay vì identity trusted? |
| Request/commit separation | Có log thành công trước commit? |
| Audit durability | Có khoảng trống DB commit thành công nhưng event không durable? |
| Version binding | Approval có gắn content revision/digest, tenant, resource, purpose không? |
| Signature scope | User key hay service key? Verifier kết luận đúng loại claim không? |
| Canonicalization | Bytes được ký có được định nghĩa, versioned và tái tạo nhất quán không? |
| Key custody | Có ai gọi sign không cần approval hoặc thao tác ngoài purpose không? |
| Admin/impersonation | Audit ghi initiating actor và effective subject riêng chưa? |
| Redaction | Có log plaintext secret/raw authorization tokens không? |
| Error/fallback | Khi audit/key lỗi có fail-open trên action rủi ro cao không? |
| Long-term verification | Có giữ key/cert/timestamp/revocation metadata đúng thời hạn không? |
| Coverage | Batch/worker/maintenance/admin routes có cùng nghĩa vụ audit không? |

### 23.3. CI/CD và kiểm thử tích hợp

Một release gate có thể bao gồm:

- Unit test canonicalization, digest, schema và event version.
- Integration test domain transaction + outbox + audit collector.
- Negative authn/authz/SoD và transaction binding.
- Key signing permission và verification tests với test keys.
- Tamper/sequence gap/checkpoint anchor tests.
- Fault injection sau commit, trước audit publish và khi KMS lỗi.
- Workflow revoke, account recovery, impersonation và delegated approval.
- Evidence export/retention/tenant isolation tests.
- Test chứng cứ được giữ đủ để verifier kiểm chứng sau rotation/migration.
- Review thông tin được phép lưu vào log, trace và error response.

**Không cần chạy một hệ thống PKI đầy đủ cho mọi unit test.** Nhưng với action yêu cầu bằng chứng cao, cần integration test đủ để kiểm chứng boundary thực và chính sách ký hiệu lực.

### 23.4. Vận hành và giám sát

Các tín hiệu có ích:

- Chênh lệch giữa số committed mutations và durable audit/outbox events.
- Audit ingestion lag, missing sequence, retry và dead-letter growth.
- Thay đổi retention lock, policy WORM, key grant hoặc signing-key version.
- Lần dùng break-glass hoặc impersonation bất thường.
- Tần suất key signing và verify failure ngoài dự kiến.
- Thất bại timestamp/time synchronization.
- Evidence export từ các scope nhạy cảm.
- Tăng đột biến về action bị phủ nhận/tranh chấp hoặc approval stale.

**Chỉ cảnh báo dựa trên sự bất thường đã định nghĩa, không mặc định coi mọi lời khiếu nại là hành vi gian lận.** Evidence cần được xem xét cùng bối cảnh, không dùng một log đơn lẻ để suy diễn thiếu căn cứ về một cá nhân.

### 23.5. Runbook khi có tranh chấp

1. Ghi nhận claim tranh chấp, operation/reference và phạm vi dữ liệu được phép điều tra.
2. Giữ nguyên bản gốc, checkpoint, key usage log và provider receipt theo retention/incident policy.
3. Xác minh **identity source, delegated actor và enrollment/key history**.
4. Tái tạo canonical intent/content snapshot đã phê duyệt.
5. Kiểm signature/hash chain, timestamp và sự nhất quán của audit.
6. Đối chiếu DB commit, outbox, worker/job, provider outcome.
7. Đánh giá token/session/device compromise, role revoke và clock skew.
8. Báo rõ **điều được chứng minh, điều chưa được chứng minh và mức độ tin cậy**.
9. Duy trì chain of custody khi export/chia sẻ hồ sơ.
10. Thực hiện khắc phục, điều chỉnh quyền/key/logging và bài học phòng ngừa.

### 23.6. Mẫu Architecture Decision Record (ADR)

~~~text
Decision:
  Role grant cấp admin dùng mức xác nhận giao dịch mạnh;
  thao tác preference dùng audit cơ bản.

Claim:
  Chứng minh hệ thống đã nhận và commit đúng role grant intent
  dưới actor đã xác thực, có approver độc lập theo policy.

Threat model:
  Account takeover, stale approval, DB admin audit tampering,
  service key misuse, tenant crossing.

Controls:
  Authn + step-up theo ngưỡng; object/resource policy; SoD;
  intent digest + version; atomic commit/outbox; protected audit;
  key IAM scoped và periodic independent checkpoint.

Evidence:
  Actor, effective subject, tenant, target, intent/version,
  authorization decision, committed result, checkpoint ref.

Retention:
  Theo policy/hợp đồng cụ thể được data/security owner phê duyệt.

Failure behavior:
  Audit bắt buộc không durable -> không COMMITTED.
  Signer unavailable -> deferred/denied theo assurance contract.

Residual risk:
  Device compromise, service code compromise trước audit,
  key compromise và khác biệt giữa xác nhận kỹ thuật/pháp lý.

Validation:
  Negative tests, fault injection, independent verifier,
  key rotation và evidence export/custody drill.
~~~

### 23.7. Điều kiện chấp nhận trước production

Hãy yêu cầu người sở hữu hệ thống **chứng minh bằng bằng chứng**, không chỉ trả lời “có logging”:

- Hành động quan trọng luôn có intent/commit/result chain đầy đủ trong test.
- Không có đường mutation bypass audit khi điều kiện bắt buộc.
- Không thể giả `approved_by` hoặc actor/tenant bằng body.
- Evidence có integrity under stated attacker capabilities.
- Key/identity có scope và lifecycle rõ.
- Bên điều tra được cấp quyền có thể verify độc lập theo yêu cầu.
- Privacy/retention không bị bỏ qua.
- Runbook có phương án khi key/audit/time system lỗi.

## 24. Checklist cuối: non-repudiation ở mức phù hợp

- [ ] Đã xác định những hành động thực sự cần bằng chứng chống chối bỏ cao.
- [ ] Đã viết rõ claim cần chứng minh: nguồn gốc, ý định, nhận, thời điểm hay kết quả.
- [ ] Mức assurance dựa trên rủi ro, không mặc định mọi click cần ký số.
- [ ] Threat model gồm người dùng, account takeover, insider admin, service và key compromise.
- [ ] Phân biệt authentication, authorization, integrity, accountability và non-repudiation.
- [ ] Actor được lấy từ nguồn identity đáng tin, không từ field client tự khai.
- [ ] Có tenant/resource/action scope và phân biệt initiated/effective/delegated actor.
- [ ] Với approval quan trọng, nội dung hiển thị gắn với canonical intent/digest/version.
- [ ] Có kiểm tra version/state tại commit để tránh WYSIWYS/TOCTOU mismatch.
- [ ] Step-up authentication hoặc user signing được sử dụng theo mức rủi ro đã chọn.
- [ ] Không xem OTP, TLS, bearer token hoặc HMAC như user signature độc lập nếu không có protocol tương ứng.
- [ ] Phân biệt chữ ký do service tạo và chữ ký do user key thực hiện.
- [ ] Key enrollment, custody, recovery, rotation, revocation và compromise được quản lý.
- [ ] Không hardcode private key hoặc cấp KMS sign mọi payload cho mọi worker.
- [ ] Canonicalization, domain separation, thuật toán và schema version được công bố rõ.
- [ ] Signature/digest được kiểm đúng bytes và expected signer/purpose.
- [ ] Evidence ghi actor, action, resource, tenant, intent, decision, committed result và operation reference cần thiết.
- [ ] Event “attempt”, “approved”, “committed” và “provider executed” không bị gộp thành một kết quả giả.
- [ ] Audit event quan trọng liên kết durable với business commit (outbox hoặc tương đương).
- [ ] Có kiểm tra audit completeness/gap; không chỉ kiểm hash của event đã ghi.
- [ ] Evidence log được bảo vệ trước sửa/xóa theo năng lực attacker đã nêu.
- [ ] Nếu cần, checkpoint/hash root được lưu hoặc ký ở miền độc lập.
- [ ] Service tạo event không tự có quyền xóa/chỉnh toàn bộ audit history.
- [ ] Timestamp có nguồn, sai số và thứ tự logic được hiểu đúng.
- [ ] Với chứng cứ dài hạn, có verification metadata về key/certificate/revocation/timestamp.
- [ ] Từng event chỉ giữ dữ liệu cần chứng minh, không log raw token/private key/OTP.
- [ ] Audit reader/export được phân quyền theo tenant và case scope.
- [ ] Đã xác định retention, deletion, redaction và chain-of-custody workflow.
- [ ] Khi audit/KMS/timestamp lỗi không tự hạ cấp những hành động yêu cầu bằng chứng bắt buộc.
- [ ] Có test giả actor, sai quyền, approval stale, replay, tampered event, missing event và insider admin.
- [ ] Có test outbox crash/retry, provider outcome, worker idempotency và key rotation.
- [ ] Có exercise kiểm chứng evidence bundle sau migration và audit export.
- [ ] Đã ghi rõ residual risks và không tuyên bố giá trị pháp lý khi chưa xác định yêu cầu áp dụng.
- [ ] Có ADR/design review, owner, build/config, chứng cứ kiểm thử và kế hoạch ứng phó tranh chấp.

**Kết luận:** **Non-repudiation ở mức phù hợp** không phải là “bật logging”, “thêm chữ ký” hoặc “lưu mọi dữ liệu mãi mãi”. Đó là khả năng tạo một **chuỗi bằng chứng đáng tin và kiểm chứng được** về **ai hoặc dịch vụ nào đã đưa ra một ý định cụ thể, trên nội dung và phiên bản nào, được quyền gì, và kết quả nào thực sự đã xảy ra**. Độ mạnh của bằng chứng phụ thuộc vào xác thực danh tính, quyền, khóa, presentation, integrity, thời gian, custody và tính đầy đủ của event. Bằng cách chọn assurance theo rủi ro, bảo vệ audit trước insider, giữ dữ liệu vừa đủ và ghi nhận giới hạn chứng cứ, hệ thống thực hiện nguyên tắc **Accountability** mà không làm tăng quá mức độ phức tạp, chi phí và bề mặt rò rỉ dữ liệu.
