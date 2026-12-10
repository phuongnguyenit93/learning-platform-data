# Ngưỡng lỗi, cửa sổ quan sát và điều kiện mở mạch

Circuit breaker (cơ chế ngắt mạch) bảo vệ một dịch vụ khỏi việc liên tục gọi tới phụ thuộc đang suy giảm. Khi phát hiện đủ dấu hiệu lỗi trong một khoảng quan sát, breaker chuyển sang trạng thái mở (OPEN) và từ chối hoặc chuyển hướng các lời gọi mới trong một thời gian. Sau khoảng chờ, breaker cho phép một số lời gọi thăm dò (HALF_OPEN) để xác minh phụ thuộc đã phục hồi. Nếu các lời gọi thăm dò đạt yêu cầu, breaker đóng lại (CLOSED); nếu tiếp tục thất bại, breaker mở lại.

Ba quyết định quan trọng là: lỗi nào được tính, cần quan sát bao nhiêu lời gọi trong khoảng thời gian nào, và bằng chứng nào đủ để thử mở mạch trở lại. Ngưỡng quá nhạy có thể ngắt mạch khi chỉ có một đợt lỗi ngắn; ngưỡng quá lỏng khiến hệ thống tiếp tục tiêu tốn tài nguyên vào phụ thuộc đã hỏng. Cửa sổ quá ngắn dễ phản ứng với nhiễu; cửa sổ quá dài làm chậm phát hiện. HALF_OPEN cho quá nhiều lời gọi có thể tạo một đợt tải mới lên phụ thuộc chưa ổn định.

Bài học này tập trung vào cách xác định ngưỡng lỗi, thiết kế cửa sổ quan sát và kiểm thử điều kiện mở, giữ mở, thử phục hồi và đóng mạch. Các giá trị cấu hình phải được suy ra từ SLI/SLO, đặc điểm lưu lượng, timeout, năng lực phụ thuộc và hậu quả nghiệp vụ của từng luồng.

## 1. Vai trò của circuit breaker trong độ tin cậy

Một lời gọi tới phụ thuộc có thể thất bại theo nhiều cách: kết nối bị từ chối, timeout, phản hồi lỗi, phản hồi quá chậm, giới hạn quota hoặc kết quả không hợp lệ. Nếu dịch vụ tiếp tục gửi lời gọi như bình thường, nó có thể giữ thread và connection, làm hàng đợi tăng, kích hoạt retry liên tục và kéo sự cố lan sang các thành phần khác.

Circuit breaker quan sát kết quả các lời gọi và điều khiển việc có cho phép lời gọi mới đi tiếp hay không. Nó thường phối hợp với:

- **Timeout:** giới hạn thời gian chờ một lời gọi.
- **Retry:** thử lại một số lỗi có thể hồi phục, trong giới hạn đã định.
- **Bulkhead:** giới hạn tài nguyên dành cho một phụ thuộc hoặc nhóm công việc.
- **Rate limiting:** giới hạn tốc độ yêu cầu.
- **Fallback:** cung cấp kết quả thay thế hoặc phản hồi suy giảm có kiểm soát.
- **Health/Readiness signal:** cung cấp thông tin sức khỏe cho bộ điều phối hoặc hệ thống định tuyến.

Circuit breaker không sửa lỗi của phụ thuộc và cũng không bảo đảm giao dịch nghiệp vụ thành công. Nó chỉ giúp giới hạn tác động của các lời gọi đang có nguy cơ thất bại hoặc chậm kéo dài. Vì vậy, kiểm thử phải đánh giá cả hai phía: breaker có bảo vệ dịch vụ gọi hay không, và hành vi từ chối/fallback có giữ được yêu cầu nghiệp vụ hay không.

### Ba trạng thái cơ bản

~~~text
             lỗi đủ ngưỡng
       +------------------------+
       |                        v
   CLOSED ------------------> OPEN
      ^                         |
      |                         | hết thời gian chờ
      |                         v
      +-------------------- HALF_OPEN
          probe đạt       probe thất bại
                               |
                               +------> OPEN
~~~

- **CLOSED:** lời gọi được phép đi tới phụ thuộc; breaker ghi nhận kết quả để đánh giá.
- **OPEN:** lời gọi mới bị chặn nhanh (fail fast), hoặc được xử lý bằng fallback đã định. Breaker không tiếp tục tạo tải lên phụ thuộc.
- **HALF_OPEN:** chỉ một số lời gọi thăm dò được phép đi qua. Kết quả của các lời gọi này quyết định đóng lại hay mở lại.

Tên trạng thái và chi tiết chuyển tiếp có thể khác giữa thư viện. Một số triển khai có thêm trạng thái như DISABLED, FORCED_OPEN hoặc METRICS_ONLY. Khi kiểm thử, cần đọc đúng semantics của thư viện và cấu hình thực tế; không suy luận hành vi chỉ từ tên trạng thái.

## 2. Xác định điều gì được tính là lỗi

Ngưỡng lỗi chỉ hữu ích khi định nghĩa mẫu số và cách phân loại kết quả rõ ràng. Không phải mọi phản hồi không thành công đều nên làm breaker mở mạch.

| Kết quả lời gọi | Có thể tính là lỗi? | Lý do cần xem xét |
|---|---|---|
| Connection refused hoặc reset | Thường có | Phụ thuộc không nhận hoặc không duy trì được kết nối |
| Timeout do phụ thuộc | Thường có | Lời gọi không hoàn tất trong ngân sách thời gian |
| HTTP 5xx từ phụ thuộc | Thường có | Phụ thuộc báo lỗi xử lý |
| HTTP 429 / quota exceeded | Tùy chính sách | Có thể phản ánh quá tải hoặc giới hạn hợp đồng |
| HTTP 4xx do dữ liệu đầu vào của client | Thường không | Không phản ánh sức khỏe của phụ thuộc |
| Lỗi xác thực do cấu hình sai | Tùy mục tiêu | Có thể là lỗi phụ thuộc kéo dài nhưng không phải lỗi quá tải |
| Kết quả nghiệp vụ từ chối hợp lệ | Thường không | Phụ thuộc vẫn hoạt động đúng hợp đồng |
| Phản hồi thành công nhưng quá chậm | Có thể tính là slow call | Dịch vụ vẫn trả lời nhưng vượt ngân sách latency |
| Request bị hủy do client rời đi | Tùy nguyên nhân | Cần phân biệt hủy do client với timeout hoặc hủy nội bộ |

Phân loại phải dựa trên ngữ nghĩa của từng phụ thuộc. Ví dụ, HTTP 404 khi tìm một tài nguyên không tồn tại có thể là phản hồi hợp lệ; nếu tính nó như lỗi sức khỏe, breaker có thể mở dù phụ thuộc đang hoạt động bình thường. Ngược lại, một số hệ thống trả HTTP 200 nhưng trong payload có mã lỗi kỹ thuật; chỉ nhìn status code sẽ bỏ sót lỗi.

Nên xây dựng một bảng phân loại lỗi cho từng lời gọi quan trọng:

- Lỗi nào cho thấy phụ thuộc không sẵn sàng?
- Lỗi nào do đầu vào hoặc quy tắc nghiệp vụ?
- Lỗi nào có thể retry an toàn?
- Lỗi nào phải trả ngay cho caller?
- Lỗi nào biểu thị phụ thuộc quá chậm dù cuối cùng vẫn thành công?
- Lỗi nào cần phát cảnh báo riêng nhưng không tham gia bộ đếm breaker?

Không nên gộp tất cả lỗi của toàn bộ hệ thống vào một breaker nếu các phụ thuộc hoặc luồng nghiệp vụ có đặc điểm khác nhau. Một lỗi ở dịch vụ gửi email không nên tự động làm ngắt các lời gọi tới cơ sở dữ liệu của chức năng thanh toán.

## 3. Chọn tín hiệu kích hoạt: số lỗi, tỷ lệ lỗi hay lời gọi chậm

Các chiến lược phổ biến gồm:

**Ngưỡng số lỗi liên tiếp (consecutive failures).** Breaker mở sau N lần thất bại liên tiếp. Cách này đơn giản, dễ giải thích và hữu ích khi lưu lượng đều hoặc lỗi liên tiếp có ý nghĩa. Tuy nhiên, nó có thể bỏ qua tình huống lỗi xen kẽ thành công, hoặc mở quá nhanh khi lưu lượng thấp.

**Ngưỡng tỷ lệ lỗi (failure rate).** Breaker tính tỷ lệ lời gọi thất bại trong một cửa sổ. Cách này phù hợp hơn khi lưu lượng thay đổi, nhưng cần số mẫu tối thiểu để tránh kết luận từ một vài request.

**Ngưỡng tỷ lệ lời gọi chậm (slow-call rate).** Breaker xem một lời gọi là chậm nếu thời gian hoàn tất vượt một ngưỡng latency. Khi tỷ lệ lời gọi chậm vượt ngưỡng trong cửa sổ, breaker có thể mở dù nhiều request vẫn trả thành công. Cách này bảo vệ tài nguyên trước phụ thuộc đang suy giảm nhưng chưa timeout.

**Ngưỡng kết hợp.** Một triển khai có thể mở khi tỷ lệ lỗi hoặc tỷ lệ lời gọi chậm vượt ngưỡng, với điều kiện số mẫu tối thiểu đã đạt. Cần xác định rõ phép kết hợp là OR hay AND theo semantics của thư viện.

| Chiến lược | Quy tắc giả định | Điểm mạnh | Rủi ro |
|---|---|---|---|
| Liên tiếp | 5 lỗi liên tiếp | Đơn giản, phản ứng nhanh | Nhạy với chuỗi lỗi ngắn; bỏ sót lỗi xen kẽ |
| Tỷ lệ lỗi | Ít nhất 20 lời gọi, lỗi từ 50% trong cửa sổ | Phù hợp với lưu lượng biến động | Phụ thuộc cách chọn cửa sổ và mẫu tối thiểu |
| Lời gọi chậm | Ít nhất 20 lời gọi, từ 60% vượt 800 ms | Phát hiện suy giảm latency | Ngưỡng latency phải gắn với ngân sách thời gian |
| Kết hợp | Đủ mẫu và lỗi từ 40% hoặc slow call từ 70% | Bao phủ lỗi và suy giảm chậm | Cần kiểm thử semantics của từng điều kiện |

Các số trong bảng chỉ để minh họa cách diễn đạt quy tắc, không phải cấu hình khuyến nghị chung.

## 4. Tính tỷ lệ lỗi và chọn số mẫu tối thiểu

Với cửa sổ có N lời gọi được đánh giá, trong đó F lời gọi được phân loại là lỗi:

\[
\text{Failure rate} = \frac{F}{N} \times 100\%
\]

Ví dụ, trong một cửa sổ có 40 lời gọi hợp lệ và 18 lời gọi thất bại:

\[
\frac{18}{40}\times 100\% = 45\%
\]

Nếu ngưỡng lỗi là 50%, riêng tỷ lệ này chưa kích hoạt breaker. Nhưng nếu cửa sổ tiếp tục trượt và các lỗi mới khiến tỷ lệ vượt 50%, điều kiện có thể được thỏa mãn.

**Minimum number of calls** (số lời gọi tối thiểu) ngăn breaker phản ứng với mẫu quá nhỏ. Giả sử cấu hình yêu cầu tối thiểu 20 lời gọi trong cửa sổ. Nếu chỉ có 3 lời gọi và cả 3 đều thất bại, tỷ lệ lỗi quan sát là 100%, nhưng breaker chưa nhất thiết mở vì chưa đủ mẫu. Khi lời gọi thứ 20 được ghi nhận, hệ thống mới có đủ cơ sở để đánh giá tỷ lệ theo quy tắc đã định.

Điều này đặc biệt quan trọng với dịch vụ có lưu lượng thấp. Nếu chỉ có một request mỗi phút, cửa sổ 10 giây có thể không có đủ mẫu để tính tỷ lệ. Trong trường hợp đó, có thể cần kết hợp ngưỡng lỗi liên tiếp, cửa sổ dài hơn hoặc một tín hiệu sức khỏe khác. Lựa chọn phải phù hợp với hậu quả của việc chặn nhầm và thời gian chấp nhận được trước khi phát hiện sự cố.

Số mẫu tối thiểu không nên đặt quá cao đến mức breaker không thể mở khi phụ thuộc đã hỏng. Cũng không nên đặt quá thấp để một lỗi ngẫu nhiên tạo ra chuyển trạng thái. Hãy đánh giá bằng dữ liệu lưu lượng thực tế, đặc biệt ở giờ thấp điểm và khi có phân phối traffic không đều.

### Mẫu số phải nhất quán

Cần xác định những lời gọi nào được đưa vào N. Một số triển khai loại bỏ các lời gọi bị bỏ qua, bị hủy hoặc không được gửi do breaker đang OPEN. Một số triển khai chỉ ghi nhận kết quả của lời gọi đã đi qua. Nếu nhóm tự tính failure rate từ gateway logs nhưng thư viện tính từ lời gọi bên trong client, hai tỷ lệ có thể khác nhau.

Ghi rõ:

- Một attempt hay một business request được tính là một lời gọi?
- Retry được tính riêng từng attempt hay gộp theo giao dịch?
- Lời gọi bị hủy trước khi gửi có nằm trong mẫu số không?
- Lời gọi bị breaker từ chối ở trạng thái OPEN có được tính vào failure rate không?
- Kết quả fallback có được tính là thành công của breaker hay thành công của phụ thuộc?
- Lời gọi probe trong HALF_OPEN có tham gia cửa sổ bình thường không?

Nếu không xác định những điểm này, ngưỡng “50% lỗi” có thể mang ý nghĩa khác nhau giữa dashboard, thư viện và báo cáo kiểm thử.

## 5. Thiết kế cửa sổ quan sát

Cửa sổ quan sát xác định phạm vi thời gian hoặc số lượng lời gọi được dùng để đánh giá sức khỏe phụ thuộc. Có một số kiểu thường gặp:

- **Count-based window:** đánh giá N lời gọi gần nhất.
- **Time-based window:** đánh giá các lời gọi trong T giây hoặc phút gần nhất.
- **Sliding window:** cửa sổ trượt theo thời gian hoặc theo từng lời gọi.
- **Bucketed window:** chia cửa sổ thành các bucket nhỏ để tổng hợp hiệu quả.
- **Consecutive-result window:** theo dõi chuỗi kết quả liên tiếp thay vì tỷ lệ trên toàn cửa sổ.

### Cửa sổ theo số lượng lời gọi

Cửa sổ theo số lượng ổn định về kích thước mẫu. Khi lưu lượng tăng, cửa sổ đại diện cho một khoảng thời gian ngắn hơn; khi lưu lượng giảm, nó đại diện cho một khoảng thời gian dài hơn.

Ưu điểm là dễ kiểm soát số mẫu. Nhược điểm là thời gian phát hiện thay đổi theo traffic. Nếu dịch vụ có 1.000 RPS, 50 lời gọi chỉ chiếm một phần rất nhỏ của một giây; nếu chỉ có 1 RPS, cùng 50 lời gọi cần gần một phút.

### Cửa sổ theo thời gian

Cửa sổ theo thời gian giới hạn độ tuổi của dữ liệu được xem xét. Nó giúp nhóm diễn đạt rõ “tỷ lệ lỗi trong 30 giây gần nhất”, nhưng số mẫu có thể rất ít ở thời điểm ít traffic.

Nếu dùng time-based window, cần minimum calls hoặc một quy tắc bổ sung cho low traffic. Không nên xem một cửa sổ có hai request là đủ đại diện cho tình trạng phụ thuộc, trừ khi hệ thống có yêu cầu phản ứng đặc biệt nhanh và đã chấp nhận rủi ro false positive.

### Sliding window và bucket

Sliding window cập nhật đánh giá khi có lời gọi mới hoặc khi thời gian trôi qua. Cửa sổ có thể dùng bộ đệm lưu kết quả từng lời gọi, hoặc các bucket thời gian để giảm chi phí lưu trữ và tính toán.

Bucket giúp tổng hợp hiệu quả nhưng tạo độ phân giải hữu hạn. Nếu bucket dài, lỗi mới có thể bị pha trộn với kết quả cũ trong cùng bucket. Nếu bucket ngắn, chi phí cập nhật và nhiễu có thể tăng. Cần hiểu cách thư viện làm tròn thời gian, loại bỏ bucket hết hạn và xử lý các bucket chưa đầy.

### Chọn độ dài cửa sổ theo mục tiêu

Cửa sổ ngắn giúp phát hiện nhanh nhưng nhạy với burst lỗi ngắn. Cửa sổ dài làm kết quả ổn định hơn nhưng có thể giữ ảnh hưởng của lỗi cũ sau khi phụ thuộc đã phục hồi. Chọn cửa sổ bằng cách cân nhắc:

1. Tốc độ gọi thấp nhất và cao nhất dự kiến.
2. Thời gian timeout của lời gọi.
3. Thời gian phụ thuộc thường cần để phục hồi sau sự cố.
4. Mức lỗi ngắn hạn mà SLO cho phép.
5. Thời gian chấp nhận được để bảo vệ caller.
6. Mức false open và delayed open có thể chấp nhận.
7. Độ trễ của metric và pipeline quan sát.

Không nên chọn cửa sổ chỉ vì đó là mặc định của một thư viện. Hãy kiểm tra nó bằng dữ liệu lưu lượng thực tế.

## 6. Phân biệt ngưỡng lỗi với ngưỡng lời gọi chậm

Một phụ thuộc có thể trả lời thành công nhưng quá chậm. Nếu mỗi lời gọi giữ thread, connection hoặc slot trong pool lâu hơn bình thường, dịch vụ gọi vẫn có thể cạn tài nguyên. Vì vậy, một số breaker theo dõi **slow-call duration** và **slow-call rate** bên cạnh failure rate.

Slow-call duration là thời gian được xem là quá chậm cho một lời gọi. Slow-call rate là tỷ lệ lời gọi vượt thời gian đó trong cửa sổ.

Ví dụ giả định:
- Ngưỡng lời gọi chậm: 700 ms.
- Cửa sổ có 50 lời gọi.
- 35 lời gọi mất hơn 700 ms.
- Slow-call rate = 70%.

Nếu ngưỡng slow-call rate là 60% và điều kiện minimum calls đã đạt, breaker có thể mở dù phần lớn lời gọi cuối cùng vẫn trả HTTP 200.

Ngưỡng latency cần được liên hệ với ngân sách thời gian của caller. Nếu API ngoài có timeout 1 giây, việc đặt slow-call threshold 2 giây là không hữu ích cho luồng đồng bộ đó vì caller đã hết thời gian chờ trước khi breaker đánh giá xong. Ngược lại, ngưỡng quá thấp có thể mở mạch với độ trễ vốn bình thường của phụ thuộc.

Cần đo latency ở đúng ranh giới lời gọi mà breaker bảo vệ. Nếu breaker bọc toàn bộ workflow gồm nhiều bước, thời gian đo có thể bao gồm cả xử lý nội bộ. Nếu breaker chỉ bọc một client call, latency phải phản ánh đúng thời gian của lời gọi đó.

## 7. Xác định điều kiện mở mạch

Một điều kiện mở mạch nên được viết thành quy tắc có thể kiểm tra. Ví dụ:

> Trong cửa sổ trượt 30 giây, chỉ đánh giá khi có ít nhất 25 lời gọi đã hoàn tất. Mở mạch nếu failure rate đạt từ 50% trở lên hoặc slow-call rate đạt từ 70% trở lên.

Quy tắc minh họa trên cần được điều chỉnh theo lưu lượng và yêu cầu của hệ thống. Khi cấu hình thực tế, xác định:

- Loại kết quả được tính là failure.
- Slow-call threshold và cách đo duration.
- Window type và window size.
- Minimum number of calls.
- Failure rate threshold.
- Slow-call rate threshold nếu có.
- Điều kiện kết hợp giữa các ngưỡng.
- Thời gian OPEN tối thiểu trước khi cho probe.
- Hành vi khi không có traffic hoặc dữ liệu trong cửa sổ.

### Ngưỡng theo lỗi liên tiếp

Với consecutive failures, breaker có thể mở sau một số lỗi liên tiếp. Cần xác minh thành công xen giữa có reset bộ đếm hay không, lỗi không được tính có ảnh hưởng đến chuỗi không và trạng thái được lưu ở đâu.

Ví dụ chuỗi:

~~~text
SUCCESS -> FAILURE -> FAILURE -> SUCCESS -> FAILURE
~~~

Nếu quy tắc yêu cầu 3 lỗi liên tiếp, chuỗi trên không mở mạch vì thành công ở giữa reset chuỗi. Nếu quy tắc dùng tỷ lệ lỗi trong cửa sổ, kết quả có thể khác. Hai cách không thể thay thế nhau.

### Ngưỡng kết hợp

Nếu breaker dùng failure rate và slow-call rate, cần xác định điều kiện là OR hay AND:

- OR: mở khi một trong hai tỷ lệ vượt ngưỡng.
- AND: chỉ mở khi cả hai tỷ lệ cùng vượt ngưỡng.
- Điều kiện nhiều tầng: có thể yêu cầu minimum calls, sau đó áp dụng một hay nhiều ngưỡng.

OR thường phản ứng với nhiều kiểu suy giảm hơn; AND có thể bỏ qua một tình huống chỉ có lỗi nhanh hoặc chỉ có lời gọi chậm. Không có quy tắc chung phù hợp cho mọi hệ thống. Kiểm thử phải chứng minh đúng logic cấu hình, bao gồm trường hợp một ngưỡng đạt và ngưỡng còn lại chưa đạt.

## 8. Trạng thái OPEN và thời gian giữ mở

Khi breaker chuyển OPEN, lời gọi mới thường bị từ chối nhanh để bảo vệ tài nguyên và tránh tiếp tục gây áp lực lên phụ thuộc. Hành vi cụ thể có thể là:

- Trả lỗi circuit-open cho caller.
- Chạy fallback có giới hạn.
- Trả dữ liệu cache nếu dữ liệu đủ mới.
- Đưa công việc vào hàng đợi nếu nghiệp vụ cho phép xử lý bất đồng bộ.
- Từ chối có kiểm soát và yêu cầu caller thử lại sau.

Không nên mặc định fallback luôn an toàn. Fallback phải tuân thủ hợp đồng nghiệp vụ: dữ liệu cũ có được phép không, thao tác ghi có thể xếp hàng không, caller có thể retry không và phản hồi có thể bị hiểu nhầm là giao dịch thành công không.

**Open duration** hoặc **wait duration in OPEN** xác định thời gian breaker giữ trạng thái mở trước khi cho phép kiểm tra phục hồi. Thời gian quá ngắn có thể tạo nhiều đợt probe trong lúc phụ thuộc chưa hồi phục; thời gian quá dài làm chậm khôi phục dù phụ thuộc đã khỏe.

Một số hệ thống dùng thời gian chờ tăng dần (exponential backoff) hoặc thêm jitter giữa các lần mở lại để tránh nhiều instance cùng probe vào một thời điểm. Nếu dùng jitter, cần ghi cấu hình và kiểm tra trong phạm vi thời gian phù hợp thay vì kỳ vọng mọi instance chuyển trạng thái cùng một millisecond.

Trong trạng thái OPEN, hãy đo:
- Số lời gọi bị từ chối nhanh.
- Số lần fallback được thực hiện và tỷ lệ fallback thành công.
- Latency phía caller khi breaker từ chối.
- Lượng traffic thực sự còn đi tới phụ thuộc.
- Thời gian từ khi mở mạch tới khi bắt đầu probe.
- Số lần breaker mở lại trong một cửa sổ dài.

Một breaker có thể mở đúng nhưng vẫn không bảo vệ được hệ thống nếu caller liên tục retry lỗi circuit-open hoặc fallback tiếp tục gọi cùng phụ thuộc qua một đường khác.

## 9. Điều kiện chuyển sang HALF_OPEN

Sau khi hết thời gian chờ, breaker có thể chuyển sang HALF_OPEN để thử xem phụ thuộc đã phục hồi chưa. Đây là giai đoạn nhạy cảm: nếu cho quá nhiều request đi qua, phụ thuộc chưa ổn định có thể bị quá tải trở lại.

Các tham số quan trọng:

- **Permitted calls in HALF_OPEN:** số lời gọi thăm dò được cho phép.
- **Probe timeout:** thời gian tối đa chờ kết quả probe.
- **Success threshold:** số lượng hoặc tỷ lệ probe thành công cần thiết để đóng lại.
- **Failure threshold:** số probe thất bại có thể khiến breaker mở lại.
- **Maximum wait in HALF_OPEN:** thời gian tối đa cho giai đoạn thử, tránh kẹt trạng thái.
- **Concurrency limit:** số probe đồng thời.
- **Reset behavior:** cách xử lý kết quả chưa hoàn tất, bị hủy hoặc timeout.

Một chính sách ví dụ:
1. Sau 20 giây OPEN, chuyển sang HALF_OPEN.
2. Cho tối đa 3 probe đi qua.
3. Chỉ đóng khi cả 3 probe thành công và hoàn tất trong latency threshold.
4. Nếu có probe thất bại hoặc quá thời hạn, quay lại OPEN thêm một khoảng chờ.

Đây chỉ là ví dụ minh họa. Một triển khai khác có thể cho phép 10 probe và dùng tỷ lệ thành công. Cần kiểm tra chính xác thư viện sử dụng: một số triển khai chuyển trạng thái dựa trên số probe đã hoàn tất, số lỗi liên tiếp hoặc tỷ lệ kết quả trong một cửa sổ riêng.

### Probe phải đại diện cho lời gọi thật

Probe nên kiểm tra đúng phụ thuộc và thao tác cần bảo vệ. Một TCP connect thành công không chứng minh database có thể thực hiện truy vấn cần thiết. Một endpoint health nhẹ có thể không đi qua cùng pool, shard hoặc đường xử lý với lời gọi nghiệp vụ.

Tuy nhiên, probe cũng không nên tạo tác động nghiệp vụ thật nếu không cần. Có thể dùng thao tác đọc an toàn, truy vấn kiểm tra nhẹ hoặc giao dịch thử có thể rollback. Với phụ thuộc bên ngoài, dùng sandbox hoặc endpoint health được nhà cung cấp hỗ trợ khi phù hợp.

### Xử lý probe đồng thời

Nếu mỗi instance dịch vụ có breaker riêng, nhiều instance có thể cùng chuyển HALF_OPEN và gửi probe đồng thời. Khi hệ thống có hàng trăm instance, tổng lượng probe có thể lớn hơn nhiều so với giới hạn trên một breaker.

Cần xem xét:
- Số instance có breaker độc lập.
- Số probe mỗi instance.
- Có jitter hoặc điều phối tập trung không.
- Probe có dùng chung connection pool với traffic bình thường không.
- Phụ thuộc có giới hạn request hoặc quota thấp không.

Một giới hạn “2 probe mỗi breaker” không đồng nghĩa tổng tải probe chỉ là 2 request trên toàn hệ thống.

## 10. Điều kiện đóng lại và mở lại

Breaker chỉ nên đóng khi có đủ bằng chứng phụ thuộc phục hồi. Một probe thành công đơn lẻ có thể chỉ là một kết quả may mắn trong khi phụ thuộc vẫn dao động.

Có thể yêu cầu:
- Một số lượng probe thành công liên tiếp.
- Tỷ lệ thành công đạt ngưỡng trong nhóm probe.
- Latency của probe nằm dưới slow-call threshold.
- Không có timeout hoặc lỗi kỹ thuật.
- Một khoảng thời gian HALF_OPEN không xuất hiện lỗi.
- Các chỉ số độc lập của phụ thuộc cũng ở trạng thái phù hợp, nếu chính sách yêu cầu.

Khi probe thất bại, breaker thường quay về OPEN và bắt đầu lại thời gian chờ. Một số hệ thống tăng dần thời gian chờ sau nhiều lần thất bại. Hãy xác định cách bộ đếm được reset khi đóng, khi mở lại và khi instance khởi động lại.

Cần tránh hai lỗi:
- **Premature close:** đóng quá sớm, traffic bình thường dồn về phụ thuộc chưa phục hồi và breaker mở lại ngay.
- **Stuck open:** giữ OPEN dù phụ thuộc đã phục hồi do probe không chạy, probe sai đường hoặc điều kiện đóng quá nghiêm ngặt.

Trong kiểm thử, theo dõi số lần chuyển trạng thái và khoảng thời gian ở từng trạng thái. Một chuỗi CLOSED → OPEN → HALF_OPEN → OPEN lặp lại liên tục có thể cho thấy ngưỡng, cửa sổ hoặc recovery policy chưa phù hợp.

## 11. Kết hợp circuit breaker với timeout, retry và bulkhead

Circuit breaker cần được đặt trong một chuỗi bảo vệ có thứ tự rõ ràng. Một luồng gọi thường có dạng:

~~~text
Caller
  |
  v
Rate limit / admission control
  |
  v
Bulkhead (giới hạn concurrency)
  |
  v
Circuit breaker
  |
  v
Timeout
  |
  v
Dependency
~~~

Thứ tự thực tế phụ thuộc thư viện và mục tiêu. Một số stack bọc timeout bên ngoài breaker; một số đặt retry trong breaker hoặc ngoài breaker. Cách bọc quyết định breaker đếm một business request hay từng attempt, và timeout nào được ghi nhận.

### Retry có thể làm ngưỡng bị kích hoạt nhanh hơn

Giả sử một request được retry tối đa 3 lần. Nếu breaker đếm từng attempt, một business request có thể đóng góp 3 lỗi vào cửa sổ. Nếu breaker bọc toàn bộ retry policy và chỉ quan sát kết quả cuối, nó có thể ghi nhận một lỗi cho cùng request. Cả hai cách đều có thể hợp lý, nhưng ngưỡng phải được hiệu chỉnh theo đơn vị mà breaker thực sự đếm.

Retry khi breaker OPEN thường không có ích. Caller có thể nhận circuit-open nhanh rồi thử lại liên tục, tạo tải lên chính dịch vụ gọi. Cần dùng backoff, jitter, retry budget và hướng dẫn Retry-After nếu hợp đồng hỗ trợ.

### Timeout và slow-call threshold

Timeout phải phù hợp với ngân sách latency đầu cuối. Nếu timeout dài hơn deadline của caller, caller có thể đã bỏ cuộc trong khi lời gọi vẫn giữ tài nguyên. Nếu timeout quá ngắn, breaker có thể đếm lỗi do cấu hình timeout không phù hợp.

Slow-call threshold thường nên thấp hơn hoặc có quan hệ rõ với timeout. Ví dụ, nếu timeout là 1.000 ms, slow threshold có thể được đặt thấp hơn để phát hiện suy giảm trước khi timeout hàng loạt. Con số cụ thể cần dựa trên latency baseline và SLO.

### Bulkhead bảo vệ tài nguyên cục bộ

Breaker OPEN ngăn lời gọi mới tới phụ thuộc, nhưng trong khi breaker còn CLOSED, nhiều lời gọi chậm vẫn có thể chiếm hết thread hoặc connection. Bulkhead giới hạn số lời gọi đồng thời để lỗi ở một phụ thuộc không chiếm toàn bộ tài nguyên của caller.

Kiểm thử kết hợp breaker và bulkhead cần xác minh:
- Lời gọi bị chặn ở đâu khi bulkhead đầy.
- Lỗi bulkhead có bị tính vào breaker hay không.
- Queue chờ có giới hạn không.
- Khi breaker OPEN, slot bulkhead được giải phóng đúng không.
- Một phụ thuộc lỗi không làm cạn pool dành cho chức năng khác.

## 12. Kiểm thử ngưỡng và cửa sổ bằng chuỗi kết quả có kiểm soát

Để xác minh cấu hình, hãy tạo chuỗi kết quả có chủ đích và tính trước trạng thái mong đợi. Không chỉ kiểm tra “breaker đã mở” sau khi làm phụ thuộc ngừng hoạt động; cần kiểm tra các ranh giới ngay dưới, đúng bằng và ngay trên ngưỡng.

Giả sử cấu hình minh họa:
- Cửa sổ trượt: 20 lời gọi gần nhất.
- Minimum calls: 10.
- Failure rate threshold: 50%.
- Slow-call threshold: 500 ms.
- Slow-call rate threshold: 60%.

Bộ ca thử có thể gồm:

| Ca thử | Chuỗi hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| Chưa đủ mẫu | 5/5 lỗi | Chưa đánh giá vì chưa đủ 10 lời gọi |
| Ngay dưới ngưỡng | 4/10 lỗi | CLOSED nếu không có điều kiện khác |
| Đúng ngưỡng | 5/10 lỗi | Mở hay không phụ thuộc toán tử ngưỡng (>= hay >); phải xác minh |
| Trên ngưỡng | 6/10 lỗi | OPEN nếu điều kiện minimum calls đạt |
| Thành công xen giữa | Lỗi và thành công đan xen nhưng tỷ lệ dưới ngưỡng | Không mở theo failure-rate policy |
| Lời gọi chậm | 7/10 lời gọi vượt 500 ms | OPEN nếu slow-call rate threshold là 60% |
| Lỗi không được tính | Nhiều phản hồi 4xx nghiệp vụ | Không tăng failure count nếu được phân loại là kết quả hợp lệ |
| Cửa sổ trượt | Lỗi cũ lần lượt rời khỏi cửa sổ | Tỷ lệ được tính lại theo đúng mẫu còn hiệu lực |

Cần xác minh toán tử biên. Cấu hình “50%” có thể được triển khai là mở khi tỷ lệ lớn hơn 50% hoặc lớn hơn/bằng 50%. Khác biệt này có thể làm bài thử biên thất bại dù dashboard hiển thị cùng một giá trị làm tròn.

Khi test sliding window, gửi các kết quả theo thứ tự và thời gian có kiểm soát để xác định chính xác lúc một mẫu rời cửa sổ. Với bucketed window, kiểm tra ranh giới bucket và độ trễ cập nhật. Đừng chỉ dùng sleep cố định nếu thư viện cung cấp clock giả hoặc scheduler có thể điều khiển trong unit/integration test.

## 13. Kiểm thử trạng thái HALF_OPEN

Các ca thử HALF_OPEN cần bao phủ cả thành công, thất bại, timeout và concurrency:

1. Khi OPEN hết thời gian, breaker cho phép đúng số probe đã cấu hình.
2. Lời gọi thường vượt quá permit bị từ chối hoặc chờ theo semantics đã định.
3. Probe thành công đủ điều kiện thì breaker chuyển CLOSED.
4. Probe thất bại khiến breaker trở lại OPEN.
5. Probe timeout được phân loại đúng và không giữ trạng thái vô hạn.
6. Probe bị hủy được xử lý theo chính sách xác định.
7. HALF_OPEN không cấp quá số permit khi nhiều thread cùng yêu cầu.
8. Nếu không có traffic, cơ chế kiểm tra phục hồi có hoạt động chủ động hay chỉ chờ lời gọi thật?
9. Khi nhiều instance chuyển HALF_OPEN, tổng probe có nằm trong giới hạn phụ thuộc?
10. Khi ứng dụng restart trong HALF_OPEN, trạng thái được khôi phục hoặc reset theo thiết kế.

Cần kiểm tra trường hợp kết quả probe đến trễ sau khi breaker đã đổi trạng thái. Ví dụ, một probe bắt đầu ở HALF_OPEN nhưng hoàn tất sau khi timeout nội bộ đã khiến breaker quay lại OPEN. Thư viện phải xử lý kết quả muộn theo quy tắc rõ ràng và không đóng breaker dựa trên một kết quả không còn thuộc thế hệ probe hiện tại.

Một số triển khai dùng generation number hoặc token để phân biệt probe của lần HALF_OPEN này với lần kế tiếp. Dù thư viện dùng cơ chế nào, test nên chứng minh kết quả cũ không ghi đè trạng thái mới.

## 14. Đánh giá false open và delayed open

Hai sai lệch quan trọng:

- **False open:** breaker mở khi phụ thuộc vẫn đủ khỏe, thường do ngưỡng quá nhạy, cửa sổ quá ngắn hoặc lỗi nghiệp vụ bị phân loại nhầm.
- **Delayed open:** breaker mở quá muộn khi phụ thuộc đã suy giảm, thường do cửa sổ quá dài, minimum calls quá cao hoặc chỉ số lỗi không phản ánh slow calls.

Để đánh giá, dùng dữ liệu lưu lượng đại diện và tạo các chuỗi lỗi khác nhau:
- Burst lỗi ngắn rồi phục hồi.
- Lỗi rải rác xen kẽ thành công.
- Lỗi tăng dần theo thời gian.
- Phụ thuộc chậm nhưng chưa timeout.
- Lưu lượng thấp với tỷ lệ lỗi cao.
- Lưu lượng cao với cùng tỷ lệ lỗi nhưng số lỗi tuyệt đối lớn.
- Một partition hoặc endpoint lỗi trong khi phần còn lại khỏe.

So sánh thời điểm phụ thuộc bắt đầu suy giảm, thời điểm breaker mở và lượng tài nguyên đã tiêu tốn trong khoảng đó. Đồng thời đo thời gian breaker đóng lại sau khi phụ thuộc phục hồi. Mục tiêu là tìm điểm cân bằng giữa bảo vệ nhanh và tránh ngắt nhầm.

Không tối ưu chỉ theo một metric. Giảm false open bằng cách tăng minimum calls có thể làm delayed open nghiêm trọng hơn ở giờ thấp điểm. Tăng tốc độ mở bằng cách hạ threshold có thể làm breaker dao động khi lỗi ngắn. Hãy đánh giá theo nhiều profile lưu lượng.

## 15. Nhiều instance và trạng thái breaker phân tán

Nhiều hệ thống tạo một breaker riêng cho mỗi process hoặc mỗi client instance. Khi đó, mỗi breaker có cửa sổ, bộ đếm và thời gian OPEN riêng. Kết quả là một số instance có thể OPEN trong khi instance khác vẫn CLOSED.

Cần xác định:
- Breaker được chia sẻ theo process, connection pool, dependency endpoint, tenant hay toàn cụm?
- Trạng thái có được đồng bộ giữa các instance không?
- Khi autoscaling tạo instance mới, breaker bắt đầu CLOSED hay nhận trạng thái hiện tại?
- Instance restart có xóa cửa sổ và bộ đếm không?
- Một instance OPEN có thể tiếp tục gọi phụ thuộc qua một client hoặc route khác không?
- HALF_OPEN probes được phân tán hay tập trung?

Breaker cục bộ thường đơn giản và tránh phụ thuộc vào kho trạng thái trung tâm, nhưng tổng probe và traffic còn lại có thể khó dự đoán. Breaker phân tán có thể phối hợp tốt hơn nhưng thêm độ trễ, phụ thuộc và một nguồn lỗi mới. Không có lựa chọn đúng cho mọi kiến trúc; bài kiểm thử phải phản ánh cách triển khai thực tế.

Một thử nghiệm hữu ích là làm phụ thuộc lỗi trong khi nhiều instance nhận traffic, sau đó so sánh:
- Thời điểm từng breaker chuyển OPEN.
- Số request tiếp tục tới phụ thuộc sau khi instance đầu tiên đã OPEN.
- Tổng số probe khi các instance chuyển HALF_OPEN.
- Khả năng các instance hội tụ về trạng thái CLOSED sau phục hồi.
- Hành vi khi một instance mới được tạo giữa thời gian phụ thuộc đang lỗi.

## 16. Quan sát và bằng chứng cần thu thập

Một dashboard chỉ hiển thị trạng thái OPEN/CLOSED không đủ để giải thích tại sao breaker chuyển trạng thái. Hãy thu thập metric, event và log có thể đối chiếu.

| Nhóm | Tín hiệu nên thu |
|---|---|
| Trạng thái | Current state, số lần chuyển CLOSED/OPEN/HALF_OPEN |
| Lời gọi | Attempt count, success count, failure count, ignored count |
| Cửa sổ | Sample count, failure rate, slow-call rate, window size |
| Thời gian | Call latency histogram, open duration, time to half-open, recovery time |
| HALF_OPEN | Permits, probe started/completed/failed/timed out |
| Tác động caller | Rejected calls, fallback count, caller latency, queue depth |
| Phụ thuộc | Availability, latency, error codes, saturation và quota |
| Phạm vi | Instance ID, dependency name, route, tenant hoặc partition |

Nên phát sự kiện khi breaker đổi trạng thái, gồm:
- Thời điểm và trạng thái cũ/mới.
- Lý do chuyển trạng thái.
- Sample count và các tỷ lệ tại thời điểm đánh giá.
- Ngưỡng cấu hình và loại cửa sổ.
- Instance hoặc dependency được bảo vệ.
- Run ID hoặc correlation ID nếu đang kiểm thử.

Không nên dùng correlation ID riêng lẻ làm nhãn metric có cardinality cao. Dùng metric với nhãn giới hạn như dependency, route group và instance; giữ correlation ID chi tiết trong log hoặc trace.

Khi điều tra, đối chiếu metric của breaker với metric phụ thuộc và kết quả phía caller. Nếu breaker mở đúng lúc dependency timeout tăng, đó là bằng chứng phù hợp. Nếu breaker mở trong khi dependency vẫn khỏe và lỗi chủ yếu là 4xx nghiệp vụ, cần xem lại phân loại lỗi.

## 17. Ví dụ cấu hình trung lập và cách đọc

Đoạn YAML dưới đây chỉ là mô hình cấu hình minh họa, không phải schema của một thư viện cụ thể:

~~~yaml
circuit_breaker:
  dependency: payment-provider
  failure_classification:
    count_timeouts: true
    count_connection_errors: true
    count_server_errors: true
    count_business_4xx: false
  sliding_window:
    type: COUNT_BASED
    size: 40
    minimum_calls: 20
  opening_conditions:
    failure_rate_percent: 50
    slow_call_duration_ms: 700
    slow_call_rate_percent: 60
    combine_with: OR
  open_state:
    wait_duration_seconds: 15
  half_open:
    permitted_calls: 3
    maximum_wait_seconds: 5
    require_all_probes_successful: true
  safety:
    call_timeout_ms: 1000
    one_probe_per_permit: true
~~~

Cần xác minh các ý nghĩa sau khi ánh xạ sang cấu hình thư viện thật:

- Size là số lời gọi hay số bucket?
- Minimum calls được áp dụng trước cả failure rate và slow-call rate hay chỉ một điều kiện?
- Tỷ lệ mở dùng lớn hơn hay lớn hơn/bằng?
- Timeout của lời gọi có được tính là failure và slow call đồng thời không?
- Lời gọi bị bỏ qua có nằm trong mẫu số?
- Wait duration bắt đầu từ lúc trạng thái OPEN được đặt hay sau khi lời gọi đang chạy kết thúc?
- Permitted calls là tổng số probe hay số probe đồng thời?
- Điều kiện tất cả probe thành công có thực sự được thư viện hỗ trợ hay cần mô phỏng bằng policy riêng?

Một cấu hình chỉ nên được chấp nhận sau khi semantics của từng trường đã được xác minh bằng test hoặc tài liệu của thư viện.

## 18. Kịch bản kiểm thử đầu cuối

Giả sử dịch vụ đơn hàng gọi payment-provider qua một client có circuit breaker. SLO yêu cầu latency và availability của luồng thanh toán nằm trong giới hạn. Phụ thuộc có thể gặp timeout hoặc trả 5xx khi quá tải.

### Chuẩn bị

1. Ghi lại cấu hình breaker, timeout, retry, bulkhead và fallback.
2. Xác định các lỗi được tính, cửa sổ, minimum calls, failure threshold và slow-call threshold.
3. Đo baseline của payment-provider và caller ở tải đại diện.
4. Tạo dữ liệu thử có idempotency key để có thể đối chiếu giao dịch.
5. Bật metric và event cho trạng thái breaker, probe và kết quả phụ thuộc.

### Tiêm lỗi và quan sát mở mạch

1. Bắt đầu workload ổn định.
2. Tạo một tỷ lệ timeout/5xx có kiểm soát tại payment-provider.
3. Xác nhận generator và gateway vẫn duy trì tải theo kế hoạch.
4. Theo dõi sample count, failure rate và slow-call rate của breaker.
5. Ghi thời điểm điều kiện mở mạch được thỏa mãn.
6. Xác minh lời gọi mới bị chặn nhanh hoặc đi qua fallback đúng chính sách.
7. Xác nhận lượng traffic tới payment-provider giảm và caller không cạn thread/connection.

### Phục hồi và đóng mạch

1. Gỡ lỗi tại payment-provider và xác nhận phụ thuộc đã phục hồi ở nguồn độc lập.
2. Chờ breaker hết open duration.
3. Quan sát chuyển HALF_OPEN và số probe được cấp.
4. Xác minh probe đúng endpoint và không tạo giao dịch nghiệp vụ ngoài ý muốn.
5. Cho probe thành công theo điều kiện đã định; xác nhận breaker đóng.
6. Tiếp tục workload và kiểm tra breaker không mở lại ngay.
7. Đối chiếu giao dịch, retry, fallback và trạng thái cuối của đơn hàng.

### Điều kiện đạt

- Breaker chỉ mở khi đủ minimum calls và điều kiện ngưỡng thực sự được thỏa.
- Lỗi nghiệp vụ không được tính nhầm là lỗi sức khỏe phụ thuộc.
- Khi OPEN, lời gọi mới không tiếp tục làm quá tải phụ thuộc.
- Caller duy trì hành vi fallback hoặc từ chối theo hợp đồng.
- HALF_OPEN chỉ cho phép số probe đã cấu hình.
- Breaker chỉ đóng sau khi probe đáp ứng tiêu chí phục hồi.
- Không tạo giao dịch trùng hoặc mất trạng thái nghiệp vụ.
- SLI/SLO của caller trở lại ngưỡng sau phục hồi.
- Metric và event giải thích được từng lần chuyển trạng thái.

## 19. Các lỗi cấu hình thường gặp

| Vấn đề | Hậu quả | Cách phát hiện |
|---|---|---|
| Minimum calls quá thấp | Một vài lỗi ngẫu nhiên mở mạch | Test low-volume và burst ngắn |
| Minimum calls quá cao | Không mở mạch ở giờ thấp điểm | Mô phỏng traffic thấp nhưng phụ thuộc lỗi |
| Window quá ngắn | Breaker dao động theo burst | Phát chuỗi lỗi ngắn xen kẽ thành công |
| Window quá dài | Phát hiện chậm, giữ ảnh hưởng lỗi cũ | Đo thời gian từ lỗi đầu đến OPEN |
| Phân loại 4xx sai | False open do lỗi nghiệp vụ | Gửi các phản hồi 4xx hợp lệ |
| Không đo slow calls | Thread/connection bị giữ dù chưa timeout | Tạo latency tăng nhưng vẫn trả thành công |
| HALF_OPEN quá nhiều probe | Phụ thuộc bị dồn tải khi vừa phục hồi | Thử nhiều instance chuyển HALF_OPEN đồng thời |
| HALF_OPEN quá ít probe | Phục hồi chậm hoặc kết luận từ mẫu yếu | Kiểm tra throughput phục hồi và số probe |
| Open duration cố định quá ngắn | Thử lại liên tục khi dependency chưa ổn định | Giữ dependency lỗi lâu và đo chu kỳ OPEN |
| Không có jitter | Nhiều instance probe đồng thời | Quan sát burst probe trên toàn cụm |
| Retry lồng nhiều lớp | Khuếch đại số lời gọi và làm sai failure rate | Đếm attempt ở client, gateway và dependency |
| Fallback không giới hạn | Lỗi chuyển sang đường dự phòng và gây quá tải mới | Theo dõi fallback dependency và queue |
| Trạng thái breaker không được quan sát | Khó giải thích lý do mở/đóng | Đối chiếu state transition event với metric |

## 20. Checklist hoàn tất kiểm thử

- [ ] Đã định nghĩa chính xác lỗi nào được tính và lỗi nào bị bỏ qua.
- [ ] Đã xác định đơn vị đếm: attempt hay business request.
- [ ] Đã ghi loại cửa sổ, kích thước cửa sổ và minimum calls.
- [ ] Đã kiểm tra ngưỡng ngay dưới, đúng bằng và ngay trên biên.
- [ ] Đã xác minh toán tử biên theo triển khai.
- [ ] Đã kiểm tra failure rate và slow-call rate.
- [ ] Đã kiểm tra hành vi với traffic thấp, traffic cao và burst.
- [ ] Đã xác minh OPEN chặn lời gọi mới và không gây retry storm.
- [ ] Đã kiểm tra fallback, timeout, retry và bulkhead phối hợp đúng.
- [ ] Đã xác minh số probe và concurrency trong HALF_OPEN.
- [ ] Đã kiểm tra probe thành công, thất bại, timeout và kết quả đến trễ.
- [ ] Đã xác minh breaker đóng lại và không dao động liên tục.
- [ ] Đã kiểm tra hành vi giữa nhiều instance và khi instance restart.
- [ ] Đã thu thập state transition, sample count, tỷ lệ lỗi và latency.
- [ ] Đã đối chiếu giao dịch và xác nhận SLI/SLO sau phục hồi.

Ngưỡng lỗi, cửa sổ quan sát và điều kiện mở mạch tạo thành một chính sách thống nhất. Ngưỡng xác định mức suy giảm có thể chấp nhận, cửa sổ xác định dữ liệu được dùng để đánh giá, còn HALF_OPEN cung cấp bằng chứng rằng phụ thuộc đã đủ khỏe để nhận traffic trở lại. Khi các tham số được kiểm thử với lưu lượng đại diện, các trường hợp biên và nhiều instance, circuit breaker có thể bảo vệ caller mà vẫn phục hồi dịch vụ một cách có kiểm soát.
