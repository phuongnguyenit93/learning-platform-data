# fill(), khoảng dữ liệu trống và giới hạn của phép điền

> **Chương:** InfluxQL  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Khoảng trống trong chuỗi thời gian là gì?

Một cảm biến nhiệt độ gửi số đo mỗi 5 phút. Dashboard muốn hiển thị biểu đồ liên tục theo từng khoảng 5 phút, nhưng tại một số thời điểm cảm biến mất mạng hoặc không gửi dữ liệu. Khi truy vấn bằng InfluxQL, các khoảng không có điểm có thể xuất hiện dưới dạng giá trị rỗng (null), hoặc không xuất hiện nếu chọn cách loại bỏ chúng.

`fill()` là tùy chọn trong `GROUP BY time()` để quyết định **giá trị hiển thị cho các cửa sổ thời gian không có dữ liệu**. Bạn có thể giữ null, thay bằng số, dùng giá trị trước đó, nội suy tuyến tính hoặc loại bỏ cửa sổ trống.

Điểm quan trọng: `fill()` là phép biến đổi **kết quả truy vấn**. Nó không tạo point mới trong database, không khôi phục số đo đã mất, không chứng minh cảm biến vẫn hoạt động và không tự sinh một chuỗi thời gian cho mọi tag value có thể có. Chọn sai chính sách điền có thể khiến dashboard đẹp hơn nhưng che giấu outage hoặc tạo ra số liệu không có thật.

Ví dụ cảm biến gửi:

| Thời điểm cửa sổ | Giá trị trung bình |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | Không có point |
| 10:15 | 26 |
| 10:20 | Không có point |
| 10:25 | 30 |

Với cùng một dữ liệu đầu vào, các lựa chọn `fill()` tạo kết quả khác nhau ở 10:10 và 10:20. Bài này giải thích cách lựa chọn và những giới hạn cần biết trước khi dùng cho biểu đồ, báo cáo hoặc cảnh báo.

## 2. Cú pháp và phạm vi hoạt động

`fill()` không phải một hàm độc lập trong `SELECT`. Nó là một tùy chọn đặt ở cuối `GROUP BY` có `time()`:

```sql
SELECT <aggregate_or_selector>(<field>)
FROM <measurement>
WHERE time >= <start> AND time < <stop>
GROUP BY time(<interval>)[, <tag_key> ...]
fill(<option>)
```

Ví dụ:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m), "site"
fill(previous)
```

Các điều kiện quan trọng:

- Query phải dùng **hàm aggregate hoặc selector** trong `SELECT`, chẳng hạn `MEAN()`, `MAX()`, `MIN()`, `SUM()` hoặc `LAST()`.
- Query cần giới hạn thời gian trong `WHERE` khi dùng `GROUP BY time()`.
- `fill()` chỉ áp dụng cho các cửa sổ thời gian trống của kết quả được nhóm; không phải cách điền null cho mọi truy vấn InfluxQL.
- Khi nhóm theo cả thời gian và tags, đặt `fill()` ở cuối toàn bộ `GROUP BY`.
- Cửa sổ thời gian và timestamp kết quả tuân theo ranh giới đã căn chỉnh của `time()`; không nhất thiết trùng với thời điểm bắt đầu trong `WHERE`.

**Mặc định là `fill(null)`.** Nếu không viết `fill()`, cửa sổ có timestamp nhưng giá trị aggregate là null. Viết tường minh `fill(null)` cho cùng hành vi mặc định.

## 3. Năm lựa chọn fill và ý nghĩa

| Tùy chọn | Hành vi với cửa sổ trống | Timestamp của cửa sổ | Phù hợp khi |
| --- | --- | --- | --- |
| `fill(null)` hoặc không ghi fill | Giữ giá trị null | Có | Muốn phân biệt không có dữ liệu với số 0 |
| `fill(none)` | Bỏ hàng/cửa sổ trống khỏi kết quả | Không có hàng đó | Chỉ quan tâm khoảng có quan sát |
| `fill(0)` hoặc số khác | Thay null bằng số chỉ định | Có | Khoảng trống thực sự có nghĩa là 0 theo nghiệp vụ |
| `fill(previous)` | Lặp giá trị không null gần nhất trước đó | Có | Trạng thái giữ nguyên cho tới lần cập nhật tiếp theo |
| `fill(linear)` | Nội suy giữa hai giá trị có sẵn | Có | Đại lượng liên tục có thể giả định biến thiên tuyến tính |

### 3.1. `fill(null)` — giữ rõ khoảng trống

Đây là mặc định:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(null)
```

Kết quả có timestamp cho từng cửa sổ mà series đang được truy vấn bao phủ, nhưng cửa sổ trống có giá trị null. Đây là lựa chọn an toàn khi dashboard cần biểu diễn khoảng không quan sát được. Hệ thống hiển thị có thể tạo khoảng ngắt trên biểu đồ thay vì nối các điểm qua một vùng dữ liệu bị thiếu.

### 3.2. `fill(none)` — bỏ cửa sổ trống

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(none)
```

Các cửa sổ có kết quả null bị loại khỏi result set. Dùng khi người tiêu thụ chỉ cần các khoảng có số đo. Tuy nhiên, nếu biểu đồ nối các điểm còn lại, đường có thể tạo cảm giác dữ liệu liên tục dù thực tế có khoảng mất mẫu. Nếu khoảng trống có ý nghĩa vận hành, giữ null thường dễ nhận biết hơn.

### 3.3. `fill(0)` — thay bằng một hằng số

```sql
SELECT SUM("requests")
FROM "service_metrics"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(0)
```

Khi một cửa sổ không có giá trị aggregate, kết quả được điền bằng số 0. Chỉ sử dụng nếu 0 có ý nghĩa thực tế. Với số lượng request, 0 có thể đúng nếu hệ thống đã xác nhận không có request. Nhưng nếu agent mất kết nối và không gửi được metric, 0 sẽ che mất sự cố thu thập.

`fill(0)` không có nghĩa “server đã kiểm tra và chắc chắn không xảy ra sự kiện”. Nó chỉ có nghĩa “query đã thay giá trị null của cửa sổ trống bằng 0”.

### 3.4. `fill(previous)` — giữ giá trị gần nhất

```sql
SELECT LAST("door_state")
FROM "door_sensor"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(previous)
```

Giá trị gần nhất không null trong cửa sổ trước được dùng cho cửa sổ trống. Cách này phù hợp với trạng thái ít thay đổi, ví dụ cửa đang mở/đóng hoặc cấu hình thiết bị có hiệu lực cho tới lần cập nhật mới.

Không nên áp dụng máy móc cho phép đo biến thiên nhanh như nhiệt độ, áp suất, độ trễ hoặc tốc độ mạng. Giá trị cũ có thể không còn đúng với hiện tại. InfluxQL không đặt một ngưỡng tuổi tối đa cho giá trị được lặp trong các cửa sổ trống; nếu cần giới hạn stale age, phải bổ sung điều kiện freshness hoặc logic ở tầng ứng dụng.

### 3.5. `fill(linear)` — nội suy tuyến tính

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(linear)
```

Giá trị thiếu được ước lượng từ hai giá trị có sẵn ở hai phía. Ví dụ có 22 tại 10:05 và 26 tại 10:15, cửa sổ 10:10 được nội suy thành 24. Đây là **ước lượng toán học**, không phải số đo cảm biến thực tế.

Chỉ dùng khi đại lượng có thể được xem là thay đổi tương đối đều trong khoảng ngắn. Không dùng cho trạng thái rời rạc, event count, counter reset, sự kiện bảo mật, giao dịch hoặc dữ liệu có spike mà nội suy sẽ tạo ra một giá trị giả.

## 4. So sánh kết quả trên cùng một bộ dữ liệu

Giả sử mỗi cửa sổ 5 phút đã được aggregate bằng `MEAN()`:

| Cửa sổ | Dữ liệu đầu vào |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | Trống |
| 10:15 | 26 |
| 10:20 | Trống |
| 10:25 | 30 |

Kết quả dự kiến:

| Cửa sổ | null/default | none | 0 | previous | linear |
| --- | ---: | --- | ---: | ---: | ---: |
| 10:00 | 20 | 20 | 20 | 20 | 20 |
| 10:05 | 22 | 22 | 22 | 22 | 22 |
| 10:10 | null | Bỏ hàng | 0 | 22 | 24 |
| 10:15 | 26 | 26 | 26 | 26 | 26 |
| 10:20 | null | Bỏ hàng | 0 | 26 | 28 |
| 10:25 | 30 | 30 | 30 | 30 | 30 |

Đọc bảng này theo đúng ngữ nghĩa:

- **null:** biết có một cửa sổ thời gian nhưng không có giá trị được tính.
- **none:** không trả hàng cho cửa sổ đó.
- **0:** gán một số 0 theo chính sách truy vấn.
- **previous:** giữ giá trị aggregate của cửa sổ có dữ liệu gần nhất trước đó.
- **linear:** ước lượng giá trị nằm giữa hai cửa sổ có dữ liệu.

Không lựa chọn dựa vào biểu đồ “trông đẹp”. Chọn theo câu hỏi nghiệp vụ: “không có dữ liệu” có nghĩa là không có sự kiện, trạng thái chưa đổi, hay collector không gửi được mẫu?

## 5. Ranh giới cửa sổ và timestamp kết quả

`GROUP BY time(5m)` tạo các cửa sổ 5 phút theo ranh giới thời gian được InfluxDB căn chỉnh sẵn. Các ranh giới này độc lập với thời điểm bắt đầu trong `WHERE`. Timestamp của kết quả aggregate là **thời điểm bắt đầu cửa sổ**, không phải thời điểm point đầu tiên trong cửa sổ và cũng không nhất thiết bằng mốc `WHERE time >= ...`.

Ví dụ:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:07:00Z'
  AND time <  '2025-01-01T10:22:00Z'
GROUP BY time(15m)
fill(null)
```

Các cửa sổ có thể mang timestamp 10:00 và 10:15:

- Cửa sổ 10:00 bao phủ 10:00–10:15; phép tính chỉ dùng các point từ 10:07 trở đi do `WHERE`.
- Cửa sổ 10:15 bao phủ 10:15–10:30; phép tính chỉ dùng các point trước 10:22 do `WHERE`.
- Timestamp 10:00 nằm trước mốc bắt đầu truy vấn, nhưng không có nghĩa query đã đọc point trước 10:07.

Đây là lý do một biểu đồ có thể hiển thị mốc đầu tiên trước time range người dùng chọn. Đó là **nhãn cửa sổ**, không phải dữ liệu ngoài phạm vi lọc.

### 5.1. Dùng offset để đổi mốc căn chỉnh

`time(interval, offset)` dịch ranh giới cửa sổ tiến hoặc lùi:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(1h, 15m)
fill(null)
```

Với offset 15 phút, các cửa sổ bắt đầu tại :15 thay vì :00. Điều này hữu ích khi cần căn chu kỳ báo cáo theo mốc nghiệp vụ, ví dụ một ca vận hành bắt đầu 07:15. Offset cũng làm thay đổi cửa sổ biên ở đầu/cuối truy vấn; một cửa sổ có timestamp nằm ngoài range vẫn có thể xuất hiện, hoặc một cửa sổ đầu/cuối không có dữ liệu được trả như kỳ vọng.

Offset là dịch chuyển cố định, không tự hiểu múi giờ lịch, DST hoặc ngày nghỉ. Với báo cáo theo ngày địa phương, hãy xác định rõ timezone và ranh giới UTC của query; không giả định `time(1d)` tự căn theo nửa đêm tại mọi múi giờ.

### 5.2. `fill()` phải đứng cuối nhóm

Khi nhóm theo thời gian và tags, cú pháp đặt `fill()` sau tất cả group expressions:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T01:00:00Z'
GROUP BY time(5m), "site", "room"
fill(previous)
```

Mỗi tổ hợp tag tạo một nhóm riêng. Giá trị trước đó được dùng trong phạm vi chuỗi kết quả của nhóm đó; không lấy giá trị của site khác hoặc room khác để lấp chỗ trống.

## 6. Những giới hạn quan trọng của fill()

### 6.1. Không có dữ liệu nào trong toàn bộ WHERE range

Nếu không có point nào thỏa điều kiện thời gian và bộ lọc tag, `fill()` bị bỏ qua. Ví dụ:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'lab-offline'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(0)
```

Nếu `lab-offline` không có bất kỳ point nào trong toàn bộ range, query **không tự trả sáu hàng bằng 0**. `fill(0)` chỉ thay giá trị trống trong các cửa sổ của chuỗi đã có dữ liệu liên quan; nó không tự tạo series mới hoặc một lịch đầy đủ từ hư không.

Nếu dashboard cần hiển thị cả thiết bị chưa từng gửi dữ liệu, hãy tạo danh sách thiết bị từ nguồn quản lý/registry rồi ghép với kết quả time series ở tầng ứng dụng hoặc một pipeline có chủ đích. Đừng kỳ vọng `fill()` phát hiện mọi tag value có thể tồn tại.

### 6.2. `fill(previous)` không nhìn ngược ra ngoài WHERE

Giả sử cảm biến có một giá trị lúc 09:55, nhưng query bắt đầu từ 10:00. Cửa sổ 10:00 trống. `fill(previous)` **không tự đọc giá trị 09:55** để điền cho cửa sổ 10:00 vì point trước đó nằm ngoài time range truy vấn.

Tương tự, nếu cửa sổ đầu tiên trong range không có giá trị trước đó trong cùng range, nó vẫn trống. Các cửa sổ sau có thể được điền sau khi query đã gặp một kết quả không null.

Nếu nghiệp vụ cần “giá trị gần nhất trước thời điểm bắt đầu”:

1. Mở rộng query range về trước đủ xa để bao gồm điểm gần nhất có thể dùng.
2. Hoặc chạy một query riêng lấy trạng thái cuối cùng trước mốc bắt đầu.
3. Xác định tuổi tối đa của trạng thái được phép dùng; nếu quá cũ, trả trạng thái stale/unknown.

Chỉ mở rộng range không đặt được giới hạn tuổi tối đa; cần kiểm tra freshness ở tầng ứng dụng hoặc query riêng.

### 6.3. `fill(linear)` cần hai điểm mốc trong range

Nội suy tuyến tính chỉ thực hiện khi có một kết quả không null ở **trước** và một kết quả không null ở **sau** cửa sổ trống, đều nằm trong khoảng dữ liệu được truy vấn. Vì vậy:

- Khoảng trống ở đầu range không có điểm trước để nội suy.
- Khoảng trống ở cuối range không có điểm sau để nội suy.
- Nếu một trong hai điểm mốc nằm ngoài `WHERE`, phép nội suy không được thực hiện.
- Nếu toàn bộ range không có điểm, không có gì để nội suy.

Ví dụ có 20 tại 10:00, khoảng trống 10:05, 24 tại 10:10 thì 10:05 có thể được nội suy thành 22. Nếu query bắt đầu từ 10:05 và không bao gồm điểm 10:00, InfluxDB không có điểm mốc trái trong range; kết quả 10:05 vẫn null.

### 6.4. `COUNT()` có hành vi đặc biệt

Nhiều hàm aggregate trả null khi cửa sổ trống, nhưng `COUNT(field)` có thể trả **0** cho cửa sổ không có điểm:

```sql
SELECT COUNT("request_id")
FROM "http_requests"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
```

Khi dùng `COUNT()`, không nên giả định ô trống sẽ là null như `MEAN()`. `fill(<option>)` có thể thay cả các giá trị 0 được `COUNT()` trả về. Ví dụ `fill(999)` sẽ thay các cửa sổ count bằng 0 thành 999; điều này dễ tạo số liệu vô lý nếu quên hành vi đặc biệt.

Hãy kiểm tra hàm aggregate đang dùng và ý nghĩa của 0 trước khi thêm `fill()`. Nếu cần phân biệt “không có request” với “không nhận được metric”, phải có heartbeat/telemetry health riêng.

### 6.5. Không phải mọi null đều là khoảng thời gian trống

`fill()` giải quyết các cửa sổ trống do `GROUP BY time()`. Nó không phải toán tử `COALESCE` tổng quát cho mọi hàng null, không sửa kiểu field, không lấp cột tag thiếu và không tự khôi phục record bị xóa bởi retention policy.

Nếu query có nhiều field/aggregate, hãy kiểm tra từng cột được trả. Một cửa sổ có dữ liệu cho field A nhưng không có field B không nhất thiết tương đương một cửa sổ hoàn toàn không có point; đừng giả định một fill policy là giải pháp thay thế cho kiểm tra schema và dữ liệu nguồn.

### 6.6. Không ghi dữ liệu đã điền trở lại database

`fill()` chỉ thay đổi result set của query. Nó không tạo point Line Protocol mới, không backfill measurement và không thay đổi raw data. Query chạy lại với cùng dữ liệu vẫn tính lại kết quả điền.

Nếu cần lưu một chuỗi đã downsample/điền để dùng lâu dài, phải có một quy trình ghi kết quả riêng, có kiểm tra timestamp, tag, retention và khả năng chạy lại an toàn. Không nhầm kết quả dashboard có fill với dữ liệu gốc đã được khôi phục.

## 7. Chọn fill theo loại dữ liệu

| Loại dữ liệu | Lựa chọn thường phù hợp | Lựa chọn dễ gây hiểu nhầm |
| --- | --- | --- |
| Nhiệt độ/độ ẩm đo định kỳ | null; linear nếu khoảng ngắn và có cơ sở vật lý | 0 nếu 0 không phải giá trị đo thực |
| Trạng thái bật/tắt hoặc cửa mở/đóng | previous nếu trạng thái được giữ cho tới lần đổi tiếp theo; kèm freshness | linear vì trạng thái không liên tục |
| Số request/sự kiện trong bucket | 0 khi hệ thống xác nhận không có sự kiện; null khi không rõ nguồn có hoạt động | previous vì số đếm không phải trạng thái |
| Counter byte/packet tích lũy | null; tính rate từ các mẫu hợp lệ | linear/previous nếu có reset hoặc khoảng mất dữ liệu |
| Latency/CPU/load | null hoặc linear trong điều kiện được kiểm soát | previous khi giá trị biến động nhanh |
| Cảnh báo sensor offline | null để lộ khoảng mất dữ liệu; freshness check riêng | 0 hoặc previous kéo dài làm sensor có vẻ vẫn hoạt động |

### 7.1. Ba câu hỏi trước khi điền

**Câu hỏi 1: khoảng trống có thực sự là zero?**  
Nếu không có giao dịch, số request có thể là 0. Nếu collector chết, số request không được báo cáo không đồng nghĩa dịch vụ không có request. Chỉ dùng fill số khi nguồn dữ liệu và quy tắc ingest cho phép phân biệt hai tình huống.

**Câu hỏi 2: giá trị trước đó có còn hiệu lực?**  
Trạng thái cửa có thể giữ nguyên cho đến khi nhận event đóng/mở tiếp theo. Nhiệt độ đo 30 phút trước không thể mặc nhiên đại diện cho hiện tại. `fill(previous)` không biết semantics của field nên người viết query phải tự xác định.

**Câu hỏi 3: biến thiên tuyến tính có hợp lý?**  
Nội suy tuyến tính có thể hữu ích cho một đại lượng vật lý thay đổi chậm. Nó không phù hợp với trạng thái rời rạc, event count, counter reset hoặc chuỗi có spike. Một đường biểu đồ mượt không phải bằng chứng dữ liệu đã chính xác hơn.

## 8. Phân biệt InfluxQL fill() với Flux fill()

InfluxDB 2.x có thể truy vấn bằng cả InfluxQL compatibility API và Flux, nhưng hai ngôn ngữ có cách dùng `fill` khác nhau:

| Ngôn ngữ | Cú pháp | Phạm vi |
| --- | --- | --- |
| **InfluxQL** | `GROUP BY time(5m) fill(previous)` | Thay giá trị của cửa sổ thời gian rỗng trong kết quả group-by-time |
| **Flux** | `|> fill(usePrevious: true)` hoặc `|> fill(value: 0.0)` | Thay null trong các hàng hiện có của table; không tự tạo các cửa sổ thời gian rỗng |

Ví dụ Flux:

```flux
from(bucket: "building")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
  |> fill(usePrevious: true)
```

Trong Flux, việc tạo cửa sổ rỗng thuộc bước `aggregateWindow(createEmpty: true)`; `fill()` sau đó mới thay null trong các hàng đã tồn tại. Nếu chỉ dùng `fill()` trên một stream không có hàng đại diện cho cửa sổ trống, không có hàng mới để điền.

Không chuyển nguyên cú pháp InfluxQL `fill(linear)` sang Flux. Flux `fill()` hỗ trợ `usePrevious` hoặc `value`; nội suy theo thời gian cần cách xử lý riêng. Ngược lại, trong InfluxQL, `fill()` là một phần của `GROUP BY time()` chứ không phải pipeline function. <sup>[5]</sup>

### 8.1. Phạm vi tương thích theo thế hệ

- **InfluxDB OSS 1.x / Enterprise 1.x:** `fill()` là tùy chọn InfluxQL trong `GROUP BY time()`; tài liệu 1.x mô tả đầy đủ null, none, số, previous và linear.
- **InfluxDB OSS 2.x / Cloud TSM:** InfluxQL có thể được dùng qua API tương thích v1; các tùy chọn `fill()` được mô tả trong tài liệu InfluxQL của 2.x. Nếu dùng Flux API, hãy dùng cú pháp Flux riêng.
- **InfluxDB 3 Core:** tài liệu InfluxQL hiện hành liệt kê các tùy chọn numeric, linear, none, null và previous; `fill()` chỉ được hỗ trợ trong `GROUP BY`.

Các dịch vụ InfluxDB 3 khác nhau có thể có ma trận query/API riêng. Khi triển khai trên Cloud Dedicated, Cloud Serverless hoặc Clustered, xác minh trang hỗ trợ InfluxQL của đúng dịch vụ và phiên bản thay vì suy từ Core. Các hành vi về ranh giới cửa sổ và điều kiện có điểm mốc cũng cần được kiểm thử với endpoint thực tế. <sup>[1], [4]–[6]</sup>

## 9. Ví dụ thực hành: tìm và xử lý khoảng trống

Giả sử measurement `environment` có tag `site` và field `temperature_c`. Query cơ sở cho mỗi site:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m), "site"
fill(null)
```

### 9.1. Kiểm tra khoảng trống thay vì che nó

Trước tiên giữ null để xem khoảng nào không có aggregate. Sau khi biết vị trí trống, kiểm tra dữ liệu nguồn ở cùng khoảng:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
ORDER BY time ASC
```

Nếu raw points cũng vắng mặt, vấn đề có thể nằm ở sensor, Telegraf, mạng, token, output hoặc retention. `fill()` không cho biết nguyên nhân mất mẫu; nó chỉ quyết định cách thể hiện khoảng trống trong result.

### 9.2. So sánh hai cách biểu diễn

Biểu đồ giám sát muốn nối trạng thái nhiệt độ trong thời gian ngắn:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m)
fill(linear)
```

Biểu đồ vận hành cần thể hiện rõ sensor không gửi mẫu:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m)
fill(null)
```

Hai query không làm thay đổi dữ liệu gốc. Cái thứ nhất tạo ước lượng giữa các điểm lân cận; cái thứ hai bảo toàn dấu hiệu thiếu quan sát.

### 9.3. Dùng previous cho trạng thái, nhưng kiểm tra tuổi dữ liệu

```sql
SELECT LAST("door_state")
FROM "door_sensor"
WHERE door_id = 'front'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(1m)
fill(previous)
```

Nếu trạng thái cửa không thay đổi, lặp giá trị gần nhất có thể phù hợp. Tuy nhiên, query trên không tự đặt giới hạn “không quá 3 phút tuổi”. Hệ thống cảnh báo vẫn cần kiểm tra thời điểm point cuối hoặc heartbeat để phát hiện sensor mất liên lạc.

## 10. Bài tập tự kiểm tra có đáp án

**Câu 1.** `GROUP BY time(5m)` có ba cửa sổ có dữ liệu và hai cửa sổ trống. Nếu không ghi `fill()`, InfluxQL trả gì cho hai cửa sổ trống?  
**Đáp án:** Timestamp cửa sổ và giá trị null (mặc định tương đương `fill(null)`), với điều kiện series có dữ liệu trong phạm vi truy vấn.

**Câu 2.** `fill(none)` khác `fill(null)` như thế nào?  
**Đáp án:** `fill(null)` giữ timestamp và hàng có giá trị null; `fill(none)` loại hàng/cửa sổ không có giá trị khỏi kết quả.

**Câu 3.** Cảm biến gửi 20 ở 10:00 và 24 ở 10:10; 10:05 không có dữ liệu. `fill(linear)` ước lượng bao nhiêu?  
**Đáp án:** 22, nếu hai giá trị là hai mốc hợp lệ trong cùng query range và giả định tuyến tính phù hợp.

**Câu 4.** Query bắt đầu 10:05, dữ liệu trước đó gần nhất là 20 ở 10:00. `fill(previous)` có dùng 20 cho cửa sổ 10:05 không?  
**Đáp án:** Không, vì giá trị 10:00 nằm ngoài time range của query. Cần mở rộng range hoặc lấy trạng thái trước đó bằng query riêng.

**Câu 5.** Query có `fill(0)` nhưng toàn bộ range không có bất kỳ point nào. Có nhận được một hàng 0 cho mỗi bucket không?  
**Đáp án:** Không. InfluxQL bỏ qua fill nếu không có dữ liệu nào trong queried time range; fill không tự tạo series.

**Câu 6.** Vì sao `fill(previous)` nguy hiểm cho nhiệt độ khi sensor mất mạng 45 phút?  
**Đáp án:** Giá trị cũ có thể bị lặp suốt các cửa sổ trống mà không có giới hạn tuổi, làm dashboard thể hiện nhiệt độ cũ như hiện tại.

**Câu 7.** `COUNT(field)` trả gì cho cửa sổ không có point và điều gì xảy ra khi thêm fill?  
**Đáp án:** COUNT thường trả 0; fill có thể thay giá trị 0 đó. Không nên giả định COUNT luôn trả null cho cửa sổ trống.

**Câu 8.** `fill()` có ghi các giá trị được điền vào database không?  
**Đáp án:** Không. Đây là phép biến đổi query-time; raw points vẫn giữ nguyên.

**Câu 9.** Vì sao timestamp của cửa sổ đầu tiên có thể sớm hơn `WHERE time >= ...`?  
**Đáp án:** `GROUP BY time()` dùng ranh giới cửa sổ được căn chỉnh sẵn; `WHERE` lọc raw points nhưng timestamp kết quả là thời điểm bắt đầu cửa sổ.

**Câu 10.** Flux `fill(usePrevious: true)` có tự tạo hàng cho các khoảng thời gian không tồn tại không?  
**Đáp án:** Không. Phải tạo cửa sổ trước bằng `aggregateWindow(createEmpty: true)` hoặc một bước tạo lịch thời gian; Flux fill chỉ thay null trong các hàng đã có.

## 11. Checklist trước khi dùng fill trong dashboard hoặc alert

- [ ] Query có aggregate/selector và `GROUP BY time()` đúng phạm vi.
- [ ] `WHERE time` bao phủ đủ điểm mốc cần thiết cho previous/linear.
- [ ] Đã kiểm tra cửa sổ được căn chỉnh và timestamp trả về; không hiểu nhầm nhãn bucket là raw point time.
- [ ] Đã quyết định khoảng trống nghĩa là zero, unknown, trạng thái giữ nguyên hay cần ước lượng.
- [ ] `fill(0)` không che giấu collector offline hoặc telemetry bị mất.
- [ ] `fill(previous)` có quy tắc freshness riêng, không lặp giá trị cũ vô thời hạn trong dashboard.
- [ ] `fill(linear)` chỉ dùng với đại lượng liên tục, có hai mốc hợp lệ trong query range.
- [ ] Đã xét hành vi đặc biệt của `COUNT()` khi bucket rỗng.
- [ ] Không kỳ vọng fill tạo series cho tag combination chưa có dữ liệu.
- [ ] Không nhầm InfluxQL fill với Flux fill.
- [ ] Đã xác nhận fill chỉ tác động kết quả truy vấn; nếu cần lưu dữ liệu đã điền, có quy trình ghi riêng.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): cú pháp `GROUP BY time()`, các tùy chọn fill, ví dụ và giới hạn previous/linear/no data.
2. [InfluxDB 1 OSS — Data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/): nhóm theo tags, time intervals và offset.
3. [InfluxDB 1 OSS — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/): hành vi đặc biệt của `COUNT()` và fill.
4. [InfluxDB 2 OSS — InfluxQL GROUP BY](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/): cú pháp fill trong InfluxQL compatibility.
5. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/): ranh giới time window, offset, fill và giới hạn khi không có dữ liệu/mốc nội suy.
6. [InfluxDB 3 Core — InfluxQL miscellaneous functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/misc/): các tùy chọn `fill()` và ví dụ.
7. [InfluxDB 1 OSS — Fill null values in Flux](https://docs.influxdata.com/influxdb/v1/flux/guides/fill/): phân biệt Flux fill với việc tạo các cửa sổ thời gian rỗng.

**Ghi nhớ:** `fill()` chỉ quyết định cách trình bày cửa sổ trống do `GROUP BY time()` tạo ra. `null` giữ dấu hiệu thiếu dữ liệu, `none` bỏ hàng, số thay null bằng hằng số, `previous` lặp giá trị trước, `linear` ước lượng giữa hai mốc. Không lựa chọn nào tạo lại số đo thật; không lựa chọn nào thay thế việc kiểm tra freshness, heartbeat và chất lượng dữ liệu nguồn.

