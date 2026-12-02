# Giới hạn tài nguyên, tấn công từ chối dịch vụ và cách cô lập ảnh hưởng

Một dịch vụ có thể xử lý hàng nghìn yêu cầu mỗi giây khi tải bình thường nhưng vẫn ngừng phục vụ chỉ vì một tài nguyên quan trọng bị dùng hết. Một số lượng nhỏ yêu cầu tốn CPU, một hàng đợi không có giới hạn, quá nhiều kết nối nhàn rỗi hoặc một tiến trình tạo quá nhiều tệp đều có thể làm dịch vụ suy giảm. Kẻ tấn công có thể khai thác những điểm yếu này để khiến người dùng hợp lệ không truy cập được hệ thống. Đây là nhóm vấn đề thường được gọi là tấn công từ chối dịch vụ (*Denial of Service - DoS*).

Bài học này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nơi người học kết nối cơ chế hệ điều hành, mạng, tiến trình, bộ nhớ và hệ phân tán để giải thích vấn đề hiệu năng, đồng bộ và độ tin cậy. Ta sẽ tìm hiểu các loại tài nguyên cần bảo vệ, cách đặt giới hạn và kiểm soát tải, cùng những kỹ thuật cô lập để một thành phần gặp sự cố không kéo sập toàn bộ hệ thống.

Sau bài học, người học có thể:

- Nhận diện các tài nguyên có thể bị cạn kiệt và giải thích cách sự cạn kiệt làm giảm tính sẵn sàng.
- Phân biệt DoS, DDoS, quá tải do nhu cầu hợp lệ và lỗi dây chuyền giữa các dịch vụ.
- Lựa chọn giới hạn phù hợp cho tốc độ yêu cầu, số tác vụ đồng thời, hàng đợi, thời gian xử lý và dung lượng dữ liệu.
- Giải thích vai trò của quota, rate limiting, backpressure, load shedding và circuit breaker.
- Mô tả cách dùng tiến trình, container, cgroup, worker pool và bulkhead để giới hạn phạm vi ảnh hưởng.
- Xây dựng quy trình quan sát, kiểm thử và điều chỉnh giới hạn theo tải công việc thực tế.

## 1. Tài nguyên là hữu hạn

Mọi chương trình đều chạy trong một môi trường có tài nguyên hữu hạn. Dù máy chủ có nhiều CPU, RAM và băng thông, mỗi tài nguyên vẫn có giới hạn vật lý, giới hạn cấu hình hoặc giới hạn mà hệ điều hành và nền tảng áp đặt.

Những tài nguyên thường cần được kiểm soát gồm:

| Tài nguyên | Cách có thể bị tiêu thụ quá mức | Hệ quả thường gặp |
|---|---|---|
| CPU | Yêu cầu tính toán đắt, vòng lặp, xử lý dữ liệu lớn hoặc quá nhiều tác vụ đồng thời. | Độ trễ tăng, hàng đợi CPU dài, tiến trình khác thiếu thời gian chạy. |
| Bộ nhớ | Yêu cầu lớn, nhiều đối tượng được giữ lại, bộ đệm không giới hạn hoặc rò rỉ bộ nhớ. | Áp lực bộ nhớ, paging, OOM killer hoặc tiến trình bị kết thúc. |
| Kết nối và socket | Mở quá nhiều kết nối, giữ kết nối nhàn rỗi hoặc không đóng tài nguyên đúng lúc. | Hết file descriptor, cạn bảng trạng thái hoặc connection pool. |
| Tiến trình và luồng | Tạo quá nhiều process/thread hoặc task. | Tốn bộ nhớ stack, scheduler quá tải, chạm giới hạn PID/task. |
| Đĩa và I/O | Ghi log quá nhiều, tạo tệp lớn, đọc/ghi ngẫu nhiên hoặc hàng đợi I/O kéo dài. | Hết dung lượng, tăng độ trễ, dịch vụ khác không ghi được dữ liệu. |
| Băng thông và packet processing | Lưu lượng đầu vào lớn hoặc nhiều gói nhỏ. | Nghẽn đường truyền, tăng chi phí xử lý mạng, mất gói. |
| Hàng đợi và bộ đệm | Nhận công việc nhanh hơn khả năng xử lý trong thời gian dài. | Bộ nhớ tăng, thời gian chờ dài và timeout dây chuyền. |
| Tài nguyên phụ thuộc | Cạn kết nối database, worker của dịch vụ ngoài, quota API hoặc khóa phân tán. | Một phụ thuộc chậm có thể giữ tài nguyên của nhiều tầng phía trên. |

Một yêu cầu không nhất thiết tiêu thụ nhiều tài nguyên ở một nơi. Nó có thể giữ socket, chiếm một worker, chờ database, giữ bộ nhớ cho kết quả trung gian và tạo thêm log. Vì vậy, cần xem xét toàn bộ đường đi của yêu cầu thay vì chỉ đo CPU hoặc RAM của một tiến trình.

### Sử dụng, công suất và bão hòa

**Sử dụng tài nguyên** cho biết phần năng lực đang được dùng. **Công suất phục vụ** là lượng công việc hệ thống có thể xử lý trong một đơn vị thời gian với mức chất lượng chấp nhận được. **Bão hòa** xảy ra khi nhu cầu tiến sát hoặc vượt công suất trong một khoảng thời gian, khiến yêu cầu phải chờ, bị từ chối hoặc hết thời hạn.

Ví dụ, một worker xử lý trung bình 20 yêu cầu mỗi giây. Nếu hệ thống chỉ có 10 worker thì công suất lý thuyết xấp xỉ 200 yêu cầu mỗi giây, nhưng công suất thực tế còn phụ thuộc thời gian chờ I/O, phân bố độ dài yêu cầu, tranh chấp khóa và chi phí phụ trợ. Khi tốc độ đến vượt tốc độ xử lý, hàng đợi tăng dần. Nếu hàng đợi không có giới hạn, bộ nhớ có thể tăng cho đến khi tiến trình hoặc máy chủ không còn hoạt động ổn định.

Một hệ thống được thiết kế tốt cần giới hạn cả tốc độ tiếp nhận lẫn lượng công việc đang chờ xử lý.

## 2. Tấn công từ chối dịch vụ (DoS và DDoS)

**DoS** là hành vi làm suy giảm hoặc ngăn người dùng hợp lệ truy cập dịch vụ bằng cách làm cạn tài nguyên, khai thác điểm yếu của giao thức hoặc khiến hệ thống phải xử lý công việc bất thường. DoS có thể đến từ một nguồn hoặc một số ít nguồn.

**DDoS** (*Distributed Denial of Service*) là DoS được phát động từ nhiều thiết bị hoặc nguồn phân tán. Lưu lượng có thể đến từ nhiều địa chỉ và khu vực khác nhau, khiến việc chặn theo một địa chỉ IP đơn lẻ không đủ hiệu quả. Nguồn lưu lượng cũng có thể bị giả mạo trong một số dạng tấn công mạng.

Không phải mọi lần dịch vụ quá tải đều là tấn công. Một đợt tăng trưởng người dùng, chiến dịch quảng bá, lỗi retry của client hoặc một tác vụ nội bộ bất thường cũng có thể tạo ra tình trạng tương tự. Cách phòng vệ nên dựa trên giới hạn và khả năng phục hồi, đồng thời dùng tín hiệu quan sát để phân biệt nhu cầu hợp lệ với hành vi đáng ngờ.

### Các nhóm DoS thường gặp

| Nhóm | Tài nguyên hoặc cơ chế bị gây áp lực | Hướng phòng vệ tiêu biểu |
|---|---|---|
| Volumetric | Băng thông và năng lực xử lý gói ở đường biên. | Lọc và hấp thụ lưu lượng tại nhà cung cấp, CDN hoặc dịch vụ chống DDoS; giới hạn ở lớp mạng. |
| Protocol/state exhaustion | Bảng trạng thái kết nối, backlog, socket hoặc trạng thái giao thức. | Cấu hình backlog hợp lý, timeout, giới hạn kết nối, cơ chế bảo vệ TCP và lọc ở biên. |
| Application-layer exhaustion | CPU, bộ nhớ, worker hoặc dependency do yêu cầu ứng dụng tốn kém. | Xác thực sớm, giới hạn kích thước, quota, rate limit, concurrency cap và timeout. |
| Slow request / slow client | Worker, socket và bộ đệm bị giữ lâu bởi trao đổi chậm. | Timeout đọc/ghi, giới hạn thời gian hoàn tất request, giới hạn header/body và số kết nối. |
| Algorithmic complexity | CPU hoặc bộ nhớ tăng mạnh với một đầu vào có cấu trúc bất lợi. | Kiểm soát độ phức tạp, giới hạn kích thước/độ sâu, thuật toán có cận rõ và kiểm thử đầu vào biên. |
| Retry amplification | Tải tăng do nhiều client hoặc dịch vụ thử lại cùng lúc. | Deadline, backoff, jitter, retry budget và circuit breaker. |

Ví dụ ở tầng ứng dụng là một endpoint tạo báo cáo. Một yêu cầu hợp lệ có thể kích hoạt truy vấn nhiều bảng, sắp xếp lượng dữ liệu lớn và tạo tệp tạm. Nếu endpoint không giới hạn khoảng thời gian truy vấn, kích thước kết quả và số tác vụ đồng thời, một số ít yêu cầu cũng có thể chiếm hết worker và I/O. Đây là lý do giới hạn tài nguyên cần gắn với chi phí thực tế của từng loại công việc.

### Từ quá tải cục bộ đến lỗi dây chuyền

Một dịch vụ thường phụ thuộc vào nhiều thành phần. Nếu database chậm, các worker ở dịch vụ API có thể giữ kết nối và bộ nhớ lâu hơn. Hàng đợi request tăng, client hết thời hạn rồi thử lại. Lưu lượng retry làm database chịu tải cao hơn, kéo dài thời gian chờ và khiến nhiều dịch vụ khác cũng bị ảnh hưởng.

```text
Database chậm
     |
     v
API giữ worker và connection lâu hơn
     |
     v
Hàng đợi request tăng / timeout
     |
     v
Client và service retry đồng loạt
     |
     v
Tải database tăng thêm
     |
     +--------> Sự cố lan sang nhiều dịch vụ
```

Đây là lỗi dây chuyền (*cascading failure*). Giới hạn tài nguyên và cô lập ảnh hưởng giúp ngăn một sự cố nhỏ biến thành sự cố toàn hệ thống.

## 3. Giới hạn tài nguyên ở nhiều tầng

Không có một bộ giới hạn duy nhất phù hợp cho mọi tình huống. Hệ thống thường cần nhiều lớp kiểm soát, từ mạng đến ứng dụng và hệ điều hành.

### Giới hạn đầu vào

Đặt giới hạn ngay tại ranh giới tiếp nhận giúp loại bỏ công việc không thể xử lý trước khi nó tiêu thụ nhiều tài nguyên:

- Giới hạn kích thước request, header, body, tệp tải lên và số phần tử trong danh sách.
- Giới hạn độ sâu JSON/XML, kích thước giải nén, số trang truy vấn hoặc phạm vi ngày.
- Xác thực và kiểm tra quyền trước khi thực hiện thao tác tốn kém.
- Từ chối kiểu nội dung, định dạng hoặc tham số không được hỗ trợ.
- Đặt giới hạn số yêu cầu trên mỗi kết nối và thời gian đọc dữ liệu từ client.

Giới hạn phải được kiểm tra trước khi cấp phát bộ nhớ lớn hoặc thực hiện truy vấn đắt. Ví dụ, kiểm tra kích thước tệp sau khi đã đọc toàn bộ tệp vào RAM là quá muộn.

### Rate limit, quota và concurrency limit

Ba cơ chế này giải quyết những khía cạnh khác nhau:

| Cơ chế | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Rate limit | Tốc độ yêu cầu trong một khoảng thời gian. | Tối đa 60 lần gọi API mỗi phút cho một API key. |
| Quota | Tổng lượng tài nguyên được phép dùng trong một kỳ. | Một tenant được xử lý tối đa 10.000 tác vụ hoặc 50 GB dữ liệu mỗi ngày. |
| Concurrency limit | Số công việc đang chạy đồng thời. | Mỗi tenant chỉ có tối đa 5 tác vụ tạo báo cáo đang hoạt động. |

Một client có thể tuân thủ rate limit nhưng vẫn giữ nhiều yêu cầu dài cùng lúc. Ngược lại, concurrency limit có thể giữ số tác vụ đang chạy ở mức thấp nhưng vẫn cho phép một client gửi quá nhiều yêu cầu nhỏ liên tiếp. Vì vậy, hệ thống thường kết hợp cả ba.

### Token bucket

Token bucket là thuật toán rate limiting phổ biến. Một bucket có dung lượng tối đa `B` token và được nạp thêm theo tốc độ `r` token mỗi giây. Mỗi yêu cầu tiêu thụ một số token tương ứng với chi phí của nó. Nếu bucket không đủ token, yêu cầu bị trì hoãn hoặc từ chối theo chính sách.

Lượng token tại thời điểm mới được tính khái quát như sau:

\[
tokens_{new} = \min(B,\ tokens_{old} + r \times \Delta t)
\]

Trong đó `Δt` là thời gian trôi qua kể từ lần cập nhật trước. Nếu `tokens_new` đủ chi phí yêu cầu, hệ thống trừ token và tiếp nhận yêu cầu. Nếu không đủ, hệ thống trả phản hồi giới hạn tốc độ, thường kèm thời gian chờ gợi ý nếu giao thức hỗ trợ.

Ví dụ, bucket có dung lượng 20 token và nạp 2 token mỗi giây cho phép một đợt ngắn tối đa 20 yêu cầu nếu bucket đang đầy, sau đó duy trì trung bình khoảng 2 yêu cầu mỗi giây. Khả năng burst giúp hấp thụ dao động ngắn nhưng không cho phép tải cao kéo dài.

Token bucket có thể dùng ở nhiều phạm vi:

- Theo địa chỉ IP hoặc dải mạng ở lớp biên.
- Theo tài khoản, API key hoặc tenant ở tầng ứng dụng.
- Theo endpoint hoặc nhóm thao tác có chi phí khác nhau.
- Toàn hệ thống để bảo vệ một dependency dùng chung.

Giới hạn theo IP có thể ảnh hưởng người dùng hợp lệ cùng đi qua NAT hoặc proxy. Giới hạn theo tài khoản cần tính đến việc xác thực cũng tiêu tốn tài nguyên. Thực tế thường cần phối hợp nhiều khóa giới hạn và có cơ chế xử lý lưu lượng chưa xác thực.

### Cửa sổ cố định và cửa sổ trượt

Một cách đơn giản là đếm yêu cầu trong mỗi cửa sổ thời gian cố định, ví dụ 100 yêu cầu mỗi phút. Cách này dễ triển khai nhưng có thể tạo burst ở ranh giới giữa hai cửa sổ: client gửi gần đủ hạn mức cuối phút rồi tiếp tục gửi ngay khi phút mới bắt đầu.

Cửa sổ trượt tính số yêu cầu trong khoảng thời gian gần nhất, làm giới hạn mượt hơn nhưng cần lưu hoặc tổng hợp thêm trạng thái. Token bucket cho phép kiểm soát tốc độ trung bình và burst bằng hai tham số rõ ràng. Lựa chọn phụ thuộc yêu cầu công bằng, độ chính xác, chi phí lưu trạng thái và khả năng phối hợp giữa nhiều instance.

## 4. Giới hạn thời gian, đồng thời và hàng đợi

Giới hạn số yêu cầu mỗi giây chưa đủ bảo vệ một dịch vụ có các thao tác mất nhiều thời gian. Một yêu cầu có thể giữ worker và connection trong nhiều phút, làm cạn tài nguyên dù tốc độ đầu vào không cao.

### Timeout và deadline

**Timeout** giới hạn thời gian chờ cho một thao tác cụ thể, chẳng hạn đọc dữ liệu từ socket hoặc chờ truy vấn database. **Deadline** xác định thời điểm muộn nhất mà toàn bộ yêu cầu còn có giá trị. Deadline nên được truyền qua các tầng phụ thuộc để mỗi tầng không tiếp tục làm việc sau khi client đã hết thời gian chờ.

Ví dụ, một API có deadline 2 giây có thể dành tối đa 300 ms cho xác thực, 1 giây cho truy vấn và phần thời gian còn lại cho xử lý/đóng gói phản hồi. Các ngân sách cụ thể cần được đo; không nên để mỗi dependency tự đặt timeout dài hơn deadline của request cha.

Timeout quá dài giữ tài nguyên trong lúc chờ. Timeout quá ngắn có thể loại bỏ công việc hợp lệ khi mạng hoặc dependency có dao động. Cần dùng số liệu về độ trễ, percentile cao và thời gian phục hồi để lựa chọn.

### Giới hạn đồng thời

Semaphore hoặc bộ đếm đồng thời có thể giới hạn số công việc đang chạy. Khi đạt giới hạn, hệ thống có thể từ chối yêu cầu mới, chờ trong một khoảng ngắn hoặc đưa yêu cầu vào hàng đợi có giới hạn.

Ví dụ, một dịch vụ tạo báo cáo chỉ cho phép tối đa 8 tác vụ chạy đồng thời. Giới hạn này giúp ngăn nhiều báo cáo lớn cùng chiếm CPU, RAM và kết nối database. Một giới hạn riêng theo tenant còn giúp một khách hàng không chiếm hết 8 slot của toàn hệ thống.

### Hàng đợi phải có giới hạn

Hàng đợi không giới hạn chỉ trì hoãn thời điểm quá tải xuất hiện. Nếu tốc độ đến `λ` lớn hơn tốc độ xử lý `μ` trong một khoảng thời gian, số công việc chờ sẽ tăng. Khi mỗi công việc giữ `s` byte trạng thái trung bình, hàng đợi `Q` có thể tiêu thụ xấp xỉ `Q × s` byte, chưa kể tài nguyên phụ trợ.

Một hàng đợi có giới hạn cho phép hệ thống áp dụng backpressure:

```text
Client
  |
  v
Kiểm tra quota / rate limit
  |
  v
Admission control
  |
  +---- Đủ năng lực ----> Hàng đợi hữu hạn ----> Worker pool
  |
  +---- Đã đầy ---------> Từ chối / phản hồi retry sau
```

**Backpressure** là cách truyền tín hiệu rằng thành phần phía sau không thể tiếp nhận thêm công việc ở tốc độ hiện tại. Tín hiệu có thể khiến thành phần phía trước giảm tốc, tạm dừng đọc, giảm số yêu cầu đang gửi hoặc trả lỗi có thể thử lại.

Khi hàng đợi đầy, hệ thống nên có chính sách rõ ràng: từ chối nhanh, loại bỏ công việc ít ưu tiên hoặc chờ trong một thời gian giới hạn. Không nên tiếp tục nhận dữ liệu vào bộ đệm khác không có giới hạn vì như vậy chỉ chuyển điểm cạn tài nguyên sang nơi khác.

### Load shedding và ưu tiên

**Load shedding** là chủ động từ chối hoặc bỏ bớt công việc khi hệ thống quá tải để bảo vệ những công việc quan trọng hơn. Ví dụ, dịch vụ có thể từ chối yêu cầu tạo báo cáo lớn hoặc truy vấn thống kê trong lúc vẫn phục vụ đăng nhập và giao dịch cốt lõi.

Chính sách ưu tiên cần tránh bỏ đói vĩnh viễn nhóm công việc ưu tiên thấp. Có thể dành một phần công suất cho công việc nền, đặt hạn mức riêng theo lớp dịch vụ hoặc sử dụng hàng đợi ưu tiên có kiểm soát.

## 5. Cô lập ảnh hưởng bằng bulkhead

**Bulkhead** là kỹ thuật chia hệ thống thành các vùng tài nguyên tương đối độc lập để sự cố hoặc quá tải ở một vùng không lan sang vùng khác. Tên gọi bắt nguồn từ vách ngăn trong tàu: một khoang bị ngập không nhất thiết làm toàn bộ tàu chìm.

Trong phần mềm, có thể tạo bulkhead bằng cách tách:

- Worker pool cho các loại công việc có đặc tính khác nhau.
- Connection pool riêng cho từng dependency hoặc nhóm tenant.
- Hàng đợi riêng cho tác vụ tương tác và tác vụ nền.
- Giới hạn CPU, RAM, số process và file descriptor theo tiến trình hoặc container.
- Tài nguyên riêng cho tenant quan trọng hoặc workload có mức ưu tiên cao.

Ví dụ, một dịch vụ có hai nhóm công việc: truy vấn hồ sơ cần phản hồi nhanh và tạo báo cáo có thể chạy lâu. Nếu cả hai dùng chung một worker pool, nhiều báo cáo lớn có thể chiếm hết worker và làm truy vấn hồ sơ bị chờ. Tách thành hai pool với concurrency limit riêng giúp giới hạn ảnh hưởng của nhóm báo cáo.

```text
                    API Gateway
                         |
                  Admission control
                    /          \
                   /            \
          Hàng đợi tương tác    Hàng đợi báo cáo
                  |                  |
          Worker pool A        Worker pool B
                  |                  |
          Pool DB nhỏ           Pool DB giới hạn
                  |                  |
          Dịch vụ hồ sơ         Dịch vụ báo cáo
```

Bulkhead có chi phí: một pool có thể còn slot trống trong khi pool khác đã đầy. Vì vậy, cần cân nhắc giữa cô lập và khả năng chia sẻ công suất. Có thể dành một phần tài nguyên riêng cho từng nhóm và một phần dùng chung có giới hạn để hấp thụ dao động.

### Circuit breaker

**Circuit breaker** bảo vệ một dịch vụ khỏi việc liên tục gọi một dependency đang lỗi hoặc quá chậm. Nó thường có ba trạng thái:

- **Closed:** cho phép yêu cầu đi qua và theo dõi lỗi/timeout.
- **Open:** tạm thời chặn yêu cầu tới dependency khi vượt ngưỡng lỗi, trả lỗi nhanh hoặc dùng phương án dự phòng.
- **Half-open:** sau một thời gian, cho phép một số ít yêu cầu thử để xác định dependency đã phục hồi chưa.

Circuit breaker giúp tránh giữ worker và connection cho những lời gọi chắc chắn thất bại. Nó không giới hạn trực tiếp mọi tài nguyên và cũng không thay thế timeout; nó là một phần trong chiến lược chống lỗi dây chuyền.

## 6. Giới hạn ở cấp hệ điều hành và container

Hệ điều hành cung cấp cơ chế để giới hạn lượng tài nguyên mà một tiến trình hoặc nhóm tiến trình có thể sử dụng. Các giới hạn này giúp bảo vệ máy chủ khi một ứng dụng tiêu thụ quá nhiều tài nguyên.

### Giới hạn theo tiến trình

Trên Unix-like, `setrlimit` và các giới hạn shell như `ulimit` có thể kiểm soát một số tài nguyên của tiến trình. Những giới hạn thường gặp gồm:

| Giới hạn | Mục đích |
|---|---|
| `RLIMIT_NOFILE` | Giới hạn số file descriptor mà tiến trình có thể mở. |
| `RLIMIT_NPROC` | Giới hạn số process hoặc task theo cách triển khai và phạm vi người dùng của hệ thống. |
| `RLIMIT_CPU` | Giới hạn thời gian CPU tiêu thụ bởi tiến trình. |
| `RLIMIT_FSIZE` | Giới hạn kích thước tệp mà tiến trình có thể tạo hoặc mở rộng. |
| `RLIMIT_AS` | Giới hạn không gian địa chỉ ảo của tiến trình trên nền tảng hỗ trợ. |

Ví dụ, `ulimit -n` hiển thị hoặc đặt giới hạn file descriptor trong một shell theo cú pháp của shell đó. Giới hạn tiến trình có thể được kế thừa bởi tiến trình con. Cấu hình cụ thể cần được kiểm tra trên hệ điều hành triển khai.

### Cgroup và container

Trên Linux, cgroup cho phép nhóm tiến trình và áp dụng giới hạn hoặc theo dõi tài nguyên. Với cgroup v2, các bộ điều khiển thường dùng gồm:

- `cpu.max` để đặt quota CPU theo chu kỳ.
- `memory.max` để đặt giới hạn bộ nhớ cho cgroup.
- `pids.max` để giới hạn số task trong nhóm.
- `io.max` để giới hạn một số hoạt động I/O theo thiết bị.

Container runtime thường dùng cgroup cùng namespace và các cơ chế kernel khác để tạo môi trường thực thi có giới hạn. Ví dụ, một container có thể được cấu hình giới hạn CPU và RAM để một dịch vụ không chiếm hết tài nguyên của máy chủ.

Ví dụ cấu hình systemd minh họa:

```ini
[Service]
CPUQuota=200%
MemoryMax=1G
TasksMax=256
LimitNOFILE=4096
```

Đây là giá trị minh họa, không phải cấu hình khuyến nghị chung. `CPUQuota=200%` tương đương giới hạn khoảng hai CPU logic theo cách tính của systemd; `MemoryMax` đặt giới hạn bộ nhớ cho service cgroup; `TasksMax` giới hạn số task; `LimitNOFILE` đặt giới hạn file descriptor cho tiến trình theo cơ chế giới hạn tài nguyên. Khi chạm `MemoryMax`, kernel có thể kích hoạt xử lý OOM trong cgroup và kết thúc tiến trình. Vì vậy, ứng dụng cần có headroom, giám sát và khả năng phục hồi thay vì dựa vào giới hạn cứng như một cơ chế điều tiết duy nhất.

Container giúp giới hạn và đóng gói tài nguyên, nhưng không tự động tạo một ranh giới bảo mật hoàn chỉnh. Các container trên cùng kernel vẫn chia sẻ kernel; cần cấu hình quyền, capability, namespace, seccomp, filesystem và mạng phù hợp. Máy ảo thường cung cấp mức tách biệt kernel mạnh hơn, nhưng vẫn cần giới hạn tài nguyên ở hypervisor và lớp điều phối.

## 7. Công bằng giữa người dùng và tenant

Trong dịch vụ nhiều khách hàng (*multi-tenant*), giới hạn toàn hệ thống có thể bảo vệ máy chủ nhưng không bảo đảm phân phối tài nguyên công bằng. Một tenant có lượng công việc lớn có thể sử dụng hết hạn mức chung trước khi tenant khác được phục vụ.

Các cách phân bổ thường dùng:

- **Per-user/per-key limit:** giới hạn theo tài khoản hoặc API key để một danh tính không chiếm hết năng lực.
- **Per-tenant quota:** dành ngân sách tài nguyên riêng cho từng khách hàng hoặc tổ chức.
- **Global limit:** đặt giới hạn tổng để bảo vệ dịch vụ và dependency dùng chung.
- **Priority class:** phân biệt công việc quan trọng, tương tác, nền hoặc có thể trì hoãn.
- **Reserved capacity:** dành một phần công suất cho tác vụ quan trọng hoặc hoạt động phục hồi.

Ví dụ, một hệ thống có tổng giới hạn 500 tác vụ đồng thời có thể đặt trần 50 tác vụ cho mỗi tenant, đồng thời giữ một phần slot cho tác vụ vận hành. Các con số cần dựa trên số tenant, phân bố tải và mục tiêu dịch vụ.

Giới hạn theo IP có thể gây ảnh hưởng ngoài ý muốn khi nhiều người dùng chia sẻ NAT, mạng công ty hoặc proxy. Giới hạn theo tài khoản chính xác hơn nhưng việc xác thực cũng có chi phí; endpoint đăng nhập cần có bảo vệ riêng trước các yêu cầu chưa xác thực. Bộ đếm quota phân tán cần xử lý tính nhất quán, độ trễ cập nhật và khả năng hoạt động khi kho lưu trạng thái gặp lỗi.

## 8. Quan sát và phát hiện cạn kiệt tài nguyên

Để đặt giới hạn phù hợp, cần quan sát cả mức sử dụng lẫn dấu hiệu bão hòa. Chỉ nhìn CPU trung bình có thể bỏ sót một pool đã đầy hoặc một dependency đang chậm.

Các chỉ số hữu ích gồm:

| Chỉ số | Điều cần tìm |
|---|---|
| CPU usage và CPU throttling | Tiến trình có chạm quota hoặc bị tranh chấp CPU không? |
| Memory usage, RSS và OOM events | Bộ nhớ tăng do tải, cache, rò rỉ hay bị giới hạn cgroup? |
| File descriptor và socket count | Có tiến gần `RLIMIT_NOFILE` hoặc giữ kết nối quá lâu không? |
| Queue depth và queue wait time | Công việc chờ có tăng liên tục hoặc vượt deadline không? |
| Active workers và pool saturation | Worker hoặc connection pool có bị chiếm hết không? |
| Request rate và rejection rate | Tốc độ đầu vào, tỷ lệ từ chối và phân bố theo tenant thay đổi ra sao? |
| Latency percentile | P95/P99 có tăng dù độ trễ trung bình chưa thay đổi nhiều không? |
| Retry rate và circuit breaker state | Hệ thống có đang khuếch đại lỗi qua retry không? |
| Disk usage và I/O latency | Log, tệp tạm hoặc ghi dữ liệu có làm cạn dung lượng và I/O không? |

Nên theo dõi các chỉ số theo dịch vụ, endpoint và tenant ở mức phù hợp. Tránh gắn nhãn metric bằng giá trị có cardinality không giới hạn như request ID hoặc chuỗi tùy ý do client gửi; điều đó có thể làm chính hệ thống giám sát tiêu thụ quá nhiều bộ nhớ.

Log cần giới hạn dung lượng và tốc độ ghi. Khi bị tấn công, ghi một log đầy đủ cho mọi yêu cầu bị từ chối có thể trở thành một đường cạn đĩa hoặc CPU mới. Có thể dùng sampling, tổng hợp bộ đếm và giữ lại một phần sự kiện đại diện.

## 9. Quy trình thiết kế và ứng phó

Khi thiết kế một endpoint hoặc dịch vụ mới, có thể áp dụng trình tự sau:

1. **Liệt kê tài nguyên trên đường đi của yêu cầu.** Bao gồm socket, worker, bộ nhớ, queue, database, disk và dịch vụ phụ thuộc.
2. **Ước lượng chi phí theo loại yêu cầu.** Đo CPU, RAM, thời gian xử lý, số truy vấn và dung lượng dữ liệu ở tải bình thường lẫn tải cao.
3. **Đặt giới hạn đầu vào.** Giới hạn kích thước, độ sâu, số phần tử, thời gian đọc và chi phí truy vấn.
4. **Đặt giới hạn tốc độ và tổng lượng.** Dùng rate limit, quota và concurrency limit theo người dùng, tenant và toàn hệ thống.
5. **Giới hạn chờ.** Đặt deadline, hàng đợi hữu hạn, timeout và chính sách backpressure.
6. **Cô lập các nhóm công việc.** Tách pool, queue, process hoặc container khi cần giới hạn blast radius.
7. **Thiết kế suy giảm có kiểm soát.** Xác định công việc nào có thể bị từ chối, trì hoãn hoặc dùng dữ liệu dự phòng khi quá tải.
8. **Quan sát và kiểm thử.** Đo độ trễ, tỷ lệ từ chối, mức sử dụng, lỗi và khả năng phục hồi khi một dependency chậm hoặc một nhóm tài nguyên chạm ngưỡng.

Khi đang xảy ra sự cố DoS hoặc quá tải nghiêm trọng:

- Bảo vệ lớp điều khiển và quyền truy cập vận hành để đội ngũ vẫn có thể quan sát, cấu hình và phục hồi dịch vụ.
- Áp dụng lọc, rate limit hoặc hấp thụ lưu lượng tại lớp phù hợp; lưu lượng volumetric thường cần nhà cung cấp mạng hoặc dịch vụ chống DDoS hỗ trợ.
- Giảm hoặc từ chối công việc không thiết yếu, đặt concurrency cap và ngừng retry không kiểm soát.
- Cô lập tenant, endpoint hoặc dependency gây quá tải nếu có thể.
- Giữ lại metric và log tổng hợp đủ để phân tích, tránh tạo thêm tải ghi log quá lớn.
- Sau khi ổn định, xác định tài nguyên đầu tiên bị bão hòa và điều chỉnh giới hạn, capacity hoặc kiến trúc dựa trên bằng chứng.

Không nên tự động tăng mọi giới hạn khi thấy yêu cầu bị từ chối. Tăng giới hạn có thể chuyển sự cố từ một pool sang RAM, database hoặc dependency khác. Trước khi nâng giới hạn, cần xác định tài nguyên nào còn dư và hệ thống phía sau có đủ năng lực hay không.

## 10. Ví dụ tổng hợp: bảo vệ dịch vụ tạo báo cáo

Một API cho phép người dùng yêu cầu tạo báo cáo từ dữ liệu giao dịch. Một yêu cầu có thể đọc nhiều bản ghi, dùng CPU để tổng hợp và tạo tệp đầu ra. Nếu không có kiểm soát, một tenant có thể gửi nhiều yêu cầu lớn, chiếm hết worker và connection database.

Một thiết kế phòng vệ có thể gồm:

| Lớp | Kiểm soát |
|---|---|
| Gateway | Xác thực, giới hạn request body và rate limit theo API key. |
| Admission control | Giới hạn số báo cáo đang chạy theo tenant và toàn hệ thống. |
| Queue | Hàng đợi hữu hạn, có deadline và ưu tiên rõ ràng. |
| Worker pool | Pool riêng cho báo cáo, giới hạn CPU/RAM và số worker. |
| Database | Connection pool riêng có giới hạn, timeout truy vấn và giới hạn phạm vi dữ liệu. |
| Storage | Giới hạn dung lượng tệp, thời gian lưu và số tác vụ ghi đồng thời. |
| Observability | Theo dõi queue depth, queue wait, P95/P99, số báo cáo theo tenant và lỗi dependency. |

Khi hàng đợi đầy, API có thể trả phản hồi cho biết dịch vụ tạm thời không nhận thêm tác vụ, kèm thời gian thử lại nếu có thể ước lượng. Client nên dùng backoff và jitter. Các endpoint giao dịch cốt lõi sử dụng pool và ngân sách riêng nên vẫn có cơ hội hoạt động khi nhóm báo cáo bị quá tải.

Điểm quan trọng là giới hạn được đặt theo chi phí và ranh giới tài nguyên thực tế. Chỉ giới hạn số lần gọi API có thể chưa đủ nếu một lần gọi có thể tạo báo cáo nhỏ hoặc rất lớn; cần thêm giới hạn phạm vi dữ liệu, thời gian xử lý, số tác vụ đồng thời và dung lượng đầu ra.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Chỉ cần tăng CPU hoặc RAM là giải quyết được DoS.” | Năng lực lớn hơn có thể trì hoãn quá tải; giới hạn, lọc đầu vào và kiểm soát tải vẫn cần thiết. |
| “Rate limit đồng nghĩa với giới hạn tài nguyên.” | Rate limit kiểm soát tốc độ; một yêu cầu vẫn có thể tốn rất nhiều CPU, RAM hoặc thời gian. |
| “Hàng đợi càng dài càng tốt vì không phải từ chối người dùng.” | Hàng đợi dài làm tăng bộ nhớ và thời gian chờ; công việc có thể hết deadline trước khi được xử lý. |
| “Container tự động ngăn mọi ảnh hưởng giữa các ứng dụng.” | Cần đặt cgroup limit và cấu hình bảo mật phù hợp; các container vẫn chia sẻ kernel và một số tài nguyên của host. |
| “Circuit breaker thay thế timeout.” | Timeout giới hạn thời gian chờ của thao tác; circuit breaker ngăn tiếp tục gọi dependency đang lỗi. |
| “Chặn một IP là đủ để chống DDoS.” | DDoS có nhiều nguồn; cần kiểm soát theo nhiều lớp và có thể cần hỗ trợ ở hạ tầng mạng. |
| “Heartbeat hoặc health check thành công nghĩa là dịch vụ chịu được tải.” | Thành phần có thể còn sống nhưng đã bão hòa hoặc không còn sẵn sàng nhận yêu cầu. |
| “Từ chối yêu cầu luôn là lỗi hệ thống.” | Từ chối có kiểm soát giúp bảo vệ dịch vụ và giữ khả năng phục vụ các yêu cầu quan trọng. |

## 12. Tự kiểm tra

**Câu 1.** Vì sao một hàng đợi không giới hạn có thể làm dịch vụ ngừng hoạt động dù worker vẫn xử lý được yêu cầu?

**Gợi ý:** Nếu tốc độ đến lớn hơn tốc độ xử lý, số công việc chờ tăng. Mỗi công việc giữ bộ nhớ và trạng thái, khiến bộ nhớ cạn và thời gian chờ vượt deadline.

**Câu 2.** Rate limit, quota và concurrency limit khác nhau ở điểm nào?

**Gợi ý:** Rate limit giới hạn tốc độ theo thời gian; quota giới hạn tổng lượng trong một kỳ; concurrency limit giới hạn số công việc đang chạy cùng lúc.

**Câu 3.** Vì sao token bucket cho phép burst ngắn nhưng vẫn giới hạn tốc độ trung bình?

**Gợi ý:** Bucket tích lũy token đến mức tối đa `B` khi ít yêu cầu. Một đợt burst có thể dùng số token đã tích lũy, nhưng token chỉ được nạp lại theo tốc độ `r`.

**Câu 4.** Một dịch vụ báo cáo dùng chung worker pool với API giao dịch. Điều gì có thể xảy ra khi có nhiều báo cáo lớn?

**Gợi ý:** Báo cáo có thể chiếm hết worker và connection, làm API giao dịch phải chờ. Tách pool và giới hạn tài nguyên tạo bulkhead để cô lập ảnh hưởng.

**Câu 5.** Vì sao tăng `MemoryMax` hoặc giới hạn RAM của container không phải lúc nào cũng là cách xử lý phù hợp?

**Gợi ý:** Tăng giới hạn có thể khiến ứng dụng tiếp tục tiêu thụ tài nguyên của host hoặc dependency. Cần tìm nguyên nhân, kiểm soát đầu vào và bảo đảm có headroom ở các tầng khác.

**Câu 6.** Khi database chậm, vì sao retry không có backoff có thể làm sự cố nặng hơn?

**Gợi ý:** Nhiều client tiếp tục gửi lại cùng lúc, tăng tải database và giữ thêm worker/connection ở các dịch vụ phía trên. Backoff, jitter và circuit breaker giúp giảm khuếch đại.

## Kết luận

DoS khai thác việc tài nguyên và năng lực phục vụ của hệ thống có giới hạn. Rate limit, quota, concurrency cap, timeout và hàng đợi hữu hạn kiểm soát lượng công việc được tiếp nhận và thời gian tài nguyên bị giữ. Backpressure và load shedding giúp hệ thống giảm tải có chủ đích; bulkhead, circuit breaker và giới hạn ở cấp hệ điều hành giúp khoanh vùng sự cố. Để bảo vệ tính sẵn sàng, cần kết hợp các lớp kiểm soát với quan sát liên tục, chính sách công bằng giữa người dùng và kiểm thử dưới tải bất thường.
