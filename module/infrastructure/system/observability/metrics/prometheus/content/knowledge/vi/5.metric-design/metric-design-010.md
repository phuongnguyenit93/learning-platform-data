# Đặt ngân sách số chuỗi và đánh giá chi phí trước khi thêm metric

Trong Prometheus, việc thêm một metric không chỉ là thêm một dòng code. **Mỗi tổ hợp tên metric và giá trị nhãn (labels) khác nhau tạo một time series**, đi kèm chi phí bộ nhớ, CPU, đĩa, đường truyền, remote write và thời gian truy vấn. Một metric tưởng như nhỏ có thể trở thành hàng chục nghìn chuỗi khi nhân với số instance, route, phương thức HTTP, loại kết quả và các bucket histogram.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, kiến thức này là nền tảng để vận hành mô hình scrape, service discovery, relabeling, PromQL, recording/alerting rules, TSDB và dashboard Grafana mà không tạo gánh nặng không kiểm soát. Bài thuộc chương **Thiết kế metric** và trả lời một câu hỏi thực tế: **trước khi merge một pull request thêm metric, làm sao tính trước số chuỗi mới, chi phí dài hạn và rủi ro khi hệ thống mở rộng?**

Sau bài học, bạn sẽ có thể:

1. Phân biệt **cardinality hiện tại**, **series mới phát sinh**, **tốc độ samples** và **churn**.
2. Ước lượng tác động của loại metric, labels, histogram buckets, scrape interval và số replica.
3. Đặt một **series budget** có số liệu, chủ sở hữu, mức cảnh báo và quy trình phê duyệt.
4. Đọc thống kê TSDB và viết PromQL để đối chiếu dự báo với thực tế.
5. Quyết định giữ, sửa hoặc từ chối một metric, thay vì đợi tới khi TSDB quá tải.

## 1. Đơn vị phải ngân sách hóa: một time series là gì?

Prometheus xác định chuỗi thời gian bằng cặp **tên metric + bộ labels**. Ví dụ:

~~~text
http_requests_total{job="checkout",instance="api-1",method="GET",route="/cart",code_class="2xx"} 1200
http_requests_total{job="checkout",instance="api-1",method="POST",route="/cart",code_class="2xx"} 700
http_requests_total{job="checkout",instance="api-2",method="GET",route="/cart",code_class="2xx"} 1400
~~~

Ba dòng này đại diện cho **ba time series**, dù cùng tên metric. Mỗi lần scrape tạo thêm sample theo thời gian cho từng series vẫn hoạt động, chứ không nhất thiết tạo một time series mới.

~~~mermaid
flowchart LR
  A["Metric name + bộ labels"] --> B["Một time series"]
  B --> C["Scrape t=0: sample"]
  B --> D["Scrape t=15s: sample"]
  B --> E["Scrape t=30s: sample"]
  F["Giá trị label mới"] --> G["Time series khác"]
~~~

Điều quan trọng: **số sample khác số series**. Có 10.000 series được scrape mỗi 15 giây tương đương lý tưởng khoảng **667 samples/giây**; sau một ngày là **57,6 triệu samples**, dù số series có thể không thay đổi.

### 1.1. Bốn chỉ số phải được tách riêng

| Khái niệm | Định nghĩa | Rủi ro nổi bật |
|---|---|---|
| **Active/Head series** | Số chuỗi đang được TSDB quản lý trong head; không nhất thiết bằng số chuỗi trả về tại một thời điểm truy vấn | RAM, index, chi phí quản lý series |
| **Cardinality của một metric** | Số tổ hợp label khác nhau cho tên metric đó | Một tên metric tạo rất nhiều series |
| **Ingestion rate** | Số samples thực nhận mỗi giây | CPU ingest, WAL, disk, remote write, tốc độ tăng dung lượng |
| **Series churn** | Tốc độ tạo mới và loại bỏ series do label/target thay đổi | Áp lực RAM, index, WAL, compaction, dù số active series không quá lớn |

Một chuỗi có thể ngừng xuất hiện trong kết quả PromQL tức thời do staleness nhưng **chưa được giải phóng khỏi head ngay lập tức**. Bởi vậy không dùng một biểu thức **count()** tại thời điểm hiện tại như số liệu thay thế hoàn hảo cho thống kê head TSDB.

**Churn cao** khác với **cardinality cao nhưng ổn định**: có thể chỉ có 5.000 series “đang thấy” mỗi thời điểm, nhưng nếu label **session_id** thay đổi liên tục, hàng trăm nghìn series khác nhau có thể xuất hiện trong một ngày.

### 1.2. Các yếu tố quyết định chi phí

~~~mermaid
flowchart TB
  L["Số tổ hợp labels"] --> S["Số time series"]
  T["Số targets và replicas"] --> S
  K["Loại metric: Counter/Gauge/Histogram/Summary"] --> S
  S --> RAM["RAM / index / TSDB head"]
  S --> SR["Tốc độ samples/giây"]
  I["Scrape interval"] --> SR
  SR --> DISK["WAL + blocks + retention"]
  SR --> RW["Remote write / network"]
  S --> Q["PromQL fan-out / recording rules"]
  CH["Series churn"] --> RAM
  CH --> DISK
~~~

Một series không có “giá cố định”. Chi phí phụ thuộc loại sample (float hay native histogram), độ dài và số labels, số sample, tần suất scrape, tuổi thọ, compression, pattern truy vấn và kiến trúc lưu trữ.

## 2. Công thức dự toán cardinality trước khi viết code

Với một metric dạng Counter/Gauge có **các label hữu hạn**, ước tính số series tối đa trên **một Prometheus**:

~~~text
series_per_metric
  ≈ targets × product(cardinality của từng label phân biệt trên mỗi target)
~~~

Khi một tổ hợp labels không tồn tại trong thực tế, tích các số lượng ở trên là **ước lượng cận trên** nếu giả định mọi tổ hợp đều xuất hiện. Cần làm rõ label nào độc lập và label nào tương quan.

Ví dụ dịch vụ Checkout:

| Chiều (dimension) | Số giá trị dự kiến | Ghi chú |
|---|---:|---|
| **instance** | 12 | 12 replica ứng dụng được scrape |
| **route** | 8 | Dùng route template cố định, không phải URL thô |
| **method** | 3 | GET, POST, DELETE |
| **code_class** | 3 | 2xx, 4xx, 5xx |
| **job** | 1 | checkout-api; không làm tăng tích |
| **environment** | 1 | production; không làm tăng tích trong phạm vi này |

Tối đa:

~~~text
12 instances × 8 routes × 3 methods × 3 code classes
= 864 series cho một Counter/Gauge
~~~

Sự xuất hiện của label mới như **tenant_id** có 500 giá trị làm cận trên nhảy thành **864 × 500 = 432.000 series**. Nếu số tenant không bị giới hạn và còn tăng theo thời gian, 432.000 chỉ là một mốc tạm thời, không phải trần an toàn.

### 2.1. Tại sao nên dùng giá trị cực đại theo thiết kế thay vì chỉ dùng snapshot?

Một thử nghiệm staging có 2 instance, 3 route và gần như không có lỗi 5xx có thể quan sát ít series. Nhưng production có 12 instance, 8 route, traffic tới đủ status classes và 3 availability zones. Dự toán phải bao gồm ít nhất:

- **Mức thường ngày:** các tổ hợp đang hoạt động ở production.
- **Peak hợp lý:** scale-out, tăng traffic, một tính năng thêm route/status mới.
- **Giới hạn hợp đồng:** giá trị có thể đạt được nếu sản phẩm tăng gấp 3 hoặc 10 lần.
- **Churn:** có label nào tạo giá trị hoàn toàn mới theo mỗi deploy, pod, request, user hay session?

Không nên lấy **số series hiện tại × 2** một cách máy móc nếu có label về bản chất không giới hạn. Đặt tên route với template như **/orders/:id** giúp giữ 1 giá trị; xuất **/orders/12345** làm label khiến số series tăng theo số đơn hàng.

### 2.2. Label tốt, label nguy hiểm

| Label | Thường nên dùng? | Cách kiểm soát |
|---|---|---|
| **method** | Có | Giá trị từ enum cố định |
| **status_class** | Có | 2xx/4xx/5xx thay vì exception message |
| **route** | Có điều kiện | Route template cố định, audit số route |
| **service**, **team**, **environment** | Có | Danh mục chuẩn hóa |
| **instance**, **pod** | Cần thiết tùy tầng | Tính cả scale-out và churn do rollout |
| **customer_tier** | Có điều kiện | Danh mục nhỏ, không phải customer ID |
| **user_id**, **session_id**, **request_id** | Không | Đưa vào logs/traces thay vì metrics labels |
| **email**, IP người dùng, URL chứa ID | Không | Rủi ro cardinality và thông tin nhạy cảm |
| **error_message**, stack trace | Không | Chuỗi không giới hạn; dùng error_class enum |
| **build_sha** | Có điều kiện | Dễ tăng series theo mỗi deploy; ưu tiên info metric có vòng đời được quản trị hoặc dữ liệu deployment |

Đổi **user_id** thành một hash vẫn tạo nhãn gần như duy nhất và **không giải quyết cardinality**. Hơn nữa, label không nên được sử dụng để lưu dữ liệu cá nhân hoặc chi tiết giao dịch.

## 3. Một metric Histogram có thể đắt hơn Counter nhiều lần

### 3.1. Counter/Gauge thường tạo một series trên mỗi bộ label

Với ví dụ 864 tổ hợp, nếu thêm:

~~~text
checkout_requests_total{route,method,code_class,instance}
~~~

thì có thể tạo tối đa khoảng **864 time series** (chưa tính các nhãn động khác do hệ thống thêm vào).

### 3.2. Classic histogram tạo nhiều series cho cùng bộ label

Giả sử thêm **checkout_request_duration_seconds** dạng classic histogram, với **10 bucket ranh giới (đã bao gồm +Inf)**. Với mỗi bộ label, exporter thông thường xuất:

- 10 chuỗi **checkout_request_duration_seconds_bucket{le="..."}**.
- 1 chuỗi **checkout_request_duration_seconds_sum**.
- 1 chuỗi **checkout_request_duration_seconds_count**.

Do đó:

~~~text
864 tổ hợp labels × (10 buckets + 2 chuỗi sum/count)
= 10.368 time series
~~~

Nếu duration histogram này là metric mới **bên cạnh** Counter requests có sẵn, footprint series lý thuyết của hai metric cộng lại là **10.368 + 864 = 11.232 series**.

**Bucket +Inf cũng là một bucket**, không được quên khi tính số lượng. Danh sách ranh giới phải được xác nhận ở client library cụ thể; exporter có thể xuất chuỗi bổ sung như **_created**. Một classic histogram có nhiều bucket để tăng độ chính xác p95 sẽ đồng thời làm số series tăng.

Ví dụ ngắn:

~~~text
checkout_request_duration_seconds_bucket{route="/checkout",le="0.1"} 240
checkout_request_duration_seconds_bucket{route="/checkout",le="0.3"} 510
checkout_request_duration_seconds_bucket{route="/checkout",le="1"} 650
checkout_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 700
checkout_request_duration_seconds_sum{route="/checkout"} 90.0
checkout_request_duration_seconds_count{route="/checkout"} 700
~~~

Đây là **6 series float** cho một bộ nhãn route khi dùng 4 bucket, không phải 1 series có 6 sample. Bucket của classic histogram có tính tích lũy theo **le**.

### 3.3. Native histogram không nhân series theo số bucket, nhưng có chi phí trên mỗi sample

Native histogram thường biểu diễn **count, sum và các buckets trong một histogram sample**, thay vì một chuỗi float riêng cho mỗi bucket. Vì vậy với 864 bộ nhãn, có thể có khoảng **864 time series** thay vì 10.368 series classic histogram. Tuy nhiên mỗi histogram sample có thể **lớn hơn một float sample đáng kể** và chi phí phụ thuộc bucket schema, độ phân giải, dữ liệu thực và hỗ trợ của remote storage/query backend.

Không thể suy luận:

~~~text
Native histogram dùng 1/12 số series
=> chắc chắn dùng 1/12 RAM, disk và remote-write bytes
~~~

Suy luận trên sai vì **series count** và **bytes/sample** là hai yếu tố khác nhau. Khi cân nhắc native histogram, cần đo phiên bản client/Prometheus, kích thước mẫu, throughput và khả năng tương thích của hệ thống nhận.

### 3.4. Summary cũng phải được ngân sách hóa theo quantiles

Một Summary thường có **_sum**, **_count** và tùy client có **Q** chuỗi **{quantile="..."}** cho mỗi bộ label. Nếu client xuất 3 quantiles, cận trên cơ bản là:

~~~text
864 bộ nhãn × (3 quantiles + 2 counters)
= 4.320 time series
~~~

Nhưng **quantile Summary tính tại ứng dụng không tổng hợp được qua nhiều instances để ra quantile toàn cụm**. Không chọn Summary chỉ vì ít series hơn classic histogram nếu yêu cầu là SLO p95 toàn dịch vụ. Một số client, chẳng hạn Python prometheus_client, không xuất quantile cho Summary; phải kiểm tra thực tế thay vì tự giả định Q=3.

### 3.5. Bảng quyết định ban đầu

| Loại metric | Series theo ví dụ 864 bộ label | Khả năng gộp phân phối giữa replica | Kiểm tra chi phí |
|---|---:|---|---|
| Counter/Gauge | 864 | Không áp dụng | Samples/s, số label |
| Classic histogram: 10 bucket + sum/count | 10.368 | Có qua rate(bucket) và histogram_quantile | Số buckets, độ phân giải, số label |
| Summary: 3 quantiles + sum/count | 4.320 | Không gộp được các quantile | Client CPU, Q, labels |
| Native histogram | Khoảng 864 | Có, nếu schema tương thích | Bytes/sample, schema, backend |

Các con số chỉ minh họa cận trên, không đo từ một hệ thống thực. Trong giai đoạn di trú, một ứng dụng có thể xuất đồng thời classic và native histogram, khi đó **cần tính cả hai footprint** thay vì cộng nhầm theo một loại.

## 4. Từ số series sang samples/giây, retention và dung lượng

Cận trên ingestion cho một tập series ổn định, mỗi scrape tạo một sample:

~~~text
samples_per_second
  ≈ active_series / scrape_interval_seconds

samples_per_day
  ≈ samples_per_second × 86.400
~~~

Nếu 10.368 series Histogram được scrape mỗi 15 giây:

~~~text
10.368 / 15           = 691,2 samples/giây
691,2 × 86.400         = 59.719.680 samples/ngày
59.719.680 × 15 ngày  = 895.795.200 samples
~~~

Với một giả định nén rất thô **1,5 bytes/sample** cho chuỗi float ổn định:

~~~text
895.795.200 × 1,5 ≈ 1.343.692.800 bytes
                  ≈ 1,25 GiB dữ liệu sample nén
~~~

Đây **chỉ là phần ước tính mẫu nén**, **không phải** dung lượng ổ đĩa cần cấp. Dữ liệu thực còn index, label symbols, head, WAL, m-mapped chunks, compaction tạm, metadata, churn và dung lượng dự phòng. Công thức trong tài liệu storage Prometheus dùng mức tham khảo khoảng **1–2 bytes/sample**, nhưng đây là ước lượng thô và không nên áp dụng mù quáng cho native histogram, sample thưa hay nhãn thay đổi mạnh.

Không có công thức cố định chuyển từ series sang RAM. Các yếu tố như số labels, độ dài giá trị nhãn, lượng series được tạo mới, head chunks, các recording rules và concurrency truy vấn đều tác động. **Đo bằng canary với workload gần production là bước bắt buộc nếu metric dự kiến chiếm đáng kể ngân sách.**

### 4.1. Scrape interval thay đổi điều gì?

Nếu tăng scrape interval từ 15 giây lên 30 giây và mọi thứ khác giữ nguyên:

- **Số series gần như không đổi** (10.368 nếu mọi bộ nhãn còn tồn tại).
- **Ingestion rate giảm xấp xỉ một nửa** từ 691,2 xuống 345,6 samples/giây.
- **Sample count** và các chi phí phụ thuộc số mẫu theo thời gian thường giảm.
- **Độ phân giải thời gian kém hơn**; cửa sổ PromQL và khả năng phát hiện sự cố ngắn cần được kiểm tra lại.

Tăng interval **không chữa lỗi cardinality** nếu nhãn không giới hạn. Cũng không mặc nhiên bảo đảm RAM giảm một nửa vì head vẫn quản lý các series và mẫu đã ghi trong cửa sổ nhất định.

### 4.2. Hai Prometheus replica tạo hai lần công việc thu thập

Một mô hình HA với Prometheus A và B cùng scrape các target sẽ có khoảng **10.368 series trên A** và **10.368 series trên B** theo giả định này. Mỗi máy cần ngân sách RAM/disk riêng. Tổng công việc scrape và lưu cục bộ tăng, còn lượng dữ liệu cuối cùng tại remote storage tùy hệ thống nhận có **HA dedup** hay không.

Đừng báo **20.736 active series trên một Prometheus** nếu 10.368 series thực tế được phân bố giữa hai TSDB độc lập. Ngược lại, cũng đừng quên hai luồng gửi dữ liệu khi lập dự toán băng thông remote write.

### 4.3. Recording rules cũng tạo series mới

Một recording rule như:

~~~yaml
groups:
  - name: checkout-aggregates
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

sẽ tạo các series theo **labels còn lại** của biểu thức, với nhịp evaluation của rules. Chúng **không thay thế các series đầu vào**, trừ khi có cấu hình chủ động ngừng ingest dữ liệu gốc. Cần đưa các series do recording rules và alerting/observability nội bộ phát sinh vào phần ngân sách còn lại.

Trong một hệ thống lớn, query nặng trên metric high-cardinality cũng tăng chi phí **CPU và RAM tạm tại query engine** dù disk chưa đầy. Không đánh đồng “đĩa còn chỗ” với “PromQL hoạt động an toàn”.

## 5. Đặt ngân sách số chuỗi như một giới hạn vận hành

“Ngân sách số chuỗi” (**series budget**) là một mức công suất mà một nhóm dịch vụ được phép sử dụng trong một TSDB hoặc hệ thống lưu trữ, kèm phương án giám sát, dự phòng tăng trưởng và thủ tục xử lý khi vượt ngưỡng. Nó phải là **quyết định dựa trên capacity thực**, không phải một con số cố định áp dụng cho mọi tổ chức.

Một chính sách thực tế thường có nhiều tầng:

| Tầng budget | Nội dung | Người chịu trách nhiệm |
|---|---|---|
| **Prometheus instance/shard** | Tổng số series head, sample rate, resource headroom trên một scraper | Observability/SRE |
| **Service/job** | Các series do một nhóm dịch vụ hoặc exporter tạo ra | Service owner |
| **Metric family** | Cận trên riêng cho một Counter/Histogram/Summary lớn | Người thêm metric |
| **Label dimensions** | Danh sách label và tập giá trị tối đa được chấp thuận | Developer + reviewer |
| **Churn budget** | Số series mới mỗi phút/giờ do rollout hoặc nhãn thay đổi | SRE + platform |
| **Remote storage/tenant** | Ingestion, retention và giới hạn backend ngoài nếu có | Platform/storage owner |

**Không dùng mỗi giới hạn series để thay thế các giới hạn khác:** một histogram native có ít series nhưng sample lớn; một truy vấn PromQL phức tạp có thể dùng nhiều CPU dù cardinality không quá lớn; một exporter có ít series nhưng update/scrape rất thường xuyên vẫn tạo tải đáng kể.

### 5.1. Ví dụ ngân sách minh họa

Giả sử một Prometheus sản xuất đã được kiểm thử ở cấu hình hiện tại, nhóm vận hành quyết định các mốc sau:

| Thành phần | Mức ví dụ | Ý nghĩa |
|---|---:|---|
| Mục tiêu head series toàn Prometheus | 200.000 | Trần hoạch định nội bộ, **không phải giới hạn mặc định của Prometheus** |
| Dự trữ an toàn cho tăng trưởng và sự cố | 40.000 | 20% để lại cho scale-out, exporter mới, churn |
| Tổng budget phân bổ cho các nhóm | 160.000 | Không cấp hết sức chứa giả định |
| Budget của dịch vụ checkout | 12.000 | Hạn mức series của service này |
| Series checkout đang quan sát | 4.000 | Baseline đã đo, gồm metrics hiện tại và rules liên quan |
| Khoảng trống còn lại của checkout | 8.000 | Phần có thể xem xét cấp thêm |

Đề xuất thêm classic histogram **10.368 series** làm checkout tăng từ **4.000 lên 14.368**, vượt budget **12.000**. Reviewer có cơ sở yêu cầu thay đổi thiết kế trước khi merge.

Nếu bỏ nhãn **method** khỏi histogram duration nhưng vẫn giữ nhãn method trên Counter request-rate, số series của histogram giảm theo cận trên:

~~~text
12 instances × 8 routes × 3 code_classes × (10 buckets + 2)
= 3.456 series

4.000 baseline + 3.456 mới = 7.456 series
~~~

Thiết kế sửa lại **nằm trong hạn mức được giao** với giả định các số liệu đúng và các nhãn còn lại hữu hạn. Tuy nhiên người phê duyệt vẫn cần kiểm tra sample rate, churn, truy vấn thực tế và tác động lên SLO. Nếu hệ thống cần latency riêng cho từng method, có thể cần một thiết kế metric khác thay vì bỏ dimension một cách máy móc.

### 5.2. Cách đặt ngưỡng

Một chính sách ví dụ có thể dùng:

- **Dưới 70% budget:** bình thường, metric mới vẫn phải trình cận trên và mục đích.
- **Từ 70% đến dưới 85%:** cảnh báo sớm, yêu cầu lý do cụ thể cho mỗi dimension mới.
- **Từ 85% đến 100%:** yêu cầu owner/SRE duyệt, kèm kế hoạch giảm tải hoặc tăng capacity.
- **Từ 100%:** ngừng nhận thêm metric nếu không có ngoại lệ được phê duyệt, giới hạn thời hạn và kế hoạch xử lý.

Các tỷ lệ này là **chính sách mẫu**, không phải chuẩn hoặc default của Prometheus. Phải điều chỉnh theo thử nghiệm RAM/CPU/disk, số scraper replica, remote backend và mức tăng trưởng của từng tổ chức.

**Ngân sách nên có ngày xem xét lại.** Một con số hợp lý cho 12 replica có thể không còn đủ khi autoscaling lên 80 replica hoặc thay đổi retention từ 15 lên 90 ngày. Mục tiêu là chặn một metric có chi phí không cân xứng, không phải ngăn mọi nhu cầu quan sát mới.

### 5.3. Budget dùng “head series” hay “series thấy trong PromQL”?

Một tổ chức có thể quản trị **head series ở cấp Prometheus** và **series đang có dữ liệu ở thời điểm truy vấn ở cấp service**, nhưng không nên cộng/trừ hai loại số liệu như thể chúng hoàn toàn tương đương:

- **prometheus_tsdb_head_series** đo series của TSDB head theo ngữ nghĩa internal metric.
- **count({job="checkout-api"})** đếm series có mẫu tại thời điểm instant query tương ứng, có thể không thấy series đã stale.
- **Series churn** có thể làm head giữ series vừa ngừng hoạt động.
- **Recording rules** tạo thêm metric không còn mang label **job="checkout-api"**, nhưng vẫn tốn tài nguyên.

Vì vậy phải viết rõ **định nghĩa chỉ số và nguồn đo** trong tài liệu budget. Không đưa ra một con số “series tổng” mà không nói đó là head, instant vector hay bộ series trong một khoảng thời gian.

## 6. Đo cardinality và chi phí trước/sau triển khai

### 6.1. TSDB status API

Prometheus cung cấp endpoint:

~~~bash
curl -s 'http://localhost:9090/api/v1/status/tsdb?limit=20'
~~~

Phần thống kê thường gồm:

- **headStats.numSeries:** số series trong TSDB head.
- **seriesCountByMetricName:** những tên metric chiếm nhiều series.
- **labelValueCountByLabelName:** số lượng giá trị của các tên label.
- **seriesCountByLabelValuePair:** các cặp label/value xuất hiện trong nhiều series.
- **memoryInBytesByLabelName:** mức byte của chuỗi label values theo cách tính của API, **không phải RAM tổng của label trong tiến trình**.

Các trường trả về có thể có khác biệt theo phiên bản Prometheus. Trường label có rất nhiều giá trị đáng chú ý, nhưng **số giá trị riêng của từng label không cho biết chính xác số tổ hợp labels**. Ví dụ **route=8** và **method=3** không bảo đảm có đủ 24 tổ hợp thật.

API là công cụ điều tra, không phải nguồn duy nhất để dự đoán tài nguyên. Endpoint có thể lộ thông tin labels cần bảo vệ truy cập; một hệ thống nhiều triệu series có thể cần cẩn thận khi gọi các truy vấn thống kê hoặc endpoint liệt kê series lớn.

### 6.2. Các PromQL đo số series đang hiện diện

**Đếm series của job checkout tại thời điểm truy vấn:**

~~~promql
count({job="checkout-api"})
~~~

**Top metric names theo số series trong một job:**

~~~promql
topk(
  10,
  count by (__name__) (
    {job="checkout-api"}
  )
)
~~~

**Đếm riêng các chuỗi của classic histogram checkout:**

~~~promql
count(
  {job="checkout-api",
   __name__=~"checkout_request_duration_seconds_(bucket|sum|count)"}
)
~~~

**Đếm số giá trị route có dữ liệu của Counter checkout:**

~~~promql
count(
  count by (route) (
    checkout_requests_total{job="checkout-api"}
  )
)
~~~

Các phép **count()** ở trên phản ánh instant vector được PromQL nhìn thấy; chúng không phải ảnh chụp hoàn chỉnh của mọi series đã tạo trong suốt retention. Trên hệ thống lớn, **count by (__name__)** có thể cần duyệt nhiều series: chạy trong phạm vi job/metric cụ thể, quan sát timeout và chi phí query.

### 6.3. Metric tự theo dõi TSDB

**Tổng head series:**

~~~promql
prometheus_tsdb_head_series
~~~

**Tốc độ tạo series mới trong 5 phút:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Tốc độ series bị loại khỏi head:**

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

**Tốc độ mẫu được append vào head:**

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Một dạng cảnh báo về trần head series, với ngưỡng chỉ mang tính ví dụ:**

~~~promql
prometheus_tsdb_head_series > 170000
~~~

Nếu đang dùng nhiều Prometheus replica, cần đặt label chọn instance phù hợp hoặc dùng biểu thức nhóm rõ ràng; không cộng số head series từ các replica HA rồi so với budget **một server**.

Một spike ở **series_created_total** kèm head series chưa tăng quá mạnh vẫn có thể cho thấy **churn cao**. Hãy tìm label nào liên tục xuất hiện giá trị mới (pod UID, request ID, path động, error message...) thay vì chỉ tăng memory cho Prometheus.

### 6.4. Theo dõi lượng sample theo target

Prometheus tạo các metric tự báo cáo kết quả scrape như:

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

Và:

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

**scrape_samples_scraped** là số mẫu thu được qua scrape trước khi các mẫu bị bỏ bởi metric relabeling; **scrape_samples_post_metric_relabeling** cho biết lượng mẫu sau bước này. Đây là các **Gauge theo từng target và lần scrape**, không phải Counter samples/giây. Có thể tính tổng số mẫu trong kỳ scrape của các target đang được thu:

~~~promql
sum(scrape_samples_post_metric_relabeling{job="checkout-api"})
~~~

Rồi chia cho scrape interval khi interval của các target đồng nhất để ước lượng samples/giây. Trên hệ thống có interval khác nhau, target biến động hoặc scrape lỗi, ưu tiên đối chiếu trực tiếp với **rate(prometheus_tsdb_head_samples_appended_total[5m])** và các chỉ số ingest phù hợp.

### 6.5. Quan sát churn với mẫu nhãn thay đổi

Giả sử một metric có label **pod_name**; mỗi lần deploy xóa 20 pods cũ và tạo 20 pods mới. Head series không nhất thiết giảm ngay khi các pod cũ biến mất. Nếu mỗi pod xuất 200 metric series, một lần rollout có thể tạo thêm khoảng **4.000 series mới** trong head trước khi series cũ hết vòng đời.

Cần đo:

1. **Tốc độ head series mới** bằng Counter created_total.
2. **Tốc độ series bị remove** và hành vi head series theo thời gian.
3. **Nhãn gây churn** bằng thống kê TSDB và dữ liệu service discovery.
4. **Thời gian rollout/autoscale** để so sánh spike series với hoạt động hệ thống.
5. **RAM/WAL/compaction** nếu hiện tượng lặp thường xuyên.

Không dùng duy nhất **count by (pod)** để kết luận không có churn vì metric đó chỉ thấy các series vẫn có mẫu ở thời điểm truy vấn.

## 7. Thiết kế metric giữ được giá trị nhưng giảm chi phí

### 7.1. Giảm labels tại nguồn instrumentation

**Sai:** xuất mỗi URL thực tế thành một label.

~~~text
http_request_duration_seconds{path="/orders/10001"} ...
http_request_duration_seconds{path="/orders/10002"} ...
http_request_duration_seconds{path="/orders/10003"} ...
~~~

**Đúng hơn:** lấy route template do framework định tuyến cung cấp:

~~~text
http_request_duration_seconds{route="/orders/{id}"} ...
~~~

Đổi tên label từ **path** sang **route** không đủ nếu giá trị vẫn chứa ID. Phải chuẩn hóa **giá trị**, giới hạn danh sách route được cho phép và xác định giá trị fallback như **"other"**.

Một ví dụ Python cho Counter chi phí thấp hơn, với tập nhãn có giới hạn:

~~~python
from prometheus_client import Counter

REQUESTS = Counter(
    "checkout_requests_total",
    "Total HTTP requests handled by checkout",
    ["route", "method", "status_class"],
)

KNOWN_ROUTES = {"/checkout", "/cart", "/orders/{id}"}
KNOWN_METHODS = {"GET", "POST", "DELETE"}

def record_request(route_template: str, method: str, status_code: int) -> None:
    route = route_template if route_template in KNOWN_ROUTES else "other"
    normalized_method = method if method in KNOWN_METHODS else "other"
    status_class = f"{status_code // 100}xx"
    if status_class not in {"2xx", "4xx", "5xx"}:
        status_class = "other"

    REQUESTS.labels(
        route=route,
        method=normalized_method,
        status_class=status_class,
    ).inc()
~~~

Cần truyền **route_template do framework xác nhận**, không phải đường dẫn request thô đã bị biến thành template bằng phép thay thế không an toàn. Nếu yêu cầu điều tra request đơn lẻ, dùng structured logs/tracing với trace ID; đừng lưu trace ID vào Prometheus label.

### 7.2. Giảm dimensions theo câu hỏi vận hành

Trước khi giữ một label, trả lời: “**Cảnh báo, truy vấn hay quyết định vận hành nào cần dimension này?**”

Ví dụ duration p95 của checkout cần phân theo **route** và **code_class** nhưng không cần phân theo **method** vì mỗi route chỉ có một method phổ biến. Có thể xuất:

- Counter **checkout_requests_total** phân theo route/method/code_class để báo cáo lưu lượng.
- Histogram **checkout_request_duration_seconds** chỉ phân theo route/code_class để tính latency SLO.

Từ ví dụ ở mục 5, cắt method khỏi histogram giúp giảm cận trên từ **10.368 xuống 3.456 series**, nhưng Counter gốc vẫn giữ thông tin method cho những câu hỏi về traffic. Đây là quyết định thiết kế có mục đích, không phải xóa nhãn ngẫu nhiên.

### 7.3. Chọn bucket vừa đủ theo SLO

Classic histogram cần những bucket phục vụ câu hỏi vận hành. Nếu SLO quy định **95% request dưới 300 ms**, nên có bucket **le="0.3"** và các bucket lân cận hợp lý để tính độ trễ/tỷ lệ đạt SLO. Không cần thêm hàng chục bucket “cho chắc” nếu chi phí vượt budget và không mang lại thông tin hữu ích.

Đừng loại bucket **+Inf**: classic histogram dùng nó để đếm tổng quan sát, và **histogram_quantile()** cần cấu trúc bucket hợp lệ. Khi giảm số bucket, phải đánh giá sai số ước lượng quantile và ngưỡng alerting.

Native histogram có thể giảm số series do bucket classic tạo ra, nhưng chỉ nên chọn sau khi xác nhận **client, scrape, PromQL, remote write/remote storage, Grafana và recording rules** cùng hỗ trợ kiểu dữ liệu đó. Cần benchmark bytes/sample và query cost thay vì chỉ đếm series.

### 7.4. Hạn chế metric phát triển theo số thực thể kinh doanh

Đôi khi một đội muốn metric riêng cho từng customer, sản phẩm, order hoặc file. Nếu số thực thể tăng theo hoạt động kinh doanh, số chuỗi cũng tăng tương ứng.

Các lựa chọn ít rủi ro hơn:

- Tạo metric tổng hợp theo **customer_tier** hoặc **region** nếu những nhóm này có số lượng hữu hạn.
- Ghi sự kiện chi tiết vào log hoặc hệ thống analytics thay vì tạo series cho từng order.
- Dùng tracing để xem latency của một giao dịch cụ thể.
- Với yêu cầu tenant-level SLO thật sự bắt buộc, thiết kế **phân tách tenant, quota, retention và truy vấn riêng** ở backend phù hợp; đừng thêm tenant_id tùy tiện vào mọi metric của một Prometheus nhỏ.

Giữ một dimension có cardinality lớn **chỉ vì một dashboard hiếm khi được mở** thường là trao đổi không tương xứng giữa giá trị và chi phí dài hạn.

## 8. Guardrails và điều kiện dừng triển khai

### 8.1. Metric relabeling chỉ là một hàng rào sau scrape

Có thể bỏ hẳn một metric không cần ingest vào TSDB:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-1:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_experimental_.*'
        action: drop
~~~

Metric relabeling có thể giảm lượng mẫu **ghi vào TSDB**, nhưng **không giải quyết chi phí tạo metrics trong ứng dụng và trả payload scrape**. Để hiệu quả nhất cần xóa/sửa instrumentation không cần thiết tại nguồn.

**Không nên sửa label request_id bằng cách labeldrop một cách mù quáng sau scrape.** Các series khác nhau có thể trở thành **cùng tên/labels** sau khi bỏ label, gây mẫu trùng hoặc quan hệ dữ liệu sai. Cách đúng là **không tạo label unbounded từ đầu**.

### 8.2. sample_limit là cầu chì, không phải biện pháp tối ưu

Một cấu hình minh họa:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 20000
    static_configs:
      - targets: ["checkout-1:8000"]
~~~

**sample_limit** đặt giới hạn số sample được chấp nhận **sau metric relabeling trên một lần scrape của một target** theo cấu hình tương ứng. Nếu vượt giới hạn, scrape bị coi là thất bại; nó **không phải cơ chế ngẫu nhiên cắt đi vài nghìn series dư để vẫn giữ bộ dữ liệu hợp lệ**. Ngưỡng 20.000 trong ví dụ không phải giá trị được khuyến nghị chung.

Trước khi áp dụng, cần đo **scrape_samples_post_metric_relabeling**, kiểm tra biến động qua deploy/traffic và phát cảnh báo khi gần giới hạn. Đặt quá thấp có thể làm **up=0** và gây mất dữ liệu của cả target.

### 8.3. Quy trình rollback phải rõ ràng

Nếu một rollout làm head series hoặc sample rate tăng vượt ngưỡng:

1. Xác định **metric family mới** và label dimension tạo tăng trưởng bằng TSDB status API/PromQL.
2. Dừng hoặc rollback code instrumentation gây sự cố, hoặc tắt metric bằng feature flag nếu đã thiết kế.
3. Nếu cần khẩn cấp, drop toàn bộ metric family có chủ đích qua metric relabeling; biết rằng nguồn vẫn phát payload và truy vấn phụ thuộc metric đó sẽ thiếu dữ liệu.
4. Kiểm tra **series_created_total**, **head_series**, sample rate và remote write backlog sau rollback.
5. Nhận biết số head series **có thể chưa giảm ngay** dù series không còn tiếp tục có sample. Đợi vòng đời head/compaction phù hợp; đừng xóa WAL hoặc TSDB để “giảm ngay” nếu chưa có quy trình khôi phục.
6. Cập nhật budget và bổ sung kiểm tra trong CI/review để tránh lặp lại.

Không được xóa dữ liệu TSDB trực tiếp như một biện pháp sửa cardinality thường ngày; điều đó có thể gây mất lịch sử và phá vỡ khả năng giám sát, trong khi nguồn tạo series vẫn còn.

## 9. Quy trình review một metric mới trước khi merge pull request

Một quy trình tốt biến **chi phí quan sát thành một phần của thiết kế tính năng**, tương tự việc xem xét API, truy vấn cơ sở dữ liệu hoặc bộ nhớ cache. Không nên đợi metric được deploy lên production rồi mới hỏi nó tạo bao nhiêu series.

~~~mermaid
flowchart TD
  N["Đề xuất metric mới"] --> U{"Có use case vận hành rõ?"}
  U -->|"Không"| REJ["Không thêm metric / dùng logs hoặc traces"]
  U -->|"Có"| SPEC["Chọn type, labels, cardinality trần"]
  SPEC --> COST["Tính series, samples/s, retention và HA"]
  COST --> B{"Trong budget?"}
  B -->|"Không"| OPT["Giảm dimensions/buckets hoặc xin tăng capacity"]
  OPT --> SPEC
  B -->|"Có"| CAN["Thử trên staging/canary"]
  CAN --> OBS{"Số đo thực tế đúng kỳ vọng?"}
  OBS -->|"Không"| FIX["Rollback và sửa thiết kế"]
  OBS -->|"Có"| ROLL["Rollout có giám sát + chủ sở hữu"]
~~~

### 9.1. Mẫu đề xuất metric trong PR

Trước khi merge, đề xuất tối thiểu nên trả lời các câu hỏi sau:

| Trường bắt buộc | Ví dụ cho checkout | Điều reviewer phải xác nhận |
|---|---|---|
| **Metric family** | checkout_request_duration_seconds | Tên và đơn vị nhất quán; không nhân đôi metric đang có |
| **Mục đích** | p95 latency theo route, code_class | Có dashboard, SLO hoặc điều tra sự cố thực sự cần |
| **Type** | Classic histogram | Có cần bucket/quantile hay Counter đã đủ? |
| **Labels** | route, code_class | Danh sách giá trị có giới hạn và không chứa PII |
| **Max target instances** | 12 hiện tại; 36 tại peak dự kiến | Có tính scale-out và HA không? |
| **Bucket schema** | 10 buckets gồm +Inf | Có phù hợp ngưỡng latency SLO không? |
| **Series estimate** | 3.456 hiện tại, 10.368 nếu 36 instances | Có vượt budget vào peak không? |
| **Scrape interval** | 15 giây | Mẫu/giây tăng bao nhiêu? |
| **Retention và remote write** | 15 ngày local, gửi remote storage | Có đánh giá bytes, duplicate traffic không? |
| **Churn** | route enum cố định, instance đổi theo rollout | Có rủi ro label thay đổi thường xuyên? |
| **Chủ sở hữu và rollback** | Checkout team, feature flag | Ai xử lý nếu head series tăng bất thường? |
| **Bằng chứng đo** | Stage/canary trước sau deploy | Có số liệu TSDB/scrape thực tế không? |

**Quan trọng:** ví dụ tính 3.456 series ở 12 instances sẽ tăng lên **10.368 series tại 36 instances** nếu mọi dimension khác không đổi. Một metric vừa đủ budget ở mức hiện tại chưa chắc an toàn ở peak. Nếu budget tính theo một shard Prometheus, phải nói rõ 36 instances dự kiến có nằm cùng shard hay được phân bổ ra nhiều scraper.

### 9.2. Phân loại quyết định review

- **ACCEPT:** use case có giá trị, labels hữu hạn, estimate dưới budget cả ở peak hợp lý, canary xác nhận chi phí trong ngưỡng.
- **REVISE:** metric có giá trị nhưng quá nhiều labels/buckets, hoặc tính toán chưa bao gồm số replica và churn.
- **REJECT:** metric chủ yếu dùng để tra chi tiết từng user/request, chỉ phục vụ một câu hỏi đã có thể trả lời bằng log/trace, hoặc có label không giới hạn mà không có giải pháp khác.
- **EXCEPTION:** có nhu cầu kinh doanh bắt buộc với cardinality cao; cần phê duyệt riêng, tăng capacity hoặc thiết kế phân tách/retention, thời hạn và cơ chế giám sát.

Một **ngoại lệ có ghi nhận** tốt hơn việc “lén” bỏ policy. Nếu cơ sở hạ tầng đã được kiểm thử và có budget nhiều triệu series, một metric 5.000 series có thể rẻ; ở một Prometheus nhỏ vài chục nghìn series, metric ấy có thể là tỷ lệ đáng kể. **Mọi ngưỡng phải gắn với hệ thống cụ thể.**

### 9.3. CI và kiểm tra định lượng

Có thể xây dựng một quy trình tự động cho metric mới:

1. Build ứng dụng và xuất một snapshot **/metrics** trong môi trường thí nghiệm với các tổ hợp labels đã biết.
2. Liệt kê metric families, tên labels và số chuỗi ứng với bộ test.
3. So sánh danh sách labels với allowlist/policy, từ chối các nhãn như **request_id**, **user_id**, **raw_url**.
4. Nhân theo dự báo **targets, routes, methods, statuses, buckets/quantiles** để có cận trên tại peak.
5. Đối chiếu với budget của service và Prometheus shard.
6. Kiểm tra metric tồn tại trong dashboard/rules hoặc có link đến use case đã được duyệt.
7. Ghi lại kết quả tính toán dưới dạng artifact của PR và đưa ra quyết định review.

Một snapshot khi khởi động ứng dụng **không phát hiện đầy đủ** những series chỉ xuất hiện khi có lỗi hiếm, một route mới hoặc data-dependent label. Cần **test theo trường hợp cực đại** và bổ sung canary production để kiểm chứng.

### 9.4. Canary đo bằng gì?

Ghi baseline trước rollout trong một khoảng thời gian có tải tương đương:

- **Số head series:** prometheus_tsdb_head_series.
- **Tốc độ tạo/loại series:** rate(prometheus_tsdb_head_series_created_total[5m]) và rate(prometheus_tsdb_head_series_removed_total[5m]).
- **Series của metric mới:** count với metric selector hoặc TSDB status API.
- **Samples mỗi scrape:** scrape_samples_post_metric_relabeling theo target.
- **Ingest samples/giây:** rate(prometheus_tsdb_head_samples_appended_total[5m]).
- **CPU, RAM và disk** của Prometheus; số liệu về head/WAL/compaction nếu có.
- **Remote write:** backlog, errors/retries, throughput của hệ thống gửi/nhận.
- **PromQL:** thời gian trả query và các dashboard/alert sử dụng metric mới.

Rollout có thể theo từng nhóm target nhỏ, quan sát ít nhất vài chu kỳ scrape và một lần deploy/scale nếu điều đó là nguồn churn quan trọng. Không kết luận đạt budget chỉ vì **count(metric)** trên một target staging bằng 10: tất cả các label combinations ở production có thể chưa xuất hiện.

### 9.5. Ràng buộc cho mỗi quyết định

Một mẫu ghi nhận ngắn có thể được lưu trong PR như sau (đây là **minh họa tài liệu review, không phải YAML cấu hình Prometheus**):

~~~yaml
metric_proposal:
  owner: checkout-team
  name: checkout_request_duration_seconds
  type: classic_histogram
  reason: "SLO latency by route and status class"
  labels:
    route: 8
    code_class: 3
  instances_current: 12
  instances_peak: 36
  bucket_series_per_labelset: 10
  additional_sum_count_series: 2
  series_current_estimate: 3456
  series_peak_estimate: 10368
  scrape_interval_seconds: 15
  service_budget_current: 12000
  rollback: "disable checkout latency instrumentation via feature flag"
  approvers:
    - service-owner
    - observability-owner
~~~

Trong ví dụ, peak estimate cao hơn budget **của toàn service** nếu các metrics khác vẫn còn. Vì vậy hồ sơ này **chưa đạt điều kiện accept cho peak**, dù current estimate có thể được xem xét. Reviewer phải đề nghị giảm dimension, phân chia scrape shard hoặc chứng minh khả năng mở rộng đã được cấp phát.

## 10. Case study: chọn phương án nào cho checkout latency?

Đội Checkout đang có **4.000 series** trong budget **12.000** tại một Prometheus. Các yêu cầu vận hành:

- Xem request rate phân theo method và status.
- Tính p95 latency theo route và status class trên toàn bộ instances.
- Có thể tăng từ 12 đến 36 instances khi cần.
- Ưu tiên không tạo thêm nhiều series ngoài giá trị mà dashboard thực sự dùng.

Ba phương án được cân nhắc:

| Phương án | Thiết kế | Ước tính ở 12 instances | Rủi ro |
|---|---|---:|---|
| **A** | Classic histogram: route × method × code_class, 10 bucket + sum/count | 10.368 series | Vượt khoảng trống 8.000 series ngay ở hiện tại |
| **B** | Classic histogram: route × code_class, 10 bucket + sum/count | 3.456 series | Ở 36 instances, metric riêng đã lên 10.368 series |
| **C** | Native histogram: route × code_class | Khoảng 288 series | Bytes/sample và hỗ trợ backend phải được đo/kiểm thử |

### 10.1. Quyết định theo ngân sách hiện tại

Phương án A không đạt budget:

~~~text
4.000 baseline + 10.368 = 14.368 series
14.368 - 12.000 = 2.368 series vượt budget
~~~

Phương án B giảm số labels, còn:

~~~text
12 instances × 8 routes × 3 code_classes = 288 labelsets
288 × 12 series/labelset = 3.456 series
4.000 + 3.456 = 7.456 series dự báo
~~~

Với interval 15 giây:

~~~text
3.456 / 15 ≈ 230,4 samples/giây
230,4 × 86.400 = 19.906.560 samples/ngày
~~~

So với A, phương án B giảm **6.912 series** và khoảng **460,8 samples/giây** trong giả định mọi series đều scrape mỗi 15 giây. Việc loại nhãn **method** trong metric latency vẫn giữ nguyên Counter request rate theo method đang có.

**Nhưng ở peak 36 instances**, phương án B lên **10.368 series** cho riêng histogram, và tổng với baseline 4.000 có thể đạt **14.368** nếu các metrics hiện có không tăng. Điều đó vẫn vượt budget. Vì vậy phải phê duyệt thêm giải pháp: tăng capacity/shard hợp lý, giảm dimension tiếp, hoặc thử nghiệm native histogram.

### 10.2. Native histogram có phải lựa chọn tốt nhất không?

Phương án C cho khoảng:

~~~text
12 × 8 × 3 = 288 logical time series
36 × 8 × 3 = 864 logical time series tại peak
~~~

Nó có thể tiết kiệm đáng kể **số time series** so với classic histogram, song không được mặc định tiết kiệm cùng tỷ lệ số byte ghi. Để chọn C, cần xác minh:

1. Client library thực sự hỗ trợ xuất native histogram.
2. Prometheus đang chạy ingest/query native histogram tương ứng.
3. Remote write và backend ngoài có nhận/lưu/query dữ liệu này.
4. Các recording rules, Grafana dashboard và alert SLO được viết đúng theo **histogram samples**.
5. Benchmark số buckets thực, bytes/sample, CPU query và độ chính xác quanh ngưỡng SLO.

Quyết định có thể là **B tạm thời + kế hoạch C** nếu môi trường hiện tại chưa hỗ trợ native histogram đầy đủ. Đừng chọn Summary quantiles chỉ để tránh nhiều bucket khi vẫn cần **p95 toàn cụm**; quantiles được tính riêng ở client không gộp đúng được theo kiểu trung bình.

### 10.3. Tác động của hai replica HA và remote write

Nếu A và B cùng scrape 12 instances:

- A có khoảng **3.456 series** của phương án B; B cũng vậy.
- Mỗi TSDB có khoảng **230,4 samples/giây** của histogram này.
- Tổng tải scrape/ingest cục bộ của hai Prometheus tăng gấp đôi về mặt công việc.
- Remote backend có thể phải nhận **hai dòng dữ liệu**; dữ liệu cuối được lưu và tính phí tùy chính sách HA dedup và sản phẩm lưu trữ.

Nếu tổ chức đặt budget ở tầng **một Prometheus** thì mỗi replica phải được đánh giá riêng. Nếu budget đặt ở tầng **remote backend**, cần tính cả độ trùng lặp và khả năng ingest/dedup thực tế.

## 11. Bài thực hành tự tính budget và đánh giá metric

**Tình huống:** dịch vụ API có 14 instances, 6 routes, 3 methods, 4 status classes. Một đội đề xuất classic histogram duration gồm **12 bucket (đã bao gồm +Inf)** và **_sum/_count**. Scrape interval dự kiến là **30 giây**. Hạn mức mới được cấp cho metric này là **8.000 series trên mỗi Prometheus**.

### 11.1. Phần bài tập

1. Tính số tổ hợp nhãn nếu histogram giữ cả route, method và status_class.
2. Tính số series của classic histogram; metric có đạt budget 8.000 không?
3. Tính samples/giây và samples/ngày ở scrape interval 30 giây theo cận trên.
4. Nếu loại **status_class** khỏi Histogram, số series mới là bao nhiêu? Có đạt budget không?
5. Nếu dùng native histogram và mọi điều kiện backend hỗ trợ, số **logical time series** cận trên khi giữ cả ba labels là bao nhiêu?
6. Nếu thêm **request_id** với khoảng 250.000 giá trị khác nhau mỗi ngày, có thể dự đoán series tăng đến đâu, và phương án thay thế là gì?
7. Giả sử hệ thống có hai Prometheus HA scrape cùng tập target. Mỗi máy phải cấp bao nhiêu series cho phương án đã chọn? Có nên cộng cả hai để so với budget 8.000 của **một máy**?

### 11.2. Đáp án và diễn giải

**Câu 1:**

~~~text
14 × 6 × 3 × 4 = 1.008 label combinations
~~~

**Câu 2:** Có 12 bucket và 2 chuỗi sum/count:

~~~text
1.008 × (12 + 2) = 14.112 series
~~~

Vượt budget **8.000** tới **6.112 series**. Reviewer phải yêu cầu sửa thiết kế hoặc có ngoại lệ/capacity đã phê duyệt.

**Câu 3:** Theo giả định 14.112 series scrape mỗi 30 giây:

~~~text
14.112 / 30 = 470,4 samples/giây
470,4 × 86.400 = 40.642.560 samples/ngày
~~~

Đây là tải riêng của histogram mới, chưa bao gồm các metric khác hoặc recording rules. Kết quả thực thấp hơn nếu không phải mọi tổ hợp labels đều hiện diện.

**Câu 4:** Bỏ dimension **status_class** (4 giá trị):

~~~text
14 × 6 × 3 = 252 label combinations
252 × 14 = 3.528 series
3.528 / 30 = 117,6 samples/giây
~~~

Phương án này đạt budget 8.000 theo cận trên hiện tại, nhưng phải xác nhận có còn tính được SLO theo status_class hay không. Có thể giữ status_class trên Counter requests riêng, hoặc chọn nhãn khác phục vụ chính xác câu hỏi vận hành.

**Câu 5:** Với native histogram, nếu mỗi bộ nhãn gắn một series:

~~~text
14 × 6 × 3 × 4 = 1.008 logical time series
~~~

Không kết luận dung lượng disk native bằng 1.008/14.112 của classic, vì histogram sample có nhiều thông tin bên trong.

**Câu 6:** **request_id** gần như là nhãn duy nhất cho từng request và liên tục tạo series mới. Số 250.000 giá trị/ngày chưa bao gồm tích với các dimensions khác; thêm vào histogram với nhiều bucket có thể tạo footprint rất lớn. **Không thêm request_id vào metrics labels**. Dùng traces/logs để tìm request cụ thể; metrics giữ dữ liệu tổng hợp.

**Câu 7:** Với phương án histogram đã cắt status_class, mỗi replica Prometheus scrape cùng target sẽ có **3.528 series** trong giả định. Hai replica tổng có thể tạo 7.056 series cục bộ, nhưng mỗi máy vẫn chỉ cần budget cho 3.528 series của metric đó. Đường remote write có thể nhận hai dòng dữ liệu nên cần xem xét budget riêng ở backend ngoài.

### 11.3. Bài thực hành quan sát trên Prometheus

Nếu có một Prometheus lab hoặc staging:

1. Đo baseline **prometheus_tsdb_head_series** và số sample sau metric relabeling theo job.
2. Instrument một Counter với nhãn hữu hạn cho API, rồi xác nhận metric có trong endpoint **/metrics**.
3. Thêm histogram với cấu hình bucket đã chọn, phát sinh đủ loại requests trong môi trường lab để tạo các label combinations.
4. Sử dụng **/api/v1/status/tsdb** hoặc **count by (__name__)** để thấy chuỗi **_bucket**, **_sum**, **_count**.
5. Ghi số series thực tế và so sánh với cận trên đã tính; giải thích vì sao có thể thấp hơn.
6. Thử một vòng scale-out hoặc thay đổi nhãn pod và quan sát **rate(prometheus_tsdb_head_series_created_total[5m])**.
7. Thử rollout giới hạn ở một số targets và đo CPU/RAM/disk, ingest rate và query trước/sau.
8. Nếu dự đoán chi phí vượt ngân sách, rollback instrumentation và xác nhận số mẫu ingest giảm; **không xóa TSDB/WAL thủ công**.

### 11.4. Tiêu chí hoàn thành

Bạn được coi là nắm bài khi giải thích và tính được:

- Một **labelset = một time series**; tách số series khỏi số samples.
- Classic Histogram tạo **B+2 series cho mỗi bộ label** nếu B là số bucket kể cả +Inf; native histogram không có cùng kiểu nhân chuỗi theo buckets.
- Scrape interval làm thay đổi **samples/giây** chứ không trực tiếp chia số series.
- **Head series** và **churn** không đồng nhất với kết quả **count()** tức thời.
- Hai replica HA cần **budget cục bộ riêng**, còn storage ngoài cần tính đến HA dedup.
- Một metric mới chỉ nên được chấp nhận khi **use case, labels, peak forecast, budget, canary và rollback** đều rõ.

## 12. Checklist ngắn cho reviewer

Trước khi duyệt metric, tự kiểm tra:

- [ ] Metric trả lời câu hỏi vận hành cụ thể, không trùng dữ liệu đã có.
- [ ] Tên, đơn vị, type và nhãn đã được mô tả.
- [ ] Không có user_id, request_id, raw URL, email hoặc chuỗi lỗi tự do trong labels.
- [ ] Đã tính cận trên theo tất cả label dimensions và số instances tại peak.
- [ ] Đã tính đúng số chuỗi của classic histogram/summary nếu sử dụng.
- [ ] Đã tính samples/giây theo scrape interval, retention, và số replica HA.
- [ ] Đã xét churn khi deploy/autoscale và series do recording rules tạo.
- [ ] Series hiện tại cộng thêm metric mới vẫn trong budget theo đúng phạm vi TSDB.
- [ ] Có bằng chứng thử nghiệm/canary và ngưỡng rollback.
- [ ] Dashboard, PromQL và alerting rules dùng được dữ liệu mới đúng mục đích.
- [ ] Owner đồng ý duy trì metric, cập nhật budget khi số target/labels tăng.

Nếu thiếu các thông tin trên, PR nên được yêu cầu bổ sung thay vì mặc định metric là “chỉ thêm vài dòng instrumentation”.

## Ghi nhớ

1. **Mỗi tổ hợp tên metric + labels là một time series**; số lượng series tăng theo tích các dimensions, còn số samples tăng theo tần suất scrape.
2. **Đặt budget trước khi thêm metric**: tính mức hiện tại, peak, headroom, churn và tài nguyên TSDB/remote storage, không chỉ đo snapshot staging.
3. **Classic histogram nhân số series theo buckets**; native histogram giảm số chuỗi cho buckets nhưng vẫn cần đo bytes/sample và kiểm tra khả năng tương thích.
4. **Scrape interval và retention ảnh hưởng chi phí theo thời gian** nhưng không sửa lỗi labels không giới hạn. Giảm cardinality tại instrumentation thường hiệu quả nhất.
5. **Sử dụng TSDB status API, PromQL và scrape metrics** để kiểm tra dự báo; nhớ rằng head series, instant vector và churn đo các khái niệm khác nhau.
6. **sample_limit và metric relabeling là guardrails**, không thay thế thiết kế metric tốt. Khi vượt giới hạn sample_limit, cả lần scrape bị coi thất bại.
7. **Metric phải có owner, use case, mức chi phí dự kiến, canary và đường rollback**. Đó là hợp đồng vận hành lâu dài của hệ thống giám sát.

## Tài liệu tham khảo

- [Prometheus – Instrumentation: Do not overuse labels](https://prometheus.io/docs/practices/instrumentation/): hướng dẫn tránh labels không cần thiết và rủi ro cardinality.
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế names, labels, units và các labels không giới hạn.
- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, dung lượng tham khảo theo sample, WAL, retention, headroom.
- [Prometheus – HTTP API, TSDB status](https://prometheus.io/docs/prometheus/latest/querying/api/): headStats và thống kê series/labels theo tên.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape_interval, metric_relabel_configs, sample_limit và các giới hạn scrape.
- [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): các metric do Prometheus tạo sau mỗi scrape.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): trade-off giữa histogram/summary, phép tổng hợp quantile và buckets.
- [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): throughput và backlog khi gửi samples đến lưu trữ ngoài.
