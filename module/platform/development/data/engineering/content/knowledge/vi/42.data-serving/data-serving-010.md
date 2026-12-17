# Quản lý phiên bản và ngừng hỗ trợ sản phẩm dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sản phẩm dữ liệu (data product)** với bảng vật lý, API, dashboard hoặc một lần chạy pipeline; hiểu vì sao sản phẩm dữ liệu cần danh tính, hợp đồng, chủ sở hữu và vòng đời công bố.
2. Thiết kế chiến lược **versioning** cho schema, ngữ nghĩa chỉ tiêu, giao diện truy cập, chính sách dữ liệu và phiên bản snapshot/release thực tế.
3. Phân loại thay đổi **tương thích, có điều kiện tương thích hoặc phá vỡ hợp đồng** dựa trên hành vi consumer, không chỉ dựa vào SQL chạy được.
4. Lập kế hoạch **deprecate → migrate → sunset → retire** có thông báo, thời gian chuyển đổi, kiểm thử, kiểm kê consumer và tiêu chí kết thúc rõ ràng.
5. Kết hợp data catalog, contract, lineage, usage telemetry, dbt, Spark và lakehouse để thực hiện chuyển đổi mà không công bố dữ liệu sai hoặc bỏ sót consumer.
6. Xác minh khả năng khôi phục, lịch sử phiên bản, retention và nghĩa vụ riêng tư khi ngừng hỗ trợ hoặc ngừng cung cấp một sản phẩm dữ liệu.

Bài thuộc chương **Cung cấp dữ liệu** trong module **DATA_ENGINEERING**. Trong hệ thống thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng luồng thu thập, biến đổi batch/streaming, điều phối tác vụ, bảo đảm chất lượng, theo dõi nguồn gốc dữ liệu và vận hành với dbt, Spark cùng công cụ DataOps, dữ liệu chỉ tạo giá trị khi consumer có thể **dùng ổn định theo hợp đồng**. Vì vậy việc đổi bảng hoặc viết một cột SQL mới chưa phải là hoàn thành quản lý phiên bản sản phẩm dữ liệu.

> Tình huống, ngày tháng, chỉ tiêu và SLO bên dưới là **giả định đào tạo**, không phải chính sách bắt buộc hay đặc tính mặc định của một nền tảng cụ thể.

## 1. Sản phẩm dữ liệu được phiên bản hóa là gì?

Một **sản phẩm dữ liệu** là một đơn vị dữ liệu được cung cấp với mục đích sử dụng xác định và có thể được quản trị như một sản phẩm: có người sở hữu, người tiêu thụ, giao diện, ý nghĩa, chính sách truy cập, data contract, độ mới/chất lượng cam kết, tài liệu và quy trình hỗ trợ.

Ví dụ sản phẩm `sales.daily_revenue` phục vụ:

- Dashboard tài chính đọc số liệu doanh thu ngày.
- Dịch vụ API trả báo cáo tổng hợp cho hệ thống vận hành.
- Pipeline lập kế hoạch đọc dữ liệu lịch sử.
- Job ML tính đặc trưng theo kỳ và phân khúc.

Bản vật lý của sản phẩm có thể là bảng warehouse, một tập file Parquet theo table format, view, endpoint API hoặc một tập nhiều asset. Tuy nhiên, **tên bảng vật lý không nhất thiết là danh tính sản phẩm**. Một sản phẩm có thể thay đổi cách lưu trữ mà vẫn giữ hợp đồng tiêu thụ ổn định.

| Thành phần | Ví dụ | Có ý nghĩa gì? |
| --- | --- | --- |
| Product ID | `sales.daily_revenue` | Danh tính logic ổn định |
| Product owner | `sales-data-owner` | Quyết định ý nghĩa dữ liệu và mức hỗ trợ |
| Interface | `mart.daily_revenue_v1`, API `/v1/revenue` | Điểm truy cập mà consumer sử dụng |
| Data contract | Schema, semantic definitions, freshness, uniqueness | Cam kết mà consumer dựa vào |
| Producer | dbt model, Spark job, publish workflow | Tạo dữ liệu và kiểm tra hợp đồng |
| Consumer | BI, API, finance export, ML | Hệ thống chịu tác động khi thay đổi |
| Physical dataset | Bảng Delta/Iceberg/Hudi hoặc warehouse relation | Nơi lưu trữ cụ thể |
| Release/snapshot | `revenue-snapshot-000125` | Phiên bản dữ liệu thực tế được công bố |

**Điểm quan trọng:** Không nên công bố “v2” chỉ vì đã tạo một bảng vật lý mới. Nếu contract, ngữ nghĩa và consumer vẫn như cũ, đó có thể chỉ là thay đổi triển khai. Ngược lại, việc giữ nguyên tên `daily_revenue` nhưng đổi cách tính doanh thu từ gộp sang ròng có thể là **thay đổi phá vỡ hợp đồng**.

### 1.1. Ai chịu trách nhiệm?

- **Product/data owner:** xác định mục đích, ngữ nghĩa chỉ tiêu, phạm vi hỗ trợ và quyết định version/sunset.
- **Data Engineering:** quản lý pipeline, schema, tương thích, release, lineage, kiểm thử và vận hành chuyển đổi.
- **Consumer owner:** xác nhận các phụ thuộc, cập nhật mã/truy vấn và thực hiện kiểm thử chấp nhận.
- **Platform/security/governance:** kiểm soát catalog, quyền truy cập, retention, độ tin cậy, giám sát và điều kiện ngừng cung cấp.
- **Đầu mối tuân thủ/chính sách:** được tham vấn nếu thay đổi ảnh hưởng retention, dữ liệu cá nhân, quyền truy cập hoặc nghĩa vụ cung cấp.

Một quyết định ngừng hỗ trợ cần có người **Accountable** được chỉ định; không nên chỉ dựa vào việc nhóm kỹ thuật thấy “không còn ai dùng bảng”.

## 2. Phân biệt những lớp phiên bản khác nhau

Từ “version” dễ gây hiểu nhầm vì một sản phẩm dữ liệu có **nhiều trục thay đổi**.

| Loại phiên bản | Ví dụ | Trả lời câu hỏi | Có làm đổi hợp đồng consumer? |
| --- | --- | --- | --- |
| **Product contract version** | `2.0.0` | Consumer được bảo đảm schema, ngữ nghĩa, freshness nào? | Có thể, đặc biệt với major version |
| **Schema version** | `schema-8` | Tên cột, kiểu, nullability, ràng buộc nào đang áp dụng? | Có thể |
| **Semantic definition version** | `revenue-definition-2` | “Doanh thu” được tính theo quy tắc nào? | Có thể dù schema không đổi |
| **Interface/API version** | `/api/revenue/v2` | Người dùng gọi endpoint/view nào? | Có, ở tầng truy cập |
| **Producer code version** | `git:93fa2d4` | Mã dbt/Spark nào tạo dữ liệu? | Không nhất thiết |
| **Physical table snapshot** | `snapshot-000125` | Dữ liệu cụ thể tại commit nào? | Không nhất thiết |
| **Data release version** | `revenue-2027-02-01-r3` | Bộ dữ liệu nào đã được kiểm tra và publish? | Không nhất thiết |
| **Policy version** | `privacy-policy-1.4` | Phạm vi sử dụng, retention/quyền truy cập nào áp dụng? | Có thể ảnh hưởng khả năng dùng |

Ví dụ producer code cập nhật để tối ưu Spark join nhưng **giữ nguyên kết quả đầu ra, contract và giao diện**: có thể tăng code version và snapshot ID mà không tạo product major version. Tuy nhiên, nếu tối ưu làm thay đổi quy tắc rounding hoặc timezone mà consumer dựa vào, cần đánh giá ảnh hưởng **ngữ nghĩa** ngay cả khi schema vẫn y hệt.

### 2.1. Không dùng snapshot làm thay thế contract version

Một bảng lakehouse có thể có hàng nghìn commit/snapshot trong tháng. Các snapshot này giúp:

- Truy vết dữ liệu đã đọc và ghi tại từng lần chạy.
- So sánh trước/sau một lần cập nhật hoặc backfill.
- Hỗ trợ rollback hoặc time travel trong phạm vi retention.
- Gắn bản dữ liệu với job, code revision và kiểm tra chất lượng.

Nhưng snapshot ID **không nói cho consumer biết** rằng trường `gross_revenue_vnd` đã được đổi nghĩa, trường nào không còn và view `v1` còn được hỗ trợ đến khi nào. Những việc này thuộc **contract, tài liệu và chính sách phiên bản**.

### 2.2. SemVer là quy ước hữu ích, không phải luật tự động

Một nhóm có thể dùng cách đặt `MAJOR.MINOR.PATCH`:

- **MAJOR:** thay đổi không tương thích với consumer được hỗ trợ, ví dụ đổi ngữ nghĩa chỉ tiêu hoặc loại bỏ cột bắt buộc.
- **MINOR:** bổ sung khả năng tương thích theo hợp đồng, ví dụ thêm trường tùy chọn được consumer cho phép.
- **PATCH:** sửa lỗi/điều chỉnh nội bộ không phá vỡ hợp đồng và giữ đúng nghĩa đã công bố.

Dù vậy, đây là **quy ước quản trị**. Thêm cột nullable có thể là minor đối với consumer cho phép trường bổ sung, nhưng có thể làm vỡ decoder strict-schema hoặc xử lý `SELECT *` theo vị trí. Sửa một lỗi tính toán có thể thay đổi số liệu quá khứ và cần thông báo/đối soát, dù về mặt mục đích là sửa cho đúng. **Phải kiểm thử hành vi consumer**, không chỉ nhìn nhãn phiên bản.

## 3. Tình huống xuyên suốt: `sales.daily_revenue` v1 và v2

Giả sử sản phẩm `sales.daily_revenue` hiện có contract v1:

- Grain: mỗi `business_date` × `sales_channel` một dòng.
- `business_date`: ngày nghiệp vụ theo múi giờ `Asia/Ho_Chi_Minh`.
- `gross_paid_vnd`: tổng thanh toán đã quyết toán trong ngày, **chưa trừ hoàn tiền**.
- `paid_order_count`: số đơn duy nhất có thanh toán đã quyết toán.
- Freshness: dữ liệu của ngày D được công bố trước **07:00 ngày D+1** theo múi giờ nói trên.
- Consumer: dashboard tài chính, báo cáo vận hành, export đối tác và mô hình dự báo.

Nhóm nghiệp vụ muốn **v2** vì thay đổi định nghĩa chỉ tiêu chính:

- `net_revenue_vnd` = số tiền thanh toán đã quyết toán **trừ tổng hoàn tiền được ghi nhận trong phạm vi ngày nghiệp vụ đã được quyết định**.
- Bổ sung `refund_amount_vnd` và `revenue_definition_version`.
- Tiếp tục cung cấp `paid_order_count` nếu định nghĩa đếm không đổi.
- Tài liệu phải chỉ rõ **thời điểm quy thuộc hoàn tiền** (theo ngày hoàn hay ngày đơn gốc), làm tròn và cách xử lý hoàn nhiều lần. Không tự chọn mà thiếu quyết định của product/data owner.

Để tránh nhập nhằng, bài giả định đã có quyết định: **hoàn tiền được quy thuộc theo `refund_effective_business_date`**, riêng khỏi ngày thanh toán gốc; v2 tổng hợp theo chính ngày hiệu lực của từng sự kiện thanh toán/hoàn tiền. Nếu cần so số liệu v1 và v2, phải đối chiếu từng thành phần trên **cùng ngày nghiệp vụ và cùng nguyên tắc thời gian**, không chỉ lấy một cột đổi tên.

### 3.1. Ví dụ số liệu

Trong ngày `2027-02-01`, kênh `WEB` có:

| Loại sự kiện | Giá trị giả định |
| --- | ---: |
| Thanh toán đã quyết toán, không trùng giao dịch | 500.000 VND |
| Hoàn tiền hiệu lực trong cùng ngày | 100.000 VND |
| Số đơn thanh toán duy nhất | 3 |

Theo giả định ở trên:

- v1: `gross_paid_vnd = 500000`, `paid_order_count = 3`.
- v2: `net_revenue_vnd = 500000 - 100000 = 400000`, `refund_amount_vnd = 100000`.

Đây không phải thay đổi tên trường đơn thuần. Hai metric có **ngữ nghĩa khác nhau**, nên không được tạo v1 bằng cách đổi tên `net_revenue_vnd` sang `gross_paid_vnd`: việc đó làm v1 trả số sai. Trong giai đoạn chuyển đổi, phải duy trì logic v1 thực sự hoặc cung cấp một dữ liệu thành phần có thể tái dựng **đúng định nghĩa v1**.

### 3.2. Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
    PA["raw.payments"] --> SP["Spark chuẩn hóa<br/>silver.payment_events"]
    RF["raw.refunds"] --> SP
    SP --> V1["dbt model v1<br/>mart.daily_revenue_v1"]
    SP --> V2["dbt model v2<br/>mart.daily_revenue_v2"]
    V1 --> BI["Dashboard Finance v1"]
    V1 --> EXP["Partner export v1"]
    V2 --> API["Reporting API v2"]
    V2 --> ML["Forecast pipeline v2"]
    V1 -. "deprecation / migration" .-> V2
~~~

Đồ thị mô tả thiết kế mục tiêu, không mặc nhiên là lineage thực tế đã thu thập được. Cần đối chiếu thêm query history, notebook, file export, API gateway, BI và các consumer không hiện trong catalog.

## 4. Phân loại tính tương thích trước khi quyết định version

Tính tương thích có nhiều chiều:

- **Backward compatibility:** consumer cũ vẫn dùng được sản phẩm mới theo các giả định hợp đồng cũ.
- **Forward compatibility:** consumer mới có thể xử lý dữ liệu/contract cũ trong phạm vi đã thiết kế.
- **Schema compatibility:** tên, kiểu, nullability, ràng buộc và hình dạng dữ liệu.
- **Semantic compatibility:** ý nghĩa, grain, quy tắc tính, timezone, xử lý null/duplicate.
- **Operational compatibility:** freshness, availability, authorization, retention, latency, quota và cách dùng.
- **Historical consistency:** dữ liệu quá khứ có được tính lại theo định nghĩa mới không, và người dùng phân biệt phiên bản lịch sử thế nào?

| Thay đổi | Đánh giá ban đầu | Bằng chứng phải kiểm tra |
| --- | --- | --- |
| Thêm cột nullable vào view, consumer select theo tên | Thường có thể tương thích | Consumer strict schema, wildcard, serialization |
| Đổi `INT` thành `BIGINT` | Có điều kiện | Kiểu client, overflow, ORM/BI, serialization |
| Đổi `DECIMAL(12,2)` thành `FLOAT` | Rủi ro phá vỡ cao | Sai số tiền tệ, rounding, kiểm thử tài chính |
| Đổi grain từ ngày-kênh sang ngày-kênh-khu vực | Phá vỡ với consumer cũ | Số dòng/khóa và logic aggregate downstream |
| Loại bỏ hoặc đổi tên cột bắt buộc | Thường phá vỡ | Query, API response, schema registry |
| Giữ tên `revenue_vnd` nhưng đổi từ gross sang net | **Phá vỡ về ngữ nghĩa** | Data contract, dashboards, đối soát nghiệp vụ |
| Đổi múi giờ tính `business_date` | Phá vỡ hoặc cần migration | Cắt ngày, độ mới, backfill |
| Thay file Parquet bằng table format khác nhưng giữ view contract | Có thể trong suốt | Consumer có đọc trực tiếp physical path không? |
| Giảm retention từ 365 xuống 90 ngày | Có thể phá vỡ vận hành | Consumer historical queries, nghĩa vụ riêng tư, hợp đồng |
| Thêm yêu cầu xác thực/giảm quyền truy cập | Có thể ảnh hưởng sử dụng | Access policy, clients, kế hoạch cấp quyền |

**Nguyên tắc ra quyết định:** nếu không thể chứng minh consumer nằm trong phạm vi hỗ trợ vẫn hoạt động đúng, không âm thầm đổi contract hiện hành. Hãy tạo interface mới, chạy song song hoặc thực hiện migration có phối hợp.

### 4.1. Contract tests cần kiểm tra điều gì?

Một bộ kiểm tra không chỉ so danh sách cột:

1. **Structure:** schema, kiểu, nullability, enum và cột khóa.
2. **Grain/invariants:** tính duy nhất của `(business_date, sales_channel)`, không có bản ghi nhiều grain ngoài dự kiến.
3. **Semantics:** kiểm tra gross, refunds và net với các fixture đã biết.
4. **Time:** timezone, ranh giới ngày, sự kiện đến muộn, hoàn tiền qua ngày.
5. **History:** quy tắc backfill và chỉ tiêu được tính lại.
6. **Serving:** freshness, quyền xem, latency, hợp đồng API và format export.
7. **Consumer:** SQL/dashboard/SDK/model downstream vẫn tương thích trong phiên bản được hỗ trợ.

Một phép `COUNT(*)` khớp không đủ để chứng minh metric đúng. Với v1/v2 có ý nghĩa khác nhau, so sánh giá trị cần dựa trên **đẳng thức nghiệp vụ đã được phê duyệt** như `net = gross - refund`, không đòi net phải bằng gross.

## 5. Công bố contract và thông tin phiên bản rõ ràng

Một data product nên có **metadata có thể tra cứu**, gắn contract version, đường dẫn access và trạng thái vòng đời.

Ví dụ mô tả **giả định**:

~~~yaml
product_id: sales.daily_revenue
owner: sales-data-owner
description: Daily revenue by business date and sales channel
catalog_namespace: sales
status: ACTIVE
contract:
  version: "2.0.0"
  schema_version: "schema-12"
  semantic_version: "revenue-definition-2"
  grain:
    - business_date
    - sales_channel
  business_timezone: Asia/Ho_Chi_Minh
  columns:
    - name: business_date
      type: DATE
      required: true
    - name: sales_channel
      type: STRING
      required: true
    - name: net_revenue_vnd
      type: DECIMAL(20, 0)
      required: true
    - name: refund_amount_vnd
      type: DECIMAL(20, 0)
      required: true
    - name: paid_order_count
      type: BIGINT
      required: true
freshness:
  statement: "Day D published by 07:00 on day D+1"
  timezone: Asia/Ho_Chi_Minh
interface:
  relation: mart.daily_revenue_v2
  status: ACTIVE
  support_contact: sales-data-support
legacy:
  contract_version: "1.0.0"
  relation: mart.daily_revenue_v1
  status: DEPRECATED
  planned_sunset_date: "2027-05-31"
~~~

Đây là **schema minh họa**, không phải định dạng YAML chuẩn của mọi công cụ. Loại `DECIMAL(20,0)` phù hợp đơn vị đồng VND không có phần lẻ trong bài; nếu sản phẩm xử lý ngoại tệ hoặc đơn vị nhỏ hơn, cần quy ước precision/scale và currency rõ ràng.

Trường `status: ACTIVE` cho v2 và `legacy.status: DEPRECATED` của v1 là trạng thái **mô phỏng một giai đoạn chuyển đổi**. Ngày sunset chỉ có hiệu lực nếu được owner phê duyệt và thông báo chính thức.

### 5.1. Ví dụ ma trận phiên bản

| Phiên bản | Interface | Định nghĩa doanh thu | Trạng thái giả định | Hạn hỗ trợ |
| --- | --- | --- | --- | --- |
| `1.0.0` | `mart.daily_revenue_v1` | Gross paid | `DEPRECATED` | Dự kiến đến 2027-05-31 |
| `2.0.0` | `mart.daily_revenue_v2` | Net = gross - refund | `ACTIVE` | Chưa định sunset |
| `2.0.1` | Chưa phát hành | Bản vá không đổi contract | `PROPOSED` | Chưa xác định |

**Tránh tái sử dụng cùng số version cho ý nghĩa khác nhau**. Nếu v1 đã được công bố dưới định nghĩa gross, không nên âm thầm thay dữ liệu của cùng contract thành net; việc “sửa” khiến người dùng không thể diễn giải chuỗi thời gian hoặc tái lập báo cáo.

### 5.2. Release manifest gắn phiên bản hợp đồng với snapshot

Để truy vết một lần công bố có thể sử dụng:

~~~json
{
  "product_id": "sales.daily_revenue",
  "contract_version": "2.0.0",
  "data_release_id": "daily-revenue-v2-20270201-r1",
  "producer_code_revision": "git:93fa2d4",
  "producer_run_id": "run-20270202-0545",
  "published_at_utc": "2027-02-02T00:00:00Z",
  "output": {
    "dataset_id": "mart.daily_revenue_v2",
    "snapshot_id": "revenue-v2-s125",
    "business_date": "2027-02-01"
  },
  "quality_gate": "PASS",
  "status": "PUBLISHED"
}
~~~

Manifest cũng là **mô hình ví dụ**. `published_at_utc` ở đây tương ứng 07:00 theo múi giờ `Asia/Ho_Chi_Minh` vào ngày 2027-02-02, sát mốc cam kết. Cần lấy timestamp xác nhận publish thực tế, không tự đặt bằng thời điểm scheduler bắt đầu.

Một bản release phải cho biết **đã dùng input snapshot nào**, thực thi theo code/contract nào và dữ liệu đã vượt những quality gates nào. Tùy mức tuân thủ có thể cần thêm metadata chính sách, SLA, owner xác nhận và tham chiếu bằng chứng.

## 6. Thiết kế migration kiểu expand → migrate → deprecate → retire

Không nên thay thẳng v1 bằng v2 vào một thời điểm duy nhất khi còn consumer chưa chuyển. Phương án an toàn thường là **mở rộng khả năng trước rồi mới thu hẹp**.

~~~mermaid
flowchart LR
    A["DISCOVER<br/>kiểm kê consumer"] --> B["EXPAND<br/>tạo v2 song song"]
    B --> C["VALIDATE<br/>contract và đối soát"]
    C --> D["MIGRATE<br/>chuyển consumer theo đợt"]
    D --> E["DEPRECATE<br/>cảnh báo v1 có ngày sunset"]
    E --> F["SUNSET<br/>kết thúc phục vụ v1"]
    F --> G["RETIRE<br/>dọn hạ tầng theo retention"]
~~~

Trong nhiều tổ chức, việc **thông báo deprecation** diễn ra ngay khi v2 xuất hiện, nên các bước thực tế có thể chồng lấn. Điều quan trọng không phải thứ tự chữ trên sơ đồ mà là các **điều kiện ra/vào giai đoạn** đã được thống nhất.

### 6.1. Giai đoạn DISCOVER — biết chính xác ai đang dùng v1

- Từ catalog và data lineage: tìm dataset, dashboard, model dbt, job Spark, feature store, báo cáo và API phụ thuộc.
- Từ **usage telemetry**: query history, logs, số lần đọc, identity/service account, traffic endpoint, lưu lượng export.
- Từ owner: xác nhận consumer trực tiếp/gián tiếp và người phụ trách thay đổi.
- Từ data contract/access policy: biết nhóm người dùng đã được cam kết hỗ trợ và ràng buộc riêng.
- Với consumer ngoài hệ thống: cần hỏi owner quan hệ đối tác, không thể chỉ dựa vào log nội bộ.

**Không có lượt đọc trong 30 ngày không chứng minh một sản phẩm đã hết người dùng.** Các báo cáo cuối quý, job khôi phục sự cố, dùng cho kiểm toán hoặc script chạy thủ công có thể vắng mặt trong cửa sổ ngắn. Gắn mức độ tin cậy với từng bằng chứng.

### 6.2. Giai đoạn EXPAND — v2 được tạo nhưng chưa thay thế v1

- Giữ v1 hoạt động đúng contract hiện tại.
- Tạo `mart.daily_revenue_v2` và chất lượng/semantics riêng, xây mới hoặc mở rộng pipeline upstream theo cách không phá v1.
- Ghi riêng producer code version và data contract v2.
- Dùng input snapshots tương đương để test gross/refund/net, tính đúng đắn ngày nghiệp vụ và late events.
- Cấp quyền mới theo nguyên tắc tối thiểu; tránh mở v2 rộng hơn chính sách vì muốn thử nhanh.
- Tách staging, workspace và bảng shadow khỏi đường đọc production.

Đối với một thay đổi lớn, phải quyết định **v1 và v2 có cùng retention/historical coverage không**. v2 mới từ hôm nay nhưng consumer cần báo cáo cả năm trước sẽ đòi hỏi backfill có kiểm soát và tài liệu phạm vi dữ liệu.

### 6.3. Giai đoạn MIGRATE — chuyển consumer và so sánh

Kế hoạch chuyển đổi cho từng consumer cần chỉ rõ:

1. Owner và cách liên hệ.
2. Query/endpoint/SDK, schema và semantic assumptions đang dùng.
3. Thay đổi bắt buộc, version đích và deadline.
4. Cần backfill hay thay dashboard lịch sử không?
5. Kiểm thử consumer acceptance, đối soát chỉ tiêu, cách rollback.
6. Thời điểm cắt sang v2 và bằng chứng đã sử dụng phiên bản mới.

Với dashboard tài chính, việc đổi cột `gross_paid_vnd` sang `net_revenue_vnd` không chỉ là thay field trong BI: phải đổi **nhãn KPI, mô tả, logic so sánh, kiểm soát lịch sử và thông báo cho người đọc**. Nếu dashboard cũ cần chỉ tiêu gross thì có thể giữ cả gross và net trong v2 theo thiết kế được phê duyệt, nhưng phải tránh nhập nhằng.

### 6.4. Giai đoạn DEPRECATE — còn phục vụ nhưng không khuyến khích dùng mới

Một phiên bản **DEPRECATED** thường:

- Vẫn đáp ứng các điều kiện hỗ trợ đã công bố trong thời gian chuyển đổi.
- Không được dùng cho consumer mới trừ ngoại lệ được phê duyệt.
- Có thông báo, lịch sunset, đường dẫn migration, owner và chính sách hỗ trợ/sửa lỗi rõ ràng.
- Có theo dõi lượt dùng còn lại và rủi ro nếu ngừng.
- Có kênh yêu cầu gia hạn và cơ chế phê duyệt; gia hạn không nên là trạng thái mơ hồ kéo dài vô hạn.

**Deprecated khác với broken.** Đánh dấu v1 deprecated không đồng nghĩa được phép ngừng chạy chất lượng hoặc âm thầm tăng thời gian trễ trước ngày sunset đã cam kết.

### 6.5. Giai đoạn SUNSET và RETIRE

- **Sunset:** ngày phiên bản v1 **không còn được phục vụ/hỗ trợ** theo thông báo. Cần xác định rõ hành vi thực tế: endpoint ngừng hoạt động, view bị thu hồi, quyền bị hạn chế, redirect/compatibility layer, hoặc kết thúc SLA. Không mặc nhiên chọn trả lỗi mà không thông báo consumer.
- **Retire:** gỡ bỏ những resource/pipeline/data copies không còn cần thiết theo kế hoạch, sau khi xem xét **retention, phục hồi, kiểm toán, chính sách riêng tư và phụ thuộc chưa hoàn tất**.

Sunset **không tự động có nghĩa mọi byte dữ liệu phải xóa ngay**. Dữ liệu lịch sử có thể còn được giữ vì yêu cầu kiểm toán hoặc snapshot/time travel theo chính sách. Ngược lại, không được giữ bản sao PII vô thời hạn chỉ vì “để đề phòng rollback”. Tách **ngừng phục vụ** khỏi **xử lý lưu trữ/xóa dữ liệu**.

## 7. Ví dụ kỹ thuật với dbt, SQL và lakehouse

### 7.1. Giữ hai giao diện có ngữ nghĩa riêng

Một cách đơn giản để tách rõ ràng là **tạo hai relation chính thức**. SQL minh họa dưới giả định có bảng sự kiện chuẩn hóa `silver.payment_events` với các cột:

- `event_id`: duy nhất cho từng nghiệp vụ.
- `event_type`: `SETTLEMENT` hoặc `REFUND`.
- `amount_vnd`: trị tuyệt đối không âm, kiểu số chính xác.
- `effective_business_date`, `sales_channel`.
- `order_id` cho đếm đơn có settlement.

**Chú ý:** đây chỉ là bộ dữ liệu giả định của bài; nếu thực tế có chargeback, đa tiền tệ, sửa giao dịch, timezone hoặc refund nhiều bước thì cần định nghĩa bổ sung từ data owner.

~~~sql
-- Minh họa SQL chuẩn hóa theo ngày và kênh; không phụ thuộc một engine.
-- Giả định event_id đã được dedup và amount_vnd không âm.
WITH daily_components AS (
    SELECT
        effective_business_date AS business_date,
        sales_channel,
        SUM(
            CASE WHEN event_type = 'SETTLEMENT' THEN amount_vnd ELSE 0 END
        ) AS gross_paid_vnd,
        SUM(
            CASE WHEN event_type = 'REFUND' THEN amount_vnd ELSE 0 END
        ) AS refund_amount_vnd,
        COUNT(DISTINCT CASE
            WHEN event_type = 'SETTLEMENT' THEN order_id
            ELSE NULL
        END) AS paid_order_count
    FROM silver.payment_events
    WHERE event_type IN ('SETTLEMENT', 'REFUND')
    GROUP BY effective_business_date, sales_channel
)
SELECT
    business_date,
    sales_channel,
    gross_paid_vnd,
    refund_amount_vnd,
    gross_paid_vnd - refund_amount_vnd AS net_revenue_vnd,
    paid_order_count
FROM daily_components;
~~~

Có thể đặt kết quả vào một **bảng thành phần đã kiểm tra**, sau đó tạo các view theo contract:

~~~sql
-- Hai giao diện logic riêng; câu lệnh tạo view phụ thuộc engine.
CREATE VIEW mart.daily_revenue_v1 AS
SELECT
    business_date,
    sales_channel,
    gross_paid_vnd,
    paid_order_count
FROM mart.daily_revenue_components_published;

CREATE VIEW mart.daily_revenue_v2 AS
SELECT
    business_date,
    sales_channel,
    net_revenue_vnd,
    refund_amount_vnd,
    paid_order_count
FROM mart.daily_revenue_components_published;
~~~

Đoạn view trên là mẫu **chỉ dùng nếu bảng thành phần thật sự chứa dữ liệu đã được kiểm tra và công bố**, không để consumer nhìn thấy bản staging chưa hoàn tất. Mẫu này cũng giả định cả hai contract v1/v2 dùng cùng grain, ngày nghiệp vụ và dimension; nếu quy tắc v1 khác ngày quy thuộc sự kiện, không được tái dựng nó bằng view đơn giản từ dữ liệu đã bị thay nghĩa.

Có thể dùng dbt models tương ứng, kiểm tra `unique` trên khóa ghép và test bất biến `net = gross - refund`. Data contract và tests phải được khai báo/bảo trì riêng với SQL vật lý; một lần `dbt build` chạy xanh không đồng nghĩa toàn bộ nhiều model đã **được publish nguyên tử**. Chọn release/publish gate theo khả năng warehouse/lakehouse thực tế.

### 7.2. Kiểm thử nghĩa KPI với dbt

Một singular test minh họa trên bảng thành phần (câu truy vấn trả **0 dòng lỗi**):

~~~sql
-- tests/revenue_arithmetic_consistency.sql
SELECT
    business_date,
    sales_channel
FROM {{ ref('daily_revenue_components') }}
WHERE net_revenue_vnd <> gross_paid_vnd - refund_amount_vnd
   OR net_revenue_vnd IS NULL
   OR gross_paid_vnd IS NULL
   OR refund_amount_vnd IS NULL;
~~~

Cần test thêm uniqueness theo `(business_date, sales_channel)`, dữ liệu input trùng, negative values và đối soát tổng tiền theo ngày. Trong thực tế, nếu doanh thu âm hợp lệ sau hoàn tiền, **không cấm `net_revenue_vnd < 0` một cách tùy tiện**.

Với chuyển đổi v1/v2, test “gross bằng net” sẽ thất bại một cách đúng đắn; cần **test sự khác biệt có nguyên nhân**. Đối soát ví dụ:

~~~sql
SELECT
    business_date,
    sales_channel,
    gross_paid_vnd,
    refund_amount_vnd,
    net_revenue_vnd,
    gross_paid_vnd - refund_amount_vnd - net_revenue_vnd
        AS reconciliation_delta
FROM mart.daily_revenue_components_published
WHERE business_date = DATE '2027-02-01';
~~~

Trong hợp đồng giả định, `reconciliation_delta` phải bằng 0; với các kiểu số xấp xỉ cần dùng chính sách sai số/rounding được phê duyệt thay vì so trực tiếp kiểu floating point.

### 7.3. Phân biệt version của bảng lakehouse với version product

Một commit `mart.daily_revenue_v2` mới trong Delta/Iceberg/Hudi có thể cập nhật dữ liệu của nhiều ngày mà **không đổi contract v2**. Lưu metadata kiểu:

~~~text
product_id                sales.daily_revenue
contract_version          2.0.0
physical_dataset          mart.daily_revenue_v2
run_id                    run-20270202-0545
source_snapshots          payments-s88, refunds-s21
producer_code_revision    git:93fa2d4
output_snapshot           revenue-v2-s125
quality_gate              PASS
publish_state             PUBLISHED
~~~

Nếu v2 là sản phẩm gồm **nhiều bảng**, commit nguyên tử từng bảng không tự tạo atomic publication cả bộ. Cần thiết kế **release manifest** hoặc cơ chế khác cho consumer đọc các snapshot cùng bản release đã được xác nhận. Nếu có timeout khi cập nhật con trỏ release, đối chiếu trạng thái commit trước retry; không tự publish lần nữa rồi tạo bản trùng.

### 7.4. Tác động tới Spark và streaming

Nếu producer dùng Spark batch:

- Pin input snapshot/partition cho mỗi run khi cần tái lập kết quả.
- Tránh ghi đè trực tiếp `v1` bằng dữ liệu v2.
- Kiểm soát retry, backfill và checkpoint/snapshot output.
- Truy dấu schema version và code revision trong log/run manifest.
- Nếu v1 và v2 chia sẻ cùng nguồn, tính chi phí xử lý kép và khả năng tái sử dụng bảng thành phần.

Nếu producer là streaming:

- Schema evolution của message không đồng nghĩa với đổi product contract.
- Dùng registry/compatibility rules phù hợp cho stream contract, nhưng còn phải kiểm tra ngữ nghĩa dữ liệu.
- State store/checkpoint và sink có thể không tương thích khi đổi schema; cần migration hoặc shadow query có kiểm soát.
- Không chạy hai consumer streaming cùng ghi một sink mà thiếu idempotency/namespace; tránh double side effects.
- Khi sunset stream v1, ghi rõ endpoint/topic/version nào ngừng, offset retention nào còn và consumer nào đã nâng cấp.

## 8. Lập kế hoạch thông báo và thời hạn ngừng hỗ trợ

Không có một số ngày deprecation cố định phù hợp cho mọi sản phẩm. Kế hoạch phải dựa trên **chu kỳ consumer, mức criticality, hợp đồng hỗ trợ, phụ thuộc bên ngoài và khả năng migration**.

Ví dụ **lịch giả định cho v1 → v2**:

| Mốc | Thời gian minh họa | Việc cần hoàn thành |
| --- | --- | --- |
| Quyết định thay đổi/contract v2 | 2027-02-01 | Data owner duyệt ngữ nghĩa, schema, SLO |
| v2 có sẵn để test | 2027-02-15 | Bảng/view, tài liệu, dữ liệu lịch sử, quality gates |
| Thông báo deprecation v1 | 2027-03-01 | Gửi owner, migration guide, ngày sunset dự kiến |
| Đánh giá tiến độ consumer | 2027-04-01 | Báo cáo usage, blockers, xác nhận consumer |
| Kiểm tra readiness cuối | 2027-05-15 | Tất cả consumer trọng yếu đã chuyển hoặc có ngoại lệ |
| Sunset v1 dự kiến | 2027-05-31 | Ngừng phục vụ theo quyết định đã phê duyệt |
| Retire resource không cần thiết | Sau sunset, theo policy | Bảo vệ/xóa dữ liệu và hạ tầng đúng retention |

Lịch này chỉ là ví dụ; một consumer chạy theo quý có thể cần cửa sổ dài hơn. Một sản phẩm chỉ dùng nội bộ và có giao diện tự động kiểm thử có thể chuyển nhanh hơn nếu đủ phê duyệt.

### 8.1. Nội dung thông báo deprecation tối thiểu

Thông báo cần trả lời:

- **Cái gì thay đổi?** Product ID, version hiện tại/mới, contract diff và **semantic diff**.
- **Vì sao?** Lý do nghiệp vụ, chất lượng, bảo mật hoặc hiệu năng.
- **Ai bị ảnh hưởng?** Danh sách interface/consumer và dashboard/job đã biết.
- **Khi nào?** Ngày v2 sẵn sàng, bắt đầu deprecation, sunset dự kiến, lịch nhắc.
- **Phải làm gì?** Query/API migration, cách xác minh số liệu, backfill, quyền truy cập.
- **Hỗ trợ ở đâu?** Owner, ticket channel, deadline phản hồi, ngoại lệ.
- **Điều gì sẽ xảy ra sau sunset?** Đường truy cập v1 ngừng, read-only hay bị thu hồi — phải ghi chính xác.
- **Rollback thế nào?** Trường hợp được phép quay lại v1 và điều kiện tương thích.

Một thông báo tốt còn có **ví dụ trước/sau** và hướng xử lý logic, không chỉ một link tài liệu. Với v1 gross và v2 net, phải giải thích rằng số liệu khác nhau là **thay đổi có chủ ý**, không phải hồi quy cần “fix cho bằng nhau”.

### 8.2. Ma trận consumer và tiến độ chuyển đổi

| Consumer giả định | Hiện dùng | Chủ sở hữu | Mức ưu tiên | Trạng thái |
| --- | --- | --- | --- | --- |
| `finance_daily_dashboard` | v1 | Finance BI owner | Cao | Đang đối soát v2 |
| `operations_reporting_api` | v1 | API owner | Cao | Đã test v2 |
| `partner_monthly_export` | v1 | Partnership owner | Cao | Chờ xác nhận đối tác |
| `forecast_feature_job` | v2 | ML owner | Trung bình | Hoàn thành |
| `ad_hoc_analysis` | Chưa rõ | Analytics lead | Chưa xác định | Cần kiểm tra usage |

Mỗi consumer phải có trạng thái **đúng thực tế**: `MIGRATED_VERIFIED`, `IN_PROGRESS`, `PENDING_EXTERNAL_ACK`, `BLOCKED`, `EXCEPTION_APPROVED` hoặc `UNKNOWN`. Chỉ việc không thấy query v1 trong một tuần chưa phải `MIGRATED_VERIFIED`.

## 9. Đánh giá tác động bằng lineage và usage telemetry

Cần kết hợp hai nguồn thông tin:

**Lineage** trả lời *sản phẩm này có thể ảnh hưởng những gì?* Ví dụ `mart.daily_revenue_v1` cấp dữ liệu cho `finance_report` và `partner_export`.

**Usage telemetry** trả lời *ai thực sự đang dùng, tần suất và gần đây đến mức nào?* Ví dụ service account của đối tác chỉ đọc vào ngày cuối tháng.

### 9.1. Bảng bằng chứng tối thiểu

| Tài sản/consumer | Lineage | Usage 90 ngày | Rủi ro | Hành động |
| --- | --- | --- | --- | --- |
| Finance dashboard | Có cạnh trực tiếp | Hằng ngày | Cao | Bắt buộc acceptance sign-off |
| API reporting | Có cạnh trực tiếp | Hằng giờ | Cao | Contract/API tests và canary |
| Partner export | Có cạnh trực tiếp | Một lần/tháng | Cao | Phối hợp đối tác, xác nhận riêng |
| Forecast feature | Dùng v2 | Hằng ngày | Thấp đối với sunset v1 | Xác minh không còn đường v1 |
| Query ad hoc | Chưa có cạnh | Hai lần trong 90 ngày | Chưa rõ | Tìm owner, đánh giá nhu cầu |

Không nên chỉ xếp hạng bằng số lần đọc. Một job thuế/cuối năm chạy ít nhưng có rủi ro cao hơn dashboard thử nghiệm chạy mỗi phút.

### 9.2. Tín hiệu dữ liệu có thể lấy từ đâu?

- **Warehouse query history:** relation nào được tham chiếu; cần xét view expansion, prepared SQL, cache và danh tính service account chia sẻ.
- **Catalog/lineage:** consumer/dataset phụ thuộc tĩnh hoặc theo run; có thể thiếu truy vấn SQL động.
- **Scheduler/CI:** job nào có config trỏ v1, tần suất theo lịch và các job lâu không chạy.
- **BI/API logs:** dashboard và endpoint thực tế, owner, traffic, SDK version.
- **Object storage access logs:** consumer đọc file/export ngoài warehouse, nếu bật logging đúng phạm vi.
- **Hợp đồng và business owner:** đối tác nhận dữ liệu theo quy trình thủ công, yêu cầu audit, các consumer ngoại tuyến.

**Ranh giới bảo mật:** tránh ghi raw query chứa literal PII hoặc token vào báo cáo migration. Nên gắn consumer ID, asset, số lượt và cửa sổ thời gian theo quyền truy cập đã được duyệt.

### 9.3. Ví dụ SQL tìm consumer v1

Giả sử có bảng telemetry đã chuẩn hóa `observability.data_product_usage` với `product_id`, `contract_version`, `consumer_id`, `accessed_at_utc` và `access_count`; đây là **schema ví dụ**, không phải bảng có sẵn của một công cụ.

~~~sql
SELECT
    consumer_id,
    MAX(accessed_at_utc) AS last_observed_access_utc,
    SUM(access_count) AS observed_reads
FROM observability.data_product_usage
WHERE product_id = 'sales.daily_revenue'
  AND contract_version = '1.0.0'
  AND accessed_at_utc >= TIMESTAMP '2027-02-01 00:00:00'
  AND accessed_at_utc <  TIMESTAMP '2027-05-01 00:00:00'
GROUP BY consumer_id
ORDER BY observed_reads DESC;
~~~

Số lần đọc ghi nhận **chỉ có ý nghĩa trong phạm vi telemetry đã instrument**. Nếu không có `contract_version` ở log, cần xác minh mapping relation/endpoint với version trước khi đếm. Truy vấn không phát hiện được consumer sao chép dữ liệu ra file rồi dùng offline. Một kết quả trống chỉ chứng minh **không quan sát thấy truy cập qua kênh đo này trong cửa sổ này**.

## 10. Kiểm thử, công bố và điều kiện chuyển đổi an toàn

### 10.1. Test matrix trước khi đưa v2 vào phục vụ

| Kiểm tra | Mục đích | Điều kiện đạt |
| --- | --- | --- |
| Schema v2 | Đúng cột/kiểu/nullability | Đạt contract v2 |
| Grain | Một dòng mỗi ngày-kênh | Unique key đạt |
| Gross/refund/net | Ngữ nghĩa được phê duyệt | `net = gross - refund` trong ví dụ |
| Late events/refunds | Dữ liệu đến muộn được quy thuộc đúng | Backfill/incremental đúng ngày hiệu lực |
| Historical coverage | V2 phục vụ được kỳ đã cam kết | Không thiếu partition lịch sử |
| V1 stability | V1 vẫn đúng nghĩa trong transition | Regression tests v1 đạt |
| Consumer compatibility | Dashboard, API, export dùng v2 | Owner chấp nhận kết quả |
| Freshness | v2 có sẵn trước 07:00 D+1 | Publish SLO đạt |
| Security/retention | Quyền và vòng đời đúng chính sách | Không lộ dữ liệu/giữ quá hạn |
| Publish consistency | Không lộ dữ liệu staging chưa hoàn tất | Consumer đọc release đã xác nhận |

Với thay đổi số liệu, kiểm thử theo **dữ kiện được xác nhận**, không chỉ so v1 bằng v2. Phải có các ca refund xảy ra cùng ngày, khác ngày, nhiều lần, zero amount, partial refund, dữ liệu lặp và điều kiện timezone.

### 10.2. Phát hành v2 và chuyển consumer

Một quy trình có thể là:

~~~mermaid
flowchart TD
    PR["PR/contract v2 approved"] --> BUILD["Build ứng viên trong staging"]
    BUILD --> TEST["Schema + semantic + quality tests"]
    TEST --> PASS{"PASS?"}
    PASS -- "No" --> QUAR["Cô lập và sửa, không publish"]
    PASS -- "Yes" --> COM["Commit dataset/snapshot v2"]
    COM --> PUB["Publish v2 và ghi release manifest"]
    PUB --> CAN["Canary consumer và kiểm tra SLO"]
    CAN --> MIG["Migration theo consumer"]
    MIG --> READY{"V1 readiness đạt?"}
    READY -- "No" --> BLOCK["Theo dõi blockers / gia hạn được duyệt"]
    READY -- "Yes" --> SUN["Sunset v1 theo quyết định"]
~~~

Cơ chế công bố nguyên tử cần được xác minh trên **engine và ranh giới cụ thể**. Một lệnh `dbt build` hoặc Spark job thành công không tạo transaction chung cho nhiều dataset. Nếu v2 bao gồm nhiều bảng, có thể cần release manifest trỏ tới tập snapshot tương thích để tránh consumer đọc một bộ mới-cũ lẫn lộn.

### 10.3. Chỉ số vận hành của quá trình migration

Theo dõi:

- Số consumer **đã xác minh chuyển**, đang chuyển, bị chặn và chưa biết owner.
- Lượt truy cập v1/v2 theo ngày/tuần và độ phủ logging.
- Tỷ lệ lỗi contract/API, chất lượng dữ liệu và freshness SLO của cả hai version.
- Chi phí chạy song song v1/v2, scan, compute và lưu trữ bản sao.
- Số ngoại lệ sunset đang hiệu lực và ngày hết hạn.
- Thời gian giải quyết blocker và mốc sign-off của consumer.
- Số tác vụ hoặc tài sản lineage còn tham chiếu v1, tính cả scheduler và mã nguồn định kỳ.

Không dùng **deployment frequency** hay số bảng v2 được tạo làm thước đo migration hoàn tất. Thước đo là các **consumer thực sự dùng đúng contract mới** và không còn phụ thuộc bắt buộc vào phiên bản bị ngừng.

## 11. Ngừng hỗ trợ có kiểm soát: checklist quyết định và rollback

### 11.1. Gate trước ngày sunset

Product owner nên yêu cầu **bằng chứng** cho từng điểm:

1. Product ID, version v1/v2, ngữ nghĩa thay đổi, ngày sunset và quyết định phê duyệt có thể tra cứu.
2. Tất cả consumer đã biết có owner và trạng thái; không còn consumer mức rủi ro cao chưa xử lý, trừ ngoại lệ được duyệt.
3. Usage telemetry và lineage đủ độ phủ hoặc các lỗ hổng được ghi rõ; đối tác ngoài hệ thống có xác nhận riêng.
4. V2 đạt schema/semantic tests, historical coverage, freshness và các guardrail.
5. Đường sử dụng mới, tài liệu, SDK/schema, ví dụ SQL, quyền truy cập và kênh hỗ trợ được cập nhật.
6. Có runbook xử lý nếu sau sunset xuất hiện consumer v1 chưa từng quan sát.
7. Đã thống nhất **phân biệt ngừng interface, ngừng SLA và xóa vật lý**; không làm thất lạc dữ liệu phải giữ theo retention hoặc kiểm toán.
8. Các quyết định gia hạn, miễn trừ, quyền chủ thể dữ liệu và retention có người có thẩm quyền chấp thuận.

Nếu một consumer tài chính trọng yếu chưa chuyển, kết luận “sunset v1 đạt” chỉ vì đạt lịch là thiếu an toàn. Có thể phải **dời lịch, duy trì compatibility layer hoặc chấp nhận rủi ro theo thẩm quyền**; quyết định phải được ghi lại.

### 11.2. Phương án nếu consumer không tương thích sau chuyển

Không phải lúc nào rollback nghĩa là cho mọi người quay lại v1 ngay.

- **Rollback interface routing**: chuyển client trở lại v1 nếu v1 còn hoạt động và dữ liệu/contract cũ vẫn được duy trì.
- **Forward fix**: sửa v2 hoặc adapter consumer khi không thể quay lại vì dữ liệu/state đã chuyển.
- **Compatibility view**: hỗ trợ cả tên/cấu trúc cũ theo đúng ngữ nghĩa v1 trong thời gian giới hạn.
- **Tạm dừng publish**: nếu v2 sai, giữ consumer ở bản release đã kiểm tra trước đó.
- **Recompute/backfill**: khi sửa logic lịch sử; cần kiểm soát snapshot input, idempotency, reconciliations và cách công bố lại.

**Không hồi sinh dữ liệu đã xóa theo yêu cầu riêng tư** chỉ để rollback giao diện. Snapshot/time travel có retention và quyền phục hồi khác với quyền tiếp tục sử dụng dữ liệu production. Đánh giá với owner chính sách nếu có xung đột.

### 11.3. Dữ liệu và hạ tầng sau sunset

Kế hoạch retire cần kiểm kê:

| Bề mặt | Cần xử lý thế nào? |
| --- | --- |
| View/API v1 | Chấm dứt phục vụ theo hành vi đã thông báo, cập nhật routing/tài liệu |
| dbt models/jobs v1 | Loại bỏ theo release plan; không cắt upstream đang dùng chung cho v2 |
| Bảng vật lý v1 | Quyết định lưu/ẩn/xóa theo retention, audit, backup và quyền truy cập |
| Snapshot/time travel | Xem references, version history và chính sách GC của table format |
| Cache/BI extracts | Thông báo consumer, kiểm tra thời hạn/ quyền truy cập và invalidation |
| Partner exports | Xác nhận trách nhiệm theo hợp đồng, không chỉ xóa local file |
| Logs/metadata/lineage | Giữ bằng chứng tối thiểu theo policy, tránh lộ PII trong audit |
| IAM/secrets | Thu hồi quyền không còn cần, nhưng không làm ảnh hưởng v2 |
| Observability/alerts | Chuyển ngưỡng, dashboard và trực vận hành sang v2 |
| CI/dev fixtures | Cập nhật để không vô tình tạo thêm consumer v1 mới |

Ngừng sản phẩm dữ liệu là quá trình **phối hợp kỹ thuật và nghiệp vụ**, không đơn giản là `DROP TABLE`. Nếu dữ liệu phải tiếp tục được giữ, cần có storage owner, thời hạn rõ, cơ chế bảo mật và quy trình xóa/đóng sau thời hạn.

## 12. Các lỗi phổ biến khi version và deprecate

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Đổi nội dung metric nhưng giữ tên v1 | Làm hỏng báo cáo lịch sử âm thầm | Version semantic/contract, mở interface v2 |
| Chỉ xem schema diff | Bỏ qua grain, timezone, SLO, quyền truy cập | Đánh giá toàn data contract và consumer |
| Cho rằng thêm cột luôn backward compatible | Decoder strict và `SELECT *` có thể vỡ | Contract/consumer tests |
| Dùng snapshot ID làm contract version | Không diễn đạt ngữ nghĩa và thời hạn hỗ trợ | Tách product, contract, release và snapshot |
| Chỉ dựa vào 30 ngày query history | Bỏ qua consumer theo quý và export ngoài hệ | Kết hợp lineage, usage và owner confirmation |
| Ngắt v1 ngay sau khi v2 chạy xanh | Consumer chưa migration có thể ngừng hoạt động | Plan deprecation/sunset có gate |
| Xóa raw/history để tiết kiệm chi phí chuyển đổi | Mất khả năng backfill/audit, có thể trái policy | Retention review và GC an toàn |
| Tạo compatibility view nhưng đổi nghĩa | Truy vấn cũ chạy được mà số liệu sai | Duy trì semantics v1 hoặc loại view |
| Ghi trực tiếp v2 lên bảng consumer | Có nguy cơ lộ dữ liệu chưa test | Staging/quality gate/atomic publish |
| Rollback chỉ revert code | Bản đã publish, checkpoint, cache và export vẫn tồn tại | Data recovery/forward fix có truy vết |
| Kéo dài deprecation vô hạn | Chi phí kép, tích lũy phụ thuộc cũ | Ngoại lệ có owner và ngày xem xét lại |
| Đánh dấu migrated vì số lượt v1 giảm | Không chứng minh consumer đã thử v2 | Acceptance/sign-off và test kết quả |

## 13. Bài thực hành

### Tình huống

Sản phẩm dữ liệu `sales.daily_revenue` v1 có contract:

- `(business_date, sales_channel)` là khóa logic.
- `gross_paid_vnd` là tổng thanh toán đã quyết toán, chưa trừ hoàn tiền.
- Freshness: trước 07:00 ngày D+1 theo `Asia/Ho_Chi_Minh`.

v2 đổi sang `net_revenue_vnd` và bổ sung `refund_amount_vnd`; owner xác nhận `net = gross - refund`, refund quy theo ngày hiệu lực. Trong ngày thử nghiệm có gross **500.000 VND**, refund **100.000 VND**, **3** đơn thanh toán duy nhất.

Nhóm cung cấp dữ liệu biết được:

- `finance_daily_dashboard` đọc v1 hằng ngày, owner chưa sign-off v2.
- `operations_reporting_api` đã test v2 và có kết quả PASS.
- `partner_monthly_export` chỉ chạy cuối tháng, chưa có xác nhận của đối tác.
- `forecast_feature_job` đã dùng v2.
- Một báo cáo theo quý dùng file CSV export từ v1; không ghi vào warehouse query history.
- Lịch **giả định**: v2 sẵn sàng 2027-02-15; thông báo deprecation 2027-03-01; sunset v1 dự kiến 2027-05-31.
- dbt model v2 đã chạy PASS, nhưng chưa kiểm tra dữ liệu lịch sử đã backfill đủ hay chưa.

**Yêu cầu:**

1. Phân biệt **contract version**, **semantic version**, **Git code revision** và **table snapshot** cho tình huống. Vì sao không đủ nếu chỉ cập nhật tên bảng?
2. Tính giá trị gross và net trong ngày; nêu vì sao **không được** tạo v1 từ v2 bằng phép đổi tên cột.
3. Lập danh sách ít nhất **bốn consumer** cần xét trước sunset, đặc biệt consumer không xuất hiện trong query history.
4. Đề xuất hai kiểm tra schema/contract và **ba kiểm tra chất lượng/ngữ nghĩa** cần làm trước khi cho v2 phục vụ production.
5. Viết ba nội dung bắt buộc của thông báo deprecation; nêu rõ owner và migration guide cần chứa gì.
6. Đến 2027-05-15, dashboard finance và đối tác vẫn chưa sign-off. Có thể quyết định sunset v1 vào 2027-05-31 không? Cần điều kiện/quy trình nào?
7. Nếu sau sunset phát hiện một consumer đọc trực tiếp object store v1, cách điều tra và xử lý nào phù hợp hơn `DROP` mọi file ngay?
8. Đề xuất ít nhất ba loại bằng chứng để kết luận việc chuyển đổi đã đạt, và hai rủi ro khi rollback.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Contract v1/v2 xác định cam kết cung cấp; semantic version gross/net biểu thị cách tính; code revision là logic producer tại một commit; snapshot là phiên bản dữ liệu đã commit/publish. Chúng không đồng nhất. Tên bảng chỉ là interface vật lý và không nói được ngữ nghĩa, SLO hay migration.
2. Gross `500000`, refund `100000`, net `400000`. Đổi tên `net_revenue_vnd` thành `gross_paid_vnd` sẽ làm v1 sai số tiền đã cam kết.
3. Dashboard tài chính, reporting API, partner export, forecast job và báo cáo quý dùng CSV. Ít nhất dashboard, đối tác và báo cáo quý cần xác nhận riêng; lịch sử query 30 ngày có thể không nhìn thấy họ.
4. Ví dụ: schema/kiểu/nullable và khóa logic; uniqueness, gross-refund-net reconciliation, đúng ngày/timezone, late refund, historical coverage và freshness gate.
5. Thay đổi contract/semantic; lịch thông báo và sunset; consumer actions/migration guide và đầu mối hỗ trợ. Guide cần ví dụ query trước/sau, chênh lệch chỉ tiêu, lịch sử/backfill, quyền truy cập và test acceptance.
6. Không tự chấm dứt v1 theo lịch khi chưa quản lý rủi ro. Product owner phối hợp consumer, đưa ra quyết định gia hạn/exception hoặc phương án chuyển có kiểm soát với bằng chứng và quyền phê duyệt.
7. Kiểm kê storage access, metadata, owner, data contract, retention, backup và khả năng cung cấp v2. Có thể dùng migration/compatibility adapter theo quyết định; không xóa bừa dữ liệu có reference hoặc nghĩa vụ lưu giữ.
8. Bằng chứng: usage/lineage inventory có độ phủ, consumer sign-off, contract/semantic tests, quality/SLO, active release và output commit, xác nhận đối tác. Rủi ro rollback: dữ liệu v1 có thể đã ngừng cập nhật và không còn đúng; khôi phục bản chứa dữ liệu đã xóa theo privacy/retention; checkpoint/API/cache có trạng thái không tương thích.

</details>

## 14. Checklist sẵn sàng ngừng hỗ trợ

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Sản phẩm có Product ID, owner, consumer và mục đích rõ? | Catalog entry và danh sách chủ sở hữu |
| Có tách contract/schema/semantic/interface với code và snapshot version? | Version registry, release manifest |
| Thay đổi được phân loại theo tính tương thích thực tế? | Contract diff và consumer tests |
| Đã đánh giá grain, timezone, null, late data và history? | Bộ kiểm thử ngữ nghĩa và backfill |
| V2 được publish qua quality gate, không lộ staging dở? | Commit/release và test report |
| V1 còn hoạt động đúng cam kết trong thời gian deprecation? | Regression/SLO monitoring v1 |
| Có inventory lineage **và** usage telemetry? | Consumer matrix cùng lỗ hổng quan sát |
| Consumer bên ngoài và theo chu kỳ dài đã được hỏi? | Partner/BI/owner confirmations |
| Có lịch và thông báo deprecation/sunset rõ ràng? | Notice, migration guide và hỗ trợ |
| Có acceptance sign-off cho consumer trọng yếu? | Ticket, test run và owner acknowledgment |
| Ngoại lệ/gia hạn có người phê duyệt và hạn xem xét? | Decision record |
| Có kế hoạch rollback/forward fix, bảo vệ dữ liệu và state? | Runbook và thử nghiệm |
| Snapshot, backup, cache và quyền truy cập được xử lý theo policy? | Retention/security review |
| Việc retire không làm đứt upstream/shared jobs của v2? | Lineage và dependency checks |
| Có bằng chứng cuối cùng phân biệt sunset và xóa vật lý? | Decommission report theo từng tài sản |

**Ghi nhớ:** Quản lý phiên bản sản phẩm dữ liệu là quản lý **lời hứa với consumer**: cấu trúc, ngữ nghĩa, dữ liệu lịch sử, độ mới, quyền truy cập và hỗ trợ. Hãy tách contract version khỏi commit/snapshot, mở v2 song song khi có thay đổi phá vỡ, dùng lineage cùng telemetry để lập danh sách consumer, chuyển đổi có kiểm thử và chỉ sunset v1 khi có quyết định được phê duyệt cùng bằng chứng phù hợp. **Ngừng hỗ trợ không đồng nghĩa xóa dữ liệu tức thì**, và một job v2 chạy thành công chưa chứng minh mọi consumer đã sẵn sàng.

