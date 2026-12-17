# Thiết lập ngân sách, phân bổ chi phí và nhãn tài nguyên

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **chi phí hạ tầng**, **chi phí theo workload**, **chi phí trực tiếp**, **chi phí dùng chung**, **chi phí chưa phân bổ** và các đơn vị kinh tế của sản phẩm dữ liệu.
2. Thiết lập ngân sách có owner, phạm vi, kỳ kế toán, cơ sở tính tiền và ngưỡng cảnh báo rõ ràng; tính được **actual, budget, variance, forecast**.
3. Thiết kế **quy ước nhãn/tag tài nguyên** cho tài khoản cloud, cụm Spark, job ingestion, bảng lakehouse, hệ thống BI và các tài nguyên tồn tại ngắn hạn.
4. Phân bổ chi phí dùng chung cho các miền/sản phẩm dữ liệu bằng một **allocation driver** có thể đo, tái lập và đối chiếu với hóa đơn.
5. Thiết kế pipeline dữ liệu chi phí, báo cáo **showback/chargeback** và kiểm thử để tránh đếm trùng, bỏ sót hoặc gán sai owner.
6. Sử dụng ngân sách, cảnh báo và chỉ số đơn giá để quản lý hiệu năng–chi phí nhưng không đánh đổi chất lượng dữ liệu, bảo mật hoặc SLO một cách vô ý.

Trong module **DATA_ENGINEERING**, hệ thống có thể triển khai kho dữ liệu hoặc lakehouse, thu thập và biến đổi batch/stream bằng **Spark, dbt**, điều phối tác vụ và vận hành theo **DataOps**. Chi phí sinh ra không chỉ từ một cluster: còn có lưu trữ dữ liệu và lịch sử snapshot, SQL warehouse, truyền dữ liệu, catalog, quan sát, checkpoint, backup và các lần retry. Muốn kiểm soát chi phí, đội nền tảng cần trả lời được ba câu hỏi: **chi phí nào phát sinh**, **ai/sản phẩm nào hưởng lợi hoặc chịu trách nhiệm**, và **so với ngân sách, xu hướng hiện tại có hợp lý không**.

> Các mức giá, số tiền, ngân sách và tỷ lệ trong bài đều là **dữ liệu giả định để học cách tính**, không phải báo giá của nhà cung cấp cloud. Khi triển khai thực, phải dùng dữ liệu billing và quy tắc kế toán/đơn giá được tổ chức phê duyệt.

## 1. Quan sát chi phí theo toàn bộ vòng đời data product

Một pipeline đặt thuê thường gồm:

~~~mermaid
flowchart LR
    SRC["Ứng dụng / nguồn dữ liệu"] --> ING["CDC / Ingestion"]
    ING --> BR[("Bronze")]
    BR --> SP["Spark transform"]
    SP --> SI[("Silver")]
    SI --> DB["dbt / SQL compute"]
    DB --> GO[("Gold")]
    GO --> BI["BI / Analytics"]
    ORC["Orchestrator"] -. "lịch chạy / retry" .-> ING
    ORC -. "lịch chạy / retry" .-> SP
    ORC -. "lịch chạy / retry" .-> DB
    OBS["Logging + monitoring"] -. "thu metric" .-> ORC
    CAT["Catalog + security"] -. "metadata / quyền" .-> GO
~~~

Từng thành phần có đơn vị tính phí và vòng đời khác nhau:

| Thành phần | Chi phí thường gặp | Driver hữu ích để đo hoặc phân bổ |
| --- | --- | --- |
| **Ingestion/CDC** | Connector runtime, mạng, streaming broker, transaction log | Số giờ chạy, byte/event nạp, partition hoặc throughput |
| **Spark batch** | VCPU/GPU, RAM, instance/runtime, disk tạm, shuffle | VCPU-giờ, DBU/compute unit nếu có, thời gian chạy theo job |
| **Streaming liên tục** | Compute chạy lâu dài, state/checkpoint, broker, network | Giờ hoạt động, CPU-memory use, lưu lượng, lag |
| **Bronze/Silver/Gold** | Object storage, bản sao, snapshot lịch sử, file nhỏ | GB-tháng, dữ liệu vật lý, số yêu cầu đọc/ghi |
| **dbt/SQL warehouse** | Thời gian warehouse chạy, query processing, slot/credit | Query compute time, credit, byte quét nếu phương thức tính phí áp dụng |
| **Orchestration** | Scheduler, task runtime, API calls | Task run, DAG run, thời gian worker |
| **BI/serving** | SQL endpoint, cache, query warehouse, mạng ra ngoài | Query count, runtime, CPU/slot, byte trả về |
| **Quản trị và quan sát** | Catalog, log/trace, audit retention, cảnh báo | Dataset, GB log, event, tenant hoặc gói quản trị |
| **Backup/DR** | Bản sao độc lập, replication, restore test | GB-tháng, byte sao chép, số lần diễn tập |
| **Truyền dữ liệu** | Egress và truyền cross-region/cross-zone theo chính sách tính phí | GB theo hướng/region/consumer |

Chỉ gắn nhãn cho job Spark mà bỏ qua dung lượng các bảng Gold và backup thì **chưa** biết tổng chi phí của sản phẩm dữ liệu. Ngược lại, chỉ nhìn hóa đơn lưu trữ tổng thể sẽ không xác định được pipeline nào tạo nhiều snapshot cũ hoặc làm tăng chi phí truy vấn.

### 1.1. Phân loại để ra quyết định đúng

| Loại chi phí | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| **Trực tiếp (direct)** | Compute Spark job A hoặc bucket riêng cho product A | Gán trực tiếp theo tag/usage được xác minh |
| **Dùng chung (shared)** | Catalog chung, SQL warehouse nhiều đội, scheduler dùng chung | Phân bổ bằng driver đo được hoặc chính sách overhead rõ ràng |
| **Chưa phân bổ (unallocated)** | Charge không có tag, không có mapping chủ sở hữu | Giữ thành khoản riêng để điều tra; không tự gán bừa |
| **Cố định/đặt trước** | Phí cam kết hoặc capacity reserve theo hợp đồng | Ghi theo phương pháp phân bổ/amortization thống nhất |
| **Biến đổi theo mức dùng** | On-demand compute, GB storage, byte quét | Theo dõi usage, driver và đơn giá |
| **Lãng phí/nhàn rỗi** | Cluster bật nhưng không có job; file không còn cần dùng | Quy trách nhiệm theo chính sách, tạo backlog tối ưu |

Không đồng nhất **chi phí trực tiếp** với **chi phí tránh được ngay**. Chi phí capacity đã cam kết có thể không giảm trong tháng dù một workload được tối ưu. Khi quyết định tối ưu, cần xem cả chi phí biên, hợp đồng cam kết, thời hạn sử dụng và khả năng tái phân bổ capacity.

## 2. Thiết lập ngân sách: xác định phạm vi trước khi đặt con số

**Budget** là mức chi tiêu được duyệt cho một phạm vi và kỳ xác định. Một ngân sách hiệu quả cần chỉ rõ:

- **Đối tượng:** tài khoản, cost center, domain, data product, pipeline, môi trường hoặc nhóm chịu trách nhiệm.
- **Kỳ:** ngày/tuần/tháng/quý; múi giờ kế toán, ngày chốt, xử lý khoản đến trễ.
- **Cơ sở tính tiền:** tiền tệ, gross hay net, chiết khấu và credits, khoản cam kết được amortize hay ghi nhận khi mua, có bao gồm thuế hay không.
- **Phạm vi chi phí:** compute, storage, network, SaaS, backup, quan sát, các khoản dùng chung và chưa phân bổ.
- **Owner và cơ chế duyệt:** ai nhận cảnh báo, ai được điều chỉnh ngân sách, ai chịu trách nhiệm hành động.
- **Ngưỡng cảnh báo:** phần trăm ngân sách, dự báo vượt ngưỡng, đột biến chi phí hoặc tỷ lệ tag thiếu.
- **Khi vượt:** xem lại kế hoạch sử dụng, giảm compute nhàn rỗi, điều chỉnh lịch job; không tự động cắt pipeline quan trọng nếu chưa xét SLO.

Ví dụ hợp đồng ngân sách **minh họa**:

~~~yaml
budget_id: budget-booking-analytics-2026-11
period: "2026-11"
timezone: Asia/Ho_Chi_Minh
currency: USD
scope:
  environment: prod
  data_product: booking_analytics
basis:
  measure: net_amortized_cost
  tax_included: false
  discount_policy: allocate_to_eligible_usage
amount_usd: 6500
owner_group: booking-data-owner
finance_approver_role: finance-business-partner
alerts:
  spent_percent: [70, 85, 100]
  forecast_percent: [100, 110]
reporting:
  daily_refresh: true
  accounting_close_required: true
~~~

Đây là **schema đào tạo**, không phải cú pháp API của công cụ cloud-budget nào. Trường *net_amortized_cost* phải được ánh xạ tới các trường billing thực tế. Nếu nhà cung cấp không có sẵn số tiền đã amortize hoặc phân bổ discounts, đội FinOps cần công thức nhất quán và lưu được phiên bản của công thức.

### 2.1. Ba đại lượng báo cáo hằng kỳ

Đặt \(B\) là ngân sách, \(A\) là chi phí thực tế trên **cùng phạm vi và kỳ**, \(F\) là dự báo cuối kỳ:

\[
\text{Variance USD} = A-B,\qquad
\text{Variance \%} = \frac{A-B}{B}\times100\%\quad(B>0).
\]

\[
\text{Forecast overrun USD} = F-B,\qquad
\text{Forecast overrun \%} = \frac{F-B}{B}\times100\%\quad(B>0).
\]

- **Variance dương:** vượt ngân sách; âm: dưới ngân sách.
- **Actual** phải có ngày chốt và độ trễ billing. Chi phí hôm nay có thể xuất hiện trong hóa đơn sau vài giờ/ngày.
- **Forecast** là ước lượng, không phải khoản đã phát sinh; phải nêu giả định.
- Nếu \(B=0\), phần trăm vượt ngân sách **không xác định**; báo số tiền tuyệt đối và dùng một chính sách cảnh báo riêng.

### 2.2. Dự báo đơn giản và giới hạn

Một ước lượng đường thẳng:

\[
\widehat{F}_{\mathrm{EOM}} =
\frac{\text{MTD actual}}{\text{Số ngày đã qua}}\times
\text{Số ngày trong kỳ}.
\]

Ví dụ kỳ 30 ngày, qua 20 ngày đã ghi nhận **5.200 USD**, thì:

\[
\widehat{F}_{\mathrm{EOM}} = 5200/20\times30=7800\ \text{USD}.
\]

Với budget 7.100 USD, dự báo vượt **700 USD**, tương đương khoảng **9,86%**. Mô hình này chỉ phù hợp khi tốc độ chi tương đối đều. Pipeline theo lịch cuối tháng, chạy backfill đột xuất, credit ghi nhận muộn, phí reservation hoặc đợt tải dữ liệu cao điểm làm dự báo tuyến tính kém chính xác.

Ở quy mô sản xuất nên tách **baseline cố định/đặt trước**, **usage theo ngày**, **các đợt backfill đã lên kế hoạch** và các khoản ghi nhận cuối kỳ. Luôn hiển thị cả actual, forecast, phương pháp và thời điểm billing được làm mới.

### 2.3. Cảnh báo không nên đồng nghĩa với dừng dịch vụ

| Ngưỡng minh họa | Tín hiệu | Hành động được duyệt |
| --- | --- | --- |
| 70% budget | Tiến độ sử dụng tăng nhanh | Thông báo owner, theo dõi nhịp chi theo lịch |
| 85% budget | Nguy cơ tiệm cận hạn mức | Kiểm tra dự báo, top cost drivers, kế hoạch còn lại |
| 100% budget | Đã dùng hết ngân sách kỳ | Escalate, phân tích nguyên nhân, xin điều chỉnh hoặc tối ưu |
| Forecast > 110% | Có thể vượt đáng kể cuối kỳ | Rà soát backfill/compute, yêu cầu phương án và người phê duyệt |
| Cost anomaly | Vượt baseline riêng của workload | Kiểm tra retry storm, resource nhàn rỗi, log/egress đột biến |

Một số nền tảng hỗ trợ quota hoặc hard cap, nhưng **cắt tự động** compute/ingestion khi chi phí vượt ngưỡng có thể gây mất SLA, dồn backlog, mất dữ liệu nếu log hết retention hoặc ngừng kiểm tra bảo mật. Hard cap chỉ áp dụng cho workload **đã đánh giá an toàn khi dừng**, chẳng hạn môi trường sandbox, và cần cơ chế phê duyệt riêng cho production.

## 3. Thiết kế nhãn tài nguyên: ngôn ngữ chung của owner và billing

**Tag/label** là metadata dạng khóa–giá trị gắn với tài nguyên hoặc workload. Nhãn có ba mục đích: **quy trách nhiệm**, **tìm tài nguyên để vận hành**, và **phân nhóm dữ liệu sử dụng cho phân bổ chi phí**. Một tag không đảm bảo chi phí được gán chính xác nếu nhà cung cấp không xuất tag đó vào dữ liệu billing hoặc không hỗ trợ tagging cho loại tài nguyên tương ứng.

### 3.1. Bộ nhãn đề xuất

| Key | Mục đích | Giá trị ví dụ | Quy tắc |
| --- | --- | --- | --- |
| **environment** | Tách production/staging/dev | prod | Tập giá trị được quản trị |
| **team** | Owner kỹ thuật trực tiếp | data-platform | Group ID ổn định, không dùng tên cá nhân |
| **domain** | Miền nghiệp vụ | booking | Danh mục thống nhất với catalog |
| **data_product** | Sản phẩm hưởng lợi | booking_analytics | ID ổn định, không theo tên hiển thị tùy ý |
| **cost_center** | Mã ngân sách/tài chính | cc-042 | Lấy từ danh mục finance |
| **workload** | Nhóm công việc | spark-batch | Phân loại kiểm soát cardinality |
| **pipeline** | Pipeline/job logic | booking_daily | Không chứa run ID thay đổi liên tục |
| **managed_by** | Cơ chế quản lý | terraform | Hữu ích cho truy vết và cleanup |
| **lifecycle** | Mục đích/thời gian sống | scheduled | Phân biệt ephemeral, persistent, sandbox |
| **allocation_pool** | Nhận diện chi phí dùng chung | shared-sql | Áp dụng khi có policy phân bổ rõ |

Một hệ thống có thể không cần mọi key ở mọi tài nguyên. Quan trọng hơn số lượng tag là **bộ trường bắt buộc theo loại tài nguyên**, cùng quy tắc hợp lệ, owner và dữ liệu tham chiếu.

### 3.2. Cách gắn nhãn tài nguyên trong thực tế

~~~yaml
# Minh họa metadata chuẩn hóa nội bộ, không phải cloud API có thể dùng ngay.
resource_id: spark-cluster-booking-daily
resource_type: ephemeral_compute
tags:
  environment: prod
  team: data-platform
  domain: booking
  data_product: booking_analytics
  cost_center: cc-042
  workload: spark-batch
  pipeline: booking_daily
  managed_by: terraform
  lifecycle: ephemeral
~~~

Trong hệ thống thực tế:

1. Gắn tag ngay lúc **provision** bằng IaC hoặc template job/cluster; đừng trông chờ chỉnh tay sau khi workload chạy xong.
2. Với cụm **Spark tạm thời**, tag cluster/node pool hoặc resource cloud có phí; truyền run ID vào **log/trace** và cost-usage ledger thay vì tạo một tag có giá trị khác cho mọi run.
3. Với **SQL warehouse dùng chung**, tag ở mức warehouse thường chỉ quy được chi phí về pool; cần query history, credit/job usage hoặc policy phân bổ để gắn từng consumer.
4. Với **object storage/lakehouse**, nếu một bucket lưu nhiều bảng/product, tag ở bucket chưa đủ. Cần thống kê kích thước vật lý/GB-tháng ở path, dataset, prefix hoặc bảng theo khả năng đo của engine, kể cả snapshot và file không còn tham chiếu.
5. Với **Kubernetes/serverless**, kiểm tra label/annotation nào thực sự được xuất vào cost allocation và có khớp với tài nguyên cloud phát sinh hay không.
6. Với **network, catalog, log, backup**, có dịch vụ không hỗ trợ tag ở cấp charge. Dùng mapping hoặc shared allocation pool được duyệt thay vì bịa ra giá trị cho một tag không tồn tại.

**Tagging không có tính hồi tố mặc định.** Thay nhãn hôm nay không chắc làm hóa đơn của những ngày trước được gắn lại đúng. Nên lưu **mapping tài nguyên → owner có hiệu lực theo khoảng thời gian** để đối chiếu và điều chỉnh theo quy trình kế toán khi cần.

### 3.3. Những điều không đưa vào tag

- Email, số điện thoại, họ tên người dùng, token, mật khẩu, mã đặt thuê, dữ liệu cá nhân.
- Giá trị quá dài hoặc **cardinality cực cao** như một tag riêng cho từng Spark task/trace/request.
- Một tên người dùng có thể đổi mà không có group ownership rõ.
- Các giá trị tùy ý như team=DataTeam, team=data-team, team=data_team cùng biểu diễn một đội.
- Nhãn không được xác minh mà client bên ngoài tự truyền vào để quyết định billing hoặc quyền truy cập.

Tag **không thay thế IAM**: việc tài nguyên có data_product=booking_analytics không cấp hay thu hồi quyền truy cập dữ liệu. Quyền và phân loại dữ liệu nhạy cảm phải được bảo vệ bằng cơ chế chuyên biệt.

### 3.4. Quy trình quản trị tag

1. Duy trì từ điển key/value hợp lệ, mapping giữa domain và cost center, ngày hiệu lực và owner.
2. Bắt buộc tag trong pipeline IaC hoặc admission policy ở những resource hỗ trợ.
3. Chạy kiểm tra **missing/invalid tag** trong CI và giám sát billing sau triển khai.
4. Có cách tra **billing_resource_id → resource hiện tại/lịch sử → tag tại thời điểm phát sinh chi phí**.
5. Phân biệt tài nguyên **shared** và **unallocated**. Resource chung vẫn có owner; việc nó phục vụ nhiều đội là vấn đề phân bổ chứ không phải thiếu metadata.
6. Thiết kế thay đổi owner/cost center theo effective date để không âm thầm sửa lại báo cáo quá khứ.

Một KPI chất lượng tag có thể đo:

\[
\text{Tag coverage theo chi phí} =
\frac{\text{USD đủ metadata để quy owner hoặc pool}}{\text{Tổng USD trong phạm vi}}\times100\%.
\]

Đây thường có giá trị hơn **số lượng tài nguyên có tag**, vì một máy 2 USD có tag không bù được warehouse 5.000 USD không thể phân bổ. Nếu chi phí chưa phân bổ còn lớn, phải để lộ rõ trong dashboard và có người xử lý.

## 4. Phân bổ chi phí: từ dòng billing đến data product

Phân bổ (allocation) là quy trình chuyển **charge theo tài nguyên/dịch vụ** thành **chi phí theo cost object** (domain, data product, pipeline hoặc cost center), với phương pháp đủ minh bạch để đối chiếu.

### 4.1. Ba tầng của mô hình phân bổ

~~~mermaid
flowchart TD
    B["Cloud billing / SaaS invoice"] --> N["Chuẩn hóa charge facts<br/>service, period, resource, amount"]
    U["Resource tags / usage metrics"] --> M["Owner mapping có ngày hiệu lực"]
    M --> N
    N --> D{"Có định danh owner trực tiếp?"}
    D -- "Có" --> DR["Direct allocation"]
    D -- "Không, thuộc pool chung" --> SH["Shared cost allocation<br/>usage driver / policy"]
    D -- "Không xác định" --> UN["Unallocated / investigation"]
    DR --> L["Allocation ledger"]
    SH --> L
    UN --> L
    L --> QA["Reconciliation + quality tests"]
    QA --> REP["Budget vs Actual / Showback"]
~~~

**Tầng 1 — chuẩn hóa hóa đơn:** thống nhất currency, kỳ ghi nhận, charge ID, phí trước/sau credits/discounts, đơn giá, lượng dùng và cách amortize các khoản cam kết.

**Tầng 2 — quy chiếu owner:** dùng tag và mapping có hiệu lực tại thời điểm dùng. Một chi phí gắn với tài nguyên cụ thể của product A là **direct**; catalog chung là **shared**.

**Tầng 3 — phân bổ dùng chung:** chọn driver phù hợp và phân phối chi phí theo tỷ trọng. Khoản chưa rõ owner phải giữ là **unallocated** để không biến giả định thành số liệu chính thức.

### 4.2. Công thức phân bổ chi phí dùng chung

Với pool dùng chung \(p\) có chi phí \(C_p\), data product \(i\) sử dụng \(u_{i,p}\) đơn vị và tổng các product đủ điều kiện có mức dùng dương:

\[
w_{i,p}=\frac{u_{i,p}}{\sum_j u_{j,p}},\qquad
Allocated_{i,p}=C_p\times w_{i,p}.
\]

Khi đó, trước khi xử lý sai số làm tròn:

\[
\sum_i Allocated_{i,p}=C_p.
\]

Điều kiện: lượng dùng phải **cùng đơn vị và đo trong cùng kỳ/pool**, danh sách bên hưởng lợi đủ, tổng driver lớn hơn 0. Nếu tổng bằng 0, không chia cho 0 và cũng không tự phân bổ đều: đưa vào danh mục điều tra hoặc áp **fallback policy đã được duyệt**.

### 4.3. Chọn driver đúng loại chi phí

| Shared pool | Driver có thể cân nhắc | Điều cần tránh |
| --- | --- | --- |
| Spark/compute dùng chung | VCPU-giờ, memory-giờ hoặc normalized compute credit theo job | Chia đều dù workload khác nhau rất lớn |
| SQL warehouse đa tenant | Query compute seconds, query credits, slot-time nếu hệ thống cung cấp | Đếm số query thuần túy khi độ nặng khác nhau |
| Shared storage | GB-tháng theo dataset/prefix, bao gồm file lịch sử theo policy | Chỉ nhìn dung lượng logical và bỏ qua snapshot |
| Orchestrator | Task runtime, task count có trọng số hoặc khoản overhead ổn định | Coi mỗi task nhỏ/batch lớn tiêu thụ như nhau |
| Logging/observability | GB log, events, traces theo product có đo | Đẩy tất cả phí phát sinh từ một product nhiều log sang team khác |
| Network egress | GB truyền theo consumer/đích hoặc owner đã duyệt | Gán network chung theo CPU khi không có quan hệ |
| Catalog/bảo mật chung | Theo dataset, ownership, base fee hoặc chính sách overhead | Coi policy mang tính quản trị là metric sử dụng thực |

Không có **một driver duy nhất** tốt cho mọi khoản shared. Nếu chọn driver vì dễ lấy dữ liệu nhưng không gần với mức sử dụng thực, báo cáo có thể không công bằng và tạo động cơ sai. Driver dùng để **phân bổ trách nhiệm kế toán** cũng không nhất thiết bằng driver để **tối ưu kỹ thuật**; cần ghi rõ cả hai.

### 4.4. Showback và chargeback

- **Showback:** hiển thị mỗi đội đang tiêu thụ bao nhiêu chi phí theo phương pháp minh bạch; chưa thực hiện chuyển tiền nội bộ. Hữu ích để hoàn thiện tag, driver và nhận phản hồi.
- **Chargeback:** phân bổ thành khoản ghi nhận vào cost center hoặc ngân sách nội bộ. Cần Finance phê duyệt, có quy trình xử lý tranh chấp, ngày chốt và audit điều chỉnh.

Nên triển khai **showback trước**, xác minh reconciliation và quyền sở hữu, rồi mới dùng cùng dữ liệu cho chargeback. Một báo cáo không khớp hóa đơn hoặc không giải thích được quy tắc shared pool không nên dùng để quy trách nhiệm tài chính chính thức.

## 5. Ví dụ hoàn chỉnh: phân bổ hóa đơn cho hai sản phẩm dữ liệu

Tháng giả định **11/2026**, toàn bộ tiền bên dưới là **USD trên cùng cơ sở net đã điều chỉnh**, chưa bao gồm thuế. Đội nền tảng quản trị hai sản phẩm:

- **Booking Analytics:** Spark batch, Silver/Gold, báo cáo Booking.
- **Search Analytics:** pipeline sự kiện tìm kiếm và SQL serving.

Hóa đơn được nhóm như sau:

| Khoản chi phí | Booking | Search | Shared platform | Chưa phân bổ | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compute riêng | 4.000 | 2.500 | 0 | 0 | 6.500 |
| Storage riêng | 1.200 | 700 | 0 | 0 | 1.900 |
| Network riêng | 300 | 200 | 0 | 0 | 500 |
| Platform dùng chung | 0 | 0 | 2.400 | 0 | 2.400 |
| Charge chưa biết owner | 0 | 0 | 0 | 700 | 700 |
| **Tổng trước phân bổ shared** | **5.500** | **3.400** | **2.400** | **700** | **12.000** |

Giả định pool 2.400 USD là chi phí shared compute/operations đã được Finance chấp nhận phân bổ theo **normalized compute-hours đã đo** trong tháng: Booking = **600 giờ**, Search = **400 giờ**. Hai product này là toàn bộ bên dùng pool, không có trường hợp missing usage.

### 5.1. Tính trọng số và chi phí được phân bổ

\[
w_{\mathrm{Booking}}=\frac{600}{600+400}=60\%,\qquad
w_{\mathrm{Search}}=\frac{400}{1000}=40\%.
\]

Vì thế:

- Booking nhận **2.400 × 60% = 1.440 USD** shared.
- Search nhận **2.400 × 40% = 960 USD** shared.

Chi phí sau phân bổ:

| Cost object | Direct | Phần shared nhận | Actual allocated | Budget | Variance |
| --- | ---: | ---: | ---: | ---: | ---: |
| Booking Analytics | 5.500 | 1.440 | **6.940** | 6.500 | **+440** |
| Search Analytics | 3.400 | 960 | **4.360** | 4.500 | **−140** |
| Unallocated | 700 | 0 | **700** | 500 | **+200** |
| **Toàn phạm vi** | **9.600** | **2.400** | **12.000** | **11.500** | **+500** |

Kiểm tra đối chiếu:

\[
6.940+4.360+700=12.000\ \mathrm{USD}
\]

\[
(+440)+(-140)+(+200)=+500\ \mathrm{USD}.
\]

Tỷ lệ vượt của Booking là \(440/6500\approx6{,}77\%\); Search dưới ngân sách \(140/4500\approx3{,}11\%\); khoản chưa phân bổ vượt \(200/500=40\%\). Toàn bộ vượt \(500/11500\approx4{,}35\%\).

**Lưu ý:** dòng Direct tổng 9.600 USD bao gồm **700 USD unallocated** theo cách trình bày sổ tóm tắt ở đây; không được hiểu 700 USD đó là đã quy trực tiếp được owner. Nếu báo cáo chỉ thống kê chi phí direct **đã gắn owner**, con số tương ứng là **5.500 + 3.400 = 8.900 USD**. Cần đặt tên field rõ: owner_direct, shared_allocated, unattributed.

### 5.2. Ví dụ SQL tính shared allocation

Giả sử bảng **finance.shared_usage** có một dòng trên mỗi (period_id, pool_id, data_product) với usage_units, bảng **finance.shared_pool_costs** có một dòng trên mỗi (period_id, pool_id) với cost_usd. Đơn vị usage của cùng pool phải được chuẩn hóa. SQL sau là **minh họa** dùng cú pháp phân tích phổ biến, có thể cần điều chỉnh theo warehouse thực tế:

~~~sql
WITH weighted_usage AS (
    SELECT
        period_id,
        pool_id,
        data_product,
        usage_units,
        SUM(usage_units) OVER (
            PARTITION BY period_id, pool_id
        ) AS total_usage_units
    FROM finance.shared_usage
    WHERE usage_units >= 0
),
allocation AS (
    SELECT
        u.period_id,
        u.pool_id,
        u.data_product,
        c.cost_usd,
        u.usage_units,
        CASE
            WHEN u.total_usage_units > 0
            THEN c.cost_usd * u.usage_units / u.total_usage_units
            ELSE NULL
        END AS raw_allocated_usd
    FROM weighted_usage AS u
    INNER JOIN finance.shared_pool_costs AS c
        ON c.period_id = u.period_id
       AND c.pool_id = u.pool_id
)
SELECT
    period_id,
    pool_id,
    data_product,
    usage_units,
    ROUND(raw_allocated_usd, 2) AS allocated_usd
FROM allocation;
~~~

**Các điều kiện phải kiểm tra trước khi dùng SQL này:**

1. Không có duplicate theo (period_id, pool_id, data_product) trong usage hoặc duplicate pool trong bảng cost, nếu không join làm nhân chi phí.
2. Tập usage phải chứa **tất cả** bên đủ điều kiện của pool, không chỉ bên đang có tag.
3. Tổng usage bằng 0 hoặc thiếu sẽ tạo allocation NULL/missing; cần ghi vào shared-unallocated thay vì bỏ qua.
4. ROUND từng dòng có thể tạo sai số vài cent: sổ chính thức cần **quy tắc xử lý phần dư** để tổng phân bổ đúng tuyệt đối với cost của pool.
5. Nếu chi phí âm do credits/adjustments, cần chính sách quy về product và phiên bản điều chỉnh, không xóa dòng âm.

Với data product đổi chủ sở hữu giữa tháng, cần mapping có **valid_from/valid_to** và dùng usage tại thời điểm đúng. Không thể gán toàn bộ bill tháng 11 theo owner hiện tại nếu giữa tháng resource đã chuyển cost center.

## 6. Thiết kế pipeline xử lý chi phí theo DataOps

Một hệ thống showback/chargeback có thể chính là một **data product**:

~~~mermaid
flowchart LR
    A["Billing exports<br/>Invoice/usage lines"] --> N["Bronze: raw billing"]
    T["Tag inventory<br/>resource history"] --> N2["Dimension: owner mapping"]
    U["Spark/SQL usage<br/>query history"] --> N3["Usage drivers"]
    N --> C["Silver: normalized charges"]
    N2 --> AL["Allocation engine"]
    N3 --> AL
    C --> AL
    AL --> F[("Gold: allocation ledger")]
    F --> QA["Reconciliation + quality tests"]
    QA --> R["Cost dashboard / Budgets"]
    R --> O["Owner review / Finance"]
~~~

### 6.1. Các lớp dữ liệu chi phí

| Lớp | Nhiệm vụ | Khóa và kiểm thử quan trọng |
| --- | --- | --- |
| **Bronze** | Giữ nguyên các bản export billing với thời điểm nhận, định danh file và phiên bản | Không bỏ mất khoản credit âm; có source file/checksum |
| **Silver charges** | Chuẩn hóa line item, currency, kỳ dùng, phí net/amortized, charge category | Unique line item theo source + revision; tổng đối chiếu billing |
| **Dimensions** | Resource owner, team, product, tag và hiệu lực | Không overlap hiệu lực cho cùng resource theo policy |
| **Usage drivers** | Dữ liệu dùng shared pool: VCPU-hour, GB-month, query credits | Cùng kỳ, cùng unit, có source run/metric |
| **Allocation ledger** | Một hoặc nhiều dòng phân bổ cho mỗi charge với tỷ trọng | Tổng tỷ trọng = 1; tổng tiền sau phân bổ = tổng chi phí |
| **Gold budgets** | So budget/actual/forecast, coverage, top drivers | Đồng nhất kỳ/currency, không tính trùng adjustments |

### 6.2. Một schema ledger đủ truy vết

~~~yaml
# Mẫu thiết kế dữ liệu, không phải event chuẩn của nhà cung cấp.
allocation_id: alloc-202611-sharedcompute-booking
period_id: "2026-11"
source_charge_id: invoice-pool-sharedcompute-01
source_revision: 2
resource_id: shared-compute-pool
charge_amount_usd: 2400.00
allocation_type: SHARED
allocation_method: NORMALIZED_COMPUTE_HOURS
method_version: "2.1"
driver_period: "2026-11"
driver_units:
  product: 600
  total: 1000
weight: 0.60
allocated_amount_usd: 1440.00
data_product: booking_analytics
cost_center: cc-042
owner_mapping_version: owner-map-2026-11
status: VERIFIED
~~~

Trong một ledger thật, không nên lặp *charge_amount_usd* của cùng pool rồi tính tổng nó như thể mỗi dòng allocation là một khoản chi mới. Trường **allocated_amount_usd** mới là số phải cộng ở các dòng allocation; charge gốc được giữ để đối chiếu và giải thích.

### 6.3. Kiểm thử tính toàn vẹn phân bổ

**Bất biến 1 – đối chiếu tổng tiền:**

\[
\text{Billing total}=
\text{Direct allocated}+
\text{Shared allocated}+
\text{Unallocated}
\]

sau khi dùng cùng cơ sở net/amortized, currency, kỳ và quy tắc rounding. Nếu chênh lệch, phải có adjustment hoặc trạng thái điều tra, không tự che bằng một dòng giả.

**Bất biến 2 – không phân bổ trùng:** mỗi charge ID/version được phân bổ chính xác một lần theo mô hình ledger; nhiều dòng split thì tổng weight = 1.

**Bất biến 3 – owner hợp lệ:** owner/cost center tồn tại trong reference list tại **thời điểm sử dụng**.

**Bất biến 4 – shared usage hợp lệ:** driver units không âm, đơn vị nhất quán, tổng driver dương hoặc có fallback được duyệt.

**Bất biến 5 – minh bạch chi phí chưa phân bổ:** charge thiếu tag/mapping vẫn nằm trong sổ và dashboard, không biến mất khỏi báo cáo.

**Bất biến 6 – phiên bản báo cáo:** mỗi báo cáo chốt có invoice revision, mapping version, policy version và run ID. Invoice xuất lại hoặc adjustment phải được tính đúng một lần và tạo phiên bản báo cáo rõ ràng.

Ví dụ truy vấn kiểm tra ledger (mẫu SQL phổ thông):

~~~sql
-- Trả các charge có sai lệch số tiền sau khi split;
-- tiền tệ và basis đã được chuẩn hóa trước đó.
SELECT
    source_charge_id,
    source_revision,
    MAX(charge_amount_usd) AS source_amount,
    SUM(allocated_amount_usd) AS allocated_amount
FROM finance.allocation_ledger
WHERE period_id = '2026-11'
GROUP BY source_charge_id, source_revision
HAVING ABS(
    SUM(allocated_amount_usd) - MAX(charge_amount_usd)
) > 0.01;
~~~

Đoạn truy vấn giả định **mỗi charge** có một số tiền gốc nhất quán trên các dòng split và đã có dòng unallocated khi chưa quy được owner. Nếu hóa đơn dùng nhiều dòng adjustment hoặc người quản trị cho phép sai số, cần định nghĩa khóa và ngưỡng theo chính sách. Không dùng MAX để che việc cùng charge ID có các source_amount khác nhau; cần test riêng cho lỗi đó.

### 6.4. Số liệu billing đến trễ và điều chỉnh

Không coi hóa đơn ngày hiện tại là dữ liệu cuối cùng. Một quy trình có thể gồm:

1. Nạp raw export theo từng lần xuất, có source timestamp và file checksum.
2. Upsert charge theo khóa bản ghi ổn định cùng source revision hoặc nhận diện điều chỉnh độc lập, tránh đếm trùng.
3. Giữ **preliminary actual** cho báo cáo hằng ngày; Finance quyết định **close** tháng.
4. Khi có credit/adjustment sau ngày đóng, áp quy tắc ghi nhận vào kỳ hiện tại hay restate kỳ cũ; lưu audit của quyết định.
5. Khi thay allocation driver hoặc tag mapping, tạo báo cáo allocation version mới, đối chiếu chênh lệch với bản đã chốt.

Độ trễ billing, mức độ chính xác của dữ liệu đo compute và cách phân bổ reservation phải được công bố rõ. Nếu chi phí dành cho cloud được xuất theo giờ UTC còn ngân sách tính theo ngày Asia/Ho_Chi_Minh, cần chuẩn hóa mốc kỳ trước khi tổng hợp.

## 7. Đo đơn giá theo sản phẩm thay vì chỉ tổng chi

Ngân sách cho biết **đã chi bao nhiêu**; unit economics giúp biết **chi để tạo ra bao nhiêu giá trị**. Một số chỉ số:

| Unit metric | Công thức | Khi nào có ích |
| --- | --- | --- |
| **USD / 1 triệu event hợp lệ** | Cost ingestion / số event được chấp nhận × 1.000.000 | So hiệu suất nạp dữ liệu khi lưu lượng thay đổi |
| **USD / partition Gold đã publish** | Tổng cost pipeline / số partition đạt kiểm thử | Dữ liệu batch có grain theo ngày/kỳ |
| **USD / GB dữ liệu được lưu** | Chi phí lưu trữ / GB-tháng vật lý hoặc logical được định nghĩa | Quản lý snapshot, file nhỏ, retention |
| **USD / 1.000 query thành công** | Chi phí serving / số query thành công × 1.000 | SQL serving và BI |
| **USD / một run thành công** | Tổng phí job kể cả retry / số run thành công | Xem retry storm và khâu vận hành |
| **USD / data product** | Direct + shared allocated theo cùng chính sách | Showback, budget và review giá trị |

**Đơn vị phải được định nghĩa chính xác.** Ví dụ “GB lưu trữ” là logical data size hay physical bytes bao gồm snapshots? “Event” là tất cả event nhận hay chỉ record hợp lệ sau dedup? “Thành công” là task chạy xong hay data quality cũng đạt?

### 7.1. Ví dụ đơn giá và chi phí retry

Một pipeline chạy 100 lần trong kỳ, mỗi lần thành công tiêu thụ 20 USD compute theo kế hoạch. Nếu 15 lần chạy phải retry và mỗi retry tốn thêm 8 USD, tổng compute là:

\[
100\times20+15\times8=2.120\ \mathrm{USD}.
\]

Nếu 100 lần đều **cuối cùng thành công và được tính đúng một lần**, cost/run thành công là:

\[
2120/100=21{,}20\ \mathrm{USD/run}.
\]

Chỉ báo **20 USD/run** sẽ bỏ sót chi phí retry. Tuy nhiên, khi tối ưu cần tìm nguyên nhân retry: nguồn lỗi, schema drift, thiếu tài nguyên, job Spark skew, sự cố hạ tầng. Không được tự động hạ số retry xuống 0 nếu điều đó khiến pipeline mất tính đáng tin.

### 7.2. Liên hệ hiệu năng với chi phí

Những hành động thường cần cân nhắc:

- **Spark:** phân vùng hợp lý, kiểm soát shuffle/skew, tránh scan không cần thiết, chọn cấu hình compute dựa trên thời gian chạy và chi phí/run. Đừng chỉ nhìn CPU sử dụng thấp mà giảm cluster nếu làm vỡ SLO.
- **Lakehouse:** quản lý file nhỏ, compaction và snapshot retention; tính cả chi phí maintenance job, tác động lên time travel và backup.
- **dbt/SQL:** incremental materialization, giảm quét dữ liệu, chọn lịch warehouse phù hợp, tắt idle compute nếu không cần.
- **Streaming:** so chi phí cluster chạy liên tục với microbatch, mức trễ chấp nhận, backlog, checkpoint và retention.
- **Storage/network:** chính sách lifecycle/retention có kiểm soát, hạn chế cross-region egress không cần thiết, kiểm tra ảnh hưởng data sharing và recovery.
- **Observability:** giảm log trùng hoặc cardinality quá cao nhưng giữ audit, lineage và chỉ số an toàn bắt buộc.

Tối ưu chỉ đáng coi là thành công khi **chi phí giảm mà data contract, chất lượng, độ tươi, bảo mật và khả năng phục hồi vẫn đạt**. Nếu giảm 25% compute nhưng pipeline trễ 2 giờ so với SLO, đó không nhất thiết là cải tiến.

## 8. Vận hành ngân sách như một quy trình DataOps/FinOps

### 8.1. Phân vai và điểm bàn giao

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Finance/FinOps** | Chính sách basis, budgets, amortization, allocation, kỳ chốt, điều chỉnh và chargeback |
| **Data platform** | Tagging hạ tầng, export billing, usage metrics, scheduler/Spark/SQL, alert và chi phí shared pools |
| **Domain/data product owner** | Chấp nhận ngân sách, ưu tiên sản phẩm, xác minh owner mapping và nguyên nhân biến động |
| **Analytics/BI** | Định nghĩa đơn vị sản phẩm, metric chi phí, dashboard showback và kiểm tra ngữ nghĩa |
| **Security/governance** | Quy tắc tag không chứa dữ liệu nhạy cảm, quyền truy cập billing, audit và retention |
| **On-call/operations** | Điều tra bất thường, sự cố runaway job, retry storm, backlog và impact tới SLO |

Một **RACI minh họa** cho ba quyết định:

| Quyết định | Accountable | Responsible | Consulted |
| --- | --- | --- | --- |
| Duyệt ngân sách data product | Business/data product owner | Finance/FinOps | Platform |
| Ban hành chính sách phân bổ shared pool | Finance/FinOps owner | FinOps + platform | Product owners |
| Ngăn job tốn chi phí bất thường | Platform on-call theo runbook | Job owner + platform | Product owner khi có rủi ro SLO |

### 8.2. Vòng đời hằng tháng

1. **Plan:** lập forecast usage và budget theo kỳ, xác định product owner và data contract cho dữ liệu chi phí.
2. **Allocate:** chuẩn hóa billing, tag, mapping owner và shared drivers; kiểm tra unallocated.
3. **Observe:** theo dõi MTD, dự báo cuối kỳ, anomaly, top costly jobs và thay đổi usage.
4. **Explain:** phân rã biến động theo **price, quantity, workload mix, retries, retention, credits**; không vội quy kết “chi phí cao” là “team dùng lãng phí”.
5. **Optimize:** tạo backlog theo ảnh hưởng thực tế; đo trước–sau cùng đơn vị và workload tương đương.
6. **Close:** đối chiếu hóa đơn, chốt cost allocation, lưu revision, công bố showback/chargeback.
7. **Improve:** cải tiến tag coverage, shared driver, tính chính xác dữ liệu billing và alert.

### 8.3. Những dấu hiệu cần điều tra

| Tín hiệu | Khả năng cần xác minh | Bước đầu phù hợp |
| --- | --- | --- |
| Compute tăng sau release mới | Job chậm hơn, tăng retry, lịch chạy dày hơn | So artifact/version, run count, runtime, input volume |
| Storage tăng đều dù logical row count không đổi | Snapshot/file cũ, bản copy, file nhỏ, retention | Kiểm tra physical size, lịch compaction và quyền xóa |
| SQL warehouse không có query vẫn tính phí | Auto-stop không phù hợp, background workload | Xem bill usage theo giờ và query history |
| Cost tagged giảm nhưng unallocated tăng | Tag/mapping bị mất sau deploy | Đối chiếu resource ID, tag history và deployment IaC |
| Chi phí egress đột biến | Cross-region export, dashboard trả nhiều byte | Kiểm tra network usage, job/export logs |
| Số query tăng nhưng tổng cost giữ nguyên | Có thể tối ưu, hoặc reservation đã trả trước | Xem unit cost, commitment và basis |
| Cost giảm nhưng freshness xấu đi | Compute/warehouse bị giảm quá mức | Kiểm tra SLO, backlog, job success và data quality |

## 9. Bài thực hành: lập sổ phân bổ và kiểm tra vượt ngân sách

### 9.1. Dữ kiện độc lập

Một nhóm vận hành **hai data product**, tên **A** và **B**, trong một tháng hoàn tất. Tất cả tiền là **USD net sau điều chỉnh, chưa bao gồm thuế**, không có charge trùng, không có khoản credit bổ sung và mọi số đã cùng kỳ. Cost shared pool được phân bổ theo **VCPU-giờ đã được đo**, chỉ có A và B sử dụng pool.

| Khoản chi phí tháng | Product A | Product B |
| --- | ---: | ---: |
| Spark compute riêng | 2.200 | 1.500 |
| Storage riêng | 700 | 500 |
| SQL serving riêng | 300 | 200 |
| **Direct đã nhận owner** | **3.200** | **2.200** |

Ngoài ra:

- **Shared platform pool:** 1.800 USD, driver A = **700 VCPU-giờ**, B = **500 VCPU-giờ**.
- **Unallocated:** 400 USD không có tag hoặc mapping hợp lệ. Không được gán bừa cho A hoặc B.
- **Budget A:** 4.000 USD. **Budget B:** 2.800 USD. **Ngân sách theo dõi khoản unallocated:** 300 USD. Ba phần này tạo thành budget toàn phạm vi.
- Mục tiêu **unallocated share ≤ 3%** của tổng hóa đơn đã chuẩn hóa.
- Môi trường production: các khoản chi phí đã được đối chiếu tại cuối tháng. Không có doanh thu hay giá bán cần xét.

**Yêu cầu:**

1. Tính **tổng hóa đơn tháng** trước phân bổ; tính tỷ trọng driver của A/B và số shared cost mỗi bên nhận.
2. Tính **actual allocated**, **variance USD**, **variance %** so budget của A, B và unallocated; kiểm tra tổng sau phân bổ khớp tổng hóa đơn.
3. Tính **unallocated share**. Mục tiêu ≤3% có đạt không? Nên báo cáo khoản unallocated như thế nào?
4. Liệt kê ít nhất **sáu tag hoặc trường mapping** cần có để truy từ một Spark job tới cost center; chỉ ra vì sao **run ID không nên là giá trị tag có cardinality cao**.
5. Đề xuất một **allocation driver khác** phù hợp hơn VCPU-giờ nếu pool 1.800 USD thực tế là **SQL warehouse** phục vụ query có độ phức tạp rất khác nhau.
6. Lập ba kiểm thử dữ liệu cho pipeline phân bổ, bao gồm bài kiểm tra không double count và cách xử lý usage = 0.
7. **Kịch bản dự báo riêng, không cộng với hóa đơn tháng trên:** ở một tháng 30 ngày có budget 7.100 USD, tới hết ngày 20 actual MTD là 5.200 USD. Theo mô hình tuyến tính, dự báo cuối tháng là bao nhiêu và vượt ngân sách bao nhiêu? Nêu hai lý do mô hình này có thể lệch.

### 9.2. Đáp án tự đối chiếu

**1. Tổng chi phí trước phân bổ:**

\[
3200+2200+1800+400=\boxed{7600\ \mathrm{USD}}.
\]

Tổng driver = 700 + 500 = **1.200 VCPU-giờ**. Tỷ trọng A = 700/1.200 = **58,3333%**; B = 500/1.200 = **41,6667%**. Shared phân bổ A = 1.800 × 700/1.200 = **1.050 USD**; B = 1.800 × 500/1.200 = **750 USD**.

**2. Bảng phân bổ:**

| Cost object | Direct | Shared nhận | Actual | Budget | Variance USD | Variance % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 3.200 | 1.050 | **4.250** | 4.000 | **+250** | **+6,25%** |
| **B** | 2.200 | 750 | **2.950** | 2.800 | **+150** | **+5,36%** |
| **Unallocated** | 400 | 0 | **400** | 300 | **+100** | **+33,33%** |
| **Tổng** | **5.800** | **1.800** | **7.600** | **7.100** | **+500** | **+7,04%** |

Đối chiếu: **4.250 + 2.950 + 400 = 7.600**, khớp hóa đơn; **250 + 150 + 100 = 500**, khớp variance tổng. Chi phí direct 5.800 ở dòng tổng gồm 5.400 đã có owner và 400 unallocated; phải giữ phân loại này tách bạch trong dữ liệu nguồn.

**3. Unallocated share:**

\[
400/7600\times100\%\approx\boxed{5{,}26\%}.
\]

Không đạt mục tiêu ≤3%. Ghi rõ 400 USD trong tài khoản unallocated, tìm resource ID, tag bị thiếu, owner mapping và ngày hiệu lực; không ép chia đều để làm dashboard “đẹp”. Sau khi có bằng chứng mới, tạo adjustment/allocation version được audit.

**4. Tag/mapping:** environment, team, domain, data_product, cost_center, pipeline, workload, managed_by, resource_id và effective-date owner mapping là những trường hữu ích. Run ID phải nằm trong runtime logs/usage facts để nối đến dòng chi phí; làm mỗi run thành một tag riêng dễ vượt giới hạn cardinality, khó bảo trì và không tự giúp xác định cost center.

**5. Shared SQL warehouse:** dùng **query compute credits, execution time có trọng số, slot-time** hoặc cơ chế usage thực tế mà engine đo được. Số query thuần túy có thể kém chính xác nếu một query quét lượng dữ liệu rất lớn còn query khác rất nhỏ.

**6. Kiểm thử:** (i) source charge ID/version không bị join nhân đôi và tổng allocation của từng charge bằng source charge; (ii) tổng direct + shared + unallocated khớp billing cùng currency/basis/kỳ, có cơ chế xử lý rounding residual; (iii) tag/owner mapping hợp lệ theo ngày hiệu lực, driver cùng đơn vị, không âm; nếu tổng usage = 0 thì chuyển pool sang trạng thái chưa phân bổ hoặc fallback policy được duyệt, không chia cho 0.

**7. Dự báo của kịch bản riêng:**

\[
5200/20\times30=\boxed{7800\ \mathrm{USD}}.
\]

Forecast vượt budget **7.800 − 7.100 = 700 USD**, tương đương \(700/7100\times100\%\approx\boxed{9{,}86\%}\). Dự báo tuyến tính có thể lệch do cuối tháng có đợt backfill/peak workload hoặc khoản credit/cam kết chỉ được ghi nhận theo lịch không đều. Không cộng 5.200 USD của kịch bản dự báo này vào hóa đơn 7.600 USD của câu 1.

## 10. Checklist đưa ngân sách và phân bổ chi phí vào vận hành

- [ ] **Ngân sách rõ:** owner, cost object, kỳ, tiền tệ, gross/net, amortization, taxes/discounts và người duyệt đã thống nhất?
- [ ] **Inventory đủ:** ingestion, Spark/dbt, storage, SQL/BI, network, log, catalog, backup, compute nhàn rỗi đã được xem xét?
- [ ] **Tag taxonomy:** key/value chuẩn, mapping owner–cost center, CI/IaC policy và kiểm tra coverage theo chi phí?
- [ ] **Không rò rỉ metadata:** tag/log không chứa PII, token, bí mật hay định danh có cardinality không cần thiết?
- [ ] **Đúng kỳ:** usage time, billing time, timezone, late charges và invoice adjustments có quy trình?
- [ ] **Phân bổ minh bạch:** direct, shared và unallocated được tách; driver phù hợp từng pool; fallback khi missing usage được duyệt?
- [ ] **Đối chiếu được:** mọi charge ID/version có mặt đúng một lần, tổng allocation bằng billing sau xử lý rounding?
- [ ] **Báo cáo đọc được:** actual/budget/variance/forecast, top cost driver, unallocated và coverage có owner?
- [ ] **Cảnh báo an toàn:** alert/ngưỡng liên hệ đội phụ trách; không vô tình chặn production, security logging hoặc dữ liệu chưa được bảo vệ?
- [ ] **Tối ưu có guardrail:** chi phí/run hoặc GB/event được đo cùng với freshness, quality, lineage, SLO và khả năng phục hồi?
- [ ] **Có quy trình chốt:** Finance chấp nhận cơ sở tính tiền, product owner xác nhận mapping, mọi điều chỉnh có audit/version?
- [ ] **Có vòng cải tiến:** review unallocated, idle, retry, file nhỏ, retention và cost anomaly theo nhịp DataOps?

**Ngân sách** tạo giới hạn và kỳ vọng, **nhãn tài nguyên** tạo ngôn ngữ chung để quy chủ sở hữu, còn **phân bổ chi phí** biến hóa đơn kỹ thuật thành thông tin ra quyết định của từng sản phẩm dữ liệu. Khi ba phần này được nối với usage metrics, run-level lineage, kiểm thử đối chiếu và quy trình DataOps, đội kỹ thuật có thể tối ưu hiệu năng–chi phí trên cơ sở dữ liệu đáng tin thay vì chỉ nhìn tổng số tiền cuối tháng.
