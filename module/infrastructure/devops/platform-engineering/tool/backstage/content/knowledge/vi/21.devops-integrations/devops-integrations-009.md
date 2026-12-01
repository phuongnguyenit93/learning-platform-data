# Xác định quyền sở hữu, độ mới dữ liệu và hành vi khi tích hợp bị lỗi

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tích hợp DevOps  
> **Mục tiêu:** Thiết kế tích hợp SCM, HR/Identity, CI/CD, cloud và observability sao cho mỗi dữ liệu có nguồn có thẩm quyền, owner chịu trách nhiệm, độ mới có thể đo lường và hành vi lỗi có thể dự đoán. Bài học tập trung vào Backstage integrations, Catalog entity providers, đồng bộ dữ liệu và cách giữ Catalog đáng tin cậy khi hệ thống ngoài bị gián đoạn.

## 1. Tích hợp DevOps phải trả lời được ba câu hỏi

Một developer portal chỉ hữu ích khi thông tin trên đó đủ tin cậy để ra quyết định. Khi tích hợp GitHub, GitLab, Azure DevOps, LDAP/Entra ID, Kubernetes, cloud hoặc hệ thống CI/CD, cần xác định rõ:

1. **Ai sở hữu dữ liệu?** Hệ thống nào là nguồn có thẩm quyền cho từng trường; nhóm nào chịu trách nhiệm khi dữ liệu sai?
2. **Dữ liệu mới đến mức nào?** Lần đồng bộ thành công gần nhất là khi nào; độ trễ tối đa chấp nhận được là bao nhiêu?
3. **Điều gì xảy ra khi tích hợp lỗi?** Portal giữ dữ liệu gần nhất, đánh dấu stale, bỏ qua bản ghi lỗi, thử lại hay xóa entity?

Nếu không trả lời được ba câu hỏi này, Catalog dễ rơi vào hai trạng thái: hiển thị thông tin cũ như thể vẫn đúng, hoặc xóa hàng loạt dữ liệu khi một API upstream tạm thời không truy cập được.

Trong DEVOPS_BACKSTAGE, mục tiêu là xây dựng một quy trình tích hợp có owner rõ ràng, có thể quan sát và phục hồi an toàn. Backstage cung cấp integrations, entity providers, processors và Catalog API; tổ chức cần xác định policy dữ liệu và vận hành xung quanh các cơ chế đó.

## 2. Phân biệt SCM integration, authentication và Catalog provider

Ba khái niệm thường bị nhầm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| SCM integration | Giúp backend đọc hoặc publish dữ liệu trên host SCM | GitHub, GitLab, Bitbucket |
| Authentication provider | Đăng nhập người dùng vào Backstage | GitHub OAuth, Microsoft, Okta |
| Catalog entity provider | Đồng bộ entity từ hệ thống ngoài vào Software Catalog | GitHub discovery, LDAP provider, custom provider |

Khai báo `integrations.github` giúp các tính năng dùng chung như URL reader hoặc plugin SCM hiểu cách truy cập GitHub. Chỉ thêm integration không có nghĩa Backstage tự động quét mọi repository và nhập tất cả vào Catalog. Muốn khám phá repository, cần đăng ký location, bật discovery processor hoặc cài entity provider phù hợp.

Authentication provider phục vụ phiên đăng nhập của người dùng. Credential của integration thường được backend dùng để đọc/publish tài nguyên. Hai luồng này có quyền, vòng đời và chủ thể khác nhau; không dùng token đăng nhập của người dùng làm credential dùng chung cho mọi tác vụ backend.

Ví dụ khai báo GitHub integration ở root `app-config.yaml`:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
    - host: ghe.example.net
      apiBaseUrl: https://ghe.example.net/api/v3
      rawBaseUrl: https://ghe.example.net/raw
      token: ${GHE_TOKEN}
~~~

Token được lấy từ environment hoặc secret manager. Với GitHub Enterprise, host trong URL phải khớp cấu hình integration; API base URL và raw base URL phải trỏ đúng instance. Integrations được cấu hình ở root vì nhiều plugin cùng sử dụng chúng.

## 3. Chọn nguồn có thẩm quyền cho từng loại dữ liệu

Không có một hệ thống duy nhất nên sở hữu mọi trường trong Catalog. Hãy lập ma trận nguồn dữ liệu trước khi viết provider.

| Dữ liệu | Nguồn có thẩm quyền thường gặp | Cách thể hiện trong Backstage | Owner vận hành |
| --- | --- | --- | --- |
| Mục đích, lifecycle và team owner của service | `catalog-info.yaml` trong Git | Component metadata và spec | Nhóm phát triển service |
| Repository, branch và SCM host | GitHub/GitLab/Azure DevOps | Source location, annotations và links | SCM/platform team |
| User, Group và membership | HR/IdP như Entra ID, LDAP hoặc Okta | User, Group và quan hệ memberOf | Identity team |
| Hạ tầng cloud và resource inventory | Cloud provider/API quản lý hạ tầng | Resource entities và links | Cloud/platform team |
| Trạng thái build, deployment và runtime | CI/CD, Kubernetes, observability | Plugin cards, annotations hoặc dữ liệu tích hợp riêng | Nhóm sở hữu workload |
| Tài liệu kỹ thuật | Markdown và `mkdocs.yml` trong Git | TechDocs entity và annotation | Nhóm phát triển service |

Một trường chỉ nên có một nguồn có thẩm quyền. Ví dụ, nếu `spec.owner` được quản lý trong `catalog-info.yaml`, provider đồng bộ từ SCM không nên ghi đè trường đó bằng suy đoán từ tên repository. Nếu User/Group đến từ HR, repository không nên tự tạo bản sao User có cùng entity reference.

Có thể kết hợp nhiều nguồn ở cấp entity, nhưng phải quy định trường nào do nguồn nào quản lý. Khi một nguồn chỉ bổ sung thông tin, hãy dùng annotation có namespace của tổ chức, `metadata.links` hoặc một plugin hiển thị dữ liệu ngoài thay vì chiếm quyền sở hữu toàn bộ entity.

## 4. Phân biệt owner trong Catalog với credential của tích hợp

Trong entity descriptor, `spec.owner` biểu thị một entity chịu trách nhiệm cuối cùng về phần mềm. Thường đó là Group của nhóm phát triển:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý giao dịch thanh toán
  annotations:
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/commerce
~~~

`spec.owner` trả lời “ai chịu trách nhiệm về service này?”. Nó không phải GitHub token, không phải tài khoản chạy provider và không tự cấp quyền truy cập runtime. Backstage không khuyến nghị dùng owner field như cơ chế authorization cho hệ thống runtime.

Credential của provider trả lời câu hỏi khác: “backend được phép đọc dữ liệu nào từ GitHub/HR/cloud?”. Hãy tạo identity riêng cho backend integration, giới hạn scope và quyền theo nhu cầu thực tế. Không gán một token quản trị toàn tổ chức chỉ để đọc `catalog-info.yaml`.

Owner phải tham chiếu tới User hoặc Group có trong Catalog. Vì vậy, thứ tự đồng bộ User/Group và Component cần được thiết kế để quan hệ owner có thể được phân giải. Khi một nhóm đổi tên hoặc sáp nhập, cập nhật mapping và các entity reference theo một quy trình có kiểm soát.

## 5. Quản lý credential và phạm vi quyền

Với GitHub, token dùng để đọc software components và dữ liệu tổ chức cần các scope phù hợp với chức năng đang bật. Tài liệu GitHub integration nêu `repo` cho việc đọc component trong repository; dữ liệu tổ chức có thể cần thêm các quyền đọc organization/user. Nếu cần publish template, quyền ghi workflow có thể cần thiết. Không cấp các scope publish cho một credential chỉ dùng để đọc Catalog.

Với tổ chức lớn hoặc nhiều repository, GitHub App thường có mô hình authorization rõ hơn và rate limit cao hơn so với một Personal Access Token dùng chung. Có thể giới hạn installation theo organization hoặc repository. Kiểm tra GitHub App permissions, installation và token rotation theo tài liệu của phiên bản đang sử dụng.

Các nguyên tắc vận hành:

- Dùng credential read-only cho collator chỉ đọc.
- Tách credential đọc Catalog khỏi credential publish Software Template.
- Không commit token, private key hoặc client secret vào Git.
- Lưu secret trong secret manager hoặc environment được quản lý.
- Theo dõi expiry, rotation và người chịu trách nhiệm.
- Không ghi token, authorization header hoặc payload nhạy cảm vào log.
- Giới hạn host được phép truy cập và TLS certificate theo chính sách tổ chức.
- Khi token bị thu hồi, xác định các provider và plugin cùng dùng credential đó trước khi thay đổi.

Nếu cấu hình integration thay đổi, backend có thể cần restart hoặc reload theo cách cấu hình của ứng dụng. Sau khi thay secret, xác minh một thao tác đọc thực tế thay vì chỉ kiểm tra backend đã khởi động.

## 6. Hiểu vòng đời dữ liệu từ nguồn tới Catalog

Catalog nhận dữ liệu qua ba giai đoạn:

~~~mermaid
flowchart LR
  Source["Nguồn có thẩm quyền<br/>Git / HR / Cloud"]
  Provider["Entity provider<br/>ingestion"]
  Raw["Entity chưa xử lý"]
  Process["Policy + processors<br/>validate / enrich"]
  Stitch["Stitching<br/>relations + metadata"]
  Catalog["Catalog API<br/>entity cuối cùng"]
  UI["Backstage UI / plugins"]

  Source --> Provider --> Raw --> Process --> Stitch --> Catalog --> UI
~~~

- **Ingestion:** entity provider đọc nguồn ngoài và gửi entity chưa xử lý vào Catalog.
- **Processing:** policies và processors kiểm tra, làm giàu, tạo quan hệ hoặc phát hiện lỗi.
- **Stitching:** Catalog hợp nhất kết quả processing, errors và relations thành entity cuối cùng mà API trả về.

Entity chưa xuất hiện trên Catalog API ngay khi provider vừa đọc xong. Nó phải đi qua processing và stitching. Vì vậy, độ trễ hiển thị bao gồm thời gian gọi nguồn, lịch provider, processing backlog và stitching.

Nếu processor phát hiện lỗi, Catalog có thể giữ lại phiên bản cuối cùng đã xử lý thành công thay vì thay thế nó bằng bản lỗi. Entity vẫn có thể hiển thị trạng thái lỗi để operator điều tra. Đây là hành vi khác với provider chủ động xóa entity bằng mutation.

## 7. Chọn đúng cơ chế tích hợp: provider hay processor?

| Cơ chế | Dùng khi nào | Ví dụ |
| --- | --- | --- |
| Entity provider | Nguồn ngoài là nơi phát sinh entity; cần đồng bộ theo lịch hoặc event | HR API tạo User/Group; cloud inventory tạo Resource |
| Processor | Entity đã vào Catalog và cần validate, enrich hoặc tạo relation | Đọc custom location, kiểm tra metadata, bổ sung quan hệ |
| Incremental entity provider | Nguồn rất lớn, cần phân trang và đồng bộ theo nhiều đợt | Hàng trăm nghìn resource từ cloud inventory |
| Static location | Danh sách descriptor nhỏ và do operator cấu hình | Một số location nền tảng trong app-config.yaml |

Entity provider phù hợp nhất khi một hệ thống ngoài là nguồn dữ liệu có thẩm quyền. Provider có thể chạy theo lịch hoặc nhận webhook và kiểm soát chính xác tập entity mà nó sở hữu.

Processor chạy trong Catalog processing loop. Không nên đặt một lời gọi API chậm tới HR/SCM cho từng entity ở mỗi lượt processing nếu có thể đồng bộ qua provider. Việc đó làm chậm toàn bộ vòng xử lý và có thể tạo nhiều request nhỏ tới hệ thống ngoài.

Với nguồn lớn, incremental provider hỗ trợ đọc theo page/burst và back-off, tránh tải toàn bộ dataset vào bộ nhớ. Chọn cơ chế dựa trên kích thước nguồn, tần suất thay đổi và khả năng cung cấp event.

## 8. Xác định độ mới dữ liệu bằng các mốc thời gian riêng

Không nên dùng một timestamp duy nhất để diễn giải mọi loại freshness. Phân biệt:

| Mốc | Ý nghĩa |
| --- | --- |
| `sourceUpdatedAt` | Thời điểm bản ghi thay đổi ở hệ thống nguồn |
| `lastFetchStartedAt` | Thời điểm provider bắt đầu lần đọc |
| `lastSuccessfulSyncAt` | Thời điểm provider hoàn tất đồng bộ thành công |
| `lastProcessedAt` | Thời điểm entity đi qua processing; có thể theo dõi bằng telemetry riêng |
| `publishedAt` | Thời điểm artifact như TechDocs được build/publish |

Ví dụ Git repository có thể không thay đổi trong nhiều ngày. Điều đó không có nghĩa integration đã stale nếu lần đồng bộ mới nhất vừa thành công. Ngược lại, provider có thể chạy mỗi 10 phút nhưng liên tục lỗi; lịch chạy đều không chứng minh dữ liệu mới.

Backstage không định nghĩa một field freshness chung tự động áp dụng cho mọi external provider. Tổ chức nên đo `lastSuccessfulSyncAt`, tuổi dữ liệu nguồn, thời gian xử lý và số lần lỗi bằng metrics/log/dashboard. Có thể bổ sung annotation tùy chỉnh nếu cần hiển thị thông tin nguồn trên entity, nhưng không nên ghi lại toàn bộ entity ở mỗi lần chạy chỉ để cập nhật timestamp, vì điều đó tạo churn không cần thiết.

## 9. Thiết kế freshness SLO và lịch đồng bộ

Độ mới cần gắn với mức độ quan trọng của dữ liệu. Ví dụ sau chỉ là mục tiêu minh họa, không phải mặc định của Backstage:

| Loại dữ liệu | Freshness SLO mẫu | Cơ chế |
| --- | --- | --- |
| Repository/component metadata | Thành công trong vòng 60 phút | Scheduled SCM provider/discovery |
| User và Group từ IdP | Thành công trong vòng 2 giờ | Scheduled provider hoặc event + reconciliation |
| Cloud inventory | Thành công trong vòng 30 phút | Provider có pagination |
| Deployment status | 5 phút hoặc nhanh hơn | Runtime plugin, webhook hoặc polling ngắn |
| TechDocs | Sau mỗi lần merge docs thành công | CI build và publish |

Ví dụ cấu hình lịch cho custom entity provider:

~~~yaml
catalog:
  providers:
    githubInventory:
      production:
        organization: acme
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
~~~

Cấu hình cụ thể phụ thuộc schema của provider. Scaffold provider Backstage hiện tạo lịch mặc định 30 phút với timeout 3 phút nếu không chỉ định schedule; provider có thể định nghĩa lịch riêng. Lịch provider độc lập với `catalog.processingInterval`.

Ví dụ cấu hình processing loop:

~~~yaml
catalog:
  processingInterval: { minutes: 10 }
~~~

`processingInterval` là khoảng tối thiểu gợi ý để Catalog quay lại xử lý entity; thời gian thực tế có thể dài hơn khi Catalog quá tải. Đặt quá thấp có thể làm cạn rate limit của SCM hoặc nguồn ngoài. Hãy đo tải thực tế rồi điều chỉnh provider frequency, processing interval và timeout như các thông số riêng.

## 10. Duy trì identity ổn định cho entity provider

Mỗi provider cần một tên ổn định và duy nhất qua các lần restart. Catalog dùng tên này để xác định tập entity mà provider sở hữu.

Ví dụ, hai provider đọc hai GitHub organization khác nhau nên có identity riêng:

~~~text
github-provider:acme
github-provider:platform
hr-provider:production
cloud-provider:aws-production
~~~

Không tạo provider ID ngẫu nhiên mỗi lần khởi động. Nếu ID thay đổi, Catalog có thể coi đó là một provider khác và không quản lý đúng tập entity đã nhập trước đó.

Trong implementation của `EntityProvider`, phương thức `getProviderName()` phải trả về ID ổn định và duy nhất, ví dụ `github-provider:acme`. Nếu provider có nhiều instance, mỗi instance cần ID riêng theo host/organization hoặc môi trường.

Với entity provider tùy chỉnh, mỗi entity cần có hai annotation quản lý nguồn:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

Có thể dùng các constant `ANNOTATION_LOCATION` và `ANNOTATION_ORIGIN_LOCATION` từ `@backstage/catalog-model` để tránh gõ sai key. Giá trị annotation nên chỉ ra nguồn có thể truy vết, không chứa token hoặc secret.

## 11. Chọn full mutation hay delta mutation

Entity provider có hai kiểu mutation:

| Kiểu | Hành vi | Phù hợp |
| --- | --- | --- |
| `full` | Thay toàn bộ tập entity trong bucket của provider bằng snapshot mới | Nguồn hỗ trợ đọc toàn bộ danh sách đáng tin cậy |
| `delta` | Thêm/cập nhật và xóa từng entity cụ thể | Webhook/event hoặc nguồn phát ra thay đổi riêng lẻ |

Ví dụ full mutation sau khi đọc thành công toàn bộ snapshot:

~~~typescript
await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
});
~~~

Ví dụ delta mutation:

~~~typescript
await connection.applyMutation({
  type: 'delta',
  added: newEntities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
  removed: removedEntities.map(entity => ({
    entity,
    locationKey: 'github-provider:acme',
  })),
});
~~~

`full` mutation thay toàn bộ bucket của provider. Nếu lần đọc nguồn thất bại nhưng code vẫn gửi `entities: []`, Catalog sẽ hiểu đó là snapshot rỗng hợp lệ và xóa các entity provider đang quản lý. Đây là lỗi vận hành nghiêm trọng.

Chỉ gửi full mutation sau khi toàn bộ trang dữ liệu đã được tải, parse và validate thành công. Với delta mutation, chỉ gửi event đã xác thực và đã xác định đúng entity. Cả hai kiểu đều cần `locationKey` ổn định để tránh provider này chiếm entity do provider khác sở hữu.

## 12. Không nhầm lỗi nguồn với thao tác xóa dữ liệu

Một provider có thể phát hiện entity đã bị xóa khỏi hệ thống nguồn. Tuy nhiên, cần phân biệt ba tình huống:

1. **Nguồn xác nhận xóa:** record không còn tồn tại sau một lần đọc hoàn chỉnh, thành công và có thẩm quyền. Có thể phát delta remove hoặc để full snapshot loại entity.
2. **Nguồn tạm thời không truy cập được:** timeout, DNS, TLS, 5xx hoặc rate limit. Không xóa entity.
3. **Credential mất quyền:** 401/403 hoặc repository không còn nhìn thấy được. Không mặc định rằng toàn bộ repository/entity đã bị xóa.

Một số SCM trả 404 cho tài nguyên private mà token không được phép đọc. Vì vậy, 404 không phải lúc nào cũng chứng minh record đã bị xóa. Kiểm tra quyền, host và audit log trước khi phát mutation remove.

Nếu nguồn trả snapshot rỗng bất thường, so sánh với số lượng entity kỳ vọng và ngưỡng biến động. Có thể từ chối snapshot nếu số record giảm đột ngột, gửi cảnh báo và giữ nguyên lần đồng bộ thành công gần nhất.

## 13. Xử lý lỗi theo loại và mức độ phục hồi

| Lỗi | Nguyên nhân thường gặp | Hành vi đề xuất |
| --- | --- | --- |
| 400 / dữ liệu đầu vào sai | URL, query hoặc payload không đúng | Dừng xử lý bản ghi lỗi; log context đã làm sạch; không retry vô hạn |
| 401 Unauthorized | Token hết hạn, sai secret hoặc sai credential chain | Kiểm tra secret/rotation; xác minh lại bằng một request đọc |
| 403 Forbidden | Thiếu scope, quyền repository hoặc installation chưa được cấp | Sửa permission; không retry liên tục khi quyền không đổi |
| 404 Not Found | Sai host/path, repository chuyển chỗ, hoặc tài nguyên private bị ẩn | Xác minh source và quyền trước khi coi là xóa |
| 409 Conflict | Trùng entity reference hoặc xung đột ownership | Kiểm tra provider ID, entity ref và locationKey |
| 429 Too Many Requests | Rate limit hoặc quá nhiều request đồng thời | Tôn trọng Retry-After/reset header, giảm concurrency và dùng back-off |
| 5xx | Upstream tạm lỗi | Retry có giới hạn với exponential back-off và jitter |
| Timeout / DNS / TLS | Mạng, certificate hoặc upstream chậm | Kiểm tra connectivity, timeout và circuit breaker |
| Schema/parse error | Source thay đổi format hoặc metadata không hợp lệ | Cách ly bản ghi lỗi, phát cảnh báo; không publish snapshot thiếu dữ liệu |
| Catalog processing error | Entity không hợp lệ, owner/reference không resolve hoặc processor lỗi | Kiểm tra entity status và Catalog error event |

Không retry cùng một lỗi vô thời hạn. Authentication/permission error cần người vận hành sửa cấu hình; transient error cần retry có giới hạn; schema error cần sửa mapping hoặc dữ liệu nguồn.

## 14. Retry, back-off và bảo vệ upstream

Một provider ổn định cần giới hạn số lần retry, thời gian chờ và concurrency. Quy tắc gợi ý:

- Với 429, tôn trọng Retry-After hoặc rate-limit reset header của upstream.
- Với 5xx và lỗi mạng tạm thời, dùng exponential back-off kèm jitter.
- Đặt timeout cho từng request và timeout tổng của một lượt đồng bộ.
- Giới hạn số request đồng thời và page size.
- Cache metadata ít thay đổi nếu upstream cho phép.
- Dùng circuit breaker khi upstream lỗi liên tục để tránh tạo thêm tải.
- Khi circuit breaker mở, giữ dữ liệu gần nhất và phát cảnh báo stale.
- Chỉ đánh dấu sync thành công sau khi toàn bộ snapshot đã được validate và mutation hoàn tất.

Ví dụ hàm đọc trang có retry giới hạn:

~~~typescript
async function fetchPageWithRetry(url: string): Promise<Response> {
  const maxAttempts = 4;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    const response = await fetch(url);

    if (response.ok) {
      return response;
    }

    const retryable =
      response.status === 429 || response.status >= 500;

    if (!retryable || attempt === maxAttempts) {
      throw new Error('Upstream request failed: ' + response.status);
    }

    const retryAfter = Number(response.headers.get('retry-after'));
    const exponentialDelay = Math.min(1000 * 2 ** (attempt - 1), 30000);
    const delayMs =
      Number.isFinite(retryAfter) && retryAfter > 0
        ? retryAfter * 1000
        : exponentialDelay;

    await new Promise(resolve => setTimeout(resolve, delayMs));
  }

  throw new Error('Unreachable retry state');
}
~~~

Đây là ví dụ rút gọn. Production cần thêm jitter, abort signal, logging, giới hạn tổng thời gian và xử lý header reset riêng của provider. Không retry 401/403 như lỗi mạng thông thường.

## 15. Giữ last-known-good snapshot khi provider thất bại

Một lần đồng bộ thất bại không nên làm mất dữ liệu tốt trước đó. Pattern an toàn là đọc và validate snapshot trước, sau đó mới áp dụng mutation.

~~~typescript
async function refreshProvider(
  connection: EntityProviderConnection,
  logger: LoggerService,
) {
  try {
    const rawRecords = await fetchAllPages();
    const entities = rawRecords.map(mapAndValidateRecord);

    if (rawRecords.length === 0 && !await confirmSourceIsReallyEmpty()) {
      throw new Error('Unexpected empty snapshot; refusing replacement');
    }

    await connection.applyMutation({
      type: 'full',
      entities: entities.map(entity => ({
        entity,
        locationKey: 'github-provider:acme',
      })),
    });

    logger.info('Provider sync completed', {
      entityCount: entities.length,
    });
  } catch (error) {
    logger.error('Provider sync failed; keeping previous snapshot', error);
    throw error;
  }
}
~~~

Đoạn code minh họa ý tưởng. `fetchAllPages`, `mapAndValidateRecord` và `confirmSourceIsReallyEmpty` là logic của provider; `LoggerService` được inject từ backend services. Nếu fetch hoặc validate thất bại, không gọi `applyMutation`, do đó bucket của provider giữ snapshot trước đó.

Với nguồn lớn, có thể validate từng page nhưng chỉ commit snapshot sau khi toàn bộ page và checkpoint được xác nhận. Nếu cần cập nhật từng event, dùng delta mutation và đảm bảo event được xác thực, deduplicate và xử lý theo thứ tự phù hợp.

Không bỏ qua mọi bản ghi lỗi rồi gửi full snapshot thiếu một phần. Điều đó có thể làm Catalog xóa những entity hợp lệ mà provider tạm thời không đọc được. Nếu muốn cho phép partial success, phải có chính sách rõ ràng để giữ nguyên entity lỗi và chỉ xóa khi có bằng chứng xóa từ nguồn.

## 16. Xử lý thay đổi owner, provider và orphan entity

Khi owner rời tổ chức, nhóm đổi tên hoặc provider bị gỡ, cần có quy trình chuyển giao:

- Cập nhật Group/User từ nguồn Identity có thẩm quyền.
- Chuyển `spec.owner` của các entity liên quan sang Group mới.
- Kiểm tra entity reference và quan hệ membership.
- Xác nhận component không còn tham chiếu Group đã bị xóa.
- Ghi nhận nhóm chịu trách nhiệm mới và thời điểm thay đổi.

Provider có thể xóa entity mà nó quản lý khi nhận mutation remove. Khi một provider bị gỡ khỏi cấu hình, Catalog mặc định có thể tự xóa các entity do provider đó quản lý (`orphanProviderStrategy`). Nếu muốn giữ entity trong thời gian chuyển đổi, có thể cấu hình `catalog.orphanProviderStrategy: keep`, nhưng cần có kế hoạch dọn dẹp và xác định nguồn tiếp quản.

Một entity bị orphan do nguồn cha không còn phát hiện hoặc không còn tham chiếu có hành vi riêng. Catalog có thể gắn annotation `backstage.io/orphan: 'true'` và áp dụng `orphanStrategy`. Đừng xóa entity thủ công khi nguồn có thẩm quyền vẫn đang quản lý nó; entity có thể xuất hiện lại ở lượt đồng bộ tiếp theo.

## 17. Quan sát freshness và lỗi tích hợp

Không chỉ xem log từng lần chạy. Hãy xây dashboard theo từng provider và từng nguồn:

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| `provider_sync_last_success_timestamp` | Lần đồng bộ thành công gần nhất |
| `provider_sync_duration_seconds` | Thời gian xử lý một lượt |
| `provider_sync_failures_total` | Tổng số lượt thất bại |
| `provider_records_seen` | Số record đọc được từ nguồn |
| `provider_records_upserted` | Số entity được thêm/cập nhật |
| `provider_records_removed` | Số entity bị xóa |
| `provider_source_age_seconds` | Tuổi của dữ liệu nguồn |
| `provider_rate_limit_remaining` | Dung lượng rate limit còn lại nếu upstream cung cấp |

Đây là tên metric minh họa do tổ chức tự instrument, không phải tất cả đều được Backstage tạo sẵn.

Nên có cảnh báo khi:

- Không có lần sync thành công trong nhiều chu kỳ liên tiếp.
- Tuổi dữ liệu vượt freshness SLO.
- Tỷ lệ lỗi 401/403/429 tăng.
- Số entity bị xóa tăng đột biến.
- Snapshot rỗng hoặc giảm bất thường.
- Provider timeout hoặc processing backlog tăng kéo dài.
- Owner Group không resolve được hoặc có nhiều entity orphan.

Log cần có provider ID, task/run ID, host nguồn, entity ref, HTTP status, retry count và thời gian xử lý. Mask token, header xác thực, private key, payload chứa PII và URL có query secret.

Catalog errors có thể được phát qua Events backend. Operator có thể subscribe để ghi log, tạo alert hoặc ticket. Module `@backstage/plugin-catalog-backend-module-logs` cũng có thể ghi Catalog errors ở mức warn. Chọn cách quan sát phù hợp với phiên bản Backstage và hệ thống monitoring của tổ chức.

## 18. Bài thực hành: đồng bộ GitHub organization mà không xóa nhầm Catalog

### Tình huống

Platform team cần đồng bộ các repository của organization `acme` vào Catalog. Mỗi repository có `catalog-info.yaml`. Nếu GitHub API bị rate limit hoặc token hết hạn, Catalog phải giữ dữ liệu đã đồng bộ thành công trước đó.

### Bước 1 — Khai báo GitHub integration

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Đưa token vào secret manager hoặc environment. Chỉ cấp quyền đọc repository và organization data cần thiết. Nếu có nhiều repository hoặc yêu cầu rate limit cao, đánh giá GitHub App.

### Bước 2 — Chọn cơ chế khám phá

- Dùng GitHub discovery processor/provider nếu nhu cầu là tìm `catalog-info.yaml` trong organization.
- Dùng custom entity provider nếu cần đồng bộ từ API riêng, mapping metadata hoặc kiểm soát lịch và deletion.
- Không viết processor gọi GitHub API cho từng entity nếu có thể fetch theo provider.

### Bước 3 — Định nghĩa ownership

- Repository descriptor là nguồn có thẩm quyền cho Component metadata và `spec.owner`.
- HR/IdP là nguồn có thẩm quyền cho User/Group.
- GitHub integration chỉ cung cấp quyền đọc SCM.
- Provider ID ổn định, ví dụ `github-provider:acme`.
- Không để provider khác tạo Component cùng entity reference nếu chưa có quy tắc ownership rõ ràng.

### Bước 4 — Cấu hình lịch và freshness SLO

~~~yaml
catalog:
  providers:
    githubInventory:
      production:
        organization: acme
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 5 }
~~~

Đây là ví dụ cho custom provider có schema tương ứng. Nếu dùng provider có cấu hình riêng, theo schema của package đó.

### Bước 5 — Xử lý snapshot

- Fetch tất cả page.
- Kiểm tra HTTP status và rate limit.
- Validate repository metadata và descriptor.
- Không áp dụng full mutation nếu request thất bại hoặc snapshot chưa hoàn chỉnh.
- Nếu snapshot rỗng, xác minh organization thực sự không còn repository trước khi thay bucket.
- Log số entity thêm, cập nhật và xóa.

### Bước 6 — Kiểm thử lỗi

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| GitHub API trả 200 và đủ page | Catalog được cập nhật |
| GitHub API trả 401 | Sync thất bại, dữ liệu cũ còn |
| Token không có quyền organization | Báo 403, không xóa entity |
| GitHub trả 429 | Back-off theo header và thử lại có giới hạn |
| GitHub trả 503 | Retry có giới hạn, giữ snapshot cũ nếu hết retry |
| Một descriptor sai schema | Báo lỗi; không publish snapshot thiếu dữ liệu |
| Repository được xác nhận xóa | Entity được remove theo policy đã định |
| API trả danh sách rỗng bất thường | Không áp dụng full mutation cho tới khi xác minh |
| Owner Group không tồn tại | Entity có processing error; sửa mapping/Group |
| Provider bị gỡ khỏi backend | Kiểm tra orphanProviderStrategy trước khi triển khai |

### Tiêu chí hoàn thành

- Nguồn có thẩm quyền của từng field được ghi lại.
- Component owner tham chiếu Group tồn tại.
- Credential chỉ có quyền đọc cần thiết.
- Provider ID và locationKey ổn định.
- Freshness SLO và lịch sync được xác định.
- Snapshot chỉ được commit sau khi fetch/validation thành công.
- Lỗi 401/403/429/5xx không gây xóa dữ liệu cũ.
- Việc xóa entity có bằng chứng và được ghi log.
- Dashboard thể hiện last successful sync và tuổi dữ liệu.
- Owner team nhận được cảnh báo khi dữ liệu stale hoặc provider lỗi kéo dài.

## 19. Checklist vận hành tích hợp DevOps

- [ ] Mỗi loại dữ liệu có một nguồn có thẩm quyền.
- [ ] Mỗi entity có owner chịu trách nhiệm và Group tồn tại trong Catalog.
- [ ] Phân biệt `spec.owner` với credential và runtime authorization.
- [ ] Phân biệt SCM integration, authentication provider và Catalog entity provider.
- [ ] Credential được lưu trong secret manager/environment, không commit vào Git.
- [ ] Scope và repository/organization access được giới hạn.
- [ ] Provider ID và `locationKey` ổn định, duy nhất.
- [ ] Entity provider có lịch, timeout và concurrency phù hợp.
- [ ] `catalog.processingInterval` được xem xét riêng với provider schedule.
- [ ] Đo `lastSuccessfulSyncAt`, source age và processing delay.
- [ ] Có freshness SLO theo mức độ quan trọng của dữ liệu.
- [ ] Full mutation chỉ chạy sau khi snapshot đầy đủ và hợp lệ.
- [ ] Không gửi full mutation rỗng khi upstream request thất bại.
- [ ] Delta event được xác thực, deduplicate và xử lý đúng thứ tự.
- [ ] 401/403 được xử lý như lỗi credential/permission, không retry vô hạn.
- [ ] 429 tôn trọng rate-limit header và back-off.
- [ ] 5xx/network timeout có retry giới hạn và jitter.
- [ ] Snapshot giảm bất thường hoặc rỗng phải qua kiểm tra trước khi xóa.
- [ ] Processing errors và provider errors được quan sát riêng.
- [ ] Có cảnh báo cho stale data, provider failure và orphan entity.
- [ ] Thay owner/provider có quy trình chuyển giao và cleanup.
- [ ] Log không chứa token, private key hoặc dữ liệu cá nhân không cần thiết.

## Tài liệu tham khảo

- [Backstage — Integrations](https://backstage.io/docs/integrations/): cấu hình provider ngoài ở root app-config.yaml.
- [Backstage — GitHub Locations](https://backstage.io/docs/integrations/github/locations/): GitHub host, token, GitHub Enterprise và scope.
- [Backstage — GitLab Locations](https://backstage.io/docs/integrations/gitlab/locations/): GitLab SaaS và self-hosted configuration.
- [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/): lựa chọn entity provider, processor và incremental provider.
- [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/): provider identity, schedule, full/delta mutation và locationKey.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, errors và orphaning.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): processing interval, provider options, orphan strategies và Catalog error events.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): metadata, owner, lifecycle, annotations và entity references.
- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/): phân loại lỗi dùng chung trong Backstage.

> **Lưu ý phiên bản:** Cấu hình provider và package integration phụ thuộc phiên bản Backstage và loại provider được cài. Các ví dụ catalog.providers minh họa custom entity provider theo scaffold hiện hành; hãy đối chiếu schema config.d.ts của module thực tế. Các metric freshness trong bài là quy ước quan sát do tổ chức triển khai.
