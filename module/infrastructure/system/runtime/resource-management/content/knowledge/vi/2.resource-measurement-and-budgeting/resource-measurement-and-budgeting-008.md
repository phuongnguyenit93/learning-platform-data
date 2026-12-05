# Dự phòng tài nguyên và biên an toàn cho tải cực đại

Một ứng dụng có thể chạy ổn định trong ngày thường nhưng vẫn gặp sự cố khi lưu lượng tăng đột biến, một instance bị mất, một đợt triển khai làm giảm số replica khả dụng hoặc một dịch vụ phụ thuộc phản hồi chậm hơn bình thường. Khi đó, CPU, heap, bộ nhớ off-heap, thread, socket, file descriptor, connection pool và buffer cùng chịu áp lực. Nếu chỉ cấp tài nguyên vừa đủ cho tải trung bình, hệ thống sẽ nhanh chóng chạm giới hạn khi điều kiện thay đổi.

Dự phòng tài nguyên là phần năng lực được giữ lại để hấp thụ biến động và duy trì chất lượng dịch vụ trong các tình huống đã dự kiến. Biên an toàn là khoảng cách giữa nhu cầu thiết kế và giới hạn mà hệ thống có thể phục vụ một cách ổn định. Hai khái niệm này cần được xác định bằng số liệu tải, năng lực đo được, mục tiêu độ trễ và các kịch bản lỗi. Một tỷ lệ dự phòng cố định áp dụng cho mọi loại tài nguyên thường không phản ánh đúng rủi ro.

## 1. Vì sao cần dự phòng tài nguyên?

Tải thực tế luôn biến động. Lưu lượng có thể tăng theo giờ làm việc, chiến dịch, ngày thanh toán, mùa cao điểm hoặc một sự kiện bên ngoài. Một request có thể tốn nhiều CPU hay bộ nhớ hơn khi dữ liệu lớn, cache miss nhiều hoặc dịch vụ phụ thuộc chậm. Ngoài ra, năng lực phục vụ còn giảm khi instance lỗi, node bảo trì, replica đang khởi động hoặc hệ thống đang triển khai phiên bản mới.

Nếu ứng dụng vận hành sát giới hạn, một biến động nhỏ cũng có thể tạo thành chuỗi phản ứng:

1. CPU hoặc pool đạt mức bão hòa, request bắt đầu chờ.
2. Thời gian xử lý kéo dài khiến mỗi request giữ thread, connection và buffer lâu hơn.
3. Số request đồng thời và hàng đợi tăng, làm heap giữ thêm dữ liệu.
4. GC, chuyển ngữ cảnh, timeout và retry làm tăng thêm công việc.
5. Tải phụ phát sinh từ retry hoặc kết nối lại tiếp tục làm giảm năng lực còn lại.
6. Hệ thống vượt SLO, từ chối request hoặc mất khả năng phục vụ.

Dự phòng giúp cắt chuỗi phản ứng này bằng cách giữ một phần năng lực chưa sử dụng, giới hạn công việc được nhận và duy trì khả năng phục vụ khi một phần hạ tầng không sẵn sàng.

### 1.1. Các loại tải cần tính đến

Không nên dùng một con số “tải cực đại” duy nhất cho mọi quyết định. Cần phân biệt ít nhất các trường hợp sau:

| Loại tải | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tải nền | Mức tải thường gặp trong vận hành | Lưu lượng trung bình trong ngày |
| Tải cao theo chu kỳ | Mức cao lặp lại có thể dự báo | Giờ cao điểm, cuối tháng, đợt đồng bộ định kỳ |
| Tải đỉnh ngắn hạn | Spike diễn ra nhanh và có thể giảm nhanh | Chiến dịch mở bán, thông báo gửi đồng loạt |
| Tải thiết kế | Mức tải dùng để lập ngân sách và kiểm chứng SLO | Đỉnh dự báo cộng tăng trưởng và phần bất định |
| Tải khi suy giảm năng lực | Nhu cầu cần phục vụ khi mất một phần tài nguyên | Một replica hoặc một node không hoạt động |
| Tải phục hồi | Công việc phát sinh sau khi sự cố kết thúc | Retry, đồng bộ bù, xử lý backlog |

Tải đỉnh ngắn hạn và tải cao kéo dài cần cách xử lý khác nhau. Hàng đợi có giới hạn có thể hấp thụ một spike ngắn nếu thời gian chờ vẫn nằm trong SLO. Một đợt tải cao kéo dài cần đủ năng lực xử lý thực tế; tăng hàng đợi chỉ làm request chờ lâu hơn và giữ thêm bộ nhớ.

### 1.2. Dự phòng không chỉ là CPU nhàn rỗi

Một hệ thống có CPU còn trống vẫn có thể cạn connection, file descriptor, thread, direct memory hoặc băng thông. Ngược lại, một pool kết nối còn nhiều slot không giúp ích nếu CPU đã bị throttling hoặc DB đã bão hòa.

Do đó, cần đánh giá dự phòng theo từng tài nguyên và theo cả đường đi của request. Với mỗi tài nguyên, phải biết giới hạn, nhu cầu ở tải thiết kế, tốc độ tăng nhu cầu, thời gian có thể cấp thêm và tác động khi tài nguyên chạm ngưỡng.

## 2. Xác định tải thiết kế từ dữ liệu vận hành

Tải thiết kế nên xuất phát từ dữ liệu thực tế, sau đó điều chỉnh theo tăng trưởng và các tình huống chưa quan sát đủ. Dữ liệu đầu vào có thể gồm request mỗi giây, số request đồng thời, kích thước payload, số truy vấn trên request, tỷ lệ cache hit, thời gian giữ connection, thời lượng tác vụ nền và lịch chạy batch.

### 2.1. Chọn khoảng đo phù hợp

Một giá trị trung bình theo ngày không thể mô tả đỉnh trong vài phút. Ngược lại, lấy một mẫu cực đại đơn lẻ có thể khiến ngân sách bị chi phối bởi nhiễu hoặc một sự kiện không đại diện. Nên lưu nhiều độ phân giải:

- Khoảng ngắn để quan sát spike, ví dụ theo giây hoặc vài chục giây.
- Khoảng trung bình để đánh giá mức tải kéo dài, ví dụ theo phút.
- Khoảng dài để nhận diện ngày cao điểm, mùa vụ và xu hướng tăng trưởng.

Theo dõi các percentile như p95 và p99 của tốc độ đến, concurrency, thời gian xử lý và mức sử dụng tài nguyên. Percentile mô tả phân bố trong một cửa sổ; cần đọc cùng thời lượng cửa sổ, số mẫu và ngưỡng SLO. Với một sự kiện hiếm nhưng có hậu quả lớn, cần bổ sung kịch bản chủ động thay vì trông chờ percentile lịch sử.

### 2.2. Tính cả công việc phát sinh ngoài request chính

Một request bên ngoài có thể tạo ra nhiều thao tác nội bộ. Ví dụ, một request có thể gọi nhiều dịch vụ, chạy nhiều truy vấn, ghi log, phát event hoặc kích hoạt tác vụ nền. Retry cũng làm tăng số lần gọi khi downstream chậm hoặc lỗi.

Khi lập ngân sách, cần tính tổng nhu cầu trên từng tài nguyên:

- Số request đến và số thao tác nội bộ trên mỗi request.
- Tỷ lệ retry, timeout và kết nối lại trong điều kiện bình thường lẫn suy giảm.
- Công việc nền chạy đồng thời với lưu lượng người dùng.
- Tác vụ batch, báo cáo, backup, compaction hoặc đồng bộ dữ liệu.
- Traffic nội bộ từ health check, metrics, tracing và các thành phần vận hành.

Không nên giả định mọi thành phần đạt đỉnh cùng lúc nếu dữ liệu cho thấy chúng độc lập. Tuy nhiên, nếu cùng bị kích hoạt bởi một sự kiện, phải dùng kịch bản tương quan. Ví dụ, lưu lượng người dùng tăng có thể đồng thời làm cache miss, số truy vấn DB và lượng log tăng.

### 2.3. Tách nhu cầu dự báo, tăng trưởng và bất định

Một mô hình đơn giản để tạo tải thiết kế là:

\[
D_{design} = D_{peak} \times F_{growth} \times F_{uncertainty}
\]

Trong đó:

- `D_peak` là mức đỉnh đại diện được dự báo từ dữ liệu vận hành hoặc kế hoạch kinh doanh.
- `F_growth` phản ánh tăng trưởng dự kiến trong khoảng thời gian lập ngân sách.
- `F_uncertainty` phản ánh độ thiếu chắc chắn của dự báo, thay đổi hành vi hoặc dữ liệu chưa đầy đủ.

Các hệ số này phải có căn cứ từ xu hướng, kế hoạch và độ sai lệch dự báo trước đây. Nếu tăng trưởng đã được đưa vào `D_peak`, không cộng lại lần nữa. Nếu có các kịch bản cụ thể, có thể lập riêng kịch bản cơ sở, tăng trưởng cao và sự kiện đặc biệt thay vì nhân nhiều hệ số không rõ nguồn gốc.

`D_design` có thể là request/second, số request đồng thời, MB/s, số connection hoặc một đại lượng khác. Không được trộn các đơn vị. Cần chuyển đổi qua mô hình tiêu thụ tài nguyên của ứng dụng, ví dụ CPU milliseconds/request, bytes/request hoặc connection-seconds/request.

## 3. Xác định năng lực an toàn của hệ thống

Năng lực tối đa trên lý thuyết thường cao hơn mức có thể vận hành ổn định. CPU 100%, heap sát giới hạn, connection pool luôn đầy hoặc hàng đợi liên tục tăng là dấu hiệu hệ thống đã hết khoảng linh hoạt. Năng lực dùng để lập kế hoạch nên được đo tại điểm mà các SLO vẫn được đáp ứng và hệ thống còn có thể chịu biến động ngắn hạn.

### 3.1. Năng lực phải gắn với SLO

Một benchmark chỉ có ý nghĩa khi kèm điều kiện chất lượng dịch vụ. Ghi nhận throughput cùng p95/p99 latency, error rate, rejection rate, CPU, heap, GC, pool wait và các chỉ số downstream.

Ví dụ, một replica có thể xử lý 160 request/second trước khi CPU đạt 95%, nhưng p99 latency đã vượt SLO ở mức 125 request/second. Khi lập ngân sách, năng lực an toàn phải dựa trên vùng tải vẫn đáp ứng SLO, chẳng hạn 110 request/second trong phép đo đại diện, chứ không dùng mức 160 request/second làm công suất có thể cam kết.

Điểm bắt đầu của bão hòa thường thể hiện qua một hoặc nhiều dấu hiệu: latency tăng nhanh theo tải, queue depth tăng liên tục, CPU throttling, GC dày hơn, thời gian mượn connection kéo dài hoặc error rate tăng. Nên chọn giới hạn vận hành trước vùng suy giảm rõ rệt.

### 3.2. Tính biên an toàn

Với một tài nguyên có dung lượng khả dụng `C` và nhu cầu ở tải thiết kế `D`, phần headroom tuyệt đối là:

\[
H = C - D
\]

Tỷ lệ headroom so với dung lượng là:

\[
H_{capacity} = \frac{C-D}{C}
\]

Tỷ lệ năng lực dự phòng so với nhu cầu là:

\[
H_{demand} = \frac{C-D}{D}
\]

Hai tỷ lệ dùng mẫu số khác nhau nên không thể thay thế cho nhau. Khi báo cáo, phải ghi rõ đang dùng cách tính nào. Nếu `C` nhỏ hơn `D`, hệ thống thiếu năng lực ngay ở tải thiết kế và cần tăng capacity hoặc giảm demand.

Với một tài nguyên có mục tiêu sử dụng tối đa `U_target`, có thể ước lượng dung lượng cần có:

\[
C_{required} = \frac{D_{design}}{U_{target}}
\]

`U_target` không phải một hằng số áp dụng cho mọi hệ thống. Nó được chọn dựa trên độ biến động, thời gian cấp thêm tài nguyên, độ nhạy của SLO và hành vi bão hòa của tài nguyên đó. Một dịch vụ có thể dùng CPU tương đối cao ổn định nhưng cần nhiều headroom bộ nhớ để hấp thụ payload lớn; một pool DB lại cần giới hạn theo năng lực của DB.

### 3.3. Không cộng gộp headroom của các tài nguyên khác nhau

CPU còn 30% không bù được việc hết file descriptor. Bộ nhớ còn trống không bù được DB đã đạt giới hạn connection. Vì vậy, cần một ngân sách riêng cho từng tài nguyên và một đánh giá tổng thể theo đường đi request.

Nếu một request cần CPU, heap, một socket và một connection DB, năng lực của đường đi có thể bị giới hạn bởi tài nguyên đầu tiên bão hòa. Đây là lý do phải kiểm tra cả các dịch vụ phụ thuộc, không chỉ container của ứng dụng.

## 4. Dự phòng CPU

CPU cần đủ năng lực để xử lý tải thiết kế mà vẫn giữ latency trong SLO. Khi CPU tiến gần bão hòa, công việc phải chờ được lập lịch. Queue của executor, run queue của hệ điều hành và thời gian CPU throttling có thể khiến độ trễ tăng mạnh dù throughput không tăng tương ứng.

Để lập ngân sách CPU:

1. Đo CPU time trên mỗi request hoặc mỗi đơn vị công việc ở tải đại diện.
2. Đo throughput an toàn trên cấu hình instance thực tế.
3. Chạy thử với payload, tỷ lệ cache hit và hành vi downstream tương tự production.
4. Theo dõi CPU utilization, run queue, throttling và p95/p99 latency.
5. Tính đến tác vụ nền, GC, JIT, logging, metrics và công việc vận hành.

Container CPU limit có thể khiến tiến trình bị throttling khi vượt quota trong chu kỳ phân bổ CPU. Vì vậy, chỉ nhìn phần trăm CPU của máy chủ có thể bỏ sót việc container đã chạm giới hạn riêng. Cần quan sát cả CPU usage và throttled time/periods của container.

Nếu tải đỉnh có thể đến nhanh hơn thời gian scale-out, phải giữ đủ CPU capacity sẵn sàng trước khi spike xảy ra. Với sự kiện có lịch, pre-scale thường đáng tin cậy hơn việc chờ autoscaler phát hiện tải sau khi latency đã tăng.

## 5. Dự phòng heap, off-heap và bộ nhớ container

Bộ nhớ cần được lập ngân sách theo toàn bộ tiến trình. Java heap chỉ là một phần của footprint. Native memory, direct buffer, metaspace, code cache, thread stack, thư viện JNI, cấu trúc GC và bộ đệm của hệ điều hành đều có thể tiêu thụ memory limit của container.

### 5.1. Heap headroom

Để ước lượng heap cần thiết, cần quan sát:

- Live set sau các chu kỳ GC phù hợp, không chỉ heap đã cấp phát tại một thời điểm.
- Allocation rate và kích thước object được tạo trong một spike.
- Số request đồng thời và dữ liệu mỗi request giữ trong heap.
- Kích thước cache, queue, batch và các collection sống lâu.
- Thời gian GC, mức promotion và xu hướng occupancy sau GC.

Nếu heap thường xuyên sát ngưỡng sau GC, ứng dụng có ít khoảng trống để hấp thụ payload lớn hoặc tăng concurrency. Tăng heap có thể giúp giảm áp lực trong ngắn hạn nhưng cũng có thể làm tăng thời gian và chi phí GC. Cần xác định object nào đang sống, tốc độ cấp phát và mục tiêu pause trước khi điều chỉnh.

### 5.2. Off-heap và native memory

Direct buffer, native library và một số framework I/O có thể dùng bộ nhớ ngoài heap. Bộ nhớ này không xuất hiện đầy đủ trong biểu đồ heap occupancy. Một ứng dụng có heap ổn định vẫn có thể bị container OOM nếu direct memory hoặc native allocation tăng.

Hãy theo dõi direct buffer pool, Native Memory Tracking khi được bật, RSS và memory usage của container. Xác định giới hạn direct memory và vòng đời buffer; không giả định rằng GC sẽ thu hồi native memory ngay khi wrapper object mất tham chiếu.

### 5.3. Lập ngân sách container

Một mô hình ngân sách đơn giản là:

\[
M_{limit} \geq M_{heap} + M_{native} + M_{stacks} + M_{runtime} + M_{reserve}
\]

Trong đó:

- `M_heap`: phần heap dự kiến cần dùng ở tải thiết kế.
- `M_native`: direct memory, JNI, thư viện native và các vùng nhớ ngoài heap khác.
- `M_stacks`: bộ nhớ stack của các thread có thể tồn tại đồng thời.
- `M_runtime`: metaspace, code cache, cấu trúc JVM và các phần tiêu thụ khác của tiến trình.
- `M_reserve`: khoảng trống để hấp thụ biến động, hoạt động GC và sai số đo.

Đây là cách chia ngân sách để lập kế hoạch; số đo thực tế của RSS và container memory vẫn là căn cứ kiểm chứng. Các thành phần có thể được cấp phát hoặc resident theo cách khác nhau, vì vậy không nên cộng máy móc số liệu từ những công cụ đo có phạm vi chồng lấp.

Không đặt `-Xmx` bằng toàn bộ memory limit của container. JVM và các thành phần native vẫn cần không gian ngoài heap. Phần chênh lệch phải được xác định từ số liệu của ứng dụng dưới tải cao, không chọn theo một tỷ lệ tùy ý.

## 6. Dự phòng thread và năng lực xử lý đồng thời

Thread pool là một giới hạn concurrency quan trọng. Số worker quá thấp làm công việc chờ dù CPU còn rảnh; số worker quá cao làm tăng stack memory, chuyển ngữ cảnh, tranh chấp lock và số kết nối đang mở.

Khi xác định số worker, cần phân biệt công việc CPU-bound và I/O-bound. Công việc CPU-bound thường không tăng throughput khi số worker vượt quá năng lực CPU hữu dụng. Công việc I/O-bound có thể cần nhiều worker hơn để che thời gian chờ, nhưng vẫn bị giới hạn bởi connection pool, dịch vụ downstream và memory.

Ngân sách thread cần tính:

- Worker của từng executor và scheduler.
- Thread của HTTP server, client, database driver và framework.
- Thread GC, JIT, runtime và các thư viện native.
- Thread tạo bởi tác vụ nền hoặc thư viện bên thứ ba.
- Stack memory và giới hạn thread của container/host.

Không nên chỉ kiểm tra số worker cấu hình trong một executor rồi kết luận tổng thread của tiến trình. Hãy đo thread count thực tế, trạng thái thread, stack size, queue depth và thời gian chờ. Hàng đợi cần giới hạn để số công việc đang giữ bộ nhớ không tăng vô hạn.

## 7. Dự phòng file descriptor, socket và kết nối

Mỗi file hoặc socket đang mở thường chiếm một file descriptor trong tiến trình. Một dịch vụ có thể đồng thời giữ socket inbound, socket outbound, kết nối database, file log, file tạm, pipe và các descriptor do thư viện mở.

Ngân sách file descriptor nên được lập theo số lượng tối đa dự kiến:

\[
FD_{required} = FD_{inbound} + FD_{outbound} + FD_{database} + FD_{files} + FD_{runtime} + FD_{reserve}
\]

So sánh với giới hạn thực tế của tiến trình và hệ điều hành. Cần tính cả lúc triển khai rolling update hoặc lúc autoscaling tạo thêm replica, vì số kết nối có thể tăng tạm thời trước khi replica cũ dừng.

Với socket, số lượng không phải yếu tố duy nhất. Connection churn cao làm tăng TCP/TLS handshake, DNS lookup, trạng thái socket và nguy cơ cạn cổng ephemeral hoặc giới hạn NAT. Giữ kết nối lâu hơn có thể giảm churn nhưng làm tăng số socket nhàn rỗi. Cần cân bằng bằng connection reuse, idle timeout, maximum lifetime và giới hạn số kết nối.

### 7.1. Ngân sách connection pool theo toàn hệ thống

Giới hạn pool thường được cấu hình trên mỗi replica, trong khi DB hoặc dịch vụ phụ thuộc có giới hạn trên toàn hệ thống. Vì vậy, phải tính tổng kết nối từ tất cả replica và các client khác:

\[
K_{total} = N_{replica} \times K_{pool,max} + K_{other}
\]

Trong đó `K_other` bao gồm worker nền, công cụ vận hành, ứng dụng khác và kết nối dự phòng. Tổng này phải thấp hơn giới hạn của downstream sau khi dành phần dự trữ cần thiết cho quản trị và biến động.

Ví dụ, nếu có 8 replica và mỗi replica cho phép tối đa 20 kết nối, riêng dịch vụ này có thể mở 160 kết nối. Nếu DB có giới hạn 200 nhưng cần dành 30 kết nối cho các client khác và vận hành, cấu hình đó không còn đủ khoảng an toàn. Cần giảm pool tối đa, giới hạn số replica hoặc thay đổi kiến trúc truy cập DB dựa trên năng lực đo được.

Khi rolling deployment, số replica có thể tạm thời lớn hơn số replica ổn định. Hãy đưa `maxSurge`, autoscaling maximum và các replica trong quá trình drain vào phép tính. Không dùng số replica mong muốn ở trạng thái bình thường làm cận trên duy nhất.

## 8. Dự phòng buffer, queue và dữ liệu tạm

Buffer và queue giúp hấp thụ chênh lệch ngắn hạn giữa tốc độ đến và tốc độ xử lý. Chúng cũng giữ bộ nhớ. Nếu queue không giới hạn, một đợt spike có thể biến thành tăng heap kéo dài và latency vượt SLO.

Với pool buffer, có thể ước lượng bộ nhớ giữ tối đa bằng số buffer nhân kích thước buffer trong trường hợp kích thước cố định. Nếu kích thước thay đổi, cần tính tổng dung lượng theo từng nhóm. Cần theo dõi số buffer đang dùng, idle, chờ cấp phát, số lần cấp phát mới và tổng dung lượng được giữ.

Với queue, phải xác định:

- Dung lượng tối đa theo số phần tử và/hoặc tổng byte.
- Thời gian chờ tối đa phù hợp với deadline của công việc.
- Chính sách khi đầy: từ chối, làm chậm, ghi vào durable queue hoặc loại bỏ theo mức ưu tiên.
- Khả năng xử lý backlog sau khi spike kết thúc.
- Ảnh hưởng của payload lớn và object được giữ trong từng phần tử.

Định luật Little có thể giúp liên hệ số công việc trung bình, tốc độ đến và thời gian ở trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `λ` là tốc độ đến trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Nếu tốc độ đến tạm thời cao hơn tốc độ xử lý, backlog tăng. Queue chỉ hấp thụ được chênh lệch trong một khoảng thời gian hữu hạn; nó không làm tăng năng lực xử lý bền vững.

## 9. Dự phòng cho mất replica và bảo trì

Số replica cần chạy không chỉ phụ thuộc tổng tải. Hệ thống còn cần duy trì năng lực khi một hoặc nhiều replica, node hoặc vùng sẵn sàng không hoạt động.

Nếu mỗi replica có năng lực an toàn `C_instance`, tải thiết kế là `D_design` và cần chịu được mất `f` replica, điều kiện đơn giản là:

\[
(N-f) \times C_{instance} \geq D_{design}
\]

Suy ra số replica tối thiểu:

\[
N \geq \left\lceil \frac{D_{design}}{C_{instance}} \right\rceil + f
\]

Điều kiện này giả định các replica có năng lực tương đương và tải có thể phân phối đều. Trong thực tế, cần tính thêm giới hạn node, phân bố theo zone, skew của request, tài nguyên dùng chung và thời gian phát hiện/thay thế replica lỗi.

### 9.1. Ví dụ tính N+1

Giả sử dự báo đỉnh là 600 request/second. Kế hoạch tăng trưởng dùng hệ số 1,15 và bất định dự báo dùng hệ số 1,10:

\[
D_{design} = 600 \times 1.15 \times 1.10 = 759\ requests/second
\]

Benchmark cho thấy một replica xử lý an toàn 120 request/second trong khi vẫn đáp ứng SLO. Không tính dự phòng lỗi, cần:

\[
N_{normal} = \left\lceil \frac{759}{120} \right\rceil = 7
\]

Nếu cần duy trì tải thiết kế khi mất một replica, cần thêm một replica dự phòng:

\[
N_{N+1} = 7 + 1 = 8\ replicas
\]

Khi một replica mất, 7 replica còn lại có năng lực an toàn tổng cộng 840 request/second, cao hơn tải thiết kế 759 request/second. Khoảng dư này còn phải được kiểm tra với giới hạn DB, mạng, node và zone. N+1 ở tầng ứng dụng không bảo đảm chịu lỗi nếu tất cả replica vẫn phụ thuộc vào một DB đã bão hòa hoặc cùng nằm trên một node.

### 9.2. Rolling deployment và node drain

Trong rolling deployment, replica mới có thể được tạo trước khi replica cũ dừng. Điều này làm tăng tạm thời số pod, kết nối DB, thread và mức dùng CPU/memory của cluster. Ngược lại, nếu dừng replica cũ quá sớm, năng lực phục vụ có thể giảm dưới tải đang chạy.

Kế hoạch triển khai cần tính:

- Số replica tối thiểu luôn sẵn sàng trong suốt quá trình.
- Số replica tăng thêm tối đa khi rollout.
- Thời gian readiness, warm-up và nạp cache của replica mới.
- Thời gian drain request và đóng kết nối của replica cũ.
- Năng lực node và quota cluster trong lúc có cả replica mới lẫn cũ.

## 10. Dự phòng cho độ trễ autoscaling

Autoscaling không bổ sung năng lực tức thời. Từ lúc tải tăng đến lúc replica mới nhận traffic có thể có nhiều bước: thu thập metric, đánh giá ngưỡng, quyết định scale, cấp node, tải image, khởi động JVM, warm-up, readiness và cập nhật routing.

Tổng thời gian phản ứng có thể mô hình hóa như sau:

\[
T_{scale} = T_{observe} + T_{decision} + T_{provision} + T_{startup} + T_{ready}
\]

Trong khoảng này, tải vẫn do năng lực hiện có xử lý. Vì thế, hệ thống cần headroom đủ để chịu nhu cầu tăng trong thời gian scale-out. Nếu spike đến nhanh hơn thời gian cấp thêm replica, autoscaler có thể chỉ giúp phục hồi sau khi SLO đã bị ảnh hưởng.

Các biện pháp thường dùng:

- Giữ số replica tối thiểu đủ lớn cho tải nền cao và các lỗi dự kiến.
- Dùng lịch scale trước cho sự kiện có thể dự báo.
- Giữ một phần capacity warm nếu khởi động JVM hoặc nạp cache mất nhiều thời gian.
- Chọn metric phản ánh bão hòa thực tế, chẳng hạn request đang xử lý, queue wait hoặc CPU throttling, không chỉ CPU trung bình.
- Đặt scale-up nhanh và scale-down thận trọng để tránh dao động.
- Giới hạn tốc độ nhận request trong lúc năng lực mới chưa sẵn sàng.

Scale-down cũng cần thận trọng. Nếu giảm replica quá nhanh ngay sau một spike, tải còn lại có thể khiến hệ thống liên tục scale lên rồi xuống. Hãy dùng stabilization window, drain và thời gian quan sát phù hợp.

## 11. Ngân sách tài nguyên theo replica và toàn fleet

Ngân sách nên có hai cấp. Ngân sách theo replica xác định một instance được phép dùng bao nhiêu CPU, memory, thread, socket và buffer. Ngân sách toàn fleet xác định tổng số replica, tổng connection đến downstream, tổng lưu lượng mạng và phần năng lực cần dành cho lỗi hoặc rollout.

| Tài nguyên | Ngân sách theo replica | Ngân sách toàn hệ thống |
| --- | --- | --- |
| CPU | Request/limit, throughput an toàn, throttling | Tổng core cần cho tải thiết kế và replica dự phòng |
| Heap | Xmx, live set, allocation rate, GC headroom | Tổng memory và khả năng đặt replica lên node |
| Off-heap/native | Direct memory, metaspace, native RSS | Container memory và quota node/cluster |
| Thread | Worker, thread tổng, stack memory, queue | Tổng thread trên node và giới hạn hệ điều hành |
| File descriptor | Inbound/outbound socket, file và pipe | Giới hạn host, node và số replica đồng thời |
| Connection pool | Max active, idle, acquisition timeout | Tổng kết nối đến DB/dịch vụ phụ thuộc, kể cả rollout |
| Buffer/queue | Dung lượng và số phần tử tối đa | Tổng memory giữ bởi backlog và pool trên mọi replica |
| Network | Băng thông và connection churn | NIC, load balancer, NAT và giới hạn downstream |

Không nên chỉ nhân giới hạn container với số replica để suy ra năng lực cluster. Các replica có thể tranh chấp CPU, memory bandwidth, disk I/O, network hoặc quota node. Cần xác minh scheduler có thể phân bổ số replica đó trên các node và failure domain mong muốn.

## 12. Giới hạn tải và bảo vệ phần dự phòng

Dự phòng chỉ có ý nghĩa khi ứng dụng không cho phép một nguồn tải duy nhất tiêu thụ toàn bộ tài nguyên. Admission control và backpressure giúp bảo vệ phần năng lực còn lại.

Các cơ chế thường dùng gồm:

1. **Giới hạn concurrency:** giới hạn số request hoặc task được xử lý đồng thời.
2. **Giới hạn queue:** ngăn backlog giữ bộ nhớ vô hạn.
3. **Timeout và deadline:** dừng chờ khi công việc không còn giá trị hoặc đã vượt ngân sách thời gian.
4. **Rate limit:** giới hạn tốc độ từ một client, tenant hoặc loại công việc.
5. **Bulkhead:** tách pool hoặc giới hạn riêng cho các nhóm công việc để một nhóm không chiếm hết tài nguyên của nhóm khác.
6. **Load shedding:** từ chối sớm công việc ít ưu tiên khi hệ thống đã bão hòa.
7. **Graceful degradation:** giảm chức năng tùy chọn, chẳng hạn bỏ bước tính toán phụ hoặc phục vụ dữ liệu cache khi phù hợp.

Retry cần có giới hạn, backoff và jitter. Retry tức thời từ nhiều client có thể đồng loạt làm tăng tải đúng lúc downstream đang suy giảm. Deadline nên được truyền qua các tầng để một request hết hạn không tiếp tục chiếm thread, connection và buffer ở các dịch vụ phía sau.

Bulkhead cũng cần được lập ngân sách tổng. Chia thành nhiều pool không làm tăng tổng năng lực vật lý; tổng số worker, connection và buffer của các pool vẫn phải nằm trong giới hạn replica và downstream.

## 13. Kiểm chứng biên an toàn bằng thử tải

Phép tính chỉ tạo giả thuyết. Cần thử nghiệm để xác định điểm bão hòa và kiểm chứng biên an toàn dưới điều kiện gần production.

| Loại thử nghiệm | Mục đích | Câu hỏi cần trả lời |
| --- | --- | --- |
| Load test | Kiểm tra tải dự kiến trong thời gian đại diện | SLO có được giữ ở tải thiết kế không? |
| Stress test | Tăng tải vượt mức dự kiến để tìm điểm bão hòa | Tài nguyên nào cạn trước và hệ thống suy giảm ra sao? |
| Spike test | Tăng tải nhanh trong thời gian ngắn | Headroom hiện có có hấp thụ được spike trước khi scale không? |
| Soak test | Duy trì tải trong thời gian dài | Có rò rỉ, tăng footprint, cạn pool hoặc suy giảm theo thời gian không? |
| Failover test | Mất replica, node hoặc dependency theo kịch bản | Năng lực còn lại có đáp ứng tải thiết kế không? |
| Rollout test | Triển khai khi đang có tải | Surge, warm-up và drain có làm vượt ngân sách không? |

Trong mỗi lần thử, ghi lại cấu hình, phiên bản, dữ liệu đầu vào, phân bố request, số replica, giới hạn container và trạng thái downstream. Kết quả chỉ có thể so sánh khi điều kiện tương đương hoặc khác biệt đã được ghi rõ.

### 13.1. Chỉ số cần quan sát

- Throughput, p50/p95/p99 latency, timeout, error và rejection rate.
- CPU usage, run queue, throttling và thời gian chờ scheduler.
- Heap occupancy sau GC, allocation rate, GC pause và GC CPU.
- Direct memory, native memory, RSS và container memory.
- Thread count, trạng thái thread, queue depth và task wait.
- File descriptor, socket state, connection churn và số kết nối đang mở.
- Pool active/idle/pending, acquisition latency, timeout và thời gian giữ.
- Buffer/queue occupancy, bytes đang giữ và thời gian backlog được xử lý hết.
- Số replica ready, thời gian scale-out, startup và readiness.

### 13.2. Xác định điểm bão hòa

Tăng tải theo từng bước và giữ đủ lâu để hệ thống ổn định ở mỗi bước. Quan sát thời điểm latency bắt đầu tăng nhanh, queue không còn giảm, error xuất hiện hoặc một tài nguyên đạt giới hạn. Điểm này giúp xác định năng lực an toàn thấp hơn giới hạn cực đại.

Sau khi tìm được điểm bão hòa, lặp lại với các payload, tỷ lệ cache hit, dependency latency và tác vụ nền khác nhau. Một benchmark chỉ dùng request nhỏ, cache nóng và DB khỏe có thể đánh giá quá cao năng lực production.

## 14. Ví dụ lập ngân sách cho một dịch vụ

Giả sử một dịch vụ Java có tải đỉnh dự báo 600 request/second. Kế hoạch tăng trưởng và bất định tạo tải thiết kế 759 request/second. Thử tải cho thấy mỗi replica xử lý an toàn 120 request/second ở cấu hình đã chọn và đáp ứng SLO.

Với yêu cầu chịu mất một replica, cần 8 replica theo phép tính N+1. Ngân sách cần kiểm tra tiếp:

- **CPU:** 8 replica phải được scheduler đặt trên đủ node; khi một replica mất, 7 replica còn lại phải xử lý 759 request/second mà không vượt vùng CPU an toàn.
- **Memory:** tổng memory request/limit của 8 replica phải phù hợp với capacity node, kể cả surge trong rollout. Heap cần chừa chỗ cho live set, allocation burst và native memory.
- **Thread:** số worker của 8 replica cộng thread runtime phải nằm trong giới hạn node và không làm tăng context switching quá mức.
- **DB connection:** nếu mỗi replica có pool tối đa 16 connection, tổng tối đa của dịch vụ là 128 connection. Cần cộng client khác và phần dự trữ của DB trước khi chấp nhận cấu hình.
- **File descriptor:** mỗi replica phải có đủ descriptor cho inbound/outbound socket, DB connection, file và log; tổng theo node phải nằm dưới giới hạn host.
- **Buffer và queue:** giới hạn tổng dung lượng trên mỗi replica rồi nhân với số replica tối đa, bao gồm surge. Không để backlog tăng vô hạn khi downstream chậm.
- **Autoscaling:** đo thời gian từ lúc metric vượt ngưỡng đến khi replica mới ready. Nếu thời gian này dài hơn spike, phải giữ warm capacity hoặc pre-scale.

Sau khi chạy failover và spike test, nếu p99 vượt SLO hoặc DB pool chờ lâu, cần xác định tài nguyên nào là nút thắt. Tăng số replica chỉ phù hợp khi downstream còn năng lực. Nếu DB đã chạm giới hạn, tăng replica có thể làm tổng connection và tải truy vấn tăng thêm; khi đó cần giảm concurrency, tối ưu truy vấn hoặc điều chỉnh pool theo ngân sách DB.

## 15. Duy trì ngân sách qua thay đổi và tăng trưởng

Ngân sách tài nguyên không phải tài liệu lập một lần rồi giữ nguyên. Nó cần được cập nhật khi có thay đổi về lưu lượng, payload, thuật toán, cache, số dependency, phiên bản JVM, giới hạn container, kiến trúc triển khai hoặc SLO.

Nên xem xét lại ngân sách khi:

- Throughput hoặc concurrency tăng vượt dự báo.
- p95/p99 latency tiến gần SLO dù utilization trung bình chưa cao.
- Pool thường xuyên đầy, queue wait tăng hoặc timeout xuất hiện.
- Heap live set, RSS hoặc native memory tăng sau mỗi lần phát hành.
- Số replica tối đa, maxSurge hoặc số zone thay đổi.
- DB, API bên ngoài hoặc hạ tầng mạng thay đổi giới hạn.
- Kịch bản mất node/zone hoặc thời gian phục hồi thay đổi.

Mỗi ngân sách nên ghi rõ chủ sở hữu, ngày đo, phiên bản ứng dụng, cấu hình, tải kiểm chứng, SLO, giới hạn, phần dự phòng và các giả định. Khi giả định không còn đúng, cần chạy lại phép đo thay vì tiếp tục dùng số cũ.

## 16. Nguyên tắc thực hành

- Dùng tải đỉnh có căn cứ và tính đến tăng trưởng, bất định cùng công việc nền.
- Xác định năng lực an toàn tại vùng vẫn đáp ứng SLO, không lấy giới hạn cực đại làm capacity có thể cam kết.
- Tính headroom riêng cho CPU, heap, off-heap, thread, file descriptor, socket, connection, buffer và downstream.
- Lập ngân sách cả theo replica lẫn toàn fleet; tính số replica trong autoscaling và rolling deployment.
- Dành năng lực cho kịch bản mất replica, node hoặc failure domain theo yêu cầu sẵn sàng.
- Đưa thời gian scale-out và warm-up vào kế hoạch dự phòng; autoscaling không thay thế headroom tức thời.
- Giới hạn concurrency và queue để tải tăng không biến thành lượng tài nguyên được giữ vô hạn.
- Tính tổng connection pool trên mọi replica và client, so với giới hạn thực tế của DB hoặc dịch vụ phụ thuộc.
- Kiểm chứng bằng load, stress, spike, soak, failover và rollout test với dữ liệu gần production.
- Cập nhật ngân sách khi tải, cấu hình, SLO hoặc kiến trúc thay đổi.

Dự phòng tài nguyên có giá trị khi nó bảo vệ được SLO trong những biến động đã xác định. Biên an toàn cần được tính từ tải thiết kế và năng lực đo được của từng tài nguyên, sau đó kiểm chứng ở cấp replica, toàn fleet và dịch vụ phụ thuộc. Giữ đủ headroom, giới hạn công việc được nhận và thử nghiệm các tình huống suy giảm giúp ứng dụng tiếp tục phục vụ ổn định khi tải tăng hoặc năng lực bị mất.
