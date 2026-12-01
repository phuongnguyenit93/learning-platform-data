# Áp dụng ngắt mạch (circuit breaker) khi phụ thuộc không đáp ứng

Một dịch vụ có thể hoạt động bình thường cho tới khi một dependency bắt đầu chậm hoặc trả lỗi. Nếu mỗi request vẫn tiếp tục gọi dependency đó, các thread và connection sẽ bị giữ lâu, request chờ tăng lên, retry tạo thêm tải và lỗi có thể lan sang những thành phần vốn vẫn khỏe. Khi nhiều dịch vụ cùng phụ thuộc vào một hệ thống đang suy yếu, một lỗi cục bộ có thể trở thành sự cố diện rộng.

**Circuit breaker (ngắt mạch)** là cơ chế bảo vệ một dịch vụ khỏi việc tiếp tục gọi một dependency đang thất bại hoặc phản hồi quá chậm. Khi điều kiện lỗi vượt ngưỡng, breaker chuyển sang trạng thái mở và từ chối nhanh các lời gọi mới trong một khoảng thời gian. Sau thời gian chờ, breaker cho phép một số lời gọi thử để kiểm tra dependency đã phục hồi chưa. Nếu các lời gọi thử thành công, breaker đóng lại; nếu thất bại, breaker tiếp tục mở.

Trong Operational Readiness, circuit breaker là một phần của thiết kế chịu lỗi khi dịch vụ phụ thuộc vào database, API bên ngoài, message broker hoặc nền tảng dùng chung. Cần xác định rõ lỗi nào kích hoạt breaker, hành vi khi breaker mở, cách dependency được kiểm tra lại và cách người vận hành nhận biết hệ thống đang suy giảm.

## 1. Vì sao cần circuit breaker?

Timeout giới hạn thời gian một lời gọi được phép chờ, nhưng nếu nhiều request liên tục gọi một dependency đang lỗi, hệ thống vẫn có thể tiêu tốn tài nguyên cho những lần gọi chắc chắn thất bại. Retry có thể giúp vượt qua lỗi thoáng qua, nhưng retry không giới hạn hoặc đồng loạt có thể làm dependency quá tải hơn.

Circuit breaker bổ sung một lớp bảo vệ:

- Ngừng gửi request mới tới dependency khi tỷ lệ lỗi hoặc độ trễ vượt ngưỡng.
- Trả lỗi nhanh để giải phóng thread, connection và tài nguyên của caller.
- Giảm số request vô ích tới dependency đang suy yếu.
- Tạo khoảng thời gian để dependency phục hồi.
- Cho phép kiểm tra phục hồi có kiểm soát thay vì để toàn bộ traffic quay lại cùng lúc.
- Kết hợp với fallback hoặc graceful degradation để duy trì phần chức năng vẫn có thể phục vụ an toàn.

Circuit breaker không sửa lỗi của dependency và không bảo đảm toàn bộ dịch vụ luôn hoạt động. Nó kiểm soát cách caller phản ứng khi dependency không đáp ứng. Nếu không có fallback, request bị breaker từ chối vẫn có thể thất bại đối với người dùng; lợi ích là lỗi được giới hạn và không tiếp tục làm cạn tài nguyên của hệ thống.

## 2. Ba trạng thái của circuit breaker

Circuit breaker thường có ba trạng thái:

| Trạng thái | Hành vi | Điều kiện chuyển trạng thái |
|---|---|---|
| **Closed (đóng)** | Cho phép lời gọi đi tới dependency và ghi nhận kết quả | Khi lỗi hoặc slow call vượt ngưỡng trong cửa sổ đo, chuyển sang Open |
| **Open (mở)** | Từ chối nhanh lời gọi mới, không gọi dependency | Sau thời gian chờ, chuyển sang Half-Open |
| **Half-Open (nửa mở)** | Cho phép một số lượng nhỏ lời gọi thử để đánh giá phục hồi | Nếu thử nghiệm đạt yêu cầu, chuyển Closed; nếu thất bại, quay lại Open |

Luồng chuyển trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure rate hoặc slow-call rate vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Các lời gọi thử thành công
    HalfOpen --> Open: Lời gọi thử thất bại hoặc chậm
~~~

### Closed

Ở trạng thái Closed, breaker hoạt động như một bộ theo dõi. Các lời gọi được chuyển tới dependency; kết quả được dùng để tính tỷ lệ lỗi, tỷ lệ lời gọi chậm hoặc một chỉ số khác đã cấu hình.

Không nên mở breaker chỉ vì một request thất bại nếu lưu lượng thấp hoặc lỗi không phản ánh tình trạng dependency. Thường cần có số lượng lời gọi tối thiểu và cửa sổ đo phù hợp trước khi đánh giá.

### Open

Ở trạng thái Open, lời gọi mới bị chặn ngay tại caller và thường nhận một lỗi riêng như circuit-open hoặc fallback đã định nghĩa. Thời gian phản hồi lúc này ngắn vì caller không phải chờ timeout tới dependency.

Trong trạng thái này, cần quyết định:

- Trả lỗi rõ ràng cho client hay cung cấp fallback.
- Có đưa công việc vào queue để xử lý sau hay không.
- Có được dùng cache hoặc dữ liệu gần nhất hay không.
- Request có thể thử lại sau hay cần người dùng thao tác lại.
- Có cần thông báo hoặc giảm tính năng trong giao diện không.

### Half-Open

Sau thời gian chờ, breaker cho phép một số lời gọi thử. Số lượng thử cần được giới hạn để tránh nhiều request cùng dồn về dependency ngay khi nó vừa phục hồi.

Nếu các lời gọi thử thành công và đáp ứng tiêu chí latency, breaker có thể đóng lại. Nếu lỗi hoặc chậm tiếp tục xảy ra, breaker mở lại và bắt đầu một chu kỳ chờ mới.

Half-Open không nên trở thành một đợt load test ngoài ý muốn. Hãy giới hạn số probe, concurrency và loại request được dùng để kiểm tra.

## 3. Chọn điều kiện kích hoạt breaker

Breaker cần dựa trên tín hiệu cho thấy dependency không còn đáp ứng ở mức chấp nhận được. Các điều kiện thường dùng:

- **Failure rate:** tỷ lệ lời gọi thất bại trong cửa sổ đo vượt ngưỡng.
- **Slow-call rate:** tỷ lệ lời gọi vượt ngưỡng thời gian được xem là quá chậm.
- **Minimum number of calls:** số lời gọi tối thiểu để tránh quyết định từ mẫu quá nhỏ.
- **Rolling window:** cửa sổ trượt theo số lượng lời gọi hoặc theo thời gian.
- **Consecutive failures:** số lỗi liên tiếp, hữu ích trong một số workload ít lưu lượng.
- **Dependency-specific signal:** lỗi kết nối, timeout, throttling hoặc quota từ dependency.

Ví dụ minh họa: trong cửa sổ 20 giây, chỉ đánh giá breaker khi có ít nhất 20 lời gọi; mở breaker nếu hơn 50% lời gọi thất bại hoặc hơn 60% lời gọi mất trên 800 ms. Các con số này không phải mặc định chung. Nhóm phải chọn dựa trên latency mục tiêu, traffic, timeout và đặc tính dependency.

### Phân loại lỗi chính xác

Không phải mọi exception đều có nghĩa dependency đang lỗi. Một lỗi validation do request không hợp lệ, lỗi nghiệp vụ như “đơn hàng không tồn tại” hoặc lỗi quyền của một người dùng không nên tự động làm breaker mở.

Nên phân loại:

| Loại kết quả | Có nên tính là lỗi breaker? | Lý do |
|---|---|---|
| Connection timeout, connection refused | Thường có | Dependency hoặc đường kết nối không đáp ứng |
| HTTP 5xx từ dependency | Thường có | Có thể phản ánh lỗi phía dependency |
| HTTP 429 / throttling | Tùy hợp đồng | Có thể do quota hoặc giới hạn tải; cần điều tiết phù hợp |
| HTTP 4xx do dữ liệu đầu vào | Thường không | Caller gửi request không hợp lệ, không chứng minh dependency suy yếu |
| Lỗi nghiệp vụ dự kiến | Thường không | Kết quả hợp lệ theo hợp đồng nghiệp vụ |
| Caller bị hủy request | Tùy nguyên nhân | Cần phân biệt hủy chủ động với timeout do hệ thống |
| Circuit-open exception | Không tính như lỗi dependency mới | Đây là quyết định chặn của breaker, không phải lời gọi tới dependency |

Nếu tính cả lỗi do caller tạo ra, breaker có thể mở dù dependency vẫn khỏe. Nếu loại trừ quá nhiều lỗi, breaker lại có thể không phản ứng khi dependency đang suy giảm. Quy tắc phân loại phải dựa trên hợp đồng API và được kiểm thử.

## 4. Cấu hình cửa sổ, ngưỡng và thời gian chờ

Một cấu hình circuit breaker thường có các tham số:

| Tham số | Ý nghĩa | Câu hỏi khi chọn |
|---|---|---|
| Failure rate threshold | Tỷ lệ lỗi để mở breaker | Bao nhiêu lỗi cho thấy dependency không còn đáng tin? |
| Slow-call duration threshold | Thời gian để phân loại lời gọi chậm | Mức latency nào ảnh hưởng tới ngân sách request? |
| Slow-call rate threshold | Tỷ lệ lời gọi chậm để mở breaker | Chậm ở mức nào và trong bao lâu thì cần ngắt? |
| Minimum number of calls | Số mẫu tối thiểu | Traffic có đủ để đánh giá trong cửa sổ không? |
| Sliding window size | Số lượng mẫu hoặc khoảng thời gian đo | Cần phản ứng nhanh hay ổn định trước nhiễu? |
| Wait duration in open state | Thời gian giữ trạng thái Open | Dependency cần bao lâu để có cơ hội phục hồi? |
| Permitted calls in half-open | Số lời gọi thử | Bao nhiêu probe đủ để đánh giá mà không gây tải? |
| Automatic transition | Có tự chuyển Open sang Half-Open không | Có cần cơ chế điều khiển hoặc probe riêng? |

Cửa sổ theo số lượng lời gọi phù hợp khi lưu lượng tương đối ổn định về số request. Cửa sổ theo thời gian hữu ích khi cần phản ứng trong một khoảng thời gian xác định. Với traffic thấp, cửa sổ theo số lượng có thể mất rất lâu mới đủ mẫu; với traffic đột biến, cửa sổ quá ngắn có thể mở breaker vì một đợt nhiễu ngắn.

Thời gian Open quá ngắn khiến breaker liên tục thử lại khi dependency chưa phục hồi. Quá dài làm chức năng bị chặn dù dependency đã khỏe. Có thể dùng thời gian chờ có điều chỉnh hoặc chiến lược backoff, nhưng cần bảo đảm probe không tạo thêm áp lực.

## 5. Circuit breaker cần phối hợp với timeout

Timeout giới hạn thời gian một lời gọi được phép chờ. Circuit breaker quyết định có nên tiếp tục gửi lời gọi tới dependency hay không. Hai cơ chế bổ sung cho nhau.

Nếu timeout quá dài, breaker chỉ nhận kết quả lỗi sau khi nhiều request đã giữ thread và connection trong thời gian lâu. Nếu timeout quá ngắn, lời gọi hợp lệ có thể bị coi là thất bại và breaker mở nhầm.

Khi thiết kế:

- Đặt timeout cho từng dependency theo latency phân phối và ngân sách end-to-end.
- Bảo đảm timeout của dependency không vượt quá thời gian caller còn có thể chờ.
- Dùng deadline propagation nếu nhiều tầng cùng xử lý một request.
- Phân biệt timeout kết nối, timeout đọc và deadline toàn request khi thư viện hỗ trợ.
- Theo dõi timeout riêng theo dependency và loại thao tác.
- Kiểm tra cancellation có giải phóng tài nguyên ở client và server hay không.

Ví dụ, nếu API gateway chỉ cho request tối đa 2 giây, service không nên dành 3 giây cho một lời gọi payment rồi mới trả kết quả. Ngân sách thời gian cần được chia cho xác thực, xử lý nghiệp vụ, dependency và serialization.

## 6. Phối hợp retry với circuit breaker

Retry hữu ích với lỗi tạm thời như mất kết nối ngắn hoặc throttling có thể phục hồi. Tuy nhiên, retry có thể làm tăng tải lên dependency và khiến sự cố nặng hơn.

Các nguyên tắc:

- Giới hạn số lần retry.
- Dùng exponential backoff và jitter để tránh retry đồng loạt.
- Chỉ retry lỗi có khả năng phục hồi.
- Chỉ retry thao tác idempotent hoặc có idempotency key.
- Tính tổng thời gian retry trong deadline của request.
- Tránh retry ở nhiều tầng cùng lúc nếu chưa tính tổng số lần gọi.
- Để circuit breaker chặn lời gọi khi dependency đã có dấu hiệu thất bại kéo dài.

Một thứ tự xử lý thường gặp là timeout cho mỗi lần gọi, retry có giới hạn cho lỗi tạm thời và circuit breaker theo dõi kết quả tổng thể. Tuy nhiên, vị trí breaker so với retry phụ thuộc vào mục tiêu: breaker có thể theo dõi từng lần thử hoặc toàn bộ logical call. Phải hiểu semantics của thư viện đang dùng để tránh một logical call tạo nhiều mẫu lỗi ngoài dự kiến.

Không retry một request chỉ vì breaker đang Open. Điều đó làm tăng tải ở caller và không cải thiện khả năng phục hồi dependency. Trả lỗi có thể thử lại sau, đưa công việc vào queue nếu an toàn hoặc dùng fallback đã thiết kế.

## 7. Fallback và graceful degradation

Khi breaker mở, dịch vụ cần hành vi được định nghĩa trước. Fallback có thể giữ trải nghiệm người dùng trong một số trường hợp, nhưng không phải mọi chức năng đều có thể thay thế an toàn.

Các dạng fallback:

- **Cached response:** trả dữ liệu gần nhất nếu độ mới của dữ liệu vẫn đáp ứng yêu cầu.
- **Default value:** dùng giá trị mặc định an toàn cho chức năng không quan trọng.
- **Queue for later:** tiếp nhận công việc và xử lý sau nếu nghiệp vụ cho phép, đồng thời thông báo trạng thái rõ.
- **Feature degradation:** tắt recommendation, analytics hoặc enrichment để giữ luồng chính.
- **Alternative provider:** chuyển sang dependency dự phòng nếu có cơ chế đồng bộ dữ liệu và chuyển đổi đã được kiểm chứng.
- **Explicit failure:** trả lỗi có thể hiểu được khi không thể hoàn thành thao tác an toàn.

Ví dụ, trang sản phẩm có thể hiển thị nội dung cơ bản khi recommendation engine lỗi. Nhưng một giao dịch thanh toán không nên giả vờ thành công chỉ vì payment provider không phản hồi. Với thao tác ghi, cần xác định liệu đã có side effect hay chưa trước khi retry hoặc chuyển sang phương án khác.

Fallback cần nêu rõ:

- Điều kiện được kích hoạt.
- Dữ liệu được dùng và giới hạn freshness.
- Tác động nghiệp vụ và thông báo cho người dùng.
- Khả năng tạo dữ liệu trùng hoặc mất dữ liệu.
- Cách đồng bộ hoặc xử lý bù khi dependency phục hồi.
- Thời gian tối đa được phép hoạt động ở chế độ suy giảm.

## 8. Phân biệt circuit breaker với bulkhead và rate limiter

Các mẫu chịu lỗi này thường được dùng cùng nhau nhưng giải quyết vấn đề khác nhau:

| Cơ chế | Mục tiêu | Ví dụ |
|---|---|---|
| Circuit breaker | Ngừng gọi dependency đang lỗi hoặc chậm | Tạm chặn Payment API khi failure rate vượt ngưỡng |
| Timeout | Giới hạn thời gian chờ | Không chờ database vô hạn |
| Retry with backoff | Thử lại lỗi tạm thời có kiểm soát | Thử lại một lần sau khoảng chờ tăng dần |
| Bulkhead | Cô lập tài nguyên giữa các nhóm request/dependency | Pool riêng cho payment và reporting |
| Rate limiter | Giới hạn tốc độ request | Không gửi quá quota tới provider |
| Load shedding | Từ chối tải không thiết yếu khi hệ thống quá tải | Từ chối request ưu tiên thấp |
| Health check | Báo trạng thái tiến trình hoặc khả năng nhận traffic | Readiness không thành công khi dependency critical không sẵn sàng |

Circuit breaker không thay thế bulkhead. Nếu nhiều dependency dùng chung một thread pool, các lời gọi tới dependency chậm vẫn có thể chiếm hết pool trước khi breaker mở. Bulkhead giới hạn phạm vi tài nguyên bị chiếm; breaker giới hạn việc tiếp tục gọi dependency đang suy yếu.

Rate limiter kiểm soát tải chủ động, trong khi breaker phản ứng với kết quả lỗi hoặc slow call. Dùng cả hai có thể bảo vệ dependency tốt hơn.

## 9. Phạm vi của breaker và cách tránh trạng thái không nhất quán

Breaker thường được đặt quanh một dependency hoặc một nhóm lời gọi có đặc tính tương tự. Không nên dùng một breaker toàn cục cho các dependency không liên quan, vì lỗi của một hệ thống có thể chặn nhầm hệ thống khác.

Những điểm cần xác định:

- Mỗi dependency có breaker riêng hay chia sẻ theo endpoint/operation?
- Breaker được tạo theo process, instance, tenant hay toàn cluster?
- Mỗi instance có trạng thái riêng hay có bộ điều khiển tập trung?
- Có cần tách breaker theo vùng hoặc credential không?
- Khi deploy hoặc restart, trạng thái breaker được khởi tạo thế nào?
- Các instance có thể cùng chuyển Half-Open và tạo một đợt probe lớn không?

Breaker theo từng instance đơn giản và tránh một control plane bổ sung, nhưng các instance có thể có trạng thái khác nhau. Một số instance có thể vẫn gọi dependency trong khi instance khác đã Open. Breaker tập trung có thể phối hợp tốt hơn nhưng lại tạo thêm dependency và điểm lỗi.

Đối với hầu hết ứng dụng, breaker cục bộ theo dependency là lựa chọn đơn giản. Nếu cần phối hợp toàn hệ thống, phải cân nhắc độ trễ đồng bộ, tính sẵn sàng của bộ điều khiển và hành vi khi mất kết nối tới control plane.

## 10. Observability cho circuit breaker

Người vận hành cần biết breaker đang ở trạng thái nào, vì sao nó chuyển trạng thái và người dùng bị ảnh hưởng ra sao.

Các metric hữu ích:

- Số lần chuyển trạng thái Closed, Open và Half-Open.
- Trạng thái hiện tại theo dependency và instance.
- Số lời gọi bị từ chối do breaker Open.
- Failure rate và slow-call rate trong cửa sổ đo.
- Số lời gọi Half-Open thành công/thất bại.
- Thời gian breaker ở trạng thái Open.
- Fallback invocation và fallback failure rate.
- Latency, timeout và error rate của dependency.
- Số request bị retry và tổng số lần thử.

Log chuyển trạng thái nên có dependency name, breaker name, trạng thái cũ/mới, lý do, số mẫu, failure rate, timestamp và correlation ID nếu phù hợp. Không ghi payload nhạy cảm hoặc credential.

Dashboard nên giúp trả lời:

- Dependency nào đang bị ngắt?
- Bao nhiêu dịch vụ hoặc instance đang chịu ảnh hưởng?
- Breaker mở vì lỗi kết nối, HTTP 5xx hay slow call?
- Fallback có đang hoạt động và có an toàn không?
- Dependency đã phục hồi đủ ổn định để đóng breaker chưa?

Alert cần phân biệt breaker mở trong thời gian ngắn với breaker mở kéo dài hoặc lặp lại liên tục. Một lần Open có thể là cơ chế bảo vệ hoạt động đúng; Open kéo dài ở dependency critical có thể là sự cố cần escalation.

## 11. Kiểm thử circuit breaker

Không nên chỉ kiểm tra rằng breaker chuyển trạng thái khi một mock trả lỗi. Cần kiểm tra hành vi thực tế của caller, tài nguyên, fallback và quá trình phục hồi.

Các tình huống nên thử:

1. Dependency hoạt động bình thường: breaker giữ Closed và request thành công.
2. Một lỗi đơn lẻ: breaker không mở quá nhạy khi chưa đủ mẫu.
3. Tỷ lệ lỗi vượt ngưỡng: breaker chuyển Open đúng điều kiện.
4. Dependency phản hồi chậm: slow-call policy hoạt động như dự kiến.
5. Khi Open: lời gọi mới bị từ chối nhanh, không tạo request tới dependency.
6. Sau wait duration: breaker chuyển Half-Open và chỉ cho phép số probe đã cấu hình.
7. Probe thành công: breaker đóng lại và traffic trở về bình thường.
8. Probe thất bại: breaker mở lại và không tạo retry storm.
9. Lỗi caller-side như validation hoặc authorization không làm breaker mở nhầm.
10. Fallback trả kết quả an toàn hoặc lỗi rõ ràng theo thiết kế.
11. Nhiều instance cùng phục hồi: không tạo đợt tải đột biến lên dependency.
12. Restart hoặc deploy: trạng thái và metric breaker không tạo hành vi bất ngờ.

Nên kiểm thử ở môi trường có thể kiểm soát lỗi dependency. Với thử nghiệm production, cần giới hạn phạm vi, có người điều phối, điều kiện dừng và phương án khôi phục. Không chủ động làm hỏng dependency dùng chung nếu chưa đánh giá blast radius.

## 12. Ví dụ: Payment API chậm và breaker mở

Order API gọi Payment API để xử lý thanh toán. Bình thường Payment API trả lời trong 250 ms. Khi provider gặp sự cố, p95 tăng lên 3 giây và một phần request timeout. Nếu Order API tiếp tục giữ thread và retry nhiều lần, connection pool có thể cạn, khiến cả luồng tra cứu đơn cũng chậm theo.

Nhóm cấu hình timeout cho từng lời gọi, retry tối đa một lần với backoff và circuit breaker theo dõi failure rate cùng slow-call rate. Khi vượt ngưỡng, breaker mở và Order API không tiếp tục gửi request mới tới Payment API trong khoảng chờ.

Hành vi nghiệp vụ khi breaker mở cần được xác định:

- Nếu giao dịch chưa được gửi tới provider, hệ thống có thể trả trạng thái tạm thời và cho phép thử lại sau.
- Nếu không biết provider đã xử lý giao dịch hay chưa, cần tra cứu trạng thái bằng idempotency key trước khi gửi lại.
- Không đánh dấu thanh toán thành công khi chưa có xác nhận.
- Có thể giữ đơn ở trạng thái chờ thanh toán nếu quy trình nghiệp vụ cho phép.
- Support Contact và người trực cần biết cách tra cứu các giao dịch đang chờ.

Sau thời gian Open, một số probe được phép kiểm tra Payment API. Nếu các probe thành công và latency trở lại trong giới hạn, breaker đóng lại. Nhóm vẫn cần theo dõi tỷ lệ giao dịch hoàn tất và xử lý các giao dịch pending còn tồn đọng.

## 13. Ví dụ cấu hình minh họa

Ví dụ dưới đây mô tả ý tưởng cấu hình, không gắn với một thư viện cụ thể:

~~~yaml
circuit_breakers:
  payment-api:
    failure_rate_threshold: 50
    slow_call_rate_threshold: 60
    slow_call_duration: 800ms
    minimum_number_of_calls: 20
    sliding_window:
      type: time
      duration: 20s
    wait_duration_in_open_state: 15s
    permitted_calls_in_half_open: 3
    automatic_transition: true
    record_failure:
      - connection_timeout
      - connection_refused
      - dependency_5xx
    ignore_failure:
      - validation_error
      - business_rejection
~~~

Các giá trị chỉ nhằm minh họa cấu trúc. Trước khi áp dụng, cần xác nhận thư viện có hỗ trợ đúng semantics của từng tham số, đơn vị thời gian, cách tính failure rate và cách xử lý exception. Không sao chép ngưỡng ví dụ vào production mà chưa thử với workload thật.

## 14. Những lỗi thiết kế thường gặp

- **Mở breaker chỉ vì một lỗi:** mẫu quá nhỏ dễ tạo false positive, đặc biệt với traffic thấp.
- **Không phân loại exception:** lỗi validation hoặc nghiệp vụ có thể làm breaker mở dù dependency khỏe.
- **Không đặt timeout:** caller vẫn chờ lâu trước khi breaker nhận được kết quả.
- **Retry không giới hạn:** retry làm dependency quá tải hơn và trì hoãn kết quả.
- **Retry khi breaker đang Open:** tạo tải vô ích ở caller và không giúp dependency phục hồi.
- **Half-Open cho quá nhiều request:** tạo burst ngay khi dependency vừa hồi phục.
- **Không có fallback rõ ràng:** breaker mở khiến người dùng nhận lỗi khó hiểu hoặc hệ thống xử lý dữ liệu không nhất quán.
- **Fallback không an toàn:** trả dữ liệu cũ hoặc giả lập thành công cho giao dịch quan trọng.
- **Dùng chung breaker cho nhiều dependency:** lỗi một dependency chặn nhầm các dependency khác.
- **Không theo dõi trạng thái breaker:** nhóm không biết vì sao request bị từ chối hoặc breaker mở bao lâu.
- **Không kiểm thử phục hồi:** chỉ kiểm tra trạng thái Open mà bỏ qua Half-Open và Closed.
- **Không xem xét phạm vi instance:** các instance đồng loạt probe có thể gây tải tăng đột biến.

## 15. Đưa circuit breaker vào Operational Readiness Review

ORR cần xác nhận circuit breaker được áp dụng ở đúng dependency, có cấu hình phù hợp, có hành vi suy giảm an toàn và có thể quan sát trong production.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Dependency scope | Dependency nào cần breaker và vì sao? | Dependency map, criticality và failure analysis |
| Trigger policy | Failure/slow-call threshold và window có căn cứ không? | Config, workload test và kết quả tuning |
| Error classification | Lỗi nào được tính, lỗi nào bị loại trừ? | Exception mapping, test cases và API contract |
| Timeout/retry | Timeout và retry có nằm trong deadline tổng không? | Timeout budget, retry policy và test result |
| Open behavior | Khi Open, request bị chặn và fallback ra sao? | Integration test, user-flow test và runbook |
| Half-Open | Probe có giới hạn và không tạo burst không? | State transition test và concurrency limit |
| Observability | Có metric, log và alert cho trạng thái breaker không? | Dashboard, alert rule và notification test |
| Recovery | Dependency phục hồi thì breaker đóng lại thế nào? | Recovery test, probe result và SLI evidence |
| Ownership | Ai nhận cảnh báo và phối hợp với dependency owner? | Service profile, on-call roster và escalation |
| Business impact | Người dùng được thông báo và giao dịch pending được xử lý ra sao? | Degradation policy, support guide và reconciliation procedure |

Nếu dependency critical chưa có timeout, breaker hoặc phương án giới hạn tác động, ORR cần ghi nhận rủi ro và người chịu trách nhiệm. Với giao dịch có side effect, phải có bằng chứng về idempotency hoặc cách xác định trạng thái trước khi retry.

## 16. Checklist triển khai circuit breaker

1. Đã xác định dependency dễ lỗi, chậm hoặc có quota giới hạn.
2. Có failure mode và tác động tới luồng người dùng.
3. Breaker được đặt theo dependency/operation có đặc tính tương tự.
4. Có timeout phù hợp với ngân sách thời gian end-to-end.
5. Có failure rate, slow-call rate, minimum calls và cửa sổ đo được giải thích.
6. Exception được phân loại để tránh tính lỗi caller-side thành lỗi dependency.
7. Open state từ chối nhanh và không gửi thêm request tới dependency.
8. Half-Open giới hạn probe và kiểm soát tải khi phục hồi.
9. Retry có giới hạn, backoff, jitter và idempotency phù hợp.
10. Fallback hoặc explicit failure được định nghĩa theo yêu cầu nghiệp vụ.
11. Bulkhead, rate limiter hoặc load shedding được xem xét khi cần cô lập tài nguyên.
12. Metric, log, dashboard và alert cho trạng thái breaker đã hoạt động.
13. Đã kiểm thử Closed, Open, Half-Open, recovery và lỗi caller-side.
14. Runbook nêu cách kiểm tra dependency, trạng thái breaker và xử lý giao dịch pending.
15. Owner, on-call và dependency escalation đã được xác nhận trong service profile.

Circuit breaker giúp dịch vụ ngừng tiêu tốn tài nguyên vào những lời gọi đang thất bại, tạo cơ hội cho dependency phục hồi và giới hạn lỗi lan truyền. Khi được kết hợp với timeout, retry có kiểm soát, isolation, fallback và quan sát phù hợp, cơ chế này trở thành bằng chứng quan trọng cho thấy dịch vụ đã chuẩn bị cách ứng phó khi dependency không đáp ứng trong production.
