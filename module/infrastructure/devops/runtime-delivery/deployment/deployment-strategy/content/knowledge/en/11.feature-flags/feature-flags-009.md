# Quản lý quyền đổi cờ, lịch sử thay đổi và phạm vi môi trường

Feature flag (cờ tính năng) cho phép bật hoặc tắt một hành vi của ứng dụng mà không cần triển khai lại toàn bộ phiên bản phần mềm. Nhờ đó, nhóm phát hành có thể tách thời điểm **deploy code** khỏi thời điểm **release tính năng**, giới hạn tính năng cho một môi trường, tenant hoặc nhóm người dùng, rồi mở rộng dần khi đã có đủ bằng chứng.

Quyền đổi cờ có thể ảnh hưởng trực tiếp tới hành vi production, dữ liệu và trải nghiệm khách hàng. Một cờ bật sai có thể mở luồng chưa kiểm thử; một cờ kill switch bị tắt nhầm có thể khiến hệ thống tiếp tục xử lý khi đang có sự cố. Vì vậy, quản lý feature flag cần xác định ai được xem, tạo, sửa, bật/tắt và xóa cờ; thay đổi nào cần phê duyệt; lịch sử phải ghi lại điều gì; và giá trị cờ có hiệu lực ở môi trường, tenant hay nhóm người dùng nào.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt deploy code, release tính năng và thay đổi cấu hình feature flag.
2. Thiết kế vai trò, quyền tối thiểu và quy trình phê duyệt khi thay đổi cờ.
3. Xác định lịch sử thay đổi cần lưu để truy vết và khôi phục trạng thái.
4. Quản lý giá trị cờ độc lập giữa development, staging và production.
5. Thiết kế phạm vi cờ theo môi trường, tenant, user, cohort và tỷ lệ rollout.
6. Lập vòng đời cờ từ tạo, thử nghiệm, phát hành, ngừng sử dụng đến xóa bỏ.
7. Kết hợp feature flag với Canary, Blue-Green và quy trình CI/CD mà không biến cờ thành cơ chế phân quyền bảo mật.

## 1. Feature flag nằm ở đâu trong quy trình phát hành?

### 1.1. Tách deploy khỏi release

Giả sử phiên bản `orders-api:v2.4` đã được build và triển khai lên production, nhưng tính năng thanh toán bằng phương thức mới chưa được mở cho khách hàng. Ứng dụng có thể chứa code mới nhưng feature flag `new-payment-flow` vẫn tắt. Khi nhóm vận hành và chủ sản phẩm xác nhận đủ điều kiện, họ bật cờ cho một nhóm pilot rồi mở rộng dần.

```mermaid
flowchart TD
    A[Code thay đổi] --> B[Build và kiểm thử]
    B --> C[Deploy phiên bản có code mới]
    C --> D[Feature flag đang OFF]
    D --> E[Kiểm thử nội bộ / pilot]
    E --> F{Đủ điều kiện release?}
    F -- Chưa --> D
    F -- Đạt --> G[Bật cờ theo scope đã duyệt]
    G --> H[Theo dõi metrics và phản hồi]
    H --> I{Ổn định?}
    I -- Có --> J[Mở rộng hoặc hoàn tất release]
    I -- Không --> K[Tắt cờ / rollback hành vi]
```

Feature flag giúp thay đổi hành vi nhanh hơn trong nhiều trường hợp, nhưng không thay thế kiểm thử tương thích, migration, rollout workload hay kế hoạch rollback. Nếu code mới đã được deploy nhưng flag tắt, code đó vẫn có thể tiêu thụ tài nguyên, chạy startup logic hoặc chứa lỗi ảnh hưởng ứng dụng.

### 1.2. Phân biệt các loại cờ

| Loại cờ | Mục đích | Ví dụ | Cách quản lý |
| --- | --- | --- | --- |
| Release flag | Ẩn/mở tính năng mới trong thời gian phát hành | `new-checkout-flow` | Có ngày tạo, người sở hữu, ngày dự kiến xóa |
| Experiment flag | Chia cohort để so sánh biến thể | `checkout-layout-experiment` | Có hypothesis, tỷ lệ, nhóm loại trừ và thời hạn thử nghiệm |
| Operational flag / kill switch | Tắt một chức năng khi có sự cố hoặc quá tải | `enable-recommendation-worker` | Quyền thay đổi rõ ràng, thao tác khẩn cấp và alert |
| Permission flag | Kiểm soát khả năng hiển thị hoặc truy cập theo gói/quyền | `premium-reporting-ui` | Không dùng thay authorization; backend vẫn kiểm tra quyền |
| Configuration flag | Chọn tham số hoặc hành vi cấu hình | `search-ranking-v2` | Kiểm soát kiểu dữ liệu, miền giá trị và tương thích |

Flag tồn tại càng lâu thì chi phí hiểu và kiểm thử các nhánh code càng tăng. Release/experiment flag thường nên có kế hoạch loại bỏ sau khi tính năng ổn định. Operational flag có thể tồn tại lâu hơn nhưng cần owner, runbook và kiểm tra định kỳ.

## 2. Quyền đổi cờ và phân tách trách nhiệm

### 2.1. Vì sao cần quản lý quyền?

Thay đổi giá trị cờ có thể:

- Mở tính năng cho toàn bộ khách hàng hoặc một tenant cụ thể.
- Thay đổi luồng thanh toán, tính giá, quyền hiển thị hoặc xử lý dữ liệu.
- Tăng tải lên database, queue hoặc dịch vụ bên ngoài.
- Tác động đến kết quả thử nghiệm và dữ liệu phân tích.
- Tắt kill switch hoặc mở lại một thành phần đang gặp sự cố.

Do đó, không nên để mọi người có quyền quản trị flag tự do sửa mọi cờ ở mọi môi trường. Quyền cần theo vai trò, môi trường, loại cờ và mức độ ảnh hưởng.

### 2.2. Vai trò tham khảo

| Vai trò | Quyền phù hợp | Giới hạn nên áp dụng |
| --- | --- | --- |
| Viewer / Auditor | Xem cấu hình, trạng thái, lịch sử và audit log | Không sửa hoặc xóa cờ |
| Developer | Tạo flag trong môi trường dev, cập nhật metadata và cấu hình thử nghiệm được giao | Không tự bật cờ production nếu chưa được cấp quyền |
| QA / Tester | Đọc cấu hình staging, bật cohort test trong phạm vi được duyệt | Không thay đổi production hoặc allowlist khách hàng thật |
| Release manager | Điều phối thay đổi release flag, lịch phát hành và rollout | Phê duyệt theo policy; không mặc nhiên có quyền sửa mọi operational flag |
| Service owner / Product owner | Xác nhận tác động nghiệp vụ, scope và tiêu chí release | Không tự cấp quyền kỹ thuật ngoài phạm vi được giao |
| SRE / Operations | Quản lý operational flag, kill switch và phản ứng sự cố | Ghi lý do, ticket/incident và hậu kiểm khi thao tác khẩn cấp |
| Flag administrator | Quản trị provider, project, role, policy và tích hợp | Quyền admin có phạm vi hẹp, được giám sát và audit riêng |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng thay đổi rủi ro cao nên có kiểm soát bù như review độc lập, phê duyệt của service owner hoặc audit log không thể tự sửa.

### 2.3. Quyền theo hành động

Thay vì chỉ có một quyền “manage flags”, nên tách quyền theo hành động:

- `flag.read`: xem trạng thái và cấu hình.
- `flag.create`: tạo cờ và metadata.
- `flag.update_metadata`: sửa mô tả, owner, ticket, expiry.
- `flag.change_value`: đổi giá trị hoặc targeting rule.
- `flag.promote`: mở rộng scope/tỷ lệ sang môi trường hoặc cohort lớn hơn.
- `flag.rollback`: khôi phục cấu hình trước.
- `flag.archive`: đánh dấu ngừng sử dụng.
- `flag.delete`: xóa cờ sau khi xác minh không còn tham chiếu.
- `policy.manage`: sửa role, approval policy và tích hợp.

Quyền xóa nên hạn chế hơn quyền tắt. Trong sự cố, người trực có thể cần tắt một cờ ngay nhưng không cần quyền xóa cờ, thay đổi allowlist hoặc sửa policy toàn hệ thống.

### 2.4. Nguyên tắc least privilege và separation of duties

Áp dụng các nguyên tắc:

1. Cấp quyền tối thiểu theo môi trường và nhóm dịch vụ.
2. Tách người đề xuất, người phê duyệt và người thực thi khi thay đổi có rủi ro cao.
3. Giới hạn quyền sửa production flag cho nhóm được chỉ định.
4. Tách quyền thay giá trị cờ khỏi quyền sửa targeting rule hoặc danh sách tenant.
5. Dùng quyền tạm thời có thời hạn cho đợt phát hành hoặc xử lý sự cố.
6. Rà soát role và thành viên định kỳ; thu hồi quyền khi chuyển nhóm hoặc kết thúc dự án.

Một người được quyền xem flag không cần quyền sửa. Một developer được bật cờ trong dev không mặc nhiên cần quyền mở cờ cho tất cả tenant production.

## 3. Phê duyệt thay đổi cờ

### 3.1. Phân loại thay đổi theo rủi ro

Không phải mọi thao tác flag đều cần cùng một quy trình. Có thể phân loại như sau:

| Mức thay đổi | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- |
| Thấp | Bật cờ trong dev cho developer test | Developer có quyền trong project dev; vẫn ghi lịch sử |
| Trung bình | Bật tính năng trong staging hoặc pilot nội bộ | Ticket, QA xác nhận, service owner biết scope |
| Cao | Mở tính năng cho một tenant production hoặc tăng từ 5% lên 50% | Change record, người phê duyệt độc lập, metrics và rollback plan |
| Rất cao | Mở thanh toán mới cho toàn bộ khách hàng, thay đổi logic giá hoặc quyền truy cập | Approval theo chính sách, đánh giá nghiệp vụ/bảo mật, rollout theo bước và người trực |
| Khẩn cấp | Tắt tính năng đang gây sự cố bằng kill switch | Quyền break-glass có giới hạn, ghi incident/lý do và hậu kiểm |

Đây là mẫu phân loại, không phải quy định pháp lý chung. Tổ chức cần xác định ngưỡng dựa trên phạm vi ảnh hưởng, dữ liệu, khả năng đảo ngược và cam kết dịch vụ.

### 3.2. Nội dung cần có trong yêu cầu thay đổi

Một yêu cầu thay đổi flag nên nêu:

| Trường | Nội dung |
| --- | --- |
| Flag key | Tên cờ duy nhất, không nhập nhằng |
| Môi trường | Dev, staging, production hoặc môi trường khác |
| Giá trị hiện tại | ON/OFF hoặc giá trị/targeting rule đang áp dụng |
| Giá trị đề xuất | Giá trị mới và phần khác biệt |
| Scope | Toàn bộ, tenant, user, cohort, region hoặc tỷ lệ |
| Mục đích | Tính năng/incident/experiment cần thay đổi |
| Risk | Tác động dự kiến, dependency và dữ liệu liên quan |
| Validation | Test, dashboard, smoke test và tiêu chí thành công |
| Rollback | Giá trị trước, thao tác khôi phục và điều kiện kích hoạt |
| Owner/approver | Người đề xuất, người chịu trách nhiệm và người duyệt |
| Thời hạn | Thời điểm bắt đầu, expiry hoặc ngày review |

Approval cần gắn với **đúng flag key, môi trường, giá trị, scope và thời gian**. Nếu targeting rule hoặc tỷ lệ thay đổi sau khi đã duyệt, phải áp dụng lại quy trình theo policy. Một phê duyệt chung “cho phép release” không nên được hiểu là chấp thuận mọi cấu hình flag sau đó.

### 3.3. Quy trình phê duyệt mẫu

```mermaid
flowchart TD
    A[Đề xuất đổi flag] --> B[Kiểm tra owner, scope và expiry]
    B --> C[Đánh giá rủi ro và rollback]
    C --> D{Có cần approval?}
    D -- Không theo policy --> E[Thực thi trong quyền được cấp]
    D -- Có --> F[Reviewer / Service owner phê duyệt]
    F --> G{Được duyệt?}
    G -- Không --> H[Từ chối và ghi lý do]
    G -- Có --> I[Đổi giá trị flag]
    E --> I
    I --> J[Audit log + metrics]
    J --> K{Đạt tiêu chí?}
    K -- Có --> L[Giữ hoặc mở rộng theo kế hoạch]
    K -- Không --> M[Rollback flag / mở incident]
```

Quy trình tự động có thể tích hợp với CI/CD, change management hoặc flag provider. Tuy nhiên, người thực hiện phải biết trạng thái phê duyệt đang áp dụng cho đúng môi trường và scope nào.

## 4. Lịch sử thay đổi và audit log

### 4.1. Vì sao cần lưu lịch sử?

Khi một tính năng bất ngờ bật cho toàn bộ khách hàng, nhóm vận hành cần trả lời:

- Ai đã đổi cờ?
- Thay đổi xảy ra lúc nào và ở môi trường nào?
- Giá trị trước và sau là gì?
- Targeting rule, tỷ lệ hoặc allowlist nào đã đổi?
- Thay đổi được thực hiện qua UI, API, CLI hay pipeline?
- Ai phê duyệt và ticket/incident nào liên quan?
- Thay đổi có rollback hay bị ghi đè bởi một thao tác khác không?

Nếu chỉ lưu giá trị hiện tại, khó xác định nguyên nhân và khôi phục chính xác trạng thái trước đó. Audit log giúp điều tra, chứng minh tuân thủ và phát hiện thao tác ngoài quy trình.

### 4.2. Trường thông tin trong audit event

| Trường | Mô tả |
| --- | --- |
| Event ID | Định danh sự kiện duy nhất |
| Timestamp | Thời điểm UTC, đồng bộ clock |
| Actor | User hoặc service identity thực hiện |
| Actor role | Vai trò/quyền được dùng tại thời điểm thao tác |
| Action | Create, update, toggle, promote, rollback, archive, delete |
| Flag key | Cờ được thay đổi |
| Project/environment | Project và môi trường áp dụng |
| Before/after | Giá trị, targeting rule, percentage hoặc variation trước/sau |
| Scope | Tenant/user/cohort/region hoặc toàn bộ |
| Reason | Lý do, ticket, change ID hoặc incident ID |
| Approval | Approver, thời điểm và kết quả phê duyệt |
| Source | UI, API, CLI, pipeline hoặc automation |
| Result | Thành công/thất bại và mã lỗi nếu có |
| Correlation | Release ID, trace ID hoặc request ID liên quan |

Không ghi secret, access token, cookie, dữ liệu cá nhân không cần thiết hoặc giá trị bí mật vào audit event. Với targeting rule có chứa định danh khách hàng, dùng ID nội bộ được bảo vệ và tuân theo retention policy.

### 4.3. Audit log cần chống sửa và có thể truy vấn

Các biện pháp thường dùng:

- Gửi audit event tới kho log tập trung với quyền ghi append-only.
- Tách quyền quản trị flag khỏi quyền xóa audit log.
- Bật audit của flag provider và audit API/admin của nền tảng.
- Đồng bộ thời gian giữa các thành phần để đối chiếu sự kiện.
- Có retention, backup và quy trình truy xuất log theo yêu cầu.
- Cảnh báo khi có thay đổi production ngoài change window hoặc ngoài approval flow.
- Ghi lại cả thao tác thất bại và lần thử bị từ chối nếu provider hỗ trợ.

Không mặc định mọi flag provider đều cung cấp log bất biến hoặc lưu giữ vô thời hạn. Cần kiểm tra tính năng, thời hạn retention, quyền export và cách bảo vệ bản sao audit của tổ chức.

### 4.4. Lịch sử thay đổi khác với trạng thái hiện tại

Trạng thái hiện tại cho biết flag đang ON/OFF hoặc rule đang áp dụng. Lịch sử cho biết chuỗi sự kiện dẫn tới trạng thái đó. Một dashboard chỉ hiển thị `new-checkout-flow = ON` không đủ để trả lời ai đã bật, bật cho ai và liệu có phê duyệt hay không.

Nên hỗ trợ xem lịch sử theo flag key, project, environment, actor, thời gian và change ID. Với targeting rule, hiển thị diff có cấu trúc để người review nhận ra thay đổi ở tỷ lệ, điều kiện match hoặc danh sách tenant.

## 5. Rollback giá trị cờ

### 5.1. Rollback flag không phải rollback code

Nếu code mới đã được deploy nhưng gây lỗi khi bật, tắt flag có thể đưa hành vi về nhánh cũ nhanh hơn so với triển khai lại phiên bản trước. Tuy nhiên:

- Code mới vẫn nằm trong binary/container.
- Database migration hoặc dữ liệu đã ghi không tự được hoàn tác.
- Message, email, payment hoặc side effect đã thực hiện vẫn tồn tại.
- Một số thay đổi không có nhánh OFF hoặc đã xóa logic cũ thì không thể khôi phục chỉ bằng flag.

Do đó, trước khi dùng flag làm rollback switch, phải xác minh nhánh OFF thực sự an toàn và tương thích với trạng thái dữ liệu hiện tại.

### 5.2. Lưu snapshot cấu hình trước thay đổi

Trước khi mở rộng cờ production, lưu trạng thái cấu hình hiện tại hoặc dựa vào lịch sử provider có khả năng khôi phục. Snapshot nên chứa:

- Flag key và environment.
- Giá trị mặc định.
- Targeting rules và thứ tự ưu tiên.
- Percentage rollout/cohort allocation.
- Variations và giá trị tương ứng.
- Allowlist/denylist có liên quan.
- Version/config revision và timestamp.

Khôi phục toàn bộ snapshot có thể ghi đè các thay đổi hợp lệ phát sinh sau snapshot. Vì vậy, khi rollback hãy so sánh trạng thái hiện tại và chỉ khôi phục phần cần thiết, hoặc dùng revision restore có kiểm soát nếu provider hỗ trợ.

### 5.3. Điều kiện rollback

Định nghĩa trước các điều kiện như:

- Tỷ lệ lỗi, timeout hoặc latency vượt ngưỡng.
- KPI nghiệp vụ giảm.
- Phát hiện lỗi bảo mật, phân quyền hoặc lộ dữ liệu.
- Tải CPU, memory, database hoặc queue vượt budget.
- Cohort/tenant nhận cờ không đúng scope.
- Flag provider không thể đánh giá hoặc policy service mất kết nối.

Với kill switch, có thể cần quyền tắt ngay theo runbook mà không chờ approval thông thường; thao tác vẫn phải ghi incident, actor, thời điểm và hậu kiểm. Không nên yêu cầu nhiều bước approval khiến người trực không thể tắt một tính năng đang gây tác hại.

## 6. Phạm vi môi trường: dev, staging và production

### 6.1. Cùng flag key, giá trị độc lập

Thông thường nên giữ flag key nhất quán giữa các môi trường để code có thể tham chiếu cùng một tên, nhưng cấu hình và targeting phải tách riêng:

| Môi trường | Mục đích | Ví dụ giá trị |
| --- | --- | --- |
| Development | Developer kiểm thử nhanh | ON cho tài khoản dev hoặc OFF mặc định |
| Test/QA | Kiểm thử tích hợp và regression | ON cho suite/tenant test, dữ liệu giả lập |
| Staging | Xác minh gần production | ON cho nhóm QA nội bộ, scope giới hạn |
| Production | Phục vụ người dùng thật | OFF ban đầu, sau đó pilot và mở rộng theo approval |

Không sao chép mù toàn bộ cấu hình production sang dev hoặc ngược lại. Mỗi môi trường có identity, dữ liệu, dependency và quyền khác nhau. Một tenant ID trong staging có thể không có ý nghĩa hoặc trùng với tenant thật trong production.

### 6.2. Quyền theo môi trường

Một ma trận quyền mẫu:

| Vai trò | Dev | Staging | Production |
| --- | --- | --- | --- |
| Developer | Tạo/sửa/bật cờ trong project được giao | Đề xuất hoặc bật cờ test theo policy | Xem; không tự mở rộng cờ nhạy cảm |
| QA | Xem và bật cohort test | Bật/tắt theo test plan | Xem hoặc tham gia pilot theo phê duyệt |
| Release manager | Xem/sửa theo quy trình | Điều phối kiểm thử | Thực thi release đã duyệt |
| SRE/Operations | Xem | Xem | Quản lý operational flag/kill switch theo runbook |
| Auditor | Đọc lịch sử | Đọc lịch sử | Đọc audit và export bằng chứng |
| Flag admin | Quản lý project/role theo phạm vi | Quản lý policy được giao | Quyền quản trị production giới hạn, audit riêng |

Ma trận là ví dụ. Hãy điều chỉnh theo provider, cấu trúc tổ chức và phân loại rủi ro. Tránh dùng một service account có quyền admin trên tất cả môi trường chỉ để pipeline tiện triển khai.

### 6.3. Promote cấu hình có kiểm soát

Một luồng promote an toàn:

1. Tạo flag key và metadata trong dev.
2. Review code và test các nhánh ON/OFF.
3. Tạo cấu hình tương ứng ở staging, dùng user/tenant test.
4. Xác minh rule, default và fallback trong staging.
5. Tạo change record cho production, nêu giá trị và scope sẽ áp dụng.
6. Người có thẩm quyền phê duyệt; pipeline hoặc operator promote đúng cấu hình.
7. Theo dõi metrics và lưu audit event.

Không promote nguyên giá trị targeting từ staging nếu nó chứa ID test, email nội bộ hoặc secret. Hãy promote cấu trúc rule/ý định, sau đó cấu hình lại danh sách user/tenant theo dữ liệu của môi trường đích.

### 6.4. ConfigMap và flag service

Kubernetes ConfigMap có thể lưu cấu hình không nhạy cảm, nhưng không tự cung cấp đầy đủ RBAC theo từng flag, targeting theo user/tenant, lịch sử thay đổi có cấu trúc hoặc cập nhật tức thời theo request. Nếu ứng dụng đọc ConfigMap qua environment variable, giá trị thường chỉ được nạp khi container khởi động; cập nhật ConfigMap không tự thay environment của process đang chạy. Mount volume có thể cập nhật nội dung file theo cơ chế kubelet, nhưng ứng dụng vẫn cần reload.

Với flag cần đổi độc lập và có audit/targeting, thường dùng flag management service/provider hoặc một control plane cấu hình chuyên dụng. Dù dùng công cụ nào, cần kiểm tra cache TTL, hành vi khi provider mất kết nối, default value và cách đồng bộ giữa các replica.

## 7. Scope theo tenant, user, cohort và tỷ lệ

### 7.1. Thứ tự đánh giá rule

Một flag có thể có default value và nhiều targeting rule. Ví dụ:

```text
default: OFF

if environment == "development": ON
else if tenant_id in approved_pilot_tenants: ON
else if user_id in internal_testers: ON
else if stable_bucket(user_id, flag_key) < rollout_percent: ON
else: OFF
```

Đây là pseudocode. Provider thực tế có thể dùng thứ tự rule, fallthrough hoặc segment khác. Cần xác định rõ rule nào ưu tiên, cách xử lý khi user đồng thời thuộc pilot và denylist, và hành vi khi identity thiếu.

### 7.2. Chọn cấp scope

- **Environment:** bật cờ trong dev/staging/production.
- **Tenant:** toàn bộ user của một khách hàng nhận cùng hành vi.
- **User:** một tài khoản được chọn để thử nghiệm.
- **Cohort/segment:** nhóm được xác định bằng thuộc tính đã xác thực như gói dịch vụ, khu vực hoặc nhóm nội bộ.
- **Percentage:** chọn ngẫu nhiên hoặc hash ổn định một tỷ lệ identity.
- **Request attribute:** chỉ áp dụng cho một route, method hoặc client version.

Với SaaS B2B, tenant-level thường giữ trải nghiệm nhất quán cho một tổ chức. Với giao diện cá nhân, user-level có thể phù hợp. Với endpoint stateless có lượng request lớn, weighted traffic ở tầng router có thể phù hợp hơn. Không nên dùng raw header do client tự gửi làm căn cứ scope.

### 7.3. Hash ổn định và phân nhóm

Ví dụ phân nhóm ổn định theo user:

```text
bucket = stable_hash(flag_key + ":" + user_id) mod 100
enabled = bucket < rollout_percent
```

Khi rollout tăng từ 5% lên 10%, user trong bucket 0–4 tiếp tục bật và nhóm bucket 5–9 được thêm vào. Điều này giúp cohort không thay đổi ngẫu nhiên giữa các request. Dùng identity đã xác thực; không dùng giá trị user ID do client tự khai báo.

Nếu muốn cohort thay đổi theo từng experiment/release, thêm experiment ID hoặc release ID vào hash. Cần ghi rõ quy tắc để phân tích kết quả không bị trộn nhóm giữa các đợt.

### 7.4. Denylist và holdback

Một số user/tenant cần bị loại khỏi rollout dù nằm trong cohort chung, ví dụ khách hàng có tích hợp đặc biệt hoặc tenant đang được hỗ trợ xử lý sự cố. Denylist/holdback cần có owner, lý do, thời hạn và audit. Xác định rõ denylist có ưu tiên cao hơn allowlist hay không; quy tắc thường an toàn là một holdback được phê duyệt có thể chặn rollout tự động.

## 8. Vòng đời feature flag

### 8.1. Tạo và đặt metadata

Khi tạo flag, ghi:

- Tên key ổn định, mô tả hành vi được điều khiển.
- Loại flag và owner kỹ thuật/nghiệp vụ.
- Project và môi trường áp dụng.
- Default value an toàn.
- Ticket/epic hoặc release ID.
- Ngày tạo, ngày review và ngày hết hạn dự kiến.
- Dependency, dữ liệu và runbook rollback.

Tránh tên mơ hồ như `new-feature-1` hoặc tái sử dụng flag key cho mục đích khác. Flag key thường được tham chiếu trong code, dashboard, policy và audit nên cần quản lý như một interface.

### 8.2. Thử nghiệm và mở rộng

Sau khi test ở dev/staging, mở cho pilot hoặc tỷ lệ nhỏ. Tăng dần khi metrics và KPI đạt tiêu chí. Mỗi bước phải ghi scope, tỷ lệ, người thực hiện và thời gian. Nếu flag ảnh hưởng luồng ghi dữ liệu, xác minh schema tương thích và khả năng tắt cờ sau khi đã có dữ liệu mới.

### 8.3. Hoàn tất release và loại bỏ cờ

Khi tính năng đã ổn định:

1. Chọn nhánh hành vi cuối cùng và xác minh code path.
2. Xóa logic nhánh không còn dùng trong code, test và tài liệu.
3. Xóa targeting rule/segment cũ sau khi xác minh không còn cần.
4. Đánh dấu flag archived hoặc retired trước khi xóa hẳn nếu provider hỗ trợ.
5. Lưu audit/history theo retention policy.
6. Kiểm tra không còn service hoặc client cũ đọc flag key.

Không chỉ tắt cờ rồi để code và rule tồn tại mãi. Flag debt làm tăng số tổ hợp trạng thái cần kiểm thử và có thể khiến nhánh lỗi bị kích hoạt lại ngoài dự kiến.

### 8.4. Quản lý kill switch

Kill switch cần:

- Default được chọn theo nguyên tắc an toàn cho dịch vụ.
- Quyền thao tác khẩn cấp được giới hạn cho người trực phù hợp.
- Dashboard/alert cho biết trạng thái và lần đổi gần nhất.
- Runbook nêu rõ tác động của ON/OFF và cách xác minh.
- Có test định kỳ để chắc chắn ứng dụng thực sự phản ứng khi cờ đổi.

Nếu kill switch điều khiển việc ngừng nhận request hoặc tắt một dependency, kiểm tra xem thao tác tắt có làm mất dữ liệu đang xử lý không. Một flag không thay thế circuit breaker, rate limit hoặc cơ chế bảo vệ hạ tầng chuyên dụng.

## 9. Kết hợp feature flag với deployment strategy

| Chiến lược | Vai trò của feature flag | Lưu ý |
| --- | --- | --- |
| Recreate | Deploy code mới trong cửa sổ bảo trì, giữ flag OFF rồi bật sau khi kiểm chứng | Tắt cờ không xóa downtime của quá trình thay workload |
| Rolling Update | Giữ hành vi mới OFF trong khi Pod mới được cập nhật; bật sau khi toàn bộ phiên bản tương thích | Flag và code phải tương thích khi Pod cũ/mới cùng chạy |
| Blue-Green | Green có code mới nhưng flag có thể OFF; bật cho pilot hoặc sau cutover | Nếu Blue và Green dùng chung flag config, thay đổi cờ có thể ảnh hưởng cả hai slot |
| Canary | Flag có thể chọn user/tenant/feature cohort; router có thể chọn backend Canary | Không nhầm feature exposure với backend traffic routing; hai cơ chế có thể phối hợp |
| Traffic mirroring | Shadow có thể đánh giá nhánh code khi flag được đặt ở chế độ shadow/test | Không để shadow bật side effect production hoặc ghi đè flag chung |

Một flag trong cùng project/environment thường được nhiều replica đọc. Nếu muốn bật riêng cho Canary workload, cần scope theo version/slot hoặc cấu hình độc lập; không giả định một flag global có thể phân biệt Pod Stable và Canary nếu không có targeting context.

## 10. Ví dụ thực hành quản lý cờ

### 10.1. Định nghĩa metadata cho flag

Ví dụ mô tả một release flag:

```yaml
key: new-checkout-flow
type: release
owner: checkout-team
description: Enable the redesigned checkout flow
default: false
environments:
  development:
    enabled: true
    scope: internal-testers
  staging:
    enabled: true
    scope: qa-tenant
  production:
    enabled: false
    rollout_percent: 0
metadata:
  change_id: CHG-2026-0412
  review_date: 2026-12-15
  expiry_date: 2027-01-15
```

Đây là YAML minh họa cho mô hình metadata, không phải schema chung của mọi flag provider. Trong hệ thống thực tế, tách giá trị môi trường và targeting thành cấu hình riêng theo API/provider; không lưu credential hoặc secret trong file flag.

### 10.2. Kế hoạch mở cờ production

| Bước | Scope | Gate trước khi tiếp tục |
| --- | --- | --- |
| 0 | OFF toàn bộ | Code đã deploy, flag OFF, health check và dashboard đạt |
| 1 | Internal tester | Smoke test, quyền truy cập và luồng nghiệp vụ đạt |
| 2 | 1 tenant pilot | Owner tenant đồng ý, metrics và hỗ trợ sẵn sàng |
| 3 | 5% user/tenant đủ điều kiện | Tỷ lệ lỗi, latency và KPI trong ngưỡng |
| 4 | 25% | Đủ sample, không có regression theo tenant tier/region |
| 5 | 50% rồi 100% | Approval theo policy và capacity đủ |
| 6 | Loại bỏ flag | Code path cũ được gỡ, audit lưu đủ, không còn consumer |

Tỷ lệ và scope chỉ là ví dụ. Không chuyển từ 5% lên 100% chỉ vì thời gian đã trôi qua; cần đủ dữ liệu và người chịu trách nhiệm xác nhận.

### 10.3. Kiểm tra lịch sử và rollback

Trước khi bật cờ, ghi lại revision hiện tại. Sau khi đổi:

1. Xác minh actor, environment, scope và revision mới trong audit.
2. Kiểm tra metrics theo cohort và version.
3. Nếu có regression, khôi phục giá trị trước hoặc đặt flag OFF theo runbook.
4. Xác minh request mới không còn vào nhánh mới.
5. Đối soát dữ liệu/side effect phát sinh trong khoảng cờ ON.
6. Ghi incident/change record và quyết định giữ OFF hay thử lại.

## 11. Tình huống vận hành

### Tình huống A — Developer bật nhầm cờ production

Một developer có quyền quản lý tất cả môi trường và bật `new-payment-flow` cho toàn bộ production khi chỉ định test ở staging.

**Cách xử lý:** giới hạn quyền theo environment; developer chỉ có quyền đổi dev, QA có quyền test staging, production cần release manager/service owner hoặc approval theo policy. Dùng environment/project tách biệt để giảm nguy cơ chọn nhầm.

### Tình huống B — Không xác định được ai đã mở cờ

Tính năng đã bật 100% nhưng dashboard chỉ hiển thị trạng thái hiện tại, không có actor hay thời điểm.

**Cách xử lý:** bật audit event cho thao tác UI/API/CLI/pipeline, export về kho tập trung, ghi before/after, scope, actor, source và change ID. Rà soát quyền admin và retention của provider.

### Tình huống C — Staging và production dùng chung targeting

Tenant test trong staging có ID trùng với tenant thật trong production. Cấu hình pilot được copy nguyên trạng và mở tính năng nhầm cho khách hàng.

**Cách xử lý:** tách targeting theo environment, không copy danh sách định danh giữa môi trường. Promote rule structure nhưng tái tạo allowlist theo identity của môi trường đích; xác minh trước khi bật.

### Tình huống D — Tắt flag nhưng lỗi vẫn còn

Sau khi tắt flag, API vẫn ghi dữ liệu theo schema mới và một background worker tiếp tục xử lý message mới.

**Cách xử lý:** kiểm tra mọi code path và consumer có đọc flag hay không. Flag OFF không tự rollback migration, message hoặc side effect. Dừng worker/queue theo runbook và dùng forward-fix/restore nếu cần.

### Tình huống E — Flag provider mất kết nối

Một số replica không tải được cấu hình mới; mỗi Pod tiếp tục dùng giá trị cache khác nhau.

**Cách xử lý:** xác định cache TTL, last-known-good, default khi provider lỗi và cách đồng bộ. Với flag quan trọng, thiết kế default an toàn, cảnh báo khi config stale và kiểm thử hành vi mất kết nối. Không giả định tất cả replica nhận thay đổi tức thì.

## 12. Checklist quản lý feature flag

### Khi tạo cờ

- [ ] Flag key duy nhất, mô tả rõ hành vi và loại cờ.
- [ ] Có owner kỹ thuật/nghiệp vụ, ticket, review date và expiry.
- [ ] Default value an toàn và nhánh OFF đã được kiểm thử.
- [ ] Xác định môi trường, scope và targeting precedence.
- [ ] Không dùng flag làm cơ chế authorization.

### Trước khi đổi cờ

- [ ] Actor có đúng quyền trên project/environment/flag.
- [ ] Giá trị, targeting rule, scope và thời gian khớp yêu cầu.
- [ ] Approval đúng thẩm quyền nếu thay đổi cần phê duyệt.
- [ ] Có snapshot/revision trước thay đổi và rollback plan.
- [ ] Metrics, alert, owner trực và điều kiện dừng sẵn sàng.

### Sau khi đổi cờ

- [ ] Audit ghi actor, timestamp, before/after, scope, reason và approval.
- [ ] Xác minh replica nhận cấu hình đúng; kiểm tra cache/stale state.
- [ ] Theo dõi metrics và KPI theo cohort/environment.
- [ ] Nếu rollback, xác minh dữ liệu và side effect đã phát sinh.
- [ ] Cập nhật ticket và lịch sử quyết định.

### Khi kết thúc tính năng

- [ ] Đã xác nhận hành vi cuối và loại bỏ nhánh code cũ.
- [ ] Không còn consumer hoặc service tham chiếu flag key.
- [ ] Archive/delete theo quyền và retention policy.
- [ ] Lưu audit evidence theo thời hạn quy định.

## 13. Bài tập thực hành

### Bài tập 1 — Thiết kế ma trận quyền

Một nhóm có developer, QA, release manager và SRE. Hãy đề xuất ai được tạo, bật, mở rộng, rollback và xóa cờ ở dev, staging và production.

**Gợi ý:** developer tạo/bật dev; QA thao tác test staging; release manager phối hợp promote production theo approval; SRE có quyền kill switch/rollback trong incident; xóa cờ chỉ sau khi owner xác nhận không còn consumer và lưu audit.

### Bài tập 2 — Phân tích audit log

Flag `new-checkout-flow` đổi từ 5% lên 100% production lúc 14:05 nhưng phát sinh lỗi. Liệt kê các trường audit cần truy vấn để xác định nguyên nhân và người chịu trách nhiệm.

**Gợi ý:** actor/role, timestamp, before/after, scope, targeting rule, source UI/API/pipeline, approval, change ID, result và release ID.

### Bài tập 3 — Tách môi trường

Staging dùng tenant `T-100` cho QA, production cũng có tenant ID `T-100`. Vì sao không nên copy nguyên targeting rule staging sang production? Hãy đề xuất cách promote.

**Gợi ý:** ID có thể đại diện thực thể khác ở môi trường khác. Promote cấu trúc rule nhưng tái tạo allowlist theo identity môi trường production, review và phê duyệt trước khi bật.

### Bài tập 4 — Rollback flag và dữ liệu

Flag bật luồng ghi dữ liệu theo schema mới trong 30 phút. Sau khi tắt flag, phiên bản cũ không đọc được các bản ghi vừa tạo. Vì sao rollback flag chưa đủ và cần bước nào?

**Gợi ý:** flag chỉ đổi nhánh hành vi, không chuyển đổi dữ liệu. Cần kiểm tra tương thích schema, forward-fix hoặc migration ngược/restore có kiểm chứng và đối soát side effect.

### Bài tập 5 — Xử lý provider mất kết nối

Flag provider mất kết nối 10 phút; một số Pod dùng cache ON, số khác dùng default OFF. Đây là rủi ro gì và cần thiết kế gì trước release?

**Gợi ý:** trạng thái flag không nhất quán giữa replica. Xác định last-known-good/default, TTL, refresh, alert config stale và hành vi fail-safe; với thay đổi nhạy cảm, có thể yêu cầu hold hoặc tắt hành vi khi không xác minh được trạng thái.

## Ghi nhớ

- Feature flag tách deploy khỏi release và cho phép giới hạn hành vi theo môi trường hoặc cohort.
- Quyền xem, tạo, đổi giá trị, promote, rollback và xóa cờ cần được phân tách theo vai trò, môi trường và mức rủi ro.
- Thay đổi production cần ghi rõ flag key, before/after, scope, lý do, approval và rollback.
- Audit log phải đủ để truy vết actor, thời điểm, nguồn thao tác, revision và kết quả; không ghi secret/token.
- Dev, staging và production nên có giá trị, identity và targeting độc lập dù dùng cùng flag key.
- Rollback flag chỉ khôi phục hành vi được điều khiển; không tự hoàn tác code, migration, dữ liệu hoặc side effect.
- Cờ cần owner, expiry/review date và vòng đời rõ ràng; xóa cờ sau khi loại bỏ code path và consumer.
- Feature flag không thay thế authentication/authorization; backend vẫn kiểm tra quyền cho từng request.
