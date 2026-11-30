# Kiểm chứng log trước sau xử lý và tránh mất trường quan trọng

Một pipeline có thể chạy không báo lỗi nhưng làm mất số 0 đầu của request ID, đổi sai đơn vị thời lượng hoặc bỏ một phần stack trace. Record vẫn xuất hiện trong tìm kiếm, nên việc chỉ kiểm tra “có log” không phát hiện được những thay đổi đó.

Kiểm chứng trước và sau xử lý cần dựa trên hợp đồng trường: giá trị nào phải giữ, giá trị nào được chuyển đổi và dữ liệu nào phải được loại theo chủ đích. Kết quả còn cần được thử trong truy vấn, routing và những downstream thực sự sử dụng nó.

Bài học hướng dẫn cách lập fixture, so sánh theo ngữ nghĩa, kiểm tra từng ranh giới và xác nhận bằng record mới. Mọi mẫu là dữ liệu giả; không dùng secret hoặc payload người dùng thật để thử quy tắc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại field phải giữ, được biến đổi, tùy chọn và phải loại.
- So sánh record theo ngữ nghĩa thay vì chỉ so chuỗi JSON.
- Kiểm tra timestamp, kiểu số, đơn vị, ID và stack trace.
- Nhận diện field bị mất do xung đột tên hoặc cấu trúc lồng nhau.
- Phân biệt parser preview với dữ liệu thực tế đã qua toàn pipeline.
- Kiểm tra downstream cùng độ bao phủ sau thay đổi.
- Ghi giới hạn bằng chứng và khả năng xử lý dữ liệu lịch sử.

Bạn nên hiểu parsing, remapping, chuyển kiểu và indexing là những bước khác nhau trong vòng đời logs.

## 2. Bắt đầu bằng hợp đồng trường

Không phải mọi khác biệt đều là lỗi. Chuyển `level=ERROR` thành status chuẩn `error` là thay đổi mong muốn. Xóa một token giả trong bài kiểm tra cũng là kết quả cần đạt. Ngược lại, biến ID `000123` thành số 123 có thể phá liên kết.

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Phải giữ ngữ nghĩa | Điều gì cần còn nguyên để điều tra? | Request ID, trace context, mốc sự kiện, HTTP method |
| Được biến đổi | Phép chuyển đổi nào đã được định nghĩa? | Giây sang ms, level sang status chuẩn |
| Tùy chọn có điều kiện | Khi nào field được phép thiếu? | Field chỉ có ở một loại sự kiện |
| Phải loại hoặc che | Điều gì không được còn trong output? | Token thử, mật khẩu hoặc dữ liệu không được phép |
| Metadata phát sinh | Trường nào do collector hoặc hệ thống tạo? | Thông tin nguồn và thời gian quan sát theo cơ chế |

Ghi hợp đồng trước khi sửa processor. Nếu chỉ xem output rồi quyết định field nào “có vẻ không cần”, bạn dễ hợp thức hóa mất dữ liệu ngoài dự kiến.

### Giữ quan trọng không đồng nghĩa giữ mọi raw data

Một bản sao raw có thể giúp kiểm chứng nhưng cũng có thể chứa dữ liệu nhạy cảm. Chỉ giữ hoặc chia sẻ theo phạm vi được phép, ưu tiên fixture giả và mô tả giá trị mong đợi.

Nếu field phải được che, tiêu chí thành công là không còn giá trị không được phép ở những bản sao thuộc phạm vi xử lý, không phải giữ nó để tiện debug.

## 3. Chọn ranh giới để quan sát

Có thể cần phân biệt:

```text
A. Record ứng dụng tạo tại nguồn.
B. Record mà collector đọc sau các bước nguồn như multiline.
C. Đầu vào đại diện của pipeline hoặc processor đang thử.
D. Output preview của processor hoặc chuỗi xử lý.
E. Record thực tế có thể tìm ở Datadog sau đường xử lý.
F. Những đích khác đã được cấu hình, như archive hoặc metrics từ logs.
```

Không phải mọi ranh giới đều có sẵn một bản snapshot cho người dùng. Ghi rõ đâu là dữ liệu quan sát trực tiếp, đâu là fixture đại diện và đâu chưa có bằng chứng.

### Vì sao so đúng ranh giới quan trọng?

Nếu stack trace đã bị tách thành nhiều record tại collector, parser phía sau có thể chưa từng nhận toàn bộ trace trong một record. So output với một fixture ghép đầy đủ sẽ không mô tả đúng đường thực tế.

Nếu record bị index exclusion, nó có thể không xuất hiện trong tập tìm kiếm dù processor đã xử lý. Đây là vấn đề khả năng quan sát ở chặng sau, chưa tự là mất field trong parser.

## 4. Fixture mẫu có các field dễ bị làm sai

Ví dụ record lab:

```json
{
  "lab_event_id": "lp-check-001",
  "message": "Lab checkout failed",
  "event_time": "2026-11-29T16:00:00.123+07:00",
  "level": "ERROR",
  "app": "checkout-api",
  "http": {
    "method": "POST",
    "status_code": "504",
    "route": "/orders/{order_id}"
  },
  "elapsed_seconds": "1.25",
  "request_id": "000123",
  "dd": {
    "trace_id": "1234567890123456789",
    "span_id": "987654321098765432"
  },
  "error": {
    "stack": "java.lang.IllegalStateException: Lab failure\n\tat com.example.Checkout.submit(Checkout.java:42)\nCaused by: java.net.SocketTimeoutException: Lab timeout"
  },
  "authorization": "fake-test-token-001"
}
```

`authorization` chứa giá trị giả để thử chính sách loại hoặc che. Không thay bằng token thật.

Timestamp là mốc minh họa. Với phép thử dữ liệu mới, sử dụng thời gian phù hợp và ghi múi giờ để tìm đúng cửa sổ.

### Hợp đồng kết quả cho fixture

| Field hoặc ý nghĩa | Kết quả mong muốn |
| --- | --- |
| Dấu mốc lab | Còn đủ để tìm record thử trong phạm vi được chọn |
| Thời điểm sự kiện | Cùng thời điểm với 09:00:00.123 UTC của ngày trong ví dụ |
| Service | `checkout-api` theo remapper được cấu hình |
| Status | `error`, tách khỏi HTTP status code |
| `http.status_code` | Số nguyên 504 |
| `http.method` | Vẫn là `POST` |
| `http.route` | Vẫn theo route template đã định nghĩa |
| `duration_ms` | Số 1.250 theo phép đổi giây sang ms |
| `request_id` | Chuỗi `000123` |
| Trace và span ID | Bảo toàn biểu diễn đúng định dạng nguồn và cơ chế correlation |
| Stack trace | Giữ nội dung cùng thứ tự các phần cần điều tra |
| Giá trị token thử | Không còn ở output thuộc phạm vi cần che |

Các field gốc như `app` hoặc `elapsed_seconds` được giữ hay loại theo thiết kế đã ghi. Không coi việc chúng biến mất là lỗi nếu đã chủ đích ánh xạ và loại, cũng không bỏ qua nếu việc mất chưa được xác nhận.

## 5. So sánh theo ngữ nghĩa thay vì byte JSON

Hai JSON object có thứ tự key khác nhau vẫn có thể mô tả cùng dữ liệu. Một timestamp có thể đổi cách biểu diễn múi giờ nhưng vẫn là cùng một thời điểm.

Ngược lại, hai giá trị nhìn gần giống có thể khác ý nghĩa:

| Trước và sau | Đánh giá theo hợp đồng ví dụ |
| --- | --- |
| Thời gian `+07:00` sang UTC cùng instant | Có thể đúng |
| `"504"` sang số 504 | Đúng nếu đã chủ đích chuyển kiểu |
| `"1.25"` giây sang số 1.250 ms | Đúng nếu hệ số và ranh giới đo đúng |
| `"000123"` sang số 123 | Sai với ID cần bảo toàn |
| `http` object chỉ còn status, mất method | Mất thông tin ngoài dự kiến |
| Token thử bị loại theo phạm vi | Đúng theo chính sách |

### Không bỏ qua mọi khác biệt về thứ tự

Thứ tự key object thường không có ý nghĩa nghiệp vụ. Thứ tự frame trong stack trace hoặc phần tử một mảng công việc có thể rất quan trọng.

Chỉ chuẩn hóa những khác biệt biểu diễn đã được cho phép. Không sắp xếp mọi mảng hoặc bỏ mọi timestamp chỉ để so sánh dễ hơn.

### Metadata phát sinh cần tiêu chí riêng

Thời điểm tiếp nhận hoặc định danh hạ tầng có thể được tạo trong lúc chạy. Có thể kiểm tra kiểu và phạm vi thay vì yêu cầu bằng một literal trong fixture.

Nhưng timestamp sự kiện, môi trường hoặc nguồn phục vụ routing không được tự bỏ khỏi kiểm tra chỉ vì chúng có chữ “metadata”.

## 6. Kiểm tra timestamp như một thời điểm

Cần xác nhận:

- Field nguồn dùng format nào?
- Có offset hoặc timezone không?
- Nếu là epoch, đơn vị là giây hay mili giây?
- Field nào cuối cùng làm timestamp chuẩn?
- Có processor khác cùng tác động không?

Với mẫu, `16:00:00.123+07:00` tương ứng `09:00:00.123Z`. Đó là chuyển biểu diễn, không phải mất bảy giờ sự kiện.

Nếu timestamp bị hiểu theo timezone mặc định khác, log có thể nằm ngoài cửa sổ bạn đang tìm. Nếu cast một epoch giây thành số rồi đọc như mili giây, kết quả có thể lệch rất xa.

Preview cần kiểm tra field đã parse; kiểm chứng đầu cuối cần kiểm tra record thực tế được tìm theo đúng thời điểm. Một trường custom `event_time` vẫn còn không chứng minh date remapper đã chọn nó.

## 7. Kiểm tra số, đơn vị và miền giá trị

Với thời lượng:

```text
Nguồn: elapsed_seconds = "1.25".
Sau chuyển kiểu: 1,25 giây.
Sau đổi đơn vị: duration_ms = 1.250 ms.
```

Thử những giá trị dễ đối chiếu, cả nhỏ và lớn. Kiểm tra loại số, phần thập phân và dấu.

### Những lỗi cần bắt

- Chỉ đổi tên thành `_ms` nhưng không nhân hệ số.
- Nhân hệ số cho cả nguồn vốn đã dùng ms.
- Ép số thập phân thành integer không theo thiết kế.
- Bỏ dấu chấm hoặc dấu phẩy sai cách.
- Gán giá trị lỗi thành 0 khiến thống kê tốt lên giả.
- Chuyển một ID thành số vì chỉ chứa chữ số.

Một trường số tồn tại chưa đủ; nó cần đúng đơn vị và đại diện đúng giai đoạn xử lý.

Nếu miền thời lượng yêu cầu không âm, thử giá trị âm như một mẫu không hợp lệ và xác định đường xử lý. Đừng tự lấy trị tuyệt đối để biến lỗi nguồn thành dữ liệu có vẻ đúng.

## 8. Bảo toàn request ID và trace context

ID dùng để nối dữ liệu cần được giữ đúng biểu diễn của cơ chế đang dùng. Trace ID, span ID hoặc request ID không nên được đưa qua phép tính số chỉ để chuẩn hóa.

### Rủi ro mất chính xác

Một số môi trường biểu diễn số bằng dạng không giữ chính xác mọi integer lớn. Nếu một ID dài bị chuyển thành số rồi serialize lại, một số chữ số có thể thay đổi mà người đọc khó nhận ra.

Vì vậy, với ID theo hợp đồng chuỗi, giữ chuỗi và kiểm tra toàn bộ giá trị. Không chỉ so prefix hoặc số ký tự.

### Định dạng tracer có thể khác nhau

Trace ID có thể dùng biểu diễn và độ dài khác theo SDK hoặc cơ chế tracing. Không tự cắt ID, đổi mọi thứ sang decimal hoặc gán một chiều dài duy nhất cho mọi nguồn.

Đối chiếu với định dạng correlation được hỗ trợ và dữ liệu tracer thực tế. Field đã giữ đúng không tự chứng minh trace tương ứng còn có trong tập được giữ.

### Kiểm tra liên kết thực tế khi thuộc phạm vi

Với một request lab có cả log và trace, thử đi từ record tới trace hoặc đối chiếu cùng ngữ cảnh theo khả năng được cấu hình. Nếu không thấy trace, phân biệt lỗi ID với sampling, thời gian lưu, quyền và đường thu thập APM.

Không dùng việc “có trường trace_id” làm bằng chứng toàn bộ correlation đã hoạt động.

## 9. Bảo toàn object và stack trace

### Cấu trúc lồng nhau

Một processor ghi đích `http` có thể làm mất các nhánh nếu cấu hình không giữ cấu trúc theo mong đợi. Kiểm tra các sibling field như method và route sau khi đổi status code.

Không chỉ xác nhận field vừa sửa. Những field cạnh nó cũng là một phần hợp đồng.

### Stack trace

So record lỗi đầy đủ:

- Exception gốc còn không?
- Các frame quan trọng còn và đúng thứ tự không?
- `Caused by` hoặc `Suppressed` có bị cắt không?
- Newline có còn biểu diễn đúng cho việc đọc không?
- Có nhiều exception độc lập bị ghép vào một record không?

Chỉ thấy chuỗi `Caused by` không đủ để xác nhận toàn bộ stack trace đã giữ. Dùng fixture có phần đầu, giữa và cuối dễ nhận diện.

CRLF và LF có thể là khác biệt biểu diễn được chấp nhận nếu nội dung và ranh giới không đổi. Nhưng không chuẩn hóa bằng cách xóa mọi khoảng trắng nếu điều đó che mất cấu trúc cần điều tra.

## 10. Kiểm tra dữ liệu phải được loại hoặc che

Trong fixture, token giả cần biến mất hoặc được thay bằng biểu diễn theo chính sách. Hãy kiểm tra mọi nơi thuộc phạm vi output cần bảo vệ:

- Thuộc tính đã extract.
- Message hoặc raw text còn giữ.
- Bản sao field nguồn sau remapping.
- Object lồng hoặc chuỗi payload đã được parse.
- Những đích dữ liệu khác đã được cấu hình liên quan.

Một field bị che nhưng message vẫn chứa nguyên giá trị thử là kết quả chưa đạt đối với yêu cầu che toàn record đó.

Không giữ secret thật trong fixture hoặc báo cáo để tiện so sánh. Dùng giá trị giả có dấu mốc và tiêu chí rõ.

Việc che tại một pipeline không tự chứng minh mọi bản sao trước ingestion hoặc ngoài pipeline đã được xử lý. Ghi giới hạn phạm vi của bằng chứng.

## 11. Xây bảng thử thay vì chỉ một record đẹp

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Record đủ trường | Hợp đồng chuẩn |
| Thiếu field bắt buộc | Có đường nhận diện, không biến thành dữ liệu bình thường giả |
| Null hoặc rỗng | Hành vi khác zero được giữ đúng |
| Giá trị số lỗi | Không có cast hoặc fallback gây sai nghĩa |
| ID có số 0 đầu hoặc rất dài | Bảo toàn chuỗi đầy đủ |
| Nguồn và đích cùng tồn tại | Quy tắc ưu tiên không làm mất dữ liệu chưa được cho phép |
| Object có nhiều nhánh | Sibling field còn nguyên theo hợp đồng |
| Stack trace dài hoặc multiline | Đủ nội dung và ranh giới |
| Field nhạy cảm thử | Được loại ở những bản sao trong phạm vi |
| Nguồn khác | Không chịu thay đổi ngoài dự kiến |

Đặt kết quả mong đợi cho từng field. Một dấu PASS chung không đủ để người khác hiểu điều gì đã được bảo đảm.

Nếu dùng fallback parser, phân biệt record parse đầy đủ với record chỉ được giữ dưới dạng chưa parse. Tỷ lệ có rule khớp không tự là tỷ lệ chuẩn hóa thành công.

## 12. Thử từng bước và thử cả chuỗi

Một processor riêng có thể đúng nhưng chuỗi tổng thể sai vì bước sau ghi đè hoặc pipeline khác cùng tác động.

Trình tự kiểm tra:

1. Xác nhận source attribute và input thật của bước cần thử.
2. Thử parsing với fixture.
3. Thử remapping cùng lựa chọn giữ nguồn hoặc xử lý xung đột.
4. Thử chuyển kiểu và đổi đơn vị.
5. Thử các remapper thuộc tính chuẩn.
6. Xem output cuối của toàn đường có thể kiểm tra.
7. Gửi probe mới qua đường collector thực tế.

Nếu công cụ chỉ cho xem preview một phần, ghi rõ phần chưa xác nhận. Không gọi một preview processor là snapshot của mọi pipeline đang hoạt động.

### Tách lỗi logic khỏi lỗi đường dữ liệu

Probe không tới có thể do collector, site, index hoặc quyền. Probe tới nhưng field sai có thể do pipeline hoặc nguồn thực khác fixture.

Xác định record cùng dấu mốc trước, rồi mới đánh giá các field. Tránh đồng thời đổi mạng, parser và routing khiến bạn không biết hành động nào tạo khác biệt.

## 13. Kiểm tra truy vấn và downstream

Một schema đúng trong preview cần hoạt động với những nơi sử dụng nó.

Ví dụ sau khi xác nhận HTTP code là số:

```text
@http.status_code:[500 TO 599]
```

Với request ID cần giữ chuỗi:

```text
@request_id:"000123"
```

Dùng query phù hợp với field thực tế đã được xử lý. Một cột không hiển thị trên bảng không có nghĩa field bị mất; mở đầy đủ record trước khi kết luận.

### Những downstream cần kiểm tra

| Nơi sử dụng | Nguy cơ khi field thay đổi |
| --- | --- |
| Query và bảng tìm kiếm | Tên hoặc kiểu không còn khớp |
| Dashboard | Nhóm hoặc phép tổng hợp chỉ còn tập con |
| Log-based metric | Mất điều kiện lọc hoặc tăng cardinality ngoài ý muốn |
| Monitor | Im lặng vì thiếu field hoặc cảnh báo sai do giá trị 0 giả |
| Index routing | Record sang index khác hoặc bị loại theo điều kiện |
| Correlation APM | ID hoặc service/env không còn đúng |
| Archive hoặc luồng khác | Lưu dữ liệu đã biến đổi khác kỳ vọng |

Không mặc định việc tạo facet hoặc measure sẽ sửa dữ liệu sai kiểu trong mọi record. Kiểm tra hợp đồng ở nguồn cùng pipeline và những dữ liệu mới sau sửa.

## 14. Đối soát record phải theo sự kiện logic

Mười dòng vật lý không nhất thiết là mười record logic nếu có multiline. Một sự kiện có thể được cố ý loại theo chính sách. Sampling hoặc exclusion cũng có thể làm tập tìm kiếm chỉ là một phần đường ingest.

Trước khi đếm trước/sau, ghi:

```text
Đơn vị đếm là dòng hay sự kiện?
Có phép ghép, lọc hoặc chọn mẫu nào không?
Mỗi fixture dự kiến trở thành bao nhiêu record?
Tập quan sát sau là ingest, index hay một đường khác?
```

Nếu cần đối soát chính xác trong lab, dùng một nhánh thử có hành vi đủ xác định và số lượng nhỏ theo phạm vi được phép. Không tắt mọi chính sách production chỉ để làm phép đếm dễ hơn.

Dấu mốc thử nên được giữ ở nơi phù hợp trong logs. Không tạo một tag metric mới cho từng fixture để làm đối soát.

## 15. Theo dõi chất lượng sau thay đổi

Những dấu hiệu cần quan sát trong cửa sổ đại diện:

- Field quan trọng còn trên đúng tập record.
- Tỷ lệ thiếu, lỗi kiểu hoặc fallback không tăng ngoài dự kiến.
- Số source và lưu lượng còn có độ bao phủ phù hợp.
- Giá trị duration, status và service có miền hợp lệ.
- Query cùng monitor còn trả đúng câu hỏi.
- Khối lượng hoặc metric dẫn xuất không tăng bất thường.

Một số trung bình tốt hơn có thể do record lỗi parse bị bỏ khỏi phép tổng hợp. Một số lỗi giảm có thể do severity không được remap, không phải ứng dụng đã ít lỗi hơn.

Đọc các chỉ số chất lượng cùng số lượng nguồn và record, tránh tối ưu hình thức của dashboard mà làm mất bằng chứng.

## 16. Quản lý thay đổi và dữ liệu lịch sử

Trước triển khai, lưu cấu hình có thể khôi phục theo quy trình và giữ bộ fixture được phép. Xác định điều kiện trả cấu hình nếu field quan trọng bị mất.

Ghi mốc, phạm vi nguồn và phiên bản format đã áp dụng. Nếu rollout từng phần, dữ liệu mới có thể cùng lúc gồm nhiều schema.

Dữ liệu đã được xử lý không tự có lại field từng bị bỏ chỉ vì pipeline được sửa. Một số cơ chế đọc lại hoặc xử lý lại có thể có điều kiện riêng, nhưng không được mặc định khi chưa có nguồn dữ liệu cùng chức năng phù hợp.

Nếu cần so lịch sử, giải thích giai đoạn khác hợp đồng hoặc tách phạm vi. Đừng ghép mọi record thành một đường liên tục rồi coi chúng hoàn toàn tương đương.

## 17. Mẫu biên bản kiểm chứng

```text
Nguồn / pipeline / phiên bản cấu hình:
Phạm vi service và môi trường:
Fixture hoặc dấu mốc dữ liệu mới:
Khoảng thời gian và múi giờ:

Field phải giữ:
Field được biến đổi và công thức:
Field tùy chọn:
Field phải loại hoặc che:
Metadata phát sinh được kiểm tra theo điều kiện:

Kết quả parsing:
Kết quả kiểu và đơn vị:
Kết quả timestamp chuẩn:
Kết quả ID và correlation nếu thuộc phạm vi:
Kết quả object / stack trace:
Kết quả dữ liệu nhạy cảm thử:

Query và downstream đã kiểm tra:
Ranh giới quan sát trực tiếp:
Điều chưa được xác nhận:
Mốc triển khai / điều kiện trả cấu hình:
```

Chỉ ghi dữ liệu giả hoặc đã được phép. Dùng tham chiếu thay cho secret và không đưa payload nhạy cảm vào báo cáo.

## 18. Bài tập thực hành tư duy

Một output sau xử lý có những điểm sau:

```text
Timestamp đổi từ +07:00 sang UTC cùng thời điểm.
request_id đổi từ "000123" thành 123.
duration_ms mang giá trị 1.25 dù nguồn là giây.
http.status_code đã là số 504 nhưng http.method bị mất.
error.stack còn exception đầu nhưng thiếu Caused by.
authorization đã che, raw message vẫn chứa token thử.
```

Hãy phân loại từng thay đổi là đúng, sai hoặc cần thêm bằng chứng theo hợp đồng. Sau đó nêu:

1. Processor hoặc ranh giới nào cần kiểm tra tiếp?
2. Những fixture nào phải bổ sung?
3. Query hoặc monitor nào có thể trả kết quả sai?
4. Bằng chứng nào xác nhận sửa đúng ở dữ liệu mới?
5. Điều gì không thể khẳng định về dữ liệu lịch sử chỉ từ kết quả mới?

Bài làm đạt yêu cầu khi đánh giá theo ngữ nghĩa, không chỉ sự tồn tại của record hoặc kiểu hiển thị.

## 19. Tự kiểm tra

1. Vì sao cần chia field thành phải giữ, được biến đổi và phải loại?
2. So JSON theo byte có thể báo khác biệt không có ý nghĩa ở đâu?
3. Những khác biệt về thứ tự hoặc timestamp nào không nên bỏ qua?
4. Vì sao ID dài hoặc có số 0 đầu cần được kiểm tra toàn bộ biểu diễn?
5. Kiểm tra field vừa sửa có đủ để bảo vệ object lồng nhau không?
6. Bằng chứng nào xác nhận stack trace không bị cắt ngoài dự kiến?
7. Vì sao một field đã che chưa chứng minh toàn record không còn giá trị đó?
8. Preview đúng chưa bảo đảm những downstream nào?
9. Dữ liệu mới đúng có tự phục hồi field đã mất trong lịch sử không?

Hãy trả lời bằng giá trị trước, giá trị sau và hợp đồng đã chọn. Kiểm chứng có giá trị khi nó chứng minh dữ liệu vẫn trả lời được những câu hỏi điều tra quan trọng sau mọi phép biến đổi được áp dụng.
