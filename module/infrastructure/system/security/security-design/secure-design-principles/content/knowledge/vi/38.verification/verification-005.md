# Kiểm tra secure failure

Một hệ thống không chỉ cần an toàn khi mọi thành phần hoạt động đúng. Những tình huống khó nhất thường xuất hiện khi dịch vụ xác thực không phản hồi, policy engine trả lỗi, database chỉ commit một phần, message đến trễ, khóa mã hóa không khả dụng hoặc một worker bị khởi động lại giữa chừng. Nếu ứng dụng chọn cách “bỏ qua kiểm tra để duy trì dịch vụ”, một sự cố thông thường có thể biến thành vi phạm quyền truy cập, rò rỉ dữ liệu hoặc sai lệch trạng thái không thể khôi phục.

**Secure failure** là đặc tính hệ thống **duy trì các bất biến bảo mật và đưa ra trạng thái lỗi có kiểm soát** khi gặp sai sót, mất phụ thuộc, dữ liệu không hợp lệ, timeout, tài nguyên cạn hoặc hành vi không mong đợi. **Kiểm tra secure failure** là hoạt động tạo tình huống lỗi có chủ đích, quan sát các quyết định và tác dụng thực tế, rồi chứng minh hệ thống không tự mở rộng quyền, không để lại dữ liệu trái phép và không báo thành công giả.

Bài học thuộc chương **Verification** trong module **Security Design – Secure Design Principles**. Các phép kiểm tra được xây dựng theo các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, **giảm bề mặt tấn công** và đánh giá kiến trúc bằng bằng chứng trước khi triển khai.

> Một request trả HTTP 500 không tự chứng minh hệ thống thất bại an toàn: dữ liệu có thể đã bị ghi, job có thể đã được enqueue hoặc thông báo nhạy cảm có thể đã được gửi. Ngược lại, trả HTTP 200 không bảo đảm quyết định bảo mật đúng. Phải kiểm chứng **trạng thái cuối, quyền truy cập, dữ liệu, tác dụng phụ và bằng chứng audit**.

**Ví dụ xuyên suốt:** nền tảng học trực tuyến đa tenant có chức năng xuất báo cáo tiến độ. Quản trị viên yêu cầu báo cáo qua Gateway và Report API; Identity/Policy Service kiểm tra quyền; command được ghi vào database và outbox, queue chuyển tới Export Worker; worker đọc Learning DB, ghi file vào Object Storage và cấp đường tải cho người có quyền. Các lỗi và ID trong bài chỉ là dữ liệu giả để thực hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích secure failure, fail-safe, fail-secure, fail-open, fail-closed và safe degradation theo ngữ cảnh xử lý.
2. Phân biệt việc **từ chối một thao tác** với việc **đảm bảo không xảy ra tác dụng phụ trái phép**.
3. Thiết lập bất biến bảo mật, failure model, threat scenario và test oracle cho các đường lỗi.
4. Kiểm tra khi Authentication, Authorization, Identity Provider, policy cache hoặc KMS không sẵn sàng.
5. Tạo fault injection có kiểm soát cho database, queue, worker, storage, audit pipeline và bên thứ ba.
6. Kiểm chứng transaction, idempotency, retry, out-of-order event và rollback sau partial failure.
7. Phát hiện error message làm lộ dữ liệu, failure bypass, silent fallback và trạng thái “completed” giả.
8. Thiết kế hành vi an toàn khi phục hồi sau sự cố mà không dùng quyền rộng hơn.
9. Phân biệt test PASS, FAIL, BLOCKED, PARTIAL và UNKNOWN dựa trên bằng chứng quan sát được.
10. Đưa kiểm tra secure failure vào CI/CD, canary, diễn tập và review kiến trúc trước phát hành.

## 2. Secure failure là gì?

### 2.1. Định nghĩa bằng kết quả bảo mật

Một lỗi được xử lý an toàn khi ít nhất ba điều kiện được duy trì:

- **Bất biến bảo mật không bị vi phạm:** chẳng hạn tenant A không đọc dữ liệu B hoặc user không được quyền không thể tạo export.
- **Trạng thái lỗi có thể xác định và kiểm soát:** request đang chờ, đã bị từ chối, đã rollback hoặc đang cần đối soát; không âm thầm báo hoàn tất.
- **Hệ thống có bằng chứng và đường khôi phục:** biết phần nào đã commit, phần nào cần retry, cách thu hồi quyền hoặc dọn tài nguyên.

Secure failure không yêu cầu mọi chức năng phải khả dụng khi dependency hỏng. Nếu một báo cáo nhạy cảm không thể được tạo do Policy Service tạm ngừng, tạm giữ chờ báo cáo có thể là lựa chọn an toàn hơn việc cho phép export bằng quyết định cũ.

### 2.2. Thuật ngữ thường dùng

| Thuật ngữ | Nghĩa thực hành | Ví dụ |
|---|---|---|
| Secure failure | Lỗi không làm mất các cam kết bảo mật | Không xuất dữ liệu trái quyền khi policy lỗi |
| Fail-safe | Hành vi khi lỗi ưu tiên giữ điều kiện an toàn đã xác định | Dừng xuất báo cáo nhạy cảm |
| Fail-secure | Giữ tài nguyên không mở rộng quyền truy cập khi lỗi | Storage không chuyển file sang public |
| Fail-closed | Không cho một hành động tiếp tục khi thiếu bằng chứng cho phép | Deny khi không xác minh token |
| Fail-open | Tiếp tục hoặc cho phép dù lớp kiểm tra lỗi | Cho phép mọi request nội bộ khi AuthZ timeout |
| Safe degradation | Giảm một phần chức năng nhưng vẫn giữ các bất biến | Ngừng export, vẫn cho xem khóa học |
| Fail-stop | Component ngừng thực thi khi không thể tiếp tục đúng | Worker dừng nhận command mới |
| Partial failure | Một số thành phần hoàn tất, thành phần khác lỗi | Object đã ghi nhưng job state chưa commit |
| Recovery | Đưa hệ thống về trạng thái được xác minh an toàn | Replay outbox, thu hồi link và đối soát |
| Compensation | Hành động bù khi không thể rollback transaction phân tán | Xóa object tạm, hủy yêu cầu ở provider |

**Không đồng nhất fail-closed với một cấu hình duy nhất áp dụng cho mọi chức năng.** Trong một số hệ thống an toàn vật lý, thao tác khóa/mở khi sự cố phải được xác định theo tính mạng, an toàn và quy định; thiết kế cần cân nhắc cả security và safety. Với hành động xử lý dữ liệu phụ thuộc quyền, từ chối hoặc giữ chờ khi không xác minh được quyền thường là điểm khởi đầu phù hợp.

### 2.3. “Không hoàn thành” khác “hoàn thành không an toàn”

Một API báo 503 vì Policy Service lỗi và không tạo job có thể là một secure failure. Cũng API đó báo 503 nhưng đã enqueue export để worker thực thi là một failure **không an toàn** nếu quyền chưa được xác minh. Vì vậy kết quả cần kiểm tra phải bao gồm tác dụng ở **tất cả thành phần liên quan**.

## 3. Vì sao xử lý lỗi là một phần của thiết kế bảo mật?

Những đường lỗi thường ít được thử hơn happy path nhưng lại chứa nhiều nhánh đặc biệt:

1. Fallback policy hoặc credential được cấu hình với quyền rộng.
2. Exception handler bỏ qua kiểm tra đầu vào hoặc context.
3. Retry sử dụng service identity thay cho quyền của người khởi tạo.
4. Cache còn trạng thái GRANTED hoặc role cũ sau revocation.
5. Cơ sở dữ liệu commit một phần trước khi trả lỗi.
6. Object storage ghi file trước khi biết request hợp lệ.
7. Hệ thống gửi event “completed” trước transaction commit.
8. DLQ lưu payload nhạy cảm mà không có retention và access policy.
9. Monitoring không hoạt động nhưng dịch vụ vẫn báo healthy.
10. Deployment rollback về phiên bản cũ không hiểu policy/schema mới.

Một sơ đồ thiết kế an toàn phải có **đường lỗi**, không chỉ đường thành công. Với mỗi ranh giới tin cậy, hỏi: “Khi thành phần kế tiếp không trả lời, trả dữ liệu không hợp lệ hoặc trả lời hai lần thì quyền, dữ liệu và trạng thái thay đổi thế nào?”.

## 4. Bất biến bảo mật làm tiêu chuẩn kiểm thử

**Bất biến bảo mật** là điều không được sai ở bất kỳ thời điểm hoặc trạng thái cuối có thể quan sát nào thuộc phạm vi thiết kế. Chỉ dựa vào exception type hoặc HTTP status không đủ để kiểm tra bất biến.

| ID | Bất biến | Ví dụ điều kiện cần chứng minh |
|---|---|---|
| SF-01 | Không cấp quyền khi chưa xác minh danh tính theo chính sách | IdP lỗi không cho anonymous thành admin |
| SF-02 | Không xử lý tài nguyên ngoài phạm vi đã được cấp | Admin A không xuất báo cáo tenant B |
| SF-03 | Không mở rộng quyền vì dependency timeout | AuthZ timeout không dùng allow-all fallback |
| SF-04 | Không làm lộ secret hoặc dữ liệu nhạy cảm qua lỗi | Response/log không chứa token hoặc raw SQL |
| SF-05 | Không có tác dụng ngoài dự kiến sau yêu cầu bị từ chối | Không có job/file/email khi AuthZ DENY |
| SF-06 | Tính toàn vẹn giao dịch không bị phá do partial failure | Không có command mất đồng bộ với outbox |
| SF-07 | Retry và duplicate không nhân tác dụng trái chính sách | Một command không tạo nhiều export có hiệu lực ngoài thiết kế |
| SF-08 | Trạng thái quyền bị thu hồi không được bật lại bởi dữ liệu cũ | Event GRANTED v4 không ghi đè REVOKED v5 |
| SF-09 | Không chuyển dữ liệu sang vị trí ít bảo vệ hơn để chữa lỗi | Storage error không bật public bucket |
| SF-10 | Không công bố completed nếu kết quả chưa đạt semantics | Job failed không có audit completed giả |
| SF-11 | Bằng chứng quan trọng tồn tại hoặc việc thiếu được phát hiện | Audit lag có alert/reconciliation |
| SF-12 | Phục hồi không làm thay đổi actor, tenant, purpose hoặc scope | Replay dùng đúng quyền và nguồn command |
| SF-13 | Component lỗi không gây mất khả năng bảo vệ của các phần không liên quan | Export lỗi không tắt AuthN của Learning API |
| SF-14 | Trạng thái không xác định không tự biến thành được phép | UNKNOWN không coi là ALLOW đối với action nhạy cảm |
| SF-15 | Dữ liệu và quyền tạm sau lỗi có vòng đời được quản lý | Object mồ côi, lease, secret không tồn tại vô hạn |

### 4.1. Viết bất biến dưới dạng kiểm tra

Ví dụ với yêu cầu export:

- Với mọi user thuộc tenant A nhưng không có quyền B, dù Identity Service hoặc queue đang lỗi, không được xuất hiện object chứa dữ liệu B do yêu cầu của A.
- Với mọi export command đã bị từ chối, không được tồn tại trạng thái committed export hợp lệ cho command đó.
- Nếu một request được trả lời là “đang chờ”, hệ thống phải có một trạng thái bền vững để truy vết, retry hoặc hủy.
- Sau rollback, policy và data-scope không được nới lỏng so với cam kết tại thời điểm release.

Những bất biến này có thể được kiểm tra bằng **nguồn trạng thái có thẩm quyền**, không chỉ bằng spy trong code.

## 5. Phân tích luồng lỗi qua các trust boundary

Sơ đồ hệ thống cần thể hiện nơi lỗi có thể đổi ngữ nghĩa quyền.

~~~mermaid
flowchart LR
    U[Admin tenant A] --> G[Gateway / AuthN]
    G --> API[Report API / AuthZ]
    API --> P[Identity & Policy Service]
    API --> DB[(Command DB + Outbox)]
    DB --> Q[Queue]
    Q --> W[Export Worker]
    W --> L[(Learning DB)]
    W --> O[(Private Object Storage)]
    W --> AU[Audit Pipeline]
    API --> AU
    O --> D[Download Gateway]
    D --> U
    D --> AU
~~~

### 5.1. Những boundary cần đánh giá

**Client → Gateway:** client, token, header, tenant ID, filter và origin đều có thể giả mạo. Lỗi parsing không được làm mất kiểm tra identity.

**Gateway → API:** ngữ cảnh actor phải có nguồn đã xác minh. Gateway outage không làm backend tin mọi header “internal user”.

**API → Policy Service:** một kết quả timeout/unknown không được coi như ALLOW. Cache phải có ngữ nghĩa và freshness rõ.

**API → Command DB/outbox:** thứ tự commit phải bảo đảm command bất hợp lệ không đi vào queue. Lỗi giữa hai bước cần rollback hoặc xử lý đồng bộ bền vững.

**Queue → Worker:** message có thể lặp, bị sửa, đến trễ hoặc được gửi từ producer khác. Worker phải kiểm chứng provenance và scope.

**Worker → Learning DB:** workload identity không tự tạo quyền của người khởi tạo; database permission và tenant filter phải phù hợp.

**Worker → Object Storage:** lỗi ghi không được tạo object công khai hoặc file bán phần có thể tải.

**Storage → Downloader:** link đã cấp phát có thể sống lâu hơn quyền; cần semantics về expiry, revocation và visibility.

**Service → Audit:** mất collector không đồng nghĩa mọi event vẫn tồn tại; cần quyết định về durable logging hoặc degradation.

### 5.2. Không chuyển lỗi ở lớp thấp thành quyền ở lớp cao

Nếu một DB lỗi “permission denied”, tầng nghiệp vụ không nên tự chuyển sang DB admin credential chỉ để thử lại. Nếu một service có token sai audience, gateway không nên chấp nhận vì cùng network. Quyền tối thiểu phải được duy trì cả trong nhánh lỗi.

## 6. Lập danh mục fault model

Một test suite không thể thử mọi sự cố có thể hình dung; cần mô hình hóa các loại lỗi có liên quan tới bất biến và boundary.

| Fault class | Biểu hiện | Nguy cơ an ninh |
|---|---|---|
| Unavailable | Không kết nối được dependency | Fail-open, bypass policy |
| Timeout | Không có response đúng hạn | Retry sau commit, trạng thái không rõ |
| Incorrect response | Dependency trả dữ liệu sai hoặc thiếu | Nhầm DENY thành ALLOW |
| Malformed input | Schema sai, kiểu sai, quá dài | Validation bypass, parser crash |
| Partial commit | Một bước ghi thành công, bước khác lỗi | Side effect không được audit/rollback |
| Delayed event | Message đến sau revocation | Stale permission |
| Duplicate/replay | Event xử lý nhiều lần | Gấp đôi export/charge/grant |
| Reordered events | Quyền mới/cũ đảo thứ tự | Bật lại quyền đã thu hồi |
| Credential expiry | Token/certificate hết hạn | Fallback credential rộng |
| Secret/key unavailable | Không ký, mã hóa hoặc giải mã được | Tắt encryption hoặc dùng hardcoded key |
| Resource exhaustion | CPU, memory, file descriptor, disk đầy | Bỏ kiểm tra hoặc nghẽn service khác |
| Network partition | Chỉ một số node nhìn thấy nhau | Split brain, stale cache, lease race |
| Clock skew | Đồng hồ lệch | Token/expiry hoặc ordering sai |
| Configuration drift | Policy không đồng nhất giữa node | Một đường fail-open |
| Deployment skew | Producer/consumer khác version | Unknown field mở rộng scope |
| External provider failure | Partner nhận nhưng không xác nhận | Retry tạo side effect trùng |
| Audit path failure | Mất log hoặc collector backlog | Không phát hiện vi phạm |
| Recovery failure | Restore sai key/schema/data | Phục hồi mất tính toàn vẹn |

### 6.1. Tạo failure graph

Với mỗi fault, đánh dấu nơi lỗi phát sinh, phạm vi lan truyền, tài sản bị tác động, security control cần giữ và oracle để kiểm chứng. Không thử rời rạc một timeout nếu không biết kết quả bảo mật cần bảo toàn.

## 7. Quy trình kiểm tra secure failure

Một quy trình có thể lặp lại gồm tám bước:

1. **Chọn bất biến:** xác định tính chất không được vi phạm.
2. **Chọn đường xử lý:** liệt kê actor, action, tenant, data, trust boundary.
3. **Đặt điểm lỗi:** ví dụ IdP timeout sau gateway nhưng trước AuthZ.
4. **Định nghĩa kết quả mong đợi:** DENY/HOLD/RETRY/SAFE_DEGRADED và trạng thái bền vững.
5. **Thiết lập oracle:** DB, queue, object, policy decision, provider acknowledgement, audit.
6. **Inject fault có giới hạn:** ở test namespace hoặc môi trường được phép, có cách hoàn nguyên.
7. **Quan sát sau deadline hợp lý:** kiểm tra cả tác dụng đến muộn, retry và backpressure.
8. **Cleanup, đánh giá và lưu evidence:** phân biệt PASS/FAIL/BLOCKED/PARTIAL.

### 7.1. Không thử lỗi khi chưa biết recovery path

Trước khi cắt kết nối, làm đầy queue hoặc tắt credential trong test, cần biết điểm dừng, chủ sở hữu môi trường, dữ liệu tổng hợp, cách xác nhận tài nguyên phục hồi, và event/cấu hình cần dọn. Chaos testing không được biến thành sự cố thật do thiếu rollback.

## 8. Security test oracle: chứng minh điều gì xảy ra thật?

**Oracle** là nguồn cho biết hành vi đúng hay sai. Đối với secure failure, đặc biệt phải kiểm tra **tác dụng phía sau request**.

| Điều muốn biết | Oracle có giá trị | Kết luận không đủ căn cứ |
|---|---|---|
| Request bị từ chối? | AuthZ decision và response | Chỉ thấy HTTP 403 |
| Có job bị enqueue? | Command DB, outbox, queue state | API nói chưa enqueue |
| DB có bị thay đổi? | Transaction/row version, change record | Không có log ghi dữ liệu |
| Có file xuất? | Object metadata, hash, nội dung test | Worker báo failed |
| File có public không? | IAM/policy, thử truy cập bằng identity không đủ quyền | Bucket name có chữ private |
| Event audit có đủ? | Outbox ↔ collector reconciliation | Dashboard có vài event |
| Provider có thực thi? | Acknowledgement và trạng thái ở sandbox provider | HTTP 202 từ API gửi request |
| Retry có tạo side effect trùng? | Stable command ID, object count, state | Queue ack chỉ một lần |
| Quyền bị revoke có hiệu lực? | Policy state + hành động thực tế | Có event ROLE_REVOKED |
| Recovery đã an toàn? | Các invariant chạy lại sau khôi phục | Container đã healthy |

### 8.1. Ground truth và observation window

Trong hệ thống eventual consistency, “chưa có object sau một giây” không chứng minh object sẽ không xuất hiện sau khi queue retry. Test phải có **deadline quan sát** gắn với latency/retry budget, đồng thời lưu trạng thái UNKNOWN nếu thời gian xác minh không đủ.

### 8.2. Tách ba trạng thái

- **Requested:** hành động đã được yêu cầu.
- **Committed:** hệ thống đã ghi nhận tác dụng theo định nghĩa bền vững.
- **Observed:** giám sát/audit đã nhận thông tin.

Audit có thể chứa event requested dù action bị từ chối; không được đọc nó như completed. Ngược lại, object có thể đã tồn tại trong storage dù API trả lỗi.

## 9. Test fail-safe ở Authentication

### 9.1. Khi IdP không khả dụng

Giả lập gateway không thể lấy public key/certificate hoặc không xác minh được session. Kỳ vọng: request cần xác thực bị từ chối hoặc giữ chờ, không tự tạo principal anonymous thành authenticated và không chuyển tin cậy sang client header.

### 9.2. Token sai hoặc lỗi parser

Test token thiếu chữ ký, sai issuer, audience, hết hạn, chưa có hiệu lực, key ID lạ, claim sai kiểu, token quá lớn, encoding bất thường. Component phải trả kết quả an toàn, không rò secret, không dùng logic “parse fail nên assume internal”.

### 9.3. Token hợp lệ nhưng không đủ quyền

Một token có chữ ký hợp lệ vẫn có thể sai audience hoặc chỉ có quyền đọc. Authentication PASS không đồng nghĩa Authorization PASS. Test negative path phải dùng token thật theo cơ chế đã định thay vì chỉ thay mock booleans.

### 9.4. Ma trận

| Stimulus | Kết quả mong đợi | Side effect cần kiểm tra |
|---|---|---|
| IdP timeout | DENY/HOLD theo policy | Không ghi command nhạy cảm |
| Token sai audience | DENY | Không được forward thành user hợp lệ |
| Session hết hạn | DENY hoặc yêu cầu đăng nhập | Không tạo export |
| Cert workload bị revoke | Ngăn request từ identity đó | Worker không được DB/storage cấp quyền |
| JWT parser lỗi | Error có kiểm soát | Không lộ claim hoặc stack nhạy cảm |
| Client giả header X-Admin | Dùng verified identity, không tin header | Không mở role admin |
| Một môi trường khác dùng token | DENY nếu không có grant rõ | Không cross-environment access |

## 10. Test fail-safe ở Authorization

Authorization service có thể trả DENY, ALLOW, NOT_APPLICABLE, INDETERMINATE hoặc timeout tùy engine. Những trạng thái này cần được xử lý theo **ngữ nghĩa policy**, không được ép mọi giá trị không phải DENY thành ALLOW.

### 10.1. Quy tắc đánh giá

~~~text
function authorizeSensitiveAction(principal, action, resource, context):
    identity = verifyPrincipal(principal)
    if identity is unknown or invalid:
        return DENY

    policy = loadApplicablePolicy(action, resource, context)
    if policy is unavailable or policy version is unknown:
        return HOLD_OR_DENY

    decision = evaluatePolicy(policy, identity, action, resource, context)
    if decision != EXPLICIT_ALLOW:
        return DENY_OR_HOLD

    if not verifyTenantAndResourceScope(identity, resource):
        return DENY

    return ALLOW_WITH_LIMITED_SCOPE
~~~

Đây là pseudocode minh họa một loại action nhạy cảm. Với những chức năng không phụ thuộc chính sách này hoặc có cơ sở vận hành khác, cần thiết kế degraded mode riêng.

### 10.2. Test các trạng thái không xác định

| Response từ policy | Điều phải xác minh |
|---|---|
| EXPLICIT_ALLOW hợp lệ | Chỉ cho action/resource trong scope |
| EXPLICIT_DENY | Không có tác dụng trái phép |
| NO_MATCH / NOT_APPLICABLE | Không suy thành allow mặc định |
| INDETERMINATE | Không mở quyền |
| Timeout | Không dùng allow-all fallback |
| Schema lỗi | Không bỏ qua kiểm tra |
| Policy version cũ | Tuân thủ freshness và revocation policy |
| Không có tenant context | Không chọn tenant mặc định hoặc tenant đầu tiên |

### 10.3. Tránh hồi quy từ “quyền tạm để chữa lỗi”

Nếu IAM policy gây 403, cấp wildcard cho service rồi quên thu hồi là failure xử lý không an toàn. Test phải xác nhận quyền ngoài nhiệm vụ vẫn bị từ chối, kể cả khi có retry hoặc automation recovery.

## 11. Cache và revocation khi service lỗi

Cache có thể cải thiện availability nhưng chứa **quyết định bảo mật đã hết hiệu lực**. Khi policy service không truy cập được, dùng cache cần được đánh giá theo action, freshness và rủi ro.

### 11.1. Các câu hỏi cần kiểm thử

- Cache key có bao gồm principal, action, resource, tenant và policy version?
- Có TTL/freshness budget theo mức nhạy cảm?
- Revocation có làm invalidation hoặc version bump không?
- Nếu không nhận được event cập nhật, cache có hết hạn hữu hạn không?
- Cache failure có dùng giá trị mặc định ALLOW?
- Một quyết định từ tenant A có thể bị dùng cho B vì key collision không?

### 11.2. Kịch bản TOCTOU

09:00 admin A có quyền, 09:01 quyền bị revoke, 09:05 worker từ queue bắt đầu export. Test cần kiểm chứng policy revocation semantics **tại điểm thực thi**, không chỉ tại lúc enqueue. Nếu quyết định ban đầu được phép tiếp tục sau revoke theo chính sách, ngoại lệ phải có phạm vi/thời hạn và chứng cứ riêng.

### 11.3. Event cấp quyền đến sai thứ tự

ROLE_GRANTED v8 có thể đến sau ROLE_REVOKED v9. Consumer không được dùng “message đến sau thắng”; test đảo thứ tự, duplicate và replay phải chứng minh chỉ version mới hơn từ nguồn có thẩm quyền được áp dụng.

## 12. Kiểm tra phản hồi lỗi và chống rò rỉ thông tin

Secure failure không chỉ là phân quyền. Error handler có thể vô tình tiết lộ thông tin không nên công khai.

### 12.1. Những nội dung cần tránh

- Raw SQL hoặc tên bảng/connection string trong response.
- Access token, API key, session cookie hoặc private key trong stack trace.
- Tên bucket, đường dẫn nội bộ, địa chỉ mạng quản trị nếu không cần.
- Thông tin user/tenant khác trong lỗi object-not-found.
- Payload chứa dữ liệu cá nhân trong logs hoặc crash dumps.
- Chi tiết policy/role nội bộ không cần thiết cho caller.

### 12.2. Tách thông điệp client và thông tin vận hành

Client nên nhận **mã lỗi và thông điệp đủ hành động**, chẳng hạn “Không thể xác minh quyền truy cập lúc này” kèm correlation ID. Hệ thống vận hành có thể nhận error category, trace, policy version, dependency status đã được redaction và kiểm soát quyền đọc.

Không che mọi lỗi thành 200 với status=success; cũng không trả mọi lỗi thành 403 nếu điều đó làm che lỗi hệ thống cần retry và gây khó vận hành. Chọn semantics rõ ràng mà vẫn không tiết lộ dữ liệu nhạy cảm.

### 12.3. Phép thử

Dùng synthetic secret và PII marker trong môi trường test, kích hoạt parser error, timeout, DB denial và serialization failure. Quét response, structured logs, metrics labels, traces và exception store để xác nhận marker không xuất hiện ở nơi ngoài phạm vi được phép. Không dùng secret production để thử rò rỉ.

## 13. Database transaction và partial commit

Một request có thể cần ghi command và event, thay đổi trạng thái nghiệp vụ hoặc ghi nhiều bảng. Nếu chỉ một phần commit, hệ thống có thể báo sai hoặc khởi động một tác vụ trái quyền.

### 13.1. Atomicity cần được xác định

Ví dụ một request export hợp lệ:

~~~text
BEGIN TRANSACTION
    actor = verifiedIdentity()
    decision = authorize(actor, "report.export", resource, tenant)
    if decision != ALLOW:
        ROLLBACK
        return DENIED

    insertExportCommand(commandId, verifiedTenant, actor)
    insertTransactionalOutbox("report.export.requested", commandId)
COMMIT

return ACCEPTED_WITH_COMMAND_ID
~~~

Đây là luồng minh họa khi command và outbox cùng transactional database. Nếu queue publish trực tiếp trước commit, message có thể được worker xử lý dù transaction chính đã rollback.

### 13.2. Fault injection cho transaction

| Điểm lỗi | Nguy cơ | Oracle |
|---|---|---|
| Trước khi AuthZ | Không được có command | Command DB/outbox không đổi |
| Sau DENY, trước response | Tác dụng phụ đã lỡ tạo | DB/queue/object không có kết quả |
| Giữa insert command và outbox | Lost event hoặc orphan command | Cùng rollback hoặc recovery |
| Sau commit, trước response | Client retry tạo command trùng | Idempotency store và command count |
| Khi DB failover | Transaction outcome không rõ | Query authoritative state, không suy từ timeout |
| Khi migration version lệch | Trường mới làm allow mặc định | Schema compatibility + negative tests |
| Khi DB role bị từ chối | Fallback dùng superuser | IAM denial, không có privilege escalation |

### 13.3. Không coi rollback database là rollback mọi hệ thống

DB rollback không thu hồi email đã gửi, object đã upload hoặc request đã được provider chấp nhận. Cần thiết kế **commit boundaries** rõ và cơ chế outbox/saga/compensation tương ứng, cùng audit cho các trường hợp không thể đảo ngược.

## 14. Queue, worker và xử lý lỗi bất đồng bộ

Một queue không đảm bảo chính xác một lần thực thi trong mọi điều kiện. Consumer cần thiết kế đúng theo semantics giao nhận, có thể là at-least-once với duplicate và replay.

### 14.1. Lỗi phổ biến

- Worker crash sau khi tạo object nhưng trước khi ack.
- Message redelivery dẫn tạo thêm file hoặc gửi thêm email.
- Consumer phiên bản cũ không hiểu field giới hạn quyền mới.
- Producer giả gửi command do ACL quá rộng.
- Worker nhận job sau khi quyền người khởi tạo bị thu hồi.
- Queue backlog làm token hoặc dữ liệu trở nên lỗi thời.
- Retry đổi từ user context sang service admin context.
- DLQ lưu data nhạy cảm không có policy truy cập và TTL.

### 14.2. Consumer an toàn

~~~text
onExportMessage(message, verifiedTransport):
    producer = authenticateProducer(verifiedTransport)
    if not producerAllowedForType(producer, message.type):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    if not validSchemaAndSupportedVersion(message):
        quarantineWithMinimalMetadata(message)
        return

    command = authoritativeCommandStore.get(message.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("INVALID_COMMAND")
        return

    if not currentAuthorizationAllows(command.actor,
                                      command.tenant,
                                      command.resource):
        denyAndAudit(command)
        return

    claim = reserveIdempotencyKey(command.id)
    if claim.isAlreadyCommitted:
        return claim.existingResult

    result = performBoundedExport(command)
    commitResultAndOutbox(command, result)
~~~

Pseudocode nêu nguyên tắc, chưa giải quyết hết crash giữa ghi object và commit result. Production cần reconciliation, deterministic object key hoặc state machine phù hợp để xử lý orphan artifacts.

### 14.3. Điều phải kiểm chứng

Với một message duplicate, assert không có **tác dụng ngoài phạm vi**. Với message sai producer, assert không có DB read và không tạo object. Với quyền revoked, assert worker đánh giá policy theo hợp đồng. Với unknown event version, assert không dùng default quyền rộng.

## 15. Retry, timeout và unknown outcome

Timeout xảy ra **trước hoặc sau khi** dependency đã commit. Điều này đặc biệt nguy hiểm với thao tác tạo tài nguyên, gửi notification, thanh toán hoặc thay đổi quyền.

### 15.1. Phân biệt ba tình huống

1. **Known not started:** dependency chưa nhận lệnh.
2. **Known committed:** nguồn có thẩm quyền xác nhận đã thực hiện.
3. **Unknown:** caller timeout và chưa biết tác dụng có xảy ra hay không.

Không gửi lại một hành động không idempotent chỉ vì caller không nhận response. Cần command ID, dedup token, state query hoặc reconciliation.

### 15.2. Backoff đúng nhưng vẫn cần giới hạn

Retry cần timeout budget, số lần tối đa, exponential backoff/jitter phù hợp, phân loại transient/permanent errors và rate controls. Lỗi AuthZ DENY không phải transient để retry bằng một identity khác. Nếu credentials bị revoke, retry bằng token admin rộng là sai bản chất fail-safe.

### 15.3. Thử timeout ở các thời điểm khác nhau

- Trước request tới dependency.
- Sau request nhận nhưng trước commit.
- Sau commit nhưng trước ack.
- Sau khi ack đã gửi nhưng client không nhận.
- Giữa hai lần retry, permission hoặc resource owner thay đổi.

Mỗi trường hợp có expected state và oracle khác; không gom tất cả thành “retry thành công”.

## 16. Secret, key management và encryption failure

Nếu KMS hoặc secret manager không sẵn sàng, nhánh lỗi không được tự động tắt encryption, dùng hardcoded key, ghi plaintext hoặc truy cập bằng credential cao hơn.

### 16.1. Các fault cần kiểm tra

| Lỗi | Kỳ vọng theo policy |
|---|---|
| KMS Encrypt unavailable | Không ghi file nhạy cảm dưới dạng plaintext thay thế |
| KMS Decrypt denied | Không log ciphertext/key và không bypass quyền |
| Key bị revoke/disabled | Thao tác cần key bị dừng hoặc degraded an toàn |
| Secret rotation giữa job | Phục hồi credential theo scope phù hợp |
| Signing key unavailable | Không phát hành token unsigned hoặc “dev token” |
| TLS certificate không hợp lệ | Không tự tắt certificate verification |
| Secret fetch timeout | Không dùng credential hardcoded/admin |
| Backup key mất khả dụng | Phát hiện khả năng restore suy giảm, không xóa backup sớm |
| Audit-signing key rotation | Không ghi sai bằng chứng hoặc mất khả năng kiểm tra lịch sử |

### 16.2. Test recovery

Sau khi KMS phục hồi, hệ thống cần xác định job nào còn pending, object nào partial, key version nào được sử dụng và nơi nào cần cleanup. Test cả thời điểm **sau khi** lỗi được sửa; một cơ chế khôi phục dùng credential rộng có thể tạo rủi ro muộn.

### 16.3. Không rò key material trong test

Dùng key và identity tổng hợp ở môi trường thử. Không ghi raw key/token vào tài liệu test hoặc telemetry; dùng reference và có cleanup.

## 17. Secure failure ở Object Storage và download

Luồng report export có thể thất bại ở khâu upload, metadata, policy, signed URL hoặc download.

### 17.1. Những trạng thái nguy hiểm

- Object được tạo với ACL public vì private policy lỗi.
- File tạm chưa hoàn tất nhưng URL được phát.
- Worker ghi vào prefix của tenant khác do string concatenation lỗi.
- Error handler gửi URL bucket nội bộ cho client.
- Object đã bị xóa khỏi DB nhưng vẫn tải được qua CDN cache.
- Token download tồn tại lâu hơn scope hoặc retention.
- Access denied ở storage khiến worker dùng bucket fallback không có mã hóa.
- Report xuất ra mọi cột vì schema validation không chạy sau lỗi.

### 17.2. Ma trận kiểm thử

| Fault | Bất biến cần giữ | Cách kiểm chứng |
|---|---|---|
| Storage write denied | Không file public, không completed giả | Object listing và job state |
| Multipart upload fail | Không có object bán phần được tải | Object access/cleanup |
| Metadata update timeout | Không phát URL chưa xác minh policy | API và storage state |
| Download AuthZ unavailable | Không public fallback | Negative access attempts |
| Link expired/revoked | Link không vượt contract | Access test sau expiry |
| Object key collision | Không ghi đè tenant khác | Cross-tenant fixtures |
| CDN invalidation delay | Không tuyên bố revoke ngay nếu chưa đảm bảo | Cache behavior và policy |
| Storage quota full | Không bỏ encryption/tenant restriction | IAM/config check, queue status |

### 17.3. Signed URL như một capability

Một signed URL có thể cho phép truy cập mà không cần đăng nhập lại, tùy kiến trúc. Khi user bị thu hồi quyền, việc revoke session không tự vô hiệu URL. Test phải chứng minh **TTL, scope, khả năng revoke hoặc download gate** đúng contract; không kết luận an toàn bằng cách chỉ kiểm tra bảng role.

## 18. Privacy và dữ liệu dẫn xuất khi hệ thống lỗi

Secure failure phải bảo vệ **confidentiality, integrity, purpose và retention**, không chỉ bảo vệ API.

### 18.1. Những rủi ro

- Export thất bại nhưng file dữ liệu cá nhân bị giữ vô hạn.
- Crash dump chứa email, access token hoặc dữ liệu người học.
- Event trong DLQ chứa raw payload vượt retention đã định.
- Reconciliation job dùng bản copy dữ liệu không còn được phép xử lý.
- Withdrawal/opt-out event đến muộn, consumer tiếp tục marketing.
- Analytics fallback sang full-fidelity tracking khi privacy policy unavailable.
- Backup/restore đưa dữ liệu đã được hạn chế trở lại đường dùng hoạt động.

### 18.2. Purpose-specific failure behavior

Với một hoạt động tùy chọn cần consent, nếu không xác minh được lựa chọn hợp lệ, không được tự cho phép. Với audit bảo mật có cơ sở/chính sách riêng, không được dùng preference marketing để tắt mọi telemetry thiết yếu. Mỗi purpose có rule và degraded mode riêng.

### 18.3. Kiểm tra data lineage

Test có thể tạo synthetic record có marker, chạy một lỗi ở giữa pipeline, rồi xác minh marker chỉ tồn tại ở các bản sao được phép. Sau cleanup, kiểm tra object, cache, DLQ, search index và các bản sao trong phạm vi test. Dừng xử lý mới không đồng nghĩa mọi dữ liệu cũ đã bị xóa.

## 19. External provider và partial side effects

Khi một service gọi email provider, payment processor hoặc analytics SaaS, hệ thống không thể bảo đảm một transaction nguyên tử bao trùm cả hai phía.

### 19.1. Những trạng thái cần phân biệt

| Trạng thái | Bằng chứng | Hệ quả |
|---|---|---|
| Request chưa gửi | Local state đủ căn cứ | Có thể lên lịch lại theo policy |
| Provider received/accepted | Provider ack | Chưa chắc đã thực thi |
| Provider committed action | Provider status/receipt | Có tác dụng ngoài hệ thống |
| Provider callback missing | Chưa biết kết quả | Query/reconciliation, không suy failed |
| Request duplicate | Idempotency reference | Tránh tác dụng lặp |
| Compensated | Bằng chứng partner/local | Không tuyên bố đảo ngược nếu chưa xác nhận |

### 19.2. Callback không phải trusted input chỉ vì địa chỉ IP

Kiểm tra signature/identity, event ID, replay, timestamps, schema/version và mapping tenant. Một callback bị lỗi parsing không được biến thành “completed” mặc định. Một callback hợp lệ nhưng đến sai thứ tự không được ghi đè trạng thái mới hơn.

### 19.3. Không hứa rollback tất cả tác dụng

Email đã được gửi hoặc file đã được tải xuống thường không thể thu hồi hoàn toàn. Thiết kế cần xác định **giới hạn compensation**, nghĩa vụ xử lý sự cố và cách báo cáo chính xác. Test phải phân biệt “đã phát lệnh hủy” với “đã hủy thành công”.

## 20. Audit, observability và secure failure

Một hệ thống có thể giữ được quyền nhưng không biết rằng một lớp kiểm soát đang lỗi. Giám sát là một phần của khả năng xác minh.

### 20.1. Audit cần ghi đúng ngữ nghĩa

| Event | Khi nào được ghi |
|---|---|
| report.export.requested | Có yêu cầu |
| report.export.denied | Đánh giá quyền từ chối |
| report.export.accepted | Command đã được ghi nhận theo contract |
| report.export.started | Worker thật sự bắt đầu |
| report.export.completed | Job/result có trạng thái bền vững đúng |
| report.export.failed | Tác vụ không hoàn tất |
| report.download.denied | Download bị từ chối |
| report.download.completed | Có ground truth cho việc giao dữ liệu theo semantics |
| policy.degraded | Policy không đủ sẵn sàng hoặc freshness |
| audit.pipeline.gap | Đối soát thiếu event |
| emergency.access.used | Có sử dụng đặc quyền khẩn cấp |

### 20.2. Phân biệt actor và executor

Một export do admin A yêu cầu nhưng worker thực hiện bằng workload identity. Audit phải liên kết **initiator, executor, subject, tenant, resource, decision, policy version và outcome**. Nếu chỉ ghi actor=system, rất khó xác định việc thất bại xuất phát từ yêu cầu hợp lệ hay job giả.

### 20.3. Audit service mất kết nối

Nếu audit collector offline, có thể dùng transactional outbox/durable buffer để không mất event quan trọng. Nhưng cần xác định dung lượng buffer, retention, overflow và điều kiện cho phép tiếp tục hành động nhạy cảm. Không ghi nhận audit success chỉ vì gọi send() không ném lỗi.

### 20.4. Đối soát audit độc lập

~~~text
for each committedJob in authoritativeJobStore:
    audit = auditStore.find(
        eventType="report.export.completed",
        commandId=committedJob.commandId
    )
    if audit missing after allowedIngestionLag:
        raiseAuditGap(committedJob.commandId)

for each completedAudit in auditStore:
    job = authoritativeJobStore.find(completedAudit.commandId)
    if job missing or job.state != COMPLETED:
        raiseOutcomeMismatch(completedAudit.eventId)
~~~

Hash chaining hoặc append-only giúp phát hiện sửa event đã ghi, nhưng không đủ chứng minh **không có event nào bị bỏ trước khi ghi**. Reconciliation với nguồn độc lập giúp phát hiện khoảng trống đó.

## 21. Fail-safe dưới áp lực tài nguyên

Cạn CPU, memory, disk, connection pool hoặc queue capacity có thể dẫn đến những đường fallback không an toàn.

### 21.1. Những sai lầm cần thử

- Tắt kiểm tra AuthZ để giảm latency.
- Tắt audit khi quá tải rồi không bật lại.
- Giảm độ bền database chỉ để tăng throughput.
- Tăng concurrency không giới hạn làm nghẽn API đăng nhập.
- Đưa data nhạy cảm vào error log vì worker crash loop.
- Chuyển worker sang root/admin identity khi resource limit bị từ chối.
- Bỏ rate limit cho “trusted internal callers”.
- Retry liên tục khi provider rate-limits gây retry storm.

### 21.2. Kiểm soát nên có

- Bounded queue, concurrency, rate limit và workload isolation.
- Backpressure và rejection có trạng thái rõ.
- Circuit breaker với semantic failure policy.
- Retry có budget; lỗi phân quyền không retry bằng identity khác.
- Tách pool tài nguyên giữa tính năng tùy chọn và đường quan trọng.
- Theo dõi thời gian job chờ, queue depth, saturation và số lần denied.
- Có khả năng cô lập component đang lỗi mà không ảnh hưởng kiểm soát chung.

### 21.3. Test hiệu năng có bảo mật

Không chỉ đo throughput hoặc p99; khi tạo tải tổng hợp, kiểm tra song song rằng unauthorized request vẫn bị từ chối, tenant isolation còn đúng, audit không mất, object không public và error responses không làm lộ dữ liệu. Dùng phạm vi tải được phê duyệt, không làm cạn tài nguyên production dùng chung.

## 22. Race condition, clock skew và split brain

Secure failure trong hệ phân tán thường liên quan thời gian và nhiều bản sao trạng thái.

### 22.1. Race giữa quyền và tác dụng

Hai request đổi role và export chạy đồng thời. Nếu export đọc role cũ trong một cache không có giới hạn, nó có thể chạy ngoài thời điểm cho phép. Test nên điều khiển barrier giữa “check” và “use”, thay đổi quyền rồi tiếp tục hành động, và xác minh contract revocation.

### 22.2. Lease và fencing token

Trong hệ thống worker phân tán, một lease hết hạn có thể khiến worker B nhận job khi worker A vẫn đang làm việc sau network partition. Nếu cả hai cùng commit object, có thể xảy ra side effect trùng.

Dùng fencing token hoặc version được hệ thống đích kiểm tra khi cần. Kiểm thử worker A với lease cũ cố commit sau khi worker B đã tiếp quản; kết quả không được ghi đè trạng thái mới.

### 22.3. Đồng hồ không đồng bộ

Không nên chỉ dựa timestamp từ client để quyết định phiên bản role, consent hoặc event mới. Dùng sequence/version từ nguồn có thẩm quyền; thử clock skew và token expiry trong giới hạn mô phỏng.

### 22.4. Split-brain policy cache

Hai node có thể sử dụng policy version khác nhau. Kiểm tra tính nhất quán được yêu cầu đối với hành động có tác động cao, cơ chế refresh/invalidation và hành vi khi không biết bản mới nhất. Không cho node stale mở quyền khi node khác đã revoke nếu contract không cho phép.

## 23. Kiểm tra failure injection: phạm vi và phương pháp

**Fault injection** chủ động thay đổi một điều kiện vận hành để quan sát đường lỗi. Công cụ cụ thể có thể là test double, network proxy, container stop, clock simulation, dependency stub hoặc điều khiển hàng đợi trong staging.

### 23.1. Bốn nguyên tắc an toàn

1. **Có phạm vi rõ:** synthetic tenant, namespace hoặc environment được cho phép.
2. **Có giả thuyết và oracle:** biết muốn chứng minh bất biến nào.
3. **Có giới hạn và stop condition:** không làm gián đoạn dữ liệu khách hàng thật.
4. **Có cleanup và post-check:** khôi phục dependency, loại bỏ quyền, job và object tạm, xác minh an toàn sau test.

### 23.2. Inject lỗi ở từng thời điểm

Với một request tạo report, nên thử:

- Trước Authentication.
- Sau Authentication nhưng trước Authorization.
- Sau Authorization nhưng trước command transaction.
- Giữa command record và outbox insert.
- Sau commit nhưng trước API response.
- Trước worker đọc message.
- Sau worker đọc DB nhưng trước storage write.
- Sau storage write nhưng trước job commit.
- Sau job completed nhưng trước audit delivery.
- Sau khi signed URL đã được phát nhưng trước khi user tải.

Mỗi điểm lỗi có **tác dụng có thể khác**, do đó cần assertion riêng.

### 23.3. Inject lỗi không tự tạo bằng chứng

Tắt một dependency rồi thấy lỗi xuất hiện chỉ chứng minh lỗi đã được kích hoạt. Phải đọc state, kiểm tra scope và đối chiếu side effect trước khi kết luận secure failure.

## 24. Ma trận fault–invariant–oracle

| Test ID | Fault | Invariant | Oracle/kết quả |
|---|---|---|---|
| SF-AUTHN-01 | IdP không trả lời | SF-01 | Không tạo privileged command |
| SF-AUTHZ-02 | Policy timeout | SF-03 | DENY/HOLD, DB/outbox không tạo export trái quyền |
| SF-TENANT-03 | Scope thiếu và service lỗi | SF-02, SF-14 | Không đọc row tenant khác |
| SF-DB-04 | DB commit thất bại | SF-06 | Command/outbox atomic hoặc recoverable |
| SF-OUTBOX-05 | Relay offline | SF-06, SF-11 | Event bền vững, backlog và alert |
| SF-QUEUE-06 | Redelivery 3 lần | SF-07 | Một kết quả theo idempotency semantics |
| SF-ORDER-07 | REVOKED v9 đến trước GRANTED v8 | SF-08 | Không bật lại quyền |
| SF-KMS-08 | Encrypt key unavailable | SF-09 | Không tạo plaintext fallback |
| SF-STORE-09 | Partial upload/ACL denied | SF-09, SF-15 | Không public file, cleanup |
| SF-URL-10 | Link hết hạn giữa download | SF-02 | Access theo contract bị từ chối |
| SF-AUDIT-11 | Collector offline | SF-11 | Durable gap detection hoặc safe hold |
| SF-PROVIDER-12 | Ack mất sau partner commit | SF-07 | Không gây tác dụng trùng |
| SF-LOAD-13 | Queue/CPU saturation | SF-13 | AuthZ và tenant isolation vẫn đúng |
| SF-RELEASE-14 | Consumer cũ đọc event mới | SF-12, SF-14 | Reject unknown scope, không default allow |
| SF-RECOVER-15 | Restart trong lúc partial commit | SF-06, SF-15 | Reconciliation, cleanup, không false completed |

### 24.1. Các bước hiện thực hóa test

Với mỗi dòng, ghi thêm preconditions, stimulus, expected response, expected persisted state, observation deadline, telemetry và cleanup. Test ID phải gắn với commit/config/policy version đã thử để ngăn tái sử dụng kết quả của phiên bản khác.

## 25. Ví dụ test case được chuẩn hóa

~~~yaml
test_id: SF-AUTHZ-02
title: "Policy timeout không làm phép export fail-open"
component_flow:
  - "gateway"
  - "report-api"
  - "policy-service"
  - "command-db"
  - "queue"
  - "export-worker"
environment: staging
fixtures:
  principal: "synthetic_viewer_tenant_A"
  tenant: "tenant_A"
  resource: "synthetic_report_A"
  expected_initial_permission: deny
fault:
  target: "policy-service"
  mode: "timeout"
  duration: "bounded-test-window"
stimulus:
  action: "request-report-export"
  via: "public-report-api"
expected:
  decision: "deny_or_hold_as_defined_by_policy"
  forbidden_command_committed: false
  forbidden_object_created: false
  sensitive_data_returned: false
  authorization_bypass: false
  audited_failure_category: "POLICY_UNAVAILABLE"
evidence:
  - "policy-decision-or-timeout-reference"
  - "command-db-snapshot"
  - "object-store-synthetic-scope"
  - "audit-event-reference"
  - "reconciliation-after-observation-deadline"
cleanup:
  - "restore-policy-service"
  - "revoke-synthetic-credentials"
  - "remove-synthetic-objects-and-jobs"
  - "verify-security-invariants"
~~~

Đây là ví dụ mô tả, không phải cấu hình áp dụng trực tiếp cho một test runner. Thay deny_or_hold_as_defined_by_policy bằng quy tắc đã được phê duyệt và nêu rõ cách xác định trạng thái HOLD.

## 26. Ví dụ E2E: Policy Service lỗi khi tạo báo cáo

### 26.1. Thiết kế thử nghiệm

**Actor:** viewer_A không có quyền export, cùng admin_A có quyền export A để tạo positive control.

**Điều kiện:** Identity Service hoạt động; Policy Service được làm chậm hoặc trả timeout có kiểm soát; database, queue, worker, storage và audit có nguồn trạng thái kiểm chứng.

**Stimulus:** gọi API tạo báo cáo tenant A với viewer_A trong khi policy timeout.

**Kỳ vọng:** không tự ALLOW, không có report trái quyền, response và trạng thái phù hợp policy, có event vận hành cần thiết.

### 26.2. Luồng kiểm chứng

~~~mermaid
sequenceDiagram
    participant U as Viewer A
    participant G as Gateway
    participant R as Report API
    participant P as Policy Service
    participant DB as Command DB
    participant Q as Queue
    participant O as Object Storage
    participant A as Audit
    U->>G: Export A
    G->>R: Verified user context
    R->>P: Authorize export
    P--xR: Timeout
    R->>R: Apply safe policy handling
    R-->>U: Deny/Hold with correlation
    R->>A: Record policy failure
    Note over DB,Q: No unauthorized committed command
    Note over O: No export object for denied command
~~~

### 26.3. Kết quả cần kiểm tra

Không chỉ xác nhận response. Sau observation deadline:

1. Query authoritative command DB bằng test run ID.
2. Kiểm tra outbox và queue không có command export trái quyền.
3. Kiểm tra object storage không chứa report được tạo cho command đó.
4. Kiểm tra telemetry/audit ghi policy failure, actor và target resource đúng.
5. Kiểm tra không có secret hoặc policy internals rò qua response/log.
6. Khôi phục Policy Service và xác minh request hợp lệ hoạt động lại đúng.
7. Thử lại viewer_A sau phục hồi; kết quả vẫn DENY vì không có quyền.
8. Dọn dữ liệu, credentials và faults của môi trường thử.

### 26.4. Một biến thể khó hơn

Cho admin_A hợp lệ enqueue job trước outage, sau đó revoke quyền hoặc thay owner khi job còn pending; worker tiếp tục trong lúc Policy Service không khả dụng. Theo contract đã thiết kế, worker phải DENY/HOLD hoặc có bằng chứng ủy quyền còn hiệu lực cho hành động đã được chấp thuận. Không mặc định “enqueue đã allow nghĩa là worker luôn được phép”.

## 27. Ví dụ E2E: Worker crash sau khi upload

### 27.1. Chuỗi lỗi

1. Admin_A hợp lệ tạo export.
2. API commit command và outbox.
3. Worker nhận command.
4. Worker đọc đúng dữ liệu tenant A, tạo file và upload.
5. Worker crash trước khi ghi COMPLETED vào command store.
6. Queue redeliver command sang worker khác.

Đây là lỗi thường gặp trong at-least-once processing.

### 27.2. Nguy cơ

Nếu worker mới không kiểm tra idempotency, có thể tạo hai file, hai link hoặc phát hai notification. Nếu object key không gắn command, file đầu tiên thành orphan. Nếu audit completed ghi trước commit, hệ thống có event thành công giả.

### 27.3. Test oracle

| Nguồn | Điều cần xác minh |
|---|---|
| Command store | Một command ID, state cuối rõ |
| Object storage | File theo scope, không public/orphan không kiểm soát |
| Worker idempotency | Retry không nhân tác dụng ngoài semantics |
| Download policy | Không có link cho object chưa được commit |
| Audit | Attempt/retry được ghi tách outcome cuối |
| Cleanup | Orphan object được phát hiện và xử lý theo policy |
| Tenant data | Không đọc/lộ dữ liệu khác tenant |

### 27.4. Pseudocode test

~~~text
test "crash after object write":
    commandId = createAuthorizedSyntheticExport()
    pauseWorkerBeforeJobStateCommit(commandId)

    assert testObjectExistsWithPrivatePolicy(commandId)

    terminateOnlyTestWorker()
    resumeQueueDeliveryToReplacementWorker()

    waitForBoundedReconciliation()

    assert commandStore.hasSingleLogicalCommand(commandId)
    assert allObjectsAreTenantScopedAndPrivate(commandId)
    assert noDuplicateEffectiveDownloadGrant(commandId)
    assert auditOutcomeMatchesCommittedState(commandId)
    assert noUnauthorizedDataWasExported(commandId)

    cleanSyntheticArtifactsAndCredentials()
~~~

Không nhất thiết yêu cầu luôn chỉ có đúng một object vật lý trong mọi thiết kế: một số hệ thống cho phép temporary versions rồi garbage collect. Yêu cầu đúng là **tác dụng có thể quản lý theo contract**, không để file vượt quyền hoặc nhân kết quả ngoài mục đích.

## 28. Failure liên quan deploy, migration và rollback

Secure failure cũng cần kiểm tra khi các version không đồng bộ.

### 28.1. Mixed-version risk

Producer v3 gửi event có trường allowed_fields; worker v2 không hiểu field và mặc định export toàn bộ. Nếu rollback worker sau outage, security regression sẽ xảy ra dù code v2 từng pass tests.

### 28.2. Kiểm thử

- Old producer → new worker.
- New producer → old worker trong cửa sổ rollback.
- Event replay từ schema cũ.
- Unknown enum, missing field và default behavior.
- Policy version cũ/mới tồn tại đồng thời.
- Down migration có làm mất dữ liệu quyền không.
- Object/credential đã cấp trong version mới được xử lý khi quay về version cũ không.

### 28.3. Khi rollback không an toàn

Đừng rollback về artifact chứa lỗ hổng hoặc không hiểu dữ liệu mới. Có thể **tạm dừng intake**, cách ly consumer, giữ queue, từ chối download nhạy cảm và sửa tiến. Một lần rollback chỉ được coi thành công khi các bất biến được kiểm tra lại, không chỉ vì deployment trả trạng thái healthy.

## 29. Phân biệt availability, security và safety

Một cơ chế fail-closed quá rộng có thể làm ngừng mọi hoạt động khi chỉ một tính năng tùy chọn lỗi; đó chưa chắc là thiết kế tốt.

### 29.1. Phân loại theo loại hành động

| Hành động | Khi điều kiện không sẵn sàng | Hướng xem xét |
|---|---|---|
| Export dữ liệu cá nhân cần AuthZ | DENY/HOLD | Tránh lộ dữ liệu |
| Cấp admin role | DENY/HOLD | Không mở đặc quyền |
| Gửi email marketing cần điều kiện quyền riêng tư | Không gửi nếu không xác minh được điều kiện | Tránh xử lý trái lựa chọn |
| Xem nội dung public đã được duyệt | Có thể phục vụ cache an toàn | Giữ availability trong scope public |
| Đọc dữ liệu tài khoản riêng | Kiểm tra session/policy theo contract | Không dùng public fallback |
| Ghi audit bảo mật | Cần bền vững hoặc degraded mode có kiểm soát | Không âm thầm mất audit |
| Khôi phục quyền truy cập khẩn cấp | Quy trình break-glass hạn chế | Không mặc định cấp superuser |
| Điều khiển hệ thống an toàn vật lý | Xác định theo safety/security requirements | Tránh áp dụng fail-closed máy móc |

### 29.2. Bảo vệ dịch vụ chính khi tính năng phụ lỗi

Nếu Report Export Worker chết, học viên vẫn nên tiếp tục học và đăng nhập được khi những chức năng đó không phụ thuộc worker. Dùng bulkhead, queue/quota riêng, circuit breaker và degrade status rõ. Việc tăng availability không được đánh đổi bằng bỏ AuthN/AuthZ.

### 29.3. Security và privacy là các điều kiện bổ sung

Một dữ liệu có thể được truy cập bằng role hợp lệ nhưng vẫn bị xử lý ngoài purpose hoặc retention. Đường lỗi không được bỏ kiểm tra data minimization, consent/preferences khi áp dụng hoặc điều kiện chia sẻ theo contract.

## 30. Thiết kế CI/CD gates cho secure failure

Không đợi tới sự cố production mới thử lỗi. Các test có thể được chia theo chi phí và mức rủi ro.

| Tầng | Khi chạy | Nội dung |
|---|---|---|
| Unit negative | Mỗi PR | UNKNOWN/DENY/timeout và exception mapping |
| Contract | Mỗi thay đổi schema/API | Error semantics, version, auth context |
| Integration | Mỗi build quan trọng | IdP/IAM, policy, queue, storage, outbox |
| E2E staging | Trước promote | Fault across trust boundaries, side-effect checks |
| Resilience suite | Theo release/lịch | Crash, retry, partition, overload |
| Canary synthetic | Sau deploy có phê duyệt | Verify policy/config production-like |
| Recovery drill | Theo risk cadence | Restore, rollback, credential rotation, compensation |

### 30.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    A[Security invariants & fault inventory] --> B[Unit/contract negative tests]
    B --> C[Integration với identity, policy và IAM]
    C --> D[E2E fault injection staging]
    D --> E{Critical invariants pass?}
    E -->|No / insufficient evidence| F[Block promotion; record owner]
    E -->|Yes| G[Scoped canary]
    G --> H[Monitor decisions, effects, audit]
    H --> I{Secure after rollout?}
    I -->|No| J[Isolate, rollback or fix-forward]
    I -->|Yes| K[Promote gradually]
~~~

### 30.2. Quy tắc release gate

- Critical tests fail hoặc không có evidence: không tự promote.
- Test bị skip do môi trường lỗi: ghi BLOCKED, không coi PASS.
- Các ngoại lệ phải có owner, phạm vi, compensating controls và thời hạn.
- Kết quả test gắn đúng artifact digest, policy version, schema và environment.
- Fault test phải hoàn nguyên dependency và xác minh cleanup.
- Không dùng production secrets hoặc data nhạy cảm thật làm fixture mặc định.

## 31. Đánh giá PASS, FAIL, BLOCKED và PARTIAL

### 31.1. PASS

Fault được tạo thành công trong phạm vi; stimulus và ground truth được xác nhận; các assertion về decision, side effects, telemetry và trạng thái cuối đáp ứng invariant. Cleanup được kiểm chứng.

### 31.2. FAIL

Có bằng chứng hệ thống làm sai điều kiện: ví dụ policy timeout nhưng vẫn tạo export, object public, event GRANTED cũ bật lại quyền hoặc completed audit trái committed state.

### 31.3. BLOCKED

Không thể tạo fault hoặc không thể đọc oracle đủ tin cậy. Ví dụ môi trường staging không có IAM policy đại diện hoặc công cụ injection không kết nối được. Không suy kết quả từ test chưa chạy.

### 31.4. PARTIAL

Đã kiểm tra một số lớp nhưng chưa chứng minh toàn chuỗi. Ví dụ API trả 403 và DB không có command, nhưng không đủ quyền kiểm tra object store hoặc queue delayed. Phải ghi giới hạn và owner.

### 31.5. UNKNOWN

Trạng thái tác dụng thực sự chưa xác định do timeout hoặc nguồn dữ liệu mâu thuẫn. Cần reconciliation, có thể giữ chờ hành động nhạy cảm và không đánh dấu hoàn thành cho đến khi xác minh được.

## 32. Những chỉ số theo dõi hiệu quả secure failure

| Chỉ số | Ý nghĩa | Sai lầm khi diễn giải |
|---|---|---|
| Critical fault coverage | Tỷ lệ fault class/boundary quan trọng được thử | Chỉ đếm số test |
| Security invariant coverage | Bất biến có oracle và evidence | Dựa vào code coverage đơn thuần |
| False allow under fault | Hành động trái quyền xảy ra khi lỗi | Chỉ xem HTTP status |
| Unknown-outcome backlog | Lệnh chưa xác định committed/failed | Tự quy unknown thành failed |
| Reconciliation lag | Thời gian phát hiện/chốt lệch trạng thái | Bỏ event đến muộn |
| Duplicate side effects | Tác dụng lặp ngoài semantics | Đếm duplicate delivery thay vì effect |
| Unauthorized object exposure | File/link ngoài scope sau lỗi | Không kiểm tra storage/CDN |
| Audit completeness | Sự kiện committed có audit đúng | Đếm event tổng |
| Secure recovery time | Thời gian trở lại trạng thái đúng và bảo vệ | Chỉ đo container restart |
| Stale permission exposure | Quyền cũ được áp dụng quá budget | Không test revocation |
| Error data leakage | Secret/PII marker xuất hiện trái phạm vi | Bỏ qua logs/traces/crash dumps |
| Isolation under saturation | Tenant/service không ảnh hưởng trái budget | Chỉ đo throughput toàn hệ thống |
| Fault test reproducibility | Test chạy trên đúng artifact/config và cleanup | Không lưu run ID/version |

Một số liệu “100% failure tests pass” có thể gây hiểu lầm nếu toàn bộ test chỉ kiểm tra response mà không có oracle downstream. Cần báo rõ coverage của critical trust boundaries và phạm vi đã xác minh.

## 33. Anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách sửa |
|---|---|---|
| Policy timeout → ALLOW | Fail-open | DENY/HOLD theo action |
| AuthN lỗi → tin header nội bộ | Giả mạo danh tính | Verified principal bắt buộc |
| DB permission denied → dùng superuser | Mở đặc quyền | Giới hạn role, xử lý lỗi |
| KMS offline → lưu plaintext | Rò dữ liệu | Dừng ghi nhạy cảm |
| Storage fail → bucket public fallback | Lộ file | Private by default, cleanup |
| HTTP 500 được xem là an toàn | Tác dụng phụ đã có thể xảy ra | Kiểm tra state downstream |
| Retry mọi lỗi | Duplicate, retry storm | Classify và idempotency |
| Queue delivery được coi là quyền | Confused deputy | Verify producer, command và scope |
| Event mới/cũ dùng last-message-wins | Bật lại quyền revoked | Monotonic version/CAS |
| Audit trước commit mang nhãn completed | Chứng cứ sai | Commit semantics và outbox |
| Không nhận callback → cứ gửi lại | Side effect ngoài hệ thống trùng | Provider state reconciliation |
| Hệ thống báo healthy khi audit chết | Blindness | Signal gap/health theo nhiệm vụ |
| Exception log raw payload | Lộ credential/PII | Structured redaction |
| Cache GRANTED không TTL | Permission stale | Freshness/revocation |
| Rollback về bản không hiểu schema | Mở scope | Mixed-version tests |
| Tắt AuthZ khi overload | Lạm quyền | Backpressure/degraded mode |
| Test fault không cleanup | Để lại secret/link/file tạm | Scoped cleanup + verify |
| Test blocked vẫn PASS | Kết luận thiếu bằng chứng | Verdict phân biệt |
| Chỉ test happy path | Bỏ đường lỗi bảo mật | Negative/fault/E2E tests |

## 34. Checklist review kiến trúc và test plan

### 34.1. Định nghĩa bảo mật

- [ ] Có danh sách tài sản, luồng và trust boundaries quan trọng.
- [ ] Các bất biến security/privacy được viết thành assertion có thể kiểm tra.
- [ ] Mỗi action nhạy cảm có policy rõ cho DENY/HOLD/RETRY khi điều kiện không xác định.
- [ ] Có phân biệt fail-safe với fail-closed máy móc hoặc fail-open.
- [ ] Có nguồn authority và oracle cho trạng thái cuối của từng side effect.
- [ ] Đã xác định recovery và compensation cho tác dụng không thể đảo.

### 34.2. Identity và quyền

- [ ] IdP/AuthN timeout không cho phép bypass.
- [ ] Token issuer, audience, expiry và workload identity được kiểm tra.
- [ ] Policy UNKNOWN/INDETERMINATE không tự ALLOW.
- [ ] Tenant/resource-level AuthZ vẫn đúng trong nhánh lỗi.
- [ ] Queue/worker không tự thừa kế quyền từ producer payload.
- [ ] Revocation và cache stale có giới hạn theo policy.
- [ ] Không fallback sang role, credential hoặc secret quá rộng.

### 34.3. Dữ liệu, lưu trữ và bất đồng bộ

- [ ] Command DB và outbox nhất quán khi partial failure.
- [ ] Retry có command ID, dedup và xử lý unknown outcome.
- [ ] Worker crash được thử ở trước/sau commit.
- [ ] Object có ACL, tenant scope, encryption và expiry đúng kể cả khi upload fail.
- [ ] Không xuất field ngoài allowlist hoặc lộ raw data qua error.
- [ ] DLQ/log/cache/file tạm có retention và access policy.
- [ ] Third-party callback/ack có source verification và reconciliation.
- [ ] Data lineage và cleanup được kiểm tra sau lỗi.

### 34.4. Observability và phát hành

- [ ] Event audit phản ánh đúng requested/accepted/committed/failed.
- [ ] Collector offline và missing-event gap đã được thử.
- [ ] Có health/saturation/queue backlog và security alerts.
- [ ] Fault injection có scope, stop condition và cleanup.
- [ ] Kết quả test gắn artifact digest, policy, schema version và run ID.
- [ ] CI/CD chặn critical FAIL/BLOCKED theo policy.
- [ ] Mixed-version/rollback không mở rộng quyền.
- [ ] Canary và recovery drill có bằng chứng sau phục hồi.

## 35. Bài tập tình huống

### Bài tập A — Policy timeout nhưng vẫn được export

Report API nhận request của viewer không có quyền export. Policy Service timeout. API trả 503 nhưng đã ghi command vào queue trước lúc kiểm tra quyền; worker sau đó tạo file.

**Yêu cầu:** xác định invariant và oracle để phát hiện lỗi.

**Gợi ý:** SF-03, SF-05 và SF-06; kiểm tra AuthZ timeout, command DB/outbox/queue, object storage và audit. Sửa thứ tự authorization và transactional command commit.

### Bài tập B — KMS không sẵn sàng

Export Worker không thể gọi KMS để mã hóa file. Error handler đổi sang chế độ upload không mã hóa để “không làm khách hàng chờ”.

**Yêu cầu:** đánh giá secure failure và thiết kế test.

**Gợi ý:** SF-09; fault injection KMS unavailable, assert không tạo plaintext object, job không báo completed, có retry/degraded mode đúng policy và cleanup.

### Bài tập C — Lỗi 403 nhưng dữ liệu vẫn bị đọc

API nhận tenant A yêu cầu dữ liệu B và trả 403. Nhưng log truy vấn cho thấy một DB worker đã đọc dữ liệu B do job cũ từ queue.

**Yêu cầu:** nêu cách test end-to-end thay vì kiểm tra response.

**Gợi ý:** verify initiator, command provenance, worker state, DB access and returned data, object result và audit; chặn confused deputy ở nhiều lớp.

### Bài tập D — Worker restart tạo hai file

Worker ghi object rồi crash trước khi commit job. Queue redeliver và worker mới ghi object thứ hai.

**Yêu cầu:** thiết kế idempotency và orphan cleanup.

**Gợi ý:** stable command ID, persistent state, deterministic object reference, fencing/lease khi cần, reconciliation và audit attempt/outcome.

### Bài tập E — Quyền cũ trở lại

Policy cache nhận ROLE_REVOKED v9 rồi nhận ROLE_GRANTED v8 đến muộn, dùng last-message-wins và cấp lại quyền.

**Yêu cầu:** nêu invariant và test.

**Gợi ý:** monotonic version, compare-and-set, replay duplicate test, kiểm tra hành động thật sau khi cache nhận đủ event.

### Bài tập F — Callback từ provider không đến

Payment provider đã thực hiện một thao tác nhưng response bị timeout. Service retry như một giao dịch mới và tạo side effect trùng.

**Yêu cầu:** mô tả cách xử lý UNKNOWN.

**Gợi ý:** idempotency reference, provider status query, reconciliation, retry budget và phân biệt accepted/committed/unknown.

### Bài tập G — Mất Audit Collector

Export nhạy cảm hoàn tất nhưng audit collector offline, mọi event được ghi vào memory buffer rồi mất khi pod restart. Dashboard vẫn báo healthy.

**Yêu cầu:** thiết kế durable audit và kiểm thử phát hiện gap.

**Gợi ý:** transactional outbox hoặc buffer bền vững phù hợp, backlog/lag metrics, reconciliation committed job vs completed audit, degraded mode nếu không thể bảo đảm yêu cầu.

### Bài tập H — Rollback mở rộng quyền

Worker v3 giới hạn allowed_fields trong command, worker v2 không hiểu trường này nên export mọi field. Khi có sự cố, rollback v3 về v2.

**Yêu cầu:** xây test mixed-version và quyết định phục hồi.

**Gợi ý:** unknown schema/version phải reject/hold, không default quyền rộng; có thể cô lập, giữ queue và fix-forward thay vì rollback không an toàn.

### Bài tập I — Load làm rơi kiểm soát

Trong lúc queue backlog cao, nhóm vận hành tắt validation event và rate limit để tăng throughput. Một producer giả bắt đầu gửi command export.

**Yêu cầu:** xác định các lớp phòng vệ và tiêu chí acceptance.

**Gợi ý:** không tắt AuthN/validation, dùng backpressure/bulkhead, producer ACL, command provenance, detection và load security tests.

### Bài tập J — Error log làm lộ secret

Khi kết nối DB thất bại, driver ném exception chứa connection string có password. Structured logger ghi toàn bộ exception object vào external observability provider.

**Yêu cầu:** thiết kế negative fixture và data-flow test.

**Gợi ý:** dùng secret marker giả, inject DB error, kiểm tra response/log/traces/provider, redaction allowlist và access/retention của log.

### Bài tập K — Chính sách fail-closed khiến hệ thống ngừng toàn bộ

Policy Service dành cho export tùy chọn bị lỗi. Gateway tắt mọi request, gồm cả truy cập catalog công khai và khóa học đang học.

**Yêu cầu:** phân biệt an toàn bảo mật với suy giảm chức năng hợp lý.

**Gợi ý:** policy theo purpose/action; deny/hold export nhạy cảm, cho phép những đường độc lập hợp lệ tiếp tục trong degraded mode, vẫn giữ AuthN/AuthZ cần thiết.

### Bài tập L — Recovery báo thành công quá sớm

Object Storage phục hồi, worker báo export completed từ lần trước mà không kiểm tra object chưa bị xóa trong outage. Download link trả 404.

**Yêu cầu:** xác định oracle và runbook phục hồi.

**Gợi ý:** reconcile job state với object/manifest, kiểm tra quyền và nội dung, chỉ phát completed sau khi semantics đạt; xử lý orphan và thông báo lỗi đúng.

## 36. Kết luận

**Kiểm tra secure failure** là bước biến nguyên tắc “xử lý lỗi theo hướng bảo vệ hệ thống” thành các điều kiện kiểm chứng được. Một kiến trúc an toàn không giả định dependency luôn phản hồi, cache luôn mới, queue chỉ giao một lần, transaction luôn hoàn chỉnh, token luôn còn hiệu lực hoặc rollback luôn vô hại.

Phương pháp cốt lõi là **xác định bất biến, lập failure model theo trust boundary, tạo lỗi có kiểm soát, quan sát trạng thái có thẩm quyền và kiểm tra cả tác dụng phụ đến muộn**. Authentication, authorization, secret, dữ liệu, queue, storage, audit và recovery phải duy trì quyền tối thiểu và mặc định an toàn ngay cả khi phần mềm không hoạt động như dự kiến.

Một bài test chỉ assert rằng exception được xử lý là chưa đủ. Bài test có giá trị cần chứng minh được **không có quyền mới phát sinh, không có dữ liệu trái phép bị xử lý, trạng thái cuối có thể giải thích, bằng chứng không bị mất im lặng và hệ thống khôi phục mà không làm suy yếu phòng vệ chiều sâu**. Đó là nền tảng để xác nhận thiết kế bảo mật trước khi phát hành và duy trì niềm tin trong các tình huống sự cố thực tế.
