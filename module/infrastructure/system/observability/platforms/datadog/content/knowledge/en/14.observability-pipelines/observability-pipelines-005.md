# Định tuyến đến Datadog, kho lưu trữ và các đích khác

Một hệ thống có thể cần logs để điều tra nhanh trong Datadog, giữ một tập dữ liệu ở object storage và gửi một loại sự kiện tới hệ thống chuyên biệt khác. Nếu các nhánh được tạo mà không có hợp đồng rõ, cùng record có thể bị gửi trùng, dữ liệu nhạy cảm đi qua một nhánh chưa được xử lý hoặc một đích chậm làm cả luồng mất độ mới.

Routing xác định **record nào đi tới đâu**. Fan-out cho phép một record đi tới nhiều đích theo chính sách. Trong Datadog Observability Pipelines, cần ánh xạ chính sách đó vào những nguồn, processor và destination mà phiên bản Worker hỗ trợ.

Bài học dùng logs để minh họa. Không mặc định cùng một cấu hình hoặc connector phù hợp cho metrics, traces và mọi loại telemetry.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt routing độc quyền với fan-out.
- Lập ma trận nguồn–đích cùng hợp đồng dữ liệu riêng.
- Đặt xử lý bắt buộc trước mọi nhánh liên quan.
- Phân biệt object storage từ Worker với Datadog native Archive.
- Đánh giá ACK, retry, buffer và ảnh hưởng của một đích lỗi.
- Ước lượng số lần giao theo chính sách mà không nhầm với hóa đơn.
- Kiểm chứng routing bằng fixture cùng dữ liệu mới tại từng đích.

Bạn nên biết Worker là một chặng dữ liệu cần vận hành và danh sách connector phụ thuộc sản phẩm cùng phiên bản. Bài không yêu cầu tạo đích cloud hoặc gửi dữ liệu tới một bên thứ ba thực tế.

## 2. Routing độc quyền và fan-out khác nhau

### Routing độc quyền

Một record được chọn vào một nhánh theo cơ chế và ưu tiên đã định nghĩa. Ví dụ nguồn lab đi vào một đích lab, nguồn production đi vào một đích khác.

### Fan-out

Một record có thể cần nhiều bản giao: vừa tới Datadog để tìm nhanh, vừa tới kho lưu đã được phép.

```mermaid
flowchart LR
    A[Record sau xử lý bắt buộc] --> R[Chính sách routing]
    R --> D[Datadog]
    R --> O[Object storage]
    R --> X[Đích khác được hỗ trợ]
```

Không suy cơ chế Worker từ quy tắc first-match của một danh sách index Datadog Logs. Thành phần routing, nhiều đường vào cùng destination và điều kiện chồng phải được xác nhận theo schema cùng phiên bản.

Chính sách mong muốn là một phần; implementation có thực hiện đúng hay không cần được thử.

## 3. Mỗi đích cần một hợp đồng

| Nhóm đích | Câu hỏi cần xác định |
| --- | --- |
| Datadog | Site, organization, cách xác thực, schema nhận và chính sách phía sau |
| Object storage | Account hoặc project, bucket/container, prefix, format, mã hóa và lifecycle |
| Hệ thống khác | Connector được hỗ trợ, protocol, endpoint, xác thực, schema và quyền dữ liệu |

Không lấy URL giao diện Datadog làm endpoint nhận logs. Không coi mọi đích là một HTTP URL có thể thay thế cho nhau.

### Hợp đồng dữ liệu tối thiểu

Ghi cho từng đích:

```text
Những record được phép tới.
Field bắt buộc và field phải loại.
Timestamp và đơn vị.
Định dạng ID.
Cách biểu diễn message hoặc dữ liệu có cấu trúc.
Thời gian giữ cùng quyền đọc.
Bằng chứng giao thành công.
Hành vi khi đích từ chối hoặc chậm.
```

Cùng một sự kiện có thể cần cách biểu diễn khác ở mỗi hệ thống. Giữ ngữ nghĩa chung và kiểm tra chuyển đổi theo đích, không chỉ so raw payload giống nhau.

## 4. Đặt xử lý bắt buộc trước điểm tách nhánh

Giả sử một token không được tới bất kỳ đích nào trong luồng. Nếu chỉ che trên nhánh Datadog, nhánh lưu trữ tách trước đó có thể vẫn nhận raw record.

Một mô hình logic:

```text
Nhận dữ liệu
→ parse theo nguồn
→ kiểm tra và xử lý dữ liệu bắt buộc
→ chuẩn hóa những field cần chung
→ quyết định tập đích
→ chuyển đổi riêng theo hợp đồng từng đích
→ gửi.
```

Vị trí thực tế còn phụ thuộc processor và topology được hỗ trợ. Mục tiêu là mọi đường liên quan đều đi qua chính sách đúng.

### Những bản sao cần kiểm tra

- Thuộc tính đã parse.
- Raw message hoặc chuỗi payload còn giữ.
- Field nguồn được giữ sau remapping.
- Buffer hoặc đường lỗi theo mô hình triển khai.
- Output ở mọi destination thuộc phạm vi.

Nếu xử lý lỗi, hành vi fallback phải nhất quán với yêu cầu. Không tự gửi raw sang đích khác để duy trì khả dụng khi chính sách không cho phép.

## 5. Ma trận routing minh họa

Giả sử bài toán đã xác nhận các nhu cầu:

| Loại record | Datadog | Object storage | Đích chuyên biệt |
| --- | --- | --- | --- |
| Hoạt động production cần điều tra | Có | Có | Không |
| Health-check info ít giá trị tìm nhanh | Không theo chính sách ví dụ | Có | Không |
| Error/critical production | Có | Có | Không, trừ khi thuộc nhóm chuyên biệt |
| Sự kiện được phân loại cho hệ thống chuyên biệt | Có | Có | Có |
| Lab info | Đích lab theo phạm vi đã chọn | Theo chính sách lab | Không mặc định |
| Thiếu field hoặc không đạt hợp đồng bắt buộc | Đường xử lý lỗi đã thiết kế | Theo quyền và chính sách được xác nhận | Không tự động gửi rộng |

Đây là chính sách giả định, không phải khuyến nghị giữ mọi loại log hoặc danh sách destination có sẵn.

### Đường xử lý lỗi cũng cần thiết kế

Nếu cần một nơi giữ record lỗi để kiểm tra, xác nhận khả năng sản phẩm cùng quyền và thời gian giữ của nơi đó. Nếu chọn chặn hoặc loại, phải có cách quan sát tác động.

Không mặc định tồn tại một dead-letter destination hoặc một kho raw được phép giữ mọi dữ liệu lỗi.

## 6. Điều kiện chồng có thể tạo bản giao trùng

Một record vừa là error vừa là sự kiện chuyên biệt. Nếu hai route độc lập đều gửi tới cùng Datadog destination, implementation có thể tạo hai bản giao theo topology.

Chính sách mong muốn có thể là:

```text
Tập đích của record = Datadog + storage + đích chuyên biệt.
Trong đường bình thường, mỗi đích nhận một bản theo thiết kế.
```

Để đạt điều đó, cần dùng cơ chế routing cùng nối nhánh được hỗ trợ, tránh việc nhiều đường vô tình ghi vào cùng sink.

Không dựa vào hy vọng backend sẽ khử mọi bản trùng. Retry và giao nhận cũng có thể có đặc tính riêng, nên mục tiêu chống trùng ở routing không tự là bảo đảm exactly-once toàn hệ thống.

### Thử record ở giao giữa chính sách

Fixture chỉ có một loại mỗi record có thể không phát hiện overlap. Hãy có record đồng thời thỏa nhiều điều kiện để xác nhận số bản tới mỗi đích.

## 7. Đếm số bản giao theo chính sách

Giả sử một tập 1.000 record được chia thành những nhóm không chồng nhau để tính tay:

- 800 record hoạt động production thông thường.
- 150 health-check info.
- 40 record lỗi production không thuộc nhóm chuyên biệt.
- 10 sự kiện chuyên biệt.

Theo chính sách ví dụ:

| Đích | Record được chọn | Tổng bản giao dự kiến trước retry |
| --- | --- | --- |
| Datadog | 800 + 40 + 10 | 850 |
| Object storage | Cả bốn nhóm | 1.000 |
| Đích chuyên biệt | 10 | 10 |

Tổng bản giao là 1.860, dù nguồn chỉ có 1.000 record.

### Không dùng số bản giao để suy thẳng chi phí

Record có kích thước khác nhau. Format, nén, batching, field thêm hoặc bị loại đều ảnh hưởng byte. Mỗi sản phẩm còn có cách tính mức sử dụng riêng.

Con số trên giúp kiểm tra logic fan-out. Nó không phải số request mạng, số object hoặc hóa đơn.

Nếu các nhóm nguồn chồng nhau, không cộng như thể chúng độc lập. Trước hết xác định tập record và tập destination thực tế.

## 8. Đích Datadog cần đúng site và schema

Worker cần được cấu hình destination Datadog theo cơ chế được hỗ trợ: đích tiếp nhận, site, organization và thông tin xác thực phù hợp.

Cần kiểm tra:

- Credential thuộc organization nào?
- Site được chọn có đúng không?
- Có endpoint hoặc proxy riêng ảnh hưởng đường gửi không?
- Timestamp, service, source và tags được đưa vào đúng ngữ nghĩa không?
- Những pipeline cùng index phía Datadog sẽ xử lý record ra sao?

Một request được chấp nhận chưa chứng minh record được index hoặc query hiện tại sẽ thấy nó. Tiếp tục xác nhận ở dữ liệu cuối với đúng quyền, thời gian và chính sách lưu.

API key Datadog chỉ dùng theo nhu cầu của destination đó. Không gửi nó sang object storage hoặc đích khác như một credential dùng chung.

## 9. Object storage từ Worker khác native Archive phía Datadog

Có hai mô hình cần phân biệt:

```text
Mô hình A:
Worker → Datadog ingestion → xử lý → native Archive theo cấu hình.

Mô hình B:
Worker → object storage destination trực tiếp.
```

Hai bản lưu có thể nằm ở thời điểm xử lý khác, dùng format hoặc layout khác và có đường quản lý quyền khác.

### Ghi object không tự bảo đảm historical view

Một object có JSON logs không tự trở thành Datadog native Archive có thể được dùng cho mọi chức năng rehydration.

Nếu mục tiêu là đọc lại bằng một cơ chế Datadog cụ thể, phải xác nhận destination, format, layout, metadata và quyền được cơ chế đó hỗ trợ. Kiểm tra một lần đọc lại nhỏ.

Không đặt tên prefix là `datadog-archive` rồi coi khả năng tương thích đã có.

### Dữ liệu có thể khác sau pipeline phía Datadog

Nhánh storage trực tiếp có thể giữ output Worker, còn bản native Archive có thể phản ánh thêm những xử lý phía sau theo luồng thực tế.

Ghi hợp đồng từng bản. Nếu cần những field giống nhau, kiểm chứng bằng record mẫu, không giả định từ việc chúng cùng xuất phát một nguồn.

## 10. Các đích khác cần kiểm tra connector thật

Một hệ thống chuyên biệt có thể yêu cầu protocol, schema, mã hóa hoặc xác thực khác. Chỉ chọn những destination mà phiên bản Worker và môi trường hỗ trợ.

Những điều cần xác nhận:

- Endpoint nhận đúng kiểu dữ liệu.
- Cơ chế xác thực và quyền hạn của credential.
- Cách kiểm tra máy chủ đích cùng TLS theo yêu cầu.
- Cách gửi batch, giới hạn kích thước và phản hồi lỗi.
- Mapping severity, timestamp và thuộc tính quan trọng.
- Khả năng đọc lại để xác nhận record.

Không dùng một schema chung rồi bỏ qua việc một đích đã từ chối một số field hoặc giải thích thời gian theo cách khác.

Một lỗi ở connector không được giải quyết bằng mở thêm phạm vi dữ liệu không liên quan.

## 11. ACK có nghĩa gì trên một luồng nhiều đích?

Khi nguồn có cơ chế xác nhận, cần biết ACK tương ứng mốc nào:

```text
Worker đã nhận vào bộ nhớ?
Đã ghi vào buffer theo cấu hình?
Đã giao ít nhất một đích?
Hay đã đáp ứng điều kiện khác của source và topology?
```

Không mặc định ACK có nghĩa mọi đích đã lưu bền record. Đối chiếu khả năng của source, destination cùng cấu hình thực tế.

Nếu nguồn dùng UDP, không có cùng mô hình ACK để truyền backpressure về phía gửi. Những gói chưa tới Worker không thể được Worker tự tạo lại.

### Giao nhận có thể tạo trùng hoặc thiếu

Retry có thể giúp phục hồi lỗi tạm thời nhưng cũng có thể gặp tình huống bên gửi chưa biết đích đã ghi hay chưa. Tính idempotent hoặc cơ chế chống trùng phụ thuộc giao thức cùng đích.

Đặt kỳ vọng theo dữ liệu. Một log phân tích có yêu cầu khác một hệ thống sổ ghi giao dịch đầy đủ.

## 12. Một destination chậm ảnh hưởng các nhánh khác thế nào?

Cần kiểm tra queue, buffer và cách nối topology:

| Tình huống | Câu hỏi cần thử |
| --- | --- |
| Datadog tạm không nhận | Storage và đích khác có tiếp tục theo thiết kế không? |
| Storage ghi chậm | Queue nào tăng, có ảnh hưởng nguồn không? |
| Đích chuyên biệt từ chối một loại record | Record đó được retry, loại hay đưa vào đường lỗi? |
| Buffer đạt giới hạn | Drop, chặn hoặc hành vi khác theo cấu hình là gì? |
| Worker restart | Dữ liệu chờ nào còn, thứ tự và khả năng trùng ra sao? |

Ngay cả khi có buffer riêng, các nhánh vẫn có thể dùng chung CPU, bộ nhớ, đĩa hoặc mạng. Không coi việc vẽ queue riêng là bằng chứng cách ly tài nguyên hoàn toàn.

### Tăng buffer không sửa quá tải kéo dài

Nếu dữ liệu tới nhanh hơn năng lực xử lý trong thời gian dài, queue sẽ chịu áp lực theo giới hạn. Cần giảm công việc không cần thiết hoặc sửa điểm nghẽn, không chỉ tăng mọi giá trị đệm.

Khi một nhánh là tùy chọn theo thiết kế, chính sách xử lý lỗi của nó có thể khác nhánh bắt buộc. Nhưng không được tự chọn gửi dữ liệu tới một fallback chưa được phép chỉ để giữ throughput.

## 13. Bảo toàn dữ liệu qua chuyển đổi riêng từng đích

Những field cần kiểm chứng:

- Timestamp cùng timezone.
- Service, environment và version theo nguồn.
- HTTP code riêng với severity.
- Thời lượng số cùng đơn vị.
- Request hoặc trace ID giữ đúng biểu diễn.
- Message, error stack và dữ liệu cần điều tra.
- Field phải loại ở đúng phạm vi.

Một đích dùng key khác không có nghĩa được phép thay ngữ nghĩa. Một ID dài không nên bị cast thành số và mất chữ số chỉ để phù hợp một mapping chưa được thiết kế.

Nếu bỏ một field vì đích không hỗ trợ, ghi rõ tác động tới khả năng điều tra. Không gọi mọi output là tương đương chỉ vì chúng cùng có message.

## 14. Thử routing bằng fixture trước khi gửi thật

Tập mẫu nên có:

| Mẫu | Điều muốn kiểm tra |
| --- | --- |
| Production thông thường | Tập đích nền |
| Health-check info | Nhánh loại khỏi tìm nhanh nhưng giữ theo chính sách |
| Error production | Giữ dữ liệu sự cố |
| Sự kiện chuyên biệt đồng thời là error | Overlap và bản giao trùng |
| Lab | Không vô tình đi đích production ngoài phạm vi |
| Thiếu env hoặc service | Đường chưa phân loại |
| Payload không hợp lệ | Hành vi lỗi parsing |
| Token giả ở nhiều field | Xử lý bắt buộc trước mọi nhánh |

Với từng record, ghi tập đích mong đợi và field mong đợi ở mỗi đích. Đừng chỉ ghi “pipeline chạy thành công”.

Chỉ dùng giá trị giả hoặc đã được phép. Dấu mốc sự kiện là thuộc tính log phù hợp; không biến mỗi fixture thành một tag custom metric mới.

## 15. Kiểm chứng đầu cuối theo từng destination

Một trình tự:

1. Xác nhận record được tạo và Worker đã nhận trong phạm vi thử.
2. Xác nhận các bước xử lý cùng quyết định routing theo khả năng quan sát.
3. Xem lỗi, retry, queue và kết quả từng destination.
4. Tìm record trong Datadog với đúng site, organization, thời gian và field.
5. Đọc object hoặc record đại diện ở đích lưu theo cơ chế được phép.
6. Xác nhận đích khác có đúng schema cùng tập record.
7. Thử một tình huống đích chậm hoặc lỗi trong môi trường lab.
8. Ghi chặng đã xác nhận cùng những giới hạn còn tồn tại.

Object storage thường có batching; không kỳ vọng mỗi event tạo một object ngay. Số request hoặc số object không tự bằng số record.

Một destination thành công không đại diện các destination còn lại. Theo dõi riêng từng nhánh để biết độ bao phủ thật.

## 16. Chuyển đổi từ đường gửi cũ cần tránh thu trùng

Nếu Agent vẫn gửi trực tiếp tới Datadog trong khi cùng record cũng qua Worker rồi tới Datadog, có thể tạo hai bản theo đường triển khai.

Khi chuyển đổi:

- Xác định nguồn nào được chuyển và mốc áp dụng.
- Thử một phạm vi nhỏ có thể nhận diện.
- Ghi rõ nếu có giai đoạn gửi song song theo mục đích kiểm tra.
- Đối soát theo dữ liệu cùng đường gửi, không coi hai bản là hai sự kiện nghiệp vụ.
- Kết thúc đường dư theo kế hoạch khi đã xác nhận.

Đường fallback cũng phải đáp ứng những chính sách bắt buộc về dữ liệu. Một fallback bỏ qua masking không phù hợp nếu masking phải xảy ra trước mọi lần gửi ra ngoài.

## 17. Quyền và vòng đời của từng bản sao

Mỗi destination có quyền cùng retention riêng. Xóa hoặc hết thời gian giữ ở Datadog không mặc định xóa object storage; thu hồi credential một nhánh không tự thu hồi mọi quyền đọc bản sao đã có.

Ghi:

```text
Ai quản lý credential destination?
Ai đọc dữ liệu ở đích?
Dữ liệu được giữ bao lâu?
Ai thay lifecycle hoặc chính sách?
Khi incident kết thúc, bản sao nào vẫn cần giữ?
```

Không share một key chung cho mọi destination. Khi thay secret, kiểm tra cấu hình có hiệu lực, luồng retry và dữ liệu mới theo cơ chế triển khai.

Quyền cloud rộng có thể tạo đường đọc ngoài Datadog. Đánh giá cả hai lớp khi thiết kế phạm vi truy cập.

## 18. Chi phí và quan sát đường routing

Theo dõi những đại lượng có đơn vị rõ:

- Record hoặc byte đầu vào.
- Record được chọn vào từng nhánh.
- Byte, request hoặc object đầu ra theo destination.
- Retry, lỗi, drop và queue theo nhánh.
- Tài nguyên Worker cùng đĩa đệm.
- Mức sử dụng ở các đích.

Một tỷ lệ record tới Datadog thấp hơn có thể là chính sách lọc đúng hoặc một lỗi nhánh. Cần so với ma trận routing và lượng nguồn, không chỉ vui vì con số giảm.

Giá cụ thể cùng cách tính phụ thuộc sản phẩm và provider. Đánh giá tổng hệ thống, gồm các đích bổ sung và công việc vận hành, thay vì chỉ một phần index.

## 19. Mẫu hợp đồng routing

```text
Nguồn / loại telemetry:
Phiên bản Worker và connector:
Các field phân loại cùng nguồn tin cậy:
Xử lý bắt buộc trước nhánh:

Destination:
- Phạm vi record
- Endpoint / đích tài nguyên
- Danh tính và quyền
- Schema, thời gian, unit và ID
- Bằng chứng giao
- Buffer / retry / lỗi
- Retention và quyền đọc

Các điều kiện chồng:
Cách tránh bản giao trùng ngoài thiết kế:
Đường cho record không hợp lệ:
Những đường gửi trực tiếp còn tồn tại:

Fixture và tập đích mong đợi:
Kết quả thử từng nhánh:
Kết quả thử lỗi:
Mức sử dụng và owner:
Giới hạn còn tồn tại:
```

Mẫu mô tả logic, không phải YAML hoặc API schema Worker. Không điền credential vào tài liệu.

## 20. Bài tập thực hành tư duy

Một record security error đi qua hai route, cả hai cùng gửi tới Datadog. Một nhánh storage tách trước bước che token. Nhóm gọi mọi object ở storage là native Archive dù chưa thử đọc bằng cơ chế phục hồi. Khi storage chậm, họ tăng mọi buffer nhưng không biết queue nào đang đầy.

Hãy trả lời:

1. Những chính sách nào đang có nguy cơ bị thực hiện sai?
2. Ma trận tập đích nên mô tả record overlap thế nào?
3. Bước che bắt buộc phải nằm ở đâu theo topology?
4. Cần chứng minh những điều kiện nào trước khi cam kết khả năng rehydration?
5. ACK cùng retry cần được đọc theo source và destination ra sao?
6. Bằng chứng nào xác định nhánh gây áp lực?
7. Vì sao một đích thành công chưa xác nhận cả pipeline?
8. Cần ghi quyền, retention và chi phí của từng bản sao thế nào?

Bài làm đạt yêu cầu khi tách chính sách với implementation, tránh gửi trùng ngoài thiết kế và kiểm tra thực tế từng destination.

## 21. Tự kiểm tra

1. Routing độc quyền khác fan-out như thế nào?
2. Vì sao không áp quy tắc index routing cho mọi topology Worker?
3. Một xử lý bắt buộc cần được đặt ở đâu để bao phủ nhiều nhánh?
4. Object storage trực tiếp khác native Archive ở những hợp đồng nào?
5. Những đại lượng nào không thể suy một-một từ số record nguồn?
6. Một destination lỗi có thể ảnh hưởng các nhánh còn lại qua những tài nguyên nào?
7. Vì sao ACK không mặc định có nghĩa mọi bản sao đã lưu bền?
8. Chuyển từ đường gửi trực tiếp sang Worker cần kiểm tra trùng như thế nào?
9. Bằng chứng nào xác nhận routing đáp ứng đúng tập đích, dữ liệu và hành vi lỗi?

Hãy trả lời bằng một record, tập destination mong đợi và những bằng chứng tại mỗi nhánh. Routing có giá trị khi dữ liệu đến đúng nơi, còn đúng ý nghĩa và không tạo những đường đi ngoài chính sách đã thiết kế.
