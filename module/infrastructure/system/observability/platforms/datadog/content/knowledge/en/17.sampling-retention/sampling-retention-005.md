# Phân biệt lấy mẫu cả trace và giữ riêng spans

Một trace checkout có thể chứa hàng chục span: nhận HTTP request, kiểm tra đơn hàng, gọi thanh toán và truy vấn dữ liệu. Nếu lấy mẫu ở cấp trace, quyết định hướng tới việc giữ một lần thực thi cùng ngữ cảnh liên quan. Nếu chỉ giữ một span quan trọng, bạn có thể còn bằng chứng của thao tác đó nhưng không mặc nhiên có toàn bộ chuỗi đã dẫn đến nó.

Trong Datadog APM, cần phân biệt **trace-level sampling**, **single-span sampling ở đường thu thập được hỗ trợ**, và **việc chọn spans để index sau ingestion**. Cả ba có thể được mô tả bằng từ “giữ”, nhưng xảy ra ở các chặng khác nhau và trả lời những nhu cầu khác nhau.

Bài học giải thích đơn vị lựa chọn, tác động tới ngữ cảnh và những phép suy luận còn hợp lệ. Cơ chế, tên cấu hình cùng khả năng giữ trace context phải được xác nhận theo tracer, Agent và sản phẩm cụ thể; không xem mọi SDK có cùng implementation.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trace, span và đơn vị mà một chính sách đang lựa chọn.
- Giải thích mục tiêu của quyết định sampling được truyền theo trace context.
- Mô tả khi nào single-span sampling bổ sung bằng chứng cho trace không được giữ ở cấp trace.
- Phân biệt gửi riêng span tới ingestion với chọn span đã ingest để index.
- Nhận diện context còn thiếu và tránh ghép ra câu chuyện chưa có bằng chứng.
- Đánh giá sai lệch khi dùng tập được giữ có chủ đích để tính tỷ lệ hoặc phân vị.
- Thiết kế phép thử nhỏ xác nhận chính sách, dữ liệu và mức sử dụng.

Bạn nên biết instrumentation tạo spans, còn đường thu thập và retention ảnh hưởng dữ liệu có thể tìm lại.

## 2. Trace và span là hai mức khác nhau

Một trace biểu diễn một lần thực thi theo quan hệ tracing. Span là một thao tác có ranh giới thời gian, danh tính và context trong trace đó.

Ví dụ:

```text
Trace T
└─ checkout-api: POST /orders
   ├─ validate-order
   │  └─ database: đọc giỏ hàng
   ├─ payment-api: POST /charges
   │  └─ database: ghi kết quả thanh toán
   └─ database: lưu đơn hàng
```

Mỗi span có ID riêng. Những span thuộc cùng trace chia sẻ trace ID theo mô hình context. Quan hệ cha con giúp hiểu cấu trúc công việc.

### Một span có thể có ích mà vẫn thiếu câu chuyện đầy đủ

Span `POST /charges` lỗi cho biết thao tác thanh toán đã được quan sát như thế nào. Nó chưa tự cho biết checkout đã retry, fallback hay trả lỗi cho người dùng nếu những span và dữ liệu đó không còn.

Trace ID giúp nhận diện quan hệ khi có dữ liệu. Nó không chứa bản sao nội dung của mọi span khác để phục hồi từ một span đơn lẻ.

### Trace không luôn là một payload nguyên khối

Hệ phân tán có thể xuất dữ liệu theo nhiều tiến trình, thời điểm hoặc những phần trace theo cơ chế của tracer. Quyết định ở cấp trace là một phạm vi logic; không bảo đảm mọi byte của trace đều được gửi trong một gói duy nhất.

Điều này quan trọng khi có lỗi mạng, queue, giới hạn hoặc span chưa kết thúc.

## 3. Ba câu hỏi cần hỏi khi thấy từ “giữ”

```text
Giữ đơn vị nào: trace hay span?

Giữ ở chặng nào: trước ingestion hay sau ingestion?

Giữ để làm gì: xuất dữ liệu, xem gần hiện tại hay tìm lịch sử?
```

| Cơ chế | Đơn vị hoặc trọng tâm lựa chọn | Vị trí khái niệm | Mục tiêu |
| --- | --- | --- | --- |
| Trace-level sampling | Trace hoặc quyết định trace theo mô hình hỗ trợ | Tracer/Agent trong đường thu thập | Chọn những lần thực thi có ngữ cảnh liên quan để gửi |
| Single-span sampling | Span khớp điều kiện theo tracer hỗ trợ | Đường thu thập trước hoặc tại quá trình đưa vào ingestion tương ứng | Giữ bằng chứng thao tác quan trọng khi trace-level sampling không giữ trace |
| Retention theo span | Span đã ingest khớp chính sách index | Sau ingestion | Làm dữ liệu được chọn có thể tìm lịch sử theo thời gian lưu |

Bảng mô tả vai trò, không thay một sơ đồ chính xác của mọi phiên bản. Đặc biệt, không áp biến cấu hình Datadog tracer cho một OpenTelemetry SDK chỉ vì cả hai cùng tạo spans.

## 4. Trace-level sampling ưu tiên ngữ cảnh của một lần thực thi

Một mô hình trace-level sampling có thể đưa ra quyết định cho trace tại điểm phù hợp rồi propagate trạng thái tới những chặng tương thích.

```mermaid
flowchart LR
    A[Entry point tạo context] --> B[Quyết định trace-level sampling]
    B --> C[Propagate context qua các service]
    C --> D[Những span liên quan được xuất theo cơ chế cùng chính sách]
    D --> E[Datadog ingestion]
```

Giá trị của cách này là khả năng xem quan hệ: request đầu vào, phụ thuộc, retry và những bước đã instrument có thể được đọc trong một cấu trúc.

### Không có nghĩa mọi span chắc chắn còn đủ

Ngay cả khi quyết định chọn trace được truyền đúng, có thể vẫn thiếu dữ liệu do:

- Thao tác chưa được instrument.
- Context bị mất ở async, proxy hoặc messaging.
- Một hệ tracing khác xử lý quyết định không tương thích.
- Span chưa kết thúc hoặc exporter không gửi được.
- Queue, giới hạn hoặc lỗi ở Agent.
- Chính sách xử lý cùng lưu dữ liệu phía sau.

Cụm “lấy mẫu cả trace” nói về đơn vị chính sách và mục tiêu nhất quán, không phải một bảo đảm giao nhận hoàn chỉnh vượt mọi điều kiện lỗi.

### Service đầu vào có thể quyết định dữ liệu downstream

Nếu checkout nhận remote decision từ gateway, việc sửa rule ở checkout chưa chắc tạo một lần chọn độc lập cho toàn bộ trace. Cần hiểu entry point, remote context và cơ chế của tracer.

Không tính phần được giữ bằng cách nhân những tỷ lệ của mọi service nếu các quyết định thực tế không độc lập.

## 5. Giữ riêng span giải quyết một nhu cầu hẹp hơn

Giả sử phần lớn trace thanh toán có nhiều span lặp, nhưng một thao tác hiếm cần được quan sát đáng tin cậy hơn. Với một tracer hỗ trợ single-span sampling, có thể chọn span phù hợp từ những trace mà quyết định trace-level không giữ.

Mục đích là giữ lại bằng chứng của thao tác đó, thay vì buộc giữ mọi trace chứa nó theo cùng cách.

Một kết quả logic có thể là:

```text
Trace T không được giữ đầy đủ theo trace-level decision.

Span còn được chọn riêng:
payment-api: một thao tác thanh toán quan trọng.

Những span khác:
Không tự được bảo đảm xuất cùng chỉ vì span này được chọn.
```

Giữ riêng span có thể tăng độ bao phủ cho câu hỏi về thao tác cụ thể. Nó không tự tạo lại những span đã không được gửi.

### Khi có thể đáng xem xét

- Một thao tác hiếm có giá trị điều tra cao.
- Một phụ thuộc hoặc bước nội bộ cần dữ liệu bổ sung.
- Một nhóm cần mẫu của thao tác cụ thể mà không tăng toàn bộ trace volume tương ứng.

Trước khi chọn, xác định thao tác cùng thuộc tính cần giữ và những ngữ cảnh nào sẽ thiếu. Không xem đây là cách có mọi lợi ích của full trace với cùng lượng một span.

## 6. Ví dụ lượng dữ liệu: giữ trace và bổ sung spans

Giả định để tính tay:

- Có 1.000 trace, mỗi trace có đúng 10 span.
- Trace-level sampling chọn 100 trace.
- Trong 900 trace còn lại, mỗi trace có đúng một span phù hợp single-span policy.
- Chính sách chọn riêng giữ 10% của 900 span đó theo kỳ vọng.
- Không có mất dữ liệu, giới hạn hoặc cơ chế khác trong ví dụ.

Kết quả khái niệm:

```text
Trace-level phần đã chọn:
100 × 10 = 1.000 span.

Phần span bổ sung:
900 × 1 × 0,1 = khoảng 90 span theo kỳ vọng.

Tổng:
Khoảng 1.090 span.
```

Con số 90 không có nghĩa có thêm 90 trace hoàn chỉnh, cũng không có nghĩa những trace đó còn đủ 10 span.

### Không cộng trùng phần đã giữ theo trace

Trong mô hình single-span sampling chỉ bổ sung cho phần trace-level không giữ, 100 span mục tiêu nằm trong 100 trace đã chọn không cần được tính thêm như 100 bản gửi độc lập nữa.

Cơ chế thực tế và phạm vi áp dụng cần được xác nhận theo tracer. Nếu topology còn có nhiều exporter hoặc nguồn gửi trùng, đó là vấn đề khác phải kiểm tra.

### Kỳ vọng không phải số chắc chắn

Tỷ lệ lấy mẫu có thể cho kết quả biến thiên trên tập nhỏ. Các thuật toán cùng giới hạn có thể làm kết quả khác phép tính đơn giản.

Dùng bảng để hiểu quy mô và đơn vị; đo lượng ingest thực tế để đánh giá triển khai. Không suy hóa đơn trực tiếp từ số span mô hình.

## 7. Một rule single-span cần đúng khả năng tracer

Một ví dụ hình dạng cấu hình cho Datadog tracer có hỗ trợ cú pháp tương ứng:

```text
DD_SPAN_SAMPLING_RULES=[{"service":"payment-api","name":"payment.confirm","sample_rate":1.0}]
```

Ý định là chọn những span thuộc service cùng operation name phù hợp theo ngữ nghĩa rule. `payment.confirm` là tên operation giả định; nó không phải resource URL và không phải một operation chắc chắn do tracer tự tạo.

Trước khi áp dụng, xác nhận:

- Tracer và phiên bản có hỗ trợ single-span sampling không?
- Rule được đánh giá với những trace hoặc span nào?
- `service` và `name` thực tế trên span là gì?
- Các điều kiện khớp, wildcard và thứ tự rule được hỗ trợ ra sao?
- Có rate limit hoặc giới hạn khác làm tỷ lệ hiệu dụng thay đổi không?
- Cấu hình có hiệu lực ở đúng tiến trình chưa?

Đây là ví dụ cấu trúc, không phải bộ cấu hình dùng chung cho mọi ngôn ngữ. Một SDK không đọc biến này sẽ không tự thay đổi chỉ vì môi trường có chuỗi JSON.

### Tỷ lệ 1,0 không phải bảo đảm end-to-end

Chọn mọi span phù hợp trong phạm vi rule chưa loại bỏ lỗi exporter, giới hạn, mạng, ingestion hoặc retention. Cũng chưa chứng minh mọi thao tác thật đều được instrument.

Không diễn giải `sample_rate:1.0` như lời hứa tất cả request của sản phẩm sẽ luôn tìm lại được.

## 8. Retention theo span là quyết định sau ingestion

Giả sử một span đã tới Datadog ingestion và có trong phạm vi quan sát gần hiện tại theo cơ chế live. Chính sách retention có thể chọn span đó để index theo điều kiện cùng khả năng sản phẩm.

```text
Span đã ingest
→ đánh giá chính sách retention phù hợp
→ chọn dữ liệu để index
→ tìm lịch sử trong thời gian lưu tương ứng.
```

Nó không sửa được những phần trước đó:

```text
Một method chưa được instrument.
Một trace không được xuất.
Một span riêng chưa được chọn hoặc bị mất trước ingestion.
```

Nếu span không tới, retention phía sau không có record đó để chọn.

### Chọn span và khả năng xem trace context

Một sản phẩm có thể giữ hoặc hiển thị thêm context của trace liên quan theo cơ chế của nó. Cần kiểm tra phần nào được giữ, trong bao lâu và phần nào có thể được tìm độc lập bằng thuộc tính.

Không suy:

```text
Mở một span thấy cây trace
→ mọi span trong cây đều có cùng trạng thái index và khả năng search độc lập.
```

Cũng không suy chiều ngược lại rằng chỉ một span index thì giao diện chắc chắn không thể có thêm context. Xác nhận hành vi thực tế của tập dữ liệu đang dùng.

## 9. Ba tình huống không được gọi chung là sampling mất trace

| Tình huống | Điều đã xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| Trace-level không chọn, một span được giữ riêng | Có một tập thao tác bổ sung, không mặc định toàn trace | Rule tại tracer và context của span còn lại |
| Span đã có trong live nhưng không có trong index lịch sử | Có thể không được retention chọn hoặc đã ngoài phạm vi giữ | Chính sách index tại thời điểm dữ liệu, thời gian và query |
| Không thấy span ở cả hai phạm vi | Có thể chưa tạo, không xuất, sai đích hoặc lỗi pipeline | Instrumentation, source decision, export, Agent và ingestion |

Không sửa retention để giải quyết một thao tác chưa tạo span. Không thay API key để giải quyết một rule chọn nhầm operation name.

Ghi chặng cuối đã có bằng chứng rồi kiểm tra chặng kế tiếp.

## 10. Context còn lại cho phép kết luận gì?

Một span thanh toán giữ riêng có thể có:

- Service, env và version.
- Operation cùng resource.
- Timestamp và duration.
- Error hoặc thuộc tính theo instrumentation.
- Trace ID, span ID và parent reference tương ứng.

Nó có thể hỗ trợ câu: “đã quan sát thao tác thanh toán này kéo dài hoặc lỗi trong phạm vi đó”.

Nó chưa tự hỗ trợ:

- Request đầu vào cuối cùng thất bại.
- Người dùng đã chờ đúng bằng duration của span.
- Không có retry hoặc fallback.
- Span là thao tác nằm trên đường quyết định hoàn tất.
- Mọi sibling hoặc parent đều còn.
- Đây là nguyên nhân gốc của toàn sự cố.

Một parent ID là tham chiếu, không phải dữ liệu của parent. Khi parent vắng mặt, đừng tạo một span giả để cây có vẻ đầy đủ.

### Không ghép trace chỉ vì cùng service và thời gian

Hai request gần nhau có thể độc lập. Dùng context được truyền đúng và những dữ liệu thực tế còn giữ để xác định quan hệ.

Nếu propagation bị mất, việc giữ riêng span vẫn có thể có ích cho thao tác cục bộ, nhưng không khôi phục quan hệ đã không được ghi đúng.

## 11. Cây trace không đầy đủ và duration

Nếu chỉ còn một span, bạn chưa biết đầy đủ những thao tác bao quanh hoặc chạy song song. Không cộng duration các span còn thấy rồi gọi đó là end-to-end request time.

Ngay cả trace tương đối đầy đủ cũng có span lồng nhau và song song. Các khoảng đó không phải những số độc lập để cộng.

### Khoảng trống không mặc nhiên là CPU

Nếu một parent còn nhưng các child spans không được giữ hoặc không có instrumentation, phần không thấy trên timeline có thể là:

```text
Xử lý nội bộ.
Chờ pool, mạng hoặc khóa.
Thao tác chưa instrument.
Dữ liệu con không còn trong tập quan sát.
```

Không gọi phần đó là self CPU time chỉ từ cây thiếu span. Cần xác nhận định nghĩa góc nhìn và dùng dữ liệu bổ sung khi kiểm tra nguyên nhân.

### Span lỗi chưa chắc là lỗi cuối cùng

Một client attempt lỗi có thể được retry thành công. Một công việc nền lỗi có thể không phản ánh ngay mã HTTP lúc tiếp nhận.

Định nghĩa kết quả cần theo dõi và dữ liệu có khả năng chứng minh nó trước khi tổng hợp.

## 12. Sai lệch khi tính tỷ lệ từ tập được giữ có chủ đích

Giả sử hệ thống thực tế có 10.000 request:

```text
9.900 request thành công.
100 request lỗi.
Tỷ lệ lỗi thật theo định nghĩa bài toán: 1%.
```

Một tập index giả định giữ toàn bộ 100 request lỗi nhưng chỉ giữ 1% request thành công, tức khoảng 99 mẫu theo kỳ vọng.

Nếu tính từ tập đã giữ:

```text
100 / (100 + 99) ≈ 50,25%.
```

50,25% mô tả tập được chọn có ưu tiên lỗi trong ví dụ, không phải error rate thật 1%.

### Giữ riêng span còn làm đơn vị đếm khác

Một trace có thể có ba span lỗi từ những lần retry. Đếm ba span đó như ba request đầu vào sẽ sai nếu câu hỏi là số request logic thất bại.

Tử số và mẫu số phải cùng đơn vị, tập công việc, cửa sổ và độ bao phủ. Không lấy error spans riêng bổ sung chia cho số trace-level samples rồi coi đó là một tỷ lệ vận hành chuẩn.

### Không khôi phục số liệu bằng một hệ số tùy ý

Nếu có nhiều rule, sampling theo kết quả, cap hoặc mất dữ liệu, không có một tỷ lệ đơn giản duy nhất để nhân ngược mọi số đếm.

Chỉ dùng phương pháp trọng số khi nguồn dữ liệu cùng công cụ thực sự cung cấp một mô hình phù hợp. Nếu không, dùng tập đó cho điều tra mẫu và dùng dữ liệu thống kê đúng hợp đồng cho câu hỏi toàn cục.

## 13. Phân vị từ tập chọn chậm không phải phân vị mọi request

Nếu chỉ giữ những span lâu hơn một ngưỡng hoặc ưu tiên một nhóm resource, duration trong tập tìm kiếm sẽ không tự đại diện toàn dịch vụ.

Một P95 tính trên những span được giữ riêng trả lời:

```text
P95 của những quan sát thuộc tập này là bao nhiêu?
```

Nó chưa trả lời:

```text
P95 của tất cả request đầu vào là bao nhiêu?
```

Cần biết dữ liệu aggregate trên trang service hoặc metrics xuất phát từ đâu và có phạm vi nào. Không mặc định mọi biểu đồ APM có cùng nguồn với danh sách spans đang tìm.

Tương tự, một mẫu được giữ vì lỗi không đủ chứng minh tỷ lệ lỗi trên mọi instance. Dùng context cùng số liệu đại diện để xác định quy mô tác động.

## 14. Khi nên ưu tiên ngữ cảnh toàn trace

Một quyết định giữ trace với context liên quan có giá trị cao khi câu hỏi cần:

- Hiểu request đi qua những dịch vụ nào.
- Xem retry, fallback hoặc nhánh xử lý.
- Phân biệt client wait với xử lý ở phía phụ thuộc.
- Đọc đường chạy song song và điểm join.
- Kiểm tra propagation hoặc context rò.
- Xác định thao tác ảnh hưởng thời gian hoàn tất request.

Không có nghĩa giữ mọi trace ở mọi lúc. Cần mức bao phủ phù hợp, ngân sách và khả năng kiểm chứng.

Khi một cuộc điều tra có thời hạn cần context đầy đủ hơn, chọn phạm vi entry point cùng chính sách hỗ trợ thay vì chỉ tăng span rule ở một node rồi kỳ vọng cả cây tự xuất hiện.

## 15. Khi giữ riêng span có thể đủ cho câu hỏi

Giữ riêng có thể hữu ích nếu mục tiêu cụ thể là:

- Xem lỗi của một thao tác hiếm.
- Kiểm tra thuộc tính của một bước được instrument rõ.
- Có thêm mẫu cục bộ để phân biệt những loại lỗi.
- Bổ sung một khoảng coverage đã được xác định.

Cần chấp nhận hoặc có cách khác bổ sung những context còn thiếu.

Ví dụ muốn biết một operation phát ra mã lỗi nào, span cùng log tương ứng có thể giúp. Muốn khẳng định người dùng thanh toán thất bại do thao tác đó thì cần dữ liệu về hành trình cùng kết quả cuối.

### Có thể cần cả hai lớp

Một chính sách có thể giữ trace samples đại diện cho cấu trúc và bổ sung spans của một thao tác quan trọng theo khả năng hỗ trợ. Sau ingestion, retention tiếp tục quyết định dữ liệu lịch sử.

Mỗi lớp cần được ghi riêng, tránh câu “đã giữ 100% payment” mà không nói là mọi span phù hợp đã tạo, mọi trace có payment hay mọi indexed span trong thời gian nào.

## 16. Kiểm chứng bằng một luồng lab có dữ liệu biết trước

Chuẩn bị một trace lab đi qua A→B và có một operation mục tiêu ở B. Cả hai service có instrumentation cùng propagation đã được xác nhận.

Đặt những kịch bản:

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Trace-level chọn | Cấu trúc cùng những span dự kiến có trong phạm vi dữ liệu |
| Trace-level không chọn, span rule không khớp | Hành vi đúng theo cơ chế tracer, không giả định có dữ liệu bổ sung |
| Trace-level không chọn, span rule khớp | Span mục tiêu được xuất theo cơ chế hỗ trợ; context khác được ghi nhận đúng mức còn có |
| Span rule khớp nhưng có giới hạn | Tỷ lệ hiệu dụng và telemetry giới hạn được hiểu |
| Span ingest nhưng retention không chọn | Phân biệt quan sát live với lịch sử |
| Retention chọn một loại span | Khả năng search cùng context liên quan được xác nhận thực tế |

Không cần sửa production hoặc tạo hàng nghìn request. Một tập nhỏ giúp xác nhận logic; đánh giá tỷ lệ cần workload đại diện cùng hiểu biến thiên.

### Dấu mốc và thời gian

Dùng thuộc tính lab giả có tập giá trị trong phạm vi kiểm tra, ghi thời gian UTC và những ID tracing được phép. Không gắn ID từng request vào custom metrics để kiểm tra số lượng.

Dọn cấu hình sampling tạm theo kế hoạch khi kết thúc thử. Một biến trong terminal còn tồn tại có thể ảnh hưởng tiến trình được khởi động sau đó.

## 17. Kiểm tra ba lớp cấu hình thực tế

### Tại tracer

- Rule có được phiên bản hỗ trợ và đã vào đúng tiến trình không?
- Tên service, operation và thuộc tính có khớp dữ liệu thật không?
- Remote trace decision được xử lý ra sao?
- Rule single-span chỉ bổ sung cho tập nào?
- Cap, queue hoặc export có ảnh hưởng không?

### Tại Agent và đường ingestion

- Có nhận dữ liệu của đúng nguồn trong cửa sổ thử không?
- Có lỗi xử lý hoặc chuyển tiếp không?
- Site, organization và endpoint có đúng không?
- Có dữ liệu nào bị loại ngoài dự kiến không?

### Tại retention và tìm kiếm

- Chính sách nào có hiệu lực lúc span được xử lý?
- Query đang tìm live hay phần index?
- Timestamp, service, env cùng operation có khớp không?
- Có đủ thời gian xử lý và còn trong retention không?
- Người dùng có quyền cùng phạm vi cần thiết không?

Không in toàn bộ môi trường hoặc secret để so cấu hình. Dùng tham chiếu và những giá trị không bí mật cần thiết.

## 18. Đọc kết quả khi chỉ thấy một phần trace

Một bảng ghi ngắn có thể là:

```text
Đã thấy span mục tiêu ở B.
Trace ID và parent reference được giữ.
Chưa thấy parent hoặc sibling trong tập đang xem.
Trace-level decision và span rule phù hợp với mô hình giữ riêng.
Chưa có bằng chứng về kết quả request A.
```

Bước tiếp theo tùy câu hỏi:

- Nếu kiểm tra operation B, đọc thuộc tính và lỗi của span đó.
- Nếu cần kết quả A, tìm dữ liệu A còn có hoặc tạo một phép thử trace-level phù hợp.
- Nếu nghi propagation lỗi, đối chiếu context tại ranh giới và cấu hình.
- Nếu nghi retention, kiểm tra cùng span qua các phạm vi tìm kiếm.

Không gắn nhãn “orphan do bug” chỉ vì parent không có trong tập được giữ. Cũng không dùng single-span sampling như lời giải thích mặc định khi chưa xác nhận rule có hiệu lực.

## 19. Mức sử dụng cùng overhead cần được đo riêng

Trace-level sampling và span-level bổ sung có thể tạo mức dữ liệu khác nhau. Kích thước span, thuộc tính, lỗi, số span mỗi trace cùng những giới hạn đều ảnh hưởng.

Đánh giá:

```text
Workload thật.
Span được tạo và xuất theo nguồn.
Dữ liệu ingest theo đơn vị hệ thống cung cấp.
Phần index và thời gian giữ.
Tài nguyên ứng dụng cùng Agent.
Giá trị điều tra còn đáp ứng.
```

Giảm full trace có thể giảm context mà không làm chi phí tạo span tại nguồn giảm cùng tỷ lệ. Bổ sung span riêng có thể tăng lượng ingest dù mục tiêu là tránh tăng toàn trace.

Không suy hóa đơn từ một tên rule hoặc chỉ số trace hiển thị. Dùng mức sử dụng cùng mô hình sản phẩm thực tế.

### Dữ liệu nhạy cảm vẫn cần chính sách trước đúng ranh giới

Lấy mẫu không bảo đảm một field bị cấm sẽ không ra ngoài. Một span duy nhất vẫn có thể chứa token, URL hoặc payload nhạy cảm.

Hạn chế dữ liệu ở nguồn và xử lý theo chính sách. Không dùng việc không index một field như bằng chứng nó chưa được ingest.

## 20. Thay chính sách và lịch sử

Khi thay rule:

1. Ghi mục tiêu cùng phạm vi tracer hoặc service.
2. Lưu hợp đồng cấu hình có thể trở lại theo quy trình.
3. Kiểm tra tương thích và thứ tự rule.
4. Áp dụng phạm vi nhỏ.
5. Tạo dữ liệu mới cùng trace structure biết trước.
6. Xác nhận lượng, context và khả năng search.
7. Kiểm tra dashboard, monitor hoặc query phụ thuộc.
8. Theo dõi mức sử dụng và lỗi dữ liệu.
9. Ghi mốc trước/sau.

Rule mới không tự tạo những span từng không được xuất. Retention mới cũng không tự làm phần lịch sử trước đó chưa index quay lại.

Nếu có cơ chế xử lý lịch sử đặc thù, cần xác nhận nguồn cùng điều kiện hỗ trợ riêng. Không dựng kỳ vọng phục hồi từ một kho dữ liệu chưa từng được giữ.

## 21. Mẫu hợp đồng sampling và giữ spans

```text
Câu hỏi điều tra:
Service / env / tracer / phiên bản:
Entry point và propagation:

Trace-level sampling:
- Điểm quyết định
- Điều kiện và tỷ lệ
- Phạm vi context mong muốn

Single-span sampling nếu dùng:
- Span mục tiêu và điều kiện khớp
- Tập trace được xem xét
- Tỷ lệ cùng giới hạn
- Context chấp nhận thiếu

Ingestion và Agent:
- Đường dữ liệu cùng lỗi cần theo dõi

Retention sau ingestion:
- Span được chọn và thời gian lưu
- Khả năng search độc lập
- Context trace có thể xem theo cơ chế thực tế

Fixture, thời gian và kết quả mong đợi:
Bằng chứng tại từng lớp:
Giới hạn suy rộng thống kê:
Mức sử dụng cùng overhead:
Mốc áp dụng và điều kiện kết thúc:
```

Mẫu là ghi chú kiểm chứng, không phải schema cấu hình. Không điền credential hoặc dữ liệu người dùng vào hồ sơ.

## 22. Bài tập thực hành tư duy

Một hệ thống có 1.000 trace, mỗi trace 10 span. Trace-level chọn 100 trace. Nhóm cấu hình bổ sung một span payment trong mỗi trace còn lại với tỷ lệ 10%, rồi gọi kết quả là “giữ thêm 90 full traces”. Sau đó họ dùng tỷ lệ lỗi trong tập spans ưu tiên lỗi làm error rate của toàn dịch vụ.

Hãy trả lời:

1. Trong mô hình giả định, có bao nhiêu span từ phần trace-level?
2. Phần span bổ sung có kỳ vọng bao nhiêu và vì sao không tương đương full traces?
3. Những dữ liệu nào còn thiếu để biết kết quả checkout cuối cùng?
4. Error rate từ tập giữ có chủ đích có thể thiên lệch ra sao?
5. Rule tại tracer khác retention filter sau ingestion như thế nào?
6. Nếu một span hiện trong live nhưng không trong lịch sử, cần kiểm tra những điều kiện nào?
7. Nếu span không được tạo ở nguồn, chính sách phía sau có phục hồi được không?
8. Những phép thử nào xác nhận parent reference, span ID và context còn đúng?

Bài làm đạt yêu cầu khi giữ đúng đơn vị trace/span, tách chặng lựa chọn và không suy toàn bộ hành trình từ một thao tác còn lại.

## 23. Tự kiểm tra

1. Ba câu hỏi nào phải đặt khi một tài liệu nói “giữ dữ liệu”?
2. Trace-level sampling hướng tới lợi ích ngữ cảnh nào và không bảo đảm tuyệt đối điều gì?
3. Single-span sampling bổ sung dữ liệu trong hoàn cảnh nào theo cơ chế hỗ trợ?
4. Vì sao trace ID cùng parent ID không chứa dữ liệu của những span còn thiếu?
5. Giữ span để ingest khác giữ span để index ra sao?
6. Context được hiển thị khác khả năng search độc lập của từng span ở điểm nào?
7. Vì sao một tập ưu tiên lỗi hoặc chậm không tự đại diện toàn request?
8. Những số liệu nào cần giữ riêng khi đánh giá chi phí và overhead?
9. Cần bằng chứng gì để xác nhận một chính sách mới đáp ứng câu hỏi điều tra mà không hứa quá mức về toàn trace?

Hãy trả lời bằng một trace cụ thể, span mục tiêu và chặng quyết định đang xét. Lựa chọn đúng đơn vị giúp giữ bằng chứng cần thiết, kiểm soát lượng dữ liệu và đọc rõ những phần ngữ cảnh chưa còn để kết luận.
