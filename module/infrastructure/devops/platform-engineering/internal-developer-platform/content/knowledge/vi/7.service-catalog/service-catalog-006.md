# Đồng bộ dữ liệu từ Git, hệ thống danh tính và nền tảng triển khai

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **software catalog** trong Internal Developer Platform (IDP) phải tổng hợp dữ liệu từ **Git/SCM**, **hệ thống danh tính** và **nền tảng triển khai**, thay vì yêu cầu developer nhập lại tất cả.
2. Phân biệt dữ liệu khai báo, dữ liệu quản trị tổ chức và dữ liệu quan sát runtime; chọn **nguồn có thẩm quyền theo từng trường**.
3. Thiết kế pipeline ingestion, chuẩn hóa, đối chiếu danh tính, giải quyết xung đột, cập nhật và xử lý bản ghi không còn tồn tại.
4. Mô tả phương án đồng bộ bằng webhook, polling, reconciliation và API; áp dụng idempotency, kiểm soát truy cập, kiểm tra dữ liệu và khả năng khôi phục.
5. Thiết kế ví dụ tích hợp vào golden path của IDP, đồng thời đặt KPI về độ bao phủ, độ mới, tính chính xác và trải nghiệm nhà phát triển.

## 1. Bài toán: một service, nhiều nguồn thông tin

Một công ty có dịch vụ **checkout-api**. Thông tin liên quan đang nằm ở nhiều nơi:

- Git lưu repository, file mô tả service, mã nguồn, danh sách người review, nhánh chính và lịch sử commit.
- Hệ thống danh tính doanh nghiệp lưu các nhóm và thành viên, trạng thái còn hiệu lực và định danh tổ chức của nhóm.
- Công cụ triển khai như CI/CD, GitOps hoặc Kubernetes lưu ứng dụng được triển khai, cluster, namespace, revision và trạng thái vận hành có thời điểm quan sát.
- Nơi quản lý tài liệu, incident và observability lưu runbook, dashboard, SLO và lịch trực.

Nếu software catalog chỉ nhận dữ liệu một lần bằng tay, sau vài lần đổi owner, chuyển repository hoặc phát hành phiên bản, nó sẽ trở thành một danh bạ lỗi thời. Nếu ngược lại, mọi lần mở trang catalog đều phải gọi tất cả hệ thống nguồn, trải nghiệm có thể chậm, chịu lỗi dây chuyền và gặp vấn đề về phân quyền.

**Đồng bộ catalog** là quá trình đưa thông tin từ những nguồn khác nhau về một **mô hình thực thể thống nhất**, có khả năng tìm kiếm, xem quan hệ, kiểm tra nguồn gốc và điều hướng tới công cụ thực thi. Mục đích không phải sao chép toàn bộ dữ liệu gốc, mà là cung cấp **ngữ cảnh đáng tin để developer ra quyết định đúng**.

Chủ đề này nằm trong chương **Danh mục dịch vụ** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun xem Internal Developer Platform là **sản phẩm nội bộ** hỗ trợ developer tự tạo service, cấp tài nguyên, triển khai theo golden path, áp dụng guardrail, vận hành nền tảng và đo trải nghiệm. Một catalog có đồng bộ tốt là điểm kết nối tri thức giữa các hành trình đó.

### Một tình huống thường gặp

Developer tìm `checkout-api` trên portal và thấy owner là `old-checkout-team`. Git đã được chuyển sang repository mới, hệ thống danh tính báo nhóm cũ đã bị vô hiệu hóa, còn GitOps đang chạy revision khác với commit mới nhất. Ba nguồn này không nhất thiết “sai” như nhau:

1. **Nhóm cũ không còn hiệu lực** là tín hiệu cần xác minh/chuyển quyền sở hữu.
2. **Đường dẫn repository** phải được cập nhật theo định danh source chuẩn.
3. **Revision đang chạy khác commit mới nhất** có thể hoàn toàn bình thường khi production chưa được triển khai commit mới.

Catalog phải trình bày đúng **ý nghĩa và nguồn** của từng trường, thay vì cố ép chúng thành một giá trị “mới nhất” duy nhất.

## 2. Ba nhóm nguồn dữ liệu và trách nhiệm của chúng

| Nguồn | Dữ liệu thường có | Câu hỏi trả lời tốt | Điều không nên suy diễn |
|---|---|---|---|
| **Git/SCM** | Repository, descriptor, đường dẫn module, metadata do owner khai báo, mã nguồn, branch, commit | “Service được thiết kế và phát triển ở đâu?” | Commit mới nhất đã chạy production |
| **Hệ thống danh tính (IdP/directory)** | Group, user, định danh ổn định, membership, trạng thái tài khoản, đôi khi thuộc tính tổ chức | “Nhóm/người này có tồn tại và còn hiệu lực không?” | Người có quyền Git chắc chắn là owner kỹ thuật |
| **Nền tảng triển khai** | Environment, workload, target, application, release, desired/observed revision, health, sync | “Điều gì được yêu cầu và đang chạy tại target này?” | Một workload tương ứng với một Component duy nhất |
| **Nguồn bổ sung** | API registry, docs, telemetry, on-call, provisioning, IaC | “Hợp đồng, phụ thuộc, tài liệu và vận hành ở đâu?” | Một nguồn bổ sung tự đủ làm source of truth cho mọi trường |

### Ba loại dữ liệu khác nhau

**Dữ liệu khai báo (declared)** mô tả **ý định**: service thuộc system nào, nhóm nào được chỉ định chịu trách nhiệm, sử dụng API hoặc resource nào. Đây thường là metadata nằm cạnh mã nguồn và được review.

**Dữ liệu tổ chức (organizational)** mô tả định danh và cơ cấu: group có tồn tại không, group ID hiện tại là gì, tài khoản còn hiệu lực không. Nó giúp kiểm tra tham chiếu ownership nhưng không tự định nghĩa trách nhiệm nghiệp vụ của service.

**Dữ liệu quan sát (observed)** mô tả **trạng thái ở một thời điểm**: Kubernetes có bao nhiêu replica, GitOps đang Synced hay OutOfSync, artifact digest đang chạy là gì. Nó cần timestamp và độ mới, không nên được ghi cứng trong descriptor.

Ví dụ, `lifecycle: production` trong metadata service là trạng thái **vòng đời**, khác `environment: production` là **đích triển khai**, khác `health: Healthy` là **đo lường runtime**. Gộp ba thứ sẽ khiến người dùng hiểu sai trạng thái hệ thống.

## 3. Kiến trúc đồng bộ: từ nguồn dữ liệu tới trang service

Một pipeline có thể được hình dung như sau:

~~~mermaid
flowchart LR
    G["Git descriptor / SCM events"] --> IG["Git ingestion"]
    U["Identity provider / Group directory"] --> IU["Identity ingestion"]
    P["CI/CD / GitOps / K8s / Cloud"] --> IP["Deployment ingestion"]
    IG --> N["Normalize ID & schema"]
    IU --> N
    IP --> N
    N --> R["Reconcile fields / provenance"]
    R --> V["Validate / policy / quarantine"]
    V --> C["Catalog entities & relations"]
    C --> X["Search index / API / Portal"]
    X --> A["Developer: khám phá và self-service"]
    A -.->|Phát hiện thông tin sai| R
~~~

Các khối này là **kiến trúc khái niệm**. Một triển khai có thể dùng catalog processor, provider, plugin, sự kiện nội bộ và cơ sở dữ liệu riêng; không bắt buộc mọi thành phần ở trong một dịch vụ duy nhất.

| Tầng | Công việc | Yêu cầu kỹ thuật quan trọng |
|---|---|---|
| **Connector/ingestion** | Đọc thay đổi và snapshot từ nguồn | Credential an toàn, pagination, retry, rate limit |
| **Normalization** | Biến nguồn thành canonical entity, field và relation | Quy tắc namespace/name, alias, schema |
| **Reconciliation** | Ghép nhiều nguồn về cùng entity | Chống trùng, field ownership, provenance, conflict |
| **Validation** | Kiểm tra tham chiếu, policy, độ tin cậy | Lỗi rõ nguyên nhân; không cho dữ liệu lỗi phá toàn catalog |
| **Catalog store/graph** | Cung cấp entity và quan hệ để duyệt | Truy vấn ổn định, lịch sử hoặc audit khi cần |
| **Search/index** | Hỗ trợ tìm theo tên, mô tả, team, system | Là dữ liệu dẫn xuất, có độ trễ lập chỉ mục |
| **Portal/integration** | Hiển thị owner, repo, docs, môi trường | Phân quyền và nhãn nguồn/thời điểm cập nhật |

**Nguyên tắc thiết kế:** catalog cần có danh tính ổn định cho service, còn các nguồn cung cấp từng phần của hồ sơ. Không lấy tên Kubernetes Deployment hoặc URL Git làm ID logic duy nhất cho mọi trường hợp.

## 4. Đồng bộ từ Git: nguồn của mô tả service và mã nguồn

Git thường là nơi developer đã làm việc mỗi ngày, nên rất phù hợp cho **catalog-as-code**: metadata của service được lưu trong repository, cập nhật qua pull request và kiểm tra ở CI.

### 4.1. Những dữ liệu nên lấy từ Git

- File descriptor (ví dụ `catalog-info.yaml`) gồm name, description, tags, owner ref, system, lifecycle, API và dependency.
- URL canonical của repository, nhánh mặc định và đường dẫn tới thư mục thực tế của component.
- Đường dẫn tài liệu, API spec, runbook và pipeline được chủ sở hữu khai báo hoặc tìm thấy từ cấu hình hợp lệ.
- Thông tin commit và PR giúp truy vết **ai, khi nào, thay đổi metadata gì**.
- Các điểm tích hợp với SCM để quản lý quyền, chính sách review và quy trình đổi tên repository.

Một repository có thể chứa nhiều component; một component cũng có thể dùng nhiều repo. Vì vậy quan hệ **repo ↔ component** phải được mô hình hóa rõ, đặc biệt trong monorepo.

### 4.2. Ví dụ `catalog-info.yaml` theo Backstage

Đoạn sau chỉ là dữ liệu minh họa; các URL và tên nhóm phải được thay bằng giá trị của tổ chức:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Xác thực giỏ hàng và tạo đơn đặt hàng
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
  links:
    - url: https://example.org/git/commerce-services/tree/main/services/checkout
      title: Mã nguồn checkout trong monorepo
    - url: https://example.org/docs/checkout-api
      title: Tài liệu kỹ thuật
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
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

Ý nghĩa:

- `Component` là **dịch vụ logic**, không phải một Pod hay một lần deploy.
- `spec.owner` trỏ tới group được xác minh riêng qua directory; chuỗi trong Git không tự chứng minh group tồn tại.
- `github.com/project-slug` là annotation thường được các plugin GitHub sử dụng để nhận diện repository. Đường dẫn module con cần được biểu diễn riêng nếu một repo chứa nhiều service.
- Các đường dẫn `example.org` chỉ là minh họa. Catalog cần kiểm tra link và quyền phù hợp.
- Quan hệ tới pricing-api, orders-db và checkout-public-api chỉ đầy đủ khi target được đăng ký hoặc được integration phát hiện.

Với Backstage, cấu hình **location hoặc provider/discovery** quyết định file này có được ingest hay không. **Đặt file vào Git không đồng nghĩa catalog tự động đọc được nó**.

### 4.3. Hai cách đưa repository vào catalog

**Cách A — catalog-as-code với location được đăng ký.** Nguồn catalog biết đường dẫn cụ thể tới descriptor; khi file đổi, ingestion đọc lại theo lịch hoặc cơ chế của provider.

**Cách B — tổ chức sử dụng SCM discovery.** Provider liệt kê repository phù hợp theo chính sách, tìm descriptor theo quy ước rồi đăng ký/đồng bộ các entity. Cần giới hạn phạm vi project/organization, tránh đọc mọi repo hoặc tự đăng ký dữ liệu không được kiểm soát.

Hai cách có thể kết hợp. Không nên tự tạo Component cho mỗi repository nếu đó chỉ là repo tài liệu, thư viện dùng chung hoặc monorepo nhiều service. Phải xác định tiêu chí “cái gì được đăng ký” qua schema và ownership.

### 4.4. Luồng thay đổi trong Git

Một vòng đời tiêu biểu:

1. Developer sửa `catalog-info.yaml` trong pull request.
2. CI kiểm tra YAML/schema, canonical ID, owner ref, system, API refs, liên kết và quy tắc nội bộ.
3. Reviewer chấp thuận và merge. Nếu cần, chính sách yêu cầu owner tiếp nhận xác nhận khi chuyển team.
4. Webhook hoặc lần poll tiếp theo đưa thông tin thay đổi tới ingestion.
5. Connector lấy **nội dung từ nguồn tin cậy ở revision đã xác định**, chuẩn hóa và cập nhật entity.
6. Search index được làm mới; trang catalog phản ánh thay đổi, kèm nguồn và thời điểm đồng bộ.

**Webhook thường là tín hiệu có thay đổi, không nhất thiết là toàn bộ dữ liệu chuẩn.** Để tránh sai khi sự kiện đến trễ hoặc không theo thứ tự, worker có thể lấy trạng thái hiện hành từ Git API, hoặc dùng commit SHA/version có thể đối chiếu trước khi áp dụng.

### 4.5. Trường hợp Git đổi tên hoặc xóa repo

Khi repo đổi tên, không nên đổi entity ref chỉ vì URL mới: giữ `component:default/checkout-api` nếu ranh giới trách nhiệm giữ nguyên, rồi cập nhật repository link và alias cũ.

Khi repo biến mất, cần kiểm tra service đã thực sự retire hay chỉ chuyển SCM, bị đổi tên hoặc gặp lỗi phân quyền. Không xóa ngay entity production khỏi catalog nếu nó còn workload đang chạy và owner cần tra cứu. Có thể đặt trạng thái **source_missing/needs_review** trong hệ thống đồng bộ, thực hiện xác minh và áp dụng chính sách retire.

## 5. Đồng bộ từ hệ thống danh tính: group, user và ownership

Phần lớn tổ chức có directory hoặc identity provider (IdP) quản lý user và group. Tùy hệ thống, dữ liệu có thể truy xuất qua SCIM, Graph API, LDAP hoặc provider chuyên biệt.

### 5.1. Phân biệt danh tính và trách nhiệm

**Directory cho biết một group có thật và còn hoạt động; catalog cho biết group nào được chỉ định sở hữu service.** Hai thông tin cần được nối bằng định danh ổn định.

Ví dụ, Group `checkout-team` có thể đổi display name thành “Order Experience”. Nếu provider có **immutable external ID**, ánh xạ đó nên được duy trì để không tạo nhóm mới chỉ vì đổi tên hiển thị. Trong catalog, canonical ref cần có quy tắc alias/migration nếu chính `metadata.name` thay đổi.

| Metadata group/user | Nguồn có thể dùng | Mục đích |
|---|---|---|
| External stable ID | Identity provider | Ghép và phát hiện đổi tên |
| Group name/display name | Directory | Hiển thị và tìm kiếm |
| Membership và parent group | Directory | Điều hướng tổ chức, hỗ trợ phân quyền khi thích hợp |
| Active/disabled state | Directory | Phát hiện owner không còn hiệu lực |
| Contact/escalation link | Directory hoặc hệ thống vận hành | Chỉ đường liên hệ đúng |
| `spec.owner` của Component | Service descriptor có kiểm tra | Quy định nhóm chịu trách nhiệm |
| On-call schedule | Incident management | Người đang trực, có thể khác owner |

Không nên dùng “người commit cuối”, “người tạo repository” hay “tài khoản có admin trong Git” để tự thay owner. Các dữ kiện này chỉ hỗ trợ điều tra trường hợp thiếu thông tin.

### 5.2. Quy trình lấy và ánh xạ danh tính

1. Connector đọc group/user trong phạm vi được phép, sử dụng pagination hoặc incremental token nếu nguồn hỗ trợ.
2. Chuẩn hóa **external ID**, canonical `Group/User` ref, tên hiển thị, trạng thái và quan hệ membership.
3. Map group về ID catalog theo quy tắc thống nhất; lưu alias và external ID để xử lý đổi tên.
4. Kiểm tra các Component có `owner` trỏ tới group không tồn tại, bị vô hiệu hoặc chưa được xác nhận.
5. Đưa tình huống xung đột vào quy trình xử lý ownership; chỉ sau khi nhóm nhận trách nhiệm chấp thuận mới cập nhật owner có thẩm quyền.

Với Backstage, `Group` và `User` có thể được cung cấp qua catalog entity provider và các cơ chế xử lý thích hợp. Cách map chính xác phụ thuộc integration được cài đặt; không giả định SCIM hoặc directory bất kỳ tự động tạo đúng cấu trúc entity trong mọi bản triển khai.

### 5.3. Ví dụ mô hình Group theo Backstage

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: checkout-team
  description: Nhóm sở hữu kỹ thuật checkout
spec:
  type: team
  children: []
~~~

Đây là **hình dạng entity minh họa**, không có nghĩa tổ chức phải nhập tay một file Group cho mỗi nhóm. Với directory provider, group thường được xây và đồng bộ từ hệ thống danh tính; cần quy tắc tránh việc vừa khai báo tay vừa ingest provider tạo hai bản ghi trùng hoặc xung đột.

### 5.4. Phân quyền và dữ liệu cá nhân

- Connector phải dùng quyền tối thiểu; chỉ lấy những trường thực sự cần cho tra cứu owner hoặc vận hành.
- Không sao chép mật khẩu, token, thông tin xác thực hay thuộc tính nhân sự nhạy cảm vào catalog.
- Định nghĩa rõ nhóm nào được xem danh sách thành viên, email cá nhân, cơ cấu tổ chức hoặc lịch trực.
- Quyền xem group và membership không tự cấp quyền deploy hoặc truy cập database.
- Khi người dùng nghỉ việc hoặc bị khóa tài khoản, đồng bộ phải xử lý phù hợp chính sách dữ liệu, nhưng không xóa lịch sử ownership/audit cần thiết mà không xét yêu cầu lưu giữ.

Một **group được đồng bộ thành công** vẫn chưa bảo đảm rằng nó có người trực hỗ trợ service. Cần phân biệt owner ref, contact link và on-call integration.

## 6. Đồng bộ từ nền tảng triển khai: desired state và observed state

Đối với developer, thông tin triển khai trả lời: service có môi trường nào, phiên bản nào đang được điều phối, có lỗi sync hoặc health không và mở dashboard ở đâu.

### 6.1. Không đồng nhất các định danh

| Đối tượng | Ví dụ | Vai trò |
|---|---|---|
| **Component logic** | `component:default/checkout-api` | Một thành phần có trách nhiệm và owner rõ |
| **Environment** | `dev`, `staging`, `production` | Phân biệt mục đích và chính sách sử dụng |
| **Deployment target** | cluster, namespace, cloud account, region | Nơi triển khai cụ thể |
| **Application/workload** | Argo CD Application, Kubernetes Deployment | Đối tượng được controller quản lý |
| **Build/release** | commit SHA, artifact digest, release ID | Định danh nội dung và lịch sử phát hành |
| **Desired revision** | Revision GitOps mong muốn | Trạng thái mục tiêu |
| **Observed revision/health** | Revision đang quan sát, health theo thời gian | Trạng thái thực tế của hệ thống |

Một Component có thể triển khai ở nhiều environment/region; một repo có thể build nhiều Component; một môi trường production có thể nằm trên nhiều cluster. Vì thế connector cần **mapping tường minh** từ workload hoặc ứng dụng triển khai tới canonical Component.

### 6.2. Nguồn triển khai phổ biến

**CI/CD** thường biết lần build, artifact, kết quả test và release job. Một record “deploy job thành công” **chưa đủ kết luận workload hiện vẫn Healthy**.

**GitOps controller** thường biết ứng dụng mong muốn revision nào và trạng thái sync/health mà controller ghi nhận. Trường đó có ngữ nghĩa riêng theo công cụ và phải kèm thời điểm quan sát.

**Kubernetes/cloud inventory** có thể cung cấp namespace, workload, replicas, image, labels, annotations, endpoint và trạng thái runtime. Những trạng thái có thể thay đổi nhanh hơn metadata trong Git.

**Infrastructure as Code/provisioning** có thể cho biết component nào được cấp database, queue, storage hoặc permission; quyền được cấp không tự chứng minh ứng dụng đang dùng tài nguyên đó.

### 6.3. Cách nối workload tới Component

Có thể ưu tiên theo thứ tự:

1. **Explicit canonical ref:** workload được gắn annotation/label hoặc registration record trỏ tới entity catalog đã biết.
2. **ID từ quy trình provisioning:** workflow tạo service lưu tương quan giữa component, application ID và target.
3. **Quy tắc mapping có quản trị:** ví dụ namespace + application name + team; chỉ dùng khi tránh được va chạm.
4. **Heuristic/guess:** dựa vào tên repository, chart hoặc deployment. Đánh dấu `unverified` và yêu cầu xác nhận, không tự khẳng định mapping chính xác.

Không cho phép tự động gắn nhầm workload production của Team A vào Component của Team B chỉ vì tên giống nhau. Khi có hai ứng viên khớp, ghi **conflict** và giữ liên kết cũ đã xác minh nếu chính sách cho phép.

### 6.4. Ví dụ dữ liệu deployment động

Giả sử một integration nội bộ trả về JSON sau. Đây là **hợp đồng minh họa**, không phải schema mặc định của Backstage:

~~~json
{
  "componentRef": "component:default/checkout-api",
  "deployments": [
    {
      "environment": "staging",
      "targetId": "staging-cluster-a/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-abc123",
      "observedRevision": "commit-abc123",
      "syncStatus": "Synced",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z"
    },
    {
      "environment": "production",
      "targetId": "prod-cluster-b/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-abc123",
      "observedRevision": "commit-98f765",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z"
    }
  ]
}
~~~

Kết quả này **không chứng minh production đang gặp lỗi**. Nó chỉ cho biết controller tại thời điểm ghi nhận quan sát một revision khác desired revision trong khi health được báo Healthy. Portal nên hiển thị hai trạng thái riêng, timestamp và liên kết tới nguồn điều phối để người dùng kiểm chứng.

### 6.5. Trạng thái bị lỗi thời

Nếu connector không lấy được dữ liệu runtime trong khoảng thời gian vượt ngưỡng quy định, giao diện nên hiện **“Không rõ / dữ liệu cũ”** kèm `lastObservedAt`; không tiếp tục khẳng định “Healthy hiện tại” bằng bản ghi quá hạn.

Ngưỡng phù hợp tùy nguồn: metadata Git có thể chỉ cần cập nhật sau merge, trong khi trạng thái sync/health để xử lý sự cố cần nhịp ngắn hơn. Đừng đặt một mức freshness chung cho mọi trường.

## 7. Canonical identity và provenance: chìa khóa ghép ba nguồn

Nếu mỗi nguồn dùng một tên khác, ingestion phải giải bài toán **entity resolution**. Ví dụ:

| Nguồn | Giá trị gốc | Cần ánh xạ về |
|---|---|---|
| Git | repo `example-org/commerce-services`, path `services/checkout` | `component:default/checkout-api` |
| Group directory | external group ID `grp-001`, display name “Checkout Team” | `group:default/checkout-team` |
| GitOps | application `checkout-prod` ở cluster `prod-a` | Component `checkout-api` + target production |
| Kubernetes | `Deployment/checkout` trong namespace `commerce` | Deployment record thuộc Component đã xác minh |
| Catalog YAML | `spec.owner: group:default/checkout-team` | Quan hệ owner có thể resolve tới group |

Không phải lúc nào tên nguồn cũng trùng name catalog. Cần một tập quy tắc mapping bền vững, với **external stable ID** hoặc record kết nối được xác nhận khi có thể.

### 7.1. Quy định nguồn có thẩm quyền theo từng trường

| Field/thông tin | Nguồn ưu tiên thường hợp lý | Nguồn dùng đối soát |
|---|---|---|
| Component name, description, tags | Descriptor do service owner review | SCM/repo metadata |
| System/domain và lifecycle logic | Descriptor + taxonomy của tổ chức | Inventory, người sở hữu system |
| Owner được chỉ định | Descriptor + quy trình xác nhận ownership | Directory xác nhận group còn tồn tại |
| Group name, membership, active status | Directory provider | Contact/on-call integration |
| Repository URL/default branch | SCM provider | Descriptor link |
| Component ↔ deployment mapping | Registration/provisioning record hoặc mapping đã duyệt | Labels/annotations, GitOps, inventory |
| Desired revision | GitOps controller/deployment configuration | CI/CD release records |
| Observed revision, health/sync | Runtime/controller có timestamp | Telemetry và job history |
| Runbook, API spec | Docs-as-code hoặc registry chính thức | Link check, service owner |

**Không có “source of truth chung cho mọi metadata”.** Khi hai nguồn khác nhau, câu trả lời phụ thuộc vào ý nghĩa field: Git có thể đúng về desired config còn controller đúng về observed state.

### 7.2. Provenance theo field

Một mô hình minh họa cho dữ liệu đã chuẩn hóa:

~~~json
{
  "entityRef": "component:default/checkout-api",
  "field": "repositoryUrl",
  "value": "https://example.org/git/commerce-services",
  "source": "scm-provider",
  "sourceRecordId": "repository-415",
  "sourceRevision": "2026-12-01T08:10:00Z",
  "syncedAt": "2026-12-01T08:10:20Z",
  "verification": "authoritative"
}
~~~

Đây là cấu trúc **tùy biến để giải thích provenance**, không phải entity schema hay API mặc định của Backstage. Tổ chức có thể lưu riêng trong database đồng bộ hoặc trường metadata mở rộng. `sourceRevision` chỉ minh họa định danh phiên bản; Git thường dùng commit SHA, directory có thể dùng version/cursor và một nguồn khác có timestamp.

Nếu cần hòa giải, lưu thêm **trạng thái conflict, nguồn xung đột, người chịu trách nhiệm review và thời điểm xác nhận**. Không chỉ lưu `updatedAt` chung cho toàn entity, vì các field có tốc độ và nguồn đồng bộ khác nhau.

## 8. Chiến lược đồng bộ: sự kiện, polling, snapshot và reconcile

Các nguồn có khả năng thông báo thay đổi khác nhau. Nên kết hợp nhiều cơ chế:

| Cơ chế | Ưu điểm | Hạn chế / lưu ý | Khi dùng |
|---|---|---|---|
| **Webhook/event** | Phản ứng nhanh với thay đổi | Có thể mất, trùng, đến trễ hoặc sai thứ tự | Git push/merge, release, nhóm thay đổi nếu provider hỗ trợ |
| **Polling có cursor** | Dễ kiểm soát nhịp và retry | Tạo độ trễ, tốn API quota | Directory, SCM, deployment API |
| **Snapshot/full scan** | Phát hiện sự kiện bị bỏ sót | Tốn tài nguyên; dễ gây xóa nhầm nếu snapshot không đầy đủ | Reconciliation định kỳ |
| **Watch/stream** | Theo dõi biến động runtime | Phải xử lý reconnect, compaction, cursor lỗi | Kubernetes và nguồn thay đổi liên tục |
| **On-demand fetch** | Thông tin mới khi xem trang | Độ trễ và phụ thuộc nguồn khi truy vấn | Health, release status hoặc dữ liệu rất động |

Không có cơ chế nào lý tưởng cho mọi nguồn. Webhook có thể đánh thức pipeline; một lần snapshot định kỳ giúp kiểm tra dữ liệu có bị bỏ sót. Với runtime, hiển thị dữ liệu quan sát gần nhất và cho phép truy vấn trực tiếp nguồn khi người dùng cần mức cập nhật cao.

### 8.1. Ít nhất một lần, idempotency và thứ tự cập nhật

Trong hệ thống sự kiện, cùng một event có thể tới nhiều lần. Connector nên:

1. Xác định **event ID** và nguồn; chống xử lý trùng nếu provider có ID ổn định.
2. Dùng `sourceRecordId` và version/revision để **upsert idempotent**.
3. Không ghi đè dữ liệu mới bằng event cũ; khi không chắc thứ tự, lấy lại snapshot hiện tại từ nguồn.
4. Ghi checkpoint/cursor sau khi cập nhật thành công theo giao thức của nguồn, tránh mất sự kiện.
5. Retry có backoff và jitter cho lỗi tạm thời; tôn trọng rate limit.
6. Cách ly bản ghi lỗi schema để các entity hợp lệ khác vẫn được đồng bộ.

**Idempotency không đồng nghĩa một lần xử lý đúng nghĩa tuyệt đối.** Mục tiêu thực dụng là khi event được chạy lại, trạng thái cuối giống nhau và không tạo duplicate entity/relation.

### 8.2. Snapshot và phát hiện xóa

Nếu một connector full-scan trả thiếu 30% dữ liệu vì token hết hạn hoặc lỗi phân trang, **không được coi 30% entity bị thiếu là đã xóa**. Cần:

- Xác định scan hoàn tất mới được xử lý việc thực thể vắng mặt.
- Phân biệt `source_missing`, `source_unreachable`, `permission_denied` và `confirmed_deleted`.
- Dùng thời gian chờ/quy trình xác nhận trước khi retire một entity quan trọng.
- Đối chiếu tồn tại ở các nguồn khác: một service có thể vẫn chạy dù Git repo đã chuyển đi.
- Giữ audit và dữ liệu cần thiết theo chính sách lưu giữ trước khi xóa hẳn.

Khi group bị xóa khỏi directory, catalog cần cảnh báo **dangling owner reference** và kích hoạt chuyển ownership, không xóa toàn bộ Component do group đó từng sở hữu.

### 8.3. Version và tính nhất quán cuối cùng

Quy trình `Git merge → catalog ingestion → search indexing → trang hiển thị` thường **bất đồng bộ**. Một service mới có thể đăng ký descriptor thành công nhưng chưa tìm thấy trên UI.

Workflow self-service nên theo dõi các trạng thái có nghĩa như:

~~~text
REQUESTED -> SOURCE_CREATED -> DISCOVERING -> INGESTED
          -> REFERENCES_VALIDATED -> INDEXED -> READY

FAILED / NEEDS_REVIEW: kèm lỗi, bước có thể retry, chủ sở hữu xử lý
~~~

Đây là **state machine minh họa cho workflow IDP**, không phải trạng thái chuẩn của mọi catalog. Nên chỉ báo READY sau khi entity đã truy vấn được và những ref quan trọng giải quyết được, thay vì ngay khi Git trả kết quả thành công.

## 9. Ví dụ logic reconciliation cho ba nguồn

Giả sử pipeline nhận:

1. Git descriptor: component ref `checkout-api`, owner `checkout-team`, lifecycle `production`.
2. Directory: external ID của checkout-team tồn tại, group đang active.
3. GitOps: deployment `checkout-prod` ở production đang phục vụ image digest `sha256:abc...` và báo `OutOfSync`.

Đích đồng bộ có thể gồm một **Component**, một **Group** và một hoặc nhiều **deployment record**, với relation owner và mapping workload. Quá trình này không nên xóa owner từ Git để thay bằng tên đội on-call từ GitOps.

Pseudocode minh họa cách xử lý bản cập nhật; đây là thuật toán khái niệm, không phải implementation production:

~~~python
def reconcile_component(git_record, directory, deployments, catalog):
    component_id = resolve_canonical_component(git_record)
    validate_descriptor(git_record)

    # Owner được khai báo; directory xác minh nhóm còn tồn tại.
    owner_ref = normalize_group_ref(git_record["owner"])
    owner_state = directory.lookup(owner_ref)
    if owner_state is None or not owner_state["active"]:
        report_issue(component_id, "OWNER_NOT_VALID", owner_ref)

    # Chỉ ghi các field mà Git descriptor được xác định là nguồn chuẩn.
    catalog.upsert_fields(
        component_id,
        git_record["metadata"],
        source="git-descriptor",
        revision=git_record["commit"]
    )

    # Deployment được nối bằng mapping explicit đã xác minh.
    for deployment in deployments:
        if verified_component_mapping(deployment) != component_id:
            report_issue(component_id, "UNVERIFIED_DEPLOYMENT_MAPPING")
            continue
        catalog.upsert_deployment(
            component_id,
            deployment,
            source="deployment-controller",
            observed_at=deployment["observedAt"]
        )

    catalog.record_sync_result(component_id)
~~~

Đoạn code cho thấy **tách quyền sở hữu field**: Git cập nhật metadata thiết kế, directory xác minh group, deployment source ghi dữ liệu runtime. Phần triển khai thật cần xử lý giao dịch/upsert đồng thời, concurrency, idempotency, thứ tự version, authorization, rollback và lỗi nguồn độc lập.

### Tình huống xung đột đáng chú ý

| Tình huống | Không nên làm | Cách xử lý phù hợp |
|---|---|---|
| Git owner trỏ group đã disabled | Tự chuyển owner sang người commit cuối | Gắn trạng thái cần xác minh, tìm group nhận trách nhiệm và audit chuyển quyền |
| Git repo đổi tên | Tạo Component mới theo tên repo | Giữ canonical component ID, cập nhật URL và alias |
| GitOps báo revision cũ hơn Git HEAD | Tuyên bố deployment lỗi | Hiển thị desired/observed và thời điểm; kiểm tra chính sách release |
| Một workload khớp hai Component | Chọn ngẫu nhiên theo tên gần nhất | Cách ly mapping, yêu cầu owner xác minh |
| API Git lỗi tạm thời | Xóa các entity không đọc được | Giữ dữ liệu trước kèm stale warning, retry |
| Directory chỉ trả một phần group | Xóa toàn bộ group không thấy | Kiểm tra snapshot hoàn tất, permission và cursor |
| Workload biến mất nhưng repo vẫn còn | Tự đánh dấu Component deprecated | Phân biệt trạng thái triển khai với vòng đời service |

## 10. Chèn đồng bộ vào hành trình developer và golden path

### 10.1. Khi tạo service mới

Một golden path trong IDP có thể:

1. Developer chọn template `rest-api`, tên component, system và group owner từ directory.
2. Backend kiểm tra quyền yêu cầu, canonical ID trùng, quy tắc đặt tên, quota và policy tài nguyên.
3. Scaffolder tạo repository/module, pipeline CI/CD, tài liệu khởi đầu và `catalog-info.yaml`.
4. Git ingestion phát hiện descriptor; directory xác nhận owner; catalog tạo Component và relation.
5. Khi có deployment, controller integration kết nối workload tới Component qua mapping đã tạo.
6. Portal hiện URL entity, repo, docs, pipeline, các môi trường cùng trạng thái nguồn/độ mới.
7. Nếu registration hoặc indexing lỗi, workflow trả lỗi cụ thể và hỗ trợ retry idempotent.

**Tạo repository**, **đăng ký vào catalog** và **triển khai** là các bước riêng. Một bước thành công chưa chứng minh toàn bộ hành trình đã hoàn tất.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal as IDP Portal
    participant Git as Git/SCM
    participant IdP as Directory
    participant Cat as Catalog
    participant Deploy as Deployment Platform
    Dev->>Portal: Chọn template và owner group
    Portal->>IdP: Xác minh group/quyền theo policy
    IdP-->>Portal: Group hợp lệ
    Portal->>Git: Tạo repo + catalog descriptor
    Git-->>Portal: Source/revision
    Git-->>Cat: Event hoặc discovery
    Cat->>Git: Đọc descriptor hiện hành
    Cat->>IdP: Resolve owner reference
    Cat-->>Portal: Entity đã ingest/index
    Portal->>Deploy: Thực hiện workflow deploy được ủy quyền
    Deploy-->>Cat: Mapping, revision, trạng thái quan sát
    Portal-->>Dev: Liên kết catalog, repo, môi trường
~~~

Sơ đồ thể hiện **luồng ý tưởng**, không mô tả API sẵn có của một sản phẩm. Trong thực tế, directory entity có thể đã được ingest trước và catalog không cần gọi IdP theo thời gian thực khi đọc owner.

### 10.2. Khi tiếp nhận service có sẵn

Đối với một dịch vụ đã chạy trên Kubernetes trước khi IDP ra đời:

1. Discovery tìm workload, repo liên quan và pipeline; kiểm tra có phải cùng một Component logic không.
2. Đối chiếu với entity hiện có bằng ID, owner, alias và mapping để tránh đăng ký trùng.
3. Owner xác nhận tên, mô tả, Group, system và tài liệu.
4. Thêm descriptor hoặc nguồn đăng ký mà catalog hỗ trợ, không bắt buộc chuyển ngay sang pipeline chuẩn.
5. Xác minh relation, source freshness, deployment target và quyền truy cập.
6. Đưa các thiếu sót runbook, SLO, CI/security scan vào backlog nâng cấp theo guardrail; không tuyên bố đã đạt production readiness khi chưa có chứng cứ.

Catalog giúp **đưa hệ thống cũ vào khả năng quan sát và tìm kiếm trước**, rồi áp dụng từng phần golden path theo rủi ro và ưu tiên thực tế.

## 11. Bảo mật, quyền truy cập và chính sách dữ liệu

Đồng bộ nhiều nguồn làm tăng lượng metadata kỹ thuật có thể nhìn thấy trên portal. Cần thiết kế bảo vệ dữ liệu ngay từ đầu:

- **Credential connector:** dùng service account/token scope tối thiểu; lưu trong secret manager; có cơ chế rotate và audit, không lưu token trong descriptor hay tài liệu.
- **Webhook:** xác minh chữ ký hoặc cơ chế xác thực do provider hỗ trợ; chống replay và kiểm tra nguồn. Không tin mù quáng payload chưa xác thực.
- **API sync:** giới hạn tổ chức/repository/tenant/cluster được phép đọc; tôn trọng rate limit và kiểm soát egress.
- **Metadata nhạy cảm:** không ingest password, private key, database connection string, token, dữ liệu nhân sự riêng tư hoặc toàn bộ nội dung cấu hình chứa secret.
- **Quyền đọc catalog:** nếu dữ liệu từ nguồn phân quyền, cần thiết kế chính sách quyền cho search, trang entity, graph, facets và API; không chỉ ẩn field trong giao diện.
- **Quyền thực thi:** nhìn thấy nút `Deploy` hoặc một mapping production không cấp phép thao tác. CI/CD, IAM, provisioning và controller vẫn kiểm tra ủy quyền.
- **Chính sách lưu giữ:** định nghĩa thời gian lưu snapshot, audit và thông tin người dùng; hạn chế sao chép dữ liệu cá nhân không cần thiết.
- **Quarantine:** bản ghi không hợp lệ hoặc bị nghi giả mạo không được tự cập nhật vào các field quan trọng như owner và deployment target.

### Ranh giới tin cậy của webhook

Ngay cả khi một sự kiện Git được xác thực, nội dung thay đổi vẫn cần **schema validation và policy**. Người có quyền sửa một repository chưa chắc có quyền khai báo owner là một team khác hoặc yêu cầu kết nối tới resource production nhạy cảm. Kiểm tra quan trọng phải đặt ở hệ thống có thẩm quyền, không chỉ ở giao diện.

## 12. Vận hành pipeline đồng bộ và xử lý lỗi

Một đồng bộ đáng tin cần quan sát được **nguồn nào đang hoạt động, lần cuối thành công, bao nhiêu entity bị lỗi và vì sao**.

### 12.1. Thiết kế trạng thái connector

Có thể theo dõi các trạng thái riêng:

- `HEALTHY`: connector đồng bộ thành công trong ngưỡng phù hợp.
- `DEGRADED`: có lỗi nhưng vẫn xử lý được một phần dữ liệu.
- `STALE`: lần đồng bộ thành công cuối đã quá ngưỡng.
- `AUTH_FAILED`: credential hoặc permission không hợp lệ.
- `RATE_LIMITED`: vượt hạn mức provider, cần backoff.
- `SCHEMA_ERROR`: một số record không hợp lệ.
- `NEEDS_RECONCILIATION`: phát hiện xung đột hoặc sự kiện mất đồng bộ.

Các tên trên là **trạng thái minh họa cho hệ thống quản trị connector**, không phải enum chuẩn của Backstage. Trên trang service, có thể hiển thị nguồn và `lastSyncedAt` để người dùng biết metadata đã mới hay chưa.

### 12.2. Sổ tay chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra và hành động |
|---|---|---|
| Service mới không xuất hiện | Descriptor chưa được discovery, schema lỗi, index lag | Kiểm tra location/provider, validation, ingestion rồi search index |
| Owner hiện “unknown” | Group ref sai, directory chưa đồng bộ, tài khoản hết hiệu lực | Kiểm tra canonical group ref, connector và quy trình nhận owner |
| Một service xuất hiện hai lần | Repo đổi tên, provider trùng, namespace khác, mapping sai | Reconcile canonical ID, alias, nguồn ưu tiên; tránh xóa mù |
| Trạng thái deploy không đổi nhiều giờ | Kết nối GitOps/K8s lỗi, mapping thiếu, auth hết hạn | Xem connector health, lastObservedAt, target mapping |
| Link repository lỗi | Repo chuyển tổ chức hoặc quyền xem đổi | Đồng bộ SCM identity, cập nhật link/redirect, kiểm tra ACL |
| Nhiều entity đồng loạt “biến mất” | Snapshot không hoàn chỉnh hoặc thiếu quyền | Dừng tác vụ xóa, xác minh pagination/credential/snapshot |
| Webhook đến nhiều lần | Provider retry hoặc consumer mất ACK | Dùng event ID, source revision và upsert idempotent |
| Owner Git khác group on-call | Hai khái niệm khác nhau hoặc dữ liệu stale | Phân biệt owner chính và on-call, xác minh trách nhiệm |
| Runtime cho thấy service khác với Git | Desired/observed chưa khớp hoặc release chưa triển khai | Hiển thị riêng state với timestamp và link nguồn |

### 12.3. Quy trình sửa dữ liệu sai

Developer phát hiện owner không còn đúng và bấm **“Báo thông tin sai”** từ trang service. Portal nên tạo issue có entity ref, field, nguồn và mô tả lỗi, chỉ định nơi sửa:

1. Nếu `description`/owner declaration sai: owner mở PR chỉnh descriptor hoặc quy trình chuyển quyền.
2. Nếu Group record sai: người quản lý danh tính sửa ở directory và chờ sync có xác nhận.
3. Nếu mapping deployment sai: platform/SRE sửa quy tắc ánh xạ ở provisioning hoặc integration.
4. Sau khi nguồn chuẩn thay đổi, ingestion cập nhật, hệ thống đánh dấu issue resolved và xác minh UI.

Không nên cho phép người dùng sửa bản copy trong search index rồi coi đó là nguồn chuẩn; lần reindex tiếp theo sẽ ghi đè bản sửa tạm.

## 13. Đo hiệu quả đồng bộ dưới góc nhìn sản phẩm IDP

Các chỉ số nên phản ánh **độ tin cậy dữ liệu** lẫn **khả năng developer tìm đúng thông tin và hoàn thành công việc**.

| Chỉ số | Công thức/định nghĩa | Điều cần biết |
|---|---|---|
| **Catalog coverage** | Service hợp lệ có canonical Component / service thuộc inventory độc lập | Có bỏ sót service đang hoạt động không? |
| **Owner resolution rate** | Component có group owner resolve được và active / Component cần owner | Đầu mối trách nhiệm có dùng được không? |
| **Deployment mapping coverage** | Workload thuộc phạm vi ánh xạ đúng Component / tổng workload hợp lệ | Runtime có được kết nối với catalog không? |
| **Connector freshness** | Tỷ lệ source hoặc entity được đồng bộ trong ngưỡng theo loại dữ liệu | Dữ liệu có đủ mới để sử dụng không? |
| **Sync success/error rate** | Lần đồng bộ thành công hoặc lỗi / tổng lần thực thi | Ingestion có đáng tin không? |
| **Reconciliation backlog** | Số conflict/unresolved ref quá hạn | Bao nhiêu vấn đề metadata còn tồn đọng? |
| **Duplicate entity rate** | Entity trùng logic sau reconcile / tổng entity được kiểm tra | Identity mapping có tốt không? |
| **Time to visible** | Trung vị từ khi descriptor merge đến khi entity tìm được | Golden path có phản hồi kịp thời? |
| **Time to find owner** | Thời gian developer xác định đúng owner từ catalog | Đồng bộ tạo giá trị cho công việc không? |
| **Task success** | Tỷ lệ tác vụ tìm service/repo/deploy hoàn thành đúng trong bài thử | Trải nghiệm developer có cải thiện không? |

**Ví dụ:** inventory runtime đã loại trừ các job tạm thời và xác định **120 workload ứng dụng** trong phạm vi. Catalog ánh xạ đúng **102 workload** về canonical Component. Deployment mapping coverage bằng **102 / 120 = 85%**. Số phần tử trong mẫu số phải được định nghĩa độc lập với bản ghi đã đồng bộ, nếu không số liệu có thể bị thổi phồng.

Ngoài tỷ lệ, nên đo **độ trễ theo phân vị** (P50/P95), tỷ lệ auth failure, rate limiting, event backlog và thời gian phát hiện stale. Dữ liệu phục vụ dashboard vận hành nên phân biệt lỗi toàn connector với lỗi một entity riêng lẻ.

### Cần tránh KPI dễ gây ngộ nhận

- **Số lượng entity cao** có thể là kết quả duplicate hoặc import dữ liệu rác.
- **Tỷ lệ sync success 100%** có thể chỉ cho biết mọi request thành công, trong khi connector đang bỏ sót nhiều repository vì cấu hình scope sai.
- **Owner string đầy đủ** không đồng nghĩa owner group còn hoạt động.
- **Không có lỗi deployment** chưa chứng minh workload đang Healthy nếu nguồn quan sát đã stale.

KPI tốt cần gắn với **định nghĩa phạm vi, dữ liệu gốc độc lập và hành động cải thiện khi chỉ số xuống thấp**.

## 14. Lộ trình triển khai theo từng giai đoạn

Một platform team có thể triển khai theo hướng giảm rủi ro:

1. **Chọn use case ưu tiên:** developer cần tìm owner, repo và môi trường deploy của service production; SRE cần xem bản ghi runtime đúng target.
2. **Định nghĩa canonical entity model:** Component, Group, System, API, Resource và mapping deployment; quy định namespace, alias, lifecycle và relation.
3. **Chọn nguồn chuẩn cho từng field:** không gộp dữ liệu thiết kế, tổ chức và runtime vào một owner “mặc định”.
4. **Triển khai Git ingestion đầu tiên:** descriptor được kiểm tra qua PR, auto-discovery hoặc registration có kiểm soát, theo dõi ingestion/indexing.
5. **Tích hợp directory:** đồng bộ Group/User trong phạm vi cần thiết, xác minh owner ref, xử lý disabled group và chuyển ownership.
6. **Tích hợp một nền tảng triển khai:** ví dụ GitOps và Kubernetes ở một system pilot; chỉ map các workload có định danh đủ tin cậy.
7. **Bổ sung reconciliation và observability:** provenance, timestamp, stale warning, retry, snapshot scan, conflict queue, audit.
8. **Đưa vào golden path và onboarding legacy:** service mới tự đăng ký; service cũ có cơ chế đối chiếu identity, owner review và liên kết deployment.
9. **Kiểm thử theo tác vụ thật, rồi mở rộng:** tìm owner, repo, trạng thái production, xử lý repo đổi tên, directory đổi group; đo thời gian và độ đúng.

Không nên nhập khẩu toàn bộ tất cả repo, group, cluster trong một lần rồi mới nghĩ đến quy tắc định danh. Một pilot có metadata đúng, nguồn rõ và sửa được lỗi sẽ đem lại cơ sở vững hơn để mở rộng.

## 15. Bài tập tình huống

**Bối cảnh:** Công ty có 90 repository Git, 18 nhóm trong directory và 140 workload ở Kubernetes. Một monorepo `commerce-services` chứa ba Component. Dịch vụ `checkout-api` đã đổi team từ `old-checkout-team` sang `checkout-team`. Group cũ bị disabled, nhưng descriptor vẫn trỏ tới group cũ. Tên application GitOps là `checkout-prod`, không trùng Component name. Một webhook Git bị gửi lại hai lần; trong lần full scan gần đây, SCM API chỉ trả được 70% repository vì hết token.

**Yêu cầu:**

1. Thiết kế canonical ID và mapping để monorepo có ba Component mà không tạo bản ghi trùng.
2. Chỉ ra nguồn có thẩm quyền cho description, group active state, repo URL, owner declaration, desired revision và observed health.
3. Mô tả quy trình chuyển owner an toàn, tránh tự suy owner từ người commit mới nhất.
4. Đề xuất cách xử lý webhook trùng, API lỗi và snapshot 70% để không làm mất entity đang sử dụng.
5. Nêu cách xác minh `checkout-prod` thực sự đại diện cho `checkout-api`, không chỉ dựa vào tên.
6. Thiết kế cách hiển thị khi GitOps vẫn Healthy nhưng dữ liệu quan sát đã quá ngưỡng mới.
7. Chọn tối thiểu bốn chỉ số theo dõi đồng bộ và hai chỉ số phản ánh trải nghiệm developer.

**Gợi ý lời giải:** Ba Component có entity ref riêng, dùng chung repository ref nhưng có module path khác nhau. Description và owner declaration được owner kiểm soát trong descriptor; directory là nguồn chuẩn cho group active state; SCM provider cho repo URL; GitOps/controller cho desired/observed revision/health theo timestamp. Việc chuyển owner cần xác nhận của team nhận, cập nhật descriptor và quyền vận hành, lưu audit. Dùng event ID hoặc source revision để upsert idempotent. Không thực hiện xóa từ snapshot không đầy đủ; xác minh credential, pagination và scan completeness rồi reconcile lại. `checkout-prod` nên được gắn bằng annotation/registration mapping đã xác minh. Nếu dữ liệu quá cũ, hiện “stale/unknown” cùng `lastObservedAt`. Theo dõi coverage, owner resolution, deployment mapping, freshness, duplicate/conflict và time-to-visible, time-to-find-owner hoặc task success.

## 16. Câu hỏi tự kiểm tra

1. Vì sao một repository Git không luôn tương ứng một Component catalog?
2. Khác biệt giữa `spec.lifecycle: production`, `environment=production` và `health=Healthy` là gì?
3. Khi descriptor owner trỏ tới group không còn active, directory có thể xác nhận điều gì và phần nào vẫn phải do con người/quy trình quyết định?
4. Tại sao webhook Git không nên được coi mặc định là nguồn trạng thái cuối cùng khi event có thể đến trễ?
5. Nếu Git HEAD là commit A còn GitOps production chạy commit B, có nhất thiết là lỗi không?
6. Làm thế nào ngăn một snapshot bị lỗi làm biến mất hàng trăm entity khỏi catalog?
7. Vì sao cần provenance và timestamp **theo field**, thay vì một `updatedAt` chung?
8. Nếu một workload khớp hai Component, lý do gì không được chọn tự động Component đầu tiên?
9. Vì sao dữ liệu search index không phải là nơi sửa metadata gốc?
10. Trong workflow golden path, khi nào có thể xác nhận service đã thực sự tìm được trên catalog?
11. Những permission nào cần tách riêng khi đồng bộ group membership và hiển thị thông tin triển khai?
12. Nếu connector báo không lỗi nhưng coverage giảm, bạn nên kiểm tra thêm những gì?

## Kết luận

Đồng bộ từ **Git, hệ thống danh tính và nền tảng triển khai** giúp software catalog trở thành điểm tra cứu đáng tin về **service, owner, mã nguồn và thực tế vận hành**. Muốn vậy cần canonical identity rõ ràng, nguồn chuẩn theo từng trường, provenance, timestamp, cơ chế xử lý xung đột và hành vi an toàn khi nguồn thiếu dữ liệu hoặc mất kết nối.

Trong **Internal Developer Platform**, các luồng đồng bộ nối **service catalog với template, self-service API, golden path, guardrail, cấp tài nguyên và triển khai**. Chất lượng không được đo chỉ bằng số bản ghi đã nhập, mà bằng việc developer tìm đúng thông tin, biết thông tin có đáng tin hay không và hoàn thành công việc với ít thao tác hơn.
