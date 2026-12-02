# Ảnh hưởng của thay đổi bí mật, quyền và cấu hình đến khả năng hoàn tác

## 1. Vì sao secret, permission và configuration quyết định khả năng rollback?

Rollback thường được hiểu là đưa ứng dụng về artifact trước đó. Nhưng một phiên bản ứng dụng không hoạt động độc lập. Nó cần secret để xác thực, quyền để truy cập tài nguyên và cấu hình để kết nối đúng dependency. Nếu các thành phần này đã thay đổi sau lần phát hành, artifact cũ có thể không khởi động, không đọc được dữ liệu hoặc không còn quyền thực hiện thao tác cần thiết.

Ví dụ, phiên bản orders-api 4.8 dùng credential database mới và cấu hình endpoint thanh toán mới. Sau khi phát hành, nhóm thu hồi credential cũ và xóa quyền IAM mà phiên bản 4.7 từng sử dụng. Khi phát hiện lỗi trong 4.8, việc đổi image về 4.7 không đủ: phiên bản cũ không còn credential hợp lệ hoặc không có quyền truy cập object storage. Rollback ứng dụng bị chặn bởi trạng thái bên ngoài artifact.

Khả năng hoàn tác (rollback readiness) vì vậy phụ thuộc vào tính tương thích của cả một tập trạng thái:

- Artifact và runtime mà phiên bản trước cần.
- Secret, certificate, token và khóa mã hóa mà phiên bản trước sử dụng.
- IAM role, service account, RBAC rule, network policy và quyền truy cập dependency.
- Configuration revision, schema, endpoint, feature flag và tham số vận hành.
- Trạng thái database, message, file, cache và dữ liệu đã được ghi.
- Credential, policy và tài nguyên của hệ thống bên ngoài.
- Quyền vận hành cần thiết để thực hiện rollback trong tình huống khẩn cấp.

Thay đổi secret, quyền hoặc cấu hình có thể được triển khai độc lập với ứng dụng. Chúng cũng có thể không đảo ngược an toàn theo cách giống artifact. Một secret bị thu hồi vì nghi ngờ lộ lọt không nên được khôi phục chỉ để giúp phiên bản cũ chạy. Một policy quyền cũ quá rộng không nên được phục hồi nguyên trạng nếu điều đó mở lại lỗ hổng. Một cấu hình đã làm thay đổi dữ liệu hoặc contract có thể không thể hoàn tác chỉ bằng cách khôi phục file cấu hình.

Mục tiêu của bài học là giúp nhóm thiết kế thay đổi bên ngoài artifact theo trình tự có thể phục hồi, xác định rõ điều kiện rollback và chuẩn bị đường forward-fix khi khôi phục trạng thái cũ không còn an toàn.

## 2. Phân biệt rollback artifact và rollback toàn bộ trạng thái phát hành

Một release có thể thay đổi nhiều loại đối tượng. Cần xác định chính xác phần nào có thể quay lại, phần nào phải giữ nguyên và phần nào cần được chuyển tiếp.

| Phạm vi | Ví dụ | Câu hỏi khi rollback |
|---|---|---|
| Application artifact | Container image, binary, package | Phiên bản cũ còn chạy được trên runtime hiện tại không? |
| Application configuration | Endpoint, timeout, feature setting | Cấu hình cũ có còn hợp lệ với dependency và schema hiện tại không? |
| Secret/credential | Password, API key, certificate, token | Giá trị cũ còn hợp lệ, an toàn và chưa bị thu hồi không? |
| Permission/policy | IAM, RBAC, database grant | Phiên bản cũ cần quyền nào và quyền đó có còn được phép cấp không? |
| Encryption key | KMS key, data encryption key | Dữ liệu hiện tại có thể được giải mã bằng key mà phiên bản cũ truy cập được không? |
| Database/data | Schema, migration, backfill | Ứng dụng cũ có đọc/ghi được dữ liệu đã thay đổi không? |
| Routing/service discovery | DNS, gateway, endpoint | Route cũ có trỏ đến backend tương thích và khỏe không? |
| External integration | Payment provider, identity provider | Credential, API contract và allowlist của đối tác có tương thích không? |

Rollback artifact chỉ thay đổi binary hoặc image. Rollback release đầy đủ có thể cần khôi phục nhiều trạng thái liên quan. Không phải mọi trạng thái đều nên quay về phiên bản cũ: một bản vá bảo mật, key bị lộ hoặc quyền đã bị thu hẹp có thể cần được giữ nguyên.

Một quyết định rollback tốt phân loại từng thay đổi thành:

- **Reversible:** có thể khôi phục trạng thái trước bằng thao tác đã kiểm thử.
- **Backward-compatible:** giữ trạng thái mới nhưng phiên bản cũ vẫn hoạt động.
- **Forward-only:** không thể quay lại trạng thái cũ; cần sửa tiếp trên phiên bản mới.
- **Irreversible/security-critical:** không được phục hồi trạng thái cũ vì lý do bảo mật hoặc tính đúng đắn.
- **Unknown:** chưa có bằng chứng về khả năng tương thích; cần dừng và đánh giá trước khi thao tác.

Cần lập danh mục này trước khi phát hành. Nếu chỉ ghi “có thể rollback image”, runbook chưa mô tả đầy đủ khả năng phục hồi của release.

## 3. Quản lý phiên bản secret và credential

Secret là dữ liệu xác thực hoặc bảo vệ tài nguyên, chẳng hạn password, API key, token, certificate private key, signing key hoặc credential database. Secret thường được lưu trong secret manager và được ứng dụng lấy khi khởi động hoặc trong lúc chạy.

Một secret cần có metadata quản lý vòng đời:

- Secret identifier ổn định.
- Version hoặc revision bất biến.
- Owner và mục đích sử dụng.
- Service, environment và dependency được phép truy cập.
- Thời điểm tạo, kích hoạt, hết hạn và thu hồi.
- Trạng thái: pending, active, retiring, revoked hoặc expired.
- Cách phân phối và refresh.
- Các phiên bản ứng dụng còn phụ thuộc.
- Quy trình rotation, recovery và audit.

### Tham chiếu version thay vì chỉ dùng alias

Secret manager thường hỗ trợ tham chiếu theo version cụ thể hoặc alias như current/latest. Tham chiếu alias thuận tiện khi rotation nhưng có thể khiến cùng một artifact nhận các giá trị khác nhau theo thời điểm. Điều đó gây khó tái hiện lỗi và làm cho rollback phụ thuộc trạng thái alias hiện tại.

Với release cần tính tái lập, nên ghi lại secret identifier và version/revision được phép dùng trong release metadata, nhưng tuyệt đối không ghi giá trị secret vào manifest hoặc log. Nếu dùng alias động, phải ghi rõ policy resolution, thời điểm đọc và version thực tế mà instance đã nhận.

Không nên pin một secret version đã hết hạn hoặc bị thu hồi chỉ vì release trước từng dùng nó. Version metadata giúp truy vết; quyết định kích hoạt lại vẫn cần kiểm tra trạng thái bảo mật.

### Không đưa secret vào artifact hoặc source control

Không đóng gói secret trực tiếp trong image, binary, source repository, build argument hoặc release bundle. Artifact cần có thể được sao chép giữa môi trường mà không mang theo credential của môi trường khác. Secret được cấp tại runtime qua identity và secret manager phù hợp với environment.

Nếu secret đã từng xuất hiện trong image hoặc log, việc rollback về artifact cũ có thể khôi phục lại giá trị đã lộ. Cần xử lý như sự cố credential exposure: thu hồi, rotate, đánh giá phạm vi và build artifact sạch.

## 4. Rotation có overlap để giữ đường rollback

Credential rotation an toàn thường dùng giai đoạn overlap, trong đó credential cũ và mới cùng hợp lệ trong thời gian chuyển đổi. Điều này cho phép phiên bản mới chuyển sang credential mới mà phiên bản cũ vẫn có thể hoạt động trong rollback window.

Một trình tự điển hình:

1. Tạo credential mới với quyền tối thiểu cần thiết.
2. Cấu hình dependency chấp nhận cả credential cũ và mới nếu nền tảng hỗ trợ.
3. Cấp credential mới cho workload hoặc secret manager.
4. Triển khai phiên bản ứng dụng có thể sử dụng credential mới.
5. Xác minh kết nối và thao tác thực tế bằng credential mới.
6. Chuyển toàn bộ instance, worker và job sang credential mới.
7. Theo dõi để xác nhận không còn consumer dùng credential cũ.
8. Kết thúc rollback window hoặc đạt điều kiện an toàn đã định.
9. Thu hồi credential cũ và xác minh không còn request phụ thuộc.

Overlap không có nghĩa giữ hai credential hợp lệ vô thời hạn. Thời gian overlap cần đủ cho rolling update, job định kỳ, worker ít hoạt động và rollback decision, đồng thời giới hạn cửa sổ credential cũ còn được sử dụng.

### Khi nào không được overlap?

Nếu credential cũ bị lộ hoặc có dấu hiệu bị lạm dụng, giữ nó hợp lệ có thể tiếp tục mở cửa cho kẻ tấn công. Khi đó, ưu tiên thu hồi khẩn cấp và dùng credential mới; khả năng rollback phải được điều chỉnh theo hướng forward-fix. Không phục hồi credential bị xâm phạm chỉ để đưa ứng dụng cũ trở lại.

### Credential có thể không hỗ trợ hai giá trị cùng lúc

Một số dịch vụ chỉ cho phép một password hoặc một key hoạt động tại một thời điểm. Có thể tạo user/identity thứ hai, dùng dual-key mechanism, hoặc chuyển qua proxy/secret broker hỗ trợ nhiều credential. Nếu không có overlap, cần lên kế hoạch cutover có kiểm soát, kiểm tra khả năng reconnect và xác định phiên bản nào sẽ được dùng sau khi credential đổi.

## 5. Certificate, trust store và khóa mã hóa

Certificate và encryption key có vòng đời khác password thông thường. Thay đổi CA, certificate chain hoặc thuật toán có thể khiến phiên bản cũ không còn thiết lập được TLS. Thay đổi key mã hóa có thể ảnh hưởng đến khả năng đọc dữ liệu đã ghi.

### Certificate rotation

Khi thay certificate server hoặc client:

- Cài certificate mới và chain cần thiết trước thời điểm chuyển.
- Nếu đổi CA, phân phối trust bundle chứa CA cũ và mới trong giai đoạn overlap khi phù hợp.
- Triển khai client có thể tin cả chain được hỗ trợ.
- Chuyển endpoint sang certificate mới.
- Xác minh handshake, hostname, SAN, expiry và mutual TLS identity.
- Theo dõi client cũ còn dùng trust store cũ.
- Chỉ loại CA hoặc certificate cũ khi không còn kết nối hợp lệ phụ thuộc nó.

Nếu CA cũ bị compromise, không thể mặc định giữ trust cũ trong toàn bộ rollback window. Cần đánh giá nguy cơ, thu hồi và chuyển sang certificate mới; có thể cần forward-fix client thay vì rollback.

### Encryption key rotation

Phân biệt key dùng để mã hóa dữ liệu mới với key cần thiết để giải mã dữ liệu đã lưu. Nhiều hệ thống hỗ trợ key versioning hoặc envelope encryption: dữ liệu được mã hóa bằng data encryption key, còn key đó được bảo vệ bởi key encryption key trong KMS.

Một chiến lược rotation có thể giữ khả năng decrypt bằng key cũ trong khi dữ liệu mới dùng key mới. Việc loại bỏ key cũ chỉ được thực hiện sau khi re-encryption hoặc data migration hoàn tất và đã xác minh không còn dữ liệu cần key cũ.

Rollback ứng dụng không nên tự động hạ key version. Nếu dữ liệu mới đã được mã hóa bằng key mới, phiên bản cũ cần có quyền decrypt key mới hoặc có lớp tương thích. Không xóa key cũ trước khi backup, snapshot, archive và dữ liệu đang hoạt động đã được xử lý theo retention policy.

### Signing key và artifact verification

Signing key dùng để ký artifact hoặc attestation cần được quản lý riêng với runtime credential. Nếu signing key bị rotate hoặc revoke, artifact cũ có thể không còn được policy chấp nhận khi deploy lại. Cần xác định trust policy hỗ trợ key cũ đến đâu, lưu public key/certificate cần thiết và có cách xác minh artifact đã ký trước đó.

Nếu key bị compromise, không nới lỏng verification chỉ để deploy lại artifact cũ. Hãy ký lại artifact đã xác minh bằng key tin cậy mới hoặc phát hành bản sửa theo quy trình được phê duyệt.

## 6. Quyền IAM, RBAC và service identity

Permission quyết định workload có thể làm gì với tài nguyên. Một thay đổi IAM hoặc RBAC có thể làm phiên bản mới hoạt động nhưng khiến phiên bản cũ không thể khôi phục, hoặc ngược lại có thể mở rộng quyền quá mức khi rollback.

Các loại quyền thường liên quan:

- Cloud IAM role và policy.
- Kubernetes service account, Role và RoleBinding.
- Database user, role và grant.
- Object storage bucket policy.
- Network policy, firewall rule và security group.
- Secret manager access policy.
- KMS key policy và grant.
- API scope, OAuth client permission và identity provider role.

### Identity theo workload

Ưu tiên identity gắn với workload như service account, managed identity hoặc workload identity federation thay vì credential tĩnh dùng chung. Mỗi service/environment nên có identity riêng với quyền tối thiểu. Release mới có thể cần quyền bổ sung; hãy cấp quyền có kiểm soát trước khi bật code path sử dụng quyền đó.

Không nên dùng một role quản trị rộng cho cả ứng dụng và pipeline. Runtime identity chỉ nên có quyền phục vụ request; deployment identity chỉ có quyền thay đổi tài nguyên triển khai cần thiết; break-glass identity cần được bảo vệ và audit riêng.

### Permission compatibility matrix

Trước khi thu hẹp hoặc thay đổi quyền, lập ma trận theo phiên bản và thao tác:

| Phiên bản | Thao tác cần quyền | Permission hiện tại | Kết quả |
|---|---|---|---|
| App N | Đọc bảng orders | db:orders:read | Được hỗ trợ |
| App N | Ghi bảng orders | db:orders:write | Được hỗ trợ |
| App N+1 | Đọc bảng orders_v2 | db:orders_v2:read | Cần cấp trước rollout |
| App N+1 | Ghi object mới | storage:object:create | Cần xác minh policy |
| Rollback về N | Đọc dữ liệu cũ | db:orders:read | Phải còn hợp lệ trong rollback window |

Ma trận cần bao gồm các thao tác startup, health check, request path, worker, scheduled job, migration và recovery. Một permission chỉ dùng mỗi đêm cho batch job có thể không xuất hiện trong smoke test sau deploy.

### Thu hẹp quyền không đồng nghĩa rollback policy cũ

Nếu phiên bản mới cần quyền mới, có thể cấp trước với scope nhỏ, sau đó deploy. Khi rollback, không nhất thiết xóa quyền mới ngay nếu nó không tạo rủi ro; nhưng cần review. Nếu thay đổi đã loại bỏ một quyền nguy hiểm, không khôi phục quyền đó chỉ để chạy code cũ. Thay vào đó, xác định phiên bản cũ có thể chạy với quyền tối thiểu đã chỉnh sửa hay cần bản forward-fix.

## 7. Database grants và quyền migration

Database permissions thường có ít nhất hai loại identity: runtime identity và migration identity. Runtime app có thể chỉ cần SELECT/INSERT/UPDATE trên schema nghiệp vụ; migration job cần quyền DDL cao hơn.

Không nên cấp quyền DDL rộng cho mọi instance ứng dụng để tiện deploy. Tách migration principal, giới hạn thời gian và phạm vi sử dụng, đồng thời lưu audit về schema change.

Khi thay đổi grant:

- Xác định query và thao tác mà phiên bản N, N+1 thực hiện.
- Cấp quyền mới trước khi deploy nếu code mới cần.
- Xác minh grant trên đúng database/schema/role.
- Giữ quyền cũ đủ lâu cho worker và rollback nếu còn an toàn.
- Không giữ superuser hoặc owner quyền rộng cho runtime.
- Thu hồi quyền migration sau khi bước migration hoàn tất nếu policy yêu cầu.
- Kiểm tra stored procedure, trigger và job có identity riêng không.

Nếu rollback app cần đọc cột cũ nhưng migration đã xóa cột hoặc grant đã bị thu hồi, app có thể khởi động nhưng thất bại khi thực hiện request. Vì vậy, permission review phải đi cùng schema compatibility review.

## 8. Configuration revision và khả năng tái lập release

Configuration quyết định endpoint, timeout, feature flag, pool size, routing, behavior và cách ứng dụng sử dụng dependency. Một artifact cũ có thể không hiểu config mới; config cũ có thể trỏ đến endpoint hoặc credential đã bị loại bỏ.

Mỗi release nên có configuration revision hoặc snapshot reference để biết chính xác cấu hình nào được áp dụng. Không nhất thiết sao chép mọi giá trị cấu hình vào release record; có thể lưu immutable revision và tham chiếu an toàn. Secret value phải luôn nằm trong secret manager, không xuất hiện trong snapshot thường.

### Immutable configuration revision

Thay vì sửa một config object dùng chung tại chỗ, tạo revision mới có định danh. Deployment khai báo revision cần dùng; rollback có thể tham chiếu revision trước nếu revision đó vẫn hợp lệ và tương thích với trạng thái dependency hiện tại.

Cần ghi:

- Config ID và revision.
- Service/environment/region.
- Schema version.
- Thời điểm tạo và người thay đổi.
- Thay đổi so với revision trước.
- Compatibility range của ứng dụng.
- Secret references theo identifier/version, không có secret value.
- Validation result và release/change ID.

Config revision bất biến giúp truy vết và giảm rủi ro instance đọc các trường khác nhau trong khi cấu hình đang được sửa. Tuy nhiên, tham chiếu lại revision cũ chỉ an toàn khi endpoint, secret, policy và schema vẫn tương thích.

### Config drift

Config drift xảy ra khi trạng thái thực tế khác với cấu hình đã review hoặc release record. Drift có thể do thao tác thủ công, controller, console, secret alias hoặc biến môi trường thay đổi. Khi điều tra rollback, cần so sánh desired config với effective config trên instance và xác định revision thực tế đã được nạp.

Không nên giả định mọi replica cùng đọc một config revision. Một số SDK refresh cấu hình bất đồng bộ; cần theo dõi revision và thời điểm áp dụng theo instance.

## 9. Thay đổi config có thể phá vỡ tương thích

Một config change tưởng như nhỏ có thể khiến phiên bản cũ không hoạt động:

- Đổi tên hoặc xóa key.
- Đổi kiểu dữ liệu, ví dụ number thành string.
- Đổi đơn vị, ví dụ timeout milliseconds thành seconds.
- Đổi default hoặc semantics của giá trị.
- Đổi endpoint, DNS name hoặc TLS trust.
- Giảm timeout đến mức request cũ không hoàn tất.
- Thay pool size hoặc concurrency khiến database quá tải.
- Bật feature flag yêu cầu schema hoặc API mới.
- Thay format log hoặc protocol mà agent cũ không hiểu.
- Thay đường dẫn file, mount hoặc permission của volume.

### Quy tắc expand-and-contract cho config

Một cách chuyển đổi an toàn:

1. Thêm key mới với default tương thích, giữ key cũ.
2. Triển khai phiên bản có thể đọc cả hai key.
3. Chuyển config sang key mới và xác minh effective value.
4. Theo dõi toàn bộ instance, worker và job.
5. Hết rollback window và xác nhận không còn consumer cũ.
6. Xóa key cũ trong một release sau.

Nếu phiên bản cũ chỉ đọc key cũ, xóa key ngay trong lúc rolling update sẽ làm các instance cũ thất bại. Tương tự, nếu key mới được bật trước khi code mới triển khai, ứng dụng cũ có thể đọc sai kiểu hoặc bỏ qua cấu hình bắt buộc.

### Validation và default

Config schema cần validation trước khi deploy: type, required field, range, enum và cross-field constraints. Default phải được định nghĩa rõ trong code hoặc config schema; không để một instance tự suy ra giá trị khác khi thiếu key.

Nếu config không hợp lệ, ứng dụng nên fail với thông báo rõ ràng hoặc chuyển sang chế độ an toàn đã định nghĩa. Không âm thầm dùng default không tương thích rồi báo healthy.

## 10. Feature flag, rollout và rollback

Feature flag có thể tách thời điểm deploy code khỏi thời điểm bật tính năng. Tuy nhiên, flag có thể điều khiển đường ghi dữ liệu, API mới hoặc quyền mới, nên việc tắt flag không tự động đảo mọi side effect.

Trước khi bật flag:

- Xác minh mọi phiên bản đang nhận traffic hiểu trạng thái flag.
- Xác minh schema và permission cần thiết đã sẵn sàng.
- Kiểm tra default khi flag service lỗi hoặc config stale.
- Theo dõi config revision và propagation đến các instance.
- Có kill switch và owner được phép sử dụng.
- Xác định thao tác nào đã phát sinh dữ liệu không thể đảo ngược.

Khi rollback:

- Có thể tắt flag để ngừng nhánh chức năng nếu code cũ vẫn tồn tại.
- Kiểm tra request hoặc job đang chạy có thể tiếp tục dùng trạng thái flag đã đọc trước đó.
- Xác minh dữ liệu được ghi bởi nhánh mới có thể đọc bởi phiên bản cũ.
- Không bật lại flag chỉ để khôi phục một hành vi đã bị phát hiện không an toàn.
- Nếu flag điều khiển permission hoặc secret path, kiểm tra quyền và credential tương ứng vẫn hợp lệ.

Một flag có thể chuyển sang false trong khi ứng dụng vẫn giữ cache hoặc SDK chưa nhận revision mới. Cần xác minh propagation và hành vi thực tế trên fleet, không chỉ dựa vào trạng thái hiển thị trên control plane.

## 11. External dependency, allowlist và endpoint

Ứng dụng thường kết nối tới database, payment gateway, identity provider, object storage, message broker hoặc API của đối tác. Một release có thể thay endpoint, credential, TLS policy, IP allowlist hoặc API scope.

Các thay đổi này cần có kế hoạch tương thích:

- Endpoint mới có thể được cấu hình và kiểm tra trước khi chuyển traffic.
- DNS TTL và cache có thể làm một số instance tiếp tục dùng địa chỉ cũ.
- Firewall/allowlist cần cho phép cả nguồn cũ và mới trong giai đoạn chuyển nếu phù hợp.
- Credential mới phải được chấp nhận ở dependency trước khi ứng dụng sử dụng.
- API version mới cần giữ contract với consumer cũ trong rollback window.
- Certificate trust phải hỗ trợ cả hai bên trong thời gian chuyển tiếp.
- Quota và rate limit cần đủ cho cả hai phiên bản cùng hoạt động.
- Circuit breaker và retry policy không được làm tăng tải khi endpoint mới lỗi.

Nếu đối tác đã ngừng endpoint cũ, rollback ứng dụng về phiên bản trước có thể không còn khả thi. Cần dùng adapter, proxy hoặc forward-fix để phiên bản được hỗ trợ tiếp tục giao tiếp với dependency mới.

### DNS và routing

Thay đổi DNS hoặc service discovery có thể lan truyền không đồng thời. Một số instance còn cache địa chỉ cũ, một số instance đã dùng địa chỉ mới. Trước khi rollback, xác minh cả hai endpoint có còn hoạt động và certificate/credential có phù hợp. Không giả định DNS đổi ngược sẽ lập tức đưa mọi kết nối về trạng thái cũ.

## 12. Break-glass access và quyền thực hiện rollback

Trong incident, nhóm cần có khả năng thực hiện rollback ngay cả khi hệ thống quyền hoặc pipeline gặp lỗi. Tuy nhiên, quyền khẩn cấp quá rộng hoặc không được kiểm soát có thể trở thành đường tấn công.

Break-glass access là cơ chế truy cập khẩn cấp có giới hạn, dùng khi đường vận hành thông thường không khả dụng. Cần thiết kế:

- Identity riêng, không dùng chung tài khoản cá nhân.
- MFA hoặc cơ chế xác thực mạnh.
- Quyền tối thiểu đủ thực hiện thao tác recovery.
- Quy trình cấp quyền theo thời hạn (just-in-time) nếu nền tảng hỗ trợ.
- Audit đầy đủ người yêu cầu, người phê duyệt, thời điểm và thao tác.
- Alert khi break-glass được kích hoạt.
- Credential được bảo vệ và kiểm tra định kỳ.
- Hậu kiểm sau incident, thu hồi quyền tạm thời và rotate nếu cần.

### Kiểm tra rollback principal trước release

Pipeline có thể deploy thành công nhờ service account có quyền rộng, nhưng pipeline rollback hoặc operator có thể dùng identity khác không đủ quyền. Trước release, cần xác minh principal thực hiện rollback có thể:

- Đọc release/deployment metadata.
- Chọn artifact đã được phê duyệt.
- Cập nhật workload và routing trong phạm vi cho phép.
- Đọc config revision và tham chiếu secret hợp lệ.
- Quan sát trạng thái rollout và health.
- Thực hiện bước phục hồi được runbook quy định.

Không cần cấp quyền quản trị toàn cụm cho mọi on-call. Có thể tạo role recovery chuyên biệt, giới hạn namespace/service và yêu cầu audit/approval cho thao tác nhạy cảm.

### Khi hệ thống identity bị lỗi

Nếu identity provider hoặc secret manager không truy cập được, pipeline có thể không lấy được credential để rollback. Cần xác định cơ chế dự phòng được phê duyệt, phạm vi hoạt động và thời gian hiệu lực. Không lưu password khẩn cấp trong script hoặc tài liệu không bảo vệ. Kiểm tra break-glass theo lịch để bảo đảm nó hoạt động nhưng không để quyền tồn tại rộng hơn cần thiết.

## 13. Xác định rollback compatibility matrix

Trước mỗi release, lập ma trận tương thích cho phiên bản hiện tại, phiên bản mới và trạng thái bên ngoài artifact.

Ví dụ:

| Thành phần | Trước release | Sau release | Rollback về N |
|---|---|---|---|
| App artifact | N | N+1 | N còn trong registry và runtime hỗ trợ |
| Database credential | Secret v12 | v12 và v13 cùng hợp lệ | N dùng được v12 trong overlap window |
| IAM permission | Policy P7 | P7 + quyền mới P8 | P7 vẫn hợp lệ; không khôi phục quyền đã bị cấm |
| Application config | Config r31 | Config r32, schema tương thích | N có thể đọc r32 hoặc tham chiếu r31 nếu endpoint còn hoạt động |
| TLS trust | CA-A | CA-A + CA-B | N vẫn tin CA-B nếu endpoint đã chuyển certificate |
| Database schema | S20 | S21 expanded | N đọc/ghi được S21 |
| External API | API v1 | API v1 và v2 | N tiếp tục dùng v1 trong thời gian hỗ trợ |

Mỗi ô cần trạng thái rõ ràng: supported, conditional, unsupported hoặc unknown. Ghi điều kiện như “chỉ khi credential v12 chưa bị thu hồi”, “chỉ khi schema còn cột cũ” hoặc “chỉ khi endpoint v1 còn được đối tác hỗ trợ”.

### Kiểm tra cả thao tác và thời gian

Ma trận không chỉ ghi phiên bản. Cần ghi hành động và khoảng thời gian: startup, request, worker, migration, backup/restore, rollback. Một credential có thể hoạt động ở thời điểm deploy nhưng hết hạn trước khi rollback window kết thúc.

Kiểm tra scheduled jobs và consumer ít hoạt động. Nếu một job chạy mỗi 24 giờ vẫn dùng secret cũ, việc không thấy request trong 30 phút không chứng minh có thể thu hồi credential.

## 14. Quy trình thay đổi an toàn theo thứ tự

Thay đổi secret, permission và config nên được thực hiện theo trình tự giúp cả phiên bản cũ và mới hoạt động trong giai đoạn chuyển tiếp.

Một quy trình tham khảo:

1. **Inventory:** xác định dependency, identity, secret, policy và config mà các phiên bản dùng.
2. **Compatibility review:** lập ma trận N/N+1, xác định thay đổi backward-compatible và forward-only.
3. **Prepare:** tạo secret hoặc permission mới, mở endpoint/schema/config theo cách tương thích.
4. **Validate:** kiểm tra quyền, secret retrieval, config schema và kết nối trước khi chuyển workload.
5. **Deploy compatible artifact:** triển khai phiên bản hiểu cả trạng thái cũ và mới.
6. **Switch gradually:** chuyển instance, worker, traffic hoặc config theo batch.
7. **Observe:** theo dõi auth failure, permission denied, dependency latency, error rate và config revision.
8. **Rollback checkpoint:** xác nhận phiên bản N vẫn chạy với trạng thái bên ngoài hiện tại.
9. **Retire old state:** chỉ thu hồi secret/quyền/endpoint cũ khi hết rollback window và không còn consumer.
10. **Record:** lưu revision, owner, evidence và trạng thái cuối.

### Chuẩn bị trước khi xóa hoặc thu hồi

Trước khi revoke một credential hoặc xóa permission, kiểm tra:

- Không còn instance đang dùng.
- Không còn worker, job, cron hoặc integration ít hoạt động.
- Không còn session/connection dài dùng credential cũ.
- Không còn backup/restore path cần key hoặc certificate cũ.
- Rollback window đã kết thúc hoặc có phương án forward-fix.
- Owner và security policy cho phép thu hồi.
- Có bằng chứng từ audit/telemetry thay vì suy đoán.

## 15. Khi rollback không còn an toàn: forward-fix và compensation

Có những tình huống không nên khôi phục trạng thái cũ:

- Credential cũ bị lộ hoặc bị thu hồi theo incident response.
- Certificate hoặc CA cũ đã bị compromise.
- Permission cũ cho phép truy cập vượt quá chính sách hiện tại.
- Endpoint hoặc API cũ đã bị nhà cung cấp ngừng hỗ trợ.
- Config cũ chứa secret, endpoint hoặc thuật toán không còn được phép.
- Dữ liệu đã được ghi theo định dạng mới mà phiên bản cũ không đọc được.
- Key mã hóa cũ không còn khả dụng theo chính sách hoặc đã bị revoke.

Trong các trường hợp này, có thể chọn:

- **Forward-fix:** triển khai phiên bản mới sửa lỗi nhưng tiếp tục dùng secret, permission và config hiện tại.
- **Compatibility adapter:** thêm lớp chuyển đổi để phiên bản được hỗ trợ giao tiếp với dependency mới.
- **Compensation:** thực hiện thao tác bù cho side effect đã xảy ra.
- **Traffic isolation:** giảm hoặc chuyển traffic sang thành phần còn tương thích.
- **Feature disable:** tắt nhánh chức năng gây lỗi nếu có thể làm an toàn.
- **Controlled recovery:** tạm dừng thao tác, khôi phục dependency hoặc dữ liệu theo runbook.

Không gọi một hành động là rollback nếu nó chỉ khôi phục image nhưng giữ các dependency ở trạng thái không tương thích. Release record cần ghi rõ đã rollback artifact, rollback config hay thực hiện forward-fix.

## 16. Xử lý các tình huống thường gặp

| Tình huống | Rủi ro khi rollback | Hướng xử lý |
|---|---|---|
| Secret mới đã được cấp, secret cũ còn hợp lệ | Phiên bản N có thể tiếp tục dùng secret cũ | Giữ overlap có thời hạn, xác minh consumer rồi mới revoke |
| Secret cũ bị lộ và đã revoke | N không thể xác thực bằng credential cũ | Không khôi phục secret; cấp credential mới và dùng forward-fix nếu N không hỗ trợ |
| IAM policy mới thu hẹp quyền | N có thể cần quyền đã bị loại bỏ | Xác minh thao tác thực tế; giữ quyền tối thiểu cần thiết hoặc sửa code |
| Quyền mới được cấp rộng | Rollback có thể để lại quyền dư | Thu hẹp quyền độc lập nếu không ảnh hưởng N; audit và xác minh |
| Config key bị xóa | N không đọc được cấu hình mới | Khôi phục key tương thích hoặc dùng bản app hỗ trợ cả hai |
| Endpoint cũ bị ngừng | N không kết nối được dependency | Adapter hoặc forward-fix sang endpoint mới |
| CA cũ bị revoke | N không tin certificate mới hoặc không thể xác thực | Cập nhật trust bundle; không phục hồi CA bị compromise |
| KMS key đổi version | N không giải mã được dữ liệu mới | Duy trì decrypt path an toàn hoặc nâng cấp app; không xóa key khi dữ liệu còn phụ thuộc |
| Rollback principal mất quyền | Pipeline không thể cập nhật workload | Kiểm tra recovery role và break-glass trước release |
| Secret manager outage | App không lấy được secret khi khởi động | Dùng cache/last-known-good theo policy, phục hồi control plane hoặc recovery path được duyệt |

### Secret manager unavailable

Nếu ứng dụng đang chạy có secret đã nạp trong memory, một outage của secret manager có thể không làm request hiện tại thất bại ngay. Nhưng instance restart hoặc autoscaling có thể không khởi động được. Cần quan sát cả request path lẫn khả năng tạo instance mới.

Last-known-good cache chỉ phù hợp khi policy cho phép và secret chưa hết hạn/thu hồi. Không dùng cache để giữ credential đã bị compromise. Cần phân biệt outage của secret manager với trạng thái secret bị revoke.

### Permission denied sau rollback

Nếu app cũ nhận 403 hoặc database permission denied, kiểm tra identity thực tế, policy revision, resource scope và audit log. Không giải quyết bằng cách cấp wildcard hoặc admin role ngay lập tức. Cấp quyền tối thiểu cho thao tác cần thiết hoặc phát hành bản sửa tương thích với policy hiện hành.

## 17. Kiểm thử rollback của secret, permission và config

Rollback readiness phải được kiểm thử trước khi có incident. Một kế hoạch kiểm thử nên bao phủ cả trạng thái bình thường và lỗi của control plane.

Các bài kiểm thử cần cân nhắc:

- Deploy N+1 với secret mới trong khi secret cũ vẫn hợp lệ; xác minh N có thể hoạt động trong overlap.
- Revoke credential cũ trong môi trường thử nghiệm; xác minh quy trình forward-fix không phụ thuộc credential đó.
- Thu hẹp IAM/RBAC; xác minh N và N+1 chỉ dùng quyền đã được phê duyệt.
- Khôi phục config revision cũ; xác minh endpoint, schema và secret reference còn hợp lệ.
- Cập nhật trust bundle; kiểm tra handshake của client/server cũ và mới.
- Xoay KMS key; xác minh đọc dữ liệu cũ/mới và restore backup.
- Thử rollback khi secret manager tạm thời không truy cập được.
- Thực hiện recovery bằng đúng rollback principal và break-glass policy.
- Kiểm tra scheduled job, worker và consumer ít hoạt động.
- Đối soát audit log sau khi rollback hoặc forward-fix.

### Kiểm thử không nên làm lộ secret

Test report chỉ nên ghi secret identifier/version, kết quả xác thực và mã lỗi đã chuẩn hóa. Không in secret value, token, private key hoặc header Authorization vào log. Dữ liệu thử nghiệm phải được cô lập và credential test phải được thu hồi sau bài kiểm tra nếu policy yêu cầu.

### Tiêu chí pass

Một rollback test chỉ PASS khi:

- Artifact cũ khởi động được với trạng thái dependency được giữ lại.
- Identity có đủ quyền tối thiểu cho các thao tác cần thiết.
- Secret/certificate còn hợp lệ và được cấp đúng environment.
- Config được đọc đúng schema và revision.
- Các luồng request/worker trọng yếu hoàn thành.
- Không phục hồi credential hoặc permission đã bị cấm.
- Có evidence, thời gian, owner và giới hạn đã biết.

Nếu test chỉ chứng minh image có thể deploy nhưng không xác minh authentication, authorization và dependency, đó là deployment test, chưa phải rollback readiness test.

## 18. Release manifest và recovery bundle

Mỗi release nên có manifest mô tả những trạng thái cần thiết để vận hành và phục hồi. Manifest không chứa secret value hoặc dữ liệu nhạy cảm; nó lưu định danh và tham chiếu tới hệ thống có kiểm soát.

Các trường có thể gồm:

| Trường | Nội dung |
|---|---|
| Release ID | Định danh duy nhất của release |
| Artifact | Version, immutable digest, source revision |
| Runtime | Runtime/platform version và compatibility requirement |
| Config | Config ID, immutable revision và schema version |
| Secret references | Secret identifiers và version policy, không có giá trị |
| Identity | Workload identity, role/policy revision |
| Dependencies | API/schema version, endpoint class và trust bundle revision |
| Data changes | Migration ID, schema revision và rollback constraints |
| Feature flags | Flag key, expected state và compatibility requirement |
| Rollback plan | Artifact đích, preconditions, owner và stop conditions |
| Recovery permissions | Principal/role được phép thực hiện recovery |
| Evidence | Verification, scan, approval và rollback test references |

Recovery bundle có thể gồm runbook, release manifest, artifact reference, config revision, dependency map, verification evidence và lệnh/automation đã được review. Secret thực tế vẫn được lấy từ secret manager theo quyền và policy tại thời điểm thực hiện.

### Không biến manifest thành bản sao bí mật

Không export password, private key, access token hoặc connection string có credential vào YAML release. Nếu cần khôi phục, manifest chỉ chỉ đến secret identifier và version đã được xác minh. Hệ thống recovery phải kiểm tra secret còn active và không bị revoke trước khi sử dụng.

## 19. Ownership, audit và change control

Thay đổi secret, permission và config production có thể tác động toàn bộ service dù không deploy binary. Chúng cần được quản lý như production change có owner và audit.

Mỗi thay đổi cần ghi:

- Change ID và release liên quan.
- Actor, approver và owner.
- Resource/secret/policy/config identifier.
- Revision trước và sau.
- Mục đích, phạm vi và thời gian áp dụng.
- Tác động tương thích và rollback constraint.
- Kết quả validation.
- Thời điểm overlap bắt đầu/kết thúc.
- Điều kiện thu hồi hoặc deprecation.
- Exception, expiry và risk acceptance nếu có.

### Phân tách trách nhiệm

Người tạo secret không nhất thiết là người phê duyệt quyền truy cập. Pipeline có thể tạo config revision nhưng service owner phải xác nhận semantics. Security team có thể phê duyệt ngoại lệ cho credential rotation; operator thực hiện recovery theo quyền giới hạn.

Không chia sẻ tài khoản hoặc dùng cùng credential cho nhiều môi trường. Dev/staging/prod cần secret và identity riêng, ngay cả khi cấu hình có cấu trúc giống nhau.

### Theo dõi drift và thay đổi ngoài pipeline

Console edit hoặc thao tác thủ công có thể thay đổi policy mà không đi qua release workflow. Cần audit event và drift detection để phát hiện. Khi drift xuất hiện trong rollback window, pipeline phải đọc trạng thái thực tế trước khi khôi phục config cũ; nếu không, nó có thể ghi đè một thay đổi bảo mật được thực hiện khẩn cấp.

## 20. Ví dụ: rollback orders-api sau khi rotate credential và thay policy

Một nhóm chuẩn bị phát hành orders-api 4.8.0. Bản mới dùng database user orders_runtime_v2, thêm quyền đọc bảng order_projection_v2 và sử dụng config revision 42. Phiên bản 4.7.0 đang chạy với database user orders_runtime_v1 và config revision 41.

Kế hoạch chuẩn bị:

1. Tạo orders_runtime_v2 với quyền tối thiểu, giữ orders_runtime_v1 hoạt động.
2. Thêm grant đọc bảng mới và xác minh quyền trên môi trường thử nghiệm.
3. Tạo config revision 42 có cả endpoint/key tương thích cần thiết.
4. Triển khai 4.8.0 theo canary; xác minh instance nhận đúng secret version và config revision.
5. Theo dõi authentication failure, permission denied, query latency và business success.
6. Giữ credential v1 trong rollback window, trừ khi có lý do bảo mật buộc phải revoke.
7. Chỉ thu hồi v1 sau khi không còn instance, worker hoặc job sử dụng và owner xác nhận.

Trong canary, nhóm phát hiện lỗi xử lý ở 4.8.0 và quyết định quay lại 4.7.0. Trước khi rollback, họ xác minh:

- orders_runtime_v1 vẫn active và chưa bị thu hồi.
- Policy hiện tại vẫn cho v1 quyền đọc/ghi cần thiết.
- Config revision 41 vẫn tương thích với endpoint hiện tại.
- Schema mới chỉ được expand, chưa xóa field cũ.
- Dữ liệu do 4.8.0 ghi vẫn đọc được bởi 4.7.0.
- Rollback principal có quyền cập nhật workload và xác minh readiness.

Nếu tất cả điều kiện đạt, pipeline triển khai artifact 4.7.0, xác minh traffic và ghi rollback record. Credential v2 và grant mới có thể được giữ tạm nếu không tạo rủi ro, nhưng phải được review và thu hẹp sau đó.

Nếu credential v1 đã bị revoke vì phát hiện compromise, nhóm không được kích hoạt lại v1. Khi đó, 4.7.0 chỉ có thể chạy nếu được cấu hình để dùng credential v2 và policy hiện hành; nếu không, cần forward-fix hoặc phát hành bản tương thích. Trạng thái này phải được ghi là forward-fix, không báo rollback thành công.

## 21. Checklist bảo đảm rollback cho secret, permission và config

**Inventory và thiết kế:**

- [ ] Liệt kê secret, certificate, KMS key, IAM/RBAC, database grant và config liên quan.
- [ ] Ghi version/revision và owner cho từng đối tượng.
- [ ] Xác định phiên bản ứng dụng nào còn phụ thuộc trạng thái cũ.
- [ ] Lập compatibility matrix cho N, N+1, worker, job và recovery principal.
- [ ] Phân loại thay đổi reversible, backward-compatible, forward-only hoặc security-critical.
- [ ] Không đưa secret value vào source, image, manifest hoặc log.

**Trước khi thay đổi:**

- [ ] Tạo credential/quyền/cấu hình mới trước khi workload cần dùng.
- [ ] Dùng overlap có thời hạn nếu an toàn và nền tảng hỗ trợ.
- [ ] Xác minh secret retrieval, IAM/RBAC, endpoint, TLS và config validation.
- [ ] Xác minh runtime identity và rollback identity riêng biệt.
- [ ] Kiểm tra database schema và dữ liệu tương thích với phiên bản trước.
- [ ] Ghi rollback preconditions, stop conditions và owner.
- [ ] Kiểm tra break-glass access theo quy trình.

**Trong rollout và rollback window:**

- [ ] Theo dõi secret version và config revision thực tế trên instance.
- [ ] Theo dõi authentication failure, permission denied và dependency errors.
- [ ] Xác minh worker, cron job, queue consumer và session dài.
- [ ] Giữ credential/quyền cũ chỉ khi còn cần và vẫn an toàn.
- [ ] Đối chiếu effective policy/config với release manifest.
- [ ] Nếu rollback, kiểm tra secret chưa revoke và quyền vẫn hợp lệ.
- [ ] Không khôi phục credential, certificate hoặc permission bị cấm vì lý do bảo mật.

**Trước khi thu hồi trạng thái cũ:**

- [ ] Không còn instance hoặc consumer dùng secret/quyền/config cũ.
- [ ] Hết rollback window hoặc có phương án forward-fix đã kiểm thử.
- [ ] Scheduled job và backup/restore path đã được kiểm tra.
- [ ] KMS data/key dependency đã được xử lý và xác minh.
- [ ] Owner/security phê duyệt thu hồi theo policy.
- [ ] Audit, evidence và release manifest được cập nhật.
- [ ] Exception có owner, biện pháp giảm thiểu và expiry.

## 22. Kết nối secret, permission và configuration với độ tin cậy rollback

Khả năng rollback phụ thuộc vào trạng thái mà phiên bản cũ cần để tiếp tục hoạt động. Secret có thể hết hạn hoặc bị thu hồi; permission có thể đã được thu hẹp; config có thể đổi schema hoặc endpoint; certificate và encryption key có thể làm mất khả năng xác thực hoặc đọc dữ liệu. Vì vậy, rollback phải được đánh giá trên toàn bộ release state, không chỉ artifact.

Thiết kế tốt bắt đầu bằng inventory và compatibility matrix, sau đó dùng versioning, immutable config revision, credential overlap có thời hạn, permission tối thiểu và thứ tự thay đổi có kiểm soát. Trước khi thu hồi trạng thái cũ, cần xác minh không còn instance, worker, job, session hoặc backup phụ thuộc. Release manifest ghi lại revision và reference để phục hồi mà không sao chép secret value.

Khi trạng thái cũ không còn an toàn hoặc không còn tương thích, forward-fix và compensation là lựa chọn đúng. Một quy trình đáng tin cậy phải phân biệt rõ rollback artifact, rollback configuration và phục hồi dependency; xác minh bằng đúng identity vận hành; lưu evidence và audit; đồng thời giữ đường break-glass có kiểm soát. Nhờ đó, nhóm có thể khôi phục dịch vụ mà không vô tình khôi phục credential bị lộ, quyền quá rộng hoặc cấu hình đã lỗi thời.
