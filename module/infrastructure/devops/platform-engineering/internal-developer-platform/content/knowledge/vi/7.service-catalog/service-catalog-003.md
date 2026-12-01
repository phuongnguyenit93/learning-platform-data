# Lưu thông tin chủ sở hữu, kho mã, tài liệu và môi trường triển khai

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao một **software catalog** cần liên kết bốn nhóm thông tin: **chủ sở hữu (owner)**, **kho mã nguồn (repository)**, **tài liệu (documentation)** và **môi trường triển khai (deployment environment)**.
2. Thiết kế mô hình metadata, định danh và quan hệ giúp developer tìm được đúng người, đúng mã nguồn, đúng hướng dẫn và trạng thái triển khai liên quan.
3. Phân biệt dữ liệu **khai báo**, dữ liệu **được đồng bộ** và trạng thái **quan sát tại runtime**; chọn nguồn chuẩn phù hợp cho từng trường.
4. Minh họa một bản ghi service theo mô hình Backstage, đồng thời hiểu giới hạn của các trường và cấu trúc không có sẵn trong schema mặc định.
5. Xây quy trình duy trì, kiểm tra tính chính xác, phân quyền và đo chất lượng metadata trong **Internal Developer Platform (IDP)**.

## 1. Tại sao bốn nhóm thông tin này cần ở cùng một chỗ?

Hãy hình dung một lập trình viên mới được giao sửa lỗi ở dịch vụ **checkout-api**. Tên dịch vụ có thể tìm thấy trong Git, nhưng những câu hỏi thiết thực vẫn chưa được giải quyết:

- **Ai phụ trách?** Nhóm nào chịu trách nhiệm kỹ thuật, ai trực xử lý sự cố, liên hệ ở đâu?
- **Mã nằm ở đâu?** Repository nào là nguồn chuẩn? Dịch vụ nằm trong monorepo hay một repo riêng? Pipeline nào xây dựng phiên bản đang chạy?
- **Đọc gì trước?** Tài liệu kiến trúc, hợp đồng API, hướng dẫn phát triển, runbook và cách khôi phục sự cố ở đâu?
- **Đang chạy ở đâu?** Có những môi trường nào, phiên bản nào được triển khai, môi trường nào đang lỗi hoặc lệch cấu hình?

Nếu phải tìm từng thông tin ở các hệ thống độc lập, thời gian hiểu dịch vụ sẽ tăng. Thông tin còn dễ mâu thuẫn: README chỉ tới team cũ, Kubernetes đang chạy image mới hơn thông tin trong wiki, còn dashboard lại dùng tên service khác.

Software catalog đóng vai trò **điểm tra cứu thông tin thống nhất**, kết nối định danh logic của service với các nguồn dữ liệu có thẩm quyền. Catalog không nhất thiết phải lưu một bản sao của mọi bản ghi Git, CI/CD hay Kubernetes. Nó cần giúp người dùng tìm đúng thực thể và điều hướng đến dữ liệu đáng tin, với nguồn gốc và độ mới rõ ràng.

Đây là một phần của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế IDP như **sản phẩm nội bộ** để developer tự tạo dịch vụ, cấp tài nguyên, triển khai theo **golden path**, tuân thủ **guardrail**, vận hành nền tảng và đo trải nghiệm. Khi mỗi service có owner, mã nguồn, tài liệu và môi trường được liên kết nhất quán, các hành trình self-service có đủ ngữ cảnh để hoạt động.

## 2. Khởi đầu bằng một định danh service ổn định

Trước khi lưu metadata, cần trả lời: **“Một bản ghi catalog đang đại diện cho cái gì?”** Một component logic không luôn tương đương một repository, một workload Kubernetes hoặc một môi trường triển khai.

Ví dụ:

- Repository **commerce-services** chứa hai ứng dụng độc lập là **checkout-api** và **pricing-worker**. Có thể cần **hai entity Component** cùng trỏ tới một repo, với đường dẫn mã khác nhau.
- **checkout-api** chạy ở **dev**, **staging** và **production**, mỗi nơi có nhiều replica. Thông thường đây vẫn là **một Component logic** với nhiều bản ghi triển khai.
- Sau khi chuyển repository sang một tổ chức Git mới, identity **component:default/checkout-api** có thể giữ nguyên nếu ranh giới và trách nhiệm của component không thay đổi.

Một mô hình dữ liệu khởi đầu:

| Trường / nhóm trường | Nội dung cần biểu diễn | Ví dụ minh họa |
|---|---|---|
| **Entity reference** | Định danh duy nhất, ổn định trong catalog | \`component:default/checkout-api\` |
| **Display name, description** | Tên dễ đọc, mục đích nghiệp vụ | “API xác nhận giỏ hàng và tạo đơn” |
| **Owner reference** | Nhóm chịu trách nhiệm chính | \`group:default/checkout-team\` |
| **System, lifecycle, type** | Bối cảnh và vòng đời | \`commerce\`, \`production\`, \`service\` |
| **Source repository** | URL repo và, khi cần, đường dẫn module | \`example-org/commerce-services\`, \`services/checkout\` |
| **Documentation links** | Trang tổng quan, API spec, runbook, ADR | URL đến tài liệu được quản lý |
| **Deployment references** | Liên kết tới ứng dụng, workload và môi trường | app ID \`checkout-api\` ở \`staging\`, \`production\` |
| **Provenance / freshness** | Nguồn, thời điểm đồng bộ, trạng thái xác minh | Git, CI/CD, Kubernetes, timestamps |

Nên có **canonical identity** cho service rồi liên kết các alias và tên kỹ thuật về identity đó. Không thay đổi identity chỉ vì tên release, image tag, cluster hoặc URL repository biến đổi.

~~~mermaid
flowchart LR
    C[Catalog component: checkout-api] -->|ownedBy| T[Group: checkout-team]
    C -->|sourceCode| G[Git: commerce-services / services/checkout]
    C -->|documentation| D[Docs / OpenAPI / Runbook]
    C -->|deployment| DEV[Dev deployment]
    C -->|deployment| STG[Staging deployment]
    C -->|deployment| PRD[Production deployment]
    PRD -->|observability| O[Logs / Metrics / Traces]
    PRD -->|delivery| P[CI/CD hoặc GitOps]
~~~

Các cạnh \`sourceCode\`, \`documentation\`, \`deployment\` trong sơ đồ diễn đạt **mối liên kết logic**. Chúng không mặc nhiên là các relation name có sẵn trong mọi phần mềm catalog; triển khai thực tế phải dùng schema và plugin được chọn.

## 3. Chủ sở hữu: ghi đúng trách nhiệm, duy trì được khi tổ chức thay đổi

### 3.1. Owner là ai?

**Owner** là đầu mối chịu trách nhiệm cho vòng đời, chất lượng thông tin và sự thay đổi của một component. Trong tổ chức nhiều nhóm, owner nên là **team hoặc group** có định danh trong hệ thống tổ chức, thay vì tên một cá nhân trong phần mô tả tự do.

Phân biệt các vai trò thường gặp:

| Vai trò | Trách nhiệm | Có thể trùng owner không? |
|---|---|---|
| **Service owner** | Định hướng kỹ thuật, duy trì service, xác nhận tài liệu và metadata | Là owner chính |
| **On-call / incident responder** | Tiếp nhận cảnh báo và khắc phục sự cố theo lịch | Có, nhưng có thể luân phiên hoặc thuê dịch vụ SRE |
| **Repository maintainer** | Review mã, merge và quản trị quyền repo | Có thể ở cùng team hoặc nhóm khác |
| **Platform team** | Vận hành IDP, template, metadata ingestion, pipeline nền tảng | Thường không phải owner của mọi service |
| **Business stakeholder** | Xác định ưu tiên và tác động nghiệp vụ | Thường không phải technical owner |
| **Security contact** | Tư vấn/duyệt các yêu cầu bảo mật cụ thể | Không thay thế trách nhiệm vận hành |

**Người commit gần nhất, người tạo repository hoặc người từng triển khai một lần không tự động là owner.** Thông tin quyền sở hữu nên được xác nhận thông qua quy trình của tổ chức.

### 3.2. Lưu owner dưới dạng tham chiếu có kiểm soát

Trong mô hình Backstage, một \`Component\` thường biểu diễn owner bằng trường \`spec.owner\` trỏ tới một \`Group\` hoặc \`User\`; ví dụ:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
~~~

Khi người dùng mở component, catalog phải giải quyết được tham chiếu \`group:default/checkout-team\` tới thực thể nhóm phù hợp. Thông tin của nhóm có thể đồng bộ từ identity provider hoặc hệ thống quản trị tổ chức: tên hiển thị, mô tả nhiệm vụ, liên kết tới kênh hỗ trợ và thành viên được phép công khai.

Không nên coi giá trị chuỗi trong YAML là bằng chứng rằng team đó đang nhận trách nhiệm. Quy trình xác minh ownership có thể yêu cầu:

1. Người yêu cầu chọn group từ danh mục được phép.
2. Hệ thống xác nhận group tồn tại và người yêu cầu có quyền đăng ký service dưới group đó.
3. Với việc chuyển owner hoặc nhận service cũ, nhóm nhận trách nhiệm xác nhận thay đổi.
4. Catalog lưu nguồn quyết định và ghi nhận thời điểm cập nhật, rồi theo dõi owner không còn tồn tại.

### 3.3. Một owner chính, nhiều quan hệ hỗ trợ

Một component có thể do nhiều nhóm cùng đóng góp; tuy nhiên cần có **một đầu mối trách nhiệm chính đủ rõ** cho hành trình hỗ trợ. Thông tin như secondary owner, escalation contact, on-call schedule hoặc approver có thể nằm trong metadata mở rộng hay integration riêng. Mỗi trường phải có định nghĩa: ai cập nhật, nguồn nào là chuẩn và khi nào dùng.

Ví dụ, nhóm phát triển checkout chịu trách nhiệm thiết kế/triển khai; nhóm SRE trực sự cố vào ban đêm; nhóm nền tảng sở hữu cluster Kubernetes. Không nên ghi cả ba nhóm vào một chuỗi owner không phân vai trò.

### 3.4. Khi chuyển nhóm hoặc thay đổi tổ chức

Chuyển ownership cần tối thiểu: đề nghị chuyển, chấp thuận của team nhận, cập nhật policy truy cập mã/triển khai, cập nhật on-call và runbook, kiểm tra liên kết catalog. Nên giữ lịch sử audit để biết thời điểm và người phê duyệt. Việc thay đổi owner trong catalog không tự động chuyển quyền Git hoặc Kubernetes; hai luồng phải được phối hợp.

Nếu nhóm owner bị xóa hoặc đổi tên, hãy phát hiện **dangling reference** và hiển thị trạng thái cần xử lý. Tự gán một nhóm ngẫu nhiên sẽ làm tăng rủi ro bỏ sót sự cố.

## 4. Kho mã nguồn: từ catalog tới chính xác phần code cần sửa

Thông tin repository phải giúp developer mở đúng mã để đọc, sửa và theo dõi lịch sử thay đổi.

### 4.1. Những trường nên cân nhắc

| Thông tin | Mục đích | Ghi chú |
|---|---|---|
| SCM provider và repository URL | Mở mã nguồn, PR và lịch sử commit | Dùng URL chuẩn/canonical nếu có |
| Repository identity | Giữ liên kết qua đổi URL hoặc rename | Tùy khả năng Git provider |
| Đường dẫn module/subproject | Phân biệt nhiều component trong monorepo | Ví dụ \`services/checkout\` |
| Default branch | Xác định nơi nhận thay đổi thông thường | Nên đồng bộ từ Git, tránh hardcode |
| Build/release pipeline | Xác định nơi phát hành artifact | Liên kết tới CI/CD hoặc GitOps |
| Artifact/image registry | Truy vết bản build được triển khai | Không dùng image tag làm định danh service |
| CODEOWNERS / review rules | Hiểu người review mã | Là bằng chứng hỗ trợ, không thay thế owner catalog |

**Ví dụ monorepo:** cả \`checkout-api\` và \`pricing-worker\` cùng trỏ tới \`example-org/commerce-services\`, nhưng một entity chỉ tới \`services/checkout\`, entity kia tới \`workers/pricing\`. Một liên kết repository chung vẫn hữu ích; liên kết trực tiếp tới thư mục giúp giảm thời gian điều hướng.

### 4.2. Repository không đồng nghĩa trạng thái triển khai

Commit mới nhất trên nhánh chính chưa chắc đã được triển khai production. Ngược lại, một workload có thể chạy image được build từ commit trước đó hoặc tag đã pin. Để truy vết “production đang chạy phiên bản nào”, cần liên hệ dữ liệu CI/CD, artifact registry, GitOps và runtime thay vì suy ra từ repository URL.

Các thông tin như **commit SHA, artifact digest, release ID** là định danh kỹ thuật tốt để nối chuỗi:

\`commit → build → artifact → release → deployment\`

Đặc biệt, digest của container image có tính xác định cao hơn tag có thể bị thay đổi. Nhưng hệ thống nên lưu trường nào tương ứng với nguồn chuẩn thực tế; không giả định mọi công cụ đều có cùng định danh.

## 5. Tài liệu: biến trang catalog thành điểm bắt đầu làm việc

Một URL README đơn lẻ thường không đủ cho các tình huống onboarding, thay đổi API và xử lý sự cố. Nên phân loại tài liệu theo **nhiệm vụ người dùng**.

| Nhóm tài liệu | Trả lời câu hỏi | Cập nhật bởi |
|---|---|---|
| **Overview / Getting started** | Service phục vụ việc gì? Chạy local ra sao? | Service owner |
| **Architecture / ADR** | Tại sao hệ thống thiết kế như vậy, quan hệ chính nào quan trọng? | Team kỹ thuật, reviewer |
| **API contract** | Endpoint, schema, sự kiện và phiên bản hợp đồng là gì? | Team sở hữu API |
| **Runbook** | Khi lỗi xảy ra, xem dashboard/log nào và xử lý theo bước nào? | Service owner và người trực vận hành |
| **Deployment / rollback guide** | Quy trình phát hành, rollback, điều kiện cần kiểm tra là gì? | Owner và platform/SRE |
| **SLO / dashboard / alert** | Chất lượng vận hành được theo dõi ở đâu? | Owner và nhóm quan sát hệ thống |
| **Security / data classification** | Dữ liệu nào nhạy cảm, các yêu cầu xử lý ra sao? | Owner và nhóm bảo mật |

Tài liệu có thể đặt cùng source code (docs-as-code), trong một hệ thống docs riêng hoặc được dựng bằng plugin. Catalog cần quản lý **đường dẫn, loại, ngữ cảnh và ownership**, tránh sao chép thủ công nội dung khiến nhiều bản mâu thuẫn.

### 5.1. Docs-as-code và quyền sở hữu

Với docs-as-code, PR sửa code có thể đi cùng PR cập nhật tài liệu, API spec hoặc runbook; CI kiểm tra link và cấu trúc. Nếu tài liệu nằm ngoài Git, cần xác định người phụ trách và cơ chế nhắc rà soát. Tài liệu vận hành cần dễ mở khi xảy ra sự cố, kể cả khi người trực không phải người phát triển service.

### 5.2. Tài liệu phải có tín hiệu tin cậy

Không phải mọi link truy cập HTTP 200 đều còn đúng. Có thể kiểm tra:

- Link còn hoạt động và người có quyền có thể mở được hay không.
- Tài liệu thuộc đúng component và đúng phiên bản API hay không.
- Owner xác nhận lần cuối khi nào; những runbook quan trọng có được diễn tập không.
- Tài liệu cũ đã chuyển hướng hoặc được đánh dấu deprecated chưa.

Nên hiển thị rõ loại tài liệu để developer chọn “Runbook production” khi xử lý sự cố, thay vì mở nhầm “Hướng dẫn local development”.

## 6. Môi trường triển khai: mô hình hóa thực tế nhiều chiều

Trong bối cảnh IDP, thông tin môi trường giúp developer biết service **đang được phát hành và vận hành ở đâu**, đường dẫn đi tới pipeline, dashboard hoặc ứng dụng triển khai nào, và ai có quyền thao tác.

### 6.1. Phân biệt các khái niệm

| Khái niệm | Ví dụ | Không nên nhầm với |
|---|---|---|
| **Component logic** | \`checkout-api\` | Một Pod hoặc một bản release |
| **Environment** | \`development\`, \`staging\`, \`production\` | Cluster hoặc namespace cố định trong mọi tổ chức |
| **Deployment target** | Cluster, namespace, cloud account, region | Toàn bộ môi trường logic |
| **Release / artifact** | Build 2026.12.01, image digest, commit SHA | Tên component |
| **Runtime workload** | Kubernetes Deployment, ECS Service, VM process | Khai báo trong Git |
| **Deployment operation** | Lần phát hành, rollback hoặc sync | Trạng thái hệ thống sau deploy |

Một môi trường \`production\` có thể gồm nhiều region và cluster. Một cluster cũng có thể chia sẻ cho nhiều môi trường theo namespace hoặc policy. Vì vậy, không nên thiết kế một trường chuỗi \`environment: prod\` rồi coi đó là toàn bộ topology triển khai.

### 6.2. Metadata cần cho một deployment reference

| Trường | Ví dụ | Nguồn có thể dùng |
|---|---|---|
| Canonical component ref | \`component:default/checkout-api\` | Catalog |
| Tên môi trường và target ID | \`production\`, \`prod-ap-southeast\` | Deployment controller / inventory |
| Cluster / namespace / region | \`cluster-a\`, \`commerce\`, \`ap-southeast-1\` | Kubernetes/cloud inventory |
| Application/workload ID | \`checkout-api\` | Argo CD, Flux, Kubernetes, CI/CD |
| Artifact digest, commit/revision | \`sha256:...\`, Git SHA | Registry, build provenance, deployment |
| Desired revision và observed revision | Phiên bản mong muốn / thực tế | GitOps controller, runtime |
| Health / sync status | Healthy, Degraded; Synced, OutOfSync | Controller/observability |
| Deployed at / observed at | Thời điểm phát hành / quan sát cuối | CI/CD, controller |
| Truy cập dashboard/logs | URL theo đúng môi trường | Observability integration |
| Source + last-sync time | Nguồn và thời điểm catalog cập nhật | Ingestion pipeline |

**Trạng thái Healthy/Synced là dữ liệu theo thời điểm từ nguồn được chỉ định**, không phải thuộc tính bất biến của service. Không tự suy luận production đang hoạt động chỉ vì descriptor ghi \`lifecycle: production\`; lifecycle là **giai đoạn quản lý component**, còn health là **trạng thái runtime**.

### 6.3. Dữ liệu khai báo và dữ liệu quan sát

Giả sử GitOps mong muốn triển khai \`checkout-api\` revision **A** lên staging, nhưng controller quan sát workload đang chạy revision **B**. Catalog tốt nên hiển thị **desired revision = A**, **observed revision = B**, **sync = OutOfSync**, nguồn thông tin và thời điểm làm mới. Việc chỉ hiển thị “đã deploy A” có thể khiến developer kết luận sai.

Một số hệ thống chỉ cung cấp thông tin release được CI/CD ghi nhận, chưa có đối chiếu runtime. Khi đó hãy ghi rõ “last successful deployment record” thay vì khẳng định “current running version”.

### 6.4. Mô hình môi trường có thể mở rộng

Tùy độ phức tạp, có ba cách phổ biến:

1. **Liên kết tới deployment portal:** catalog lưu URL tới trang Argo CD/CI/CD/Kubernetes theo từng môi trường. Dễ triển khai nhưng ít dữ liệu tổng hợp.
2. **Đồng bộ bảng deployment riêng:** catalog hoặc plugin lưu các bản ghi quan hệ \`component ↔ environment ↔ workload\`, refresh qua integration. Cho phép filter, trạng thái và cảnh báo dữ liệu cũ.
3. **Mô hình hóa entity chuyên biệt:** nếu có nhu cầu chung và schema hỗ trợ, tạo loại entity hoặc relation cho deployment target, environment và application. Cần cân nhắc độ phức tạp vận hành và quyền truy cập.

Trong Backstage, entity \`Component\` mặc định **không có một trường \`spec.environments\` được chuẩn hóa để thể hiện tất cả trạng thái triển khai**. Thông tin nhiều môi trường thường do annotation, plugin, integration hoặc kiểu entity mở rộng đảm nhiệm. Không tự thêm trường này rồi giả định Backstage sẽ tự đọc và hiển thị trạng thái đúng.

## 7. Ví dụ metadata: phần khai báo và phần đồng bộ

Giả sử **checkout-api** thuộc system **commerce**, nằm trong monorepo và được đội **checkout-team** duy trì. Đoạn YAML sau minh họa entity \`Component\` theo schema Backstage và các metadata có thể khai báo cùng mã nguồn.

~~~yaml
# Ví dụ: catalog-info.yaml, đặt cùng mã nguồn
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Kiểm tra giỏ hàng và tạo đơn đặt hàng
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://example.org/git/commerce-services/tree/main/services/checkout
      title: Mã nguồn checkout-api trong monorepo
      icon: github
    - url: https://example.org/docs/checkout-api/runbook
      title: Runbook vận hành
    - url: https://example.org/apis/checkout/openapi.yaml
      title: OpenAPI contract
    - url: https://example.org/deployments/checkout-api
      title: Cổng triển khai của checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

Ý nghĩa của ví dụ:

- \`spec.owner\` và \`spec.system\` thể hiện trách nhiệm cùng bối cảnh kiến trúc; entity Group và System tương ứng cần tồn tại.
- \`github.com/project-slug\` là annotation thường dùng để plugin GitHub nhận diện repository; trong monorepo, **đường dẫn con** được cung cấp ở link riêng.
- \`backstage.io/techdocs-ref: dir:.\` hướng TechDocs tới thư mục gần descriptor theo cấu hình của dự án. Plugin, pipeline sinh docs và cấu trúc docs cần được thiết lập riêng; annotation không tự xây tài liệu.
- \`metadata.links\` đưa người dùng tới docs, API và công cụ deploy. Đường dẫn chứa \`example.org\` là dữ liệu giả định, cần thay khi sử dụng.
- \`providesApis\` và \`dependsOn\` là khai báo quan hệ, không phải phép đo runtime. Các entity được tham chiếu cần được đăng ký để đồ thị quan hệ đầy đủ.

**Không ghi access token, mật khẩu, connection string, private key hoặc nội dung secret vào YAML catalog.** Nếu tổ chức có cấu hình riêng, hãy quản lý secret qua vault/secret manager và kiểm tra quyền tại nơi cung cấp tài nguyên.

### 7.1. Dữ liệu deployment động nên được đồng bộ riêng

Một integration nội bộ có thể trả dữ liệu minh họa sau cho trang catalog. Đây là **hợp đồng JSON giả định do platform team thiết kế**, không phải API hay schema mặc định của Backstage:

~~~json
{
  "componentRef": "component:default/checkout-api",
  "deployments": [
    {
      "environment": "staging",
      "targetId": "staging-cluster-a/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-a1b2c3",
      "syncStatus": "Synced",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z",
      "deploymentUrl": "https://example.org/deployments/staging/checkout-api"
    },
    {
      "environment": "production",
      "targetId": "prod-cluster-b/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-9012ab",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z",
      "deploymentUrl": "https://example.org/deployments/production/checkout-api"
    }
  ]
}
~~~

Từ đây, giao diện có thể hiển thị một bảng trạng thái có cảnh báo lệch phiên bản production và liên kết tới controller để tìm nguyên nhân. Không nên nhập thủ công \`syncStatus\` vào file Git: giá trị đó biến động và phải được lấy từ hệ thống đang quan sát triển khai.

Định danh môi trường, target và revision là dữ liệu ví dụ; mỗi tổ chức cần một quy ước ID ổn định, cùng chính sách hiển thị thông tin cluster hoặc hạ tầng phù hợp quyền người xem.

## 8. Quyết định nguồn chuẩn theo từng trường

Thực tế hiếm có một công cụ cung cấp mọi metadata chính xác. IDP nên định nghĩa **source of truth theo field**, cơ chế đồng bộ và cách giải quyết xung đột.

| Dữ liệu | Nguồn chuẩn có thể lựa chọn | Cách duy trì |
|---|---|---|
| Owner | Directory Group + xác nhận của service owner | Validate group ref và chấp thuận chuyển owner |
| Description, tags, system | Descriptor trong Git do owner quản lý | Review qua PR và kiểm tra CI |
| Repository và default branch | SCM provider | Discovery hoặc webhook và reconcile rename |
| Vị trí module trong monorepo | Descriptor / cấu hình build do owner quản lý | Kiểm tra đường dẫn khi thay đổi cấu trúc |
| Docs/ADR/API contract | Docs-as-code, API registry hoặc docs portal | CI link check, owner review, versioning |
| Runbook và on-call | Runbook repo / incident management | Kiểm tra khả năng truy cập và người phụ trách |
| Môi trường, workload, region | Deployment inventory / Kubernetes / cloud | Đồng bộ có dấu thời gian |
| Build, release, artifact | CI/CD, artifact registry, GitOps | Nối provenance từ commit tới deployment |
| Health, sync, SLO | Controller và observability | Cập nhật theo nhịp phù hợp, hiển thị freshness |

Nếu SCM báo repository thuộc nhóm A, directory hiển thị group A đã giải thể và lịch on-call ghi nhóm B, không nên tự sửa owner thành B. Cần **cơ chế phát hiện xung đột**, hiển thị nguồn thông tin và yêu cầu xác nhận theo quy định ownership.

Đối với các trường lấy từ nhiều nguồn, nên bổ sung:

- **Source identity:** hệ thống và khóa bản ghi gốc.
- **Observed/synced time:** dữ liệu được đo lúc nào và catalog đọc lúc nào.
- **Verification state:** đã được owner xác minh hay chỉ là dữ liệu tự phát hiện.
- **Conflict status:** trường nào đang mâu thuẫn và cần xử lý.

~~~mermaid
flowchart LR
    G[Git descriptor + repo] --> I[Catalog ingestion]
    T[Group directory] --> I
    D[Docs + API registry] --> I
    P[CI/CD + GitOps + Kubernetes] --> I
    O[Observability + on-call] --> I
    I --> V[Chuẩn hóa identity và ánh xạ source]
    V --> Q[Validate + phát hiện xung đột]
    Q --> C[Catalog API + entity graph]
    C --> U[Developer Portal]
    U -. Báo thông tin sai .-> Q
~~~

Nên hiểu luồng này là kiến trúc khái niệm. Tùy công cụ, một phần liên kết có thể được truy vấn trực tiếp từ plugin khi người dùng mở trang, thay vì được lưu thường trực trong cơ sở dữ liệu catalog.

## 9. Quy trình cập nhật metadata trong vòng đời dịch vụ

### 9.1. Tạo mới theo golden path

Khi developer chọn template self-service để tạo service mới, workflow có thể:

1. Kiểm tra tên service, owner group và system tồn tại.
2. Tạo repository hoặc thư mục monorepo, gán quyền và cấu hình CI/CD chuẩn.
3. Sinh \`catalog-info.yaml\` với identity, owner, mô tả, source link và cấu trúc docs.
4. Tạo tài liệu khởi đầu: README, hướng dẫn chạy local, API scaffold, runbook mẫu.
5. Đăng ký descriptor vào catalog rồi xác minh entity thực sự được ingest.
6. Kết nối dữ liệu triển khai khi app xuất hiện ở deployment controller, hiển thị trạng thái theo từng môi trường.
7. Trả về trang catalog, repository, pipeline và hướng dẫn bước tiếp theo.

Việc tạo repository thành công chưa chứng minh mọi tài nguyên và pipeline đã sẵn sàng. Workflow cần báo trạng thái từng bước, lưu operation ID và hỗ trợ retry an toàn.

### 9.2. Tiếp nhận dịch vụ đã tồn tại

Với service cũ, tránh yêu cầu đổi hệ thống triển khai ngay chỉ để có mặt trong catalog:

1. Phát hiện ứng dụng từ SCM, runtime hoặc inventory.
2. Đối chiếu canonical ID, tránh tạo hai entity cho cùng một service.
3. Tìm và xác nhận owner; ghi nhận thiếu sót tài liệu hoặc quyền truy cập.
4. Gắn repository, docs, pipeline và đường dẫn môi trường hiện hữu.
5. Đăng ký descriptor hoặc tích hợp provider, sau đó kiểm tra liên kết và tham chiếu.
6. Tạo backlog cải thiện các chuẩn như runbook, SLO, CI/security scan mà không tuyên bố đã đạt chuẩn nếu chưa có bằng chứng.

### 9.3. Thay đổi và ngừng hoạt động

- **Đổi repo/monorepo path:** cập nhật link, annotation, cấu hình build và kiểm tra CI; cân nhắc redirect cũ.
- **Chuyển owner:** nhận bàn giao, cập nhật group ref, quyền repository/deploy, on-call và audit.
- **Thêm môi trường/region:** đồng bộ target mới, xác minh phân loại môi trường và quyền hiển thị.
- **Đổi API hoặc runbook:** sửa metadata/tài liệu cùng PR hoặc qua hệ thống xuất bản chuẩn.
- **Deprecate/retire:** ghi lifecycle, kiểm tra consumer và dependency; giữ thông tin cần thiết cho truy vết lịch sử theo chính sách lưu giữ, rồi mới loại bỏ khỏi catalog khi phù hợp.

## 10. Kiểm tra chất lượng tự động và guardrail

Việc lưu bốn nhóm thông tin cần có **hợp đồng chất lượng rõ ràng**. Guardrail tốt cho developer biết dữ liệu nào bắt buộc, dữ liệu nào đang thiếu và sửa ở đâu.

| Kiểm tra | Cách thực hiện | Mức xử lý đề xuất |
|---|---|---|
| Identity trùng hoặc sai schema | Validate descriptor và canonical ref | Chặn đăng ký |
| Owner không tồn tại / không có quyền nhận | Query directory và policy, kiểm tra chuyển owner | Chặn đăng ký hoặc chờ xác minh |
| Không có repository hợp lệ | Kiểm tra URL và quyền truy cập theo chính sách | Chặn nếu là component do tổ chức tự phát triển |
| Thiếu mô tả/tài liệu khởi đầu | Kiểm tra fields và docs structure | Cảnh báo hoặc chặn tùy loại component |
| Production thiếu runbook/on-call | Kiểm tra link và yêu cầu vận hành | Chặn nâng cấp readiness hoặc báo thiếu chuẩn |
| Link docs/API lỗi | Kiểm tra URL và xác nhận type tài liệu | Cảnh báo có owner xử lý |
| Deployment ref không khớp component | So khớp mapping canonical ID và controller | Cảnh báo xung đột, không gán sai tự động |
| Trạng thái runtime quá cũ | Kiểm tra \`observedAt\` / độ mới theo loại nguồn | Hiển thị “stale/unknown”, không coi là Healthy |
| Thông tin nhạy cảm trong descriptor | Secret scanning, policy data classification | Chặn và yêu cầu loại bỏ |

Một ví dụ quy tắc chất lượng **giả định của tổ chức**, dùng cho CI hoặc bộ kiểm tra riêng (không phải cấu hình có sẵn của Backstage):

~~~yaml
catalogQualityPolicy:
  identity:
    uniqueEntityRef: true
  components:
    required:
      - metadata.name
      - metadata.description
      - spec.owner
      - spec.lifecycle
    ownerMustResolveToGroup: true
    repositoryLinkRequiredFor:
      - service
      - worker
  productionReadiness:
    requireRunbookLink: true
    requireOnCallReference: true
  deploymentStatus:
    showUnknownWhenStale: true
    maxAgeMinutes: 15
~~~

\`maxAgeMinutes: 15\` chỉ là tham số minh họa cho một nguồn cập nhật thường xuyên. Thực tế cần chọn ngưỡng theo nhịp đồng bộ, mức độ quan trọng và mục đích sử dụng; không áp một thời gian cố định cho mọi dữ liệu.

**Phân biệt hai mức độ:** dữ liệu thiếu làm **entity không đáng tin hoặc không xác định được owner** có thể chặn đăng ký; thiếu tài liệu nâng cao có thể hiển thị trên scorecard để nhóm cải thiện dần. Với service production, mức độ nghiêm ngặt có thể cao hơn nhưng không nên đột ngột xóa service đang chạy khỏi catalog chỉ vì thiếu metadata.

## 11. Bảo mật và quyền truy cập thông tin

Catalog giúp tìm dữ liệu, nhưng cũng có thể làm lộ thông tin hạ tầng nếu hiển thị mọi trường cho mọi người.

- **Tách quyền đọc metadata khỏi quyền hành động.** Developer có thể nhìn thấy trạng thái deployment nhưng chỉ người được ủy quyền mới được deploy, rollback hay thay đổi cấu hình; kiểm tra quyền phải diễn ra trong CI/CD hoặc controller thực thi.
- **Ẩn dữ liệu không cần thiết.** Không lưu secret và token; cân nhắc giới hạn hiển thị IP nội bộ, account/cluster identifier, chi tiết vùng dữ liệu nhạy cảm hoặc dashboard production.
- **Tôn trọng phân quyền của nguồn gốc.** Link tới Git hoặc docs không đồng nghĩa người dùng có quyền mở. Các API/plugin catalog cũng phải kiểm tra chính sách khi trả nội dung nhạy cảm.
- **Ghi audit ở các thay đổi quan trọng.** Chuyển owner, thay đổi mapping deployment hoặc source of truth cần truy vết.
- **Đối chiếu nguồn quan sát khi ra quyết định lớn.** Không dùng metadata cũ làm bằng chứng duy nhất để rollback, xóa tài nguyên hoặc chặn luồng giao dịch.

Trải nghiệm tốt vừa giúp developer có đủ ngữ cảnh làm việc, vừa chỉ rõ trường nào không thể xem hoặc cần yêu cầu quyền, thay vì tạo ra lỗi mơ hồ.

## 12. Trình bày trên trang service để developer dễ sử dụng

Một trang catalog có thể tổ chức thông tin theo các mục tác vụ:

| Khu vực hiển thị | Thông tin ưu tiên | Tác vụ người dùng |
|---|---|---|
| **Tổng quan** | Tên, mô tả, system, lifecycle, owner và kênh hỗ trợ | Hiểu service và tìm đúng đầu mối |
| **Source & Delivery** | Repo, thư mục trong monorepo, pipeline, release | Đọc/sửa mã, kiểm tra build, truy vết phát hành |
| **Documentation** | Getting started, kiến trúc, OpenAPI, runbook | Onboarding và xử lý sự cố |
| **Deployments** | Môi trường, target, desired/observed revision, health, timestamp | So sánh tình trạng giữa dev/staging/prod |
| **Dependencies & APIs** | Component/resource phụ thuộc, API cung cấp/tiêu thụ | Hiểu tác động thay đổi |
| **Metadata quality** | Trường thiếu, source stale, ref hỏng, link “đề xuất sửa” | Cải thiện chất lượng thông tin |

Đừng nhồi mọi thuộc tính vào trang đầu. Phần tổng quan nên cho phép **xác định owner, mô tả và đường dẫn hành động chỉ sau một lần nhìn**. Chi tiết revision hoặc target hạ tầng nên nằm trong phần Deployments, có filter môi trường và dấu thời gian.

### Ví dụ: xử lý sự cố sau phát hành

Khi tỷ lệ lỗi checkout tăng ở production:

1. SRE tìm \`checkout-api\`, thấy owner chính và kênh on-call.
2. Mở **Deployments → production**, kiểm tra health, sync và thời điểm quan sát cuối.
3. Đối chiếu revision/artefact đang chạy với release gần nhất, mở pipeline và thay đổi Git liên quan.
4. Mở dashboard, logs, traces và runbook đã gắn đúng môi trường.
5. Thực hiện rollback theo quy trình và quyền được cấp, rồi theo dõi controller, telemetry và cập nhật trạng thái.

Catalog giúp kết nối các nguồn và giảm thao tác tra cứu. Nó không thay thế telemetry, trình điều khiển triển khai hay hệ thống phân quyền.

## 13. Đo lường chất lượng metadata và trải nghiệm developer

Mô-đun IDP xem nền tảng là một **sản phẩm nội bộ**, vì vậy cần kết hợp chỉ số dữ liệu và khả năng hoàn thành công việc.

| Chỉ số | Cách tính hoặc đo | Điều phản ánh |
|---|---|---|
| **Tỷ lệ owner hợp lệ** | Entity có owner group giải quyết được / tổng entity trong phạm vi | Có đầu mối rõ ràng |
| **Tỷ lệ repo được liên kết** | Service cần source code có URL/identity hợp lệ / tổng service thuộc nhóm đó | Developer có thể tìm mã |
| **Độ đầy đủ tài liệu cốt lõi** | Production service có runbook/API/overview bắt buộc / tổng service production | Sẵn sàng hỗ trợ và onboarding |
| **Độ bao phủ deployment** | Workload trong inventory độc lập ánh xạ được về component / tổng workload hợp lệ | Có thể nối runtime với catalog |
| **Độ mới của trạng thái** | Deployment record được cập nhật trong ngưỡng phù hợp / tổng record | Trạng thái quan sát đáng tin |
| **Tỷ lệ liên kết hỏng** | Link hỏng hoặc quyền không đúng / tổng link được kiểm thử | Khả năng điều hướng |
| **Thời gian tìm owner và mã nguồn** | Trung vị thời gian từ khi nhận yêu cầu đến khi xác định đúng người/repo | Mức giảm ma sát cho developer |
| **Tỷ lệ hoàn thành tác vụ** | Người dùng tìm đúng docs, pipeline hoặc môi trường trong bài thử/khảo sát | Tác động thực tế tới công việc |

**Ví dụ:** inventory phát hiện 80 workload ứng dụng được xem là hợp lệ để ánh xạ; 68 workload khớp đúng canonical component ref. Độ bao phủ deployment là **68 / 80 = 85%**. Không nên lấy mẫu số từ những workload đã xuất hiện trong catalog, vì như vậy không phát hiện phần chưa được lập danh mục.

Các chỉ số cần định nghĩa rõ: có tính job, workload tạm thời hoặc thành phần của hệ thống thứ ba hay không? Một component nhiều region được đếm theo component hay theo workload? Việc chọn mẫu số quyết định ý nghĩa của kết quả.

Không đánh giá thành công chỉ bằng số trường metadata đã điền. Một catalog có 100% owner string nhưng phần lớn nhóm đã giải thể vẫn không giúp developer giải quyết sự cố.

## 14. Lộ trình triển khai thực dụng

1. **Chọn phạm vi ban đầu:** ví dụ các service production thuộc một system có nhiều yêu cầu hỗ trợ.
2. **Chuẩn hóa entity identity và owner group:** phân biệt component, repo, workload; thống nhất quy tắc chuyển owner.
3. **Xác định schema tối thiểu:** owner, source repo, tài liệu cốt lõi, link deployment; phân loại trường bắt buộc và trường bổ sung.
4. **Tích hợp nguồn chuẩn:** directory cho group, SCM cho repo, docs portal/TechDocs cho tài liệu, CI/CD hoặc GitOps/controller cho deployment.
5. **Xây guardrail và workflow sửa lỗi:** PR validation, kiểm tra reference, cảnh báo stale, link “đề xuất chỉnh sửa”.
6. **Thử nghiệm theo tác vụ thực:** để developer mới tìm repo, SRE tìm runbook và owner, người phát hành so sánh trạng thái staging/prod.
7. **Đo và cải tiến:** theo dõi độ đầy đủ, độ mới, lỗi liên kết và thời gian hoàn thành tác vụ; mở rộng sang system tiếp theo.

Đội platform chịu trách nhiệm **trải nghiệm, tích hợp và cơ chế kiểm tra**, còn service owner phải duy trì tri thức của service. Thiếu một trong hai vế này, catalog thường trở thành một danh bạ lỗi thời.

## 15. Bài tập thực hành

**Bối cảnh:** Công ty có một monorepo \`commerce-services\` chứa \`checkout-api\` và \`pricing-worker\`. Checkout chạy ở dev, staging và production; production có hai region. Catalog đang ghi owner là \`old-commerce-team\`, Git hiện ghi CODEOWNERS là \`checkout-team\`; một runbook đã đổi URL; GitOps cho biết production vùng A đang chạy revision cũ hơn desired revision.

**Yêu cầu:**

1. Chọn canonical identity cho hai component và xác định trường nào giống, trường nào khác nhau khi cùng dùng monorepo.
2. Đề xuất cách xác minh và chuyển owner chính thức, tránh suy luận owner chỉ từ CODEOWNERS.
3. Đề xuất metadata tài liệu tối thiểu cho checkout-api production và kiểm tra link hỏng.
4. Mô hình hóa số bản ghi deployment cần thiết để phân biệt dev, staging, production vùng A và vùng B.
5. Cho biết trang catalog nên hiển thị desired/observed revision và tình trạng freshness thế nào khi một region lệch phiên bản.
6. Chọn hai guardrail và ba chỉ số phản ánh chất lượng thông tin.

**Gợi ý lời giải:** Hai component có identity độc lập, cùng repository URL nhưng khác module path và có thể khác owner/system. Việc chuyển owner cần nhóm nhận trách nhiệm xác nhận, đồng bộ quyền và lịch trực, lưu audit. Checkout production cần overview, API contract, runbook, dashboard và đường dẫn release phù hợp. Nếu mỗi target là một bản ghi deployment, ví dụ có **bốn bản ghi** (dev, staging, prod-A, prod-B); cách đếm còn phụ thuộc cấu trúc target thật. Region lệch revision phải được hiển thị là OutOfSync theo nguồn controller và timestamp, không dùng trạng thái “production OK” chung để che sai lệch. Có thể đo owner hợp lệ, liên kết hỏng và độ bao phủ deployment theo inventory độc lập.

## 16. Câu hỏi tự kiểm tra

1. Vì sao không nên dùng tên Kubernetes Deployment làm identity chính của Component?
2. Owner và on-call khác nhau thế nào? Quy trình nào cần thực hiện khi team sở hữu thay đổi?
3. Với monorepo, repository URL có đủ để developer tìm đúng mã của component không?
4. Tại sao bản commit mới nhất trên Git không cho biết phiên bản đang chạy production?
5. Trong Backstage, \`spec.lifecycle: production\` có chứng minh service production Healthy không?
6. Khi controller mất kết nối trong một giờ, catalog nên hiển thị health/sync status như thế nào?
7. Khi tài liệu chứa URL hợp lệ nhưng mô tả một API cũ, loại kiểm tra nào còn thiếu?
8. Vì sao nên tách quyền đọc thông tin deployment khỏi quyền thực hiện rollback?

## Kết luận

Một software catalog hữu ích phải giúp developer trả lời nhanh: **ai sở hữu service, mã nằm ở đâu, tài liệu nào đáng đọc và ứng dụng đang được triển khai tại những môi trường nào**. Muốn vậy, các trường metadata phải có identity ổn định, quan hệ rõ ràng, nguồn chuẩn và cơ chế cập nhật theo vòng đời.

Trong **Internal Developer Platform**, bốn nhóm thông tin này là lớp tri thức hỗ trợ **template, self-service API, golden path, guardrail và vận hành nền tảng**. Hiệu quả được thể hiện bằng việc developer tìm đúng người và nguồn thông tin, hiểu trạng thái deployment thực tế và hoàn thành nhiệm vụ với ít công sức hơn, đồng thời dữ liệu catalog vẫn có thể kiểm tra và sửa khi hệ thống thay đổi.
