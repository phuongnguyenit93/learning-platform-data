# Đo baseline trước khi gây lỗi để có cơ sở so sánh

## Mục tiêu

Một kết quả kiểm thử chỉ cho biết điều gì đã xảy ra trong một điều kiện cụ thể. Để biết fault injection hoặc failover đã làm hệ thống suy giảm bao nhiêu, nhóm cần biết hệ thống hoạt động ra sao trước khi fault xuất hiện. Baseline là bộ số đo tham chiếu được thu thập trong điều kiện bình thường đã xác định, dùng để so sánh với giai đoạn có lỗi và giai đoạn phục hồi.

Nếu không có baseline đáng tin cậy, nhóm khó phân biệt tác động do fault với biến động vốn có của workload, môi trường hoặc pipeline đo lường. Ví dụ, p99 latency tăng từ 500 ms lên 900 ms có thể là tác động của database chậm, nhưng cũng có thể do tải đầu vào tăng, cache vừa bị làm lạnh hoặc một batch job bắt đầu chạy cùng lúc. Baseline giúp xác định điểm xuất phát và các điều kiện cần giữ tương đương.

Bài học này thuộc chương **Workload và baseline** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách xác định phạm vi baseline, chọn chỉ số, chuẩn hóa workload, thu thập dữ liệu trước fault, đánh giá biến động và dùng kết quả để so sánh khi kiểm thử lỗi phụ thuộc, quá tải, chạy dài hạn, failover và phục hồi theo RTO/RPO.

## 1. Baseline là gì và dùng để trả lời câu hỏi nào?

Baseline là tập dữ liệu tham chiếu được đo khi hệ thống ở trạng thái vận hành bình thường theo một workload, cấu hình, dữ liệu và cửa sổ thời gian đã xác định. Baseline không phải một con số cố định vĩnh viễn; nó gắn với phiên bản ứng dụng, môi trường, cấu hình, đặc tính tải và thời điểm đo.

Baseline giúp trả lời các câu hỏi:

- Hệ thống hoàn thành request, task và journey với tỷ lệ nào trước fault?
- Latency và throughput bình thường nằm trong dải nào?
- CPU, memory, connection pool, queue và replication lag thường biến động ra sao?
- Những chỉ số nào đã gần giới hạn ngay cả trước khi gây lỗi?
- Khi fault xuất hiện, chỉ số nào thay đổi đầu tiên và thay đổi bao nhiêu?
- Sau khi gỡ fault, hệ thống đã trở lại mức nền hay chỉ trở lại một trạng thái suy giảm ổn định?
- Lần chạy mới có thể so sánh với lần trước hay điều kiện đã thay đổi?

Cần phân biệt baseline với SLO:

- **Baseline** mô tả hành vi quan sát được trong điều kiện đo cụ thể.
- **SLI** là chỉ số đo một thuộc tính dịch vụ theo định nghĩa đã thống nhất.
- **SLO** là mục tiêu đặt cho SLI trong phạm vi và cửa sổ xác định.

Baseline có thể đạt hoặc không đạt SLO. Nếu hệ thống đã có error ratio cao trước khi fault, không nên coi đó là trạng thái tham chiếu khỏe mạnh chỉ vì số liệu ổn định. Báo cáo cần nêu rõ baseline có đáp ứng mục tiêu hay không.

### Baseline không phải một lần chụp ảnh metric

Một snapshot tại một thời điểm có thể bỏ qua dao động, chu kỳ tải và lỗi hiếm. Baseline nên gồm chuỗi quan sát đủ dài để hiểu phân phối và biến động thông thường. Với latency, cần có histogram hoặc dữ liệu đủ để tính phân vị; với queue, cần có cả depth, age và tốc độ enqueue/completion; với dữ liệu, cần có trạng thái và các bất biến có thể đối soát.

Một baseline hữu ích có tối thiểu:

1. Mục tiêu và phạm vi nghiệp vụ.
2. Workload và dữ liệu đầu vào.
3. Phiên bản, cấu hình và topology.
4. Thời gian warm-up và cửa sổ đo.
5. SLI và metric tài nguyên.
6. Số lượng mẫu và độ đầy đủ telemetry.
7. Kết quả, độ biến động và giới hạn so sánh.

## 2. Xác định câu hỏi kiểm thử trước khi chọn baseline

Không nên thu thập mọi metric có thể có rồi mới tìm cách diễn giải. Hãy bắt đầu từ giả thuyết và loại fault sẽ được thử.

Ví dụ:

- Nếu muốn kiểm tra database fail-slow, baseline cần latency query, connection pool wait, API latency, timeout, throughput và queue age.
- Nếu muốn kiểm tra worker fail-stop, baseline cần task completion rate, queue age, số worker, retry, dead-letter và trạng thái tác vụ.
- Nếu muốn kiểm tra failover database, baseline cần replication lag, tốc độ ghi, giao dịch đã xác nhận, độ trễ đọc/ghi và trạng thái primary/replica.
- Nếu muốn kiểm tra quá tải, baseline cần workload thực tế, throughput, latency, saturation và headroom của các dependency.
- Nếu muốn kiểm tra chạy dài hạn, baseline cần xu hướng memory, connection, file descriptor, queue, log growth và các tác vụ định kỳ.

Mỗi phép đo cần gắn với câu hỏi cụ thể. Ví dụ, CPU có thể giúp giải thích saturation nhưng không đủ để xác định người dùng có hoàn tất thanh toán hay không. Nếu mục tiêu là bảo vệ hành trình thanh toán, phải đo kết quả nghiệp vụ và trạng thái giao dịch cùng với metric hạ tầng.

### Viết giả thuyết so sánh

Một giả thuyết tốt nêu điều kiện và tín hiệu dự kiến:

> Khi thêm độ trễ có kiểm soát vào database, p99 latency của API tạo đơn sẽ tăng, connection pool wait có thể tăng và task completion rate có thể giảm; sau khi gỡ fault, các chỉ số phải trở lại dải baseline và giao dịch thử phải được đối soát đầy đủ.

Từ giả thuyết này, nhóm biết cần đo gì trước, trong và sau fault. Không cần thêm metric không liên quan nếu chúng không giúp xác minh hoặc chẩn đoán giả thuyết.

## 3. Xác định phạm vi và điều kiện baseline

Baseline chỉ có ý nghĩa khi người đọc biết nó đại diện cho phần nào của hệ thống. Trước khi chạy, xác định rõ:

| Chiều | Cần ghi | Ví dụ |
|---|---|---|
| Hành trình | Mục tiêu nghiệp vụ được đo | Tạo đơn và xác nhận thanh toán |
| Thành phần | Service và dependency trong luồng | Gateway, order service, database, broker, worker |
| Đơn vị đo | Request, task hay journey | Logical request tạo đơn và task xác nhận |
| Môi trường | Topology và giới hạn tài nguyên | 4 instance, một zone, database replica |
| Phiên bản | Ứng dụng và dependency | Build ID, schema version, cấu hình |
| Dữ liệu | Dung lượng và phân bố | Số đơn thử, tenant, hot/cold records |
| Workload | Tốc độ, concurrency, tỷ lệ đọc/ghi | 300 request/giây, 40% đọc, 60% ghi |
| Thời gian | Warm-up và cửa sổ đo | 10 phút warm-up, 20 phút baseline |
| Điều kiện nền | Batch, backup, autoscaling | Không chạy backup hoặc ghi rõ thời điểm |
| Quan sát | Nguồn metric/log/trace | Dashboard, histogram, event và audit |

Không nên mô tả workload chỉ bằng một con số request/giây. Cùng 300 request/giây nhưng khác endpoint mix, payload, tenant skew, cache hit ratio và concurrency có thể tạo tải rất khác.

### Phân biệt điều kiện cố định và điều kiện biến động

Điều kiện cố định cần được giữ giống nhau giữa baseline và fault run nếu mục tiêu là cô lập tác động của fault:

- Phiên bản ứng dụng và schema.
- Cấu hình timeout, retry và pool.
- Dataset và trạng thái cache đã định nghĩa.
- Workload profile và load generator.
- Topology, resource limit và số instance.
- Cửa sổ đo và cách tính SLI.

Một số điều kiện có thể biến động tự nhiên như traffic nền hoặc hoạt động hệ điều hành. Cần đo và ghi nhận chúng để biết liệu lần chạy có thể so sánh trực tiếp hay cần chuẩn hóa hoặc chạy lại.

## 4. Thiết kế workload baseline có tính đại diện

Workload baseline phải phản ánh hoạt động cần kiểm tra. Nếu workload quá đơn giản, baseline có thể đẹp nhưng không giúp giải thích sự cố trong điều kiện thực tế.

### Những thành phần của workload

- **Arrival rate:** số request hoặc task được tạo trong một đơn vị thời gian.
- **Concurrency:** số hoạt động đồng thời.
- **Think time:** khoảng nghỉ giữa thao tác của một người dùng hoặc client.
- **Request mix:** tỷ lệ giữa endpoint và loại giao dịch.
- **Payload distribution:** kích thước và cấu trúc dữ liệu gửi/nhận.
- **Read/write mix:** tỷ lệ đọc, tạo, cập nhật và xóa.
- **Tenant/key distribution:** cách tải phân bố giữa tenant, tài khoản hoặc partition.
- **Burst pattern:** đợt tăng tải đột ngột hoặc tải theo chu kỳ.
- **Background work:** batch, scheduler, backup, consumer và tác vụ định kỳ.
- **Retry behavior:** retry vốn có của client hoặc service trong điều kiện bình thường.

Nên ghi cả workload dự kiến và workload thực tế đạt được. Nếu load generator không tạo đủ request, baseline phản ánh năng lực generator chứ chưa chắc phản ánh hệ thống.

### Closed workload và open workload

Hai mô hình tạo tải phổ biến có hành vi khác nhau:

- **Closed workload:** một số lượng client cố định gửi request mới sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ phát request có thể tự giảm.
- **Open workload:** request được phát theo tốc độ đã đặt, ít phụ thuộc vào thời gian phản hồi trước đó. Khi hệ thống chậm, số request đang chờ có thể tăng.

Closed workload phù hợp với một số mô hình người dùng đồng thời; open workload hữu ích khi muốn mô phỏng arrival rate độc lập với latency. Nếu mục tiêu là đo khả năng chịu một tốc độ đầu vào cố định, cần tránh coordinated omission: hệ thống chậm làm generator gửi ít request hơn, khiến latency quan sát bị đánh giá thấp.

Ghi rõ mô hình workload và cách generator xử lý request bị chậm. Không so sánh trực tiếp kết quả closed-loop và open-loop như thể chúng có cùng semantics.

### Workload phải giữ được đặc tính dữ liệu

Ví dụ, một API tra cứu đơn hàng có thể rất nhanh khi mọi đơn đều nằm trong cache. Nếu fault run dùng cache lạnh còn baseline dùng cache nóng, mức tăng latency không chỉ do fault. Cần quyết định trạng thái cache cần đo:

- Cold-cache baseline.
- Warm-cache steady-state baseline.
- Cache eviction hoặc cache dependency failure baseline riêng.

Nếu hệ thống mục tiêu có tenant skew hoặc hot key, dữ liệu thử cần giữ được mức skew phù hợp. Dataset chỉ có các key phân bố đều có thể bỏ sót contention trong production.

## 5. Chuẩn bị môi trường và trạng thái ban đầu

Trước khi đo baseline, xác nhận môi trường đã ở trạng thái có thể đánh giá.

### Kiểm tra trước khi chạy

- Các service và dependency cần thiết đã sẵn sàng.
- Phiên bản và cấu hình đúng với kế hoạch.
- Số instance, worker, broker và replica đúng topology được khai báo.
- Health check không có lỗi chưa giải thích.
- Database migration và schema ở trạng thái dự kiến.
- Queue không còn backlog cũ ngoài phạm vi.
- Không có fault rule, network proxy hoặc mock behavior từ thí nghiệm trước.
- Cache được làm nóng hoặc làm lạnh theo thiết kế.
- Tập dữ liệu thử được tạo và kiểm tra tính hợp lệ.
- Metric, log, trace và alert pipeline đang thu thập dữ liệu.
- Đồng hồ và timestamp đủ nhất quán để dựng timeline.
- Load generator có đủ capacity và đã kiểm tra kết nối.

Nếu phát hiện một điều kiện không đúng, hãy sửa hoặc ghi rõ ảnh hưởng trước khi chạy. Không nên bắt đầu baseline khi môi trường vẫn còn fault từ lần thử trước hoặc có task chưa rõ kết quả.

### Baseline control

Một lần chạy control là phép đo không có fault, dùng cùng workload và điều kiện với lần chạy thử nghiệm. Có thể chạy control trước và sau một nhóm thử để nhận biết drift của môi trường.

Nếu baseline trước fault và control sau fault khác nhau đáng kể dù không có fault trong control, có thể môi trường đã thay đổi, dữ liệu đã nóng lên, dependency đang có tải nền hoặc pipeline đo bị lệch. Khi đó, so sánh đơn giản trước/sau không đủ để quy kết nguyên nhân.

## 6. Chọn chỉ số baseline theo nhiều lớp

Một baseline đáng tin nên kết hợp kết quả dịch vụ, hiệu năng, tài nguyên, dependency, queue và dữ liệu.

### SLI và kết quả nghiệp vụ

| Chỉ số | Định nghĩa cần chốt | Vai trò trong baseline |
|---|---|---|
| Request success ratio | Good logical requests / eligible logical requests | Mức hoàn thành request trước fault |
| Task completion ratio | Task đạt trạng thái cuối / task đủ điều kiện | Độ tin cậy của xử lý nền |
| Journey success ratio | Journey đạt kết quả nghiệp vụ / journey đủ điều kiện | Kết quả người dùng thực sự nhận |
| Error ratio | Bad events / eligible events | Mức lỗi bình thường |
| Timeout rate | Logical operation hết deadline / eligible operations | Mức timeout vốn có |
| Data invariant violations | Số vi phạm được xác nhận | Tính đúng đắn dữ liệu |
| Duplicate effect count | Số tác dụng nghiệp vụ trùng | Kiểm tra idempotency |

Định nghĩa good và eligible phải rõ. Không loại timeout hoặc lỗi dependency khỏi mẫu số nếu người dùng thực sự bị ảnh hưởng trong phạm vi SLI.

### Latency và throughput

- p50, p95 và p99 cho từng hành trình hoặc endpoint quan trọng.
- Throughput thành công, không chỉ số request được phát.
- Thời gian queue wait và task end-to-end.
- Dependency latency theo từng lời gọi.
- Thời gian hoàn tất hành trình từ điểm bắt đầu tới kết quả cuối.

Nên lưu histogram hoặc phân phối quan sát để có thể tính lại percentile. Không lấy trung bình p95 của từng instance để suy ra p95 toàn hệ thống.

### Tài nguyên và saturation

Theo dõi CPU, throttling, memory, heap, GC pause, connection pool, thread, file descriptor, disk I/O và network. Đặt ngữ cảnh cho từng chỉ số: giá trị hiện tại, giới hạn cấu hình, headroom và xu hướng theo thời gian.

Một CPU utilization 80% có ý nghĩa khác nếu service có 20% headroom còn lại so với một container đã bị throttling. Ghi cả limit và saturation signal thay vì chỉ ghi phần trăm.

### Queue và dependency

Đối với queue, lưu depth, oldest message age, enqueue rate, completion rate, retry, dead-letter và worker count. Đối với dependency, lưu success ratio, latency, timeout, connection error, circuit breaker state và rate limit.

Với database/replica, thêm replication lag, transaction rate, lock wait, query latency và số giao dịch đã xác nhận trong cửa sổ baseline.

### Chất lượng dữ liệu và telemetry

Ghi số lượng bản ghi thử, trạng thái giao dịch, version, checksum hoặc các bất biến có thể đối chiếu. Xác minh telemetry không có khoảng trống đáng kể; không coi không có mẫu là không có lỗi.

## 7. Thu thập baseline theo giai đoạn

Không nên bắt đầu tính baseline ngay khi load generator vừa bật. Tách rõ startup, warm-up và measurement.

~~~text
Chuẩn bị môi trường
       |
       v
Kiểm tra health và telemetry
       |
       v
Khởi động workload
       |
       v
Warm-up / ổn định cache và pool
       |
       v
Đánh dấu baseline window
       |
       v
Thu thập SLI, latency, tài nguyên, queue, dependency
       |
       v
Kiểm tra chất lượng dữ liệu
       |
       v
Lưu baseline và cấu hình lần chạy
       |
       v
Bắt đầu fault injection
~~~

### Startup và warm-up

Startup bao gồm khởi tạo tiến trình, nạp cấu hình và kết nối dependency. Warm-up đưa cache, JIT, connection pool và worker vào trạng thái đại diện.

Điều kiện kết thúc warm-up nên dựa trên tín hiệu, ví dụ:

- Số instance đã ổn định.
- Cache hit ratio nằm trong dải dự kiến.
- Connection pool không còn tăng nhanh.
- Throughput và latency không còn biến động chỉ do khởi động.
- Queue cũ đã được xử lý.
- Không có migration hoặc tác vụ nền ngoài kế hoạch.

Warm-up không được kéo dài vô hạn chỉ để đạt một đồ thị đẹp. Nếu hệ thống không thể ổn định trong thời gian cho phép, đó là kết quả cần ghi nhận.

### Baseline window

Cửa sổ baseline là khoảng thời gian được dùng để tổng hợp dữ liệu tham chiếu. Chọn thời lượng dựa trên:

- Số lượng request/task cần để tính tỷ lệ và percentile.
- Chu kỳ workload.
- Mức độ dao động tự nhiên.
- Các tác vụ nền cần bao phủ.
- Mục tiêu của fault sắp thực hiện.

Một cửa sổ 5 phút có thể đủ để quan sát latency ở tải cao, nhưng không đủ để đánh giá lỗi tích lũy hoặc chu kỳ backup theo giờ. Ghi rõ cửa sổ và lý do chọn.

### Lặp lại baseline

Một lần chạy có thể bị ảnh hưởng bởi noise hoặc điều kiện ngẫu nhiên. Với thí nghiệm cần so sánh định lượng, nên có nhiều lần chạy baseline hoặc control để ước lượng biến động tự nhiên.

Không phải lúc nào cũng cần lặp lại cùng một bài nhiều lần. Nếu chi phí cao, có thể dùng một cửa sổ dài hơn và bổ sung control run theo kế hoạch. Báo cáo phải ghi số lần chạy và mức độ tin cậy của so sánh.

## 8. Đánh giá biến động và xác định dải baseline

Baseline nên được biểu diễn bằng dải hoặc phân phối thay vì chỉ một giá trị trung bình.

### Giá trị trung tâm và phân vị

Với latency, lưu median/p50, p95, p99 và số mẫu. Với throughput, lưu trung bình theo cửa sổ, min/max và độ dao động. Với resource, lưu median, peak, percentile và xu hướng.

Ví dụ:

| Metric | Baseline median | Baseline p95 | Baseline peak | Ghi chú |
|---|---:|---:|---:|---|
| API latency | 180 ms | 420 ms | 900 ms | 100.000 logical requests |
| CPU | 48% | 62% | 76% | 4 application instances |
| Memory | 2,1 GB | 2,3 GB | 2,5 GB | Sau warm-up |
| Queue age | 4 s | 12 s | 18 s | Task processing |
| DB query latency | 12 ms | 35 ms | 90 ms | Cùng dataset thử |

Các con số chỉ minh họa cách trình bày. Peak rất nhạy với outlier; cần giữ dữ liệu thô hoặc histogram để điều tra và không dùng peak đơn lẻ làm kết luận.

### Độ biến động giữa các cửa sổ

Chia baseline thành nhiều cửa sổ nhỏ để xem chỉ số có ổn định hay đang drift. Ví dụ, so sánh p95 latency mỗi phút, queue age mỗi phút và memory mỗi 5 phút.

Nếu baseline đã có xu hướng tăng hoặc giảm rõ rệt, cần tìm nguyên nhân trước khi dùng nó làm mốc so sánh. Có thể do cache warming chưa xong, autoscaling đang thay đổi, batch job bắt đầu hoặc dữ liệu đang được nạp.

### Dải tham chiếu

Có thể xây dải tham chiếu từ nhiều lần chạy hoặc nhiều cửa sổ trong cùng điều kiện. Khi so sánh fault run, xem kết quả có nằm ngoài biến động bình thường hay không.

Không nên tự chọn một biên độ phần trăm tùy ý sau khi nhìn kết quả. Hãy định nghĩa cách tính trước, ví dụ dùng percentile của các lần chạy control, khoảng tin cậy hoặc ngưỡng thực tế dựa trên SLO và mức ảnh hưởng. Với metric có phân phối lệch hoặc mẫu nhỏ, cần dùng phương pháp phù hợp thay vì giả định phân phối chuẩn.

## 9. So sánh baseline với giai đoạn fault và recovery

Khi fault bắt đầu, baseline là mốc tham chiếu để định lượng thay đổi. Nên phân tích riêng ba giai đoạn:

1. **Before fault:** điều kiện bình thường và baseline.
2. **During fault:** tác động trực tiếp và mức suy giảm.
3. **After fault:** tốc độ phục hồi, backlog và dữ liệu còn lại.

### So sánh tuyệt đối và tương đối

Ví dụ, p95 tăng từ 400 ms lên 800 ms:

- Chênh lệch tuyệt đối: tăng 400 ms.
- Chênh lệch tương đối: tăng 100%.

Cả hai cách nhìn đều hữu ích. Một mức tăng 100% từ 20 ms lên 40 ms có thể ít nghiêm trọng hơn mức tăng 20% từ 2 giây lên 2,4 giây nếu deadline chỉ là 2 giây. Luôn đối chiếu với ngưỡng SLO và tác động nghiệp vụ.

Có thể tính:

\[
\Delta_{\text{absolute}} = M_{\text{fault}} - M_{\text{baseline}}
\]

\[
\Delta_{\text{relative}} =
\frac{M_{\text{fault}} - M_{\text{baseline}}}
{M_{\text{baseline}}} \times 100\%
\]

Công thức tương đối không phù hợp khi baseline bằng 0 hoặc rất gần 0; khi đó hãy báo chênh lệch tuyệt đối và số sự kiện.

### Không so sánh hai cửa sổ khác điều kiện

Nếu fault run có tải cao hơn baseline, không thể quy toàn bộ chênh lệch cho fault. Cần giữ workload tương đương hoặc chuẩn hóa theo điều kiện có thể đo.

Các yếu tố gây nhiễu thường gặp:

- Arrival rate và concurrency khác.
- Cache nóng/lạnh khác.
- Dataset hoặc tenant skew khác.
- Autoscaling thay đổi số instance.
- Backup, compaction hoặc batch job chạy cùng lúc.
- Dependency ngoài có biến động.
- Phiên bản hoặc cấu hình thay đổi.
- Load generator hoặc telemetry pipeline bị giới hạn.

Nếu không thể giữ điều kiện giống nhau, ghi rõ khác biệt và giới hạn kết luận. Có thể cần control run hoặc chạy lại để tách tác động.

### Recovery so với baseline

Không chỉ hỏi metric đã giảm từ đỉnh xuống chưa. Hãy kiểm tra:

- SLI có trở lại mục tiêu không?
- Latency có trở về dải baseline không?
- Throughput có theo kịp workload không?
- Queue backlog và oldest task age đã được drain chưa?
- Resource có còn tăng hoặc bị cạn không?
- Replication lag và dữ liệu có được đồng bộ không?
- Giao dịch trong cửa sổ fault có đầy đủ và không trùng không?

Một hệ thống có thể trở về p95 baseline nhưng queue vẫn còn task cũ. Khi đó, API đã phục hồi nhưng tác vụ nền hoặc hành trình tổng thể chưa phục hồi.

## 10. Đo baseline cho các loại kiểm thử độ tin cậy

### Dependency failure và fail-slow

Trước fault, đo latency và success ratio của dependency, timeout rate, retry rate, connection pool wait và latency của hành trình gọi dependency. Ghi cả tỷ lệ request đi qua từng nhánh nếu có fan-out.

Khi fault được tạo, so sánh thời điểm dependency bắt đầu chậm với thời điểm SLI hành trình suy giảm. Điều này giúp xác định độ trễ lan truyền và hiệu quả của timeout, circuit breaker hoặc fallback.

### Overload và stress test

Baseline cần cho biết năng lực ở tải bình thường, headroom và điểm các tài nguyên bắt đầu bão hòa. Tăng tải theo các bước có kiểm soát và so sánh throughput thành công, p95/p99, error ratio, queue age và resource saturation.

Nếu throughput không tăng khi tải đầu vào tăng, hãy tìm bottleneck. Baseline ở một mức tải không đủ để suy ra capacity tối đa.

### Soak/endurance test

Dùng baseline sau warm-up làm mốc đầu kỳ, sau đó so sánh các cửa sổ định kỳ. Theo dõi memory, connection, file descriptor, thread, log growth, queue age, replication lag và tail latency.

Nếu baseline ban đầu khác xa các cửa sổ sau, xác định đó là warm-up chưa hoàn tất, workload thay đổi hay suy giảm tích lũy. Ghi lại cả xu hướng và thời điểm bắt đầu lệch.

### Failover và recovery

Trước failover, ghi trạng thái primary/replica, replication lag, transaction rate, dữ liệu đã xác nhận và latency của giao dịch đọc/ghi. Sau chuyển đổi, đo thời gian tới giao dịch nghiệp vụ đầu tiên thành công và đối soát các giao dịch đã xác nhận trước fault.

Baseline giúp xác định dữ liệu và hiệu năng bình thường; nó không thay thế phép đo RTO/RPO. RTO cần mốc bắt đầu/kết thúc rõ, còn RPO cần đối chiếu dữ liệu theo thời điểm xác nhận.

## 11. Chất lượng dữ liệu baseline và tính đầy đủ telemetry

Baseline chỉ hữu ích khi dữ liệu đo chính xác và đủ bao phủ. Một khoảng trống telemetry có thể làm error ratio trông thấp hơn thực tế hoặc khiến latency distribution thiếu các request chậm nhất.

Trước khi chốt baseline, xác minh:

- Số request ở load generator, gateway và ứng dụng có khớp theo quy tắc không.
- Logical request có bị đếm thành nhiều retry attempt không.
- Task được nhận, đang chạy và hoàn tất có thể đối chiếu không.
- Histogram có đủ bucket và số mẫu.
- Metric counter reset có được xử lý đúng.
- Log/trace sampling có được ghi rõ.
- Timestamp giữa các nguồn có thể dùng dựng timeline.
- Dữ liệu thử có ID để đối soát.
- Dashboard không gộp nhầm tenant, region hoặc endpoint.
- No-data được phân biệt với giá trị zero.

### Định danh và correlation

Dùng request ID, task ID, journey ID, trace ID hoặc transaction ID để liên kết sự kiện. Không dùng ID duy nhất làm nhãn metric có cardinality cao; giữ chúng trong log/trace hoặc kho bằng chứng phù hợp.

Với giao dịch ghi, lưu danh sách ID và trạng thái trước fault. Sau fault và recovery, đối chiếu bản ghi còn tồn tại, bản ghi trùng, trạng thái chưa rõ và các tác dụng phụ như thanh toán hoặc trừ tồn kho.

### Instrumentation overhead

Telemetry cũng tiêu thụ tài nguyên. Trace sampling, log volume và metric cardinality có thể làm thay đổi hiệu năng. Ghi cấu hình quan sát trong baseline và fault run. Nếu instrumentation thay đổi giữa hai lần chạy, kết quả có thể không còn so sánh trực tiếp.

Không tắt telemetry quan trọng chỉ để tăng throughput. Nếu cần đánh giá overhead, hãy thiết kế một thí nghiệm riêng có kiểm soát.

## 12. Lưu baseline thành artifact có thể tái sử dụng

Baseline không nên chỉ tồn tại trong một dashboard hoặc ảnh chụp. Cần lưu thông tin đủ để người khác biết dữ liệu được tạo trong điều kiện nào và có thể lặp lại.

### Nội dung baseline record

| Nhóm | Trường nên lưu |
|---|---|
| Nhận diện | Experiment ID, baseline ID, owner, thời gian |
| Mục tiêu | Giả thuyết, yêu cầu và SLI/SLO liên quan |
| Môi trường | Environment, topology, region, resource limit |
| Phần mềm | Build, schema, dependency và config version |
| Workload | Arrival rate, concurrency, request mix, payload, tenant distribution |
| Dữ liệu | Dataset ID, số lượng, phân bố và cache state |
| Thời gian | Startup, warm-up, baseline window, số lần chạy |
| Metric | Success/error, latency, throughput, saturation, queue, dependency |
| Chất lượng đo | Sample count, missing data, sampling và clock skew |
| Kết quả | Median, percentile, dải biến động, SLO status |
| Giới hạn | Khác biệt môi trường, giả định và yếu tố gây nhiễu |

Lưu cấu hình và dữ liệu ở nơi có kiểm soát truy cập. Không ghi secret, token hoặc dữ liệu cá nhân vào artifact. Dùng ID tham chiếu tới cấu hình và dataset thay vì sao chép thông tin nhạy cảm.

### Phiên bản hóa baseline

Baseline cần gắn với phiên bản ứng dụng và cấu hình. Sau khi thay đổi schema, runtime, instance type, retry policy hoặc topology, baseline cũ có thể không còn là mốc phù hợp.

Có thể duy trì:
- Baseline theo phiên bản phát hành.
- Baseline theo môi trường.
- Baseline theo workload profile.
- Baseline theo loại thí nghiệm hoặc fault.
- Control run gần thời điểm thử nghiệm.

Không tự động thay baseline cũ bằng lần chạy mới nếu lần chạy đó đã có fault hoặc điều kiện không hợp lệ. Giữ lịch sử và lý do tạo baseline mới.

## 13. Ví dụ thực hành: baseline cho hành trình đặt hàng

Giả sử nhóm muốn kiểm tra database fail-slow trong luồng tạo đơn. Trước khi gây fault, nhóm tạo baseline trong staging với cấu hình và workload cố định.

### Điều kiện baseline

- 4 application instance và một database primary.
- Một queue và 3 worker xử lý task xác nhận.
- Dataset thử gồm các đơn và tài khoản tổng hợp, có phân bố tenant đã ghi.
- Workload 300 logical request tạo đơn/giây, concurrency được giới hạn theo kế hoạch.
- 10 phút warm-up và 20 phút baseline measurement.
- Không chạy backup hoặc batch job ngoài kế hoạch trong cửa sổ đo.
- Metric, log, trace và dữ liệu đối soát đã được xác minh.

### Kết quả baseline minh họa

| Chỉ số | Giá trị tham chiếu |
|---|---:|
| Request success ratio | 99,95% |
| Journey success ratio | 99,9% |
| API p95 latency | 420 ms |
| API p99 latency | 850 ms |
| Database query p95 | 28 ms |
| Connection pool wait p95 | 4 ms |
| Worker completion rate | 300 task/giây |
| Queue age p95 | 8 giây |
| Replication lag p95 | 120 ms |
| Memory sau warm-up | Dao động trong dải đã ghi nhận |

Đây là số liệu giả định để minh họa cách trình bày, không phải ngưỡng chuẩn cho mọi hệ thống.

### So sánh sau khi gây fault

Nhóm thêm độ trễ database có kiểm soát và quan sát:

- Query p95 tăng từ 28 ms lên 220 ms.
- Connection pool wait tăng từ 4 ms lên 180 ms.
- API p99 tăng từ 850 ms lên 2,4 giây.
- Worker completion rate giảm còn 210 task/giây.
- Queue age tăng dần.
- Request success ratio giảm.

Baseline giúp nhóm thấy thứ tự suy giảm: database latency tăng trước, connection pool wait tăng sau đó, rồi API và worker bị ảnh hưởng. Nếu chỉ nhìn một dashboard cuối bài chạy, khó xác định mối liên hệ thời gian này.

### Đánh giá sau phục hồi

Sau khi gỡ fault, nhóm theo dõi đến khi:

- Database query latency trở lại dải baseline.
- Connection pool wait giảm.
- API SLI đạt mục tiêu.
- Worker completion rate đủ cao để drain backlog.
- Queue age trở lại mức chấp nhận.
- Các order ID và payment reference được đối soát.
- Không còn giao dịch chưa rõ kết quả.

Nếu API p95 trở lại 420 ms nhưng queue vẫn có task cũ vượt deadline, không nên kết luận toàn bộ hành trình đã phục hồi. Ghi riêng service recovery và task/backlog recovery.

## 14. Những sai lầm thường gặp

**Chỉ ghi một giá trị trung bình.** Trung bình che khuất tail latency và biến động. Lưu phân phối, percentile và số mẫu.

**Không giữ workload tương đương.** Khác concurrency, request mix hoặc tenant skew khiến so sánh trước/sau thiếu công bằng. Ghi workload thực tế và kiểm tra sai lệch.

**Đo baseline trước khi warm-up hoàn tất.** Cache, JIT và pool còn thay đổi làm mốc tham chiếu không ổn định. Dùng tín hiệu kết thúc warm-up.

**Không đo trạng thái dữ liệu.** API latency có thể tốt trong khi dữ liệu thiếu hoặc trùng. Lưu ID và đối soát bất biến nghiệp vụ.

**Bỏ qua tải nền.** Backup, compaction hoặc batch job có thể trùng với fault. Ghi lại hoạt động nền và quyết định giữ, kiểm soát hay loại khỏi phép thử.

**Dùng baseline cũ cho cấu hình mới.** Phiên bản, topology hoặc dataset thay đổi có thể làm baseline mất tính so sánh. Phiên bản hóa và tạo control run khi cần.

**Coi metric không có mẫu là zero.** Khoảng trống telemetry có thể che giấu lỗi. Kiểm tra freshness và completeness.

**Không lưu cấu hình generator.** Tải thực tế có thể khác tải dự kiến hoặc coordinated omission làm latency thấp giả tạo. Lưu mô hình tải và số liệu ở generator.

**Kết luận recovery khi chỉ số giảm khỏi đỉnh.** Metric có thể tốt hơn nhưng chưa về dải baseline hoặc chưa xử lý backlog. Xác định điều kiện phục hồi trước khi chạy.

**Ngoại suy từ một lần chạy.** Một lần chạy có thể chịu noise hoặc điều kiện thuận lợi. Lặp lại hoặc bổ sung control và ghi độ biến động.

## 15. Checklist đo baseline trước fault

- [ ] Câu hỏi kiểm thử và giả thuyết đã được xác định.
- [ ] Phạm vi hành trình, service, dependency và đơn vị đo được nêu rõ.
- [ ] Phiên bản, cấu hình, topology và resource limit được ghi lại.
- [ ] Workload có arrival rate, concurrency, request mix, payload và tenant distribution.
- [ ] Load generator đủ năng lực và mô hình open/closed workload được ghi.
- [ ] Dataset, phân bố, cache state và ID đối soát được xác định.
- [ ] Điều kiện môi trường và hoạt động nền được kiểm tra.
- [ ] Startup, warm-up và baseline window được tách riêng.
- [ ] SLI nghiệp vụ, latency, throughput, resource, queue và dependency được chọn theo giả thuyết.
- [ ] Số mẫu, phân phối và độ biến động được lưu.
- [ ] Telemetry completeness, timestamp và counter reset được kiểm tra.
- [ ] Baseline được gắn với Experiment ID và phiên bản cấu hình.
- [ ] Điều kiện so sánh với fault run và recovery run được xác định trước.
- [ ] Các khác biệt workload hoặc môi trường được ghi thành giới hạn.
- [ ] Baseline được kiểm tra có đáp ứng SLO hay đã suy giảm trước fault.

Đo baseline trước khi gây lỗi tạo ra mốc tham chiếu để phân biệt tác động của fault với biến động bình thường. Khi workload, dữ liệu, cấu hình, cửa sổ đo và chất lượng telemetry được ghi rõ, nhóm có thể so sánh trước/trong/sau sự cố một cách có căn cứ, xác định mức suy giảm thực tế và chứng minh hệ thống đã phục hồi tới trạng thái mong đợi.
