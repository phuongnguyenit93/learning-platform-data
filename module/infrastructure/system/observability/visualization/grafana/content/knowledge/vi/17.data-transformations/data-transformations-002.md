# Phân biệt thay đổi dữ liệu với tùy chọn định dạng trường trong Grafana

## 1. Mục tiêu: dữ liệu thay đổi hay chỉ cách nhìn thay đổi?

Trong Grafana, hai panel có thể hiển thị cùng dòng chữ **2,5%** nhưng một panel đang dùng số thô `0.025`, panel khác đã nhân số thô thành `2.5`. Ngược lại, một panel đổi từ `2.5%` thành `3%` chỉ vì cấu hình làm tròn, dù **giá trị đo và query không đổi**. Người trực cần biết đâu là biến đổi có ảnh hưởng tới giá trị/tập dữ liệu và đâu chỉ là tùy chọn hiển thị.

Bài thuộc chương **Biến đổi dữ liệu** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài này, người học có thể:

1. Mô tả luồng **nguồn → query → data frames → transformations → field configuration → visualization**.
2. Phân biệt **thay giá trị số**, **thay số hàng/series**, **thay schema/kiểu field** và **chỉ đổi định dạng hiển thị**.
3. Phân loại các thao tác Grafana như **Add field from calculation, Reduce, Group by, Join, Filter, Convert field type, Organize fields** và **Unit, Decimals, Display name, Value mappings, Thresholds, Overrides**.
4. Đọc các ví dụ PromQL, LogQL và SQL để xác định phép tính diễn ra **ở backend query hay trong panel**; không nhầm log events/traces với số liệu đã tổng hợp.
5. Kiểm chứng giá trị qua Explore, Query inspector, Inspect data và thứ tự transformations trước khi nhận xét một con số trong panel.
6. Xử lý trường hợp **No data, null, số 0, mẫu đã cũ, sai đơn vị và sai phép tổng hợp**.

> **Điểm quyết định:** Một tùy chọn hiển thị có thể làm số “trông khác” và khiến người xem hiểu khác, nhưng thường **không đổi các giá trị số trong data frame**. Một query hoặc transformation có thể tạo dữ liệu mới cho panel, nhưng **không đồng nghĩa ghi ngược** vào Prometheus, Loki, Tempo hay database.

## 2. Sáu khái niệm cần tách trước khi thao tác

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Dữ liệu ở nguồn** | Giá trị/sự kiện mà backend lưu hoặc cung cấp | Counter `http_requests_total`, Loki log JSON, Tempo trace |
| **Query result** | Dữ liệu được backend tính/lọc và gửi trả | `rate(counter[5m])` trả requests/s; SQL `COUNT(*)` trả count |
| **Data frame** | Tập field và rows/series Grafana nhận được, với kiểu dữ liệu và nhãn | `Time`, `service`, `Value` hoặc nhiều numeric fields |
| **Transformation** | Bước **biến đổi frame** trong panel: tính, lọc, nối, nhóm, chuyển kiểu, đổi cấu trúc | Calculate, Reduce, Join, Filter, Convert type |
| **Field configuration** | Mô tả **cách diễn giải và thể hiện field** | Unit, Decimals, Display name, Thresholds, Value mappings |
| **Visualization** | Cách panel biểu diễn frame thành biểu đồ/bảng/giá trị | Time series, Table, Stat, Gauge, Logs |

```mermaid
flowchart LR
    A[Prometheus / Loki / Tempo / SQL<br/>dữ liệu nguồn]
    B[Backend query<br/>filter, rate, aggregate]
    C[Data frame kết quả<br/>field, label, rows]
    D[Transformations theo thứ tự<br/>tính / lọc / join / reduce]
    E[Field config + Overrides<br/>unit / decimals / mappings / color]
    F[Visualization<br/>Table / Stat / Time series / Gauge]
    A --> B --> C --> D --> E --> F
```

Trong thực tế, một visualization cũng có thể chọn **calculation** khi nó cần rút một series xuống một giá trị (ví dụ Stat chọn Last). Đây vẫn là **cách tạo giá trị đại diện cho panel**, khác với việc chỉ đổi Unit/Decimals. Vì thế cần kiểm tra cả **query, transformations và Value options** chứ không chỉ nhìn mục Transformations.

### 2.1. Ba kiểu “thay đổi dữ liệu” bên trong panel

1. **Đổi giá trị:** tính `error_percent = error_ratio × 100`; `requests_per_second = rate(counter)`; `duration_ms = duration_seconds × 1000`.
2. **Đổi tập dữ liệu:** lọc bớt rows, bỏ series, nhóm nhiều pod thành một service, Reduce 100 timestamps thành một điểm, Join hai bảng.
3. **Đổi cấu trúc/kiểu:** chuyển bảng long sang wide, đổi field từ string sang number, rename/reorder/hide field ở **data frame**.

Một bước thuộc nhóm 2 hoặc 3 có thể **không đổi một con số còn lại** nhưng vẫn thay đổi kết quả dữ liệu mà panel sử dụng. Không nên coi mọi transformation là phép tính số học; cũng không nên coi mọi transformation là “làm đẹp”.

## 3. Bảng nhận diện nhanh: thao tác nào thuộc lớp nào?

| Thao tác | Nhóm tác động chính | Raw value / frame của panel có thể thay đổi? | Ví dụ cần nhớ |
|---|---|---|---|
| `Unit` | Field display | **Không tính lại số raw** | `0.025` → trình bày `2,5%` |
| `Decimals` | Field display | **Không** | Làm tròn `2,48%` thành `2,5%` |
| `Display name` | Field display | **Không** | Đổi legend `http_5xx` thành “HTTP 5xx ratio” |
| `Value mappings` | Field display | **Không** | Raw `up=1` hiện chữ “Scrape OK” |
| `Thresholds`, `Color scheme` | Field display | **Không** | Tô đỏ khi vượt ngưỡng, không sửa `Value` |
| `Min/Max`, trục, scale | Field display | **Không** | Cùng số chiếm phần khác trên Gauge |
| **Field overrides** áp các tùy chọn trên | Field display theo field | **Thông thường không** | Ratio % và latency seconds trong cùng Table |
| **Add field from calculation** | Transformation tính field | **Có** | `0.025 × 100 = 2.5` |
| **Reduce** transformation | Transformation thu gọn | **Có** | 60 điểm/series thành Last hoặc Max |
| **Group by** transformation | Transformation gom/aggregate | **Có** | Nhiều hàng theo pod thành một hàng theo service |
| **Join by field / Merge** | Transformation kết hợp frame | **Có**, cấu trúc/số hàng có thể đổi | Ghép `service` với bảng owner |
| **Filter data by values / Filter fields** | Transformation lọc | **Có**, bỏ hàng/field | Chỉ giữ service có error ratio cao |
| **Convert field type** | Transformation chuyển kiểu | **Có thể** | Chuỗi `"42"` thành số 42; sai parse → null |
| **Organize fields by name** | Transformation tổ chức schema | **Có**, tên/thứ tự/field hiện diện có thể đổi | Đổi tên/ẩn cột trong frame kết quả panel |
| **Labels to fields / Prepare time series** | Transformation đổi shape | **Có**, định dạng frame | Từ long series theo label thành wide table hoặc ngược lại |
| **PromQL `rate/sum`, LogQL `count_over_time`, SQL `GROUP BY`** | Backend query | **Có**, query result khác raw | Tạo numeric series/count từ nguồn |

**Chú ý:** “Không đổi số raw” là nhận định về **giá trị số trong frame**, không có nghĩa cấu hình display hoàn toàn vô hại. Unit/threshold/mapping sai có thể dẫn đến **quyết định vận hành sai** dù backend trả đúng.

## 4. Bộ dữ liệu mẫu: ba field và hai dịch vụ

Giả sử một query đã trả bảng sau cho một thời điểm đánh giá:

| service | error_ratio (raw) | p95_seconds (raw) | requests_per_second (raw) |
|---|---:|---:|---:|
| checkout | 0.025 | 0.320 | 120 |
| catalog | 0.004 | 0.145 | 85 |

Đây là **bộ số liệu minh họa**; ta giả sử error_ratio là tỷ số HTTP 5xx trên toàn bộ HTTP requests của cùng service và p95_seconds là phân vị từ histogram phù hợp. Các giá trị không phải số quan sát production.

### 4.1. Trường hợp A — chỉ đổi định dạng

Trong Table, đặt Standard options hoặc Overrides:

- `error_ratio`: Unit **Percent (0.0–1.0)**, Decimals **1**.
- `p95_seconds`: Unit **seconds**, Decimals phù hợp.
- `requests_per_second`: Unit **requests/s** nếu plugin có định dạng tương ứng.
- Display name: “HTTP 5xx ratio”, “HTTP p95 duration”, “HTTP throughput”.

Panel có thể hiển thị:

| Service | HTTP 5xx ratio | HTTP p95 duration | HTTP throughput |
|---|---:|---:|---:|
| checkout | **2,5%** | **0,320 s** | **120 requests/s** |
| catalog | **0,4%** | **0,145 s** | **85 requests/s** |

Các số trong data frame **vẫn là 0.025, 0.320, 120, 0.004, 0.145, 85**. Chúng không tự được nhân 100, nhân 1000 hoặc chia theo thời gian bởi Unit.

### 4.2. Trường hợp B — tính giá trị mới

Dùng transformation **Add field from calculation** với phép tính tương đương `error_ratio × 100` để tạo field `error_percent`:

| service | error_ratio | error_percent | p95_seconds |
|---|---:|---:|---:|
| checkout | 0.025 | **2.5** | 0.320 |
| catalog | 0.004 | **0.4** | 0.145 |

Đây là **giá trị mới ở tầng frame sau transformation**. Field mới dùng Unit **Percent (0–100)**, khác với Unit Percent (0–1) của `error_ratio`. Nếu cả hai field cùng được hiển thị bằng `2,5%`, giá trị numeric mà các phép tính kế tiếp dùng vẫn khác nhau.

### 4.3. Trường hợp C — lọc hàng, không cần đổi số

Áp **Filter data by values** để chỉ giữ hàng có `error_ratio >= 0.01`:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.025 | 0.320 |

Giá trị `0.025` **không đổi**, nhưng `catalog` **đã bị loại khỏi frame kết quả panel**. Điều này khác với cách đổi màu catalog thành xám: catalog vẫn ở data frame trong trường hợp chỉ định dạng. Cũng khác với giới hạn **quyền đọc dữ liệu**: lọc ở panel không chặn người có quyền truy vấn backend xem catalog qua cách khác.

### 4.4. Trường hợp D — Reduce từ lịch sử thành một giá trị

Giả sử error_ratio của checkout trong bốn điểm lịch sử là:

| Time | error_ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:05 | 0.070 |
| 10:10 | 0.030 |
| 10:15 | 0.020 |

Một Reduce có thể trả:

- **Last = 0.020 → 2,0%**.
- **Max = 0.070 → 7,0%**.
- **Mean = 0.0325 → 3,25%** (trung bình số học của bốn tỷ lệ mẫu).

Cả ba được định dạng bằng cùng Unit Percent (0–1) nhưng đại diện **ba câu hỏi khác nhau**. `Mean` của các tỷ lệ theo từng bước không tự bằng tổng 5xx chia tổng request của toàn khoảng nếu lượng request mỗi bước khác nhau.

**Tóm tắt:** đổi Unit, Decimals, Display name chỉ đổi cách đọc; Add field from calculation, Filter và Reduce đã đổi **giá trị, tập hàng hoặc mức độ tổng hợp** của dữ liệu mà panel dùng.

## 5. Field configuration: khi nào chỉ đổi cách hiển thị?

### 5.1. Unit là định dạng, không tự chữa công thức sai

| Query raw | Định nghĩa đúng | Unit nên chọn | Sai lầm nếu chọn nhầm |
|---|---|---|---|
| `0.025` | HTTP 5xx ratio, miền 0–1 | **Percent (0.0–1.0)** | Percent (0–100) có thể hiện `0,025%` thay vì `2,5%` |
| `2.5` | Error percent đã nhân 100 | **Percent (0–100)** | Percent (0–1) có thể hiện `250%` |
| `0.320` | Duration seconds | **seconds** | Chọn milliseconds khi raw vẫn là seconds dẫn tới đọc sai |
| `320` | Duration milliseconds đã được tính | **milliseconds** | Chọn seconds dẫn tới đọc lớn hơn thực tế |
| `1048576` | Bytes | **bytes**, chọn SI/IEC rõ | Nhầm MB với MiB hoặc bits với bytes |
| `0.8` | CPU cores từ CPU-seconds/s | **cores** | Không tự là 80% CPU khi chưa biết quota |
| `120` | Throughput requests/s đã tính bằng rate | **requests/s** | Raw counter tổng tích lũy không thể đổi thành rate bằng Unit |

**Phần trăm:** `0.025` → `2,5%` qua formatter Percent 0–1 là **định dạng**. `0.025 × 100 = 2.5` qua query hoặc Calculate là **phép tính dữ liệu**. Không nhân 100 hai lần; thresholds Absolute cũng phải theo **miền raw của field được áp**: `0.03` nếu field là ratio 0–1, `3` nếu field đã là percent 0–100.

### 5.2. Decimals chỉ làm tròn khi trình bày

Giả sử raw `0.02483` là ratio:

| Decimals | Số được hiển thị nếu dùng Percent (0–1) | Raw trong frame |
|---:|---:|---:|
| 3 | Khoảng **2,483%** | 0.02483 |
| 2 | Khoảng **2,48%** | 0.02483 |
| 1 | Khoảng **2,5%** | 0.02483 |
| 0 | Khoảng **2%** | 0.02483 |

Nếu error ratio rất nhỏ, số lẻ quá ít có thể hiển thị **0%** dù raw lớn hơn 0. Không dùng số đã làm tròn để khẳng định “không có lỗi”; đối chiếu query/raw và chọn precision phù hợp SLO.

### 5.3. Display name, Color, Thresholds và Value mappings

Những field options thường gặp:

- **Display name:** đặt tên đọc được cho legend/cột; không đổi metric hoặc labels ở Prometheus.
- **Color scheme:** chọn màu theo series hoặc field; không tự sửa giá trị.
- **Thresholds:** đổi vùng màu theo mốc; mốc phải cùng đơn vị raw và có cơ sở vận hành.
- **Value mappings:** hiển thị raw `1` thành “Scrape OK”, raw `0` thành “Scrape failed”; bản chất number vẫn là 1/0 trong frame.
- **Min/Max:** thay thang trên Gauge hoặc trục; không thay số thực tế.
- **No value:** chọn chuỗi hiển thị khi không có giá trị; không tạo mẫu dữ liệu còn thiếu.

Ví dụ với `up` của Prometheus, value mapping `1 → “Scrape OK”` **không** có nghĩa mọi request HTTP của dịch vụ đều thành công; `up` phản ánh trạng thái scrape target. Một mapping `No data → “Healthy”` có thể che lỗi telemetry và là cách trình bày không trung thực.

### 5.4. Field overrides không phải transformations

Với Table có `error_ratio` và `p95_seconds`, không đặt Unit Percent cho mọi numeric fields. Dùng **Overrides** để:

1. Match field `error_ratio`, đặt Percent (0–1), Decimals 1–2 và ngưỡng liên quan tỷ lệ lỗi.
2. Match field `p95_seconds`, đặt seconds, precision/thresholds của latency.
3. Match `requests_per_second`, đặt requests/s.

Overrides chủ yếu áp các **quy tắc trình bày cho field được chọn**, không tự tạo numeric fields mới hoặc sửa query. Tên field có thể thay đổi sau transformations; nếu matcher theo regex quá rộng, override có thể áp nhầm và tạo số hiển thị sai nghĩa.

## 6. Transformations: thứ tự áp dụng ảnh hưởng kết quả

Trong Panel editor, nhiều transformations có thể được **xếp theo thứ tự**. Về khái niệm, bước thứ `n+1` xử lý frame nhận từ bước trước; do đó **đổi thứ tự có thể đổi kết quả hoặc khiến một bước không còn field cần thiết**.

```mermaid
flowchart TD
    Q["Query trả: service, error_count, request_count"]
    C["Calculate: error_ratio = error_count / request_count"]
    F["Filter: error_ratio >= 0.01"]
    O["Organize fields: đổi tên, ẩn cột bổ trợ"]
    V["Field options: Unit Percent (0–1), Decimals, Color"]
    R["Table: hiển thị những service vượt mức"]
    Q --> C --> F --> O --> V --> R
```

Nếu đặt Filter theo `error_ratio` **trước Calculate**, field `error_ratio` chưa tồn tại nên phép lọc không thể hoạt động đúng. Nếu một bước Organize/Filter fields loại `request_count` trước Calculate, phép chia sau đó có thể thất bại hoặc trả null. Đây không phải lỗi của Unit.

### 6.1. Ví dụ phân biệt Calculate và Reduce

Giả sử dữ liệu theo thời gian của hai service gồm `error_count` và `request_count` cho từng mốc:

| Time | service | errors | requests |
|---|---|---:|---:|
| 10:00 | checkout | 1 | 100 |
| 10:05 | checkout | 9 | 100 |
| 10:00 | catalog | 1 | 100 |
| 10:05 | catalog | 1 | 1000 |

**Tỷ lệ lỗi mỗi mốc** của checkout: 1%, 9%; của catalog: 1%, 0,1%.

Nếu muốn **tỷ lệ lỗi cho toàn khoảng hai mốc**, trước hết tổng các counts theo service rồi chia:

- Checkout: `(1+9)/(100+100) = 0.05 = 5%`.
- Catalog: `(1+1)/(100+1000) ≈ 0.001818 = 0,1818%`.

Ngược lại, lấy **Mean của hai tỷ lệ**:

- Checkout: `(1%+9%)/2 = 5%` (tình cờ bằng tỷ lệ tổng vì mẫu số hai mốc bằng nhau).
- Catalog: `(1%+0,1%)/2 = 0,55%` — **khác rõ** tỷ lệ tổng 0,1818%.

Do đó **Reduce Mean(error_ratio)** không nhất thiết thay cho **sum(errors)/sum(requests)**. Dù hình ảnh cuối đều có Unit %, khác biệt nằm ở **công thức/transformations**, không phải formatter.

### 6.2. Filter, Group by và Join không tự chứng minh dữ liệu “đúng”

- **Filter data by values:** bỏ hàng không thỏa điều kiện; có thể làm dashboard không còn thấy các service đang khỏe, nhưng không xóa dữ liệu backend.
- **Group by:** gom các hàng/series theo field và aggregate; cần hiểu dữ liệu có thể cộng được hay không.
- **Join by field:** ghép bảng theo `service`/`pod`; nếu khóa không duy nhất, có thể nhân hàng hoặc ghép sai ngữ cảnh.
- **Labels to fields / Prepare time series:** đổi cấu trúc wide/long, nhãn/field; không được tự hiểu mỗi cell mới đều có cùng time window.
- **Convert field type:** parse `"42"` từ string thành number có thể cho phép tính toán, nhưng parse sai tạo null/NaN.

**Mọi thao tác trên đều cần kiểm tra output data frame**, không chỉ nhìn panel “đẹp hơn”. Thêm một field tính toán cũng có thể tăng số series hiển thị ngoài dự kiến nếu không tổ chức/ẩn field bổ trợ đúng.

## 7. Chi tiết các transformation thường dùng và cạm bẫy

### 7.1. Add field from calculation

Chức năng này cho phép tạo numeric field bằng toán tử/phép tính giữa field hoặc phép tính trên một field, tùy chế độ mà phiên bản Grafana hỗ trợ.

Ví dụ từ bảng `used_bytes` và `capacity_bytes`, tạo:

\[
\text{used_ratio}=\frac{\text{used_bytes}}{\text{capacity_bytes}}
\]

Nếu `used_bytes=800`, `capacity_bytes=1000` thì field mới `used_ratio=0.8`. Đặt Unit Percent (0–1) để hiện 80%. **Chỉ đổi Unit cho used_bytes=800 sang Percent không tạo ra tỷ lệ 80%**.

Cần có quy tắc cho `capacity_bytes=0`, missing field, trùng hàng và capacity thay đổi theo thời gian. Tạo field mới trong Grafana không lưu field này vào backend metrics để panel khác tự dùng; muốn tái sử dụng nhất quán có thể cân nhắc query, recording rule hoặc nguồn có sẵn, tùy kiến trúc.

### 7.2. Reduce transformation và Value options của visualization

**Reduce transformation** thay kết quả nhiều mốc/series thành những giá trị tổng hợp theo phép tính đã chọn. Trong khi đó, một Stat/Gauge có thể hiển thị một calculation như **Last**, **Min**, **Max** từ series mà không cần thêm một Reduce transformation độc lập vào chuỗi.

Hai trường hợp đều **thay cách xác định giá trị đại diện mà người xem đọc**, khác với việc đặt Decimals. Tuy nhiên:

- Reduce transformation thay **frame mà bước tiếp theo trong panel xử lý**.
- Value options của một visualization có thể chỉ chọn **số đại diện để render**; không nhất thiết tạo field mới trong frame ở cùng vị trí pipeline.

Vì thế cần đọc **Transformations** và **Value options/Calculation** của panel khi kiểm chứng, đặc biệt với Stat, Gauge và Bar gauge.

### 7.3. Group by

Muốn tổng requests/s theo service từ dữ liệu mỗi pod, phép tổng `sum` thường hợp lý nếu các pod đếm request không trùng và cùng điểm instrument. Nhưng với p95 latency đã tính **riêng từng pod**, lấy trung bình p95 các pod rồi gắn tên “p95 toàn service” là **không đúng thống kê**.

Nếu cần p95 toàn service, phải tổng hợp từ **phân phối/histogram buckets** phù hợp, thường ở backend metrics. Group by ở panel không tự tái tạo phân phối từ các giá trị p95 riêng lẻ.

### 7.4. Join by field

Giả sử query A trả `service,error_ratio` và query B trả `service,owner`. Join theo `service` có thể tạo bảng:

| service | error_ratio | owner |
|---|---:|---|
| checkout | 0.025 | commerce |
| catalog | 0.004 | platform |

**Điều kiện:** mỗi bảng phải có khóa `service` nhất quán và tập hàng/khóa có ý nghĩa. Nếu B có **hai owner rows cho checkout**, join có thể làm nhân hàng hoặc kết quả tùy join mode. Nếu A trả 60 timestamp/service, join với B có thể tạo nhiều hàng theo thời gian; cần quyết định snapshot hay history.

Với nguồn khác nhau, cần kiểm tra quyền và tenant. Join ở Grafana **không bảo vệ** dữ liệu nhạy cảm được backend trả về; đó chỉ là một bước xử lý ở panel.

### 7.5. Filter fields / Filter data by values

Một số thao tác lọc **field/column**, số khác lọc **row/value**. Ví dụ:

- `Filter fields by name` chỉ giữ `service,error_ratio`, loại các field khác khỏi frame.
- `Filter data by values` chọn rows có `error_ratio >= 0.01`.

Hai thao tác này không tương đương việc **ẩn field bằng Field override/Column display** trong Table. Cấu hình ẩn hình thức có thể khiến field không được vẽ nhưng dữ liệu vẫn tồn tại trong result/query response; lọc qua transformation thay frame đầu vào của các bước sau, nhưng **vẫn không phải biện pháp bảo mật**.

### 7.6. Convert field type và dữ liệu timestamp

SQL/JSON có thể trả:

```json
{
  "site": "hanoi-edge",
  "time": "2026-12-08T03:05:00Z",
  "queue_depth": "42"
}
```

Muốn vẽ Time series phải có **field Time đúng kiểu** và **giá trị number**. Convert field type có thể parse `queue_depth` thành number 42 và `time` thành time; parse không hợp lệ có thể tạo null. Chọn Unit “items” cho chuỗi `"42"` **không đảm bảo** Grafana đã biến chuỗi thành number.

Khi parse thời gian, xác nhận timezone/định dạng; `03:05Z` tương ứng `10:05` tại UTC+07:00. Nếu sai timezone, biểu đồ có thể lệch mốc sự cố dù query vẫn trả bản ghi.

### 7.7. Organize fields: thao tác định dạng hay biến đổi?

**Organize fields by name** thường được đặt trong nhóm transformations vì nó có thể **đổi tên, ẩn và sắp xếp các field trong frame kết quả**. Nó không nhất thiết đổi numeric values, nhưng **thay cấu trúc dữ liệu hiển thị** và có thể tác động đến những bước biến đổi/field matching phía sau.

**Display name** trong Standard options chỉ đặt tên hiển thị của field; không tự đổi raw metric name hoặc data source schema. Tương tự, **ẩn một cột trong Table** để giảm nhiễu không đồng nghĩa xóa cột đó ở SQL database hay chặn quyền đọc nó.

Trong một số phiên bản, Organize fields có yêu cầu nhất định về số frame/query; khi dữ liệu nhiều frame, cần Merge/Join đúng cách trước hoặc dùng transformation khác. Đừng cho rằng thao tác rename/organize luôn giống nhau trên mọi visualization và phiên bản.

## 8. Transform tại backend hay trong panel?

Một câu hỏi thiết kế quan trọng: **nên tính ở Prometheus/SQL/LogQL trước hay lấy nhiều dữ liệu về rồi transform ở Grafana?**

| Tiêu chí | Backend query/aggregation | Grafana transformation |
|---|---|---|
| Dữ liệu đưa qua mạng | Có thể **ít hơn** nếu aggregate tại nguồn | Có thể cần nhiều rows/series tải về |
| Tái sử dụng | Biểu thức query/recording rule có thể tái sử dụng theo kiến trúc | Thường gắn với panel cụ thể |
| Ngữ nghĩa phép tính | Backend hiểu counter resets, histogram, index và thời gian | Cần tự giữ đúng đơn vị, time alignment và field shape |
| Chi phí | Backend phải thực thi query; có thể tối ưu theo engine | Tăng xử lý tại Grafana/browser và dữ liệu truyền |
| Join nhiều nguồn | Có thể khó nếu nguồn tách biệt | Transformations có thể hỗ trợ join sau khi nhận data frames |
| Rủi ro | Query sai/hút quá nhiều dữ liệu vẫn gây vấn đề | Join sai, duplicate, Reduce sai, null hoặc field type sai |

**Quy tắc thực dụng:** tính những gì **thuộc ngữ nghĩa metric/backend** ở nơi biết rõ nó: ví dụ `rate` của counter, `histogram_quantile`, lọc log/đếm log, SQL `GROUP BY`. Dùng Grafana transformations để **chuẩn bị shape cho visualization, ghép các bảng nhỏ, đặt field tính phụ hoặc chọn dữ liệu cần đọc**. Luôn cân nhắc cardinality, limits và khả năng kiểm chứng.

**Lưu ý:** “Được tính tại backend” không có nghĩa đã sửa dữ liệu backend. PromQL/LogQL query thường chỉ trả **kết quả tính toán**; ghi nhận kết quả lâu dài như recording rule hoặc thay instrumentation là workflow riêng.

## 9. Prometheus: từ counter đến tỷ lệ lỗi đúng nghĩa

Giả sử ứng dụng xuất counter `http_requests_total` với labels `service`, `environment` và `status`. Tất cả tên metric/label dưới đây là **giả định học tập**, phải xác minh trong Explore.

### 9.1. Tính throughput bằng query

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

Đây là **phép biến đổi dữ liệu ở tầng query**: counter tích lũy → requests/second tính trên cửa sổ 5 phút → tổng theo service. **Không thể chỉ đặt Unit requests/s lên `http_requests_total` raw** để nhận throughput.

### 9.2. Tính tỷ lệ HTTP 5xx bằng query

```promql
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

Query trả **tỷ số 0–1** khi tử/mẫu cùng population, tồn tại và mẫu số hợp lệ. Để hiển thị `2,5%` khi raw `0.025`, chỉ cần Unit **Percent (0.0–1.0)**. Nếu muốn field mới `error_percent=2.5`, phải nhân 100 **ở query hoặc transformation** và chọn Unit **Percent (0–100)**.

**Những điểm cần kiểm tra:** một metric có thể chưa bao gồm lỗi trước ingress; tập instance scrape có thể thiếu; một service có số request bằng 0 khiến phép chia không xác định; query không trả series không chứng minh tỷ lệ lỗi bằng 0.

### 9.3. Histogram p95 không nên tính từ p95 mỗi pod

Với classic histogram `http_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{environment="prod"}[5m]
    )
  )
)
```

Đây là phép tính backend từ các bucket, đầu ra thường theo **seconds**. Muốn đổi cách hiển thị giữa giây và mili giây, phải hiểu số raw cùng Unit; muốn có **giá trị số milliseconds mới** cần chuyển đổi thật sự (chẳng hạn nhân 1000 trước khi dùng downstream).

Không thay công thức bằng transformation **Mean(p95 by pod)** và gọi đó là p95 service. Cùng Unit seconds không cứu một phép thống kê không đúng.

## 10. Loki: log event khác series số được tổng hợp

LogQL:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

trả các **log records**, thích hợp với Logs visualization/Explore. Field options có thể đổi cách hiển thị timestamp, level hoặc text, nhưng không tự biến các sự kiện thành tốc độ lỗi.

Muốn **số dòng log chứa timeout trong mỗi cửa sổ 5 phút**:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Muốn **số dòng log timeout/giây**:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Hai metric query này tạo **những giá trị mới có đơn vị khác nhau**: lines/window so với lines/s. Không gắn Unit “requests/s” cho chúng nếu không có bảo đảm một dòng log = một request; một request có thể tạo nhiều log hoặc không có log nào.

Nếu cần bảng theo mức log, có thể parse JSON field `level` và aggregate ở LogQL/pipeline hoặc trong data frame khi khả dụng. Nhưng `level="error"` và `status=~"5.."` là hai khái niệm khác. Đổi Display name “ERROR log ratio” không tự có mẫu số để tạo tỷ lệ.

## 11. Tempo: định dạng span không biến trace thành chỉ số toàn dịch vụ

Một TraceQL tìm traces của service:

```traceql
{ resource.service.name = "checkout" }
```

Tempo trả trace/span theo khả năng search, phạm vi thời gian và sampling/retention. Một **span duration 800 ms** là thời lượng của span cụ thể; đổi formatter từ milliseconds sang seconds có thể làm người xem đọc **0,8 s** mà **không biến nó thành p95 của toàn bộ service**.

Nếu hệ thống triển khai có span metrics/metrics-generator phù hợp và dữ liệu đó được lưu vào backend metrics, mới có thể tính các time series như throughput, latency phân vị từ **tập đo được xác định**. Phải xác minh sampling, tài nguyên, duplicate spans và population; không dùng Reduce/Mean của vài traces tìm được để suy p95 production.

**Drilldown:** Một Time series p95 từ Prometheus có spike → mở Loki logs cùng `service` và time range → nếu log chứa `trace_id`, mở Tempo Trace view. Chuyển đổi presentation của các panel không làm tự sinh quan hệ giữa metrics, logs và traces; cần telemetry context và data links đúng.

## 12. SQL và dữ liệu kiểu bảng: query aggregate khác Table formatting

Giả sử PostgreSQL có bảng `http_request_events` chứa một hàng/request, với `created_at`, `service` và `status_code`. Query ví dụ:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (WHERE status_code BETWEEN 500 AND 599) AS error_count,
  COUNT(*) FILTER (WHERE status_code BETWEEN 500 AND 599)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_request_events
WHERE $__timeFilter(created_at)
GROUP BY service
ORDER BY service;
```

Đây là **PostgreSQL trong Grafana**; bảng, cột và dữ liệu là giả định, macro `$__timeFilter` phải được plugin hỗ trợ. Query đã tạo **request_count, error_count, error_ratio** ở backend. Unit Percent (0–1) chỉ **hiển thị** `error_ratio`; không cần nhân 100 trong SQL nếu chọn formatter phù hợp.

Nếu trả dữ liệu `request_count,error_count` rồi dùng Grafana **Add field from calculation** để chia, phép tính xảy ra ở tầng panel. Kết quả có thể giống nhau trong điều kiện dữ liệu hợp lệ, nhưng khác nơi thực thi, dạng frame trung gian và tính tái sử dụng. Cần kiểm tra `request_count=0`, dữ liệu null và kiểu numeric thay vì tin rằng phép chia luôn có nghĩa.

Khi data source trả **hàng triệu sự kiện**, nên tổng hợp theo `service` ở backend thay vì tải mọi sự kiện về Grafana để Group by nếu mục tiêu chỉ là một Table nhỏ. Đồng thời cấp tài khoản database quyền read-only/least privilege phù hợp.

## 13. Kiểm chứng đúng cách bằng Explore, Inspect và từng bước

Khi một giá trị trên Stat khác Time series/Table, **đừng sửa Unit hoặc màu để ép hai panel giống nhau**. Kiểm tra lần lượt:

1. **Explore nguồn:** chạy query tương đương, kiểm tra data source/tenant, labels, time range, result raw.
2. **Query inspector:** xem query thực gửi (bao gồm biến/macros sau nội suy khi có), response và trạng thái query tùy tính năng phiên bản/plugin.
3. **Panel data frame:** mở Inspect data/Table và nhìn field names, data types, số hàng/series, timestamps.
4. **Transformations:** kiểm tra **thứ tự từng bước**; tạm tắt/so kết quả trung gian khi editor hỗ trợ. Đặc biệt xem phép Join, Reduce, Calculate, Convert type và Filter.
5. **Value options:** với Stat/Gauge/Bar gauge, xem phép hiển thị **Last, Max, Min, Mean** và thời gian; không nhầm với Reduce transformation.
6. **Field config/Overrides:** xem Unit, Decimals, Display name, Mappings, Thresholds, Min/Max áp cho field nào.
7. **No data/staleness:** xem sample cuối, query result thiếu, lỗi datasource, khả năng ingest/traces sampling.
8. **Đối chiếu dữ liệu mẫu:** chạy hai–ba trường hợp có raw biết trước, giá trị tại ranh giới threshold và trường hợp mẫu số 0.
9. **Ghi rõ mô tả panel:** metric/nguồn, công thức, time window, Reduce, unit raw, giới hạn và tên biến.

**Lưu ý:** Trong một số phiên bản Grafana, Inspect data có tùy chọn dữ liệu đã/không áp transformations; mặc định và nút cụ thể có thể khác. Không khẳng định bất kỳ bảng Inspect nào cũng là raw response. Khi cần giá trị đầu vào độc lập, so lại query trong Explore và Query inspector.

### 13.1. Trình tự tìm nguyên nhân khi giá trị có vẻ sai

```mermaid
flowchart TD
    A[Giá trị panel khác mong đợi]
    B{Query raw trong Explore đúng?}
    C[Kiểm tra data source, scope,<br/>query, time, mẫu số]
    D{Frame sau transformations đúng?}
    E[Kiểm tra thứ tự, Join,<br/>Calculate, Reduce, Filter]
    F{Calculation của panel đúng?}
    G[Kiểm tra Last/Max/Mean,<br/>timestamp, freshness]
    H[Kiểm tra Unit, Decimals,<br/>Mappings, Thresholds, Overrides]
    I[So dữ liệu gốc → frame → display<br/>và lưu mô tả]
    A --> B
    B -->|Không| C --> I
    B -->|Có| D
    D -->|Không| E --> I
    D -->|Có| F
    F -->|Không| G --> I
    F -->|Có| H --> I
```

## 14. Những bẫy khi biến đổi dữ liệu

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng |
|---|---|---|
| Error ratio 0.025 hiển thị 0,025% | Unit Percent (0–100) thay vì (0–1) | Xem raw, đổi đúng Unit, không nhân 100 tùy tiện |
| Error ratio thành 250% | Nhân 100 ở query/Calculate nhưng vẫn dùng Unit Percent (0–1) | Xem field sau transform và Unit |
| Time series chỉ còn một điểm | Reduce transformation hoặc Instant query | Xem steps/Query type và frame |
| Stat “current” cao hơn Time series cuối | Stat dùng Max 1h, Time series dùng Last, hoặc range/window khác | Xem Value options, query và time override |
| Table đột nhiên mất service | Filter data by values hoặc Join loại row | So trước/sau transformations, join mode |
| Tổng request tăng gấp đôi sau Join | Khóa không duy nhất, quan hệ 1–n | Kiểm tra số hàng/khóa và group trước khi join |
| CPU 0.8 được ghi “80%” | Cores bị gắn Unit % nhưng không có capacity | Xác định mẫu số và tính tỷ lệ thật |
| p95 service thấp/cao bất thường | Trung bình các p95 pod hoặc không đúng bucket population | Truy vấn histogram đúng ở nguồn |
| Một field chuyển thành null | Convert field type parse sai, string rỗng hoặc chia 0 | Kiểm tra type/format/giá trị trước convert |
| No data biến thành 0 xanh | Fill null/value mapping che thiếu telemetry | Phân biệt 0 thật với missing |
| Logs hiện “requests/s” | Query LogQL là log lines/s, field Unit đặt sai | Đổi đúng tên/unit, không coi log là HTTP request |
| Một field bị format sai khi variable đổi | Override matcher quá rộng hoặc field name đổi | Kiểm tra tên field, labels và overrides |

### 14.1. Đừng biến No data thành “khỏe”

Ba trường hợp cần phân biệt:

- **0:** query trên dữ liệu hợp lệ trả giá trị số không.
- **Null/No data:** thiếu giá trị/series, có thể do scrape/ingest, filter, retention, quyền hoặc truy vấn sai.
- **Stale:** điểm cuối có từ lâu, dù Reduce `Last not null` vẫn hiển thị được.

Điền null bằng 0 qua transformation **làm thay đổi frame**, trong khi value mapping null thành chữ “0” **thay cách hiển thị**. Cả hai đều có thể **đánh lừa người trực** nếu không chứng minh thiếu mẫu thực sự tương đương không có sự kiện. Nên có trạng thái missing/freshness riêng và cách kiểm tra data source.

### 14.2. Field color không phải alert rule

Thresholds trên panel dùng để **định dạng màu/hiển thị**, không tự tạo rule gửi thông báo. Alerting có query, reduction, evaluation, pending period và trạng thái No Data/Error riêng. Nếu dashboard tô đỏ nhưng rule Alerting không tồn tại hoặc khác biểu thức/time window, **không thể suy rằng cảnh báo đã được gửi**.

## 15. Bảo mật và vòng đời cấu hình

### 15.1. Transformation không phải công cụ kiểm soát truy cập

Nếu query trả email, token hoặc thuộc tính nhạy cảm rồi dùng **Organize fields/Filter fields** để ẩn chúng khỏi Table, dữ liệu có thể vẫn tồn tại trong query response, Inspect, export hoặc data links tùy cấu hình. Hãy **loại bỏ field nhạy cảm ở query/source và áp phân quyền datasource/backend/tenant**.

Dashboard variables như `environment` và `service` chỉ giúp lọc query; chúng không ngăn người có khả năng sửa URL/query thử một giá trị ngoài dropdown. Quyền folder/dashboard và data source phải được cấu hình theo tổ chức, không dựa vào màu hay ẩn cột.

### 15.2. Provisioning và review

Với dashboard provisioned từ JSON hoặc được quản lý bằng mã, phần **transformations** và **fieldConfig.defaults/overrides** là hai lớp cấu hình có mục tiêu khác nhau. Khi code review, nên đánh dấu rõ:

- **Thay query/transformations:** có thể đổi tập dữ liệu, công thức, số hàng, phép Reduce và mức sử dụng tài nguyên.
- **Thay field display:** unit, decimals, title/legend, thresholds, mappings và colors; có thể đổi cách diễn giải hoặc quyết định trực dù raw không đổi.
- **Thay quyền/nguồn:** không thể được thay thế bằng hai loại trên.

Không tự nhập JSON transformation không được phiên bản Grafana hỗ trợ. Khi nâng cấp, export/import/provision dashboard cần kiểm tra lại thứ tự bước, schema, field matching và render; bản cấu hình cũ có thể có hành vi khác ở plugin mới.

## 16. Bài thực hành: tìm chỗ dữ liệu thực sự bị đổi

**Bối cảnh giả định:** nhóm SRE có dashboard `checkout`, metrics Prometheus, logs Loki, traces Tempo. Ban đầu, một Table nhận `service, error_count, request_count, p95_seconds` từ một nguồn bảng đã tổng hợp đúng. Người học cần tạo hai cách hiển thị **cùng tỷ lệ lỗi** mà không lẫn Unit với phép chia.

### Phần A — Từ dữ liệu nguồn đến field mới

1. Chuẩn bị bảng:

   | service | error_count | request_count | p95_seconds |
   |---|---:|---:|---:|
   | checkout | 5 | 200 | 0.320 |
   | catalog | 2 | 500 | 0.145 |

2. Trong Explore hoặc Panel editor, xác minh field numeric và kiểu time/filter của nguồn.
3. Dùng **Add field from calculation** tính `error_ratio = error_count/request_count` (nếu nguồn hỗ trợ trực tiếp bằng query cũng có thể tính ở query rồi so).
4. Đối chiếu raw mới: checkout `5/200 = 0.025`; catalog `2/500 = 0.004`.
5. Đặt **Unit Percent (0.0–1.0)** cho `error_ratio`, Decimals 1; kiểm tra hiển thị 2,5% và 0,4% dù frame vẫn giữ ratio.
6. Tạo `error_percent = error_ratio × 100`, Unit Percent (0–100); kiểm tra cùng text nhưng raw mới 2.5 và 0.4.

### Phần B — Thay số hàng, thứ tự transformations và phép Reduce

7. Thêm Filter theo `error_ratio >= 0.01`; bảng chỉ còn checkout. Nêu vì sao raw 0.025 không đổi nhưng dữ liệu của panel đổi.
8. Chuyển Filter đứng trước Calculate tạo `error_ratio`; quan sát vì sao phải đổi lại thứ tự hoặc dùng field đã tồn tại.
9. Thử Reduce Last/Max từ một series có bốn điểm tỷ lệ lỗi (1%, 7%, 3%, 2%); giải thích vì sao giá trị đại diện khác nhau.
10. Thêm Table thông tin owner và Join theo `service`; cố ý có hai owner rows cho checkout trong dữ liệu mô phỏng, kiểm tra nguy cơ nhân hàng và cách làm khóa duy nhất.
11. Dùng Organize fields sắp thứ tự/ẩn cột phụ trợ; so với chỉ đổi Display name hoặc ẩn cột bằng trình bày, ghi chú sự khác nhau ở frame.

### Phần C — Metrics, logs, traces và khả năng quan sát lỗi

12. Tạo Time series từ PromQL `rate(http_requests_total[5m])`; so với raw counter để chứng minh đổi Unit không tính rate.
13. Truy vấn Loki cả **log records timeout** và **metric query count_over_time**; ghi rõ đơn vị event vs lines/window.
14. Mở một trace Tempo và xem duration của span; giải thích vì sao không dùng phép Reduce vài span thành p95 toàn service.
15. Thử dữ liệu thiếu: `request_count=0`, một service No data hoặc một mẫu stale; xác minh panel không tự hiển thị 0% khỏe.
16. Liên kết từ Time series 5xx spike đến Loki logs cùng `service`/time range và đến Tempo qua `trace_id` nếu có, kiểm tra quyền backend và retention.
17. Lưu dashboard kèm mô tả: query, transformations theo thứ tự, giá trị raw/hiển thị, unit, ngưỡng và giới hạn dữ liệu.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Phân biệt lớp | Nêu được query result, data frame, transformations, field options và render |
| Tính field | Tính checkout 5/200=0.025, catalog 2/500=0.004 |
| Format | Hiển thị 2,5% từ raw 0.025 mà không cần nhân 100 |
| Thay dữ liệu | Tạo raw 2.5 bằng Calculate, Reduce hoặc Filter thay frame theo mục tiêu |
| Thứ tự | Giải thích vì sao Filter field chưa tạo không thể chạy trước Calculate |
| Join | Kiểm tra khóa, cardinality và hàng bị nhân |
| Metrics/logs/traces | Không nhầm counter/rate, log lines/requests, span duration/p95 |
| Dữ liệu thiếu | Phân biệt null, No data, 0, stale |
| Vận hành | Có Explore/Inspect đối chiếu và quyền/provisioning phù hợp |

## 17. Tự kiểm tra

1. `error_ratio=0.025` hiển thị `2,5%` nhờ Unit: có phép tính nhân 100 trong data frame không?
2. Nếu Add field from calculation nhân 100, nên chọn Unit Percent (0–1) hay Percent (0–100)?
3. Transform Filter chỉ giữ service có tỷ lệ lỗi lớn hơn 1%: số raw của những hàng còn lại có đổi không? Tập dữ liệu panel có đổi không?
4. Vì sao Reduce Mean của các tỷ lệ tại nhiều mốc có thể khác `sum(errors)/sum(requests)`?
5. Tại sao Organize fields thuộc nhóm transformations dù nó có thể chỉ rename/hide/reorder?
6. Join hai bảng theo `service` khi một bảng có nhiều hàng cùng khóa sẽ gây rủi ro gì?
7. Chọn Unit requests/s cho counter thô có tạo được throughput không?
8. Một trace có span 800 ms. Có thể gọi đây là p95 latency của service bằng cách đổi Unit không?
9. Vì sao ẩn cột chứa email trong Table không phải biện pháp bảo mật dữ liệu?
10. Khi Stat và Time series khác số, nên kiểm tra những lớp nào trước khi chỉnh thresholds?

**Gợi ý:** (1) không, formatter chỉ đổi cách hiện; (2) Percent 0–100 vì raw mới 2.5; (3) số còn lại không đổi nhưng hàng/frame đổi; (4) mẫu số từng mốc khác nhau; (5) đổi cấu trúc frame, khác field display; (6) nhân hàng/ghép sai; (7) không, cần `rate`; (8) không; (9) response/quyền vẫn có thể chứa email; (10) query, time, transformations, calculation, raw Unit và config.

## 18. Ghi nhớ

**Transformations** của Grafana thao tác trên **data frame sau query**: chúng có thể tính field mới, lọc rows, đổi schema, giảm series, nhóm hoặc kết hợp nhiều kết quả. **Field options/Overrides** chủ yếu thao tác trên **cách hiển thị**: Unit, Decimals, Display name, Color, Thresholds, Value mappings, Min/Max. Cả hai lớp đều có thể làm người đọc thấy kết quả khác, nhưng chỉ query/transformations và các phép reduction thích hợp mới **thay giá trị/tập dữ liệu được tính cho panel**; không lớp nào tự ghi ngược vào metrics/logs/traces ở backend. Để phân tích sự cố đúng, hãy kiểm chứng **nguồn → query → frame trước/sau từng transform → value calculation → formatter → visualization**, đồng thời giữ rõ đơn vị, mẫu số, time range, No data, quyền và đường drilldown sang các tín hiệu khác.
