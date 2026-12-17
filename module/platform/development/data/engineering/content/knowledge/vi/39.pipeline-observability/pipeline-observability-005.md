# Liên kết cảnh báo với lineage và mức ảnh hưởng tới consumer

Trong chương **Quan sát pipeline** của module **DATA_ENGINEERING**, không đủ để biết một DAG Airflow thất bại, một job Spark tăng độ trễ hay một bài kiểm thử dbt báo sai. Câu hỏi vận hành quan trọng hơn là: **dữ liệu nào không còn đáng tin, những consumer nào có khả năng chịu ảnh hưởng, mức ảnh hưởng đến đâu và ai cần được thông báo trước?**

Một cảnh báo về bảng `silver.orders` có thể liên quan đến dashboard doanh thu, mart chăm sóc khách hàng, feature store, API dữ liệu và báo cáo đối tác. Nhưng **không phải mọi đối tượng downstream đều chắc chắn bị ảnh hưởng**: có consumer chưa cập nhật, có consumer chỉ đọc cột khác, có bộ đệm sử dụng bản dữ liệu tốt cuối cùng và có nhánh đã được chặn bởi quality gate. Để xử lý đúng, hệ thống phải kết hợp **tín hiệu observability + data lineage + metadata consumer + bằng chứng thực thi tại thời điểm sự cố**.

Bài viết hướng dẫn cách biểu diễn thông tin này, gắn một alert với phạm vi ảnh hưởng, phân biệt *at risk* và *confirmed impacted*, phân cấp mức nghiêm trọng, chống bão cảnh báo, điều phối xử lý sự cố và kiểm chứng khôi phục cho cả batch lẫn streaming.

**Mục tiêu học tập:** sau bài, người học có thể xây mô hình liên kết alert–asset–consumer; xác định đường lan truyền bằng dataset/column lineage; sử dụng freshness, chất lượng dữ liệu, data contract và SLA để ưu tiên; thiết kế logic phân tích tác động, tuyến thông báo, runbook và bài tập định lượng tình huống thực tế.

## 1. Từ “job lỗi” đến “consumer bị ảnh hưởng”

### 1.1. Ba lớp thông tin khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Observability signal** | Hệ thống đang sai hoặc bất thường như thế nào? | `null_rate(amount_vnd)=2%`, ngưỡng chấp nhận `0%` |
| **Lineage / dependency** | Dữ liệu đi từ đâu tới đâu và qua phép biến đổi nào? | `silver.orders.amount_vnd → gold.daily_revenue.revenue_vnd` |
| **Consumer / business context** | Ai sử dụng đầu ra và tác động thực tế là gì? | Dashboard tài chính do nhóm Finance sở hữu, cần số liệu trước 11:00 |

Một alert tốt không chỉ mang tên job. Nó cần **định danh asset**, phạm vi dữ liệu, loại lỗi, thời điểm, đường lineage và consumer liên quan. Nếu alert chỉ nói `SparkTaskFailed`, người trực khó biết một dashboard đã phát hành số liệu sai hay chỉ có một nhánh thử nghiệm lỗi.

**Consumer** trong ngữ cảnh này không chỉ là người dùng cuối. Nó có thể là:

- Bảng/mart downstream được materialize bằng dbt hoặc Spark.
- Dashboard BI, báo cáo gửi định kỳ hoặc truy vấn quản trị.
- API phục vụ sản phẩm và ứng dụng vận hành.
- Feature store, mô hình ML, hệ thống ra quyết định tự động.
- Hệ thống nội bộ, bên thứ ba hoặc job xuất dữ liệu theo hợp đồng.

### 1.2. Các trạng thái tác động phải tách bạch

| Trạng thái | Khi nào dùng | Hành động |
| --- | --- | --- |
| `POTENTIAL / AT_RISK` | Có đường lineage và điều kiện có thể lan truyền, **chưa có bằng chứng consumer đã đọc dữ liệu lỗi** | Theo dõi thời điểm cập nhật, chuẩn bị chặn phát hành |
| `CONFIRMED_IMPACTED` | Có bằng chứng phiên bản/batch lỗi đã được consumer tiếp nhận, hoặc SLO của chính consumer đã vi phạm | Thông báo owner, khắc phục dữ liệu và đánh giá hậu quả |
| `NOT_IMPACTED` | Có căn cứ loại trừ: không dùng cột lỗi, chưa đọc batch lỗi, quality gate đã chặn | Ghi bằng chứng loại trừ và phạm vi |
| `UNKNOWN / INCONCLUSIVE` | Thiếu lineage, watermark, log truy vấn hoặc metadata cần thiết | Mở điều tra, không báo an toàn khi chưa đủ bằng chứng |
| `RECOVERING / VERIFIED` | Đang sửa hoặc đã chứng minh consumer trở lại trạng thái đạt yêu cầu | Đối soát và đóng incident theo checklist |

Một downstream nằm trong graph **không tự động bằng** đã bị hỏng; ngược lại, thiếu đường lineage trong catalog **không chứng minh** downstream không liên quan.

## 2. Chuẩn hóa alert để liên kết được với dữ liệu

Cảnh báo có thể đến từ scheduler, Spark metrics, dbt tests, data-quality engine, schema registry, warehouse query log, ứng dụng hoặc giám sát SLA. Trước khi dò lineage, nên chuẩn hóa chúng thành một **alert envelope**.

### 2.1. Những trường tối thiểu

| Nhóm thông tin | Field đề xuất | Ý nghĩa |
| --- | --- | --- |
| Định danh | `alert_id`, `fingerprint` | Phân biệt sự kiện và gom alert trùng |
| Đối tượng | `asset_id`, `field_path`, `environment` | Dataset/cột nào, prod hay staging |
| Loại sự cố | `signal_type`, `check_id`, `contract_version` | Freshness, completeness, schema, task failure, cost |
| Giá trị | `observed_value`, `threshold`, `unit` | Biết mức lệch có ý nghĩa |
| Phạm vi | `partition`, `data_interval_start/end`, `event_time_range` | Batch/cửa sổ nào có nguy cơ |
| Bằng chứng | `run_id`, `job_id`, `dataset_version`, `input_manifest` | Lần chạy và phiên bản dữ liệu cụ thể |
| Thời điểm | `detected_at_utc`, `evaluated_at_utc` | Tách thời điểm lỗi và lúc đo |
| Truy vết | `trace_id`, `deploy_version`, `producer_id` | Nối pipeline với code và hệ thống thực thi |
| Vận hành | `owner`, `severity_hint`, `status` | Tuyến xử lý ban đầu, không thay đánh giá tác động |

Ví dụ một sự kiện đã được chuẩn hóa (cấu trúc minh họa, **không phải schema API chuẩn của công cụ cụ thể**):

```json
{
  "alert_id": "dq-20261216-1010-orders-amount",
  "fingerprint": "prod:silver.orders:amount_vnd:not_null:batch-418",
  "environment": "prod",
  "asset_id": "lakehouse.silver.orders",
  "field_path": "amount_vnd",
  "signal_type": "DATA_QUALITY",
  "check_id": "not_null",
  "observed_value": 0.02,
  "threshold": 0.0,
  "unit": "fraction",
  "batch_id": "batch-418",
  "dataset_version": "snapshot-912",
  "run_id": "orders-etl-418",
  "detected_at_utc": "2026-12-16T10:10:00Z",
  "status": "FIRING"
}
```

Không gửi row payload, email, số tài khoản, token hoặc thông tin định danh nhạy cảm vào alert chỉ để phục vụ tìm kiếm. Các khóa cần cho điều tra chi tiết nên nằm trong kho bằng chứng giới hạn quyền.

### 2.2. Alert theo loại sự cố

| Loại | Ví dụ | Điều cần lưu khi phân tích |
| --- | --- | --- |
| **Freshness** | Batch cuối trễ 75 phút, SLO 30 phút | Dựa trên event-time/available-time nào; partition/consumer nào cần dữ liệu mới |
| **Completeness** | Chỉ nạp 92% file mong đợi | Manifest đầu vào, window thiếu, có biết được số lượng kỳ vọng không |
| **Quality** | `amount_vnd` có 2% null | Cột lỗi, các bản ghi và tập điều kiện bị ảnh hưởng |
| **Schema/contract** | Cột `order_id` đổi kiểu; giá trị enum mới | Ai sử dụng cột, khả năng parse, policy compatibility |
| **Job failure** | dbt materialization thất bại | Có giữ dữ liệu tốt cũ không, downstream đã chạy chưa |
| **Streaming lag** | Consumer lag tăng và watermark đứng | Time window chưa hoàn tất, giới hạn late events, checkpoint |
| **Security/availability** | Sink truy cập bị từ chối | Có mất dữ liệu hay chỉ chậm, cần quyền xử lý sự cố riêng |

**Một job thành công không có nghĩa dữ liệu đúng**, và một job lỗi không nhất thiết làm consumer lập tức sai nếu dữ liệu cuối cùng vẫn còn dùng được trong giới hạn SLA. Cần phân tích **chất lượng thực tế của dataset** và **hợp đồng phục vụ của consumer**.

## 3. Xây dựng lineage graph có thể dùng để điều tra

### 3.1. Mô hình phụ thuộc

Một graph lineage tối thiểu gồm:

- **Node:** dataset, phiên bản bảng, cột, job, dashboard, feature, API hoặc consumer.
- **Edge:** đọc/ghi hoặc phép biến đổi có hướng từ upstream tới downstream.
- **Metadata:** môi trường, ownership, thời điểm hiệu lực, grain, cột đầu vào/cột đầu ra, kiểu biến đổi, source code/manifest version, mức tin cậy.
- **Quan hệ vận hành:** lịch cập nhật, SLA, tần suất sử dụng, nhóm ưu tiên, khả năng chặn publish, data contract.

```mermaid
flowchart LR
    A["Ứng dụng đơn hàng"] --> B["bronze.order_events"]
    B --> C["silver.orders"]
    C --> D["gold.daily_revenue"]
    C --> E["gold.customer_activity"]
    C --> F["features.customer_recency"]
    D --> G["Dashboard Finance"]
    E --> H["Dashboard Operations"]
    F --> I["Scoring Service"]
    C --> J["Export đối tác"]
    X["Alert: silver.orders.amount_vnd null"] -.-> C
```

Sơ đồ ở mức dataset cho thấy các đường **có thể** lan truyền. Khi alert nhắm tới cột `amount_vnd`, phải xét **column-level lineage**:

| Cột nguồn bị lỗi | Đường liên kết đã xác minh | Nhận định |
| --- | --- | --- |
| `silver.orders.amount_vnd` | `gold.daily_revenue.revenue_vnd → Dashboard Finance` | Có khả năng ảnh hưởng |
| `silver.orders.amount_vnd` | `exports.partner_settlement.payable_vnd` | Có khả năng ảnh hưởng khi export chạy |
| `silver.orders.customer_id` và `completed_at` | `gold.customer_activity → Dashboard Operations` | Không có bằng chứng dùng `amount_vnd`, có thể loại trừ **nếu mapping đầy đủ** |
| `silver.orders.customer_id` và `completed_at` | `features.customer_recency → Scoring Service` | Không phụ thuộc `amount_vnd` theo mapping hiện tại |

Một field có thể được sử dụng gián tiếp trong điều kiện `WHERE`, `JOIN`, `CASE`, filter hoặc phép phân nhóm dù nó không xuất hiện ở cột output. Vì vậy, lineage cột cần bao gồm **dependency do điều kiện** khi công cụ hỗ trợ; chỉ dựa vào danh sách cột được chọn có thể bỏ sót.

### 3.2. Khác biệt giữa lineage khai báo và lineage quan sát

| Nguồn lineage | Có ích cho | Hạn chế |
| --- | --- | --- |
| dbt manifest / mô hình `ref`, `source` | DAG phụ thuộc và version model | SQL động, thủ tục ngoài dbt, consumer ad hoc có thể không đầy đủ |
| Airflow task/DAG và asset events | Producer, task dependencies, thời điểm chạy | Phụ thuộc task không luôn trùng phụ thuộc dữ liệu/cột |
| Spark/OpenLineage instrumentation | Sự kiện thực thi và input/output dataset | Mức độ chi tiết phụ thuộc integration, job type, cấu hình |
| Query history / SQL parsing | Consumer thật đã đọc dataset/cột nào | Phụ thuộc chính sách log, retention, SQL động và quyền truy cập |
| Catalog/BI metadata | Dashboard, owner, mô tả, SLA | Metadata có thể cũ, export thủ công có thể không được khai báo |
| Hợp đồng nguồn–đích | Schema, grain, nghĩa vụ phát hành | Không chứng minh dataset thực đã được tiêu thụ |

**Lineage khai báo** nói đường nào *có thể* tồn tại; **lineage runtime/query usage** giúp biết đường nào đã được đi qua trong thời gian sự cố. Kết hợp cả hai, gắn version và thời điểm là cách giảm false positive.

### 3.3. Đồ thị phải có thời điểm hiệu lực

Khi một model dbt đổi nguồn từ `silver.orders` sang `silver.orders_v2`, graph hiện tại không nhất thiết mô tả tác động của sự cố tháng trước. Một edge có thể lưu:

```yaml
upstream: lakehouse.silver.orders
downstream: lakehouse.gold.daily_revenue
upstream_fields: [amount_vnd, completed_at]
downstream_fields: [revenue_vnd, business_date]
valid_from_utc: "2026-12-01T00:00:00Z"
valid_to_utc: null
producer_release: "revenue-model-v4"
confidence: "verified"
```

Đây là **lược đồ minh họa**. Trong thực tế cần thêm tenant/environment, hướng liên kết, kiểu phép biến đổi và loại bằng chứng. Nếu không có edge history, khi điều tra quá khứ phải đánh dấu **ước lượng**, không tuyên bố chính xác tuyệt đối.

## 4. Thuật toán liên kết alert với các consumer downstream

Quy trình nên bắt đầu bằng **định danh điểm hỏng**, không quét toàn bộ DAG rồi gửi một alert cho mọi nút.

```mermaid
flowchart TD
    A["Alert đã chuẩn hóa"] --> B["Xác định asset, cột, batch/window"]
    B --> C["Truy vấn lineage đúng env + thời gian"]
    C --> D["Duyệt đường downstream / field mapping"]
    D --> E["Đối chiếu publish, query usage, watermark"]
    E --> F{"Bằng chứng tác động?"}
    F -->|Có| G["CONFIRMED_IMPACTED"]
    F -->|Có khả năng, chưa quan sát| H["AT_RISK"]
    F -->|Được chứng minh đã chặn/không liên quan| I["NOT_IMPACTED"]
    F -->|Thiếu bằng chứng| J["INCONCLUSIVE"]
    G --> K["Ưu tiên + thông báo + incident"]
    H --> K
    J --> K
    I --> L["Ghi bằng chứng loại trừ"]
```

Các bước kỹ thuật:

1. **Normalize:** trích asset/cột, check, environment, partition, batch, window, version producer.
2. **Resolve:** lấy graph phù hợp thời điểm và environment, bao gồm edge điều kiện và consumer metadata.
3. **Traverse:** duyệt có hướng tới downstream; chống vòng lặp, loại đường đã xét trùng, giới hạn số hop nếu graph quá lớn nhưng **không tự xem phần chưa duyệt là an toàn**.
4. **Filter theo cột/scope:** kiểm tra cột lỗi có góp vào output/điều kiện của downstream, partition và thời gian có giao nhau không.
5. **Correlate runtime:** xác nhận downstream đã chạy từ dataset version/batch lỗi chưa; đã publish output, refresh dashboard hay gọi API chưa; quality gate có chặn không.
6. **Classify:** phân loại từng consumer là xác nhận ảnh hưởng, nguy cơ, không liên quan đã chứng minh, hoặc thiếu bằng chứng.
7. **Prioritize:** tính độ khẩn cấp dựa trên thời hạn/SLA, mức độ nghiệp vụ, phạm vi và khả năng lan truyền, không chỉ số hop.
8. **Route:** nhóm alert cùng root cause vào incident, gửi đúng owner của nguồn, consumer và nhóm trực phù hợp.
9. **Re-evaluate:** cập nhật trạng thái khi có batch mới, consumer refresh, kết quả kiểm thử hoặc khi incident đã sửa.

**Không đánh đồng reachable với impacted.** Một nút reachable chỉ nói tồn tại đường phụ thuộc trong metadata; cần bằng chứng về phiên bản dữ liệu, cửa sổ thời gian và việc tiêu thụ mới phân loại chắc chắn.

### 4.1. Ví dụ Python: tìm các cột downstream có nguy cơ

Đoạn dưới chỉ minh họa **bước truy tìm theo graph**. Nó không truy vấn catalog, không xác nhận consumer đã đọc dữ liệu và **không tự đánh giá severity**.

```python
from collections import deque

# Đường phụ thuộc cột đã được catalog xác minh; dạng minh họa.
# Mỗi đỉnh có định danh "asset.field".
lineage = {
    "silver.orders.amount_vnd": [
        "gold.daily_revenue.revenue_vnd",
        "exports.partner_settlement.payable_vnd",
    ],
    "gold.daily_revenue.revenue_vnd": [
        "bi.finance.revenue_card",
    ],
    "silver.orders.customer_id": [
        "gold.customer_activity.customer_id",
    ],
}

def reachable_downstream(source: str, graph: dict[str, list[str]]) -> list[str]:
    """Trả về các node downstream duy nhất theo thứ tự BFS."""
    visited = {source}
    queue = deque([source])
    result = []

    while queue:
        current = queue.popleft()
        for downstream in graph.get(current, []):
            if downstream in visited:
                continue
            visited.add(downstream)
            result.append(downstream)
            queue.append(downstream)

    return result

print(reachable_downstream("silver.orders.amount_vnd", lineage))
# ['gold.daily_revenue.revenue_vnd',
#  'exports.partner_settlement.payable_vnd',
#  'bi.finance.revenue_card']
```

Độ phức tạp duyệt cơ bản là `O(V + E)` với V là node và E là edge đã thăm. Graph rất lớn cần thêm index theo asset, scope và time. Nếu có **nhiều đường hợp lệ** tới một consumer, thuật toán trên chỉ trả về consumer duy nhất, không đếm số đường; muốn giải thích đầy đủ phải lưu predecessor hoặc bằng chứng từng edge.

Ở production phải đọc graph từ catalog/lineage service phù hợp, kiểm tra quyền, phân loại những phần thiếu mapping cột, đối chiếu `dataset_version` với dữ liệu consumer đã dùng, và quản lý cache/TTL của chính metadata. Không dùng đoạn BFS để tự gửi thông báo chắc chắn “consumer bị sai”.

## 5. Xác định mức ảnh hưởng tới consumer

Mức ảnh hưởng gồm **bản chất dữ liệu**, **quy mô lan truyền**, **mức khẩn cấp** và **mức độ chắc chắn của bằng chứng**.

### 5.1. Những yếu tố cần tính

| Yếu tố | Ví dụ | Tác động đến quyết định |
| --- | --- | --- |
| Criticality consumer | Thanh toán, tài chính, ML rủi ro, dashboard thử nghiệm | Consumer trọng yếu có mức ưu tiên cao |
| Loại lỗi | Sai số tiền, null khóa chính, dữ liệu trễ, lỗi hiển thị | Sai dữ liệu đã phát hành có thể nghiêm trọng hơn tạm thiếu |
| Độ rộng | Số tenant/đơn hàng/partition bị ảnh hưởng | Phạm vi rộng có khả năng gây hậu quả lớn |
| SLA/SLO | Dashboard phải cập nhật trước 11:00; API cần gần thời gian thực | Tính thời gian đến hạn hoặc mức vi phạm |
| Downstream state | Đã materialize/publish chưa, có dùng bản tốt trước không | Phân biệt xác nhận ảnh hưởng và nguy cơ |
| Khả năng phục hồi | Có thể backfill/idempotent hay phải sửa bút toán thủ công? | Tăng độ khẩn cấp nếu sửa chậm/khó |
| Lineage confidence | Edge column-level xác minh, dataset-level suy đoán | Giảm độ chắc chắn của kết luận, **không nhất thiết giảm ưu tiên điều tra** |
| Data sensitivity | Dữ liệu cá nhân, giao dịch, hợp đồng | Tăng mức kiểm soát/phối hợp, không log dữ liệu nhạy cảm |

**Một ví dụ quy tắc severity mang tính nội bộ**, không phải chuẩn chung:

- **SEV1:** đã xác nhận dữ liệu sai ảnh hưởng quyết định tài chính/giao dịch quan trọng, hoặc vi phạm SLA nghiêm trọng cần xử lý tức thời.
- **SEV2:** consumer quan trọng có nguy cơ gần hạn, hoặc đã ảnh hưởng nhưng phạm vi được kiểm soát và có đường phục hồi.
- **SEV3:** downstream chưa sử dụng batch lỗi, có thời gian xử lý trước hạn, không có tác động hiện tại.
- **SEV4:** môi trường thử nghiệm hoặc tín hiệu không ảnh hưởng consumer đáng kể, nhưng vẫn cần sửa đúng trách nhiệm.

Không dùng severity “càng nhiều consumer thì càng cao” một cách máy móc: một consumer điều khiển thanh toán có thể quan trọng hơn 20 dashboard ít sử dụng.

### 5.2. Đánh giá có bằng chứng thay vì điểm số giả chính xác

Một bảng tác động nên trình bày mỗi consumer cùng **điều kiện xác nhận**:

| Consumer | Đường phụ thuộc | Tình trạng tại thời điểm alert | Trạng thái |
| --- | --- | --- | --- |
| Dashboard Finance | `silver.orders.amount_vnd → gold.daily_revenue.revenue_vnd` | Mart và dashboard đã refresh từ batch lỗi | `CONFIRMED_IMPACTED` |
| Export đối tác | `silver.orders.amount_vnd → partner_settlement.payable_vnd` | Chưa đến lịch export; có thể chặn job | `AT_RISK` |
| Dashboard Operations | Chỉ phụ thuộc `customer_id`, `completed_at` theo mapping đã xác minh | Không dùng cột tiền; kiểm tra đã đủ coverage | `NOT_IMPACTED` |
| Scoring Service | Đọc feature recency từ `completed_at` | Chưa có bằng chứng phụ thuộc cột tiền, nhưng runtime mapping thiếu | `INCONCLUSIVE` cho đến khi xác minh |

Nếu tổ chức dùng impact score, phải công khai trọng số, chuẩn hóa miền giá trị và kiểm tra trên incident lịch sử. **Không tự đặt một công thức rồi coi điểm số là bằng chứng dữ liệu sai**. Nên tách hai trục: `confidence` (độ tin cậy kết luận) và `urgency` (mức khẩn cấp hành động).

## 6. Freshness và cửa sổ thời gian: không chỉ là phụ thuộc tĩnh

Với cảnh báo chậm dữ liệu, cùng một graph có thể tạo tác động khác nhau theo **thời điểm consumer cần dữ liệu**.

Giả sử lúc **10:00 UTC**, dữ liệu mới nhất đã sẵn sàng ở `silver.orders` có `max(event_time)=08:40 UTC`. Tuổi dữ liệu theo sự kiện là **80 phút**. SLO upstream yêu cầu không vượt **30 phút**, nên vượt ngưỡng **50 phút**.

Tuy nhiên:

- Dashboard tài chính chỉ cần số liệu tới 09:30 trước 10:15: tại 10:00 **có nguy cơ** không đáp ứng deadline, nhưng chưa thể tuyên bố SLA đã vi phạm.
- Dashboard vận hành yêu cầu dữ liệu không cũ quá 30 phút **tại mọi lần đánh giá**. Nếu dữ liệu hiển thị chỉ tới 08:40 và có log refresh xác nhận, thì đã vi phạm tại 10:00.
- Feature phục vụ model phải mới trong 20 phút, nhưng nếu feature store có nguồn bổ sung khác thì phải đo trực tiếp `feature_timestamp`, không suy ra chỉ từ upstream lag.

Cần tách **bốn mốc thời gian**: event time, ingestion/available time, materialization/publish time và thời điểm consumer thực sự đọc/refresh. Tính freshness tại đúng lớp SLO quy định. Trong streaming, `watermark` cho biết trạng thái tiến triển event-time theo semantics của engine, **không đồng nghĩa** mọi record đã được ghi và consumer đã đọc.

### 6.1. Các bằng chứng thời gian thiết yếu

| Trường | Ý nghĩa |
| --- | --- |
| `source_event_watermark` | Mốc sự kiện đã nhận/xử lý theo semantics đang dùng |
| `published_dataset_version` | Bảng/partition/snapshot đang phục vụ |
| `consumer_refresh_at` | Lần dashboard/API/feature cập nhật đầu ra |
| `consumer_input_version` | Phiên bản/batch thực sự được consumer sử dụng |
| `deadline_utc` hoặc `freshness_slo` | Hạn phải đạt theo consumer |
| `data_interval` | Khoảng dữ liệu có mặt trong lần chạy |
| `quality_gate_status` | Dữ liệu lỗi đã bị chặn, quarantine hay vẫn được publish |

Nếu thiếu các mốc, kết luận nên là `INCONCLUSIVE` hoặc `AT_RISK` tùy bằng chứng còn lại, không suy diễn theo tên DAG.

## 7. Kết nối công cụ và dữ liệu quan sát trong kiến trúc DataOps

Một kiến trúc vận hành có thể gồm:

```mermaid
flowchart LR
    OR["Airflow / Orchestrator"] --> EVT["Events + job run metadata"]
    SP["Spark / Streaming"] --> EVT
    DB["dbt models + tests"] --> EVT
    DQ["Quality + schema checks"] --> ALERT["Alert normalizer"]
    EVT --> ALERT
    CAT["Catalog + column lineage"] --> COR["Impact correlator"]
    EVT --> COR
    ALERT --> COR
    OWN["Consumer registry + owners + SLO"] --> COR
    COR --> INC["Incident store / dedup"]
    INC --> N["On-call / consumer owners"]
    INC --> OBS["Dashboard + runbook + audit"]
```

Khi triển khai với công cụ có sẵn:

- **Airflow:** ghi DAG/task run ID, producer/consumer dataset, execution interval, trạng thái, retry, dataset scheduling và log; kiểm tra phụ thuộc thực thay vì coi mọi task edge là lineage cột.
- **Spark:** thu log/sự kiện input–output, application ID, batch ID hoặc micro-batch, checkpoint, tiến độ streaming, watermark, lỗi executor và phiên bản sink; instrumentation theo OpenLineage có thể bổ sung graph nhưng coverage tùy phiên bản/plugin.
- **dbt:** dùng `manifest.json` để hiểu `ref`/`source`, tests và model owners; đối chiếu `run_results.json`, thời gian build và warehouse metadata để biết bản nào đã materialize. Nếu có column-level lineage, phải kiểm chứng tính đầy đủ với SQL thực tế.
- **Data quality:** phát cảnh báo gắn `asset_id` + `column` + `partition` + severity hint, lưu số vi phạm, sample được làm sạch và quy tắc kiểm thử.
- **Catalog và BI:** liên kết bảng tới dashboards, reports, owners, refresh history, usage; xác nhận người nhận cảnh báo thực sự có trách nhiệm với consumer.
- **Incident/on-call:** lưu nhóm sự cố, thay đổi trạng thái, những consumer bị ảnh hưởng, người nhận và quyết định khôi phục.

OpenLineage là hướng tiếp cận trao đổi metadata lineage và sự kiện job; việc dùng chuẩn/integration nào phải phù hợp môi trường thực tế. Đừng giả định một listener hoặc plugin tự động bao phủ tất cả dataset, cột, query ad hoc, feature store hay export. Duy trì **coverage report** và lối khai báo thủ công có owner cho nơi thiếu instrumentation.

### 7.1. Cảnh báo không nên làm gián đoạn pipeline một cách tùy tiện

Ở bước **detection**, hệ thống có thể phát alert nhưng vẫn cần chính sách xác định khi nào dừng publish:

- Lỗi schema phá vỡ contract hoặc sai định danh tài chính: thường cần chặn xuất bản dữ liệu không đáng tin.
- Freshness trễ nhưng bản gần nhất vẫn hợp lệ: có thể tiếp tục phục vụ bản cũ **kèm nhãn stale** theo SLO.
- Một số dòng bị lỗi có thể vào quarantine nếu contract cho phép và không làm sai số liệu tổng hợp.
- Hệ cảnh báo bị mất kết nối không nên âm thầm đánh dấu mọi job là an toàn; cần cơ chế vận hành suy giảm có kiểm soát và cảnh báo thiếu observability.

Quyết định gate thuộc policy sản phẩm/dữ liệu, không nên là hiệu ứng phụ không được review của một alert rule.

## 8. Gom cảnh báo, tránh bão thông báo và định tuyến trách nhiệm

Một lỗi gốc ở `bronze.order_events` có thể gây:

- Airflow ingest failure.
- Spark job retry liên tục.
- dbt source freshness fail.
- Dashboard Finance “stale data”.
- Feature store freshness alert.
- Hàng loạt câu SQL xuống downstream chậm hoặc rỗng.

Nếu tạo một incident độc lập cho mỗi alert, người trực dễ quá tải và bỏ lỡ nguyên nhân chính. Thay vào đó, xây **incident correlation**:

1. Gom theo `environment`, asset/producer gốc, loại lỗi, phạm vi partition/window và khoảng thời gian; lưu tất cả alert con dưới cùng incident.
2. Dùng lineage kết hợp thứ tự thời gian để đề xuất **root-cause candidate**, không coi một edge liên quan là chứng minh nhân quả.
3. Tách một incident nếu có nhiều nguyên nhân độc lập, dù cùng chung một bảng downstream.
4. Thông báo nhóm chịu trách nhiệm **sửa upstream** và các owner consumer trọng yếu **cần biết về tác động**; không spam mọi node trung gian.
5. Chỉ nhắc lại/escalate khi severity tăng, consumer mới bị xác nhận, SLO sắp vi phạm hoặc không có người nhận xử lý.
6. Khi nguồn phục hồi, **không tự đóng ngay**; chờ downstream replay/backfill và xác minh từng consumer.

Ví dụ nội dung thông báo gọn:

> **[SEV2][PROD]** `silver.orders.amount_vnd` vi phạm not-null ở `batch-418` (2% vs 0%). Mart doanh thu và Dashboard Finance đã dùng `snapshot-912`: **confirmed impacted**. Export đối tác 15:00: **at risk**, đã tạm chặn. Dashboard Operations: chưa thấy ảnh hưởng theo lineage cột đã xác minh. Owner ingest: Data Platform; owner dashboard: Finance Analytics. Run ID: `orders-etl-418`; trạng thái: investigating. Không sử dụng số liệu doanh thu mới cho tới khi đối soát hoàn tất.

Thông báo không chứa giá trị PII hoặc dữ liệu thô. Liên kết tới dashboard/incident/bằng chứng nên dùng nơi quản lý quyền phù hợp. Severity và owner cần được bổ sung từ registry, không được đoán từ tên bảng.

## 9. Runbook điều tra và khôi phục theo mức ảnh hưởng

### 9.1. Lưu đồ vận hành

| Giai đoạn | Việc làm | Bằng chứng cần có |
| --- | --- | --- |
| **Detect** | Xác nhận alert, check threshold và freshness của phép đo | Alert ID, query/check version, thời điểm phát hiện |
| **Scope** | Lấy lineage đúng version + consumer registry, rà soát cột/partition | Đường ảnh hưởng, coverage, chủ sở hữu |
| **Confirm** | So data version, publish, query usage và SLA của consumer | Danh sách impacted/at-risk/unknown với lý do |
| **Contain** | Dừng publish, chặn export, dùng last-known-good nếu an toàn | Cấu hình gate, trạng thái consumer, người duyệt |
| **Repair** | Sửa nguồn/transform, chạy lại batch hoặc stream | Commit/version fix, run ID, offset/snapshot |
| **Reconcile** | Đối soát dữ liệu theo key/aggregate và quality checks | Row count, null rate, diff, dữ liệu đến muộn |
| **Recover** | Refresh mart/dashboard, feature store, API và export | Consumer version mới, freshness, SLA |
| **Communicate** | Cập nhật tác động, cảnh báo ngừng/tiếp tục dùng dữ liệu | Timeline, thông báo và xác nhận consumer |
| **Close** | Chỉ đóng sau khi downstream đạt, ghi RCA và đề xuất cải tiến | Verification evidence, owner sign-off |

**Phục hồi nguồn chưa đồng nghĩa phục hồi consumer.** Ví dụ một Spark job đã sửa `silver.orders` nhưng dbt mart vẫn dùng snapshot lỗi; Dashboard Finance vẫn phải được xem là affected cho tới khi mart được rebuild và đối soát xong.

### 9.2. Batch, streaming và backfill

- **Batch:** khóa phạm vi theo partition/batch ID; sau khi sửa nguồn, chạy lại bằng upsert/merge hoặc replace an toàn; kiểm tra số dòng và bảng tham chiếu. Tránh ghi đè ngoài phạm vi dẫn tới mất dữ liệu đã tốt.
- **Streaming:** kiểm tra Kafka offset, consumer lag, checkpoint, watermark và khả năng replay; xử lý sink idempotent để không nhân đôi khi retry. Cửa sổ chưa đóng không nên bị đánh giá như dữ liệu cuối cùng.
- **CDC:** update/delete có thể tới sau; phép tái xử lý phải giữ thứ tự nghiệp vụ và tombstone để bản ghi đã xóa không sống lại.
- **dbt incremental:** lỗi upstream được sửa không nhất thiết khiến bản ghi lỗi cũ tự biến mất; cần kiểm tra unique key, chiến lược merge và phạm vi reprocess.
- **Snapshot/lakehouse:** xác định bảng đã publish version nào, có thể time travel hay quarantine ra sao, cách khôi phục không phá hợp đồng consumer.

### 9.3. Xác nhận đã phục hồi

Đề nghị kiểm chứng đủ bốn điểm:

1. **Signal gốc** đạt trở lại trên đúng data window/partition; không chỉ reset alert state.
2. **Producer** đã ghi phiên bản dữ liệu mới và qua data contract/quality gate.
3. **Consumer** đã refresh/đọc phiên bản tốt, kết quả nghiệp vụ được đối soát, freshness và SLO đạt.
4. **Monitoring** không tiếp tục thấy lag, lỗi repeat/backfill, số dòng trùng hoặc warning mới có liên quan.

Lưu lại sự kiện `verified_at_utc`, phiên bản dataset cuối và ai xác nhận. Nếu chỉ một phần consumer đã phục hồi, giữ incident ở trạng thái **PARTIAL/RECOVERING**, không gộp thành RESOLVED toàn bộ.

## 10. Đo chất lượng chính hệ thống impact analysis

Một công cụ impact analysis có thể cảnh báo nhanh nhưng vô ích nếu lineage không đầy đủ hoặc liên tục báo sai. Cần quan sát **độ đúng và coverage của tính năng observability**:

| Metric | Ý nghĩa |
| --- | --- |
| `lineage_coverage_ratio` | Tỷ lệ asset/job quan trọng có lineage hợp lệ trên tập mục tiêu được xác định |
| `column_lineage_coverage_ratio` | Tỷ lệ đường phụ thuộc cột trọng yếu đã được xác minh |
| `consumer_owner_coverage_ratio` | Tỷ lệ consumer có owner và kênh thông báo hợp lệ |
| `impact_detection_latency_seconds` | Thời gian từ alert tới khi có bản đồ tác động đầu tiên |
| `confirmed_impacted_consumers` | Consumer đã có bằng chứng bị ảnh hưởng, theo incident |
| `at_risk_consumers` | Consumer downstream có nguy cơ nhưng chưa được xác nhận |
| `unknown_consumers` | Consumer không đủ bằng chứng để phân loại |
| `alert_deduplication_ratio` | Mức giảm alert lặp theo incident và cửa sổ |
| `false_positive_impact_rate` | Tỷ lệ kết luận ảnh hưởng bị bác bỏ qua hậu kiểm với tập mẫu |
| `time_to_consumer_recovery` | Từ khi phát hiện tới khi từng consumer đã được xác nhận phục hồi |

Mẫu số của metric coverage phải được định nghĩa; số liệu có thể thay đổi khi catalog phát hiện thêm asset. **Unknown không phải số 0**. Một dashboard có 90% lineage coverage vẫn có thể bỏ sót 10% chứa báo cáo trọng yếu; cần ưu tiên theo criticality chứ không chỉ tỷ lệ trung bình.

### 10.1. Quyền riêng tư và bảo mật của metadata

Lineage và audit có thể lộ tên khách hàng, dữ liệu nhạy cảm qua query text, tên cột, đường file, tham số, dashboard private hoặc chuỗi SQL chứa literal. Áp dụng RBAC/ABAC cho catalog, che dữ liệu trong alert, giới hạn log retention và xác định ai được xem danh sách consumer. Không phát tán sample records chứa PII qua chat hay email. Việc liên kết cảnh báo với consumer không cho phép bỏ qua quyền truy cập dữ liệu gốc.

## 11. Bài tập: phân loại ảnh hưởng và ưu tiên thông báo

Một hệ thống đơn hàng có graph và column mapping **đã xác minh** như sau:

```text
source.orders
    |
bronze.order_events
    |
silver.orders
    |-- amount_vnd --> gold.daily_revenue.revenue_vnd
    |                        |
    |                        +--> Dashboard Finance
    |
    |-- amount_vnd --> exports.partner_settlement.payable_vnd
    |
    |-- customer_id, completed_at --> gold.customer_activity
    |                                  |
    |                                  +--> Dashboard Operations
    |
    +-- customer_id, completed_at --> features.customer_recency
                                       |
                                       +--> Scoring Service
```

Lúc **10:10 UTC ngày 16/12/2026**, rule `not_null` phát hiện **2%** giá trị `silver.orders.amount_vnd` của `batch-418` bị null, trong khi hợp đồng chấp nhận **0%**. Các dữ kiện quan sát thêm:

| Consumer | Bằng chứng tại 10:10 | Deadline/SLO minh họa |
| --- | --- | --- |
| Dashboard Finance | `gold.daily_revenue` đã được build từ `batch-418` lúc 10:04; dashboard refresh từ output đó lúc 10:07 | Phục vụ số liệu tài chính chính xác liên tục |
| Export đối tác | Job xuất file chưa chạy, dự kiến 15:00; có thể tạm chặn | File đúng phải sẵn sàng lúc 15:30 |
| Dashboard Operations | Theo mapping đầy đủ, chỉ đọc `customer_id`, `completed_at`; không có nhánh phụ thuộc `amount_vnd` | Cập nhật theo lịch bình thường |
| Scoring Service | Mapping cho biết chỉ dùng feature recency, nhưng log runtime của một phiên bản model chưa được đối chiếu | Near-real-time, consumer quan trọng |
| Pipeline silver | Job báo `SUCCESS` dù rule not-null báo `FAIL` | Contract not-null bắt buộc |

**Yêu cầu:**

1. Phân loại từng consumer là `CONFIRMED_IMPACTED`, `AT_RISK`, `NOT_IMPACTED` hoặc `INCONCLUSIVE`. Ghi bằng chứng cần bổ sung nếu chưa thể khẳng định.
2. Giải thích vì sao một job Spark `SUCCESS` và một graph dataset-level có kết nối tới mọi downstream **không** đủ để xác nhận mọi consumer bị ảnh hưởng.
3. Lập danh sách người cần thông báo và đề xuất mức ưu tiên **có giải thích**, không chỉ dựa vào số consumer.
4. Đề xuất hành động containment ngay lúc 10:10, trước khi tới lịch export 15:00.
5. Nêu các bước từ sửa dữ liệu ở silver tới khi có thể đánh dấu **Dashboard Finance phục hồi**, kèm ít nhất ba phép kiểm chứng.
6. Nếu sau khi sửa nguồn, Dashboard Finance vẫn đọc mart cũ, incident có được đóng chưa? Vì sao?
7. Đề xuất ít nhất bốn metric theo dõi khả năng phát hiện/định tuyến và thời gian phục hồi consumer.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Finance:** `CONFIRMED_IMPACTED` vì cả mart và dashboard đã sử dụng batch lỗi (cần đối soát metric để lượng hóa hậu quả). **Export:** `AT_RISK`, chưa phát hành nên có thể chặn. **Operations:** `NOT_IMPACTED` trong phạm vi lỗi `amount_vnd` nếu column mapping đầy đủ và không có nhánh ẩn; giữ bằng chứng. **Scoring:** `INCONCLUSIVE` vì runtime mapping chưa xác minh; consumer quan trọng cần điều tra sớm.
- `SUCCESS` chỉ nói tác vụ kết thúc; không chứng minh quality. Dataset-level lineage cho thấy khả năng downstream nhưng không mô tả cột, thời gian refresh, quyền thực thi hoặc dữ liệu đã dùng.
- Cần thông báo owner nguồn/quality gate, on-call data platform, Finance Analytics, chủ export/đối tác và người quản lý Scoring để kiểm tra. Ưu tiên Finance vì số liệu sai đã được phát hành; Scoring cần xác minh ngay do near-real-time dù chưa có bằng chứng ảnh hưởng.
- Chặn publish bản lỗi và tạm dừng export, ghim phiên bản dữ liệu tốt cuối cùng nếu phù hợp và được duyệt, đánh dấu dashboard Finance là không đáng tin, giữ run/snapshot ID và thông báo consumer.
- Sửa rule và dữ liệu nguồn, reprocess `batch-418` bằng phương thức idempotent, chạy test not-null/uniqueness + đối soát doanh thu theo ngày, rebuild `gold.daily_revenue`, refresh dashboard và xác nhận dashboard đọc đúng version, freshness đạt SLO, không còn lỗi downstream.
- **Chưa đóng** khi dashboard vẫn đọc mart lỗi; dữ liệu nguồn tốt không tự sửa giá trị mà consumer đang sử dụng.
- Ví dụ `lineage_coverage_ratio`, `unknown_consumers`, `impact_detection_latency_seconds`, `false_positive_impact_rate`, `time_to_consumer_recovery` và `alert_deduplication_ratio`.

</details>

## 12. Checklist khi nối alert với lineage và consumer

- [ ] Alert có `asset_id`, môi trường, loại check, giá trị/ngưỡng, data window, run ID, dataset version và timestamp.
- [ ] Lineage mô tả hướng producer → consumer và có version/time validity, không chỉ DAG task dependencies.
- [ ] Có column-level mapping và dependency qua filter/join/aggregate ở nhánh trọng yếu.
- [ ] Consumer registry có owner, criticality, refresh schedule, SLO, kênh thông báo và thời gian hiệu lực.
- [ ] Có bằng chứng publish/refresh/query usage để phân biệt `AT_RISK` với `CONFIRMED_IMPACTED`.
- [ ] Có trạng thái `UNKNOWN/INCONCLUSIVE` khi thiếu metadata, không mặc định “an toàn”.
- [ ] Impact analysis xét partition/window, event time, watermark, snapshot và trạng thái checkpoint khi có streaming.
- [ ] Severity dựa trên hậu quả nghiệp vụ, SLA, phạm vi và khả năng phục hồi; confidence tách khỏi urgency.
- [ ] Alert cùng lỗi gốc được gom incident, không gửi bão cảnh báo; vẫn giữ alert con để điều tra.
- [ ] Có tuyến thông báo cho cả owner upstream và owner consumer chịu ảnh hưởng.
- [ ] Runbook chứa phương án chặn phát hành, replay/backfill idempotent, rebuild mart, xác nhận consumer đã đọc bản sửa.
- [ ] Metric theo dõi lineage coverage, độ trễ tìm tác động, false positives và thời gian hồi phục từng consumer.
- [ ] Metadata, log và thông báo được kiểm soát quyền, không chứa payload nhạy cảm.
- [ ] Không đóng incident trước khi các consumer chịu ảnh hưởng được xác minh hoặc phần còn tồn được ghi nhận minh bạch.

**Ghi nhớ:** giá trị của pipeline observability không nằm ở số lượng cảnh báo, mà ở khả năng nhanh chóng trả lời **“dữ liệu nào sai, ai thực sự chịu ảnh hưởng, mức độ khẩn cấp ra sao và khi nào đã phục hồi”**. Lineage giúp tìm phạm vi *có thể* lan truyền; bằng chứng thực thi và dữ liệu consumer giúp xác nhận tác động; SLA/criticality giúp ưu tiên; còn DataOps và runbook biến thông tin đó thành hành động có thể kiểm chứng.
