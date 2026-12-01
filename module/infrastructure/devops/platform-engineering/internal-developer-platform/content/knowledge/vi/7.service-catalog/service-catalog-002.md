# Đăng ký dịch vụ mới và tiếp nhận dịch vụ có sẵn

Service catalog là danh mục có cấu trúc giúp tổ chức biết những dịch vụ phần mềm nào đang tồn tại, ai chịu trách nhiệm, chúng phục vụ mục đích gì, phụ thuộc vào thành phần nào và được vận hành ra sao. Đối với Internal Developer Platform (IDP), catalog còn là điểm kết nối giữa trải nghiệm tự phục vụ, project template, cấp phát tài nguyên, triển khai, bảo mật và vận hành.

Catalog chỉ hữu ích khi dữ liệu đủ tin cậy và được duy trì trong suốt vòng đời dịch vụ. Vì vậy, tổ chức cần có quy trình để đăng ký một dịch vụ mới ngay khi tạo dự án, đồng thời tiếp nhận những dịch vụ đã tồn tại từ trước nhưng chưa có metadata đầy đủ hoặc đang được quản lý ở nhiều hệ thống khác nhau.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, hai tình huống này có điểm bắt đầu khác nhau. Dịch vụ mới có thể được đăng ký ngay trong luồng tạo repository hoặc provisioning. Dịch vụ có sẵn cần được khám phá, xác minh danh tính, tìm chủ sở hữu, bổ sung quan hệ và đối soát thông tin trước khi đưa vào catalog. Cả hai đều cần một định danh ổn định, hợp đồng metadata rõ ràng và cơ chế duy trì dữ liệu sau khi đăng ký.

## 1. Service catalog giải quyết vấn đề gì?

Trong một tổ chức có nhiều nhóm phát triển, thông tin về dịch vụ thường nằm rải rác trong repository, file cấu hình triển khai, hệ thống cloud, dashboard, ticket và tài liệu nội bộ. Khi cần tìm một API, xác định người trực hoặc đánh giá tác động của một thay đổi, nhân viên phải ghép thông tin từ nhiều nơi.

Service catalog cung cấp một mô hình chung để tìm và hiểu các dịch vụ. Một bản ghi dịch vụ thường giúp trả lời:

- Dịch vụ có tên và định danh nào? Nó giải quyết mục đích nghiệp vụ gì?
- Nhóm nào sở hữu dịch vụ và liên hệ ở đâu?
- Repository, tài liệu, API và môi trường triển khai nằm ở đâu?
- Dịch vụ phụ thuộc vào database, queue, API hoặc nền tảng nào?
- Dịch vụ đang ở trạng thái nào trong vòng đời?
- Có dashboard, runbook, cảnh báo hoặc quy trình hỗ trợ nào?
- Những tiêu chuẩn và chính sách nào áp dụng cho dịch vụ?

Catalog giúp giảm thời gian tìm kiếm, hỗ trợ chuyển giao trách nhiệm, phân tích quan hệ phụ thuộc, lập kế hoạch nâng cấp và ngừng dịch vụ. Nó cũng tạo đầu vào cho các năng lực tự phục vụ: nền tảng có thể biết dịch vụ thuộc nhóm nào, môi trường nào và những tài nguyên nào được phép liên kết.

Catalog không tự động làm cho dịch vụ trở nên an toàn hoặc có thể vận hành. Một bản ghi có đủ trường nhưng sai owner, sai repository hoặc đã lỗi thời vẫn gây ra quyết định sai. Chất lượng catalog phụ thuộc vào cách đăng ký, xác minh, cập nhật và quản trị dữ liệu.

## 2. Đăng ký dịch vụ mới và tiếp nhận dịch vụ có sẵn

Hai luồng cùng tạo ra một bản ghi catalog nhưng cần cách tiếp cận khác nhau.

| Khía cạnh | Đăng ký dịch vụ mới | Tiếp nhận dịch vụ có sẵn |
|---|---|---|
| Điểm bắt đầu | Người dùng tạo dự án hoặc dịch vụ mới | Khám phá repository, workload hoặc tài nguyên đang tồn tại |
| Nguồn thông tin | Form tạo dịch vụ, template, self-service API và nhóm sở hữu | Repository, hệ thống triển khai, cloud inventory, tài liệu và phỏng vấn owner |
| Độ đầy đủ ban đầu | Có thể yêu cầu metadata bắt buộc trước khi tạo | Thường không đồng đều; cần xác minh và bổ sung dần |
| Định danh | Có thể cấp ID trong quy trình tạo | Cần đối chiếu để tránh tạo bản ghi trùng |
| Quan hệ phụ thuộc | Có thể khai báo từ đầu và bổ sung sau | Cần khám phá từ cấu hình, telemetry và xác nhận của nhóm |
| Rủi ro chính | Tạo bản ghi sai hoặc bỏ qua thông tin cần thiết | Nhận nhầm dịch vụ, owner không rõ, quan hệ thiếu hoặc dữ liệu cũ |
| Cách kiểm tra | Validate input và quyền trước khi tạo | Reconcile nhiều nguồn và xác nhận với chủ sở hữu |

Đăng ký mới thường có thể tích hợp vào golden path để người dùng chỉ khai báo thông tin một lần. Tiếp nhận dịch vụ có sẵn thường cần một giai đoạn khảo sát và làm sạch dữ liệu. Không nên coi việc import một danh sách tên repository là hoàn tất onboarding; catalog cần xác định được đâu là dịch vụ thực sự, ai chịu trách nhiệm và thông tin nào đã được xác minh.

## 3. Mô hình bản ghi dịch vụ

Một bản ghi catalog nên có cấu trúc nhất quán nhưng đủ linh hoạt để biểu diễn các loại thành phần khác nhau như API, ứng dụng web, worker, thư viện, database, nền tảng dùng chung hoặc tài liệu kỹ thuật.

### 3.1. Nhóm metadata cốt lõi

| Nhóm trường | Ví dụ | Mục đích |
|---|---|---|
| Identity | `service_id`, `name`, `kind`, `namespace` | Nhận diện duy nhất và phân loại thực thể |
| Description | `description`, `domain`, `tags` | Giúp tìm kiếm và hiểu mục đích |
| Ownership | `owner_team`, `technical_contact`, `support_channel` | Xác định trách nhiệm và kênh liên hệ |
| Source | `repository_url`, `source_metadata_path` | Liên kết với nơi quản lý mã nguồn và metadata khai báo |
| Runtime | `runtime`, `language`, `framework` | Hiểu nền tảng kỹ thuật của dịch vụ |
| Deployment | `environments`, `deployment_system`, `current_version` | Liên kết với trạng thái phát hành và môi trường |
| Dependencies | `depends_on`, `consumes`, `provides` | Mô tả quan hệ với dịch vụ và tài nguyên khác |
| Operations | `dashboard_url`, `runbook_url`, `alert_route` | Hỗ trợ theo dõi và xử lý sự cố |
| Governance | `data_classification`, `criticality`, `policy_status` | Xác định yêu cầu quản trị và kiểm soát |
| Lifecycle | `lifecycle`, `created_at`, `last_reviewed_at` | Theo dõi trạng thái và độ mới của bản ghi |

Không phải mọi loại thực thể đều cần mọi trường. Một thư viện có thể không có môi trường triển khai; một database có thể không có repository ứng dụng nhưng cần thông tin backup, retention và operator. Catalog nên dùng loại thực thể và schema phù hợp, thay vì bắt mọi thứ giả vờ là một dịch vụ API.

### 3.2. Định danh ổn định

Tên hiển thị có thể thay đổi, do đó không nên dùng tên làm định danh duy nhất. Mỗi dịch vụ cần một `service_id` ổn định. ID có thể được tạo bởi catalog hoặc một registry có thẩm quyền, miễn là có quy tắc duy nhất, không tái sử dụng tùy tiện và có thể liên kết tới các hệ thống khác.

Ví dụ:

```yaml
service_id: svc-invoice-api
name: invoice-api
kind: service
namespace: finance
```

Nếu dịch vụ đổi tên hoặc chuyển nhóm, ID vẫn giữ nguyên để lịch sử triển khai, quan hệ phụ thuộc, cảnh báo và báo cáo không bị tách thành nhiều thực thể. Nếu hai bản ghi được xác định là cùng một dịch vụ, cần có quy trình hợp nhất và giữ lại alias hoặc mapping cần thiết.

### 3.3. Phân biệt dịch vụ, component và resource

Catalog nên phân biệt các khái niệm:

- **Service:** đơn vị có mục đích nghiệp vụ hoặc kỹ thuật và có chủ sở hữu chịu trách nhiệm.
- **Component:** một phần cấu thành hoặc một năng lực được cung cấp bởi dịch vụ, chẳng hạn API, worker, frontend hoặc thư viện.
- **Resource:** tài nguyên được cấp hoặc sử dụng, chẳng hạn database, bucket, queue, namespace hoặc load balancer.
- **System / domain:** nhóm dịch vụ có liên hệ theo nghiệp vụ hoặc kiến trúc.

Một dịch vụ có thể gồm nhiều component và sử dụng nhiều resource. Một resource dùng chung có thể được nhiều dịch vụ sử dụng. Việc mô hình hóa quan hệ rõ ràng giúp catalog tránh tạo bản ghi dịch vụ trùng cho từng pod, container hoặc instance.

## 4. Xác định nguồn dữ liệu và quyền sở hữu metadata

Catalog có thể tổng hợp dữ liệu từ nhiều hệ thống, nhưng cần xác định nguồn có thẩm quyền cho từng nhóm trường. Nếu cùng một thuộc tính được chỉnh sửa ở nhiều nơi mà không có quy tắc, giá trị sẽ dễ xung đột.

| Thuộc tính | Nguồn có thẩm quyền có thể dùng | Cách catalog sử dụng |
|---|---|---|
| Service ID | Registry hoặc catalog | Khóa liên kết ổn định |
| Mô tả và domain | Metadata do owner khai báo hoặc catalog | Hiển thị và tìm kiếm |
| Owner team | Directory nhóm hoặc catalog workflow đã xác thực | Hiển thị trách nhiệm và kiểm tra quyền |
| Repository | Source control platform | Liên kết tới mã nguồn và trạng thái repository |
| Deployment state | Deployment platform hoặc orchestrator | Hiển thị môi trường, phiên bản và trạng thái quan sát |
| Resource inventory | Provisioning system hoặc cloud inventory | Liên kết tài nguyên được cấp |
| Policy status | Policy engine hoặc governance system | Hiển thị kết quả và thời điểm đánh giá |
| Dashboard và alert | Observability platform | Liên kết tới công cụ vận hành |

Đây là ví dụ phân công. Tổ chức cần quyết định hệ thống nào có thẩm quyền trong môi trường của mình. Catalog có thể sở hữu một số trường do người dùng khai báo, đồng thời chỉ lưu bản chiếu của trường khác. Khi một trường được đồng bộ từ nguồn ngoài, giao diện nên cho biết nguồn và thời điểm cập nhật.

Một nguyên tắc hữu ích là chỉ định một đường ghi chính thức cho mỗi thuộc tính. Nếu owner được quản lý trong directory nhóm, thay đổi owner cần được xác thực với directory hoặc workflow có quyền cập nhật directory. Catalog có thể cung cấp giao diện thuận tiện nhưng không nên âm thầm tạo ra một giá trị owner trái với hệ thống danh tính.

## 5. Luồng đăng ký một dịch vụ mới

Luồng đăng ký mới nên xuất hiện tự nhiên trong quá trình tạo dịch vụ. Người dùng không nên phải hoàn tất repository trước rồi mới tìm một biểu mẫu riêng để thêm catalog nếu nền tảng đã có đủ thông tin từ bước đầu.

```mermaid
flowchart TD
    A[Chọn template hoặc loại dịch vụ] --> B[Nhập metadata cần thiết]
    B --> C[Xác thực dữ liệu và quyền]
    C -->|Không hợp lệ| D[Hiển thị lỗi và cách sửa]
    D --> B
    C -->|Hợp lệ| E[Cấp service ID]
    E --> F[Tạo repository và cấu trúc ban đầu]
    F --> G[Đăng ký bản ghi catalog]
    G --> H[Liên kết owner, source và môi trường]
    H --> I[Trả kết quả và hướng dẫn bước tiếp theo]
```

### 5.1. Thu thập metadata đúng thời điểm

Ở thời điểm tạo dự án, chỉ yêu cầu những thông tin cần thiết để định danh, xác định owner và áp dụng chính sách. Các trường như dashboard hoặc phiên bản production có thể chưa tồn tại và được bổ sung khi dịch vụ triển khai.

Thông tin ban đầu có thể gồm:

- Tên dịch vụ và mô tả ngắn.
- Nhóm sở hữu và kênh liên hệ.
- Loại dịch vụ hoặc component.
- Domain hoặc hệ thống nghiệp vụ.
- Repository hoặc namespace dự kiến.
- Runtime hoặc loại template.
- Phân loại dữ liệu và mức độ quan trọng nếu cần cho policy.

Không nên yêu cầu người dùng điền thông tin mà nền tảng có thể xác định từ danh tính hoặc lựa chọn template. Tuy nhiên, những trường ảnh hưởng đến quyền, dữ liệu và trách nhiệm cần được xác nhận từ nguồn đáng tin cậy.

### 5.2. Xác thực trước khi tạo

Kiểm tra tên hợp lệ và không xung đột, owner tồn tại, người yêu cầu có quyền tạo dịch vụ cho nhóm, loại dịch vụ được hỗ trợ và metadata bắt buộc theo policy. Lỗi nên chỉ rõ trường và nguyên nhân. Ví dụ, “owner team không tồn tại” khác với “người yêu cầu không có quyền tạo dịch vụ trong team này”.

### 5.3. Tạo ID và liên kết tài nguyên

Service ID cần được tạo một lần và truyền xuyên suốt các bước tạo repository, cấu hình pipeline, đăng ký resource và triển khai. Nếu một bước sau đó thất bại, hệ thống cần giữ trạng thái của yêu cầu để người dùng có thể tiếp tục hoặc thử lại an toàn.

Một lần tạo repository thành công nhưng ghi catalog thất bại không nên khiến người dùng tạo lại toàn bộ dự án. Quy trình cần hỗ trợ idempotency hoặc kiểm tra tài nguyên đã tồn tại, sau đó tiếp tục bước còn thiếu.

### 5.4. Hoàn thiện metadata theo vòng đời

Không phải tất cả metadata đều có ở thời điểm tạo. Khi pipeline đầu tiên chạy, nền tảng có thể bổ sung liên kết build; khi triển khai staging, có thể đăng ký môi trường; khi tạo dashboard, liên kết observability được thêm vào. Mỗi lần cập nhật cần ghi nguồn, thời điểm và owner của dữ liệu.

## 6. Luồng tiếp nhận dịch vụ có sẵn

Tiếp nhận dịch vụ có sẵn (service onboarding) là quá trình đưa các dịch vụ đã tồn tại vào catalog với định danh, owner, metadata và quan hệ đã được xác minh. Đây thường là công việc khám phá nhiều nguồn, vì thông tin cũ có thể không đồng nhất hoặc không còn đúng.

### 6.1. Khám phá ứng viên

Nguồn ứng viên có thể gồm:

- Danh sách repository trong source control.
- Workload đang chạy trong cluster hoặc tài khoản cloud.
- API gateway, DNS và load balancer.
- Inventory của database, queue, bucket và các tài nguyên khác.
- Pipeline CI/CD và lịch sử triển khai.
- Tài liệu kiến trúc, runbook và danh sách hệ thống nghiệp vụ.
- Danh sách do các nhóm sản phẩm cung cấp.

Không phải mỗi repository hay workload là một service riêng. Một repository có thể chứa nhiều service; một service có thể được triển khai thành nhiều workload; một job định kỳ có thể là component của một service khác. Cần xác định thực thể ở cấp độ có owner, mục đích và vòng đời riêng.

### 6.2. Chuẩn hóa và khử trùng lặp

Trước khi tạo bản ghi, hãy so sánh ứng viên với catalog hiện tại theo các dấu hiệu như repository URL, service ID, namespace, endpoint, metadata file, nhóm sở hữu và quan hệ triển khai. Không dựa duy nhất vào tên vì các dịch vụ có thể trùng tên hoặc đổi tên.

Nếu phát hiện hai bản ghi có khả năng là cùng một dịch vụ, cần xác minh với owner hoặc nguồn có thẩm quyền trước khi hợp nhất. Giữ lại alias, lịch sử và liên kết cũ để người dùng không mất dấu vết.

### 6.3. Xác minh chủ sở hữu

Một trong những bước quan trọng nhất là xác định nhóm thực sự chịu trách nhiệm. Có thể bắt đầu từ CODEOWNERS, metadata repository, nhóm commit gần đây, lịch trực, thông tin deployment hoặc tài liệu. Tuy nhiên, các tín hiệu này chỉ là bằng chứng hỗ trợ; nhóm commit nhiều nhất chưa chắc là owner chính thức.

Quy trình nên yêu cầu một người hoặc nhóm có thẩm quyền xác nhận quyền sở hữu. Nếu chưa tìm được owner, bản ghi có thể được đánh dấu `owner_unknown` hoặc trạng thái cần xác minh, kèm nhóm tiếp nhận tạm thời nếu tổ chức có quy định. Không nên tự gán owner chỉ để làm đầy trường bắt buộc.

### 6.4. Thu thập metadata và quan hệ

Khi đã xác định được thực thể và owner, bổ sung các trường cốt lõi: mô tả, domain, repository, loại dịch vụ, runtime, môi trường, tài liệu, dashboard, runbook và phân loại dữ liệu. Tiếp theo, xác định các quan hệ như cung cấp API cho dịch vụ nào, sử dụng database nào, phát sự kiện vào queue nào và chạy trên nền tảng nào.

Quan hệ có thể được khám phá từ cấu hình hoặc telemetry nhưng cần phân biệt mức độ chắc chắn. Một kết nối mạng quan sát được có thể là phụ thuộc thực tế, nhưng cũng có thể là truy cập tạm thời hoặc kiểm tra sức khỏe. Với quan hệ quan trọng, hãy xác nhận cùng owner.

### 6.5. Đối soát và công bố

So sánh metadata đã thu thập với nguồn có thẩm quyền, kiểm tra định danh và quan hệ, xác nhận owner rồi mới công bố trạng thái đã tiếp nhận. Nếu còn thiếu trường không bắt buộc, có thể công bố bản ghi với trạng thái metadata chưa đầy đủ và danh sách việc cần hoàn thiện. Nếu thiếu owner hoặc chưa rõ dịch vụ là gì, không nên đánh dấu onboarding hoàn tất.

## 7. Trạng thái onboarding và mức độ tin cậy

Một quy trình tiếp nhận cần thể hiện tiến độ và độ tin cậy. Ví dụ các trạng thái:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Discovered | Phát hiện ứng viên từ một nguồn | Có bằng chứng về thực thể hoặc workload |
| Candidate | Được xác định là ứng viên dịch vụ | Đã loại bớt bản ghi trùng rõ ràng |
| Owner pending | Chưa xác nhận owner | Có nhóm hoặc đầu mối đang xác minh |
| Metadata pending | Owner đã xác nhận nhưng còn thiếu thông tin cần thiết | Có danh sách trường cần bổ sung |
| Validating | Đang đối soát nguồn và quan hệ | Các kiểm tra định danh, quyền và nguồn đang chạy |
| Registered | Bản ghi đã được công bố và có owner hợp lệ | Các điều kiện tối thiểu đã đạt |
| Needs review | Dữ liệu cũ, xung đột hoặc cần xác nhận lại | Có người chịu trách nhiệm xử lý |
| Retired | Dịch vụ đã ngừng | Quy trình decommission được xác nhận |

Không phải mọi catalog cần đúng các tên trạng thái này. Mục tiêu là phân biệt bản ghi mới phát hiện, bản ghi đã xác minh và bản ghi đã đăng ký đầy đủ. Người dùng không nên nhìn thấy một dịch vụ như đã được chứng nhận chỉ vì nó xuất hiện trong danh sách.

Có thể bổ sung mức tin cậy cho từng trường, ví dụ `verified`, `inferred` hoặc `stale`. Owner có thể được xác nhận bởi directory, trong khi dependency chỉ được suy ra từ cấu hình và cần kiểm tra thêm. Mức tin cậy giúp người dùng biết phần nào có thể dựa vào khi ra quyết định.

## 8. Ví dụ metadata và quy tắc xác thực

Một bản ghi dịch vụ đã được tiếp nhận có thể trông như sau:

```yaml
service_id: svc-invoice-api
name: invoice-api
kind: service
domain: finance
description: API xu ly hoa don
owner:
  team_id: team-finance
  verified: true
source:
  repository: https://git.example.internal/finance/invoice-api
  metadata_path: catalog-info.yaml
runtime: node
environments:
  - staging
  - production
links:
  documentation: https://docs.example.internal/invoice-api
  runbook: https://ops.example.internal/runbooks/invoice-api
lifecycle: production
catalog_status: registered
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Khi thiết kế schema thực tế, cần xác định kiểu dữ liệu, trường bắt buộc, quy tắc URL, cách biểu diễn danh sách môi trường, định danh owner và phiên bản schema.

Ví dụ một số quy tắc xác thực:

| Trường | Quy tắc | Lý do |
|---|---|---|
| `service_id` | Duy nhất, ổn định, không tái sử dụng tùy tiện | Tránh liên kết nhầm và giữ lịch sử |
| `name` | Tuân theo quy tắc tên và có thể trùng ở namespace khác nếu được phép | Hỗ trợ hiển thị và tìm kiếm |
| `owner.team_id` | Tham chiếu tới nhóm hợp lệ | Bảo đảm trách nhiệm có thể liên hệ |
| `repository` | URL hợp lệ và truy cập được theo quyền phù hợp | Liên kết tới nguồn mã |
| `lifecycle` | Nằm trong tập trạng thái được định nghĩa | Giúp quản lý vòng đời nhất quán |
| `dependencies` | Tham chiếu tới ID thực thể tồn tại hoặc được đánh dấu pending | Tránh quan hệ mồ côi |
| `runbook` | Liên kết hợp lệ nếu được yêu cầu cho loại dịch vụ | Hỗ trợ vận hành |

Không nên kiểm tra URL bằng cách chỉ xác nhận chuỗi có dạng HTTP. Cần xác định link có truy cập được trong môi trường phù hợp, có quyền đúng và trỏ tới tài liệu liên quan hay không. Tương tự, owner không chỉ là một chuỗi không rỗng; cần xác minh nhóm tồn tại và được phép chịu trách nhiệm.

## 9. Khai báo metadata trong repository và tự động đồng bộ

Để giảm thao tác nhập liệu, có thể cho phép dịch vụ khai báo metadata trong repository bằng một file có cấu trúc. Ví dụ, `catalog-info.yaml` hoặc định dạng tương đương được kiểm tra trong pipeline rồi đồng bộ tới catalog.

Ưu điểm của metadata-as-code:

- Metadata thay đổi cùng quy trình review mã nguồn.
- Lịch sử thay đổi được lưu trong version control.
- Có thể kiểm tra schema và quy tắc trước khi merge.
- Nhóm sở hữu có thể tự cập nhật mô tả, tag và quan hệ theo quy trình quen thuộc.
- Catalog có thể tái tạo hoặc đồng bộ từ khai báo đã được version hóa.

Tuy nhiên, không phải mọi trường đều nên do repository tự khai báo. Trạng thái triển khai thực tế nên đến từ hệ thống triển khai; owner có thể cần được xác thực với directory; policy status cần đến từ policy engine. File metadata có thể khai báo thông tin mong muốn nhưng không nên tự tuyên bố một kiểm soát đã được đáp ứng nếu không có bằng chứng.

Pipeline có thể thực hiện các bước:

1. Phát hiện file metadata trong repository.
2. Kiểm tra schema và phiên bản.
3. Kiểm tra service ID, owner và tham chiếu.
4. Đánh giá quyền người thay đổi file và các trường nhạy cảm.
5. Gửi metadata đã được chấp nhận tới catalog API.
6. Ghi nhận phiên bản nguồn và kết quả đồng bộ.

Catalog API nên xử lý cập nhật lặp an toàn. Nếu pipeline chạy lại cùng một phiên bản metadata, nó không nên tạo thêm bản ghi mới. Nếu hai nguồn cùng cập nhật một trường, quy tắc ownership cần quyết định nguồn nào có thẩm quyền.

## 10. Tiếp nhận theo lô và quản lý danh mục lớn

Khi tổ chức có hàng trăm hoặc hàng nghìn dịch vụ, tiếp nhận từng dịch vụ qua một biểu mẫu thủ công sẽ tốn thời gian. Có thể dùng quy trình theo lô với discovery, import, xác minh và phân công owner.

Một cách tiếp cận:

1. Thu thập ứng viên từ source control, cloud inventory, orchestrator và deployment platform.
2. Chuẩn hóa tên, URL, tag và định danh nguồn.
3. Ghép ứng viên với bản ghi catalog hiện có để phát hiện trùng.
4. Nhóm theo domain, namespace hoặc nhóm kỹ thuật để phân công xác minh.
5. Gửi danh sách cho các nhóm xác nhận owner và mục đích.
6. Tạo bản ghi ở trạng thái pending cho các trường chưa xác minh.
7. Chạy kiểm tra chất lượng và công bố những bản ghi đạt điều kiện.
8. Theo dõi tỷ lệ hoàn thành và nhắc các nhóm cập nhật dữ liệu còn thiếu.

Import theo lô cần có khả năng preview trước khi ghi, báo cáo bản ghi mới, bản ghi được cập nhật, bản ghi trùng và xung đột. Không nên tự động hợp nhất hoặc ghi đè dữ liệu quan trọng chỉ dựa trên suy luận tên.

Với catalog lớn, nên ưu tiên onboarding theo rủi ro và giá trị: dịch vụ production quan trọng, dịch vụ có nhiều consumer, dịch vụ xử lý dữ liệu nhạy cảm hoặc dịch vụ thường xuyên có sự cố nên được xác minh trước. Các thành phần ít quan trọng có thể tiếp nhận theo đợt sau với yêu cầu metadata phù hợp.

## 11. Cập nhật, kiểm tra độ mới và quản trị dữ liệu

Đăng ký chỉ là điểm bắt đầu. Metadata có thể lỗi thời khi nhóm đổi owner, repository chuyển vị trí, endpoint thay đổi, dịch vụ được chia tách hoặc môi trường bị ngừng.

Catalog cần quy định cách cập nhật:

- Owner tự cập nhật trường do nhóm sở hữu qua portal hoặc repository.
- Trường được quản lý bởi hệ thống khác được đồng bộ từ nguồn có thẩm quyền.
- Các trường quan trọng có thời điểm xác minh gần nhất.
- Các bản ghi lâu không được xác nhận có thể chuyển sang `needs_review`.
- Khi owner hoặc nhóm không còn tồn tại, cần quy trình chuyển giao trách nhiệm.
- Mọi thay đổi quan trọng cần có lịch sử hoặc audit trail.

Một số metadata có thể có thời hạn rà soát. Ví dụ, owner và runbook của dịch vụ production có thể cần xác nhận định kỳ; mô tả ít quan trọng có thể được rà soát khi có thay đổi. Tần suất cần dựa trên rủi ro và tốc độ thay đổi của dữ liệu.

Không nên coi một trường chưa cập nhật là đúng chỉ vì nó có giá trị. Giao diện nên thể hiện thời điểm đồng bộ hoặc xác minh, đặc biệt với owner, trạng thái triển khai, policy và thông tin hỗ trợ.

## 12. Quan hệ phụ thuộc và tác động kiến trúc

Catalog trở nên có giá trị hơn khi nó mô hình hóa quan hệ giữa dịch vụ, component, resource và system. Ví dụ:

- `invoice-api` **depends on** database `invoice-db`.
- `invoice-api` **publishes to** queue `invoice-events`.
- `billing-portal` **consumes** API do `invoice-api` cung cấp.
- `invoice-api` **runs on** Kubernetes workload trong môi trường staging.
- `invoice-api` **owned by** `team-finance`.

Các quan hệ này hỗ trợ phân tích ảnh hưởng khi thay đổi API, nâng cấp database, ngừng queue hoặc thay đổi nền tảng. Tuy nhiên, cần phân biệt quan hệ khai báo với quan hệ quan sát. Một dependency được khai báo trong cấu hình có thể chưa được sử dụng; một kết nối quan sát được có thể chỉ là truy cập tạm thời.

Nên lưu loại quan hệ, chiều quan hệ, nguồn bằng chứng và thời điểm cập nhật. Với dependency quan trọng, yêu cầu owner xác nhận. Khi phát hiện quan hệ không còn tồn tại, cần cập nhật hoặc đánh dấu cần xem xét thay vì xóa lịch sử một cách âm thầm.

## 13. Bảo mật và quyền trong quy trình đăng ký

Catalog chứa thông tin có thể nhạy cảm như topology nội bộ, endpoint, owner, đường dẫn tài liệu vận hành và quan hệ phụ thuộc. Vì vậy, quy trình đăng ký cần kiểm soát cả quyền ghi lẫn quyền đọc.

- Chỉ người có quyền mới được đăng ký dịch vụ cho một nhóm hoặc namespace.
- Không cho phép người dùng tự gán owner của nhóm khác nếu không có quyền xác nhận.
- Kiểm tra metadata đầu vào để tránh nội dung độc hại, đường dẫn không an toàn hoặc liên kết giả mạo.
- Không lưu secret, token, private key hoặc thông tin xác thực trong metadata catalog.
- Phân loại trường và áp dụng quyền xem theo vai trò khi cần.
- Ghi audit cho việc tạo, thay owner, thay định danh, cập nhật quan hệ và ngừng dịch vụ.
- Dùng service account hoặc token có quyền tối thiểu cho quá trình đồng bộ tự động.
- Không để file metadata trong repository có thể ghi đè những trường chỉ nguồn có thẩm quyền khác mới được cập nhật.

Catalog không nên là nơi lưu credential để truy cập dashboard hoặc database. Nó có thể lưu liên kết và hướng dẫn, sau đó chuyển người dùng tới hệ thống đích với cơ chế xác thực tương ứng.

## 14. Xử lý trường hợp khó

### 14.1. Không tìm được owner

Không tự gán owner theo suy đoán. Đánh dấu bản ghi cần xác minh, lưu bằng chứng đã tìm và chuyển tới đầu mối quản trị phù hợp. Với dịch vụ production có rủi ro cao, tổ chức có thể cần chỉ định owner tạm thời để tiếp nhận cảnh báo và điều phối việc xác minh.

### 14.2. Một repository chứa nhiều dịch vụ

Tạo các bản ghi service riêng nếu các thành phần có mục đích, owner hoặc vòng đời độc lập; liên kết chúng với cùng repository hoặc system. Không tạo một bản ghi duy nhất chỉ vì chúng nằm trong cùng repo.

### 14.3. Một dịch vụ có nhiều repository

Catalog có thể lưu nhiều liên kết source hoặc component. Cần xác định repository nào chứa ứng dụng, cấu hình triển khai, thư viện dùng chung hoặc tài liệu. Tránh trường `repository_url` đơn trị nếu mô hình thực tế cần nhiều nguồn.

### 14.4. Dịch vụ đã tồn tại nhưng không còn chạy

Xác minh với owner và lịch sử vận hành trước khi đánh dấu retired. Có thể dịch vụ đang tạm dừng, chỉ chạy theo lịch hoặc chỉ hoạt động trong một mùa vụ. Trạng thái không hoạt động tại một thời điểm không tự động chứng minh dịch vụ đã ngừng vòng đời.

### 14.5. Hai nguồn bất đồng

Không chọn giá trị mới nhất theo thời gian một cách máy móc. Xác định nguồn có thẩm quyền của thuộc tính, ghi nhận xung đột và chuyển xử lý cho owner nếu cần. Timestamp giúp đánh giá độ mới nhưng không thay thế quyền sở hữu dữ liệu.

### 14.6. Owner từ chối nhận dịch vụ

Ghi nhận lý do và xác định liệu owner đã thay đổi, dịch vụ thuộc một nhóm khác hay thực thể bị nhận diện sai. Nếu không có nhóm nhận trách nhiệm, bản ghi cần giữ trạng thái chưa xác minh và được chuyển tới quy trình quản trị danh mục.

## 15. Đo lường chất lượng đăng ký và onboarding

Nên đo cả tốc độ đăng ký và chất lượng dữ liệu sau khi hoàn tất. Một catalog có nhiều bản ghi nhưng thiếu owner hoặc quan hệ sai không phải là kết quả tốt.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Registration completion rate | Tỷ lệ yêu cầu đăng ký mới hoàn tất trên tổng yêu cầu hợp lệ | Đánh giá luồng tạo dịch vụ |
| Onboarding coverage | Số dịch vụ đã được tiếp nhận trên tổng số ứng viên đã xác định | Đánh giá độ bao phủ catalog |
| Owner verification rate | Tỷ lệ dịch vụ có owner đã xác minh | Đánh giá khả năng quy trách nhiệm |
| Metadata completeness | Tỷ lệ trường bắt buộc có giá trị hợp lệ | Đánh giá mức đầy đủ dữ liệu |
| Duplicate record rate | Tỷ lệ bản ghi trùng được phát hiện | Đánh giá chất lượng định danh và import |
| Time to register | Thời gian từ yêu cầu hợp lệ đến khi bản ghi được công bố | Đánh giá tốc độ tự phục vụ |
| Time to onboard existing service | Thời gian từ phát hiện ứng viên đến khi owner và metadata cốt lõi được xác minh | Đánh giá công sức tiếp nhận |
| Stale metadata rate | Tỷ lệ bản ghi vượt thời hạn xác minh hoặc đồng bộ | Đánh giá độ mới |
| Dependency coverage | Tỷ lệ dịch vụ quan trọng có quan hệ phụ thuộc được khai báo hoặc xác nhận | Đánh giá khả năng phân tích tác động |
| Manual intervention rate | Tỷ lệ onboarding cần đội catalog xử lý thủ công | Tìm điểm nghẽn tự động hóa |

Các chỉ số cần định nghĩa rõ mẫu số và tiêu chí hoàn tất. Ví dụ, coverage không nên tính một ứng viên chưa xác định được có phải service hay không như một dịch vụ đã tiếp nhận. Metadata completeness cũng cần phân biệt trường bắt buộc theo loại dịch vụ với trường chưa áp dụng.

Không nên đặt mục tiêu tăng số bản ghi bằng mọi giá. Một bản ghi được xác minh owner, định danh và mục đích có giá trị hơn nhiều bản ghi được import tự động nhưng không ai chịu trách nhiệm.

## 16. Lộ trình triển khai trong IDP

Một cách triển khai thực tế có thể chia thành các giai đoạn:

1. **Định nghĩa mô hình catalog:** xác định loại thực thể, service ID, schema, quan hệ và owner của từng trường.
2. **Thiết kế luồng đăng ký mới:** tích hợp catalog API vào template hoặc self-service workflow; xác thực owner và định danh trước khi tạo.
3. **Chọn một nhóm dịch vụ thí điểm:** kiểm tra luồng tạo mới từ đầu tới cuối và xác nhận dữ liệu sau khi triển khai.
4. **Khám phá dịch vụ có sẵn:** thu thập ứng viên từ repository và inventory, khử trùng lặp, phân nhóm và xác minh owner.
5. **Tiếp nhận theo mức ưu tiên:** bắt đầu từ dịch vụ production quan trọng và các thành phần có nhiều phụ thuộc.
6. **Tự động đồng bộ:** dùng metadata-as-code, API hoặc sự kiện cho các trường phù hợp; giữ quyền sở hữu rõ theo từng thuộc tính.
7. **Thiết lập quản trị dữ liệu:** quy định rà soát, chuyển owner, xử lý xung đột, ngừng dịch vụ và audit.
8. **Đo lường và cải tiến:** theo dõi độ bao phủ, owner verification, dữ liệu cũ, bản ghi trùng và thời gian onboarding.

Không cần chờ catalog hoàn hảo mới đưa vào sử dụng. Có thể công bố từng nhóm dịch vụ với trạng thái và mức độ tin cậy rõ ràng, sau đó cải thiện theo ưu tiên. Điều cần tránh là trình bày bản ghi chưa xác minh như dữ liệu chính thức.

## 17. Danh sách kiểm tra

### Đăng ký dịch vụ mới

- [ ] Có loại thực thể và service ID ổn định.
- [ ] Tên, mô tả, domain và owner được xác thực.
- [ ] Người yêu cầu có quyền đăng ký dịch vụ cho nhóm tương ứng.
- [ ] Metadata ban đầu được thu thập ở thời điểm phù hợp.
- [ ] Repository, template và catalog được liên kết.
- [ ] Quy trình hỗ trợ retry và idempotency khi một bước thất bại.
- [ ] Metadata được bổ sung khi môi trường, deployment và vận hành hình thành.

### Tiếp nhận dịch vụ có sẵn

- [ ] Ứng viên được khám phá từ các nguồn phù hợp.
- [ ] Repository, workload và service được phân biệt.
- [ ] Bản ghi trùng được kiểm tra trước khi tạo mới.
- [ ] Owner được xác minh với nguồn đáng tin cậy hoặc đầu mối có thẩm quyền.
- [ ] Metadata và quan hệ phụ thuộc được đối soát.
- [ ] Trường suy luận, chưa xác minh hoặc đã cũ được đánh dấu rõ.
- [ ] Bản ghi chỉ được đánh dấu registered khi đạt điều kiện tối thiểu.

### Duy trì catalog

- [ ] Mỗi trường có nguồn có thẩm quyền và đường cập nhật.
- [ ] Có lịch rà soát hoặc cơ chế phát hiện dữ liệu cũ.
- [ ] Có audit cho thay đổi quan trọng.
- [ ] Quyền đọc và ghi được kiểm soát.
- [ ] Có quy trình chuyển owner, hợp nhất bản ghi và ngừng dịch vụ.
- [ ] Có chỉ số về độ đầy đủ, độ mới, bản ghi trùng và chất lượng owner.

## 18. Bài tập áp dụng

Chọn một dịch vụ mới và một dịch vụ đã chạy trong tổ chức. Với dịch vụ mới, mô tả các trường cần thu thập, cách tạo service ID, xác thực owner và tích hợp đăng ký catalog vào luồng tạo repository. Với dịch vụ có sẵn, xác định các nguồn cần khám phá, cách phát hiện bản ghi trùng, bằng chứng xác minh owner và những quan hệ phụ thuộc cần bổ sung.

Sau đó thiết kế một trạng thái onboarding cho mỗi dịch vụ, chỉ rõ điều kiện để được xem là `registered`. Chọn ba chỉ số để theo dõi chất lượng và giải thích cách xử lý khi owner chưa xác minh hoặc hai nguồn dữ liệu bất đồng.

## Kết luận

Đăng ký dịch vụ mới và tiếp nhận dịch vụ có sẵn là hai luồng quan trọng để xây dựng service catalog đáng tin cậy. Luồng đăng ký mới nên gắn với quá trình tạo dịch vụ và thu thập metadata cốt lõi ngay từ đầu. Luồng tiếp nhận dịch vụ có sẵn cần khám phá, khử trùng lặp, xác minh owner, đối soát nguồn và công bố mức độ tin cậy. Khi định danh ổn định, quyền sở hữu dữ liệu, quan hệ phụ thuộc và vòng đời được quản lý rõ ràng, catalog trở thành nền tảng thông tin có thể hỗ trợ tự phục vụ, vận hành và quyết định kiến trúc.
