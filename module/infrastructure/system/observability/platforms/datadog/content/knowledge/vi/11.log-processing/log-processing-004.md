# Viết, thử và bảo trì quy tắc Grok với mẫu dữ liệu

Một log text có thể chứa timestamp, mức log, service, route, trạng thái HTTP và thời lượng trong cùng một dòng. Nếu chỉ tìm chuỗi trong message, bạn khó tổng hợp thời lượng hoặc lọc đúng mã lỗi. Grok giúp trích những phần có cấu trúc thành thuộc tính, nhưng một rule khớp được một mẫu chưa đủ để dùng lâu dài.

Quy tắc cần có hợp đồng format rõ, tập mẫu đại diện, kết quả mong đợi và cách phát hiện những record không còn khớp. Khi ứng dụng đổi logger hoặc thêm trường, parser cũng là một phụ thuộc cần được quản lý.

Bài học dùng cú pháp Grok của Datadog Logs. Matchers, filters và khả năng regex có thể khác các hệ Grok khác; không sao chép nguyên rule của một công cụ rồi mặc định mọi tên pattern cùng hành vi đều tương thích.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn Grok cho nguồn text có cấu trúc và nhận biết khi nên dùng dữ liệu JSON.
- Đọc matcher, tên thuộc tính và filter trong một phép trích.
- Viết rule cụ thể theo format nguồn.
- Dùng thứ tự rule cùng fallback có chủ đích.
- Thử đúng kiểu dữ liệu, timestamp, ranh giới và mẫu không hợp lệ.
- Phân biệt preview parser với đường xử lý thực tế.
- Bảo trì khi format có nhiều phiên bản hoặc tỷ lệ không parse tăng.

Bạn nên hiểu pipeline chọn logs theo phạm vi và processor xử lý từng record. Không cần gửi log production để làm bài.

## 2. Khi nào Grok phù hợp?

Grok hữu ích với text có dấu hiệu cấu trúc ổn định, chẳng hạn timestamp đầu dòng, các phần phân cách rõ và key-value theo quy ước.

Ví dụ nguồn lab:

```text
2026-11-29T09:00:00.123+0000 INFO service=checkout-api route=/orders/{order_id} status=200 duration_ms=125.5 request_id=lab-r001 message="checkout completed"
```

Nguồn này có format có thể mô tả. Ngược lại, một thông điệp tự do thay đổi tùy nhánh mã sẽ khó có parser ổn định nếu producer không có hợp đồng.

### JSON đã có cấu trúc

Nếu ứng dụng có thể xuất JSON một dòng với kiểu trường đúng, hãy kiểm tra khả năng xử lý JSON và chuẩn hóa thuộc tính trước khi dùng regex để bóc JSON như text.

JSON có escaping, mảng và cấu trúc lồng nhau. Một Grok rule dựa vào dấu phẩy hoặc dấu nháy đơn giản không thay thế bộ đọc JSON đúng nghĩa.

Grok là công cụ xử lý nguồn text phù hợp, không phải yêu cầu phải chuyển mọi nguồn về cùng một regex.

## 3. Viết hợp đồng format trước rule

Với mẫu lab, định nghĩa:

```text
Timestamp:
yyyy-MM-dd'T'HH:mm:ss.SSSZ, offset dạng +0000 trong mẫu.

Mức log:
Một token theo quy ước nguồn.

Các trường cố định theo thứ tự:
service, route, status, duration_ms, request_id.

Thông điệp:
Nằm sau message= và trong dấu nháy theo hợp đồng nguồn.
```

Những câu hỏi cần trả lời:

- Trường nào bắt buộc, trường nào thực sự tùy chọn?
- Khoảng trắng có thay đổi không?
- Message có chứa dấu nháy hoặc newline không?
- Timestamp có nhiều múi giờ hoặc độ chính xác khác nhau không?
- Thời lượng luôn là số và dùng đơn vị nào?
- Producer có thay thứ tự key không?

Nếu câu trả lời là “có thể bất kỳ”, cần thu hẹp hoặc chuẩn hóa nguồn. Đừng giấu mọi bất định trong một matcher rộng rồi gọi đó là hợp đồng.

## 4. Thành phần của một phép trích Grok

Hình dạng thường gặp trong Datadog:

```text
%{MATCHER:attribute_name:FILTER}
```

Không phải mọi phần đều bắt buộc trong mọi cách sử dụng. Matcher nhận diện nội dung, tên thuộc tính quyết định nơi trích, filter nếu có thực hiện xử lý được hỗ trợ.

Một số ví dụ:

```text
%{word:log_level}
%{notSpace:service_name}
%{integer:http.status_code}
%{number:duration_ms}
%{data:event_message}
```

| Matcher | Vai trò trong ví dụ | Điều cần cân nhắc |
| --- | --- | --- |
| `word` | Một token từ | Không nên dùng cho mọi giá trị có dấu gạch, slash hoặc ký tự đặc biệt |
| `notSpace` | Phần không có khoảng trắng | Phải có dấu phân cách và hợp đồng giá trị phù hợp |
| `integer` | Số nguyên | Kiểm tra kiểu số trong output |
| `number` | Giá trị số theo khả năng matcher | Kiểm tra thập phân, dấu và đơn vị nguồn |
| `data` | Phần nội dung rộng | Chỉ dùng ở vị trí mà phạm vi đã được kiểm soát |

Tên `http.status_code` biểu diễn thuộc tính có cấu trúc theo quy ước trường. Đừng chỉ nhìn số trong preview; xác nhận nó là số để phép range hoặc tổng hợp hoạt động như mong muốn.

### Matcher không tự xác thực mọi ngữ nghĩa

`word` có thể nhận một token không nằm trong tập mức log hợp lệ. Nếu cần ràng buộc tập giá trị, dùng cách nhận diện phù hợp, ví dụ matcher regex được hỗ trợ:

```text
%{regex("TRACE|DEBUG|INFO|WARN|ERROR|FATAL"):log_level}
```

Một chuỗi khớp về cú pháp chưa chắc có ý nghĩa nghiệp vụ đúng. Cần kiểm tra domain giá trị theo hợp đồng.

## 5. Một rule cụ thể cho nguồn lab

Trong Grok parser, khai báo rule có tên và pattern:

```text
checkout_v1 %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} request_id=%{notSpace:request_id} message="%{data:event_message}"
```

Rule này được viết cho format đã mô tả, gồm timestamp có ba số mili giây và offset theo mẫu. Không dùng nó cho timestamp khác mà chưa thử.

### Kết quả mong đợi

| Thuộc tính | Giá trị hoặc ngữ nghĩa từ mẫu |
| --- | --- |
| `event_time` | Thời gian được date matcher trích theo format |
| `log_level` | `INFO` |
| `service_name` | `checkout-api` |
| `http.route` | `/orders/{order_id}` |
| `http.status_code` | Số nguyên 200 |
| `duration_ms` | Số 125,5 theo đơn vị ms của nguồn |
| `request_id` | `lab-r001` |
| `event_message` | `checkout completed` |

Kiểm tra cách biểu diễn trường thời gian trong preview và cấu hình date remapper phù hợp nếu muốn dùng nó làm timestamp chuẩn. Không suy ra tên thuộc tính `event_time` tự làm nền tảng tìm theo thời điểm đó.

Tương tự, `log_level` và `service_name` là các trường đã trích. Status remapper và service remapper có thể cần thiết theo pipeline để đưa chúng vào thuộc tính chuẩn.

### Giữ nguyên message làm bằng chứng

Ví dụ dùng `event_message` thay vì cố ghi đè ngay message gốc. Điều này giúp đối chiếu khi thử. Quyết định giữ, đổi hoặc loại dữ liệu nguồn cần theo nhu cầu và chính sách, không giữ mọi raw payload một cách mặc định.

## 6. Khớp toàn record và vị trí matcher rộng

Rule cần được thiết kế cho toàn record theo cách Grok parser đánh giá. Đừng kỳ vọng một đoạn khớp giữa dòng là đủ nếu phần còn lại không được mô tả.

Những lỗi hay gặp:

- Có prefix mới trước timestamp.
- Producer thêm trường sau dấu nháy kết thúc message.
- Message có escaping khác hợp đồng.
- Có dấu cách hoặc tab ở vị trí rule chỉ chấp nhận dạng khác.
- Stack trace nhiều dòng chưa được ghép thành một record.

`data` ở cuối sau một prefix cụ thể có thể hợp lý cho message tự do. Dùng nó ở mọi vị trí sẽ dễ lấy nhầm dữ liệu hoặc làm rule rộng hơn nhu cầu.

### Dấu nháy trong message cần hợp đồng thật

Rule mẫu không phải một bộ đọc mọi quy tắc escaping. Nếu message chứa JSON lồng nhau hoặc các chuỗi có dấu nháy theo nhiều cách, thử các trường hợp đó hoặc chuyển nguồn sang định dạng có cấu trúc phù hợp.

Không tuyên bố đã xử lý escaping chỉ vì một mẫu đơn giản có dấu nháy khớp.

## 7. Nhiều rule: từ cụ thể tới tổng quát

Trong Grok parser, thứ tự rule có ý nghĩa; không nên thiết kế với giả định mọi rule khớp đều được dùng để cộng dồn thuộc tính. Cần kiểm tra cơ chế chọn rule và đặt rule cụ thể trước fallback.

Giả sử có một format cũ không có request ID, nhưng đây là biến thể được chấp nhận. Có thể viết một rule riêng:

```text
checkout_without_request_id %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} message="%{data:event_message}"
```

Đặt sau rule đầy đủ nếu đó là thứ tự mong muốn. Mục tiêu là mỗi format được nhận diện có chủ đích, không để tùy chọn lỏng lẻo che việc producer làm mất một trường bắt buộc.

### Fallback cần được nhận diện riêng

Một rule cuối có thể giữ phần chưa parse:

```text
unparsed %{data:unparsed_message}
```

Fallback như vậy giúp giữ bằng chứng, nhưng không được tính là mọi thuộc tính nghiệp vụ đã parse thành công. Nếu nó luôn khớp, tỷ lệ “có rule khớp” có thể đạt cao trong khi phần lớn record chỉ rơi vào fallback.

Theo dõi trường như `unparsed_message` hoặc một phân loại tương ứng để biết chất lượng thực sự. Đừng để catch-all đầu danh sách chặn các rule cụ thể phía sau.

## 8. Tách phần dùng lại bằng helper rule

Khi nhiều format có cùng prefix, helper hoặc support rule trong phạm vi parser có thể giảm lặp.

Ví dụ phần hỗ trợ:

```text
checkout_prefix %{date("yyyy-MM-dd'T'HH:mm:ss.SSSZ"):event_time} %{word:log_level} service=%{notSpace:service_name}
```

Một rule sử dụng prefix:

```text
checkout_v1 %{checkout_prefix} route=%{notSpace:http.route} status=%{integer:http.status_code} duration_ms=%{number:duration_ms} request_id=%{notSpace:request_id} message="%{data:event_message}"
```

Cần đặt helper ở phần hỗ trợ tương ứng của Grok parser và kiểm tra cú pháp của nơi cấu hình. Nó không tự trở thành một định nghĩa dùng chung cho mọi processor trong organization.

Helper có ích khi phần chung thực sự cùng hợp đồng. Đừng gom những timestamp hoặc prefix khác nghĩa chỉ để có ít dòng rule hơn.

Khi sửa helper, chạy lại mọi mẫu của các rule phụ thuộc. Một thay đổi nhỏ có thể ảnh hưởng nhiều format cùng lúc.

## 9. Xây tập mẫu có kết quả mong đợi

Một tập fixture nên chứa cả trường hợp hợp lệ và không hợp lệ theo thiết kế.

| Mẫu | Mục tiêu kiểm tra | Kỳ vọng |
| --- | --- | --- |
| INFO thành công đủ trường | Đường thông thường | Parse đầy đủ và đúng kiểu |
| ERROR với thời lượng lớn | Severity và số | Trích đúng, không phụ thuộc message thành công |
| Service có dấu gạch ngang | Lựa chọn matcher | Không bị cắt như một token quá hẹp |
| Format cũ thiếu request ID | Nhánh tương thích nếu được chấp nhận | Đi vào rule riêng |
| `duration_ms=N/A` | Dữ liệu số lỗi | Không giả thành giá trị 0 |
| Timestamp khác offset hoặc dấu phân cách | Hợp đồng thời gian | Chỉ khớp khi đã hỗ trợ và thử rõ |
| Message có dấu nháy | Escaping | Kết quả phải đúng nội dung, không chỉ khớp |
| Trường mới xuất hiện cuối dòng | Thay đổi format | Không được âm thầm hiểu sai |
| Record nguồn khác | Phạm vi pipeline | Không bị thay đổi ngoài dự kiến |

Dùng dữ liệu giả hoặc đã loại thông tin nhạy cảm. Fixture thật chứa token hoặc dữ liệu cá nhân không nên được sao chép vào công cụ thử parser.

### Giá trị mong đợi phải cụ thể

Không chỉ ghi “PASS”. Ghi service, level, timestamp, status code, duration và phần message mong muốn cho từng mẫu.

Nếu request ID là tùy chọn trong một format, ghi rõ khi nào nó được thiếu. Nếu đơn vị thời lượng đổi, đó là thay đổi hợp đồng cần được xử lý, không chỉ thêm một regex nhận số.

## 10. Thử trên preview trước, rồi kiểm tra dữ liệu mới

### Bước 1: chọn source attribute

Grok parser phải đọc đúng thuộc tính chứa text. Thường là message, nhưng một pipeline trước có thể đã đặt nội dung vào trường khác.

### Bước 2: chạy từng mẫu và so output

Kiểm tra rule nào được chọn, tên trường, kiểu số, thời gian và nội dung cuối. Nếu chỉ nhìn highlight phần khớp, bạn có thể bỏ qua phần capture sai.

### Bước 3: kiểm tra mẫu không nên khớp

Một parser nhận mọi thứ bằng `data` không tự là parser tốt. Các mẫu không hợp lệ cần rơi vào đường đã thiết kế để được phát hiện.

### Bước 4: kiểm tra thứ tự processor

Sau parsing có thể cần date, status hoặc service remapper. Phạm vi pipeline phải dựa trên thông tin có sẵn, chẳng hạn source ổn định, không vô tình đòi một trường chỉ được parser trong chính luồng đó tạo ra.

### Bước 5: gửi một ít record lab mới

Dùng timestamp phù hợp cùng dấu mốc hữu hạn để tìm. Xác nhận đường collector, pipeline thực tế, routing index và query, không chỉ preview.

Preview không chứng minh source đã gửi cùng format, pipeline nhận đúng record hoặc index giữ record.

## 11. Kiểm tra kiểu số và đơn vị

Một trường `duration_ms="125.5"` dưới dạng chuỗi không giống thuộc tính số 125,5 khi dùng cho phép range hoặc tổng hợp.

Với field đã parse, kiểm tra:

- Kết quả là số hay chuỗi?
- Giá trị có đổi do dấu thập phân hoặc ký hiệu không?
- Đơn vị nguồn là ms hay giây?
- Có những giá trị đặc biệt như `N/A`, rỗng hoặc timeout không?
- Một giá trị âm có hợp lệ với đại lượng không?

Không tự đổi dữ liệu số lỗi thành zero. Làm vậy có thể khiến latency hoặc dung lượng trông tốt hơn thực tế.

Nếu cần đổi đơn vị bằng filter hoặc processor hỗ trợ, ghi rõ hệ số và thử cả những giá trị dễ kiểm tra. Đổi tên trường sang `_ms` không tự chuyển con số từ giây sang ms.

## 12. Timestamp, severity và service cần thử sau remapping

Grok có thể trích được một trường thời gian, nhưng record vẫn chưa chắc dùng nó làm timestamp chuẩn. Tương tự, thuộc tính `log_level` chưa tự là status chuẩn của mọi luồng.

Kiểm tra bằng các kết quả cuối:

- Record nằm trong khoảng sự kiện mong đợi.
- Status dùng đúng ngữ nghĩa để tìm lỗi.
- Service khớp danh tính chuẩn.
- Các trường nguồn được giữ hoặc loại theo thiết kế.

Nếu log vừa gửi mang timestamp cũ, nó có thể không nằm trong cửa sổ hiện tại sau date remapping. Khi kiểm tra, không dùng sự vắng mặt trong “gần đây” làm bằng chứng parser không chạy.

Với nhiều remapper hoặc pipeline cùng tác động, xác nhận quy tắc ưu tiên theo processor. Đừng giả định mọi loại đều đơn giản là bước cuối ghi đè bước trước.

## 13. Theo dõi chất lượng parser sau triển khai

Một rule có thể đúng hôm nay và sai sau lần đổi logger. Cần quan sát các dấu hiệu:

- Tỷ lệ hoặc số record rơi vào fallback.
- Trường quan trọng bị thiếu.
- Kiểu số hoặc giá trị bất thường.
- Service hoặc status bị phân tán theo tên mới.
- Lưu lượng nguồn thay đổi nhưng số record parse thành công không theo kịp.

Ví dụ một truy vấn giúp tìm fallback khi trường đó đã được tạo:

```text
source:checkout-text @unparsed_message:*
```

Cần đối chiếu với tổng record của cùng nguồn và khoảng thời gian để hiểu mức độ. Không coi fallback bằng 0 là tốt nếu nguồn đã ngừng gửi hoàn toàn.

Một mẫu query theo status code số sau khi xác nhận field:

```text
@http.status_code:[500 TO 599]
```

Nếu query không trả như mong đợi, kiểm tra field thực tế và kiểu, không chỉ tên trên rule.

## 14. Bảo trì nhiều phiên bản format

Khi ứng dụng đổi format, chọn một kế hoạch rõ:

1. Định nghĩa format mới và phần thay đổi.
2. Thu fixture của cả bản cũ cùng bản mới.
3. Thêm rule có tên phản ánh phạm vi, giữ thứ tự cụ thể hợp lý.
4. Chạy lại các mẫu phụ thuộc helper.
5. Triển khai cùng thay đổi pipeline hoặc remapper cần thiết.
6. Theo dõi nguồn mới, fallback và các query quan trọng.
7. Chỉ bỏ hỗ trợ format cũ khi đã xác nhận phạm vi còn dùng theo kế hoạch.

Không thêm nhiều phần tùy chọn không kiểm soát để một rule chấp nhận mọi phiên bản. Cách đó dễ ghép sai trường và làm lỗi producer bị che.

Dữ liệu lịch sử đã được xử lý không tự đổi chỉ vì rule mới. Ghi mốc cấu hình để đọc kết quả trước và sau cùng bối cảnh.

## 15. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng `data` ở mọi vị trí | Rule quá rộng, capture khó kiểm soát | Dùng matcher cụ thể ở phần có cấu trúc |
| Copy pattern Grok từ nền tảng khác | Matcher hoặc filter không tương thích | Đối chiếu cú pháp Datadog và thử thực tế |
| Chỉ thử một dòng thành công | Không biết biến thể hoặc lỗi | Dùng tập mẫu có kết quả mong đợi |
| Catch-all đặt trước | Rule cụ thể không còn cơ hội theo cơ chế chọn | Đặt fallback cuối và theo dõi riêng |
| Nhiều rule để cộng thuộc tính | Hiểu sai cơ chế chọn rule | Tách nhiệm vụ qua processor hoặc helper phù hợp |
| Ép thời lượng lỗi thành 0 | Làm sai phân tích hiệu năng | Giữ trạng thái lỗi parse rõ ràng |
| Rule nhận offset nhưng không kiểm tra thời gian cuối | Tìm sai cửa sổ | Thử timestamp sau date remapping |
| Chỉ kiểm preview | Bỏ qua collector, routing và quyền | Dùng probe mới đầu cuối |

Một rule ngắn nhưng có hợp đồng rõ thường dễ bảo trì hơn một rule dài cố hiểu mọi text. Độ dài không phải tiêu chí duy nhất; khả năng giải thích cùng tập mẫu mới là bằng chứng.

## 16. Quyền, dữ liệu nhạy cảm và downstream

Grok có thể biến một đoạn text khó tìm thành một thuộc tính dễ truy vấn. Điều đó có thể hữu ích cho điều tra và cũng làm dữ liệu nhạy cảm dễ được sử dụng hơn nếu nguồn chứa nó.

Trước khi extract user reference, URL hoặc payload, xác định mục đích, quyền và chính sách lưu. Không đưa những thuộc tính high cardinality đó thành tag log-based metric một cách tự động.

Các downstream cần kiểm tra khi đổi parser:

- Query theo field hoặc kiểu số.
- Date, status và service remapper.
- Routing index cùng exclusion dựa trên thuộc tính.
- Dashboard, metric từ logs và monitor.
- Archive hoặc đường dữ liệu khác đã được cấu hình.

Một field đổi tên có thể làm monitor im lặng dù record vẫn tới. Kiểm chứng dựa trên kết quả sử dụng, không chỉ parser báo khớp.

## 17. Mẫu quản lý một bộ quy tắc

```text
Nguồn và pipeline filter:
Source attribute cần parse:
Format và phiên bản producer:

Tên rule, thứ tự:
Helper phụ thuộc:
Trường bắt buộc và tùy chọn:
Kiểu số, đơn vị, timestamp và múi giờ:
Escaping và multiline:
Fallback và cách nhận diện:

Fixture hợp lệ:
Fixture không hợp lệ:
Kết quả field mong đợi:
Remapper và downstream cần kiểm tra:

Bằng chứng preview:
Bằng chứng probe mới:
Mốc triển khai:
Người phụ trách và điều kiện cập nhật:
```

Mẫu là ghi chú bảo trì, không phải một cấu hình API. Giữ fixture được phép chia sẻ và không chứa secret thật.

## 18. Bài tập thực hành tư duy

Một parser dùng `word` cho service có dấu gạch ngang, `data` cho mọi trường và fallback đầu danh sách. Preview báo mọi mẫu có rule khớp. Sau khi ứng dụng thêm `request_id`, field duration của một phần record chứa cả đoạn text và monitor theo duration không còn đáng tin.

Hãy đề xuất:

1. Hợp đồng format cần được mô tả lại như thế nào?
2. Matcher nào cần cụ thể hơn và phần nào cần giữ rộng?
3. Vì sao “có rule khớp” chưa đủ để xác nhận parse thành công?
4. Thứ tự rule và fallback nên được quản lý ra sao?
5. Những fixture nào cần thêm cho format cũ, mới và dữ liệu lỗi?
6. Cần kiểm tra kiểu cùng đơn vị duration ở đâu?
7. Làm sao xác nhận monitor hoạt động sau khi sửa, ngoài preview?

Bài làm đạt yêu cầu khi giữ ngữ nghĩa trường, phân biệt format hợp lệ với fallback và có bằng chứng đầu cuối.

## 19. Tự kiểm tra

1. Grok phù hợp với loại nguồn nào và khi nào nên giữ JSON có cấu trúc?
2. Matcher, thuộc tính và filter có vai trò khác nhau ra sao?
3. Vì sao `word` không phù hợp với mọi service name hoặc route?
4. Thứ tự rule và fallback ảnh hưởng kết quả như thế nào?
5. Helper giúp giảm lặp nhưng tạo phụ thuộc bảo trì gì?
6. Một parser trích timestamp hoặc level chưa tự chứng minh những gì?
7. Những mẫu nào giúp phát hiện rule quá rộng hoặc quá hẹp?
8. Vì sao không nên dùng zero để che dữ liệu số không hợp lệ?
9. Khi format đổi cần kiểm tra những downstream nào?

Hãy trả lời bằng một dòng log, bộ field mong đợi và một mẫu không nên parse thành công. Cách làm đó giúp quy tắc Grok trở thành hợp đồng dữ liệu có thể kiểm chứng thay vì một regex chỉ khớp được ví dụ ban đầu.
