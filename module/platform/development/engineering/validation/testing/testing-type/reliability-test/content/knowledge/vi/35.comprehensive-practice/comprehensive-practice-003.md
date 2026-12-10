# Gây lỗi mạng rồi xác minh circuit breaker mở và đóng lại

Một dịch vụ thường gọi nhiều dependency qua mạng: database, payment gateway, dịch vụ danh tính, API bên thứ ba hoặc một service nội bộ khác. Khi dependency mất kết nối hoặc phản hồi quá chậm, request có thể giữ worker và connection trong thời gian dài. Nếu hệ thống tiếp tục gửi mọi request đến dependency đang lỗi, các timeout và retry có thể làm cả hai phía suy giảm. Circuit breaker giúp giới hạn tác động bằng cách tạm ngừng gọi dependency sau khi phát hiện một mẫu lỗi đủ nghiêm trọng, rồi chỉ cho phép một số request thăm dò khi đến thời điểm kiểm tra phục hồi.

Kiểm thử độ tin cậy cần chứng minh circuit breaker phản ứng đúng với lỗi mạng, bảo vệ tài nguyên khi dependency không đáp ứng, chuyển sang trạng thái thăm dò có giới hạn và đóng lại khi dependency thực sự phục hồi. Chỉ thấy log báo breaker OPEN hoặc CLOSED chưa đủ. Cần đối chiếu trạng thái với request thực tế, số lần gọi dependency, latency, tỷ lệ lỗi, hành vi fallback và kết quả nghiệp vụ.

## 1. Circuit breaker giải quyết vấn đề gì?

Giả sử dịch vụ đơn hàng gọi một dependency để tính phí vận chuyển. Khi dependency bình thường, mỗi request trả lời trong 80 ms. Nếu dependency bị mất mạng, request có thể chờ đến timeout 5 giây. Với 500 request mỗi giây, nhiều worker và connection có thể bị giữ trong lúc chờ. Client cũng có thể retry, làm số lần gọi tăng lên. Những request không liên quan đến lỗi ban đầu có thể bị chậm vì tài nguyên của dịch vụ đã bị chiếm.

Circuit breaker theo dõi kết quả gọi dependency. Khi số lỗi hoặc số lần phản hồi chậm vượt chính sách đã định, breaker mở mạch và chặn các lời gọi mới trong một khoảng thời gian. Ứng dụng có thể trả lỗi nhanh, dùng fallback an toàn hoặc chuyển sang một luồng nghiệp vụ thay thế. Sau thời gian chờ, breaker cho phép một số probe giới hạn để kiểm tra dependency. Nếu probe thành công theo chính sách, breaker đóng lại; nếu probe tiếp tục thất bại, breaker mở lại.

Circuit breaker không sửa dependency và không bảo đảm mọi request đều thành công. Nó giới hạn số request tiếp tục đi vào một dependency đang lỗi, giúp dịch vụ gọi bảo vệ worker, connection và thời gian xử lý của chính nó.

## 2. Ba trạng thái cơ bản

### 2.1. CLOSED — cho phép gọi bình thường

Ở trạng thái CLOSED, lời gọi được chuyển đến dependency. Breaker ghi nhận kết quả theo cửa sổ thống kê đã cấu hình, chẳng hạn số lỗi, tỷ lệ lỗi hoặc tỷ lệ lời gọi chậm.

Các điểm cần xác minh:

- Request hợp lệ được chuyển đến dependency.
- Kết quả thành công và thất bại được ghi nhận đúng.
- Những lỗi không phản ánh sức khỏe dependency không bị tính nhầm.
- Bộ đếm hoặc cửa sổ thống kê được cập nhật đúng khi có request đồng thời.
- Breaker không mở chỉ vì một lỗi đơn lẻ nếu chính sách yêu cầu đủ số mẫu hoặc ngưỡng cao hơn.

### 2.2. OPEN — chặn lời gọi mới

Khi điều kiện lỗi đạt ngưỡng, breaker chuyển sang OPEN. Các lời gọi mới bị chặn ngay tại lớp breaker, không tiếp tục tạo kết nối đến dependency. Tùy thiết kế, ứng dụng có thể:

- Trả lỗi nhanh cho caller.
- Dùng cache hoặc dữ liệu gần nhất nếu nghiệp vụ cho phép.
- Trả kết quả suy giảm có chủ đích.
- Đưa công việc vào hàng đợi bền vững có giới hạn.
- Chuyển sang dependency dự phòng nếu có cơ chế và dữ liệu nhất quán.

Các điểm cần xác minh:

- Số lời gọi thực tế đến dependency giảm mạnh hoặc về zero trong thời gian OPEN, ngoại trừ probe được thiết kế riêng.
- Lời gọi bị chặn trả kết quả nhanh, không chờ timeout mạng.
- Fallback không tạo dữ liệu sai hoặc che giấu một giao dịch có kết quả chưa xác định.
- OPEN không làm mất trạng thái request cần retry hoặc reconciliation.
- Thời gian OPEN được áp dụng đúng và không bị reset bất thường bởi traffic mới.

### 2.3. HALF-OPEN — thăm dò phục hồi có giới hạn

Sau thời gian OPEN, breaker chuyển sang HALF-OPEN để thử xem dependency đã phục hồi chưa. Chỉ một số lượng probe giới hạn được phép đi qua. Nếu các probe đạt điều kiện thành công, breaker đóng lại. Nếu probe thất bại hoặc vượt ngưỡng chậm, breaker quay lại OPEN.

Các điểm cần xác minh:

- Số probe đồng thời không vượt giới hạn.
- Request bình thường không tạo thành một đợt traffic lớn vào dependency.
- Probe dùng timeout phù hợp và có thể bị hủy khi hết deadline.
- Một kết quả probe thành công không đóng breaker quá sớm nếu chính sách yêu cầu nhiều mẫu.
- Probe thất bại đưa breaker trở lại OPEN và đặt thời gian chờ theo chính sách.
- Khi CLOSED trở lại, traffic tăng dần hoặc được điều tiết nếu hệ thống cần tránh recovery storm.

### 2.4. Sơ đồ chuyển trạng thái

    CLOSED
      | lỗi hoặc slow-call đạt ngưỡng
      v
    OPEN
      | hết thời gian chờ
      v
    HALF-OPEN
      | probe đủ thành công       | probe thất bại
      v                           v
    CLOSED                      OPEN

Một số thư viện có thêm trạng thái như DISABLED, FORCED_OPEN hoặc METRICS_ONLY. Ý nghĩa và quy tắc chuyển đổi phụ thuộc thư viện. Bài kiểm thử cần ghi đúng trạng thái và hành vi của implementation đang dùng, không giả định mọi thư viện có cùng chi tiết.

## 3. Hiểu chính sách quyết định mở mạch

Circuit breaker thường dựa trên một hoặc nhiều tín hiệu:

- Số lỗi trong một cửa sổ.
- Tỷ lệ lỗi trên số lời gọi tối thiểu.
- Số lần gọi chậm hoặc tỷ lệ slow-call.
- Thời lượng timeout.
- Loại exception hoặc mã phản hồi.
- Kết quả của một cửa sổ trượt hoặc bucket thống kê.

Ví dụ, một chính sách minh họa có thể mở breaker khi có ít nhất 10 lời gọi trong cửa sổ và ít nhất 50% lời gọi thất bại. Nếu chỉ có 2 lời gọi và cả hai đều lỗi, điều kiện số mẫu tối thiểu chưa đạt nên breaker chưa mở. Điều này tránh phản ứng quá nhạy với một vài lỗi ngẫu nhiên ở tải thấp.

Một chính sách khác có thể mở khi tỷ lệ slow-call vượt 60%, với slow-call được định nghĩa là lời gọi lâu hơn 800 ms. Khi đó, dependency vẫn trả kết quả nhưng chậm đến mức gây nguy cơ cạn worker.

Các giá trị trên chỉ là ví dụ. Ngưỡng thực tế phải được xác định bằng baseline, timeout của request, năng lực dependency và yêu cầu SLO.

### 3.1. Cửa sổ thống kê

Các cách phổ biến:

- **Count-based window:** tính trên N lời gọi gần nhất.
- **Time-based window:** tính trên một khoảng thời gian gần đây.
- **Sliding window:** cập nhật theo các lời gọi hoặc bucket thời gian trượt.
- **Consecutive failures:** mở sau một số lỗi liên tiếp.

Mỗi cách có hành vi khác nhau khi traffic thay đổi. Count-based window có thể cần thời gian dài mới đủ mẫu ở tải thấp. Time-based window có thể chứa rất ít lời gọi nếu traffic giảm. Consecutive failures nhạy với chuỗi lỗi nhưng có thể mở quá thường xuyên khi dependency có lỗi chập chờn.

### 3.2. Phân loại lỗi được tính

Không phải mọi lỗi đều cho thấy dependency không khỏe:

| Kết quả | Có thường nên tính là lỗi dependency? | Lưu ý |
|---|---|---|
| Connection refused | Có | Endpoint không nhận kết nối |
| Connection reset | Có | Kết nối bị đóng bất ngờ |
| Connect/read timeout | Có | Dependency hoặc đường mạng không đáp ứng trong deadline |
| DNS resolution failure | Thường có | Nếu DNS là một phần của đường gọi dependency |
| HTTP 5xx | Thường có | Cần xem hợp đồng và nguồn phát sinh |
| HTTP 429 | Tùy chính sách | Có thể là quota riêng hoặc quá tải dependency |
| HTTP 4xx do request sai | Thường không | Không phản ánh sức khỏe dependency |
| Lỗi validation ở caller | Không | Request không hợp lệ trước khi gọi dependency |
| Caller cancellation | Thường không | Có thể do client rời đi, không phải dependency lỗi |
| Lỗi lập trình trong caller | Không | Không nên làm breaker mở vì lỗi nội bộ |
| Slow response vượt ngưỡng | Có thể có | Cần định nghĩa slow-call threshold |

Nếu mọi exception đều được tính là lỗi, một bug trong caller hoặc dữ liệu đầu vào sai có thể làm breaker mở dù dependency vẫn khỏe. Ngược lại, nếu bỏ qua timeout hoặc reset, breaker có thể không mở khi cần.

### 3.3. Ngưỡng tối thiểu và tính đồng thời

Khi nhiều request hoàn tất gần cùng lúc, nhiều thread có thể cùng nhìn thấy tỷ lệ lỗi vượt ngưỡng. Implementation phải xử lý cập nhật trạng thái một cách an toàn. Một số lời gọi có thể đã được cấp quyền đi qua trước khi trạng thái OPEN có hiệu lực; cần xác định và kiểm tra giới hạn này.

Không yêu cầu số lời gọi đang bay về zero ngay tại đúng thời điểm chuyển OPEN. Điều cần chứng minh là sau khi trạng thái được áp dụng, lời gọi mới bị chặn theo chính sách và các lời gọi đang chạy được xử lý theo timeout/cancellation đã định.

## 4. Phân biệt lỗi mạng với lỗi ở lớp ứng dụng

Một thử nghiệm chỉ làm API trả 500 có thể kiểm tra phản ứng với mã lỗi, nhưng không nhất thiết kiểm tra được hành vi kết nối, DNS hoặc timeout mạng. Cần chọn fault phù hợp với giả thuyết.

| Loại fault | Hiện tượng quan sát | Điều cần xác minh |
|---|---|---|
| Connection refused | Kết nối bị từ chối ngay | Breaker tính lỗi kết nối và mở theo ngưỡng |
| Connection reset | Kết nối bị đóng bất ngờ | Client xử lý lỗi và không retry vô hạn |
| Packet loss | Request hoặc response bị mất | Timeout, retry và slow-call được ghi nhận |
| Network latency | Phản hồi đến muộn | Slow-call threshold và timeout hoạt động |
| Network blackhole | Không có phản hồi | Request kết thúc theo deadline; breaker mở |
| DNS failure | Không phân giải được hostname | Lỗi DNS được phân loại đúng; recovery sau khi DNS hoạt động lại |
| Bandwidth restriction | Truyền dữ liệu chậm | Request lớn và nhỏ có hành vi phù hợp |
| Partial partition | Một số instance hoặc vùng mất đường đến dependency | Trạng thái breaker theo từng instance hoặc theo cụm đúng thiết kế |
| Dependency process down | Endpoint không có tiến trình phục vụ | Breaker mở và dependency được phát hiện lỗi |

Các fault không tương đương nhau. Connection refused thường thất bại nhanh; blackhole thường chờ đến timeout. Packet loss có thể tạo kết quả không ổn định. DNS failure có thể bị che bởi cache DNS hoặc connection pool đang mở. Cần ghi rõ fault nào được tạo và lớp nào chịu tác động.

## 5. Chuẩn bị môi trường fault injection an toàn và có thể lặp lại

### 5.1. Sơ đồ thử nghiệm

Một topology đơn giản:

    Load generator
          |
          v
    Service under test
          |
          v
    Circuit breaker
          |
          v
    Fault proxy / network control
          |
          v
    Test dependency

Fault proxy hoặc công cụ điều khiển mạng nằm giữa service và dependency giúp tạo delay, reset, packet loss hoặc chặn kết nối trong phạm vi thử nghiệm. Có thể dùng proxy thử nghiệm, service mesh fault injection hoặc nền tảng chaos engineering đã được cấu hình cho môi trường test.

Không đặt fault rule rộng trên mạng dùng chung. Phạm vi phải giới hạn theo namespace, workload, label, endpoint hoặc proxy của dependency thử nghiệm. Trước khi chạy, xác định rõ cách tắt fault, thời hạn tự hết hiệu lực và người chịu trách nhiệm khôi phục môi trường.

### 5.2. Điều kiện trước khi chạy

Kiểm tra:

- Dùng môi trường kiểm thử hoặc staging được chỉ định.
- Dependency là bản thử nghiệm hoặc endpoint an toàn cho fault injection.
- Có baseline và SLI/SLO mục tiêu.
- Đã biết timeout, retry policy, breaker thresholds và thời gian OPEN.
- Có quyền quan sát breaker state, số lời gọi đi qua và số lời gọi bị chặn.
- Có thể dừng tải và gỡ fault ngay khi vượt điều kiện dừng.
- Có test data và request ID để đối soát.
- Có giới hạn concurrency và thời lượng thử.

Không dùng fault injection để chặn DNS, route hoặc cổng mạng dùng chung nếu chưa xác định chính xác blast radius. Một lỗi cấu hình phạm vi có thể làm gián đoạn các dịch vụ ngoài bài thử.

### 5.3. Baseline trước fault

Chạy request bình thường đủ lâu để xác nhận:

- Breaker ở CLOSED.
- Tỷ lệ thành công và latency ở mức baseline.
- Request được chuyển đến dependency đúng số lượng dự kiến.
- Không có timeout hoặc retry bất thường.
- Metric và log có thể liên kết bằng request ID.
- Health check và telemetry đang hoạt động.

Nếu baseline đã có lỗi, không nên tiếp tục và quy kết mọi thay đổi sau đó cho fault injection. Hãy ghi lại lỗi nền và xác định có thể phân biệt kết quả hay không.

## 6. Kịch bản thực hành: gây lỗi mạng, mở breaker và phục hồi

Ví dụ sử dụng API tính phí vận chuyển. Service gọi test dependency qua một fault proxy. Chính sách minh họa:

- Timeout lời gọi dependency: 1 giây.
- Slow-call threshold: 800 ms.
- Cửa sổ: 10 lời gọi gần nhất.
- Số lời gọi tối thiểu: 10.
- Ngưỡng lỗi: 50%.
- Thời gian OPEN: 15 giây.
- HALF-OPEN: tối đa 2 probe đồng thời.
- Đóng breaker sau khi 2 probe thành công liên tiếp.

Các giá trị này chỉ dùng để minh họa quy trình; cần thay bằng cấu hình thực tế của bài thử.

### Bước 1 — Xác nhận trạng thái CLOSED

Gửi một lượng request ổn định qua service. Ghi:

- Số request đến service.
- Số lời gọi thực tế đến dependency.
- Tỷ lệ thành công.
- p50/p95/p99 latency.
- Breaker state.
- Số request đang xử lý và số retry.

Kết quả mong đợi: breaker CLOSED, request hợp lệ đến dependency và không có lỗi vượt ngưỡng.

### Bước 2 — Tạo fault mạng có giới hạn

Bật fault ở proxy dành riêng cho dependency thử nghiệm. Chọn một kiểu lỗi cụ thể, chẳng hạn:

- Reset kết nối cho mọi kết nối mới.
- Thêm độ trễ lớn hơn timeout của caller.
- Chặn response để mô phỏng blackhole.
- Thêm packet loss có tỷ lệ đã định.

Chỉ dùng một kiểu fault trong lượt đầu để biết rõ nguyên nhân. Ghi thời điểm bật rule, phạm vi áp dụng và xác nhận request thực sự đi qua proxy đang bị tác động.

### Bước 3 — Đưa đủ request để kích hoạt ngưỡng

Gửi tải phù hợp để cửa sổ thống kê có đủ số mẫu tối thiểu. Với ví dụ trên, cần ít nhất 10 lời gọi được tính. Theo dõi số lỗi và slow-call.

Kết quả mong đợi:

- Lời gọi lỗi được phân loại đúng.
- Breaker chuyển từ CLOSED sang OPEN khi điều kiện đạt.
- Thời điểm chuyển trạng thái được ghi nhận.
- Số lời gọi mới đến dependency giảm theo hành vi OPEN.
- Request bị chặn trả kết quả nhanh hoặc dùng fallback đã định.

Nếu breaker không mở, kiểm tra ngưỡng, số mẫu tối thiểu, exception mapping, cửa sổ và việc fault có thực sự đi qua dependency path hay không.

### Bước 4 — Xác minh OPEN

Trong thời gian OPEN, tiếp tục gửi một lượng request có giới hạn. Đếm số lời gọi bị chặn và số lời gọi thực tế đến dependency.

Kết quả mong đợi:

- Request mới không tiếp tục tạo kết nối đến dependency, ngoại trừ probe được thiết kế riêng.
- Thời gian phản hồi của request bị chặn ngắn hơn timeout mạng.
- Worker và connection pool không tăng vô hạn.
- Fallback hoặc lỗi trả về đúng hợp đồng.
- Không có retry nội bộ tiếp tục gọi dependency qua breaker.

Một chỉ số quan trọng là tỷ lệ lời gọi bị chặn so với tổng request đến trong thời gian OPEN. Nếu service trả lỗi nhanh nhưng vẫn phát sinh số lượng lớn lời gọi đến dependency, breaker chưa bảo vệ đúng đường gọi hoặc một nhánh code đang bỏ qua breaker.

### Bước 5 — Gỡ fault và chờ hết thời gian OPEN

Tắt fault rule trong proxy và xác nhận dependency có thể phản hồi bình thường. Không ép breaker đóng ngay nếu mục tiêu là kiểm tra cơ chế tự phục hồi. Đợi đến khi open duration hết.

Kết quả mong đợi: breaker chuyển sang HALF-OPEN theo chính sách. Nếu fault chưa thực sự được gỡ, probe sẽ thất bại và breaker phải mở lại.

### Bước 6 — Xác minh HALF-OPEN

Gửi một đợt request vừa phải. Theo dõi số probe đồng thời và số lời gọi được chuyển đến dependency.

Kết quả mong đợi:

- Chỉ số probe tối đa đã cấu hình được đi qua.
- Các request thông thường khác bị chặn, xếp hàng hoặc xử lý theo chính sách HALF-OPEN.
- Probe thành công được ghi nhận.
- Khi đủ số probe thành công, breaker chuyển CLOSED.
- Nếu một probe thất bại, breaker trở lại OPEN theo quy tắc.

Không tạo tải lớn trong HALF-OPEN. Nếu nhiều request cùng được phép đi qua do race condition, dependency vừa phục hồi có thể bị quá tải trở lại.

### Bước 7 — Xác minh CLOSED sau phục hồi

Sau khi breaker đóng, tăng tải từ từ. Xác minh:

- Request tiếp tục được chuyển đến dependency.
- Tỷ lệ thành công và latency trở về vùng baseline.
- Retry rate không tăng bất thường.
- Không còn lỗi từ fault proxy.
- Queue hoặc backlog được xử lý theo tốc độ an toàn.
- Không có request hoặc giao dịch bị mất, trùng hoặc ở trạng thái chưa xác định.

Giữ quan sát đủ lâu để phát hiện breaker mở lại do dependency vẫn chập chờn. Một lần đóng thành công ngay sau hai probe không chứng minh dependency đã ổn định trong thời gian dài.

## 7. Bằng chứng cho từng chuyển trạng thái

Không nên chỉ dựa vào một log event. Thu thập nhiều tín hiệu độc lập:

| Giai đoạn | Breaker state | Lời gọi dependency | SLI và hành vi cần thấy |
|---|---|---|---|
| Baseline | CLOSED | Có, theo lưu lượng request | Success rate và latency bình thường |
| Fault bắt đầu | CLOSED, sau đó OPEN | Lỗi hoặc chậm tăng | Error/slow-call rate vượt ngưỡng |
| OPEN | OPEN | Không có lời gọi mới ngoài probe đặc biệt | Fast-fail hoặc fallback; tài nguyên được bảo vệ |
| Chờ phục hồi | OPEN | Không có hoặc rất ít probe | Không tạo retry storm |
| Thăm dò | HALF-OPEN | Chỉ số probe giới hạn | Probe có timeout và kết quả được ghi nhận |
| Phục hồi | CLOSED | Traffic trở lại có kiểm soát | SLI ổn định và dependency đáp ứng |

Các metric hữu ích:

- Circuit breaker state theo tên breaker và instance.
- Số lần chuyển CLOSED → OPEN, OPEN → HALF-OPEN và HALF-OPEN → CLOSED.
- Số lời gọi được cho qua, bị chặn và được dùng làm probe.
- Failure rate và slow-call rate trong cửa sổ.
- Open duration thực tế.
- Probe success/failure count.
- Dependency latency, timeout, reset và DNS failure.
- Request success rate, p95/p99 và throughput phía caller.
- Retry rate, in-flight requests, worker utilization và connection pool usage.
- Fallback count và kết quả nghiệp vụ của fallback.

Gắn breaker name, dependency name, instance/region, request ID và fault experiment ID vào log hoặc trace. Với metric, dùng nhãn có cardinality giới hạn; không đưa request ID hoặc user ID vào nhãn.

## 8. Ma trận fault injection cần thử

Sau khi kịch bản cơ bản hoạt động, mở rộng theo từng loại lỗi:

| Kịch bản | Fault | Kỳ vọng chính |
|---|---|---|
| Kết nối bị từ chối | Connection refused | Lỗi được đếm và breaker mở theo ngưỡng |
| Kết nối bị reset | Reset sau khi kết nối | Caller xử lý lỗi, không retry vô hạn |
| Mất gói | Packet loss | Timeout hoặc slow-call được ghi nhận đúng |
| Độ trễ cao | Delay vượt slow-call threshold | Breaker có thể mở dù dependency chưa trả 5xx |
| Blackhole | Không có response | Timeout kết thúc theo deadline; OPEN chặn lời gọi tiếp |
| DNS lỗi | Không phân giải hostname | Lỗi DNS được tính theo chính sách; sau phục hồi, resolver cập nhật |
| Lỗi chập chờn | Một phần request lỗi | Ngưỡng và cửa sổ tránh mở/đóng liên tục |
| Dependency phục hồi chậm | Probe đầu thành công, sau đó chậm hoặc lỗi | HALF-OPEN không đóng quá sớm |
| Một instance lỗi mạng | Chỉ một instance bị ảnh hưởng | Trạng thái breaker theo instance/cụm đúng thiết kế |
| Tải tăng khi OPEN | Client tiếp tục gửi request | Lời gọi dependency vẫn bị chặn; caller không làm cạn tài nguyên |

Không cần chạy mọi fault cùng lúc. Mỗi lượt nên có giả thuyết, phạm vi, thời lượng, tiêu chí thành công và điều kiện dừng riêng. Sau khi hiểu từng loại, có thể chạy kịch bản kết hợp để kiểm tra tương tác giữa retry, load shedding và circuit breaker.

## 9. Circuit breaker, retry và fallback phải phối hợp đúng

### 9.1. Retry không được vượt qua breaker

Nếu retry được đặt bên ngoài breaker, mỗi lần retry có thể được breaker nhìn thấy như một lời gọi mới. Nếu retry nằm bên trong breaker, breaker có thể chỉ thấy kết quả cuối sau nhiều lần thử. Cả hai cách đều có trade-off; điều quan trọng là phải hiểu thứ tự middleware và giới hạn tổng số lần gọi.

Một cấu trúc cần kiểm tra:

    Caller
      -> Deadline / timeout
      -> Retry policy có giới hạn
      -> Circuit breaker
      -> Bulkhead / concurrency limit
      -> Network client
      -> Dependency

Thứ tự thực tế phụ thuộc thư viện. Kiểm thử cần xác nhận một request không tạo ra số lần retry vượt ngân sách và breaker có thể chặn các lần gọi tiếp theo khi OPEN.

### 9.2. Fallback phải đúng nghiệp vụ

Fallback có thể là cache, kết quả mặc định, thông báo tạm thời hoặc hàng đợi. Không phải fallback nào cũng an toàn:

- Giá vận chuyển cũ có thể chấp nhận trong thời gian ngắn nếu có timestamp và chính sách rõ.
- Trạng thái thanh toán mặc định thành công là không an toàn.
- Ghi vào queue có thể phù hợp nếu queue bền vững, có giới hạn và hỗ trợ idempotency.
- Trả dữ liệu stale cần thể hiện độ cũ nếu nghiệp vụ phụ thuộc tính cập nhật.

Kiểm thử cần đối chiếu kết quả fallback với bất biến nghiệp vụ, không chỉ xác nhận response có mã thành công.

### 9.3. Tránh retry storm khi breaker đóng lại

Khi breaker chuyển CLOSED, hàng loạt client có thể cùng thử lại. Cần kiểm tra:

- Client retry có backoff và jitter.
- Có retry budget hoặc giới hạn concurrency.
- HALF-OPEN chỉ cho phép probe giới hạn.
- Admission hoặc rate limit bảo vệ dependency khi mở lại.
- Queue được drain có kiểm soát.

## 10. Các lỗi kiểm thử thường gặp

- **Chỉ mô phỏng HTTP 500:** không kiểm tra timeout, reset, DNS hoặc network blackhole.
- **Không xác minh fault đã tác động đúng đường:** rule bật nhưng request dùng connection hoặc endpoint khác.
- **Không ghi baseline:** không biết trạng thái bình thường trước thử nghiệm.
- **Ngưỡng không đủ mẫu:** kết luận breaker không hoạt động dù chưa đạt minimum calls.
- **Mọi exception đều tính là lỗi:** lỗi caller hoặc validation làm breaker mở sai.
- **Timeout quá dài:** worker bị giữ lâu và tài nguyên cạn trước khi breaker mở.
- **OPEN nhưng vẫn có traffic đến dependency:** có nhánh gọi bỏ qua breaker hoặc probe không được giới hạn.
- **HALF-OPEN cho quá nhiều request:** dependency bị dồn tải khi vừa phục hồi.
- **Đóng breaker sau một probe không đại diện:** dependency vẫn chập chờn.
- **Không kiểm tra trạng thái theo instance:** một số node OPEN, node khác CLOSED và tiếp tục tạo tải lớn.
- **Gỡ fault nhưng không xác nhận:** thử nghiệm kết thúc trong trạng thái môi trường vẫn bị chặn.
- **Chỉ nhìn log chuyển trạng thái:** không chứng minh số lời gọi và SLI thực tế phù hợp.

## 11. Điều kiện dừng và khôi phục thử nghiệm

Trước khi bật fault, xác định điều kiện dừng:

- Tỷ lệ lỗi phía caller vượt giới hạn an toàn.
- Tài nguyên của môi trường test vượt ngưỡng.
- Fault tác động nhầm đến dependency hoặc namespace ngoài phạm vi.
- Health check hoặc công cụ điều khiển fault không còn truy cập được.
- Có dấu hiệu dữ liệu thử bị sai hoặc tác dụng phụ ngoài dự kiến.
- Thời lượng thử vượt giới hạn đã phê duyệt.

Quy trình kết thúc:

1. Dừng load generator hoặc giảm tải về mức an toàn.
2. Gỡ fault rule và xác nhận proxy/network path trở lại bình thường.
3. Kiểm tra DNS, connection pool và các kết nối mới.
4. Đợi breaker đi qua HALF-OPEN và CLOSED theo cơ chế tự nhiên, hoặc dùng thao tác reset được tài liệu hóa cho môi trường test.
5. Xác minh request bình thường thành công.
6. Kiểm tra queue, retry, fallback và dữ liệu thử.
7. Ghi nhận mọi cấu hình đã thay đổi và trả môi trường về trạng thái ban đầu.

Không chỉ tắt công cụ fault injection rồi giả định mạng đã phục hồi. Cần gửi request kiểm chứng từ service under test đến dependency và xác nhận kết quả.

## 12. Ví dụ phân tích kết quả

Giả sử baseline có 1.000 request/giây, dependency latency p99 là 120 ms và success rate là 99,95%. Khi bật network blackhole:

- Timeout tăng nhanh.
- Sau khi cửa sổ đủ mẫu, breaker chuyển OPEN.
- Số lời gọi mới đến dependency giảm gần zero.
- Caller nhận fast-fail hoặc fallback trong thời gian ngắn.
- Worker utilization không tiếp tục tăng.

Sau 15 giây, breaker chuyển HALF-OPEN. Hai probe được phép đi qua; probe đầu thành công, probe thứ hai timeout. Breaker quay lại OPEN. Sau khi fault được gỡ, lần HALF-OPEN tiếp theo có hai probe thành công và breaker đóng.

Đánh giá:

1. **Phát hiện lỗi:** breaker mở đúng sau khi đạt số mẫu và tỷ lệ lỗi.
2. **Cô lập:** số lời gọi dependency trong OPEN giảm theo chính sách.
3. **Bảo vệ caller:** latency của fast-fail thấp hơn timeout mạng và tài nguyên không tăng vô hạn.
4. **Thăm dò:** số probe HALF-OPEN không vượt giới hạn.
5. **Phục hồi:** probe thất bại đưa breaker trở lại OPEN; probe thành công đủ điều kiện đưa breaker về CLOSED.
6. **Ổn định:** sau khi CLOSED, success rate và latency trở lại vùng baseline mà không có retry storm.

Nếu breaker chuyển CLOSED ngay sau probe đầu tiên, kết quả có thể không đạt chính sách yêu cầu hai probe thành công. Nếu breaker vẫn OPEN dù dependency đã phục hồi, kiểm tra open duration, probe timeout, exception mapping, DNS cache và điều kiện chuyển trạng thái. Không kết luận thư viện bị lỗi trước khi xác nhận fault đã được gỡ và probe thực sự đi đến dependency đúng.

## 13. Checklist cho báo cáo

| Nhóm | Câu hỏi xác minh |
|---|---|
| Phạm vi | Môi trường, service, dependency, instance và fault proxy có đúng phạm vi không? |
| Baseline | Breaker CLOSED, SLI và latency bình thường trước fault chưa? |
| Cấu hình | Failure threshold, minimum calls, window, slow-call threshold, open duration và probe limit đã ghi chưa? |
| Fault | Loại lỗi mạng, thời điểm bật/tắt và phạm vi tác động có bằng chứng không? |
| Detection | Lỗi được phân loại đúng và breaker chuyển OPEN theo ngưỡng không? |
| OPEN | Lời gọi mới bị chặn, fast-fail/fallback đúng và dependency không tiếp tục bị dồn tải không? |
| HALF-OPEN | Số probe có giới hạn; probe thất bại/thành công tạo chuyển trạng thái đúng không? |
| CLOSED | Traffic trở lại có kiểm soát; SLI và latency có ổn định không? |
| Retry | Retry budget, backoff, jitter và idempotency có đúng không? |
| Data correctness | Fallback, queue và request chưa rõ kết quả có giữ đúng bất biến không? |
| Observability | State transition, request, probe, dependency call và fault experiment có thể liên kết không? |
| Cleanup | Fault đã được gỡ, môi trường đã phục hồi và không còn rule thử nghiệm không? |

## 14. Mẫu kết luận

**Mục tiêu:** [dependency và hành vi circuit breaker cần xác minh].

**Môi trường và cấu hình:** [service, dependency, instance, threshold, window, timeout, open duration và probe limit].

**Baseline:** [request rate, success rate, p95/p99, dependency latency và breaker state].

**Fault injection:** [loại fault, phạm vi, thời điểm bắt đầu/kết thúc và bằng chứng tác động].

**Chuyển trạng thái:** [thời điểm CLOSED → OPEN → HALF-OPEN → CLOSED hoặc quay lại OPEN; điều kiện kích hoạt từng bước].

**Bảo vệ tài nguyên:** [số lời gọi bị chặn, lời gọi còn đến dependency, fast-fail, retry, worker và connection].

**Phục hồi:** [probe, kết quả dependency, SLI sau đóng breaker, backlog và thời gian ổn định].

**Giới hạn:** [loại fault chưa thử, khác biệt với lỗi node/region hoặc khoảng telemetry thiếu].

**Kết luận:** [các tiêu chí đạt/không đạt và hành động tiếp theo].

Kết luận phải nêu rõ breaker có mở đúng ngưỡng, chặn lời gọi khi OPEN, giới hạn probe khi HALF-OPEN và chỉ đóng khi dependency đáp ứng điều kiện. Nếu chỉ quan sát thấy state chuyển mà không đối chiếu traffic và kết quả nghiệp vụ, bằng chứng chưa đầy đủ.

## 15. Ghi nhớ

Circuit breaker có ba trạng thái chính: CLOSED cho phép gọi, OPEN chặn lời gọi mới và HALF-OPEN thăm dò phục hồi với số lượng giới hạn. Kiểm thử mạng cần tạo đúng loại fault, xác nhận fault tác động đến đường gọi, theo dõi lỗi và slow-call, rồi đối chiếu mỗi lần chuyển trạng thái với số lời gọi thực tế.

Một bài thử hoàn chỉnh phải chứng minh breaker mở đúng ngưỡng, giảm lời gọi đến dependency, bảo vệ tài nguyên, không tạo retry storm, thăm dò có giới hạn và đóng lại khi dependency đã phục hồi. Sau cùng cần xác minh SLI, dữ liệu, fallback và môi trường thử nghiệm đều trở về trạng thái an toàn. Chỉ khi có bằng chứng ở cả state machine lẫn hành vi thực tế, ta mới kết luận được circuit breaker bảo vệ dịch vụ đúng cách khi mạng gặp sự cố.
