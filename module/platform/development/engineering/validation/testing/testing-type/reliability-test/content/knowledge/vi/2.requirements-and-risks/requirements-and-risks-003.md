# Điều kiện vận hành, thời gian quan sát và mức tải mục tiêu

*Chương: Yêu cầu và rủi ro*

Trong mô-đun `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kiểm thử độ tin cậy dùng các phép đo và tình huống vận hành thực tế để xác định dịch vụ có duy trì được chất lượng đã cam kết hay không. Phạm vi học tập bao gồm mục tiêu SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Bài học này tập trung vào ba quyết định cần chốt trước khi chạy: hệ thống sẽ được kiểm thử trong điều kiện nào, cần quan sát trong bao lâu và phải tạo mức tải ra sao.

Nếu ba quyết định này không rõ ràng, kết quả rất dễ gây hiểu nhầm. Một bài chạy tải thấp trong môi trường thiếu dữ liệu có thể cho thấy dịch vụ ổn định dù hệ thống thật sẽ cạn connection pool khi tải cao. Một bài chạy ngắn có thể bỏ qua rò rỉ bộ nhớ hoặc tác vụ định kỳ. Một bài chạy với lưu lượng không giống người dùng thật có thể tạo ra kết luận sai về độ trễ và khả năng chịu tải.

## 1. Chuyển mục tiêu độ tin cậy thành tiêu chí đo được

Trước khi thiết kế tải, hãy xác định dịch vụ, luồng nghiệp vụ và hành vi được xem là thành công. Ví dụ, với API tạo đơn hàng, một phản hồi HTTP 200 chưa đủ để chứng minh thành công nếu đơn hàng không được ghi bền vững hoặc bị tạo trùng. Tiêu chí cần phản ánh kết quả mà người dùng và hệ thống phụ thuộc thực sự cần.

Các thuật ngữ cơ bản:

- **SLI (Service Level Indicator)** là chỉ số đo một khía cạnh của dịch vụ, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ p95, số lỗi timeout hoặc độ trễ đồng bộ dữ liệu.
- **SLO (Service Level Objective)** là mục tiêu định lượng cho một SLI trong một cửa sổ thời gian xác định, chẳng hạn 99,9% yêu cầu hợp lệ thành công trong 30 ngày.
- **Error budget** là phần lỗi cho phép theo SLO và cách đo đã chọn. Với SLO khả dụng 99,9%, ngân sách lỗi tương ứng là 0,1% yêu cầu trong cùng cửa sổ đo. Không được áp dụng con số này máy móc cho một bài kiểm thử ngắn nếu số lượng mẫu và cách tính khác với SLO vận hành.

| Khía cạnh | Chỉ số hoặc bằng chứng cần thu thập | Câu hỏi cần trả lời |
|---|---|---|
| Khả dụng | Tỷ lệ yêu cầu hợp lệ thành công; lỗi 5xx; timeout | Dịch vụ có tiếp tục phục vụ được không? |
| Độ trễ | p50, p95, p99 theo từng luồng nghiệp vụ | Người dùng có phải chờ quá lâu không? |
| Năng lực xử lý | Request/second, message/second, số tác vụ hoàn tất | Dịch vụ có đáp ứng mức tải mục tiêu không? |
| Tài nguyên | CPU, bộ nhớ, I/O, connection pool, thread pool | Hệ thống có tiến gần giới hạn tài nguyên không? |
| Hàng đợi | Độ sâu queue, tuổi message lâu nhất, tốc độ tiêu thụ | Tồn đọng có tăng liên tục hay được xử lý hết? |
| Tính đúng đắn dữ liệu | Bản ghi thiếu/trùng, sai trạng thái, sai thứ tự, sai lệch đối soát | Hệ thống có giữ được tính nhất quán khi tải hoặc lỗi xảy ra không? |
| Khôi phục | Thời gian phục hồi, dữ liệu mất tối đa, trạng thái replica | Dịch vụ có đáp ứng RTO/RPO đã đặt ra không? |

Hãy định nghĩa rõ mẫu số và phạm vi của từng chỉ số. Ví dụ, tỷ lệ yêu cầu thành công phải nêu rõ loại yêu cầu nào được tính, cách xử lý request bị hủy và mã lỗi nào phản ánh lỗi dịch vụ. Không nên gộp lỗi đầu vào của khách hàng với lỗi nội bộ nếu hai loại lỗi có ý nghĩa khác nhau. Với độ trễ, cần theo dõi percentile thay vì chỉ nhìn giá trị trung bình, vì một nhóm nhỏ yêu cầu rất chậm có thể bị che khuất trong số trung bình.

Tiêu chí đạt của bài kiểm thử phải được viết trước khi chạy. Một tiêu chí tốt có dạng: “Ở mức 150 request/giây với phân bố luồng nghiệp vụ đã nêu, p95 của API tạo đơn hàng không vượt 300 ms, tỷ lệ timeout và lỗi máy chủ không vượt ngưỡng đã thống nhất, không phát sinh đơn hàng trùng, và hàng đợi trở về mức nền trong thời hạn quy định.” Câu này có thể kiểm chứng bằng dữ liệu; “hệ thống chạy ổn định” thì không.

## 2. Chốt điều kiện vận hành của môi trường kiểm thử

Môi trường kiểm thử cần đại diện đủ tốt cho cách dịch vụ vận hành thực tế. Không nhất thiết mọi thành phần phải giống hệt production, nhưng mọi khác biệt có thể làm thay đổi kết quả phải được ghi lại và đánh giá.

| Nhóm điều kiện | Cần xác định trước | Rủi ro nếu bỏ qua |
|---|---|---|
| Phiên bản và cấu hình | Commit/build, runtime, biến cấu hình, feature flag, giới hạn CPU/bộ nhớ, số replica | Không thể tái lập kết quả hoặc so sánh hai lần chạy |
| Hạ tầng | Loại máy, container limit, autoscaling, storage, network, vùng triển khai | Nút thắt trong môi trường thử khác với production |
| Dữ liệu | Dung lượng, độ tuổi, phân bố, cardinality, index, cache warm/cold, tốc độ tăng dữ liệu | Bộ dữ liệu quá nhỏ làm truy vấn và bộ nhớ có vẻ tốt hơn thực tế |
| Phụ thuộc | Database, cache, message broker, API bên ngoài, quota và timeout | Bỏ sót lỗi lan truyền hoặc giới hạn của dependency |
| Tác vụ nền | Scheduler, consumer, retry, backup, cleanup, đồng bộ và batch job | Không quan sát được tranh chấp tài nguyên hoặc tồn đọng theo chu kỳ |
| Cơ chế vận hành | Health check, restart, autoscaling, alert, circuit breaker, retry policy, failover | Kết quả không phản ánh cách hệ thống tự xử lý sự cố |
| Quan sát | Metric, log, trace, dashboard, đồng bộ thời gian và nhãn phiên chạy | Không xác định được nguyên nhân khi chỉ số suy giảm |

**Môi trường và cấu hình.** Ghi lại cấu hình triển khai trước khi chạy, bao gồm số instance, giới hạn tài nguyên, chính sách scale, timeout, retry và pool size. Nếu kiểm thử autoscaling, cần xác định ngưỡng kích hoạt, thời gian scale-out/scale-in và giới hạn tối đa. Không thay đổi cấu hình giữa bài chạy nếu không ghi nhận đó là một bước thử nghiệm có chủ đích.

**Dữ liệu và trạng thái ban đầu.** Dùng dữ liệu đã ẩn danh hoặc dữ liệu tổng hợp có hình dạng gần thực tế. Cần quan tâm cả số lượng lẫn phân bố: một bảng có cùng số dòng nhưng cardinality, độ lệch phân bố hoặc tỷ lệ bản ghi cũ khác nhau có thể tạo ra hành vi truy vấn khác hẳn. Ghi rõ cache bắt đầu ở trạng thái nóng hay lạnh, queue có được làm sạch hay không, và database bắt đầu từ snapshot nào.

**Dịch vụ phụ thuộc.** Liệt kê dependency theo luồng nghiệp vụ và ghi lại latency, timeout, quota, giới hạn kết nối, cơ chế retry và hành vi khi dependency không phản hồi. Nếu dùng stub hoặc simulator, phải nêu rõ phần hành vi nào được mô phỏng. Stub có thể giúp kiểm soát thử nghiệm, nhưng không tự chứng minh được khả năng chịu lỗi của dependency thật.

**Tác động và phạm vi an toàn.** Dùng môi trường hoặc tài khoản kiểm thử được cô lập, giới hạn lưu lượng và xác định trước điều kiện dừng. Không để bộ tạo tải hoặc fault injection vô tình tác động đến người dùng thật hay dịch vụ dùng chung ngoài phạm vi đã cho phép. Ghi lại ai vận hành bài thử và cách dừng tải, dừng inject lỗi, hoặc khôi phục cấu hình.

## 3. Xác định mức tải mục tiêu có căn cứ

Mức tải cần xuất phát từ dữ liệu vận hành, dự báo tăng trưởng, cam kết sản phẩm hoặc yêu cầu năng lực. Có thể dùng telemetry production đã được tổng hợp và xử lý phù hợp, kết hợp với dự báo mùa vụ và các chiến dịch dự kiến. Nếu môi trường kiểm thử có quy mô khác production, hãy ghi rõ hệ số và giới hạn khi quy đổi; không mặc định rằng giảm một nửa số instance thì mọi chỉ số cũng giảm một nửa.

Một hồ sơ tải nên mô tả ít nhất:

- **Tốc độ đến:** số request hoặc message mỗi giây, bao gồm mức trung bình và các đỉnh ngắn hạn.
- **Đồng thời:** số request đang xử lý, phiên người dùng hoặc consumer đang hoạt động.
- **Cơ cấu nghiệp vụ:** tỷ lệ đọc/ghi, tìm kiếm, tạo/cập nhật, đăng nhập, thanh toán hoặc các thao tác quan trọng khác.
- **Kích thước dữ liệu:** payload, số bản ghi, kích thước tệp và phân bố dữ liệu.
- **Nhịp tải:** tải tăng dần, tải ổn định, burst, khoảng nghỉ và tải không đều theo thời gian.
- **Tác vụ nền:** tốc độ consumer, lịch batch, đồng bộ, retry và các tác vụ chạy cùng lúc.
- **Điều kiện lỗi:** latency hoặc tỷ lệ lỗi của dependency khi bài thử có chủ đích kiểm tra khả năng chịu lỗi.

Nên xác định các mức tải riêng biệt thay vì chỉ có một con số:

| Mức tải | Ý nghĩa | Mục đích kiểm thử |
|---|---|---|
| Nền (baseline) | Tải thấp hoặc tải thông thường đã đo được | Xác lập hành vi và tài nguyên khi hệ thống khỏe |
| Mục tiêu thông thường | Tải dự kiến trong điều kiện vận hành phổ biến | Kiểm tra chất lượng phục vụ hằng ngày |
| Đỉnh dự kiến (peak) | Đỉnh tải có căn cứ từ dữ liệu hoặc kế hoạch | Kiểm tra SLI/SLO tại thời điểm bận |
| Burst | Tải tăng nhanh trong một khoảng ngắn | Kiểm tra queue, autoscaling, giới hạn và khả năng hồi phục |
| Stress | Tăng tải vượt mục tiêu có kiểm soát | Tìm giới hạn và xác định cách suy giảm khi quá tải |

Không dùng stress test để thay thế kiểm thử tại mức peak. Hệ thống có thể chịu được một đỉnh tải rất ngắn nhưng không duy trì được mức tải đó trong nhiều giờ. Ngược lại, hệ thống có thể hoạt động tốt ở tải ổn định nhưng thất bại khi traffic tăng đột ngột vì autoscaling hoặc connection pool phản ứng chậm.

Khi chuyển đổi giữa tốc độ request và số request đồng thời, có thể dùng định luật Little như một ước lượng trong trạng thái tương đối ổn định:

\[
\text{Số request đang xử lý} \approx
\text{Tốc độ request đến} \times \text{Thời gian phản hồi trung bình}
\]

Ví dụ, với 120 request/giây và thời gian phản hồi trung bình 0,25 giây, số request đang xử lý ước tính là khoảng 30. Đây là ước lượng cho request đang nằm trong hệ thống, không đồng nghĩa có 30 người dùng đang hoạt động. Khi hệ thống chưa ổn định, queue đang tăng hoặc traffic thay đổi nhanh, phép ước lượng này không thay thế việc đo concurrency thực tế.

Chọn mô hình tạo tải phù hợp với hành vi cần kiểm tra:

- **Open workload:** bộ tạo tải phát request theo tốc độ đến đã định, độc lập tương đối với thời gian phản hồi. Mô hình này hữu ích khi muốn kiểm tra hệ thống trước một tốc độ traffic xác định, kể cả khi dịch vụ chậm đi.
- **Closed workload:** một số lượng client hoặc virtual user cố định gửi yêu cầu tiếp theo sau khi yêu cầu trước hoàn tất. Mô hình này phù hợp với hành vi người dùng có thời gian chờ giữa các thao tác, nhưng tốc độ request có thể giảm khi dịch vụ chậm.

Cần giám sát cả bộ tạo tải. CPU, network hoặc số socket của máy phát tải có thể trở thành nút thắt, khiến lượng request thực tế thấp hơn cấu hình. Hãy xác nhận số request đã phát, số request được dịch vụ nhận, số request hoàn tất và sai lệch giữa các con số này.

## 4. Chọn thời gian quan sát đủ để phát hiện rủi ro

Thời lượng kiểm thử phụ thuộc vào loại lỗi cần tìm và chu kỳ hoạt động của hệ thống. Không có một con số giờ cố định phù hợp cho mọi dịch vụ. Một bài chạy vài phút có thể phát hiện giới hạn throughput tức thời, nhưng thường không đủ để kết luận về rò rỉ bộ nhớ, cạn dần connection pool, queue tích tụ, tác vụ định kỳ hoặc suy giảm sau nhiều lần retry.

Hãy chia thời gian thành các giai đoạn riêng để phân tích:

1. **Warm-up:** khởi động instance, nạp cache, tạo connection và để autoscaling đạt trạng thái dự kiến. Ghi nhận giai đoạn này riêng; không trộn nó với cửa sổ đo ổn định nếu mục tiêu là đánh giá steady-state.
2. **Baseline:** chạy tải nền để xác định độ trễ, lỗi và mức sử dụng tài nguyên ban đầu.
3. **Ramp-up:** tăng tải theo các bước hoặc theo tốc độ đã định. Theo dõi thời điểm latency, error rate, queue hoặc saturation bắt đầu thay đổi bất thường.
4. **Steady-state:** giữ tải mục tiêu đủ lâu để kiểm tra hệ thống có duy trì SLI/SLO và tài nguyên có ổn định hay không.
5. **Burst hoặc chuyển mức tải:** tạo đỉnh ngắn, sau đó giảm về mức đã định để quan sát khả năng hấp thụ và xả backlog.
6. **Soak:** duy trì tải trong thời gian dài nhằm tìm xu hướng tích lũy như memory leak, connection leak, tăng queue, suy giảm hiệu năng hoặc lỗi xuất hiện theo chu kỳ.
7. **Recovery:** dừng hoặc giảm tải, quan sát thời gian queue trở về mức nền, tài nguyên được giải phóng và các luồng nghiệp vụ hoạt động bình thường trở lại. Nếu có fault injection hoặc failover, ghi riêng thời điểm bắt đầu lỗi và thời điểm phục hồi.

Chọn thời lượng theo chu kỳ dài nhất có liên quan đến rủi ro đang kiểm tra. Nếu dịch vụ có batch job mỗi giờ, cần quan sát qua nhiều lần chạy batch. Nếu rủi ro nằm ở backup hằng ngày, xoay vòng token, tác vụ cleanup hoặc đồng bộ định kỳ, bài thử phải bao phủ chu kỳ tương ứng hoặc mô phỏng được sự kiện đó. Nếu mục tiêu chỉ là xác định năng lực ở tải peak trong một cửa sổ ngắn, hãy ghi rõ kết luận chỉ áp dụng cho cửa sổ đó.

Thời gian chạy cũng cần đủ số lượng mẫu. Percentile như p95 và p99 chỉ có ý nghĩa khi số request trong cửa sổ đo đủ lớn và được phân đoạn hợp lý. Với lỗi hiếm, kéo dài thời gian không tự bảo đảm sẽ quan sát được lỗi. Nếu xác suất lỗi của mỗi request là \(p\), xác suất gặp ít nhất một lỗi sau \(n\) request độc lập là:

\[
P(\text{ít nhất một lỗi}) = 1 - (1-p)^n
\]

Ví dụ minh họa: với xác suất lỗi \(10^{-5}\) trên mỗi request và 100.000 request độc lập, xác suất quan sát ít nhất một lỗi xấp xỉ 63%. Giả định độc lập có thể không đúng trong hệ thống thật; lỗi thường tập trung theo node, thời điểm hoặc điều kiện tải. Vì vậy, cần kết hợp số lượng mẫu với thời gian quan sát, độ phủ tình huống và phân tích theo từng thành phần.

## 5. Ví dụ xây dựng hồ sơ kiểm thử

Giả sử nhóm kiểm thử một API đặt hàng có tải thông thường khoảng 50 request/giây và đỉnh dự kiến 150 request/giây. Các con số dưới đây chỉ là ví dụ để minh họa cách viết yêu cầu; nhóm phải thay bằng dữ liệu và cam kết thực tế của dịch vụ.

| Giai đoạn | Hồ sơ tải ví dụ | Thời lượng | Điều cần quan sát |
|---|---:|---:|---|
| Warm-up | Tăng dần từ 0 đến 50 request/giây | 15 phút | Cache, connection, autoscaling |
| Baseline | 50 request/giây | 30 phút | SLI và tài nguyên ở tải thông thường |
| Ramp-up | Tăng từ 50 lên 150 request/giây | 15 phút | Điểm bắt đầu suy giảm |
| Peak steady-state | 150 request/giây | 2 giờ | p95/p99, lỗi, CPU, bộ nhớ, queue |
| Burst | 225 request/giây | 10 phút | Khả năng hấp thụ đỉnh ngắn |
| Return to peak | Trở về 150 request/giây | 30 phút | Queue và latency có ổn định lại không |
| Soak | 80 request/giây | 6 giờ | Xu hướng tài nguyên, pool, queue và tác vụ nền |
| Recovery | Dừng tải | 30 phút hoặc đến khi đạt tiêu chí | Backlog, tài nguyên và trạng thái dữ liệu |

Nhóm có thể đặt các tiêu chí kiểm thử minh họa như sau:

- p95 của luồng tạo đơn hàng không vượt 300 ms và p99 không vượt 800 ms ở cửa sổ peak.
- Tỷ lệ timeout và lỗi máy chủ không vượt 0,1% trong cửa sổ đo đã định nghĩa.
- Không có đơn hàng bị mất hoặc tạo trùng; kết quả được đối soát với dữ liệu nguồn sau bài chạy.
- Queue không tăng liên tục trong steady-state và trở về ngưỡng nền trong thời hạn đã thống nhất sau burst.
- Bộ nhớ, connection pool và thread pool không có xu hướng tăng không kiểm soát qua các cửa sổ soak liên tiếp.
- Nếu bài thử có failover, thời gian phục hồi không vượt RTO và lượng dữ liệu mất không vượt RPO đã được phê duyệt.

Các ngưỡng trên không phải chuẩn chung cho mọi API. Chẳng hạn, p99 800 ms có thể phù hợp với một thao tác nền nhưng quá cao với một thao tác tương tác. Nhóm cần liên kết ngưỡng với trải nghiệm người dùng, hợp đồng dịch vụ và SLO thực tế. Một SLO 99,9% theo cửa sổ 30 ngày cũng không thể được chứng minh chỉ bằng vài giờ chạy; bài kiểm thử cung cấp bằng chứng về hành vi trong điều kiện đã thử, còn việc đáp ứng SLO vận hành cần dữ liệu quan sát trong cửa sổ tương ứng.

Khi kiểm tra phục hồi, hãy ghi rõ cách đo:

- **RTO (Recovery Time Objective):** khoảng thời gian từ sự cố được xác định theo quy ước của bài thử đến khi dịch vụ phục hồi và đáp ứng lại tiêu chí phục vụ đã đặt ra. Dịch vụ chỉ trả lời health check chưa chắc đã phục hồi nếu luồng nghiệp vụ vẫn lỗi hoặc queue chưa xử lý được.
- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa có thể mất, thường được xác minh bằng dấu thời gian hoặc điểm ghi nhận cuối cùng còn tồn tại sau khôi phục. Cần đối soát dữ liệu thực tế, không chỉ dựa vào trạng thái replica báo khỏe.

## 6. Thu thập bằng chứng và xác định điều kiện dừng

Mỗi lần chạy cần có mã phiên, thời điểm bắt đầu/kết thúc, phiên bản ứng dụng, cấu hình, snapshot dữ liệu, topology, hồ sơ tải và danh sách dependency. Đồng bộ thời gian giữa máy phát tải, dịch vụ và hệ thống quan sát để có thể đối chiếu log, trace, metric và sự kiện fault injection.

Nên lưu bằng chứng theo từng giai đoạn thay vì chỉ chụp một ảnh dashboard cuối bài. Ít nhất cần có:

- Lưu lượng dự kiến và lưu lượng thực tế đã phát, nhận, hoàn tất.
- SLI theo từng luồng nghiệp vụ và từng cửa sổ thời gian.
- CPU, bộ nhớ, I/O, network, pool, queue và số replica.
- Log, trace mẫu của request thành công và thất bại, cùng cảnh báo được kích hoạt.
- Sự kiện scale, restart, failover, retry hoặc inject lỗi với dấu thời gian.
- Kết quả đối soát dữ liệu và thời điểm đáp ứng lại tiêu chí phục hồi.

Đặt điều kiện dừng trước khi chạy, ví dụ: có nguy cơ ảnh hưởng hệ thống ngoài phạm vi, dữ liệu kiểm thử bị sai lệch nghiêm trọng, tỷ lệ lỗi vượt ngưỡng an toàn, tài nguyên tiếp tục tăng đến giới hạn nguy hiểm hoặc không thể dừng bộ tạo tải. Người vận hành phải biết cách ngắt tải và khôi phục trạng thái thử nghiệm.

Phân loại kết quả thành **đạt**, **không đạt** hoặc **chưa đủ bằng chứng**. “Chưa đủ bằng chứng” phù hợp khi máy phát tải bị nghẽn, telemetry bị mất, môi trường khác cấu hình dự kiến hoặc thời gian chạy chưa bao phủ chu kỳ cần thiết. Không nên diễn giải một lần chạy không có lỗi thành bằng chứng rằng hệ thống không có lỗi.

## 7. Những sai lầm thường gặp

- **Chọn tải theo cảm tính:** dùng một con số request/giây không có nguồn gốc. Hãy truy về telemetry, dự báo hoặc yêu cầu năng lực và ghi rõ giả định.
- **Chỉ đo tải trung bình:** bỏ qua peak, burst và cơ cấu nghiệp vụ. Hãy mô tả phân bố tải theo thời gian và theo loại request.
- **Chạy quá ngắn:** kết luận độ tin cậy từ một lần thử vài phút. Hãy chọn thời lượng theo chu kỳ tác vụ và rủi ro tích lũy.
- **Dữ liệu không đại diện:** dùng database nhỏ, cache luôn nóng hoặc chỉ một loại payload. Hãy mô phỏng quy mô và phân bố dữ liệu gần thực tế.
- **Không theo dõi dependency:** chỉ đo ứng dụng chính. Hãy thu thập latency, lỗi, quota và saturation của các dịch vụ phụ thuộc.
- **Chỉ xem trung bình:** bỏ qua p95/p99, timeout và phân tích theo luồng. Hãy xem phân bố và cửa sổ thời gian riêng.
- **Không kiểm tra sau khi giảm tải:** dừng bài thử ngay khi burst kết thúc. Hãy quan sát backlog, pool và tài nguyên cho đến khi phục hồi.
- **Không lưu cấu hình và bằng chứng:** không thể lặp lại hoặc so sánh kết quả. Hãy lưu metadata và artifact cùng mã phiên chạy.

## 8. Mẫu đặc tả trước khi chạy

Có thể dùng mẫu sau trong kế hoạch kiểm thử. Mọi giá trị cần được thay bằng thông tin đã xác nhận của dịch vụ.

~~~yaml
test_scope:
  service: "<tên dịch vụ và luồng nghiệp vụ>"
  build: "<commit hoặc phiên bản>"
  environment: "<môi trường, topology, giới hạn tài nguyên>"
  data_profile: "<dung lượng, phân bố, trạng thái cache và snapshot>"

dependencies:
  - name: "<dependency>"
    expected_latency: "<ngưỡng hoặc phân bố>"
    timeout_retry_quota: "<cấu hình và giới hạn>"

workload:
  model: "open hoặc closed"
  normal_rate: "<request/second>"
  peak_rate: "<request/second>"
  burst_rate_and_duration: "<request/second trong bao lâu>"
  request_mix: "<tỷ lệ từng luồng nghiệp vụ>"
  payload_and_concurrency: "<kích thước dữ liệu và mức đồng thời>"

observation:
  warmup: "<thời lượng>"
  baseline: "<thời lượng và mức tải>"
  ramp_up: "<các bước tăng tải>"
  steady_state: "<thời lượng và mức tải>"
  soak: "<thời lượng và chu kỳ tác vụ cần bao phủ>"
  recovery: "<điều kiện kết thúc quan sát>"

acceptance:
  sli_slo: "<chỉ số, ngưỡng, mẫu số và cửa sổ đo>"
  data_consistency: "<quy tắc đối soát>"
  rto: "<mục tiêu thời gian phục hồi>"
  rpo: "<mục tiêu dữ liệu có thể mất>"
  stop_conditions: "<điều kiện dừng an toàn>"

evidence:
  metrics: "<dashboard và metric cần lưu>"
  logs_traces: "<nguồn log/trace>"
  run_id: "<mã phiên chạy>"
~~~

Trước khi bắt đầu, người phụ trách kiểm thử và chủ dịch vụ nên cùng xác nhận hồ sơ môi trường, nguồn gốc mức tải, cửa sổ quan sát, ngưỡng đạt và điều kiện dừng. Khi các thông tin này được ghi rõ, kết quả kiểm thử có thể được tái lập, so sánh giữa các phiên bản và dùng làm bằng chứng cho quyết định cải thiện độ tin cậy.

