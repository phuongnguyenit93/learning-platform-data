# Quản lý trạng thái công cụ IaC, khóa thao tác và quyền truy cập

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ cho phép lập trình viên tạo dịch vụ, yêu cầu tài nguyên và triển khai qua service catalog, template và self-service API. Platform team sở hữu quy trình cấp phát, chính sách bảo vệ, vận hành và trải nghiệm nhà phát triển.

## 1. Bài toán: hai yêu cầu cùng sửa một môi trường

Nhóm **commerce** tạo môi trường staging cho dịch vụ **checkout-api** qua developer portal. IDP dùng Terraform để cấp phát một kho lưu trữ, quyền truy cập và một số tài nguyên mạng. Sau đó xảy ra chuỗi sự kiện:

1. Pipeline A đang thay đổi network policy và chạy bước apply.
2. Cùng lúc, pipeline B nhận yêu cầu tăng kích thước một tài nguyên trong cùng tập hạ tầng.
3. Một platform engineer mở máy cục bộ để sửa lỗi và chuẩn bị chạy lệnh Terraform thủ công.
4. Một đợt apply bị gián đoạn do runner mất kết nối trước khi trả kết quả đầy đủ.

Nếu cả ba thao tác có thể ghi vào cùng trạng thái IaC mà không phối hợp, **mỗi bên có thể lập kế hoạch trên một bức tranh khác nhau của hạ tầng**. Kết quả có thể là ghi đè trạng thái, tạo trùng tài nguyên, kế hoạch lỗi thời hoặc không còn biết tài nguyên nào thực sự đang được quản lý.

Vấn đề càng nghiêm trọng khi tệp trạng thái chứa định danh cloud, thông số kết nối hoặc dữ liệu nhạy cảm. Một người có quyền xem service catalog không nên đương nhiên có quyền tải toàn bộ trạng thái Terraform hoặc dùng quyền của runner để xóa tài nguyên production.

Ba năng lực phải được thiết kế cùng nhau:

- **Quản lý trạng thái IaC:** lưu và đối soát thông tin về tài nguyên đã quản lý theo cấu hình, phiên bản và môi trường.
- **Khóa thao tác:** phối hợp những tác vụ có thể xung đột, ngăn chúng đồng thời thay đổi trạng thái hoặc tài nguyên không an toàn.
- **Kiểm soát quyền truy cập:** xác định ai có thể yêu cầu, xem, lập kế hoạch, phê duyệt, áp dụng, mở khóa, sao lưu hay phục hồi trạng thái.

Đối với một IDP, đây là phần **hạ tầng điều khiển (control plane)** của sản phẩm tự phục vụ. Developer sử dụng capability từ catalog; nền tảng chịu trách nhiệm cho tính toàn vẹn, đồng thời phải giải thích được vì sao một operation đang chờ khóa hoặc không được cấp quyền.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt cấu hình mong muốn, trạng thái IaC, trạng thái thực, plan và dữ liệu catalog.
- Thiết kế remote state backend có phân vùng, sao lưu, mã hóa và kiểm soát truy cập.
- Giải thích lock scope, lock lifetime, timeout, lỗi đồng thời và quy trình phục hồi khóa bị kẹt.
- Phân tách quyền developer, automation, runner, backend state, cloud provider và break-glass operator.
- Xây workflow plan/approval/apply gắn với phiên bản state và request.
- Đặt quy tắc cho secret, state migration, import, drift, xóa tài nguyên và sự cố một phần.
- Đo độ tin cậy của IaC operations và trải nghiệm nhà phát triển.

## 2. Hiểu đúng các loại trạng thái

Trong hạ tầng khai báo, từ “state” xuất hiện ở nhiều lớp. Nếu trộn lẫn chúng, hệ thống dễ đưa ra kết luận sai.

| Lớp | Nội dung | Nguồn hoặc nơi lưu | Lưu ý |
|---|---|---|---|
| **Desired configuration** | Tài nguyên mong muốn theo contract, policy và module IaC | Git, platform API, registry | Là ý định được khai báo |
| **IaC state** | Quan hệ giữa địa chỉ resource trong IaC và đối tượng đã quản lý, cùng thuộc tính do provider theo dõi | Backend state | Có thể chứa dữ liệu nhạy cảm; không phải bằng chứng mọi thứ đã sẵn sàng |
| **Observed actual state** | Tài nguyên hiện tại trên cloud, cluster hoặc managed service | API của backend | Có thể thay đổi ngoài IaC |
| **Plan** | Dự báo các thao tác cần làm từ cấu hình và thông tin state/refresh tại thời điểm lập kế hoạch | IaC runner, artifact có kiểm soát | Có thể lỗi thời; không phải trạng thái đã áp dụng |
| **Operation state** | Tiến trình của một lần validate, plan, apply, verify | Workflow engine / operation store | Phục vụ retry, audit, hỗ trợ |
| **Service catalog projection** | Dịch vụ, owner, environment, resource references và tình trạng hiển thị | Catalog/inventory | Có thể đồng bộ chậm so với backend |

**Terraform state** giúp công cụ biết một địa chỉ như `module.object_store.bucket` tương ứng với resource nào đã được tạo trong thực tế. State còn lưu metadata và các thuộc tính do provider quyết định. Nó không phải một danh sách “resource tồn tại” độc lập với cấu hình, cũng không phải cơ chế phân quyền cloud.

**Desired state** có thể thay đổi khi developer sửa một manifest. **Actual state** cũng có thể thay đổi vì autoscaling, sự cố backend hoặc sửa trực tiếp ngoài luồng. **Plan** phụ thuộc cách công cụ đối chiếu chúng ở một thời điểm cụ thể.

Không nên tuyên bố rằng “state không đổi” nghĩa là “hạ tầng không đổi”: có thể xuất hiện **drift**. Ngược lại, một lần `terraform apply` kết thúc thành công không tự động chứng minh ứng dụng đã đạt SLO, DNS đã phân giải hoặc IAM policy có hiệu lực ở mọi nơi.

### State khác với mã IaC và dependency lock

Có ít nhất ba loại “khóa” cần phân biệt:

- **State lock:** khóa hoạt động đối với state backend trong một thao tác để giảm nguy cơ ghi đồng thời.
- **Pipeline/resource lock:** khóa ở workflow/IDP để ngăn những operation xung đột về cùng environment, logical resource hoặc shared dependency.
- **Provider dependency lock:** tệp như `.terraform.lock.hcl` của Terraform ghim phiên bản/đặc điểm provider dùng khi init; **không** ngăn hai apply chạy đồng thời.

Việc một repository có `.terraform.lock.hcl` không chứng minh hệ thống đã bảo vệ concurrency trên state.

## 3. State chứa gì và vì sao phải bảo vệ?

State thường bao gồm:

- Địa chỉ logic của resource trong module, ví dụ `module.storage.some_resource`.
- Provider resource ID và một số thuộc tính/metadata dùng để theo dõi.
- Thuộc tính và outputs đã được công cụ ghi nhận, có thể gồm endpoint, tên tài nguyên, cấu hình mạng, chính sách hoặc dữ liệu kết nối.
- Metadata phục vụ phiên bản hóa và quản lý state, tùy loại backend/công cụ.

**Tệp state và saved plan có thể chứa bí mật ở dạng rõ**, dù biến đầu vào hoặc output được đánh dấu `sensitive` trong giao diện. Cờ `sensitive` hỗ trợ hạn chế hiển thị ở một số nơi; nó không biến state thành một secret manager hay bảo đảm dữ liệu được mã hóa độc lập.

Do đó, một **state backend** phải được xem là hệ thống dữ liệu đặc quyền cao, với chính sách truy cập tương xứng mức thông tin có thể chứa.

### Các đường rò rỉ thường gặp

| Đường đi | Tình huống | Biện pháp kiểm soát |
|---|---|---|
| Repository | Commit nhầm `terraform.tfstate` hoặc bản backup | Không lưu state vào Git; có kiểm tra secret và file ignore phù hợp |
| CI artifacts | Upload toàn bộ plan/state cho mọi thành viên xem | Kho riêng, TTL, encryption và ACL hẹp |
| Logs | In `terraform output`, `state pull` hoặc full JSON plan | Lọc trường nhạy cảm và hạn chế verbose logging |
| Chia sẻ debug | Gửi file state qua email/chat khi xử lý sự cố | Kênh hỗ trợ được phê duyệt, trích dữ liệu tối thiểu |
| Backup | Snapshot không được phân quyền như dữ liệu gốc | Đồng bộ chính sách, rotation và retention bảo vệ |
| State history | Phiên bản state cũ chứa credential từng bị lộ | Đánh giá lịch sử, thu hồi/rotate secret và xử lý retention phù hợp |
| Permissions | Cho mọi developer quyền đọc state production | RBAC/ABAC theo môi trường và tác vụ cần làm |

Ngăn rò rỉ từ đầu bằng **workload identity, credential ngắn hạn và secret references** sẽ giảm rủi ro, nhưng không bảo đảm state hoàn toàn không chứa dữ liệu nhạy cảm. Cần kiểm tra module và provider outputs thực tế.

## 4. Remote state backend: một khả năng nền tảng được quản lý

Ở máy cá nhân, Terraform có thể dùng local state. Với IDP nhiều người dùng và nhiều automation, state nên đặt ở **remote backend có kiểm soát** hoặc cơ chế lưu trữ tương đương của nền tảng IaC được vận hành.

Một thiết kế backend cần trả lời được:

1. **Tính nhất quán:** có đảm bảo phù hợp cho thao tác đọc/ghi state và concurrency không?
2. **Locking:** backend có hỗ trợ state locking không, thông qua cơ chế nào, có giới hạn gì?
3. **Durability:** state có versioning/backup và phục hồi khi mất dữ liệu không?
4. **Confidentiality:** state được mã hóa khi lưu và truyền, ai quản lý khóa?
5. **Authorization:** ai đọc, ghi, liệt kê, tải snapshot, xóa hoặc phục hồi?
6. **Audit:** có biết principal nào truy cập state, phiên bản nào bị thay đổi không?
7. **Isolation:** state dev/staging/prod và team khác nhau có được tách không?
8. **Recovery:** nếu backend mất kết nối hoặc khóa bị kẹt, ai làm gì và sau bao lâu?
9. **Retention:** cần giữ phiên bản nào, trong bao lâu, xóa ra sao theo chính sách?
10. **Ownership:** team nào vận hành backend, hỗ trợ sự cố và thực hiện thay đổi cấu hình?

Một vài hệ thống dùng object storage kèm cơ chế lock, một số dùng dịch vụ quản lý state chuyên dụng. **Không phải backend nào cũng hỗ trợ locking giống nhau**, và không thể suy ra chỉ cần đặt state ở remote storage là đã tránh được mọi tranh chấp.

### Tách backend state theo miền sở hữu

Ví dụ quy ước **logic** cho state key, không phải đường dẫn thực bắt buộc:

~~~text
state/
  billing/
    dev/
      invoice-api/
        network.tfstate
        storage.tfstate
    staging/
      invoice-api/
        network.tfstate
        storage.tfstate
    prod/
      invoice-api/
        network.tfstate
        storage.tfstate
  shared/
    prod/
      network-gateway.tfstate
~~~

Ví dụ nhằm diễn tả partition, **không có nghĩa mọi resource nên có một state riêng**. Chia quá nhỏ có thể tạo thêm nhiều đồ thị phụ thuộc và khả năng thiếu nhất quán giữa các state. Gộp quá lớn khiến một lần plan/apply ảnh hưởng nhiều dịch vụ, lock contention tăng và blast radius lớn.

Một nguyên tắc thường hữu ích: **ranh giới state nên tương ứng với miền ownership, vòng đời và quyền thay đổi**. Ví dụ, shared gateway có thể được vận hành trong state riêng do platform networking quản lý, không đặt vào state của từng ứng dụng consumer.

### Workspace không phải ranh giới bảo mật tự đủ

Terraform workspaces hoặc các cơ chế environment tương tự có thể giúp tách state theo ngữ cảnh, nhưng **workspace không tự tạo phân quyền cloud và state backend độc lập**. Nếu cùng một principal có quyền đọc mọi workspace và deploy mọi account, chọn workspace khác không bảo vệ production khỏi staging.

Cần kiểm soát riêng backend access, cloud provider credentials, account/project/region và policy ở control plane.

## 5. Chọn kích thước state và quản lý phụ thuộc

Một state lớn có thể chứa cả VPC, compute, database và storage của nhiều team. Khi một team sửa một field nhỏ, toàn bộ workflow phải chờ state lock và có thể nhìn thấy hoặc tác động tới các resource ngoài phạm vi của họ.

Ngược lại, chia thành quá nhiều state có thể gây:

- Nhiều lần apply và trạng thái một phần giữa các hệ thống.
- Khó quản lý thứ tự phụ thuộc và vòng đời xóa.
- Nhiều output/reference xuyên state, dễ lộ thông tin hoặc trở nên lỗi thời.
- Khó bảo đảm hai consumer cùng hiểu trạng thái của shared resource.

### Ma trận lựa chọn ranh giới

| Cách chia | Lợi ích | Nguy cơ | Khi cân nhắc |
|---|---|---|---|
| Một state cho toàn tổ chức | Đồ thị tài nguyên tập trung | Blast radius, lock contention, quyền rộng | Thường quá lớn cho IDP nhiều team |
| Một state cho môi trường lớn | Tách dev/staging/prod | Nhiều service vẫn tranh cùng state | Hạ tầng có ownership tập trung |
| Một state theo service/environment | Quyền, lifecycle và audit gần owner | Shared dependencies cần tham chiếu riêng | Service tự phục vụ tương đối độc lập |
| State riêng cho shared platform capability | Kiểm soát thành phần dùng chung | Phải quản lý contract giữa các state | Network, identity, shared data platform |
| State rất nhỏ theo từng resource | Thay đổi cô lập | Quá nhiều state, coordination phức tạp | Khi cần độc lập thật sự về vòng đời/quyền |

**Không dùng state output tùy ý làm API sản phẩm lâu dài.** Hãy công bố những output cần thiết qua contract của platform và service catalog, với resource references và authorization rõ ràng. Direct state access để lấy ID tài nguyên khác có thể vô tình cấp quyền đọc dữ liệu state vượt nhu cầu.

### Ranh giới state và giới hạn lock khác nhau

Một state lock thường bảo vệ **một state đang được công cụ thao tác**. Hai state khác nhau vẫn có thể cùng sửa **một shared cloud resource** do cấu hình sai ownership, và hai lock độc lập sẽ không ngăn họ tranh chấp.

IDP vì vậy cần thêm:

- Registry về **logical resource owner** và implementation.
- Quy tắc **một nguồn desired state chính thức** cho từng thuộc tính quản lý.
- Khóa hoặc hàng đợi operation ở cấp resource/shared dependency khi có yêu cầu.
- Kiểm tra overlap khi thay đổi mapping hoặc import tài nguyên.

## 6. State locking hoạt động thế nào?

Một cơ chế lock thích hợp ngăn các operation không tương thích cùng thao tác lên một state đang thay đổi. Khi backend hỗ trợ locking, Terraform có thể tự khóa state trong các lệnh cần thao tác trạng thái; mức độ và cách triển khai phụ thuộc backend.

~~~mermaid
sequenceDiagram
    participant A as Runner A
    participant B as Runner B
    participant L as State Backend/Lock
    participant C as Cloud Provider
    A->>L: Yêu cầu lock(state=invoice-prod)
    L-->>A: Lock acquired, lock ID
    B->>L: Yêu cầu lock cùng state
    L-->>B: Locked / retry theo timeout
    A->>C: Apply các thay đổi
    C-->>A: Resource results
    A->>L: Ghi state mới
    A->>L: Release lock
    B->>L: Thử lock lại
    L-->>B: Lock acquired
    B->>L: Refresh/replan theo state mới
    B->>C: Apply nếu được duyệt và còn hợp lệ
    B->>L: Release lock
~~~

Diễn giải cần lưu ý:

- **Lock không phải kế hoạch:** một plan được tạo trước khi lock được giải phóng có thể lỗi thời sau khi một operation khác cập nhật state.
- **Lock không bao trùm mọi thứ:** sửa trực tiếp qua cloud console có thể bypass state lock; shared resource thuộc hai state cũng có thể xung đột.
- **Lock không thay thế IAM:** có được khóa không đồng nghĩa người chạy lệnh có quyền tạo/xóa resource ở provider.
- **Lock không bảo đảm rollback:** nếu apply đã tạo một phần resource rồi lỗi, khóa chỉ phối hợp thao tác state; việc phục hồi phụ thuộc workflow và provider.
- **Lock có thể bị mất hoặc kẹt:** lỗi mạng, crash runner hoặc backend outage cần có quy trình xử lý, không tùy tiện bỏ khóa.

### Cảnh báo về tắt khóa

Một số lệnh/tool cung cấp cách tắt state locking. Trong workflow sản xuất, IDP nên **không cho phép bypass lock như một lựa chọn self-service**. Nếu thực sự cần thao tác khẩn cấp, phải có quy trình vận hành được duyệt, xác minh sự vắng mặt của writer đang chạy và khả năng phục hồi.

Trong Terraform, tùy chọn `-lock=false` tồn tại ở một số lệnh nhưng **không nên dùng như cách sửa lỗi lock contention**. Việc “cho nhanh” có thể khiến state bị ghi đồng thời.

## 7. Ba lớp phối hợp concurrency trong IDP

State lock của IaC thường chỉ là lớp bảo vệ cuối cùng. Một IDP nên tổ chức concurrency ở ba mức:

| Lớp | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| **Workflow/operation lock** | Hai yêu cầu trùng hoặc xung đột cùng service/environment | Không đồng thời scale và delete cùng environment |
| **IaC backend state lock** | Các writer vào cùng state | Chặn hai Terraform apply tranh nhau ghi state |
| **Provider/resource ownership guard** | Tranh chấp ngoài một state hoặc thao tác trực tiếp | Chặn hai controller quản lý cùng gateway |

Một **operation lock** có thể là hàng đợi theo environment/resourceRef, với lease, TTL, heartbeat và fencing token nếu kiến trúc cần bảo vệ trước worker cũ. Không nên gọi chung mọi kiểu “lock” nếu chúng có ngữ nghĩa và bảo đảm khác nhau.

### Ví dụ hai yêu cầu đến gần nhau

~~~text
09:00  Developer A yêu cầu tăng maxReplicas.
09:01  Developer B yêu cầu đổi storage class.
09:02  IDP ghi cả hai request, phát operation IDs riêng.
09:03  Resolver thấy cả hai thay cùng environment.
09:04  Operation A lấy quyền xử lý, tạo plan và apply.
09:05  Operation B ở trạng thái Queued/WaitingForLock.
09:08  A hoàn tất, state và inventory lên generation mới.
09:09  B được phép lập plan mới từ state/generation mới.
09:10  B trình preview hiện tại, xin approval nếu có replace.
~~~

**Không nên áp dụng lại plan B được tạo từ state cũ** nếu A đã thay đổi điều kiện nền. Nếu người dùng B đã phê duyệt một plan trước đó, approval phải gắn với đúng plan và bị invalidate khi thay đổi làm plan không còn tương đương.

### Khi nào có thể chạy song song?

Hai operation trên **state và resource ownership độc lập**, không có dependency trực tiếp, có thể chạy song song. Ví dụ, tạo cache dev cho service A và tạo database staging cho service B có thể độc lập nếu quota, provider API rate limits và các tài nguyên chia sẻ vẫn cho phép.

Cần phân biệt **khả năng đồng thời an toàn** với **giới hạn concurrency để bảo vệ hiệu năng**. Provider rate limit hoặc số runner tối đa có thể khiến yêu cầu phải xếp hàng dù hai state độc lập.

## 8. Luồng an toàn từ request đến plan và apply

Một golden path cho IDP có thể thực hiện theo chuỗi sau:

~~~mermaid
flowchart TD
    A["Request từ Portal / API / Git"] --> B["AuthN/AuthZ + xác định service/owner"]
    B --> C["Validate schema, policy, quota"]
    C --> D["Resolve state key + module/implementation version"]
    D --> E["Đưa operation vào hàng đợi theo scope"]
    E --> F["Lấy workflow lock"]
    F --> G["Init và đọc remote state có kiểm soát"]
    G --> H["Refresh/plan dưới state lock nếu backend hỗ trợ"]
    H --> I["Phân tích tác động + chi phí + policy"]
    I -->|Cần duyệt| J["Approval gắn với đúng plan digest"]
    I -->|Bị từ chối| X["Rejected / Blocked"]
    I -->|Tự động| K["Kiểm tra điều kiện apply"]
    J --> K
    K --> L["Apply đúng artifact đã duyệt"]
    L --> M["Observe actual state + verify"]
    M --> N["Cập nhật inventory, catalog, audit"]
    N --> O["Release workflow lock"]
~~~

Sơ đồ trình bày **các bước logic**, không có nghĩa giữ state lock liên tục trong suốt thời gian đợi approval. Thực tế, một workflow có thể:

1. Lấy operation lock để bảo vệ thứ tự yêu cầu.
2. Lấy state lock khi tạo plan, rồi release sau plan.
3. Chờ approval trong khi các yêu cầu khác có thể đến.
4. Khi apply, kiểm tra lại revision/state/policy, lấy lock cần thiết và xác nhận plan còn hợp lệ.
5. Áp dụng đúng plan được duyệt hoặc yêu cầu tạo/duyệt lại nếu plan đã stale.
6. Verify trạng thái thực, cập nhật operation và thả workflow lock.

**Không giữ lock backend hàng giờ chỉ để chờ một người phê duyệt.** Làm vậy gây contention và rủi ro khóa bị kẹt. Nếu workflow cần tuần tự hóa thay đổi xuyên giai đoạn duyệt, phải thiết kế hàng đợi và khóa workflow riêng, có TTL và thông báo cho người dùng.

### Mẫu lệnh Terraform minh họa

~~~bash
# Chạy trong runner đã cấu hình remote backend, provider và danh tính.
terraform init -input=false

# Lock timeout chỉ áp dụng nếu backend hỗ trợ locking tương ứng.
terraform plan -input=false -lock-timeout=5m -out=reviewed.tfplan

# Chỉ lưu ở vùng artifact bảo vệ; JSON plan có thể chứa thông tin nhạy cảm.
terraform show -json reviewed.tfplan > restricted-plan.json

# Sau khi policy/approval và preconditions đã được kiểm tra:
terraform apply -input=false -lock-timeout=5m reviewed.tfplan
~~~

Lệnh là **minh họa trình tự**, không phải script đầy đủ để chạy độc lập. Phải cấu hình state backend, credential, workspace/state key, chính sách artifact, quota, approval và cách xử lý lỗi. Chưa có gì trong ví dụ chứng minh một saved plan có thể được apply an toàn sau khoảng thời gian tùy ý; runner cần xử lý `stale plan` hoặc các điều kiện ứng dụng tương đương.

**Lưu ý quan trọng:** không nên khuyến khích developer tải plan nhạy cảm về máy và chạy apply trực tiếp. IDP có thể xuất bản **bản diff đã lọc** cho review, trong khi raw plan được giữ trong kho riêng của nền tảng.

## 9. Plan integrity: tránh duyệt một kế hoạch và chạy kế hoạch khác

Giả sử một developer xem preview thay đổi **storage class**. Người duyệt đã đọc danh sách 1 update, 0 delete. Sau khi được duyệt, một commit khác đổi region, khiến module dự kiến replace bucket có dữ liệu. Nếu pipeline tự lập kế hoạch mới rồi apply mà không so sánh, approval không còn phản ánh hành động được thực thi.

Cần ràng buộc quyết định với **đúng snapshot**:

| Thành phần | Nội dung cần lưu |
|---|---|
| Request identity | Request ID, serviceRef, environment, người yêu cầu |
| Source revision | Commit SHA hoặc desired-state generation |
| Contract/mapping | Capability version, baseline/policy version, implementation version |
| State context | State key, serial/version hoặc thông tin tương đương đủ phát hiện khác biệt |
| Plan artifact | Plan ID/digest, loại backend, thời điểm tạo, hạn hiệu lực |
| Approval | Người/phạm vi quyền phê duyệt, lý do, plan digest và thời hạn |
| Apply result | IaC run ID, trạng thái resource, output references, observed generation |

Hợp đồng ví dụ:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureOperation
metadata:
  operationId: op-invoice-staging-184
  environmentRef: environment://billing/invoice-api/staging
spec:
  requestRevision: "git:4a3d2c1"
  stateRef: state://billing/staging/invoice-api/storage
  implementationVersion: "object-store@3.2.1"
status:
  phase: AwaitingApproval
  plan:
    planId: plan-184
    digest: "sha256:illustrative-only"
    generatedAt: "2026-12-01T08:00:00Z"
    expiresAt: "2026-12-01T08:30:00Z"
    stateVersionAtPlan: "version-37"
  policy:
    decision: approval-required
    reason: STORAGE_REPLACEMENT
~~~

Đây là schema minh họa, không phải format chính thức của Terraform hay một IDP. `stateVersionAtPlan` là khái niệm so khớp; giá trị thực tùy backend và cơ chế versioning của công cụ.

Nếu trạng thái thay đổi sau khi tạo plan, workflow phải **xem xét tính hợp lệ**. Có thể reject và yêu cầu plan mới. Không được lẳng lặng lấy approval cũ cho một plan có diff khác.

### Bảo vệ against time-of-check/time-of-use

Trước apply, phải tái xác minh những điều có thể đổi:

- Request và người dùng vẫn hợp lệ, quyền apply vẫn tồn tại.
- Resource không bị chuyển owner, xóa hoặc thay đổi ngoài phạm vi.
- State version/refresh phù hợp với điều kiện của plan.
- Chính sách bắt buộc và dữ liệu residency vẫn thỏa.
- Approval còn hiệu lực và khớp artifact.
- Không có operation xung đột đang chạy.

**State lock một mình không kiểm tra các điều kiện này.** Nó chỉ bảo vệ thao tác trên state theo bảo đảm của backend.

## 10. Phân tách quyền: người dùng, control plane và runner

Khi developer nhấn “Tạo bucket” trên portal, không nhất thiết họ có cloud permission để tạo bucket trực tiếp. IDP nên sử dụng một **control plane có kiểm soát**, tách quyền sử dụng sản phẩm khỏi quyền vận hành hạ tầng.

### Ma trận quyền mẫu

| Vai trò | Xem catalog | Gửi request | Xem preview đã lọc | Apply theo policy | Đọc raw state | Force-unlock/phục hồi |
|---|---|---|---|---|---|---|
| Developer của service | Có | Trong service mình | Trong quyền hạn | Có thể được ủy quyền qua workflow | Không mặc định | Không |
| Team owner | Có | Trong team | Trong team | Tùy ngưỡng/quy trình | Không mặc định | Không |
| Platform operator | Có | Theo nhiệm vụ | Theo phạm vi hỗ trợ | Qua workflow kiểm soát | Khi cần và được cấp | Qua runbook đặc quyền |
| Security/auditor | Có phạm vi | Thường không cần | Có theo quyền audit | Không tự động | Chỉ khi được cấp | Thường không |
| IaC runner identity | API hạn chế | Không phải người dùng | Dùng plan nội bộ | Quyền thực thi theo scope | Đúng state cần xử lý | Không mặc định |
| Break-glass identity | Theo incident | Theo kiểm soát khẩn cấp | Theo incident | Chỉ trong thời hạn có lý do | Có thể được cấp tạm | Có thể, với audit và xác nhận |

Ma trận là **mẫu thiết kế**, không phải chính sách chung áp dụng cho mọi tổ chức. Điểm cốt lõi là quyền phải bám **principal, action, resource, environment và ngữ cảnh** thay vì gắn một vai trò `admin` rộng cho mọi trường hợp.

### Năm lớp quyền truy cập khác nhau

1. **Product API authorization:** developer nào được tạo/sửa/xóa tài nguyên nào thông qua self-service.
2. **State backend permission:** runner nào được đọc/ghi/list state và dùng lock cho key nào.
3. **Artifact permission:** ai được xem raw plan, JSON plan, logs, snapshots và các bản backup.
4. **Provider permission:** cloud account/region/resource nào runner được phép tạo, sửa, xóa.
5. **Emergency operations:** ai được mở khóa, phục hồi state, import hoặc thay ownership khi xảy ra sự cố.

Một principal có quyền trên lớp 1 không tự có quyền trên lớp 2–5. Cũng không được suy ra rằng quyền provider rộng có thể bỏ qua yêu cầu phê duyệt trong control plane.

## 11. Identity và credential cho IaC runner

Lý tưởng là mỗi execution sử dụng **danh tính automation ngắn hạn theo trust boundary**, ví dụ một identity federation flow từ CI/runner đã được xác thực tới cloud provider. Đây là nguyên tắc thiết kế, không có nghĩa mọi nhà cung cấp đều cung cấp cùng một cơ chế.

### Runner nên biết gì?

Một execution request tin cậy có thể gồm:

~~~yaml
apiVersion: platform.example.org/v1
kind: IaCExecution
metadata:
  operationId: op-invoice-staging-184
spec:
  serviceRef: service://billing/invoice-api
  environment: staging
  stateRef: state://billing/staging/invoice-api/storage
  implementationRef: module://platform/object-store/v3.2.1
  planRef: artifact://restricted/plans/plan-184
  authorizationRef: approval://op-invoice-staging-184
  requestedAction: apply
~~~

Dữ liệu trên phải được tạo và ký/ủy quyền bởi **control plane đáng tin cậy**; không nhận nguyên vẹn từ client rồi cho runner sử dụng quyền admin. Runner tra thông tin từ registry, xác thực approval, kiểm tra policy và chỉ sau đó lấy credentials đúng phạm vi.

Cần bảo đảm:

- Không lưu access key cloud lâu dài trong Git hoặc artifact.
- Principal cấp phát có tuổi thọ phù hợp và không được dùng lại ngoài operation.
- Phân vùng tài khoản/project/tenant để tránh một runner staging có thể thay production.
- Giới hạn quyền state backend theo key/prefix và hành động; bảo vệ riêng quyền xóa backup/version.
- Không đưa token vào biến môi trường được in ra logs hoặc crash reports.
- Dùng network egress và executor isolation phù hợp để giảm khả năng lạm dụng credential.
- Theo dõi phiên bản runner, module và provider plugin để truy vết hành vi.

### Trust boundary giữa service request và cloud authority

Một nguy cơ **confused deputy** xảy ra khi developer của team A dùng platform controller có cloud permission mạnh để thao tác tài nguyên team B. Để ngăn, cần xác thực service ownership và tài nguyên đích **trước** khi runner nhận quyền. `ownerTeam` trong YAML do client gửi không phải bằng chứng quyền.

Với shared infrastructure như VPC gateway, developer nên yêu cầu một **capability** được quản lý, không được phép truyền tùy ý ID để sửa shared resource nếu hợp đồng không ủy quyền hành động đó.

## 12. Quyền đối với state backend và quản trị khóa

Bảo vệ state gồm cả **data-plane access** lẫn **management-plane access**.

### Mẫu phân quyền

| Hành động | Đối tượng hợp lệ thông thường | Kiểm soát bổ sung |
|---|---|---|
| Read current state | Runner xử lý đúng state và một số operator được ủy quyền | Scope theo state key, audit |
| Write current state | Runner apply có lock và approval | Concurrency, versioning, backup |
| Acquire/release lock | IaC runner qua backend hỗ trợ | Lock timeout, ownership, telemetry |
| List state keys | Công cụ vận hành cần inventory | Không cấp rộng vì có thể lộ topology |
| Read old versions/backup | Operator phục hồi hoặc auditor theo yêu cầu | Quyền tách biệt, log truy cập |
| Delete state/version | Quy trình thu hồi được phê duyệt | Xác nhận retention, protection |
| Force-unlock | Operator sự cố đã xác minh lock kẹt | Incident ID, double-check, audit |
| Change backend encryption/permissions | Platform security/infra operator | Change review, test khả năng phục hồi |

Tránh cấp cùng một identity cả quyền apply production, xóa state version history và thay chính sách khóa mã hóa nếu không có lý do bắt buộc. Tách trách nhiệm giúp giảm nguy cơ khi pipeline hoặc người dùng bị xâm nhập.

### Mã hóa không thay thế phân quyền

Mã hóa at rest, TLS và key management bảo vệ một số đường tấn công, nhưng người có quyền hợp lệ đọc state qua API có thể vẫn nhận dữ liệu đã giải mã. Cần kiểm soát cả **ai được đọc, ở đâu, dùng cho mục đích gì và khi nào quyền hết hạn**.

Bản snapshot hoặc replica state ở vùng khác có thể chịu yêu cầu residency và retention tương tự bản chính. Không sao lưu state chứa dữ liệu nhạy cảm sang vị trí không được phép chỉ vì tiện khôi phục.

## 13. Khóa kẹt, sự cố runner và quy trình phục hồi an toàn

Một apply có thể dừng bất thường: runner bị kill, kết nối tới backend mất, provider timeout hoặc nền tảng cấp phát nhận 202 nhưng chưa trả kết quả cuối. Khi đó có thể xuất hiện **lock còn tồn tại** hoặc state chưa phản ánh đầy đủ resource đã tạo.

Phải phân biệt ít nhất bốn tình huống:

| Tình huống | Dấu hiệu | Hành động đúng |
|---|---|---|
| Operation khác vẫn chạy | Runner heartbeat và provider activity còn hợp lệ | Xếp hàng/chờ, không force-unlock |
| Runner chết nhưng lock còn | Không có worker đang chạy, lock metadata thuộc operation cũ | Xác minh độc lập rồi mới cân nhắc unlock |
| Backend lỗi kết nối | Không xác định được lock/state hiện tại | Chặn writer mới, phục hồi backend/độ quan sát |
| Apply tạo một phần resource rồi lỗi | Một số tài nguyên thực đã tồn tại, state có thể thiếu/sai | Reconcile provider, bảo vệ dữ liệu, sửa trạng thái có kiểm soát |

### Runbook mở khóa bị kẹt

1. **Đóng băng operation liên quan:** tránh workflow tự retry hoặc worker khác cùng apply.
2. **Xác minh lock owner:** lock ID, state key, operation ID, runner, timestamp và heartbeat.
3. **Kiểm tra hoạt động thật:** process/job, IaC run logs, provider operations và công cụ cấp phát bất đồng bộ.
4. **Xác nhận không còn writer hợp lệ:** không dựa duy nhất vào “chờ đủ lâu”; có thể job chạy mà heartbeat lỗi.
5. **Đánh giá state và tài nguyên:** phiên bản state mới nhất, thay đổi một phần, backup trước thao tác.
6. **Phê duyệt hành động đặc quyền:** theo môi trường, mức rủi ro và quyền break-glass.
7. **Chỉ thực hiện unlock khi đủ bằng chứng:** ghi incident, operator, state key và lock ID.
8. **Refresh/reconcile sau unlock:** tạo plan mới, kiểm tra drift và resource đã cấp phát một phần.
9. **Khôi phục workflow bình thường:** theo dõi apply đầu tiên và cập nhật catalog/status.
10. **Rút kinh nghiệm:** nguyên nhân lock kẹt, TTL/heartbeat/backend và cách ngăn lặp lại.

Terraform có lệnh `terraform force-unlock LOCK_ID` để can thiệp khóa trong các tình huống phù hợp. **Đây không phải lệnh xử lý tự động cho lỗi “state locked”**: chỉ dùng khi đã chứng minh khóa bị bỏ lại và không còn thao tác ghi hợp lệ. Mở khóa đang được writer sử dụng có thể làm mất bảo đảm an toàn của state.

Không khuyến khích đặt TTL cực ngắn cho state lock chỉ để tự giải phóng: một apply dài có thể bị coi nhầm là hết hạn, khiến worker thứ hai bắt đầu khi worker thứ nhất vẫn đang hoạt động. Nếu dùng lease, cần heartbeat/fencing và bảo đảm phù hợp với semantics của backend.

### Trường hợp trạng thái không phản ánh kết quả thực

Nếu provider đã tạo resource nhưng runner mất kết nối trước khi ghi state, việc chạy lại `create` thiếu cơ chế đối soát có thể tạo trùng tài nguyên hoặc lỗi conflict. Workload cần tham chiếu theo **stable resource ID** và có khả năng tra cứu thực tế, xử lý import/adoption theo runbook, sau đó mới tiếp tục apply.

**Không xóa tài nguyên vật lý chỉ để khiến state “sạch”** nếu tài nguyên đã chứa dữ liệu, có consumer hoặc chịu retention. Quy trình phục hồi phải tuân theo hợp đồng sản phẩm và quyền sở hữu dữ liệu.

## 14. Drift: state có thể nhất quán nhưng tài nguyên vẫn sai

**Drift** xuất hiện khi trạng thái thực khác desired configuration hoặc recorded state, ví dụ:

- Operator sửa firewall trực tiếp để xử lý sự cố.
- Một user xóa bucket ngoài IaC.
- Autoscaler đổi replica theo runtime behavior đã được cho phép.
- Controller hoặc managed service tự điều chỉnh thuộc tính do nó sở hữu.
- Provider trả các thuộc tính mới sau nâng cấp phiên bản.

Không phải mọi sai khác đều là **drift cần tự động sửa**. Cần phân biệt field platform-owned, runtime-generated và field được phép operator thay trong emergency.

### Các kỹ thuật đối soát

| Cơ chế | Khả năng | Giới hạn |
|---|---|---|
| Terraform plan có refresh theo ngữ nghĩa công cụ | So sánh recorded state và remote objects theo provider | Chỉ trong scope quản lý; không kiểm tra mọi policy ứng dụng |
| Plan refresh-only | Xem khác biệt của state cần đồng bộ theo observed remote state | Chỉ xem bằng plan chưa tự sửa config hoặc an toàn hóa drift |
| Cloud inventory/compliance scan | Phát hiện policy sai hoặc resource ngoài quản lý | Cần mapping ownership và lọc false positive |
| Runtime controller reconciliation | Giữ desired state của các object thuộc controller | Có thể tranh chấp nếu nhiều controller cùng sở hữu field |
| Catalog/inventory resync | Đồng bộ resource references, owner và trạng thái | Không tự đảm bảo provider policy được sửa |

**Plan refresh-only** và hành động áp dụng refresh-only có ý nghĩa khác nhau: chỉ xem plan không phải đã cập nhật state; áp dụng cập nhật state cần được kiểm soát vì có thể ảnh hưởng các bước tiếp theo.

Khi phát hiện drift bảo mật như bucket trở thành public, IDP có thể kích hoạt một đường xử lý ưu tiên cao; nhưng vẫn phải cân nhắc thao tác khẩn cấp hợp lệ, quyền ownership và sự ổn định của control plane để tránh hai hệ thống sửa qua lại.

### Gắn drift với service catalog

Một cảnh báo `NETWORK_POLICY_DRIFT` cần liên kết được tới **resourceRef**, **serviceRef**, owner, environment, runbook và operation gần nhất. Nếu không có quan hệ này, đội vận hành rất khó tìm người chịu trách nhiệm hoặc biết có thể tự reconcile không.

## 15. Quản lý vòng đời state: backup, nâng cấp, migration và thu hồi

State là dữ liệu vận hành cần vòng đời rõ ràng, không phải tệp tạm có thể tạo lại tùy ý.

### Backup và versioning

- Tạo backup/version theo cơ chế backend hoặc dịch vụ state quản lý, có mã hóa và quyền phù hợp.
- Kiểm tra khả năng **phục hồi thực tế** trên môi trường cô lập khi có thể; backup tồn tại không chứng minh restore thành công.
- Giữ metadata version, operation liên quan, thời điểm, owner và policy retention.
- Ngăn người chạy IaC thông thường xóa toàn bộ phiên bản state hoặc chỉnh chính sách backup.
- Theo dõi sai khác giữa state backup và tài nguyên thực trước khi phục hồi.

**Restore state cũ không tương đương rollback hạ tầng.** Nếu cloud đã tạo/xóa tài nguyên sau bản sao lưu, phục hồi state cũ có thể khiến IaC nhầm tưởng resource còn tồn tại hoặc ownership sai, dẫn đến plan nguy hiểm. Phải kiểm tra và reconcile sau restore.

### Thay đổi địa chỉ resource trong code

Khi refactor module, có thể đổi địa chỉ logic của một resource mà không cần tạo lại physical resource. Terraform hỗ trợ những cơ chế quản lý state và refactor nhất định, ví dụ moved blocks hoặc các lệnh state chuyên dụng tùy trường hợp.

Bản chất an toàn là **chuyển mapping logical address** có chủ đích và xác minh plan, thay vì để IaC hiểu việc đổi tên như xóa tài nguyên cũ rồi tạo mới. Cần ghi lại lịch sử để service catalog và resource references không mất quan hệ.

### Import/adoption resource có sẵn

Nếu một resource được tạo thủ công hoặc bởi hệ thống khác và sau đó cần đưa vào IaC:

1. Xác nhận owner, quyền truy cập, dữ liệu và trạng thái compliance.
2. Xác nhận **không có controller/state khác đang quản lý cùng thuộc tính**.
3. Chuẩn bị cấu hình mô tả tài nguyên và resource address đúng.
4. Import/adopt theo công cụ và phiên bản triển khai.
5. Tạo plan kiểm tra; không vội apply nếu xuất hiện replace/delete ngoài dự tính.
6. Gắn logical resourceRef, service/environment/owner và audit.
7. Chuyển trách nhiệm vận hành rõ ràng sang nguồn desired state mới.

**Import không tự động chứng minh tài nguyên đáp ứng policy**, cũng không tự bảo vệ dữ liệu. Mọi bước adoption cần kiểm tra trạng thái thực và ngữ nghĩa của hợp đồng cấp phát.

### State migration giữa backend hoặc phân vùng

Ví dụ, nhóm platform muốn chuyển state từ backend cũ sang dịch vụ state được quản lý mới:

- Chặn writer và chốt phạm vi migration.
- Kiểm tra snapshot, khả năng rollback và quyền của hai backend.
- Bảo toàn state lineage/serial hoặc cơ chế tương đương khi công cụ hỗ trợ.
- Di chuyển theo quy trình của công cụ/backend, không thao tác trực tiếp vào file state tùy tiện.
- Tạo plan xác nhận không xuất hiện thay đổi resource ngoài ý muốn.
- Chuyển runner credentials, khóa và đường dẫn state mới cùng lúc.
- Cập nhật mapping registry, operation metadata, runbook và audit.
- Thu hồi quyền backend cũ sau thời gian kiểm chứng phù hợp.

Không nên cho phép hai backend cùng nhận ghi như hai nguồn sự thật trong thời gian chuyển đổi trừ khi có thiết kế đồng bộ chính thức với các bảo đảm rõ ràng.

### Xóa state và xóa tài nguyên là hai hành động khác nhau

- **Xóa Terraform state entry:** công cụ có thể ngừng quản lý resource trong state; resource vật lý có thể vẫn tồn tại.
- **Destroy resource qua IaC:** workflow yêu cầu xóa tài nguyên thực theo plan, subject to policy.
- **Xóa state object/backend key:** có thể làm mất khả năng quản lý và phục hồi, nhưng không trực tiếp xóa toàn bộ resource cloud.
- **Xóa môi trường trong IDP:** phải áp dụng lifecycle contract, retention, revocation, inventory và catalog cleanup.

Không dùng thao tác xóa state như lối tắt để làm biến mất một resource mồ côi khỏi dashboard. Cần đối soát trước khi thu hồi quyền hoặc dữ liệu.

## 16. Thiết kế giao diện self-service khi operation đang chờ khóa

Developer thường không cần hiểu từng chi tiết state backend, nhưng cần biết yêu cầu của mình **đang ở đâu, có bị từ chối không và có thể làm gì tiếp**.

Một operation có thể có các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Sai schema, quyền hoặc policy
    Validating --> Queued: Hợp lệ
    Queued --> WaitingForLock: Scope đang bận
    Queued --> Planning: Lấy được quyền xử lý
    WaitingForLock --> Planning: Đến lượt, kiểm tra lại state
    WaitingForLock --> Cancelled: Hủy yêu cầu chưa apply
    Planning --> AwaitingApproval: Cần duyệt plan
    Planning --> Applying: Được tự động duyệt
    AwaitingApproval --> Applying: Duyệt plan hợp lệ
    AwaitingApproval --> Rejected: Không được duyệt
    AwaitingApproval --> Expired: Plan hết hiệu lực
    Applying --> Verifying: Backend hoàn thành thao tác
    Applying --> RecoveryRequired: Apply lỗi hoặc không rõ kết quả
    Verifying --> Ready: Conditions đạt
    Verifying --> Degraded: Chưa đạt conditions
    RecoveryRequired --> Planning: Đối soát xong, retry an toàn
    RecoveryRequired --> Failed: Không thể tự phục hồi
    Ready --> [*]
    Rejected --> [*]
    Failed --> [*]
    Expired --> [*]
    Cancelled --> [*]
~~~

Nếu backend trả **lock contention**, API không nên báo chung “Terraform failed” rồi yêu cầu developer bấm Create liên tục. Có thể hiển thị:

> **Đang chờ thao tác hạ tầng:** Môi trường invoice-api/staging hiện có một operation khác đang cập nhật. Yêu cầu của bạn đã được ghi nhận và sẽ được lập kế hoạch lại trên trạng thái mới khi đến lượt.  
> **Operation ID:** op-invoice-staging-184  
> **Hành động:** Xem chi tiết, hủy yêu cầu chưa thực thi hoặc liên hệ platform support nếu vượt ngưỡng chờ.

Không nên công bố tên cá nhân, secrets hoặc chi tiết state của team khác trong thông báo. Nếu operation bị kẹt, đưa ra escalation đúng runbook thay vì cung cấp nút “Force unlock” cho mọi developer.

### Concurrency và idempotency trong API

Hai request giống nhau do retry không nên tạo hai operation tự cấp bucket trùng. API có thể sử dụng idempotency key, stable resourceRef và nguyên tắc `upsert desired state`. Cần định nghĩa rõ thời hạn idempotency key, payload phải khớp với key hay không và cách client truy vấn operation trước đó.

Operation mới chỉ được tiến hành khi **request revision** hiện tại còn phù hợp; hàng đợi chờ khóa không được tự động dùng một yêu cầu đã bị thay thế bởi revision khác.

## 17. Vận hành lock và state như một dịch vụ nền tảng

State backend, IaC runner và lock manager cần có owner, tài liệu, dashboard, cảnh báo và công cụ điều tra có phân quyền.

### Log và audit cần nối được các danh tính

Một yêu cầu `apply` nên có liên kết:

~~~text
serviceRef
  -> environmentRef
  -> requestedBy
  -> operationId
  -> requestRevision / contractVersion
  -> stateRef / stateVersion
  -> lockId / runnerId
  -> planDigest / approvalRef
  -> implementationVersion
  -> provider operations
  -> observed resourceRefs / conditions
  -> catalog update
~~~

Đối với một operation gặp sự cố, đội platform phải trả lời được:

- Ai tạo request và họ có quyền gì lúc tạo?
- State key nào được sử dụng; lock do ai giữ; còn hoạt động hay đã mất heartbeat?
- IaC module/provider version nào đang chạy?
- Plan nào được phê duyệt; state đã đổi trước apply không?
- Tài nguyên nào thực sự được tạo, thay đổi, xóa hay còn tồn tại?
- Cần retry, import, migrate, rollback hay khôi phục dữ liệu?
- Catalog và quyền workload đang phản ánh trạng thái nào?

Cần kiểm tra **nhật ký không chứa credentials và raw state**. Đôi khi log debug của provider có thể làm lộ dữ liệu nhạy cảm; không bật debug toàn cục cho môi trường production nếu không có kiểm soát.

### SLO và chỉ số

| Chỉ số | Định nghĩa | Tác dụng |
|---|---|---|
| **Lock wait p50/p95** | Thời gian từ khi operation hợp lệ chờ đến lúc có lock/slot | Tìm hotspot state quá lớn hoặc runner thiếu capacity |
| **Lock contention rate** | Tỷ lệ operation phải chờ vì state/resource đang bận | Đánh giá partition và scheduling |
| **Stale lock incidents** | Số sự cố cần điều tra khóa bị bỏ lại | Cải thiện worker lifecycle và backend |
| **State backend availability** | Khả năng đọc/ghi/lock theo SLO đã đặt | Đo độ tin cậy control plane |
| **Plan stale rate** | Tỷ lệ plan không thể apply do state/request đổi | Cải thiện workflow và approval latency |
| **State recovery time** | Thời gian từ phát hiện lỗi đến khôi phục hoạt động an toàn | Đánh giá runbook và backup |
| **IaC operation success rate** | Tỷ lệ operation hợp lệ hoàn thành và verify | Phân biệt lỗi provider/policy/lock |
| **Unauthorized access attempts** | Số lần truy cập state/plan vượt quyền bị chặn | Theo dõi guardrails và điều tra |
| **Secret exposure findings** | Số lần phát hiện raw secret trong state artifacts/logs | Cải thiện credential design và log filtering |
| **Developer time to Ready** | Từ yêu cầu được chấp nhận đến khi tài nguyên usable | Đo hiệu quả end-to-end của self-service |
| **Orphan/unmanaged resource count** | Resource cloud không có owner/state mapping hợp lệ | Cải thiện inventory, import và cleanup |
| **Developer satisfaction** | Mức dễ hiểu trạng thái chờ khóa, lỗi và đường hỗ trợ | Chất lượng sản phẩm nội bộ |

**Đừng tối ưu lock wait bằng cách tắt lock.** Nếu contention cao, trước hết xem lại state scope, thời gian chạy plan/apply, số operation không cần thiết, cách xếp hàng và mức độ phụ thuộc shared resource.

Một mục tiêu nội bộ như “95% thao tác dev chuẩn hoàn tất chờ khóa trong hai phút” là **ví dụ về cách đặt SLO**, không phải mức chuẩn cho mọi IDP. SLO thực tế nên dựa trên loại tài nguyên, kết quả đo và nhu cầu người dùng.

## 18. Sự cố minh họa: runner chết sau khi tạo bucket

Giả sử IDP xử lý `operationId=op-2981` để tạo bucket cho `invoice-api/staging`. Workflow dùng state riêng cho storage và module IaC đã được duyệt.

### Dòng thời gian

~~~text
10:00  API nhận request, xác nhận quyền team billing.
10:01  Runner A lấy operation lock và state lock.
10:02  IaC plan: create một object storage private.
10:03  Policy cho phép, runner bắt đầu apply.
10:04  Cloud provider báo bucket được tạo thành công.
10:04  Runner A mất kết nối trước khi xác nhận ghi state.
10:05  Operation chuyển RecoveryRequired.
10:06  Developer gửi lại request do thấy timeout.
10:06  API nhận diện cùng resourceRef/idempotency scope, không tạo mới.
10:07  Runner B không tự force-unlock; điều tra operation và state.
10:10  Operator xác minh runner A đã dừng, backend đã ổn định.
10:12  Kiểm tra resource vật lý, metadata owner và tình trạng state.
10:14  Phục hồi mapping/state theo runbook, tạo plan mới.
10:17  Verify bucket private, encryption và access binding.
10:18  Inventory/catalog cập nhật Ready, operation kết thúc.
~~~

Các thời điểm chỉ là **tình huống học tập**, không phải cam kết độ trễ của Terraform hoặc cloud provider.

### Những lựa chọn sai và hậu quả

**Cách sai 1: tắt lock rồi chạy apply lại.** Nếu runner A thực ra vẫn hoạt động hoặc đã ghi state nhưng thông báo chậm, hai writer có thể tranh nhau và gây hỏng logic quản lý.

**Cách sai 2: xóa bucket vừa tạo để bắt đầu lại.** Bucket có thể đã nhận dữ liệu hoặc có quyền phụ thuộc. Xóa chỉ để làm hệ thống có vẻ “sạch” có thể phá hợp đồng và mất dữ liệu.

**Cách sai 3: sửa state bằng tay theo tên đoán được.** Dễ gắn nhầm resource/owner và gây thay đổi nguy hiểm ở apply sau.

**Cách sai 4: đánh dấu operation Ready vì cloud API trả Created.** Binding workload chưa được kiểm chứng, catalog chưa có resourceRef và policy có thể chưa hiệu lực.

### Hướng khôi phục đúng

- Khóa luồng nhận write mới cho state/resource liên quan, xác minh trạng thái runner.
- Dựa trên operation ID, stable resourceRef và provider observations để xác định resource đã có.
- Chụp/kiểm tra bản state hiện tại và backup theo quyền thích hợp.
- Nếu state thiếu mapping, thực hiện import/adoption theo công cụ/runbook; nếu state đã có, tránh nhập trùng.
- Tạo plan mới và xác nhận không xuất hiện replace/delete ngoài ý muốn.
- Verify security baseline, quyền runtime, outputs và catalog relationships.
- Ghi nguyên nhân, điều kiện giải phóng lock, hành động khôi phục và bằng chứng Ready.

Mục tiêu là **khôi phục tính đúng đắn của state, provider và catalog**, chứ không chỉ khiến command kế tiếp trả exit code 0.

## 19. Kiểm thử về state, lock và quyền truy cập

Nên kiểm thử cả đường thành công lẫn điều kiện tranh chấp. Một số kiểm thử có thể thực hiện bằng unit/contract tests; những kiểm tra về quyền cloud và state locking thực cần chạy trên môi trường thử nghiệm được kiểm soát.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong muốn |
|---|---|
| Hai apply cùng state | Chỉ một writer hợp lệ ở thời điểm backend khóa; operation khác đợi/bị từ chối phù hợp |
| Hai operation độc lập | Chạy song song nếu không đụng state, resource hoặc quota shared |
| Plan được duyệt nhưng state thay đổi | Apply chặn stale plan, yêu cầu preview lại |
| Runner crash sau khi provider tạo resource | Retry không tạo resource trùng; recovery theo stable ID |
| Lock còn nhưng job vẫn chạy | Không force-unlock |
| Lock kẹt sau crash | Runbook kiểm tra, quyền đặc biệt và audit hoạt động |
| Developer cố đọc raw state production | Backend/API từ chối theo RBAC |
| Developer sửa trường stateRef trong request | Không truy cập state ngoài phạm vi service được xác thực |
| Runner staging dùng identity production | Bị chặn bởi trust/policy boundary |
| Raw state chứa secret | State/backup được bảo vệ; log, portal, PR không lộ |
| Restore state version cũ | Có đối soát tài nguyên thực và tránh replace/delete bất ngờ |
| Import resource có owner khác | Bị chặn hoặc chuyển luồng approval/transfer ownership |
| IaC module đổi address của resource | Plan thể hiện refactor/migration đúng hợp đồng |
| Direct console change tạo drift | Phát hiện và xử lý theo field ownership |
| State backend outage | Operation giữ trạng thái có thể phục hồi, không apply bằng local state ngẫu nhiên |
| Xóa environment có retention | State và catalog phản ánh resource dữ liệu còn giữ; access bindings được xử lý |
| Nhiều request retry cùng idempotency key | Không tạo nhiều resource/operation không mong muốn |
| Catalog hiển thị trạng thái cũ | Operation/inventory và version giúp người dùng nhận biết độ trễ đồng bộ |

### Những bất biến cần chứng minh

1. **Một state quản lý không có hai writer không phối hợp** trong cùng thời điểm.
2. **Không một developer thông thường nào nhận raw state/plan chứa bí mật** chỉ vì có quyền xem resource trong catalog.
3. **Không apply kế hoạch có nội dung khác kế hoạch đã được duyệt** khi policy yêu cầu approval.
4. **Mọi IaC operation có owner, stateRef, requestRevision và audit trace**.
5. **Mỗi resource có nguồn desired state chính thức**, không bị hai state/công cụ cùng quản lý ngoài thiết kế.
6. **Không force-unlock khi chưa xác minh writer đã dừng**.
7. **Không sử dụng state restore như rollback hạ tầng mù quáng**.
8. **Sau failure, retry và reconcile không xóa dữ liệu ngoài policy**.
9. **Chỉ công bố Ready khi tài nguyên và điều kiện kết nối/quyền liên quan đã được xác minh**.
10. **Đường self-service không cung cấp khả năng bypass backend access policy**.

Các bất biến là nền tảng để xây test suite, runbook và điều kiện chấp nhận trước khi đưa provisioning capability vào production.

## 20. Bài tập thực hành: thiết kế lại một pipeline IaC dùng chung state

Một IDP đang dùng **một state backend key cho toàn bộ tài nguyên staging của năm team**. Các pipeline có thể được kích hoạt từ portal, GitOps và máy vận hành. Tất cả runner cùng dùng một cloud credential có quyền rộng. Đôi khi apply bị lỗi `state locked`, engineer thường chạy `force-unlock` ngay để thông pipeline.

Một sự cố đã xảy ra: runner A đã cấp bucket, mất kết nối trước khi hoàn thành; runner B được chạy ngay sau khi unlock và plan cho thấy bucket cần tạo lại. Một số developer cũng có thể tải raw state để xem endpoint.

### Nhiệm vụ

Hãy đề xuất thiết kế mới, trả lời:

1. **State partition:** nên tách theo team/service/environment hoặc shared capability như thế nào? Tài nguyên dùng chung nên có owner nào?
2. **Locking:** cần state lock và operation queue ở những scope nào? Khi nào được xử lý song song?
3. **Authorization:** ai có quyền request, plan, apply, read state, restore và force-unlock?
4. **Identity:** runner lấy cloud credential ngắn hạn đúng scope ra sao? Làm sao chặn staging sửa production?
5. **Recovery:** khi runner chết sau khi tạo bucket, phải kiểm tra những bằng chứng nào trước retry?
6. **Catalog:** developer lấy endpoint/resourceRef qua đâu để không cần đọc state?
7. **Plan integrity:** nếu state đổi trong lúc chờ approval, IDP nên hành động thế nào?
8. **Metrics:** những chỉ số nào chứng minh mô hình mới vừa an toàn vừa cải thiện thời gian tự phục vụ?

### Gợi ý lời giải

**State partition:** tách state theo ranh giới ownership và vòng đời, chẳng hạn từng service/environment với shared network do platform team quản lý riêng. Tránh sao chép cùng một gateway vào nhiều state.

**Khóa:** remote backend hỗ trợ locking theo state; workflow queue/lock theo resource/environment; dependency graph điều phối các thay đổi chạm shared resources. Lock contention dẫn tới WaitingForLock, không phải nút force-unlock trong portal.

**Quyền:** developer dùng API có RBAC; runner được cấp quyền theo state key và provider scope; chỉ operator được ủy quyền qua runbook mới đọc raw state hoặc xử lý force-unlock. Secret/plan artifacts được quản lý riêng.

**Recovery:** xác minh runner A đã dừng, kiểm tra lock, state version, provider resource, owner tags, operation ID và backup; reconcile/import nếu cần. Không tự tạo lại hoặc xóa resource để xóa lỗi.

**Catalog và DX:** platform xuất typed resource references, connection references, conditions và runbook; developer có thể xem tiến trình và kết quả mà không có quyền raw state. Ghi nhận thời gian chờ khóa, stale plans, partial failures, phục hồi và time-to-Ready.

## 21. Checklist nghiệm thu cho năng lực state, locking và access control

- [ ] Service catalog và self-service API định nghĩa rõ owner, environment, resourceRef và operation ID.
- [ ] Mỗi provisioning capability có quy tắc chọn state backend/state key theo ranh giới ownership và vòng đời.
- [ ] Remote state có tính bền vững, mã hóa, versioning/backup và cơ chế khôi phục đã được kiểm tra.
- [ ] State backend được kiểm tra thực tế về khả năng locking; không giả định mọi backend hỗ trợ giống nhau.
- [ ] Workflow có operation queue/lock tương ứng với các thay đổi xung đột.
- [ ] IaC state lock và resource ownership guardrail được quản lý ở đúng scope.
- [ ] Không tự động tắt locking để né contention; lock errors có trạng thái và hướng xử lý rõ.
- [ ] Có runbook stale-lock xác minh writer, state và tài nguyên trước force-unlock.
- [ ] StateRef, stable resourceRef và catalog relationships cho phép truy vết tài nguyên sau sự cố.
- [ ] Request identity được xác thực và có RBAC/ABAC theo team/resource/environment.
- [ ] Quyền đọc/ghi state, dùng provider, xem artifact, phục hồi và break-glass được tách phù hợp.
- [ ] IaC runner dùng credential có phạm vi và thời hạn tối thiểu; không phát tán token vào log.
- [ ] State, saved plan, JSON plan, snapshots và backups có ACL/retention theo mức dữ liệu nhạy cảm.
- [ ] Plan/approval có digest, request revision, state context và điều kiện hết hiệu lực.
- [ ] Apply không chạy một plan khác plan đã duyệt khi có yêu cầu review.
- [ ] Lock bị giải phóng đúng sau operation; khi crash có cơ chế retry/recovery có kiểm soát.
- [ ] Drift và resource ngoài IaC được phát hiện qua inventory/compliance với owner rõ ràng.
- [ ] Import, refactor, state migration và restore đều có plan kiểm tra và runbook phù hợp.
- [ ] Delete state, destroy resource và delete environment được phân biệt về quyền và hậu quả.
- [ ] Dữ liệu/backup có retention không bị xóa chỉ để dọn state.
- [ ] Portal/API/CLI/GitOps hiển thị operation state, WaitingForLock, policy errors và outputs an toàn nhất quán.
- [ ] Contract/integration/security/failure-injection tests chứng minh concurrency và quyền thực tế.
- [ ] Có dashboard, audit, alert và metric về contention, stale plans, recovery, backend availability, time to Ready.
- [ ] Platform team là owner vận hành state backend, runner và locking; kênh escalation được công bố.

### Kết luận

**Quản lý trạng thái IaC, khóa thao tác và quyền truy cập** là nền tảng của khả năng cấp phát hạ tầng an toàn trong Internal Developer Platform. State cho công cụ biết tài nguyên đang được quản lý như thế nào; locking phối hợp những thao tác có thể xung đột; authorization giới hạn ai được xem, thay đổi hay phục hồi dữ liệu có quyền lực lớn đối với hạ tầng.

Một IDP vận hành như sản phẩm nội bộ phải cung cấp **quy trình cấp phát có thể dự đoán và quan sát được**, từ yêu cầu qua plan, approval, apply đến verify và catalog. Khi state được phân vùng hợp lý, khóa đúng phạm vi, plan gắn với phiên bản đã duyệt, quyền runner được giới hạn và recovery có bằng chứng, developer có thể tự phục vụ mà không phải trực tiếp xử lý state hoặc giữ đặc quyền cloud rộng.
