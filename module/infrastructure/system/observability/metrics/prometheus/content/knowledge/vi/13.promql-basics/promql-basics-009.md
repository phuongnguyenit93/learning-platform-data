# Thứ tự ưu tiên toán tử, dấu ngoặc và cách đọc biểu thức dài

## 1. Vì sao thứ tự ưu tiên lại quan trọng trong PromQL?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, PromQL là lớp truy vấn dữ liệu chuỗi thời gian đã được Prometheus thu thập qua scrape, service discovery và relabeling rồi lưu vào TSDB. Một truy vấn có thể xuất hiện trong dashboard Grafana, recording rule, alerting rule hoặc khi điều tra lỗi cardinality và hiệu năng. **Viết được một biểu thức hợp lệ về cú pháp chưa bảo đảm nó tính đúng chỉ số nghiệp vụ.**

Ví dụ, cùng có ba thành phần số học nhưng hai cách viết sau mang nghĩa hoàn toàn khác nhau:

```promql
10 + 6 / 2
```

```promql
(10 + 6) / 2
```

Biểu thức thứ nhất bằng **13** vì phép chia được thực hiện trước phép cộng; biểu thức thứ hai bằng **8** vì dấu ngoặc buộc cộng trước. Với dữ liệu vận hành, nhầm dấu ngoặc có thể làm sai tỷ lệ lỗi HTTP, thời gian đáp ứng hoặc ngưỡng cảnh báo và vẫn trả về một biểu đồ trông hợp lý.

Bài thuộc chương **PromQL cơ bản** và tập trung vào ba kỹ năng:

1. **Nhận biết độ ưu tiên và tính kết hợp** (*associativity*) của toán tử PromQL.
2. **Đọc biểu thức nhiều tầng** gồm selector, range vector, hàm `rate()`, aggregation, toán tử số học/so sánh và phép tập hợp trên vector.
3. **Dùng dấu ngoặc và dữ liệu đối chứng** để chứng minh ý nghĩa của truy vấn, đặc biệt khi ghép nhiều instant vector có nhãn khác nhau.

Sau bài học, bạn có thể đọc và viết các truy vấn tỷ lệ lỗi, tốc độ request, p95 histogram; biết vì sao kết quả rỗng hoặc bất thường; và trình bày ý nghĩa truy vấn cho người khác kiểm tra trước khi áp dụng làm alert.

## 2. Hai loại dấu ngoặc — và kiểu dữ liệu — cần phân biệt

Trước khi nói về ưu tiên, hãy nhận diện các thành phần cơ bản:

| Cú pháp | Ví dụ | Chức năng |
| --- | --- | --- |
| `{...}` | `http_requests_total{job="api",code=~"5.."}` | Chọn series bằng **label matchers**; không phải dấu ngoặc nhóm phép tính |
| `[...]` | `http_requests_total[5m]` | Lấy **range vector** gồm các mẫu trong cửa sổ thời gian |
| `(...)` sau tên hàm | `rate(http_requests_total[5m])` | Chứa đối số hàm; tính xong đối số trước khi hàm sử dụng |
| `(...)` sau aggregation | `sum by (job) (rate(...))` | Xác định biểu thức đầu vào phép tổng hợp |
| `(...)` bao biểu thức | `(A + B) / C` | **Nhóm** biểu thức để thay đổi hoặc làm rõ thứ tự tính |
| `on(...)`, `ignoring(...)` | `A / on(job) B` | Chọn **nhãn khớp vector** của phép toán nhị phân; không phải toán tử tạo nhóm |
| `[range:step]` | `(sum(rate(...)))[30m:1m]` | **Subquery** với cửa sổ và độ phân giải riêng |

PromQL có nhiều kiểu kết quả:

- **Scalar:** một giá trị số tại thời điểm đánh giá, ví dụ `2` hoặc `5 / 2`.
- **Instant vector:** tập các series, mỗi series đóng góp một mẫu tại thời điểm đánh giá, ví dụ `up{job="api"}`.
- **Range vector:** tập các chuỗi mẫu trong khoảng thời gian, ví dụ `http_requests_total[5m]`; nhiều hàm như `rate()` cần loại dữ liệu này.
- **String:** có trong ngôn ngữ và các đối số hàm phù hợp; không thể dùng nó tùy tiện với phép toán số học.

Phần lớn truy vấn vận hành bắt đầu từ range vector (counter trong 5 phút), biến đổi sang instant vector bằng `rate()` hoặc `increase()`, rồi nhóm/tính toán bằng aggregation và toán tử nhị phân. Một **vector không phải scalar**: khi cộng, chia hay so sánh hai vector, PromQL còn phải **khớp nhãn các series**.

## 3. Bảng thứ tự ưu tiên toán tử nhị phân

Theo tài liệu Prometheus, các **toán tử nhị phân** có độ ưu tiên từ **cao xuống thấp** như sau:

| Thứ tự | Toán tử | Ý nghĩa / ví dụ |
| ---: | --- | --- |
| **1 — cao nhất** | `^` | Lũy thừa, `2 ^ 3` = 8 |
| **2** | `*`, `/`, `%`, `atan2` | Nhân, chia, chia dư, toán tử trigonometric `atan2` |
| **3** | `+`, `-` | Cộng và trừ |
| **4** | `==`, `!=`, `<=`, `<`, `>=`, `>` | So sánh (lọc theo mặc định; dùng `bool` khi cần 0/1) |
| **5** | `and`, `unless` | Phép tập hợp trên instant vector |
| **6 — thấp nhất** | `or` | Hợp các instant vector |

**Nhớ ba quy tắc:**

1. Toán tử **ở hàng ưu tiên cao hơn** được nhóm trước; chẳng hạn `a + b * c` tương đương `a + (b * c)`.
2. Các toán tử **cùng mức ưu tiên** thường **kết hợp từ trái sang phải**, ví dụ `20 / 5 * 2` = `(20 / 5) * 2` = **8**.
3. **Ngoại lệ: `^` kết hợp từ phải sang trái**, nên `2 ^ 3 ^ 2` = `2 ^ (3 ^ 2)` = **512** chứ không phải `(2 ^ 3) ^ 2` = 64.

Các quy tắc này nói về toán tử nhị phân. **Dấu ngoặc nhóm biểu thức có tác dụng rõ ràng trước phép toán bao ngoài**. Dấu `-` đơn ngôi (ví dụ `-5`) cũng tồn tại; đừng đánh đồng nó với phép trừ nhị phân `a - b`. Khi biểu thức có dấu âm và lũy thừa, dùng dấu ngoặc để người đọc không phải đoán ý định.

### 3.1. Ví dụ số học đối chiếu

| Biểu thức | Cách hiểu đúng | Giá trị |
| --- | --- | ---: |
| `2 + 3 * 4` | `2 + (3 * 4)` | 14 |
| `(2 + 3) * 4` | Cộng trước do ngoặc | 20 |
| `20 / 5 * 2` | `(20 / 5) * 2` | 8 |
| `20 / (5 * 2)` | Nhân mẫu số trước | 2 |
| `10 - 3 - 2` | `(10 - 3) - 2` | 5 |
| `10 - (3 - 2)` | Trừ trong ngoặc trước | 9 |
| `2 ^ 3 ^ 2` | `2 ^ (3 ^ 2)` | 512 |
| `(2 ^ 3) ^ 2` | Ngoặc trái trước | 64 |
| `5 + 6 / 2 > 7` | `(5 + (6 / 2)) > 7` | So sánh đúng |

**Lưu ý phép so sánh scalar:** trong PromQL, so sánh hai scalar cần `bool`, chẳng hạn `(5 + 6 / 2) > bool 7` trả về `1`. Dòng cuối trong bảng là **mô tả ý nghĩa toán học**, không phải ví dụ cú pháp PromQL scalar-scalar hoàn chỉnh để dán chạy nguyên dạng.

### 3.2. Đừng biến bảng ưu tiên thành công thức nhớ cho mọi trường hợp

Không phải mọi toán tử đều áp dụng được lên mọi kiểu:

- `and`, `or`, `unless` là **phép tập hợp cho instant vector**, không phải cách viết `&&`, `||` cho các số vô hướng như ngôn ngữ lập trình phổ biến.
- `^`, `*` hay `/` với native histogram có quy tắc riêng và có trường hợp không hợp lệ; các ví dụ số học trong bài chủ yếu dùng **float samples** và scalar.
- Bộ sửa đổi `on(...)`, `ignoring(...)`, `group_left`/`group_right` gắn với **một phép toán nhị phân**, không phải một tầng ưu tiên có thể thay thế dấu ngoặc.

## 4. Cách đọc biểu thức số học dài từ trong ra ngoài

Xét một truy vấn thường thấy trên dashboard:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
* 100
```

Đọc theo thứ tự:

1. `http_requests_total{job="checkout",code=~"5.."}[5m]`: tìm các series counter phản hồi HTTP 5xx trong 5 phút.
2. `rate(...[5m])`: ước lượng **số request lỗi mỗi giây** cho **từng series**, có xét counter reset quan sát được.
3. `sum(...)` ở tử số: cộng tốc độ lỗi từ các instance, method, route và chiều nhãn khác.
4. `sum(rate(http_requests_total{job="checkout"}[5m]))` ở mẫu số: cộng tốc độ **mọi request** cùng tập job.
5. Phép `/` trước cho **tỷ lệ lỗi** dạng 0–1; do `/` và `*` cùng ưu tiên, tính từ trái sang phải.
6. Nhân `100` cho phần trăm. Giá trị bằng 5 nghĩa là **5%**, không phải 0,05%.

Có thể viết rõ ràng hơn:

```promql
(
  sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
)
* 100
```

Ngoặc này không bắt buộc về mặt cú pháp, nhưng giúp code review nhanh chóng thấy **“tỷ lệ rồi mới đổi ra %”**.

### 4.1. Một cặp ngoặc làm thay đổi ý nghĩa nghiêm trọng

**Đúng:**

```promql
(
  sum(rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total[5m]))
) * 100
```

**Sai nếu mục tiêu là tỷ lệ phần trăm:**

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
(
  sum(rate(http_requests_total[5m]))
  * 100
)
```

Giả sử tốc độ lỗi là **5 request/giây**, tổng là **100 request/giây**:

| Cách tính | Kết quả | Diễn giải |
| --- | ---: | --- |
| `(5 / 100) * 100` | 5 | **5%** đúng |
| `5 / (100 * 100)` | 0,0005 | Không phải giá trị phần trăm mong muốn |

Dùng số liệu nhỏ, có thể kiểm tra bằng truy vấn scalar có thể chạy độc lập:

```promql
(5 / 100) * 100
```

```promql
5 / (100 * 100)
```

Tính toán ra số hợp lệ không chứng minh ý nghĩa nghiệp vụ hợp lệ.

### 4.2. Cảnh báo “trên 5%” viết thế nào?

Một biểu thức alert thường cần so tỷ lệ lỗi **0–1** với ngưỡng **0,05**:

```promql
(
  sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="checkout"}[5m]))
) > 0.05
```

Phép so sánh có ưu tiên **thấp hơn phép chia**, nên các ngoặc bên ngoài không bắt buộc, nhưng nên giữ để thể hiện rõ ngưỡng áp dụng **cho cả tỷ lệ**, không cho một vế riêng lẻ. Tỷ lệ chỉ có ý nghĩa khi hai vế có dữ liệu nhất quán và mẫu số phù hợp; mẫu số bằng 0 hoặc không có series không thể tự diễn giải là “0% lỗi”.

## 5. Khác biệt giữa `a + b / 2` và `(a + b) / 2`

Đây là lỗi dễ mắc khi làm dashboard tổng hợp:

```promql
avg_over_time(cpu_usage_ratio{instance="a"}[5m])
+
avg_over_time(cpu_usage_ratio{instance="b"}[5m])
/ 2
```

Đừng vội nghĩ đây là “trung bình của hai instance”! Theo mức ưu tiên, biểu thức được hiểu là:

```text
a + (b / 2)
```

chứ không phải `(a + b) / 2`. Hơn nữa, khi `a` và `b` là **hai instant vector mang nhãn instance khác nhau**, phép cộng vector-vector có thể **không có cặp series khớp nhãn** và trả vector rỗng. Để tính trung bình trên hai instance, truy vấn đúng và gọn hơn thường là:

```promql
avg(
  avg_over_time(cpu_usage_ratio{instance=~"a|b"}[5m])
)
```

Biểu thức `avg()` ở đây lấy trung bình **hai giá trị trung bình theo thời gian của hai series đang có**, không phải trung bình có trọng số theo số request hoặc tài nguyên của hai instance. Khi một instance không có mẫu, số lượng series tham gia `avg()` thay đổi. Nếu metric không tồn tại trong hệ thống, cần thay tên theo instrumentation thật.

### 5.1. Dữ liệu đối chứng cho toán tử và nhãn

Giả sử tại cùng một thời điểm:

```text
cpu_usage_ratio{instance="a"} 0.20
cpu_usage_ratio{instance="b"} 0.80
```

Trung bình giữa hai instance là `(0,20 + 0,80) / 2 = 0,50`. Còn `0,20 + 0,80 / 2 = 0,60`, sai vì dấu ngoặc. Phép cộng vector như:

```promql
cpu_usage_ratio{instance="a"} + cpu_usage_ratio{instance="b"}
```

không mặc nhiên cộng giá trị 0,20 và 0,80: **hai label set khác nhau** nên không khớp theo quy tắc mặc định. Đây là khác biệt giữa làm toán với hai scalar và làm toán với hai instant vector.

## 6. Phép so sánh: mặc định là **lọc**, không trả 0/1

Đối với instant vector có mẫu float, toán tử so sánh mặc định giữ các series thỏa điều kiện và bỏ các series không thỏa. `bool` thay đổi hành vi thành 0/1 cho những cặp mẫu có thể so sánh.

Giả sử:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="api",instance="c"} 1
```

**Lọc các target đang lỗi:**

```promql
up{job="api"} == 0
```

Kết quả chỉ gồm series `instance="b"` với **giá trị gốc 0**. Nếu muốn tạo vector cờ 0/1:

```promql
up{job="api"} == bool 0
```

Khi đó `a` và `c` có giá trị 0, còn `b` có giá trị 1. Tuy nhiên, **không có series từ đầu không được biến thành giá trị 0**; `bool` không tự tạo target chưa được service discovery nhận diện.

**Chú ý:** với scalar-scalar, PromQL yêu cầu `bool`:

```promql
5 > bool 3
```

trả scalar `1`. Ngược lại, `5 > 3` không phải phép so sánh scalar hợp lệ theo cú pháp của PromQL.

### 6.1. So sánh và số học không phải cùng loại

Xét truy vấn:

```promql
rate(http_requests_total{job="api"}[5m]) * 60 > 100
```

Nó được nhóm theo nghĩa:

```text
(rate(...) * 60) > 100
```

Đây là phép lọc series có tốc độ **trên 100 request/phút**. Còn:

```promql
rate(http_requests_total{job="api"}[5m]) * (60 > bool 100)
```

thì phần trong ngoặc tạo **scalar 0**, sau đó nhân toàn vector với 0; nó không còn là bộ lọc lưu lượng. Dấu ngoặc có thể thay đổi **kiểu kết quả** của một phần truy vấn, không chỉ thứ tự số học.

## 7. `and`, `unless`, `or`: toán tử tập hợp trên vector

Ba toán tử này **không thay thế** các phép `AND`, `OR` boolean tính trên các con số như trong SQL hoặc JavaScript. Chúng thực hiện các phép tập hợp theo việc **có/không có phần tử với bộ nhãn khớp nhau**:

- `A and B`: giữ series của `A` nếu có series tương ứng ở `B`.
- `A unless B`: giữ series của `A` nếu **không có** series tương ứng ở `B`.
- `A or B`: giữ các series của `A` và thêm các series của `B` chưa có phần tử khớp ở `A`.

**Giá trị gốc** của phần tử bên trái được giữ trong `and` và `unless`; `or` không tự cộng hai giá trị có nhãn giống nhau. Khi cần kiểm soát các nhãn tham gia ghép, có thể dùng `on(...)` hoặc `ignoring(...)`.

### 7.1. Ưu tiên giữa tập hợp và so sánh

Theo bảng ưu tiên, **so sánh đứng trước `and`/`unless`**, và **`and`/`unless` đứng trước `or`**.

Ví dụ:

```promql
up{job="api"} == 0 and on(instance) maintenance_mode == 0
or on(instance) custom_alert_condition
```

Biểu thức được nhóm thành:

```promql
(
  (up{job="api"} == 0)
  and on(instance)
  (maintenance_mode == 0)
)
or on(instance)
custom_alert_condition
```

Ở đây `maintenance_mode == 0` **lọc** các series có giá trị 0. Phép `and` tiếp theo kiểm tra sự hiện diện nhãn `instance` và chỉ giữ những series DOWN thuộc các instance có maintenance_mode bằng 0. Cuối cùng `or` thêm những phần tử `custom_alert_condition` chưa được phía trái bao phủ.

**Cẩn thận cách hiểu:** `maintenance_mode` và `custom_alert_condition` là tên metric minh họa, không phải metric mặc định của Prometheus. Nếu phần tử ở nhánh phải mang giá trị 0 nhưng **vẫn hiện diện**, toán tử tập hợp vẫn có thể xem nó là một phần tử tham gia. Nếu cần chỉ chọn trạng thái đúng, hãy dùng so sánh lọc thích hợp, ví dụ `custom_alert_condition == 1`.

### 7.2. Đổi ngoặc là đổi tập kết quả

Giả sử `A`, `B`, `C` đều là instant vector, xét:

```promql
A or B and C
```

Nó tương đương:

```promql
A or (B and C)
```

**Không** tương đương:

```promql
(A or B) and C
```

Nếu phần tử chỉ xuất hiện ở `A` nhưng không xuất hiện trong `C`, truy vấn thứ nhất vẫn giữ nó (vì `A` đứng ở một nhánh của `or`); truy vấn thứ hai loại nó vì kết quả của `A or B` còn phải khớp với `C`. Khi xây alert kết hợp điều kiện, nên đặt ngoặc cho các nhánh rõ ràng thay vì dựa vào trí nhớ về ưu tiên.

### 7.3. Cấp độ của `and` và `unless` là như nhau

Các toán tử cùng mức thường kết hợp trái → phải:

```promql
A and B unless C
```

được nhóm thành:

```promql
(A and B) unless C
```

Nếu chủ định loại `C` khỏi `B` trước khi giao với `A`, phải viết:

```promql
A and (B unless C)
```

## 8. Quy tắc khớp nhãn khi toán hạng là instant vector

Một lỗi thường bị nhầm với “thứ tự toán tử sai” thực chất là **vector matching**. Ví dụ:

```text
http_requests_total{job="api",instance="a",code="200"} ...
http_requests_total{job="api",instance="a",code="500"} ...
```

Sau khi tính `rate()`, hai vector ở hai vế có thể có nhãn khác nhau. Phép `+` hoặc `/` trên vector cần tìm phần tử khớp. Nếu không khớp, kết quả không được tạo cho cặp đó. Dấu ngoặc chỉ thay thứ tự nhóm phép tính, **không tự gỡ sai khác giữa các bộ nhãn**.

### 8.1. Tổng hợp trước khi chia

Nếu mục tiêu là tỷ lệ lỗi toàn dịch vụ:

```promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Hai vế đều trở thành instant vector theo `service`, nên có thể ghép từng dịch vụ nếu nhãn đầu vào nhất quán. Việc không có series lỗi cho một dịch vụ có thể khiến phần tử bên tử **vắng mặt**; phép chia không tự sinh 0. Nếu metric có `service` không đồng nhất giữa các instance, cần sửa instrumentation/relabeling trước.

Nếu chỉ có một dịch vụ và cần scalar tổng:

```promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

Hai vế thường là instant vector gồm một phần tử sau `sum` (không còn label), **không phải scalar literal**; phép chia cho hai phần tử khớp nhãn tạo ra tỷ lệ.

### 8.2. `on(...)` và `ignoring(...)` gắn với phép toán bên cạnh

Giả sử một vế có nhãn `service` và `code`, vế kia chỉ có `service`. Một phép chia có thể dùng `ignoring(code)` hoặc `on(service)` để giới hạn nhãn dùng ghép:

```promql
sum by (service, code) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on(service) group_left
sum by (service) (
  rate(http_requests_total[5m])
)
```

Đây là phép ghép **nhiều-to-một**: nhiều series bên trái (phân biệt `code`) được chia cho một mẫu số tổng theo `service` ở bên phải. `group_left` cho phép giữ các series bên trái ở phía nhiều. Nếu không cần tách theo `code`, cách đơn giản và ít lỗi hơn là tổng hợp theo `service` ở cả tử và mẫu rồi chia.

**Không xem `group_left` như dấu ngoặc hay một phép tính tổng hợp.** Nó chỉ điều chỉnh quy tắc ghép hai vector; lỗi “many-to-many matching not allowed” thường cần xem lại nhãn và cardinality chứ không giải quyết bằng cách thêm ngoặc tùy tiện.

### 8.3. `rate()` trước `sum()` khi làm việc với counter

Đây là câu quan trọng:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

Nó tính tốc độ từng series counter rồi mới cộng; như vậy `rate()` có thể nhận diện reset của từng tiến trình.

Không nhầm với một ý tưởng như “cộng các counter raw của nhiều instance trước rồi mới tính rate”:

```text
rate(sum by (job) (http_requests_total)[5m])   // KHÔNG phải dạng cú pháp đúng
```

Ngoài việc không phải dạng range-selector hợp lệ sau aggregation, cách tổng hợp counter raw rồi mới rate còn có nguy cơ che giấu reset từng instance. Có subquery hợp lệ với cú pháp `(...)[5m:1m]`, nhưng **cú pháp hợp lệ không biến thứ tự tính sai về mặt ngữ nghĩa thành đúng**.

## 9. Cách đọc và trình bày một biểu thức rất dài

Khi một biểu thức dài vài dòng, hãy đọc theo **cây cấu trúc**, không đọc từng ký tự từ trái qua phải. Ví dụ yêu cầu một cảnh báo tỷ lệ HTTP 5xx của dịch vụ vượt 5% **và** tốc độ request ít nhất 10 request/giây:

```promql
(
  (
    sum by (service) (
      rate(http_requests_total{service="checkout",code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) > 0.05
)
and on(service)
(
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  ) >= 10
)
```

Từng lớp:

1. **Selector:** `http_requests_total{service="checkout",code=~"5.."}` chọn lỗi HTTP 5xx; selector còn lại chọn tổng lưu lượng.
2. **Range:** `[5m]` biến các series thành range vector trong 5 phút.
3. **Function:** `rate()` lấy tốc độ counter theo từng series.
4. **Aggregation:** `sum by (service)` tính tốc độ lỗi và tổng traffic theo dịch vụ.
5. **Arithmetic:** `/` tạo tỷ lệ lỗi (0–1).
6. **Comparison:** `> 0.05` lọc ra dịch vụ có tỷ lệ lỗi vượt 5%, và `>= 10` lọc ra dịch vụ có ít nhất 10 request/giây.
7. **Set intersection:** `and on(service)` chỉ giữ dịch vụ có mặt ở **cả hai nhánh kết quả**.

```mermaid
flowchart TD
    A[HTTP 5xx counter / 5m] --> R1[rate per series]
    B[All HTTP counter / 5m] --> R2[rate per series]
    R1 --> S1[sum by service]
    R2 --> S2[sum by service]
    S1 --> DIV[error_rate = errors / total]
    S2 --> T[total >= 10]
    DIV --> C[error_rate > 0.05]
    C --> AND[and on service]
    T --> AND
    AND --> OUT[Services satisfying both conditions]
```

### 9.1. Cấu hình rule và hành vi theo thời gian

Một rule ví dụ (đoạn YAML đặt trong file rule tương ứng):

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutElevatedErrorRate
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{service="checkout",code=~"5.."}[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) > 0.05
          )
          and on(service)
          (
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            ) >= 10
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout có tỷ lệ lỗi HTTP 5xx cao"
```

`for: 10m` là thời gian điều kiện phải tiếp tục thỏa theo quy tắc alerting để chuyển sang trạng thái firing; nó không thay thế range `[5m]` trong PromQL. Chu kỳ đánh giá rule lấy theo `evaluation_interval`/rule group, cũng không phải chu kỳ scrape của các target.

**Giới hạn:** Ví dụ giả định metric có `service`/`code` và việc chọn traffic đã đủ cho SLI. Khi không có request, không có series lỗi hoặc thiếu scrape, biểu thức có thể rỗng/không xác định. Muốn phát hiện **mất dữ liệu hoặc mất target**, cần alert riêng về scrape/discovery và thiết kế ngữ nghĩa “no data”; không tự động coi vắng mặt bằng 0.

### 9.2. Quy tắc trình bày dễ review

- Mỗi lớp `sum by(...)`, `rate(...)`, `histogram_quantile(...)` nên có vùng thụt dòng rõ ràng.
- Đặt **tử số và mẫu số trong các khối riêng**; thêm ngoặc quanh cả phân số nếu phía sau còn phép toán khác.
- Đặt ngoặc quanh **hai nhánh điều kiện** khi sử dụng `and`/`unless`/`or`.
- Viết đơn vị và ngưỡng gần biểu thức hoặc trong chú thích: tỷ lệ 0,05 tương đương 5%; 10 request/giây khác 10 request/phút.
- Khi dùng `on(...)`/`group_left`, giải thích ngắn **nhãn nào tham gia ghép** và tại sao cardinality hai vế phù hợp.

## 10. Ví dụ p95 histogram: nhiều tầng ngoặc nhưng không tùy ý đổi thứ tự

Với **classic histogram**, một biểu thức p95 độ trễ HTTP theo service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đọc từ trong ra ngoài:

1. `http_request_duration_seconds_bucket[5m]` là range vector các counter bucket.
2. `rate(...[5m])` tạo tốc độ tăng của mỗi bucket theo từng instance/nhãn khác.
3. `sum by (service, le)` cộng bucket sau khi tính rate, giữ **service và ranh giới `le`**.
4. `histogram_quantile(0.95, ...)` nội suy ước lượng phân vị 95% từ cấu trúc bucket đã được tổng hợp.

**Nhầm lẫn thường gặp:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Truy vấn này loại nhãn `le` cần cho classic histogram và không còn đủ cấu trúc để tính đúng quantile. Đây **không phải** lỗi độ ưu tiên số học, mà là lỗi chọn nhãn ở aggregation. Dấu ngoặc đặt đẹp không thể bù một nhãn quan trọng đã mất.

Một khác biệt khác: native histogram có biểu diễn và cú pháp aggregation riêng, không phải lúc nào cũng tồn tại series `_bucket`. Xác minh kiểu metric đã ingest trước khi copy truy vấn giữa hai môi trường.

## 11. Ngoặc trong range selector, subquery, `offset` và `@`

Các ký hiệu thời gian cũng thường xuất hiện trong truy vấn dài nhưng không phải dấu ngoặc nhóm phép toán thông thường.

**Range selector:**

```promql
rate(http_requests_total{job="api"}[5m])
```

`[5m]` gắn với **vector selector** `http_requests_total{job="api"}`, không gắn với toàn bộ kết quả `rate()`. Dấu ngoặc của `rate(...)` bao một đối số range vector; kết quả thường là instant vector.

**Subquery:** đánh giá một biểu thức instant vector nhiều lần trong một khoảng:

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[30m:1m]
)
```

Biểu thức giữa ngoặc được đánh giá lại theo bước `1m` trong cửa sổ `30m`; `max_over_time` lấy giá trị lớn nhất của kết quả trung gian. Đây là một cơ chế khác với lấy range selector trực tiếp trên metric gốc.

**Offset** dùng để nhìn lùi thời điểm lấy dữ liệu:

```promql
rate(http_requests_total{job="api"}[5m] offset 1h)
```

Truy vấn trên dùng **range 5 phút cách thời điểm đánh giá 1 giờ**, không phải `rate(...)` được nhân/chia sau đó. Một ví dụ so sánh traffic hiện tại và 1 giờ trước:

```promql
sum(rate(http_requests_total{job="api"}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m] offset 1h))
```

**Bộ sửa đổi `@`** có thể ấn định thời điểm đánh giá của selector/subquery trong những phiên bản hỗ trợ tương ứng. Nó không phải phép nhân hay dấu ngoặc nhóm. Khi dùng `@ start()`/`@ end()` trong range query, phải xem kỹ ngữ nghĩa thời gian và bước truy vấn; nếu chỉ học ưu tiên toán tử cơ bản, nên tách phần thời gian thành bước kiểm tra riêng.

Một số phiên bản Prometheus hiện đại hỗ trợ **biểu thức thời lượng**, ví dụ `[5m * 2]` hoặc `offset (1h / 2)`. Đây vẫn là phép toán trên **duration**, có quy tắc cú pháp và hỗ trợ theo phiên bản. Nếu đang dùng bản cũ, thay bằng duration literal như `[10m]` hoặc `offset 30m` để bảo đảm khả năng tương thích.

## 12. Khi nào kết quả rỗng không liên quan đến dấu ngoặc?

Một biểu thức PromQL được parser chấp nhận nhưng kết quả rỗng có thể do:

| Triệu chứng | Nguyên nhân thường gặp | Cách phân biệt |
| --- | --- | --- |
| `sum(rate(...))` rỗng | Selector không có series; counter mới chưa đủ mẫu | Truy vấn metric raw, xem Targets và cửa sổ thời gian |
| `A / B` rỗng | Hai instant vector không có phần tử khớp nhãn | Truy vấn riêng `A` và `B`, so label sets; kiểm tra `on/ignoring` |
| `A > threshold` rỗng | Mọi giá trị đều không đạt điều kiện | Bỏ phép so sánh để xem số thực |
| `A and B` rỗng | Không có nhãn trùng hoặc nhánh `B` đã lọc hết | Kiểm tra từng nhánh và nhãn ghép |
| Tỷ lệ ra `NaN`/`+Inf` | Chia cho 0 hoặc các trường hợp giá trị đặc biệt | Kiểm tra mẫu số, định nghĩa “không có traffic” |
| Query quá chậm | Cardinality quá lớn, range dài hoặc subquery nhiều bước | Xem số series, thời lượng, phạm vi selector, tối ưu recording rules |
| p95 không có hoặc sai | Bỏ `le`, thiếu bucket, sai histogram type | Xem series bucket thật và group labels |
| Alert không firing dù expression đúng ở một thời điểm | `for`, chu kỳ đánh giá, dữ liệu đứt quãng | Xem trạng thái alert và lịch sử expression/rule evaluation |

Một lỗi phổ biến khác: dùng `sum(rate(...))` và cho rằng mọi instance trong dịch vụ đều đang hoạt động. Một instance biến mất khỏi discovery có thể không còn series `up`, trong khi các instance còn lại vẫn trả kết quả. Cần theo dõi số target mong muốn và tình trạng discovery riêng.

## 13. Phương pháp 6 bước để đọc và debug truy vấn phức tạp

1. **Đánh dấu điểm chia nhánh ngoài cùng.** Tìm phép `or` hoặc `and` ở cấp ngoài, hoặc phép `/` giữa tử và mẫu. Dùng dấu ngoặc và thụt dòng để biết nhánh nào bao nhánh nào.
2. **Xác định từng selector và cửa sổ.** Tên metric, `job`, `service`, regex label, `[5m]`, `offset` hoặc subquery có phù hợp dữ liệu thực không?
3. **Kiểm tra kiểu dữ liệu.** Hàm nào nhận range vector, hàm nào trả instant vector? Có vô tình so sánh hai scalar không có `bool`?
4. **Tính các lớp bên trong trước.** Chạy riêng `rate(...)`, `sum by(...)`, sau đó tử số/mẫu số; so với số liệu đối chứng đơn giản.
5. **Kiểm tra vector matching.** Hai vector có cùng nhãn để ghép không? `on(...)` hay `group_left` có thật sự cần thiết? Không thêm modifier chỉ để “hết lỗi” nếu chưa hiểu nguồn cardinality.
6. **Xác minh ngữ nghĩa đầu ra.** Kết quả là request/giây, tỷ lệ 0–1, %, giây hay byte? Có đánh giá được khi dữ liệu thiếu, counter reset hoặc không có traffic không?

Khi biểu thức đã đúng, mới cân nhắc chuyển vào recording rule hoặc alert. Recording rule có thể giảm chi phí tính truy vấn lặp lại nhưng không sửa được lỗi sai phép toán hay nhãn đã bị mất ở bước ingest.

## 14. Bài thực hành tự kiểm tra

### 14.1. Bài A — giải biểu thức scalar

Không sử dụng máy tính trước, hãy xác định kết quả và cách đặt ngoặc ngầm:

1. `3 + 4 * 2 ^ 3`.
2. `(3 + 4) * 2 ^ 3`.
3. `18 / 3 * 2`.
4. `18 / (3 * 2)`.
5. `2 ^ 3 ^ 2`.
6. `(2 ^ 3) ^ 2`.

**Đáp án:**

| Câu | Cách nhóm | Kết quả |
| ---: | --- | ---: |
| 1 | `3 + (4 * (2 ^ 3))` | **35** |
| 2 | `(3 + 4) * (2 ^ 3)` | **56** |
| 3 | `(18 / 3) * 2` | **12** |
| 4 | `18 / (3 * 2)` | **3** |
| 5 | `2 ^ (3 ^ 2)` | **512** |
| 6 | `(2 ^ 3) ^ 2` | **64** |

### 14.2. Bài B — sửa công thức tỷ lệ

Cho biểu thức:

```promql
sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="payments"}[5m])) * 100
```

1. Phần `* 100` áp dụng cho tỷ lệ hay cho mẫu số?
2. Hãy thêm dấu ngoặc để không còn hiểu nhầm.
3. Viết lại biểu thức làm alert khi tỷ lệ lỗi vượt 2,5%, không nhân 100.

**Đáp án:** phép chia và nhân cùng ưu tiên, kết hợp từ trái sang phải, nên `* 100` áp dụng **sau phép chia**. Viết:

```promql
(
  sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="payments"}[5m]))
) * 100
```

Alert tỷ lệ > 2,5%:

```promql
(
  sum(rate(http_requests_total{job="payments",code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{job="payments"}[5m]))
) > 0.025
```

### 14.3. Bài C — xác định ưu tiên `and`/`or`

Giả sử `A`, `B` và `C` là ba instant vector có các nhãn được thiết kế để khớp nhau:

```promql
A or B and C
```

1. Đâu là phép tính ngầm?
2. Làm sao viết khi bạn muốn chỉ giữ kết quả của `A or B` mà cũng có phần tử tương ứng trong `C`?

**Đáp án:** `A or (B and C)`. Muốn cả hai nhánh chịu bộ lọc `C`, viết `(A or B) and C`.

### 14.4. Bài D — sửa lỗi vector không khớp nhãn

Bạn có:

```text
api_errors_per_second{service="checkout",code="500"} 4
api_errors_per_second{service="checkout",code="503"} 1
api_requests_per_second{service="checkout"} 100
```

Viết biểu thức tính tổng tỷ lệ lỗi của `checkout` và tỷ lệ theo từng `code`.

**Đáp án tỷ lệ chung:**

```promql
sum by (service) (api_errors_per_second{service="checkout"})
/
sum by (service) (api_requests_per_second{service="checkout"})
```

Kết quả: `(4 + 1) / 100 = 0,05`, tương đương **5%**.

**Đáp án tỷ lệ theo code (nhiều-to-một):**

```promql
api_errors_per_second{service="checkout"}
/
on(service) group_left
api_requests_per_second{service="checkout"}
```

Kết quả: mã `500` là **0,04** (4%), mã `503` là **0,01** (1%). Trong thực tế, các nhãn khác và tính duy nhất ở mỗi phía phải được xác minh trước khi sử dụng phép ghép.

### 14.5. Bài E — viết một truy vấn đọc được

Từ yêu cầu “cảnh báo khi tốc độ lỗi vượt 20 request/giây **hoặc** tỷ lệ lỗi vượt 10% với tối thiểu 100 request/giây”, hãy xây hai nhánh có ngoặc rõ ràng.

Một đáp án minh họa:

```promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout",code=~"5.."}[5m])
  ) > 20
)
or on(service)
(
  (
    (
      sum by (service) (
        rate(http_requests_total{service="checkout",code=~"5.."}[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    ) > 0.10
  )
  and on(service)
  (
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    ) >= 100
  )
)
```

Nhánh trái dùng ngưỡng **20 lỗi/giây**. Nhánh phải yêu cầu đồng thời tỷ lệ **> 10%** và tổng traffic **≥ 100 request/giây**. Dùng `or` ở cấp ngoài vì chỉ cần **một trong hai** điều kiện. Nếu thay `or` bằng `and`, ý nghĩa alert trở thành điều kiện chặt hơn hẳn; nếu bỏ ngoặc, quy tắc ưu tiên có thể làm bộ lọc lưu lượng chỉ áp dụng lên một nhánh ngoài ý muốn.

## 15. Kết luận và checklist

Trước khi đưa một truy vấn PromQL dài vào dashboard hoặc alerting rule, hãy tự hỏi:

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Toán tử nào được tính trước? | `^` → `* / % atan2` → `+ -` → so sánh → `and/unless` → `or` |
| Các toán tử ngang ưu tiên kết hợp thế nào? | Trái sang phải; **ngoại trừ `^` từ phải sang trái** |
| Dấu ngoặc có thể hiện được ý định? | Tử số/mẫu số, các nhánh điều kiện, phần đổi đơn vị và bộ lọc |
| Kết quả trung gian là kiểu gì? | Scalar, instant vector hay range vector; hàm cần đầu vào nào |
| Vector có ghép nhãn đúng không? | Khớp `service/instance/code`; hiểu `on/ignoring/group_left` |
| Đã xử lý counter đúng chưa? | `rate` trước `sum`, không làm mờ reset từng instance |
| So sánh có ý nghĩa đúng không? | Mặc định lọc; `bool` tạo cờ 0/1 với phần tử khớp |
| Tỷ lệ và đơn vị có chính xác? | 0,05 so với 5%; request/giây so với request/phút |
| Khi thiếu dữ liệu sẽ ra sao? | Vector rỗng, no-data, zero traffic, counter reset và target biến mất được xem xét |

**Thứ tự ưu tiên quyết định cách PromQL nhóm các phép toán; kiểu dữ liệu và vector matching quyết định phép toán ấy có kết quả trên series nào.** Vì vậy, đọc biểu thức dài phải đi từ selector → range → hàm → aggregation → số học → so sánh → phép tập hợp, đồng thời kiểm tra nhãn và đơn vị ở mỗi bước. Dấu ngoặc nên được dùng để truyền đạt rõ yêu cầu nghiệp vụ, kể cả khi parser không bắt buộc.

### Tài liệu tham khảo

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): độ ưu tiên, tính kết hợp, so sánh `bool`, các toán tử tập hợp và vector matching.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, subquery, `offset`, `@`, biểu thức thời lượng và cú pháp cơ bản.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `histogram_quantile()` và các hàm xử lý chuỗi thời gian.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tách biểu thức phức tạp thành series được đánh giá định kỳ.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): áp dụng biểu thức PromQL vào cảnh báo và thuộc tính `for`.
