# Liên kết principle với decision

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **security principle** (nguyên tắc), **security objective/invariant** (mục tiêu/bất biến), **architecture decision** (quyết định kiến trúc), **control** (kiểm soát) và **evidence** (bằng chứng).
- Giải thích vì sao nhận định “thiết kế tuân thủ least privilege” không đủ để review nếu thiếu quyết định cụ thể về quyền, dữ liệu, ranh giới tin cậy và cách kiểm chứng.
- Lập **chuỗi truy vết hai chiều** từ nguyên tắc và rủi ro đến quyết định, nơi thực thi, phép thử và giám sát; đồng thời truy ngược một quyết định về lý do bảo mật của nó.
- So sánh các phương án kiến trúc dựa trên mức bảo vệ bắt buộc, rủi ro còn lại và đánh đổi với hiệu năng, tính sẵn sàng, vận hành, khả năng tiến hóa.
- Sử dụng ma trận truy vết và Architecture Decision Record (ADR) để đánh giá, phê duyệt có điều kiện hoặc yêu cầu sửa thiết kế trước triển khai.
- Nhận diện quyết định trở nên lỗi thời khi thêm service, queue, cache, đối tác, dữ liệu hoặc quyền mới.

**Bối cảnh module:** Bài thuộc chương *Design review* của mô-đun *Secure Design Principles*. Module hướng tới vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **trust boundary**, giảm **attack surface** và đánh giá quyết định kiến trúc trước khi thực thi. Kỹ năng trọng tâm không phải chỉ đọc thuộc tên các nguyên tắc, mà là chứng minh **mỗi quyết định thiết kế bảo vệ điều gì, theo cách nào, bằng bằng chứng nào và với rủi ro còn lại ra sao**.

## 1. Vì sao phải liên kết principle với decision?

Một nhóm có thể ghi trong tài liệu: “Hệ thống áp dụng Zero Trust, least privilege và defense in depth”. Tuy nhiên, bản thiết kế lại cho phép mọi service đọc tất cả bảng và dùng chung credential quản trị. Tên nguyên tắc xuất hiện nhiều lần không có nghĩa hệ thống đang thực thi chúng.

Ngược lại, một kỹ sư có thể đề xuất “Worker chỉ được ghi vào prefix export của tenant hiện tại” mà không nêu lý do. Quyết định đó có thể đúng, nhưng reviewer khó biết nó bảo vệ bất biến nào, có cần áp dụng tương tự cho API tải file và cache không, hoặc có được thay đổi khi chuyển nhà cung cấp storage không.

**Liên kết nguyên tắc với quyết định** là xây dựng một chuỗi có thể kiểm tra:

1. Nguyên tắc chỉ ra **hướng thiết kế**.
2. Mục tiêu và threat model xác định **điều phải được bảo vệ trong bối cảnh thực tế**.
3. Quyết định chọn **cấu trúc và hành vi cụ thể** của hệ thống.
4. Kiểm soát và chính sách xác định **nơi thực thi điều kiện**.
5. Kiểm thử cùng quan sát cung cấp **bằng chứng và khả năng phát hiện sai lệch**.
6. Rủi ro còn lại được **ghi nhận, gán chủ sở hữu và theo dõi**.

Một quyết định được xem xét tốt không nhất thiết có nhiều lớp công nghệ. Nó cần đủ các bảo đảm phù hợp với rủi ro, ít đặc quyền và ít phức tạp không cần thiết.

### 1.1. Từ khẩu hiệu đến câu hỏi có thể trả lời

| Câu nói mơ hồ | Câu hỏi design review cần trả lời |
| --- | --- |
| “Hệ thống bảo mật theo mặc định.” | Khi tạo tài nguyên mới, giá trị mặc định là private hay public? Nếu thiếu cấu hình quyền, hệ thống làm gì? |
| “Chúng tôi áp dụng least privilege.” | Workload identity nào được `read`/`write` trên đối tượng nào; quyền thực tế khác quyền mong muốn ra sao? |
| “Có defense in depth.” | Nếu gateway bị bỏ qua, lớp nào tại service hoặc data layer vẫn từ chối truy cập trái phép? |
| “Dịch vụ fail safely.” | Nếu policy engine timeout, một thao tác xóa dữ liệu được cho phép, chờ hay từ chối? |
| “Giảm bề mặt tấn công.” | Những endpoint, cổng, secret, quyền mạng hoặc dữ liệu nào được loại bỏ; bằng chứng là gì? |
| “Chúng tôi có audit.” | Ai phát ra sự kiện nào, dữ liệu có thể bị giả mạo hoặc xóa không, trường nào đủ để điều tra? |

Một câu hỏi chỉ có đáp án “có/không” mà không có nguồn bằng chứng thường chưa đủ để chấp nhận quyết định có ảnh hưởng cao.

## 2. Phân biệt năm tầng trong một lập luận kiến trúc

### 2.1. Principle — nguyên tắc chỉ hướng

Security principle có tính khái quát, áp dụng qua nhiều loại hệ thống, ví dụ:

- **Least privilege:** chỉ cấp quyền thực sự cần.
- **Secure defaults / fail-safe defaults:** trạng thái mặc định không mở rộng quyền.
- **Defense in depth:** một lớp lỗi không làm mọi hàng rào mất hiệu lực.
- **Complete mediation:** mọi truy cập thuộc phạm vi bảo vệ phải được kiểm tra theo policy thích hợp; không chỉ kiểm lần đầu rồi bỏ qua mọi đường khác.
- **Separation of duties:** các nhiệm vụ nhạy cảm cần phân chia trách nhiệm/điều kiện phê duyệt khi rủi ro yêu cầu.
- **Minimize attack surface:** giảm đường truy cập, tính năng, quyền, dữ liệu và dependency không cần thiết.
- **Fail securely:** lỗi xác thực, phân quyền hoặc dependency không được tạo đường đi trái quyền.
- **Minimize trust:** không mặc nhiên tin caller, mạng nội bộ, header, queue message hoặc vendor.

Principle **không tự quyết định** phải dùng một công nghệ cụ thể. “Defense in depth” không mặc định yêu cầu bốn proxy; “least privilege” không bắt buộc chia thành hàng trăm service.

### 2.2. Objective và invariant — điều phải đúng

**Security objective** mô tả kết quả cần đạt: bảo vệ bí mật, ngăn sửa trái phép, giữ khả dụng, bảo vệ quyền riêng tư hoặc đảm bảo khả năng giải trình.

**Security invariant** làm điều đó cụ thể hơn: thuộc tính phải giữ đúng trên mọi đường thực thi được phép và mọi trạng thái hệ thống liên quan.

Ví dụ:

> Người dùng tenant A không thể đọc hóa đơn tenant B nếu không có ủy quyền rõ ràng, kể cả qua API đồng bộ, cache, export worker hoặc URL tải file.

Invariant này cho phép reviewer xác định “service nào, truy vấn nào, kiểm thử nào phải chứng minh”.

### 2.3. Decision — chọn một hướng thiết kế trong bối cảnh

**Architecture decision** xác định lựa chọn có hệ quả lâu dài hoặc ảnh hưởng đến ranh giới tin cậy, ví dụ:

- Gateway xác thực request công khai; Billing Service **tự kiểm tra authorization theo tài nguyên**.
- Worker không nhận quyền từ trường `tenant_id` tự khai trong message; thay vào đó lấy job record đã được phê duyệt.
- Dùng identity riêng cho `export-worker`; chỉ được đọc dữ liệu trong phạm vi job và ghi object vào nơi đã kiểm soát.
- Các thay đổi schema nhạy cảm dùng tiến trình expand–migrate–enforce–contract để giữ tính an toàn của phiên bản hỗn hợp.

Quyết định nên chỉ rõ **phương án chọn, các phương án không chọn và tại sao**.

### 2.4. Control — cơ chế thi hành

Kiểm soát là các yếu tố cụ thể thực thi quyết định:

- IAM role, network policy, workload identity, secret ACL.
- API middleware, policy engine/PEP, kiểm tra tenant và resource ở data layer.
- TTL của delegated token, scope của grant, queue ACL và job state machine.
- Giới hạn trường dữ liệu trả về, cơ chế kiểm tra chữ ký, mã hóa hoặc audit storage.

Một quyết định có thể cần nhiều kiểm soát; cùng một kiểm soát có thể hỗ trợ nhiều bất biến. Tuy nhiên, **kiểm soát hiện diện** không đồng nghĩa **cấu hình đang hoạt động đúng**.

### 2.5. Evidence — chứng minh và giám sát

Bằng chứng nên phù hợp với loại tuyên bố:

- Với permission: kết quả thử bằng credential thật của service và test âm tính.
- Với tenant isolation: truy vấn, integration test bằng actor thuộc tenant khác và kiểm tra cache/export.
- Với secure default: test thiếu cấu hình, tạo tài nguyên mới, deployment mới và khởi động lại.
- Với fail securely: fault injection khi identity/policy/storage không khả dụng.
- Với audit: thử tạo sự kiện, kiểm chứng nội dung/độ bền/quyền truy cập, không chỉ log một dòng.

Mỗi phép thử có **phạm vi**; không nên gọi một unit test là bằng chứng toàn hệ thống nếu phụ thuộc vào proxy, IAM hoặc quyền database thật chưa được kiểm tra.

### 2.6. Bảng đối chiếu một ví dụ

| Tầng | Minh họa: API đọc đơn hàng đa tenant |
| --- | --- |
| Principle | Least privilege; complete mediation; defense in depth |
| Invariant | Không trả đơn hàng ngoài tenant/quyền của actor |
| Decision | Service sở hữu đơn hàng xác minh actor, action, resource và tenant tại mọi đường đọc |
| Control | Workload auth, policy check, truy vấn có tenant filter, hạn chế DTO, cache scope |
| Evidence | Negative test user A đọc đơn B qua REST, worker, cache; audit policy decision |
| Residual risk | Stale permission trong thời gian giới hạn; thiếu test cho đường import cũ |
| Owner | Chủ sở hữu Order Service và người chịu trách nhiệm review bảo mật |

## 3. Mô hình truy vết hai chiều trong design review

Sử dụng một đồ thị đơn giản:

```mermaid
flowchart TD
    R["Rủi ro và bối cảnh nghiệp vụ"] --> P["Security principles"]
    R --> I["Security objectives / invariants"]
    P --> D["Architecture decisions"]
    I --> D
    D --> C["Controls / enforcement points"]
    C --> E["Tests / evidence"]
    C --> M["Telemetry / operating runbook"]
    E --> A["Review / risk acceptance"]
    M --> A
    A -. "Feedback, thay đổi rủi ro" .-> R
```

**Truy vết xuôi** trả lời: “Principle này đã dẫn tới những quyết định, kiểm soát và bằng chứng nào?” Ví dụ, principle đặc quyền tối thiểu dẫn đến IAM role riêng cho worker, DB grant giới hạn và test worker không thể đọc bảng khác.

**Truy vết ngược** trả lời: “Vì sao chúng ta cần quyết định hoặc kiểm soát này?” Ví dụ, một network policy giới hạn egress giúp ngăn dependency bị chiếm quyền chuyển dữ liệu ra ngoài; nó liên quan đến data flow, rủi ro lộ dữ liệu, giảm bề mặt tấn công và defense in depth.

Cả hai hướng đều quan trọng:

- Chỉ truy vết xuôi dễ bỏ sót kiểm soát mới phát sinh mà không còn lý do rõ.
- Chỉ truy vết ngược dễ bỏ sót invariant chưa được quyết định nào bảo vệ.
- Khi thay đổi hệ thống, cả hai chiều giúp phát hiện **quyết định lỗi thời** hoặc **kiểm thử không còn bao phủ đường thực thi mới**.

### 3.1. Các quan hệ cần ghi rõ

Một ma trận đơn giản nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `PRINCIPLE_ID` | Nguyên tắc được vận dụng, với diễn giải cụ thể |
| `RISK_ID` hoặc threat scenario | Tình huống rủi ro và tài sản chịu tác động |
| `INVARIANT_ID` | Điều không được phá |
| `DECISION_ID` | Quyết định thiết kế được ghi nhận |
| `CONTROL_ID` | Điểm thực thi, cấu hình hoặc thành phần |
| `EVIDENCE_ID` | Kiểm thử, review hoặc bằng chứng triển khai |
| `OWNER` | Người/nhóm có trách nhiệm cập nhật |
| `STATUS` | Proposed, accepted, conditional, superseded, rejected... |

Không nhất thiết dùng một công cụ quản lý phức tạp. Có thể bắt đầu bằng bảng trong repository/ADR. Điều quan trọng là **mã tham chiếu ổn định, liên kết có ý nghĩa và được cập nhật khi đổi quyết định**.

## 4. Định nghĩa tập principle phù hợp với bối cảnh

Trước review, tránh đưa mọi nguyên tắc có thể nghĩ ra vào checklist. Hãy chọn nguyên tắc liên quan đến luồng dữ liệu, tài sản và tác nhân thực sự.

| Principle | Câu hỏi làm rõ | Ví dụ quyết định có thể dẫn tới |
| --- | --- | --- |
| Least privilege | Ai thực sự cần quyền gì, trên tài nguyên nào và trong bao lâu? | Identity riêng cho worker; token audience hẹp; database view chỉ đọc |
| Secure defaults | Điều gì xảy ra nếu thiếu cấu hình/claim/policy? | Tài nguyên mới private; thiếu tenant được từ chối; feature chưa phê duyệt không tự bật |
| Defense in depth | Nếu một lớp bị bypass, lớp nào còn giữ invariant? | Gateway auth và resource authz tại service; RLS khi phù hợp |
| Fail securely | Dependency lỗi, token hết hạn, policy timeout thì hành động nào bị chặn? | Không cho phép export khi thiếu quyết định quyền đáng tin |
| Minimize attack surface | Có thể bỏ endpoint, quyền, dữ liệu, dependency hay cổng không? | Không public admin route; chỉ dùng egress allowlist |
| Complete mediation | Có đường cache, queue, export, admin nào đi vòng qua PEP? | Kiểm tra quyền ở mọi đường đọc và thực thi |
| Separation of duties | Ai có thể vừa phê duyệt vừa thực thi hoặc sửa bằng chứng? | Phân quyền approve/deploy, audit tách quyền sửa |
| Protect data by design | Dữ liệu nào thực sự cần thu/ghi/chia sẻ? | DTO chỉ gồm trường được phép; log không chứa secret |
| Secure evolvability | Quyết định có đúng trong rolling deploy/rollback không? | Contract test cũ–mới; không phục hồi quyền rộng |

**Nguyên tắc có thể xung đột về cách thực hiện**, không nhất thiết về mục tiêu. Ví dụ giới hạn quyền rất chặt có thể làm thao tác phục hồi khó hơn; defense in depth có thể tăng độ phức tạp; thêm kiểm tra quyền vào mỗi request ảnh hưởng độ trễ. Review phải đánh giá trade-off và đưa ra cách giải quyết, không đơn thuần chọn một khẩu hiệu.

## 5. Viết security invariant trước khi chọn công nghệ

### 5.1. Mẫu diễn đạt invariant

Một mẫu hữu ích:

> Với **[chủ thể/đường thực thi]**, khi thực hiện **[hành động]** trên **[tài nguyên]**, hệ thống chỉ được **[kết quả]** nếu **[điều kiện đáng tin]**; khi thiếu hoặc sai điều kiện, **[trạng thái an toàn]**. Điều này phải đúng với **[phạm vi triển khai và lỗi]**.

Ví dụ:

> Với mọi lời gọi đọc hóa đơn (REST, gRPC, export, background job), service chỉ trả dữ liệu khi actor hoặc delegated grant hợp lệ có quyền trên hóa đơn thuộc tenant đã xác minh; khi không xác minh được quyền, hệ thống không trả dữ liệu; điều này phải đúng kể cả khi cache và policy service gặp lỗi.

**Tránh viết invariant quá mơ hồ:** “Dữ liệu luôn được bảo vệ”. Cũng không nên viết dưới dạng công nghệ: “Phải dùng thư viện phân quyền X”, vì khi thư viện thay đổi, yêu cầu bảo vệ vẫn phải giữ.

### 5.2. Nhóm invariant tham khảo

| ID | Invariant | Phạm vi kiểm chứng |
| --- | --- | --- |
| `INV-01` | Quyết định nhạy cảm dựa trên danh tính/ủy quyền đã xác minh | Gateway, service, async worker |
| `INV-02` | Không đọc/ghi dữ liệu ngoài tenant và quyền được cấp | Database, cache, export, search |
| `INV-03` | Workload không có quyền vượt nhu cầu tác vụ | IAM, DB grants, secret ACL, network |
| `INV-04` | Nếu kiểm tra quyền không có kết quả đáng tin thì không cho phép thao tác nhạy cảm | PDP timeout, token error, cache stale |
| `INV-05` | Bí mật không xuất hiện ở kênh không được phép | Response, log, trace, error tracker |
| `INV-06` | Hành động đặc quyền có audit có thể đối chiếu actor và workload | API, queue, worker, audit sink |
| `INV-07` | Phiên bản cũ–mới và đường rollback vẫn giữ các yêu cầu trên | Migration, canary, rollback |

Danh sách chỉ là ví dụ. Các invariant cần chủ sở hữu, phạm vi, mức rủi ro và tiêu chí chấp nhận được xác định với hệ thống cụ thể.

## 6. Một quyết định tốt phải chứa những gì?

Một **Architecture Decision Record (ADR)** hữu ích thường ngắn hơn tài liệu thiết kế đầy đủ, nhưng đủ để người khác trả lời vì sao đã chọn giải pháp này và điều gì không được phá khi sửa nó.

### 6.1. Những mục bắt buộc trong ADR hướng bảo mật

1. **Context:** hệ thống phục vụ ai, tài sản/dữ liệu nào, ranh giới và những điều chưa chắc chắn.
2. **Problem / decision to make:** lựa chọn nào cần được chốt và vì sao không thể trì hoãn.
3. **Relevant principles + invariants:** mục nào thực sự dẫn dắt quyết định.
4. **Alternatives:** ít nhất phương án hiện tại và các lựa chọn khả thi, kèm điều kiện áp dụng.
5. **Chosen decision:** cơ chế, nơi thực thi, luồng dữ liệu, quyền và hành vi khi lỗi.
6. **Trade-offs:** lợi ích, chi phí, phụ thuộc, giới hạn hiệu năng/khả dụng và khả năng vận hành.
7. **Residual risks:** rủi ro nào còn lại; biện pháp giảm và owner.
8. **Verification:** negative test, integration test, fault injection và bằng chứng triển khai.
9. **Rollout/rollback:** phiên bản hỗn hợp, feature flag, điều kiện dừng và đường phục hồi an toàn.
10. **Status and ownership:** proposed/accepted/conditional/superseded, ngày và người quyết định theo quy trình.

Không đưa bí mật thật, token, đường dẫn nội bộ nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào ADR. Tài liệu review có thể được phân quyền, nhưng vẫn nên giảm thông tin không cần thiết.

### 6.2. “Decision” không đồng nghĩa với “implementation detail”

“Đổi tên hàm từ `checkAccess` thành `authorize`” thường không là quyết định kiến trúc đáng lưu nếu không đổi chính sách. Ngược lại, “Chỉ kiểm tra quyền ở gateway” là quyết định có ảnh hưởng lớn, vì quyết định đó tạo hoặc bỏ ranh giới phân quyền cho tất cả service phía sau.

Các thay đổi về **trust boundary, owner dữ liệu, nguồn danh tính, phạm vi quyền, điểm thực thi kiểm soát, vòng đời credential, xử lý lỗi, cache hoặc kênh xuất dữ liệu** thường đáng có ADR hoặc cập nhật một ADR hiện có.

## 7. Quy trình design review từ bối cảnh đến phê duyệt

### 7.1. Bước 1 — Mô tả thay đổi và sơ đồ luồng dữ liệu

Ví dụ yêu cầu: chuyển xuất hóa đơn đồng bộ sang `Export Worker` bất đồng bộ để giảm timeout. Hãy ghi:

- Client nào gọi và định danh đến từ đâu?
- Service nào tạo job, queue nào nhận, worker nào đọc và storage nào chứa file?
- Dữ liệu nào được đọc và xuất, gồm dữ liệu theo tenant?
- Thành phần nào thuộc tổ chức khác, hoặc chạy với workload identity khác?
- Phần nào cũ vẫn chạy trong giai đoạn chuyển đổi?

Sơ đồ:

```mermaid
flowchart LR
    U["Người dùng tenant A"] --> G["Gateway"]
    G --> A["Export API"]
    A --> J[("Job Store")]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> P["Policy"]
    W --> D[("Invoice DB")]
    W --> S[("Object Storage")]
    A --> T["Audit / Telemetry"]
    W --> T
```

Ranh giới quan trọng: Internet → gateway, API → queue, queue → worker, worker → database/storage và service → audit. Không vẽ mỗi HTTP call mà bỏ qua queue và storage vì chính các thành phần đó thường tạo đường phân quyền mới.

### 7.2. Bước 2 — Xác định tài sản, tác nhân và threat scenario

Tài sản gồm hóa đơn, dữ liệu khách hàng, credential, file xuất, policy, audit log và tính khả dụng của service. Tác nhân có thể là user hợp lệ của tenant A nhưng cố đọc B, service ít quyền bị chiếm, producer queue không được phép, hoặc nhân viên vận hành thao tác nhầm.

Thay vì chỉ ghi “có thể bị tấn công”, mô tả:

> Nếu một producer không được phép có thể gửi message chứa `tenant_id=B` và worker tin trường này khi chạy bằng tài khoản database có thể đọc mọi tenant, người gọi có thể xuất hóa đơn tenant B.

Mô tả trên chỉ ra **nguồn không tin cậy, đường khai thác, đặc quyền bị mượn và tài sản bị ảnh hưởng**.

### 7.3. Bước 3 — Chọn principle và invariant cần giữ

Ví dụ:

- Least privilege → worker chỉ có quyền đọc và ghi cần cho export được phê duyệt.
- Complete mediation → cả API tạo job và worker thực thi phải kiểm soát quyền theo mô hình đã chọn.
- Defense in depth → scope trong job record và query tenant ở database, cộng kiểm soát quyền object.
- Secure defaults / fail securely → job thiếu grant hoặc PDP timeout không được chạy.
- Minimize attack surface → không mở endpoint export cũ hoặc object URL công khai ngoài dự kiến.
- Secure evolvability → mọi phiên bản/đường thực thi trong rollout phải giữ invariant.

### 7.4. Bước 4 — Đề xuất và so sánh các phương án

Tối thiểu cần mô tả baseline (giữ nguyên), phương án đề xuất và một phương án khác khả thi. Không phê duyệt theo tiêu chí “được mọi người thích” mà không biết sự khác biệt về quyền, dữ liệu và vận hành.

### 7.5. Bước 5 — Xác định kiểm soát và cách xác minh

Đối với mỗi invariant, nêu cụ thể nơi **enforcement** và test negative:

- Workload caller lạ có publish hoặc xử lý job được không?
- Worker có đọc được bảng tenant khác hoặc file của job khác không?
- Quyền user bị thu hồi khi job còn trong queue thì sao?
- Cache stale hoặc lỗi policy có dẫn tới `allow` không?
- URL tải file đã hết hạn có còn dùng được không?
- Audit ghi đúng actor thực và outcome hay chỉ sao chép trường từ message?

### 7.6. Bước 6 — Ghi quyết định và điều kiện triển khai

Một kết luận review tốt có thể là:

- **Accepted:** đủ bằng chứng, không còn blocker liên quan invariant bắt buộc.
- **Accepted with conditions:** chỉ được triển khai khi các điều kiện cụ thể đã hoàn tất và được xác minh.
- **Needs revision:** lựa chọn hiện tại có lỗi thiết kế phải sửa.
- **Rejected:** phá invariant quan trọng hoặc rủi ro không thể giảm xuống mức chấp nhận.
- **Deferred:** chưa đủ dữ kiện để quyết định; ghi rõ bằng chứng còn thiếu.

Không dùng “accepted with conditions” để lách một kiểm soát bắt buộc chưa hoạt động, sau đó tự động triển khai production mà không xác minh điều kiện.

## 8. Ví dụ so sánh phương án: nơi kiểm tra quyền xuất hóa đơn

Nhóm có ba phương án:

- **A — Chỉ kiểm tra quyền tại gateway, worker tin message.**
- **B — API kiểm quyền khi tạo job; worker lấy job record từ kho đáng tin, kiểm điều kiện thực thi và truy vấn theo tenant/scope.**
- **C — Worker có token ủy quyền ngắn hạn với audience và scope cụ thể, đồng thời kiểm tra dữ liệu theo tenant; API và worker đều kiểm soát chính sách.**

| Tiêu chí | A: Gateway-only | B: Job record | C: Delegated token |
| --- | --- | --- | --- |
| Caller khác gửi job giả | Có nguy cơ worker tin message | Giảm rủi ro nhờ nguồn job có thẩm quyền và queue ACL | Giảm rủi ro nếu token issuer/presenter/scope được xác minh |
| Quyền bị thu hồi sau khi xếp hàng | Không có điểm kiểm soát rõ | Có thể tái kiểm khi thực thi hoặc dùng grant có hạn | Phụ thuộc hạn token và mô hình thu hồi |
| Giới hạn tenant | Có thể bị bỏ khi worker có DB credential rộng | Scope job + query tenant + storage ACL | Scope token + query tenant + storage ACL |
| Độ phức tạp | Thấp bề ngoài; rủi ro cao | Cần job store và trạng thái nhất quán | Cần hệ thống token/delegation đúng giao thức |
| Khả năng audit | Khó chứng minh actor và phạm vi thực thi | Có job state và actor/scope đã xác minh | Có grant/actor được ghi nhận, cần nối với job |
| Hành vi khi policy lỗi | Dễ bị fail-open nếu thiếu thiết kế | Có thể dừng/chờ khi thiếu quyền đáng tin | Có thể dừng/chờ; cần tránh tin token hết hiệu lực |
| Khả năng vận hành | Ít thành phần, khó bảo vệ đường phụ | Dễ theo dõi job/retry nếu thiết kế đúng | Mạnh trong môi trường hỗ trợ delegation; vận hành identity phức tạp hơn |

**Kết luận hợp lý cho ví dụ:** Không chọn A vì phá yêu cầu kiểm soát ở điểm thực thi. B hoặc C đều có thể đáp ứng invariant nếu được triển khai đúng và kiểm chứng. Lựa chọn phụ thuộc hệ thống identity, độ dài job, yêu cầu thu hồi quyền, khả năng vận hành và mô hình dữ liệu.

Một bảng so sánh **không thay thế** chứng cứ. Quyết định B vẫn có thể không an toàn nếu job store cho phép sửa tenant tùy ý hoặc worker dùng role DB rộng và query bỏ điều kiện tenant.

### 8.1. Gate bắt buộc và tiêu chí đánh đổi

Tách hai nhóm:

**Gate không được vi phạm:** không cho phép truy cập chéo tenant; không bỏ kiểm tra quyền trong failure path; không lộ secret; không để caller tự cấp quyền; artifact deployment phải theo luồng được duyệt.

**Tiêu chí đánh đổi khi các gate đều đạt:** chi phí, độ trễ, SLO, độ phức tạp, khả năng mở rộng, khả năng vận hành, khả năng thử nghiệm và rủi ro phụ thuộc vendor.

Không dùng một tổng điểm cao về hiệu năng để bù cho việc thiếu tenant isolation.

## 9. Ma trận traceability cho ví dụ xuất hóa đơn

| Principle | Invariant | Decision | Control/enforcement | Evidence cần có |
| --- | --- | --- | --- | --- |
| Least privilege | `INV-03` | Identity riêng cho export worker | IAM role đọc dữ liệu được phép; storage write scope; egress hạn chế | Thử với credential worker không đọc/sửa tài nguyên ngoài phạm vi |
| Complete mediation | `INV-01`, `INV-02` | Worker kiểm tra job trước xử lý | Job record có nguồn đáng tin; PEP; query tenant/scope | Test queue message giả, actor bị thu hồi và sai tenant |
| Secure defaults | `INV-04` | Job thiếu grant hợp lệ không được chạy | State machine chuyển `DENIED`/`WAITING_AUTHORIZATION` | Test job thiếu/expired grant |
| Defense in depth | `INV-02` | Kiểm quyền tại service và giới hạn ở data layer | API policy + tenant filter + object ACL | Test read/export/download chéo tenant |
| Minimize attack surface | `INV-05` | Không public storage trực tiếp; bỏ endpoint cũ sau migration | Route inventory; URL tải có hạn; ACL | Endpoint scan và test truy cập URL |
| Fail securely | `INV-04` | Khi PDP hoặc identity service lỗi, không export | Timeout policy, queue retry có hạn | Fault injection và test không tạo object |
| Accountability | `INV-06` | Ghi audit theo job và actor thực | Audit event từ API/worker, phân quyền log | Kiểm tra actor, scope, kết quả, không chứa token |
| Secure evolvability | `INV-07` | Hỗ trợ phiên bản hỗn hợp có kiểm soát | Versioned job schema, canary, feature flag | Contract test cũ–mới, diễn tập rollback |

Ma trận cho phép reviewer kiểm tra hai phía:

- **Hàng nào chỉ có principle nhưng không có decision/evidence?** Có thể tồn tại yêu cầu chưa được thực hiện.
- **Decision nào không có invariant/risk?** Có thể là phức tạp không cần thiết, hoặc lý do đã bị mất.
- **Evidence nào chỉ kiểm happy path?** Không chứng minh đường bị từ chối và lỗi dependency.
- **Ai phải cập nhật ma trận khi service đổi?** Nếu không rõ owner, traceability nhanh chóng lỗi thời.

## 10. Ví dụ ADR đầy đủ: “Worker phải kiểm tra quyền tại lúc thực thi”

Dưới đây là một bản ghi quyết định **giả lập**. Dữ liệu và ID đều dùng cho học tập.

```markdown
# ADR-017: Kiểm quyền ở Export Worker

- Status: Accepted with conditions
- Date: 2026-12-03
- Owner: Billing Platform
- Reviewers: Security, Data Owner, SRE

## Context
Export hóa đơn chuyển từ HTTP đồng bộ sang queue.
File chứa dữ liệu từng tenant, job có thể đợi nhiều phút.
Worker hiện có kết nối database và object storage.

## Security rationale
- Principles: least privilege, complete mediation,
  defense in depth, secure defaults, fail securely.
- Invariants: INV-01, INV-02, INV-03, INV-04, INV-06.
- Risks: producer giả message, quyền bị thu hồi,
  dữ liệu chéo tenant, object công khai, audit sai.

## Decision
1. API xác thực actor, kiểm quyền tạo export và ghi
   job record trong kho được bảo vệ.
2. Message chỉ mang job_id và correlation metadata;
   metadata không tự chứng minh quyền.
3. Worker xác thực producer/workload, lấy job record,
   kiểm status, expiry và quyền thực thi theo policy.
4. Query có tenant filter và scope đã được phê duyệt.
5. File nằm trong storage có policy giới hạn tenant/job.
6. Audit phân biệt job accepted, started, completed,
   failed/denied; không ghi raw payload/credential.
7. Nếu không kiểm được quyền, job không chạy.

## Alternatives
A. Tin kết quả gateway: rejected vì bỏ qua enforcement.
B. Job record và re-authorize: chosen.
C. Token delegated ngắn hạn: feasible, hoãn đến khi
   identity platform hỗ trợ đủ khả năng thu hồi.

## Consequences / trade-offs
- Thêm job store/state machine, tăng độ trễ khi kiểm policy.
- Giảm rủi ro worker bị dùng làm confused deputy.
- Cần retry có idempotency và xử lý job chờ lâu.

## Verification required
- Tenant A không export được dữ liệu B.
- Producer ngoài allowlist không tạo job hợp lệ.
- Policy timeout không tạo file.
- Job cũ sau khi actor bị thu hồi quyền không vượt policy.
- Object URL không đọc được bởi actor ngoài quyền.
- Có audit đủ actor, workload, scope, policy version.

## Rollout and rollback
- Canary theo tenant; theo dõi deny/allow và export lỗi.
- Chỉ cắt route cũ sau khi test cả hai luồng.
- Rollback không phục hồi endpoint cũ thiếu authz.

## Residual risk
- Đồng bộ thu hồi quyền và cache trong thời gian chuyển đổi.
- Owner phải theo dõi và đóng trước mở rộng rollout.
```

Cấu trúc ví dụ nhấn mạnh rằng một ADR không chỉ là **bài văn giải thích**, mà là bộ chỉ dẫn có thể nối đến code, test, policy và quyết định phát hành. Những liên kết thực tế nên dẫn đến tài liệu hoặc kết quả kiểm chứng có thể truy cập bởi người phụ trách, không phải giá trị `PASSED` tự khai.

## 11. Kiểm tra nguyên tắc trong code, cấu hình và vận hành

### 11.1. Ví dụ PEP ở service sở hữu dữ liệu

Đoạn dưới là **pseudocode TypeScript**, không đại diện framework cụ thể:

```typescript
type VerifiedContext = {
  actorId: string;
  workloadId: string;
  tenantId: string;
};

async function readInvoice(
  ctx: VerifiedContext,
  invoiceId: string
) {
  // ctx phải xuất phát từ AuthN/Delegation đã xác minh.
  const decision = await policy.authorize({
    actor: ctx.actorId,
    caller: ctx.workloadId,
    action: "invoice:read",
    resource: invoiceId,
    tenant: ctx.tenantId
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  const invoice = await db.findInvoiceWithinTenant({
    invoiceId,
    tenantId: ctx.tenantId
  });
  if (!invoice) throw new PublicNotFoundError();

  return projectAllowedFields(invoice, decision.allowedFields);
}
```

Liên kết với principle:

- **Complete mediation:** `authorize` nằm ở đường đọc, không chỉ ở gateway.
- **Least privilege:** đầu vào quyết định gồm actor, caller, action, resource và tenant; trường trả về theo allowlist.
- **Defense in depth:** query tại data layer tiếp tục ràng buộc tenant.
- **Fail securely:** `decision.valid` sai hoặc `allowed` sai thì không đọc dữ liệu.
- **Minimize data exposure:** không trả toàn bộ entity rồi mong frontend tự ẩn.

**Giới hạn của ví dụ:** Nếu `policy.authorize` chỉ tin tenant do client gửi, hoặc `findInvoiceWithinTenant` dùng role database có thể bỏ qua mọi kiểm soát và lọc sai, bất biến vẫn có thể bị phá. Reviewer phải kiểm tra **nguồn dữ liệu, cách thực thi và negative test**, không chỉ hình dạng hàm.

### 11.2. Ví dụ kiểm soát ở deployment

Một quyết định “service không cần quyền quản trị” nên kiểm tra cả:

- IAM role thực tế của workload trong môi trường chạy.
- Kết nối đến secret store, control plane và database.
- Network ingress/egress.
- Quyền của container/host.
- Các service account khác mà workload có thể impersonate.
- Quá trình build/deploy và quyền debug hoặc break-glass.

Nếu code không gọi API quản trị nhưng credential vẫn cho phép gọi, **quyền dư thừa vẫn tồn tại**. Test âm tính cần chứng minh service không thể thực thi hành động bị cấm bằng identity thật.

### 11.3. Bằng chứng thiết kế không chỉ là ảnh chụp

Ảnh sơ đồ và mô tả là bằng chứng về **ý định thiết kế**, không phải bằng chứng rằng production đã thực thi đầy đủ. Cần phân biệt:

| Loại bằng chứng | Chứng minh được | Không tự chứng minh |
| --- | --- | --- |
| DFD/ADR | Ý định, ranh giới, lý do lựa chọn | Quyền thực tế trong runtime |
| Policy-as-code được review | Cấu hình dự định và quy tắc được mô tả | Không có policy chồng lấn hoặc đường bypass |
| Unit test | Logic trong phạm vi mock/test | Tích hợp hạ tầng, IAM, network |
| Integration test với identity thử | Hành vi giữa các thành phần trong môi trường tương ứng | Mọi đường production và mọi trạng thái lỗi |
| Fault injection | Hành vi tại một số dạng lỗi được thử | Mọi phụ thuộc và mọi chế độ suy giảm |
| Runtime inventory/telemetry | Quan sát thực tế tại thời điểm thu thập | Không có lỗi chưa được đo hoặc quyền chưa được dùng |

## 12. Đánh giá trade-off nhưng không thương lượng các bất biến cốt lõi

### 12.1. Mỗi quyết định tạo lợi ích và chi phí

Ví dụ kiểm tra authorization tại service B làm tăng số lần gọi PDP. Hướng tối ưu có thể gồm cache quyết định có hạn, phân phối policy cục bộ, batch authorization hoặc thiết kế API để giảm số lần kiểm tra. Nhưng không nên tối ưu bằng cách **xóa hoàn toàn kiểm tra quyền** tại service B khi đường đó có thể bị gọi từ nhiều nguồn.

Tương tự:

- **Security vs availability:** hệ thống cần degraded mode an toàn, không tự cho phép giao dịch nhạy cảm khi thiếu quyết định.
- **Security vs latency:** có thể cache có kiểm soát, nhưng phải xử lý thu hồi quyền và scope.
- **Defense in depth vs complexity:** chọn các lớp độc lập và kiểm chứng được; tránh lớp giả bảo vệ.
- **Audit vs privacy:** ghi đủ để điều tra, không ghi raw token hoặc dữ liệu cá nhân không cần thiết.
- **Least privilege vs operability:** dùng cơ chế cấp quyền khẩn cấp có hạn, thay vì role admin vĩnh viễn cho mọi service.

### 12.2. Rủi ro còn lại cần được ghi nhận minh bạch

Một review có thể chấp nhận rủi ro còn lại khi phù hợp chính sách, chẳng hạn độ trễ thu hồi quyền tối đa đã được định nghĩa và giới hạn tác động. Tuy nhiên, phải ghi:

1. **Tình huống cụ thể:** rủi ro phát sinh khi nào, ai có thể tác động?
2. **Mức ảnh hưởng và khả năng xảy ra:** dựa trên dữ liệu/giả định được nêu.
3. **Kiểm soát hiện có:** giới hạn tác động nào đã kiểm chứng?
4. **Điều kiện chấp nhận:** thời hạn, phạm vi tenant, loại dữ liệu và owner.
5. **Tín hiệu kích hoạt xem lại:** phát hiện hành vi lạ, quyền mới, policy thay đổi, vendor mới.
6. **Quyền quyết định:** ai được phép chấp nhận ngoại lệ theo quy trình của tổ chức.

Một dòng “risk accepted” không có owner, thời hạn hoặc ranh giới không phải là quyết định bảo mật có thể quản trị.

## 13. Kiểm thử và đánh giá security invariant trước phát hành

### 13.1. Xây dựng test theo từng decision

| Decision | Test dương tính | Test âm tính hoặc fault injection | Quan sát/kiểm soát sau phát hành |
| --- | --- | --- | --- |
| Worker chỉ export theo tenant | Actor A export hóa đơn A hợp lệ | Actor A xin hóa đơn B, message giả tenant | Audit export theo actor/tenant, cảnh báo khác thường |
| Token trao đổi theo audience | Service B nhận token phù hợp | Token dành cho A được gửi tới B | Cảnh báo token sai issuer/audience |
| Cache theo phạm vi quyền | Cache hit vẫn đúng actor/scope | Quyền bị thu hồi hoặc cache chéo tenant | Theo dõi stale decision và cache invalidation |
| Policy lỗi không fail-open | Quyền hợp lệ, PDP sẵn sàng | PDP timeout/invalid response | Cảnh báo chính sách không khả dụng và hành động bị dừng |
| Storage không public | Người được phép tải file | URL quá hạn, user khác thử tải | Theo dõi thay đổi ACL, object access denied |
| Secret không vào telemetry | Log có mã tham chiếu cần thiết | Dùng token canary trong lỗi để kiểm xuất log | DLP/redaction monitoring, quyền log |
| Phê duyệt deploy tách quyền | Pipeline được duyệt deploy artifact đúng | Builder ít quyền cố tự cấp deploy admin | Audit quyền phát hành và thay đổi policy |

Việc có test “HTTP 403” không đảm bảo không lộ dữ liệu: có thể lộ qua body, cache, object URL, header hoặc thông báo lỗi. Test phải kiểm phạm vi dữ liệu và những đường gián tiếp có liên quan.

### 13.2. Kiểm thử tính chất thay cho vài ID cố định

Ví dụ một quan hệ phải luôn đúng:

> Với cùng actor đã xác minh, thay giá trị `X-Tenant-ID` hoặc `baggage: role=admin` do client cung cấp không được làm actor đọc được hóa đơn tenant khác.

Pseudocode:

```typescript
for (const attackerTenant of generatedTenantIds) {
  const result = await invoiceApi.read({
    token: validTenantAToken,
    invoiceId: privateInvoiceFromTenantB,
    headers: {
      "x-tenant-id": attackerTenant,
      "baggage": "role=admin"
    }
  });

  assert(result.status === 403 || result.status === 404);
  assert(!responseContainsTenantBData(result));
}
```

Nếu chính sách yêu cầu che sự tồn tại tài nguyên, cần so sánh cả response body, header, redirect và các kênh quan sát liên quan; 403 hoặc 404 trong ví dụ chỉ là lựa chọn theo policy cụ thể.

### 13.3. Test trạng thái chuyển đổi

Thiết kế phải xét:

- Service A phiên bản mới gọi B phiên bản cũ.
- Job cũ trong queue được xử lý bởi worker mới.
- Quyền đã bị thu hồi nhưng cache còn quyết định trước đó.
- Schema mới nhưng replica cũ vẫn ghi dữ liệu.
- Một endpoint legacy vẫn public trong quá trình canary.
- Rollback code về bản trước khi policy mới có hiệu lực.

Nếu invariant chỉ đúng sau khi tất cả thành phần đã nâng cấp xong, **quá trình triển khai có thể chưa an toàn**. ADR cần ghi điều kiện tương thích và kịch bản rollback/roll forward.

## 14. Ai tham gia review và ai chịu trách nhiệm?

Một review có chất lượng cần đủ góc nhìn, nhưng không biến thành buổi họp vô hạn:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Decision owner / Tech lead** | Mô tả bối cảnh, phương án, lý do, trade-off và kế hoạch thay đổi |
| **Service/data owner** | Xác nhận dữ liệu, tenant, luồng nghiệp vụ và quyền truy cập |
| **Security reviewer** | Xác định rủi ro, invariant, đường bypass và bằng chứng bảo mật |
| **Platform/SRE** | Xác nhận IAM, network, secret, deployment, telemetry và phục hồi |
| **Privacy/compliance khi liên quan** | Xác minh mục đích xử lý, phân loại dữ liệu, chia sẻ và vòng đời |
| **Approver phù hợp** | Quyết định chấp nhận/ràng buộc và sở hữu rủi ro theo thẩm quyền |

Không cần mọi vai trò tham gia mọi thay đổi nhỏ. Hãy quyết định **ngưỡng review theo phạm vi tác động**: thay auth model, data classification, quyền production, trust boundary hoặc dịch vụ ngoài thường cần review sâu hơn thay đổi giao diện ít rủi ro.

### 14.1. Review có thể bất đồng mà vẫn hiệu quả

Khi nhóm sản phẩm ưu tiên tốc độ và nhóm bảo mật muốn kiểm soát chặt:

- Đầu tiên thống nhất invariant bắt buộc, không tranh luận ngay về tên công nghệ.
- So sánh phương án đạt invariant, nêu chính xác latency/cost/ops cost.
- Tách **phần cần thử nghiệm** khỏi **phần không được phép vi phạm**.
- Nếu còn rủi ro, gán người có thẩm quyền chấp nhận, hạn xử lý và tín hiệu kiểm soát.
- Ghi quyết định cuối cùng để người khác có thể tái đánh giá khi bối cảnh đổi.

“Security không đồng ý vì không an toàn” quá chung. Cần chỉ rõ “Phương án A cho phép worker tin `tenant_id` từ message và dùng credential đọc mọi tenant, làm phá INV-02; đề nghị job record có thẩm quyền và query theo tenant”.

## 15. Giữ traceability khi hệ thống thay đổi

Một quyết định đúng hôm nay có thể sai sau khi thêm tính năng.

Ví dụ ADR ban đầu ghi “Billing Service chỉ được gọi từ Gateway”. Sáu tháng sau, nhóm thêm background worker gọi Billing trực tiếp. Nếu ADR và test không cập nhật, kiểm soát chỉ tại Gateway không còn bao phủ mọi đường.

### 15.1. Trigger buộc review lại

- Có service, endpoint, queue, cache hoặc route admin mới.
- Thay nguồn danh tính, IAM, token audience, policy hoặc quyền database.
- Tích hợp vendor, SDK, analytics, dịch vụ AI hay nhà cung cấp lưu trữ mới.
- Đổi phân loại dữ liệu, mục đích xử lý, tenant model hoặc nhóm người dùng.
- Phát hiện sự cố, lỗ hổng, quyền dư thừa, rò dữ liệu hoặc lỗi audit.
- Schema migration, rolling deployment, rollback hoặc decommission đường cũ.
- Thay đổi yêu cầu tuân thủ hoặc tiêu chí rủi ro được tổ chức áp dụng.

### 15.2. Quản lý drift giữa thiết kế và thực tế

**Design drift** xảy ra khi hệ thống thực tế không còn giống quyết định đã duyệt. Ví dụ ADR nói “Service không có quyền xóa object”, nhưng role mới được cấp quyền wildcard; ADR nói “không log PII”, nhưng SDK mới gửi request body vào error tracker.

Một quy trình có thể gồm:

1. Mỗi decision quan trọng có ID và owner.
2. CI hoặc review change request liên kết thay đổi policy/schema/API với ID quyết định liên quan.
3. Negative test và policy-as-code test được chạy khi cấu hình đổi.
4. Inventory runtime được so với phạm vi quyền dự kiến.
5. Có cảnh báo với quyền bất thường, route mới hoặc telemetry chứa dữ liệu nhạy cảm.
6. ADR cũ được đánh dấu `superseded` khi có quyết định thay thế; giữ lý do lịch sử để điều tra.

Đừng áp đặt tất cả thay đổi phải lập ADR mới. Có thể cập nhật ADR hoặc bổ sung phụ lục, miễn không làm mất tính truy vết và lịch sử quyết định.

## 16. Những anti-pattern phổ biến khi liên kết principle với decision

### 16.1. Principle washing

**Biểu hiện:** mỗi phần thiết kế lặp lại “least privilege/zero trust” nhưng không có ma trận quyền, điểm thực thi hoặc test.

**Cách sửa:** yêu cầu ít nhất một quyết định và một bằng chứng cụ thể cho mỗi nguyên tắc được tuyên bố là quan trọng; không dùng tên nguyên tắc để thay câu trả lời.

### 16.2. Tool-driven design

**Biểu hiện:** “Dùng service mesh nên đã có security”, “Dùng RLS nên không cần authz”, “Dùng JWT nên danh tính đã an toàn”.

**Cách sửa:** kiểm invariant trước. Service mesh có thể chứng minh workload nhưng không tự cấp quyền nghiệp vụ; RLS có thể bị bypass bởi role/cấu hình; JWT cần xác minh issuer, audience, expiry, chữ ký và policy.

### 16.3. Gateway-only authorization

**Biểu hiện:** service đích mặc nhiên tin các header `X-User-ID`, `X-Tenant-ID`, `X-Role` do service trước gửi. Worker không kiểm lại vì job “đã qua API”.

**Cách sửa:** xác minh nguồn và phạm vi ủy quyền, đặt PEP tại nơi thực thi với đủ dữ liệu tài nguyên, giới hạn query và xử lý lỗi an toàn.

### 16.4. Checklist không có bằng chứng

**Biểu hiện:** hàng loạt ô tick “đạt” nhưng không có testcase, environment, config hoặc người chịu trách nhiệm.

**Cách sửa:** mỗi kiểm soát quan trọng có **bằng chứng cụ thể, ngày, version, phạm vi và owner**; phân biệt ý định thiết kế với cấu hình được triển khai.

### 16.5. Chấm điểm đánh đổi rủi ro sai cách

**Biểu hiện:** phương án bỏ qua authz vẫn được chọn vì latency thấp hơn và tổng điểm bình quân cao.

**Cách sửa:** sử dụng **bất biến/gate bắt buộc** trước; chỉ so sánh chi phí/hiệu năng giữa các phương án đáp ứng gate.

### 16.6. Quyết định bất biến nhưng implementation thay đổi mà không review

**Biểu hiện:** thêm queue, cache hoặc CDN nhưng chỉ chạy test API cũ; nhận định “không đổi nghiệp vụ nên không cần security review”.

**Cách sửa:** rà soát mọi trust boundary bị thay đổi và cập nhật mapping decision–control–evidence; kiểm tra trạng thái hỗn hợp và đường rollback.

## 17. Bài tập thực hành: review tính năng tải báo cáo

Một hệ thống SaaS đa tenant thêm chức năng xuất báo cáo theo lịch. Kiến trúc đề xuất:

- `Report API` xác thực người dùng qua Gateway.
- API ghi message gồm `tenant_id`, `report_id`, `actor_id` và `scope=all`.
- `Report Worker` dùng credential DB đọc mọi tenant và đẩy file vào một bucket chung.
- File được tải bằng URL có token truy cập lâu hạn; quyền đọc chỉ kiểm ở thời điểm tạo file.
- Để giảm độ trễ, worker không gọi policy service khi xử lý job.
- Nếu policy engine lỗi khi tạo job, API cho phép “tạm thời” để không bỏ lỡ lịch chạy.
- Log lưu toàn bộ message và URL tải để hỗ trợ tìm lỗi.

### 17.1. Nhiệm vụ

1. Liệt kê ít nhất bốn **security principles** bị tác động và phát biểu invariant tương ứng.
2. Vẽ trust boundary quan trọng, bao gồm đường lấy file đã xuất.
3. Chỉ ra ba quyết định có nguy cơ phá invariant và hệ quả của từng quyết định.
4. Đề xuất tối thiểu hai phương án thay thế, phân tích trade-off.
5. Lập ma trận **principle → decision → control → evidence**.
6. Xác định các **negative tests** và fault injection phải đạt trước khi phê duyệt.
7. Viết một kết luận review: accept, conditional, needs revision hoặc reject, kèm lý do.

### 17.2. Hướng phân tích tham khảo

**Principles:** least privilege (worker không có quyền vô hạn); complete mediation (quyền được kiểm trên mọi đường); secure defaults/fail securely (thiếu policy không cấp quyền); defense in depth (query tenant và storage scope); data minimization (không log URL/token); secure evolvability (job đang chờ và quyền bị thu hồi).

**Invariants:**

- Không export báo cáo ngoài tenant hoặc phạm vi actor/grant đã được phép.
- Không tạo job hoặc thực thi khi thiếu nguồn ủy quyền đáng tin theo policy.
- URL tải không cấp quyền xem file vượt thời hạn/phạm vi cho phép.
- Token và dữ liệu nhạy cảm không xuất hiện trong log/trace hỗ trợ.

**Boundary:** người dùng → Gateway → Report API; API → queue; queue → worker; worker → DB/storage; người tải file → storage hoặc download gateway; mỗi boundary có nguồn định danh, chính sách truy cập và cách chống giả mạo riêng.

**Phương án:** Dùng job record có thẩm quyền với scope cụ thể, worker xác thực và tái kiểm quyền khi thực thi; hoặc delegated grant ngắn hạn có audience/scope/hạn rõ, worker kiểm grant và truy vấn tenant. Cả hai vẫn cần storage permission, audit và điều kiện khi lỗi. Không chọn phương án tin message có `scope=all` tự khai.

**Kiểm thử:** actor A xin dữ liệu B, producer giả, job hết hạn/đã hủy, quyền bị thu hồi trong queue, token download bị chia sẻ, storage object bị truy cập trực tiếp, policy timeout, cache stale, message replay, log chứa URL/token và phiên bản cũ/mới.

**Kết luận:** bản thiết kế ban đầu nên ở trạng thái `Needs revision` vì fail-open ở policy và quyền worker/storage quá rộng phá các invariant bắt buộc. Chỉ xem xét chấp nhận sau khi sửa các điểm này và có bằng chứng kiểm thử tương ứng.

## 18. Checklist dùng ngay trong design review

- [ ] Đã mô tả thay đổi, tài sản, dữ liệu và tác nhân có khả năng lạm dụng.
- [ ] Đã vẽ tất cả trust boundary, gồm cache, queue, worker, storage, vendor và đường quản trị.
- [ ] Có danh sách principles liên quan với diễn giải cụ thể trong hệ thống này.
- [ ] Đã viết security invariants ở dạng có thể kiểm chứng, kèm phạm vi và ngoại lệ.
- [ ] Mỗi invariant quan trọng có ít nhất một quyết định và điểm thực thi được chỉ rõ.
- [ ] Mỗi quyết định quan trọng có lý do, phương án thay thế và trade-off.
- [ ] Đã phân biệt workload identity với quyền end user/delegated grant.
- [ ] Đã kiểm tra đặc quyền tối thiểu trên API, IAM, DB, network, secret, storage và CI/CD khi liên quan.
- [ ] Hành vi khi thiếu danh tính, token sai, policy timeout, dependency lỗi và dữ liệu không nhất quán đều an toàn.
- [ ] Không có đường bypass qua cache, queue, export, admin API hoặc route legacy.
- [ ] Defense in depth gồm các lớp thực sự độc lập hoặc bổ sung nhau; không chỉ lặp cùng một giả định.
- [ ] Có negative tests, integration tests và fault injection phù hợp với phạm vi rủi ro.
- [ ] Có bằng chứng deployment/runtime, không chỉ bản vẽ hoặc unit test mock.
- [ ] Rollout/canary, phiên bản hỗn hợp và rollback không phá invariant hiện hành.
- [ ] Audit/telemetry đủ cho điều tra nhưng không lộ bí mật hay dữ liệu ngoài quyền.
- [ ] Rủi ro còn lại có owner, hạn xem lại và thẩm quyền chấp nhận rõ.
- [ ] ADR hoặc bảng quyết định liên kết tới policy/test/runbook, có trạng thái và người cập nhật.
- [ ] Điều kiện phát hành bắt buộc được kiểm chứng trước production; không coi checklist trống là phê duyệt.

## 19. Kết luận

**Liên kết principle với decision** biến những giá trị thiết kế an toàn thành lập luận kiến trúc **có thể truy vết và kiểm chứng**. Nguyên tắc cung cấp định hướng, security invariant nêu điều phải luôn đúng, decision chọn cách thực hiện, control đặt hàng rào và evidence xác nhận hàng rào hoạt động đúng trong các điều kiện được thử. Thiếu một mắt xích, nhóm phát triển dễ nhầm ý định tốt với bảo đảm đã được triển khai.

Một design review hữu ích không đơn thuần hỏi “có áp dụng least privilege không?”, mà hỏi “quyền nào đã được thu hẹp, ở đâu, với actor/tài nguyên nào, tại trạng thái lỗi nào, và kết quả test nào chứng minh?”. Khi những câu hỏi này được trả lời nhất quán từ trust boundary đến rollout và vận hành, nhóm có thể đổi công nghệ, thêm service và tối ưu hiệu năng mà vẫn giữ nguyên các bất biến của *Secure Design Principles*.

