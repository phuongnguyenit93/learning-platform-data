# Tìm kiếm span bằng Trace Explorer

Một trace có thể chứa nhiều service và nhiều loại thao tác. Khi cần tìm những lần checkout gọi phụ thuộc chậm hoặc những request của phiên bản mới có lỗi, đọc lần lượt mọi trace là không hiệu quả. Trace Explorer giúp chọn spans theo ngữ cảnh và thuộc tính, rồi mở đường thực thi liên quan để điều tra.

Điều quan trọng là biết đang tìm span nào và trong tập dữ liệu nào. Một span không tự tương đương một request, điều kiện của một query không tự là phép nối giữa hai spans, và danh sách kết quả không tự đại diện mọi traffic của service.

Bài học sử dụng service lab cùng các thuộc tính tổng hợp. Tên field, toán tử, phép phân tích và phạm vi dữ liệu cần được xác nhận trong triển khai Datadog thực tế.

## 1. Bắt đầu từ một câu hỏi tìm kiếm rõ

Các câu hỏi phù hợp:

- Những spans vào endpoint checkout nào chậm trong khoảng sự cố?
- Các lời gọi database nào ghi nhận lỗi ở service đang xét?
- Nhóm version hoặc region nào có các trường hợp đáng điều tra?
- Một trace cụ thể chứa thao tác và kết quả gì?

Câu “tìm mọi thứ có lỗi” thường quá rộng. Cần thêm service/env, thời gian và đơn vị thao tác để kết quả dễ đọc.

Một câu hỏi thiết kế tốt có thể là:

```text
Tìm spans xử lý request vào checkout ở production,
resource POST /checkout, trong khoảng đã xác định,
để xem các trường hợp lỗi và chậm của phiên bản mới.
```

Câu này chưa tự xác định tên operation hoặc các fields có trong dữ liệu. Phần đó cần được kiểm tra từ instrumentation.

## 2. Trace Explorer tìm dữ liệu của spans

```mermaid
flowchart LR
    I[Spans từ instrumentation] --> C[Thu thập và lựa chọn dữ liệu theo tuyến]
    C --> D[Tập spans khả dụng theo thời gian và chính sách]
    D --> Q[Query Trace Explorer]
    Q --> S[Spans hoặc kết quả phân tích phù hợp]
    S --> T[Mở trace để đọc quan hệ và timeline]
```

Danh sách có thể được trình bày theo những góc nhìn khác nhau của giao diện, nhưng cần luôn biết các điều kiện đang áp lên tập nào.

### 2.1. Một trace có nhiều spans

Một request checkout có thể tạo span vào service, span nghiệp vụ, ba lời gọi phụ thuộc và nhiều query. Đếm mọi span của service có thể lớn hơn số request.

Nếu muốn tìm request vào, chọn loại span đại diện request theo instrumentation. Không chỉ filter service rồi coi mọi kết quả là request.

### 2.2. Trace được hiển thị có thể chưa đầy đủ

Span thiếu có thể do instrumentation, propagation, lựa chọn dữ liệu, vận chuyển, thời gian lưu giữ hoặc quyền. Không thấy một thao tác chưa chứng minh nó không xảy ra.

Khi mở trace từ một span, kiểm tra thông tin về dữ liệu khả dụng và những quan hệ có thể thiếu thay vì mặc định cây là toàn bộ công việc thực tế.

## 3. Chọn đúng thời gian và tập dữ liệu

Trước query, ghi:

| Nội dung | Cần xác định |
| --- | --- |
| Organization/site | Nơi nguồn gửi dữ liệu |
| Environment | Lab/test/prod theo quy ước |
| Cửa sổ thời gian | Khoảng sự kiện và timezone |
| Phạm vi dữ liệu | Chế độ/tập spans đang được truy vấn theo giao diện |
| Quyền | Danh tính hiện tại có đọc đúng tập không? |
| Chính sách | Sampling, lựa chọn lưu giữ và giới hạn liên quan |

Một số khả năng quan sát spans mới tiếp nhận và khả năng tìm lịch sử có thể dùng các tập hoặc cửa sổ khác nhau. Không mặc định đổi cửa sổ sẽ tìm được mọi spans từng đi qua intake.

### 3.1. Dữ liệu tiếp nhận, dữ liệu giữ và toàn traffic

Spans có thể đã bị lấy mẫu trước intake; trong nền tảng cũng có lựa chọn giữ để tìm chi tiết. Các trạng thái này không nên được gọi chung là “toàn bộ trace data”.

Metric/thống kê APM có đường tạo riêng theo instrumentation và cấu hình. Count kết quả trong Explorer không tự thay thế throughput hoặc error rate của service.

### 3.2. Thời gian tương đối có thể thay đổi khi chạy lại

Query “15 phút gần nhất” ở hai thời điểm khác nhau không xem cùng một tập. Khi chia sẻ kết quả điều tra, ghi khoảng tuyệt đối với timezone hoặc cách mở lại đúng khoảng đó.

Dữ liệu đến muộn có thể xuất hiện sau lần query đầu. Ghi thời điểm quan sát và giới hạn nếu việc này ảnh hưởng kết luận.

## 4. Bắt đầu với service và env

Ví dụ:

```text
service:learning-checkout-api env:lab
```

Dùng một service có dữ liệu đã kiểm chứng trước khi thêm điều kiện sâu. Nếu query cơ bản rỗng, cần xác định nguồn có spans hay không, tên service/env thật và thời gian.

### 4.1. Tên service phải lấy từ span thực tế

Cùng một ứng dụng có thể bị đặt tên khác giữa các phiên bản hoặc tuyến instrumentation. Không thêm hàng loạt tên đoán để chữa một cấu hình chưa rõ.

Mở một span mẫu phù hợp khi có, đọc các trường và đối chiếu cấu hình tracer.

### 4.2. Env giúp tránh trộn traffic

Một lỗi tổng hợp ở lab có thể có message giống production. Filter env làm rõ quần thể điều tra.

Nếu metadata môi trường thiếu/mâu thuẫn, ghi vấn đề dữ liệu. Không coi bộ lọc hiển thị là một hàng rào quyền truy cập.

## 5. Thu hẹp bằng operation và resource

Service nhận diện ứng dụng; operation mô tả loại thao tác; resource phân biệt công việc trong loại đó.

Ví dụ resource HTTP:

```text
service:learning-checkout-api env:lab resource_name:"POST /demo/checkout"
```

`resource_name` phải khớp dữ liệu thực tế. Tên route được chuẩn hóa có thể khác ví dụ theo framework và tracer.

### 5.1. Operation giúp chọn đơn vị quan sát

Một query minh họa với operation đã được xác định:

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

`checkout.submit` ở đây là operation/span name mà lab được thiết kế để phát. Nếu instrumentation dùng tên khác, phải thay theo dữ liệu nhận được.

Không gắn tên operation tùy ý vào query rồi coi kết quả rỗng là bằng chứng custom span chưa chạy.

### 5.2. Resource name khác URL đầy đủ

`GET /orders/{order_id}` có thể là resource ổn định, trong khi URL cụ thể có mã đơn khác nhau. Dùng resource chuẩn hóa khi câu hỏi theo endpoint.

Nếu dữ liệu bị chia theo từng ID hoặc gộp mọi route, chất lượng resource cần được xem lại. Không giải quyết bằng việc export mọi URL/payload ra ngoài phạm vi điều tra.

### 5.3. Root toàn trace khác span request vào service

Global root có thể ở frontend. Request vào checkout có thể là một span có parent từ frontend.

Nếu mục tiêu là request của checkout, không mặc định phải chọn root toàn trace. Cần dùng loại span/operation phù hợp với ranh giới đó.

## 6. Lọc lỗi, duration và thuộc tính

### 6.1. Lỗi theo trạng thái được nhận diện

Một query bắt đầu có thể là:

```text
service:learning-checkout-api env:lab status:error
```

Status phải được instrumentation và đường xử lý nhận diện theo định nghĩa thực tế. Một outcome declined của nghiệp vụ không nhất thiết có cùng error flag với exception kỹ thuật.

Lỗi child span có thể được request retry/phục hồi. Query này chưa tự là tập request cuối cùng thất bại.

### 6.2. Duration theo field và đơn vị hỗ trợ

Trong trường hợp Trace Explorer hỗ trợ duration query theo cách đó, ví dụ:

```text
service:learning-checkout-api env:lab @duration:>1s
```

Cần xác nhận field chuẩn, khả năng dùng đơn vị và giá trị được hiển thị trong dữ liệu. Không dùng ngưỡng `1000` rồi đoán đó là milliseconds nếu field/API dùng đơn vị khác.

Một custom attribute `processing_ms` không tự là duration chuẩn. Nếu dùng nó để lọc, kiểm tra kiểu numeric và hợp đồng nguồn riêng.

### 6.3. Thuộc tính tùy chỉnh

Nếu span có attribute `checkout.outcome` được nhận diện đúng:

```text
service:learning-checkout-api env:lab @checkout.outcome:technical_error
```

Đây là cú pháp thuộc tính minh họa, khác với một số trường/tag chuẩn. Kiểm tra key chính xác sau mapping; tên trong code và tên cuối có thể khác theo schema.

### 6.4. Điều kiện có dấu cách hoặc ký tự đặc biệt

Quote giá trị theo cú pháp hỗ trợ, chẳng hạn resource có dấu cách. Khi thêm boolean hoặc wildcard, đọc query được tạo và kiểm tra một ví dụ biết trước.

Không dán regex của pipeline/Agent vào truy vấn tìm span rồi kỳ vọng nó có cùng semantics.

## 7. Các điều kiện cùng query thường phải đúng trên cùng span

Xét trace:

```text
Checkout inbound span:
  service = checkout-api
  outcome = success

Payment child span:
  service = payment-client hoặc ngữ cảnh theo tracer
  error = true

Checkout retry sau đó thành công
```

Nếu query span yêu cầu:

```text
service:checkout-api status:error
```

nó không tự có nghĩa “tìm mọi trace có checkout và có một span khác lỗi”. Điều kiện có thể chọn cùng một span theo mô hình query đang dùng.

### 7.1. Không coi span query là một join tùy ý

Muốn hỏi quan hệ giữa hai spans khác nhau, cần tính năng truy vấn trace/quan hệ tương ứng nếu được tài khoản và giao diện hỗ trợ. Không tự diễn giải phép AND của hai điều kiện span như một phép nối trên trace ID.

Khi chưa có khả năng đó, có thể bắt đầu từ tập span lỗi rồi mở trace để đọc service liên quan và kết quả cuối.

### 7.2. Một trace có nhiều kết quả khớp

Nếu trace có ba span dependency lỗi, query có thể cho nhiều spans liên quan đến cùng trace theo góc nhìn hiển thị. Count span không tự là số traces duy nhất.

Nếu cần distinct trace count, dùng phép phân tích hỗ trợ chính đại lượng đó và hiểu giới hạn của nó, không chỉ chia số spans cho một hệ số đoán.

## 8. Mở một kết quả để xác nhận ngữ cảnh

Đừng dừng ở dòng tóm tắt. Kiểm tra:

| Nội dung | Câu hỏi |
| --- | --- |
| Service/env/version | Có đúng workload cần điều tra? |
| Operation/resource | Có đúng đơn vị request/lời gọi/task? |
| Timestamp/duration | Có nằm trong triệu chứng và cùng đơn vị? |
| Parent | Quan hệ thực thi có hợp lý? |
| Error/outcome | Thao tác này lỗi hay kết quả cuối request lỗi? |
| Attributes/events | Có thông tin kiểm tra giả thuyết không? |
| Dữ liệu trace liên quan | Có phần nào thiếu hoặc chưa được instrument? |

Sau đó xem timeline. Duration của span cha có thể bao gồm con, và các con có thể chạy song song. Không cộng mọi kết quả query để suy latency một request.

Một span client dài cần được đọc theo ranh giới instrumentation: có thể gồm chờ kết nối, mạng, phía nhận hoặc retry tùy cách đo.

## 9. Sắp xếp và phân tích theo nhóm

Có thể dùng những khả năng giao diện hỗ trợ để chọn kết quả chậm, lỗi hoặc gần thời điểm quan tâm. Giới hạn hiển thị/số kết quả tải không tự là tổng dữ liệu.

### 9.1. Đừng chỉ đọc span chậm nhất

Chọn cả trường hợp chậm và trường hợp bình thường cùng resource để so cấu trúc. Một outlier hiếm chưa mô tả latency điển hình.

### 9.2. Nhóm theo các chiều ổn định

Version, region, route hoặc outcome có thể giúp kiểm tra phạm vi, nếu những tags/attributes đó có trên nguồn. Thiếu region không tự là một vùng mặc định.

Nếu phân tích duration bằng thống kê, hiểu tập được giữ và số mẫu. Không gọi percentile của tập ưu tiên giữ spans chậm là percentile toàn traffic ngoài bằng chứng.

### 9.3. Facet và numeric attributes

Một thuộc tính có thể có khả năng tìm mà không cần tạo mọi facet mới. Các panel/phân tích cụ thể có yêu cầu metadata riêng theo sản phẩm.

Chỉ tạo đối tượng phân tích có người dùng và mục đích rõ. Một ID mỗi request không cần thành chiều tổng quan cho mọi query hoặc metric downstream.

### 9.4. Group khác với đơn vị quan sát

Group by service không biến count spans thành count requests. Group by resource không tự loại mọi child span cùng resource hoặc bản ghi trùng.

Chọn unit trước rồi dùng group để phân loại tập đó.

## 10. Quy trình tìm spans của một sự cố

### Bước 1: lấy phạm vi từ triệu chứng

Metrics hoặc cảnh báo cho biết service, env và khoảng latency/lỗi tăng. Ghi những điều đó trước khi mở rộng tìm kiếm.

### Bước 2: query cơ bản

Tìm service/env cùng thời gian, xác nhận có dữ liệu đúng nguồn.

### Bước 3: chọn thao tác

Thêm operation/resource để chọn request vào hoặc loại lời gọi cần xem. Mở một span để xác nhận hợp đồng.

### Bước 4: thêm triệu chứng

Lọc duration, status hoặc outcome theo câu hỏi. Thêm từng điều kiện để biết điều kiện nào làm tập kết quả thay đổi.

### Bước 5: kiểm tra phạm vi

So version/region hoặc nhóm triển khai phù hợp, không chia sâu theo những thuộc tính không cần thiết.

### Bước 6: mở trace

Đọc parent–child, song song, retry và những khoảng chưa giải thích. Dùng logs tương quan khi có ngữ cảnh hợp lệ.

### Bước 7: đối chiếu quy mô

Dùng nguồn metrics/thống kê thích hợp để biết tình huống phổ biến đến đâu. Không lấy số kết quả đang nhìn để làm mẫu số toàn hệ thống.

### Bước 8: ghi kết luận và bước tiếp

Tách quan sát từ spans, giả thuyết và bằng chứng còn thiếu. Một tập timeout ở dependency chưa tự chứng minh mã server dependency là nguyên nhân duy nhất.

## 11. Ví dụ tìm timeout checkout

Giả sử lab có custom span `checkout.submit` và outcome đã được phát đúng.

### Query A: xác nhận đơn vị

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit"
```

Mở một span, kiểm tra parent là request lab và thời gian đúng.

### Query B: thu hẹp theo outcome

```text
service:learning-checkout-api env:lab operation_name:"checkout.submit" @checkout.outcome:technical_error
```

Kết quả nói về spans checkout.submit có outcome đó trong tập khả dụng. Nó chưa nói toàn bộ lỗi đều có cùng nguyên nhân.

### Query C: xem các thao tác chậm

Thêm duration theo khả năng query đã xác nhận. Một thao tác approved cũng có thể chậm do retry, nên có thể cần query riêng về latency mà không chỉ chọn technical_error.

### Đọc trace

Một child span payment lỗi nhưng parent success có thể cho thấy phục hồi. Một parent technical_error có thể liên quan một nhánh khác. Đọc logs/error details được phép thay vì suy từ một tag duy nhất.

### Xác nhận sau thay đổi

Tạo request mới và tìm trong khoảng sau thay đổi. Nếu query lỗi rỗng, cần biết traffic vẫn có, source còn hoạt động và dữ liệu không bị đổi policy/tag trước khi gọi là phục hồi.

## 12. Khi query không có kết quả

Kiểm tra theo ranh giới:

1. Đúng organization/site không?
2. Có source spans trong khoảng đó không?
3. Service/env có đúng giá trị thật không?
4. Cửa sổ/dataset/chế độ tìm có bao phủ không?
5. Operation/resource có tên như query không?
6. Attribute có tồn tại ở cùng span và đúng kiểu không?
7. Có quote, boolean hoặc unit không phù hợp không?
8. Sampling/retention hoặc quyền có làm tập không khả dụng không?
9. Trace/spans có đến muộn hoặc propagation đứt không?

### Thu hẹp lỗi query bằng từng điều kiện

Bỏ lần lượt điều kiện mới thêm để xem bộ lọc nào khác kỳ vọng. Không xóa toàn bộ filter rồi đọc kết quả của mọi môi trường như thể đã sửa được câu hỏi ban đầu.

Nếu field nằm ở child span, tìm theo child hoặc dùng khả năng quan hệ hỗ trợ; đừng gắn thêm giá trị giả lên span cha để làm query khớp.

## 13. Lưu và chia sẻ điều tra

Một ghi chép có thể gồm:

```text
Câu hỏi và đơn vị span cần tìm
Organization, service/env và thời gian tuyệt đối
Phạm vi dữ liệu/chính sách liên quan
Query cơ bản và điều kiện thêm
Một số spans/traces đại diện được phép tham chiếu
Thuộc tính và quan hệ đã kiểm chứng
Giới hạn sampling, dữ liệu thiếu hoặc quyền
Nguồn metrics dùng đánh giá quy mô
Giả thuyết và bước kiểm tra tiếp theo
```

Nếu lưu view/query bằng khả năng giao diện, kiểm tra nó giữ những điều kiện nào và thời gian có tương đối không. Một link mở cho người khác có thể chịu quyền khác, không bảo đảm mọi người thấy cùng dữ liệu.

Không xuất nhiều payload hoặc metadata ngoài phạm vi chỉ để đính kèm một ví dụ. Giữ bằng chứng tối thiểu đủ để người đọc hiểu kết luận.

## 14. Chi phí và chất lượng truy vấn

Filter có mục đích và chiều phân nhóm ổn định giúp giảm lượng dữ liệu người dùng phải đọc. Tuy nhiên, việc bớt group hoặc chỉ hiển thị Top N không tự giảm lượng spans đã thu hoặc sử dụng được ghi nhận.

Không thêm high-cardinality attributes hoặc nội dung nhạy cảm chỉ để có nhiều cách tìm hơn. Thiết kế instrumentation theo câu hỏi vận hành, kiểm tra chính sách tìm/lưu giữ và nguồn số liệu.

Khi đổi service name, resource mapping, outcome hoặc tracer version, chạy lại query quan trọng. Một kết quả rỗng có thể do schema đổi chứ không phải hệ thống hết lỗi.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mọi span của service được gọi là request | Count sai đơn vị | Chọn operation/resource và ranh giới đúng |
| Query AND được hiểu là quan hệ giữa hai spans | Tập kết quả không như ý định | Hiểu phạm vi cùng span và khả năng truy vấn trace riêng |
| Global root được coi là request vào mọi service | Bỏ sót downstream request | Phân biệt local entry và root toàn trace |
| Count Explorer được dùng làm throughput | Sai do tập lựa chọn và nhiều spans | Dùng nguồn thống kê có hợp đồng phù hợp |
| Đơn vị duration bị đoán | Lọc sai ngưỡng | Xem field chuẩn và unit hỗ trợ |
| Chỉ nhìn dòng đầu | Bỏ ngữ cảnh parent/retry | Mở trace và đối chiếu |
| Không thấy được coi là chưa xảy ra | Bỏ sampling/quyền/retention | Kiểm tra từng ranh giới |
| Lưu query nhưng không ghi thời gian/dataset | Không tái hiện kết quả | Hồ sơ điều tra đầy đủ phạm vi |
| Đổi tag để query đẹp hơn | Làm sai nguồn dữ liệu | Sửa hợp đồng/instrumentation theo ý nghĩa |

## 16. Bài thực hành tìm spans có mục đích

Trong môi trường lab hoặc dữ liệu được phép:

1. Viết một câu hỏi và đơn vị span muốn tìm.
2. Chọn service/env cùng khoảng thời gian có dữ liệu.
3. Tìm query cơ bản rồi xác nhận field trên span mẫu.
4. Thêm operation/resource phù hợp.
5. Thêm status, duration hoặc thuộc tính numeric/categorical theo khả năng hỗ trợ.
6. Chỉ ra những điều kiện phải cùng nằm trên một span.
7. Mở trace để kiểm tra parent, retry, song song và kết quả cuối.
8. Giải thích count spans khác count traces/requests ở đâu.
9. Thử một query rỗng có chủ đích và phân loại nguyên nhân bằng cách thêm/bớt từng điều kiện.
10. Ghi query, thời gian, dữ liệu đại diện và giới hạn của kết luận.

Bài học hoàn tất khi người học biến một câu hỏi vận hành thành tập spans rõ nghĩa và kiểm tra được kết quả trong trace. Trace Explorer giúp thu hẹp dữ liệu APM hiệu quả khi phạm vi, cú pháp, đơn vị và tập đầu vào được hiểu cùng nhau, thay vì chỉ tìm các dòng có giá trị trông giống triệu chứng.