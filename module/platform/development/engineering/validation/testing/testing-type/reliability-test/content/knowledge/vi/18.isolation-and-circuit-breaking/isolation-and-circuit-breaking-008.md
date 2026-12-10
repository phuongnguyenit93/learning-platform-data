# Tránh cấu hình khiến cơ chế bảo vệ tự gây gián đoạn kéo dài

Timeout, retry, circuit breaker và bulkhead giúp một dịch vụ giới hạn tác động khi phụ thuộc gặp lỗi. Tuy nhiên, nếu ngưỡng và thời gian cấu hình không phù hợp, chính các cơ chế bảo vệ có thể làm gián đoạn kéo dài: circuit breaker mở quá lâu, retry tạo tải dồn, bulkhead chặn cả luồng quan trọng hoặc timeout ngắn khiến request hợp lệ liên tục thất bại. Khi đó, hệ thống tự duy trì trạng thái suy giảm ngay cả sau khi phụ thuộc đã phục hồi.

Bài học thuộc chương **Cô lập và ngắt mạch**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Chủ đề này giúp thiết kế và kiểm thử cấu hình bảo vệ sao cho hệ thống giới hạn được lỗi, duy trì năng lực phục vụ phần còn khỏe mạnh và tự trở lại hoạt động khi điều kiện cho phép.

Sau bài học, người học có thể:

- Giải thích cách cấu hình sai của timeout, retry, circuit breaker và bulkhead gây ra gián đoạn kéo dài.
- Chọn ngưỡng mở mạch, thời gian mở, số probe half-open và giới hạn cô lập dựa trên tải cùng SLO.
- Phân biệt lỗi phụ thuộc với lỗi do chính sách bảo vệ hoặc cấu hình triển khai.
- Thiết kế kiểm thử fault injection cho lỗi ngắn, lỗi kéo dài, quá tải và phục hồi từng phần.
- Xác minh cấu hình đã lan truyền, breaker đã hồi phục và luồng nghiệp vụ trở lại SLO.

## 1. Cơ chế bảo vệ có thể trở thành nguồn gây lỗi

Một dịch vụ thường gọi nhiều phụ thuộc như database, cache, payment gateway hoặc API nội bộ. Khi một phụ thuộc chậm hoặc không khả dụng, request có thể giữ worker, connection và bộ nhớ lâu hơn bình thường. Timeout giới hạn thời gian chờ; retry thử lại lỗi tạm thời; circuit breaker ngừng gọi phụ thuộc đang lỗi; bulkhead giới hạn tài nguyên dành cho từng nhóm request.

Các cơ chế này cần phối hợp với nhau. Nếu cấu hình thiếu cân đối, chúng có thể khuếch đại lỗi:

- Timeout quá ngắn làm request hợp lệ bị hủy, khiến client retry dù phụ thuộc vẫn có thể hoàn thành.
- Timeout quá dài giữ worker và connection, làm cạn tài nguyên ở caller.
- Retry không giới hạn hoặc không có backoff tạo thêm tải lên phụ thuộc đang quá tải.
- Circuit breaker có ngưỡng quá nhạy khiến một vài lỗi đơn lẻ mở mạch cho toàn bộ traffic.
- Thời gian open quá dài khiến dịch vụ không thử lại sau khi phụ thuộc đã phục hồi.
- Half-open cho quá nhiều probe đồng thời tạo một đợt tải mới đúng lúc phụ thuộc còn yếu.
- Bulkhead có giới hạn quá thấp làm hàng đợi đầy và từ chối cả request quan trọng.
- Cấu hình khác nhau giữa các instance khiến một phần cụm tiếp tục từ chối request trong khi phần còn lại đã hoạt động.

Mục tiêu của kiểm thử không chỉ là chứng minh breaker mở khi có lỗi. Cần chứng minh hệ thống mở đúng lúc, giữ giới hạn tài nguyên, không khuếch đại tải, thử phục hồi có kiểm soát và đóng mạch khi có đủ bằng chứng phụ thuộc đã ổn định.

## 2. Circuit breaker và các tham số cần hiểu

Circuit breaker thường có ba trạng thái:

| Trạng thái | Hành vi | Chuyển trạng thái |
| --- | --- | --- |
| CLOSED | Request được phép gọi phụ thuộc; breaker ghi nhận kết quả | Sang OPEN khi điều kiện lỗi trong cửa sổ đo vượt ngưỡng |
| OPEN | Request bị từ chối nhanh hoặc chuyển sang fallback | Sang HALF_OPEN sau thời gian open hoặc theo cơ chế kiểm tra phục hồi |
| HALF_OPEN | Cho phép một số probe giới hạn để kiểm tra phụ thuộc | Sang CLOSED nếu probe thành công theo chính sách; quay lại OPEN nếu probe thất bại |

Các thư viện có thể đặt tên trạng thái hoặc quy tắc khác nhau, nhưng cần hiểu rõ hành vi tương đương. Những tham số phổ biến gồm:

- **Failure threshold:** số lỗi hoặc tỷ lệ lỗi cần đạt để mở mạch.
- **Slow-call threshold:** ngưỡng độ trễ được coi là call chậm.
- **Sliding window:** số request hoặc khoảng thời gian dùng để tính tỷ lệ lỗi.
- **Minimum calls:** số lượng call tối thiểu trước khi đánh giá ngưỡng; tránh mở mạch chỉ từ một mẫu quá nhỏ.
- **Open duration:** thời gian breaker giữ trạng thái OPEN trước khi cho phép probe.
- **Half-open permitted calls:** số probe tối đa được phép chạy đồng thời.
- **Success threshold:** điều kiện thành công cần đạt để đóng mạch.
- **Fallback behavior:** hành vi thay thế khi breaker OPEN, nếu nghiệp vụ cho phép.

### Ngưỡng lỗi và cửa sổ đo

Ngưỡng quá thấp khiến breaker phản ứng với nhiễu ngẫu nhiên hoặc một vài request lỗi. Ngưỡng quá cao khiến hệ thống tiếp tục gửi nhiều request vào phụ thuộc đang hỏng, làm cạn tài nguyên và tăng thời gian phục hồi.

Cửa sổ đo cũng ảnh hưởng đến độ nhạy. Cửa sổ quá ngắn dễ dao động khi tải thấp; cửa sổ quá dài làm breaker phản ứng chậm sau khi lỗi bắt đầu hoặc tiếp tục giữ ảnh hưởng của lỗi cũ sau khi phụ thuộc đã khỏe lại. Minimum calls giúp tránh quyết định từ một số mẫu không đủ đại diện.

Không có một ngưỡng đúng cho mọi dịch vụ. Cần chọn theo baseline, lưu lượng, phân bố lỗi, độ trễ và mức chịu lỗi của nghiệp vụ. Một dependency ít request có thể cần cách đánh giá khác với dependency nhận hàng nghìn request mỗi giây.

### Thời gian open và half-open

Open duration quá dài làm dịch vụ từ chối gọi phụ thuộc lâu sau khi sự cố đã kết thúc. Open duration quá ngắn có thể tạo vòng lặp OPEN–HALF_OPEN–OPEN liên tục, khiến probe dồn dập và phụ thuộc không có thời gian ổn định.

Half-open cần giới hạn số probe đồng thời. Nếu cho toàn bộ traffic quay lại cùng lúc, breaker có thể tạo một đợt tải đột ngột. Nếu chỉ cho một probe quá thưa, việc phục hồi có thể chậm hơn mức SLO cho phép. Có thể dùng probe nhỏ, giới hạn concurrency và tăng dần lưu lượng khi có bằng chứng thành công.

## 3. Bulkhead và giới hạn tài nguyên

Bulkhead chia tài nguyên để lỗi của một dependency hoặc nhóm request không chiếm hết năng lực của dịch vụ. Ví dụ, dịch vụ có thể dành pool kết nối riêng cho payment gateway và một pool khác cho truy vấn catalog. Khi gateway bị treo, pool của catalog vẫn có khả năng phục vụ request.

Các giới hạn cần được xem xét:

- Số worker hoặc thread tối đa cho từng dependency.
- Số connection tối đa và thời gian chờ lấy connection.
- Kích thước hàng đợi và chính sách từ chối khi hàng đợi đầy.
- Số request đồng thời theo tenant hoặc loại nghiệp vụ.
- Tài nguyên dự phòng dành cho health check, điều phối và luồng phục hồi.

Bulkhead quá rộng không cô lập được lỗi: một dependency chậm vẫn có thể tiêu thụ phần lớn tài nguyên. Bulkhead quá hẹp làm giảm throughput ngay cả khi hệ thống khỏe mạnh. Hàng đợi không giới hạn có thể biến overload thành độ trễ tăng dần và giữ bộ nhớ đến khi toàn dịch vụ suy sụp.

Giới hạn nên dựa trên khả năng xử lý thực tế, thời gian giữ tài nguyên và mức tải đỉnh. Cần đo cả số request đang chạy, số request chờ, thời gian chờ pool và tỷ lệ bị từ chối. Khi hàng đợi đầy, từ chối sớm có thể bảo vệ phần còn lại của dịch vụ tốt hơn là giữ request không có khả năng hoàn thành trong deadline.

## 4. Phối hợp timeout, retry và circuit breaker

Các chính sách này phải dùng chung một ngân sách thời gian. Nếu client có deadline ba giây nhưng mỗi tầng retry ba lần với timeout ba giây, một request có thể tiếp tục chạy lâu hơn nhiều so với thời hạn nghiệp vụ.

Một ví dụ minh họa về cấu hình có giới hạn:

    dependency:
      connect_timeout: 300ms
      request_timeout: 1200ms
      total_deadline: 2500ms
      retry:
        max_attempts: 2
        backoff: exponential
        jitter: true
        retry_budget_percent: 10
      circuit_breaker:
        minimum_calls: 20
        failure_rate_threshold: 50
        window: 30s
        open_duration: 5s
        half_open_max_calls: 2
      bulkhead:
        max_concurrent: 40
        max_queue: 20

Đây chỉ là cấu hình minh họa để chỉ ra các nhóm tham số; không phải giá trị mặc định cho production. Ngưỡng thực tế phải được hiệu chỉnh từ tải và SLO của dịch vụ.

Một số nguyên tắc phối hợp:

1. Deadline tổng thể phải lớn hơn hoặc bằng thời gian các bước được phép thực hiện, nhưng không vượt quá thời hạn nghiệp vụ.
2. Mỗi lần retry phải dùng phần deadline còn lại, không khởi tạo lại toàn bộ ngân sách thời gian.
3. Retry chỉ áp dụng cho lỗi tạm thời có thể thử lại an toàn; lỗi cấu hình cố định hoặc xác thực thường cần sửa nguyên nhân.
4. Retry phải có backoff, jitter, giới hạn số lần và retry budget để không tạo retry storm.
5. Circuit breaker nên đánh giá lỗi của dependency; không tính mọi lỗi nghiệp vụ của caller thành lỗi dependency.
6. Bulkhead phải giới hạn concurrency và queue ở phạm vi dependency hoặc workload phù hợp.
7. Fallback phải có giới hạn và ngữ nghĩa rõ ràng; fallback không được âm thầm trả dữ liệu sai hoặc lỗi thời vượt mức nghiệp vụ cho phép.

### Thứ tự xử lý lỗi

Khi một request gọi dependency, hệ thống cần xác định lỗi ở tầng nào trước khi quyết định retry hoặc cập nhật breaker. Ví dụ, lỗi validation do caller gửi sai dữ liệu không nên làm breaker mở. Lỗi connect timeout hoặc lỗi server 5xx từ dependency có thể được tính vào chính sách lỗi, tùy hợp đồng. Nếu breaker OPEN, request bị từ chối nhanh và không nên tiếp tục retry cùng dependency trong cùng chuỗi gọi.

Các tầng retry có thể nhân số lần gọi. Nếu client retry ba lần, gateway retry hai lần và service retry hai lần, một ý định nghiệp vụ có thể tạo đến nhiều lần gọi backend. Cần thống nhất nơi sở hữu retry, truyền deadline và ghi attempt number để đo tổng số lần gọi thực tế.

## 5. Cấu hình bảo vệ có thể gây gián đoạn kéo dài

Một số lỗi cấu hình thường gặp:

| Cấu hình sai | Hành vi phát sinh | Hướng khắc phục và xác minh |
| --- | --- | --- |
| Failure threshold quá thấp | Một vài lỗi ngẫu nhiên làm breaker OPEN | Tăng minimum calls hoặc điều chỉnh threshold theo baseline; kiểm tra tỷ lệ mở giả |
| Failure threshold quá cao | Tiếp tục gửi request vào dependency hỏng | Đo số request lỗi trước khi breaker mở; chọn ngưỡng bảo vệ tài nguyên |
| Sliding window quá dài | Lỗi cũ tiếp tục ảnh hưởng quyết định sau khi dependency khỏe | Điều chỉnh cửa sổ và xác minh thời gian phản ứng khi lỗi bắt đầu/kết thúc |
| Sliding window quá ngắn | Breaker dao động theo burst nhỏ | Kiểm tra tải thấp và burst; tránh quyết định từ mẫu nhỏ |
| Open duration quá dài | Dependency đã phục hồi nhưng caller vẫn từ chối request | Đo thời gian từ dependency healthy đến lần probe đầu tiên và đến khi đóng mạch |
| Open duration quá ngắn | Probe liên tục làm dependency chưa ổn định bị quá tải | Giới hạn probe và kiểm tra chu kỳ OPEN/HALF_OPEN |
| Half-open concurrency quá cao | Nhiều request đồng loạt dồn về dependency | Hạn chế probe, tăng lưu lượng theo từng bước |
| Half-open concurrency quá thấp | Phục hồi chậm dù dependency đã khỏe | Cân bằng tốc độ kiểm tra với năng lực dependency |
| Timeout quá ngắn | Request hợp lệ bị hủy và retry không cần thiết | So sánh timeout với latency distribution và deadline |
| Timeout quá dài | Worker, connection và queue bị giữ lâu | Đặt timeout theo dependency và giới hạn tổng thời gian |
| Retry không giới hạn | Retry storm làm lỗi nặng hơn | Retry budget, backoff, jitter và max attempts |
| Bulkhead quá nhỏ | Từ chối request ngay cả khi dependency đủ năng lực | Đo utilization và queue wait; hiệu chỉnh concurrency |
| Queue không giới hạn | Backlog và bộ nhớ tăng không kiểm soát | Đặt max queue, deadline và chính sách reject |
| Fallback không có giới hạn | Fallback trở thành một dependency quá tải khác | Đo capacity, freshness và giới hạn concurrency của fallback |
| Cấu hình không đồng nhất | Một số instance tiếp tục OPEN hoặc dùng ngưỡng cũ | Theo dõi revision hiệu lực và thời điểm hội tụ trên từng instance |

### Phân biệt lỗi dependency và lỗi do breaker

Khi breaker OPEN, client có thể thấy lỗi nhanh dù dependency đã khỏe. Cần quan sát đồng thời:

- Health và latency trực tiếp của dependency.
- Trạng thái breaker theo instance và dependency.
- Thời điểm breaker chuyển OPEN, HALF_OPEN và CLOSED.
- Số probe được cho phép và kết quả từng probe.
- Revision cấu hình đang có hiệu lực.
- Tỷ lệ request bị từ chối bởi breaker so với tỷ lệ lỗi thật từ dependency.

Nếu dependency khỏe nhưng breaker vẫn OPEN, vấn đề có thể nằm ở open duration, probe, cấu hình không đồng nhất hoặc breaker không nhận được tín hiệu phục hồi. Nếu dependency vẫn lỗi, breaker OPEN có thể là hành vi bảo vệ đúng; không nên ép đóng mạch chỉ để giảm số lỗi hiển thị.

## 6. Kiểm thử phục hồi và thay đổi cấu hình

Kiểm thử cần bao phủ cả lúc dependency lỗi, lúc dependency phục hồi và giai đoạn cấu hình mới lan truyền. Chỉ kiểm tra breaker mở là chưa đủ.

### Quy trình kiểm thử

1. Ghi baseline: request rate, latency p50/p95/p99, error rate, retry rate, concurrency, queue depth và trạng thái breaker.
2. Ghi revision cấu hình đang có hiệu lực trên từng instance.
3. Tạo lỗi phụ thuộc có kiểm soát: tăng latency, trả lỗi tạm thời, từ chối kết nối hoặc ngắt đường mạng.
4. Xác nhận breaker chuyển OPEN theo ngưỡng đã định và bulkhead giữ giới hạn tài nguyên.
5. Xác nhận retry có giới hạn, không vượt deadline và không tạo tải vượt retry budget.
6. Khôi phục dependency; xác minh health và latency đã trở về điều kiện probe.
7. Quan sát chuyển HALF_OPEN, số probe và quyết định CLOSED/OPEN.
8. Gửi traffic tăng dần để xác nhận dependency chịu được tải phục hồi.
9. Thử cập nhật cấu hình khi một số instance đang OPEN; xác minh tất cả instance nhận cùng revision và trạng thái breaker được xử lý theo chính sách.
10. Chạy soak test đủ lâu để phát hiện breaker dao động hoặc lỗi chỉ xuất hiện ở chu kỳ tải tiếp theo.
11. Đối chiếu dữ liệu và thao tác bị timeout để xác nhận không mất hoặc nhân đôi side effect.
12. Lưu bằng chứng và đánh giá theo SLI/SLO, RTO/RPO.

### Ma trận fault injection

| Kịch bản | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| Burst lỗi ngắn dưới minimum calls | Breaker không mở chỉ vì mẫu quá nhỏ | Call count, failure count và breaker state |
| Lỗi liên tục vượt threshold | Breaker mở trong thời gian dự kiến | Thời điểm mở, tỷ lệ lỗi và request bị từ chối |
| Dependency chậm nhưng chưa lỗi | Slow-call policy hoạt động đúng | Latency distribution và lý do breaker mở |
| Dependency phục hồi sau open duration | Half-open probe được gửi có giới hạn | Probe count, concurrency và kết quả probe |
| Probe đầu tiên thất bại | Breaker trở lại OPEN theo chính sách | State transition và open duration tiếp theo |
| Dependency phục hồi ổn định | Breaker đóng và traffic trở lại có kiểm soát | Thời gian hội tụ, request success và latency |
| Retry storm | Retry budget và backoff giới hạn tải | Attempt count, retry rate, queue depth |
| Bulkhead đầy | Luồng khác vẫn còn tài nguyên | Pool utilization, queue reject và latency theo workload |
| Cấu hình mới chỉ đến một phần cụm | Phát hiện revision lệch và ngăn kết luận phục hồi sớm | Revision theo instance, cảnh báo và thời gian hội tụ |
| Failover trong lúc breaker OPEN | Instance mới áp dụng đúng chính sách và trạng thái | Breaker state, revision, endpoint và request result |
| Fallback quá tải | Fallback có giới hạn và không tạo lỗi dây chuyền | Fallback latency, concurrency, error rate |
| Lỗi kéo dài rồi phục hồi nhiều lần | Breaker không dao động vô hạn | Số lần state transition, open time và SLO |

Mỗi thử nghiệm phải xác nhận lỗi được tạo đúng như dự kiến. Nếu dependency không thực sự chậm hoặc mất kết nối, không thể dùng kết quả đó làm bằng chứng breaker đã bảo vệ được hệ thống.

## 7. Hiệu chỉnh cấu hình dựa trên dữ liệu

Hiệu chỉnh không nên dựa vào cảm giác hoặc một lần chạy đơn lẻ. Cần dùng baseline và các kịch bản có tải đại diện.

### Chọn timeout

Đo latency theo dependency và loại request. Timeout nên đủ lớn để bao phủ phần lớn request hợp lệ trong điều kiện bình thường, nhưng vẫn đủ ngắn để caller giải phóng tài nguyên trước deadline nghiệp vụ. Xem xét riêng connect, TLS, read và thời gian chờ pool. Nếu timeout được đặt thấp hơn latency p99 bình thường, hệ thống có thể tự tạo tỷ lệ lỗi cao.

### Chọn retry

Đo tỷ lệ lỗi tạm thời và thời gian phục hồi thực tế. Chọn số lần thử sao cho tổng thời gian retry không vượt deadline. Dùng backoff tăng dần và jitter; đặt retry budget theo phần trăm lưu lượng hoặc giới hạn tổng attempt. Không retry lỗi validation, authorization hoặc lỗi cố định cho đến khi nguyên nhân được sửa.

### Chọn circuit breaker

Dùng phân bố lỗi và tải để chọn minimum calls, failure threshold, slow-call threshold và sliding window. Đo thời gian phụ thuộc phục hồi sau lỗi để chọn open duration. Half-open probe phải đủ nhỏ để không làm phụ thuộc quá tải nhưng đủ đại diện để kiểm tra phục hồi.

### Chọn bulkhead

Đo thời gian giữ tài nguyên và throughput của dependency. Giới hạn concurrency sao cho một dependency chậm không chiếm hết worker hoặc connection. Đặt queue có giới hạn và theo dõi thời gian chờ. Tách pool theo dependency hoặc workload có mức độ quan trọng khác nhau nếu kiến trúc cho phép.

### Thử nghiệm thay đổi từng nhóm tham số

Thay đổi một nhóm tham số mỗi lần giúp xác định nguyên nhân cải thiện hoặc suy giảm. Lưu revision, giá trị trước/sau, phạm vi áp dụng và thời gian hội tụ. Nếu thay đổi nhiều tham số cùng lúc, cần có ma trận thử nghiệm để biết tổ hợp nào tạo ra hành vi không mong muốn.

## 8. SLI/SLO và tiêu chí phục hồi

Một breaker mở đúng có thể làm tỷ lệ lỗi ở caller tăng trong thời gian ngắn vì request bị từ chối nhanh, nhưng đồng thời bảo vệ tài nguyên và giảm lỗi dây chuyền. Vì vậy cần đo cả chỉ số bảo vệ và kết quả nghiệp vụ.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Dependency availability | Tỷ lệ probe hoặc request kiểm tra thành công | Đo khả năng phục vụ của phụ thuộc |
| Breaker open duration | Tổng thời gian và số lần breaker ở OPEN | Phát hiện mở quá lâu hoặc dao động |
| False-open rate | Số lần mở khi dependency không có lỗi tương ứng | Đo độ nhạy sai của chính sách |
| Recovery convergence time | Từ lúc dependency đạt điều kiện phục hồi đến khi breaker CLOSED ổn định | Đo khả năng tự hồi phục |
| Retry amplification | Số lần gọi dependency trên mỗi request logic | Phát hiện retry làm tăng tải |
| Bulkhead saturation | Concurrency, queue depth, reject rate và wait time | Đo mức cô lập tài nguyên |
| Request success and latency | Tỷ lệ thành công và p95/p99 theo luồng nghiệp vụ | Đo chất lượng dịch vụ thực tế |
| Unknown operation backlog | Số thao tác có kết quả chưa rõ sau timeout | Theo dõi tác động nghiệp vụ cần đối soát |

SLO phải nêu cửa sổ đo, phạm vi request, mẫu số và ngưỡng. Ví dụ, có thể đặt mục tiêu luồng nghiệp vụ quan trọng trở lại tỷ lệ thành công và độ trễ đã cam kết trong một thời hạn sau khi dependency phục hồi; đồng thời không để breaker mở ngoài thời gian phục hồi đã thiết kế nếu probe xác nhận dependency khỏe. Ngưỡng cụ thể cần lấy từ baseline và yêu cầu dịch vụ.

Tiêu chí chấp nhận nên bao gồm:

- Breaker mở khi điều kiện lỗi thực sự vượt ngưỡng, không mở do một burst nhỏ ngoài chính sách.
- Khi OPEN, request bị từ chối nhanh và không chiếm tài nguyên vô hạn.
- Retry có giới hạn, có backoff và không tạo retry storm.
- Bulkhead bảo vệ được workload quan trọng khi dependency khác bị chậm.
- Khi dependency phục hồi, half-open probe hoạt động và breaker đóng ổn định.
- Cấu hình hiệu lực nhất quán trên toàn bộ instance liên quan.
- Request nghiệp vụ và dữ liệu sau timeout được xác minh, không có side effect trùng ngoài quy tắc.
- Các chỉ số duy trì ổn định qua soak test.

## 9. Failover, rollback và bằng chứng RTO/RPO

Failover có thể thay đổi endpoint, latency và trạng thái connection pool. Instance mới có thể khởi động với cấu hình breaker mặc định hoặc cache cũ. Vì vậy, cần kiểm tra cơ chế bảo vệ sau khi chuyển vùng hoặc restart.

Quy trình xác minh sau failover:

1. Ghi lại thời điểm dependency hoặc zone lỗi và thời điểm bắt đầu failover.
2. Xác nhận endpoint mới healthy và có khả năng nhận tải.
3. Kiểm tra revision cấu hình, timeout, retry, breaker và bulkhead trên instance mới.
4. Xác minh connection pool không giữ socket cũ và circuit breaker không ở trạng thái OPEN ngoài dự kiến.
5. Thử request đọc và request có side effect bằng operation ID/idempotency key.
6. Quan sát probe, traffic tăng dần, retry rate và queue depth.
7. Đo thời gian luồng nghiệp vụ trở lại SLO và thời gian giải quyết hết thao tác chưa rõ.

RTO cần được đo đến khi luồng nghiệp vụ quan trọng hoạt động trong giới hạn chấp nhận được, không chỉ đến khi breaker đóng hoặc endpoint healthy. RPO cần xác minh dữ liệu đã commit còn nguyên vẹn sau failover hoặc restore. Nếu reset hoặc timeout xảy ra sau commit, phải tra cứu transaction và operation record để biết kết quả.

Hồ sơ bằng chứng nên có:

- Timeline phát hiện, mở breaker, failover, phục hồi dependency, half-open, đóng breaker và trở lại SLO.
- Revision cấu hình cùng giá trị hiệu lực theo từng instance.
- Metric lỗi dependency, breaker state, probe, retry, bulkhead, queue và latency.
- Trace ID, request ID, operation ID và transaction ID của các request đại diện.
- Kết quả đối soát thao tác bị timeout hoặc reset.
- Kết quả soak test và các lần chuyển trạng thái breaker.
- RTO, RPO và các ngoại lệ còn lại.

Không nên coi một lần probe thành công là đủ để đóng mạch nếu dependency chưa ổn định. Ngược lại, không nên giữ breaker OPEN quá lâu khi nhiều probe độc lập đã xác nhận dependency phục hồi và chính sách cho phép tăng traffic.

## 10. Lỗi thường gặp khi vận hành cơ chế bảo vệ

- **Mở mạch theo một lỗi đơn lẻ:** gây false open ở tải thấp. Hãy dùng minimum calls và cửa sổ phù hợp.
- **Giữ OPEN theo một khoảng thời gian quá dài:** kéo dài gián đoạn sau khi dependency phục hồi. Hãy đo recovery convergence time.
- **Cho quá nhiều probe half-open:** tạo burst mới lên dependency. Hãy giới hạn concurrency và tăng traffic theo bước.
- **Đếm lỗi caller thành lỗi dependency:** validation hoặc lỗi nghiệp vụ làm breaker mở sai. Hãy phân loại lỗi theo nguồn.
- **Retry ở nhiều tầng mà không có ngân sách chung:** số lần gọi backend tăng theo cấp số nhân. Hãy xác định nơi sở hữu retry và truyền deadline.
- **Bulkhead không có giới hạn queue:** request chờ tích lũy đến khi hết bộ nhớ. Hãy đặt max queue và chính sách từ chối.
- **Fallback dùng chung tài nguyên với dependency lỗi:** fallback cũng bị quá tải. Hãy cô lập và đo capacity riêng.
- **Cấu hình khác nhau giữa instance:** một số node từ chối request dù cụm đã phục hồi. Hãy kiểm tra revision hiệu lực.
- **Ép đóng breaker để khôi phục traffic:** dependency có thể vẫn lỗi và gây sụp đổ dây chuyền. Hãy dựa trên probe và metric.
- **Không đối soát thao tác trong lúc breaker OPEN:** client có thể timeout trong khi server đã commit. Hãy tra cứu trạng thái trước khi retry.

## 11. Bài tập vận dụng

Một dịch vụ đặt vé gọi payment gateway. Khi gateway chậm, breaker mở sau một số lỗi. Sau khi gateway phục hồi, breaker vẫn OPEN trong thời gian dài. Nhóm vận hành phát hiện open duration được cấu hình lớn, half-open chỉ cho một probe sau mỗi chu kỳ dài, trong khi client retry nhiều lần và hàng đợi của dịch vụ đã đầy.

Hãy thiết kế kế hoạch kiểm thử và trả lời:

1. Cần thu thập metric nào để phân biệt gateway vẫn lỗi với breaker đang giữ trạng thái OPEN quá lâu?
2. Làm thế nào chọn lại open duration và half-open probe để phục hồi nhanh nhưng không tạo burst?
3. Cần kiểm tra retry budget, backoff, jitter và deadline ở những tầng nào để tránh khuếch đại request?
4. Bulkhead nên giới hạn worker, connection và queue ra sao để luồng đặt vé khác vẫn hoạt động?
5. Khi gateway phục hồi, làm thế nào xác minh các request đã timeout không tạo khoản thanh toán trùng?
6. Những tiêu chí nào chứng minh breaker, dependency và luồng nghiệp vụ trở lại SLO? Cần bằng chứng gì để xác nhận RTO/RPO?

Một kế hoạch tốt phải kiểm tra cả trạng thái breaker và sức khỏe thực tế của dependency, thử nghiệm nhiều mức tải, quan sát half-open, giới hạn retry và đối soát giao dịch. Không thể kết luận phục hồi chỉ dựa trên một probe hoặc một health check.

## Kết luận

Cơ chế bảo vệ chỉ hữu ích khi cấu hình của nó phản ứng đúng với lỗi và cho phép hệ thống phục hồi có kiểm soát. Timeout phải phù hợp với deadline; retry cần giới hạn và có backoff; circuit breaker cần ngưỡng, cửa sổ, open duration và half-open probe phù hợp; bulkhead phải cô lập tài nguyên mà không bóp nghẹt workload khỏe mạnh. Kiểm thử cần tạo lỗi phụ thuộc, quá tải và failover, sau đó xác minh cấu hình hiệu lực, quá trình đóng mạch, trạng thái dữ liệu và SLI/SLO. Bằng chứng RTO/RPO phải phản ánh thời gian luồng nghiệp vụ phục hồi và tính toàn vẹn của các thao tác đã được tiếp nhận.
