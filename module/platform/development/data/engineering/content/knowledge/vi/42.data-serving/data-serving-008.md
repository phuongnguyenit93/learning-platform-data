# Công bố schema, hợp đồng, mức chất lượng và lịch cập nhật

Trong chương **Cung cấp dữ liệu** của module **DATA_ENGINEERING**, công việc của data engineer chưa kết thúc khi một job Spark hoặc dbt chạy thành công và ghi được bảng vào lakehouse. Consumer — dashboard BI, API nội bộ, đội phân tích, mô hình máy học hoặc hệ thống đối tác — còn cần biết **dữ liệu có những trường nào, ý nghĩa nghiệp vụ ra sao, được phép sử dụng thế nào, chất lượng đến mức nào và khi nào sẽ có bản mới**.

Nếu chỉ đưa tên bảng `gold.daily_revenue` cho người dùng, mỗi nhóm có thể tự suy diễn khác nhau: doanh thu đã trừ hoàn tiền chưa, ngày được tính theo UTC hay giờ Việt Nam, một vùng có bao nhiêu dòng, dữ liệu chốt lúc nào, bảng có quyền truy vấn hay không? Những khác biệt nhỏ này dẫn tới dashboard lệch số, pipeline phụ thuộc dễ vỡ và sự cố khó quy trách nhiệm.

**Công bố dữ liệu (*data publication*)** là việc đưa một tập dữ liệu hoặc giao diện dữ liệu vào trạng thái có thể được consumer sử dụng **theo hợp đồng rõ ràng**, cùng metadata, chất lượng đã kiểm chứng, thời điểm phát hành, lịch cập nhật và quy trình thông báo khi có thay đổi.

Bài này kết nối quy trình thiết kế kho dữ liệu/lakehouse với vận hành DataOps, dbt, Spark, data contracts, kiểm thử chất lượng, theo dõi nguồn gốc và cam kết phục vụ batch/streaming. Các mã, định dạng và ngưỡng trong ví dụ là **minh họa cho bài học**, không mặc nhiên là chuẩn được mọi catalog/engine hỗ trợ.

**Kết quả học tập:** người học có thể xây một bản công bố data product tự chứa; mô tả schema và semantic contract; xác định SLI/SLO và lịch cập nhật có múi giờ rõ ràng; thiết kế quality gate trước khi publish; phân biệt breaking/non-breaking change; hướng dẫn consumer sử dụng an toàn và vận hành chu kỳ thay đổi.

## 1. Data product được công bố gồm những lớp nào?

Một bảng tồn tại trong warehouse **không tự động là sản phẩm dữ liệu được cam kết phục vụ**. Bản công bố nên gồm bốn lớp gắn kết:

| Lớp công bố | Câu hỏi consumer cần trả lời | Ví dụ |
| --- | --- | --- |
| **Schema và ý nghĩa** | Có cột nào, kiểu gì, một dòng biểu thị điều gì? | `business_date DATE`, `revenue_vnd DECIMAL(20,0)`; grain một hàng/ngày/vùng |
| **Hợp đồng** | Được phép giả định gì, ai sở hữu, ai được truy cập, thay đổi thế nào? | Unique key `(business_date, region_id)`; producer chịu trách nhiệm |
| **Mức chất lượng** | Số liệu đáng tin đến mức nào, cách đo và khi vi phạm xử lý ra sao? | 0 khóa trùng, 0 null bắt buộc, freshness tối đa 45 phút |
| **Lịch phát hành** | Khi nào có bản mới, có thể trễ bao lâu, retry/backfill thế nào? | Chạy phút 05 và 35 mỗi giờ theo UTC; publish khi test PASS |

Các thông tin đó được hiển thị trong catalog, tài liệu API, giao diện khám phá dữ liệu hoặc trang data product; nên có **một nguồn sự thật được quản lý phiên bản** để tránh trang giới thiệu và pipeline drift với nhau.

### 1.1. Producer, platform và consumer

- **Producer / data owner:** định nghĩa nội dung, ngữ nghĩa, chất lượng, lịch phát hành và trách nhiệm khi sai số liệu.
- **Platform / DataOps team:** cung cấp storage/compute, orchestration, kiểm soát truy cập, CI/CD, metrics, lineage, alert và quy trình khôi phục.
- **Consumer:** hiểu/đồng ý phạm vi hợp đồng, dùng đúng grain và timezone, theo dõi deprecation, báo lỗi/nhu cầu thay đổi.
- **Steward hoặc bộ phận quản trị:** phê duyệt phân loại nhạy cảm, retention, mục đích sử dụng, quyền và định nghĩa dữ liệu khi có yêu cầu.

Một người có thể giữ nhiều vai trò trong dự án nhỏ; điều quan trọng là trách nhiệm không bị bỏ trống.

### 1.2. Các trạng thái công bố

| Trạng thái | Ý nghĩa | Consumer được làm gì? |
| --- | --- | --- |
| `DRAFT` | Đang thiết kế schema/contract, chưa đạt gate | Không dựa vào SLA production |
| `CANDIDATE` | Đã tạo output thử và chạy kiểm thử | Chỉ môi trường thử/canary được phép |
| `PUBLISHED` | Bản dữ liệu qua gate, có version/cutoff/bằng chứng | Được truy vấn theo hợp đồng và quyền |
| `DEGRADED / STALE` | Bản tốt cuối vẫn có thể đọc nhưng quá hạn hoặc một SLO không đạt | Chỉ sử dụng theo chính sách stale đã công bố |
| `QUARANTINED` | Bản mới có lỗi, chặn cung cấp | Không dùng candidate làm dữ liệu chính |
| `DEPRECATED` | Giao diện cũ còn hỗ trợ trong thời hạn chuyển đổi | Nên di trú theo lịch đã thông báo |
| `RETIRED` | Hết hỗ trợ/phân phối | Phải dùng giao diện khác; dọn theo retention |

“Job SUCCESS” chỉ là tín hiệu chạy tác vụ. Nó không tự nâng một dataset từ `CANDIDATE` sang `PUBLISHED` nếu data quality hoặc quyền truy cập chưa đạt.

## 2. Công bố schema: kiểu, grain, ràng buộc và quy ước

### 2.1. Ví dụ một bảng serving

Giả sử nhóm cung cấp dữ liệu doanh thu đơn hàng hoàn tất cho BI. Bảng có định danh ổn định:

```text
data_product_id : finance.daily_order_revenue
physical_asset  : lakehouse.gold.daily_order_revenue
contract_version: 1.2.0
environment     : production
grain           : 1 hàng cho mỗi business_date + region_id
business_timezone: Asia/Ho_Chi_Minh
currency        : VND
```

Schema được công bố:

| Cột | Kiểu logic | Null? | Ý nghĩa và quy ước |
| --- | --- | --- | --- |
| `business_date` | `DATE` | Không | Ngày hoàn tất đơn theo giờ Việt Nam; không phải ngày ingestion |
| `region_id` | `STRING` | Không | Mã vùng đã chuẩn hóa theo danh mục quản trị |
| `completed_orders` | `BIGINT` | Không | Số đơn hoàn tất duy nhất trong nhóm |
| `revenue_vnd` | `DECIMAL(20,0)` | Không | Tổng số tiền VND theo định nghĩa doanh thu được duyệt |
| `source_watermark_utc` | `TIMESTAMP` | Không | Mốc tiến độ nguồn có ý nghĩa theo logic ingestion được khai báo |
| `published_at_utc` | `TIMESTAMP` | Không | Thời điểm bản dữ liệu được công bố thành công |

**Business key** là `(business_date, region_id)`; phải duy nhất. Người đọc cần biết liệu bản ghi khu vực không có đơn được biểu diễn bằng **không có dòng** hay bằng **một dòng có giá trị 0**; đây là ngữ nghĩa, không phải chi tiết nhỏ của SQL. Ví dụ này chọn **không có dòng nếu không có đơn hoàn tất**, và tài liệu phải nói rõ.

Không nên đặt tên `revenue` khi chưa định nghĩa hoàn tiền, hủy, thuế, phí vận chuyển, tiền tệ và quy tắc làm tròn. Một phép cộng SQL có thể chạy đúng nhưng ý nghĩa kinh doanh sai nếu hai nhóm dùng định nghĩa khác nhau.

### 2.2. Bốn loại ràng buộc quan trọng

1. **Cấu trúc:** tên, kiểu, nullability, optional/default, thứ tự hoặc format cần thiết cho client, trường nested và encoding.
2. **Hạt dữ liệu (*grain*):** một hàng ứng với thực thể nào và ở mức chi tiết nào; unique key, phạm vi thời gian, partition.
3. **Ngữ nghĩa:** đơn vị, timezone, status được tính, cách làm tròn, xử lý trùng, null, deleted records, late events và dữ liệu hồi tố.
4. **Truy cập/vòng đời:** ai được đọc, độ nhạy cảm, retention, masking, mục đích sử dụng, giới hạn chia sẻ và thời gian hỗ trợ version.

**Không nhầm schema DDL với hợp đồng dữ liệu.** Ví dụ một cột `amount_vnd` vẫn giữ `DECIMAL(20,0)` nhưng thay logic từ doanh thu gộp sang doanh thu sau hoàn tiền: schema không đổi, hợp đồng ngữ nghĩa đã đổi.

### 2.3. SQL DDL minh họa

```sql
-- Cú pháp gần SQL chuẩn, cần điều chỉnh theo warehouse/lakehouse engine.
CREATE TABLE gold.daily_order_revenue (
  business_date DATE NOT NULL,
  region_id VARCHAR(64) NOT NULL,
  completed_orders BIGINT NOT NULL,
  revenue_vnd DECIMAL(20, 0) NOT NULL,
  source_watermark_utc TIMESTAMP NOT NULL,
  published_at_utc TIMESTAMP NOT NULL
);
```

Nhiều engine lakehouse không thực thi `NOT NULL` hoặc uniqueness như hệ quản trị quan hệ truyền thống, hoặc có khác biệt về timezone, định dạng kiểu chuỗi và constraint. **Không suy ra một câu DDL thành công nghĩa là các bất biến đã được bảo vệ**. Phải có data tests và cơ chế chặn publish khi contract quan trọng bị vi phạm.

## 3. Biểu diễn hợp đồng dữ liệu bằng metadata có version

Một bản hợp đồng nên vừa **đọc được bởi người**, vừa **có thể kiểm thử được** trong CI/CD và lúc publish. Ví dụ YAML dưới đây là **schema thiết kế minh họa riêng cho bài học**, không phải file cấu hình chính thức của dbt, DataHub, OpenMetadata hoặc một chuẩn contract cụ thể:

```yaml
api_version: "training.example/v1"
data_product_id: "finance.daily_order_revenue"
contract_version: "1.2.0"
environment: "production"

producer:
  team: "Data Engineering"
  contact: "data-platform-oncall"
consumer_groups:
  - "finance-bi"
  - "operations-analytics"

asset:
  catalog: "lakehouse"
  namespace: "gold"
  table: "daily_order_revenue"
  grain: ["business_date", "region_id"]
  timezone: "Asia/Ho_Chi_Minh"
  currency: "VND"

schema:
  - {name: business_date, type: date, nullable: false}
  - {name: region_id, type: string, nullable: false}
  - {name: completed_orders, type: bigint, nullable: false}
  - {name: revenue_vnd, type: "decimal(20,0)", nullable: false}
  - {name: source_watermark_utc, type: timestamp, nullable: false}
  - {name: published_at_utc, type: timestamp, nullable: false}

semantics:
  order_status: "completed"
  refunds: "Excluded from this metric"
  zero_order_region: "No row emitted"
  late_events: "May revise prior business_date"

quality_policy:
  null_required_columns: 0
  duplicate_grain_rows: 0
  revenue_reconciliation: "Exact for finalized source window"
  minimum_input_completeness: 0.995
  on_failure: "block_candidate_publication"

delivery:
  mode: "batch"
  timezone: "UTC"
  cron: "5,35 * * * *"
  max_successful_refresh_duration_minutes: 8
  max_serving_age_minutes: 45
  late_arrival_policy: "reprocess affected past dates"

lifecycle:
  compatibility_policy: "producer-approved"
  deprecation_notice_days: 30
  access_class: "internal_finance_aggregate"
```

**Những giới hạn cần làm rõ:**

- `minimum_input_completeness` chỉ đo được nếu biết **mẫu số kỳ vọng đáng tin**: manifest file, số sự kiện nguồn hoặc một hệ thống đối soát. Không lấy số dòng hôm trước làm chân lý tự động nếu có biến động mùa vụ.
- `max_serving_age_minutes` cần có định nghĩa rõ mốc đo: `now_utc − source_watermark_utc` hoặc `now_utc − max(event_time)` theo ngữ nghĩa đã thống nhất, và phải tính trên bản đang phục vụ. Không được tự chọn mốc thuận lợi nhất.
- `cron: "5,35 * * * *"` là biểu thức phổ biến để chạy tại phút 05 và 35 mỗi giờ; **ý nghĩa chính xác và múi giờ phụ thuộc orchestrator**, cần cấu hình timezone rõ ràng.
- `deprecation_notice_days: 30` là chính sách ví dụ, không mặc định đáp ứng mọi hợp đồng pháp lý hoặc consumer thực.
- `revenue_reconciliation` diễn tả yêu cầu nhưng chưa phải biểu thức máy tính thực thi: cần liên kết đến ID, source baseline, SQL/code test và cách xử lý cửa sổ chưa hoàn tất.
- Version `1.2.0` ở đây chỉ là cách đặt số phiên bản; cách tăng major/minor/patch phải được định nghĩa bởi tổ chức, không phải bảo đảm tự động bằng YAML.

### 3.1. Contract cần thêm gì trong môi trường nhiều consumer?

| Metadata | Mục đích |
| --- | --- |
| `owner` / `support_contact` / `escalation` | Ai sửa và ai duyệt ngoại lệ |
| `classification` / `policy_ref` | Không để consumer nhầm bảng aggregate với dữ liệu công khai |
| `contract_version` / `schema_fingerprint` | Xác định đúng giao diện |
| `metric_definition_ref` | Truy tới cách tính và quy tắc nghiệp vụ |
| `source_datasets` / `lineage_ref` | Đánh giá ảnh hưởng trước khi thay đổi |
| `release_version` / `data_snapshot_id` | Kết nối code, nguồn và kết quả đã publish |
| `quality_rule_ids` | Kiểm chứng bằng test/bằng chứng cụ thể |
| `freshness_slo` / `update_schedule` | Đặt kỳ vọng thời điểm sử dụng |
| `known_limitations` | Giới hạn coverage, data gaps, loại trừ |
| `consumer_registry` | Ai dùng, yêu cầu riêng và kênh báo thay đổi |
| `deprecation_policy` | Điều kiện loại bỏ schema/endpoint cũ |

Tùy hệ thống, schema có thể công bố qua catalog, JSON Schema, Avro/Protobuf, OpenAPI hoặc metadata SQL. Mỗi cơ chế có quy tắc tương thích và version khác nhau. **Không copy một kiểu logic như `DECIMAL(20,0)` sang JSON Schema mà mặc định vẫn giữ đầy đủ ngữ nghĩa số thập phân**; phải mô tả mapping được client hỗ trợ.

## 4. Công bố mức chất lượng: chỉ số, ngưỡng và bằng chứng

### 4.1. Phân biệt SLI, SLO và SLA

- **SLI (Service Level Indicator):** chỉ số đã định nghĩa phương pháp đo, đơn vị và mẫu số; ví dụ độ tuổi dữ liệu đang phục vụ tính bằng phút.
- **SLO (Service Level Objective):** mục tiêu nội bộ hoặc được cam kết về SLI; ví dụ 99% các lượt đánh giá trong tháng có data age không quá 45 phút.
- **SLA (Service Level Agreement):** thỏa thuận với consumer/tổ chức, có thể gồm trách nhiệm, phương án khắc phục và chế tài. Không phải mọi SLO đều là SLA pháp lý.

Để công bố trung thực, cần tách **target quality** (mục tiêu) và **observed quality** (chất lượng đã đo theo version/cửa sổ). Một bảng có nhãn “độ đầy đủ ≥99,5%” không chứng minh bản ngày hôm nay đạt 99,5% nếu không có kết quả kiểm thử thực tế.

### 4.2. Mẫu bộ chỉ số chất lượng

| Chiều chất lượng | SLI và cách đo minh họa | Ngưỡng ví dụ | Khi không đạt |
| --- | --- | --- | --- |
| Schema validity | Số lỗi parse/cột bắt buộc/kiểu | 0 breaking violation | Chặn publish |
| Uniqueness | Số nhóm `(business_date, region_id)` có trên một hàng | 0 | Chặn publish |
| Not-null | Số dòng null ở cột bắt buộc | 0 | Chặn publish |
| Completeness | Số sự kiện/đơn đã tiếp nhận hợp lệ ÷ số kỳ vọng từ manifest | ≥99,5% ở cửa sổ được chốt | Điều tra/retry; không tự bỏ qua |
| Consistency | Chênh lệch tổng doanh thu với baseline đáng tin | 0 VND khi cùng định nghĩa và cửa sổ đã đóng | Chặn publish |
| Validity | Tỷ lệ giá trị `region_id` thuộc danh mục được duyệt | 100% | Quarantine hoặc fail theo policy |
| Freshness | `now − source_watermark` của bản đang phục vụ | ≤45 phút theo quy tắc đo | Alert/stale, có thể chặn sử dụng |
| Availability | Số phép đọc thành công theo cửa sổ / tổng phép đọc hợp lệ | Ví dụ ≥99,5% theo tháng | Khắc phục serving; phân loại sự cố |
| Delivery success | Số đợt publish qua gate / số đợt dự kiến | Mục tiêu theo contract | Alert, xác minh deadline |
| Lineage/metadata | Tỷ lệ cột trọng yếu có owner/lineage/test | Theo inventory và policy | Báo giới hạn hoặc chặn publish quan trọng |

**Quality ≠ uptime.** Một API vẫn trả HTTP 200 cho dữ liệu ngày hôm qua là *available* về mặt kỹ thuật nhưng có thể vi phạm freshness. Một job hoàn tất 100% nhưng thiếu đơn bị xóa/hoàn tiền thì vẫn sai correctness.

### 4.3. Kết quả kiểm thử phải gắn với data version

Một báo cáo chất lượng có thể có:

```json
{
  "data_product_id": "finance.daily_order_revenue",
  "contract_version": "1.2.0",
  "candidate_snapshot": "snap-1042",
  "source_manifest": "orders-batch-418",
  "evaluated_at_utc": "2026-12-16T10:12:00Z",
  "checks": {
    "duplicate_grain_rows": 0,
    "required_null_rows": 0,
    "input_completeness": 0.998,
    "revenue_diff_vnd": 0
  },
  "gate": "PASS",
  "evidence_ref": "quality-run-418"
}
```

Nếu consumer đọc snapshot `snap-1041`, kết quả `PASS` của `snap-1042` **không nói gì về snapshot đang phục vụ**. Metadata công bố cần trỏ tới kết quả quality tương ứng với **phiên bản thực đã publish**; gate cũng phải xác nhận artifact nguồn và thời điểm đo chưa drift kể từ lúc test.

### 4.4. Chất lượng theo phạm vi

Không nhất thiết toàn bộ dữ liệu có chung ngưỡng: bản ghi tài chính có thể yêu cầu chính xác tuyệt đối, telemetry thử nghiệm cho phép trễ hoặc null có giới hạn. Nhưng mỗi ngoại lệ cần:

1. Vùng dữ liệu/partition, consumer và trường chịu ảnh hưởng.
2. Ngưỡng, lý do nghiệp vụ và người duyệt.
3. Thời hạn và cách đo.
4. Điều kiện cảnh báo/vô hiệu hóa.
5. Bằng chứng rằng các consumer bị ảnh hưởng đã được thông báo.

**Không nâng tolerance** chỉ để một phiên bản sai đạt PASS. Với schema thay đổi hoặc metric định nghĩa lại, cần change request và test expected mới thay vì “so giống hôm trước”.

## 5. Công bố lịch cập nhật và kỳ vọng freshness

Lịch chạy là thông tin cần thiết nhưng **không đủ** để định nghĩa độ tươi. Một DAG được lên lịch lúc 10:05 không có nghĩa đến 10:05 kết quả mới đã sẵn sàng.

### 5.1. Các mốc thời gian phải phân biệt

| Mốc | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `event_time` | Lúc sự kiện phát sinh theo nguồn | 09:58 UTC |
| `ingested_at_utc` | Lúc raw/bronze tiếp nhận | 10:00 UTC |
| `data_interval` / batch cutoff | Khoảng input job được phép xử lý | Các sự kiện đến trước mốc đã chốt |
| `scheduled_at_utc` | Lịch công việc dự kiến khởi tạo | 10:05 UTC |
| `started_at_utc` | Job bắt đầu thực sự, có thể chờ queue | 10:06 UTC |
| `source_watermark_utc` | Tiến độ source được quan sát và công bố theo contract | 10:00 UTC |
| `published_at_utc` | Snapshot/bản kết quả vượt gate và được mở phục vụ | 10:13 UTC |
| `consumer_refresh_at` | Dashboard/API/feature nhận phiên bản mới | 10:15 UTC |

**Freshness của nguồn khác freshness của consumer.** Một bảng gold mới được publish lúc 10:13 nhưng chỉ chứa dữ liệu đến 08:00 vẫn là dữ liệu cũ. Ngược lại, consumer cache có thể giữ bản cũ dù bảng gold đã mới. Muốn cam kết tới người dùng cuối phải đo theo cả chuỗi source → transform → serving → consumer.

### 5.2. Lịch batch đầy đủ nên công bố những gì?

- Biểu thức lịch **và timezone**; nếu dùng business day, giải thích ngày nào được tính theo UTC hay `Asia/Ho_Chi_Minh`.
- Mốc cutoff, input interval và quy tắc inclusive/exclusive của thời gian.
- Giới hạn dự kiến start delay, runtime, publish delay và dữ liệu đến muộn.
- SLO cho `source_watermark` và cho bản dữ liệu mà consumer đang đọc.
- Chính sách retry, max lag, cảnh báo, backfill, holiday/calendar và trường hợp maintenance.
- Ai được báo khi trễ, cách xem `last_successful_published_at` và `next_expected_publish`.
- Chính sách **phục vụ last-known-good**: thời hạn, nhãn stale, khi nào phải từ chối truy vấn/đánh dấu unavailable.

Với batch mỗi 30 phút, độ trễ lý tưởng gần đúng có thể ước lượng:

```text
staleness_budget ≈ max_ingest_lag
                 + refresh_period
                 + max_processing_and_publish_duration

Ví dụ: 5 + 30 + 8 = 43 phút
```

Công thức này chỉ đúng khi nguồn đạt lag đã cam kết, scheduler chạy đúng lịch, mỗi refresh xử lý hết input theo cutoff, có quality gate và không có outage/backlog. Nếu SLO yêu cầu tối đa 45 phút, **khoảng đệm chỉ còn 2 phút**, có thể không đủ cho retry, cache hoặc consumer refresh. Vì vậy phải đo quantile và worst-case phù hợp, không coi 43 phút là bảo đảm cứng.

### 5.3. Streaming và lịch “liên tục”

Streaming không có “refresh mỗi 30 phút” theo cùng nghĩa với batch. Bản công bố nên ghi:

- Tần suất publish/micro-batch/commit thực tế hoặc mục tiêu độ trễ.
- Semantics event time, processing time, watermark và chính sách late events.
- Consumer biết khi nào cửa sổ aggregate đã *final*, khi nào còn có thể cập nhật hoặc retract.
- Tập trạng thái CDC insert/update/delete, key và ordering, cách xử lý duplicate.
- Consumer lag, checkpoint, sink commit và dấu hiệu stream không còn tiến triển.
- Quy tắc sửa dữ liệu đã publish cho các cửa sổ cũ (upsert, changelog, version) và giới hạn phát lại.

**Watermark không phải lời hứa “không còn sự kiện muộn”**; semantics phụ thuộc runtime và policy. Nếu dữ liệu có thể bị sửa hồi tố, consumer phải hiểu snapshot version và khả năng số liệu quá khứ đổi sau backfill.

### 5.4. Timezone và lịch làm việc

Một dashboard “cập nhật trước 08:00 mỗi ngày” phải nói rõ **08:00 theo múi giờ nào**, các ngày nào và phạm vi dữ liệu đến đâu. Lưu mốc hệ thống ở UTC, dùng timezone nghiệp vụ cho `business_date` và hiển thị đồng nhất. Nếu xử lý nhiều vùng có DST, lịch ở giờ địa phương có thể gặp giờ không tồn tại hoặc lặp lại; kiểm tra hành vi scheduler thực tế.

## 6. Thiết kế pipeline publish có quality gate và metadata atomically

Một kiến trúc hợp lý là tách **bản ứng viên** khỏi **bản đang phục vụ**. Pipeline dbt/Spark có thể tạo dữ liệu, nhưng bước công bố chỉ xảy ra khi kiểm thử đạt và metadata cùng trỏ tới phiên bản đúng.

```mermaid
flowchart LR
    A["Bronze / Silver / Sources"] --> B["dbt hoặc Spark transform"]
    B --> C["Candidate table / snapshot"]
    C --> D["Schema + contract tests"]
    D --> E["Quality + reconciliation + freshness"]
    E --> F{"Gate PASS?"}
    F -- "Không" --> X["Quarantine + alert + giữ last-good"]
    F -- "Có" --> G["Atomic snapshot/pointer publish"]
    G --> H["Catalog + data contract + quality evidence"]
    H --> I["BI / API / feature consumers"]
    G --> J["Invalidate/version cache"]
```

Điểm thiết kế quan trọng:

1. **Generate:** chạy từ input manifest/cutoff/offset đã xác định, ghi candidate vào namespace/snapshot có thể phân biệt.
2. **Validate:** kiểm tra schema/semantic tests, chất lượng bản ghi, đối soát tổng hợp, quyền và freshness; dùng cùng candidate version.
3. **Promote:** nếu đạt, chuyển một pointer hoặc publish snapshot qua giao dịch/đơn vị atomic mà engine hỗ trợ; không để consumer nhìn một nửa bảng.
4. **Register:** cập nhật catalog, contract version, `published_at_utc`, source watermark, quality evidence, lineage và người chịu trách nhiệm.
5. **Notify:** phát sự kiện phiên bản mới, vô hiệu hóa cache hoặc dùng versioned key, cập nhật subscription/webhook có kiểm soát.
6. **Observe:** đo khả năng truy vấn, consumer refresh, freshness và data-quality drift sau publish.
7. **Rollback/fix:** khi candidate fail, **không** ghi đè last-good; nếu bản đã publish sai, cần xử lý dữ liệu/consumer và kiểm tra table format, cache, schema compatibility trước khi rollback.

**Tính nguyên tử cần được thiết kế theo hệ thống thực.** Không phải thao tác cập nhật bảng + catalog ngoài cùng storage + cache invalidation + thông báo consumer có giao dịch xuyên hệ thống. Có thể dùng outbox/event, idempotency key và reconciliation để bảo đảm cuối cùng các thành phần đồng bộ, đồng thời ngăn consumer đọc khi trạng thái chưa hoàn tất.

### 6.1. Gắn phiên bản đúng vào bằng chứng

Manifest publish minh họa:

```json
{
  "data_product_id": "finance.daily_order_revenue",
  "contract_version": "1.2.0",
  "release_id": "finance-revenue-20261216-1013",
  "producer_commit": "commit-example-8f1c",
  "source_manifest": "orders-batch-418",
  "candidate_snapshot": "snap-1042",
  "quality_evidence": "quality-run-418",
  "published_snapshot": "snap-1042",
  "source_watermark_utc": "2026-12-16T10:00:00Z",
  "published_at_utc": "2026-12-16T10:13:00Z",
  "publication_status": "PUBLISHED"
}
```

Định danh bản publish nên **bất biến** hoặc có audit lịch sử rõ ràng. Nếu catalog đổi pointer sang snapshot mới nhưng quality evidence vẫn thuộc snapshot cũ, phải coi trạng thái **chưa được chứng minh** và điều tra, không tự đánh dấu xanh.

### 6.2. Quality gate với SQL và dbt

Giả sử bảng candidate cần đúng một hàng cho mỗi ngày/vùng và không null hai khóa.

```sql
-- Kiểm tra grain: kết quả phải rỗng.
SELECT business_date, region_id, COUNT(*) AS row_count
FROM staging.daily_order_revenue_candidate
GROUP BY business_date, region_id
HAVING business_date IS NULL
    OR region_id IS NULL
    OR COUNT(*) <> 1;

-- Kiểm tra tiền/counter bắt buộc không âm, với điều kiện
-- định nghĩa nghiệp vụ của ví dụ không cho phép giá trị âm.
SELECT COUNT(*) AS invalid_rows
FROM staging.daily_order_revenue_candidate
WHERE completed_orders IS NULL
   OR revenue_vnd IS NULL
   OR completed_orders < 0
   OR revenue_vnd < 0;
```

Nếu nghiệp vụ có hoàn tiền khiến `revenue_vnd` âm hợp lệ, **không dùng rule cấm âm này**. Đổi rule phải dựa vào metric definition đã phê duyệt. Không tự giả định số dòng phải bằng hôm trước khi thị trường có biến động hoặc ngày nghỉ.

Trong dbt, file cấu hình minh họa có thể chứa generic data tests:

```yaml
models:
  - name: daily_order_revenue
    columns:
      - name: business_date
        data_tests:
          - not_null
      - name: region_id
        data_tests:
          - not_null
      - name: revenue_vnd
        data_tests:
          - not_null
```

Cú pháp `data_tests` phụ thuộc phiên bản dbt và cách dự án cấu hình; hãy dùng đúng tài liệu runtime đang triển khai. **Các test đơn cột ở trên chưa kiểm tra unique composite key**: cần generic test cho tổ hợp cột nếu có package tương ứng hoặc custom SQL test. Ngoài ra, nhiều triển khai dbt chạy trên bảng đã tạo; để tránh công bố dữ liệu lỗi, phải cấu hình **bảng ứng viên/target tách biệt và publish gate** theo kiến trúc đã chọn, không mặc định chạy `dbt test` sau khi bảng production đã bị thay thế là đủ.

### 6.3. Thời điểm công bố không nên “điền theo lịch”

`published_at_utc` phản ánh **thời điểm thực sự hoàn tất publish an toàn**, không phải `scheduled_at` hay `started_at`. Nếu job dự kiến 10:05 nhưng kết thúc 10:28, bản mới không được ghi rằng đã publish 10:05. Dùng clock đồng bộ, transaction logs và job run ID để điều tra.

## 7. Quản lý tương thích khi thay đổi schema và ngữ nghĩa

Một data product là giao diện cho consumer. Việc “chỉ đổi một cột” có thể khiến dashboard hoặc API thất bại dù pipeline producer vẫn chạy.

### 7.1. Ma trận thay đổi minh họa

| Thay đổi | Khả năng tương thích | Khuyến nghị |
| --- | --- | --- |
| Thêm cột nullable không bắt buộc, consumer đọc theo tên | Thường ít rủi ro | Kiểm tra client `SELECT *`/serializer và mapping |
| Thêm cột bắt buộc không có default/backfill | Có thể breaking | Thiết kế migration và thông báo |
| Đổi tên hoặc xóa cột đang dùng | Breaking với nhiều consumer | Cung cấp cột/alias song song, chuyển consumer trước |
| Đổi `BIGINT` sang `STRING` | Có thể breaking | Thử parse và hợp đồng type từng client |
| Đổi `DECIMAL` precision/scale | Có thể ảnh hưởng tràn số/làm tròn | Kiểm thử theo engine, consumer và dữ liệu cực trị |
| Đổi grain một dòng/ngày/vùng thành ngày/vùng/channel | **Semantic breaking** dù cột cũ còn | Version mới, cập nhật truy vấn/tổng hợp |
| Đổi doanh thu gộp thành doanh thu ròng | **Semantic breaking** | Đặt metric mới hoặc version contract và migration |
| Đổi timezone ngày nghiệp vụ | **Semantic breaking** | Dùng dataset/contract version mới |
| Đổi giờ refresh từ 08:00 sang 12:00 | Có thể vi phạm delivery contract | Đánh giá deadline, thông báo, xin duyệt |
| Siết quyền đọc/retention | Có thể breaking với consumer, nhưng đôi khi bắt buộc | Phối hợp security/governance, không trì hoãn quyền riêng tư |

**Tương thích phụ thuộc cách sử dụng.** Thêm cột nullable thường an toàn với SQL chọn cột rõ ràng, nhưng có thể làm hỏng client phụ thuộc schema cố định hoặc xuất file CSV theo thứ tự cột. Không gắn nhãn “non-breaking” chỉ từ phép so schema text.

### 7.2. Chu kỳ thay đổi an toàn

1. Lập **change request**: cột/metric/lịch/SLO nào đổi, lý do, phạm vi và ngày hiệu lực.
2. Lấy lineage và consumer registry để xác định dashboard/API/job nào đang sử dụng trường chịu tác động.
3. Chạy automated diff giữa contract cũ và mới; đánh giá **schema lẫn semantic/delivery compatibility**.
4. Nếu có khả năng breaking, cung cấp version/endpoint/bảng song song theo chính sách, migration guide và deadline.
5. CI kiểm thử schema/contract đối với consumer đại diện, data quality và thử nghiệm backfill/streaming.
6. Shadow run hoặc canary với dữ liệu tương đương nếu rủi ro cao; so sánh output và cost/SLA.
7. Thông báo trước cho owner consumer, ghi acceptance hoặc ngoại lệ đã phê duyệt.
8. Publish phiên bản mới cùng release notes, schema/quality evidence và dữ liệu mẫu **đã làm sạch**.
9. Theo dõi errors/query usage; chỉ retire bản cũ sau thời hạn và bằng chứng không còn consumer phụ thuộc.
10. Thu hồi quyền/dữ liệu theo chính sách bảo mật, không để version cũ giữ mãi dữ liệu cần xóa.

### 7.3. Semantic versioning là quy ước quản trị, không phải phép màu

Một tổ chức có thể dùng:

- **Major:** thay đổi phá vỡ interface/ngữ nghĩa đã công bố.
- **Minor:** thêm tính năng được xem là tương thích theo consumer contract.
- **Patch:** sửa tài liệu hoặc hành vi không phá vỡ hợp đồng, nhưng vẫn phải đánh giá tác động dữ liệu.

Khi tăng version, phải ghi những gì đã thay đổi, dữ liệu nào cần tái tính và consumer nào đã kiểm thử. **Không có một cách tăng số tự động bảo đảm tương thích** giữa JSON/SQL/Avro/Parquet, API và business semantics.

## 8. Công bố trong catalog, discovery và onboarding consumer

Thông tin công bố chỉ hữu ích nếu consumer **tìm thấy và hiểu nó** trước khi dùng.

Một trang data product/catalog thực tế có thể hiển thị:

| Nhóm hiển thị | Nội dung người dùng nhìn thấy |
| --- | --- |
| Nhận diện | Tên, mô tả, domain, môi trường, owner, mức hỗ trợ |
| Mục đích | Use case đúng, giới hạn và các trường hợp **không** nên sử dụng |
| Schema | Cột, kiểu, nullability, grain, primary/business key, sample đã làm sạch |
| Metric definitions | Quy tắc tính, timezone, currency, version và ví dụ |
| Trạng thái dữ liệu | Snapshot hiện tại, `published_at`, `source_watermark`, freshness |
| Chất lượng | SLO, kết quả test gần nhất, coverage, sự cố còn mở |
| Lịch | Schedule/timezone, next expected publication, holiday/maintenance |
| Truy cập | Quyền cần có, mục đích dùng hợp lệ, cách xin quyền, chính sách phân loại |
| Lineage | Producer, upstream sources và các downstream đáng chú ý |
| Thay đổi | Changelog, deprecation, migration, thời hạn hỗ trợ |
| Vận hành | On-call, incident, feedback và kênh đăng ký nhận thông báo |

Cần công bố **metadata kiểm soát được** mà không làm lộ dữ liệu nhạy cảm; không mở quyền đọc bảng chỉ vì đã công bố sự tồn tại của bảng trong catalog.

### 8.1. Ví dụ cách consumer truy vấn an toàn

```sql
-- Consumer biết rõ grain và chọn cột cần dùng.
SELECT
  business_date,
  region_id,
  completed_orders,
  revenue_vnd
FROM gold.daily_order_revenue
WHERE business_date >= DATE '2026-12-01'
  AND business_date <  DATE '2026-12-16'
ORDER BY business_date, region_id;
```

SQL ở trên minh họa semantics truy vấn ngày; cần xác nhận quyền đọc, tính ổn định của version phục vụ, timezone logic của `business_date` và các limit truy vấn theo engine. Nếu bảng có snapshot/time travel, client quan trọng có thể cần dùng **phiên bản đã ghim** cho báo cáo chốt kỳ; cú pháp phiên bản phụ thuộc Delta/Iceberg/Hudi/warehouse.

**Không khuyến khích mặc định `SELECT *` làm interface lâu dài**: thêm cột/đổi kiểu hoặc bật trường nhạy cảm có thể khiến consumer bị ảnh hưởng. Truy vấn nên chọn trường cần thiết và xử lý lỗi “dataset stale/unavailable” đúng contract.

### 8.2. Dữ liệu mẫu và documentation

Ví dụ mẫu phải ghi đơn vị, timezone và ý nghĩa:

```text
business_date | region_id | completed_orders | revenue_vnd
2026-12-15    | R01       | 120              | 9400000
2026-12-15    | R02       | 45               | 3100000
```

Đây là **số liệu giả định**, không phải dữ liệu kinh doanh thật. Một mẫu tốt còn cần nêu: dữ liệu không có dòng `R03` nghĩa là gì, tổng doanh thu có bao gồm hoàn tiền hay không, cách đối chiếu với snapshot nguồn và tần suất ngày cũ có thể thay đổi khi late events tới.

## 9. Lịch cập nhật, quyền truy cập và vòng đời dữ liệu

### 9.1. Lịch công bố cũng là cam kết vận hành

Khi producer thay đổi giờ refresh hoặc có bảo trì, consumer cần được biết:

- Có phiên bản last-good còn đọc được hay không; nó cũ bao lâu.
- Những truy vấn hoặc dashboard nào chạm hạn dùng.
- Lần cập nhật mới dự kiến theo chính sách, **không phải dự đoán chắc chắn chưa được xác minh**.
- Hệ thống sẽ trả stale-with-warning, fallback hoặc lỗi/không phục vụ theo contract.
- Khi nào báo động và ai chịu trách nhiệm điều phối, kể cả data owner consumer.

Nên thiết kế consumer subscription: thông báo `contract_changed`, `snapshot_published`, `quality_gate_failed`, `freshness_slo_breached` và `dataset_deprecated` khi kiến trúc hỗ trợ. Các sự kiện cần định danh/idempotency để consumer không xử lý hai lần do retry.

### 9.2. Công bố dữ liệu không làm mất quyền riêng tư

Ngay cả bảng aggregate cũng có thể tiết lộ thông tin khi nhóm quá nhỏ hoặc join với nguồn khác. Metadata và hợp đồng cần:

- Phân loại sensitivity, purpose và owner, chính sách RBAC/ABAC, row/column access, masking.
- Quy định retention và thời điểm xóa đối với bảng chính, bảng thử, cache, bản xuất, snapshot và backup.
- Chỉ dẫn consumer không sao chép dữ liệu sang kho ngoài quản trị nếu chưa được phép.
- Quy trình cập nhật/xóa khi có yêu cầu quyền riêng tư; cache của consumer và bản export cũng cần trong phạm vi đánh giá.
- Audit ai truy cập/công bố/cấp quyền; metadata nên có least privilege.

Không gửi secret, SQL chứa literal PII hoặc dữ liệu thô vào alert catalog, log và ví dụ tài liệu.

### 9.3. Consumer contract không phải “hợp đồng bất biến mãi mãi”

Thỏa thuận có hiệu lực theo version và thời gian. Khi thay đổi security policy hoặc điều kiện pháp lý, đôi khi phải thu hồi quyền/xóa dữ liệu **ngay cả trước** thời hạn deprecation cũ. Cần phối hợp owner để giữ tính đúng và giải thích sự khác biệt giữa thay đổi sản phẩm thông thường và nghĩa vụ tuân thủ.

## 10. Quan sát việc công bố và quản lý sự cố

### 10.1. Từ tín hiệu kỹ thuật đến tác động consumer

Một DAG fail không đồng nghĩa dataset đang phục vụ sai; nếu last-good vẫn thỏa freshness SLO, consumer có thể chưa bị ảnh hưởng. Ngược lại, job `SUCCESS` với dữ liệu sai đã được publish có thể là sự cố nghiêm trọng.

```mermaid
flowchart TD
    A["Pipeline / Data quality alert"] --> B["Xác định product, snapshot, window"]
    B --> C["Kiểm tra last published version + SLA"]
    C --> D["Tra lineage + consumer registry"]
    D --> E{"Consumer đã dùng dữ liệu lỗi?"}
    E -- "Có" --> F["CONFIRMED_IMPACTED"]
    E -- "Chưa, nhưng sắp tới hạn" --> G["AT_RISK"]
    E -- "Chưa đủ metadata" --> H["INCONCLUSIVE"]
    F --> I["Incident + containment + backfill"]
    G --> I
    H --> I
    I --> J["Quality verify + republish"]
    J --> K["Consumer refresh verified"]
```

Cần tách *producer recovered* và *consumer recovered*. Nếu bản gold đã sửa nhưng dashboard vẫn cache bản sai, sự cố ở consumer chưa hoàn tất.

### 10.2. Metric/alert nên có

| Metric | Ý nghĩa |
| --- | --- |
| `last_successful_publish_timestamp` | Thời điểm snapshot mới nhất vượt gate |
| `serving_source_watermark_timestamp` | Mốc tiến độ nguồn của snapshot đang phục vụ |
| `serving_data_age_seconds` | Freshness theo định nghĩa contract, đo trên **serving version** |
| `contract_violations_total` | Số kiểm thử contract fail theo version/độ nghiêm trọng |
| `quality_gate_rejections_total` | Candidate bị chặn không publish |
| `completeness_ratio` | Tỷ lệ dữ liệu hợp lệ / kỳ vọng trên cửa sổ đã xác định |
| `reconciliation_diff_vnd` | Chênh lệch metric tài chính nếu có baseline đáng tin |
| `scheduled_publish_missed_total` | Lượt công bố không đạt deadline |
| `consumer_refresh_lag_seconds` | Consumer chậm bao lâu sau producer publish |
| `schema_compatibility_failures_total` | Đổi schema/contract gây lỗi |
| `published_contract_version` | Phiên bản contract đang phục vụ |
| `consumer_owner_coverage_ratio` | Tỷ lệ consumer đăng ký owner, kênh cảnh báo và SLO |

Khi một bài quality test fail trước publish, cảnh báo nên cho biết asset, rule, window, input manifest, candidate version, expected/observed, last-good version, freshness và consumer có nguy cơ. Khi consumer đã dùng bản sai, severity cần xét hậu quả nghiệp vụ và SLA, không chỉ số lượng test thất bại.

### 10.3. Runbook khi candidate chất lượng không đạt

1. Giữ candidate ở trạng thái `QUARANTINED`; ngăn promote và cache invalidation cho bản lỗi.
2. Xác nhận last-good có còn đạt SLO hay không; nếu quá hạn, hiển thị `STALE` hoặc ngừng phục vụ theo policy, không im lặng.
3. Tìm nguyên nhân từ source, schema drift, transform, late events, CDC deletes hoặc metadata/permission.
4. Dò lineage và người dùng trọng yếu; thông báo ai bị ảnh hưởng hoặc có nguy cơ, kèm bằng chứng.
5. Sửa nguồn/code/contract theo quy trình phê duyệt; replay/backfill **idempotent** đúng phạm vi.
6. Tạo candidate mới, chạy lại contract + quality + reconciliation và xác nhận dataset version.
7. Promote an toàn, cập nhật catalog, snapshot pointer, watermark, changelog và thông báo consumer.
8. Xác nhận dashboard/API đã refresh, không còn đọc bản lỗi/stale, dữ liệu thỏa SLO; mới đóng incident.
9. Ghi postmortem, test regression và lý do thay đổi quy trình nếu có.

## 11. Quy trình triển khai contract-as-code theo DataOps

Hợp đồng có giá trị nhất khi đi cùng workflow phát triển, không bị sửa trực tiếp trong trang tài liệu rồi bỏ quên CI.

```mermaid
flowchart LR
    A["PR: schema + semantics + SLO + schedule"] --> B["Compatibility / privacy review"]
    B --> C["CI: parse + test contracts"]
    C --> D["Build dbt/Spark artifacts"]
    D --> E["Staging/shadow cùng input"]
    E --> F["Quality + freshness + reconciliation"]
    F --> G{"Owner approve?"}
    G -- "No" --> A
    G -- "Yes" --> H["Publish version + catalog docs"]
    H --> I["Monitor + consumer acknowledgment"]
```

### 11.1. Checklist review trong Pull Request

| Chủ đề | Câu hỏi phải trả lời |
| --- | --- |
| Schema | Cột nào thêm/xóa/đổi kiểu, nullability và constraint có thay đổi? |
| Semantics | Grain, timezone, currency, filter và metric definition có giữ nguyên? |
| Access | Có cột nhạy cảm mới, thay đổi tenant scope hoặc quyền không? |
| Quality | Rule nào thêm/sửa, có baseline/expected và sample đủ đại diện? |
| Schedule | Có đổi cutoff, timezone, backfill, SLA hoặc giờ publish? |
| Compatibility | Những consumer nào có thể vỡ và đã thử trên staging/shadow chưa? |
| Runtime | Adapter dbt/Spark/connector có hỗ trợ schema và table format mới? |
| Rollback | Có thể phục vụ bản cũ mà không làm sai bảng/CDC/checkpoint? |
| Docs/catalog | Mẫu và field descriptions được cập nhật cùng version code? |
| Approval | Owner, steward/security và consumer quan trọng đã phê duyệt nếu cần? |

Chỉ cần một file hợp đồng YAML chưa tạo ra hệ thống tự động. Phải có mã chuyển đổi metadata sang kiểm thử, CI kiểm được contract diff và bước gate chặn publish thực tế. Nếu tool không hỗ trợ, ghi rõ ràng phần được kiểm thủ công và owner chịu trách nhiệm.

### 11.2. Version và chứng cứ phát hành

Gắn các liên kết:

```text
Git commit / image digest
  -> dbt/Spark run ID
  -> input snapshot / source offsets
  -> candidate data version
  -> schema + contract + quality test evidence
  -> published snapshot + timestamp
  -> catalog documentation version
  -> consumer refresh/acknowledgment
```

Khi xảy ra incident, chuỗi này giúp biết **bản nào đang được phục vụ, chất lượng tại lúc publish ra sao, dữ liệu nguồn là bản nào và consumer nào đã tiếp nhận**.

## 12. Tình huống thực hành: công bố bảng doanh thu theo giờ

Nhóm Data Engineering vận hành bảng `finance.daily_order_revenue` cho hai consumer: Dashboard Finance và API phân tích. Hợp đồng mẫu quy định:

- **Grain:** một dòng cho mỗi `(business_date, region_id)`.
- **Bắt buộc:** `business_date`, `region_id`, `completed_orders`, `revenue_vnd` không null; unique grain.
- **Ngưỡng đầy đủ:** ít nhất **99,5%** so với manifest nguồn đáng tin trong cửa sổ đã chốt.
- **Đối soát doanh thu:** chênh lệch **0 VND** với baseline cùng ngữ nghĩa và kỳ đã hoàn tất.
- **Schedule:** phút 05 và phút 35 mỗi giờ theo UTC; một lần publish bình thường không quá 8 phút sau khi bắt đầu.
- **Freshness:** `now_utc − source_watermark_utc` của bản đang phục vụ không quá **45 phút**.
- **Consumer:** Finance phải thấy trạng thái stale khi quá hạn; API không được tự khẳng định dữ liệu mới nếu freshness vi phạm.

Lúc **10:40 UTC**, các số liệu được quan sát:

| Chỉ số | Giá trị |
| --- | --- |
| Snapshot đang phục vụ | `snap-1041` |
| Bản này được publish | 10:13 UTC |
| `source_watermark_utc` của `snap-1041` | 09:52 UTC |
| Candidate mới | `snap-1042`, chưa publish |
| Số đơn kỳ vọng theo manifest cho cửa sổ candidate | 10.000 |
| Số đơn hợp lệ đã được nhận ở candidate | 9.950 |
| Số nhóm khóa `(business_date, region_id)` trùng trong bảng candidate | 3 |
| Số dòng null trường bắt buộc trong bảng candidate | 0 |
| Chênh lệch tổng doanh thu candidate so với baseline cùng cửa sổ | 150.000 VND |
| Thời điểm kiểm tra | 10:40 UTC |

**Yêu cầu người học:**

1. Tính completeness ratio của candidate theo mẫu số đã cho. Nó có đạt ngưỡng 99,5% không? Vì sao **vẫn không thể publish** dù chỉ số này đạt?
2. Tính freshness age của snapshot đang phục vụ lúc 10:40 và so với SLO 45 phút. Có thể gọi toàn bộ data product “đạt SLO” không?
3. Giải thích vì sao `published_at_utc=10:13` **không** cho biết dữ liệu mới đến 10:13.
4. Xây bảng quyết định `PUBLISHED` / `QUARANTINED` / `STALE` cho snapshot hiện tại và candidate, cùng cách hiển thị cho Dashboard Finance và API.
5. Nếu lịch 10:35 đang chạy chưa xong lúc 10:40, có thể kết luận đó là job thất bại chỉ từ giờ hiện tại không? Cần những timestamp và log gì để xác nhận?
6. Đề xuất ít nhất sáu trường catalog mà consumer bắt buộc được xem trước khi tích hợp dữ liệu.
7. Giả sử nhóm muốn đổi `business_date` từ giờ Việt Nam sang UTC nhưng giữ tên cột và kiểu `DATE`. Đây là thay đổi tương thích hay breaking về ngữ nghĩa? Mô tả cách nâng contract và chuyển consumer.
8. Thiết kế một quality gate để kiểm tra uniqueness, nullability, completeness và doanh thu, đồng thời giữ last-good không bị ghi đè khi candidate fail.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Completeness = `9.950 / 10.000 = 0,995 = 99,5%`, **vừa đúng ngưỡng**. Nhưng candidate có **3 nhóm khóa trùng** và **chênh 150.000 VND**, vi phạm hai điều kiện bắt buộc nên gate **FAIL** và phải `QUARANTINED`.
- Freshness của snapshot đang phục vụ = `10:40 − 09:52 = 48 phút`, vượt SLO 45 phút **3 phút**. Bản đã publish `snap-1041` vẫn là last-known-good theo chất lượng trước đó nhưng đang **STALE**. Không được quảng bá product là “fresh” chỉ vì job trước đó thành công.
- `published_at` là lúc đầu ra được mở phục vụ, không phải event-time/cutoff tiến độ nguồn. Watermark phải được kiểm chứng theo semantics upstream.
- Hiển thị tài liệu `snap-1041` kèm nhãn stale, timestamp và cảnh báo nếu chính sách cho phép; nếu API không cho phép trả stale thì thông báo không đáp ứng SLO theo hợp đồng. Candidate chưa được phục vụ, không invalidation cache sang phiên bản lỗi.
- Mốc 10:35 cộng thời gian tối đa 8 phút có thể đến 10:43 trong điều kiện job bắt đầu ngay và thỏa runtime giả định; lúc 10:40 **chưa đủ căn cứ** khẳng định job này fail. Cần `scheduled_at`, `started_at`, queue delay, trạng thái run, quality gate, `published_at` thực tế và retry/deadline policy. Vi phạm freshness của serving data vẫn phải cảnh báo độc lập.
- Catalog nên công bố schema/grain/semantic, contract version, owner, quality checks/observed results, freshness/SLO, schedule/timezone, published data version, permissions, lineage, policy deprecation.
- Đổi timezone ngày nghiệp vụ là **semantic breaking**, dù type không đổi. Cần contract/version mới, migration và test consumer, có thể phục vụ song song bản cũ, thông báo/phê duyệt trước cutover.
- Gate: chạy tests trên candidate, chỉ promote khi toàn bộ critical test PASS; metadata/quality evidence gắn snapshot, atomic publish khi có thể; khi fail giữ bản cũ, gắn `STALE` nếu quá hạn và điều tra/backfill.

</details>

## 13. Checklist sẵn sàng công bố data product

- [ ] Có định danh data product, môi trường, owner, support contact và consumer registry.
- [ ] Schema công bố đầy đủ kiểu, nullability, grain, key, timezone, đơn vị và giá trị đặc biệt.
- [ ] Metric definition/semantics được duyệt; có ví dụ làm rõ hoàn tiền, late events và dòng không tồn tại.
- [ ] Có contract version, lịch sử thay đổi, policy compatibility/deprecation và ngày hiệu lực.
- [ ] Schema/semantic contract được triển khai thành kiểm thử có thể chạy trong CI và trước publish.
- [ ] Quality policy có SLI, SLO, mẫu số, ngưỡng, cửa sổ đo và cách xử lý ngoại lệ.
- [ ] Kết quả chất lượng quan sát thực được gắn với candidate/published snapshot version và evidence.
- [ ] Schedule nêu timezone, cutoff, data interval, retry, max runtime, lag và backfill policy.
- [ ] `published_at`, `source_watermark`, `data_version` phản ánh bản thực đang phục vụ.
- [ ] Candidate và published result tách biệt; không đưa bản FAIL tới consumer hoặc cache.
- [ ] Có publish/snapshot pointer an toàn, versioned cache/invalidation và đường rollback phù hợp.
- [ ] Consumer biết cách truy vấn, yêu cầu quyền, giới hạn sử dụng, SLA, stale/error behavior và kênh hỗ trợ.
- [ ] Có lineage tới nguồn và consumer trọng yếu, đánh giá tác động trước breaking change.
- [ ] Phân loại quyền, retention, masking, xóa dữ liệu/cached outputs và audit được áp dụng.
- [ ] Metric freshness, failed gate, contract drift, consumer lag và issue escalation được theo dõi.
- [ ] Việc đóng sự cố đòi hỏi consumer đã đọc dữ liệu phục hồi, không chỉ producer chạy lại thành công.

**Ghi nhớ:** dữ liệu chỉ thực sự “sẵn sàng cung cấp” khi người dùng biết **nó gồm gì, ý nghĩa ra sao, được tin đến mức nào, được cập nhật khi nào và điều gì xảy ra nếu cam kết bị vi phạm**. Công bố schema, hợp đồng, chất lượng và lịch cập nhật là cách biến đầu ra kỹ thuật từ dbt/Spark/lakehouse thành một giao diện dữ liệu có trách nhiệm, có thể kiểm thử, truy vết và vận hành theo DataOps.
