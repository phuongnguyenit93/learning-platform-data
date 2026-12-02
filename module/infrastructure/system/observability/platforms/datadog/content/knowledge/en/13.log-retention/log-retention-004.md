# Đánh giá Standard Indexing và Flex Logs theo workload

Không phải mọi nhóm logs được đọc với cùng tần suất. Logs cần cho phản ứng sự cố tức thời có cách sử dụng khác những bản ghi chi tiết chỉ được tra khi điều tra một tình huống cũ. Chọn lớp lưu và truy vấn cần bắt đầu từ workload sử dụng dữ liệu, không chỉ từ khối lượng logs.

Trong Datadog, Standard Indexing và Flex Logs phục vụ các mô hình sử dụng có trọng tâm khác nhau. Standard Indexing là lựa chọn cần đánh giá cho dữ liệu thường xuyên được tìm kiếm và dùng trong quy trình vận hành nhanh. Flex Logs tách cách quản lý lưu trữ và năng lực truy vấn, giúp đánh giá những tập dữ liệu cần giữ và phân tích theo một mô hình sử dụng khác.

Lựa chọn cụ thể phụ thuộc tính năng tài khoản, cấu hình, dữ liệu và yêu cầu. Bài học đưa ra cách đánh giá có bằng chứng, tránh giả định Flex là archive hoặc hai lớp hỗ trợ mọi phép phân tích và cảnh báo như nhau.

## 1. Workload ở đây là gì?

Workload không chỉ là service phát log. Nó là cách con người và hệ thống sử dụng một tập dữ liệu:

```text
Tập logs nào
  + được hỏi câu gì
  + bao lâu một lần
  + trong cửa sổ bao rộng
  + phải có kết quả nhanh đến đâu
  + dùng tính năng nào
```

Cùng logs checkout có thể phục vụ:

- Người trực xem lỗi trong vài phút gần nhất.
- Kỹ sư tìm một request cụ thể của hôm trước.
- Nhóm phân tích xem nhóm lỗi trên một khoảng dài hơn.
- Một monitor đánh giá điều kiện định kỳ.
- Một cuộc điều tra thưa nhưng có nhiều query cùng lúc.

Một cấu hình phù hợp cho câu hỏi đầu chưa chắc tối ưu cho mọi câu hỏi còn lại.

## 2. Hai mô hình cần được hiểu đúng

### 2.1. Standard Indexing

Standard Indexing phục vụ tập logs được chọn vào lớp indexing tương ứng để tìm kiếm và sử dụng theo các khả năng sản phẩm hỗ trợ. Cần hiểu rule chọn, retention, quyền và những đối tượng đang phụ thuộc vào tập đó.

Khi dữ liệu được dùng thường xuyên, yêu cầu phản ứng nhanh và tích hợp chặt với quy trình vận hành, đây là một phương án cần đánh giá trực tiếp bằng các query thực tế.

Không suy mọi log được intake đều tự vào Standard Indexing. Bộ lọc, exclusion, giới hạn và cách routing có thể làm tập dữ liệu khác nhau.

### 2.2. Flex Logs

Flex Logs cung cấp mô hình lưu dữ liệu và sử dụng năng lực tính cho truy vấn theo khả năng được hỗ trợ. Việc đánh giá cần xem cả lượng giữ và cách người dùng phát query, thay vì chỉ số logs tiếp nhận.

Một tập dữ liệu giữ lâu nhưng truy vấn theo từng đợt có thể có hồ sơ sử dụng khác tập được dashboard và nhiều người mở liên tục.

Cần kiểm tra loại truy vấn, phạm vi dữ liệu, tài nguyên truy vấn, tính đồng thời và các khả năng được tài khoản cung cấp. Không mặc định mọi thao tác chạy trên Standard đều có cùng semantics hoặc mức đáp ứng trên Flex.

### 2.3. Flex Logs khác archive

Archive thường là đường ghi logs vào nơi lưu trữ và có thể cần quy trình khôi phục/phân tích riêng trước khi sử dụng theo mục đích.

Flex Logs là một lớp dữ liệu có khả năng truy vấn theo cơ chế Flex được cấu hình. Không gọi nó là một bucket archive hay mặc định mọi truy vấn đều phải qua cùng quy trình rehydration.

Ngược lại, có archive không tự làm dữ liệu trở thành Flex Logs. Hai khả năng cần được thiết kế và kiểm chứng riêng.

## 3. So sánh theo tiêu chí sử dụng

| Tiêu chí | Standard Indexing cần được đánh giá thế nào? | Flex Logs cần được đánh giá thế nào? |
| --- | --- | --- |
| Tần suất query | Phù hợp quy trình đọc thường xuyên đến mức nào? | Mô hình query theo đợt hoặc thưa ảnh hưởng sử dụng ra sao? |
| Độ gấp | Query vận hành có đạt thời gian cần phản ứng không? | Có đáp ứng thời gian điều tra chấp nhận được không? |
| Retention | Tập logs cần tìm thường xuyên phải giữ bao lâu? | Có lợi ích khi giữ dữ liệu cho những câu hỏi xa hơn không? |
| Phạm vi query | Filter, group và phép tính đại diện chạy thế nào? | Cửa sổ rộng, nhiều nhóm và compute truy vấn hoạt động thế nào? |
| Đồng thời | Nhiều người/đối tượng đọc có ổn định không? | Tài nguyên và chính sách query đáp ứng lúc nhiều người điều tra không? |
| Tính năng bắt buộc | Monitor, dashboard, phân tích và liên kết nào đang dùng? | Những khả năng đó có được hỗ trợ trên đúng dataset/tài khoản không? |
| Quản lý sử dụng | Lượng dữ liệu theo chính sách index/retention | Lượng giữ cùng hồ sơ query/compute và các khoản sử dụng liên quan |
| Vận hành | Routing, quyền, retention và phụ thuộc | Thêm cách quản lý lớp dữ liệu và năng lực query tương ứng |

Bảng không phải bảng giá hay cam kết thời gian phản hồi. Các kết luận cần được xác nhận bằng cấu hình và dữ liệu thực tế.

## 4. Những điều kiện bắt buộc phải kiểm tra trước chi phí

Một phương án không đạt nhu cầu chức năng thì không thể được chọn chỉ vì ước lượng sử dụng thấp hơn.

### 4.1. Có thể tìm dữ liệu cần thiết không?

Kiểm tra đầy đủ query đại diện: tìm ID, full-text khi cần, filter thuộc tính, group theo facet, phép measure hoặc khả năng phân tích liên quan.

Không lấy việc tìm được một message đơn giản làm bằng chứng mọi query phức tạp đều được hỗ trợ với cùng kết quả.

### 4.2. Đối tượng vận hành có dùng được đúng lớp dữ liệu không?

Những khả năng như monitor, dashboard, notebook, API hoặc liên kết điều tra có yêu cầu riêng. Cần xác nhận đúng nguồn dữ liệu mà mỗi đối tượng có thể sử dụng trong tài khoản.

Một dataset tìm được trong một giao diện không tự chứng minh monitor hiện tại sẽ tiếp tục đọc nó. Nếu tính năng bắt buộc không được đáp ứng, thiết kế phải giữ hoặc bổ sung đường dữ liệu phù hợp.

### 4.3. Thời gian phản ứng có đạt không?

Ghi thời gian tối đa mà quy trình có thể chấp nhận để lấy được câu trả lời. Một query chạy tốt khi chỉ có một người chưa chắc phù hợp lúc nhiều người cùng xử lý sự cố.

Không thay một yêu cầu phản ứng bằng một con số trung bình của các query dễ. Kiểm tra những query và điều kiện đại diện cho tình huống cần dùng.

### 4.4. Quyền và retention có đúng không?

Dữ liệu phải còn khả dụng và người chịu trách nhiệm có quyền dùng đúng phạm vi. Một filter `env:prod` không tự là giới hạn truy cập.

Thời gian giữ và các lựa chọn sản phẩm phụ thuộc tài khoản. Cần xác nhận khả năng thật trước khi viết một chính sách hứa giữ hoặc tìm dữ liệu trong một khoảng nhất định.

## 5. Lập hồ sơ cho từng nhóm logs

Một bảng đầu vào có thể gồm:

| Thuộc tính | Nội dung cần đo/ghi |
| --- | --- |
| Nguồn | Service/source/env và chủ sở hữu |
| Khối lượng | Bản ghi hoặc byte theo định nghĩa được dùng, cùng biến động |
| Mục đích | Câu hỏi điều tra và quyết định cần hỗ trợ |
| Tần suất query | Thường xuyên, theo ca trực, theo đợt hay hiếm |
| Cửa sổ query | Ngắn/gần hiện tại hay rộng/xa hơn |
| Kiểu query | Tìm chính xác, full-text, nhóm, measure hoặc phân tích khác |
| Đồng thời | Số người/đối tượng có thể đọc cùng lúc theo thực tế |
| Độ gấp | Thời gian chấp nhận được của quy trình |
| Retention | Khoảng cần giữ có lý do |
| Phụ thuộc | Monitor, dashboard, metric từ logs và quy trình liên quan |
| Chính sách dữ liệu | Lọc, che, quyền và giới hạn nguồn |

Khối lượng cao không tự quyết định Flex. Một tập lớn có thể được query liên tục và yêu cầu phản ứng khác với tập lớn chỉ được đọc đôi khi.

## 6. Ví dụ chia workload

### 6.1. Logs lỗi phục vụ trực vận hành

Người trực thường tìm các lỗi mới, mở chi tiết và kết hợp traces trong lúc có ảnh hưởng. Có thể có monitor hoặc dashboard phụ thuộc.

Tiêu chí ưu tiên:

- Tính năng của quy trình phải được hỗ trợ.
- Query quan trọng đáp ứng thời gian phản ứng.
- Dữ liệu mới, timestamp và ngữ cảnh đúng.
- Người trực không cần các bước thủ công ngoài quy trình dự kiến.

Standard Indexing là phương án cần đánh giá cho nhóm này. Nếu muốn dùng một lớp khác, phải kiểm chứng toàn quy trình thay vì chỉ một query.

### 6.2. Logs request thành công rất nhiều, dùng để truy vết từng đợt

Một nhóm muốn giữ chi tiết lâu hơn nhưng chỉ đọc khi có một yêu cầu điều tra cụ thể. Query có thể bắt đầu từ service, khoảng thời gian và request ID.

Flex Logs là phương án cần đánh giá theo lượng lưu cùng chi phí/độ trễ query thực tế. Cần thử cả tình huống tìm hẹp và tình huống điều tra phải mở rộng nhiều giờ hoặc nhiều ngày.

### 6.3. Logs debug không còn mục đích

Không nên giữ mọi log debug lâu hơn chỉ vì một lớp có mô hình lưu trữ khác. Trước hết hỏi dữ liệu có giá trị sử dụng gì và có nội dung không cần thiết không.

Giảm log lặp, phạm vi debug hoặc trường dư từ nguồn có thể là cải tiến đúng hơn việc chỉ chuyển lớp lưu.

### 6.4. Workload hỗn hợp

Một service có thể có nhiều nhóm dữ liệu với nhu cầu khác nhau. Thiết kế theo loại sự kiện và quy trình sử dụng, giữ quy tắc rõ để người điều tra biết tìm ở đâu.

Khả năng routing và mức chồng lấn được phép cần theo sản phẩm thực tế. Không tự nhân đôi logs từ nguồn vào hai tuyến để giả lập so sánh mà chưa hiểu khối lượng và bản ghi trùng.

## 7. Đánh giá query bằng một tập đại diện

```mermaid
flowchart LR
    W[Hồ sơ workload] --> Q[Bộ query đại diện]
    Q --> F[Kiểm tra tính năng và kết quả]
    F --> P[Đo thời gian và đồng thời]
    P --> U[Đối chiếu sử dụng/chi phí thực tế]
    U --> D[Chọn thiết kế và phạm vi]
    D --> V[Thử triển khai nhỏ rồi xác nhận]
```

### 7.1. Chọn nhiều kiểu query

| Kiểu | Ví dụ mục tiêu |
| --- | --- |
| Tìm một sự kiện | Request hoặc event có ID đã biết |
| Lọc nhóm lỗi | Service/env/outcome trong một cửa sổ |
| Tìm nội dung | Thông điệp hoặc dấu hiệu trong message theo cú pháp hỗ trợ |
| Group theo chiều ổn định | Region, route hoặc error type |
| Phân tích measure | Duration/payload với đơn vị đúng |
| Query rộng khi chưa biết nguyên nhân | Phạm vi lớn hơn trong dữ liệu được giữ |

Dùng những query thật sự cần, không chọn toàn query dễ để một phương án trông tốt hơn.

### 7.2. Giữ cùng tập đầu vào khi so kết quả

Kiểm tra các phương án đang xem cùng quần thể hay hai tập đã có filter/sampling khác nhau. Khác count có thể do dữ liệu, không phải engine query.

Nếu so trên các fixture hoặc bản sao được kiểm soát, ghi rõ phạm vi và thời gian. Tránh cộng các bản sao vào báo cáo traffic thật.

### 7.3. Đọc cả giới hạn của kết quả

Xem số nhóm hiển thị, giới hạn query hoặc thông tin lựa chọn dữ liệu nếu được cung cấp. Một danh sách ít dòng không chứng minh tập nguồn ít bản ghi.

Với phép numeric, xác nhận kiểu và đơn vị. Với tỷ lệ, giữ đúng tử số/mẫu số. Lựa chọn lớp lưu không sửa một công thức sai.

## 8. Đo hiệu năng theo điều kiện sử dụng

Một phép đo hữu ích nên ghi:

- Query và cửa sổ.
- Dữ liệu/phạm vi nhóm.
- Thời điểm chạy và điều kiện tải liên quan.
- Số query đồng thời.
- Tài nguyên query/cấu hình được sử dụng nếu có.
- Thời gian để có câu trả lời đủ dùng.
- Lỗi, timeout hoặc kết quả không hoàn tất.

Không coi một lần chạy nhanh là kết luận. Có thể cần lặp hữu hạn theo những điều kiện quan trọng và xem mức dao động, nhất là những query nặng.

### 8.1. Query lặp và query mới có thể khác

Cache, cách dữ liệu được tổ chức và tài nguyên sẵn có có thể ảnh hưởng kết quả. Ghi điều kiện thay vì chọn riêng lượt nhanh nhất.

### 8.2. Sự cố có thể tạo một đợt query đồng thời

Trong thời gian bình thường, chỉ một người đọc dữ liệu. Khi có sự cố, nhiều người và đối tượng có thể cùng query. Thiết kế cần kiểm tra tình huống đó ở phạm vi được phép.

Một mô hình đáp ứng truy vấn thưa có thể cần cấu hình khác khi dùng như một lớp phân tích liên tục.

## 9. Hiểu chi phí trên toàn workload

Có thể dùng mô hình khái niệm:

```text
Tổng sử dụng liên quan =
  tiếp nhận và xử lý
  + giữ dữ liệu theo lớp đã chọn
  + hoạt động/năng lực truy vấn
  + chuyển tiếp/lưu trữ/khôi phục bổ sung nếu có
```

Đây là cách phân tích, không phải công thức hóa đơn hoặc cam kết mỗi mục luôn được tính riêng. Cách ghi nhận cụ thể cần xem tài khoản và dịch vụ thực tế.

### 9.1. Lưu nhiều nhưng đọc ít

Một lớp tách lưu và compute có thể có hồ sơ phù hợp hơn cho một số tập này. Phải xác nhận nhu cầu query và retention đáp ứng được, rồi đối chiếu thông tin sử dụng thực tế.

### 9.2. Đọc thường xuyên hoặc query rất rộng

Chi phí và tài nguyên query có thể trở thành phần quan trọng. Không chỉ lấy lượng lưu nhân một đơn giá giả định rồi kết luận đã tối ưu.

### 9.3. Dữ liệu không cần thiết vẫn có chi phí

Chuyển một nguồn lặp sang lớp khác không làm nó tự có giá trị. Giảm thu trùng, log không dùng và trường dư có thể cải thiện cả độ rõ lẫn lượng dữ liệu.

### 9.4. Dùng cùng đơn vị khi ước lượng

Byte nguồn, byte sau xử lý, dung lượng nén và lượng được báo cáo sử dụng có thể khác. Số request query cũng không tự mô tả cùng lượng công việc ở mọi query.

Ghi giả định và đối chiếu với số đo tài khoản để tránh một ước lượng có vẻ chính xác nhưng sai cơ sở.

## 10. Giữ rõ quan hệ với ingestion, metrics và archive

### Ingestion

Standard/Flex là lựa chọn ở lớp dữ liệu và khả năng sử dụng tương ứng. Nếu log đã bị loại trước intake, chuyển lớp phía sau không tạo lại được nó.

### Metrics tạo từ logs

Một metric suy ra có thể sử dụng tập đầu vào ở một giai đoạn khác với tập logs đang query. Cần xác định điểm tạo metric và ảnh hưởng của thay routing/lưu giữ theo khả năng sản phẩm.

Không mặc định mọi monitor dùng metric từ logs sẽ đọc chính lớp logs mới hoặc bị ảnh hưởng theo cùng cách một log monitor.

### Archive

Archive có filter, đích, lifecycle và quy trình tìm lại riêng. Nếu thiết kế có cả Flex và archive, phải biết mỗi lớp giữ tập nào và vì sao.

Đừng duy trì nhiều bản sao không có mục đích, nhưng cũng không bỏ một lớp dữ liệu cần thiết chỉ vì tên hai tính năng đều gợi ý giữ lâu.

## 11. Thiết kế chính sách theo nhu cầu

Một tài liệu ý định có thể như:

```yaml
workload_policy_intent:
  critical_error_details:
    candidate: standard_indexing
    reason: frequent_operational_investigation
    required_capabilities:
      - approved_alerting_workflow
      - fast_recent_queries
  request_history:
    candidate: flex_logs
    reason: retained_details_queried_in_investigation_bursts
    required_capabilities:
      - exact_event_search
      - approved_group_and_measure_queries
  debug_without_consumer:
    action: review_source_collection_need
```

Đây không phải cấu hình Datadog có thể nạp trực tiếp. Các candidate cần được kiểm chứng, và requirement phải chuyển thành các query/tính năng/thời gian cụ thể của tổ chức.

### Điều kiện không thương lượng

Nếu một tập dữ liệu là đầu vào của quy trình phản ứng quan trọng, phải xác nhận khả năng đó trước khi chuyển. Nếu một lớp không đáp ứng, giữ thiết kế phù hợp hoặc thay quy trình có chủ đích cùng bằng chứng.

## 12. Triển khai thử và chuyển đổi

1. Lập danh mục nguồn, query, monitor/dashboard và chủ sở hữu.
2. Xác nhận những lớp dữ liệu cùng lựa chọn có trong tài khoản.
3. Chọn một phạm vi nhỏ, không nhạy cảm để thử.
4. Giữ fixture và query đại diện để so kết quả.
5. Kiểm tra chức năng, thời gian, đồng thời và sử dụng.
6. Xác định routing cùng nơi người dùng tìm dữ liệu mới.
7. Cập nhật các đối tượng phụ thuộc theo khả năng hỗ trợ.
8. Theo dõi lỗi, dữ liệu thiếu và khối lượng sau thay đổi.
9. Ghi cách quay về cấu hình phù hợp nếu không đạt.
10. Mở rộng khi tiêu chí đã được chứng minh.

### Lịch sử không tự đổi lớp

Thay một rule từ thời điểm hiện tại không nên được hiểu là tự di chuyển hoặc viết lại mọi logs cũ. Khả năng di chuyển/lịch sử phải được xác nhận riêng.

Ghi khoảng nào được tìm ở đâu để người trực không nghĩ logs đã mất chỉ vì đang mở sai dataset.

## 13. Quyền, dữ liệu nhạy cảm và thời gian giữ

Mô hình lưu trữ khác không làm dữ liệu tự ít nhạy cảm hơn. Giữ lâu hơn có thể làm nhiều lịch sử cùng tồn tại, nên phải có mục đích và phạm vi truy cập phù hợp.

Các bước cần xác nhận gồm dữ liệu tối thiểu từ nguồn, che/lọc ở đúng ranh giới và quyền sử dụng trong từng lớp. Một filter dashboard không tự là chính sách hạn chế truy cập.

Dùng dữ liệu tổng hợp cho phép thử. Không cần đưa token hoặc thông tin thật vào hai lớp để so thời gian query.

## 14. Những dấu hiệu cần xem lại lựa chọn

| Dấu hiệu | Câu hỏi cần kiểm tra |
| --- | --- |
| Dữ liệu được query thường xuyên hơn dự kiến | Hồ sơ workload có đổi và mô hình sử dụng còn phù hợp không? |
| Query khi sự cố không đủ nhanh | Bộ query đại diện, đồng thời và cấu hình tài nguyên có đúng không? |
| Monitor/dashboard mất dữ liệu sau chuyển | Khả năng nguồn dữ liệu và đối tượng phụ thuộc đã được xác nhận chưa? |
| Người dùng không biết tìm lịch sử ở đâu | Tài liệu thời gian/lớp dữ liệu có rõ không? |
| Chi phí không giảm như ước lượng | Lượng giữ, query/compute và các chặng khác có được tính đủ không? |
| Nhiều logs không có người dùng | Có nên giảm từ nguồn hoặc thay retention không? |
| Query khác kết quả giữa hai lớp | Tập dữ liệu, filter, sampling, timestamp và giới hạn có tương đương không? |
| Tăng thời gian giữ nhưng ít giá trị điều tra | Câu hỏi cần dữ liệu dài hạn còn đúng không? |

## 15. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách đánh giá phù hợp |
| --- | --- |
| Khối lượng lớn thì luôn chọn Flex | Cần xem tần suất/độ rộng query và chức năng bắt buộc |
| Standard/Flex có mọi tính năng như nhau | Xác nhận từng quy trình trên đúng dataset/tài khoản |
| Flex chỉ là archive đổi tên | Mô hình query và archive là các khả năng khác nhau |
| Chỉ cần so giá lưu | Cần cả query/compute cùng các chặng liên quan |
| Một query chạy nhanh là đủ | Cần tập đại diện và điều kiện đồng thời |
| Chuyển lớp tự di chuyển lịch sử | Kiểm tra khả năng và phạm vi dữ liệu cũ |
| Dữ liệu rẻ hơn nên giữ mọi thứ | Dữ liệu vẫn cần mục đích, chủ sở hữu và chính sách |
| Có thể tìm trong Explorer nên monitor chắc chắn đọc được | Kiểm tra khả năng của từng loại đối tượng |

## 16. Bài thực hành đánh giá theo workload

Chọn hai nhóm logs được phép quan sát: một nhóm dùng thường xuyên và một nhóm điều tra theo đợt.

1. Lập hồ sơ khối lượng, query, thời gian giữ và người dùng.
2. Ghi những tính năng bắt buộc cùng thời gian chấp nhận được.
3. Chọn các query tìm hẹp, phân nhóm, measure và query rộng đại diện.
4. Xác nhận các phương án có cùng phạm vi dữ liệu khi so sánh.
5. Đo kết quả, thời gian và điều kiện đồng thời ở phạm vi thử phù hợp.
6. Kiểm tra đối tượng monitor/dashboard/API cần dùng.
7. Đối chiếu sử dụng thực tế với ước lượng có ghi giả định.
8. Nêu khi nào mỗi nhóm nên được xem lại lựa chọn.
9. Viết kế hoạch chuyển đổi gồm dữ liệu mới, lịch sử và phục hồi.
10. Kết luận bằng những tiêu chí đã đạt, chưa đạt và bằng chứng còn thiếu.

Bài học hoàn tất khi người học chọn lớp dữ liệu theo cách logs được dùng và chứng minh được quy trình vận hành vẫn đáp ứng yêu cầu. Standard Indexing và Flex Logs được đánh giá đúng khi chức năng, thời gian phản ứng, retention cùng tổng hồ sơ sử dụng được xem như một workload thống nhất trong Datadog.