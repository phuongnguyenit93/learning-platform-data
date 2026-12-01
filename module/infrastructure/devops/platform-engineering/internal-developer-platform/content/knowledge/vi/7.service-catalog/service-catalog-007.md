# Xử lý dữ liệu trùng, chủ sở hữu thiếu và thông tin đã lỗi thời

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các loại **bản ghi trùng**, **owner thiếu hoặc không hợp lệ** và **metadata lỗi thời** trong software catalog.
2. Thiết kế quy trình phát hiện, xác minh và hợp nhất entity trùng mà không làm mất mã nguồn, quan hệ, tài liệu hay lịch sử cần giữ.
3. Xây luồng xác nhận và chuyển giao **quyền sở hữu dịch vụ** khi catalog không có owner, tham chiếu group bị hỏng hoặc group đã ngừng hoạt động.
4. Đo và xử lý **độ mới của thông tin theo từng trường**, phân biệt dữ liệu không thay đổi với dữ liệu không thể đồng bộ.
5. Đưa các cơ chế làm sạch dữ liệu vào vòng đời Internal Developer Platform (IDP), bao gồm self-service, guardrail, vận hành và đo trải nghiệm nhà phát triển.

## 1. Vì sao chất lượng dữ liệu quyết định giá trị của service catalog?

Một software catalog có thể hiển thị rất nhiều service nhưng vẫn không giúp developer làm việc hiệu quả:

- Tìm **checkout-api** trả về ba bản ghi cùng tên, không biết bản nào là service production đang được duy trì.
- Một API gặp sự cố nhưng trang service ghi **owner: unknown** hoặc trỏ đến nhóm đã giải thể; không có đầu mối nhận trách nhiệm.
- Dashboard, repository và runbook trỏ đến địa chỉ cũ; người dùng mất thời gian thử các liên kết không còn dùng được.
- Trạng thái triển khai vẫn hiển thị **Healthy** từ lần đồng bộ cách đây nhiều giờ, khiến người xem nhầm là hiện tại.
- Quan hệ **dependsOn** đến những entity đã xóa, làm cho phân tích tác động thay đổi bị thiếu hoặc sai.

Các vấn đề này liên quan trực tiếp tới **khả năng tìm kiếm và hiểu hệ thống**. Catalog càng được sử dụng trong onboarding, incident response, thay đổi API và tự phục vụ tài nguyên, hậu quả của dữ liệu sai càng rõ.

Đây là bài học thuộc chương **Danh mục dịch vụ** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Trong mô-đun này, **Internal Developer Platform là sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua lộ trình chuẩn (golden path), có self-service API, guardrail và cơ chế vận hành. Chất lượng catalog là một phần của trải nghiệm sản phẩm: developer phải **tin được thông tin**, tìm được đúng đầu mối và biết cách sửa dữ liệu sai.

**Nguyên tắc:** làm sạch metadata là một **quy trình vận hành lặp lại**, không phải chiến dịch nhập liệu một lần rồi kết thúc. Các nguồn Git, hệ thống danh tính, CI/CD, cloud và Kubernetes tiếp tục thay đổi ngay sau khi catalog được tạo.

## 2. Ba nhóm vấn đề và những tình huống cần phân biệt

| Nhóm | Biểu hiện | Nguyên nhân khả dĩ | Rủi ro |
|---|---|---|---|
| **Trùng entity** | Hai record cùng chỉ tới một component logic | Hai provider ingest, import thủ công trùng với discovery, repo đổi tên | Tìm kiếm nhiễu, ownership/relations bị chia đôi |
| **Trùng tên nhưng không trùng thực thể** | Hai service cùng tên ở namespace khác | Nhiều team/scope hoặc hai loại entity khác nhau | Hợp nhất sai làm mất ranh giới hệ thống |
| **Owner thiếu** | Trường owner trống hoặc không được khai báo | Legacy onboarding, template thiếu tham số | Không có đầu mối hỗ trợ rõ |
| **Owner không hợp lệ** | Ref trỏ group không tồn tại/đã disable | Đổi tổ chức, sai namespace, group đổi tên | Khó chuyển giao trách nhiệm |
| **Owner có nhưng chưa được xác nhận** | Group tồn tại nhưng không nhận service | Tự gán owner từ repo/permission | Tạo cảm giác an toàn giả |
| **Thông tin cũ** | URL repo hoặc runbook đã chuyển chỗ | Đổi tên, thiếu đồng bộ hoặc không có owner duy trì | Không điều hướng được |
| **Trạng thái cũ** | Health hoặc revision quá hạn quan sát | Connector mất quyền, rate limit, ngừng poll | Nhầm dữ liệu cũ với trạng thái runtime hiện tại |
| **Quan hệ cũ** | API/dependency trỏ tới entity retire | Thiếu quy trình deprecation, đổi identity | Ước lượng tác động sai |

Điều quan trọng là **phân loại trước khi xử lý**:

- Hai entity cùng tên **chưa đủ** để xác định trùng logic.
- Group tồn tại trong directory **chưa đủ** để xác định đã nhận trách nhiệm.
- Metadata lâu không đổi **chưa đủ** để coi là sai: một mô tả service ổn định có thể đúng nhiều năm.
- Nguồn đang lỗi **không có nghĩa** đối tượng mà nguồn từng trả về đã bị xóa.

Hệ thống phải thể hiện được **unknown, unverified, stale, conflict** thay vì lấp khoảng trống bằng giá trị suy đoán.

## 3. Nền tảng dữ liệu: canonical identity và nguồn có thẩm quyền

Trước khi khử trùng lặp hoặc xác định owner, cần thống nhất **một bản ghi catalog đại diện cho cái gì**.

### 3.1. Định danh của Component không phải URL repository hoặc tên workload

Ví dụ:

- Repository **commerce-services** chứa hai ứng dụng **checkout-api** và **pricing-worker**: có thể cần hai Component khác nhau.
- Component **checkout-api** có Deployment tại dev, staging và production: vẫn thường là một Component logic.
- Repository **checkout-api** chuyển từ tổ chức Git cũ sang mới: một thay đổi URL chưa chắc làm thay đổi định danh Component.
- Hai team đều có service tên **gateway**: cần namespace hoặc quy ước ID để tránh va chạm.

Với mô hình Backstage, entity reference đầy đủ thường có dạng:

~~~text
kind:namespace/name

component:default/checkout-api
component:payments/gateway
component:commerce/gateway
group:default/checkout-team
resource:default/orders-db
~~~

Định danh **kind + namespace + name** hỗ trợ phân biệt entity trong catalog. Nhưng việc hai nguồn gửi cùng một ref vẫn cần xác định chúng có thực sự cùng mô tả một đối tượng hay đang tranh chấp identity.

### 3.2. Quy định source of truth theo trường

| Dữ liệu | Nguồn ưu tiên có thể chọn | Tín hiệu đối chiếu |
|---|---|---|
| Canonical Component ID | Registry/catal​og contract do platform quy định | Repo path, application mapping, alias |
| Mô tả, tags, lifecycle logic | Descriptor trong Git đã được owner review | Docs, owner review |
| Owner được chỉ định | Descriptor và quy trình xác nhận ownership | Directory, on-call và CODEOWNERS |
| Group còn tồn tại, active | Identity provider/directory | Nhóm quản lý tổ chức |
| Repository URL và default branch | SCM provider | Descriptor link, redirect |
| Deployment và observed revision | GitOps, CI/CD, Kubernetes theo ngữ nghĩa riêng | Artifact registry, telemetry |
| Runbook và API docs | Docs-as-code hoặc nguồn tài liệu chính thức | Link checker, owner review |
| Relation service–resource | Khai báo, IaC và nguồn phát hiện có provenance | Telemetry hoặc owner attestation |

Không có một **nguồn chuẩn duy nhất cho mọi field**. Git có thể đúng về owner đã được chỉ định trong descriptor; directory đúng về group active; controller triển khai đúng về trạng thái nó quan sát ở một thời điểm. Khi chúng mâu thuẫn, không nên lấy dữ liệu có timestamp lớn nhất để ghi đè tất cả.

### 3.3. Provenance và độ tin cậy

Với mỗi field hoặc liên kết quan trọng, catalog nên biết:

- **source:** dữ liệu đến từ descriptor, directory, SCM, CI/CD hay nguồn khác.
- **sourceRecordId:** khóa định danh của bản ghi gốc.
- **sourceRevision:** commit SHA, version/cursor hoặc nguồn thay đổi tương đương.
- **observedAt:** nguồn đã quan sát trạng thái lúc nào.
- **syncedAt:** ingestion lưu/nhận dữ liệu lúc nào.
- **verifiedBy / verifiedAt:** người hoặc quy trình nào xác nhận, nếu cần.
- **qualityState:** hợp lệ, đang tranh chấp, cần xác minh, lỗi thời, không rõ.

Đây là **mô hình chất lượng dữ liệu đề xuất**, không mặc nhiên là tập field chuẩn của một bản cài Backstage. Có thể lưu nó ở lớp catalog ingestion/quality service hoặc plugin riêng.

## 4. Phát hiện dữ liệu trùng: không chỉ so tên

Hãy xét danh sách kết quả:

| Entity | Source | Repo/Workload | Owner |
|---|---|---|---|
| component:default/checkout-api | Git descriptor | example-org/commerce-services/services/checkout | checkout-team |
| component:default/checkout-service | Kubernetes discovery | Deployment checkout-api ở production | commerce-team |
| component:legacy/checkout-api | Import thủ công | Repo cũ example-org/checkout-api | old-team |
| component:payments/gateway | Git descriptor | payments/gateway | payments-team |
| component:commerce/gateway | Git descriptor | commerce/gateway | commerce-team |

Ba dòng đầu **có thể** cùng một component logic đang trải qua chuyển đổi repo/owner, nhưng cũng có thể gồm một workload khác hoặc một phiên bản đã retire. Hai dòng gateway chỉ giống tên, nhiều khả năng là **hai component khác nhau**, cần giữ riêng nếu phạm vi hoạt động độc lập.

### 4.1. Nguồn gốc phổ biến của duplicate

1. **Hai nguồn ingest cùng đối tượng:** catalog-as-code và discovery cùng đăng ký service, không có quy tắc nguồn ưu tiên.
2. **Cùng repo đổi tên/di chuyển:** tên mới tạo entity mới, bản cũ vẫn còn.
3. **Monorepo:** công cụ tự tạo một Component theo repo, trong khi các team đăng ký nhiều Component con.
4. **Mapping sai deployment:** mỗi Pod, replica hoặc workload ở môi trường khác nhau bị biến thành một Component logic.
5. **Đổi namespace/canonical ID:** bản cũ chưa được retire, bản mới đã xuất hiện.
6. **Retry hoặc ingestion mất idempotency:** cùng payload được xử lý nhiều lần tạo record/quan hệ dư thừa.
7. **Đối tượng thực sự khác nhau:** hai dịch vụ trùng display name; đây là **name collision**, không nhất thiết là duplicate.

### 4.2. Phân biệt ba mức khớp

| Mức | Bằng chứng | Hành động |
|---|---|---|
| **Khớp định danh có thẩm quyền** | Cùng external immutable ID hoặc cùng registry ID được xác minh | Có thể hợp nhất nguồn về một entity theo policy |
| **Khớp nhiều tín hiệu** | Repo ID + module path + deployment mapping + owner cùng xác nhận | Đưa ra đề xuất merge, yêu cầu xác minh nếu có xung đột |
| **Khớp yếu** | Chỉ trùng tên, tag, URL tương tự hoặc chủ sở hữu | Cảnh báo ứng viên, **không tự hợp nhất** |

Một repo ID giống nhau nhưng hai module path khác nhau không chứng minh hai Component là một. Tương tự, cùng một database được hai service sử dụng không làm chúng trở thành cùng một thực thể.

### 4.3. Phát hiện theo khóa ổn định

Có thể xây một bảng ánh xạ giữa canonical entity và khóa của nguồn:

~~~text
canonicalRef                        source       sourceKey
component:default/checkout-api     git          repo:415/path:services/checkout
component:default/checkout-api     deployment   app:prod/checkout
component:default/checkout-api     import       import-record:271
component:default/pricing-worker   git          repo:415/path:workers/pricing
~~~

**sourceKey phải có namespace theo provider/tenant** để tránh trùng ID giữa các tổ chức hoặc cluster. Khi phát hiện một sourceKey trỏ tới hai canonicalRef, đây là xung đột cần xét; không nên âm thầm chọn record đến sau.

### 4.4. Thuật toán gợi ý ứng viên trùng

Một pipeline có thể:

1. Chuẩn hóa canonical ref, source ID, Git repo ID, subpath và deployment mapping.
2. Gom các bản ghi theo **khóa có tính phân biệt cao**; không gom theo display name đơn thuần.
3. So sánh các bằng chứng khác: owner xác nhận, system, API, vòng đời, lịch sử đổi tên.
4. Tách nhóm **exact/verified**, **candidate** và **unrelated**.
5. Gửi candidate mâu thuẫn tới người chịu trách nhiệm; lưu lý do và quyết định.
6. Chỉ áp merge có kiểm soát, giữ được lịch sử, quan hệ và đường dẫn cũ.

Pseudocode khái niệm:

~~~python
def classify_duplicate(left, right):
    # Hai record có cùng stable source ID đã xác minh.
    if (left.tenant == right.tenant
            and left.source_id
            and left.source_id == right.source_id):
        return "VERIFIED_SAME_SOURCE_OBJECT"

    # Cùng repo chưa đủ: monorepo có nhiều component.
    same_repo = left.repo_id and left.repo_id == right.repo_id
    same_module = left.module_path == right.module_path
    if same_repo and same_module and left.module_path:
        return "REVIEW_AS_POSSIBLE_DUPLICATE"

    # Trùng tên là bằng chứng yếu.
    if left.display_name == right.display_name:
        return "NAME_COLLISION_REVIEW"

    return "NO_MATCH_FOUND"
~~~

Hàm này **chỉ phân loại ứng viên**, không thực hiện merge, cũng không phải mã production. Hệ thống thật phải xét source namespace, sự thay đổi của external ID, quyền truy cập, các alias lịch sử, khả năng hai phiên bản logic cùng tồn tại và độ tin cậy bằng chứng.

## 5. Hợp nhất entity trùng mà không làm mất dữ liệu

Khi owner xác minh hai bản ghi cùng mô tả một Component logic, bước tiếp theo là **chọn canonical ref và chuyển các tham chiếu an toàn**.

### 5.1. Quyết định giữ bản ghi nào

Đánh giá:

- ID nào đã được dùng trong template, source code, CI/CD và service catalog lâu dài?
- ID nào có phạm vi namespace đúng quy ước, owner đã xác nhận và ít consumer phụ thuộc vào việc đổi tên hơn?
- Có URL bookmark, API refs, dependency graph, dashboards hoặc đường dẫn automated tooling nào đang dùng ID cũ không?
- Bản nào chứa dữ liệu riêng mà bản kia không có?
- Có các quyền hoặc audit liên quan cần giữ không?

**Không nhất thiết chọn bản mới nhất.** Mục đích là giữ **canonical identity ổn định** và tránh làm hỏng người dùng hoặc hệ thống đang tham chiếu.

### 5.2. Kế hoạch merge theo bước

~~~mermaid
flowchart TD
    A["Phát hiện các record có thể trùng"] --> B["Thu thập source ID và bằng chứng"]
    B --> C{"Owner xác minh cùng thực thể?"}
    C -->|Không| D["Giữ riêng, sửa naming hoặc mapping"]
    C -->|Chưa rõ| E["Đánh dấu candidate và cần review"]
    C -->|Có| F["Chọn canonical ref"]
    F --> G["Lập danh sách ref/link/quan hệ bị ảnh hưởng"]
    G --> H["Lập kế hoạch mapping, alias và migration"]
    H --> I["Thực hiện cập nhật có audit"]
    I --> J["Kiểm tra search, link, graph và workflow"]
    J --> K["Retire alias/bản ghi cũ theo policy"]
~~~

Quy trình cụ thể nên gồm:

1. **Chụp trạng thái trước thay đổi**: entity metadata, source mappings, quan hệ đến/đi, owners, URL và lịch sử quyết định.
2. **Xác minh nguồn có thẩm quyền**: tránh merge dựa vào các provider đang lỗi hoặc thiếu quyền.
3. **Lập field-level merge plan**: description từ owner; group active từ directory; repo từ SCM; deployment health từ controller; không dùng “giá trị có updatedAt lớn nhất” cho mọi field.
4. **Cập nhật inbound/outbound references**: dependency, API consumer/provider, system membership, links, bookmarks và workflow config có liên quan.
5. **Giữ alias hoặc redirect** nếu công cụ hỗ trợ, để người dùng theo đường dẫn cũ biết địa chỉ mới.
6. **Kiểm tra sau merge**: số entity logic, trang tìm kiếm, ref resolve, owner, deployment mapping và khả năng điều hướng.
7. **Retire bản ghi cũ an toàn**: chỉ khi các ref đã được cập nhật hoặc đã có cơ chế chuyển tiếp và đủ căn cứ để retire.

Trong một catalog-as-code, việc sửa descriptor hoặc nguồn mapping chuẩn nên diễn ra ở **source of truth**, thường qua pull request; không chỉ sửa một record dẫn xuất trong search index rồi coi như hoàn tất.

### 5.3. Trường hợp không nên tự merge

- Hai Component khác namespace có ranh giới trách nhiệm khác nhau dù tên trùng.
- Một monorepo tạo ra nhiều ứng dụng độc lập.
- Một service cũ và service mới đang chạy song song trong giai đoạn migration, có API hoặc hợp đồng khác nhau.
- Một Resource là database logic, Resource còn lại là cluster vật lý; chúng có quan hệ nhưng không cùng loại đối tượng.
- Không có bằng chứng liên kết source ID đáng tin hoặc owner chưa xác nhận.

Nên hiển thị “**có khả năng trùng — cần xác minh**” cùng bằng chứng và đầu mối xử lý, tránh tự chọn sai ảnh hưởng cả hệ thống.

## 6. Owner thiếu: phân biệt thiếu dữ liệu với thiếu trách nhiệm

**Owner** trong catalog là đầu mối chịu trách nhiệm cho component, thường là một **Group** ổn định. Nó có thể khác người code gần nhất, người trực ca, nhóm vận hành cluster hoặc người duyệt bảo mật.

Một số trạng thái cần tách:

| Trạng thái | Ví dụ | Ý nghĩa | Hướng xử lý |
|---|---|---|---|
| **MISSING** | Không có spec.owner | Chưa có owner khai báo | Xác định nhóm nhận trách nhiệm |
| **UNRESOLVED_REF** | group:default/checkout-old không tồn tại | Có khai báo nhưng không resolve được | Kiểm tra typo, namespace, provider, rename |
| **INACTIVE_GROUP** | Group từng tồn tại, nay disabled | Owner không còn hiệu lực theo directory | Quy trình bàn giao ownership |
| **UNVERIFIED** | Group còn active nhưng chưa xác nhận | Owner có thể bị gán nhầm | Owner attestation |
| **CONFLICT** | Git khai báo team A, hồ sơ bàn giao nói team B | Có nguồn mâu thuẫn | Xác định nguồn chuẩn, xác nhận chuyển giao |
| **TEMPORARY_STEWARD** | Nhóm tạm thời điều phối remediation | Chưa xác nhận owner chính thức | Hạn xử lý và người chịu trách nhiệm |
| **VERIFIED** | Group resolve được và nhận trách nhiệm | Owner chính được xác nhận | Định kỳ tái xác minh theo rủi ro |

Các nhãn trên là **trạng thái quản trị chất lượng minh họa**, không phải enum chuẩn của Backstage.

### 6.1. Vì sao owner không thể lấy tự động từ CODEOWNERS?

Git CODEOWNERS thường phục vụ **review mã nguồn**; quyền admin repository phục vụ **quản trị repository**; lịch on-call phục vụ **tiếp nhận sự cố**. Chúng có thể cùng một nhóm, nhưng không nhất thiết:

- SRE có thể trực thay nhiều nhóm phát triển.
- Nền tảng sở hữu CI/CD nhưng service là của team thương mại.
- Monorepo có nhiều CODEOWNERS theo thư mục, mỗi Component có owner khác nhau.
- Team vẫn còn quyền Git vì lý do lịch sử dù đã bàn giao ứng dụng.

Các tín hiệu này hữu ích để tìm **ứng viên owner**. Quyền sở hữu chính cần được xác nhận theo quy trình tổ chức.

### 6.2. Quy trình xác minh ownership

Một luồng thực dụng:

1. **Phát hiện vấn đề** từ thiếu owner, group ref không resolve được, group inactive hoặc phản hồi của người dùng.
2. **Thu thập bằng chứng** từ repo, thư mục CODEOWNERS, lịch sử thay đổi, hệ thống trực ca, system owner và lịch sử bàn giao.
3. **Đề xuất nhóm nhận trách nhiệm**, kèm lý do, phạm vi service và các việc chưa hoàn tất.
4. **Yêu cầu nhóm nhận xác nhận** và kiểm tra khả năng tiếp nhận: tài liệu, quyền repo, deploy, on-call, escalation.
5. **Cập nhật nguồn chuẩn** như catalog descriptor và quy tắc nhóm; giữ audit ai quyết định và khi nào.
6. **Xác minh kết quả**: Group tồn tại, active, nhận trách nhiệm, links và quyền vận hành đã cập nhật.
7. **Theo dõi lại** nếu nhóm đổi tổ chức, component đổi ranh giới hoặc owner đánh dấu thông tin sai.

### 6.3. Steward tạm thời không được tạo cảm giác đã có owner

Trong khi chưa xác định owner chính, tổ chức có thể chỉ định một **steward tạm thời** (ví dụ nhóm quản lý system hoặc người điều phối onboarding) để theo dõi ticket. Nhưng phải:

- Hiển thị rõ **“Owner chưa xác nhận”**, không thay bằng “platform-team” một cách âm thầm.
- Gắn người/nhóm phụ trách remediation và hạn giải quyết.
- Định nghĩa quyền hành động của steward; điều phối không đồng nghĩa có quyền deploy hoặc sở hữu ứng dụng.
- Ưu tiên rủi ro cao, nhất là service production có xử lý dữ liệu quan trọng.

Nếu mọi service thiếu owner tự rơi về platform team, catalog sẽ trông như có đủ ownership nhưng team nền tảng phải gánh trách nhiệm không thực tế và không có kiến thức vận hành cần thiết.

### 6.4. Ví dụ owner hợp lệ trong descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Xác nhận giỏ hàng và tạo đơn
  tags: [checkout, commerce]
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
~~~

Đây là đoạn khai báo Component theo mô hình Backstage. Cần có Group tương ứng và quy trình directory/provider để xác minh. **Chỉ ghi spec.owner chưa chứng minh nhóm đã tiếp nhận trách nhiệm**, cũng chưa tự đồng bộ quyền Git, deployment hay lịch trực.

### 6.5. Một quy tắc chính sách minh họa

~~~yaml
# Ví dụ quality policy riêng do platform team thiết kế.
# Không phải cú pháp policy được Backstage hỗ trợ sẵn.
catalogQuality:
  productionComponent:
    requireOwnerGroup: true
    ownerMustResolve: true
    requireOwnershipAttestation: true
    remediationPriority: high
  ownershipTransfer:
    requireIncomingTeamAcknowledgement: true
    trackAuditDecision: true
    requireAccessHandoverChecklist: true
~~~

Với service **mới** theo golden path, kiểm tra thiếu owner có thể chặn đăng ký hoặc bước readiness. Với **legacy service đang phục vụ production**, không nên xóa khỏi catalog chỉ vì thiếu owner; nên đánh dấu rủi ro, giao remediation và giữ thông tin hỗ trợ hiện có.

## 7. Thông tin lỗi thời: không phải mọi trường đều có chung hạn sử dụng

**Stale** nghĩa là dữ liệu không đủ mới theo một tiêu chí đã định. Nó **khác** với “đã xác nhận sai”:

- URL repository cũ trả 404 có thể được xác định là **broken**.
- Owner group bị vô hiệu trong directory là **invalid owner**.
- Health trạng thái “Healthy” được quan sát cách đây sáu giờ trong khi SLA freshness là năm phút là **stale**, chưa biết hiện tại Healthy hay không.
- Tài liệu kiến trúc không sửa hai năm vẫn có thể đúng nếu team đã kiểm tra lại và kiến trúc không thay đổi.

### 7.1. Phân biệt thời điểm thay đổi, quan sát, đồng bộ và xác minh

| Trường thời gian | Nghĩa | Ví dụ |
|---|---|---|
| **sourceUpdatedAt / revision** | Nguồn dữ liệu đổi lần cuối | Git commit SHA hoặc directory version |
| **observedAt** | Trạng thái runtime được quan sát lúc nào | 10:00 UTC |
| **syncedAt** | Catalog nhận/lưu bản ghi lúc nào | 10:00:30 UTC |
| **indexedAt** | Search index ghi nhận bản cập nhật lúc nào | 10:01 UTC |
| **verifiedAt** | Owner/người có thẩm quyền xác nhận tính đúng lúc nào | Ngày kiểm tra runbook |

Không nên suy `verifiedAt` từ `syncedAt`. Một connector có thể tải lại metadata cũ hằng phút nhưng **nội dung vẫn sai**. Ngược lại, một file có commit cũ nhưng được owner xác nhận còn chính xác vẫn hữu ích.

### 7.2. Freshness theo loại trường

| Nhóm dữ liệu | Chính sách kiểm tra mẫu | Khi quá ngưỡng |
|---|---|---|
| Description, tags, system | Rà soát định kỳ hoặc khi service đổi chức năng | Báo cần owner xác minh |
| Owner/group active | Đồng bộ directory và xác nhận khi đổi tổ chức | Cảnh báo owner không rõ/hết hiệu lực |
| Repo URL và path | Kiểm tra sau rename/move, link check theo lịch | Sửa source mapping/redirect |
| Runbook, docs, API spec | Link check; review khi thay đổi lớn hoặc theo policy | Báo broken/unverified, chỉ rõ người phụ trách |
| Dependency | Reconcile descriptor, IaC, API registry và telemetry có giới hạn | Mark needs-review, không xóa cạnh mù quáng |
| Deployment/health | Ngưỡng theo nhịp controller và mức quan trọng | Hiển thị Unknown/Stale kèm lần quan sát cuối |
| Search index | Theo dõi độ trễ từ ingest thành công đến index | Chẩn đoán index lag và không tuyên bố READY quá sớm |

**Các ngưỡng trong policy phải chọn theo ngữ cảnh**. Ví dụ ngưỡng năm phút cho health có thể hợp lý với một nguồn cập nhật nhanh; không nên áp nó cho tài liệu kiến trúc. Với hệ thống yêu cầu cập nhật theo giây, trang catalog có thể cần liên kết hoặc truy vấn trực tiếp nguồn runtime.

### 7.3. Tính độ mới cho một trạng thái

Giả sử thời điểm hiện tại ở cùng mốc thời gian là **10:30 UTC**. Controller báo trạng thái từ **10:00 UTC**; ngưỡng policy là **5 phút**. Độ tuổi quan sát là 30 phút, vì vậy catalog phải hiển thị **stale**:

~~~text
age = now - observedAt
isStale = age > freshnessLimit

age = 30 minutes
freshnessLimit = 5 minutes
isStale = true
~~~

Không nên kết luận deployment bị lỗi chỉ vì quan sát cũ. Trạng thái đúng để báo với người dùng là **“Không rõ trạng thái hiện tại (lần quan sát cuối 10:00 UTC)”**. Nếu controller vẫn trả health qua đường dẫn chính thức, nên mở nó để kiểm tra trực tiếp.

### 7.4. Đừng nhầm lỗi nguồn với xóa đối tượng

Full scan từ Git trả 70% repository vì hết quyền API **không phải** tín hiệu rằng 30% repository còn lại bị xóa. Directory không trả group vì token hết hạn cũng không có nghĩa group ngừng tồn tại.

Một quy trình an toàn:

1. Đánh dấu **scan incomplete/source unavailable** khi lỗi pagination, permission hoặc timeout.
2. Giữ snapshot thành công gần nhất, kèm stale warning.
3. Retry với backoff và giới hạn tốc độ; điều tra lỗi xác thực.
4. Chỉ đối chiếu vắng mặt khi đã có **snapshot hoàn chỉnh** và quy tắc xác nhận xóa phù hợp.
5. Với entity quan trọng, áp grace period và owner review trước khi retire khỏi catalog.

### 7.5. Trạng thái vòng đời và dữ liệu lịch sử

**Deprecated**, **retired**, **temporarily unavailable** và **source missing** là những khái niệm khác nhau. Một service được deprecate có thể vẫn có consumer production; một repo bị xóa có thể vẫn còn workload chạy; một workload vắng ở cluster hiện tại có thể đã chuyển sang cluster khác.

Cần có quy trình retire: kiểm tra owner, dependency, consumer, môi trường, tài liệu chuyển đổi và chính sách giữ dữ liệu trước khi xóa entity hoặc quan hệ.

## 8. Mô hình trạng thái chất lượng và hàng đợi xử lý

Để cải thiện có hệ thống, catalog nên có một **quality signal** hoặc **issue record** cho từng vấn đề, tách khỏi dữ liệu entity chính:

~~~json
{
  "issueId": "catalog-quality-842",
  "entityRef": "component:default/checkout-api",
  "kind": "OWNER_INACTIVE",
  "severity": "high",
  "state": "NEEDS_REVIEW",
  "evidence": [
    {
      "source": "identity-directory",
      "recordId": "group-104",
      "observedAt": "2026-12-01T08:00:00Z"
    }
  ],
  "proposedAction": "Confirm new owning team and update descriptor",
  "remediationOwner": "group:default/commerce-stewards",
  "detectedAt": "2026-12-01T08:02:00Z",
  "dueAt": "2026-12-05T00:00:00Z"
}
~~~

**Đây là JSON minh họa do IDP tự thiết kế**, không phải API mặc định của Backstage. `remediationOwner` là người điều phối xử lý dữ liệu, không thay cho owner chính của Component.

### 8.1. Các trạng thái issue hợp lý

~~~text
DETECTED -> TRIAGED -> NEEDS_REVIEW -> REMEDIATING -> VERIFYING -> RESOLVED
                            |                             |
                            +---- DISMISSED_WITH_REASON --+
                            |
                            +---- BLOCKED / ESCALATED
~~~

Một issue có thể bị đóng vì **false positive** nếu có bằng chứng, chẳng hạn hai Component cùng tên nhưng khác namespace và trách nhiệm. Việc đóng issue phải lưu lý do để lần quét sau không tạo đi tạo lại cảnh báo tương tự khi bằng chứng không đổi.

### 8.2. Ưu tiên theo rủi ro

| Tình huống | Mức ưu tiên gợi ý | Lý do |
|---|---|---|
| Service production quan trọng không có owner hợp lệ | **Cao** | Không xác định được đầu mối khi sự cố |
| Workload production bị gắn nhầm Component/owner | **Cao** | Có thể dẫn tới hành động sai tài nguyên |
| Dữ liệu health production quá hạn khi đang điều tra incident | **Cao** | Quyết định vận hành có thể dựa trên trạng thái cũ |
| Hai bản ghi trùng làm API consumer bị phân mảnh | **Trung bình–cao** | Phân tích tác động và tìm kiếm sai |
| Link tài liệu onboarding lỗi ở service ít sử dụng | **Trung bình** | Gây ma sát phát triển nhưng ít ảnh hưởng thời gian thực |
| Hai alias cùng nghĩa trong tag tìm kiếm | **Thấp** | Chất lượng tìm kiếm giảm, có thể xử lý theo lô |

Đây là ví dụ phân tầng; tổ chức nên có tiêu chí **criticality, môi trường, phạm vi tác động, thời gian tồn tại và tính khẩn cấp theo tác vụ**. Đừng cố gán mức severity chỉ từ một trường như lifecycle.

## 9. Thiết kế workflow sửa lỗi từ trang catalog

Một developer thấy hai trang checkout-api hoặc owner đã rời team nên có thể báo vấn đề ngay tại trang entity.

~~~mermaid
flowchart LR
    U["Developer / SRE"] -->|Báo dữ liệu sai| P["Catalog Portal"]
    P --> Q["Tạo quality issue có entity ref"]
    Q --> D{"Loại vấn đề?"}
    D -->|Trùng| M["Identity reconciliation"]
    D -->|Owner| O["Ownership attestation"]
    D -->|Stale| S["Kiểm tra source / freshness"]
    M --> V["Sửa tại nguồn chuẩn"]
    O --> V
    S --> V
    V --> I["Ingestion / validation / indexing"]
    I --> C["Xác minh entity, relations, link"]
    C -->|Đạt| R["Đóng issue có audit"]
    C -->|Chưa đạt| Q
~~~

### 9.1. Thông tin cần thu khi báo lỗi

- Canonical entity ref và URL catalog.
- Loại lỗi, field hoặc quan hệ bị nghi sai.
- Giá trị đang hiển thị, giá trị đề xuất (nếu có) và bằng chứng.
- Nguồn dữ liệu, timestamp, môi trường khi lỗi liên quan runtime.
- Người cần review và cách liên hệ phù hợp.

Không yêu cầu người dùng gửi token, mật khẩu hoặc log chứa bí mật vào form báo lỗi. Nếu issue chứa dữ liệu hạ tầng nhạy cảm, quyền đọc issue phải tương ứng với quyền nguồn.

### 9.2. Sửa tại nguồn có thẩm quyền

| Vấn đề | Nơi sửa phù hợp | Kiểm tra sau sửa |
|---|---|---|
| Mô tả/lifecycle/tags sai | Catalog descriptor hoặc metadata registry do owner quản lý | PR merge, ingestion, search index |
| Owner cần chuyển team | Quy trình owner transfer và descriptor | Group active, team nhận, quyền vận hành, audit |
| Repository đã chuyển | SCM mapping/descriptor link | Canonical repo ID, đường dẫn và redirect |
| Runbook cũ | Repository docs hoặc docs portal | Link truy cập được, nội dung đúng môi trường |
| Deployment mapping nhầm | Provisioning record hoặc controller integration | Workload thuộc đúng Component và target |
| Search hiện hai entity trùng | Identity mapping và descriptor/provider source | Một identity logic, refs/aliases và links đúng |
| Health stale | Connector/controller và freshness policy | Dữ liệu quan sát mới, provenance đúng |

Sửa trực tiếp search index chỉ là chỉnh một bản sao dẫn xuất; lần đồng bộ kế tiếp có thể ghi đè. Workflow chuẩn nên đưa người dùng tới **repository, directory hoặc integration** đang có thẩm quyền với field đó.

## 10. Guardrail trong golden path và tiếp nhận service cũ

### 10.1. Khi developer tạo service mới

Golden path có thể:

1. Kiểm tra canonical ID và alias chưa va chạm với Component đang tồn tại.
2. Dùng group picker từ directory, kiểm tra group còn active và quyền requester tương ứng.
3. Sinh descriptor có mô tả, system, owner, repository, docs và metadata tối thiểu.
4. Tạo repository, pipeline và tài nguyên bằng workflow có **idempotency key**.
5. Ingest, kiểm tra owner ref, dependency refs và index; chỉ thông báo READY khi entity truy vấn được.
6. Gắn resource và deployment vào đúng canonical Component, lưu provenance và thời điểm đồng bộ.

Ví dụ nếu requester chọn tên **checkout-api** đã được sử dụng, portal nên thông báo **“Tên service đã tồn tại”** với thông tin được phép xem và đường dẫn tới entity, thay vì tạo một service thứ hai cùng identity.

### 10.2. Khi onboarding service hiện hữu

Service cũ có thể thiếu owner và tài liệu. Cách tiếp cận thực dụng:

- **Discover:** lấy inventory từ Git, CI/CD, Kubernetes, cloud và các nguồn liên quan.
- **Match:** thử khớp canonical ID, repo/module path và deployment mapping có bằng chứng.
- **Verify:** xác nhận owner, hệ thống, vòng đời, API, runbook.
- **Register:** đăng ký entity hoặc hoàn thiện descriptor, giữ nguồn và audit.
- **Improve:** ghi backlog những chuẩn còn thiếu, như SLO, runbook hoặc CI security scan.

Không nên chặn việc **nhìn thấy service đã chạy** chỉ vì chưa đủ toàn bộ chuẩn mới. Có thể hiển thị service với chất lượng metadata “cần bổ sung” và ngăn các hành động nhạy cảm theo policy tương ứng.

### 10.3. Phân biệt kiểm tra chặn và cảnh báo

| Kiểm tra | Với service mới | Với service cũ đang chạy |
|---|---|---|
| Canonical ID trùng chưa xử lý | Chặn tạo entity trùng | Giữ hiện trạng, đưa vào remediation |
| Owner không hợp lệ | Chặn bước đăng ký/readiness theo policy | Hiển thị rủi ro cao, phân công xác minh |
| Link runbook thiếu | Có thể chặn production readiness | Gắn quality issue và kế hoạch bổ sung |
| Dữ liệu health stale | Không khẳng định đã triển khai khỏe | Hiển thị Unknown/Stale và kiểm tra connector |
| Relation không resolve | Chặn với quan hệ bắt buộc quan trọng; cảnh báo với quan hệ khác | Ghi cảnh báo có owner và điều kiện xác minh |

Guardrail cần trả lỗi **có nguyên nhân, cách sửa và đầu mối hỗ trợ**. Không nên biến dữ liệu chưa chắc chắn thành một dấu “PASS” chỉ để làm workflow đi tiếp.

## 11. Quy tắc vận hành kỹ thuật để tránh lỗi tái diễn

### 11.1. Idempotent ingestion và giới hạn nguồn

Khi cùng sự kiện Git đến hai lần, ingestion phải xử lý cùng source revision và identity mà không sinh thêm entity. Khi provider thay đổi, cần xác định **source ID**, **version**, **upsert key** và quy tắc conflict.

Đối với webhook, xác minh nguồn và tránh replay; với polling, dùng cursor/checkpoint; với full scan, chỉ xử lý deletion sau khi xác nhận hoàn chỉnh. Retry có backoff và logging, không để một record lỗi schema làm ngừng toàn bộ catalog.

### 11.2. Không dùng last-write-wins cho dữ liệu khác nghĩa

Nếu Git owner là **team A**, directory báo team A inactive và deployment labels ghi team B, ghi đè owner bằng giá trị có timestamp muộn nhất có thể sai. Cần:

1. Xác định **đang nói tới field nào**: owner chính, group active hay on-call.
2. Ghi nguồn của từng giá trị và mức tin cậy.
3. Gắn conflict cần xác minh nếu thông tin không nhất quán.
4. Chỉ chuyển owner sau khi nhóm nhận trách nhiệm xác nhận, theo policy.

### 11.3. Tách dữ liệu không xác định khỏi dữ liệu âm tính

| Trạng thái | Cách hiểu đúng |
|---|---|
| **No dependencies declared** | Descriptor chưa khai báo dependency |
| **No runtime calls observed** | Không thấy call trong cửa sổ telemetry được quan sát |
| **No dependencies exist** | Kết luận mạnh; cần bằng chứng bổ sung |
| **Owner missing** | Chưa có owner khai báo |
| **Owner invalid** | Có ref nhưng không hợp lệ theo kiểm tra |
| **Not deployed in environment** | Nguồn inventory đủ tin cậy xác nhận không có deployment |
| **Deployment status unknown** | Không đủ dữ liệu hiện hành để kết luận |

Phân biệt này rất quan trọng với tự động hóa. **Thiếu dữ liệu không đồng nghĩa bằng chứng phủ định**, nhất là khi connector hoặc quyền truy cập gặp sự cố.

### 11.4. Phân quyền nhất quán

- Chỉ người có thẩm quyền sửa descriptor/owner hoặc xác nhận merge; ghi audit.
- Quyền đọc metadata, graph, kết quả search và facets phải theo chính sách hiển thị.
- Một alias hoặc bản ghi đã retire không được làm lộ entity ẩn cho người không có quyền.
- Không đưa secret, token, connection string hoặc dữ liệu cá nhân không cần thiết vào quality issue.
- Quyền xem trang catalog không tự cho phép deploy, rollback hoặc xóa resource.

## 12. Các chỉ số để đánh giá chất lượng catalog

Vì IDP được quản lý như **một sản phẩm nội bộ**, KPI nên kết hợp chất lượng dữ liệu và hiệu quả developer hoàn thành tác vụ.

| Chỉ số | Công thức/định nghĩa | Dùng để quyết định gì? |
|---|---|---|
| **Duplicate rate** | Số Component logic có nhiều canonical candidate chưa giải quyết / tổng Component logic trong phạm vi | Có cần sửa identity/discovery? |
| **Duplicate resolution time** | Thời gian từ khi phát hiện đến khi xác minh và xử lý xong | Quy trình review có tắc nghẽn? |
| **Valid owner coverage** | Component có owner group resolve được, active và xác nhận / tổng Component cần owner | Có đầu mối chịu trách nhiệm? |
| **Owner issue age** | Tuổi trung vị/P95 của issue owner còn mở | Legacy onboarding có tiến triển? |
| **Metadata freshness coverage** | Record/field thuộc phạm vi chưa quá ngưỡng / tổng record/field có policy | Nguồn có đủ mới không? |
| **Broken reference rate** | Quan hệ trỏ target không resolve được / tổng quan hệ kiểm tra | Đồ thị có thể điều hướng? |
| **Broken link rate** | URL cần dùng bị lỗi hoặc không thể truy cập hợp lệ / tổng URL được kiểm tra | Mở docs/repo có thuận tiện? |
| **Reconciliation backlog** | Issue conflict/duplicate/stale chưa đóng, theo mức ưu tiên | Vận hành catalog đang nợ gì? |
| **Time to find owner** | Trung vị thời gian developer/SRE tìm đúng team | Catalog có giảm thao tác tìm kiếm? |
| **Task completion rate** | Người dùng hoàn thành tác vụ tìm service, tài liệu, deployment trong bài thử / tổng tác vụ | Dữ liệu có thực sự giúp ích? |

### 12.1. Ví dụ tính độ phủ owner

Inventory độc lập xác định **120 Component production** thuộc phạm vi phải có owner. Trong đó:

- **100** Component có Group active và owner đã được xác nhận.
- **12** Component có owner ref nhưng nhóm đã inactive hoặc chưa xác minh.
- **8** Component không có owner.

Vậy:

~~~text
Valid owner coverage = 100 / 120 * 100% = 83.33%
Owner not confirmed or invalid = 12 / 120 * 100% = 10%
Owner missing = 8 / 120 * 100% = 6.67%
~~~

Không được tính **112/120** là owner coverage đã được xác minh, vì 12 owner ref chưa đạt điều kiện. Những nhóm “missing”, “invalid” và “unverified” nên được phân biệt trong dashboard remediation.

### 12.2. Định nghĩa mẫu số để tránh KPI đẹp giả

- **Coverage:** dùng inventory độc lập, không chỉ đếm những entity đã vào catalog.
- **Duplicate:** tính theo **đối tượng logic** hoặc nhóm ứng viên trùng được xác minh; không lấy mọi tên trùng làm duplicate.
- **Freshness:** phân loại theo field và source, không áp một ngưỡng chung cho docs và health.
- **Resolution time:** đo từ phát hiện đến khi đã xác minh kết quả, không kết thúc chỉ vì ticket được đánh dấu Done.
- **Task success:** kiểm chứng bằng tác vụ thực của developer, tránh coi nhiều lượt click là dấu hiệu thành công.

## 13. Sổ tay vận hành xử lý ba lỗi

### 13.1. Tình huống: tìm thấy hai checkout-api

**Tín hiệu:** search trả `component:default/checkout-api` và `component:legacy/checkout-api`, đều hiển thị URL tương tự.

**Các bước:**

1. Lấy identity, nguồn ingestion, repo ID/path, deployment mapping, owners và thời điểm đồng bộ.
2. Kiểm tra đó là hai service độc lập, hai phiên bản đang tồn tại song song hay một service được nhập trùng.
3. Liên hệ owner/source steward xác nhận cùng identity logic.
4. Chọn canonical ref, lập danh sách API/dependency refs và bookmarks cần chuyển.
5. Sửa tại descriptor/provider mapping, giữ alias/redirect theo chính sách.
6. Xác minh search chỉ trả đúng thực thể logic, các link và ref vẫn dẫn tới dữ liệu cần thiết.

**Không thực hiện:** tự xóa một entity chỉ vì nó có ít trường hơn; có thể nó chứa quan hệ mà entity còn lại chưa có.

### 13.2. Tình huống: owner group đã giải thể

**Tín hiệu:** directory báo `old-checkout-team` disabled, trong Git descriptor vẫn giữ `spec.owner` cũ.

**Các bước:**

1. Gắn issue **INACTIVE_GROUP** mức ưu tiên theo criticality, hiển thị Owner cần xác minh.
2. Tra team quản lý system, CODEOWNERS, on-call và lịch sử bàn giao để tạo đề xuất.
3. Yêu cầu `checkout-team` xác nhận nhận service, kèm danh sách quyền repo, CI/CD, deploy và on-call.
4. Sau xác nhận, cập nhật source of truth và quyền liên quan, lưu audit.
5. Kiểm tra group ref resolve, trang service hiển thị đầu mối đúng và không còn owner cũ ở các workflow quan trọng.

**Không thực hiện:** đổi `spec.owner` sang platform team chỉ để hệ thống hết cảnh báo.

### 13.3. Tình huống: trang catalog báo Healthy từ hôm qua

**Tín hiệu:** health record có `observedAt` quá ngưỡng nhưng `healthStatus` vẫn là Healthy.

**Các bước:**

1. Hiển thị **Unknown/Stale**, thời điểm quan sát cuối và nguồn controller.
2. Kiểm tra connector credentials, API quota, polling/watch, queue backlog và target mapping.
3. Khôi phục sync, tránh xóa entity do nguồn mất kết nối.
4. So sánh trạng thái mới với nguồn runtime; cảnh báo người trực nếu hệ thống thực tế có lỗi.
5. Ghi nguyên nhân, thời gian phục hồi và điều chỉnh giám sát connector khi cần.

**Không thực hiện:** tự chuyển status sang Unhealthy mà không có bằng chứng; stale thể hiện **thiếu thông tin hiện hành**, không phải kết luận về tình trạng hệ thống.

## 14. Lộ trình cải thiện chất lượng trong một IDP

Platform team có thể triển khai theo các giai đoạn:

1. **Chọn tập service trọng tâm:** ưu tiên production và các system có nhu cầu onboarding/sự cố cao.
2. **Chuẩn hóa canonical ID và source ownership:** quy định đúng một Component logic, alias, repo/module path, deployment mapping.
3. **Thống nhất các trạng thái dữ liệu:** missing, invalid, unverified, stale, conflict và verified; kèm severity và owner remediation.
4. **Thêm kiểm tra cơ bản trong CI/ingestion:** schema, ref resolve, owner group active, link quan trọng, event idempotency và kiểm tra trùng source ID.
5. **Dựng hàng đợi xử lý:** báo lỗi từ portal, phân công, review, sửa source, xác minh kết quả và ghi audit.
6. **Áp freshness theo field:** directory, metadata khai báo, docs và runtime có chu kỳ phù hợp; connector lỗi phải thể hiện Unknown/Stale.
7. **Kết nối golden path:** tạo service mới phải có owner hợp lệ, identity không trùng, docs tối thiểu và mapping tài nguyên tự động.
8. **Tiếp nhận legacy từng đợt:** owner review, identity reconciliation, cập nhật metadata, rồi cải thiện readiness thay vì loại bỏ service khỏi catalog.
9. **Đo giá trị thực:** owner coverage, duplicate backlog, link/ref quality, time-to-find-owner và tỷ lệ developer hoàn thành tác vụ.

Một catalog đáng tin thường bắt đầu bằng **ít quy tắc rõ ràng, có người duy trì và tự động kiểm tra được**, thay vì hàng trăm trường bắt buộc nhưng không ai xác minh.

## 15. Bài tập thực hành: làm sạch catalog của hệ thống Commerce

**Bối cảnh:** tổ chức có 150 Component, trong đó một số service mới được tạo bằng template, còn lại được tiếp nhận từ hệ thống cũ.

- `checkout-api` xuất hiện ở hai namespace khác nhau; một bản lấy từ Git, một bản từ Kubernetes discovery.
- Git repository đã chuyển từ `old-org/checkout` sang `new-org/commerce-services/services/checkout`.
- Group `legacy-commerce` đã bị disabled; CODEOWNERS gợi ý `checkout-team`, nhưng nhóm này chưa xác nhận tiếp nhận.
- `orders-db` có một dependency ref chưa resolve được sau khi đổi namespace.
- Runbook checkout trả 404; dashboard hoạt động nhưng deployment health có timestamp cách hiện tại hai giờ.
- Full scan Git gần nhất chỉ hoàn thành 60% do API rate limit.

**Yêu cầu:**

1. Phân loại các vấn đề thành **duplicate candidate, ownership, stale, broken link, broken reference và connector failure**.
2. Chỉ ra bằng chứng cần có trước khi quyết định hai bản ghi checkout-api là một Component logic.
3. Chọn canonical ID và mô tả cách chuyển alias, liên kết và dependency an toàn.
4. Thiết kế quy trình chuyển owner từ `legacy-commerce` sang nhóm mới, phân biệt người đề xuất và người xác nhận.
5. Đề xuất cách xử lý runbook 404, dependency không resolve và health stale. Nêu dữ liệu nào cần cập nhật tại nguồn.
6. Giải thích vì sao **không được xóa** 40% repository không xuất hiện trong lần full scan bị lỗi.
7. Xác định hai guardrail cho service mới và hai chính sách remediation cho legacy service production.
8. Chọn ít nhất ba KPI chất lượng dữ liệu và hai KPI trải nghiệm developer.

**Gợi ý lời giải:** cần đối chiếu repo stable ID, module path, mapping deployment, API refs và owner review trước khi merge. Giữ một canonical ref đã thống nhất, cập nhật inbound references, source mapping và redirect cũ; không chọn dựa vào tên trùng. Group mới phải xác nhận quyền sở hữu và nhận bàn giao quyền repo, triển khai, on-call; CODEOWNERS chỉ là bằng chứng. Runbook sửa ở docs source, resource ref sửa ở descriptor/IaC mapping, health stale xử lý ở controller/connector và hiển thị Unknown kèm timestamp. Full scan không hoàn chỉnh không có quyền đánh dấu entity vắng mặt là deleted. Có thể đo valid-owner coverage, duplicate backlog, freshness, broken-ref rate, time-to-find-owner và task completion.

## 16. Câu hỏi tự kiểm tra

1. Hai entity có cùng tên nhưng thuộc hai namespace khác nhau có chắc chắn là duplicate không?
2. Vì sao repo ID và module path thường có giá trị hơn display name khi tìm duplicate candidate?
3. Trong monorepo, thao tác “gộp tất cả Component cùng repo thành một” có thể gây hậu quả gì?
4. Các quan hệ và tài liệu nào cần kiểm tra sau khi đổi canonical entity ref?
5. Owner missing, owner unresolved và owner inactive khác nhau ra sao?
6. Vì sao CODEOWNERS hoặc lịch on-call không đủ làm bằng chứng owner kỹ thuật chính thức?
7. Steward tạm thời có được hiển thị là owner đã xác nhận không? Vì sao?
8. Một health record có thời điểm quan sát cũ nhưng vẫn ghi Healthy nên được hiển thị thế nào?
9. Khi nào metadata không thay đổi lâu nhưng vẫn không nên coi là stale?
10. Vì sao timestamp của lần sync thành công không tương đương với thời điểm owner xác minh nội dung?
11. Nếu một full scan từ nguồn chỉ trả được một phần dữ liệu, vì sao không được tự xóa những record vắng mặt?
12. Có thể dùng last-write-wins cho tất cả field metadata không? Cho ví dụ phản chứng.
13. Vì sao số lượng entity tăng hoặc owner string coverage cao chưa chứng minh catalog có chất lượng?
14. Những bước nào trong golden path giúp ngăn ba lỗi duplicate, thiếu owner và thông tin cũ tái diễn?

## Kết luận

Dữ liệu trùng, owner thiếu và metadata lỗi thời là ba nguyên nhân phổ biến khiến software catalog khó sử dụng và mất độ tin cậy. Giải pháp cần kết hợp **canonical identity ổn định**, đối chiếu nguồn có thẩm quyền, **xác minh ownership**, độ mới theo từng loại dữ liệu và một workflow sửa lỗi có người chịu trách nhiệm, bằng chứng và audit.

Trong **Internal Developer Platform**, chất lượng catalog ảnh hưởng trực tiếp tới khả năng **tìm service, dùng template, tự cấp tài nguyên, triển khai theo golden path và vận hành an toàn dưới guardrail**. Dữ liệu đáng tin không có nghĩa catalog không bao giờ gặp lỗi; nó có nghĩa người dùng **nhìn thấy được mức độ chắc chắn, biết ai có thể sửa và có thể tiếp tục công việc mà không dựa vào những thông tin giả chính xác**.
