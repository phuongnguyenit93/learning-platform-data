# Đo thành công theo request, tác vụ hoặc hành trình người dùng

## Mục tiêu

Một dịch vụ có thể trả về HTTP 200 nhưng người dùng vẫn chưa nhận được kết quả họ cần. Một API có thể hoạt động ổn định trong khi tác vụ nền bị kẹt ở hàng đợi. Một quy trình gồm nhiều dịch vụ có thể có từng thành phần đều khỏe mạnh nhưng toàn bộ hành trình vẫn thất bại vì một bước cuối cùng không hoàn tất.

Vì vậy, khi đo độ tin cậy, cần chọn đúng đơn vị quan sát. Có ba cấp độ thường dùng:

- **Request:** một lần gọi API hoặc một yêu cầu đồng bộ mà hệ thống tiếp nhận và trả kết quả.
- **Tác vụ (task):** một công việc có vòng đời, có thể chạy nền hoặc kéo dài qua nhiều request, từ lúc được nhận đến khi đạt trạng thái cuối cùng.
- **Hành trình người dùng (user journey):** chuỗi thao tác và xử lý mà người dùng thực hiện để đạt một kết quả nghiệp vụ.

Bài học này thuộc chương **Chỉ số độ tin cậy** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Mục tiêu là xây dựng chỉ số SLI có mẫu số rõ ràng, đo được kết quả thành công ở từng cấp độ và dùng các phép đo đó để đánh giá SLO. Cách tiếp cận này hỗ trợ kiểm thử tải, chạy dài hạn, lỗi phụ thuộc, fault injection, failover và phục hồi sau sự cố.

## 1. Chọn đơn vị đo theo kết quả cần bảo vệ

Không có một đơn vị đo duy nhất phù hợp với mọi dịch vụ. Hãy bắt đầu bằng câu hỏi: kết quả nào cần được bảo vệ và ai là người nhận kết quả đó?

| Đơn vị đo | Bắt đầu khi | Kết thúc khi | Câu hỏi độ tin cậy |
|---|---|---|---|
| Request | Hệ thống tiếp nhận một yêu cầu hợp lệ | Trả kết quả đồng bộ hoặc kết thúc xử lý request | Request có hoàn thành đúng và đủ nhanh không? |
| Tác vụ | Công việc được chấp nhận hoặc tạo thành công | Tác vụ đạt trạng thái cuối cùng theo quy tắc nghiệp vụ | Công việc có hoàn tất trong hạn và không bị mất, trùng hoặc kẹt không? |
| Hành trình | Người dùng bắt đầu một mục tiêu nghiệp vụ | Người dùng đạt kết quả cuối cùng hoặc hành trình kết thúc theo quy tắc | Người dùng có đạt được mục tiêu một cách đáng tin cậy không? |

Ví dụ trong một hệ thống đặt hàng:

1. Request POST /orders được API tiếp nhận.
2. Tác vụ xử lý đơn được đưa vào hàng đợi, kiểm tra tồn kho và yêu cầu thanh toán.
3. Hành trình của người mua kết thúc khi đơn được xác nhận với trạng thái rõ ràng và người mua có thể tra cứu kết quả.

Ba cấp độ này liên quan với nhau nhưng không thể thay thế cho nhau. Request tạo đơn trả về 202 Accepted có thể là thành công ở cấp độ tiếp nhận request, nhưng tác vụ xử lý đơn vẫn có thể thất bại sau đó. Nếu chỉ đo tỷ lệ HTTP 2xx, dashboard có thể cho thấy dịch vụ rất tốt trong khi đơn hàng thực tế không được hoàn tất.

Ngược lại, một hành trình có thể bao gồm nhiều request. Một request phụ trợ thất bại nhưng được retry thành công có thể không làm hành trình thất bại. Nếu tính mọi lần thử như một giao dịch nghiệp vụ độc lập, tỷ lệ lỗi có thể bị phóng đại. Vì vậy, phải xác định rõ phép đo đang đếm lần gọi, công việc logic hay kết quả người dùng nhận được.

### Quy tắc chọn đơn vị

- Chọn **request** khi kết quả cần đo được trả ngay trong phản hồi đồng bộ, chẳng hạn tra cứu số dư hoặc đọc thông tin sản phẩm.
- Chọn **tác vụ** khi hệ thống chấp nhận công việc rồi xử lý sau, chẳng hạn tạo báo cáo, gửi thông báo, nhập dữ liệu hoặc xử lý thanh toán bất đồng bộ.
- Chọn **hành trình** khi giá trị nghiệp vụ phụ thuộc vào nhiều bước hoặc nhiều hệ thống, chẳng hạn đăng ký tài khoản, đặt hàng, chuyển tiền hoặc hoàn tất một phiên làm việc.
- Có thể đo nhiều cấp độ cùng lúc nếu mỗi cấp trả lời một câu hỏi khác nhau. Khi đó, đặt tên SLI và định nghĩa phạm vi riêng để tránh gộp các mẫu số không tương đương.

## 2. Xây dựng SLI thành công và mẫu số đáng tin cậy

**SLI (Service Level Indicator)** là chỉ số phản ánh mức độ dịch vụ đáp ứng một thuộc tính đã chọn. Với phép đo thành công, cách phổ biến là xác định số sự kiện tốt (good events) trên tổng số sự kiện đủ điều kiện (eligible events).

\[
\text{Success ratio} =
\frac{\text{Good events}}{\text{Eligible events}} \times 100\%
\]

Sự kiện tốt phải đáp ứng định nghĩa kết quả, không chỉ là một mã phản hồi kỹ thuật. Tổng sự kiện phải đại diện cho đúng tập hoạt động đang được cam kết.

Ví dụ, một API tra cứu có thể định nghĩa:

- Sự kiện đủ điều kiện: request hợp lệ được gateway tiếp nhận và chuyển vào phạm vi dịch vụ.
- Sự kiện tốt: response trả dữ liệu đúng cấu trúc, đúng quyền truy cập, không báo lỗi nghiệp vụ ngoài dự kiến và hoàn tất trong giới hạn thời gian.
- Sự kiện xấu: timeout, lỗi máy chủ, lỗi phụ thuộc mà người dùng nhìn thấy, dữ liệu sai hoặc response vượt ngưỡng latency.

Cần xác định điều kiện hợp lệ trước khi tính. Request sai cú pháp hoặc bị từ chối do người gọi không có quyền có thể được loại khỏi SLI về độ tin cậy của phần xử lý nghiệp vụ nếu đó không phải lỗi dịch vụ. Tuy nhiên, nếu xác thực hoặc phân quyền là một phần của hành trình được cam kết, lỗi ở bước đó có thể vẫn cần một SLI riêng. Không loại một loại lỗi chỉ vì nó làm giảm tỷ lệ thành công.

### Phân biệt sự kiện tốt, xấu và không đủ điều kiện

| Loại sự kiện | Cách xử lý thường gặp | Lưu ý |
|---|---|---|
| Request hợp lệ hoàn thành đúng | Tính là tốt | Cần đáp ứng cả điều kiện kết quả và latency nếu SLI yêu cầu |
| Request hợp lệ timeout | Tính là xấu | Người dùng không nhận được kết quả đúng hạn |
| Lỗi nội bộ hoặc lỗi phụ thuộc | Tính là xấu nếu thuộc phạm vi dịch vụ | Không loại chỉ vì nguyên nhân nằm ở hệ thống phụ thuộc |
| Request sai định dạng | Có thể không tính trong mẫu số nghiệp vụ | Theo dõi riêng chất lượng đầu vào nếu cần |
| Request bị từ chối do giới hạn tải | Xác định theo cam kết | Nếu dịch vụ cam kết tiếp nhận tải trong phạm vi đã nêu thì từ chối trong phạm vi đó là lỗi |
| Request bị người dùng hủy | Cần quy tắc rõ ràng | Phân biệt hủy chủ động với timeout hoặc lỗi khiến người dùng bỏ cuộc |
| Request retry | Gắn với request logic và từng attempt | Không đếm attempt như các giao dịch nghiệp vụ độc lập nếu mục tiêu đo kết quả logic |

Định nghĩa phải nhất quán giữa gateway, ứng dụng, hệ thống đo lường và báo cáo. Nếu gateway ghi một timeout là lỗi nhưng ứng dụng không ghi nhận request đó, tử số và mẫu số có thể lệch. Hãy chọn một điểm đo có thể bao phủ đầy đủ tập sự kiện cần cam kết, hoặc đối chiếu nhiều nguồn để tìm sự kiện bị mất.

### Tách tỷ lệ thành công khỏi tỷ lệ lỗi

Hai cách biểu diễn có thể dùng cùng mẫu số:

\[
\text{Error ratio} =
\frac{\text{Bad events}}{\text{Eligible events}} \times 100\%
\]

Nếu mỗi sự kiện được phân loại đầy đủ thành tốt hoặc xấu, success ratio bằng \(1 - error\ ratio\). Nhưng nếu có sự kiện chưa xác định hoặc thiếu telemetry, không nên mặc định chúng là tốt. Cần theo dõi riêng tỷ lệ sự kiện chưa phân loại và mức độ đầy đủ dữ liệu đo.

## 3. Đo ở cấp request

Request-level SLI phù hợp với API và thao tác đồng bộ. Các thuộc tính thường đo gồm tỷ lệ hoàn thành đúng, latency, thông lượng và tỷ lệ timeout.

### Xác định ranh giới request

Để phép đo có ý nghĩa, phải thống nhất:

- Điểm bắt đầu: request đến gateway, vào ứng dụng hay bắt đầu xử lý nghiệp vụ?
- Điểm kết thúc: gửi byte phản hồi cuối cùng, hoàn thành xử lý trong ứng dụng hay có xác nhận từ hệ thống đích?
- Phạm vi lỗi: chỉ lỗi của ứng dụng hay cả lỗi từ cơ sở dữ liệu, cache và dịch vụ ngoài?
- Điều kiện hợp lệ: endpoint, method, tenant, loại giao dịch và trạng thái xác thực nào được tính?
- Thời gian: dùng đồng hồ đơn điệu (monotonic clock) trong tiến trình để đo duration; tránh tính latency bằng cách trừ timestamp từ các máy có đồng hồ lệch nhau.

Nếu đo từ lúc request vào ứng dụng đến lúc ứng dụng trả response, thời gian chờ ở gateway hoặc mạng có thể bị bỏ qua. Nếu mục tiêu là trải nghiệm người dùng, cần có phép đo ở biên mà người dùng thực sự đi qua hoặc một phép đo tổng hợp bổ sung.

### Đo latency bằng phân vị

Latency thường có phân phối lệch: phần lớn request nhanh, nhưng một số ít request rất chậm. Trung bình có thể che khuất phần đuôi này.

- **p50:** một nửa số quan sát có latency không lớn hơn giá trị này.
- **p95:** 95% số quan sát không lớn hơn giá trị này.
- **p99:** 99% số quan sát không lớn hơn giá trị này.

Ví dụ: p95 = 400 ms nghĩa là 95% request trong tập đo hoàn thành trong 400 ms hoặc ít hơn; 5% còn lại chậm hơn. Điều này không có nghĩa mọi request đều hoàn thành trong 400 ms.

Nên thu thập histogram để tổng hợp phân vị qua các instance và cửa sổ thời gian. Tính trung bình các p95 riêng của từng instance thường không tạo ra p95 toàn hệ thống chính xác. Với metric histogram, có thể tổng hợp bucket rồi tính quantile trên tập quan sát chung.

Nếu SLO yêu cầu một tỷ lệ request hoàn thành dưới một ngưỡng, có thể định nghĩa SLI dạng:

\[
\text{Latency compliance} =
\frac{\text{Requests with latency} \leq T}
{\text{Eligible requests}} \times 100\%
\]

Trong đó \(T\) là giới hạn latency đã thống nhất. Cách đo này trực tiếp trả lời “bao nhiêu phần trăm request đạt ngưỡng”, trong khi p95 cho biết một điểm phân vị của phân phối.

### Đếm request logic và retry attempt

Một request logic có thể phát sinh nhiều lần thử tới phụ thuộc. Ví dụ, ứng dụng gọi dịch vụ thanh toán, timeout, retry và nhận kết quả ở lần thứ hai.

Nên phân biệt:

- **Logical request:** yêu cầu nghiệp vụ mà người gọi khởi tạo.
- **Attempt:** một lần gửi thực tế tới một endpoint hoặc phụ thuộc.
- **Retry:** attempt bổ sung do lần trước chưa có kết quả hợp lệ.

Để đo trải nghiệm của người gọi, tính latency từ đầu request logic đến khi có kết quả cuối cùng và phân loại toàn bộ request logic là tốt hoặc xấu. Đồng thời đo retry count, tỷ lệ attempt lỗi và latency của từng phụ thuộc để chẩn đoán nguyên nhân.

Nếu một request logic có ba attempt, không nên tự động tính thành ba giao dịch nghiệp vụ. Nhưng không được che giấu chi phí retry: attempt dư thừa có thể làm tăng tải, kéo dài latency và tạo retry storm. Một SLI vận hành riêng có thể theo dõi số attempt trung bình trên mỗi logical request hoặc tỷ lệ request phải retry.

### Ví dụ SLI request

Với API tra cứu đơn hàng:

- Eligible: request hợp lệ tới endpoint tra cứu.
- Good: trả đúng trạng thái đơn, không lỗi phụ thuộc và latency không vượt 800 ms.
- Bad: timeout, lỗi máy chủ, trả trạng thái không nhất quán hoặc latency vượt 800 ms.
- Window: cửa sổ 5 phút để giám sát nhanh; cửa sổ 30 ngày để đánh giá SLO dài hạn.

Nếu có 100.000 request đủ điều kiện và 99.850 request đạt toàn bộ điều kiện, tỷ lệ thành công theo định nghĩa trên là 99,85%. Nếu 100 request trong số còn lại trả dữ liệu sai, cần xác định chúng đã được phân loại là xấu trong 150 request chưa đạt hay chưa. Không được cộng/trừ các nhóm lỗi chồng lặp mà không định nghĩa cách đếm theo request duy nhất.

## 4. Đo ở cấp tác vụ

Tác vụ thường được tiếp nhận ở một thời điểm nhưng hoàn thành sau đó. Request khởi tạo tác vụ có thể trả về thành công ngay cả khi tác vụ chưa chạy. Vì thế, đo request tiếp nhận không đủ để đánh giá độ tin cậy của worker, queue hoặc pipeline nền.

### Mô hình vòng đời tác vụ

Một vòng đời thường có các trạng thái:

~~~text
CREATED -> ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                              |       |
                              |       +-> RETRYING -> RUNNING
                              |
                              +-> FAILED
                              +-> CANCELLED
                              +-> EXPIRED
~~~

Tên trạng thái cụ thể phụ thuộc hệ thống. Điều quan trọng là định nghĩa trạng thái cuối cùng và chuyển trạng thái hợp lệ. Một tác vụ ở ACCEPTED hoặc QUEUED chưa thể được tính là hoàn thành thành công.

### Chọn điểm bắt đầu và kết thúc

Các mốc thường cần lưu:

- created_at: tác vụ được tạo.
- accepted_at: hệ thống xác nhận tiếp nhận.
- started_at: worker bắt đầu thực thi.
- completed_at: tác vụ đạt trạng thái cuối cùng.
- deadline_at: hạn hoàn tất nếu nghiệp vụ có deadline.

Từ đó có thể đo:

\[
\text{Queue wait} = started\_at - accepted\_at
\]

\[
\text{Execution time} = completed\_at - started\_at
\]

\[
\text{End-to-end task time} = completed\_at - accepted\_at
\]

Với người gửi yêu cầu, end-to-end task time thường phản ánh giá trị rõ hơn execution time vì nó bao gồm thời gian chờ trong hàng đợi. Nếu mục tiêu đo bắt đầu từ lúc tác vụ được tạo, hãy dùng created_at thay cho accepted_at và nêu rõ phạm vi.

### Định nghĩa thành công của tác vụ

Một tác vụ chỉ được tính là tốt khi đạt trạng thái cuối cùng đúng quy tắc nghiệp vụ. Ví dụ:

- Tạo báo cáo: tệp báo cáo được tạo, có thể truy cập và chứa dữ liệu hợp lệ.
- Gửi thông báo: nhà cung cấp hoặc hệ thống gửi xác nhận đã nhận thông điệp theo định nghĩa; không nên đồng nhất “đã đưa vào queue” với “đã gửi”.
- Nhập dữ liệu: toàn bộ bản ghi trong phạm vi được xử lý hoặc lỗi từng bản ghi được báo cáo đúng theo chính sách.
- Xử lý thanh toán: trạng thái thanh toán được xác minh, có tham chiếu giao dịch và không phát sinh tác dụng kép.

Với tác vụ có kết quả từng phần, phải định nghĩa khi nào được coi là thành công. Có thể có SLI cho tỷ lệ tác vụ hoàn tất hoàn toàn, tỷ lệ bản ghi xử lý thành công và tỷ lệ tác vụ hoàn tất đúng hạn. Các chỉ số này trả lời câu hỏi khác nhau, không nên gộp vào một tỷ lệ duy nhất.

### Các SLI quan trọng ở cấp tác vụ

| SLI | Công thức hoặc cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ hoàn tất | Tác vụ hoàn tất hợp lệ / tác vụ đủ điều kiện đã đến hạn kết thúc | Bao nhiêu công việc thực sự hoàn thành |
| Tỷ lệ hoàn tất đúng hạn | Tác vụ thành công trước deadline / tác vụ đủ điều kiện | Khả năng đáp ứng thời hạn nghiệp vụ |
| Queue wait | Thời gian từ accepted đến started | Khả năng tiếp nhận và năng lực worker |
| End-to-end task latency | Thời gian từ accepted đến terminal state | Thời gian người yêu cầu chờ kết quả |
| Tỷ lệ thất bại cuối cùng | Tác vụ ở trạng thái FAILED hoặc EXPIRED / tác vụ đủ điều kiện | Mức công việc không thể hoàn thành |
| Retry rate | Tác vụ có ít nhất một retry / tác vụ đã chạy | Mức độ không ổn định và chi phí xử lý lại |
| Backlog age | Tuổi của tác vụ chưa xử lý lâu nhất hoặc phân vị tuổi | Phát hiện queue bị kẹt dù số lượng queue chưa lớn |
| Duplicate effect rate | Số tác dụng nghiệp vụ bị lặp / tổng tác vụ liên quan | Kiểm tra idempotency và an toàn khi retry |

Mẫu số cần được xử lý theo thời gian. Nếu một tác vụ mới được tạo và chưa đến deadline, chưa thể kết luận nó thất bại chỉ vì chưa hoàn tất. Có thể dùng cohort theo thời điểm tiếp nhận và chỉ đánh giá cohort sau khi đủ thời gian hoàn thành, hoặc theo dõi riêng tỷ lệ tác vụ còn pending và tuổi của chúng. Việc loại các tác vụ đang chờ phải được công khai để không làm tỷ lệ thành công tăng giả tạo.

### Theo dõi tác vụ bị kẹt và hàng đợi

Một queue có thể vẫn nhận message nhưng worker không tiến triển. Tỷ lệ hoàn tất cuối cùng có thể chỉ giảm sau một thời gian dài. Vì vậy, nên đo đồng thời:

- Số tác vụ đang chờ và đang chạy.
- Tuổi của tác vụ cũ nhất và phân vị tuổi.
- Tốc độ enqueue so với tốc độ xử lý.
- Số lần retry, số tác vụ vào dead-letter queue.
- Tỷ lệ tác vụ quá deadline.
- Thời gian từ khi phụ thuộc phục hồi đến khi backlog trở lại mức bình thường.

Số lượng backlog thấp không luôn đồng nghĩa khỏe mạnh: chỉ một tác vụ quan trọng bị kẹt có thể gây tác động lớn. Có thể cần SLI riêng theo loại tác vụ hoặc mức ưu tiên.

## 5. Đo ở cấp hành trình người dùng

Hành trình người dùng mô tả mục tiêu hoàn chỉnh mà người dùng muốn đạt được. Nó có thể bao gồm nhiều request đồng bộ, tác vụ nền, tương tác với hệ thống ngoài và thời gian người dùng chờ hoặc xác nhận.

Ví dụ hành trình đặt hàng:

1. Người mua chọn sản phẩm.
2. Hệ thống kiểm tra tồn kho.
3. Người mua xác nhận địa chỉ và phương thức giao hàng.
4. Hệ thống tạo đơn.
5. Hệ thống xác minh thanh toán.
6. Người mua nhận xác nhận và tra cứu được đơn.

Nếu chỉ đo API tạo đơn, hành trình vẫn có thể thất bại khi thanh toán không hoàn tất hoặc trạng thái đơn không được cập nhật. SLI hành trình cần đo kết quả cuối cùng mà người mua quan tâm.

### Xác định ranh giới hành trình

Trước khi đo, cần định nghĩa:

- **Điểm bắt đầu:** người dùng bắt đầu mục tiêu, ví dụ bấm “Thanh toán” hoặc bắt đầu quy trình đăng ký.
- **Điểm kết thúc thành công:** trạng thái nghiệp vụ có thể xác minh, ví dụ đơn được xác nhận và có mã tra cứu.
- **Điểm kết thúc thất bại:** lỗi không thể phục hồi, hết thời hạn, trạng thái bị từ chối hoặc người dùng bỏ cuộc theo định nghĩa.
- **Thời hạn:** khoảng thời gian tối đa để hành trình đạt kết quả.
- **Điều kiện tham gia:** phiên hoặc người dùng nào được đưa vào mẫu số.
- **Ngoại lệ:** người dùng chủ động hủy, phiên hết hạn do không hoạt động, thao tác không hợp lệ hoặc hành trình bị dừng vì lý do ngoài phạm vi.

Không nên định nghĩa thành công chỉ bằng việc người dùng đã vào trang hoặc nhấn nút. Phải chọn một trạng thái cuối có thể xác minh từ hệ thống nghiệp vụ.

### SLI hành trình

Một số chỉ số có thể dùng:

- Tỷ lệ hành trình đạt kết quả nghiệp vụ.
- Tỷ lệ hành trình hoàn tất trong thời hạn.
- Thời gian hoàn tất từ điểm bắt đầu đến kết quả cuối cùng.
- Tỷ lệ hành trình bị bỏ dở hoặc không xác định kết quả.
- Tỷ lệ bước trọng yếu thất bại.
- Tỷ lệ hành trình phải được nhân viên can thiệp thủ công.

Ví dụ:

\[
\text{Journey success ratio} =
\frac{\text{Journeys reaching the defined outcome}}
{\text{Eligible journeys started}} \times 100\%
\]

Đối với hành trình kéo dài, mẫu số theo cohort có thể đáng tin cậy hơn việc chia số hành trình hoàn tất trong phút hiện tại cho số hành trình bắt đầu trong phút đó. Hãy chờ đến khi cohort có đủ thời gian đạt kết quả, hoặc phân loại các hành trình còn mở theo tuổi và trạng thái.

### Hành trình nhiều bước và lỗi từng phần

Một hành trình có thể gặp các trường hợp:

- Một bước phụ trợ thất bại nhưng có fallback, hành trình vẫn thành công.
- Một bước được retry và hoàn tất, nhưng tổng latency vượt deadline.
- Một bước đã ghi dữ liệu, bước sau thất bại và cần bù trừ (compensation).
- Người dùng đóng trình duyệt nhưng backend vẫn tiếp tục hoàn tất tác vụ.
- Hệ thống không biết giao dịch đã thành công hay thất bại vì phản hồi bị mất.

Vì vậy, cần phân biệt kết quả người dùng quan sát được với trạng thái nội bộ của từng bước. Nếu người dùng không nhận được xác nhận nhưng đơn đã được tạo, hành trình có thể ở trạng thái “kết quả chưa rõ” thay vì đơn giản được tính là thành công hoặc thất bại. Đây là tín hiệu quan trọng vì người dùng có thể gửi lại và gây giao dịch trùng.

Có thể dùng state machine hoặc event log để xác định kết quả cuối. Mỗi hành trình nên có một định danh tương quan (journey ID) và mỗi bước có định danh riêng. Khi một người dùng bắt đầu nhiều hành trình tương tự, phải có quy tắc phân biệt từng lần, tránh gộp sự kiện của hai đơn hoặc hai phiên.

## 6. Liên kết ba cấp độ mà không đếm trùng

Request, task và journey tạo thành các lớp quan sát có liên hệ. Có thể biểu diễn một quan hệ đơn giản:

~~~text
User journey
  +-- Request: validate cart
  +-- Request: create order
  |      +-- Task: reserve inventory
  |      +-- Task: confirm payment
  +-- Request: retrieve confirmation
~~~

Một hành trình có thể sinh nhiều request và task. Khi báo cáo, không cộng số request, task và journey vào cùng một mẫu số. Hãy báo cáo mỗi SLI với đơn vị riêng:

| Cấp độ | Đơn vị đếm | Ví dụ tên metric |
|---|---|---|
| Request | Logical request | api_request_success_ratio |
| Tác vụ | Task ID | background_task_completion_ratio |
| Hành trình | Journey ID | checkout_journey_success_ratio |

Cần có định danh tương quan xuyên suốt, ví dụ trace_id, request_id, task_id, journey_id và idempotency_key khi phù hợp. Các định danh này giúp truy vết nhưng không nên dùng trực tiếp làm nhãn metric có cardinality cao. Metric nên dùng nhãn có tập giá trị giới hạn như endpoint chuẩn hóa, loại tác vụ, vùng hoặc kết quả. Chi tiết định danh để trong log hoặc trace.

### Ví dụ phân tích một sự cố

Giả sử trong một đợt tải cao:

- 99,95% request tạo đơn trả mã 202.
- 8% tác vụ xác nhận thanh toán vượt deadline.
- 2% hành trình đặt hàng không đạt trạng thái xác nhận.

Nếu chỉ nhìn request success ratio, dịch vụ trông gần như hoàn hảo. Task SLI cho thấy pipeline thanh toán suy giảm. Journey SLI xác nhận tác động thực tế lên người mua. Kết hợp ba phép đo giúp xác định vị trí hỏng và mức ảnh hưởng.

Không nên suy ra rằng 8% task trễ chắc chắn tạo ra đúng 2% journey thất bại; một hành trình có thể retry, chờ hoặc dùng quy trình dự phòng. Cần truy vết quan hệ thực tế để xác định nguyên nhân và tác động.

## 7. Từ SLI đến SLO và ngân sách lỗi

**SLO (Service Level Objective)** là mục tiêu đặt cho một SLI trong một phạm vi và cửa sổ đo cụ thể. SLO cần chỉ rõ:

1. Đơn vị đo: request, task hay journey.
2. Tập sự kiện đủ điều kiện.
3. Điều kiện được xem là tốt.
4. Ngưỡng mục tiêu.
5. Cửa sổ đo.
6. Cách xử lý sự kiện đang mở, hủy hoặc chưa phân loại.

Ví dụ minh họa:

- Request: ít nhất 99,9% request tra cứu hợp lệ hoàn thành đúng trong 800 ms trong cửa sổ 30 ngày.
- Task: ít nhất 99% tác vụ tạo báo cáo hoàn tất thành công trong vòng 10 phút kể từ khi được tiếp nhận.
- Journey: ít nhất 99,5% hành trình đặt hàng đủ điều kiện đạt trạng thái xác nhận trong vòng 2 phút.

Các con số này chỉ minh họa cách viết. Chủ sở hữu dịch vụ cần xác nhận ngưỡng dựa trên nhu cầu nghiệp vụ, mức độ ảnh hưởng, năng lực hệ thống và chi phí.

### Ngân sách lỗi theo sự kiện

Nếu SLO yêu cầu 99,9% sự kiện tốt, ngân sách lỗi tương ứng là 0,1% sự kiện đủ điều kiện trong cửa sổ đo.

Với 1.000.000 request đủ điều kiện:

\[
1.000.000 \times 0,1\% = 1.000
\]

Có thể có tối đa 1.000 request không tốt trong cửa sổ đó mà vẫn đạt mục tiêu, nếu mọi quy tắc phân loại và phạm vi đã được xác định đúng.

Với task hoặc journey, cách tính tương tự nhưng mẫu số là số task hoặc journey đủ điều kiện, không phải số request bên trong chúng. Không được lấy số request làm mẫu số cho một SLO journey-level.

### Cửa sổ đo và cohort

Có hai cách thường gặp:

- **Rolling window:** đánh giá các sự kiện trong một khoảng thời gian trượt, ví dụ 30 ngày gần nhất.
- **Calendar window:** đánh giá theo tháng hoặc chu kỳ lịch được xác định.

Với request có tần suất cao, rolling window thường phản ánh thay đổi gần đây nhanh hơn. Với task và journey có thời gian hoàn tất dài, cohort theo thời điểm bắt đầu giúp tránh đánh giá sai các sự kiện chưa đủ thời gian kết thúc.

Ví dụ, một journey bắt đầu 30 giây trước và deadline là 2 phút chưa thể bị tính là thất bại chỉ vì chưa hoàn tất. Có thể theo dõi riêng:

- Tỷ lệ thành công của cohort đã trưởng thành.
- Số journey đang mở.
- Phân vị tuổi của journey đang mở.
- Số journey đã quá deadline nhưng chưa có kết quả cuối.

Ngân sách lỗi giúp quyết định mức rủi ro chấp nhận được cho phát hành và thay đổi. Khi tốc độ tiêu thụ ngân sách lỗi tăng nhanh, nhóm cần xem xét nguyên nhân, ưu tiên giảm lỗi hoặc hạn chế thay đổi rủi ro. SLO là mục tiêu dịch vụ; một bài kiểm thử riêng lẻ chỉ cung cấp bằng chứng trong phạm vi và thời gian đã chạy.

## 8. Thiết kế telemetry để đo đúng

Đo lường chỉ đáng tin khi sự kiện được phát sinh đầy đủ, gắn đúng ngữ cảnh và không bị đếm trùng.

### Các trường dữ liệu nên có

Tùy cấp độ, sự kiện có thể cần:

| Trường | Request | Task | Journey |
|---|---|---|---|
| Định danh logic | request ID | task ID | journey ID |
| Định danh tương quan | trace ID, parent span | trace ID, correlation ID | trace ID, session/correlation ID |
| Loại hoạt động | route hoặc operation | task type | journey type |
| Thời điểm bắt đầu | request start | accepted/created | journey start |
| Thời điểm kết thúc | response end | terminal state time | outcome time |
| Kết quả | success/error/timeout | succeeded/failed/expired | completed/abandoned/unknown |
| Thời hạn | latency threshold | task deadline | journey deadline |
| Phiên bản | service version | worker version | journey definition/version |

Không ghi dữ liệu nhạy cảm hoặc định danh cá nhân vào nhãn metric. Dùng ID ngẫu nhiên hoặc mã tương quan không chứa thông tin cá nhân trong log/trace theo chính sách bảo vệ dữ liệu của hệ thống.

### Metric, log và trace bổ trợ nhau

- **Metric** cho biết xu hướng tổng hợp: tỷ lệ thành công, latency, backlog, số retry và tỷ lệ timeout.
- **Log** ghi lại sự kiện cụ thể, trạng thái chuyển đổi và lý do thất bại.
- **Trace** liên kết các bước trong một request hoặc hành trình phân tán, giúp tìm đoạn xử lý chậm hoặc lỗi.

Metric nên có nhãn với số lượng giá trị giới hạn. Tránh gắn request_id, task_id, user_id hoặc journey_id làm nhãn metric vì số lượng chuỗi thời gian có thể tăng không kiểm soát. Các ID này phù hợp hơn trong log và trace để truy vấn một trường hợp cụ thể.

### Đảm bảo sự kiện kết thúc được ghi nhận

Một trong những lỗi đo phổ biến là chỉ phát metric khi thành công. Nếu worker bị dừng trước khi ghi trạng thái thất bại, tác vụ biến mất khỏi mẫu số và tỷ lệ thành công trông tốt hơn thực tế.

Có thể phát sự kiện ở các điểm chuyển trạng thái bền vững, đối chiếu số tác vụ đã tiếp nhận với số tác vụ đang mở và số tác vụ kết thúc. Cần có cơ chế phát hiện bản ghi quá hạn không cập nhật, queue message bị mất hoặc trạng thái không khớp giữa các hệ thống.

Với hệ thống phân tán, không nên giả định event được gửi đúng một lần. Có thể có event trùng, đến sai thứ tự hoặc đến muộn. Dùng ID sự kiện và quy tắc xử lý idempotent để tổng hợp không đếm trùng. Nếu trạng thái có thể được sửa sau đó, ghi lại lịch sử chuyển trạng thái và quy định cách tính kết quả cuối.

## 9. Xác minh các phép đo bằng kiểm thử độ tin cậy

Một SLI chỉ hữu ích khi có thể chứng minh rằng nó phản ánh đúng hành vi. Hãy tạo các kịch bản kiểm thử có kết quả dự kiến để xác minh cả hệ thống lẫn pipeline telemetry.

### Kiểm thử request-level

- Gửi request hợp lệ và xác nhận được tính vào mẫu số và tử số.
- Tạo timeout, lỗi ứng dụng và lỗi phụ thuộc; xác nhận mỗi logical request được phân loại xấu đúng một lần.
- Gửi request không hợp lệ; xác nhận cách loại khỏi hoặc đưa vào mẫu số theo định nghĩa.
- Tạo retry; xác nhận số logical request và số attempt được phân biệt.
- Tạo phản hồi chậm; xác nhận histogram và latency compliance phản ánh đúng ngưỡng.

### Kiểm thử task-level

- Tạo task thành công, task thất bại, task retry và task hết hạn.
- Dừng worker sau khi nhận task; xác nhận task không biến mất khỏi phép đo.
- Tăng tốc độ enqueue vượt tốc độ xử lý; xác nhận backlog age và tỷ lệ hoàn tất đúng hạn thể hiện suy giảm.
- Phát lại cùng message; xác nhận tổng hợp không đếm task trùng và tác dụng nghiệp vụ không bị lặp.
- Khôi phục worker; xác nhận task đang chờ được xử lý và thời gian phục hồi được ghi nhận.

### Kiểm thử journey-level

- Thực hiện hành trình thành công toàn bộ.
- Làm lỗi một bước có fallback; xác nhận hành trình vẫn đạt kết quả nếu quy tắc nghiệp vụ cho phép.
- Làm lỗi bước trọng yếu; xác nhận journey được phân loại thất bại hoặc chưa rõ đúng quy tắc.
- Người dùng chủ động hủy; xác nhận sự kiện hủy được phân biệt với lỗi dịch vụ.
- Mất phản hồi sau khi giao dịch đã được ghi; xác nhận trạng thái không rõ được xử lý an toàn và retry không tạo tác dụng trùng.

### Kiểm thử tải và chạy dài hạn

Trong load test, đo cả tỷ lệ thành công, latency và throughput. Nếu chỉ đo request response code, hệ thống có thể đạt tỷ lệ phản hồi cao nhưng không đáp ứng deadline của tác vụ nền.

Trong soak test, theo dõi sự thay đổi của các SLI theo cửa sổ thời gian. Kiểm tra việc event bị mất, queue backlog tăng, worker ngừng cập nhật trạng thái và số liệu bị lệch sau nhiều chu kỳ. Với fault injection và failover, xác nhận các request/task/journey đang diễn ra được kết thúc hoặc tiếp tục theo đúng quy tắc, không bị mất khỏi mẫu số.

### Kiểm tra tính nhất quán giữa các nguồn

Chọn một tập request, task và journey có định danh kiểm thử. Đối chiếu:

- Số sự kiện được tạo ở nguồn.
- Số sự kiện được telemetry ghi nhận.
- Số sự kiện được phân loại tốt, xấu, đang mở hoặc không xác định.
- Số sự kiện tổng hợp trong dashboard.
- Kết quả nghiệp vụ thật trong hệ thống dữ liệu.

Sai lệch giữa các nguồn phải được giải thích. Nếu dashboard ghi nhận ít task hơn queue, hoặc nhiều journey thành công hơn số đơn đã xác nhận, pipeline đo lường cần được sửa trước khi dùng kết quả để đánh giá SLO.

## 10. Ví dụ tổng hợp: hành trình đặt hàng

Giả sử nhóm muốn đo độ tin cậy của chức năng đặt hàng. Họ xác định ba SLI:

| Cấp độ | Định nghĩa sự kiện tốt | SLI minh họa |
|---|---|---|
| Request | Request tạo đơn hợp lệ được tiếp nhận và phản hồi đúng trạng thái trong 1 giây | Tỷ lệ request đạt điều kiện |
| Task | Task xử lý đơn kết thúc ở trạng thái nghiệp vụ hợp lệ trong 2 phút | Tỷ lệ task hoàn tất đúng hạn |
| Journey | Người mua nhận được xác nhận đơn và tra cứu được đơn trong 3 phút | Tỷ lệ journey hoàn tất đúng hạn |

Trong một cửa sổ đánh giá đã trưởng thành:

- Có 50.000 request tạo đơn hợp lệ, trong đó 49.970 request đáp ứng điều kiện.
- Có 48.000 task xử lý đơn đủ điều kiện đánh giá, trong đó 47.760 task hoàn tất đúng hạn.
- Có 45.000 journey đặt hàng đủ điều kiện, trong đó 44.550 journey đạt kết quả trong 3 phút.

Các tỷ lệ tương ứng:

\[
\text{Request success} = \frac{49.970}{50.000} = 99,94\%
\]

\[
\text{Task success} = \frac{47.760}{48.000} = 99,5\%
\]

\[
\text{Journey success} = \frac{44.550}{45.000} = 99\%
\]

Không được so sánh ba mẫu số như thể chúng phải bằng nhau. Một journey có thể tạo nhiều request; một request có thể tạo task; một số task có thể được tạo lại theo quy tắc nghiệp vụ. Mục tiêu của ba SLI là cho biết dịch vụ đang hoạt động ở từng lớp như thế nào.

Nếu request success vẫn cao nhưng task success giảm, hãy kiểm tra worker, queue, phụ thuộc nền và retry. Nếu task success cao nhưng journey success thấp, hãy kiểm tra bước xác nhận, giao diện, thông báo hoặc trạng thái kết quả cuối cùng. Trace và correlation ID giúp tìm mối liên hệ giữa các lớp.

Các số liệu trong ví dụ là dữ liệu giả định để minh họa phương pháp. Khi áp dụng thật, nhóm cần thống nhất phạm vi, cohort, điều kiện đủ điều kiện và ngưỡng với chủ sở hữu nghiệp vụ.

## 11. Những sai lầm thường gặp

**Đồng nhất HTTP 2xx với thành công nghiệp vụ.** Một response 202 chỉ cho biết công việc được tiếp nhận. Hãy đo trạng thái cuối của task hoặc journey nếu người dùng cần kết quả hoàn chỉnh.

**Đếm từng retry như một giao dịch mới.** Điều này làm sai mẫu số và che khuất trải nghiệm của logical request. Tách logical operation khỏi attempt, đồng thời theo dõi chi phí retry riêng.

**Đánh giá task đang chạy là thất bại quá sớm.** Chỉ đưa task vào cohort đánh giá sau thời hạn phù hợp, đồng thời theo dõi task pending và backlog age để phát hiện công việc bị kẹt.

**Chỉ đo bước đầu hoặc bước cuối mà không định nghĩa hành trình.** Một thao tác thành công không chứng minh mục tiêu người dùng đã đạt. Xác định điểm bắt đầu, kết quả cuối và deadline.

**Bỏ qua trạng thái chưa rõ.** Mất phản hồi không chứng minh giao dịch thất bại. Cần phân loại kết quả không xác định, tra cứu trạng thái và retry an toàn.

**Loại lỗi phụ thuộc khỏi mẫu số.** Người dùng vẫn chịu ảnh hưởng dù nguyên nhân ở dịch vụ ngoài. Nếu phụ thuộc nằm trong phạm vi cam kết, lỗi của nó phải được phản ánh trong SLI.

**Tổng hợp phân vị không đúng cách.** Trung bình các p95 của từng instance không phải p95 toàn hệ thống. Dùng histogram hoặc dữ liệu quan sát có thể tổng hợp đúng.

**Dùng ID duy nhất làm nhãn metric.** Điều này làm cardinality tăng rất nhanh. Giữ ID trong log/trace và dùng nhãn metric có tập giá trị giới hạn.

**Không đối chiếu telemetry với dữ liệu nghiệp vụ.** Một dashboard đẹp không chứng minh dữ liệu đo đầy đủ. Định kỳ đối chiếu event, trạng thái tác vụ và kết quả thực tế.

## 12. Checklist thiết kế SLI theo request, task và journey

- [ ] Đơn vị đo được chọn theo kết quả cần bảo vệ.
- [ ] Điểm bắt đầu, điểm kết thúc và phạm vi sự kiện đủ điều kiện được định nghĩa.
- [ ] Điều kiện thành công, thất bại, hủy và chưa xác định được mô tả rõ.
- [ ] Mẫu số không loại bỏ các lỗi người dùng thực sự trải nghiệm.
- [ ] Logical request được phân biệt với attempt và retry.
- [ ] Task được đo từ lúc tiếp nhận đến trạng thái cuối; task đang mở được xử lý theo cohort hoặc deadline.
- [ ] Journey được đo từ mục tiêu bắt đầu đến kết quả nghiệp vụ có thể xác minh.
- [ ] Latency dùng phân phối và phân vị phù hợp; percentile được tổng hợp đúng.
- [ ] SLO nêu đơn vị, mẫu số, ngưỡng, cửa sổ và quy tắc ngoại lệ.
- [ ] Metric, log và trace có thể liên kết mà không làm cardinality metric tăng không kiểm soát.
- [ ] Có kiểm thử xác minh event tốt/xấu, retry, lỗi phụ thuộc, backlog và hành vi phục hồi.
- [ ] Kết quả telemetry được đối chiếu với dữ liệu nghiệp vụ thực tế.

Khi đo đúng ở cấp request, task và journey, nhóm có thể nhìn thấy cả chất lượng phản hồi kỹ thuật lẫn kết quả mà người dùng thực sự nhận được. Các SLI có mẫu số rõ ràng giúp SLO có ý nghĩa, hỗ trợ phát hiện suy giảm sớm và cung cấp bằng chứng đáng tin cậy khi kiểm thử độ tin cậy hoặc đánh giá sự cố.
