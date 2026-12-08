# Xây dựng chuỗi phụ thuộc giữa môi trường, cụm và dịch vụ

> **Chương:** Biến dashboard  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard vận hành thường theo dõi nhiều **môi trường** (`staging`, `production`), mỗi môi trường có nhiều **cụm** (cluster), và mỗi cụm triển khai nhiều **dịch vụ**. Nếu người xem vừa chọn `staging` nhưng ô Service vẫn cho phép chọn một dịch vụ chỉ tồn tại ở production, dashboard rất dễ hiện **No data** hoặc, nghiêm trọng hơn, thể hiện dữ liệu ở phạm vi không mong muốn.

Grafana cho phép tạo **dashboard variables** và nối chúng thành một chuỗi phụ thuộc (*chained variables*, *cascading variables*). Trong bài này, các lựa chọn tuân theo thứ tự:

~~~text
Environment  →  Cluster  →  Service
      │              │          │
      └──────────────┴──────────┴────→ Queries của các panels
~~~

Khi thay Environment, danh sách Cluster được lấy lại trong phạm vi môi trường mới; khi thay Cluster, danh sách Service được lấy lại theo cả Environment lẫn Cluster. Cuối cùng, các panel dùng **đồng thời ba lựa chọn** để truy vấn Prometheus, và có thể giữ cùng ngữ cảnh khi mở Loki/Tempo nếu hệ thống đã cấu hình tương quan.

**Mục tiêu học tập:** Người học thiết kế được ba Query variables có phụ thuộc đúng, hiểu cách Grafana nội suy biến trong PromQL, xử lý Single/Multi-value/Include All, thiết lập refresh, kiểm thử các trường hợp thiếu dữ liệu, hạn chế lỗi chọn nhầm môi trường và bảo trì chuỗi biến khi dashboard được provisioning.

## 1. Vì sao cần chuỗi biến thay vì ba ô lựa chọn độc lập?

Giả sử đội vận hành có danh mục dịch vụ sau:

| Environment | Cluster | Services |
|---|---|---|
| `staging` | `stg-a` | `checkout`, `payment` |
| `staging` | `stg-b` | `inventory`, `search` |
| `production` | `prod-east` | `checkout`, `payment`, `inventory` |
| `production` | `prod-west` | `checkout`, `search` |

Nếu ba biến không phụ thuộc, một người có thể chọn `Environment=staging`, `Cluster=prod-east` và `Service=payment`. Đây là một tổ hợp không tồn tại, nhưng query vẫn được Grafana gửi đi; panel có thể trống và khiến người xem tưởng service mất telemetry.

Khi có phụ thuộc đúng, chọn `staging` chỉ đưa ra `stg-a` và `stg-b`. Chọn `stg-b` thì Service chỉ còn `inventory` và `search`. Giá trị lựa chọn thay đổi **theo dữ liệu thực từ nguồn**, không phải danh sách viết cứng cho toàn bộ tổ chức.

### Mô hình quan hệ

~~~mermaid
flowchart TD
    ENV["Query variable: environment"] --> CL["Query variable: cluster"]
    ENV --> SVC["Query variable: service"]
    CL --> SVC
    ENV --> P["Panel queries"]
    CL --> P
    SVC --> P
    P --> MET["Prometheus: metrics"]
    P --> LOG["Loki: logs nếu nhãn tương thích"]
    P --> TRACE["Tempo: traces qua liên kết/correlation phù hợp"]
~~~

**Phụ thuộc một chiều:** `cluster` tham chiếu `environment`, còn `service` tham chiếu `environment` và `cluster`. Không tạo một vòng như `environment` lại phụ thuộc `service`, vì thứ tự đánh giá và khả năng chọn giá trị sẽ không còn rõ ràng.

## 2. Chuẩn bị tên biến và một nguồn nhãn nhất quán

Trước khi thao tác với UI, thống nhất **tên biến** trong dashboard và **tên label thực sự có trong data source**. Chúng là hai lớp khác nhau:

| Mục | Tên dùng trong bài | Nguồn gốc |
|---|---|---|
| Dashboard variable 1 | `environment` | Tên do người thiết kế dashboard đặt |
| Dashboard variable 2 | `cluster` | Tên do người thiết kế đặt |
| Dashboard variable 3 | `service` | Tên do người thiết kế đặt |
| Prometheus label 1 | `environment` | Label thật trên metric |
| Prometheus label 2 | `cluster` | Label thật trên metric |
| Prometheus label 3 | `service` | Label thật trên metric |

Ba tên label ở cột cuối **chỉ là giả định của môi trường thực hành**. Hệ thống thật có thể dùng `env`, `k8s_cluster_name`, `namespace`, `service_name` hoặc cách gắn nhãn khác. Đừng sửa biến cho giống ví dụ trước khi kiểm tra bằng Explore.

### Metric danh mục mẫu

Để học cơ chế cascade, giả sử Prometheus có một metric cung cấp thông tin danh mục:

~~~promql
service_info{environment="staging",cluster="stg-a",service="checkout"}
service_info{environment="staging",cluster="stg-a",service="payment"}
service_info{environment="staging",cluster="stg-b",service="inventory"}
service_info{environment="staging",cluster="stg-b",service="search"}
service_info{environment="production",cluster="prod-east",service="checkout"}
service_info{environment="production",cluster="prod-east",service="payment"}
service_info{environment="production",cluster="prod-east",service="inventory"}
service_info{environment="production",cluster="prod-west",service="checkout"}
service_info{environment="production",cluster="prod-west",service="search"}
~~~

Đây là **danh sách các series giả định**, không phải cú pháp một truy vấn PromQL gồm chín dòng. Chỉ số `service_info` không được Prometheus hay Grafana tự cung cấp. Trong hệ thực, chọn một metric **có đủ cả ba labels** và phản ánh các tổ hợp thực tế, hoặc dùng một nguồn service inventory phù hợp được đội vận hành xác minh.

Nếu ứng dụng chỉ phát `http_requests_total{service="checkout"}` mà không có label environment/cluster, chuỗi biến ba cấp **không thể được xây dựng chính xác chỉ từ metric đó**. Cần bổ sung metadata ở collector/recording pipeline hoặc dùng nguồn danh mục khác; không cố đoán cluster từ tên service.

### Kiểm tra nhãn trước khi tạo biến

Trong **Explore → Prometheus**, chạy một query tối thiểu:

~~~promql
service_info
~~~

Xem series và labels ở chế độ Table, xác nhận:

1. Có `environment`, `cluster` và `service` đúng kiểu string, không rỗng.
2. Một service có thể tồn tại ở nhiều cluster hoặc environment: đây là điều bình thường.
3. Các tổ hợp thật khớp inventory; nhãn cũ/instance đã bị loại bỏ có thể vẫn có dấu vết tùy cách lưu trữ và thời điểm query.
4. Có quyền truy vấn data source; nếu không, bước Save & test của data source thành công chưa đủ chứng minh dữ liệu tồn tại.

Nếu không có `service_info`, thay toàn bộ ví dụ tiếp theo bằng metric **có đủ labels** trong lab; ghi rõ tên metric thực tế đã dùng. Tránh trộn metric catalog với metric traffic không có cùng nhãn.

## 3. Tạo biến cha `environment`

Vào dashboard cần sửa → **Settings** → **Variables** hoặc **Dashboard settings → Variables** tùy phiên bản; chọn **Add variable**. Tạo một **Query variable**:

| Thuộc tính | Giá trị mẫu | Mục đích |
|---|---|---|
| **Type** | Query | Lấy lựa chọn từ data source |
| **Name** | `environment` | Dùng trong query bằng `$environment` hoặc `${environment}` |
| **Label** | Environment | Tên người dùng thấy |
| **Data source** | Prometheus được phép truy vấn | Cùng nguồn nhãn của bài |
| **Query type** | Label values (hoặc Classic query) | Liệt kê giá trị của một label |
| **Metric** | `service_info` | Giới hạn nguồn danh mục |
| **Label** | `environment` | Chỉ lấy các môi trường có trong metric |
| **Refresh** | On dashboard load | Cập nhật danh sách khi mở dashboard |
| **Sort** | Alphabetical, tùy UI | Giữ menu dễ dự đoán |
| **Multi-value / Include All** | Tắt cho lượt học đầu | Kiểm tra tuyến phụ thuộc đơn giản |

Ở **Classic query** của Prometheus variable editor, biểu thức tương đương:

~~~text
label_values(service_info, environment)
~~~

`label_values(...)` ở đây là **cú pháp truy vấn biến do Grafana hỗ trợ**, **không phải** một hàm PromQL chạy nguyên văn trong Prometheus Expression Browser. Nếu phiên bản có query editor theo các trường **Query type / Metric / Label**, hãy chọn các trường tương ứng thay vì dán vào ô không dành cho Classic query.

Chọn **Run query/Preview values** khi UI cung cấp. Kết quả mong đợi là `production` và `staging`. Đặt một giá trị mặc định thích hợp cho lab, ví dụ `staging`, và lưu.

**Lưu ý:** Khi danh sách môi trường thay đổi theo quyền hoặc quá trình ingest, “không xuất hiện trong menu” có thể là **không có dữ liệu catalog** chứ không phải môi trường không tồn tại. Không dùng query variable như một nguồn chân lý duy nhất cho inventory hay quyền truy cập.

## 4. Tạo biến `cluster` phụ thuộc `environment`

Tạo tiếp một **Query variable** tên `cluster` và label hiển thị **Cluster**, sử dụng cùng Prometheus data source.

Ở Classic query, viết:

~~~text
label_values(
  service_info{environment=~"${environment:regex}"},
  cluster
)
~~~

Biểu thức này yêu cầu Grafana tìm những giá trị label `cluster` **trong các series của metric `service_info` khớp môi trường đã chọn**.

| Giá trị của `environment` | Giá trị `cluster` mong đợi |
|---|---|
| `staging` | `stg-a`, `stg-b` |
| `production` | `prod-east`, `prod-west` |

### Tại sao dùng toán tử `=~` thay vì `=`?

Với một giá trị như `staging`, cả selector `environment="staging"` và `environment=~"staging"` đều có thể khớp. Nhưng nếu sau này bật **Multi-value** hoặc **Include All**, biến có thể được Grafana nội suy thành **biểu thức chính quy** đại diện nhiều lựa chọn, chẳng hạn `(staging|production)`.

Vì vậy, khi truy vấn theo biến có khả năng đa chọn, dùng:

~~~promql
environment=~"${environment:regex}"
~~~

Không dùng `environment="$environment"` cho mọi trường hợp, vì biểu thức nhiều giá trị có thể trở thành một chuỗi ký tự không khớp label nào.

### Ý nghĩa của `:regex`

`${environment:regex}` yêu cầu Grafana **định dạng giá trị biến như regex** (bao gồm xử lý/escape thích hợp cho các giá trị khi dùng nhiều lựa chọn). Cách này làm rõ ý định và dễ đọc hơn khi phải kiểm tra nội suy. Chỉ dùng ở nơi có hỗ trợ cú pháp biến Grafana, ví dụ query editor; bản thân Prometheus không hiểu dấu `$`.

Khi đã tạo biến `environment` trước, Grafana nhận diện tham chiếu trong query của `cluster` và tự quản lý phụ thuộc. **Đừng đặt tên biến giống hàm tích hợp** hoặc dùng nhầm chữ hoa/thường giữa tên khai báo và tham chiếu.

Sau khi lưu, quay về dashboard: chuyển Environment từ staging sang production và mở menu Cluster. Nếu vẫn thấy `stg-a` trong production, kiểm tra query, kiểu nội suy và việc refresh biến phụ thuộc.

## 5. Tạo biến `service` phụ thuộc cả `environment` và `cluster`

Tạo Query variable thứ ba:

| Thuộc tính | Giá trị |
|---|---|
| **Name** | `service` |
| **Label** | Service |
| **Data source** | Cùng Prometheus |
| **Query type** | Label values / Classic query |
| **Sort** | Alphabetical |
| **Refresh** | On dashboard load; biến phụ thuộc cập nhật khi cha thay đổi |

Trong Classic query:

~~~text
label_values(
  service_info{
    environment=~"${environment:regex}",
    cluster=~"${cluster:regex}"
  },
  service
)
~~~

Kết quả mong đợi với bài lab:

| Environment | Cluster | Service có thể chọn |
|---|---|---|
| staging | stg-a | checkout, payment |
| staging | stg-b | inventory, search |
| production | prod-east | checkout, inventory, payment |
| production | prod-west | checkout, search |

Biến `service` phải tham chiếu **cả hai biến cha**. Chỉ tham chiếu `cluster` có thể không đủ vì các tổ chức thường **tái sử dụng cùng tên cluster** ở nhiều region, environment hoặc tenant. Query luôn nên giữ đủ **phạm vi danh tính (scope)** mà hệ thống dùng để phân biệt dịch vụ.

### Kiểm tra luồng phụ thuộc

~~~mermaid
flowchart TD
    A["environment = staging"] --> B["cluster: stg-a hoặc stg-b"]
    B --> C{"Người dùng chọn cluster?"}
    C -->|"stg-a"| D["service: checkout, payment"]
    C -->|"stg-b"| E["service: inventory, search"]
    A2["environment = production"] --> B2["cluster: prod-east hoặc prod-west"]
    B2 --> C2{"Người dùng chọn cluster?"}
    C2 -->|"prod-east"| D2["service: checkout, payment, inventory"]
    C2 -->|"prod-west"| E2["service: checkout, search"]
~~~

**Không cần xây ba biến bằng Custom variable** với danh sách cứng nếu catalog thay đổi thường xuyên. Query variables phản ánh dữ liệu hiện có, còn Custom variables phù hợp khi tập lựa chọn cố định và được quản lý thủ công. Nếu dùng Custom variable cho Environment, các biến Cluster/Service vẫn có thể dùng nó làm biến cha.

## 6. Dùng đồng thời ba biến trong truy vấn panel

Tạo một Time series panel **HTTP requests/s** lấy từ Prometheus. Giả sử ứng dụng xuất counter `http_requests_total` với **cùng các labels** như metric danh mục:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` giúp Grafana chọn cửa sổ `rate()` phù hợp với scrape interval/độ phân giải theo cấu hình Prometheus; nó không phải một giá trị environment/cluster/service. Query đã tổng hợp `sum by (service)` để giữ **một series theo service** trong phạm vi được chọn; nếu đang chọn nhiều cluster có cùng service name, các series của service đó có thể bị cộng lại.

### Tránh gộp nhầm các service khác cụm

Nếu dashboard cho phép chọn **nhiều cụm**, các service cùng tên ở hai cluster có thể bị gộp vì chỉ dùng `by (service)`. Muốn nhìn riêng:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Trong Grafana, đặt **Legend** tương ứng, ví dụ:

~~~text
{{environment}} / {{cluster}} / {{service}}
~~~

**Ngữ nghĩa quyết định phép tổng hợp:** Nếu mục tiêu hỏi traffic tổng cộng của service qua mọi cluster, gộp theo service có thể hợp lý; nếu hỏi cluster nào chậm/lỗi, phải **giữ label cluster**. Đừng dùng một cách tổng hợp cho cả hai câu hỏi mà không ghi rõ.

### Thêm panel HTTP 5xx ratio

Khi dữ liệu có label `status`:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Kết quả là tỷ số từ 0 đến 1 **khi có mẫu số hợp lệ**; đặt unit **Percent (0.0–1.0)**. Nếu không có chuỗi 5xx hoặc không có lưu lượng, Prometheus có thể trả series thiếu/null thay vì một số 0; không dùng variable hoặc value mapping để che việc thiếu telemetry.

### Kết quả expected của panel

| Dashboard selection | Query thực tế nên giới hạn ở | Điều người xem thấy |
|---|---|---|
| staging → stg-a → checkout | checkout trong staging/stg-a | Chỉ traffic của checkout đúng cluster |
| staging → stg-b → inventory | inventory trong staging/stg-b | Traffic của inventory |
| production → prod-west → search | search trong production/prod-west | Traffic của search |
| production → prod-east → checkout + payment | Hai service trong cùng cluster | Hai series, nhãn rõ |

Nếu data source traffic không có nhãn `cluster` hoặc `environment` trong query nhưng catalog có, các selector này sẽ không khớp. Khi đó cần sửa instrumentation/metric relabeling hoặc chiến lược lấy dữ liệu, thay vì xóa bộ lọc cho dễ hiện đường và vô tình trộn môi trường.

## 7. Single-value, Multi-value và Include All

Sau khi luồng đơn chọn chạy đúng, cân nhắc cho phép **Multi-value** và **Include All** theo vai trò dashboard.

| Biến | Gợi ý khởi đầu | Khi bật Multi-value | Lưu ý |
|---|---|---|---|
| `environment` | Single-value | Có thể so staging và production, nhưng cần cảnh báo về scope | Hiếm khi cần gộp dữ liệu khác môi trường trên dashboard vận hành thông thường |
| `cluster` | Single-value | So nhiều cluster trong cùng môi trường | Giữ nhãn cluster trong query nếu cần phân biệt |
| `service` | Multi-value | So nhiều dịch vụ cùng phạm vi | Có thể chọn nhiều service nhưng số series tăng |

### Sử dụng `Include All` an toàn

Khi bật **Include All**, Grafana thêm lựa chọn All cho biến. Giá trị được nội suy có thể đại diện **toàn bộ lựa chọn hiện có**, không nhất thiết là một label literal tên `All`. Với Prometheus, selector regex như:

~~~promql
service=~"${service:regex}"
~~~

cho phép nhiều service được chọn. **Không dùng `service="All"`** nếu không có label service thật tên All.

Tùy chọn **Custom all value** có thể được cấu hình thành một regex như `.*` trong những trường hợp thích hợp, nhưng cách áp dụng/escape phụ thuộc loại biến và cấu hình; cần **đọc query đã nội suy** trong Inspector. Không mặc định chuỗi wildcard luôn an toàn: `.*` có thể khớp label rỗng hoặc mở rộng phạm vi vượt ngoài ý định nếu bộ lọc environment/cluster khác bị thiếu.

### Một giới hạn tinh tế khi Multi-value ở nhiều cấp

Nếu chọn Environment = `staging,production` và Cluster = `stg-a,prod-east`, truy vấn:

~~~promql
service_info{
  environment=~"(staging|production)",
  cluster=~"(stg-a|prod-east)"
}
~~~

lọc theo **hai tập giá trị độc lập**, không ghi nhớ rằng `stg-a` “đi cùng” staging và `prod-east` “đi cùng” production. Nếu một tên cluster trùng giữa environments hoặc một bộ lọc tạo tổ hợp khác, query sẽ lấy **mọi series khớp đồng thời hai điều kiện**, không phải danh sách các cặp environment–cluster được chọn.

Đây không nhất thiết là bug: đó là ngữ nghĩa của phép lọc labels. Nếu người vận hành cần **chọn đúng các cặp môi trường/cụm** thay vì các tập độc lập, nên giới hạn chỉ một Environment trong mỗi phiên dashboard hoặc thiết kế một **biến ghép (composite key)** với dữ liệu và chiến lược lọc phù hợp. Không suy ra quan hệ cặp từ hai Multi-value variables riêng rẽ.

## 8. Refresh và thứ tự đánh giá của biến phụ thuộc

Grafana nhận diện biến tham chiếu trong query và cập nhật các Query variables phụ thuộc khi lựa chọn biến cha đổi. Nhưng với danh mục lấy từ data source, việc **refresh danh sách** vẫn phải được cấu hình và kiểm chứng.

### Các lựa chọn refresh thường gặp

| Lựa chọn của Query variable | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| **Never** | Không chủ động làm mới chỉ vì dashboard mở/time range thay đổi | Danh sách rất ổn định; có chiến lược cập nhật khác |
| **On dashboard load** | Làm mới khi dashboard được mở | Danh mục môi trường/cụm/service thay đổi theo triển khai |
| **On time range change** | Cũng truy vấn lại khi khoảng thời gian dashboard đổi | Danh sách phụ thuộc dữ liệu theo time range; cân nhắc chi phí |

Một biến tham chiếu biến cha thường **được làm mới khi biến cha thay đổi**, dù bạn cần kiểm tra hành vi thực trong phiên bản/plugin đang dùng. Tùy chọn Refresh này không thay thế cơ chế xử lý phụ thuộc khi người dùng chọn giá trị mới.

### Quy trình kiểm thử refresh

1. Mở dashboard với `environment=staging`, `cluster=stg-a`, `service=checkout`.
2. Chuyển environment sang `production`, mở dropdown Cluster.
3. Xác nhận `stg-a` không còn trong danh sách và chỉ còn `prod-east`, `prod-west` theo catalog.
4. Chọn `prod-west`, mở Service; xác nhận chỉ có `checkout`, `search`.
5. Chọn `search` và kiểm tra panel đang query đúng production/prod-west/search.
6. Tải lại dashboard hoặc mở bằng URL đã lưu biến; kiểm tra ba lựa chọn được phục hồi hoặc được cập nhật sang giá trị hợp lệ.
7. Thay time range và xem danh sách có thay đổi không; nếu có, xác định đây là **hành vi mong muốn** hay một side effect của query label values trong khoảng thời gian được hỗ trợ.

**Đừng dựa hoàn toàn vào màn hình hiển thị nhãn:** khi đổi biến cha, lựa chọn con cũ có thể không còn hợp lệ; UI phải được kiểm thử xem nó có reset sang giá trị hợp lệ, chuyển thành All, hay không còn lựa chọn. Nếu bảng điều khiển trống sau refresh, mở dropdown con và Query Inspector trước khi kết luận backend hết dữ liệu.

## 9. Chuẩn hóa danh mục và giữ khóa nhận diện đúng

Trong Kubernetes hoặc hệ thống nhiều cụm, labels có thể khác nhau giữa collector:

| Ý nghĩa | Tên nhãn có thể gặp | Cần quyết định |
|---|---|---|
| Environment | `environment`, `env`, `deployment_environment` | Một khóa canonical cho dashboard hoặc ánh xạ rõ |
| Cluster | `cluster`, `k8s_cluster_name`, `cluster_name` | Có trùng tên giữa regions/environments không? |
| Service | `service`, `service_name`, `app` | Tên có nhất quán giữa metrics, logs và traces không? |
| Namespace/tenant | `namespace`, `tenant` | Có cần thêm vào scope để tránh chọn nhầm không? |

**Tên hiển thị** có thể là `Production East`, còn giá trị kỹ thuật là `prod-east`. Với Grafana **Custom variable** có cơ chế cặp **text/value** trong các phiên bản hỗ trợ; với Query variable Prometheus label values thông thường, giá trị lấy trực tiếp từ label. Không nên thay đổi text để che một ID sai vì query sẽ phụ thuộc giá trị thực.

### Không gộp nhầm service giữa hai clusters

Hai series:

~~~text
service_info{environment="production",cluster="prod-east",service="checkout"}
service_info{environment="production",cluster="prod-west",service="checkout"}
~~~

đều cùng tên `checkout` nhưng là **hai triển khai** khác nhau. Nếu muốn xem từng triển khai, cần giữ cả cluster trong:

- Query selector.
- Legend và bảng Table.
- Data link/URL khi chuyển dashboard.
- Alert/recording rule tùy hệ thống nếu được định nghĩa theo cluster.

Không chỉ dùng `service=checkout` để suy ra một thực thể duy nhất ở mọi environment.

## 10. Dùng chuỗi biến cho Loki và kết nối tới Tempo

Một dashboard observability thường có panel Prometheus cùng panel log Loki hoặc đường liên kết sang trace Tempo. Chuỗi biến vẫn có ích, nhưng **mỗi nguồn có mô hình nhãn/thuộc tính riêng**.

### Loki: truy vấn logs theo cùng phạm vi

Nếu Loki stream labels thực tế gồm `environment`, `cluster` và `service`, có thể viết:

~~~logql
{environment=~"${environment:regex}",cluster=~"${cluster:regex}",service=~"${service:regex}"}
  |= "error"
~~~

Query này lọc **log line chứa chuỗi `error`**, không mặc định bằng HTTP 5xx và không tạo ra tỷ lệ lỗi nếu không thực hiện phép đếm/aggregation riêng. Nếu Loki dùng `service_name` thay vì `service`, sửa đúng label ở LogQL; dashboard variable vẫn có thể tên `service` nếu **giá trị** tương ứng cùng hệ tên dịch vụ.

**Không cố dùng PromQL selector cho TraceQL.** Tempo truy vấn theo resource/span attributes, ví dụ `resource.service.name`, với cú pháp và tính năng phụ thuộc phiên bản. Mở traces từ một log có `trace_id` hoặc qua liên kết đã cấu hình thường đáng tin hơn việc xây một bộ lọc traces không có ID.

### Giữ ngữ cảnh khi liên kết sang dashboard/Explore

Khi thiết kế **Dashboard link** hoặc **Data link** tới dashboard dịch vụ khác, kiểm tra khả năng **Include current template variable values** và **Include current time range** trong UI nếu loại liên kết hỗ trợ. Với các biến tích hợp cho liên kết của Grafana, tùy phiên bản có thể dùng:

~~~text
${__all_variables}
${__url_time_range}
~~~

Ví dụ minh họa **phần query string của URL**, không phải URL production:

~~~text
?${__all_variables}&${__url_time_range}
~~~

Các biến đặc biệt chỉ được sử dụng ở **ngữ cảnh data link/URL được Grafana hỗ trợ**, không phải các macro PromQL. Khi chuyển dashboard, kiểm tra tên biến ở đích có giống nguồn hay không; nếu đích dùng `env` thay vì `environment`, không thể giả định giữ nguyên URL là đủ.

Đối với multi-value, cấu trúc URL có thể chứa nhiều tham số cùng tên. Sử dụng **chức năng của Grafana để tạo link**, thay vì tự ghép URL không encode các ký tự đặc biệt. Luôn kiểm tra time range, timezone, environment, cluster và quyền data source tại đích.

## 11. Variable không phải phân quyền và không phải bộ lọc an toàn tuyệt đối

Biến dashboard là cơ chế **chọn phạm vi xem dữ liệu**, không phải một **authorization boundary**. Người có quyền truy vấn data source có thể chạy query khác trong Explore hoặc một dashboard khác, bất kể dropdown đang chọn `staging`.

Vì vậy:

- Nếu tổ chức cần ngăn truy cập production, thực thi ở **quyền Grafana/data source/backend** và mô hình tenant phù hợp, không chỉ ẩn production khỏi dropdown.
- Đừng dùng một **Custom All value** quá rộng mà vô tình kéo dữ liệu qua tenant/cluster không mong muốn.
- Không coi biến `environment` là đảm bảo tách môi trường nếu các metric không gắn nhãn hoặc nhãn có thể bị thiếu.
- Không đưa token, password hoặc danh sách bí mật vào giá trị variable, URL chia sẻ hoặc link tới Explore.
- Với SQL data sources, nội suy biến có các quy tắc escape/formatter riêng; không sao chép nguyên cách viết regex của Prometheus vào chuỗi SQL rồi xem đó là kiểm soát an toàn.

**Tách trách nhiệm:** dashboard variable giúp lọc giao diện; query backend quyết định dữ liệu được yêu cầu; permission và tenant policy quyết định người dùng được phép lấy dữ liệu nào.

## 12. Chi phí truy vấn biến và cách tối ưu

Mỗi Query variable có thể yêu cầu data source trả danh sách giá trị nhãn. Với chuỗi ba cấp, việc đổi environment có thể dẫn đến **nhiều truy vấn biến phụ thuộc** và nhiều panel cùng refresh.

### Những cách tránh dashboard chậm

1. Dùng một **metric catalog có labels chọn lọc**, thay vì một metric cực nhiều series/labels có cardinality rất cao nếu không cần.
2. Giữ chuỗi **một chiều và ngắn**: environment → cluster → service; không tạo nhiều biến trùng chức năng.
3. Chỉ dùng **Refresh On time range change** khi danh sách cần gắn với time range; nếu không, On dashboard load thường đủ.
4. Dùng **Sort** nhất quán và hạn chế danh sách hàng nghìn giá trị nếu người xem không thể tìm hiệu quả.
5. Không đưa `trace_id`, `request_id`, `user_id` hoặc pod UID liên tục thay đổi vào Query variable danh mục dịch vụ; đây là các trường có cardinality cao và có thể nhạy cảm.
6. Khi cần Multi-value/All, hiểu rằng query panel có thể sinh **rất nhiều series**; giới hạn theo cluster/service và dùng aggregation có mục đích.
7. Đo thực tế bằng **Query inspector**, latency của data source, số series và hiệu năng dashboard thay vì khẳng định một cấu hình luôn nhanh hơn.
8. Khi danh mục không ổn định do các series cũ, cân nhắc **nguồn inventory được quản lý** thay vì suy toàn bộ tổ hợp từ metrics đã từng phát sinh.

Nếu dropdown đang có hàng nghìn services do một metric bị gắn nhãn sai, vấn đề không giải quyết bằng cách đổi màu panel. Cần sửa nhãn, cấu trúc service catalog hoặc phạm vi query biến.

## 13. Các lỗi thường gặp khi xây dựng biến phụ thuộc

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Cluster hiện cả `prod-east` dù Environment=staging | Query `cluster` không tham chiếu đúng `environment` | Mở definition; thêm matcher `environment=~"${environment:regex}"` |
| Service hiện mọi service sau khi đổi cluster | Query `service` chỉ lọc environment, thiếu cluster | Thêm điều kiện từ biến `cluster` |
| Preview values rỗng | Metric catalog không tồn tại/không có labels, chọn sai data source | Thử metric/labels trong Explore và sửa query |
| Variable có danh sách nhưng panel No data | Panel metric dùng tên label khác hoặc time range không có mẫu | Xem query đã nội suy và labels của metric panel |
| Chỉ có dữ liệu khi chọn một service, All thì trống | Dùng `=` với giá trị multi/regex thay vì `=~` | Đổi matcher phù hợp và kiểm tra nội suy |
| Value All bị coi là literal “All” | Query không xử lý all value/matcher đúng | Kiểm tra Custom all value và Inspector |
| Environment đổi nhưng Cluster còn giá trị cũ | Query phụ thuộc không đúng hoặc state/refresh chưa cập nhật | Xác nhận tên biến, tham chiếu, reload và preview values |
| Nhiều cluster có service trùng tên bị gộp | Query dùng `sum by (service)` | Giữ thêm `environment, cluster` trong group by |
| Mất một service chỉ vì ít traffic | Biến lấy từ metric lưu lượng thay vì inventory ổn định | Dùng catalog hoặc định nghĩa rõ danh sách chỉ gồm service đang phát metric |
| Menu có environment cũ/cluster đã xóa | Series/metadata vẫn tồn tại, chính sách retention/catalog chưa cập nhật | Kiểm tra nguồn nhãn và thời điểm, không coi menu là inventory hiện tại |
| Query variable quá chậm | Metric quá nhiều series hoặc nhiều lần refresh | Tối ưu selector/catalog, refresh và cardinality |
| Log panel không khớp service | Loki dùng nhãn `service_name` hoặc tên service khác Prometheus | Ánh xạ label thật; kiểm tra LogQL trong Explore |
| URL sang dashboard khác không giữ cluster | Link không truyền biến hoặc tên biến đích khác | Bật include variables/time range, kiểm tra tên/giá trị |
| Query service tạo vòng phụ thuộc | Trùng tên hoặc tham chiếu ngược tới biến con | Thiết kế đồ thị biến một chiều |
| Người xem vẫn truy vấn production qua Explore | Biến không phải phân quyền | Thiết lập quyền và tenant policy ở nguồn |
| Staging + production cùng chọn tạo kết quả khó hiểu | Multi-value là phép lọc theo các tập riêng, không lưu các cặp | Dùng single environment hoặc composite scope được thiết kế rõ |

**Quy trình gỡ lỗi chuẩn:** kiểm tra metric/labels nguồn → Preview values của environment → Preview values của cluster theo environment → Preview values của service theo hai biến cha → query panel sau nội suy → quyền/time range ở dữ liệu đích.

## 14. Bài thực hành: từ ba biến tới dashboard có thể điều tra

**Bối cảnh:** Dashboard `Service overview` phục vụ môi trường staging và production, có hai cluster mỗi môi trường. Hệ lab có Prometheus với một metric chứa labels environment, cluster, service; Loki/Tempo là phần mở rộng nếu dữ liệu có sẵn. Không cần thao tác với production thật để hoàn thành bài.

### Phần A — Xác nhận dữ liệu đầu vào

1. Trong Explore/Prometheus, xác nhận metric có đủ ba labels; nếu thiếu `service_info`, chọn metric thực tế đúng.
2. Viết bảng những tổ hợp environment–cluster–service có thật, ít nhất bốn tổ hợp và hai environments.
3. Kiểm tra có service xuất hiện trong hai clusters không; nếu có, ghi rõ vì sao cần giữ cluster làm scope.

### Phần B — Tạo chuỗi biến

4. Tạo Query variable `environment` dựa trên Label values của label environment, Refresh On dashboard load.
5. Tạo `cluster` với query phụ thuộc `environment`; thử staging/production.
6. Tạo `service` với query phụ thuộc cả `environment` và `cluster`; kiểm tra Preview values.
7. Đặt thứ tự control trên dashboard theo **Environment → Cluster → Service**. Không đổi tên biến sau khi đã viết query nếu chưa cập nhật tham chiếu.
8. Thử lần lượt các lựa chọn sau:

| Thao tác | Dữ liệu menu mong đợi |
|---|---|
| Environment = staging | Cluster: stg-a, stg-b |
| Cluster = stg-a | Service: checkout, payment |
| Cluster = stg-b | Service: inventory, search |
| Environment = production | Cluster: prod-east, prod-west |
| Cluster = prod-west | Service: checkout, search |
| Đổi về staging và chọn stg-a | Service không được giữ giá trị không hợp lệ từ prod-west |

### Phần C — Gắn vào panels

9. Tạo Time series panel `HTTP requests/s` dùng cả ba biến trong PromQL `rate()`; xác minh response labels đúng phạm vi.
10. Thêm một Table hoặc Time series cho tỷ lệ 5xx, đặt unit percent thang 0–1; kiểm tra khi không có traffic hoặc series lỗi.
11. Bật Multi-value **chỉ cho Service** trước; chọn hai service và kiểm tra hai series có tên đúng.
12. Nếu cần Multi-value Cluster, đổi aggregation sang `by (environment, cluster, service)` và xem legend phân biệt đúng các triển khai.
13. Thử All ở Service, dùng Query inspector để kiểm tra giá trị regex thật và số series trả về.
14. Nếu có Loki, thêm một panel logs theo cùng lựa chọn environment/cluster/service với **tên labels thật**.
15. Tạo dashboard/data link mang current variables và time range sang trang chi tiết, mở thử để kiểm tra scope.

### Phần D — Kiểm thử biên và bàn giao

16. Tạo tình huống service chỉ có trong một cluster; xác nhận không còn hiển thị ở cluster khác.
17. Tạm dùng một tên service sai trong lab để quan sát `No data`; phân biệt với `0 requests/s`.
18. Reload dashboard, đổi time range, bật/tắt All, xác nhận query biến phụ thuộc và panel vẫn đúng.
19. Thử một user không có quyền production nếu môi trường hỗ trợ; giải thích tại sao ẩn lựa chọn production không đủ để bảo mật.
20. Nếu dashboard được quản lý bằng Git/provisioning, **export cấu hình từ phiên bản Grafana đang dùng**, đưa phần variables và panels về nguồn quản lý đã thống nhất; không sửa các tệp khác của module bài học.

### Bằng chứng cần nộp

| Tiêu chí | Bằng chứng |
|---|---|
| Nguồn labels hợp lệ | Tên metric và ba labels được kiểm chứng |
| Environment query | Có staging, production với phạm vi phù hợp |
| Cluster query | Có tham chiếu environment và menu đổi đúng |
| Service query | Có tham chiếu environment + cluster |
| Thứ tự và giá trị mặc định | Menu Environment → Cluster → Service, giá trị hợp lệ |
| Panel query | PromQL có cả ba điều kiện, query nội suy đúng |
| Multi-value/All | Dùng matcher regex; không nhầm literal “All” |
| Không gộp nhầm | Giữ group by cluster khi so các triển khai |
| Liên kết liên tín hiệu (nếu có) | Loki/Tempo/dashboard đích giữ scope/time range |
| Tình huống lỗi | Có xử lý No data, tên nhãn sai và parent đổi |
| Quyền truy cập | Phân biệt variable filtering với authorization |

### Câu hỏi tự đánh giá

1. Vì sao ba biến độc lập có thể dẫn tới một tổ hợp Environment–Cluster–Service không tồn tại?
2. Tại sao biến `service` phải tham chiếu cả `environment` và `cluster` nếu tên cluster có thể bị tái sử dụng?
3. `label_values(service_info, environment)` là PromQL hay cú pháp truy vấn variable của Grafana?
4. Khi bật Multi-value, vì sao nên dùng `=~"${service:regex}"` trong selector Prometheus?
5. Sự khác nhau giữa **Refresh On dashboard load** và **On time range change** là gì?
6. Nếu `checkout` tồn tại ở hai clusters, `sum by (service)` cho kết quả nào, và phải sửa thế nào để tách riêng?
7. All ở biến `service` có nhất thiết đồng nghĩa mọi service toàn tổ chức không? Vì sao?
8. Nếu Loki có label `service_name` nhưng Prometheus có `service`, làm sao dùng cùng dashboard variable?
9. Khi đổi Environment từ staging sang production nhưng Cluster cũ vẫn hiện, nên kiểm tra những gì?
10. Nếu một người không được phép xem production nhưng có quyền Explore/Prometheus, chỉ xóa production khỏi dropdown có đủ không?
11. Khi chọn đồng thời hai environments và hai clusters, regex selectors có bảo toàn mối ghép từng cặp không?
12. Khi data link mở dashboard dịch vụ khác, làm sao xác nhận service và time range không bị mất?

## 15. Checklist sử dụng chuỗi biến trong vận hành

1. **Định nghĩa scope từ nghiệp vụ:** environment → cluster → service phản ánh triển khai thật, không chỉ giống thứ tự đặt ô.
2. **Chuẩn hóa nguồn labels:** metric danh mục có đủ labels; trường hợp thiếu nhãn phải xử lý ở telemetry/inventory.
3. **Tránh vòng phụ thuộc:** cluster chỉ phụ thuộc environment; service phụ thuộc environment và cluster.
4. **Dùng cú pháp variable đúng data source:** `label_values(...)` trong Grafana Prometheus variables, `${...:regex}` ở PromQL selectors thích hợp.
5. **Kiểm thử Single trước Multi/All:** chỉ mở rộng khi aggregation, legend và hiệu năng vẫn có nghĩa.
6. **Bảo toàn scope trong query:** chọn theo cả environment, cluster, service; giữ group by cluster khi cần so sánh từng triển khai.
7. **Chọn refresh phù hợp:** menu cập nhật khi nguồn thay đổi nhưng không truy vấn danh sách một cách vô ích.
8. **Xem query đã nội suy:** Preview values và Query inspector giúp phân biệt lỗi variable với thiếu metrics.
9. **Liên kết metrics–logs–traces có ngữ cảnh:** mapping labels/attributes, time range và quyền truy cập phải được kiểm chứng.
10. **Không nhầm lọc với bảo mật:** giới hạn truy cập ở Grafana/backend, không dựa vào dropdown.
11. **Chú ý cardinality và query cost:** dữ liệu qua All hoặc nhiều cluster có thể tăng rất mạnh.
12. **Bảo trì bằng cấu hình được kiểm tra:** kiểm thử thay tên nhãn, thêm cluster, xóa service, đổi biến và reload dashboard.

**Ghi nhớ:** Chuỗi biến phụ thuộc tốt giúp dashboard **chỉ đưa ra những lựa chọn hợp lệ và giữ đúng ngữ cảnh khi truy vấn**. Môi trường xác định các cụm; cụm và môi trường xác định dịch vụ; cả ba cùng đi vào query. Nhưng biến chỉ hỗ trợ trải nghiệm người dùng — tính đúng dữ liệu vẫn nằm ở labels/query/aggregation, và quyền truy cập vẫn phải được thực thi ở nơi phù hợp.

### Tài liệu tham khảo chính thức

- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Configure dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
