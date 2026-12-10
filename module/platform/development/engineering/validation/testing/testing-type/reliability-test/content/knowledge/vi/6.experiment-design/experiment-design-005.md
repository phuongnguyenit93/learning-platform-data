# Thay đổi một yếu tố trước khi kiểm tra tương tác phức tạp

## Mục tiêu bài học

Khi kiểm thử độ tin cậy, một hệ thống có thể chịu ảnh hưởng đồng thời bởi độ trễ mạng, tải cao, lỗi dependency, giới hạn tài nguyên và chính sách retry. Nếu thay đổi tất cả yếu tố trong cùng một lần chạy, nhóm khó xác định yếu tố nào gây ra kết quả. Cách tiếp cận phù hợp là bắt đầu bằng thí nghiệm có kiểm soát: thay đổi một yếu tố chính, giữ các điều kiện còn lại ổn định, đo phản ứng và lặp lại để xác nhận.

Sau khi hiểu tác động riêng của từng yếu tố, nhóm mới thiết kế thí nghiệm kết hợp để kiểm tra tương tác giữa chúng. Bài học này hướng dẫn cách xây dựng hai giai đoạn đó cho fault injection và reliability testing.

Sau bài học, bạn có thể:

- Xác định yếu tố thử nghiệm, mức thay đổi, biến phản hồi và các điều kiện cần giữ ổn định.
- Thiết kế phép thử thay đổi một yếu tố tại một thời điểm (OFAT) để tìm tác động riêng.
- Thiết lập baseline, đối chứng, số lần lặp và thứ tự chạy nhằm giảm kết luận sai.
- Nhận biết giới hạn của OFAT và lý do cần thí nghiệm factorial khi muốn đo tương tác.
- Xây dựng ma trận thử nghiệm từ lỗi đơn lẻ đến tổ hợp lỗi có kiểm soát.
- Đánh giá kết quả bằng SLI/SLO, độ trễ, throughput, saturation, tính đúng đắn dữ liệu và bằng chứng phục hồi.

## 1. Vì sao cần thay đổi từng yếu tố trước?

Một thí nghiệm cần trả lời được câu hỏi: thay đổi nào đã tạo ra khác biệt quan sát được? Nếu cùng lúc tăng latency của dependency, giảm số worker và tăng request rate, khi hệ thống timeout ta không biết nguyên nhân chính là dependency chậm, thiếu worker hay tải vượt năng lực. Các yếu tố có thể còn khuếch đại lẫn nhau, khiến kết quả càng khó diễn giải.

Thay đổi từng yếu tố giúp:

- Xác định đường cơ sở và tác động riêng của từng loại fault.
- Ước lượng ngưỡng bắt đầu suy giảm, chẳng hạn mức latency khiến p99 vượt SLO.
- Kiểm tra một cơ chế bảo vệ cụ thể như timeout, circuit breaker hoặc bulkhead.
- Phát hiện lỗi trong chính quy trình đo trước khi tạo kịch bản phức tạp.
- Tạo dữ liệu tham chiếu để so sánh khi kết hợp nhiều yếu tố.

Ví dụ, nhóm muốn kiểm tra Order Service khi Inventory Service chậm và mạng có packet loss. Nếu đưa cả hai fault cùng lúc ngay từ đầu, nhóm khó biết timeout tăng do latency, packet loss hay do hai yếu tố cộng hưởng. Có thể đo latency riêng, packet loss riêng, rồi mới kiểm tra trường hợp kết hợp.

## 2. Xác định yếu tố và biến đo

Trước khi chạy, hãy mô tả thí nghiệm bằng các biến rõ ràng. Tránh dùng các từ chung như “tải cao”, “mạng xấu” hoặc “dịch vụ chậm” mà không có đơn vị đo.

### 2.1. Yếu tố độc lập (factor)

Yếu tố độc lập là tham số nhóm chủ động thay đổi để kiểm tra ảnh hưởng. Trong reliability testing, ví dụ gồm:

- Độ trễ bổ sung của dependency: 0, 100, 300 hoặc 800 ms.
- Tỷ lệ request lỗi: 0%, 1%, 5% hoặc 10%.
- Packet loss: 0%, 0,1% hoặc 1%.
- Tải đầu vào: 100, 200 hoặc 400 request/giây.
- Số worker: 8, 4 hoặc 2.
- Thời lượng fault: 30 giây, 2 phút hoặc 10 phút.
- Số replica còn hoạt động: 4, 3 hoặc 2.

Một yếu tố có thể có nhiều mức (*levels*). Ở giai đoạn tìm tác động riêng, chỉ thay đổi mức của một yếu tố chính trong mỗi phép so sánh; các yếu tố khác được giữ ở mức đã chọn.

### 2.2. Biến phản hồi (response)

Biến phản hồi là kết quả cần đo để đánh giá hệ thống. Không nên chỉ dùng một chỉ số nếu rủi ro có nhiều khía cạnh.

| Nhóm | Ví dụ biến phản hồi | Câu hỏi |
|---|---|---|
| Availability | Tỷ lệ request hợp lệ thành công, thời lượng unavailable | Chức năng có còn phục vụ được không? |
| Latency | p50, p95, p99 và thời gian đầu-cuối | Người dùng phải chờ bao lâu? |
| Throughput | Số thao tác hoàn tất mỗi giây | Hệ thống hoàn tất công việc với tốc độ nào? |
| Saturation | Worker/connection pool, CPU, bộ nhớ, queue depth | Tài nguyên có tiến gần giới hạn không? |
| Dependency | Timeout, retry rate, circuit breaker state | Lỗi được cô lập hay lan sang caller? |
| Data correctness | Bản ghi thiếu/trùng, lỗi idempotency, sai trạng thái | Giao dịch có còn đúng không? |
| Recovery | Thời gian phục hồi, backlog drain, RTO/RPO | Hệ thống trở lại ổn định và dữ liệu có khôi phục đúng không? |

### 2.3. Biến kiểm soát và yếu tố gây nhiễu

Biến kiểm soát là điều kiện nhóm cố định giữa các lần chạy để phép so sánh có ý nghĩa. Ví dụ:

- Phiên bản ứng dụng, cấu hình, schema và dữ liệu thử nghiệm.
- Loại request và tỷ lệ phân bố request trong workload.
- Request rate, concurrency và thời lượng tải nền.
- Kích thước dữ liệu, cache warm/cold và trạng thái kết nối ban đầu.
- Tài nguyên cấp cho môi trường, số replica và vị trí triển khai.
- Cửa sổ đo, cách lấy mẫu và nguồn telemetry.

Yếu tố gây nhiễu (*nuisance factor*) là biến động không phải mục tiêu thử nhưng có thể làm thay đổi kết quả, chẳng hạn tác vụ nền, backup chạy đồng thời, noisy neighbor, autoscaling, cache tự hết hạn hoặc tải từ nhóm khác.

Không phải yếu tố nào cũng có thể cố định hoàn toàn. Hãy ghi nhận yếu tố gây nhiễu, dùng cùng điều kiện giữa các lần chạy khi có thể và cân nhắc chạy lặp hoặc chia khối (*blocking*) để giảm ảnh hưởng của chúng.

## 3. Thiết lập baseline và đối chứng

Baseline là kết quả đo trong điều kiện tham chiếu, chưa đưa fault cần nghiên cứu vào. Đối chứng là lần chạy hoặc nhóm chạy dùng điều kiện chuẩn để so sánh với nhóm có thay đổi.

### 3.1. Baseline phải đại diện và ổn định

Trước khi đưa fault vào:

1. Xác nhận môi trường đúng phiên bản và cấu hình.
2. Nạp dữ liệu thử nghiệm và chuẩn bị trạng thái cache theo kế hoạch.
3. Chạy workload đại diện cho hành trình nghiệp vụ.
4. Chờ hệ thống ổn định qua khoảng warm-up đã định.
5. Thu thập availability, latency, throughput, tài nguyên và queue.
6. Kiểm tra giao dịch thử có kết quả đúng và dữ liệu được đối soát.

Không dùng một baseline có tải hoặc độ trễ dao động mạnh làm điểm tham chiếu. Nếu baseline không ổn định, cần tìm nguyên nhân hoặc đánh dấu lần chạy không hợp lệ trước khi tiếp tục.

### 3.2. Ghi điều kiện đối chứng

Đối chứng cần giống phép thử về môi trường, workload, thời lượng, dữ liệu và cách đo; khác biệt chính là yếu tố fault đang được nghiên cứu. Nếu workload giữa hai lần chạy khác nhau đáng kể, chênh lệch kết quả có thể đến từ tải thay vì fault.

### 3.3. Định nghĩa khoảng đo

Phân biệt rõ các giai đoạn:

- **Warm-up:** hệ thống đạt trạng thái vận hành ổn định.
- **Baseline window:** đo tham chiếu trước fault.
- **Fault window:** đưa yếu tố thử nghiệm vào và đo tác động.
- **Recovery window:** gỡ fault, theo dõi phục hồi và xử lý backlog.

Ghi timestamp của từng mốc. Không gộp cả bốn giai đoạn thành một giá trị trung bình vì có thể che mất thời điểm suy giảm và thời gian phục hồi.

## 4. Thiết kế thí nghiệm thay đổi một yếu tố (OFAT)

OFAT (*One Factor At a Time*) là cách tiếp cận trong đó nhóm thay đổi một yếu tố trong khi giữ các yếu tố khác ở mức cố định. Đây là cách đơn giản để khảo sát tác động riêng và xác định mức thử nghiệm phù hợp trước khi nghiên cứu tương tác.

### 4.1. Quy trình OFAT

1. Viết giả thuyết và xác định chức năng cần bảo vệ.
2. Chọn một yếu tố chính cùng đơn vị đo và các mức thử.
3. Xác định biến phản hồi, điều kiện kiểm soát và baseline.
4. Chạy đối chứng không có fault.
5. Thay đổi yếu tố đã chọn ở mức thấp, giữ các yếu tố khác cố định.
6. Thu thập chỉ số trong fault window và recovery window.
7. Khôi phục môi trường về trạng thái tham chiếu, xác minh không còn dư âm của lần chạy trước.
8. Lặp lại phép thử và tăng mức nếu vẫn nằm trong giới hạn an toàn.
9. So sánh với baseline, ghi ngưỡng bắt đầu suy giảm và mức độ không chắc chắn.

### 4.2. Ví dụ: chỉ thay đổi latency của dependency

Giả sử Order Service gọi Inventory Service đồng bộ. Nhóm muốn biết độ trễ của Inventory ảnh hưởng đến Order Service như thế nào.

| Lần chạy | Latency bổ sung | Request rate | Packet loss | Worker | Mục đích |
|---|---:|---:|---:|---:|---|
| C0 | 0 ms | 200 req/s | 0% | 8 | Baseline/đối chứng |
| L1 | 100 ms | 200 req/s | 0% | 8 | Tác động nhẹ |
| L2 | 300 ms | 200 req/s | 0% | 8 | Tác động vừa |
| L3 | 800 ms | 200 req/s | 0% | 8 | Tác động cao trong giới hạn |

Ở đây chỉ latency bổ sung thay đổi; request rate, packet loss và worker count được giữ nguyên. Nhóm theo dõi p95/p99, timeout rate, retry rate, throughput, pool utilization và số thao tác bị trùng.

Nếu p99 vượt SLO ở L2, hãy dừng việc tăng mức và điều tra. Không cần tiếp tục L3 chỉ để điền đủ bảng nếu đã chạm ngưỡng dừng. Sau mỗi lần chạy, gỡ fault, chờ hệ thống ổn định và đối soát giao dịch trước khi bắt đầu mức tiếp theo.

### 4.3. Ví dụ: kiểm tra riêng packet loss

Sau khi hoàn tất phép thử latency, tạo một loạt chạy khác để khảo sát packet loss. Đặt latency bổ sung về 0 ms và giữ tải, worker, phiên bản cùng workload như baseline. Thay đổi duy nhất packet loss theo các mức đã định trước.

Theo dõi retry, TCP reconnect, timeout, p95/p99 và request success. Không đồng thời tăng latency trong loạt này, vì mục tiêu là đo tác động riêng của packet loss.

## 5. Lặp lại, thứ tự chạy và độ tin cậy của kết quả

Một lần chạy có thể chịu ảnh hưởng bởi biến động ngẫu nhiên. Lặp lại giúp xác định kết quả có ổn định hay chỉ là một trường hợp bất thường.

### 5.1. Số lần lặp

Không có một số lần lặp cố định phù hợp cho mọi thí nghiệm. Chọn số lần dựa trên độ biến động, chi phí chạy, mức độ rủi ro và độ chính xác cần thiết. Với thử nghiệm ban đầu, có thể chạy vài lần để phát hiện sai khác lớn; nếu kết quả gần ngưỡng SLO hoặc dao động mạnh, cần thêm lần chạy hoặc phương pháp phân tích phù hợp.

Ghi lại từng kết quả riêng. Không chỉ lưu giá trị trung bình; cần xem phân bố, khoảng dao động và các lần chạy bất thường. Với latency, các phân vị như p95/p99 thường có ý nghĩa hơn trung bình.

### 5.2. Thứ tự chạy và hiệu ứng thứ tự

Nếu luôn chạy mức thấp trước, mức cao sau, kết quả có thể bị ảnh hưởng bởi nhiệt độ hệ thống, cache, garbage collection, autoscaling hoặc tải nền thay đổi theo thời gian. Có thể:

- Chạy đối chứng ở đầu và cuối loạt thử để kiểm tra baseline có trôi không.
- Ngẫu nhiên hóa thứ tự các mức khi việc đó an toàn và không tạo carry-over giữa các lần chạy.
- Chia thử nghiệm thành các khối thời gian tương đồng nếu môi trường có biến động theo giờ.
- Đảm bảo trạng thái phục hồi và dữ liệu đã sạch trước lần chạy tiếp theo.

Không ngẫu nhiên hóa một cách máy móc nếu mức fault cao có thể làm hỏng dữ liệu hoặc ảnh hưởng các lần chạy sau. Trong trường hợp đó, dùng môi trường độc lập hoặc quy trình reset được kiểm chứng.

### 5.3. Phục hồi giữa các lần chạy

Fault đã gỡ không có nghĩa hệ thống đã trở về baseline. Trước lần chạy tiếp theo, xác minh:

- Queue và backlog đã về ngưỡng tham chiếu.
- Connection pool, worker và circuit breaker ở trạng thái dự kiến.
- Replica đã đồng bộ và không còn replication lag bất thường.
- Dữ liệu thử nghiệm được đối soát, không còn giao dịch dở dang.
- Cache được đưa về trạng thái nhất quán với kế hoạch thử.
- SLI/SLO và workload trở lại vùng baseline.

Nếu không thể khôi phục trạng thái ban đầu, hãy ghi nhận carry-over và không so sánh trực tiếp kết quả như thể điều kiện giống nhau.

## 6. Giới hạn của OFAT và nguy cơ bỏ sót tương tác

OFAT giúp hiểu tác động riêng, nhưng không đủ để phát hiện mọi tương tác giữa các yếu tố. Một yếu tố có thể gần như không ảnh hưởng khi đứng riêng, nhưng trở nên nghiêm trọng khi kết hợp với yếu tố khác.

Ví dụ:

- Thêm 200 ms latency không làm hệ thống vi phạm SLO khi tải thấp.
- Tăng tải từ 100 lên 300 request/giây cũng chưa gây lỗi khi dependency bình thường.
- Nhưng khi vừa có 200 ms latency vừa có tải 300 request/giây, worker pool có thể đầy và p99 tăng mạnh.

Nếu chỉ chạy OFAT, nhóm có thể kết luận cả hai yếu tố đều an toàn. Thực tế, tương tác giữa chúng mới tạo ra rủi ro.

OFAT còn có một giới hạn khác: khi nhiều yếu tố có ảnh hưởng đồng thời và có xu hướng phi tuyến, kết quả của từng yếu tố ở một mức tham chiếu không mô tả được toàn bộ vùng hoạt động. Vì vậy, OFAT nên được dùng như giai đoạn khảo sát và xác minh cơ chế cơ bản, không phải bằng chứng rằng mọi tổ hợp đều an toàn.

## 7. Chuyển từ yếu tố đơn sang kiểm tra tương tác

Sau khi đã đo riêng từng yếu tố và chọn được các mức có ý nghĩa, nhóm có thể thiết kế thí nghiệm kết hợp. Một cách phổ biến là thiết kế factorial, trong đó các tổ hợp mức của nhiều yếu tố được chạy có chủ đích.

### 7.1. Ví dụ thiết kế 2 × 2

Giả sử có hai yếu tố:

- **A – Latency bổ sung:** thấp (0 ms) hoặc cao (300 ms).
- **B – Request rate:** thấp (100 req/s) hoặc cao (300 req/s).

Thiết kế 2 × 2 có bốn tổ hợp:

| Lần chạy | Latency (A) | Request rate (B) | Ý nghĩa |
|---|---:|---:|---|
| T1 | 0 ms | 100 req/s | Cả hai thấp – baseline |
| T2 | 300 ms | 100 req/s | Chỉ latency cao |
| T3 | 0 ms | 300 req/s | Chỉ tải cao |
| T4 | 300 ms | 300 req/s | Cả latency và tải cao |

Các mức phải được chọn dựa trên kết quả khảo sát đơn lẻ và giới hạn an toàn. Trong thiết kế thực tế, có thể cần nhiều mức, nhiều lần lặp và các yếu tố kiểm soát bổ sung.

### 7.2. Nhận biết tương tác

Giả sử biến phản hồi là p99 latency. Tác động của latency bổ sung ở tải thấp được tính bằng chênh lệch T2 − T1. Tác động của latency bổ sung ở tải cao là T4 − T3.

Nếu hai chênh lệch khác nhau đáng kể, điều đó gợi ý latency và tải có tương tác. Có thể biểu diễn phần tương tác đơn giản:

\[
I_{AB} = (Y_{T4}-Y_{T3})-(Y_{T2}-Y_{T1})
\]

Trong đó `Y` là giá trị phản hồi, chẳng hạn p99 latency, timeout rate hoặc throughput. Nếu `I_AB` khác 0 đáng kể so với biến động đo, tác động của A phụ thuộc vào mức B. Với các chỉ số mà giá trị thấp là tốt, chẳng hạn latency, cần diễn giải dấu và độ lớn theo đúng định nghĩa phản hồi.

Không nên kết luận tương tác chỉ từ một lần chạy hoặc một chênh lệch nhỏ hơn độ dao động tự nhiên. Hãy lặp lại, xem phân bố và dùng phương pháp phân tích phù hợp với dữ liệu.

### 7.3. Khi nào dùng factorial hoặc thiết kế khác?

Thiết kế factorial phù hợp khi muốn ước lượng tác động chính và tương tác giữa một số yếu tố. Nếu có quá nhiều yếu tố, số tổ hợp tăng nhanh. Có thể dùng thiết kế phân số (*fractional factorial*) hoặc phương pháp thiết kế thí nghiệm khác để sàng lọc, nhưng cần hiểu rằng một số hiệu ứng có thể bị alias/confound.

Lựa chọn thiết kế phụ thuộc câu hỏi nghiên cứu, số yếu tố, mức thử, chi phí, rủi ro và khả năng khôi phục môi trường. Không cần dùng thiết kế phức tạp cho mọi bài test; chỉ mở rộng khi có giả thuyết tương tác cụ thể hoặc kết quả OFAT cho thấy nguy cơ.

## 8. Ví dụ tổng hợp: kiểm tra latency, tải và số worker

Giả sử Order Service gọi Inventory Service và có worker pool cố định. Nhóm nghi ngờ ba yếu tố ảnh hưởng đến khả năng hoàn tất đơn:

- Latency của Inventory Service.
- Request rate đến Order Service.
- Số worker đồng thời.

### 8.1. Giai đoạn một: khảo sát riêng

Giữ hai yếu tố ở mức tham chiếu và thay đổi yếu tố còn lại:

| Loạt thử | Yếu tố thay đổi | Các điều kiện giữ cố định | Kết quả cần tìm |
|---|---|---|---|
| A | Latency dependency | Tải 150 req/s, 8 worker | Ngưỡng latency làm p99 hoặc timeout vượt mục tiêu |
| B | Request rate | Latency 0 ms bổ sung, 8 worker | Điểm throughput bão hòa và queue bắt đầu tăng |
| C | Worker count | Latency 0 ms bổ sung, tải 150 req/s | Mức worker tối thiểu trước khi throughput suy giảm |

Giai đoạn này giúp xác định vùng mức thử có ý nghĩa. Nếu latency 800 ms đã làm hệ thống vi phạm SLO ở tải tham chiếu, không cần dùng mức đó trong mọi tổ hợp sau.

### 8.2. Giai đoạn hai: kiểm tra tương tác

Sau khảo sát, nhóm chọn hai mức hợp lý cho latency và request rate để chạy factorial 2 × 2. Có thể thêm worker count thành yếu tố thứ ba nếu giả thuyết cho rằng giới hạn worker làm tăng tương tác. Với ba yếu tố hai mức, thiết kế đầy đủ có 8 tổ hợp.

Mỗi tổ hợp cần cùng workload mix, thời lượng đo, phiên bản, dữ liệu và cách lấy telemetry. Nếu tổ hợp nào có nguy cơ vượt ngưỡng dừng, cần giới hạn hoặc bỏ qua theo quy tắc an toàn đã định trước.

### 8.3. Diễn giải và quyết định

Kết quả cần trả lời:

- Yếu tố nào có tác động riêng rõ nhất?
- Có cặp yếu tố nào làm p99, error rate hoặc queue tăng vượt mức cộng gộp dự kiến không?
- Cơ chế bảo vệ nào giới hạn được ảnh hưởng?
- Luồng độc lập có tiếp tục hoạt động khi dependency chậm không?
- Sau khi gỡ fault, backlog và dữ liệu có trở lại trạng thái đúng không?

Nếu có tương tác đáng kể, hãy bổ sung kịch bản kiểm thử hoặc thay đổi giới hạn timeout, retry, pool và backpressure rồi chạy lại thí nghiệm có kiểm soát.

## 9. Định nghĩa tiêu chí đạt và điều kiện dừng

Tiêu chí đạt phải được xác định trước khi xem kết quả để tránh thay đổi cách đánh giá theo kết quả mong muốn.

Ví dụ tiêu chí có thể gồm:

- Availability SLI không thấp hơn mục tiêu trong fault window.
- p95/p99 không vượt ngưỡng đã định.
- Throughput hoàn tất không giảm quá mức chấp nhận.
- Queue depth và tuổi backlog không vượt giới hạn.
- Retry rate nằm trong retry budget.
- Circuit breaker, bulkhead và backpressure hoạt động theo cấu hình.
- Không có thao tác bị mất hoặc xử lý trùng ngoài chính sách.
- Chức năng phục hồi trong RTO và dữ liệu khôi phục đáp ứng RPO.

Điều kiện dừng cần bao gồm error rate, latency, queue depth, tài nguyên, phạm vi fault và dấu hiệu bất thường dữ liệu. Dừng ngay khi vượt giới hạn an toàn đã phê duyệt hoặc mất telemetry cần thiết để kiểm soát bài thử.

## 10. Thu thập và phân tích kết quả

### 10.1. Ghi dữ liệu theo từng lần chạy

Mỗi lần chạy cần lưu:

- ID thí nghiệm, ID lần chạy, phiên bản ứng dụng và cấu hình.
- Yếu tố được thay đổi, mức, đơn vị và thời điểm bắt đầu/kết thúc.
- Các yếu tố kiểm soát và trạng thái baseline.
- Workload mix, request rate, concurrency và dữ liệu thử nghiệm.
- Metric theo thời gian, log, trace và correlation/operation ID.
- Kết quả đối soát, điều kiện dừng và thời điểm phục hồi.

Không chỉ lưu một ảnh dashboard cuối bài. Dữ liệu theo thời gian giúp xác định lúc fault có hiệu lực, lúc bắt đầu suy giảm và thời điểm phục hồi.

### 10.2. So sánh với baseline

Với mỗi biến phản hồi, so sánh từng lần chạy với baseline tương ứng. Có thể dùng chênh lệch tuyệt đối, tỷ lệ thay đổi hoặc phân bố theo thời gian. Cần nêu rõ đơn vị và chiều tốt/xấu của chỉ số.

Ví dụ, p99 tăng từ 250 ms lên 600 ms là tăng 350 ms, tương đương 140%. Throughput hoàn tất giảm từ 200 xuống 170 operation/giây là giảm 15%. Không dùng các con số này riêng lẻ để kết luận nếu workload hoặc trạng thái môi trường giữa hai lần chạy khác nhau.

### 10.3. Phân tích độ biến động

Nếu các lần chạy cho kết quả khác nhau, kiểm tra yếu tố gây nhiễu như autoscaling, cache, tác vụ nền, network jitter và dữ liệu. Có thể báo cáo median, khoảng phân vị hoặc khoảng tin cậy khi có đủ dữ liệu và phương pháp phù hợp.

Nếu kết quả sát ngưỡng SLO, đừng chỉ làm tròn số rồi kết luận pass. Cần xem độ biến động và mức độ chắc chắn, sau đó quyết định có cần thêm lần chạy hay không.

## 11. Liên hệ với SLI/SLO, RTO và RPO

Thí nghiệm một yếu tố và thí nghiệm tương tác đều cần gắn với mục tiêu dịch vụ:

- **Availability SLI:** tỷ lệ request nghiệp vụ hợp lệ thành công hoặc thời lượng chức năng khả dụng.
- **Latency SLI:** p95/p99 trong từng giai đoạn baseline, fault và recovery.
- **Throughput:** số thao tác hoàn tất, không chỉ số request được tiếp nhận.
- **Saturation:** mức sử dụng worker, connection, CPU, bộ nhớ và queue.
- **Correctness/consistency:** số bản ghi thiếu/trùng, trạng thái sai hoặc thời gian hội tụ.
- **RTO:** thời gian từ mốc sự cố đến khi chức năng đầu-cuối phục hồi ổn định.
- **RPO:** độ lùi của điểm dữ liệu khôi phục so với mốc tham chiếu.

Một yếu tố có thể không làm availability giảm nhưng vẫn làm latency vượt SLO. Một tổ hợp có thể giữ request success ở mức cao nhờ retry nhưng làm throughput giảm, queue tăng và dữ liệu được xử lý lặp. Vì vậy, phải xem nhiều SLI và xác minh dữ liệu sau phục hồi.

## 12. Mẫu kế hoạch thí nghiệm

```yaml
experiment: order_dependency_reliability
objective: identify_latency_effect_before_interaction_test
scope:
  environment: isolated-test
  service: order-api
  dependency: inventory-service
baseline:
  request_rate: 200rps
  concurrency: 100
  worker_count: 8
  added_latency: 0ms
  packet_loss: 0%
factor:
  name: added_dependency_latency
  levels: [0ms, 100ms, 300ms, 800ms]
controlled_variables:
  - request_rate
  - concurrency
  - worker_count
  - workload_mix
  - application_version
responses:
  - availability
  - latency_p95
  - latency_p99
  - completed_throughput
  - retry_rate
  - queue_depth
  - duplicate_operations
replication:
  runs_per_level: 3
  recovery_between_runs: true
stop_conditions:
  max_error_rate: defined-by-test-owner
  max_queue_depth: defined-by-test-owner
  stop_on_data_integrity_error: true
recovery:
  verify_end_to_end: true
  reconcile_operations: true
  measure_rto_rpo: true
```

Đây là mẫu minh họa về cấu trúc kế hoạch. Cú pháp và ngưỡng phải được điều chỉnh theo test harness, SLO, tải đại diện và giới hạn an toàn của môi trường. `runs_per_level` là số lần lặp minh họa, không phải quy tắc cố định.

## 13. Những sai lầm thường gặp

- **Thay đổi nhiều yếu tố trong lần chạy đầu:** không biết yếu tố nào tạo ra kết quả.
- **Không có baseline:** thiếu mốc tham chiếu để đo tác động.
- **Không giữ workload ổn định:** chênh lệch tải bị nhầm với tác động fault.
- **Chỉ chạy một lần:** kết luận có thể dựa trên biến động ngẫu nhiên.
- **Không phục hồi giữa các lần chạy:** backlog hoặc cache của lần trước ảnh hưởng lần sau.
- **Luôn chạy mức thấp trước mức cao:** có thể bị ảnh hưởng bởi hiệu ứng thứ tự và tải nền trôi.
- **Cho rằng OFAT phát hiện được mọi tương tác:** bỏ sót trường hợp hai yếu tố chỉ gây lỗi khi kết hợp.
- **Kết hợp quá nhiều yếu tố quá sớm:** kết quả khó giải thích và khó tìm nguyên nhân.
- **Chỉ so sánh giá trị trung bình:** bỏ sót tail latency, phân bố và các lần chạy bất thường.
- **Đổi tiêu chí đạt sau khi xem kết quả:** làm mất tính khách quan của thí nghiệm.
- **Chỉ kiểm tra khi fault đang bật:** bỏ qua backlog, dữ liệu và thời gian phục hồi.

## 14. Checklist hoàn thành

- [ ] Đã viết giả thuyết và câu hỏi thí nghiệm cụ thể.
- [ ] Đã xác định yếu tố độc lập, các mức và đơn vị đo.
- [ ] Đã xác định biến phản hồi liên quan đến availability, latency, throughput và correctness.
- [ ] Đã thiết lập baseline và điều kiện đối chứng ổn định.
- [ ] Đã ghi các biến kiểm soát và yếu tố gây nhiễu.
- [ ] Đã thay đổi một yếu tố chính trong giai đoạn khảo sát ban đầu.
- [ ] Đã lặp lại phép thử và kiểm tra hiệu ứng thứ tự/carry-over.
- [ ] Đã phục hồi, đối soát dữ liệu và xác nhận baseline trước lần chạy kế tiếp.
- [ ] Đã nêu rõ giới hạn OFAT và giả thuyết tương tác cần kiểm tra.
- [ ] Đã chọn thiết kế factorial hoặc thiết kế phù hợp khi cần đo tương tác.
- [ ] Đã xác định tiêu chí đạt, điều kiện dừng và cách lưu bằng chứng.
- [ ] Đã đối chiếu kết quả với SLI/SLO, RTO/RPO và tính đúng đắn dữ liệu.

Thay đổi từng yếu tố giúp hiểu tác động riêng và tạo baseline đáng tin cậy cho thí nghiệm. Khi các yếu tố đơn lẻ đã được khảo sát, thiết kế kết hợp có chủ đích sẽ cho biết chúng tương tác ra sao. Cách làm theo từng giai đoạn giúp kết quả fault injection dễ giải thích, tái lập và chuyển thành cải tiến cụ thể cho độ tin cậy của hệ thống.
