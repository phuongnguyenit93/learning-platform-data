# fill(), interpolate và phân biệt điền thiếu với nội suy

> **Chương:** Flux nâng cao (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB; thực hành thu thập bằng Telegraf, lưu giữ và tối ưu vận hành.

## 1. Hai loại thiếu dữ liệu cần xử lý khác nhau

Một cảm biến nhiệt độ dự kiến gửi số đo mỗi 5 phút. Truy vấn nhận được các điểm:

| Thời điểm | Nhiệt độ |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | Không có hàng |
| 10:15 | 26 |
| 10:20 | Hàng có giá trị null |
| 10:25 | 30 |

Ở đây có hai tình huống khác nhau:

1. **Thiếu hàng tại một timestamp:** không có record 10:10 trong stream. Muốn tạo một record ở nhịp 5 phút, cần nội suy thời gian.
2. **Hàng đã tồn tại nhưng giá trị null:** có record 10:20, nhưng cột giá trị rỗng. Muốn thay giá trị null, dùng hàm fill.

Trong Flux, hai phép biến đổi có nhiệm vụ khác nhau:

- `fill()` thay null trong một cột của **những hàng đã tồn tại**. Có thể gán một giá trị cố định hoặc lấy giá trị non-null trước đó.
- `interpolate.linear()` chèn **những hàng mới** tại các mốc thời gian cách đều và tính giá trị từ hai điểm lân cận.

Không dùng hai hàm thay thế cho nhau. `fill()` không tự tạo timestamp bị thiếu; `interpolate.linear()` không phải phép thay mọi null bằng giá trị trước hoặc số 0.

```mermaid
flowchart TD
    A["Flux stream"] --> B{"Dữ liệu thiếu kiểu nào?"}
    B -->|"Có row, value = null"| C["fill(value: ...) hoặc fill(usePrevious: true)"]
    B -->|"Không có row ở timestamp dự kiến"| D["interpolate.linear(every: ...)"]
    C --> E["Stream đã thay null"]
    D --> F["Stream có thêm row nội suy"]
    E --> G["Kiểm tra chất lượng / xuất kết quả"]
    F --> G
```

## 2. fill(): thay null trong hàng đã tồn tại

Hàm `fill()` thay thế các giá trị null trong một cột. Mặc định nó thao tác trên cột `_value`; có thể chỉ định cột khác bằng tham số `column`.

### 2.1. Thay null bằng giá trị cố định

```flux
data
  |> fill(value: 0.0)
```

Ví dụ đầu vào:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | null | app01 |
| 10:02 | 19.1 | app01 |

Sau `fill(value: 0.0)`:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | 0.0 | app01 |
| 10:02 | 19.1 | app01 |

Kiểu của giá trị thay thế phải tương thích với kiểu cột. Nếu `_value` là float, dùng `0.0`; nếu là integer, dùng giá trị integer phù hợp. Không dùng số 0 chỉ để loại null khỏi biểu đồ: số 0 có thể mang ý nghĩa nghiệp vụ hoàn toàn khác với “không có phép đo”.

### 2.2. Lặp giá trị non-null trước đó

```flux
data
  |> fill(usePrevious: true)
```

Ví dụ:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | null |
| 10:10 | null |
| 10:15 | 26 |

Kết quả:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 20 |
| 10:10 | 20 |
| 10:15 | 26 |

Nếu hàng đầu tiên của table là null và chưa có giá trị non-null trước đó trong table, nó vẫn null. Giá trị trước đó không được lấy từ table khác, vì mỗi table được xử lý riêng theo group key.

### 2.3. Điền null ở cột khác

`fill()` không chỉ dành cho `_value`:

```flux
data
  |> fill(column: "quality", value: "unknown")
```

Ví dụ này thay null trong cột `quality` bằng chuỗi `unknown`. Giá trị thay thế phải đúng kiểu của cột được chỉ định. Nếu cần điền hai cột, có thể dùng hai bước fill riêng:

```flux
data
  |> fill(column: "quality", value: "unknown")
  |> fill(column: "site", value: "unassigned")
```

### 2.4. fill() không tạo hàng cho khoảng thời gian không có record

Giả sử stream có hai hàng ở 10:00 và 10:10, không có hàng ở 10:05:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:10 | 24 |

`fill(usePrevious: true)` không tạo hàng 10:05, vì không có hàng nào tại timestamp đó để thay null. Kết quả vẫn chỉ có hai hàng. Đây là khác biệt quan trọng nhất giữa fill và interpolation.

### 2.5. Phạm vi theo group key

`fill()` hoạt động trong từng table, không lấy giá trị từ một series khác. Nếu dữ liệu được group theo `host`:

- Giá trị trước của `app01` chỉ điền null trong table `app01`.
- Giá trị của `app02` không thể điền null của `app01`.
- Nếu đổi group key trước khi fill, phạm vi chia sẻ giá trị trước đó cũng thay đổi.

Vì vậy, hãy kiểm tra group key khi một giá trị dường như bị lan sang thiết bị hoặc site khác. Dùng `keys()` để xem các cột đang phân nhóm; chỉ regroup khi thật sự muốn thay đổi phạm vi điền.

## 3. interpolate.linear(): chèn hàng ở các mốc bị thiếu

Hàm `interpolate.linear()` thuộc package `interpolate`. Nó thêm hàng tại các khoảng thời gian đều nhau và tính giá trị bằng nội suy tuyến tính.

### 3.1. Điều kiện đầu vào

Hàm yêu cầu:

- Có cột `_time` kiểu time.
- Có cột `_value` kiểu float.
- Tất cả các cột khác ngoài `_time` và `_value` phải thuộc group key.
- Mỗi table biểu diễn một chuỗi độc lập; group key phải giữ đủ chiều nhận diện chuỗi như host, device, site hoặc sensor.
- Tham số `every` xác định khoảng cách giữa các mốc thời gian được chèn.

Ví dụ dữ liệu:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:05 | 20 |
| 10:15 | 40 |

Gọi:

```flux
import "interpolate"

data
  |> interpolate.linear(every: 5m)
```

Kết quả:

| _time | _value | Nguồn |
| --- | ---: | --- |
| 10:00 | 10 | Đo thực |
| 10:05 | 20 | Đo thực |
| 10:10 | 30 | Nội suy |
| 10:15 | 40 | Đo thực |

Hàm đã chèn một hàng ở 10:10; nó không sửa hai giá trị đo gốc.

### 3.2. Công thức nội suy tuyến tính

Với hai điểm mốc:

- Điểm trái: thời gian `t0`, giá trị `v0`.
- Điểm phải: thời gian `t1`, giá trị `v1`.
- Thời điểm cần nội suy: `t`, nằm giữa `t0` và `t1`.

Giá trị ước lượng:

\[
v(t)=v_0+(v_1-v_0)\frac{t-t_0}{t_1-t_0}
\]

Ví dụ 10 ở 10:00 và 40 ở 10:15. Tại 10:05, thời gian đã đi được một phần ba khoảng, nên:

\[
v(10{:}05)=10+(40-10)\times\frac{5}{15}=20
\]

Tại 10:10:

\[
v(10{:}10)=10+30\times\frac{10}{15}=30
\]

Nội suy dựa trên thời gian thực giữa hai mốc, không phải luôn lấy trung bình cộng đơn giản của hai giá trị. Nếu hai điểm cách nhau không đều, tỷ lệ thời gian cũng không đều.

### 3.3. Không ngoại suy ở đầu và cuối chuỗi

Nội suy cần hai điểm mốc, một ở trước và một ở sau thời điểm cần chèn. Vì vậy:

- Không có điểm trước đầu tiên: không thể suy ra các giá trị trước điểm đầu.
- Không có điểm sau cuối cùng: không thể suy ra các giá trị sau điểm cuối.
- Chỉ có một điểm trong table: không có đoạn để nội suy.
- Không có table/series nào: không có dữ liệu để tạo chuỗi mới.

`interpolate.linear()` không phải công cụ dự đoán tương lai hay khôi phục dữ liệu trước khi sensor bắt đầu hoạt động. Nó chỉ ước lượng bên trong khoảng được bao bởi các điểm mốc có sẵn.

## 4. Kết hợp aggregateWindow() và interpolate.linear()

Trong metrics và cảm biến, dữ liệu raw thường không đến đúng nhịp hoàn toàn. Có thể tổng hợp theo cửa sổ trước, sau đó nội suy những timestamp bị thiếu trong chuỗi aggregate.

Ví dụ: tạo chuỗi nhiệt độ trung bình mỗi 5 phút, riêng cho từng site và device:

```flux
import "interpolate"

from(bucket: "sensors")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(
      every: 5m,
      fn: mean,
      createEmpty: false,
  )
  |> keep(columns: ["_time", "_value", "site", "device"])
  |> group(columns: ["site", "device"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

Giải thích thứ tự:

1. `range()` giới hạn khoảng đọc.
2. `filter()` chọn đúng measurement và field.
3. `aggregateWindow()` tính mean cho từng cửa sổ 5 phút. `createEmpty: false` giữ các cửa sổ có kết quả; các khoảng không có record sẽ được xử lý bởi bước interpolation sau.
4. `keep()` loại metadata không cần và chỉ giữ timestamp, value cùng các chiều nhận diện.
5. `group()` đảm bảo mỗi cặp site/device là một chuỗi riêng.
6. `sort()` sắp xếp theo thời gian trong từng table.
7. `interpolate.linear()` chèn các timestamp thiếu theo nhịp 5 phút giữa các điểm có sẵn.

### 4.1. Vì sao phải giữ group key đúng?

Hàm nội suy yêu cầu mọi cột ngoài `_time` và `_value` phải thuộc group key. Trong ví dụ, `site` và `device` được giữ lại và đưa vào group key. Nhờ vậy, điểm của sensor A không được dùng làm mốc nội suy cho sensor B.

Nếu table còn cột phụ như `firmware_version` hoặc `rack` mà cột đó không thuộc group key, hàm có thể báo lỗi. Hãy:

- Bỏ cột phụ bằng `keep()` nếu không cần ở output.
- Hoặc đưa cột đó vào `group(columns: [...])` nếu nó thực sự định danh một chuỗi riêng.

Không đưa các chiều không cần thiết vào group key chỉ để làm hàm chạy; điều đó có thể chia dữ liệu thành quá nhiều table và làm giảm số điểm mốc có thể nội suy.

### 4.2. Cửa sổ thời gian và timestamp aggregate

`aggregateWindow()` mặc định đặt timestamp của kết quả theo `_stop` của cửa sổ. Với `every: 5m`, cửa sổ 10:00–10:05 thường có timestamp 10:05. `interpolate.linear(every: 5m)` tạo các mốc tiếp theo theo nhịp thời gian của stream.

Nếu consumer kỳ vọng timestamp là đầu cửa sổ, có thể đặt `timeSrc: "_start"` trong `aggregateWindow()`. Chọn một quy ước và giữ nhất quán giữa dashboard, query và alert; không so sánh hai chuỗi nếu một chuỗi gắn nhãn đầu cửa sổ còn chuỗi kia gắn nhãn cuối cửa sổ.

### 4.3. Không bật createEmpty chỉ vì muốn có hàng trống

`aggregateWindow(createEmpty: true)` có thể tạo empty tables cho aggregate functions, nhưng empty table không đồng nghĩa với một row có `_time` và `_value` null. `fill()` không tự biến empty table thành các row theo từng timestamp. `interpolate.linear()` cần các điểm mốc có hàng thực để nội suy.

Với pipeline nội suy giữa các điểm quan sát, thường dùng `createEmpty: false` rồi để `interpolate.linear()` chèn các mốc còn thiếu giữa hai điểm. Nếu cần tạo một lịch đầy đủ ngay cả khi toàn bộ series không có record, phải tạo skeleton/time grid và danh sách series ở một bước riêng.

## 5. So sánh fill() và interpolate.linear()

| Tiêu chí | `fill()` | `interpolate.linear()` |
| --- | --- | --- |
| Đối tượng xử lý | Giá trị null trong hàng đã tồn tại | Timestamp/hàng còn thiếu giữa các điểm |
| Tạo hàng mới | Không | Có |
| Cần cột `_time` | Không bắt buộc cho mọi trường hợp fill | Có |
| Kiểu `_value` | Kiểu của cột thay thế phải tương thích | Bắt buộc float |
| Điểm mốc trước và sau | Không cần với giá trị cố định; previous cần giá trị trước | Cần hai điểm mốc để nội suy |
| Xử lý đầu/cuối chuỗi | Null đầu table không có previous vẫn null | Không ngoại suy ngoài hai điểm đầu/cuối |
| Ảnh hưởng group key | Điền trong từng table | Mỗi table là một chuỗi; mọi cột khác time/value phải thuộc group key |
| Dùng cho | Null do phép biến đổi/nguồn dữ liệu | Thiếu timestamp theo chu kỳ đều |

### 5.1. Ví dụ đặt cạnh nhau

Stream có các hàng:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:05 | null |
| 10:15 | 40 |

`fill(usePrevious: true)` thay giá trị null ở hàng 10:05 thành 10. Nó giữ nguyên số hàng.

Nếu hàng 10:05 hoàn toàn không tồn tại:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:15 | 40 |

`interpolate.linear(every: 5m)` chèn hàng 10:05 với giá trị 20 và giữ nguyên hai điểm gốc. Hai trường hợp đầu vào khác nhau nên kết quả đúng cũng khác nhau.

## 6. Kiểu dữ liệu, group key và chuẩn bị stream

### 6.1. _value phải là float

`interpolate.linear()` yêu cầu cột `_value` có kiểu float. Nếu field nguồn là integer và nội suy có ý nghĩa, chuyển kiểu trước khi gọi:

```flux
import "interpolate"

data
  |> map(fn: (r) => ({r with _value: float(v: r._value)}))
  |> interpolate.linear(every: 1m)
```

Chuyển kiểu chỉ hợp lý khi giá trị có thể được xem như đại lượng liên tục. Không ép kiểu một event ID, mã trạng thái hoặc counter rời rạc sang float chỉ để vượt qua yêu cầu kiểu dữ liệu.

### 6.2. Mọi cột ngoài _time và _value phải nằm trong group key

Đầu vào ví dụ có:

| _time | _value | host | region |
| --- | ---: | --- | --- |
| 10:00 | 10.0 | app01 | ap-southeast |
| 10:05 | 20.0 | app01 | ap-southeast |

Nếu `host` và `region` còn trong schema nhưng không thuộc group key, `interpolate.linear()` không thỏa điều kiện đầu vào. Có thể đặt group key rõ ràng:

```flux
data
  |> group(columns: ["host", "region"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

Group key xác định ranh giới chuỗi. Nếu chỉ group theo host mà cùng host có dữ liệu từ hai region, các điểm có thể bị đưa chung một chuỗi. Ngược lại, thêm một tag có cardinality rất cao vào group key sẽ tạo nhiều table nhỏ và ít điểm mốc hơn. Chọn đúng tập cột định danh một chuỗi.

### 6.3. Sắp xếp theo thời gian

Nội suy là phép biến đổi theo thời gian; bảo đảm từng table có thứ tự tăng dần theo `_time` trước khi gọi. Đặc biệt, `group()` có thể thay đổi thứ tự hàng, nên đặt `sort(columns: ["_time"])` sau khi regroup.

### 6.4. Giữ dữ liệu raw để đối chiếu

Giá trị nội suy là giá trị tổng hợp/ước lượng, không phải point cảm biến đã ingest. Với dashboard hoặc phân tích có yêu cầu truy vết, giữ một luồng raw riêng hoặc lưu provenance ở tầng ứng dụng. Đừng ghi đè raw points bằng kết quả đã nội suy nếu không có chính sách lưu trữ và khả năng tái tạo rõ ràng.

## 7. Khi nào dùng fill, khi nào dùng interpolate?

| Tình huống | Nên dùng | Vì sao |
| --- | --- | --- |
| Hàng tồn tại, cột value là null | `fill(value: ...)` hoặc `fill(usePrevious: true)` | Có hàng để thay giá trị |
| Mất timestamp theo chu kỳ giữa hai điểm đo | `interpolate.linear(every: ...)` | Cần chèn hàng mới theo nhịp |
| Trạng thái bật/tắt giữ nguyên cho tới event tiếp theo | `fill(usePrevious: true)` nếu semantics cho phép | Trạng thái trước vẫn còn hiệu lực |
| Nhiệt độ/độ ẩm thiếu một vài chu kỳ ngắn | `interpolate.linear()` nếu giả định tuyến tính hợp lý | Ước lượng giữa hai phép đo |
| Event count, login, giao dịch hoặc alarm | Giữ missing/unknown; chỉ dùng 0 khi đã xác nhận không có event | Nội suy tạo event count giả |
| Sensor mất mạng ở cuối khoảng truy vấn | Không nội suy; đánh dấu stale/offline | Không có điểm mốc bên phải |
| Một device chưa từng gửi dữ liệu | Registry/time grid riêng | Không có table để fill hoặc interpolate |
| Counter có reset hoặc wrap | Xử lý reset/rate riêng trước | Đường tuyến tính có thể tạo tốc độ giả |

### 7.1. Không nội suy qua outage dài mà không có giới hạn

`interpolate.linear(every: 1m)` có thể chèn rất nhiều hàng nếu hai điểm cách nhau lâu. Nếu sensor mất kết nối 8 giờ, một query có thể tạo hàng trăm mốc ước lượng. Chỉ nội suy khi khoảng cách giữa hai điểm nằm dưới ngưỡng nghiệp vụ; nếu cần giới hạn gap, kiểm tra khoảng cách giữa hai điểm ở tầng xử lý trước hoặc sau nội suy.

Không có nghĩa vụ nghiệp vụ nào cho phép một giá trị cũ kéo dài vô hạn. Với cảnh báo sensor offline, hãy dùng heartbeat, last-seen timestamp hoặc freshness check độc lập. Không dùng interpolation để biến outage thành đường biểu đồ trơn.

### 7.2. Không dùng tuyến tính cho dữ liệu rời rạc

Ví dụ trạng thái cửa là `0` (đóng) hoặc `1` (mở). Nếu cửa đổi từ 0 sang 1, nội suy có thể tạo 0.25, 0.5, 0.75 — các giá trị không có ý nghĩa. Với trạng thái rời rạc, dùng previous nếu trạng thái được giữ cho tới event tiếp theo, hoặc để khoảng trống hiển thị unknown.

Tương tự, event count, số giao dịch, số lỗi và mã trạng thái không phải đại lượng liên tục. Không nội suy chúng như nhiệt độ.

## 8. Quy trình thực hành xử lý khoảng trống

### Bước 1: xác định hàng có tồn tại hay không

Trước khi chọn hàm, xem stream thực tế:

- Có timestamp nhưng value null: đây là null trong row.
- Không có timestamp dự kiến: đây là missing row.
- Không có table cho một host/device: series không xuất hiện trong query.

Ba trường hợp này không thể giải quyết bằng một lệnh fill duy nhất.

### Bước 2: giữ raw series và chọn khoảng thời gian

```flux
raw =
  from(bucket: "sensors")
    |> range(start: -12h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temperature_c")
```

Giữ khoảng thời gian đủ dài để có hai điểm mốc bao quanh vùng muốn nội suy. Nếu truy vấn cắt sát vào vùng mất dữ liệu, điểm mốc bên trái hoặc bên phải có thể nằm ngoài range và không còn dùng được.

### Bước 3: tổng hợp về nhịp đều và nội suy

```flux
import "interpolate"

raw
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value", "site", "device"])
  |> group(columns: ["site", "device"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

Pipeline này chỉ nội suy khoảng trống nằm giữa các cửa sổ có kết quả. Nó không tạo chuỗi cho device không có bất kỳ record nào trong range.

### Bước 4: điền null còn lại theo chính sách riêng

Nếu kết quả sau một bước biến đổi có các hàng hiện hữu với null và nghiệp vụ yêu cầu thay bằng một giá trị cụ thể, mới áp dụng `fill()`:

```flux
data
  |> fill(value: 0.0)
```

Không ghép `fill(value: 0.0)` vào mọi pipeline nội suy theo thói quen. Hãy xác định null đó có thật sự có nghĩa là zero hay không. Nếu cần phân biệt “đã nội suy”, “đã điền null” và “đo thực”, phải giữ provenance ở tầng downstream.

## 9. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `fill()` chạy nhưng timestamp bị thiếu vẫn không xuất hiện | `fill()` chỉ thay null trong hàng hiện hữu | Dùng `interpolate.linear()` cho khoảng thiếu timestamp nằm giữa hai mốc |
| `interpolate.linear()` báo thiếu cột `_time` hoặc `_value` | Stream không có schema bắt buộc | Giữ hai cột này trước khi nội suy |
| Lỗi kiểu dữ liệu tại `_value` | `_value` không phải float | Chuyển sang float nếu ý nghĩa dữ liệu cho phép |
| Lỗi vì cột khác không nằm trong group key | Tag/dimension còn trong schema nhưng chưa được group | Dùng `group(columns: [...])` với các cột định danh series |
| Giá trị host này xuất hiện ở host khác | Group key bị gộp sai | Group theo host/device/site trước nội suy |
| Không có hàng mới ở đầu hoặc cuối range | Thiếu một điểm mốc để nội suy | Mở rộng range nếu có dữ liệu thật; không ngoại suy khi không có cơ sở |
| Không có kết quả cho device offline hoàn toàn | Không có table/điểm mốc | Ghép với registry hoặc time grid ở tầng khác |
| Số hàng tăng rất mạnh | Khoảng cách giữa hai điểm quá dài hoặc every quá nhỏ | Giới hạn gap, tăng every hoặc bỏ nội suy khoảng outage dài |
| Kết quả sau group không đúng thứ tự | `group()` không đảm bảo sort | Gọi `sort(columns: ["_time"])` |
| Giá trị nội suy không hợp lý với trạng thái/counter | Giả định tuyến tính không phù hợp | Dùng fill phù hợp hoặc giữ missing/unknown |

## 10. Bài tập tự kiểm tra có đáp án

**Câu 1.** Một table có hàng lúc 10:00 với value 10, hàng 10:05 với value null và hàng 10:10 với value 20. Dùng hàm nào để thay null ở 10:05 bằng 10?  
**Đáp án:** `fill(usePrevious: true)`. Hàng 10:05 đã tồn tại; chỉ cần thay giá trị null.

**Câu 2.** Table chỉ có hai hàng 10:00 = 10 và 10:10 = 20. Muốn thêm hàng 10:05 = 15, dùng gì?  
**Đáp án:** `interpolate.linear(every: 5m)` sau khi import package `interpolate`, đảm bảo `_time` và `_value` kiểu float.

**Câu 3.** Vì sao `fill(value: 0.0)` không tạo được hàng ở 10:05 nếu stream không có row tại thời điểm đó?  
**Đáp án:** Fill chỉ thay null trong hàng hiện hữu; nó không tạo timestamp hoặc row mới.

**Câu 4.** `interpolate.linear()` có thể nội suy giá trị đầu tiên trước điểm đầu tiên không?  
**Đáp án:** Không. Cần hai điểm mốc nằm hai phía; hàm không ngoại suy ở biên.

**Câu 5.** Vì sao `interpolate.linear()` yêu cầu các cột ngoài `_time` và `_value` nằm trong group key?  
**Đáp án:** Để mỗi table biểu diễn một chuỗi độc lập và giá trị nội suy không trộn giữa các series.

**Câu 6.** `_value` là integer; có thể ép thành float không?  
**Đáp án:** Có thể nếu dữ liệu là đại lượng liên tục và phép chuyển kiểu có ý nghĩa; không ép mã trạng thái hoặc ID rời rạc chỉ để chạy hàm.

**Câu 7.** Một sensor không có bất kỳ điểm nào trong time range. `interpolate.linear()` có tạo chuỗi cho sensor đó không?  
**Đáp án:** Không. Không có table/điểm mốc để nội suy; cần registry hoặc time grid riêng.

**Câu 8.** Vì sao không nên nội suy event count hoặc trạng thái cửa?  
**Đáp án:** Đây là dữ liệu rời rạc; giá trị trung gian như 0.4 event hoặc cửa mở 0.5 không có ý nghĩa.

## 11. Phạm vi phiên bản và tương thích

- Package `interpolate` được giới thiệu từ Flux 0.87.0. Kiểm tra phiên bản Flux được nhúng trong InfluxDB server trước khi triển khai; không chỉ kiểm tra tên phiên bản server.
- Tài liệu package liệt kê hỗ trợ cho các bản InfluxDB OSS 1.7/1.8/1.11 và 2.0–2.7, cùng các bản Cloud/Enterprise tương ứng. Các bản build hoặc dịch vụ quản lý có thể khác nhau; thử query nhỏ trên đúng endpoint trước khi đưa vào dashboard.
- Flux hiện ở chế độ bảo trì. InfluxDB 3 không hỗ trợ Flux chính thức; khi chuyển sang InfluxDB 3, phải chuyển logic fill/interpolation sang SQL hoặc xử lý ở tầng ứng dụng.

Đừng coi việc query Flux chạy được trên một bản server là cam kết API/stdlib sẽ tiếp tục được mở rộng. Với hệ thống mới, xác định chiến lược truy vấn dài hạn và giữ phần nội suy có thể kiểm thử độc lập.

## 12. Checklist chọn đúng phép biến đổi

- [ ] Xác định thiếu row, null trong row hay thiếu cả series.
- [ ] Dùng `fill(value:)` khi null cần thay bằng hằng số có ý nghĩa.
- [ ] Dùng `fill(usePrevious: true)` khi giá trị trước vẫn còn hiệu lực và nằm trong cùng table.
- [ ] Dùng `interpolate.linear()` khi cần chèn timestamp đều giữa hai điểm mốc.
- [ ] Đảm bảo `_time` có mặt và `_value` là float.
- [ ] Đưa mọi cột ngoài `_time`/`_value` vào group key.
- [ ] Group theo đúng host/device/site để không trộn các chuỗi.
- [ ] Sort theo `_time` sau khi regroup.
- [ ] Chọn every khớp cadence mong muốn và kiểm soát độ dài gap.
- [ ] Không ngoại suy ở đầu/cuối chuỗi hoặc tạo dữ liệu cho series hoàn toàn vắng mặt.
- [ ] Giữ raw data và đánh dấu provenance nếu consumer cần phân biệt đo thực với giá trị tổng hợp.
- [ ] Không dùng nội suy cho trạng thái rời rạc, event count hoặc counter có reset.

### Tài liệu tham khảo chính thức

1. [Flux — fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/): thay null bằng giá trị cố định hoặc giá trị non-null trước đó.
2. [InfluxDB OSS 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): fill không tạo empty time windows; chỉ thay null trong hàng hiện hữu.
3. [Flux — interpolate package](https://docs.influxdata.com/flux/v0/stdlib/interpolate/): package, phiên bản Flux và phạm vi hỗ trợ.
4. [Flux — interpolate.linear()](https://docs.influxdata.com/flux/v0/stdlib/interpolate/linear/): điều kiện _time/_value float/group key và ví dụ chèn hàng đều.
5. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/): createEmpty, timeSrc/timeDst và hành vi của aggregate/selector trên empty windows.
6. [InfluxData — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): trạng thái bảo trì của Flux và phạm vi sản phẩm.

**Ghi nhớ:** `fill()` thay null trong hàng đã tồn tại; `interpolate.linear()` chèn hàng mới ở nhịp đều và ước lượng giá trị giữa hai điểm mốc. Nội suy cần `_time`, `_value` float và group key đúng; nó không ngoại suy ở biên, không tạo series chưa từng có dữ liệu và không biến giá trị ước lượng thành phép đo thật.

