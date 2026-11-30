# Sampling ở đầu trace và theo kết quả trace

Tracing có thể tạo nhiều dữ liệu khi mỗi request đi qua nhiều service và phát nhiều spans. Sampling chọn một phần dữ liệu để tiếp tục xử lý hoặc giữ lại. Hai cách tiếp cận quan trọng là quyết định sớm ở đầu trace và quyết định sau khi có thêm thông tin về kết quả thực thi.

Head sampling giúp giảm dữ liệu sớm nhưng chưa biết toàn bộ lỗi hoặc độ trễ về sau. Tail sampling có thể ưu tiên trace lỗi, chậm hoặc có thuộc tính quan trọng đã xuất hiện, nhưng phải nhận và giữ dữ liệu trước khi quyết định. Nó tạo thêm yêu cầu về bộ nhớ, thời gian chờ và cách tập hợp spans phân tán.

Trong hệ thống dùng Datadog, phải xác định cơ chế nào thực sự được hỗ trợ và nằm ở chặng nào. Một rule sampling ở tracer, cơ chế của Agent và retention filter phía nền tảng không tự là cùng một mô hình. Bài học giải thích nguyên tắc để thiết kế và đọc dữ liệu đúng, không giả định mọi triển khai Datadog đều có một công tắc tail sampling chung.

## 1. Sampling trả lời hai mục tiêu khác nhau

Có hai nhu cầu thường gặp:

| Mục tiêu | Câu hỏi | Dữ liệu cần ưu tiên |
| --- | --- | --- |
| Đo và hiểu traffic đại diện | Request điển hình và phân bố toàn bộ có đặc điểm gì? | Một tập có cơ chế lựa chọn và tính đại diện rõ |
| Giữ bằng chứng chẩn đoán | Request lỗi, chậm hoặc hiếm đã xảy ra theo đường nào? | Những trường hợp có giá trị điều tra cao |

Một tập ưu tiên giữ lỗi có ích cho mục tiêu thứ hai nhưng không tự đại diện tỷ lệ lỗi của mọi request. Một mẫu ngẫu nhiên nhỏ có thể đại diện tốt hơn về mặt thống kê, nhưng bỏ lỡ một lỗi hiếm cần điều tra.

Thiết kế có thể kết hợp các mục tiêu, song cần ghi rõ cách chọn và không gán cho tập dữ liệu một ý nghĩa mà nó không bảo đảm.

## 2. Head sampling: quyết định bằng thông tin có sớm

### 2.1. Nguyên tắc

Head sampling đưa ra quyết định khi trace bắt đầu hoặc ở một điểm sớm theo cơ chế triển khai. Nó thường dựa trên những thông tin đã có như danh tính service, thuộc tính request, một khóa ổn định hoặc xác suất.

```mermaid
flowchart LR
    R[Request bắt đầu] --> H[Quyết định sớm]
    H -->|Giữ| T[Thực thi và xuất dữ liệu theo cơ chế hỗ trợ]
    H -->|Không giữ| D[Giảm hoặc không xuất chi tiết theo cơ chế đó]
```

Thông tin về lỗi xuất hiện ở bước cuối hoặc tổng thời lượng chưa được biết tại thời điểm quyết định sớm. Vì vậy, một rule head thuần túy không thể dựa vào kết quả tương lai mà chưa có cơ chế bổ sung.

### 2.2. Ví dụ

Một chính sách khái niệm:

```text
Ở đầu trace:
  chọn ngẫu nhiên 10% request trong phạm vi đã định nghĩa
  truyền quyết định/ngữ cảnh phù hợp tới các thành phần liên quan
```

Nếu một request không được chọn rồi chỉ gặp lỗi ở service thứ ba, head decision ban đầu chưa tự biết điều đó. Một cơ chế bổ sung có thể giữ dữ liệu lỗi theo khả năng sản phẩm, nhưng phải được xác định riêng và kiểm chứng.

### 2.3. Lợi ích

Quyết định sớm có thể giảm công việc xuất, vận chuyển và lưu dữ liệu ở những chặng sau. Nó thường không cần một collector giữ toàn bộ trace đủ lâu để biết kết quả.

Mức giảm overhead trong ứng dụng phụ thuộc tracer: một quyết định không xuất chi tiết không nhất thiết loại toàn bộ việc tạo context, thống kê hoặc instrumentation. Phải đo hành vi thực tế thay vì coi sample rate 10% luôn giảm CPU 90%.

### 2.4. Giới hạn

- Có thể không giữ một lỗi hoặc request chậm hiếm.
- Một rule chọn theo thuộc tính đầu vào có thể làm mẫu lệch khỏi toàn traffic.
- Thay tỷ lệ giữa các service, thời gian hoặc nhóm cần được ghi rõ.
- Quyết định được truyền không tự ngăn mọi lỗi vận chuyển hoặc thiếu instrumentation.

Head sampling có tính đại diện khi quy tắc chọn tạo ra tập phù hợp với mục tiêu. Cụm từ head không tự có nghĩa ngẫu nhiên hoặc không thiên lệch.

## 3. Tail sampling: quyết định sau khi quan sát kết quả

### 3.1. Nguyên tắc

Tail sampling trì hoãn quyết định đến khi đã nhận đủ thông tin theo chính sách của bộ xử lý: lỗi, thời lượng, thuộc tính của spans hoặc các điều kiện khác.

```mermaid
flowchart LR
    A[Spans từ nhiều nguồn] --> B[Tập hợp và giữ tạm theo trace]
    B --> C[Chờ đủ điều kiện hoặc hết thời gian quyết định]
    C --> P[Đánh giá chính sách theo dữ liệu đã nhận]
    P -->|Giữ| K[Chuyển tiếp tập trace phù hợp]
    P -->|Không giữ| D[Loại theo chính sách]
```

Ví dụ ý định:

```text
Giữ trace có lỗi kỹ thuật theo hợp đồng.
Giữ trace vượt ngưỡng thời lượng đã chọn.
Giữ một phần traffic còn lại để có bối cảnh nền.
```

Đây là chính sách khái niệm, không phải cấu hình Datadog hoặc collector có thể nạp trực tiếp.

### 3.2. Có thêm thông tin nhưng không biết tương lai vô hạn

Một trace phân tán có thể có spans đến muộn, tác vụ bất đồng bộ hoặc nhánh bị mất. Bộ tail sampler cần một cách xác định thời điểm quyết định, thường có giới hạn chờ và trạng thái.

Nếu lỗi quan trọng đến sau quyết định hoặc không bao giờ tới collector, chính sách không thể dùng nó như thể đã có. “Đợi kết quả” cần được hiểu theo dữ liệu mà bộ xử lý thực sự nhận và khoảng chờ được cấu hình.

### 3.3. Lợi ích

Có thể giữ nhiều bằng chứng hữu ích hơn cho một ngân sách chi tiết nhất định, chẳng hạn trace lỗi hoặc có phần đuôi latency xấu. Nó cho phép hỏi các điều kiện mà đầu trace chưa biết.

Tuy nhiên, một ngưỡng latency cần đúng ranh giới đo. Lấy duration của child span database để chọn không có cùng ý nghĩa với duration request gốc.

### 3.4. Chi phí và giới hạn

Dữ liệu phải đi tới điểm quyết định trước khi được chọn. Vì vậy, tail sampling không tự giảm mọi overhead tạo spans hoặc lưu lượng tới collector phía trước.

Bộ xử lý cần trạng thái theo trace, tài nguyên để giữ dữ liệu và chính sách khi đầy. Nếu quá tải hoặc timeout, chất lượng tập giữ có thể thay đổi ngoài ý định của rule logic.

## 4. So sánh hai cách tiếp cận

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Thời điểm quyết định | Sớm, theo cơ chế ở đầu trace | Sau khi có thêm dữ liệu thực thi |
| Dữ liệu có thể dùng | Thông tin sẵn ở thời điểm đầu | Thuộc tính/kết quả đã tới bộ quyết định |
| Ưu tiên lỗi phát sinh muộn | Không tự biết trong quyết định head thuần túy | Có thể, nếu span lỗi tới trước quyết định và rule nhận diện đúng |
| Giảm dữ liệu trước collector | Có thể giảm sớm theo kiến trúc | Cần nhận dữ liệu trước điểm chọn |
| Trạng thái tập hợp trace | Thường ít hơn ở điểm quyết định | Cần buffer/state theo trace |
| Nguy cơ bỏ lỗi hiếm | Có, nhất là tỷ lệ giữ thấp | Vẫn có nếu dữ liệu bị mất sớm, đến muộn, hết giới hạn hoặc không khớp |
| Tính đại diện | Phụ thuộc cách chọn đầu vào | Thường lệch nếu ưu tiên lỗi/chậm mà dùng count thô |
| Độ phức tạp phân tán | Truyền context/quyết định và tương thích | Thêm tập hợp spans, định tuyến cùng trace và quản lý state |

Không chọn chỉ từ bảng ưu/nhược điểm. Cần biết mục tiêu, topology, mức tải và khả năng hỗ trợ của runtime đang dùng.

## 5. Ví dụ về xác suất bỏ lỡ lỗi hiếm

Giả sử head sampler chọn độc lập mỗi trace với xác suất 10%, không có cơ chế giữ lỗi bổ sung.

Với một lỗi duy nhất:

```text
Xác suất không giữ lỗi đó = 90%
```

Với 10 trace lỗi độc lập trong mô hình này:

```text
Xác suất không giữ trace lỗi nào = 0,9^10 ≈ 34,87%
```

Công thức phụ thuộc giả định chọn độc lập và cùng xác suất. Nếu hệ thống chọn theo một khóa, dùng giới hạn tốc độ hoặc có quy tắc khác, không áp con số trên máy móc.

### Hệ quả vận hành

Một metric có thể báo lỗi đã xảy ra trong khi không còn trace chi tiết của lỗi đó. Hai điều không mâu thuẫn nếu chúng dùng những tập và đường tính khác nhau.

Không nên kết luận “không có lỗi” chỉ vì không tìm thấy trace. Ngược lại, nhu cầu giữ một lỗi rất hiếm cần được đưa vào thiết kế, thay vì chờ khi sự cố xảy ra mới tăng sample rate cho dữ liệu tương lai.

## 6. Tập ưu tiên lỗi không phải tỷ lệ lỗi toàn traffic

Giả sử có 10.000 request:

| Kết quả | Tổng thực tế | Chính sách chọn minh họa |
| --- | --- | --- |
| Thành công | 9.900 | Giữ 10% theo cơ chế đại diện đã giả định |
| Lỗi | 100 | Giữ tất cả theo điều kiện đã giả định |

Số thành công được giữ kỳ vọng là 990; số lỗi là 100. Tập chi tiết có khoảng 1.090 request theo mô hình kỳ vọng.

```text
Tỷ lệ lỗi toàn traffic = 100 / 10000 = 1%

Tỷ lệ lỗi thô trong tập giữ kỳ vọng = 100 / 1090 ≈ 9,17%
```

9,17% mô tả tập được ưu tiên giữ lỗi, không phải tỷ lệ request thật bị lỗi.

### 6.1. Không bù bằng một hệ số chung

Nhân ngược tất cả count với 10 không giải quyết được vì lỗi và thành công có xác suất chọn khác nhau. Khi có nhiều rule chồng nhau hoặc rate limit, xác suất còn có thể phức tạp hơn.

Ước lượng có trọng số chỉ có cơ sở khi biết xác suất chọn phù hợp, không bằng 0 cho phần cần suy và có phương pháp đáp ứng giả định. Không mặc định mọi giao diện Datadog tự thực hiện phép bù cho mọi metric tùy chỉnh hay query spans.

### 6.2. Latency cũng chịu lựa chọn

Nếu giữ mọi trace chậm và chỉ ít trace nhanh, phân bố duration của tập chi tiết bị nghiêng về phía chậm. p95 của tập đó không tự là p95 toàn traffic.

Dùng nguồn metrics/thống kê có hợp đồng phù hợp để đo quy mô; dùng traces chi tiết để đọc cơ chế của những trường hợp được quan sát.

## 7. Quyết định theo trace khác lấy mẫu từng span độc lập

Một trace checkout có thể gồm:

```text
Span request vào checkout
├─ Custom span nghiệp vụ
├─ Span payment attempt
└─ Span database
```

Nếu mỗi span được giữ độc lập mà không có mô hình phù hợp, kết quả có thể mất parent hoặc child quan trọng. Một trace được tìm thấy không tự là trace đầy đủ.

### Head decision phân tán

Truyền ngữ cảnh và quyết định sampling theo giao thức tương thích có thể giúp các thành phần phối hợp. Tuy nhiên, một downstream service có cấu hình khác, gateway bỏ headers hoặc mất dữ liệu vẫn có thể làm trace rời/thiếu.

### Tail decision phân tán

Bộ xử lý cần nhìn những spans liên quan để đánh giá điều kiện trace. Nếu chúng bị chia vào các instance không chia sẻ trạng thái theo cơ chế thiết kế, mỗi instance có thể chỉ thấy một phần.

Định tuyến theo trace identity hoặc cơ chế tập hợp tương ứng phải được kiến trúc hỗ trợ. Không tự thêm một load balancer ngẫu nhiên rồi giả định mọi tail sampler đều có đủ trace.

### Span sampling bổ sung

Một số triển khai có cơ chế giữ spans riêng hoặc dữ liệu bổ sung theo rule. Điều này có thể hữu ích nhưng không tự khôi phục toàn cây trace bị loại.

Ghi rõ đơn vị được chọn là trace hay span và giao diện cuối có dữ liệu nào.

## 8. Tail sampling cần buffer và thời gian quyết định

### 8.1. Số trace đang chờ

Một ước lượng đơn giản trong điều kiện ổn định:

```text
Số trace đang giữ chờ ≈ tốc độ trace mới × thời gian giữ chờ trung bình
```

Nếu nhận 1.000 trace mới/giây và trung bình giữ 10 giây trước quyết định, có khoảng 10.000 trace đang chờ trong mô hình này.

Đây chưa phải dung lượng bộ nhớ. Một trace có thể có rất nhiều spans, attributes, events hoặc dữ liệu lỗi; còn có overhead index/state, queue xuất và những cấu trúc nội bộ.

### 8.2. Tài nguyên thực tế

Cần đo:

- Kích thước và số spans mỗi trace, đặc biệt ở phần đuôi.
- Số trace đồng thời chưa quyết định.
- Thời gian giữ và dữ liệu đến muộn.
- CPU cho rule, lookup hoặc xử lý liên quan.
- Output throughput và retry/buffer sau quyết định.
- Dữ liệu bị bỏ khi vượt giới hạn.

Không lấy kích thước payload trung bình nhân một hệ số rồi coi đó là giới hạn RAM đủ an toàn cho mọi trace lớn.

### 8.3. Chờ lâu hơn là một đánh đổi

Chờ lâu có thể nhận thêm nhánh muộn nhưng giữ state lâu hơn và làm trace đến destination chậm hơn. Chờ ngắn giảm state nhưng có thể quyết định trước khi lỗi xuất hiện.

Cần đặt thời gian theo vòng đời công việc và mức đáp ứng điều tra. Một job bất đồng bộ rất dài có thể cần mô hình quan hệ khác, không chỉ tăng timeout cho mọi request HTTP.

### 8.4. Quá tải cần hành vi rõ

Khi state hoặc buffer đầy, bộ xử lý có thể có cơ chế bỏ, giới hạn hoặc áp lực ngược theo hỗ trợ. Phải biết điều gì được giữ/bỏ và telemetry nào thông báo.

Một chính sách ghi “giữ mọi lỗi” không phải bảo đảm mọi lỗi vẫn được giữ trong mọi tình huống tài nguyên hoặc vận chuyển thất bại.

## 9. Late spans, restart và mở rộng bộ xử lý

### Late spans

Spans có thể đến sau quyết định vì đường mạng, batch hoặc công việc async. Cần hiểu cách runtime xử lý dữ liệu muộn: có nhớ quyết định cũ không, giữ được trong bao lâu và điều gì xảy ra khi state hết.

Không mặc định một late error luôn đảo ngược được một quyết định đã bỏ.

### Restart

State chờ trong bộ nhớ có thể mất khi tiến trình dừng. Việc có disk queue cho output không tự bảo đảm decision state của tail sampler cũng bền vững.

Xác nhận từng loại trạng thái và cơ chế hỗ trợ. Đừng coi tất cả “buffer” là một phần có cùng vòng đời.

### Scale out hoặc thay routing

Đổi số instance có thể thay nơi nhận spans của cùng trace. Kiểm tra cách phân phối, drain và di chuyển/giữ state theo kiến trúc.

Một replica mới khỏe về tiến trình chưa đủ chứng minh các trace đang chạy không bị chia nhỏ trong quá trình chuyển đổi.

## 10. Định nghĩa lỗi và chậm trước khi viết rule

### 10.1. Error child span khác lỗi cuối của request

Ví dụ:

```text
Checkout request: thành công
├─ Payment attempt 1: timeout
└─ Payment attempt 2: thành công
```

Rule giữ khi có bất kỳ child error sẽ chọn trace này. Đó có thể là điều muốn làm để điều tra retry, nhưng không nên gọi tập đó là những request cuối cùng thất bại.

Cần thống nhất root/local entry, operation, error flag và outcome nghiệp vụ theo instrumentation.

### 10.2. Duration của span nào?

Ngưỡng 2 giây áp cho request, một dependency call hay tác vụ bất đồng bộ cho ý nghĩa khác nhau. Trace có nhiều spans chồng/lồng nhau không cho phép cộng mọi duration để tạo ngưỡng latency.

Chọn ranh giới cần đo và kiểm chứng bằng timeline.

### 10.3. Thiếu dữ liệu không phải thành công

Trace không có span lỗi có thể là thực thi thành công hoặc phần lỗi chưa được instrument/không tới bộ quyết định. Rule cần được đọc cùng độ bao phủ.

Không sửa error flag thành success để giảm lượng trace giữ. Điều đó làm sai nghĩa quan sát.

## 11. Quan hệ với Datadog ingestion và retention

Một bản đồ khái quát có thể là:

```text
Instrumentation và quyết định ở nguồn
  → tracer/Agent/collector theo kiến trúc
  → Datadog tiếp nhận dữ liệu phù hợp
  → khả năng lựa chọn/lưu giữ để tìm kiếm
  → Trace Explorer và các đối tượng phân tích
```

Với triển khai thật, cần xác định cơ chế nằm ở đâu và dữ liệu nào còn qua mỗi ranh giới.

### 11.1. Head-based, priority và cơ chế bổ sung

Tracer/Agent có thể phối hợp quyết định, truyền sampling priority hoặc giữ thêm một số trường hợp theo khả năng phiên bản. Những hành vi này cần được đọc từ cấu hình và chẩn đoán thực tế.

Không gọi mọi khả năng giữ lỗi hoặc hiếm là một tail sampler nhìn đủ toàn bộ trace. Nơi đánh giá, thông tin có sẵn và đơn vị lựa chọn có thể khác.

### 11.2. Collector tail sampling

Nếu dùng một collector có tail-sampling processor được hỗ trợ, đó là một thành phần riêng cần vận hành: upstream phải xuất đủ dữ liệu, spans cần tới đúng điểm tập hợp và output phải tương thích với đường Datadog đã chọn.

Không mặc định cài Datadog Agent là đã có processor đó, cũng không dán cấu hình collector khác vào `datadog.yaml` rồi kỳ vọng cùng schema.

### 11.3. Retention không phục hồi dữ liệu đã loại trước intake

Một filter lưu giữ ở phía nền tảng chỉ có thể dùng dữ liệu mà giai đoạn đó nhìn thấy. Nó không tạo lại trace đã bị head sampler phía trước bỏ và không có cơ chế bổ sung đưa tới.

Chính sách giữ để tìm chi tiết cần phân biệt với lượng được tiếp nhận và với nguồn metric APM. Thay retention không tự giảm toàn bộ overhead hoặc khối lượng của các chặng trước.

### 11.4. Không nâng head rate để hứa lấy lại quá khứ

Thay sample rate ảnh hưởng dữ liệu theo thời điểm cấu hình có hiệu lực. Trace chưa từng được xuất/giữ không tự xuất hiện lại sau thay đổi.

Dùng logs, metrics và những nguồn lịch sử còn khả dụng để điều tra phần quá khứ, ghi rõ giới hạn.

## 12. Kết hợp chính sách mà không bỏ quên ranh giới

Một thiết kế khái niệm có thể gồm:

```text
Giữ một mẫu nền có cách chọn rõ để đọc hành vi thông thường.
Giữ thêm những trường hợp có giá trị chẩn đoán theo cơ chế hỗ trợ.
Dùng metrics/thống kê phù hợp để đo traffic, lỗi và latency tổng thể.
Giới hạn tài nguyên và quan sát dữ liệu bị bỏ ở từng chặng.
```

Không mặc định lấy mẫu nền ở đầu rồi tail giữ tất cả lỗi sẽ giữ được mọi lỗi. Tail chỉ quyết định trên dữ liệu còn tới nó.

Nếu head đã loại 90% traces mà không có cơ chế phù hợp để chúng tới tail, tail không thể hồi sinh các lỗi nằm trong phần đó.

### Chính sách chồng nhau cần quy tắc

Khi có nhiều rule, xác định OR/AND, thứ tự, giới hạn tốc độ và cách giải quyết điều kiện xung đột theo runtime. Một rule “giữ service quan trọng” có thể thay đáng kể budget nếu traffic tăng.

Các tên policy trong tài liệu thiết kế không thay cho cấu hình hiệu lực và thử nghiệm.

## 13. Bộ tình huống kiểm chứng

Dùng một ứng dụng lab, thao tác tổng hợp và lượt thử hữu hạn:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Request nhanh thành công | Mẫu nền được chọn theo cơ chế đã khai báo |
| Lỗi ở bước cuối | Điểm quyết định có nhận thông tin lỗi trước quyết định không? |
| Child lỗi rồi retry thành công | Rule chọn đúng nghĩa any error hay final failure? |
| Request chậm | Ngưỡng duration áp vào đúng span/ràng buộc |
| Spans đến trễ có kiểm soát | Hành vi timeout/late data đã hiểu |
| Trace qua nhiều service | Context và tập hợp không bị chia ngoài ý định |
| Restart hoặc đổi nhóm collector trong lab | State/buffer và dữ liệu đang chờ được xử lý ra sao? |
| Nhiều rule cùng khớp | Kết quả chọn và giới hạn theo đúng semantics |
| Sampling thay đổi | Thời điểm hiệu lực và cách đọc trước/sau rõ |

Không dùng việc một trace riêng không xuất hiện để kiểm tra tỷ lệ xác suất như thể mọi lượt phải có kết quả xác định. Với cơ chế ngẫu nhiên, cần số quan sát phù hợp và ghi sai số; với rule quyết định theo thuộc tính, dùng fixture có kỳ vọng rõ.

## 14. Đo hiệu quả của chính sách

Cần theo dõi những mặt khác nhau:

| Mặt | Câu hỏi |
| --- | --- |
| Dữ liệu chẩn đoán | Có các trường hợp lỗi/chậm cần thiết để đọc không? |
| Tính đại diện | Có biết mẫu nền và mức lệch của tập giữ không? |
| Overhead nguồn | CPU/RAM của tracer và lượng dữ liệu xuất thay đổi ra sao? |
| Điểm quyết định | State, buffer, thời gian chờ và dữ liệu bị bỏ thế nào? |
| Đầu ra | Throughput, retry và độ trễ tới Datadog có đạt yêu cầu không? |
| Sử dụng | Khối lượng intake, tập giữ và các sản phẩm liên quan theo tài khoản |
| Vận hành | Có chủ sở hữu, phiên bản, query kiểm chứng và cách phục hồi không? |

Giảm số trace trong Explorer không tự chứng minh mọi chi phí đã giảm. Tail đặt trước intake có thể giảm chặng sau nó nhưng vẫn phải nhận dữ liệu trước; retention phía sau có phạm vi khác.

Chi phí cụ thể cần được đối chiếu với cấu hình và thông tin sử dụng thực tế, không suy từ một sample rate đơn lẻ.

## 15. Một hồ sơ chính sách dễ bàn giao

Ví dụ tài liệu ý định, không phải schema chạy:

```yaml
sampling_intent:
  owner: observability-team
  scope:
    service: learning-checkout-api
    env: lab
  decision_points:
    early_selection: "<CO_CHE_VA_VI_TRI_DA_XAC_NHAN>"
    result_based_selection: "<CO_CHE_HOAC_KHONG_SU_DUNG>"
  diagnostic_goals:
    - inspect_final_technical_failures
    - inspect_recovered_retries_when_needed
    - inspect_slow_requests_with_defined_boundary
  representation:
    baseline_sample: "<QUY_TAC_VA_GIOI_HAN>"
    raw_retained_counts_are_total_traffic: false
  operations:
    state_and_wait_limits: "<CAU_HINH_DA_XAC_NHAN>"
    late_data_behavior: "<HANH_VI_DA_THU>"
    verification: "<FIXTURE_VA_QUERY>"
```

Ghi tracer/Agent/collector version và cấu hình hiệu lực cùng hồ sơ. Khi đổi policy, version hoặc topology, chạy lại những trường hợp có thể bị ảnh hưởng.

Không đưa payload hay ID mỗi request vào tags metric để giám sát sampler. Dùng các chiều hữu hạn và telemetry runtime được hỗ trợ.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Head sampling được coi là luôn ngẫu nhiên | Mẫu bị lệch nhưng đọc như đại diện | Ghi quy tắc chọn thực tế |
| Tail giữ lỗi được hiểu là không thể mất lỗi | Bỏ upstream loss, timeout và giới hạn | Kiểm chứng toàn đường và dữ liệu bị bỏ |
| Head bỏ dữ liệu rồi mong tail khôi phục | Khoảng mù không thể sửa ở phía sau | Xác định tập tới điểm tail |
| Sampling từng span được coi là trace đầy đủ | Thiếu parent/child | Chọn đơn vị và cơ chế liên hệ đúng |
| Load balance tail collectors ngẫu nhiên | Spans cùng trace có thể bị chia | Cơ chế tập hợp/định tuyến được hỗ trợ |
| Error child span bị gọi là final request failure | Sai ý nghĩa rule và tỷ lệ | Hợp đồng outcome/error theo span |
| Tỷ lệ lỗi trong tập ưu tiên lỗi được gọi là toàn traffic | Phóng đại hoặc lệch tỷ lệ | Nguồn thống kê phù hợp và scope rõ |
| Retention được coi là cùng ingestion sampling | Kỳ vọng sai về khối lượng và khả năng phục hồi | Vẽ từng ranh giới |
| Buffer output được coi là state tail bền vững | Mất quyết định chờ khi restart | Kiểm tra từng loại trạng thái |

## 17. Bài thực hành lựa chọn head và tail

Trong môi trường được phép hoặc bằng thiết kế có thể xem xét:

1. Viết mục tiêu đại diện và mục tiêu chẩn đoán riêng.
2. Vẽ các điểm tạo, chọn, tiếp nhận và giữ dữ liệu.
3. Xác định thông tin nào có ở đầu và thông tin nào chỉ biết về sau.
4. Chọn cơ chế thực sự được phiên bản/kiến trúc hỗ trợ.
5. Nêu bộ phận nào cần truyền context/quyết định và phần nào cần tập hợp spans.
6. Ước lượng state đang chờ bằng tốc độ trace và thời gian giữ, ghi giới hạn mô hình.
7. Thiết kế fixture lỗi muộn, retry phục hồi, request chậm và trace phân tán.
8. Kiểm tra hoặc mô tả hành vi khi timeout, quá tải và restart.
9. Dùng ví dụ tỷ lệ lỗi để phân biệt tập giữ với toàn traffic.
10. Ghi bằng chứng, nguồn metrics đo quy mô và những câu hỏi chưa thể trả lời từ tập trace chi tiết.

Bài học hoàn tất khi người học chọn sampling theo thời điểm có thông tin và giải thích được tập dữ liệu còn lại. Head sampling, tail sampling và retention có thể bổ sung cho nhau khi đúng khả năng triển khai, nhưng mỗi quyết định đều có ranh giới, chi phí và giới hạn cần giữ rõ khi điều tra bằng Datadog.