# Ghi điều kiện tải khi kết luận khả năng chịu lỗi

Một kết quả kiểm thử độ tin cậy chỉ có ý nghĩa trong điều kiện tải và môi trường đã được ghi nhận. Câu “dịch vụ vẫn hoạt động khi một node bị lỗi” chưa đủ để chứng minh khả năng chịu lỗi nếu không biết dịch vụ đang nhận bao nhiêu yêu cầu, loại giao dịch nào chiếm phần lớn lưu lượng, tải có ổn định hay đang tăng, dữ liệu có nóng hay không và các phụ thuộc đang ở trạng thái nào.

Tải tạo ra áp lực lên CPU, bộ nhớ, kết nối, hàng đợi, khóa dữ liệu và dịch vụ phụ thuộc. Cùng một lỗi có thể không gây ảnh hưởng ở tải thấp nhưng làm hệ thống mất khả năng phục vụ khi gần bão hòa. Ngược lại, một bài thử được mô tả là chạy ở mức tải cao nhưng bộ phát tải không tạo đủ yêu cầu thì không thể dùng để kết luận về năng lực của hệ thống. Vì vậy, cần ghi điều kiện tải trước, trong và sau lỗi; xác nhận tải thực tế bằng các nguồn đo phù hợp; và giới hạn kết luận trong phạm vi điều kiện đã được kiểm chứng.

## 1. Vì sao điều kiện tải là một phần của kết luận

Khả năng chịu lỗi phụ thuộc vào trạng thái hệ thống tại thời điểm lỗi xuất hiện. Khi một node ngừng hoạt động, phần tải của node đó được chuyển sang các node còn lại. Nếu cụm đang chạy ở mức sử dụng tài nguyên thấp, các node còn lại có thể hấp thụ phần tải bổ sung. Nếu cụm đã gần giới hạn, cùng sự cố đó có thể gây hàng đợi tăng, timeout dây chuyền và suy giảm availability.

Một báo cáo chỉ ghi loại lỗi và kết quả cuối cùng sẽ thiếu bối cảnh để diễn giải. Ít nhất cần trả lời:

- Hệ thống đang phục vụ bao nhiêu yêu cầu và loại yêu cầu nào?
- Tải được tạo theo tốc độ cố định, số người dùng đồng thời hay một mô hình hỗn hợp?
- Tải có đạt mức dự kiến trong toàn bộ cửa sổ đo không?
- Dữ liệu, cache, hàng đợi và các phụ thuộc ở trạng thái nào?
- Tải được duy trì bao lâu trước khi gây lỗi và bao lâu sau khi lỗi được gỡ?
- Khi failover, phần tải của thành phần lỗi được phân phối lại như thế nào?
- Các chỉ số được đo ở phía client, gateway và SUT có nhất quán không?

Do đó, kết luận nên có phạm vi rõ ràng, ví dụ: “Trong môi trường staging với 600 yêu cầu/giây theo mô hình open-loop, cơ cấu 70% đọc và 30% ghi, sau 20 phút ổn định, dịch vụ duy trì SLO khi mất một replica.” Kết luận này có thể tái kiểm tra. Nó không tự động chứng minh dịch vụ chịu được 1.500 yêu cầu/giây, tải ghi chiếm ưu thế hoặc mất toàn bộ một vùng triển khai.

## 2. Mô tả workload bằng các chiều có thể tái lập

Workload là tập hợp đặc điểm của lưu lượng và công việc mà hệ thống phải xử lý. Không nên mô tả workload chỉ bằng một con số requests per second (RPS). Hai bài thử cùng 500 RPS có thể tạo áp lực rất khác nhau nếu một bài chủ yếu đọc cache còn bài kia thực hiện nhiều giao dịch ghi, truy vấn join hoặc gọi nhiều phụ thuộc.

Một mô tả workload nên bao gồm các chiều sau:

| Chiều | Nội dung cần ghi | Ví dụ |
|---|---|---|
| Tốc độ đến | Target rate và achieved rate theo thời gian | 500 yêu cầu/giây |
| Mô hình tải | Open-loop, closed-loop hoặc hỗn hợp | Open-loop với tốc độ đến cố định |
| Đồng thời | Số virtual user, worker, connection hoặc request in-flight | 300 phiên đồng thời |
| Cơ cấu giao dịch | Tỷ lệ từng loại nghiệp vụ | 70% đọc, 20% tạo, 10% cập nhật |
| Kích thước | Payload, response và phân bố kích thước | 2 KB trung vị, 50 KB ở p99 |
| Dữ liệu | Số lượng bản ghi, phân bố khóa và tỷ lệ cache hit | 10 triệu bản ghi, 5% khóa nóng |
| Nhịp tải | Ramp-up, steady state, burst, ramp-down | Tăng tải 5 phút, giữ 30 phút |
| Phụ thuộc | Tốc độ gọi, độ trễ và giới hạn của từng phụ thuộc | Database, payment API, message broker |
| Thời lượng | Warm-up, cửa sổ đo và thời gian phục hồi | Warm-up 10 phút, đo 30 phút |
| Vị trí phát tải | Số generator, vùng mạng và giới hạn tài nguyên | Hai generator cùng vùng với gateway |

Các con số trên chỉ là ví dụ. Khi lập kịch bản thật, chọn giá trị dựa trên lưu lượng dự kiến, dữ liệu sản xuất đã được làm sạch hoặc yêu cầu nghiệp vụ. Nếu chưa có số liệu vận hành, ghi rõ giả định và xem bài thử là bước khảo sát để xây dựng workload, không trình bày giả định như tải thực tế.

### Phân biệt mô hình open-loop và closed-loop

Với **open-loop**, bộ phát tải cố gắng gửi yêu cầu theo lịch đến độc lập với thời gian phản hồi của SUT. Mô hình này phù hợp khi cần mô phỏng tốc độ yêu cầu đến từ bên ngoài, kể cả khi dịch vụ bắt đầu chậm. Khi SUT chậm, số yêu cầu đang chờ có thể tăng; đó chính là một phần hành vi cần đo.

Với **closed-loop**, mỗi virtual user thường gửi yêu cầu tiếp theo sau khi yêu cầu trước hoàn tất hoặc sau một khoảng nghĩ (think time). Khi SUT chậm, tốc độ gửi tự giảm. Mô hình này có thể đại diện cho người dùng tương tác theo phiên, nhưng có nguy cơ che khuất mức suy giảm nếu chỉ báo cáo throughput hoàn tất.

Hai mô hình trả lời câu hỏi khác nhau. Hãy chọn theo hành vi nguồn tải thực tế và ghi rõ mô hình trong báo cáo. Nếu kết hợp cả hai, ghi riêng tỷ trọng và cấu hình của từng nhóm.

### Tốc độ yêu cầu, độ đồng thời và thời gian phản hồi

Trong trạng thái ổn định, định luật Little cung cấp một phép kiểm tra hợp lý giữa số yêu cầu đang xử lý, tốc độ đến và thời gian lưu trú:

\[
L = \lambda W
\]

Trong đó \(L\) là số yêu cầu trung bình đang ở trong hệ thống, \(\lambda\) là tốc độ đến trung bình và \(W\) là thời gian trung bình một yêu cầu ở trong hệ thống. Ví dụ, với 500 yêu cầu/giây và thời gian phản hồi trung bình 0,2 giây, số yêu cầu đang xử lý trung bình xấp xỉ 100.

Đây là quan hệ trung bình trong điều kiện ổn định, không phải công thức dự báo p99 hoặc giới hạn concurrency an toàn. Khi hàng đợi tăng liên tục hoặc hệ thống chưa ổn định, không nên dùng phép tính này để suy ra năng lực tối đa.

## 3. Xác định tải đại diện và tải biên

Tải đại diện (representative workload) mô tả các luồng công việc thường gặp và những trường hợp có ý nghĩa với người dùng. Tải biên (edge workload) kiểm tra các điều kiện ít thường xuyên nhưng có thể tạo áp lực lớn hoặc làm lộ lỗi.

Có thể phân nhóm kịch bản:

- **Normal load:** mức tải thường gặp, dùng để xác định baseline.
- **Peak load:** mức tải cao có thể dự kiến trong vận hành.
- **Burst load:** lưu lượng tăng nhanh trong thời gian ngắn, chẳng hạn sau một thông báo hoặc một tác vụ đồng bộ.
- **Sustained high load:** tải cao được duy trì đủ lâu để quan sát tích tụ tài nguyên và suy giảm.
- **Overload:** tải vượt năng lực xử lý để kiểm tra backpressure, rate limit, admission control và graceful degradation.
- **Skewed workload:** tải tập trung vào một tenant, partition, khóa nóng hoặc nhóm dữ liệu.
- **Dependency-heavy workload:** tỷ lệ giao dịch gọi phụ thuộc cao, dùng để kiểm tra timeout, retry và giới hạn kết nối.

Không nhất thiết chạy mọi nhóm trong mỗi lần kiểm thử. Hãy chọn dựa trên rủi ro, sau đó nêu rõ nhóm nào đã được kiểm tra và nhóm nào nằm ngoài phạm vi.

Một workload đại diện cần giữ được phân bố chứ không chỉ giữ giá trị trung bình. Ví dụ, kích thước payload trung bình 2 KB có thể che khuất một nhóm nhỏ request 1 MB. Tương tự, tỷ lệ cache hit trung bình 90% không thể hiện một partition nóng có cache hit thấp. Ghi phân vị hoặc histogram cho kích thước, độ trễ, số bản ghi và phân bố khóa khi những đặc điểm đó ảnh hưởng đến hành vi.

## 4. Ghi nhận trạng thái môi trường trước khi tạo tải

Cùng một workload có thể cho kết quả khác nhau khi cấu hình hoặc trạng thái môi trường thay đổi. Trước mỗi lượt chạy, ghi lại thông tin đủ để so sánh và tái lập:

- Phiên bản ứng dụng, build ID, cấu hình runtime và feature flag.
- Số node, loại máy, CPU, bộ nhớ, giới hạn container và autoscaling policy.
- Topology, vùng triển khai, cân bằng tải, service discovery và network path.
- Phiên bản database, schema, kích thước dữ liệu, replica và trạng thái replication.
- Cache lạnh hay ấm, tỷ lệ cache hit và cách chuẩn bị cache.
- Số lượng consumer, partition, queue depth và cấu hình retry.
- Trạng thái phụ thuộc, giới hạn rate, quota và độ trễ nền.
- Vị trí, số lượng và tài nguyên của load generator.
- Tác vụ nền, lịch backup, compaction, batch job hoặc hoạt động bảo trì đang chạy.

Phân biệt trạng thái **cold start** và **steady state**. Một bài thử bắt đầu ngay sau khi triển khai có thể đo thời gian khởi động, tải cache và biên dịch JIT. Nếu mục tiêu là đánh giá khả năng chịu lỗi trong vận hành ổn định, cần có giai đoạn warm-up và tiêu chí xác định hệ thống đã ổn định. Nếu cold start là rủi ro cần kiểm tra, hãy tạo một kịch bản riêng và báo cáo riêng.

Dữ liệu thử cũng là một phần của môi trường. Ghi số lượng bản ghi, phân bố kích thước, mức độ trùng lặp, tỷ lệ dữ liệu nóng và cách tạo dữ liệu. Dùng cùng một snapshot hoặc quy trình sinh dữ liệu có seed cố định khi cần so sánh giữa các lần chạy. Nếu dữ liệu thay đổi đáng kể giữa hai lần, không nên quy toàn bộ khác biệt hiệu năng cho thay đổi phần mềm.

## 5. Thiết lập baseline và xác nhận hệ thống ổn định

Baseline là phép đo tham chiếu khi hệ thống chưa chịu lỗi được tiêm và đang chạy workload đã chọn. Baseline giúp phân biệt tác động của fault với dao động vốn có của môi trường.

Một quy trình cơ bản:

1. Xác minh cấu hình, dữ liệu, phụ thuộc và generator.
2. Khởi động workload ở mức thấp để kiểm tra đường đi và tính đúng của giao dịch.
3. Tăng dần đến target rate theo ramp-up đã định.
4. Chờ hệ thống ổn định qua warm-up.
5. Ghi cửa sổ baseline đủ dài và lưu các chỉ số ở độ phân giải phù hợp.
6. Xác nhận achieved rate, cơ cấu giao dịch và tỷ lệ lỗi nằm trong biên chấp nhận.
7. Chỉ bắt đầu fault injection khi các điều kiện đầu vào đã đạt.

Các chỉ số tối thiểu nên có:

| Nhóm | Chỉ số |
|---|---|
| Lưu lượng | Offered/attempted rate, accepted rate, completed throughput, in-flight requests |
| Trải nghiệm | Latency p50, p95, p99, timeout và tỷ lệ lỗi theo loại |
| Tài nguyên | CPU, memory, heap, GC, disk I/O, network, connection pool |
| Hàng đợi | Queue depth, thời gian chờ, tốc độ enqueue/dequeue, consumer lag |
| Phụ thuộc | Latency, lỗi, timeout, retry, connection usage và quota |
| Nghiệp vụ | Giao dịch thành công, bị từ chối, trùng, chưa rõ kết quả và sai lệch dữ liệu |

Không chỉ ghi trung bình. Trung bình có thể che khuất một nhóm request có độ trễ rất cao. Dùng phân vị và histogram để đánh giá phân bố. Ghi cả lỗi ở phía client và phía server để phân biệt yêu cầu chưa đến hệ thống với yêu cầu đã được xử lý nhưng phản hồi bị mất.

### Điều kiện xác nhận steady state

Có thể định nghĩa steady state bằng các điều kiện như achieved rate nằm trong biên mục tiêu, latency không có xu hướng tăng liên tục, queue depth không tăng đều, tài nguyên không tiến dần tới giới hạn và tỷ lệ lỗi nền nằm trong ngưỡng. Các điều kiện phải được chọn theo kiến trúc và mục tiêu thử nghiệm.

Không nên chỉ dựa vào một khoảng thời gian cố định. Một hệ thống có thể cần lâu hơn để làm ấm cache hoặc xử lý backlog. Nếu đến hết warm-up mà hệ thống chưa ổn định, ghi rõ trạng thái và điều tra nguyên nhân trước khi bắt đầu phép đo chính.

## 6. Xác nhận tải thực tế từ nhiều nguồn

Target rate là tốc độ được cấu hình. Offered rate là tốc độ yêu cầu được tạo hoặc đưa vào lịch gửi. Achieved rate mô tả tốc độ generator thực sự gửi. Accepted rate là tốc độ điểm vào hoặc SUT chấp nhận. Completed throughput là tốc độ giao dịch hoàn tất. Các đại lượng này có thể khác nhau và phải được đặt tên rõ trong báo cáo.

Ví dụ: generator được cấu hình 800 RPS, thực tế gửi 790 RPS, gateway nhận 785 RPS và SUT hoàn tất 610 RPS trong khi queue depth tăng. Khi đó, không thể mô tả hệ thống là đã hoàn tất 800 RPS. Chênh lệch có thể phản ánh giới hạn xử lý, lỗi mạng, timeout hoặc yêu cầu còn đang chờ; cần dùng các tín hiệu khác để xác định.

Đối chiếu tối thiểu ba góc nhìn:

- **Generator:** số yêu cầu được lập lịch, gửi, timeout, hoàn tất và tài nguyên máy phát.
- **Gateway/edge:** số yêu cầu thực sự đến điểm vào, mã phản hồi, thời gian xử lý và số kết nối.
- **SUT và phụ thuộc:** số yêu cầu được xử lý, queue depth, lỗi nội bộ, connection usage và giao dịch nghiệp vụ.

Đồng bộ thời gian giữa các nguồn và gắn run ID/correlation ID cho yêu cầu mẫu. Nếu số liệu chênh lệch, ghi lại phần chênh lệch và điều tra trước khi kết luận. Không dùng số yêu cầu đã lên lịch làm bằng chứng rằng SUT đã nhận đủ tải.

### Tránh coordinated omission

Trong một số công cụ closed-loop, khi SUT phản hồi chậm, generator gửi ít yêu cầu hơn. Các yêu cầu đáng lẽ đến trong lúc hệ thống bị chậm không được tạo ra, khiến histogram latency có thể trông tốt hơn trải nghiệm dưới một nguồn tải đến độc lập. Hiện tượng này thường được gọi là coordinated omission.

Để hạn chế diễn giải sai:

- Chọn mô hình tải phù hợp với hành vi nguồn yêu cầu.
- Nếu cần mô phỏng tốc độ đến cố định, dùng open-loop hoặc chế độ phát có lịch độc lập.
- Ghi latency từ thời điểm yêu cầu dự kiến đến, nếu công cụ hỗ trợ, cùng latency thực tế từ lúc gửi.
- Báo cáo target, achieved và completed rate riêng.
- Ghi rõ công cụ có bù khoảng thời gian không tạo yêu cầu hay không.

Không có một mô hình duy nhất phù hợp cho mọi dịch vụ. Hãy ghi rõ cách công cụ đo latency và giới hạn của phép đo.

## 7. Thiết kế workload cho từng loại kiểm thử độ tin cậy

Mỗi loại kiểm thử cần workload và cửa sổ đo khác nhau. Điều kiện tải phải phù hợp với giả thuyết đang kiểm tra.

| Loại kiểm thử | Cách thiết lập tải | Điều cần xác minh |
|---|---|---|
| Soak test | Giữ workload đại diện ở mức ổn định trong thời gian dài | Tài nguyên, hàng đợi và độ trễ không suy giảm theo thời gian |
| Fault injection | Giữ tải ổn định trước và trong khi tiêm một lỗi đã chọn | Tác động của lỗi trong cùng điều kiện tải có thể so sánh |
| Dependency failure | Chọn tỷ lệ giao dịch thực sự gọi phụ thuộc | Timeout, retry và circuit breaker không khuếch đại tải |
| Overload | Tăng tải theo bậc qua điểm bão hòa | Cơ chế giới hạn và suy giảm có kiểm soát |
| Failover | Phân bố tải trên topology trước lỗi, rồi theo dõi phần tải chuyển sang node còn lại | Năng lực dự phòng, thời gian chuyển đổi và hành vi queue |
| Recovery/restore | Chạy luồng kiểm tra có kiểm soát sau phục hồi | SLI, tính đúng dữ liệu và thời gian đạt lại điều kiện phục vụ |

Với fault injection, giữ workload ổn định trong một khoảng trước khi gây lỗi để có đường cơ sở gần thời điểm thử. Khi có thể, chỉ thay đổi một yếu tố: loại lỗi hoặc mức tải. Nếu cùng lúc tăng tải và làm mất node, kết quả có thể hữu ích để kiểm tra tình huống kết hợp, nhưng khó quy nguyên nhân. Nên chạy từng yếu tố riêng trước, rồi mới thử kết hợp khi mục tiêu yêu cầu.

Với failover, cần ghi tải trước và sau chuyển đổi. Nếu một node trong cụm N node nhận phần tải tương đối đồng đều, khi node đó mất, phần tải còn lại phải hấp thụ thêm. Tuy nhiên, không nên mặc định phân bố hoàn toàn đều: session affinity, shard, partition, cache locality và routing policy có thể làm tải dồn vào một số node. Đo theo node và theo partition để biết phần tải thực tế được phân phối ra sao.

Với soak test, ghi tải và dữ liệu qua từng chu kỳ tác vụ nền. Một bài chạy dài nhưng không bao phủ giờ backup, compaction, rotation hoặc tác vụ định kỳ có thể bỏ lỡ rủi ro quan trọng. Chọn thời lượng theo chu kỳ vận hành và giả thuyết cần kiểm tra.

## 8. Ghi điều kiện tải khi kiểm tra failover và năng lực dự phòng

Năng lực dự phòng là khả năng các thành phần còn lại xử lý phần công việc sau khi một thành phần lỗi. Việc đếm số replica không đủ để chứng minh năng lực này. Cần biết tải hiện tại, năng lực an toàn của từng node và phân bố sau chuyển đổi.

Trước thử nghiệm, xác định:

- Tổng tải và phân bố tải theo node, zone, shard hoặc partition.
- Mức sử dụng CPU, memory, connection và queue của từng thành phần.
- Năng lực xử lý an toàn đã được đo trong điều kiện tương đương.
- Chính sách định tuyến, sticky session, replica promotion và autoscaling.
- Các giới hạn phụ thuộc dùng chung như database connection, API quota và network bandwidth.
- Tải nền không thuộc generator nhưng vẫn cạnh tranh tài nguyên.

Trong và sau failover, ghi thời điểm node lỗi, thời điểm phát hiện, thời điểm ngừng nhận tải, thời điểm chuyển lưu lượng và thời điểm SLI trở lại ngưỡng. Đồng thời theo dõi tải trên từng node còn lại, số kết nối, queue depth, retry và lỗi. Nếu node dự phòng hoạt động nhưng tài nguyên nhanh chóng bão hòa, failover có thể hoàn tất ở lớp định tuyến nhưng không đạt mục tiêu phục vụ.

Một tiêu chí đạt có thể yêu cầu: workload mục tiêu tiếp tục được tạo và đến gateway; tỷ lệ thành công, latency và dữ liệu vẫn trong ngưỡng; các node còn lại không vượt giới hạn an toàn kéo dài; queue không tăng không kiểm soát; dịch vụ đạt lại điều kiện phục vụ trong RTO. Ngưỡng cụ thể phải đến từ SLO, capacity model và yêu cầu dịch vụ.

## 9. Phân biệt tải thử nghiệm và tải nền

Trong môi trường dùng chung, SUT có thể nhận thêm lưu lượng ngoài bài thử: tác vụ nền, người dùng khác, cron job, backup, đồng bộ dữ liệu hoặc các nhóm kiểm thử song song. Nếu chỉ ghi tải từ generator, nhóm có thể đánh giá thấp tổng áp lực lên hệ thống.

Cần ghi:

- Lưu lượng của bài thử theo run ID.
- Tổng ingress tại gateway hoặc load balancer.
- Tải nền theo dịch vụ, tenant hoặc nhóm nguồn nếu có thể.
- Tác vụ định kỳ chạy trong cửa sổ đo.
- Hoạt động triển khai, autoscaling hoặc bảo trì.
- Những nguồn tải không thể tách biệt và cách chúng ảnh hưởng đến độ tin cậy của kết luận.

Nếu mục tiêu là kiểm tra giới hạn riêng của SUT, nên dùng môi trường cô lập hoặc kiểm soát tải nền. Nếu mục tiêu là mô phỏng vận hành thực, giữ tải nền đại diện và ghi rõ cách đo. Không loại bỏ một đợt tăng tải nền khỏi báo cáo chỉ vì nó không do generator tạo ra; nó vẫn tác động đến điều kiện thực tế của phép thử.

## 10. Ghi workload trong manifest của bài thử

Mỗi lượt chạy nên có manifest lưu cấu hình workload, môi trường và các mốc đo. Ví dụ dưới đây minh họa các trường cần có; giá trị phải được thay bằng cấu hình thực tế.

~~~yaml
run_id: reliability-load-2026-12-10-001
scenario: single-node-failover
environment: staging
sut:
  version: build-reference
  nodes: 3
  topology: one-region-three-replicas
workload:
  model: open-loop
  target_rate_rps: 600
  achieved_rate_rps:
    average: 594
    min: 588
    max: 601
  mix:
    read: 70
    create: 20
    update: 10
  payload_bytes:
    median: 2048
    p99: 51200
  duration:
    warmup_seconds: 600
    baseline_seconds: 1200
    fault_window_seconds: 600
    recovery_seconds: 900
  data:
    records: 10000000
    hot_key_share_percent: 5
load_generators:
  count: 2
  locations:
    - load-zone-a
    - load-zone-b
observations:
  gateway_ingress_rps: 590
  completed_throughput_rps: 575
  background_load_recorded: true
fault:
  type: node-loss
  target: replica-2
  requested_at_utc: "2026-12-10T02:30:00Z"
  confirmed_at_utc: "2026-12-10T02:30:03Z"
result:
  workload_valid: true
  notes: "Illustrative values only"
~~~

Manifest nên giữ cả cấu hình dự kiến và số đo thực tế. Không ghi achieved rate như một giá trị duy nhất nếu nó biến động mạnh; lưu chuỗi thời gian hoặc histogram để thấy tải có bị tụt trong giai đoạn fault hay không. Lưu thêm phiên bản generator, tham số phân phối, seed dữ liệu và checksum cấu hình để tái lập.

Các trường có thể mở rộng tùy công cụ: latency histogram, số request in-flight, retry count, queue depth, CPU/memory của generator, gateway status code, background traffic và thời điểm autoscaling. Tránh đưa secret hoặc dữ liệu cá nhân vào manifest.

## 11. Ví dụ phân tích một kết quả failover

Giả sử một dịch vụ có ba replica và workload open-loop đặt mục tiêu 600 RPS. Sau warm-up, generator đạt trung bình 594 RPS; gateway ghi nhận 590 RPS; completed throughput là 575 RPS. Tỷ lệ giao dịch đọc/ghi là 70/30. Trong baseline, latency p95 và p99 nằm trong ngưỡng SLO, queue depth ổn định và các replica có mức sử dụng tài nguyên tương đương.

Khi một replica bị dừng:

- Generator vẫn duy trì gần 600 RPS.
- Gateway tiếp tục nhận gần mức tải baseline.
- Hai replica còn lại nhận phần lưu lượng chuyển sang.
- CPU và connection usage tăng, nhưng vẫn trong giới hạn đã định.
- Queue depth tăng ngắn rồi trở lại ổn định.
- Availability giảm trong cửa sổ chuyển đổi nhưng không vượt error budget của kịch bản.
- Các giao dịch đã xác nhận được đối chiếu và không có bản ghi trùng hoặc mất ngoài RPO.

Nếu các bằng chứng trên được xác nhận và điều kiện chấp nhận đều đạt, có thể kết luận cụm đáp ứng kịch bản mất một replica ở workload đã mô tả. Nếu generator chỉ gửi được 350 RPS trong lúc fault, dù gateway và SUT không báo lỗi, kết quả không chứng minh khả năng failover ở 600 RPS. Nếu gateway nhận đủ tải nhưng completed throughput giảm dưới ngưỡng và queue tăng kéo dài, đó là bằng chứng SUT không đáp ứng tiêu chí trong điều kiện tải này.

Ví dụ cho thấy kết luận phải dựa trên tải đã đạt và tải thực sự đi qua hệ thống, không dựa riêng vào cấu hình target.

## 12. Tiêu chí hợp lệ của workload và điều kiện dừng

Trước khi bắt đầu, xác định tiêu chí để workload được xem là hợp lệ. Ví dụ:

- Generator đã được hiệu chuẩn và còn đủ tài nguyên.
- Achieved rate nằm trong biên sai số đã định so với target trong cửa sổ đo.
- Cơ cấu giao dịch và phân bố dữ liệu đúng với cấu hình.
- Gateway ingress đối chiếu được với số yêu cầu generator gửi.
- Không có tác vụ ngoài dự kiến làm thay đổi đáng kể tải nền.
- Thời gian warm-up và baseline đủ để xác nhận steady state.
- Telemetry đủ độ phân giải và không có khoảng trống ảnh hưởng tiêu chí.
- Các fault được xác nhận có hiệu lực và được gỡ đúng quy trình.

Điều kiện dừng có thể gồm generator mất heartbeat, achieved rate tụt dưới ngưỡng, queue hoặc tài nguyên vượt giới hạn an toàn, tỷ lệ lỗi tăng quá ngưỡng, mất khả năng quan sát hoặc phát hiện dữ liệu sai lệch. Ngưỡng cần được định nghĩa trước để tránh quyết định tùy tiện khi sự cố xảy ra.

Nếu workload không hợp lệ trong một phần cửa sổ đo, hãy đánh dấu chính xác khoảng thời gian bị ảnh hưởng. Có thể một số tiêu chí vẫn đánh giá được bằng nguồn độc lập, nhưng không nên dùng khoảng tải không đạt để chứng minh mức tải mục tiêu. Nếu điều kiện ban đầu hoặc trạng thái môi trường không được xác nhận, phân loại kết quả là INCONCLUSIVE/INVALID thay vì PASS.

## 13. Báo cáo và giới hạn phạm vi kết luận

Báo cáo workload nên cho phép người khác tái lập và hiểu giới hạn của kết quả. Một báo cáo tối thiểu cần có:

1. Mục tiêu, giả thuyết và tiêu chí chấp nhận.
2. Mô hình tải, target rate, achieved rate, completed throughput và cửa sổ đo.
3. Cơ cấu giao dịch, payload, dữ liệu, phân bố khóa và số phiên đồng thời.
4. Môi trường, topology, phiên bản, cấu hình và trạng thái phụ thuộc.
5. Baseline trước fault, diễn biến trong fault và giai đoạn recovery.
6. Tải nền và các thay đổi môi trường trong cửa sổ thử.
7. Số liệu từ generator, gateway, SUT và phụ thuộc.
8. Thời điểm fault được yêu cầu, xác nhận, gỡ bỏ và phục hồi.
9. Sai lệch so với workload dự kiến, telemetry gap và giới hạn phép đo.
10. Kết quả PASS/FAIL/INCONCLUSIVE cho từng tiêu chí.

Hãy viết kết luận theo dạng điều kiện: hệ thống được kiểm tra trong môi trường nào, workload nào đã đạt, fault nào đã được xác nhận, tiêu chí nào được đáp ứng và dữ liệu nào hỗ trợ kết luận. Tránh khái quát từ một kịch bản đơn lẻ thành tuyên bố “hệ thống chịu được mọi lỗi” hoặc “hệ thống chịu được tải tối đa” khi chưa kiểm tra các trường hợp đó.

## 14. Checklist trước khi công bố kết quả

- [ ] Workload có mô tả mô hình tải, cơ cấu giao dịch, dữ liệu và thời lượng.
- [ ] Target rate, achieved rate, accepted rate và completed throughput được phân biệt.
- [ ] Load generator đã được hiệu chuẩn và được giám sát sức khỏe.
- [ ] Gateway và SUT xác nhận được tải thực sự nhận và xử lý.
- [ ] Baseline đạt steady state trước khi tiêm lỗi.
- [ ] Tải được duy trì hoặc thay đổi theo đúng thiết kế trong cửa sổ fault.
- [ ] Phân bố tải theo node, partition và phụ thuộc được ghi nhận khi có failover.
- [ ] Tải nền và thay đổi môi trường được ghi lại.
- [ ] Latency được đo với phương pháp phù hợp và có lưu ý về coordinated omission.
- [ ] Dữ liệu, queue, retry và giao dịch chưa rõ kết quả được đối chiếu.
- [ ] Các khoảng tải không hợp lệ và telemetry gap được đánh dấu.
- [ ] Kết luận chỉ áp dụng cho điều kiện tải và fault đã được xác minh.

Điều kiện tải là một phần của bằng chứng về độ tin cậy. Khi workload được mô tả đủ chi tiết, được xác nhận từ generator đến gateway và SUT, đồng thời được ghi xuyên suốt baseline, fault và recovery, nhóm có thể giải thích chính xác hệ thống đã chịu được điều gì. Một kết luận có giới hạn rõ ràng và có thể tái lập đáng tin cậy hơn một con số RPS hoặc một thông báo failover đứng riêng lẻ.
