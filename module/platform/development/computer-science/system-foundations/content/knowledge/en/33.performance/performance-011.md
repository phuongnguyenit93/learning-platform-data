# Mở rộng theo chiều dọc, chiều ngang và giới hạn của tài nguyên chia sẻ

Khi số người dùng, lượng dữ liệu hoặc số yêu cầu tăng lên, một hệ thống có thể phản hồi chậm, hàng đợi dài hoặc không còn đủ khả năng phục vụ. Một cách xử lý là bổ sung tài nguyên. Ta có thể làm một máy mạnh hơn bằng cách tăng CPU, RAM hoặc năng lực lưu trữ; cũng có thể thêm nhiều máy để chia tải. Hai hướng này thường được gọi là **mở rộng theo chiều dọc** (*vertical scaling, scale up*) và **mở rộng theo chiều ngang** (*horizontal scaling, scale out*).

Thêm máy hoặc thêm lõi CPU không bảo đảm hiệu năng tăng tương ứng. Một ứng dụng phân tán vẫn có thể bị giới hạn bởi một cơ sở dữ liệu dùng chung, một khóa toàn cục, băng thông mạng, thiết bị lưu trữ hoặc một dịch vụ điều phối duy nhất. Khi nhiều thành phần cùng tranh chấp tài nguyên, chi phí chờ và phối hợp có thể tăng nhanh hơn phần năng lực được bổ sung.

Để chọn cách mở rộng phù hợp, cần hiểu workload, đo đúng nút thắt và xác định giới hạn của từng tài nguyên. Mục tiêu là tăng năng lực phục vụ mà vẫn giữ độ trễ, độ tin cậy và chi phí trong giới hạn chấp nhận được.

## 1. Hiệu năng và năng lực cần đo

Trước khi mở rộng, cần xác định hệ thống đang cần cải thiện điều gì. Một số chỉ số cơ bản:

| Chỉ số | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Throughput | Số yêu cầu hoặc lượng dữ liệu xử lý trong một đơn vị thời gian | Hệ thống xử lý được bao nhiêu yêu cầu mỗi giây? |
| Latency | Thời gian một yêu cầu đi từ lúc bắt đầu đến khi có kết quả | Một yêu cầu phải chờ bao lâu? |
| p95 / p99 latency | Phân vị độ trễ mà 95% / 99% yêu cầu không vượt quá | Các yêu cầu chậm ở đuôi phân bố có ảnh hưởng trải nghiệm không? |
| Utilization | Tỷ lệ thời gian hoặc năng lực tài nguyên đang được sử dụng | CPU, bộ nhớ, đĩa, mạng hoặc pool đang gần bão hòa không? |
| Error rate | Tỷ lệ yêu cầu lỗi hoặc timeout | Hệ thống có đang từ chối hoặc làm hỏng yêu cầu không? |
| Cost per request | Chi phí tài nguyên để xử lý một yêu cầu | Năng lực tăng có đáng với chi phí không? |

Throughput và latency có liên hệ nhưng không thay thế cho nhau. Một hệ thống có thể tăng throughput bằng cách xử lý nhiều yêu cầu đồng thời, nhưng khi tài nguyên gần bão hòa, thời gian chờ trong hàng đợi có thể khiến latency tăng mạnh. Trung bình độ trễ cũng có thể che khuất một nhóm nhỏ yêu cầu rất chậm, vì vậy nên theo dõi các phân vị như p95 và p99.

Một hệ thống có năng lực xử lý cực đại cao cũng chưa chắc phù hợp nếu thời gian phục hồi sau lỗi quá lâu hoặc tỷ lệ lỗi tăng khi tải cao. Khi đặt mục tiêu mở rộng, nên quy định đồng thời throughput, latency, error rate, độ sẵn sàng và ngân sách chi phí.

## 2. Mở rộng theo chiều dọc (scale up)

Scale up là tăng năng lực của một máy hoặc một nút bằng cách dùng tài nguyên mạnh hơn. Ví dụ:

- Thay CPU bằng bộ xử lý có nhiều lõi hơn hoặc năng lực mỗi lõi cao hơn.
- Tăng RAM để giữ thêm dữ liệu trong bộ nhớ và giảm truy cập lưu trữ chậm.
- Dùng thiết bị lưu trữ có IOPS hoặc băng thông cao hơn.
- Tăng tốc độ hoặc số lượng card mạng để nâng năng lực truyền dữ liệu.
- Nâng cấp máy ảo hoặc cấu hình máy chủ sang một cấp tài nguyên lớn hơn.

```mermaid
flowchart TB
    A[May chu ban dau] --> B[Nang cap CPU]
    A --> C[Tang RAM]
    A --> D[Nang cap SSD / IOPS]
    B --> E[Mot nut co nang luc cao hon]
    C --> E
    D --> E
```

### Ưu điểm

- Thường giữ nguyên mô hình ứng dụng và cách truy cập dữ liệu; ít phải thay đổi kiến trúc phân tán.
- Tránh được một phần chi phí giao tiếp mạng, đồng bộ và sao chép giữa nhiều máy.
- Dễ vận hành hơn khi ứng dụng vốn được thiết kế cho một nút hoặc dùng nhiều trạng thái trong bộ nhớ cục bộ.
- Có thể tăng dung lượng RAM để giảm cache miss hoặc tăng tốc độ thiết bị lưu trữ để giảm thời gian I/O.

### Giới hạn

- Một máy có giới hạn vật lý và giới hạn của nền tảng ảo hóa. Không thể tăng CPU, RAM hoặc băng thông vô hạn.
- Cấu hình lớn thường có chi phí tăng theo bậc; một máy rất lớn có thể đắt hơn nhiều máy phổ thông có tổng năng lực tương đương.
- Máy đơn vẫn có thể là điểm lỗi đơn. Nếu phần cứng, hệ điều hành hoặc tiến trình chính dừng, toàn dịch vụ có thể bị ảnh hưởng.
- Thay đổi cấu hình đôi khi cần khởi động lại, di chuyển workload hoặc bảo trì.
- Nhiều lõi hơn không giúp nhiều nếu ứng dụng tuần tự, bị khóa hoặc chờ một tài nguyên dùng chung.
- Máy nhiều socket có thể có kiến trúc NUMA. Truy cập bộ nhớ ở node xa, tranh chấp băng thông bộ nhớ hoặc đặt luồng không hợp lý có thể làm hiệu năng kém hơn dự kiến.

Scale up phù hợp khi nút thắt là tài nguyên cục bộ có thể nâng cấp, ứng dụng khó phân tán hoặc chi phí phối hợp giữa các nút lớn hơn lợi ích của việc thêm máy. Nó cũng là bước hữu ích để trì hoãn việc phân tán một hệ thống còn nhỏ, miễn là vẫn có kế hoạch xử lý điểm lỗi đơn.

## 3. Mở rộng theo chiều ngang (scale out)

Scale out là thêm nhiều máy hoặc nhiều instance để cùng xử lý workload. Thay vì nâng một máy từ 8 lõi lên 32 lõi, hệ thống có thể chạy bốn instance 8 lõi và phân phối yêu cầu giữa chúng.

```mermaid
flowchart TD
    C[Clients] --> LB[Load balancer]
    LB --> A[Application node 1]
    LB --> B[Application node 2]
    LB --> D[Application node 3]
    A --> DB[(Shared database)]
    B --> DB
    D --> DB
```

### Ưu điểm

- Có thể tăng năng lực theo từng bước bằng cách thêm instance khi tải tăng.
- Có thể phân bố workload qua nhiều máy hoặc nhiều miền lỗi, tăng khả năng chịu sự cố của một nút.
- Cho phép dùng các máy phổ thông và tự động mở rộng theo tải trong môi trường cloud hoặc cluster.
- Có thể phân vùng dữ liệu hoặc công việc để nhiều nút xử lý song song.

### Chi phí và thách thức

- Hệ thống cần load balancer, service discovery, health check và cơ chế phân phối yêu cầu.
- Dữ liệu hoặc trạng thái cần được chia sẻ, sao chép hoặc lưu ở dịch vụ bên ngoài. Điều này phát sinh chi phí mạng và đồng bộ.
- Các nút có thể nhìn thấy trạng thái khác nhau trong một khoảng thời gian; ứng dụng phải xác định mức nhất quán cần thiết.
- Phân phối không đều khiến một số nút quá tải trong khi nút khác còn rảnh.
- Một thành phần dùng chung như database, cache, message broker hoặc metadata service có thể trở thành nút thắt mới.
- Quan sát, triển khai, cấu hình, bảo mật và xử lý sự cố phức tạp hơn vì có nhiều instance và nhiều đường giao tiếp.

Scale out có hiệu quả nhất khi công việc có thể chia thành các phần tương đối độc lập, dữ liệu có thể phân vùng hoặc sao chép hợp lý, và chi phí phối hợp thấp so với phần công việc được thực hiện.

## 4. So sánh hai hướng mở rộng

| Tiêu chí | Scale up | Scale out |
|---|---|---|
| Cách tăng năng lực | Tăng tài nguyên của một nút | Thêm nhiều nút hoặc instance |
| Thay đổi ứng dụng | Thường ít hơn | Có thể cần thiết kế phân tán |
| Giao tiếp giữa các nút | Ít hoặc không cần cho workload chính | Tăng theo mức phân tán |
| Giới hạn chính | Trần phần cứng và khả năng song song của một máy | Phân vùng, phối hợp, mạng và tài nguyên dùng chung |
| Chịu lỗi nút | Máy lớn có thể là điểm lỗi đơn | Có thể tiếp tục nếu các nút còn lại đủ năng lực và dữ liệu an toàn |
| Mở rộng theo nhu cầu | Thường theo cấp cấu hình | Có thể thêm/bớt instance linh hoạt |
| Vận hành | Thường đơn giản hơn | Cần điều phối, quan sát và quản lý trạng thái phân tán |
| Trường hợp phù hợp | Cơ sở dữ liệu hoặc ứng dụng khó phân tán; nút thắt nằm ở máy | Web/API stateless, worker độc lập, workload có thể partition |

Hai hướng không loại trừ nhau. Một hệ thống có thể dùng máy chủ mạnh hơn cho từng node rồi thêm node khi cần. Ví dụ, mỗi worker có thể được nâng từ 4 lên 8 lõi, sau đó số worker được tăng từ 3 lên 6. Điều quan trọng là xác định nút thắt nào được giải quyết ở mỗi bước.

## 5. Giới hạn song song: định luật Amdahl

Thêm lõi hoặc thêm máy chỉ tăng tốc phần công việc có thể chạy song song. Nếu một phần của chương trình phải thực hiện tuần tự, phần đó giới hạn mức tăng tốc tổng thể.

Định luật Amdahl mô hình hóa mức tăng tốc lý tưởng khi phần `P` của workload có thể song song hóa và phần `1 - P` phải chạy tuần tự:

\[
S(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

Trong đó:

- `P` là tỷ lệ công việc có thể song song hóa, từ 0 đến 1.
- `N` là số bộ xử lý hoặc worker chạy song song.
- `S(N)` là mức tăng tốc so với chạy trên một bộ xử lý, trong mô hình lý tưởng.

Ví dụ, nếu 90% công việc có thể song song hóa (`P = 0.9`) và dùng 8 worker:

\[
S(8) = \frac{1}{0.1 + \frac{0.9}{8}} \approx 4.71
\]

Tám worker chỉ đạt mức tăng tốc khoảng 4,71 lần trong mô hình này. Khi số worker tiến tới vô hạn, giới hạn tăng tốc là:

\[
S_{max} = \frac{1}{1-P}
\]

Với `P = 0.9`, giới hạn lý tưởng là 10 lần. Phần tuần tự chiếm 10% khiến hệ thống không thể tăng tốc vô hạn chỉ bằng cách thêm worker.

Trong thực tế, kết quả thường thấp hơn vì còn có thời gian tạo tác vụ, đồng bộ, khóa, truyền dữ liệu, chuyển ngữ cảnh và tranh chấp tài nguyên. Do đó, Amdahl là mô hình để nhận diện giới hạn, không phải dự báo chính xác cho mọi workload.

## 6. Tài nguyên chia sẻ và tranh chấp

Khi nhiều worker cùng chạy, chúng thường cần dùng chung một số tài nguyên. Các tài nguyên này có thể giới hạn throughput của toàn hệ thống dù số CPU hoặc số instance tiếp tục tăng.

| Tài nguyên chia sẻ | Cơ chế giới hạn | Biểu hiện khi quá tải |
|---|---|---|
| Khóa hoặc critical section | Chỉ một hoặc một số ít worker được vào vùng bảo vệ tại một thời điểm | Worker chờ khóa, context switch tăng, throughput không tăng theo số lõi |
| Cơ sở dữ liệu dùng chung | Giới hạn CPU, IOPS, connection, transaction hoặc khả năng ghi tuần tự | Query chậm, connection pool cạn, lock wait và queue tăng |
| Bộ nhớ và cache coherence | Các lõi tranh chấp băng thông RAM hoặc cache line | Cache miss, false sharing, thời gian truy cập bộ nhớ tăng |
| Mạng và NIC | Các node chia sẻ băng thông, packet processing và hàng đợi | RTT tăng, packet drop, retransmission và throughput giảm |
| Thiết bị lưu trữ | Nhiều yêu cầu tranh chấp IOPS, băng thông hoặc hàng đợi thiết bị | I/O wait và tail latency tăng |
| Message broker | Partition, consumer group hoặc broker có năng lực hữu hạn | Consumer lag, hàng đợi tích tụ |
| Leader hoặc metadata service | Nhiều node phải hỏi cùng một điểm điều phối | Tắc nghẽn tại leader, thời gian điều phối tăng |
| Cache hoặc bộ đếm toàn cục | Truy cập ghi tập trung và đồng bộ invalidation | Hot key, lock contention, nhiều lần truy cập mạng |

### Ví dụ: khóa toàn cục

Giả sử 16 worker cùng xử lý yêu cầu nhưng mỗi yêu cầu đều phải lấy một khóa toàn cục để cập nhật bộ đếm. Nếu phần cập nhật dưới khóa chiếm phần lớn thời gian, các worker sẽ xếp hàng chờ nhau. Tăng worker từ 16 lên 32 có thể làm hàng đợi khóa dài hơn mà throughput gần như không đổi.

```mermaid
flowchart TD
    W1[Worker 1] --> L[Global lock]
    W2[Worker 2] --> L
    W3[Worker 3] --> L
    WN[Worker N] --> L
    L --> C[Shared counter]
```

Các cách giảm tranh chấp có thể gồm gom nhiều cập nhật thành một lần (*batching*), dùng bộ đếm cục bộ rồi tổng hợp theo chu kỳ, phân vùng khóa theo key, giảm thời gian giữ khóa hoặc thiết kế dữ liệu bất biến để giảm nhu cầu ghi chung. Mỗi cách có đánh đổi về độ chính xác tức thời, bộ nhớ, độ trễ và độ phức tạp.

## 7. Kiến trúc chia sẻ dữ liệu khi scale out

Scale out ứng dụng thường dẫn đến câu hỏi: các node chia sẻ hoặc sở hữu dữ liệu như thế nào? Có một số mẫu kiến trúc phổ biến.

### Shared-everything

Nhiều worker cùng truy cập bộ nhớ hoặc lưu trữ dùng chung. Mô hình này đơn giản hóa việc nhìn thấy dữ liệu chung nhưng dễ phát sinh tranh chấp khóa, cache coherence, băng thông và điểm nghẽn ở storage.

### Shared-disk

Nhiều node xử lý riêng nhưng cùng truy cập một hệ thống lưu trữ. Nó có thể giúp chuyển workload giữa node, song cần cơ chế khóa, quản lý quyền ghi và nhất quán cache để tránh nhiều node cập nhật cùng dữ liệu không an toàn.

### Shared-nothing

Mỗi node sở hữu CPU, bộ nhớ và phần dữ liệu riêng; dữ liệu được chia theo shard hoặc partition. Mô hình này giảm tranh chấp tài nguyên cục bộ, nhưng yêu cầu định tuyến đúng node, xử lý truy vấn liên shard, sao chép dữ liệu và phục hồi khi node lỗi.

| Mẫu | Dữ liệu | Điểm mạnh | Giới hạn nổi bật |
|---|---|---|---|
| Shared-everything | Bộ nhớ/lưu trữ được nhiều worker cùng dùng | Dễ chia sẻ trạng thái | Tranh chấp và đồng bộ tài nguyên chung |
| Shared-disk | Node riêng, storage chung | Tách compute khỏi storage | Storage và khóa chung có thể thành nút thắt |
| Shared-nothing | Mỗi node sở hữu partition riêng | Có thể tăng năng lực theo số partition | Phân vùng, rebalance và giao dịch liên partition phức tạp |

Không có mẫu nào luôn tốt hơn. Một hệ thống có thể kết hợp: ứng dụng stateless scale out, cache phân tán, database chia shard và mỗi shard dùng sao chép leader-follower.

## 8. Phân vùng dữ liệu, nhân bản và tải không đồng đều

**Sharding** chia dữ liệu thành nhiều phần để các node khác nhau chịu trách nhiệm cho các partition khác nhau. Nếu dữ liệu và yêu cầu được phân phối đều, nhiều node có thể xử lý song song.

Ví dụ, hệ thống lưu hồ sơ người dùng có thể định tuyến theo `hash(user_id) mod N`. Mỗi shard lưu một phần người dùng. Khi số shard thay đổi, cách định tuyến đơn giản có thể khiến nhiều khóa phải di chuyển; consistent hashing hoặc thuật toán phân vùng có virtual node có thể giảm lượng dữ liệu phải chuyển, nhưng vẫn cần quy trình rebalance.

Phân vùng không đều (*data skew*) tạo ra **hot shard**. Ví dụ, một tài khoản nổi tiếng nhận phần lớn yêu cầu, hoặc một tenant lớn chiếm nhiều dữ liệu hơn các tenant khác. Dù tổng số node tăng, shard nóng vẫn giới hạn throughput. Cần đo tải theo partition, không chỉ nhìn CPU trung bình toàn cụm.

**Replication** tạo nhiều bản sao của dữ liệu để tăng khả năng đọc, độ bền hoặc tính sẵn sàng. Replication có thể làm tăng năng lực đọc nếu các bản sao được dùng hợp lý, nhưng ghi thường cần phối hợp giữa leader và follower, hoặc một giao thức đồng thuận. Sao chép cũng tiêu tốn mạng, CPU và I/O; replication lag có thể khiến đọc từ replica trả dữ liệu cũ.

| Kỹ thuật | Mục tiêu chính | Chi phí cần tính |
|---|---|---|
| Sharding | Chia tải và dung lượng dữ liệu | Định tuyến, rebalance, truy vấn/giao dịch liên shard |
| Replication | Dự phòng, tăng khả năng đọc và độ bền | Mạng, lưu trữ, đồng bộ và độ trễ nhất quán |
| Caching | Giảm truy cập tài nguyên gốc | Cache invalidation, stale data, memory footprint |
| Partitioning queue | Chia công việc cho consumer | Thứ tự theo partition, hot key, rebalance consumer |

## 9. Hàng đợi, độ bão hòa và định luật Little

Khi tốc độ yêu cầu đến gần hoặc vượt năng lực xử lý, yêu cầu bắt đầu tích tụ trong hàng đợi. Nếu không có giới hạn, hàng đợi có thể chiếm hết bộ nhớ và làm độ trễ tăng không kiểm soát.

Định luật Little mô tả quan hệ giữa số công việc trung bình trong hệ thống, tốc độ đến và thời gian ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- `L` là số yêu cầu trung bình đang ở trong hệ thống (đang chờ hoặc đang xử lý).
- `λ` là throughput trung bình, với điều kiện hệ thống ổn định.
- `W` là thời gian trung bình một yêu cầu ở trong hệ thống.

Ví dụ, nếu hệ thống xử lý trung bình 200 yêu cầu mỗi giây và mỗi yêu cầu mất trung bình 0,25 giây trong hệ thống:

\[
L = 200 \times 0.25 = 50
\]

Trung bình có khoảng 50 yêu cầu đang chờ hoặc được xử lý. Nếu thời gian chờ tăng lên 1 giây trong khi throughput vẫn là 200 yêu cầu/giây, số yêu cầu trong hệ thống tăng lên khoảng 200.

Với một hàng đợi M/M/1 lý tưởng, thời gian trong hệ thống là:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

`μ` là tốc độ phục vụ trung bình và `λ` là tốc độ đến trung bình. Khi `λ` tiến gần `μ`, thời gian chờ tăng nhanh. Đây là mô hình đơn giản với giả định đến và phục vụ theo phân bố mũ, một server và hàng đợi ổn định; hệ thống thực tế có nhiều worker và phân bố khác có công thức riêng. Dù vậy, nó minh họa vì sao chạy gần 100% utilization thường làm tail latency tăng mạnh.

Các biện pháp bảo vệ thường dùng:

- **Backpressure:** làm chậm hoặc từ chối nguồn gửi khi hàng đợi hoặc consumer đã quá tải.
- **Bounded queue:** giới hạn kích thước hàng đợi để tránh tiêu thụ bộ nhớ vô hạn.
- **Load shedding:** loại bỏ công việc ít quan trọng hoặc đã quá hạn để bảo vệ phần cốt lõi.
- **Admission control:** chỉ nhận yêu cầu khi còn đủ năng lực và ngân sách tài nguyên.
- **Bulkhead:** tách pool hoặc hàng đợi theo nhóm công việc để một workload không chiếm hết tài nguyên của workload khác.

Thêm worker chỉ có ích khi worker mới có thể lấy công việc và tài nguyên phía sau còn năng lực. Nếu hàng đợi đang chờ database đã bão hòa, thêm worker ứng dụng có thể làm số kết nối và truy vấn đồng thời tăng, khiến database chậm hơn.

## 10. Mô hình năng lực và ví dụ tính nút thắt

Một cách đơn giản để ước lượng throughput cực đại là xét năng lực của từng tầng và lượng tài nguyên mỗi yêu cầu tiêu thụ. Nếu mọi yêu cầu đều đi qua ứng dụng, database và mạng, throughput bị giới hạn bởi tầng có năng lực tương đương thấp nhất.

Giả sử:

- Một instance ứng dụng xử lý tối đa 1.000 request/giây.
- Database xử lý tối đa 1.500 thao tác truy vấn/giây.
- Trung bình mỗi request cần 2 thao tác truy vấn database.
- Bỏ qua các giới hạn khác để minh họa.

Năng lực database quy đổi sang request/giây là:

\[
C_{DB} = \frac{1500\ queries/s}{2\ queries/request} = 750\ requests/s
\]

Với một instance ứng dụng, giới hạn tổng là:

\[
C = \min(1000, 750) = 750\ requests/s
\]

Nếu thêm hai instance ứng dụng nữa, tổng năng lực ứng dụng lý thuyết tăng lên 3.000 request/giây, nhưng database vẫn chỉ xử lý được tương đương 750 request/giây. Scale out tầng ứng dụng không làm tăng throughput tổng nếu database vẫn là nút thắt.

Nếu nâng database lên 3.000 query/giây, năng lực quy đổi của database thành 1.500 request/giây. Khi đó, giới hạn mới là:

\[
C = \min(3000, 1500) = 1500\ requests/s
\]

Hệ thống tăng throughput từ 750 lên 1.500 request/giây trong mô hình này. Nếu sau đó cache giảm số truy vấn trung bình trên mỗi request, hoặc sharding tăng năng lực ghi, giới hạn có thể dịch chuyển sang CPU ứng dụng, mạng hoặc một tài nguyên khác.

Mô hình tổng quát hơn:

\[
C_{system} \leq \min_i \left(\frac{C_i}{d_i}\right)
\]

Trong đó `C_i` là năng lực phục vụ của tài nguyên `i` theo đơn vị riêng, `d_i` là lượng tài nguyên đó mà một request tiêu thụ. Đây là ước lượng đơn giản; trong thực tế có thể có workload khác nhau, cache hit, request fan-out, contention và giới hạn theo từng partition.

## 11. Cách chọn chiến lược mở rộng

Một quy trình thực tế có thể đi theo thứ tự sau:

1. **Xác định mục tiêu.** Đặt ngưỡng throughput, p95/p99 latency, error rate, thời gian phục hồi và chi phí.
2. **Đo baseline.** Dùng workload đại diện, cùng dữ liệu và cấu hình gần môi trường thật. Ghi nhận CPU, RAM, GC, I/O, mạng, hàng đợi, pool và database.
3. **Tìm nút thắt.** Xác định tài nguyên nào bão hòa hoặc nơi thời gian chờ tích tụ. Đừng kết luận chỉ từ CPU trung bình.
4. **Thử scale up nếu nút thắt cục bộ.** Ví dụ tăng RAM khi working set vượt bộ nhớ, nâng IOPS khi storage là giới hạn hoặc tăng CPU khi workload thực sự tính toán.
5. **Thử scale out nếu workload có thể chia.** Kiểm tra statelessness, phân vùng dữ liệu, phân phối tải và chi phí đồng bộ.
6. **Kiểm tra tài nguyên dùng chung.** Đo database, cache, broker, network, leader, khóa và connection pool sau khi tăng số node.
7. **Kiểm thử lỗi và tải đuôi.** Mô phỏng node mất, shard nóng, replica chậm, mạng trễ và hàng đợi đầy.
8. **So sánh chi phí.** Tính chi phí mỗi request thành công, chi phí dự phòng và chi phí vận hành trước khi chọn cấu hình.

Một số dấu hiệu giúp định hướng:

| Dấu hiệu quan sát | Khả năng cần kiểm tra | Hướng thử nghiệm |
|---|---|---|
| CPU cao, workload song song tốt, DB còn dư | Năng lực tính toán ứng dụng | Tăng CPU hoặc thêm app instance |
| RAM thiếu, paging hoặc cache miss nhiều | Working set vượt bộ nhớ | Tăng RAM, cải thiện locality hoặc cache |
| CPU thấp nhưng latency cao, DB pool đầy | Chờ database hoặc khóa | Phân tích query, connection pool và lock wait |
| Một shard nóng, node khác rảnh | Phân phối dữ liệu không đều | Rebalance, chia hot key hoặc tách tenant |
| Network throughput gần giới hạn, retransmission cao | Băng thông hoặc đường truyền | Giảm dữ liệu truyền, nén hợp lý hoặc tăng năng lực mạng |
| Queue tăng liên tục dù thêm worker | Tầng downstream đã bão hòa | Backpressure, admission control hoặc tăng năng lực downstream |

## 12. Đo kiểm mở rộng và tránh kết luận sai

Một thử nghiệm mở rộng tốt thay đổi từng yếu tố có chủ đích và so sánh trên cùng workload. Cần phân biệt:

- **Load test:** đo hành vi ở tải dự kiến.
- **Stress test:** tăng tải vượt ngưỡng để tìm điểm bão hòa và cách hệ thống suy giảm.
- **Soak test:** giữ tải trong thời gian dài để phát hiện rò rỉ bộ nhớ, tích tụ hàng đợi hoặc suy giảm dần.
- **Scale test:** tăng số worker hoặc node theo từng bước để xem throughput và latency thay đổi ra sao.
- **Failure test:** làm hỏng một node hoặc đường truyền trong môi trường kiểm soát để đánh giá khả năng tiếp tục và phục hồi.

Khi tăng số node từ 1 lên 2, 4, 8, nên ghi nhận throughput, p50/p95/p99 latency, CPU mỗi node, utilization của tài nguyên chia sẻ, số yêu cầu đang chờ, replication lag và chi phí. Nếu throughput không tăng nhưng utilization database hoặc network tăng, đó là dấu hiệu nút thắt đã chuyển sang tầng dùng chung.

Tránh một số sai lầm phổ biến:

- Dùng dữ liệu thử quá nhỏ khiến toàn bộ working set nằm trong cache, trong khi production thường truy cập lưu trữ.
- Chỉ đo throughput trung bình mà bỏ qua p99 latency và error rate.
- Dùng client tạo tải không đủ nhanh, khiến kết quả phản ánh giới hạn máy phát tải thay vì hệ thống được thử.
- Thay đồng thời số worker, kích thước cache và cấu hình database, khiến không xác định được yếu tố nào tạo khác biệt.
- Không chờ hệ thống ổn định sau khi thay đổi số node hoặc cache warm-up.
- Không tính chi phí đồng bộ, dữ liệu nhân bản, lưu trữ và vận hành vào kết quả scale out.

## 13. Tự kiểm tra

**Tình huống 1:** Một ứng dụng đơn nút có CPU 95%, workload chủ yếu là tính toán độc lập và bộ nhớ còn đủ. Nên thử hướng mở rộng nào trước?

Có thể thử tăng năng lực CPU theo chiều dọc hoặc thêm instance theo chiều ngang nếu các yêu cầu độc lập và có thể phân phối. Cần đo phần tuần tự và overhead trước khi dự đoán mức tăng tốc.

**Tình huống 2:** Sau khi tăng số application instance từ 2 lên 8, throughput gần như không đổi và database CPU luôn 100%. Vì sao?

Database có thể là tài nguyên chia sẻ đang giới hạn toàn hệ thống. Thêm application instance chỉ tăng số client cạnh tranh với database. Cần tối ưu truy vấn, giảm số lần truy cập, cache, phân vùng hoặc tăng năng lực database.

**Tình huống 3:** Một chương trình có 80% công việc song song hóa. Theo định luật Amdahl, giới hạn tăng tốc lý tưởng khi số worker tiến tới vô hạn là bao nhiêu?

Với `P = 0.8`, giới hạn là `1 / (1 - 0.8) = 5` lần. Phần tuần tự 20% giới hạn tốc độ tổng thể.

**Tình huống 4:** Hệ thống có 5 node và dùng quorum đa số. Một phân vùng mạng tạo nhóm 3 node và nhóm 2 node. Nhóm nào có thể tiếp tục commit theo giao thức quorum?

Nhóm 3 node có thể đạt quorum đa số; nhóm 2 node không đủ quorum để commit. Điều này giúp tránh hai lịch sử ghi mới mâu thuẫn.

**Tình huống 5:** Một cụm scale out có CPU thấp nhưng p99 latency cao và hàng đợi database tăng. Có nên thêm worker ứng dụng ngay không?

Không nên quyết định chỉ từ CPU ứng dụng. Cần đo database, lock wait, connection pool và thời gian chờ. Thêm worker có thể làm tăng cạnh tranh tại database và khiến độ trễ xấu hơn.

**Tình huống 6:** Một shard nhận 70% lưu lượng trong khi các shard khác gần như rảnh. Tăng tổng số shard có chắc làm hệ thống nhanh hơn không?

Không. Nếu hot key hoặc tenant lớn vẫn nằm trong cùng shard, shard đó vẫn là nút thắt. Cần phân tích skew, chia lại dữ liệu hoặc tách workload nóng theo cách giữ được ngữ nghĩa truy cập.

## Kết luận

Scale up tăng năng lực của một nút và thường giữ kiến trúc đơn giản; scale out thêm nút để chia tải và mở rộng linh hoạt hơn nhưng đòi hỏi phân phối dữ liệu, phối hợp và vận hành phân tán. Cả hai đều bị giới hạn bởi phần tuần tự và tài nguyên chia sẻ như database, khóa, mạng, lưu trữ hoặc leader. Amdahl giúp ước lượng giới hạn song song; định luật Little và mô hình hàng đợi giải thích sự tích tụ yêu cầu khi tải tiến gần năng lực phục vụ. Chỉ số throughput, latency phân vị, utilization và chi phí cần được đo cùng nhau để xác định nút thắt thật trước khi chọn cách mở rộng.
