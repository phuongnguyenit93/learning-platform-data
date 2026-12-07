# Cardinality trong TSM và rủi ro dùng giá trị biến động làm tag

> **Chương:** Thiết kế schema  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Ngữ cảnh:** Học cách tổ chức và truy vấn chuỗi thời gian InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn tương ứng. Bài này tập trung vào **series cardinality trên engine TSM của InfluxDB OSS 1.x/2.x**, tác hại của tag biến động, cách đo và khắc phục qua Telegraf, retention, dashboard và cảnh báo.

## 1. Một lỗi schema có thể biến 100 request/giây thành hàng triệu series

Ứng dụng Orders phát metric latency cho 100 HTTP request mỗi giây. Ban đầu, người viết đặt các tags **service=orders**, **env=prod**, **route=/orders/{id}**, còn thời gian đáp ứng được lưu dưới field **latency_ms**. Có thể có hàng triệu point nhưng chỉ một số tổ hợp tags hữu hạn.

Sau một lần triển khai, lập trình viên thêm **request_id** làm tag để dễ tìm từng request. Vì mỗi request có ID riêng, hệ thống bắt đầu tạo gần **100 series keys mới mỗi giây**, tương đương **8.640.000 keys mới trong 24 giờ** nếu traffic đều và mọi ID là duy nhất. Lượng point/giây không đổi, nhưng số khóa index tăng liên tục.

Đó là hiện tượng **high series cardinality**. Trên TSM, nó có thể tăng chi phí lập chỉ mục, RAM/page cache, I/O, thời gian viết và truy vấn. Lỗi không nằm ở việc InfluxDB “không lưu được nhiều mẫu”; vấn đề là một thuộc tính thay đổi theo mỗi sự kiện đã bị nâng thành **thành phần nhận dạng series**.

Sau bài này, người học có thể:

1. Phân biệt **point count**, **tag-value cardinality** và **series-key cardinality**.
2. Ước lượng số tổ hợp tags và **tốc độ tạo series mới**, kể cả khi các tags có quan hệ phụ thuộc.
3. Phân biệt **TSM data engine** với **index inmem/TSI** và giải thích tác động của cardinality lên tài nguyên.
4. Chọn tags và fields theo ý nghĩa nghiệp vụ, nhu cầu lọc/nhóm, độ ổn định và chi phí.
5. Phát hiện anti-pattern như request ID, URL đầy đủ, timestamp, pod UID hoặc log message ở vị trí tag.
6. Đo cardinality bằng **InfluxQL trên 1.x**, **Flux trên OSS 2.x**, và hiểu khác biệt với **InfluxDB 3 Core**.
7. Xây dựng quy trình sửa schema, kiểm tra pipeline Telegraf, retention, dashboard và cảnh báo mà vẫn bảo toàn ý nghĩa dữ liệu.

## 2. Tags, fields, timestamp và danh tính series

### 2.1. Đọc một point

~~~text
http_requests,env=prod,route=/orders/{id},service=orders latency_ms=15.3,success=true 1735689600000000000
~~~

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Measurement (v1/v2) | **http_requests** | Nhóm metrics cùng ý nghĩa |
| Tag keys | **env**, **route**, **service** | Tên thuộc tính phân loại, có thể lọc và nhóm |
| Tag values | **prod**, **/orders/{id}**, **orders** | Giá trị chuỗi đi cùng tag keys |
| Fields | **latency_ms=15.3**, **success=true** | Các giá trị đo, float/boolean và các kiểu field khác |
| Timestamp | **1735689600000000000** | 2025-01-01T00:00:00Z, nanosecond từ Unix epoch |

Trong InfluxDB OSS 1.x/2.x dùng TSM, **measurement + toàn bộ tag set** là phần định danh được index để truy tìm chuỗi. Tag set là tập cặp key=value, chẳng hạn **{env=prod, route=/orders/{id}, service=orders}**. Field values không tham gia tổ hợp tag set; đổi latency từ 15.3 sang 24.7 không tạo tag set mới.

**Tag value là chuỗi**, kể cả khi trông như số hoặc boolean; một giá trị nhiệt độ cần làm AVG/MAX phải là field số, không phải tag. Timestamp là thời điểm quan sát của point, không phải tag; nếu gắn một timestamp string vào tag **received_at**, mỗi mẫu có thể thành một series mới.

### 2.2. Series key, point identity và sự khác nhau của tài liệu

Các tài liệu quản trị **high cardinality của OSS 2.x** mô tả **series key** là tổ hợp measurement + tags. Với cách nhìn này:

~~~text
cpu,host=web-1,region=asia usage_idle=91.1 1735689600000000000
cpu,host=web-1,region=asia usage_idle=89.3 1735689660000000000
cpu,host=web-2,region=asia usage_idle=84.5 1735689600000000000
~~~

Có **3 points** nhưng chỉ **2 tổ hợp measurement + tag set**. Hai điểm đầu thuộc một tag set, chỉ khác timestamp và field value.

**Điểm trùng** trong TSM được xác định bằng **measurement + tag set + timestamp**. Nếu hai phép đo từ hai thiết bị cùng measurement/time nhưng vô tình thiếu tag định danh thiết bị, chúng có thể trùng point và fields bị hợp nhất/ghi đè theo quy tắc TSM.

**Lưu ý thuật ngữ:** một số trang glossary InfluxDB 1.x mô tả logical series bằng **measurement + tag set + field key**, còn trang khắc phục cardinality của OSS 2.x dùng **measurement + tag set** để mô tả series key. Khi so các metric hoặc lệnh thuộc phiên bản khác nhau, hãy nêu rõ đang đếm **khóa tags, logical field series, hay kết quả công cụ của server**. Trong bài này, ký hiệu **C_tagset** đếm các tổ hợp **measurement + tag set** và là đại lượng bị tăng trực tiếp bởi tag biến động.

### 2.3. Một thiết bị có thể góp nhiều series

Một cảm biến **s-17** ở plant-a có tag set **device=s-17,site=plant-a**. Nếu thiết bị được chuyển sang plant-b và **site** cũng là tag, giờ có hai tag sets lịch sử dù vẫn là một cảm biến vật lý. Nếu tag **firmware_version** lần lượt nhận 5 giá trị trong thời gian lưu dữ liệu, cũng có thể có thêm nhiều tổ hợp. **Đếm series không đồng nghĩa đếm thiết bị**.

## 3. Phép tính cardinality: đếm tổ hợp thực sự

### 3.1. Ba con số dễ bị nhầm

- **Point count:** tổng mẫu theo thời gian. Một sensor đo mỗi 10 giây tạo **8.640 points/ngày**.
- **Tag-value cardinality:** số giá trị phân biệt của một tag key; ví dụ tag **site** có 12 giá trị.
- **C_tagset:** số tổ hợp measurement + tất cả cặp tag key/value đã xuất hiện trong phạm vi dữ liệu cần xét.

Với một measurement có ba tags A, B, C, cận trên lý thuyết khi mọi giá trị kết hợp độc lập là:

~~~text
C_tagset <= |values(A)| × |values(B)| × |values(C)|
~~~

Với nhiều measurements, cộng số tổ hợp của từng measurement; không mặc định mọi measurement có cùng tags. Công thức trên là **cận trên**, không phải con số chắc chắn: sự phụ thuộc giữa tags có thể khiến số tổ hợp thực tế nhỏ hơn nhiều.

### 3.2. Trường hợp cảm biến với tags ổn định

Giả định **12 site × 40 sensor/site = 480 sensor**. Mỗi sensor gửi **1 point mỗi 10 giây** vào measurement **environment**, tags ổn định là **site** và **device**, mỗi device thuộc đúng một site:

~~~text
Số tổ hợp (site,device): 12 × 40 = 480
Số point/sensor/ngày: 86.400 / 10 = 8.640
Tổng point/ngày: 480 × 8.640 = 4.147.200
C_tagset: 480 (không đổi nếu tags không đổi)
~~~

Có **4,1 triệu points/ngày** nhưng chỉ **480 tag sets**. Đây là dạng chuỗi thời gian quen thuộc: nhiều giá trị nối tiếp theo thời gian trên ít danh tính ổn định.

### 3.3. Thêm reading_id duy nhất vào mỗi point

~~~text
# Trước khi có ID biến động:
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a temperature_c=26.7 1735689610000000000

# Sau khi gắn reading_id:
environment,device=s-17,reading_id=r-001,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,reading_id=r-002,site=plant-a temperature_c=26.7 1735689610000000000
~~~

Nếu **reading_id** mới ở **mọi point** và không lặp trong toàn hệ thống:

~~~text
Số tag sets phát sinh/ngày ≈ 4.147.200
Tăng so với 480 tag sets = 8.640 lần
Trong 7 ngày: 29.030.400 tag sets đã phát sinh
~~~

Con số bảy ngày là phép tính lý tưởng về **tổ hợp từng xuất hiện**, không phải cam kết số series hiện diện đồng thời trong index: tuổi dữ liệu, shard, retention, metadata và compaction có hành vi theo engine. Nó cũng không thể đổi trực tiếp ra GB mà chưa biết cấu hình thực tế.

### 3.4. Tags phụ thuộc nhau

Giả sử có **5 regions, 100 device IDs toàn cục**, mỗi device chỉ thuộc đúng một region. **5 × 100 = 500** chỉ là số tổ hợp khả dĩ nếu mọi device xuất hiện ở tất cả regions; số tag sets đang có chỉ là **100**. Nếu các device di chuyển qua regions trong kỳ retention, cardinality lịch sử có thể tăng.

Mô hình dự báo nên xem đồng thời **số tổ hợp thực**, **số giá trị mới mỗi ngày**, **churn theo lần redeploy**, **số measurements** và **thời gian lưu**. Chỉ nhìn số tag values ở một ảnh chụp hiện tại có thể che giấu sự thay đổi danh tính rất nhanh.

## 4. Vì sao TSM và TSI phải được phân biệt?

### 4.1. TSM lưu point, series index giúp tìm theo tag

**TSM (Time-Structured Merge Tree)** là engine lưu trữ dữ liệu chuỗi thời gian trong InfluxDB OSS 1.x/2.x. Việc nén và lưu các points theo thời gian là một chi phí; việc quản lý danh mục measurement, tags, series keys để tìm và ghi dữ liệu là một chi phí **khác**.

InfluxDB 1.x có kiểu index **inmem** (index tra cứu chủ yếu nằm trong RAM) và **TSI / tsi1** (Time Series Index lưu phần lớn cấu trúc index trên đĩa, sử dụng memory mapping/page cache). TSI được xây dựng để vận hành với nhiều series hơn khi index hoàn toàn trong RAM bị giới hạn.

TSI vẫn có LogFile/index nóng, SeriesFile, IndexFile, WAL, hoạt động hợp nhất/compaction và bộ nhớ cho truy vấn. **Dùng TSI không làm hàng triệu series mới mỗi giờ trở nên miễn phí**; chỉ thay đổi hình dạng giới hạn tài nguyên.

### 4.2. Đường đi của một tag set mới

~~~mermaid
flowchart LR
    A["Point + measurement + tags"] --> B{"Series key đã tồn tại?"}
    B -->|Có| C["Tái sử dụng ID/entry index"]
    B -->|Chưa| D["Ghi nhận series mới trong index"]
    C --> E["Ghi dữ liệu TSM"]
    D --> E
    D --> F["Tăng metadata, index I/O và compaction"]
    E --> G["Query theo tags và time"]
~~~

Mỗi tag set mới cần metadata và đường tra cứu tương ứng. Khi lưu giữ nhiều tổ hợp khác nhau, các thao tác lập chỉ mục, truy vấn và cache có thể đắt hơn nhiều so với việc ghi tiếp points lên các series cũ.

**Biểu hiện có thể gặp** là RAM hoặc page cache tăng, CPU/index I/O cao, write throughput giảm, truy vấn lọc tags hoặc liệt kê series lâu hơn, độ trễ p95/p99 tăng; kiểu inmem thậm chí có nguy cơ hết RAM/OOM trên hạ tầng thiếu tài nguyên. Không có một ngưỡng “X series chắc chắn OOM” dùng chung cho mọi phiên bản hoặc server. Phải kiểm thử workload thật.

### 4.3. High point count không giống high cardinality

Một sensor ghi 1.000.000 points với tags không đổi có thể nặng về **dung lượng và thời gian quét** nhưng chỉ tạo một tổ hợp tag set. Ngược lại, 1.000.000 points mà mỗi point có tag request ID riêng có thể gây áp lực index lớn dù tổng dung lượng dữ liệu gốc gần bằng nhau.

Hai câu hỏi kiểm soát tài nguyên khác nhau:

1. **Có bao nhiêu points/giây và bao nhiêu byte/point?** → năng lực ingest, lưu trữ, compaction TSM.
2. **Có bao nhiêu tag sets mới/giây, bao nhiêu series phải truy vấn?** → index và độ phức tạp truy vấn.

## 5. Những tag biến động nên tránh trên TSM

| Tag rủi ro | Lý do gây vấn đề | Phương án thường tốt hơn |
| --- | --- | --- |
| **request_id**, **trace_id**, **span_id** | Hầu như một giá trị mới mỗi sự kiện | Field string hoặc logs/traces |
| **event_uuid**, **reading_id**, **message_id** | ID mới theo mỗi point | Field nếu cần kèm ID; data store sự kiện khi cần tra cứu nhanh |
| **timestamp_string**, **ingest_at** | Mỗi lần ghi tạo giá trị khác | Timestamp chuẩn của point, hoặc field chẩn đoán |
| **path=/orders/98431** | URL chứa ID động | **route=/orders/{id}** |
| **raw_log**, **stacktrace**, **error_message** | Chuỗi tự do kèm ID/địa chỉ/time | Log store; tag **error_class** ít giá trị |
| **session_id**, **user_id** quy mô lớn | Số người/phiên tăng theo thời gian | Field hoặc hệ thống analytics khác; kiểm tra PII |
| **pod_uid**, **container_id** | Thay ID mỗi lần scale/redeploy | Tag **service/workload/namespace** ở lớp aggregate |
| **build_hash**, **commit_sha** | Tăng theo mỗi lần phát hành | Field; tag release channel hoặc version nếu cần so sánh |
| **temperature_c**, **latency_ms**, **bytes** | Giá trị đo thay liên tục | Field số để AVG/MAX/SUM/rate |

**Không phải mọi ID đều xấu:** **device_id** ổn định của 500 cảm biến là tag hợp lý nếu dashboard cần biểu đồ từng thiết bị. **Status class** chỉ có vài nhóm (2xx, 4xx, 5xx) cũng phù hợp. Giá trị tag phải được xem theo **tốc độ sinh mới**, **tổng số giá trị**, **tổ hợp với tag khác**, **nhu cầu truy vấn** và **quy mô máy chủ**.

### 5.1. Bad vs good: API latency

~~~text
# Rủi ro TSM: mỗi request mang đường dẫn và ID riêng
http_requests,path=/orders/83921,request_id=ab62,service=orders latency_ms=15.3
http_requests,path=/orders/83922,request_id=de91,service=orders latency_ms=245.1

# Hợp lý cho dashboard latency theo service và route
http_requests,env=prod,method=GET,route=/orders/{id},service=orders,status_class=2xx latency_ms=15.3,request_id="ab62"
http_requests,env=prod,method=GET,route=/orders/{id},service=orders,status_class=5xx latency_ms=245.1,request_id="de91"
~~~

Lúc này **service**, **route template**, **method**, **status_class** được lặp lại trên nhiều requests; **request_id** nằm ở field. Field string không có index tra cứu theo giá trị giống tag: nếu cần tìm từng request nhanh theo ID, lưu sự kiện chi tiết trong hệ thống **tracing/log search** phù hợp hơn.

### 5.2. Bad vs good: pod thay thế thường xuyên

~~~text
# Tạo series theo từng UID, hữu ích trong debug ngắn hạn nhưng dễ churn:
cpu,cluster=cluster-a,namespace=payments,pod_uid=p-92e61 usage_pct=73.0

# Metric aggregate theo workload:
cpu,cluster=cluster-a,namespace=payments,workload=checkout usage_pct=73.0
~~~

Dòng thứ hai chỉ có ý nghĩa **nếu usage_pct đã được tính/tổng hợp đúng ở cấp workload**. Nếu 20 pods gửi point cùng timestamp, bỏ pod UID rồi ghi 20 points cùng measurement/tag set có thể làm các point trùng danh tính, **không tự động thành trung bình hoặc tổng CPU**. Phải aggregate có chủ đích hoặc giữ tag phân biệt nguồn tại raw.

### 5.3. Một nhãn phiên bản cũng có thể làm tăng series

Tag **firmware_version** không có hàng triệu giá trị mỗi giờ, nhưng 500 sensor trải qua 10 bản trong kỳ lưu dữ liệu có thể tạo thêm nhiều tổ hợp. Quyết định lưu firmware thành tag hay field dựa vào nhu cầu so sánh giữa phiên bản và độ dài retention; với dashboard chỉ cần biết phiên bản hiện tại, registry thiết bị có thể tốt hơn.

## 6. Thiết kế tags theo nhu cầu nghiệp vụ

### 6.1. Bộ câu hỏi trước khi thêm tag

1. Thuộc tính này mô tả **nguồn/ngữ cảnh ổn định** hay là **giá trị đo**?
2. Dashboard, Flux/InfluxQL query hoặc alert có thường **filter/group** theo nó không?
3. Hiện có bao nhiêu giá trị và **mỗi ngày tạo bao nhiêu giá trị mới**?
4. Nó có phụ thuộc vào tag khác không? Ví dụ mỗi device chỉ thuộc một site.
5. Nếu bỏ tag này, có làm các sensor, pods hoặc nguồn khác **trùng point** khi timestamp bằng nhau không?
6. Có nguy cơ chứa thông tin cá nhân, token, URL nhạy cảm hay dữ liệu không đáng tin không?
7. Tác động của một giá trị tag thay đổi lên **biến dashboard và nhãn cảnh báo** là gì?

Trong TSM, tags được index nên lọc bằng tag thường nhanh hơn lọc field value; bù lại tag tăng cardinality. Vì vậy đừng cực đoan chuyển **mọi ID sang field**: ID ổn định mà truy vấn thường xuyên (device, service, tenant trong phạm vi được kiểm soát) có thể rất nên là tag. **Tenant tag không thay thế cơ chế phân quyền** của bucket/database/app.

### 6.2. Thiết kế hợp lý cho sensor và API

| Thuộc tính | Lựa chọn trên TSM | Giải thích |
| --- | --- | --- |
| **site**, **region**, **env** | Tag | Ít giá trị, lọc/nhóm thường xuyên |
| **device_id** ổn định | Tag nếu cần đường riêng | Định danh phép đo thiết yếu |
| **service**, **method**, **route_template** | Tag | Giúp thống kê SLO và dashboard |
| **status_class=5xx** | Tag | Ít nhóm, dễ cảnh báo |
| **temperature_c**, **latency_ms** | Field số | Cần AVG/MAX/percentile |
| **request_id**, **message_uuid** | Field hoặc trace/log store | ID một lần, không nên index theo mỗi sự kiện |
| **firmware_version** | Tag hoặc field theo mục tiêu | Giá trị có thể tích lũy khi nâng cấp |
| **received_at** | Field/metadata ingest | Không thay timestamp đo, tránh tag timestamp |

Đặt schema có tính nhất quán: **service** khác **Service**; **s-17** khác **S-17**. Normalize tag values tại nguồn nếu nghiệp vụ cho phép. Tránh tag key động kiểu **error_404=true**, **error_500=true**; nên dùng key **status_class** với các giá trị hữu hạn. Không sinh measurement riêng theo từng host/device.

## 7. Telegraf: chặn cardinality ngay tại cửa thu thập

### 7.1. Hợp đồng dữ liệu từ gateway

Giả định cảm biến IoT phát line protocol qua MQTT. Payload tốt:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
environment,device=s-17,site=plant-a temperature_c=26.7,humidity_pct=64.0
~~~

Payload kém:

~~~text
environment,device=s-17,reading_id=3ba61,site=plant-a temperature_c=26.4
environment,device=s-17,reading_id=8f392,site=plant-a temperature_c=26.7
~~~

Nếu **reading_id** chỉ dùng để truy vết message, hãy sửa serializer tại gateway để nó thành **field string** hoặc chuyển sang hệ thống sự kiện, trong khi tags **device + site** vẫn phân biệt đúng nguồn. Nếu ID đọc là thông tin bắt buộc phải truy vấn từng message với độ trễ thấp, xem xét kho event/log được index theo ID.

### 7.2. Cấu hình minh họa MQTT → Telegraf → InfluxDB OSS 2.x

Giả định broker **127.0.0.1:1883**, InfluxDB OSS 2.x **127.0.0.1:8086**, organization **plant-ops**, bucket **env_raw** đã tạo, token có quyền ghi.

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  omit_hostname = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  qos = 1
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

**omit_hostname = true** giúp tránh Telegraf tự chèn **host** tag từ agent vào mọi metric trong ví dụ; sản xuất có thể muốn giữ host, nhưng phải tính nó vào cardinality. **data_format = "influx"** yêu cầu payload là line protocol, không tự suy ra **device/site** từ MQTT topic. Nếu muốn lấy metadata từ topic, cần parser/processor có ánh xạ tường minh hoặc gateway đính sẵn vào payload.

Phát thử khi broker không yêu cầu xác thực:

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-2/environment \
  -m 'environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

Ví dụ bỏ timestamp để hệ thống gán thời gian khi nhận; production nên mang **event timestamp** chuẩn nếu các mẫu có thể được chuyển tiếp trễ. **Không thêm timestamp dưới dạng tag** chỉ để biết thời điểm nhận.

Đối với InfluxDB 3 Core, dùng phiên bản Telegraf có **outputs.influxdb_v3** và cấu hình **database** native, hoặc endpoint v2 compatibility được hỗ trợ. Không dùng nguyên cấu hình OSS 2.x như thể InfluxDB 3 Core có organization/bucket native.

## 8. Đo cardinality trên hệ thống thực

### 8.1. InfluxDB OSS 1.x — InfluxQL

Chọn database và retention policy đúng phạm vi trước khi xem kết quả. InfluxQL hỗ trợ:

~~~sql
-- Ước lượng số series trên database hiện tại:
SHOW SERIES CARDINALITY;

-- Đếm chính xác; có thể tốn tài nguyên trên database lớn:
SHOW SERIES EXACT CARDINALITY;

-- Tìm tags trong measurement nghi vấn:
SHOW TAG KEYS FROM "http_requests";
SHOW TAG VALUES FROM "http_requests" WITH KEY = "route";
SHOW TAG VALUES FROM "http_requests" WITH KEY = "request_id";
~~~

Cần hiểu **SHOW SERIES CARDINALITY** nhìn phạm vi dữ liệu/index theo semantics của lệnh, không nhất thiết bằng số series có point trong **1 giờ gần nhất**. **SHOW SERIES EXACT CARDINALITY** có thể chậm với lượng series rất lớn. Đếm field keys không thay thế đo cardinality của tag sets.

### 8.2. InfluxDB OSS 2.x — Flux

Trên OSS 2.x với bucket **env_raw**, hàm chuyên dụng:

~~~flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "env_raw",
  start: -24h,
  predicate: (r) => r._measurement == "environment",
)
~~~

**influxdb.cardinality()** trả số series khớp **time range và predicate**. Nó không phải chỉ số “series mới tạo trong 24 giờ”; một series cũ vẫn phát point mới cũng được đếm. Khi cần khoảng lịch sử dài hơn, chọn start/stop tương ứng; nhiều dữ liệu có thể làm truy vấn chậm.

Tìm một tag key có quá nhiều giá trị bằng hàm schema:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
  bucket: "env_raw",
  measurement: "environment",
  tag: "reading_id",
  start: -24h,
)
  |> count(column: "_value")
~~~

Nếu **reading_id** không có trong schema, thay bằng tag nghi vấn khác. Để liệt kê tag keys trước:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
  bucket: "env_raw",
  measurement: "environment",
  start: -24h,
)
~~~

**Đếm distinct của một tag** không bằng đếm toàn bộ tổ hợp tag sets. Hãy ghi lại rõ **bucket, measurement, start, predicate** để so cùng phạm vi giữa các ngày. Schema queries lấy số giá trị phân biệt có thể tốn tài nguyên khi số lượng rất lớn.

### 8.3. Đọc đúng độ dốc tăng trưởng

Giả sử hôm nay C_tagset = 200.000. Nếu hôm qua là 199.000, diễn biến khác hẳn lúc hôm qua chỉ 500. Cần xem:

- **Tốc độ tag values mới/giờ hoặc ngày**, nhất là request_id, pod_uid, full URL.
- **Cardinality theo cửa sổ cố định** (24 giờ, 7 ngày) và số series trong index theo công cụ hệ thống.
- **Write/query latency p95/p99, memory RSS, CPU, index/disk I/O**, cùng traffic nền.
- **Tốc độ point/giây**, vì một triệu series tĩnh và một triệu series liên tục xuất hiện mới có đặc tính chi phí khác nhau.

Dùng đúng công cụ theo sản phẩm. Không suy ra số liệu TSM từ một truy vấn **COUNT(DISTINCT device)** trên InfluxDB 3 Core.

## 9. Cách xử lý cardinality đã bùng nổ

### 9.1. Điều tra có thứ tự

1. **Xác định chính xác phiên bản** InfluxDB và kiểu index (nếu 1.x có inmem/TSI).
2. **Chọn phạm vi dữ liệu**: database/retention policy/bucket, measurement và khoảng thời gian.
3. **Đo baseline**: số series, tốc độ ghi, bộ nhớ, CPU, query latency, lỗi ingest.
4. **Liệt kê tag keys và cardinality từng tag** trên measurements tăng mạnh.
5. **Đối chiếu raw line protocol và cấu hình exporter/Telegraf** để biết tag nào được chèn ở bước nào.
6. **So các phiên bản ứng dụng** khi cardinality tăng đột biến, tìm ID/hash/path/label mới.
7. **Sửa serializer hoặc processor tại nguồn** để ngăn tiếp tục tạo series thừa; chỉ sau đó mới lên kế hoạch xử lý lịch sử.

### 9.2. Khi bỏ tag làm dữ liệu sai

Không được cắt bỏ mọi tag nhiều giá trị một cách cơ học. Nếu 20 pods cùng gửi metric CPU tại timestamp giống nhau, việc bỏ tag **pod** khỏi tất cả point nhưng tiếp tục ghi 20 point cùng measurement/tags/time có thể khiến các điểm **trùng danh tính và bị ghi đè/hợp nhất** trên TSM, chứ không tự thành tổng CPU.

Giải pháp đúng tùy câu hỏi nghiệp vụ: giữ raw theo pod trong bucket ngắn hạn để chẩn đoán; **tính aggregate có chủ ý theo service/workload** cho bucket hoặc measurement dài hạn. Với sensor, giữ **device_id ổn định** để còn phân biệt hai thiết bị đo cùng thời điểm.

### 9.3. Retention và dọn index

Retention giúp giới hạn tuổi dữ liệu, nhưng một nguồn tiếp tục tạo **request_id duy nhất mỗi point** vẫn có thể tạo nhiều series trong mọi cửa sổ retention. Xóa point hoặc để dữ liệu hết hạn **không có nghĩa mọi metadata/index của series được giải phóng lập tức**. Tùy TSM, index, shard và phiên bản, có thể cần thời gian compaction hoặc quy trình bảo trì được tài liệu hóa.

Đừng chạy lệnh xóa toàn bộ bucket, sửa tay thư mục shard hoặc rebuild index theo ví dụ chung mà chưa xác nhận đúng sản phẩm, backup, quyền và kế hoạch phục hồi. Bước cần thiết đầu tiên là **dừng sinh tag sets mới ngoài ý muốn**; bảo trì dữ liệu/index là công việc riêng theo phiên bản.

### 9.4. Thước đo xác nhận sau sửa

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Tag values mới/ngày của thuộc tính lỗi | Giảm đáng kể |
| Cardinality theo cửa sổ gần đây | Không còn tỷ lệ thuận với số request/point |
| Độ chính xác schema | Vẫn phân biệt đúng từng sensor, pod hoặc service cần thiết |
| Write/query latency và RAM/index I/O | Ổn định hoặc cải thiện dưới traffic tương đương |
| Dashboard và cảnh báo | Không mất đường series cần thiết; alert grouping không đổi bất ngờ |
| Data retention và nguồn dữ liệu cũ | Có kế hoạch cutover/backfill rõ ràng |

## 10. Truy vấn, downsampling và cảnh báo khi tags quá chi tiết

### 10.1. Aggregation cũng cần nhóm đúng

Ví dụ truy vấn Flux OSS 2.x nhiệt độ trung bình theo site và device:

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c"
  )
  |> group(columns: ["_measurement", "_field", "site", "device"])
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Nếu raw lỡ có **reading_id**, việc **group(columns: ...)** không đưa reading_id vào group key sẽ giúp aggregate đúng theo device. Nhưng query này **không xóa series keys đã được index trong bucket raw**. Muốn tạo rollup giữ lâu hơn cần thiết kế task/job ghi sang bucket/measurement phù hợp, lưu ý timestamp cửa sổ, retention và mẫu đến muộn.

### 10.2. Alert labels cần ổn định

Nếu hệ thống cảnh báo nhóm theo **service,route**, trạng thái cảnh báo dễ theo dõi. Nếu nhóm theo **request_id** mới mỗi lần, rule có thể tạo nhiều nhóm và gửi thông báo dồn dập. Nếu **device=s-17** đột nhiên thành **device=S-17**, rule theo ID cũ có thể hiểu nhầm cảm biến đã mất dữ liệu. Chuẩn hóa tag giúp **đúng dữ liệu và đúng cảnh báo**, không chỉ giảm tài nguyên.

### 10.3. Không bỏ qua metrics hiếm/critical

Một mã lỗi hiếm vẫn cần được quan sát, nhưng **status_class** (4xx/5xx) có thể phù hợp hơn **full_error_message** làm tag. Nếu cần phân tích câu chuyện chi tiết từng lỗi, kết nối dashboard metrics với logs/traces qua thời điểm, service và ID liên quan; giữ ID chi tiết ở nơi phù hợp, không bắt index TSM trả giá theo mỗi request.

## 11. Phân biệt TSM 1.x/2.x với InfluxDB 3 Core

| Khía cạnh | OSS 1.x | OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Storage | TSM | TSM | Engine cột/Parquet, không dùng TSM/TSI |
| Không gian dữ liệu | Database + retention policy | Org + bucket | Database + table |
| Index tags | Inmem hoặc TSI theo cấu hình | Engine/index TSM tương ứng | Kiến trúc mới hỗ trợ cardinality tag values lớn |
| Ngôn ngữ truy vấn | InfluxQL | Flux (và InfluxQL compatibility phù hợp) | SQL/InfluxQL, không chạy Flux native |
| Tối ưu nổi bật | Giám sát C_tagset, index memory/I/O | Tránh unique/dynamic tag values | Quan tâm số cột, schema rộng/thưa, primary key và query priority |
| Theo dõi schema | SHOW SERIES CARDINALITY | influxdb.cardinality(), schema.measurementTagValues | SQL distinct và thống kê workload, không suy ra series index TSM |

**InfluxDB 3 Core** được thiết kế để chịu **tag-value và series cardinality rất lớn** so với TSM. Tuy nhiên, tags vẫn thuộc metadata/khóa hàng; **thêm vô hạn cột, labels dài, schema không đồng nhất hoặc truy vấn số lượng hàng quá lớn** vẫn tốn tài nguyên. Tài liệu 3 Core còn quy định **thứ tự cột trong lần ghi đầu tiên** ảnh hưởng truy vấn: nên đặt tags được lọc thường xuyên trước. Quy tắc này khác khuyến nghị **sắp tag keys theo thứ tự từ điển** khi ghi TSM 1.x/2.x.

Ví dụ SQL trên InfluxDB 3 Core:

~~~sql
SELECT COUNT(DISTINCT device) AS active_devices
FROM environment
WHERE time >= NOW() - INTERVAL '24 hours';
~~~

Kết quả là **số thiết bị phân biệt trong 24 giờ**, không phải toàn bộ tag-set cardinality. Không dùng một metric “device count” duy nhất để kết luận index/cardinality ở engine khác.

## 12. Bài tập có lời giải

**Bài 1 — Point và series:** 8 sites, mỗi site 25 sensor, mỗi sensor ghi 1 point/5 giây vào một measurement, tags chỉ gồm site và device ổn định. Có bao nhiêu C_tagset và points/ngày?

**Đáp án:** **8 × 25 = 200 tag sets**; **200 × 86.400/5 = 3.456.000 points/ngày**.

**Bài 2 — UUID mỗi sample:** Thêm tag **uuid** duy nhất vào từng point ở bài 1. Có bao nhiêu tag sets mới mỗi ngày, theo giả định mọi UUID khác nhau?

**Đáp án:** Khoảng **3.456.000 tag sets/ngày**, tăng **17.280 lần** so với 200 tổ hợp ổn định.

**Bài 3 — Tag phụ thuộc:** 3 regions, mỗi region có 100 devices riêng, không có di chuyển. Tổng tag sets theo region+device là bao nhiêu? Nếu mọi device lần lượt có mặt ở cả ba region trong kỳ retention thì sao?

**Đáp án:** Ban đầu **300**, không phải 900. Nếu toàn bộ 300 devices đều xuất hiện tại cả ba regions thì có thể lên tới **900** tổ hợp lịch sử.

**Bài 4 — Giữ đúng dữ liệu:** 20 pods cùng ghi CPU ở một timestamp, tags khác nhau duy nhất ở pod_uid. Bỏ pod_uid rồi ghi nguyên 20 points có phải là tổng workload CPU không?

**Đáp án:** **Không.** Các points có thể trùng measurement/tag set/time. Phải tổng hợp có chủ ý hoặc giữ danh tính pod ở raw.

**Bài 5 — Đọc hai phép đo cardinality:** Flux trên OSS 2.x đo series theo 24 giờ, còn InfluxQL SHOW SERIES CARDINALITY trả con số khác. Có thể kết luận query sai?

**Đáp án:** **Chưa.** Phạm vi thời gian, predicate và index/database semantics khác nhau; phải đặt chúng cùng phạm vi và xem tài liệu phiên bản.

**Bài 6 — Chọn schema:** Dashboard cần p95 latency theo route, request ID thay liên tục. Nên dùng **route=/orders/{id}** hay **path=/orders/98431** làm tag?

**Đáp án:** Dùng **route template** có ít giá trị và ổn định; request ID ở field/log/trace. **latency_ms** là field số.

**Bài 7 — Migrate sang 3 Core:** Có thể bê nguyên ngưỡng “TSM quá nhiều tags nên sẽ OOM” sang 3 Core?

**Đáp án:** **Không.** 3 Core dùng engine khác, chịu cardinality tag values cao; vẫn phải kiểm soát schema rộng/thưa, số cột, kích thước query và tài nguyên thực tế.

## 13. Checklist trước khi phát hành và tài liệu chính thức

| Câu hỏi | Tiêu chí kiểm tra |
| --- | --- |
| Measurement và tags có phân biệt đúng nguồn không? | Thử hai nguồn ghi cùng timestamp |
| Có key sinh một giá trị mới mỗi event không? | Đo distinct values mới/giờ |
| Cardinality 7 và 30 ngày dự kiến là bao nhiêu? | Dự báo tổ hợp, lưu ý tags phụ thuộc |
| Người dùng có thật sự filter/group theo tag mới không? | Liệt kê query/dashboard/alert cần nó |
| Thay schema có làm trùng point không? | Kiểm chứng trên dữ liệu đồng thời |
| Telegraf có thêm global tags/host không? | Đọc metric sau ingest |
| Retention có giải quyết đúng bài toán không? | Phân biệt tuổi points với index metadata |
| Đang vận hành TSM hay InfluxDB 3 Core? | Kiểm tra server/endpoint rồi chọn công cụ |
| Có baseline hiệu năng và kế hoạch backout không? | Test RAM, index, p95 trước/sau |

Tài liệu tham khảo của InfluxData theo phiên bản:

1. [InfluxDB OSS 2.x: Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
2. [InfluxDB OSS 2.x: Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
3. [InfluxDB OSS 2.x: Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
4. [InfluxDB OSS 1.x: Time Series Index details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/).
5. [InfluxDB OSS 1.x: Glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/).
6. [InfluxDB OSS 1.x: Explore schema](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/).
7. [Flux: influxdb.cardinality()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/cardinality/).
8. [Flux: schema.measurementTagValues()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurementtagvalues/).
9. [InfluxDB 3 Core: Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
10. [InfluxDB 3 Core: Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
11. [Telegraf: MQTT consumer](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).

> **Nguyên tắc vận hành:** Với TSM, một tag hữu ích nên phân biệt **nguồn hoặc nhóm được truy vấn nhiều lần**. Mọi tag mang ID hay giá trị mới trên mỗi sự kiện đều cần được xem xét theo **số tổ hợp tăng thêm, tốc độ phát sinh, thời gian giữ và quyền phân biệt dữ liệu** trước khi đưa vào production.
