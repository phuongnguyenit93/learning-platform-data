# Điều tiết tốc độ, backpressure và cân bằng thông lượng với độ trễ

Một pipeline có thể nhận dữ liệu nhanh hơn khả năng ghi đích trong một khoảng ngắn. Nếu tiếp tục đưa mọi sự kiện vào RAM, hàng đợi tăng tới khi hết tài nguyên. Nếu chỉ tăng số worker, sink có thể bị quá tải hơn. Nếu giới hạn đọc, hàng đợi trong worker giảm nhưng phần dữ liệu chưa đọc vẫn phải chờ ở broker hoặc log nguồn.

Điều tiết tốc độ cần làm rõ lượng công việc đến, năng lực hoàn tất, nơi giữ phần tồn đọng và độ trễ người dùng thực sự trải nghiệm. Backpressure giúp pipeline phản ứng với giới hạn tài nguyên; nó không tự tạo thêm năng lực xử lý. Bài này xây dựng cách thiết kế và quan sát những cơ chế đó cho streaming vào warehouse/lakehouse, với Spark, dbt và quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt throughput, latency, backlog, rate limit, concurrency và backpressure.
- Tính mức tăng tồn đọng và thời gian phục hồi trong một mô hình tải đơn giản.
- Thiết kế hàng đợi có giới hạn cùng đường giữ dữ liệu bền vững.
- Giải thích đánh đổi giữa batch size, thông lượng, độ trễ và khả năng phục hồi.
- Chọn tín hiệu điều khiển theo nút thắt thực tế thay vì chỉ theo input rate.
- Xây dựng metric, cảnh báo và tình huống nghiệm thu để không đổi quá tải thành mất hoặc nhân dữ liệu.

Các con số, metric và mã giả trong bài là mô hình học tập. Chúng không phải benchmark, cấu hình mặc định hay bảo đảm API của một engine cụ thể.

## 2. Định nghĩa những đại lượng cần cân bằng

### 2.1. Throughput cần nói rõ ranh giới hoàn tất

Throughput có thể là số sự kiện đọc từ broker, số record giữ raw hoặc số thay đổi đã commit vào sink mỗi giây. Ba số đó không tự bằng nhau.

Trong thiết kế, nên đặt tên theo ranh giới:

```text
Offered rate: nguồn đưa ra bao nhiêu công việc
Admitted rate: pipeline cho vào phạm vi đang kiểm soát bao nhiêu
Durable input rate: bao nhiêu đã được giữ đủ để phục hồi
Processing completion rate: bao nhiêu hoàn tất xử lý theo hợp đồng
Sink commit rate: bao nhiêu đã được đích xác nhận bền vững
Publication rate/progress: đầu ra dùng được đã tiến tới phạm vi nào
```

Một reader đạt 10000 event/giây không chứng minh sink cũng hoàn tất 10000 event/giây. Khi trạng thái chỉ báo RUNNING, throughput đọc cao còn có thể khiến phần pending tăng nhanh hơn.

### 2.2. Latency cũng có nhiều ranh giới

Với một sự kiện, có thể tách:

```text
Thời gian chờ trước khi pipeline nhận
Thời gian chờ trong hàng đợi
Thời gian chờ gom batch
Thời gian xử lý tính toán
Thời gian chờ/ghi và commit sink
Thời gian biến đổi/công bố cho consumer
```

Nếu mục tiêu người dùng tính từ lúc nguồn xác nhận thay đổi, không được bắt đầu đồng hồ chỉ khi worker đã nhận sự kiện. Việc chuyển backlog ra broker sẽ làm số đo trong worker đẹp hơn nhưng chưa làm đầu cuối nhanh hơn.

Event time nghiệp vụ có thể khác thời điểm nguồn xác nhận; cần chọn mốc đo phù hợp và kiểm soát ý nghĩa timestamp, clock skew cùng dữ liệu đến muộn.

### 2.3. Backlog là lượng công việc chưa hoàn tất

Backlog có thể đo bằng event, byte, transaction hoặc đơn vị công việc quy đổi. Một event lớn có thể tốn tài nguyên hơn hàng nghìn event nhỏ, nên số lượng event không phải lúc nào cũng đủ.

Phải nói rõ backlog thuộc đoạn nào và các tập có chồng nhau không. Broker lag theo offset đã commit có thể bao gồm cả record đã được worker đọc vào RAM nhưng chưa commit kết quả. Cộng broker lag đó với số record trong RAM có thể đếm hai lần.

### 2.4. Năng lực phải là năng lực bền vững

Một tốc độ đỉnh trong vài giây có thể dùng cache, burst quota hoặc tài nguyên dự phòng. Năng lực vận hành cần xét tải thật, kích thước record, checkpoint, compaction, tác vụ cạnh tranh và mức lỗi/retry.

Nếu dùng đơn vị event/giây để dự báo, các event phải đủ tương đồng hoặc có mô hình quy đổi chi phí. Không so event nhỏ ở nguồn với transaction lớn ở sink rồi coi hai throughput tương đương.

## 3. Các cơ chế điều khiển có vai trò khác nhau

| Cơ chế | Điều nó kiểm soát | Điều nó chưa tự giải quyết |
|---|---|---|
| Rate limit | Lượng công việc được nhận trong một khoảng thời gian | Năng lực xử lý dài hạn và phần bị hoãn ở upstream |
| Concurrency limit | Số tác vụ/request cùng đang hoạt động | Tốc độ phát sinh mới hoặc batch quá lớn |
| Bounded queue | Số lượng/dung lượng công việc đang chờ trong phạm vi đó | Tổng backlog của cả tuyến |
| Backpressure | Truyền trạng thái chậm/thiếu tài nguyên về phía cấp công việc | Việc nguồn có đủ retention hoặc chịu được ngừng nhận |
| Batching | Gom việc để giảm overhead hoặc tận dụng ghi theo lô | Nút thắt không thể vượt bằng gom batch |
| Load shedding | Bỏ/từ chối phần công việc theo chính sách | Tính đầy đủ của dữ liệu bắt buộc nếu không có đường giữ/retry |

Một pipeline thường cần phối hợp nhiều cơ chế. Chỉ đặt queue cap nhưng không định nghĩa khi queue đầy thì làm gì vẫn là một thiết kế thiếu.

## 4. Mô hình hàng đợi để lập luận

### 4.1. Quan hệ đầu vào, đầu ra và tồn đọng

Gọi B là backlog, lambda là tốc độ công việc mới tới và mu là tốc độ hoàn tất, cùng đơn vị. Trong mô hình đơn giản khi có backlog và tốc độ không đổi:

```text
Thay đổi backlog mỗi giây = lambda - mu
```

Nếu lambda lớn hơn mu trong thời gian đủ dài, backlog tăng. Nếu lambda nhỏ hơn mu sau một đợt tải cao, khoảng chênh mới là năng lực để xử lý phần cũ.

Thời gian thu hẹp backlog B khi lambda < mu:

```text
T_catch_up = B / (mu - lambda)
```

Không lấy B/mu nếu nguồn vẫn tiếp tục phát. Phép chia đó giả định không còn công việc mới cạnh tranh với phần tồn đọng.

### 4.2. Không có buffer hữu hạn nào chịu được quá tải vô hạn

Nếu tải dài hạn lớn hơn năng lực hoàn tất dài hạn, một buffer hữu hạn sẽ đầy trong một khoảng thời gian nào đó. Chuyển từ RAM sang broker tăng vùng đệm nhưng không làm bất đẳng thức tải biến mất.

Cần nâng năng lực ở nút thắt, giảm công việc hợp lệ theo quyết định phạm vi hoặc thay yêu cầu độ trễ/tính đầy đủ theo thẩm quyền sản phẩm. Không tự bỏ update/delete hoặc event lỗi để làm biểu đồ lag giảm.

### 4.3. Little's Law dùng cho trung bình trong điều kiện phù hợp

Trong một hệ thống ổn định với cùng ranh giới đo và các điều kiện trung bình phù hợp:

```text
L = lambda × W
L: số công việc trung bình trong hệ thống
lambda: tốc độ thông qua trung bình
W: thời gian lưu lại trung bình
```

Ví dụ mô hình ổn định có lambda = 1200 event/giây và W = 0,25 giây thì L trung bình là 300 event trong ranh giới đó.

Không thay W bằng p99 rồi kết luận đó là queue cap cần thiết. Cũng không áp quan hệ trung bình ổn định như một bảo đảm cho giai đoạn burst đang làm backlog tăng. Cần đo phân bố đuôi, burst và giới hạn tài nguyên riêng.

### 4.4. Độ trễ hàng đợi tại một thời điểm

Với FIFO, backlog trước một sự kiện là B và sink xử lý đều mu event/giây, có thể ước lượng thời gian chờ riêng cho phần B đó bằng B/mu. Đây là dự báo theo mô hình dịch vụ, khác phép tính thời gian để toàn backlog bắt kịp khi còn đầu vào mới.

Trong thực tế, batch, ưu tiên, transaction lớn, retry hoặc key ordering có thể làm dự báo thay đổi. Vì vậy cần theo dõi cả tuổi công việc cũ nhất và latency đầu cuối thật.

## 5. Tình huống tải tăng có thể tự tính

### 5.1. Dữ kiện và giả định

Có một nguồn sự kiện ghi vào durable log, worker xử lý rồi ghi một sink. Mỗi event logic độc lập có cùng chi phí trong mô hình, đã được nhận diện để không tính retry thành công việc nghiệp vụ mới.

| Đại lượng | Giá trị giả định |
|---|---:|
| Offered rate trước và sau burst | 1000 event/giây |
| Offered rate trong burst | 2000 event/giây |
| Thời gian burst | 600 giây |
| Năng lực parse bền vững | 3000 event/giây |
| Năng lực biến đổi bền vững | 2400 event/giây |
| Năng lực sink commit | 1500 event/giây |
| Queue RAM tối đa trước sink | 100000 event |
| Payload trung bình mỗi event | 2 KiB |
| Backlog ban đầu | 0 |

Burst bắt đầu ở t = 0 và kết thúc ở t = 600 giây. Durable log đủ khả năng giữ phần worker chưa cấp vào queue trong thời gian tính toán. Giả định sink hoạt động đều, không retry, không có thời gian khởi động, không mất dữ liệu và không có tác vụ khác cạnh tranh.

Đơn vị KiB bằng 1024 byte. Tính dung lượng theo payload chưa bao gồm overhead object, state, index, bản sao hay runtime. Không dùng kết quả payload này làm giới hạn RAM triển khai.

### 5.2. Xác định nút thắt

Nút thắt của mô hình là sink 1500 event/giây. Tăng parse từ 3000 lên 6000 không làm toàn tuyến hoàn tất hơn 1500 khi sink chưa đổi.

Trước burst, tải 1000 thấp hơn 1500 nên hệ thống có khả năng duy trì không tồn đọng theo giả định. Trong burst, phần vượt năng lực là:

```text
2000 - 1500 = 500 event/giây
```

### 5.3. Tổng backlog sau burst

Nếu giữ đủ toàn bộ công việc trong tuyến, phần chưa commit sau 600 giây là:

```text
B = 500 × 600 = 300000 event
```

Nguồn đã đưa ra 1200000 event, sink hoàn tất 900000; hiệu là 300000. Đây là phép kiểm tra tổng đầu vào - đầu ra của mô hình.

Lượng payload tương ứng:

```text
300000 × 2 KiB = 614400000 byte ≈ 585,94 MiB
```

Số MiB payload chưa phải dung lượng RAM cần, và tổng backlog không nhất thiết đều nằm trong RAM.

### 5.4. Queue RAM đầy khi nào

Nếu mọi phần vượt sink đều đi vào queue RAM và chưa có cơ chế chặn:

```text
T_fill = 100000 / 500 = 200 giây
```

Queue đạt cap sau 3 phút 20 giây, sớm hơn lúc burst kết thúc. Nếu producer/reader vẫn tiếp tục đẩy vào một queue thực sự có giới hạn, phải có hành vi rõ: chờ, tạm ngừng đọc, trả trạng thái không nhận hoặc chuyển sang nơi giữ bền vững theo thiết kế.

Payload của 100000 event là khoảng 195,31 MiB. Hạn mức bộ nhớ thực phải tính thêm overhead và phần đang xử lý; không đặt memory limit đúng bằng con số payload này.

### 5.5. Sau burst, cần bao lâu để bắt kịp

Khi nguồn về 1000 và sink còn đạt 1500, năng lực thu hẹp là:

```text
1500 - 1000 = 500 event/giây
```

Do đó:

```text
300000 / 500 = 600 giây
```

Cần thêm mười phút để xử lý hết phần tồn đọng, tức t = 1200 giây trong mô hình. Nếu chỉ chia 300000/1500 = 200 giây, đã bỏ qua một nghìn event mới tới mỗi giây sau burst.

Một event mới ở cuối burst có thể phải chờ khoảng 300000/1500 = 200 giây cho số việc trước nó trong mô hình FIFO, chưa tính các thành phần latency khác. Hai kết quả 600 và 200 giây trả lời hai câu hỏi khác nhau.
## 6. Queue có giới hạn chuyển phần chờ đi đâu

### 6.1. Bounded queue bảo vệ một phạm vi tài nguyên

Trong mô hình, khi queue RAM đạt 100000 event, worker có thể tạm ngừng lấy thêm từ durable log. Phần chưa cấp vào queue vẫn ở log, với điều kiện retention và giao thức xác nhận cho phép.

Tại cuối burst, có thể hình dung hai tập công việc chưa hoàn tất, không chồng nhau:

```text
Đã cấp vào queue RAM: 100000 event
Chưa cấp vào queue, còn chờ ở durable log: 200000 event
Tổng công việc chưa commit: 300000 event
```

Đây là cách chia của mô hình lý tưởng, không phải khẳng định mọi engine có đúng hai bộ đếm này. Phần đang xử lý hoặc đã đọc nhưng chưa commit phải được tính đúng một lần khi đối soát tổng.

Nếu metric broker lag dựa trên consumer checkpoint chưa commit đã bao gồm cả 100000 event trong RAM, không cộng thêm queue depth vào broker lag đó để gọi là tổng backlog.

### 6.2. Queue nhỏ hơn không tự giảm end-to-end latency

Giảm cap RAM từ 100000 xuống 30000 có thể giảm lượng dữ liệu nằm trong worker. Phần chờ còn lại sẽ lớn hơn ở upstream nếu tải và sink không đổi.

Latency đo từ khi worker nhận có thể giảm vì sự kiện đã chờ lâu ở durable log trước đó. Latency từ nguồn tới sink vẫn chịu số công việc chưa hoàn tất phía trước, theo chính sách xếp hàng của toàn tuyến.

Bounded queue là công cụ kiểm soát bộ nhớ và khả năng phản ứng. Muốn giảm độ trễ đầu cuối cần giảm tổng công việc chờ, tăng năng lực phù hợp hoặc thay cách ưu tiên/phạm vi theo yêu cầu sản phẩm.

### 6.3. Durable buffer cũng có giới hạn

Durable log, broker hoặc raw có giới hạn dung lượng và retention riêng. Backpressure kéo dài có thể làm consumer cần đọc một phần đã hết hạn hoặc làm nguồn giữ log quá lớn, tùy cơ chế.

Theo dõi headroom của nơi giữ backlog, tuổi phần sớm nhất còn cần và thời gian dự kiến bắt kịp. Một queue RAM ổn định không chứng minh tuyến an toàn nếu broker đang tăng tới giới hạn.

Nếu nguồn không hỗ trợ tạm ngừng và không có nơi giữ đủ bền vững, cần admission/rejection hoặc mở rộng vùng đệm theo hợp đồng. Không bỏ dữ liệu bắt buộc một cách âm thầm khi RAM đầy.

## 7. Backpressure phải truyền được qua các ranh giới

### 7.1. Pull, push và credit

Với luồng pull, consumer có thể giảm tốc độ lấy, giảm số yêu cầu hoặc tạm dừng một phạm vi khi thiếu tài nguyên. Với luồng push, receiver cần cơ chế báo không còn khả năng nhận, chờ hoặc cấp credit để sender biết giới hạn.

Credit có thể đại diện số record, byte hoặc request được phép đang bay. Phải xác định khi nào credit được trả: đã vào queue, đã xử lý hay sink đã commit. Trả credit quá sớm có thể để phần đang xử lý tăng không giới hạn dù queue trông có giới hạn.

Việc tạm dừng đọc không tự có nghĩa có thể ACK dữ liệu chưa được bảo vệ. Xác nhận nguồn phải dựa trên đường phục hồi đủ bền vững theo semantics đã chọn.

### 7.2. Feedback có độ trễ

Khi quyết định tạm dừng, một lượng dữ liệu có thể đã nằm trong network, prefetch, task đang chạy hoặc batch đang được tạo. Vì vậy ngưỡng bắt đầu backpressure cần thấp hơn giới hạn tài nguyên cứng nếu còn dữ liệu sẽ tới.

Phần dự phòng phải xét lượng in-flight, thời gian tín hiệu truyền ngược và kịch bản sink chậm thêm. Không chỉ đo queue depth tại một thời điểm rồi coi cap đã đủ bảo vệ RAM.

Giới hạn số record cũng không thay giới hạn byte. Một batch có ít record nhưng payload cực lớn vẫn có thể vượt bộ nhớ nếu không có kiểm soát kích thước.

### 7.3. Hysteresis giúp tránh bật/tắt liên tục

Có thể dùng ngưỡng cao để giảm/tạm ngừng và ngưỡng thấp hơn để tiếp tục. Cơ chế này tránh lặp pause/resume quanh cùng một giá trị khi queue dao động.

Các ngưỡng phải dựa trên bộ nhớ, in-flight, tốc độ xử lý và độ trễ feedback. Không sao chép phần trăm tùy ý vào mọi queue rồi coi đó là cấu hình vận hành tối ưu.

Một cơ chế điều khiển thích ứng cũng cần tốc độ thay đổi có giới hạn, số đo đủ mới và cách xử lý khi không đọc được metric. Tăng/giảm đồng thời quá mạnh có thể tạo dao động hoặc làm sink quá tải theo từng đợt.

### 7.4. Tránh deadlock và chặn tiến độ vận hành

Nếu mọi thread đều bị chặn chờ queue trống, có thể không còn thread thực hiện flush, commit hoặc checkpoint cần để giải phóng queue. Tách đúng công việc điều khiển và tài nguyên cần cho tiến độ.

Batch chờ đủ kích thước cũng cần timer/điều kiện flush để tải thấp hoặc backpressure không khiến nó chờ mãi. Shutdown, cancellation và lỗi sink phải trả tài nguyên theo cơ chế được hỗ trợ.

Không giữ khóa toàn cục trong khi chờ network hoặc một queue khác nếu điều đó có thể chặn các tác vụ làm tiến độ. Thiết kế phải xem toàn đường phụ thuộc, không chỉ từng queue riêng.

## 8. Rate limiting và admission control

### 8.1. Giới hạn theo nguồn lực đang khan hiếm

Nếu nút thắt là băng thông, limit theo event count có thể chưa đủ. Nếu sink giới hạn số request, batch/request và concurrency có thể quan trọng hơn số record.

Các lựa chọn gồm event/giây, byte/giây, request/giây hoặc đơn vị công việc có trọng số. Có thể cần đồng thời nhiều giới hạn: tổng byte, record và số request đang hoạt động.

Rate limit nên có phạm vi rõ: toàn connector, từng partition, từng tenant hay tất cả job cùng dùng sink. Nếu mỗi replica tự áp cùng một limit, tổng sau scale-out có thể tăng nhiều lần; không mặc định một con số local là ngân sách toàn hệ thống.

### 8.2. Token bucket cho phép burst có kiểm soát

Một token bucket khái niệm có tốc độ nạp r và sức chứa b. Mỗi đơn vị công việc tiêu thụ token; thiếu token thì chờ hoặc không được nhận theo chính sách.

Với bucket ban đầu đầy và mô hình lý tưởng, lượng được cho qua trong khoảng T không vượt:

```text
b + r × T
```

Trong đó b cho phép một phần burst vượt tốc độ nền r. Ví dụ b = 30000 token và r = 1500 token/giây cho phép dự trữ tối đa 30000 đơn vị, không có nghĩa mọi burst kéo dài đúng 20 giây; thời gian dùng hết phụ thuộc tốc độ tiêu thụ đồng thời với nạp.

b lớn có thể đẩy một đợt công việc vào queue và làm latency tăng. Chọn burst capacity cần xét buffer và sink, không chỉ tốc độ trung bình.

### 8.3. Limit không phải một bản cam kết năng lực

Đặt admitted rate bằng 1500 khi sink từng đạt 1500 không bảo đảm không có queue. Tốc độ dịch vụ biến động, batch chưa đều và sink có thể bị chia sẻ với workload khác.

Cần khoảng dự phòng phù hợp, quan sát mức hoàn tất thực và có chính sách khi năng lực giảm. Không có một tỷ lệ dự phòng duy nhất đúng cho mọi hệ thống.

Khi phục hồi backlog, ngân sách cần vừa phục vụ tải mới vừa làm phần cũ tiến. Nếu sink chỉ đủ tải mới, giới hạn ở mức đó không tạo khả năng bắt kịp.

### 8.4. Công bằng và ưu tiên

Một tenant hoặc key nóng có thể chiếm hết queue và request budget. Có thể cần quota, hàng đợi hoặc lịch phục vụ theo phạm vi để workload nhỏ không bị bỏ đói.

Ưu tiên dữ liệu mới có thể làm freshness nhìn tốt hơn nhưng để dữ liệu cũ mắc kẹt. Theo dõi oldest pending và tính đầy đủ; với dữ liệu có phụ thuộc thứ tự, ưu tiên còn phải bảo vệ semantics của thực thể/giao dịch.

Nếu có loại dữ liệu được phép lấy mẫu hoặc bỏ theo chính sách, phải tách rõ khỏi dữ liệu bắt buộc và ghi nhận tỷ lệ/phạm vi bị giảm. Không dùng load shedding như một cách sửa lỗi dữ liệu bắt buộc.

## 9. Batching: giảm overhead nhưng thêm thời gian chờ

### 9.1. Một mô hình xử lý batch đơn giản

Đây là ví dụ tính toán độc lập với năng lực sink 1500 ở mục 5. Giả sử một writer nối tiếp có:

```text
Overhead cố định mỗi batch h = 0,02 giây
Chi phí mỗi event tau = 0,0005 giây
Batch có n event
Thời gian xử lý batch = h + n × tau
Năng lực khi luôn có batch đầy = n / (h + n × tau)
```

Không có xử lý song song, retry hoặc giới hạn khác trong mô hình này.

| Batch n | Thời gian xử lý batch | Năng lực khi luôn có đủ việc |
|---:|---:|---:|
| 100 | 0,07 giây | khoảng 1428,57 event/giây |
| 500 | 0,27 giây | khoảng 1851,85 event/giây |
| 1000 | 0,52 giây | khoảng 1923,08 event/giây |

Batch lớn làm phần overhead cố định trên mỗi event giảm. Nhưng giới hạn lý tưởng khi n tăng rất lớn là 1/tau = 2000 event/giây, không tăng vô hạn.

Nếu tải mới đã là 2000 event/giây, chỉ tăng batch không tạo năng lực thu hẹp backlog trong mô hình. Tại mức tiến gần giới hạn cũng chưa có dự phòng cho biến động.

### 9.2. Fill delay là một phần của latency

Nếu chờ đủ 1000 event với tốc độ đến đều 1000 event/giây và không có backlog, batch cần khoảng một giây để hình thành. Sự kiện đầu batch chờ gần một giây; sự kiện cuối chờ rất ít, trước khi tính thời gian xử lý batch.

Không lấy năng lực 1923 event/giây của batch đầy rồi kết luận mọi event được xử lý trong 1/1923 giây. Throughput trung bình và latency từng event là hai đại lượng khác nhau.

Có thể dùng ngưỡng record/byte cùng max wait để flush. Max wait ngắn giảm thời gian gom nhưng có thể tạo batch nhỏ, tăng request và overhead.

### 9.3. Batch lớn tăng phạm vi một lần lỗi

Batch lớn có thể làm retry tốn hơn, giữ nhiều dữ liệu in-flight, tạo transaction dài hoặc gây thời gian commit cao. Một record lỗi cũng có thể chặn nhiều record nếu cả batch phải thất bại theo hợp đồng.

Cần biết đích hỗ trợ commit toàn batch hay một phần, cách xác minh kết quả chưa rõ và cách chống lặp khi gửi lại. Không tự coi timeout là chưa có record nào được ghi.

### 9.4. Micro-batch có nhịp không nghĩa không có queue

Trong xử lý micro-batch, nếu một batch tốn lâu hơn nhịp kích hoạt hoặc dữ liệu đến nhanh hơn năng lực hoàn tất, phần chờ vẫn có thể tăng theo cơ chế engine.

Giảm khoảng trigger không bảo đảm giảm latency khi sink đã bão hòa. Nó có thể làm nhiều công việc nhỏ cạnh tranh tài nguyên hơn. Phải đo thời gian batch, kích thước, backlog và ranh giới commit thay vì chỉ nhìn cấu hình nhịp chạy.

## 10. Cân bằng thông lượng với độ trễ

### 10.1. Viết mục tiêu theo trải nghiệm người dùng

Mục tiêu có thể là phần lớn thay đổi nguồn được công bố trong một khoảng thời gian, đồng thời chịu được một burst đã xác định mà không mất dữ liệu. Cần nêu percentile/phạm vi, mốc bắt đầu/kết thúc và cách tính khi có event pending.

Một mục tiêu chỉ đo các event thành công có thể loại bỏ những event đang mắc kẹt và làm latency trông tốt. Đặt cạnh phân bố độ trễ các event đã hoàn tất với tuổi pending cũ nhất, backlog và tỷ lệ chưa hoàn tất.

### 10.2. Tách ngân sách theo chặng, đo đầu cuối

Có thể phân bổ mục tiêu cho chờ upstream, queue, fill, compute, sink và công bố. Khi xác định một event cụ thể bằng các timestamp có nghĩa, các khoảng liên tiếp giúp tìm phần chậm.

Không cộng các p99 riêng lẻ rồi coi đó là p99 đầu cuối chính xác. Phân bố và tương quan giữa các chặng có thể khác; cần đo end-to-end theo cùng event hoặc một phương pháp quan sát tương ứng.

Các ngân sách từng chặng vẫn hữu ích để điều tra và điều chỉnh, miễn là giữ rõ đó là mục tiêu phân bổ chứ không phải phép đồng nhất percentile.

### 10.3. Throughput tối đa có thể làm tail latency xấu

Chạy gần giới hạn trong thời gian dài làm ít khoảng trống để hấp thụ biến động. Một transaction lớn hoặc retry ngắn có thể tạo queue khó thu hẹp.

Batch lớn, nhiều request đồng thời và cache đầy có thể làm throughput trung bình tăng trong một phép đo, trong khi p95/p99, timeout hoặc thời gian phục hồi xấu đi. Quyết định cần nhìn cả mục tiêu độ trễ, ổn định và chi phí vận hành.

### 10.4. Backpressure nên phản ứng trước khi hệ thống sụp

Tín hiệu điều khiển có thể gồm queue byte, in-flight, memory pressure, thời gian commit, timeout, lỗi quota hoặc backlog/tuổi dữ liệu ở sink.

Chọn tín hiệu gần giới hạn thật, có độ mới và owner rõ. Một cơ chế chỉ đợi lỗi hết bộ nhớ rồi giảm tốc đã bỏ lỡ cơ hội điều chỉnh có kiểm soát.

Không thay mọi metric xấu bằng việc giảm input mãi. Nếu sản phẩm đang vi phạm freshness nhưng tài nguyên còn phù hợp, cần tìm cách tăng năng lực đúng chỗ và xử lý phần tồn đọng.

## 11. Concurrency và scale-out

### 11.1. Nhiều worker chỉ giúp khi có khả năng song song hữu ích

Nếu tác vụ compute độc lập là nút thắt, scale-out có thể tăng năng lực. Nếu sink, nguồn hoặc một key duy nhất giới hạn toàn tuyến, thêm worker có thể chỉ làm nhiều request cùng chờ.

Khi concurrency tăng, quan sát throughput commit, latency, contention, retry và lỗi sink. Nếu throughput không tăng tương ứng mà latency tăng, cần xem lại giới hạn downstream thay vì tiếp tục nhân worker.

### 11.2. Giữ semantics khi tăng song song

Các event cùng thực thể có thể cần giữ thứ tự, version hoặc atomicity trong một phạm vi. Chia key ngẫu nhiên để tăng throughput có thể làm ảnh cũ ghi đè ảnh mới hoặc tách giao dịch.

Giới hạn concurrency theo partition/key hoặc dùng cơ chế hợp nhất đúng semantics khi cần. Worker riêng biệt không tự ngăn ghi trùng checkpoint hay cùng áp một batch.

### 11.3. Autoscaling cần thấy tải bị chặn ở upstream

Khi backpressure đã giảm admitted rate, metric input của worker có thể thấp dù offered rate và broker backlog vẫn cao. Autoscaler chỉ nhìn số event worker vừa nhận có thể kết luận hệ thống không cần thêm tài nguyên.

Kết hợp backlog, tuổi pending, độ trễ và năng lực thực tế ở nút thắt. Tính cả thời gian khởi động/rebalance và giới hạn nguồn/sink trước khi kỳ vọng scale kịp một burst ngắn.

Không cho mọi job tự tăng theo backlog mà không có ngân sách dùng chung cho sink. Tổng của nhiều cơ chế điều khiển độc lập có thể vượt quota hoặc tạo dao động.

## 12. Retry có thể khuếch đại quá tải

### 12.1. Công việc nghiệp vụ và số lần thử khác nhau

Giả sử trong một mô hình khác, có 1400 công việc mới/giây và trung bình thêm 20% số lần thử. Sink phải chịu khoảng 1680 lần thử/giây nếu cùng mức chi phí mỗi lần thử.

Nếu sink chỉ chịu 1500 lần thử/giây, retry góp phần tạo quá tải dù số công việc mới thấp hơn 1500. Khi lỗi sinh thêm retry, vòng phản hồi có thể tiếp tục làm sink chậm hơn.

Đơn vị “lần thử” phải được đo riêng với event logic hoàn tất. Không gọi tổng attempt throughput là thông lượng nghiệp vụ.

### 12.2. Retry cần giới hạn và phân loại

Lỗi tạm thời có thể được thử lại với backoff, jitter và ngân sách phù hợp. Lỗi schema/quyền hoặc record luôn sai có thể cần sửa nguyên nhân, không được giải quyết bằng vòng retry vô hạn.

Giữ identity và raw/reference đủ để tiếp tục hoặc redrive. Nếu phải cách ly, trạng thái dữ liệu chưa hoàn tất cần phản ánh phạm vi ảnh hưởng; không tự đẩy checkpoint qua dữ liệu bắt buộc rồi báo đủ.

### 12.3. Commit chưa rõ cần xác minh

Một request timeout có thể đã commit ở đích. Gửi lại mà thiếu idempotency/version/operation identity phù hợp có thể nhân dữ liệu hoặc tạo side effect lặp.

Backpressure và retry phải phối hợp với giao thức ghi đích, checkpoint và quyền sở hữu run. Giảm tốc độ không sửa được lỗi nhân dữ liệu do semantics commit sai.
## 13. Quan sát đúng hệ thống đang bị điều tiết

### 13.1. Bộ metric tối thiểu theo chặng

Các tên sau là minh họa; khi triển khai phải xác định đơn vị, thời điểm lấy mẫu và phạm vi.

| Metric/nhóm | Câu hỏi trả lời |
|---|---|
| offered/admitted/durable rates | Công việc mới bị hoãn trước hay sau ranh giới tiếp nhận nào? |
| compute completion và sink commit rate | Năng lực hoàn tất thực sự nằm ở đâu? |
| queue records, queue bytes | Tài nguyên chờ trong từng phạm vi có gần cap không? |
| in-flight requests/bytes | Bao nhiêu công việc đã rời queue nhưng chưa hoàn tất? |
| oldest pending age | Có công việc cũ bị bỏ đói hoặc mắc kẹt không? |
| end-to-end latency và từng chặng | Người dùng đang chịu phần chậm nào? |
| pause/resume duration, credit usage | Backpressure có đang hạn chế input không? |
| rate-limit wait/reject | Bao nhiêu công việc đang chờ hoặc bị từ chối theo chính sách? |
| batch records/bytes/fill/commit time | Batch đang nhỏ vì tải thấp hay lớn vì tồn đọng? |
| retry/timeout/conflict rates | Thử lại có đang khuếch đại tải hoặc gây xung đột không? |
| state/checkpoint/recovery metrics | Cơ chế phục hồi có trở thành nút thắt không? |
| retention/disk headroom | Nơi giữ backlog còn an toàn trong kịch bản nào? |
| metric sample age | Quyết định điều khiển dựa trên số đo mới đến mức nào? |

Dùng nhãn source/scope/stage/tenant phù hợp và kiểm soát cardinality. Không biến mỗi event ID thành một chuỗi metric mới; identity chi tiết nên ở log/trace/raw có phạm vi truy cập phù hợp.

### 13.2. Đừng nhầm input thấp với hết tải

Một dashboard chỉ thấy worker đọc 500 event/giây có thể trông nhẹ tải, nhưng reader có thể đang bị sink chặn và hàng triệu event còn ở broker.

Đặt cạnh nhau offered rate, admitted rate, backlog/tuổi dữ liệu upstream và commit rate. Nếu không đo trực tiếp được offered rate, phải ghi rõ dữ kiện thay thế và giới hạn suy luận, không coi số worker nhận được là toàn bộ nhu cầu.

### 13.3. Đếm tổng backlog theo tập không chồng

Chọn một ranh giới rõ để đối soát, ví dụ event logic đã được nguồn đưa vào durable log nhưng chưa commit sink. Nếu dùng counters đầu vào - đầu ra, phải xử lý reset, duplicate và phạm vi filter tương ứng.

Số queue của từng chặng giúp tìm nơi chờ nhưng không mặc định được cộng với broker lag theo checkpoint. Cần mô tả phần đã đọc, đang xử lý, đã ghi nhưng chưa xác nhận và phần chưa đọc nằm trong metric nào.

Một backlog giảm đột ngột có thể do xử lý thành công, đổi scope, reset hoặc bỏ lịch sử. Ghi sự kiện vận hành và đối soát nội dung trước khi coi đó là phục hồi.

### 13.4. Cảnh báo cần dẫn đến hành động

Có thể tách cảnh báo theo vấn đề:

- Nguy cơ tài nguyên: queue byte/in-flight/memory hoặc durable buffer gần giới hạn.
- Không có khả năng bắt kịp: tốc độ hoàn tất thấp hơn tải mới và tồn đọng tăng bền vững.
- Vi phạm độ mới: end-to-end latency hoặc tuổi pending vượt mục tiêu sản phẩm.
- Mất quan sát: metric cũ, collector lỗi hoặc không biết headroom.

Ngưỡng cần dành thời gian phát hiện, chẩn đoán, điều chỉnh và kiểm chứng trước khi hết vùng đệm. Không chọn một ngưỡng queue count chung cho mọi loại event.

Nếu metric thiếu, thể hiện không biết trạng thái hiện tại. Không thay giá trị thiếu bằng 0 rồi cho cơ chế điều khiển tăng tốc như thể sink đang trống.

## 14. Vòng điều khiển tốc độ có thể giải thích

### 14.1. Chọn đầu vào quan sát và hành động riêng

Một bộ điều khiển nên biết nó quan sát gì và được phép thay gì. Ví dụ quan sát queue byte, in-flight và sink latency; hành động là thay ngân sách nhận, concurrency hoặc pause/resume trong giới hạn đã đặt.

Không để nhiều vòng điều khiển cùng thay mọi tham số mà không biết nhau. Engine, client retry, autoscaler và rate limiter có thể phản ứng cùng một sự cố theo các nhịp khác nhau.

### 14.2. Mã giả cho một chính sách có giới hạn

Mã giả sau mô tả logic thiết kế, không phải code engine:

```text
Ở mỗi chu kỳ điều khiển:
  đọc metric đủ mới theo đúng scope
  nếu dữ kiện bắt buộc bị thiếu:
    báo mất quan sát và áp chính sách giới hạn đã được chọn cho trường hợp này
    không mặc định tăng tốc

  nếu gần giới hạn tài nguyên hoặc sink đang bị quá tải:
    giảm ngân sách nhận/concurrency hoặc tạm dừng theo cơ chế hỗ trợ
  nếu đã xuống ngưỡng thấp và có bằng chứng năng lực còn phù hợp:
    tăng dần trong ngân sách toàn hệ thống

  giữ giới hạn record, byte và in-flight tương ứng
  kiểm tra backlog/oldest pending/retention ở upstream
  ghi lại thay đổi và lý do
```

Ngân sách tối thiểu/tối đa, ngưỡng, nhịp điều khiển và bước tăng/giảm phải được thử trong cấu hình thật. Mã giả không lựa chọn thay các giá trị đó.

### 14.3. Chỉ tăng một cách có thể đánh giá

Khi tăng tốc, quan sát liệu sink commit rate có tăng, queue có giảm, latency có xấu và retry có tăng không. Nếu chỉ admitted rate tăng, có thể đang chuyển thêm dữ liệu vào hàng đợi.

Giữ mỗi thay đổi đủ lâu để thấy phản ứng theo độ trễ hệ thống, nhưng vẫn phải tôn trọng headroom đang giảm. Không thay hàng loạt tham số rồi mất khả năng biết điều gì đã giúp hoặc làm xấu.

### 14.4. Thời gian phản ứng là một phần của thiết kế

Một burst ngắn có thể kết thúc trước khi autoscaling xong. Buffer và ngân sách dự phòng cần chịu được giai đoạn đó theo mục tiêu đã đặt.

Một sự cố kéo dài cần hành động khác burst: sửa sink, phục hồi quyền/kết nối, bổ sung dung lượng hoặc điều chỉnh workload. Backpressure có thể giữ hệ thống trong trạng thái kiểm soát trong thời gian chờ, nhưng không thay được phương án phục hồi.

## 15. Runbook khi throughput và latency xấu đi

### 15.1. Xác định phạm vi và kiểm tra số đo

Ghi source/scope, thời điểm bắt đầu, phiên bản job và ranh giới bị chậm. Kiểm tra metric có mới, counter có reset và dữ kiện có đổi scope không.

Xác định có mất dữ liệu, duplicate, xung đột hoặc chỉ đang chậm. Các loại sự cố này có thể xảy ra cùng lúc; không suy “throughput cao” là dữ liệu đúng.

### 15.2. Tìm nơi công việc dừng tiến

So offered, admitted, durable, compute completion và sink commit. Kiểm tra queue và in-flight theo tập, tuổi pending, các partition/key bị chậm và lỗi retry.

Xem thay đổi gần sự cố: triển khai, schema, kích thước record, batch/concurrency, quota, lịch backfill, tác vụ tối ưu bảng hoặc workload dùng chung.

Một CPU thấp có thể là worker đang đợi sink, network hay một record lỗi, không nhất thiết là còn khả năng hoàn tất nhiều hơn. Tăng compute trong trường hợp đó có thể không giúp.

### 15.3. Bảo vệ tài nguyên và đường replay

Áp giới hạn/pause phù hợp để tránh queue và in-flight vượt khả năng giữ. Xác định dữ liệu bị hoãn ở đâu, nơi đó có đủ retention/dung lượng và checkpoint/ACK có bảo vệ đường tiếp tục không.

Nếu log cần thiết đã hết hạn, chuyển sang quy trình gap/recovery có kiểm chứng. Không nhảy latest để throughput trở lại đẹp rồi coi phần cũ đã được xử lý.

Khi tác động lên nguồn giao dịch hoặc chính sách giữ dữ liệu, phối hợp owner và thẩm quyền vận hành thực tế. Không xóa state hoặc subscription chỉ để giảm lag/dung lượng mà chưa biết phần nào bị mất đường replay.

### 15.4. Sửa nút thắt và dự báo lại

Sau mỗi thay đổi, đo lại năng lực hoàn tất và tốc độ công việc mới. Tính phần chênh để bắt kịp; xét biến động và các giới hạn mới.

Ví dụ một nhánh thay thế của tình huống mục 5: ngay cuối burst, sink được nâng lên 2500 event/giây, nhưng parse vẫn 3000 và biến đổi vẫn 2400. Nếu không có giới hạn khác, năng lực toàn tuyến chỉ là 2400, không phải 2500.

Với tải mới 1000 và backlog 300000:

```text
T_catch_up = 300000 / (2400 - 1000) ≈ 214,29 giây
```

Đây là nhánh giả định khác với sink 1500 không đổi. Không cộng kết quả hai nhánh; cần kiểm chứng năng lực nâng cấp thật trước khi dùng dự báo cho cam kết.

### 15.5. Kiểm chứng hoàn tất theo sản phẩm

Xác nhận phần cũ thực sự đã tiến, không chỉ dữ liệu mới. Đối soát số event logic, key/version/operation và giá trị quan trọng theo loại dữ liệu.

Kiểm tra các mô hình downstream, kiểm tra chất lượng và phiên bản công bố. Sink bắt kịp không tự nghĩa dbt, tổng hợp hoặc cache người dùng đã sẵn sàng.

Kết thúc sự cố cần có bằng chứng về dữ liệu, tài nguyên và độ mới theo phạm vi được cam kết. Giữ timeline, thay đổi, giả định dự báo và kết quả để cải thiện năng lực, cảnh báo và runbook.

## 16. Phối hợp Spark, dbt, lakehouse và DataOps

### 16.1. Spark và giới hạn theo engine/connector

Khi dùng Spark hoặc engine tương tự, xác định metric nào là tốc độ đọc, batch input, completion hay sink commit. Kiểm tra cơ chế giới hạn đầu vào, backpressure và checkpoint của đúng connector/chế độ chạy đang triển khai.

Một limit theo số record trong một batch không mặc định là limit event/giây ổn định. Một batch duration cũng có thể gồm nhiều phần chờ khác nhau. Ánh xạ về mô hình ranh giới trước khi chọn hành động.

Không sửa state nội bộ để làm lag giảm. Thay schema/key, mức song song hoặc phạm vi nguồn cần theo cách được hỗ trợ và có kiểm chứng recovery tương ứng.

### 16.2. Lakehouse và sink commit

Ghi qua engine/giao thức bảng/catalog tương thích. Theo dõi commit latency, xung đột writer, số lượng file, transaction lớn và các tác vụ tối ưu hoặc dọn dữ liệu cạnh tranh tài nguyên.

Nhiều request ghi hơn chưa chắc tạo throughput commit cao hơn. Có thể cần điều chỉnh batch, lịch hoặc phân chia phạm vi writer, trong khi giữ đúng atomicity và chống replay của thiết kế.

Không đọc/sửa trực tiếp tệp nền để bỏ qua metadata bảng chỉ nhằm tăng tốc. Khả năng nhìn thấy delete/update và phiên bản commit phải được bảo toàn.

### 16.3. dbt và giới hạn sau tiếp nhận

Các mô hình dbt có thể là một chặng biến đổi có lịch và workload riêng. CDC tiếp nhận nhanh nhưng mô hình downstream chạy chậm vẫn tạo latency công bố.

Lưu phạm vi input đã được áp/công bố và dependency. Điều phối backfill hoặc rebuild để không chiếm toàn bộ ngân sách sink của luồng live nếu mục tiêu freshness cần được giữ.

Một mô hình incremental cũng cần nhận bản sửa, delete và phần vừa được redrive. Lọc chỉ theo timestamp lớn nhất của bản ghi hiện hành có thể làm phần tồn đọng cũ không bao giờ vào đầu ra.

### 16.4. DataOps quản lý ngân sách và trách nhiệm

Ghi owner từng stage, giới hạn nguồn/sink, rate/concurrency budget, retention và mục tiêu độ trễ. Khi nhiều job dùng chung warehouse hoặc lakehouse, quản lý ngân sách tổng chứ không chỉ cấu hình từng job.

Lineage và metadata run nối dữ liệu công bố với source scope/raw/commit cùng phiên bản cấu hình. Khi thay limit, batch hoặc số worker, có thể đánh giá tác động lên dữ liệu và latency theo cùng phạm vi.

Tự động hóa có thể thu thập bằng chứng, điều chỉnh trong giới hạn đã được phép và phát cảnh báo. Hành động bỏ dữ liệu, reset lịch sử hoặc đổi hợp đồng sản phẩm cần đúng thẩm quyền và kế hoạch phục hồi thực tế.

## 17. Tình huống nghiệm thu cơ chế điều tiết

Các ca sau là thiết kế thử nghiệm, không phải kết quả đã chạy. Dùng nguồn và tài nguyên thử có phạm vi rõ; không cố làm đầy nguồn giao dịch đang phục vụ người dùng.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Tải dưới năng lực bền vững | Latency và state ổn định theo mục tiêu, không có backlog tăng ẩn |
| Burst hữu hạn vượt sink | Queue/in-flight được giới hạn, phần còn lại có đường giữ đủ |
| Sink chậm hoặc ngừng ngắn | Backpressure truyền được trước khi vượt tài nguyên |
| Reader bị pause | Broker/raw lag và tuổi dữ liệu vẫn được quan sát |
| Record rất lớn | Giới hạn byte bảo vệ được khi count nhỏ |
| Tải thấp và batch chưa đầy | Timer/flush không để event chờ vô hạn |
| Retry đồng loạt | Backoff/ngân sách tránh nhân tải không kiểm soát |
| Timeout sau commit | Replay không tạo duplicate hoặc side effect ngoài hợp đồng |
| Một key/tenant rất nóng | Công bằng và thứ tự được giữ theo mục tiêu |
| Counter reset/metric cũ | Bộ điều khiển không tăng tốc dựa trên số 0 giả |
| Scale-out nhiều replica | Rate/concurrency tổng vẫn trong ngân sách nguồn/sink |
| Live cùng backfill | Tài nguyên và quyền ghi được phối hợp, không làm đói dữ liệu bắt buộc |
| Hết headroom durable buffer | Cảnh báo/ứng phó có owner; không âm thầm bỏ phần pending |
| Khởi động lại khi còn backlog | Checkpoint, dedup và sink phục hồi đúng, không chỉ chạy lại được |

Với mô hình burst mục 5, kỳ vọng tổng backlog cuối burst là 300000 và cần thêm 600 giây để bắt kịp khi sink giữ 1500 và input về 1000. Queue RAM không vượt cap theo cơ chế đã thiết kế; phần còn chờ không được coi là đã hoàn tất.

Một phép thử hữu hạn kiểm chứng cấu hình và tình huống đã thử. Nó không chứng minh mọi lịch concurrency đều an toàn hoặc thay bảo đảm của nguồn, engine và sink.

## 18. Bài tập tự kiểm tra

### Bài 1: Tính tải vượt năng lực

Dùng tình huống mục 5. Nút thắt nào quyết định throughput toàn tuyến? Trong 600 giây burst, backlog tăng bao nhiêu event? Payload tương ứng là bao nhiêu byte và xấp xỉ bao nhiêu MiB?

Có được dùng số payload đó làm memory limit chính xác cho worker không?

### Bài 2: Queue đầy và backlog chuyển chỗ

Với cap RAM 100000 event, queue đạt cap sau bao lâu nếu chưa có backpressure? Cuối burst, nếu queue giữ tối đa 100000 và phần còn lại chưa được cấp vào queue, bao nhiêu event đang chờ ở durable log theo mô hình?

Nếu broker lag dựa trên checkpoint đã bao gồm record trong RAM, có được cộng broker lag đó với queue depth để ra tổng không?

### Bài 3: Hai loại thời gian

Tải về 1000, sink vẫn 1500, backlog 300000. Cần bao lâu để bắt kịp? Vì sao `300000 / 1500` không phải câu trả lời cho bài toán đó?

Phép chia này có thể có nghĩa gì trong mô hình FIFO đối với một event đứng sau 300000 công việc?

### Bài 4: Batching

Trong mô hình batch độc lập, h = 0,02 giây, tau = 0,0005 giây. Tính năng lực với n = 100 và n = 1000 khi luôn có đủ công việc.

Nếu input là 2000 event/giây, chỉ tăng batch mãi có tạo năng lực thu hẹp backlog không? Khi tải thấp hơn, vì sao batch lớn vẫn có thể làm latency xấu hơn?

### Bài 5: Rate limit và latency

Một nhóm giảm queue cap, giới hạn reader và đo latency từ lúc worker nhận event. Metric latency đó giảm, nhưng broker lag và tuổi event chưa đọc tăng.

Có đủ bằng chứng end-to-end latency đã tốt hơn chưa? Cần chọn mốc đo và metric nào? Backpressure đã giúp điều gì trong trường hợp này?

### Bài 6: Nâng sink

Trong nhánh nâng cấp ngay cuối burst, sink đạt 2500, parse 3000, biến đổi 2400, input mới 1000, backlog 300000. Năng lực toàn tuyến và thời gian bắt kịp lý tưởng là bao nhiêu?

Vì sao tăng worker parse mà không đổi phần khác có thể không giúp?

### Bài 7: Trung bình, percentile và retry

Một hệ thống ổn định có tốc độ thông qua trung bình 1200 event/giây và thời gian lưu lại trung bình 0,25 giây. L trung bình là bao nhiêu? Có được thay 0,25 bằng p99 rồi gọi kết quả là queue cap bảo đảm không?

Một workload khác có 1400 công việc mới/giây và thêm 20% số lần thử cùng chi phí. Sink 1500 lần thử/giây có còn đủ theo mô hình không?

## 19. Gợi ý tự đối chiếu

**Bài 1:** Sink 1500 là nút thắt. Backlog tăng `(2000 - 1500) × 600 = 300000 event`. Payload là `300000 × 2048 = 614400000 byte`, khoảng 585,94 MiB. Không phải memory limit triển khai vì còn overhead, in-flight, state và runtime; cũng không mặc định toàn backlog nằm ở RAM.

**Bài 2:** Queue tăng 500 event/giây nên đầy sau `100000 / 500 = 200 giây`, tức 3 phút 20 giây. Cuối burst, cách chia mô hình là 100000 trong queue và 200000 chưa cấp vào queue ở log. Nếu broker lag đã gồm record trong RAM, cộng thêm queue depth sẽ đếm trùng. Cần định nghĩa tập không chồng hoặc dùng đối soát đầu vào - đầu ra đúng semantics.

**Bài 3:** Năng lực thu hẹp là `1500 - 1000 = 500 event/giây`, nên cần 600 giây. Chia cho 1500 bỏ qua input mới. Với FIFO và dịch vụ đều, 300000/1500 = 200 giây có thể ước lượng thời gian một event chờ số công việc trước nó, chưa tính các thành phần latency khác. Đó không phải thời gian toàn hệ thống bắt kịp khi còn phát sinh mới.

**Bài 4:** N = 100 cho `100 / 0,07 ≈ 1428,57 event/giây`; n = 1000 cho `1000 / 0,52 ≈ 1923,08 event/giây`. Giới hạn khi n rất lớn là 2000, nên không có phần năng lực dư để bắt kịp tải mới 2000 trong mô hình. Batch lớn còn làm tăng fill delay, phạm vi retry và lượng in-flight; cần max wait, byte cap cùng mục tiêu latency.

**Bài 5:** Chưa đủ. Sự kiện có thể chờ lâu hơn trước khi worker nhận. Cần đo từ mốc nguồn/tiếp nhận được sản phẩm chọn tới commit/công bố, cùng tuổi pending, upstream backlog và metric của từng chặng. Backpressure giúp giới hạn tài nguyên worker và giữ tuyến có kiểm soát nếu upstream đủ bền vững; nó không tự giảm tổng backlog.

**Bài 6:** Năng lực lý tưởng là MIN(3000, 2400, 2500) = 2400 event/giây. Phần thu hẹp là 1400 nên cần khoảng 214,29 giây. Tăng parse khi parse không là nút thắt không làm vượt giới hạn biến đổi/sink. Cần đo năng lực bền vững và kiểm tra các giới hạn khác trước khi dùng dự báo cho thực tế.

**Bài 7:** L trung bình là `1200 × 0,25 = 300 event` trong ranh giới đo, với điều kiện ổn định phù hợp. Không dùng p99 thay trung bình để tạo queue cap bảo đảm. Với thêm 20% số lần thử, tải attempt là `1400 × 1,2 = 1680/giây`, lớn hơn 1500; cần xử lý retry và nút thắt, không gọi 1680 là thông lượng event nghiệp vụ hoàn tất.

## 20. Ghi nhớ

Điều tiết tốc độ kiểm soát lượng công việc được nhận; backpressure truyền giới hạn về upstream; queue và concurrency giới hạn tài nguyên trong những phạm vi khác nhau. Chúng phải đi cùng đường giữ dữ liệu, checkpoint và cách ghi đích chịu được retry.

Cân bằng throughput với latency cần nhìn toàn tuyến: công việc mới, năng lực hoàn tất, tổng backlog, tuổi pending và nơi dữ liệu đang chờ. Batch lớn hoặc nhiều worker chỉ có ích khi cải thiện đúng nút thắt mà vẫn giữ semantics và mục tiêu sản phẩm.