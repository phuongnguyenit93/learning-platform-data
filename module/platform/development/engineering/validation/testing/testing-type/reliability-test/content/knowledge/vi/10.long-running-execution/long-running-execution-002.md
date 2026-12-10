# Chọn thời lượng từ chu kỳ tài nguyên và hành vi cần quan sát

Thời lượng của một bài kiểm thử chạy dài hạn cần được chọn theo những hành vi mà hệ thống phải có cơ hội thực hiện và lặp lại. Một phiên chạy vài giờ có thể đủ để phát hiện lỗi tăng bộ nhớ nhanh, nhưng không đủ để đi qua thời điểm hết hạn phiên, tác vụ dọn dữ liệu ban đêm hoặc chu kỳ checkpoint của cơ sở dữ liệu. Ngược lại, chạy liên tục nhiều ngày mà không xác định điều cần quan sát có thể tạo nhiều dữ liệu nhưng vẫn bỏ sót rủi ro quan trọng.

Với kiểm thử độ tin cậy, hãy bắt đầu từ mục tiêu SLI/SLO và danh sách chu kỳ tài nguyên, tác vụ định kỳ, ngưỡng kích hoạt và phụ thuộc cần kiểm tra. Sau đó xác định số lần mỗi hành vi cần xuất hiện, thời gian cần để hành vi hoàn tất và khoảng quan sát sau sự kiện. Thời lượng cuối cùng phải đủ để đánh giá cả trạng thái ổn định, suy giảm tích lũy và khả năng trở lại bình thường.

## 1. Thời lượng phải trả lời một câu hỏi kiểm thử

Kiểm thử chạy dài hạn (soak test hoặc endurance test) giữ một hồ sơ tải và điều kiện vận hành trong thời gian đủ dài để phát hiện lỗi không xuất hiện trong bài kiểm thử ngắn. Các lỗi thường tích lũy theo thời gian hoặc chỉ xuất hiện khi một chu kỳ vận hành diễn ra, ví dụ:

- Bộ nhớ, số kết nối, file descriptor, luồng hoặc bộ đệm tăng dần sau mỗi chu kỳ xử lý.
- Bộ nhớ đệm hết TTL, bị eviction hoặc được làm mới; dữ liệu cũ có thể tồn tại lâu hơn dự kiến.
- Garbage collection, checkpoint, compaction, vacuum hoặc tác vụ dọn dữ liệu gây ra đợt tăng độ trễ định kỳ.
- Token, phiên, lease, khóa hoặc chứng thư hết hạn và cần gia hạn.
- Hàng đợi tích lũy, message hết visibility timeout, bị retry hoặc chuyển sang dead-letter.
- Bản sao dữ liệu đồng bộ chậm, tác vụ nền chạy theo lịch hoặc bộ lập lịch phân phối tải thay đổi theo thời gian.
- Autoscaling, rotation, backup, snapshot hoặc tác vụ bảo trì định kỳ làm thay đổi tài nguyên và hành vi dịch vụ.

Một bài kiểm thử có giá trị khi trả lời được câu hỏi cụ thể: hệ thống có duy trì SLI trong suốt các chu kỳ đã chọn không; tài nguyên có ổn định sau mỗi chu kỳ không; và sau khi tải hoặc lỗi kết thúc, hệ thống có phục hồi về trạng thái chấp nhận được không?

Do đó, thời lượng không nên chỉ được mô tả bằng một con số như “chạy 24 giờ”. Cần ghi rõ chu kỳ nào được bao phủ, mỗi chu kỳ xuất hiện bao nhiêu lần, cần quan sát điều gì trước và sau sự kiện, và tiêu chí nào xác nhận bài kiểm thử hoàn tất.

## 2. Lập danh sách chu kỳ tài nguyên và hành vi cần quan sát

Trước khi chọn thời lượng, lập danh mục các chu kỳ từ cấu hình thực tế, mã ứng dụng, lịch vận hành và hành vi quan sát được. Không suy đoán chu kỳ chỉ từ tên thành phần. Một số nhóm cần xem xét:

| Nhóm | Chu kỳ hoặc điều kiện kích hoạt | Hành vi cần quan sát |
| --- | --- | --- |
| Bộ nhớ và runtime | Garbage collection, cấp phát/thu hồi bộ nhớ, cache eviction, giới hạn heap | Bộ nhớ sau GC có trở về mức nền không; thời gian pause và độ trễ có tăng dần không |
| Kết nối và phiên | Connection idle timeout, pool recycle, session/token expiration, lease renewal | Kết nối có được tạo lại đúng cách; phiên có gia hạn; request đầu tiên sau hết hạn có lỗi không |
| Cơ sở dữ liệu và lưu trữ | Checkpoint, compaction, vacuum, log rotation, quota hoặc dung lượng tăng | Độ trễ truy vấn, I/O, lock, dung lượng và tính nhất quán dữ liệu |
| Hàng đợi và xử lý nền | Poll interval, visibility timeout, retry delay, lịch batch, dead-letter | Backlog, tuổi message, số lần retry và khả năng xử lý hết hàng đợi |
| Phân tán và sao chép | Replication interval, heartbeat, leader lease, đồng bộ theo lô | Replication lag, chuyển vai trò, dữ liệu đọc lại và xung đột |
| Hạ tầng | Autoscaling, health check, thay node, rotation chứng thư, backup/snapshot | Gián đoạn, tái kết nối, thay đổi năng lực và khả năng tiếp tục xử lý |
| Tác vụ định kỳ | Cron job, báo cáo, dọn dữ liệu, tổng hợp hoặc đối soát | Tác vụ có chạy đúng lịch, chạy lặp an toàn và không làm ảnh hưởng SLO |

Với mỗi hành vi, ghi lại:

1. Chu kỳ hoặc điều kiện kích hoạt thực tế, lấy từ cấu hình hoặc quan sát.
2. Thời điểm bắt đầu, thời gian hoàn tất và độ biến thiên có thể có.
3. Số lần cần quan sát để phân biệt một lần chạy tình cờ với hành vi lặp lại.
4. Chỉ số và bằng chứng cần thu thập trước, trong và sau sự kiện.
5. Mức rủi ro nếu chu kỳ không được bao phủ trong kiểm thử.

Không phải mọi chu kỳ đều là bộ đếm thời gian cố định. Garbage collection có thể phụ thuộc áp lực bộ nhớ; autoscaling phụ thuộc ngưỡng và thời gian ổn định; retry có thể chỉ xuất hiện khi có lỗi. Với các hành vi dạng ngưỡng hoặc xác suất, cần thiết kế điều kiện tạo ra chúng và xác minh sự kiện thực sự đã xảy ra, thay vì chỉ chờ đủ số giờ.

## 3. Tính thời lượng từ chu kỳ và số lần quan sát

Gọi:

- T_warmup là thời gian khởi động, nạp dữ liệu và đưa hệ thống đến trạng thái tải mục tiêu.
- F_i là thời gian chờ tối đa từ sau warmup đến lần xuất hiện kế tiếp của chu kỳ thứ i.
- P_i là khoảng thời gian giữa hai lần xuất hiện dự kiến của chu kỳ thứ i.
- N_i là số lần hoàn tất chu kỳ thứ i cần quan sát.
- D_i là thời gian tối đa dự kiến để một lần chạy chu kỳ hoàn tất và các ảnh hưởng của nó ổn định.
- T_cooldown là khoảng giảm tải và quan sát khả năng phục hồi sau khi kết thúc tải.

Với các chu kỳ định kỳ, một ước lượng ban đầu cho thời lượng là:

T_total >= T_warmup + max_i(F_i + (N_i - 1) * P_i + D_i) + T_cooldown

Công thức giúp bảo đảm chu kỳ chậm nhất có đủ số lần xuất hiện và hoàn tất khi các chu kỳ được quan sát trong cùng một hồ sơ tải. Nếu phải thay hồ sơ tải hoặc cấu hình riêng cho từng chu kỳ, cần cộng thời lượng của các chặng riêng thay vì chỉ lấy giá trị lớn nhất. Đây là ước lượng lập kế hoạch; lịch chạy thực tế có thể có jitter, độ trễ khởi động, lịch bảo trì hoặc các điều kiện phụ thuộc. Vì vậy, phải xác minh bằng timestamp và sự kiện hoàn tất trong kết quả kiểm thử. Nếu nhiều chu kỳ cần được quan sát đồng thời, chọn hồ sơ tải và lịch chạy sao cho chúng cùng xuất hiện trong khoảng kiểm thử.

Ví dụ: một cache có TTL 45 phút và nhóm kiểm thử muốn quan sát ba lần hết hạn, làm mới và đọc lại thành công. Nếu lần đầu chỉ xảy ra sau khi cache được nạp trong giai đoạn warmup, thời gian chạy sau warmup cần bao phủ ít nhất hai khoảng TTL tiếp theo cùng thời gian hoàn tất thao tác làm mới và kiểm tra. Nếu TTL có jitter hoặc chỉ một phần key hết hạn mỗi lần, cần quan sát số key thực sự hết hạn và số lần làm mới thành công; chỉ đợi 90 phút chưa đủ để chứng minh toàn bộ hành vi đã được kiểm tra.

Ví dụ khác: token của một kết nối hoặc phiên có thời hạn 8 giờ. Nếu mục tiêu là kiểm tra gia hạn và tiếp tục request sau khi token hết hạn, bài kiểm thử phải đi qua thời điểm hết hạn, thực hiện gia hạn, rồi gửi request sử dụng token mới. Muốn xác minh hành vi lặp lại, cần quan sát thêm chu kỳ tiếp theo. Một bài kiểm thử kết thúc ở giờ thứ 7 chưa kiểm tra được đường đi này dù tải đã ổn định.

Với chu kỳ có độ dài thay đổi, dùng khoảng thời gian dài hợp lý theo lịch thực tế hoặc phân bố quan sát được, rồi thêm biên cho jitter và thời gian hoàn tất. Nếu một tác vụ chạy theo lịch hằng ngày, phải tính đến múi giờ, thời điểm đổi ngày, lịch nghỉ và điều kiện bỏ qua tác vụ. Thời lượng kiểm thử cần đi qua đúng mốc lịch mà hệ thống sẽ gặp khi vận hành.

## 4. Chọn số lần lặp theo rủi ro và bằng chứng

Không có một số lần lặp phù hợp cho mọi chu kỳ. Một lần có thể xác nhận đường đi cơ bản của tác vụ, nhưng thường chưa đủ để phát hiện lỗi tích lũy hoặc sai lệch chỉ xuất hiện sau nhiều lần. Số lần cần thiết phụ thuộc vào:

- Mức độ nghiêm trọng nếu hành vi lỗi.
- Mức biến thiên tự nhiên giữa các lần chạy.
- Khả năng tích lũy tài nguyên hoặc dữ liệu qua từng chu kỳ.
- Khả năng có trạng thái khác nhau ở lần đầu và các lần tiếp theo.
- Chi phí chạy thử, thời gian quan sát và mức tin cậy cần đạt.

Có thể phân nhóm quyết định:

| Mục tiêu | Cách chọn số lần |
| --- | --- |
| Xác minh một nhánh chức năng hiếm | Bảo đảm ít nhất một lần kích hoạt có kiểm soát và kiểm tra đủ các bước kết thúc |
| Kiểm tra hành vi định kỳ | Chọn đủ lần lặp để quan sát tính nhất quán, bao gồm cả lần đầu và các lần tiếp theo |
| Phát hiện rò rỉ hoặc tích lũy | Chọn đủ chu kỳ để xu hướng vượt nhiễu đo có thể nhận ra; theo dõi độ dốc theo thời gian |
| Kiểm tra phục hồi sau chu kỳ | Quan sát trạng thái trước, trong và sau mỗi lần, không chỉ ghi nhận tác vụ đã bắt đầu |
| Kiểm tra sự kiện ngẫu nhiên | Ước lượng thời gian để có cơ hội quan sát sự kiện, rồi xác minh bằng số sự kiện thực tế |

Nếu một sự kiện ngẫu nhiên có tốc độ xuất hiện trung bình r lần mỗi giờ và có thể mô hình hóa gần đúng như quá trình Poisson ổn định, xác suất thấy ít nhất một sự kiện trong T giờ là 1 - e^(-rT). Muốn có xác suất 95% thấy ít nhất một sự kiện, ước lượng cần thiết là T >= -ln(0.05)/r, xấp xỉ 3/r. Đây chỉ là cách lập kế hoạch khi giả định tốc độ ổn định và độc lập hợp lý; nó không chứng minh đã hiểu đầy đủ hành vi hoặc tần suất lỗi trong sản xuất. Nếu sự kiện phụ thuộc tải, thời điểm hoặc trạng thái hệ thống, phải tái tạo điều kiện kích hoạt thay vì dựa vào ước lượng này.

Với lỗi hiếm có ảnh hưởng lớn, không nên chỉ kéo dài thời gian chờ để hy vọng sự cố tự xuất hiện. Có thể dùng fault injection có kiểm soát để kích hoạt đường đi liên quan, sau đó chạy dài hạn để kiểm tra tác động tích lũy và khả năng phục hồi.

## 5. Bao phủ cả giai đoạn khởi động, ổn định và phục hồi

Một phiên chạy nên được chia thành các giai đoạn rõ ràng để tránh trộn lẫn hiệu ứng khởi động với hành vi dài hạn:

1. **Baseline:** ghi lại cấu hình, phiên bản, trạng thái dữ liệu, mức tài nguyên và SLI trước khi tạo tải.
2. **Warmup:** khởi động ứng dụng, nạp cache, mở pool kết nối và đưa hệ thống đến hồ sơ tải mục tiêu. Không dùng giai đoạn này để kết luận về trạng thái ổn định nếu tiêu chí chưa cho phép.
3. **Steady state:** duy trì tải đại diện và đo SLI, tài nguyên, hàng đợi, lỗi phụ thuộc cùng các chu kỳ định kỳ.
4. **Cycle observation:** đánh dấu từng sự kiện như GC, checkpoint, token renewal, batch, autoscaling hoặc retry; ghi thời điểm bắt đầu, kết thúc và tác động.
5. **Cooldown/recovery:** giảm tải theo kế hoạch, quan sát hàng đợi được xử lý hết, kết nối và bộ nhớ trở về mức hợp lý, SLI phục hồi và không còn giao dịch ở trạng thái không xác định.

Một số thử nghiệm cần tải thay đổi theo lịch thay vì giữ một mức cố định. Ví dụ, hệ thống có thể nhận tải cao vào giờ làm việc, thấp vào ban đêm và chạy batch sau giờ cao điểm. Khi đó, hồ sơ tải dài hạn cần tái tạo chu kỳ cao/thấp và thời điểm batch; giữ tải đều suốt ngày có thể không kích hoạt đúng hành vi sản xuất.

## 6. Đo hành vi tài nguyên qua nhiều chu kỳ

Không chỉ ghi giá trị tài nguyên ở đầu và cuối. Hãy thu thập chuỗi thời gian đủ chi tiết để thấy đỉnh, đáy, độ dốc và trạng thái sau mỗi chu kỳ.

### Bộ nhớ và garbage collection

Theo dõi heap, bộ nhớ ngoài heap, RSS, allocation rate, số lần GC, thời gian pause và mức bộ nhớ sau GC. Mẫu hình cần tìm là mức bộ nhớ sau mỗi lần thu gom tăng dần, thời gian pause kéo dài hoặc tỷ lệ cấp phát vượt khả năng xử lý. Đỉnh bộ nhớ tăng trong lúc tải cao chưa đủ kết luận có rò rỉ; cần so sánh các điểm tương đương sau GC và sau khi tải trở về mức nền.

### Kết nối, luồng và file descriptor

Theo dõi số kết nối đang mở, kết nối chờ, số lần tạo mới, pool exhaustion, số luồng, file descriptor và lỗi đóng/mở. Kiểm tra xem các chu kỳ reconnect, idle timeout và pool recycle có tạo đợt lỗi hay làm số tài nguyên tăng không trở về mức ổn định.

### Cache và dữ liệu tạm

Theo dõi số key, hit/miss, eviction, tuổi dữ liệu, tỷ lệ làm mới thất bại và độ trễ truy cập sau khi hết hạn. Kiểm tra dữ liệu cũ có được loại bỏ, key được tạo lại đúng và tải dồn lên phụ thuộc khi nhiều key cùng hết TTL hay không.

### Hàng đợi và tác vụ nền

Theo dõi queue depth, tuổi message lâu nhất, throughput xử lý, số retry, dead-letter và thời gian hoàn tất batch. Một hàng đợi có thể không tăng trong giờ đầu nhưng tích lũy dần nếu tốc độ đến chỉ cao hơn tốc độ xử lý một lượng nhỏ. Cần theo dõi xu hướng và kiểm tra hàng đợi có giảm về mức nền sau khi tải đầu vào giảm hay không.

### Cơ sở dữ liệu và bản sao

Theo dõi dung lượng, log tăng trưởng, checkpoint, compaction/vacuum, lock wait, replication lag, lỗi commit và độ trễ truy vấn. Sau mỗi chu kỳ, xác minh các giao dịch đã xác nhận vẫn tồn tại, dữ liệu đọc lại phù hợp với mô hình nhất quán đã chọn và tác vụ bảo trì không tạo ra độ trễ vượt SLO.

Với mỗi chuỗi thời gian, nên lưu cả giá trị thô hoặc độ phân giải đủ dùng, mốc sự kiện và thống kê theo cửa sổ. Giá trị trung bình có thể che khuất đỉnh ngắn; dùng thêm p95/p99, maximum, số lần vượt ngưỡng và độ dài thời gian nằm ngoài ngưỡng.

## 7. Gắn thời lượng với SLI/SLO và lỗi phụ thuộc

Thời gian chạy phải đủ để SLI có thể được đánh giá trong những cửa sổ liên quan. Nếu SLO được đánh giá theo cửa sổ 30 ngày, một bài soak test ngắn không chứng minh SLO 30 ngày đạt; nó chỉ cung cấp bằng chứng trong điều kiện và thời lượng đã chạy. Không ngoại suy trực tiếp một vài giờ thành tỷ lệ sẵn sàng dài hạn nếu không có mô hình và giả định phù hợp.

Trong lúc chạy, đo ít nhất:

- Tỷ lệ thao tác hoặc request thành công theo định nghĩa SLI.
- Độ trễ p50, p95, p99 và số lần vượt ngưỡng.
- Timeout, lỗi kết nối, retry và lỗi từ từng phụ thuộc.
- Tài nguyên, hàng đợi, replication lag và các chỉ số tích lũy.
- Tính toàn vẹn dữ liệu sau batch, retry, reconnect và các chu kỳ bảo trì.

Nếu kiểm thử một phụ thuộc, ghi lại cả tín hiệu ở dịch vụ chính và phụ thuộc. Ví dụ, khi database chạy checkpoint, theo dõi query latency, connection pool, lock wait, timeout và tỷ lệ giao dịch hoàn tất. Khi kiểm thử queue, theo dõi thời gian chờ, retry và tuổi message. Retry phải có giới hạn và backoff; nếu không, một lỗi nhỏ ở phụ thuộc có thể tạo tải khuếch đại.

Có thể chèn một lỗi nhỏ đã định trước trong giai đoạn steady state để xác minh cơ chế timeout, circuit breaker hoặc failover vẫn hoạt động sau nhiều giờ chạy. Phải ghi rõ thời điểm tạo lỗi và thời điểm hệ thống trở lại ngưỡng. Không trộn nhiều lỗi chưa hiểu rõ vào cùng một lần chạy vì sẽ khó xác định nguyên nhân.

## 8. Ví dụ lập thời lượng từ một hệ thống cụ thể

Giả sử một dịch vụ xử lý đơn hàng có các chu kỳ đã xác nhận từ cấu hình và quan sát:

| Hành vi | Chu kỳ hoặc điều kiện | Mục tiêu quan sát | Kế hoạch thời lượng |
| --- | --- | --- | --- |
| Cache refresh | TTL 30 phút | Quan sát ba lần hết hạn và làm mới, kiểm tra key được tái tạo | Bao phủ ít nhất ba lần hoàn tất refresh sau khi cache được nạp |
| Database checkpoint | Khoảng 60 phút | Quan sát hai checkpoint và độ trễ truy vấn quanh mỗi lần | Bao phủ ít nhất hai chu kỳ checkpoint cùng thời gian ổn định sau mỗi chu kỳ |
| Token renewal | Token hết hạn sau 6 giờ | Xác minh gia hạn và request tiếp theo sử dụng token mới | Chạy qua mốc hết hạn và hoàn tất gia hạn; nếu cần kiểm tra lặp, bao phủ chu kỳ thứ hai |
| Batch đối soát | Chạy lúc 02:00 mỗi ngày | Kiểm tra batch, đối soát dữ liệu và ảnh hưởng đến tải phục vụ | Lịch chạy phải đi qua mốc 02:00 theo múi giờ cấu hình và chờ batch hoàn tất |
| Hàng đợi retry | Visibility timeout 5 phút | Kiểm tra message lỗi được giao lại và không xử lý trùng | Tạo lỗi có kiểm soát, chờ ít nhất một vòng timeout/retry và xác minh trạng thái cuối |

Nếu warmup mất 20 phút, chu kỳ cần thời gian dài nhất là token renewal 6 giờ và bài kiểm thử cần một lần gia hạn, thì thời lượng không thể kết thúc trước khi token hết hạn và request sau gia hạn hoàn tất. Nếu yêu cầu quan sát hai chu kỳ token, thời lượng phải bao phủ khoảng hai chu kỳ 6 giờ, cộng warmup, thời gian xử lý và cooldown. Batch hằng ngày có thể buộc bài kiểm thử kéo dài qua mốc lịch tiếp theo nếu cần kiểm tra hai lần chạy.

Ví dụ này không tạo ra một thời lượng cố định cho mọi dịch vụ. Nếu token thực tế được cấp lại theo hoạt động, batch có thể bỏ qua khi không có dữ liệu, hoặc checkpoint phụ thuộc dung lượng, phải điều chỉnh kế hoạch theo điều kiện kích hoạt và xác minh sự kiện đã xảy ra.

## 9. Xác định tiêu chí dừng, kéo dài hoặc chạy lại

Trước khi bắt đầu, định nghĩa điều kiện kết thúc để nhóm không tùy tiện dừng khi vừa thấy một lần chạy thành công. Một bài kiểm thử có thể kết thúc khi:

- Tất cả chu kỳ bắt buộc đã xảy ra đủ số lần và hoàn tất.
- Các SLI nằm trong ngưỡng yêu cầu trong toàn bộ cửa sổ đánh giá đã định.
- Không có xu hướng tài nguyên, backlog hoặc replication lag tăng không kiểm soát.
- Các giao dịch, message và dữ liệu sau các chu kỳ đã được đối soát.
- Giai đoạn cooldown cho thấy hệ thống trở lại trạng thái phục vụ chấp nhận được.
- Bằng chứng đủ để lặp lại hoặc giải thích sai lệch.

Kéo dài bài kiểm thử khi chu kỳ quan trọng chưa xảy ra, dữ liệu telemetry đến muộn, tải chưa đạt trạng thái mục tiêu hoặc xu hướng tài nguyên chưa đủ rõ. Chạy lại khi cấu hình hoặc môi trường thay đổi đáng kể, lần chạy bị gián đoạn, instrumentation mất dữ liệu hoặc kết quả không thể tái hiện. Ghi rõ lý do kéo dài hoặc chạy lại để người đọc hiểu thời lượng thực tế.

Đặt điều kiện dừng an toàn trước khi chạy: ngưỡng lỗi, cạn dung lượng, ảnh hưởng đến môi trường dùng chung, mất khả năng kiểm soát tải hoặc sai lệch dữ liệu nghiêm trọng. Nếu chạm ngưỡng, dừng tạo tải theo quy trình, bảo toàn log và dữ liệu điều tra, sau đó ghi nhận bài kiểm thử chưa đạt hoặc chưa đủ bằng chứng; không tự coi việc dừng sớm là hoàn tất.

## 10. Ghi nhận bằng chứng để người khác đánh giá được thời lượng

Mỗi lần chạy cần lưu:

- Phiên bản ứng dụng, cấu hình runtime, cấu hình timeout, lịch tác vụ và thông số của phụ thuộc.
- Hồ sơ tải, dữ liệu thử, tốc độ yêu cầu và các thay đổi tải theo thời gian.
- Thời điểm bắt đầu/kết thúc warmup, steady state, từng chu kỳ, fault injection và cooldown.
- Metric tài nguyên và SLI/SLO có timestamp; log và trace liên kết với ID thao tác hoặc giao dịch.
- Số lần chu kỳ dự kiến và số lần thực sự hoàn tất, bao gồm lần thất bại hoặc bị bỏ qua.
- Kết quả đối soát dữ liệu, trạng thái hàng đợi và các giao dịch chưa xác định.
- Sai lệch giữa kế hoạch và thực tế, lý do thay đổi thời lượng và điều kiện dừng.

Nên có bảng tổng hợp chu kỳ để kiểm tra độ bao phủ:

| Chu kỳ | Số lần dự kiến | Số lần hoàn tất | Có bằng chứng sau chu kỳ? | Kết luận |
| --- | ---: | ---: | --- | --- |
| Cache refresh | 3 | Ghi số đo thực tế | Có/Không | Đạt/Chưa đủ |
| Checkpoint | 2 | Ghi số đo thực tế | Có/Không | Đạt/Chưa đủ |
| Token renewal | 1 hoặc 2 | Ghi số đo thực tế | Có/Không | Đạt/Chưa đủ |
| Batch định kỳ | Theo lịch đã chọn | Ghi số đo thực tế | Có/Không | Đạt/Chưa đủ |

Không đánh dấu chu kỳ đã bao phủ chỉ vì thời gian chạy đã vượt qua mốc dự kiến. Phải có sự kiện hoặc chỉ số xác nhận chu kỳ thực sự bắt đầu và hoàn tất.

## 11. Checklist chọn thời lượng trước khi chạy

- [ ] Mục tiêu kiểm thử và SLI/SLO liên quan đã được xác định.
- [ ] Đã lập danh sách chu kỳ tài nguyên, tác vụ định kỳ và điều kiện kích hoạt từ cấu hình thực tế.
- [ ] Mỗi chu kỳ có số lần cần quan sát, thời gian hoàn tất và khoảng theo dõi sau sự kiện.
- [ ] Thời lượng bao gồm warmup, các chu kỳ chậm nhất và cooldown.
- [ ] Hồ sơ tải phản ánh chu kỳ cao/thấp và thời điểm batch nếu có.
- [ ] Đã xác định metric, log, trace và ID cần dùng để xác nhận từng sự kiện.
- [ ] Có tiêu chí dừng an toàn và điều kiện kéo dài hoặc chạy lại.
- [ ] Kết quả cuối sẽ đối soát tài nguyên, phụ thuộc, hàng đợi và tính nhất quán dữ liệu.

Thời lượng kiểm thử chạy dài hạn có cơ sở khi nó được suy ra từ chu kỳ và hành vi cần chứng minh. Bằng cách lập danh sách chu kỳ, chọn số lần lặp theo rủi ro, bao phủ giai đoạn khởi động đến phục hồi và xác nhận từng sự kiện bằng dữ liệu, nhóm kiểm thử có thể giải thích vì sao bài chạy kéo dài từng ấy thời gian và giới hạn của kết luận thu được.
