# on và ignoring để xác định nhãn tham gia ghép

PromQL không chỉ đọc từng metric riêng lẻ. Khi tính **tỷ lệ lỗi**, **tỷ lệ sử dụng so với giới hạn**, hoặc ghép một metric với metadata của workload, Prometheus cần phối hợp **hai instant vectors**. Điều khó nhất không phải dấu chia hay dấu nhân, mà là **xác định series bên trái nào được phép ghép với series bên phải nào**.

Hai từ khóa **on(...)** và **ignoring(...)** cho phép chỉ định **những nhãn được dùng để tìm cặp ghép**. Nếu lựa chọn sai, biểu thức có thể trả **vector rỗng**, âm thầm mất một số series, ghép lẫn môi trường, hoặc báo lỗi **many-to-many matching not allowed**. Một truy vấn trông hợp lý về phép toán có thể đưa kết quả sai vào Grafana, recording rule hay cảnh báo.

Bài thuộc chương **Ghép vector** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Phạm vi học tập nối với hoạt động scrape, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana và xử lý hiệu năng/cardinality. Trọng tâm là **on và ignoring để xác định nhãn tham gia ghép**; các phần về **group_left**, **group_right** và toán tử tập hợp được giới thiệu ở mức cần thiết để tránh những kết hợp sai.

**Sau bài này, bạn có thể:**

1. Phân biệt ghép vector-vector với vector-scalar và với phép tổng hợp **sum by(...)**.
2. Dự đoán cặp ghép mặc định theo tập nhãn, rồi sửa đúng bằng **on(label1, label2)** hoặc **ignoring(label3)**.
3. Giải thích vì sao số lượng phần tử và cardinality mỗi khóa quyết định ghép **one-to-one** hay **many-to-one**.
4. Hiểu **không tìm được cặp ghép** khác với “giá trị bằng 0”, kể cả khi dùng phép so sánh **bool**.
5. Viết và kiểm chứng truy vấn **error ratio**, **resource usage/limit**, metadata joins, alerting/recording rules an toàn.

## 1. Ghép vector là gì và khi nào Prometheus cần nó?

### 1.1. Một instant vector có thể chứa nhiều series

Ví dụ một metric đã tính tốc độ request:

~~~text
http_requests:rate5m{service="checkout",instance="checkout-a",environment="production",method="GET"}  12
http_requests:rate5m{service="checkout",instance="checkout-a",environment="production",method="POST"}  6
http_requests:rate5m{service="checkout",instance="checkout-b",environment="production",method="GET"}  18
http_requests:rate5m{service="checkout",instance="checkout-b",environment="production",method="POST"}  4
http_requests:rate5m{service="payments",instance="payments-a",environment="production",method="GET"}  20
~~~

Đây là **năm series khác nhau**, dù metric name giống nhau. Tên metric và toàn bộ tập nhãn xác định series trong TSDB. Ở thời điểm đánh giá, một instant-vector selector trả mỗi series một sample hiện diện, không tự cộng chúng.

Giả sử một metric khác chứa giới hạn request/giây mong muốn ở từng instance:

~~~text
http_request_limit{service="checkout",instance="checkout-a",environment="production"}  30
http_request_limit{service="checkout",instance="checkout-b",environment="production"}  40
http_request_limit{service="payments",instance="payments-a",environment="production"}  80
~~~

Ta muốn lấy **tốc độ thực tế chia giới hạn**. Nhưng vế trái có nhãn **method**, vế phải **không có**. Prometheus cần biết có được ghép series GET/POST với cùng một giới hạn instance hay không, và nếu có thì điều kiện ghép theo những nhãn nào.

### 1.2. Vector matching xảy ra ở phép toán hai vector

Những toán tử nhị phân giữa hai **instant vectors** có cơ chế tìm cặp ghép, như:

~~~promql
metric_left / metric_right
~~~

~~~promql
metric_left > metric_right
~~~

~~~promql
metric_left and metric_right
~~~

Các toán tử số học **+**, **-**, **\***, **/**, **%**, **^** và so sánh **==**, **!=**, **>**, **<**, **>=**, **<=** dùng matching khi hai toán hạng là vector. Các toán tử tập hợp **and**, **or**, **unless** cũng dùng tập nhãn để quyết định series xuất hiện.

Ngược lại:

~~~promql
http_requests:rate5m * 100
~~~

nhân **mỗi sample của một vector với scalar 100**, **không cần ghép với một vector thứ hai**; không viết **on(...)** trong biểu thức chỉ nhân vector-scalar.

**sum by(...)** cũng không phải vector matching: đó là phép **tổng hợp một vector**, gộp nhiều series thành các nhóm theo nhãn trước hoặc sau phép ghép tùy biểu thức.

### 1.3. Sơ đồ luồng đánh giá

~~~mermaid
flowchart LR
  L["Instant vector trái (LHS)"] --> K["Tạo khóa ghép theo on/ignoring"]
  R["Instant vector phải (RHS)"] --> K
  K --> U{"Khóa ghép và bội số hợp lệ?"}
  U -->|"Một cặp hợp lệ"| O["Tính phép toán, tạo sample kết quả"]
  U -->|"Không có cặp"| N["Bỏ phần tử không ghép khỏi kết quả mặc định"]
  U -->|"Bội số không hợp lệ"| E["Lỗi matching: many-to-many / non-unique"]
~~~

Tất cả quyết định này xảy ra **tại một thời điểm đánh giá**. Khi Grafana vẽ graph, hệ thống thực hiện nhiều lần đánh giá ở các timestamps khác nhau. Hai series có thể ghép được lúc này nhưng **không ghép được lúc khác** do discovery thay đổi, scrape lỗi, staleness hoặc thay đổi labels.

## 2. Bộ dữ liệu mẫu để suy luận khóa ghép

Ta dùng hai metrics tưởng tượng, mỗi metric là một **instant vector** tại cùng timestamp. Giá trị đều là **float** và được quy ước đơn vị rõ ràng.

### 2.1. Vector bên trái: số lỗi/giây

| ID | service | instance | environment | method | status | Giá trị |
|---|---|---|---|---|---|---:|
| L1 | checkout | checkout-a | production | GET | 500 | **2** |
| L2 | checkout | checkout-b | production | GET | 500 | **3** |
| L3 | checkout | checkout-a | production | POST | 500 | **1** |
| L4 | payments | payments-a | production | GET | 500 | **4** |
| L5 | checkout | checkout-stage-a | staging | GET | 500 | **1** |

Tất cả L1–L5 có tên metric giả định **http_errors:rate5m**. Chúng biểu diễn tốc độ HTTP 500 theo **service, instance, environment, method, status**.

### 2.2. Vector bên phải: số requests/giây

| ID | service | instance | environment | method | Nhãn status? | Giá trị |
|---|---|---|---|---|---|---:|
| R1 | checkout | checkout-a | production | GET | Không có | **40** |
| R2 | checkout | checkout-b | production | GET | Không có | **60** |
| R3 | checkout | checkout-a | production | POST | Không có | **20** |
| R4 | payments | payments-a | production | GET | Không có | **80** |
| R5 | checkout | checkout-stage-a | staging | GET | Không có | **10** |
| R6 | checkout | checkout-b | production | POST | Không có | **30** |

Tất cả R1–R6 mang tên metric **http_requests:rate5m**. Các giá trị là tốc độ requests theo cùng service/instance/environment/method nhưng **không có nhãn status**.

Cần tính tỷ lệ lỗi 500:

\[
\text{tỷ lệ lỗi}=\frac{\text{lỗi 500 trên giây}}{\text{tổng requests trên giây}}
\]

Theo từng instance/method, các cặp hợp lý là L1/R1, L2/R2, L3/R3, L4/R4, L5/R5. **R6 không có LHS** vì không có series lỗi checkout-b POST tại thời điểm này.

### 2.3. Kết quả kỳ vọng nếu matching đúng

| Cặp | Phép chia | Tỷ lệ |
|---|---|---:|
| L1 / R1 | 2 / 40 | **0,05 (5%)** |
| L2 / R2 | 3 / 60 | **0,05 (5%)** |
| L3 / R3 | 1 / 20 | **0,05 (5%)** |
| L4 / R4 | 4 / 80 | **0,05 (5%)** |
| L5 / R5 | 1 / 10 | **0,1 (10%)** |
| Không có LHS / R6 | Không có cặp | **Không sinh sample từ phép chia mặc định** |

**Cảnh báo:** bảng không nói R6 có tỷ lệ lỗi 0%. Nó chỉ nói metric lỗi LHS không có series tương ứng. Có thể do chưa có lỗi nên Counter chưa khởi tạo, hoặc mất dữ liệu vì lỗi instrumentation/scrape; kết luận cần thông tin nguồn.

## 3. Mặc định: so khớp toàn bộ tập nhãn thông thường

### 3.1. Matching mặc định

Câu sau cố chia hai instant vectors:

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

Ở dạng matching một-một mặc định, Prometheus so **toàn bộ các nhãn thông thường** của hai series, **không dùng tên metric khác nhau làm điều kiện bắt buộc**. Trong bảng mẫu, L1 có **status="500"** nhưng R1 **không có status**. Vì thế hai tập nhãn không giống nhau và **không ghép**.

Kết quả có thể **rỗng**, dù cả hai vector riêng lẻ đều có samples. Đó không phải bằng chứng tốc độ lỗi hoặc tốc độ request bằng 0.

### 3.2. Kiểm chứng hai bên trước khi sửa query

Chạy:

~~~promql
http_errors:rate5m
~~~

và:

~~~promql
http_requests:rate5m
~~~

Quan sát từng bộ nhãn. Nếu bên trái và bên phải chỉ lệch **status**, đó là dấu hiệu cân nhắc **ignoring(status)**. Nếu chúng có nhiều nhãn khác nhau, hoặc muốn định nghĩa một tập khóa ổn định, cân nhắc **on(service, instance, environment, method)**.

Đừng thêm **group_left** ngay chỉ vì câu chia không có kết quả: vấn đề có thể chỉ là **khóa ghép không khớp**, chưa liên quan bội số nhiều-một.

### 3.3. Metric name khác nhau không phải nguyên nhân chính

Hai tên metric **http_errors:rate5m** và **http_requests:rate5m** khác nhau nhưng vẫn có thể ghép nếu bộ nhãn dùng để matching giống nhau. Điều kiện định danh tên metric không phải một khóa mặc định của các phép toán vector-vector như người mới thường tưởng.

Các phép toán số học vector-vector thường **bỏ tên metric trong output**. Đừng viết query ghép xong rồi kỳ vọng output còn tên metric ban đầu để Grafana đặt legend; hãy dùng label hoặc recording rule name phù hợp.

## 4. ignoring(...): bỏ một số nhãn khỏi điều kiện ghép

### 4.1. Công thức

~~~promql
<left_vector> / ignoring(status) <right_vector>
~~~

Nghĩa là: **so khớp các nhãn bình thường khác, nhưng bỏ nhãn status ra khỏi khóa ghép**.

Áp dụng lên bộ dữ liệu mẫu:

~~~promql
http_errors:rate5m
/
ignoring(status)
http_requests:rate5m
~~~

Sau khi bỏ qua nhãn status ở LHS, mỗi series L1–L5 có một đối tác R1–R5 tương ứng theo **service, instance, environment, method**. Kết quả lần lượt **0,05; 0,05; 0,05; 0,05; 0,1**.

Nếu viết một dòng, cách sau cũng hợp lệ:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

### 4.2. Khóa ghép nhìn như thế nào?

Với L1 và R1:

~~~text
L1 labels:
  service=checkout
  instance=checkout-a
  environment=production
  method=GET
  status=500

R1 labels:
  service=checkout
  instance=checkout-a
  environment=production
  method=GET

ignoring(status) -> khóa của cả hai:
  (service=checkout, instance=checkout-a, environment=production, method=GET)
~~~

L2/R2 và các cặp khác cũng tương tự.

**ignoring(status) không có nghĩa xóa nhãn status khỏi TSDB hoặc sửa metric đầu vào**. Nó chỉ thay đổi cách xét nhãn **trong phép toán hiện tại**. Với phép toán số học một-một, bộ nhãn kết quả thường là các nhãn dùng để nhóm ghép; nhãn được bỏ qua không tự trở thành một dimension kết quả riêng.

### 4.3. Khi ignoring(status) không đủ

Giả sử RHS được bổ sung nhãn **scrape_cluster="central"**, trong khi LHS không có. Nếu query vẫn là:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

thì hai bên **còn khác scrape_cluster**, nên không match. Có thể bổ sung nhãn này vào ignoring:

~~~promql
http_errors:rate5m
/
ignoring(status, scrape_cluster)
http_requests:rate5m
~~~

Nhưng đó chỉ đúng nếu việc bỏ scrape_cluster **không làm ghép lẫn những hệ thống thực sự khác nhau**. Nếu scrape_cluster phân biệt production clusters hoặc tenants, bỏ nó có thể làm kết quả sai hoặc gây lỗi many-to-many.

Một giải pháp rõ hợp đồng dữ liệu hơn có thể là **on(service, instance, environment, method)**, miễn khóa này đủ duy nhất và không làm lẫn các cluster.

### 4.4. ignoring không phải phép tổng hợp

Nếu LHS có:

~~~text
http_errors:rate5m{service="checkout",instance="a",method="GET",status="500"} 2
http_errors:rate5m{service="checkout",instance="a",method="GET",status="503"} 3
~~~

và RHS:

~~~text
http_requests:rate5m{service="checkout",instance="a",method="GET"} 100
~~~

thì dùng **ignoring(status)** làm cho **hai series LHS có cùng khóa**, trong khi RHS chỉ có một. Phép toán **một-một mặc định** sẽ **báo lỗi duplicate/matching không duy nhất**, không tự cộng 2+3 thành 5.

Để tính tổng error ratio, trước hết aggregate LHS:

~~~promql
sum by (service, instance, method) (
  http_errors:rate5m
)
/
on(service, instance, method)
http_requests:rate5m
~~~

Giả định environment và các nhãn phân biệt cluster không cần giữ trong ví dụ ba nhãn trên. Trong production nên giữ các khóa cách ly **cluster/environment/tenant** cần thiết. Nếu muốn **tỷ lệ của từng status riêng**, dùng **group_left** có kiểm soát như mục 7.

**Ghi nhớ:** **ignoring bỏ nhãn khỏi khóa ghép, không gộp hai series về một sample.** Gộp giá trị là trách nhiệm của các phép aggregation như **sum by(...)**.

## 5. on(...): chỉ dùng những nhãn được nêu làm khóa ghép

### 5.1. Công thức

~~~promql
<left_vector> / on(service, instance, environment, method) <right_vector>
~~~

**on(...)** là cách khai báo **tập nhãn được phép tham gia matching**. Những nhãn không có trong danh sách không được dùng để quyết định hai series có ghép với nhau hay không.

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

Với L1–L5 và R1–R6, kết quả giống ví dụ **ignoring(status)**: năm tỷ lệ **0,05; 0,05; 0,05; 0,05; 0,1**.

Điểm khác là **on** cố định hợp đồng khóa ghép gồm đúng **service, instance, environment, method**. Nếu sau này xuất hiện nhãn **scrape_cluster** chỉ ở một bên, query vẫn dùng các nhãn đã nêu; nhưng nếu scrape_cluster thực sự phân biệt hai nguồn có cùng service/instance, query có thể ghép sai hoặc gây duplicate.

### 5.2. on và ignoring có thể cho kết quả giống nhau nhưng không luôn tương đương

Với tập nhãn chuẩn đang có:

~~~promql
http_errors:rate5m / ignoring(status) http_requests:rate5m
~~~

và:

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

đều ghép những series có service/instance/environment/method bằng nhau và bỏ qua status khác biệt.

Nhưng chúng khác khi **schema nhãn thay đổi**:

| Sự thay đổi | **ignoring(status)** | **on(service,instance,environment,method)** |
|---|---|---|
| RHS có thêm nhãn **exporter="a"** | exporter vẫn tham gia matching và có thể không ghép | exporter không tham gia matching |
| Cả hai thêm nhãn **cluster** khác nhau | cluster vẫn tham gia, tách hai nguồn | cluster không tham gia, có nguy cơ lẫn nguồn |
| LHS thêm nhãn **route** mà RHS không có | route vẫn tham gia, có thể mất match | route không tham gia, có thể tạo nhiều LHS cho cùng khóa |
| Nhãn method đổi tên ở RHS thành http_method | method khác/missing → có thể không match | method vắng ở RHS → có thể không match |
| Nhãn zone mới trên cả hai bên có giá trị khác | Khác zone nên không match | zone bị bỏ qua, có thể match nếu khóa khác trùng |

**Không có lựa chọn nào luôn an toàn hơn trong mọi hệ thống.** **on** giúp nêu khóa quan hệ rõ ràng và tránh các nhãn phụ không cần thiết ảnh hưởng matching, nhưng yêu cầu bảo đảm khóa đó **duy nhất và không làm lẫn tenants/regions/clusters**. **ignoring** phù hợp khi biết chính xác một hoặc vài nhãn phải bỏ, còn những nhãn khác vẫn phải khớp.

### 5.3. Cảnh báo khi on khóa quá hẹp

Giả sử có ba series:

~~~text
left_metric{service="checkout",instance="a",environment="production"}  2
left_metric{service="checkout",instance="b",environment="production"}  3
right_metric{service="checkout",instance="a",environment="production"} 20
right_metric{service="checkout",instance="b",environment="production"} 30
~~~

Câu sau quá hẹp:

~~~promql
left_metric / on(service) right_metric
~~~

Vì cả **hai LHS** và **hai RHS** cùng có service="checkout", một khóa **service** tương ứng nhiều series ở cả hai vế; phép số học vector-vector không thể ghép nhiều-nhiều tùy ý nên sẽ báo lỗi.

Đúng khi mỗi **service + instance + environment** tạo một cặp:

~~~promql
left_metric
/
on(service, instance, environment)
right_metric
~~~

Kết quả là hai tỷ lệ **2/20** và **3/30**.

**Không sửa lỗi này bằng cách tự động thêm group_left**. Trong ví dụ, cả hai vế đều có nhiều series theo **service**, nên **không có bên “one” duy nhất** để group_left/right hợp thức hóa. Phải chọn lại khóa hoặc tổng hợp một/both sides theo ý nghĩa dữ liệu.

### 5.4. on() với danh sách rỗng

PromQL có thể dùng **on()** để ghép mà không xét một nhãn thông thường nào. Khi một vế có đúng một series và vế còn lại cũng một series, điều đó có thể cho phép hai phần tử ghép bất kể labels.

Tuy nhiên nếu các vế có nhiều series, khóa rỗng khiến nhiều phần tử cùng khóa và thường dẫn tới lỗi matching. **Không dùng on() như một wildcard join tất cả với tất cả**; PromQL không cung cấp phép nhân Cartesian tùy ý giữa hai vector theo cách này.

Với bài toán “một tổng dùng làm mẫu số cho mọi series”, đôi khi có thể sử dụng **scalar(...)**, hoặc **group_left** với một vế duy nhất theo điều kiện được thiết kế rõ, nhưng cần bảo đảm ngữ nghĩa và xử lý khi dữ liệu thiếu.

### 5.5. on không thay phép chọn nhãn trong selector

Phân biệt:

~~~promql
http_errors:rate5m{environment="production"}
/
on(service, instance, environment, method)
http_requests:rate5m{environment="production"}
~~~

- **{environment="production"}** là **lọc dữ liệu đầu vào**, bỏ mọi series không thuộc production.
- **on(..., environment, ...)** là **chọn khóa để matching**, không tự lọc series thành production.
- **Cả hai đều quan trọng** nếu cùng Prometheus có nhiều environments.

Ví dụ:

~~~promql
http_errors:rate5m / on(service, instance, method) http_requests:rate5m
~~~

có thể ghép lẫn staging với production nếu service/instance/method trùng tên giữa môi trường. Dù trước mắt không phát sinh lỗi duplicate, đây vẫn là nguy cơ sai nghiệp vụ.

## 6. So sánh on và ignoring qua các câu hỏi thực tế

### 6.1. Quy trình chọn từ khóa phù hợp

Trước khi viết, trả lời:

1. **Đơn vị của mỗi series là gì?** Request rate per instance, error rate per status, CPU usage per container hay quota per namespace?
2. **Đơn vị của kết quả cần là gì?** Per service, per instance, per route hay per cluster?
3. **Nhãn nào định danh duy nhất thực thể chung giữa hai vế?** Cluster, namespace, pod, container, instance, service, method?
4. **Nhãn nào chỉ là phân loại phụ trên một bên?** status, code, version, exporter, route?
5. **Mỗi khóa xuất hiện bao nhiêu lần ở LHS/RHS?** Một-một, nhiều-một, một-nhiều hay nhiều-nhiều?
6. **Có ngữ nghĩa cách ly dữ liệu không?** Không bỏ cluster/tenant/environment chỉ vì tên service giống nhau.
7. **Các nhãn output còn đủ để alert, group và lập dashboard không?**

### 6.2. Bảng quyết định

| Tình huống | Lựa chọn thường phù hợp | Điều kiện |
|---|---|---|
| Hai vectors chỉ khác nhãn **status** ở một bên | **ignoring(status)** | Sau bỏ status, khóa còn lại phải duy nhất mỗi bên |
| Muốn ghép trên **namespace, pod** mà metrics có các labels phụ khác | **on(namespace, pod)** | Pod cần được phân biệt thêm bằng cluster nếu nhiều cluster |
| Muốn ghép qua **service, environment, method** | **on(service, environment, method)** | Cần tổng hợp hoặc thêm instance nếu còn nhiều series |
| Một vế có thêm **route** với nhiều routes, RHS là một mẫu số theo service | **on(service) group_left** | RHS phải duy nhất mỗi service; giữ các nhãn cách ly cần thiết |
| Hai bên đều nhiều series cho cùng service, không có khóa phân biệt | **Aggregate hoặc sửa instrumentation** | group_left/right không cho phép many-to-many tùy ý |
| Chỉ muốn giữ LHS nếu RHS tồn tại | **and on(...)** | Toán tử tập hợp, không nhân/chia values |
| Không muốn giữ LHS nếu RHS tồn tại | **unless on(...)** | Anti-join theo sự hiện diện, không đếm matching pairs |

### 6.3. Khóa ghép phải phản ánh đúng thực thể

Câu hỏi **“CPU usage của container so với CPU limit của cùng container”** thường cần khóa:

~~~text
cluster, namespace, pod, container
~~~

Không đủ nếu chỉ dùng **pod** khi hai namespaces có cùng tên pod; cũng không đủ nếu metric nguồn bị trộn từ hai clusters.

Ví dụ minh họa giả định hai vector đã được tổng hợp hợp lệ, **mỗi container đúng một sample**:

~~~promql
container:cpu_usage_cores:rate5m
/
on(cluster, namespace, pod, container)
container:cpu_limit_cores
~~~

Kết quả là tỷ lệ CPU đang sử dụng so với limit của từng container. Trên hệ thống thật, metric limit có thể được thu từ kube-state-metrics với nhãn và tên metric khác; phải xác nhận dữ liệu/đơn vị đều là **cores** và khóa ghép đủ duy nhất.

### 6.4. Một nhãn vừa có mặt nhưng khác ngữ nghĩa

Giả sử LHS dùng **instance** để chỉ application endpoint, RHS dùng **instance** để chỉ kube-state-metrics scrape endpoint. Dù cùng tên **instance**, chúng **không cùng đại diện thực thể**. Dùng **ignoring(status)** rồi vẫn giữ instance trong khóa sẽ khiến hai vế không match.

**Không khắc phục bằng cách bỏ instance vô điều kiện**. Cần xác định nhãn chung như cluster/namespace/pod, aggregate và chuẩn hóa nhãn nếu cần. **Tên nhãn giống nhau không đảm bảo cùng ngữ nghĩa**; tên nhãn khác nhau cũng không có phép tự động chuyển đổi giữa chúng.

## 7. Many-to-one và group_left/group_right: khi on/ignoring chưa đủ

### 7.1. Tại sao on/ignoring không đủ để fan-out?

Xét dữ liệu:

~~~text
http_requests:rate5m{service="checkout",instance="a",method="GET"}   12
http_requests:rate5m{service="checkout",instance="a",method="POST"}   6

http_request_limit{service="checkout",instance="a"}                 30
~~~

Cả GET và POST chia sẻ **cùng một giới hạn instance=30**. Nếu dùng:

~~~promql
http_requests:rate5m
/
on(service, instance)
http_request_limit
~~~

có **hai LHS** cùng khóa và **một RHS**. Phép toán một-một mặc định không hợp lệ, có thể báo **multiple matches for labels** hoặc cần khai báo group modifier.

Khi đó dùng:

~~~promql
http_requests:rate5m
/
on(service, instance)
group_left
http_request_limit
~~~

**group_left** nghĩa là **LHS là bên nhiều, RHS là bên một**. Mỗi request rate GET/POST được chia cho cùng limit=30:

| method | Rate | Limit | Kết quả |
|---|---:|---:|---:|
| GET | 12 | 30 | **0,4** |
| POST | 6 | 30 | **0,2** |

**Đây là các tỷ lệ từng method so với cùng limit**, không phải tổng mức sử dụng của toàn instance. Nếu limit là quota chung cho cả instance, tỷ lệ tổng đúng phải là **(12+6)/30=0,6**; có thể aggregate theo instance trước.

### 7.2. Lựa chọn tốt hơn khi muốn đúng một tỷ lệ theo instance

~~~promql
sum by (service, instance) (
  http_requests:rate5m
)
/
on(service, instance)
http_request_limit
~~~

Giả sử RHS duy nhất theo service/instance, LHS sau **sum by** cũng duy nhất, nên không cần group_left. Kết quả instance a là **0,6**.

**Trước khi thêm group_left để chữa lỗi, hãy hỏi liệu use case thực sự cần nhiều series đầu ra hay chỉ cần một series tổng hợp.** Nếu kết quả cần một ratio per instance, aggregate trước thường dễ hiểu và ít series hơn.

### 7.3. group_left có thể sao chép nhãn từ bên một

Giả sử RHS chứa nhãn **team**:

~~~text
http_request_limit{service="checkout",instance="a",team="web"} 30
~~~

và LHS chỉ có service/instance/method, có thể viết:

~~~promql
http_requests:rate5m
/
on(service, instance)
group_left(team)
http_request_limit
~~~

Kết quả giữ nhãn từ nhiều series LHS, đồng thời **sao chép team từ RHS** theo danh sách trong group_left. Nhãn **team** là metadata **không dùng để matching** ở query này; query vẫn phải bảo đảm chỉ có **một RHS duy nhất mỗi service+instance**.

Khi đang dùng **on(...)**, không đặt cùng một nhãn vào cả danh sách khóa **on** và danh sách labels cần sao chép của **group_left**. Chọn đúng vai trò **nhãn ghép** và **nhãn mang theo**.

### 7.4. group_right cho một-nhiều ở RHS

Nếu **LHS** có đúng một sample theo khóa còn **RHS** có nhiều samples khác nhau theo method, dạng có thể dùng là:

~~~promql
http_request_limit
*
on(service, instance)
group_right
http_requests:rate5m
~~~

**group_right** nghĩa là **RHS là bên nhiều**, LHS là bên một. Mỗi phần tử RHS ghép với một giới hạn LHS. Tuy nhiên phép nhân ở đây tạo đơn vị **limit × request rate**, không phải một chỉ số hữu ích nếu không có nhu cầu cụ thể.

Nếu cần **chia request rate cho limit**, thứ tự tự nhiên là đặt **request rate bên trái** và **limit bên phải**, rồi dùng **group_left** như mục 7.1. **Không đảo thứ tự phép chia chỉ để dùng group_right**, vì a/b khác b/a.

### 7.5. Group modifier không cứu được many-to-many

Giả sử cả hai vector đều có nhiều samples cùng khóa **service="checkout"**:

~~~text
LHS: {service="checkout",instance="a"} 10
LHS: {service="checkout",instance="b"} 20

RHS: {service="checkout",zone="vn-a"} 30
RHS: {service="checkout",zone="vn-b"} 40
~~~

Dùng:

~~~promql
left_metric / on(service) group_left right_metric
~~~

vẫn lỗi vì RHS **không duy nhất theo service**. Dùng group_right cũng lỗi vì LHS không duy nhất. Không có phép chia số học tổng quát 2×2 được thực thi tự động trong PromQL matching.

Cách sửa tùy mục tiêu:

- Nếu muốn **tổng LHS/tổng RHS theo service**, aggregate mỗi bên bằng **sum by(service)** trước.
- Nếu muốn so đúng từng instance-zone, cần **mối quan hệ instance↔zone** rõ ràng từ labels/metadata, không suy đoán.
- Nếu một bên vốn phải là một sample per service, sửa instrumentation hoặc xử lý duplicates trước khi ghép.
- Nếu muốn map nhiều-to-many nghiệp vụ, mô hình hóa dữ liệu ở hệ thống khác; PromQL không phải SQL join tổng quát.

### 7.6. Group modifiers có phạm vi áp dụng

**group_left** và **group_right** được dùng cho các nhóm toán tử **số học, so sánh và một số phép toán nhị phân khác có vector matching** theo tài liệu; chúng **không dùng với set operators and/or/unless**. Các toán tử tập hợp đã xử lý việc nhiều series cùng một khóa theo **ngữ nghĩa hiện diện của tập hợp**, không cần group modifier.

## 8. Bội số khóa ghép: kiểm tra bằng count trước khi sửa biểu thức

### 8.1. Một-một, nhiều-một, nhiều-nhiều

| Số LHS/khóa | Số RHS/khóa | Trường hợp | Hướng xử lý |
|---:|---:|---|---|
| 1 | 1 | **One-to-one** | on/ignoring có thể đủ |
| 2+ | 1 | **Many-to-one** | group_left nếu cần giữ nhiều LHS; hoặc aggregate LHS |
| 1 | 2+ | **One-to-many** | group_right nếu cần giữ nhiều RHS; hoặc aggregate RHS |
| 2+ | 2+ | **Many-to-many** | Không ghép số học trực tiếp; thay khóa/mô hình/tổng hợp |
| 1 | 0 | **No match** | Bị loại khỏi kết quả số học/so sánh mặc định |
| 0 | 1 | **No match** | Bị loại khỏi kết quả số học/so sánh mặc định |

Quan trọng: **one-to-one không có nghĩa hai vector phải có cùng số series**, chỉ có nghĩa **không có nhiều hơn một phần tử cùng khóa trên mỗi bên**. Một số khóa có thể chỉ tồn tại ở một bên và bị bỏ theo ngữ nghĩa no-match.

### 8.2. Phát hiện khóa trùng bằng count by

Nếu muốn match theo service/instance/environment/method, chạy riêng:

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
)
~~~

~~~promql
count by (service, instance, environment, method) (
  http_requests:rate5m
)
~~~

Với bảng L1–L5 và R1–R6, mỗi khóa xuất hiện đúng một lần trên mỗi bên, phù hợp **one-to-one**.

Nếu LHS có nhiều status cho cùng service/instance/method:

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
) > 1
~~~

sẽ hiển thị những khóa có **nhiều LHS**, là bằng chứng phải aggregate hoặc xác định many-to-one trước khi ghép.

Tương tự kiểm tra duplicates RHS. **count by** dùng đúng tập nhãn dự định trong **on(...)**; nếu dùng **ignoring(status)**, hãy liệt kê mọi khóa còn lại có ý nghĩa, kể cả cluster/tenant, thay vì chỉ đếm theo service và đưa ra kết luận quá chung.

### 8.3. Ví dụ chạy count để phát hiện sai khóa

Giả sử RHS vốn phải có một sample per service nhưng thực tế có một per cluster:

~~~text
http_request_limit{service="checkout",cluster="cluster-a"} 30
http_request_limit{service="checkout",cluster="cluster-b"} 40
~~~

Query:

~~~promql
count by (service) (
  http_request_limit
)
~~~

trả **{service="checkout"} 2**.

Do đó query dùng **on(service)** không đủ duy nhất. Nếu hai clusters có ý nghĩa khác nhau, phải match theo **on(service,cluster)**, đồng thời chắc chắn LHS cũng có nhãn cluster thật. **sum by(service)** ở RHS sẽ tạo một sample nhưng có thể cộng nhầm hai hạn mức thuộc hai cụm; thay đổi khóa an toàn hơn việc aggregate tùy tiện.

### 8.4. Bài toán labels vắng

Khi chọn khóa:

~~~promql
on(cluster, namespace, pod)
~~~

nếu một series **thiếu cluster**, giá trị khóa cho dimension đó không có nhãn. Hai series từ hai nguồn khác nhau cùng thiếu cluster nhưng trùng namespace/pod có thể vẫn có cùng khóa.

**Đưa một tên label vào on không tự điền giá trị nhãn đang thiếu.** Cần đảm bảo dữ liệu phía hai vector đều instrument/được relabel đúng và có nhãn phân biệt nguồn. Nếu upstream đã mất nhãn cluster, query không thể suy ra cluster thật từ tên pod.

### 8.5. Đếm khóa không thay kiểm tra semantics

Một khóa có duy nhất một sample mỗi bên **không chứng minh phép ghép đúng**. Ví dụ cùng **instance="a"** ở hai systems khác nhau, nhưng một bên đo CPU usage còn bên kia đo quota của một tổ chức khác: PromQL có thể trả số hợp lệ mà sai thực tế.

Phải xác minh **đơn vị**, **định nghĩa nhãn**, **vị trí scrape**, **nguồn metrics**, **tenant/cluster** và **ý nghĩa dữ liệu** trước khi coi phép chia là một tỷ lệ vận hành hợp lệ.

## 9. on/ignoring trong phép so sánh: lọc hay trả 0/1?

Phép so sánh **==**, **!=**, **>**, **>=**, **<**, **<=** có thể ghép hai instant vectors theo **on** hoặc **ignoring**. Mặc định, toán tử so sánh **lọc những cặp có điều kiện đúng**, không trả Boolean 0/1. Modifier **bool** thay đổi cách trả giá trị **cho các cặp ghép được**, nhưng không tự sinh kết quả cho khóa thiếu một bên.

### 9.1. Không có bool: lọc và giữ giá trị vế trái

Muốn xem cặp instance/method nào có lỗi HTTP 500 vượt 5% request rate:

~~~promql
http_errors:rate5m
> on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

Đối chiếu L1–L5 và R1–R6:

| Cặp | Lỗi/giây | 5% tổng/giây | Điều kiện > | Kết quả |
|---|---:|---:|---|---|
| L1/R1 | 2 | 2 | Sai | Không có |
| L2/R2 | 3 | 3 | Sai | Không có |
| L3/R3 | 1 | 1 | Sai | Không có |
| L4/R4 | 4 | 4 | Sai | Không có |
| L5/R5 | 1 | 0,5 | Đúng | **Có, giữ giá trị LHS=1** |
| R6 thiếu LHS | – | 1,5 | Không ghép | Không có |

Giá trị 1 của L5 là **một lỗi/giây**, không phải kiểu Boolean true được tự tạo. Nếu không có bool, cặp bị so sánh false **biến mất khỏi vector**, khác với giữ giá trị 0.

### 9.2. Có bool: trả 0/1 nhưng chỉ với những cặp đã ghép

~~~promql
http_errors:rate5m
> bool on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

Kết quả:

- L1/R1, L2/R2, L3/R3, L4/R4 ghép được nhưng điều kiện false → **0**.
- L5/R5 ghép được và true → **1**.
- R6 không có LHS → **không có sample**, **không phải 0**.

Dùng **bool** không giải quyết tình huống numerator vắng, scrape lỗi, label mismatch hoặc duplicate matching. **Không có sample không phải số 0**.

Với cảnh báo tỷ lệ lỗi, cách đọc trực tiếp hơn thường là:

~~~promql
(
  http_errors:rate5m
  /
  on(service, instance, environment, method)
  http_requests:rate5m
) > 0.05
~~~

Sau phép chia vector-vector, biểu thức **> 0.05** là so sánh vector với **scalar**, không cần matching giữa hai vectors ở bước cuối. Vẫn cần kiểm tra mẫu số 0 và data availability.

### 9.3. Metric name và nhãn đầu ra

Theo ngữ nghĩa PromQL:

- Phép **số học vector-vector** bỏ **metric name** khỏi output, ngay cả khi ghi **__name__** trong on().
- Phép **so sánh vector-vector không bool** thường giữ metric name của bên trái, ngoại trừ các trường hợp như **on(...)** khiến metric name bị bỏ và **group_right** có quy tắc giữ tên từ bên phải.
- Phép **so sánh có bool** bỏ metric name.
- Những nhãn output phụ thuộc vào matching/grouping và loại toán tử. Không giả định kết quả sau phép chia còn nhãn **status** đã bị bỏ khỏi khóa one-to-one.

Nên kiểm tra output labelset trong Prometheus UI/API, nhất là khi dùng cho Grafana legend và Alertmanager routing. Recording rule đặt lại metric name qua **record:** nhưng không tự phục hồi các labels đã bị mất trong biểu thức.

### 9.4. bool không dùng cho toán tử tập hợp

~~~promql
left_metric and bool on(service) right_metric
~~~

không phải cú pháp đúng: **bool chỉ áp dụng cho phép so sánh**, không biến and/or/unless thành điều kiện Boolean giá trị. Với set operators, PromQL quyết định theo **sự hiện diện của phần tử** như mục kế tiếp.

## 10. and, or, unless dùng khóa ghép nhưng không tính toán giá trị số

Ba toán tử **and**, **or**, **unless** cũng ghép hai instant vectors theo labels, và có thể dùng **on/ignoring**. Tuy nhiên chúng làm việc theo **tính có mặt của series**, không phải phép chia hay nhân samples.

### 10.1. and: giữ LHS nếu RHS có phần tử cùng khóa

~~~promql
http_requests:rate5m
and on(service, instance, environment)
service_ready
~~~

Kết quả giữ nguyên các sample LHS khi tìm được ít nhất một sample service_ready có cùng khóa. **Không cần RHS bằng 1** để được coi là tồn tại: RHS có giá trị 0 vẫn là một phần tử hiện diện.

Nếu muốn chỉ giữ khi readiness=1:

~~~promql
http_requests:rate5m
and on(service, instance, environment)
(service_ready == 1)
~~~

So sánh **== 1** không có bool làm các sample 0 bị lọc khỏi RHS trước khi áp dụng and.

### 10.2. unless: giữ LHS khi không tìm thấy khóa ở RHS

~~~promql
http_requests:rate5m
unless on(service, instance, environment)
(service_ready == 0)
~~~

Query giữ các LHS không có RHS bị đánh dấu readiness=0. **Không nên suy ra mọi series được giữ đều khỏe**: nếu metric readiness bị thiếu, không có phần tử RHS để loại LHS. Khi sử dụng cho alerting, phải kiểm tra cả absence/scrape health.

### 10.3. or: kết hợp các phần tử không trùng khóa

~~~promql
left_metric or on(service, instance) right_metric
~~~

Kết quả giữ các phần tử LHS và thêm những phần tử RHS có khóa chưa xuất hiện bên trái. Khi trùng khóa, phần tử bên trái được ưu tiên.

**or không cộng hai giá trị số**. Nếu LHS và RHS đo hai loại metric khác đơn vị, hợp nhất chúng rồi đặt một legend chung có thể dẫn tới diễn giải sai. Zero-fill bằng **or vector(0)** chỉ có ý nghĩa khi absence được xác định rõ, không nên dùng mặc định để che sự cố scrape.

### 10.4. Set operators chấp nhận nhiều series cùng khóa

Ví dụ:

~~~text
errors_rate{service="checkout",instance="a",status="500"}  2
errors_rate{service="checkout",instance="a",status="503"}  3
requests_rate{service="checkout",instance="a",method="GET"} 40
requests_rate{service="checkout",instance="a",method="POST"} 20
~~~

Câu:

~~~promql
errors_rate and on(service, instance) requests_rate
~~~

giữ **cả hai series errors_rate**, vì có RHS cùng service/instance. **Không báo lỗi many-to-many** theo cách phép chia số học sẽ báo lỗi: đây chỉ là kiểm tra sự hiện diện.

Không kết hợp **group_left/group_right** với **and/or/unless**; group modifiers chỉ dành cho những toán tử được hỗ trợ như số học/so sánh.

### 10.5. Không bỏ khóa cách ly dữ liệu

Một truy vấn:

~~~promql
target_probe_success and on(service) up
~~~

có thể giữ một probe của cluster A chỉ vì có metric **up** của cluster B cùng service. Nếu hai nguồn có labels giống semantics, cân nhắc:

~~~promql
target_probe_success and on(cluster, environment, service) up
~~~

Đây vẫn chỉ là ví dụ: metric **up** có thể thuộc exporter chứ không phải đích được probe. Phải kiểm tra ngữ nghĩa **instance**, **job**, **probe_location** trong pipeline discovery/relabeling.

## 11. Tình huống vận hành: error ratio, CPU limit và metadata join

### 11.1. Tỷ lệ lỗi theo service đã được tổng hợp

Ứng dụng instrument Counter **http_requests_total** với labels như **service, environment, instance, route, method, status_class**. Muốn tỷ lệ HTTP 5xx của từng service trên production trong 5 phút:

~~~promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="production",
      status_class="5xx"
    }[5m]
  )
)
/
on(service, environment)
sum by (service, environment) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
~~~

Ở đây:

1. **rate** tính tốc độ Counter cho từng series trước khi gộp, tránh reset sai khi nhiều replicas.
2. **sum by(service,environment)** tạo một sample cho mỗi service/environment trên từng vế.
3. **on(service,environment)** mô tả khóa ghép rõ ràng.
4. Phép chia trả **error ratio**, không tự nhân 100.

Nếu service không có series 5xx ở tử số, kết quả của service đó có thể **vắng**, không mặc định là 0%. Cần thiết kế khởi tạo Counter/zero-filling có chủ đích và kiểm tra scrape health.

### 11.2. Vì sao không cần ignoring(status_class) ở ví dụ trên?

Sau phép:

~~~promql
sum by (service, environment) (...)
~~~

cả hai vector đầu ra đều chỉ giữ **service** và **environment**. Nhãn **status_class** đã được bỏ khỏi kết quả bởi aggregation. Vì vậy việc dùng:

~~~promql
on(service, environment)
~~~

là tường minh về hợp đồng nhãn; dùng **ignoring(status_class)** ở đây không giải quyết vấn đề nào thêm. **on/ignoring làm việc trên nhãn của hai kết quả trực tiếp tại vị trí phép toán**, không làm việc trên nhãn từng sample nguyên thủy đã bị aggregation loại bỏ trước đó.

### 11.3. CPU utilization so với limit theo container

Giả sử một cụm Kubernetes có metrics đã chuẩn hóa:

- Counter **container_cpu_usage_seconds_total**, tính rate thành **CPU cores đang dùng**.
- Gauge resource limit CPU biểu diễn **cores được cấp**.
- Khóa danh tính container: **cluster, namespace, pod, container**.

Một câu PromQL minh họa:

~~~promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      image!=""
    }[5m]
  )
)
/
on(cluster, namespace, pod, container)
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  }
)
~~~

**Điều kiện:** cả hai metrics tồn tại và có nhãn đúng; tên metric của kube-state-metrics và cách biểu diễn limits có thể khác theo phiên bản. Ví dụ dùng **max** phía limit để bảo đảm một sample per khóa nếu có dữ liệu bị lặp với cùng giá trị; **không dùng max để giấu hai nguồn limit mâu thuẫn** mà không điều tra.

Nếu container không cấu hình CPU limit hoặc metric RHS vắng, sẽ không có đối tác cho phép chia; output có thể thiếu container đó. Nếu limit bằng 0, phép chia có thể thành vô cực/NaN; cần thiết kế lọc và điều kiện hợp lệ trước khi biểu diễn utilization.

### 11.4. Gắn metadata team qua group_left

Một metric metadata có thể được instrument dạng thông tin:

~~~text
service_info{service="checkout",environment="production",team="web",owner="platform"} 1
service_info{service="payments",environment="production",team="payments",owner="billing"} 1
~~~

Metric request rate theo service:

~~~text
service:http_requests:rate5m{service="checkout",environment="production"} 60
service:http_requests:rate5m{service="payments",environment="production"} 80
~~~

Muốn hiển thị thêm team trong Grafana hoặc alerting labels:

~~~promql
service:http_requests:rate5m
*
on(service, environment)
group_left(team)
service_info
~~~

**on(service,environment)** chỉ định khóa. **group_left(team)** mang nhãn team từ RHS sang LHS, miễn RHS **duy nhất** với mỗi service/environment. Vì **service_info** có giá trị 1, phép nhân không đổi tốc độ request.

Nếu service_info có hai owners/teams cùng service/environment, RHS không duy nhất, query sẽ lỗi. Cần xác định metadata nguồn đúng, không dùng group_left như cơ chế chọn ngẫu nhiên một owner.

**Cảnh báo:** nếu service_info tạm mất, metric request rate có thể bị loại khỏi output join dù throughput thực tế vẫn còn. Không nên để một enrichment không thiết yếu làm mất tín hiệu alert quan trọng; có thể tính alert trên metric gốc và dùng metadata theo quy trình khác.

### 11.5. Tránh trung bình của các tỷ lệ có trọng số khác

Ví dụ checkout có 10 lỗi trên 1.000 requests, payments có 5 lỗi trên 10 requests:

~~~text
Checkout error ratio = 10 / 1000 = 1%
Payments error ratio =  5 /   10 = 50%
Trung bình hai ratio = (1% + 50%) / 2 = 25,5%
Ratio mọi requests   = (10 + 5) / (1000 + 10) = ~1,485%
~~~

Dù phép ghép dùng **on(service)** có thể tính per-service ratio chính xác, **avg(per-service ratios)** không tự cho ratio toàn hệ thống. Muốn ratio toàn thể, phải cộng **tử số và mẫu số** cùng tập requests trước khi chia.

### 11.6. Matching trong hệ thống nhiều Prometheus HA

Hai Prometheus HA có thể remote write cùng metric với nhãn **replica** khác nhau:

- **ignoring(replica)** làm hai bản cùng khóa ghép, dễ gây duplicate matching khi bên kia cũng có bản tương ứng.
- **on(service)** còn dễ làm lẫn clusters/tenants có tên service trùng nhau.
- **group_left/right** không phải thuật toán chọn nguồn HA.
- Backend/query layer có cơ chế **HA dedup** phù hợp mới là nơi xử lý bản sao, hoặc phải lọc nguồn có chủ đích.

Không dùng việc bỏ nhãn replica khỏi khóa như một phép khử trùng dữ liệu. **on/ignoring chỉ điều khiển nhãn matching**, không xóa một nguồn replica khỏi TSDB.

## 12. Runbook: kết quả rỗng, lỗi duplicate matching hoặc giá trị sai

### 12.1. Triệu chứng điển hình

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Hai vector có dữ liệu, phép chia trả rỗng | Các labelsets mặc định khác nhau | Chạy riêng LHS/RHS, so sánh nhãn |
| Thêm ignoring(status) vẫn rỗng | Còn nhãn khác biệt, như exporter/cluster | So nhãn ngoài status; cân nhắc on với khóa rõ |
| Thêm on(service) báo duplicate series | Khóa service không duy nhất | **count by(service)** ở từng bên |
| Dùng group_left vẫn lỗi | RHS không duy nhất mỗi khóa | Kiểm tra bên one; sửa khóa hoặc aggregate |
| Tỷ lệ lỗi biến mất khi lỗi về 0 | Metric tử số không được khởi tạo | Kiểm tra Counter 5xx và data availability |
| Query không báo lỗi nhưng ratio vô lý | Ghép sai thực thể giữa tenants/clusters | Rà soát nhãn cách ly và contract metric |
| Output mất nhãn team | on không tự mang metadata RHS | Cần group_left(team) hợp lệ hoặc thêm nhãn từ nguồn |
| Output mất tên metric | Phép số học vector-vector bỏ metric name | Dùng recording rule name/legend hợp lý |
| Phép so sánh bool không cho 0 với một instance | Cặp không match chứ không phải false | Kiểm tra sự hiện diện của cả hai vế |
| and giữ cả series khi RHS có giá trị 0 | and xét sự hiện diện, không xét giá trị | Lọc RHS bằng **== 1** trước |
| Query vừa sửa on chạy chậm hoặc mất groups | Khóa rộng/quá hẹp, nhiều series hoặc churn | Kiểm tra cardinality đầu vào/khóa |
| Dữ liệu giữa Grafana và local khác nhau | Remote backend/HA dedup/labels khác | Kiểm tra datasource và nhãn cluster |

### 12.2. Điều tra theo từng bước

**Bước 1 — Xem hai vector độc lập:**

~~~promql
http_errors:rate5m
~~~

~~~promql
http_requests:rate5m
~~~

Kiểm tra tên nhãn, giá trị, số samples và thời điểm đánh giá. Nếu một vế rỗng, **on** không tự tạo lại series bị thiếu. Xem **up**, target discovery, scrape errors, **metric_relabel_configs**, recording rule evaluations hoặc remote write.

**Bước 2 — Xác định khóa dự kiến:**

~~~text
cluster + environment + service + instance + method
~~~

Nếu một hệ thống không có cluster, hãy xác định rõ liệu dữ liệu của nó có thực sự chỉ ở một cluster hay không. Không tự bỏ cluster nếu bên kia có nhiều clusters.

**Bước 3 — Kiểm tra bội số từng khóa:**

~~~promql
count by (service, instance, environment, method) (
  http_errors:rate5m
)
~~~

~~~promql
count by (service, instance, environment, method) (
  http_requests:rate5m
)
~~~

Nếu bất kỳ bên nào có nhiều hơn một sample cùng khóa, một-một có thể không phù hợp. Hãy xem có cần **sum by(...)** để tạo một sample per khóa, hay thật sự cần fan-out bằng group_left/right.

**Bước 4 — Thử phép ghép nhỏ nhất phù hợp:**

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

So ít nhất một cặp giá trị bằng tính tay. Đừng chỉ kiểm tra “query không lỗi” rồi triển khai alerting.

**Bước 5 — Kiểm tra nhãn và giá trị output:**

- Ratio có đúng đơn vị, thời gian và tập requests?
- Output còn đủ service, environment, cluster, team?
- Có mất sample vì no match?
- Có nhầm sample 0 với missing?
- Có bị double-count do HA?
- Có rủi ro mẫu số 0 hoặc NaN/Inf?

**Bước 6 — Đối chiếu khi chuyển sang recording/alerting:**

Ghi nhận số output series, labels và ngưỡng. Nếu một alert phụ thuộc nhãn **team**, kiểm tra label đó có thật ở output hoặc được gắn lại có nguồn hợp lệ. Thử trên canary trước khi bật cảnh báo production.

### 12.3. Query qua API và kiểm tra warning/info

Ví dụ gọi instant query bằng HTTP API:

~~~bash
curl -G \
  --data-urlencode 'query=http_errors:rate5m / on(service,instance,environment,method) http_requests:rate5m' \
  http://localhost:9090/api/v1/query
~~~

Khi kết quả thành công, **data.result** cho biết từng bộ nhãn và sample value. Nếu không có match, **result** có thể là mảng rỗng; nếu cardinality không hợp lệ, API trả lỗi thay vì một tỷ lệ số hợp lệ.

Các trường **warnings** hoặc **infos** (khi có) có thể hỗ trợ phát hiện những trường hợp kết hợp kiểu samples không hợp lệ hoặc tính toán bị bỏ. Không dùng một nhãn mới trong on để sửa một lỗi parse trước khi hiểu nội dung thông báo.

### 12.4. Thử nghiệm và rollback

Trước khi thay một recording rule/alert đang chạy:

1. Ghi lại biểu thức cũ và nhãn output quan trọng.
2. Chạy query mới trên cùng datasource/time range.
3. Đếm số series mỗi bên và số results, kiểm tra những khóa vắng.
4. Chọn vài khóa đại diện production/staging/cluster và tính tay ratio.
5. Kiểm tra nhóm HA, instance labels, pod rollout và metadata ownership.
6. So số alert firing trước/sau trên canary.
7. Rollback nếu query mới làm mất coverage hoặc trộn các nguồn khác nhau.
8. Không xóa hay ghi đè TSDB để chữa lỗi matching PromQL.

## 13. Recording rules, alerting và hiệu năng

### 13.1. Recording rule tường minh khóa service

Một recording rule có thể lưu tỷ lệ lỗi sau khi tổng hợp:

~~~yaml
groups:
  - name: checkout-vector-joins
    interval: 30s
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              environment="production",
              status_class="5xx"
            }[5m])
          )
          /
          on(service, environment)
          sum by (service, environment) (
            rate(http_requests_total{environment="production"}[5m])
          )
~~~

Sau khi đánh giá, recording rule tạo ra một metric mới với những nhãn thực sự có trong biểu thức kết quả. Nó **không tự làm đầy các service thiếu numerator** hoặc phục hồi nhãn đã bị aggregate đi.

### 13.2. Alert theo ratio và ngưỡng

~~~yaml
groups:
  - name: checkout-ratio-alerts
    rules:
      - alert: ServiceHigh5xxRatio
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{
                environment="production",
                status_class="5xx"
              }[5m])
            )
            /
            on(service, environment)
            sum by (service, environment) (
              rate(http_requests_total{environment="production"}[5m])
            )
          ) > 0.05
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx cao trên {{ $labels.service }}"
          description: "Kiểm tra numerator, denominator và sức khỏe scrape."
~~~

**for: 10m** yêu cầu điều kiện tiếp tục đúng qua các lần đánh giá, không có nghĩa PromQL tự tính một tỷ lệ theo cửa sổ 10m ngoài window rate [5m]. Nếu matching bị thiếu, alert có thể không firing — nên cần các alerts độc lập cho **up=0**, dữ liệu bắt buộc biến mất và target inventory.

### 13.3. Query cost và cardinality

Giả sử mỗi bên có 200.000 series. Dù kết quả chỉ có vài trăm services sau aggregation, Prometheus vẫn phải đọc/tính trên những series đầu vào; vector matching còn tạo khóa tra cứu ở thời điểm đánh giá.

Những vấn đề cần kiểm soát:

- Tên metric và selectors phải cụ thể, tránh quét dữ liệu vô hạn.
- Khóa **on** đủ duy nhất, không fan-out ngoài dự kiến.
- Các nhãn cardinality cao như **request_id/session_id/raw URL** không được dùng làm dimensions per-request trong TSDB.
- Dữ liệu HA phải dedup đúng tầng; ignoring(replica) không thay thế dedup.
- Các recording rules lặp lại nhiều biến thể khóa nên có ngân sách series và evaluation duration.
- Không dùng group_left để cố khớp bảng metadata có nhiều hàng trùng mỗi khóa.

Tránh coi **on với ít nhãn hơn** luôn giúp query nhanh hơn: nó có thể tạo duplicate/many-to-many errors hoặc làm lẫn những dữ liệu không nên ghép. Ưu tiên **tính đúng ngữ nghĩa**, sau đó đo hiệu năng trên workloads thực.

### 13.4. Khi nào nên dùng sum by trước join?

Nếu mục tiêu là **error ratio của cả service**, dễ bảo trì hơn khi tạo **một sample mỗi service/environment** trước, rồi dùng on:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service, environment)
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Nhưng nếu cùng một backend chứa nhiều clusters, cần giữ **cluster** trong bộ lọc và khóa. Việc cố giảm query size bằng **sum by(service)** có thể cộng cả nhiều clusters thành một service sai nghiệp vụ. Tập nhãn nhóm và tập nhãn matching đều phải có cùng hợp đồng định danh.

## 14. Bài thực hành: dự đoán cặp ghép và sửa query

### 14.1. Bộ dữ liệu giả định

Dùng lại bảng L1–L5 và R1–R6 từ mục 2:

~~~text
LHS http_errors:rate5m
L1 checkout checkout-a       production GET  status=500  2
L2 checkout checkout-b       production GET  status=500  3
L3 checkout checkout-a       production POST status=500  1
L4 payments payments-a       production GET  status=500  4
L5 checkout checkout-stage-a staging    GET  status=500  1

RHS http_requests:rate5m
R1 checkout checkout-a       production GET   40
R2 checkout checkout-b       production GET   60
R3 checkout checkout-a       production POST  20
R4 payments payments-a       production GET   80
R5 checkout checkout-stage-a staging    GET   10
R6 checkout checkout-b       production POST  30
~~~

Mỗi dòng có các nhãn **service, instance, environment, method**; LHS có thêm **status=500**. Đây là các float samples biểu diễn tốc độ mỗi giây tại cùng thời điểm đánh giá, không phải dữ liệu có sẵn trên mọi Prometheus.

### 14.2. Bài 1 — giải thích phép chia mặc định

~~~promql
http_errors:rate5m / http_requests:rate5m
~~~

**Đáp án:** LHS có nhãn status còn RHS không có. Với dữ liệu minh họa, không cặp nào có tập nhãn thông thường giống nhau nên phép chia trả vector rỗng. Điều này không chứng minh hai vector gốc đều rỗng: hãy chạy riêng mỗi bên để xác nhận.

### 14.3. Bài 2 — sửa bằng ignoring

~~~promql
http_errors:rate5m
/
ignoring(status)
http_requests:rate5m
~~~

**Đáp án:**

~~~text
L1/R1 = 2/40 = 0,05
L2/R2 = 3/60 = 0,05
L3/R3 = 1/20 = 0,05
L4/R4 = 4/80 = 0,05
L5/R5 = 1/10 = 0,10
R6 không có LHS: không sinh ratio
~~~

**ignoring(status)** bỏ nhãn status khỏi khóa nhưng vẫn xét service/instance/environment/method.

### 14.4. Bài 3 — sửa bằng on

~~~promql
http_errors:rate5m
/
on(service, instance, environment, method)
http_requests:rate5m
~~~

**Đáp án:** năm cặp và năm tỷ lệ giống bài 2. **on** xác định rõ hợp đồng khóa. Nếu dữ liệu cùng tên service/instance từ hai clusters xuất hiện sau này, cần mở rộng khóa bằng **cluster** đúng semantics để tránh match sai.

### 14.5. Bài 4 — lỗi khi dùng on(service)

~~~promql
http_errors:rate5m
/
on(service)
http_requests:rate5m
~~~

**Đáp án:** service checkout có nhiều LHS và RHS cùng khóa; phép số học một-một không thể tìm đối tác duy nhất và báo lỗi matching. Prometheus không tự ghép series đầu tiên với series đầu tiên.

**Cách sửa:** dùng khóa đủ chi tiết như bài 3, hoặc tổng hợp hai vế theo service nếu chỉ cần tỷ lệ lỗi toàn service.

### 14.6. Bài 5 — tính tỷ lệ lỗi tổng theo service

~~~promql
sum by (service, environment) (http_errors:rate5m)
/
on(service, environment)
sum by (service, environment) (http_requests:rate5m)
~~~

**Đáp án:**

| service/environment | Lỗi/giây | Requests/giây | Tỷ lệ |
|---|---:|---:|---:|
| checkout / production | 2+3+1 = **6** | 40+60+20+30 = **150** | **4%** |
| payments / production | **4** | **80** | **5%** |
| checkout / staging | **1** | **10** | **10%** |

R6 checkout-b POST không có lỗi trong LHS, nhưng **30 requests/giây của R6 vẫn nằm trong mẫu số tổng theo service**, nếu metric numerator đúng nghĩa chỉ ghi các lỗi thực sự và các dữ liệu cần thiết vẫn hiện diện.

### 14.7. Bài 6 — bool có trả 0 cho R6 không?

~~~promql
http_errors:rate5m
> bool on(service, instance, environment, method)
(http_requests:rate5m * 0.05)
~~~

**Đáp án:** Không. Bool trả 0 cho L1–L4 (điều kiện không vượt ngưỡng), 1 cho L5 (1 > 0,5), nhưng **R6 không có LHS nên không có sample**. Missing-match khác với false.

### 14.8. Bài 7 — group_left hay tổng hợp trước?

~~~text
requests_rate{service="checkout",instance="a",method="GET"}  12
requests_rate{service="checkout",instance="a",method="POST"}  6
instance_limit{service="checkout",instance="a"} 30
~~~

**Câu A:** tính tỷ lệ **mỗi method** so với limit instance.

~~~promql
requests_rate / on(service, instance) group_left instance_limit
~~~

**Đáp án:** GET=12/30=**0,4**, POST=6/30=**0,2**.

**Câu B:** tính tỷ lệ **tổng tất cả methods** so với limit.

~~~promql
sum by (service, instance) (requests_rate)
/
on(service, instance)
instance_limit
~~~

**Đáp án:** (12+6)/30=**0,6**. Sau khi tổng hợp, cả hai vế có một sample per khóa, không cần group_left.

### 14.9. Bài 8 — mang theo nhãn team

~~~text
service_rate{service="checkout",environment="production"} 60
service_info{service="checkout",environment="production",team="web"} 1
~~~

~~~promql
service_rate
*
on(service, environment)
group_left(team)
service_info
~~~

**Đáp án:** output có giá trị **60**, gồm team="web" và các labels phù hợp của LHS. Nếu RHS có hai service_info khác team nhưng cùng khóa service/environment, phép join không thể chọn một team; phải sửa nguồn metadata hoặc khóa.

### 14.10. Bài 9 — and có xét giá trị RHS=0?

~~~text
requests_rate{service="checkout",instance="a"} 12
service_ready{service="checkout",instance="a"} 0
~~~

~~~promql
requests_rate and on(service, instance) service_ready
~~~

**Đáp án:** Vẫn giữ requests_rate=12 vì RHS **tồn tại**, dù giá trị bằng 0.

Muốn chỉ giữ khi ready=1:

~~~promql
requests_rate
and on(service, instance)
(service_ready == 1)
~~~

Khi ready=0, RHS bị lọc khỏi kết quả so sánh trước, nên toán tử and không tìm thấy cặp.

### 14.11. Bài 10 — sửa khóa trùng

~~~text
errors_rate{service="checkout",instance="a",status="500"} 2
errors_rate{service="checkout",instance="a",status="503"} 3
requests_rate{service="checkout",instance="a"} 100
~~~

Chạy:

~~~promql
count by (service, instance) (errors_rate)
~~~

trả **2** cho cùng khóa. Muốn tỷ lệ **gộp lỗi**:

~~~promql
sum by (service, instance) (errors_rate)
/
on(service, instance)
requests_rate
~~~

**Đáp án:** (2+3)/100=**0,05**. Nếu muốn tỷ lệ theo từng status riêng, có thể dùng **ignoring(status) group_left** khi RHS duy nhất trên khóa.

### 14.12. Bài 11 — sai khi cluster label vắng

Nếu có hai clusters dùng cùng service/instance, nhưng một bên không có nhãn cluster, phép:

~~~promql
errors_rate / on(service, instance) requests_rate
~~~

có thể match sai hoặc gây duplicate matching. **on** không tự điền nhãn cluster bị mất.

**Cách sửa:** chuẩn hóa data pipeline để cả hai vế có cluster chính xác rồi ghép:

~~~promql
errors_rate / on(cluster, service, instance) requests_rate
~~~

Khi một vế vẫn thiếu cluster, sự không khớp có thể là dấu hiệu cần sửa nguồn, không phải lý do bỏ cluster khỏi khóa.

### 14.13. Các bước thực hành trên Prometheus thật

Trong môi trường được cấp quyền:

1. Chọn hai metrics cùng đại diện một thực thể và có một vài labels phụ khác nhau.
2. Chạy riêng LHS/RHS, ghi lại labelsets và timestamp của vài samples.
3. Dự đoán matching mặc định, thực thi phép chia/so sánh và đối chiếu kết quả.
4. Thêm **ignoring(status)** nếu nhãn status là khác biệt phù hợp.
5. Dùng **on(...)** với danh sách khóa nghiệp vụ và kiểm tra output labels.
6. Dùng **count by(khóa)** ở từng bên để phát hiện duplicate series.
7. Nếu cần ratio theo service, **sum by(service,environment)** trên từng bên trước khi chia.
8. So sánh kết quả **>** và **> bool**; quan sát cặp không match vẫn vắng.
9. Thử **and on(...)** với readiness=0 để phân biệt có mặt và đúng giá trị.
10. Đối chiếu nhãn output trong Prometheus UI và HTTP API.
11. Kiểm thử recording/alerting rules trên lab hoặc canary.
12. Khôi phục cấu hình thử nghiệm, không gây gián đoạn production.

~~~bash
curl -G \
  --data-urlencode 'query=http_errors:rate5m / on(service,instance,environment,method) http_requests:rate5m' \
  http://localhost:9090/api/v1/query
~~~

Nếu query trên Prometheus thật không có metrics/labels giống bài tập, thay chúng bằng những nguồn tương đương, **không giả định tất cả hệ thống đều instrument cùng schema**.

### 14.14. Tiêu chí hoàn thành thực hành

Người học có thể dự đoán đúng các cặp L1/R1 đến L5/R5, giải thích vì sao R6 không có kết quả, viết được hai cú pháp on/ignoring tương đương trong dữ liệu mẫu, phân biệt duplicate và missing match, và biết khi nào cần aggregate trước thay vì group_left. Người học cũng cần kiểm tra tính cách ly cluster/environment và ý nghĩa sample output khi dùng cho cảnh báo.

## 15. Checklist, tổng kết và tài liệu tham khảo

### 15.1. Checklist trước khi đưa phép ghép vào Grafana/alert production

- [ ] Hai bên có phải **instant vectors** không? Nếu RHS là scalar thì không cần vector matching.
- [ ] Đã chạy **LHS và RHS riêng**, xem nhãn thực tế và sample values chưa?
- [ ] Đã xác định **thực thể chung** của hai vectors: service, instance, pod, container, method hay URL probe?
- [ ] Khóa ghép có giữ **cluster, tenant, environment, namespace** khi cần tách nguồn không?
- [ ] Dùng **on(...)** để nêu đúng tập khóa, hay **ignoring(...)** để bỏ những nhãn phụ có chủ đích?
- [ ] Có tên nhãn giống nhau nhưng nghĩa khác nhau ở LHS/RHS không?
- [ ] Đã kiểm tra **count by(khóa)** ở mỗi bên để biết bội số one-to-one, many-to-one, one-to-many hay many-to-many?
- [ ] Nếu cần kết quả tổng theo service, có nên **sum by(...) trước join** thay vì group_left?
- [ ] Nếu dùng group_left/right, bên **one** có thực sự duy nhất trên mỗi khóa?
- [ ] Có hiểu rằng **ignoring không cộng values** và **on không tạo labels bị thiếu**?
- [ ] Có kiểm tra **no match** làm mất những series nào không?
- [ ] Với so sánh **bool**, có phân biệt **false=0** với **không có sample**?
- [ ] Với **and/or/unless**, có nhớ chúng dùng sự hiện diện, không thực hiện phép nhân/chia?
- [ ] Đã kiểm tra **metric name và labels output** để Grafana/Alertmanager routing còn đầy đủ?
- [ ] Hai metric có cùng đơn vị và cùng thời gian quan sát không?
- [ ] Nếu là Counter, đã **rate trước aggregation** để xử lý reset theo từng series chưa?
- [ ] Mẫu số có thể là **0**, **NaN**, **Inf** hoặc bị thiếu hay không?
- [ ] Backend/HA có thực hiện dedup đúng tầng thay vì dùng ignoring(replica) làm giải pháp giả?
- [ ] Đã thử trên canary, quan sát query warnings/errors, cardinality và có rollback chưa?

### 15.2. Ghi nhớ cốt lõi

| Từ khóa/cơ chế | Ý nghĩa |
|---|---|
| **Matching mặc định** | So toàn bộ tập nhãn thông thường (không lấy metric name khác nhau làm điều kiện bắt buộc) |
| **on(a,b)** | Chỉ xét hai nhãn a,b làm khóa ghép |
| **ignoring(c)** | Không xét nhãn c trong khóa, các nhãn khác vẫn tham gia |
| **group_left** | Cho phép nhiều series ở LHS ghép một RHS duy nhất trên mỗi khóa |
| **group_right** | Cho phép một LHS duy nhất ghép nhiều series RHS trên mỗi khóa |
| **sum by(...)** | Tổng hợp một vector để tạo các giá trị và khóa mới; khác matching |
| **bool** | Trả 0/1 cho phép so sánh **đã ghép được**, không tạo series cho khóa vắng |
| **and/or/unless** | Toán tử tập hợp theo sự hiện diện; không cần group_left/right |
| **No match** | Mặc định không có phần tử kết quả cho cặp không ghép được |
| **Duplicate/many-to-many** | Không phải chuyện Prometheus tự lựa chọn một partner; cần sửa khóa hoặc mô hình dữ liệu |

**Quy tắc thực hành quan trọng nhất:** hãy viết ra **tập nhãn dùng làm khóa ghép** và đếm số samples mỗi khóa **trước khi thử thêm group_left hoặc bỏ bớt nhãn**. Một phép chia không báo lỗi vẫn có thể ghép sai môi trường hoặc làm mất các series cần cảnh báo nếu hợp đồng labels không được xác minh.

### 15.3. Tài liệu tham khảo chính thức

1. [Prometheus — Querying operators: Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): on, ignoring, matching one-to-one, nhiều-một và group modifiers.
2. [Prometheus — Querying operators: Arithmetic](https://prometheus.io/docs/prometheus/latest/querying/operators/#arithmetic-binary-operators): phép số học vector-vector, no-match và metric name.
3. [Prometheus — Querying operators: Comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/#comparison-binary-operators): bool, lọc phần tử và hành vi các cặp vắng.
4. [Prometheus — Querying operators: Logical/set](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): and, or, unless và tính hiện diện của series.
5. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant vectors, labelsets và staleness.
6. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram functions và absent.
7. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tạo metric đã tính sẵn với labels rõ ràng.
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, labels, annotations và alert routing.
9. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity và tên nhãn.
10. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): job, instance và trạng thái scrape.
11. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): xem query result, labels, errors và warnings.
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): lựa chọn nhãn, cardinality và tính nhất quán.
13. [Prometheus — Recording rules best practices](https://prometheus.io/docs/practices/rules/): tổng hợp numerator/denominator và thiết kế recording rules.

**Phạm vi bài học:** nội dung trọng tâm là **on và ignoring để xác định nhãn tham gia ghép vector**. Các tình huống về group modifiers, aggregation, alerting, HA và hiệu năng được đặt trong vai trò hỗ trợ áp dụng đúng on/ignoring; không thay thế các bài chuyên sâu về toàn bộ toán tử PromQL hoặc kiến trúc lưu trữ dài hạn.
