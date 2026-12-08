# Nhận diện khả năng giới hạn nguồn dữ liệu và RBAC theo ấn bản

## 1. Vì sao “được xem dashboard” không đồng nghĩa “chỉ được xem dữ liệu trên dashboard”?

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Chia sẻ và phân quyền**, bài này tập trung vào khả năng **giới hạn quyền với data source, sử dụng Role-Based Access Control (RBAC) và nhận diện tính năng theo ấn bản/triển khai Grafana**.

Giả sử tổ chức có hai nhóm: **Checkout** và **Payments**. Dashboard Checkout được đặt trong folder chỉ dành cho Checkout. Tuy nhiên, cả hai nhóm dùng chung một Prometheus datasource có thể truy vấn metrics của Payments. Nếu người dùng Checkout vẫn được quyền query datasource đó, họ có thể thử query metrics Payments trong Explore, một panel tự tạo hoặc qua API được phép. **Ẩn dashboard Payments không tự động hạn chế truy vấn dữ liệu Payments.**

Nguyên tắc cốt lõi:

> **Quyền nhìn thấy giao diện, quyền truy vấn nguồn dữ liệu và quyền backend trả về bản ghi thuộc những ranh giới khác nhau.** Hệ thống an toàn phải kiểm soát ở tầng phù hợp với tài sản cần bảo vệ.

Kết thúc bài, người học có thể:
1. Phân biệt quyền **organization, folder/dashboard, datasource, RBAC và backend tenancy**.
2. Nhận diện khác biệt phổ biến giữa **Grafana OSS, Grafana Enterprise và Grafana Cloud**, kèm ràng buộc phiên bản và tính năng.
3. Giải thích vì sao role `Viewer` hoặc folder `View` không tạo ranh giới dữ liệu đủ mạnh.
4. Đọc quyền data source `Query`, `Edit` và `Admin`, và cách phân quyền cho user/team/service account.
5. Hiểu RBAC action/scope, fixed/custom roles và giới hạn của việc chỉ đổi role cơ bản.
6. Nhận diện khi nào cần **Label-Based Access Control (LBAC)** và những backend/ấn bản thực sự hỗ trợ.
7. Thiết kế mô hình hạn chế Prometheus, Loki và Tempo theo team/tenant mà không dựa vào filter giao diện.
8. Kiểm tra quyền bằng cả thử nghiệm được phép lẫn kịch bản **negative test**; không coi trang trả No data là bằng chứng đã chặn truy cập.
9. Áp dụng least privilege, kiểm soát token, audit và Git/provisioning để duy trì chính sách.

**Phạm vi:** Bài không cung cấp một bảng cam kết license/plan bất biến. Tính khả dụng tùy **Grafana edition, phiên bản, license/subscription, feature flags, datasource plugin và backend**. Tên menu hay quyền cụ thể cần được kiểm chứng trong môi trường đang dùng. Nội dung dưới đây tham chiếu tài liệu chính thức Grafana được kiểm tra khi biên soạn.

## 2. Bản đồ các ranh giới quyền

```mermaid
flowchart TD
    U["Người dùng / Service account"] --> A["Xác thực: SSO, Grafana login, token"]
    A --> O["Organization + basic role"]
    O --> F["Folder / Dashboard permissions"]
    O --> R["RBAC actions và scopes nếu có"]
    R --> D["Data source query/edit/admin permissions nếu có"]
    F --> P["Mở dashboard, panel và link"]
    D --> Q["Query Prometheus / Loki / Tempo qua Grafana"]
    Q --> T["Backend tenant, auth, label policy, network"]
    T --> X["Metrics / Logs / Traces được phép đọc"]
```

Sơ đồ mô tả **những lớp phải xét**, không phải Grafana luôn thực thi từng nút theo đúng thứ tự mũi tên. Các cơ chế có thể hợp thành quyền hiệu lực theo cách phụ thuộc edition và loại resource.

| Lớp | Kiểm soát chủ yếu | Ví dụ điều cần xác minh |
| --- | --- | --- |
| **Identity/authentication** | Ai đang truy cập | Người dùng đã đăng nhập, service account token còn hợp lệ? |
| **Organization/basic role** | Khả năng mặc định trong một Grafana organization | Viewer, Editor, Admin hoặc None |
| **Folder/dashboard** | Có thể xem/sửa nội dung dashboard nào | Team Checkout có quyền View folder Checkout? |
| **Datasource permission** | Có thể Query/Edit/Admin datasource nào | Checkout có query `prom-payments-prod` không? |
| **Fine-grained RBAC** | Hành động và phạm vi tài nguyên | Quyền `datasources:query` trên UID cụ thể? |
| **Label/attribute policy** | Lọc dữ liệu trong cùng datasource nếu có hỗ trợ | Chỉ `namespace="checkout"`? |
| **Backend/tenant isolation** | Giới hạn thực sự của dữ liệu mà credential có thể đọc | Loki tenant A có đọc tenant B không? |
| **Network/secret management** | Ai có thể kết nối backend bằng credential nào | Endpoint nội bộ, token backend scope gì? |

Không một lớp nào thay thế hoàn toàn lớp khác. Nếu datasource credential có quyền đọc toàn bộ tenant, một panel có filter `team="checkout"` chỉ là **cách chọn dữ liệu**, không chắc là cơ chế bảo mật.

## 3. Phân biệt ấn bản: OSS, Enterprise, Cloud

Theo tài liệu Grafana về phân quyền, có thể dùng bảng định hướng sau:

| Khả năng | Grafana OSS | Grafana Enterprise | Grafana Cloud |
| --- | --- | --- | --- |
| Basic organization roles | Có | Có | Có |
| Folder/dashboard permissions | Có | Có | Có |
| Data source `Query/Edit/Admin` permissions theo đối tượng | **Không phải tính năng datasource permissions tương đương Enterprise** | Có khi license/tính năng phù hợp | Có theo dịch vụ và entitlement |
| Fine-grained RBAC với action/scope | Không có bộ tính năng mở rộng như Enterprise/Cloud | Có khi license/tính năng phù hợp | Có theo entitlement |
| Fixed/custom RBAC roles | Không có bộ vai trò mở rộng tương đương | Có theo quyền và license | Có theo quyền và entitlement |
| LBAC trên dữ liệu Loki/Prometheus | Không mặc định có tính năng LBAC datasource tương đương | Có với backend Enterprise phù hợp, ví dụ GEL/GEM | Có với datasource/backend hỗ trợ |
| LBAC trên traces/Tempo | Không coi là có sẵn trên self-hosted Tempo OSS | Không mặc định; xem giới hạn preview/backend | Tùy preview/Cloud Traces |
| Tách backend tenants/organizations/instances | Có thể triển khai bằng kiến trúc hệ thống | Có thể kết hợp với RBAC | Có thể kết hợp với policy/tenancy Cloud |

**Giải thích quan trọng:**
- **OSS** vẫn có role Viewer/Editor/Admin và quyền folder/dashboard; “không có Enterprise RBAC” không có nghĩa OSS không có phân quyền nào.
- **Enterprise/Cloud** bổ sung data source permissions và RBAC mở rộng; nhưng một tính năng có mặt trên sản phẩm không bảo đảm mọi license, stack hay backend đều đã bật.
- **LBAC** là một cơ chế chuyên biệt hơn data source permissions: giới hạn được *những dữ liệu nào trong một datasource*, không chỉ bật/tắt query toàn datasource.
- Các tính năng preview và API/UI quản trị có thể thay đổi nhanh; cần kiểm tra tài liệu của đúng phiên bản và plan.

Không dùng tên edition làm kết luận kiểm toán duy nhất. Hãy ghi **version + license/plan + backend type + tính năng đã bật + hành vi negative test**.

## 4. Basic organization roles và quyền folder/dashboard

Grafana có các vai trò cơ bản phổ biến:
- **Viewer:** xem các tài nguyên mà quyền cho phép; không mặc định được sửa dashboard.
- **Editor:** tạo/sửa dashboard và một số tài nguyên theo quyền, nhưng không tự có mọi quyền quản trị datasource.
- **Organization Admin:** quản trị nhiều tài nguyên trong organization; cần cân nhắc phạm vi mạnh của vai trò này.
- **None/No basic role:** tùy cơ chế phiên bản, dùng làm nền tối thiểu khi kết hợp RBAC phù hợp; không nên xem như cách cấp quyền thực tế trong OSS nếu không có cơ chế bổ sung.

Ngoài ra còn **Grafana server administrator**, có quyền quản trị ở cấp instance; không đồng nhất với Organization Admin.

### 4.1. Folder permissions được kế thừa

Quyền folder thường truyền xuống subfolder và dashboard bên trong. Ví dụ:

```text
Production/
├── Checkout/       # Team Checkout có View/Edit theo phân quyền
│   └── Overview
└── Payments/       # Team Payments có View/Edit theo phân quyền
    └── Overview
```

Nếu user có quyền cao hơn từ parent folder hoặc một nhóm/role khác, việc gán quyền thấp hơn trên dashboard con **không nhất thiết thu hồi quyền cao hơn đã kế thừa**. Phải kiểm tra **effective permissions**, không chỉ một dòng cấu hình.

Các quyền folder/dashboard kiểm soát **tài nguyên hiển thị**. Chúng không tự ngăn một Viewer có query access tới datasource tìm dữ liệu thông qua truy vấn khác.

### 4.2. Ngộ nhận phổ biến

Một người có quyền xem **chỉ dashboard Checkout** vẫn có thể được quyền query **toàn datasource Prometheus production**, nếu data source permissions/backend policy không hạn chế. Vì vậy, cấu hình “chỉ hiển thị folder Checkout” không phải minh chứng rằng người đó không thể xem metrics của Payments.

## 5. Data source permissions: Query, Edit, Admin

Trên Grafana Enterprise/Cloud có tính năng quản lý quyền datasource, một datasource có thể có các mức điển hình:

| Mức | Ý nghĩa vận hành | Điều cần nhớ |
| --- | --- | --- |
| **Query** | Được phép chạy truy vấn tới datasource | Không giới hạn giá trị label trong datasource nếu không có chính sách tầng khác |
| **Edit** | Có khả năng query và sửa cấu hình datasource; theo tài liệu còn có khả năng xóa datasource | Nhạy cảm vì có thể làm thay đổi kết nối/credential scope |
| **Admin** | Bao gồm quyền Query/Edit và quản lý permissions của datasource | Nên giới hạn cho nhóm quản trị được ủy quyền |

Quyền có thể gán cho **user, team, service account hoặc basic role**, tùy UI/tính năng. Trong màn hình Permissions của datasource, lựa chọn Role thường dành cho **basic roles** Viewer/Editor/Admin; fixed/custom RBAC roles có cơ chế gán và cấp action riêng.

Theo mặc định được tài liệu Grafana mô tả, users trong cùng organization có thể có khả năng **query tất cả datasources của organization** (ngay cả Viewer), trong khi edit datasource thường thuộc quản trị. Do đó muốn cô lập dữ liệu phải **kiểm tra và điều chỉnh quyền query mặc định**, không chỉ cấp thêm một quyền riêng cho team.

### 5.1. Hệ quả đối với bảo mật

Nếu team Checkout bị chặn query `prom-payments-prod` qua datasource permissions, các dashboard của team dùng datasource này cũng có thể không tải dữ liệu. Đó là hành vi dự kiến của một ranh giới bảo mật, không phải bug panel. Cần thiết kế datasource mapping và các quyền cần thiết trước khi khóa.

## 6. Vì sao Viewer vẫn có thể query ngoài dashboard?

Xét một ứng dụng Grafana có:
- Folder Checkout chỉ team Checkout xem.
- Folder Payments chỉ team Payments xem.
- Datasource `prom-prod-global` đọc metrics cả hai teams.
- Người dùng Checkout có tổ hợp quyền cho phép query `prom-prod-global`.

Người dùng có thể không thấy dashboard Payments nhưng vẫn có thể chạy query trong Explore nếu được cấp quyền chức năng/query, ví dụ:

```promql
sum(rate(http_requests_total{service="payments"}[5m]))
```

Nếu không có chính sách backend hoặc hạn chế query theo datasource/label/tenant, kết quả có thể được trả về.

**Chặn Explore không đủ để coi dữ liệu đã an toàn.** Quyền query có thể được thực hiện thông qua panels, API hoặc các đường truy cập khác khi permission/token cho phép. Phải chặn ở **đúng tầng datasource/backend**, không chỉ ẩn menu Explore.

Tương tự:
- Dashboard variable mặc định `service="checkout"` không là authorization.
- Hidden variable không chặn user đổi query.
- Datasource selector bị ẩn không chặn các đường query hợp lệ khác.
- Một query panel có filter `team="checkout"` không tạo tenant boundary.

## 7. Phân biệt data source permission với fine-grained RBAC

**Data source permissions** là giao diện/chính sách ở cấp datasource, quyết định ai có quyền Query, Edit, Admin datasource đó.

**Role-Based Access Control (RBAC) mở rộng** cấp quyền theo:
- **Action:** hành động được phép, ví dụ `datasources:query`, `datasources:read` hoặc các thao tác với dashboard/folder.
- **Scope:** phạm vi tài nguyên mà action áp dụng, ví dụ mọi datasource hoặc một UID cụ thể theo schema đang hỗ trợ.
- **Role:** tập hợp permissions được gán cho user/team/service account.

Ví dụ ý tưởng về một permission, **không phải file cấu hình API có thể dán trực tiếp**:

```text
Principal: team_checkout_readers
Action:    datasources:query
Scope:     datasource UID prom-checkout-prod
Intent:    được query Prometheus Checkout, không query datasource Payments
```

Khi triển khai thực tế, phải dùng action/scope syntax và RBAC API/UI được hỗ trợ bởi **phiên bản Grafana cụ thể**. Việc có action `datasources:query` không đủ nếu role còn quyền khác rộng hơn hoặc backend credential tự cho phép dữ liệu ngoài phạm vi.

### 7.1. RBAC không chỉ dành cho datasource

Fine-grained RBAC còn có thể kiểm soát dashboards, folders, Explore, alerting, users, teams, service accounts, provisioning và các hành động khác, tùy phiên bản/edition. Không dùng duy nhất tên “RBAC” để kết luận rằng policy đã giới hạn **dòng log theo label** hay **trace theo attribute**; đó là nhu cầu khác, có thể cần LBAC/backend isolation.

## 8. Basic, fixed và custom roles

Trong Enterprise/Cloud với RBAC mở rộng, có thể gặp:

| Role | Bản chất | Khi dùng |
| --- | --- | --- |
| **Basic role** | Vai trò nền của organization như Viewer/Editor/Admin | Phân cấp truy cập phổ thông |
| **Fixed role** | Bộ quyền định nghĩa sẵn cho một phạm vi chức năng | Cấp nhanh quyền chuyên biệt được sản phẩm hỗ trợ |
| **Custom role** | Tập actions/scopes do quản trị viên thiết kế | Khi fixed roles quá rộng hoặc không khớp nhu cầu |
| **None basic role** | Nền rất ít hoặc không có quyền mặc định | Kết hợp cấp quyền chuyên biệt khi triển khai RBAC hỗ trợ |

Một **fixed role** không phải là custom role có thể tùy tiện sửa/xóa. Một **custom role** phải thiết kế action/scope rõ và cần được xem lại khi sản phẩm thêm capabilities mới.

Điểm cần kiểm tra khi xem effective access:
1. User có basic role nào?
2. User trực tiếp có RBAC role nào?
3. Team membership cấp thêm roles gì?
4. Datasource permissions có cấp Query qua basic roles/users/teams không?
5. Folder permissions kế thừa những quyền gì?
6. Server/organization admin hoặc service account có quyền rộng hơn không?
7. Có policy backend/tenant/LBAC hạn chế dữ liệu trả về không?

Không mặc định việc “thêm một custom role chỉ cho Checkout” đã **loại bỏ** quyền query global được basic role cấp sẵn. Muốn giảm quyền phải loại bỏ grant rộng ở nơi tạo ra nó, sau đó thử lại.

## 9. Hạn chế theo ấn bản: không thể cấu hình quyền chỉ bằng cách đọc một bài hướng dẫn

Khi cần hạn chế datasource query cho một nhóm, hãy thu thập bảng năng lực triển khai:

| Câu hỏi kiểm tra | Cách xác minh | Kết quả có thể gặp |
| --- | --- | --- |
| Grafana edition gì? | About/version, license hoặc quản trị Cloud stack | OSS / Enterprise / Cloud |
| Version nào? | Version UI hoặc thông tin quản trị | Ảnh hưởng menu/API và RBAC |
| License/subscription/feature flag? | Quản trị được phân quyền | Feature có thể chưa bật dù edition hỗ trợ |
| Datasource type nào? | Connections → Data sources | Prometheus, Loki, Tempo, plugin khác |
| Có tab Permissions không? | Mở datasource settings bằng tài khoản có quyền | Có/không tùy tính năng/quyền |
| RBAC role editor/API có sẵn? | UI hoặc quản trị viên xác minh | Có thể có fixed/custom roles |
| LBAC có hỗ trợ backend không? | Docs backend + datasource config | Loki/Prometheus/Tempo có mức độ hỗ trợ khác nhau |
| Tenant isolation ở backend? | Backend IAM/tenant config | Có hoặc chưa được thiết lập |
| Query test bằng Viewer ra sao? | Negative test được phép | Deny, allow hoặc lỗi khác |

**Không suy từ một nút không xuất hiện rằng “ấn bản này tuyệt đối không hỗ trợ”.** Có thể người xem không đủ quyền, menu đổi vị trí, license/flag chưa bật, plugin không hỗ trợ hoặc quyền được quản trị bằng API.

## 10. Trường hợp OSS: giới hạn thực tế và các lựa chọn thay thế

Grafana OSS có basic roles và folder/dashboard permissions. Theo tài liệu Grafana, **data source permissions và fine-grained RBAC mở rộng** là những khả năng Enterprise/Cloud. Vì vậy, nếu yêu cầu bảo mật là “team Checkout không được query dữ liệu Payments” mà tổ chức chỉ có OSS:
- Không coi folder permissions là đủ.
- Không coi query filter trong dashboard là ranh giới an toàn.
- Cân nhắc **tách Grafana organizations/instances** và cấu hình datasources/credentials riêng cho từng phạm vi.
- Thiết lập **backend tenancy, auth và scope hạn chế** ở Prometheus-compatible backend, Loki hoặc Tempo phù hợp.
- Có thể dùng gateway/query proxy có xác thực và policy đáng tin, do đội nền tảng quản lý, nếu kiến trúc cho phép.
- Nếu nhu cầu cần cơ chế per-datasource RBAC/LBAC tích hợp, đánh giá Enterprise/Cloud theo tính năng/chi phí đã xác minh.
- Áp dụng network isolation, riêng credentials và audit/query controls tại backend.

**Tách organization không tự sửa backend credential quá rộng.** Nếu cả hai organizations dùng cùng một backend endpoint và credential cho phép đọc toàn dữ liệu, rủi ro vẫn tồn tại ở đường truy cập đó. Mục tiêu là thiết kế **cả ranh giới Grafana lẫn ranh giới dữ liệu**.

## 11. Quyền datasource Query không giới hạn bản ghi trong datasource

Giả sử data source permission:

```text
Team Checkout: Query = allowed on prom-prod-shared
Team Payments: Query = allowed on prom-prod-shared
```

Nếu `prom-prod-shared` có dữ liệu của hai teams, Query permission thông thường chỉ quyết định người dùng có thể query datasource **hay không**, chứ không tự thêm bộ lọc cố định `team="checkout"` vào mọi PromQL.

Muốn cô lập dữ liệu trong cùng một datasource:
- Có thể dùng **LBAC** nếu sản phẩm, backend và loại dữ liệu hỗ trợ.
- Có thể thiết kế backend tenancy hoặc credential-scoped endpoints.
- Có thể chia datasource theo phạm vi và hạn chế Query trên từng datasource.
- Có thể kết hợp nhiều lớp; backend phải bảo vệ cả các đường truy cập ngoài dashboard UI.

**Phân biệt rõ ba câu hỏi:**
1. Người này có **mở được datasource**?
2. Người này có **chạy query nào** qua datasource?
3. Query đó có **trả được dữ liệu ngoài phạm vi** mong muốn?

Một “Yes” ở câu 1 không trả lời câu 3. Một biến dropdown không đủ làm policy cho câu 3.

## 12. LBAC: khác gì so với RBAC?

**LBAC – Label-Based Access Control** dùng rules gắn với labels/attributes để giới hạn **phần dữ liệu** một team có thể đọc trong datasource được hỗ trợ.

So sánh:

| Tiêu chí | Data source permission | RBAC mở rộng | LBAC |
| --- | --- | --- | --- |
| Đối tượng chính | Toàn datasource | Hành động trên resource cụ thể | Dữ liệu theo labels/attributes |
| Ví dụ | Cho team Query Loki-prod | Cho team `datasources:query` trên UID | Team Checkout chỉ truy vấn `namespace="checkout"` |
| Giới hạn theo route/service/tenant bên trong datasource? | Không tự động | Không tự động | Có trong phạm vi backend hỗ trợ và policy |
| Phụ thuộc edition/plan? | Enterprise/Cloud | Enterprise/Cloud | Cao hơn; phụ thuộc plugin/backend/feature |
| Thay thế backend IAM/tenancy? | Không | Không | Không hoàn toàn; cần defense in depth |

Ví dụ một chính sách **mang tính khái niệm**:

```text
User thuộc Team Checkout
Data source: Loki-Prod
Rule: namespace == "checkout"
Kỳ vọng: truy vấn của user chỉ trả logs trong namespace checkout
```

Đây **không phải cú pháp cấu hình LBAC cụ thể**. Phải dùng UI/API/Terraform provider và rules theo tài liệu tương ứng. Rules có thể có hành vi kết hợp theo membership khác nhau; không được tự suy kiểu AND/OR từ trực giác. Đặc biệt, cần negative test cho người thuộc **nhiều teams**, hoặc không thuộc team có LBAC rule.

## 13. LBAC trên Loki, Prometheus và Tempo: kiểm tra trạng thái hỗ trợ

Theo tài liệu Grafana cập nhật trong giai đoạn biên soạn:
- **Loki:** LBAC datasource được mô tả là khả dụng trên Grafana Cloud; trong Grafana Enterprise cần backend Grafana Enterprise Logs (GEL) phù hợp.
- **Prometheus-compatible metrics:** LBAC được mô tả hỗ trợ trên Grafana Cloud; Grafana Enterprise cần Grafana Enterprise Metrics (GEM) phù hợp.
- **Tempo/Cloud Traces:** hạn chế theo thuộc tính trace có các điều kiện riêng, được mô tả ở mức **public preview** trong tài liệu đang tham chiếu và phụ thuộc Cloud Traces; không coi là tính năng đã sẵn có với self-hosted Tempo OSS hoặc mọi Grafana Enterprise Traces deployment.

Vì preview/entitlement thay đổi theo thời gian, trước khi thiết kế production:
1. Kiểm tra edition/version và backend thực tế.
2. Mở tài liệu LBAC chính thức cho đúng backend.
3. Xác minh hỗ trợ GA hay Preview, quota và điều kiện vận hành.
4. Xem data source có provisioned không; một số đường cấu hình LBAC chỉ hỗ trợ data source tạo thủ công, dù có thể quản lý rules qua Terraform theo feature.
5. Xác nhận **cross-tenant queries** được hỗ trợ hay không; đừng xây giải pháp dựa vào một khả năng không có.
6. Thử với principal chỉ có quyền thấp, và principal thuộc nhiều teams.
7. Xem liệu policy có ảnh hưởng admin/team membership/query API hoặc server-side alerting theo tài liệu sản phẩm.

**Cảnh báo đặc biệt:** Một số triển khai LBAC có hành vi mặc định bất ngờ khi team không có rule hoặc user có nhiều team memberships. Hãy test trường hợp **không có rule** và **nhiều rule**; không mặc định “không có rule thì deny”.

## 14. Tách backend tenants và giới hạn credentials

Ngay cả khi datasource được RBAC hóa, câu hỏi backend vẫn là: **credential mà Grafana dùng có quyền đọc đến đâu?**

### 14.1. Prometheus / metrics-compatible backend

Có nhiều cách triển khai:
- Một Prometheus scrape dữ liệu của một team.
- Nhiều datasource riêng theo environment/tenant.
- Backend multi-tenant có access policy ở API/gateway.
- Metric labels `team`, `namespace`, `environment` để tổng hợp, nhưng labels **không tự là ACL**.

Nếu một credential chung có quyền đọc toàn bộ backend, một error trong UI/RBAC có thể gây lộ diện rộng hơn. Hạn chế credential theo tenant/project và network khi có thể.

### 14.2. Loki / logs

Loki hỗ trợ mô hình multi-tenancy ở những triển khai phù hợp. Tenant selection thường được truyền bằng header `X-Scope-OrgID` từ một thành phần đáng tin hoặc cấu hình client/gateway. **Không cho người dùng tự chọn arbitrary tenant header** nếu đó là lớp cô lập dữ liệu.

Loki labels như `service_name` hoặc `namespace` giúp lọc logs, nhưng nếu tenant chung và credential đủ rộng thì chỉ viết LogQL có `namespace="checkout"` trong dashboard không tạo ranh giới an toàn.

### 14.3. Tempo / traces

Trace ID là định danh liên kết, **không phải secret hoặc quyền truy cập**. Người dùng có thể thử direct lookup một trace ID khác; backend/tenant permissions phải quyết định có trả trace hay không.

Trong mô hình trace multi-tenant hoặc Cloud Traces, kiểm tra tenant scope và backend authorization. Không suy “không tìm thấy trace” là do policy: còn có sampling, retention, exporter loss hoặc sai ID.

### 14.4. Chỉ một đường truy cập lọt ra cũng phá mô hình

Nếu dashboard dùng datasource scoped đúng nhưng cùng người dùng có thể gọi trực tiếp URL backend không được bảo vệ, RBAC Grafana không cứu được đường backend đó. Cần kết hợp:
- Backend auth/tenancy.
- Network policy/gateway.
- Credentials được cấp với scope tối thiểu.
- Datasource permissions/RBAC.
- LBAC nếu có và cần.
- Audit và tests định kỳ.

## 15. Quyền truy cập API/Explore khác quyền chỉnh cấu hình datasource

Một số ranh giới cần phân biệt:
- **Dùng Explore:** là một chức năng Grafana, có thể có quyền điều khiển riêng.
- **Query datasource:** quyền để gửi query đến nguồn dữ liệu. Có quyền Explore không mặc nhiên có Query cho mọi datasource.
- **Read datasource metadata:** biết datasource tồn tại/tên/UID; có thể khác Query.
- **Edit datasource:** thay endpoint, config và các cài đặt khác, thường là quyền nhạy cảm hơn query.
- **Admin datasource:** quản lý permissions của datasource.
- **Gọi API Grafana:** yêu cầu token/session và permissions phù hợp; ẩn menu không phải chặn API.
- **Query backend trực tiếp:** chịu backend auth/network/tenant policy, không dựa vào UI Grafana.

Ví dụ:
- User A được quyền View dashboard Checkout nhưng không có datasource Query → panel có thể hiển thị lỗi permission dù trang mở được.
- User B được quyền Query Loki nhưng không được sửa datasource → logs có thể đọc; endpoint/credentials không được đổi.
- User C có datasource Admin nhưng folder Checkout không cho View → không nên suy người đó tự động xem mọi dashboard.
- User D có role rộng ở organization hoặc inherited folder → quyền thực tế có thể cao hơn dòng grant nhìn thấy ở một màn hình.

Luôn kiểm tra **cả “được” lẫn “không được”**, và đừng chỉ dựa vào nhãn role trên một trang.

## 16. Quy trình cấu hình data source permissions có kiểm soát

Trong một Grafana Enterprise/Cloud có tính năng phù hợp, quản trị viên có thể mở **Connections → Data sources → chọn datasource → Permissions** hoặc vị trí tương đương theo version.

Quy trình ở mức nguyên tắc:
1. Lập danh sách người/teams/service accounts đang cần dùng datasource.
2. Kiểm tra quyền mặc định đang cấp qua **basic roles** và các grants hiện hữu.
3. Ghi lại trạng thái ban đầu và phương án khôi phục.
4. Xác định ai cần `Query`, ai cần `Edit` và ai cần `Admin`.
5. Ưu tiên grant theo team/service account thay vì cấp riêng hàng loạt user nếu quy trình tổ chức cho phép.
6. Thu hẹp grants không cần thiết, **đặc biệt những role grants có phạm vi toàn organization**.
7. Lưu theo quyền quản trị và quy trình change approval.
8. Kiểm tra bằng tài khoản có quyền thấp thực tế, không chỉ bằng Admin.
9. Kiểm tra cả Grafana panel, Explore/API theo quyền, và datasource backend.
10. Ghi lại người thay đổi, nguyên nhân, dữ liệu kiểm thử và thời điểm review lại.

Ví dụ **ma trận mục tiêu**, không phải trạng thái mặc định Grafana:

| Principal | `prom-checkout-prod` | `prom-payments-prod` | `loki-checkout-prod` | `tempo-payments-prod` |
| --- | --- | --- | --- | --- |
| `team-checkout` | Query | Không Query | Query | Không Query |
| `team-payments` | Không Query | Query | Không Query | Query |
| `team-observability-platform` | Query + Admin theo nhiệm vụ | Query + Admin theo nhiệm vụ | Query + Admin theo nhiệm vụ | Query + Admin theo nhiệm vụ |
| `checkout-dashboard-deployer` | Chỉ quyền cần deploy/query theo workflow | Không Query | Theo nhu cầu | Không Query |

Nếu một admin cũng là thành viên của nhiều teams, grants và LBAC rules có thể tương tác phức tạp. Phải test effective behavior thay vì suy kết quả từ bảng dự kiến.

**Mẹo an toàn:** Đầu tiên bảo đảm một account quản trị được ủy quyền còn đường phục hồi; sau đó mới thu hồi quyền rộng. Thử đổi quyền trực tiếp trên datasource production đang dùng bởi on-call có thể gây gián đoạn nhiều dashboards/alerts.

## 17. Thiết kế least privilege và RBAC theo công việc

“Viewer cho tất cả mọi người, rồi dùng folder để tách nhóm” là cấu hình thuận tiện nhưng không phải mô hình least privilege nếu datasource dùng chung có dữ liệu nhạy cảm.

Hãy bắt đầu từ công việc:

| Nhóm/người dùng | Cần làm gì? | Không nên tự động được gì? |
| --- | --- | --- |
| Người xem vận hành Checkout | Xem checkout panels và dữ liệu Checkout | Query toàn metrics/logs Payments |
| Dashboard editor Checkout | Sửa dashboard của nhóm và dùng datasource Checkout | Sửa/delete datasource hoặc folder của team khác |
| SRE trực sự cố đa dịch vụ | Đọc signals cần điều tra với scope được phê duyệt | Quyền quản lý mọi user/license nếu không cần |
| Platform data source administrator | Quản lý datasource/permissions | Quyền xem dữ liệu khách hàng ngoài phạm vi công việc nếu có thể tách |
| CI dashboard deployer | Provision/update dashboards được giao | Global Admin token dài hạn nếu deploy chỉ vài dashboards |
| Auditor | Xem cấu hình/quyền theo chính sách | Query toàn dữ liệu thô nếu nhiệm vụ không yêu cầu |

Các bước thiết kế:
1. Xác định assets: datasource UIDs, folders, alert resources, tenant IDs.
2. Định nghĩa hành động cần thiết: View, Edit, Query, Admin, Provision.
3. Gán groups/teams từ identity provider nếu có và quản lý vòng đời.
4. Ưu tiên fixed role sẵn có khi đủ hẹp; custom role khi thật sự cần.
5. Xem **basic role grants** để tránh custom role hẹp bị grant rộng khác làm mất tác dụng.
6. Đảm bảo source datasource backend bị giới hạn theo credential/tenant.
7. Ghi policy và test cases như một artifact được review.
8. Định kỳ recertify, thu hồi quyền người đã đổi team.

**Least privilege** không phải cho tất cả thành Viewer; đó là **mỗi principal chỉ có hành động và dữ liệu cần cho công việc**, tại mọi lớp có liên quan.

## 18. Teams, SSO và thay đổi quyền theo vòng đời nhân sự

Đối với người dùng được liên kết với nhóm qua SSO/LDAP/SCIM hoặc cơ chế quản trị khác:
- Xác nhận team membership thực tế tại thời điểm login.
- Biết role được cấp bởi SSO mapping hay chỉnh thủ công trong Grafana.
- Thử một người vừa thuộc team Checkout vừa thuộc team SRE.
- Xác minh account cũ có bị thu hồi khi rời team không.
- Phân biệt quyền cấp qua cá nhân, team, basic role, custom/fixed roles.
- Xem quyền hiệu lực sau khi session/token được refresh.
- Không dựa vào giả định “đã xóa khỏi SSO group là mọi token đều mất hiệu lực ngay” nếu chưa kiểm tra lifecycle.

### 18.1. Thay đổi team membership không chỉ ảnh hưởng dashboard

Nếu LBAC dựa trên teams, một lần thêm/xóa team có thể thay đổi **tập dữ liệu** mà user được phép query. Người quản trị nên xem đây là security-sensitive change, cần audit và negative test.

### 18.2. Dùng organization để tách phạm vi khi phù hợp

Organizations là một cách chia dữ liệu cấu hình của Grafana, nhưng:
- Grafana server administrators có quyền đặc biệt ngoài organization.
- Cấu hình datasource/credential ở từng organization phải phù hợp.
- Backend có thể vẫn cấp rộng nếu các organizations dùng cùng một credential.
- Một người có quyền trong nhiều organizations không tự bị hạn chế ở nơi họ được cấp quyền.

Không chỉ tách UI folder hay organization mà bỏ qua backend tenancy.

## 19. Service accounts, automation và token scope

Dashboard provisioning, API scripts, CI/CD và công cụ automation không nên sử dụng user password cá nhân hoặc token có quyền toàn tổ chức nếu chỉ cần một phạm vi hẹp.

Grafana service account thường có:
- Danh tính ứng dụng độc lập với user cá nhân.
- Một basic organization role và, ở triển khai có RBAC, các permissions hẹp hơn.
- Tokens thừa hưởng quyền từ service account.
- Scope hoạt động theo organization mà nó thuộc về.

Thực hành an toàn:
1. Tạo **service account riêng cho workload**: ví dụ `checkout-dashboard-deployer`.
2. Chỉ cấp quyền tạo/sửa dashboards/folders được phép, không mặc định organization Admin.
3. Không cấp `datasources:admin` nếu automation chỉ cập nhật dashboard JSON.
4. Dùng secret manager và CI masked variables để lưu tokens.
5. Giới hạn thời hạn/token rotation nếu có thể.
6. Không đưa token vào dashboard JSON, query text, URL, log hoặc screenshot.
7. Kiểm tra bằng chính token/service account, không chỉ bằng Admin.
8. Thu hồi token khi workload ngừng hoạt động hoặc đổi owner.
9. Theo dõi audit/logs về sử dụng quyền ở mức được tổ chức hỗ trợ.

**Token là một cách xác thực, không phải giấy phép truy cập mọi datasource.** Nếu service account được cấp role rộng, token của nó cũng rộng; cần xem effective permissions.

## 20. Các thao tác server-side: alerting, provisioning, reporting và plugins

Một dashboard Viewer có thể không được query một datasource, nhưng một rule alerting hoặc automation được tạo trước đó vẫn có đường thực thi **server-side** theo permissions/credentials của hệ thống. Vì vậy phải xét riêng:
- Ai được **tạo/sửa alert rules**?
- Alert engine có quyền query datasource nào?
- Rule chạy trong tổ chức/tenant nào?
- Ai được đọc alert query, labels và annotations chứa dữ liệu?
- Provisioning/API chạy bằng service account nào?
- Reporting/export và plugins có thể truy vấn nguồn nào?
- Datasource permissions có áp dụng với use case đó theo version/edition hiện hành không?

Ví dụ, một user không được quyền đọc Loki Payments nhưng một alert rule sinh annotations chứa raw error messages của Payments trên dashboard chung có thể tạo đường lộ dữ liệu **qua output của rule**. Cần review nội dung annotations/alerts và quyền xem chúng, không chỉ khóa query endpoint.

Tương tự, việc thu hồi query permission từ một team có thể làm panel hoặc alert bị ảnh hưởng; nên kiểm tra danh sách consumers trước khi áp dụng chính sách.

## 21. Datasource credentials và proxy: nơi quyền thật sự cần được thực thi

Grafana thường truy vấn nhiều datasources qua backend plugin/proxy, với credentials cấu hình tại datasource hoặc một mô hình auth khác.

Một số nguyên tắc:
- Datasource endpoint không được mở public nếu có dữ liệu nhạy cảm.
- Credentials/backend tokens nên đặt ở **secure configuration/secret store**, không commit vào Git.
- Quyền backend token phải giới hạn theo tenant/project; không dùng superuser credential chỉ để query vài metrics.
- Một số auth mechanisms có thể forward identity hoặc dùng per-user credentials; cần xác minh plugin và backend thực sự hỗ trợ.
- Không tin tưởng client-side filter/variable để bảo vệ dữ liệu.
- Kiểm soát direct access từ network; nếu client có thể gọi backend trực tiếp với credential rộng, Grafana RBAC có thể bị vượt qua ở đường đó.
- Theo dõi rate limits, audit và query activity khi chính sách cần.

Nếu Grafana datasource **có Query permission** nhưng credential backend bị deny tenant, query vẫn có thể thất bại. Đây là hai lớp quyền riêng, không phải một cấu hình “mâu thuẫn” cần tắt RBAC.

### 21.1. Privacy và dữ liệu nhạy cảm

Metrics labels, log lines và trace attributes có thể chứa:
- Account/customer identifiers.
- Error payload hoặc SQL params.
- Tên môi trường, hostname, internal topology.
- Token/secret bị instrumentation ghi nhầm.
- Nội dung hỗ trợ khách hàng hoặc dữ liệu cá nhân.

Access control không thay thế **redaction/minimization trước ingestion**. Không đưa PII vào labels hoặc trace attributes nếu không cần; retention và encryption vẫn cần được thiết kế riêng.

## 22. Chia sẻ dashboard ra ngoài tổ chức là một kênh dữ liệu khác

Một link dashboard nội bộ chỉ đưa người dùng tới trang yêu cầu quyền; nhưng tính năng **externally shared dashboard** (trước đây thường gọi public dashboards) có thể tạo link để người không đăng nhập xem nội dung được chia sẻ, nếu được bật và có quyền tạo.

Cần phân biệt:
- **Chia sẻ link nội bộ:** người nhận vẫn chịu authentication/RBAC tương ứng.
- **Externally shared dashboard:** ai có link có thể xem các panels được chia sẻ trong cấu hình cho phép; khả năng tương tác và loại datasource được hỗ trợ có giới hạn theo tính năng.
- **Snapshot/export/screenshot:** dữ liệu có thể đã được sao chép ra khỏi Grafana, không chịu quyền truy cập động của dashboard gốc.

Theo tài liệu Grafana, externally shared dashboards là read-only và không cho chạy truy vấn arbitrary khác với truy vấn của dashboard chia sẻ; tuy vậy **nội dung các truy vấn đã lưu vẫn có thể lộ dữ liệu** cho người có link, nếu được chia sẻ sai scope.

Trước khi tạo link công khai:
1. Xác minh người nhận và chính sách chia sẻ.
2. Review từng panel, data source, annotation và dữ liệu có thể lộ.
3. Không mặc định mọi plugin/datasource/variable/trace workflow đều được hỗ trợ.
4. Xem khả năng pause/revoke link và tác động lên query load.
5. Không dùng “người xem không sửa được” làm lý do cho phép xuất dữ liệu nhạy cảm.
6. Nếu cần giới hạn dữ liệu theo tenant, xem backend/feature restrictions của cơ chế share cụ thể.

Một link public hiển thị thống kê production nhạy cảm vẫn là **công bố dữ liệu**, dù user không có quyền Edit.

## 23. Provisioning, Terraform và cấu hình dưới dạng mã

Trong nhiều tổ chức, datasources, folders, dashboards hoặc permissions được quản lý qua provisioning files, Terraform, GitOps hoặc API.

Các rủi ro thường gặp:
- Admin chỉnh quyền trên UI nhưng lần reconcile sau ghi đè.
- Một file datasource chung được nhân bản sang nhiều environments với UID/tenant/token sai.
- RBAC policy mới được deploy nhưng user session hoặc service account còn grants cũ.
- Chỉ provision dashboard folder mà quên data source permissions/backend tenant.
- Secret bị lộ trong datasource YAML hoặc CI log.
- Ký hiệu quyền/role trong provider version đã khác tài liệu cũ.

Nguyên tắc:
1. Xác định **source of truth** cho mỗi resource: datasource, permissions, folder, backend tenant.
2. Xác minh feature có hỗ trợ provisioning bằng phương thức đang chọn không. Ví dụ LBAC datasource có giới hạn với data sources được provision qua UI/file, còn rules có thể có hướng quản lý khác tùy feature.
3. Dùng riêng secrets cho từng môi trường và từng tenant.
4. Review diff của IAM/RBAC changes như thay đổi có rủi ro cao.
5. Kiểm tra policy đã thực sự được áp dụng ở runtime.
6. Test account Viewer và các edge cases sau deployment.
7. Có kế hoạch rollback không làm “mở tạm mọi quyền” để chữa No data.

### 23.1. Ví dụ mô tả chính sách dưới dạng bảng, không phải cấu hình có thể deploy

```text
Policy name: checkout-prod-readonly
Principal:   team_checkout
Resource:    datasource prom-checkout-prod
Capability:  Query only
Data scope:  backend tenant checkout-prod
Expiry:      review every quarter
Owner:       Platform Observability
```

Dùng bảng như trên để trao đổi yêu cầu. Việc chuyển nó thành Terraform/API/YAML phụ thuộc **edition, plugin, provider và schema hiện hành**; không tự xem bảng là code policy.

## 24. Thiết kế kiến trúc ví dụ: Checkout, Payments và đội Platform

Giả sử có:
- Grafana cho kỹ sư hai team Checkout và Payments.
- Metrics được thu từ Prometheus-compatible backend.
- Logs vào Loki, traces vào Tempo.
- Đội Platform hỗ trợ incident xuyên dịch vụ.
- Mục tiêu: Checkout không đọc được dữ liệu nhạy cảm của Payments qua UI/API, nhưng SRE Platform có quyền được kiểm soát để điều tra liên hệ giữa services.

### 24.1. Sơ đồ mục tiêu

```mermaid
flowchart LR
    C["Checkout team"] --> GC["Grafana quyền Checkout"]
    P["Payments team"] --> GP["Grafana quyền Payments"]
    S["Platform SRE"] --> GS["Grafana quyền incident theo nhiệm vụ"]
    GC --> DC["Datasource/tenant Checkout"]
    GP --> DP["Datasource/tenant Payments"]
    GS --> DC
    GS --> DP
    DC --> M["Metrics + Logs + Traces Checkout"]
    DP --> N["Metrics + Logs + Traces Payments"]
```

Sơ đồ biểu diễn **mục tiêu phân quyền**, không khẳng định các kết nối là hai Grafana instances tách biệt. Có thể triển khai bằng multiple organizations/instances, datasource permissions/RBAC cùng backend tenancy, LBAC nếu hỗ trợ, hoặc kết hợp.

### 24.2. Các quyền tối thiểu dự kiến

| Thực thể | Dashboard Checkout | Dashboard Payments | Query Checkout datasource | Query Payments datasource |
| --- | --- | --- | --- | --- |
| User Checkout | View | Deny | Allow | Deny |
| User Payments | Deny | View | Deny | Allow |
| Platform on-call có cấp quyền | View | View | Allow | Allow |
| Checkout CI service account | Edit phạm vi được cấp | Deny | Chỉ nếu pipeline cần | Deny |

**Deny trong bảng là kết quả policy mục tiêu**, không có nghĩa Grafana permissions UI luôn cung cấp một nút “Deny” để override grant rộng. Trong nhiều mô hình quyền mang tính cộng dồn, muốn đạt Deny phải **không cấp grant rộng ngay từ đầu**, thu hồi grants mặc định và kiểm tra backend isolation.

### 24.3. Kiến trúc thay đổi theo edition

- Với OSS: thường cần phân tách Grafana organization/instance hoặc dùng backend/gateway tenancy, vì không có cùng bộ data source permissions/RBAC mở rộng như Enterprise/Cloud.
- Với Enterprise/Cloud: có thể hạn chế Query trên datasource theo principal và dùng RBAC action/scope; nếu muốn lọc **bên trong** datasource thì kiểm tra LBAC/backend support.
- Với Loki/Prometheus LBAC: xem điều kiện Cloud/backend Enterprise GEL/GEM và quy tắc team membership; không mặc định mọi datasource tự hỗ trợ.
- Với traces: kiểm tra tình trạng Tempo/Cloud Traces LBAC cụ thể, không coi mọi Tempo datasource tự bảo đảm isolation theo service attribute.
- Với mọi edition: backend token/tenant không nên vượt quyền mục tiêu và đường query trực tiếp cần được bảo vệ.

## 25. Kiểm thử quyền: phải có negative tests

Một chính sách chỉ được chứng thực khi người **không được phép** không thể truy cập dữ liệu ngoài phạm vi **qua các đường hợp lệ trong môi trường thử nghiệm**.

### 25.1. Ma trận test cơ bản

| Test ID | Principal | Thao tác | Kết quả mong muốn |
| --- | --- | --- | --- |
| T1 | Checkout Viewer | Mở Dashboard Checkout | Được xem |
| T2 | Checkout Viewer | Mở Dashboard Payments | Bị chặn theo quyền |
| T3 | Checkout Viewer | Query datasource Checkout | Được phép |
| T4 | Checkout Viewer | Query datasource Payments | Bị chặn query |
| T5 | Checkout Viewer | Query scope Payments qua datasource shared | Bị chặn bởi LBAC/backend isolation nếu yêu cầu |
| T6 | Payments Viewer | Query datasource Checkout | Bị chặn |
| T7 | Platform SRE có cấp quyền | Query cả hai sources trong incident scope | Được phép theo policy |
| T8 | Checkout CI token | Sửa dashboard Payments | Bị chặn |
| T9 | Checkout Editor | Sửa datasource permissions | Bị chặn nếu không được cấp Admin |
| T10 | Account hết hạn/thu hồi | Tiếp tục dùng token hoặc session | Bị vô hiệu theo chính sách áp dụng |

Không dùng dữ liệu production nhạy cảm để “chứng minh” bị lộ. Tạo **synthetic marker metrics/logs/traces** trong sandbox hoặc tenant test để nhìn rõ kết quả mà không đọc nội dung riêng tư.

### 25.2. Query mẫu cho thử nghiệm trong sandbox

Ví dụ PromQL tìm một metric test theo service:

```promql
access_test_marker{team="payments", environment="sandbox"}
```

Ví dụ LogQL tìm synthetic event:

```logql
{team="payments", environment="sandbox"} |= "access-control-test-marker"
```

Ví dụ TraceQL tìm trace test có resource service:

```traceql
{ resource.service.name = "payments-access-test" }
```

Đây là ví dụ giả định; metric/log/trace phải **được tạo hợp pháp trong sandbox**, không tự có trong môi trường. Nếu query trả No data, cần xác minh marker thật đã được ingest và account có quyền *được phép* nhìn thấy marker đó. Chỉ khi baseline data tồn tại mới kết luận truy vấn của principal bị giới hạn.

### 25.3. Ba kết quả cần phân biệt

1. **Permission denied/forbidden:** dấu hiệu policy từ chối, nhưng phải xác minh tầng phát sinh.
2. **No data/empty:** có thể do filter, sampling, retention, thời gian hoặc thiếu metric; **không đủ kết luận bảo mật**.
3. **Query error/timeout:** có thể do mạng, plugin, auth, syntax, rate limit hoặc backend lỗi.

Trong kiểm thử quyền, phải có **positive control**: một user được phép query và nhìn thấy đúng synthetic marker. Nếu cả người được phép cũng No data thì negative test không có giá trị.

## 26. Case study: folder Checkout bị khóa nhưng vẫn query được Payments

### 26.1. Bối cảnh

Một tổ chức triển khai Grafana, ba datasource:
- `prom-prod-global` chứa metrics cả Checkout và Payments.
- `loki-prod-global` chứa logs của cả hai teams.
- `tempo-prod-global` chứa traces nhiều services.

Quản trị viên giới hạn folder `Payments` chỉ team Payments và coi như đã cô lập dữ liệu. Một Checkout Viewer không thấy dashboard Payments nhưng vẫn được query `prom-prod-global` theo quyền mặc định. Kỹ sư phát hiện trong **sandbox test** rằng query metric giả định với label `team="payments"` vẫn có kết quả.

Đây là tình huống mô phỏng để học cách phân tích thiết kế quyền; không phải hướng dẫn khai thác dữ liệu riêng tư.

### 26.2. Phân tích nguyên nhân

- Folder permission chỉ giới hạn dashboard resource.
- Data source `prom-prod-global` vẫn cho Checkout Query.
- Datasource/backend không có label/tenant policy bắt buộc.
- Dashboard variable `team="checkout"` chỉ là filter UX.
- Không có negative test cho cùng user ở ngoài dashboard Checkout.

### 26.3. Các phương án sửa

**Nếu dùng OSS:** phân tách resources/organization/instance và **backend datasource credentials scoped theo tenant**, hoặc dùng gateway đáng tin có policy, rồi thử cả đường truy cập trực tiếp. Không cố dùng folder/variable để thay thế.

**Nếu dùng Enterprise/Cloud:** cân nhắc data source permissions để chỉ cho team Query những datasources được phép. Nếu vẫn phải dùng một datasource shared, đánh giá LBAC đúng edition/backend hoặc backend tenant policies.

**Với Loki/Tempo:** kiểm tra riêng tenant, rules và giới hạn tính năng. Không áp dụng máy móc một policy label Prometheus sang traces.

### 26.4. Tiêu chí hoàn thành

- Checkout vẫn xem được dashboard và query datasource Checkout.
- Checkout không query được datasource/dữ liệu Payments qua các đường thử được phép.
- Payments cũng không tự đọc được Checkout ngoài policy.
- Platform SRE có quyền theo nhiệm vụ vẫn điều tra được incident chung.
- Viewer/Editor/service accounts đều được test.
- Dashboard links, alerting, provisioning và data source credential mapping vẫn vận hành.
- Policy và test evidence được lưu theo quy trình quản trị.

## 27. Bài thực hành: kiểm tra tính khả dụng theo ấn bản và thiết kế quyền an toàn

Bài thực hành này làm trong **sandbox**, nơi có quyền tạo tài nguyên thử hoặc có người quản trị hỗ trợ. Nếu không có quyền Admin/RBAC, bạn vẫn có thể thực hiện phần **khảo sát, thiết kế ma trận quyền và đọc kết quả kiểm thử**; không cần tự thay policy production.

### Bước 1 — Ghi thông tin triển khai

Ghi Grafana edition, version, license/Cloud plan có liên quan, backend datasource types (Prometheus, Loki, Tempo), và liệu tổ chức có sử dụng các tính năng LBAC/RBAC hay không. Những thông tin nào không được phép xem thì đánh dấu **Unknown**; không tự suy đoán.

### Bước 2 — Phân biệt các quyền đang có

Trong môi trường thực hành:
1. Xem basic role của user thử.
2. Xem folder Checkout/Payments và permission inheritance.
3. Xem datasource Query/Edit/Admin permissions nếu UI cho phép.
4. Nếu có RBAC, xem fixed/custom roles và action/scope được gán.
5. Ghi backend tenant/credential scope do quản trị viên cung cấp.

Lập bảng “principal → resource → action → data scope → expected result”.

### Bước 3 — Tạo dữ liệu marker không nhạy cảm

Trong sandbox, tạo hoặc xin cấp hai synthetic markers rõ nguồn:
- Marker Checkout.
- Marker Payments.

Nếu không kiểm soát được backend, dùng dataset có sẵn do quản trị viên cung cấp. Không truy cập dữ liệu khách hàng hoặc dữ liệu riêng tư để thử quyền.

### Bước 4 — Xác minh positive controls

Đăng nhập bằng account được phép của từng team:
- Query marker của chính team.
- Ghi thời điểm, datasource, query và kết quả.
- Kiểm tra datasource không lỗi và time range có dữ liệu.

### Bước 5 — Thử negative controls

Dùng account quyền thấp của Checkout:
- Thử mở dashboard Payments.
- Thử chọn datasource Payments trong Explore nếu có quyền dùng Explore.
- Thử một panel query kiểm thử có policy cho phép thực hiện.
- Thử marker Payments qua shared datasource nếu đây là mục tiêu cần cô lập.

Dừng ngay khi test đã chứng minh kết quả theo quy trình; không cần thu thập dữ liệu thật hoặc thử vượt hạn chế.

### Bước 6 — Nếu có Enterprise/Cloud, quan sát datasource permissions

Chọn một datasource sandbox; dưới sự giám sát của Admin:
- Ghi grants hiện tại, đặc biệt default basic role Query access.
- Chọn principal test và quyền Query phù hợp.
- Thu hồi grants test không cần thiết theo kế hoạch.
- Chạy lại T1–T9 từ bảng kiểm.
- Khôi phục cấu hình baseline khi kết thúc bài thực hành.

Không thực hiện trực tiếp với datasource production đang dùng cho trực ca.

### Bước 7 — Nếu có LBAC, kiểm tra behavior thực tế

Chỉ khi product/backend hỗ trợ và sandbox cho phép:
- Kiểm tra rules/team memberships.
- Test user chỉ thuộc một team.
- Test user thuộc nhiều teams.
- Test principal không có rule.
- Test query dùng exact selector và query rộng.
- Kiểm tra lỗi nếu datasource đã provisioned.
- Ghi rõ backend type, version/feature status.

Đừng kết luận chỉ từ tên nút LBAC hoặc sự tồn tại một label.

### Bước 8 — Kiểm tra service account

Tạo/nhận service account sandbox có quyền hẹp, ví dụ chỉ quản lý dashboard test. Xác minh token không sửa được datasource hoặc dashboard ngoài scope. Không in token trong ảnh chụp/log/report; thu hồi token khi hoàn tất.

### Bước 9 — Kiểm tra các consumers khác

Đối chiếu:
- Panel/dashboard theo Viewer.
- Explore/query API theo quyền nếu được phép.
- Alert rules chạy server-side.
- Provisioning/GitOps và data links.
- Externally shared dashboards nếu sandbox có bật (không xuất bản dữ liệu nhạy cảm).

Đừng sửa cấu hình ngoài phạm vi phê duyệt để “thử cho đủ”.

### Bước 10 — Viết kết luận có thể kiểm chứng

Báo cáo nên có:
- Edition/version/license/features.
- Datasource UIDs, backend types và tenant mapping.
- Effective roles/permissions tại từng lớp.
- Positive/negative controls với synthetic markers.
- Mọi kết quả `Allowed`, `Denied`, `No data`, `Unknown`.
- Lỗ hổng scope/grants quan sát được, không cần nêu dữ liệu nhạy cảm.
- Khuyến nghị sửa theo đúng edition/backend và cách kiểm thử sau thay đổi.

## 28. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Không thấy tab Permissions ở datasource | Edition/license/feature/permission/UI version không phù hợp | Xác minh edition và quyền Admin |
| Viewer không mở được dashboard nhưng query được datasource | Folder/dashboard chặn, datasource query vẫn cho | So effective folder và Query permissions |
| Bật RBAC nhưng user vẫn đọc mọi datasource | Basic role/team/other broad grants còn tồn tại | Audit effective grants và quyền mặc định |
| Viewer mở panel nhưng No data | Query bị chặn, label sai, datasource down hoặc time range rỗng | Test positive control, query error/details |
| Một user được phép Query nhưng không sửa datasource | `Query` khác `Edit` | Xem mức permission |
| Team không được thấy logs nhưng LBAC vẫn trả logs | Rule thiếu, team membership, datasource không hỗ trợ hoặc default semantics | Xác minh rules và backend, dùng markers |
| Chỉ một dashboard bị chặn, Explore còn truy vấn được | Policy chỉ giới hạn UI/folder | Cần datasource/backend isolation |
| Service account sửa được datasource ngoài scope | Token kế thừa role rộng hoặc cấp role sai | Review service account effective role |
| Folder con có quyền thấp mà user vẫn Edit | Quyền cao từ parent/team/basic role | Kiểm tra inherited grants |
| Direct backend API trả dữ liệu ngoài phạm vi | Backend token/network không giới hạn | Kiểm tra tenant credentials/gateway |
| Loki query khác kết quả giữa users | Tenant/LBAC/filter/permission khác | So nguồn và markers, không trích dữ liệu nhạy cảm |
| Tempo trace ID lookup trả No data | Sampling, retention, tenant policy hoặc ID sai | Dùng positive control trước |
| LBAC Tempo không có trên self-hosted Tempo | Tính năng preview Cloud Traces không áp dụng | Kiểm tra support matrix chính thức |
| Datasource được provision nhưng không cấu hình LBAC trên UI | Giới hạn provisioning của LBAC | Theo tài liệu UI/feature, thiết kế datasource phù hợp |
| Cấp custom role hẹp mà vẫn có quyền rộng | Basic/fixed/team grants cộng dồn | Kiểm tra tất cả nguồn cấp quyền |
| Thu hồi permission làm alert không chạy | Alerting query cần quyền/resource scope riêng | Kiểm tra alerting server-side và consumer mapping |
| Viewer thấy annotations chứa nội dung nhạy cảm | Output của alert/dashboard chưa được kiểm soát | Giảm dữ liệu trong annotations và quyền xem |
| Link externally shared lộ thông tin | Public queries hiển thị dữ liệu đã lưu | Pause/revoke, review scope và chính sách |
| Thay quyền trên UI rồi mất sau deploy | Provisioning/GitOps reconcile | Sửa source of truth và test runtime |
| Phân quyền đúng trên Grafana nhưng direct backend không an toàn | Mới bảo vệ frontend | Giới hạn backend auth/network/tenant |

## 29. Checklist thiết kế và rà soát quyền theo ấn bản

- [ ] Tôi phân biệt quyền **dashboard/folder** với quyền **datasource query**.
- [ ] Tôi biết Grafana **OSS/Enterprise/Cloud**, version và điều kiện license/plan thực tế.
- [ ] Tôi không tuyên bố OSS không có phân quyền: basic roles và folder/dashboard permissions vẫn có.
- [ ] Tôi không mặc định Enterprise/Cloud nào cũng bật mọi tính năng RBAC/LBAC.
- [ ] Tôi xác minh basic role, fixed/custom roles và team memberships của principal.
- [ ] Tôi kiểm tra có grant `Query` rộng từ Viewer/Editor/organization mặc định không.
- [ ] Tôi hiểu `Query`, `Edit`, `Admin` là những mức khác nhau.
- [ ] Tôi không dùng menu Explore ẩn, dashboard variables hay URL bí mật làm authorization.
- [ ] Tôi xem datasource UID, datasource credential và backend tenant scope.
- [ ] Tôi xác định rõ khi nào cần LBAC và backend nào hỗ trợ chính sách đó.
- [ ] Tôi kiểm tra trạng thái preview/GA, plugin và provisioning constraints.
- [ ] Tôi có kế hoạch cho user thuộc nhiều teams hoặc không có LBAC rules.
- [ ] Tôi giới hạn dữ liệu trực tiếp ở backend, không chỉ ở query UI.
- [ ] Tôi bảo vệ service account tokens và không cấp role rộng không cần thiết.
- [ ] Tôi kiểm tra folder permission inheritance và organization admin quyền cao.
- [ ] Tôi xem alerting/reporting/provisioning và các đường server-side sử dụng datasource.
- [ ] Tôi đánh giá rủi ro externally shared dashboards và exported snapshots.
- [ ] Tôi dùng synthetic markers, positive controls và negative tests hợp lệ.
- [ ] Tôi không coi `No data` là bằng chứng chắc chắn của `Access denied`.
- [ ] Tôi ghi lại policy, owner, nguồn provisioning, tests và lịch review.
- [ ] Tôi có phương án rollback quyền không làm mất khả năng vận hành của on-call.
- [ ] Tôi không đưa tokens, PII hoặc thông tin khách hàng vào báo cáo kiểm thử.

## 30. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — ranh giới:** Vì sao chỉ cấp quyền xem folder Checkout không đủ bảo đảm user Checkout không query được metrics Payments?

**Câu hỏi 2 — ấn bản:** OSS có thể dùng basic roles và folder permissions không? Tính năng datasource permissions/RBAC mở rộng thường nằm ở đâu?

**Câu hỏi 3 — mức quyền:** `Query`, `Edit` và `Admin` của datasource khác nhau thế nào? Người chỉ xem log cần mức nào?

**Câu hỏi 4 — grants cộng dồn:** Một custom RBAC role chỉ cho Query datasource Checkout nhưng user vẫn query được Payments. Kiểm tra những nguồn quyền nào?

**Câu hỏi 5 — LBAC:** Datasource permissions khác LBAC ở khía cạnh **phạm vi dữ liệu** như thế nào?

**Câu hỏi 6 — backend:** Nếu Grafana UI chặn Payments nhưng một backend token dùng chung đọc được cả hai tenant, rủi ro còn ở đâu?

**Câu hỏi 7 — traces:** Vì sao không thể coi trace ID là quyền truy cập? Khi nào không thể dùng LBAC Tempo self-hosted như một tính năng mặc định?

**Câu hỏi 8 — kiểm thử:** Query marker Payments trả No data từ account Checkout. Tại sao chưa đủ kết luận policy đúng?

**Câu hỏi 9 — service accounts:** Tại sao không dùng organization Admin token dài hạn cho một job chỉ deploy dashboard Checkout?

**Câu hỏi 10 — chia sẻ:** Externally shared dashboard chỉ cho xem, không cho arbitrary query. Liệu vẫn có nguy cơ lộ dữ liệu không?

### 30.1. Đáp án định hướng

1. Folder bảo vệ tài nguyên dashboard; quyền Query trên datasource/shared backend là ranh giới khác. Cần data source permissions, LBAC hoặc backend tenancy tùy edition.
2. Có; OSS có basic roles và folder/dashboard permissions. Datasource permissions và fine-grained RBAC mở rộng được tài liệu Grafana đặt trong Enterprise/Cloud khi feature/entitlement phù hợp.
3. Query cho chạy truy vấn; Edit cho chỉnh cấu hình và có thể xóa datasource; Admin còn quản lý permissions. Người chỉ cần đọc log thường chỉ cần Query trên đúng datasource/tenant.
4. Basic role, quyền cấp qua teams, direct grants, fixed roles, service account, admin rights và backend credential scope.
5. Datasource permissions quyết định có Query **toàn datasource**; LBAC có thể giới hạn **labels/attributes trong datasource** khi backend và product hỗ trợ.
6. Backend/API/network vẫn là đường truy cập; credentials/tenants phải scoped, không chỉ dựa vào UI.
7. Trace ID chỉ là định danh; backend tenant/auth quyết định quyền đọc. LBAC traces có điều kiện hỗ trợ Cloud Traces/preview, không tự áp dụng cho self-hosted Tempo OSS.
8. Có thể marker chưa tồn tại, time range sai, ingestion lag, query lỗi hoặc permission. Cần positive control từ account được phép và negative test hợp lệ.
9. Token kế thừa role rộng, khó kiểm soát blast radius và rotation; dùng service account riêng với quyền tối thiểu theo workflow.
10. Có. Các panel/query được chia sẻ có thể hiển thị dữ liệu không nên công khai; phải review phạm vi, annotations, links và chính sách công bố.

## 31. Tài liệu chính thức để kiểm chứng tính năng theo phiên bản

Các trang sau của Grafana Labs là điểm bắt đầu khi xác minh product/version/plan; link có thể được tổ chức lại theo thời gian:

- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — Role-based access control (RBAC)](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/)
- [Grafana — Data source management và permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/)
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/)
- [Grafana — Label-Based Access Control for data sources](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/)
- [Grafana — Service accounts](https://grafana.com/docs/grafana/latest/administration/service-accounts/)
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/)

Không coi một trang `latest` là tài liệu chính xác của mọi deployment. Khi vận hành hệ thống pin phiên bản, ưu tiên đối chiếu tài liệu version đó và chính sách license/Cloud plan hiện tại.

## 32. Tổng kết: bảo vệ dữ liệu ở ranh giới thật, không chỉ ở dashboard

Một dashboard chia sẻ có thể cần ít quyền sửa nhưng vẫn phải được kiểm soát **dữ liệu mà người xem được phép truy vấn**. Sơ đồ tư duy ngắn:

- **Dashboard/folder permissions:** ai xem/sửa nội dung hiển thị.
- **Datasource permissions:** ai Query/Edit/Admin từng datasource, theo tính năng Enterprise/Cloud phù hợp.
- **RBAC mở rộng:** action/scope chính xác cho các tài nguyên Grafana.
- **LBAC:** khi backend hỗ trợ, lọc dữ liệu theo labels/attributes trong datasource; kiểm tra rõ điều kiện Cloud/Enterprise và trạng thái preview.
- **Backend tenancy/credentials/network:** ranh giới cuối bảo vệ dữ liệu, cần cả khi Grafana được phân quyền tốt.
- **Negative tests:** bằng chứng rằng principal không được phép không thể lấy synthetic marker ngoài scope, trong khi principal được phép vẫn truy cập đúng dữ liệu.
- **Least privilege và audit:** kiểm soát quyền service accounts, provisioning, public sharing và các consumers server-side.

**Ghi nhớ:** **phân quyền dashboard không đồng nghĩa phân quyền dữ liệu**. Để bảo vệ Prometheus, Loki và Tempo khi chia sẻ dashboard, hãy xác định edition và tính năng đang bật, kiểm tra Query grants, RBAC và tenancy, sau đó chứng minh hành vi bằng cả positive/negative tests. Với một tổ chức cần cô lập dữ liệu thật sự, **giao diện gọn gàng không thay thế cơ chế kiểm soát truy cập ở datasource và backend**.


