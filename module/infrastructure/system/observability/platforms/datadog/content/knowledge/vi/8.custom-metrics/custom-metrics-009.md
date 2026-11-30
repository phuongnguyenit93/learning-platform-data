# Tạo metrics từ log hoặc span và hiểu tập dữ liệu đầu vào

Logs và spans chứa thông tin chi tiết về hành vi ứng dụng. Datadog có thể dùng các khả năng tạo metric tương ứng để biến một tập bản ghi phù hợp thành số liệu theo thời gian, chẳng hạn số request hoàn tất hoặc phân bố thời lượng một thao tác.

Cách này hữu ích khi thông tin đã có trong nguồn và cần dashboard hoặc monitor dạng metric. Tuy nhiên, metric suy ra chỉ phản ánh dữ liệu mà quy tắc thực sự nhìn thấy. Nó không tự khôi phục log chưa được ghi, span đã bị bỏ trước tiếp nhận hoặc những request chưa bao giờ tạo bản ghi hoàn tất.

Để thiết kế đúng, cần trả lời: quy tắc dùng logs hay spans nào, ở giai đoạn nào của pipeline, mỗi bản ghi đại diện điều gì và kết quả có đủ đại diện cho câu hỏi cần hỏi không?

## 1. Metric suy ra là một phép biến đổi có hợp đồng

Một quy tắc tạo metric thường có các thành phần:

```text
Tập dữ liệu đầu vào
  + điều kiện chọn
  + phép đếm hoặc lấy giá trị số
  + các chiều phân nhóm
  → metric theo thời gian
```

Ví dụ:

| Nhu cầu | Dữ liệu nguồn | Phép biến đổi có thể phù hợp |
| --- | --- | --- |
| Số request checkout hoàn tất | Một log kết quả cuối cho mỗi request theo hợp đồng | Đếm các log khớp |
| Phân bố thời lượng | Trường thời lượng số trên những bản ghi phù hợp | Tạo dữ liệu phân bố theo khả năng hỗ trợ |
| Số lần gọi một phụ thuộc | Span của đúng loại lời gọi | Đếm spans khớp |
| Lỗi ở một thao tác cụ thể | Spans hoặc logs có định nghĩa lỗi rõ | Đếm tập lỗi và tập tổng tương ứng |

Không nên mặc định một dòng log bằng một request hoặc một span bằng một giao dịch. Đó là điều cần chứng minh từ instrumentation và schema nguồn.

## 2. Xác định vị trí tạo metric trong đường dữ liệu

### 2.1. Với logs

Một luồng khái quát:

```mermaid
flowchart LR
    A[Ứng dụng tạo logs] --> F[Lọc/lấy mẫu/chuyển tiếp trước intake nếu có]
    F --> I[Logs được Datadog tiếp nhận]
    I --> P[Xử lý và nhận diện trường theo tuyến]
    P --> M[Quy tắc tạo metrics từ logs]
    P --> R[Chính sách lập chỉ mục/lưu giữ và truy vấn logs]
```

Sơ đồ mô tả các ranh giới cần hiểu; thứ tự chi tiết của phép xử lý phụ thuộc đường thu và tính năng thực tế.

Log-based metrics của Datadog được tạo từ luồng logs tiếp nhận phù hợp với quy tắc, không nên đồng nhất với tập logs được lập chỉ mục còn tìm thấy sau các chính sách indexing/exclusion liên quan. Một log không còn trong tập tìm kiếm thông thường vẫn có thể đã đóng góp vào metric nếu nó đi qua giai đoạn tạo metric.

Ngược lại, log bị ứng dụng, collector hoặc thành phần phía trước loại bỏ trước khi Datadog tiếp nhận không thể được quy tắc phía sau sử dụng.

### 2.2. Với spans

Một luồng khái quát:

```mermaid
flowchart LR
    A[Instrumentation tạo spans] --> S[Sampling/lựa chọn trước intake nếu có]
    S --> I[Spans được Datadog tiếp nhận]
    I --> M[Quy tắc tạo metrics từ spans]
    I --> R[Chính sách lựa chọn/lưu giữ để tìm traces]
```

Span-based metrics sử dụng tập spans tiếp nhận phù hợp với điều kiện, không chỉ tập spans được giữ để tìm kiếm theo retention filters. Nhưng nó cũng không tự đại diện mọi request nếu một phần spans đã bị loại ở trước intake.

Việc đếm spans có thể diễn ra ở tập khác với danh sách trace trong Explorer. Cần xác định ranh giới cụ thể thay vì dùng từ “sampled” như một giải thích chung cho mọi giai đoạn.

### 2.3. Metric APM có sẵn và metric tự tạo từ spans cần được phân biệt

Các metrics APM có sẵn có đường tính thống kê theo cơ chế instrumentation/Agent/nền tảng tương ứng. Chúng không nên được mặc định có cùng tập đầu vào với một quy tắc tự đếm spans tiếp nhận.

Nếu cần tổng lưu lượng hoặc tỷ lệ lỗi service, kiểm tra định nghĩa và đường tạo của metric APM sẵn có trước khi thay bằng số spans trong tập tìm kiếm. Nếu instrumentation hoặc một collector phía trước đã lấy mẫu, ảnh hưởng cần được hiểu theo đường thực tế.

## 3. Từ log đến metric: thiết kế bản ghi có thể đếm

Giả sử ứng dụng phát đúng một log kết quả cuối cho mỗi request hợp lệ theo hợp đồng:

```json
{
  "timestamp": "2026-11-29T03:20:00.250Z",
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-v1",
  "event_name": "http_request_completed",
  "route": "/demo/checkout",
  "outcome": "technical_error",
  "http_status_code": 503,
  "duration_ms": 1200,
  "request_id": "lab-demo-001",
  "message": "Synthetic checkout request completed"
}
```

Các giá trị là dữ liệu tổng hợp. Pipeline phải phân tích được các trường cần dùng và nhận diện timestamp/service/env đúng theo cấu hình.

### 3.1. Chọn đúng loại bản ghi

Một điều kiện tìm logs minh họa:

```text
service:checkout-api env:lab @event_name:http_request_completed
```

Điều kiện này giả định `event_name` là thuộc tính tùy chỉnh đã được parse. Service/env phải là ngữ cảnh được nhận diện theo cách truy vấn tương ứng.

Chọn sự kiện kết thúc giúp tránh đếm cả log “request started”, “retrying” và “request finished” như ba request. Nếu ứng dụng thực sự có thể phát nhiều log kết quả cuối, cần xử lý hợp đồng nguồn trước khi tin vào phép đếm.

### 3.2. Chọn phép biến đổi

Với khả năng sản phẩm hỗ trợ, có thể thiết kế:

| Metric khái niệm | Phép biến đổi | Ý nghĩa |
| --- | --- | --- |
| `derived.logs.checkout.requests` | Đếm log kết quả cuối khớp | Số bản ghi kết quả đã đi qua tập đầu vào |
| `derived.logs.checkout.duration` | Lấy trường số `duration_ms` để tạo phân bố phù hợp | Phân bố thời lượng của các bản ghi có giá trị hợp lệ |

Tên là ví dụ thiết kế. Cần xác nhận loại metric, tên cuối và những phép tổng hợp mà cấu hình thực tế cung cấp.

### 3.3. Chọn các chiều đích

Các chiều hữu ích có thể là service, môi trường, route chuẩn hóa và outcome. Khi tạo metric, việc chọn trường nào thành tag là một quyết định riêng, không phải mọi thuộc tính log đều cần được sao chép.

Không đưa `request_id` vào metric tags chỉ vì nó có trong log. Giữ nó ở log để tìm chi tiết khi cần.

### 3.4. Count logs không tự là count request duy nhất

Giả sử một request lỗi phát ba dòng `ERROR`. Một quy tắc đếm mọi log error sẽ cho ba, không phải một.

Tương tự, cơ chế retry chuyển tiếp có thể tạo bản ghi lặp tùy đường thu. Phép count không tự hiểu đây là cùng một kết quả nghiệp vụ. Nếu cần tính duy nhất theo một định danh, phải chọn phương pháp có khả năng đáp ứng và hiểu phạm vi của nó; không chỉ gắn ID vào tag rồi gọi kết quả là đã khử trùng.

## 4. Từ span đến metric: chọn đúng thao tác

Một request có thể tạo:

```text
Span xử lý request của checkout-api
├─ Span kiểm tra giỏ hàng
├─ Span gọi database
├─ Span gọi dịch vụ thanh toán
└─ Span ghi kết quả
```

Đếm mọi span của service có thể cho nhiều lần đếm cho một request. Nếu mục tiêu là request vào service, cần chọn đúng loại span đại diện cho thao tác vào đó theo instrumentation.

### 4.1. Trace root không luôn là request vào service đang quan tâm

Một trace phân tán có thể bắt đầu ở frontend rồi đi qua checkout. Root span của toàn trace có thể thuộc frontend, trong khi request vào checkout có span riêng.

Nếu muốn đo checkout, chọn theo ngữ nghĩa span của checkout, không mặc định mọi phép đếm phải chỉ lấy global root span.

### 4.2. Mô tả điều kiện bằng nghĩa trước cú pháp

Một ý định quy tắc có thể là:

```yaml
span_metric_intent:
  service: checkout-api
  env: lab
  operation_scope: inbound_checkout_request
  observation_unit: one_completed_inbound_operation
  aggregation: count_matching_ingested_spans
  dimensions:
    - service
    - env
    - normalized_route
    - outcome_when_defined
```

Đây không phải schema API Datadog. Để thực thi, cần chọn các trường, operation và thuộc tính thực sự có trên spans nguồn, rồi dùng cú pháp cùng khả năng tạo metric được hỗ trợ.

### 4.3. Lỗi trong span cần nghĩa thống nhất

Một child span lỗi có thể được ứng dụng retry và phục hồi. Đếm các child span lỗi trả lời số lần thao tác con thất bại, không tự là số request người dùng thất bại cuối cùng.

Nếu cần tỷ lệ lỗi request, tử số và mẫu số phải dùng cùng đơn vị span theo hợp đồng. Không lấy lỗi ở mọi child span chia số request vào rồi gọi đó là tỷ lệ request thất bại.

## 5. Tập tiếp nhận khác tập toàn bộ traffic

### 5.1. Ví dụ sampling làm lệch tỷ lệ

Giả sử nguồn có:

| Kết quả request | Tổng thực tế | Spans được tiếp nhận trong ví dụ |
| --- | --- | --- |
| Thành công | 9.900 | 990 |
| Lỗi | 100 | 100 |
| Tổng | 10.000 | 1.090 |

Tỷ lệ lỗi toàn bộ traffic là:

```text
100 / 10000 = 1%
```

Tỷ lệ lỗi trong tập tiếp nhận là:

```text
100 / 1090 ≈ 9,17%
```

Nếu quy tắc chỉ đếm tập spans tiếp nhận và xử lý chúng như mẫu đầy đủ, kết quả khoảng 9,17% không phải tỷ lệ lỗi toàn traffic.

Đây là ví dụ của chính sách chọn ưu tiên lỗi. Một cơ chế chọn request chậm cũng có thể làm phân bố latency của tập được giữ khác phân bố toàn bộ.

### 5.2. Không tự nhân mọi metric với một hệ số

Nếu mọi phần tử được chọn với cùng xác suất theo một cơ chế được hiểu rõ, có thể có những phương pháp ước lượng tương ứng. Nhưng sampling thực tế có thể phụ thuộc service, lỗi, độ trễ hoặc các điều kiện khác.

Không lấy một tỷ lệ cấu hình chung rồi nhân ngược mọi số log/span. Cần hiểu dữ liệu đầu vào và những khả năng trọng số mà đường tạo metric thực sự hỗ trợ.

### 5.3. Log filtering cũng tạo giới hạn tương tự

Nếu ứng dụng chỉ ghi lỗi, metric từ logs đó không có mẫu số của mọi request. Nếu log thành công được giảm bớt nhưng lỗi được giữ đầy đủ, tỷ lệ tính từ hai nhóm thô có thể bị lệch.

Một metric “số log lỗi được tiếp nhận” vẫn có thể hữu ích khi được đặt tên đúng. Vấn đề là gán cho nó một ý nghĩa toàn traffic mà nguồn không bảo đảm.

## 6. Tập tìm kiếm và tập tạo metric có thể khác nhau

Giả sử Datadog tiếp nhận các bản ghi phù hợp, tạo metric, rồi chỉ lập chỉ mục hoặc giữ một phần để tìm chi tiết. Khi so metric với Explorer, số kết quả có thể khác mà không phải một bên chắc chắn sai.

Cần hỏi:

| Câu hỏi | Lý do |
| --- | --- |
| Quy tắc tạo metric nhìn tập nào? | Xác định mẫu số thực sự |
| Explorer đang tìm tập nào? | Có thể chỉ là dữ liệu được giữ theo chính sách |
| Cửa sổ và timestamp có giống nhau không? | Dữ liệu đến muộn hoặc parse thời gian khác có thể làm lệch |
| Query và group by có tương đương không? | Một điều kiện nhỏ có thể thay tập quan sát |
| Các bản ghi hợp lệ cho phép số có đầy đủ không? | Count và distribution có thể dùng các tập con khác nhau |

Một giao diện xem nhanh hoặc live stream cũng có thể có cách hiển thị/chọn dữ liệu riêng. Không coi số bản ghi nhìn bằng mắt là bằng chứng đã bao phủ toàn bộ intake.

### Ví dụ với trường duration

Có 100 log kết quả khớp query, nhưng 5 log thiếu `duration_ms` hoặc có giá trị không đúng kiểu. Count log có thể phản ánh 100 bản ghi, còn metric phân bố thời lượng chỉ dùng tập có giá trị hợp lệ theo cơ chế tạo metric.

Sự chênh lệch cần được giải thích và theo dõi như chất lượng schema. Không điền 0 ms cho trường thiếu nếu nguồn chưa đo được.

## 7. Quy trình tạo một metric suy ra

### Bước 1: viết câu hỏi và đơn vị quan sát

Ví dụ: “Cần theo dõi số request checkout đã có kết quả trong tập logs được tiếp nhận ở production.”

Câu này nói rõ hơn “cần đếm request”, vì nó ghi giới hạn của nguồn.

### Bước 2: kiểm tra schema và tính lặp

Mở các bản ghi đại diện: thành công, lỗi, retry, dữ liệu thiếu và trường hợp bất đồng bộ. Xác nhận mốc phát, kiểu trường và số bản ghi mỗi thao tác.

### Bước 3: lập bản đồ tập đầu vào

Ghi mọi lớp có thể loại/lấy mẫu dữ liệu trước điểm tạo metric. Tách chúng khỏi chính sách indexing/retention ở sau điểm đó.

Không chỉ ghi “có sampling”; cần ghi sampling ở đâu, theo tiêu chí gì và ảnh hưởng nguồn nào.

### Bước 4: chọn query và phép biến đổi

Dùng điều kiện nhận diện sự kiện hoặc span có nghĩa. Với dữ liệu số, xác nhận trường numeric, đơn vị và cách xử lý thiếu/sai kiểu.

Các loại metric có thể tạo phụ thuộc tính năng. Không giả định một phép count logs có thể tự trở thành gauge trạng thái hoặc một mean có thể thay cho distribution.

### Bước 5: chọn tags đích

Chỉ giữ các chiều phục vụ phân nhóm. Chuẩn hóa route và nhóm lỗi, tránh nội dung tự do hoặc định danh mỗi request.

### Bước 6: kiểm tra dữ liệu mới

Tạo lượt thử hữu hạn, có thời gian và kỳ vọng logic. Xác nhận bản ghi nguồn đã qua điểm tạo metric, sau đó tìm metric mới trong Datadog.

Không mặc định một quy tắc mới sẽ tự backfill toàn bộ logs hoặc traces lịch sử đã lưu. Khả năng xử lý lịch sử nếu có cần được xác nhận riêng.

### Bước 7: đưa vào vận hành

Ghi chủ sở hữu, định nghĩa, giới hạn đầu vào, đối tượng sử dụng và cách kiểm tra khi nguồn đổi schema hoặc sampling.

## 8. Thiết kế một phép thử có thể đối chiếu

Giả sử ứng dụng lab tạo 10 request đã hoàn tất, trong đó 2 lỗi tổng hợp. Theo hợp đồng, mỗi request tạo một log kết quả và một span thao tác vào service.

Trước khi đối chiếu, xác nhận trong lab:

- Instrumentation thực sự tạo những bản ghi đó.
- Không có lớp lọc/lấy mẫu ngoài dự kiến ở trước intake.
- Query chỉ chọn đúng một đơn vị mỗi request.
- Thời gian và service/env thống nhất.

Sau đó kiểm tra:

| Lớp | Kỳ vọng cần xác nhận |
| --- | --- |
| Nguồn ứng dụng | 10 thao tác và 2 kết quả lỗi theo kịch bản |
| Logs nguồn | 10 log kết quả cuối, không nhập log retry trung gian vào phép đếm |
| Spans nguồn/được tiếp nhận | Đúng loại inbound span, theo tập đầu vào đã biết |
| Count metric | Phản ánh số bản ghi khớp theo cơ chế tạo metric |
| Distribution | Chỉ dùng những bản ghi có duration hợp lệ |
| Explorer | Diễn giải theo phạm vi lưu giữ/tìm kiếm, không mặc định phải bằng metric |

Các metric đếm có cách biểu diễn theo khoảng và tổng hợp. Khi so với số 10, dùng cửa sổ cùng phép count/rate phù hợp, tránh lấy một điểm tốc độ rồi so trực tiếp với tổng cả lượt.

Sau phép thử cơ bản, thay một điều có kiểm soát như bỏ một trường duration hoặc thêm log retry. Kiểm tra quy tắc vẫn có ý nghĩa và chênh lệch được giải thích.

## 9. Những câu hỏi metric suy ra chưa chắc trả lời được

### 9.1. Các request chưa hoàn tất

Một quy tắc chọn bản ghi completed không nhìn thấy request đang kẹt chưa phát log hoặc span kết thúc. Latency của các thao tác hoàn tất có thể chưa phản ánh những công việc đó.

Có thể cần tín hiệu trạng thái như số đang xử lý, queue depth hoặc tuổi công việc lâu nhất theo hợp đồng phù hợp.

### 9.2. Conversion của cùng một cohort

Số sự kiện bắt đầu và kết thúc trong cùng phút không tự mô tả tỷ lệ hoàn tất của cùng tập request. Một thao tác có thể bắt đầu ở phút trước và kết thúc ở phút sau.

Nếu cần quan hệ theo từng đối tượng hoặc cohort, dùng phương pháp và nguồn dữ liệu giữ được quan hệ đó. Metrics tổng hợp không tự khôi phục mọi liên kết từ dữ liệu đã rút gọn.

### 9.3. Tính duy nhất hoặc độ chính xác giao dịch

Một phép count bản ghi không tự là sổ cái giao dịch. Retry, bản sao, thiếu log và sampling đều cần được xem xét.

Nếu báo cáo cần đối chiếu từng giao dịch, phải có nguồn và thiết kế đáp ứng yêu cầu. Metric suy ra có thể hỗ trợ vận hành nhưng không tự thay thế dữ liệu giao dịch bền vững.

## 10. Quản lý cardinality và dữ liệu nhạy cảm

Các trường phong phú trong log/span dễ làm người thiết kế muốn đưa tất cả vào tags. Điều đó có thể tạo nhiều chuỗi và đưa thông tin chi tiết sang một dạng dữ liệu khác.

| Trường nguồn | Cách cân nhắc |
| --- | --- |
| Service, env, outcome | Thường hữu ích nếu tập giá trị và nghĩa ổn định |
| Route chuẩn hóa | Giúp nhóm endpoint thay vì mỗi URL riêng |
| Region | Chỉ dùng khi mô tả đúng nguồn |
| Request/trace/span ID | Giữ cho điều tra chi tiết, không cần thành tag mọi metric |
| Exception message hoặc payload tự do | Nên phân loại thành nhóm hữu hạn nếu cần metric |
| Email, token, thông tin cá nhân | Không chuyển sang tags chỉ để dễ lọc |

Tạo metric từ log không tự làm dữ liệu vô danh hoặc không nhạy cảm. Thông tin có thể còn trong tên/tag nếu chọn không phù hợp.

Đếm số trường không đủ để ước lượng sử dụng; cần xem số giá trị và tổ hợp thực tế. Theo dõi thay đổi sau khi thêm một chiều phân nhóm.

## 11. Chi phí và khả năng điều tra là hai mặt cần giữ cùng nhau

Tạo metric có thể giúp theo dõi xu hướng dài và cảnh báo mà không tìm từng bản ghi mỗi lần. Tuy nhiên:

- Metric không giữ đầy đủ nội dung log hoặc cấu trúc trace.
- Giảm khả năng tìm logs/traces có thể làm thiếu bằng chứng khi điều tra.
- Lọc dữ liệu trước intake có thể thay đổi metric suy ra.
- Thay chính sách indexing/retention có thể ảnh hưởng chi tiết tìm kiếm theo cách khác.
- Metric tạo thêm có cách ghi nhận sử dụng cần kiểm tra trong tài khoản.

Không xem đây là một phép thay thế toàn bộ logs/traces bằng metric. Chọn mức dữ liệu chi tiết đủ cho những cuộc điều tra cần thiết, đồng thời giữ metric có hợp đồng rõ.

## 12. Thay đổi quy tắc và schema

Một metric có thể bị đứt nghĩa khi:

- Ứng dụng đổi tên `event_name`.
- Duration chuyển từ mili giây sang giây.
- Tracer đổi operation hoặc ranh giới span.
- Sampling phía trước đổi tỷ lệ hoặc tiêu chí.
- Log kết quả cuối bắt đầu xuất hiện hai lần.
- Pipeline đổi cách parse service/env hoặc trường số.

Cần quản lý quy tắc cùng các nguồn phụ thuộc. Ghi thời điểm thay đổi và kiểm tra dữ liệu mới.

Nếu ý nghĩa metric đổi đáng kể, cân nhắc tên mới hoặc kế hoạch chuyển đổi để người đọc lịch sử nhận biết được. Đừng để cùng một đường biểu đồ trước/sau thay đổi trông như cùng định nghĩa khi tập đầu vào đã khác.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Đếm mọi log error như request lỗi | Nhiều dòng và retry làm phóng đại | Chọn sự kiện/đơn vị có hợp đồng |
| Đếm mọi span của service như request | Một request có nhiều span | Chọn đúng thao tác vào service hoặc đơn vị cần đo |
| Coi tập ingested là mọi traffic | Sai số do lọc/sampling trước intake | Lập bản đồ đầu vào và dùng nguồn thích hợp |
| Dùng số Explorer để phủ nhận metric ngay | Hai tập dữ liệu có thể khác | Đối chiếu điểm tạo, retention, query và thời gian |
| Chia lỗi child span cho số request vào | Tử số/mẫu số khác đơn vị | Giữ cùng đơn vị quan sát |
| Trường duration thiếu bị điền 0 | Phân bố thấp giả | Phân biệt thiếu/sai kiểu và giá trị đo hợp lệ |
| Mới tạo quy tắc rồi kỳ vọng có toàn bộ lịch sử | Hiểu sai khả năng backfill | Xác nhận thời điểm hiệu lực và dữ liệu mới |
| Gắn trace ID vào tags của metric | Cardinality cao | Giữ chi tiết ở trace/log |
| Thay sampling mà không xem metric phụ thuộc | Biểu đồ đổi nghĩa ngoài ý định | Quản lý thay đổi cùng quy tắc tạo metric |

## 14. Bài thực hành và tiêu chí hoàn thành

Chọn một nguồn logs hoặc spans có dữ liệu không nhạy cảm trong môi trường được phép:

1. Viết câu hỏi cùng đơn vị quan sát của metric muốn tạo.
2. Mô tả một request/công việc tạo bao nhiêu bản ghi và bản ghi nào được chọn.
3. Vẽ các điểm lọc/lấy mẫu, intake, tạo metric và lưu giữ để tìm chi tiết.
4. Xác nhận schema, trường số, đơn vị và timestamp.
5. Chọn query, phép biến đổi và tags đích theo khả năng hỗ trợ.
6. Tạo một lượt thử hữu hạn có số kết quả đã biết.
7. Đối chiếu dữ liệu nguồn, tập đầu vào quy tắc và metric mới.
8. Giải thích một khác biệt có thể có với số bản ghi trong Explorer.
9. Đánh giá ảnh hưởng của một thay đổi sampling hoặc thiếu trường.
10. Ghi chủ sở hữu, giới hạn, chi phí cần theo dõi và cách kiểm chứng khi schema đổi.

Kết quả đạt yêu cầu khi người học nói rõ metric phản ánh tập nào và tập đó khác toàn traffic hoặc tập tìm kiếm ở điểm nào. Tạo metrics từ logs/spans có giá trị khi tận dụng đúng ngữ cảnh đã có, nhưng độ tin cậy của kết luận luôn bắt đầu từ hợp đồng cùng tính đại diện của dữ liệu đầu vào.