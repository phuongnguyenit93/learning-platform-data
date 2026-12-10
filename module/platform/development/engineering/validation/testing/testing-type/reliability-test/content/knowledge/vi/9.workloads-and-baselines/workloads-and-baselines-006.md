# Theo dõi goodput thay vì chỉ đếm tổng phản hồi

## Mục tiêu bài học

Trong kiểm thử tải và độ tin cậy, số phản hồi mỗi giây không cho biết đầy đủ hệ thống đã hoàn thành được bao nhiêu công việc có ích. Một dịch vụ có thể trả nhiều HTTP 200 nhưng dữ liệu sai, thao tác bị trùng hoặc kết quả đến sau deadline. Ngược lại, retry có thể làm tổng số response tăng lên dù số giao dịch người dùng hoàn tất không tăng.

Goodput đo tốc độ hoàn thành công việc hợp lệ theo tiêu chí đã định nghĩa. Theo dõi goodput giúp nhóm đánh giá năng lực phục vụ thực tế khi tải tăng, dependency chậm, fault injection, failover hoặc chạy dài hạn.

Sau bài học, bạn có thể:

- Phân biệt offered load, response throughput, successful throughput và goodput.
- Định nghĩa một logical operation thành công theo tính đúng đắn và thời hạn nghiệp vụ.
- Tính goodput rate và tỷ lệ goodput từ dữ liệu thử nghiệm.
- Xử lý retry, response trùng, timeout và thao tác hoàn tất muộn mà không đếm sai.
- Thiết kế workload và telemetry để theo dõi goodput trong baseline, fault window và recovery window.
- Liên kết goodput với SLI/SLO, latency, backlog, tính nhất quán dữ liệu và bằng chứng phục hồi.

## 1. Vì sao tổng số phản hồi có thể gây hiểu nhầm?

Giả sử một API nhận 1.000 thao tác đặt hàng mỗi giây. Trong cùng khoảng thời gian, server phát ra 1.000 response mỗi giây. Nhìn riêng con số này, có vẻ hệ thống đã xử lý đủ tải. Nhưng khi đối soát, chỉ 900 thao tác đạt tiêu chí đúng hạn; 50 thao tác kết thúc với lỗi nghiệp vụ, 30 thao tác tạo side effect trùng và 20 thao tác hoàn tất sau deadline. Các nhóm trạng thái trong ví dụ được phân loại riêng để tổng cộng 1.000 logical operation.

Response throughput vẫn là 1.000 response/giây, trong khi số thao tác hữu ích chỉ là 900 thao tác/giây theo tiêu chí ví dụ. Nếu chỉ nhìn response count, nhóm có thể kết luận sai rằng hệ thống giữ nguyên năng lực khi thực tế goodput đã giảm.

Một trường hợp khác xảy ra khi retry tăng mạnh. Một logical operation có thể tạo ra nhiều request attempt và nhiều response. Tổng response có thể tăng trong khi người dùng vẫn chờ cùng một giao dịch hoặc nhận kết quả không xác định.

Vì vậy, cần phân biệt:

- Hệ thống nhận bao nhiêu công việc.
- Hệ thống phát ra bao nhiêu phản hồi.
- Bao nhiêu thao tác nghiệp vụ thực sự hoàn tất.
- Bao nhiêu thao tác hoàn tất đúng, không trùng và trong thời hạn chấp nhận.

Goodput tập trung vào câu hỏi cuối cùng.

## 2. Các khái niệm throughput và goodput

### 2.1. Offered load

Offered load là lượng công việc mà workload generator hoặc client cố gắng đưa vào hệ thống trong một đơn vị thời gian. Có thể biểu diễn bằng request/giây, logical operation/giây, message/giây hoặc batch/giờ.

Offered load là tải được yêu cầu, không đảm bảo hệ thống đã nhận hoặc xử lý đủ. Nếu generator bị bão hòa, request rate thực tế có thể thấp hơn cấu hình. Nếu gateway từ chối sớm, accepted rate cũng có thể thấp hơn offered rate.

### 2.2. Response throughput

Response throughput là số phản hồi mà một thành phần phát ra trong một đơn vị thời gian. Tùy điểm đo, response có thể là HTTP response, RPC result, message acknowledgment hoặc kết quả từ worker.

Chỉ số này hữu ích để đánh giá hoạt động giao tiếp, nhưng không nhất thiết phản ánh số thao tác nghiệp vụ hoàn tất. Một request retry nhiều lần có thể tạo nhiều response; một response lỗi cũng được tính nếu bộ đếm chỉ đếm tổng phản hồi.

### 2.3. Successful throughput

Successful throughput thường đếm số request hoặc attempt có kết quả thành công ở tầng giao tiếp, ví dụ HTTP 2xx. Chỉ số này tốt hơn tổng response nhưng vẫn có thể đánh giá quá cao kết quả nếu response không xác nhận dữ liệu đã commit hoặc nghiệp vụ đã hoàn tất.

Ví dụ, API trả `202 Accepted` khi đã nhận job vào hàng đợi. Đây là thành công ở bước tiếp nhận, nhưng chưa chứng minh job đã hoàn tất. Cần đo riêng accepted rate và completion rate ở worker.

### 2.4. Goodput

Goodput là tốc độ hoàn thành công việc hữu ích, hợp lệ theo hợp đồng nghiệp vụ và tiêu chí chất lượng đã xác định. Với một API giao dịch, một logical operation chỉ được tính là goodput khi:

- Có trạng thái cuối cùng thành công theo nghiệp vụ.
- Kết quả dữ liệu đúng và được ghi nhận bền vững ở điểm commit được quy định.
- Không bị đếm trùng dù có nhiều request attempt hoặc message delivery.
- Đáp ứng giới hạn thời gian nếu tiêu chí goodput yêu cầu hoàn tất trong deadline.

Không có một định nghĩa goodput chung cho mọi hệ thống. Nhóm phải xác định đơn vị công việc, điểm hoàn tất, tiêu chí đúng và cửa sổ thời gian trước khi đo.

## 3. Hai cách đo goodput cần phân biệt

Trong thực tế, “goodput” đôi khi được dùng để chỉ tốc độ thao tác hữu ích mỗi giây, đôi khi được dùng để chỉ tỷ lệ công việc hữu ích trên tổng công việc được đưa vào. Để tránh nhập nhằng, nên đặt tên riêng cho hai phép đo.

### 3.1. Goodput rate

Goodput rate là số logical operation hợp lệ hoàn tất trong một đơn vị thời gian:

\[
\text{Goodput rate} =
\frac{\text{Số logical operation hợp lệ hoàn tất}}{\text{Thời lượng đo}}
\]

Đơn vị có thể là operation/giây, transaction/giây, message/giây hoặc record/giây. Với workload hỗn hợp, không nên cộng các loại operation có chi phí và giá trị khác nhau thành một con số nếu không có quy tắc quy đổi rõ.

### 3.2. Goodput ratio

Goodput ratio là tỷ lệ logical operation hợp lệ hoàn tất trên số logical operation hợp lệ được đưa vào cùng một cohort hoặc tập đo:

\[
\text{Goodput ratio} =
\frac{\text{Logical operation hợp lệ hoàn tất}}{\text{Logical operation hợp lệ được đưa vào}}
\times 100\%
\]

Mẫu số phải được định nghĩa rõ. Có thể dùng số operation hợp lệ được phát từ client, hoặc số operation hợp lệ được hệ thống chấp nhận. Hai lựa chọn trả lời câu hỏi khác nhau:

- So với số được phát: phản ánh cả việc từ chối trước khi nhận và lỗi trong xử lý.
- So với số được chấp nhận: phản ánh chất lượng hoàn tất sau điểm tiếp nhận.

Nên theo dõi cả offered operation rate, accepted operation rate và completion/goodput rate để xác định hệ thống mất công việc ở giai đoạn nào.

### 3.3. Định nghĩa đơn vị đo trước khi tính

Đối với API đặt hàng, đơn vị có thể là một ý định tạo đơn của người dùng. Đối với xử lý message, đơn vị có thể là một message ID duy nhất được xử lý thành công. Đối với batch, đơn vị có thể là một record hợp lệ hoặc một batch đã commit đầy đủ.

Không trộn request attempt, message delivery và logical operation trong cùng một mẫu số. Một operation có thể được thử lại nhiều lần nhưng vẫn chỉ là một đơn vị nghiệp vụ.

## 4. Xác định điều kiện để một operation được tính là goodput

Định nghĩa thành công là phần quan trọng nhất. Nếu tiêu chí quá lỏng, goodput bị thổi phồng; nếu tiêu chí không phù hợp, chỉ số có thể đánh giá thấp một hệ thống vẫn đáp ứng đúng nhu cầu.

### 4.1. Trạng thái nghiệp vụ cuối cùng

Chọn một trạng thái được xem là hoàn tất. Ví dụ:

- Đơn hàng đã được commit và có mã đơn hợp lệ.
- Thanh toán đã được xác nhận bởi hệ thống có thẩm quyền.
- Message đã được consumer xử lý và side effect được lưu bền vững.
- Báo cáo đã được tạo đầy đủ và có thể truy xuất.

Không tính một thao tác chỉ vì gateway đã trả response hoặc broker đã nhận message nếu công việc thực tế vẫn đang chờ xử lý.

### 4.2. Tính đúng đắn và tính toàn vẹn

Operation chỉ là goodput nếu kết quả đáp ứng điều kiện nghiệp vụ. Có thể cần kiểm tra:

- Các trường bắt buộc và giá trị trong kết quả.
- Invariant hoặc quy tắc nghiệp vụ.
- Khóa duy nhất và idempotency để tránh ghi trùng.
- Trạng thái commit bền vững.
- Quan hệ tham chiếu và tính nhất quán giữa các hệ thống.

Với thao tác bất đồng bộ, cần xác định điểm hoàn tất: consumer ack, transaction downstream commit hay trạng thái cuối cùng đã hội tụ. Điểm này phải phù hợp với lời hứa mà API hoặc sản phẩm đưa ra.

### 4.3. Deadline và latency

Một operation có thể hoàn tất đúng nhưng quá muộn để còn hữu ích. Nếu nghiệp vụ yêu cầu phản hồi trong 2 giây, kết quả sau 15 giây có thể được tính là completed-late nhưng không phải goodput-in-deadline.

Nên phân biệt:

- `completed_success`: hoàn tất đúng về nghiệp vụ, bất kể thời gian.
- `completed_on_time`: hoàn tất đúng và trong deadline.
- `completed_late`: hoàn tất đúng nhưng vượt deadline.
- `failed`: kết thúc với trạng thái lỗi.
- `unknown`: chưa xác định được kết quả cuối cùng.

Từ đó có thể báo cáo goodput rate tổng hợp và goodput đúng hạn riêng. Không loại bỏ completed-late khỏi mọi báo cáo; nó vẫn hữu ích để hiểu backlog và phục hồi, nhưng không nên tính vào chỉ số đúng hạn nếu SLO quy định deadline.

### 4.4. Phạm vi thành công cho tác vụ nhiều bước

Với một workflow nhiều bước, xác định rõ bước nào là điểm commit nghiệp vụ. Ví dụ, tạo đơn có thể gồm giữ hàng, ghi đơn và phát sự kiện. Nếu đơn đã commit nhưng notification chưa gửi, operation có thể vẫn là goodput của chức năng tạo đơn; notification được theo dõi bằng SLI riêng.

Không bắt buộc mọi side effect tùy chọn phải hoàn tất mới tính operation thành công. Ngược lại, nếu đồng bộ kho là điều kiện bắt buộc để xác nhận đơn, không thể tính goodput trước khi điều kiện đó đạt. Tiêu chí phụ thuộc hợp đồng nghiệp vụ, không chỉ kiến trúc kỹ thuật.

## 5. Ví dụ tính goodput

### 5.1. Đếm response và goodput cho API đồng bộ

Trong một cửa sổ 10 giây, workload phát 10.000 logical operation hợp lệ. Server ghi nhận:

| Kết quả | Số lượng |
|---|---:|
| Tổng response phát ra | 10.200 |
| Response 2xx | 9.700 |
| Operation có trạng thái nghiệp vụ thành công | 9.400 |
| Operation thành công và đúng hạn | 9.100 |

Response throughput là:

\[
10\,200 / 10 = 1\,020\text{ response/giây}
\]

Goodput rate đúng hạn là:

\[
9\,100 / 10 = 910\text{ operation/giây}
\]

Goodput ratio đúng hạn so với số operation được phát là:

\[
9\,100 / 10\,000 \times 100\% = 91\%
\]

Con số 1.020 response/giây cao hơn 910 operation hữu ích/giây vì response count có thể bao gồm retry, response lỗi hoặc phản hồi không xác nhận hoàn tất nghiệp vụ.

### 5.2. Retry làm response count tăng

Giả sử 1.000 logical operation tạo ra 1.250 request attempt do retry. Server phát 1.250 response; 1.100 response là 2xx, nhưng sau khi deduplicate và đối soát chỉ có 960 operation thành công đúng hạn.

| Chỉ số | Giá trị |
|---|---:|
| Logical operation được phát | 1.000 |
| Request attempt | 1.250 |
| Response tổng | 1.250 |
| Response 2xx | 1.100 |
| Good operation đúng hạn | 960 |
| Goodput ratio đúng hạn | 96% |

Nếu chỉ báo cáo 1.250 response hoặc 1.100 response 2xx, nhóm sẽ bỏ qua việc 40 logical operation không đạt tiêu chí goodput đúng hạn và có 250 attempt bổ sung do retry.

### 5.3. Workload bất đồng bộ

Với API trả `202 Accepted`, cần đo ít nhất ba giai đoạn:

1. **Accepted rate:** tốc độ hệ thống nhận job hợp lệ.
2. **Completion goodput:** tốc độ job đạt trạng thái cuối cùng đúng nghiệp vụ.
3. **Backlog/age:** số job đang chờ và tuổi job cũ nhất.

Nếu API nhận 500 job/giây nhưng worker chỉ hoàn tất 420 job/giây, backlog có thể tăng khoảng 80 job/giây trong điều kiện đơn giản. Accepted throughput không phải goodput. Khi đo theo cohort, cần theo dõi cùng tập job đến trạng thái cuối cùng để tính tỷ lệ hoàn tất.

## 6. Đếm retry, duplicate và operation chưa rõ kết quả

### 6.1. Request attempt khác logical operation

Một logical operation có thể tạo nhiều attempt do retry, reconnect hoặc redelivery. Mỗi attempt cần ID riêng để quan sát hành vi kỹ thuật, trong khi tất cả attempt cùng tham chiếu một operation ID.

Ví dụ:

```text
operation_id = order-test-000042
  attempt_id = 1 -> timeout ở caller
  attempt_id = 2 -> response 200
  operation state -> committed, đúng hạn theo deadline cuối
```

Operation chỉ được tính một lần trong goodput. Attempt đầu vẫn được ghi nhận là timeout để phân tích độ tin cậy của request path. Nếu attempt thứ hai tạo đơn trùng, operation không đạt tiêu chí correctness dù có response 200.

### 6.2. Idempotency và deduplication

Với thao tác ghi, dùng idempotency key hoặc operation ID ổn định qua các lần retry. Server cần trả lại kết quả của operation đã xử lý hoặc ngăn side effect bị thực hiện nhiều lần theo hợp đồng.

Để tính goodput:

- Đếm một operation ID duy nhất.
- Xác minh trạng thái cuối tại nguồn dữ liệu chuẩn.
- Kiểm tra side effect không bị lặp.
- Ghi riêng số duplicate attempt, duplicate commit và idempotency conflict.

Không deduplicate chỉ dựa trên payload giống nhau nếu hai thao tác giống nội dung nhưng là hai ý định độc lập của người dùng.

### 6.3. Timeout và kết quả unknown

Timeout ở caller không chứng minh server chưa commit. Operation có thể ở trạng thái unknown cho đến khi tra cứu bằng operation ID hoặc đối soát nguồn dữ liệu chuẩn.

Không tính unknown là goodput. Cũng không tự động coi mọi unknown là failure cuối cùng nếu hệ thống còn đang xử lý. Báo cáo nên có số operation chưa xác định và thời gian tồn tại của chúng; sau recovery, cập nhật trạng thái cuối khi có bằng chứng.

### 6.4. Retry amplification

Theo dõi tỷ lệ attempt trên logical operation:

\[
\text{Attempt amplification} =
\frac{\text{Tổng request attempt}}{\text{Logical operation được phát}}
\]

Giá trị lớn hơn 1 có thể bình thường khi có retry, nhưng tăng đột ngột trong fault window là dấu hiệu cần điều tra. Kết hợp với retry rate, timeout rate và goodput để xác định retry có giúp hoàn tất công việc hay chỉ làm tăng tải.

## 7. Đo goodput theo cửa sổ thời gian và cohort

Đo goodput theo thời gian cần xử lý cẩn thận các operation bắt đầu ở cửa sổ này nhưng kết thúc ở cửa sổ sau.

### 7.1. Completion-window goodput

Completion-window goodput đếm operation hợp lệ hoàn tất trong một cửa sổ thời gian chia cho độ dài cửa sổ. Cách này hữu ích để quan sát năng lực hoàn tất hiện tại và sự thay đổi theo từng phút.

Tuy nhiên, một operation được bắt đầu trước cửa sổ vẫn có thể hoàn tất bên trong cửa sổ. Vì vậy, completion-window goodput không tự nó cho biết tỷ lệ thành công của đúng cohort request được phát trong cửa sổ.

### 7.2. Cohort completion ratio

Cohort completion ratio nhóm các operation theo thời điểm được phát hoặc được chấp nhận, sau đó theo dõi chúng đến trạng thái cuối cùng:

\[
\text{Cohort completion ratio} =
\frac{\text{Operation trong cohort hoàn tất đúng tiêu chí}}{\text{Operation hợp lệ trong cohort}}
\times 100\%
\]

Cần quy định thời gian chờ tối đa để cohort được xem là đã trưởng thành. Những operation chưa có trạng thái cuối khi hết thời hạn phải được phân loại riêng, không biến mất khỏi mẫu số.

### 7.3. Chọn cửa sổ đo

Chọn cửa sổ đủ dài để có số lượng operation có ý nghĩa nhưng đủ ngắn để thấy sự thay đổi trong fault window. Có thể theo dõi:

- Cửa sổ ngắn để phát hiện suy giảm tức thời.
- Cửa sổ theo phút để so sánh baseline, fault và recovery.
- Cửa sổ SLO để đánh giá mục tiêu dài hạn.
- Cohort theo thời điểm phát để đo kết quả cuối cùng của một nhóm operation.

Không trộn completion rate của một cửa sổ với offered load của cửa sổ khác mà không nêu rõ cách ghép dữ liệu.

## 8. Thiết kế workload và baseline cho goodput

### 8.1. Chọn workload đại diện

Workload cần phản ánh các loại operation quan trọng và tỷ lệ tương đối của chúng. Ví dụ, hệ thống thương mại điện tử có thể có đọc danh mục, tìm kiếm, tạo đơn, thanh toán và cập nhật trạng thái kho. Một workload chỉ gồm request đọc rẻ sẽ không cho biết goodput của giao dịch ghi.

Ghi rõ:

- Tỷ lệ từng loại operation.
- Kích thước payload và phân bố dữ liệu.
- Request rate, concurrency và mô hình arrival.
- Tỷ lệ operation có dependency hoặc side effect bất đồng bộ.
- Deadline và tiêu chí correctness cho từng loại.
- Cách tạo ID, retry và đối soát operation.

Nếu các loại operation có giá trị nghiệp vụ khác nhau, báo cáo goodput theo từng loại. Không cộng một lượt đọc cache và một giao dịch thanh toán thành một đơn vị chung nếu không có quy tắc trọng số được thống nhất.

### 8.2. Baseline

Chạy workload không fault trong môi trường ổn định để đo:

- Offered operation rate và accepted operation rate.
- Response throughput và successful response rate.
- Goodput rate, goodput ratio và completed-late ratio.
- p50/p95/p99 latency.
- Retry amplification, timeout và error rate.
- Worker/connection pool, CPU, memory, queue depth và message age.
- Số duplicate, operation unknown và kết quả đối soát.

Baseline là mốc so sánh cho các lần chạy fault. Nếu goodput đã thấp hơn kỳ vọng khi không có fault, cần điều tra workload, môi trường hoặc định nghĩa thành công trước khi kết luận về fault injection.

### 8.3. Load generator không được làm sai số đo

Xác minh generator thực sự phát được offered load đã định và có thể tiếp tục ghi nhận latency khi server chậm. Theo dõi CPU, memory, network, socket, connection và lịch phát request của generator.

Với closed-loop workload, tốc độ gửi có thể giảm khi response chậm, khiến hệ thống trông như vẫn duy trì tỷ lệ hoàn tất cao. Với open-loop workload, generator giữ arrival rate độc lập hơn với response time nhưng phải ghi nhận request bị trễ hoặc bỏ lỡ. Chọn mô hình phù hợp với câu hỏi kiểm thử và ghi rõ trong báo cáo.

## 9. Theo dõi goodput trong các kịch bản reliability

### 9.1. Quá tải

Khi tăng offered load, response throughput có thể tiếp tục tăng trong khi goodput đạt đỉnh rồi giảm. Đây là dấu hiệu hệ thống đã vượt vùng năng lực hữu ích.

Theo dõi đồng thời:

- Offered load, accepted rate và completed goodput.
- Error rate, timeout, 429 và retry amplification.
- p95/p99 latency và số operation completed-late.
- Queue depth, queue age và tốc độ drain.
- Tài nguyên pool/worker và saturation.

Điểm bão hòa hữu ích thường là mức tải cao nhất mà hệ thống vẫn duy trì goodput và các SLO trong giới hạn, không phải mức có response count cao nhất.

### 9.2. Dependency chậm hoặc lỗi một phần

Fault injection có thể làm dependency tăng latency hoặc trả lỗi theo tỷ lệ. Quan sát goodput của chức năng phụ thuộc và của các chức năng độc lập.

Nếu circuit breaker mở và từ chối sớm, response count có thể giảm nhưng tài nguyên được bảo vệ. Goodput của chức năng phụ thuộc có thể giảm theo chính sách, trong khi goodput của chức năng độc lập được giữ ổn định. Đây có thể là hành vi mong đợi nếu graceful degradation đã được thiết kế.

### 9.3. Failover

Trong chuyển vùng hoặc chuyển replica, tổng response có thể tăng do retry và reconnect. Cần đo logical operation hoàn tất, operation bị trùng, operation unknown và thời điểm goodput trở lại mức ổn định.

Không kết luận failover thành công chỉ vì health check xanh hoặc response 2xx xuất hiện lại. Cần xác minh giao dịch đầu-cuối, dữ liệu đã commit, backlog và consistency.

### 9.4. Soak test

Trong chạy dài hạn, goodput có thể giảm từ từ do memory leak, connection leak, queue tích lũy, cache degradation hoặc tác vụ định kỳ. Theo dõi goodput theo từng cửa sổ và so sánh xu hướng với latency, resource utilization và backlog.

Một hệ thống có thể giữ response throughput nhưng goodput giảm dần vì nhiều operation hoàn tất muộn hoặc dữ liệu downstream không hội tụ. Lưu kết quả theo thời gian thay vì chỉ lấy trung bình toàn bài.

### 9.5. Recovery window

Sau khi gỡ fault, goodput có thể vượt baseline tạm thời khi hệ thống xử lý backlog. Cần phân biệt:

- Goodput của operation mới được tiếp nhận.
- Tốc độ hoàn tất backlog cũ.
- Tổng completion throughput.
- Thời điểm queue và age trở lại vùng bình thường.

Nếu cộng tất cả vào một con số, nhóm có thể hiểu nhầm năng lực phục vụ request mới. Nên báo cáo riêng new-work goodput và backlog drain rate khi có backlog đáng kể.

## 10. Xây dựng SLI/SLO dựa trên goodput

Goodput có thể là một SLI phù hợp cho chức năng mà kết quả cuối cùng quan trọng hơn response giao tiếp. Một SLI tốt phải có đơn vị đo, mẫu số, tiêu chí thành công và cửa sổ rõ ràng.

Ví dụ định nghĩa:

```yaml
service: order-api
window: 30d
goodput_sli:
  unit: logical_order_operation
  numerator: unique_operations_committed_correctly_within_deadline
  denominator: eligible_operations_offered_by_test_or_client
  target: 99.5%
  deduplicate_by: operation_id
  verify_commit_at: order_database
  deadline: 2s
```

Đây là ví dụ minh họa, không phải SLO đề xuất cho mọi dịch vụ. Với API bất đồng bộ, deadline có thể tính đến thời gian hoàn tất job thay vì thời gian trả `202 Accepted`. Với một số nghiệp vụ, mẫu số có thể là operation đã được chấp nhận; cần công bố lựa chọn và lý do.

### 10.1. Goodput SLI không thay thế các SLI khác

Goodput cần được đọc cùng:

- Availability theo thời gian và theo request.
- Latency phân vị và deadline miss.
- Error rate, retry rate và timeout.
- Saturation, queue depth và backlog age.
- Correctness/consistency và dữ liệu thiếu/trùng.

Goodput cao trong một cửa sổ có thể che giấu latency tăng hoặc backlog đang tích lũy. Ngược lại, goodput thấp có thể đến từ load generator không phát đủ tải hoặc tiêu chí thành công sai. Cần kiểm tra nguồn đo trước khi quy kết cho service.

### 10.2. Error budget

Nếu SLO goodput ratio là 99,5%, tỷ lệ operation không đạt tiêu chí tối đa theo định nghĩa mẫu số là 0,5%. Với 200.000 operation hợp lệ, error budget tương ứng là 1.000 operation không đạt.

Không quy đổi error budget này trực tiếp thành số phút downtime. Goodput đo công việc hữu ích; time-based availability đo thời lượng khả dụng. Hai chỉ số có mẫu số khác nhau và cần được theo dõi riêng nếu cả hai quan trọng.

## 11. Truy vấn và tổ chức dữ liệu đo

Để tính goodput chính xác, cần một bản ghi theo logical operation hoặc một bảng tổng hợp đảm bảo mỗi operation chỉ xuất hiện một lần.

### 11.1. Mô hình dữ liệu tối thiểu

| Trường | Mục đích |
|---|---|
| `experiment_id` | Liên kết với thí nghiệm |
| `run_id` | Phân biệt lần chạy |
| `operation_id` | Định danh logical operation duy nhất |
| `attempt_id` | Định danh từng request attempt |
| `operation_type` | Phân đoạn loại công việc |
| `offered_at` | Thời điểm client phát operation |
| `accepted_at` | Thời điểm hệ thống chấp nhận |
| `completed_at` | Thời điểm có trạng thái cuối |
| `terminal_status` | Success, failed, cancelled hoặc unknown |
| `correctness_status` | Kết quả kiểm tra dữ liệu/nghiệp vụ |
| `deadline_at` | Deadline của operation |
| `commit_reference` | Tham chiếu bằng chứng commit |

Không nhất thiết phải lưu payload đầy đủ. ID, trạng thái, timestamp và tham chiếu commit thường đủ cho phép đo; dữ liệu nhạy cảm cần được loại bỏ hoặc bảo vệ.

### 11.2. Pseudocode tính goodput

```sql
SELECT
  COUNT(DISTINCT operation_id) AS good_operations,
  CAST(COUNT(DISTINCT operation_id) AS DECIMAL(18, 4)) / 60.0 AS goodput_per_second
FROM operation_results
WHERE run_id = :run_id
  AND terminal_status = 'SUCCESS'
  AND correctness_status = 'VALID'
  AND completed_at <= deadline_at
  AND completed_at >= :window_start
  AND completed_at < :window_end;
```

Truy vấn chỉ minh họa. Trong hệ thống thực, cần bảo đảm mỗi `operation_id` có một trạng thái cuối đã được hợp nhất, không đếm các bản ghi attempt lặp. Nếu mẫu số là cohort được phát trong cửa sổ, hãy lọc cohort theo `offered_at` rồi theo dõi trạng thái cuối, thay vì chỉ lọc `completed_at`.

### 11.3. Phân đoạn dữ liệu

Phân tích goodput theo operation type, endpoint, tenant thử nghiệm, vùng, dependency và giai đoạn baseline/fault/recovery. Tránh tạo nhãn metric có cardinality quá cao như operation ID trên mọi time series; có thể dùng log/event store để truy vấn từng operation và metric tổng hợp cho dashboard.

## 12. Những sai lầm thường gặp

- **Đồng nhất response throughput với goodput:** tính cả response lỗi hoặc phản hồi không hoàn tất nghiệp vụ.
- **Dùng HTTP 2xx làm điều kiện thành công duy nhất:** bỏ qua commit, correctness và trạng thái downstream.
- **Đếm từng retry thành một operation:** làm goodput cao giả tạo.
- **Bỏ qua operation unknown:** các thao tác timeout có thể đã commit hoặc còn đang xử lý.
- **Không đặt deadline:** operation hoàn tất rất muộn vẫn được tính là goodput dù không còn hữu ích.
- **Trộn request attempt và logical operation:** tử số và mẫu số không cùng đơn vị.
- **Không phân biệt accepted với completed:** đặc biệt sai với API trả `202 Accepted` và worker bất đồng bộ.
- **Cộng workload khác loại không có trọng số:** một operation rẻ có thể che việc giao dịch quan trọng bị suy giảm.
- **Không đối soát duplicate và dữ liệu:** response thành công nhưng side effect bị lặp.
- **Chỉ đo trung bình toàn bài:** bỏ lỡ goodput giảm dần hoặc phục hồi chậm theo thời gian.
- **Không kiểm tra load generator:** generator thiếu tải khiến goodput thấp không phải do service.
- **Quy đổi goodput error budget thành downtime:** dùng sai đơn vị và mẫu số.

## 13. Checklist hoàn thành

- [ ] Đã định nghĩa logical operation và điểm hoàn tất nghiệp vụ.
- [ ] Đã phân biệt offered load, accepted rate, response throughput và goodput.
- [ ] Đã định nghĩa goodput rate và goodput ratio cùng mẫu số rõ ràng.
- [ ] Đã quy định điều kiện correctness, commit, deduplication và deadline.
- [ ] Đã theo dõi request attempt riêng với operation ID.
- [ ] Đã xử lý timeout, completed-late và trạng thái unknown.
- [ ] Đã chọn workload đại diện và xác minh load generator.
- [ ] Đã lưu baseline và đo riêng fault window, recovery window.
- [ ] Đã phân tích goodput cùng latency, throughput, saturation và backlog.
- [ ] Đã đối soát dữ liệu, duplicate và trạng thái downstream.
- [ ] Đã định nghĩa SLI/SLO goodput và error budget đúng đơn vị.
- [ ] Đã lưu log, metric, trace, operation ID và bằng chứng commit để tái kiểm tra.

Response count cho biết hệ thống đã phát ra bao nhiêu phản hồi; goodput cho biết bao nhiêu công việc hợp lệ thực sự hoàn tất theo tiêu chí đã thống nhất. Theo dõi cả hai cùng offered load, latency, backlog và tính đúng đắn dữ liệu giúp nhóm tìm được điểm bão hòa thực, đánh giá chính xác tác động của fault và chứng minh năng lực phục vụ sau phục hồi.
