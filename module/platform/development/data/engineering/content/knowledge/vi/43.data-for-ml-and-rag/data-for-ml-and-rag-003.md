# So sánh giá trị huấn luyện và suy luận từ kho đặc trưng ngoại tuyến và trực tuyến

Một mô hình dự đoán gian lận được huấn luyện với đặc trưng **số giao dịch của khách hàng trong 24 giờ gần nhất**. Tập huấn luyện có giá trị 12, nhưng ở lần suy luận thực tế, dịch vụ lấy từ kho đặc trưng trực tuyến chỉ thấy 9. Nếu dùng 12 để đánh giá mô hình trong thí nghiệm mà mô hình ngoài production thường chỉ nhận 9, các chỉ số offline có thể đánh giá quá cao hiệu quả thực tế. Nguyên nhân không nhất thiết nằm ở mô hình: cách tính cửa sổ, thời điểm dữ liệu sẵn sàng, độ trễ đồng bộ, TTL, giá trị mặc định hoặc logic xử lý giữa hai kho đã khác nhau.

Trong chương **Dữ liệu cho ML và RAG** của module **DATA_ENGINEERING**, bài học tập trung vào việc so sánh **giá trị đặc trưng được dựng cho huấn luyện** với **giá trị thực tế được phục vụ tại thời điểm suy luận**. Công việc đòi hỏi kỹ thuật kho dữ liệu/lakehouse, xử lý batch/streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và thực hành DataOps với SQL, dbt, Spark cùng hệ thống phục vụ đặc trưng.

Mục tiêu không phải ép hai kho luôn có cùng số ở mọi thời điểm. Mục tiêu là chứng minh rằng **với cùng chủ thể, định nghĩa đặc trưng, phiên bản, thời điểm ra quyết định và điều kiện dữ liệu sẵn sàng, đường offline tái hiện được những gì online có thể biết và đã cung cấp**. Đó là cơ sở để phát hiện **training–serving skew**, tránh **data leakage** và vận hành mô hình có thể truy vết.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **offline feature store**, **online feature store**, **feature view**, **materialization**, **feature vector** và **prediction log**.
2. Thiết lập cách dựng tập huấn luyện **point-in-time correct** bằng event time, thời điểm dữ liệu sẵn sàng và version của phép biến đổi.
3. So sánh đặc trưng offline/online theo **request ID, entity key, decision time, feature version, TTL và trạng thái truy xuất**; tránh so hai thời điểm không tương ứng.
4. Đo **coverage, mismatch, missing value, fallback rate, staleness, lag và latency** với mẫu số chính xác.
5. Khoanh vùng nguyên nhân lệch giữa đường batch và streaming: schema, cửa sổ, timezone, late events, encoding, version, backfill và TTL.
6. Thiết kế kiểm thử đối chiếu, canary, cảnh báo và quy trình khắc phục theo DataOps, bao gồm ví dụ SQL/Spark và trường hợp đặc trưng phục vụ xếp hạng kết quả RAG.

## 2. Kho đặc trưng ngoại tuyến và trực tuyến phục vụ nhu cầu khác nhau

**Feature (đặc trưng)** là dữ liệu đầu vào có ý nghĩa cho một tác vụ ML, chẳng hạn **orders_24h**, **customer_age_days**, **avg_order_amount_7d** hoặc **document_popularity_1h**. **Feature definition** gồm tên, khóa chủ thể, kiểu dữ liệu, quy tắc biến đổi, cửa sổ, timestamp, chính sách thiếu dữ liệu và phiên bản.

| Khía cạnh | Kho đặc trưng **ngoại tuyến** (offline) | Kho đặc trưng **trực tuyến** (online) |
| --- | --- | --- |
| Mục tiêu chính | Dựng tập huấn luyện, backtesting, phân tích lịch sử | Trả về feature vector với độ trễ thấp khi dự đoán |
| Dữ liệu | Lịch sử nhiều phiên bản hoặc snapshot theo thời gian | Thường giữ giá trị hiện hành/gần nhất cho mỗi entity |
| Truy vấn điển hình | Quét nhiều entity và mốc thời gian; point-in-time join | Truy xuất theo entity key cho một yêu cầu cụ thể |
| Quy mô truy cập | Batch lớn, throughput cao, thời gian chạy dài | Truy vấn ngắn, p95/p99 latency và độ sẵn sàng nghiêm ngặt |
| Cơ chế cập nhật | Batch/incremental, lưu phiên bản/snapshot | Materialization từ offline hoặc cập nhật streaming |
| Công cụ ví dụ | Lakehouse/warehouse, Spark, SQL, dbt | CSDL key-value, service hoặc feature-serving layer |
| Rủi ro | Leakage, chọn bản sửa tương lai, historical snapshot thiếu | Stale/missing features, TTL, lag cập nhật, timeout |

Đây là mô tả kiến trúc thường gặp, không phải giới hạn cứng. Một hệ thống có thể tính đặc trưng trực tiếp ở request time, duy trì lịch sử gần đây tại online store hoặc dùng chung một engine truy vấn. **Tên sản phẩm “feature store” không tự bảo đảm offline–online parity**; nhóm Data Engineering vẫn phải xác định ngữ nghĩa, cách ghi và cách kiểm chứng.

### 2.1. Một đường dữ liệu minh họa

~~~mermaid
flowchart LR
    A[App / CDC / event stream] --> B[Bronze và schema validation]
    B --> C[Silver / dữ liệu canonical]
    C --> D[Feature transformations có version]
    D --> E[Offline feature history]
    D --> F[Online materialization / streaming]
    E --> G[Point-in-time training join]
    F --> H[Online feature serving]
    H --> I[Inference service]
    I --> J[Prediction + feature retrieval log]
    J --> K[Offline parity evaluator]
    E --> K
    K --> L[DataOps alert / owner]
~~~

Luồng **train** đọc giá trị lịch sử ở một mốc hợp lệ; luồng **serve** đọc giá trị khả dụng khi yêu cầu đến. Một hệ thống streaming có thể cập nhật trực tiếp online store, còn offline nhận một bản sao sau đó. Trong trường hợp đó, dữ liệu không luôn đi qua offline trước; cần **lineage của cả hai đường** và quy tắc đồng bộ cụ thể.

### 2.2. Những thực thể cần quản trị phiên bản

| Đối tượng | Ví dụ | Tác động đến phép so sánh |
| --- | --- | --- |
| **Entity key** | (tenant_id, customer_id) | Tránh nối nhầm người/tenant |
| **Feature definition** | orders_24h@v3 | Xác định cửa sổ, kiểu, điều kiện tính |
| **Source/contract version** | orders.created@1.4 | Schema và ý nghĩa dữ liệu đầu vào |
| **Offline snapshot** | feature_history snapshot 814 | Lịch sử dùng dựng training |
| **Online materialization revision** | feature-sync-209 | Xác định bản đã phục vụ |
| **Model version** | fraud-model@2.7 | Biết mô hình kỳ vọng feature nào |
| **Request/decision time** | 2026-12-16T10:05:00Z | Mốc phân định dữ liệu được phép biết |
| **Feature fetch log** | inference-request-527 | Bằng chứng giá trị online thực tế |

**Không tái sử dụng tên feature cho hai nghĩa khác nhau mà không đổi version.** Ví dụ, **orders_24h** ở offline dùng trạng thái đơn cuối cùng còn online đếm mọi sự kiện “order_created” sẽ lệch dù cả hai cùng trả về số nguyên.

## 3. Ba chiếc đồng hồ: event time, availability time và decision time

Đây là phần quan trọng nhất để so sánh đúng.

- **Event time (\(t_e\))**: khi sự kiện nghiệp vụ thực sự diễn ra theo nguồn.
- **Available/observable time (\(t_a\))**: thời điểm giá trị hoặc đầu vào đã đủ điều kiện **để hệ thống phục vụ suy luận có thể sử dụng**. Có thể là lúc stream ghi thành công vào online store hoặc lúc nguồn cần thiết được tiếp nhận/xác nhận.
- **Decision/request time (\(t_d\))**: khi hệ thống ra quyết định hoặc thực hiện feature fetch phục vụ suy luận.

Đối với một đặc trưng lịch sử:

\[
t_e \le t_d
\quad\text{và}\quad
t_a \le t_d
\]

Hai điều kiện này đều cần thiết. Một sự kiện có event time trước thời điểm ra quyết định nhưng **chỉ đến hoặc được sửa và công bố sau đó** không được đưa vào tập huấn luyện dùng để mô phỏng quyết định cũ, nếu online thực tế chưa thể biết sự kiện ấy.

Nếu feature phục vụ online còn có độ trễ cập nhật \(L\), cần thêm ràng buộc chính sách về phiên bản đã materialize và thời điểm truy xuất. Không được tự giả định mọi bản ghi offline có \(t_a \le t_d\) đều đã được ghi vào online ngay lập tức.

### 3.1. Ví dụ: sự kiện xảy ra trước nhưng có mặt sau

Một khách hàng có các giá trị đã được dựng cho **orders_24h**:

| Bản cập nhật | Event time / effective time | Được online phục vụ từ | Giá trị |
| --- | --- | --- | ---: |
| F1 | 09:50 | 09:52 | 8 |
| F2 | 10:00 | 10:07 | 12 |
| F3 | 10:12 | 10:14 | 13 |

Tại **10:05**, F2 có event time 10:00 nhưng chưa sẵn sàng ở online; giá trị dùng để suy luận theo dữ kiện bảng là **8 (F1)**. Một phép **point-in-time join chỉ lọc event_time ≤ 10:05** sẽ chọn **12 (F2)** và tạo **data leakage theo availability time**.

Tại **10:09**, online đã phục vụ F2, nên giá trị mong đợi là **12**. Tại **10:15**, online có thể trả **13**, giả sử không có TTL, lỗi truy xuất, cache cũ hoặc cập nhật đồng thời khác.

**Điều kiện so sánh công bằng:** muốn đánh giá feature vector cho request lúc 10:05, phải lấy giá trị thực tế đã phục vụ tại 10:05, hoặc dựng lại lịch sử online theo timestamp có độ tin cậy. Không lấy **online hiện tại lúc 10:15** so trực tiếp với feature training gắn mốc 10:05 rồi gọi đó là skew.

### 3.2. Late events và bản sửa lịch sử

Giả sử giao dịch xảy ra lúc 09:58 nhưng producer phát lại và warehouse nhận lúc 10:20. Khi dựng tập training cho request 10:05:

- Nếu mục tiêu là mô phỏng **đúng điều kiện serving tại 10:05**, không được sử dụng giao dịch chỉ sẵn sàng lúc 10:20.
- Nếu mục tiêu là dựng **sự thật nghiệp vụ lịch sử** cho báo cáo hoặc gán nhãn sau này, dữ liệu cập nhật có thể được đưa vào một dataset khác, nhưng không thể coi đó là feature vector đã có tại 10:05.

Phân biệt **feature history bất biến theo thời gian công bố** với bảng snapshot được viết lại sau backfill. Đối với yêu cầu tái lập training thật sự, phải giữ hoặc có khả năng dựng được **các phiên bản lịch sử và thời điểm chúng trở nên khả dụng**.

### 3.3. Cửa sổ và timezone

Một đặc trưng **orders_24h** thường dùng cửa sổ nửa mở:

\[
[t_d-24h,\ t_d)
\]

Điều kiện chọn sự kiện có thể phụ thuộc sự kiện có hiệu lực hay thời điểm chụp feature; cả hai đội cần dùng **cùng định nghĩa**. Không nhầm “24 giờ gần nhất” với “hôm nay theo timezone địa phương”. Một batch tính lúc 00:00 UTC và một stream tính theo giờ Việt Nam có thể cho hai giá trị rất khác.

Đối với một quyết định diễn ra đúng lúc sự kiện phát sinh, cần quy tắc **thứ tự và khả năng quan sát**: sự kiện đang được đánh giá có được tính vào chính đặc trưng đầu vào không? Với phòng chống gian lận, thường cần tránh dùng thông tin hậu quyết định; quy tắc phải được ghi trong feature contract.

## 4. Training–serving skew là gì và không phải là gì?

**Training–serving skew** là sự khác biệt có ý nghĩa giữa **giá trị/định nghĩa/phân bố** đặc trưng mà mô hình được huấn luyện hoặc đánh giá offline và đặc trưng mà mô hình thực nhận khi inference. Cần phân loại nguyên nhân trước khi sửa:

| Dạng lệch | Ví dụ | Cần đối chiếu |
| --- | --- | --- |
| **Transformation skew** | Batch tính trung bình 7 ngày; stream chỉ 6 ngày do cắt cửa sổ | SQL/Python transform, boundary, timezone |
| **Availability skew** | Training dùng sự kiện đến muộn sau decision time | Event time, available_at và snapshot |
| **Materialization lag** | Offline có F2 nhưng online chưa cập nhật | Refresh job, stream backlog, commit timestamp |
| **Schema/type skew** | Offline decimal, online float/string | Serializer, precision, NULL/default |
| **Key skew** | Offline nối tenant_id + customer_id; online chỉ customer_id | Entity mapping và uniqueness |
| **TTL/fallback skew** | Online đã hết hạn và dùng 0; training bỏ hàng missing | TTL, fallback, model input preprocessing |
| **Version skew** | Model dùng v3 nhưng online service vẫn phục vụ v2 | Registry, release, feature definition |
| **Serving pipeline skew** | Online service chuẩn hóa đầu vào thêm một bước | Preprocessing, encode, model signature |
| **Data drift thực tế** | Hành vi khách hàng thay đổi theo mùa | Cửa sổ khác nhau và phân bố production |

**Data drift** do dân số, mùa vụ hoặc hành vi thực thay đổi **không nhất thiết là bug offline–online parity**. So sánh feature của cùng request/time/version mới giúp kết luận skew do hai đường tính. Kiểm định drift phân bố giữa các tuần là bài toán bổ sung, không thay thế việc đối chiếu từng key.

### 4.1. Hai mức so sánh phải tách biệt

1. **Value-level parity:** cùng request/feature/time/version, giá trị có khớp không? Dùng exact match hoặc tolerance có định nghĩa.
2. **Distribution-level parity:** khi lấy các request/cửa sổ tương đương, tỷ lệ NULL, quantile, histogram, cardinality có giống về mặt thống kê không?

Value-level mismatch có thể bị che trong histogram (100 bản ghi hoán đổi giá trị), còn histogram khác có thể do traffic khác nhau dù transform hoàn toàn giống. Nên đo cả hai, không thay thế.

## 5. Thiết kế feature contract có thể so sánh

Một contract hữu ích cần nói rõ không chỉ kiểu và tên mà cả **cách tính và thời gian**.

| Thuộc tính | Ví dụ | Lỗi khi không định nghĩa |
| --- | --- | --- |
| **feature_name, version** | customer.orders_24h@v3 | Đọc lẫn phiên bản |
| **entity_keys** | tenant_id, customer_id | Cross-tenant join |
| **value_type** | int64 | Offline long, online string |
| **source** | canonical orders.created | Đếm nhầm update/cancel events |
| **grain và filter** | Distinct order_id, status đủ điều kiện | Đếm trùng event |
| **window** | [decision_time-24h, decision_time), UTC | Off-by-one hoặc sai timezone |
| **event_time_column** | occurred_at | Dùng ingested_at sai mục đích |
| **availability_rule** | chỉ dữ liệu materialized trước request | Training dùng dữ liệu tương lai |
| **freshness_target** | online lag ≤ 3 phút | Đánh giá stale bằng cảm giác |
| **TTL và expiry** | 48 giờ từ feature materialization | Missing/default ngoài ý muốn |
| **missing/default** | NULL + indicator, không tự ép 0 | NULL và giá trị 0 bị nhầm |
| **rounding/precision** | decimal policy cho amount; tolerance cho float | Mismatch giả do encode |
| **owner, lineage** | feature-platform / orders-domain | Không ai xử lý incident |
| **privacy/access** | PII classification, purpose và retention | Phục vụ dữ liệu sai phạm vi |

Ví dụ YAML **trung lập nhà cung cấp**, không phải cấu hình chạy trực tiếp của một feature platform:

~~~yaml
feature:
  name: customer.orders_24h
  version: 3
  entity_keys: [tenant_id, customer_id]
  value_type: int64
  source_asset: lakehouse.silver.orders
  contract_ref: orders.created:1.4.0
  definition:
    aggregation: count_distinct
    distinct_key: order_id
    event_time: occurred_at
    window: "24h"
    bounds: "[decision_time - 24h, decision_time)"
    timezone: UTC
    accepted_statuses: [CREATED, PAID]
  historical:
    require_point_in_time_join: true
    require_availability_timestamp: true
  online:
    freshness_target_seconds: 180
    ttl_seconds: 172800
    missing_behavior: null_with_missing_indicator
  validation:
    exact_match_for_int64: true
    require_feature_definition_version_match: true
  owner: orders-feature-team
~~~

Giá trị **TTL=48 giờ** và **freshness=3 phút** là ví dụ để luyện thiết kế, không phải mức đề xuất chung. **Danh sách trạng thái CREATED/PAID** ở đây cũng phải được chuẩn hóa theo ngữ nghĩa: nếu một đơn có nhiều event theo trạng thái, phải deduplicate theo order_id hoặc xác định rõ “trạng thái có hiệu lực tại decision time”.

### 5.1. Feature registry và các phiên bản phải khớp

Một feature name trong code chưa đủ. Online service cần biết phiên bản **transform definition**, **serializer**, **entity key encoding**, **schema**, **source contract**; dataset training phải ghi cùng bộ metadata. Khi phát hành v4, nên thiết kế **dual-compute/dual-read** hoặc backfill có kiểm soát, rồi chuyển model consumer sau khi test parity, không âm thầm thay meaning của v3.

### 5.2. Tách feature store và vector store cho RAG

Feature store quản lý đặc trưng như **document_popularity_1h**, **user_topic_affinity** hay **source_quality_score**; vector store/chỉ mục tìm kiếm quản lý embedding, vector index và metadata của tài liệu để retrieval. Chúng có thể phối hợp trong bước **reranking hoặc personalization**, nhưng **không phải cùng một hệ thống**.

Trong pipeline RAG, một đặc trưng online có thể quyết định thứ hạng tài liệu được truy xuất. Vì vậy parity cần kiểm tra không chỉ giá trị feature mà còn **document_id, document_version, index revision, access policy và thời điểm feature khả dụng**. So offline metric xếp hạng với online khi tập tài liệu hoặc ACL khác nhau sẽ tạo kết luận sai.

## 6. Dựng feature huấn luyện có tính đúng thời điểm

### 6.1. Point-in-time join: hai điều kiện thời gian

Giả sử có bảng **training_requests** (request_id, tenant_id, customer_id, decision_time) và **feature_updates** (entity, feature_event_time, available_at, feature_value, feature_version, update_sequence). Để mô phỏng feature được phép dùng tại thời điểm quyết định, chỉ xét:

~~~text
same tenant_id + customer_id
AND feature_event_time <= decision_time
AND available_at <= decision_time
AND feature_version = requested_feature_version
AND chưa hết hạn theo chính sách
→ chọn bản cập nhật hợp lệ mới nhất theo thứ tự đã định
~~~

Lưu ý **latest** phải nói rõ theo thứ tự nào: thường chọn event/effective time, rồi dùng sequence/availability làm tie-breaker. Với bản sửa lịch sử hoặc CDC, chỉ chọn MAX(event_time) có thể chưa đủ để dựng trạng thái đúng; cần quy tắc version, tombstone và xử lý late correction được phê duyệt.

### 6.2. Ví dụ SQL point-in-time minh họa

Truy vấn dưới là **SQL dạng phổ quát, cần điều chỉnh dialect** theo warehouse; giả định:

- Bảng **feature_history** lưu các phiên bản bất biến và **available_at** đúng thời điểm feature lần đầu đã có thể được phục vụ.
- **update_sequence** là số thứ tự đáng tin để giải quyết tie trong một entity/feature.
- **request_id** là khóa duy nhất của yêu cầu; timestamp dùng UTC.
- Mỗi training request yêu cầu feature version **3**; không có thay đổi ACL hoặc tombstone ngoài phạm vi ví dụ.

~~~sql
WITH eligible AS (
    SELECT
        r.request_id,
        r.tenant_id,
        r.customer_id,
        r.decision_time,
        f.feature_value,
        f.feature_event_time,
        f.available_at,
        f.update_sequence,
        ROW_NUMBER() OVER (
            PARTITION BY r.request_id
            ORDER BY
                f.feature_event_time DESC,
                f.available_at DESC,
                f.update_sequence DESC
        ) AS rn
    FROM training_requests AS r
    LEFT JOIN feature_history AS f
      ON f.tenant_id = r.tenant_id
     AND f.customer_id = r.customer_id
     AND f.feature_name = 'customer.orders_24h'
     AND f.feature_version = 3
     AND f.feature_event_time <= r.decision_time
     AND f.available_at <= r.decision_time
)
SELECT
    request_id,
    tenant_id,
    customer_id,
    decision_time,
    feature_value AS orders_24h,
    feature_event_time,
    available_at
FROM eligible
WHERE rn = 1;
~~~

Với request không có feature hợp lệ, **LEFT JOIN** giữ request và cho feature NULL. Chính sách NULL/fallback phải được áp dụng tiếp theo **cùng quy tắc với online**; không được tự bỏ request missing khỏi tập training nếu serving vẫn dự đoán với giá trị fallback.

**Cảnh báo về độ đúng:** ví dụ trên chọn bản cập nhật mới nhất đủ điều kiện mà chưa mô hình hóa hiệu lực theo **valid_from/valid_to**, tombstone, TTL hoặc lịch sử kết quả đọc từ cache. Đối với hệ có những yếu tố này, cần đưa các điều kiện bổ sung vào truy vấn và test; **đủ event_time/available_at không tự chứng minh đã tái tạo đúng giá trị online thực tế**.

### 6.3. Feature window phải tính từ thời điểm quyết định

Với các phép tổng hợp theo cửa sổ, có hai hướng:

1. **Feature history precomputed:** lưu các giá trị sau mỗi lần cập nhật và **thời điểm chúng khả dụng**, rồi point-in-time join.
2. **On-demand historical computation:** với mỗi request, tổng hợp những sự kiện trong cửa sổ được phép biết tại decision time và tuân thủ availability cutoff.

Nếu chỉ chạy batch hiện tại trên toàn bộ lịch sử rồi áp một cửa sổ 24 giờ tính đến thời điểm hiện tại, đó không phải feature đã có tại những request lịch sử. Cũng cần thống nhất cách xử lý sự kiện huỷ/hoàn, trạng thái cuối cùng theo mốc thời gian và mức hạt **distinct order_id**.

### 6.4. Label leakage và feature leakage

Hai lỗi thường bị trộn:

- **Label leakage:** đặc trưng sử dụng thông tin về kết quả cần dự đoán mà chưa thể biết lúc ra quyết định, ví dụ trạng thái chargeback của giao dịch chỉ được xác nhận vài ngày sau.
- **Availability leakage:** đặc trưng dùng sự kiện đã xảy ra nhưng đến/chỉ được tính sau thời điểm quyết định.

Ví dụ, khi dự đoán khách hàng có hủy đăng ký trong 7 ngày tới, dùng **account_closed_at** lấy từ snapshot hiện tại cho request của tuần trước có thể tiết lộ kết quả. Point-in-time join đúng về event_time của một feature khác **không sửa** lỗi định nghĩa của feature bị leakage này.

## 7. Hiểu chính xác giá trị online được phục vụ

Trên online path, một request thường trải qua:

~~~text
HTTP/gRPC request
  → identity / tenant / model version
  → resolve feature contract và keys
  → online store GET / feature service
  → deserialize / type conversion
  → check TTL, freshness và policy
  → apply fallback/default/imputation
  → model preprocessing
  → model prediction
  → log provenance theo request
~~~

Phải quyết định **điểm so sánh**. Có ít nhất ba giá trị:

1. **Raw value** được lưu trong online store.
2. **Feature service output** sau giải mã, TTL và fallback.
3. **Model input value** sau chuẩn hóa/encode/imputation.

Nếu training dùng giá trị được chuẩn hóa nhưng parity checker so với raw integer từ online store, kết quả mismatch là đương nhiên. Trong vận hành tốt, hãy giám sát cả **raw-to-served** và **served-to-model-input** hoặc định rõ một **canonical comparison boundary**.

### 7.1. TTL và freshness không giống nhau

**TTL** thường quy định một entry tồn tại tối đa bao lâu theo quy tắc lưu trữ/expiry của online store. **Freshness** mô tả giá trị phản ánh sự kiện mới nhất cách thời điểm yêu cầu bao lâu. Một entry vừa được materialize lúc 10:00 có thể vẫn chứa sự kiện cuối cùng lúc 08:00; entry **chưa hết TTL** nhưng feature có thể **stale** đối với SLA 5 phút.

| Tình huống | TTL | Freshness | Diễn giải |
| --- | --- | --- | --- |
| Mới materialize dữ liệu 2 phút trước, event mới nhất 1 phút trước | Còn hiệu lực | Tốt | Có khả năng phục vụ theo SLA |
| Mới ghi 1 phút trước, nhưng event mới nhất 3 giờ trước | Còn hiệu lực | Kém | Pipeline/materialization dùng dữ liệu cũ |
| Event mới nhất 1 phút trước, entry bị expire do TTL đặt quá ngắn hoặc sai clock | Hết hạn | Có thể tốt theo event time | Serving trả missing/fallback |
| Key chưa từng tồn tại ở online | Không có entry | Không xác định | Cold start/coverage gap hoặc dữ liệu thiếu |

Không biến **NULL**, **không có key**, **TTL expired**, **timeout** và **giá trị số 0 hợp lệ** thành cùng một nhãn. Một mô hình cần biết mức thiếu dữ liệu và cách áp dụng fallback đúng theo feature contract.

### 7.2. Eventual consistency và lag

Trong nhiều kiến trúc, offline store và online store được cập nhật **bất đồng bộ**. Khoảng lệch ngắn có thể nằm trong SLO. Vì thế parity checker phải:

- Lưu **feature_updated_at**, **materialized_at**, request fetch time và batch/offset/commit version khi có.
- Chỉ so những request/feature có thể dựng lại cùng điều kiện thông tin; đánh dấu những trường hợp chưa đủ bằng chứng.
- Phân biệt mismatch **trong lag được phép** với **vi phạm chính sách freshness hoặc materialization**.
- Theo dõi **tỷ lệ bản ghi đã sẵn sàng ở offline nhưng chưa tới online**, không tự xem tất cả là bug transform.

Với feature kiểu “latest value”, nếu online chỉ giữ bản hiện tại, sau khi cập nhật nó không còn biết chính xác giá trị đã phục vụ ở request cũ. Muốn audit trung thực, cần **feature retrieval log/snapshot** hoặc một nguồn lịch sử serving có thể tái dựng và được kiểm chứng.

## 8. Thiết kế nhật ký suy luận để đối chiếu mà không lộ dữ liệu

Mỗi lần inference nên có provenance:

| Trường | Tại sao cần? |
| --- | --- |
| **request_id / trace_id** | Ghép đúng lần dự đoán và bản ghi phục vụ |
| **decision_time, fetch_started_at, fetch_completed_at** | Mốc đánh giá thời gian và latency |
| **model_id/model_version** | Xác nhận yêu cầu feature của mô hình |
| **feature_view_id/version** | Định nghĩa và schema đã dùng |
| **entity_key reference** | Ghép đúng chủ thể, theo quyền truy cập |
| **online revision/materialization run** | Truy đến lô cập nhật online |
| **feature_event_time / available_at** | Đo freshness và logic PIT |
| **lookup_status** | FOUND/MISSING/EXPIRED/TIMEOUT/FALLBACK |
| **served value hoặc secure value reference** | Giá trị thực đã đến mô hình |
| **preprocessing/version** | Biết giá trị trước/sau encode |
| **artifact/config digest** | Tìm code và cấu hình phục vụ |

Không tự động log nguyên feature vector chứa PII vào hệ quan sát công khai. Có thể áp dụng **sampling có kiểm soát, token hóa định danh, mã hóa, retention, quyền riêng, value reference hoặc checksum**. Tuy nhiên **hash không đủ cho tất cả loại parity**: với giá trị số cần xem sai số, hash mất thông tin độ lệch. Hãy thiết kế vùng so sánh hạn chế quyền, lưu metric tổng hợp ra monitoring chung và tránh gửi payload nhạy cảm vào alert.

Ví dụ một event **minh họa**:

~~~yaml
feature_fetch:
  request_id: req-527
  decision_time: "2026-12-16T10:05:00Z"
  feature_name: customer.orders_24h
  feature_version: 3
  model_ref: fraud-model:2.7
  entity_ref: "restricted://entity/req-527"
  fetch_started_at: "2026-12-16T10:05:00.040Z"
  fetch_completed_at: "2026-12-16T10:05:00.052Z"
  status: FOUND
  feature_event_time: "2026-12-16T09:50:00Z"
  materialized_at: "2026-12-16T09:52:00Z"
  served_value_ref: "restricted://feature-logs/req-527"
  online_revision: "materialization-209"
  model_preprocessing_version: "input-schema-7"
~~~

**Trạng thái log là ví dụ**, không phải dữ liệu production. Đừng dùng **fetch_completed_at** thay **decision_time** mà không xác định điểm request thật sự ra quyết định; nếu hệ thống dùng dữ liệu thay đổi trong lúc fetch, timestamp và policy nhất quán phải được định nghĩa.

## 9. Đo parity: mẫu số và ngưỡng có ý nghĩa

Giả sử có tập request cần đối chiếu \(R\), mỗi request có \(m\) feature cần đánh giá. Đơn vị đo có thể là **request-feature pair**, không phải chỉ request. Cần xác định rõ:

- **Eligible pairs:** những cặp có đủ metadata để so đúng thời điểm/version.
- **Matched pairs:** có cả giá trị offline tái dựng và giá trị online đã log.
- **Mismatched pairs:** cặp đủ hai phía nhưng không đạt luật so sánh.
- **Unavailable pairs:** một phía thiếu dữ liệu/không tái dựng được, tách nguyên nhân.
- **Fallback pairs:** online đã dùng chính sách fallback, dù giá trị cuối cùng có vẻ hợp lệ.

### 9.1. Công thức cơ bản

\[
\operatorname{ComparisonCoverage}
=\frac{N_{\text{matched pairs}}}{N_{\text{eligible pairs}}}\times100\%
\]

\[
\operatorname{MismatchRate\mid Matched}
=\frac{N_{\text{mismatched pairs}}}{N_{\text{matched pairs}}}\times100\%
\]

\[
\operatorname{ParityRate\mid Matched}
=1-\frac{N_{\text{mismatched pairs}}}{N_{\text{matched pairs}}}
\]

Nếu muốn đánh giá mức phục vụ đúng trên **toàn bộ eligible pairs**, định nghĩa riêng **End-to-end comparable success** và coi unavailable là không đạt theo policy. Đừng che tỷ lệ không so được bằng cách chỉ báo parity của những cặp còn lại.

### 9.2. Exact match và tolerance

| Loại feature | Quy tắc so | Lưu ý |
| --- | --- | --- |
| **int64, bool, enum** | Exact equality sau chuẩn hóa kiểu và NULL | Không tự cast string “0” thành số 0 nếu hợp đồng không cho |
| **Decimal/tổng tiền** | So sau chuẩn hóa scale và đơn vị đã duyệt | Tránh float cho đối soát tiền chính xác |
| **Float** | \(\lvert a-b\rvert\le atol+rtol\lvert b\rvert\) | Chọn **b** làm giá trị tham chiếu, ghi rõ NaN/Inf |
| **Vector/embedding** | Norm/cosine hoặc per-dimension tolerance có định nghĩa | Phải cùng model embedding/dimension/normalization |
| **Categorical map/list** | Canonical encoding và quy tắc thứ tự | Set, list có thứ tự và multiset không giống nhau |
| **Missing/fallback** | So trạng thái lookup + giá trị cuối cùng | NULL, expired và timeout không đồng nhất |

Với số thực gần 0, chỉ dùng sai số tương đối có thể tạo cảnh báo lớn giả; dùng **absolute tolerance** phù hợp. Với mô hình nhạy với sai số nhỏ, không dùng tolerance rộng để “làm đẹp” dashboard. Ghi version của quy tắc so sánh và giới hạn dựa trên tác động mô hình.

### 9.3. Tránh nhầm mức độ lệch với khả năng gây hại

Một sai lệch từ 0,1 thành 0,2 có thể nhỏ tuyệt đối nhưng tăng 100% tương đối. Một sai lệch trong ngưỡng số học có thể vẫn đẩy dự đoán qua ranh giới quyết định. Ngoài mismatch rate, có thể chạy **shadow inference** với vector offline/online:

- So độ chênh prediction score, quyết định phân loại hoặc thứ hạng.
- Đánh giá theo segment nhạy cảm về SLA và chất lượng.
- Không cho phép một chỉ số trung bình che mismatch nghiêm trọng ở nhóm nhỏ.
- Kết hợp dữ liệu nhãn thực tế khi có để đo hiệu quả, không suy từ parity rằng mô hình chắc chắn chính xác.

## 10. Ví dụ tính toán parity và chẩn đoán

Một ca giám sát giả định lấy **10.000 cặp request-feature** đủ điều kiện. Sau khi ghép theo request, entity, feature version và decision time:

| Kết quả so sánh | Số cặp |
| --- | ---: |
| Có đủ giá trị offline và online để so | 9.700 |
| Online thiếu/hết hạn/không cung cấp được | 200 |
| Không dựng được giá trị offline với metadata hiện có | 100 |
| Trong 9.700 cặp đủ dữ liệu: giá trị khớp | 9.650 |
| Trong 9.700 cặp đủ dữ liệu: giá trị lệch | 50 |

Kiểm tra tổng: **9.700 + 200 + 100 = 10.000**, và **9.650 + 50 = 9.700**.

Kết quả:

\[
\operatorname{Coverage}=\frac{9700}{10000}=97\%
\]

\[
\operatorname{MismatchRate\mid Matched}=\frac{50}{9700}
\approx0{,}5155\%
\]

\[
\operatorname{ParityRate\mid Matched}=\frac{9650}{9700}
\approx99{,}4845\%
\]

Nếu định nghĩa **tỷ lệ so khớp trên toàn bộ eligible pairs**, giá trị chỉ là **9.650/10.000 = 96,5%**. Không được báo cáo 99,48% mà bỏ qua 300 cặp thiếu/không đủ bằng chứng; cũng không cộng 200 cặp thiếu online vào mismatch giá trị nếu chúng chưa có giá trị để so. Có thể công bố cả **mismatch among matched**, **coverage** và **unavailable breakdown**.

Giả sử 50 mismatch gồm:

- **20 cặp** lệch do làm tròn/kiểu dữ liệu.
- **30 cặp** online phục vụ phiên bản materialization cũ dù offline snapshot đã có dữ liệu mới hợp lệ.

Phải tiếp tục kiểm tra 30 trường hợp materialization đã **vượt freshness target** hay còn trong độ trễ cho phép. Cả 20 lệch kiểu cũng cần xem mức ảnh hưởng model, không tự bỏ qua tất cả khi chỉ số mismatch nhỏ.

## 11. Triển khai so sánh bằng SQL và Spark

### 11.1. Chuẩn hóa dữ liệu ghép cặp

Một cách thiết kế bảng đối chiếu:

~~~text
comparison_pairs
  request_id
  tenant_id / entity_ref
  decision_time
  feature_name / feature_version
  offline_value / offline_status
  served_value / online_status
  feature_event_time / online_materialized_at
  model_version / config_revision
  comparison_rule_version
~~~

**Một cặp duy nhất** được xác định bởi **request_id + feature_name + feature_version** khi request_id đã định danh chính xác một lần fetch. Nếu một request có nhiều lần đọc cùng feature (retry, ensemble, shadow model), cần thêm **fetch attempt/consumer ID** để tránh join nhân bản.

### 11.2. SQL đánh giá exact-match

Giả sử dữ liệu đã ghép cặp, các giá trị integer hợp lệ và các trạng thái thiếu đã được phân loại:

~~~sql
WITH classified AS (
  SELECT
      request_id,
      feature_name,
      CASE
        WHEN offline_status <> 'FOUND'
          OR online_status <> 'FOUND' THEN 'UNAVAILABLE'
        WHEN offline_value_int64 = online_value_int64 THEN 'MATCH'
        ELSE 'MISMATCH'
      END AS comparison_result
  FROM monitoring.feature_comparison_pairs
  WHERE feature_version = 3
    AND feature_name = 'customer.orders_24h'
)
SELECT
    comparison_result,
    COUNT(*) AS pair_count
FROM classified
GROUP BY comparison_result;
~~~

**Điều kiện quan trọng:** nếu offline_status hoặc online_status có thể NULL, phải có nhánh xử lý trạng thái UNKNOWN; trong SQL, so sánh với NULL cho kết quả UNKNOWN, không hoạt động giống boolean thường. Trước query này, kiểm tra **mỗi cặp key có đúng một hàng**, cùng comparison rule và phạm vi thời gian.

Truy vấn chỉ cho số lượng match/mismatch. Để đo coverage và parity, áp dụng công thức ở mục 9 với mẫu số rõ ràng. Không so giá trị integer sau khi đã áp fallback mà không lưu lookup status; hai giá trị 0 có thể “khớp” dù một phía là bản ghi hợp lệ và phía kia thiếu key.

### 11.3. PySpark tạo phép so có kiểm soát

Ví dụ dưới giả định một DataFrame đã chứa **mỗi cặp request-feature đúng một hàng**, với các cột giá trị kiểu số thực. Nó áp dụng sai số theo công thức \(atol+rtol\lvert b\rvert\), trong đó **offline_value là tham chiếu**.

~~~python
from pyspark.sql import functions as F

atol = 1e-6
rtol = 1e-4

pairs = spark.table("monitoring.feature_comparison_pairs")
eligible = pairs.where(
    (F.col("feature_name") == "customer.avg_amount_7d")
    & (F.col("feature_version") == 2)
)

both_found = (
    (F.col("offline_status") == "FOUND")
    & (F.col("online_status") == "FOUND")
)
within_tolerance = (
    F.abs(F.col("online_value_float") - F.col("offline_value_float"))
    <= F.lit(atol) + F.lit(rtol) * F.abs(F.col("offline_value_float"))
)

classified = eligible.withColumn(
    "comparison_result",
    F.when(~both_found, F.lit("UNAVAILABLE"))
     .when(within_tolerance, F.lit("MATCH"))
     .otherwise(F.lit("MISMATCH")),
)
summary = classified.groupBy("comparison_result").count()
~~~

**Đây là ví dụ giản lược**: trước khi dùng ở production phải validate **trạng thái NULL/UNKNOWN**, xử lý **NaN/Inf**, kiểm tra kiểu dữ liệu, tính duy nhất của cặp, lỗi cast và khả năng so sánh theo cùng feature version. Với dữ liệu nhạy cảm, chỉ công bố **metric tổng hợp**, không hiển thị raw vector trong log hoặc notebook công khai.

### 11.4. Dùng dbt và DataOps để cố định metric

dbt có thể quản lý các mô hình lịch sử/so sánh, kiểm tra uniqueness và quan hệ khóa. Ví dụ metadata kiểm thử đơn giản:

~~~yaml
version: 2
models:
  - name: feature_comparison_pairs
    description: "Một hàng cho mỗi request-feature-attempt"
    columns:
      - name: comparison_pair_id
        data_tests:
          - not_null
          - unique
      - name: feature_version
        data_tests:
          - not_null
      - name: comparison_result
        data_tests:
          - not_null
~~~

Các test này **không tự xác minh tính đúng điểm thời gian**. Cần thêm kiểm thử dựa trên fixture về available_at, TTL, late events, tombstone, fallback và logic so sánh. Phải gắn dữ liệu metric với **feature definition version, model version, source snapshot, run ID, artifact digest và thời điểm kiểm tra**.

## 12. Quality gates khi phát hành feature và mô hình

Không chờ đến khi model production suy giảm mới phát hiện đường offline/online khác nhau. Đặt gate theo vòng đời:

| Điểm chốt | Kiểm tra | Khi không đạt |
| --- | --- | --- |
| **PR sửa feature definition** | Cửa sổ, kiểu, khóa, availability semantics, test fixture | Chặn merge hoặc yêu cầu owner review |
| **Schema/contract change** | Backward/forward compatibility, missing/nullable, đơn vị | Không phát hành hoặc cách ly |
| **Backfill offline** | Tập training point-in-time correct, không dùng correction tương lai | Giữ snapshot candidate |
| **Online materialization** | Độ phủ key, update lag, monotonic revision, error rate | Chặn chuyển consumer/khắc phục cập nhật |
| **Release model** | Model signature khớp feature view version và preprocessing | Chặn rollout |
| **Canary/shadow inference** | Parity, fallback, freshness, latency và chênh lệch prediction | Dừng hoặc giảm phạm vi rollout |
| **Daily monitoring** | Mismatch theo segment, missing rate, drift và SLO | Mở incident theo mức ảnh hưởng |
| **Feature deletion/privacy** | Tombstone/retention lan tới online, offline, log và cache | Ngăn phục vụ dữ liệu không còn được phép |

### 12.1. Bộ fixture cần có

Ít nhất kiểm tra:

1. **Event đến đúng giờ** và online đã materialize.
2. **Event time trước request nhưng available_at sau request** → training không được dùng.
3. **Hai bản cùng event time nhưng source sequence khác** → chọn bản đúng thứ tự.
4. **Cửa sổ tại biên 24 giờ** → biết rõ đầu biên được tính, cuối biên có tính hay không.
5. **Key không có ở online** → model sử dụng đúng trạng thái missing/fallback.
6. **TTL expired** dù entry từng tồn tại → không coi là found.
7. **Source schema đổi kiểu/đơn vị** → gate bắt lỗi hoặc migration có version.
8. **Cập nhật/xóa chủ thể dữ liệu** → cache và online serving không tái sinh bản ghi đã bị loại theo policy.
9. **Tenant ID trùng customer ID** → không nối xuyên tenant.
10. **Backfill lịch sử** → tập training cũ không tự đổi mà thiếu release/snapshot version.

### 12.2. Một quality rule minh họa

~~~yaml
feature_parity_gate:
  feature_view: customer.orders_24h
  feature_version: 3
  cohort: canary_inference_requests
  minimum_pairs: 10000
  minimum_comparison_coverage: 0.99
  maximum_mismatch_rate_among_matched: 0.001
  maximum_online_fallback_rate: 0.005
  maximum_materialization_lag_seconds: 180
  compare_at: served_feature_value
  on_failure: pause_rollout_and_alert_owner
~~~

Các ngưỡng là **giả định minh họa**, không phải tiêu chuẩn áp dụng mọi mô hình. Khi có nhiều feature hoặc segment, cần chính sách riêng theo mức quan trọng và đủ cỡ mẫu. Một feature rủi ro cao có thể cần **zero tolerance về sai khóa hoặc rò rỉ dữ liệu**, còn sai số float cần tolerance định nghĩa rõ.

## 13. Triage khi giá trị huấn luyện và suy luận lệch nhau

Trình tự điều tra khuyến nghị:

1. **Xác minh comparator:** request/feature/version khớp, timezone cùng chuẩn, dataset comparison đúng window, không nhân bản khi join.
2. **Xem trạng thái lookup:** FOUND, MISSING, EXPIRED, TIMEOUT, FALLBACK và quá trình preprocessing. Phân biệt giá trị số 0 thật với default.
3. **Kiểm tra thời điểm:** decision_time, event time, source ingested time, materialized_at, TTL, late arrival.
4. **So source và transform:** logic đếm/trung bình/window, dedup, currency, timezone, cast và schema version ở hai đường.
5. **Kiểm tra online path:** queue/backlog, materialization run, cache invalidation, entity mapping, batch/stream offset và khả năng phục vụ.
6. **Kiểm tra training reconstruction:** có dùng snapshot sửa sau decision time, thiếu phiên bản cũ hay chọn latest theo event time mà bỏ qua available_at?
7. **Phân nhóm ảnh hưởng:** theo model, version, tenant/region, giờ, feature, kiểu mismatch và mức chênh prediction.
8. **Contain và sửa:** giảm rollout, dùng bản feature/model đã kiểm chứng, sửa transform hoặc materialization, chạy đối soát lại và ghi bằng chứng.

### 13.1. Tìm chặng bắt đầu lệch

~~~mermaid
flowchart TD
    A[Parity gate phát hiện lệch] --> B{Đúng request/time/version?}
    B -- Không --> C[Sửa comparator, log và key]
    B -- Có --> D{Cả hai phía có giá trị?}
    D -- Không --> E[Kiểm tra missing/TTL/fallback/coverage]
    D -- Có --> F{Event và availability cutoff hợp lệ?}
    F -- Không --> G[Sửa point-in-time join / leakage]
    F -- Có --> H{Transform và serializer cùng version?}
    H -- Không --> I[Đồng bộ feature definition và rollout]
    H -- Có --> J[Kiểm tra materialization, cache và streaming lag]
    E --> K[Candidate fix + canary]
    G --> K
    I --> K
    J --> K
    K --> L[Re-run parity + model impact tests]
    L --> M{Đạt gate?}
    M -- Có --> N[Promote và theo dõi]
    M -- Không --> O[Giữ rollout, điều tra tiếp]
~~~

### 13.2. Khi cần replay hoặc backfill

Nếu transform bị sửa để tính đúng **orders_24h**, có thể cần:

- **Backfill offline history** cho các mốc dùng trong training, giữ version/snapshot và không xóa bằng chứng cũ.
- **Replay streaming/materialization** với checkpoint hoặc nhánh riêng và idempotent writes, tránh ghi đè dữ liệu hợp lệ của stream live.
- **Cập nhật online store** theo version/key và thứ tự đáng tin; không cho bản replay cũ ghi đè bản mới.
- **Đối soát model serving** sau khi chuyển feature version; không chỉ so giá trị của bảng offline.
- **Xử lý downstream** nếu dự đoán đã phát sinh quyết định hoặc thông báo cần đánh giá lại.

Replay không được tự động gọi lại API tính phí, gửi email hoặc thực hiện quyết định nghiệp vụ ngoài phạm vi được duyệt. Với dữ liệu cá nhân, phải tôn trọng retention, yêu cầu xóa và quyền sử dụng khi phục hồi feature lịch sử.

## 14. Phép so sánh trong trường hợp ML và RAG

Với mô hình phân loại, một feature như **customer.orders_24h** có ảnh hưởng trực tiếp đến dự đoán. Với hệ thống RAG, đặc trưng có thể dùng ở **retrieval reranking**, ví dụ:

- **document_popularity_1h**: số lần mở tài liệu hợp lệ trong một giờ.
- **document_freshness_days**: số ngày từ bản tài liệu có hiệu lực.
- **user_topic_affinity**: mức tương tác gần đây với chủ đề.
- **document_trust_score**: điểm từ hệ thống đánh giá nguồn có version.

So sánh offline–online vẫn cần **đúng entity (user_id/document_id), thời điểm, version và availability**. Nhưng cần thêm:

| Thành phần | Câu hỏi kiểm tra |
| --- | --- |
| **Document corpus/index** | Online dùng cùng revision tài liệu và index nào với tập đánh giá offline? |
| **Embedding/model version** | Query/document embedding có được tạo bằng cùng phiên bản và cách chuẩn hóa? |
| **Access policy** | Tài liệu được phép trả cho người dùng này tại thời điểm request không? |
| **Feature rerank** | Score được lấy từ online feature version nào; có stale/fallback không? |
| **Metric RAG** | Recall@k, nDCG, groundedness/citation coverage được đo trên cùng tập ứng viên và quyền không? |

Không nhầm **embedding index drift** với **feature store parity**. Nếu tập tài liệu thay đổi giữa offline evaluation và online request, ranking khác nhau có thể không do sai giá trị feature. Cần lưu **retrieval candidate set, index revision và metadata quyền** khi đánh giá nguyên nhân.

Ví dụ, tài liệu D-17 có **document_popularity_1h=40** trong tập đánh giá lúc 10:00; online lúc 10:05 chỉ có 35 do stream cập nhật chậm. Nếu mô hình reranker được huấn luyện với 40, nó có thể xếp hạng khác. Nhưng trước khi gọi là skew, phải kiểm tra cả hai giá trị có tham chiếu **cùng khoảng cửa sổ** và tập sự kiện **đã sẵn sàng trước 10:05** hay không.

## 15. Bài thực hành: đối chiếu kho offline và online cho mô hình gian lận

**Bối cảnh giả định:** Nhóm Data Engineering phát hành đặc trưng **customer.orders_24h@v3** cho mô hình **fraud-model@2.7**. Feature có khóa ghép **tenant_id + customer_id**, kiểu int64, đếm distinct order_id trong khoảng **[decision_time − 24 giờ, decision_time)** theo UTC, chỉ với dữ liệu đã có thể phục vụ trước lúc quyết định. Online store giữ giá trị mới nhất và có TTL; các prediction request được log vào vùng hạn chế quyền.

### Dữ kiện A: lịch sử một khách hàng

| Feature update | Feature event time | Online materialized_at | Giá trị |
| --- | --- | --- | ---: |
| F1 | 09:50 | 09:52 | 8 |
| F2 | 10:00 | 10:07 | 12 |
| F3 | 10:12 | 10:14 | 13 |

Các thời điểm đều thuộc **16/12/2026 UTC**. Giả sử F1, F2, F3 đã có mặt ở offline history với cả hai loại timestamp chính xác; chưa có timeout, expired TTL, cache cũ, hoặc sự kiện khác ngoài bảng.

### Dữ kiện B: thống kê giám sát

Trong **10.000 cặp request-feature đủ điều kiện** của canary:

- **9.700** cặp có đủ hai phía và ghép đúng theo request/feature version.
- **200** cặp thiếu giá trị online vì missing/expired/timeout.
- **100** cặp chưa thể dựng đúng giá trị offline từ lịch sử hiện có.
- Trong **9.700** cặp so được, **9.650 khớp** và **50 lệch**.
- Trong 50 cặp lệch: **20 do làm tròn/biểu diễn kiểu**, **30 do online phục vụ revision cũ**.

Chính sách canary **giả định** yêu cầu:

- **Comparison coverage ≥ 99%**;
- **Mismatch rate among matched ≤ 0,1%**;
- **Materialization lag ≤ 3 phút** cho feature quan trọng;
- Không chấp nhận lấy dữ liệu xuất hiện sau **decision_time** vào training.

### Dữ kiện C: thay đổi triển khai

Nhóm producer sửa phép tính feature từ đếm **mọi event** sang đếm **distinct order_id** để loại trùng do retry. Batch Spark offline đã dùng v3, nhưng một nhóm worker streaming online vẫn chạy transform v2 trong thời kỳ rollout. Model tiếp tục nhận request mới. Một số giá trị v2 và v3 có thể tình cờ bằng nhau.

### Yêu cầu

1. Với request vào **10:05, 10:09 và 10:15 UTC**, xác định giá trị feature cần thấy từ lịch sử online ở dữ kiện A; giải thích vì sao chỉ lọc **feature event time ≤ decision_time** có thể gây leakage.
2. Tính **comparison coverage**, **mismatch rate among matched**, **parity rate among matched** và **tỷ lệ cặp khớp trên toàn bộ eligible pairs** từ dữ kiện B. Mỗi metric có mẫu số gì?
3. Đối chiếu với ba điều kiện giả định: **coverage**, **mismatch** và **lag**. Có được promote v3 cho toàn bộ production chỉ dựa trên những số liệu này không? Nêu kiểm tra còn thiếu.
4. Phân biệt **20 mismatch do kiểu dữ liệu**, **30 mismatch do stale revision** và **300 cặp không so được**. Vì sao không nên gom tất cả thành cùng một “mismatch value”?
5. Khi online còn worker v2 mà offline đã tính v3, hãy đề xuất quy trình rollout an toàn gồm **feature version**, **canary**, **materialization** và **model consumer**.
6. Viết các trường tối thiểu của một event **prediction-feature log** để sau hai tuần vẫn truy được đúng giá trị online đã phục vụ; chú ý dữ liệu cá nhân.
7. Giả sử cùng feature được dùng để rerank tài liệu trong RAG. Cần thêm những version và thông tin nào để tránh đổ nhầm lỗi ranking cho feature parity?

### Gợi ý tự đối chiếu

**Câu 1.** Lúc **10:05 → 8** vì F2 chưa được materialize; **10:09 → 12** vì F2 đã phục vụ; **10:15 → 13** vì F3 đã phục vụ. Chỉ dùng event time ở 10:05 có thể chọn F2=12 dù khả dụng từ 10:07, tức đưa thông tin đến sau quyết định vào feature training.

**Câu 2.** Coverage = **9.700/10.000 = 97%**. Mismatch among matched = **50/9.700 ≈ 0,5155%**. Parity among matched = **9.650/9.700 ≈ 99,4845%**. Tỷ lệ khớp trên eligible = **9.650/10.000 = 96,5%**. Các con số được tính trên **cặp request-feature**, không suy ra tỷ lệ request hoặc tỷ lệ khách hàng nếu một request có nhiều feature.

**Câu 3.** **Không promote**: coverage 97% thấp hơn 99%, mismatch 0,5155% cao hơn 0,1%. Từ dữ kiện tổng chưa thể kiểm chứng quy tắc lag 3 phút cho toàn bộ canary; cần đo lag theo từng request, materialization timestamp và nguồn, cùng impact trên score. Riêng F2 từ event time 10:00 đến materialized 10:07 là **7 phút**, vượt 3 phút **theo định nghĩa lag event-to-materialization** của ví dụ; vẫn phải phân biệt với trường hợp event/feature chỉ sẵn sàng muộn ở producer.

**Câu 4.** Hai phía đều có giá trị nhưng sai biểu diễn/logic là **mismatch among matched**; cặp online thiếu hoặc offline không dựng được là **unavailable**, làm giảm coverage. Cần theo dõi fallback, timeout, stale update và điều kiện runtime riêng; không báo mismatch rate chỉ trên 9.700 mà bỏ qua 300 cặp.

**Câu 5.** Ghim contract v3, cập nhật transform của cả batch và stream, dual-compute v2/v3 vào namespace/key hoặc view riêng khi cần; materialize v3 và kiểm tra parity trên canary; đổi model consumer sang v3 sau khi gate đạt; giám sát mismatch/lag/fallback và chỉ ngừng v2 khi không còn consumer theo kế hoạch. Không cập nhật âm thầm meaning của v2.

**Câu 6.** Cần **request_id, decision_time, entity reference bảo vệ, model version, feature name/version, fetch time, online revision, feature event/materialized time, lookup status, preprocessing version, served value hoặc secure reference, config/artifact version**. Quyền/retention/log sampling phải phù hợp chính sách; không log raw PII tùy tiện.

**Câu 7.** Thêm **document_id/version, query/candidate set, vector index revision, embedding model version, ACL/access context, reranking version và thời điểm tài liệu có hiệu lực**. Ranking khác có thể do tài liệu/index hoặc quyền truy cập khác, không phải feature store.

## 16. Các lỗi thường gặp khi đối chiếu offline–online

1. **So offline của hôm qua với online hiện tại:** hai thời điểm khác nhau không phải parity test. So cùng decision time và phục dựng giá trị đã phục vụ.
2. **Chỉ lọc event time mà bỏ availability time:** training có thể dùng thông tin chỉ đến sau quyết định.
3. **Giả định online store có lịch sử:** nhiều online store chỉ giữ giá trị cuối; cần log serving/snapshot riêng.
4. **Nhầm commit mới với feature mới:** entry được ghi gần đây vẫn có thể phản ánh event cũ, dẫn đến stale feature.
5. **Nhầm TTL với freshness:** chưa hết hạn không bảo đảm dữ liệu đáp ứng SLA; expired không đồng nghĩa event time cũ.
6. **Bỏ qua NULL và default:** 0 hợp lệ, 0 fallback, missing, expired và timeout mang ý nghĩa khác nhau.
7. **Dùng chỉ số parity cao mà bỏ qua coverage thấp:** nhiều request thiếu có thể biến mất khỏi mẫu số.
8. **Không ghim feature definition version:** v2 và v3 cùng tên nhưng logic khác dễ gây skew kín.
9. **So raw online với input đã chuẩn hóa ở training:** boundary khác dẫn đến mismatch giả.
10. **Dùng float equality tuyệt đối hoặc tolerance không có giải thích:** tạo báo động giả hoặc che sai lệch tác động model.
11. **Chỉ đo histogram:** phép join sai giữa hai khách hàng có thể giữ nguyên phân bố nhưng gây rủi ro nghiêm trọng.
12. **Bỏ qua entity key đa tenant:** ID trùng giữa tenant có thể nối nhầm dữ liệu và vi phạm quyền.
13. **Backfill làm ghi đè lịch sử online/training:** không giữ version và availability cutoff thì không tái lập được quyết định cũ.
14. **Chỉ kiểm tra offline model metric:** mô hình đạt AUC tốt offline không chứng minh inference nhận đúng feature.
15. **Đổ mọi sai lệch ranking RAG cho feature:** index, corpus, embedding, ACL và candidate set cũng có version và điều kiện thời gian.
16. **Ghi feature vector nhạy cảm vào metric/log:** dễ lộ dữ liệu khách hàng; cần quyền, retention, sampling và vùng so sánh phù hợp.
17. **Replay cả luồng nghiệp vụ để sửa feature:** có thể gửi lại email, thanh toán hoặc hành động ngoài phạm vi; recovery phải cách ly side effect.

## 17. Câu hỏi ôn tập

1. Vì sao training dataset nên chọn giá trị tại **decision time**, không phải giá trị mới nhất hiện có trong offline history?
2. Điều kiện **event_time ≤ decision_time** đã đủ để ngăn leakage chưa? Cần thêm điều kiện và metadata nào?
3. Khi nào **online materialization lag** là lệch được phép, khi nào trở thành vi phạm SLO?
4. Vì sao một online entry có TTL còn hiệu lực vẫn có thể stale?
5. Tỷ lệ parity trong số cặp so được là 99,9% nhưng coverage chỉ 60%. Bạn có nên kết luận feature serving tin cậy không?
6. So sánh **NULL, key missing, TTL expired, timeout, default 0** cần những trạng thái nào?
7. Khi model dùng feature v3 nhưng một số worker vẫn phục vụ v2, làm sao phát hiện và rollout an toàn?
8. Một bảng offline đã backfill sửa dữ liệu lịch sử. Điều kiện nào cho phép dựng lại giá trị mà serving đã có từ một tháng trước?
9. Value-level parity và distribution-level parity kiểm tra những loại lỗi khác nhau như thế nào?
10. Nếu một query RAG dùng cùng reranker nhưng kết quả khác, vì sao phải kiểm tra document/index/ACL trước khi quy lỗi cho feature?
11. Những trường nào của prediction log có thể chứa dữ liệu cá nhân; kiểm soát chúng như thế nào khi kiểm thử?
12. Một feature parity gate thất bại trên vài tenant nhưng đạt toàn cục. Bạn sẽ ưu tiên điều tra theo tiêu chí nào?

**Ghi nhớ:** So sánh kho đặc trưng ngoại tuyến và trực tuyến phải bắt đầu từ **định nghĩa feature và mốc quyết định**, sau đó kiểm tra **dữ liệu nào đã sẵn sàng, phiên bản nào được phục vụ và model thực nhận giá trị gì**. Một phép parity đáng tin không chỉ trả lời “hai số có bằng nhau không”, mà còn phân biệt missing, stale, fallback, lag và leakage, gắn với lineage, quality gate và quy trình DataOps để huấn luyện, suy luận và các ứng dụng ML/RAG vận hành nhất quán.
