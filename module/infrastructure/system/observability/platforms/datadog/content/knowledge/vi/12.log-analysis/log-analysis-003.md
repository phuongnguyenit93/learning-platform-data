# Sử dụng facet và measure đúng mục đích

Logs có nhiều thuộc tính: service, route, status code, thời lượng, kích thước phản hồi hoặc định danh thao tác. Không phải mọi trường có số đều nên được tính trung bình, và không phải mọi trường xuất hiện trong log đều cần được đưa thành một nhóm lọc nổi bật.

Trong Datadog, facet giúp làm việc với các chiều phân loại; measure giúp phân tích đại lượng số có ý nghĩa cùng kiểu và đơn vị phù hợp. Chọn đúng làm cho việc lọc, group by và tổng hợp dễ hiểu hơn. Chọn sai có thể tạo một biểu đồ hợp lệ về số học nhưng không giúp quyết định vận hành.

Bài học dùng logs HTTP tổng hợp để giải thích sự khác nhau và cách kiểm chứng dữ liệu trước khi tạo đối tượng phân tích.

## 1. Facet và measure trả lời câu hỏi nào?

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Facet | Bản ghi thuộc nhóm hoặc giá trị nào? | Service, môi trường, route, outcome, status code |
| Measure | Đại lượng số lớn/nhỏ ra sao và tổng hợp thế nào? | Duration, payload size, số item được xử lý |

Một facet có thể dựa trên giá trị dạng số nhưng được dùng theo nghĩa phân loại. HTTP status 200 và 503 là ví dụ: việc nhóm theo mã có ý nghĩa, trong khi trung bình mã 351,5 không mô tả sức khỏe request một cách hữu ích.

Measure cần đại lượng có phép toán phù hợp. `duration_ms=1200` có thể dùng để xem thời lượng trung bình, max hoặc phân vị theo khả năng phân tích được hỗ trợ.

### 1.1. Ba lớp cần tách riêng

```text
Thuộc tính được parse trong log
  → metadata phân tích như facet/measure
  → query, group by và phép tổng hợp
```

Tạo facet không tự trích xuất một trường còn nằm trong message. Tạo measure cũng không tự làm mọi giá trị string trở thành một đại lượng số đúng đơn vị.

### 1.2. Không phải mọi tìm kiếm đều cần tạo facet mới

Nhiều thuộc tính đã được parse có thể được tìm bằng cú pháp thuộc tính phù hợp mà không cần tạo facet chỉ để chúng tồn tại. Các bộ lọc, panel hoặc phép phân tích cụ thể có thể sử dụng metadata facet/measure theo khả năng sản phẩm.

Chọn đối tượng phân tích theo nhu cầu sử dụng, không tạo một facet cho mọi field vì log có nhiều trường.

## 2. Bộ dữ liệu minh họa

Giả sử có bốn log request kết thúc, mỗi request đúng một bản ghi theo hợp đồng:

| Bản ghi | Service | Route | HTTP status | Duration | Payload size |
| --- | --- | --- | --- | --- | --- |
| L1 | `checkout-api` | `/checkout` | 200 | 100 ms | 500 byte |
| L2 | `checkout-api` | `/checkout` | 503 | 1.200 ms | 300 byte |
| L3 | `inventory-api` | `/inventory` | 200 | 80 ms | 400 byte |
| L4 | `checkout-api` | `/checkout` | 200 | 200 ms | 800 byte |

Một log JSON có thể như:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "event_name": "http_request_completed",
  "http": {
    "route": "/checkout",
    "status_code": 503
  },
  "duration_ms": 1200,
  "payload_size_bytes": 300,
  "request_id": "lab-demo-002",
  "message": "Synthetic request completed"
}
```

Đây là dữ liệu tổng hợp. Pipeline cần parse nội dung, nhận diện service/env cùng kiểu numeric trước khi kết quả phân tích có nghĩa như bảng.

### Chọn vai trò cho các trường

| Trường | Vai trò phù hợp trong ví dụ | Lý do |
| --- | --- | --- |
| Service | Chiều phân loại | Nhóm theo ứng dụng |
| Env | Chiều phân loại | Tách lab/test/prod |
| `http.route` | Facet nếu cần dùng thường xuyên | So các loại endpoint |
| `http.status_code` | Facet/phân loại | Nhóm kết quả HTTP |
| `duration_ms` | Measure | Có đơn vị thời gian và phép thống kê có nghĩa |
| `payload_size_bytes` | Measure | Có đơn vị kích thước và có thể tổng hợp theo câu hỏi |
| `request_id` | Thuộc tính chi tiết để tìm thao tác | Không mặc định cần một facet tổng quan cho mọi ID |

## 3. Dùng facet để chọn và chia nhóm

### 3.1. Lọc một giá trị

Với các trường đã nhận diện, truy vấn ví dụ:

```text
service:checkout-api env:lab
```

Một thuộc tính tùy chỉnh/nested có thể được lọc bằng cú pháp tương ứng:

```text
service:checkout-api env:lab @http.status_code:503
```

Service và env trong ví dụ là ngữ cảnh được nhận diện phù hợp; `http.status_code` là thuộc tính đang dùng. Kiểm tra kiểu field thật thay vì suy từ hình thức JSON tại nguồn.

### 3.2. Group by theo một chiều

Nếu nhóm count logs theo service trong bộ dữ liệu:

```text
checkout-api: 3 bản ghi
inventory-api: 1 bản ghi
```

Nhóm theo HTTP status:

```text
200: 3 bản ghi
503: 1 bản ghi
```

Facet giúp người dùng chọn những nhóm này trong các khả năng phân tích được hỗ trợ.

### 3.3. Nhiều chiều tạo những tổ hợp thực sự có

Nhóm theo service và HTTP status cho:

| Service | Status | Count logs |
| --- | --- | --- |
| `checkout-api` | 200 | 2 |
| `checkout-api` | 503 | 1 |
| `inventory-api` | 200 | 1 |

Không có log inventory status 503 trong tập minh họa. Cần phân biệt không có bản ghi khớp với một nguồn đã gửi giá trị trạng thái bằng 0; logs là bản ghi sự kiện, không tự là gauge.

### 3.4. Facet không thay định nghĩa đơn vị quan sát

Count ở đây bằng count request chỉ vì hợp đồng nói mỗi request kết thúc tạo một log được chọn. Nếu một request phát ba dòng lỗi, count các dòng đó là count logs.

Khi muốn tỷ lệ lỗi request, cần chọn đúng loại sự kiện hoặc phương pháp tương ứng. Facet theo status không tự khử trùng request.

## 4. Dùng measure để phân tích giá trị số

### 4.1. Thời lượng

Với các log checkout trong bảng:

```text
Duration: 100, 1200, 200 ms
Average = (100 + 1200 + 200) / 3 = 500 ms
Max = 1200 ms
Min = 100 ms
```

Các phép thống kê hỗ trợ, gồm percentile khi có, phải được tính trên tập dữ liệu đang truy vấn. Không mặc định đây là phân bố của mọi request nếu nguồn logs bị lọc/lấy mẫu hoặc chỉ giữ một phần.

### 4.2. Kích thước

Tổng payload của ba log checkout là:

```text
500 + 300 + 800 = 1600 byte
```

Phép sum có ý nghĩa nếu mỗi bản ghi đại diện một payload riêng theo hợp đồng. Nếu cùng payload được ghi ở nhiều bước hoặc có bản ghi lặp, sum sẽ đếm nhiều lần.

### 4.3. Không phải mọi phép toán đều có ích

- Average duration giúp hiểu mức trung bình của những quan sát được chọn.
- Sum duration là tổng thời lượng của các thao tác được ghi, không tự là thời gian thực trôi qua của hệ thống vì chúng có thể chạy song song.
- Max payload là kích thước lớn nhất trong tập, không phải tổng dữ liệu.
- Average HTTP status không phải một tỷ lệ lỗi có mẫu số rõ.

Chọn measure không có nghĩa mọi phép tổng hợp của nó đều phù hợp mọi câu hỏi.

## 5. Kiểu dữ liệu là điều kiện đầu vào

### 5.1. Numeric khác string chứa số

Các biểu diễn:

```json
{"duration_ms": 1200}
```

và:

```json
{"duration_ms": "1200 ms"}
```

không có cùng kiểu. Trường thứ hai cần parse số và xác định đơn vị bằng cơ chế phù hợp trước khi phân tích numeric.

Một field vừa nhận số, vừa nhận string như `unknown` làm hợp đồng không ổn định. Không dùng 0 thay mọi giá trị lỗi để có thể tạo measure.

### 5.2. Boolean và mã định danh

`true`/`false` mô tả trạng thái, không tự là một số lượng. Một ID gồm chữ số cũng không trở thành đại lượng cần average.

Ví dụ `customer_ref="00123"` nên giữ danh tính đúng theo schema. Chuyển thành số 123 có thể làm mất thông tin và không giúp phép phân tích của bài.

### 5.3. Giữ cùng schema giữa nguồn

Nếu hai phiên bản ứng dụng dùng cùng field nhưng khác kiểu hoặc đơn vị, một measure chung có thể trộn dữ liệu không tương thích. Kiểm tra trước khi thay schema hoặc đưa nguồn mới vào cùng pipeline.

## 6. Đơn vị của measure

Measure có thể được khai báo đơn vị theo khả năng sản phẩm, ví dụ thời gian hoặc kích thước. Đơn vị giúp hiển thị và các thao tác theo đơn vị được hỗ trợ có nghĩa rõ.

### 6.1. Khai báo đúng đơn vị nguồn

Nếu nguồn gửi `duration_ms=1200` và measure được định nghĩa là milliseconds, một giao diện có thể hiển thị giá trị tương đương 1,2 giây theo cách định dạng hỗ trợ.

Điều đó khác với việc nguồn gửi 1,2 giây nhưng field vẫn được khai báo milliseconds. Một nhãn đơn vị không tự sửa một tập số đã trộn nhiều đơn vị.

### 6.2. Đổi đơn vị cần kiểm tra dữ liệu và query

Khi đổi từ milliseconds sang seconds tại nguồn, cần kế hoạch cho field, pipeline, measure và đối tượng phụ thuộc. Dữ liệu cũ có thể còn cùng tên nhưng giá trị theo quy ước trước.

Cân nhắc field mới khi ý nghĩa biểu diễn thay đổi không tương thích. Ghi thời điểm chuyển đổi để người đọc lịch sử không nhầm một mức giảm hệ số 1000 là cải thiện hiệu năng.

### 6.3. Tìm theo ngưỡng numeric

Sau khi field numeric và khả năng measure/filter đã được xác nhận, một điều kiện minh họa có thể là:

```text
service:checkout-api env:lab @duration_ms:>1000
```

Nó chọn các bản ghi có duration lớn hơn ngưỡng theo đơn vị nguồn của field trong ví dụ. Với cú pháp ngưỡng kèm đơn vị nếu sản phẩm hỗ trợ, cần dùng đúng metadata và kiểm chứng giá trị.

Đừng suy mọi field tên duration đều có cùng đơn vị hoặc cùng khả năng numeric filter.

## 7. Lọc trước khi thống kê thay đổi câu hỏi

Nếu query chọn:

```text
@duration_ms:>1000
```

rồi lấy average duration, kết quả là trung bình **trong nhóm đã chậm hơn ngưỡng**, không phải trung bình mọi request.

Tương tự, chọn status 503 rồi tính payload size chỉ mô tả các bản ghi 503.

```mermaid
flowchart LR
    A[Tập logs có thể truy vấn] --> F[Filter service, thời gian và điều kiện]
    F --> G[Group by facet]
    G --> M[Áp dụng thống kê measure]
    M --> R[Kết quả cho tập đã chọn]
```

Khi kết quả khác dashboard khác, so các filter trước khi kết luận measure sai. Một bộ lọc được thêm để chẩn đoán có thể vẫn còn khi người dùng quay lại xem tổng quan.

## 8. Count logs và số mẫu measure có thể khác

Giả sử thêm một log checkout hoàn tất nhưng thiếu `duration_ms`. Khi đó:

```text
Count logs checkout = 4
Số quan sát duration hợp lệ = 3 theo cơ chế phân tích tương ứng
```

Average duration từ ba giá trị hợp lệ không tự mô tả đầy đủ bốn request. Cần ghi độ bao phủ và xử lý thiếu dữ liệu tại nguồn/pipeline.

Một số trường hợp cần kiểm tra:

| Tình huống | Hướng xử lý |
| --- | --- |
| Không có duration vì không đo | Giữ thiếu rõ ràng, không tự điền 0 |
| Giá trị là string sai schema | Parse/chuẩn hóa hoặc sửa nguồn |
| Giá trị âm bất hợp lệ theo hợp đồng | Phát hiện lỗi dữ liệu |
| Có logs bị lấy mẫu | Nêu tập đầu vào và giới hạn tính đại diện |
| Có bản ghi lặp | Kiểm tra nguồn/forwarding và ý nghĩa phép sum/count |

Đừng chỉ xem một measure đã có giá trị rồi bỏ qua những log không đóng góp được vào nó.

## 9. Tập dữ liệu nào đang được phân tích?

Measure trong Explorer phân tích dữ liệu thuộc phạm vi query và khả năng truy cập/lưu giữ đang dùng. Nó không tự là mọi logs từng được ứng dụng tạo.

Các điểm cần biết:

- Dữ liệu có bị lọc trước intake không?
- Tập được giữ/tìm kiếm có khác tập tiếp nhận không?
- Có chính sách lựa chọn/sampling ảnh hưởng những bản ghi còn thấy không?
- Query có đang chọn đúng thời gian chính thức không?
- Dataset/index hoặc quyền có giới hạn phạm vi không?
- Có giới hạn hiển thị/truy vấn cần đọc không?

Một p95 từ logs được ưu tiên giữ lỗi hoặc request chậm không nên được gọi là p95 toàn traffic nếu chưa có cơ sở về mẫu.

## 10. So sánh nhóm cần trọng số đúng

Với bảng đầu bài:

```text
Average checkout = 500 ms từ 3 bản ghi
Average inventory = 80 ms từ 1 bản ghi
```

Trung bình hai nhóm là 290 ms. Trung bình trên mọi bản ghi là:

```text
(100 + 1200 + 80 + 200) / 4 = 395 ms
```

Các phép tính trả lời hai câu khác nhau: trung bình nhóm với trọng số bằng nhau và trung bình quan sát.

Facet giúp chia nhóm; measure giúp thống kê. Chúng không tự làm trung bình của các nhóm trở thành trung bình toàn bộ.

Percentile cũng không cộng gộp bằng trung bình các percentile. Nếu cần thống kê của tập gộp, dùng khả năng tính trực tiếp trên tập phù hợp và hiểu cấu trúc/tính đại diện của nguồn.

## 11. Cardinality và lựa chọn facet

Một facet có nhiều giá trị không phải lúc nào cũng vô dụng, nhưng nó có thể làm nhóm kết quả lớn, panel khó đọc và phép phân tích kém tập trung.

| Trường | Nhu cầu thường gặp |
| --- | --- |
| Service/env/outcome | Phân loại ổn định, dùng rộng |
| Route chuẩn hóa | So hành vi endpoint |
| Nhóm lỗi hữu hạn | Tổng hợp nguyên nhân/điều kiện |
| Request ID | Tìm một thao tác cụ thể |
| Message tự do | Đọc ngữ cảnh, không phải một danh mục ổn định |
| Full URL có mã riêng | Cần chuẩn hóa nếu mục tiêu là nhóm route |

Không cần đưa mọi ID vào panel facet tổng quan chỉ vì có thể tìm theo nó. Cân nhắc người dùng, tần suất và phép phân tích cần có.

Cardinality của logs/facets không nên được quy đổi máy móc thành số custom metrics. Nếu sau đó tạo metrics từ logs với những trường đó làm tags, số tổ hợp metric là một quyết định downstream riêng cần đánh giá.

## 12. Tạo facet hoặc measure có kiểm chứng

### Bước 1: xem bản ghi đại diện

Mở một log mới thuộc đúng service/env. Kiểm tra field đã được parse, tên đầy đủ, kiểu và các giá trị thực tế.

### Bước 2: viết câu hỏi

Ví dụ:

```text
Facet route: muốn chia count/errors theo loại endpoint.
Measure duration_ms: muốn so thời lượng numeric trong tập request đã chọn.
```

### Bước 3: chọn loại theo nghĩa

Mã HTTP là nhóm kết quả dù có dạng số. Duration là đại lượng. Request ID là định danh chi tiết, không phải thước đo.

### Bước 4: cấu hình theo khả năng giao diện

Chọn field path, tên hiển thị, kiểu và đơn vị phù hợp khi được hỗ trợ. Không đổi tên field nguồn chỉ để làm tên hiển thị đẹp nếu không có nhu cầu schema.

### Bước 5: kiểm tra bằng số biết trước

Dùng bốn log tổng hợp, group count theo service/status và tính average/sum phù hợp. Đối chiếu một nhóm bằng tay.

### Bước 6: kiểm tra dữ liệu thiếu và biến thể

Thêm trường thiếu hoặc sai kiểu trong lab, xem nó ảnh hưởng count và số mẫu measure ra sao. Ghi giới hạn thay vì cố làm mọi dòng thành một số.

### Bước 7: ghi hợp đồng và đối tượng phụ thuộc

Nếu field dùng trong dashboard hoặc monitor, có chủ sở hữu cho schema, measure unit cùng các query đó.

## 13. Facet/measure không thay quyền hoặc chính sách dữ liệu

Ẩn một facet khỏi panel hoặc chọn một giá trị không tự hạn chế người dùng truy vấn dữ liệu ngoài phạm vi đó. Phân quyền phải được thực thi bằng cơ chế phù hợp.

Tạo facet/measure cũng không tự khôi phục một field chưa từng được phát hoặc một log không còn trong tập dữ liệu truy vấn. Cần phân biệt cấu hình phân tích với thu thập, parsing và lưu giữ.

Khi chia sẻ kết quả, giữ query, thời gian, dataset/phạm vi và đơn vị. Không xuất toàn bộ logs ngoài câu hỏi chỉ để cung cấp một bảng thống kê nhỏ.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tạo facet để hy vọng parse message | Field vẫn chưa được trích xuất | Sửa nguồn/pipeline trước |
| Xem mọi trường số là measure | Có phép avg/sum không có nghĩa | Chọn theo vai trò dữ liệu |
| Dùng average status code | Không tạo tỷ lệ lỗi đúng mẫu số | Group/count kết quả theo hợp đồng |
| Duration string lẫn numeric | Measure thiếu mẫu hoặc lỗi dữ liệu | Schema và parse ổn định |
| Nhầm đơn vị | Kết quả lệch hệ số | Khai báo đơn vị nguồn và kiểm chứng |
| Lọc chỉ request chậm rồi gọi average toàn bộ | Đổi tập đầu vào mà không nhận biết | Đặt tên và ghi filter rõ |
| Count logs được gọi là count request | Retry/nhiều dòng làm đếm sai | Chọn đơn vị sự kiện phù hợp |
| Thiếu duration bị điền 0 | Average thấp giả | Phân biệt thiếu và giá trị đo 0 |
| Trung bình các nhóm không có trọng số | So sánh tổng thể sai | Tính trên tập hoặc dùng trọng số đúng |
| Mọi ID đều thành facet tổng quan | Nhiều nhóm khó sử dụng | Chọn theo câu hỏi, giữ chi tiết để tìm riêng |

## 15. Bài thực hành chọn facet và measure

Trong môi trường lab hoặc một tập dữ liệu được phép:

1. Chọn sáu field gồm danh tính, kết quả và đại lượng số.
2. Phân loại field nào cần facet, measure hoặc chỉ dùng tìm chi tiết.
3. Xác nhận các field đã parse và có kiểu đúng.
4. Tạo đối tượng phân tích theo khả năng sản phẩm.
5. Group count logs theo một facet.
6. Tính average/max hoặc sum của một measure có ý nghĩa.
7. Đối chiếu kết quả với một tập nhỏ biết trước.
8. Thêm hoặc tìm trường hợp thiếu/sai kiểu, ghi ảnh hưởng số mẫu.
9. Giải thích đơn vị và phạm vi filter của kết quả.
10. Nêu một phép tổng hợp không nên dùng dù số học thực hiện được.

Bài học hoàn tất khi người học chọn facet để phân loại và measure để định lượng theo hợp đồng nguồn, rồi giải thích được tập dữ liệu đang được tính. Cách dùng này giúp Datadog chuyển logs có cấu trúc thành những phân tích rõ nghĩa để điều tra và vận hành hệ thống.