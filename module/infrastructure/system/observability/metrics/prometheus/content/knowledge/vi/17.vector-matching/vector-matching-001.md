# Quy tắc ghép cặp mặc định giữa hai instant vector

## 1. Vấn đề: tại sao hai metric đều có dữ liệu nhưng phép chia lại không trả kết quả?

Trong chương **Ghép vector** của module **OBSERVABILITY_METRICS_PROMETHEUS**, người vận hành thường cần tính một tỷ lệ từ hai metric: số lỗi chia tổng request, CPU sử dụng chia giới hạn, memory đang dùng chia capacity, hoặc đối chiếu các chỉ số của cùng một service. Mỗi vế có thể là một **instant vector** chứa nhiều time series khác nhau. Prometheus phải biết *phần tử nào bên trái được tính với phần tử nào bên phải*.

Hãy xét hai metric giả lập:

```text
demo_match_error_rate{job="demo-join",instance="app:8000",method="GET",service="checkout"} 8
demo_match_request_rate{job="demo-join",instance="app:8000",method="GET",service="checkout"} 120
```

Truy vấn:

```promql
demo_match_error_rate / demo_match_request_rate
```

có thể tính `8/120 ≈ 0,0667` vì hai phần tử có **cùng bộ nhãn thông thường**. Nhưng chỉ cần phía lỗi thêm nhãn `code="500"` còn phía tổng không có `code`, phép chia **mặc định không tìm được cặp**, dù hai series cùng thuộc GET/checkout.

**Thông điệp then chốt:** PromQL không ghép dựa vào cảm giác rằng “hai series chắc cùng service”. Nó thực hiện **vector matching dựa trên labels tại thời điểm đánh giá**. Mặc định, phép toán giữa hai instant vectors là **one-to-one matching**; những phần tử không có cặp phù hợp **không có mặt trong kết quả**, không tự được ghép với 0 hoặc 1.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích instant vector, left-hand side (LHS), right-hand side (RHS) và matching key mặc định.
2. Xác định những series nào được ghép một–một khi hai phía có/thiếu những nhãn nhất định.
3. Phân biệt **không tìm được cặp**, **giá trị bằng 0** và **lỗi many-to-many/many-to-one**.
4. Dự đoán kết quả của phép toán số học, so sánh có/không có `bool` và các toán tử tập hợp.
5. Hiểu ở mức nhập môn khi nào cần `on(...)`, `ignoring(...)`, aggregation hoặc `group_left/group_right` thay vì cố sửa dữ liệu bằng `or vector(0)`.
6. Dựng một lab có thể chạy với Docker Compose và Prometheus để kiểm tra matching bằng API/PromQL.
7. Thiết kế recording/alerting rules và dashboard Grafana không đưa ra kết luận sai khi một vế thiếu nhãn, thiếu dữ liệu hoặc xuất hiện nhiều phần tử trùng khóa.

## 2. Instant vector là gì và vì sao cần ghép?

Một **instant vector** là tập các phần tử tại **một thời điểm đánh giá PromQL**. Mỗi phần tử có:

- Một tập nhãn của time series, gồm các giá trị mà pipeline scrape/TSDB đang cung cấp.
- Một giá trị mẫu **float** hoặc **native histogram** tương ứng nếu Prometheus hỗ trợ kiểu đó.

Ví dụ:

```promql
demo_match_request_rate{job="demo-join"}
```

có thể trả nhiều phần tử, mỗi phần tử đại diện một tổ hợp `instance`/`method`/`service`. Đây không phải một scalar duy nhất.

Tương tự:

```promql
demo_match_error_rate{job="demo-join"}
```

trả một tập phần tử có thể có số lượng và labels **khác** với metric tổng request.

Khi viết:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Prometheus không thể tùy tiện lấy **phần tử đầu tiên** bên trái chia **phần tử đầu tiên** bên phải. Nó dựa trên **matching key** từ labels để quyết định cặp.

### LHS, RHS, scalar và vector

```text
LHS (vế trái)                          RHS (vế phải)
---------------------------------------------------------------
error_rate GET       = 8              request_rate GET  = 120
error_rate POST      = 4              request_rate POST = 80
                                     request_rate PUT  = 20

                  LHS / RHS

GET  -> ghép với GET                 8/120 ≈ 0,0667
POST -> ghép với POST                4/80 = 0,05
PUT  -> không có phần tử ở LHS      không có phần tử PUT
```

Phân biệt rõ:

```promql
demo_match_error_rate / 120
```

là phép toán **vector/scalar**: mỗi phần tử error_rate được chia cho 120, **không cần ghép hai vectors**.

```promql
demo_match_error_rate / demo_match_request_rate
```

là phép toán **vector/vector**: cần tìm cặp giữa hai tập series.

## 3. Quy tắc mặc định: một–một, cùng tập nhãn và cùng giá trị nhãn

Với phép toán nhị phân giữa **hai instant vectors**, khi **không** chỉ định `on(...)` hay `ignoring(...)`, Prometheus tạo khóa ghép từ **toàn bộ nhãn thông thường** và giá trị của chúng. **Tên metric** là nhãn đặc biệt `__name__`; nó **không phải điều kiện bắt hai vế có cùng metric name** trong phép toán mặc định. Nhờ đó, bạn mới có thể chia `demo_match_error_rate` cho `demo_match_request_rate`.

Nói cách khác, hai phần tử khớp khi chúng có **cùng bộ label keys và values** theo các nhãn dùng cho matching, trừ các nhãn đặc biệt mà PromQL xử lý riêng (điển hình là `__name__`).

### Ma trận ghép cặp

```text
LHS: demo_match_error_rate
  {job="demo-join", instance="app:8000", method="GET", service="checkout"}   8
  {job="demo-join", instance="app:8000", method="POST",service="checkout"}   4

RHS: demo_match_request_rate
  {job="demo-join", instance="app:8000", method="GET", service="checkout"} 120
  {job="demo-join", instance="app:8000", method="POST",service="checkout"}  80
  {job="demo-join", instance="app:8000", method="PUT", service="checkout"}  20

Output của LHS / RHS
  {job="demo-join", instance="app:8000", method="GET", service="checkout"} 0.066666...
  {job="demo-join", instance="app:8000", method="POST",service="checkout"} 0.05
```

**Lưu ý:** kết quả số học giữa hai vectors thường **bỏ metric name**; khối output trên minh họa **bộ nhãn được giữ** và không đưa một metric name vào trước `{...}`. Nếu bạn muốn series kết quả có một tên ổn định, tạo **recording rule** có tên mới rõ nghĩa, chẳng hạn `checkout:http_error_fraction`.

### Bảng các tình huống khớp hoặc không khớp

| LHS labels | RHS labels | Mặc định khớp? | Vì sao? |
| --- | --- | :---: | --- |
| `{job="a",method="GET"}` | `{job="a",method="GET"}` | **Có** | Tập nhãn/giá trị giống nhau |
| `{job="a",method="GET"}` | `{job="a",method="POST"}` | Không | Giá trị `method` khác |
| `{job="a",method="GET"}` | `{job="b",method="GET"}` | Không | `job` khác |
| `{job="a",method="GET"}` | `{job="a",method="GET",code="500"}` | Không | RHS có **nhãn thừa** |
| `{job="a",method="GET",env="prod"}` | `{job="a",method="GET"}` | Không | RHS **thiếu env** |
| `{job="a",method="GET",env="prod"}` | `{job="a",method="GET",env="staging"}` | Không | `env` khác |
| `{job="a",method="GET",code="500"}` | `{job="a",method="GET",code="500"}` | **Có** | Nhãn giống nhau, dù metric names có thể khác |

**Nhãn có giá trị rỗng** được PromQL xử lý đặc biệt khi chọn series và matching; với dữ liệu thực hãy xem bộ nhãn cuối trong Prometheus. Đừng coi sự khác nhau giữa “không có key” và “có key với chuỗi rỗng” là một khóa nghiệp vụ đáng tin, vì hệ thống lưu trữ có thể chuẩn hóa cách biểu diễn này.

## 4. Quy tắc mặc định không phải phép nối theo thứ tự và không phải SQL Cartesian join

PromQL không có cơ chế “ZIP hai arrays theo vị trí”. Nếu một vế có 100 phần tử và vế còn lại cũng có 100, chưa chắc sẽ có 100 cặp; nếu labels đều khác thì kết quả có thể **rỗng hoàn toàn**.

```mermaid
flowchart LR
  subgraph L["Instant vector LHS"]
    L1["GET / 8"]
    L2["POST / 4"]
  end
  subgraph R["Instant vector RHS"]
    R1["GET / 120"]
    R2["POST / 80"]
    R3["PUT / 20"]
  end
  L1 -->|"same labels"| R1
  L2 -->|"same labels"| R2
  R3 -.->|"no matching LHS"| N["Không có PUT trong kết quả"]
```

Prometheus cũng không tự diễn giải `instance="node-a"` và `pod="node-a"` là cùng ý nghĩa. **Tên nhãn phải khớp**, không chỉ giá trị. Hai nguồn khác nhau có thể phải chuẩn hóa nhãn hoặc aggregate về một tập nhãn chung trước khi ghép.

Không tự ghép theo vị trí vì thứ tự phần tử trong instant vector không phải một khóa dữ liệu ổn định để dựa vào quyết định vận hành.

## 5. Kết quả của phép toán số học: chỉ những cặp tìm thấy

Các toán tử số học PromQL thông dụng gồm `+`, `-`, `*`, `/`, `%` và `^`. Với **hai instant vectors có float samples**, phép toán được áp dụng **theo từng cặp đã matching**:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Nếu LHS có GET=8, POST=4, RHS có GET=120, POST=80, PUT=20 thì:

| Method | LHS | RHS | Có cặp? | Kết quả |
| --- | ---: | ---: | :---: | ---: |
| GET | 8 | 120 | Có | 0,066666… |
| POST | 4 | 80 | Có | 0,05 |
| PUT | Không có | 20 | **Không** | Không có series PUT |

**PUT bị loại khỏi kết quả**, không phải được đưa vào với giá trị 0. Không thể kết luận “PUT có 0 lỗi” chỉ từ phép chia không có phần tử PUT; một số exporters chỉ tạo time series lỗi khi sự kiện đầu tiên xảy ra, hoặc nhãn/metric family đã bị thay đổi.

### Nếu RHS bằng 0 thì sao?

Đó là một tình huống **khác**: một series RHS đã matching nhưng có giá trị 0. Phép chia float/float theo quy tắc IEEE 754 có thể sinh `+Inf`, `-Inf` hoặc `NaN` tùy numerator/denominator. Không đánh đồng `NaN`/`Inf` với **vector rỗng**, và không dùng `or vector(0)` để giả tạo denominator cho mọi cặp.

Ví dụ:

```promql
vector(8) / vector(0)
```

Hai vector mỗi cái có **một phần tử với cùng bộ nhãn rỗng**, nên chúng matching. Kết quả là giá trị float **+Inf**, không phải “không match”. Trong biểu đồ, có thể cần giải thích riêng và kiểm tra giới hạn nghiệp vụ trước khi tính tỷ lệ.

### Metric name của output

Với phép **số học vector/vector**, metric name bị bỏ theo ngữ nghĩa PromQL hiện hành, kể cả khi hai vế có metric names khác nhau. Kết quả dạng:

```text
{job="demo-join",instance="app:8000",method="GET",service="checkout"} 0.06666...
```

không còn `__name__="demo_match_error_rate"` hay `__name__="demo_match_request_rate"`. Đây là lý do recording rule nên đặt tên cho tỷ lệ được tính:

```yaml
groups:
  - name: checkout-derived
    rules:
      - record: checkout:http_error_fraction
        expr: |
          demo_match_error_rate{job="demo-join"}
          /
          demo_match_request_rate{job="demo-join"}
```

Rule này giả định hai Gauges **đã có cùng labels**; trong production, bạn thường lấy `rate` của Counters trước khi chia, như phần sau.

## 6. Không khớp khác hoàn toàn so với lỗi khớp không duy nhất

Hai câu hỏi khác nhau:

1. **Không tìm được cặp**: chẳng hạn LHS GET có `code="500"` nhưng RHS GET không có `code`. Mặc định không khớp; phần tử LHS GET không vào kết quả.
2. **Một khóa ghép có nhiều phần tử trên cùng phía**: khi bạn bỏ qua `code` bằng `ignoring(code)`, GET 500 và GET 503 của một metric cùng có thể tìm đến RHS GET. Khi dùng phép số học/so sánh kiểu **one-to-one**, Prometheus cần tính duy nhất và có thể trả **lỗi many-to-one/duplicate series for the match group**.

Sự khác nhau này quan trọng:

```text
NO MATCH
  LHS GET,code=500 -> RHS GET
  default key khác nhau -> phần tử bị loại

DUPLICATE AFTER IGNORING
  LHS GET,code=500 --\
                      > RHS GET
  LHS GET,code=503 --/
  cùng matching key (GET) sau bỏ code
  -> không còn 1-1; cần thiết kế lại phép ghép
```

**Không** chữa một lỗi “duplicate series for match group” bằng cách tùy tiện `group_left` mà chưa biết các series có nên gộp hay giữ tách theo `code`. Chọn một–một hay nhiều–một là một **quyết định về ý nghĩa dữ liệu**, không chỉ là mẹo vượt qua lỗi parser/evaluator.

## 7. So sánh hai instant vectors: điều kiện cũng phải matching trước

Các toán tử so sánh gồm `==`, `!=`, `>`, `<`, `>=`, `<=`. Với **hai instant vectors**, Prometheus:

1. Tìm cặp theo nhãn.
2. Kiểm tra điều kiện trên giá trị của cặp (với float samples).
3. **Không có `bool`**: giữ phần tử thỏa điều kiện và **giá trị LHS**, loại phần tử không thỏa hoặc không matching.
4. **Có `bool`**: phần tử *đã matching* nhận 1 (đúng) hoặc 0 (sai); phần tử **không matching vẫn bị loại**, không tự nhận 0.

Ví dụ:

```text
demo_match_error_rate
  GET  = 8
  POST = 4

demo_match_error_budget_rate
  GET  = 10
  POST = 3
  PUT  = 2
```

Không có `bool`:

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

Kỳ vọng chỉ giữ **POST với giá trị 4**, vì 4 > 3. GET (8 > 10 sai) bị loại. PUT không có LHS nên không xuất hiện.

Có `bool`:

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

Kỳ vọng **GET=0**, **POST=1**, vẫn không có PUT. Đối với phần tử không matching, `bool` **không** có quyền sinh ra một series 0 tương ứng.

### Bẫy rất quan trọng khi viết alerting rule

Trong Prometheus alerting rules, một expression trả **một series với giá trị 0** vẫn là **một phần tử vector hiện diện**. Nếu bạn dùng thẳng `> bool` trong alert thay vì `>` để lọc, có thể khiến alert được đánh giá như một active alert dù giá trị là 0.

**Khuyến nghị:** trong biểu thức điều kiện firing, dùng phép so sánh **lọc** (không `bool`), trừ khi bạn hiểu rõ bước tiếp theo sẽ lọc giá trị 0 như thế nào.

### Tên metric trong kết quả so sánh

Theo Prometheus hiện hành:

- So sánh vector/vector **không `bool`** thường giữ metric name của LHS.
- Dùng `on(...)` làm bỏ metric name trong kết quả so sánh.
- Dùng `group_right` có quy tắc giữ metric name từ RHS để tránh xung đột.
- So sánh **có `bool`** bỏ metric name.

Những chi tiết tên output có thể ảnh hưởng các query/refactor dựa vào `__name__`, nhưng **không thay đổi** nguyên tắc ghép một–một mặc định trước khi tính phép so sánh.

## 8. Toán tử tập hợp `and`, `or`, `unless` dùng matching để chọn *series*

PromQL có ba **logical/set operators** giữa instant vectors:

- `and`: giữ các series ở LHS có series ở RHS matching.
- `or`: giữ toàn bộ series ở LHS, cộng các series ở RHS **không matching** với LHS.
- `unless`: giữ các series ở LHS **không có series ở RHS matching**.

Khác phép toán số học, các toán tử này **không** lấy 2 số để cộng/chia; chúng làm việc dựa trên **sự hiện diện**. Giả sử:

```text
LHS error_rate:    GET=8, POST=4
RHS request_rate:  GET=120, POST=80, PUT=20
```

```promql
demo_match_error_rate{job="demo-join"}
and
demo_match_request_rate{job="demo-join"}
```

Kết quả: **GET=8**, **POST=4** từ LHS.

```promql
demo_match_error_rate{job="demo-join"}
or
demo_match_request_rate{job="demo-join"}
```

Kết quả: **GET=8**, **POST=4** từ LHS và **PUT=20** từ RHS; không cộng 8+120 cho GET.

```promql
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

Kết quả: **PUT=20** vì PUT ở LHS không có RHS matching.

**Không diễn giải kết quả `unless` là “PUT chắc chắn không có lỗi”.** Nó chỉ cho biết không có một series error_rate đang matching. Nếu exporter không khởi tạo metric lỗi trước khi có lỗi đầu tiên, hoặc target bị relabel/metric bị mất, giá trị ứng dụng có thể không được phản ánh.

### Điểm khác về cardinality

Set operators được định nghĩa theo phép hiện diện trên các tập phần tử và có thể thực hiện matching nhiều–nhiều mà **không** cần `group_left`/`group_right`. Không dùng group modifiers với `and`, `or` hay `unless`: chúng chỉ áp dụng cho nhóm toán tử số học, so sánh và một số phép toán số học mở rộng theo phiên bản.

Khi mục tiêu là **lọc inventory** hoặc xem target nào có/thiếu metric, `and` và `unless` thường phù hợp. Khi mục tiêu là **tính tỷ lệ số**, dùng phép toán số học với khóa ghép đúng.

## 9. Nhãn target, nhãn metric và lý do `up` không ghép mặc định với metric ứng dụng

Prometheus gắn nhãn target như `job` và `instance` theo service discovery và scrape config. Exporter có thể bổ sung các nhãn chỉ thuộc metric ứng dụng, ví dụ `method`, `route`, `code`.

```text
up{job="checkout",instance="10.0.1.5:8080"} 1

http_requests_total{
  job="checkout",
  instance="10.0.1.5:8080",
  method="GET",
  route="/api/orders"
} 120
```

Truy vấn:

```promql
http_requests_total{job="checkout"}
and
up{job="checkout"}
```

mặc định **không matching** cho series GET này vì `up` **không có** `method` và `route`. Muốn lọc metrics theo trạng thái scrape của **cùng target**, cần chỉ định khóa:

```promql
http_requests_total{job="checkout"}
and on (job, instance)
(up{job="checkout"} == 1)
```

Đây là ví dụ **đổi matching key**, không phải matching mặc định. Nó đúng nếu `job+instance` định danh duy nhất target trong bộ dữ liệu và không có streams trùng lặp. Nếu bạn dùng federation/remote-write/HA Prometheus, có thể cần thêm `cluster`/`replica` hoặc cơ chế dedup theo kiến trúc.

**Lưu ý:** `up` do Prometheus sinh ra khi scrape; các nhãn chỉ có trên metric ứng dụng **không tự xuất hiện trên `up`**. Ngược lại, các nhãn từ target scrape thông thường sẽ gắn vào metrics ứng dụng sau ingest (trừ quy tắc relabel/honor_labels và xung đột nhãn).

## 10. `on(...)` và `ignoring(...)`: cách thay đổi khóa ghép khi mặc định không đúng

Bài này tập trung vào **mặc định**, nhưng bạn cần biết hai keywords vì hầu hết sự cố thực tế xảy ra khi dữ liệu hai phía **không có bộ nhãn giống hệt**.

### `on(...)`: chỉ những nhãn được liệt kê dùng để ghép

```promql
demo_match_error_code_rate{job="demo-join"}
/
on (job, instance, service, env, method)
demo_match_request_rate{job="demo-join"}
```

Ý định là ghép theo 5 nhãn trên và bỏ qua `code` ở metric lỗi. **Nhưng nếu GET có cả code 500 và 503**, hai series LHS cùng một khóa, trong khi RHS GET có một series. Đây là trường hợp many-to-one, nên phép chia **không có `group_left`** có thể trả lỗi. `on(...)` **không tự gộp** 500 và 503.

### `ignoring(...)`: bỏ qua một hoặc vài nhãn cụ thể

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring (code)
demo_match_request_rate{job="demo-join"}
```

Với bộ dữ liệu nói trên, phép toán cũng gặp vấn đề GET 500 và GET 503 có cùng matching key sau khi bỏ `code`. `ignoring` **không** biến many-to-one thành one-to-one.

### Khi nào hai cách được chọn?

| Mục đích | Dùng | Rủi ro |
| --- | --- | --- |
| Chỉ ghép theo khóa định danh chuẩn `service,cluster,namespace` | `on(service,cluster,namespace)` | Bỏ nhầm `instance`, làm nhiều series trùng khóa |
| Hai vế khác một label phụ `code` nhưng mỗi method vẫn chỉ có một series | `ignoring(code)` | Nếu mỗi method có nhiều codes, sẽ phát sinh many-to-one |
| Ghép metric ứng dụng với `up` theo target | `on(job,instance)` | Cần kiểm chứng `job+instance` đủ phân biệt targets |
| Muốn giữ từng `code` và chia cùng một total mỗi method | `ignoring(code) group_left` | Cần thật sự là many-to-one với RHS duy nhất |
| Muốn tổng lỗi trên mỗi method chia tổng request mỗi method | `sum by(...)` trước rồi chia | Mất chi tiết theo code, nhưng đúng tỷ lệ tổng |

**Nguyên tắc:** hãy **nhìn hai tập nhãn trước**, viết matching key bằng lời, kiểm tra tính duy nhất của mỗi khóa rồi mới quyết định dùng `on`, `ignoring` hay aggregation.

## 11. Ghép một–một không đòi hỏi hai vectors có cùng số phần tử

“One-to-one” không có nghĩa hai vectors phải có cùng độ dài. Nó có nghĩa mỗi kết quả chỉ lấy **một phần tử LHS và một phần tử RHS** có khóa ghép duy nhất.

Ví dụ:

```text
LHS: GET, POST
RHS: GET, POST, PUT, DELETE
```

Chỉ hai cặp GET và POST được tính; hai phần tử dư ở RHS không tạo lỗi many-to-one và cũng không tự được đưa vào kết quả toán học.

Trái lại, nếu bỏ nhãn `code` khiến:

```text
LHS: GET+500, GET+503, POST+500
RHS: GET, POST
```

thì GET tạo **hai phần tử cùng một matching key** ở LHS, không còn one-to-one. Điều này có thể gây lỗi khi tính số học/so sánh không có group modifier, dù tổng số phần tử LHS và RHS chỉ lần lượt là 3 và 2.

### Kiểm tra uniqueness theo khóa dự kiến

Khi muốn ghép theo `job,instance,service,env,method`, trước tiên kiểm tra:

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

Nếu GET trả **2**, đó là bằng chứng có hai series lỗi theo cùng khóa sau khi bỏ `code`. Không phải lỗi Prometheus “ngẫu nhiên”; dữ liệu có chiều `code` mà truy vấn đã chủ động bỏ qua.

So phía phải:

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

Kỳ vọng mỗi method có **1** nếu exporter xây schema như lab. Với hệ thống thật, nhãn route/status/cluster có thể khiến số lượng khác; kiểm tra trên **hai phía** chứ không chỉ phía bị báo lỗi.

### Chọn đúng hướng xử lý

**Muốn tổng lỗi mỗi method:**

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Aggregation tạo đúng một series per matching key ở LHS. Sau đó phép chia **mặc định** tìm cặp RHS cùng nhãn, không cần `ignoring(code)`.

**Muốn tỷ trọng của từng mã lỗi trong tổng request theo method:**

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring (code) group_left
demo_match_request_rate{job="demo-join"}
```

Đây là **many-to-one có chủ ý**. Vế trái giữ chi tiết `code`, RHS là một tổng per method. `group_left` không phải hành vi mặc định; dùng nó chỉ khi hai series 500/503 thực sự cần chia cùng tổng GET.

## 12. Matching key và kết quả số học theo từng bước

Để xử lý một truy vấn bất kỳ dạng `A / B`, có thể dùng quy trình sau:

1. **Kiểm tra A và B riêng rẽ** dưới dạng instant queries ở **cùng evaluation timestamp**.
2. Ghi nhận tập labels của mỗi phần tử và phân biệt label nào là target, metric hay external label.
3. **Bỏ tên metric** khỏi suy luận khóa ghép mặc định; không bỏ các nhãn khác nếu chưa có keyword phù hợp.
4. So bộ nhãn của các phần tử: cùng **keys và values** chưa?
5. Với phép số học/so sánh, kiểm tra mỗi matching key có tối đa một phần tử mỗi phía.
6. Chỉ tạo kết quả cho những cặp tìm thấy; không tự thêm các phần tử vắng mặt.
7. Kiểm tra **đơn vị**: bytes/bytes tạo ratio, cores/cores tạo ratio, requests/s chia requests/s tạo ratio. Nếu lấy requests total chia queue depth không cùng semantics, matching đúng vẫn vô nghĩa.
8. Kiểm tra kết quả và nhãn output, đặc biệt metric name sau phép toán, trước khi đưa vào recording/alerting rules.

### Minh họa theo bộ dữ liệu nhỏ

| Bước | GET | POST | PUT |
| --- | --- | --- | --- |
| LHS error_rate | 8 | 4 | Không có |
| RHS request_rate | 120 | 80 | 20 |
| Default matching | Có cặp | Có cặp | Không có cặp |
| Phép chia | 0,0667 | 0,05 | Không có series |
| Kết luận hợp lệ | Có tỷ lệ lỗi đo được | Có tỷ lệ lỗi đo được | **Chưa đủ dữ liệu** về tỷ lệ lỗi |

Đây là nội dung sẽ được lặp lại trong lab: **hợp lệ về cú pháp không đồng nghĩa toàn bộ đối tượng nghiệp vụ đã xuất hiện trong kết quả**.

## 13. Đầu ra có giữ metric name và labels giống đầu vào không?

Câu trả lời phụ thuộc **loại toán tử** và các modifier:

| Phép toán | Nhãn kết quả | Metric name của kết quả |
| --- | --- | --- |
| `A + B` hoặc `A / B` (vector/vector, float) | Từ khóa ghép/các nhãn grouping tương ứng của kết quả | **Bị bỏ** trong số học |
| `A > B` (không `bool`) | Các nhãn của phần tử matching được giữ theo quy tắc matching | Thường giữ metric name của **LHS**, trừ các ngoại lệ như `on`/`group_right` |
| `A > bool B` | Có phần tử cho cặp matching, giá trị 0 hoặc 1 | **Bị bỏ** |
| `A and B` | Giữ phần tử LHS có RHS matching | Giữ metric name và giá trị **LHS** |
| `A or B` | Giữ LHS và RHS không có cặp | Giữ tên/giá trị gốc của các phần tử được chọn |
| `A unless B` | Chỉ giữ phần tử LHS không có RHS matching | Giữ tên/giá trị gốc **LHS** |

Đây là mô tả về **kết quả của toán tử**, không phải quy tắc xác định khóa ghép. Hai metric có tên khác nhau **vẫn có thể matching mặc định** nếu nhãn thông thường giống nhau.

Ví dụ:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

sẽ cho kết quả số học dạng series không có `__name__` như metric gốc. Một recording rule mới có thể được dùng để đặt tên:

```yaml
- record: checkout:simulated_error_fraction
  expr: |
    demo_match_error_rate{job="demo-join"}
    /
    demo_match_request_rate{job="demo-join"}
```

Lưu ý đoạn YAML trên là **fragment của một rule**; nó cần nằm trong `groups[].rules[]` của một file rules hợp lệ để Prometheus nạp.

### Không giữ toàn bộ nhãn một cách máy móc

Khi dùng `on(...)`, `ignoring(...)` hoặc group modifiers, bộ nhãn kết quả có quy tắc riêng, không nhất thiết giống hệt LHS. Nếu dùng `sum by(...)` trước phép ghép, các nhãn không liệt kê trong `by` đã bị **loại khỏi vector đầu vào** từ trước. Vì vậy cần kiểm tra labels của **toàn bộ biểu thức cuối** bằng Prometheus expression browser, không suy từ chỉ một metric raw.

### Một trường hợp thường gặp: hai nguồn khác tên nhưng cùng labels

```text
app_http_errors_per_second{service="checkout",instance="a"} 5
app_http_requests_per_second{service="checkout",instance="a"} 100
```

Chúng có thể ghép thành 0,05 mặc định, dù tên metric khác nhau. Điều kiện “phải có cùng metric name” sẽ làm phép đo lỗi/requests thành bất khả thi, nên hiểu rằng `__name__` là trường hợp đặc biệt.

## 14. Lab tự chứa: hai instant vectors có cặp, thiếu cặp và trùng khóa

Lab này sử dụng **Docker Compose**, **Prometheus** và một exporter Python tiêu chuẩn, đủ để bạn thực hành trên cùng một bộ dữ liệu. Đối tượng học là *matching labels*, không phải triển khai exporter production. Các metrics dạng `*_rate` của lab là **Gauges mô phỏng tốc độ đã tính sẵn (đơn vị events/second)**, không phải Counters. Với ứng dụng thật, phải tính tốc độ từ `rate(Counter[W])`.

### Bộ dữ liệu kỳ vọng

| Metric | Method | Code | Giá trị | Đơn vị |
| --- | --- | --- | ---: | --- |
| `demo_match_request_rate` | GET | Không có nhãn code | 120 | requests/s |
| `demo_match_request_rate` | POST | Không có nhãn code | 80 | requests/s |
| `demo_match_request_rate` | PUT | Không có nhãn code | 20 | requests/s |
| `demo_match_error_rate` | GET | Không có nhãn code | 8 | errors/s |
| `demo_match_error_rate` | POST | Không có nhãn code | 4 | errors/s |
| `demo_match_error_budget_rate` | GET | Không có nhãn code | 10 | errors/s |
| `demo_match_error_budget_rate` | POST | Không có nhãn code | 3 | errors/s |
| `demo_match_error_budget_rate` | PUT | Không có nhãn code | 2 | errors/s |
| `demo_match_error_code_rate` | GET | 500 | 6 | errors/s |
| `demo_match_error_code_rate` | GET | 503 | 2 | errors/s |
| `demo_match_error_code_rate` | POST | 500 | 4 | errors/s |
| `demo_match_zero_case` | PATCH | Không có | 0 | số giả lập |
| `demo_match_denominator_case` | PATCH | Không có | 40 | số giả lập |

Tất cả các series demo còn có `service="checkout"` và `env="lab"`. Prometheus bổ sung `job="demo-join"`, `instance="demo-exporter:8000"` cho metric được scrape. **Không** có nhãn target tùy ý nào khác trong cấu hình lab, để bạn dễ đối chiếu matching key sau aggregation.

Hai metric PATCH được thiết kế để phân biệt **một cặp matching có numerator 0** với **PUT bị thiếu hẳn error_rate**.

### 14.1. Chuẩn bị thư mục

Trên Linux hoặc terminal POSIX có Docker Compose:

```bash
mkdir -p prometheus-vector-match-lab/config
mkdir -p prometheus-vector-match-lab/exporter
cd prometheus-vector-match-lab
```

Cây file:

```text
prometheus-vector-match-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

Với PowerShell, tạo cùng thư mục bằng lệnh phù hợp. Mọi đường dẫn trong Compose là tương đối với project, nên cần ở đúng thư mục trước khi chạy.

### 14.2. Python exporter mô phỏng

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def sample(metric: str, method: str, value: float, code=None) -> str:
    # Labels tồn tại trên metric ứng dụng, không tự xuất hiện trên up.
    labels = [
        'service="checkout"',
        'env="lab"',
        f'method="{method}"',
    ]
    if code is not None:
        labels.append(f'code="{code}"')
    return f"{metric}{{{','.join(labels)}}} {value}"


FAMILIES = [
    (
        "demo_match_request_rate",
        "Simulated total request rate by method, per second.",
        [
            ("GET", 120, None),
            ("POST", 80, None),
            ("PUT", 20, None),
        ],
    ),
    (
        "demo_match_error_rate",
        "Simulated error rate by method, per second.",
        [
            ("GET", 8, None),
            ("POST", 4, None),
        ],
    ),
    (
        "demo_match_error_budget_rate",
        "Simulated maximum allowed error rate by method, per second.",
        [
            ("GET", 10, None),
            ("POST", 3, None),
            ("PUT", 2, None),
        ],
    ),
    (
        "demo_match_error_code_rate",
        "Simulated error rate by method and HTTP error code.",
        [
            ("GET", 6, "500"),
            ("GET", 2, "503"),
            ("POST", 4, "500"),
        ],
    ),
    (
        "demo_match_zero_case",
        "A deliberately present sample whose value is zero.",
        [
            ("PATCH", 0, None),
        ],
    ),
    (
        "demo_match_denominator_case",
        "A deliberately present denominator for PATCH.",
        [
            ("PATCH", 40, None),
        ],
    ),
]


def make_exposition() -> str:
    lines = []
    for name, description, samples in FAMILIES:
        lines.append(f"# HELP {name} {description}")
        lines.append(f"# TYPE {name} gauge")
        for method, value, code in samples:
            lines.append(sample(name, method, value, code))
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return
        data = make_exposition().encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Các Gauge cố định khiến bạn có thể so sánh **giá trị chính xác** mà không phải chờ các Counter tăng. Trong production, lỗi/số requests có thể biến đổi liên tục, số metric families nhiều hơn, và dữ liệu sau scrape có nhãn discovery/relabeling phức tạp hơn.

Exporter này **chỉ phục vụ lab**, không có xác thực/TLS. Không publish endpoint công khai hoặc sao chép mẫu cố định vào ứng dụng vận hành thực. Việc gắn labels request ID, user ID hoặc route có ID động sẽ tạo cardinality cao.

### 14.3. Prometheus scrape configuration

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-join
    scrape_interval: 10s
    metrics_path: /metrics
    static_configs:
      - targets: ["demo-exporter:8000"]
```

Chú ý **không** gắn thêm `team`, `pod` hoặc `region` qua `static_configs.labels` trong lab. Các nhãn này có thể hợp lệ trong production, nhưng sẽ làm thay đổi matching key nếu bạn tổng hợp một phía mà vô tình bỏ chúng.

### 14.4. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Image tags trong lab là ví dụ cố định, **không phải tuyên bố phiên bản mới nhất**. Khi vận hành thực, kiểm tra release notes, registry, security updates và pin digest nếu chính sách yêu cầu. Port Prometheus bind loopback của host để tránh mở API rộng trong lab; exporter chỉ được truy cập qua Docker Compose network.

`depends_on` **không chờ exporter ready**, nên một lần scrape đầu có thể DOWN; xem logs rồi xác nhận các lần scrape tiếp theo.

### 14.5. Chạy và xác minh

Ở thư mục lab:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Mở `http://127.0.0.1:9090`, kiểm tra **Status → Targets**, job `demo-join`. Sau vài scrape cycles:

```promql
up{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_error_code_rate{job="demo-join"}
```

Kỳ vọng lần lượt: `up=1`, request_rate có **3 series**, error_rate có **2 series**, error_code_rate có **3 series**. Kiểm tra labels trong Prometheus, không suy từ thứ tự hiển thị của dòng JSON hoặc giao diện.

## 15. Thí nghiệm 1: mặc định khớp GET/POST và loại PUT

Trước hết xem hai vế:

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

Tiếp theo chạy:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Kỳ vọng **hai series**:

```text
{env="lab",instance="demo-exporter:8000",job="demo-join",method="GET",service="checkout"}  0.066666...
{env="lab",instance="demo-exporter:8000",job="demo-join",method="POST",service="checkout"} 0.05
```

Trật tự labels trong output có thể khác nhưng **tập nhãn và giá trị** phải tương đương. Không có kết quả PUT vì metric lỗi không xuất PUT.

### Hỏi ngược: có requests nào không có error_rate?

```promql
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

Kỳ vọng **PUT=20**. Đây là một truy vấn **kiểm tra sự hiện diện series**, không cho biết PUT thực sự có 0 lỗi.

### Kiểm tra 0 thật khác missing

```promql
demo_match_zero_case{job="demo-join"}
/
demo_match_denominator_case{job="demo-join"}
```

Kỳ vọng một series **method="PATCH"** có giá trị **0/40 = 0**. Trong trường hợp PATCH, cả numerator **0** và denominator **40** đều đã được scrape; trong trường hợp PUT trước đó, numerator **không tồn tại**.

### Điểm kiểm thử bổ sung

```promql
count(
  demo_match_error_rate{job="demo-join"}
  /
  demo_match_request_rate{job="demo-join"}
)
```

Kỳ vọng **2**. Đây là số **series kết quả**, không phải tổng tỷ lệ lỗi.

```promql
count(
  demo_match_request_rate{job="demo-join"}
  unless
  demo_match_error_rate{job="demo-join"}
)
```

Kỳ vọng **1** vì chỉ PUT chưa có metric lỗi tương ứng.

## 16. Thí nghiệm 2: metric có nhãn `code` nên không khớp mặc định

Xem:

```promql
demo_match_error_code_rate{job="demo-join"}
```

Nó có thêm `code="500"` hoặc `code="503"` so với metric tổng:

```promql
demo_match_request_rate{job="demo-join"}
```

Thử phép chia **mặc định**:

```promql
demo_match_error_code_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Kỳ vọng: **vector rỗng**. Không series lỗi nào có bộ nhãn giống hệt RHS vì tất cả series lỗi theo code đều có nhãn `code` mà tổng không có.

**Đây không phải lỗi tính số học**: Prometheus không tìm được cặp. Bạn có thể có hai query riêng đều trả rất nhiều dữ liệu, nhưng phép chia vẫn rỗng do **schema labels khác nhau**.

### Dò tình trạng bằng bộ nhãn cuối

```promql
count by (job, instance, service, env, method, code) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

So labels trên hai kết quả: chỉ có metric lỗi có `code`. Không viết kết luận “lỗi thật = 0” vì truy vấn ratio rỗng.

### Có thể sửa bằng `ignoring(code)` không?

Thử:

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code)
demo_match_request_rate{job="demo-join"}
```

**Kỳ vọng gặp lỗi matching**: với GET, có hai series bên trái cùng matching key sau khi bỏ `code`, trong khi phía phải có một GET. Prometheus không tự gộp 500 và 503 thành 8.

Đây là bước thực nghiệm có chủ đích; một lỗi “multiple matches for labels” hoặc “many-to-one matching must be explicit” là minh chứng **khóa ghép không duy nhất**, không phải dữ liệu bị mất.

## 17. Thí nghiệm 3: tổng hợp để đưa về một–một, hoặc giữ nhiều–một có chủ đích

### Cách A — Gộp lỗi theo method rồi ghép mặc định

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

Kỳ vọng hai series: **GET=8**, **POST=4**. Nhãn `code` đã bị loại và các phần tử 500/503 của GET được cộng với nhau. Lúc này:

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Kỳ vọng **hai series** GET ≈ 0,0667 và POST = 0,05, tương đương tỷ lệ theo `demo_match_error_rate`.

**Vì sao hoạt động?** Sau `sum by(...)`, LHS và RHS có cùng nhãn `job,instance,service,env,method`. Không có nhãn `code` còn sót lại, và mỗi method chỉ có một phần tử trên mỗi phía. Đây là **one-to-one matching mặc định** sau một bước biến đổi schema hợp lý.

### Cách B — Giữ từng code bằng many-to-one rõ ràng

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code) group_left
demo_match_request_rate{job="demo-join"}
```

Kỳ vọng:

| Method | Code | Tử số | Mẫu số | Ratio |
| --- | --- | ---: | ---: | ---: |
| GET | 500 | 6 | 120 | 0,05 |
| GET | 503 | 2 | 120 | 0,01667… |
| POST | 500 | 4 | 80 | 0,05 |

`group_left` cho phép **nhiều series LHS** ghép với **một series RHS** theo matching key sau khi `ignoring(code)`. Chi tiết `code` được giữ ở kết quả. Đây **không phải** hành vi mặc định mà là thao tác nhiều–một có điều kiện.

### Tại sao không dùng group modifier để “sửa mọi lỗi”?

Nếu RHS có nhiều series cùng matching key do trùng scrape jobs hoặc thêm nhãn `replica`, `group_left` vẫn không tạo ra một phép ghép hợp lệ duy nhất. Một phía được coi là “one” phải thực sự có **một phần tử trên mỗi key**. Group modifiers còn có thể tạo nhiều kết quả và làm tăng độ phức tạp của rules/dashboard. Hãy kiểm tra uniqueness và ý nghĩa nghiệp vụ trước khi dùng.

### Đừng dùng `sum without(code)` mù quáng

Một alternative:

```promql
sum without (code) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Trong lab, `sum without(code)` có thể tương đương `sum by(job,instance,service,env,method)`. Nhưng ở production, `without(code)` giữ **mọi nhãn khác**, kể cả `pod_uid`, `revision`, `endpoint` hoặc `cluster` mới được thêm vào một phía. Khi schema thay đổi, matching có thể đột ngột rỗng. Sử dụng `by(...)` nếu bạn muốn **hợp đồng nhãn đầu ra rõ ràng**, hoặc `without(...)` khi bạn cố ý giữ tất cả nhãn còn lại và đã kiểm soát schema.

## 18. Thí nghiệm 4: comparison, `bool` và set operators

### So sánh raw error_rate với budget

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

Kỳ vọng: chỉ **POST=4**, vì 4 > 3. GET 8 > 10 là sai; PUT không có LHS nên không vào kết quả.

Với `bool`:

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

Kỳ vọng: **GET=0**, **POST=1**, không có PUT. Nếu dùng expression này trực tiếp làm alerting rule, hãy nhớ **GET=0 vẫn là một sample có mặt trong instant vector**.

### Tập hợp giao/hợp/hiệu

```promql
# Intersection: giữ GET/POST từ LHS.
demo_match_error_rate{job="demo-join"}
and
demo_match_request_rate{job="demo-join"}
```

```promql
# Union: GET/POST từ error_rate, PUT từ request_rate.
demo_match_error_rate{job="demo-join"}
or
demo_match_request_rate{job="demo-join"}
```

```promql
# Difference: chỉ PUT từ request_rate.
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

Đây là các ví dụ về **presence**, không tự tính tổng hay tỷ lệ. Với `or`, giá trị GET trong kết quả là **8**, không phải 120, vì GET phía RHS có cặp LHS và không cần được thêm vào union.

### Cảnh báo khi nhìn metric name

Với `and`/`unless`, kết quả giữ tên metric và giá trị từ LHS. Với `or`, các phần tử GET/POST mang tên metric lỗi, trong khi PUT có thể mang tên metric request. Vì vậy kết quả union **có thể gồm nhiều metric names**. Không tạo recording rule cùng tên với một loại business metric duy nhất từ union mà chưa chuẩn hóa semantics.

## 19. Thử truy vấn qua Prometheus HTTP API và nhận biết lỗi

Trong lab, dùng API để xem response JSON:

```bash
curl -fsSG \
  --data-urlencode 'query=demo_match_error_rate{job="demo-join"} / demo_match_request_rate{job="demo-join"}' \
  'http://127.0.0.1:9090/api/v1/query'
```

Phản hồi thành công có dạng:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "env": "lab",
          "instance": "demo-exporter:8000",
          "job": "demo-join",
          "method": "GET",
          "service": "checkout"
        },
        "value": [1735689600, "0.06666666666666667"]
      }
    ]
  }
}
```

Đây là **mẫu JSON rút gọn để minh họa một phần tử**, không phải phản hồi đầy đủ của lab (thực tế còn POST và timestamp là thời điểm query tương ứng). Trường `value[0]` là Unix timestamp đánh giá query, `value[1]` là sample value biểu diễn dưới dạng chuỗi.

Một truy vấn **hợp lệ nhưng không có cặp** có thể trả:

```json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
```

Trong khi lỗi many-to-one do `ignoring(code)` sai thường có:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "many-to-one matching must be explicit ..."
}
```

Thông báo lỗi trên chỉ là **đoạn gợi ý**; câu chữ và HTTP status cụ thể có thể khác theo Prometheus version và loại duplicate. Đừng đồng nhất **vector rỗng thành công** với **query execution error**. Kiểm tra `status`, `errorType`/`error` và dữ liệu trong `data.result`.

### Test các cardinalities trước khi join

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
count by (job, instance, service, env, method) (
  demo_match_request_rate{job="demo-join"}
)
```

Nếu đếm lần lượt GET=2 ở LHS, GET=1 ở RHS, phép toán one-to-one theo khóa đó **chưa an toàn**. Bạn đã biết cách giải thích lỗi trước khi thay đổi modifier.

## 20. Tính năng fill của PromQL: ngoại lệ mới, không phải mặc định

Một số phiên bản Prometheus mới có **experimental fill modifiers** cho phép thay đổi hành vi loại bỏ các phần tử không có cặp trong phép toán nhị phân, bằng cách thay thế vế thiếu bằng một **giá trị float mặc định**. Theo tài liệu hiện hành, tính năng này cần bật:

```text
--enable-feature=promql-binop-fill-modifiers
```

Ví dụ chỉ dùng **trong môi trường có hỗ trợ và đã bật feature flag**:

```promql
demo_match_error_rate{job="demo-join"}
/
fill_left(0)
demo_match_request_rate{job="demo-join"}
```

Ý định ở đây là với method PUT **có RHS nhưng thiếu LHS**, bổ sung tử số 0. Tuy nhiên, **đây là một giả định nghiệp vụ cực kỳ mạnh**: không có metric lỗi **không đồng nghĩa chắc chắn 0 lỗi** nếu exporter chưa khởi tạo series, metric bị stale, scrape lỗi hoặc instrumentation thay đổi.

Các modifier được tài liệu mới mô tả bao gồm `fill(value)`, `fill_left(value)` và `fill_right(value)`; chúng **không** tạo series khi **cả hai phía cùng thiếu**, và không áp dụng cho set operators. Histogram samples không được hỗ trợ trong đường fill này. Chúng còn có ràng buộc với `on/ignoring/group_left/group_right` và thứ tự modifiers.

**Lab Compose của bài không bật feature flag này.** Không thêm nó vào một Prometheus production để “chữa” trường hợp ratio No data nếu chưa kiểm tra metric contract và version. Ở hành vi **mặc định**, phần tử không có cặp vẫn **bị loại khỏi phép toán số học/so sánh**.

## 21. Áp dụng trong thực tế: tỷ lệ HTTP lỗi giữa hai Counter đã rate

Đối với ứng dụng Spring Boot, Go hoặc một HTTP exporter, một metric thường gặp là:

```text
http_requests_total{job="checkout",service="checkout",method="GET",code="200"} ...
http_requests_total{job="checkout",service="checkout",method="GET",code="500"} ...
http_requests_total{job="checkout",service="checkout",method="POST",code="200"} ...
```

Đây là **Counter** có nhiều nhãn `code`. Để tính tỷ lệ lỗi HTTP 5xx, cần tổng lỗi/giây chia tổng requests/giây, hai bên phải có **cùng khóa nhãn**.

### Bước 1 — Xác định phạm vi và đơn vị

Hai vế đều có đơn vị `requests/second` sau khi gọi `rate`. Không chia Counter tích lũy trên một Pod mới khởi động cho Counter tích lũy trên Pod chạy một tuần rồi gọi kết quả là error ratio hiện tại.

### Bước 2 — Tính Counter rate theo từng series trước

```promql
rate(
  http_requests_total{
    job="checkout",
    code=~"5.."
  }[5m]
)
```

```promql
rate(
  http_requests_total{
    job="checkout"
  }[5m]
)
```

Hai vectors này thường không matching mặc định vì chúng vẫn có nhãn `code` khác nhau theo status; còn có thể có nhãn `instance`/`route`/`method`.

### Bước 3 — Chủ động tổng hợp về cùng một bộ nhãn

Ví dụ yêu cầu tỷ lệ lỗi **theo service và method**:

```promql
sum by (service, method) (
  rate(
    http_requests_total{
      job="checkout",
      code=~"5.."
    }[5m]
  )
)
/
sum by (service, method) (
  rate(
    http_requests_total{
      job="checkout"
    }[5m]
  )
)
```

Sau hai phép `sum by(service,method)`, mỗi vế đã có tối đa một series cho mỗi cặp `service+method`. **One-to-one matching mặc định** hoạt động vì hai vectors có bộ nhãn kết quả đồng nhất.

**Trên hệ thống nhiều cụm**, phải thêm nhãn `cluster` vào cả hai phép `sum by(cluster,service,method)` nếu những dịch vụ cùng tên ở các cluster khác nhau không được phép gộp. Nếu không, bạn có thể tính “tỷ lệ lỗi chung” một cách hợp lệ về cú pháp nhưng sai phạm vi.

### Điều kiện tỷ lệ lỗi bằng 0

Nếu exporter không phát `code="500"` khi chưa có lỗi, phía tử số có thể **không có series** cho một service/method dù bên dưới có requests. Khi ấy tỷ lệ có thể **rỗng**, không phải 0%. Một phép `sum by(...)` không thể tự sinh một nhóm nhãn chưa có ở input.

Các hướng xử lý hợp lệ tùy data contract:

1. **Khởi tạo series 0 ở nguồn** cho các tổ hợp labels được quy định, khi thư viện metrics hỗ trợ.
2. Đảm bảo có một request tổng và lỗi tổng **cùng khóa nhãn** được instrument nhất quán.
3. Nếu chủ đích coi vắng numerator là 0 **khi denominator thực sự còn tồn tại và telemetry đáng tin**, xây fallback theo nhãn từ denominator có kiểm soát, tách khỏi trường hợp target DOWN/missing metric.
4. Nếu không đủ bằng chứng, dashboard phải hiển thị **No data/unknown**, không báo SLO lỗi 0%.

### Vì sao `or vector(0)` không phải cách sửa tất cả?

```promql
sum by (service, method) (rate(http_requests_total{code=~"5.."}[5m]))
or vector(0)
```

`vector(0)` có **tập nhãn rỗng**. Nó không sinh ra đủ từng `service+method` đang thiếu lỗi. Kết quả có thể có một series 0 **không cùng label key** với denominator, rồi khi chia mặc định vẫn không khớp như mong muốn. Nếu thực sự có chính sách fallback zero, phải tạo series 0 **theo khóa từ một nguồn hiện hữu và đáng tin**, không ép 0 chung cho toàn hệ thống.

## 22. Đối chiếu JVM, container và Kubernetes: cùng tên dịch vụ chưa đủ để ghép

Trong hạ tầng thực tế, metrics từ nhiều exporters hiếm khi chia sẻ nguyên vẹn bộ nhãn:

| Nguồn | Nhãn thường thấy | Vấn đề với default matching |
| --- | --- | --- |
| Spring Boot/Micrometer | `job,instance,application,area,id` | Heap memory pools có `area/id`, process metrics không nhất thiết có |
| cAdvisor/kubelet | `cluster,node,namespace,pod,container,id,image` tùy provider | Có thể có cgroup cha, infra container, nhiều series cùng Pod |
| kube-state-metrics | `cluster,namespace,pod,container,resource,unit,node` và nhiều nhãn khác | Resource limits là metric cấu hình, keys thường khác cAdvisor |
| node_exporter | `job,instance,device,mountpoint,fstype` | Các metrics đĩa có nhãn device/mountpoint; host CPU labels khác |
| Ứng dụng HTTP | `service,route,method,code,instance` | Tử số lỗi theo code và mẫu số requests theo các chiều khác nhau |

### Ví dụ khái niệm: CPU sử dụng so với CPU limit của Kubernetes

Tử số có thể là:

```promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      container!="POD"
    }[5m]
  )
)
```

Giá trị là **CPU cores tương đương** theo thời gian.

Mẫu số từ kube-state-metrics, trong những cụm có metric và bộ nhãn phù hợp, có thể là:

```promql
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

Giả sử phía hạn mức còn đúng **một series dương** cho mỗi `cluster+namespace+pod+container` sau aggregation, có thể chia hai expressions:

```promql
sum by (cluster, namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      container!="",
      container!="POD"
    }[5m]
  )
)
/
max by (cluster, namespace, pod, container) (
  kube_pod_container_resource_limits{
    resource="cpu",
    unit="core"
  } > 0
)
```

Khi đó **không cần `on(...)`** vì hai phía đã được đưa về cùng bộ nhãn `cluster,namespace,pod,container` và có quan hệ một–một theo khóa đó.

**Nhưng đây chỉ là mẫu thiết kế có điều kiện, không phải copy/paste universal:**

- Không phải mọi kubelet/cAdvisor/CRI provider đều phát cùng metric names/labels.
- `cluster` có thể chưa được gắn ở một nguồn; `namespace/pod/container` có thể thiếu hoặc khác cách viết.
- Một số nguồn KSM phát các series với nhiều nhãn/duplicates; `max by` có thể che việc cùng một logical container có nhiều giá trị limit bất đồng nếu bạn không kiểm tra riêng.
- Không phải container nào cũng có **CPU limit hữu hạn**; query denominator cần tránh 0/không xác định và phân biệt với CPU request.
- Cần loại root/parent cgroup và duplicate scrape streams trước khi aggregate CPU usage.
- Hai metrics có thể thuộc **hai thời điểm/cập nhật khác nhau** trong cùng evaluation time. Matching đúng labels không chứng minh chúng được đo đồng bộ tuyệt đối.

### Bài học rút ra

Muốn có phép chia chính xác giữa JVM, container và orchestrator, hãy thống nhất **phạm vi định danh** (`cluster/namespace/pod/container` hoặc `service/instance`), **đơn vị** và **nguồn sở hữu nhãn**. Chỉ sau đó mới tạo phép toán vector/vector. Việc thêm `group_left` hoặc `ignoring` trước khi xác minh nguồn dữ liệu có thể dẫn đến lỗi nghiêm trọng.

## 23. Staleness và query-time: hai series từng matching có thể không matching hiện tại

Matching xảy ra trên **những phần tử của hai instant vectors tại cùng thời điểm đánh giá**. Đây không phải phép nối hai bảng lịch sử chỉ vì chúng từng có cùng nhãn.

Giả sử:

```text
10:00  error_rate GET=8, request_rate GET=120
10:01  error_rate GET không còn được exporter phát
10:01  request_rate GET vẫn được scrape
```

Sau khi Prometheus xử lý staleness của error_rate:

```promql
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

**không** còn cặp GET, dù trong TSDB vẫn có lịch sử error_rate ở 10:00. Khi dùng `last_over_time(error_rate[5m])` hoặc `rate(error_counter[5m])`, bạn có thể còn thấy dữ liệu từ quá khứ, nhưng điều đó không tự chứng minh metric đang hiện hành.

### Các bước kiểm tra khi phép toán trả rỗng

```promql
up{job="demo-join"}
```

```promql
demo_match_error_rate{job="demo-join"}
```

```promql
demo_match_request_rate{job="demo-join"}
```

```promql
count_over_time(demo_match_error_rate{job="demo-join"}[5m])
```

Nếu `up=0`, tập trung vào scrape error. Nếu `up=1` nhưng một metric family thiếu, kiểm tra exporter, metric relabeling, schema label và các điều kiện target. Nếu cả hai vế có dữ liệu, **mới** đi sâu vào matching key.

### Nhãn sau rollout

Nếu phiên bản mới của exporter thêm `revision="v2"` vào **chỉ một vế**, mặc định phép chia mất cặp dù `job`, `instance` và `method` không đổi. Nếu một phía đổi `instance` do Pod rollout, hai time series cũng không match trừ khi bạn aggregate theo khóa service phù hợp.

**Không** giải quyết tất cả thay đổi nhãn bằng `ignoring(revision,instance)` ngay lập tức: bạn có thể tạo một matching key quá rộng, làm hai replicas cùng một service trùng nhau. Trong nhiều bài toán, **aggregate per service trước** sẽ an toàn hơn ghép per instance một cách tùy tiện.

## 24. Recording rules và alerting rules áp dụng matching mặc định

### 24.1. Recording rule: tỷ lệ lỗi mô phỏng

Tạo `rules/demo.rules.yml` trong **thư mục lab**, không phải trong module bài học:

```yaml
groups:
  - name: demo-vector-matching
    interval: 30s
    rules:
      - record: demo:simulated_http_error_fraction
        expr: |
          demo_match_error_rate{job="demo-join"}
          /
          demo_match_request_rate{job="demo-join"}

      - record: demo:simulated_http_error_by_code_fraction
        expr: |
          demo_match_error_code_rate{job="demo-join"}
          /
          ignoring(code) group_left
          demo_match_request_rate{job="demo-join"}
```

Hai rules **khác nhau về mức chi tiết**:

- `demo:simulated_http_error_fraction` tạo dữ liệu per method (GET/POST).
- `demo:simulated_http_error_by_code_fraction` giữ thêm chiều `code` cho GET/POST, nên tạo nhiều series hơn.

Nhớ rằng recording rules tạo **metric names mới**, góp phần thêm series trong TSDB. Nếu một cặp không matching, rule có thể không tạo series cho phương thức đó. Không báo “0% lỗi” từ một series không tồn tại.

### 24.2. Alert: lỗi vượt budget theo method

Ví dụ một rule dựa trên toán tử so sánh mặc định:

```yaml
groups:
  - name: demo-vector-alerts
    interval: 30s
    rules:
      - alert: DemoErrorRateExceedsBudget
        expr: |
          demo_match_error_rate{job="demo-join"}
          >
          demo_match_error_budget_rate{job="demo-join"}
        for: 1m
        labels:
          severity: info
        annotations:
          summary: "Tốc độ lỗi vượt budget cho method trong lab"
```

Theo bộ dữ liệu lab, **POST** vượt budget, còn GET không. **PUT không có LHS** nên không vào alert; đây là điều kiện có chủ đích của metric contract, không chứng minh PUT dưới ngưỡng. Trong production, phải kiểm tra initialization và denominator/expected method inventory.

### 24.3. Alert: metric lỗi bị thiếu trong khi vẫn có request

Nếu hợp đồng metric **yêu cầu mọi method có request_rate đều có error_rate**:

```yaml
groups:
  - name: demo-vector-data-quality
    interval: 30s
    rules:
      - alert: DemoMethodMissingErrorSeries
        expr: |
          demo_match_request_rate{job="demo-join"}
          unless
          demo_match_error_rate{job="demo-join"}
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Một method có request_rate nhưng thiếu error_rate"
```

Trong lab, rule có thể chỉ ra **PUT**. Đây là **alert chất lượng telemetry**, không phải alert lỗi nghiệp vụ. Đừng bật nó nếu exporter có thiết kế hợp lệ là **không phát error_rate cho method chưa từng phát sinh lỗi**.

### 24.4. Alert: scrape DOWN và mất target

```yaml
groups:
  - name: demo-vector-scrape
    interval: 30s
    rules:
      - alert: DemoVectorExporterDown
        expr: up{job="demo-join"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Exporter demo-join đang DOWN"
```

Nếu target bị **gỡ khỏi discovery**, `up` có thể biến mất hẳn sau staleness; biểu thức `up==0` không còn series để firing. Cần thêm expected inventory hoặc kiểm tra job vắng mặt khi job bắt buộc tồn tại. Mất target là vấn đề **khác** với unmatched giữa hai metrics.

### 24.5. Vì sao tuyệt đối tránh `> bool` làm điều kiện alert trực tiếp?

```promql
demo_match_error_rate{job="demo-join"}
> bool
demo_match_error_budget_rate{job="demo-join"}
```

trả GET=0 và POST=1. Nếu dùng nguyên expression này làm điều kiện firing, **GET=0 vẫn là một phần tử output**, nên rule có thể tạo alert GET. Dùng phép so sánh **không `bool`**:

```promql
demo_match_error_rate{job="demo-join"}
>
demo_match_error_budget_rate{job="demo-join"}
```

để chỉ giữ những phương thức thật sự vượt budget.

### 24.6. Nạp rules vào lab nếu muốn thực hành

Trong thư mục lab, tạo `rules`, đặt các nhóm YAML trên vào những file hợp lệ (ví dụ `demo.rules.yml` và `demo.alerts.yml`), rồi thêm vào **cấp gốc** của `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

Và thêm vào **cùng** danh sách `volumes` của service Prometheus trong `compose.yaml`:

```yaml
  - ./rules:/etc/prometheus/rules:ro
```

Đây là fragment của danh sách volumes, **không** phải một file Compose độc lập. Không tạo khóa `volumes` trùng trong một service. Tạo thư mục/rule files trước khi áp dụng mount mới.

Kiểm tra:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/demo.rules.yml
```

Sau khi thay đổi cấu hình/mounts, cần tạo lại service theo quy trình lab và xác minh `/api/v1/rules`. Việc chỉnh file rules không tự bảo đảm Prometheus đã **reload**. Kết quả `promtool check rules` PASS chỉ xác minh cú pháp; phải test trên dữ liệu thật/giả lập và kiểm tra output matching trước khi đưa production.

## 25. Cardinality, hiệu năng truy vấn và khóa ghép quá rộng

Một phép ghép đúng về cú pháp vẫn có thể **rất tốn tài nguyên** hoặc sai nghiệp vụ nếu bỏ qua quá nhiều nhãn.

### Một số rủi ro điển hình

1. **Nhãn động**: `request_id`, `user_id`, `pod_uid`, `trace_id` hoặc path có ID ngẫu nhiên tạo nhiều time series và thay matching keys liên tục.
2. **Lỗi thiếu nhãn mới**: một phía được bổ sung `region` hoặc `revision` trong rollout, vế còn lại chưa bổ sung, làm tỷ lệ rỗng.
3. **Khóa quá rộng**: `on(job)` trong một job hàng nghìn instances khiến nhiều phần tử LHS và RHS cùng khóa, dễ phát sinh lỗi hoặc gộp sai khi bạn aggregate.
4. **Đếm trùng từ HA**: hai scrapers/remote-write replicas cùng ghi một metric với nhãn `replica` khác nhau; bỏ `replica` bừa bãi có thể tạo duplicate match groups.
5. **Root/parent cgroups**: metrics cAdvisor có nhiều cấp cgroup; ghép hoặc aggregate không lọc đúng leaf workload có thể đếm trùng CPU/memory.
6. **Kubernetes metadata churn**: gắn image ID, Pod UID hoặc revision vào một vế mà không có ở vế còn lại khiến query break.
7. **Aggregation không kiểm soát**: `sum without(...)` giữ nhãn mới không dự kiến; `sum by(...)` bỏ những nhãn thật sự cần để không trộn các cluster.
8. **Overmatching**: khi `on(service)` trên nhiều instances, nếu bạn cố dùng `group_left` cho dữ liệu chưa được aggregate, một sample RHS có thể bị dùng lại cho quá nhiều LHS, tạo kết quả tưởng hợp lý.

### Ước lượng kích thước ví dụ

Giả sử một metric `http_requests_total` có:

```text
20 instances
× 8 route templates
× 4 methods
× 6 response codes
= 3.840 series (giả định tất cả tổ hợp cùng xuất)
```

Đó chỉ là **ước lượng**, chưa tính `cluster`, `namespace`, exporters khác hoặc số versions sau rollout. Nếu bạn dùng matcher bỏ `code` nhưng không aggregate, một group `route+method+instance` có thể gặp tới 6 series ở LHS, dễ tạo non-unique matching.

Với Grafana panels dùng query tương tự trên nhiều thời điểm, Prometheus phải đánh giá phép ghép lặp lại ở mỗi step. Giảm series từ nguồn và **aggregate có chủ đích** thường hiệu quả hơn mở rộng join bằng nhiều group modifiers.

### Chẩn đoán số phần tử per matching key

```promql
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

Nếu các keys trả count >1, hãy tìm nguyên nhân: những nhãn bị bỏ khi matching có phải chiều dữ liệu cần thiết không? Bạn có định **tổng hợp** hay muốn giữ **chia theo chiều đó**? Đừng chỉ làm cho PromQL hết lỗi.

### Tại sao không cứ `sum by(service)` cho mọi trường hợp?

Nếu có 10 replicas ở 2 clusters đều tên `checkout`, `sum by(service)` làm trộn chúng. Có bài toán cần tổng toàn cầu, nhưng có bài toán cần alert riêng từng cluster. Các nhãn cần giữ là **quyết định về ranh giới nghiệp vụ và trách nhiệm vận hành**; vector matching chỉ thực thi quyết định đã được biểu diễn bằng labels.

## 26. Runbook: một phép toán vector/vector không có kết quả hoặc báo matching error

### Bảng chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Biện pháp phù hợp |
| --- | --- | --- |
| Hai metric riêng đều có dữ liệu, `A/B` rỗng | Nhãn không đồng nhất, khác `job/instance/env/code` | Xem labels thô hai phía, viết matching key |
| Một vế có code/route, vế kia không | Khác chiều phân tích | Aggregate về cùng nhãn, hoặc dùng modifier có chủ đích |
| `ignoring(code)` phát lỗi duplicate | Nhiều codes ở cùng method | `sum by(...)` hoặc `group_left` nếu cần chi tiết code |
| `on(job)` phát nhiều–nhiều | Một job có nhiều targets mỗi phía | Giữ `instance`/service/namespace hoặc aggregate đúng |
| Query thành công nhưng ít series hơn mong đợi | Những phần tử không có cặp bị bỏ | Kiểm tra `unless`, expected label inventory |
| Một series ratio có giá trị NaN/Inf | Có cặp nhưng denominator 0/NaN | Kiểm tra raw values, không nhầm với no match |
| `A > B` chỉ có POST | So sánh không `bool` lọc phần tử false | Dùng `> bool` chỉ cho dashboard kiểm tra, không alert trực tiếp |
| `A > bool B` vẫn không có PUT | PUT không có series LHS | `bool` không tạo matching key thiếu |
| `A and up` rỗng mặc dù target UP | Metric ứng dụng có nhãn thêm so với `up` | Dùng `and on(job,instance)` khi identity đúng |
| Ratio rỗng sau rollout | Có thêm nhãn `revision` hoặc đổi `instance` | Kiểm tra nhãn sau ingest, dùng schema ổn định |
| Ratio chỉ thiếu một Pod | Một Pod không còn metric hoặc target stale | So `up`, metric presence, timestamps, relabeling |
| Join đếm trùng sau HA migration | Duplicate scrape hoặc external labels | Kiểm tra jobs/scrape URLs, deduplicate theo kiến trúc |
| `or vector(0)` không thêm PUT vào tỷ lệ | Scalar zero có nhãn rỗng, không sinh matching key | Chỉnh metric contract/zero series có nhãn đúng |
| Metric name “biến mất” sau phép chia | Toán học vector/vector bỏ `__name__` | Đặt recording rule name mới, không dựa vào tên gốc |
| Grafana No data nhưng `up=1` | Schema nhãn, metric drop hoặc không matching | Kiểm tra raw metric và kết quả từng vế |
| Query trên native histogram có ít series | Phép toán với cặp histogram/float không hợp lệ | Dùng hàm chuyển đổi/aggregate phù hợp loại sample |
| Query báo unknown fill modifier | Feature flag/version không hỗ trợ | Không dùng experimental fill mặc định |
| Rule hiển thị firing dù so sánh bool=0 | Alert dùng `> bool` trực tiếp | Dùng so sánh lọc không `bool` |

### Quy trình 9 bước

**Bước 1 — Xác nhận query và thời điểm:** với Grafana, xem expression chính xác, variables, label filters và instant/range evaluation. Không suy từ ảnh chụp một panel không có thời gian.

**Bước 2 — Kiểm tra scrape/discovery:** `up` của từng job, `/api/v1/targets`, raw exporter `/metrics`, metric relabeling. Nếu không có dữ liệu ở nguồn, đừng sửa `on(...)` trước.

**Bước 3 — Chạy từng vế:** tách `A / B` thành query A và query B ở cùng timestamp; xem số phần tử, labels và units.

**Bước 4 — Lập bảng matching keys:** liệt kê `job,instance,service,env,method,code,region,cluster` có ở từng phía. Xác định những nhãn nào buộc phải giữ.

**Bước 5 — Kiểm tra uniqueness:** chạy `count by(<matching labels>)(A)` và `count by(<matching labels>)(B)`. Với one-to-one, mỗi matching key cần không quá một phần tử ở mỗi bên.

**Bước 6 — Chọn đúng biến đổi:** nếu khác code/status mà cần tổng lỗi, aggregate trước. Nếu cần giữ từng code, dùng `ignoring(code) group_left` với RHS một phần tử/method.

**Bước 7 — Đọc kết quả đúng:** vector rỗng khác zero; matched với denominator 0 khác no-match; `bool` chỉ biến giá trị của **cặp đã matching** thành 0/1.

**Bước 8 — Kiểm thử tình huống lỗi:** remove metric, đổi nhãn một bên, tạo duplicate key, restart exporter; kiểm tra recording/alerting rules và no-data.

**Bước 9 — Chốt metric contract:** nếu vấn đề do instrumentation, sửa ở nguồn và chuẩn hóa nhãn, tránh để mọi Grafana panel tự làm một cách khác nhau.

### Kiểm tra nhanh trong PromQL expression browser

```promql
# 1. Có những target nào?
up{job="demo-join"}
```

```promql
# 2. Phía trái có gì?
demo_match_error_rate{job="demo-join"}
```

```promql
# 3. Phía phải có gì?
demo_match_request_rate{job="demo-join"}
```

```promql
# 4. Điều gì không có cặp tương ứng theo full labels?
demo_match_request_rate{job="demo-join"}
unless
demo_match_error_rate{job="demo-join"}
```

```promql
# 5. Khóa dự định có duy nhất không?
count by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
```

```promql
# 6. Phép toán số học thực sự trả gì?
demo_match_error_rate{job="demo-join"}
/
demo_match_request_rate{job="demo-join"}
```

Giữ thói quen kiểm tra **từng vế + matching key + query cuối** sẽ tiết kiệm nhiều thời gian hơn thử ngẫu nhiên các modifiers.

## 27. Bài tập thực hành có đáp án

Các bài dưới đây dùng **bộ dữ liệu lab** đã định nghĩa hoặc các series giả lập được ghi rõ. Bạn có thể thử trên Prometheus và đối chiếu đáp án. Hãy phân biệt **kết quả của phép toán**, **trạng thái hiện diện của series** và **diễn giải nghiệp vụ**.

### Bài 1 — Dự đoán số cặp

Vế A có `method=GET,POST`. Vế B có `method=GET,POST,PUT`. Tất cả các nhãn khác giống nhau. Với `A / B`, có bao nhiêu phần tử kết quả?

**Đáp án:** **2** cặp GET, POST. PUT không có LHS matching nên bị loại; mặc định không thêm PUT=0.

### Bài 2 — Không cùng metric name

`demo_match_error_rate` và `demo_match_request_rate` có tên metric khác nhau. Điều này tự động khiến chúng không match?

**Đáp án:** **không**. Tên metric `__name__` không phải điều kiện yêu cầu hai metrics phải cùng tên trong vector matching mặc định. Cần so bộ nhãn thông thường và giá trị của chúng.

### Bài 3 — Một nhãn thừa

`A{job="x",instance="a",method="GET",code="500"}` và `B{job="x",instance="a",method="GET"}` có match mặc định?

**Đáp án:** **không**. A có thêm `code`. Muốn tính tổng lỗi GET so với requests GET, nên aggregate A theo bộ nhãn mong muốn hoặc dùng modifier phù hợp nếu thực sự cần giữ code.

### Bài 4 — Giá trị nhãn khác

`A{method="GET",env="prod"}` và `B{method="GET",env="staging"}` có match?

**Đáp án:** không, vì `env` khác. Việc bỏ `env` chỉ hợp lệ khi chính sách nghiệp vụ cho phép gộp prod/staging, điều hiếm khi đúng cho cảnh báo production.

### Bài 5 — Đếm lỗi/requests GET

Trong lab, GET có 8 errors/s và 120 requests/s. Kết quả phép chia mặc định bằng bao nhiêu?

**Đáp án:** `8/120 = 0,066666…`, tức khoảng **6,67%**. Kết quả chỉ áp dụng cho GET có dữ liệu đủ hai phía, không phải tỷ lệ toàn service nếu còn POST/PUT.

### Bài 6 — Numerator không tồn tại

Lab có PUT requests/s=20 nhưng `demo_match_error_rate{method="PUT"}` không tồn tại. Ratio PUT bằng 0%?

**Đáp án:** **không xác định từ phép chia này**. Kết quả PUT **không có series**. Muốn báo 0% phải có hợp đồng chứng minh tử số bằng 0 hoặc fallback được thiết kế có điều kiện, không tự coi missing=zero.

### Bài 7 — Numerator có mẫu đúng bằng 0

Hai metrics `demo_match_zero_case{method="PATCH"}=0` và `demo_match_denominator_case{method="PATCH"}=40` có bộ nhãn giống nhau. Ratio là gì?

**Đáp án:** **0**, một kết quả hợp lệ vì cả hai phần tử tồn tại và matching. Khác với PUT trong bài 6.

### Bài 8 — Chia cho 0

Với `vector(8)/vector(0)`, output rỗng hay có giá trị đặc biệt?

**Đáp án:** hai phần tử có bộ nhãn rỗng giống nhau nên **matching**; phép chia float cho 0 cho kết quả `+Inf` theo IEEE 754. Không nhầm với trường hợp không có cặp.

### Bài 9 — So sánh không `bool`

Lab có GET error=8/budget=10 và POST error=4/budget=3. `error > budget` trả phần tử nào, với giá trị nào?

**Đáp án:** chỉ **POST=4**. Khi không dùng `bool`, comparison lọc false và giữ giá trị **LHS** của những cặp thỏa điều kiện.

### Bài 10 — So sánh có `bool`

Với cùng dữ liệu, `error > bool budget` trả gì?

**Đáp án:** **GET=0**, **POST=1**. Không có PUT vì không có LHS matching. Không dùng thẳng biểu thức này làm alert firing vì sample có giá trị 0 vẫn có mặt.

### Bài 11 — Toán tử `or`

Với error_rate GET=8, POST=4 và request_rate GET=120, POST=80, PUT=20, `error_rate or request_rate` cho những giá trị nào?

**Đáp án:** GET=8 và POST=4 từ LHS, PUT=20 từ RHS. `or` là union theo presence, **không** cộng giá trị của các cặp matching.

### Bài 12 — Toán tử `unless`

`request_rate unless error_rate` cho gì trong lab? Có thể gọi nó là “các method không có lỗi” không?

**Đáp án:** trả **PUT=20**, tức method có request series nhưng **không có error_rate series matching**. Không đủ bằng chứng để kết luận PUT không có lỗi thực tế.

### Bài 13 — Ghép với `up`

`up{job="checkout",instance="a"}=1` nhưng metric ứng dụng có thêm `method="GET"`. Phép toán `http_requests_total and up` có match mặc định không? Cách lọc theo target UP?

**Đáp án:** không match mặc định khi bộ nhãn khác. Khi `job,instance` thật sự là khóa target, có thể viết:

```promql
http_requests_total{job="checkout"}
and on (job, instance)
(up{job="checkout"} == 1)
```

Với nhiều clusters hoặc HA streams, cần xác minh thêm khóa định danh phù hợp.

### Bài 14 — Vì sao `ignoring(code)` vẫn báo lỗi?

Lab có GET lỗi code 500=6 và code 503=2; RHS chỉ có GET requests=120. Vì sao `A / ignoring(code) B` không tự trả hai ratio?

**Đáp án:** bỏ `code` khiến hai series GET ở LHS có **cùng matching key**; phép chia one-to-one không còn duy nhất. Muốn chi tiết theo code dùng `ignoring(code) group_left` khi RHS duy nhất; muốn tổng GET trước khi chia dùng `sum by(job,instance,service,env,method)` rồi chia mặc định.

### Bài 15 — Tổng hợp để sửa schema

Hãy viết phép chia tổng lỗi theo method từ `demo_match_error_code_rate` cho tổng requests mà **không cần group modifier**.

**Đáp án:**

```promql
sum by (job, instance, service, env, method) (
  demo_match_error_code_rate{job="demo-join"}
)
/
demo_match_request_rate{job="demo-join"}
```

Khi cả hai phía có đúng những nhãn này và unique per method, one-to-one matching mặc định hoạt động.

### Bài 16 — Many-to-one theo ý nghĩa nghiệp vụ

Bạn muốn ba ratio riêng: GET/500, GET/503, POST/500; nên aggregate `code` hay dùng `group_left`?

**Đáp án:** giữ `code` bằng:

```promql
demo_match_error_code_rate{job="demo-join"}
/
ignoring(code) group_left
demo_match_request_rate{job="demo-join"}
```

Đây là **many-to-one có chủ ý**. Nếu muốn một tỷ lệ tổng cho GET, aggregation `sum by(...)` mới là lựa chọn đúng.

### Bài 17 — Tỷ lệ lỗi từ Counters

Một HTTP Counter có nhãn `service,instance,method,code`. Tại sao dùng trực tiếp `http_requests_total{code=~"5.."} / http_requests_total` thường không cho kết quả đúng?

**Đáp án:** các series theo code có labels khác, Counter tích lũy còn có reset/tuổi tiến trình khác nhau. Cần `rate` trước để đo tốc độ, rồi aggregate numerator và denominator theo **cùng bộ nhãn** như `service,method` trước khi chia; kiểm soát số không và missing.

### Bài 18 — Nhiều vế có bằng số lượng phần tử

LHS có 20 series, RHS có 20 series. Có bảo đảm 20 cặp?

**Đáp án:** không. Số lượng bằng nhau không nói gì về **các matching keys**. Có thể 0 cặp nếu nhãn khác; cũng có thể xảy ra duplicate key error sau khi dùng modifier khiến khóa không duy nhất.

### Bài 19 — Alert không firing khi mất metric

Một alert `error_rate / request_rate > 0.05` từng firing, sau deploy error_rate bị bỏ khỏi exposition trong khi request_rate còn. Alert hết firing có nghĩa hệ thống đã hết lỗi?

**Đáp án:** không. Tử số thiếu khiến phép chia không có matching element, biểu thức so sánh có thể trả vector rỗng. Cần giám sát scrape health, metric presence và data contract độc lập với cảnh báo error ratio.

### Bài 20 — Cardinality và nhãn bổ sung

Một đội thêm `revision="v2"` chỉ vào metric numerator, khiến kết quả ratio rỗng. Nên lập tức `ignoring(revision)`?

**Đáp án:** trước tiên xem nguồn sở hữu nhãn, đối chiếu bộ nhãn hai phía và kiểm tra nếu bỏ revision sẽ làm **nhiều series trùng khóa**. Có thể cần sửa instrumentation, chuẩn hóa schema hoặc aggregate theo khóa service/cluster; `ignoring` không phải cách chữa mọi trường hợp.

### Bài 21 — Set operators và matching nhiều–nhiều

`A and on(service) B` có thể dùng `group_left` cùng lúc không?

**Đáp án:** không. Các logical/set operators `and`/`or`/`unless` có matching dựa trên sự hiện diện và **không dùng group modifiers**. `on(service)` có thể giới hạn khóa matching nếu được sử dụng đúng, nhưng nó có thể làm phép chọn rất rộng; cần kiểm chứng ý nghĩa từng series.

### Bài 22 — Tác động của staleness

Hai series A/B từng có cùng nhãn. A ngừng xuất và trở thành stale, B vẫn còn. `A/B` ở thời điểm hiện tại có tính được giá trị A cũ với B mới không?

**Đáp án:** **không** theo instant matching mặc định, vì A không còn phần tử hiện hành. Range query vẫn có thể nhìn lịch sử A, nhưng điều đó là một phép phân tích theo thời gian khác, không tự khôi phục A trong instant vector.

### Bài 23 — Kiểm tra đầu ra metric name

Sau `A/B`, output có tiếp tục mang tên `A` như Counter/Gauge gốc không?

**Đáp án:** không; phép số học vector/vector **bỏ metric name** trong kết quả. Nếu muốn tên rõ nghĩa, dùng recording rule với `record: ...` và định nghĩa đơn vị/tập nhãn đúng.

### Bài 24 — “Sửa” dữ liệu bằng `fill`

Một người thấy bài mới trên tài liệu Prometheus về `fill_left(0)` và muốn bật trên production để không còn No data. Có nên?

**Đáp án:** **không tự động**. `fill` là tính năng experimental, phụ thuộc version/flag và dữ liệu float; việc thay missing bằng 0 là quyết định nghiệp vụ có thể che metric lỗi/target DOWN. Trước hết xác minh metric contract, scrape health, đủ nhãn và cách đánh giá no-data.

## 28. Checklist và tài liệu tham khảo

### Checklist để xác nhận một phép ghép giữa hai instant vectors

- [ ] Đã xem **hai instant vector inputs riêng biệt** ở cùng evaluation time.
- [ ] Biết LHS/RHS có bao nhiêu phần tử, các values và labels thực tế là gì.
- [ ] Nhận diện `__name__` là nhãn đặc biệt; **hai metric names khác nhau vẫn có thể matching**.
- [ ] Với mặc định, đã so **toàn bộ bộ nhãn thông thường và giá trị** của hai phía.
- [ ] Không dùng thứ tự phần tử trong vector làm khóa ghép.
- [ ] Đã kiểm tra mỗi matching key có tối đa một phần tử mỗi phía đối với số học/so sánh one-to-one.
- [ ] Hiểu phần tử **không có cặp** bị loại khỏi kết quả số học/so sánh mặc định.
- [ ] Phân biệt **không có series**, **sample=0**, **NaN/Inf khi chia cho 0** và **execution error vì matching không duy nhất**.
- [ ] Biết `bool` chỉ trả 0/1 cho **các cặp đã matching**, không sinh 0 cho phần tử không có cặp.
- [ ] Dùng phép so sánh **không `bool`** trong điều kiện firing alert khi muốn chỉ giữ phần tử vượt ngưỡng.
- [ ] Đã hiểu `and`/`or`/`unless` là toán tử tập hợp theo presence, không thực hiện số học trên sample values.
- [ ] Không dùng `group_left/group_right` với logical/set operators.
- [ ] Khi nhãn lệch, quyết định rõ nên **sửa instrumentation**, **aggregate**, **on/ignoring** hay **many-to-one**.
- [ ] Với `on(...)`, tập nhãn được chọn vẫn đủ phân biệt service/cluster/instance cần thiết.
- [ ] Với `ignoring(...)`, việc bỏ nhãn không vô tình tạo duplicate matching keys.
- [ ] Nếu dùng `group_left`, phía được coi là “one” thực sự có một phần tử trên mỗi khóa.
- [ ] Không dùng `or vector(0)` bừa bãi để che dữ liệu numerator thiếu theo nhiều labels.
- [ ] Với Counters, đã `rate` từng series trước khi aggregate và chia hai rates có cùng đơn vị.
- [ ] Khi tính tỷ lệ HTTP, đã xác nhận có dữ liệu về 0 lỗi hoặc chính sách xử lý missing có căn cứ.
- [ ] Biết `up` là metric target-level; nhãn chỉ có trong metrics ứng dụng không tự xuất hiện trong `up`.
- [ ] Khi data missing, đã kiểm tra **target discovery, scrape, metric relabeling, staleness** trước khi sửa matching.
- [ ] Đã đối chiếu metric names/labels sau upgrade exporter, Spring Boot/Micrometer, cAdvisor, kubelet hoặc Prometheus.
- [ ] Đã tránh cộng trùng các metrics từ hai jobs/HA replicas và root/parent cgroups.
- [ ] Recording rules có tên, đơn vị và nhãn output được định nghĩa ổn định.
- [ ] Alerting rules được test cả **match**, **no-match**, **duplicate match**, **zero value** và **missing metric**.
- [ ] Không bật experimental `fill` chỉ để dập Grafana No data mà chưa có data contract.
- [ ] Đã kiểm tra số series/cardinality và chi phí truy vấn sau khi thêm aggregation hoặc group modifiers.
- [ ] Có runbook vận hành và bài kiểm thử sau mỗi lần thay đổi scrape labels, relabeling hoặc instrumentation.

### Tài liệu Prometheus chính thức

- **Operators và vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL basics, instant/range vectors và selectors:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Metric và label naming:** https://prometheus.io/docs/practices/naming/
- **Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **Prometheus HTTP API:** https://prometheus.io/docs/prometheus/latest/querying/api/

Một số khả năng như native histogram binary operations, group modifiers mở rộng hoặc experimental `fill` có thể thay đổi theo phiên bản Prometheus. Khi sử dụng ngoài lab, **đối chiếu tài liệu với phiên bản server đang chạy** và xác minh kết quả bằng query API. Đừng giả định mọi cú pháp xuất hiện trong tài liệu `latest` đều có sẵn trên một cluster production cũ.

**Kết luận:** với phép toán giữa **hai instant vectors**, Prometheus mặc định tìm **một cặp duy nhất có bộ nhãn tương ứng** và chỉ thực hiện số học/so sánh trên những cặp đó. Tên metric không buộc phải giống nhau; những nhãn bổ sung như `code`, `route`, `instance` hoặc `region` có thể làm mất cặp nếu hai phía không cùng schema. **No match khác 0**, và **non-unique matching khác No match**. Khi bạn kiểm tra riêng từng vector, xác định đúng matching key, chọn aggregation hoặc modifiers có chủ đích, đồng thời kiểm tra staleness, scrape và metric contract, PromQL sẽ cho ra những tỷ lệ, recording/alerting rules và dashboard Grafana có thể giải thích được thay vì những biểu đồ “No data” khó hiểu hoặc con số hợp lý nhưng sai ranh giới tài nguyên.
