# Circuit breaker với trạng thái closed, open và half-open

Circuit breaker (bộ ngắt mạch) là cơ chế bảo vệ một dịch vụ khi lời gọi đến thành phần phụ thuộc liên tục thất bại hoặc phản hồi quá chậm. Thay vì tiếp tục gửi mọi request đến một phụ thuộc đang suy yếu, circuit breaker tạm chặn lời gọi, trả lỗi có kiểm soát hoặc chuyển sang fallback. Sau một khoảng chờ, cơ chế cho phép một số ít request thăm dò để xác định phụ thuộc đã phục hồi hay chưa.

Circuit breaker thường có ba trạng thái: **closed**, **open** và **half-open**. Closed cho phép request đi qua và theo dõi kết quả; open chặn lời gọi trong thời gian nghỉ; half-open chỉ cho một lượng request giới hạn đi qua để kiểm tra khả năng phục hồi. Chuyển trạng thái đúng giúp ngăn lỗi lan rộng, giảm tải cho phụ thuộc và giới hạn thời gian người dùng phải chờ.

Trong kiểm thử độ tin cậy, cần xác minh không chỉ ngưỡng mở mạch mà cả cách bộ đếm được tính, hành vi khi có request đồng thời, thời gian ở trạng thái open, số request thăm dò ở half-open, fallback và bằng chứng phục hồi.

## 1. Vì sao cần circuit breaker?

Một dịch vụ thường gọi cơ sở dữ liệu, API bên ngoài, hệ thống định danh, dịch vụ thanh toán hoặc hàng đợi. Khi một phụ thuộc chậm hoặc không phản hồi, các request gọi nó có thể giữ luồng, kết nối và bộ nhớ lâu hơn bình thường. Nếu ứng dụng tiếp tục gọi với tốc độ cao, sự cố có thể lan sang các thành phần vốn vẫn khỏe.

Một chuỗi sự cố thường gặp:

1. Phụ thuộc bắt đầu phản hồi chậm hoặc trả lỗi.
2. Request của dịch vụ chính chờ phụ thuộc, làm tăng số thao tác đang xử lý và giữ connection pool.
3. Client timeout rồi retry, tạo thêm request đến dịch vụ chính.
4. Dịch vụ chính tiếp tục gọi phụ thuộc đang suy yếu, khiến tải và số request chờ tăng.
5. Luồng xử lý, pool hoặc hàng đợi của dịch vụ chính cạn tài nguyên; lỗi lan sang các chức năng khác.

Circuit breaker phát hiện tỷ lệ lỗi hoặc lời gọi chậm vượt ngưỡng rồi tạm dừng lời gọi mới đến phụ thuộc. Cơ chế này giúp:

- Giới hạn số request tiếp tục đi vào một phụ thuộc đang gặp sự cố.
- Giải phóng tài nguyên của dịch vụ gọi, tránh chờ vô hạn.
- Cho phụ thuộc thời gian phục hồi mà không phải xử lý thêm tải không cần thiết.
- Trả lỗi nhanh hoặc dùng fallback phù hợp để bảo vệ luồng nghiệp vụ.
- Tạo tín hiệu quan sát rõ ràng về sự cố và quá trình phục hồi.

Circuit breaker không sửa lỗi ở phụ thuộc, không bảo đảm dữ liệu đã ghi đúng và không thay thế timeout, retry có giới hạn, bulkhead hoặc xử lý lỗi nghiệp vụ. Nó chỉ kiểm soát việc gọi qua một ranh giới phụ thuộc dựa trên kết quả đã quan sát.

## 2. Ba trạng thái chính

| Trạng thái | Hành vi với request mới | Điều kiện chuyển trạng thái |
| --- | --- | --- |
| CLOSED | Cho phép lời gọi đi đến phụ thuộc; ghi nhận kết quả để đánh giá sức khỏe | Khi tỷ lệ lỗi hoặc tỷ lệ lời gọi chậm vượt ngưỡng trong cửa sổ đo, chuyển sang OPEN |
| OPEN | Chặn lời gọi đến phụ thuộc; trả lỗi nhanh hoặc thực hiện fallback | Sau thời gian chờ đã cấu hình, chuyển sang HALF-OPEN |
| HALF-OPEN | Chỉ cho phép số request thăm dò giới hạn đi qua; các request khác tiếp tục bị chặn hoặc dùng fallback | Nếu probe thành công đủ điều kiện, chuyển về CLOSED; nếu thất bại hoặc quá chậm, quay lại OPEN |

### CLOSED — cho phép và theo dõi

Ở trạng thái closed, circuit breaker hoạt động như một lớp giám sát quanh lời gọi phụ thuộc. Request được phép đi qua theo giới hạn tài nguyên và timeout của ứng dụng. Bộ ngắt mạch ghi nhận kết quả như thành công, lỗi được phân loại, timeout hoặc lời gọi quá chậm.

Không phải mọi phản hồi lỗi đều nên được tính là lỗi sức khỏe của phụ thuộc. Ví dụ, HTTP 400 do dữ liệu đầu vào không hợp lệ có thể là kết quả nghiệp vụ bình thường; HTTP 500 hoặc timeout có thể phản ánh sự cố dịch vụ. Quy tắc phân loại cần phù hợp với giao thức và hợp đồng của phụ thuộc.

Nếu tỷ lệ lỗi vượt ngưỡng nhưng số lời gọi còn quá ít, mở mạch ngay có thể tạo phản ứng quá nhạy. Vì vậy, nhiều triển khai kết hợp ngưỡng tỷ lệ với số lời gọi tối thiểu trong cửa sổ đánh giá.

### OPEN — chặn lời gọi

Khi chuyển sang open, circuit breaker từ chối nhanh các lời gọi mới đến phụ thuộc trong một khoảng thời gian. Ứng dụng có thể trả lỗi phù hợp, dùng cache hoặc dữ liệu thay thế nếu nghiệp vụ cho phép, đưa công việc vào hàng đợi an toàn hoặc hiển thị trạng thái tạm thời.

Open giúp tránh tiếp tục tiêu thụ luồng và kết nối cho một phụ thuộc đang lỗi. Tuy nhiên, fallback phải có giới hạn và không được giả vờ rằng thao tác đã thành công nếu dữ liệu chưa được ghi. Ví dụ, một trang danh mục có thể hiển thị dữ liệu cache cũ kèm trạng thái phù hợp; một giao dịch thanh toán không nên báo đã thanh toán khi phụ thuộc chưa xác nhận kết quả.

Khoảng chờ open thường được gọi là open duration hoặc reset timeout. Khi hết thời gian, circuit breaker chuyển sang half-open để kiểm tra. Một số hệ thống dùng khoảng chờ tăng dần hoặc có jitter sau các lần thất bại liên tiếp nhằm tránh nhiều instance cùng thăm dò đồng thời.

### HALF-OPEN — thăm dò có giới hạn

Half-open là giai đoạn thử xem phụ thuộc đã phục hồi chưa. Circuit breaker chỉ cấp một số permit hoặc giới hạn số lời gọi thăm dò đồng thời. Kết quả probe được dùng để quyết định:

- Nếu đủ số probe thành công và đáp ứng điều kiện độ trễ, mạch đóng lại (closed).
- Nếu probe thất bại hoặc quá chậm, mạch mở lại (open) và bắt đầu một khoảng chờ mới.
- Nếu kết quả chưa đủ hoặc probe còn đang chạy, trạng thái cần được giữ theo chính sách đã cấu hình; không mở toàn bộ lưu lượng chỉ vì một probe thành công.

Giới hạn probe ngăn phụ thuộc vừa phục hồi bị dồn một lượng lớn request ngay lập tức. Khi trở về closed, có thể cần tăng lưu lượng dần hoặc phối hợp với rate limit để tránh tạo đợt tải đột biến.

## 3. Luồng chuyển trạng thái

Một vòng đời phổ biến:

1. Bắt đầu ở CLOSED và ghi nhận kết quả các lời gọi.
2. Khi điều kiện lỗi đạt ngưỡng, chuyển sang OPEN và lưu thời điểm mở.
3. Trong OPEN, chặn lời gọi mới; hết thời gian chờ thì chuyển sang HALF-OPEN.
4. HALF-OPEN cấp permit cho số probe giới hạn.
5. Nếu probe đạt tiêu chí, chuyển về CLOSED và bắt đầu cửa sổ đo mới theo chính sách.
6. Nếu probe không đạt, chuyển về OPEN và đặt lại thời gian chờ.

Có thể mô tả các chuyển đổi cơ bản như sau:

    CLOSED --ngưỡng lỗi hoặc lời gọi chậm bị vượt--> OPEN
    OPEN --hết thời gian chờ--> HALF-OPEN
    HALF-OPEN --probe đạt điều kiện--> CLOSED
    HALF-OPEN --probe lỗi hoặc quá chậm--> OPEN

Việc chuyển trạng thái phải an toàn khi nhiều request hoàn tất cùng lúc. Ví dụ, nhiều thread cùng nhận thấy lỗi vượt ngưỡng không nên tạo nhiều lần mở mạch gây tranh chấp. Tương tự, trong half-open, bộ đếm permit phải bảo đảm chỉ số probe đồng thời không vượt giới hạn.

## 4. Chọn điều kiện mở mạch

Circuit breaker thường dùng một hoặc kết hợp nhiều tín hiệu:

- **Failure rate:** tỷ lệ lời gọi thất bại trong cửa sổ trượt hoặc cửa sổ theo số lượng mẫu.
- **Slow-call rate:** tỷ lệ lời gọi vượt ngưỡng thời gian xử lý dù cuối cùng có thể thành công.
- **Consecutive failures:** số lỗi liên tiếp, phù hợp với một số luồng có lưu lượng thấp nhưng có thể nhạy với nhiễu.
- **Minimum number of calls:** số lời gọi tối thiểu trước khi đánh giá tỷ lệ, tránh kết luận từ một vài mẫu.
- **Slow-call duration threshold:** thời gian để phân loại một lời gọi là chậm, thường liên hệ với deadline hoặc SLO của luồng nghiệp vụ.

Ví dụ cấu hình minh họa: trong cửa sổ 20 lời gọi gần nhất, nếu có ít nhất 10 lời gọi và tỷ lệ lỗi đạt 50%, circuit breaker chuyển sang open. Ngoài ra, nếu ít nhất 10 lời gọi được đánh giá và tỷ lệ lời gọi chậm vượt 60%, cũng có thể mở mạch. Đây là ngưỡng giả định để giải thích cách tính; hệ thống thực tế cần chọn giá trị theo lưu lượng, SLO và mức chịu lỗi.

Khi chọn ngưỡng, cần trả lời:

1. Những lỗi nào được tính là lỗi phụ thuộc? Có loại trừ lỗi đầu vào hoặc lỗi nghiệp vụ không?
2. Timeout ở client, gateway và lời gọi phụ thuộc được phân biệt thế nào?
3. Cửa sổ đo là số lượng mẫu hay khoảng thời gian? Dữ liệu cũ bị loại bỏ ra sao?
4. Có bao nhiêu lời gọi tối thiểu để đánh giá?
5. Lời gọi chậm được tính độc lập hay cũng được tính là thất bại?
6. Có phân biệt theo endpoint, vùng, tenant hoặc loại phụ thuộc không?

Không nên dùng một circuit breaker chung cho các phụ thuộc hoặc luồng nghiệp vụ có đặc tính khác nhau. Một endpoint đọc cache có thể chấp nhận fallback; thao tác ghi thanh toán có thể cần lỗi nhanh và tra cứu trạng thái. Tách circuit breaker theo ranh giới phụ thuộc và mục tiêu phù hợp giúp tránh một nhóm lỗi làm chặn các chức năng không liên quan.

## 5. Kết hợp circuit breaker với timeout, retry và bulkhead

Các cơ chế bảo vệ bổ sung cho nhau:

| Cơ chế | Vai trò | Điểm cần kiểm soát |
| --- | --- | --- |
| Timeout/deadline | Giới hạn thời gian một lời gọi được phép chờ | Đặt theo ngân sách thời gian đầu cuối; hủy hoặc kết thúc công việc khi phù hợp |
| Retry | Thử lại lỗi tạm thời | Giới hạn số lần, dùng backoff và jitter, chỉ retry thao tác an toàn |
| Circuit breaker | Tạm chặn lời gọi khi phụ thuộc không khỏe | Phân loại lỗi và đặt ngưỡng, thời gian open, probe |
| Bulkhead | Cô lập tài nguyên giữa các phụ thuộc hoặc nhóm công việc | Giới hạn thread, connection, concurrency hoặc queue riêng |
| Rate limit | Giới hạn tốc độ request đi vào một thành phần | Đặt giới hạn theo năng lực và mức ưu tiên |
| Fallback | Cung cấp hành vi thay thế khi không thể gọi phụ thuộc | Không báo thành công giả; xác định độ mới và tính đúng của dữ liệu thay thế |

Retry và circuit breaker cần phối hợp thứ tự rõ ràng. Nếu retry quá nhiều trước khi circuit breaker đánh giá kết quả, một thao tác có thể tạo nhiều request đến phụ thuộc đang lỗi. Nếu mỗi lớp trong chuỗi dịch vụ tự retry, tổng số lần gọi có thể nhân lên. Hãy xác định nơi sở hữu retry, tổng ngân sách thời gian và số lần thử tối đa.

Bulkhead đặc biệt hữu ích vì circuit breaker có thể cần thời gian để nhận đủ mẫu và mở mạch. Trong khoảng đó, giới hạn concurrency riêng cho phụ thuộc giúp một pool cạn không kéo sập toàn bộ ứng dụng. Khi circuit breaker open, các request bị chặn cũng không nên chiếm giữ tài nguyên chờ phụ thuộc.

## 6. Fallback và kết quả nghiệp vụ

Fallback là hành vi thay thế khi lời gọi phụ thuộc bị chặn hoặc thất bại. Fallback phải phù hợp với ý nghĩa nghiệp vụ:

- Với dữ liệu đọc ít nhạy thời gian, có thể dùng cache có giới hạn tuổi và hiển thị thời điểm dữ liệu được cập nhật.
- Với tìm kiếm hoặc đề xuất, có thể trả kết quả rút gọn hoặc thông báo chức năng tạm thời không sẵn sàng.
- Với công việc có thể trì hoãn, có thể ghi yêu cầu vào hàng đợi bền vững nếu việc tiếp nhận đã được xác nhận đúng hợp đồng.
- Với giao dịch tài chính hoặc thao tác ghi quan trọng, cần trả trạng thái chưa xác định hoặc thất bại có thể thử lại; không tự tạo xác nhận thành công khi chưa biết kết quả.

Nếu client timeout nhưng phụ thuộc đã hoàn tất giao dịch, retry có thể lặp thao tác. Dùng idempotency key hoặc operation ID để tra cứu và chống thực hiện trùng. Circuit breaker không thay thế kiểm soát idempotency và đối soát dữ liệu.

## 7. Kiểm thử trạng thái CLOSED

Mục tiêu là xác minh circuit breaker cho phép lưu lượng bình thường và chỉ mở khi tín hiệu đã định đạt ngưỡng.

Các bước kiểm thử:

1. Khởi tạo phụ thuộc khỏe và xác nhận circuit breaker ở closed.
2. Gửi tải bình thường; xác minh request được chuyển tiếp, kết quả được phân loại và bộ đếm tăng đúng.
3. Tạo một số lỗi dưới ngưỡng; xác minh mạch vẫn closed nếu chưa đủ điều kiện.
4. Tạo đủ số lỗi hoặc lời gọi chậm để vượt ngưỡng; xác minh mạch chuyển sang open.
5. Kiểm tra cửa sổ đo trượt, số lời gọi tối thiểu và cách loại mẫu cũ.
6. Gửi thêm request sau khi mạch mở; xác minh chúng không đi đến phụ thuộc.

Các trường hợp cần kiểm tra thêm: lỗi đầu vào không bị tính nhầm là lỗi sức khỏe phụ thuộc; lỗi mạng được phân loại đúng; request đang chạy khi mạch mở được xử lý theo chính sách; và nhiều request đồng thời không làm bộ đếm hoặc chuyển trạng thái sai.

## 8. Kiểm thử trạng thái OPEN

Khi mạch open, mục tiêu là bảo đảm lời gọi bị chặn nhanh, tài nguyên không bị giữ để chờ phụ thuộc và fallback trả đúng hợp đồng.

Kiểm tra:

- Request mới bị từ chối nhanh hoặc chuyển sang fallback theo cấu hình.
- Không phát sinh lời gọi mới đến phụ thuộc trong khoảng open, ngoại trừ các probe được thiết kế riêng nếu có.
- Thread, connection pool và hàng đợi của dịch vụ gọi không tăng do request đang chờ phụ thuộc.
- Client nhận lỗi hoặc kết quả fallback có thể hiểu và xử lý; không nhận xác nhận thành công giả.
- Thời gian open được đo đúng; việc thay đổi cấu hình hoặc khởi động lại không làm mạch đóng ngoài ý muốn.
- Metric và log ghi được trạng thái, lý do mở, thời điểm mở và số request bị chặn.

Nếu hệ thống chạy nhiều instance, cần xác định circuit breaker hoạt động cục bộ từng instance hay chia sẻ trạng thái. Với trạng thái cục bộ, một số instance có thể open trong khi instance khác vẫn gọi phụ thuộc. Điều này có thể chấp nhận nếu được thiết kế và giới hạn tải tổng; nếu không, cần cơ chế phối hợp hoặc rate limit ở lớp chung. Không giả định mọi instance tự động có cùng trạng thái.

## 9. Kiểm thử trạng thái HALF-OPEN

Half-open là nơi dễ xuất hiện lỗi cạnh tranh và quá tải khi phụ thuộc vừa hồi phục. Cần kiểm tra:

1. Mạch chỉ chuyển sang half-open sau khi hết thời gian chờ theo cấu hình.
2. Số permit probe và số lời gọi đồng thời không vượt giới hạn.
3. Request không có permit vẫn bị chặn hoặc dùng fallback.
4. Probe sử dụng thao tác an toàn, có thể xác định kết quả và không tạo dữ liệu nghiệp vụ ngoài ý muốn.
5. Probe thành công đủ điều kiện mới đóng mạch; một probe đơn lẻ không tự động mở toàn bộ lưu lượng nếu chính sách yêu cầu nhiều mẫu.
6. Probe lỗi hoặc quá chậm làm mạch mở lại và đặt lại thời gian chờ.
7. Khi nhiều instance cùng thăm dò, tổng tải probe vẫn nằm trong khả năng phụ thuộc.

Probe nên đại diện cho khả năng phụ thuộc thực hiện chức năng cần thiết, nhưng không nhất thiết phải là một giao dịch đầy đủ. Có thể dùng health endpoint chuyên biệt hoặc thao tác đọc nhẹ. Nếu probe chỉ kiểm tra tiến trình còn sống nhưng không kiểm tra đường phụ thuộc quan trọng, nó có thể báo khỏe sai.

## 10. Ví dụ diễn biến một chu kỳ circuit breaker

Giả sử dịch vụ đặt hàng gọi một dịch vụ định giá. Cấu hình minh họa:

| Tham số | Giá trị giả định |
| --- | --- |
| Cửa sổ đánh giá | 20 lời gọi gần nhất |
| Số lời gọi tối thiểu | 10 |
| Ngưỡng lỗi | 50% |
| Ngưỡng lời gọi chậm | 60% vượt 800 ms |
| Thời gian OPEN | 30 giây |
| Số probe HALF-OPEN | Tối đa 2 lời gọi đồng thời |
| Điều kiện đóng lại | 2 probe thành công trong giới hạn thời gian |

Trong trạng thái closed, dịch vụ gửi 12 lời gọi và có 7 lời gọi lỗi. Tỷ lệ lỗi là 7/12, khoảng 58,3%, vượt ngưỡng 50% và đã đủ 10 mẫu tối thiểu. Circuit breaker chuyển sang open. Các request tiếp theo bị chặn nhanh, không tiếp tục gọi dịch vụ định giá.

Sau 30 giây, mạch chuyển sang half-open. Tối đa hai probe được cấp permit. Nếu cả hai hoàn tất thành công dưới 800 ms, circuit breaker đóng lại và tiếp tục theo dõi cửa sổ mới. Nếu một probe timeout, mạch quay lại open và chờ thêm 30 giây hoặc thời gian theo chính sách tăng dần. Trong thời gian half-open, request thường vẫn dùng fallback hoặc nhận lỗi nhanh.

Đây là ví dụ về cách diễn giải tham số. Trong hệ thống thực tế, phải đo độ trễ phụ thuộc, lưu lượng, thời gian phục hồi và tác động người dùng để chọn ngưỡng phù hợp.

## 11. Quan sát và bằng chứng

Để giải thích vì sao circuit breaker chuyển trạng thái, cần thu thập:

- Trạng thái hiện tại và số lần chuyển giữa closed, open, half-open.
- Số lời gọi được phép đi qua, số lời gọi bị chặn, số probe và số fallback.
- Failure rate, slow-call rate, số mẫu trong cửa sổ và ngưỡng đã cấu hình.
- Độ trễ phụ thuộc p50/p95/p99, timeout và loại lỗi.
- Thời điểm mở, thời điểm hết open duration, thời điểm probe và thời điểm đóng lại hoặc mở lại.
- Số request đồng thời, pool sử dụng, queue depth và retry rate.
- Kết quả nghiệp vụ, idempotency và đối soát dữ liệu khi client timeout hoặc fallback.

Metric nên dùng nhãn có tập giá trị giới hạn như tên phụ thuộc, trạng thái circuit và loại kết quả. Tránh gắn request ID hoặc user ID làm nhãn metric. Dùng log hoặc trace có tương quan để điều tra một lần chuyển trạng thái cụ thể.

Một báo cáo kiểm thử cần chỉ ra: điều kiện gây lỗi, thời điểm ngưỡng được vượt, thời điểm mạch mở, số request bị chặn, hành vi fallback, kết quả probe và bằng chứng dịch vụ phụ thuộc đã phục hồi. Chỉ thấy trạng thái closed cuối cùng chưa đủ; cần chứng minh nó đóng sau các probe đạt tiêu chí và lưu lượng bình thường được khôi phục mà không tạo đợt lỗi mới.

## 12. Những lỗi thiết kế và kiểm thử thường gặp

- Ngưỡng quá thấp khiến circuit breaker mở do một vài lỗi nhất thời.
- Ngưỡng quá cao hoặc thiếu số mẫu tối thiểu khiến mạch mở quá muộn hoặc không mở.
- Phân loại mọi HTTP 4xx là lỗi phụ thuộc, làm mạch mở do request đầu vào không hợp lệ.
- Chỉ đo failure rate mà bỏ qua slow-call rate, khiến phụ thuộc chậm giữ tài nguyên lâu.
- Open duration quá ngắn làm probe liên tục và gây tải lên phụ thuộc chưa phục hồi.
- Half-open cho phép quá nhiều request, tạo đợt tải lớn ngay khi phụ thuộc vừa hoạt động lại.
- Retry ở nhiều tầng nhân số lời gọi và làm sai lệch cửa sổ đo.
- Fallback trả dữ liệu cũ hoặc xác nhận thành công sai với thao tác ghi.
- Trạng thái breaker cục bộ giữa các instance không được tính đến khi đánh giá tải tổng.
- Không kiểm tra request đang chạy, race condition và chuyển trạng thái đồng thời.
- Chỉ kiểm tra dashboard mà không đối chiếu request thực, dữ liệu và kết quả người dùng.

## 13. Checklist kiểm thử circuit breaker

- [ ] Closed cho phép request bình thường và ghi nhận đúng kết quả.
- [ ] Failure rate và slow-call rate được tính theo cửa sổ, số mẫu và phân loại lỗi đã định.
- [ ] Mạch mở đúng khi vượt ngưỡng; không mở do lỗi nghiệp vụ đã loại trừ.
- [ ] Open chặn lời gọi nhanh và không làm cạn tài nguyên dịch vụ gọi.
- [ ] Fallback hoặc lỗi trả về đúng hợp đồng nghiệp vụ.
- [ ] Hết thời gian open mới chuyển sang half-open.
- [ ] Half-open giới hạn số probe đồng thời và xử lý đúng request không có permit.
- [ ] Probe thành công đủ điều kiện mới đóng mạch; probe lỗi làm mở lại.
- [ ] Nhiều instance, request đồng thời và retry không tạo tải vượt giới hạn.
- [ ] Dữ liệu và thao tác ghi được đối soát, đặc biệt sau timeout và retry.
- [ ] Log, metric và trace cung cấp bằng chứng cho từng lần chuyển trạng thái.

Circuit breaker bảo vệ dịch vụ bằng cách kiểm soát lời gọi đến phụ thuộc theo trạng thái sức khỏe quan sát được. Khi closed, open và half-open được cấu hình, kiểm thử và đo lường đúng, hệ thống có thể giới hạn tác động của sự cố, thăm dò phục hồi với tải nhỏ và đưa lưu lượng trở lại có kiểm soát.
