# Thiết kế khả năng tìm kiếm, khám phá và yêu cầu quyền truy cập

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tìm kiếm tài sản dữ liệu** (search), **khám phá và đánh giá khả năng sử dụng dữ liệu** (discovery), và **yêu cầu quyền truy cập** (access request).
2. Thiết kế mô hình metadata, chỉ mục tìm kiếm, trang chi tiết tài sản và các đường đồng bộ metadata cho kho dữ liệu/lakehouse.
3. Thiết kế luồng phê duyệt, cấp quyền, hết hạn và thu hồi quyền dựa trên danh tính, phân loại dữ liệu và nguyên tắc quyền tối thiểu.
4. Xác định các ranh giới bảo mật, chỉ số vận hành và tình huống kiểm thử trước khi đưa data catalog vào sử dụng.

Trong **Data Engineering**, dữ liệu thường đi qua nhiều lớp từ hệ thống nguồn, các pipeline thu thập theo lô hoặc thời gian thực, bước biến đổi bằng Spark/dbt, đến bảng phục vụ phân tích. Catalog đóng vai trò lớp điều hướng và quản trị xuyên suốt các thành phần đó. Người dùng cần biết **dữ liệu nào tồn tại, có phù hợp với mục đích của mình không, và làm thế nào để sử dụng hợp lệ**; đồng thời đội vận hành phải kiểm soát chất lượng, lineage, chính sách và vòng đời quyền truy cập.

## 1. Bài toán: tìm thấy bảng chưa có nghĩa là dùng được bảng

Giả sử một doanh nghiệp bán lẻ vận hành lakehouse với ba tài sản:

| Tài sản | Lớp | Ý nghĩa | Mức phân loại |
| --- | --- | --- | --- |
| **lakehouse.prod.bronze.payment_events** | Bronze | Sự kiện thanh toán từ ứng dụng, chưa chuẩn hóa hoàn toàn | Restricted |
| **lakehouse.prod.silver.payments** | Silver | Giao dịch đã chuẩn hóa và kiểm tra trùng | Confidential |
| **lakehouse.prod.gold.sales_daily** | Gold | Doanh thu thuần theo ngày, phục vụ báo cáo đã thống nhất | Internal |

Một nhà phân tích hỏi: *“Bảng doanh thu theo ngày nào là bảng chính thức, số liệu mới nhất đến đâu và tôi có thể truy vấn hay chưa?”* Trả về danh sách tên bảng chỉ đáp ứng một phần nhỏ. Cần thêm định nghĩa chỉ tiêu, chủ sở hữu, thời điểm cập nhật, kiểm thử chất lượng, nguồn gốc biến đổi, tình trạng chứng nhận và cách yêu cầu quyền.

Ba năng lực cần được thiết kế cùng nhau nhưng có trách nhiệm khác nhau:

| Năng lực | Câu hỏi người dùng | Đầu ra mong đợi |
| --- | --- | --- |
| **Search** | “Tài sản nào liên quan đến doanh thu?” | Danh sách kết quả có xếp hạng, bộ lọc và thông tin tóm tắt được phép xem |
| **Discovery** | “Tài sản này có đúng và đáng tin để phân tích không?” | Trang mô tả, schema, glossary, lineage, chất lượng, độ mới và người chịu trách nhiệm |
| **Access request** | “Tôi cần quyền nào, ai duyệt và khi nào được truy cập?” | Yêu cầu có mục đích, phạm vi, thời hạn, trạng thái và quyền được thực thi/audit |

**Phân biệt ba mức quyền:** được biết một tài sản tồn tại, được xem metadata chi tiết hoặc bản xem trước, và được truy vấn dữ liệu thực là những quyền khác nhau. Không được suy ra quyền đọc dữ liệu chỉ từ việc tìm thấy tài sản trong catalog.

## 2. Thiết kế metadata làm nền tảng

Search và discovery chỉ tốt nếu metadata đủ giàu, nhất quán và cập nhật. Mỗi tài sản cần một định danh ổn định (**assetId**) và tên đầy đủ (**qualifiedName**) để tránh nhầm những bảng trùng tên giữa môi trường hoặc hệ thống. Đổi tên bảng nên cập nhật liên kết tới định danh thay vì làm mất lineage, lịch sử yêu cầu quyền và người sở hữu.

### 2.1. Các nhóm thuộc tính cần có

| Nhóm | Trường tiêu biểu | Vai trò |
| --- | --- | --- |
| Định danh | assetId, qualifiedName, assetType, environment, platform | Trả về đúng đối tượng và lọc theo hệ thống |
| Ngữ nghĩa nghiệp vụ | displayName, description, businessDomain, glossaryTerms, synonyms | Hiểu “doanh thu thuần” là gì, tìm bằng thuật ngữ nghiệp vụ |
| Trách nhiệm | owner, steward, contact, lifecycleStatus | Biết ai có quyền xác nhận và hỗ trợ |
| Cấu trúc kỹ thuật | schema, columnTypes, partitioning, tableFormat, storageLocationRef | Đánh giá khả năng sử dụng mà không cần đọc dữ liệu thô |
| Tín hiệu tin cậy | certification, qualityChecks, freshness, SLA/SLO, usageGuidance | Chọn bảng chuẩn, đánh giá độ mới và hạn chế |
| Ngữ cảnh dòng dữ liệu | upstream, downstream, transformationJob, lineageUpdatedAt | Hiểu nguồn gốc và tác động thay đổi |
| Quản trị | classification, columnSensitivity, policyRef, retentionClass, visibilityRule | Xác định metadata được phép hiển thị và cơ chế cấp quyền |
| Vận hành | lastDiscoveredAt, lastUpdatedAt, sourceSystem, syncStatus | Biết metadata có thể đã lỗi thời không |

**Owner** thường chịu trách nhiệm giá trị và quyết định cho phép sử dụng dữ liệu; **steward** duy trì định nghĩa, phân loại, chất lượng và tài liệu. Hai vai trò có thể do cùng người kiêm nhiệm ở quy mô nhỏ, nhưng catalog vẫn nên lưu rõ trách nhiệm.

Ví dụ một bản ghi catalog rút gọn; đây là **metadata minh họa**, không phải cấu hình của một công cụ cụ thể:

~~~yaml
assetId: ds_00042
qualifiedName: lakehouse.prod.gold.sales_daily
displayName: Doanh thu thuần theo ngày
assetType: table
environment: prod
businessDomain: sales
description: >
  Tổng số tiền thanh toán thành công trừ tiền hoàn trả,
  theo ngày kinh doanh tại múi giờ Asia/Ho_Chi_Minh, đơn vị VND.
glossaryTerms:
  - doanh_thu_thuan
synonyms:
  - doanh thu ngày
  - daily net sales
owner: sales-data-owner
steward: sales-data-steward
classification: internal
certification: certified
schema:
  - name: business_date
    type: date
  - name: store_id
    type: string
  - name: net_revenue_vnd
    type: decimal(20,2)
freshness:
  expectedInterval: daily
  lastSuccessfulUpdate: "2026-12-15T02:30:00+07:00"
quality:
  lastStatus: passed
  checks:
    - not_null_business_date
    - unique_business_date_store_id
lineage:
  upstream:
    - lakehouse.prod.silver.payments
    - lakehouse.prod.silver.refunds
policyRef: policy/sales-daily-reader
metadataVisibility: authenticated_internal_users
~~~

Thời điểm cập nhật trong ví dụ chỉ là dữ kiện giả lập. Khi thiết kế thực tế, phân biệt **thời điểm dữ liệu mới nhất trong bảng** với **thời điểm pipeline chạy thành công**; một job thành công nhưng chỉ xử lý dữ liệu cũ không bảo đảm bảng còn đủ mới.

### 2.2. Glossary và các quan hệ khám phá

- **Business glossary** định nghĩa thuật ngữ như “doanh thu thuần”, công thức tính, thời điểm ghi nhận và đơn vị; liên kết thuật ngữ này với cột, bảng, dashboard và sản phẩm dữ liệu.
- **Taxonomy/tag** phân nhóm theo miền dữ liệu, sản phẩm, mức nhạy cảm và trạng thái (draft, certified, deprecated). Quy trình gắn nhãn phải có người chịu trách nhiệm.
- **Lineage** nối nguồn → job Spark/dbt → bảng → báo cáo; với quan hệ quan trọng có thể lưu đến mức cột nếu công cụ hỗ trợ.
- **Related assets** gợi ý bảng cùng miền, bảng thay thế đã chứng nhận, tài sản upstream/downstream, hoặc bản phù hợp cho một nhóm người dùng.

Một bảng Gold có tên dễ hiểu nhưng không có owner, quality hay lineage vẫn là kết quả khám phá có độ tin cậy thấp. Giao diện nên nêu rõ trường nào **chưa biết**, thay vì mặc định tất cả đều đạt yêu cầu.

## 3. Kiến trúc tổng thể cho lakehouse và DataOps

~~~mermaid
flowchart TB
    subgraph Sources["Nguồn metadata"]
        L["Lakehouse / Spark / SQL"]
        D["dbt manifest + kết quả chạy"]
        O["Orchestrator và kiểm tra chất lượng"]
        I["IAM / nhóm / chính sách"]
    end
    L --> C["Collectors và sự kiện thay đổi"]
    D --> C
    O --> C
    I --> C
    C --> N["Chuẩn hóa, đối soát, phân loại"]
    N --> M["Metadata store + lineage graph"]
    N --> X["Search index"]
    M --> A["Catalog API / Policy enforcement"]
    X --> A
    A --> U["Portal / API / CLI"]
    U --> R["Access request service"]
    R --> P["Policy decision + approval"]
    P --> E["Cấp quyền vào query engine / storage"]
    E --> Q["Kiểm tra hiệu lực và audit"]
    Q --> M
~~~

Luồng có hai mặt phẳng:

1. **Metadata plane:** đọc metadata từ lakehouse, Spark, dbt, scheduler và hệ thống kiểm thử; chuẩn hóa identity, glossary, chất lượng, lineage; lưu trong metadata store/graph; tạo chỉ mục tìm kiếm và phục vụ trang khám phá.
2. **Access/control plane:** xác thực người dùng, đánh giá policy, xử lý yêu cầu, phê duyệt, tạo entitlement trong hệ thống dữ liệu thực, xác minh quyền, thu hồi đúng hạn và ghi sự kiện audit.

Catalog **không thay thế cơ chế kiểm soát truy cập của query engine, warehouse hay object storage**. Quyền được duyệt trên giao diện phải được thực thi ở nơi người dùng thực sự truy vấn hoặc tải dữ liệu. Nếu một đường truy cập trực tiếp vào object storage vẫn bỏ qua chính sách, quy trình catalog chưa đạt yêu cầu bảo mật.

### 3.1. Nguồn và cách đồng bộ metadata

| Thành phần | Metadata thu thập | Cách cập nhật |
| --- | --- | --- |
| Spark / Lakehouse / metastore | Database, bảng, cột, loại dữ liệu, partition, owner kỹ thuật | Sự kiện schema change khi có; quét định kỳ để đối soát |
| dbt | Model, mô tả, tests, nguồn, phụ thuộc giữa model, phiên bản build | Nạp artifact từ mỗi lần build/deploy có kiểm soát |
| Orchestrator | Job, lịch chạy, trạng thái, thời điểm hoàn tất, phụ thuộc tác vụ | Sự kiện chạy và cập nhật theo chu kỳ |
| Data quality | Kết quả test, ngưỡng, thời điểm kiểm tra, mức độ nghiêm trọng | Sau mỗi lần kiểm thử; hiển thị cả trạng thái chưa có kết quả |
| IAM và policy store | Nhóm, vai trò, phân loại, chính sách đã áp dụng | Đồng bộ có giới hạn quyền; tránh đưa bí mật/credential vào catalog |

Collectors phải hỗ trợ **upsert theo assetId**, xử lý sự kiện trùng và đến sai thứ tự; theo dõi phiên bản, nguồn dữ liệu và thời điểm cập nhật của từng thuộc tính. Khi nguồn đổi tên hoặc xóa bảng, đánh dấu **deprecated/tombstoned** rồi cập nhật chỉ mục, lineage và liên kết liên quan. Quét đối soát định kỳ giúp phát hiện sự kiện bị mất.

Nếu nhiều nguồn cùng cung cấp một thuộc tính, thiết lập quy tắc ưu tiên: ví dụ schema đến từ metastore; mô tả nghiệp vụ do steward xác nhận; kết quả test đến từ hệ thống chất lượng. Không để đồng bộ tự động ghi đè âm thầm mô tả đã được người phụ trách biên tập.

## 4. Thiết kế tìm kiếm: đúng, nhanh và được phép nhìn thấy

### 4.1. Chỉ mục và cách truy vấn

Mỗi tài sản tạo một tài liệu tìm kiếm chứa các trường cần thiết: tên đầy đủ, tên hiển thị, mô tả, từ đồng nghĩa, glossary, miền nghiệp vụ, schema được phép công khai, owner, trạng thái chứng nhận, freshness và tags. Có thể dùng công cụ tìm kiếm văn bản với **inverted index/BM25**; tìm kiếm ngữ nghĩa bằng vector là phần mở rộng khi bộ dữ liệu và nhu cầu chứng minh hiệu quả.

Các khả năng tối thiểu:

- **Full-text và fuzzy search:** tìm “doanh thu ngày”, “daily sales” hoặc tên bảng gần đúng, có kiểm soát lỗi chính tả và từ đồng nghĩa.
- **Faceted filters:** domain, platform, môi trường, loại tài sản, phân loại, certification, owner và độ mới.
- **Ranking:** ưu tiên mức khớp với thuật ngữ, mô tả và tên; có thể cộng tín hiệu chứng nhận, độ mới, chất lượng và mức độ tin dùng. Phải giải thích được lý do bảng đứng đầu.
- **Autocomplete và gợi ý:** cung cấp thuật ngữ từ glossary/tên đã được phép xem; thông báo khi không có kết quả và gợi ý từ khóa rộng hơn.
- **Phân trang và sắp xếp ổn định:** tránh kết quả thay đổi bất ngờ giữa các trang; xử lý bảng bị xóa/đổi tên khi chỉ mục đang cập nhật.

Ví dụ người dùng tìm “doanh thu theo ngày”, lọc miền **sales** và môi trường **prod**. Hệ thống có thể ưu tiên **gold.sales_daily** (đã chứng nhận) so với bảng sự kiện thanh toán Bronze. Giao diện vẫn phải hiển thị lý do phù hợp, độ mới của dữ liệu và các hạn chế sử dụng, không biến điểm ranking thành tuyên bố “bảng này luôn chính xác”.

### 4.2. Bảo mật ngay trong tìm kiếm

**Xác thực danh tính và lọc visibility phải được áp dụng ở phía máy chủ, trước khi trả kết quả, tổng số kết quả, facet counts hoặc gợi ý autocomplete.** Bộ lọc mà client gửi chỉ thể hiện nhu cầu tìm kiếm, không thể thay thế quyền do hệ thống kiểm tra.

Ví dụ một số tài sản có thể công khai tên và mô tả cho toàn nhân viên nhưng chỉ nhóm được phép mới xem schema chi tiết; các tài sản khác cần ẩn cả sự tồn tại. Tương ứng:

| Hoạt động | Chính sách kiểm soát cần xét |
| --- | --- |
| Hiển thị trong danh sách kết quả | Quyền nhìn thấy metadata của tài sản |
| Xem trang schema, sample, thống kê cột | Quyền riêng cho metadata chi tiết hoặc data preview |
| Xem tên cột nhạy cảm, ví dụ dữ liệu cá nhân | Phân loại ở mức cột và quy tắc ẩn/masking metadata |
| Truy vấn hoặc xuất dữ liệu | Entitlement do hệ thống dữ liệu thực thi, có thể kèm row filter và column mask |

Tránh rò rỉ qua **số lượng kết quả, thông báo lỗi, đoạn trích mô tả, từ khóa gợi ý, dữ liệu cache, endpoint API hoặc nhật ký tìm kiếm**. Với metadata nhạy cảm, kiểm soát nội dung được index ngay từ khi chuẩn hóa và kiểm soát thêm lúc trả kết quả. Nhật ký chỉ ghi mức thông tin tối thiểu phục vụ vận hành/audit.

### 4.3. Độ mới của chỉ mục

Search index là bản sao phục vụ truy vấn, không phải nguồn sự thật duy nhất. Thiết kế cơ chế **event-driven cập nhật nhanh + reconciliation định kỳ**, có hàng đợi lỗi/dead-letter, retry và cảnh báo khi độ trễ tăng. Người dùng nên thấy “metadata cập nhật lần cuối” và cảnh báo khi metadata quá hạn; không hiển thị nhãn Certified nếu trạng thái chứng nhận đã bị thu hồi ở nguồn chính sách mà chỉ mục chưa đồng bộ.

## 5. Thiết kế trải nghiệm khám phá dữ liệu

Trang chi tiết tài sản nên giúp người dùng trả lời theo thứ tự:

1. **Đây là dữ liệu gì?** Tên nghiệp vụ, mô tả, glossary, ví dụ trường hợp sử dụng và hạn chế về ý nghĩa.
2. **Có đáng tin không?** Owner/steward, chứng nhận, test gần nhất, tần suất cập nhật, độ trễ dữ liệu và cảnh báo bất thường.
3. **Dữ liệu đến từ đâu và được dùng ở đâu?** Lineage upstream/downstream, job Spark/dbt liên quan, bảng hoặc dashboard phụ thuộc.
4. **Tôi sẽ dùng thế nào?** Schema được phép xem, đơn vị đo, timezone, độ hạt, partition, khóa kết hợp, mẫu truy vấn tài liệu hóa nếu chính sách cho phép.
5. **Tôi có quyền không?** Trạng thái quyền hiện tại và nút **Yêu cầu truy cập** khi được phép, kèm phạm vi và người xử lý.

Ví dụ, với **gold.sales_daily**, phần diễn giải cần nói rõ một hàng tương ứng **một ngày kinh doanh và một cửa hàng**, số tiền tính bằng **VND**, ngày theo **Asia/Ho_Chi_Minh** và công thức doanh thu thuần. Nếu người dùng cần số tiền trước hoàn trả, catalog phải chỉ ra đây là chỉ tiêu khác, thay vì chỉ hiển thị một bảng có tên gần giống.

Chỉ hiện **data preview** khi người dùng có quyền thích hợp. Một mẫu 10 dòng vẫn là dữ liệu thật và có thể chứa thông tin cá nhân; lấy mẫu, giới hạn số dòng, mask cột và ghi audit cần được thực thi ở query engine. Không lưu preview nhạy cảm trực tiếp vào chỉ mục search hoặc cache công khai.

Các thông tin “không có owner”, “lineage chưa thu thập”, “quality check thất bại” phải hiện thành trạng thái rõ ràng để người dùng tự đánh giá; không tự điền thông tin suy đoán.

## 6. Thiết kế quy trình yêu cầu quyền truy cập

### 6.1. Các đầu vào bắt buộc

Một yêu cầu quyền tối thiểu cần lưu:

| Trường | Ý nghĩa |
| --- | --- |
| requester / principal | Danh tính đã xác thực qua SSO/IAM; hỗ trợ cá nhân hoặc service account theo chính sách |
| assetId | Định danh chính xác tài sản và phiên bản/môi trường liên quan |
| accessScope | Hành động và phạm vi: SELECT, bảng/cột, hàng được phép, workspace hoặc project |
| purpose | Mục đích nghiệp vụ, mã công việc/ticket nếu tổ chức yêu cầu |
| requestedUntil | Ngày hết hạn; mặc định hữu hạn, không cấp vô thời hạn nếu không có ngoại lệ |
| classification / policyRef | Lấy từ metadata đáng tin ở server, không tin dữ liệu tự khai của client |
| approvalChain | Owner/steward và bộ phận bổ sung tùy mức nhạy cảm |
| status / auditTrail | Trạng thái, thời điểm, người quyết định, lý do, lỗi cấp quyền và lịch sử thu hồi |

Ví dụ payload gửi vào API; danh tính và chính sách cuối cùng vẫn phải được xác minh phía server:

~~~json
{
  "assetId": "ds_00042",
  "accessScope": {
    "action": "SELECT",
    "columns": ["business_date", "store_id", "net_revenue_vnd"]
  },
  "purpose": "Xây dựng báo cáo doanh thu cửa hàng theo ngày",
  "requestedUntil": "2027-01-15",
  "project": "sales-reporting"
}
~~~

### 6.2. Máy trạng thái yêu cầu

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> POLICY_CHECK
    POLICY_CHECK --> AWAITING_APPROVAL: Cần phê duyệt
    POLICY_CHECK --> APPROVED: Đạt quy tắc tự duyệt
    POLICY_CHECK --> REJECTED: Không đủ điều kiện
    AWAITING_APPROVAL --> APPROVED
    AWAITING_APPROVAL --> REJECTED
    APPROVED --> PROVISIONING
    PROVISIONING --> ACTIVE: Xác minh quyền thành công
    PROVISIONING --> PROVISION_FAILED: Cấp quyền lỗi
    PROVISION_FAILED --> PROVISIONING: Retry an toàn
    ACTIVE --> EXPIRED: Đến hạn
    ACTIVE --> REVOKED: Thu hồi thủ công/chính sách
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

**APPROVED không đồng nghĩa ACTIVE.** Người dùng chỉ được thông báo đã truy cập được sau khi bước cấp quyền ở hệ thống đích thành công và được xác minh. Mọi lần chuyển trạng thái cần có timestamp, actor và kết quả kiểm tra; trạng thái cuối không được biến mất sau retry.

Quy trình đề xuất:

1. **Xác thực và định danh:** lấy principal từ SSO/OIDC, nhóm và thuộc tính tổ chức từ IAM. Kiểm tra requester đang hoạt động và có thể yêu cầu loại quyền đó.
2. **Đánh giá chính sách:** xác định asset, classification, scope tối đa, thời hạn, mục đích hợp lệ; giới hạn quyền theo nguyên tắc **least privilege**.
3. **Chọn tuyến phê duyệt:** ví dụ bảng Internal có thể tự duyệt cho nhóm được chỉ định; bảng Confidential cần owner phê duyệt; bảng Restricted có thể yêu cầu thêm security/privacy review. Đây là **ví dụ chính sách**, không phải quy tắc chung cho mọi tổ chức.
4. **Ghi quyết định:** lưu ai duyệt/từ chối, khi nào, lý do và policy version; người phê duyệt không được tự ý mở rộng scope đã yêu cầu.
5. **Provision và xác minh:** tạo quyền trong IAM/group, query engine hoặc công cụ quản trị chính sách; thực hiện kiểm tra hiệu lực với principal và phạm vi tương ứng. Tránh cấp quyền trực tiếp vào storage nếu việc đó làm bỏ qua masking/row filter.
6. **Theo dõi và thu hồi:** gửi thông báo, theo dõi thời hạn, thu hồi khi hết hạn/người dùng rời nhóm/đổi vị trí/asset đổi classification; đối soát entitlement thực tế với danh sách quyền được duyệt.

Quyết định truy cập nên kết hợp **RBAC** (vai trò/nhóm) với **ABAC** (thuộc tính người dùng, tài sản, hành động, môi trường, thời hạn, mục đích). Có thể dùng **policy as code** để version hóa và kiểm thử, nhưng policy engine chỉ quyết định **allow/deny**; hệ thống đích vẫn phải thực thi quyết định đó.

Ví dụ logic chính sách ở mức ý tưởng:

~~~text
canRequest(principal, asset, scope, context):
  yêu cầu principal đã xác thực và đang hoạt động
  yêu cầu asset tồn tại, không bị vô hiệu hóa
  yêu cầu scope nằm trong tập quyền có thể yêu cầu
  yêu cầu thời hạn và mục đích hợp lệ
  chọn luồng tự duyệt hoặc phê duyệt theo classification

canRead(principal, asset, action, runtimeContext):
  xác minh entitlement ACTIVE, chưa hết hạn, chưa thu hồi
  xác minh action và phạm vi cột/hàng của entitlement
  áp dụng row filter/column mask tại query engine
  ghi audit theo chính sách
~~~

**Chống cấp quyền thừa:** mọi thay đổi scope, cấp gia hạn hoặc chuyển sang bảng nhạy cảm hơn cần kiểm tra chính sách và có thể yêu cầu duyệt lại. Bản ghi yêu cầu phải có idempotency key để retry không tạo quyền trùng; provisioning/revocation nên có retry giới hạn, cảnh báo và bước đối soát. Khi provisioning thất bại, không hiển thị trạng thái ACTIVE hoặc cấp quyền rộng tạm thời.

### 6.3. API tham khảo

| API | Tác vụ | Điều kiện bảo mật |
| --- | --- | --- |
| GET /v1/catalog/assets | Search, filter, pagination | Lọc metadata visibility trước khi trả kết quả/facets |
| GET /v1/catalog/assets/{assetId} | Xem discovery detail | Phân quyền từng loại metadata, ẩn trường nhạy cảm |
| POST /v1/access-requests | Gửi yêu cầu | Principal lấy từ token; scope/policy xác minh tại server |
| GET /v1/access-requests/{requestId} | Xem tiến độ | Chỉ requester hoặc người có vai trò quản trị/phê duyệt phù hợp |
| POST /v1/access-requests/{requestId}/decisions | Phê duyệt/từ chối | Kiểm tra approver, quyền, policy version, chống duyệt trùng |
| POST /v1/access-requests/{requestId}/revoke | Thu hồi | Kiểm tra quyền thu hồi; thực thi ở hệ thống đích và audit |

Các API cần authentication, authorization, rate limiting, phân trang, kiểm soát logging và mã lỗi rõ ràng. API trả trạng thái yêu cầu có thể hỗ trợ polling hoặc sự kiện thông báo, nhưng trạng thái trong request service phải được đồng bộ với tình trạng entitlement thực tế.

## 7. Ví dụ xuyên suốt: nhà phân tích cần báo cáo doanh thu

**Giả định tình huống:** nhóm **sales-analytics** cần đọc dữ liệu Gold trong 30 ngày để làm dashboard. Bảng **gold.sales_daily** được chứng nhận, phân loại Internal; bảng **silver.payments** là Confidential và chứa thêm các trường không cần thiết cho dashboard.

**Bước 1 — Tìm kiếm.** Người dùng nhập “doanh thu ngày”. Search lọc các tài sản mà họ được phép nhìn thấy và trả về **gold.sales_daily** ở thứ hạng cao nhờ tên/thuật ngữ phù hợp, dữ liệu đã chứng nhận và metadata chất lượng.

**Bước 2 — Khám phá.** Người dùng xác nhận định nghĩa doanh thu thuần, granularity ngày × cửa hàng, dữ liệu mới nhất, kết quả quality checks và lineage từ **silver.payments** cùng **silver.refunds**. Họ quyết định cần đúng ba cột trong ví dụ JSON thay vì quyền đọc toàn bộ bảng Silver.

**Bước 3 — Yêu cầu.** Người dùng gửi yêu cầu **SELECT** trên ba cột của **gold.sales_daily**, ghi mục đích báo cáo, dự án và ngày hết hạn. Server kiểm tra danh tính, chính sách phân loại, phạm vi và tuyến phê duyệt. Tùy policy doanh nghiệp, yêu cầu được tự duyệt hoặc gửi owner.

**Bước 4 — Cấp quyền.** Sau khi APPROVED, bộ điều phối cấp entitlement cho principal hoặc nhóm được quản lý; query engine thực thi giới hạn cột và các ràng buộc kèm theo. Hệ thống kiểm tra bằng truy vấn hợp lệ trong phạm vi được cấp và từ chối truy vấn ngoài phạm vi. Chỉ khi đó trạng thái mới thành ACTIVE.

**Bước 5 — Vận hành và thu hồi.** Catalog hiển thị thời hạn và liên hệ hỗ trợ. Đến ngày hết hạn, entitlement bị thu hồi khỏi query engine/IAM, trạng thái đổi thành EXPIRED và có bản ghi audit. Nếu nhóm hoặc classification thay đổi trước hạn, quy tắc thu hồi được xét ngay.

Kết quả mong muốn: nhóm phân tích dùng đúng bảng đã chứng nhận, chủ sở hữu biết ai đang dùng dữ liệu với mục đích gì, và hệ thống có bằng chứng rằng quyền truy cập không vượt quá nhu cầu.

## 8. Chất lượng, quan sát và kiểm thử hệ thống

### 8.1. Chỉ số theo dõi

| Nhóm | Chỉ số | Điều cần phát hiện |
| --- | --- | --- |
| Bao phủ metadata | % tài sản có owner, mô tả, classification, lineage | Vùng dữ liệu không thể khám phá hoặc không ai chịu trách nhiệm |
| Tìm kiếm | Tỷ lệ truy vấn không kết quả, click-through, precision@k trên bộ truy vấn mẫu | Từ đồng nghĩa thiếu, ranking sai hoặc dữ liệu chưa được index |
| Độ mới | Search-index lag, metadata sync success rate, freshness lag của bảng | Người dùng ra quyết định từ thông tin lỗi thời |
| Discovery | % kết quả Certified có quality check mới, thời gian tìm được bảng phù hợp | Tín hiệu tin cậy thiếu hoặc khó hiểu |
| Yêu cầu quyền | Thời gian chờ phê duyệt, thời gian provisioning, tỷ lệ lỗi/retry, yêu cầu tồn đọng | Nghẽn owner hoặc hỏng tích hợp IAM/query engine |
| An toàn và vòng đời | Revocation lag, entitlement drift, quyền hết hạn còn hiệu lực, số lần truy cập bị từ chối | Quyền thừa, sai khác giữa catalog và hệ thống thực |

Ví dụ mục tiêu **để thảo luận thiết kế**, phải điều chỉnh theo tải và mức rủi ro thực tế: 95% truy vấn catalog phản hồi trong 1 giây với tải đã đo; sự kiện metadata quan trọng vào chỉ mục trong 5 phút; mỗi yêu cầu thu hồi có bằng chứng quyền đã mất hiệu lực trong giới hạn vận hành định trước. Không coi các ngưỡng này là SLA mặc định của công cụ.

Để đánh giá ranking, xây bộ truy vấn có đáp án do owner/steward xác nhận, gồm tên kỹ thuật, tiếng Việt, tiếng Anh, từ viết tắt và từ khóa gần nghĩa; đo **precision@k** và tỷ lệ người dùng chọn đúng tài sản. Không tối ưu ranking chỉ theo click vì bảng phổ biến chưa chắc là bảng đúng.

### 8.2. Những tình huống phải kiểm thử

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Người dùng không có quyền nhìn thấy một asset nhạy cảm | Không lộ asset trong kết quả, facet counts, autocomplete và API detail |
| Asset công khai metadata nhưng dữ liệu hạn chế | Có thể đọc mô tả cho phép; không xem sample hoặc SELECT nếu chưa có entitlement |
| dbt đổi lineage hoặc Spark thêm cột | Metadata cập nhật đúng nguồn; index và trang discovery phản ánh thay đổi |
| Data quality check thất bại | Discovery hiện trạng thái lỗi và thời gian kiểm tra; không tiếp tục biểu diễn kết quả cũ là mới |
| Gửi lại cùng yêu cầu do timeout | Idempotency bảo đảm không sinh hai entitlement hoặc hai lượt phê duyệt |
| Owner từ chối hoặc provisioning thất bại | Không có quyền đọc mới; trạng thái và lý do rõ ràng, có audit |
| Entitlement hết hạn hoặc người dùng bị rút khỏi nhóm | Quyền thực tế bị thu hồi, truy vấn mới bị từ chối, ghi nhận độ trễ thu hồi |
| Thay classification từ Internal sang Restricted | Truy cập và visibility được đánh giá lại; quyền không phù hợp bị thu hồi/đưa về chờ xét |
| Dữ liệu bị xóa hay đổi tên | Không để đường dẫn cũ trở thành kết quả hoạt động hợp lệ; lineage và chỉ mục được đồng bộ |

Tổ chức cũng nên kiểm thử cả giao diện web, API/CLI và đường truy vấn trực tiếp tới engine/storage để tìm những đường có thể bỏ qua chính sách.

## 9. Lộ trình triển khai gợi ý

**Giai đoạn 1 — Tạo nền tảng tin cậy.** Kiểm kê tài sản ưu tiên theo domain, xây assetId và glossary, xác nhận owner/steward, chọn hệ thống nguồn của metadata và quy tắc phân loại. Bắt đầu với một nhóm bảng Gold có chủ sở hữu rõ ràng.

**Giai đoạn 2 — Tìm kiếm và khám phá.** Nạp schema, mô tả, lineage, freshness, chất lượng từ Spark/dbt/orchestrator; xây index, filter và trang discovery; đo truy vấn không kết quả và mức bao phủ tài liệu. Áp dụng metadata visibility và kiểm thử rò rỉ trước khi mở rộng người dùng.

**Giai đoạn 3 — Yêu cầu và thực thi quyền.** Tích hợp SSO/IAM, policy engine và query engine; triển khai state machine, phê duyệt, entitlement hữu hạn, audit và thu hồi. Kiểm thử các đường truy cập ngoài portal, failure/retry và reconciliation.

**Giai đoạn 4 — DataOps liên tục.** Tự động cập nhật metadata qua CI/CD dbt, job Spark và kết quả data quality; theo dõi drift, thời gian cấp quyền, search relevance; cải tiến glossary, quy tắc kiểm soát và vòng đời tài sản.

Tránh các lỗi thường gặp: coi catalog là danh sách bảng tĩnh; index tài sản nhạy cảm rồi chỉ ẩn ở giao diện; coi duyệt quyền là cấp quyền xong; cấp SELECT toàn bảng khi chỉ cần vài cột; quên thu hồi khi quyền hết hạn; hoặc không đối soát catalog với hệ thống thực.

## 10. Bài tập thiết kế và tự đối chiếu

**Đề bài.** Một nhóm Data Engineering vận hành các lớp Bronze, Silver, Gold trong lakehouse, dùng Spark cho biến đổi lớn, dbt cho các model SQL, orchestrator cho lịch chạy và hệ thống quality check. Người phân tích được phép xem metadata của **gold.sales_daily** nhưng chưa có quyền SELECT. Một số cột trong **silver.payments** bị phân loại Confidential.

Hãy thiết kế:

1. Năm trường metadata quan trọng nhất để người phân tích xác định **gold.sales_daily** có phù hợp cho báo cáo doanh thu ngày.
2. Ba điều kiện search/discovery phải kiểm soát để không tiết lộ thông tin Confidential.
3. Luồng yêu cầu SELECT trong 30 ngày cho **gold.sales_daily**, nêu rõ điểm nào có thể tự động, điểm nào cần policy/owner, và cách xác nhận quyền đã có hiệu lực.
4. Hai tình huống lỗi cần xử lý khi cấp quyền hoặc thu hồi quyền, kèm trạng thái hệ thống và cách ghi audit.

**Gợi ý tự đối chiếu** (xem sau khi tự làm):

- Metadata nên thể hiện định nghĩa doanh thu và độ hạt, owner, freshness, quality/certification và lineage; có thể nhóm chúng thành năm thuộc tính theo thiết kế của nhóm.
- Tìm kiếm phải kiểm tra visibility trước khi trả kết quả **và cả facet/autocomplete**; trang detail ẩn schema/sample không được phép; API phải thực thi cùng policy với giao diện.
- Quyền cần gắn với principal, đúng asset, phạm vi SELECT cần thiết, mục đích và ngày hết hạn; APPROVED → PROVISIONING → ACTIVE chỉ sau khi query engine xác minh entitlement. Thu hồi được thực thi tại hệ thống dữ liệu.
- Hai lỗi điển hình: provisioning timeout (retry idempotent, trạng thái PROVISION_FAILED hoặc chờ retry, không tuyên bố ACTIVE) và thu hồi chưa hoàn tất (cảnh báo entitlement drift, retry/đối soát, audit kết quả thực tế).

Một thiết kế hoàn chỉnh làm cho **search dẫn tới đúng dữ liệu**, **discovery cung cấp đủ bằng chứng để đánh giá**, và **access request biến quyết định quản trị thành quyền có phạm vi, thời hạn, kiểm chứng và khả năng thu hồi**. Ba năng lực phải sử dụng chung identity, metadata và policy để hoạt động nhất quán trên lakehouse.
