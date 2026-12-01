# Xử lý discovery không đồng bộ và credential SCM hết hạn

> **Chương:** Xử lý sự cố. **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Bài học tập trung xử lý repository không được discovery đúng lịch, Catalog hiển thị metadata cũ và credential của Source Code Management (SCM) hết hạn hoặc mất quyền.

## 1. Triệu chứng và tác động

Backstage Software Catalog lấy entity descriptor từ repository SCM. Discovery provider tìm repository và descriptor; Catalog xử lý location để tạo hoặc cập nhật entity. Khi một mắt xích lỗi, có thể gặp:

- Repository mới đã có catalog-info.yaml nhưng không xuất hiện trong Catalog.
- Entity cũ vẫn hiển thị nhưng description, tags, owner hoặc annotations không đổi sau commit.
- Provider schedule chạy trễ, timeout hoặc liên tục báo lỗi.
- Backend log có lỗi xác thực SCM, rate limit hoặc không tìm thấy repository.
- Entity có processing error, source location không truy cập được hoặc owner relation bị thiếu.
- Repository private biến mất khỏi kết quả discovery sau khi credential thay đổi.

Các triệu chứng giống nhau nhưng nguyên nhân khác nhau. Repository không được phát hiện là vấn đề discovery; location đã tồn tại nhưng entity chưa cập nhật thường liên quan fetch, Catalog processing hoặc refresh. Credential hết hạn có thể làm cả discovery và đọc descriptor thất bại.

Metadata stale có thể khiến developer liên hệ sai owner, mở nhầm repository hoặc dùng tài liệu cũ. Một entity vẫn hiển thị không chứng minh đồng bộ đang hoạt động; cần kiểm tra source, thời điểm cập nhật, provider health và processing status.

## 2. Hiểu đúng các giai đoạn đồng bộ

~~~mermaid
flowchart TD
    A["GitHub organization / repository"] --> B["GitHub integration credential"]
    B --> C["Discovery provider schedule"]
    C --> D["List and filter repositories"]
    D --> E["Find catalog descriptor"]
    E --> F["Catalog Location"]
    F --> G["Fetch descriptor"]
    G --> H["Validate and process entity"]
    H --> I["Resolve owner / system references"]
    I --> J["Software Catalog"]
    J --> K["Backstage UI and API"]
    L["Commit metadata update"] --> A
    M["Entity/location refresh"] --> G
~~~

| Giai đoạn | Thành phần | Dấu hiệu hoàn tất |
|---|---|---|
| Kết nối SCM | GitHub integration và credential | Backend đọc được API/repository |
| Discovery | GitHub discovery provider | Repository được tìm thấy theo organization/filter |
| Descriptor discovery | catalogPath và branch | Tìm đúng catalog-info.yaml |
| Location registration | Catalog Location | Source location xuất hiện |
| Fetch/process | Catalog backend | Descriptor được đọc và validate |
| Reference resolution | Catalog processor | Owner/System relation resolve |
| Entity update | Software Catalog | Metadata mới hiển thị |

**Discovery schedule không đồng nghĩa entity refresh.** Provider schedule tìm repository và đồng bộ danh sách location. Catalog processing đọc và xử lý các location đã đăng ký. Refresh một entity/location có thể đọc lại descriptor hiện có, nhưng không sửa được filter hoặc credential khiến repository mới chưa từng được phát hiện.

## 3. Phân loại sự cố trước khi thay đổi cấu hình

| Triệu chứng | Lớp cần điều tra đầu tiên |
|---|---|
| Repository mới không có trong Catalog | Discovery provider, organization, filter, branch, path |
| Repository có trên GitHub nhưng provider không liệt kê | SCM credential, quyền organization/repository, API rate limit |
| Location không xuất hiện | Provider execution và descriptor discovery |
| Location có nhưng entity không tồn tại | Fetch, YAML/schema, catalog rules, processor |
| Entity tồn tại nhưng metadata cũ | Refresh/processing, source branch/path, cache và thời điểm commit |
| Owner không đúng hoặc relation thiếu | spec.owner, Group/User entity và reference resolution |
| Nhiều entity/source cùng khai báo một component | Duplicate entity ref và location ownership |
| Provider schedule không chạy đúng giờ | Scheduler, backend health, timeout và provider logs |

Ghi nhận entity reference, repository URL, branch, descriptor path, provider ID, lần commit gần nhất và thời điểm lỗi. Không xóa entity hoặc đăng ký lại location hàng loạt trước khi hiểu nguyên nhân.

## 4. Kiểm tra credential SCM và các loại hết hạn

Credential thường được cấu hình trong GitHub integration của Backstage backend. Provider dùng integration phù hợp với host để gọi GitHub API. Có thể dùng Personal Access Token (PAT) hoặc GitHub App tùy chính sách tổ chức.

### 4.1. Personal Access Token

PAT có thể bị vô hiệu hoặc không còn dùng được khi:

- Đã tới ngày hết hạn.
- Người dùng thu hồi token.
- Token owner bị khóa/xóa hoặc mất quyền organization.
- Fine-grained token chưa được organization approve.
- Token thiếu quyền đọc metadata/content hoặc repository mục tiêu.
- Organization yêu cầu SSO authorization nhưng token chưa được authorize.
- Secret manager vẫn giữ giá trị cũ sau khi token đã rotate.

Không giả định mọi lỗi 401 đều do ngày hết hạn. Token sai, bị revoke, host sai hoặc secret injection không hoạt động cũng có thể gây lỗi xác thực.

### 4.2. GitHub App

GitHub App thường dùng private key và thông tin App/installation để tạo installation access token có thời hạn ngắn. Backend/integration có thể tự lấy token mới nếu được cấu hình đúng.

Phân biệt:

- Private key của App: credential dùng để xác thực App; có thể bị rotate hoặc revoke.
- Installation access token: token ngắn hạn được cấp cho installation.
- App installation permissions: xác định repository và quyền App được truy cập.
- Organization approval: tổ chức có thể yêu cầu phê duyệt App hoặc repository access.

Nếu installation token hết hạn theo chu kỳ bình thường, integration đúng cấu hình sẽ xin token mới. Nếu việc tạo token thất bại, kiểm tra private key, App ID/installation, quyền và trạng thái installation.

### 4.3. Quyền tối thiểu

Provider chủ yếu cần đọc danh sách repository và nội dung descriptor. Cấp quyền read-only tương ứng:

- Metadata/repository listing ở phạm vi organization cần quét.
- Contents read trên repository chứa descriptor.
- Quyền organization/repository cần để liệt kê repository private.
- Với GitHub App, cài App vào đúng organization/repository và cấp quyền tối thiểu.

Tên quyền cụ thể phụ thuộc endpoint và provider version. Đối chiếu integration đang dùng; không cấp quyền ghi code nếu discovery chỉ cần đọc.

## 5. Diễn giải mã lỗi SCM

HTTP status giúp định hướng nhưng cần kết hợp response body, GitHub headers và Backstage logs.

| Mã/trạng thái | Khả năng thường gặp | Hướng kiểm tra |
|---|---|---|
| 401 Unauthorized | Token sai, hết hạn, bị revoke hoặc không được nạp | Secret source, token status, host, rotation |
| 403 Forbidden | Thiếu quyền, organization policy, SSO hoặc rate limit | Response body, rate-limit headers, SSO, App installation |
| 404 Not Found | Repository/file không tồn tại hoặc credential không nhìn thấy private resource | Owner/repo, branch, path, repository access |
| 422 Unprocessable Entity | Request/filter/API input không hợp lệ | Endpoint, query, filter và response message |
| 429 Too Many Requests | Rate limit nếu endpoint/proxy trả mã này | Retry-After và giảm tần suất |
| Timeout / DNS / TLS | Mạng, proxy, DNS, certificate hoặc API chậm | Outbound connectivity và timeout |
| 5xx | SCM/provider/backend dependency tạm thời lỗi | Retry, incident phía dịch vụ, scheduler backlog |

GitHub có thể dùng 403 cho cả permission denied và rate limit. Kiểm tra X-RateLimit-Remaining, X-RateLimit-Reset, Retry-After và thông tin SSO nếu có. Không kết luận 403 chắc chắn là token thiếu scope.

### 5.1. 404 với repository private

Repository private không được cấp quyền có thể trả 404 để không tiết lộ sự tồn tại của tài nguyên. So sánh bằng credential đã biết có quyền và kiểm tra App installation trước khi kết luận repository bị xóa.

### 5.2. Rate limit khác token hết hạn

Nếu token hợp lệ nhưng quota cạn, request có thể bị giới hạn đến thời điểm reset. Tạo token mới không nhất thiết giải quyết primary rate limit; cần giảm phạm vi quét, tần suất hoặc request trùng lặp.

## 6. Thu thập bằng chứng an toàn

Trước khi đổi token, branch filter hoặc schedule, thu thập:

- Timestamp và timezone của lần provider chạy gần nhất.
- Provider ID và organization đang cấu hình.
- Repository/branch/path dự kiến.
- Backend log quanh thời điểm lỗi.
- HTTP status và response message đã redact.
- Rate-limit/Retry-After headers nếu có.
- Thời điểm token được tạo/hết hạn và nguồn secret.
- Entity reference, source location và processing status.
- Commit SHA có metadata mới.
- Kết quả truy cập repository bằng credential được phê duyệt.

Không copy raw Authorization header, token, private key hoặc secret manager value vào ticket/chat/log. Redact credential và dữ liệu cá nhân khi chia sẻ evidence.

Provider log cho biết lịch discovery, truy vấn organization, filter repository và tìm descriptor. Catalog processing log cho biết location được fetch, YAML được parse, entity được validate và references được resolve. Provider chạy thành công không chứng minh mọi entity đều processing thành công.

## 7. Kiểm tra GitHub integration trong cấu hình Backstage

Cấu hình GitHub integration thường nằm trong app-config.yaml hoặc lớp cấu hình môi trường/secret tương ứng:

~~~yaml
integrations:
  github:
    - host: github.com
      token: GITHUB_TOKEN_FROM_SECRET
~~~

GITHUB_TOKEN_FROM_SECRET là placeholder, không phải token thật. Trong triển khai, tham chiếu biến môi trường hoặc secret store theo cơ chế cấu hình Backstage, ví dụ biến môi trường GITHUB_TOKEN. Không commit token thật vào app-config.yaml, Docker image, log hoặc repository.

### 7.1. Kiểm tra secret injection

Xác minh theo môi trường chạy backend:

- Secret manager có secret version mới không?
- Workload identity/secret mount có quyền đọc secret không?
- Biến môi trường được đặt đúng tên không?
- Backend process có nhận giá trị mới sau rotation không?
- Có nhiều backend replica dùng secret version khác nhau không?
- Có config overlay nào ghi đè giá trị không?

Không in giá trị biến môi trường ra console để kiểm tra. Dùng secret version, timestamp, deployment revision và kết quả API thay vì hiển thị secret.

### 7.2. Credential cho nhiều host

Nếu Backstage kết nối cả github.com và GitHub Enterprise, mỗi host cần integration entry phù hợp. Kiểm tra provider đang truy cập đúng host và đúng credential. Không dùng một token cho host/organization khác nếu token không được cấp quyền.

## 8. Xoay vòng PAT an toàn

Khi PAT sắp hết hạn hoặc đã hết hạn, thay credential theo quy trình có kiểm soát.

1. Xác định owner, host, organization và repository scope của token cũ.
2. Tạo token mới với quyền read tối thiểu cần thiết.
3. Hoàn tất organization approval/SSO authorization nếu được yêu cầu.
4. Lưu token mới vào secret manager dưới secret version mới.
5. Cập nhật reference của Backstage backend sang secret mới.
6. Roll/restart backend theo deployment strategy để tất cả replica nhận credential mới.
7. Kiểm tra backend đọc được organization và repository private.
8. Chạy discovery/refresh có kiểm soát và xác minh entity cập nhật.
9. Theo dõi lỗi xác thực/rate limit qua ít nhất một chu kỳ provider.
10. Thu hồi token cũ sau khi xác nhận không còn workload sử dụng.

Nếu token đã bị lộ hoặc bị revoke do incident, ưu tiên revoke ngay và dùng credential mới theo quy trình incident response; không giữ token bị compromise để duy trì overlap.

### 8.1. Backend nhiều replica

Nếu chạy nhiều Backstage backend replica, rollout phải bảo đảm mọi replica có cùng secret version. Một replica còn token cũ có thể tạo lỗi discovery chập chờn.

Ghi lại secret version, backend deployment revision, replica count, thời điểm replica cuối cùng nhận secret mới và provider execution sau rotation.

### 8.2. Restart và config reload

Thay secret trong secret manager không tự bảo đảm process đang chạy đã đọc giá trị mới. Hành vi reload phụ thuộc cách triển khai secret và config. Nếu integration đọc token từ environment lúc khởi động, cần restart/rollout backend để nạp giá trị mới. Thực hiện theo deployment procedure và xác minh tất cả replica.

Không restart toàn bộ portal tùy tiện nếu chỉ backend Catalog cần credential. Chọn đúng workload và rollout phù hợp.

## 9. Khắc phục credential GitHub App

Nếu dùng GitHub App, kiểm tra lần lượt:

1. App có còn tồn tại và được organization cài đặt không?
2. Installation có bao gồm repository cần discovery không?
3. App ID/installation ID có đúng không?
4. Private key hiện tại có hợp lệ và được backend đọc không?
5. Private key có bị rotate/revoke nhưng secret store chưa cập nhật không?
6. App permissions có đủ metadata/content read và repository listing không?
7. Organization có thay đổi policy hoặc yêu cầu phê duyệt lại không?
8. Backend có thể tạo installation access token mới không?

### 9.1. Rotate private key

Khi private key sắp hết hạn hoặc bị lộ, tạo key mới theo quy trình GitHub App, lưu an toàn, cập nhật secret reference và rollout backend để dùng key mới. Sau khi xác minh App tạo được installation token và provider truy cập repository, revoke key cũ theo quy trình.

Nếu key bị compromise, xử lý như security incident: revoke, đánh giá hoạt động truy cập, kiểm tra audit log và xác minh không có repository ngoài phạm vi bị đọc.

### 9.2. Installation access token hết hạn

Installation token có vòng đời ngắn. Nếu backend không tự tạo token mới, kiểm tra integration configuration, private key, App/installation permission và clock/time synchronization. Không lưu installation token tạm thời làm credential dài hạn.

## 10. Kiểm tra cấu hình GitHub discovery provider

Ví dụ cấu hình provider cho một organization:

~~~yaml
catalog:
  providers:
    github:
      production:
        organization: acme-platform
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
          initialDelay:
            seconds: 15
~~~

Các giá trị là ví dụ; điều chỉnh theo provider version và naming convention của tổ chức.

Kiểm tra:

- Provider module đã được đăng ký trong Catalog backend.
- Provider ID production đúng với log và cấu hình.
- Organization là organization cần quét.
- catalogPath đúng vị trí descriptor.
- filters.branch là branch chứa descriptor.
- filters.repository khớp repository cần discovery.
- Schedule có frequency/timeout hợp lý.
- Credential integration dùng đúng host.

### 10.1. Filter quá hẹp

Nếu repository mới không xuất hiện, kiểm tra regex, branch và path. Regex chỉ khớp service-* sẽ bỏ qua repository orders-api nếu tên không đúng pattern. Không mở rộng filter toàn organization thiếu kiểm soát; xác định naming rule trước.

### 10.2. Branch hoặc path sai

Provider có thể tìm descriptor trên branch được cấu hình. Nếu file chỉ có ở develop nhưng filter yêu cầu main, discovery sẽ không tìm thấy. Xác minh branch tồn tại, credential đọc được branch, file đúng path/chữ hoa-thường và đã được push lên remote.

### 10.3. Provider schedule bị timeout

Nếu số repository lớn hoặc GitHub API chậm, scan có thể vượt timeout. Kiểm tra số repository, filter, API rate limit, concurrency và log duration. Chỉ tăng timeout sau khi xác định công việc thực sự cần thời gian; không che lỗi credential hoặc query không giới hạn.

## 11. Discovery không đồng bộ với Catalog refresh

Đây là lỗi dễ gây nhầm lẫn nhất.

**Trường hợp A — Repository mới chưa xuất hiện**

- Discovery provider chưa chạy hoặc chưa hoàn tất.
- Repository không khớp filter.
- Credential không liệt kê được repository.
- Descriptor không có ở branch/path cấu hình.
- Provider lỗi trước khi tạo location.

Hành động: kiểm tra provider schedule/log, GitHub API access, filter và descriptor path. Refresh một entity không tồn tại không thay thế discovery.

**Trường hợp B — Location đã có, metadata vẫn cũ**

- Source descriptor chưa được fetch lại.
- Location/entity refresh chưa chạy hoặc đang chờ.
- Commit nằm ở branch khác branch Catalog đọc.
- Processing error do YAML/schema/reference.
- Catalog queue đang backlog.

Hành động: mở entity/location, dùng chức năng Refresh nếu được cấp quyền và phiên bản hỗ trợ; kiểm tra processing status/log. Xác minh source URL và commit mới.

**Trường hợp C — Entity có processing error**

- YAML sai hoặc thiếu field bắt buộc.
- Entity kind không được catalog.rules cho phép.
- Owner/System reference không resolve.
- Annotation hoặc URL nguồn sai.
- SCM credential không đọc được descriptor.

Hành động: sửa đúng nguồn metadata sau review, bảo đảm referenced entity tồn tại và refresh lại.

### 11.1. Hai độ trễ đồng bộ

Tổng thời gian từ commit đến UI có thể gồm chờ discovery schedule, provider scan, Catalog refresh/fetch location, parse/validate/resolve references và UI/API cache. Ghi timestamp cho từng mốc thay vì chỉ ghi “Catalog chậm”.

## 12. Kiểm tra entity và source location

Với một Component đã biết, kiểm tra:

- Entity reference và namespace.
- Source location URL và repository.
- Branch/path descriptor.
- Commit SHA hoặc thời điểm cập nhật source nếu có.
- Processing errors.
- Owner/System relations.
- Provider ID và location ownership nếu có trong metadata/log.

Không xóa entity để ép discovery chạy lại. Việc xóa có thể làm mất reference, gây gián đoạn liên kết TechDocs hoặc plugin dùng entity ref.

### 12.1. Entity stale nhưng source đúng

Nếu source URL đúng và GitHub đã có commit mới, refresh location/entity và kiểm tra processor. Nếu refresh thành công nhưng metadata vẫn cũ, xác minh branch/path trong source location và xem descriptor có được đọc từ commit dự kiến hay không.

### 12.2. Duplicate entity

Nhiều repository/location có thể khai báo cùng kind/namespace/name. Kiểm tra entity source và locations trước khi sửa. Chọn một nguồn sở hữu rõ ràng, chuyển reference theo quy trình và loại bỏ descriptor trùng qua pull request được review. Không chỉnh entity trực tiếp trong database Catalog.

### 12.3. Owner/System reference bị stale

Nếu metadata owner đã đổi nhưng Group mới chưa được nạp, entity có thể tồn tại nhưng relation không resolve. Đồng bộ Group/User/System từ nguồn danh tính chính thức trước, sau đó refresh Component. Không đổi owner về nhóm cũ chỉ để che processing error.

## 13. Rate limit và lịch đồng bộ

Quét toàn organization quá thường xuyên có thể tiêu thụ GitHub API quota, đặc biệt khi có nhiều provider/backend replica.

Điều tra số repository trong phạm vi scan, số lần provider chạy, số request mỗi lần scan, quota còn lại/reset time, timeout/retry và các provider trùng phạm vi.

Biện pháp:

- Giới hạn organization/repository bằng filter phù hợp.
- Chọn frequency theo nhu cầu cập nhật thực tế.
- Tránh tạo nhiều provider trùng phạm vi.
- Dùng GitHub App/credential phù hợp quy mô và policy.
- Tôn trọng Retry-After và reset time.
- Theo dõi thời gian scan và số repository được xử lý.
- Phân biệt quota exhaustion với permission denied.

Không tăng schedule frequency để chữa metadata stale nếu nguyên nhân là provider thiếu quyền hoặc descriptor processing bị lỗi.

## 14. Quan sát và cảnh báo

Dashboard vận hành Catalog nên tách discovery health khỏi entity processing health.

| Tín hiệu | Ý nghĩa |
|---|---|
| Provider last run / duration | Lần discovery gần nhất và thời gian chạy |
| Provider run failures | Số lần provider scan lỗi |
| Repositories discovered | Số repository phù hợp filter |
| Locations added/removed | Biến động nguồn catalog |
| Catalog processing errors | Descriptor fetch/validation/processor lỗi |
| Entity refresh age | Thời gian từ lần cập nhật entity gần nhất |
| SCM auth failures | Lỗi xác thực/ủy quyền |
| SCM rate-limit remaining | Quota còn lại |
| Scheduler lag | Provider hoặc processing job chạy trễ |
| Unresolved owner references | Entity chưa resolve ownership |

Tên metric cụ thể tùy phiên bản Backstage và instrumentation. Nếu chưa có metric sẵn, bổ sung log-based metric hoặc custom instrumentation. Không giả định tất cả tín hiệu trong bảng là metric mặc định.

### 14.1. Log fields hữu ích

Ghi provider ID, organization, repository slug, source location, operation type, result/status, HTTP status, duration, retry count, rate-limit reset timestamp, entity reference và backend replica/revision. Không log token, private key, Authorization header hoặc config đã resolve.

### 14.2. Alert gợi ý

- Provider không chạy thành công trong nhiều chu kỳ liên tiếp.
- Số repository được phát hiện giảm bất thường.
- SCM auth failure tăng.
- Rate limit gần cạn hoặc liên tục bị reset.
- Processing error tăng hoặc tồn tại quá lâu.
- Entity critical stale vượt ngưỡng freshness.

Alert cần owner, severity, dashboard/log link và runbook. Không alert mỗi lần một repository không có descriptor nếu đó là trạng thái được mong đợi.

## 15. Quy trình xử lý sự cố end-to-end

1. **Xác định phạm vi:** repository, organization, provider ID, branch, descriptor path, entity ref và commit time.
2. **Kiểm tra provider:** lần chạy thành công cuối, số repository phát hiện và filter.
3. **Kiểm tra credential:** phân loại HTTP status, secret version, host, quyền, PAT expiry hoặc GitHub App installation/private key.
4. **Kiểm tra source:** repository còn tồn tại, branch/path đúng, descriptor đã merge/push.
5. **Kiểm tra Catalog Location:** location đã đăng ký chưa; nếu chưa, xử lý discovery; nếu có, kiểm tra URL và processing.
6. **Kiểm tra descriptor/reference:** YAML, entity kind, metadata.name, owner, System và annotations.
7. **Khôi phục đồng bộ:** rotate credential hoặc sửa filter/path, rollout backend nếu cần, chờ provider chạy, refresh location/entity.
8. **Xác minh:** so sánh source commit với entity metadata, owner relation, repository link, processing status và provider health.

## 16. Runbook xoay credential và resync

~~~text
TRIAGE
  |
  +--> Confirm provider ID / organization / repository
  |
  +--> Classify SCM response: 401 / 403 / 404 / rate limit / network
  |
  v
CREDENTIAL CHECK
  |
  +--> PAT: expiry, revoke, scope, SSO, organization approval
  |
  +--> GitHub App: private key, app/installation, permissions
  |
  v
ROTATE
  |
  +--> Create replacement credential with read-only scope
  +--> Store new secret version
  +--> Roll backend replicas to consume new version
  +--> Verify SCM API access
  |
  v
DISCOVERY
  |
  +--> Run/wait provider schedule
  +--> Verify repository and descriptor location
  |
  v
CATALOG PROCESSING
  |
  +--> Refresh known location/entity if needed
  +--> Check YAML, owner and System references
  |
  v
VERIFY
  |
  +--> Entity metadata matches source commit
  +--> Owner/System relations resolved
  +--> Provider and processing errors cleared
  +--> Revoke old credential after successful rotation
~~~

Không xóa hàng loạt entity/location, không xóa database Catalog và không đăng ký lại toàn bộ repository như bước đầu tiên. Nếu rotation chưa thể hoàn tất, giữ nguyên entity hiện có, thông báo owner và ưu tiên khôi phục quyền SCM. Không tạo metadata giả hoặc thay owner bằng giá trị suy đoán để che tình trạng stale.

## 17. Bài thực hành: mô phỏng credential hết hạn và khôi phục discovery

### Mục tiêu

- Nhận diện provider failure do SCM credential.
- Phân biệt discovery failure với processing failure.
- Rotate PAT hoặc GitHub App credential trong môi trường lab.
- Khôi phục provider schedule và Catalog processing.
- Chứng minh metadata mới được đồng bộ và owner relation chính xác.

### Điều kiện lab

- Backstage sandbox có Catalog backend và GitHub discovery provider.
- GitHub organization/repository thử nghiệm có catalog-info.yaml.
- Secret manager hoặc cơ chế cấp environment secret cho backend.
- PAT thử nghiệm có thể revoke hoặc GitHub App test installation.
- Quyền xem backend logs và Catalog UI.
- Group owner hiện hữu và Group owner mới đã được nạp.
- Không revoke credential production hoặc đưa token thật vào lab.

### Thực hành A — Baseline

1. Ghi provider ID, organization, branch, catalogPath và schedule.
2. Xác nhận repository được discovery.
3. Xác nhận entity xuất hiện và owner relation resolve.
4. Ghi commit SHA, entity metadata và provider last-run timestamp.
5. Commit thay đổi description trong repository lab.
6. Chờ provider/refresh và ghi thời gian cập nhật.

### Thực hành B — Mô phỏng lỗi credential

1. Dùng token thử nghiệm có thể revoke hoặc môi trường test riêng.
2. Revoke token hoặc thay bằng credential không hợp lệ trong lab.
3. Chờ provider schedule chạy.
4. Thu thập status code và log đã redact.
5. Xác định lỗi ở integration, provider discovery hay Catalog processing.
6. Xác minh entity cũ còn hiển thị nhưng dữ liệu có thể stale.
7. Không xóa location/entity trong bước chẩn đoán.

### Thực hành C — Rotate credential

1. Tạo PAT mới hoặc rotate GitHub App private key theo lab.
2. Cấp quyền read tối thiểu cho repository/organization.
3. Lưu credential trong secret manager.
4. Cập nhật secret reference cho backend.
5. Roll/restart backend nếu cơ chế secret không hot-reload.
6. Xác minh tất cả backend replica nhận secret version mới.
7. Kiểm tra SCM API access mà không in secret ra log.

### Thực hành D — Khôi phục discovery và processing

1. Chờ provider schedule hoặc kích hoạt cơ chế chạy được hỗ trợ.
2. Xác nhận repository được liệt kê và descriptor được tìm thấy.
3. Xác nhận Catalog Location tồn tại/được cập nhật.
4. Refresh entity/location nếu cần và được cấp quyền.
5. Kiểm tra processing status và owner/System reference.
6. So sánh entity description/tags với commit mới.
7. Thu hồi token cũ sau khi rotation được xác minh.

### Thực hành E — Kiểm tra lỗi độc lập

1. Giữ credential hợp lệ nhưng đổi branch filter sang branch không có descriptor.
2. Xác minh provider không tìm được file.
3. Khôi phục branch đúng và xác minh discovery.
4. Sửa YAML owner thành Group chưa tồn tại trong branch lab.
5. Xác minh location được fetch nhưng entity reference không resolve.
6. Khôi phục Group reference và refresh để xác nhận processing thành công.

### Nhật ký lab

| Mốc | Evidence | Kết quả |
|---|---|---|
| Baseline | Provider ID, entity ref, commit SHA | Ghi nhận |
| Credential failure | HTTP status, log đã redact | Phân loại |
| Rotation | Secret version, backend revision | Đã nạp |
| Discovery | Repository/location count | Đã phát hiện |
| Processing | Entity status và relation | Đã xử lý |
| Metadata | Description/tags/owner trước và sau | Khớp source |
| Cleanup | Credential cũ đã revoke | Hoàn tất |

Không ghi token, private key hoặc raw Authorization header vào nhật ký lab.

## 18. Checklist đóng sự cố

- [ ] Đã xác định đúng provider ID, organization, repository, branch và descriptor path.
- [ ] Đã phân biệt discovery, location registration và Catalog processing.
- [ ] Đã phân loại đúng 401/403/404/rate limit/network.
- [ ] Đã xác minh credential mới và quyền read tối thiểu.
- [ ] Tất cả backend replica đã nạp secret version mới.
- [ ] Provider schedule chạy thành công.
- [ ] Repository và descriptor được discovery.
- [ ] Catalog Location được xác minh.
- [ ] Entity processing không còn lỗi liên quan.
- [ ] Description, tags, owner và annotations khớp source.
- [ ] Owner/System relations resolve đúng.
- [ ] Không có duplicate entity/location ngoài chủ đích.
- [ ] Credential cũ đã được revoke sau khi rotation thành công.
- [ ] Không có secret trong log/ticket.
- [ ] Dashboard/alert và owner của runbook đã được cập nhật.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Refresh entity khi repository chưa được discovery | Không tạo được location mới | Khôi phục provider discovery trước |
| Chờ provider schedule để sửa entity processing error | Metadata tiếp tục stale | Refresh location và xem processor error |
| Cho rằng mọi 403 là thiếu scope | Bỏ sót rate limit hoặc SSO | Xem response body và rate-limit headers |
| Cho rằng 404 nghĩa repository đã bị xóa | Bỏ sót private repo access issue | Kiểm tra quyền nhìn thấy repository |
| Thay token nhưng backend không nạp secret mới | Lỗi auth tiếp tục trên replica cũ | Kiểm tra secret version và rollout |
| Dùng installation token như credential dài hạn | Lỗi lặp lại khi token hết hạn | Cấu hình GitHub App để tạo token mới |
| Cấp quyền write cho discovery | Tăng blast radius khi credential lộ | Least-privilege read permissions |
| Tăng schedule frequency khi bị rate limit | Làm quota cạn nhanh hơn | Thu hẹp filter và điều chỉnh lịch |
| Xóa entity/location để ép đồng bộ | Mất liên kết và tạo thêm lỗi | Điều tra source và refresh có kiểm soát |
| Sửa metadata trực tiếp trong Catalog DB | Source và Catalog lệch nhau | Sửa descriptor trong repository |
| Không kiểm tra Group/System reference | Owner relation vẫn lỗi | Nạp reference entity trước |
| Đóng incident khi entity còn hiển thị | Không phát hiện dữ liệu stale | So sánh source commit và entity metadata |

## 20. Câu hỏi tự kiểm tra

1. Discovery provider và Catalog processing chịu trách nhiệm ở những giai đoạn nào?
2. Vì sao repository mới không xuất hiện không thể được sửa chỉ bằng refresh một entity?
3. Khi metadata cũ nhưng location đã tồn tại, cần kiểm tra những gì?
4. HTTP 401 và 403 khác nhau thế nào trong điều tra credential?
5. Vì sao HTTP 404 chưa đủ chứng minh repository private đã bị xóa?
6. PAT hết hạn khác installation access token của GitHub App như thế nào?
7. Vì sao cần xác minh tất cả backend replica sau khi rotate secret?
8. Những quyền nào cần thiết ở mức nguyên tắc cho discovery provider?
9. Filter branch/repository/catalogPath sai gây triệu chứng gì?
10. Làm sao phân biệt rate limit với permission denied?
11. Khi nào cần chạy provider schedule và khi nào cần refresh location/entity?
12. Vì sao không nên xóa Catalog entity để xử lý dữ liệu stale?
13. Bằng chứng nào chứng minh credential rotation và metadata sync đã thành công?
14. Những thông tin nào không được ghi vào ticket hoặc backend log?

**Gợi ý đối chiếu:** (1) Provider tìm repository/descriptor và quản lý location; Catalog fetch, validate, resolve reference và lưu entity. (2) Refresh entity không thể tạo location cho repository chưa được discovery. (3) Source URL/branch/path, refresh state, processing errors, commit và queue. (4) 401 thường là credential không hợp lệ; 403 có thể là permission, SSO, organization policy hoặc rate limit. (5) Private resource không được phép truy cập có thể trả 404. (6) PAT thường có expiry/revoke; GitHub App installation token ngắn hạn được tạo lại từ App credential nếu integration đúng. (7) Replica cũ có thể tiếp tục dùng secret cũ và gây lỗi chập chờn. (8) Quyền đọc repository metadata/content và quyền liệt kê organization/repository đúng phạm vi. (9) Repository hoặc descriptor không được tìm thấy. (10) Kiểm tra response body, remaining/reset và Retry-After. (11) Provider schedule để phát hiện repository/location; refresh để xử lý lại location/entity đã biết. (12) Có thể mất source/reference và không giải quyết nguyên nhân. (13) Secret version mới được nạp, provider thành công, entity metadata/relations khớp commit. (14) Token, private key, Authorization header, secret value và PII không cần thiết.

---

**Nguyên tắc vận hành:** xử lý theo đúng lớp gây lỗi: credential/SCM access, discovery provider, Catalog Location hay entity processing. Xoay credential bằng secret manager và xác minh tất cả backend replica; khôi phục provider trước khi refresh nguồn đã biết; chỉ đóng sự cố khi entity, owner/System relation và metadata đều khớp với repository source.
