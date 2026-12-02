# Chọn count, gauge, histogram hoặc distribution đúng ngữ nghĩa

Một metric tên `checkout_duration` vẫn có thể bị gửi sai nếu thời lượng từng request được cộng như số sự kiện. Một metric số công việc đang chờ cũng sai nếu mỗi lần đọc cùng giá trị lại được tính như số công việc mới. Tên rõ ràng chỉ có ích khi kiểu gửi và phép tổng hợp giữ đúng ý nghĩa nguồn.

Bài học đưa ra cách chọn giữa **count**, **gauge**, **histogram** và **distribution** dựa trên câu hỏi vận hành. Chúng ta dùng một dịch vụ checkout làm ví dụ và xác định điều gì còn được phân tích sau khi dữ liệu đã tổng hợp.

Trong bài, “count” trước hết nói về ngữ nghĩa số sự kiện tăng thêm. Kiểu submission và kiểu được thấy trong Datadog còn phụ thuộc kênh gửi. Chẳng hạn, counter DogStatsD có thể được chuẩn hóa thành rate; đó là một phần pipeline cần đọc đúng, không phải lý do đổi ý nghĩa metric.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn kiểu dữ liệu theo câu hỏi, thay vì theo tên biến trong mã.
- Tách số sự kiện mới khỏi giá trị trạng thái tại thời điểm đo.
- Phân biệt bộ đếm tích lũy nguồn với increment cần gửi.
- Chọn histogram hoặc distribution theo phạm vi tổng hợp cần thiết.
- Giữ đúng đơn vị, ranh giới đo và tập sự kiện được bao phủ.
- Nhận diện dữ liệu đã mất sau tổng hợp và giới hạn của truy vấn.
- Thiết kế phép kiểm chứng nhỏ trước khi đưa metric vào dashboard hoặc monitor.

Bạn nên biết metric có thể được gửi qua Agent, DogStatsD hoặc API và những kênh đó có quy tắc riêng.

## 2. Bắt đầu bằng một câu hỏi có thể trả lời

Trước khi chọn kiểu, viết câu hỏi thành một câu cụ thể:

```text
Trong production, dịch vụ checkout hoàn tất bao nhiêu lần mỗi phút?

Hiện tại có bao nhiêu request đang được xử lý?

Độ trễ của các lần checkout phân bố như thế nào?

P95 độ trễ của toàn dịch vụ qua nhiều instance là bao nhiêu?
```

Bốn câu có thể dùng cùng nguồn ứng dụng nhưng cần dữ liệu khác nhau.

Nếu câu hỏi là “request nào bị lỗi và vì sao?”, metric tổng hợp có thể giúp tìm phạm vi nhưng thường cần logs hoặc traces để điều tra từng lần thực thi. Không biến mọi request ID thành tag metric để thay thế dữ liệu chi tiết.

## 3. Bảng chọn kiểu theo ngữ nghĩa

| Câu hỏi về nguồn | Kiểu cần xem xét | Ví dụ | Điều phải giữ rõ |
| --- | --- | --- | --- |
| Có thêm bao nhiêu sự kiện? | Count hoặc cơ chế counter tương ứng | Request hoàn tất, công việc lỗi | Ranh giới sự kiện, increment và cách biểu diễn theo thời gian |
| Giá trị đang là bao nhiêu? | Gauge | Queue depth, bộ nhớ dùng, số kết nối hiện tại | Đơn vị, thời điểm và tập nguồn |
| Các quan sát trong ngữ cảnh cục bộ có thống kê gì? | Histogram theo cơ chế thu thập | Thời lượng thao tác tại mỗi Agent | Các kết quả đã tổng hợp và giới hạn hợp nhất |
| Cần phân bố và phân vị qua nhiều nguồn theo tag phù hợp? | Distribution | Độ trễ toàn dịch vụ | Cơ chế tổng hợp, phân vị được hỗ trợ và mức sử dụng |

Bảng không có nghĩa mọi metric thời lượng bắt buộc phải dùng cùng một kiểu. Nếu chỉ cần giá trị thời lượng của một job gần nhất, gauge có thể có ý nghĩa. Nếu muốn phân tích mọi lần thực thi, chỉ giữ giá trị cuối sẽ không đủ.

## 4. Count: đo lượng sự kiện tăng thêm

Count phù hợp khi mỗi lần phát dữ liệu đại diện cho một số sự kiện mới theo định nghĩa.

Ví dụ DogStatsD:

```text
lab.checkout.completed:1|c|#env:lab,service:checkout-api,result:success
```

Dòng này nói rằng đã có thêm một lần hoàn tất thành công. Nếu một batch có năm công việc hoàn tất cùng loại, một increment tương ứng có thể biểu diễn lượng đó theo cơ chế được sử dụng.

### Định nghĩa sự kiện trước khi đếm

Một lần checkout có thể có nhiều mốc:

- Bắt đầu nhận yêu cầu.
- Thử gọi thanh toán.
- Retry lời gọi thanh toán.
- Tạo đơn hoàn tất.
- Người dùng nhận kết quả.

Đếm mỗi lần thử thanh toán khác đếm số checkout logic hoàn tất. Nếu cùng một đơn có ba lần thử, một metric về attempts có thể tăng ba; metric về kết quả logic cần định nghĩa khác.

Tên và tài liệu metric phải cho biết đang đếm mốc nào. Không gọi chung tất cả là `requests` rồi dùng làm mẫu số của mọi tỷ lệ.

### Count trong mã và rate trên biểu đồ

Một counter DogStatsD có thể được cộng trong cửa sổ và chuẩn hóa theo giây. Nếu trong 10 giây nhận 50 increment sự kiện, rate tương ứng trong mô hình đơn giản là 5 sự kiện/giây.

Khi cần tổng theo cửa sổ, dùng cách truy vấn đúng với kiểu metric và rollup. Không đọc giá trị rate 5 như thể cả khoảng chỉ có năm sự kiện.

### Bộ đếm tích lũy cần được xử lý riêng

Một nguồn trả `total_completed=10.000` từ lúc khởi động không nói rằng vừa có thêm 10.000 sự kiện ở lần đọc hiện tại.

Collector cần hiểu chênh lệch, thời gian và reset theo cơ chế phù hợp. Không gửi mọi snapshot tích lũy như increment mới. Dùng khả năng của integration hoặc client đã được kiểm tra cho loại nguồn đó.

## 5. Gauge: đo trạng thái tại thời điểm quan sát

Gauge phù hợp với đại lượng có thể lên xuống và có ý nghĩa ở một thời điểm.

Ví dụ:

```text
lab.checkout.in_flight:7|g|#env:lab,service:checkout-api
lab.checkout.queue_depth:12|g|#env:lab,service:checkout-worker
lab.checkout.memory_used_bytes:104857600|g|#env:lab,service:checkout-api
```

`queue_depth=12` nghĩa là số phần tử tại phép đo đó là 12. Ba lần đọc liên tiếp bằng 12 không chứng minh có thêm 36 công việc.

### Giá trị tuyệt đối và thay đổi tương đối

Một số client hoặc cơ chế gauge hỗ trợ cập nhật tương đối. Nếu trạng thái được xây bằng các bản tin tăng/giảm, mất một bản tin có thể làm trạng thái được dựng lại sai theo cơ chế đó.

Với những đại lượng như in-flight, cân nhắc phát snapshot tuyệt đối từ nguồn có trạng thái đáng tin cậy. Cách chọn phải phù hợp với tính đồng thời của mã và cơ chế client; không để đường telemetry trở thành bản sao trạng thái dễ lệch mà không có cách hiệu chỉnh.

### Cộng hay trung bình gauge phụ thuộc câu hỏi

Nếu mỗi instance có số request đang xử lý riêng và các tập đó không chồng nhau, tổng có thể trả lời số in-flight của cả nhóm. Trung bình trả lời mức trung bình mỗi instance đang được quan sát.

Nếu cùng queue toàn cục được nhiều Agent đọc, cộng các giá trị có thể đếm trùng. Kiểu gauge không tự bảo đảm đối tượng nguồn là độc lập.

### Missing khác zero

Gauge không có mẫu không có nghĩa giá trị bằng 0. Nó có thể là mất thu thập, dữ liệu trễ hoặc nguồn không phát theo nhịp đang kỳ vọng.

Không điền zero chỉ để biểu đồ liên tục nếu điều đó làm hàng đợi hoặc tài nguyên trông như đã giảm trong lúc collector lỗi.

## 6. Histogram: quan sát để tạo thống kê cục bộ

Histogram DogStatsD nhận các quan sát trong một ngữ cảnh và tạo các kết quả tổng hợp theo cấu hình.

Ví dụ:

```text
lab.checkout.duration_local_ms:230|h|#env:lab,service:checkout-api,route:create_order
```

230 là một quan sát độ trễ, không phải 230 sự kiện. Sau nhiều quan sát, có thể xuất hiện các metric như trung bình, cực đại, số lượng hoặc phân vị được cấu hình.

### Khi histogram có ý nghĩa

- Cần thống kê tại từng nguồn hoặc Agent.
- Quy trình đang sử dụng những kết quả tổng hợp đó một cách có kiểm chứng.
- Câu hỏi không đòi khôi phục toàn bộ quan sát hoặc hợp nhất phân vị cục bộ thành phân vị toàn cục.

Danh sách kết quả và cách biểu diễn phụ thuộc cấu hình. Phần `.count` liên quan số quan sát và có thể mang ngữ nghĩa rate theo pipeline; không phải tổng thời lượng.

### Một histogram đã tổng hợp có giới hạn

Nếu chỉ còn trung bình, max và P95 của từng Agent, bạn không có đầy đủ tập quan sát để tính mọi phân vị khác hoặc điều tra từng request.

Không đổi tên một metric P95 thành distribution để khôi phục dữ liệu. Quyết định thu thập phải được thực hiện trước khi thông tin bị tổng hợp mất.

### Tên histogram có thể chỉ những mô hình khác nhau

Một histogram trong DogStatsD, một histogram dạng bucket từ nguồn khác và một cấu trúc phân bố có thể có đường tổng hợp khác nhau. Đừng suy ra cùng tên “histogram” thì mọi phép truy vấn và hợp nhất đều tương đương.

## 7. Distribution: khi câu hỏi cần phân bố qua nhiều nguồn

Distribution phù hợp khi cần tổng hợp các quan sát qua những nguồn và tập tag được hỗ trợ, đặc biệt với nhu cầu phân vị toàn dịch vụ.

Ví dụ DogStatsD:

```text
lab.checkout.duration_global_ms:230|d|#env:lab,service:checkout-api,route:create_order
```

Đây là ví dụ lựa chọn kiểu gửi cho một mục tiêu tổng hợp. Trong triển khai thực tế, chọn một hợp đồng metric rõ ràng; không mặc định phát mọi quan sát đồng thời vào cả histogram và distribution nếu chưa có nhu cầu cùng ngân sách.

### Điều cần xác nhận

- Phạm vi nguồn và tag cần tổng hợp là gì?
- Những phép thống kê và phân vị nào được hỗ trợ hoặc đã cấu hình?
- Sai số hoặc đặc tính biểu diễn của cơ chế có phù hợp với nhu cầu không?
- Mức sử dụng và chi phí được tính thế nào cho dữ liệu thực tế?

Distribution không có nghĩa mọi raw observation được lưu như một bản ghi có request ID. Nó hỗ trợ các phép tổng hợp phân bố theo cơ chế sản phẩm, không thay thế log hoặc trace của từng lần xử lý.

### Không giải quyết cardinality bằng đổi kiểu

Nếu mỗi quan sát có `request_id` riêng trong tag, distribution vẫn có thể bị chia thành rất nhiều ngữ cảnh. Chọn tập chiều ổn định là một quyết định riêng với chọn loại dữ liệu.

## 8. Vì sao không lấy trung bình P95 từng instance?

Giả sử:

- Instance A có 100 request, mỗi request khoảng 50 ms.
- Instance B có 2 request, mỗi request khoảng 1.000 ms.

P95 cục bộ gần 50 ms ở A và 1.000 ms ở B. Trung bình hai P95 là 525 ms.

Trong toàn bộ 102 request, phần lớn có thời lượng khoảng 50 ms. P95 toàn tập trong ví dụ gần 50 ms, không phải 525 ms.

Thậm chí trung bình độ trễ cũng cần trọng số:

```text
(100 × 50 + 2 × 1.000) / 102 ≈ 68,6 ms
```

Trung bình không trọng số hai trung bình cục bộ trả 525 ms, một câu hỏi khác.

Nếu mục tiêu là P95 toàn dịch vụ, cần cách thu thập có thể tổng hợp phân bố phù hợp. Nếu mục tiêu là tìm instance có P95 cao nhất, thống kê từng instance lại có thể hữu ích. Chọn dữ liệu theo câu hỏi, không theo một sở thích duy nhất về kiểu.

## 9. Thiết kế bộ metric cho checkout

Giả sử đội vận hành cần biết lưu lượng, trạng thái chờ và độ trễ.

| Metric đề xuất | Ngữ nghĩa | Kiểu cần xem xét | Tag hữu ích |
| --- | --- | --- | --- |
| `checkout.completed` | Số lần xử lý đã kết thúc theo định nghĩa | Count/counter | `env`, `service`, `result`, route chuẩn hóa |
| `checkout.in_flight` | Số lần đang xử lý tại thời điểm đo | Gauge | `env`, `service`, nguồn thực thi phù hợp |
| `checkout.queue_depth` | Số việc đang chờ trong queue được xác định | Gauge | `env`, `service`, tên queue ổn định |
| `checkout.duration_ms` | Thời lượng từng lần xử lý thuộc tập đã định nghĩa | Histogram hoặc distribution theo nhu cầu | `env`, `service`, route, kết quả hữu hạn |
| `checkout.dependency_attempts` | Số lần thử gọi phụ thuộc | Count/counter | Phụ thuộc, kết quả và môi trường |

Không phải mọi metric đều cần mọi tag. `queue_depth` không tự cần route HTTP; `dependency_attempts` không tự bằng số checkout hoàn tất.

### Định nghĩa kết quả lỗi nhất quán

Nếu cần tỷ lệ lỗi checkout, tử số và mẫu số phải nói về cùng tập công việc và cửa sổ. Một cách thiết kế là số hoàn tất có nhãn kết quả hữu hạn, rồi tổng hợp theo nhu cầu.

Không lấy số lần retry thất bại chia cho số checkout hoàn tất rồi gọi đó là tỷ lệ checkout lỗi. Các đơn vị sự kiện khác nhau.

### Phép đo độ trễ cần bao phủ đúng tập

Ghi rõ timer hoặc distribution có gồm request lỗi, timeout và hủy hay không. Nếu chỉ ghi ở đường thành công, P95 của nó chỉ mô tả tập thành công được ghi nhận.

Đường phát metric nên được đặt ở điểm hoàn tất phù hợp. Không đo tới lúc enqueue rồi đặt tên như thời gian hoàn tất xử lý nền.

## 10. Đơn vị là một phần của hợp đồng dữ liệu

| Đại lượng | Ví dụ đơn vị |
| --- | --- |
| Sự kiện | Lần hoặc số lượng trong cửa sổ, hoặc rate theo giây sau biến đổi |
| Độ sâu queue | Phần tử |
| Bộ nhớ | Byte |
| Thời lượng | Mili giây hoặc giây, được chọn nhất quán |

Một distribution không tự biết số 0,2 là giây hay mili giây chỉ từ ý định của developer. Client, phép chuyển đổi, tên và metadata phải nhất quán.

Đừng đặt các giá trị đo thành tag:

```text
duration_ms:230
queue_depth:12
```

Nếu chúng là chiều tag động thay vì giá trị metric, số tổ hợp có thể tăng nhanh và bạn đã thay đổi mô hình dữ liệu.

Tag mô tả tập quan sát; giá trị metric chứa đại lượng cần đo.

## 11. Những câu hỏi một kiểu không tự trả lời được

| Dữ liệu đã giữ | Câu hỏi còn có thể thiếu thông tin |
| --- | --- |
| Counter tổng request | Request cụ thể nào lỗi và vì sao? |
| Gauge thời lượng gần nhất | P95 của mọi request là bao nhiêu? |
| Gauge queue depth | Có bao nhiêu việc đã đến và đi trong khoảng? |
| P95 cục bộ mỗi Agent | P95 hợp nhất của toàn bộ request là bao nhiêu? |
| Distribution độ trễ | Log và đường đi cụ thể của một request chậm là gì? |

Không có một metric đơn lẻ thay thế mọi loại dữ liệu. Metrics giúp định lượng và khoanh vùng; logs và traces bổ sung sự kiện cùng cấu trúc thực thi khi được thu thập phù hợp.

Nếu cần tỷ lệ request đạt một ngưỡng độ trễ, xác định cơ chế dữ liệu có hỗ trợ trực tiếp câu hỏi đó không. Một giá trị P95 riêng lẻ không cung cấp toàn bộ số lượng ở mọi ngưỡng bạn muốn.

## 12. Kiểm chứng bằng tập dữ liệu nhỏ

Chọn tên metric lab riêng, giữ tag hữu hạn và ghi thời gian. Một tập đầu vào có thể gồm:

```text
Hoàn tất:
3 thành công, 1 thất bại.

Queue depth qua các lần đo:
8, 5, 3.

Các quan sát thời lượng:
100 ms, 120 ms, 140 ms, 800 ms.
```

Kỳ vọng khái niệm:

- Counter hoàn tất mô tả bốn sự kiện với kết quả tương ứng.
- Gauge queue depth mô tả trạng thái qua thời gian, không phải tổng 16 công việc mới.
- Tập thời lượng có bốn quan sát, trung bình 290 ms và max 800 ms.
- Gauge chỉ giữ thời lượng cuối trong một cơ chế thu thập không đủ đại diện cả tập phân bố.

Kết quả trên giao diện còn chịu cửa sổ flush, rollup, thời gian nhận và cách truy vấn. Đối chiếu đúng khoảng thay vì kỳ vọng mọi payload nằm trong một điểm biểu đồ.

### Kiểm tra tại ba lớp

1. **Nguồn:** mã có phát đúng mốc, loại và đơn vị không?
2. **Agent hoặc collector:** có nhận và xử lý theo cơ chế mong đợi không?
3. **Datadog:** kiểu, tag, đơn vị và truy vấn có trả đúng câu hỏi không?

Không chỉ nhìn metric tồn tại rồi coi ngữ nghĩa đã đúng.

## 13. Lỗi thường gặp và cách sửa thiết kế

### Gửi snapshot bằng counter

Nguồn trả tổng tích lũy hoặc giá trị hiện tại nhưng caller gửi như increment. Sửa bằng cơ chế xử lý nguồn phù hợp hoặc chọn gauge khi đó thực sự là trạng thái tức thời.

### Gửi độ trễ bằng gauge rồi tính P95

Những quan sát không được giữ không thể khôi phục bằng truy vấn. Chuyển sang kiểu thu thập phù hợp cho dữ liệu mới và ghi rõ giới hạn lịch sử.

### Tính tổng thời gian bằng cách cộng span hoặc metric không cùng phạm vi

Các thao tác có thể lồng nhau hoặc chạy song song. Định nghĩa tổng CPU, tổng thời gian công việc và thời gian chờ người dùng là những đại lượng khác nhau.

### Dùng histogram cục bộ cho một phân vị hợp nhất

Kiểm tra xem dữ liệu còn đủ để hợp nhất không. Nếu không, thiết kế lại loại thu thập thay vì trung bình phân vị.

### Dùng distribution để mong tìm từng request

Distribution phục vụ tổng hợp. Bổ sung traces hoặc logs có ngữ cảnh phù hợp nếu cần điều tra chi tiết, đồng thời đánh giá sampling, quyền và lưu giữ.

### Chọn kiểu chỉ để giảm chi phí

Kiểu rẻ hơn theo một hoàn cảnh nhưng không trả lời câu hỏi có thể dẫn đến dữ liệu vô dụng. Chọn tập câu hỏi cần giữ, rồi tối ưu tag, phạm vi, chu kỳ và loại thu thập theo bằng chứng.

## 14. Đổi kiểu là thay đổi hợp đồng dữ liệu

Trước khi đổi kiểu, kiểm kê dashboard, monitor, API và tài liệu đang dùng metric. Cần biết những nơi đó kỳ vọng count, rate, trạng thái hay phân vị.

Đừng để nhiều nguồn tiếp tục gửi cùng một tên metric với ngữ nghĩa mâu thuẫn. Nếu phải chuyển đổi, thiết kế tên hoặc giai đoạn chuyển tiếp rõ và ghi mốc thay đổi.

Dữ liệu cũ không tự có lại những quan sát đã bị mất. Một biểu đồ liên tục qua ngày triển khai chưa đủ chứng minh hai phía có cùng ý nghĩa.

Sau thay đổi, kiểm tra:

- Dữ liệu mới và các kiểu được nhận diện.
- Đơn vị cùng cách tổng hợp.
- Những metric dẫn xuất nếu có.
- Số tổ hợp tag và mức sử dụng.
- Hành vi monitor khi có dữ liệu, zero hoặc missing.

Không chỉnh metadata một cách tùy ý để che việc nguồn gửi sai. Sửa đúng nơi tạo hoặc biến đổi dữ liệu rồi kiểm chứng đầu cuối.

## 15. Cardinality và mức sử dụng cần được đánh giá riêng

Kiểu metric và số chiều là hai quyết định liên quan nhưng khác nhau.

Một counter có tag request ID có thể tạo rất nhiều chuỗi. Một histogram có thể sinh nhiều metric tổng hợp. Distribution có mô hình sử dụng và cấu hình phân vị riêng.

Không suy ra hóa đơn chỉ từ số lần gọi hàm metrics hoặc số tên metric trong mã. Dùng thông tin sử dụng của đúng sản phẩm và dữ liệu đại diện để đánh giá.

Giữ các chiều cần cho quyết định: môi trường, dịch vụ, phiên bản khi cần, loại thao tác và kết quả ổn định. Thông tin chi tiết từng người dùng hoặc giao dịch cần nơi lưu cùng quyền truy cập phù hợp, không phải tag mặc định trên mọi metric.

Telemetry cũng không tự là sổ kế toán giao dịch đầy đủ. Nếu một số liệu nghiệp vụ cần chính xác và lưu trữ có đảm bảo, xác định nguồn sự thật và quy trình đối soát riêng.

## 16. Mẫu hợp đồng metric

```text
Tên metric:
Chủ sở hữu:
Câu hỏi vận hành:

Nguồn và mốc phát dữ liệu:
Đại lượng: increment / trạng thái / quan sát phân bố
Kiểu gửi và kênh:
Biến đổi dự kiến trong pipeline:
Kiểu và đơn vị tại Datadog:

Tập sự kiện được bao phủ:
Cách xử lý lỗi, timeout và reset:
Tag được phép và cardinality dự kiến:
Phạm vi tổng hợp cần hỗ trợ:

Truy vấn / monitor phụ thuộc:
Phép thử nhỏ và kết quả mong đợi:
Giới hạn dữ liệu còn tồn tại:
```

Mẫu này không phải schema gửi metrics. Nó giúp người viết mã và người vận hành cùng hiểu một con số trước khi dùng con số đó để ra quyết định.

## 17. Bài tập thực hành tư duy

Chọn kiểu và giải thích cho các nhu cầu:

1. Số email đã gửi thành công trong mỗi khoảng.
2. Số email đang chờ trong queue tại thời điểm đo.
3. Thời gian hoàn tất từng email để xem P95 toàn bộ worker.
4. Thời lượng của lần chạy job gần nhất, khi câu hỏi chỉ cần giá trị gần nhất.
5. Số lần retry, phân biệt với số email logic hoàn tất.
6. Tổng số công việc mà nguồn trả từ lúc tiến trình khởi động.
7. Thống kê độ trễ cục bộ hiện có ở từng Agent.
8. Một request cụ thể bị chậm ở thao tác nào.

Với mỗi mục, nêu thêm đơn vị, ranh giới đo, tag cần thiết và một giới hạn của dữ liệu. Mục 8 cần nhận diện nhu cầu traces hoặc dữ liệu chi tiết bổ sung, thay vì cố giải quyết bằng tag request ID trên mọi metric.

Bài làm đạt yêu cầu khi không nhầm trạng thái với sự kiện, giữ được phạm vi toàn cục hoặc cục bộ và không trung bình phân vị để thay cho dữ liệu phân bố.

## 18. Tự kiểm tra

1. Vì sao nên viết câu hỏi vận hành trước khi chọn kiểu?
2. Count khác snapshot tích lũy và gauge ra sao?
3. Khi nào cộng gauge là có ý nghĩa và khi nào có thể đếm trùng?
4. Histogram DogStatsD giữ lại những dạng thông tin nào theo cấu hình?
5. Distribution phù hợp với nhu cầu tổng hợp nào và không thay thế dữ liệu nào?
6. Vì sao ranh giới thành công, lỗi và hoàn tất phải được xác định?
7. Những quan sát đã mất có thể được khôi phục bằng đổi kiểu hoặc truy vấn không?
8. Đổi kiểu cần kiểm tra những phụ thuộc nào?
9. Cardinality và loại metric ảnh hưởng mức sử dụng theo hai cách khác nhau ra sao?

Hãy trả lời bằng nguồn, ý nghĩa giá trị, kiểu gửi và phép tổng hợp cần thực hiện. Khi bốn phần đó thống nhất, custom metrics có thể phục vụ điều tra và cảnh báo mà vẫn giữ rõ độ chính xác cùng giới hạn của dữ liệu.
