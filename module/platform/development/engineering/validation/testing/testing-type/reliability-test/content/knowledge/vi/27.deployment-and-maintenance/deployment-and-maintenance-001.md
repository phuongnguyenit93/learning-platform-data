# Rolling deployment, blue-green hoặc canary theo mô hình sử dụng

## Mục tiêu bài học

Một bản phát hành có thể đúng về chức năng nhưng vẫn gây suy giảm độ tin cậy nếu triển khai không phù hợp với cách hệ thống nhận traffic, lưu trạng thái hoặc phụ thuộc vào các dịch vụ khác. Rolling deployment, blue-green và canary đều giúp đưa phiên bản mới vào vận hành theo từng bước, nhưng mỗi chiến lược có cách phân phối traffic, yêu cầu tài nguyên, khả năng quan sát và cách quay lui khác nhau.

Không có một chiến lược triển khai tốt nhất cho mọi hệ thống. Lựa chọn cần dựa trên mô hình sử dụng: ứng dụng stateless hay stateful, traffic liên tục hay theo đợt, request đồng bộ hay job bất đồng bộ, khả năng chạy song song hai phiên bản, mức độ tương thích dữ liệu và mức rủi ro có thể chấp nhận. Bài học này hướng dẫn cách chọn, triển khai, đo lường và kiểm chứng chiến lược phù hợp với mục tiêu reliability.

Sau bài học, bạn có thể:

- Giải thích rolling deployment, blue-green deployment và canary release.
- So sánh yêu cầu về capacity, traffic routing, trạng thái và rollback của từng chiến lược.
- Chọn chiến lược theo usage model, kiến trúc, dữ liệu và mức độ rủi ro.
- Thiết kế rollout stages với SLI/SLO, guardrail và điều kiện dừng rõ ràng.
- Kiểm tra tương thích giữa phiên bản ứng dụng, schema và message contract.
- Thực hiện rollback hoặc roll-forward có kiểm soát và xác minh dữ liệu sau chuyển đổi.
- Xây dựng bằng chứng reliability cho triển khai và bảo trì định kỳ.

## 1. Triển khai an toàn là một bài toán reliability

Trong lúc triển khai, hệ thống thường có nhiều phiên bản cùng tồn tại. Request đang xử lý có thể bắt đầu ở phiên bản cũ rồi đi qua dependency mới; message được phát bởi phiên bản này có thể được consumer phiên bản khác đọc; database có thể được nhiều phiên bản truy cập đồng thời.

Một rollout đáng tin cậy cần duy trì các thuộc tính sau:

- **Availability:** người dùng vẫn có thể sử dụng chức năng trong quá trình chuyển đổi.
- **Correctness:** phiên bản mới không làm sai dữ liệu hoặc vi phạm invariant nghiệp vụ.
- **Compatibility:** các phiên bản cùng tồn tại có thể tương tác an toàn qua API, schema và message.
- **Capacity:** phần hệ thống còn hoạt động đủ khả năng nhận tải trong khi một phần đang thay đổi.
- **Observability:** nhóm nhận biết được suy giảm theo phiên bản và có thể liên hệ với thay đổi vừa triển khai.
- **Recoverability:** có cách dừng rollout, quay lui hoặc tiến tiếp đến trạng thái an toàn.

Deploy thành công ở cấp công cụ chỉ chứng minh các bước triển khai đã hoàn tất. Nó không chứng minh user journey hoạt động đúng, SLO được giữ hoặc dữ liệu không bị hỏng.

## 2. Ba chiến lược triển khai

### 2.1. Rolling deployment

Rolling deployment thay thế các instance cũ bằng instance mới theo từng nhóm hoặc từng đợt. Trong thời gian rollout, cả phiên bản cũ và mới cùng phục vụ traffic.

Ví dụ, một dịch vụ có sáu replica. Bộ điều phối lần lượt tạo replica mới, chờ readiness đạt rồi mới giảm replica cũ theo chính sách. Số lượng instance được cập nhật từng phần để dịch vụ tiếp tục phục vụ.

**Đặc điểm:**

- Không cần nhân đôi toàn bộ môi trường như blue-green.
- Có thể giới hạn số instance unavailable cùng lúc.
- Cần capacity đủ để vừa tạo instance mới vừa duy trì tải trên instance còn lại.
- Phiên bản cũ và mới phải tương thích trong thời gian cùng tồn tại.
- Rollback có thể cần triển khai lại phiên bản cũ; việc quay lui dữ liệu vẫn là bài toán riêng.

Rolling phù hợp với nhiều dịch vụ stateless, có nhiều replica và hỗ trợ thay thế instance theo từng bước. Nó khó hơn với singleton, workload stateful có partition ownership phức tạp hoặc ứng dụng chỉ cho phép một phiên bản hoạt động tại một thời điểm.

### 2.2. Blue-green deployment

Blue-green duy trì hai môi trường tương đương: một môi trường đang phục vụ traffic (blue) và một môi trường được chuẩn bị cho phiên bản mới (green). Sau khi green được kiểm tra, traffic được chuyển từ blue sang green theo cơ chế routing.

Ví dụ, blue đang chạy phiên bản V1. Nhóm triển khai V2 lên green, chạy smoke test và kiểm tra dependency. Khi đạt tiêu chí, load balancer hoặc routing layer chuyển traffic sang green. Blue có thể được giữ lại trong một khoảng thời gian để hỗ trợ quay lui nếu trạng thái dữ liệu và các side effect cho phép.

**Đặc điểm:**

- Có thể kiểm tra phiên bản mới trong môi trường gần như đầy đủ trước khi chuyển traffic.
- Chuyển traffic có thể nhanh nếu routing hỗ trợ.
- Cần thêm capacity và chi phí duy trì hai môi trường.
- Cần kiểm soát session, cache, queue, database và side effect khi hai môi trường cùng tồn tại.
- Chuyển traffic ngược không tự động hoàn tác các thay đổi dữ liệu đã phát sinh ở green.

Blue-green phù hợp khi cần một môi trường mới tách biệt để xác minh trước khi chuyển đổi, có khả năng cấp đủ tài nguyên và có thể quản lý trạng thái dùng chung an toàn.

### 2.3. Canary release

Canary release đưa phiên bản mới đến một phần traffic hoặc một nhóm người dùng nhỏ trước, sau đó tăng dần tỷ lệ khi số liệu cho thấy phiên bản mới đáp ứng tiêu chí. Canary tập trung vào việc quan sát hành vi thực tế dưới traffic đại diện với blast radius được giới hạn.

Ví dụ, phiên bản V2 ban đầu nhận một nhóm request test hoặc một tỷ lệ nhỏ traffic. Nhóm so sánh availability, latency, error rate, goodput và chỉ số nghiệp vụ với phiên bản V1. Nếu các guardrail đạt, tỷ lệ traffic được tăng theo từng giai đoạn.

**Đặc điểm:**

- Phát hiện vấn đề chỉ xuất hiện dưới traffic hoặc dữ liệu thực tế.
- Giới hạn số người dùng hoặc request bị ảnh hưởng khi bắt đầu.
- Cần khả năng định tuyến/định danh cohort và phân tích theo phiên bản.
- Cần đủ mẫu để kết quả có ý nghĩa; tỷ lệ nhỏ hoặc cửa sổ quá ngắn có thể che giấu lỗi hiếm.
- Rollback thường là đưa traffic khỏi canary, nhưng cần xử lý request đang chạy và dữ liệu đã ghi.

Canary phù hợp khi hệ thống có thể phân đoạn traffic đáng tin cậy, quan sát được từng phiên bản và chạy song song phiên bản mới/cũ mà không phá vỡ dữ liệu hoặc hợp đồng.

## 3. So sánh nhanh

| Tiêu chí | Rolling | Blue-green | Canary |
|---|---|---|---|
| Cách đưa phiên bản mới vào | Thay instance theo từng đợt | Chuẩn bị môi trường mới rồi chuyển traffic | Gửi một phần traffic đến phiên bản mới và tăng dần |
| Môi trường chạy song song | Có, theo replica | Hai môi trường riêng | Thường có hai phiên bản cùng phục vụ |
| Nhu cầu capacity bổ sung | Theo surge/max unavailable | Có thể gần gấp đôi tài nguyên ứng dụng trong giai đoạn chuyển tiếp | Phụ thuộc số instance và tải canary |
| Kiểm tra với traffic thực | Tự nhiên trong lúc rollout | Có thể chỉ sau khi chuyển traffic, trừ khi dùng test traffic riêng | Là mục tiêu chính |
| Giới hạn blast radius | Số instance cập nhật mỗi đợt | Có thể giữ traffic ở blue cho đến khi chuyển | Tỷ lệ/cohort traffic được kiểm soát |
| Tương thích phiên bản | Cần tương thích khi cũ/mới cùng tồn tại | Cần tương thích khi blue/green dùng chung state | Cần tương thích khi hai phiên bản nhận traffic đồng thời |
| Cách rollback | Roll lại instance hoặc triển khai phiên bản cũ | Chuyển routing về blue nếu blue còn hợp lệ | Đưa traffic về phiên bản ổn định |
| Độ phức tạp nổi bật | Điều phối replica và readiness | Đồng bộ môi trường, routing và state | Phân đoạn traffic, phân tích mẫu và tự động hóa guardrail |
| Phù hợp điển hình | Dịch vụ stateless nhiều replica | Ứng dụng cần môi trường thay thế tách biệt | Dịch vụ có traffic phân đoạn và telemetry tốt |

Các đặc điểm trên là xu hướng chung. Nền tảng triển khai, database, traffic manager và mô hình vận hành cụ thể có thể làm thay đổi chi phí hoặc giới hạn của từng phương pháp.

## 4. Chọn chiến lược theo mô hình sử dụng

Lựa chọn nên bắt đầu từ cách hệ thống được sử dụng và các ràng buộc vận hành, sau đó mới chọn công cụ triển khai.

### 4.1. Dịch vụ stateless, nhiều replica, traffic liên tục

Rolling thường là lựa chọn đơn giản nếu:

- Instance có thể thay thế độc lập.
- Readiness/liveness phản ánh đúng khả năng nhận traffic.
- Phiên bản cũ và mới tương thích API và schema.
- Có đủ capacity trong khi một số replica đang cập nhật.
- Session không bị gắn cứng vào instance hoặc có cơ chế xử lý session phù hợp.

Nếu cần quan sát hành vi phiên bản mới trên traffic thật trước khi mở rộng, canary có thể phù hợp hơn. Rolling cũng có thể kết hợp với canary theo cách triển khai một nhóm nhỏ trước rồi tiếp tục rollout, tùy nền tảng.

### 4.2. Ứng dụng cần chuyển đổi môi trường rõ ràng

Blue-green phù hợp khi:

- Có thể dựng môi trường green độc lập.
- Có đủ capacity và quota để chạy song song.
- Có routing layer cho phép chuyển traffic có kiểm soát.
- Có thể kiểm tra green bằng smoke test hoặc test traffic trước khi chuyển.
- Trạng thái database, session, queue và cache có chiến lược tương thích.

Nếu ứng dụng ghi vào database dùng chung, blue và green vẫn phải tương thích schema. Hai môi trường tách biệt ở compute không đồng nghĩa tách biệt ở state.

### 4.3. Dịch vụ có nhiều nhóm người dùng hoặc traffic phân đoạn

Canary phù hợp khi có thể chọn cohort ổn định theo tenant, region, account, header hoặc tỷ lệ request. Cần bảo đảm cohort đại diện và không làm sai lệch phép đo.

Ví dụ, triển khai phiên bản mới cho nhóm tenant nội bộ trước, sau đó mở rộng sang một tập tenant thử nghiệm, rồi mới đến traffic rộng hơn. Nếu một tenant có workload rất khác phần còn lại, không nên coi kết quả của tenant đó đại diện cho mọi người dùng.

### 4.4. Worker và hệ thống xử lý bất đồng bộ

Với worker, message consumer hoặc batch processor, “traffic” có thể là message, partition, job hoặc nhóm queue thay vì HTTP request. Cần xác định:

- Phiên bản cũ và mới có đọc cùng message contract không?
- Có thể chạy hai consumer group song song không?
- Ai sở hữu partition hoặc lease tại từng thời điểm?
- Message đang xử lý có thể được redeliver khi rollout không?
- Có nguy cơ xử lý trùng hoặc thay đổi thứ tự không?
- Có thể dừng nhận job mới và drain job đang chạy không?

Rolling worker cần shutdown grace period, drain và cơ chế xử lý message chưa ack. Canary worker có thể nhận một partition hoặc nhóm message test, nhưng cần tránh hai phiên bản cùng thực hiện side effect cho một message. Blue-green worker cần quy tắc chuyển quyền sở hữu queue/partition rõ ràng.

### 4.5. Hệ thống stateful hoặc singleton

Với database node, leader, scheduler singleton hoặc service giữ state cục bộ, không thể áp dụng rolling/canary như với web stateless mà không xét vai trò và replication.

Có thể cần:

- Chuyển leader hoặc failover theo cơ chế của sản phẩm.
- Dừng ghi, đồng bộ state rồi chuyển vai trò.
- Chạy phiên bản mới ở chế độ read-only hoặc shadow trước.
- Nâng cấp theo quy trình hỗ trợ của database/cluster.
- Dùng snapshot/backup và phương án phục hồi đã kiểm chứng.

Nếu hai phiên bản không tương thích state format, cần quy trình nâng cấp chuyên biệt thay vì ép chạy song song.

## 5. Các câu hỏi quyết định trước khi chọn

Hãy trả lời các câu hỏi sau trong kế hoạch triển khai:

1. Dịch vụ có bao nhiêu replica và có thể mất tối đa bao nhiêu replica mà vẫn giữ SLO?
2. Phiên bản cũ và mới có thể cùng xử lý request/message trong một khoảng thời gian không?
3. Database schema và message contract có tương thích ngược/tiến không?
4. Traffic có thể định tuyến theo tỷ lệ hoặc cohort không?
5. Có đủ capacity để chạy song song hai phiên bản hoặc hai môi trường không?
6. Có session, cache, local state, lease hoặc lock gắn với instance không?
7. Có thể drain request/job đang chạy trước khi dừng instance không?
8. Có metric và trace phân biệt được phiên bản không?
9. Rollback có chỉ cần đổi traffic, hay phải xử lý migration/data side effect?
10. Nếu rollout dừng giữa chừng, trạng thái hỗn hợp có an toàn không?

Nếu chưa trả lời được câu hỏi về compatibility, state hoặc rollback, cần bổ sung kiểm thử trước khi chọn chiến lược.

## 6. Tương thích phiên bản và database migration

Trong hầu hết chiến lược triển khai theo từng phần, phiên bản cũ và mới cùng tồn tại ít nhất trong một khoảng thời gian. Đây là nguồn rủi ro lớn nếu hai phiên bản kỳ vọng schema hoặc message contract khác nhau.

### 6.1. Expand-contract migration

Một cách giảm rủi ro là chia migration thành các giai đoạn:

1. **Expand:** thêm cột, bảng hoặc field mới theo cách phiên bản cũ vẫn hoạt động.
2. **Deploy compatible code:** phiên bản mới có thể đọc/ghi theo cách tương thích trong giai đoạn chuyển tiếp.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới với kiểm tra tiến độ và tính đúng.
4. **Switch reads/writes:** chuyển ứng dụng sang dùng cấu trúc mới khi dữ liệu đã sẵn sàng.
5. **Contract:** chỉ xóa field/cột cũ sau khi không còn phiên bản hoặc consumer nào sử dụng.

Không gộp thay đổi phá vỡ tương thích vào cùng một bước rollout nếu cần rollback về phiên bản cũ. Contract migration thường là bước riêng sau khi xác nhận toàn bộ consumer đã chuyển đổi.

### 6.2. Message contract

Với event hoặc message, ưu tiên thay đổi tương thích:

- Thêm field tùy chọn có default phù hợp.
- Giữ consumer cũ hoạt động khi field mới xuất hiện.
- Tránh đổi nghĩa hoặc tái sử dụng field hiện có.
- Kiểm tra schema registry/contract nếu có.
- Xác định thời gian giữ consumer cũ và message cũ trong queue.

Producer mới có thể phát message mà consumer cũ chưa hiểu. Vì vậy, rollout producer và consumer cần có thứ tự hoặc compatibility rule rõ ràng.

### 6.3. Rollback ứng dụng không đồng nghĩa rollback schema

Sau khi phiên bản mới ghi dữ liệu theo format mới, quay lại binary cũ có thể khiến phiên bản cũ không đọc được. Trước khi rollout, xác định:

- Schema change có backward compatible không?
- Dữ liệu mới có thể được phiên bản cũ đọc không?
- Có cần dual-write hoặc dual-read trong giai đoạn chuyển đổi không?
- Có migration ngược an toàn không, hay chỉ có roll-forward?
- Cần backup hoặc snapshot nào trước thay đổi không?

Nếu schema đã thay đổi không thể đảo ngược, phương án an toàn có thể là roll-forward bằng bản sửa lỗi tương thích thay vì rollback binary.

## 7. Capacity và availability trong rollout

Mỗi chiến lược cần đủ tài nguyên để duy trì traffic trong quá trình chuyển đổi.

### 7.1. Rolling capacity

Khi một số replica đang terminating hoặc chưa ready, phần còn lại phải gánh tải. Tính đến:

- Số replica tối đa có thể unavailable đồng thời.
- Surge capacity để tạo replica mới trước khi xóa replica cũ.
- Thời gian startup, warm-up và readiness.
- Node quota, CPU, memory, connection pool và network.
- Khả năng một replica mới nhận tải lớn hơn dự kiến.

Nếu capacity không đủ, rollout có thể làm queue tăng, latency vượt SLO hoặc autoscaling bị kích hoạt quá muộn. Cần thử với tải đại diện và một replica bị mất trước khi triển khai rộng.

### 7.2. Blue-green capacity

Blue-green có thể cần gần gấp đôi tài nguyên ứng dụng trong giai đoạn cả hai môi trường cùng tồn tại, nhưng mức thực tế tùy cách chia sẻ database, cache, storage và hạ tầng. Kiểm tra quota và khả năng cấp tài nguyên trước khi dựng green.

Nếu green chỉ nhận test traffic, vẫn cần đủ tài nguyên để chạy startup, migration tương thích và validation. Sau khi chuyển traffic, blue có thể cần tiếp tục chạy để rollback hoặc xử lý request đang tồn tại.

### 7.3. Canary capacity

Canary cần capacity cho phiên bản mới và phần traffic được chuyển đến nó. Tỷ lệ traffic nhỏ không luôn đồng nghĩa tải nhỏ: một cohort có thể tập trung vào các operation nặng hoặc tenant lớn.

Theo dõi request rate và concurrency thực tế theo phiên bản. Đảm bảo routing không gửi vượt tỷ lệ dự kiến và autoscaling không làm sai phép so sánh giữa canary và control.

### 7.4. Kết nối và tài nguyên dùng chung

Hai phiên bản cùng chạy có thể cùng mở connection pool, subscription hoặc cache. Tổng kết nối có thể tăng dù request rate không đổi. Kiểm tra giới hạn database, broker, quota API bên ngoài và tài nguyên dùng chung trong toàn bộ rollout window.

## 8. Thiết kế rollout stages và guardrail

Một rollout có kiểm soát chia quá trình thành các giai đoạn có điều kiện vào/ra. Không tăng phạm vi chỉ dựa trên việc deployment controller báo xanh.

### 8.1. Các giai đoạn điển hình

| Giai đoạn | Mục tiêu | Điều kiện để đi tiếp |
|---|---|---|
| Preflight | Xác minh artifact, config, capacity, compatibility và rollback | Các kiểm tra bắt buộc đạt |
| Deploy no/low traffic | Khởi tạo phiên bản mới và kiểm tra readiness | Instance ready, dependency khỏe, smoke test đạt |
| Initial exposure | Đưa traffic nhỏ hoặc một đợt replica vào phiên bản mới | SLI không suy giảm ngoài ngưỡng |
| Progressive rollout | Tăng tỷ lệ traffic hoặc số instance theo bước | Goodput, latency, error rate và correctness đạt |
| Full rollout | Hoàn tất chuyển đổi | Không còn lỗi mới, capacity ổn định, job cũ đã drain |
| Stabilization | Quan sát sau triển khai | SLO và dữ liệu ổn định qua cửa sổ đã định |
| Cleanup | Giải phóng môi trường/phiên bản cũ theo kế hoạch | Không còn request, job hoặc rollback dependency cần giữ |

### 8.2. Xác định guardrail trước khi bắt đầu

Guardrail có thể gồm:

- Error rate hoặc tỷ lệ request timeout.
- p95/p99 latency.
- Goodput và tỷ lệ operation hoàn tất đúng hạn.
- Availability SLI và mức tiêu thụ error budget.
- Queue depth, message age và retry amplification.
- CPU, memory, connection pool và saturation.
- Số lỗi dữ liệu, duplicate hoặc consistency violation.
- Health của dependency và tỷ lệ lỗi ở chức năng không thuộc rollout.

Đặt ngưỡng theo baseline và SLO thực tế. Không sao chép ngưỡng chung cho mọi dịch vụ.

### 8.3. So sánh với control

Với canary, so sánh canary và control trong cùng khoảng thời gian và workload tương đương. Với rolling, so sánh instance mới và cũ theo version label. Với blue-green, so sánh môi trường green với blue trước và sau chuyển traffic.

Chú ý các yếu tố gây nhiễu: traffic mix khác nhau, cache warm/cold, autoscaling, vùng mạng, dữ liệu và thời gian trong ngày. Nếu canary nhận cohort khác biệt, chênh lệch metric có thể đến từ cohort thay vì phiên bản.

### 8.4. Cửa sổ quan sát

Một cửa sổ ngắn có thể bỏ sót lỗi hiếm hoặc tác vụ định kỳ. Chọn thời lượng dựa trên:

- Tần suất traffic và số operation cần có để đánh giá.
- Thời gian hoàn tất job bất đồng bộ.
- Chu kỳ scheduler, batch, cache refresh hoặc backup.
- Thời gian phát hiện lỗi theo alert.
- Mức độ nghiêm trọng của thay đổi.

Nếu dữ liệu chưa đủ mẫu hoặc telemetry thiếu, giữ rollout ở giai đoạn hiện tại thay vì tự động tăng tỷ lệ.

## 9. Rollback, roll-forward và dừng rollout

Rollback là đưa hệ thống về phiên bản hoặc trạng thái triển khai trước đó. Roll-forward là triển khai một bản sửa tiếp theo để đưa hệ thống đến trạng thái ổn định. Chọn cách nào phụ thuộc vào khả năng tương thích và side effect đã phát sinh.

### 9.1. Khi nào rollback?

Rollback thường phù hợp khi:

- Phiên bản mới gây lỗi có thể quy về thay đổi triển khai.
- Phiên bản cũ vẫn tương thích với schema và dữ liệu hiện tại.
- Artifact cũ còn sẵn và có thể triển khai lại.
- Routing hoặc controller có thể đưa traffic về phiên bản ổn định.
- Việc quay lui không làm mất dữ liệu đã commit hoặc phá vỡ message contract.

### 9.2. Khi nào roll-forward?

Roll-forward có thể an toàn hơn nếu:

- Migration đã thay đổi schema theo cách phiên bản cũ không đọc được.
- Dữ liệu mới đã được ghi và không thể đảo ngược an toàn.
- Phiên bản cũ có lỗi tương thích với state hiện tại.
- Có bản sửa nhỏ, tương thích và ít rủi ro để khắc phục.

Quyết định cần được ghi trong runbook. Không mặc định “rollback luôn an toàn”.

### 9.3. Rollback theo chiến lược

- **Rolling:** dừng rollout, ngừng tạo instance mới và triển khai lại phiên bản ổn định theo từng đợt. Theo dõi capacity trong lúc đảo chiều.
- **Blue-green:** chuyển routing về blue nếu blue còn tương thích với dữ liệu và dependency hiện tại. Giữ green để điều tra trước khi xóa.
- **Canary:** đưa traffic canary về 0 hoặc route về control, dừng mở rộng và giữ artifact/log để phân tích.

Trong mọi trường hợp, kiểm tra request đang chạy, job trong queue, session và transaction dở dang. Traffic đã chuyển không đồng nghĩa mọi công việc cũ đã kết thúc.

### 9.4. Điều kiện tự động dừng

Pipeline có thể tự dừng khi guardrail vượt ngưỡng, telemetry không sẵn sàng, readiness không đạt hoặc target không đúng. Tự động rollback chỉ nên bật khi hệ thống xác định được hành động quay lui an toàn. Nếu dữ liệu hoặc migration khiến rollback không an toàn, pipeline nên dừng và yêu cầu quy trình roll-forward/đánh giá vận hành.

## 10. Kiểm thử reliability cho từng chiến lược

### 10.1. Rolling deployment test

Kiểm tra:

- Số replica unavailable tối đa không làm SLO vi phạm.
- Replica mới chỉ nhận traffic sau khi readiness đạt.
- Shutdown grace period cho phép request/job đang chạy hoàn tất hoặc được xử lý an toàn.
- Không mất message khi worker bị thay thế.
- Phiên bản cũ và mới tương thích schema/API/message trong giai đoạn overlap.
- Rollout dừng đúng khi một đợt có lỗi và không tiếp tục thay toàn bộ replica.
- Rollback không làm capacity giảm dưới mức cần thiết.

### 10.2. Blue-green deployment test

Kiểm tra:

- Green có cấu hình, secret reference, network policy và dependency tương đương dự kiến.
- Green có thể chạy smoke test mà không tạo side effect không mong muốn.
- Traffic chuyển theo tỷ lệ hoặc atomic switch đúng thiết kế.
- Session, sticky routing và connection được xử lý khi đổi môi trường.
- Database và message contract tương thích khi blue/green cùng tồn tại.
- Có thể chuyển lại blue và xác minh dữ liệu không bị mất hoặc ghi đè.
- Blue chỉ bị cleanup sau khi hết thời hạn rollback và không còn công việc phụ thuộc.

### 10.3. Canary release test

Kiểm tra:

- Cohort hoặc tỷ lệ traffic được chọn chính xác.
- Canary và control có workload đủ tương đồng để so sánh.
- Metric được phân đoạn theo version/cohort.
- Cỡ mẫu và cửa sổ quan sát đủ cho quyết định.
- Tăng tỷ lệ theo từng bước và không vượt giới hạn đã duyệt.
- Guardrail phát hiện suy giảm và dừng/rollback đúng.
- Request, session và operation đang chạy được xử lý khi đưa canary về 0.

### 10.4. Kiểm thử trong điều kiện dependency suy giảm

Triển khai có thể làm thay đổi số kết nối, cache warm-up hoặc retry pattern. Kết hợp rollout với các kịch bản fault có kiểm soát:

- Dependency latency tăng trong lúc rolling.
- Một replica mất trong lúc canary tăng traffic.
- Broker chậm khi worker version mới bắt đầu consume.
- Database connection pool gần giới hạn khi blue và green cùng hoạt động.
- Một vùng mất kết nối trong lúc chuyển traffic.

Mục tiêu là xác minh guardrail và capacity vẫn hoạt động khi thay đổi triển khai trùng với điều kiện lỗi đã định.

## 11. Ví dụ lựa chọn chiến lược cho ba usage model

### 11.1. API stateless có nhiều replica

Hệ thống có tám replica, session lưu ở external store và database schema tương thích ngược. Traffic liên tục, có readiness probe và metric theo version.

Rolling là lựa chọn phù hợp để thay replica theo từng đợt vì instance có thể thay thế độc lập. Nếu phiên bản mới có thay đổi rủi ro hoặc cần kiểm chứng trên traffic thực, có thể triển khai một nhóm nhỏ như canary trước khi tiếp tục rolling.

Điều kiện cần xác minh: capacity khi mất một số replica, readiness, shutdown/drain, schema compatibility và error rate theo version.

### 11.2. Ứng dụng web cần thay đổi lớn về runtime

Hệ thống cần nâng runtime và cấu hình gateway, có thể dựng hai môi trường riêng. Traffic có thể chuyển qua load balancer và blue có thể giữ lại trong thời gian kiểm tra.

Blue-green phù hợp nếu đủ quota và state dùng chung đã được xử lý. Cần xác minh green không ghi side effect khi chạy smoke test, session được chia sẻ hoặc chuyển đổi đúng, và schema tương thích khi blue/green đồng thời truy cập.

### 11.3. Dịch vụ có tenant và traffic phân đoạn

Hệ thống phục vụ nhiều tenant có thể chọn nhóm nội bộ hoặc tenant thử nghiệm trước. Metric được phân đoạn theo tenant và version, có thể đưa traffic canary về 0 nhanh.

Canary phù hợp để quan sát hành vi trên traffic đại diện theo từng cohort. Cần tránh chọn chỉ tenant nhẹ nếu production có tenant với dữ liệu hoặc workload lớn hơn. Đánh giá riêng từng nhóm operation và tenant trước khi mở rộng.

## 12. Quy trình triển khai tham khảo

### Trước triển khai

1. Xác định usage model, phạm vi service và mức rủi ro.
2. Chọn rolling, blue-green hoặc canary; ghi lý do lựa chọn.
3. Kiểm tra artifact, version, config, dependency và capacity.
4. Xác minh schema/message compatibility và trạng thái migration.
5. Chốt baseline, SLI/SLO, guardrail, cửa sổ quan sát và điều kiện dừng.
6. Kiểm tra rollback/roll-forward, quyền thao tác và kill switch.
7. Lưu deployment plan, target cohort/replica và Run ID.

### Trong triển khai

1. Bắt đầu ở phạm vi nhỏ nhất phù hợp với chiến lược.
2. Xác minh đúng instance hoặc cohort nhận phiên bản mới.
3. Chờ readiness và smoke test đạt trước khi tăng exposure.
4. Theo dõi SLI/SLO, goodput, latency, error rate, saturation và correctness.
5. Ghi lại mọi thay đổi traffic, replica, config và migration.
6. Chỉ chuyển sang giai đoạn kế tiếp khi guardrail đạt và dữ liệu đủ mẫu.
7. Dừng hoặc quay lui khi có điều kiện vi phạm.

### Sau triển khai

1. Xác minh tất cả traffic/job thuộc phạm vi dự kiến chạy phiên bản đúng.
2. Theo dõi stabilization window và tác vụ định kỳ.
3. Kiểm tra backlog, message, session, cache và dữ liệu sau chuyển đổi.
4. Lưu kết quả so sánh version, SLI/SLO và các deviation.
5. Chỉ cleanup phiên bản/môi trường cũ khi không còn request, job hoặc rollback dependency.
6. Cập nhật runbook và bài học từ rollout.

## 13. Ví dụ rollout plan dạng YAML

```yaml
deployment:
  service: order-api
  release_id: release-2026-014
  strategy: canary
  stable_version: v1.8.4
  candidate_version: v1.9.0
traffic_stages:
  - exposure: 1
    unit: percent
    observation_window: 10m
  - exposure: 5
    unit: percent
    observation_window: 20m
  - exposure: 20
    unit: percent
    observation_window: 30m
  - exposure: 50
    unit: percent
    observation_window: 30m
  - exposure: 100
    unit: percent
guardrails:
  compare_with: stable_version
  stop_on:
    - availability_slo_breach
    - p99_latency_threshold_breach
    - goodput_regression
    - data_integrity_error
    - dependency_error_spike
rollback:
  action: route_candidate_traffic_to_stable
  preserve_candidate_for_analysis: true
  verify_inflight_operations: true
data_compatibility:
  schema_change: expand_only
  backward_compatible: true
  contract_migration_separate: true
```

Các tỷ lệ và thời lượng chỉ minh họa cấu trúc. Trong thực tế, stage size và observation window cần dựa trên traffic volume, tần suất lỗi, SLO, thời gian hoàn tất operation và mức rủi ro. Không tăng lên 100% chỉ vì pipeline đã chạy hết các bước nếu bằng chứng chưa đủ.

## 14. Bằng chứng cần lưu cho một rollout

Mỗi lần triển khai nên có hồ sơ liên kết release ID, deployment ID và Run ID. Lưu:

- Chiến lược được chọn và lý do dựa trên usage model.
- Artifact/image digest, commit SHA và config snapshot.
- Phiên bản schema, migration và message contract.
- Danh sách replica, môi trường hoặc cohort được cập nhật.
- Thời điểm bắt đầu/kết thúc từng stage và tỷ lệ traffic thực tế.
- Readiness, smoke test và functional test result.
- Metric theo version/cohort: availability, latency, goodput, error rate, saturation.
- Queue depth, retry, duplicate, data consistency và dependency health.
- Các guardrail được kích hoạt, quyết định pause/rollback/roll-forward.
- Trạng thái cuối, cleanup và người xác minh.

Không chỉ lưu ảnh chụp dashboard tổng thể. Giữ truy vấn metric, log, trace hoặc artifact đủ để phân tích theo phiên bản và khoảng thời gian triển khai.

## 15. Những sai lầm thường gặp

- **Chọn chiến lược theo thói quen:** không xét state, traffic, capacity và compatibility.
- **Cho rằng blue-green tự động rollback dữ liệu:** đổi routing không hoàn tác transaction đã commit.
- **Dùng canary với cohort không đại diện:** kết quả tốt không phản ánh workload thực.
- **Rolling quá nhiều replica cùng lúc:** capacity còn lại không đủ giữ SLO.
- **Không drain request/job:** dừng instance làm mất hoặc xử lý trùng công việc.
- **Migration phá vỡ tương thích:** phiên bản cũ không đọc được schema mới khi rollback.
- **Không phân đoạn metric theo version:** lỗi của candidate bị hòa vào số liệu toàn service.
- **Quan sát quá ngắn:** bỏ sót lỗi hiếm, batch hoặc tác vụ định kỳ.
- **Tăng traffic tự động khi telemetry thiếu:** pipeline không có bằng chứng để quyết định.
- **Rollback không xét side effect:** message, payment hoặc dữ liệu đã ghi vẫn tồn tại sau khi đổi phiên bản.
- **Cleanup blue/old version quá sớm:** mất phương án quay lui hoặc khả năng xử lý request cũ.
- **Đồng nhất deployment success với reliability success:** công cụ báo hoàn tất nhưng nghiệp vụ hoặc SLO có thể đã suy giảm.

## 16. Checklist hoàn thành

- [ ] Đã mô tả usage model: stateless/stateful, sync/async, traffic và session.
- [ ] Đã chọn rolling, blue-green hoặc canary và ghi lý do.
- [ ] Đã xác minh capacity, quota và dependency khi các phiên bản chạy song song.
- [ ] Đã kiểm tra API, schema, message và state compatibility.
- [ ] Đã định nghĩa rollout stages, cohort/replica target và observation window.
- [ ] Đã xác định baseline, SLI/SLO, goodput và guardrail.
- [ ] Metric/log/trace có thể phân đoạn theo version và stage.
- [ ] Readiness, smoke test và functional test đạt trước khi mở rộng.
- [ ] Có điều kiện pause/stop và phương án rollback hoặc roll-forward.
- [ ] Đã kiểm tra request, session, job, queue và transaction đang chạy.
- [ ] Đã xác minh dữ liệu và side effect sau chuyển đổi.
- [ ] Đã theo dõi stabilization window và tác vụ định kỳ.
- [ ] Đã lưu deployment evidence, deviation, quyết định và kết quả cuối.
- [ ] Chỉ cleanup phiên bản/môi trường cũ khi hết nhu cầu rollback và không còn công việc phụ thuộc.

Rolling phù hợp khi có thể thay instance theo từng đợt và các phiên bản tương thích; blue-green phù hợp khi cần môi trường thay thế tách biệt và có khả năng chuyển traffic; canary phù hợp khi có thể giới hạn cohort và đánh giá phiên bản mới bằng telemetry đại diện. Lựa chọn đúng theo mô hình sử dụng, kết hợp rollout stages, kiểm tra state compatibility và guardrail dựa trên SLI/SLO giúp triển khai thay đổi mà vẫn kiểm soát được availability, correctness và khả năng phục hồi.
