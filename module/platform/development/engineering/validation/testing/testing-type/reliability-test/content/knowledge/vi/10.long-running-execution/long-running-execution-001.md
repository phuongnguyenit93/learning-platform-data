# Soak testing và endurance testing trong đánh giá độ ổn định

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một hệ thống có thể xử lý tốt một đợt tải ngắn nhưng suy giảm sau nhiều giờ hoặc nhiều ngày vận hành. Bộ nhớ tăng dần, kết nối không được giải phóng, hàng đợi tích tụ, log làm đầy đĩa hoặc tác vụ định kỳ tranh chấp tài nguyên đều có thể chỉ xuất hiện khi hệ thống chạy đủ lâu.

Soak testing và endurance testing được dùng để đánh giá khả năng duy trì chất lượng dịch vụ trong thời gian kéo dài. Nhóm kiểm thử giữ tải và hành vi gần với vận hành thực tế, theo dõi xu hướng tài nguyên, hiệu năng, lỗi và tính toàn vẹn dữ liệu, rồi xác minh hệ thống có tiếp tục đáp ứng mục tiêu SLI/SLO hay không. Bài học này hướng dẫn cách xác định mục tiêu, chọn thời lượng, thiết kế hồ sơ tải, chuẩn bị dữ liệu, theo dõi diễn biến và phân tích kết quả để phát hiện suy giảm tích lũy.

Sau bài học, bạn có thể:

- Phân biệt mục tiêu của soak testing, endurance testing và các loại kiểm thử tải liên quan.
- Xây dựng hồ sơ tải dài hạn đại diện cho hành vi người dùng và chu kỳ vận hành.
- Chọn thời lượng dựa trên giả thuyết lỗi, tốc độ tích lũy và các sự kiện định kỳ.
- Theo dõi tài nguyên, độ trễ, tỷ lệ lỗi, hàng đợi và dữ liệu trong suốt lần chạy.
- Nhận diện rò rỉ tài nguyên, suy giảm hiệu năng, tích tụ công việc và lỗi chỉ xuất hiện theo thời gian.
- Đánh giá kết quả theo SLI/SLO, khả năng phục hồi và bằng chứng có thể tái kiểm tra.

## 1. Vì sao cần kiểm thử chạy dài hạn?

Kiểm thử tải ngắn thường cho biết hệ thống phản ứng thế nào khi lưu lượng tăng trong một khoảng thời gian giới hạn. Tuy nhiên, nhiều vấn đề độ tin cậy cần thời gian để tích lũy. Một request có thể chỉ giữ lại một lượng bộ nhớ rất nhỏ; một kết nối có thể chỉ bị rò rỉ sau một nhánh lỗi hiếm; một worker có thể xử lý chậm hơn tốc độ nhận việc một chút. Mỗi biểu hiện riêng lẻ có vẻ không đáng kể, nhưng sau nhiều giờ, chúng có thể làm cạn tài nguyên hoặc khiến hàng đợi không thể bắt kịp.

Một số lỗi thường gặp khi hệ thống chạy lâu:

- **Rò rỉ bộ nhớ hoặc đối tượng:** bộ nhớ sử dụng tăng theo số giao dịch và không trở về mức ổn định sau khi hoàn tất công việc hoặc thu gom rác.
- **Rò rỉ kết nối và handle:** kết nối cơ sở dữ liệu, socket, file handle hoặc thread không được giải phóng sau khi request kết thúc.
- **Suy giảm hiệu năng:** cache liên tục thay thế dữ liệu, chỉ mục hoặc dữ liệu lưu trữ tăng kích thước, truy vấn và thao tác dọn dẹp ngày càng tốn thời gian.
- **Tích tụ hàng đợi:** tốc độ xử lý trung bình thấp hơn tốc độ tiếp nhận, khiến tuổi thông điệp cũ nhất tăng qua từng chu kỳ.
- **Tăng trưởng dữ liệu và log:** dung lượng đĩa, bảng dữ liệu, chỉ mục hoặc log tăng đến ngưỡng ảnh hưởng hoạt động.
- **Lỗi theo chu kỳ:** tác vụ sao lưu, đồng bộ, tổng hợp báo cáo, xoay vòng log, làm mới token hoặc chứng chỉ gây tải đột biến theo lịch.
- **Lỗi trạng thái dài hạn:** phiên làm việc hết hạn, bộ đếm tràn, khóa tồn tại quá lâu, trạng thái retry hoặc circuit breaker không được đặt lại đúng cách.
- **Suy giảm sau phục hồi:** sau khi một phụ thuộc trở lại, hệ thống xử lý backlog quá nhanh, tạo đợt tải mới và làm sự cố tái diễn.

Soak/endurance test giúp phát hiện các vấn đề này bằng cách quan sát xu hướng trong một khoảng thời gian đủ dài, thay vì chỉ kiểm tra một thời điểm.

## 2. Soak testing và endurance testing

Trong thực tế, hai thuật ngữ này thường được dùng gần nghĩa và không có ranh giới chuẩn hóa tuyệt đối giữa mọi tổ chức. Điều quan trọng là nhóm thống nhất mục tiêu, hồ sơ tải và thời lượng trước khi chạy.

Có thể sử dụng cách phân biệt thực hành sau:

- **Soak testing:** duy trì tải đại diện cho mức sử dụng dự kiến trong thời gian kéo dài để quan sát hệ thống có ổn định khi vận hành liên tục hay không. Trọng tâm là hành vi dưới tải ổn định hoặc tải có chu kỳ.
- **Endurance testing:** nhấn mạnh khả năng chịu đựng qua một khoảng thời gian dài hơn, bao gồm sự tích lũy tài nguyên, dữ liệu, trạng thái và tác vụ định kỳ. Trọng tâm là phát hiện suy giảm chỉ lộ ra sau thời gian vận hành dài.

Một số nhóm gọi toàn bộ hoạt động này là endurance test; nhóm khác dùng soak test cho tải kéo dài ở mức thông thường và endurance test cho giai đoạn dài hơn hoặc có nhiều chu kỳ vận hành. Khi lập kế hoạch, hãy ghi rõ mục đích thay vì dựa vào tên gọi.

| Loại kiểm thử | Mục tiêu chính | Đặc điểm tải/thời gian |
|---|---|---|
| Load test | Đánh giá hiệu năng ở mức tải xác định | Tải tăng đến mức mục tiêu, thường trong thời gian đủ để đo ổn định |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm khi vượt năng lực | Tăng tải vượt mức dự kiến hoặc làm giảm tài nguyên |
| Spike test | Đánh giá phản ứng với thay đổi lưu lượng đột ngột | Tăng hoặc giảm tải rất nhanh |
| Soak test | Tìm suy giảm khi duy trì tải đại diện | Tải ổn định hoặc theo chu kỳ trong thời gian kéo dài |
| Endurance test | Đánh giá khả năng vận hành bền vững qua thời gian | Chạy đủ lâu để bộc lộ tích lũy, chu kỳ và vấn đề vòng đời |

Một bài soak test không nhất thiết phải chạy ở mức tải cực đại. Tải quá cao có thể biến bài thử thành stress test và che khuất lỗi tích lũy ở mức vận hành thông thường. Ngược lại, tải quá thấp có thể không kích hoạt các đường đi xử lý, cạnh tranh tài nguyên hoặc tác vụ nền cần quan sát.

## 3. Xác định mục tiêu và giả thuyết trước khi chạy

Bắt đầu bằng câu hỏi cụ thể mà phép thử cần trả lời. Ví dụ:

- Bộ nhớ heap có ổn định sau nhiều chu kỳ tải và thu gom rác không?
- Số kết nối cơ sở dữ liệu có tăng theo số giao dịch đã xử lý không?
- Worker có xử lý hết backlog sau giờ cao điểm không?
- p95/p99 có tăng dần dù lưu lượng đầu vào không đổi không?
- Tác vụ tổng hợp hoặc sao lưu định kỳ có làm SLO của hành trình chính bị vi phạm không?
- Sau khi chạy liên tục, hệ thống có thể dừng tải, xử lý hết công việc tồn và trở lại trạng thái nền bình thường không?

Một giả thuyết tốt xác định thành phần, điều kiện, tín hiệu và kết quả mong đợi. Ví dụ:

> Khi giữ tải đặt hàng ở mức đại diện trong 12 giờ, bộ nhớ sau mỗi chu kỳ thu gom rác phải trở về vùng ổn định; số kết nối mở không tăng theo tổng số đơn đã xử lý; tỷ lệ hoàn tất hành trình và p95 phải nằm trong mục tiêu đã thống nhất.

Đây là ví dụ về cách viết giả thuyết, không phải ngưỡng chung cho mọi hệ thống. Mức tải, thời lượng và giới hạn chấp nhận cần dựa trên hành vi sản phẩm, năng lực môi trường và yêu cầu nghiệp vụ.

Nên phân chia mục tiêu thành ba lớp:

1. **Chất lượng dịch vụ:** tỷ lệ hoàn tất, độ trễ, tỷ lệ lỗi và độ mới dữ liệu có đáp ứng SLI/SLO không?
2. **Sức khỏe tài nguyên:** bộ nhớ, CPU, kết nối, thread, file handle, I/O và dung lượng lưu trữ có xu hướng tiến đến giới hạn không?
3. **Tính đúng đắn:** giao dịch, thông điệp, trạng thái và dữ liệu đối soát có đầy đủ, không trùng và nhất quán không?

Nếu chỉ kiểm tra tài nguyên, nhóm có thể bỏ sót lỗi nghiệp vụ. Nếu chỉ đo SLI đầu cuối, nhóm có thể biết hệ thống chậm nhưng không xác định được tài nguyên nào đang suy giảm. Cần liên kết cả ba lớp.

## 4. Chọn thời lượng đủ để bộc lộ vấn đề

Không có một thời lượng cố định phù hợp cho mọi soak test. Chạy một giờ có thể đủ để phát hiện lỗi giải phóng kết nối nhanh, nhưng không đủ để quan sát tác vụ hàng ngày, xoay vòng log hoặc chu kỳ đồng bộ dữ liệu. Chạy nhiều ngày cũng chưa chắc có ích nếu tải không đại diện hoặc dữ liệu thử không đi qua các đường xử lý quan trọng.

Hãy chọn thời lượng dựa trên:

- **Tốc độ tích lũy dự kiến:** nếu rò rỉ xảy ra một lượng nhỏ trên mỗi giao dịch, cần đủ số giao dịch để xu hướng vượt khỏi nhiễu đo.
- **Chu kỳ vận hành:** bao gồm các tác vụ theo giờ, theo ngày hoặc theo tuần có thể ảnh hưởng đến tài nguyên và độ trễ.
- **Thời gian đạt trạng thái ổn định:** hệ thống cần giai đoạn khởi động, làm nóng cache hoặc tăng dần số worker trước khi đo phần tải ổn định.
- **Độ trễ phát hiện:** một lỗi có thể chỉ xuất hiện sau khi token hết hạn, cache hết hạn, connection idle bị đóng hoặc dữ liệu đạt ngưỡng kích hoạt phân vùng.
- **Khả năng tái hiện:** môi trường, dữ liệu và lịch chạy phải cho phép quan sát đủ chu kỳ cần thiết.
- **Chi phí và rủi ro:** cân đối thời gian, tài nguyên và phạm vi thử nghiệm với giá trị của giả thuyết.

Có thể dùng công thức suy nghĩ đơn giản: thời lượng thử cần dài hơn chu kỳ hoặc thời gian tích lũy lớn nhất mà nhóm muốn kiểm chứng, đồng thời có đủ thời gian ổn định trước và quan sát phục hồi sau tải. Đây là nguyên tắc lập kế hoạch, không phải công thức thay thế việc hiểu hệ thống.

Ví dụ:

| Vấn đề cần phát hiện | Thời gian/điều kiện cần tính đến |
|---|---|
| Kết nối không được giải phóng | Số lượng request và số lần mở/đóng kết nối đủ lớn |
| Bộ nhớ tăng chậm | Nhiều chu kỳ tải và thu gom rác; quan sát xu hướng sau mỗi chu kỳ |
| Xoay vòng log | Ít nhất một chu kỳ log rotation trong môi trường thử |
| Tác vụ tổng hợp dữ liệu | Chạy qua các mốc lịch thực tế và kiểm tra tranh chấp tài nguyên |
| Hết hạn token hoặc phiên | Bao gồm thời gian hết hạn và hành vi làm mới |
| Backlog tích lũy | Duy trì đủ lâu để so sánh tốc độ nhận và tốc độ xử lý |
| Tác vụ sao lưu hoặc bảo trì | Bao gồm lịch chạy và thời gian hệ thống trở lại trạng thái bình thường |

Nếu không thể chạy qua một chu kỳ quan trọng, ghi rõ giới hạn đó trong kết quả. Không kết luận hệ thống đã ổn định dài hạn chỉ từ một lần chạy ngắn không bao phủ các sự kiện định kỳ.

## 5. Thiết kế hồ sơ tải dài hạn

Hồ sơ tải (workload profile) mô tả cách người dùng và hệ thống tạo công việc trong suốt lần chạy. Hồ sơ tốt phải đại diện cho phân bố hành trình, tốc độ yêu cầu, thời gian chờ, dữ liệu và các tác vụ nền.

### 5.1 Chọn hành trình và tỷ lệ giao dịch

Không chỉ lặp đi lặp lại một endpoint nhanh. Chọn các hành trình có ý nghĩa và tỷ lệ gần với vận hành:

- đọc dữ liệu và tra cứu;
- tạo hoặc cập nhật giao dịch;
- xử lý thanh toán hoặc phụ thuộc ngoài trong môi trường mô phỏng;
- tác vụ nền qua hàng đợi;
- truy vấn báo cáo hoặc tổng hợp;
- thao tác có ghi dữ liệu và cần đối soát.

Ghi rõ tỷ lệ mỗi loại. Ví dụ, 70% tra cứu, 20% cập nhật và 10% tạo giao dịch chỉ là một hồ sơ giả định; cần dùng số liệu hành vi đã được chấp thuận hoặc mô hình sản phẩm để chọn tỷ lệ thực tế.

### 5.2 Chọn mô hình tải

Có hai cách phổ biến:

- **Tải theo tốc độ đến (arrival rate):** tạo một số lượng hành trình mới mỗi giây/phút. Cách này giúp giữ lượng công việc đầu vào ổn định để quan sát năng lực xử lý.
- **Tải theo số người dùng đồng thời (concurrency):** duy trì số phiên hoặc người dùng đang hoạt động. Cách này mô phỏng nhóm người dùng giữ phiên và tương tác liên tục.

Cần ghi rõ mô hình sử dụng vì cùng một con số người dùng đồng thời có thể tạo lưu lượng rất khác nhau tùy thời gian suy nghĩ và hành vi. Nếu dùng mô hình concurrency, độ trễ tăng có thể làm tốc độ tạo request giảm; điều đó có thể che giấu tình trạng hệ thống đang bão hòa.

### 5.3 Kết hợp tải ổn định và tải theo chu kỳ

Hệ thống thực tế hiếm khi nhận lưu lượng hoàn toàn phẳng. Một hồ sơ dài hạn có thể gồm:

1. **Warm-up:** tăng tải từ từ để khởi động cache, pool kết nối và worker.
2. **Steady state:** giữ tải đại diện để đo xu hướng nền.
3. **Peak window:** mô phỏng giờ cao điểm theo mức đã xác định.
4. **Quiet window:** giảm tải để quan sát khả năng giải phóng tài nguyên và xử lý backlog.
5. **Scheduled workload:** chạy tác vụ nền như báo cáo, đồng bộ hoặc dọn dẹp theo lịch.
6. **Recovery observation:** dừng hoặc giảm tải để kiểm tra hệ thống có trở về trạng thái ổn định hay không.

Không nhất thiết mọi bài thử đều cần tất cả giai đoạn. Chọn những giai đoạn phục vụ giả thuyết và ghi rõ thời điểm diễn ra.

### 5.4 Mẫu cấu hình kế hoạch

Đoạn YAML dưới đây là mẫu mô tả kế hoạch, không phải cấu hình chạy trực tiếp cho một công cụ cụ thể. Các giá trị phải được thay bằng thông số đã thống nhất của môi trường thử.

```yaml
test:
  name: order-service-endurance
  objective: detect_resource_growth_and_latency_drift
  duration: "<duration covering target operational cycles>"
  environment: "<dedicated test environment>"
  workload:
    model: arrival_rate
    warmup: "<ramp-up period>"
    steady_rate: "<representative request rate>"
    peak_windows:
      - schedule: "<approved peak window>"
        rate: "<peak request rate>"
    journey_mix:
      read: "<percentage>"
      update: "<percentage>"
      create: "<percentage>"
  observations:
    interval: "<sampling interval>"
    metrics:
      - journey_completion_rate
      - end_to_end_latency_p95
      - error_rate
      - memory_after_gc
      - active_connections
      - queue_oldest_message_age
  stop_conditions:
    - "<journey SLO safety limit>"
    - "<resource safety limit>"
    - "<data_integrity violation>"
  evidence:
    - metrics_export
    - structured_logs
    - representative_traces
    - reconciliation_report
```

Mẫu này nhấn mạnh các thông tin cần thống nhất: mục tiêu, thời lượng, tải, tín hiệu, điều kiện dừng và bằng chứng. Cần lưu phiên bản cấu hình cùng mã lần chạy để có thể so sánh các lần thử.

## 6. Chuẩn bị môi trường và dữ liệu

Một bài thử dài hạn có thể làm thay đổi trạng thái hệ thống đáng kể. Trước khi bắt đầu, xác nhận môi trường và dữ liệu đã sẵn sàng.

**Môi trường:**

- cấu hình tài nguyên, số instance, giới hạn kết nối và phiên bản phần mềm phù hợp với mục tiêu;
- đồng bộ thời gian giữa máy tạo tải, dịch vụ, cơ sở dữ liệu và hệ thống quan sát;
- kiểm tra dung lượng đĩa, nơi lưu log, metric, trace và kết quả kiểm thử;
- đảm bảo máy tạo tải đủ năng lực để không trở thành nút thắt;
- kiểm tra các tác vụ nền, lịch sao lưu và tích hợp ngoài đã được mô phỏng hoặc cho phép trong môi trường thử;
- xác định cách dừng tải, dừng tác vụ và khôi phục môi trường.

**Dữ liệu:**

- dùng dữ liệu thử có kích thước và phân bố gần với vận hành;
- chuẩn bị đủ dữ liệu để tránh lặp một tập quá nhỏ làm cache có hành vi khác thực tế;
- xác định quy tắc làm mới, dọn dẹp hoặc giữ lại dữ liệu sau từng lần chạy;
- dùng khóa idempotency và mã giao dịch riêng để nhận diện retry, tránh tạo giao dịch ngoài ý muốn;
- chuẩn bị cách đối soát bản ghi, thông điệp và kết quả xử lý nền;
- che hoặc giả lập dữ liệu nhạy cảm theo chính sách môi trường.

Cần xác định trước dữ liệu có tăng không giới hạn trong suốt phép thử hay sẽ được dọn theo chu kỳ. Nếu bài thử chủ đích đánh giá tăng trưởng dữ liệu, phải theo dõi dung lượng và tác động của chỉ mục, truy vấn, phân vùng, sao lưu. Nếu dữ liệu được dọn định kỳ, cần ghi lại lịch và chi phí của tác vụ dọn dẹp.

## 7. Theo dõi trong suốt lần chạy

Không nên chỉ chụp dashboard ở đầu và cuối. Hãy thu thập dữ liệu theo thời gian để thấy thời điểm bắt đầu suy giảm và quan hệ giữa các tín hiệu.

### 7.1 Chỉ số cấp hành trình

Theo dõi ít nhất:

- tỷ lệ hành trình hoàn tất thành công;
- p50, p95 và p99 của độ trễ đầu cuối;
- tỷ lệ lỗi, timeout và giao dịch ở trạng thái chưa xác định;
- độ trễ từ lúc sự kiện phát sinh đến khi kết quả nền hoàn tất;
- số giao dịch thiếu, trùng hoặc chưa đối soát.

SLI/SLO phải có định nghĩa rõ. Ví dụ, “thành công” có thể yêu cầu một đơn được ghi nhận và tra cứu được, thay vì chỉ API trả mã 2xx. Với tác vụ bất đồng bộ, cần xác định thời hạn hoàn tất mà người dùng hoặc nghiệp vụ chấp nhận.

### 7.2 Chỉ số tài nguyên và thành phần

| Thành phần/tài nguyên | Chỉ số nên theo dõi | Dấu hiệu suy giảm dài hạn |
|---|---|---|
| Runtime/bộ nhớ | Heap, RSS, bộ nhớ sau GC, pause time | Mức nền sau GC tăng liên tục; pause dài hơn |
| CPU | CPU usage, throttling, run queue | CPU tăng trong khi throughput giữ nguyên hoặc giảm |
| Kết nối | Active/idle connections, connection churn, pool wait | Kết nối mở tăng hoặc pool wait kéo dài |
| Thread/task | Thread count, queue chờ, worker utilization | Thread tăng, worker bận liên tục, tác vụ tồn |
| File/socket handle | Số handle mở, lỗi mở file/socket | Số handle tăng theo thời gian hoặc gần giới hạn |
| Cơ sở dữ liệu | Query latency, lock wait, connection, disk I/O, replica lag | Truy vấn chậm dần, lock tăng, replica tụt |
| Hàng đợi | Depth, oldest message age, publish/consume rate, redelivery | Backlog tăng qua nhiều chu kỳ |
| Lưu trữ/log | Disk usage, log growth, index size, write latency | Dung lượng tiến gần giới hạn, ghi chậm |
| Hệ thống quan sát | Metric ingestion, log volume, dropped spans | Dữ liệu quan sát bị mất hoặc chính pipeline quan sát quá tải |

Metric cần có nhãn theo instance hoặc workload ở mức hợp lý để so sánh. Khi dùng số liệu tổng hợp, hãy giữ khả năng mở rộng xuống từng instance: một nút bị rò rỉ có thể bị trung bình toàn cụm che khuất.

### 7.3 Theo dõi sự kiện định kỳ

Ghi lại mốc chạy của:

- backup, snapshot và kiểm tra tính toàn vẹn;
- compaction, vacuum, index maintenance hoặc tác vụ dọn dữ liệu;
- log rotation và chính sách retention;
- refresh token, session expiration hoặc certificate rotation;
- autoscaling, restart, deployment hoặc thay đổi cấu hình;
- batch job, báo cáo, đồng bộ và tác vụ đối soát.

Đối chiếu mốc sự kiện với latency, error rate và tài nguyên. Nếu hiệu năng giảm đúng lúc backup chạy, hãy xác định đây là hành vi được chấp nhận, cần điều chỉnh lịch hay cần cô lập tài nguyên.

## 8. Phân tích dấu hiệu suy giảm tích lũy

Điểm quan trọng của soak/endurance test là xu hướng. Một giá trị cao tại một thời điểm chưa đủ chứng minh rò rỉ; một đường biểu đồ phẳng cũng chưa đủ chứng minh hệ thống ổn định nếu tải hoặc lượng công việc đã giảm.

### 8.1 Rò rỉ bộ nhớ

Quan sát bộ nhớ sử dụng theo thời gian, đặc biệt là mức sau khi runtime thực hiện thu gom rác nếu có. Nếu mức sau GC tăng qua nhiều chu kỳ trong khi tải và dữ liệu đầu vào tương đương, cần điều tra đối tượng còn được tham chiếu, cache không giới hạn hoặc buffer không được giải phóng.

Phân biệt:

- **Tăng trong warm-up:** có thể là cache hoặc pool được làm nóng.
- **Dao động theo chu kỳ:** có thể là cấp phát và giải phóng bình thường.
- **Mức nền tăng dần:** có thể là rò rỉ hoặc dữ liệu/cache tăng không giới hạn.
- **Tăng đột ngột:** có thể do batch job, tải bất thường hoặc thay đổi cấu hình.

Không kết luận rò rỉ chỉ từ RSS tăng; bộ nhớ runtime có thể giữ lại vùng đã cấp phát để tái sử dụng. Hãy kết hợp heap/GC metrics, allocation profile hoặc snapshot khi được phép và tương quan với số giao dịch.

### 8.2 Kết nối, thread và handle

So sánh số tài nguyên đang mở với số request, số worker và số giao dịch đã xử lý. Nếu số kết nối tăng theo thời gian nhưng tải giữ ổn định, kiểm tra nhánh lỗi không đóng kết nối, timeout chưa giải phóng tài nguyên, pool cấu hình sai hoặc tác vụ nền giữ kết nối lâu.

Theo dõi cả số lượng và thời gian chờ. Pool có thể chưa cạn nhưng thời gian chờ lấy kết nối tăng, báo hiệu năng lực dự phòng đang giảm.

### 8.3 Hàng đợi và throughput

So sánh tốc độ publish/arrival với tốc độ consume/completion. Nếu tốc độ đầu vào cao hơn tốc độ xử lý kéo dài, backlog sẽ tăng. Nếu throughput giảm theo thời gian dù số worker và tải không đổi, cần kiểm tra tài nguyên, lock, retry, độ trễ phụ thuộc và phân bố dữ liệu.

Oldest message age thường cho biết mức ảnh hưởng nghiệp vụ rõ hơn queue depth đơn thuần. Một hàng đợi có nhiều thông điệp mới nhưng được xử lý nhanh có thể ít nghiêm trọng hơn một hàng đợi nhỏ có thông điệp cũ bị kẹt.

### 8.4 Độ trễ và tỷ lệ lỗi

Vẽ p95/p99 theo từng cửa sổ thời gian cùng request rate, error rate và saturation. Nếu latency tăng dần ở tải không đổi, hãy mở trace của các cửa sổ đầu và cuối để tìm span thay đổi. Nếu chỉ p99 tăng, có thể một phần nhỏ request bị ảnh hưởng bởi lock, retry hoặc tác vụ nền.

### 8.5 Dung lượng lưu trữ và dữ liệu

Theo dõi tốc độ tăng bảng, chỉ mục, log, file tạm và bản sao lưu. Kiểm tra truy vấn sau khi dữ liệu lớn dần, thời gian backup, thời gian restore và dung lượng còn trống. Đảm bảo dữ liệu thử không tạo ra một tình trạng tăng trưởng khác hẳn vận hành.

## 9. Bảo đảm tính đúng đắn dữ liệu trong thời gian dài

Một lần chạy dài tạo nhiều cơ hội cho retry, xử lý song song và sự kiện đến trễ. Vì vậy, cần kiểm tra tính toàn vẹn xuyên suốt, không chỉ kiểm tra tổng số request.

Đối với mỗi loại giao dịch, xác định:

- số yêu cầu hợp lệ đã gửi;
- số giao dịch được xác nhận ở hệ thống nguồn;
- số giao dịch đã hoàn tất ở các bước nền;
- số thông điệp đã xử lý, đang chờ, retry hoặc chuyển sang dead-letter queue;
- số giao dịch trùng, thiếu hoặc ở trạng thái chưa xác định;
- quy tắc đối soát và thời hạn chấp nhận cho xử lý bất đồng bộ.

Ví dụ với đơn hàng: mỗi mã giao dịch thử phải liên kết được với tối đa một đơn hợp lệ theo quy tắc nghiệp vụ; trạng thái thanh toán phải khớp với trạng thái đơn; tồn kho và sự kiện phát sinh phải đối soát được. Nếu thông báo bị trì hoãn, đơn vẫn phải tồn tại và sự kiện phải được xử lý bù theo chính sách.

Thực hiện kiểm tra dữ liệu ở các mốc định kỳ và khi kết thúc. Kiểm tra cuối cùng có thể bỏ sót sai lệch tạm thời đã tự biến mất hoặc bị ghi đè; kiểm tra theo chu kỳ giúp xác định thời điểm vấn đề bắt đầu.

## 10. Quy trình thực hiện một bài soak/endurance test

Một quy trình có thể áp dụng:

1. **Chốt mục tiêu:** nêu giả thuyết, hành trình, thành phần, SLI/SLO và vấn đề tích lũy cần tìm.
2. **Chọn thời lượng:** bao phủ đủ chu kỳ vận hành hoặc khoảng tích lũy mà giả thuyết yêu cầu.
3. **Chuẩn bị môi trường:** xác minh cấu hình, tài nguyên, đồng hồ, máy tạo tải, giám sát, dữ liệu và phương án dừng.
4. **Đo baseline:** thu tín hiệu ở tải bình thường trước khi chạy dài.
5. **Làm nóng hệ thống:** tăng tải theo kế hoạch, đánh dấu giai đoạn warm-up và không trộn dữ liệu này với steady state khi phân tích.
6. **Duy trì hồ sơ tải:** giữ tốc độ và tỷ lệ hành trình theo kế hoạch; ghi lại mọi sai lệch hoặc sự kiện vận hành.
7. **Theo dõi định kỳ:** xem dashboard, cảnh báo, log, trace mẫu, tài nguyên và kết quả đối soát theo chu kỳ đã định.
8. **Xử lý bất thường:** ghi mốc thời gian, thu bằng chứng, quyết định tiếp tục hay dừng theo tiêu chí đã thống nhất; không âm thầm thay đổi tải hoặc cấu hình.
9. **Kết thúc và drain:** dừng tạo tải, cho hệ thống xử lý hết công việc tồn trong giới hạn, rồi đo trạng thái sau tải.
10. **Đối soát và phân tích:** so sánh baseline, warm-up, steady state, peak window và giai đoạn phục hồi; đánh giá SLO, xu hướng tài nguyên và tính đúng đắn dữ liệu.
11. **Báo cáo:** ghi kết quả, giới hạn, sự kiện xảy ra, nguyên nhân giả định đã có bằng chứng, rủi ro còn lại và hành động tiếp theo.

Nếu phải điều chỉnh cấu hình trong lúc chạy, hãy ghi chính xác thời điểm, giá trị cũ/mới, lý do và người thực hiện. Kết quả trước và sau thay đổi phải được phân tích như các giai đoạn riêng; nếu không, nhóm có thể nhầm việc can thiệp giữa chừng với hành vi tự nhiên của hệ thống.

## 11. Điều kiện dừng và tiêu chí đánh giá

Một bài thử dài hạn cần tiêu chí dừng để bảo vệ môi trường, dữ liệu và dịch vụ liên quan. Xác định trước các giới hạn, người có quyền dừng và cách đưa hệ thống về trạng thái an toàn.

Ví dụ nhóm điều kiện dừng:

- SLI hành trình vượt giới hạn an toàn hoặc tỷ lệ lỗi tăng đến mức đã định.
- CPU, bộ nhớ, dung lượng đĩa, connection pool hoặc queue age chạm ngưỡng bảo vệ.
- Phát hiện giao dịch mất, trùng hoặc sai trạng thái vượt chính sách.
- Hệ thống phụ thuộc bên ngoài hoặc môi trường dùng chung bị ảnh hưởng ngoài phạm vi.
- Máy tạo tải, hệ thống quan sát hoặc dữ liệu thử không còn đáng tin cậy.
- Có thay đổi môi trường ngoài kế hoạch làm kết quả không thể diễn giải.

Tiêu chí đạt cần được thống nhất trước. Một ví dụ về tiêu chí có thể gồm:

| Nhóm | Câu hỏi để kết luận |
|---|---|
| SLI/SLO | Tỷ lệ hoàn tất, độ trễ và lỗi có nằm trong mục tiêu suốt các cửa sổ đo không? |
| Xu hướng tài nguyên | Mức nền bộ nhớ, kết nối, thread, handle và dung lượng có ổn định không? |
| Năng lực xử lý | Throughput có đáp ứng đầu vào và backlog có được xử lý trong thời hạn không? |
| Dữ liệu | Giao dịch và thông điệp có đầy đủ, không trùng và đối soát được không? |
| Sự kiện định kỳ | Backup, batch, rotation hoặc maintenance có gây suy giảm ngoài giới hạn không? |
| Sau tải | Hệ thống có drain công việc tồn và trở về trạng thái ổn định trong thời gian chấp nhận không? |
| Bằng chứng | Có đủ metric, log, trace, timeline và báo cáo đối soát để kiểm tra kết luận không? |

Không nên dùng một ngưỡng tài nguyên chung cho mọi sản phẩm. Hãy xác định ngưỡng theo năng lực, dự phòng, mục tiêu dịch vụ và giới hạn vận hành đã được chấp thuận.

## 12. Ví dụ: kiểm thử dài hạn cho dịch vụ đặt hàng

Giả sử một dịch vụ đặt hàng cần duy trì khả năng tiếp nhận đơn trong giờ làm việc, đồng thời xử lý các tác vụ nền. Nhóm đặt giả thuyết rằng sau nhiều giờ tải đại diện, số kết nối và tuổi hàng đợi không tăng liên tục, còn tỷ lệ hoàn tất đơn vẫn nằm trong SLO.

**Thiết kế:**

- Chọn môi trường kiểm thử riêng với cấu hình gần môi trường mục tiêu.
- Tạo hồ sơ hỗn hợp gồm tra cứu đơn, tạo đơn, cập nhật trạng thái và xử lý thông điệp nền.
- Tăng tải từ từ, giữ mức ổn định, mô phỏng một cửa sổ cao điểm, sau đó giảm tải để quan sát quá trình drain.
- Chạy qua các tác vụ định kỳ đã chọn, ví dụ tổng hợp báo cáo và dọn dữ liệu thử.
- Gắn mã giao dịch duy nhất để đối soát đơn, thanh toán giả lập, tồn kho và thông điệp.

**Quan sát:**

| Tín hiệu | Điều cần tìm |
|---|---|
| Tỷ lệ tạo đơn thành công | Có giảm dần theo thời gian hoặc sau một tác vụ định kỳ không? |
| p95/p99 của API và hành trình | Có tăng ở tải không đổi không; span nào chiếm thêm thời gian? |
| Bộ nhớ sau GC | Có trở về vùng nền sau từng chu kỳ không? |
| Connection pool | Active connection, wait time và connection churn có tăng dần không? |
| Queue oldest age | Có được giữ trong giới hạn và giảm sau giờ cao điểm không? |
| Retry và dead-letter | Có tích tụ thông điệp thất bại hoặc retry lặp không? |
| Dữ liệu đối soát | Mỗi mã giao dịch có kết quả nhất quán và không bị nhân đôi không? |

**Phân tích một dấu hiệu giả định:** sau vài giờ, queue depth tăng nhẹ nhưng oldest message age tăng liên tục, trong khi API vẫn trả lời nhanh. Điều này cho thấy API tiếp nhận công việc tốt hơn khả năng worker hoàn tất. Nhóm mở trace và metric worker, phát hiện thời gian xử lý mỗi thông điệp tăng cùng lock wait ở cơ sở dữ liệu. Bài thử chưa đạt dù API latency vẫn tốt, vì công việc nghiệp vụ đang chậm dần và có nguy cơ vi phạm thời hạn xử lý.

Sau khi dừng tạo tải, nhóm theo dõi drain. Nếu backlog không giảm hoặc tiếp tục tăng, cần tìm nguyên nhân năng lực xử lý không đủ hoặc tác vụ bị kẹt. Khi kết thúc, nhóm đối soát số đơn, trạng thái thanh toán giả lập, tồn kho và thông điệp để xác minh không có giao dịch thiếu hoặc trùng.

Các kết quả số trong ví dụ này mang tính minh họa. Kết luận thực tế phải dựa trên SLO, tải đại diện và giới hạn được chủ sở hữu hệ thống thống nhất.

## 13. Phân tích kết quả và lập báo cáo

Báo cáo nên trả lời được điều gì đã được thử, hệ thống đã thể hiện ra sao, bằng chứng nào hỗ trợ kết luận và giới hạn nào còn tồn tại.

Một cấu trúc báo cáo hữu ích:

| Mục | Nội dung |
|---|---|
| Mục tiêu | Giả thuyết, hành trình và rủi ro cần phát hiện |
| Môi trường | Phiên bản, cấu hình, tài nguyên, dữ liệu và phụ thuộc |
| Hồ sơ tải | Mô hình tải, tỷ lệ hành trình, thời lượng, warm-up và chu kỳ |
| Baseline | SLI/SLO, tài nguyên, backlog và trạng thái dữ liệu ban đầu |
| Diễn biến | Timeline tải, sự kiện định kỳ, cảnh báo, lỗi và can thiệp |
| Kết quả | Xu hướng latency, error rate, throughput, tài nguyên và queue |
| Tính đúng đắn | Đối soát giao dịch, thông điệp, trạng thái và dữ liệu |
| Sau tải | Drain, thời gian ổn định trở lại và công việc tồn |
| Kết luận | Đạt/trượt theo tiêu chí, nguyên nhân có bằng chứng, giới hạn và việc cần làm |

Đính kèm biểu đồ theo thời gian với cùng trục thời gian cho request rate, SLI, latency, error rate, saturation, queue age và sự kiện định kỳ. Ghi rõ khoảng dữ liệu thiếu, thay đổi cấu hình hoặc lần restart để người đọc không diễn giải sai xu hướng.

Nếu phát hiện bất thường nhưng chưa xác định được nguyên nhân, ghi đó là giả thuyết cần điều tra. Không gắn nhãn “memory leak” chỉ vì bộ nhớ tăng; hãy nêu tín hiệu, phép kiểm tra đã thực hiện và bằng chứng còn thiếu.

## 14. Sai lầm thường gặp

- **Chạy quá ngắn:** không bao phủ chu kỳ định kỳ hoặc thời gian tích lũy của lỗi. Chọn thời lượng dựa trên giả thuyết và chu kỳ vận hành.
- **Dùng tải không đại diện:** chỉ lặp một API hoặc một bộ dữ liệu nhỏ. Mô phỏng tỷ lệ hành trình, thời gian chờ và phân bố dữ liệu gần thực tế.
- **Nhầm soak test với stress test:** tải vượt năng lực liên tục có thể chỉ chứng minh giới hạn chịu tải. Giữ tải mục tiêu phù hợp với mục đích endurance.
- **Chỉ nhìn CPU và RAM:** bỏ qua connection pool, thread, file handle, queue age, dung lượng đĩa và dữ liệu. Theo dõi cả tài nguyên lẫn kết quả nghiệp vụ.
- **Không có baseline:** không biết hệ thống đã suy giảm từ khi nào. Đo trước khi tải và đánh dấu warm-up.
- **Chỉ so sánh đầu và cuối:** mất dấu thời điểm xảy ra lỗi và tác vụ định kỳ. Lưu metric theo thời gian và timeline sự kiện.
- **Không kiểm tra dữ liệu:** request thành công không đảm bảo giao dịch hoàn tất. Đối soát bản ghi, thông điệp và trạng thái nghiệp vụ theo chu kỳ.
- **Bỏ qua giai đoạn sau tải:** backlog hoặc tài nguyên có thể không tự phục hồi. Theo dõi drain và thời gian trở về trạng thái ổn định.
- **Thay đổi cấu hình không ghi nhận:** làm kết quả không thể giải thích hoặc tái hiện. Lưu mọi can thiệp và chia giai đoạn phân tích.
- **Kết luận vượt quá phạm vi:** một lần chạy không bao phủ mọi chu kỳ và điều kiện sản xuất. Nêu rõ giới hạn, tải, thời lượng và sự kiện đã thực sự kiểm tra.

## 15. Checklist hoàn tất

Trước khi kết luận một bài soak/endurance test, hãy xác nhận:

- [ ] Mục tiêu và giả thuyết nêu rõ vấn đề tích lũy cần phát hiện.
- [ ] Đã thống nhất cách dùng thuật ngữ soak/endurance và phạm vi kiểm thử.
- [ ] Thời lượng bao phủ chu kỳ hoặc thời gian tích lũy theo giả thuyết.
- [ ] Hồ sơ tải phản ánh các hành trình, tỷ lệ giao dịch, thời gian chờ và tác vụ nền.
- [ ] Môi trường, máy tạo tải, dữ liệu, đồng hồ và hệ thống quan sát đã được kiểm tra.
- [ ] Có baseline, warm-up và mốc thời gian cho từng giai đoạn.
- [ ] Metric cấp hành trình và cấp thành phần được thu thập xuyên suốt.
- [ ] Xu hướng bộ nhớ, kết nối, thread, handle, queue, latency, lỗi và lưu trữ đã được phân tích.
- [ ] Tác vụ định kỳ và sự kiện vận hành đã được ghi nhận, đối chiếu.
- [ ] Dữ liệu và thông điệp được đối soát trong và sau lần chạy.
- [ ] Có điều kiện dừng, quy trình drain và tiêu chí phục hồi sau tải.
- [ ] Kết luận gắn với SLI/SLO, bằng chứng, giới hạn và hành động tiếp theo.

## Kết luận

Soak testing và endurance testing giúp đánh giá liệu hệ thống có duy trì được chất lượng dịch vụ khi vận hành liên tục hay không. Một bài thử có giá trị cần tải đại diện, thời lượng đủ bao phủ các chu kỳ quan trọng, baseline rõ ràng và khả năng theo dõi xu hướng tài nguyên lẫn kết quả nghiệp vụ. Khi kết hợp SLI/SLO, metric thành phần, kiểm tra dữ liệu và quan sát sau tải, nhóm có thể phát hiện suy giảm tích lũy, xác định giới hạn vận hành và đưa ra kết luận có bằng chứng về độ ổn định dài hạn.

