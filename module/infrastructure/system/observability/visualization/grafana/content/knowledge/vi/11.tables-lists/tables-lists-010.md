# Kiểm tra thứ tự, mẫu số và đơn vị để tránh so sánh gây hiểu nhầm

## 1. Mục tiêu: một bảng đúng số liệu vẫn có thể dẫn đến quyết định sai

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học dùng Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Hệ thống quan sát có thể kết hợp **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Trong chương **Bảng và danh mục**, việc đọc một **Table panel** hoặc danh sách Top N không chỉ là xem hàng nào đứng đầu: người học phải biết **xếp theo tiêu chí nào, mẫu số nào đang được dùng và đơn vị của từng cột là gì**.

Một danh sách “Top 10 service lỗi nhất” có thể xếp hạng theo **số request lỗi**, **tỷ lệ lỗi**, **số log chứa từ error**, **p95 latency**, hoặc một điểm ưu tiên vận hành được tự định nghĩa. Các danh sách đó có thể cho thứ tự khác nhau hoàn toàn và dẫn tới quyết định trực ca khác nhau.

Sau bài học, người học có thể:

1. Phân biệt **thứ tự sắp xếp** (sorting), **thứ hạng** (ranking), **giới hạn Top N** và **thứ tự hiển thị** trong bảng Grafana.
2. Xác định **tử số, mẫu số, phạm vi lọc, cửa sổ thời gian** và ý nghĩa của các tỷ lệ phần trăm trước khi so sánh.
3. Chọn và kiểm chứng đơn vị **count, requests/s, %, ms/s, bytes/bits, CPU cores**; tránh so sánh những phép đo không cùng bản chất.
4. Đọc đúng kết quả từ **SQL, PromQL, LogQL** và danh sách trace từ Tempo; xử lý hàng thiếu, `null`, `No data`, duplicate rows và nhóm ít mẫu.
5. Thiết kế Table panel có **tên cột, sorting, value mappings, thresholds và data links** rõ ràng để hỗ trợ điều tra thay vì chỉ tạo bảng nhiều màu.

> Ví dụ dữ liệu và ngưỡng trong bài là minh họa, không phải số đo hoặc SLO thực tế. Tên menu Grafana và các transformations thay đổi theo phiên bản và datasource plugin. Luôn kiểm tra đầu ra trong **Explore** và **Inspect → Data/Query** khi có nghi ngờ.

## 2. Ví dụ: ba service, ba thứ hạng khác nhau

Giả sử trong cùng khoảng **30 phút**, cùng môi trường `prod`, chúng ta đếm các HTTP responses của ba service:

| Service | Tổng responses | Responses 5xx | Tỷ lệ 5xx |
| --- | ---: | ---: | ---: |
| checkout | 100 | 10 | 10% |
| catalog | 10.000 | 100 | 1% |
| preview | 4 | 2 | 50% |
| **Tổng** | **10.104** | **112** | **≈ 1,11%** |

Tất cả số liệu trên đều được giả định thu thập đầy đủ, không trùng, và mỗi response có đúng một mã HTTP. Tỷ lệ lỗi theo service là:

```text
error_rate_pct(service) = 100 × responses_5xx(service)
                                / all_responses(service)
```

Nếu xếp theo **số lỗi tuyệt đối** giảm dần: `catalog (100) → checkout (10) → preview (2)`. Nếu xếp theo **tỷ lệ lỗi** giảm dần: `preview (50%) → checkout (10%) → catalog (1%)`. Nếu xếp theo **tổng traffic** giảm dần: `catalog (10.000) → checkout (100) → preview (4)`.

**Không có thứ hạng nào tự động là “đúng nhất”**: cả ba đúng với ba câu hỏi khác nhau.

- Khi hỏi **service nào tạo nhiều request lỗi nhất**, nên xem số lỗi, kết hợp traffic và mức độ ảnh hưởng nghiệp vụ.
- Khi hỏi **service nào có xác suất response 5xx cao nhất**, xem tỷ lệ lỗi, nhưng chú ý `preview` chỉ có **4 responses** và dễ biến động mạnh.
- Khi hỏi **service nào mang nhiều tải nhất**, xem request count hoặc tốc độ trung bình theo một cửa sổ thống nhất.

Ví dụ này cho thấy **ranking không thể tách khỏi định nghĩa metric và mẫu số**. Không nên đặt tiêu đề chung chung `Worst services` khi bảng đang xếp theo một đại lượng cụ thể.

## 3. Sáu câu hỏi cần trả lời trước khi tin một bảng xếp hạng

| Câu hỏi kiểm tra | Cần biết gì? | Hậu quả khi bỏ qua |
| --- | --- | --- |
| **Đối tượng mỗi hàng là gì?** | Service, route, instance, region, tenant, trace hay log event? | Cộng hoặc so sánh những nhóm không tương đương |
| **Đang xếp theo chỉ số nào?** | `errors_5xx`, `error_rate_pct`, `p95_ms` hay `requests`? | “Đứng đầu” bị hiểu nhầm thành “nghiêm trọng nhất” |
| **Mẫu số là gì?** | Tất cả responses của service, của cả hệ thống hay một tập đã lọc? | Cùng số `10%` nhưng có ý nghĩa khác |
| **Khoảng thời gian nào?** | 5 phút gần nhất, 30 phút, một giờ, từ đầu ngày? | So `count/5m` với `count/1h` hoặc dùng dữ liệu cũ |
| **Đơn vị và thang đo gì?** | Count, requests/s, %, seconds, milliseconds, bytes/s? | Đọc `0,05` thành `0,05%` thay vì `5%`; đọc giây như mili giây |
| **Dữ liệu đầy đủ và đáng tin không?** | Có hàng trống, mất series, sampling, Top N, joins tạo trùng? | Xếp hạng sai vì thiếu đối tượng hoặc nhân đôi dữ liệu |

Trong sự cố, có thể ghi ngắn ở phần mô tả panel:

**“Top 10 services theo số HTTP 5xx responses, môi trường prod, trong khoảng thời gian dashboard chọn. Tỷ lệ 5xx = 5xx/tổng responses cùng service.”**

Một câu mô tả như vậy ngăn việc đội trực ca nhầm bảng tổng số lỗi với bảng tỷ lệ hoặc bảng chỉ có dữ liệu một subset.

## 4. Thứ tự sắp xếp: số, chuỗi, giảm dần và xử lý đồng hạng

### 4.1. Chọn đúng trường sort

Với dữ liệu mẫu ở phần 2:

| Sort key | Hướng | Service đứng đầu | Ý nghĩa |
| --- | --- | --- | --- |
| `errors_5xx` | Giảm dần | catalog | Số lỗi tuyệt đối nhiều nhất |
| `error_rate_pct` | Giảm dần | preview | Tỷ lệ 5xx cao nhất, mẫu rất ít |
| `requests` | Giảm dần | catalog | Lưu lượng lớn nhất trong khoảng |
| `service` | Tăng dần theo chữ | catalog | Chỉ thuận tiện tra cứu, không phải ranking sức khỏe |

Nên **thể hiện rõ cột được sắp xếp** trong Table và đặt tên panel đúng đại lượng. Thứ tự theo tên service không có ý nghĩa về mức nghiêm trọng. Sorting chỉ là phép sắp xếp kết quả, không tự định nghĩa một SLO.

### 4.2. Numeric sort khác lexicographic sort

Nếu số được trả dưới dạng **string** và hệ thống sắp theo từ điển, các giá trị `"100"`, `"20"` và `"3"` có thể được xếp thành một thứ tự không đúng theo số học. Ví dụ với thứ tự từ điển tăng dần, `"100"` có thể đứng trước `"20"`, còn với thứ tự numeric tăng dần phải là `3, 20, 100`.

**Khắc phục:** bảo đảm field thực sự có kiểu **numeric** trong query/DataFrame. Không chuyển `errors_5xx` thành chuỗi có ký tự `"100 requests"` từ SQL rồi kỳ vọng Table còn sorting theo số. Hãy giữ **giá trị số thô**, chọn **Unit** và format trong Grafana để hiển thị chữ/đơn vị.

### 4.3. Đồng hạng cần quy tắc ổn định

Nếu hai service cùng 10 lỗi, cơ sở dữ liệu có thể trả thứ tự khác nhau giữa các lần query khi chỉ có `ORDER BY errors_5xx DESC`. Một quy tắc ổn định là:

```sql
ORDER BY errors_5xx DESC, requests DESC, service ASC
```

Tức ưu tiên số lỗi, sau đó traffic lớn hơn, cuối cùng sắp tên. **Đây là cách ổn định thứ tự, không chứng minh rằng service có traffic lớn luôn nghiêm trọng hơn**. Nếu tổ chức có tiêu chí ảnh hưởng nghiệp vụ hoặc mức ưu tiên dịch vụ, phải định nghĩa riêng và ghi rõ.

### 4.4. Dữ liệu `NULL`, `NaN` và không có hàng

Một service `No data` **không phải service 0 lỗi**. Hãy xác định cách hiển thị và sắp các hàng không đủ mẫu, nhất là khi bảng dùng `Last`, `Mean` hoặc các kết quả đã được reduce. Hàng không tồn tại sau khi query filter khác với một hàng có `errors_5xx=0`. Không tự động đẩy đối tượng thiếu dữ liệu xuống cuối rồi hiểu chúng là “khỏe nhất”.

Trong PostgreSQL, hành vi `NULLS FIRST/LAST` có thể được chỉ định trong SQL nếu cần; còn sorting ở Table UI có thể xử lý null khác tùy phiên bản. Cần **kiểm tra dữ liệu thật và thứ tự trên UI**, không chỉ suy từ màu sắc.

## 5. Top N không đồng nghĩa xếp hạng trên toàn bộ dữ liệu

Một bảng `Top 10` là **tập đã bị giới hạn**, không nhất thiết đại diện toàn bộ hệ thống. Hãy phân biệt:

1. **Tổng hợp dữ liệu:** `GROUP BY service`, tính số lỗi/tổng traffic theo đúng phạm vi.
2. **Xếp hạng:** quyết định so theo `errors_5xx` hay `error_rate_pct`.
3. **Giới hạn:** `LIMIT 10` hoặc `topk(10, ...)` sau khi đã xác định đại lượng.
4. **Hiển thị:** Table UI có thể cho người xem bấm sort theo cột khác trên **mười hàng đã được trả về**.

Nếu truy vấn trả **Top 10 theo số lỗi**, sau đó người dùng bấm header `error_rate_pct` để sắp xếp, kết quả chỉ là **thứ tự tỷ lệ trong mười service đã lọt vào Top 10 theo số lỗi**. Đây **không phải Top 10 theo tỷ lệ lỗi trên tất cả service**.

```mermaid
flowchart LR
    A["Tập đầy đủ trong time range"] --> B["Tổng hợp đúng service và metric"]
    B --> C["Xếp hạng theo tiêu chí đã định"]
    C --> D["Lấy Top N"]
    D --> E["Table: sort/filter các hàng nhận được"]
    E --> F["Không được suy thành Top N theo tiêu chí khác"]
```

Đây là một nguồn hiểu nhầm phổ biến ở dashboard. Muốn chuyển từ “Top 10 theo số lỗi” sang “Top 10 theo tỷ lệ lỗi”, cần **thay tiêu chí ranking ở query/backend** (hoặc truy vấn đủ toàn bộ tập và xếp hạng có kiểm soát), không chỉ bấm sort trên mười hàng cũ.

### 5.1. Top N theo tỷ lệ cần điều kiện đủ mẫu

Tỷ lệ từ một service có **1 lỗi trên 1 request** là 100%; một service có **1.000 lỗi trên 10.000 requests** là 10%. Để ưu tiên điều tra, có thể xem cặp chỉ số:

- **Error rate (%)**: mức độ rủi ro trên mỗi response quan sát được.
- **Error count / traffic**: mức ảnh hưởng tuyệt đối và quy mô tập mẫu.

Nếu muốn loại nhóm quá ít mẫu khỏi một bảng “tỷ lệ lỗi đáng chú ý”, sử dụng một **ngưỡng số request tối thiểu có lý do**, ví dụ dữ liệu thử nghiệm chỉ xếp hạng những service có ít nhất 100 responses trong 30 phút. Đừng âm thầm loại chúng khỏi mọi báo cáo: nhóm ít mẫu vẫn có thể cực kỳ quan trọng về nghiệp vụ. Có thể đặt bảng “ít mẫu/không đủ dữ liệu” riêng.

## 6. Mẫu số: cùng là phần trăm nhưng trả lời những câu hỏi khác nhau

### 6.1. Tỷ lệ lỗi trong từng service

Với bảng mẫu:

```text
error_rate_checkout = 100 × 10 / 100    = 10%
error_rate_catalog  = 100 × 100 / 10000  = 1%
error_rate_preview  = 100 × 2 / 4        = 50%
```

**Mẫu số** là **toàn bộ responses của chính service đó** trong cùng 30 phút. Đây là cách trả lời câu hỏi “trong các responses của service này, bao nhiêu phần trăm là 5xx?”.

### 6.2. Tỷ trọng của từng service trong tổng số lỗi

Một cột khác có thể là:

```text
error_share_catalog = 100 × 100 / 112 ≈ 89,29%
error_share_checkout = 100 × 10 / 112 ≈ 8,93%
error_share_preview = 100 × 2 / 112 ≈ 1,79%
```

**Mẫu số** ở đây là **112 responses 5xx của cả ba service trong phạm vi quan sát**, không phải tổng responses của từng service. `catalog` có **tỷ lệ lỗi 1%** nhưng chiếm **gần 89,3% tổng số lỗi** vì traffic lớn.

| Service | Tỷ lệ lỗi trong service | Tỷ trọng trong tổng lỗi |
| --- | ---: | ---: |
| checkout | 10% | ≈ 8,93% |
| catalog | 1% | ≈ 89,29% |
| preview | 50% | ≈ 1,79% |

Hai cột đều là **%**, nhưng không so trực tiếp như cùng một phép đo. Tên nên ghi rõ **`Error rate (%)`** và **`Share of all 5xx (%)`**, không cùng đặt là `Error %`. Nếu chỉ truy vấn **Top 10**, tỷ trọng được tính sau khi cắt Top 10 sẽ là **tỷ trọng trong Top 10**, khác tỷ trọng của toàn bộ service. Phải tính mẫu số trên tập đúng **trước khi LIMIT** nếu cần tổng toàn hệ thống.

### 6.3. Mẫu số thay đổi khi lọc variables

Một dashboard có variable `$environment`, `$service`, `$region`. Khi người dùng đổi `environment=prod` sang `staging`, tử và mẫu cùng thay đổi. Nếu tử đã lọc `region=ap-southeast` nhưng mẫu dùng tất cả regions, kết quả không còn là tỷ lệ lỗi **trong region đó**. Tương tự, lọc status chỉ còn `2xx` và `5xx` sẽ khiến “tỷ lệ 5xx trong tập đã lọc” khác “tỷ lệ 5xx trên tất cả HTTP responses”.

**Quy tắc:** ghi rõ tập quan sát ở cả tử số và mẫu số, kiểm tra variables đã được nội suy đúng trong query, và dùng **Inspect → Query** để đối chiếu khi kết quả bất thường.

## 7. Tỷ lệ tổng hợp: không lấy trung bình đơn giản các tỷ lệ con

Giả sử trong hai khoảng thời gian của cùng service:

| Khoảng | Tổng responses | 5xx | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| 10:00–10:05 | 1 | 1 | 100% |
| 10:05–10:10 | 1.000 | 10 | 1% |

**Trung bình số học của hai tỷ lệ** là:

```text
(100% + 1%) / 2 = 50,5%
```

Nhưng tỷ lệ lỗi thật trên **toàn bộ 10 phút** là:

```text
100 × (1 + 10) / (1 + 1000) ≈ 1,10%
```

Chênh lệch rất lớn vì hai khoảng có **mẫu số 1 và 1.000**. Nếu một transformation của Grafana tính **Mean** của hai trường phần trăm đã tổng hợp trước đó, nó có thể **không** cho tỷ lệ lỗi toàn khoảng mong muốn.

Công thức đúng khi nhóm rời nhau và có cùng định nghĩa là:

```text
ratio_over_all = sum(numerators) / sum(denominators)
               = weighted mean of group ratios,
                 with weights proportional to denominators
```

Điều này cũng áp dụng khi gộp routes/regions/instances. **Không lấy trung bình p95 latency của từng nhóm để gọi là p95 latency toàn hệ thống**: percentile còn yêu cầu dữ liệu phân phối/histogram hoặc dữ liệu thô phù hợp để tổng hợp, không chỉ weighted mean của các p95.

### 7.1. Cảnh giác nghịch lý khi thay tập mẫu

Nếu vùng A và B có traffic, cơ cấu lỗi khác nhau và tỷ lệ traffic giữa hai vùng thay đổi, **tỷ lệ lỗi tổng có thể tăng** dù tỷ lệ trong từng vùng không tăng. Muốn phân tích nguyên nhân, cần giữ cả **số mẫu theo nhóm** lẫn tỷ lệ; không chỉ đọc một cột `error_rate_pct` sau khi gộp.

## 8. Đơn vị và thang số: bảng có thể đúng dữ liệu nhưng sai nhãn

| Đại lượng | Giá trị ví dụ | Đơn vị đúng | Bẫy thường gặp |
| --- | ---: | --- | --- |
| Tổng request trong 30 phút | 10.000 | **responses** (count) | Gắn `req/s` cho count toàn khoảng |
| Request rate | 120 | **requests/s** | Gọi là 120 requests trong 5 phút |
| Tỷ lệ lỗi dạng thập phân | 0,025 | **ratio 0–1**, tương đương 2,5% | Gắn unit phần trăm 0–100 mà không hiểu scale |
| Tỷ lệ lỗi đã nhân 100 | 2,5 | **% (0–100)** | Dùng unit nhân thêm 100 lần |
| Độ trễ | 0,25 | **seconds (s)**, tương đương 250 ms | Ghi 0,25 ms thay vì 250 ms |
| Dung lượng truyền | 8.000.000 | **bits/s** hoặc **bytes/s** tùy phép đo | Nhầm bit với byte (hệ số 8) |
| Dung lượng lưu trữ | 1.048.576 | **bytes** = 1 MiB | Nhầm MB thập phân và MiB nhị phân |
| CPU usage | 0,75 | **CPU cores** hoặc 75% của 1 core, tùy mẫu số | Gọi 0,75 cores là 0,75% CPU |
| Queue depth | 200 | **jobs đang chờ** | Trộn với jobs/s hoặc thời gian chờ |

### 8.1. `Percent (0–100)` và `Percent (0.0–1.0)`

Trong Grafana, có các cách định dạng phần trăm khác nhau tùy phiên bản:

- Nếu query trả `0.025` để biểu thị tỷ lệ 2,5%, chọn kiểu phần trăm dành cho dữ liệu **0–1** khi được hỗ trợ.
- Nếu query đã trả `2.5` bằng phép tính `100 * numerator/denominator`, chọn kiểu phần trăm **0–100**.

**Đừng nhân 100 hai lần.** Khi có nghi ngờ, xem **giá trị thô trong Inspect/Explore**, rồi so với số được render trên Table. Cũng cần kiểm tra **Decimals**: tỷ lệ `0,04%` bị làm tròn thành `0%` ở bảng 0 chữ số thập phân có thể che những lỗi nhỏ nhưng quan trọng.

### 8.2. Thời lượng và dung lượng không thể “đổi tên đơn vị” để sửa số

Nếu metric `request_duration_seconds` trả `0.25`, con số đó bằng **250 ms**. Khi trình bày ở ms, phải bảo đảm hệ thống **thực hiện đúng conversion** qua unit formatter hoặc phép toán query; không thay tiêu đề thành “ms” trong khi giá trị vẫn là 0,25.

Với data rate, phân biệt `bytes` (dung lượng) với `bytes/s` (thông lượng); phân biệt `bits/s` với `bytes/s`. Khi so dịch vụ, dùng **cùng hệ đơn vị, cùng time window và cùng cách aggregation**, nhất là nếu một datasource đo theo seconds còn datasource khác theo milliseconds.

### 8.3. CPU percentage có mẫu số cụ thể

Giả sử một container dùng `0,6 CPU cores`. Nếu CPU limit là 1 core, con số tương ứng **60% quota**; nếu limit là 2 cores, nó chỉ tương ứng **30% quota**. Không xếp hạng container theo “CPU utilization (%)” khi một phần số liệu chia cho quota còn phần khác chia cho node capacity. Hãy thể hiện rõ mẫu số và công thức, chẳng hạn `used_cores / cpu_limit_cores` hoặc một đại lượng phù hợp khác.

## 9. Cùng tên cột, khác cửa sổ thời gian: so sánh sai mà không thấy lỗi

Hai service có cột `errors_5xx` nhưng được tính trên các khoảng khác nhau:

- `service A` có **60 lỗi trong 5 phút**.
- `service B` có **100 lỗi trong 60 phút**.

Bảng sort giảm dần theo count sẽ đặt B lên trên, dù tốc độ trung bình của A là **12 lỗi/phút**, B là **khoảng 1,67 lỗi/phút**. Nếu câu hỏi là **“hiện tại nơi nào đang lỗi nhanh nhất?”**, count ở hai cửa sổ khác nhau không so được trực tiếp.

| Cách đo | A | B | Có thể so không? |
| --- | ---: | ---: | --- |
| Số lỗi trong các cửa sổ khác nhau | 60/5m | 100/60m | Không nên dùng như một ranking thống nhất |
| Lỗi trung bình mỗi phút trên các cửa sổ đó | 12/min | ≈ 1,67/min | Cùng đơn vị nhưng vẫn khác khoảng quan sát |
| Lỗi trong **cùng** 5 phút gần nhất | Cần query lại | Cần query lại | Đúng hơn cho ranking hiện tại |

**Trong Grafana:** dashboard time picker có thể là `Last 1 hour`, nhưng panel time override hoặc query dùng `[5m]`, `[1h]` có thể tạo phạm vi khác. Prometheus **Instant** tại thời điểm cuối và **Range** theo nhiều điểm cũng không cùng dạng kết quả. Khi so bảng cùng một cột, hãy ghi **“trong khoảng nào”, “thời điểm đánh giá nào”** và các biến `environment`, `region`, `service`.

Độ trễ ingest của Loki và Tempo cũng có thể khiến dữ liệu các phút mới nhất chưa hoàn thiện, ngay cả khi time picker giống nhau. Không kết luận service có “0 lỗi” nếu query thực ra không có mẫu mới.

## 10. Dùng SQL để tạo bảng xếp hạng có mẫu số và thứ tự rõ ràng

Giả sử datasource **PostgreSQL** có bảng sự kiện giả định `http_request_events`:

| Cột | Kiểu giả định | Ý nghĩa |
| --- | --- | --- |
| `event_time` | `timestamptz` | Thời điểm HTTP response hoàn tất |
| `environment` | `text` | Môi trường triển khai |
| `service` | `text` | Service xử lý |
| `status_code` | `integer` | Mã trạng thái HTTP |
| `duration_ms` | `double precision` | Độ trễ một response bằng ms |

Mỗi hàng là **một HTTP response duy nhất**. Với time range do Grafana chọn, đây là query **Top 10 theo số lỗi 5xx**, có cả mẫu số/tỷ lệ:

```sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS responses,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  responses,
  errors_5xx,
  ROUND(
    100.0 * errors_5xx / NULLIF(responses, 0),
    2
  ) AS error_rate_pct
FROM per_service
ORDER BY errors_5xx DESC, responses DESC, service ASC
LIMIT 10;
```

**Diễn giải đúng:**

- `responses` là **count trong time range được chọn**, không phải requests/s.
- `errors_5xx` là count của responses có status thuộc `500–599`.
- `error_rate_pct` là **tỷ lệ lỗi trong chính service**, theo thang **0–100**.
- `ORDER BY` xác định thứ hạng theo **số lỗi**, có quy tắc ổn định khi đồng hạng.
- `LIMIT 10` diễn ra **sau khi đã aggregate theo service**; tránh lấy 10 raw events trước khi `GROUP BY`.

Nếu câu hỏi thực sự là “Top 10 tỷ lệ lỗi”, cần thay `ORDER BY` để xếp theo `error_rate_pct DESC`, đồng thời nên cân nhắc ngưỡng đủ mẫu và cách hiển thị các service ít traffic. Không gọi cả hai bảng bằng một tên `Top 10 errors` nếu tiêu chí khác nhau.

### 10.1. Tính tỷ trọng trong tổng lỗi **trước khi giới hạn Top N**

Muốn thêm cột “service này tạo bao nhiêu % lỗi của **tất cả service trong prod**”, có thể dùng window function:

```sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS responses,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  responses,
  errors_5xx,
  ROUND(100.0 * errors_5xx / NULLIF(responses, 0), 2)
    AS error_rate_pct,
  ROUND(
    100.0 * errors_5xx
      / NULLIF(SUM(errors_5xx) OVER (), 0),
    2
  ) AS share_of_all_5xx_pct
FROM per_service
ORDER BY errors_5xx DESC, responses DESC, service ASC
LIMIT 10;
```

Ở đây `SUM(errors_5xx) OVER ()` được tính trên **toàn bộ nhóm service của CTE** trước khi áp `LIMIT 10`, nên tỷ trọng không bị chuẩn hóa lại theo riêng Top 10. Nếu không có lỗi 5xx trong cả tập, mẫu số bằng 0 và tỷ trọng được giữ `NULL`, không tự đổi thành 0%.

**Giới hạn mô hình:** cùng một request qua gateway và checkout có thể tạo **hai response events khác nhau** nếu instrumentation đo ở cả hai tầng. Khi đó cộng errors của nhiều service không mặc nhiên là số lượng **request duy nhất ảnh hưởng người dùng**. Phải định nghĩa phạm vi đếm trước khi gọi đó là “tổng lỗi người dùng”.

### 10.2. Khi nào cần cột đủ mẫu?

Có thể thêm cột `sample_status`:

```sql
CASE
  WHEN responses < 100 THEN 'LOW_SAMPLE'
  ELSE 'SUFFICIENT_SAMPLE'
END AS sample_status
```

Đoạn này là **minh họa quy tắc nghiệp vụ**, không phải ngưỡng thống kê phổ quát. Nên hiển thị nhãn ít mẫu hoặc cho người dùng chọn lọc phù hợp thay vì âm thầm xóa mọi service có ít hơn 100 responses.

## 11. Prometheus: xếp hạng bằng Instant query và labels

Với metrics Prometheus, giả định có counter `http_requests_total` có labels `environment`, `service`, `status`, và `status` chứa mã HTTP ba chữ số. Để ước tính **số 5xx responses tăng trong 30 phút** tại thời điểm đánh giá:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[30m]
  )
)
```

Nếu muốn **Top 10 theo số lỗi trong 30 phút**, chạy dạng **Instant** trong Grafana với:

```promql
topk(
  10,
  sum by (service) (
    increase(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[30m]
    )
  )
)
```

**Chú ý:** `increase()` trên counter dùng tính toán/extrapolation, nên kết quả đôi khi **không phải số nguyên** dù đại lượng gốc là request count. Không mặc định coi số thập phân là hỏng query; nếu cần đếm sự kiện chính xác, xem loại nguồn/cách đo phù hợp. Query Instant cho một **snapshot ở thời điểm đánh giá**; nếu dùng Range, `topk` có thể chọn các service khác nhau tại từng bước, không nhất thiết là mười service cố định.

### 11.1. Tỷ lệ lỗi theo service có mẫu số riêng

Query minh họa tính tỷ lệ 5xx (%):

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Hai phép `sum by (service)` tạo tập nhãn cùng chiều để PromQL ghép mỗi service ở tử với chính nó ở mẫu. Nếu một service không có series 5xx vì exporter chưa từng phát metric cho trạng thái này, kết quả phép chia có thể **thiếu service**, chứ không tự xuất hiện 0%. Nếu mẫu số bằng 0, tỷ lệ không có ý nghĩa là “không lỗi”.

Khi trình bày một Table chứa cả **count [30m]** và **rate [5m]**, phải ghi rõ **cửa sổ và đơn vị** của từng cột, ví dụ `5xx in last 30m` và `5xx rate in last 5m (%)`. Chỉ nhìn một tiêu đề `Error` dễ khiến người dùng tưởng chúng cùng một phép đo.

Để nhìn **mẫu số** song song, query:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Khi ghép nhiều query vào Table, cần xác nhận cách Grafana join các fields/labels theo `service` và xem có tạo hàng trùng/`null` do series thiếu hay không.

### 11.2. Tránh sắp theo chuỗi và ngộ nhận nhãn

Prometheus series đi kèm labels như `service`, `instance`, `region`. Nếu query chưa `sum by (service)` mà có nhiều instances, Table có thể hiện **nhiều hàng cho cùng service**. Một phép nối/merge sai có thể nhân số hàng và khiến tổng lỗi bị cộng hai lần. Đừng dùng một transformation để “hợp nhất” mọi hàng theo service khi chưa xác định chính xác phép tổng hợp cần làm.

## 12. Grafana Table: cấu hình hiển thị không được làm sai thứ tự nguồn

Sau khi có query đúng, trong **Panel editor** chọn visualization **Table** và kiểm tra các lựa chọn hiện có:

1. **Fields và field types:** xác nhận `service` là string; `responses`, `errors_5xx` và `error_rate_pct` đều là numeric. Mở **Inspect → Data** để thấy giá trị thô và labels khi cần.
2. **Display name:** đặt rõ `Responses (selected range)`, `5xx responses`, `5xx rate (%)`, `Share of all 5xx (%)` thay vì `Value #A` hoặc `Value #B`.
3. **Sort:** nếu query xếp theo errors giảm dần, kiểm tra Table có giữ thứ tự mong muốn không; một lần click header trên UI có thể tạo sorting khác. Không nhầm sorting phía browser với `ORDER BY`/`topk` của datasource.
4. **Unit và decimals:** count để dạng count, tỷ lệ đã nhân 100 dùng **Percent (0–100)**, thời gian theo `ms` hoặc `s` đúng nguồn. Không ép một field nhiều đơn vị chung bằng panel-wide setting.
5. **Field overrides:** áp unit, decimals, cell coloring và thresholds riêng cho từng field khi cần; tránh biến toàn bộ số thành thang phần trăm.
6. **Cell display:** màu nền/chữ, bar gauge, colored text, data links hoặc các kiểu ô khác tùy phiên bản. Một thanh bar trong Table giúp so sánh độ lớn nhưng có thể phụ thuộc min/max thang; không thay thế số và mẫu số.
7. **Data links:** từ service/route sang dashboard chi tiết, Explore Loki hoặc Tempo khi hệ thống được cấu hình. Giữ đúng time range, environment và key liên kết, đồng thời tránh đặt thông tin bí mật trong URL.
8. **Đọc lại:** so sánh Top N, trường sort, giá trị thô, đơn vị và nhãn sau khi lưu dashboard/reload. Nếu dashboard được quản lý bằng provisioning, chỉnh nguồn quản lý hoặc dùng bản sao thực hành.

Tên transformations liên quan có thể gồm **Organize fields**, **Labels to fields**, **Join by field**, **Group by**, **Reduce** và **Sort by**. Chúng có mục đích khác nhau và khả dụng tùy kết quả/query. Không áp dụng một chuỗi transformations chỉ để bảng “trông giống” thứ hạng mong muốn.

### 12.1. Ngưỡng màu và bar gauge không phải thứ tự ưu tiên

Một hàng **đỏ** vì tỷ lệ lỗi vượt 5% không nhất thiết nên đứng đầu bảng theo **số lỗi tuyệt đối**. Một hàng có 1 lỗi/1 request cũng có tỷ lệ 100% nhưng mức ảnh hưởng khác 1.000 lỗi/10.000 requests. Với bar gauge trong Table, thanh dài biểu thị giá trị theo **thang đã cấu hình**, không cho biết mẫu số có đủ lớn, thời điểm đo có mới hoặc dữ liệu có đáng tin hay không.

**Thiết kế tốt:** đặt `requests` cạnh `error_rate_pct`, mô tả ngưỡng và tên cột cụ thể, và có thể thêm `sample_status` hoặc `last_seen`.

## 13. Rows, labels và transformations: tại sao bảng có thể đếm trùng?

Một bảng có các query `A: total requests by service` và `B: 5xx by service`. Nếu query A trả thêm label `region` còn query B chỉ giữ `service`, một phép join không đúng khóa có thể nhân hàng:

| Query A | Query B | Rủi ro khi join |
| --- | --- | --- |
| `checkout, region=ap, requests=100` | `checkout, errors=10` | Có thể ghép 10 lỗi lên hàng ap |
| `checkout, region=eu, requests=200` | `checkout, errors=10` | Có thể ghép **cùng 10 lỗi** lên hàng eu |

Nếu cộng hai hàng sau join, bạn sẽ báo **20 lỗi** thay vì **10 lỗi** khi B thực ra là tổng toàn service. Đừng xem cả hai hàng là hai phần độc lập của lỗi 5xx.

**Cách xử lý đúng:** thiết kế query thống nhất grain/key ngay từ đầu. Nếu cần số liệu theo `(service, region)`, cả tử lẫn mẫu phải tổng hợp theo `(service, region)`; nếu cần theo service, hãy aggregate đủ theo service **trước khi join**. So sánh số hàng/labels trước và sau transformations bằng Inspect.

Một response có thể trả **wide frame**, **long frame** hoặc **nhiều frames**; Table có thể hiển thị labels thành cột khi plugin/transformations hỗ trợ. Kết quả hiển thị đẹp không chứng minh phép join hay phép nhóm là đúng.

### 13.1. Reduce không tự tính “tổng theo thời gian”

Nếu một query Time series trả tỷ lệ lỗi theo từng phút, transformation `Reduce → Mean` thường tính **trung bình các giá trị tỷ lệ** theo thời gian, không mặc nhiên là tỷ lệ tổng trên toàn khoảng dựa trên tổng tử và mẫu. Khi cần SLI cho 30 phút, **tính từ tổng count/increase hoặc dữ liệu phân phối theo định nghĩa**, không lấy mean của 30 phần trăm nếu mẫu số từng phút khác nhau.

## 14. Dữ liệu rỗng, số 0, giá trị ngoài miền và mẫu thiếu

| Kết quả thấy trong Table | Cách hiểu đúng | Hành động |
| --- | --- | --- |
| `errors_5xx = 0`, `responses > 0` | Có quan sát traffic và số lỗi được ghi nhận là 0, nếu instrumentation đầy đủ | Kiểm tra query/coverage; tỷ lệ có thể 0% |
| `responses = 0` | Không có mẫu traffic trong khoảng hoặc metric đã được báo về 0; cần kiểm chứng | Tỷ lệ `0/0` không xác định, không hiển thị 0% mặc định |
| Hàng service không tồn tại | Query/filter/labels hoặc telemetry thiếu; chưa biết nó có khỏe không | Kiểm tra danh sách service kỳ vọng, time range và dữ liệu nguồn |
| `null` trong cột ratio | Có thể mẫu số 0, thiếu numerator hoặc thiếu điểm khi join | Ghi trạng thái “không đủ dữ liệu”, không ép 0 |
| `NaN`/`Inf` | Phép tính không hữu hạn hoặc data source đặc biệt | Kiểm tra tử/mẫu, công thức, dữ liệu thô |
| `error_rate_pct > 100` | Tử không là tập con đồng nhất hoặc dữ liệu sai | Kiểm tra duplicate counting, labels, periods và units |
| Timestamp cuối đã cũ | Một số “đẹp” không còn đại diện hiện tại | Kiểm tra ingest lag, scrape, freshness, reducer Last |
| Chỉ hiển thị 10 hàng | Dữ liệu đã có `LIMIT/topk` hoặc phân trang | Đừng suy mười hàng bằng toàn bộ đối tượng |

Một Table chỉ có cột `Error %` mà không có traffic, time range, trạng thái dữ liệu và đơn vị có thể khiến người dùng đưa ra kết luận sai. Trong trường hợp dữ liệu không đủ, nên hiển thị **“No data”, “Không xác định” hoặc cờ chất lượng dữ liệu** theo khả năng visualization; không dùng màu xanh cho `null`.

## 15. Loki và Tempo: đếm log/trace không tự bằng số lỗi request

### 15.1. Loki: số log lines theo service

Ví dụ LogQL tính số dòng chứa từ `timeout` trong cửa sổ 30 phút (giả định Loki có label `service_name`):

```logql
sum by (service_name) (
  count_over_time(
    {service_name=~".+"} |= "timeout" [30m]
  )
)
```

Kết quả là **số log lines**, không phải **số request lỗi**: một request có thể ghi nhiều dòng, retry ghi thêm log hoặc có request thất bại mà không được ghi log. Với LogQL, có thể dùng Instant query để lấy snapshot theo service nếu datasource/plugin hỗ trợ cách đánh giá tương ứng.

Nếu muốn xếp **Top 10 log streams theo số dòng**, phải hiểu đang xếp theo labels nào, đã cộng qua nhiều streams chưa và số lượng logs thực có thể bị sampling, retention hoặc ingestion delay ảnh hưởng. Không gọi một bảng “Top failing services” chỉ vì có nhiều dòng `timeout`.

### 15.2. Tempo: các trace chậm nhất trong tập tìm kiếm

Tempo có thể cho tìm các traces/spans trong khoảng điều tra và hiển thị **trace ID, service, duration, start time** hoặc thuộc tính khác khi được hỗ trợ. Một danh sách “10 trace chậm nhất tìm thấy” không đồng nghĩa danh sách **10 request chậm nhất hệ thống** nếu có **sampling, giới hạn search results, retention hoặc độ trễ ingest**.

Ví dụ TraceQL minh họa tìm các spans dài hơn 500 ms (phụ thuộc phiên bản Tempo và trace instrumentation):

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Trước khi so sánh thời lượng, kiểm tra **thời điểm, đơn vị, loại duration (trace hay span), số trace được lấy mẫu và phạm vi dịch vụ**. Danh sách trace có ích để **drill down** tìm dependency bị chậm; không dùng một top list bị sampling làm mẫu số SLO nếu chưa có bảo đảm về độ phủ.

### 15.3. Tách ba loại câu hỏi

- **Prometheus metrics:** bao nhiêu requests/s, bao nhiêu lỗi, tỷ lệ lỗi, latency/SLI theo định nghĩa.
- **Loki logs:** dòng log nào, mức log nào, message gì và tần suất log lines.
- **Tempo traces:** request/trace nào chậm, span nào chiếm thời gian, dependency nào có vấn đề.

Khi dùng data links từ hàng service trong Table sang Loki/Tempo, giữ **time range + service/environment + request/trace ID** nếu có, nhưng không ép các tập log/trace thành số requests khi ý nghĩa khác nhau.

## 16. Case study: “Preview đứng đầu bảng lỗi” và quyết định trực ca bị đảo ngược

Một dashboard Table mang tiêu đề `Worst services` đang sort theo `error_rate_pct DESC`. Bảng hiển thị:

1. `preview` — 50%
2. `checkout` — 10%
3. `catalog` — 1%

Người trực ca vội ưu tiên `preview` vì hàng này đỏ và đứng đầu. Khi mở **Inspect → Data**, họ thấy preview chỉ có **2 lỗi trong 4 responses**, checkout **10/100**, còn catalog có **100/10.000**.

Sau khi xác định mục tiêu đang là **“giảm số request lỗi ảnh hưởng người dùng trong 30 phút”**, nhóm đổi sang bảng xếp theo **số lỗi tuyệt đối** và ghi cột traffic:

1. `catalog` — 100 lỗi, tỷ lệ 1%
2. `checkout` — 10 lỗi, tỷ lệ 10%
3. `preview` — 2 lỗi, tỷ lệ 50%, ít mẫu

Đây là cách thay đổi **quy tắc ưu tiên điều tra**, không phải thay đổi sự thật về mức độ ổn định của từng service. Nếu preview là tính năng thanh toán trọng yếu hoặc có khách hàng ưu tiên, tỷ lệ 50% vẫn có thể đáng xử lý ngay; phải đưa **mức quan trọng nghiệp vụ, SLO và mức ảnh hưởng** vào quyết định.

Nhóm thực hiện thêm:

1. Kiểm tra các cột có cùng **30 phút**, môi trường `prod` và mẫu số responses theo service.
2. Giữ **Top N theo số lỗi** nhưng thêm một bảng/đường **Top N theo tỷ lệ với điều kiện đủ mẫu**.
3. Đối chiếu **tổng traffic** và lỗi qua time series để xem lỗi mới tăng hay đã kéo dài.
4. Drill down từ hàng `catalog` vào **Loki** để xem logs và **Tempo** để xem traces cùng khoảng, nếu được cấu hình; không suy số request lỗi từ số dòng log.
5. Ghi rõ tiêu đề hai bảng, vì sorting trên UI của Top N cũ không đủ để tạo bảng ranking theo tiêu chí mới.

**Bài học:** thứ tự bảng là **kết quả của một câu hỏi được thiết kế**. Một dashboard giúp quyết định đúng phải làm rõ câu hỏi, mẫu số, đơn vị, độ đủ mẫu và phạm vi tìm kiếm.

## 17. Thực hành có hướng dẫn trong Grafana

Thực hành trên dashboard **được phép sửa** hoặc một bản sao. Nếu chỉ có quyền xem, có thể học bằng **Explore/Inspect** và mô phỏng bảng mẫu của phần 2. Các query SQL/PromQL chỉ dùng trực tiếp khi datasource có schema/metric tương ứng.

### Bước 1 — Xác định câu hỏi và phạm vi

Viết rõ: “Xếp hạng service theo **số lỗi 5xx trong 30 phút cuối**, môi trường prod, đồng thời hiển thị tổng requests và tỷ lệ lỗi của từng service.” Ghi thêm rằng panel này **không** tự xếp theo ảnh hưởng nghiệp vụ.

### Bước 2 — Chạy query trong Explore

Với PostgreSQL, chạy query ở phần 10 và chọn **Format: Table** khi editor cung cấp. Với Prometheus, thử truy vấn `topk(10, ...increase[30m])` ở phần 11 với Query type **Instant**. Dùng labels/schema thực có. Kiểm tra đầu ra gồm service, giá trị numeric, range và đơn vị.

### Bước 3 — So sánh count và rate

Trên dữ liệu mẫu, xác nhận `preview` đứng đầu khi sort theo `error_rate_pct`, còn `catalog` đứng đầu khi sort theo `errors_5xx`. Nếu query chỉ trả Top 10 theo count, **không gọi sort theo tỷ lệ trên 10 hàng đó là Top 10 theo tỷ lệ toàn bộ hệ thống**.

### Bước 4 — Kiểm tra mẫu số

Tại `catalog`, tự tính `100 / 10.000 = 1%`; tại `preview`, `2 / 4 = 50%`. Tính tiếp tỷ trọng trong tổng 112 lỗi: catalog ≈ 89,29%. Kiểm tra cột được đặt nhãn rõ **Error rate (%)** hay **Share of all errors (%)**.

### Bước 5 — Kiểm tra đơn vị

Đặt unit đúng trong Table: `responses` và `errors_5xx` là count; `error_rate_pct` là **Percent (0–100)** khi query SQL đã nhân 100. Nếu có latency, xác minh seconds hay milliseconds từ raw query. Thử giảm decimals và quan sát một tỷ lệ nhỏ có bị hiển thị thành `0%` không.

### Bước 6 — Xem trước/sau transformations

Nếu ghép query total và query errors, đọc **Inspect → Data**, số rows, labels, field types và các `null`. Kiểm tra đúng key `service` trước khi join; nếu có region, không ghép số lỗi toàn service vào từng row region rồi cộng lại. Dùng **Organize fields** để đặt thứ tự cột, không dùng nó để thay phép tổng hợp.

### Bước 7 — Kiểm tra Top N và đồng hạng

Thử query trả nhiều hơn 10 service hoặc dùng bảng giả lập nếu môi trường hạn chế. Xem `LIMIT 10`/`topk` đã áp dụng **ở bước nào**. Thử sort một cột khác trong UI, giải thích vì sao danh sách nhận được không đổi thành Top N toàn tập theo cột đó. Kiểm tra đồng hạng bằng secondary sort.

### Bước 8 — Điều tra một hàng

Chọn service có lỗi, xem time series chi tiết cùng khoảng; dùng data link tới Explore Loki hoặc Tempo nếu có. Ghi nhận một log/trace liên quan nhưng phân biệt **log count/trace sampling** với số lỗi HTTP. Tránh đưa credentials, request IDs hoặc thông tin nhạy cảm không cần thiết vào báo cáo.

### Bước 9 — Lưu và đọc lại

Lưu dashboard nếu có quyền, tải lại rồi kiểm tra tiêu đề, sort, unit, field overrides và liên kết. Với dashboard được provisioning quản lý, chỉnh qua nguồn Git/file theo quy trình, hoặc chỉ lưu bản sao thực hành.

## 18. Những lỗi thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đặt tiêu đề `Worst services` nhưng sort theo traffic | Người xem tưởng traffic cao là service kém | Nêu rõ sort metric và ý nghĩa |
| Chỉ xem tỷ lệ lỗi, bỏ qua số mẫu | Service 1/1 lỗi 100% đứng đầu gây hiểu lầm | Hiển thị count/mẫu số và nhãn ít mẫu |
| Chỉ xem count, bỏ qua tỷ lệ | Bỏ sót service traffic ít nhưng lỗi rất cao | Đặt thêm cột tỷ lệ và mức quan trọng nghiệp vụ |
| Tính % của Top 10 rồi gọi % toàn hệ thống | Mẫu số đã bị cắt | Tính tổng trước LIMIT hoặc ghi “trong Top 10” |
| Sort theo chuỗi có ký tự đơn vị | Thứ tự lexicographic sai numeric | Giữ field number; format bằng Unit |
| Bấm sort trên bảng Top 10 theo count rồi gọi Top 10 theo rate | Tập đã bị backend giới hạn | Thay logic xếp hạng ở query |
| So `errors/5m` với `errors/1h` | Kết luận sai về mức lỗi hiện tại | Đồng nhất cửa sổ; kiểm tra query window |
| Tính trung bình các tỷ lệ con không trọng số | Ratio tổng sai vì mẫu số khác nhau | Sum numerators / sum denominators |
| Lấy trung bình các p95 của service | p95 toàn hệ thống sai | Dùng histogram/phân phối đúng để aggregate |
| Trộn `0,025` với `2,5%` | Hiển thị sai 100 lần | Chọn đúng percent 0–1 hoặc 0–100 |
| Gắn `ms` lên số seconds | Hiển thị latency sai 1.000 lần | Xác minh conversion và raw values |
| Join khác grain giữa service và region | Nhân hàng, đếm lỗi nhiều lần | Aggregate theo cùng khóa trước join |
| Điền `null` bằng 0 để bảng “đủ hàng” | Che sự cố mất telemetry | Tách No data với zero |
| Dùng log lines hoặc traces sampled làm HTTP request counts | Mẫu số không tương đương | Giữ đúng đơn vị và coverage |
| Dùng threshold màu làm thứ hạng ưu tiên tuyệt đối | Bỏ qua impact và business criticality | Kết hợp severity, count, rate, SLO và ngữ cảnh |

## 19. Checklist và bài tập tự đánh giá

Trước khi chia sẻ một Table panel hoặc danh sách Top N trong Grafana, hãy kiểm tra:

- [ ] **Mỗi hàng đại diện cho gì** và có bị nhân đôi bởi labels/joins không?
- [ ] **Tên panel nói rõ tiêu chí sort**: count, rate, latency hay đại lượng nào?
- [ ] Query đã **aggregate trước Top N**, và secondary sort ổn định khi đồng hạng?
- [ ] Tôi biết đây là **Top N của toàn tập hay tập đã lọc**?
- [ ] Mọi tỷ lệ ghi rõ **tử số, mẫu số, tập quan sát, phạm vi lọc**?
- [ ] Tôi không lấy trung bình đơn giản của tỷ lệ con hoặc p95 để tạo đại lượng tổng sai?
- [ ] Cột count, rate, %, thời lượng, dung lượng và CPU có **đơn vị/thang đúng**?
- [ ] Time range, window, thời điểm đánh giá và freshness thống nhất khi so sánh?
- [ ] Có cột **mẫu số**, nhãn ít mẫu và cách biểu diễn No data/`null` hợp lý?
- [ ] Sorting trong Table UI không bị nhầm với `ORDER BY`/`topk` của backend?
- [ ] Tôi đã đọc **Explore/Inspect** để kiểm tra giá trị thô, loại field và transformations?
- [ ] Các data links sang Logs/Traces bảo toàn ngữ cảnh và không đổi ý nghĩa phép đếm?

**Bài tập 1 — thứ tự:** Với ba service trong phần 2, hãy ghi thứ tự Top 3 theo `errors_5xx`, `error_rate_pct`, `responses`. Nêu hai tình huống ưu tiên vận hành khác nhau khiến bạn chọn hai thứ tự khác nhau.

**Bài tập 2 — mẫu số:** Có 20 lỗi/200 requests ở service A và 100 lỗi/10.000 requests ở B. Tính **tỷ lệ lỗi từng service**, **tỷ lệ lỗi gộp** và **tỷ trọng từng service trong tổng 120 lỗi**. Giải thích vì sao không dùng trung bình của hai tỷ lệ lỗi để tính toàn hệ thống.

**Bài tập 3 — đơn vị:** Một Table có ba cột `error_ratio=0.03`, `p95_duration_seconds=0.45` và `network_bytes_per_second=8.000.000`. Hãy đề xuất tên cột và unit, chuyển error ratio sang phần trăm và latency sang ms, rồi giải thích vì sao `8.000.000 bytes/s` không thể gọi là `8 Mbps`.

**Bài tập 4 — Top N và độ đủ mẫu:** Một query đã giới hạn Top 10 theo số lỗi. Bạn bấm sort giảm dần theo tỷ lệ lỗi trong UI; có thể nói đó là Top 10 theo tỷ lệ trên toàn bộ service không? Nếu service đứng đầu có một lỗi trên một request, bạn cần thêm cột/kiểm tra gì trước khi quyết định ưu tiên xử lý?

**Bài tập 5 — điều tra sự cố:** Table báo service checkout có 0% lỗi nhưng hàng dữ liệu gần nhất đã cũ 15 phút. Hãy mô tả cách dùng Explore/Inspect kiểm tra freshness, truy vấn count và rate đúng khoảng, sau đó dùng Loki/Tempo để tìm bằng chứng bổ trợ mà không đếm log/trace thành request.

**Ghi nhớ:** một bảng Grafana đáng tin cần **thứ tự đúng câu hỏi, mẫu số đúng phạm vi, đơn vị đúng phép đo và dữ liệu đủ mới/đủ mẫu**. Khi các yếu tố này được thể hiện rõ, Table và danh sách Top N mới giúp người trực ca chọn đúng nơi điều tra thay vì bị dẫn dắt bởi thứ hạng hoặc màu sắc bề ngoài.

