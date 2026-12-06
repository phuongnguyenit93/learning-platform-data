# Ghép một với một và yêu cầu duy nhất của khóa ghép

## 1. Vì sao hai vector đều có dữ liệu nhưng phép chia lại rỗng hoặc báo lỗi?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics từ các instance qua scrape, service discovery và relabeling, lưu thành chuỗi thời gian trong TSDB, rồi tính toán bằng PromQL để phục vụ Grafana, recording rules và alerting rules. Một bài toán phổ biến là lấy **số request lỗi chia cho tổng số request** trên từng dịch vụ hoặc instance.

Với hai số vô hướng, phép chia rất đơn giản: `5 / 100 = 0,05`. Nhưng nếu hai vế là **instant vector**, Prometheus cần biết **phần tử ở bên trái phải chia cho phần tử nào ở bên phải**. Quyết định này dựa trên **tập nhãn được sử dụng làm khóa ghép** (*matching key*).

Chẳng hạn hai phép đo cùng một instance:

```text
app_error_requests_per_second{job="checkout",instance="checkout-a:8080"} 5
app_all_requests_per_second{job="checkout",instance="checkout-a:8080"} 100
```

Về mặt nghiệp vụ, tỷ lệ lỗi là 5%. Tuy nhiên, nếu một bên có thêm nhãn `source="http"` mà bên kia không có, phép ghép mặc định có thể **không tìm thấy cặp**. Ngược lại, nếu ta chỉ ghép trên `job` nhưng job có nhiều instance, nhiều phần tử có cùng khóa ghép và phép số học **không còn là một-với-một**.

Bài thuộc chương **Ghép vector** và hướng đến ba năng lực:

1. Hiểu chính xác **one-to-one vector matching**: mỗi phần tử phải có một đối tác khớp **duy nhất** ở phía bên kia.
2. Chọn khóa ghép với `on(...)` hoặc `ignoring(...)` mà không làm trùng khóa giữa instance, namespace, cluster hoặc các chiều nhãn khác.
3. Đọc lỗi matching, dùng truy vấn kiểm tra uniqueness và sửa biểu thức bằng aggregation phù hợp thay vì chỉ thêm `group_left` hoặc xóa nhãn bừa.

Các ví dụ dùng những metric như `app_error_requests_per_second` và `app_all_requests_per_second` làm **dữ liệu minh họa**. Chúng không phải metric mặc định được Prometheus tạo ra; trong hệ thống thật có thể tạo từ recording rules hoặc tính trực tiếp bằng `rate(http_requests_total[5m])`.

## 2. Nền tảng: instant vector và khóa ghép

Một **instant vector** là tập các phần tử; mỗi phần tử đại diện cho một chuỗi thời gian ở thời điểm đánh giá, mang bộ nhãn và giá trị. Ví dụ:

```text
app_error_requests_per_second{cluster="prod",job="checkout",instance="a"} 5
app_error_requests_per_second{cluster="prod",job="checkout",instance="b"} 2
```

Prometheus phân biệt hai series bằng tên metric và các nhãn; tuy nhiên **khi so khớp hai vector bằng toán tử nhị phân**, tên metric của hai vector không cần giống nhau. Các nhãn tham gia ghép mới quyết định phần tử tương ứng.

Có thể hình dung quy trình:

```mermaid
flowchart LR
    L[Vector trái<br/>nhãn + giá trị] --> KL[Tạo khóa ghép<br/>theo mặc định / on / ignoring]
    R[Vector phải<br/>nhãn + giá trị] --> KR[Tạo khóa ghép<br/>cùng quy tắc]
    KL --> M{Mỗi khóa có<br/>đúng 1 phần tử<br/>ở mỗi phía?}
    KR --> M
    M -->|Có cặp duy nhất| OP[Tính toán từng cặp<br/>ví dụ L / R]
    M -->|Không có đối tác| DROP[Không có phần tử kết quả<br/>cho khóa thiếu đối tác]
    M -->|Có khóa trùng| ERR[Lỗi cardinality / matching<br/>hoặc phải thiết kế ghép khác]
```

**Định nghĩa thực dụng:** với một phép toán một-với-một và một khóa `K`, mỗi giá trị khóa đang được ghép phải đại diện cho **không quá một phần tử** ở mỗi phía. Những khóa có một phần tử ở mỗi phía tạo thành **một cặp duy nhất**. Khóa chỉ xuất hiện một phía **không tạo kết quả** trong phép toán số học mặc định.

Số phần tử của hai vector **không nhất thiết bằng nhau**. Ví dụ bên trái có 2 instance, bên phải có 3 instance nhưng chỉ 2 instance trùng khóa: phép chia tạo 2 kết quả; phần tử thứ ba ở bên phải bị bỏ vì không có đối tác.

### 2.1. “Series duy nhất” và “khóa ghép duy nhất” không phải một khái niệm

Hai series có thể **hoàn toàn hợp lệ và khác danh tính trong TSDB** nhưng trở thành **trùng khóa ghép** khi người viết PromQL bỏ qua các nhãn phân biệt.

```text
# Hai series khác nhau, hợp lệ trong TSDB:
http_requests_total{job="checkout",instance="a",code="200"} 1000
http_requests_total{job="checkout",instance="a",code="500"} 10

# Nếu ghép bằng on(job, instance), cả hai có khóa:
K = {job="checkout",instance="a"}
```

Vì vậy lỗi “khóa trùng” không nhất thiết nghĩa là Prometheus lưu dữ liệu trùng sai. Nó có thể nghĩa là **truy vấn đã bỏ qua nhãn `code` quá sớm**, dẫn đến hai series vốn phân biệt được lại cạnh tranh cho một đối tác.

## 3. Ghép một-với-một mặc định: bộ nhãn phải khớp

Xét hai instant vector tại cùng thời điểm đánh giá:

**Vector trái A — số request lỗi mỗi giây:**

```text
app_error_requests_per_second{cluster="prod",job="checkout",instance="a"} 5
app_error_requests_per_second{cluster="prod",job="checkout",instance="b"} 2
```

**Vector phải B — tất cả request mỗi giây:**

```text
app_all_requests_per_second{cluster="prod",job="checkout",instance="a"} 100
app_all_requests_per_second{cluster="prod",job="checkout",instance="b"} 50
app_all_requests_per_second{cluster="prod",job="checkout",instance="c"} 80
```

Truy vấn:

```promql
app_error_requests_per_second
/
app_all_requests_per_second
```

Vì các nhãn tương ứng trùng nhau, Prometheus tìm được hai cặp:

| Khóa ghép (cluster, job, instance) | Bên trái A | Bên phải B | Kết quả A/B |
| --- | ---: | ---: | ---: |
| `prod, checkout, a` | 5 | 100 | **0,05 (5%)** |
| `prod, checkout, b` | 2 | 50 | **0,04 (4%)** |
| `prod, checkout, c` | Không có | 80 | **Không có phần tử kết quả** |

Ví dụ kết quả (tên metric bị loại trong phép toán số học):

```text
{cluster="prod",job="checkout",instance="a"} 0.05
{cluster="prod",job="checkout",instance="b"} 0.04
```

**Bài học:** một-với-một **không tự điền** giá trị 0 cho instance `c`, và cũng không tính sai bằng cách ghép bất kỳ phần tử nào khác “gần đúng”. Nó chỉ giữ những cặp khớp quy tắc.

### 3.1. Điều kiện của phép toán số học nhị phân

Các toán tử số học như `+`, `-`, `*`, `/` và nhiều toán tử khác hoạt động theo từng cặp phần tử của hai instant vector. Điều kiện ghép không thay đổi chỉ vì ta thay `/` bằng `*`. Phần kết quả và phép toán có những quy tắc riêng khi mẫu là native histogram, nhưng **khóa ghép và tính duy nhất của cặp** vẫn là vấn đề phải giải quyết trước.

Với scalar và vector, ví dụ:

```promql
app_error_requests_per_second * 100
```

đây là phép toán **vector–scalar**, nhân mỗi phần tử với 100, **không cần tìm đối tác ở vector bên kia**. Không nên nhầm nó với phép ghép hai vector.

## 4. Vì sao hai vector “đúng dịch vụ” nhưng không khớp?

Giả sử bên trái được lấy từ một bộ instrumentation và có thêm nhãn nguồn:

```text
app_error_requests_per_second{cluster="prod",job="checkout",instance="a",source="http"} 5
```

Còn bên phải:

```text
app_all_requests_per_second{cluster="prod",job="checkout",instance="a",source="gateway"} 100
```

Hai series chỉ khác `source`, nhưng mặc định PromQL xét nhãn tham gia so khớp và sẽ **không tìm thấy cặp**. Kết quả có thể rỗng dù từng truy vấn riêng lẻ đều có dữ liệu.

Ta có thể chủ động chọn khóa ghép:

```promql
app_error_requests_per_second
/ on(cluster, job, instance)
app_all_requests_per_second
```

Hoặc bỏ qua một nhãn cụ thể:

```promql
app_error_requests_per_second
/ ignoring(source)
app_all_requests_per_second
```

Trong ví dụ này, **cả hai cách đều cho cặp 5/100**, với điều kiện trên mỗi phía **chỉ có một phần tử** cho khóa đang dùng.

**Phân biệt hai modifier:**

| Modifier | Nguyên tắc | Tình huống phù hợp | Rủi ro |
| --- | --- | --- | --- |
| `on(cluster,job,instance)` | **Chỉ** xét các nhãn liệt kê khi ghép | Muốn định nghĩa chính xác identity theo cluster/job/instance | Nếu bỏ sót `cluster`, nhiều instance khác cluster có thể cùng khóa |
| `ignoring(source)` | Xét bộ nhãn của hai phần tử **sau khi bỏ** các nhãn được liệt kê | Hai metric chỉ khác nhau ở metadata `source` | Nếu còn nhãn khác khác nhau, vẫn không khớp; nếu bỏ nhãn phân biệt, dễ trùng khóa |

### 4.1. `on(...)` không tự tổng hợp dữ liệu

Nếu một vector có:

```text
app_error_requests_per_second{job="checkout",instance="a",code="500"} 3
app_error_requests_per_second{job="checkout",instance="a",code="503"} 2
```

và vector còn lại chỉ có:

```text
app_all_requests_per_second{job="checkout",instance="a"} 100
```

thì dùng:

```promql
app_error_requests_per_second
/ on(job, instance)
app_all_requests_per_second
```

**không biến 3 và 2 thành 5**. Hai phần tử trái cùng khóa `{job="checkout",instance="a"}`; phép toán một-với-một bị vi phạm. Nếu muốn tỷ lệ **lỗi tổng**, phải **tổng hợp theo nhãn trước**, thay vì trông chờ `on()` thực hiện cộng giúp.

### 4.2. `ignoring(...)` cũng không chữa được khóa trùng

Biểu thức:

```promql
app_error_requests_per_second
/ ignoring(code)
app_all_requests_per_second
```

vẫn bỏ qua `code` và tạo **hai bản cùng khóa `job,instance`** bên trái. Việc bỏ nhãn chỉ thay cách tính khóa, không thay số phần tử hay số phép đo.

## 5. Yêu cầu duy nhất của khóa ghép

Một-với-một yêu cầu **mỗi khóa ghép không được xuất hiện nhiều lần trong cùng một phía** đối với các phần tử tham gia matching.

Gọi `K(s)` là khóa tạo từ nhãn của phần tử `s` sau khi áp dụng mặc định/`on`/`ignoring`. Với vector trái `L` và phải `R`, các cặp hợp lệ thỏa:

```text
L:  K1 -> một phần tử        R:  K1 -> một phần tử      => một cặp
L:  K2 -> một phần tử        R:  K2 -> không có          => không ra kết quả
L:  K3 -> hai phần tử        R:  K3 -> một phần tử      => không phải one-to-one
L:  K4 -> hai phần tử        R:  K4 -> hai phần tử      => many-to-many
```

Các trường hợp `K3` hoặc `K4` không thể biến thành ghép một-với-một chỉ bằng dấu ngoặc. Với các toán tử số học/so sánh, Prometheus có thể báo lỗi liên quan đến **duplicate series for the match group**, **multiple matches** hoặc **many-to-many matching not allowed**, tùy phía trùng và vị trí kiểm tra.

### 5.1. Thế nào là khóa đủ mạnh?

Một khóa ghép phải phản ánh đúng **đơn vị đo** mà hai metric muốn so sánh:

| Mục tiêu | Khóa ghép thường cần | Vì sao |
| --- | --- | --- |
| Tỷ lệ lỗi trên mỗi instance | `cluster, namespace, job, instance` hoặc một tập tương đương duy nhất | Không ghép nhầm các replica |
| Tỷ lệ lỗi trên mỗi service | `cluster, namespace, service` | Đã tổng hợp bỏ `instance` ở **cả hai phía** |
| Tỷ lệ CPU theo Pod và container | `cluster, namespace, pod, container` | Một Pod có thể có nhiều container; Pod name lặp giữa namespace/cluster |
| Một SLI theo route | `cluster, service, route`, kèm các chiều thật sự quan trọng | Tránh gộp nhầm các route và traffic populations |

Không có một danh sách nhãn chính xác cho mọi hệ thống. **`instance`** có thể trùng giữa các cluster, tên Pod có thể trùng giữa namespace, và một service có thể phát nhiều loại metric theo `method`/`status`. Muốn chọn khóa đúng, phải quan sát **label set thực tế** và xác định đơn vị đo mong muốn.

### 5.2. Dữ liệu trùng khóa nhưng TSDB vẫn hợp lệ

Giả sử:

```text
L:
  app_error_rate{cluster="prod",instance="a",code="500"} 3
  app_error_rate{cluster="prod",instance="a",code="503"} 2
R:
  app_all_rate{cluster="prod",instance="a"} 100
```

Hai series bên trái **không trùng trong TSDB**, vì `code` khác nhau. Nhưng với `on(cluster,instance)`, cả hai đều có khóa `(prod,a)`. Đây là **va chạm của matching key do truy vấn chọn**, không phải nhất thiết là lỗi scrape hoặc TSDB. Cách sửa phụ thuộc câu hỏi nghiệp vụ: tổng hợp lỗi theo instance (một-với-một) hay cố ý giữ tỷ lệ theo từng code (nhiều-với-một).

## 6. Cách sửa đúng: tổng hợp hai vế về cùng một cấp

Nếu mục tiêu là **tỷ lệ lỗi trên từng instance**, không cần giữ riêng nhãn `code` trong phép chia. Hãy tính tốc độ counter trên từng series, sau đó tổng hợp mỗi vế theo **cùng một bộ nhãn**:

```promql
sum by (cluster, namespace, service, instance) (
  rate(http_requests_total{
    job="checkout",code=~"5.."
  }[5m])
)
/
sum by (cluster, namespace, service, instance) (
  rate(http_requests_total{
    job="checkout"
  }[5m])
)
```

Giải thích từng tầng:

1. `http_requests_total[5m]` chọn counter theo series với nhãn ban đầu, gồm instance/code/method/route nếu có.
2. `rate(...[5m])` tính tốc độ **từng counter** trước khi cộng để có thể xử lý reset theo nguồn.
3. `sum by (cluster,namespace,service,instance)` bỏ các chiều như `code`/`route`/`method` thông qua **phép cộng thật sự**.
4. Cả hai vế lúc này có **tối đa một phần tử cho mỗi khóa** `(cluster,namespace,service,instance)`.
5. Phép `/` mặc định ghép các nhãn còn lại và tính tỷ lệ trên từng instance.

Đây là cách ưu tiên khi cần one-to-one: **đưa hai vế về đúng grain (cấp độ chi tiết) trước khi ghép**.

### 6.1. Kiểm tra bằng dữ liệu giả lập

Giả sử ta có các tốc độ đã tính xong:

| Instance | Các series lỗi theo HTTP code | Tổng lỗi/giây | Tổng request/giây | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| `a` | code=500: 3; code=503: 2 | 5 | 100 | 5% |
| `b` | code=500: 1; code=503: 0 | 1 | 50 | 2% |

Trong dữ liệu gốc, bên trái có hai series theo `code` cho một instance, nhưng sau `sum by (instance)` chỉ còn một giá trị lỗi/giây trên mỗi instance. Bên phải cũng có một tổng/giây trên mỗi instance; phép chia giờ là **một-với-một**.

**Đừng thay `sum by(...)` bằng `labeldrop` ở `metric_relabel_configs`:** xóa nhãn `code` trước ingest không cộng hai series lỗi; nó có thể làm mất tính duy nhất và mất dữ liệu. Tổng hợp trong PromQL hoặc recording rule là phép toán có ngữ nghĩa rõ ràng hơn.

### 6.2. Muốn tỷ lệ theo từng code thì sao?

Nếu muốn tỷ lệ lỗi **riêng cho từng code HTTP** (ví dụ 500 và 503 đều chia cho tổng request của instance), phía trái có **nhiều series trên một khóa instance**, phía phải có một. Đây là bài toán **many-to-one** có chủ đích:

```promql
sum by (cluster, namespace, service, instance, code) (
  rate(http_requests_total{
    job="checkout",code=~"5.."
  }[5m])
)
/
on(cluster, namespace, service, instance) group_left
sum by (cluster, namespace, service, instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

`group_left` cho phép nhiều phần tử ở **bên trái** khớp với **một phần tử bên phải**. Mỗi series `code` vẫn có ý nghĩa riêng. **Đây không còn là ghép một-với-một**, và phía phải **vẫn phải duy nhất theo khóa**.

Bài học chính: **không thêm `group_left` chỉ để làm mất thông báo lỗi**. Hãy giải thích được vì sao một phía cố ý có nhiều series trên một khóa, phía còn lại duy nhất, và tại sao kết quả đầu ra vẫn phân biệt được.

## 7. Các kiểu lỗi cardinality cần nhận biết

### 7.1. Trường hợp một phía có hai phần tử cùng khóa

```text
Trái:
  app_error_rate{job="checkout",instance="a",code="500"} 3
  app_error_rate{job="checkout",instance="a",code="503"} 2

Phải:
  app_request_rate{job="checkout",instance="a"} 100

Khóa với on(job, instance):
  Trái  (checkout,a): 2 phần tử
  Phải (checkout,a): 1 phần tử
```

Đây là **many-to-one**, không phải one-to-one. Với phép chia một-với-một, Prometheus sẽ không tự chọn `code="500"` hoặc `code="503"` để ghép; bạn phải tổng hợp phía trái hoặc chủ đích dùng `group_left` khi thật sự cần kết quả theo code.

### 7.2. Trường hợp hai phía cùng có khóa trùng

```text
Trái:
  app_error_rate{job="checkout",instance="a",code="500"} 3
  app_error_rate{job="checkout",instance="a",code="503"} 2

Phải:
  app_request_rate{job="checkout",instance="a",source="app"}     100
  app_request_rate{job="checkout",instance="a",source="gateway"} 110
```

Với `on(job,instance)`, **cả hai phía** có hai phần tử cho cùng khóa. Đây là **many-to-many**. Prometheus không cho phép ghép many-to-many tùy ý đối với phép chia số học: không biết cặp nào đại diện cho cùng một đại lượng, và có thể tạo ra nhiều kết quả với danh tính mơ hồ.

Thêm `group_left` không giải quyết nếu phía phải vẫn có hai phần tử cùng khóa; thêm `group_right` cũng không giải quyết nếu phía trái vẫn có hai phần tử cùng khóa. Cần làm rõ mục tiêu: chọn đúng `source`, tổng hợp theo tầng phù hợp, hoặc thiết kế lại metrics/nhãn.

### 7.3. Những lỗi thường thấy

Thông báo chính xác phụ thuộc phiên bản và hướng toán tử, nhưng có thể gặp dạng:

```text
found duplicate series for the match group {...} on the right hand-side
many-to-many matching not allowed: matching labels must be unique on one side
```

hoặc:

```text
multiple matches for labels: many-to-one matching must be explicit
multiple matches for labels: grouping labels must ensure unique matches
```

**Cách đọc đúng:** thông báo chỉ ra **khóa ghép không duy nhất** hoặc kết quả matching không xác định duy nhất; nó không mặc nhiên nói nguồn metric đang ghi lỗi duplicate vào TSDB. Hãy kiểm tra cardinality của từng vector tại **chính thời điểm evaluation** và cùng tập nhãn mà query đang dùng.

## 8. Kiểm tra khóa trùng trực tiếp bằng PromQL

Một kỹ thuật gọn nhất là dùng `count by (<matching labels>)` trên **từng vế trước khi ghép**. Ví dụ bạn muốn ghép trên `cluster,job,instance`:

**Bên trái:**

```promql
count by (cluster, job, instance) (
  app_error_requests_per_second{job="checkout"}
) > 1
```

**Bên phải:**

```promql
count by (cluster, job, instance) (
  app_all_requests_per_second{job="checkout"}
) > 1
```

Nếu truy vấn trả phần tử, đó là **khóa có hơn một series** trong vế đang kiểm tra. Giá trị hiển thị của phần tử là số series (vì `> 1` mặc định lọc chứ không chuyển sang true/false).

Ví dụ bên trái:

```text
app_error_requests_per_second{cluster="prod",job="checkout",instance="a",code="500"} 3
app_error_requests_per_second{cluster="prod",job="checkout",instance="a",code="503"} 2
```

Truy vấn `count by (cluster,job,instance)(...)` trả `2` cho khóa `(prod,checkout,a)`; phần `>1` giữ lại khóa vi phạm uniqueness.

### 8.1. Kiểm tra đúng **biểu thức trung gian**, không chỉ raw metric

Nếu hai vế thực sự là `sum by (...) (rate(...))`, hãy kiểm tra đúng kết quả của phần biểu thức đó:

```promql
count by (cluster, namespace, service, instance) (
  sum by (cluster, namespace, service, instance) (
    rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  )
)
```

Sau một phép `sum by(...)` về chính bộ nhãn đó, số đếm thường là 1 cho mỗi khóa có dữ liệu. Điều này phù hợp nếu mục tiêu là một-với-một. Tuy nhiên, **chỉ kiểm tra sau aggregation có thể che các series gốc vốn có nhiều nhãn**; cần đọc cả raw/vector trước aggregation nếu đang tìm hiểu vì sao có nhiều chiều series.

Nếu dùng `ignoring(code)`, hãy hiểu khóa là **tất cả các nhãn còn lại** chứ không chỉ những nhãn bạn nghĩ là “quan trọng”. Ví dụ nếu phía trái có thêm `route` và phía phải không có, `ignoring(code)` vẫn không đủ để ghép. Trước khi dùng `ignoring(...)`, hãy liệt kê đầy đủ nhãn của cả hai phía.

### 8.2. Kiểm tra tập nhãn và độ phủ

Chạy riêng hai vế:

```promql
app_error_requests_per_second{job="checkout"}
```

```promql
app_all_requests_per_second{job="checkout"}
```

Xem thực tế chúng có `cluster`, `namespace`, `service`, `instance`, `pod`, `code`, `source`, `route` hay không. Tiếp theo, chạy `count by (...) > 1` trên từng vế, chọn khóa, và **chỉ sau đó** mới ghép.

Nếu phép tính trả rỗng nhưng mỗi vế riêng lẻ đều có phần tử, có thể do **khóa không giao nhau**, không phải do khóa trùng. Để xem các khóa hiện có bên trái mà không có bên phải, có thể dùng phép tập hợp:

```promql
count by (cluster, job, instance) (
  app_error_requests_per_second{job="checkout"}
)
unless on(cluster, job, instance)
count by (cluster, job, instance) (
  app_all_requests_per_second{job="checkout"}
)
```

Đây là phép **kiểm tra tập khóa thiếu đối tác**; nó không tính tỷ lệ lỗi. `unless` thuộc toán tử tập hợp, có ngữ nghĩa cardinality khác phép toán số học một-với-một.

### 8.3. Khi chỉ có Prometheus HTTP API

Để xem dữ liệu ở cùng một mốc đánh giá:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count by (cluster,job,instance) (app_error_requests_per_second{job="checkout"}) > 1' \
  --data-urlencode 'time=2026-12-06T09:00:00Z'
```

Thời gian chỉ là ví dụ. Phải dùng cùng `time` cho việc đọc hai vế, vì các series có thể thay đổi theo scrape/discovery. Nếu một phía bị stale hoặc không còn mẫu tại thời điểm query, cardinality thực tế cũng có thể khác với mốc ngay trước đó.

## 9. Rủi ro khi chọn khóa quá hẹp trong hệ thống đa cluster

Một lỗi phổ biến là nghĩ `instance` hoặc `pod` đủ duy nhất trên toàn hạ tầng:

```text
app_error_rate{cluster="prod-a",namespace="shop",instance="10.0.0.5:8080"} 4
app_error_rate{cluster="prod-b",namespace="shop",instance="10.0.0.5:8080"} 3
```

Hai series hoàn toàn khác nhau trong TSDB, nhưng:

```promql
app_error_rate
/ on(instance)
app_request_rate
```

có thể **trùng khóa ở cả hai cluster**. Thậm chí nếu chưa báo lỗi do một phía chỉ có một phần tử, một phép ghép sai cluster có thể tạo ra tỷ lệ không có nghĩa.

Chọn khóa có ngữ nghĩa rõ hơn:

```promql
app_error_rate
/ on(cluster, namespace, instance)
app_request_rate
```

Đồng thời cần bảo đảm mỗi phía **thật sự duy nhất** theo bộ nhãn đó. Không nên coi tên `instance` hoặc `pod` luôn có ý nghĩa như nhau giữa các exporters. Với Kubernetes, một Pod còn có thể chứa nhiều container; khi metric theo container, thêm `container` vào khóa là cần thiết.

### 9.1. Khóa ghép quá rộng cũng có vấn đề

Ngược lại, nếu hai phía cùng đo một instance nhưng một phía có `region="east"` và phía kia không có nhãn `region`, mặc định có thể **không ghép được**, dù mỗi vế chỉ có một series trên instance. Cần xác định nhãn nào là metadata phụ, nhãn nào là identity, và dùng `on(...)` hoặc `ignoring(...)` phù hợp.

**Quá hẹp** → nhiều series cùng khóa; **quá rộng** → hai series cùng nguồn nhưng không khớp. Bài toán đúng là chọn **khóa vừa đủ để duy nhất và đồng nhất ý nghĩa** giữa hai vế.

## 10. One-to-one trong phép so sánh và tác dụng thực sự của `bool`

Ghép một-với-một không chỉ xảy ra với phép cộng, trừ, nhân và chia. Khi so sánh **hai instant vector**, Prometheus cũng phải tìm cặp phần tử có matching key hợp lệ.

Giả sử:

```text
app_request_rate{job="checkout",instance="a"} 110
app_request_rate{job="checkout",instance="b"} 40

app_rate_limit{job="checkout",instance="a"} 100
app_rate_limit{job="checkout",instance="b"} 50
app_rate_limit{job="checkout",instance="c"} 80
```

Biểu thức:

```promql
app_request_rate > app_rate_limit
```

so sánh phần tử theo từng `job,instance`. Với ví dụ này, `a` thỏa (110 > 100), `b` không thỏa (40 > 50), `c` không có đối tác bên trái. Kết quả **chỉ có phần tử `a`**, với giá trị gốc từ vế trái (110) vì phép so sánh mặc định là **bộ lọc**.

Muốn kết quả cờ 0 hoặc 1 cho **các cặp khớp**, dùng:

```promql
app_request_rate > bool app_rate_limit
```

Khi đó `a = 1` và `b = 0`. Nhưng `c` **vẫn không tạo kết quả**, vì không có đối tác ở vector trái. `bool` không có nhiệm vụ tạo target mất dữ liệu và **không** vô hiệu hóa yêu cầu uniqueness.

Nếu hai vế có thêm nhãn khác nhau:

```promql
app_request_rate
> bool on(cluster, job, instance)
app_rate_limit
```

thì `on(...)` chọn khóa còn `bool` quyết định cách biểu diễn **kết quả so sánh**, không phải thay thế cho matching.

**Phân biệt dấu hiệu:** khi toán tử trả vector rỗng, có ít nhất ba khả năng khác nhau: không có cặp khớp, có cặp nhưng tất cả bị bộ lọc so sánh loại, hoặc một phía hoàn toàn không có dữ liệu. Hãy chạy riêng từng vế và thêm `bool` trong trường hợp muốn phân biệt các cặp **có thể so sánh**.

## 11. Vì sao `and`, `or`, `unless` là ngoại lệ?

Ba toán tử **tập hợp** trong PromQL dùng sự hiện diện của phần tử thay vì tính phép số học trên hai giá trị:

- `A and B` giữ các phần tử của `A` có khóa khớp với sự hiện diện của ít nhất một phần tử ở `B`.
- `A unless B` giữ các phần tử ở `A` không có đối tác khớp ở `B`.
- `A or B` giữ phần tử ở `A` và thêm phần tử ở `B` nếu không có đối tác khớp với các phần tử `A`.

Chúng cho phép **khớp nhiều-với-nhiều theo sự hiện diện của khóa**, không thực hiện phép chia/nhân theo từng cặp và **không dùng `group_left` hay `group_right`**. Vì vậy một truy vấn dùng `and` vẫn chạy trong khi phép `/` trên cùng hai vector báo lỗi cardinality là điều có thể xảy ra.

Ví dụ muốn lọc những instance đang DOWN và có metric bảo trì bằng 0:

```promql
(up{job="checkout"} == 0)
and on(job, instance)
(maintenance_mode{job="checkout"} == 0)
```

`maintenance_mode` là **metric minh họa**, không phải metric mặc định. Query giữ các series `up` bị DOWN nếu có bản ghi bảo trì với giá trị 0 cùng khóa. Một series ở nhánh phải có giá trị 0 nhưng **không được lọc bằng phép so sánh** vẫn là phần tử hiện diện đối với toán tử `and`; đó là lý do cần dùng `maintenance_mode == 0` như ví dụ.

**Không dùng `and` để thay thế phép chia chỉ vì không muốn gặp lỗi uniqueness**. Nó không tính tỷ lệ, và chỉ trả về các giá trị từ một phía.

## 12. Dữ liệu thiếu và bài toán tỷ lệ lỗi bằng 0

Giả sử một instance thực sự có **0 request lỗi** trong 5 phút và **100 request tổng**. Có trường hợp exporter không phát series lỗi cho nhãn `code="500"` vì chưa từng thấy lỗi, khiến:

```promql
sum by (job, instance) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
```

không có phần tử cho instance đó. Phép chia mặc định:

```promql
sum by (job, instance) (
  rate(http_requests_total{job="checkout",code=~"5.."}[5m])
)
/
sum by (job, instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

cũng **không trả phần tử** cho instance không có series lỗi. **Không có cặp ghép** khác với một cặp có tử số bằng 0.

Nếu định nghĩa SLI cho phép **tử số thiếu được xem bằng 0 khi có mẫu số**, có thể sử dụng phép tập hợp `or` với vector số 0 tạo từ mẫu số:

```promql
(
  sum by (job, instance) (
    rate(http_requests_total{job="checkout",code=~"5.."}[5m])
  )
  or on(job, instance)
  (
    0 *
    sum by (job, instance) (
      rate(http_requests_total{job="checkout"}[5m])
    )
  )
)
/
sum by (job, instance) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Với instance có mẫu số 100 request/giây và không có tử, `0 * mẫu số` tạo một phần tử giá trị 0 **cùng nhãn job,instance** để bù thiếu. Nhưng:

1. Cần **biết chắc** series lỗi vắng mặt có nghĩa là “không có lỗi”, không phải lỗi instrumentation hoặc scrape bị mất một phần metric.
2. Mẫu số bằng 0 vẫn dẫn tới phép `0/0` không có ý nghĩa (NaN); cần có chính sách riêng với zero traffic.
3. Nếu mẫu số không có series thì biểu thức cũng **không thể tự sinh ra instance đó**. Phải giám sát độ phủ target độc lập.
4. Toán tử tập hợp `or` không sửa lỗi **trùng matching key**; cả hai vế vẫn phải được tổng hợp và thiết kế nhất quán.

Trong các phiên bản Prometheus mới có thể tồn tại các tính năng thử nghiệm để bù match thiếu; không nên viết tài liệu vận hành phụ thuộc tính năng chưa được bật trên server. Ví dụ trên sử dụng cú pháp PromQL phổ biến, nhưng chỉ áp dụng khi mô hình dữ liệu cho phép bù 0.

## 13. Nhãn kết quả và tính duy nhất **sau phép ghép**

Ngoài việc ghép đúng cặp, kết quả cũng phải có tập nhãn diễn giải được. Trong phép toán số học vector–vector, Prometheus **loại tên metric** khỏi kết quả vì giá trị mới là phép kết hợp hai metric. Tập nhãn đầu ra còn phụ thuộc vào mặc định, `on`/`ignoring` và các modifier khác.

Ví dụ các biểu thức:

```promql
app_error_requests_per_second / app_all_requests_per_second
```

```promql
app_error_requests_per_second
/ on(cluster, job, instance)
app_all_requests_per_second
```

không nên được coi là trả lại một metric có tên `app_error_requests_per_second` như cũ. Cần kiểm tra **nhãn thật của output** ở Prometheus Expression Browser khi dùng kết quả cho recording rule/alert; thiết kế `record: app:error_ratio:5m` với tập nhãn phù hợp sẽ dễ tái sử dụng hơn.

**Đừng coi `on()` là thao tác đổi tên hoặc ghi đè nhãn của các metric nguồn.** Nó xác định nhãn tham gia matching; khác với relabeling lúc scrape và khác với `sum by (...)` lúc aggregation.

### 13.1. Khóa duy nhất nhưng hai metric đo **hai đối tượng khác nhau** vẫn có thể sai

Giả sử hai bên đều chỉ có một series mang `job="checkout",instance="a"`, nên ghép one-to-one không báo lỗi. Nhưng tử là request lỗi của API checkout, còn mẫu là request của một **proxy đo traffic khác phạm vi** (có retry, health-check, hoặc gộp nhiều route). Phép chia vẫn trả số nhưng không còn là tỷ lệ lỗi nghiệp vụ mong muốn.

**Uniqueness là điều kiện kỹ thuật cần, không phải điều kiện đủ về ngữ nghĩa.** Phải xác minh hai metric đại diện cho cùng cửa sổ, cùng traffic population, đơn vị tương thích và cùng quan hệ giữa các nhãn.

## 14. Tác động hiệu năng, cardinality và thiết kế recording rules

Nếu mỗi service có 30 instance, 12 route, 5 status code và 4 method, số series đầu vào có thể tăng theo tích của các chiều nhãn. Một biểu thức phép chia với `on(service)` quá hẹp dễ gặp nhiều phần tử cùng khóa ở cả hai phía.

Chiến lược tốt:

- **Lọc đúng nguồn** với selector trước khi tổng hợp: loại traffic không liên quan, chọn job/service đúng và tránh regex quá rộng.
- **Áp dụng `rate()` trên counter gốc trước `sum()`**, để không làm mờ các reset per-instance.
- **Tổng hợp về grain thực sự cần:** per-instance, per-service, per-route; bỏ chiều nhãn bằng phép tính, không phá series gốc.
- **Dùng cùng bộ nhãn ở hai vế** trước một phép chia mặc định nếu có thể; điều này tránh `group_left` không cần thiết.
- **Kiểm tra uniqueness bằng `count by (...)`** trong phạm vi job/namespace phù hợp để tránh truy vấn audit quá lớn trên mọi metric.
- **Theo dõi số series và CPU truy vấn** khi thay đổi dashboard/rules; PromQL có thể trở nên đắt do quét range dài, nhiều nhãn và nhiều subquery.

Một recording rule cho tổng lỗi/giây theo service:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: checkout:http_errors:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{job="checkout",code=~"5.."}[5m])
          )

      - record: checkout:http_requests:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - record: checkout:http_error_ratio:5m
        expr: |
          checkout:http_errors:rate5m
          /
          checkout:http_requests:rate5m
```

Ở đây hai recording rules đầu **cùng nhóm theo cluster/namespace/service** nên rule cuối có phép ghép một-với-một khi cả hai phía có dữ liệu. Nếu thiếu series lỗi hoặc có zero traffic, cần xem lại chính sách no-data/zero-traffic trước khi dùng tỷ lệ làm alert. Vì các rule trong cùng group được đánh giá tuần tự, biểu thức tỷ lệ có thể đọc kết quả recording rules đứng trước; vẫn phải kiểm chứng thực tế sau khi reload.

**Lưu ý alerting:** nếu phép chia trả vector rỗng do không có cặp, alert có thể **không firing** thay vì báo lỗi. Đây là lý do cần bổ sung kiểm tra số replica, metric vắng mặt và độ phủ scrape.

## 15. Runbook: điều tra phép ghép rỗng hoặc lỗi duplicate

Khi một dashboard PromQL có hai vế vẫn có dữ liệu nhưng tỷ lệ biến mất, hoặc API trả lỗi matching, đừng sửa bằng cách thêm modifier ngẫu nhiên. Sử dụng quy trình:

```mermaid
flowchart TD
    A["Phép toán giữa hai instant vector"] --> B{"Cả hai vế có dữ liệu?"}
    B -->|Không| C["Xem selector, scrape, discovery, staleness, range"]
    B -->|Có| D["Chọn grain và khóa ghép mong muốn"]
    D --> E["count by (khóa) từng vế"]
    E --> F{"Có khóa xuất hiện > 1 trên một phía?"}
    F -->|Có| G{"Muốn nhiều series trên khóa?"}
    G -->|Không| H["Lọc/aggregate đúng grain ở cả hai vế"]
    G -->|Có| I["Thiết kế many-to-one, group_left/right<br/>và kiểm tra phía one duy nhất"]
    F -->|Không| J{"Hai phía có khóa chung?"}
    J -->|Không| K["Xem on/ignoring, giá trị nhãn,<br/>cluster/namespace/instance"]
    J -->|Có| L["Kiểm tra phép toán, mẫu số 0,<br/>bool/no-data và ý nghĩa dữ liệu"]
    H --> J
```

**Bảy bước thực hiện:**

1. **Tách tử và mẫu thành hai truy vấn độc lập.** Đừng tìm lỗi vector matching khi một vế không có dữ liệu do selector sai hoặc target rời discovery.
2. **Xác định cấp độ đầu ra cần dùng:** per-service, per-instance, per-code hay per-route. Viết ra khóa ghép mong muốn trước khi chọn `on()`.
3. **Liệt kê label set thực tế:** kiểm tra `cluster`, `namespace`, `pod`, `container`, `instance`, `code`, `source`; không suy đoán chỉ từ tên metric.
4. **Kiểm tra uniqueness từng vế** bằng `count by (...) (expr) > 1` tại cùng thời điểm đánh giá; xem có bên nào bị trùng khóa.
5. **Kiểm tra giao của hai tập khóa:** dùng `unless on(...)` để thấy khóa thiếu đối tác, phân biệt no match với cardinality error.
6. **Sửa theo ngữ nghĩa:** dùng `sum by(...)` nếu cần tổng, `on/ignoring` nếu chỉ khác metadata, hoặc `group_left/right` nếu thực sự muốn many-to-one và phía “one” duy nhất.
7. **Đối chiếu giá trị và đơn vị:** tính bằng tay một vài cặp, kiểm tra mẫu số không bằng 0, sample freshness, alert khi không có dữ liệu và tác động downstream trước khi lưu rule.

### 15.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Hai vế có series, phép chia rỗng | Không có cặp khớp vì khác nhãn | Đọc label sets, thử chọn `on(...)` phù hợp |
| Chỉ một số instance xuất hiện | Một bên thiếu series trên các khóa đó | Kiểm tra từng vế và tập khóa với `unless` |
| Lỗi duplicate trên phía phải | Hơn một phần tử phải cùng khóa | `count by (khóa) (R) > 1` |
| Báo many-to-one phải explicit | Một phía có nhiều phần tử cùng khóa | Quyết định tổng hợp trước hay `group_left/right` |
| Thêm `group_left` nhưng vẫn lỗi | Phía “one” vẫn có khóa trùng hoặc kết quả không duy nhất | Kiểm tra uniqueness cả hai vế và nhãn output |
| `on(instance)` báo trùng khi multi-cluster | Instance name/IP lặp giữa cluster | Bổ sung `cluster/namespace` nếu đúng identity |
| Truy vấn ra số nhưng sai nghiệp vụ | Hai bên đo khác traffic population hoặc khác đơn vị | Đối chiếu instrumentation, selector và cửa sổ |
| `> bool` không có dòng cho target bị mất | Không có đối tác ghép | `bool` không tạo phần tử cho khóa thiếu |
| Tỷ lệ `NaN` hoặc `+Inf` | Mẫu số bằng 0 | Xác định chính sách zero traffic |
| Alert không firing khi exporter mất | Phép toán trả vector rỗng thay vì false | Thêm no-data/coverage alert riêng |
| Matching đúng ở staging nhưng sai production | Nhãn/replica/cluster nhiều hơn làm trùng khóa | Kiểm tra uniqueness trên phạm vi production thật |

### 15.2. Kiểm tra cú pháp và triển khai rule

Khi viết recording/alerting rules ra file:

```bash
promtool check rules checkout.rules.yml
```

Lệnh này giúp phát hiện lỗi định dạng/cú pháp rule. **Nó không thay thế kiểm tra uniqueness trên dữ liệu đang chạy**: một query có thể hợp lệ về cú pháp nhưng chỉ báo matching error sau khi target mới được discovery hoặc thêm nhãn `code` trong production. Nên thử cùng expression tại Prometheus Query UI/API trên các tập dữ liệu đại diện, rồi mới reload Prometheus theo cơ chế triển khai.

## 16. Bài thực hành: tính khóa, phát hiện trùng, sửa đúng

### Bài 1 — Ghép mặc định với hai instance

Đầu vào:

```text
L = error_rate:
  {cluster="prod",instance="a"} 4
  {cluster="prod",instance="b"} 1

R = request_rate:
  {cluster="prod",instance="a"} 80
  {cluster="prod",instance="b"} 50
  {cluster="prod",instance="c"} 40
```

**Câu hỏi:** Với `error_rate / request_rate`, kết quả là gì? Instance `c` được gán 0 hay bị bỏ?

**Đáp án:** `a = 4/80 = 0,05` (5%); `b = 1/50 = 0,02` (2%). Instance `c` **không có phần tử kết quả** do thiếu vế trái; không tự động bằng 0.

### Bài 2 — Khác một nhãn metadata

```text
L: error_rate{job="api",instance="a",source="exporter"} 3
R: total_rate{job="api",instance="a",source="gateway"} 60
```

**Câu hỏi:** Ghép mặc định có kết quả không? Hãy viết hai cách khớp một-với-một.

**Đáp án:** Không có kết quả do `source` khác nhau. Có thể viết:

```promql
error_rate / ignoring(source) total_rate
```

hoặc:

```promql
error_rate / on(job, instance) total_rate
```

Khi mỗi phía chỉ có một series trên khóa `(job,instance)`, kết quả là **0,05**. Cần chắc chắn hai nguồn đo cùng traffic population trước khi diễn giải như tỷ lệ lỗi.

### Bài 3 — Trùng khóa bên trái

```text
L:
  errors{job="api",instance="a",code="500"} 3
  errors{job="api",instance="a",code="503"} 2
R:
  requests{job="api",instance="a"} 100
```

**Câu hỏi:** `errors / on(job,instance) requests` có phải ghép một-với-một không? Nếu mục tiêu là tỷ lệ lỗi chung, sửa thế nào?

**Đáp án:** Không. Bên trái có hai phần tử cùng khóa `(api,a)`. Tính tổng lỗi trước:

```promql
sum by (job, instance) (errors)
/
sum by (job, instance) (requests)
```

Kết quả là **(3+2)/100 = 0,05**. Nếu cố ý muốn hai tỷ lệ riêng theo code, đó là many-to-one và cần modifier phù hợp, không phải mục tiêu của câu hỏi one-to-one.

### Bài 4 — Hai phía đều trùng khóa

```text
L:
  errors{instance="a",code="500"} 3
  errors{instance="a",code="503"} 2
R:
  requests{instance="a",source="application"} 100
  requests{instance="a",source="proxy"} 110
```

**Câu hỏi:** `errors / on(instance) requests` gặp tình huống gì? Có nên thêm `group_left` để hết lỗi không?

**Đáp án:** **Many-to-many**: hai phần tử ở mỗi vế cùng khóa `instance="a"`. Không thể sửa chỉ bằng `group_left` vì phía phải vẫn không duy nhất. Phải xác định tổng request của nguồn nào phù hợp về nghiệp vụ, lọc một nguồn hoặc thiết kế aggregation theo cùng grain, sau đó xác minh uniqueness.

### Bài 5 — Phát hiện khóa trùng bằng PromQL

Cho:

```text
queue_size{cluster="prod",namespace="shop",pod="p1",queue="fast"} 4
queue_size{cluster="prod",namespace="shop",pod="p1",queue="slow"} 7
queue_size{cluster="prod",namespace="shop",pod="p2",queue="fast"} 2
```

**Câu hỏi:** Hãy tìm Pod có nhiều hơn một series trên khóa `(cluster,namespace,pod)`.

**Đáp án:**

```promql
count by (cluster, namespace, pod) (queue_size) > 1
```

Truy vấn trả `pod="p1"` với giá trị **2**. Nếu cần chia theo từng Pod bằng một metric sức chứa theo Pod, có thể `sum by(cluster,namespace,pod)(queue_size)` trước khi ghép; nếu cần tỷ lệ theo từng queue, phải thiết kế many-to-one có chủ đích.

### Bài 6 — Vẫn rỗng dù dùng `on`

```text
L:
  error_rate{cluster="prod-a",instance="a"} 4
R:
  request_rate{cluster="prod-b",instance="a"} 100
```

**Câu hỏi:** `L / on(cluster,instance) R` có kết quả không? Có nên sửa thành `on(instance)`?

**Đáp án:** Không có phần tử vì cluster khác nhau. Chỉ dùng `on(instance)` sẽ khiến 4/100 = 0,04 trông hợp lệ nhưng **ghép dữ liệu khác cluster**. Nếu không có một lý do nghiệp vụ rõ rằng đây chính là cùng nguồn, cần sửa selector, discovery, nhãn hoặc pipeline dữ liệu để hai phía đại diện đúng một thực thể.

### Bài 7 — Comparison `bool` và khóa thiếu

```text
L:
  load{instance="a"} 120
  load{instance="b"} 40
R:
  limit{instance="a"} 100
  limit{instance="b"} 50
  limit{instance="c"} 80
```

**Câu hỏi:** Truy vấn `load > bool limit` có bao nhiêu phần tử và giá trị gì?

**Đáp án:** **Hai phần tử**: `a = 1` (120 > 100), `b = 0` (40 không > 50). Instance `c` **không xuất hiện** vì không có đối tác ở L; `bool` không tạo cờ 0 cho instance chưa được ghép.

### Bài 8 — Tỷ lệ lỗi và series thiếu khi chưa từng có lỗi

Một instance `c` có tổng request/giây bằng 20 nhưng không có series `code=5xx`. Một dashboard chỉ dùng:

```promql
sum by (instance) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (instance) (rate(http_requests_total[5m]))
```

**Câu hỏi:** Vì sao `c` có thể không xuất hiện dù có request? Có phải Prometheus tính ra 0% rồi bỏ không?

**Đáp án:** Tử số **không có series** cho `c`, nên không có cặp; Prometheus không tự suy ra 0. Nếu nghiệp vụ định nghĩa “không có series lỗi và có tổng request” là 0% thì phải xử lý **thiếu tử số** có chủ đích, ví dụ bằng `or on(instance) (0 * denominator)` như phần 12, đồng thời bảo vệ khi mẫu số bằng 0 và giữ alert mất dữ liệu riêng.

## 17. Checklist kiểm chứng trước khi dùng trong production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Hai toán hạng có đúng là instant vector? | Hiểu rõ kiểu kết quả của selector, `rate` và aggregation |
| Đã xác định grain nghiệp vụ? | Per-instance, per-service hoặc per-code được nêu rõ |
| Đã chọn khóa ghép phù hợp? | Không ghép chéo cluster/namespace/instance/route |
| Khóa có duy nhất ở cả hai phía? | `count by (matching labels) (each side) > 1` không có trường hợp không mong muốn |
| Các tập khóa có phần giao? | Đã kiểm tra nhãn và các khóa thiếu đối tác |
| Có khác biệt metadata cần xử lý? | Sử dụng `on`/`ignoring` có giải thích, không xóa nhãn TSDB bừa |
| Có many-to-one thật sự? | `group_left/right` chỉ khi có nhu cầu và phía “one” duy nhất |
| Có dữ liệu thiếu hoặc mẫu số bằng 0? | Định nghĩa rõ 0, no-data, NaN và cảnh báo coverage |
| Có vector matching khác tập hợp? | Không dùng `and/or/unless` như phép chia hoặc phép cộng |
| Đã kiểm tra dữ liệu sau tính toán? | Giá trị, đơn vị, cửa sổ, nhãn và cardinality của kết quả đúng |
| Đã kiểm thử với production-like data? | Có nhiều cluster/replica/status code và trường hợp thiếu series |
| Đã có quy trình rollback? | Rules, dashboard và truy vấn cũ có thể khôi phục khi kết quả sai |

## 18. Ghi nhớ

**Ghép một-với-một là ghép các phần tử theo khóa nhãn có tính duy nhất, không phải ghép theo vị trí của chúng trong hai vector.** Mỗi khóa phải đại diện tối đa một phần tử trên từng phía. `on(...)` chọn những nhãn được xét, `ignoring(...)` loại những nhãn khỏi việc xét; **cả hai không tự tổng hợp dữ liệu và không sửa khóa trùng**.

Khi có lỗi, hãy tách hai vế, xác định grain, kiểm tra `count by (khóa) > 1`, so các nhãn thực tế, rồi dùng `sum by (...)` nếu mục tiêu là tổng hợp. Khi hai vế đều có dữ liệu nhưng không khớp, kiểm tra giá trị label và các chiều như `cluster`/`namespace`/`instance`. Đừng thêm `group_left` vô điều kiện: đó là một kiểu ghép khác, không phải một cách bỏ qua yêu cầu dữ liệu đúng.

Áp dụng các nguyên tắc này giúp các tỷ lệ lỗi, mức sử dụng tài nguyên, recording/alerting rules và dashboard Grafana phản ánh **đúng nguồn metrics**, đồng thời tránh lỗi truy vấn phát sinh khi tăng replica hoặc thay đổi relabeling.

### Tài liệu tham khảo chính thức

- [Prometheus — Querying operators: Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): định nghĩa one-to-one, `on`, `ignoring`, `group_left`/`group_right` và toán tử tập hợp.
- [Prometheus — Operators: Binary arithmetic và comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/): kết quả khi không có matching, ý nghĩa `bool` và nhãn của vector đầu ra.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector, selector, nhãn và thời điểm đánh giá.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()` và việc xử lý counter reset trước aggregation.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): thiết kế quy tắc tổng hợp theo nhãn và nhóm đánh giá.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): PromQL dùng làm điều kiện cảnh báo, khoảng `for` và tình huống no-data.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): danh tính của series theo tên metric và tập nhãn.
