# Chia sẻ đường dẫn tìm kiếm có đủ điều kiện và ngữ cảnh thời gian

Một kết quả tìm kiếm trong Jaeger chỉ hữu ích cho người khác khi họ có thể mở lại đúng tập trace mà bạn đã phân tích. Nếu chỉ gửi ảnh chụp màn hình hoặc URL trang Jaeger chung, người nhận vẫn phải tự chọn service, operation, tag và khoảng thời gian. Một đường dẫn tìm kiếm có đủ điều kiện giúp cả nhóm bắt đầu từ cùng một truy vấn, đối chiếu kết quả và tiếp tục điều tra sự cố.

Jaeger UI hỗ trợ đường dẫn đến trang tìm kiếm qua route `/search` với các query parameter cho service, operation, khoảng thời gian, duration, tags và giới hạn kết quả. Ngữ cảnh thời gian đặc biệt quan trọng: một truy vấn dùng khoảng thời gian tương đối như “1 giờ gần nhất” sẽ thay đổi theo thời điểm mở, trong khi cặp mốc thời gian tuyệt đối giúp tái lập đúng cửa sổ điều tra ban đầu.

Bài học này hướng dẫn tạo và chia sẻ deep link tìm kiếm trong Jaeger v2, hiểu các tham số URL, giữ nguyên điều kiện và thời gian, tạo link bằng công cụ lập trình, chia sẻ link trace cụ thể, và dùng Query API v3 khi cần tự động hóa. Bạn cũng sẽ biết cách xử lý lỗi URL encoding, base path, quyền truy cập và dữ liệu đã hết retention.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt link trang tìm kiếm, link đến một trace cụ thể và endpoint truy vấn API.
- Tạo URL `/search` có service, operation, tags, duration và giới hạn kết quả.
- Hiểu `start`, `end` và `lookback`, bao gồm đơn vị thời gian của Jaeger UI.
- Giữ lại khoảng thời gian tuyệt đối để nhiều người mở cùng một cửa sổ điều tra.
- Mã hóa đúng các giá trị có dấu cách, dấu bằng, dấu gạch chéo hoặc ký tự đặc biệt.
- Tạo link từ UI và sinh link bằng JavaScript hoặc PowerShell.
- Phân biệt tham số truy vấn với tham số chỉ thay đổi cách hiển thị UI.
- Dùng Query API v3 ổn định cho tích hợp và tự động hóa.
- Chia sẻ link an toàn, có đủ ngữ cảnh và có thể tái lập.
- Chẩn đoán khi người nhận mở link nhưng thấy kết quả khác hoặc không có trace.

## 1. Ba loại đường dẫn cần phân biệt

Jaeger có thể chia sẻ kết quả ở ba cấp độ:

| Loại link | Ví dụ | Mục đích |
|---|---|---|
| Trang tìm kiếm | `/search?service=checkout&...` | Chia sẻ truy vấn với các điều kiện và khoảng thời gian |
| Trang trace | `/trace/<trace-id>` | Mở một trace cụ thể đã biết ID |
| Query API | `/api/v3/trace-summaries` hoặc `/api/v3/traces` | Tích hợp chương trình, dashboard hoặc công cụ tự động hóa |

**Search link** phù hợp khi bạn muốn người khác xem một tập trace, ví dụ tất cả request checkout lỗi 500 trong khoảng 30 phút xảy ra sự cố.

**Trace link** phù hợp khi đã xác định một Trace ID cụ thể và muốn người nhận mở thẳng timeline của request đó.

**Query API** phù hợp khi một script hoặc hệ thống khác cần truy vấn dữ liệu có cấu trúc. API trả về JSON hoặc Protobuf, không phải giao diện tìm kiếm tương tác.

Một link đầy đủ cần giữ được ba lớp ngữ cảnh:

1. **Phạm vi dịch vụ:** service và operation cần điều tra.
2. **Điều kiện lọc:** tags, duration hoặc thuộc tính lỗi.
3. **Cửa sổ thời gian:** thời điểm bắt đầu và kết thúc, cùng múi giờ được diễn giải.

Nếu thiếu một trong các lớp này, người nhận có thể tìm thấy nhiều trace hơn hoặc ít trace hơn so với kết quả ban đầu.

## 2. Tạo search link từ Jaeger UI

Cách đơn giản nhất là mở Jaeger UI, đi đến Search, nhập các điều kiện, chọn khoảng thời gian và chạy truy vấn. Sau khi kết quả xuất hiện, sao chép URL trên thanh địa chỉ của trình duyệt.

Ví dụ, trang tìm kiếm thường có dạng:

```text
https://jaeger.example.com/search?service=checkout&start=1543917759557000&end=1543921359557000&limit=20&lookback=1h
```

Đường dẫn này có thể chứa thêm operation, tags, minDuration và maxDuration. Jaeger UI v2.23 tài liệu hóa các tham số tìm kiếm như `service`, `start`, `end`, `limit`, `lookback`, `minDuration` và `maxDuration`.

Quy trình tạo link:

1. Mở Jaeger UI tại hostname mà người nhận có thể truy cập.
2. Chọn service cần điều tra.
3. Chọn operation nếu muốn thu hẹp vào một thao tác.
4. Thêm tags hoặc duration filter để mô tả điều kiện lỗi/chậm.
5. Chọn khoảng thời gian phù hợp với incident.
6. Chạy tìm kiếm và xác nhận kết quả.
7. Sao chép toàn bộ URL từ thanh địa chỉ.
8. Mở link trong cửa sổ riêng tư hoặc một phiên khác có quyền truy cập để kiểm tra link thực sự giữ các điều kiện.

Không chỉ sao chép hostname `https://jaeger.example.com`. Người nhận cần đường dẫn `/search` và toàn bộ query string để khôi phục truy vấn.

### Khi Jaeger được đặt sau reverse proxy

Nếu UI được publish dưới một prefix, ví dụ `https://observability.example.com/jaeger/`, link phải giữ prefix đó:

```text
https://observability.example.com/jaeger/search?service=checkout&...
```

Không tự bỏ prefix `/jaeger` khi gửi link. Browser có thể truy cập Jaeger qua Ingress hoặc reverse proxy, trong khi Query service bên trong cluster chỉ lắng nghe ở root path. Hãy dùng URL công khai mà người nhận thực sự truy cập được.

## 3. Các tham số tìm kiếm trên URL

Jaeger UI sử dụng query parameter để khôi phục điều kiện trên Search page. Các tham số thường gặp:

| Parameter | Ý nghĩa | Ví dụ |
|---|---|---|
| `service` | Tên service phát span | `service=checkout` |
| `operation` | Tên operation/span | `operation=POST%20%2Fcheckout` |
| `start` | Mốc bắt đầu tuyệt đối, Unix epoch microseconds | `start=1543917759557000` |
| `end` | Mốc kết thúc tuyệt đối, Unix epoch microseconds | `end=1543921359557000` |
| `lookback` | Khoảng thời gian tương đối được chọn trên UI | `lookback=1h` |
| `limit` | Số trace tối đa yêu cầu trong kết quả tìm kiếm UI | `limit=100` |
| `minDuration` | Duration nhỏ nhất để lọc span/trace phù hợp | `minDuration=200ms` |
| `maxDuration` | Duration lớn nhất để lọc span/trace phù hợp | `maxDuration=5s` |
| `tags` | Điều kiện thuộc tính/tag | `tags=http.status_code%3D500` |

Tên operation phải khớp với tên span mà instrumentation tạo ra. Ví dụ, nếu span name là `POST /checkout`, hãy dùng đúng chuỗi đó. Operation không nhất thiết giống tên route trong source code; cần xem operation list hoặc trace thực tế trong Jaeger.

Tags dùng để lọc theo thuộc tính span hoặc resource. Ví dụ điều kiện có thể là `http.status_code=500`, `error=true` hoặc `db.system.name=postgresql`. Các điều kiện tags được nhập theo cú pháp của Search form; khi đưa vào URL, hãy mã hóa toàn bộ giá trị đúng cách.

### Duration filter

Duration giúp tập trung vào request chậm hoặc loại bỏ thao tác quá ngắn. Các giá trị thường được biểu diễn theo đơn vị thời gian như:

- `100ms`: 100 mili giây.
- `1s`: một giây.
- `2m`: hai phút.

Ví dụ tìm trace có span kéo dài ít nhất 200 ms và tối đa 5 giây:

```text
minDuration=200ms&maxDuration=5s
```

Đây là bộ lọc duration trong tìm kiếm. Cần phân biệt duration của span phù hợp với điều kiện và tổng thời gian end-to-end của toàn trace; một trace có nhiều span song song không nhất thiết có tổng duration bằng tổng duration của tất cả span.

### Giới hạn kết quả

`limit` điều khiển số kết quả UI yêu cầu hiển thị. Tăng limit có thể giúp tìm thêm trace trong một cửa sổ thời gian, nhưng không làm tăng retention của storage và cũng không bảo đảm mọi backend trả kết quả theo cùng một thứ tự.

Nếu cần tìm kiếm có phân trang hoặc xử lý tập kết quả lớn trong chương trình, hãy dùng Query API v3 và cơ chế pagination mà API/backend hỗ trợ thay vì dựa vào giới hạn UI.

## 4. Giữ đúng ngữ cảnh thời gian

Thời gian là phần dễ gây sai lệch nhất khi chia sẻ link tìm kiếm. Jaeger UI sử dụng hai kiểu biểu diễn:

- `start` và `end`: hai mốc tuyệt đối theo Unix epoch microseconds.
- `lookback`: khoảng thời gian tương đối như `1h`, `2h` hoặc `24h`.

### Khoảng thời gian tuyệt đối

Mốc tuyệt đối xác định một cửa sổ thời gian cố định. Ví dụ, nếu sự cố diễn ra từ 14:00 đến 14:30 UTC, link chứa hai mốc bắt đầu/kết thúc tương ứng sẽ giữ cùng cửa sổ khi người khác mở vào ngày hôm sau.

Jaeger UI dùng microseconds kể từ Unix epoch cho tham số `start` và `end`. Đây là đơn vị khác với milliseconds thường gặp trong JavaScript `Date.now()`.

Quy đổi:

```text
Unix epoch microseconds = Unix epoch milliseconds × 1000
```

Nếu đưa milliseconds trực tiếp vào `start` hoặc `end`, thời điểm tìm kiếm sẽ sai lệch rất lớn. Khi tạo link thủ công, luôn kiểm tra đơn vị.

### Khoảng thời gian tương đối

`lookback=1h` biểu thị khoảng thời gian một giờ nhìn ngược từ hiện tại. Khi người nhận mở link sau 30 phút, cửa sổ “một giờ gần nhất” dịch chuyển theo thời điểm mở.

Relative lookback hữu ích cho dashboard hoặc link theo dõi liên tục, ví dụ “xem lỗi checkout trong 1 giờ gần nhất”. Nó không phù hợp khi cần tái lập chính xác một incident đã kết thúc.

### Chọn kiểu thời gian theo mục tiêu

| Mục tiêu chia sẻ | Cách dùng |
|---|---|
| Điều tra một incident đã xảy ra | Giữ `start` và `end` tuyệt đối |
| Theo dõi tình trạng đang diễn ra | Dùng `lookback` tương đối |
| Chuyển giao giữa các ca trực | Dùng `start/end` để người nhận thấy cùng cửa sổ |
| Báo cáo hậu kiểm hoặc postmortem | Dùng `start/end`, ghi rõ múi giờ trong nội dung |
| Dashboard cập nhật theo thời gian | Dùng lookback phù hợp và ghi rõ đây là cửa sổ động |

Một URL có thể chứa cả `start`, `end` và `lookback` như ví dụ trong tài liệu Jaeger UI. Khi cần tái lập chính xác, hãy kiểm tra URL do chính UI tạo ra và giữ nguyên các mốc tuyệt đối. Không tự thay `start/end` bằng thời gian mở link.

### UTC và múi giờ địa phương

Unix epoch không chứa múi giờ; nó biểu diễn một thời điểm tuyệt đối. Khi viết ghi chú chuyển giao, nên ghi giờ UTC hoặc ghi rõ múi giờ, ví dụ:

```text
Incident window: 2026-12-08 14:00–14:30 UTC
Equivalent local time: 2026-12-08 21:00–21:30 Asia/Ho_Chi_Minh
```

Nếu nhóm ở nhiều khu vực, dùng UTC làm chuẩn trao đổi giúp tránh hiểu nhầm. Đừng đổi giá trị epoch chỉ vì người nhận ở múi giờ khác; hãy đổi cách hiển thị thời gian trong ghi chú.

## 5. Tạo link đầy đủ cho một incident

Giả sử nhóm cần chia sẻ truy vấn:

- Service: `checkout`.
- Operation: `POST /checkout`.
- Chỉ tìm span có `http.status_code=500` và `error=true`.
- Duration tối thiểu 200 ms.
- Cửa sổ sự cố là 30 phút cố định.
- Hiển thị tối đa 100 kết quả.

Một URL minh họa:

```text
https://jaeger.example.com/search?service=checkout&operation=POST%20%2Fcheckout&start=1543917759557000&end=1543919559557000&lookback=30m&limit=100&minDuration=200ms&tags=http.status_code%3D500%20error%3Dtrue
```

Các timestamp trong ví dụ chỉ minh họa định dạng; hãy thay bằng epoch microseconds của incident thực tế. Đặc biệt, không copy timestamp mẫu vào báo cáo sự cố rồi coi đó là thời điểm incident của hệ thống.

Nhiều điều kiện tags nên được gộp vào một giá trị `tags` theo cú pháp Search form, ví dụ `http.status_code=500 error=true`. URL encoding biến dấu cách thành `%20` hoặc cách biểu diễn tương đương mà query-string encoder tạo ra. Để tương thích giữa các phiên bản UI, tránh tạo nhiều query parameter trùng tên cho cùng một trường; tạo một giá trị tags duy nhất.

### Kiểm tra link trước khi gửi

Sau khi tạo URL:

1. Sao chép URL sang một tab mới.
2. Xác nhận service và operation được điền đúng.
3. Xác nhận tags và duration filter vẫn hiển thị trong form.
4. Kiểm tra khoảng thời gian hiển thị khớp với ghi chú incident.
5. Chạy lại truy vấn và so sánh số kết quả.
6. Mở một trace từ kết quả để xác nhận dữ liệu thuộc đúng incident.
7. Nếu có quyền, kiểm tra bằng một tài khoản/phiên làm việc khác để bảo đảm link không phụ thuộc trạng thái form cũ.

Nếu URL dài, có thể gửi qua hệ thống quản lý sự cố hoặc tài liệu nội bộ có hỗ trợ link. Không rút gọn URL qua một dịch vụ công cộng nếu link chứa hostname nội bộ hoặc thông tin vận hành nhạy cảm.

## 6. Sinh URL bằng JavaScript

Khi tạo link tự động từ dashboard hoặc trang nội bộ, dùng `URLSearchParams` thay vì nối chuỗi thủ công. API này mã hóa dấu cách, dấu bằng và ký tự đặc biệt trong giá trị query.

Ví dụ:

```javascript
const startMs = Date.parse("2026-12-08T14:00:00Z");
const endMs = Date.parse("2026-12-08T14:30:00Z");

const params = new URLSearchParams({
  service: "checkout",
  operation: "POST /checkout",
  start: String(startMs * 1000),
  end: String(endMs * 1000),
  lookback: "30m",
  limit: "100",
  minDuration: "200ms",
  tags: "http.status_code=500 error=true"
});

const searchUrl = window.location.origin + "/search?" + params.toString();
console.log(searchUrl);
```

Điểm cần nhớ:

- `Date.parse()` trả milliseconds; nhân 1000 để chuyển sang microseconds cho Jaeger UI.
- `URLSearchParams` tự mã hóa giá trị query.
- `tags` là một chuỗi gồm nhiều điều kiện, không cần tự nối nhiều tham số cùng tên.
- `window.location.origin` lấy hostname hiện tại. Nếu Jaeger được publish dưới base path, hãy thêm prefix tương ứng thay vì luôn dùng `/search` ở root.

Nếu trang nội bộ chạy ở một hostname khác Jaeger, đặt base URL từ cấu hình ứng dụng, ví dụ `https://jaeger.example.com`, thay vì dùng origin của dashboard.

## 7. Sinh URL bằng PowerShell

Có thể tạo search link từ một script PowerShell phục vụ quy trình incident response:

```powershell
$jaegerBase = "https://jaeger.example.com"
$startUtc = [DateTimeOffset]::Parse("2026-12-08T14:00:00Z")
$endUtc = [DateTimeOffset]::Parse("2026-12-08T14:30:00Z")

$startMicros = $startUtc.ToUnixTimeMilliseconds() * 1000
$endMicros = $endUtc.ToUnixTimeMilliseconds() * 1000

$params = [System.Collections.Specialized.OrderedDictionary]::new()
$params["service"] = "checkout"
$params["operation"] = "POST /checkout"
$params["start"] = "$startMicros"
$params["end"] = "$endMicros"
$params["lookback"] = "30m"
$params["limit"] = "100"
$params["minDuration"] = "200ms"
$params["tags"] = "http.status_code=500 error=true"

$encoded = foreach ($entry in $params.GetEnumerator()) {
    [System.Uri]::EscapeDataString([string]$entry.Key) + "=" +
    [System.Uri]::EscapeDataString([string]$entry.Value)
}

$searchUrl = $jaegerBase.TrimEnd("/") + "/search?" + ($encoded -join "&")
$searchUrl
```

Trong PowerShell, `ToUnixTimeMilliseconds()` cũng trả milliseconds. Nhân 1000 để có microseconds trước khi đưa vào URL. `EscapeDataString` mã hóa riêng từng key và value, tránh lỗi khi operation có dấu cách hoặc tags có dấu bằng.

Nếu Jaeger được publish sau prefix, ví dụ `https://observability.example.com/jaeger`, hãy đặt `$jaegerBase` là URL có prefix đó.

## 8. Chia sẻ link đến một trace cụ thể

Khi đã xác định Trace ID, có thể chia sẻ trực tiếp trang trace:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736
```

Trang trace hiển thị timeline, service, operation, span attributes, events và quan hệ cha-con. Link này thích hợp khi muốn người nhận tập trung vào một request cụ thể.

Có thể thêm `uiEmbed=v0` để mở trang trace trong embedded mode, thường dùng khi nhúng Jaeger UI vào dashboard hoặc ứng dụng khác:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

Với trang search, `uiEmbed=v0` cũng là tham số giao diện được Jaeger hỗ trợ. Nó thay đổi cách hiển thị để nhúng trang, không bổ sung điều kiện truy vấn.

Không nhầm Trace ID với URL search filter. Nếu gửi link trace, người nhận mở đúng trace đó. Nếu gửi link search, người nhận có thể mở nhiều trace thỏa điều kiện và chọn trace cần phân tích.

## 9. Tham số giao diện không phải điều kiện truy vấn

Một số query parameter thay đổi cách trình bày trang nhưng không thay đổi tập dữ liệu được tìm kiếm.

| Parameter | Tác dụng |
|---|---|
| `uiEmbed=v0` | Bật embedded mode |
| `uiSearchHideGraph=1` | Ẩn scatter plot phía trên kết quả tìm kiếm |
| `uiTimelineCollapseTitle=1` | Thu gọn phần tiêu đề trace khi mở trace page |
| `uiTimelineHideMinimap=1` | Ẩn minimap trong trace timeline |
| `uiTimelineHideSummary=1` | Ẩn phần summary của trace |

Ví dụ:

```text
https://jaeger.example.com/search?service=checkout&lookback=1h&uiEmbed=v0&uiSearchHideGraph=1
```

Trong link trên, `service` và `lookback` xác định truy vấn; `uiEmbed` và `uiSearchHideGraph` chỉ thay đổi bố cục.

Khi gửi link cho nhóm điều tra, chỉ thêm UI parameter nếu có lý do rõ ràng. Không nên xóa chúng một cách vô ý nếu link được nhúng vào dashboard và phụ thuộc vào embedded mode.

## 10. Dùng Query API v3 khi cần tự động hóa

Search URL là cách thuận tiện để con người mở Jaeger UI. Nếu cần một script truy vấn, dashboard khác hoặc dịch vụ tự động hóa, nên dùng API truy vấn ổn định thay vì gọi các endpoint nội bộ mà UI sử dụng.

Jaeger v2.23 cung cấp Query API v3 qua:

- HTTP JSON trên cổng 16686, dưới prefix `/api/v3/`.
- gRPC QueryService trên cổng 16685.

API v3 được tài liệu Jaeger đánh dấu stable. Ngược lại, các endpoint JSON nội bộ dưới `/api/*` mà UI sử dụng có trạng thái internal và có thể thay đổi. Không nên xây dựng tích hợp lâu dài dựa trên endpoint nội bộ chưa được công bố.

### Ví dụ POST đến trace-summaries

Endpoint `POST /api/v3/trace-summaries` nhận query JSON. Ví dụ:

```http
POST https://jaeger.example.com/api/v3/trace-summaries
Content-Type: application/json

{
  "query": {
    "service_name": "checkout",
    "operation_name": "POST /checkout",
    "attributes": {
      "http.status_code": "500",
      "error": "true"
    },
    "start_time_min": "2026-12-08T14:00:00Z",
    "start_time_max": "2026-12-08T14:30:00Z",
    "duration_min": "200ms",
    "search_depth": 100
  }
}
```

Các trường:

- `service_name`: lọc span theo service.
- `operation_name`: lọc theo operation/span name.
- `attributes`: map key-value, giá trị được biểu diễn dưới dạng chuỗi.
- `start_time_min`: mốc bắt đầu bao gồm trong cửa sổ tìm kiếm.
- `start_time_max`: mốc kết thúc không bao gồm trong cửa sổ tìm kiếm.
- `duration_min`: duration tối thiểu của span phù hợp.
- `search_depth`: giới hạn độ sâu tìm kiếm theo khả năng backend.

API v3 dùng timestamp RFC-3339 cho HTTP JSON, khác với `start`/`end` microseconds của Search URL UI. Không sao chép trực tiếp giá trị epoch microseconds từ URL vào trường RFC-3339 của API.

### Khi nào dùng GET và POST?

GET tiện cho truy vấn nhỏ và dễ quan sát trong log request. POST phù hợp khi query có nhiều điều kiện hoặc JSON phức tạp, tránh URL quá dài và khó mã hóa.

Nếu cần pagination, sử dụng API và backend có hỗ trợ pagination theo hợp đồng API. Query service có thể trả token trang tiếp theo; client phải gửi lại token nguyên vẹn với cùng query. Không tự tạo hoặc sửa page token.

## 11. Ghi ngữ cảnh khi chuyển giao incident

Một URL không thể thay thế hoàn toàn ghi chú điều tra. Khi gửi link cho người khác, hãy kèm phần mô tả ngắn để họ hiểu vì sao truy vấn được tạo và cần xem gì.

Một ghi chú chuyển giao hữu ích có thể gồm:

```text
Incident: Checkout API tăng lỗi 5xx
Service: checkout
Operation: POST /checkout
Time window: 2026-12-08 14:00–14:30 UTC
Filters: http.status_code=500, error=true
Duration: >= 200ms
Trace count: 100 kết quả tối đa
Question: Xác định downstream service có latency hoặc lỗi tăng bất thường.

Jaeger search:
https://jaeger.example.com/search?...
```

Thông tin nên có:

- Tên service và operation.
- Thời gian bắt đầu/kết thúc, ghi rõ UTC hoặc múi giờ.
- Điều kiện tags/duration.
- Số lượng kết quả và giới hạn tìm kiếm.
- Trace ID tiêu biểu nếu đã tìm được.
- Câu hỏi cần người nhận xác minh.
- Link search hoặc trace tương ứng.

Không khẳng định “không có lỗi” chỉ vì link trả về không có trace. Có thể ứng dụng chưa được instrument, sampling đã loại trace, collector bị mất dữ liệu, storage hết retention hoặc người nhận không có quyền truy cập.

## 12. Bảo mật khi chia sẻ URL

Query string thường được lưu trong browser history, proxy access log, hệ thống analytics và có thể xuất hiện trong HTTP referrer tùy chính sách trình duyệt. Vì vậy, URL tìm kiếm phải được xem như dữ liệu có thể bị ghi lại.

Không đưa vào URL:

- Access token, session ID, API key hoặc mật khẩu.
- Email, số điện thoại hoặc định danh cá nhân nếu không cần thiết.
- Query value có chứa dữ liệu nghiệp vụ nhạy cảm.
- Nội dung request/response hoặc SQL literal.
- Hostname nội bộ hoặc đường dẫn có thể tiết lộ cấu trúc mạng nếu chia sẻ ra ngoài tổ chức.

Tags filter nên dùng giá trị an toàn như status code, operation type, environment hoặc mã tương quan đã được phê duyệt. Nếu cần tìm theo một định danh nhạy cảm, hãy cân nhắc pseudonymous ID hoặc công cụ nội bộ có kiểm soát quyền truy cập.

Link Jaeger không tự cấp quyền truy cập. Người nhận vẫn cần xác thực, được phép truy cập hostname, và có quyền đọc trace trong storage. Khi chia sẻ ra ngoài nhóm, hãy kiểm tra quyền truy cập và chính sách dữ liệu trước khi gửi.

## 13. Chẩn đoán link tìm kiếm không tái lập được

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Link mở trang Search nhưng form trống | Query string bị cắt hoặc URL encoding sai | Kiểm tra toàn bộ URL, dấu `&`, `=` và mã hóa giá trị |
| Không có kết quả dù người gửi thấy trace | `start/end` sai đơn vị hoặc sai cửa sổ thời gian | Xác nhận UI dùng epoch microseconds và so sánh UTC |
| Kết quả khác khi mở vào ngày khác | Chỉ dùng relative lookback | Dùng start/end tuyệt đối cho incident đã kết thúc |
| Operation không được áp dụng | Tên operation sai hoặc encoding sai | So sánh với operation list/span name thực tế |
| Tags filter biến mất | Giá trị tags bị tách sai hoặc lặp query key | Dùng một tham số tags chứa toàn bộ biểu thức và kiểm tra form sau khi mở |
| Duration filter không hiển thị | Giá trị không đúng định dạng hoặc parameter bị lặp | Dùng một minDuration/maxDuration hợp lệ, ví dụ 200ms hoặc 5s |
| Người nhận bị 404 | Thiếu base path sau Ingress hoặc hostname sai | Dùng URL công khai đầy đủ mà UI đang phục vụ |
| Link mở được UI nhưng không xem được trace | Người nhận thiếu quyền hoặc storage không còn dữ liệu | Kiểm tra xác thực, RBAC và retention |
| API trả 400 | Timestamp hoặc query JSON không đúng schema | Dùng RFC-3339 cho API v3 và kiểm tra cấu trúc query |
| API trả 200 nhưng kết quả rỗng | Điều kiện AND quá chặt hoặc dữ liệu không được ingest | Nới từng filter để khoanh vùng và kiểm tra sampling/ingest |

### Quy trình điều tra

1. **Mở link gốc của người gửi.** Xác nhận hostname, base path và route `/search`.
2. **Đối chiếu query string.** Kiểm tra service, operation, tags, duration, start, end và limit.
3. **Xác nhận thời gian.** Chuyển mốc epoch microseconds sang UTC và đối chiếu với thời điểm incident.
4. **Kiểm tra form UI.** Sau khi mở link, các trường phải phản ánh đúng điều kiện đã chia sẻ.
5. **Nới filter từng bước.** Bỏ duration hoặc tags một lần để xác định điều kiện nào loại hết kết quả.
6. **Tìm theo Trace ID đã biết.** Nếu link search không có kết quả nhưng trace ID cụ thể vẫn mở được, xem lại điều kiện tìm kiếm.
7. **Kiểm tra quyền và retention.** Xác nhận người nhận truy cập cùng Jaeger instance/storage và trace còn trong thời hạn lưu.
8. **Kiểm tra sampling/ingest.** Nếu không có trace ở bất kỳ truy vấn nào, điều tra sampling, OTLP receiver, processor, exporter và backend.

Không nên dùng endpoint `/api/*` nội bộ để sửa lỗi search link. Nếu cần kiểm tra bằng chương trình, dùng Query API v3 được tài liệu hóa.

## 14. Giới hạn kết quả và retention

Một search link tái lập được không bảo đảm kết quả sẽ luôn giống nhau. Storage có thể tiếp tục nhận trace mới, xóa trace cũ theo retention hoặc thay đổi dữ liệu do sampling và ingestion.

Các yếu tố ảnh hưởng:

- **Retention:** trace đã hết thời hạn lưu sẽ không còn trong kết quả.
- **Sampling:** trace không được chọn ở SDK sẽ không tồn tại trong storage.
- **Ingestion delay:** trace mới có thể chưa được ghi hoặc index ngay tại thời điểm mở link.
- **Search limit:** `limit` có thể làm kết quả bị giới hạn.
- **Storage behavior:** backend có thể có giới hạn truy vấn hoặc cách sắp xếp kết quả riêng.
- **Access control:** quyền người nhận có thể khác người gửi.

Đối với báo cáo hậu kiểm, hãy ghi lại Trace ID của các mẫu quan trọng và lưu metadata incident bên ngoài Jaeger theo chính sách tổ chức. Không dựa vào một search URL như bản lưu trữ bất biến của toàn bộ trace.

## 15. Bài thực hành: tạo link chuyển giao sự cố

Mục tiêu: tạo một URL để đồng nghiệp mở đúng truy vấn checkout 500 trong một cửa sổ thời gian cố định.

**Bước 1 — Chọn service và operation.** Trong Jaeger UI, chọn service `checkout` và operation `POST /checkout`.

**Bước 2 — Chọn filter.** Đặt tags `http.status_code=500 error=true` và duration tối thiểu `200ms`.

**Bước 3 — Chọn thời gian.** Chọn khoảng thời gian incident đã kết thúc. Ghi lại UTC start và end.

**Bước 4 — Chạy search.** Xác nhận kết quả có trace phù hợp, kiểm tra một trace mẫu và ghi lại Trace ID.

**Bước 5 — Sao chép URL.** Giữ nguyên query string từ thanh địa chỉ. Nếu tạo bằng script, dùng URLSearchParams và chuyển timestamp sang microseconds.

**Bước 6 — Mở lại link.** Dùng tab riêng hoặc phiên làm việc khác, kiểm tra service, operation, tags, duration và time range.

**Bước 7 — Ghi chú chuyển giao.** Kèm link, cửa sổ thời gian UTC, điều kiện filter và câu hỏi cần người nhận điều tra.

**Bước 8 — So sánh kết quả.** Đối chiếu số trace và một số Trace ID mẫu giữa hai phiên. Nếu khác nhau, kiểm tra quyền, storage, retention và thời điểm mở link.

Kết quả mong đợi: người nhận có thể mở link và tái lập cùng điều kiện tìm kiếm trong Jaeger, hiểu rõ cửa sổ thời gian và tiếp tục phân tích mà không phải dựng lại truy vấn từ đầu.

## 16. Checklist trước khi chia sẻ

- [ ] URL dùng đúng hostname và base path mà người nhận truy cập được.
- [ ] Route là `/search` nếu muốn chia sẻ truy vấn, hoặc `/trace/<trace-id>` nếu muốn mở một trace cụ thể.
- [ ] Service và operation khớp với dữ liệu Jaeger.
- [ ] Tags và duration filter được giữ trong URL.
- [ ] Giá trị query được URL-encode đúng.
- [ ] Không có query parameter trùng tên do tạo link thủ công.
- [ ] `start/end` dùng Unix epoch microseconds của Jaeger UI.
- [ ] Thời gian được ghi rõ UTC hoặc múi giờ trong ghi chú.
- [ ] Dùng thời gian tuyệt đối cho incident đã kết thúc.
- [ ] `lookback` chỉ được dùng khi muốn cửa sổ thời gian động.
- [ ] `limit` đủ lớn cho mục tiêu điều tra.
- [ ] UI parameter không bị nhầm với điều kiện tìm kiếm.
- [ ] Link đã được mở thử trong một tab/phiên khác.
- [ ] Người nhận có quyền truy cập Jaeger và trace còn trong retention.
- [ ] Không đưa token, PII hoặc dữ liệu nhạy cảm vào URL.
- [ ] Dùng API v3 stable cho automation thay vì endpoint nội bộ `/api/*`.

## Kết luận

Chia sẻ đường dẫn tìm kiếm có đủ điều kiện giúp nhóm tái lập cùng truy vấn và cùng cửa sổ điều tra trong Jaeger. Search link cần giữ service, operation, tags, duration và các tham số thời gian. Với incident đã kết thúc, start/end tuyệt đối theo Unix epoch microseconds giúp người nhận mở đúng khoảng thời gian; lookback tương đối phù hợp hơn cho theo dõi liên tục. Khi cần tự động hóa, dùng Query API v3 ổn định và phân biệt timestamp RFC-3339 của API với epoch microseconds trong URL UI.

## Tài liệu tham khảo

- [Jaeger v2.23 — Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger UI — Source Repository](https://github.com/jaegertracing/jaeger-ui)
- [Jaeger API v3 — Query Service Protobuf](https://github.com/jaegertracing/jaeger-idl/blob/main/proto/api_v3/query_service.proto)
