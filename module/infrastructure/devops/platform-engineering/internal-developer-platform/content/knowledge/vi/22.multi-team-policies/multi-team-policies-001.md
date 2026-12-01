# Xác định đơn vị thuê dùng nền tảng theo đội ngũ, sản phẩm hoặc tổ chức

## Chọn đúng ranh giới để quản lý tài nguyên và trách nhiệm

Một Internal Developer Platform (IDP) thường phục vụ nhiều nhóm phát triển, nhiều sản phẩm và đôi khi nhiều đơn vị pháp lý hoặc tổ chức. Các nhóm cùng sử dụng một control plane, service catalog, pipeline, runtime và dịch vụ nền tảng, nhưng có thể cần quyền truy cập, quota, ngân sách, dữ liệu và mức cô lập khác nhau. Vì vậy, nền tảng cần xác định đơn vị nào được xem là một tenant và những phạm vi nào chỉ là nhóm sở hữu hoặc phân loại tài nguyên.

Tenant là ranh giới quản lý mà Platform dùng để áp dụng một hoặc nhiều chính sách như quyền truy cập, quota, phân bổ chi phí, cô lập dữ liệu và vòng đời tài nguyên. Tùy tổ chức, tenant có thể tương ứng với một tổ chức, một sản phẩm hoặc một đội ngũ. Không có một lựa chọn đúng cho mọi công ty; ranh giới cần phản ánh cách tổ chức chịu trách nhiệm về tài nguyên, rủi ro và chi phí.

Nếu chọn tenant quá rộng, nhiều nhóm có thể chia sẻ quyền và quota ngoài ý muốn. Nếu chọn quá nhỏ, Platform phải quản lý quá nhiều tenant, cấu hình lặp lại và quan hệ chia sẻ phức tạp. Nếu dùng lẫn tenant, owner và product như một khái niệm, hệ thống sẽ khó trả lời ai chịu trách nhiệm, chi phí thuộc về đâu và ai được phép truy cập.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cần xác định tenant model trước khi mở rộng self-service provisioning, service catalog, policy engine, billing allocation và các khả năng đa nhóm. Mô hình tốt giúp lập trình viên tự phục vụ trong phạm vi rõ ràng, còn đội nền tảng áp dụng guardrail nhất quán.

## Phân biệt tenant với tổ chức, đội ngũ, sản phẩm và workspace

Các đơn vị này có thể liên quan nhưng không đồng nghĩa:

| Đơn vị | Vai trò | Ví dụ |
|---|---|---|
| Organization | Phạm vi doanh nghiệp hoặc đơn vị pháp lý, thường quản lý danh tính, hợp đồng và guardrail cấp cao | Công ty Example |
| Tenant | Ranh giới quản lý do Platform dùng để áp dụng quyền, quota, billing hoặc isolation | tenant-commerce |
| Product | Nhóm chức năng hoặc sản phẩm phục vụ một nhóm người dùng/nghiệp vụ | Commerce |
| Team | Nhóm người chịu trách nhiệm xây dựng và vận hành | team-orders |
| Project | Phạm vi công việc hoặc tài nguyên có mục tiêu cụ thể | orders-platform |
| Workspace | Môi trường làm việc hoặc không gian tài nguyên của developer | workspace-linh |
| Service | Thành phần phần mềm có vòng đời và owner | orders-api |
| Environment | Ngữ cảnh chạy ứng dụng | development, staging, production |

Một organization có thể chứa nhiều product và team. Một product có thể được xây dựng bởi nhiều team; một team có thể hỗ trợ nhiều product. Một team có thể tạo nhiều project, workspace và service. Vì vậy, không nên ép các quan hệ tổ chức thành một cây đơn giản nếu thực tế có quan hệ nhiều-nhiều.

Tenant là một quyết định thiết kế của Platform. Ví dụ, team-orders có thể là owner của orders-api nhưng tenant chịu trách nhiệm về quota và billing lại là product-commerce. Nếu service được dùng chung bởi nhiều sản phẩm, nó có thể thuộc tenant nền tảng dùng chung, trong khi catalog vẫn ghi các product consumer.

### Tenant không nhất thiết là đơn vị sở hữu

Một tenant có thể bao gồm nhiều team và nhiều service. Owner của từng service vẫn là team chịu trách nhiệm vận hành. Ngược lại, một team có thể sở hữu service nằm trong tenant khác nếu tổ chức dùng tenant theo product hoặc cost center.

Nên tách rõ các thuộc tính:

- `tenantId`: ranh giới áp dụng chính sách tenancy.
- `organizationId`: tổ chức cha.
- `productId`: sản phẩm liên quan.
- `ownerTeamId`: nhóm chịu trách nhiệm về service hoặc resource.
- `projectId`: phạm vi dự án nếu có.
- `environment`: môi trường triển khai.

Không nên sao chép một giá trị vào tất cả các trường chỉ để đơn giản hóa dữ liệu. Mỗi trường phải có định nghĩa, nguồn sự thật và mục đích riêng.

### Tenant không đồng nghĩa với hard isolation

Tenant là một ranh giới logic trong mô hình quản lý. Mức cô lập kỹ thuật có thể khác nhau: namespace riêng, database/schema riêng, cloud account riêng hoặc cluster riêng. Một tenant có thể dùng chung cluster với tenant khác nhưng được bảo vệ bằng network policy, RBAC, quota và data partitioning. Với dữ liệu hoặc workload có mức rủi ro cao, có thể cần account hoặc cluster tách biệt.

Do đó, cần xác định hai quyết định riêng:

1. Ai thuộc tenant nào và tenant được phép quản lý những resource nào?
2. Tenant cần mức cô lập kỹ thuật nào đối với control plane, runtime, network, storage và dữ liệu?

Gộp hai quyết định này thành một khái niệm sẽ khiến Platform khó hỗ trợ các mức bảo vệ khác nhau.

## Ba lựa chọn phổ biến: organization, product và team

### Organization-level tenant

Mỗi tổ chức hoặc đơn vị pháp lý được mô hình hóa thành một tenant. Các team và product bên trong cùng tổ chức hoạt động dưới tenant đó.

Phù hợp khi:

- Các team dùng chung identity provider, hợp đồng và guardrail bảo mật.
- Ngân sách hoặc trách nhiệm chi phí được quản lý tập trung.
- Dữ liệu giữa các đơn vị trong cùng tổ chức được phép chia sẻ theo quyền.
- Platform cần một ranh giới rõ giữa các công ty con, đối tác hoặc đơn vị pháp lý.

Ưu điểm là số tenant ít hơn, quản lý danh tính và chính sách cấp cao tương đối đơn giản. Hạn chế là quota, billing và isolation theo team/product phải được mô hình hóa thêm ở các cấp con. Nếu chỉ có organization tenant, Platform không thể mặc định rằng mọi team trong tổ chức được truy cập mọi tài nguyên.

### Product-level tenant

Mỗi sản phẩm hoặc miền nghiệp vụ được mô hình hóa thành tenant. Các team đóng góp cho product cùng sử dụng tài nguyên, quota và policy của tenant đó.

Phù hợp khi:

- Product có ngân sách, roadmap và trách nhiệm vận hành riêng.
- Nhiều team cùng xây dựng một sản phẩm.
- Tài nguyên, dữ liệu và dependency cần được quản lý theo ranh giới sản phẩm.
- Product có thể được chuyển giao giữa các team mà không đổi tenant.

Ưu điểm là chi phí và tài nguyên được nhóm theo giá trị sản phẩm, ít phụ thuộc vào thay đổi cơ cấu team. Hạn chế là một team làm việc trên nhiều product cần nhiều membership; shared platform service hoặc capability dùng chung cần mô hình ownership riêng.

### Team-level tenant

Mỗi team được mô hình hóa thành tenant. Team quản lý service, workspace, quota và tài nguyên trong phạm vi được giao.

Phù hợp khi:

- Team có quyền tự chủ và ngân sách riêng.
- Các nhóm có mức độ tin cậy hoặc nhu cầu isolation khác nhau.
- Owner vận hành và người phê duyệt chủ yếu nằm trong team.
- Platform muốn cung cấp self-service theo nhóm chịu trách nhiệm trực tiếp.

Ưu điểm là ownership và quota dễ gắn với đơn vị thực thi. Hạn chế là team có thể được đổi tên, chia, nhập hoặc chuyển người thường xuyên; một product có nhiều team sẽ cần tổng hợp quota, cost và policy từ nhiều tenant.

### So sánh nhanh

| Tiêu chí | Organization tenant | Product tenant | Team tenant |
|---|---|---|---|
| Ranh giới chính | Đơn vị tổ chức/pháp lý | Sản phẩm hoặc miền nghiệp vụ | Nhóm vận hành |
| Số tenant | Thường ít | Trung bình | Có thể nhiều |
| Billing | Cấp tổ chức, cần phân bổ xuống dưới | Gắn gần với product budget | Gắn trực tiếp team/cost center |
| Ownership service | Cần metadata team riêng | Product và team cùng được biểu diễn | Thường gần với tenant |
| Team thay đổi cơ cấu | Ít ảnh hưởng tenant | Ít ảnh hưởng nếu product ổn định | Có thể cần chuyển tenant |
| Product có nhiều team | Hỗ trợ qua quan hệ team/product | Tự nhiên | Cần tổng hợp nhiều team tenant |
| Isolation giữa đơn vị pháp lý | Rõ ở cấp organization | Cần tenant cha hoặc policy bổ sung | Cần tenant cha hoặc policy bổ sung |
| Quản trị | Tập trung | Theo sản phẩm | Phân quyền chi tiết cho từng team |

## Mô hình phân cấp và kết hợp

### Dùng hierarchy khi tổ chức có nhiều cấp trách nhiệm

Nhiều IDP cần mô hình phân cấp, chẳng hạn:

~~~text
Organization
  ├── Product tenant: Commerce
  │     ├── Team: Orders
  │     │     ├── Project: orders-platform
  │     │     └── Services: orders-api, orders-worker
  │     └── Team: Payments
  │           └── Services: payment-api, payment-worker
  └── Product tenant: Identity
        └── Team: Identity Platform
              └── Services: auth-api, token-service
~~~

Trong mô hình này, organization cung cấp guardrail cấp cao; product tenant có thể quản lý ngân sách và quota; team chịu trách nhiệm về service; project và workspace là phạm vi tài nguyên nhỏ hơn.

Không nhất thiết mọi node trong cây đều là tenant. Có thể chỉ organization và product là tenant thực sự, còn team, project và workspace là scope hoặc owner. Điều quan trọng là policy engine biết cách kế thừa và giới hạn quyền từ node cha xuống node con.

### Quan hệ nhiều-nhiều cần được mô hình hóa rõ

Một team có thể đóng góp cho nhiều product. Một product có thể có nhiều team. Một service có thể cung cấp capability cho nhiều product. Vì vậy, mô hình dữ liệu nên cho phép:

- Một team là owner chính của service.
- Nhiều team là contributor hoặc maintainer.
- Một service thuộc một tenant quản lý chính.
- Một service có thể liên kết với nhiều product consumer.
- Một resource dùng chung có owner riêng và danh sách tenant consumer.

Tránh gán nhiều tenant owner cho cùng một resource nếu hệ thống chưa định nghĩa rõ cách tính quota, billing và quyền xóa. Với resource có một owner quản lý chính, hãy lưu một tenant owner và các quan hệ consumer riêng.

### Tenant cha và tenant con

Nếu tenant có hierarchy, cần định nghĩa:

- Tenant cha có thể xem hoặc quản lý dữ liệu nào của tenant con?
- Quota cấp cha được chia cho tenant con ra sao?
- Policy nào bắt buộc kế thừa?
- Tenant con có thể cấu hình chặt hơn hoặc nới lỏng policy tới mức nào?
- Khi tenant cha bị suspend, điều gì xảy ra với tenant con?
- Resource dùng chung được tính chi phí và quyền sở hữu thế nào?

Mặc định an toàn là policy guardrail của cấp cha có thể giới hạn cấp con; tenant con có thể áp dụng quy tắc chặt hơn trong phạm vi của mình. Không nên cho tenant con ghi đè guardrail bảo mật bắt buộc của organization.

## Chọn tenant boundary theo tiêu chí thực tế

Không nên chọn team, product hoặc organization chỉ dựa trên sơ đồ tổ chức. Hãy xác định ranh giới theo những câu hỏi vận hành và bảo mật.

### Ownership và accountability

Ai chịu trách nhiệm khi resource hết quota, phát sinh chi phí, vi phạm policy hoặc gây incident? Nếu product owner chịu trách nhiệm ngân sách và kết quả sản phẩm, product tenant có thể phù hợp. Nếu team tự quản lý toàn bộ tài nguyên và ngân sách, team tenant có thể phù hợp. Nếu trách nhiệm pháp lý và security nằm ở đơn vị tổ chức, organization cần là ranh giới cha hoặc tenant.

Owner của resource vẫn cần được lưu riêng, kể cả khi tenant được chọn theo product hoặc organization. Điều này giúp Platform biết ai xử lý cảnh báo và ai duyệt thay đổi.

### Billing và cost allocation

Đơn vị tenant nên giúp phân bổ chi phí tới nơi có trách nhiệm ngân sách. Hãy xác định:

- Ngân sách được cấp ở cấp organization, product hay team?
- Chi phí shared infrastructure được phân bổ theo usage, tỷ lệ cố định hay cost center?
- Resource nào được tính trực tiếp và resource nào là overhead dùng chung?
- Khi team chuyển product, chi phí được ghi nhận theo thời điểm nào?
- Ai được xem cost breakdown và ai được phép thay đổi budget?

Billing boundary và security boundary không nhất thiết giống nhau. Có thể product tenant nhận chi phí trong khi workload isolation được áp dụng theo environment hoặc classification. Không nên ép hai khái niệm thành một chỉ vì cùng dùng trường tenantId.

### Security và data isolation

Đánh giá dữ liệu, secret, network và workload cần tách biệt đến mức nào:

- Có dữ liệu khách hàng hoặc dữ liệu nhạy cảm không?
- Các team có được chia sẻ database hoặc runtime không?
- Có yêu cầu pháp lý hoặc hợp đồng tách biệt giữa organization không?
- Một workload từ tenant có thể truy cập tài nguyên tenant khác không?
- Có cần account, cluster, network hoặc encryption key riêng không?

Nếu hai đơn vị pháp lý không được chia sẻ dữ liệu, organization-level boundary thường là điểm bắt đầu hợp lý. Nếu các product trong cùng tổ chức có thể chia sẻ control plane nhưng cần tách dữ liệu, product-level isolation có thể được áp dụng bên dưới.

### Quota và capacity

Quota có thể được cấp ở nhiều cấp:

- Organization: tổng capacity hoặc ngân sách tối đa.
- Product: phần capacity được phân bổ cho sản phẩm.
- Team: quota vận hành cho workload và workspace.
- Project/workspace: giới hạn cụ thể cho tài nguyên tạm.

Nếu chỉ có quota cấp team, Platform có thể không kiểm soát được tổng capacity của một product gồm nhiều team. Nếu chỉ có quota cấp organization, một team có thể tiêu thụ phần lớn capacity. Mô hình phân cấp cho phép quota tổng được chia xuống và kiểm tra cả giới hạn cha lẫn giới hạn con.

### Vòng đời và tần suất thay đổi

Organization thường ổn định hơn team. Team có thể tái cấu trúc thường xuyên; product có thể tồn tại lâu hơn team nhưng cũng có thể được bán, hợp nhất hoặc ngừng. Workspace và project có vòng đời ngắn.

Tenant boundary nên gắn với đơn vị có vòng đời tương đối ổn định và có quy trình chuyển giao rõ. Nếu dùng team làm tenant, cần thiết kế merge/split và resource transfer. Nếu dùng product, cần có quy trình thay đổi product owner và budget. Nếu dùng organization, cần xử lý tách đơn vị pháp lý và chuyển dữ liệu.

### Ma trận lựa chọn

| Điều kiện chi phối | Ranh giới nên cân nhắc |
|---|---|
| Cô lập giữa công ty con hoặc đối tác | Organization |
| Ngân sách và trách nhiệm theo sản phẩm | Product |
| Tự chủ vận hành và quota theo nhóm | Team |
| Product có nhiều team nhưng cùng budget | Product tenant, team là owner scope |
| Một team hỗ trợ nhiều product | Team owner kết hợp product association |
| Shared platform capability phục vụ nhiều product | Platform/shared tenant với consumer mapping |
| Workspace tạm cho từng developer | Workspace scope dưới tenant của owner |

Đây là hướng lựa chọn ban đầu, không phải quy tắc cứng. Cần kiểm tra bằng các tình huống thực tế như chuyển team, chia product, shared service, incident production và phân bổ chi phí.

## Thiết kế định danh tenant và dữ liệu catalog

### Dùng ID ổn định, không dùng tên hiển thị làm khóa

Tên organization, product hoặc team có thể thay đổi. Nên tạo ID ổn định, không tái sử dụng sau khi tenant bị đóng. Ví dụ:

- `org-00184`
- `tenant-commerce`
- `team-orders`
- `product-commerce`

Tên hiển thị như “Commerce Platform” có thể thay đổi mà không làm mất liên kết tới resource. Nếu tenant được đổi tên, cần giữ alias hoặc lịch sử tên để truy vấn audit và chi phí quá khứ.

### Mô hình metadata tham khảo

~~~yaml
apiVersion: platform.example.io/v1
kind: Tenant
metadata:
  id: tenant-commerce
  displayName: Commerce
  organizationId: org-example
spec:
  tenantType: product
  billing:
    costCenter: CC-420
    budgetOwner: product-commerce
  isolation:
    tier: standard
  policySet:
    - org-baseline
    - commerce-guardrails
status:
  lifecycle: active
  ownerTeamIds:
    - team-orders
    - team-payments
~~~

Một service có thể có metadata riêng:

~~~yaml
apiVersion: catalog.example.io/v1
kind: Service
metadata:
  id: svc-commerce-orders-api
  name: orders-api
  tenantId: tenant-commerce
  organizationId: org-example
  productId: product-commerce
  ownerTeamId: team-orders
spec:
  environments:
    - development
    - staging
    - production
  criticality: high
~~~

Đây là cấu trúc minh họa. Cần tránh lưu cùng một thuộc tính ở nhiều nguồn không đồng bộ. Tenant registry hoặc catalog phải xác định trường nào là authoritative, trường nào được tham chiếu và trường nào chỉ là snapshot phục vụ audit.

### Phân biệt tenant membership và resource ownership

Membership trả lời một principal thuộc tenant hoặc có quyền trong tenant nào. Ownership trả lời nhóm hoặc người nào chịu trách nhiệm về một resource. Một developer có thể là member của tenant product-commerce và contributor của product-identity mà không sở hữu tất cả service trong hai product đó.

Nên mô hình hóa:

- Tenant membership: subject, tenant, role, thời hạn và nguồn cấp.
- Team membership: subject, team và vai trò.
- Resource ownership: resource ID, owner team và owner tenant.
- Product association: service/resource liên quan tới product nào.
- Consumer relation: tenant/service nào sử dụng resource dùng chung.

Không nên suy ra quyền sở hữu resource chỉ từ việc người dùng là member của tenant.

## Ánh xạ identity và nhóm tổ chức vào tenant

### Nguồn danh tính có thẩm quyền

Identity provider thường quản lý user, group và workload identity. Platform cần ánh xạ các nhóm được quản trị vào tenant, team và role. Ví dụ, group `idp-commerce-developers` có thể cấp membership developer cho tenant-commerce; group `idp-commerce-approvers` có thể cấp quyền phê duyệt trong một phạm vi cụ thể.

Ánh xạ cần có:

- Group hoặc subject ID từ identity provider.
- Tenant/team ID đích.
- Role hoặc entitlement được cấp.
- Scope resource/environment.
- Nguồn cấp và thời điểm đồng bộ.
- Quy tắc xử lý khi group bị xóa hoặc user rời tổ chức.

Không nên dựa vào display name hoặc email domain để suy tenant nếu có thể dùng immutable subject/group ID. Tên nhóm có thể đổi hoặc tái sử dụng.

### Đồng bộ membership và thu hồi

Khi người dùng được thêm vào hoặc rời group, membership trong Platform cần được đồng bộ theo cơ chế đáng tin cậy. Có thể dùng SCIM hoặc event từ identity provider nếu hệ thống hỗ trợ. Cần xác định thời gian đồng bộ tối đa và cách xử lý khi nguồn identity không khả dụng.

Khi một user rời team, Platform cần rà soát quyền trực tiếp, token, session và resource access đã được cấp qua membership. Chỉ xóa membership trong catalog là chưa đủ nếu credential cũ vẫn còn hiệu lực.

### Workload identity cũng cần tenant context

Pipeline, controller và service account có thể thực hiện thao tác thay mặt một tenant. Workload identity nên được gắn với service hoặc platform component cụ thể, có scope và audience phù hợp. Không nên dùng một service account chung có quyền trên mọi tenant nếu không cần thiết.

Khi worker nhận request, nó cần xác minh tenant/resource scope từ dữ liệu có thẩm quyền. Trường tenantId do client gửi không tự chứng minh client thuộc tenant đó. API phải lấy tenant context từ authenticated principal và kiểm tra quyền trên resource.

## Áp dụng policy theo tenant và kế thừa

### Các lớp policy

Một mô hình phân cấp có thể có:

- Organization baseline: yêu cầu bảo mật, dữ liệu, audit và danh tính bắt buộc.
- Tenant policy: quota, isolation tier, region, budget và dịch vụ được phép.
- Product policy: tiêu chuẩn runtime, dependency và release cho sản phẩm.
- Team policy: quyền vận hành, lịch trực và quy tắc workspace.
- Resource policy: giới hạn cụ thể cho một service, environment hoặc resource.

Policy cấp dưới có thể bổ sung hoặc siết chặt điều kiện. Policy cấp dưới không nên nới lỏng guardrail bắt buộc của cấp cha nếu không có quy trình exception được phê duyệt.

### Kết hợp policy khi đánh giá request

Khi một developer yêu cầu tạo database, policy engine có thể đánh giá:

1. Subject có membership trong tenant và team phù hợp không?
2. Tenant có được phép sử dụng loại database và region này không?
3. Product có yêu cầu encryption, backup hoặc version tối thiểu không?
4. Team còn quota và budget không?
5. Resource có nằm trong scope mà requester được quản lý không?
6. Environment có cần approval bổ sung không?

Quyết định cuối cùng phải thỏa các guardrail bắt buộc ở mọi cấp. Nếu policy conflict hoặc thiếu metadata cần thiết, hệ thống nên từ chối hoặc yêu cầu xử lý, không tự chọn quy tắc nới lỏng nhất.

### Exception có phạm vi và thời hạn

Một tenant có thể cần ngoại lệ, ví dụ sử dụng region chưa nằm trong baseline hoặc tăng quota tạm thời cho một đợt thử tải. Exception cần:

- Lý do và mục tiêu cụ thể.
- Resource, action và environment trong phạm vi.
- Người yêu cầu và approver.
- Policy bị ngoại lệ và policy vẫn phải tuân thủ.
- Thời hạn bắt đầu/kết thúc.
- Biện pháp giảm thiểu rủi ro.
- Audit event và owner chịu trách nhiệm review.

Không nên tạo một cờ `policyOverride: true` không có thời hạn hoặc scope. Khi exception hết hạn, Platform cần tự động quay về policy chuẩn hoặc chặn thao tác tiếp theo cho tới khi được gia hạn.

## Quota, ngân sách và phân bổ chi phí

### Quota phân cấp

Quota giúp ngăn một tenant hoặc nhóm tiêu thụ toàn bộ capacity. Ví dụ:

- Organization có tổng quota 500 vCPU.
- Product-commerce được phân bổ tối đa 180 vCPU.
- Team-orders có quota 70 vCPU trong product.
- Một workspace có thể dùng tối đa 8 vCPU.

Khi yêu cầu cấp tài nguyên, Platform kiểm tra cả quota hiệu lực ở các cấp. Tổng quota con không được vượt quota cha nếu mô hình dùng phân bổ cứng. Với mô hình pool linh hoạt, cần xác định cơ chế reservation, overcommit và ưu tiên.

Quota không thay thế budget. Quota giới hạn capacity hoặc số lượng resource; budget kiểm soát chi phí dự kiến và thực tế. Một tenant có thể còn quota CPU nhưng đã chạm budget do sử dụng dịch vụ có đơn giá cao.

### Shared resource và chargeback

Một số thành phần như cluster, registry, observability backend hoặc network gateway được nhiều tenant sử dụng. Cần xác định:

- Chi phí nền tảng được giữ ở cost center Platform hay phân bổ xuống tenant?
- Phần usage đo theo request, storage, CPU, network hay tỷ lệ cố định?
- Chi phí idle capacity thuộc ai?
- Tenant nào trả cho resource shared nhưng có owner Platform?
- Khi dữ liệu usage thiếu, cách phân bổ tạm thời là gì?

Resource shared nên có owner quản lý và consumer mapping. Chi phí có thể được phân bổ theo usage hoặc quy tắc công bố. Không nên gán toàn bộ chi phí shared service cho tenant đầu tiên tạo ra nó.

### Hiển thị ngân sách cho developer

Portal có thể hiển thị budget, usage, quota còn lại và dự báo. Thông tin này giúp developer chọn profile phù hợp trước khi yêu cầu resource. Nên phân biệt actual cost, reserved cost và forecast để người dùng không nhầm capacity được giữ trước với chi phí đã phát sinh.

Quyền xem cost breakdown có thể khác quyền tạo resource. Một developer có thể xem usage của workspace mình, trong khi budget owner xem tổng chi phí tenant/product.

## Chọn mức cô lập kỹ thuật

### Shared control plane, nhiều mức data plane

IDP thường dùng chung control plane như Portal, API, catalog và policy engine. Data plane có thể được chia sẻ hoặc tách theo mức rủi ro:

| Mức cô lập | Ví dụ | Khi cân nhắc |
|---|---|---|
| Logical scope | Tenant ID, RBAC/ABAC, quota và resource metadata | Workload cùng trust domain và dữ liệu có thể chia sẻ hạ tầng |
| Namespace/project | Kubernetes namespace hoặc cloud project riêng | Cần giới hạn resource, network và quyền theo tenant |
| Dedicated data store | Database/schema/bucket riêng | Cần tách dữ liệu, backup và retention |
| Dedicated cluster/account | Cluster hoặc cloud account riêng | Cần giảm blast radius, quyền quản trị hoặc ranh giới pháp lý |
| Dedicated network/key | Network segment hoặc encryption key riêng | Yêu cầu bảo mật, compliance hoặc hợp đồng cao hơn |

Không nên chọn dedicated cluster cho mọi tenant nếu không có lý do, vì chi phí và vận hành tăng. Ngược lại, không nên chỉ dùng tenant ID trong database chung khi có yêu cầu cách ly mạnh hơn. Mức cô lập cần dựa trên data classification, threat model, workload trust và nghĩa vụ tổ chức.

### Ngăn truy cập chéo tenant

Các lớp kiểm soát có thể gồm:

- API authorization kiểm tra tenant context trên mỗi request.
- Database row-level security hoặc schema/database riêng.
- Object storage prefix/bucket policy theo tenant.
- Kubernetes namespace, RBAC và network policy.
- Secret manager path và access policy riêng.
- Workload identity và cloud IAM scope giới hạn.
- Audit event ghi tenant, actor, action và resource.

Không nên chỉ dựa vào frontend filter để che tài nguyên tenant khác. Backend và hệ thống đích phải thực thi ranh giới. Khi một resource được chia sẻ, quyền truy cập phải được cấp qua consumer relationship rõ ràng.

### Tenant context xuyên suốt workflow

Khi request đi qua Portal, API, queue, workflow engine và worker, tenant context cần được giữ nhất quán. Context có thể chứa tenant ID, subject reference, resource scope, request ID và policy decision reference. Worker phải xác minh message và đối chiếu context với request store trước khi thực thi.

Không nên truyền bearer token dài hạn trong queue. Dùng workload identity để xác thực giữa dịch vụ, còn requester và tenant được lưu dưới dạng reference có thể kiểm tra. Nếu tenant context bị thiếu hoặc không khớp, workflow cần dừng và ghi audit.

## Tài nguyên dùng chung và cộng tác giữa tenant

### Mô hình consumer/provider

Một platform service như artifact registry hoặc observability backend có thể được cung cấp bởi tenant nền tảng và được nhiều tenant khác sử dụng. Quan hệ này nên được mô hình hóa:

- Provider/owner: tenant hoặc team chịu trách nhiệm vận hành resource.
- Consumer: tenant, product hoặc service được phép sử dụng.
- Scope: hành động và dữ liệu consumer được truy cập.
- Quota: giới hạn riêng cho từng consumer nếu cần.
- Cost allocation: cách phân bổ usage.
- Lifecycle: ai có quyền thay đổi hoặc ngừng resource.

Consumer không trở thành owner chỉ vì được cấp quyền sử dụng. Provider cũng không mặc nhiên có quyền đọc dữ liệu nghiệp vụ của consumer.

### Cộng tác giữa team trong cùng product

Một product có thể có team frontend, backend, data và operations. Họ cần chia sẻ API contract, dashboard hoặc môi trường test. Có thể cấp quyền theo product membership, nhưng vẫn giữ service owner và resource scope riêng.

Ví dụ, team-orders có thể sở hữu orders-api; team-checkout có quyền gọi API và xem contract; team-platform quản lý cluster. Quyền của team-checkout không đồng nghĩa với quyền đọc secret hoặc xóa database của orders-api.

### Chia sẻ giữa các tenant

Nếu hai tenant cần chia sẻ resource, nên tạo explicit grant hoặc consumer relationship. Quyền cần giới hạn theo action, resource và thời hạn. Cần ghi bên cấp quyền, bên nhận, approver, lý do và cách thu hồi.

Không nên tạo một group chung có quyền rộng trên nhiều tenant chỉ để giải quyết một integration. Với service-to-service, ưu tiên workload identity riêng, audience/scope rõ và policy theo resource.

## Vòng đời tenant và thay đổi cơ cấu tổ chức

### Onboarding tenant

Khi tạo tenant, Platform cần:

1. Xác định organization cha và loại tenant.
2. Xác nhận owner và budget/cost center.
3. Tạo tenant ID ổn định.
4. Ánh xạ group và membership từ identity provider.
5. Áp dụng baseline policy và isolation tier.
6. Cấp quota và budget.
7. Tạo namespace/project hoặc resource boundary nếu cần.
8. Liên kết service catalog và observability.
9. Kiểm tra quyền truy cập chéo tenant.
10. Công bố hướng dẫn self-service và kênh hỗ trợ.

Onboarding nên có validation để tránh tenant không owner, không cost center hoặc thiếu policy baseline.

### Đổi tên hoặc chuyển owner

Đổi tên team/product không nên làm thay đổi ID. Cập nhật display name và alias trong directory/catalog; audit giữ tên và owner theo thời điểm nếu cần.

Khi owner thay đổi, cần cập nhật routing, approval, budget owner và access review. Không nên tự động chuyển toàn bộ quyền của owner cũ sang owner mới nếu vai trò và trách nhiệm khác nhau.

### Merge hoặc split team

Khi hai team hợp nhất, có thể:

- Giữ tenant cũ và chuyển membership.
- Chọn một tenant làm tenant đích rồi chuyển resource.
- Tạo tenant mới và migrate resource cùng policy.

Khi một team chia thành hai, cần phân chia service, workspace, quota, budget và quyền. Resource shared cần owner mới hoặc consumer mapping rõ ràng.

Trước khi chuyển resource, kiểm tra dependency, secret, IAM binding, billing tag và audit. Không nên chỉ đổi tenantId trong catalog nếu tài nguyên hạ tầng vẫn nằm trong boundary cũ.

### Suspend và decommission tenant

Tenant có thể bị suspend khi không còn hoạt động, có vi phạm policy hoặc cần điều tra. Suspend có thể chặn provisioning và quyền mới nhưng vẫn giữ resource để xử lý dữ liệu. Decommission tenant cần quy trình riêng: chuyển owner, migrate/archive dữ liệu, thu hồi identity, dọn resource và giữ audit theo retention.

Không xóa tenant record ngay khi xóa resource. Metadata lịch sử cần được giữ để truy vết chi phí, quyền và hoạt động đã xảy ra.

## Ví dụ xuyên suốt: mô hình tenant cho Commerce

Một tổ chức có product Commerce với ba team: Orders, Payments và Checkout. Các team cùng phục vụ hành trình mua hàng nhưng có service và trách nhiệm riêng.

**1. Chọn boundary:** Tổ chức quyết định organization là ranh giới guardrail và identity; product Commerce là tenant cho budget cùng quota tổng; mỗi team là owner scope cho service; workspace/project nằm dưới team.

**2. Khai báo quan hệ:** Tenant-commerce liên kết organization org-example. Team-orders sở hữu orders-api và orders-worker; team-payments sở hữu payment-api; team-checkout sở hữu checkout-web. Product Commerce có cả ba team.

**3. Cấp quyền:** Developer thuộc team-orders có quyền tạo workspace và deploy development cho service của team. Thành viên team-checkout có quyền đọc API contract của orders-api nhưng không được đọc secret hoặc sửa workload production.

**4. Quota:** Product Commerce có quota 180 vCPU. Team-orders được phân bổ 70 vCPU, team-payments 60 vCPU và team-checkout 30 vCPU; phần còn lại là pool dự phòng do product owner quản lý. Workspace có giới hạn nhỏ hơn trong quota team.

**5. Shared service:** Observability backend do Platform tenant sở hữu. Ba team được gửi telemetry, nhưng truy vấn log/trace chi tiết được giới hạn theo service và quyền. Chi phí backend được phân bổ theo usage và một phần overhead giữ ở Platform.

**6. Isolation:** Các workload dùng chung cluster nhưng tách namespace, service account, quota và network policy. Database production của Payments được đặt trong data store riêng do classification và yêu cầu kiểm soát dữ liệu.

**7. Thay đổi tổ chức:** Nếu team-orders đổi tên thành team-order-management, team ID được giữ nguyên. Catalog cập nhật tên hiển thị, còn owner mapping, dashboard và audit lịch sử vẫn liên kết đúng.

Sơ đồ mô hình:

~~~mermaid
flowchart TD
    Org[Organization: Example] --> Tenant[Product tenant: Commerce]
    Tenant --> Orders[Team: Orders]
    Tenant --> Payments[Team: Payments]
    Tenant --> Checkout[Team: Checkout]
    Orders --> O1[orders-api]
    Orders --> O2[orders-worker]
    Payments --> P1[payment-api]
    Checkout --> C1[checkout-web]
    Platform[Platform tenant] --> Shared[Shared observability and registry]
    Shared -. consumer access .-> O1
    Shared -. consumer access .-> P1
    Shared -. consumer access .-> C1
~~~

Mô hình này tách được product budget, team ownership và platform shared services. Nếu sau này Payments trở thành đơn vị pháp lý riêng hoặc cần cách ly dữ liệu mạnh hơn, tổ chức có thể thêm tenant boundary hoặc dedicated data plane mà không phải đổi định nghĩa service owner.

## Những sai lầm thường gặp

- **Coi tenant, team và owner là một khái niệm**: quyền và trách nhiệm bị trộn lẫn. Hãy tách tenantId, ownerTeamId, productId và organizationId.
- **Chọn tenant chỉ theo sơ đồ tổ chức**: team có thể thay đổi thường xuyên. Hãy xét billing, security, ownership và lifecycle.
- **Dùng organization tenant rồi cấp quyền chung cho mọi team**: tạo quyền truy cập quá rộng. Hãy giữ scope theo team, service và resource.
- **Dùng team tenant cho mọi thứ**: product có nhiều team sẽ khó tổng hợp budget và quota. Hãy cân nhắc product tenant hoặc hierarchy.
- **Dùng product tenant nhưng bỏ qua owner team**: không rõ ai xử lý incident và phê duyệt thay đổi. Hãy giữ owner ở cấp service/resource.
- **Cho một resource có nhiều tenant owner mà không có quy tắc**: billing, delete và approval trở nên mơ hồ. Hãy có owner chính và consumer relation.
- **Tin tenantId do client gửi**: người dùng có thể giả mạo scope. Hãy suy ra và xác minh từ authenticated principal cùng catalog.
- **Chỉ cô lập ở giao diện**: API hoặc database có thể vẫn truy cập chéo tenant. Hãy thực thi boundary ở backend và data plane.
- **Cho tenant con ghi đè guardrail của organization**: policy bảo mật mất hiệu lực. Hãy định nghĩa precedence và exception có kiểm soát.
- **Gộp billing boundary với security boundary**: một chiều quản lý không đáp ứng mọi yêu cầu. Hãy mô hình hóa riêng cost allocation và isolation.
- **Không quản lý shared resource**: chi phí và quyền của provider/consumer không rõ. Hãy khai báo ownership, consumer, quota và chargeback.
- **Không có quy trình merge/split tenant**: thay đổi tổ chức để lại resource và quyền mồ côi. Hãy có migration và reconciliation.
- **Xóa tenant metadata ngay khi ngừng**: mất lịch sử audit và billing. Hãy giữ record theo retention.

## Checklist xác định đơn vị thuê dùng nền tảng

- [ ] Định nghĩa rõ tenant và phân biệt với organization, product, team, project, workspace và service.
- [ ] Xác định mục đích chính của tenant boundary: security, billing, quota, ownership hoặc lifecycle.
- [ ] Chọn organization, product, team hoặc mô hình phân cấp dựa trên tình huống thực tế.
- [ ] Lưu tenant ID ổn định và tách khỏi display name.
- [ ] Mỗi service/resource có owner rõ ràng, độc lập với tenant khi cần.
- [ ] Quan hệ product-team-service và consumer/provider hỗ trợ mô hình nhiều-nhiều.
- [ ] Tenant hierarchy có quy tắc kế thừa policy và quota.
- [ ] Identity provider group được ánh xạ tới tenant/team role bằng ID ổn định.
- [ ] Membership, entitlement và workload identity có vòng đời cùng quy trình thu hồi.
- [ ] API xác minh tenant context từ principal, không tin giá trị client tự khai.
- [ ] Quota và budget được quản lý ở các cấp phù hợp.
- [ ] Shared resource có owner, consumer mapping và cost allocation.
- [ ] Isolation tier phù hợp với data classification và threat model.
- [ ] Policy exception có scope, approver, lý do và thời hạn.
- [ ] Tenant context được truyền và xác minh qua workflow bất đồng bộ.
- [ ] Có quy trình onboarding, rename, transfer, merge, split, suspend và decommission.
- [ ] Audit giữ được lịch sử membership, ownership, policy và thao tác tenant.
- [ ] Có metric theo dõi quota, cost, orphaned resource và quyền truy cập chéo tenant.

Xác định đơn vị thuê dùng nền tảng là nền tảng cho mọi chính sách đa nhóm trong IDP. Khi organization, product, team và tenant được phân biệt rõ, Platform có thể phân bổ quyền, quota, chi phí và mức cô lập theo đúng trách nhiệm. Mô hình cũng cần hỗ trợ quan hệ cộng tác và thay đổi tổ chức mà vẫn giữ owner, lịch sử và ranh giới bảo mật có thể kiểm chứng.
