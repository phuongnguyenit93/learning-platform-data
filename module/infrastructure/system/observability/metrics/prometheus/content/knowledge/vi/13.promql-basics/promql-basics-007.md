# Toán tử số học giữa scalar với vector trong PromQL

## Mục tiêu bài học

Bài thuộc chương **PromQL cơ bản** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Trong hệ thống Prometheus, các giá trị ứng dụng, exporter và JVM được lưu thành time series có nhãn, còn nhiều phép chuyển đổi hoặc tính ngưỡng cần một **hằng số**: đổi bytes sang MiB, tính tỷ lệ sang phần trăm, chuyển tốc độ từ giây sang phút hoặc trừ một mốc chuẩn.

Điểm đặc biệt của PromQL là một phép tính như `node_memory_MemAvailable_bytes / 1048576` không chỉ tính một số. Nó thực hiện phép chia trên **từng sample của instant vector** và cho ra một **instant vector mới**, cùng các nhãn nhận diện series (ngoại trừ tên metric), không làm thay đổi dữ liệu đã lưu.

Sau bài này, bạn có thể:

1. Phân biệt `scalar`, `instant vector`, `range vector`, float sample và native histogram sample.
2. Giải thích quy tắc tính toán và kiểu kết quả của các toán tử `+`, `-`, `*`, `/`, `%`, `^` khi một vế là scalar, vế còn lại là instant vector.
3. Dự đoán kết quả mỗi series, nhãn được giữ lại, tên metric bị bỏ, trường hợp vector rỗng và trường hợp chia cho 0.
4. Phân biệt phép toán scalar–vector với phép toán **vector–vector cần matching labels**; biết lúc nào không dùng `on`/`ignoring`.
5. Nhận biết những giới hạn riêng khi vector chứa **native histogram samples** thay vì float samples.
6. Viết và kiểm chứng các truy vấn thực tế phục vụ Grafana, recording rules và vận hành metrics, không che giấu lỗi dữ liệu.

Trọng tâm là **phép số học giữa scalar và vector**, không phải hướng dẫn chi tiết mọi toán tử vector–vector, bộ lọc so sánh hay aggregation.

## 1. Kiểu dữ liệu: scalar và instant vector

PromQL có các kiểu biểu thức chính:

| Kiểu | Nội dung | Ví dụ | Dùng trực tiếp với scalar trong phép số học? |
| --- | --- | --- | --- |
| **Scalar** | Một giá trị số thực, không có bộ nhãn | `42`, `0.5`, `time()` | Có |
| **Instant vector** | Tập series; mỗi series có tối đa một sample tại thời điểm đánh giá | `up`, `node_memory_MemAvailable_bytes`, `rate(http_requests_total[5m])` | Có |
| **Range vector** | Mỗi series có nhiều sample trong một cửa sổ thời gian | `http_requests_total[5m]` | **Không trực tiếp**; phải dùng hàm phù hợp |
| **String** | Giá trị chuỗi dùng ở các ngữ cảnh hạn chế | `"hello"` | Không |

Trong PromQL hiện đại, **mẫu bên trong instant vector** có thể là **float** hoặc **native histogram**. Đây là điểm quan trọng khi toán tử được sử dụng: các phép số học thông thường hoạt động đầy đủ với float samples, nhưng có quy tắc giới hạn đối với native histograms.

Một **scalar literal**:

```promql
2
```

trả về một scalar mang giá trị 2, không phải time series có nhãn.

Một **instant vector selector**:

```promql
up{job="spring-checkout"}
```

có thể trả về:

```text
up{job="spring-checkout",instance="app-a:8081"} 1
up{job="spring-checkout",instance="app-b:8081"} 0
up{job="spring-checkout",instance="app-c:8081"} 1
```

Đây là **bảng giá trị giả định tại cùng một thời điểm đánh giá**, không phải raw exposition file. Prometheus đã gắn nhãn `job` và `instance` khi scrape. Có ba series và mỗi series hiện có một float sample.

### 1.1. Hàm `vector()` không biến một số thành scalar

Ví dụ:

```promql
vector(2)
```

trả một **instant vector gồm một phần tử** có giá trị 2 và tập nhãn rỗng. Nó **khác kiểu dữ liệu** với `2`, vốn là scalar.

Điều này rất quan trọng:

```promql
up + 2
```

là phép vector–scalar, có thể cộng 2 vào từng series của `up`.

Nhưng:

```promql
up + vector(2)
```

là phép **vector–vector**, phải có các phần tử phù hợp theo quy tắc matching labels. Với các series `up` mang nhãn `job`/`instance`, một phần tử `vector(2)` có tập nhãn rỗng thường **không match**, dẫn tới kết quả rỗng. Không được nghĩ `vector(2)` chỉ là cách viết dài hơn của scalar `2`.

Nếu thực sự cần chuyển một instant vector một phần tử thành scalar, PromQL có `scalar(v)`. Hàm này chỉ trả giá trị float khi đầu vào đúng một float sample; các trường hợp khác có thể cho `NaN`. Không dùng `scalar()` để xóa toàn bộ các nhãn của hàng nghìn series một cách tùy tiện.

### 1.2. Range vector phải được chuyển thành instant vector trước

Sai kiểu toán hạng:

```promql
http_requests_total[5m] * 60
```

`http_requests_total[5m]` là range vector; phép toán scalar–vector ở đây không nhận range vector trực tiếp, vì có cả một tập sample theo thời gian cho mỗi series.

Cách phù hợp khi muốn đổi **tốc độ requests/giây sang requests/phút**:

```promql
rate(http_requests_total[5m]) * 60
```

Hàm `rate()` nhận range vector và trả **instant vector** tốc độ trung bình mỗi giây. Sau đó `* 60` áp dụng được cho từng series.

Nếu muốn lấy giá trị mới nhất trong khoảng thời gian, có thể dùng `last_over_time(metric[5m])`; hãy nhớ ý nghĩa của nó khác `rate()`.

## 2. Quy tắc tính giữa instant vector và scalar

Với instant vector `v` và scalar `s`:

```text
v <operator> s
s <operator> v
```

PromQL đánh giá mỗi sample đang hiện hữu trong vector:

```text
v = {
  {instance="a",job="api"} -> 4
  {instance="b",job="api"} -> 9
}

v * 3  = {
  {instance="a",job="api"} -> 12
  {instance="b",job="api"} -> 27
}
```

Điểm cần ghi nhớ:

- **Scalar áp dụng cho từng phần tử**: không cần ghép nhãn với scalar, không có `on(...)` hoặc `ignoring(...)`.
- **Không tạo thêm series** cho các mẫu float thông thường. Nếu input có N phần tử thì output có N phần tử, trừ khi có sample không hợp lệ với toán tử cụ thể (đặc biệt native histogram).
- **Giữ các nhãn thường của series**, như `job`, `instance`, `service`. Theo tài liệu Prometheus hiện hành, các phép toán số học nhị phân có vector **bỏ tên metric `__name__`** trong kết quả.
- **Không làm thay đổi sample gốc** trong TSDB. Một query chỉ tạo kết quả tính toán tại thời điểm đánh giá; muốn ghi series mới cần recording rule riêng.
- **Vector rỗng vẫn rỗng**: không có phần tử để tính, dù số scalar là 0, 1, 100 hay -1.
- **Không tự thêm sample tại timestamp thiếu**: một phép `+ 100` không chữa được exporter đang mất dữ liệu.

### 2.1. Nhìn bằng bảng trước và sau

Giả sử có input:

| Nhãn | Giá trị |
| --- | ---: |
| `{job="api",instance="a"}` | 4 |
| `{job="api",instance="b"}` | 9 |
| `{job="api",instance="c"}` | 0 |

Kết quả theo từng phần tử:

| Biểu thức | Instance a | Instance b | Instance c |
| --- | ---: | ---: | ---: |
| `v + 2` | 6 | 11 | 2 |
| `v - 2` | 2 | 7 | -2 |
| `v * 2` | 8 | 18 | 0 |
| `v / 2` | 2 | 4,5 | 0 |
| `v % 2` | 0 | 1 | 0 |
| `v ^ 2` | 16 | 81 | 0 |
| `10 - v` | 6 | 1 | 10 |
| `10 / v` | 2,5 | 1,111… | +Inf |

Các số chỉ minh họa **float sample** tại một lần đánh giá. Với `10 / v` khi `v=0`, phép số học theo IEEE 754 có thể tạo `+Inf`; không phải phép toán cho ra “No data”.

### 2.2. Vì sao tên metric bị bỏ?

Input:

```text
node_memory_MemAvailable_bytes{instance="node-a:9100",job="node"} 2147483648
```

Truy vấn:

```promql
node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

Kết quả khái niệm:

```text
{instance="node-a:9100",job="node"} 2
```

Theo quy tắc toán tử số học nhị phân, **`__name__` đã bị loại** nhưng `job` và `instance` vẫn còn. Lý do là giá trị sau phép toán không còn nhất thiết mang đúng tên và đơn vị của metric gốc. 2 ở đây là **GiB**, không phải bytes, nên gọi nó bằng tên `node_memory_MemAvailable_bytes` sẽ đánh lừa người đọc.

Trong một **recording rule**, ta có thể đặt lại một tên metric mới mô tả đúng đại lượng:

```yaml
groups:
  - name: unit-conversions
    rules:
      - record: node:memory_available_gib
        expr: node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

Đây là ví dụ rule để minh họa naming. Trước khi dùng thật cần bảo đảm `rule_files` được nạp và rule được kiểm tra bằng `promtool check rules`; việc ghi thêm series làm tăng ingest/cardinality và không nên tạo recording rules cho mọi phép đổi đơn vị nhỏ trên dashboard.

## 3. Sáu toán tử số học

Bảng dưới áp dụng cho cặp **scalar và float sample trong instant vector**:

| Toán tử | Vai trò | Ví dụ PromQL | Lưu ý |
| --- | --- | --- | --- |
| `+` | Cộng | `up + 2` | Tăng từng phần tử, không tạo series thiếu |
| `-` | Trừ | `metric - 5` hoặc `5 - metric` | **Có phụ thuộc thứ tự** |
| `*` | Nhân | `rate(http_requests_total[5m]) * 60` | Phù hợp chuyển đổi đơn vị |
| `/` | Chia | `bytes / 1048576` hoặc `100 / metric` | **Có phụ thuộc thứ tự** và có thể chia 0 |
| `%` | Phần dư số thực | `metric % 10` | Không phải hàm tính phần trăm |
| `^` | Lũy thừa | `metric ^ 2` hoặc `2 ^ metric` | **Có phụ thuộc thứ tự**, mức ưu tiên cao |

Phép toán áp dụng cho mỗi float sample theo **IEEE 754**, kể cả những kết quả đặc biệt như `NaN`, `+Inf` và `-Inf`. Không nên xem một kết quả không hữu hạn là metric khỏe hoặc làm tròn/tô màu âm thầm trên Grafana.

### 3.1. Cộng (`+`)

```promql
demo_queue_depth + 10
10 + demo_queue_depth
```

Nếu queue depth tại một instance bằng 5, cả hai trả 15 cho instance đó. Về mặt toán học trên float, phép cộng có tính giao hoán. Tuy nhiên, ý nghĩa vận hành rất quan trọng: cộng 10 vào queue depth chỉ hợp lệ khi bạn có một **offset được định nghĩa rõ** (ví dụ hiển thị chênh lệch đã hiệu chỉnh). Đây **không** phải cách “bù 10 đơn vị” để sửa hệ thống thiếu metric.

Khi vector rỗng:

```promql
nonexistent_metric_for_lab + 10
```

vẫn rỗng, không sinh một chuỗi với giá trị 10.

### 3.2. Trừ (`-`)

Hai biểu thức sau không tương đương:

```promql
demo_queue_depth - 10
10 - demo_queue_depth
```

Với giá trị 7, kết quả lần lượt là -3 và 3. Chọn chiều trừ theo câu hỏi:

- `observed - baseline`: mức chênh lệch so với chuẩn, dương khi vượt chuẩn.
- `budget - consumed`: phần ngân sách còn lại, âm khi dùng quá mức.

Ví dụ độ lệch mức backlog so với mốc 100:

```promql
checkout_queue_depth{service="checkout"} - 100
```

Giá trị âm có thể mang nghĩa “đang dưới mức tham chiếu”, chứ không phải metrics ứng dụng bị âm. Trong trường hợp người nhận dashboard cần số lượng còn lại tối thiểu 0, cân nhắc hàm `clamp_min` trên vector đã tính, nhưng đừng làm mất dấu âm khi nó dùng để phát hiện quá ngưỡng.

### 3.3. Nhân (`*`)

Một ứng dụng rất phổ biến là **đổi đơn vị**.

Từ bytes sang bits:

```promql
process_resident_memory_bytes * 8
```

Từ tốc độ request/giây sang request/phút:

```promql
rate(http_requests_total{job="checkout"}[5m]) * 60
```

Nếu `rate` của hai instances lần lượt là 2,5 và 7,0 requests/s, kết quả là 150 và 420 requests/phút. Những nhãn phân biệt instance vẫn được giữ.

Nhân phần trăm:

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

Tuy nhiên giá trị trên phản ánh **phần trăm của một CPU core** nếu hiểu 1 core = 100%; với process đa luồng trên nhiều cores, kết quả **có thể vượt 100**. Không tự gọi biểu thức này là phần trăm tổng CPU của host nếu chưa chuẩn hóa theo số CPU hoặc định nghĩa metric cần đo.

### 3.4. Chia (`/`)

Từ bytes sang MiB:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

Từ bytes sang GiB:

```promql
node_memory_MemAvailable_bytes / (1024 ^ 3)
```

Lưu ý chọn **1024** cho MiB/GiB (nhị phân). Nếu cần MB/GB hệ thập phân, dùng `1000^2`/`1000^3`. Gắn đơn vị đúng trong tên recording rule và nhãn trục Grafana.

Với vector mẫu giá trị 4:

```promql
vector(4) / 2    # => một phần tử, giá trị 2
2 / vector(4)    # => một phần tử, giá trị 0.5
```

Thứ tự thay đổi ý nghĩa phép toán. Đặc biệt, `scalar / vector` **không** đồng nghĩa vector mỗi phần tử chia scalar.

### 3.5. Phần dư (`%`)

```promql
vector(17) % 5
```

trả một phần tử với giá trị 2. Đây là **remainder**, không phải toán tử percentage. Không dùng `requests_total % 100` để tính “% số request”. Với số thực và giá trị âm, phép tính tuân theo quy tắc phần dư của số thực, không nên mặc định là phép modulo toán học luôn không âm.

Trong quản trị metrics, `%` ít gặp hơn `*` và `/`. Một tình huống hợp lý có thể là phân tích chỉ số vòng lặp/counter ở lab, nhưng nếu một Counter thực đã reset, phần dư trực tiếp có thể đánh lừa vì nó không thể hiện tốc độ hoặc số sự kiện trong cửa sổ.

### 3.6. Lũy thừa (`^`)

```promql
vector(3) ^ 2  # => 9
2 ^ vector(3)  # => 8
```

Toán tử `^` dùng cho lũy thừa chứ không phải XOR. Nó có mức ưu tiên cao hơn nhân/chia/cộng/trừ. Khi làm đơn vị, `1024 ^ 3` là 1024³.

Một số số mũ có thể làm kết quả tăng rất lớn hoặc không hữu hạn. Không sử dụng lũy thừa tùy ý trên Counter lớn để tạo “điểm sức khỏe” mà không có định nghĩa rõ, bởi nó có thể làm các ngưỡng và dashboard mất ý nghĩa.

## 4. Thứ tự toán hạng và tính giao hoán

Với **float samples**, `+` và `*` có ý nghĩa số học gần như giao hoán (nhưng với floating-point có trường hợp đặc biệt/khác biệt làm tròn); `-`, `/`, `%` và `^` **không giao hoán**.

| Cặp biểu thức | Giá trị khi vector = 4 | Có giống nhau? |
| --- | --- | --- |
| `vector(4) + 3` và `3 + vector(4)` | 7 và 7 | Có trong ví dụ |
| `vector(4) * 3` và `3 * vector(4)` | 12 và 12 | Có trong ví dụ |
| `vector(4) - 3` và `3 - vector(4)` | 1 và -1 | Không |
| `vector(4) / 3` và `3 / vector(4)` | 1,333… và 0,75 | Không |
| `vector(4) % 3` và `3 % vector(4)` | 1 và 3 | Không |
| `vector(4) ^ 3` và `3 ^ vector(4)` | 64 và 81 | Không |

Cần đặc biệt cẩn trọng với `scalar / vector` khi vector có sample bằng 0 hoặc là native histogram: trường hợp float có thể ra `Inf`/`NaN`, còn native histogram sample ở vế phải **không hợp lệ** với phép chia này và sẽ bị loại khỏi kết quả.

## 5. Thứ tự ưu tiên, dấu ngoặc và dấu âm

Theo thứ tự ưu tiên của PromQL cho các toán tử số học nhị phân đang học:

1. `^`: lũy thừa.
2. `*`, `/`, `%`: nhân, chia, phần dư.
3. `+`, `-`: cộng, trừ.

Các toán tử cùng mức thông thường kết hợp từ trái sang phải; **`^` kết hợp từ phải sang trái**. Trong bảng ưu tiên toàn ngôn ngữ còn có toán tử `atan2` ở mức nhân/chia và các toán tử so sánh/tập hợp ở mức thấp hơn; chúng không phải sáu toán tử số học chính của bài.

Ví dụ:

```promql
vector(2) + 3 * 4       # => 14, không phải 20
(vector(2) + 3) * 4     # => 20

vector(16) / 2 * 4      # => 32
vector(16) / (2 * 4)    # => 2

2 ^ 3 ^ 2              # => 512, vì 2 ^ (3 ^ 2)
(2 ^ 3) ^ 2            # => 64
```

**Dấu trừ đơn ngôi** (`-metric`) khác với toán tử trừ nhị phân (`metric - 5`). Dấu trừ đơn ngôi đảo dấu mỗi sample; với native histogram còn có quy tắc riêng về histogram gauge và không nên tạo negative histogram làm đầu ra recording rule.

Để tránh lỗi, **đặt dấu ngoặc quanh mẫu số, tổng hợp, hàm hoặc đơn vị chuyển đổi**, chẳng hạn:

```promql
node_memory_MemAvailable_bytes / (1024 * 1024 * 1024)
```

thay vì một biểu thức dài có thể bị đọc sai ý định.

## 6. Nhãn được giữ, tên metric bị bỏ

Xét ba series đầu vào:

```text
demo_work_queue_depth{job="checkout",instance="a",queue="payment"} 8
demo_work_queue_depth{job="checkout",instance="b",queue="payment"} 4
demo_work_queue_depth{job="checkout",instance="a",queue="invoice"} 2
```

Truy vấn:

```promql
demo_work_queue_depth{job="checkout"} * 2
```

Kết quả khái niệm:

```text
{job="checkout",instance="a",queue="payment"} 16
{job="checkout",instance="b",queue="payment"} 8
{job="checkout",instance="a",queue="invoice"} 4
```

**Ba phần tử vẫn là ba phần tử**. Các nhãn `job`, `instance`, `queue` còn nguyên; chỉ tên metric gốc bị bỏ vì đây là biểu thức số học nhị phân có vector.

Những điều toán tử **không tự thực hiện**:

- Không gộp các instances cùng `job`. Muốn tổng hợp phải gọi `sum by(job)(...)` hoặc phép aggregation phù hợp.
- Không lọc các series theo giá trị; so sánh `>`, `<` là nhóm toán tử khác.
- Không gắn nhãn mới `unit="gib"` chỉ vì biểu thức chia 1024³.
- Không điền giá trị còn thiếu; nếu một series stale, nó không tự xuất hiện trở lại.
- Không viết kết quả vào TSDB nếu chỉ chạy instant/range query trên giao diện.

Khi dùng recording rule, tên output có thể được chọn rõ và nhất quán với đơn vị, ví dụ `node:memory_available_gib`. Nếu muốn thay đổi nhãn, cần các phép aggregation/relabeling hoặc cách xây rule phù hợp; bản thân nhân/chia scalar không làm đổi nhãn.

## 7. Scalar–vector khác vector–vector như thế nào?

Hãy đặt cùng một vector sample giả định:

```text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
```

**Scalar với instant vector:**

```promql
up{job="api"} + 2
```

Kết quả lần lượt 3 và 2. Không cần `on`, `ignoring`, `group_left` hay ghép nhãn.

**Vector với instant vector:**

```promql
up{job="api"} + vector(2)
```

Ở đây `vector(2)` là một vector có một phần tử không có nhãn. Với các phần tử `up` gắn `job` và `instance`, chúng không match theo nhãn mặc định, nên kết quả thường **rỗng**. Kết quả rỗng này khác hoàn toàn kết quả số 2 cho target down.

Khi có hai vectors, phải nghiên cứu quy tắc matching labels (`on`, `ignoring`, `group_left`, `group_right`) và cardinality. Đó là bài toán **vector–vector**, không phải nội dung cốt lõi của phép scalar–vector.

Lưu ý quan trọng: `sum(rate(errors_total[5m])) / sum(rate(requests_total[5m]))` không phải phép scalar–vector chỉ vì hai vế hiển thị một số. `sum(...)` trả **instant vector** (thường một phần tử không nhãn) nên đây là phép **vector–vector**. Sau khi tính tỷ lệ, biểu thức `* 100` ở cuối mới là phép **vector–scalar**.

## 8. Kết quả rỗng và giá trị zero khác nhau

### 8.1. Không có series không có nghĩa là bằng 0

```promql
checkout_queue_depth{queue="does-not-exist"} + 5
```

Khi selector không trả series, kết quả vẫn **vector rỗng**. Scalar 5 không tự tạo “một series queue” mới. Đây là điều kiện quan trọng khi dashboard hiển thị “No data” và khi một alert cần phân biệt **đã đo bằng 0** với **không thu thập được**.

Ví dụ so sánh:

| Input | Biểu thức | Output |
| --- | --- | --- |
| Có sample `queue=0` | `queue + 5` | Có sample bằng 5 |
| Có sample `queue=3` | `queue + 5` | Có sample bằng 8 |
| Không có sample `queue` | `queue + 5` | Vector rỗng |
| Không có sample `queue` | `queue * 0` | Vector rỗng |

Không dùng `metric * 0` như một cách khởi tạo mọi series thành zero. Nó chỉ tính những series **đã tồn tại trong instant vector**.

### 8.2. Một phép toán có thể tạo NaN/Inf, không phải “No data”

```promql
vector(1) / 0
vector(0) / 0
vector(-1) / 0
```

Đây là ba query riêng. Theo IEEE 754, chúng tạo các float sample `+Inf`, `NaN` và `-Inf` tương ứng. Cách Grafana vẽ chúng phụ thuộc phiên bản, panel, transformation và cấu hình, nên người trực ca không được xem một điểm trống/đứt quãng trên biểu đồ là bằng chứng hệ thống đã quay về 0.

Với phép chia theo một mẫu số thực có thể bằng 0, cần thiết kế câu hỏi nghiệp vụ cụ thể. Ví dụ tỷ lệ lỗi dựa trên tổng request bằng 0 là **undefined**; không được mặc định tỷ lệ lỗi bằng 0 mà không giải thích ngữ nghĩa “không có traffic”.

### 8.3. `or vector(0)` không phải một phép đổi đơn vị

```promql
sum(rate(http_requests_total[5m])) or vector(0)
```

Biểu thức này dùng toán tử tập hợp `or`, **không** phải phép toán số học scalar–vector. Trong một số tình huống nó tạo một zero series khi vế trái trống. Nhưng nó cũng có thể biến sự cố scrape hoặc lỗi instrumentation thành một số 0 trông hợp lệ.

Nếu mục tiêu là dashboard “request rate”, cân nhắc hiển thị rõ **No data**, quan sát riêng `up` và mức độ hiện diện của metric. Chỉ dùng fallback zero khi đã xác định chính xác ngữ nghĩa và có kiểm tra sức khỏe nguồn dữ liệu độc lập.

## 9. Native histogram: không phải sample nào cũng là float

Những ví dụ ở trên tập trung vào **float samples**. Tuy nhiên, một instant vector của Prometheus hiện đại có thể chứa **native histogram samples**, và lúc này các toán tử không còn có cùng quy tắc như đối với float.

Phân biệt:

- **Classic histogram:** tập time series `*_bucket`, `*_sum`, `*_count` chứa **float samples**. Những phép toán scalar–vector sẽ áp dụng trên các floats riêng lẻ như các Counter/Gauge thông thường.
- **Native histogram:** một phần tử instant vector có cấu trúc histogram gồm count, sum và buckets. Đó không phải một float thông thường có thể cộng tùy ý với hằng số.

### 9.1. Bảng hỗ trợ toán tử với native histogram

Gọi `h` là một **native histogram sample** và `s` là scalar:

| Phép toán | Hỗ trợ? | Kết quả |
| --- | --- | --- |
| `h * s` | **Có** | Nhân bucket populations, count và sum với scalar |
| `s * h` | **Có** | Tác động tương ứng lên histogram |
| `h / s` | **Có** | Chia bucket populations, count và sum cho scalar |
| `s / h` | **Không** | Phần tử histogram bị loại và có info-level annotation |
| `h + s` / `s + h` | **Không** | Phần tử histogram bị loại |
| `h - s` / `s - h` | **Không** | Phần tử histogram bị loại |
| `h % s` / `s % h` | **Không** | Phần tử histogram bị loại |
| `h ^ s` / `s ^ h` | **Không** | Phần tử histogram bị loại |

Một toán tử không hỗ trợ loại sample đó **không nhất thiết gây lỗi toàn bộ truy vấn**. Phần tử tương ứng có thể bị bỏ khỏi instant vector, kèm annotation mức info. Nếu vector trộn float và native histogram, sau `+ 1` những float samples vẫn được xử lý, trong khi histogram samples có thể biến mất.

Ví dụ khái niệm:

```text
Input instant vector:
  {instance="a"} -> float(4)
  {instance="b"} -> native_histogram(...)

Input + 1:
  {instance="a"} -> float(5)
  # instance=b bị loại vì không hỗ trợ histogram + scalar
```

Khi query không đủ số series mong đợi, hãy kiểm tra sample type và thông tin **warnings/infos** trong API response, không mặc định lỗi service discovery hoặc relabeling.

### 9.2. Nhân histogram không đồng nghĩa đổi trục thời lượng

Với native histogram, `h * 2` nhân **số quan sát trong buckets, count và sum**; không có nghĩa các ranh giới bucket và từng giá trị thời lượng đã được đổi từ giây sang mili giây.

Vì thế, không dùng:

```promql
http_request_duration_seconds * 1000
```

để tuyên bố đã chuyển toàn bộ native histogram từ seconds sang milliseconds. Nếu cần **thời lượng trung bình** dạng float rồi đổi sang milliseconds, có thể dùng:

```promql
histogram_avg(rate(http_request_duration_seconds[5m])) * 1000
```

Biểu thức này chỉ phù hợp khi metric chứa **native histogram counter samples** và phiên bản Prometheus hỗ trợ các hàm tương ứng. Sau `histogram_avg(...)`, output là các **float samples**; `* 1000` lúc này mới là phép chuyển đơn vị của giá trị trung bình.

### 9.3. Scalar âm và chia cho 0

- `h / 0` là phép có định nghĩa, nhưng trả một histogram bất thường với các giá trị `Inf`/`NaN` theo quy tắc của PromQL, không phải kết quả hữu ích để diễn giải trên dashboard.
- Khi `h * s` hoặc `h / s` với `s` âm, histogram kết quả được coi là **gauge histogram**.
- Dấu trừ đơn ngôi `-h` đảo dấu các thành phần và tạo gauge histogram; những histogram có bucket populations/count âm chỉ nên dùng làm kết quả trung gian, không nên ghi trực tiếp thành recording rule.

**Nguyên tắc:** Xác định **kiểu sample thực** trước khi áp dụng phép số học. Tên metric kết thúc bằng `_seconds` không tự chứng minh series chứa float hay native histogram.

## 10. Zero, NaN, Inf và độ chính xác số học

PromQL áp dụng các quy tắc floating point **IEEE 754** khi toán tử làm việc với floats và scalar. Một số phép toán hợp lệ về cú pháp nhưng không có ý nghĩa nghiệp vụ.

| Biểu thức | Kết quả mẫu | Diễn giải |
| --- | --- | --- |
| `vector(6) / 2` | 3 | Chia bình thường |
| `vector(1) / 0` | `+Inf` | Chia số dương cho zero |
| `vector(-1) / 0` | `-Inf` | Chia số âm cho zero |
| `vector(0) / 0` | `NaN` | `0/0` không xác định |
| `vector(5) * 0` | 0 | Có phần tử float nên kết quả là sample zero |
| `vector(0) + 3` | 3 | Cộng một giá trị zero thực |
| `vector(2) ^ 0.5` | xấp xỉ 1,414 | Lũy thừa tạo số thực |

### 10.1. Khi mẫu số là 0

Xét tỷ lệ HTTP lỗi:

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
* 100
```

Phần phép chia đầu là **vector–vector**, rồi `* 100` ở cuối là **vector–scalar**. Nếu không có request, giá trị của tử/mẫu có thể bằng 0 hoặc các vector có thể rỗng. Trường hợp `0/0` cho `NaN`; input vector rỗng có thể cho output rỗng. Hai tình huống cần xử lý khác nhau.

Để tránh dashboard hiển thị “0% lỗi” trong khi không có traffic, thường nên trình bày riêng **request rate và metric presence/`up`**. Không lặng lẽ điền 0 vì nguồn thu thập hỏng.

### 10.2. `clamp_min` không tự động giải quyết đúng nghiệp vụ

Một cách tránh zero ở mẫu số:

```promql
some_vector / clamp_min(other_vector, 1)
```

là **vector–vector**, không phải scalar–vector. Nó ép mẫu số nhỏ hơn 1 lên 1, có thể làm méo công thức với dữ liệu tốc độ nhỏ hoặc một tỷ lệ thực tế. Chỉ dùng khi chính sách nghiệp vụ thực sự cho phép mẫu số tối thiểu 1.

Tương tự, `metric + 1` không phải cách chuẩn để “tránh 0” cho mọi công thức. Việc cộng một hằng số mang ý nghĩa tính toán khác hẳn việc sửa nguồn metrics.

## 11. Những công thức vận hành thường gặp

### 11.1. Bytes sang GiB

```promql
node_filesystem_avail_bytes{
  job="node",
  mountpoint="/",
  fstype!~"tmpfs|overlay"
} / (1024 ^ 3)
```

Output vẫn có nhãn `instance`, `device`, `mountpoint` nếu có trong input. Đây là mức trống **của từng filesystem**. Đừng cộng bừa các mount chồng lấp và gọi đó là tổng dung lượng độc lập.

`1024^3` biểu thị GiB; nếu muốn GB theo hệ thập phân, chia `1000^3`. Ghi chính xác units trong Grafana và tên recording rule.

### 11.2. Từ requests/giây sang requests/phút

```promql
rate(http_requests_total{job="checkout"}[5m]) * 60
```

Nếu `rate` ở instances A và B lần lượt là 8 và 12 requests/s, kết quả là 480 và 720 requests/phút, còn tách theo instance. Nếu cần tổng service:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
) * 60
```

**`rate` trước `sum`** giúp xử lý counter reset của từng instance chính xác hơn. `rate(...[5m])` cho tốc độ mỗi giây ước tính trong cửa sổ 5 phút, không phải tổng số request xảy ra chính xác trong một phút.

### 11.3. Tỷ lệ phần trăm: scalar chỉ nằm ở bước cuối

```promql
100 * (
  node_filesystem_avail_bytes{mountpoint="/"}
  /
  node_filesystem_size_bytes{mountpoint="/"}
)
```

Hai phép toán khác nhau:

- `avail / size` là **vector–vector**: cần các series match theo labels. Nếu không match, kết quả có thể rỗng.
- `100 * (...)` là **scalar–vector**, áp dụng trực tiếp cho mỗi kết quả có mặt.

Nếu nhãn của tử và mẫu khác nhau, cần xem `on(...)`/`ignoring(...)` trong bài vector matching, thay vì tưởng `*100` sẽ sửa được mismatch.

### 11.4. Gauge tỷ lệ từ 0 đến 1 sang phần trăm

```promql
cache_hit_ratio * 100
```

Một mẫu 0,95 thành 95. Nếu metric đã có giá trị 95 biểu thị 95%, nhân tiếp 100 sẽ sai. Cần kiểm tra HELP/type và cách exporter định nghĩa đơn vị.

### 11.5. Khoảng chênh so với chuẩn

```promql
checkout_queue_depth{service="checkout"} - 100
```

Biểu thức cho độ lệch queue depth so với mốc 100, dương khi vượt chuẩn, âm khi dưới chuẩn. Đây là phép số học. Nếu muốn **chọn những series vượt ngưỡng**:

```promql
checkout_queue_depth{service="checkout"} > 100
```

`>` là **toán tử so sánh**, không phải phép số học. Mặc định nó lọc các series không đạt điều kiện, còn các series còn lại giữ **giá trị sample gốc** (trừ khi dùng `bool`). Chỉ dùng phép trừ `-100` khi cần giá trị chênh lệch, không thay phép so sánh chỉ vì cả hai biểu thức có một số.

### 11.6. Độ cũ của một sample

`time()` trả scalar là thời gian đánh giá tính bằng giây Unix. `timestamp(metric)` trả instant vector floats chứa thời điểm mẫu tương ứng.

```promql
time() - timestamp(up{job="node"})
```

Biểu thức là scalar–vector và cho **độ tuổi sample `up` được chọn**, tính bằng giây.

Hạn chế cần nhớ:

- `up` phản ánh scrape, không phải thời điểm dữ liệu nghiệp vụ upstream cập nhật.
- Nếu series biến mất khỏi instant vector vì bị gỡ target/stale, biểu thức cũng rỗng; nó không thể báo tuổi “vô hạn” của một series không tồn tại.
- Nếu cần độ mới của dữ liệu ứng dụng, hãy instrument một Gauge timestamp nguồn như `last_success_timestamp_seconds` rồi tính `time() - last_success_timestamp_seconds`, đồng thời kiểm tra scrape health.

### 11.7. CPU: nhân 100 không tự là % CPU host

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

Biểu thức có thể diễn giải theo phần trăm **một CPU core** khi giá trị 1 tương ứng một core dùng đầy trong mỗi giây. Process đa luồng trên nhiều cores có thể cho giá trị lớn hơn 100. Muốn “% tổng CPU của host/container”, cần rõ mẫu số và định nghĩa quota/số cores phù hợp. Không tự gọi biểu thức trên là CPU utilization của toàn host.

### 11.8. Tối giản `up` thành chỉ báo 0/100

```promql
up{job="checkout"} * 100
```

Đưa `up=1` thành 100 và `up=0` thành 0 cho từng target đang hiện diện. **Đây không phải phần trăm uptime theo thời gian.** Nếu target bị gỡ khỏi service discovery, output vẫn rỗng. Muốn tỷ lệ thời gian khỏe trong cửa sổ, cần dữ liệu theo thời gian, ví dụ `avg_over_time(up[1h]) * 100` và chính sách xử lý missing samples rõ ràng.

## 12. Recording rules, alerting rules và Grafana

### 12.1. Recording rule đặt tên đúng sau chuyển đổi

```yaml
groups:
  - name: unit-conversions
    interval: 30s
    rules:
      - record: instance:resident_memory_mib
        expr: process_resident_memory_bytes / (1024 * 1024)

      - record: instance:http_requests_per_minute:rate5m
        expr: rate(http_requests_total[5m]) * 60
```

Tên metric đầu ra do `record` khai báo. Dù biểu thức số học bỏ `__name__` của vector gốc, recording rule sẽ tạo một tên mới. Nó lưu **các samples mới trong TSDB** mỗi lần rule được đánh giá, có chi phí lưu trữ và cardinality.

Không cần recording rule cho mọi phép chuyển đổi đơn giản; nhiều phép toán dạng chia MiB/GiB có thể thực hiện ở dashboard. Chọn recording rules cho truy vấn lặp lại nhiều lần, tốn tài nguyên hoặc cần hợp đồng chia sẻ giữa các hệ thống.

### 12.2. Alerting rule không thể coi vector rỗng là an toàn

```yaml
groups:
  - name: checkout-capacity
    rules:
      - alert: CheckoutQueueAboveThreshold
        expr: checkout_queue_depth{service="checkout"} > 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Queue {{ $labels.queue }} vượt 100"
```

`>` là phép **so sánh**, không phải số học. Có thể viết `(checkout_queue_depth - 100) > 0` khi muốn dùng độ lệch, nhưng biểu thức ban đầu trực quan hơn.

Nếu metric đầu vào biến mất, cả hai biểu thức có thể trả vector rỗng: alert thiếu phần tử để đánh giá. Một cảnh báo **mất target hoặc thiếu metric** cần được thiết kế riêng; không dùng `+ 0` hay `* 1` như một cách sửa dữ liệu.

### 12.3. Grafana range query vẫn dùng phép scalar–vector theo từng step

Grafana gọi Prometheus range query để vẽ nhiều thời điểm. Mỗi step được đánh giá như một instant query tại timestamp đó, nên:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

được tính ở từng step, không phải xử lý cả cửa sổ một lần. Chọn unit **MiB** cho trục panel. Grafana cũng có tùy chọn units/transformations để đổi cách hiển thị; quyết định có chuyển đổi bằng PromQL hay UI tùy khả năng chia sẻ biểu thức và nhu cầu ghi recording rules.

## 13. Lab không cần exporter: kiểm chứng bằng `vector()`

Bạn chỉ cần một Prometheus server có thể truy vấn (không cần ứng dụng đang xuất metrics) và mở Prometheus expression browser hoặc dùng HTTP API `/api/v1/query`.

### 13.1. Scalar khác vector

Chạy từng biểu thức riêng:

```promql
2
vector(2)
scalar(vector(2))
vector(2) + 3
```

Kết quả mong đợi:

| Biểu thức | Kiểu | Giá trị |
| --- | --- | --- |
| `2` | Scalar | 2 |
| `vector(2)` | Instant vector một phần tử | 2 |
| `scalar(vector(2))` | Scalar | 2 |
| `vector(2) + 3` | Instant vector một phần tử | 5 |

Chỉ nhìn một số trên panel chưa đủ phân biệt scalar và vector. Nếu cần, xem `data.resultType` trong HTTP API.

### 13.2. Sáu phép toán và chiều toán hạng

Chạy **mỗi dòng như một query độc lập**:

```promql
vector(8) + 3
vector(8) - 3
3 - vector(8)
vector(8) * 3
3 * vector(8)
vector(8) / 4
4 / vector(8)
vector(8) % 3
vector(8) ^ 2
2 ^ vector(8)
```

Đáp án theo thứ tự: **11, 5, -5, 24, 24, 2, 0,5, 2, 64, 256**. Tất cả các kết quả này đều là instant vectors một phần tử mang tập nhãn rỗng.

Lũy thừa ở hai chiều cho kết quả khác nhau vì `8^2 = 64` còn `2^8 = 256`.

### 13.3. Ưu tiên toán tử và ngoặc

```promql
vector(2) + 3 * 4
(vector(2) + 3) * 4
vector(16) / 2 * 4
vector(16) / (2 * 4)
2 ^ 3 ^ 2
(2 ^ 3) ^ 2
```

Đáp án: 14, 20, 32, 2, **scalar** 512 và **scalar** 64. Hai biểu thức cuối không có vector nên kiểu kết quả là scalar.

### 13.4. Zero, Inf, NaN và vector rỗng

```promql
vector(1) / 0
vector(0) / 0
vector(-1) / 0
vector(0) * 100
nonexistent_metric_for_promql_lab * 100
```

Kết quả:

- `vector(1) / 0`: một sample `+Inf`.
- `vector(0) / 0`: một sample `NaN`.
- `vector(-1) / 0`: một sample `-Inf`.
- `vector(0) * 100`: **một sample bằng 0 thật**.
- Metric không tồn tại nhân 100: **vector rỗng**, nếu tên metric đó thật sự chưa xuất hiện trong môi trường của bạn.

Nếu Prometheus vô tình có một metric trùng tên ví dụ, hãy đổi sang một tên khác chưa tồn tại.

### 13.5. Kiểm chứng kiểu kết quả bằng HTTP API

Với Prometheus tại cổng 9090:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(8) * 3'
```

Response JSON có `data.resultType` bằng `"vector"` và một phần tử `data.result[0].value` mang giá trị chuỗi `"24"`. Timestamp phụ thuộc thời điểm query. Với `2 ^ 3`, `resultType` là `"scalar"`.

Lệnh chỉ **truy vấn dữ liệu**; không khởi động scrape mới, không ghi kết quả query vào TSDB.

### 13.6. Thử trên Prometheus thật

Khi có target được scrape:

```promql
up
up * 100
up + 10
10 - up
```

Quan sát số phần tử, nhãn còn lại và giá trị. Đừng gọi `up * 100` là uptime percentage theo thời gian.

Tiếp tục:

```promql
process_resident_memory_bytes
process_resident_memory_bytes / (1024 * 1024)
```

So sánh theo cùng `instance`: số MiB bằng bytes chia 1.048.576. Nếu đầu vào rỗng, hãy kiểm tra metric name, job và scrape health trước, không sửa bằng `+0`.

## 14. Bài tập tính tay theo nhãn

Giả sử một instant vector có dữ liệu:

```text
demo_queue_depth{env="prod",instance="api-a"} 2
demo_queue_depth{env="prod",instance="api-b"} 5
demo_queue_depth{env="prod",instance="api-c"} 0
```

Hãy tính trước khi xem đáp án:

| Phép toán | Instance a | Instance b | Instance c |
| --- | ---: | ---: | ---: |
| `demo_queue_depth * 4` | ? | ? | ? |
| `demo_queue_depth + 10` | ? | ? | ? |
| `10 - demo_queue_depth` | ? | ? | ? |
| `demo_queue_depth / 2` | ? | ? | ? |
| `10 / demo_queue_depth` | ? | ? | ? |
| `demo_queue_depth % 2` | ? | ? | ? |
| `demo_queue_depth ^ 2` | ? | ? | ? |
| `demo_queue_depth * 0` | ? | ? | ? |

**Đáp án:**

| Phép toán | A | B | C |
| --- | ---: | ---: | ---: |
| `* 4` | 8 | 20 | 0 |
| `+ 10` | 12 | 15 | 10 |
| `10 -` | 8 | 5 | 10 |
| `/ 2` | 1 | 2,5 | 0 |
| `10 /` | 5 | 2 | +Inf |
| `% 2` | 0 | 1 | 0 |
| `^ 2` | 4 | 25 | 0 |
| `* 0` | 0 | 0 | 0 |

Mỗi kết quả số học là instant vector **ba phần tử** giữ nhãn `env`, `instance` nhưng bỏ tên metric. Nếu C đã stale hoặc bị gỡ khỏi discovery, không được lấy mẫu 0 lịch sử của C làm đầu vào hiện tại: kết quả lúc đó có thể chỉ còn A/B.

Một biểu thức khác:

```promql
absent(demo_queue_depth{instance="api-z"})
```

trả vector chứa sample 1 khi selector cho `api-z` rỗng. Đây là **hàm kiểm tra sự vắng mặt**, không phải phép số học với scalar; nhãn kết quả do ngữ nghĩa hàm quyết định.

## 15. Những lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `metric[5m] * 60` báo lỗi kiểu | Vế trái là range vector | Dùng `rate(metric[5m]) * 60` nếu cần tốc độ, hoặc hàm range thích hợp |
| `metric + vector(2)` không có kết quả | Đây là phép vector–vector phải match nhãn | Dùng `metric + 2` nếu muốn cộng scalar |
| `metric * 100` rỗng | Input selector trống/stale | Kiểm tra `metric`, `up`, discovery và nhãn |
| `metric * 0` không tạo “zero series” | Chỉ chuyển những samples đang hiện diện | Tách trường hợp thiếu metric và giá trị 0 |
| Query trả `NaN`/`Inf` | Chia cho zero hoặc phép toán không hữu hạn | Kiểm tra mẫu số và chính sách xử lý thiếu dữ liệu |
| `10 - metric` khác kỳ vọng | Đảo ngược chiều phép trừ | Định nghĩa rõ `baseline - observed` hay ngược lại |
| `metric / 1024 * 1024` không đổi đơn vị | `/` và `*` kết hợp trái sang phải | Dùng `metric / (1024 * 1024)` |
| `2 ^ 3 ^ 2` không bằng 64 | Lũy thừa kết hợp phải sang trái | Viết `(2 ^ 3) ^ 2` nếu muốn 64 |
| Output mất tên metric | Toán tử số học nhị phân bỏ `__name__` | Dùng tên output đúng trong recording rule |
| Một số series biến mất với `+ 1` | Có native histogram samples không hỗ trợ phép cộng scalar | Kiểm tra kiểu sample và info annotations |
| Nhân native histogram để đổi đơn vị không đúng | Phép `*` thay đổi count/buckets population, không chuyển bucket boundaries | Tính giá trị float phù hợp trước khi chuyển |
| Grafana “No data” hiện thành 0 | Dashboard fallback che nguồn thiếu | Xem raw query và cảnh báo metric presence |
| `rate(counter[5m]) * 60` có giá trị bất thường | Nhầm đơn vị/cửa sổ, counter reset, selector sai | Xem `rate` trước, HELP/TYPE, sample count |
| Alert mất firing khi metric biến mất | Vector đầu vào rỗng, không sinh alert element | Cảnh báo missing metric/target riêng |
| Chia 1000 thay vì 1024 | Nhầm MB với MiB | Xác định đơn vị và ghi vào panel/rule |

### Runbook kiểm tra theo thứ tự

1. **Chạy đầu vào trần** trước khi thêm scalar: `up`, `rate(http_requests_total[5m])` hoặc metric Gauge tương ứng.
2. **Kiểm tra kiểu**: scalar, instant vector hay range vector? Trong vector có float hay native histogram?
3. **So sánh cùng timestamp**: tránh nhầm hai instant queries ở hai thời điểm khác nhau, khi target có thể stale hoặc đổi nhãn.
4. **Xem số series và nhãn**: phần tử nào đang có, tên metric có bị bỏ do arithmetic không; có dùng `vector(n)` thay vì scalar `n` nhầm?
5. **Kiểm tra ưu tiên và đơn vị**: đặt ngoặc, xác định bytes/MiB/GiB, requests/s/requests/min, ratio/%.
6. **Đọc NaN/Inf/empty đúng**: zero mẫu số hay mất series? Đừng dùng panel transformation để che giấu.
7. **Truy về nguồn**: target `up`, service discovery, exporter, scrape interval, recording rule và TSDB.

## 16. Tình huống vận hành và đáp án

### Tình huống A — Chia bytes để đổi MiB nhưng kết quả không đổi

```promql
process_resident_memory_bytes / 1024 * 1024
```

**Phân tích:** `/` và `*` cùng ưu tiên, đánh giá trái sang phải; chia rồi nhân trả lại giá trị cũ (trong sai số float). Cần viết:

```promql
process_resident_memory_bytes / (1024 * 1024)
```

### Tình huống B — Cộng một số vào từng host nhưng vector rỗng

```promql
node_memory_MemAvailable_bytes + vector(1000)
```

`vector(1000)` là vector một phần tử không nhãn, nên cần vector matching với series khác; nó không phải scalar. Nếu yêu cầu là cộng 1000 bytes vào từng phần tử:

```promql
node_memory_MemAvailable_bytes + 1000
```

Tuy nhiên, phải kiểm tra **lý do nghiệp vụ** của việc cộng 1000 bytes; điều đó không tự chữa số liệu nguồn bị thiếu.

### Tình huống C — Không có traffic nhưng tỷ lệ lỗi bất thường

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
* 100
```

Đây không phải toàn bộ phép scalar–vector. Khi không có traffic, mẫu số có thể zero hoặc thiếu series; phép chia có thể cho NaN hoặc vector rỗng. Thêm panel hiển thị traffic và scrape health, không lặng lẽ đổi NaN thành 0%.

### Tình huống D — `up * 100` bị hiểu nhầm là availability

```promql
up{job="checkout"} * 100
```

Đây là trạng thái scrape tức thời 0/100 **cho những target đang được biết đến**, không phải availability của service theo tuần/tháng. Nó không phát hiện các target đã biến mất khỏi service discovery.

### Tình huống E — Native histogram biến mất sau `+ 1`

Một ứng dụng nâng cấp instrumentation sang native histogram. Query `metric + 1` có ít series hơn input.

**Phân tích:** thêm scalar vào native histogram sample không hợp lệ; các phần tử ấy bị loại, có info-level annotation, trong khi float samples có thể vẫn được xử lý. Hãy kiểm tra sample type và chọn hàm chuyển thành float hoặc toán tử tương thích.

## 17. Checklist trước khi dùng scalar–vector trong production

- [ ] Đã xác định input là **instant vector**, không phải range vector; scalar khác `vector(n)`.
- [ ] Scalar được chọn có ý nghĩa và **đơn vị** rõ ràng.
- [ ] Đã hiểu `+`, `-`, `*`, `/`, `%`, `^` và thứ tự toán hạng.
- [ ] Có ngoặc quanh mẫu số và công thức tổng hợp dễ nhầm ưu tiên.
- [ ] Không dùng `vector(n)` thay scalar `n` khi muốn xử lý tất cả series.
- [ ] Hiểu kết quả giữ các nhãn thường nhưng phép số học nhị phân **bỏ `__name__`**.
- [ ] Không kỳ vọng toán tử sinh series khi input rỗng hoặc sửa dữ liệu đã stale.
- [ ] Có chính sách diễn giải chia zero, `NaN`, `+Inf` và `-Inf`.
- [ ] Đã rà soát sample type native histogram và info annotations khi cần.
- [ ] Đổi đơn vị đúng: seconds, milliseconds, bytes, MiB/GiB hoặc ratio/%.
- [ ] Với Counter, chọn `rate`/`increase` phù hợp trước khi đổi đơn vị và tổng hợp.
- [ ] Đã kiểm tra input/output ở cùng thời điểm để so sánh labels, series count và sample values.
- [ ] Với Grafana, đơn vị panel phù hợp và “No data” không bị che bằng 0.
- [ ] Với recording rule, tên output phù hợp đơn vị và cân nhắc thêm chi phí TSDB.
- [ ] Với alerting rule, phân biệt điều kiện false, vector rỗng và scrape failure.
- [ ] Runbook ghi rõ công thức để người trực ca không nhầm giá trị được biến đổi với phép đo gốc.

## Tài liệu tham khảo

- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): toán tử số học, scalar/vector, native histogram, metric name và ưu tiên phép toán.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): scalar, instant/range vectors, float/native histogram samples và thời điểm đánh giá.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `vector()`, `scalar()`, `time()`, `timestamp()`, `rate()` và `histogram_avg()`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, kiểu result và annotations warnings/infos.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đơn vị, tên metric và labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): đặt tên các series được ghi sau tính toán.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): biểu thức, `for` và hành vi cảnh báo.
