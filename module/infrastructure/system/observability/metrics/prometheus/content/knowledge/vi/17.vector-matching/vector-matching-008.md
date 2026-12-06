# Chuỗi không có bên ghép, mẫu số bằng không và kết quả bị mất

Một dashboard Grafana có thể hiển thị **HTTP 5xx ratio = 4%** cho service checkout nhưng không hiển thị gì cho catalog, dù catalog vẫn xử lý hàng trăm request mỗi giây. Hoặc bảng tỷ lệ lỗi có các giá trị `NaN` và `+Inf`, trong khi không hề có cảnh báo “dịch vụ mất dữ liệu”. Một nguyên nhân rất phổ biến là nhầm lẫn giữa ba tình huống khác nhau trong PromQL: **một phía không có time series để ghép**, **hai phía có series nhưng mẫu số bằng 0**, và **nhãn hai phía không tương thích nên không tìm được cặp**.

Trong chương **Ghép vector** của module `OBSERVABILITY_METRICS_PROMETHEUS`, bài này giải thích cách Prometheus ghép các phần tử của **instant vectors**, vì sao kết quả biến mất, lúc nào cần dùng `on`/`ignoring`/`group_left`, và khi nào có thể tạo giá trị 0 **có điều kiện** mà không che một sự cố scrape/discovery. Các nguyên tắc liên quan trực tiếp tới PromQL, histogram, recording/alerting rules, remote storage và dashboard Grafana trong vận hành thực tế.

**Luận điểm chính:** **không có series** không phải **series có giá trị 0**; **0/0** không phải **không có bên ghép**; và **`bool` không biến dữ liệu vắng thành 0**. Phải xác định đúng trường hợp trước khi “sửa” truy vấn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **empty vector**, giá trị float `0`, `NaN`, `+Inf` và `-Inf` trong kết quả PromQL.
2. Giải thích vì sao phép số học/so sánh giữa instant vectors chỉ giữ những phần tử **có cặp ghép hợp lệ** theo mặc định.
3. Dùng `on(...)` và `ignoring(...)` để xác định khóa ghép, biết khi nào phải thêm `group_left` hoặc `group_right`.
4. Biết rằng `group_left` cho phép kiểu ghép nhiều-một nhưng **không sinh ra series bị thiếu**.
5. Hiểu `bool` giữ giá trị 0/1 cho các **cặp đã ghép**, không tạo 0 cho phía hoàn toàn vắng.
6. Dùng phép tập hợp `or`, `and`, `unless`, `absent()`, `absent_over_time()` và phép tạo zero có labelset phù hợp **đúng ngữ cảnh**.
7. Viết tỷ lệ HTTP 5xx mà phân biệt **không có lỗi**, **không có request**, **không có dữ liệu**; xây alert tránh báo xanh giả.
8. Chẩn đoán dữ liệu mất do label mismatch, scrape/staleness, thiếu samples cho `rate()` và giới hạn kiểu float/native histogram.

## 2. Mô hình tư duy: series là cặp labelset và sample tại một mốc

Xét hai metrics đã được chuẩn hóa thành tốc độ trong năm phút. Tại một thời điểm đánh giá, chúng có những phần tử:

```text
# E: tỷ lệ HTTP 5xx, đơn vị request/s
api_http_errors_per_second{job="checkout",environment="production"} 4
api_http_errors_per_second{job="idle",environment="production"} 0
api_http_errors_per_second{job="orphan",environment="production"} 3

# R: tổng HTTP request rate, đơn vị request/s
api_http_requests_per_second{job="checkout",environment="production"} 100
api_http_requests_per_second{job="catalog",environment="production"} 40
api_http_requests_per_second{job="idle",environment="production"} 0
```

Đây là **instant-vector dữ liệu giả lập**, không phải tên metrics bảo đảm tồn tại trong hệ thống của bạn. Trong một triển khai thực tế, các series này có thể được tạo bởi recording rules từ `rate(http_requests_total[5m])`. Giả định các nhóm chỉ có `job` và `environment` làm nhãn phân biệt.

Biểu thức:

```promql
api_http_errors_per_second
/
api_http_requests_per_second
```

được hiểu là **ghép từng series theo labels**, sau đó chia **hai float samples** có cặp. Nó **không** lấy tổng tất cả errors chia tổng tất cả requests, cũng không tự nối hai vectors thành một bảng kiểu SQL.

| `job` | Có E? | Có R? | E/R | Kết quả |
|---|---:|---:|---:|---|
| checkout | 4 | 100 | 0.04 | **Có series**, giá trị 0.04 |
| catalog | *Không có* | 40 | Không tính được | **Không có series kết quả** |
| idle | 0 | 0 | 0/0 | **Có series**, giá trị `NaN` |
| orphan | 3 | *Không có* | Không tính được | **Không có series kết quả** |

Khi giải thích dashboard, **catalog bị vắng không đồng nghĩa catalog có 0% lỗi**; có thể lỗi chưa từng xuất hiện và chưa có series Counter tương ứng, nhưng cũng có thể metrics phía E đã bị lọc mất. **Idle không có lưu lượng** nên `0/0` không có tỷ lệ có nghĩa. **Orphan** có lỗi nhưng thiếu mẫu số, cần kiểm tra instrumentation/coverage chứ không tự gán tỷ lệ bằng 100%.

## 3. Phân biệt năm trạng thái kết quả thường thấy

| Trạng thái | Ví dụ | Ý nghĩa vận hành |
|---|---|---|
| **Không có phần tử** (*absent series*) | Vector kết quả không có `job="catalog"` | Không có kết quả ghép/selector tại mốc này; nguyên nhân có thể do một vế vắng hoặc nhãn không khớp |
| **Sample có giá trị 0** | `{job="catalog"} 0` | Có phần tử xác định và giá trị đúng bằng 0 |
| **`NaN`** | `0/0` | Hai float đã ghép nhưng phép tính không xác định |
| **`+Inf`** | `4/0` | Tử dương, mẫu 0, kết quả float dương vô hạn |
| **`-Inf`** | `-4/0` | Tử âm, mẫu 0, kết quả float âm vô hạn |

**Nhận xét:** kết quả `NaN`/`Inf` là **sample có giá trị không hữu hạn**, khác với **không có sample**. Prometheus sử dụng số thực IEEE 754 trong tính toán float. Phần mềm hiển thị có thể ẩn hoặc vẽ đặc biệt các giá trị này; cần xem bảng kết quả/API trước khi kết luận một đường biểu đồ “đã mất”.

### 3.1. Thử bằng PromQL không cần exporter

```promql
# Có một phần tử với giá trị +Inf.
vector(4) / vector(0)
```

```promql
# Có một phần tử với giá trị NaN.
vector(0) / vector(0)
```

```promql
# Không có phần tử: phía phải đã bị lọc bỏ vì 0 không > 0.
vector(4) / (vector(0) > 0)
```

Ở biểu thức thứ ba, **không thể nói phép chia bằng 0 xảy ra**: phép so sánh bên phải trả empty vector, nên không có phép chia nào giữa hai samples. Đây là nguyên nhân “đường biến mất” hoàn toàn khác `4/0`.

## 4. Phép toán vector–vector mặc định là ghép có điều kiện

Khi viết:

```promql
A / B
```

Prometheus thực hiện, về mặt khái niệm:

1. Tính `A` và `B` tại **cùng timestamp đánh giá** thành hai instant vectors.
2. Xác định **khóa ghép** của từng phần tử; mặc định dựa trên các nhãn liên quan theo quy tắc one-to-one.
3. Tìm một phần tử ở phía còn lại có khóa tương ứng.
4. Chỉ đối với **cặp ghép hợp lệ**, thực hiện phép `/` và sinh phần tử kết quả.
5. Với phần tử **không tìm thấy cặp**, không tạo kết quả theo hành vi mặc định.

```mermaid
flowchart TB
    A["Instant vector A"] --> M{"Khóa labels có cặp<br/>ở instant vector B?"}
    B["Instant vector B"] --> M
    M -->|"Không"| D["Không có phần tử kết quả"]
    M -->|"Có"| V{"Kiểm tra giá trị và<br/>kiểu sample"}
    V -->|"Float: mẫu số khác 0"| OK["Tính A/B"]
    V -->|"Float: mẫu số = 0"| NF["NaN / +Inf / -Inf"]
    V -->|"Kiểu mẫu không hợp lệ"| INV["Loại phần tử + annotation"]
```

**Điểm đáng chú ý:** tên metric được xử lý khác các labels thông thường; trong phép số học vector–vector, tên metric kết quả thường bị loại. Đừng dựa vào tên metric của A/B để suy ra labels còn lại, hãy quan sát kết quả. Các ví dụ dưới đây dùng `sum by(...)` để hai phía có cùng bộ nhãn cần ghép.

### 4.1. Một vế biến mất khác phép chia bằng 0

Nếu `A` có `{job="api"} 10` và `B` không có `job="api"`:

```text
A {job="api"} = 10
B {job="api"} = <absent>
---------------------------
A / B             <absent>
```

Nếu `B` có giá trị **0**:

```text
A {job="api"} = 10
B {job="api"} = 0
---------------------------
A / B             +Inf
```

Không có cơ sở để thay hai kết quả này cho nhau. Một bên là **lỗi/thiếu coverage cần điều tra**, bên còn lại là **một phép chia không hữu hạn** có thể xuất phát từ không có traffic thực sự.

## 5. Khi nhãn hai phía khác nhau: `on` và `ignoring`

Một lỗi thường gặp là **hai vế đều có dữ liệu**, nhưng chúng không có **tập nhãn dùng để ghép tương thích**.

Giả sử:

```text
left_metric{job="api",instance="a",method="GET"} 3
right_metric{job="api",instance="a"} 20
```

Nếu chỉ viết:

```promql
left_metric / right_metric
```

thì không có kết quả one-to-one mặc định vì phía trái có nhãn `method`, phía phải không có. Muốn đối chiếu theo `job` và `instance`:

```promql
left_metric / on (job, instance) right_metric
```

**Chỉ đúng khi tại một mốc có nhiều nhất một phần tử của mỗi bên cho mỗi khóa `(job,instance)`.** Nếu phía trái có cả `method="GET"` và `method="POST"` trong cùng instance, ta đã gặp bài toán **nhiều-một** và phải xử lý như mục 6.

Tùy tập labels, có thể dùng:

```promql
left_metric / ignoring (method) right_metric
```

`ignoring(method)` bỏ nhãn `method` ra khỏi khóa ghép; các nhãn khác (như `cluster`, `region`, `namespace`) **vẫn tham gia**. `on(job,instance)` chỉ dùng đúng hai nhãn này, nên có thể vô tình ghép chéo môi trường/cluster nếu `job` và `instance` không đủ duy nhất.

| Modifier | Khóa ghép | Rủi ro |
|---|---|---|
| Không khai báo | Những labels cần thiết theo matching mặc định | Dễ bỏ sót cặp khi hai bên khác nhãn |
| `on(job,instance)` | Chỉ `job` và `instance` | Có thể ghép sai giữa cluster/env nếu khóa chưa đủ |
| `on(job,instance,cluster)` | Ba nhãn chỉ định | An toàn hơn nếu `cluster` là một phần danh tính |
| `ignoring(method)` | Tất cả labels ngoại trừ `method` | Vẫn mismatch nếu còn nhãn chênh lệch khác |

**Đừng tự thêm `on(job)` vào mọi phép chia** để “cứu” query rỗng. Nếu có nhiều instances cùng job, phép ghép không duy nhất có thể báo lỗi, hoặc làm lệch ngữ nghĩa nếu bạn tổng hợp không đúng. Hãy kiểm tra labelsets hai vế và xác định **đơn vị quan sát cần so sánh**.

## 6. `group_left` và `group_right` giải quyết cardinality, không tạo series thiếu

Giả sử phía trái có nhiều series theo `method` cho cùng một `job,instance`, phía phải chỉ có **một tổng request rate** mỗi instance:

```text
L:
  {job="api",instance="a",method="GET"}  60
  {job="api",instance="a",method="POST"} 40

R:
  {job="api",instance="a"} 100
```

Muốn tính **tỷ trọng traffic của từng method trong tổng request của instance**:

```promql
sum by (job, instance, method) (
  rate(http_requests_total{job="api"}[5m])
)
/
on (job, instance) group_left
sum by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

Khi các rate theo method lần lượt là 60 và 40, hai kết quả là:

```text
{job="api",instance="a",method="GET"}   0.60
{job="api",instance="a",method="POST"}  0.40
```

`group_left` cho phép **nhiều series bên trái** ghép với **một series bên phải** trên cùng khóa. Nếu một instance không có mẫu số, **tất cả các series method của instance đó vẫn không có cặp**, nên không có kết quả. `group_left` **không có chức năng tự sinh mẫu số 0, 1 hoặc mặc định khác**.

`group_right` là trường hợp đối xứng khi bên phải có nhiều series cho một khóa. Hai modifier không dùng với phép tập hợp `and`/`or`/`unless`; những phép đó có cách xác định tập hợp riêng.

### 6.1. Lỗi nhiều-nhiều khác lỗi thiếu series

Nếu cùng `job,instance` có **nhiều** phần tử ở cả hai phía, PromQL có thể báo lỗi như `many-to-many matching not allowed` hoặc `multiple matches ... grouping labels must ensure unique matches`.

Đây là **lỗi ghép không duy nhất**, khác với query hợp lệ trả empty vector. Cách sửa không phải thêm `group_left` vô điều kiện: cần bảo đảm **phía one thực sự duy nhất** bằng aggregation phù hợp và kiểm tra nhãn tạo khóa.

Ví dụ kiểm tra số series trên khóa:

```promql
count by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

Nếu giá trị lớn hơn 1, điều đó có thể hoàn toàn bình thường khi metric còn nhãn `method`/`status`; bạn phải quyết định tổng hợp những chiều nào để tạo một mẫu số hợp nghĩa cho phép chia.

## 7. Mẫu số 0 và IEEE 754: `NaN`, `Inf` không phải empty

Với hai float samples **đã ghép thành công**, phép chia dùng ngữ nghĩa số thực:

| Tử số | Mẫu số | Kết quả float | Ý nghĩa |
|---:|---:|---|---|
| 4 | 100 | `0.04` | Tỷ lệ 4% |
| 0 | 100 | `0` | Tỷ lệ 0% khi mẫu số dương |
| 4 | 0 | `+Inf` | Không có tỷ lệ hữu hạn |
| -4 | 0 | `-Inf` | Không có tỷ lệ hữu hạn |
| 0 | 0 | `NaN` | Không xác định |
| 4 | *vắng series* | *Không có kết quả* | Không có cặp để chia |

Khi xây error ratio, tử số thông thường không âm, nhưng số thực âm có thể xuất hiện từ phép trừ/hàm đo khác. Nếu gặp `Inf`/`NaN`, không có nghĩa Prometheus bị lỗi parse hoặc “tự mất dữ liệu”.

**Cách làm thiếu an toàn:**

```promql
# Dễ che mất không-traffic và đổi ý nghĩa ở lưu lượng thấp.
errors_per_second / clamp_min(requests_per_second, 1)
```

Với 0.2 req/s, mẫu số bị đẩy lên 1 và tỷ lệ bị giảm giả; với 0/0, kết quả thành 0%, làm dashboard nhìn “khỏe” trong lúc **không có request nào**. Chỉ dùng clamp khi **chính mục tiêu toán học** cho phép đặt ngưỡng mẫu số, và phải ghi rõ đây là phép chuẩn hóa có chủ ý chứ không còn là tỷ lệ gốc.

### 7.1. Lọc mẫu số dương thay vì thay mẫu số

Giả sử hai vế đã tổng hợp thành **một series cho mỗi `job`**:

```promql
(
  errors_per_second / requests_per_second
)
and on (job)
(
  requests_per_second > 0
)
```

Phép so sánh `requests_per_second > 0` mặc định **lọc** những phần tử có giá trị 0; phép `and on(job)` giữ ratio chỉ khi mẫu số tại job đó dương. Với `job="idle"` có 0/0, phần tử `NaN` bị loại khỏi kết quả cuối. **Điều này không tạo ratio cho job có mẫu số bị thiếu** — trường hợp đó cần alert về coverage riêng.

Nếu cần tỷ lệ theo nhiều chiều, hãy giữ cùng tập nhãn:

```promql
(
  errors_per_second / on (job, environment) requests_per_second
)
and on (job, environment)
(
  requests_per_second > 0
)
```

Không áp nhầm `on(job)` nếu môi trường production và staging cùng có tên job; phải xác định khóa đủ phân biệt ngay từ đầu.

## 8. `bool` không biến bên ghép vắng thành giá trị 0

Toán tử so sánh PromQL mặc định là **bộ lọc**:

```promql
# Trả những series thực sự có giá trị > 0.
requests_per_second > 0
```

Với modifier `bool`, các phần tử **được đánh giá hợp lệ** nhận 1 nếu đúng, 0 nếu sai:

```promql
# Mỗi series đang có: 1 nếu request rate > 0, 0 nếu = 0.
requests_per_second > bool 0
```

Nhưng `bool` **không tạo một series cho job không tồn tại**. Sự khác biệt lớn hơn nữa khi so sánh **hai vectors**:

```promql
errors_per_second > bool on (job) requests_per_second
```

Prometheus chỉ so sánh trên **các cặp có bên ghép**. Với một job có error series nhưng không có request series (hoặc ngược lại), phần tử ấy **vẫn không xuất hiện trong kết quả**, dù đã dùng `bool`.

| Tình huống | `A > B` mặc định | `A > bool B` |
|---|---|---|
| Có cặp và so sánh đúng | Giữ phần tử trái với giá trị gốc | Giữ phần tử, giá trị `1` |
| Có cặp và so sánh sai | Loại phần tử | Giữ phần tử, giá trị `0` |
| **Không có cặp** | **Loại phần tử** | **Vẫn loại phần tử** |

**Đừng dùng `bool` như một phép “coalesce” hoặc xử lý missing data.** Nó chỉ đổi cách biểu diễn kết quả của **những phép so sánh đã thực hiện được**.

## 9. `or`, `and`, `unless`: phép tập hợp trên sự hiện diện của series

Ba toán tử tập hợp `or`, `and` và `unless` làm việc trên **instant vectors** và quan tâm đến **có phần tử khớp hay không**, không thực hiện cộng/trừ/chia giá trị samples.

| Toán tử | Với cùng khóa matching | Kết quả |
|---|---|---|
| `A or B` | Có A và B | Giữ phần tử A; không cộng số của B |
| `A or B` | Không có A nhưng có B | Lấy phần tử B |
| `A and B` | Có cả A và B | Giữ phần tử A |
| `A and B` | Chỉ có một phía | Không giữ |
| `A unless B` | Có A nhưng không có B | Giữ phần tử A |
| `A unless B` | Có cả A và B | Loại A |

Có thể dùng `on(job,environment)` cho set operators khi cần kiểm tra sự hiện diện theo một khóa, ngay cả khi hai phía có labels khác. Nhưng `or` **không phải phép chia**: nó không tự biết “errors” phải chia cho “requests” hay “không có errors = 0”.

## 10. Khi nào có thể tạo 0 cho một tử số bị thiếu?

Một Counter lỗi có thể **chỉ được đăng ký khi lỗi đầu tiên xảy ra**. Trong trường hợp này, service vẫn có traffic nhưng `errors_total` chưa từng tồn tại: numerator rate **vắng**, denominator rate **có**. Nếu bạn đã xác minh **vắng lỗi đồng nghĩa với 0 lỗi theo hợp đồng instrumentation**, có thể tạo **zero có labelset của denominator**.

### 10.1. Công thức tổng quát, ưu tiên cùng labelset

Giả định:

```text
E = errors_per_second{job,environment}
R = requests_per_second{job,environment}
```

Tạo tử số có fallback:

```promql
errors_per_second
or on (job, environment)
(
  0 * requests_per_second
)
```

Với dữ liệu mẫu:

| Job | E gốc | R | Kết quả `E or on(job,environment) (0*R)` |
|---|---|---|---|
| checkout | 4 | 100 | **4**, ưu tiên E có thật |
| catalog | *Vắng* | 40 | **0**, lấy zero từ R |
| idle | 0 | 0 | **0**, E vốn có |
| orphan | 3 | *Vắng* | **3**, vẫn giữ E dù R vắng |

**Giới hạn rất quan trọng:** fallback chỉ tạo zero cho **những khóa đã có ở R**. Nếu R cũng vắng, không có danh sách job nào để tạo nhãn mới. `or` ở đây **không giúp giải quyết việc denominator mất** và không phát hiện target không còn được scrape.

### 10.2. Tỷ lệ với fallback và điều kiện mẫu số dương

```promql
(
  (
    errors_per_second
    or on (job, environment)
    (0 * requests_per_second)
  )
  /
  on (job, environment)
  requests_per_second
)
and on (job, environment)
(
  requests_per_second > 0
)
```

Trên dữ liệu mẫu:

- `checkout`: 4/100 = **0.04**.
- `catalog`: 0/40 = **0** (*chỉ khi nghiệp vụ bảo đảm không phát sinh lỗi và Counter chưa được đăng ký*).
- `idle`: 0/0 = NaN trước bước `and`, sau đó **bị loại khỏi ratio** vì R không dương.
- `orphan`: **không có ratio** vì R vắng; cần điều tra coverage.

Đây **không phải mẫu áp dụng vô điều kiện cho mọi metric**. Nếu lỗi không được instrument, bị relabel drop, hoặc hệ thống ghi lỗi vào metric khác thì việc ép missing numerator thành 0 sẽ che mất sự cố. Cần đồng thời kiểm tra `up`, target inventory, định nghĩa metric và khả năng đo lỗi đầy đủ.

### 10.3. Vì sao `or vector(0)` thường không đúng khi có nhiều job?

```promql
# KHÔNG phải cách tạo một zero riêng cho mỗi job còn thiếu.
errors_per_second or vector(0)
```

`vector(0)` tạo **một phần tử không có nhãn `job`/`environment`**. Khi errors vector có nhiều job, nó không tự nhân bản zero thành `{job="catalog"}`, `{job="idle"}`, v.v. Kết quả có thể có thêm một phần tử không gắn job, tạo series “vô danh” trong dashboard.

`0 * requests_per_second` khác ở chỗ nó **bảo tồn labelset của từng phần tử request rate** (ngoại trừ một số quy tắc tên metric), nên tạo zero đúng theo **inventory của denominator**. Nhưng hãy xác minh denominator có đủ series và là nguồn nhận diện job phù hợp trước khi áp dụng.

## 11. Công thức HTTP 5xx ratio với metric thật

Giả sử ứng dụng xuất `http_requests_total{job,environment,instance,status,method,...}`. Muốn tỷ lệ **HTTP 5xx trong production** theo `job` và `environment`:

### 11.1. Tạo denominator trước

```promql
sum by (job, environment) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
```

Đây là **tổng request/s theo job/environment**, cộng mọi status, method, instance (theo đúng mô hình instrumentation). Nếu metric được ghi nhiều lần trên cùng request bởi nhiều điểm instrument thì kết quả có thể bị đếm đôi: cần kiểm tra chất lượng dữ liệu.

### 11.2. Tạo numerator từ 5xx

```promql
sum by (job, environment) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

Nếu một job chưa từng có series status 5xx, numerator có thể **không có phần tử cho job đó**; nó không mặc định sinh một sample 0. Nếu series 5xx đã tồn tại nhưng không tăng trong cửa sổ, `rate()` thường cho **0**, không phải mất dữ liệu. Hãy phân biệt hai trường hợp.

### 11.3. Tạo ratio có zero-fallback theo denominator

```promql
(
  (
    sum by (job, environment) (
      rate(
        http_requests_total{
          environment="production",
          status=~"5[0-9]{2}"
        }[5m]
      )
    )
    or on (job, environment)
    (
      0 *
      sum by (job, environment) (
        rate(
          http_requests_total{environment="production"}[5m]
        )
      )
    )
  )
  /
  on (job, environment)
  sum by (job, environment) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
and on (job, environment)
(
  sum by (job, environment) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  ) > 0
)
```

Biểu thức này:

1. Tính một numerator rate 5xx theo job/environment.
2. Bổ sung **zero cho job có denominator nhưng không có numerator**.
3. Chia cho request rate tổng **trên đúng cùng khóa ghép**.
4. **Chỉ giữ những tỷ lệ có request rate tổng > 0**, tránh báo tỷ lệ 0% khi 0/0.

Nó khá dài và lặp lại denominator nhiều lần; với dashboard/alerts sử dụng thường xuyên, nên cân nhắc recording rules (mục 15). **Không** tự thêm `on(instance)` ở đây vì cả hai phía đã được `sum by(job,environment)`, không còn nhãn instance.

## 12. Đừng ngụy tạo “0% lỗi” khi không có dữ liệu

Một bảng trạng thái vận hành cần phân biệt rõ:

| Quan sát | Giải thích phù hợp | Hiển thị gợi ý |
|---|---|---|
| Requests/s > 0, errors/s = 0 có sample | Có traffic, đã đo **0 lỗi** trong cửa sổ | 0% |
| Requests/s > 0, errors/s vắng nhưng metric được đảm bảo **chỉ xuất sau lỗi đầu tiên** | Không có error series có thể tương đương 0 lỗi theo hợp đồng | 0% **có điều kiện**, kèm kiểm tra coverage |
| Requests/s = 0 và errors/s = 0 | Không có traffic trong cửa sổ, tỷ lệ không xác định | **N/A — no traffic** |
| Requests/s vắng hoàn toàn | Không đo được denominator | **No data / Unknown** |
| Errors/s > 0 nhưng requests/s vắng | Dữ liệu thiếu hoặc không nhất quán | **Unknown — investigate** |
| `up=0` | Prometheus vẫn có target nhưng scrape lỗi | **Scrape failed** |
| Không còn `up` cho target mong đợi | Target mất discovery/relabel hoặc không có samples hiện hành | **Target missing / Unknown** |

**Không có traffic** và **không có quan sát traffic** là hai trạng thái khác nhau. Nếu một SLO chỉ được đánh giá khi có traffic, có thể hiển thị `N/A` ngoài khoảng ấy; nếu hệ thống yêu cầu availability theo thời gian, hãy bổ sung synthetic probes, expected inventory và một tiêu chí riêng thay vì dùng tỷ lệ HTTP 5xx để thay thế.

### 12.1. Vì sao một alert chỉ dùng tỷ lệ lỗi không đủ?

```promql
job:http_5xx:ratio5m > 0.05
```

Sẽ không đánh giá nhóm **không còn ratio series**. Nếu mất scrape hoặc denominator biến mất, alert có thể **không fire**, thậm chí trạng thái cũ trở về inactive sau khi vector rỗng. Cần alert riêng cho:

- Lỗi scrape của những target vẫn active: `up == 0`.
- Mất toàn bộ job: `absent(up{job="api"})` theo nhu cầu.
- Thiếu một target/replica: expected inventory **so với** target hiện hành.
- Traffic bất ngờ bằng 0: dựa trên baseline/định nghĩa hệ thống (không phải mọi service đều cần traffic liên tục).

## 13. `absent()` và `absent_over_time()`: phát hiện không có series

`absent(v)` là hàm dùng để phát hiện **cả biểu thức instant vector không còn phần tử**:

```promql
absent(up{job="checkout"})
```

Nó trả **một phần tử giá trị 1** nếu input rỗng; nếu tồn tại **bất kỳ series** nào đáp ứng input thì kết quả là empty vector. Prometheus cố gắng suy ra một vài labels cho phần tử kết quả từ selector, nhưng không thể tự tạo chi tiết về những instance đã mất khi input chỉ có một điều kiện `job`.

`absent_over_time` hỏi liệu trong một **cửa sổ thời gian** có hoàn toàn không có samples hay không:

```promql
absent_over_time(up{job="checkout"}[10m])
```

Ví dụ này chỉ trả tín hiệu khi **không có bất kỳ sample** thuộc selector trong toàn bộ khoảng mười phút; nó không phát hiện một replica mất đi khi các replica khác vẫn hoạt động.

### 13.1. Sai cách phát hiện từng replica bị mất

```promql
# Chỉ nói job checkout còn ít nhất một up series hay không.
absent(up{job="checkout"})
```

Nếu hệ thống kỳ vọng bốn replicas nhưng còn ba, `absent(up{job="checkout"})` vẫn empty; không có “job absent”. Muốn phát hiện từng target, cần **nguồn sự thật về các target mong đợi**.

Giả sử `expected_target_info` là **Gauge dạng inventory** xuất một series giá trị 1 cho mỗi `job,instance` được yêu cầu tồn tại:

```text
expected_target_info{job="checkout",instance="checkout-1"} 1
expected_target_info{job="checkout",instance="checkout-2"} 1
expected_target_info{job="checkout",instance="checkout-3"} 1
```

Để tìm target **đã mất hẳn khỏi `up`**:

```promql
expected_target_info{job="checkout"}
unless on (job, instance)
up{job="checkout"}
```

Để tìm target **không hiện UP**, bao gồm target có `up=0` và target mất series:

```promql
expected_target_info{job="checkout"}
unless on (job, instance)
(
  up{job="checkout"} == 1
)
```

`unless` là phép **trừ tập hợp theo sự hiện diện**, không so trực tiếp giá trị Gauge inventory với `up`. Trong biểu thức thứ hai, `up == 1` trước tiên **lọc** target có scrape thành công; những target còn mong đợi nhưng không thuộc tập thành công sẽ được giữ lại. Nhớ rằng `expected_target_info` phải được duy trì **độc lập và đáng tin cậy**; nếu inventory mất dữ liệu cùng lúc Prometheus bị lỗi, cảnh báo cũng có thể rỗng.

## 14. Staleness, lookback, rate window và dữ liệu mất từ nguồn

Một kết quả phép chia có thể biến mất **dù query text không thay đổi**:

1. Target bị xóa khỏi service discovery hoặc bị `relabel_configs` drop: không còn scrape target đó.
2. Target vẫn tồn tại nhưng scrape lỗi: `up` có thể là 0, trong khi các metrics ứng dụng không có sample mới.
3. Prometheus đánh dấu một series **stale** khi nó không còn được thu thập; instant selector sau mốc stale không còn trả phần tử.
4. Với dữ liệu có timestamp riêng hoặc một số tình huống thiếu stale marker, instant selector có thể dùng sample mới nhất trong **lookback delta** (mặc định thường 5 phút), tạo khác biệt giữa “lần scrape lỗi” và “series chưa biến mất”.
5. `rate(counter[5m])` cần đủ các mẫu Counter trong cửa sổ để tính; mới khởi động hoặc bị scrape gap dài có thể khiến rate vector **rỗng**, không phải rate bằng 0.
6. Metric relabeling hoặc việc ứng dụng thay tên labels có thể làm tử số/mẫu số **không còn chung khóa ghép**.

```mermaid
flowchart LR
    SD["Service discovery"] --> S["Scrape"]
    S --> REL["Metric relabeling"]
    REL --> TSDB["TSDB samples"]
    TSDB --> L["Left vector"]
    TSDB --> R["Right vector"]
    L --> M{"Cùng label key +<br/>cùng timestamp eval?"}
    R --> M
    M -->|Không| DROP["Kết quả vắng"]
    M -->|Có| OP["Tính giá trị"]
```

Không nên “sửa” kết quả rỗng ở tầng PromQL trước khi kiểm tra **metric nguồn**. Nếu một phía bị target relabeling drop hoặc exporter thay tên nhãn, phép `or` tạo zero có thể biến lỗi mất dữ liệu thành một chỉ số nhìn có vẻ bình thường.

### 14.1. Truy vấn kiểm tra từng tầng

```promql
# Target active có scrape thành công không?
up{job="api"}
```

```promql
# Counter gốc có series nào, nhãn gì?
http_requests_total{job="api"}
```

```promql
# Sau rate() còn đủ series không?
rate(http_requests_total{job="api"}[5m])
```

```promql
# Denominator theo nhóm.
sum by (job, environment) (
  rate(http_requests_total{job="api"}[5m])
)
```

```promql
# Numerator 5xx theo đúng cùng nhóm.
sum by (job, environment) (
  rate(http_requests_total{job="api",status=~"5[0-9]{2}"}[5m])
)
```

So labels **trên hai vectors sau aggregation** trước khi viết phép `/`. Nếu một bên trống, xác định **vì sao** thay vì thêm `group_left` hoặc `vector(0)` theo thói quen.

## 15. Recording rules để tách đo lường, tỷ lệ và availability

Một thiết kế production có thể tách ba lớp: **requests rate**, **errors rate có fallback thận trọng**, và **ratio chỉ khi mẫu số dương**. Ví dụ minh họa:

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job, environment) (
            rate(
              http_requests_total{environment="production"}[5m]
            )
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job, environment) (
            rate(
              http_requests_total{
                environment="production",
                status=~"5[0-9]{2}"
              }[5m]
            )
          )
          or on (job, environment)
          (
            0 * job:http_requests:rate5m
          )

      - record: job:http_5xx:ratio5m
        expr: |
          (
            job:http_errors:rate5m
            / on (job, environment)
            job:http_requests:rate5m
          )
          and on (job, environment)
          (
            job:http_requests:rate5m > 0
          )

  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHttpErrorRatioHigh
        expr: |
          (
            job:http_5xx:ratio5m{
              job="checkout",
              environment="production"
            } > 0.05
          )
          and on (job, environment)
          (
            job:http_requests:rate5m{
              job="checkout",
              environment="production"
            } > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx ratio cao ở {{ $labels.job }}"
          description: "Tỷ lệ 5xx vượt 5% khi tải > 1 req/s trong 10 phút."
```

**Giải thích:**

- Rule request rate giữ một series mỗi `job,environment` còn có dữ liệu.
- Rule errors rate chỉ thêm zero khi numerator không tồn tại **nhưng denominator có series**. Chỉ hợp lý nếu missing numerator thật sự mang nghĩa “chưa từng có lỗi” theo contract metric.
- Rule ratio dùng `and` để **không ghi tỷ lệ tại no-traffic**; đây là lựa chọn có chủ đích, không phải giả định 0% lỗi.
- Alert ratio cao có thêm ngưỡng throughput tối thiểu để tránh alert chập chờn ở lượng request rất nhỏ. Ngưỡng 5%, 1 req/s và 10 phút đều là **ví dụ**, phải chọn theo SLO và đặc điểm lưu lượng thực.
- Các rule groups có thứ tự evaluation; khi tạo mới hoặc reload, recording rules cần một số kỳ đánh giá để xuất đủ series. Kiểm tra `promtool check rules` và trạng thái rules sau reload.

### 15.1. Cần có alerts độc lập cho mất dữ liệu

```yaml
groups:
  - name: checkout-observability
    interval: 1m
    rules:
      - alert: CheckoutTargetScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Scrape lỗi tại {{ $labels.instance }}"

      - alert: CheckoutJobSeriesMissing
        expr: absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Không còn up series nào thuộc job checkout"
```

Alert thứ nhất chỉ phát hiện targets **còn active nhưng scrape lỗi**. Alert thứ hai phát hiện **không còn bất kỳ `up` series** của job. Không alert nào tự bảo đảm phát hiện **thiếu một replica** nếu job còn nhiều replica; cần một nguồn expected inventory và `unless` như mục 13.

**Không tạo alert “missing ratio” chỉ bằng `absent(job:http_5xx:ratio5m)` mà không xét trạng thái traffic và inventory**: ratio được chủ đích bỏ khi traffic=0, nên absence không mặc định là lỗi.

## 16. Vấn đề native histogram và kiểu sample không hợp lệ

Các ví dụ trên giả định **cả tử số và mẫu số là float rate**. PromQL hiện đại còn có **native histogram samples**, và các toán tử không hỗ trợ mọi phép tính giữa float/histogram như cách xử lý float thông thường.

Ví dụ:

```promql
# Native histogram count được chuyển về float rate phù hợp để tính tỷ lệ.
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
```

Một phép chia float với native histogram ở phía mẫu số, hoặc hai histogram chia nhau, có thể là **phép toán không hợp lệ** đối với kiểu sample và làm phần tử **bị loại kèm annotation mức info**. Đó cũng là một nguyên nhân khiến query mất series **dù labelsets có cặp**. Khi query có native histograms, đọc warnings/infos từ API và kiểm tra type thực tế; không chỉ nhìn labels.

Trong phép ratio thông thường từ classic Counter:

```promql
rate(http_requests_total[5m])
```

đầu ra là các float samples, nên các quy tắc `0/0`, `4/0` và matching thông thường áp dụng. **Không giả định** chuyển đổi classic → native histogram sẽ giữ nguyên tên metric, kiểu sample và query.

### 16.1. Tính năng fill modifiers có thể khác theo phiên bản

Một số phiên bản Prometheus mới có tính năng **thử nghiệm** `fill(...)`, `fill_left(...)` và `fill_right(...)` cho các phép số học vector, yêu cầu bật `--enable-feature=promql-binop-fill-modifiers`. Chúng thay thế hành vi mặc định **không có cặp** bằng cách chèn sample float mặc định theo phía đã chọn.

**Không sử dụng tính năng thử nghiệm như cú pháp mặc định trong recording rules production** khi chưa kiểm tra đúng phiên bản, feature flag và ý nghĩa nghiệp vụ. Trong mọi trường hợp, chèn mẫu số `0` có thể sinh `+Inf`; fill cũng không thể tạo series khi **cả hai phía đều vắng**. Kỹ thuật `or on(...) (0 * denominator)` ở các mục trước là cách viết dùng các toán tử PromQL phổ biến, nhưng vẫn cần bảo vệ mất dữ liệu.

## 17. Grafana: phân biệt No data, 0 và NaN

Grafana có thể vẽ khoảng trống cho series không có samples, cho `NaN`/`Inf`, hoặc xử lý null theo cấu hình panel. **Đừng suy ngược từ một khoảng trắng trên đồ thị rằng “service có 0% lỗi”.**

Khi một panel ratio có lỗ hổng:

1. Mở **Query Inspector** để xem biểu thức PromQL thật sau khi nội suy variables và data source đang truy vấn.
2. Chạy **instant query** tại mốc có vấn đề trong Prometheus Expression Browser dạng Table.
3. Kiểm tra **numerator** và **denominator** riêng lẻ ở cùng mốc, cùng labels.
4. Đối chiếu các keys được dùng trong `on(...)`/`ignoring(...)`; xác nhận unique cardinality và sample type.
5. Nếu mẫu số bằng 0, panel nên thể hiện **N/A/no traffic** thay vì mặc nhiên “healthy”.
6. Nếu target mất, xem `up`, Service Discovery, Targets, scrape errors, expected inventory.
7. Chỉ dùng thiết lập **Connect null values** hoặc `No value` sau khi đã hiểu định nghĩa dữ liệu; chúng là lựa chọn hiển thị, **không sửa nghĩa của PromQL**.

Khi dashboard hiển thị SLO, nên tách ba panel hoặc trường: **tỷ lệ lỗi có traffic**, **lưu lượng request thực**, **tình trạng thu thập/coverage**. Như vậy một tỷ lệ đẹp không thể che giấu hệ thống ngừng nhận request hoặc Prometheus không quan sát được.

## 18. Bảng sự cố và quy trình xử lý

| Hiện tượng | Nguyên nhân thường gặp | Điều nên làm |
|---|---|---|
| Numerator có, denominator có, ratio rỗng | Nhãn không khớp; `on/ignoring` sai | Xem labelsets sau `sum by`, chọn khóa đủ phân biệt |
| Numerator có, denominator rỗng | Không scrape được tổng requests, lỗi exporter, relabeling | Kiểm tra metrics gốc, `up` và Targets; không gán mẫu số 0 |
| Denominator có, numerator rỗng | Error Counter chưa từng xuất hoặc bị mất instrumentation | Xác minh contract metric; chỉ thêm zero-fallback khi hợp lý |
| Cả hai vế rỗng | Job mất target, chưa đủ `rate` samples, selector sai | Kiểm tra `up`, scrape history, inventory và query timestamp |
| Ratio `NaN` | Hai float đã ghép có tử/mẫu cùng 0 hoặc NaN nguồn | Kiểm tra sample values, lọc denominator > 0 nếu nghiệp vụ cần |
| Ratio `+Inf` | Tử > 0, mẫu = 0 | Điều tra nguồn thống kê không nhất quán, không che bằng clamp |
| Ratio `0` | Hai phía có cặp, tử số 0, mẫu số dương | Có thể là 0% lỗi nếu metric đo đầy đủ |
| `group_left` vẫn không có kết quả | Phía one vẫn vắng hoặc khóa không khớp | Group modifier không làm phép outer join |
| `many-to-many matching not allowed` | Matching key không duy nhất ở cả hai phía | Aggregate để tạo one-side thật sự hoặc thiết kế key khác |
| `bool` vẫn bỏ series | Không có phần tử bên ghép | `bool` chỉ đổi giá trị sau so sánh có cặp |
| `or vector(0)` tạo nhóm không nhãn | `vector(0)` không chứa job/environment | Dùng nguồn labelset đáng tin cậy để tạo zero theo từng nhóm |
| Ratio mất sau deploy | Nhãn thay, metric đổi tên, Counter vừa khởi tạo, stale samples | So instrumentation, metric relabeling và 5m rate windows |
| Query có thông báo sample type | Phép toán float/histogram không hỗ trợ | Đọc annotations và dùng phép chuyển đổi phù hợp |
| Tỷ lệ lỗi hiển thị 0% khi scrape thất bại | Cấu hình fallback quá rộng hoặc frontend fill null | Tách alert coverage và bỏ kiểu “mọi null là 0” |

### Quy trình debug sáu bước

1. **Xác minh thời điểm:** so instant query cùng timestamp với điểm lỗi trên Grafana; lưu ý panel step và lookback/staleness.
2. **Xác minh nguồn:** chạy từng Counter, `rate()`, `up` để xem bên nào vắng hoặc chỉ có 0.
3. **Xác minh khóa:** dùng `count by(job,environment)` và xem labels của cả hai vectors sau aggregation.
4. **Xác minh phép toán:** thử `A / on(job,environment) B` trước, không thêm fallback; phân biệt NaN/Inf/empty.
5. **Bổ sung fallback có điều kiện:** chỉ nếu contract xác nhận missing error series đồng nghĩa chưa có lỗi; tạo zero theo denominator, không dùng một zero không nhãn cho mọi job.
6. **Kiểm tra coverage:** riêng missing target, scrape failure, 0 traffic và no traffic samples; cập nhật dashboard/alert để không có trạng thái xanh giả.

## 19. Bài thực hành: dự đoán, tái hiện và sửa kết quả biến mất

### Phần A — Suy luận trên bốn jobs

Quay lại bảng dữ liệu giả lập mục 2. Tự dự đoán:

| Job | E | R | `E/R` | `(E or on(job,environment) 0*R)/R` | Sau khi chỉ giữ R > 0 |
|---|---:|---:|---|---|---|
| checkout | 4 | 100 | 0.04 | 0.04 | 0.04 |
| catalog | vắng | 40 | vắng | 0 | 0 |
| idle | 0 | 0 | NaN | NaN | vắng |
| orphan | 3 | vắng | vắng | vắng | vắng |

Không gọi `catalog=0` là kết quả chắc chắn đúng về nghiệp vụ nếu chưa xác minh nguyên nhân missing error metric.

### Phần B — Tạo vectors có labels ngay trong PromQL

Trong Prometheus Expression Browser, có thể thử **không cần exporter** bằng `vector()` và `label_replace()`. Mỗi `vector(n)` tạo một phần tử float, sau đó ta đặt label `job` để xây một vector nhiều jobs:

```promql
# E: checkout=4, idle=0, orphan=3.
label_replace(vector(4), "job", "checkout", "__name__", ".*")
or
label_replace(vector(0), "job", "idle", "__name__", ".*")
or
label_replace(vector(3), "job", "orphan", "__name__", ".*")
```

```promql
# R: checkout=100, catalog=40, idle=0.
label_replace(vector(100), "job", "checkout", "__name__", ".*")
or
label_replace(vector(40), "job", "catalog", "__name__", ".*")
or
label_replace(vector(0), "job", "idle", "__name__", ".*")
```

Lưu ý `vector(n)` không có `__name__`, regex `".*"` vẫn khớp chuỗi nguồn rỗng và `label_replace()` đặt giá trị `job` theo chuỗi replacement cố định. Trong các phép toán tập hợp `or`, bốn `job` khác nhau có thể được phân biệt bằng labelset.

**Thực hành:** Sao chép hai biểu thức đầy đủ làm `E` và `R` để tính `E/R`; so với bảng mục 19A. Vì E và R là biểu thức, bạn có thể đặt từng biểu thức trong ngoặc tròn ở hai phía `/`. Ví dụ riêng lẻ:

```promql
label_replace(vector(4), "job", "checkout", "__name__", ".*")
/
label_replace(vector(100), "job", "checkout", "__name__", ".*")
```

cho 0.04. Đổi mẫu số thành `vector(0)` để thấy `+Inf`, rồi đổi tử số thành `vector(0)` để thấy `NaN`. Xóa hoàn toàn một vế bằng bộ lọc `vector(0) > 0` để thấy **empty vector**.

### Phần C — Thử `bool` và hiện tượng mất cặp

```promql
# Có phần tử, so sánh sai => trả 0 vì bool.
vector(0) > bool 0
```

```promql
# Không có phần tử bên phải => bool không tạo 0.
vector(4) > bool (vector(0) > 0)
```

Đối chiếu kết quả với `vector(0) > 0` (empty) và `vector(0) > bool 0` (có phần tử giá trị 0). Viết giải thích một câu cho mỗi tình huống.

### Phần D — Thử trên HTTP Counter thật

1. Chọn metric Counter yêu cầu thật, ví dụ `http_requests_total` hoặc biến thể từ ứng dụng/Spring Boot hiện có.
2. Xác nhận các labels `job`, `environment`, `status` và `instance` trên `/actuator/prometheus` hoặc exporter endpoint.
3. Chạy riêng numerator và denominator ở mục 11 với `rate()` và `sum by(job,environment)`.
4. Xác minh chúng thực sự có cặp trong từng job và denominator có giá trị dương hay 0.
5. Thử ratio thường; sau đó thêm zero-fallback có điều kiện và `and` trên denominator > 0.
6. So dashboard/PromQL trước và sau, ghi lại **những job được thêm từ denominator** và những job bị loại vì no traffic.
7. Nếu job mất hoàn toàn, kiểm tra `absent(up{job="..."})` và expected inventory trước khi phê duyệt cách lấp giá trị.

### Phần E — Kiểm tra target thiếu

Trong lab, dùng một target đã có và có thể kiểm soát:

1. Xác nhận `up=1` khi scrape thành công.
2. Làm exporter trả lỗi có kiểm soát (không tác động production): xem `up=0` nhưng `rate(metric[5m])` có thể dần mất samples.
3. Khi target bị loại khỏi discovery, so sự khác biệt giữa **target UP/DOWN** và **target không còn trong `up`**.
4. Xác minh ratio SLO không còn đủ dữ liệu và alert scrape/target inventory phản ánh sự cố.
5. Khôi phục target, kiểm tra cần có đủ ít nhất vài samples Counter để `rate()` hoạt động và kết quả ổn định.

### Câu hỏi tự kiểm tra

1. **`4/0` với hai samples float đã ghép cho gì?** `+Inf`, không phải empty vector.
2. **`0/0` cho gì?** `NaN`.
3. **Có tử số nhưng mẫu số không có series thì sao?** Phép toán mặc định không tạo phần tử kết quả.
4. **`bool` có tạo 0 cho bên ghép không tồn tại không?** Không.
5. **`group_left` có làm outer join và tự tạo mẫu số không?** Không.
6. **`or vector(0)` có tạo một zero cho mỗi job không?** Không, vì `vector(0)` không mang labels của từng job.
7. **Muốn zero fallback theo từng job nên dùng cấu trúc nào?** `E or on(job) (0*R)` nếu R có series và vắng E được xác nhận là 0 theo contract.
8. **Mẫu số rate 0 nhưng tử lỗi rate 0 có phải 0% lỗi không?** Không; 0/0 không có ý nghĩa.
9. **`absent(up{job="api"})` có phát hiện mất một trong năm replicas không?** Không nếu vẫn còn bất kỳ series nào của job.
10. **`unless on(job,instance)` có thể giúp tìm target nào không còn series không?** Có khi bên trái là inventory độc lập, đáng tin cậy.

## 20. Checklist trước khi đưa ratio/join vào production

| Hạng mục | Tiêu chí đạt |
|---|---|
| Mục tiêu phép tính | Đã phân biệt ratio, throughput, comparison và membership |
| Đơn vị | Numerator/denominator cùng thang đo phù hợp, cùng cửa sổ rate |
| Matching key | `on`/`ignoring` dùng labels đủ duy nhất, không ghép chéo cluster/env |
| Cardinality | `group_left`/`group_right` chỉ dùng đúng nhiều-một; one-side duy nhất |
| Missing numerator | Có hợp đồng instrumentation rõ trước khi tạo 0 |
| Missing denominator | Không ép mẫu số thành 0 hay 1 để có ratio nhìn đẹp |
| Zero denominator | Có chính sách N/A/no traffic, guard `R > 0` nếu cần |
| NaN/Inf | Có xử lý và điều tra, không nhầm với empty vector |
| bool | Hiểu chỉ đổi kết quả những so sánh đã ghép được |
| No data | Có cảnh báo scrape/missing targets độc lập với ratio |
| Rate | Counter dùng `rate` trên từng series trước `sum` |
| Grouping | Numerator và denominator cùng nhóm `by(...)` trước phép chia |
| Sample type | Đã kiểm tra float/native histogram và warnings nếu có |
| Grafana | Không fill mọi null thành zero; Query Inspector được kiểm tra |
| Recording rules | Tên, labelsets, cadence và quy trình kiểm thử rõ |
| Performance | Selector không quá rộng, aggregation giới hạn cardinality |
| Change control | So kết quả trước/sau deploy và kiểm tra kỳ scrape thiếu dữ liệu |

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Operators: Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): one-to-one, `on`, `ignoring`, `group_left`/`group_right`, hành vi không có cặp.
- [Prometheus — Operators: Arithmetic và comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/#arithmetic-binary-operators): phép chia, mẫu số 0, `bool`, sample types và metric name.
- [Prometheus — Operators: Logical/set](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): `and`, `or`, `unless` theo sự hiện diện của vector elements.
- [Prometheus — Operators: Experimental fill modifiers](https://prometheus.io/docs/prometheus/latest/querying/operators/#filling-in-missing-matches): hành vi thử nghiệm `fill`/`fill_left`/`fill_right`, feature flag và giới hạn.
- [Prometheus — Query functions: absent](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent): phát hiện một selector hoàn toàn không còn phần tử.
- [Prometheus — Query functions: absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent_over_time): vắng dữ liệu suốt một khoảng thời gian.
- [Prometheus — Querying basics: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): lookback, stale markers và biến mất của series.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): tính sẵn các biểu thức rate/ratio.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for` và cách xử lý trạng thái cảnh báo.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): xem vector results, warnings/infos và lỗi thực thi.

**Ghi nhớ:** Với phép tính vector–vector, Prometheus mặc định chỉ giữ **các phần tử có khóa ghép hợp lệ**. Khi một phía thiếu, **kết quả biến mất**; khi hai float có cặp nhưng mẫu số `0`, kết quả có thể là **`NaN` hoặc `±Inf`**. `on`/`ignoring` sửa **khóa ghép**, `group_left` sửa **quan hệ cardinality**, còn `bool` chỉ sửa **giá trị sau so sánh đã có cặp** — không công cụ nào trong số đó tự định nghĩa sự vắng dữ liệu là zero. Chỉ bổ sung zero khi ý nghĩa dữ liệu cho phép, và luôn giám sát **no traffic, scrape failure, missing target** tách biệt với tỷ lệ lỗi.
