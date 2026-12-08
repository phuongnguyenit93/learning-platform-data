# Lặp panel hoặc nhóm nội dung theo giá trị biến

Bạn cần theo dõi request rate, tỷ lệ lỗi HTTP 5xx và độ trễ p95 cho các dịch vụ `checkout`, `inventory` và `payment` trong Grafana. Một cách làm là sao chép ba panels cho mỗi dịch vụ rồi sửa query thủ công. Cách này nhanh ở lần đầu, nhưng khi thêm dịch vụ hoặc đổi công thức SLI, người vận hành phải chỉnh nhiều bản sao và dễ để lại panel dùng bộ lọc cũ. **Repeat panel** và **Repeat row** cho phép dùng **một mẫu** để Grafana hiển thị các bản lặp dựa trên **giá trị biến dashboard được chọn**.

Bài thuộc chương **Bố cục linh hoạt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module, người học thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm ở đây là cách chọn **đơn vị lặp**, xác định phạm vi của mỗi bản lặp, tổ chức bố cục dễ đọc và kiểm tra hiệu năng khi số lượng lựa chọn thay đổi.

Sau bài học, bạn có thể:

- Phân biệt **một panel có nhiều series**, **nhiều panels được lặp** và **nhiều rows được lặp**.
- Tạo một biến nhiều lựa chọn, rồi lặp panel/row theo từng giá trị đã chọn.
- Giải thích cơ chế **giá trị biến trong bản lặp** và các trường hợp multi-value/All.
- Chọn bố cục ngang, dọc hoặc nhóm rows theo câu hỏi vận hành thay vì chỉ tận dụng màn hình.
- Viết PromQL/LogQL phù hợp với từng dịch vụ và giữ đúng environment/region/time range.
- Tránh lặp quá nhiều truy vấn, trùng lặp thống kê, sai thresholds hoặc link drilldown mất bộ lọc.
- Kiểm tra cách trình bày thay đổi khi người dùng chọn một, nhiều hoặc tất cả các giá trị; thực hiện một bài thực hành và biên bản bàn giao.

## 1. “Lặp” trong Grafana là gì?

Trong dashboard, **variable** giữ một lựa chọn như `service=checkout` hoặc một tập lựa chọn như `checkout`, `inventory`, `payment`. Khi bật tính năng lặp ở panel hoặc row phù hợp, Grafana dựa vào những giá trị này để tạo ra **các bản hiển thị tương ứng với từng lựa chọn**.

Ba cách tổ chức dễ bị nhầm:

| Cách làm | Kết quả | Câu hỏi phù hợp |
| --- | --- | --- |
| **Một panel, nhiều series** | Một Time series có ba đường checkout/inventory/payment | “Các dịch vụ biến động tương quan thế nào trên cùng trục thời gian?” |
| **Repeat panel theo service** | Ba Time series riêng, mỗi panel tập trung một dịch vụ | “Đường thời gian của mỗi dịch vụ ra sao, có cần xem rõ từng đường?” |
| **Repeat row theo service** | Ba nhóm nội dung, mỗi nhóm có thể có RPS, 5xx và p95 | “Mỗi dịch vụ có đầy đủ một bộ dấu hiệu sức khỏe như nhau không?” |

Ví dụ khái niệm:

```mermaid
flowchart TD
    V["Biến service chọn: checkout, inventory, payment"]
    V --> P["Mẫu panel: Request rate"]
    V --> R["Mẫu row: Service health"]
    P --> P1["Panel: checkout RPS"]
    P --> P2["Panel: inventory RPS"]
    P --> P3["Panel: payment RPS"]
    R --> R1["Row checkout: RPS + 5xx + p95"]
    R --> R2["Row inventory: RPS + 5xx + p95"]
    R --> R3["Row payment: RPS + 5xx + p95"]
```

Một bản lặp **không nhất thiết là một panel độc lập được lưu và bảo trì thủ công**. Ý tưởng của repeat là giữ cấu hình mẫu dùng chung và để Grafana tạo các bản hiển thị theo lựa chọn hiện tại. Khi cần sửa query, unit hoặc thresholds, bạn sửa **mẫu gốc** theo cơ chế mà phiên bản Grafana hỗ trợ, thay vì coi mỗi bản lặp là một dashboard khác nhau.

### 1.1. Những gì thường được dùng chung

- Query template, kiểu visualization, field options, overrides và thresholds đã cấu hình ở mẫu.
- Time picker của dashboard và variables toàn cục, trừ khi có điều kiện/override thời gian riêng.
- Data source tham chiếu và quyền truy cập.
- Cách tạo data links, tooltip và trục/định dạng đơn vị của mẫu.

### 1.2. Những gì thay đổi giữa các bản lặp

- **Giá trị hiện tại của biến dùng để lặp** trong phạm vi mỗi bản, ví dụ `checkout` rồi `inventory`.
- Kết quả query tương ứng với giá trị đó.
- Tiêu đề, chú giải và liên kết nếu những nơi này tham chiếu biến.
- Một số chi tiết trình bày phát sinh theo dữ liệu, chẳng hạn thang trục tự động hoặc bảng có các trường hiện diện khác nhau.

**Không mặc định các bản lặp tương đương về chất lượng dữ liệu.** Một dịch vụ có thể đủ sample để tính `rate`, trong khi dịch vụ khác mất telemetry; bảng trống hoặc một panel không có dữ liệu cần được xem như tín hiệu cần kiểm tra.

## 2. Lặp panel khi nào, lặp row khi nào?

### 2.1. Lặp panel: so một chỉ số xuyên nhiều đối tượng

Giả sử người trực muốn nhìn RPS của các dịch vụ. Một mẫu Time series “HTTP requests/s — `${service:text}`” có thể được lặp ba lần, mỗi lần query chỉ áp dụng cho một service.

Ưu điểm:

- Dùng một mẫu thống nhất, tránh sửa query từng bản sao.
- So sánh hình dạng biến động và phát hiện dịch vụ bị lệch.
- Mỗi panel có không gian cho đường thời gian, legend và annotations.

Hạn chế:

- Khi chọn nhiều services, dashboard dài hoặc rộng.
- Thang Y tự động khác nhau khiến hai đường trông giống nhau dù RPS chênh lệch lớn.
- Nếu mỗi panel thực thi nhiều queries, tổng tải tăng theo số bản lặp.

**Nên dùng:** một hoặc một vài chỉ số, số dịch vụ vừa phải, mục tiêu so sánh hình dạng/tình trạng cùng loại.

### 2.2. Lặp row: nhóm nhiều nội dung theo một đối tượng

Giả sử một dịch vụ cần cùng lúc RPS, 5xx và p95. Tạo **một row mẫu** có ba panels, rồi lặp row theo `service`.

Mỗi nhóm có thể được trình bày:

```text
Row: checkout
  [Request rate] [5xx ratio] [p95 latency]

Row: inventory
  [Request rate] [5xx ratio] [p95 latency]

Row: payment
  [Request rate] [5xx ratio] [p95 latency]
```

Ưu điểm:

- Bảo toàn câu chuyện điều tra của **một dịch vụ** trên cùng một hàng/nhóm.
- Người trực mở rộng nhóm đáng chú ý, thu gọn nhóm khác nếu row collapse được hỗ trợ.
- Dễ dùng khi quy trình “phát hiện → đánh giá dịch vụ → drilldown” cần nhiều chỉ số đi cùng.

Hạn chế:

- Số panels hiển thị và query tải có thể tăng rất nhanh: 10 dịch vụ × 4 panels × 2 queries = **80 query expressions cấu hình**, chưa tính cách plugin/backend xử lý requests.
- Một row dài có thể làm dashboard khó tìm các dịch vụ khác.
- Các bố cục lặp phức tạp/nhiều tầng có thể gặp hạn chế phiên bản; phải thử trực tiếp thay vì giả định có thể lồng mọi kiểu Repeat tùy ý.

**Nên dùng:** mỗi đối tượng có một **bộ panels liên quan**, cần drilldown theo nhóm và chấp nhận chi phí hiển thị/queries tương ứng.

### 2.3. Không lặp khi một panel nhiều series đã đủ

Nếu mục tiêu chỉ là so request rate của checkout, inventory, payment trên **một trục Y chung**, một Time series:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

có thể trả ba series và làm rõ dịch vụ nào lớn hơn. Không cần ba panels nếu mỗi đường đã dễ phân biệt và có legend.

Đổi lại, một panel quá nhiều series cũng có thể khó đọc. Chọn **nhiều series** khi cần nhìn tương quan/độ lớn trên cùng trục; chọn **repeat** khi mỗi đối tượng cần không gian diễn giải riêng; chọn **row repeat** khi cần một **bộ bằng chứng** cho mỗi đối tượng.

## 3. Biến dùng để lặp: Name, Label, Text, Value và multi-value

Một Repeat hoạt động dựa trên **variable cụ thể**, nên cần thiết kế variable trước khi cấu hình panel/row.

Ví dụ:

| Thuộc tính | Giá trị |
| --- | --- |
| Name | `service` |
| Label | Dịch vụ |
| Type | Query hoặc Custom, theo nguồn dữ liệu |
| Option Text/Value | Checkout API / `checkout`; Inventory API / `inventory`; Payment Gateway / `payment` |
| Multi-value | Bật khi muốn chọn nhiều dịch vụ |
| Include All | Tùy quyết định phạm vi và hiệu năng |
| Current selection | `checkout`, `inventory`, `payment` |

**Name** là định danh được query tham chiếu, ví dụ `${service}` hoặc `${service:regex}`. **Label** là tên dropdown; **Text** là chữ người dùng nhìn thấy; **Value** là mã dịch vụ query cần. Một bản lặp thường tương ứng một option được chọn và query phải nhận đúng **Value**, không phải label “Dịch vụ”.

### 3.1. Bật multi-value trước khi chờ có nhiều bản lặp

Để dashboard tạo nhiều bản lặp, variable phải cho phép người dùng chọn **nhiều giá trị** hoặc một lựa chọn **All** được mở rộng thành tập phù hợp. Nếu chỉ chọn một dịch vụ, bạn thường chỉ nhìn thấy **một bản**, kể cả khi Repeat đã cấu hình đúng.

Không dùng **Text box** hoặc variable liên quan tới duration để làm danh sách dịch vụ nếu mục tiêu thật là chọn một tập option có sẵn và quản lý được. Query variable lấy services từ Prometheus hoặc danh mục chuẩn sẽ phù hợp hơn khi danh sách thay đổi theo hệ thống.

### 3.2. Một lựa chọn không phải một regex tự viết

Giả sử người trực chọn hai options `checkout` và `payment`. Grafana cần biết mỗi option là một đối tượng riêng để lặp; nếu bạn tạo **một option Value** có nội dung chuỗi `checkout|payment`, đó chưa chắc là hai options. Nó có thể tạo **một** bản lặp với selector regex, làm sai mục tiêu.

Để lặp hai panels, hãy có hai options Values thật, rồi chọn cả hai.

### 3.3. Include All cần được kiểm soát

Lựa chọn **All** có thể tương ứng tất cả options được truy vấn hoặc một **Custom all value**. Cơ chế này có thể khác theo cấu hình; với Repeat, cách giá trị All được mở rộng quyết định **số bản lặp**.

Đừng mặc định “All” nghĩa “mọi dịch vụ production”. Nếu danh sách service variable lấy từ nhiều environments hoặc dùng custom regex mở rộng, có thể tạo quá nhiều bản lặp hoặc lọc sai. Cần:

- Giới hạn nguồn options theo environment/cluster đã chọn.
- Kiểm tra All có thực sự mở rộng thành **tập lựa chọn riêng** phù hợp với Repeat hay chỉ một Value đặc biệt.
- Chọn default có số đối tượng vừa phải.
- Tránh lấy hàng nghìn pod/route làm Repeat options chỉ để tạo một dashboard cực dài.

### 3.4. Biến phụ thuộc environment → service

Biến `service` có thể lấy các options dựa trên biến `environment`:

```text
environment: Lab → lab
service options: chỉ các service có dữ liệu trong lab
service selected: checkout, inventory
```

Khi đổi môi trường, danh sách dịch vụ có thể được tải lại; selections cũ có thể không còn hợp lệ. Hãy kiểm tra refresh của variable, các Values đã chọn và bản lặp sau khi đổi environment. **Không có panel** có thể là do **không có option được chọn**, khác với một panel hiện diện nhưng query trả **No data**.

## 4. Cấu hình Repeat panel theo từng bước

Tên mục giao diện có thể thay đổi theo phiên bản Grafana. Về nguyên tắc, quy trình gồm:

1. **Tạo variable `service`** có multi-value và danh sách options đã kiểm tra.
2. **Tạo một panel mẫu** với một query có tham chiếu `service`, ví dụ `service=~"${service:regex}"` khi muốn dùng chung cú pháp cho một/multi-value.
3. **Đặt tiêu đề có ngữ cảnh**, ví dụ “Requests/s — `${service:text}`” tại vị trí được Grafana hỗ trợ.
4. Trong cấu hình panel, tìm nhóm tùy chọn **Repeat options** hoặc **Repeat by variable**, chọn `service`.
5. Chọn **Repeat direction** theo hàng ngang hoặc theo chiều dọc nếu UI hỗ trợ; với lặp ngang, đặt **Max per row** phù hợp không gian.
6. Quay lại chế độ xem dashboard, chọn một, hai rồi ba services. Xác nhận số panels và Value của mỗi panel thay đổi tương ứng.
7. Trong từng panel, kiểm tra query nội suy, đơn vị, thang Y và data link. Khi muốn sửa, sửa **panel mẫu/gốc**, không chỉnh một bản sao hiển thị rồi kỳ vọng thay đổi chỉ áp cho bản đó.
8. Lưu và tải lại dashboard nếu cần theo phiên bản để xác minh trạng thái lặp được tái tạo sau khi mở lại.

### 4.1. Hướng lặp ngang hay dọc?

| Kiểu bố cục | Phù hợp với | Điểm cần xem |
| --- | --- | --- |
| **Horizontal** | 2–4 panels RPS cùng loại để so trên màn hình rộng | Chiều rộng, số cột, legend và giới hạn Max per row |
| **Vertical** | Nhiều biểu đồ thời gian cần đọc trục X rõ | Chiều dài trang và thao tác cuộn |
| **Một panel nhiều series** | So trực tiếp nhiều services trên cùng thang | Legend, số đường và khả năng phân biệt |
| **Repeat row** | Mỗi service có 2–4 panels khác loại | Cấu trúc nhóm và trạng thái mở rộng/thu gọn |

Nếu màn hình nhỏ, 4 biểu đồ đặt ngang có thể làm nhãn trục/legend bị cắt. Một bố cục ngang **không mặc định tốt hơn** chỉ vì tận dụng diện tích desktop.

### 4.2. Max per row không giới hạn số đối tượng

**Max per row** trong bố cục lặp ngang là giới hạn số **panels trên một hàng bố cục**, không nên xem đó là cơ chế giới hạn tổng số services hay chi phí truy vấn. Nếu chọn 20 services và Max per row = 3, vẫn có thể có 20 panels được tổ chức thành nhiều dòng.

Muốn giới hạn số đối tượng cần xử lý, hãy giới hạn **options, selections và query scope**, không chỉ giảm Max per row.

### 4.3. Thao tác với bản gốc

Một bản Repeat được dựng từ **mẫu**; giao diện thao tác với các bản lặp có thể khác nhau theo phiên bản. Khi muốn sửa các panels cùng loại, nên sửa **mẫu gốc** và kiểm tra những bản được tái sinh sau khi lưu/refresh. Nếu muốn một service có query và trình bày hoàn toàn khác các service còn lại, hãy cân nhắc **panel riêng** thay vì bẻ cấu hình chung của Repeat.

## 5. Repeat row để nhóm các panels theo dịch vụ

Khi một dịch vụ cần nhiều chỉ số đi cùng, lặp **row** tránh việc trộn lẫn RPS của checkout với latency của inventory.

### 5.1. Thiết kế row mẫu

Tạo một row tên “Sức khỏe `${service:text}`” rồi đặt ba panels trong row:

1. **Request rate (requests/s)** — một Time series.
2. **HTTP 5xx ratio (%)** — một Time series hoặc Stat có định nghĩa cửa sổ rõ.
3. **p95 latency (ms)** — một Time series lấy từ histogram phù hợp.

Chỉ định tính năng **Repeat row by variable = service** (tên UI có thể khác). Mỗi row hiển thị cùng bộ chỉ số cho **một giá trị service** trong tập đã chọn. Nếu row có chế độ collapse/expand, kiểm tra hành vi sau khi reload và trên thiết bị khác.

### 5.2. Một Row lặp cần giữ cùng grain

Mọi panel trong row nên cùng:

- **Service Value** của bản lặp.
- Environment/region/cluster nếu dashboard lọc theo các biến này.
- Time range được dùng để xem sự cố; các panel có **time shift/relative time override** phải ghi rõ khác biệt.
- Các cửa sổ rate/histogram đúng cho việc đối chiếu, thay vì mỗi panel âm thầm dùng giá trị không tương đương.

RPS theo environment lab nhưng p95 theo mọi environments trong cùng một row không tạo ra bức tranh sức khỏe nhất quán.

### 5.3. Tránh lặp chồng lớp không được kiểm thử

Một số thiết kế muốn **lặp row theo region, rồi lặp panel theo service** bên trong; hoặc ngược lại. Khi đó số bản có thể tăng như tích số lựa chọn: 5 regions × 8 services × 3 panels = **120 panels** chưa tính queries.

Khả năng kết hợp nhiều Repeat, phạm vi biến trong row và sự tương tác với bố cục có thể khác theo phiên bản hoặc kiểu dashboard. Không giả định có thể lồng Repeat tùy ý và tự động nhận đúng hai biến. Nếu cần so nhiều chiều:

- Ưu tiên **một biến để lặp**, biến khác chỉ làm filter chung.
- Hoặc tạo dashboard theo region và lặp theo service trong mỗi dashboard.
- Hoặc dùng Table theo `region + service` để khoanh vùng trước khi drilldown.
- Kiểm tra kỹ trên dữ liệu lab và trên cùng phiên bản Grafana sẽ vận hành.

## 6. PromQL cho các bản lặp: mỗi service một câu hỏi rõ nghĩa

Giả sử Prometheus lab có counter `http_requests_total{service,environment,status}` và classic histogram `http_request_duration_seconds_bucket{service,environment,le}`. Tên metric/labels là **ví dụ**, cần xác minh trong Explore trước khi dùng.

### 6.1. Request rate

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Khi panel được lặp theo từng Value `service`, mỗi bản cần lọc đúng một service tương ứng. Dùng `:regex` cùng `=~` có thể phù hợp cả khi các giá trị được chọn trên dashboard là multi-value và khi mỗi bản được gán một Value trong phạm vi Repeat. **Phải xem Query Inspector của ít nhất hai bản** để xác nhận Grafana/version đã nội suy thành các Values khác nhau, không lặp lại cùng một selector chung ở mọi panel.

`rate` tính trên từng counter trước khi `sum`, giúp xử lý reset của các series đầu vào tốt hơn cộng counter thô trước khi tính tốc độ. Query trả đơn vị **requests/giây**, không phải số request tích lũy.

### 6.2. Tỷ lệ HTTP 5xx

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment="lab"
    }[$__rate_interval]
  )
)
```

Kết quả là tỷ lệ **0–1** khi mẫu số dương và dữ liệu đầy đủ. Trong panel, chọn unit **Percent (0.0–1.0)**. Tử số và mẫu số phải dùng cùng service, environment và rate window. Khi không có request (0/0), tỷ lệ **không xác định**; không tự hiển thị 0% để row nhìn khỏe.

### 6.3. p95 latency

Với **classic histogram** có nhãn `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service=~"${service:regex}",
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

Giá trị trả về có đơn vị **giây**, vì metric duration nguồn dùng seconds. Unit trên Grafana phải tương thích; nếu hiển thị milliseconds, phải thực hiện chuyển đổi trình bày đúng. Phép tính này áp dụng cho classic histogram; native histogram có mô hình/cú pháp khác, không sao chép nguyên `_bucket` khi metric không có các bucket ấy.

Không lấy **trung bình p95 của các pod** để thay cho p95 toàn service. Cần tổng hợp histogram buckets đúng trước khi tính quantile.

### 6.4. Một panel nhiều series và repeat không cộng gấp đôi

Khi truy vấn có `sum by(service)` và variable `service` chọn ba Values, **một panel** có thể trả ba đường. Khi cùng query nằm trong **ba panels lặp**, mỗi panel có thể trả một đường của service đó nếu giá trị được scope đúng. Cả hai cách đọc đều hợp lệ cho câu hỏi khác nhau, nhưng đừng vừa lặp panels vừa để mỗi panel hiện **mọi services**: kết quả chỉ là ba bản sao cùng nội dung và tăng chi phí.

Nếu mỗi bản lại dùng `sum by(service,instance)` với 20 pods, 10 services sẽ tạo 200 đường; quyết định **grain** trước khi nhân bố cục.

## 7. Loki và Tempo trong các nhóm nội dung lặp

Lặp bố cục dựa vào variable không đồng nghĩa mọi data source đều dùng cùng tên nhãn. Chẳng hạn Value `checkout` có thể lọc Prometheus label `service`, nhưng Loki lại dùng `service_name`.

### 7.1. Panel log theo service

Một query LogQL minh họa cho mỗi row service:

```logql
{service_name=~"${service:regex}", environment="lab"} |= "timeout"
```

Trong row lặp, query cần được scope theo Value của row đó. LogQL này tìm dòng log chứa `timeout`, không trực tiếp xác định số HTTP requests lỗi.

Không đưa toàn bộ raw logs nhiều ngày vào mỗi row nếu mục tiêu chỉ là xem sức khỏe. Thường tốt hơn là:

- Hiển thị một chỉ số đếm/tốc độ log lỗi theo một cửa sổ khi có cơ sở đo.
- Thêm **data link sang Explore Loki** để đọc raw logs khi cần.
- Giữ time range tuyệt đối, Value service, environment và đúng Loki data source UID khi điều tra.

Nếu vẫn cần log panel trong mỗi row, kiểm tra giới hạn dòng, query interval và tác động nhân số lượng logs query khi chọn nhiều services.

### 7.2. Lặp theo service không tạo một trace đại diện

Tempo/TraceQL có thể truy tìm spans của service theo Value đơn lựa chọn:

```traceql
{ resource.service.name = "${service}" }
```

Tùy instrumentation, `resource.service.name` có thể khác Value của Prometheus; phải ánh xạ đúng. Việc có row checkout **không có nghĩa** tất cả request checkout thuộc cùng một trace, cũng không tự sinh một Trace ID. Để xem waterfall, hãy đi từ một log/exemplar/trace search result có ID hợp lệ sang đúng Tempo data source.

Traces có thể sampling và retention; không có trace khớp trong window chưa chứng minh dịch vụ không thực thi.

### 7.3. Đừng buộc mọi nguồn trả cùng một thời điểm

Metrics được scrape theo chu kỳ, logs có thể ingest trễ, traces có thể sampling. Dùng row giúp nhóm **các tín hiệu liên quan**, không làm các tín hiệu tự đồng nhất về độ bao phủ. Khi so sánh, ghi rõ time window, dữ liệu thiếu và cách đo của từng panel.

## 8. Thiết kế bố cục để lặp mà vẫn đọc được

### 8.1. Dùng tiêu đề nêu rõ Value hiện tại

Tiêu đề kiểu “HTTP requests/s” lặp 12 lần sẽ rất khó phân biệt. Dùng tiêu đề có biến như “Requests/s — `${service:text}`” khi Grafana hỗ trợ. Nếu Text/Value khác nhau, tên hiển thị thân thiện giúp đọc nhanh, trong khi query vẫn dùng Value backend.

Nhưng **không dùng Text để lọc Prometheus** nếu label chỉ chứa mã `checkout` và Text là “Checkout API”. Nếu một option Text giống nhau cho hai services/regions, bổ sung environment hoặc tên đủ phân biệt.

### 8.2. Cùng thang để so sánh giá trị

Với nhiều panels lặp, Grafana có thể tự chọn Min/Max theo dữ liệu từng panel. Khi đó hai đồ thị có đường “cao gần đầy panel” nhưng một là 10 req/s và một là 1.000 req/s.

| Mục đích | Cấu hình gợi ý |
| --- | --- |
| So **độ lớn tuyệt đối** của request rate giữa services | Cân nhắc thang Y chung có ý nghĩa hoặc dùng một panel đa series |
| So **hình dạng thay đổi** của từng service | Thang tự động có thể chấp nhận, nhưng nhãn Y/legend phải rõ |
| So error ratio | Unit và thang 0–1 hoặc 0–100 nhất quán giữa các panels |
| So latency | Dùng cùng đơn vị giây/ms, cùng window và ghi rõ nếu trục khác |
| Có Null/No data | Không nối hoặc điền 0 để làm biến mất tình trạng mất phép đo |

Một thang cố định quá thấp cũng có thể che giá trị vượt Max. Giữ khả năng xem số thực/tooltip và kiểm tra đỉnh trước khi đánh giá mức ảnh hưởng.

### 8.3. Thứ tự lựa chọn và không gian màn hình

Khi người dùng chọn nhiều Values, thứ tự options có thể quyết định thứ tự các bản lặp. Đừng dựa vào thứ tự ngầm để mô tả “dịch vụ đầu tiên luôn là gateway”. Nếu cần thứ tự ưu tiên, quy định sắp xếp variable query hoặc hướng dẫn bộ chọn; chú thích rằng người dùng có thể đổi tập selections.

Với dashboards được mở trên laptop hoặc trình chiếu:

- Giữ biểu đồ đủ rộng để thấy trục thời gian và legend.
- Hạn chế một row có quá nhiều panels nhỏ không đọc được.
- Dùng bố cục theo nhóm để người trực cuộn có chủ đích.
- Nếu cần so toàn bộ hệ thống, thêm Table/tổng quan trước các panels lặp.
- Đặt bộ chọn variables và khoảng thời gian ở vị trí dễ kiểm tra; đừng để người dùng tưởng đang xem toàn bộ production khi chỉ chọn lab.

### 8.4. Repeat không thay thế khả năng ưu tiên điều tra

Một dashboard với 50 services lặp RPS vẫn có thể thiếu phương tiện để biết **dịch vụ nào cần mở trước**. Kết hợp:

1. **Tổng quan**: Stat/Time series cấp hệ thống và Table xếp theo lỗi, p95, traffic.
2. **Bộ chọn service**: giới hạn những đối tượng cần so.
3. **Repeat panel/row**: trình bày chi tiết nhất quán cho tập được chọn.
4. **Drilldown**: Explore, logs và traces của dịch vụ/route đáng chú ý.

Điều này giúp bố cục linh hoạt phục vụ một **quy trình chẩn đoán**, không chỉ nhân bản nhiều biểu đồ.

## 9. Chi phí truy vấn: số bản lặp nhân số panels và queries

Repeat giúp người tạo dashboard giảm số cấu hình phải bảo trì, nhưng **không tự làm giảm chi phí truy vấn**. Khi nhiều bản được tạo, mỗi bản có thể phải truy vấn dữ liệu cho Value tương ứng.

### 9.1. Ước lượng nhanh khối lượng

Giả sử bạn chọn `N` dịch vụ, mỗi row mẫu có `P` panels và mỗi panel có `Q` query expressions. Ước lượng sơ bộ số lượt đánh giá expression có thể tăng theo:

\[
\text{Expressions configured across repeats} \approx N \times P \times Q.
\]

Ví dụ:

| Dịch vụ được chọn | Panels mỗi row | Query expressions mỗi panel | Tổng expressions theo bố cục |
| ---: | ---: | ---: | ---: |
| 3 | 3 | 1 | 9 |
| 8 | 3 | 2 | 48 |
| 20 | 4 | 2 | 160 |
| 50 | 4 | 3 | 600 |

Đây là **ước lượng cấu trúc**, không phải số HTTP requests chính xác tới backend. Grafana/data source có thể gộp hoặc phân tách requests, cache, xử lý đồng thời hoặc áp giới hạn. Tuy vậy, khi số bản tăng, chi phí tải, xử lý và hiển thị có thể tăng mạnh, đặc biệt với query histogram nhiều buckets hoặc labels cardinality cao.

### 9.2. Chi phí từ mỗi query phụ thuộc điều gì?

- **Time range:** 15 phút thường ít dữ liệu hơn 30 ngày, nhưng còn phụ thuộc step và chính sách backend.
- **Step/Max data points:** xác định số lần đánh giá mỗi range query; không thay cho việc chọn calculation window.
- **Metric cardinality:** một query theo `service` có thể đọc hàng nghìn series theo `pod`, `route` hoặc `status` nếu selector và aggregation không phù hợp.
- **Các phép tổng hợp:** histogram p95 trên nhiều buckets có thể tốn tài nguyên hơn một gauge đơn giản.
- **Loki log volume:** nhiều panels lặp truy vấn raw logs có thể tải nặng hơn một thống kê log và link Explore.
- **Tempo search:** tìm traces cho nhiều dịch vụ cùng lúc có thể tốn chi phí, không phải cấu hình mặc định lý tưởng trong mọi row.
- **Chu kỳ auto-refresh:** dashboard 30 giây một lần có thể gây tải lặp liên tục, đặc biệt khi người dùng chọn All.

### 9.3. Cách giới hạn tải một cách có chủ đích

1. Dùng biến `environment`, `cluster` hoặc `team` để thu hẹp danh sách `service` trước khi lặp.
2. Đặt mặc định chọn 2–5 services thực sự cần theo dõi, không chọn All một cách máy móc.
3. Truy vấn tổng hợp **đúng grain** ở Prometheus, ví dụ `sum by (service)`, thay vì trả mọi pod khi chỉ cần service RPS.
4. Không thêm nhiều queries “để phòng khi cần” vào từng bản lặp; cung cấp data link sang Explore cho phân tích chuyên sâu.
5. Chọn refresh interval và khoảng thời gian phù hợp với nhu cầu ca trực.
6. Kiểm tra Query Inspector và các chỉ số hiệu năng backend được phép truy cập nếu dashboard chậm.
7. Khi cần xem hàng chục/hàng trăm services, dùng Table/Top N để khoanh vùng trước rồi mới Repeat một tập nhỏ.

**Không giả định row đang thu gọn hoặc panel nằm ngoài vùng nhìn sẽ ngừng truy vấn.** Hành vi tải/refresh có thể phụ thuộc phiên bản, bố cục và cách rendering. Phải đo trên Grafana thực tế thay vì sử dụng collapse như một biện pháp hạn chế tải được bảo đảm.

## 10. Null, No data, series thiếu và “không có bản lặp”

Có ít nhất bốn tình huống khác nhau:

| Quan sát trên dashboard | Nguyên nhân khả dĩ | Cần kiểm tra |
| --- | --- | --- |
| **Không có bản lặp nào** | Biến không có option được chọn, danh sách Query variable rỗng, filter phụ thuộc không hợp lệ | Current selection, options và refresh của variable |
| **Có panel lặp nhưng không có dữ liệu** | Value được chọn nhưng metric/label/query không trả series | Query sau nội suy, time range, datasource và nhãn |
| **Panel có số 0** | Đo được 0 theo phép đo phù hợp, hoặc giá trị đã bị fill thành 0 | Raw sample, phép fill/transformation, scrape status |
| **Panel chỉ hiện mẫu cũ** | Reduce Last not null, cache hoặc time window chứa dữ liệu quá khứ | Timestamp sample, freshness, trạng thái thu thập |
| **Một row có metrics nhưng Loki không có log** | Logging không có, nhãn khác, ingest chậm, retention hoặc quyền | Loki label, query, time range, limits |

### 10.1. Query variable dựa vào dữ liệu đang tồn tại có thể làm mất đối tượng cần quan sát

Giả sử `service` được lấy bằng truy vấn “những services hiện có metric trong Prometheus” tại thời điểm hiện tại. Khi collector lỗi hoặc dịch vụ ngừng xuất metric, service có thể biến mất khỏi **danh sách options**. Khi đó bản lặp không còn được tạo, khiến dashboard trông “gọn và khỏe” dù thực tế có một dịch vụ cần xem xét.

Muốn giám sát **mọi dịch vụ được kỳ vọng**, cân nhắc dùng nguồn danh mục/service catalog hoặc tập options được quản trị độc lập với traffic. Dùng thêm panel kiểm tra trạng thái scrape/freshness thay vì suy “không có row tức không có vấn đề”.

### 10.2. Giá trị 0 khác mất đo

Với counter requests, `rate` bằng 0 có thể có nghĩa counter được đo và không tăng trong cửa sổ phù hợp. Nếu series mất, `rate` có thể không trả kết quả, **không đồng nghĩa 0 req/s**. Với HTTP error ratio, `0/0` không được xem là 0%.

Trong Repeat rows, một dịch vụ không có p95 vì thiếu histogram nên hiển thị rõ **No data**, không nên tô xanh 0 ms. Field option `No value` có thể đổi nhãn hiển thị nhưng không tạo dữ liệu; trạng thái panel **No data** và lỗi truy vấn backend vẫn cần được phân biệt.

### 10.3. Đừng tự “sửa” mọi query rỗng bằng or vector(0)

Một query như `sum(rate(metric[5m])) or vector(0)` đôi khi được dùng khi muốn thay **không có series** bằng 0 ở một ngữ cảnh đã kiểm soát. Nhưng áp dụng đại trà có thể che mất sự cố telemetry hoặc biến “không biết” thành “không có lỗi”.

Trước khi làm vậy, phải nêu rõ:

- Khi nào vắng series **thật sự tương đương với số 0 về nghiệp vụ**?
- Có đang cần giữ labels/định danh để panel lặp khớp service không?
- Có tín hiệu độc lập về scrape/ingest/freshness không?
- Liệu phép fill 0 có làm sai error ratio, latency hoặc SLA/SLO không?

Với dashboard dùng để điều tra sự cố, giữ **Unknown/No data** đúng nghĩa thường an toàn hơn một dải số 0 đẹp mắt.

## 11. Tham chiếu trong tiêu đề, legend, tooltips và data links

Một cấu hình Repeat hữu ích phải giúp người đọc biết **đang nhìn bản của dịch vụ nào** và mở được truy vấn chi tiết tương ứng.

### 11.1. Tiêu đề theo Text, query theo Value

Giả sử variable:

| Option Text | Option Value |
| --- | --- |
| Checkout API | `checkout` |
| Inventory API | `inventory` |
| Payment Gateway | `payment` |

Một panel lặp có thể dùng:

```text
Panel title: Requests/s — ${service:text}
PromQL label matcher: service=~"${service:regex}"
```

Khi bản lặp đang scope tới checkout, tiêu đề nhằm hiện **Checkout API**, còn selector cần lọc Value **checkout**. Nếu query dùng `${service:text}` trong nhãn nhưng backend chỉ có `service="checkout"`, panel có thể trả rỗng dù tiêu đề đúng.

Khi Text bằng Value, sự khác biệt khó nhận ra; nên kiểm thử ít nhất một option có Text và Value khác nhau.

### 11.2. Data links phải giữ phạm vi bản lặp

Ví dụ trong row checkout, người trực muốn mở dashboard chi tiết. Nếu dashboard đích có variable Name `app`, URL cần truyền **Name đích** cùng Value:

```text
https://grafana.example.test/d/service-detail/example
  ?var-app=checkout
  &var-environment=lab
  &from=<epoch-milliseconds>
  &to=<epoch-milliseconds>
```

Đây là **mẫu cấu trúc**, không phải URL hoạt động vì có placeholders và xuống dòng. Tạo link bằng chức năng Data links/Share tương ứng của Grafana và kiểm tra URL cuối cùng. Một nguồn có biến Name `service` không có nghĩa dashboard đích cũng có Name đó. Nếu đích dùng `app`, phải truyền `var-app`; Label của dropdown không quyết định Name trong URL.

Ngoài service cần giữ:

- **From/To** tuyệt đối khi tái hiện sự cố đã xảy ra, kèm timezone.
- Environment, region/cluster, route nếu chúng ảnh hưởng query.
- Data source UID và tenant/organization phù hợp; link không tự cấp quyền.
- Các lựa chọn trong multi-value khi link cần giữ **toàn bộ tập**, thay vì một Text “All” mơ hồ.
- Calculation window/step nếu hai panel cần so khớp số cụ thể.

### 11.3. Data link động cần được thử trên hai bản khác nhau

Nếu nút “Open logs” từ checkout và inventory đều mở Loki lọc `checkout`, link vẫn có lỗi dù panel lặp đã hiển thị đúng dữ liệu. Hãy:

1. Click một điểm/hàng trên bản checkout, quan sát URL và query đích.
2. Click tương tự ở bản inventory.
3. So sánh Value service, environment và time range được truyền.
4. Kiểm tra label nguồn Loki có tên đúng như `service_name` hay không.
5. Đối chiếu quyền và sự tồn tại của dữ liệu thay vì kết luận sai do query rỗng.

Trong một số context Data links, Grafana cung cấp field/series variables; cần phân biệt **biến dashboard** với **biến từ điểm dữ liệu** và chọn cách dùng phù hợp. Cú pháp link được hỗ trợ có thể khác theo visualization/version, nên không tự ghép URL chứa ký tự đặc biệt mà không kiểm thử/encode.

## 12. Quản lý bố cục lặp qua JSON và provisioning

Khi dashboard được quản lý bằng source control hoặc provisioning, cấu hình lặp là **một phần của dashboard definition**. Các trường JSON và dashboard schemas có thể thay đổi theo phiên bản hoặc hệ dashboard mới; cần xuất cấu hình từ chính Grafana đang dùng.

### 12.1. Ví dụ cấu hình khái niệm cho panel

Trong một số dashboard JSON models truyền thống, trường `repeat` tham chiếu **Name** của variable; `repeatDirection` và `maxPerRow` dùng cho bố cục lặp panel. Một **mảnh JSON minh họa**:

```json
{
  "type": "timeseries",
  "title": "Requests/s — ${service:text}",
  "repeat": "service",
  "repeatDirection": "h",
  "maxPerRow": 3
}
```

Đây **không phải dashboard JSON hoàn chỉnh**: chưa có datasource, queries, panel ID, vị trí, phiên bản schema hay các thuộc tính bắt buộc khác. Trong hệ thống/dashboard schema mới, cách biểu diễn lặp và layout có thể khác. Hãy xem **dashboard export của instance** làm nguồn cấu hình rồi kiểm tra import/reload, không coi snippet trên là file provisioning dùng được ngay.

### 12.2. Ví dụ row lặp theo một biến

Trong dashboard models có hỗ trợ row repeat, một cấu trúc ý niệm:

```text
Row template: Sức khỏe ${service:text}
Repeat by variable Name: service
Children: Request rate, 5xx ratio, p95 latency
```

Các panels con cần tham chiếu cùng variable được scope theo row; đừng hard-code `service="checkout"` trong một panel và mong row inventory tự sửa cho nó. Nếu plugin hoặc schema mới không hỗ trợ cùng cấu trúc, cần điều chỉnh bằng tính năng bố cục được chính phiên bản Grafana cung cấp.

### 12.3. Checklist sau khi import/provision

1. Variable `service` còn đúng Name, Type, query/options và chế độ multi-value chưa?
2. Option Values có giống backend ở môi trường đích không? Production có thể dùng ID khác lab.
3. Data source UIDs trong panel queries có tồn tại và người dùng có quyền đọc không?
4. Panel/row template còn cấu hình Repeat đúng biến không?
5. Có một, hai, nhiều bản lặp đúng với selections hiện tại không?
6. Tiêu đề, đơn vị, thresholds, field overrides và data links trên từng bản có hợp lệ không?
7. Khi thay môi trường và reload, số bản, query và bộ lọc có cập nhật đúng không?
8. Tài nguyên/backend có chịu được tập selections mặc định và auto-refresh thực tế không?

Việc import thành công chỉ xác nhận dashboard được chấp nhận ở mức cấu hình; **không chứng minh queries của từng bản lặp đã scope đúng**. Kiểm tra ít nhất hai Values khác nhau sau triển khai.

## 13. Kịch bản điều tra: triển khai mới khiến một dịch vụ chậm

**Bối cảnh giả định trong lab:** nhóm vừa triển khai một phiên bản mới. Người trực chọn ba services `checkout`, `inventory`, `payment`. Dashboard dùng **Repeat row**, mỗi row có RPS, 5xx ratio và p95 latency.

### Dữ liệu minh họa cùng cửa sổ quan sát

| Service | Requests/s | 5xx ratio | p95 latency |
| --- | ---: | ---: | ---: |
| checkout | 120 | 8% | 1.800 ms |
| inventory | 95 | 1% | 1.100 ms |
| payment | 20 | 0% | 280 ms |

Đây là **số giả định**, không phải bằng chứng thực tế của hệ thống. Nếu dùng bố cục lặp, người trực thấy ba rows khác nhau mà không phải tạo từng nhóm bằng tay.

### Bước A — Xác minh bản lặp thật sự đúng service

Mở Query Inspector ở panel RPS của checkout và inventory. Kiểm tra selector đã nội suy lần lượt lọc `checkout` và `inventory`. Nếu cả hai đang lọc `checkout`, nghĩa là Repeat đang bị lỗi scoping/hard-code, dù tiêu đề có thể khác.

### Bước B — Xem ba tín hiệu trong cùng nhóm

Checkout có 5xx và p95 cao; inventory p95 cũng tăng; payment ít bị ảnh hưởng. Đây là **hướng ưu tiên điều tra**. Nhưng một row có ba con số không chứng minh inventory là nguyên nhân gốc. Cần so thời điểm lỗi tăng, route, dependency và traces.

### Bước C — Mở Explore và logs

Từ row checkout, mở Time series lỗi theo route, sau đó Loki logs khoảng thời gian tương ứng. Nếu tìm thấy log `inventory timeout` có Trace ID được instrument, mở Tempo đúng backend để xem waterfall. Giữ environment/time range và bộ lọc của row khi drilldown.

### Bước D — Kiểm tra dữ liệu thiếu

Giả sử row payment mất p95 vì histogram không có sample. Không hiển thị p95 = 0 ms. Một Repeat row vẫn phải có cách thông báo **chưa có dữ liệu** tại panel cụ thể và kiểm tra scrape/ingest.

### Bước E — Kết luận có căn cứ

Nhận định phù hợp: “Trong khoảng quan sát, checkout có tỷ lệ 5xx và p95 cao hơn, inventory cũng có độ trễ tăng. Cần xác minh quan hệ giữa hai dịch vụ từ logs/traces và thời gian.”

Nhận định chưa được chứng minh: “Inventory chắc chắn làm checkout lỗi vì row inventory có p95 lớn.” Bố cục nhóm tốt giúp **so sánh tín hiệu**, không tự xác định nhân quả.

## 14. Lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Chỉ có một panel dù bật Repeat | Variable chỉ chọn một Value, multi-value chưa bật | Xem current selection và cấu hình Repeat |
| Không có panel lặp nào | Danh sách options rỗng hoặc biến phụ thuộc đổi | Kiểm tra variable query, selected options, refresh |
| Mọi panel lặp trả cùng một đường | Query hard-code service hoặc không dùng scoped variable đúng | Query Inspector ở **hai bản** |
| Tiêu đề đổi nhưng query không đổi | Title có variable, query dùng literal | So query sau nội suy và labels |
| Panel đúng nhưng link logs luôn mở checkout | Data link hard-code hoặc dùng sai Name/Value | Thử link từ hai Values khác nhau |
| Chọn All khiến dashboard rất chậm | Tạo quá nhiều panels/queries hoặc source cardinality cao | Đếm bản lặp, query expressions, data source performance |
| Max per row = 3 mà vẫn có 12 panels | Max per row chỉ kiểm soát bố cục ngang | Giới hạn options/selections nếu cần |
| Hai RPS plots đều cao bằng nhau trên hình nhưng số khác xa | Axis Min/Max tự động khác nhau | Xem unit, thang Y, values |
| Không thấy service đang lỗi | Variable dựa vào telemetry hiện có đã làm service biến mất | Đối chiếu service catalog và trạng thái scrape |
| 5xx ratio ở một row là No data | Mẫu số 0, thiếu counter hoặc query sai nhãn | Kiểm tra rate tử/mẫu và target |
| Row vẫn hiện số cũ sau outage | Last not null hoặc dữ liệu chưa được cập nhật | Xem timestamp, freshness và scrape status |
| Group của checkout chứa p95 của inventory | Query filter sai hoặc biến scope sai | Kiểm tra selector ở cả ba panels cùng row |
| Đổi environment mà lặp không cập nhật | Biến service phụ thuộc refresh chưa đúng | Kiểm tra options/value và reload theo version |
| Sửa một panel lặp nhưng bản khác khác đi | Sửa template dùng chung, không phải bản độc lập | Tìm panel gốc và xem cấu hình được lưu |
| Dashboard import xong không lặp | Variable Name/schema/plugin hoặc datasource không khớp | Export/import, Inspect Data, quyền và cấu hình Repeat |
| Không thấy cải thiện khi thu gọn rows | Queries có thể vẫn thực thi | Đo tải thực tế, không coi collapse là query throttle |

### Phương pháp chẩn đoán theo lớp

**Lớp 1 — Variables:** Name, Type, options, Text/Value, Multi-value, All, current selection, biến phụ thuộc.

**Lớp 2 — Bố cục:** panel hay row nào là mẫu, chọn Repeat by đúng Name chưa, Repeat direction/Max per row có hợp lý không?

**Lớp 3 — Query:** trong từng bản, selector đã nội suy thành Value nào? Có bộ lọc environment/region đúng không? Query dùng Range/Instant và window nào?

**Lớp 4 — Dữ liệu:** series có tồn tại không, có đủ mẫu để tính rate/p95 không, scrape/ingest có lỗi không?

**Lớp 5 — Trải nghiệm:** tiêu đề và đơn vị có rõ, trục Y có so được, link có giữ Value và From/To, tốc độ tải có chấp nhận được không?

Không bỏ qua lớp đầu và đi thẳng vào sửa màu khi query của hai bản lặp đang cùng lọc sai service.

## 15. Thực hành: một panel lặp và một row lặp

### Chuẩn bị

Sử dụng Grafana lab với Prometheus chứa metrics của ít nhất hai services. Nếu không có các metrics giả định trong bài, thay bằng metric/labels thật đã kiểm tra trong Explore. Loki/Tempo là tùy chọn mở rộng; không tạo load trên production chỉ để làm xuất hiện các biểu đồ.

### Phần A — Chuẩn bị biến

1. Tạo variable `environment`, Label “Môi trường”, có Value `lab` hoặc những môi trường lab hợp lệ.
2. Tạo variable `service`, Label “Dịch vụ”, là Custom/Query với ít nhất ba Values: `checkout`, `inventory`, `payment` (hoặc các services lab thật).
3. Bật **Multi-value**, chọn hai services; ghi lại Text và Value của từng option.
4. Nếu danh sách Query variable phụ thuộc environment, thử thay environment và kiểm tra services được làm mới.
5. Thử Include All nếu môi trường đủ nhỏ và được phép; ghi rõ All mở rộng tới bao nhiêu Values.

### Phần B — Repeat panel

6. Tạo Time series “Requests/s — `${service:text}`” với query `rate` theo service, environment và rate interval phù hợp.
7. Kiểm tra panel hoạt động với một service trước khi bật Repeat.
8. Bật **Repeat panel by variable = service**; chọn hướng Horizontal, Max per row = 2 hoặc cách bố cục tương đương UI.
9. Chọn một, hai và ba services; ghi số panels thực sự hiện ra.
10. Kiểm tra Query Inspector cho checkout và inventory, chứng minh selectors nhận **hai Values khác nhau**.
11. So sánh thang Y giữa các panels và ghi rõ khi nào trục tự động không phù hợp so độ lớn.

### Phần C — Repeat row

12. Tạo một row mẫu chứa ba panels RPS, 5xx ratio và p95 (khi có histogram).
13. Đặt tên row có tên service đang scope; kiểm tra tất cả panels con dùng cùng variable thay vì hard-code service.
14. Bật **Repeat row by service** theo tính năng được phiên bản hỗ trợ.
15. Chọn hai services và xác nhận **hai rows**, mỗi row có đủ ba panels; nếu một metric không có thật, biểu diễn trạng thái thiếu đúng nghĩa.
16. Thử collapse/expand các rows và quan sát trải nghiệm; không mặc định việc collapse dừng queries.
17. Đổi service từ inventory sang payment; kiểm tra cả tiêu đề lẫn dữ liệu row thay đổi.

### Phần D — Phạm vi, tải và drilldown

18. Thử chọn All khi số services có kiểm soát; tính `N × P × Q` theo cấu trúc và đối chiếu số panels tạo ra.
19. Dùng Query Inspector hoặc số liệu được phép xem để kiểm tra query latency khi chọn ít và nhiều services.
20. Thêm data link từ panel RPS hoặc row sang dashboard chi tiết. Kiểm tra Value và Name biến ở đích, cùng From/To.
21. Nếu có Loki, mở logs theo đúng `service_name`; nếu có Tempo và Trace ID thực, mở một trace liên quan.
22. Thử một service không có dữ liệu ở khoảng chọn; giải thích **panel No data** khác **không tạo bản lặp**.
23. Lưu/reload dashboard; kiểm tra variable selections, Repeat và links vẫn hoạt động.
24. Nếu dashboard được provisioning, thử với môi trường lab được phép và kiểm chứng datasource UID/variable/schema.

### Bảng kết quả thực hành

| Kiểm tra | Cần ghi nhận |
| --- | --- |
| Grafana version, data source UID | … |
| Variable Name, Label, options Text/Value | … |
| Multi-value/All được hỗ trợ và chọn đúng? | PASS / FAIL |
| Số Values được chọn / số panel lặp | … / … |
| Hướng Repeat, Max per row, bố cục | … |
| Query của hai bản nhận Values khác nhau? | PASS / FAIL |
| Số rows và panels mỗi row | … |
| Units, Min/Max, rate window giống ngữ nghĩa? | PASS / FAIL |
| Query có bị nhân tải quá mức? | Nhận xét và phép đo |
| No data khác 0 và option rỗng? | PASS / FAIL |
| Data links giữ service/environment/From–To? | PASS / FAIL |
| Cấu hình sau save/reload/provisioning? | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học tạo được ít nhất **hai panels lặp** từ một mẫu hoặc **hai rows lặp** từ một nhóm panels; Query Inspector chứng minh mỗi bản lọc đúng một service; tính được tác động số lượng bản lặp; người khác có thể xem đúng dịch vụ, đơn vị, thời gian và đi tới Explore mà không mất bộ lọc.

## 16. Câu hỏi tự kiểm tra

**1. Repeat panel khác một panel có nhiều series thế nào?**  
Một panel có nhiều series dùng chung không gian/trục để so các đường, còn Repeat panel tạo các panel riêng từ một mẫu cho từng Value được chọn.

**2. Khi nào nên chọn Repeat row?**  
Khi mỗi đối tượng cần một **nhóm panels liên quan** như RPS, 5xx và p95, để người trực đọc các dấu hiệu của cùng một dịch vụ trong một nhóm.

**3. Chỉ chọn một Value rồi bật Repeat có phải Grafana lỗi vì chỉ có một bản?**  
Không. Repeat tạo bản theo các giá trị được chọn; một Value thường chỉ tạo một bản.

**4. Vì sao phải kiểm tra Query Inspector ở ít nhất hai bản lặp?**  
Để chứng minh query đã nội suy thành **các Values khác nhau**. Đổi tiêu đề nhưng giữ selector hard-code có thể khiến tất cả panels trả một dữ liệu.

**5. Max per row = 3 có ngăn dashboard tạo hơn ba panels không?**  
Không. Nó chủ yếu là giới hạn bố cục theo hàng trong lặp ngang, không phải giới hạn số options/queries.

**6. Vì sao All nguy hiểm khi repeat theo pod hoặc route nhiều nhãn?**  
Vì có thể tạo rất nhiều bản lặp và queries, khiến giao diện khó đọc và backend tốn tài nguyên.

**7. Một dịch vụ biến mất khỏi danh sách Query variable dựa vào telemetry có chắc là đã bị xóa?**  
Không. Dữ liệu hoặc target có thể thiếu, query options thay đổi hoặc filter sai. Cần đối chiếu nguồn danh mục và trạng thái giám sát.

**8. Hai biểu đồ RPS cùng cao gần hết panel có chứng minh hai services có cùng RPS?**  
Không. Nếu thang Y tự động khác nhau, một panel 10 req/s và một panel 1.000 req/s có thể trông giống. Hãy đọc unit, scale và số thật.

**9. Panel của row payment có p95 “No data”; có nên thay bằng 0 ms không?**  
Không. Không có histogram/đủ mẫu khác với độ trễ thực bằng 0; phải kiểm tra telemetry.

**10. Repeat row có khiến một Trace ID xuất hiện cho toàn bộ service không?**  
Không. Row là nhóm hiển thị; trace ID gắn với một request/trace cụ thể, cần được tìm từ logs, exemplar hoặc search.

**11. Tại sao collapse row không được dùng làm cam kết giảm tải truy vấn?**  
Vì cơ chế fetch/render khi thu gọn phụ thuộc phiên bản và cách dữ liệu được tải; cần đo thay vì giả định.

**12. Dashboard nguồn biến `service`, đích biến `app` thì URL truyền `var-service` hay `var-app`?**  
Truyền **`var-app`** với Value hợp lệ, vì URL của dashboard đích dùng **Name của biến đích**.

## Ghi nhớ

**Repeat panel** phù hợp khi cần **một chỉ số trên nhiều đối tượng**; **Repeat row** phù hợp khi cần **một bộ panels trên mỗi đối tượng**. Cả hai đều phụ thuộc **tập Values thực sự được chọn** của variable, và mỗi bản phải có query được scope đúng thay vì chỉ đổi tiêu đề. Thiết kế số bản lặp vừa đủ, ghi rõ unit/thang/time window, phân biệt No data với 0 và giữ Value/time range trong drilldown. Khi danh sách đối tượng lớn, hãy dùng tổng quan hoặc Table để khoanh vùng trước; **bố cục linh hoạt chỉ hữu ích nếu giúp người trực điều tra nhanh hơn mà vẫn giữ được ngữ nghĩa và hiệu năng**.
