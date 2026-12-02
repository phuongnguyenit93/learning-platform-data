# Trích xuất thuộc tính, đổi tên trường và chuyển kiểu

Hai ứng dụng cùng ghi thời lượng nhưng một ứng dụng dùng `duration` dạng chuỗi theo giây, ứng dụng khác dùng `elapsed_ms` dạng số. Một log có `level=ERROR` nhưng trường `http_status` lại chứa 504. Nếu chỉ đổi tên mọi thứ thành `status` hoặc thêm hậu tố `_ms`, dữ liệu có thể trông đồng nhất mà vẫn sai ý nghĩa.

Chuẩn hóa logs cần tách ba thao tác: **trích xuất** để có thuộc tính, **đổi tên hoặc ánh xạ** để dùng schema thống nhất, và **chuyển kiểu** để giá trị được xử lý đúng. Đổi đơn vị là một bước khác cần phép biến đổi rõ ràng.

Bài học sử dụng pipeline và processor Datadog để xây một hợp đồng thuộc tính có thể kiểm chứng. Các ví dụ mô tả kết quả cùng logic, không phải một schema API áp dụng nguyên vẹn cho mọi processor.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt extract, remap, cast và đổi đơn vị.
- Chọn thuộc tính chuẩn mà không trộn severity với HTTP status hoặc ID với số đo.
- Đặt thứ tự parsing, chuyển kiểu, tính toán và remapping phù hợp.
- Xử lý trường thiếu, null, rỗng và giá trị không hợp lệ có chủ đích.
- Quyết định cách xử lý khi nguồn và đích cùng tồn tại.
- Kiểm tra preview và record mới trong đường thực tế.
- Đánh giá downstream khi schema thay đổi.

Bạn nên hiểu log có payload, metadata và các thuộc tính được xử lý trước indexing. Không cần sửa pipeline production để làm bài tập.

## 2. Bốn thao tác có kết quả khác nhau

| Thao tác | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Trích xuất | Thông tin nằm ở đâu trong nội dung? | Đọc mã 504 từ một dòng text |
| Đổi tên hoặc ánh xạ | Giá trị nên nằm ở thuộc tính nào? | `http_status` thành `http.status_code` |
| Chuyển kiểu | Máy cần hiểu giá trị là số, chuỗi hay kiểu nào? | Chuỗi `"504"` thành số nguyên 504 |
| Đổi đơn vị | Đại lượng cần được biểu diễn theo thang nào? | 1,25 giây thành 1.250 ms |

Một processor có thể hỗ trợ nhiều phần trong số này theo lựa chọn, nhưng bạn vẫn cần tách ngữ nghĩa khi thiết kế.

### Ví dụ đổi tên chưa đủ

```text
Nguồn: duration = "1.25", đơn vị giây.
Đổi tên: duration_ms = "1.25".
```

Giá trị vẫn là chuỗi và vẫn xuất phát từ giây. Tên mới không tự làm nó thành 1.250 mili giây.

Nếu downstream đọc 1,25 ms, kết luận hiệu năng sẽ sai rất lớn dù field name có vẻ đúng.

## 3. Xác định schema đích theo ý nghĩa

Trước khi sửa pipeline, viết bảng hợp đồng:

| Thuộc tính đích | Ý nghĩa | Kiểu mong muốn | Đơn vị hoặc tập giá trị |
| --- | --- | --- | --- |
| Service chuẩn | Dịch vụ phát sự kiện | Chuỗi | Tên dịch vụ được quản lý |
| Status chuẩn | Mức độ log | Giá trị theo ngữ nghĩa status | Ví dụ error, info theo cấu hình |
| `http.status_code` | Mã phản hồi HTTP | Số nguyên | Mã HTTP phù hợp |
| `duration_ms` | Thời lượng thao tác đã định nghĩa | Số | Mili giây |
| `request_id` | Mã tham chiếu lần xử lý | Chuỗi | Giữ nguyên theo hợp đồng ID |
| `order.type` | Loại đơn hàng | Chuỗi | Tập giá trị nghiệp vụ ổn định |

Schema cần xác định mốc của duration, tập sự kiện và phạm vi service. Một tên chung không có ích nếu các nguồn đo những thao tác khác nhau.

### ID không phải số đo

Giá trị `"000123"` có thể là ID hợp lệ. Chuyển nó thành integer 123 làm mất biểu diễn gốc và có thể làm sai liên kết.

Mã có chữ số, địa chỉ IP, phiên bản hoặc mã vùng không tự là những đại lượng cần cộng hay tính trung bình. Chọn kiểu theo ngữ nghĩa, không theo vẻ ngoài.

## 4. Ví dụ payload cần chuẩn hóa

Giả sử metadata thu thập đã xác định nguồn `checkout-json` cùng môi trường lab. Payload:

```json
{
  "message": "Lab checkout failed",
  "app": "checkout-api",
  "level": "ERROR",
  "http_status": "504",
  "duration": "1.25",
  "duration_unit": "s",
  "context": {
    "request_id": "000123"
  },
  "payload": "{\"order_type\":\"express\",\"attempt\":2}"
}
```

Có nhiều lớp cần xử lý:

- Record ngoài là JSON.
- `http_status` và `duration` là chuỗi chứa số.
- `payload` là một chuỗi chứa JSON khác.
- Request ID nằm trong object `context`.
- `app` và `level` chưa tự là thuộc tính chuẩn trong mọi luồng.

Một phần kết quả logic mong muốn:

```json
{
  "message": "Lab checkout failed",
  "service": "checkout-api",
  "status": "error",
  "http": {
    "status_code": 504
  },
  "duration_seconds": 1.25,
  "duration_ms": 1250,
  "request_id": "000123",
  "order": {
    "type": "express",
    "attempt": 2
  }
}
```

Đây là phần kết quả rút gọn để mô tả ngữ nghĩa. Các trường gốc có được giữ hay không phụ thuộc cấu hình và chính sách đã chọn.

## 5. Trích xuất ở đúng thuộc tính nguồn

### JSON ngoài đã được đọc thành thuộc tính

Nếu nền tảng đã parse JSON ngoài, không cần dùng Grok để bóc lại toàn bộ raw JSON. Trước hết kiểm tra record đầu vào của processor có những trường nào và kiểu ra sao.

### JSON nằm bên trong một chuỗi

Trường `payload` ở ví dụ chưa phải object chỉ vì nội dung nhìn giống JSON. Cần parser hoặc filter hỗ trợ JSON tại đúng thuộc tính đó.

Không dùng regex tách dấu phẩy để thay bộ đọc JSON khi nội dung có chuỗi escape, object lồng hoặc mảng.

### Text có cấu trúc

Với nguồn text, Grok hoặc một cơ chế parser phù hợp có thể trích trường. Ví dụ một đoạn matcher:

```text
status=%{integer:http.status_code} duration_ms=%{number:duration_ms}
```

Đoạn trên chỉ minh họa phần trích trong một rule có phạm vi; toàn rule cần khớp format record theo cơ chế parser.

Trích số ngay bằng matcher phù hợp có thể giúp output đúng kiểu. Vẫn cần kiểm tra đơn vị cùng kết quả thực tế.

## 6. Đường dẫn lồng nhau và tên trường

Tên như `context.request_id` hoặc `http.status_code` thường được dùng để chỉ thuộc tính có cấu trúc trong hệ xử lý và truy vấn.

Cần xem dữ liệu thật:

```json
{"http":{"status_code":504}}
```

Khác về cấu trúc nguồn với một object có key literal chứa dấu chấm:

```json
{"http.status_code":504}
```

Không mặc định mọi parser hoặc processor xử lý hai biểu diễn như nhau. Kiểm tra đường dẫn được công cụ nhận diện, nhất là khi có xung đột giữa object và scalar.

Ví dụ nếu `http` đang là một chuỗi, việc tạo `http.status_code` cần được đánh giá theo hành vi xử lý. Đừng để schema lúc là object, lúc là text mà không có kế hoạch.

### Ký hiệu truy vấn khác tên cấu hình

Trong logs query, bạn có thể gặp:

```text
@http.status_code:[500 TO 599]
```

Dấu `@` là một phần cú pháp truy vấn thuộc tính trong ngữ cảnh đó, không phải lý do tự thêm `@` vào tên field đích của mọi processor.

## 7. Đổi tên bằng ánh xạ thuộc tính

Attribute remapping giúp đưa trường nguồn sang một tên đích theo khả năng cấu hình. Một số lựa chọn quan trọng cần xác định:

- Giữ hay loại thuộc tính nguồn sau ánh xạ.
- Có chuyển kiểu đích không.
- Làm gì khi đích đã có giá trị.
- Cách xử lý nếu nguồn thiếu hoặc không hợp lệ.

Tên tùy chọn cụ thể phụ thuộc giao diện hoặc API được sử dụng. Đọc ý nghĩa, không chỉ chọn một thiết lập mặc định mà chưa kiểm chứng.

### Ví dụ ánh xạ thuần tên

```text
context.request_id → request_id
payload.order_type → order.type
```

Request ID tiếp tục là chuỗi. Loại đơn là một thuộc tính sự kiện. Hai thao tác này không yêu cầu đổi đơn vị hoặc biến ID thành số.

### Nhiều tên nguồn không đồng nghĩa cùng dữ liệu

Các field `duration`, `elapsed` và `duration_ms` có thể có đơn vị hoặc ranh giới đo khác nhau. Không gom chúng vào một đích chỉ vì chúng đều trông giống thời gian.

Chỉ dùng một quy tắc nguồn thay thế khi đã xác nhận ngữ nghĩa tương đương, thứ tự ưu tiên và các trường hợp cùng tồn tại.

## 8. Chuyển kiểu cần được kiểm chứng

Với processor hỗ trợ kiểu đích, có thể chọn chuyển một giá trị phù hợp sang string, integer hoặc double theo khả năng đó.

Trong ví dụ:

```text
http_status = "504" → http.status_code = 504 kiểu số nguyên.
duration = "1.25" → duration_seconds = 1.25 kiểu số.
```

Không giả định một bước hỗ trợ mọi kiểu hoặc mọi phép ép kiểu. Nếu cần boolean, mảng hoặc object, xác định cơ chế hỗ trợ; đừng coi chuỗi `"false"` tự là giá trị boolean false.

### Những giá trị cần thử

| Giá trị nguồn | Điều cần xác định |
| --- | --- |
| `"125"` | Có chuyển đúng thành số theo hợp đồng không? |
| `"125.5"` | Có cần giữ phần thập phân không? |
| `"00125"` | Đây là số đo hay ID cần giữ số 0 đầu? |
| `"1,234"` | Dấu phẩy là hàng nghìn hay thập phân theo nguồn? |
| `"250ms"` | Có cần parser tách số cùng đơn vị trước không? |
| `"N/A"` | Đường xử lý không hợp lệ là gì? |
| Chuỗi rỗng hoặc null | Có giữ trạng thái thiếu dữ liệu không? |

Không tùy tiện xóa mọi ký tự không phải số. Cách đó có thể làm `1.25` thành 125, hoặc biến một chuỗi lỗi thành số có vẻ hợp lệ.

Hành vi khi chuyển số thập phân sang integer cần được thử theo processor. Không dựa vào suy đoán rằng nó luôn làm tròn, cắt hoặc báo lỗi theo cùng một cách.

## 9. Đổi đơn vị sau khi có kiểu số

Với nguồn đã xác nhận dùng giây:

```text
duration_seconds = 1.25
duration_ms = duration_seconds × 1000 = 1250
```

Một processor tính toán được hỗ trợ có thể thực hiện phép biến đổi sau khi trường đầu vào là số. Công thức khái niệm phải ghi rõ trường đích và hệ số; cấu hình thực tế theo processor đang dùng.

### Không nhân mọi nguồn như nhau

Nếu format mới đã gửi ms, nhân 1.000 sẽ làm sai. Cần phân nhánh theo source, phiên bản schema hoặc một trường unit đáng tin cậy theo khả năng xử lý.

Khi unit thiếu, chọn hành vi rõ ràng: giữ chưa chuẩn hóa, đánh dấu cần kiểm tra hoặc dùng một hợp đồng mặc định đã được xác nhận cho nguồn. Không đoán từ độ lớn của một vài giá trị nếu điều đó chưa được thiết kế.

### Chọn tên có ý nghĩa

Một tên như `duration_ms` giúp người đọc nhưng không thay kiểm tra. Định nghĩa thêm thao tác đang đo: HTTP server time, dependency time hay thời gian hoàn tất công việc.

Cùng đơn vị chưa đủ để cộng hoặc so sánh những ranh giới thời gian khác nhau.

## 10. Missing, null, rỗng và zero là các trạng thái khác

| Trạng thái | Ví dụ | Cách hiểu ban đầu |
| --- | --- | --- |
| Missing | Không có key | Producer không gửi trường đó trong record |
| Null | `"duration": null` | Có biểu diễn giá trị chưa có hoặc không áp dụng theo schema |
| Rỗng | `"duration": ""` | Có chuỗi rỗng, chưa phải số |
| Chuỗi null | `"duration": "null"` | Một chuỗi literal theo dữ liệu nguồn |
| Zero | `"duration": 0` | Một giá trị số đã có, cần kiểm tra ngữ nghĩa |

Những trạng thái này không tự tương đương. Đổi tất cả thành 0 có thể làm một tập dữ liệu lỗi parse trông như những thao tác rất nhanh.

Xác định đường xử lý cho dữ liệu không hợp lệ và cách quan sát nó. Một parser không tạo được trường cần thiết nên có dấu hiệu để phát hiện, thay vì im lặng làm các truy vấn số bỏ qua record.

Khi tính tỷ lệ hoặc tổng hợp, còn cần biết những record thiếu field có bị loại khỏi tập đang phân tích không. Con số cuối có thể phản ánh một tập con mà bạn chưa nhận ra.

## 11. Xung đột khi nguồn và đích cùng tồn tại

Giả sử record có:

```json
{
  "elapsed_ms": 1200,
  "duration_ms": 900
}
```

Không thể kết luận chỉ từ tên rằng giá trị nào đúng. Có thể chúng đo hai giai đoạn khác nhau, một field cũ hoặc một producer đang lỗi.

Trước khi cấu hình ghi đè:

1. Xác định ngữ nghĩa của cả hai field.
2. Chọn nguồn chuẩn theo hợp đồng.
3. Quy định khi đích đã tồn tại thì giữ, ghi đè hay đưa vào đường kiểm tra.
4. Thử record có một field, cả hai field và giá trị mâu thuẫn.
5. Ghi dấu mốc chuyển đổi.

Một quy tắc giữ đích có thể bảo vệ dữ liệu chuẩn đã có. Một quy tắc ghi đè có thể cần cho nguồn khác. Không có một lựa chọn đúng cho mọi trường hợp.

Tránh nhiều processor hoặc pipeline cùng ghi một field mà chưa kiểm tra thứ tự và ngữ nghĩa ưu tiên của chúng.

## 12. Thuộc tính chuẩn cần đúng loại remapper

Service, status, timestamp và message có ngữ nghĩa trong nền tảng. Không phải mọi việc đổi tên sang cùng chữ đều tương đương việc cấu hình remapper chuyên biệt.

| Nguồn | Đích có ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `app` | Service chuẩn | Dịch vụ phát log, không phải tên host tùy ý |
| `level` | Status chuẩn | Severity log, khác HTTP status code |
| Timestamp ứng dụng | Timestamp chuẩn | Format, múi giờ và đơn vị epoch nếu có |
| Message trong payload | Message chuẩn | Phạm vi dữ liệu muốn giữ và nguồn gốc |

### HTTP 504 khác severity ERROR

HTTP status là thuộc tính giao tiếp. Severity là mức log. Chúng có thể liên quan nhưng không cùng domain giá trị.

Đừng đưa 504 vào severity rồi coi đó là chuẩn hóa status. Giữ `http.status_code` riêng và ánh xạ `level` theo ngữ nghĩa log.

### Epoch giây khác epoch mili giây

Một số nguyên timestamp cần được hiểu theo đơn vị. Chuyển chuỗi thành integer không tự chọn đúng epoch hoặc múi giờ. Kiểm tra kết quả thời gian cuối bằng các mốc dễ nhận diện.

## 13. Thứ tự xử lý cho ví dụ lab

Có thể thiết kế theo chuỗi nhiệm vụ:

```mermaid
flowchart LR
    A[Record và metadata đầu vào] --> B[Parse JSON ngoài nếu cần]
    B --> C[Parse chuỗi payload theo cơ chế JSON]
    C --> D[Ánh xạ và chuyển kiểu thuộc tính]
    D --> E[Đổi đơn vị theo nguồn đã xác nhận]
    E --> F[Remap service / status / thời gian nếu cần]
    F --> G[Routing, index và downstream]
```

Đây là mô hình phụ thuộc cho ví dụ. Một số nguồn đã có các field hoặc đã được xử lý ở bước trước, nên không cần lặp lại mọi bước.

Điều cốt lõi:

- Processor cần field thì field phải tồn tại đúng lúc.
- Phép tính cần số thì kiểu phải phù hợp trước khi tính.
- Routing theo service chuẩn cần service được xử lý theo thiết kế.
- Pipeline filter cần dựa trên dữ liệu có sẵn ở điểm đánh giá.

Kiểm tra những pipeline khác cùng tác động. Một preview đơn lẻ không mô tả đầy đủ mọi tương tác nếu đường thực tế còn có các bước khác.

## 14. Kiểm thử với tập mẫu có kết quả rõ

Một bộ thử nên có:

| Mẫu | Điều cần chứng minh |
| --- | --- |
| Record đủ trường như ví dụ | Đúng tên, kiểu, unit và reserved attributes |
| Thiếu `duration` | Không tự tạo thời lượng 0 giả |
| `duration` null hoặc rỗng | Hành vi được xác định và có thể quan sát |
| Giá trị số lỗi | Không làm mất thông tin lỗi một cách âm thầm |
| Source dùng ms thay vì s | Không nhân sai hệ số |
| ID có số 0 đầu | Không bị ép thành số |
| Đích đã có giá trị | Quy tắc xung đột đúng thiết kế |
| Payload JSON lỗi hoặc đổi cấu trúc | Parser không tạo trường sai có vẻ hợp lệ |
| Nguồn khác | Không bị tác động ngoài phạm vi |

So từng field, không chỉ xem processor báo thực thi. Chú ý kiểu dữ liệu và nội dung, vì một giá trị số nhìn giống chuỗi trên màn hình.

Nếu tạo facet hoặc measure để phân tích, xác nhận nó phù hợp với dữ liệu đã xử lý. Thêm một cấu hình hiển thị không tự chuyển mọi chuỗi trong lịch sử thành số đúng ngữ nghĩa.

## 15. Preview và kiểm tra đầu cuối

### Preview

Dùng fixture được phép, xác nhận:

- Source attribute đúng.
- Những object được parse đúng lớp.
- Đích cùng kiểu số đúng.
- Đơn vị đã chuyển theo điều kiện.
- Trường gốc được giữ hoặc loại đúng ý định.
- Reserved attributes có kết quả mong muốn sau remapping.

### Dữ liệu mới

Gửi một ít record lab có thời điểm và dấu mốc rõ. Trong Datadog, kiểm tra đúng organization, khoảng thời gian, pipeline và index.

Một query range minh họa sau khi xác nhận field số:

```text
@http.status_code:[500 TO 599]
```

Sau service remapping đúng, có thể phối hợp với service đích theo cú pháp truy vấn phù hợp. Không dùng query không trả kết quả làm bằng chứng duy nhất parser không chạy; kiểm tra raw record và field thực tế.

Preview không chứng minh collector gửi cùng nội dung hoặc downstream đã nhận đúng record. Hai lớp kiểm tra bổ sung cho nhau.

## 16. Theo dõi lỗi schema và downstream

Sau triển khai, quan sát:

- Tỷ lệ field quan trọng bị thiếu hoặc sai kiểu.
- Nhóm unit hoặc schema chưa được hỗ trợ.
- Giá trị ngoài miền hợp lệ.
- Mâu thuẫn khi cả field cũ và mới cùng tồn tại.
- Query, monitor và metric từ logs có còn dữ liệu đúng không.

Một monitor im lặng có thể do đổi tên field, không phải lỗi nghiệp vụ đã hết. Một trung bình duration thấp đi có thể do những record lỗi parse bị loại khỏi tập số.

Giữ mẫu lỗi đã được che thông tin nhạy cảm để bổ sung fixture và sửa producer hoặc pipeline đúng nơi.

## 17. Bảo trì qua nhiều phiên bản schema

Khi producer đổi field hoặc đơn vị:

1. Ghi rõ hợp đồng cũ và mới.
2. Chọn cách phân biệt nguồn hoặc phiên bản đáng tin cậy.
3. Hỗ trợ giai đoạn chuyển tiếp có phạm vi rõ.
4. Kiểm thử cả record cũ, mới và xung đột.
5. Cập nhật query cùng downstream cần thiết.
6. Theo dõi dữ liệu mới và tỷ lệ chưa chuẩn hóa.
7. Ghi mốc, chỉ bỏ hỗ trợ cũ theo kế hoạch đã xác nhận.

Dữ liệu đã xử lý không tự được viết lại bởi cấu hình mới. Trong một cửa sổ lịch sử dài, có thể cùng tồn tại nhiều hợp đồng. Hãy giải thích hoặc tách phạm vi trước khi so sánh.

Không dùng nhiều alias field không kiểm soát để che việc nguồn đổi schema liên tục. Một tên chuẩn cần gắn với ý nghĩa ổn định.

## 18. Dữ liệu nhạy cảm, cardinality và chi phí

Extract làm dữ liệu dễ truy vấn hơn, nên cần biết trường nào được phép đưa ra thành thuộc tính. Giữ raw và bản chuẩn hóa cũng cần được đánh giá theo khối lượng cùng chính sách dữ liệu.

Request ID hoặc mã tham chiếu có thể hữu ích trong logs khi có mục đích và quyền phù hợp. Không tự dùng các field đó làm tag cho custom metrics hoặc log-based metrics.

Chuyển ID thành số không làm giảm số giá trị khác nhau theo cách có ý nghĩa. Hash hoặc đổi tên cũng không tự giải quyết cardinality hoặc quyền riêng tư.

Mức sử dụng phụ thuộc các chặng sản phẩm và dữ liệu thực tế. Không suy ra chi phí chỉ từ số processor; đánh giá khối lượng, thuộc tính, lưu giữ cùng các metric được sinh.

## 19. Mẫu hợp đồng ánh xạ

```text
Nguồn / phiên bản schema:
Pipeline filter:
Source attribute hoặc cấu trúc đầu vào:

Field nguồn → field đích:
Ý nghĩa đại lượng:
Kiểu nguồn và kiểu đích:
Đơn vị nguồn và đích:
Điều kiện đổi đơn vị:

Missing / null / rỗng / lỗi:
Quy tắc khi đích đã có:
Giữ hoặc loại field gốc:
Reserved remapper cần dùng:

Fixture và kết quả mong đợi:
Query / index / monitor phụ thuộc:
Bằng chứng record mới:
Mốc triển khai và người phụ trách:
```

Mẫu là ghi chú thiết kế, không phải schema API. Không đưa secret hoặc payload nhạy cảm vào fixture.

## 20. Bài tập thực hành tư duy

Một nguồn cũ gửi `duration="0.8"` theo giây, nguồn mới gửi `duration_ms=800`. Cùng record còn có `status="ERROR"`, `http_status="504"` và `request_id="000123"`. Người vận hành đổi mọi field chứa chữ status thành một đích, đổi tên duration thành duration_ms và ép mọi chuỗi có chữ số sang integer.

Hãy chỉ ra:

1. Những ngữ nghĩa nào đang bị trộn?
2. Field nào nên là severity, field nào là HTTP code?
3. Duration cần chuyển kiểu và đơn vị theo điều kiện nào?
4. Vì sao request ID cần giữ chuỗi?
5. Nếu đích duration_ms đã tồn tại, cần quyết định gì trước khi ghi đè?
6. Cần những mẫu lỗi, thiếu hoặc null nào để thử?
7. Downstream nào có thể sai dù parser vẫn báo thành công?
8. Làm sao xác nhận dữ liệu mới đúng sau thay đổi?

Bài làm đạt yêu cầu khi tách đổi tên, chuyển kiểu và đổi đơn vị; giữ rõ trạng thái không hợp lệ và kiểm chứng cả trường chuẩn lẫn query sử dụng.

## 21. Tự kiểm tra

1. Extract, remap, cast và đổi unit khác nhau ra sao?
2. Vì sao một field chứa số chưa chắc nên chuyển sang numeric?
3. Trường lồng nhau cần được kiểm tra cấu trúc như thế nào?
4. Thiếu, null, rỗng và zero có thể gây sai lệch phân tích gì?
5. Quy tắc xung đột cần được quyết định trước khi ghi đè như thế nào?
6. Vì sao service, severity và timestamp cần được xem theo ngữ nghĩa chuẩn?
7. Thứ tự processor phụ thuộc những field và kiểu nào?
8. Preview khác kiểm chứng đầu cuối ở đâu?
9. Khi schema đổi, dữ liệu lịch sử và các downstream cần được xử lý ra sao?

Hãy trả lời bằng giá trị nguồn, giá trị đích, kiểu, đơn vị và điều kiện áp dụng. Một thuộc tính chuẩn có giá trị vận hành khi tên gọi cùng cách xử lý thực sự phản ánh đúng sự kiện mà nó mô tả.
