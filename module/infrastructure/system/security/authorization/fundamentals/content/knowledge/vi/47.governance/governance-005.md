# Risk acceptance: chấp nhận rủi ro phân quyền có kiểm soát

Một doanh nghiệp phát hiện một thành phần của hệ thống phân quyền chưa đạt tiêu chuẩn mong muốn. Đội kỹ thuật đề xuất “tạm chấp nhận rủi ro” để tiếp tục vận hành. Câu nói này chỉ có giá trị quản trị khi xác định rõ **rủi ro nào**, **ảnh hưởng đến ai**, **còn biện pháp bảo vệ nào**, **ai có thẩm quyền quyết định**, **đến khi nào**, và **điều gì khiến quyết định phải được xem xét lại**.

Nếu “risk accepted” được dùng như lý do bỏ kiểm tra tenant, owner hoặc quyền cấp đối tượng, một sự cố kỹ thuật có thể trở thành lỗ hổng **BOLA/IDOR** hoặc truy cập chéo tenant. Chấp nhận rủi ro là một **quyết định chịu trách nhiệm với rủi ro còn lại**, không phải một trạng thái `ALLOW` trong hệ thống authorization.

Bài thuộc chương **Governance** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Người học kết hợp quản trị rủi ro với mô hình **subject–action–resource–context**, RBAC/ABAC, quyền theo đối tượng và tenant, cưỡng chế ở server, quản lý chính sách, audit và kiểm thử các đường vượt quyền.

## 1. Risk acceptance là gì và không phải là gì?

**Risk acceptance (chấp nhận rủi ro)** là quyết định có thẩm quyền cho phép tổ chức **tạm thời hoặc trong phạm vi xác định** tiếp tục chịu một mức **rủi ro còn lại (residual risk)** sau khi đã đánh giá rủi ro, các biện pháp kiểm soát đang có và các phương án xử lý.

Ví dụ phù hợp để cân nhắc: sự kiện kiểm toán từ chối truy cập ở một luồng rủi ro thấp có thể đến dashboard chậm trong một khoảng ngắn, nhưng **vẫn được ghi bền vững** và có cảnh báo khi độ trễ vượt ngưỡng. Tổ chức có thể đánh giá rủi ro phát hiện chậm, đưa ra thời hạn khắc phục và phê duyệt một ngoại lệ vận hành có giới hạn.

Ví dụ **không nên được hợp thức hóa bằng một dòng “đã chấp nhận”**: API cho phép một editor sửa tài liệu của người khác ở tenant khác chỉ vì dịch vụ PDP không phản hồi. Ở đây **ranh giới phân quyền cơ bản đã mất**; cần chặn thao tác, cô lập đường lỗi và khắc phục, không dùng hồ sơ rủi ro để biến DENY thành ALLOW.

### Các khái niệm dễ nhầm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Threat** (mối đe dọa) | Điều gì có thể gây hại? | Caller dùng ID của tài liệu thuộc user khác |
| **Vulnerability/control gap** | Điều kiện yếu nào cho phép nguy cơ xảy ra? | Repository update thiếu kiểm tra `owner_id` |
| **Inherent risk** | Rủi ro trước khi tính các kiểm soát đang áp dụng là gì? | Khả năng sửa trái phép dữ liệu nhiều tenant |
| **Compensating control** | Biện pháp thay thế nào làm giảm khả năng/tác động? | Scoped SQL + negative integration tests |
| **Residual risk** | Sau các kiểm soát xác minh được, còn rủi ro gì? | Khả năng phát hiện sự kiện deny bị trễ |
| **Risk acceptance** | Ai đồng ý chịu residual risk trong điều kiện nào? | Owner phê duyệt rủi ro audit delay trong thời hạn |
| **Policy exception/waiver** | Tạm không đáp ứng một yêu cầu kiểm soát cụ thể như thế nào? | Chưa đáp ứng chỉ số delivery audit, có ngoại lệ được phê duyệt |
| **Authorization decision** | Chủ thể có được thực hiện action trên resource không? | PDP trả `ALLOW` hoặc `DENY` |

**Risk acceptance là một hồ sơ quản trị**, còn `ALLOW/DENY` là kết quả thực thi chính sách quyền trên một request. Hai kết quả không thay thế cho nhau.

## 2. Vì sao quản trị chấp nhận rủi ro cần thiết cho authorization?

Trong hệ thống thật, quá trình cải tiến quyền thường gặp nhiều giới hạn: dữ liệu ACL cũ chưa chuẩn hóa, policy engine được di chuyển theo từng service, độ trễ đồng bộ membership, thiếu telemetry ở một luồng legacy, hoặc một số công cụ chưa hỗ trợ kiểm soát mong muốn.

Không thể tuyên bố mọi rủi ro đều được triệt tiêu ngay. Nhưng cũng không thể cho mọi đội tự ghi “accepted” rồi bỏ qua trách nhiệm. Một quy trình rõ ràng giúp:

1. Không che giấu **lỗ hổng đang tồn tại** sau câu “chúng tôi đã biết”.
2. Xác định ai chịu trách nhiệm kinh doanh đối với tác động lên dữ liệu và người dùng.
3. So sánh xử lý ngay, tạm dừng chức năng, giảm phạm vi, thay đổi kiến trúc hoặc chấp nhận residual risk.
4. Buộc ngoại lệ có **scope, thời hạn, điều kiện giám sát và điểm dừng**.
5. Giữ bằng chứng để audit, điều tra sự cố, rà soát tuân thủ và học từ các lần chấp nhận trước.
6. Ngăn quá trình “gia hạn mãi” biến kiểm soát tạm thời thành tiêu chuẩn yếu hơn trong thực tế.

Quyết định chấp nhận rủi ro **không xóa bỏ** nghĩa vụ pháp lý, hợp đồng, bảo vệ dữ liệu cá nhân hay yêu cầu bảo mật bắt buộc. Nếu vượt thẩm quyền hoặc xung đột quy định, phải chuyển lên cấp có thẩm quyền/pháp chế và có thể phải ngừng luồng nghiệp vụ liên quan.

## 3. Chọn cách xử lý rủi ro, không mặc định phải chấp nhận

Trước khi xin chấp nhận, nhóm thực hiện nên trình bày các phương án:

| Chiến lược | Ý nghĩa | Ví dụ đối với authorization |
|---|---|---|
| **Avoid** (tránh) | Không thực hiện hoạt động tạo rủi ro | Tạm tắt export từ endpoint chưa có object-level check |
| **Mitigate** (giảm) | Thêm kiểm soát để giảm likelihood hoặc impact | Sửa scoped query, PEP, kiểm thử tenant/owner |
| **Transfer/share** (chuyển/chia sẻ) | Sắp xếp một phần hậu quả tài chính/trách nhiệm với bên khác nếu phù hợp | Hợp đồng bảo hiểm hoặc dịch vụ quản lý; không chuyển trách nhiệm bảo mật cốt lõi |
| **Accept** (chấp nhận) | Chịu residual risk trong thẩm quyền và giới hạn | Chấp nhận thời gian phát hiện deny audit trễ có kiểm soát |
| **Contain/stop pending remediation** | Chặn đường truy cập hoặc giới hạn phạm vi trong lúc sửa | Disable action high-risk khi PDP/PIP không thể xác minh quyền |

Một lựa chọn thường tốt hơn “để nguyên lỗ hổng”: **giảm bề mặt chức năng**. Ví dụ nếu chưa có thể áp dụng ACL cho endpoint batch export, tạm vô hiệu hóa batch export và vẫn giữ endpoint đọc object đã được bảo vệ. Việc mất một tính năng có thể là chi phí hợp lý hơn so với rò dữ liệu.

**Không nên nhầm khả năng chuyển rủi ro tài chính với quyền cho phép truy cập trái phép.** Bên thứ ba chịu một phần thiệt hại không làm thay đổi trách nhiệm cưỡng chế authorization của tổ chức.

## 4. Ranh giới tối thiểu không được bị “accept” bằng cách bỏ guard

Trong module phân quyền, có những bất biến phải được bảo vệ ngay cả khi có risk acceptance:

~~~text
No verified principal       -> không cấp quyền yêu cầu authentication
No active tenant membership  -> không tự cấp quyền tài nguyên tenant
Resource tenant mismatch     -> không vượt ranh giới tenant
Missing required attributes  -> không tự chuyển thành ALLOW
PDP/PIP unavailable          -> không tự động fail open
DENY decision                -> PEP không thực thi business mutation
No permission for action     -> không suy quyền từ một action khác
~~~

**Đây là các bất biến của thiết kế an toàn được học trong module**, không phải tuyên bố mọi hệ thống phải dùng cùng HTTP status, cùng RBAC hoặc không bao giờ có một luồng public. Một resource thực sự công khai được xử lý bởi **policy public rõ ràng**, không phải do ngoại lệ cho phép bỏ PEP.

Giới hạn của một hồ sơ chấp nhận:

- Không cấp thêm quyền cho principal trong IAM/RBAC bằng cách tự đặt trạng thái `accepted`.
- Không cho developer dùng flag `skipAuthorization` chỉ vì một ticket được duyệt.
- Không biến lỗi PDP thành ALLOW.
- Không áp dụng rủi ro của tenant A sang tenant B mà chưa có đánh giá, thẩm quyền và phạm vi.
- Không thay đổi quyền một cách âm thầm thông qua cache, worker hoặc API khác.

Nếu thật sự cần **thay đổi chính sách quyền**, đó là một **policy change** riêng: được đặc tả, review, kiểm thử, triển khai và audit như một thay đổi bảo mật. Risk acceptance không phải là cách đi vòng quy trình đó.

## 5. Đánh giá rủi ro gắn với subject–action–resource–context

Một đánh giá chỉ ghi “có lỗ hổng IAM” quá mơ hồ. Cần mô tả:

| Chiều | Cần ghi | Ví dụ |
|---|---|---|
| **Subject** | User, role, group, service principal, tenant membership nào | Editor active tenant A, worker export |
| **Action** | Read, update, delete, share, export, grant permission | `document.read`, `document.update` |
| **Resource** | Loại và phạm vi dữ liệu; tài sản bị ảnh hưởng | Private document, report, object storage |
| **Context** | Tenant, owner, status, ACL, assurance, thời gian, môi trường | Chỉ staging? Chỉ draft? Chỉ tenant A? |
| **Trust boundary** | Gateway, service, worker, PDP/PIP, repository, cache | Service đang tin header do client gửi |
| **Failure/abuse path** | Những bước tạo ra tác động | Đổi ID → API cập nhật bản ghi người khác |
| **Exposure** | Có ai có thể kích hoạt? Tần suất/điều kiện? | Internet, mạng nội bộ hay pipeline CI |
| **Impact** | Tính bí mật, toàn vẹn, sẵn sàng, tuân thủ | Lộ PII, mất dữ liệu, sai vai trò |
| **Existing controls** | Đang có kiểm soát nào **được chứng minh**? | SQL tenant scope, alert, audit |
| **Residual uncertainty** | Điều gì chưa biết? | Chưa có test worker retry trong failover |

Ví dụ `GET /tenants/A/documents/{id}` có thể hoạt động an toàn khi đọc một document nhưng endpoint `/export` dùng lại `id` mà không kiểm tra owner. Rủi ro không được đánh giá chỉ bằng tên service: cần xét **từng entrypoint và action thực tế**.

### Inherent risk và residual risk

Có thể dùng ma trận likelihood × impact để hỗ trợ ưu tiên. Một thang **minh họa**:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 | Hiếm, đòi nhiều điều kiện đặc biệt | Ảnh hưởng nhỏ, phục hồi đơn giản |
| 2 | Ít xảy ra, phạm vi hạn chế | Gián đoạn hoặc dữ liệu ít nhạy cảm |
| 3 | Có khả năng xảy ra theo một số kịch bản | Gián đoạn đáng kể hoặc ảnh hưởng dữ liệu |
| 4 | Dễ bị kích hoạt trong điều kiện thực tế | Ảnh hưởng nghiêm trọng nhiều user/tenant |
| 5 | Rất dễ xảy ra hoặc đã thấy tái diễn | Hậu quả rất nghiêm trọng/khó khắc phục |

Ví dụ rủi ro ban đầu được xếp likelihood 4, impact 5 và có điểm 20 theo **phép nhân thứ bậc minh họa**, sau khi có các kiểm soát đã được xác minh có thể được đánh giá lại. **Điểm số không phải xác suất khoa học**; không suy “20 nghĩa là xác suất 20%” hoặc dùng điểm trung bình để che hậu quả rất lớn.

Độ nhạy cảm dữ liệu, phạm vi tenant, khả năng khai thác, sự tồn tại đường bypass, tốc độ phát hiện, thời gian phơi nhiễm và giới hạn pháp lý đều ảnh hưởng đánh giá. Nếu bằng chứng yếu, ghi **uncertainty/confidence** thay vì giả định likelihood thấp.

## 6. Một hồ sơ risk acceptance cần những trường nào?

Một mẫu tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `riskId` | ID ổn định để tra cứu |
| `title` / `description` | Mô tả cụ thể control gap |
| `scope` | Service, môi trường, tenant/resource/action, phiên bản liên quan |
| `threatScenario` | Kịch bản gây hại có thể kiểm chứng |
| `assets/dataClassification` | Dữ liệu và độ nhạy cảm |
| `inherentRisk` | Rủi ro trước kiểm soát |
| `existingControls` | Kiểm soát hiện hữu và bằng chứng hoạt động |
| `compensatingControls` | Kiểm soát bù đắp, owner, nguồn kiểm chứng |
| `residualRisk` | Rủi ro còn lại được chấp nhận |
| `riskOwner` | Người chịu trách nhiệm rủi ro với nghiệp vụ |
| `approvals` | Người/cấp phê duyệt theo thẩm quyền |
| `acceptedAt` / `expiresAt` | Thời điểm chấp nhận và hết hạn |
| `reviewAt` | Ngày tái đánh giá trước hết hạn |
| `remediation` | Chủ xử lý, ticket, milestone và tiêu chí đóng |
| `triggers` | Sự kiện phải ngừng/chuyển cấp/xem xét lại |
| `monitoringEvidence` | Metric, dashboard, audit hoặc báo cáo |
| `status` | Proposed, accepted, expired, revoked, remediated |
| `decisionRationale` | Vì sao các phương án khác chưa phù hợp |

Một hồ sơ không có **người chịu trách nhiệm, hạn hết hiệu lực và phương án thoát** thường không phải risk acceptance có kiểm soát; đó chỉ là ghi nhận tồn tại của vấn đề.

**Phạm vi là thành phần đặc biệt quan trọng.** “Chấp nhận thiếu audit” khác rất nhiều so với “chấp nhận tối đa 10 phút độ trễ xuất hiện event deny rủi ro thấp trên dashboard trong môi trường X, event vẫn được ghi bền vững”.

## 7. Ai được quyền chấp nhận rủi ro?

Risk acceptance cần rõ thẩm quyền và **separation of duties**:

| Vai trò | Trách nhiệm phù hợp |
|---|---|
| **Engineering / control owner** | Xác định nguyên nhân, hiệu quả kiểm soát, thời gian sửa và bằng chứng |
| **Risk owner / business owner** | Chịu trách nhiệm tác động nghiệp vụ và quyết định trong mức thẩm quyền |
| **Security / risk function** | Thẩm định kịch bản, đo residual risk, yêu cầu kiểm soát và điều kiện giám sát |
| **Data owner / privacy / legal** | Đánh giá dữ liệu nhạy cảm, nghĩa vụ hợp đồng/pháp luật khi liên quan |
| **Approver có thẩm quyền** | Chấp thuận hoặc từ chối theo chính sách rủi ro đã ban hành |
| **Implementer / release owner** | Thực hiện hành động khắc phục, không tự mở rộng phạm vi ngoại lệ |
| **Independent reviewer / audit** | Kiểm tra chứng cứ, việc hết hạn/gia hạn và việc áp dụng quy trình |

Quy tắc mẫu: người phát hiện hoặc viết code **không tự chấp nhận** lỗ hổng do mình tạo. Một approver không có thẩm quyền đối với dữ liệu tenant B cũng không được tuyên bố chấp nhận tác động liên quan tenant B.

**“Security đã biết” không đồng nghĩa “risk owner đã phê duyệt”.** Cần phân biệt người được tham vấn, người đề xuất và người chấp nhận cuối cùng. Nếu mức rủi ro vượt ngưỡng được giao, phải chuyển cấp; không chia nhỏ ticket để hạ mức độ giả tạo.

## 8. Quy trình chấp nhận rủi ro theo vòng đời

~~~mermaid
flowchart TD
    A[Phát hiện control gap] --> B[Định nghĩa scope và threat scenario]
    B --> C[Đánh giá inherent risk và kiểm soát hiện hữu]
    C --> D{Có phương án khắc phục/giảm/tránh ngay?}
    D -->|Có| E[Khắc phục hoặc cô lập rủi ro]
    D -->|Chưa thể| F[Đánh giá residual risk và nghĩa vụ bắt buộc]
    F --> G{Trong ngưỡng chấp nhận & đúng thẩm quyền?}
    G -->|Không| H[Escalate / dừng chức năng / khắc phục]
    G -->|Có| I[Đề nghị timebox + compensating controls]
    I --> J{Independent review và approval?}
    J -->|Từ chối| H
    J -->|Duyệt| K[Register + triển khai kiểm soát + monitoring]
    K --> L{Trigger, expiry, thay đổi scope?}
    L -->|Có| M[Reassess / revoke / remediate]
    L -->|Không| N[Review định kỳ đến lúc closure]
    N --> L
~~~

### Bước 1 — Phát hiện và ghi nhận

Nguồn có thể là penetration test, policy diff, audit, incident, CI security test, review IAM, theo dõi `403/404`, hoặc kết quả rà soát PEP/PDP. Ghi mô tả tái hiện trên **môi trường được phép**, tránh đưa token, dữ liệu khách hàng thật hoặc hướng dẫn khai thác trái phép vào risk register.

### Bước 2 — Xác định tác động thực tế

Xác nhận dữ liệu và entrypoint ảnh hưởng, phân biệt lỗi về bảo mật với lỗi về observability/availability. Ví dụ authorization decision vẫn đúng nhưng log audit được chuyển tới dashboard chậm là rủi ro **phát hiện/chứng cứ**, không phải tự động là rủi ro **quyền truy cập trái phép**.

Nếu đã xảy ra truy cập trái phép, xử lý **incident** song song; không dùng hồ sơ chấp nhận về sau để thay cho điều tra, thông báo hoặc khắc phục cần thiết.

### Bước 3 — Chọn kiểm soát bù đắp có thể kiểm chứng

Compensating control phải giảm rủi ro theo một cơ chế cụ thể, ví dụ durable outbox, scoped repository, read-only isolation, monitoring và alert. “Team sẽ chú ý hơn” không phải kiểm soát kỹ thuật đủ rõ cho rủi ro cao.

Mỗi kiểm soát cần **owner**, phương pháp xác minh, điều kiện không còn hiệu quả và cách vận hành khi dependency lỗi.

### Bước 4 — Phê duyệt đúng thẩm quyền

Cấp phê duyệt dựa trên risk appetite và phân quyền nội bộ. Cần chữ ký/quyết định có thể kiểm tra thời điểm, rationale, bản đánh giá và điều kiện áp dụng. Việc tự thêm tên người duyệt trong một file do người đề nghị kiểm soát không đủ chứng minh đã được phê duyệt.

### Bước 5 — Theo dõi và kết thúc

Sau khi được duyệt, theo dõi thời hạn, trigger, action khắc phục, số lần gia hạn và residual risk. Khi hết hạn, ngoại lệ không còn hiệu lực; hệ thống cần **chặn việc tiếp tục dựa vào ngoại lệ**, chuyển xử lý/escalation và áp dụng biện pháp an toàn phù hợp.

Không nên tự động đóng ticket chỉ vì dashboard không báo lỗi mới. Cần có bằng chứng khắc phục, test hồi quy và xác nhận của người chịu trách nhiệm.

## 9. Case study: chấp nhận có thời hạn độ trễ gửi audit event

Một service phân quyền phát event `authorization.decision` cho các request đọc tài liệu. Event được ghi vào **durable outbox** trong storage có bảo đảm phù hợp, sau đó chuyển sang hệ audit/search. Khi tải cao, dashboard có thể nhận event chậm; thực thi phân quyền vẫn cần chính xác.

**Tình huống giả định**, không phải phê duyệt thực tế:

- Phạm vi: `document.read` trong một environment đã xác định; không gồm `admin.grant`, thay ownership, xóa tenant hoặc các action high-risk.
- Gap: dashboard đôi lúc nhận **event DENY** trễ so với mục tiêu nội bộ.
- Nguy cơ: người trực vận hành phát hiện hành vi dò ID hoặc tenant muộn hơn mong muốn.
- Kiểm soát đang có: PEP/PDP vẫn chặn DENY, DB giữ tenant/owner scope; event được ghi bền vững, có kiểm tra số lượng và khả năng replay.
- Biện pháp bù đắp: metric queue age, alert khi vượt ngưỡng, đối soát outbox với sink, on-call runbook và không xóa event chưa giao thành công.
- Phạm vi bị loại trừ: sự kiện thay đổi quyền high-risk có yêu cầu audit bắt buộc; nếu không bảo đảm ghi bền vững cho những sự kiện đó, dừng action hoặc dùng cơ chế giao dịch phù hợp.
- Hạn chấp nhận: có mốc bắt đầu, ngày review, ngày hết hạn và đầu việc sửa throughput/backpressure.

### Dòng thời gian minh họa

~~~text
D0:  Phát hiện delivery lag của audit sink.
D1:  Xác nhận source-of-truth event còn nguyên, PEP không bypass.
D2:  Control owner triển khai alert và dashboard queue age.
D3:  Risk owner xem hồ sơ và phê duyệt có điều kiện nếu đủ thẩm quyền.
D7:  Review telemetry và tình trạng fix pipeline.
D28: Hết hạn; chứng minh đã sửa hoặc re-assess bằng quy trình mới.
~~~

Nếu durable outbox không còn ghi được, các event bị mất, tồn tại dữ liệu vượt tenant hoặc có dấu hiệu thao tác trái phép, đây là **trigger bắt buộc** để đánh giá lại ngay, không chờ D28.

### Vì sao đây có thể là risk acceptance hợp lệ?

Vì có thể mô tả **residual risk về thời gian phát hiện**, không cần nới quyền ALLOW, có kiểm soát bù đắp đo được và có thời hạn khắc phục. Tổ chức vẫn cần xem nghĩa vụ tuân thủ của từng loại event và thực tế độ bền outbox. Nếu quy định yêu cầu nhận event trong thời gian ngắn hơn, không được chấp nhận ngoại lệ trái quy định.

## 10. Phản ví dụ: “chấp nhận” API bị BOLA/IDOR

Giả sử endpoint:

~~~http
PATCH /tenants/A/documents/doc-bob
Authorization: Bearer <token-cua-alice>
Content-Type: application/json

{"title":"Overwritten"}
~~~

Gateway xác thực Alice là editor active của tenant A, nhưng service gọi:

~~~sql
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

Dù Alice không sở hữu tài liệu của Bob, query vẫn có thể cập nhật được vì **thiếu owner và tenant guard**. Đây là một lỗ hổng truy cập cấp đối tượng. **Không nên xin chấp nhận rủi ro để tiếp tục cho phép thao tác này trong production** chỉ vì “tần suất khai thác dự kiến thấp”.

Cách xử lý:

1. Ngăn hoặc vô hiệu hóa đường cập nhật bị lỗi cho đến khi có kiểm soát đáng tin.
2. Bổ sung PEP tại service đánh giá **subject–action–resource–context** từ nguồn có thẩm quyền.
3. Ràng buộc tenant/owner/role/status/version ở repository/DB theo policy để chống TOCTOU.
4. Thêm negative tests: Alice sửa tài liệu Bob, editor A sửa tài liệu tenant B, user suspended, role reader, resource locked.
5. Kiểm tra các đường khác: batch, GraphQL, worker, export, cache.
6. Rà soát audit để xác định có ảnh hưởng trước thời điểm sửa không.
7. Nếu cần ghi risk register, phân loại là **rủi ro chưa xử lý hoặc đang được giảm**, không ghi “accepted” nhằm che thực trạng.

Một query minh họa có guard:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Policy minh họa: editor/admin chỉ được sửa bản nháp do mình sở hữu trong tenant đã xác minh. Nếu policy thật có quyền ACL, group, delegation hoặc admin override, điều kiện phải được xây tương ứng và kiểm thử. **0 hàng được cập nhật không phải thành công.**

Điểm cần nhớ: **chấp nhận rủi ro không được thực thi thành một fallback ALLOW** khi kiểm soát bảo vệ dữ liệu không có bằng chứng hợp lệ.

## 11. Risk acceptance không đồng nghĩa policy exception hoặc emergency access

Ba tình huống khác nhau:

| Tình huống | Mục đích | Điều kiện |
|---|---|---|
| **Risk acceptance** | Chịu residual risk đã xác định | Chủ rủi ro, giới hạn, thời hạn, monitoring và bằng chứng |
| **Control exception** | Cho phép một kiểm soát chưa đạt chuẩn trong phạm vi xác định | Waiver riêng, thay thế an toàn, approver đúng thẩm quyền |
| **Authorized access exception** | Cấp quyền đặc biệt theo nghiệp vụ hoặc break-glass | Policy ALLOW explicit, identity/step-up, scope hẹp, expiry, audit |

Một user có thể được cấp quyền `report.export` qua một **temporary grant** đã được quản lý đúng. Đó là **authorization policy/permission change**, không chỉ vì phiếu risk acceptance tồn tại.

**Break-glass** cũng phải có chính sách bảo mật riêng: principal xác minh, approval/step-up nếu cần, TTL, hành động/phạm vi chính xác, audit và hậu kiểm. Không dùng tài khoản “emergency” không giới hạn để bỏ qua tenant checks.

## 12. Risk register dạng YAML: minh bạch nhưng không có hiệu lực cấp quyền

Dưới đây là **ví dụ schema nội bộ do bài học tự định nghĩa**, không phải cấu hình của một PDP, Rego, Cedar hay tính năng mặc định của Git hosting:

~~~yaml
riskId: AUTH-RISK-024
title: "Chậm chuyển sự kiện DENY của document.read sang audit dashboard"
status: accepted
scope:
  environment: production
  service: document-service
  actions:
    - document.read
  excludedActions:
    - tenant.delete
    - permission.grant
    - ownership.transfer
  dataClass: internal
scenario:
  threat: "Hành vi dò ID có thể được phát hiện muộn"
  controlGap: "Độ trễ chuyển event từ durable outbox sang audit sink"
  inherentRisk: high
  residualRisk: low
controls:
  required:
    - "PEP/PDP deny-by-default vẫn hoạt động"
    - "Durable outbox ghi event không mất dữ liệu"
    - "Alert queue age và đối soát event"
    - "Không áp dụng cho audit high-risk bắt buộc"
approval:
  riskOwner: "business-owner-role"
  securityReviewer: "security-risk-reviewer-role"
  approvalReference: "approval-record-024"
dates:
  acceptedAt: "2026-12-01T00:00:00Z"
  reviewAt: "2026-12-08T00:00:00Z"
  expiresAt: "2026-12-29T00:00:00Z"
remediation:
  owner: "audit-pipeline-team"
  ticket: "AUD-438"
  successCriteria: "Event delivery latency đạt ngưỡng mục tiêu được duyệt"
triggers:
  - "Mất event trong outbox hoặc sink"
  - "PDP/PEP bỏ qua DENY"
  - "Queue age vượt ngưỡng emergency"
  - "Scope mở rộng sang high-risk action"
evidence:
  baseline: "link-to-evidence-bundle"
  monitoring: "link-to-secured-dashboard"
~~~

Các tên role, mã ticket, thời điểm và mức rủi ro là dữ liệu **giả định**. Hệ thống thật cần xác nhận approval bằng nguồn thẩm quyền, chữ ký hoặc event đáng tin và kiểm soát sửa hồ sơ. Một người có quyền sửa YAML **không tự động được quyền phê duyệt rủi ro của chính mình**.

Hồ sơ có thể lưu trong GRC, issue tracker hoặc repository với bảo vệ branch. Nếu dùng Git, cần CODEOWNERS, required review và history; tuy nhiên **approval trong PR không nhất thiết bằng phê duyệt risk owner** trừ khi quy trình tổ chức xác định rõ.

## 13. Thiết kế trạng thái và hiệu lực chấp nhận rủi ro

Một vòng đời mẫu:

~~~text
PROPOSED  -> UNDER_REVIEW -> ACCEPTED
       \                    -> REJECTED
        -> MITIGATING
ACCEPTED -> EXPIRED
ACCEPTED -> REVOKED
ACCEPTED -> REMEDIATED -> CLOSED
EXPIRED  -> REASSESSMENT_REQUIRED
~~~

Các nguyên tắc:

- **Proposed** không có hiệu lực.
- **Accepted** chỉ có hiệu lực quản trị trong scope, thời gian và điều kiện đã duyệt.
- **Expired** không tiếp tục được coi là ngoại lệ đang có hiệu lực.
- **Revoked** khi xuất hiện trigger nghiêm trọng hoặc approver thu hồi.
- **Remediated** cần bằng chứng đã sửa, test và xác nhận đóng.
- **Renewal** là một quyết định mới trên đánh giá cập nhật, không tự tăng `expiresAt` mà giữ nguyên chữ ký cũ.

Nếu phạm vi rủi ro thay đổi (thêm tenant, action, resource type, dữ liệu nhạy cảm hơn), hồ sơ cũ **không tự bao phủ** phạm vi mới. Thay đổi phải đánh giá và phê duyệt lại trước khi tiếp tục sử dụng ngoại lệ.

### Không để quá hạn phụ thuộc vào thao tác thủ công duy nhất

Hệ thống theo dõi có thể phát cảnh báo trước hạn, chuyển trạng thái quá hạn và tạo nhiệm vụ escalation. Nhưng hành động vận hành cần được xác định trước: một ngoại lệ về audit lag hết hạn có thể dẫn đến rollback, tăng kiểm soát, giới hạn chức năng hoặc quy trình phê duyệt lại. Không nên thiết kế một “auto-ALLOW khi accepted” rồi “auto-DENY khi expired” vì đó là lẫn lộn quản trị rủi ro với quyền truy cập.

## 14. Ví dụ TypeScript: kiểm tra hiệu lực hồ sơ mà không cấp quyền

Ví dụ sau chỉ phục vụ **GRC dashboard / workflow**, không tham gia quyết định `ALLOW/DENY` của API. Các đối tượng đã được tải từ registry có kiểm soát và người duyệt phải được xác thực ở nguồn quản trị thực.

~~~typescript
type RiskAcceptance = {
  id: string;
  state: "proposed" | "accepted" | "expired" | "revoked" | "remediated";
  scope: {
    environment: string;
    service: string;
    actions: readonly string[];
  };
  approvedBy: readonly string[];
  acceptedAt: string;
  reviewAt: string;
  expiresAt: string;
  requiredControlsHealthy: boolean;
};

type GovernanceStatus =
  | "EFFECTIVE_FOR_GOVERNANCE"
  | "REVIEW_DUE"
  | "NOT_EFFECTIVE";

function assessAcceptanceRecord(
  record: RiskAcceptance,
  now: Date
): GovernanceStatus {
  if (record.state !== "accepted") return "NOT_EFFECTIVE";
  if (!record.requiredControlsHealthy) return "NOT_EFFECTIVE";
  if (record.approvedBy.length === 0) return "NOT_EFFECTIVE";

  const acceptedAt = Date.parse(record.acceptedAt);
  const reviewAt = Date.parse(record.reviewAt);
  const expiresAt = Date.parse(record.expiresAt);

  if (![acceptedAt, reviewAt, expiresAt].every(Number.isFinite)) {
    return "NOT_EFFECTIVE";
  }

  const at = now.getTime();
  if (at < acceptedAt || at >= expiresAt || acceptedAt >= expiresAt) {
    return "NOT_EFFECTIVE";
  }

  if (at >= reviewAt) return "REVIEW_DUE";
  return "EFFECTIVE_FOR_GOVERNANCE";
}
~~~

Đây là **hàm đánh dấu dashboard minh họa**, không phải trình xác minh approval an toàn đầy đủ. Production phải kiểm tra chữ ký/role approver, revision, ngưỡng rủi ro, scope đầy đủ, trigger và chứng cứ từ nguồn độc lập. `approvedBy.length > 0` tuyệt đối **không đủ** để phê duyệt thật.

Quan trọng nhất:

~~~typescript
// SAI: hồ sơ risk acceptance không được dùng để bypass authorization.
if (riskRecord.state === "accepted") {
  return "ALLOW";
}

// ĐÚNG: authorization chỉ được quyết định theo policy hiện hành.
const decision = await pdp.evaluate({
  subject: verifiedSubject,
  action,
  resource: trustedResource,
  context: verifiedContext
});
if (decision !== "ALLOW") throw new AccessDeniedError();
~~~

Nếu PDP trả lỗi hoặc timeout, PEP phải **fail closed** theo hợp đồng; không đọc risk register rồi suy ra một fallback ALLOW.

## 15. Giám sát residual risk và điều kiện kích hoạt đánh giá lại

Sau phê duyệt, vận hành phải đo được rủi ro còn lại có đang vượt điều kiện chấp nhận hay không.

| Nguồn tín hiệu | Ví dụ metric/event | Trigger |
|---|---|---|
| **Authorization decisions** | ALLOW/DENY/ERROR theo action/resource type | Tỷ lệ bất thường hoặc decision thiếu policy version |
| **Tenant boundary** | Cross-tenant denied attempts trong test/telemetry | Có ALLOW vượt tenant hoặc rò dữ liệu |
| **Audit pipeline** | Queue age, event mismatch, outbox backlog | Delivery vượt ngưỡng, mất event |
| **Permission changes** | Grant/revoke/admin role change | Thu hồi quyền không có hiệu lực đúng hạn |
| **Policy lifecycle** | Version skew, policy diff DENY→ALLOW | Rule mở quyền ngoài scope hoặc reviewer không duyệt |
| **Exception registry** | Sắp hết hạn, quá hạn, nhiều lần gia hạn | Không có action sửa hoặc phê duyệt lại |
| **Incidents** | Incident về cùng control gap | Mức impact/likelihood phải đánh giá lại |
| **Assets/data** | Thay đổi classification, thêm tenant hoặc data category | Scope ban đầu không còn đại diện |
| **Dependencies** | PDP/PIP timeout, cache stale | Compensating control không còn đáng tin |

Telemetry không nên chứa raw token, cookie, OTP, toàn bộ payload document hoặc thông tin nhạy cảm. Dùng requestId, decisionId, action, policy version và reference tối thiểu ở hệ thống audit được phân quyền.

### Hai lớp audit phải phân biệt

1. **Audit sự kiện quyền thực tế:** principal thực hiện `permission.grant`, `document.read`, `document.update`, quyết định PDP, outcome ở database.
2. **Audit quyết định quản trị rủi ro:** ai đề nghị, ai phản biện, ai chấp nhận, scope, thời điểm, expiration, lần gia hạn, thay đổi kiểm soát và bằng chứng closure.

Không dùng event “risk accepted” để thay thế event “authorization denied” hoặc “role changed”. Một hồ sơ GRC không tái dựng được một mutation nếu PEP/DB audit đã bị bỏ qua.

## 16. Risk acceptance trong CI/CD và policy-as-code

Một quy trình cấp quyền có kiểm soát nên liên kết hồ sơ rủi ro với chuỗi release, nhưng không để hồ sơ đó trở thành **nút tắt bảo mật**.

Ví dụ luồng đúng:

~~~mermaid
flowchart TD
    A[PR thay đổi authorization/policy] --> B[Security tests + policy diff]
    B --> C{Có control gap?}
    C -->|Không| D[Review và merge theo branch protection]
    C -->|Có| E[Đánh giá khả năng sửa / giảm / tránh]
    E --> F{Có thể chấp nhận residual risk hợp lệ?}
    F -->|Không| G[Block release / giảm phạm vi / sửa]
    F -->|Có| H[Risk owner + security review + timebox]
    H --> I[Evidence và compensating controls]
    I --> J[Chỉ mở gate phi-bảo-mật được quy định; giữ authz tests]
    J --> D
    D --> K[Deploy kiểm soát + monitoring]
    K --> L[Expiry / trigger / remediation]
~~~

Cổng có thể được xem xét ngoại lệ, nếu chính sách tổ chức cho phép, là một yêu cầu **vận hành** như delivery latency vào dashboard trong phạm vi nêu ở case study. Nhưng kiểm thử chặn BOLA, tenant isolation, không fail-open và cưỡng chế PEP phải tiếp tục; chúng không tự biến thành optional vì có ticket.

### Các biện pháp bảo vệ change control

- Required checks có nguồn trusted và chạy trên commit/merge candidate phù hợp.
- CODEOWNER hoặc security reviewer cho file policy, PEP, repository, IAM, workflow và risk governance.
- Mọi thay đổi scope/expiry/approver của ngoại lệ được review độc lập.
- Bot không được tự tạo approval rồi merge thay đổi quyền của chính mình.
- Deploy từ artifact/commit được phê duyệt; policy version và risk record ID được liên kết bằng evidence, không phải bằng chuỗi do client tự khai.
- Audit việc bỏ một **gate được cho phép ngoại lệ** và phân biệt với việc xóa hay giả mạo required check.
- Khi risk record hết hạn hoặc bị revoke, release/deployment pipeline phải theo quy trình block/escalate phù hợp; không để môi trường chạy ngoài kiểm soát vô thời hạn.

## 17. Các lỗi quản trị phổ biến

| Sai sót | Hậu quả |
|---|---|
| Ghi “accepted” nhưng không có risk owner | Không ai chịu trách nhiệm với hậu quả |
| Cho author của code tự duyệt residual risk | Xung đột lợi ích, thiếu review độc lập |
| Không xác định tenant/action/resource scope | Ngoại lệ bị áp rộng sang dữ liệu khác |
| Không có thời hạn và review date | Ngoại lệ trở thành chính sách vĩnh viễn không kiểm soát |
| Tự động gia hạn chỉ để dashboard xanh | Che rủi ro chưa được xử lý |
| Dùng risk acceptance làm lý do bỏ `tenant_id`/owner guard | BOLA/IDOR, rò dữ liệu |
| Dùng `skipAuthorizationOnError` khi PDP timeout | Mất ranh giới DENY/ERROR, fail-open |
| Đánh giá rủi ro bằng điểm số mà không xét nghĩa vụ pháp lý | Phê duyệt vượt thẩm quyền |
| Gọi một alert không hoạt động là “compensating control” | Residual risk được tính thấp giả tạo |
| Không kiểm tra quyền của approver | Bất kỳ người sửa file nào cũng có thể “chấp nhận” |
| Không liên kết hồ sơ với PR/release và policy version | Khó biết ngoại lệ đang áp dụng ở đâu |
| Không đánh giá lại sau incident hoặc thay đổi scope | Quyết định cũ không còn phản ánh hiện trạng |
| Gộp audit nghiệp vụ và audit quản trị | Mất bằng chứng ai đã làm gì và ai đã duyệt |
| Tắt required security tests vì ticket đã accepted | Không phát hiện bug/phạm vi vượt quyền mới |
| Thay bối cảnh risk bằng “thường không ai gọi API này” | Bỏ qua đường khai thác thực tế và uncertainty |
| Tiếp tục ALLOW trong cache sau revoke vì đã chấp nhận TTL | Mở quyền trái chính sách về hiệu lực thu hồi |

## 18. Kiểm thử quy trình risk acceptance

Governance cũng cần negative tests, không chỉ kiểm thử trường hợp hồ sơ hợp lệ.

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Đề nghị có scope hẹp, risk owner đúng và bằng chứng đầy đủ | Có thể chuyển review |
| 2 | Hồ sơ thiếu threat scenario hoặc residual risk | Không phê duyệt |
| 3 | User tự điền `approvedBy` trong YAML | Không được coi là approval đáng tin |
| 4 | Người tạo code tự làm approver trái segregation policy | Bị từ chối hoặc chuyển review độc lập |
| 5 | Rủi ro vượt ngưỡng phê duyệt của risk owner | Escalate, không tự duyệt |
| 6 | Risk acceptance xung đột nghĩa vụ bắt buộc | Không hợp thức hóa vi phạm |
| 7 | Chưa có compensating control đã xác minh | Không gán residual risk thấp giả |
| 8 | `expiresAt` trước hoặc bằng `acceptedAt` | Invalid |
| 9 | Hồ sơ còn `proposed` nhưng pipeline cố dùng để bypass gate | Bị từ chối |
| 10 | Hồ sơ `revoked` hoặc `expired` | Không còn hiệu lực quản trị |
| 11 | Scope mở từ `document.read` sang `tenant.delete` | Bắt buộc đánh giá và phê duyệt mới |
| 12 | Thêm tenant B khi hồ sơ chỉ duyệt tenant A | Không tự được bao phủ |
| 13 | Queue audit có dấu hiệu mất event | Trigger khẩn và re-assessment |
| 14 | Alert/monitoring của control bù đắp bị vô hiệu | Không tiếp tục coi điều kiện đã đáp ứng |
| 15 | Phát hiện BOLA khi đang có một acceptance về telemetry | Xử lý BOLA độc lập, không viện dẫn acceptance |
| 16 | PDP timeout và hồ sơ rủi ro đang `accepted` | API vẫn fail closed, không ALLOW |
| 17 | Cache ALLOW cũ sau revoke | Regression test phải phát hiện bypass |
| 18 | SQL update bỏ owner/tenant guard | Security gate fail dù hồ sơ được duyệt |
| 19 | Gia hạn lần thứ ba nhưng không có tiến độ remediation | Escalate, đánh giá lại risk appetite |
| 20 | Record bị sửa sau approval mà không có ký/xác minh version | Approval cũ không được xem là phê duyệt nội dung mới |
| 21 | API trả 404/DENY nhưng database vẫn cập nhật | Test FAIL, vì enforcement sai |
| 22 | Đóng risk khi fix đã merge nhưng chưa deploy | Chưa đủ bằng chứng closure |
| 23 | Fix đã deploy, test dương/âm và audit đạt | Có thể xác nhận remediated |
| 24 | Incident làm classification của dữ liệu tăng lên | Reassess ngay residual risk |
| 25 | Export/worker có entrypoint không qua gateway | Vẫn phải enforce tenant/object permission |
| 26 | Reviewer tra cứu hồ sơ một năm sau | Có bản đánh giá, approvals, evidence và lịch sử thay đổi |

Test tích hợp nên có fixture ít nhất **hai tenant**, hai user cùng role nhưng khác owner và nhiều entrypoint (HTTP, worker, batch, export). Một bộ test chỉ xác minh hồ sơ YAML tồn tại không thể chứng minh authorization an toàn.

### Kiểm tra “governance drift”

Một risk register có thể ghi nhận “accepted” đúng lúc phê duyệt, nhưng triển khai thực đã thay đổi:

- PEP mới bị xóa guard.
- Policy version mới mở rộng quyền ngoài scope.
- Phần outbox bền vững không còn hoạt động.
- Tenant mới dùng chung worker hoặc cache.
- Hồ sơ hết hạn mà status chưa được cập nhật.

Phải có đối soát **hồ sơ quản trị ↔ cấu hình thực tế ↔ telemetry ↔ artifact/release version**. Đừng chỉ tin một bảng danh sách rủi ro được cập nhật thủ công.

## 19. Runbook khi acceptance trigger xảy ra

Khi monitoring báo điều kiện chấp nhận không còn đúng:

1. **Xác định trigger:** outage của compensating control, phát hiện dữ liệu bị lộ, policy drift, hết hạn hoặc tăng impact.
2. **Bảo vệ dữ liệu trước:** chặn action hoặc hạn chế scope nếu không chứng minh được quyền; không bật fallback ALLOW.
3. **Thông báo:** risk owner, control owner, security/on-call và các bên liên quan theo cấp độ sự cố.
4. **Đánh giá incident:** nếu đã xảy ra truy cập trái phép, xử lý theo incident response, lưu evidence phù hợp.
5. **Thu hồi hoặc tạm đình chỉ acceptance:** ghi thời điểm, actor và lý do bằng nguồn đáng tin.
6. **Khắc phục:** sửa control, phục hồi audit, patch PEP/PDP/SQL hoặc rollback release.
7. **Kiểm thử lại:** positive/negative, cross-tenant, owner, cache, worker, outage và side effect.
8. **Chỉ duy trì/đưa lại chấp nhận khi đáp ứng quy trình mới:** không tự tạo hiệu lực hồi tố cho khoảng rủi ro đã vượt ngưỡng.
9. **Kết thúc:** có bằng chứng deploy, review và hậu kiểm.

Không cần đợi hết hạn nếu xuất hiện một sự cố nghiêm trọng hoặc khi scope/điều kiện đã thay đổi. Trigger cần được viết sao cho một ca trực vận hành có thể nhận biết và hành động.

## 20. Checklist trước khi ký chấp nhận rủi ro

- [ ] Xác định rõ vulnerability/control gap và kịch bản lạm dụng, không chỉ tên hệ thống.
- [ ] Có subject, action, resource, tenant, môi trường và phạm vi entrypoint cụ thể.
- [ ] Đánh giá inherent risk, impact/likelihood, độ nhạy cảm dữ liệu và uncertainty.
- [ ] Đã xem xét avoid, mitigate, contain và các phương án khác trước accept.
- [ ] Kiểm tra các nghĩa vụ pháp lý, hợp đồng, khách hàng và giới hạn risk appetite.
- [ ] Compensating controls có owner, bằng chứng hoạt động và metric giám sát.
- [ ] Residual risk được giải thích, không chỉ là một điểm số.
- [ ] Risk owner và approver có thẩm quyền; review độc lập theo phân tách nhiệm vụ.
- [ ] Có ngày bắt đầu, review, hết hạn và giới hạn gia hạn.
- [ ] Có trigger dừng/escalation khi monitor hỏng, dữ liệu thay đổi hoặc phát hiện incident.
- [ ] Có ticket remediation, owner, milestone, tiêu chí xác nhận đã sửa và đường rollback.
- [ ] Risk record không trực tiếp cấp `ALLOW`, không bypass PEP/PDP hoặc SQL tenant guard.
- [ ] CI/CD và policy-as-code vẫn giữ những security tests bắt buộc.
- [ ] Audit thay đổi rủi ro, policy, release và business actions được lưu tách biệt.
- [ ] Đã kiểm thử expired/revoked/scope-expansion/approver-spoofing/trigger và cross-tenant.
- [ ] Có người chịu trách nhiệm rà soát định kỳ và đóng hồ sơ với bằng chứng thực.

### Tự kiểm tra

1. Vì sao risk acceptance không phải là một policy effect `ALLOW` trong hệ thống phân quyền?
2. Inherent risk khác residual risk ở đâu? Vì sao không nên cho điểm số thay thế bằng chứng về kiểm soát?
3. Những chiều nào của subject–action–resource–context cần ghi trong một hồ sơ có ảnh hưởng đến nhiều tenant?
4. Khi nào chọn chặn một tính năng nguy hiểm thay vì tạm chấp nhận rủi ro?
5. Vì sao người viết code cần được tách khỏi người chấp nhận residual risk?
6. Một hồ sơ có approver và expiry nhưng compensating control đã hỏng có còn hiệu lực thực tế không?
7. Nếu một acceptance chỉ liên quan độ trễ dashboard audit, nó có thể cho phép bỏ check owner trên API update không?
8. Nếu PDP timeout, hệ thống có thể đọc risk register để quyết định ALLOW không? Phải xử lý thế nào?
9. Cần những bằng chứng gì để đóng một risk sau khi fix đã merge vào main?
10. Làm sao phát hiện một acceptance bị mở rộng từ `document.read` sang `tenant.delete` mà không có phê duyệt mới?
11. Gia hạn rủi ro nhiều lần nhưng không có tiến độ sửa nên được xử lý như thế nào?
12. Vì sao audit của quyết định quản trị rủi ro không thay thế audit của truy cập tài nguyên?

**Ghi nhớ:** **Risk acceptance** là quyết định chịu trách nhiệm với **residual risk trong một phạm vi và thời hạn có kiểm soát**, được hỗ trợ bởi bằng chứng, owner, reviewer, compensating controls và monitoring. Nó không phải cách hợp thức hóa mất ranh giới **subject–action–resource–context**, bỏ tenant/owner guard, hay biến lỗi PDP thành ALLOW. Quản trị tốt làm rõ rủi ro; **authorization tại server và database vẫn phải cưỡng chế quyền thực tế của từng request**.
