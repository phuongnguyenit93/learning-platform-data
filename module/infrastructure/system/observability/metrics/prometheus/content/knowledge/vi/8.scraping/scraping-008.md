# Giới hạn số mẫu, số nhãn, kích thước phản hồi và hành vi khi vượt giới hạn

Trong Prometheus, một target có thể trả về hàng nghìn metric samples mỗi lần gọi endpoint **/metrics**. Nếu exporter đột nhiên phát sinh hàng triệu chuỗi, bổ sung nhãn theo từng người dùng, hoặc tạo phản hồi rất lớn, việc scrape có thể tiêu tốn RAM/CPU, băng thông, dung lượng WAL/TSDB và làm gián đoạn khả năng giám sát. Prometheus cung cấp các **giới hạn ở cấu hình scrape** để từ chối đầu vào vượt ngưỡng, giúp giảm rủi ro trước khi dữ liệu được lưu.

Bài thuộc chương **Thu thập** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung đặt các giới hạn này vào dòng chảy **service discovery → relabeling → scrape → xử lý mẫu → TSDB → PromQL/Grafana và alerting**, đồng thời giải thích vì sao một giới hạn quá thấp có thể khiến các dashboard mất dữ liệu đúng lúc hệ thống gặp sự cố.

Trọng tâm là bốn nhóm cài đặt:

- **sample_limit**: giới hạn số samples được chấp nhận từ **một target trong một lần scrape**, sau metric relabeling.
- **label_limit**: giới hạn số nhãn trên mỗi sample sau metric relabeling.
- **label_name_length_limit** và **label_value_length_limit**: giới hạn độ dài tên/giá trị nhãn sau metric relabeling.
- **body_size_limit**: giới hạn kích thước **phần thân phản hồi đã giải nén** từ endpoint scrape.

**Nguyên tắc cốt lõi:** vượt một trong các giới hạn làm thất bại **toàn bộ lần scrape tương ứng** theo ngữ nghĩa của từng tùy chọn, không phải chỉ bỏ bớt một số sample “thừa” rồi lưu phần còn lại. Các giới hạn là **guardrail** để chặn scrape có vấn đề; chúng không tự sửa nhãn thiết kế sai hay bảo đảm cardinality dài hạn luôn ở mức thấp.

## 1. Một lần scrape đi qua những bước nào?

~~~mermaid
flowchart TD
  D["Service discovery / static targets"] --> TR["Target relabeling"]
  TR --> R["HTTP GET /metrics theo scrape interval"]
  R --> T{"Timeout / HTTP / body_size_limit"}
  T -->|"Lỗi"| F["Scrape thất bại: up=0"]
  T -->|"Đạt"| P["Parse metrics / kiểm tra định dạng"]
  P --> MR["Gắn nhãn target và metric_relabel_configs"]
  MR --> C{"Giới hạn samples / số nhãn / độ dài nhãn"}
  C -->|"Vượt"| F
  C -->|"Đạt"| OK["Nhập mẫu hợp lệ vào local TSDB"]
  OK --> U["Scrape thành công: up=1"]
  F --> S["Chẩn đoán scrape; không nhập một phần mẫu của lần lỗi"]
  U --> Q["PromQL, recording/alerting rules, Grafana"]
~~~

Sơ đồ thể hiện **luồng logic**, không phải mã nguồn triển khai nội bộ. Thứ tự quan trọng:

1. **Discovery và target relabeling** quyết định những endpoint nào cần scrape và gắn nhãn target như **job**, **instance**, **namespace**. Nếu target bị loại ở bước này, nó **không tham gia scrape**.
2. **HTTP request** được thực hiện với **scrape_timeout**, protocol và đường dẫn tương ứng. Phản hồi quá lớn so với **body_size_limit** có thể bị từ chối **trước khi việc bỏ metric bằng relabeling có cơ hội giúp giảm số sample**.
3. Prometheus đọc/parse payload và hợp nhất nhãn target cùng nhãn metric theo các quy tắc scrape, trong đó có xử lý trùng nhãn.
4. **metric_relabel_configs** có thể giữ, loại hoặc điều chỉnh samples trước khi ingest.
5. Các giới hạn **sample_limit**, **label_limit**, **label_name_length_limit**, **label_value_length_limit** được đánh giá theo dữ liệu sau metric relabeling. Nếu một giới hạn bị vượt, **lần scrape bị coi là thất bại**.
6. Khi scrape thành công, các samples phù hợp được ghi vào TSDB local và Prometheus tạo tín hiệu **up=1**. Nếu scrape thất bại, tín hiệu **up=0** giúp phát hiện vấn đề.
7. Từ dữ liệu đã ingest, PromQL, recording rules, alerting rules và Grafana mới thực hiện truy vấn.

**Lưu ý:** cách parser và các số liệu tự quan sát cập nhật khi scrape thất bại có chi tiết phụ thuộc phiên bản. Không nên suy luận số samples đã lưu chỉ từ một giá trị **scrape_samples_scraped** mà không đối chiếu **up**, nguyên nhân lỗi và series thực tồn tại.

### 1.1. Một “sample” khác một “time series”

Cho các dòng:

~~~text
http_requests_total{route="/checkout",method="GET"} 120
http_requests_total{route="/checkout",method="POST"} 30
http_requests_total{route="/cart",method="GET"} 50
~~~

Mỗi dòng là một sample trong lần scrape đó; cả ba có tập nhãn khác nhau nên là **ba time series** khác nhau. Lần scrape kế tiếp có thể tạo **ba samples mới** cho **cùng ba time series**.

- **sample_limit** là trần **samples mỗi lần scrape của một target**, không phải hạn mức 3 series cho cả ngày.
- **label_limit** là trần số nhãn **trên một sample**, không phải tổng số nhãn khác nhau của toàn job.
- **body_size_limit** tính theo **byte của payload phản hồi**, không phải số series hay số samples.
- **Cardinality** là số series phân biệt; số này còn phụ thuộc số targets, nhãn biến động, loại metric, bucket histogram và series churn.

Ví dụ hai target cùng xuất 8.000 samples/lần với **sample_limit=10.000** có thể **đều đạt** vì giới hạn xét từng scrape/target, dù toàn job có khoảng 16.000 samples trên mỗi chu kỳ. Ngược lại, một target xuất 10.001 samples sau metric relabeling **vượt giới hạn** và lần scrape đó thất bại.

### 1.2. Lý do cần giới hạn và điều chúng không thay thế được

| Rủi ro | Một limit giúp gì? | Điều vẫn phải làm |
|---|---|---|
| Exporter phát quá nhiều metrics | **sample_limit** có thể chặn lần scrape vượt trần | Sửa instrumentation, phân shard/exporter, giảm nhãn/bucket |
| Một sample có quá nhiều labels | **label_limit** chặn đầu vào bất thường | Chuẩn hóa schema và loại dimension không cần thiết tại nguồn |
| Tên nhãn hoặc giá trị nhãn quá dài | Giới hạn độ dài có thể từ chối scrape | Không đưa URL thô, error message, PII vào labels |
| Payload /metrics quá lớn | **body_size_limit** chặn phản hồi vượt kích thước | Giảm metrics từ nguồn, bảo vệ exporter/mạng |
| Scrape chạy quá lâu | **scrape_timeout** ngăn chờ vô hạn | Tối ưu endpoint, network, interval, workload |
| Quá nhiều target được discovery | **target_limit** có thể quản lý số target của job | Cấu hình discovery và target relabeling chính xác |

Giới hạn mẫu và giới hạn phản hồi không tự động đồng nghĩa hạn mức tổng RAM/series trên cả Prometheus. Một target có thể luôn dưới **sample_limit** nhưng nếu được scrape cùng hàng nghìn targets, tổng series toàn TSDB vẫn vượt khả năng hạ tầng.

## 2. Cấu hình một scrape job có các giới hạn

Ví dụ file cấu hình Prometheus:

~~~yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scheme: http
    scrape_interval: 15s
    scrape_timeout: 8s

    # Chỉ là giá trị ví dụ cho môi trường đã đo baseline.
    sample_limit: 10000
    label_limit: 30
    label_name_length_limit: 128
    label_value_length_limit: 2048
    body_size_limit: 8MB

    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          service: checkout
          environment: production
~~~

**Đây không phải cấu hình khuyến nghị chung.** Số 10.000, 30, 128, 2048 và 8MB được chọn **để minh họa cách dùng và kiểm thử**, không phải giá trị mặc định của Prometheus. Việc cấp phát phải dựa trên số liệu thực tế, trần phát triển hợp lý và ngân sách khả dụng của hệ thống.

Các tùy chọn này thường được đặt tại **scrape_configs** của từng job; những tùy chọn có hỗ trợ giá trị toàn cục/phân cấp tùy phiên bản cần đối chiếu tài liệu của bản Prometheus đang chạy. Không suy luận rằng một giá trị trong job sẽ tự giới hạn mọi job khác.

Với các trường limits được mô tả ở đây, **0 thường có nghĩa là không giới hạn theo chính trường đó**, không phải từ chối tất cả samples. Không nên dùng **0** một cách vô thức rồi tin rằng Prometheus đã bảo vệ được exporter.

### 2.1. Bảng hành vi của từng trường

| Cấu hình | Đơn vị/phạm vi | Ngữ nghĩa khi vượt | Thứ tự xử lý |
|---|---|---|---|
| **sample_limit** | Samples/target/lần scrape | Toàn scrape thất bại nếu số samples sau metric relabeling vượt trần | Sau metric relabeling |
| **label_limit** | Số nhãn trên một sample | Toàn scrape thất bại nếu có sample nhiều nhãn hơn giới hạn | Sau metric relabeling |
| **label_name_length_limit** | Byte trong tên một nhãn | Toàn scrape thất bại nếu tên nhãn quá dài | Sau metric relabeling |
| **label_value_length_limit** | Byte trong giá trị một nhãn | Toàn scrape thất bại nếu giá trị quá dài | Sau metric relabeling |
| **body_size_limit** | Dung lượng body HTTP sau giải nén | Toàn scrape thất bại nếu body lớn hơn giới hạn | Đường nhận/đọc phản hồi |
| **scrape_timeout** | Khoảng thời gian tối đa cho một scrape | Scrape thất bại nếu timeout | HTTP và xử lý scrape |
| **target_limit** | Số targets của scrape job sau target relabeling | Các target bị ảnh hưởng không được scrape thành công khi vượt giới hạn job | Discovery/target relabeling |

**Giới hạn bằng giá trị bằng trần là hợp lệ**; hành vi “vượt” xảy ra khi số thực đo **lớn hơn** mức giới hạn, không phải bằng. Để tránh các bất ngờ tại ngưỡng, nên đặt mức cảnh báo trước giới hạn và chừa headroom thay vì thường xuyên vận hành sát trần.

### 2.2. Phân biệt timeout với giới hạn dung lượng

**scrape_timeout: 8s** yêu cầu scrape hoàn tất trong khoảng thời gian tối đa này và không được lớn hơn scrape_interval thích hợp. Một phản hồi nhỏ nhưng quá chậm vẫn thất bại vì timeout. Một phản hồi rất nhanh nhưng có body 12MB có thể thất bại vì **body_size_limit: 8MB**. Một body 100KB có thể thất bại vì **sample_limit** nếu chứa quá nhiều dòng sample ngắn.

Không thể dùng một ngưỡng để thay thế các ngưỡng còn lại.

## 3. sample_limit: trần mẫu sau metric relabeling

**sample_limit** là cơ chế chặn số samples của **một lần scrape một target** sau giai đoạn metric relabeling. Mục đích là ngăn exporter tăng đột biến số mẫu được đưa vào TSDB.

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Nếu endpoint trả và sau metric relabeling còn:

- **4.900 samples:** giới hạn sample không bị vượt.
- **5.000 samples:** đạt trần, chưa vượt.
- **5.001 samples:** vượt; **toàn bộ lần scrape thất bại**.
- **10.000 samples nhưng metric relabeling loại đúng 6.000**, còn **4.000 samples:** xét riêng sample_limit thì không vượt.

Một target có số samples thay đổi theo request volume hoặc số instance con cần **headroom** hợp lý. Ví dụ đặt trần 5.000 khi baseline đã 4.950 sẽ dễ biến một lần rollout vô hại thành tình trạng **up=0**.

### 3.1. Không phải bộ giới hạn cắt bớt dữ liệu

Một hiểu nhầm phổ biến:

> “Nếu exporter trả 5.001 samples với sample_limit=5.000, Prometheus lưu 5.000 mẫu đầu tiên rồi bỏ 1 mẫu cuối.”

**Sai.** Khi vượt giới hạn, scrape được coi là **thất bại toàn bộ**, không có chính sách lấy “5.000 mẫu đầu tiên” như một tập dữ liệu hợp lệ.

Điều này quan trọng cho dashboard và alerting: nếu Prometheus âm thầm giữ một phần sample, các tổng Counter và Histogram có thể bị sai ngữ nghĩa. Cơ chế báo lỗi toàn scrape cho phép người vận hành nhận biết dữ liệu của lần thu thập đó **không đáng tin cậy**.

### 3.2. Metric relabeling chạy trước sample_limit

Ví dụ bỏ một nhóm metric debug không cần thiết:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 5000
    static_configs:
      - targets: ["checkout-1:8080"]

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_experimental_.*'
        action: drop
~~~

Giả sử exporter phát 7.000 samples/lần, trong đó **3.000 samples** thuộc nhóm **debug_experimental_***. Sau metric relabeling chỉ còn **4.000 samples**; giới hạn 5.000 không bị vượt.

**Nhưng:** exporter vẫn đã phải tạo và truyền 7.000 samples qua HTTP; Prometheus vẫn phải đọc/parse payload trước khi áp dụng drop. Cách làm hiệu quả hơn, nếu metric debug không mang giá trị, là **không phát metrics đó ở ứng dụng/exporter**.

Nếu một bộ lọc drop bỏ metrics đã được dashboard hoặc rules sử dụng, các truy vấn ấy sẽ thiếu dữ liệu. Cần ghi rõ use case trước khi loại metric.

### 3.3. Đối chiếu với metrics scrape tự sinh

Một lần scrape của Prometheus thường có các chuỗi trạng thái tự sinh như **up**, **scrape_duration_seconds**, **scrape_samples_scraped**, **scrape_samples_post_metric_relabeling** và một số metrics khác tùy phiên bản.

Các metrics trạng thái scrape được tạo bởi Prometheus và không bị loại theo cùng cách như các metrics nhận từ exporter. Khi đánh giá số samples của exporter với **sample_limit**, không nên cộng cơ học số series trạng thái scrape mà Prometheus tự sinh như thể chúng là các dòng exposition của exporter. Hãy lấy số liệu đếm thực từ Prometheus và kiểm tra chính xác phiên bản đang chạy.

## 4. label_limit: giới hạn nhãn trên một sample

Một time series được phân biệt bởi tên metric và các cặp nhãn. Giới hạn số nhãn trên **mỗi sample** nhằm phát hiện exporter tạo bộ labels quá rộng hoặc biến động bất thường.

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_limit: 20
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Một metric với **route**, **method**, **status_class**, **team**, **environment** có thể hoàn toàn hợp lý. Nhưng khi exporter đưa thêm hàng chục nhãn từ HTTP headers hoặc metadata deployment vào **mỗi request**, tổng số labels/sample có thể vượt 20.

Khi có **bất kỳ sample nào** vượt giới hạn nhãn sau metric relabeling, **cả scrape thất bại**, không chỉ sample đó. Khi xét số nhãn cần tính tới nhãn sau quá trình kết hợp nhãn ứng dụng/target và relabeling; **job**, **instance** hoặc nhãn discovery được giữ lại cũng có thể góp phần vào số lượng nhãn của series.

### 4.1. Nhiều labels khác với nhãn có cardinality cao

Hai tình huống nguy hiểm khác nhau:

**Tình huống A — quá nhiều labels/sample:**

~~~text
service_metric{
  method="GET",
  route="/checkout",
  status="200",
  region="vn",
  team="payments",
  label_6="x",
  ...
  label_31="x"
} 1
~~~

Với **label_limit: 20**, một sample như vậy có thể làm scrape thất bại.

**Tình huống B — ít labels nhưng giá trị không giới hạn:**

~~~text
http_requests_total{route="/checkout",request_id="rq-1000001"} 1
http_requests_total{route="/checkout",request_id="rq-1000002"} 1
...
~~~

Chỉ **hai nhãn** được minh họa, nên **label_limit: 20** không tự ngăn hàng triệu time series do **request_id** khác nhau. Đây là rủi ro **cardinality**, cần sửa thiết kế instrumentation, series budget và cơ chế bảo vệ hạ tầng phù hợp. **label_limit không phải cardinality limit**.

### 4.2. Có nên dùng labeldrop để chữa lỗi?

Có thể thấy cấu hình:

~~~yaml
metric_relabel_configs:
  - regex: 'trace_id|request_id'
    action: labeldrop
~~~

Vì metric relabeling xảy ra trước kiểm tra giới hạn nhãn, việc bỏ các nhãn có thể làm số nhãn trên sample giảm. **Tuy nhiên không nên coi đây là giải pháp mặc định.**

Nếu các mẫu vốn khác nhau **chỉ bởi request_id**, sau khi xóa nhãn chúng có thể trở thành **cùng một time series trong cùng scrape**. Điều đó có thể tạo lỗi duplicate sample, mất thông tin hoặc làm sai ngữ nghĩa Counter. Giải pháp tốt nhất là **không tạo nhãn request_id ngay từ ứng dụng**. Trong tình huống khẩn cấp, bỏ **cả metric family không an toàn** thường rõ ràng và dễ kiểm soát hơn việc xóa nhãn tùy tiện.

## 5. label_name_length_limit và label_value_length_limit

Hai giới hạn này xử lý **độ dài của một nhãn**, khác với **label_limit** xử lý **số lượng nhãn**.

### 5.1. Giới hạn độ dài tên nhãn

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_name_length_limit: 128
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Ví dụ nhãn thông thường như **method**, **route**, **status_class** rất ngắn. Nhưng một exporter sinh tên nhãn dựa trên một chuỗi metadata dài bất thường có thể vượt giới hạn 128 byte.

Tên nhãn còn phải tuân theo quy tắc cú pháp Prometheus; một tên nhãn dài nhưng sai cú pháp sẽ thất bại vì lỗi parse/validation, dù chưa chạm giới hạn độ dài.

### 5.2. Giới hạn độ dài giá trị nhãn

~~~yaml
scrape_configs:
  - job_name: checkout-api
    label_value_length_limit: 2048
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Một giá trị nhãn thường nên ngắn và ổn định, như **route="/checkout"**, **status_class="2xx"**. Những giá trị dễ vượt giới hạn gồm:

- URL đầy đủ có query string chứa dữ liệu yêu cầu;
- exception message hoặc stack trace có nhiều ký tự;
- chuỗi JSON lớn được gắn vào label;
- token, header hoặc payload bị đưa nhầm vào label.

**Không đưa bí mật hay dữ liệu cá nhân vào nhãn.** Dù giới hạn 2048 byte có thể chặn một số giá trị quá dài, nó **không bảo vệ được** thông tin nhạy cảm ngắn hơn giới hạn, và cũng không ngăn một nhãn có hàng triệu giá trị ngắn khác nhau.

### 5.3. Độ dài tính theo byte, không chỉ số ký tự nhìn thấy

Giới hạn độ dài tên và giá trị nhãn được quy định theo **byte**. Với UTF-8, một ký tự có dấu hoặc emoji có thể cần nhiều byte. Vì vậy:

~~~text
"checkout"          : 8 byte ASCII
"môi_trường"        : nhiều byte hơn số ký tự hiển thị
"🚀"                : nhiều byte cho một ký tự emoji
~~~

Không dùng thao tác đếm số ký tự giao diện để khẳng định payload đã nằm trong giới hạn byte. Trong ứng dụng có dữ liệu Unicode, nên kiểm thử theo UTF-8 bytes tương ứng.

### 5.4. Thứ tự xử lý và rủi ro đổi nhãn

Những giới hạn độ dài được đánh giá **sau metric relabeling**. Một cấu hình hợp lệ có thể biến giá trị động thành mã phân loại hữu hạn ở đầu vào. Tuy nhiên, nếu một relabel rule biến nhiều giá trị phân biệt thành một label giống nhau, cần bảo đảm không làm các samples **trùng bộ nhãn** hoặc sai ngữ nghĩa.

Không nên dùng phép cắt chuỗi giá trị nhãn một cách cơ học (ví dụ lấy 128 ký tự đầu) để “chữa” cardinality: có thể gây collision và làm người vận hành tin vào thông tin đã bị cắt không đầy đủ.

## 6. body_size_limit: kích thước phản hồi không phụ thuộc số samples

**body_size_limit** đặt trần kích thước **response body sau giải nén** được Prometheus chấp nhận khi scrape.

~~~yaml
scrape_configs:
  - job_name: checkout-api
    body_size_limit: 8MB
    static_configs:
      - targets: ["checkout-1:8080"]
~~~

Một payload chứa chỉ **500 samples** vẫn có thể lớn hơn 8MB nếu nhãn, HELP text hoặc giá trị nội dung bất thường quá dài. Ngược lại, hàng nghìn samples ngắn có thể nằm dưới 8MB. Vì vậy **body_size_limit** và **sample_limit** bảo vệ hai chiều khác nhau.

### 6.1. Vì sao phải tính kích thước sau giải nén?

Exporter có thể trả dữ liệu HTTP được nén khi client hỗ trợ. Một response nén nhỏ trên mạng có thể mở ra payload lớn sau giải nén. **body_size_limit** nhằm giới hạn kích thước body **không nén**, giúp giảm rủi ro phản hồi mở rộng quá mức khi giải nén.

Ví dụ minh họa:

| Payload | Kích thước HTTP nén | Body sau giải nén | body_size_limit=8MB |
|---|---:|---:|---|
| X | 0,2MB | 2MB | Không vượt |
| Y | 0,7MB | 9MB | **Vượt, scrape thất bại** |
| Z | 9MB không nén | 9MB | **Vượt, scrape thất bại** |

Giới hạn này không đồng nghĩa với một hạn mức HTTP reverse proxy hay network bandwidth. Ngay cả khi lỗi vì body_size_limit, endpoint/exporter có thể vẫn tốn tài nguyên để tạo phản hồi trước khi Prometheus từ chối.

### 6.2. Tại sao metric_relabel_configs không cứu được body quá lớn?

Giả sử exporter trả 12MB, trong đó 9MB là các metric debug dự kiến được bỏ bằng:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
~~~

Với **body_size_limit: 8MB**, phản hồi có thể bị từ chối **trong lúc đọc response**, trước khi các mẫu được relabel và nhập TSDB. Không thể trông cậy vào quy tắc drop để giảm kích thước của **body HTTP đã được phát ra**.

Giải pháp là giảm dữ liệu ngay từ exporter, phân chia endpoint hợp lý, sửa instrumentation sinh dữ liệu vô ích, hoặc điều chỉnh giới hạn sau khi đã đo và cấp đủ tài nguyên. Tăng body_size_limit không xử lý cardinality phát sinh từ labels động.

### 6.3. Không nhầm với scrape_timeout hoặc sample_limit

| Triệu chứng | Nguyên nhân khả dĩ |
|---|---|
| Endpoint phản hồi 15MB, samples không nhiều | Có thể vượt body_size_limit |
| Endpoint 200KB nhưng 100.000 samples cực ngắn | Có thể vượt sample_limit |
| Endpoint 200KB, 500 samples nhưng HTTP mất 20 giây | Có thể vượt scrape_timeout |
| Endpoint 50KB nhưng một sample có 40 labels | Có thể vượt label_limit |
| Endpoint 50KB với một label value 10.000 byte | Có thể vượt label_value_length_limit |

Các trường hợp trên có thể cùng xảy ra. Khi chẩn đoán, cần nhìn **lỗi scrape được Prometheus báo** và thông tin thực tế thay vì đoán một nguyên nhân chỉ từ **up=0**.

## 7. Khi vượt giới hạn, Prometheus và dữ liệu sẽ ra sao?

### 7.1. up=0 không nhất thiết nghĩa là ứng dụng đã chết

Prometheus tạo metric **up** cho từng target được scrape:

- **up=1:** lần scrape gần nhất thành công.
- **up=0:** lần scrape gần nhất thất bại. Nguyên nhân có thể là lỗi mạng, HTTP, timeout, phản hồi không hợp lệ hoặc **vượt giới hạn**.
- **Không thấy up:** target có thể đã bị loại bởi discovery/relabeling, chưa được scrape hoặc có vấn đề với nguồn query.

Một endpoint **/metrics** có thể phản hồi **HTTP 200 OK** nhưng Prometheus vẫn ghi **up=0** vì response body quá lớn hoặc sau metric relabeling có quá nhiều samples/labels. Do đó khi **up=0** không nên kết luận ngay dịch vụ ứng dụng ngừng phục vụ request.

### 7.2. “Toàn scrape thất bại” cụ thể nghĩa là gì?

Giả sử lần scrape trước **12:00:00** thành công, lần scrape **12:00:15** vượt **sample_limit**, lần scrape **12:00:30** thành công:

~~~text
12:00:00  scrape OK   -> up=1; các samples metrics được nhập
12:00:15  over limit  -> up=0; không chấp nhận bộ samples của lần lỗi
12:00:30  scrape OK   -> up=1; các samples mới tiếp tục được nhập
~~~

Với những time series từ ứng dụng, việc lần scrape lúc 12:00:15 thất bại **không xóa lịch sử đã ghi** từ 12:00:00. Tuy nhiên không có sample ứng dụng hợp lệ cho lần lỗi; xử lý staleness và cách truy vấn hiển thị có thể khiến series biến mất khỏi instant query cho đến lần scrape thành công tiếp theo. Không được coi dữ liệu của lần lỗi là một bộ sample đã thu một phần.

**TSDB retention vẫn áp dụng cho các block đã lưu trước đó**. Khi target lại scrape được, samples sau này có thể tiếp tục các chuỗi tương ứng; nhưng thời điểm gián đoạn không tự được Prometheus lấp bằng dữ liệu nhân tạo. Rate/increase trên những cửa sổ ít mẫu hoặc có gap cần được diễn giải thận trọng.

### 7.3. Sai lầm nguy hiểm: nhìn dashboard cũ mà tưởng target đang khỏe

Trong hệ thống biểu đồ, các mức tổng hợp và chế độ render đôi khi nối những điểm dữ liệu, hoặc query tiếp tục trả một số kết quả lịch sử trong range. Điều đó không chứng minh scrape hiện tại thành công.

Cách kiểm tra:

~~~promql
up{job="checkout-api"}
~~~

Và cùng lúc:

~~~promql
scrape_duration_seconds{job="checkout-api"}
~~~

Nếu **up=0**, hãy kiểm tra mục **Status → Targets** của Prometheus và thông báo lỗi lần scrape, thay vì chỉ nhìn đường biểu đồ latency trên Grafana.

### 7.4. Tác động lên recording rules và alerting rules

Một recording rule như:

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

sẽ nhận **ít dữ liệu hơn hoặc không đủ dữ liệu** khi những scrape từ target lỗi. Không nên tự động coi “không có sample” như một giá trị **0 request** thật. Tương tự, một alert về tỷ lệ lỗi có thể không đánh giá đúng khi nguồn đo biến mất. Nên có alert giám sát **sức khỏe scrape** độc lập với các alert về tình trạng ứng dụng.

Không dùng **up=0** làm bằng chứng duy nhất để phân loại sự cố sản phẩm hoặc hạ tầng. Thông báo lỗi scrape phải giúp phân biệt **over-limit**, **timeout**, **HTTP error**, **DNS/network error** và **parse error**.

## 8. Quan sát giới hạn bằng PromQL, metrics nội bộ và Targets UI

Các metric tự sinh từ quá trình scrape cho phép theo dõi dấu hiệu gần vượt trần. Cần chú ý **tên và mức độ sẵn có có thể thay đổi theo phiên bản Prometheus**, nên đối chiếu endpoint **/metrics**, trang **Status → Targets** và số liệu thực tế của bản đang triển khai.

| Metric/nguồn | Câu hỏi cần trả lời | Cảnh báo khi diễn giải |
|---|---|---|
| **up** | Lần scrape gần nhất thành công không? | Không chỉ rõ nguyên nhân lỗi |
| **scrape_duration_seconds** | Một lần scrape gần sát timeout chưa? | Duration không cho biết body có hợp lệ |
| **scrape_samples_scraped** | Lần scrape trả bao nhiêu samples trước metric relabeling? | Không đồng nghĩa số samples đã nhập TSDB |
| **scrape_samples_post_metric_relabeling** | Sau metric relabeling còn bao nhiêu samples? | Có thể thiếu/khác khi scrape lỗi |
| **scrape_series_added** | Gần đây scrape tạo thêm bao nhiêu series mới? | Cần đánh giá churn cùng head series |
| **prometheus_tsdb_head_series** | TSDB đang quản lý bao nhiêu series trong head? | Là số toàn TSDB, không phải mỗi target |
| **prometheus_tsdb_head_series_created_total** | Tốc độ tạo series mới đang tăng không? | Churn có thể cao dù head series gần ổn định |
| **Status → Targets / lỗi scrape** | Giới hạn nào gây thất bại? | Phải xem thông báo lỗi cụ thể |
| **scrape_body_size_bytes** nếu bản triển khai có | Phản hồi scrape lớn đến đâu? | Kiểm tra đơn vị/ý nghĩa trong phiên bản thực |

### 8.1. Các truy vấn vận hành cơ bản

**Target scrape thất bại:**

~~~promql
up{job="checkout-api"} == 0
~~~

**Số target thất bại theo job:**

~~~promql
sum by (job) (
  up{job="checkout-api"} == bool 0
)
~~~

**Những target có nhiều samples sau metric relabeling:**

~~~promql
topk(
  10,
  scrape_samples_post_metric_relabeling{job="checkout-api"}
)
~~~

**Theo dõi tiến gần trần 10.000 samples/lần tại target:**

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"} > 8000
~~~

Ngưỡng **8.000** ở đây tương ứng **80% của sample_limit=10.000** trong bài, **không phải ngưỡng mặc định của Prometheus**. Khi có nhiều jobs với các giới hạn khác nhau, không nên áp dụng một giá trị cảnh báo chung nếu chưa ghi rõ cấu hình của từng job.

**Theo dõi tốc độ tạo series mới của TSDB:**

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Theo dõi số series trong TSDB head:**

~~~promql
prometheus_tsdb_head_series
~~~

Điểm cần nhớ: **scrape_samples_scraped** được đo ở cấp target/lần scrape, còn **prometheus_tsdb_head_series** là thống kê cấp TSDB. Một metric có hàng trăm nghìn series active có thể được tạo bởi rất nhiều targets, dù không target nào vượt **sample_limit** riêng lẻ.

### 8.2. Alert cho target lỗi và mức mẫu gần trần

Một bộ alerting rules minh họa:

~~~yaml
groups:
  - name: scrape-guardrails
    interval: 30s
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Scrape thất bại: {{ $labels.instance }}"
          description: "Kiểm tra lỗi ở Status/Targets: timeout, HTTP, parse hoặc scrape limit."

      - alert: CheckoutScrapeSamplesNearLimit
        expr: |
          scrape_samples_post_metric_relabeling{job="checkout-api"} > 8000
          and on (job, instance)
          up{job="checkout-api"} == 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Số mẫu scrape gần ngưỡng: {{ $labels.instance }}"
          description: "Đã vượt 80% trần 10000 samples; kiểm tra metric family tăng."
~~~

Ví dụ này giả định bộ nhãn ghép **job,instance** đủ phân biệt target. Nếu hệ thống scrape nhiều targets có cùng job/instance nhưng thêm namespace, cluster hoặc nhãn phân biệt khác, phải điều chỉnh **on(...)** cho phù hợp. Đồng thời bảo đảm metric **scrape_samples_post_metric_relabeling** có sẵn và cấu hình sample_limit đúng là 10.000.

Alert đầu **không phân biệt lỗi vượt giới hạn** với mọi loại lỗi scrape khác. Để phân loại chi tiết, cần xem thông báo lỗi target, logs hoặc telemetry phù hợp. Không tự đặt nhãn nguyên nhân **reason="sample_limit"** trong rule nếu không có dữ liệu chứng minh.

### 8.3. Vì sao cần một nguồn giám sát Prometheus độc lập?

Khi chính tiến trình Prometheus chết, nó không thể tự phát alert. Trong hệ thống quan trọng, một Prometheus khác hoặc hệ thống giám sát ngoài nên kiểm tra sức khỏe endpoint của Prometheus đang vận hành. Hai Prometheus HA cùng scrape target có thể phát hiện exporter vượt giới hạn khác nhau nếu cấu hình limits không thống nhất; cần triển khai chính sách tương đồng giữa replicas nếu muốn tín hiệu so sánh được.

## 9. Thiết kế ngưỡng dựa trên ngân sách thực tế

Không nên sao chép nguyên các con số của ví dụ vào production. Cần có **baseline**, **peak**, **headroom** và **quy trình thay đổi**.

### 9.1. Quy trình chọn sample_limit

Ví dụ đo một job trong nhiều ngày:

- Mức bình thường: **2.800–4.000 samples/target/lần scrape**.
- Cao điểm theo traffic và rollout: **5.500 samples**.
- Dự báo tăng một số metric mới: **6.500 samples**.
- Đội vận hành chọn **sample_limit=8.000**, cảnh báo sớm ở **6.500**.

Giới hạn 8.000 có ý nghĩa nếu đã thử trên môi trường gần production và biết Prometheus chịu được tổng ingestion. Nếu đặt **5.000** chỉ vì nghe có vẻ gọn, đúng lúc có nhiều loại lỗi 5xx cần quan sát nhất, exporter có thể xuất thêm nhiều labels/series và bị từ chối scrape.

**Thêm sample_limit vào một job chưa đo** có thể làm giảm tính sẵn sàng giám sát nhiều hơn lợi ích bảo vệ. Nên phát hành theo canary hoặc áp dụng một job thử nghiệm trước khi rollout diện rộng.

### 9.2. Quy trình chọn label_limit

Trước tiên kiểm kê schema metrics:

- Labels bắt buộc do Prometheus/target thêm, ví dụ **job**, **instance**, **environment**.
- Labels của ứng dụng, ví dụ **route**, **method**, **status_class**.
- Labels của exporter hoặc service discovery có thể nhiều hơn ở môi trường production.
- Những label không có giá trị vận hành, thông tin nhạy cảm hoặc unbounded cần loại từ nguồn.

Nếu phần lớn metric có 5–10 labels, việc đặt **label_limit=15** có thể hữu ích để phát hiện một exporter bất ngờ thêm hàng chục labels. Nhưng ngưỡng phải được thử trên **mọi metric family của job**, không chỉ vài mẫu lấy ngẫu nhiên. Một metric hạ tầng hợp lệ có thể có nhiều labels hơn metric ứng dụng.

### 9.3. Quy trình chọn giới hạn độ dài nhãn

Thống nhất chính sách:

- Tên nhãn ngắn, theo quy tắc đặt tên Prometheus.
- Giá trị nhãn từ enum hoặc từ route template được chuẩn hóa.
- Không xuất JSON, trace ID, stack trace, email, secret, URL truy vấn.
- Đo phân phối kích thước label values thực tế trước khi đưa ra ngưỡng byte.
- Kiểm thử trường hợp Unicode nhiều byte và các trường hợp lỗi/edge cases.

**Độ dài nhỏ không đồng nghĩa cardinality thấp**: một request ID 16 byte có thể xuất hiện hàng triệu giá trị khác nhau. Giới hạn value length là **một hàng rào khác**, không thay cho quy trình quản lý labels và series budget.

### 9.4. Quy trình chọn body_size_limit

Kích thước payload có thể tăng theo:

1. Số samples trong response.
2. Độ dài metric name và bộ labels.
3. Số bucket của classic histogram.
4. Các dòng **HELP/TYPE/UNIT** và metadata khác trong exposition.
5. Sự thay đổi số metric families theo rollout hoặc trạng thái exporter.
6. Compression và encoding trên đường HTTP.

Cần đo **kích thước sau giải nén**, không chỉ file truyền trên mạng. Chọn ngưỡng trên mức peak hợp lệ và vẫn có headroom hợp lý. Một exporter đặc biệt lớn có thể cần **chia thành nhiều job/endpoints** hoặc cấu trúc instrumentation khác, thay vì cứ tăng giới hạn trên một target duy nhất.

### 9.5. Các giới hạn không đảm bảo ngân sách TSDB toàn hệ thống

Giả sử có **200 targets**, mỗi target phát 7.000 samples sau relabeling và **sample_limit=8.000**:

~~~text
200 targets × 7.000 samples/target
= 1.400.000 samples mỗi chu kỳ scrape (nếu cùng interval)
~~~

Với scrape interval **15 giây**, xấp xỉ:

~~~text
1.400.000 / 15 ≈ 93.333 samples/giây
~~~

**Tất cả target đều có thể đạt giới hạn**, nhưng tổng lượng ingest vẫn rất cao. Hai Prometheus HA scrape cùng tập targets còn tạo **hai luồng ingest độc lập**. Cần theo dõi **TSDB head series, series churn, WAL/disk, RAM/CPU, remote write backlog** ngoài các scrape limits.

Native histogram thường dùng ít **series** hơn classic histogram nhưng **mỗi histogram sample** có thể chứa nhiều buckets; giảm series không bảo đảm giảm tương ứng dung lượng body/bytes/sample. Giới hạn samples và giới hạn bytes phải được xem đồng thời.

## 10. Runbook khi target bất ngờ chuyển sang up=0

### 10.1. Bước 1 — xác minh target và loại lỗi

1. Mở **Status → Targets** của đúng Prometheus, đúng job và instance.
2. Kiểm tra trạng thái **UP/DOWN**, thời điểm scrape cuối, **last error**, scrape duration.
3. Xác định lỗi được báo là **sample limit**, **label limit**, **body size limit**, **timeout**, **HTTP 5xx**, **TLS/DNS** hay **parse error**.
4. Nếu endpoint vẫn trả HTTP 200, không kết luận target khỏe ở góc độ scrape; các giới hạn vẫn có thể làm **up=0**.

### 10.2. Bước 2 — kiểm tra phạm vi cấu hình đã áp dụng

Kiểm tra file cấu hình được Prometheus load, giới hạn của **đúng scrape_configs job**, thứ tự **metric_relabel_configs** và các điều kiện discovery/relabeling.

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

**promtool check config** phát hiện nhiều lỗi định dạng và cấu trúc cấu hình, nhưng **không kiểm chứng rằng exporter lúc chạy thật sẽ không vượt các giới hạn**. Phải xem số liệu thực sau khi Prometheus scrape.

Có thể xem cấu hình đã load qua giao diện **Status → Configuration** hoặc API phù hợp, khi được cấp quyền truy cập. Tránh công khai nội dung cấu hình có thông tin hạ tầng hoặc tham chiếu bí mật.

### 10.3. Bước 3 — đối chiếu số mẫu và kích thước body

Đọc các chỉ số sẵn có như:

~~~promql
scrape_samples_scraped{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

Nếu lỗi vì **sample_limit**, kiểm tra một metric family mới hoặc số bucket/label combinations tăng khi deploy. Nếu lỗi vì **body_size_limit**, kiểm tra payload sau giải nén; thay đổi sample_limit hoặc metric_relabel_configs **không giảm được kích thước của phản hồi HTTP đã gửi**.

Trên **môi trường thử nghiệm** có thể đo kích thước dữ liệu giải nén bằng lệnh kiểu:

~~~bash
curl --compressed -sS http://checkout-1:8080/metrics | wc -c
~~~

Lệnh này yêu cầu tải cả payload về máy chạy lệnh và có thể tốn RAM/băng thông; không sử dụng vô tư với exporter đang có sự cố phản hồi cực lớn. Giá trị đo có thể thay đổi giữa các lần gọi, nên không coi một phép đo là peak.

### 10.4. Bước 4 — xác định thay đổi nguồn gây lỗi

Xem các thay đổi vừa triển khai:

- Bổ sung metric hoặc classic histogram nhiều buckets?
- Tạo labels từ URL thô, user ID, session ID, error message?
- Exporter bắt đầu liệt kê toàn bộ đối tượng kết nối, file hoặc workload?
- Discovery tăng số endpoints do autoscaling hoặc thay đổi service selector?
- Nhãn tại target/metric relabeling có tạo thêm tổ hợp hoặc chuỗi dài?
- Bản Prometheus/client library mới có thay đổi hành vi exposition?

Một dashboard bị thiếu dữ liệu sau deploy có thể là hệ quả **limit bảo vệ đang hoạt động đúng**, trong khi instrumentation mới mới là lỗi cần sửa.

### 10.5. Bước 5 — khắc phục theo nguyên nhân, không vội tăng tất cả limits

| Nguyên nhân | Hướng xử lý ưu tiên |
|---|---|
| sample_limit vượt do metric debug | Bỏ metric debug ở exporter; nếu cần khẩn cấp, drop cả family ở metric relabeling |
| sample_limit vượt do nhiều bucket | Chọn lại bucket theo SLO, giảm dimensions hoặc cân nhắc native histogram có hỗ trợ |
| label_limit vượt do quá nhiều labels | Sửa schema nhãn ở client/exporter, bỏ dimension dư thừa một cách có chủ đích |
| label_name_length_limit vượt | Sửa exporter tạo tên nhãn dài/sai chuẩn |
| label_value_length_limit vượt | Chuẩn hóa giá trị thành enum/route template; không lưu payload/trace/PII |
| body_size_limit vượt | Giảm payload ngay từ nguồn, chia exporter/job nếu thích hợp; tăng limit chỉ khi đã đo đủ tài nguyên |
| scrape_timeout vượt | Tối ưu endpoint, kết nối mạng, scrape interval/timeout hợp lý |
| target_limit bị vượt | Chỉnh discovery/target relabeling hoặc phân chia job/scraper có kiểm soát |

Tăng giới hạn có thể là một biện pháp ngắn hạn **khi đã xác minh các mẫu mới hợp lệ và còn đủ capacity**. Nếu số sample tăng do nhãn không giới hạn, tăng trần chỉ đẩy rủi ro sang RAM/TSDB/remote backend.

### 10.6. Bước 6 — xác minh sau khi sửa

1. Kiểm tra target chuyển sang **up=1** trong các chu kỳ scrape liên tiếp.
2. Xác minh **samples post relabeling** nằm dưới ngưỡng có headroom.
3. Kiểm tra **PromQL từ metric quan trọng** có dữ liệu và biểu đồ không xuất hiện khoảng trống mới.
4. Xem **head series** và tốc độ tạo series để chắc chắn không có cardinality/churn bất thường.
5. Kiểm tra recording/alerting rules và Grafana; khôi phục bất kỳ dashboard/rule bị ảnh hưởng bởi bước drop metric.
6. Cập nhật baseline, chính sách guardrail, ticket và test trước deploy để tránh lặp lại.

Không cần và không nên xóa WAL/TSDB chỉ để một limit “ngừng báo lỗi”; các limit đánh giá dữ liệu **mới nhận được**, không phụ thuộc việc xóa lịch sử.

## 11. Ma trận thử nghiệm: giới hạn nào quyết định kết quả?

Để kiểm chứng cách hiểu, xét một job lab với cấu hình:

~~~yaml
scrape_configs:
  - job_name: limit-lab
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 80
    label_limit: 10
    label_name_length_limit: 64
    label_value_length_limit: 128
    body_size_limit: 10KB
    static_configs:
      - targets: ["limit-exporter:8080"]
~~~

Giả sử không có lỗi mạng, HTTP hay parse, và những giá trị sau là thống kê **sau metric relabeling** đối với sample/labels, **sau giải nén** đối với kích thước body. Các dòng A–H là các tình huống độc lập:

| Tình huống | Body | Samples sau relabel | Labels lớn nhất | Tên nhãn dài nhất | Giá trị dài nhất | Kết quả |
|---|---:|---:|---:|---:|---:|---|
| **A** | 6KB | 70 | 8 | 40 byte | 100 byte | **Đạt** |
| **B** | 6KB | 81 | 8 | 40 byte | 100 byte | **Fail sample_limit** |
| **C** | 6KB | 70 | 11 | 40 byte | 100 byte | **Fail label_limit** |
| **D** | 11KB | 30 | 8 | 40 byte | 100 byte | **Fail body_size_limit** |
| **E** | 10KB | 80 | 10 | 64 byte | 128 byte | **Đạt nếu mọi kiểm tra khác hợp lệ** |
| **F** | 6KB | 70 | 8 | 40 byte | 129 byte | **Fail label_value_length_limit** |
| **G** | 6KB | 70 | 8 | 65 byte | 100 byte | **Fail label_name_length_limit** |
| **H** | 4KB trên mạng, 11KB sau giải nén | 70 | 8 | 40 byte | 100 byte | **Fail body_size_limit** |

**Điều kiện bằng ngưỡng** ở E không phải vượt giới hạn; tuy nhiên một lỗi cú pháp hay timeout vẫn có thể khiến scrape thất bại. Nếu nhiều giới hạn cùng vượt, **thông báo lỗi có thể chỉ thể hiện một nguyên nhân đầu tiên được phát hiện**, không được hiểu là các giới hạn còn lại an toàn. Hãy đánh giá payload đầy đủ trong môi trường thử nghiệm.

### 11.1. Thay relabeling có giúp không?

Giả sử target trả **120 samples**, trong đó 50 là metric debug, response body **7KB**:

~~~yaml
scrape_configs:
  - job_name: limit-lab
    sample_limit: 80
    body_size_limit: 10KB
    static_configs:
      - targets: ["limit-exporter:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

- **Trước relabeling:** 120 samples.
- **Sau relabeling:** 70 samples.
- **body sau giải nén:** 7KB.
- **Kết quả xét các limits ở trên:** đạt, nếu labels hợp lệ và các kiểm tra khác cũng đạt.

Thay đổi tình huống thành response body **12KB**: metric relabeling vẫn còn 70 samples nhưng body_size_limit 10KB bị vượt, nên scrape thất bại. Đây là lý do phải hiểu **giai đoạn giới hạn được áp dụng**, chứ không chỉ tổng số samples cuối cùng.

### 11.2. Samples ít không bảo đảm cardinality an toàn

Giả sử một target trả 20 samples mỗi lần scrape, nhưng mỗi scrape thay toàn bộ nhãn **session_id** bằng 20 giá trị mới. Trong một giờ với interval 15 giây:

~~~text
60 × 60 / 15 = 240 lần scrape/giờ

20 series mới/lần × 240 lần
= 4.800 danh tính series khác nhau/giờ
~~~

Với **sample_limit=80**, target vẫn nằm dưới trần ở từng scrape. Nhưng TSDB có thể ghi nhận hàng nghìn series mới trong một giờ và tạo áp lực churn. **Cần kiểm soát label values ngay từ nguồn** và theo dõi head-series-created metrics; không coi sample_limit là series budget.

### 11.3. Sự cố khi hai Prometheus HA không đồng bộ cấu hình limits

Giả sử Prometheus A có **sample_limit=5.000**, B có **sample_limit=10.000**, và exporter gửi **7.000 samples**:

- A: **up=0** vì vượt sample_limit.
- B: **up=1** nếu các kiểm tra khác đều đạt.
- Alertmanager có thể nhận **cảnh báo lỗi scrape từ A** trong khi B vẫn thấy exporter khỏe.
- Grafana trỏ A có thể mất metrics, nhưng Grafana trỏ B vẫn thấy dữ liệu.

Đây không phải bằng chứng exporter có hai trạng thái ứng dụng mâu thuẫn. Hai scraper đang dùng **chính sách chấp nhận dữ liệu khác nhau**. Nên đồng bộ các scrape limits và chính sách relabeling giữa replicas HA nếu muốn khả năng so sánh được.

## 12. Bài thực hành: bảo vệ một exporter có thể bùng nổ metrics

### 12.1. Bối cảnh

Đội Checkout có exporter xuất:

- Counter request rate theo **route**, **method**, **status_class**.
- Classic histogram latency với nhiều buckets.
- Metric debug mới theo mỗi trạng thái kết nối.
- Các nhãn **instance**, **job**, **environment** được gắn theo target hoặc scrape.

Ở mức bình thường exporter trả **3.000 samples** và body **1,2MB** mỗi lần. Trong một lần phát hành, metric debug tăng thành **12.000 samples**, body sau giải nén tăng lên **9MB**, và một nhãn **error_message** có thể dài hàng nghìn byte.

Yêu cầu là tiếp tục theo dõi được các metric quan trọng mà không mở rộng tài nguyên Prometheus một cách không kiểm soát.

### 12.2. Nhiệm vụ 1 — thiết kế trần có headroom

Đề xuất một cấu hình cho job thử nghiệm có:

- **sample_limit=5.000**;
- **label_limit=20**;
- **label_name_length_limit=128**;
- **label_value_length_limit=1024**;
- **body_size_limit=4MB**;
- **scrape_interval=15s**, **scrape_timeout=10s**.

~~~yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 5000
    label_limit: 20
    label_name_length_limit: 128
    label_value_length_limit: 1024
    body_size_limit: 4MB
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
~~~

Hỏi: với payload **12.000 samples**, **9MB**, nhãn error_message quá dài, scrape đạt hay không? **Không đạt.** Không thể chỉ dựa vào một lỗi được báo để khẳng định đã giải quyết mọi vấn đề; cần xác định cả **sample count, body size và label value length**.

### 12.3. Nhiệm vụ 2 — sửa instrumentation trước, không chỉ sửa giới hạn

Bỏ metric debug không cần thiết tại ứng dụng hoặc exporter. Chuyển **error_message** thành mã **error_class** thuộc danh sách hữu hạn, ghi error message chi tiết vào structured logs.

Sau sửa, giả sử endpoint trả:

~~~text
3.200 samples mỗi lần scrape
1,5MB body đã giải nén
Tối đa 12 labels trên một sample
Tên label dài nhất 32 byte
Giá trị label dài nhất 80 byte
~~~

Theo các giới hạn ở nhiệm vụ 1, xét riêng các giá trị này, scrape **đạt**. Vẫn cần kiểm tra endpoint trả HTTP thành công, payload đúng định dạng và hoàn thành trước timeout.

Nếu tạm thời không thể thay đổi exporter, có thể thử **metric_relabel_configs** để bỏ cả metric family debug, nhưng **nếu body vẫn 9MB**, **body_size_limit=4MB** vẫn khiến scrape thất bại. Không nên nâng body_size_limit để che rủi ro mà không đo CPU/RAM/network và xác định nguyên nhân.

### 12.4. Nhiệm vụ 3 — xác minh trên Prometheus

1. Kiểm tra cấu hình với **promtool check config**.
2. Áp dụng cấu hình trên **Prometheus lab/canary** và xác nhận job xuất hiện tại **Status → Targets**.
3. Cho exporter phát payload bình thường, kiểm tra **up=1**.
4. Lần lượt mô phỏng **samples quá trần**, **quá nhiều labels**, **label dài**, **body lớn** và quan sát **up=0** cùng last error.
5. Trả exporter về dữ liệu hợp lệ, xác nhận các scrape tiếp theo thành công; so sánh dữ liệu TSDB để thấy không có bản ghi đầy đủ cho những lần lỗi.
6. Kiểm tra **scrape_samples_scraped** và **scrape_samples_post_metric_relabeling** khi các metric này có sẵn.
7. Kiểm tra **prometheus_tsdb_head_series**, **prometheus_tsdb_head_series_created_total** trong lúc tạo label động để phân biệt sample limit với churn.
8. Kiểm tra Grafana và recording/alerting rules của checkout sau khi áp dụng metric relabeling.
9. Ghi kết quả đo body đã giải nén, số samples, số labels tối đa, headroom và điều kiện rollback vào đề xuất thay đổi.

Không thực hiện thử nghiệm cố ý làm tràn response hoặc tạo millions of series trên Prometheus production. Chỉ dùng môi trường kiểm soát được tài nguyên và có cơ chế dừng exporter/rollback.

### 12.5. Câu hỏi ôn tập

**Câu 1.** Một target trả 7.000 samples, sau metric_relabel_configs còn 4.000, sample_limit=5.000. Xét riêng sample_limit, kết quả thế nào?

**Đáp án:** Không vượt, vì sample_limit được xét sau metric relabeling. Nhưng scrape vẫn có thể thất bại vì body_size_limit, nhãn quá dài, timeout hoặc lỗi khác.

**Câu 2.** Một target xuất 100 samples nhưng body 15MB, body_size_limit=8MB. Có được chấp nhận 100 samples không?

**Đáp án:** Không. Body sau giải nén vượt limit sẽ làm **toàn scrape thất bại**, dù số samples nhỏ.

**Câu 3.** Với label_limit=15, có một sample chứa 16 nhãn sau metric relabeling, còn các sample khác chỉ 5 nhãn. Scrape có “bỏ riêng sample có 16 nhãn” không?

**Đáp án:** Không. **Cả lần scrape bị coi là thất bại**.

**Câu 4.** Một sample có 3 nhãn, trong đó request_id thay đổi ở mỗi request. label_limit=20 có giải quyết cardinality không?

**Đáp án:** Không. Số nhãn thấp nhưng tập giá trị request_id không giới hạn. Cần bỏ request_id khỏi metric và dùng logs/traces.

**Câu 5.** Có thể đặt metric_relabel_configs drop bớt metric để giảm body_size_limit không?

**Đáp án:** Không. Metric relabeling diễn ra sau khi phản hồi được đọc/parse và **không giảm kích thước body HTTP đã trả**. Phải giảm payload từ nguồn hoặc cấp đủ hạn mức có kiểm soát.

**Câu 6.** Tại sao up=0 không đủ để kết luận ứng dụng chết?

**Đáp án:** Vì HTTP/metrics có thể phản hồi nhưng bị Prometheus từ chối do quá giới hạn hoặc lỗi định dạng; cũng có thể là timeout/network. Cần xem last scrape error.

**Câu 7.** Một Prometheus scrape 100 targets, mỗi target 4.000 samples, sample_limit=5.000. Tổng có vượt sample_limit không?

**Đáp án:** Không theo nghĩa của limit từng target: cả 100 targets có thể đạt. Tổng vẫn lên tới 400.000 samples mỗi chu kỳ, phải kiểm soát năng lực TSDB riêng.

**Câu 8.** Khi một lần scrape vượt limit, Prometheus có xóa lịch sử metric đã lưu trước đó không?

**Đáp án:** Không phải hành vi xóa toàn bộ lịch sử. Lần scrape mới thất bại, không nhập bộ samples hợp lệ của lần đó; TSDB cũ vẫn chịu retention/staleness và query có thể thấy các khoảng trống.

**Câu 9.** Với label_value_length_limit=128, chuỗi UTF-8 có 100 ký tự hiển thị có chắc chắn hợp lệ không?

**Đáp án:** Không. Cần đếm **byte UTF-8**, không chỉ số ký tự.

**Câu 10.** Hai Prometheus HA cùng scrape exporter nhưng một máy up=0, một máy up=1. Trước khi kết luận lỗi network, cần xem gì?

**Đáp án:** So sánh cấu hình limits, metric relabeling, scrape interval/timeout, discovery và last scrape error trên từng máy.

### 12.6. Tiêu chí hoàn thành

Người học được coi là hoàn thành khi:

- Phân biệt đúng **sample_limit**, **label_limit**, **label_name_length_limit**, **label_value_length_limit** và **body_size_limit**.
- Biết **thứ tự metric relabeling** đối với sample/label limits và phân biệt nó với đường nhận body HTTP.
- Có thể giải thích **toàn scrape thất bại**, **up=0** và lý do dữ liệu mới không được nhập một phần.
- Viết và kiểm tra cấu hình job có giới hạn hợp lý, tính headroom và alert trước ngưỡng.
- Dùng **Status → Targets**, scrape metrics và TSDB metrics để phân biệt lỗi giới hạn với lỗi network, timeout và lỗi exporter.
- Nhận ra **giới hạn trên một target không tương đương ngân sách cardinality toàn TSDB**.
- Thực hiện được kế hoạch **sửa từ nguồn, canary, xác minh và rollback** thay vì tăng limits mù quáng.

## Ghi nhớ

- **sample_limit** xét số samples **sau metric relabeling** của **một target trong một lần scrape**; vượt trần khiến **cả lần scrape thất bại**.
- **label_limit**, **label_name_length_limit**, **label_value_length_limit** kiểm tra bộ nhãn sample sau metric relabeling; một sample vi phạm có thể làm cả scrape thất bại.
- **body_size_limit** kiểm tra **HTTP response body sau giải nén**; không thể giảm body đã truyền bằng metric relabeling.
- **up=0** có thể do vượt limits dù endpoint vẫn HTTP 200. Phải xem **last scrape error** và telemetry để xác định nguyên nhân.
- **Không lưu phần samples “đầu tiên” khi vượt limit**; dữ liệu của lần scrape lỗi không nên được dùng như bộ quan sát đầy đủ.
- **Limits không thay thế cardinality budget**: nhiều targets, labels động, churn và native histogram sample size vẫn tạo tải lớn.
- **Đặt ngưỡng từ baseline và peak**, theo dõi trước khi vượt; ưu tiên sửa instrumentation/exporter, kiểm thử canary và giữ đường rollback.

## Tài liệu tham khảo

1. [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape_configs, sample_limit, label_limit, label_name_length_limit, label_value_length_limit, body_size_limit và timeout.
2. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ý nghĩa up, scrape_duration_seconds và các metrics tự sinh trong scrape.
3. [Prometheus – Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): thứ tự, các thao tác drop/keep/replace và giới hạn phạm vi relabeling.
4. [Prometheus – Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/): thiết kế metrics để tránh tải/cardinality không cần thiết.
5. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): quy ước labels, metric names, đơn vị và nhãn có cardinality hữu hạn.
6. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention và ước lượng nhu cầu lưu trữ.
7. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase và diễn giải dữ liệu khi có khoảng trống.
8. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): thiết kế cảnh báo trên up, thời gian for và xử lý mất khả năng scrape.
