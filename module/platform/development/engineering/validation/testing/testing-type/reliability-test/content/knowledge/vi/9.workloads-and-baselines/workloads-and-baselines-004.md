# Mô hình phát tải mở, đóng và ảnh hưởng đến kết quả quan sát

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mô hình phát tải mở (open workload) và đóng (closed workload) dựa trên cách tạo yêu cầu.
- Giải thích vì sao cùng một hệ thống có thể cho kết quả thông lượng và độ trễ khác nhau khi đổi mô hình tải.
- Nhận biết coordinated omission và sai lệch khi bộ phát tải chỉ đo thời gian của những yêu cầu đã thực sự được gửi.
- Chọn mô hình phù hợp với hành vi người dùng hoặc luồng sự kiện cần mô phỏng.
- Thiết kế workload profile, kiểm tra năng lực bộ phát tải và đọc metric để xây dựng baseline đáng tin cậy.

## 1. Mô hình workload quyết định cách tải đi vào hệ thống

Trong kiểm thử hiệu năng và độ tin cậy, workload mô tả cách hệ thống nhận công việc: yêu cầu đến với tốc độ nào, có bao nhiêu người dùng hoặc luồng đồng thời, mỗi luồng chờ bao lâu giữa các thao tác, dữ liệu đầu vào phân bố ra sao và tải thay đổi theo thời gian như thế nào.

Hai mô hình thường dùng là:

- **Open workload:** thời điểm tạo yêu cầu được điều khiển độc lập với thời gian phản hồi của hệ thống. Ví dụ, một dịch vụ nhận trung bình 300 sự kiện mỗi giây từ các producer bên ngoài; sự kiện mới vẫn đến theo lịch dù consumer đang chậm.
- **Closed workload:** số người dùng hoặc luồng làm việc đồng thời được giữ cố định. Mỗi luồng gửi yêu cầu, chờ phản hồi, thực hiện think time rồi mới gửi yêu cầu tiếp theo. Khi hệ thống chậm, các luồng đó tự động phát sinh ít yêu cầu mới hơn.

Khác biệt này ảnh hưởng trực tiếp đến điều được đo. Với open workload, tốc độ yêu cầu đến có thể vẫn giữ nguyên khi dịch vụ chậm, làm hàng đợi tăng và bộc lộ điểm quá tải. Với closed workload, độ trễ tăng khiến mỗi người dùng hoàn thành ít vòng yêu cầu hơn, vì vậy tải tự giảm. Cả hai mô hình đều hữu ích, nhưng trả lời những câu hỏi khác nhau.

## 2. Mô hình phát tải mở (open workload)

### 2.1 Cách hoạt động

Trong mô hình mở, bộ phát tải lập lịch yêu cầu theo một tốc độ hoặc phân bố thời gian đến đã định trước. Việc lập lịch không đợi yêu cầu trước hoàn thành. Nếu một yêu cầu mất 2 giây, bộ phát vẫn có thể tạo yêu cầu kế tiếp đúng thời điểm đã lên lịch.

Ví dụ, một hệ thống nhận sự kiện từ đối tác với tốc độ mục tiêu 100 yêu cầu/giây. Bộ phát tải tạo yêu cầu theo lịch đó trong khi dịch vụ xử lý. Khi dịch vụ chỉ xử lý được 80 yêu cầu/giây, phần chênh lệch sẽ tạo backlog, nếu kiến trúc có hàng đợi, hoặc tạo timeout/từ chối nếu giới hạn tài nguyên đã đạt.

```text
Lịch đến của yêu cầu:  |--r1--|--r2--|--r3--|--r4--|--r5--|--r6--|
Thời gian xử lý:       |------r1------|
                            |------r2------|
                                  |------r3------|
                                        |------r4------|

Yêu cầu mới tiếp tục đến theo lịch dù yêu cầu trước chưa hoàn tất.
```

Đây là mô hình phù hợp khi nguồn tải thực tế độc lập với tốc độ xử lý của dịch vụ, chẳng hạn:

- Event producer gửi message theo tốc độ phát sinh sự kiện.
- Webhook từ đối tác hoặc callback từ hệ thống bên ngoài.
- Luồng telemetry, log hoặc dữ liệu thiết bị gửi định kỳ.
- Công việc theo lịch, batch ingest hoặc hệ thống nhận giao dịch từ nhiều nguồn độc lập.
- API có lưu lượng đến được xác định bởi khách hàng, mạng hoặc hệ thống upstream.

### 2.2 Các kiểu lịch đến trong mô hình mở

Open workload không đồng nghĩa với một kiểu phân bố duy nhất. Bộ phát tải có thể sử dụng:

| Kiểu lịch | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Constant arrival rate | Cố gắng phát một số yêu cầu cố định trong mỗi giây hoặc phút. | Kiểm tra năng lực tại một mức tải ổn định và so sánh baseline giữa các phiên bản. |
| Poisson arrivals | Số lần đến trong một khoảng thời gian tuân theo phân bố Poisson; khoảng cách giữa các lần đến thường được mô hình hóa bằng phân bố mũ. | Mô phỏng luồng sự kiện độc lập, có tính ngẫu nhiên, không đều tuyệt đối. |
| Step hoặc ramp arrival rate | Tăng hoặc giảm tốc độ đến theo các bậc hoặc theo thời gian. | Tìm điểm bão hòa, đánh giá autoscaling hoặc khả năng phục hồi khi lưu lượng tăng. |
| Burst arrival | Một nhóm lớn yêu cầu đến trong thời gian ngắn, sau đó giảm về mức nền. | Mô phỏng flash crowd, chiến dịch, webhook dồn đợt hoặc batch flush. |

Lịch constant rate và Poisson đều là open workload nếu lịch tạo yêu cầu độc lập với phản hồi. Không nên gọi mọi bài test dùng tốc độ cố định là closed chỉ vì tốc độ được giữ ổn định; điều quyết định là yêu cầu mới có phải chờ yêu cầu trước hoàn thành hay không.

### 2.3 Quan sát khi hệ thống không theo kịp tốc độ đến

Với mô hình mở, cần theo dõi đồng thời:

- **Scheduled arrival rate:** tốc độ yêu cầu được lên lịch đến.
- **Actual start rate:** tốc độ yêu cầu thực sự được bộ phát tải gửi đi.
- **Completion throughput:** tốc độ yêu cầu hoàn tất.
- **Queue depth và queue wait:** số lượng công việc đang chờ và thời gian chờ trong hàng đợi.
- **In-flight requests:** số yêu cầu đang được xử lý hoặc chờ phản hồi.
- **Dropped, rejected và timeout:** số yêu cầu bị bỏ, từ chối hoặc hết thời gian chờ.

Nếu tốc độ đến lớn hơn tốc độ xử lý trong một khoảng thời gian, hàng đợi có xu hướng tăng. Khi hàng đợi đạt giới hạn, hệ thống có thể từ chối yêu cầu, timeout hoặc làm cạn tài nguyên. Đó là hành vi quan trọng cần đo trong kiểm thử reliability, đặc biệt khi xác minh backpressure, giới hạn hàng đợi và khả năng phục hồi sau burst.

## 3. Mô hình phát tải đóng (closed workload)

### 3.1 Cách hoạt động

Trong mô hình đóng, bộ phát tải duy trì một số lượng người dùng ảo (virtual users) hoặc worker cố định. Mỗi người dùng thực hiện một vòng: gửi yêu cầu, chờ phản hồi, chờ think time rồi mới bắt đầu yêu cầu kế tiếp.

Ví dụ, có 50 người dùng ảo duyệt danh mục, xem chi tiết sản phẩm, chờ một khoảng thời gian rồi thêm sản phẩm vào giỏ. Mỗi người dùng không tạo request mới trong khi request hiện tại chưa hoàn thành.

```text
User 1: [request] -> [response] -> [think] -> [request] -> [response]
User 2:    [request] -> [response] -> [think] -> [request] -> [response]
User 3: [request] ---- chờ phản hồi lâu hơn ----> [think] -> [request]

Mỗi user chỉ bắt đầu vòng tiếp theo sau khi vòng trước kết thúc.
```

Mô hình này thường phù hợp với:

- Hành trình người dùng tương tác, trong đó thao tác tiếp theo phụ thuộc kết quả thao tác trước.
- Session có số người dùng đồng thời tương đối ổn định.
- Luồng làm việc của nhân viên hoặc client chờ phản hồi trước khi tiếp tục.
- Kiểm tra trải nghiệm tại một mức concurrency cố định.

### 3.2 Think time và số người dùng ảo

Think time là thời gian người dùng chờ hoặc suy nghĩ giữa hai thao tác. Nếu bỏ think time, mô hình vẫn có thể là closed workload, nhưng hành vi sẽ gần với một client gửi yêu cầu liên tục ngay sau phản hồi.

Trong mô hình đóng, tốc độ yêu cầu phụ thuộc vào số user, thời gian phản hồi và think time. Khi response time tăng, mỗi user hoàn thành ít vòng hơn, khiến tốc độ phát tải giảm. Đây là đặc tính tự điều tiết của mô hình đóng.

Một xấp xỉ hữu ích cho workload ổn định là:

\[
N \approx X (R + Z)
\]

Trong đó:

- `N`: số user hoặc worker đồng thời.
- `X`: throughput, tính theo vòng công việc hoàn tất mỗi giây.
- `R`: thời gian phản hồi của một vòng công việc, tính bằng giây.
- `Z`: think time giữa các vòng, tính bằng giây.

Ví dụ, 40 user, mỗi vòng phản hồi trung bình 1,5 giây và think time 2,5 giây, thì throughput kỳ vọng xấp xỉ:

\[
X \approx \frac{40}{1.5 + 2.5} = 10\text{ vòng/giây}
\]

Đây là quan hệ xấp xỉ khi workload ổn định và định nghĩa một vòng công việc nhất quán. Với kịch bản có nhiều request trong một vòng, cần phân biệt throughput của vòng nghiệp vụ với request per second.

### 3.3 Khi hệ thống chậm, tải đóng tự giảm

Giả sử vẫn có 40 user nhưng response time tăng từ 1,5 giây lên 6 giây, think time giữ nguyên 2,5 giây. Throughput xấp xỉ giảm còn:

\[
X \approx \frac{40}{6 + 2.5} \approx 4.7\text{ vòng/giây}
\]

Số user không đổi nhưng lượng công việc đến hệ thống giảm. Điều này phản ánh hành vi của một nhóm người dùng chờ phản hồi, song có thể che khuất khả năng chịu tải khi nguồn yêu cầu thực tế vẫn tiếp tục gửi công việc.

## 4. So sánh tác động đến kết quả quan sát

| Thuộc tính | Open workload | Closed workload |
| --- | --- | --- |
| Cách phát yêu cầu | Theo lịch hoặc phân bố đến độc lập với response time. | Mỗi worker chờ hoàn tất và think time trước vòng tiếp theo. |
| Tham số điều khiển chính | Arrival rate, phân bố thời gian đến, burst profile. | Số user/worker đồng thời và think time. |
| Khi hệ thống chậm | Lịch đến vẫn tiếp tục; in-flight và hàng đợi có thể tăng. | Worker chờ lâu hơn; tốc độ yêu cầu tự giảm. |
| Điều dễ quan sát | Điểm bão hòa, queue growth, overload, backpressure và khả năng hấp thụ burst. | Độ trễ và throughput tại một concurrency, hành vi session và trải nghiệm tương tác. |
| Rủi ro diễn giải | Bộ phát tải không theo kịp lịch nhưng báo tải thực tế thấp hơn mục tiêu. | Kết quả tốt giả tạo nếu dùng để kết luận hệ thống chịu được nguồn tải độc lập. |
| Trường hợp tiêu biểu | Event ingestion, webhook, upstream cố định tốc độ. | Người dùng thao tác tuần tự, worker chờ phản hồi, session có think time. |

Không có mô hình nào luôn tốt hơn. Cần chọn mô hình phản ánh cơ chế phát sinh công việc trong sản phẩm và câu hỏi mà bài kiểm thử muốn trả lời. Một hệ thống có thể cần cả hai: closed workload để đánh giá hành trình người dùng, open workload để xác minh khả năng tiếp nhận sự kiện từ upstream.

## 5. Coordinated omission: khi bộ phát tải bỏ qua thời gian hệ thống bị chậm

### 5.1 Vấn đề

Coordinated omission xảy ra khi bộ phát tải chỉ gửi yêu cầu mới sau khi yêu cầu trước hoàn tất hoặc khi nó bị chậm lại cùng hệ thống đang đo. Các khoảng thời gian mà lẽ ra yêu cầu mới phải đến theo lịch nhưng không được phát ra sẽ biến mất khỏi phép đo. Báo cáo latency vì vậy có thể trông tốt hơn trải nghiệm của một nguồn tải độc lập.

Ví dụ, lịch dự kiến có một yêu cầu mỗi 100 ms. Dịch vụ bị treo 5 giây. Nếu bộ phát tải đợi request hiện tại xong rồi mới gửi request tiếp theo, nó có thể ghi nhận một request mất 5 giây và sau đó tiếp tục bình thường. Nhưng trong 5 giây đó, lịch đến dự kiến có khoảng 50 yêu cầu. Các yêu cầu bị bỏ qua hoặc bị dời lịch không được phản ánh đầy đủ trong histogram latency.

Đây là một trong các lý do bài kiểm thử closed workload có thể không cho thấy độ trễ mà một nguồn tải open sẽ trải nghiệm trong cùng điều kiện bão hòa.

### 5.2 Cách giảm sai lệch

- Dùng bộ phát tải hỗ trợ open workload khi cần giữ arrival rate độc lập với response time.
- Ghi lại thời điểm yêu cầu được lên lịch, thời điểm thực sự gửi và thời điểm hoàn tất.
- Đo cả scheduler lag: độ trễ giữa thời điểm dự kiến và thời điểm request thực sự được phát.
- Không âm thầm dời lịch hoặc bỏ request khi generator quá tải; báo riêng số request không được phát đúng lịch.
- Dùng histogram hoặc công cụ thống kê có hỗ trợ hiệu chỉnh coordinated omission khi phù hợp, đồng thời ghi rõ phương pháp hiệu chỉnh.
- Đối chiếu latency phía client với queue wait, service time và throughput phía server.

Hiệu chỉnh histogram có thể ước lượng phần độ trễ của những yêu cầu bị bỏ qua dựa trên một khoảng đến giả định. Nó không thay thế việc phát đúng workload hoặc ghi nhận scheduler lag. Khi báo cáo, cần phân biệt latency thực đo với latency đã hiệu chỉnh.

## 6. Chọn mô hình theo câu hỏi kiểm thử

Trước khi chạy, hãy trả lời các câu hỏi sau:

1. Công việc mới có tiếp tục đến khi hệ thống chậm hoặc ngừng phản hồi không?
2. Nguồn phát tải bị giới hạn bởi số người dùng/worker hay bởi một lịch đến độc lập?
3. Thao tác tiếp theo có phụ thuộc phản hồi của thao tác trước không?
4. Mục tiêu là đo trải nghiệm ở một concurrency hay tìm khả năng tiếp nhận một arrival rate?
5. Khi dịch vụ quá tải, hệ thống cần xếp hàng, từ chối, giảm tốc nguồn upstream hay mất dữ liệu?

Ví dụ chọn mô hình:

| Bài kiểm thử | Mô hình nên cân nhắc | Lý do |
| --- | --- | --- |
| 200 người dùng đăng nhập, tìm kiếm, xem sản phẩm và thao tác tuần tự | Closed | Mỗi người dùng chờ phản hồi rồi mới thực hiện thao tác tiếp theo. |
| API nhận 500 webhook mỗi giây từ đối tác | Open | Lịch đến của đối tác độc lập với tốc độ xử lý hiện tại của API. |
| Consumer xử lý message từ broker với tốc độ producer ổn định | Open cho phía producer; đo riêng concurrency consumer | Producer có thể tiếp tục gửi trong khi consumer chậm, làm backlog tăng. |
| Kiểm tra một worker pool có 32 worker xử lý vòng công việc liên tục | Closed với 32 worker nếu worker chờ hoàn tất từng việc | Số worker là giới hạn nguồn phát công việc; throughput phụ thuộc thời gian xử lý. |
| Đánh giá autoscaling khi lưu lượng tăng nhanh rồi giảm | Open với ramp/burst profile | Cần giữ tốc độ đến độc lập để đo phản ứng scale và backlog. |

Trong một hệ thống có nhiều lớp, mô hình có thể khác nhau ở mỗi ranh giới. Ví dụ, người dùng bên ngoài là nguồn open đối với API, API ghi message vào broker, còn consumer có một số worker xử lý song song. Hãy mô hình hóa từng luồng riêng và ghi rõ điểm đo arrival rate, queueing và completion.

## 7. Xây dựng workload profile và baseline

Một baseline có thể so sánh được phải mô tả cả tải được yêu cầu lẫn tải thực sự tạo ra. Ghi lại các thông số sau:

| Nhóm | Thông số cần ghi |
| --- | --- |
| Mô hình | Open hay closed; lý do chọn; ranh giới luồng công việc. |
| Tải đầu vào | Arrival rate hoặc số virtual users; phân bố đến; think time; concurrency; burst và ramp. |
| Dữ liệu | Kích thước payload, tỷ lệ cache hit dự kiến, phân bố khóa, dữ liệu nóng/lạnh và tỷ lệ thao tác đọc/ghi. |
| Thời gian | Warm-up, thời gian giữ tải, thời gian ramp-down và cửa sổ đo. |
| Generator | Số máy/instance, CPU, memory, network, phiên bản công cụ, cấu hình connection và giới hạn socket. |
| Hệ thống đích | Phiên bản ứng dụng, cấu hình, tài nguyên, replica, autoscaling và trạng thái phụ thuộc. |
| Kết quả | Scheduled/actual arrival, throughput, p50/p95/p99, lỗi, timeout, queue depth, in-flight và tài nguyên. |

Một profile đơn giản cho bài open workload có thể gồm:

```yaml
workload:
  model: open
  arrival:
    type: constant-rate
    target_per_second: 300
    ramp_seconds: 120
  hold_seconds: 900
  ramp_down_seconds: 60
  payload_mix:
    create: 20
    read: 70
    update: 10
  stop_conditions:
    error_rate_percent: 10
    generator_cpu_percent: 85
```

Ví dụ profile closed workload:

```yaml
workload:
  model: closed
  virtual_users: 150
  think_time_ms:
    distribution: uniform
    min: 800
    max: 2200
  ramp_seconds: 120
  hold_seconds: 900
  ramp_down_seconds: 60
```

Các con số chỉ minh họa cách mô tả. Mục tiêu tải và điều kiện dừng phải dựa trên SLO, giới hạn môi trường và phạm vi thử nghiệm được chấp thuận. Không dùng một profile mẫu làm ngưỡng chung cho mọi dịch vụ.

### 7.1 Kiểm tra bộ phát tải

Bộ phát tải cũng là một hệ thống có giới hạn. Nếu CPU, memory, network hoặc số socket của generator chạm ngưỡng, nó có thể không tạo được tải như lịch đã định. Khi đó, kết quả đo hệ thống đích không còn phản ánh workload mục tiêu.

Trước và trong khi chạy, hãy theo dõi:

- CPU, memory, network throughput và số file descriptor của generator.
- Scheduled arrival rate so với actual start rate.
- Scheduler lag, số request bị bỏ hoặc không được gửi đúng lịch.
- Connection pool, ephemeral port, DNS và giới hạn socket.
- Phân bố tải giữa các generator để tránh một máy trở thành nút thắt.

Nếu generator không đạt tốc độ yêu cầu, tăng số generator hoặc tối ưu cấu hình sau khi xác định nút thắt. Ghi rõ thay đổi để các lần chạy sau vẫn có thể so sánh.

## 8. Đọc kết quả mà không nhầm lẫn giữa tải và năng lực xử lý

Không nên nhìn một chỉ số riêng lẻ. Hãy ghép các tín hiệu:

- **Arrival rate cao hơn completion throughput:** backlog có xu hướng tăng; kiểm tra giới hạn queue và backpressure.
- **Throughput đứng yên trong khi arrival rate tiếp tục tăng:** hệ thống có thể đã đạt năng lực xử lý hoặc bị giới hạn bởi một phụ thuộc.
- **Latency p99 tăng cùng in-flight và queue depth:** dấu hiệu chờ tích lũy hoặc bão hòa.
- **Latency phía client tăng nhưng service time phía server ổn định:** kiểm tra thời gian chờ phía client, mạng, load balancer hoặc hàng đợi trước service.
- **Actual start rate thấp hơn scheduled arrival rate:** bộ phát tải hoặc đường truyền có thể không theo kịp; không được xem đây là kết quả đạt tải.
- **Closed workload giảm throughput khi latency tăng:** có thể là hiệu ứng tự điều tiết của số user cố định, không chứng minh rằng hệ thống chịu được arrival rate độc lập.

Định luật Little là một kiểm tra nhất quán hữu ích cho hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `λ` là tốc độ đến trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Cần đo cùng một ranh giới và dùng cùng đơn vị. Quan hệ này giả định hệ thống ổn định trong cửa sổ quan sát; khi backlog tăng không giới hạn, không nên dùng một cửa sổ ngắn để kết luận hệ thống đang ở trạng thái ổn định.

Ví dụ, nếu một dịch vụ ổn định ở 120 request/giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang ở trong hệ thống xấp xỉ 30. Nếu quan sát được 200 request in-flight trong khi throughput không tăng, cần điều tra thời gian chờ hoặc queueing.

## 9. Ví dụ so sánh hai mô hình trên cùng một dịch vụ

Giả sử API tra cứu đơn hàng có năng lực xử lý ổn định khoảng 250 request/giây trong môi trường thử nghiệm.

**Bài A — closed workload:** chạy 100 virtual users, mỗi user gửi request, đợi phản hồi rồi think time 1 giây. Khi API chậm, user hoàn thành ít vòng hơn. Bài test cho biết độ trễ và throughput ở mức concurrency tương tác này.

**Bài B — open workload:** phát 300 request/giây trong 10 phút. Khi API chỉ hoàn tất khoảng 250 request/giây, backlog hoặc số request bị từ chối tăng. Bài test cho thấy hệ thống phản ứng thế nào khi nguồn đến không tự giảm theo response time.

Hai kết quả không mâu thuẫn. Chúng mô tả hai nguồn công việc khác nhau. Bài A giúp đánh giá trải nghiệm của một nhóm người dùng chờ phản hồi; bài B giúp đánh giá khả năng tiếp nhận một dòng yêu cầu độc lập và hành vi quá tải. Để kết luận về reliability, cần quan sát thêm cách queue bị giới hạn, yêu cầu bị từ chối có được phản hồi rõ ràng, dữ liệu có bị mất/trùng và hệ thống có xử lý backlog sau khi tải giảm hay không.

## 10. Checklist trước khi chấp nhận baseline

- [ ] Mô hình open/closed khớp với cơ chế tạo công việc của hệ thống cần mô phỏng.
- [ ] Đã ghi arrival rate hoặc số user đồng thời, think time, phân bố đến, ramp và burst.
- [ ] Đã xác định rõ ranh giới đo request, vòng nghiệp vụ, queue wait và service time.
- [ ] Với open workload, scheduled arrival và actual start rate được so sánh; scheduler lag và request bị bỏ được ghi nhận.
- [ ] Với closed workload, số virtual users và think time được kiểm soát, ghi lại.
- [ ] Đã đánh giá nguy cơ coordinated omission và nêu rõ phương pháp hiệu chỉnh nếu sử dụng.
- [ ] Generator còn đủ CPU, memory, network và connection capacity để tạo tải mục tiêu.
- [ ] Đã theo dõi latency percentiles, throughput, errors, in-flight, queue depth và tài nguyên hệ thống.
- [ ] Warm-up, hold period, ramp-down, phiên bản ứng dụng và cấu hình môi trường được ghi lại.
- [ ] Baseline được chạy trong điều kiện có thể tái lập và có đủ metadata để so sánh lần sau.

## Kết luận

Mô hình open tạo yêu cầu theo lịch độc lập với thời gian phản hồi, phù hợp để kiểm tra luồng sự kiện, arrival rate và hành vi quá tải. Mô hình closed giữ số worker hoặc người dùng đồng thời, mỗi luồng chờ phản hồi trước khi tiếp tục, phù hợp với hành trình tương tác. Khi hệ thống chậm, open workload có thể làm backlog tăng còn closed workload tự giảm tốc độ phát sinh yêu cầu. Hiểu sự khác biệt, kiểm soát coordinated omission và xác minh năng lực bộ phát tải là điều kiện để xây dựng baseline phản ánh đúng hành vi hệ thống.
