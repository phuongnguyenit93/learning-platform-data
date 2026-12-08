# Điều khiển thời điểm cập nhật và thứ tự biến

> **Chương:** Biến dashboard  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Bối cảnh:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Trọng tâm của bài là **khi nào danh sách lựa chọn của dashboard variable được làm mới**, **cách sắp xếp các biến phụ thuộc nhau**, và **cách kiểm chứng điều đó trong Explore, panels, links và dashboard được provision**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị hiện đang chọn của biến**, **tập lựa chọn mà truy vấn biến trả về**, **refresh của biến**, **refresh của dashboard/panels** và **thời điểm cập nhật telemetry gốc**.
2. Giải thích ba lựa chọn refresh phổ biến của **Query variable**: **Never**, **On dashboard load**, **On time range change**, cùng giới hạn theo phiên bản/plugin.
3. Xác định thời điểm nên query lại danh sách biến khi người dùng **đổi environment, job, service, region** hoặc khi time picker thay đổi.
4. Tổ chức chuỗi biến phụ thuộc **environment → cluster → namespace → service → instance**, đặt thứ tự xuất hiện dễ hiểu và tránh vòng phụ thuộc.
5. Sử dụng biến trong PromQL bằng cách lọc labels hợp lệ; biết chọn cách nội suy phù hợp cho **single-value**, **multi-value** và **Include All**.
6. Chỉ ra khác biệt giữa **thứ tự các biến trên dashboard**, **thứ tự các giá trị trong dropdown** và **thứ tự thực thi query**.
7. Giảm truy vấn biến tốn kém, tránh quá nhiều options, nhãn cardinality cao và lựa chọn đã lỗi thời làm panel trả **No data**.
8. Kiểm chứng hành vi variable trong Grafana bằng quan sát dropdown, panel queries, Explore, Query Inspector và các phép thử thay đổi time range.
9. Giữ ngữ cảnh variables qua data links từ Prometheus đến Loki/Tempo, đồng thời tôn trọng quyền datasource và giới hạn của từng schema.
10. Đề xuất cấu hình và kịch bản thực hành có thể kiểm toán khi dashboard được lưu, chia sẻ, provision hoặc nhân bản.

**Câu hỏi dẫn đường:** “Khi người xem đổi một bộ lọc, Grafana phải làm mới **danh sách chọn nào**, theo **phụ thuộc nào** và vào **thời điểm nào**, để panel không hiển thị dữ liệu của phạm vi cũ?”

## 2. Đặt đúng vấn đề: “Refresh” có nhiều nghĩa

Một dashboard vận hành checkout có các dropdown:

- **environment:** prod, staging, lab;
- **cluster:** các cluster thuộc environment đã chọn;
- **namespace:** các namespace thuộc cluster;
- **service:** các service thuộc namespace;
- **instance:** các instance hiện có của service.

Người trực đổi **environment từ staging sang prod**. Lúc này ít nhất ba việc có thể cần xảy ra:

1. **Danh sách lựa chọn của cluster** phải phản ánh các cluster thuộc prod.
2. Khi cluster được chọn lại, **namespace, service, instance** phụ thuộc vào đó cần được cập nhật.
3. **Các panel** phải chạy lại query tương ứng với tổ hợp biến mới.

Cả ba không đồng nghĩa với việc **Prometheus scrape lại metrics**, hay **Loki/Tempo ingest lại dữ liệu**.

### 2.1. Bốn nhịp cập nhật khác nhau

| Cơ chế | Điều gì được làm mới? | Ví dụ | Điều nó không làm |
|---|---|---|---|
| **Variable query refresh** | Tập options của dropdown từ datasource/query | Query lại danh sách job, service | Không ép exporter phát thêm metrics |
| **Dependent variable update** | Options của biến có query tham chiếu biến cha | Chọn job mới → instance list đổi | Không thay quyền truy cập datasource |
| **Dashboard auto-refresh** | Các panel/query được chạy lại theo chu kỳ dashboard | Mỗi 30 giây lấy RPS/5xx mới | Không đồng nghĩa mọi dropdown query đều chạy lại |
| **Telemetry collection/ingestion** | Dữ liệu gốc được đưa vào backend | Prometheus scrape 15 giây; Loki ingest logs | Không bị điều khiển bởi vị trí biến trên dashboard |

**Cần tách thêm:** Query step của Time series, cửa sổ rate(...[5m]) và thời gian cập nhật biến cũng là những thời lượng riêng. Đổi interval của dashboard không tự đổi chu kỳ scrape.

## 3. Những loại variable ảnh hưởng đến lựa chọn refresh

Grafana cung cấp nhiều loại biến, với tên/vị trí cấu hình có thể thay đổi theo phiên bản. Không phải loại nào cũng có cùng tùy chọn Refresh.

| Loại variable | Nguồn lựa chọn | Trường hợp sử dụng | Cần quan tâm |
|---|---|---|---|
| **Query** | Query tới datasource | Danh sách jobs, services, regions, instances | Refresh và dependency, chi phí query |
| **Custom** | Danh sách do người thiết kế nhập | environment=lab/staging/prod | Thường không cần truy vấn để cập nhật danh sách |
| **Constant** | Giá trị cấu hình cố định | Tên tổ chức/metric prefix nhất quán | Không phải danh sách động từ backend |
| **Text box** | Người xem nhập văn bản | Một filter hoặc ID có kiểm soát | Phải xác minh/escape; có thể gây query lỗi |
| **Data source** | Danh sách datasource thuộc loại phù hợp | Chọn Prometheus/Loki datasource | Loại nguồn, quyền, schema labels |
| **Interval** | Các khoảng thời gian cấu hình | Cửa sổ/độ phân giải do người xem chọn | Phân biệt với refresh interval |
| **Ad hoc filters** | Bộ lọc theo labels/fields do plugin hỗ trợ | Lọc một nhóm dashboards/panels | Hành vi phụ thuộc datasource/plugin |

**Bài này chủ yếu nói về Query variable**, vì nó là loại có tập options thay đổi theo môi trường, nhãn và thời gian. Với Custom/Constant, người thiết kế thường thay nội dung bằng cách sửa cấu hình, không chờ backend trả tập options mới.

### 3.1. Ba phần cấu thành một Query variable

Giả sử biến **job** lấy giá trị từ Prometheus:

- **Tên biến:** job.
- **Query lấy options:** ví dụ query type Label values, metric up, label job.
- **Giá trị hiện chọn:** api, checkout hoặc một tập jobs.
- **Refresh policy:** Never, On dashboard load hoặc On time range change theo giao diện.
- **Các thiết lập khác:** sort, regex lọc kết quả, multi-value, Include All, hide/show.

**Thay giá trị hiện chọn** và **lấy lại toàn bộ danh sách lựa chọn** là hai thao tác khác. Người xem có thể chọn một option đã tải; việc chọn không nhất thiết buộc chính biến đó query lại, nhưng có thể buộc **biến con** query lại.

## 4. Ba chế độ Refresh của Query variable

Giao diện Grafana Query variable thường cung cấp ba chế độ, tên có thể biến đổi theo bản phát hành:

| Refresh | Mục đích | Ví dụ phù hợp | Không nên hiểu là |
|---|---|---|---|
| **Never** | Không chủ động làm mới danh sách theo các trigger load/time picker đã chọn | Danh mục tương đối cố định hoặc query rất tốn kém | “Biến con không bao giờ cập nhật khi biến cha đổi” |
| **On dashboard load** | Làm mới danh sách khi mở/tải dashboard | Jobs, clusters, service list thay đổi theo deploy | “Mọi 30 giây khi panel refresh” |
| **On time range change** | Làm mới khi time picker đổi phạm vi, đồng thời cần có danh sách hợp lệ khi dashboard được tải | Top services dựa trên traffic trong thời gian đang xem | “Tự động đồng bộ với mọi sample mới theo scrape” |

Phụ thuộc từ query như **job → instance** có thể khiến Grafana refresh biến con khi job được đổi, **bất kể tùy chọn refresh khi load/time range**. Hành vi chi tiết của plugin, caching và cách xử lý chọn lại option có thể thay đổi; phải kiểm tra trên phiên bản đang triển khai.

### 4.1. Never: biết rủi ro của danh sách cũ

Ví dụ một Custom variable **environment** định nghĩa prod/staging/lab là cố định, nên không có nhu cầu query backend mỗi lần load. Nhưng một Query variable **instance** lấy từ service discovery với Refresh = Never có thể bị lỗi thời khi pod được tạo/hủy.

Với Query variable đặt Never:

- Danh sách có thể phản ánh trạng thái đã lưu hoặc đã tải từ lần khác, phụ thuộc môi trường.
- **Không bảo đảm** options phù hợp với hiện trạng backend khi mới mở dashboard.
- Nếu query của nó tham chiếu variable cha, Grafana có thể làm mới khi variable cha thay đổi theo cơ chế chained variables.
- Đừng dùng Never cho danh sách thay đổi nhanh chỉ để giảm truy vấn nếu điều này làm người trực chọn nhầm instance đã bị xóa.

**Phù hợp khi:** Danh mục gần như bất biến và đã được kiểm chứng; hoặc người dùng có cơ chế làm mới rõ ràng, không cần phụ thuộc vào cập nhật tự động.

### 4.2. On dashboard load: cập nhật khi mở dashboard

Khi người xem mở dashboard, Grafana tải/lấy lại options theo query đã cấu hình.

Ví dụ **job** của Prometheus biến động theo service discovery nhưng không cần thay liên tục khi người trực đang quan sát cùng một dashboard. Đặt **On dashboard load** giúp danh sách khởi tạo hợp lý ở mỗi lần mở.

Ưu điểm:

- Giảm nguy cơ dùng options quá cũ từ phiên làm việc trước.
- Thích hợp biến liệt kê services, jobs, cluster có mức thay đổi không quá nhanh.
- Không query lại chỉ do người xem kéo time picker sang tuần trước, nếu danh sách không phụ thuộc thời gian.

Rủi ro:

- Nếu service được tạo **sau khi dashboard đã tải**, dropdown có thể chưa thấy nó nếu không có trigger cập nhật khác.
- Khi có nhiều chained variables, thời gian mở dashboard có thể tăng do phải đợi các query phụ thuộc.
- Việc tự động refresh panels không nên bị hiểu là sẽ query lại options theo cùng nhịp.

### 4.3. On time range change: danh sách gắn với khoảng đang xem

Phù hợp với variable mà **query options thật sự phụ thuộc time range**, ví dụ “5 service có nhiều request nhất trong khoảng đang chọn” hoặc “route xuất hiện trong khoảng thời gian sự cố”.

Ví dụ dạng query kinh điển cho Prometheus variable (chỉ chạy nếu metric/labels thực sự tồn tại):

~~~text
query_result(
  topk(
    5,
    sum by (service) (
      increase(http_requests_total{
        environment=~"${environment:regex}"
      }[$__range])
    )
  )
)
~~~

Nếu dùng Grafana classic variable query, Regex có thể trích tên service từ kết quả, ví dụ:

~~~text
/service="([^"]+)"/
~~~

Ý nghĩa:

- **$__range** làm cửa sổ increase phụ thuộc time picker của dashboard.
- Khi đổi **Last 1h** sang **Last 24h**, danh sách Top 5 có thể đổi.
- Biến **environment** là cha của variable này; đổi environment cũng phải cập nhật danh sách.
- Dữ liệu chưa tồn tại, counter chưa đủ samples hoặc nhãn khác giả định có thể khiến danh sách rỗng.

**Cảnh báo:** Đây là ví dụ truy vấn có độ phức tạp và chi phí cao hơn đọc một danh sách nhãn đơn giản. Không nên dùng Top N động làm dropdown mặc định cho hàng trăm dashboard/panels mà không đánh giá tải backend.

### 4.4. Một lưu ý quan trọng về “On time range change”

Khi time picker dùng **Last 1h**, end của khoảng tương đối có thể dịch tiến cùng thời gian thực, nhưng hành vi refresh của query variable trong chế độ auto-refresh có thể khác so với hành vi khi người dùng **chọn lại time range**. Không dựa vào suy đoán “auto-refresh 10s chắc chắn chạy lại mọi query variable”; kiểm chứng bằng Query Inspector, query/requests quan sát được và khả năng plugin cung cấp.

## 5. Bảng trigger: thay đổi nào làm gì?

| Hành động | Tác động điển hình | Cần kiểm tra |
|---|---|---|
| Mở dashboard | Variables có policy load/time được khởi tạo; panel query chạy | Đúng mặc định, datasource và options có dữ liệu |
| Đổi giá trị **job** | Panel query phụ thuộc job chạy lại; biến **instance** tham chiếu job được cập nhật | Query biến con có đúng matcher không |
| Đổi giá trị **environment** | Cluster/service/namespace phụ thuộc được cập nhật theo chuỗi | Không giữ lại lựa chọn thuộc environment cũ |
| Đổi time picker | Panels đổi khoảng; variables được đặt On time range change được làm mới | Macro/time-dependent options có đúng ngữ nghĩa |
| Dashboard auto-refresh 30s | Panels chạy lại theo lịch refresh của dashboard | Không mặc định dropdown options luôn query lại |
| Chọn cùng một option lần nữa | Có thể không có thay đổi dữ liệu đáng kể | Không dựa vào đây làm “nút reset cache” |
| Tạo thêm pod/instance | Backend dần có series/labels mới | Dropdown có policy để nhận diện thay đổi không |
| Chuyển datasource variable | Query variables và panels dùng datasource đã đổi | Hai nguồn có schema labels và permissions tương đương không |
| Lưu/nhân bản dashboard | Giá trị mặc định và cấu hình variable được lưu theo cách dashboard hỗ trợ | Người nhận có đúng datasource UID và quyền không |

Mô tả là **hành vi điển hình**, không thay cho kiểm thử trên bản Grafana và datasource cụ thể. Người học nên ghi một bảng quan sát thật cho môi trường lab.

## 6. Thứ tự biến: ba loại “thứ tự” khác nhau

### 6.1. Thứ tự hiển thị ở hàng dropdown

Thứ tự các variable thường được điều chỉnh trong trang **Dashboard settings / Variables** hoặc trình chỉnh sửa dashboard tương đương.

Ví dụ hợp lý:

~~~text
[Environment ▼] [Cluster ▼] [Namespace ▼] [Service ▼] [Instance ▼]
~~~

Người xem đọc từ trái sang phải: chọn phạm vi lớn, rồi thu hẹp dần. Trên màn hình nhỏ, thứ tự cũng có ý nghĩa khi dropdown xuống hàng.

**Đừng đặt Instance trước Environment** nếu instance list chỉ có nghĩa sau khi chọn environment. Người dùng có thể nhìn thấy giá trị instance của vùng cũ trước khi hiểu nó phụ thuộc vào môi trường nào.

### 6.2. Thứ tự các options trong một dropdown

Đây là cấu hình **Sort** của từng variable, không phải thứ tự giữa các variables.

Ví dụ:

- environment hiển thị prod/staging/lab theo thứ tự do tổ chức định nghĩa;
- service có thể sắp tăng dần theo tên;
- instance có thể sắp tên từ A đến Z;
- top service theo traffic cần **thứ tự dựa trên metric**, không phải sort tên theo chữ cái.

Nếu query variable dùng topk(5) để chọn năm services theo lưu lượng nhưng dropdown tự sort alphabetically, **tập Top 5 vẫn đúng**, còn **thứ tự hiển thị không còn theo traffic**. Hãy ghi rõ tiêu chí nếu ranking là điều người xem cần.

### 6.3. Thứ tự phụ thuộc giữa các query variables

Đây là cấu trúc logic: variable con dùng giá trị variable cha trong query.

Ví dụ:

~~~mermaid
flowchart LR
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance"]
    E --> S
    C --> S
    E --> I
~~~

Grafana thường phát hiện tham chiếu tới variable cha trong query và cập nhật các biến phụ thuộc khi cha đổi. Nhưng để thiết kế **dễ đọc, dễ debug**, nên sắp xếp hiển thị các biến theo chiều cha → con. Tên trường, dịch vụ và graph phụ thuộc phải thống nhất.

**Cần tránh vòng lặp:** A phụ thuộc B, B lại phụ thuộc A. Đây không phải một bộ lọc drill-down hợp lệ. Khi không thể xác định biến nào phải được tính trước, dashboard dễ gặp vòng refresh, danh sách rỗng hoặc cấu hình không được hỗ trợ.

## 7. Thiết kế chuỗi biến không có vòng phụ thuộc

Một quy trình đơn giản:

1. Xác định **biến cấp cao nhất**: environment hoặc datasource.
2. Ghi tập labels có thật trong metrics và logs/traces.
3. Vẽ các mũi tên phụ thuộc: biến nào cần giá trị của biến nào.
4. Đặt cha **trước** con trong dashboard UI.
5. Giữ query biến con **chỉ phụ thuộc dữ liệu cần thiết**; tránh tham chiếu qua nhiều chiều vòng vèo.
6. Chọn refresh policy theo **độ động** và **sự phụ thuộc vào time range**.
7. Đặt sort và default cho mỗi biến, rồi kiểm tra đổi cha ở cả ba tình huống: có options, không options, lỗi datasource.
8. Lưu dashboard, mở lại và đối chiếu kết quả với Explore.

### 7.1. Ví dụ cây biến cho nhiều service

| Variable | Loại | Phụ thuộc | Nguồn options | Refresh gợi ý |
|---|---|---|---|---|
| environment | Custom hoặc Query | Không | prod/staging/lab | Nếu Custom: danh sách tĩnh; nếu Query: On dashboard load |
| cluster | Query | environment | Nhãn cluster thuộc environment | On dashboard load, thay đổi cha tự cập nhật khi hỗ trợ |
| namespace | Query | environment, cluster | Nhãn namespace thuộc cluster | On dashboard load |
| service | Query | environment, cluster, namespace | Service thuộc bộ lọc đã chọn | On dashboard load hoặc On time range change nếu query time-dependent |
| instance | Query | service và scope cha | Target instance hiện có | On dashboard load; cân nhắc cập nhật khi danh sách đổi |
| incident_service | Query | environment, time range | Top dịch vụ bị lỗi trong khoảng | On time range change |

Không phải mọi datasource có tất cả labels. Hãy dùng một metric inventory ổn định nếu đã có, hoặc điều chỉnh bớt variable thay vì tạo query tham chiếu nhãn không tồn tại.

### 7.2. Vì sao thứ tự giúp tránh lựa chọn sai?

Người trực chọn:

~~~text
environment=prod
cluster=cluster-a
namespace=payments
service=checkout
instance=pod-17
~~~

Sau đó đổi environment=staging. Nếu danh sách cluster/service/instance không được cập nhật đúng, panel có thể query **staging + pod production**, trả **No data**. Người xem có thể lầm tưởng staging bị outage.

Thiết kế đúng phải đưa những lựa chọn con về tập hợp hợp lệ, có thông báo khi không còn lựa chọn tương thích và không tiếp tục sử dụng tổ hợp stale mà không báo.

## 8. Các bước cấu hình trong Grafana

Đường đi menu thay đổi tùy phiên bản; thường là vào dashboard, chọn **Edit / Settings / Variables** hoặc mục tương ứng.

### 8.1. Tạo biến cha

1. Mở dashboard thử nghiệm và phần Variables.
2. Thêm biến **environment**.
3. Chọn **Custom** nếu danh sách chuẩn là prod, staging, lab; hoặc **Query** nếu muốn lấy từ datasource.
4. Đặt tên hiển thị dễ hiểu, chẳng hạn **Environment**.
5. Chọn một giá trị mặc định an toàn, thường là lab/staging trong môi trường học tập.
6. Cân nhắc **Multi-value / Include All**; đừng bật chỉ vì giao diện cho phép.

### 8.2. Tạo biến con

1. Thêm **job** hoặc **cluster** tùy nhãn nguồn.
2. Chọn đúng datasource Prometheus.
3. Viết query options tham chiếu biến cha.
4. Chọn **Refresh** phù hợp.
5. Chọn sort options, default và giới hạn danh sách nếu cần.
6. Tạo tiếp biến **instance** tham chiếu biến job/cluster.
7. Kéo/sắp biến theo cha trước con trong UI.
8. Lưu, mở lại dashboard và đổi biến cha để chứng minh danh sách con cập nhật.

### 8.3. Kiểm tra kết quả trực tiếp

Khi chỉnh query variable, Grafana thường cho xem **preview of values/options** hoặc chế độ xem kết quả tương tự. Đó chỉ là kiểm tra sơ bộ.

Cần xác nhận tiếp:

- Tập options có đúng với nhãn thực trong Prometheus.
- Options có đổi khi cha đổi.
- Nếu không có options, panel xử lý trạng thái rỗng ra sao.
- Khi time range đổi, variable có đúng nhu cầu refresh không.
- Những lựa chọn mặc định đã lưu có còn hợp lệ sau khi mở lại.

Không khẳng định mọi bản Grafana có cùng tên nút **Preview** hoặc **Apply**; điều quan trọng là thực hiện được phép thử tương đương.

## 9. Bài thực hành Prometheus tối thiểu: Job → Instance

Bắt đầu từ hai biến có nhiều khả năng tồn tại trong lab vì Prometheus thường có metric **up** với labels **job** và **instance**.

### 9.1. Điều kiện

Có Grafana kết nối được một Prometheus datasource và người học có quyền query. Nếu Prometheus không có target nào, truy vấn **up** có thể trống; phải ghi lại dependency thiếu, không bịa job/instance.

Trong Explore:

~~~promql
up
~~~

Xem các labels **job**, **instance** thực tế và chọn khoảng thời gian có mẫu.

### 9.2. Biến job

- **Name:** job.
- **Type:** Query.
- **Datasource:** Prometheus của lab.
- **Query type:** Label values, chọn metric **up**, label **job**, hoặc dùng Classic query nếu UI hỗ trợ:

~~~text
label_values(up, job)
~~~

- **Refresh:** On dashboard load.
- **Sort:** Alphabetical ascending nếu muốn dễ tìm tên.
- **Multi-value:** Có thể bật để thực hành, nhưng cần matcher regex ở query con.

Nếu nguồn chỉ có job prometheus, điều đó vẫn đủ để kiểm thử chuỗi phụ thuộc. Danh sách chỉ có một lựa chọn không có nghĩa variable bị lỗi.

### 9.3. Biến instance phụ thuộc job

- **Name:** instance.
- **Type:** Query.
- **Datasource:** cùng Prometheus.
- **Query:** Label values từ metric up sau khi lọc job; với Classic query:

~~~text
label_values(up{job=~"${job:regex}"}, instance)
~~~

- **Refresh:** On dashboard load.
- **Sort:** Theo instance.
- **Thứ tự hiển thị:** đặt instance **sau** job.

**Giải thích matcher:** Dấu **=~** phù hợp khi job có multi-value hoặc Include All; format **${job:regex}** giúp tạo một regex an toàn hơn cho các giá trị label được chọn theo cơ chế templating. Nếu chỉ dùng single-value và label không cần regex, matcher bình đẳng có thể đơn giản hơn, nhưng phải giữ thống nhất với cấu hình multi-value.

### 9.4. Panel kiểm thử

Query Time series hoặc Stat:

~~~promql
up{
  job=~"${job:regex}",
  instance=~"${instance:regex}"
}
~~~

Hành vi cần quan sát:

1. Chọn job A; instance dropdown chỉ còn các instances thuộc A.
2. Chọn job B; instance list đổi theo B.
3. Nếu B chỉ có một instance, dropdown phản ánh số lượng đúng.
4. Khi job không có sample, phân biệt thiếu options và No data của query.
5. Mở lại dashboard để chứng minh trạng thái mặc định và refresh phù hợp.

**Không gán đơn vị request/s cho metric up.** Nó là gauge kết quả scrape target, không phải traffic.

## 10. Mở rộng: Environment → Cluster → Service

Giả sử Prometheus có metric **http_requests_total** và labels thống nhất **environment**, **cluster**, **service**. Đây là **schema giả định**, không phải nhãn bắt buộc trên mọi deployment.

### 10.1. Environment từ nhãn metric

Nếu không dùng Custom:

~~~text
label_values(http_requests_total, environment)
~~~

Với Query variable environment, chọn **On dashboard load** khi các environment có thể thay đổi theo thời gian nhưng danh sách không phụ thuộc time range.

### 10.2. Cluster phụ thuộc environment

~~~text
label_values(
  http_requests_total{
    environment=~"${environment:regex}"
  },
  cluster
)
~~~

Khi environment đổi, danh sách cluster được query lại theo giá trị cha nếu Grafana nhận ra dependency. Đặt cluster sau environment.

### 10.3. Service phụ thuộc environment và cluster

~~~text
label_values(
  http_requests_total{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Đặt service sau cluster. Nếu có namespace và metric cung cấp label **namespace** đáng tin, có thể chèn namespace giữa cluster và service với query theo chuỗi cha thích hợp.

### 10.4. Panel sử dụng tổ hợp biến

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

Ý nghĩa: request/giây (rate 5m) theo service trong environment/cluster đã chọn. Khi không có metric, không có label hoặc bộ lọc không hợp lệ, panel có thể No data; phải điều tra nguồn và lựa chọn, không gọi đó là throughput=0 mặc định.

### 10.5. Chọn metric phù hợp cho danh sách

Trong production, danh sách service chỉ lấy từ một counter HTTP có thể **không chứa service chưa nhận traffic**, service chỉ có jobs nền, hoặc service vừa deploy chưa có sample. Nếu có một inventory metric ổn định hoặc service discovery API phù hợp, nên dùng nó làm nguồn danh sách.

Không chọn một metric chỉ vì tên dễ đoán; cần xác minh sự bao phủ của nó trong môi trường thực.

## 11. Biến phụ thuộc thời gian: Top service trong khoảng được chọn

Một yêu cầu khác với danh sách service tĩnh là “chỉ hiện dịch vụ có traffic cao nhất trong khoảng đang xem”.

### 11.1. Query options dựa vào thời gian

Ví dụ Classic Query trong Grafana:

~~~text
query_result(
  topk(
    5,
    sum by (service) (
      increase(http_requests_total{
        environment=~"${environment:regex}"
      }[$__range])
    )
  )
)
~~~

Biến này có thể đặt tên **top_service**. Trong phần Regex, một ví dụ trích nhãn service:

~~~text
/service="([^"]+)"/
~~~

Bản Grafana/query result cụ thể phải được kiểm tra để xác nhận format thực; không mặc định mọi backend trả cùng cấu trúc text và nhãn.

### 11.2. Vì sao cần On time range change?

- Last 15m có Top 5 dịch vụ khác Last 24h.
- Sự cố cũ có thể chỉ liên quan dịch vụ hôm đó.
- Nếu danh sách không refresh theo time range, người xem có thể phân tích tuần trước bằng Top 5 dịch vụ hôm nay.
- Tăng khoảng query có thể làm tăng chi phí topk/increase và số series cần xử lý.

**Lưu ý:** **Refresh policy quyết định khi nào cập nhật options**, nhưng **query expression quyết định options được tính như thế nào**. Chọn On time range change cho query không dùng time-dependent logic chưa chắc đem lại lợi ích.

### 11.3. Những hạn chế của Top N trong variable

- Metric chỉ có từ một thời điểm có thể không chứa dữ liệu cho khoảng lịch sử cũ.
- Counter increase trong khoảng quá ngắn có thể thiếu đủ sample.
- Hai nhóm gần bằng nhau có thể thay đổi vị trí khi time range thay đổi.
- Danh sách Top N có thể không chứa các **service quan trọng nhưng ít traffic**.
- Cần tránh dùng dropdown Top N này làm danh sách duy nhất nếu incident cần kiểm tra long tail.
- Query có thể nặng khi có nhiều series và time range dài.

**Giải pháp thiết kế:** Có biến **service đầy đủ** cho tìm kiếm và một panel **Top N động** riêng. Chỉ dùng Top N như biến khi việc lọc phạm vi thực sự giúp quy trình điều tra.

## 12. Multi-value và Include All: nội suy không đúng làm rỗng cả dashboard

Một variable có thể cho chọn nhiều giá trị. Khi **Multi-value** hoặc **Include All** được bật, cách Grafana nội suy vào query phải được xét cùng toán tử lọc.

### 12.1. So matcher bình đẳng và regex

Với **job** single-value:

~~~promql
up{job="checkout"}
~~~

Với **job** có thể chọn nhiều giá trị:

~~~promql
up{job=~"${job:regex}"}
~~~

**${job:regex}** là dạng nội suy theo regex dành cho label matcher; Grafana có cơ chế escape giá trị phù hợp. Tránh lấy các giá trị nối thô bằng dấu phẩy rồi dùng **job="a,b"**, vì Prometheus không hiểu đó là hai jobs.

### 12.2. Include All cần được thiết kế rõ

Các trường hợp:

- **All mặc định:** Grafana tạo biểu thức matcher cho các options đang có.
- **Custom all value:** Người thiết kế có thể cấu hình một giá trị riêng, ví dụ **.***, nhưng nó phải đúng với semantics và phạm vi mong muốn.
- **All của parent biến đổi:** Children phụ thuộc All phải có query hợp lệ cho regex và không vô tình quét mọi tenant.
- **All có rất nhiều options:** Có thể làm query quá nặng hoặc tăng cardinality.

**Lưu ý đặc biệt:** Khi một variable có Custom all value được đưa vào biểu thức raw, cách escape có thể khác cơ chế danh sách tự động. Phải kiểm tra query sau nội suy trong Query Inspector hoặc Preview trước khi sử dụng.

### 12.3. Tránh dùng định dạng raw khi không cần

Giá trị variable là một chuỗi được chèn vào query. Với input từ textbox hoặc labels không được chuẩn hóa, nếu dùng cách nội suy **raw** thiếu escaping có thể làm query sai cú pháp hoặc mở rộng phạm vi ngoài ý định.

- Dùng format phù hợp với ngôn ngữ query/datasource.
- Không ghép trực tiếp một đoạn LogQL/TraceQL/SQL tùy ý từ người xem khi chưa có kiểm soát.
- Không dựa vào filter của dashboard như một biện pháp phân quyền: datasource/tenant permissions phải chặn quyền truy cập không được phép.

### 12.4. Trạng thái lựa chọn đã cũ

Giả sử job được đổi tên từ **checkout-v1** sang **checkout-v2**. Dashboard đã lưu chọn job=checkout-v1, nhưng Query variable sau refresh chỉ trả checkout-v2.

Cần kiểm tra:

1. Grafana có tự chọn lại một option hợp lệ không?
2. Dropdown có hiển thị giá trị cũ hay rỗng không?
3. Dependent instance variable đã được refresh chưa?
4. Panel đang lọc vào job nào sau nội suy?
5. URL có tham số biến cũ ghi đè mặc định không?

Không giả định Grafana sẽ sửa mọi giá trị cũ theo cách người dùng mong muốn; thiết kế và kiểm tra cả trường hợp options bị loại sau deployment.

## 13. Biến Data source: lựa chọn backend cũng là điều kiện

Một dashboard có thể cho người dùng chọn một Prometheus datasource trong số nhiều môi trường hoặc tenant. Variable loại **Data source** giúp cấu hình sự lựa chọn đó.

Ví dụ:

- Một datasource Prometheus cho lab.
- Một datasource Prometheus cho staging.
- Một datasource Prometheus cho production.

Khi datasource variable đổi:

- Panels phải query nguồn vừa chọn.
- Query variables lấy labels từ datasource đó cũng phải được cấu hình để dùng lựa chọn phù hợp.
- Nhãn và metric giữa các nguồn có thể không đồng nhất.
- Quyền người dùng quyết định datasource có được query hay không.

### 13.1. Thứ tự nên đặt Data source

Nếu biến datasource quyết định tập labels, đặt **Data source** trước environment/job/instance trên hàng dropdown và trong chuỗi phụ thuộc. Kiểm tra khi chuyển nguồn, danh sách con không giữ labels của nguồn cũ.

### 13.2. Không xem tên datasource là chứng minh scope

Một datasource được đặt tên **prod** có thể đã bị người quản trị trỏ nhầm URL. Trong lab và production cần đối chiếu UID, type, endpoint và tenant khi có quyền. Không dùng tên hiển thị để khẳng định có dữ liệu production thật.

### 13.3. Cảnh báo với quyền

Thay datasource từ staging sang production không nên tự cấp quyền production cho Viewer. Việc truy cập phải được kiểm soát bởi cấu hình datasource, quyền tổ chức/tenant và các cơ chế authorization phù hợp.

## 14. Dùng cùng variables cho Prometheus, Loki và Tempo

Trong module này, người học muốn drill-down từ metrics → logs → traces. Một bộ variables thống nhất giúp giữ ngữ cảnh, nhưng **schema của mỗi backend có thể khác**.

### 14.1. Đối chiếu labels trước khi tái sử dụng

| Khái niệm | Prometheus ví dụ | Loki ví dụ | Tempo ví dụ |
|---|---|---|---|
| Service | service | service_name | resource.service.name |
| Environment | environment | env | resource.deployment.environment hoặc nhãn khác đã instrument |
| Region | region | region | resource.cloud.region nếu có |
| Instance | instance | pod/host label | service.instance.id nếu có |
| Trace link | Exemplars/trace_id nếu instrument | trace_id trong log field | Trace ID |

Đây là **ví dụ schema thường gặp**, không có quy định rằng mọi nguồn phải dùng đúng các tên trên. Nếu thiếu chuẩn hóa, một variable từ Prometheus có giá trị **checkout** nhưng Loki dùng **checkout-service**, link có thể trả No data.

### 14.2. Prometheus panel

~~~promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[5m])
)
~~~

Tại đây service/environment là nhãn metric đã được giả định có. Đơn vị là requests/s.

### 14.3. Loki Explore query

Giả sử log stream của Loki dùng nhãn **service_name**, **env** và **level** là JSON field:

~~~logql
{service_name=~"${service:regex}", env=~"${environment:regex}"}
| json
| level="error"
~~~

Không nhầm **log error count** với HTTP requests lỗi. Query trên dùng các labels và filter thực tế cần xác nhận trong Explore.

### 14.4. Tempo TraceQL

Tempo sử dụng resource/span attributes và TraceQL; một query có thể bắt đầu từ:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Nếu muốn nội suy service variable vào TraceQL, phải dùng formatter phù hợp cú pháp TraceQL và hỗ trợ của plugin, nhất là khi service multi-value. Không tự đưa chuỗi regex dùng cho Prometheus vào phép so sánh TraceQL rồi coi đó là cùng ngữ nghĩa.

**Quy trình an toàn:** Mở Tempo Explore, thử service/attribute thật trước; sau đó cấu hình link/correlation với biến đã chọn và kiểm tra đường đi bằng dữ liệu thật.

### 14.5. Drilldown và thời gian

Một data link từ dashboard metrics vào Explore Loki/Tempo cần giữ:

- Time range bao phủ spike;
- service/environment/region phù hợp;
- trace ID nếu được liên kết;
- quyền datasource đích.

**Variable refresh không tự tạo correlation.** Nếu thiếu trace_id trong logs hoặc exemplars trong metrics, phải dùng filter thủ công hoặc bổ sung instrumentation, không kỳ vọng thứ tự dropdown giải quyết điều đó.

## 15. Phân biệt việc làm mới variable với dashboard auto-refresh

Đây là lỗi thường gặp khi dashboard có refresh=30s:

~~~text
Prometheus scrape             15s  → mẫu metrics mới
Dashboard auto-refresh       30s  → chạy lại panel queries
Query variable Refresh=Load        → options khi dashboard được tải
Query variable Refresh=Time        → options khi time range đổi theo trigger UI
Chained variable                   → options khi cha thay đổi
~~~

### 15.1. Tình huống pod mới được tạo

Tại 14:00, instance query trả pod-1 và pod-2. 14:02 pod-3 được triển khai. Dashboard auto-refresh mỗi 30s có thể cập nhật Time series của service, nhưng **instance dropdown** không nhất thiết tự xuất hiện pod-3 nếu không có sự kiện làm mới biến.

Muốn giám sát instance membership động cần:

- Query variable phù hợp chính sách refresh;
- cách để người trực cập nhật lại dashboard/biến;
- hoặc panel dựa trực tiếp trên group labels mà không cần liệt kê mọi instance trong dropdown.

### 15.2. Tình huống đổi time range lịch sử

Người trực chọn Last 24h để xem outage cũ. Một variable **Top service** tính theo $__range cần cập nhật theo 24h, trong khi variable **environment** cố định không cần query lại chỉ vì đổi time picker.

Không chọn On time range change cho mọi biến theo thói quen; với nhiều chained variables, làm vậy có thể khiến mỗi lần zoom time range phát sinh hàng loạt queries không cần thiết.

### 15.3. Refresh nhanh chưa chắc có dữ liệu mới

Nếu Prometheus scrape 60s nhưng dashboard auto-refresh 5s, nhiều lần truy vấn panel có thể nhận cùng sample. Tương tự, Loki và Tempo có thể ingest trễ hoặc sampling; việc refresh danh sách service không làm logs/traces đã bị drop xuất hiện lại.

## 16. Chi phí query variables và cardinality

Một dashboard có **8 variables**, trong đó 6 query tới Prometheus với nhiều labels và phụ thuộc tuyến tính. Nếu mỗi lần load hoặc đổi time range đều query lại tất cả, việc mở dashboard có thể chậm, nhất là khi biến con phải đợi cha.

### 16.1. Nguồn gây tải

- Query label values trên metric có cardinality lớn.
- Query results dùng topk, rate, increase trên time range dài.
- Multi-value All mở rộng lựa chọn đến hàng nghìn services/instances.
- Chuỗi phụ thuộc sâu, nhiều query đồng thời hoặc tuần tự.
- Các biến khác nhau lặp cùng một API lookup.
- Datasource ở backend remote với latency cao.
- Query bị refresh không cần thiết khi chỉ đổi time picker.

### 16.2. Cách tối ưu có chủ đích

1. **Dùng Custom variable** cho danh sách gần như cố định.
2. Với biến động theo nhãn, dùng **Label values** thay vì biểu thức tính toán tốn kém khi đủ đáp ứng yêu cầu.
3. Chọn một metric inventory ổn định để tìm services/instances, tránh quét toàn bộ metrics.
4. **Đặt biến cha hẹp trước biến con**, để query con lọc theo environment/cluster sớm.
5. Chọn **On dashboard load** cho danh sách không phụ thuộc thời gian; chỉ chọn **On time range change** khi options thực sự theo time range.
6. Tránh variable theo request ID, trace ID hoặc raw URL có giá trị cardinality rất cao.
7. Không bắt buộc các biến ít giá trị phải hiển thị nếu có thể dùng defaults/links ổn định.
8. Giới hạn số lựa chọn hiển thị khi phù hợp, nhưng đừng tưởng UI limit đồng nghĩa backend chưa query toàn bộ.
9. Đo thời gian tải options và panel query, so sánh trước/sau thay đổi.
10. Nếu có nhiều datasource, kiểm tra giới hạn/rate limit và quyền ở backend.

### 16.3. Chuỗi cha quá sâu và độ trễ

Nếu environment → cluster → namespace → service → instance, một lần đổi environment có thể kích hoạt nhiều lần truy vấn dữ liệu. Không phải lúc nào tăng chuỗi biến cũng tốt.

Cân nhắc:

- Gộp bớt biến không có ý nghĩa lựa chọn với người vận hành.
- Cố định environment/region ở dashboard chuyên trách.
- Dùng dashboard links hoặc drilldown cho những lựa chọn hiếm gặp.
- Tạo dashboard overview đơn giản và dashboard triage chuyên sâu.

Mục tiêu là **thời gian tìm được dữ liệu hữu ích**, không phải số lượng dropdown nhiều nhất.

## 17. Chẩn đoán lỗi theo hiện tượng

| Hiện tượng | Giả thuyết đầu tiên | Cách kiểm tra |
|---|---|---|
| Đổi environment nhưng cluster không đổi | Query cluster không tham chiếu environment; dependency không nhận diện | Xem query variable và thử đổi cha |
| Đổi job, instance list vẫn cũ | Sai matcher hoặc giá trị cũ còn được chọn | Kiểm tra query sau nội suy và preview |
| Dropdown trống trên production | Không có label/metric, thiếu quyền, time range hoặc datasource sai | Explore với datasource thật |
| Panel No data dù dropdown có option | Option không còn series trong time range; filter sai | So label values với PromQL panel tại end |
| Mỗi lần zoom time range dashboard rất chậm | Quá nhiều biến đặt On time range change | Đo variable queries, đổi policy có mục tiêu |
| Auto-refresh panel nhưng dropdown không xuất hiện pod mới | Auto-refresh không đồng nghĩa variable options refresh | Kiểm tra policy/triggers và reload |
| Service từ môi trường cũ vẫn được chọn | Chained variable/current selection stale | Thử chuyển cha qua lại, reset selection phù hợp |
| Multi-value cho panel trả No data | Dùng = thay vì =~, hoặc escape sai | Kiểm tra regex formatting/Query Inspector |
| All chọn quá nhiều services, query timeout | Cardinality/range quá lớn | Lọc theo env, giảm scope, cân nhắc không bật All |
| Tên service đúng ở Prometheus, Loki trống | Tên label/value khác giữa các nguồn | Kiểm tra schema Loki/Tempo thực |
| Viewer không thấy datasource như Admin | Quyền/RBAC/tenant | So vai trò, datasource UID và chính sách |
| Variable đã lưu rồi reload chọn giá trị lạ | URL parameters, saved current value hoặc fallback | Mở dashboard không tham số và kiểm tra defaults |
| Sort alphabetically làm mất thứ tự Top N | Query ranking và sort options là hai tầng | Ghi rõ tiêu chí, kiểm tra preview |
| Query variable không thay khi time picker đổi | Refresh không phải On time range change, hoặc query không dùng thời gian | Kiểm tra query/options và policy |
| Câu lệnh variable nặng | Regex quá rộng, query_result xử lý nhiều series | Dùng label values/scope hẹp, tối ưu backend |

**Chẩn đoán đúng tầng:** Trước khi sửa panel, xác minh variable options. Trước khi quy lỗi refresh, xác minh query variable có dữ liệu thực. Trước khi quy lỗi datasource, kiểm tra permissions, labels và time picker.

## 18. Lab thực hành: chọn đúng thời điểm cập nhật và thứ tự biến

### 18.1. Điều kiện đầu vào

Môi trường có Grafana và Prometheus datasource mà người học có quyền query. Lab không đòi hỏi Loki/Tempo phải tồn tại, nhưng có phần tùy chọn nếu đã ingest dữ liệu.

Nếu chưa có metric checkout, dùng **up** và labels **job/instance** để thực hành. Không tự tạo dữ liệu production hoặc cố ý gây outage để thử dropdown.

### 18.2. Bước A — Lấy inventory từ Explore

Trong Explore:

~~~promql
up
~~~

Chọn time range Last 1h và ghi các job/instance có thật. Nếu dữ liệu trống, kiểm tra datasource, job scrape và labels thay vì bịa giá trị.

### 18.3. Bước B — Tạo job variable

- Chọn Query variable job trên Prometheus.
- Dùng Label values: metric up, label job.
- Đặt Refresh **On dashboard load**.
- Sort alphabetically nếu có nhiều job.
- Lưu và mở lại dashboard.

**Quan sát cần ghi:** options khi mở, datasource UID, giá trị mặc định, có/không có thay đổi sau reload.

### 18.4. Bước C — Tạo instance phụ thuộc job

- Query instance theo job:

~~~text
label_values(up{job=~"${job:regex}"}, instance)
~~~

- Đặt instance sau job.
- Đặt Refresh On dashboard load.
- Chọn job A, sau đó job B nếu có.
- Ghi danh sách instance tương ứng và value đang chọn.

**Mục tiêu:** Chứng minh biến con cập nhật khi biến cha thay đổi, khác với việc auto-refresh panel.

### 18.5. Bước D — Tạo panel kiểm chứng

~~~promql
up{job=~"${job:regex}", instance=~"${instance:regex}"}
~~~

Dùng Table hoặc Time series. Đổi lựa chọn job, instance và đối chiếu values/labels; không gọi đây là trạng thái nghiệp vụ checkout.

### 18.6. Bước E — So ba Refresh policies

Với một Query variable phù hợp (ví dụ job trong lab), lần lượt thử:

1. **Never**: lưu, reload, đổi time picker và quan sát options có đổi hay không.
2. **On dashboard load**: reload và ghi thời điểm options được cập nhật.
3. **On time range change**: chọn Last 15m rồi Last 24h và quan sát query/options.

Để nhìn thấy rõ biến đổi theo time range, dùng thêm một variable **time-dependent** trên metric có thật, chẳng hạn query_result trong mục 11 nếu backend có counter thích hợp. Nếu dataset ổn định, việc options vẫn giống nhau **không có nghĩa không refresh**; cần quan sát request/query trigger nếu UI cho phép.

### 18.7. Bước F — Cố tình đặt thứ tự khó hiểu rồi sửa

Trong dashboard lab:

1. Đặt **instance** trước **job** trên hàng dropdown.
2. Cho một người học thử chọn instance trước khi biết job.
3. Đổi lại **job → instance**.
4. Giải thích vì sao thứ tự mới phản ánh luồng quyết định và dependency.

Đừng sửa code hoặc JSON dashboard production chỉ để đảo thứ tự cho bài tập.

### 18.8. Bước G — Thử Multi-value và All

1. Bật Multi-value cho job nếu có nhiều job.
2. Dùng matcher regex trong panel và variable con.
3. Chọn hai jobs, xem kết quả instance.
4. Bật Include All (nếu được phép), thử query với All.
5. Kiểm tra response time/số series trước và sau.
6. Không để lựa chọn All làm query vô tình vượt phạm vi tổ chức.

### 18.9. Bước H — Kiểm tra sau khi lưu và mở lại

- Lưu dashboard trong thư mục lab.
- Mở lại ở trình duyệt/phiên phù hợp.
- Quan sát defaults và options sau load.
- Đổi time picker, chọn parent, kiểm tra child.
- Kiểm tra link mở từ dashboard khác có mang đúng URL variable parameters hay không.
- Nếu dashboard được provision, đối chiếu bản cấu hình đã được triển khai thay vì ghi đè thủ công bản được quản lý.

### 18.10. Bảng nghiệm thu

| Thử nghiệm | Kết quả cần ghi | Tiêu chí đạt |
|---|---|---|
| Explore up | Jobs, instances thực | Có nguồn dữ liệu kiểm chứng |
| Variable job | Query, refresh, options | Danh sách đúng datasource |
| Variable instance | Query phụ thuộc job | Đổi job → instances cập nhật |
| Thứ tự trên dashboard | job trước instance | Phù hợp luồng người dùng |
| Refresh Never | Hành vi sau reload/time picker | Không suy đoán từ tài liệu |
| Refresh On load | Hành vi khi mở dashboard | Query/options được quan sát |
| Refresh On time range | Hành vi khi đổi time picker | Có phép thử với query phụ thuộc thời gian |
| Panel up | Query sau nội suy, labels | Không bị lọc sai |
| Multi/All | Regex và scope | Query hợp lệ, đủ quyền |
| Tính mới dữ liệu | Scrape/panel refresh | Không nhầm với variable refresh |

**Tiêu chí hoàn thành:** người học nói được **tại sao chọn từng refresh policy**, chỉ ra **biến cha–con**, chứng minh order dùng được và biết cách nhận diện biến/option đã lỗi thời.

## 19. Case study: service mới xuất hiện sau rollout

### 19.1. Tình huống

Một dashboard checkout có variables:

~~~text
[environment=prod] [cluster=region-a] [service=checkout-v1] [instance=pod-17]
~~~

Lúc 14:00 người trực mở dashboard. 14:05 hệ thống rollout phiên bản mới, tạo instance **pod-18** và service label được đổi thành **checkout-v2** trong metric. Dashboard auto-refresh mỗi 30 giây.

14:08 người trực thấy RPS của service cũ giảm và query một instance cũ trả No data; instance dropdown vẫn chỉ có pod-17.

### 19.2. Chuyện gì đã xảy ra?

Những giả thuyết cần kiểm tra:

- Auto-refresh panels đã chạy nhưng **dropdown options chưa refresh**.
- Query service/instance chưa tham chiếu đúng environment/cluster.
- Biến con giữ một giá trị cũ không hợp lệ.
- Metric mới có labels version/service khác trước.
- Backend còn hoặc chưa có sample mới do scrape/discovery delay.
- Người trực đang chọn time range lịch sử hoặc datasource khác.

Không thể kết luận “checkout-v2 đã down” chỉ vì query lọc **checkout-v1/pod-17** không có dữ liệu.

### 19.3. Quy trình xử lý

1. Mở Explore, query metric không lọc service để xác nhận labels mới.
2. Xem settings của service/instance: query options, refresh policy và dependency.
3. Đặt environment/cluster/service/instance theo thứ tự logic.
4. Làm mới biến theo cách được UI/phiên bản hỗ trợ, mở lại dashboard nếu cần.
5. Chọn service/instance hợp lệ và so RPS, 5xx, p95 trong cùng thời gian.
6. Nếu dùng Loki/Tempo, xác nhận schema labels/attributes có tương thích service mới.
7. Thêm mô tả hoặc runbook cho trường hợp đổi nhãn sau rollout.

### 19.4. Thiết kế phòng ngừa

- Dùng service logical name ổn định nếu có thể; đặt version ở label riêng thay vì đổi danh tính service.
- Refresh các danh sách thay đổi theo rollout ít nhất khi load, và có cách cập nhật khi đang mở lâu.
- Cho phép lọc service/instance nhưng panel tổng quan vẫn xem service-level metrics mà không phụ thuộc một instance đã biến mất.
- Đặt độ mới của sample và trạng thái No data rõ ràng.
- Khi CI/CD đổi labels hoặc service discovery, có kiểm thử dashboard variables trong checklist rollout.

## 20. Khi dashboard được provision hoặc chia sẻ

### 20.1. Thứ tự và refresh là phần của cấu hình dashboard

Dashboard JSON/provisioning chứa định nghĩa variable, thứ tự các biến và lựa chọn refresh/sort. Với các dashboard do mã quản lý, cần kiểm tra thay đổi qua review/version control. Không chỉ sửa UI rồi giả định thay đổi sẽ sống qua lần provisioning tiếp theo.

Một nguyên tắc quản lý:

~~~text
Dashboard-as-code
  → Variables definitions (type, datasource, query, refresh, sort)
  → Ordered variable list (cha trước con)
  → Panels, transformations, links
  → Review, deploy vào staging/lab
  → Kiểm tra các trigger và dữ liệu thực
~~~

Không cần chỉnh trực tiếp định dạng nội bộ hoặc mã số enum refresh nếu có UI/config chính thức; các field/schema chi tiết có thể khác giữa phiên bản.

### 20.2. Saved value và URL override

Khi lưu dashboard hoặc tạo đường link, Grafana có thể lưu/ghi đè **current selection** bằng giá trị đã chọn hoặc URL parameters (tùy cài đặt và cách chia sẻ). Một người mở link có thể thấy lựa chọn khác với defaults mong đợi.

Khi test:

- Mở URL không có query parameters.
- Mở URL có các tham số variable đã định nghĩa.
- So variables của bản dashboard đã provision và bản chỉnh tay.
- Kiểm tra điều gì xảy ra nếu option trong URL không còn tồn tại.
- Không cho rằng URL có environment=prod đồng nghĩa đã cấp quyền truy cập production.

### 20.3. Đồng bộ Grafana môi trường khác nhau

Một dashboard được nhân từ lab sang prod có thể có:

- Prometheus datasource UID khác;
- nhãn environment khác;
- một số jobs/instances không tồn tại;
- permissions khác;
- Loki/Tempo dùng field tên khác.

Cần biến datasource, các query options và links phù hợp môi trường, thay vì chỉ copy dashboard JSON và đánh dấu “hoạt động” vì giao diện vẫn mở.

## 21. Bài tập tự đánh giá

### Bài tập A — Chọn refresh policy

Chọn **Never**, **On dashboard load** hoặc **On time range change**:

1. Custom variable environment có ba giá trị cố định.
2. Query variable job liệt kê jobs đang có trong Prometheus, không phụ thuộc time range.
3. Query variable top_service tính topk(increase(counter[$__range])).
4. Query variable instance phụ thuộc vào job đang chọn.
5. Danh sách cluster chỉ thay đổi theo cấu hình định kỳ, mỗi lần mở dashboard cần mới.

**Gợi ý:** (1) Danh mục tĩnh không cần query refresh; (2) Load; (3) Time range; (4) Load và dependency-trigger khi job đổi; (5) Load. Never cho một Query variable động cần có lý do rõ.

### Bài tập B — Vẽ đồ thị phụ thuộc

Các biến đang được hiển thị theo thứ tự:

~~~text
[instance] [service] [environment] [cluster]
~~~

Nhưng query dependencies là environment → cluster → service → instance.

Hãy đề xuất thứ tự mới, nêu vì sao tránh vòng phụ thuộc và mô tả khi environment đổi thì các danh sách nào cần được kiểm tra cập nhật.

### Bài tập C — Refresh panels khác refresh variables

Dashboard có auto-refresh 10s; Prometheus scrape 30s; query job đặt On dashboard load. Một pod xuất hiện năm phút sau khi mở dashboard.

1. Panel được chạy lại với tần suất nào?
2. Sample gốc xuất hiện theo tần suất nào?
3. Danh sách job/instance có chắc chắn tự thêm pod mới sau 10s không?
4. Người trực nên làm gì để xác minh danh sách mới?

**Đáp án định hướng:** Panel ~10s; scrape 30s; không đảm bảo variable query cập nhật theo auto-refresh. Cần kiểm tra trigger variable, reload hoặc cơ chế refresh được UI hỗ trợ.

### Bài tập D — Multi-value PromQL

Variable job có Multi-value, người dùng chọn **api** và **checkout**. Vì sao:

~~~promql
up{job="api,checkout"}
~~~

không tương đương với:

~~~promql
up{job=~"${job:regex}"}
~~~

Giải thích regex interpolation, Include All và rủi ro query quá rộng.

### Bài tập E — Time-dependent query variable

Variable top_service dùng increase(counter[$__range]) nhưng Refresh=On dashboard load. Người trực chuyển từ Last 15m sang Last 24h.

- Hành vi options có thể sai ở đâu?
- Nên chọn policy nào?
- Có cách nào kiểm chứng options thực sự được query lại?
- Có nên dùng top_service làm danh sách duy nhất để tìm mọi service lỗi không?

### Bài tập F — Thứ tự biến và quyền datasource

Một dashboard có biến datasource cho phép chọn giữa Prometheus lab và prod. Vì sao phải đặt datasource trước job/instance? Vì sao việc chọn datasource=prod không tự cấp quyền prod? Nêu bước kiểm tra khi job xuất hiện ở lab nhưng không xuất hiện ở prod.

### Bài tập G — Cross-signal drilldown

Prometheus dùng label service, Loki dùng service_name, Tempo dùng resource.service.name. Hãy mô tả đường đi từ lỗi 5xx ở checkout đến logs và trace, giữ service/environment/time. Giải thích vì sao một matcher PromQL dạng regex không thể chèn máy móc vào TraceQL.

### Bài tập H — Chi phí biến

Dashboard có 10 Query variables, 6 trong số đó chạy query_result(topk(...)) trên 30 ngày và Refresh=On time range change. Khi người trực zoom liên tục, dashboard chậm.

Hãy đề xuất ít nhất năm cải tiến, ưu tiên việc thay đổi policy theo ngữ nghĩa, dùng label values/inventory metric, lọc sớm theo scope, giảm cardinality và chuyển ranking thành panel riêng nếu không cần cho dropdown.

### Bài tập I — Đọc cấu hình sau khi lưu

Sau khi đã lưu dashboard và mở lại, job variable có giá trị checkout-v1 dù datasource hiện chỉ có checkout-v2. Hãy liệt kê nguồn của lựa chọn cũ: default saved selection, URL parameter, stale variable options, query filter, quyền hoặc data source đổi. Nêu các phép thử để phân biệt.

## 22. Checklist trước khi công bố dashboard

- [ ] Mục đích của từng variable rõ ràng, không dùng dropdown chỉ vì “có thể”.
- [ ] Biết loại variable: Query, Custom, Data source, Interval, Text box hoặc khác.
- [ ] Với Query variable, có lý do chọn Never/On load/On time range change.
- [ ] Không nhầm variable refresh với dashboard auto-refresh, query step hay scrape interval.
- [ ] Variables dùng time-dependent macros được làm mới theo đúng thay đổi time range.
- [ ] Tập options sau khi load được kiểm chứng từ datasource thực.
- [ ] Thứ tự hiển thị theo cha → con, thuận với người trực.
- [ ] Đồ thị phụ thuộc không có vòng và không có tham chiếu sai tên.
- [ ] Sort trong dropdown được phân biệt với thứ tự variables.
- [ ] Multi-value và Include All dùng đúng matcher/formatter, không mở scope ngoài ý định.
- [ ] Các biến con không giữ lại option thuộc parent environment cũ mà không báo.
- [ ] Lựa chọn đã lỗi thời sau deployment được xử lý hoặc hiển thị rõ.
- [ ] Có kế hoạch kiểm tra labels mới và sample freshness khi backend thay đổi.
- [ ] Query variables không gây tải không cần thiết hoặc truy vấn cardinality quá cao.
- [ ] Datasource variable được đặt trước các biến phụ thuộc và kiểm tra permissions.
- [ ] Prometheus, Loki, Tempo được dùng theo schema labels/attributes thật.
- [ ] Data links giữ time range, service/environment và quyền truy cập.
- [ ] URL overrides, saved current selection và defaults đã được thử.
- [ ] Dashboard được provision có cấu hình variables/order đúng với bản reviewed.
- [ ] Đã thử trường hợp có options, không có options, No data, filter sai và quyền hạn chế.
- [ ] Có mô tả để người xem biết panel đang query phạm vi nào.
- [ ] Không đưa token, mật khẩu hoặc thông tin nhạy cảm vào variable/query/URL.

## 23. Ghi nhớ

**Refresh của variable** quyết định khi nào Grafana lấy lại **tập options**; **đổi giá trị biến** làm thay các bộ lọc và có thể kích hoạt cập nhật **biến con**; **dashboard auto-refresh** làm mới panel queries; **Prometheus/Loki/Tempo ingestion** là việc riêng của nguồn dữ liệu. Những cơ chế này không thay thế nhau.

**Thứ tự biến** nên phản ánh quan hệ cha → con và quá trình ra quyết định của người vận hành. Đồng thời phải phân biệt **thứ tự các dropdown**, **sort của options** và **thứ tự phụ thuộc query**. Hãy thiết kế theo dữ liệu/labels thực, chọn Refresh theo mức độ động và sự phụ thuộc time range, kiểm chứng sau khi load, sau khi đổi biến cha và khi chọn khoảng lịch sử. Một dashboard đáng tin không chỉ có dropdown hoạt động: nó giúp người xem luôn biết **đang xem nguồn nào, phạm vi nào, vào thời điểm nào và dữ liệu đã đủ mới để kết luận hay chưa**.
