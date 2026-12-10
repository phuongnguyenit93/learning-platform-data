# Giảm ảnh hưởng của công cụ quan sát lên kết quả

Kiểm thử độ tin cậy cần metric, log, trace và hồ sơ tài nguyên để biết hệ thống đã phản ứng ra sao. Tuy nhiên, chính những công cụ thu thập bằng chứng cũng sử dụng CPU, bộ nhớ, mạng, đĩa và thời gian xử lý. Nếu lượng quan sát quá lớn, hệ thống được đo có thể chậm đi, phát sinh hàng đợi hoặc lỗi mà khi không bật công cụ đó sẽ không xuất hiện. Ngược lại, nếu tắt quá nhiều tín hiệu để giảm chi phí, thử nghiệm có thể bỏ lỡ lỗi hiếm, đợt suy giảm ngắn hoặc nguyên nhân của một lần failover.

Đây là hiệu ứng người quan sát: quá trình đo có thể làm thay đổi đối tượng được đo. Mục tiêu không phải loại bỏ mọi chi phí quan sát, mà là hiểu, kiểm soát và báo cáo ảnh hưởng ấy để kết luận kiểm thử vẫn đáng tin cậy. Một kết quả tốt phải cho biết cấu hình quan sát nào đã được bật, chi phí của nó là bao nhiêu, tín hiệu nào có thể bị thiếu và liệu các SLI/SLO vẫn được đo đủ chính xác hay không.

## 1. Công cụ quan sát có thể làm thay đổi hệ thống như thế nào?

Một yêu cầu được xử lý có thể đi qua nhiều lớp đo lường: thư viện instrumentation trong ứng dụng, agent chạy cùng tiến trình, sidecar, collector, exporter, mạng truyền dữ liệu và hệ thống lưu trữ telemetry. Mỗi lớp có chi phí riêng.

| Thành phần quan sát | Chi phí có thể phát sinh | Ảnh hưởng có thể thấy trong thử nghiệm |
|---|---|---|
| Metric và instrumentation trong ứng dụng | CPU để tính toán, cập nhật bộ đếm, khóa đồng bộ và cấp phát bộ nhớ | Tăng latency, contention, GC hoặc giảm throughput |
| Log | Format thông điệp, serialize, ghi đĩa, flush và truyền dữ liệu | Tăng I/O, chiếm dung lượng, làm chậm luồng xử lý nếu ghi đồng bộ |
| Distributed tracing | Tạo span, gắn thuộc tính, lấy mẫu, serialize và truyền span | Tăng CPU, bộ nhớ, network và thời gian xử lý request |
| Profiler | Lấy mẫu stack, đọc bộ đếm phần cứng hoặc theo dõi allocation | Thay đổi CPU, lịch chạy thread và thời gian của các đoạn mã ngắn |
| Agent, sidecar và collector | Chạy tiến trình phụ, chuyển đổi dữ liệu, nén, xếp hàng và retry | Cạnh tranh tài nguyên với dịch vụ hoặc tạo tải mạng và đĩa |
| Backend telemetry | Nhận, lập chỉ mục, tổng hợp và lưu lượng dữ liệu quan sát | Có thể quá tải, làm chậm exporter hoặc gây mất dữ liệu quan sát |
| Công cụ tạo tải | Sinh request, quản lý kết nối, ghi kết quả và tạo báo cáo | Máy tạo tải trở thành nút thắt, khiến tải đến dịch vụ thấp hơn dự kiến |

Ảnh hưởng không chỉ nằm ở CPU trung bình. Ví dụ, log đồng bộ có thể làm tăng p99 latency dù CPU trung bình gần như không đổi. Một nhãn metric có cardinality cao có thể làm bộ nhớ của collector tăng theo số giá trị khác nhau. Một exporter bị nghẽn có thể tạo hàng đợi ngày càng lớn, retry liên tục và cạnh tranh băng thông với ứng dụng.

Do đó, phải quan sát cả dịch vụ được kiểm thử lẫn đường đi của telemetry. Nếu chỉ xem metric của ứng dụng, ta có thể không nhận ra máy tạo tải hoặc collector mới là thành phần đang bão hòa.

## 2. Phân biệt tác động của hệ thống và tác động của phép đo

Khi một lần chạy chậm hơn dự kiến, có ít nhất ba khả năng:

1. Hệ thống có vấn đề thật, chẳng hạn database chậm, lock contention hoặc hàng đợi tăng.
2. Công cụ quan sát làm tăng chi phí xử lý, chẳng hạn trace tạo quá nhiều span hoặc log ghi đồng bộ.
3. Hạ tầng đo hoặc tạo tải bị giới hạn, chẳng hạn collector không theo kịp dữ liệu hoặc máy phát tải không tạo đủ request.

Ba khả năng này có thể xuất hiện cùng lúc. Chỉ nhìn một biểu đồ latency không đủ để phân biệt chúng. Cần đối chiếu thời điểm bật instrumentation, mức sử dụng tài nguyên, lượng telemetry sinh ra, tốc độ xuất dữ liệu, số sự kiện bị drop và mức tải thực sự đến dịch vụ.

Hãy tách hai nhóm chỉ số:

- **SLI của dịch vụ:** tỷ lệ request thành công, latency, throughput, độ sâu hàng đợi, tính đúng đắn của giao dịch và mức độ sẵn sàng. Đây là các chỉ số mô tả chất lượng dịch vụ mà người dùng hoặc hệ thống phụ thuộc nhận được.
- **SLI của đường quan sát:** số metric point, log và span được tạo; tỷ lệ gửi thành công; độ trễ từ lúc phát sinh đến lúc truy vấn được; kích thước hàng đợi; tỷ lệ drop; CPU, memory, network và disk của agent/collector/backend.

Hai nhóm có quan hệ với nhau nhưng không thay thế nhau. Telemetry đến trễ hoặc bị drop có thể khiến dashboard trông như dịch vụ không có lỗi. Ngược lại, telemetry đầy đủ nhưng quá tốn tài nguyên có thể làm dịch vụ chậm hơn. Một thử nghiệm chỉ được xem là có bằng chứng đủ tốt khi cả chất lượng dịch vụ và chất lượng thu thập bằng chứng đều nằm trong phạm vi đã định.

## 3. Thiết lập đường cơ sở và đo chi phí quan sát

Trước khi chạy thử nghiệm dài hạn hoặc fault injection, hãy xác định một đường cơ sở để biết chi phí của từng cấu hình quan sát.

### 3.1. Xác định cấu hình tham chiếu

Ghi lại phiên bản ứng dụng, cấu hình hạ tầng, dữ liệu thử, kiểu request, mức đồng thời, thời lượng, cấu hình máy tạo tải và trạng thái các dependency. Chọn một cấu hình quan sát tối thiểu nhưng vẫn giữ các tín hiệu an toàn cần thiết, chẳng hạn health check, metric tài nguyên cơ bản và kiểm tra thành công từ bên ngoài.

Không nên mặc định rằng “tắt toàn bộ telemetry” là đường cơ sở phù hợp. Khi không còn tín hiệu, ta có thể không phát hiện được tải đã thay đổi, lỗi đã xảy ra hoặc máy tạo tải đã bão hòa. Nếu cần một lượt gần như không instrumentation để định lượng chi phí, vẫn phải giữ giám sát độc lập ở mức tối thiểu và ghi rõ giới hạn của lượt đó.

### 3.2. Tăng mức quan sát theo từng bước

So sánh các cấu hình có chủ đích, ví dụ:

- **Tối thiểu:** kiểm tra từ bên ngoài và metric tài nguyên cơ bản.
- **Vận hành thường ngày:** metric, log có cấu trúc và trace được lấy mẫu theo chính sách đang dùng.
- **Điều tra chuyên sâu:** tăng chi tiết trace, bật thêm log có chọn lọc hoặc profiler trong một khoảng thời gian giới hạn.

Chỉ thay đổi một nhóm cấu hình giữa hai lượt nếu muốn quy kết chênh lệch cho nhóm đó. Nếu cùng lúc bật profiler, tăng tỷ lệ trace và chuyển log sang chế độ đồng bộ, ta sẽ khó biết yếu tố nào tạo ra chi phí.

### 3.3. Đo các đại lượng có thể so sánh

Với một cấu hình tham chiếu và một cấu hình quan sát, có thể tính mức chênh lệch tương đối:

\[
\text{CPU overhead (\%)} =
\frac{\text{CPU}_{quan\ sát}-\text{CPU}_{tham\ chiếu}}
{\text{CPU}_{tham\ chiếu}}\times 100
\]

Tương tự, có thể so sánh memory, network bytes, disk I/O hoặc throughput. Với latency, nên ghi cả chênh lệch tuyệt đối và tương đối:

\[
\Delta p99 = p99_{quan\ sát}-p99_{tham\ chiếu}
\]

Không nên chỉ nhìn CPU trung bình. Hãy xem p95/p99 latency, throughput, mức sử dụng tài nguyên theo thời gian, số lần GC, queue depth, retry, timeout và lỗi. Với một chỉ số có giá trị tham chiếu bằng 0 hoặc rất nhỏ, tỷ lệ phần trăm có thể vô nghĩa; khi đó hãy báo cáo chênh lệch tuyệt đối và đơn vị đo.

Ví dụ minh họa:

| Chỉ số | Quan sát tối thiểu | Quan sát đầy đủ | Chênh lệch |
|---|---:|---:|---:|
| CPU ứng dụng trung bình | 42% | 47% | +5 điểm phần trăm |
| Memory ứng dụng | 1,8 GiB | 2,0 GiB | +0,2 GiB |
| p99 latency | 180 ms | 194 ms | +14 ms |
| Throughput | 2.000 req/s | 1.960 req/s | -2% |
| Network telemetry | 8 MiB/phút | 74 MiB/phút | +66 MiB/phút |

Các số liệu trên chỉ là ví dụ. Chúng cho thấy một cấu hình quan sát có thể tăng tài nguyên và latency, đồng thời giảm throughput. Chưa thể kết luận mức tăng đó có chấp nhận được hay không nếu chưa đối chiếu với mục tiêu dịch vụ, độ biến động giữa các lượt chạy và yêu cầu về độ chính xác của bằng chứng.

### 3.4. Lặp lại và kiểm soát sai lệch

Một lượt chạy đơn lẻ dễ bị ảnh hưởng bởi cache nóng/lạnh, tác vụ nền, autoscaling, nhiễu từ máy khác hoặc thứ tự chạy. Hãy chạy lặp lại, giữ cùng dữ liệu và phân bố tải, đồng bộ đồng hồ, ghi lại thay đổi môi trường và nếu có thể luân phiên thứ tự các cấu hình để giảm sai lệch do thời gian.

So sánh các phân bố và khoảng biến động, không chỉ so hai giá trị trung bình. Nếu chênh lệch nhỏ hơn độ dao động tự nhiên giữa các lượt chạy, chưa có cơ sở chắc chắn để quy kết nó cho instrumentation. Khi đó cần thêm lượt thử hoặc một phương pháp đo độc lập.

Không tự động trừ “chi phí quan sát” khỏi latency hoặc CPU rồi coi kết quả đã hiệu chỉnh là sự thật. Chi phí có thể phụ thuộc tải, đường đi request, số span, số nhãn, tình trạng collector và tương tác giữa các thành phần. Hãy báo cáo số đo thực tế cùng cấu hình quan sát; nếu có ước lượng hiệu chỉnh, phải trình bày phương pháp và độ bất định riêng.

## 4. Giảm chi phí mà vẫn giữ được bằng chứng

### 4.1. Metric: giới hạn cardinality và tần suất

Metric có nhãn như 'user_id', 'request_id' hoặc giá trị tự do có thể tạo ra hàng triệu chuỗi thời gian khác nhau. Cardinality tăng làm tốn bộ nhớ, CPU, dung lượng lưu trữ và thời gian truy vấn.

Nên:

- Chỉ dùng nhãn có tập giá trị hữu hạn và có ý nghĩa vận hành, như route đã chuẩn hóa, trạng thái HTTP hoặc tên dependency.
- Tránh đưa ID người dùng, ID giao dịch, URL chứa tham số động hoặc chuỗi lỗi tự do vào nhãn metric.
- Chọn chu kỳ scrape phù hợp với tốc độ biến đổi của chỉ số; scrape quá dày có thể tăng chi phí mà không cải thiện quyết định.
- Dùng histogram hoặc phân vị phù hợp để theo dõi latency; kiểm tra số bucket và độ phân giải cần thiết.
- Theo dõi số chuỗi thời gian, số mẫu bị từ chối và thời gian xử lý truy vấn ở backend.

Giảm tần suất lấy mẫu có thể làm mất các đợt lỗi rất ngắn. Vì vậy, phải cân bằng chi phí với thời gian tồn tại của sự kiện cần phát hiện. Một sự cố chỉ kéo dài vài giây có thể biến mất giữa hai lần scrape cách nhau một phút.

### 4.2. Log: tránh ghi đồng bộ và nội dung dư thừa

Log chi tiết hữu ích khi điều tra nhưng có thể tạo nhiều thao tác format, serialize, I/O và truyền dữ liệu. Với luồng request nóng, log đồng bộ có thể đưa chi phí ghi trực tiếp vào thời gian phản hồi.

Có thể giảm tác động bằng cách:

- Dùng log có cấu trúc và mức độ phù hợp; tránh lặp lại thông tin đã có trong metric hoặc trace.
- Không ghi payload lớn hoặc toàn bộ đối tượng ở mọi request nếu chỉ cần mã kết quả và một số thuộc tính đã chọn.
- Dùng batch hoặc buffer bất đồng bộ với giới hạn bộ nhớ rõ ràng.
- Xác định chính sách khi buffer đầy: drop có kiểm soát, giảm mức log hoặc backpressure có giới hạn. Không để hàng đợi phát triển vô hạn.
- Lấy mẫu log lặp lại ở các luồng có lưu lượng cao, nhưng giữ lại log cho lỗi, chuyển trạng thái và sự kiện kiểm toán cần thiết.
- Theo dõi log bị drop, dung lượng buffer, thời gian flush và độ trễ ghi.

Không được lấy mẫu hoặc bỏ log theo cách làm mất bằng chứng bắt buộc về giao dịch, bảo mật hoặc thay đổi trạng thái. Chính sách cần phân biệt log chẩn đoán có thể lấy mẫu với sự kiện nghiệp vụ cần được lưu đầy đủ.

### 4.3. Trace: lấy mẫu có mục tiêu

Trace đầy đủ cho mọi request có thể rất tốn kém ở hệ thống có throughput cao. Lấy mẫu head-based quyết định từ đầu request, dễ kiểm soát chi phí nhưng có thể bỏ qua một request chỉ trở nên chậm hoặc lỗi ở cuối luồng. Tail-based sampling có thể giữ lại trace lỗi hoặc latency cao, nhưng cần buffer và collector đủ năng lực để chờ quyết định.

Chính sách có thể kết hợp:

- Lấy mẫu tỷ lệ nhỏ cho request thành công bình thường.
- Giữ lại trace có lỗi, timeout hoặc latency vượt ngưỡng nếu hạ tầng hỗ trợ.
- Ưu tiên các luồng nghiệp vụ quan trọng hoặc dependency có rủi ro cao.
- Giữ trace nhất quán qua các service bằng trace context; tránh mỗi service tự lấy mẫu khiến chuỗi bị đứt.
- Giới hạn số span và thuộc tính trên mỗi trace; tránh gắn dữ liệu lớn hoặc giá trị có cardinality cao.

Khi phân tích p99, cần hiểu rằng phân vị tính từ tập trace được lấy mẫu không nhất thiết đại diện cho toàn bộ request. SLI latency nên được đo bằng metric hoặc phép đo độc lập có cách lấy mẫu và tổng hợp phù hợp. Trace giúp giải thích nguyên nhân của một số request, không mặc nhiên thay thế số đo tổng thể.

### 4.4. Profiler: dùng trong khoảng thời gian và phạm vi rõ ràng

Profiler có thể giúp tìm CPU hotspot, allocation hoặc lock contention nhưng thường có chi phí cao hơn metric cơ bản. Bật profiler liên tục trong mọi bài chạy dài hạn có thể làm thay đổi hành vi cần đo.

Hãy xác định câu hỏi trước khi bật profiler, ví dụ tìm hàm tiêu thụ CPU trong một giai đoạn tải cụ thể. Chỉ bật loại profile và tần suất lấy mẫu cần thiết, giới hạn thời gian, ghi lại cấu hình và so sánh một lượt có profiler với lượt không profiler. Nếu cần đo hiệu năng cuối cùng, xác nhận kết quả bằng lượt chạy theo cấu hình vận hành dự kiến.

### 4.5. Collector và exporter: bảo vệ ứng dụng khi đường telemetry gặp sự cố

Ứng dụng không nên bị treo vô thời hạn chỉ vì backend quan sát không nhận dữ liệu. Cần đặt giới hạn cho queue, retry, timeout, batch size và bộ nhớ. Xác định chính sách khi collector ngừng hoạt động hoặc mất mạng:

- Dữ liệu nào có thể tạm thời drop?
- Dữ liệu nào cần lưu đệm và trong bao lâu?
- Khi queue đầy, ứng dụng có tiếp tục phục vụ không?
- Retry có dùng backoff và jitter để tránh tạo bão request không?
- Có metric độc lập nào báo collector đang mất dữ liệu không?

Chính sách phải phù hợp với loại dữ liệu. Mất một số mẫu debug có thể chấp nhận được trong một phép thử; mất sự kiện bắt buộc để đối soát hoặc kiểm toán có thể làm kết quả không hợp lệ. Không được mặc định mọi telemetry đều có cùng mức quan trọng.

## 5. Bảo đảm tính hợp lệ của các loại kiểm thử độ tin cậy

### 5.1. Kiểm thử tải và SLI/SLO

Máy tạo tải phải có đủ CPU, bộ nhớ, kết nối và băng thông để phát đúng lưu lượng đã định. Theo dõi cả tốc độ request được tạo, tốc độ thực sự đến dịch vụ và tốc độ hoàn tất. Nếu máy tạo tải bão hòa, throughput đo được có thể thấp dù dịch vụ còn khả năng xử lý.

SLI của dịch vụ nên được đo từ góc nhìn độc lập, chẳng hạn client tạo tải ghi nhận thời gian và kết quả request. Đối chiếu với metric phía server để phát hiện chênh lệch. Nếu SLO dựa trên tỷ lệ thành công, cần xác định rõ mẫu số, loại request đủ điều kiện, timeout và lỗi được tính. Telemetry bị drop không được hiểu nhầm là không có lỗi.

Khi đánh giá kết quả, ghi lại cấu hình quan sát đang bật và chi phí của nó. Nếu SLO chỉ đạt khi tắt instrumentation mà môi trường production luôn bật instrumentation, cấu hình kiểm thử chưa đại diện cho vận hành.

### 5.2. Kiểm thử chạy dài hạn

Trong bài chạy dài hạn, chi phí nhỏ có thể tích lũy thành vấn đề lớn. Ví dụ: buffer log không được giải phóng, exporter giữ tham chiếu khiến bộ nhớ tăng, hàng đợi retry phình ra, metric cardinality tăng theo thời gian hoặc file telemetry chiếm hết dung lượng.

Hãy theo dõi xu hướng CPU, memory, queue depth, số chuỗi thời gian, số span, log bytes, drop rate, disk usage và thời gian xử lý telemetry trong toàn bộ lượt chạy. Ghi lại các chu kỳ định kỳ như rotation, batch, refresh token và tác vụ tổng hợp. Một bài chạy ngắn không đủ để chứng minh rằng agent hoặc collector không có rò rỉ tài nguyên.

### 5.3. Fault injection và sự cố ở chính đường quan sát

Fault injection thường tập trung vào dependency của ứng dụng, nhưng đường telemetry cũng là một dependency cần kiểm tra. Có thể mô phỏng collector chậm, backend không khả dụng, mất mạng, buffer đầy hoặc phản hồi lỗi khi gửi dữ liệu.

Tiêu chí cần xác định trước:

- Request nghiệp vụ có tiếp tục đáp ứng trong giới hạn đã đặt không?
- Retry và backoff có bị giới hạn không?
- Queue có giới hạn và có chính sách khi đầy không?
- Ứng dụng có bị block hoặc tăng lỗi do telemetry không?
- Khi collector hoạt động lại, dữ liệu có được gửi bù, gửi trùng hay bị mất?
- Có tín hiệu độc lập báo rằng bằng chứng quan sát đang thiếu không?

Sự cố telemetry phải được phân biệt với sự cố của dịch vụ. Ví dụ, backend trace ngừng nhận dữ liệu không có nghĩa ứng dụng đã ngừng phục vụ; nhưng nếu việc gửi trace làm request timeout thì đường quan sát đã ảnh hưởng trực tiếp đến SLI.

### 5.4. Failover và phục hồi

Khi kiểm tra failover, telemetry cần đủ khả năng cho biết trạng thái trước, trong và sau chuyển đổi. Nếu agent chỉ chạy trên node chính hoặc collector chỉ có ở một vùng, sự cố có thể làm mất chính bằng chứng cần để xác nhận failover.

Kiểm tra timestamp, trace context, nhãn instance/vùng, số sự kiện bị trùng và khoảng trống dữ liệu quanh thời điểm chuyển đổi. Đồng hồ lệch giữa các node có thể khiến thứ tự sự kiện bị hiểu sai. Sau phục hồi, xác định telemetry nào được gửi bù và độ trễ của nó.

Không dùng thời điểm log xuất hiện ở backend làm mốc duy nhất cho thời điểm sự cố xảy ra. Cần phân biệt event time (thời điểm sự kiện phát sinh) với ingest time (thời điểm backend nhận sự kiện). RTO phải được đo theo tiêu chí dịch vụ đã định, bằng các mốc độc lập phù hợp; độ trễ telemetry không được làm sai lệch phép đo phục hồi.

### 5.5. Tính nhất quán dữ liệu

Log và trace có thể bị mất, trùng hoặc đến sai thứ tự khi có retry, buffer hoặc failover. Vì vậy, không nên dùng số lượng log đơn thuần để kết luận số giao dịch đã hoàn tất. Dùng định danh nghiệp vụ hoặc tập giao dịch kiểm thử để đối soát với nguồn dữ liệu có thẩm quyền.

Phân biệt rõ:

- Dữ liệu nghiệp vụ: trạng thái giao dịch, bản ghi và sự kiện mà dịch vụ cam kết xử lý.
- Dữ liệu quan sát: metric, log, trace và profile mô tả quá trình xử lý.

Mất telemetry có thể làm giảm độ tin cậy của bằng chứng mà không đồng nghĩa dữ liệu nghiệp vụ bị mất. Ngược lại, telemetry đầy đủ cũng không chứng minh dữ liệu nghiệp vụ đúng. Hai nhóm cần được xác minh riêng và liên kết bằng định danh, timestamp cùng quy tắc đối soát.

## 6. Ví dụ: trace làm thay đổi kết quả kiểm thử API

Giả sử một API được kiểm thử ở mức 2.000 request/giây. Với cấu hình quan sát tối thiểu, p99 latency là 180 ms. Khi bật trace cho mọi request và ghi nhiều thuộc tính, p99 tăng lên 240 ms, CPU ứng dụng tăng 12 điểm phần trăm và collector có queue tăng liên tục.

Không nên kết luận ngay rằng API có vấn đề hiệu năng 240 ms, cũng không nên tự trừ 60 ms để báo cáo p99 “thực” là 180 ms. Cần kiểm tra lần lượt:

1. Xác nhận máy tạo tải vẫn phát đủ 2.000 request/giây và không bị bão hòa.
2. Xem thời gian CPU, allocation, lock và serialize trong thư viện tracing.
3. Đo số span và kích thước thuộc tính trên mỗi request.
4. Kiểm tra tốc độ export, queue depth, retry và drop ở collector.
5. Chạy lại với trace sampling theo tỷ lệ phù hợp và giới hạn thuộc tính.
6. Lặp lại các cấu hình trong cùng điều kiện để so sánh phân bố latency và mức biến động.

Giả sử cấu hình trace được lấy mẫu làm p99 trở lại 190 ms, queue collector ổn định và tỷ lệ trace lỗi được giữ lại đáp ứng yêu cầu điều tra. Khi đó, báo cáo có thể nêu rõ chi phí của cấu hình trace đầy đủ, kết quả của cấu hình lấy mẫu và giới hạn bằng chứng do sampling tạo ra. Nếu mục tiêu kiểm thử là đo trải nghiệm trong môi trường production, lượt xác nhận cuối cùng phải dùng cấu hình telemetry tương đương production.

Ví dụ này cũng cho thấy cần có hai quyết định riêng: cấu hình nào phù hợp để đo hiệu năng dịch vụ và cấu hình nào đủ chi tiết để chẩn đoán nguyên nhân. Có thể dùng lượt đo hiệu năng với instrumentation vận hành tiêu chuẩn, sau đó chạy lượt điều tra chuyên sâu riêng và công bố rõ cấu hình của từng lượt.

## 7. Quy trình thực hiện trong một chiến dịch kiểm thử

Có thể áp dụng quy trình sau cho mỗi chiến dịch reliability testing:

**Bước 1 — Xác định mục tiêu bằng chứng.** Liệt kê SLI/SLO cần xác minh, lỗi cần phát hiện, mốc failover/phục hồi và loại dữ liệu cần đối soát. Chọn tín hiệu tối thiểu đủ trả lời các câu hỏi đó.

**Bước 2 — Lập bản đồ đường telemetry.** Ghi lại instrumentation trong ứng dụng, agent, sidecar, exporter, collector, backend và máy tạo tải. Xác định tài nguyên chúng dùng chung với dịch vụ và điểm có thể gây backpressure.

**Bước 3 — Thiết lập cấu hình tham chiếu.** Chốt phiên bản, môi trường, tải, dữ liệu, thời lượng và cấu hình quan sát tối thiểu. Đảm bảo có phép đo độc lập để xác nhận request và kết quả nghiệp vụ.

**Bước 4 — Đo chi phí theo từng lớp.** Tăng metric, log, trace hoặc profiler từng bước. So sánh CPU, memory, latency, throughput, network, disk, queue và drop rate. Lặp lại đủ để nhận biết biến động tự nhiên.

**Bước 5 — Đặt giới hạn và chính sách suy giảm.** Quy định queue tối đa, timeout, retry, sampling, batch size và cách xử lý khi backend telemetry không khả dụng. Xác định tín hiệu nào được phép mất và tín hiệu nào phải được bảo toàn.

**Bước 6 — Chạy các kịch bản reliability.** Thực hiện tải, chạy dài hạn, fault injection, failover và phục hồi. Trong mỗi lượt, theo dõi cả SLI dịch vụ lẫn sức khỏe đường quan sát. Kiểm tra riêng dữ liệu nghiệp vụ và dữ liệu telemetry.

**Bước 7 — Đối chiếu và lập báo cáo.** Nêu cấu hình quan sát, chi phí đo được, độ đầy đủ của telemetry, sai lệch có thể có, các giới hạn lấy mẫu và kết luận mà bằng chứng hỗ trợ. Nếu telemetry mất ở một khoảng quan trọng, đánh dấu khoảng đó là thiếu bằng chứng thay vì suy diễn rằng không có lỗi.

## 8. Checklist cho báo cáo kết quả

| Nội dung | Câu hỏi xác minh |
|---|---|
| Cấu hình quan sát | Phiên bản agent, thư viện, collector, sampling và log level đã được ghi lại chưa? |
| Máy tạo tải | Máy tạo tải có phát đủ lưu lượng, không bão hòa CPU, memory, network hoặc kết nối không? |
| Chi phí tài nguyên | Đã đo CPU, memory, network, disk, queue và latency khi thay đổi instrumentation chưa? |
| SLI dịch vụ | Tỷ lệ thành công, latency và throughput có phép đo độc lập hoặc phép đối chiếu phù hợp không? |
| Chất lượng telemetry | Có biết số lượng dữ liệu tạo ra, gửi thành công, bị trễ, bị drop hoặc gửi trùng không? |
| Sampling | Sampling có làm mất sự kiện ngắn, lỗi hiếm hoặc trace cần để phân tích p99 không? |
| Backpressure | Queue, retry và timeout có giới hạn; ứng dụng phản ứng ra sao khi backend quan sát chậm hoặc mất kết nối? |
| Chạy dài hạn | Có theo dõi xu hướng tài nguyên và cardinality để phát hiện tăng trưởng tích lũy không? |
| Fault injection/failover | Có bằng chứng trước, trong và sau sự cố; timestamp và định danh có thể đối chiếu không? |
| Dữ liệu và phục hồi | Dữ liệu nghiệp vụ đã được đối soát riêng; RTO/RPO được đo bằng mốc phù hợp chưa? |
| Giới hạn | Khoảng thời gian thiếu telemetry hoặc sai lệch phép đo đã được nêu rõ chưa? |

## 9. Mẫu kết luận

Một kết luận kiểm thử nên phân biệt kết quả dịch vụ với ảnh hưởng của công cụ đo. Có thể dùng mẫu:

**Mục tiêu:** [SLI/SLO, tải, thời lượng, lỗi hoặc tình huống phục hồi cần xác minh].

**Cấu hình quan sát:** [metric, log, trace, sampling, profiler, agent và collector].

**Chi phí quan sát:** [chênh lệch CPU, memory, p95/p99, throughput, network, disk và queue so với cấu hình tham chiếu].

**Chất lượng bằng chứng:** [tỷ lệ telemetry gửi thành công, drop, độ trễ ingest, sampling và khoảng dữ liệu bị thiếu].

**Kết quả dịch vụ:** [SLI, hành vi failover, tính nhất quán dữ liệu và số đo RTO/RPO trong kịch bản đã chạy].

**Giới hạn và kết luận:** [điều gì đã được xác minh, ảnh hưởng nào có thể đến từ instrumentation, điều gì chưa đủ bằng chứng và lượt kiểm tra tiếp theo].

Tránh kết luận “công cụ quan sát không ảnh hưởng” chỉ vì CPU trung bình không tăng. Hãy dựa trên nhiều chỉ số, đặc biệt là latency ở phân vị cao, throughput, queue, drop và mức biến động giữa các lượt. Nếu không thể định lượng chính xác một tác động, hãy nêu rõ giới hạn thay vì coi tác động đó bằng không.

## 10. Ghi nhớ

Công cụ quan sát là một phần của môi trường kiểm thử và có thể thay đổi kết quả đo. Instrumentation quá nặng có thể làm tăng latency, giảm throughput hoặc tạo lỗi mới; instrumentation quá ít hoặc sampling không phù hợp có thể che khuất lỗi và làm bằng chứng thiếu.

Để kết quả reliability testing đáng tin cậy, cần thiết lập đường cơ sở, tăng mức quan sát theo từng bước, đo chi phí trên cả dịch vụ lẫn đường telemetry, giới hạn queue và retry, chọn sampling theo mục tiêu, đồng thời kiểm tra riêng các kịch bản chạy dài hạn, fault injection, failover, nhất quán dữ liệu và phục hồi. Báo cáo phải công khai cấu hình quan sát, độ đầy đủ của bằng chứng và mọi khoảng đo có thể bị sai lệch. Khi đó, người đọc mới đánh giá được SLI/SLO và kết luận RTO/RPO trong đúng điều kiện đã thử.
