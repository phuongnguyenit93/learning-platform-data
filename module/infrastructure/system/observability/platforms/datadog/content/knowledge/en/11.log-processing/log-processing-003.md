# Tự động phân tích JSON và dùng Grok cho log văn bản

Một message dễ đọc với con người chưa chắc đã có các thuộc tính để lọc, thống kê và cảnh báo. Datadog có thể tự phân tích JSON hợp lệ; với log văn bản, Grok giúp trích xuất những phần có cấu trúc thành thuộc tính. Lựa chọn đúng tránh phải duy trì một parser phức tạp cho dữ liệu vốn đã có schema.

Bài này hướng dẫn nhận biết trường hợp tự động parse JSON, viết một Grok rule rõ ràng cho text log và nối kết quả trích xuất với timestamp, status và truy vấn. Ví dụ dùng dịch vụ checkout trong lab; các mốc thời gian cố định chỉ để thử parser, cần thay bằng thời gian hiện tại khi phát log thật.

## 1. Chọn cách xử lý theo đầu vào thực tế

| Đầu vào Agent hoặc intake nhận | Cách bắt đầu | Điều cần xác minh |
|---|---|---|
| Một JSON object hợp lệ cho một event | Dùng khả năng parse JSON tự động | Thuộc tính, kiểu dữ liệu và trường chính thức |
| Text có các phần theo format ổn định | Grok Parser | Rule khớp toàn bản ghi và trích đúng field |
| Text có prefix rồi mới đến JSON | Parse prefix và dùng json filter cho phần JSON | JSON nằm trong thuộc tính nào |
| JSON có một field chứa JSON dạng chuỗi | Parse lớp ngoài, xử lý riêng field chuỗi nếu cần | Đúng source attribute, không parse nhầm toàn message |
| Stack trace nhiều dòng | Xử lý ranh giới event trước | Parser có nhận toàn stack trace trong một event không |
| Log theo integration có sẵn | Kiểm tra pipeline tích hợp trước | Source và format có khớp integration không |

Datadog tự phân tích JSON-formatted logs. Grok phù hợp để trích thông tin từ các format khác hoặc một thuộc tính text cụ thể. [Parsing](https://docs.datadoghq.com/logs/log_configuration/parsing/).

Đừng quyết định dựa trên file có đuôi .json hay .log. Điều quan trọng là nội dung bản ghi mà Datadog thực sự nhận được sau framing, giải mã và các lớp bao ngoài.

## 2. JSON hợp lệ giữ được schema và kiểu dữ liệu

Một JSON event cho checkout:

```json
{
  "timestamp": "2026-11-29T10:15:30.250+07:00",
  "message": "Checkout request accepted",
  "status": "info",
  "operation": "submit",
  "http": {
    "method": "POST",
    "status_code": 202,
    "route": "/checkout"
  },
  "duration_ms": 12.5,
  "retryable": false,
  "lab_run": "parse-json-01",
  "record_id": "event-001"
}
```

Bản trình bày trên được xuống dòng cho dễ đọc. Với nguồn JSON một dòng, ứng dụng cần serialize mỗi event trên một dòng và kết thúc bằng newline.

Một số kiểu dữ liệu có ý nghĩa:

| Thuộc tính | Kiểu mong muốn | Lợi ích |
|---|---|---|
| http.status_code | Số nguyên | Lọc theo khoảng mã HTTP |
| duration_ms | Số | So sánh, thống kê và đo latency |
| retryable | Boolean | Phân biệt true/false theo schema |
| operation | Chuỗi có tập giá trị kiểm soát | Nhóm theo thao tác |
| record_id | Chuỗi | Đối chiếu một sự kiện cụ thể |

`"duration_ms":"12.5"` là chuỗi, còn `"duration_ms":12.5` là số. Việc chúng hiển thị giống nhau trong một bảng không có nghĩa mọi phép phân tích số sẽ xử lý giống nhau.

JSON tự parse cũng không sửa đơn vị. Nếu đổi tên duration_ms thành duration mà không đổi giá trị hoặc định nghĩa đơn vị, bạn có thể làm dữ liệu được diễn giải sai ở phần thống kê phía sau.

## 3. Kiểm tra JSON đã được parse hay mới chỉ xuất hiện trong message

Sau khi thu thập một lô mới, mở chi tiết một log. Tìm các field cụ thể, không chỉ nhìn chuỗi JSON trong message.

Ví dụ truy vấn:

```text
service:checkout-api env:lab @lab_run:parse-json-01
```

Thử thêm điều kiện trên thuộc tính:

```text
service:checkout-api @lab_run:parse-json-01 @http.status_code:202
```

Và một điều kiện số:

```text
service:checkout-api @lab_run:parse-json-01 @duration_ms:>10
```

Nếu các field không có, kiểm tra:

1. Event có phải JSON hợp lệ từ đầu đến cuối không?
2. Có prefix hoặc suffix ngoài JSON không?
3. Có bị cắt vì kích thước, encoding hoặc multiline không?
4. JSON đã được bọc vào một chuỗi của một lớp bên ngoài chưa?
5. Bạn đang nhìn log mới sau thay đổi hay log cũ?
6. Pipeline nào đã thay đổi hoặc remap các field?

Không cần tạo facet cho mọi field chỉ để tìm kiếm cơ bản. Cú pháp tìm thuộc tính dùng tiền tố @, còn reserved attributes như service và status có cú pháp riêng. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

## 4. Những nội dung trông giống JSON nhưng không cùng tình huống

### JSON đúng ở cấp bản ghi

```json
{"message":"Accepted","operation":"submit","duration_ms":12.5}
```

Đây là trường hợp đơn giản để sử dụng tự động parse.

### Text prefix trước JSON

```text
INFO {"operation":"submit","duration_ms":12.5}
```

Toàn chuỗi không còn là một JSON object thuần. Nếu có thể sửa formatter, phát severity thành field JSON sẽ đơn giản hơn. Nếu chưa thể sửa nguồn, Grok có thể tách prefix và parse phần JSON.

Một rule minh họa:

```text
prefixed_json %{word:severity} %{data:payload:json}
```

Ý định đầu ra là severity bằng INFO cùng đối tượng payload chứa operation và duration_ms. Các đường dẫn khi truy vấn sẽ theo cấu trúc đó, chẳng hạn `@payload.duration_ms`.

### JSON chứa JSON dưới dạng chuỗi

```json
{
  "message": "Gateway forwarded an event",
  "payload_text": "{\"operation\":\"submit\",\"duration_ms\":12.5}"
}
```

Lớp ngoài có thể được parse, nhưng payload_text vẫn là chuỗi. Nếu cần các field phía trong, đặt Grok Parser đọc từ payload_text rồi dùng json filter:

```text
embedded_json %{data:payload:json}
```

Không áp dụng rule này lên message vì message lúc này là “Gateway forwarded an event”, không phải payload_text.

Grok Parser cho phép chọn source attribute thay cho mặc định message. Việc parse đúng lớp bắt đầu từ chọn đúng đầu vào. [Grok Parser](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/).

## 5. Grok dùng matcher, tên field và filter

Bộ khung một token:

```text
%{MATCHER:EXTRACT:FILTER}
```

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| MATCHER | Nhận biết một phần của chuỗi | word, integer, number, date |
| EXTRACT | Tên thuộc tính đầu ra | operation, http.status_code |
| FILTER | Chuyển đổi phần đã nhận khi cần | json, scale hoặc filter phù hợp |

Một số matcher hữu ích:

| Matcher | Dùng cho | Hạn chế cần nhớ |
|---|---|---|
| word | Token dạng từ đơn giản | Không phù hợp mọi ID có dấu gạch ngang hoặc ký tự đặc biệt |
| notSpace | Token không có khoảng trắng | Không bắt trọn một câu có dấu cách |
| integer | Số nguyên | Không phù hợp số thập phân |
| number | Số | Cần thống nhất ý nghĩa và đơn vị |
| date | Ngày giờ theo pattern | Cần timezone nếu nguồn không nêu rõ |
| data | Phần text còn lại | Dùng có chủ đích, tránh làm mất ranh giới field |

Tên dạng `http.status_code` tạo cấu trúc thuộc tính để truy vấn theo đường dẫn đó. Không tự tạo hai field có cùng ý nghĩa nhưng tên khác nhau cho từng format nếu muốn phân tích chung.

Grok không phải một phương ngữ chung hoàn toàn giữa mọi công cụ. Dùng matcher và filter được Datadog hỗ trợ tại đúng ngữ cảnh xử lý; một rule từ hệ thống khác cần được kiểm tra lại.

## 6. Xây dựng rule cho text log theo từng phần

Giả sử ứng dụng tạo text theo một format ổn định:

```text
2026-11-29 10:15:30.250 INFO op=submit http=202 duration_ms=12.5 Checkout accepted
```

Hợp đồng của format:

- Ngày giờ ở đầu, có mili giây.
- Timezone của nguồn là Asia/Ho_Chi_Minh.
- Sau severity là các trường op, http và duration_ms theo thứ tự.
- Phần cuối là message tự do.

Rule:

```text
checkout_v1 %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} op=%{word:operation} http=%{integer:http.status_code} duration_ms=%{number:duration_ms} %{data:details}
```

Các field mong muốn:

| Field | Giá trị hoặc ý nghĩa |
|---|---|
| event_time | Epoch mili giây tương ứng ngày giờ nguồn |
| severity | INFO |
| operation | submit |
| http.status_code | 202, kiểu số |
| duration_ms | 12.5, kiểu số |
| details | Checkout accepted |

Giữ details riêng giúp quan sát kết quả parse mà không vô tình thay official message ngay từ đầu. Khi muốn rút gọn message chính thức, dùng một bước remap phù hợp sau đó.

Cách phát triển rule hợp lý là kiểm tra phần đầu trước, thêm từng token theo schema và đối chiếu field đầu ra. Nếu rule không khớp, xác định token đầu tiên khác format thay vì thay toàn bộ bằng data để làm xuất hiện chữ Match.

## 7. Rule phải khớp toàn bản ghi và có thứ tự rõ ràng

Grok parsing rules áp dụng từ đầu đến cuối bản ghi. Trong một Grok Parser có nhiều rule, rule khớp đầu tiên được dùng. Vì vậy, đặt rule cụ thể trước rule rộng.

Ví dụ một bộ rule có thể có:

```text
checkout_with_request ...
checkout_without_request ...
```

Nếu một rule data tổng quát đứng đầu và khớp mọi message, các rule cụ thể phía sau có thể không bao giờ được dùng.

Tên rule cần duy nhất và tuân theo ký tự được hỗ trợ. Helper rules giúp tái sử dụng phần format chung, nhưng không nên tách nhỏ đến mức người vận hành không còn thấy cấu trúc log.

Một sự thay đổi nhỏ của nguồn có thể làm rule cũ không khớp:

| Thay đổi | Tác động có thể xảy ra |
|---|---|
| Bỏ phần mili giây | Date pattern không còn phù hợp |
| Thêm dấu gạch ngang trong operation | word không nhận trọn giá trị |
| Chèn request_id vào giữa | Các literal sau đó lệch vị trí |
| duration_ms đổi thành chuỗi “unknown” | number không khớp |
| Log gồm stack trace xuống dòng | Cần framing đúng và phần cuối phù hợp |

Hãy xem việc format thay đổi như thay schema. Không chỉ kiểm tra một log info ngắn rồi kết luận parser bao phủ log lỗi và các biến thể.

## 8. Thuộc tính tùy chọn cần chứa cả dấu phân cách liên quan

Giả sử request_id có thể có hoặc không:

```text
2026-11-29 10:15:30.250 INFO request_id=req-001 op=submit http=202 duration_ms=12.5 Checkout accepted
2026-11-29 10:15:30.250 INFO op=submit http=202 duration_ms=12.5 Checkout accepted
```

Một rule minh họa:

```text
checkout_optional %{date("yyyy-MM-dd HH:mm:ss.SSS","Asia/Ho_Chi_Minh"):event_time} %{word:severity} (request_id=%{notSpace:request_id} )?op=%{word:operation} http=%{integer:http.status_code} duration_ms=%{number:duration_ms} %{data:details}
```

Nhóm tùy chọn bao gồm cả khoảng trắng sau request_id. Nếu phần giá trị là tùy chọn nhưng khoảng trắng vẫn bắt buộc ở sai vị trí, một biến thể có thể không khớp.

Không biến tất cả field thành tùy chọn để tránh No Match. Khi các field cốt lõi như mã HTTP hoặc thời gian xử lý biến mất, parser vẫn khớp quá rộng có thể che lỗi schema và tạo dữ liệu thiếu cho monitor.

Nếu hai format khác nhau đáng kể, hai rule rõ ràng hoặc hai pipeline có phạm vi riêng thường dễ quản lý hơn một biểu thức có nhiều nhánh khó đọc.

## 9. Parse được field chưa phải đã chuẩn hóa official attributes

Sau Grok, severity và event_time vẫn là các thuộc tính đã trích xuất. Muốn sử dụng chúng làm official status và official date, cần bước phù hợp.

Trình tự mẫu:

```text
Grok Parser
  → Log Date Remapper lấy event_time
  → Log Status Remapper lấy severity
  → các bước chuẩn hóa khác nếu cần
```

Date Remapper chọn field thời gian làm timestamp chính thức. Chỉ dùng date matcher để tạo event_time chưa tự thay official timestamp. [Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/).

Status Remapper dùng severity để gán mức chính thức, ví dụ INFO thành info và ERROR thành error theo mapping. Số HTTP 500 không phải severity Syslog để đưa trực tiếp vào cùng trường. [Log Status Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_status_remapper/).

Nếu sau parse thấy `@severity:ERROR` nhưng `status:error` không chọn được log, kiểm tra bước remap và các processor trước đó. Đây là khác biệt giữa dữ liệu được trích xuất và danh tính chính thức của sự kiện.

Giữ source, service và env của log nhất quán ở cấu hình thu thập. Parser không cần chịu trách nhiệm sửa mọi ngữ cảnh nếu nguồn đã cung cấp đúng.

## 10. Pipeline phải chọn được log trước khi parser chạy

Ví dụ một nguồn log có:

```text
service:checkout-api
source:checkout-text
env:lab
```

Pipeline lab có thể lọc:

```text
service:checkout-api source:checkout-text env:lab
```

Đây là những thông tin đã có trước parser trong mô hình ví dụ.

Nếu filter pipeline yêu cầu `@operation:submit` nhưng operation chỉ được chính Grok Parser trong pipeline đó tạo ra, log chưa có field để khớp filter lúc đi vào. Chọn filter bằng dữ liệu đã sẵn có hoặc thiết kế các bước xử lý có thứ tự rõ ràng.

Pipelines và processors chạy theo chuỗi với phạm vi lọc tương ứng. Preprocessing JSON diễn ra trước các pipeline tùy chỉnh, nên một số reserved attributes có thể đã được gán trước lúc Grok chạy. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Với log JSON đã có schema phù hợp, chỉ thêm các bước chuẩn hóa cần thiết. Một Grok rule parse lại toàn bộ JSON ở cấp gốc thường thêm công việc bảo trì mà chưa tạo giá trị.

## 11. Kiểm tra kiểu dữ liệu, đơn vị và cấu trúc lồng nhau

Một parser tạo đúng tên field nhưng sai kiểu vẫn có thể gây lỗi phân tích.

| Kết quả | Vấn đề cần xem |
|---|---|
| http.status_code là “202” dạng text | Kiểu trích xuất hoặc schema nguồn không thống nhất |
| duration_ms là 12.5 nhưng measure được hiểu là giây | Sai đơn vị |
| payload.duration_ms thay vì duration_ms | Field nằm dưới đối tượng payload sau json filter |
| operation có cả submit và submit-order bị cắt | Matcher quá hẹp |
| Field vắng ở mẫu lỗi | Rule không bao phủ biến thể hoặc giá trị không có |

Không tự đổi duration thành một tên chuẩn mà bỏ qua chuyển đổi đơn vị. Một phép scale có thể phù hợp khi hợp đồng yêu cầu, nhưng phải ghi rõ đầu vào, hệ số và đơn vị đầu ra.

Hãy dùng cùng schema cho JSON mới và text cũ nếu chúng đo cùng đại lượng. Ví dụ cả hai cùng tạo http.status_code dạng số và duration_ms dạng số giúp truy vấn chung dễ hơn.

Null, field không tồn tại và chuỗi rỗng có thể hiển thị hoặc được xử lý khác nhau. Thử riêng những trường hợp đó nếu nguồn cho phép, không suy ra từ một mẫu đầy đủ.

## 12. Preview phải kiểm tra cả Match lẫn giá trị trích xuất

Một bộ mẫu nhỏ nhưng đa dạng nên gồm:

| Mẫu | Điều kiểm tra |
|---|---|
| Info bình thường | Đường đi phổ biến |
| Error và details dài | Severity, phần text cuối |
| Không có request_id | Nhóm tùy chọn |
| Có ID chứa dấu gạch ngang | Matcher đúng tập ký tự |
| Duration thập phân và bằng 0 | Kiểu số |
| Trường bắt buộc sai định dạng | Không khớp rõ hoặc có cách xử lý được thiết kế |
| Multiline đã ghép đúng | Ranh giới event |
| Dòng từ dịch vụ khác | Không bị rule rộng nhận nhầm |

Grok preview có thể phân biệt Match, Match nhưng không trích được field và No Match. Match chưa đủ; hãy đối chiếu tên, kiểu và giá trị từng field. [Grok Parser Setup](https://docs.datadoghq.com/logs/log_configuration/processors/grok_parser/#setup).

Nếu dùng chức năng tự tạo rule từ mẫu, vẫn kiểm tra các biến thể còn lại. Một rule được tạo từ vài log phổ biến có thể không bao phủ định dạng hiếm nhưng quan trọng khi sự cố xảy ra.

Đây là kiểm chứng chức năng parser trong môi trường thực hành. Khi đưa vào triển khai, cần quản lý thay đổi cùng đội sở hữu nguồn log và các tài sản dùng field đầu ra.

## 13. Xác minh bằng log mới và truy vấn thuộc tính

Sau khi cấu hình parser lab, phát event mới có định danh riêng. Với text log, có thể dùng tag lab_run theo nguồn lab hoặc thêm field có format đã được rule hỗ trợ; không chèn một trường ngẫu nhiên vào giữa message rồi quên cập nhật parser.

Ví dụ tìm các log đã có operation:

```text
service:checkout-api env:lab @operation:submit
```

Tìm lỗi HTTP:

```text
service:checkout-api env:lab @http.status_code:[500 TO 599]
```

Tìm thao tác chậm theo đơn vị ms đã thống nhất:

```text
service:checkout-api env:lab @duration_ms:>100
```

Sau remap, so sánh:

```text
service:checkout-api env:lab status:error
```

với:

```text
service:checkout-api env:lab @severity:ERROR
```

Hai truy vấn có thể khác scope nếu còn log không qua cùng parser hoặc remapper. Mở một log cụ thể để giải thích chênh lệch.

Facet và measure giúp tổ chức phân tích, group và tính toán theo cách phù hợp, nhưng tạo facet không làm parser tự trích thêm dữ liệu từ message. Trước hết cần có thuộc tính đúng. [Log Facets](https://docs.datadoghq.com/logs/explorer/facets/).

## 14. Ingest-time parsing khác query-time extraction

Pipeline parsing tạo cấu trúc cho log mới khi ingest. Thay rule không tự viết lại toàn bộ log đã được xử lý trong quá khứ.

Khi cần điều tra tạm trên dữ liệu đã index, Calculated Fields có thể hỗ trợ extraction ở query time. Các field đó có phạm vi và cách tham chiếu khác; tài liệu hiện hành dùng tiền tố # cho calculated fields. Chúng không đồng nghĩa với việc đã sửa pipeline dùng chung của đội. [Calculated Fields](https://docs.datadoghq.com/logs/explorer/calculated_fields/).

Tập matcher và filter của Grok tại query time có giới hạn so với ingest-time parser. Một rule dùng date hoặc json filter trong pipeline không nên được giả định là dán nguyên sang query-time extraction sẽ hoạt động.

Chọn theo mục tiêu:

| Mục tiêu | Cách phù hợp |
|---|---|
| Chuẩn hóa lâu dài cho log mới | Pipeline ở ingest |
| Điều tra nhanh log cũ | Query-time extraction theo khả năng hỗ trợ |
| Sửa schema của mọi đích nhận log | Cải tiến formatter ở ứng dụng |
| Xử lý format của integration có sẵn | Đánh giá pipeline tích hợp trước |

Khi một extraction tạm thời trở thành nhu cầu thường xuyên, chuyển thiết kế sang một schema và pipeline được quản lý, có người chịu trách nhiệm.

## 15. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Kiểm tra |
|---|---|
| JSON chỉ nằm nguyên trong message | Format cấp gốc, prefix, JSON dạng chuỗi và framing |
| Grok No Match | Token đầu tiên khác, khoảng trắng, ngày giờ, dấu phân cách |
| Match nhưng field quan trọng không có | Rule quá rộng, extract thiếu hoặc nhóm tùy chọn che lỗi |
| Field có nhưng tìm sai đường dẫn | Cấu trúc lồng payload hoặc tên thuộc tính khác |
| Severity đúng nhưng status sai | Status Remapper và thứ tự processor |
| Ngày parse đúng nhưng timeline sai | Date Remapper, timezone và field thời gian được chọn |
| Số không dùng được để thống kê | Kiểu dữ liệu và cấu hình measure |
| Chỉ một biến thể được parse | Thứ tự rule và bộ mẫu chưa đại diện |
| Rule khớp cả dịch vụ khác | Filter pipeline hoặc pattern quá rộng |
| Sửa rule nhưng log cũ không đổi | Đang nhìn dữ liệu đã ingest trước thay đổi |
| Stack trace bị chia hoặc ghép sai | Collector framing trước khi sửa Grok |
| JSON mất dấu đóng hoặc mất đuôi | Truncation/kích thước trước parser |

Đừng tăng độ rộng của data hoặc regex ở mọi vị trí để hết No Match. Một parser đoán nhầm thành công có thể làm dashboard và monitor dùng dữ liệu sai mà không ai thấy lỗi.

Khi nguồn đổi format, giữ một mẫu trước và sau, xác định schema mới rồi điều chỉnh có phạm vi. Nếu có thể phát JSON đúng từ ứng dụng, so sánh chi phí duy trì formatter với bộ rule text ngày càng lớn.

## 16. Bài thực hành

Trong lab, chuẩn bị ba nguồn hoặc ba bộ mẫu riêng: JSON thuần, text theo format checkout_v1 và text prefix kèm JSON.

1. Xác nhận JSON thuần tạo operation, http.status_code và duration_ms mà không cần Grok riêng.
2. Dùng rule checkout_v1 để trích các field tương đương từ text.
3. Thử hai mẫu có/không request_id bằng rule tùy chọn.
4. Dùng json filter cho phần JSON sau prefix, xác nhận field nằm dưới payload.
5. Remap event_time và severity trong phạm vi lab.
6. Phát event mới với timestamp hiện tại và ID riêng.
7. Tìm bằng các thuộc tính đã trích, kiểm tra kiểu số và đơn vị.
8. Thử một dòng sai schema để biết parser thất bại ở đâu.
9. Ghi rõ phần nào là parse, phần nào là remap và phần nào là tìm kiếm.

Kết quả cần có mẫu đầu vào, rule hoặc lý do không cần rule, source attribute, field mong muốn, kiểu dữ liệu và bằng chứng từ log mới. Không xem số rule nhiều là thước đo độ hoàn thiện; schema rõ và phạm vi đúng mới làm dữ liệu dễ vận hành.

Câu hỏi tự kiểm tra:

- Vì sao JSON thuần thường không cần Grok parse lại?
- Text prefix trước JSON thay đổi đầu vào như thế nào?
- JSON nằm trong một string có tự thành thuộc tính lồng ngay không?
- Matcher, extract và filter khác nhau ở đâu?
- Vì sao word không phù hợp mọi ID có dấu gạch ngang?
- Vì sao cần khớp toàn bản ghi và đặt rule cụ thể trước rule rộng?
- Parse event_time đã đổi official timestamp chưa?
- Tại sao pipeline không nên lọc theo field chỉ được parser bên trong nó tạo ra?
- Tạo facet có làm một field xuất hiện từ raw message không?
- Query-time extraction khác pipeline parsing ở những điểm nào?

Một parser hữu ích tạo ra schema rõ ràng từ những đầu vào đã xác định, giữ đúng kiểu và đơn vị, rồi được kiểm chứng trên dữ liệu mới trước khi các truy vấn phụ thuộc vào nó.