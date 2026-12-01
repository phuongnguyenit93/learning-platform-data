# Tìm kiếm, phân loại và lọc dịch vụ theo ngữ cảnh sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tìm kiếm (search)**, **khám phá theo danh mục (browse)**, **phân loại (classification)** và **lọc (filtering)** trong software catalog.
2. Thiết kế bộ metadata và taxonomy để developer tìm đúng dịch vụ theo **nhiệm vụ, nhóm sở hữu, miền nghiệp vụ, vòng đời, loại thành phần** và điều kiện vận hành.
3. Chọn chiến lược tìm kiếm, xếp hạng, tự động gợi ý và facets phù hợp với các ngữ cảnh onboarding, phát triển, xử lý sự cố, thay đổi API và triển khai.
4. Mô tả kiến trúc đồng bộ dữ liệu, chỉ mục, kiểm soát truy cập và cách xử lý thông tin lỗi thời trong Internal Developer Platform (IDP).
5. Đo mức thành công của tác vụ tìm kiếm, phát hiện nguyên nhân của kết quả sai hoặc trống và thiết kế vòng cải thiện liên tục.

## 1. Vấn đề: biết mình muốn làm gì nhưng không biết tên dịch vụ

Một lập trình viên mới nhận yêu cầu “thêm kiểm tra khuyến mãi trước khi xác nhận đơn hàng”. Họ biết các khái niệm **đặt hàng**, **khuyến mãi** và **giỏ hàng**, nhưng không biết hệ thống dùng các tên kỹ thuật `checkout-api`, `pricing-worker`, `cart-service` hay một tên khác.

Trong cùng tổ chức, một kỹ sư SRE lại hỏi: “Những service **production** do team Checkout sở hữu, có runbook và liên quan tới thanh toán là những service nào?”. Một người phát triển API muốn tìm “API nào cung cấp dữ liệu đơn hàng?”. Còn platform engineer cần “các service Kubernetes chưa có owner hợp lệ để lập kế hoạch tiếp nhận”.

Nếu catalog chỉ hỗ trợ tìm chính xác tên repository, cả bốn người có thể mất nhiều thời gian. Họ cần một **khả năng tra cứu dựa trên ngữ cảnh công việc**, cho phép phối hợp từ khóa nghiệp vụ, loại thực thể, thuộc tính và mối quan hệ giữa các hệ thống.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, mục tiêu là thiết kế **Internal Developer Platform như một sản phẩm nội bộ**: developer có thể tự tạo dịch vụ, cấp tài nguyên, triển khai qua lộ trình chuẩn (**golden path**), sử dụng service catalog, template, self-service API, guardrail và các năng lực vận hành. Trải nghiệm tìm kiếm là cửa vào quan trọng: phải tìm được service hoặc hành động đúng thì developer mới có thể tự phục vụ một cách hiệu quả.

**Nguyên tắc cốt lõi:** thành công không nằm ở chỗ ô tìm kiếm trả nhiều kết quả; thành công là người dùng **nhận diện đúng thực thể, hiểu nó có phù hợp với nhiệm vụ hay không và biết bước tiếp theo cần làm**.

## 2. Bốn hoạt động bổ sung cho nhau

| Hoạt động | Người dùng bắt đầu từ đâu? | Sản phẩm cần làm gì? | Ví dụ |
|---|---|---|---|
| **Search** | Từ khóa hoặc câu hỏi chưa chính xác | Tìm và xếp hạng thực thể phù hợp | Nhập “đặt hàng” để tìm checkout-api |
| **Browse** | Một hệ phân cấp hoặc nhóm quen thuộc | Dẫn người dùng qua domain, system hoặc team | Domain Commerce → System Checkout |
| **Classification** | Quy ước metadata do tổ chức định nghĩa | Gắn mỗi thực thể vào các nhóm có nghĩa, ổn định | type=service, lifecycle=production |
| **Filtering** | Một tập kết quả hoặc toàn danh mục | Thu hẹp theo điều kiện có cấu trúc | owner=checkout-team và lifecycle=production |

**Phân loại** tạo nền tảng để **lọc** đáng tin. **Search** tìm các ứng viên theo mức liên quan; **filter** loại bỏ ứng viên không thỏa điều kiện. **Browse** hữu ích khi người dùng chưa biết từ khóa nên tìm.

Chẳng hạn, hai truy vấn sau không nhất thiết giống nhau:

- “checkout” là tìm kiếm tự do, có thể tìm ở `name`, `description`, `tags`, `system`, bí danh hoặc tên API liên quan.
- `owner=checkout-team AND lifecycle=production` là ràng buộc có cấu trúc, kết quả phải đáp ứng **cả hai điều kiện** và không thể được đưa vào chỉ vì tên gần giống.

### 2.1. Software catalog và service catalog của nền tảng

Trong một IDP, “catalog” có thể chỉ hai thứ:

- **Software catalog:** danh sách các thành phần đang được phát triển hoặc vận hành như Component, API, Resource, System và Group.
- **Danh mục khả năng self-service:** các template và quy trình nền tảng cung cấp, ví dụ “Tạo REST API”, “Yêu cầu PostgreSQL”, “Cấp môi trường thử nghiệm”.

Người dùng tìm “PostgreSQL” có thể muốn **tìm resource đang tồn tại** hoặc **tạo database mới**. Giao diện cần cho biết kết quả thuộc nhóm nào; nếu có tìm kiếm hợp nhất, phải phân biệt “thực thể” với “hành động tạo mới” bằng tiêu đề, mô tả và quyền phù hợp.

## 3. Ngữ cảnh sử dụng quyết định cách tìm kiếm

Trước khi chọn công nghệ search, hãy mô tả các **nhiệm vụ người dùng**. Những nhiệm vụ khác nhau cần mặc định, bộ lọc và cách hiển thị khác nhau.

| Ngữ cảnh | Câu hỏi thật | Tiêu chí tìm/lọc quan trọng | Hành động sau khi tìm |
|---|---|---|---|
| **Developer mới** | “Service xử lý đơn hàng là gì?” | Tên, mô tả, alias, domain, system, ngôn ngữ nghiệp vụ | Mở overview, docs, repo, owner |
| **Sửa lỗi/feature** | “Phần nào xử lý giá và API liên quan?” | Component, API, tag chức năng, `providesApi`, `consumesApi` | Đọc hợp đồng, xem dependency, sửa mã |
| **SRE/incident** | “Service production của Checkout đang lỗi nằm ở đâu?” | owner, lifecycle, system, môi trường, on-call | Mở dashboard, logs, runbook |
| **Migration** | “Ai còn tiêu thụ API v1?” | API, consumer relation, version, owner | Lập kế hoạch tương thích và liên hệ nhóm |
| **Platform engineering** | “Service nào chưa có runbook/owner?” | loại, maturity/quality, metadata còn thiếu, phạm vi tổ chức | Sửa metadata, nhắc owner, cải thiện golden path |
| **Tạo dịch vụ** | “Mẫu worker nào phù hợp với Kafka?” | template, công nghệ, khả năng cấp tài nguyên, mức hỗ trợ | Chạy workflow self-service có policy |

**Ngữ cảnh không nhất thiết phải được hệ thống đoán tự động.** Người dùng có thể chủ động chọn một chế độ “Sự cố”, “Tìm API”, “Tìm template” hoặc mở catalog từ trang một system cụ thể. Ngữ cảnh có thể đến từ đường dẫn hoặc bộ lọc được chọn; mọi suy đoán dựa trên vai trò hoặc lịch sử cần minh bạch và cho phép đổi.

### 3.1. Mục tiêu của một trang kết quả

Mỗi kết quả nên giúp người dùng quyết định có đáng mở hay không. Một dòng kết quả hữu ích có thể gồm:

- **Tên và loại:** `checkout-api · Component / service`.
- **Mô tả ngắn:** “Xác nhận giỏ hàng và tạo đơn”.
- **Owner và system:** `checkout-team · commerce`.
- **Lifecycle:** `production` (giai đoạn quản lý, không phải trạng thái sức khỏe runtime).
- **Mối liên quan đến truy vấn:** ví dụ trùng tag `checkout` hoặc khớp mô tả “đặt hàng”.
- **Đường đi tiếp:** trang chi tiết, tài liệu, repository hoặc hành động có quyền truy cập.

Một trang chỉ hiện `component:default/checkout-api` mà không có mô tả, owner hay ngữ cảnh buộc người dùng mở nhiều trang để nhận diện đúng dịch vụ.

## 4. Taxonomy: mô hình phân loại có kiểm soát

**Taxonomy** là tập quy ước phân loại và các giá trị được chấp nhận. Nó hỗ trợ lọc, thống kê, điều hướng và chính sách. Không nên để mỗi team tự đặt vô hạn cách viết như `prod`, `production`, `live`, `prd` rồi coi đó là bốn lifecycle khác nhau.

### 4.1. Những chiều phân loại thường cần

| Chiều phân loại | Ví dụ | Mục đích |
|---|---|---|
| **Entity kind** | Component, API, Resource, System, Group | Xác định đang tìm loại thực thể nào |
| **Component type** | service, website, library, worker | Phân biệt trách nhiệm của thành phần |
| **Lifecycle** | experimental, production, deprecated | Hiểu giai đoạn hỗ trợ/quản lý |
| **Domain / System** | sales / commerce | Điều hướng theo kiến trúc và nghiệp vụ |
| **Owner group** | checkout-team | Lọc theo trách nhiệm hỗ trợ |
| **Functional tags** | checkout, payments, reporting | Tìm theo tính năng/chủ đề |
| **Technology** | java, go, nodejs, kafka | Hữu ích khi tìm ví dụ kỹ thuật hoặc nâng cấp stack |
| **Criticality / tier** | tier-1, tier-2 | Hỗ trợ vận hành và chính sách theo mức quan trọng |
| **Compliance / data class** | internal, confidential | Dùng cho quản trị nếu quyền hiển thị cho phép |
| **Metadata quality** | owner-verified, missing-runbook | Theo dõi độ sẵn sàng của catalog |
| **Environment presence** | dev, staging, production | Tra cứu nơi có deployment, dựa trên nguồn runtime |

**Không có nghĩa mọi chiều trên đều là trường chuẩn Backstage.** Ví dụ, `kind`, `metadata.tags`, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.system` của Component có cách biểu diễn quen thuộc; nhưng criticality, môi trường triển khai, dữ liệu compliance hoặc chất lượng metadata thường cần schema mở rộng hay integration riêng.

### 4.2. Phân loại theo thực thể, tránh trộn lẫn các lớp

`Component` có thể có lifecycle `production` ngay cả khi workload production đang **Degraded**. Một service thuộc system commerce không có nghĩa nó **chạy trong cùng cluster** với tất cả component khác. `Group` là owner của service không phải nhất thiết là team trực cảnh báo 24/7.

Khi thiết kế facet, cần đặt tên đúng ý:

- **Lifecycle: production** — component đang ở giai đoạn sản xuất.
- **Has deployment in: production** — integration đã thấy một deployment sản xuất.
- **Runtime health: Degraded** — số đo có timestamp từ công cụ quan sát.

Trộn ba thuộc tính thành một bộ lọc “Production OK” sẽ gây hiểu nhầm, nhất là khi ingestion chậm hoặc dữ liệu thiếu.

### 4.3. Các giá trị chuẩn, alias và tag tự do

Một taxonomy thường cần cả hai:

1. **Controlled vocabulary:** những trường dùng để lọc chính xác hoặc áp policy, chẳng hạn lifecycle, type, domain, owner, tier. Có cơ chế chọn từ danh sách hợp lệ.
2. **Free-form tags có quản trị:** từ khóa chức năng như `checkout`, `promotions`, `order-fulfillment`. Cho phép mở rộng nhưng có quy tắc chuẩn hóa tên và phát hiện tag trùng nghĩa.

Ví dụ “payments”, “payment” và “thanh-toán” có thể được ánh xạ về một nhóm từ khóa tìm kiếm, trong khi giá trị chuẩn trong metadata là `payments`. Cần phân biệt **alias phục vụ search** với việc tự động đổi tên canonical tag. Thay đổi taxonomy ảnh hưởng tới filter, dashboard, query bookmark và policy; nên có quy trình migration.

### 4.4. Hierarchy và graph không phải một

**Domain → System → Component** có thể dùng để browse theo cấu trúc, nhưng thực tế một component vẫn có quan hệ phụ thuộc xuyên system hoặc nhiều API consumer ngoài domain. Breadcrumb thể hiện vị trí tổ chức logic; dependency graph thể hiện các quan hệ có ngữ nghĩa khác.

Không nên dùng “cùng Domain” như bằng chứng chắc chắn rằng hai service phụ thuộc nhau.

## 5. Thiết kế metadata để tìm được dịch vụ

Khả năng tìm kiếm phụ thuộc vào **chất lượng dữ liệu đầu vào**. Một search engine tốt không thể suy ra mục đích một service nếu metadata chỉ có tên viết tắt khó hiểu.

| Trường | Dùng trong tìm kiếm | Quy tắc đề xuất |
|---|---|---|
| Canonical ID | Exact lookup, resolve liên kết | Duy nhất theo kind/namespace/name |
| Display title | Hiển thị dễ đọc | Ngắn, rõ, không chứa thông tin bí mật |
| Description | Tra cứu bằng ngôn ngữ tự nhiên | Mô tả “làm gì” và ranh giới trách nhiệm |
| Aliases / synonyms | Từ khóa lịch sử, tiếng Việt/Anh, tên cũ | Có mapping được duy trì và kiểm tra |
| Tags | Chức năng, công nghệ, mục đích | Chuẩn hóa dạng từ và tránh tag mơ hồ |
| Kind/type | Facet phân loại | Dùng giá trị thống nhất |
| Owner | Facet, contact và filter | Resolve được tới group có thật |
| System/domain | Browse và filter | Không tự suy ra chỉ từ repo path |
| Lifecycle | Lọc theo vòng đời | Từ vựng chuẩn và owner cập nhật |
| APIs/dependencies | Tìm theo quan hệ | Có ref resolve được và provenance |
| Docs/repo links | Bước tiếp sau tìm kiếm | Link hợp lệ, phân quyền thích hợp |
| Source and updatedAt | Đánh giá độ mới, chẩn đoán | Phân biệt metadata khai báo và runtime |

Không cần đưa mọi field vào chỉ mục full-text. Ví dụ địa chỉ endpoint nội bộ, account ID hoặc đường dẫn chứa dữ liệu nhạy cảm có thể cần giới hạn quyền hoặc chỉ lập chỉ mục riêng cho người được phép.

### 5.1. Viết mô tả tốt giúp tìm bằng nghiệp vụ

**Mô tả yếu:** “Service xử lý checkout”.

**Mô tả hữu ích:** “Tiếp nhận giỏ hàng, xác thực điều kiện đặt hàng và tạo đơn; cung cấp Checkout API cho web và mobile. Không xử lý hoàn tiền.”

Mô tả thứ hai hỗ trợ các truy vấn “giỏ hàng”, “đặt hàng”, “checkout API” và giúp người dùng loại bỏ kết quả khi muốn tìm chức năng hoàn tiền.

### 5.2. Tên khác nhau, cùng một ý nghĩa

Trong tổ chức đa ngôn ngữ, tên doanh nghiệp và tên kỹ thuật không luôn trùng nhau:

| Người dùng nhập | Từ/định danh liên quan có thể mở rộng |
|---|---|
| đặt hàng | order, checkout, order-create |
| giá, khuyến mãi | pricing, promotion, discount |
| thanh toán | payment, billing, charge |
| báo cáo | reporting, analytics |
| giỏ hàng | cart, shopping-cart |

Các ánh xạ này là **ví dụ**, không phải từ điển đúng cho mọi doanh nghiệp. Chẳng hạn “billing” đôi khi là xuất hóa đơn chứ không phải thanh toán. Synonym expansion nên được quản trị theo ngữ cảnh và quan sát truy vấn thực tế để tránh kéo nhiều kết quả sai.

### 5.3. Ví dụ catalog descriptor

Ví dụ minh họa một `Component` theo mô hình Backstage; đường dẫn và tên group là giả định:

~~~yaml
# catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: >
    Tiếp nhận giỏ hàng, xác thực yêu cầu đặt hàng và tạo đơn.
    Cung cấp API checkout cho các giao diện khách hàng.
  tags:
    - checkout
    - order
    - commerce
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/docs/checkout-api
      title: Tài liệu checkout-api
    - url: https://example.org/runbooks/checkout-api
      title: Runbook vận hành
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

Ở đây, thông tin có thể dùng để lập chỉ mục tên, title, description, tags, type, lifecycle, owner, system và quan hệ API/dependency. Các thực thể `Group`, `System`, `API`, `Resource` được tham chiếu cần tồn tại hoặc được provider phát hiện thì liên kết mới đầy đủ.

**Lưu ý:** đoạn YAML không định nghĩa alias tiếng Việt hoặc một field `environments` chuẩn. Nếu muốn tìm “đặt hàng” từ “checkout”, có thể cấu hình synonyms ở tầng search hoặc bổ sung metadata được quản trị theo schema tùy chỉnh. Môi trường triển khai cần tới từ CI/CD, GitOps hoặc inventory; không suy ra chỉ từ `spec.lifecycle`.

## 6. Truy vấn: từ khóa, trường chính xác và quan hệ

Tùy sản phẩm, có thể dùng nhiều hình thức truy vấn kết hợp:

| Kiểu truy vấn | Phù hợp khi | Ví dụ |
|---|---|---|
| **Exact ID / prefix** | Người dùng biết định danh hoặc một phần tên | `checkout-api`, `component:default/checkout-api` |
| **Full-text** | Biết khái niệm nhưng không biết tên | “tạo đơn hàng” |
| **Fuzzy / typo tolerance** | Gõ sai chính tả hoặc thiếu ký tự | `checkuot` → `checkout` |
| **Synonym expansion** | Tên nghiệp vụ khác tên kỹ thuật | “đặt hàng” → “checkout” |
| **Structured filters** | Biết điều kiện bắt buộc | `owner=checkout-team AND lifecycle=production` |
| **Graph-based query** | Muốn tìm provider, consumer hoặc dependency | “Service nào cung cấp checkout-public-api?” |
| **Browse taxonomy** | Chưa biết từ khóa hoặc muốn xem nhóm | Domain Sales → System Commerce |

Các cách tìm kiếm trên có mức hỗ trợ khác nhau tùy search engine, mô hình entity và plugin. Không nên hứa rằng tìm bằng mọi câu hỏi ngôn ngữ tự nhiên sẽ tự hoạt động chỉ vì catalog đã lưu metadata.

### 6.1. Chuẩn hóa truy vấn

Với tiếng Việt, có thể cân nhắc:

- Chuẩn hóa Unicode và chữ hoa/chữ thường theo quy ước của bộ máy tìm kiếm.
- Hỗ trợ truy vấn có dấu và không dấu, ví dụ “thanh toán” và “thanh toan”.
- Ánh xạ thuật ngữ tiếng Việt/Anh, bí danh và tên service cũ.
- Tách từ phù hợp ngôn ngữ; các thuật ngữ kỹ thuật có dấu gạch ngang hoặc ký tự đặc biệt cần xử lý riêng.
- Giữ **exact match** cho canonical ID, tên API và định danh được sao chép từ code.

Không phải cứ bật fuzzy matching tối đa là tốt. Với các tên gần nhau như `billing-api` và `build-api`, việc sửa lỗi gõ quá rộng có thể trả về hệ thống hoàn toàn khác. Nên ưu tiên khớp chính xác rồi mới mở rộng khi cần.

### 6.2. Xếp hạng theo mức liên quan

Một chiến lược minh họa:

1. Ưu tiên **canonical ID** hoặc tên entity trùng khớp chính xác.
2. Tiếp theo là `title`, alias đã quản trị, tên API liên quan và tên system.
3. Sau đó là mô tả và tag chức năng.
4. Khi cần, điều chỉnh theo ngữ cảnh đã chọn như owner, system hoặc loại entity.
5. Có thể dùng độ tin cậy metadata làm tín hiệu phụ, nhưng không giấu kết quả cần thiết chỉ vì trường chất lượng chưa đủ.

Một hàm xếp hạng khái niệm có thể viết:

~~~text
relevance(query, entity, context)
  = text_match_score(query, name/title/description/tags)
  + alias_match_bonus(query, verified_aliases)
  + exact_id_bonus(query, canonical_ref)
  + context_fit_bonus(context, kind/system/relations)
  - stale_or_unverified_penalty(entity)
~~~

Đây là **mô hình tư duy**, không phải công thức chuẩn của Backstage hoặc cấu hình có thể dùng trực tiếp. Trọng số, thuật toán BM25/vector và giới hạn áp dụng cần thử nghiệm bằng tập câu hỏi thực của người dùng.

**Không dùng độ phổ biến làm tín hiệu duy nhất.** Nếu luôn đẩy service nhiều lượt xem lên đầu, các service nhỏ nhưng đúng chức năng có thể không bao giờ được khám phá. Kết quả nên có phần mô tả lý do liên quan để người dùng tự đánh giá.

## 7. Faceted filtering: thiết kế bộ lọc giúp thu hẹp đúng

**Facet** là một chiều phân loại có thể chọn để lọc, thường kèm số lượng kết quả theo từng giá trị. Ví dụ:

~~~text
Tìm kiếm: "checkout"

Loại thực thể
  Component (12)    API (4)       Resource (2)

Owner
  checkout-team (9) commerce-team (5) platform-team (2)

Lifecycle
  Production (13)   Experimental (3)   Deprecated (2)

System
  Commerce (15)     Retail Platform (3)
~~~

Con số chỉ để minh họa. Khi người dùng chọn `kind=Component`, `owner=checkout-team` và `lifecycle=production`, tập kết quả phải đáp ứng **tất cả các chiều đang ràng buộc**.

### 7.1. Kết hợp nhiều giá trị

Một quy tắc dễ hiểu:

- **OR trong cùng facet** nếu chọn nhiều giá trị, ví dụ owner là `checkout-team` **hoặc** `commerce-team`.
- **AND giữa các facet**, ví dụ owner thuộc hai team nói trên **và** lifecycle là `production` **và** kind là `Component`.
- **Text query** được áp dụng cùng với các filter; những kết quả không thỏa filter không được xếp hạng để quay trở lại.

Ví dụ:

~~~text
query = "đặt hàng"
kind IN ["Component", "API"]
owner IN ["checkout-team", "commerce-team"]
lifecycle IN ["production"]

predicate = text_matches("đặt hàng")
        AND kind IN ("Component", "API")
        AND owner IN ("checkout-team", "commerce-team")
        AND lifecycle = "production"
~~~

Không phải API entity nào cũng cùng tập field với Component. Nếu một facet như `lifecycle` không áp dụng cho vài loại entity, giao diện phải nói rõ quy tắc: ẩn/disable tùy loại hay lọc bỏ thực thể thiếu trường. Tránh diễn giải thiếu giá trị thành một giá trị hợp lệ như “production”.

### 7.2. Lựa chọn facets theo nhiệm vụ

- **Tìm thành phần để sửa code:** owner, system, kind/type, technology, repository.
- **Tìm API:** provider, consumer, lifecycle, API type, contract version, system.
- **Xử lý sự cố:** owner/on-call, system, production deployment, health status có timestamp, runbook availability.
- **Cải thiện chất lượng catalog:** missing owner, broken docs link, stale metadata, unverified relation.
- **Tìm template tự phục vụ:** loại workload, runtime, support tier, khả năng cấp tài nguyên, yêu cầu phê duyệt.

Không nên đưa mọi facet lên một màn hình. Giao diện có thể hiển thị vài facet phổ biến trước, cho mở rộng “Bộ lọc nâng cao”, và lưu những tổ hợp được dùng thường xuyên.

### 7.3. Số lượng kết quả (facet counts)

Facet counts cần phản ánh **tập dữ liệu mà người dùng được quyền nhìn thấy và bộ lọc đang có hiệu lực**. Ví dụ, đang lọc `kind=Component` thì số `owner=checkout-team` không nên đếm cả những Resource bị loại.

Với multi-select facet, thường cần **định nghĩa rõ cách tính counts** theo bộ lọc hiện tại: có tính cả lựa chọn khác cùng facet không, có đang loại giá trị đang chọn khỏi điều kiện đếm không. Các cách tính khác nhau đều có thể hợp lý; UI nên nhất quán và có test hành vi.

**Yêu cầu bảo mật:** không được dùng tổng counts không phân quyền để suy ra có bao nhiêu service bí mật. Search, facet aggregation, autocomplete và các gợi ý liên quan đều cần cùng mức kiểm soát truy cập.

## 8. Kiến trúc tìm kiếm trong IDP

Một thiết kế phổ biến:

~~~mermaid
flowchart LR
    G["Git / Catalog descriptors"] --> I["Ingestion"]
    A["API registry / Docs / Group directory"] --> I
    R["CI/CD / Cloud / Kubernetes / GitOps"] --> I
    I --> N["Normalize identity, metadata & relations"]
    N --> V["Validation / Reconciliation / Provenance"]
    V --> C["Catalog data & entity graph"]
    C --> X["Search indexing & facets"]
    X --> Q["Query API / Authorization"]
    Q --> UI["Developer Portal"]
    UI --> S["Docs / Repo / Dashboard / Self-service workflow"]
    UI -.->|Báo metadata sai hoặc kết quả thiếu| V
~~~

Đây là sơ đồ logic. Trong triển khai thật, một số plugin có thể lấy dữ liệu trực tiếp từ nguồn khi render trang, hoặc index được tạo từ các processor khác nhau.

### 8.1. Tách nhiệm vụ của các lớp

**Ingestion:** thu thập dữ liệu từ catalog descriptor, SCM, provider và các hệ thống vận hành. Có lịch đồng bộ, retry, error log và khả năng xử lý dữ liệu thiếu.

**Normalization:** chuẩn hóa canonical ID, tên nhóm, từ khóa, alias, kind, taxonomy và relation. Đây là nơi xử lý mâu thuẫn `checkout-svc` với `checkout-api` nếu chứng cứ đủ tin cậy.

**Validation:** kiểm tra schema, owner tồn tại, lifecycle hợp lệ, reference có thể giải quyết, URL quan trọng và nguồn metadata. Cần phân biệt lỗi chặn với cảnh báo để không làm developer mắc kẹt.

**Catalog graph:** lưu thực thể và quan hệ logic, phục vụ trang chi tiết, truy vấn owner, API consumer, dependency và khám phá theo system.

**Search index:** lưu các trường phục vụ full-text và faceted search. Có thể dùng search engine hoặc plugin phù hợp quy mô; bản chỉ mục là **bản dẫn xuất**, cần cơ chế cập nhật khi dữ liệu gốc thay đổi.

**Query API + authorization:** nhận query và filter, áp quyền truy cập, xếp hạng, phân trang và trả kết quả cùng metadata cần thiết.

**UI:** trình bày kết quả dễ đánh giá, cho phép chuyển sang hành động như mở repo, runbook, pipeline hoặc template mà người dùng có quyền.

### 8.2. Eventual consistency và trạng thái chỉ mục

Khi developer tạo service từ template, workflow có thể commit `catalog-info.yaml`, nhưng catalog ingestion và search index chưa cập nhật ngay. Do đó:

- Không nên hiện “Đã sẵn sàng để tìm kiếm” ngay khi repository vừa được tạo.
- Workflow có thể hiển thị `CREATED`, `REGISTERING`, `INDEXING`, `READY` hoặc `FAILED` theo quy trình riêng.
- Cho phép mở entity URL trực tiếp và theo dõi trạng thái ingestion.
- Log phải phân biệt **file metadata chưa hợp lệ**, **entity chưa được ingest**, **đã ingest nhưng chưa index**, **quyền truy cập bị từ chối** và **truy vấn không khớp**.

Các trạng thái trên là **ví dụ trạng thái workflow của IDP**, không phải enum chuẩn do mọi nền tảng cung cấp. Tính nhất quán cuối cùng phải được giải thích cho developer để họ không nghĩ service đã bị mất.

### 8.3. Chỉ mục đa nguồn và dữ liệu thay đổi nhanh

Các trường như tên, mô tả và owner có thể thay đổi ít hơn health/sync status của deployment. Không nhất thiết index đầy đủ health mỗi vài giây nếu yêu cầu chỉ là tìm service theo chức năng. Có thể:

1. Dùng catalog index cho danh tính, ownership và thông tin tương đối ổn định.
2. Truy vấn deployment/observability integration khi cần hiển thị trạng thái hiện hành.
3. Nếu hỗ trợ lọc theo health, thiết kế cơ chế đồng bộ, timestamp và trạng thái `unknown` khi nguồn quá cũ.

Điểm quan trọng là **một kết quả tìm kiếm không được tự biến metadata lịch sử thành tuyên bố về sức khỏe production hiện tại**.

## 9. Hợp đồng truy vấn và kết quả: ví dụ API giả định

Giả sử platform team xây một endpoint tìm kiếm hợp nhất. API dưới đây là **minh họa do tổ chức tự thiết kế**, không phải endpoint được đảm bảo có sẵn trong Backstage:

~~~http
POST /platform/v1/catalog/search
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "query": "đặt hàng",
  "filters": {
    "kinds": ["Component", "API"],
    "owners": ["group:default/checkout-team"],
    "lifecycles": ["production"]
  },
  "sort": "relevance",
  "pageSize": 20,
  "cursor": null
}
~~~

Phản hồi minh họa:

~~~json
{
  "items": [
    {
      "ref": "component:default/checkout-api",
      "title": "Checkout API",
      "kind": "Component",
      "description": "Tiếp nhận giỏ hàng và tạo đơn đặt hàng",
      "ownerRef": "group:default/checkout-team",
      "systemRef": "system:default/commerce",
      "lifecycle": "production",
      "matchedFields": ["description", "tags"],
      "catalogUrl": "/catalog/default/component/checkout-api"
    }
  ],
  "facets": {
    "kinds": [{"value": "Component", "count": 1}],
    "owners": [{"value": "group:default/checkout-team", "count": 1}]
  },
  "nextCursor": null
}
~~~

**Nguyên tắc hợp đồng:**

- Dùng canonical entity ref để mở trang, không dựa vào display title.
- `filters` là điều kiện bắt buộc; `sort=relevance` chỉ sắp xếp phần kết quả còn lại.
- Phân trang phải ổn định nhất có thể; cursor có thể gắn với snapshot/index version khi kết quả biến động.
- `matchedFields` có thể giúp giải thích vì sao service xuất hiện.
- Chỉ trả thông tin người gọi được phép xem; quyền phải được kiểm tra ở backend, không chỉ ẩn bằng UI.
- Giới hạn `pageSize` và chi phí truy vấn để tránh tải quá mức. Ghi log theo cách bảo vệ dữ liệu truy vấn nhạy cảm.

### 9.1. Trường hợp tìm kiếm theo quan hệ

Nếu người dùng hỏi “ai tiêu thụ checkout-public-api?”, nên dùng graph hoặc index quan hệ. Thay vì tìm chuỗi `checkout-public-api` trong mô tả của mọi service, có thể truy vấn các `consumesApi` ref có target phù hợp; sau đó trả Component, owner và ngữ cảnh.

Một cách khác là xây index mở rộng chứa các trường **provider refs**, **consumer refs**, **dependency refs**. Cần phân biệt cạnh được khai báo, cạnh suy luận và cạnh quan sát runtime, đồng thời đảm bảo filter không trộn ý nghĩa.

## 10. Trải nghiệm tìm kiếm và bộ lọc trên giao diện

Giao diện tốt cần hỗ trợ **tốc độ xác định kết quả**, khả năng quay lại bộ lọc và xử lý khi tìm không thấy.

### 10.1. Khu vực tìm kiếm

- Ô tìm kiếm rõ ràng với placeholder có ví dụ phù hợp, chẳng hạn “Tên service, chức năng, team hoặc API…”.
- Autocomplete nên ưu tiên entity hợp lệ và gợi ý truy vấn rõ nghĩa; tránh tự động điền thuật ngữ sai.
- Hỗ trợ bàn phím, trạng thái loading, khả năng xóa từ khóa và thông báo lỗi truy vấn.
- Giữ từ khóa đã nhập khi người dùng chuyển facet hoặc quay lại từ trang chi tiết.
- Với tìm kiếm theo chức năng, có thể hiển thị “khớp mô tả” hoặc “khớp alias” để tăng khả năng giải thích.

### 10.2. Bộ lọc và cấu trúc trang

- Hiển thị các facet theo task: kind/type, owner, system, lifecycle trước; công nghệ hoặc metadata quality trong phần mở rộng.
- Dùng **chips** hoặc đoạn mô tả điều kiện đang áp dụng; có nút xóa từng filter và xóa tất cả.
- Với danh sách dài (hàng trăm team), cho phép tìm trong facet và giới hạn số giá trị hiển thị.
- Làm rõ các giá trị `Unknown`, `Not provided`, `Not applicable` thay vì gộp hết thành trống.
- Cho người dùng chia sẻ URL hoặc lưu một saved view nếu sản phẩm hỗ trợ; URL cần xử lý phù hợp khi chứa truy vấn nhạy cảm.

### 10.3. Empty state có ích

Khi không có kết quả:

1. Nói rõ đã dùng query và filter nào.
2. Đề xuất bỏ một số filter quá hẹp hoặc đổi từ khóa/bí danh.
3. Cho phép duyệt theo domain/system hoặc liên hệ owner/platform support.
4. Nếu nguồn chưa index hoặc có lỗi đồng bộ, hiển thị trạng thái tương ứng.
5. Nếu người dùng không có quyền, không tiết lộ tên entity bị hạn chế; giải thích theo chính sách ở mức phù hợp.

Tránh gợi ý “Hãy thử lại” chung chung nếu hệ thống đã biết nguyên nhân nằm ở ingestion hoặc phân quyền.

### 10.4. Khả năng tiếp cận và tính nhất quán

Các facet, ô tìm và thẻ kết quả cần có nhãn rõ, hỗ trợ điều hướng bàn phím, tiêu điểm dễ nhìn, thông báo số kết quả khi bộ lọc thay đổi và bố cục dùng được trên màn hình hẹp. Không chỉ dùng màu sắc để thể hiện lifecycle hoặc health; phải có chữ mô tả.

## 11. Phân quyền, riêng tư và chính sách bảo vệ

Software catalog có thể chứa thông tin nhạy cảm về kiến trúc, owner, API, cluster, dữ liệu và đối tác. Một thiết kế search tốt cần **ủy quyền ngay tại lớp truy vấn và dữ liệu trả về**.

### 11.1. Lọc theo quyền trước khi hiển thị và tổng hợp

Một người chỉ được xem tập thực thể `Visible(user)`. Kết quả đúng về mặt an toàn là giao của:

~~~text
Results(user, query, filters)
  = Visible(user)
    INTERSECT MatchText(query)
    INTERSECT MatchFilters(filters)
~~~

Các số liệu facets, autocomplete, truy vấn graph và export cũng phải tuân theo phạm vi `Visible(user)`. Nếu đếm toàn bộ entity trước rồi chỉ ẩn hàng kết quả trong UI, số lượng hoặc từ gợi ý có thể làm lộ sự tồn tại của các service mà người dùng không được phép biết.

Ở quy mô lớn, kiểm tra quyền có thể dùng **security-trimmed index**, query-time authorization hoặc cơ chế khác. Cách chọn phụ thuộc mô hình quyền và công nghệ, nhưng yêu cầu vẫn là **kết quả và thống kê không vượt quá quyền người gọi**.

### 11.2. Quyền xem không phải quyền thao tác

Trang catalog có thể dẫn tới nút “Deploy”, “Create resource”, “Rollback” hoặc “Change owner”. Mọi hành động vẫn phải được kiểm tra ở backend và công cụ thực thi như IAM, CI/CD, provisioning controller hoặc GitOps. Kết quả search chỉ giúp tìm đúng đích, không tự cấp quyền.

### 11.3. Log và dữ liệu truy vấn

Truy vấn search có thể chứa tên khách hàng, ID sự cố hoặc thông tin chưa công khai. Cần xác định rõ logging, thời hạn lưu giữ, cách ẩn danh khi đo sử dụng và quyền truy cập dữ liệu telemetry. Không nên lưu secret trong metadata catalog hay trong nội dung tìm kiếm.

## 12. Chất lượng dữ liệu và những tình huống khó

| Tình huống | Nguyên nhân thường gặp | Cách điều tra/xử lý |
|---|---|---|
| **Tên đúng nhưng không xuất hiện** | Entity chưa ingest, chưa index, sai namespace hoặc không có quyền | Kiểm tra nguồn, trạng thái ingest, index và quyền theo thứ tự |
| **Nhiều bản ghi cùng tên** | Khác namespace/kind; import trùng hoặc đổi tên chưa reconcile | Hiển thị canonical ref, phân biệt bản ghi hợp lệ, xử lý duplicate |
| **Tìm “đặt hàng” không ra checkout** | Mô tả thiếu ngữ nghĩa; chưa có synonym; tokenization | Cập nhật description/tags, alias và bộ kiểm thử truy vấn |
| **Filter owner trả sai team** | Group ref cũ, owner string không giải quyết được | Xác minh group, quy trình chuyển ownership, đồng bộ directory |
| **Service production không hiện khi lọc môi trường** | Lifecycle và deployment presence bị nhầm | Tách hai facet, hiển thị nguồn và thời điểm runtime |
| **API v1 và v2 bị gộp** | Không có entity/version quy ước | Xác định model version và relation consumer |
| **Facet counts không khớp số kết quả** | Cách tính multi-select, phân trang, ACL hoặc index lag | Công bố ngữ nghĩa facet, kiểm tra snapshot và ủy quyền |
| **Kết quả phổ biến lấn át đúng kết quả** | Ranking ưu tiên popularity hoặc metadata trùng lặp | Bổ sung test relevance, exact match boost, đánh giá theo tác vụ |
| **Thông tin cập nhật nhưng search vẫn cũ** | Chậm đồng bộ giữa catalog và search index | Theo dõi last indexed, retry, kiểm tra pipeline |
| **Kết quả đúng nhưng không thể dùng** | Tài liệu/repo bị hỏng hoặc người dùng không có quyền | Link check, owner feedback, thông báo đường yêu cầu quyền |

### 12.1. Quy trình chẩn đoán “Không tìm thấy service”

Một đường điều tra hợp lý:

~~~mermaid
flowchart TD
    A["Người dùng không tìm thấy service"] --> B{"Có canonical ref/URL?"}
    B -->|Có| C["Mở trực tiếp entity"]
    B -->|Không| D["Tra nguồn SCM/inventory đã được phép"]
    C --> E{"Entity tồn tại và truy cập được?"}
    E -->|Không| F["Kiểm tra ingestion, định danh và quyền"]
    E -->|Có| G["Kiểm tra index, alias, tokenization, query"]
    D --> F
    F --> H["Sửa dữ liệu ở nguồn chuẩn / sync lại"]
    G --> I["Điều chỉnh metadata hoặc search config"]
    H --> J["Xác minh kết quả đã tìm được"]
    I --> J
~~~

Đây là luồng hướng dẫn hỗ trợ kỹ thuật, không phải lý do bỏ qua kiểm soát truy cập: việc tra inventory chỉ được thực hiện với người/công cụ có quyền.

### 12.2. Metadata cần người chịu trách nhiệm

Search index có thể xây lại, nhưng metadata sai phải sửa tại **nguồn có thẩm quyền**. Ví dụ:

- Description và functional tags: service owner sửa descriptor qua PR.
- Group owner: cập nhật theo directory và quy trình nhận trách nhiệm.
- Deployment environment: integration sửa mapping từ CI/CD, GitOps hoặc inventory.
- Synonym nghiệp vụ: platform team và owner sản phẩm cùng rà soát dữ liệu truy vấn.

Developer nên có thao tác “Báo kết quả không đúng” hoặc “Đề xuất sửa metadata”, tạo phản hồi có canonical ref để người phụ trách xử lý.

## 13. Đo chất lượng search như một sản phẩm nội bộ

Vì IDP là sản phẩm cho developer, chỉ số phải phản ánh **khả năng hoàn thành công việc** và **độ tin cậy của dữ liệu**, không chỉ số lượt truy vấn.

| Chỉ số | Cách đo hoặc định nghĩa | Hỏi điều gì? |
|---|---|---|
| **Task success rate** | Tỷ lệ người dùng tìm đúng entity/API/template và hoàn tất tác vụ trong bài thử hoặc feedback | Search có giúp làm việc không? |
| **Time to find** | Trung vị thời gian từ bắt đầu tìm đến mở đúng entity/owner/docs | Tìm có nhanh hơn không? |
| **Zero-result rate** | Truy vấn hợp lệ không trả kết quả / tổng truy vấn hợp lệ | Thuật ngữ hoặc dữ liệu nào bị thiếu? |
| **Reformulation rate** | Phiên phải sửa query/filter nhiều lần / tổng phiên tìm | Kết quả đầu có phù hợp không? |
| **Top-k relevance** | Tỷ lệ truy vấn benchmark có kết quả đúng trong k vị trí đầu | Ranking có đưa đúng kết quả lên đầu? |
| **Owner/domain coverage** | Entity có owner và system/domain hợp lệ / tổng entity thuộc phạm vi | Có đủ metadata để lọc? |
| **Index freshness** | Tỷ lệ entity index mới hơn ngưỡng phù hợp / tổng entity thuộc phạm vi | Search có phản ánh dữ liệu gốc? |
| **Broken link rate** | Liên kết repo/docs/hành động hỏng / tổng link được kiểm tra | Tìm thấy rồi có dùng được không? |
| **Authorization leakage** | Số vi phạm được phát hiện trong kiểm thử quyền và facets | Quyền có nhất quán không? |
| **Search latency** | P50/P95 thời gian trả query theo loại tải | Trải nghiệm có phản hồi tốt không? |

Không nên diễn giải **zero-result rate** thấp tự động là thành công: search quá rộng có thể trả nhiều kết quả sai. Tương tự, số click cao có thể phản ánh người dùng phải mở nhiều entity để đoán đúng.

### 13.1. Tập kiểm thử relevance có câu trả lời chuẩn

Tạo một bộ câu hỏi do developer, SRE và platform team đóng góp:

| Câu hỏi benchmark | Entity/kết quả mong đợi | Kiểu kiểm tra |
|---|---|---|
| “dịch vụ tạo đơn” | checkout-api | Synonym và description |
| “owner của checkout-api” | checkout-team qua entity | Navigation/owner |
| “API checkout” | checkout-public-api | Kind + graph |
| “dịch vụ production của checkout-team” | Tập component đúng | Filters AND |
| “ai tiêu thụ checkout-public-api” | Tập consumer đã khai báo | Relation traversal |
| “template tạo worker có message queue” | Template phù hợp và được hỗ trợ | Tìm khả năng self-service |

Chạy bộ này sau thay đổi taxonomy, synonyms, indexer hoặc ranking. Với tên và dữ liệu demo, kết quả là mục tiêu kiểm thử giả định; trong doanh nghiệp phải lấy câu trả lời từ các nguồn có owner xác nhận.

### 13.2. Ví dụ đo lường

Giả sử trong một đợt thử nghiệm có **60 tác vụ tìm service được giao cho developer**, **51 tác vụ hoàn thành đúng theo tiêu chí đã thống nhất**. Task success rate là:

~~~text
51 / 60 × 100% = 85%
~~~

Nếu thời gian tìm tăng hoặc tỷ lệ click vào kết quả sai cao, cần xem lại mô tả, alias, bộ lọc và cách xếp hạng chứ không chỉ tăng lượng dữ liệu được index.

Phải phân biệt người dùng mới với người đã quen hệ thống, loại tác vụ và mức độ phức tạp. So sánh trước/sau chỉ có ý nghĩa khi quy trình đo và tập tác vụ đủ tương đồng.

## 14. Lộ trình triển khai khả năng tìm kiếm cho platform team

Một phương án triển khai theo nhu cầu thực tế:

1. **Nghiên cứu các tác vụ quan trọng:** phỏng vấn developer mới, service owner, SRE và người vận hành nền tảng để biết họ đang tìm gì, thất bại ở bước nào.
2. **Chốt mô hình thực thể và metadata tối thiểu:** kind, ID, title, description, owner, system, type, lifecycle, tags, docs/repo links; phân biệt trường khai báo và runtime.
3. **Chuẩn hóa taxonomy:** kiểm soát owner/group ref, lifecycle, type, system/domain; thống nhất từ khóa nghiệp vụ và quy trình alias.
4. **Tạo search index cơ bản:** tìm theo ID/name/title/description/tags; filter kind/owner/system/lifecycle; kiểm tra ingestion và quyền truy cập.
5. **Thiết kế giao diện theo task:** kết quả có mô tả, owner, link hành động; facet phổ biến; empty state và khả năng báo sai.
6. **Tích hợp quan hệ và ngữ cảnh:** tìm API provider/consumer, dependency; mở sẵn ngữ cảnh system hoặc owner; phân biệt service và template.
7. **Bổ sung synonyms và relevance tuning:** dựa trên bộ benchmark, truy vấn thực và phản hồi; không chỉ dựa vào giả định tên kỹ thuật.
8. **Đưa vào golden path:** service tạo từ template có metadata tìm kiếm tốt, được ingest/index và có URL catalog ngay khi hoàn tất.
9. **Vận hành và cải tiến:** theo dõi stale index, unresolved refs, zero-result, task success, latency và lỗi phân quyền; phân công owner xử lý.

Tránh triển khai hàng chục facet trong khi dữ liệu vẫn thiếu owner hoặc description. Trước tiên hãy tạo một hành trình hoàn chỉnh: **gõ mục đích → nhận diện đúng service → mở được owner/repo/docs → hoàn thành công việc**.

## 15. Bài tập thực hành: thiết kế search cho một IDP

**Bối cảnh:** Tổ chức có 180 Component, 25 API, 40 Resource, 12 System và 30 template self-service. Các nhóm dùng cả tiếng Anh và tiếng Việt. Một số service có tên `order-svc`, `checkout-api`, `cart-worker` và `payment-gateway`; 20 Component chưa có owner hợp lệ; một số service production chỉ có dashboard mà thiếu runbook. Platform team muốn phục vụ ba nhiệm vụ ưu tiên:

- Developer mới tìm thành phần tạo đơn hàng.
- SRE tìm các service production thuộc nhóm phụ trách có runbook đầy đủ.
- Developer API tìm consumer của hợp đồng `checkout-public-api` trước khi thay đổi phiên bản.

**Yêu cầu:**

1. Đề xuất các trường index full-text và tối thiểu năm facets, nói rõ nguồn dữ liệu chuẩn cho từng field.
2. Xây bộ alias/synonym nhỏ cho “đặt hàng”, “giỏ hàng”, “thanh toán”; chỉ ra một nguy cơ mở rộng quá mức.
3. Viết điều kiện filter cho “Component production của checkout-team”, có thể bổ sung runbook availability.
4. Giải thích cách truy vấn consumer của `checkout-public-api` qua graph khác với full-text query.
5. Nêu cách tính facet count và query result khi người dùng không có quyền xem một số Component.
6. Thiết kế empty state khi người dùng tìm “order” nhưng không có kết quả: phân biệt do query, filter, ingestion, hay quyền.
7. Chọn ba chỉ số đánh giá tác động của thay đổi, trong đó ít nhất một chỉ số phản ánh hoàn thành tác vụ.

**Gợi ý lời giải:**

- Index tên, title, mô tả, tags, alias có kiểm soát, tên system/API liên quan nếu có quy tắc ánh xạ; lọc theo kind, owner, system, lifecycle, type và metadata quality. Runtime health chỉ là facet nếu integration có timestamp và quyền phù hợp.
- Ánh xạ “đặt hàng” ↔ order/checkout; “giỏ hàng” ↔ cart; “thanh toán” ↔ payment sau khi xác minh ý nghĩa nghiệp vụ. Không gộp payment với billing nếu hai khả năng khác nhau.
- Điều kiện: `kind=Component AND lifecycle=production AND owner=group:default/checkout-team`, cộng `hasRunbook=true` khi cần. “Has runbook” chỉ chứng minh có liên kết đã kiểm tra, không chứng minh runbook hữu ích.
- API consumer dùng quan hệ `consumesApi` hướng tới API ref; trả các Component consumer có owner và trạng thái xác minh. Full-text chỉ tìm văn bản có chuỗi liên quan, không đảm bảo quan hệ.
- ACL phải áp vào kết quả, facet counts, suggestions và graph traversal. Empty state cần tách các nguồn lỗi mà không làm lộ entity bị ẩn.
- Đo task success, time-to-find, top-k relevance hoặc zero-result rate kết hợp benchmark; theo dõi độ mới index và owner coverage để tìm nguyên nhân gốc.

## 16. Câu hỏi tự kiểm tra

1. Search khác browse và filter ở điểm nào? Vì sao một IDP cần cả ba?
2. Vì sao giá trị `lifecycle=production` không thể tự thay thế filter “có deployment production đang Healthy”?
3. Khi nào nên dùng controlled vocabulary, khi nào nên dùng tag tự do?
4. Kết quả tìm theo từ khóa “đặt hàng” có thể khớp `checkout-api` bằng những trường hoặc cơ chế nào?
5. Vì sao filter chọn hai owner và một lifecycle thường dùng OR trong owner nhưng AND giữa owner và lifecycle?
6. Tại sao canonical ID nên ổn định khi repo đổi tên và vẫn được dùng để điều hướng từ kết quả?
7. Facet counts có thể làm lộ thông tin gì nếu không áp quyền truy cập?
8. Khi đã commit catalog descriptor nhưng search chưa thấy service, cần phân biệt những công đoạn nào?
9. Vì sao “nhiều click” hoặc “ít truy vấn không có kết quả” chưa chứng minh search tốt?
10. Cần thêm metadata và nguồn nào để lọc theo API consumer hoặc runtime deployment thay vì chỉ tìm toàn văn?
11. Đối với service ít người biết nhưng đúng chức năng, cơ chế ranking nào giúp tránh bị che khuất bởi popularity?
12. Nếu developer tìm thấy đúng service nhưng runbook không truy cập được, lỗi nằm ở tầng nào và ai nên sửa?

## Kết luận

Tìm kiếm trong software catalog là một **trải nghiệm hoàn thành công việc**: cần dữ liệu có ngữ nghĩa, phân loại nhất quán, bộ lọc dễ hiểu, xếp hạng có thể giải thích và đường dẫn tới người hoặc công cụ phù hợp. Search giúp tìm ứng viên; taxonomy và facets giúp thu hẹp; đồ thị quan hệ giúp trả lời ai cung cấp, tiêu thụ hoặc phụ thuộc vào điều gì.

Trong **Internal Developer Platform**, các năng lực này kết nối **service catalog, template, self-service API, guardrail và vận hành nền tảng**. Đội platform phải coi khả năng tìm kiếm như một sản phẩm nội bộ có owner, telemetry, chính sách phân quyền và vòng cải thiện dựa trên tác vụ thực; nhờ đó developer tìm được đúng thành phần và tiếp tục công việc với ít trở ngại hơn.
