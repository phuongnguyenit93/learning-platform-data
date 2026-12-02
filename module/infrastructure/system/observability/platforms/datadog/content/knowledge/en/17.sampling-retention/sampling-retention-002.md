# Kiểm soát ingestion tại SDK, Agent và theo dịch vụ

Một hệ thống có 100 request mỗi giây nhưng tạo ra nhiều nghìn span vì mỗi request đi qua nhiều dịch vụ và thao tác phụ thuộc. Giảm tỷ lệ giữ để tìm kiếm lịch sử có thể làm phần index nhỏ hơn, trong khi lượng traces đi vào Datadog vẫn cao. Muốn kiểm soát ingestion, cần xác định những quyết định xảy ra trước điểm tiếp nhận, thay vì chỉ thay chính sách retention phía sau.

Trong luồng Datadog APM, SDK hoặc tracer trong ứng dụng, Trace Agent và những cấu hình theo dịch vụ có vai trò khác nhau. Một quyết định sampling có thể bắt đầu từ nơi tạo trace rồi được truyền tới dịch vụ khác. Một giới hạn ở collector lại có thể bảo vệ năng lực xử lý khi tải tăng. Chúng không phải những nút điều chỉnh độc lập có thể giảm tùy ý mà vẫn giữ nguyên khả năng điều tra.

Bài học tập trung vào traces. Những cơ chế metrics, logs hoặc sản phẩm telemetry khác có hợp đồng riêng; không áp cấu hình sampling traces sang các loại dữ liệu đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt instrumentation, sampling, ingestion và retention.
- Xác định quyết định nào nằm tại SDK/tracer, quyết định nào liên quan Agent.
- Giải thích vì sao chính sách của service đầu vào có thể ảnh hưởng dữ liệu của downstream.
- Phân biệt tỷ lệ lấy mẫu với rate limit hoặc cơ chế bảo vệ quá tải.
- Ước lượng lượng span thay vì chỉ nhìn số request.
- Thiết kế chính sách theo giá trị điều tra và mức sử dụng của từng dịch vụ.
- Kiểm chứng thay đổi bằng dữ liệu mới, context cùng bằng chứng độ bao phủ.

Bạn nên hiểu trace gồm nhiều span, service là danh tính logic và context propagation nối các thao tác qua nhiều tiến trình.

## 2. Xác định chính xác phần muốn kiểm soát

Có ít nhất bốn câu hỏi khác nhau:

```text
Ứng dụng tạo bao nhiêu span?
Bao nhiêu dữ liệu được gửi tới Agent?
Bao nhiêu dữ liệu được ingest vào Datadog?
Bao nhiêu span được index và giữ để tìm lịch sử?
```

Một cấu hình không nhất thiết tác động như nhau tới cả bốn câu.

```mermaid
flowchart LR
    A[Request hoặc công việc] --> B[Instrumentation trong SDK / tracer]
    B --> C[Quyết định sampling và xuất dữ liệu]
    C --> D[Trace Agent: nhận, xử lý và chuyển tiếp]
    D --> E[Datadog ingestion]
    E --> F[Chính sách chọn dữ liệu để index]
    F --> G[Tìm kiếm lịch sử trong thời gian lưu]
```

Đây là mô hình trách nhiệm, không mô tả mọi đường xử lý hoặc cơ chế sampling đặc thù.

### Retention không thay ingestion

Một span đã đi tới ingestion có thể không được chọn để index. Điều đó không làm dữ liệu chưa từng được tiếp nhận.

Nếu mục tiêu là giảm lượng trước ingestion, phải xem những cơ chế thu thập và xuất ở phía trước. Đổi filter index có mục đích khác và cần được đánh giá riêng.

### Giảm ingestion không tự giảm mọi overhead nguồn

Tracer có thể vẫn thực hiện những công việc như tạo ngữ cảnh, theo dõi span hoặc tính dữ liệu thống kê theo cơ chế của nó. Việc giảm dữ liệu xuất không đồng nghĩa mọi chi phí instrumentation giảm cùng tỷ lệ.

Nếu mục tiêu là CPU hoặc bộ nhớ ứng dụng, phải đo trực tiếp và xem phạm vi instrumentation. Đừng dùng phần trăm ingestion giảm để suy phần trăm overhead giảm.

## 3. Các điểm điều khiển có trách nhiệm khác nhau

| Điểm điều khiển | Phạm vi thường cần xem xét | Không nên mặc định |
| --- | --- | --- |
| SDK hoặc tracer | Quy tắc sampling được hỗ trợ, giới hạn xuất, phạm vi instrumentation và những lựa chọn runtime | Mọi ngôn ngữ có cùng tên biến, thứ tự ưu tiên hoặc mặc định |
| Trace Agent | Quyết định hoặc phản hồi sampling theo cơ chế tương ứng, khả năng tiếp nhận, queue và giới hạn bảo vệ | Có thể phục hồi mọi span mà nguồn không gửi |
| Cấu hình theo service | Mục tiêu và quy tắc áp vào những service, entry point hoặc nguồn được hỗ trợ | Chỉ ảnh hưởng đúng các span mang tên service đó |
| Retention phía Datadog | Chọn phần đã ingest để index và tìm lâu hơn | Giảm lượng đã đi qua ingestion |

“Cấu hình theo dịch vụ” là phạm vi chính sách, không nhất thiết một thành phần phần mềm thứ ba đứng sau Agent. Giá trị có thể được cung cấp qua biến môi trường, file triển khai hoặc khả năng cấu hình tập trung được hỗ trợ.

Cần tìm nguồn cấu hình có hiệu lực trên đúng tiến trình, không chỉ màn hình quản lý hoặc template mà đội dự định áp dụng.

## 4. SDK và tracer trong phạm vi bài này

Trong nhiều hệ Datadog, thư viện tracing trong ứng dụng được gọi là tracer. Các hệ SDK khác có mô hình sampler và exporter riêng. Bài dùng “SDK/tracer” để nói về thành phần ứng dụng tạo và xuất dữ liệu, nhưng không coi API của chúng tương đương.

Trước khi sửa, ghi:

```text
Ngôn ngữ và runtime.
Thư viện tracing cùng phiên bản.
Framework hoặc những integration được bật.
Cách nạp thư viện.
Mô hình xuất: qua Agent hay đường khác được hỗ trợ.
Nguồn cấu hình và cơ chế cập nhật.
```

Một ứng dụng dùng OpenTelemetry SDK gửi tới một bộ thu nhận không nên được điều chỉnh bằng biến của Datadog tracer nếu SDK đó không đọc biến này. Hai luồng có thể cùng xuất hiện trong Datadog nhưng khác điểm quyết định sampling.

Cũng không đặt đồng thời nhiều sampler hoặc SDK theo suy đoán rằng chúng sẽ tự thống nhất. Khả năng tương tác cần được thiết kế theo đường được hỗ trợ.

## 5. Quyết định tại nguồn có thể ảnh hưởng toàn trace

Trong một mô hình sampling theo trace, quyết định được thực hiện cho trace tại điểm phù hợp, thường liên quan root hoặc entry point của luồng xử lý. Context truyền trạng thái sampling tới các chặng sau theo cơ chế tracer hỗ trợ.

Ví dụ:

```text
storefront → checkout-api → payment-api
```

Nếu trace bắt đầu ở storefront và quyết định được truyền nhất quán, dữ liệu checkout cùng payment có thể chịu ảnh hưởng của quyết định tại đầu vào. Chính sách tại payment không mặc định là một tỷ lệ độc lập chỉ áp cho payment rồi vẫn giữ nguyên toàn bộ cây trace.

### Service root khác mọi service trong trace

Một quy tắc chọn trace theo service ở điểm quyết định có thể chỉ khớp khi service đó là nguồn hoặc root theo ngữ nghĩa của tracer. Nếu checkout chủ yếu nhận context từ một caller, quy tắc viết cho checkout có thể không có tác động như người viết tưởng.

Phải xác nhận:

- Service nào bắt đầu trace hoặc đơn vị được sampler xem xét?
- Khi có remote context, bên nhận tôn trọng hay xử lý quyết định thế nào?
- Quy tắc service/resource/name được đánh giá trên span nào?
- Có những nguồn vào khác, như job hoặc message consumer, bắt đầu trace riêng không?

Không xem tên service trên trang ingestion như bằng chứng rằng mọi quyết định lượng dữ liệu của service đều được đặt tại chính tiến trình đó.

## 6. Context giúp thống nhất nhưng không bảo đảm đầy đủ tuyệt đối

Propagation có thể truyền trace ID, parent cùng trạng thái sampling. Nó giúp những thành phần tương thích phối hợp, thay vì chọn độc lập mỗi span rồi làm cây khó đọc.

Tuy nhiên, trace vẫn có thể thiếu do:

- Một thư viện chưa instrument thao tác.
- Context bị mất qua async, proxy hoặc queue.
- Một thành phần không hỗ trợ hoặc không tôn trọng cùng format.
- Lỗi exporter, queue, mạng hoặc Agent.
- Giới hạn bảo vệ ở một chặng.
- Chính sách chọn span hoặc retention khác sau đó.

Một trace được chọn không phải lời bảo đảm mọi span ở mọi dịch vụ sẽ xuất hiện và được giữ cùng thời gian.

### Không sửa ID hoặc header sampling bằng tay để ép kết quả

Dùng những cơ chế sampler và propagation được hỗ trợ. Chỉnh header tĩnh hoặc copy context của request trước có thể tạo quan hệ sai, không phải tăng độ bao phủ đúng nghĩa.

Khi cần thử, dùng luồng lab và kiểm tra cấu trúc cùng trạng thái thực tế ở những chặng liên quan.

## 7. Quy tắc tại SDK: tỷ lệ có mục đích và phạm vi rõ

Một quy tắc sampling được hỗ trợ có thể chọn tỷ lệ cho những trace khớp điều kiện. Các điều kiện khả dụng và thứ tự ưu tiên tùy tracer.

Ví dụ minh họa cho một Datadog tracer có hỗ trợ cú pháp tương ứng:

```text
DD_TRACE_SAMPLING_RULES=[{"service":"checkout-api","sample_rate":0.2}]
```

Ý định cấu hình là lấy mẫu với tỷ lệ 0,2 cho phạm vi service theo ngữ nghĩa rule của tracer. Đây không phải cấu hình dùng chung cho mọi SDK hoặc mọi ngôn ngữ.

Trước khi dùng trên hệ thống thật, xác nhận tài liệu phiên bản, vị trí quyết định, thứ tự rule, cách xử lý remote decision cùng những giới hạn khác. Cần truyền chuỗi JSON đúng qua shell hoặc công cụ triển khai; không thêm các ký tự escape từ một lớp khác mà chưa kiểm tra.

### Tỷ lệ 0,2 không có nghĩa cứ năm request giữ đúng một

Trong một mô hình lấy mẫu ngẫu nhiên hoặc quyết định có tính chất tương ứng, con số là kỳ vọng trên tập phù hợp. Một khoảng nhỏ có thể có số lượng khác kỳ vọng.

Ví dụ 100 trace với xác suất chọn 0,2 có kỳ vọng 20 trace, nhưng không bảo đảm quan sát đúng 20 trong một lần thử. Tập dữ liệu có tính xác định theo ID vẫn cần được hiểu theo thuật toán đang dùng.

### Quy tắc cần có lý do

Ghi vì sao một nhóm cần tỷ lệ đó: ít lưu lượng nhưng quan trọng, độ đa dạng lỗi cao, hoặc đang có một cuộc điều tra có thời hạn. Không sao chép cùng tỷ lệ cho mọi service chỉ để có cấu hình đồng đều.

## 8. Sampling rate khác rate limit

Tỷ lệ lấy mẫu kiểm soát phần được chọn theo một quy tắc. Rate limit giới hạn tốc độ theo một đơn vị cùng phạm vi cụ thể.

Một mô hình minh họa:

```text
1.000 trace đủ điều kiện mỗi giây.
Tỷ lệ mục tiêu: 20%.
Kỳ vọng trước giới hạn: khoảng 200 trace/giây.
Giới hạn giả định cho cùng luồng: 50 trace/giây.
```

Nếu implementation áp giới hạn đó sau lựa chọn và mọi giả định đều đúng, đầu ra không thể chỉ được suy bằng 20% mà bỏ qua mức 50. Tỷ lệ hiệu dụng có thể thấp hơn.

Đây là mô hình giải thích, không phải công thức hoặc thứ tự mặc định của mọi Datadog tracer.

### Phải biết đơn vị giới hạn

Giới hạn có thể liên quan trace, span, byte, request gửi hoặc đơn vị khác. Phạm vi có thể là một tiến trình, một Agent hoặc một nhóm được cấu hình.

Năm instance mỗi instance có một cap không tự là một cap toàn dịch vụ bằng cùng con số. Khi scale, tổng năng lực cùng lượng có thể thay đổi.

Không lấy tên biến hoặc một số mặc định của ngôn ngữ khác làm ngân sách cho toàn hệ thống.

## 9. Trace Agent và phản hồi sampling

Trong những luồng Datadog tracer hỗ trợ, Agent có thể tham gia việc quyết định hoặc cung cấp thông tin tỷ lệ để tracer sử dụng theo cơ chế priority sampling và cấu hình liên quan.

Đây là sự phối hợp có điều kiện, không phải quy tắc rằng Agent luôn ghi đè mọi quyết định người dùng tại nguồn.

Cần phân biệt:

```text
Quyết định lấy mẫu được phối hợp theo thiết kế.

Giới hạn bảo vệ khi Agent chịu áp lực.

Dữ liệu mất do lỗi hoặc vượt khả năng queue.
```

Ba điều có thể cùng làm lượng ingest thấp hơn lượng thao tác thật nhưng có ý nghĩa chất lượng khác nhau.

### Mất dữ liệu do quá tải không phải tối ưu sampling thành công

Một chính sách lấy mẫu có chủ đích cần có phạm vi và mức độ bao phủ được hiểu. Drop ngoài dự kiến do queue hoặc tài nguyên có thể thiên lệch theo burst, kích thước payload hay nguồn.

Không dùng lượng ingest giảm do lỗi Agent như bằng chứng đã tiết kiệm đúng thiết kế.

### Agent không phải tail sampler biết mọi kết quả

Không mặc định Trace Agent luôn giữ mọi span của toàn trace trong một buffer, đợi tất cả dịch vụ kết thúc rồi mới chọn theo lỗi cuối cùng.

Một quy tắc được áp sớm không thể dựa chắc vào một lỗi chưa xảy ra ở downstream. Nếu cần khả năng chọn theo kết quả về sau, phải xác nhận một mô hình hỗ trợ nhu cầu đó cùng giới hạn và chi phí riêng.

## 10. Những giới hạn bảo vệ cần được đọc riêng

Ở chặng Agent, kiểm tra những khả năng của phiên bản về:

- Tốc độ nhận và xử lý.
- Queue hoặc buffer cùng chính sách khi đầy.
- Dữ liệu bị từ chối hoặc bỏ theo nguyên nhân.
- Lỗi parse, payload hoặc kích thước.
- Tài nguyên CPU, RAM và đường chuyển tiếp.
- Lỗi endpoint, xác thực, proxy hoặc TLS.

Tên metric nội bộ cùng tham số phải theo phiên bản đang triển khai. Bài không đưa một cặp cấu hình giới hạn chung cho mọi Agent.

Nếu một destination lỗi, dữ liệu có thể chờ hoặc retry theo giới hạn của pipeline. Không coi Agent là kho giữ vô hạn mà mọi trace sớm muộn đều được gửi bù.

### Mỗi thay đổi cần chỉ rõ mục tiêu

Tăng năng lực Agent có thể giúp khi collector là điểm nghẽn. Giảm sampling tại SDK có thể giảm dữ liệu xuất theo cơ chế hỗ trợ. Sửa endpoint giải quyết lỗi định tuyến.

Ba hành động không thay thế nhau. Đừng đổi tỷ lệ để che một API key sai hoặc mở rộng mọi buffer trước khi biết chặng nào đang đầy.

## 11. Theo dịch vụ: đo lượng span thay vì chỉ request

Giả sử cùng một cửa sổ có hai nhóm request, mỗi request tạo số span đã biết và cố định theo giả định:

| Nhóm | Request/giây | Span mỗi request | Span tạo/giây |
| --- | --- | --- | --- |
| Route đọc đơn | 500 | 4 | 2.000 |
| Route tạo đơn | 100 | 30 | 3.000 |

Route tạo đơn có ít request hơn nhưng tạo nhiều span hơn. Chỉ nhìn request rate không đủ để chọn nơi có tiềm năng giảm lượng dữ liệu.

Nếu dùng một quyết định trace sampling với tỷ lệ giả định 20%, không có giới hạn hay mất dữ liệu khác, kỳ vọng tương ứng:

```text
Đọc đơn: 2.000 × 0,2 = 400 span/giây.
Tạo đơn: 3.000 × 0,2 = 600 span/giây.
Tổng: khoảng 1.000 span/giây.
```

Phép tính cần nêu rõ mọi span của trace được giữ theo mô hình giả định. Thực tế có nhiều service, trace chunks, số span biến thiên và những chính sách riêng có thể làm kết quả khác.

### Byte có thể khác tỷ lệ số span

Span có nhiều thuộc tính hoặc stack trace lớn có thể có kích thước khác. Số span giảm 50% không tự bảo đảm byte ingest giảm đúng 50%.

Đo theo đơn vị mà sản phẩm và công cụ sử dụng cung cấp. Không suy hóa đơn chỉ từ bảng tính request nhân span.

## 12. Tránh nhân tỷ lệ qua mọi dịch vụ theo suy đoán

Một lỗi tư duy là đặt 20% ở gateway, checkout và payment rồi tính:

```text
0,2 × 0,2 × 0,2 = 0,008.
```

Công thức đó chỉ phù hợp với một mô hình ba phép chọn độc lập tuần tự thực sự diễn ra trên cùng đơn vị. Một luồng trace sampling có quyết định được propagate không tự là mô hình như vậy.

Ngược lại, cũng không bảo đảm chỉ có một quyết định duy nhất ở mọi ranh giới của hệ hỗn hợp. Một service có context bị mất có thể tạo trace mới, một SDK khác có thể áp sampler riêng hoặc một giới hạn có thể làm mất dữ liệu ngoài quyết định ban đầu.

Hãy vẽ điểm quyết định thật và xác nhận trên request lab. Không suy chỉ từ số service hoặc số file có cùng biến cấu hình.

### Caller có thể là nơi phải sửa chính sách

Nếu payment nhận phần lớn dữ liệu từ những trace bắt đầu ở checkout, việc thay rule chỉ ở payment có thể không đạt mục tiêu mong muốn.

Cần xác định root/entry point, nguồn phát độc lập của payment và những chính sách tương tác. Đo lượng theo service để đánh giá tác động nhưng sửa ở đúng điểm điều khiển có hiệu lực.

## 13. Ưu tiên theo giá trị điều tra

Một bảng chính sách có thể phân biệt:

| Nhóm công việc | Câu hỏi vận hành | Hướng lựa chọn cần đánh giá |
| --- | --- | --- |
| Lưu lượng cao, hành vi khá lặp | Cần mẫu để hiểu phụ thuộc và biến động | Tỷ lệ đại diện phù hợp cùng metrics tổng hợp |
| Ít lưu lượng, tác vụ quan trọng | Mất một mẫu có thể khó điều tra lại | Mức bao phủ cao hơn theo khả năng và ngân sách |
| Đang điều tra regression | Cần dữ liệu mới trong một khoảng rõ | Tăng có thời hạn, giới hạn phạm vi và điều kiện kết thúc |
| Health-check đơn giản | Có cần từng trace hay một tín hiệu khác đủ không? | Giảm chi tiết theo cơ chế hỗ trợ, không làm mất kiểm tra sức khỏe cần thiết |
| Payload hoặc dữ liệu không được phép | Phải xử lý trước đúng ranh giới | Giảm sampling không phải cơ chế bảo vệ dữ liệu đủ |

Đây là định hướng, không phải mức tỷ lệ khuyến nghị.

### Không chỉ giữ phần bất thường rồi dùng nó như phân bố đầy đủ

Một tập được ưu tiên lỗi hoặc chậm có ích cho điều tra nhưng có thể thiên lệch khi tính tỷ lệ lỗi và phân vị của toàn request.

Dùng metrics hoặc thống kê có hợp đồng phù hợp cho câu hỏi tổng thể. Không chia số trace lỗi đang tìm được cho mọi trace được giữ rồi mặc định đó là error rate của service.

## 14. Quy tắc lỗi và span sampling cần được tách

Một lỗi chỉ được biết sau khi thao tác thực thi. Nếu trace bị quyết định không xuất từ sớm, quy tắc retention sau ingestion không thể tự nhìn được một span chưa tới.

Một số tracer hoặc pipeline có khả năng chọn giữ riêng spans theo những điều kiện được hỗ trợ. Điều đó có thể giúp giữ bằng chứng của một thao tác nhưng không được mặc định tương đương giữ toàn bộ trace phân tán.

Trước khi dựa vào khả năng đó, xác nhận:

- Điều kiện được đánh giá lúc nào?
- Chọn trace hay chọn span?
- Những spans khác cùng context có còn được gửi không?
- Có giới hạn và sampling riêng không?
- Cách tìm và mức sử dụng khác thế nào?

Bài này tập trung ingestion ở cấp SDK, Agent và service. Những cơ chế bổ sung cần được thiết kế riêng nếu mục tiêu yêu cầu, không xem chúng như bảo đảm mọi lỗi sẽ luôn còn đầy đủ context.

## 15. Kiểm tra cấu hình có hiệu lực

Thu thập những thông tin không chứa secret:

```text
Nguồn cấu hình: file, biến môi trường hoặc quản lý tập trung.
Đúng tiến trình nhận cấu hình.
Phiên bản hỗ trợ các tùy chọn.
Những rule khớp và thứ tự của chúng.
Remote context cùng propagation.
Rate limit hoặc giới hạn khác có thể áp dụng.
Địa chỉ Agent, site và organization của đường dữ liệu.
```

Nếu sửa biến trong shell, JVM hoặc service đang chạy không tự đọc lại mọi lựa chọn. Một số thay đổi cần restart hoặc rollout theo cơ chế thực tế; khả năng cập nhật động nếu có cũng cần điều kiện riêng.

Không đặt secret trong lệnh hoặc in toàn bộ môi trường để debug. Dùng tham chiếu và phần cấu hình không bí mật cần thiết.

### Cấu hình tập trung và cấu hình cục bộ có thể tương tác

Nếu sản phẩm hỗ trợ quản lý từ xa, kiểm tra quyền, kết nối, phiên bản cùng quy tắc ưu tiên. Một giá trị đã lưu trên giao diện không tự chứng minh mọi instance đã nhận.

Trong rollout, có thể cùng lúc tồn tại nhiều phiên bản hoặc chính sách. Ghi phạm vi áp dụng thay vì nói cả service đã đổi sau khi một pod được cập nhật.

## 16. Thử một thay đổi nhỏ trước khi mở rộng

Một thiết kế thử gồm:

1. Chọn service hoặc entry point lab phù hợp.
2. Ghi baseline theo cùng tải, số nguồn và khoảng thời gian.
3. Xác nhận những thao tác đã instrument cùng số span điển hình.
4. Thay một cơ chế kiểm soát trong phạm vi rõ.
5. Tạo tải nhỏ hoặc workload đại diện theo quyền được giao.
6. Kiểm tra rule có khớp thật, remote decision cùng các giới hạn khác.
7. Đối chiếu lượng ingest theo service và đơn vị được cung cấp.
8. Mở một số trace để xác nhận context còn đủ cho câu hỏi điều tra.
9. Đo tài nguyên ứng dụng, Agent, lỗi export cùng độ trễ.
10. Ghi tác động và quyết định tiếp theo.

Không chỉ kiểm một request rồi yêu cầu số lượng phải khớp phần trăm. Một tập nhỏ xác nhận đường đi và rule; đánh giá tỷ lệ còn cần tập đủ đại diện cùng hiểu biến thiên.

### Không tạo ID làm tag metric để đối soát

Nếu cần dấu mốc, dùng thuộc tính lab được phép trên logs hoặc spans. Không gắn ID riêng mỗi request lên mọi metric kiểm tra, vì chính phép thử có thể tạo cardinality cao.

## 17. Chỉ số cần xem trước và sau

| Nhóm | Câu hỏi |
| --- | --- |
| Workload | Request, job hoặc message thực tế có tương đương không? |
| Instrumentation | Span mỗi công việc hoặc loại span có đổi không? |
| Ingestion | Lượng dữ liệu theo service, nguồn và thời gian thay đổi ra sao? |
| Nguyên nhân sampling | Cơ chế nào đang quyết định, theo khả năng telemetry được cung cấp? |
| Lỗi pipeline | Có drop, queue, export hoặc forwarder lỗi không? |
| Điều tra | Còn tìm được những mẫu và context cần thiết không? |
| Tài nguyên | CPU, RAM, mạng cùng latency ứng dụng/Agent thay đổi thế nào? |
| Mức sử dụng | Dữ liệu và chi phí được đo theo đúng sản phẩm nào? |

Tên metric, màn hình và phân loại nguyên nhân cần theo khả năng hiện có. Không dựng dashboard bằng một tên nội bộ đoán từ bảng khái niệm.

Lượng ingest giảm trong lúc mất một nhóm Agent không phải bằng chứng chính sách sampling thành công. Giữ độ bao phủ và freshness trong phép kiểm tra.

## 18. Cách xử lý các kết quả ngoài dự kiến

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Thay rule nhưng ingestion gần như không đổi | Rule không khớp entry point, cấu hình chưa nhận, workload đổi hoặc giới hạn khác đang quyết định |
| Chỉ service downstream thiếu dữ liệu | Propagation, cấu hình SDK riêng, lỗi export hoặc giới hạn tại Agent liên quan |
| Trace bị tách sau thay đổi | Context format, scope, ranh giới tin cậy và tương tác sampler |
| Lượng giảm mạnh hơn dự kiến | Rate limit, queue, drop, nguồn mất hoặc nhiều quyết định độc lập thực sự tồn tại |
| Overhead ứng dụng không giảm nhiều | Instrumentation vẫn làm việc trước xuất; cần đo đúng thành phần |
| Tập index giảm nhưng ingest không giảm | Đang đổi retention phía sau điểm tiếp nhận |
| Nhiều span hơn dù request ổn định | Thêm instrumentation, retry, loops hoặc số lời gọi phụ thuộc đổi |
| Scale thêm instance làm lượng đổi | Giới hạn theo tiến trình, topology Agent và traffic mix |

Không tăng mọi tỷ lệ lên 100% để che một lỗi propagation. Không giảm tỷ lệ để che queue đầy mà chưa hiểu tác động nếu mục tiêu độ bao phủ vẫn cần giữ.

Chọn hành động dựa trên chặng có bằng chứng.

## 19. Chính sách tạm thời cần có điểm kết thúc

Một cuộc điều tra có thể cần tăng lượng dữ liệu ở một phạm vi nhỏ. Ghi:

```text
Lý do tăng.
Service, entry point, resource hoặc môi trường áp dụng theo khả năng hỗ trợ.
Ngân sách cùng giới hạn được hiểu.
Người phụ trách.
Thời gian hoặc điều kiện kết thúc.
Bằng chứng cần thu.
Cấu hình sau khi kết thúc.
```

Nếu hẹn thời điểm thay đổi thực tế, dùng hệ thống quản trị của tổ chức để thực hiện; một ghi chú không tự trả cấu hình.

Khi trở về baseline, xác nhận những instance liên quan đã cập nhật và downstream còn dữ liệu theo mục tiêu. Dữ liệu đã ingest vẫn chịu chính sách lưu riêng, không tự bị xóa khi giảm tỷ lệ.

## 20. Mẫu hợp đồng kiểm soát ingestion

```text
Service / env / owner:
Runtime, tracer và phiên bản:
Entry point hoặc root nguồn:
Những downstream liên quan:

Câu hỏi điều tra cần giữ:
Workload và số span/byte đại diện:
Tỷ lệ hoặc rule tại SDK:
Cách khớp rule, ưu tiên và remote decision:
Giới hạn theo tiến trình nếu có:

Vai trò và cấu hình Trace Agent:
Queue, lỗi cùng giới hạn bảo vệ:
Nguồn quản lý và cách rollout:
Chính sách retention sau ingest, ghi riêng:

Baseline và phạm vi thử:
Kết quả ingestion theo service:
Bằng chứng trace context và mẫu điều tra:
Tác động tài nguyên:
Mức sử dụng đã đánh giá:
Giới hạn độ bao phủ:
Điều kiện kết thúc hoặc đánh giá lại:
```

Mẫu là tài liệu thiết kế, không phải YAML hoặc JSON cấu hình tracer. Không điền API key hoặc credential vào hồ sơ.

## 21. Bài tập thực hành tư duy

Checkout nhận context từ gateway và gọi payment. Nhóm đặt rule 20% tại cả ba dịch vụ, cho rằng chỉ còn 0,8% trace theo phép nhân. Sau đó họ giảm retention filter, thấy số indexed spans giảm và kết luận lượng ingest đã giảm. Cùng lúc một Agent báo drop do quá tải.

Hãy trả lời:

1. Cần xác định điểm quyết định và propagation nào trước khi nhân tỷ lệ?
2. Rule service của checkout cần được kiểm tra trên span hoặc entry point nào theo tracer thực tế?
3. Giảm retention có chứng minh giảm ingest không?
4. Drop ngoài dự kiến khác một chính sách lấy mẫu có chủ đích ra sao?
5. Vì sao số request đầu vào chưa đủ để ước lượng byte traces?
6. Cần kiểm tra gì nếu một cap được áp riêng cho từng tiến trình và số instance tăng?
7. Những dữ liệu nào xác nhận khả năng điều tra còn đáp ứng sau thay đổi?
8. Một thử nghiệm nhỏ nên giữ những yếu tố nào tương đương trước và sau?

Bài làm đạt yêu cầu khi tách instrumentation, quyết định lấy mẫu, giới hạn bảo vệ, ingestion và retention; không dùng một con số giảm để kết luận mọi mục tiêu đã đạt.

## 22. Tự kiểm tra

1. Giảm dữ liệu tạo, gửi tới Agent, ingest và index là bốn mục tiêu khác nhau nào?
2. SDK/tracer khác Trace Agent ở những trách nhiệm kiểm soát nào?
3. Vì sao chính sách ở entry point có thể ảnh hưởng downstream?
4. Tỷ lệ sampling khác rate limit về ngữ nghĩa và đơn vị thế nào?
5. Khi nào không được nhân các tỷ lệ ở từng service như các phép chọn độc lập?
6. Vì sao Agent không thể phục hồi span chưa từng nhận hoặc mặc định biết mọi kết quả tương lai?
7. Chọn một span riêng theo cơ chế hỗ trợ khác giữ toàn trace ra sao?
8. Cần những bằng chứng gì để phân biệt giảm có chủ đích với mất dữ liệu ngoài dự kiến?
9. Khi tăng sampling tạm thời, cần quản lý phạm vi, chi phí và điều kiện kết thúc như thế nào?

Hãy trả lời bằng một luồng request, điểm quyết định cùng dữ liệu ingest thực tế. Kiểm soát ingestion có giá trị khi lượng thu thập phù hợp ngân sách và đội vận hành vẫn biết rõ phần bằng chứng nào còn có thể dùng để hiểu hệ thống.
