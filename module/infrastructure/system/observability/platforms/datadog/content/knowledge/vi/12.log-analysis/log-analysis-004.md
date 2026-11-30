# Lọc theo thời gian, service, environment và mức lỗi

Một trang tìm logs có thể chứa nhiều dịch vụ, nhiều môi trường và nhiều loại sự kiện. Nếu chỉ tìm từ “error”, bạn có thể gặp thông báo cũ nói rằng lỗi đã được khắc phục, trong khi bỏ sót một record có status error nhưng message không chứa từ đó.

Bốn chiều giúp xác định một phạm vi điều tra rõ là **thời gian**, **service**, **environment** và **mức lỗi**. Trong Datadog, cần lọc trên những trường hoặc tag thực tế đã được chuẩn hóa, đồng thời biết tập dữ liệu nào mình có quyền tìm.

Bài học hướng dẫn khoanh vùng theo từng bước, đọc truy vấn và xác nhận rằng kết quả đúng với câu hỏi. Các tên dịch vụ, timestamp và record đều là dữ liệu minh họa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn khoảng thời gian có thể tái hiện và kiểm tra múi giờ.
- Lọc đúng service cùng môi trường, tránh trộn staging với production.
- Phân biệt reserved attributes, tags và custom attributes.
- Dùng status để chọn severity thay vì chỉ tìm từ trong message.
- Tách severity log khỏi HTTP status code.
- Kết hợp AND, OR và dấu ngoặc đúng phạm vi.
- Điều tra query trống mà không kết luận vội là hệ thống không có lỗi.

Bạn nên biết record có timestamp, message, metadata và các thuộc tính sau pipeline. Không cần sửa cấu hình thu thập để thực hiện các bước đọc và phân tích trong bài.

## 2. Viết câu hỏi trước khi viết query

Một câu hỏi đủ rõ:

```text
Trong production, checkout-api có những record error hoặc critical nào
trong khoảng 16:00–16:15 ngày 29/11/2026 theo giờ Việt Nam?
```

Câu này xác định:

- Một khoảng thời gian và múi giờ.
- Một dịch vụ.
- Một môi trường.
- Một tập severity cụ thể.

Nó chưa yêu cầu kết luận nguyên nhân hoặc đếm số request lỗi. Trước tiên, mục tiêu là tìm đúng tập sự kiện để điều tra.

Nếu câu hỏi chỉ là “có lỗi không?”, bạn dễ mở rộng hoặc thu hẹp phạm vi tùy kết quả nhìn thấy mà không ghi nhận việc câu hỏi đã thay đổi.

## 3. Thời gian: chọn đúng mốc và múi giờ

Khoảng 16:00–16:15 ở Việt Nam tương ứng 09:00–09:15 UTC trong ví dụ này.

```text
Giờ địa phương: 2026-11-29 16:00 đến 16:15, UTC+07:00.
UTC tương ứng:  2026-11-29 09:00 đến 09:15.
```

Kiểm tra múi giờ của giao diện và timestamp trong record. Đừng chỉ nhìn con số giờ mà bỏ offset.

### Khoảng tương đối và khoảng tuyệt đối

| Loại khoảng | Phù hợp khi | Giới hạn |
| --- | --- | --- |
| Gần đây, như 15 phút gần nhất | Theo dõi hoạt động đang diễn ra | Phạm vi thay đổi khi thời gian trôi |
| Mốc bắt đầu và kết thúc tuyệt đối | Điều tra sự cố, đối chiếu hoặc chia sẻ bằng chứng | Cần ghi đúng ngày và múi giờ |

Khi chuyển từ theo dõi sang điều tra, ghi lại khoảng tuyệt đối. Một ảnh “15 phút gần nhất” không đủ để người khác tái hiện vào ngày hôm sau.

### Ranh giới và độ rộng

Nếu sự cố được báo lúc 16:05, có thể cần xem thêm trước và sau để thấy mốc bắt đầu cùng kết quả phục hồi. Mở rộng có mục đích và ghi phạm vi mới.

Với record nằm sát ranh giới, kiểm tra thời gian cụ thể và cách công cụ áp dụng giới hạn. Không dựa vào vị trí tương đối trên biểu đồ để kết luận nó có thuộc khoảng hay không.

## 4. Thời điểm sự kiện khác thời điểm dữ liệu đến

Log có thể được gửi muộn hoặc timestamp được pipeline remap từ một trường ứng dụng. Một record vừa tới không nhất thiết nằm trong cửa sổ sự kiện gần hiện tại.

Khi nghi ngờ dữ liệu trễ:

- Xem timestamp chuẩn của record.
- Đối chiếu thời điểm nguồn ghi và thời điểm collector gửi nếu có bằng chứng.
- Kiểm tra timezone cùng parser thời gian.
- Mở phạm vi theo thời điểm sự kiện đã biết.

Không giả định mọi giao diện đều có sẵn một field thời gian tiếp nhận giống nhau. Ghi rõ mốc nào đã quan sát trực tiếp.

Một date remapper sai có thể làm tìm kiếm trống dù dữ liệu đã vào. Đó là một hướng cần kiểm tra riêng với lỗi pipeline thu thập.

## 5. Service: chọn danh tính chuẩn của dịch vụ

Ví dụ filter:

```text
service:checkout-api
```

Service nên là danh tính ổn định, không phải tên pod hoặc instance thay đổi qua mỗi rollout. Tuy nhiên, điều tra phải dựa trên giá trị thực tế đang có trong logs.

Nếu một ứng dụng gửi trường `app=checkout-api` nhưng chưa được ánh xạ thành service chuẩn, query trên `service` có thể không khớp như bạn nghĩ.

### Kiểm tra một record đại diện

Mở đầy đủ record và xem:

- Service đang có giá trị nào?
- Đây là field chuẩn hay một custom attribute trùng ý nghĩa?
- Pipeline có đổi tên service không?
- Nguồn cũ và mới có dùng cùng danh tính không?

Đừng suy từ tên repository hoặc Deployment rằng service trong Datadog chắc chắn giống hệt.

### Khi cần nhiều dịch vụ

Để điều tra một phụ thuộc liên quan, có thể mở rộng có chủ đích:

```text
(service:checkout-api OR service:payment-api)
```

Giữ cùng thời gian và môi trường khi so sánh. Tăng phạm vi service là một bước điều tra, không có nghĩa mọi lỗi trong kết quả đều thuộc cùng một request hoặc có quan hệ nhân quả.

## 6. Environment: không trộn các tập vận hành khác nhau

Nếu môi trường được gắn bằng tag `env`, ví dụ:

```text
env:production
```

Kết hợp:

```text
service:checkout-api env:production
```

Hai điều kiện cùng giới hạn tập kết quả theo cú pháp truy vấn. Có thể viết rõ bằng AND:

```text
service:checkout-api AND env:production
```

Staging có thể tạo lỗi chủ động hoặc dữ liệu kiểm thử. Trộn nó với production dễ làm đánh giá tác động người dùng sai.

### Tên môi trường phải theo dữ liệu thực tế

`prod`, `production` và `prd` không nên được coi là một giá trị chỉ vì người vận hành hiểu chúng cùng ý nghĩa. Dùng quy ước chuẩn và kiểm tra giai đoạn đổi tên nếu có.

Khi cần đọc giai đoạn chuyển tiếp:

```text
service:checkout-api (env:prod OR env:production)
```

Ghi rõ đang kết hợp hai nhãn và kiểm tra chúng có thực sự cùng phạm vi nghiệp vụ.

### Tag khác custom attribute

Nếu môi trường chỉ nằm trong một thuộc tính JSON như `environment`, query có thể cần dạng:

```text
@environment:production
```

Nếu field tên `env` vẫn chỉ là custom attribute ở luồng của bạn, cần kiểm tra cách truy cập thực tế thay vì mặc định nó đã thành tag `env`.

Chọn theo record sau xử lý. Namespace Kubernetes, tên host hoặc tên thư mục không tự cấp tag môi trường cho mọi log.

## 7. Severity: dùng status đã được chuẩn hóa

Ví dụ chọn error:

```text
status:error
```

Kết hợp cả ba chiều:

```text
service:checkout-api env:production status:error
```

Status phản ánh severity theo pipeline. Một trường `level="ERROR"` trong JSON chưa tự chứng minh status chuẩn đã được thiết lập đúng trong mọi luồng.

Nếu dữ liệu chưa chuẩn hóa, có thể cần kiểm tra custom field để điều tra, đồng thời ghi nhận vấn đề schema. Không đổi query mà quên rằng downstream dựa vào status chuẩn có thể vẫn sai.

### Tập severity cần được chọn rõ

Trong ví dụ, đội vận hành muốn error hoặc critical:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Đây là tập mức cụ thể, không phải tuyên bố đã bao gồm mọi mức nghiêm trọng hơn trong mọi quy ước. Nếu tổ chức cần những giá trị khác, xác định tập đó theo dữ liệu đã chuẩn hóa và chính sách vận hành.

Không tự dùng một phép so sánh số hoặc chuỗi để suy thứ tự severity nếu công cụ và schema không định nghĩa như vậy.

## 8. Tìm từ trong message khác lọc severity

Một record info có thể ghi:

```text
Previous ERROR condition was resolved.
```

Nó có từ ERROR nhưng không phải tự động là một sự kiện severity error hiện tại. Ngược lại, message `Dependency did not respond` có thể có status error mà không chứa từ ERROR.

Dùng status để chọn severity, rồi dùng message hoặc thuộc tính lỗi để thu hẹp nội dung khi cần.

Ví dụ một lớp lọc nội dung sau khi đã có phạm vi:

```text
service:checkout-api env:production status:error "payment timed out"
```

Cần kiểm tra cơ chế tìm chuỗi và cách dữ liệu được xử lý. Không suy ra chỉ từ cách viết hoa hoặc tên field trên mã nguồn rằng mọi phép tìm đều có cùng quy tắc.

### Phủ định không đồng nghĩa khỏe

Một query loại error có thể vẫn chứa những record thiếu status đúng hoặc có severity khác đáng chú ý. “Không thuộc status error” là một điều kiện tập hợp, không phải kết luận hệ thống an toàn.

Dùng tập severity được định nghĩa rõ khi cần thống kê hoặc cảnh báo.

## 9. Severity log khác HTTP status code

Hai chiều khác nhau:

```text
status:error
→ Mức độ của log.

@http.status_code:[500 TO 599]
→ Mã phản hồi HTTP thuộc khoảng số đã chọn.
```

Có thể kết hợp:

```text
service:checkout-api env:production status:error @http.status_code:[500 TO 599]
```

Nhưng query đó chỉ tìm giao của hai điều kiện. Nó có thể bỏ những lỗi không có HTTP code hoặc những record 5xx được ghi severity khác.

Nếu muốn điều tra sự không nhất quán giữa log level và HTTP code, cần đặt câu hỏi riêng, không ép chúng thành một field.

Mã 4xx cũng cần định nghĩa theo ngữ cảnh. Một phản hồi đầu vào không hợp lệ có thể là hành vi dự kiến; một kết quả nghiệp vụ thất bại cũng có thể không hiện thành HTTP 5xx.

## 10. Thử query bằng một tập record biết trước

Giả sử có những record sau, thời gian đều là UTC:

| ID | Thời gian | Service | Env | Status | Nội dung hoặc HTTP code |
| --- | --- | --- | --- | --- | --- |
| L1 | 09:01 | checkout-api | production | info | Request thành công |
| L2 | 09:03 | checkout-api | production | error | HTTP 504 |
| L3 | 09:04 | payment-api | production | error | Phụ thuộc timeout |
| L4 | 09:05 | checkout-api | staging | error | Lỗi kiểm thử |
| L5 | 09:06 | checkout-api | production | info | Message nói về ERROR đã phục hồi |
| L6 | 09:07 | checkout-api | production | critical | HTTP 500 |
| L7 | 09:08 | checkout-api | production | info | HTTP 400 do đầu vào lab không hợp lệ |
| L8 | 09:16 | checkout-api | production | error | Ngoài khoảng đang xét |

Chọn ngày trong ví dụ và khoảng 09:00–09:15 UTC, rồi query:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Kết quả mong muốn của tập này là L2 và L6.

### Mỗi bộ lọc đã loại gì?

- Thời gian loại L8.
- Service loại L3.
- Environment loại L4.
- Severity loại L1, L5 và L7.

Nếu chỉ tìm chữ ERROR, bạn có thể nhận L5 hoặc bỏ các record có message không dùng từ đó. Nếu bỏ env, lỗi staging có thể bị hiểu thành tác động production.

Tập mẫu nhỏ giúp kiểm tra ngữ nghĩa trước khi dùng một query trên dữ liệu nhiều triệu record.

## 11. Dùng dấu ngoặc để giữ đúng phạm vi

Một câu hỏi mong muốn:

```text
Checkout ở production, có error hoặc critical.
```

Nên biểu diễn rõ:

```text
service:checkout-api env:production (status:error OR status:critical)
```

Khi thêm nhiều điều kiện OR, đừng để một nhánh vô tình thoát khỏi phạm vi service hoặc env theo thứ tự ưu tiên toán tử.

Ví dụ nhiều service cùng một môi trường:

```text
(service:checkout-api OR service:payment-api) env:production status:error
```

Viết AND, OR, NOT theo cú pháp công cụ và kiểm tra kết quả bằng vài record đại diện. Không dựa vào cách hiểu ngôn ngữ tự nhiên nếu query có nhiều nhánh.

### Thay một chiều mỗi lần khi đang khoanh vùng

Nếu cùng lúc mở rộng thời gian, bỏ env và thêm nhiều service, số kết quả tăng không cho biết điều kiện nào trước đó làm bạn bỏ sót.

Giữ ghi chú về query trước và sau. Mỗi lần mở rộng nên trả lời một giả thuyết cụ thể.

## 12. Khi query trống, kiểm tra có thứ tự

Một trình tự hữu ích:

1. Xác nhận đúng organization và site.
2. Kiểm tra ngày, giờ, timezone và phạm vi.
3. Tìm một record mới có dấu mốc đã biết nếu có phép thử phù hợp.
4. Xem service thực tế, bao gồm thay đổi tên gần đây.
5. Xem env là tag hay custom field và giá trị thật là gì.
6. Kiểm tra status chuẩn so với level trong payload.
7. Kiểm tra quyền, index, retention và exclusion.
8. Kiểm tra collector cùng dữ liệu muộn nếu chưa xác nhận ingestion.

Mở rộng từng chiều có mục đích. Nếu tìm được record khi bỏ status, kiểm tra status của nó thay vì chỉ giữ query rộng mãi.

### Không có lỗi tìm được khác không có sự cố

Có thể ứng dụng không ghi lỗi ở nhánh đó, pipeline làm mất field, logs bị lọc hoặc dữ liệu chưa tới. Cũng có thể tác động là độ trễ cao với request vẫn thành công.

Đối chiếu metrics và traces theo phạm vi phù hợp khi câu hỏi liên quan sức khỏe dịch vụ. Logs là một nguồn bằng chứng, không phải toàn bộ hệ thống.

## 13. Kết quả phụ thuộc tập dữ liệu được phép xem

Một phép tìm kiếm có thể bị giới hạn bởi quyền, index, retention, chính sách dữ liệu hoặc chế độ hiển thị. Danh sách một số record trên màn hình không tự là toàn bộ sự kiện.

Cần biết:

- Đang tìm trong những phạm vi dữ liệu nào?
- Có giới hạn hoặc chọn lọc nào trong chế độ đang dùng không?
- Record cũ còn trong thời gian lưu không?
- Có khác biệt giữa góc xem thời gian thực và tập tìm kiếm lưu trữ không?
- Có record bị loại khỏi index nhưng đã ingest không?

Không gọi một bộ lọc hoặc việc chọn cột là mất dữ liệu. Mở đầy đủ record khi cần xác nhận field, và xác định chính sách lưu trước khi kết luận không có bản ghi.

## 14. Từ tập lỗi tới điều tra chi tiết

Sau khi có phạm vi đúng, chọn một record đại diện và hỏi:

- Lỗi loại nào, xảy ra ở thao tác nào?
- Request ID hoặc trace context có sẵn không?
- Version và pod/instance có đặc điểm chung không?
- Có thay đổi triển khai hoặc phụ thuộc liên quan trong cùng khoảng không?

Ví dụ tìm request cụ thể khi field đã được chuẩn hóa:

```text
service:checkout-api env:production @request_id:"lab-r001"
```

Không mặc định mọi record cùng request ID đều được giữ hoặc cùng ID luôn có cùng ngữ nghĩa qua mọi dịch vụ. Kiểm tra hợp đồng correlation và metadata.

Nếu mở rộng sang payment, giữ thời gian và môi trường, rồi dùng context phù hợp để nối. Hai lỗi gần nhau theo thời gian là manh mối, chưa đủ chứng minh quan hệ nhân quả.

## 15. Đếm logs không tự bằng đếm request lỗi

Một request có thể tạo nhiều log. Một exception có thể bị tách thành nhiều record nếu multiline chưa đúng. Retry có thể tạo nhiều sự kiện cho cùng một tác vụ logic.

Nếu query trả 100 error records, cần biết trước khi gọi đó là 100 request lỗi:

- Một request có thể ghi bao nhiêu record?
- Dữ liệu có đầy đủ hay được chọn lọc không?
- Có thu trùng từ stdout, file hoặc sidecar không?
- ID có giúp nhận diện tác vụ theo định nghĩa được dùng không?

Khi cần tỷ lệ lỗi request toàn dịch vụ, dùng dữ liệu đếm cùng định nghĩa và mẫu số phù hợp. Tập log được index không tự là sổ ghi đầy đủ của mọi request.

## 16. Ghi và chia sẻ truy vấn có thể tái hiện

Một ghi chú tốt gồm:

```text
Câu hỏi điều tra:
Organization / site / phạm vi dữ liệu:
Ngày giờ bắt đầu và kết thúc:
Múi giờ hoặc khoảng UTC:

Service và env:
Tập severity:
Query đầy đủ:
Các field được dùng là reserved, tag hay custom:
Những điều kiện đã thử mở rộng:

Record mẫu hoặc mã tham chiếu được phép:
Điều quan sát được:
Điều chưa được chứng minh:
Bước kiểm tra tiếp theo:
```

Nếu lưu một view hoặc chia sẻ đường dẫn, kiểm tra nó giữ khoảng tuyệt đối hay vẫn dùng thời gian tương đối. Người nhận còn cần quyền tương ứng; một đường dẫn không tự cấp quyền dữ liệu.

Không đưa token, secret hoặc payload người dùng không cần thiết vào ảnh chụp và ghi chú. Dùng record lab hoặc tham chiếu theo chính sách truy cập.

## 17. Các lỗi lọc thường gặp

| Lỗi | Hậu quả | Cách kiểm tra |
| --- | --- | --- |
| Nhầm UTC với giờ địa phương | Tìm sai khoảng | Ghi offset và đối chiếu timestamp record |
| Chỉ tìm message có chữ error | Sai tập severity | Dùng status chuẩn, kiểm tra field level |
| Bỏ env khi xem một service | Trộn lỗi lab hoặc staging | Lọc môi trường thực tế |
| Dùng tên Deployment thay service | Bỏ sót dữ liệu | Xem service trên record sau xử lý |
| Dùng `env` khi dữ liệu chỉ có custom field khác | Query không khớp | Kiểm tra cấu trúc và cú pháp `@` phù hợp |
| OR thiếu dấu ngoặc | Kết quả rộng hơn ý định | Thử với tập mẫu và viết phạm vi rõ |
| Coi HTTP 5xx là mọi lỗi nghiệp vụ | Bỏ sót hoặc hiểu sai tác động | Định nghĩa từng loại kết quả |
| Query trống là hệ thống khỏe | Bỏ qua độ bao phủ | Kiểm tra ingestion, quyền, lưu giữ và tín hiệu khác |

## 18. Bài tập thực hành tư duy

Bạn được báo checkout chậm lúc 16:05 theo giờ Việt Nam. Query hiện tại dùng “15 phút gần nhất”, tìm chữ ERROR trên mọi service và mọi môi trường. Kết quả có nhiều lỗi staging và một thông báo info nói rằng lỗi cũ đã được giải quyết.

Hãy viết lại quy trình:

1. Chọn một khoảng tuyệt đối có múi giờ rõ ràng.
2. Lọc checkout production theo những giá trị service và env thực tế.
3. Chọn tập severity mà câu hỏi cần kiểm tra.
4. Giải thích vì sao query mới có thể vẫn không phản ánh tác động độ trễ.
5. Nếu query trống, nêu ba chiều sẽ kiểm tra tiếp theo có thứ tự.
6. Nếu cần xem payment, mở rộng query thế nào để không trộn staging?
7. Bạn sẽ ghi bằng chứng và giới hạn nào khi báo kết quả?

Bài làm đạt yêu cầu khi giữ phạm vi rõ, không dùng keyword như severity và không gọi số error records là số request lỗi khi chưa có cơ sở.

## 19. Tự kiểm tra

1. Vì sao thời gian tuyệt đối giúp tái hiện điều tra tốt hơn một khoảng tương đối?
2. Timestamp sự kiện khác thời điểm log tới như thế nào?
3. Service chuẩn có thể khác tên ứng dụng trong payload ra sao?
4. Tag env khác custom attribute về cách truy cập thế nào?
5. Severity và HTTP status code trả lời hai câu hỏi nào?
6. Dấu ngoặc có vai trò gì khi kết hợp nhiều nhánh OR?
7. Những chính sách hoặc quyền nào có thể làm kết quả tìm kiếm chỉ là tập con?
8. Vì sao query không có lỗi chưa chứng minh dịch vụ không có tác động?
9. Khi chia sẻ kết quả cần ghi những ngữ cảnh nào?

Hãy trả lời bằng một query, một khoảng thời gian và vài record có kết quả mong đợi. Một bộ lọc có giá trị khi bạn giải thích được nó giữ lại những sự kiện nào và chưa cho phép kết luận điều gì.
