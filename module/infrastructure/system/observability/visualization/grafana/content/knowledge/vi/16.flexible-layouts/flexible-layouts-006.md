# Kiểm soát số panel phát sinh khi có nhiều lựa chọn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa **một panel dùng biến Multi-value** để lọc nhiều chuỗi và **repeated panels/rows** tạo thêm các bản hiển thị theo từng giá trị được chọn.
- Ước lượng số lượng panel sẽ xuất hiện khi chọn một, nhiều hoặc **All**, kể cả tình huống có nhiều nhóm row hoặc nhiều mẫu panel.
- Cấu hình **Repeat by variable**, **Repeat direction** và **Max per row** theo các tùy chọn mà phiên bản Grafana cung cấp; không nhầm giới hạn bố cục với giới hạn số panel.
- Thiết kế các biến service, environment, cluster và namespace với tập lựa chọn hữu hạn, lọc phụ thuộc đúng và cơ chế All được hiểu rõ.
- Nhận biết rủi ro của dashboard có quá nhiều panel: truy vấn lặp, tải Prometheus/Loki/Tempo, thời gian render, độ rộng biểu đồ, legend khó đọc và chi phí refresh.
- Lựa chọn giữa panel lặp, một panel nhiều series, Table, Top N, dashboard chi tiết hoặc Explore theo đúng câu hỏi điều tra.
- Kiểm chứng bố cục và dữ liệu thực bằng lựa chọn một/nhiều/All, Query inspector, người dùng có quyền Viewer và thao tác lưu hoặc provisioning.

## 1. Vì sao Multi-value có thể làm dashboard phình to?

Grafana cho phép tạo dashboard dùng chung cho nhiều dịch vụ bằng các biến như `environment`, `cluster`, `service` hoặc `instance`. Người trực có thể chọn:

~~~text
environment = production
service     = checkout, inventory, payment
~~~

Nếu panel chỉ dùng biến để lọc dữ liệu, **số panel có thể giữ nguyên**: một Time series vẽ ba đường service. Nếu thiết kế **Repeat panel by variable**, Grafana có thể **tạo một panel riêng cho mỗi giá trị được chọn**. Cả hai đều là cách hợp lệ, nhưng mang chi phí và trải nghiệm hoàn toàn khác nhau.

Ví dụ có một mẫu panel “HTTP 5xx/s theo service”:

| Người dùng chọn | Một panel, ba series | Repeat panel theo service |
| --- | --- | --- |
| checkout | Một panel chứa checkout | Một panel cho checkout |
| checkout + payment | Một panel chứa hai đường | Hai panel tương ứng |
| checkout + inventory + payment | Một panel chứa ba đường | Ba panel tương ứng |
| All | Một panel chứa các series thuộc tập All | Có thể sinh một panel cho mỗi lựa chọn mà All mở rộng thành |

**Lựa chọn All không phải một giá trị bảo đảm chỉ sinh một panel có nhãn “All”.** Với repeated panels thông thường, khi All được mở rộng thành nhiều giá trị, số bản lặp có thể tăng rất mạnh. Kết quả cần được kiểm tra trên đúng phiên bản, kiểu biến và nguồn options đang dùng.

> **Nguyên tắc thiết kế:** Chỉ nhân panel khi **mỗi nhóm thực sự cần một không gian trực quan độc lập**. Nếu mục tiêu chỉ là so sánh giá trị trên cùng thời điểm, hãy cân nhắc một panel có nhiều series hoặc một Table.

## 2. Phân biệt ba cách thể hiện nhiều đối tượng

### 2.1. Một panel, nhiều chuỗi

Một truy vấn PromQL có thể giữ nhãn service:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Nếu chọn checkout và payment, panel có thể có **hai series**; số panel không đổi. Đây thường là cách tốt khi phải **so sánh hai đường tại cùng time range và trục**.

Với Prometheus, `=~"${service:regex}"` là mẫu lọc multi-value của Grafana. Sau nội suy, nó có thể tương đương `service=~"checkout|payment"`. Tên labels/metric chỉ minh họa; trong hệ thống thật cần xác nhận chúng có dữ liệu và không trộn môi trường.

### 2.2. Một mẫu panel được lặp nhiều lần

Nếu bật **Repeat by variable: service**, cùng một mẫu panel sẽ được dựng cho từng service trong tập đang chọn. Về mặt khái niệm:

~~~text
Mẫu panel: HTTP 5xx/s – $service

Chọn: checkout + payment

  [HTTP 5xx/s – checkout]
  [HTTP 5xx/s – payment ]
~~~

Trong từng bản lặp, Grafana sử dụng **ngữ cảnh giá trị biến ứng với bản đó** để nội suy những chỗ có tham chiếu `$service`. Do vậy, cần kiểm tra cả **query đã nội suy** và tiêu đề của từng panel. Không chỉ đổi tiêu đề thành một service nhưng vẫn chạy query của toàn bộ services.

### 2.3. Repeat row: nhóm panel theo một chiều

Một **row** thường dùng để nhóm nhiều panel có cùng mục đích. Khi cấu hình lặp row theo biến (trong phiên bản/hệ bố cục có hỗ trợ), một giá trị có thể tạo **một nhóm panel**, chẳng hạn:

~~~text
Row: Checkout
  Requests/s | HTTP 5xx (%) | p95 latency

Row: Payment
  Requests/s | HTTP 5xx (%) | p95 latency
~~~

Ở đây, chọn hai services có thể sinh **hai rows**, mỗi row chứa bộ ba panel. Đây là cách hợp lý nếu người trực cần **bộ chỉ số giống nhau của từng service** nhưng không muốn các panel lẫn thứ tự.

**Không đánh đồng Repeat row với Repeat panel.** Một row có thể chứa nhiều panel và số panel thực tế phụ thuộc cấu trúc row, số giá trị được chọn và các giới hạn của phiên bản/bố cục đang sử dụng.

## 3. Công thức ước lượng quy mô và điều kiện áp dụng

Giả sử một mẫu panel được lặp đúng một lần cho mỗi giá trị của biến, có `N` giá trị được chọn sau khi Grafana mở rộng All:

~~~text
Số panel lặp sinh ra ≈ N
~~~

Nếu một row chứa `P` mẫu panel độc lập và row được lặp `N` lần:

~~~text
Số panel trong các row lặp ≈ N × P
~~~

Các công thức là **mô hình lập kế hoạch** cho trường hợp đơn giản. Panel bị ẩn do điều kiện hoặc bố cục, các panel không lặp, giới hạn plugin và cấu hình lặp lồng nhau (nếu được hỗ trợ) có thể làm kết quả hiển thị khác. Không coi đây là cam kết về số request thực tới backend.

### 3.1. Ví dụ tăng trưởng theo số service

Một row “Service health” có ba panel: Requests/s, HTTP 5xx rate (%) và p95 latency.

| Số service đang chọn | Số row lặp ước lượng | Số panel thuộc các row đó |
| ---: | ---: | ---: |
| 1 | 1 | 3 |
| 3 | 3 | 9 |
| 8 | 8 | 24 |
| 20 | 20 | 60 |
| 40 | 40 | 120 |

Nếu dashboard còn các panel không lặp như Overview và Runbook, **tổng số panel** lớn hơn con số ở cột cuối. Bảng chưa tính việc có thể tạo thêm panel lặp bên trong row.

### 3.2. Hai chiều lặp và rủi ro tích số

Nếu một bố cục/version có thể kết hợp row theo `cluster` và một nhóm panel theo `service`, số phần tử có thể tăng gần theo tích:

~~~text
Số nhóm kết quả ≈ số cluster được chọn × số service phù hợp mỗi cluster
~~~

Ví dụ 4 cluster, mỗi cluster có 12 service phù hợp, và mỗi cặp có 2 panel thì quy mô lý thuyết có thể là `4 × 12 × 2 = 96 panel`. Đây là **cảnh báo quy mô**, không khẳng định mọi phiên bản Grafana hỗ trợ đúng kiểu lặp lồng nhau ấy hoặc sẽ tạo chính xác 96 panel.

Khi biến service phụ thuộc cluster, số lựa chọn có thể không giống ở từng cluster. Dùng số giá trị **thực tế sau lọc** để ước lượng và kiểm tra UI, không nhân các số từ hai dropdown rồi chắc chắn rằng mọi tổ hợp đều tồn tại.

### 3.3. Cần tính cả những panel gốc

Một dashboard có:

- 5 panel tổng quan không lặp.
- 1 mẫu panel lặp theo 12 service.
- 1 row mẫu chứa 3 panel, lặp theo 4 cluster.

Theo mô hình đơn giản, có thể dự kiến:

~~~text
5 + 12 + (4 × 3) = 29 panel
~~~

Con số giúp **dự kiến bố cục và chi phí**, nhưng việc một row có được kết hợp với panel repeat theo đúng cách mong muốn hay không phải kiểm tra ở instance thật.

## 4. Max per row không phải giới hạn tổng số panel

Trong các phiên bản hỗ trợ **horizontal panel repeat**, Grafana thường có tùy chọn **Max per row** để giới hạn **số panel đặt cạnh nhau trên một hàng**. Nó giúp bố cục dễ đọc hơn nhưng **không nhất thiết cắt bớt tổng số bản lặp**.

Ví dụ chọn 14 services và cấu hình:

~~~text
Repeat by variable: service
Repeat direction: Horizontal
Max per row: 4
~~~

Kết quả bố cục về mặt khái niệm:

~~~text
Hàng 1:  [svc-01] [svc-02] [svc-03] [svc-04]
Hàng 2:  [svc-05] [svc-06] [svc-07] [svc-08]
Hàng 3:  [svc-09] [svc-10] [svc-11] [svc-12]
Hàng 4:  [svc-13] [svc-14]
~~~

**Tổng vẫn là 14 panel**, không phải 4. Để giới hạn số panel thực sự, cần tác động lên **tập giá trị được chọn**, cách thiết kế repeat hoặc tổ chức lại dashboard; không chỉ sửa Max per row.

### 4.1. Chiều ngang và chiều dọc

| Tùy chọn | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Horizontal** | So nhanh các panel cùng loại cạnh nhau | Panel hẹp, nhãn và legend bị cắt |
| **Vertical** | Mỗi panel có không gian rộng hơn, dễ xem đường thời gian | Dashboard dài, phải cuộn nhiều |
| **Max per row** | Dàn số panel mỗi hàng dễ đọc hơn | Không phải giới hạn số bản sao được tạo |
| **Row grouping** | Nhóm cùng loại metric theo service/cluster | Lượng panel có thể tăng theo số nhóm × panel/nhóm |

Không có hướng nào luôn tốt nhất. Với biểu đồ Time series có legend dài, ít cột trên mỗi hàng có thể tốt hơn. Với các Stat nhỏ, nhiều cột có thể hợp lý hơn nếu đủ chiều rộng.

### 4.2. Độ rộng ảnh hưởng cả query step

Khi panel Time series được đặt hẹp hơn, **độ rộng thực tế của vùng đồ thị** có thể ảnh hưởng **Max data points mặc định và query step**. Do đó, chuyển từ một panel toàn chiều ngang sang bốn panel ngang có thể làm thay đổi độ phân giải hiển thị, đặc biệt khi query dùng `$__interval` hoặc `$__rate_interval`.

Không suy từ một đồ thị mượt sang việc dữ liệu không có spike. Khi so hai lựa chọn bố cục, hãy giữ cùng time range và xem request thực trong **Query inspector** nếu cần kết luận ở độ hạt cao.

## 5. Quyết định khi nào nên Repeat panel

**Phù hợp để lặp** khi:

- Mỗi service có một đồ thị cùng kiểu và người trực cần xem **tách biệt từng không gian**.
- Các đối tượng có thể có dải số rất khác nhau, dùng chung trục gây khó đọc.
- Số đối tượng được lựa chọn nhỏ, có mục tiêu rõ, chẳng hạn 2–6 service đang điều tra.
- Một mẫu panel cần dùng cấu hình giống nhau cho nhiều cluster/instance mà không muốn nhân bản thủ công từng cấu hình.

**Thường không nên lặp** khi:

- Cần so sánh 3–10 series cùng thời điểm với tooltip All và legend rõ.
- Có hàng trăm pods hoặc routes; một panel cho mỗi đối tượng sẽ tạo dashboard rất dài.
- Mục tiêu chỉ là **top N lớn nhất**, nên dùng Bar chart hoặc Table xếp hạng.
- Người trực chỉ cần **một số tổng hợp** như tổng HTTP 5xx/s của toàn tập chọn.
- Mỗi bản sao lại thực hiện truy vấn log/trace nặng trên khoảng thời gian lớn.

### 5.1. Ma trận lựa chọn

| Câu hỏi vận hành | Cách trình bày nên thử đầu tiên |
| --- | --- |
| Checkout hay payment có tỷ lệ lỗi cao hơn tại 14:10? | Một Time series nhiều series, grouping `by (service)` |
| Cần xem CPU, memory và latency riêng cho 3 service? | Row lặp theo service với bộ panel nhỏ |
| Muốn biết 10 pods tiêu thụ memory lớn nhất? | Bar chart/Table Top N, rồi drilldown |
| Muốn xem tổng requests/s của các service được chọn? | Một Stat/Time series với phép `sum(...)` phù hợp |
| Muốn kiểm tra từng cluster có pattern latency khác nhau? | Panel lặp theo cluster khi số cluster ít và query nhẹ |
| Muốn đọc log timeout chi tiết của một request? | Explore Loki; không tạo panel lặp cho hàng nghìn request ID |
| Muốn phân tích trace cụ thể? | Tempo trace view theo trace ID, không lặp panel cho mọi trace |

**Repeat là kỹ thuật bố cục, không phải yêu cầu bắt buộc khi bật Multi-value.**

## 6. Chuẩn bị biến Multi-value và All đúng phạm vi

Một cấu hình ví dụ:

~~~text
Variable: service
Type: Query
Data source: Prometheus production
Options: checkout, inventory, payment, shipping
Multi-value: Enabled
Include All: Enabled (chỉ nếu hữu ích)
Custom all value: Để trống khi kiểm thử đầu tiên
~~~

Nếu biến lấy options từ Prometheus, hãy lọc theo môi trường/cluster ngay từ nguồn options khi có thể. Một dạng truy vấn label-values trong Grafana:

~~~text
label_values(
  http_requests_total{environment="production"},
  service
)
~~~

Tùy phiên bản, đây có thể là cú pháp query variable hoặc được cấu hình qua Query type/Label values, **không phải raw PromQL** gửi trực tiếp tới HTTP API của Prometheus. Cần đối chiếu danh sách thật và thời gian refresh của biến.

### 6.1. All mặc định có thể nhân ra bao nhiêu panel?

Giả sử dropdown có 4 service. Khi chọn All mà không đặt Custom all value, Grafana có thể sử dụng **các option values hiện có** làm tập lựa chọn. Repeated panels theo service có thể tạo 4 bản.

Nếu tháng sau có 25 service và chúng xuất hiện trong options, chọn All có thể tạo 25 bản. Không thể dựa vào số lượng lúc thiết kế để bảo đảm số lượng luôn giữ nguyên.

**Biến chọn All không phải hard cap.** Định nghĩa danh sách options và quyền là những vấn đề khác nhau.

### 6.2. Custom all value phải được thử riêng

Trong PromQL, người ta thường dùng custom All `.*` để tạo regex mở. Nhưng với **repeat theo biến**, cách Grafana mở rộng All thành các giá trị lặp có thể khác với cách biến được nội suy vào **câu truy vấn**. Một Custom all value rộng có thể làm query của một hoặc nhiều bản lặp chọn dữ liệu ngoài ý định.

Không dùng `.*` như cách **giới hạn** số bản lặp. Kiểm tra **cả số panel được sinh và query thực của từng panel** sau khi chọn All, đặc biệt khi có biến phụ thuộc.

### 6.3. Multi-value và All không cấp quyền

Variable chỉ là lựa chọn giao diện. Một người có thể nhận URL truyền `var-service` hoặc chọn mục khác, tùy cấu hình; quyền thực phải được thực thi tại **Grafana, data source và backend/tenant**.

Không giới hạn service production bằng cách chỉ giấu một option trong dropdown nếu credential vẫn đọc được dữ liệu ngoài phạm vi mong muốn.

## 7. Cấu hình Repeat panel theo từng service

**Bối cảnh lab:** Có Grafana kết nối tới Prometheus, metric `http_requests_total` mang nhãn `service`, `environment`, `status`, và một biến `service` bật Multi-value.

### 7.1. Thiết kế mẫu panel

Một Time series có thể hiển thị HTTP 5xx/s cho **service đang được lặp**:

~~~promql
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Khi lặp theo service và Grafana cung cấp **giá trị biến riêng cho từng bản sao**, mỗi bản sẽ tính tổng HTTP 5xx/s cho service tương ứng. Cần xác minh thực tế trong panel vì macro/format có thể khác theo plugin và cấu hình repeat.

**Tên panel đề xuất:**

~~~text
HTTP 5xx/s – $service
~~~

Đặt title theo biến giúp người trực nhận biết mỗi đồ thị thuộc service nào. Khi biến có tên chứa dấu đặc biệt, thử nội suy và tên hiển thị thực.

### 7.2. Các bước cấu hình

1. Mở dashboard và xác nhận biến `service` có các options hợp lệ, hỗ trợ Multi-value; bật All nếu đã cân nhắc số lượng.
2. Tạo một Time series panel với query đúng data source UID và scope production.
3. Trong editor, tìm **Repeat options** hoặc mục tương đương dành cho panel.
4. Chọn **Repeat by variable = service**.
5. Chọn **Repeat direction** horizontal hoặc vertical nếu giao diện hỗ trợ.
6. Nếu chọn horizontal, đặt **Max per row** theo khả năng đọc của panel, không dùng nó để kỳ vọng giới hạn tổng panel.
7. Đặt title có biến `$service`, unit requests/s và mô tả rõ phép đo.
8. Lưu panel/dashboard theo luồng của phiên bản.
9. Chọn **một**, **hai**, **bốn** và **All** trong dropdown; đếm số panel thực và đối chiếu query/tên của từng bản.
10. Thử đổi time range, màn hình hẹp và mở lại dashboard sau save/reload.

Tên và vị trí thao tác phụ thuộc phiên bản Grafana và kiểu layout đang dùng. Một số khả năng repeat hoặc cấu hình bố cục có thể khác giữa dashboard layouts; chỉ đánh dấu đã thử khi giao diện thật có tùy chọn.

### 7.3. Một bản lặp phải hiển thị đúng một đối tượng

Sai về ý định:

~~~promql
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~".*",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Nếu mọi panel lặp đều dùng query hardcode `service=~".*"`, chúng có thể **đều hiển thị cùng số liệu tổng**, dù title đổi checkout/payment.

Đúng hơn là giữ biến service trong query và kiểm tra kết quả sau nội suy. Tương tự, nếu query chỉ nhóm `by (service)` và chứa quá nhiều series, một bản lặp có thể không còn là “một service, một biểu đồ” như thiết kế mong muốn.

## 8. Cấu hình Repeat row cho bộ chỉ số của service

Một row có thể nhóm nhiều panel cùng đối tượng, chẳng hạn:

~~~text
Row: $service
 ├── Requests/s
 ├── HTTP 5xx rate (%)
 └── p95 latency (ms)
~~~

Nếu row được lặp theo biến `service` trên phiên bản hỗ trợ, người trực có thể mở:

~~~text
Row: checkout      (3 panels)
Row: inventory     (3 panels)
Row: payment       (3 panels)
~~~

Tổng ví dụ: **9 panel trong 3 rows**, không phải 3 panel.

### 8.1. Mỗi truy vấn trong row phải dùng cùng scope

Truy vấn requests/s:

~~~promql
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Truy vấn tỷ lệ lỗi:

~~~promql
100 *
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Truy vấn p95 từ classic histogram (nếu ứng dụng có metric bucket tương ứng):

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production",
        service=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Ba truy vấn có ý nghĩa riêng: requests/s, % theo thang 0–100 và giây. Khi hiển thị p95 bằng ms, cần cấu hình unit/chuyển đổi đúng; không nhân 1.000 hai lần.

Với tỷ lệ lỗi, nếu mẫu số không có dữ liệu hoặc bằng 0 thì kết quả có thể không xác định. Một row lặp thiếu số liệu **không mặc nhiên là service khỏe mạnh**.

### 8.2. Khi nào row phù hợp hơn lặp từng panel?

Row giúp gom bộ chỉ số và có thể hỗ trợ thu gọn theo khả năng của phiên bản. Nó thuận tiện khi người trực làm việc theo từng service.

Nhưng **row thu gọn không được mặc định coi là đã giảm tải backend**. Việc truy vấn và render khi row bị thu gọn phụ thuộc phiên bản, chế độ tải và cache; phải đo thực tế thay vì lấy hành vi ẩn giao diện làm bảo đảm hiệu năng.

### 8.3. Không lặp ở mọi cấp một cách máy móc

Không nên đồng thời lặp row theo service rồi lại lặp từng panel trong row theo **cùng biến service** nếu điều đó tạo các bản sao trùng lặp hoặc khó hiểu. Trước khi kết hợp hai cơ chế, tính quy mô tối đa và kiểm tra khả năng lặp lồng nhau của phiên bản.

## 9. Kiểm soát số lượng từ nguồn biến, không chỉ từ layout

Muốn giảm số panel, nên bắt đầu từ câu hỏi: **người trực thực sự cần xem đồng thời bao nhiêu đối tượng?**

### 9.1. Giới hạn phạm vi lựa chọn

Các cách thiết kế:

1. **Biến cha:** `environment` hoặc `cluster` giảm tập service options trước khi chọn.
2. **Danh mục có owner:** chỉ đưa service liên quan vào dashboard của team này.
3. **Tách Overview và Details:** overview không repeat, trang details mới có repeat.
4. **Chọn ít giá trị mặc định:** không mở dashboard với All nếu All có thể tạo hàng chục hoặc hàng trăm panel.
5. **Có điều kiện mở rộng:** chọn thêm services khi điều tra, thay vì bắt người xem thấy tất cả từ đầu.

Nếu plugin/phiên bản có tùy chọn **giới hạn số option values**, cần kiểm tra rõ nó giới hạn **dropdown**, **kết quả query options** hay **tổng số panel được lặp**. Không mặc định một giới hạn option là giới hạn cứng cho mọi tình huống.

### 9.2. Giới hạn tập nguồn theo cluster/namespace

Ví dụ biến `cluster` chọn single-value, biến `service` phụ thuộc cluster:

~~~text
cluster = cluster-east
service options = các service có metric thuộc cluster-east
~~~

Trong các phiên bản hỗ trợ query variable từ Prometheus, có thể dùng một biểu thức dạng:

~~~text
label_values(
  http_requests_total{environment="production",cluster="$cluster"},
  service
)
~~~

Đây có thể là **cú pháp dùng trong Grafana variable editor**, không phải raw PromQL. Nếu cluster hỗ trợ multi-value, phải thay exact match bằng matcher thích hợp theo cú pháp của query options. Trong panel, vẫn cần giữ filter cluster để không lấy sai dữ liệu của các cluster khác.

### 9.3. Top N có thể giảm tập cần quan sát, nhưng cần hiểu điều kiện

Nếu mục tiêu là **10 service có lỗi nhiều nhất**, có thể dùng một panel Bar chart với query Top N thay vì repeat 50 panel:

~~~promql
topk(
  10,
  sum by (service) (
    rate(
      http_requests_total{
        environment="production",
        status=~"5.."
      }[5m]
    )
  )
)
~~~

Kết quả là **top 10 theo HTTP 5xx/s** tại thời điểm đánh giá tương ứng. Trong **range query**, tập top có thể biến đổi giữa các bước; nếu cần bảng xếp hạng ổn định cho một thời điểm hoặc toàn cửa sổ, chọn query mode/phép tổng hợp đúng mục tiêu.

Top N trong một **panel** không tự giới hạn số options của biến được dùng để repeat. Muốn lặp đúng Top N, phải có một **nguồn lựa chọn biến** lấy được tập Top N phù hợp, và kiểm chứng logic refresh, sort, dữ liệu thiếu. Không dùng `topk` trong query của một bản lặp rồi nghĩ rằng nó tự làm giảm số bản panel.

### 9.4. Không nhầm số panel với số series

Một panel lặp cho checkout có thể trả 30 routes. Nếu lặp 20 service, kết quả có thể gồm hàng trăm series **trên nhiều panels**, mặc dù mỗi panel chỉ có một title.

Trái lại, một panel không lặp nhưng group `by (service, route, instance)` có thể trả hàng nghìn series. Cần kiểm soát **cả số panel, số series, số điểm và độ rộng query**, không chỉ số ô trên dashboard.

## 10. Ước lượng tải truy vấn trước khi bật All

Giả sử một row mẫu có 3 panels, mỗi panel chứa 2 truy vấn độc lập. Chọn 12 services:

~~~text
12 rows × 3 panels/row = 36 panels
36 panels × 2 queries/panel = 72 biểu thức truy vấn logic
~~~

**72 không nhất thiết là 72 HTTP requests riêng.** Grafana và data source plugin có thể gom/batch, cache hoặc gửi yêu cầu theo cách khác. Nhưng 72 biểu thức vẫn cho thấy quy mô công việc tính toán và dữ liệu cần xử lý có thể lớn.

Nếu dashboard refresh đều mỗi 30 giây khi đang mở, truy vấn có thể được thực thi lại thường xuyên. Tải thực tế phụ thuộc backend, caching, số người xem, thời gian, retry và tình trạng của panel.

### 10.1. Bảng dự kiến với một mẫu

| Số services `N` | Panel mỗi row `P` | Query mỗi panel `Q` | Panels dự kiến | Biểu thức logic dự kiến |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 3 | 2 | 6 | 12 |
| 6 | 3 | 2 | 18 | 36 |
| 12 | 3 | 2 | 36 | 72 |
| 30 | 3 | 2 | 90 | 180 |

Đây là **ước tính bậc quy mô**, không phải số request API chính xác và cũng không cộng các panel ngoài phạm vi lặp.

### 10.2. Các yếu tố làm query đắt hơn

- Time range rộng, ví dụ 7 ngày thay vì 30 phút.
- Bước truy vấn nhỏ, Max data points cao.
- Nhiều series vì nhãn `route`, `instance`, `pod`, `status` hoặc nhãn động.
- Regex hoặc All mở rộng sang nhiều service/tenant ngoài phạm vi quan sát.
- Truy vấn LogQL quét nhiều log streams và log volume lớn.
- Transformations phức tạp trên lượng dữ liệu lớn.
- Dashboard có nhiều người cùng xem và refresh liên tục.
- Panel lặp bên trong row lặp khi phiên bản/cấu hình cho phép.

### 10.3. Đo bằng Query inspector và dữ liệu thực

Khi kiểm thử All, ghi lại:

| Phép đo | Cần xem |
| --- | --- |
| Số panels được sinh | Đếm số panel thật khi chọn một, nhiều và All |
| Số series mỗi panel | Kiểm tra data frame/response |
| Time range và query step | Có tương đương giữa các lựa chọn không? |
| Query duration | Thời gian backend xử lý và panel hoàn tất |
| Lỗi/timeout | Có 429, 503, timeout hoặc lỗi datasource không? |
| Trình duyệt | UI có lag/cuộn dài/nặng khi render không? |
| Người xem đồng thời | Chi phí tăng ra sao khi nhiều người mở dashboard? |

Không khẳng định “query nhẹ” chỉ vì panel hiển thị nhanh trong một lần thử; cache, kết nối và thời điểm tải có thể khác khi vận hành lâu dài.

## 11. Chọn một panel nhiều series để thay 20 repeated panels

Giả sử dashboard chỉ cần xác định **service nào phát sinh nhiều HTTP 5xx/s** trong production. Một panel có thể đủ:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

**Thiết kế đề xuất:**

- Time series để xem các service thay đổi cùng thời gian.
- Legend dùng `{{service}} · HTTP 5xx/s`.
- Tooltip All khi cần so vài service tại cùng một mốc.
- Nếu số series quá nhiều, dùng lựa chọn ít service hoặc chuyển sang Table/Bar chart Top N.

Lợi ích của một panel:

- Người xem có **cùng trục thời gian** cho tất cả series.
- Không tạo hàng chục panel với title gần giống nhau.
- Dễ so spike đồng thời giữa services.
- Thường giảm chi phí cấu hình/diện tích, dù chi phí query còn phụ thuộc số series và backend.

Giới hạn:

- Nhiều services có thể khiến legend dài.
- Một service có lưu lượng lớn có thể che đường nhỏ nếu chung trục.
- Nếu mục tiêu là bộ nhiều metric riêng từng service thì row repeat vẫn có thể hữu ích.

**Một panel không lặp không đồng nghĩa một query rẻ.** Truy vấn trả hàng nghìn series hoặc tính histogram phức tạp vẫn có thể tốn tài nguyên.

## 12. Khi cần phân tích chi tiết, dùng dashboard riêng và drilldown

Một thiết kế **hai tầng** thường dễ bảo trì:

~~~mermaid
flowchart TD
    A["Overview: 4–8 panels tổng hợp"] --> B["Chọn service trong biến"]
    B --> C["So nhiều services trên 1 Time series/Table"]
    C --> D{"Cần đào sâu service cụ thể?"}
    D -->|Có| E["Service details: 2–5 panel lặp hoặc một bộ panel cố định"]
    E --> F["Explore Prometheus theo instance/route"]
    F --> G["Explore Loki: logs cùng service/time range"]
    G --> H["Tempo: trace ID liên quan nếu có"]
    D -->|Không| I["Tiếp tục giám sát Overview"]
~~~

Trên trang Overview, ưu tiên số lượng panel ổn định. Trên trang Service details, người trực chủ động chọn 1–3 service và có thể bật repeat nếu cần so từng bộ chỉ số.

### 12.1. Dashboard links và data links

Từ một panel hoặc dashboard có thể mở trang chi tiết kèm ngữ cảnh:

- `service`, `environment`, `cluster`.
- Time range hiện tại.
- Route hoặc instance mà người dùng đang quan tâm.
- Trace ID khi có dữ liệu và cơ chế liên kết phù hợp.

Các dashboard đích phải hỗ trợ biến tương ứng; không mặc định mọi link giữ được **Multi-value**, **All** hoặc time range. Một link tới dashboard chi tiết chỉ hỗ trợ single-value cần được thiết kế rõ cách chọn một service từ tập nguồn.

### 12.2. Đường dẫn minh họa

~~~text
/d/service-details/service-health?var-service=checkout&var-environment=production
~~~

UID và đường dẫn trên chỉ dùng minh họa. Trong triển khai thật, phải dùng dashboard UID hợp lệ và kiểm tra URL, data source UID, quyền và bộ lọc của dashboard đích.

Nếu người dùng chọn **All** ở trang nguồn, link mặc định không chắc mở được danh sách lặp giống hệt ở trang đích vì **tập options và Custom all value có thể khác**.

## 13. Loki và Tempo: đặc biệt cẩn trọng khi lặp

### 13.1. LogQL trong Loki

Một panel sinh metrics từ logs có thể dùng:

~~~logql
sum(
  count_over_time(
    {environment="production",service_name=~"${service:regex}"} |= "timeout" [5m]
  )
)
~~~

Nếu mỗi repeated panel được scoped vào một service, đây là **số dòng log chứa timeout trong cửa sổ 5 phút của service ấy**. Nó không phải tổng số request timeout duy nhất.

Khi chọn All 40 services, có thể tạo 40 queries lặp quét log streams; nếu thời gian là 30 ngày, chi phí rất khác so với 2 services trong 15 phút.

**Gợi ý:** Giữ một panel tổng hợp log errors theo service trên overview; chỉ mở Explore Loki hoặc dashboard log details cho service đang nghi ngờ.

### 13.2. Logs panel không nhất thiết phù hợp để lặp hàng chục lần

Một raw Logs panel có thể hiển thị nhiều dòng messages. Lặp Logs panel cho 40 services tạo trang rất dài và khó tìm log quan trọng, dù từng panel có giới hạn số dòng. Lọc theo service cụ thể hoặc chọn một vài service điều tra thường hợp lý hơn.

### 13.3. Traces trong Tempo

Truy vấn TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Một truy vấn tìm traces thường trả **danh sách traces/spans**, không mặc nhiên là series theo thời gian. Lặp một panel tìm trace cho mọi service có thể làm nhiều truy vấn tìm kiếm đắt và vẫn không bảo đảm phát hiện mọi request vì sampling, retention và các giới hạn tìm kiếm.

Hãy dùng **metrics** để nhận diện service bất thường, logs để tìm ngữ cảnh, rồi trace ID để mở một trace cụ thể trong Tempo. Nếu muốn metrics từ traces, cần nguồn span metrics hoặc pipeline tương ứng đã được cấu hình; không coi trace search là một truy vấn PromQL có thể thay thế.

## 14. Tổ chức bố cục cho màn hình rộng và hẹp

Khi dùng horizontal repeat, panel có thể quá hẹp trên laptop:

~~~text
Desktop rộng
[Checkout  ] [Inventory ] [Payment   ] [Shipping  ]

Màn hình hẹp
[Checkout  ]
[Inventory ]
[Payment   ]
[Shipping  ]
~~~

Đây là minh họa bố cục mong muốn, không bảo đảm mọi phiên bản Grafana tự động reflow đúng như hình. Hãy thử với kích thước cửa sổ thực tế và các dashboard layout modes hiện có.

### 14.1. Chọn số cột theo loại visualization

| Visualization | Gợi ý bố cục | Lý do |
| --- | --- | --- |
| Stat nhỏ | Có thể đặt nhiều panel mỗi hàng | Ít chữ, một vài con số |
| Time series nhiều đường | Ít panel mỗi hàng, đủ chiều ngang | Cần trục X, legend và tooltip |
| Table nhiều cột | Thường cần chiều rộng lớn | Cột không bị cắt, giảm cuộn ngang |
| Logs | Ưu tiên không lặp quá nhiều | Cần đọc messages dài |
| State timeline | Đủ chỗ cho tên đối tượng và khoảng thời gian | Tránh khó nhận biết các dải trạng thái |

### 14.2. Độ ưu tiên trong bố cục

Nên đặt:

1. **Overview** ở trên cùng: lượng traffic, HTTP 5xx rate (%), p95 và chỉ báo telemetry.
2. **Nhóm lặp có chủ đích** ở giữa hoặc sau overview.
3. **Logs/traces/drilldown** dưới dạng liên kết, panel chi tiết hoặc Explore.

Nếu có quá nhiều panels lặp, các thông tin quan trọng phía dưới có thể khó được tìm thấy. Không dựa vào việc người trực cuộn qua hàng trăm panel để phát hiện vấn đề.

## 15. Cơ chế lặp và khả năng bảo trì dashboard

### 15.1. Chỉnh bản mẫu thay vì sửa từng bản hiển thị

Các panel được sinh bởi cơ chế repeat thường có quan hệ với một **mẫu cấu hình gốc**. Người thiết kế nên sửa **mẫu/source panel** để thay đổi query, title, unit và style chung, không coi từng bản lặp là một panel độc lập cần bảo trì riêng.

Tùy phiên bản, các bản lặp động có thể được dựng lại khi thay selection hoặc tải lại dashboard. Không nên dựa vào việc chỉnh tay một bản sao như một thay đổi bền vững, trừ khi phiên bản đã xác nhận cơ chế lưu riêng.

### 15.2. Query Ref ID và UID

Mỗi bản lặp có thể dùng cùng một mẫu Query Ref ID như `A` hoặc `B`, nhưng nội suy giá trị `service` khác nhau. `A` là định danh query trong panel, còn UID của data source (ví dụ `metrics-prod`) xác định kết nối backend. Đổi biến service không tự đổi data source UID; dashboard cần dùng nguồn production đúng.

### 15.3. JSON cấu hình minh họa

Một trích đoạn cấu hình panel theo mô hình Grafana grid truyền thống có thể chứa những trường như:

~~~json
{
  "type": "timeseries",
  "title": "HTTP 5xx/s - $service",
  "repeat": "service",
  "repeatDirection": "h",
  "maxPerRow": 3,
  "gridPos": {
    "h": 8,
    "w": 8,
    "x": 0,
    "y": 0
  }
}
~~~

**Đây là trích đoạn minh họa, không phải JSON panel/dashboard hoàn chỉnh để import.** Schema, trường lặp và ý nghĩa layout có thể khác theo phiên bản Grafana hoặc bố cục mới. Khi provision dashboard, tạo mẫu trong phiên bản đích, export cấu hình thật rồi kiểm chứng. Không tự tạo bản sao lặp trong file JSON nếu Grafana đã quản lý phần mở rộng động đó, trừ khi có hướng dẫn triển khai rõ ràng.

### 15.4. Provisioning và GitOps

Với dashboard được provision từ repository/file:

- Thay đổi mẫu panel/row, biến và bố cục tại **nguồn quản lý**.
- Review số lượng lặp tối đa trong tình huống All trước khi deploy.
- Kiểm tra UID data source ở môi trường đích.
- Không mặc định mọi chỉnh sửa UI của dashboard provisioned đều tồn tại sau lần đồng bộ tiếp theo.
- Giữ tên biến ổn định; nếu đổi `service` thành `app`, cấu hình repeat và các truy vấn liên quan cần được cập nhật đồng bộ.

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ Multi-value tự động sinh panel | Dự kiến sai bố cục | Phân biệt filter nhiều series với Repeat |
| Nghĩ chọn All chỉ sinh một panel | Hàng chục/hàng trăm bản lặp | Đếm options và kiểm thử All |
| Đặt Max per row = 3 rồi cho rằng tối đa 3 panel | Vẫn sinh nhiều hàng với tổng N panels | Giới hạn tập selection/thiết kế thay vì chỉ đổi layout |
| Lặp một panel có query `service=~".*"` | Mọi panel có thể vẽ cùng tổng dữ liệu | Tham chiếu biến lặp trong query và kiểm tra nội suy |
| Bật repeat theo 100 pods trên overview | Dashboard chậm, khó đọc | Tổng hợp theo service hoặc Top N, chỉ drilldown tới pod |
| Lặp row có 5 panels cho 30 services | Có thể thành 150 panels | Tính trước `N × P` và thu nhỏ bộ panel |
| Kết hợp lặp row/panel không tính tổ hợp | Quy mô tăng mạnh, trùng nội dung | Kiểm tra khả năng bố cục và số kết quả |
| Đặt Custom all value `.*` rồi nghĩ chỉ chọn các dropdown options | Query có thể khớp ngoài danh sách | Giữ filter cha, kiểm tra request và số bản lặp |
| Variable options phụ thuộc cluster nhưng query panel không lọc cluster | Mỗi panel có dữ liệu ngoài scope | Dùng filter cluster ở cả variable và panel |
| Dùng `sum(...)` nhưng title ghi “theo từng service” | Mất chiều service trong kết quả | `sum by (service)` nếu cần so từng service |
| Mỗi repeated panel có quá nhiều series route/instance | UI đông và nặng | Hạn chế grouping, dùng Table/Explore |
| Lặp LogQL query rộng với refresh nhanh | Tải Loki và trình duyệt lớn | Thu hẹp khoảng, chọn ít service, chuyển raw logs sang Explore |
| Lặp TraceQL search cho mọi service | Tốn search nhưng không chắc có mọi trace | Dùng metrics để triage và Tempo khi có trace ID |
| Chỉ thu gọn row và tin rằng backend không còn query | Đánh giá sai hiệu năng | Đo hành vi thật ở phiên bản đang dùng |
| Đổi Ref ID hoặc variable name mà không cập nhật repeat | Query sai hoặc bản lặp không còn hoạt động | Review toàn bộ tham chiếu |
| Đặt quá nhiều columns cho Time series | Legend, trục và spike khó đọc | Giảm Max per row hoặc chuyển vertical |
| Nghĩ variable là biện pháp cấp quyền | Nguy cơ vượt phạm vi khi backend cho phép | Áp quyền ở Grafana/data source/backend |
| Coi No data của một bản lặp là service khỏe | Che dữ liệu thiếu hoặc sai scope | Kiểm tra source UID, labels, query và scrape |
| Sửa một bản lặp mà không sửa bản mẫu | Thay đổi không bền hoặc không đồng nhất | Chỉnh source panel trong dashboard đã quản lý |

## 17. Tình huống thực tế: 30 service, hai đội vận hành

**Bối cảnh giả định:** Một đơn vị có 30 service. Dashboard tổng quan đang có 4 panels chính; người trực muốn xem HTTP 5xx/s và p95 latency của mọi service bằng cách bật Repeat trên cả hai panel.

### 17.1. Đánh giá cách thiết kế ban đầu

Nếu có 30 options và chọn All:

~~~text
30 service × 2 mẫu panel = 60 panel lặp
4 panel Overview + 60 panel = 64 panel
~~~

Nếu mỗi panel có một query khá nặng và dashboard refresh liên tục, lượng công việc có thể lớn. Đặt Max per row = 3 chỉ sắp 60 panels thành khoảng 20 hàng nếu mỗi mẫu lặp được dàn tương ứng; **không giảm số panel còn 3**.

### 17.2. Thiết kế thay thế

**Trang Overview:**

- Requests/s theo service: một Time series nhiều series với grouping phù hợp.
- HTTP 5xx rate (%): một Table/Bar chart Top N theo service.
- p95 latency của các service quan trọng: một panel hoặc vài panel tổng quan.
- Chất lượng telemetry, lỗi data source/No data: một panel tóm tắt.

**Trang Service Details:**

- Variable `service` cho chọn 1–3 service tại một thời điểm.
- Row lặp với Requests/s, HTTP 5xx (%) và p95 latency.
- Link mở Explore Loki và Tempo theo đúng service/time range.

**Lưu ý:** Nếu muốn **giới hạn cứng 1–3 service**, chỉ một lời nhắc “hãy chọn tối đa ba” là quy ước sử dụng, không phải enforcement. Phải xác minh phiên bản/plugin có giới hạn selection thực tế hoặc dùng UX/điều hướng khác không cho sinh ngoài phạm vi. Nếu không có cơ chế hard cap đáng tin, thiết kế mặc định không repeat số lượng lớn và quản lý quy trình chọn ít giá trị.

### 17.3. Kết quả mong muốn

Người trực nhìn thấy bối cảnh toàn hệ thống mà không phải cuộn qua 60 panel. Khi checkout có lỗi, họ mở Service Details, chọn checkout và payment để so bộ chỉ số, sau đó drilldown theo route, logs và traces.

Đây là **đề xuất kiến trúc dashboard**, không phải bằng chứng phiên bản Grafana cụ thể đã giảm tải; cần thử trên hệ thống thật và đo thời gian truy vấn/render.

## 18. Bài thực hành có hướng dẫn

**Điều kiện:** Một Grafana lab có quyền chỉnh sửa dashboard, biến Query `service` và metrics Prometheus theo service. Các metric, nhãn, tên UID trong bài chỉ minh họa. Nếu chưa có backend thật, học viên có thể thiết kế bài và ghi `NOT TESTED` cho phép kiểm tra không thể thực hiện.

### Phần A — Phân biệt filter và repeat

1. Tạo biến `service` với ít nhất bốn options, bật Multi-value và Include All.
2. Tạo một Time series query `sum by (service)(rate(...[$__rate_interval]))` với matcher `service=~"${service:regex}"`.
3. Chọn hai services. Ghi **số panel** và **số series**.
4. Bật Repeat by variable trên panel, dùng chính biến `service`.
5. Chọn lần lượt một, hai và All. Ghi số panel, title và số series trong từng bản.
6. Nếu số series vẫn bị trộn, kiểm tra query, scoping biến và phép nhóm trước khi sửa title.

### Phần B — Hướng lặp và Max per row

7. Chọn sáu services.
8. Dùng horizontal repeat, đặt Max per row = 2.
9. Ghi số panel **tổng cộng** và số hàng quan sát được. Giải thích vì sao không chỉ có hai panel.
10. Thử Max per row = 3, sau đó vertical repeat nếu hỗ trợ.
11. So độ rộng của Time series, khả năng đọc legend và sự thay đổi query step nếu có.
12. Kiểm tra trên màn hình hẹp hoặc bằng cách thu nhỏ cửa sổ dashboard.

### Phần C — Repeat row và tính quy mô

13. Chuẩn bị một row mẫu gồm Requests/s, HTTP 5xx rate (%) và p95 latency.
14. Bật repeat row theo service nếu phiên bản/bố cục hỗ trợ.
15. Chọn 4 service, ước lượng số panel = `4 × 3 = 12` trước khi xem kết quả.
16. Chọn All và ước lượng số panel mới dựa trên số option values thực tế.
17. Quan sát khi thu gọn row; **không** mặc định backend đã ngừng query.
18. Nếu không có Repeat row, ghi rõ limitation và minh họa sơ đồ tương đương; không tự tuyên bố đã thử thành công.

### Phần D — Kiểm soát tải

19. Mở Query inspector cho một panel và so query đã nội suy của hai bản lặp.
20. Ghi request/query duration, số series, khoảng thời gian và Max data points khi chọn 2 và 8 services.
21. Thử một panel tổng hợp nhiều series thay cho 8 repeated panels; so khả năng đọc và tải thực tế.
22. Nếu có Loki, thử LogQL đếm dòng timeout trong phạm vi nhỏ; không quét log nhiều tuần chỉ để kiểm tra bài lab.
23. Nếu có Tempo và trace ID hợp lệ, mở trace từ đường điều tra thay vì lặp trace search diện rộng.
24. Thử role Viewer và Save dashboard; mở lại để xác minh biến, repeat và liên kết còn hoạt động.

### Phần E — Tự đánh giá

| Tình huống | Câu hỏi phải trả lời |
| --- | --- |
| 4 service, 1 panel lặp | Dự kiến sinh bao nhiêu panel? |
| 4 service, 1 row gồm 3 panel | Dự kiến có bao nhiêu panel trong các rows? |
| 12 service, Max per row = 3 | Số panel tối đa có bị giới hạn còn 3 không? |
| All có 40 option values | Có nên dùng làm mặc định trên trang Overview không? Vì sao? |
| Title đổi theo service, query không đổi | Lỗi ngữ nghĩa là gì? |
| 20 panel lặp, mỗi panel 3 queries | Có bao nhiêu biểu thức logic cần xem xét? Số HTTP requests có chắc bằng vậy không? |
| Một service không có dữ liệu | Có thể kết luận service khỏe mạnh không? |

**Đáp án gợi ý:** 4; 12; không, Max per row chủ yếu giới hạn số panel mỗi hàng; với 40 options nên cân nhắc một panel nhiều series/Top N và trang details; mọi panel có thể hiển thị sai dữ liệu chung; 60 biểu thức logic nhưng không chắc 60 HTTP requests; No data không đồng nghĩa khỏe.

### Bảng nghiệm thu

| Kiểm tra | Kết quả cần ghi |
| --- | --- |
| Một service → số panel đúng | PASS / FAIL / NOT TESTED |
| Nhiều services → mỗi bản lặp scoped đúng giá trị | PASS / FAIL / NOT TESTED |
| All → số panel đúng với tập options thực tế | PASS / FAIL / NOT TESTED |
| Max per row không bị hiểu nhầm là hard cap | PASS / FAIL / NOT TESTED |
| Row repeat giữ đúng query và scope | PASS / FAIL / NOT TESTED |
| Query inspector cho thấy request phù hợp | PASS / FAIL / NOT TESTED |
| Dashboard không quá chậm/nặng với số lựa chọn dự kiến | PASS / FAIL / NOT TESTED |
| Link Loki/Tempo giữ đúng ngữ cảnh và quyền | PASS / FAIL / NOT TESTED |
| Dashboard đã lưu và mở lại đúng | PASS / FAIL / NOT TESTED |

## 19. Checklist trước khi chia sẻ dashboard

- [ ] Đã xác nhận mục tiêu là **lặp panel/row** chứ không chỉ hiển thị nhiều series.
- [ ] Số options tối đa đã được ước lượng, kể cả All và các biến phụ thuộc.
- [ ] Công thức `N × P` đã được dùng để dự kiến số panel trong các rows lặp.
- [ ] Không nhầm **Max per row** với giới hạn tổng số panel.
- [ ] Title, query và legend của từng bản lặp giữ đúng service/cluster.
- [ ] Data source UID và environment được kiểm tra, không chỉ dựa vào tên panel.
- [ ] Variable options, Multi-value và Custom all value được hiểu rõ.
- [ ] Query panels luôn giữ filter cha (cluster, namespace, tenant...) khi cần.
- [ ] Không lặp quá nhiều panel chỉ để so nhiều series trên cùng một trục.
- [ ] Chiều rộng/chiều cao và legend/tooltip đã thử ở màn hình hẹp.
- [ ] Đã đo số series, query step, duration và timeout khi chọn All.
- [ ] Không lặp raw Logs hoặc TraceQL searches diện rộng mà không có lý do.
- [ ] Có overview, drilldown và đường mở Explore cho điều tra chi tiết.
- [ ] No data, query error và thiếu telemetry được phân biệt với giá trị 0.
- [ ] Quyền Viewer, quyền data source/backend và tenant được kiểm tra.
- [ ] Nếu dùng provisioning, cấu hình gốc đã được review và cập nhật.
- [ ] Đã Save dashboard và kiểm tra lại sau khi đổi biến/reload.

## 20. Ghi nhớ

**Chọn nhiều giá trị không đồng nghĩa cần sinh nhiều panel.** Với Grafana, Multi-value có thể chỉ thay bộ lọc của **một truy vấn** hoặc, khi bật **Repeat**, có thể nhân panel/row theo số giá trị được chọn. All có thể mở rộng thành nhiều options; Max per row chỉ điều chỉnh bố cục, **không phải giới hạn tổng số bản lặp**.

Muốn kiểm soát dashboard, hãy tính trước số panel theo tập lựa chọn và số mẫu trong row, giữ query scoped đúng, chọn phương án **một panel nhiều series hoặc Top N** khi phù hợp, tách trang Overview và Details, rồi đo bằng Query inspector với số lựa chọn thực. Việc nhân panel chỉ tốt khi người trực còn đọc được kết quả, backend chịu được tải và có đường drilldown rõ đến Prometheus, Loki, Tempo. Một bố cục linh hoạt phải giúp điều tra nhanh hơn, không tạo hàng trăm biểu đồ chỉ vì người dùng chọn All.
