# Phân biệt dữ liệu phục vụ BI với dữ liệu huấn luyện hoặc suy luận

## Mục tiêu học tập

Một lakehouse có thể lưu cùng một tập sự kiện đơn hàng nhưng cung cấp nhiều **sản phẩm dữ liệu (data product)** rất khác nhau. Dashboard kinh doanh cần doanh thu tổng hợp chính xác theo ngày; đội học máy (machine learning, ML) cần tập dữ liệu lịch sử để huấn luyện; dịch vụ chấm điểm gian lận lại cần thuộc tính khách hàng ngay khi nhận yêu cầu. Ba nhu cầu này khác nhau về **đơn vị bản ghi, ngữ nghĩa thời gian, mức độ trễ cho phép, tính lặp lại, phương thức đọc và cách kiểm soát chất lượng**.

Bài học thuộc chương **Cung cấp dữ liệu** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng luồng batch/real-time, điều phối job, kiểm tra chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng DataOps, mục tiêu là chọn **hình thức cung cấp dữ liệu theo consumer**, thay vì ép dashboard, tập huấn luyện và API dự đoán dùng chung một bảng.

Sau bài này, người học có thể:

1. Phân biệt dữ liệu **BI/analytics**, **ML training**, **batch inference** và **online inference** dựa trên mục đích và hợp đồng phục vụ.
2. Thiết kế grain, schema, key, thời gian và dữ liệu dẫn xuất đúng với từng consumer.
3. Giải thích **point-in-time correctness**, **data leakage** và **training–serving skew** bằng ví dụ định lượng.
4. Xây luồng dữ liệu offline và online từ cùng nguồn, quản lý feature definition, version, freshness và quyền truy cập.
5. Đề xuất kiểm thử, giám sát, release/rollback và các tiêu chí chọn phương án lưu trữ, xử lý, phục vụ.
6. Giải bài tập xác định feature hợp lệ tại thời điểm chấm điểm, đồng thời tính báo cáo BI sau khi sự kiện đến trễ.

## 1. Cùng một nguồn, các đích sử dụng khác nhau

Giả sử một ứng dụng thương mại điện tử có dữ liệu:

| Nguồn | Cột chính | Ý nghĩa |
| --- | --- | --- |
| `raw.order_events` | `order_id, customer_id, event_time, ingested_at, event_type, amount_cents` | Sự kiện đơn hàng, có thể đến muộn |
| `silver.orders_current` | `order_id, customer_id, business_date, current_status, amount_cents` | Trạng thái chuẩn hóa hiện tại theo quy tắc nghiệp vụ |
| `silver.customer_events` | `customer_id, event_time, feature_available_at, event_type, amount_cents` | Sự kiện bất biến có dấu thời điểm thực sự sẵn sàng cho pipeline feature |
| `silver.fraud_labels` | `order_id, label, label_observed_at` | Nhãn gian lận có thể được xác nhận sau giao dịch |

Các bảng và thời điểm được dùng trong bài đều **minh họa**, không phải chuẩn bắt buộc. Với dữ liệu thực tế, `silver.orders_current` có thể thay đổi do hủy/hoàn, còn `customer_events` phải có khả năng xử lý sửa/xóa và truy xuất phiên bản lịch sử theo chính sách đã định.

Ba nhóm consumer:

1. **BI:** Người quản lý muốn xem doanh thu đã thanh toán theo ngày và khu vực, sẵn sàng trước 07:00 ngày kế tiếp.
2. **ML training:** Data scientist muốn tạo một dòng huấn luyện cho mỗi lần dự đoán rủi ro giao dịch, gồm các feature mà hệ thống có thể biết **ngay trước lúc dự đoán** và nhãn gian lận được xác nhận sau đó.
3. **ML inference:** Dịch vụ API phải chấm điểm rủi ro của đơn đang đến. Ví dụ yêu cầu p95 latency dưới **200 ms** cho cả đường xử lý dự đoán; feature retrieval chỉ được dùng một phần ngân sách này.

Mốc 07:00 và 200 ms là **SLO ví dụ**, cần đo và thỏa thuận riêng tại tổ chức. Không thể lấy một bảng gold tổng hợp cập nhật mỗi ngày và mặc định nó phục vụ được cả ba nhu cầu.

```mermaid
flowchart TD
    A["Nguồn giao dịch / CDC / events"] --> B["Raw/Bronze có quản trị"]
    B --> C["Silver: dữ liệu chuẩn hóa + lịch sử"]
    C --> BI["dbt/Spark batch: BI mart"]
    BI --> D["BI / reporting / semantic layer"]
    C --> OFF["Offline features theo thời điểm"]
    OFF --> TR["Training dataset + labels"]
    TR --> MODEL["Model training, validation, registry"]
    C --> ST["Streaming / incremental feature transforms"]
    ST --> ON["Online feature serving"]
    ON --> API["Inference service"]
    MODEL -. model version .-> API
    OFF -. kiểm tra đồng nhất định nghĩa .-> ST
```

Sơ đồ cho thấy **cùng một nguồn dữ liệu được quản trị** nhưng mỗi consumer có lớp phục vụ phù hợp. Feature store là một lựa chọn triển khai offline/online, **không phải điều kiện bắt buộc**; nhiều đội xây bảng và dịch vụ feature riêng với các hợp đồng tương đương.

## 2. So sánh BI, training và inference

| Khía cạnh | Dữ liệu phục vụ BI | Dữ liệu huấn luyện ML | Dữ liệu suy luận ML |
| --- | --- | --- | --- |
| Câu hỏi | “Doanh thu hôm qua là bao nhiêu?” | “Tại thời điểm dự đoán trước đây, những tín hiệu nào dự báo gian lận?” | “Đơn hiện tại có rủi ro bao nhiêu?” |
| Grain thường gặp | Ngày × vùng, sản phẩm, cửa hàng, hoặc từng giao dịch trong báo cáo chi tiết | Một mẫu cho mỗi entity–prediction time; có feature và label | Một yêu cầu/entity tại thời điểm dự đoán |
| Hình thức đọc | SQL, OLAP, dashboard, báo cáo/export | Đọc batch lớn để tạo tập train/validation/test | Batch scoring hoặc truy vấn online theo khóa với độ trễ thấp |
| Tính đầy đủ | Có thể cập nhật lại số liệu quá khứ theo dữ liệu đã đến | Phải tái hiện **thông tin đã có tại thời điểm dự đoán** | Phải dùng feature có sẵn và hợp lệ trước/đúng thời điểm request |
| Dữ liệu đến trễ | Backfill, điều chỉnh số liệu theo kỳ | Không được để giá trị đến trễ lọt ngược vào quá khứ | Có fallback/quality signal nếu feature chậm hoặc thiếu |
| Yêu cầu thời gian | Freshness theo lịch và thời gian consumer đọc được | Reproducibility của snapshot/feature pipeline | Freshness và latency của feature retrieval + model |
| Chất lượng | Aggregate, reconciliation, metric definition, schema, SLA | Point-in-time joins, labels, coverage, bias, leakage | Feature missing/stale, schema drift, score latency, availability |
| Version | Metric definition, mart/data contract, snapshot | Dataset snapshot, code/feature version, label cutoff, split | Feature version, model version, request/feature snapshot |
| Quyền truy cập | Theo mục đích báo cáo, quyền hàng/cột | Dataset có thể chứa thuộc tính nhạy cảm và nhãn | Token/service account, TTL, phân quyền endpoint |

**Không nên đồng nhất “BI = batch, ML = streaming”.** BI có thể real-time; ML training thường theo lô, còn inference có thể batch (chấm điểm toàn bộ khách hàng hằng đêm) hoặc online (chấm điểm từng yêu cầu). Cách phân biệt tốt hơn là **ngữ nghĩa và hợp đồng của consumer**.

### 2.1. Cần tách bốn khái niệm thời gian

- **Event time:** thời điểm hoạt động nghiệp vụ thực sự diễn ra.
- **Ingestion time:** thời điểm nguồn được tiếp nhận vào hạ tầng.
- **Feature availability time:** thời điểm giá trị đã qua xử lý và có thể được truy vấn trong luồng phục vụ feature.
- **Prediction time:** thời điểm hệ thống cần chấm điểm, tức mốc giới hạn thông tin được phép sử dụng.

Với BI còn có **business date**, **publish time** và **consumer refresh time**. Không phải các timestamp này luôn bằng nhau. Nếu dữ liệu đến muộn 16 phút, dashboard ngày có thể cập nhật sau đó; nhưng một bản dự đoán được thực hiện 16 phút trước **không thể dùng lại dữ liệu chưa có**.

## 3. Thiết kế dữ liệu BI: đúng metric, grain và khả năng đối soát

### 3.1. Grain là một phần của hợp đồng

Ví dụ bảng `gold.daily_revenue_by_region`:

| Cột | Kiểu minh họa | Quy tắc |
| --- | --- | --- |
| `business_date` | DATE | Ngày theo múi giờ kinh doanh đã công bố |
| `region` | STRING | Vùng chuẩn hóa, có giá trị cho trường hợp chưa ánh xạ |
| `order_count` | BIGINT | Số đơn theo chính sách trạng thái |
| `revenue_amount` | DECIMAL(20,2) | Doanh thu theo đơn vị tiền chính, một đồng tiền trong ví dụ |
| `published_at` | TIMESTAMP | Thời điểm dataset được công bố là sẵn sàng |
| `metric_version` | STRING | Phiên bản định nghĩa chỉ số |

Khóa logic có thể là `(business_date, region, metric_version)` nếu nhiều phiên bản metric được lưu song song; nếu chỉ giữ một phiên bản, xác định uniqueness theo `(business_date, region)`. Đây là ví dụ có **một loại tiền**. Với nhiều đồng tiền, phải thêm `currency` vào grain hoặc công bố quy tắc chuyển đổi tỷ giá, ngày tỷ giá và nguồn tham chiếu.

BI thường cần:

- Kỳ báo cáo và trạng thái nghiệp vụ được chốt (đã thanh toán, hoàn tiền, hủy, VAT, phí, tỷ giá).
- Phép tổng hợp tương thích grain; join không nhân doanh thu do dimension trùng khóa.
- Bản ghi đến trễ được cập nhật theo chính sách (ví dụ tính lại 3 ngày gần nhất), có ghi nhận dữ liệu đã chốt.
- Bảng/metric có owner và tiêu chí freshness, completeness, reconciliation từ nguồn chuẩn.
- Nếu metric bị định nghĩa lại, consumer biết version và thời gian hiệu lực.

### 3.2. Ví dụ SQL tổng hợp

```sql
-- Ví dụ SQL tương đối phổ biến; xác minh dialect và kiểu DECIMAL.
-- Giả định silver.orders_current có một dòng mỗi order_id,
-- amount_cents là số nguyên hợp lệ và business_date đã chuẩn hóa.
SELECT
    business_date,
    region,
    COUNT(*) AS order_count,
    CAST(
        SUM(CAST(amount_cents AS DECIMAL(20, 0))) / 100
        AS DECIMAL(20, 2)
    ) AS revenue_amount
FROM silver.orders_current
WHERE current_status = 'paid'
GROUP BY business_date, region;
```

Ví dụ không bao gồm logic hoàn tiền, thuế hoặc trạng thái lịch sử. Nếu cần “doanh thu theo trạng thái tại cuối ngày”, phải dùng bản snapshot theo ngày hoặc lịch sử thay đổi trạng thái; đọc `current_status` vào hôm nay để tái tạo quá khứ có thể cho kết quả khác kỳ báo cáo đã công bố.

**Tối ưu BI khác tối ưu training:** partition theo ngày, pre-aggregation, clustering hoặc materialized view có thể cải thiện truy vấn dashboard, nhưng **bảng tổng hợp mất thông tin ở mức từng đơn và thời điểm availability**. Do đó, một mart BI đúng vẫn có thể không đủ để tạo feature lịch sử cho ML.

## 4. Thiết kế tập huấn luyện: mỗi hàng là một dự đoán trong quá khứ

Một tập train cho bài toán phân loại rủi ro đơn hàng có thể gồm:

| Cột | Vai trò |
| --- | --- |
| `order_id` | Khóa của ví dụ huấn luyện |
| `customer_id` hoặc token được phép | Entity key để tìm feature |
| `prediction_at` | Mốc mà hệ thống giả định sẽ dự đoán |
| `orders_24h` | Số đơn quá khứ trong 24 giờ **đã có sẵn** trước mốc này |
| `amount_24h` | Tổng số tiền quá khứ hợp lệ trong 24 giờ |
| `feature_version` | Định nghĩa và logic biến đổi |
| `feature_snapshot_id` | Tham chiếu dữ liệu tạo feature |
| `fraud_label` | Kết quả gian lận được xác nhận về sau |
| `label_observed_at` | Thời điểm nhãn thực sự được biết |

**Nhãn không phải feature.** Với một đơn đang được chấm điểm lúc 10:00, nhãn chargeback có thể chỉ xuất hiện sau vài tuần. Đưa nhãn hoặc bất kỳ tín hiệu chỉ được cập nhật sau giao dịch vào feature sẽ làm thí nghiệm train đẹp giả tạo nhưng mô hình không thể hoạt động tương tự khi suy luận thực tế.

### 4.1. Point-in-time correctness: chỉ dùng thông tin đã có

Điều kiện an toàn cho một sự kiện quá khứ `e` khi phục vụ một dự đoán tại thời điểm `t` thường bao gồm:

\[
e.\text{event\_time} < t
\quad\text{và}\quad
e.\text{feature\_available\_at} \le t.
\]

Ngoài ra có thể cần `event_time >= t - lookback_window`, kiểm soát entity, trạng thái sự kiện và thứ tự cập nhật. Dấu nhỏ hơn ở đây có chủ đích: sự kiện đang được chấm điểm **không tự đi vào lịch sử trước chính nó**. Trong một hệ thống mà một số dữ liệu tại đúng thời điểm t được phép dùng, phải định nghĩa thứ tự và điều kiện cụ thể thay vì thay tùy tiện dấu so sánh.

**Feature availability time** phải phản ánh khi feature thực sự sẵn sàng cho consumer, không đơn thuần là `ingested_at` nếu còn một job transform hoặc online materialization sau đó. Nếu bản ghi nguồn có sẵn ở 09:56 nhưng feature chỉ được ghi vào online store ở 10:01, một dự đoán lúc 10:00 vẫn không thể dùng giá trị ấy.

### 4.2. Ví dụ số học với sự kiện đến trễ

Giả sử hệ thống cần chấm điểm đơn mới `O-104` của khách `C-9` tại **10:00 ngày 02/11/2026**, theo cùng một múi giờ. Feature là **tổng tiền đơn đã thanh toán trong 24 giờ trước dự đoán**, chỉ tính các sự kiện thực sự có mặt tại feature service trước thời điểm đó.

| Đơn trước đó | Event time | Feature available at | Số tiền | Dùng cho feature lúc 10:00? |
| --- | --- | --- | ---: | --- |
| `O-101` | 01/11/2026 09:00 | 01/11 09:01 | 100,00 | **Không** — ngoài cửa sổ 24 giờ |
| `O-102` | 02/11/2026 09:50 | 02/11 10:06 | 50,00 | **Không** — chưa sẵn sàng lúc dự đoán |
| `O-103` | 02/11/2026 09:55 | 02/11 09:56 | 20,00 | **Có** — trong cửa sổ và đã sẵn sàng |
| `O-104` | 02/11/2026 10:00 | Chưa xác định | Chưa hoàn tất thanh toán | **Không** — chính đơn đang dự đoán |

Giả định `feature_available_at` trong bảng biểu thị thời điểm các sự kiện đã được xử lý và truy cập được từ đúng đường phục vụ feature; các sự kiện đều là `payment_confirmed`, không có cập nhật/hủy sau đó trong cửa sổ minh họa.

Tại 10:00:

\[
\text{orders\_24h} = 1,
\qquad
\text{amount\_24h} = 20{,}00.
\]

Nếu tạo tập train bằng cách đọc mọi giao dịch có `event_time < 10:00` mà không xét thời điểm available, `O-102` sẽ bị đưa vào: `amount_24h = 70,00`. Đó là **information leakage do nhìn thấy dữ liệu đến trễ trong tương lai**.

Ngược lại, báo cáo BI về giao dịch đã thanh toán của **ngày 02/11** khi chạy sau 10:06 có thể ghi nhận cả `O-102` và `O-103`, tổng **70,00**. Hai kết quả **20,00 và 70,00 đều có thể đúng cho hai sản phẩm khác nhau**. Sai lầm là lấy 70,00 từ BI hiện tại rồi giả định đó là feature khả dụng lúc dự đoán 10:00.

### 4.3. Ví dụ SQL as-of join cho training

Giả định bảng `training.scoring_anchors` có một dòng cho mỗi đơn cần huấn luyện, gồm `order_id, customer_id, prediction_at`. Bảng `silver.payment_feature_events` là lịch sử sự kiện bất biến, với `event_time` và `feature_available_at` được ghi đáng tin cậy.

```sql
-- Pseudocode SQL gần với ANSI; INTERVAL và DECIMAL
-- có thể khác trên từng warehouse/Spark SQL dialect.
SELECT
    a.order_id,
    a.customer_id,
    a.prediction_at,
    COUNT(e.order_id) AS orders_24h,
    CAST(
        COALESCE(
            SUM(CAST(e.amount_cents AS DECIMAL(20, 0))),
            0
        ) / 100 AS DECIMAL(20, 2)
    ) AS amount_24h
FROM training.scoring_anchors AS a
LEFT JOIN silver.payment_feature_events AS e
    ON e.customer_id = a.customer_id
   AND e.event_type = 'payment_confirmed'
   AND e.event_time >= a.prediction_at - INTERVAL '24' HOUR
   AND e.event_time < a.prediction_at
   AND e.feature_available_at <= a.prediction_at
GROUP BY
    a.order_id,
    a.customer_id,
    a.prediction_at;
```

**Giới hạn quan trọng:** câu lệnh giả định sự kiện là bất biến và không bị nhân bản; nếu CDC có update/delete, cần cơ chế tái tạo trạng thái **as-of** ở đúng thời điểm. Không được đọc trạng thái hiện tại rồi gắn lại timestamp cũ, vì trạng thái hiện tại có thể chứa kết quả của một lần cập nhật tương lai. Cũng cần tránh join vào label hoặc aggregate từng được tính từ cả giai đoạn sau `prediction_at`.

Truy vấn có thể rất đắt nếu dùng range join cho nhiều triệu anchor. Hệ thống thực tế có thể dùng offline feature table được tính theo thời gian, stateful streaming, window pre-aggregation hoặc công cụ point-in-time join tối ưu; **tối ưu không được thay đổi tính đúng đắn theo thời điểm**.

### 4.4. Label horizon, maturity và tách train/validation/test

Giả sử nhãn “có chargeback trong vòng 30 ngày sau giao dịch” cần thêm thời gian chờ để nguồn xác nhận đầy đủ. Một chính sách minh họa có thể chỉ tạo ví dụ đã **đủ tuổi nhãn 45 ngày** (30 ngày quan sát + 15 ngày độ trễ/đối soát). Đây là quy tắc do nhóm chọn, không phải con số chung cho mọi bài toán.

Khi xây training dataset:

- Định nghĩa cụ thể positive/negative và thời điểm nhãn trở nên quan sát được.
- Không gán `label=0` cho các đơn chưa kết thúc cửa sổ quan sát; có thể phải loại khỏi train hoặc xử lý censoring theo phương pháp thống kê đã chọn.
- Cắt dữ liệu train/validation/test theo **prediction time** khi bài toán đánh giá hiệu năng trong tương lai; tránh random split trộn dữ liệu tương lai vào quá khứ.
- Kiểm tra leakage theo entity, thiết bị, hành vi lặp, aggregate toàn tập và các feature “được cập nhật muộn”.
- Pin snapshot, feature code/logic version, label definition, split rule, sample weights và dataset creation run để có thể tái lập.

Số mẫu lớn không bù được dữ liệu sai thời gian. Nếu tập huấn luyện dùng được thông tin từ tương lai, offline evaluation có thể tốt nhưng online model giảm chất lượng ngay khi triển khai.

## 5. Thiết kế dữ liệu suy luận: batch và online khác nhau

### 5.1. Batch inference

**Batch inference** tạo dự đoán cho một tập entity theo lịch: ví dụ mỗi đêm chấm điểm hàng triệu khách hàng để ưu tiên chiến dịch. Đầu vào thường là bảng feature theo snapshot, đầu ra là bảng điểm có khóa và thời điểm:

```text
scoring_date | customer_id | model_version | feature_snapshot | score | scored_at
2026-11-03   | C-9         | fraud-v3      | feature-v42      | 0.73  | ...
```

Cần đảm bảo feature snapshot đúng kỳ chấm điểm, không chèn dữ liệu đến sau cutoff. Job phải idempotent khi retry, có khóa như `(scoring_date, customer_id, model_version)`, không append hai lần cùng kết quả nếu chạy lại. Consumer phải biết score của model/version nào, lúc nào dữ liệu được chuẩn bị và score đã hết hạn hay chưa.

Batch inference có thể phù hợp khi SLA theo giờ/ngày, không yêu cầu API đồng bộ cho mỗi yêu cầu. Không phải mọi mô hình đều cần feature store online.

### 5.2. Online inference

**Online inference** thường nằm trên đường yêu cầu của ứng dụng:

```mermaid
flowchart LR
    REQ["Yêu cầu: C-9, 10:00"] --> GW["Validate / authorize"]
    GW --> FS["Lấy online features theo entity"]
    FS --> V["Feature validation + freshness"]
    V --> M["Model version đã phê duyệt"]
    M --> OUT["Score + decision"]
    OUT --> LOG["Log metadata / prediction event"]
```

Tổng độ trễ gồm network, xác thực, feature retrieval, biến đổi cuối, model execution, serialization và tác vụ đồng bộ khác. **p95 API dưới 200 ms không có nghĩa feature store được phép dùng hết 200 ms**. Cần phân bổ ngân sách độ trễ và kiểm thử khi cache miss, retry, vùng mạng lỗi hoặc lượng truy cập cao.

Một bản ghi feature online tối thiểu:

| Trường | Vai trò |
| --- | --- |
| `entity_key` | Khóa tra cứu, ví dụ token khách hàng theo scope được phép |
| `orders_24h`, `amount_24h` | Feature đã được biến đổi theo định nghĩa chung |
| `feature_as_of` | Thời điểm trạng thái nghiệp vụ mà feature đại diện |
| `computed_at` | Thời điểm tạo giá trị |
| `available_at` | Thời điểm giá trị được công bố cho inference |
| `feature_version` | Định nghĩa feature được áp dụng |
| `expiry/ttl` | Giới hạn hiệu lực theo hợp đồng nếu có |

Khi feature thiếu hoặc quá cũ, API cần hành vi đã thiết kế trước: dùng default/indicator đã được train, tính lại nếu kịp SLA, trả trạng thái không thể chấm điểm, hoặc chuyển sang chính sách dự phòng được phê duyệt. **Không tự đặt missing feature = 0**, vì “không có giao dịch” khác với “không truy xuất được giao dịch”.

### 5.3. Suy luận tại thời điểm yêu cầu

Với ví dụ ở mục 4.2, nếu API chấm điểm O-104 lúc 10:00, feature service phải phản ánh những gì đã sẵn sàng tính đến mốc đó. Nếu chỉ có bản ghi feature snapshot từ 09:58 với `amount_24h=20,00` và `feature_as_of=09:56`, nó có thể hợp lệ tùy staleness budget. Nếu feature chưa sẵn sàng hoặc cập nhật chậm hơn ngưỡng, hệ thống cần cảnh báo hoặc sử dụng fallback theo contract.

Một phép lookup tới online store hiện tại **không thể tái tạo chính xác** feature của yêu cầu cách đây một tuần: online store thường chỉ giữ trạng thái mới nhất. Để phân tích hoặc tái huấn luyện, cần lưu **request timestamp, model/feature version, feature values hoặc tham chiếu snapshot phù hợp** theo chính sách quyền và retention; không ghi bừa PII vào log.

## 6. Training–serving skew: hai đường dùng cùng tên nhưng khác nghĩa

**Training–serving skew** xuất hiện khi các giá trị hoặc cách tính feature ở training khác với lúc inference, làm mô hình quan sát phân phối không giống điều kiện đã đánh giá. Không phải mọi thay đổi phân phối đều là skew do pipeline: **data drift thực sự** cũng có thể xảy ra khi hành vi người dùng thay đổi.

Ví dụ:

| Vấn đề | Training | Inference | Hậu quả |
| --- | --- | --- | --- |
| Khác đơn vị | Tổng cents được chia 100 | API nhận cents thô | Giá trị chênh 100 lần |
| Khác thời gian | Dùng dữ liệu cuối ngày | Lúc 10:00 chỉ có dữ liệu đến 10:00 | Nhìn thấy tương lai khi train |
| Khác xử lý null | `NULL → median` trong batch | API gán `0` | Khác phân phối feature |
| Khác cửa sổ | “24 giờ” theo event time | Online dùng 24 giờ theo processing time | Count/sum khác |
| Khác join dimension | Region theo trạng thái hiện tại | Region tại thời điểm sự kiện | Ngữ nghĩa không nhất quán |
| Khác danh mục | Encoding từ version A | Encoding từ version B | Input model không còn đúng feature space |
| Khác scope | Token có thể join qua toàn domain | Token được tách theo tenant | Tỷ lệ thiếu feature tăng |

### 6.1. Một định nghĩa feature và hai cách materialize

Lý tưởng là khai báo **định nghĩa feature có version** bao gồm:

- Feature name, entity/grain, data type, unit, null policy.
- Source và logic xử lý trạng thái/update/delete.
- Event-time window và availability rule.
- Online TTL/freshness, tính chất mặc định.
- Quy tắc chuyển đổi và khả năng kiểm chứng offline–online.

Không nhất thiết phải dùng đúng cùng code runtime cho Spark batch và streaming (chúng có thể sử dụng thư viện khác), nhưng **phải chứng minh tương đương về ngữ nghĩa** trên test cases, đặc biệt với dữ liệu đến trễ, duplicate, restart, CDC và timezone.

### 6.2. Kiểm tra parity offline–online

Một bộ kiểm thử:

1. Tạo fixture có các sự kiện đúng hạn, đến muộn, trùng, cập nhật và xóa.
2. Tại các mốc dự đoán cố định, tạo feature bằng offline point-in-time calculation.
3. Replay cùng chuỗi sự kiện theo đúng thứ tự availability vào online feature processor.
4. Chụp giá trị online đúng các mốc, so sánh với offline expected: khóa, kiểu, đơn vị, NULL/missing, số học, độ trễ và source version.
5. Kiểm tra restart/replay: cùng event ID không được nhân đôi aggregate; cập nhật/xóa phải tạo trạng thái đúng.
6. Kiểm tra release mới bằng canary/shadow scoring, rồi mới chuyển traffic thật nếu đạt.

Chỉ so sánh **feature của online hiện tại với feature của offline hiện tại** không đủ để chứng minh không leakage ở các dự đoán quá khứ. Phải so **theo từng mốc thời gian**.

## 7. Data contract theo từng sản phẩm phục vụ

Một data contract không chỉ là tên cột và kiểu. Nó còn mô tả **ý nghĩa, grain, quyền, chất lượng và SLO**.

| Mục contract | BI mart | Training dataset | Online feature/API |
| --- | --- | --- | --- |
| Key/grain | `business_date, region` | `order_id, prediction_at` | `entity_key + request time` |
| Unit/semantic | Doanh thu tiền chính, quy tắc đã thanh toán | Feature trong 24 giờ **trước prediction_at** | Cùng feature definition với training |
| Time contract | Publish trước hạn, quy định backfill | PIT join và cutoff nhãn | Feature availability, freshness, TTL, p95 latency |
| Quality | Row count, sums, unique grain, reconciliation | Leakage, label maturity, missing, training split | Missing/stale, schema/value ranges, online parity |
| Version | Metric/schema và data snapshot | Dataset, label, feature code/split | Feature+model version, rollout/canary |
| Access | BI roles, hàng/cột/tenant | ML workspace được cấp quyền | Service identity, API authorization, rate limit |
| Lifecycle | Retention và lịch sử công bố | Reproducible snapshots có thời hạn | TTL/cache, log prediction và retention riêng |

Ví dụ mô tả **hợp đồng feature minh họa**, không phải YAML chuẩn của một công cụ:

```yaml
feature_set: customer_order_activity
version: "2.0"
entity_key: customer_token
definitions:
  - name: orders_24h
    type: long
    unit: count
    window: "24h before prediction_at"
  - name: amount_24h
    type: decimal(20,2)
    unit: currency_major_unit
    window: "24h before prediction_at"
time_semantics:
  event_time: event_time
  available_at: feature_available_at
  training_cutoff: prediction_at
  exclude_current_request: true
online:
  max_staleness: "5m"    # SLO minh họa, không mặc định chung
  missing_policy: explicit_missing_indicator
ownership:
  producer: risk-data-team
  consumer: fraud-inference-service
validation:
  require_point_in_time_replay: true
  require_offline_online_parity: true
```

**Lưu ý:** hợp đồng v2 có thể breaking nếu thay đổi định nghĩa từ “số đơn đã xác nhận” sang “số đơn đã tạo”, dù tên và kiểu `orders_24h` giữ nguyên. Cần version hóa định nghĩa, đánh giá model compatibility và có kế hoạch di chuyển consumer.

## 8. Chọn kiến trúc lưu trữ và phương thức cung cấp

### 8.1. Không dùng một bảng vật lý cho tất cả mục đích

| Phương án | Hợp với | Lợi thế | Giới hạn |
| --- | --- | --- | --- |
| Warehouse/lakehouse table + BI semantic layer | Dashboard, báo cáo, metric tổng hợp | SQL, lineage, quản trị metric, kiểm tra batch | Truy vấn độ trễ thấp theo từng request có thể không đáp ứng |
| Offline feature tables có lịch sử | Training, backtesting, batch inference | Truy xuất theo thời điểm, snapshot, xử lý lượng lớn | Cần kiểm soát availability và tránh leakage |
| Online key–value feature store/cache | Online inference theo entity | Lookup nhanh, giá trị mới nhất, TTL | Không thích hợp thay thế lịch sử PIT training; cần xử lý lỗi/staleness |
| Stream processor và online materialization | Feature thay đổi liên tục | Độ trễ cập nhật thấp theo khả năng hệ thống | Watermark, state, retry, checkpoint và độ nhất quán phức tạp |
| Batch scoring output table | Chấm điểm theo lịch và tiêu thụ qua BI/campaign | Dễ audit/replay và phục vụ số lượng lớn | Điểm có thể cũ giữa hai lần chạy |
| Feature computation trực tiếp trong API | Feature đơn giản từ request hoặc nguồn nhanh | Giảm materialization dư thừa | Tăng latency/độ phụ thuộc, khó quản trị fan-out |

**Feature store không tự loại bỏ training–serving skew.** Nếu cùng tên feature nhưng khác logic transformation, online cập nhật trễ, hoặc offline PIT join sai, mô hình vẫn gặp vấn đề. Điều quan trọng là có hợp đồng, lineage, telemetry và test.

### 8.2. Chi phí và hiệu năng phải tính theo mẫu truy cập

BI quét dữ liệu theo một vài query lớn có thể phù hợp định dạng cột, partition theo ngày, pre-aggregation và compute tách biệt. Training cần đọc hàng triệu mẫu theo snapshot và có thể tận dụng file columnar, partition/pruning, distributed compute. Online inference thường yêu cầu lookup nhanh theo entity key, độ sẵn sàng cao, phân phối bộ nhớ và giới hạn bộ nhớ/cache.

Một phương án tối ưu BI như **pre-aggregate theo ngày/vùng** có thể giảm scan bytes rất mạnh, nhưng xóa mất giao dịch đơn lẻ và availability timestamp cần cho training. Ngược lại, đưa toàn bộ sự kiện từng đơn vào key–value store online thường làm tăng lưu trữ, số write và chi phí mà API chỉ cần hai feature tổng hợp.

Khi chọn kiến trúc, đo:

- Query/read QPS, kích thước batch, read amplification, write amplification.
- Event-to-feature-available latency và p95/p99 retrieval latency.
- Storage cost của feature history, hot cache, checkpoint, replay/backfill.
- Tài nguyên Spark/dbt, streaming state, retry, failure rate.
- Số lần refresh và mức chậm dữ liệu consumer có thể chấp nhận.
- Tính tái lập, quyền truy cập, rủi ro leakage và chi phí vận hành.

**Một hệ thống phục vụ tốt là hệ thống đáp ứng hợp đồng với chi phí phù hợp**, không nhất thiết là một database “nhanh nhất”.

## 9. Lineage, phiên bản và vận hành DataOps

### 9.1. Lineage từ nguồn tới quyết định

Đối với BI, lineage có thể nối `raw.order_events → silver.orders_current → gold.daily_revenue_by_region → dashboard`. Với ML, cần nối thêm `source → feature code/version → training dataset snapshot → model version → inference feature version → prediction consumer`.

Lưu những định danh sau để điều tra và rollback:

| Loại | Bằng chứng cần |
| --- | --- |
| Data source | Table/topic, schema/contract, CDC offsets, snapshot, partition |
| Transformation | dbt manifest/run IDs, Spark application IDs, Git commit/artifact digest |
| Training | Point-in-time query/version, feature definitions, label cutoff, dataset snapshot, split |
| Model | Artifact version/hash, validation metrics, model registry state, approved deployment |
| Inference | Model version, feature version, request/prediction timestamp, availability/freshness, fallback status |
| Consumer | Dashboard/BI mart version, scoring output version, downstream owner |

Một mô hình được train bằng feature v2 nhưng inference service đang trả feature v1 có thể sinh kết quả sai **dù cả hai service đều chạy thành công**. Triển khai model nên có kiểm tra compatibility giữa **model signature**, **feature contract** và **serving path**.

### 9.2. CI/CD và triển khai an toàn

Pipeline tham khảo:

```mermaid
flowchart TD
    PR["PR đổi feature/metric"] --> COMP["Schema/semantic diff"]
    COMP --> UNIT["Unit tests + fixture PIT"]
    UNIT --> DATA["Quality + offline/online parity"]
    DATA --> SEC["Access/privacy review"]
    SEC --> REG["Versioned feature + model artifacts"]
    REG --> CAN["Canary / shadow scoring"]
    CAN --> OBS{"SLO, parity, business checks đạt?"}
    OBS -- Không --> FIX["Rollback mã/model + sửa dữ liệu/feature state"]
    FIX --> UNIT
    OBS -- Có --> PUB["Mở traffic / publish BI"]
```

**Rollback mã không tự sửa dữ liệu.** Nếu release làm sai `amount_24h` trong online state và training table, revert commit chỉ ngăn ghi sai tiếp; cần tái tính/backfill hoặc khôi phục đúng trạng thái, kiểm chứng phiên bản feature và đánh giá các prediction đã tạo. Ngược lại, restore snapshot offline quá cũ có thể mất dữ liệu hợp lệ đến sau; phải bảo toàn event/CDC và dùng replay có giới hạn.

### 9.3. Observability theo consumer

| Product | SLI/metric nên theo dõi | Cần cảnh báo khi |
| --- | --- | --- |
| BI mart | Publish time, partition completeness, business reconciliation, query success | Dữ liệu chậm hoặc doanh thu/count sai |
| Training data | PIT join coverage, label maturity, missing, leakage tests, reproducibility | Dataset dùng nhãn/feature chưa hợp lệ hoặc snapshot không tái tạo được |
| Online feature | Event-to-available lag, retrieval p95/p99, stale/missing ratio, failed updates, TTL | Feature cũ hoặc truy xuất trễ quá ngân sách |
| Model inference | Model/feature version mismatch, score latency, error, fallback, feature distributions | Model nhận đầu vào sai contract hoặc service xuống cấp |
| End-to-end | Feature → model → decision, prediction logging completeness, delayed labels | Chất lượng dự đoán giảm hoặc dữ liệu phục vụ khác so với training |

**Data drift** (phân phối đầu vào thay đổi) khác **training–serving skew** (quy tắc/giá trị xử lý không nhất quán). Khi thấy feature mean tăng, cần kiểm tra nguồn thật thay đổi, code thay, late data hay ánh xạ categorical bị lệch trước khi kết luận nguyên nhân.

## 10. Bảo mật, riêng tư và quản trị vòng đời

ML training thường cần dữ liệu chi tiết lịch sử; online inference lại hoạt động qua API có lưu lượng lớn. Điều này tạo ra các đường truy cập khác với BI:

- **Giới hạn mục đích:** dashboard doanh thu không cần nhận diện từng người, trong khi chống gian lận có thể cần entity token; không xuất email/phone nếu mô hình không yêu cầu.
- **Token/pseudonym:** dùng khóa liên kết trong phạm vi được phê duyệt; token ổn định vẫn cho phép theo dõi cá nhân và không đồng nghĩa ẩn danh.
- **Ranh giới quyền:** người xem BI không mặc nhiên có quyền đọc training set chứa nhãn và feature nhạy cảm; inference service chỉ được lấy đúng feature cần thiết.
- **Data minimization/retention:** tách thời hạn giữ raw, tập huấn luyện, online cache, model artifact và prediction log. Cần cơ chế xử lý yêu cầu xóa và truy vết dữ liệu suy dẫn theo chính sách áp dụng.
- **Audit:** log mục đích truy cập, caller, version và thời điểm; tránh đưa toàn bộ payload, ID nhạy cảm hoặc credential vào log công khai.
- **Đánh giá nhóm đặc biệt/bias:** feature có thể liên quan thuộc tính nhạy cảm hoặc biến đại diện; cần quy trình đánh giá công bằng và phù hợp mục đích sử dụng.

Dữ liệu đã tổng hợp để phục vụ BI có thể vẫn nhạy cảm nếu nhóm nhỏ; dữ liệu đã token hóa phục vụ ML vẫn có khả năng liên kết. Phương án bảo vệ phải được xét theo **consumer và dữ liệu bổ trợ có thể truy cập**, không chỉ nhãn tên bảng.

## 11. Phép kiểm thử để xác nhận mỗi sản phẩm được phục vụ đúng

### 11.1. Kiểm thử BI

1. **Grain/uniqueness:** một dòng mỗi `business_date, region` theo phiên bản metric.
2. **Business reconciliation:** số đơn và tổng tiền khớp nguồn canonical cùng kỳ, trạng thái và currency.
3. **Late-data/backfill:** một đơn đến muộn được cập nhật đúng vào ngày nghiệp vụ; không nhân đôi khi chạy lại.
4. **Freshness/SLA:** partition hợp lệ, chất lượng đạt và consumer đọc được trước giờ cam kết.
5. **Security:** vai trò BI bị chặn truy cập các cột/khách hàng ngoài phạm vi.

### 11.2. Kiểm thử tập train

1. **PIT correctness:** các hàng join thỏa `event_time < prediction_at` và `feature_available_at <= prediction_at`.
2. **Không label leakage:** feature không đọc nhãn hoặc tín hiệu phát sinh sau prediction.
3. **Label maturity:** chỉ gán nhãn theo cửa sổ đủ quan sát; dữ liệu chưa trưởng thành được xử lý rõ.
4. **Reproducibility:** cùng snapshot, code, seed/split và cấu hình cho cùng tập kết quả trong phạm vi tính xác định đã thỏa thuận.
5. **Coverage/quality:** missing, biến thiên theo thời gian, tỷ lệ entity có feature, drift và tính hợp lệ của key.

### 11.3. Kiểm thử inference

1. **Contract:** entity key, schema, unit, model signature và feature version phù hợp.
2. **Latency:** p50/p95/p99 của cả API và từng giai đoạn; kiểm tra khi tải cao và lỗi store.
3. **Freshness/missing:** feature có timestamp đáng tin, không quá stale; fallback có phân biệt 0 và missing.
4. **Parity:** replay feature theo từng mốc prediction, so offline–online; test late event/retry.
5. **Canary:** theo dõi version, score distribution, error, fallback và impact; có đường rollback model, feature state và dữ liệu bị ghi sai.

Một detector chỉ nhìn API trả **HTTP 200** không đủ: API có thể trả dự đoán nhanh nhưng dùng feature của hôm qua hoặc nhầm định nghĩa tiền.

## 12. Tình huống thực hành: ba sản phẩm từ cùng các sự kiện

### 12.1. Đề bài

Đội DATA_ENGINEERING cần phục vụ đồng thời ba nhu cầu:

**A. Dashboard BI:** tổng doanh thu đã thanh toán theo ngày, sẵn sàng trước 07:00 hôm sau; được phép cập nhật lại số liệu khi đơn đến muộn theo chính sách.

**B. Fraud training:** một dòng mỗi đơn tại thời điểm trước chấm điểm, có `orders_24h`, `amount_24h` và nhãn gian lận được xác nhận trong 30 ngày sau đơn. Nhãn chỉ được coi trưởng thành sau 45 ngày theo chính sách giả định.

**C. Fraud online inference:** nhận đơn `O-104` của `C-9` lúc **10:00 ngày 02/11/2026**, p95 toàn API mục tiêu dưới **200 ms**, cần hai feature từ dữ liệu đã sẵn sàng. Dùng bảng sự kiện ở mục 4.2:

| Đơn | Thời điểm sự kiện | Sẵn sàng phục vụ feature | Amount |
| --- | --- | --- | ---: |
| O-101 | 01/11 09:00 | 01/11 09:01 | 100,00 |
| O-102 | 02/11 09:50 | 02/11 10:06 | 50,00 |
| O-103 | 02/11 09:55 | 02/11 09:56 | 20,00 |
| O-104 | 02/11 10:00 | Đơn đang yêu cầu chấm điểm | Không tính vào lịch sử |

Giả định cửa sổ lookback là **24 giờ trước prediction_at**, các sự kiện O-101–O-103 là payment được xác nhận, không có trùng/hoàn tiền hoặc sửa trạng thái; dữ liệu tiền cùng loại và feature availability đáng tin cậy.

Hãy trả lời:

1. Thiết kế **grain, khóa và nơi lưu/phương thức đọc** cho A, B, C. Có cần ba bảng riêng không, và tại sao?
2. Tính `orders_24h` và `amount_24h` mà C **được phép** dùng lúc 10:00.
3. Nếu dựng training feature tại 10:00 từ sự kiện lịch sử chỉ bằng `event_time`, kết quả sai nào có thể xuất hiện và vì sao?
4. Tổng tiền BI từ hai đơn O-102 và O-103 của ngày 02/11 sau 10:06 là bao nhiêu? Vì sao có thể khác feature của C?
5. Đề xuất ba kiểm thử dữ liệu/temporal correctness và hai phép đo latency/freshness cho API.
6. Phác thảo một thay đổi data contract khiến model huấn luyện cũ không còn tương thích khi triển khai online, và cách chặn bằng CI/CD.

### 12.2. Gợi ý tự đối chiếu

1. A phù hợp bảng mart theo `(business_date, region)` hoặc metric grain đã công bố; B là dataset theo `(order_id, prediction_at)` với feature PIT và label; C dùng feature lookup theo entity và thời điểm, cùng model version. Không bắt buộc mỗi sản phẩm có một công nghệ/bảng vật lý hoàn toàn riêng, nhưng **hợp đồng và đường phục vụ phải tách bạch**.
2. Chỉ O-103 vừa nằm trong 24 giờ trước 10:00 vừa đã sẵn sàng. **orders_24h = 1**, **amount_24h = 20,00**.
3. O-102 có event time 09:50 nhưng mãi 10:06 mới sẵn sàng. Nếu training đọc theo event time mà bỏ availability, nó dùng cả O-102 và O-103: **orders_24h = 2**, **amount_24h = 70,00**. Đây là leakage vì online lúc 10:00 không thể biết O-102.
4. BI sau khi nhận O-102 có thể tính **50,00 + 20,00 = 70,00** của ngày 02/11 theo quy tắc đã thanh toán. BI cần sự thật đầy đủ của ngày khi xuất báo cáo; dự đoán 10:00 bị ràng buộc bởi thông tin đã sẵn sàng tại mốc đó.
5. Test PIT bounds, late-arrival fixture, offline–online parity/replay; đo `event-to-feature-available lag` và `API/feature retrieval p95/p99`, đồng thời theo dõi stale/missing rate.
6. Ví dụ đổi đơn vị `amount_24h` từ tiền chính sang cents, thay `window=24h` thành ngày lịch hoặc đổi xử lý missing từ NULL sang 0. CI cần phát hiện semantic diff, kiểm tra feature–model signature, chạy fixture parity và yêu cầu version/model approval trước rollout.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Cho model dùng trực tiếp BI mart tổng hợp cuối ngày | Không còn grain từng entity, có thể lộ tương lai | Tạo feature theo prediction time và availability |
| Chỉ dùng `event_time` để tạo train history | Late-arriving data đi ngược vào quá khứ | Lưu feature availability, làm PIT join đúng |
| Dùng `current_status` để mô phỏng trạng thái quá khứ | Đọc kết quả chỉ được biết sau prediction | Dùng lịch sử trạng thái/version as-of |
| Gắn nhãn 0 cho đơn còn trong label horizon | Training labels sai | Label maturity/censoring theo chính sách |
| Dùng random split cho bài toán dự đoán tương lai mà bỏ yếu tố thời gian | Leakage/evaluation quá lạc quan | Time-based split với quy tắc entity phù hợp |
| Feature offline tính theo event time, online theo processing time | Training–serving skew | Một định nghĩa feature, temporal parity tests |
| Gán missing online bằng 0 tùy tiện | Che store lỗi thành “không có hoạt động” | Missing indicators/fallback đã train và phê duyệt |
| Có feature store nên nghĩ không cần kiểm thử | Sai logic/lag vẫn tồn tại | Version, contract, replay, quality, monitoring |
| Đổi model nhưng không đổi feature serving | Schema, unit, version mismatch | Model-feature compatibility gate, canary |
| Chỉ đo HTTP 200 của inference API | Không thấy stale/feature sai | Metric freshness, parity, score quality |
| Giữ training snapshots không giới hạn | Tăng rủi ro privacy và chi phí | Retention, quyền, xóa theo lineage |
| Tối ưu BI bằng pre-aggregation rồi tái dùng cho mọi ML task | Mất lịch sử/mức chi tiết và nhãn temporal | Tối ưu theo consumer/grain/đường đọc |

## 14. Checklist thiết kế data serving

- [ ] Liệt kê consumer và câu hỏi nghiệp vụ; phân loại BI, train, batch inference, online inference.
- [ ] Công bố grain, entity key, metric/feature semantics, đơn vị và phiên bản của từng sản phẩm.
- [ ] Xác định event time, ingestion time, availability time, prediction time và publish time theo đúng ý nghĩa.
- [ ] Tập train chỉ dùng feature có sẵn tại prediction time, có label horizon/maturity và split đúng.
- [ ] Cùng feature definition được materialize offline/online; có replay/parity tests.
- [ ] API dùng feature đủ mới, có TTL, missing policy, latency budget và fallback an toàn.
- [ ] BI có reconciliation, uniqueness, freshness và chính sách dữ liệu đến trễ/điều chỉnh hồi tố.
- [ ] Lineage nối source, dbt/Spark transforms, training snapshot, model version và inference path.
- [ ] Schema/semantic diff được review theo contract; model và feature version tương thích.
- [ ] Quyền, PII, token, dữ liệu nhãn, retention và đường xóa được quản trị theo mục đích.
- [ ] CI/CD kiểm tra tính đúng đắn, PIT, leakage, parity, latency và khả năng rollback.
- [ ] Quan sát end-to-end gồm chất lượng dữ liệu, drift/skew, freshness, availability, error và SLA.

## Kết luận

**BI, huấn luyện và suy luận không khác nhau chỉ ở công nghệ lưu trữ; chúng khác nhau ở câu hỏi được trả lời, mức chi tiết dữ liệu và đặc biệt là thời điểm thông tin được phép xuất hiện.** BI cần metric đã thống nhất và dữ liệu đầy đủ theo kỳ; training cần các ví dụ lịch sử có thể tái lập mà không nhìn thấy tương lai; inference cần feature đúng định nghĩa, đủ mới và truy xuất được trong ngân sách độ trễ.

Trong kiến trúc warehouse/lakehouse theo DataOps, có thể tái sử dụng nguồn, mô hình dữ liệu và quy tắc quản trị, nhưng cần **hợp đồng phục vụ riêng** cho BI, training và inference. Kiểm tra point-in-time correctness, đối chiếu offline–online, version hóa feature/model và quan sát downstream là những cơ chế thiết yếu để cùng một dữ liệu tạo ra báo cáo đáng tin cậy lẫn dự đoán có thể vận hành an toàn.
