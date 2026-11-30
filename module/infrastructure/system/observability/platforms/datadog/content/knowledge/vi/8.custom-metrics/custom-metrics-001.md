# Thiết kế metric từ câu hỏi nghiệp vụ hoặc vận hành

Một custom metric có giá trị khi giúp trả lời một câu hỏi và dẫn tới một quyết định. “Cần thêm metrics thanh toán” còn quá rộng. “Tỷ lệ lỗi kỹ thuật của các lần gọi thanh toán có tăng đủ để cần điều tra không?” đã chỉ ra điều muốn đo, phạm vi và hành động có thể xảy ra.

Trong Datadog, việc gửi được một con số chỉ là một phần của thiết kế. Cần định nghĩa con số được tạo lúc nào, biểu diễn điều gì, thuộc nhóm nào và được tổng hợp ra sao. Nếu những điều này chưa rõ, dashboard có thể rất đẹp nhưng mỗi nhóm lại hiểu một nghĩa.

Bài học đưa ra quy trình từ câu hỏi đến hợp đồng metric, dùng các ví dụ thanh toán và hàng đợi. Mục tiêu là tạo dữ liệu đủ để quan sát và hành động, với ngữ nghĩa có thể kiểm chứng cùng chi phí thu thập có kiểm soát.

## 1. Bắt đầu bằng quyết định cần hỗ trợ

Một câu hỏi tốt nên có bốn phần:

```text
Đối tượng + hiện tượng + phạm vi + quyết định
```

Ví dụ:

| Câu hỏi ban đầu | Câu hỏi có thể thiết kế phép đo |
| --- | --- |
| Thanh toán có ổn không? | Trong production, lỗi kỹ thuật ở các lần gọi thanh toán có tăng so với mức chấp nhận để cần điều tra không? |
| Queue có vấn đề không? | Công việc đã sẵn sàng có phải chờ quá lâu trước khi được xử lý không? |
| Job có chạy tốt không? | Tốc độ hoàn tất có đáp ứng lượng việc đến và giữ thời gian chờ trong giới hạn không? |
| Phiên bản mới có nhanh hơn không? | Với loại request và tải tương đương, phân bố thời lượng có thay đổi giữa hai phiên bản không? |

Sau đó hỏi người sẽ dùng dữ liệu: khi con số thay đổi, họ sẽ làm gì? Một metric không có người dùng hoặc mục đích có thể chưa cần thu ngay.

### Phân biệt câu hỏi về trạng thái, sự kiện và phân bố

- Trạng thái: hiện có bao nhiêu công việc đang chờ?
- Sự kiện: trong khoảng vừa qua có bao nhiêu công việc hoàn tất?
- Phân bố: mỗi công việc phải chờ lâu đến mức nào?

Ba câu hỏi không nên dùng chung một metric chỉ vì đều liên quan đến queue.

## 2. Quy trình từ câu hỏi đến metric

```mermaid
flowchart LR
    Q[Câu hỏi và quyết định] --> S[Định nghĩa phạm vi cùng mốc đo]
    S --> T[Chọn kiểu và đơn vị]
    T --> C[Chọn tags và cách tổng hợp]
    C --> P[Chọn đường phát dữ liệu]
    P --> V[Kiểm chứng bằng tình huống hữu hạn]
    V --> U[Dashboard, monitor hoặc báo cáo]
    U --> R[Xem lại giá trị và chi phí]
```

Không nhất thiết một câu hỏi chỉ cần một metric. Tỷ lệ lỗi cần cả tử số và mẫu số; khả năng xử lý queue thường cần lưu lượng vào, lưu lượng ra, backlog và tuổi công việc.

Ngược lại, một metric có thể phục vụ nhiều góc nhìn khi hợp đồng rõ và các chiều phân nhóm phù hợp.

## 3. Viết hợp đồng trước khi instrument

Một hợp đồng metric tối thiểu nên có:

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| Tên | Metric được truy vấn dưới tên nào? |
| Ý nghĩa | Đại lượng chính xác là gì? |
| Đơn vị quan sát | Một request, một lần thử, một checkout hay một job? |
| Kiểu | Gauge, count/rate hoặc phân bố? |
| Đơn vị giá trị | Job, request, byte, giây, mili giây...? |
| Mốc đo | Khi nào bắt đầu/kết thúc hoặc phát giá trị? |
| Phạm vi | Một queue, một instance, một service hay toàn hệ thống? |
| Tags | Những chiều nào cần để điều tra hoặc ra quyết định? |
| Thiếu dữ liệu | Khi nào không có điểm, khi nào phải gửi 0? |
| Đường phát | DogStatsD, API, custom check hoặc cơ chế phù hợp? |
| Chủ sở hữu | Ai duy trì định nghĩa và xử lý lỗi? |
| Kiểm chứng | Tình huống nào chứng minh đúng nghĩa? |

Ví dụ tài liệu thiết kế:

```yaml
metric_contract:
  name: commerce.payment.attempts
  meaning: completed_payment_attempts_by_terminal_outcome
  observation_unit: one_payment_attempt
  type: event_count
  unit: attempt
  emit_at: terminal_result_of_attempt
  owner: checkout-team
  tags:
    - service
    - env
    - outcome
    - region_when_known
  allowed_outcomes:
    - success
    - declined
    - technical_error
```

Đây là hợp đồng khái niệm, không phải schema API Datadog. Nó cần được chuyển thành cơ chế instrument và thu thập cụ thể.

## 4. Chọn đơn vị quan sát đúng

### 4.1. Request, attempt và kết quả nghiệp vụ khác nhau

Một checkout người dùng có thể gọi thanh toán hai lần do retry. Khi đó có thể có:

```text
1 checkout
2 payment attempts
1 kết quả checkout cuối cùng
```

Nếu metric cần đo lỗi giao tiếp đến dịch vụ thanh toán, các attempt là đơn vị hữu ích. Nếu cần biết người dùng hoàn tất checkout hay không, kết quả cuối cùng là đại lượng khác.

Không đặt tên `checkout.completed` nhưng tăng nó cho mỗi lần gọi thành công bên trong nếu một checkout có thể tạo nhiều lần gọi. Điều đó làm số liệu không còn cùng đơn vị với câu hỏi.

### 4.2. Lỗi kỹ thuật khác từ chối nghiệp vụ

Một thanh toán bị từ chối do điều kiện nghiệp vụ không luôn là lỗi hệ thống. Nên phân biệt các nhóm kết quả có nghĩa, ví dụ:

| Outcome | Ví dụ ý nghĩa |
| --- | --- |
| `success` | Lần thử kết thúc thành công theo hợp đồng |
| `declined` | Bị từ chối theo nghiệp vụ đã định nghĩa |
| `technical_error` | Không hoàn thành do lỗi kỹ thuật theo phân loại của hệ thống |

Định nghĩa cụ thể phải phù hợp nguồn. Timeout có thể khiến trạng thái giao dịch thực tế còn chưa biết; cần quy trình xác định kết quả cuối cùng riêng khi hệ thống có đặc điểm đó.

Không dùng HTTP status làm thay thế hoàn toàn cho kết quả nghiệp vụ nếu hai lớp có ngữ nghĩa khác nhau.

### 4.3. Một ví dụ kiểm đếm hữu hạn

Giả sử ba checkout đã có kết quả trong cùng lượt thử:

| Checkout | Các attempt | Kết quả cuối |
| --- | --- | --- |
| A | Thành công ngay | Thành công |
| B | Lỗi kỹ thuật, sau đó retry thành công | Thành công |
| C | Bị từ chối nghiệp vụ | Không hoàn tất theo lý do từ chối |

Theo hợp đồng đếm attempt:

```text
Tổng attempt hoàn tất = 4
Success attempt = 2
Technical error attempt = 1
Declined attempt = 1
```

Theo kết quả checkout:

```text
Checkout có kết quả cuối = 3
Checkout thành công = 2
```

Tỷ lệ lỗi kỹ thuật trên attempt là 1/4 = 25%. Tỷ lệ checkout thành công trong tập thử là 2/3. Hai tỷ lệ không mâu thuẫn; chúng dùng đơn vị quan sát khác nhau.

## 5. Chọn loại metric theo câu hỏi

### 5.1. Count cho sự kiện theo định nghĩa

Dùng đại lượng đếm khi muốn biết số lần một sự kiện xảy ra, ví dụ attempt kết thúc hoặc job hoàn tất.

Cần phân biệt giá trị tăng thêm với tổng tích lũy tại nguồn. Đường gửi quyết định cách chuyển thành count/rate trong Datadog. Không gửi tổng từ lúc khởi động như thể đó là số mới của mỗi khoảng nếu không có cơ chế xử lý tương ứng.

### 5.2. Gauge cho trạng thái

Dùng gauge cho queue depth, số worker đang bận hoặc số kết nối hiện tại. Giá trị mô tả trạng thái tại lần đo theo hợp đồng.

Nếu queue trống, gửi 0 khi nguồn đo được điều đó. Nếu không đọc được nguồn, không giả vờ gửi 0. Có thể cần tín hiệu riêng cho sức khỏe thu thập.

Một gauge được cập nhật bằng tăng/giảm trong ứng dụng có thể lệch nếu tiến trình dừng giữa hai mốc. Với trạng thái cần tin cậy, xem xét cách đo lại hoặc đối chiếu từ nguồn thực thay vì chỉ dựa vào các cập nhật trong bộ nhớ.

### 5.3. Phân bố cho thời lượng hoặc kích thước

Khi cần hiểu sự khác nhau giữa các request, dùng dữ liệu phân bố phù hợp. Ví dụ thời lượng checkout hoặc thời gian chờ trước khi job bắt đầu.

Nếu cần percentile toàn service qua nhiều nguồn, chọn cơ chế có thể hợp nhất phân bố phù hợp, chẳng hạn distribution được cấu hình đúng. Trung bình các p95 cục bộ không tạo p95 toàn service.

### 5.4. Một câu hỏi có thể cần nhiều loại

| Câu hỏi | Bộ đại lượng có thể cần |
| --- | --- |
| Queue có xử lý kịp không? | Lượng việc vào/ra, depth gauge, tuổi công việc sẵn sàng lâu nhất |
| Request có bị kẹt không? | Phân bố thời lượng hoàn tất, số đang xử lý, tuổi công việc đang chờ |
| Lỗi có ảnh hưởng người dùng không? | Attempt outcome, kết quả cuối cùng, lưu lượng và độ trễ |

Chọn bộ nhỏ đủ kiểm tra câu hỏi. Không tạo thêm nhiều metric gần nghĩa chỉ vì có thể phát được.

## 6. Thiết kế mốc đo và tránh khoảng mù

### 6.1. Thời lượng đo từ đâu đến đâu?

`checkout.duration` có thể đo:

- Từ khi nhận request đến trước lúc trả response.
- Chỉ phần xử lý sau khi được lấy khỏi queue.
- Toàn bộ hành trình bất đồng bộ đến kết quả cuối cùng.
- Một lần gọi phụ thuộc, chưa gồm retry tổng thể.

Các đại lượng đều có thể hữu ích nhưng cần tên và hợp đồng phân biệt. Hai nguồn khác mốc không nên bị gộp thành một phân bố chỉ vì cùng đơn vị mili giây.

### 6.2. Chỉ đo công việc hoàn tất có thể bỏ sót công việc bị kẹt

Nếu latency chỉ được phát khi request hoàn thành, các request đang treo chưa đóng góp vào phân bố đó. Một biểu đồ đẹp không loại trừ nhiều công việc đang chờ vô hạn.

Có thể bổ sung số công việc đang xử lý hoặc tuổi công việc cũ nhất khi điều đó trả lời một khoảng mù quan trọng. Với queue, phân bố thời gian chờ của các job đã bắt đầu không mô tả những job chưa bao giờ được lấy ra.

### 6.3. Định nghĩa tuổi công việc trong queue

Một metric như `shop.queue.oldest_ready_age` cần nói rõ:

```text
now - thời điểm sẵn sàng của job sẵn sàng lâu nhất chưa được lấy
```

Nếu queue có job được lên lịch trong tương lai, không trộn chúng vào backlog đã sẵn sàng nếu câu hỏi là khả năng đáp ứng công việc hiện tại.

Khi không có job sẵn sàng, giá trị 0 có thể là trạng thái hợp lệ theo hợp đồng. Khi không đọc được queue, dữ liệu thiếu phải được xử lý riêng.

## 7. Tử số, mẫu số và cửa sổ thời gian

### 7.1. Tỷ lệ lỗi cần cùng tập quan sát

Với attempt đã có kết quả:

```text
technical_error_ratio =
    technical_error_attempts / all_completed_attempts
```

Tử số và mẫu số cần cùng service, môi trường, region nếu đang phân vùng, khoảng thời gian và đơn vị quan sát.

Nếu hai nhóm có lượng request khác nhau, không lấy trung bình tỷ lệ lỗi không trọng số của từng nhóm để gọi là tỷ lệ toàn hệ thống. Tổng lỗi chia tổng attempt phù hợp thường là cơ sở đúng cho câu hỏi đó.

### 7.2. Mẫu số bằng 0 cần một chính sách

Không có attempt trong khoảng khác với không có lỗi trong một tập có traffic. Cần xác định cách dashboard và monitor xử lý mẫu số bằng 0, dữ liệu thiếu hoặc traffic quá ít.

Không tự điền một tỷ lệ 0% để mọi trường hợp đều trông khỏe. Có thể cần hiển thị không đủ dữ liệu hoặc theo dõi traffic/sức khỏe thu thập riêng.

### 7.3. Started và completed theo cùng phút không tự là conversion của cùng cohort

Giả sử checkout bắt đầu lúc 11:59:59 và hoàn tất lúc 12:00:05. Nó nằm ở phút khác khi đếm started và completed.

Chia completed trong một phút cho started trong cùng phút có thể phản ánh tốc độ vào/ra của hệ thống, nhưng không tự là tỷ lệ hoàn tất của đúng nhóm checkout bắt đầu trong phút đó. Khi có backlog hoặc thời gian xử lý dài, tỷ lệ theo khoảng có thể vượt 100% hoặc dao động mạnh mà không có lỗi đếm.

Nếu câu hỏi cần conversion của một cohort xác định, phải dùng nguồn và phương pháp giữ được quan hệ của các phần tử trong cohort. Metrics tổng hợp theo thời gian có thể chưa đủ để tái tạo quan hệ đó.

## 8. Chọn tags từ nhu cầu phân tích

Một tag nên có lý do: cần để xác định phạm vi, phân nhóm hoặc tìm chủ sở hữu.

| Tag | Mục đích có thể có | Lưu ý |
| --- | --- | --- |
| `service` | Danh tính ứng dụng | Giữ nhất quán giữa các tín hiệu |
| `env` | Tách lab/test/prod | Dùng tập giá trị chuẩn |
| `outcome` | Phân biệt kết quả | Nhóm hữu hạn, định nghĩa rõ |
| `region` | So sánh nơi triển khai | Chỉ gán khi quan hệ nguồn có cơ sở |
| `queue` | Xác định hàng đợi | Quản lý danh mục và vòng đời |
| `route` hoặc chiều tương ứng | So sánh loại endpoint | Chuẩn hóa route, tránh URL riêng từng tài nguyên |
| `version` | Đánh giá thay đổi phát hành | Cân nhắc nhu cầu và phạm vi hợp lý |

### 8.1. Chọn nhóm lỗi ổn định

Không đưa toàn bộ exception message vào tag. Một message có thể chứa ID, dữ liệu đầu vào hoặc nội dung thay đổi liên tục.

Có thể dùng một `reason_class` với danh mục hữu hạn nếu nó phục vụ điều tra. Các lỗi chưa phân loại cần một chính sách rõ và nguồn chi tiết ở logs/traces để xem thêm.

### 8.2. Giữ định danh chi tiết ở tín hiệu phù hợp

Request ID, trace ID, customer ID và mã đơn hàng thường không cần trong metric tags. Chúng có thể tạo cardinality cao hoặc chứa dữ liệu không cần thiết.

Metrics giúp đo quy mô; logs và traces giữ chi tiết của một tình huống theo thiết kế tương ứng. Liên hệ service/env/version giúp chuyển giữa các lớp mà không biến mọi ID thành một chuỗi metric.

### 8.3. Ước lượng tổ hợp thực tế

Không chỉ đếm số khóa. Hãy xem mỗi khóa có bao nhiêu giá trị và những tổ hợp nào thực sự xuất hiện. Một chiều có giá trị mới cho mỗi request có thể chi phối số chuỗi dù chỉ thêm một tag.

Các chiều có quan hệ phụ thuộc không cần nhân máy móc như thể mọi kết hợp đều tồn tại. Dùng ước lượng ban đầu rồi đối chiếu với dữ liệu sử dụng sau triển khai.

## 9. Chọn đường phát và hiểu độ tin cậy

| Đường | Điều cần xác nhận |
| --- | --- |
| DogStatsD đến Agent | Địa chỉ đầu nhận, kiểu dữ liệu, gom lô, flush và mức bảo đảm của phương tiện truyền |
| API trực tiếp | Xác thực, schema, timestamp, giới hạn, batch/retry và bản sao |
| Custom Agent check | Nguồn trạng thái, lịch đọc, timeout, lỗi schema và tín hiệu thu thập |
| Metric suy từ logs/traces khi được hỗ trợ | Tập nguồn có đầy đủ không, có lọc/lấy mẫu và định nghĩa chọn/tổng hợp gì |

Một metric được suy từ log lỗi không tự đại diện tổng số request lỗi nếu log có thể nhiều dòng mỗi request hoặc bị lọc. Tập trace ưu tiên giữ lỗi/chậm cũng không nên được dùng như mẫu đại diện nếu không hiểu cơ chế nguồn.

### 9.1. Ranh giới với giao dịch bền vững

Nếu phát metric trước khi một giao dịch được commit, giao dịch rollback có thể để lại một lần đếm không tương ứng kết quả thật. Nếu phát sau commit, tiến trình có thể dừng trước khi gửi.

Đây là vấn đề của ranh giới giữa kết quả nghiệp vụ và telemetry. Cần chọn mức chính xác phù hợp và cơ chế đối chiếu. Nếu cần thiết kế phát sự kiện bền vững hoặc xử lý idempotency, giải quyết trong kiến trúc nguồn tương ứng; pipeline metrics không tự tạo bảo đảm đúng một lần cho mọi giao dịch.

### 9.2. Timestamp cần theo cùng hợp đồng

Một nguồn có thể đo theo thời điểm sự kiện, một nguồn gửi theo thời điểm được collector đọc. Nếu dữ liệu đến muộn, truy vấn có thể không trùng kỳ vọng.

Xác định timestamp và giới hạn của đường tiếp nhận. Đồng hồ, đơn vị timestamp và cửa sổ truy vấn là một phần của kiểm chứng metric.

## 10. Thiết kế truy vấn trước để kiểm tra hợp đồng

Giả sử `commerce.payment.attempts` được phát theo loại đếm phù hợp với outcome đã định nghĩa. Có thể cần xem tổng attempt trong phạm vi:

```text
sum:commerce.payment.attempts{env:prod,service:checkout-api}.as_count()
```

Nếu metric đi qua cơ chế count/rate tương ứng, phép biểu diễn count giúp xem số lượng theo khoảng. Cần dùng đúng loại dữ liệu thực tế, không áp dụng máy móc cho một gauge.

Tử số lỗi kỹ thuật lọc thêm:

```text
sum:commerce.payment.attempts{env:prod,service:checkout-api,outcome:technical_error}.as_count()
```

Sau đó tỷ lệ được tính từ hai đại lượng phù hợp theo cửa sổ và cơ chế công thức được dùng. Truy vấn trước giúp phát hiện thiếu tag, outcome mâu thuẫn hoặc metric chưa có mẫu số cần thiết.

Với queue gauge:

```text
avg:shop.queue.depth{env:prod,service:checkout-worker} by {queue}
```

`avg` chỉ là lựa chọn minh họa. Nếu nhiều nguồn đo cùng queue hoặc các queue độc lập, phải chọn phép tổng hợp theo nguồn thực tế để tránh đếm lặp hoặc làm mất quy mô.

## 11. Kiểm chứng bằng tình huống nhỏ

Một bài kiểm tra tốt có đầu vào hữu hạn và kỳ vọng rõ, như ba checkout A/B/C ở trên.

| Tình huống | Kỳ vọng về nghĩa dữ liệu |
| --- | --- |
| Một attempt thành công | Đếm một kết quả attempt success |
| Lỗi kỹ thuật rồi retry thành công | Hai attempt, một kết quả checkout thành công |
| Từ chối nghiệp vụ | Outcome declined, không tự nhập vào lỗi kỹ thuật |
| Queue có 0 job | Gauge 0 nếu nguồn đo hợp lệ |
| Không đọc được queue | Không tạo gauge 0 giả |
| Request đang kẹt | Chưa có latency hoàn tất; tín hiệu trạng thái cần phản ánh nếu đã thiết kế |
| Tiến trình khởi động lại | Đọc đúng reset/vòng đời theo loại metric và nguồn |

Các kỳ vọng trên nói về hợp đồng logic. Khi kiểm tra đầu cuối, còn cần xác nhận buffer, truyền tải, lấy mẫu và dữ liệu thực sự được giữ có ảnh hưởng không.

### Cách ghi kết quả

1. Ghi thời gian, service/env/version và thay đổi thử.
2. Xác nhận logic nguồn phát đúng sự kiện hoặc trạng thái.
3. Kiểm tra Agent/collector hoặc phản hồi API phù hợp.
4. Tìm dữ liệu mới trong Datadog.
5. Đối chiếu tên, tag, đơn vị, kiểu và phép tổng hợp.
6. Ghi chỗ không khớp theo ranh giới cuối cùng đã có bằng chứng.

Không tăng số lượt thử vô hạn để “hy vọng thấy dữ liệu”. Một lượt nhỏ có dấu nhận diện và hợp đồng rõ giúp chẩn đoán tốt hơn.

## 12. Chuyển metric thành đối tượng vận hành

### Dashboard

Đặt tên widget theo đại lượng và đơn vị. Hiển thị tỷ lệ cùng lưu lượng phù hợp; latency cùng số mẫu hoặc traffic; queue depth cùng tuổi công việc khi đó là câu hỏi cần giải đáp.

### Monitor

Xác định mức ảnh hưởng cần hành động, cửa sổ, ngưỡng, phạm vi nhóm và cách xử lý thiếu dữ liệu. Không lấy ngưỡng từ các giá trị tổng hợp trong lab làm ngưỡng production.

### Thông báo và trách nhiệm

Thông báo cần cho biết service, môi trường, điều kiện và nơi bắt đầu điều tra. Tag team hỗ trợ metadata nhưng không tự bảo đảm định tuyến; cần cấu hình cùng phép thử nơi nhận.

### Báo cáo

Nếu metric được dùng cho báo cáo, ghi rõ giới hạn độ chính xác, định nghĩa kỳ và cohort. Không làm một biểu đồ vận hành trở thành nguồn số liệu giao dịch chỉ bằng cách đổi tên báo cáo.

## 13. Vòng đời và chi phí của custom metric

Sau triển khai, xem metric có được dùng và còn trả lời đúng câu hỏi không. Kiểm tra số chuỗi, tags, khối lượng và những thay đổi bất thường.

Một tên metric có thể có nhiều ngữ cảnh; histogram có thể phát nhiều thống kê; distribution có các cấu hình tổng hợp/percentile và cách sử dụng riêng. Cách ghi nhận chi phí cần được kiểm tra trong tài khoản thực tế.

Khi đổi ý nghĩa, đơn vị hoặc kiểu không tương thích, cân nhắc tên mới và kế hoạch chuyển đối tượng phụ thuộc. Không để cùng một tên mang hai nghĩa mà người đọc lịch sử không nhận biết được.

Khi metric không còn nguồn hoặc người dùng, xem lại collector, monitor và tài liệu. Một nguồn lỗi lặp hoặc một metric không ai hiểu là dấu hiệu cần dọn vòng đời, không phải dữ liệu cần giữ mãi.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Bắt đầu bằng tên metric trước câu hỏi | Có dữ liệu nhưng chưa biết dùng làm gì | Viết quyết định và phạm vi cần hỗ trợ |
| Trộn attempt với kết quả nghiệp vụ | Tỷ lệ và số lượng sai nghĩa | Tách đơn vị quan sát và mốc đo |
| Xem mọi decline là lỗi hệ thống | Cảnh báo không phản ánh đúng vấn đề | Phân loại outcome theo nghiệp vụ và kỹ thuật |
| Chỉ đo công việc hoàn tất | Không thấy công việc đang kẹt | Bổ sung trạng thái/tuổi công việc khi cần |
| Dùng completed/started cùng phút làm conversion cohort | Tỷ lệ lệch do độ trễ và backlog | Chọn phương pháp phù hợp câu hỏi cohort |
| Thiếu nguồn bị điền 0 | Tạo tín hiệu khỏe giả | Phân biệt giá trị đo với lỗi thu thập |
| Precompute tỷ lệ từng máy rồi lấy trung bình | Bỏ qua lưu lượng khác nhau | Giữ tử số/mẫu số và gộp phù hợp |
| Gắn ID từng request vào tags | Cardinality và dữ liệu chi tiết tăng mạnh | Giữ các chiều ổn định, dùng logs/traces cho chi tiết |
| Không có chủ sở hữu | Định nghĩa và đối tượng phụ thuộc dần lệch | Có hợp đồng và quy trình thay đổi |

## 15. Bài thực hành thiết kế từ một câu hỏi

Chọn một câu hỏi thật hoặc một tình huống tổng hợp được phép dùng:

1. Viết đối tượng, hiện tượng, phạm vi và quyết định.
2. Xác định đơn vị quan sát cùng mốc bắt đầu/kết thúc.
3. Chọn bộ metric nhỏ đủ trả lời câu hỏi.
4. Viết hợp đồng tên, ý nghĩa, kiểu, đơn vị và nguồn.
5. Xác định tag cần thiết cùng tập giá trị.
6. Kiểm tra tử số/mẫu số hoặc phép tổng hợp nếu có.
7. Nêu cách xử lý retry, dữ liệu thiếu và công việc chưa kết thúc.
8. Chọn đường phát cùng giới hạn độ tin cậy.
9. Thiết kế một lượt thử hữu hạn với kỳ vọng đếm/giá trị cụ thể.
10. Phác thảo dashboard hoặc monitor và chủ sở hữu.
11. Đánh giá cardinality và cách theo dõi sử dụng sau triển khai.
12. Ghi một câu hỏi mà bộ metric chưa thể trả lời, cùng tín hiệu bổ sung cần có.

Thiết kế đạt yêu cầu khi người khác có thể đọc hợp đồng và tạo ra cùng một ý nghĩa dữ liệu. Khi câu hỏi, điểm đo, ngữ cảnh và cách tổng hợp thống nhất, custom metrics trong Datadog trở thành công cụ hỗ trợ quyết định thay vì chỉ là các con số do ứng dụng phát ra.