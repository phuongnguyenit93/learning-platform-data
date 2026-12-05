# Phân biệt tải ổn định, tải đột biến và tải kéo dài

Trong quản lý tài nguyên runtime, biết số request trung bình mỗi giây là chưa đủ để quyết định cần bao nhiêu CPU, heap, off-heap, thread, socket hay kết nối cơ sở dữ liệu. Hai hệ thống có cùng thông lượng trung bình vẫn có thể cần ngân sách tài nguyên rất khác nhau nếu một hệ thống nhận request đều đặn, còn hệ thống kia nhận request theo từng đợt lớn hoặc phải duy trì mức tải cao trong nhiều giờ.

Bài học này thuộc module **RUNTIME_RESOURCE_MANAGEMENT**, tập trung vào việc đo CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi; đặt timeout và giới hạn tải; theo dõi chỉ số JVM/container để phát hiện nghẽn hoặc rò rỉ. Việc phân biệt ba kiểu tải là bước đầu để lập ngân sách phù hợp với cách ứng dụng thực sự được sử dụng.

## 1. Đọc tải theo mức độ, biến động và thời gian

Có thể mô tả tải của một dịch vụ bằng ba câu hỏi:

1. **Mức độ:** Có bao nhiêu công việc đến trong một đơn vị thời gian? Ví dụ: 300 request/giây, 2.000 message/giây hoặc 40 tác vụ đồng thời.
2. **Biến động:** Tốc độ đến có đều hay thay đổi đột ngột? Một dịch vụ có thể thường xuyên nhận 300 request/giây nhưng đôi lúc tăng lên 1.500 request/giây.
3. **Thời gian:** Mức tải đó kéo dài bao lâu? Một đợt tải cao trong 20 giây tạo ra rủi ro khác với tải tương tự kéo dài 4 giờ.

Ba câu hỏi này bổ sung cho nhau. Tải ổn định nói về độ đều của tải; tải đột biến nói về sự thay đổi nhanh; tải kéo dài nói về thời lượng. Vì vậy, chúng không phải ba loại loại trừ lẫn nhau. Một hệ thống có thể chịu tải ổn định trong nhiều giờ, hoặc gặp các đợt đột biến lặp lại liên tục trong cả buổi.

Khi đo tải, nên theo dõi ít nhất:

- **Thông lượng (throughput):** số request, message hoặc tác vụ hoàn tất trong một giây.
- **Tốc độ đến (arrival rate):** số công việc mới đi vào hệ thống trong một giây. Tốc độ đến có thể lớn hơn thông lượng hoàn tất khi hàng đợi đang tăng.
- **Độ đồng thời (concurrency):** số công việc đang được xử lý hoặc chờ tài nguyên cùng lúc.
- **Độ trễ (latency):** thời gian một công việc đi qua hệ thống.
- **Thời lượng và hình dạng tải:** tải tăng trong bao lâu, giảm ra sao và có lặp lại hay không.

Không nên dùng riêng giá trị trung bình. Trung bình 300 request/giây có thể che giấu những khoảng gần như không có traffic xen kẽ với các đợt tăng lên hàng nghìn request/giây. Hãy xem chuỗi thời gian theo các cửa sổ đủ ngắn để nhận ra đỉnh tải, đồng thời giữ cửa sổ dài hơn để đánh giá xu hướng.

## 2. Ba kiểu tải và dấu hiệu nhận biết

| Đặc điểm | Tải ổn định | Tải đột biến | Tải kéo dài |
|---|---|---|---|
| Hình dạng | Tốc độ đến và độ đồng thời dao động trong biên độ tương đối hẹp | Tốc độ đến hoặc số công việc đồng thời tăng nhanh trong thời gian ngắn | Mức tải được duy trì trong một khoảng thời gian dài |
| Ví dụ | API nội bộ nhận khoảng 300 request/giây trong giờ làm việc | Mở bán vé khiến traffic tăng từ 300 lên 1.500 request/giây trong vài chục giây | Worker xử lý liên tục hàng đợi lớn trong nhiều giờ |
| Rủi ro chính | Cấu hình thiếu công suất hoặc lãng phí do cấp phát dư | Hàng đợi phình nhanh, timeout, cạn pool trước khi autoscaling kịp phản ứng | Tích lũy bộ nhớ, GC kéo dài, rò rỉ tài nguyên, throttling hoặc suy giảm hiệu năng |
| Cách kiểm tra | Kiểm thử tải ổn định và đo mức sử dụng lâu dài | Kiểm thử spike, step và khả năng phục hồi sau đỉnh | Kiểm thử soak, theo dõi xu hướng và mức tài nguyên sau GC |
| Cách kiểm soát | Đặt ngân sách theo công suất vận hành và giữ headroom hợp lý | Giới hạn tốc độ, hàng đợi có giới hạn, backpressure, load shedding và mở rộng có dự phòng | Quản lý vòng đời tài nguyên, timeout, giới hạn pool, theo dõi rò rỉ và lập kế hoạch công suất |

### 2.1. Tải ổn định

Tải ổn định có tốc độ đến và độ đồng thời tương đối đều trong khoảng quan sát. Điều đó không có nghĩa mọi request giống nhau hoặc biểu đồ hoàn toàn phẳng; tải vẫn có dao động tự nhiên theo người dùng, thời gian xử lý và loại request.

Ví dụ, một API nhận khoảng 300 request/giây trong 30 phút. CPU dao động nhẹ quanh một mức, số thread và kết nối đang dùng không tăng liên tục, hàng đợi không có xu hướng phình ra, còn p95 latency nằm trong mục tiêu dịch vụ. Đây là cơ sở tốt để đo chi phí tài nguyên trên mỗi đơn vị công việc.

Với tải ổn định, câu hỏi chính là: hệ thống có thể duy trì mức thông lượng này trong khi vẫn đáp ứng SLO hay không? Nếu CPU luôn gần giới hạn, độ trễ tăng khi traffic chỉ nhích nhẹ hoặc pool thường xuyên hết chỗ, hệ thống đang thiếu headroom. Ngược lại, nếu CPU và bộ nhớ luôn thấp nhưng tài nguyên được cấp phát rất lớn, ngân sách có thể đang dư thừa.

### 2.2. Tải đột biến

Tải đột biến xuất hiện khi tốc độ đến hoặc độ đồng thời tăng nhanh trong thời gian ngắn. Nguyên nhân có thể là chiến dịch quảng cáo, mở bán, lịch chạy batch, retry đồng loạt sau một sự cố, hoặc nhiều client cùng kết nối lại sau khi mạng phục hồi.

Ví dụ, API thường nhận 300 request/giây nhưng tăng lên 1.500 request/giây trong 30 giây. Công suất xử lý không tăng tức thời cùng tốc độ đến. Request dư ra tích tụ trong hàng đợi, chiếm bộ nhớ, giữ thread hoặc chờ connection pool. Khi thời gian chờ vượt timeout, client retry có thể tạo thêm tải và làm tình hình xấu hơn.

Một đỉnh tải ngắn vẫn có thể gây sự cố nếu hàng đợi không giới hạn hoặc mỗi request giữ nhiều tài nguyên. Vì vậy, cần đo cả độ cao của đỉnh, tốc độ tăng, thời lượng đỉnh và tốc độ phục hồi. Chỉ biết peak request/giây là chưa đủ.

### 2.3. Tải kéo dài

Tải kéo dài là tải được duy trì trong một khoảng thời gian đủ lâu để bộc lộ các vấn đề tích lũy. Tải có thể cao liên tục, hoặc ở mức vừa phải nhưng không có khoảng nghỉ để hệ thống phục hồi.

Ví dụ, một nhóm worker xử lý hàng đợi liên tục suốt 8 giờ. Trong 10 phút đầu, throughput và latency tốt. Sau vài giờ, heap sau mỗi chu kỳ GC có xu hướng cao dần, số socket mở tăng, connection pool có nhiều kết nối bị giữ lâu hoặc thời gian xử lý tăng. Đây là các dấu hiệu cần điều tra trong bài kiểm thử kéo dài.

Tải kéo dài đặc biệt hữu ích để phát hiện:

- **Rò rỉ bộ nhớ:** đối tượng không còn cần thiết vẫn được giữ tham chiếu, khiến mức heap sống sau GC tăng dần.
- **Rò rỉ tài nguyên:** file, socket, connection hoặc buffer không được giải phóng đúng lúc.
- **Suy giảm do GC:** allocation rate cao hoặc tập đối tượng sống lớn khiến GC hoạt động thường xuyên, pause dài hơn.
- **Giới hạn vận hành:** CPU bị throttling theo quota container, pool chạm giới hạn, hoặc hệ thống phụ thuộc bên ngoài giảm tốc.
- **Tích lũy hàng đợi:** tốc độ đến trung bình bằng hoặc cao hơn tốc độ xử lý trong thời gian dài khiến backlog không giảm.

Một hệ thống có thể vừa chịu tải kéo dài vừa gặp các đợt đột biến. Khi đó, cần đánh giá cả khả năng duy trì tải nền lẫn khả năng hấp thụ từng đỉnh.

## 3. Vì sao cùng thông lượng nhưng tiêu thụ tài nguyên khác nhau?

Tài nguyên runtime bị chi phối bởi số công việc đang hoạt động, chi phí xử lý của từng công việc và thời gian chúng giữ tài nguyên. Cùng 300 request/giây, một API trả dữ liệu từ cache có thể dùng ít CPU và kết nối; một API gọi nhiều dịch vụ bên ngoài, giữ buffer lớn và xử lý ảnh có thể cần nhiều CPU, bộ nhớ và socket hơn.

### CPU

CPU chủ yếu phản ánh lượng công việc tính toán và thời gian chờ có thể chuyển thành hoạt động xử lý khi I/O hoàn tất. Khi tải tăng nhanh, CPU có thể đạt giới hạn trước khi số instance mới sẵn sàng. Nếu CPU usage cao kéo dài, độ trễ thường tăng khi request phải chờ được lập lịch hoặc chờ xử lý.

Với container, cần xem cả CPU usage và CPU throttling. Một container có thể bị giới hạn theo quota dù máy chủ vật lý còn CPU nhàn rỗi. Chỉ xem mức sử dụng CPU của host có thể bỏ sót giới hạn thực tế của ứng dụng.

### Heap và off-heap

Request đang xử lý có thể giữ object, chuỗi, payload, kết quả trung gian và tham chiếu đến cache. Khi concurrency tăng, lượng bộ nhớ sống cùng lúc thường tăng theo. Tải kéo dài còn có thể làm lộ rò rỉ hoặc cấu trúc cache tăng không kiểm soát.

Cần phân biệt:

- **Heap đã cấp phát/đã dùng:** bộ nhớ heap JVM đang sử dụng hoặc đã cam kết.
- **Heap sống sau GC:** phần đối tượng còn được giữ sau khi GC thu hồi các đối tượng không còn tham chiếu.
- **Allocation rate:** tốc độ tạo object mới; allocation cao không tự động đồng nghĩa với rò rỉ.
- **Off-heap/direct memory:** buffer và vùng nhớ ngoài heap, có thể không xuất hiện đầy đủ trong biểu đồ heap.
- **Bộ nhớ container:** còn bao gồm native memory, thread stack, thư viện và các phần khác ngoài heap.

Nếu heap ổn định nhưng bộ nhớ container tăng, hãy kiểm tra direct buffer, native memory, thread stack và các thành phần ngoài heap. Đừng kết luận rò rỉ heap chỉ từ việc bộ nhớ container tăng.

### Thread, pool và hàng đợi

Thread bị giữ trong lúc chờ I/O, lock hoặc connection vẫn tiêu tốn stack và chi phí lập lịch. Nếu số thread tăng không giới hạn, hệ thống có thể dùng nhiều bộ nhớ và CPU cho quản lý thread thay vì xử lý công việc.

Connection pool có giới hạn số kết nối đồng thời. Khi pool đầy, request phải chờ lấy kết nối. Tăng kích thước pool một cách tùy tiện có thể đẩy tải sang database hoặc dịch vụ phía sau và làm nghẽn ở đó. Cần đặt giới hạn dựa trên khả năng của cả hai đầu kết nối.

Hàng đợi giúp hấp thụ chênh lệch ngắn giữa tốc độ đến và tốc độ xử lý, nhưng hàng đợi không tạo thêm công suất. Hàng đợi không giới hạn có thể biến một đợt spike thành sự cố bộ nhớ và latency kéo dài.

### File, socket và buffer

Mỗi kết nối hoặc tác vụ I/O có thể giữ file descriptor, socket, buffer và trạng thái liên quan. Tải đột biến có thể làm số kết nối đồng thời tăng nhanh; tải kéo dài có thể làm lộ việc không đóng stream, socket hoặc file đúng cách. Hãy theo dõi số lượng đang mở, số lượng đang hoạt động, thời gian giữ và lỗi chạm giới hạn của hệ điều hành/container.

## 4. Đo những gì để phân biệt tải đúng cách?

Nên ghép số liệu ứng dụng, JVM và container trên cùng trục thời gian. Khi thấy latency tăng, việc đối chiếu tốc độ đến, concurrency, queue depth, CPU, GC và pool sẽ giúp xác định request đang tiêu tốn tài nguyên hay đang chờ một tài nguyên bị giới hạn.

| Nhóm đo | Chỉ số nên theo dõi | Câu hỏi cần trả lời |
|---|---|---|
| Traffic | Arrival rate, throughput, request theo loại, tỷ lệ lỗi | Tải tăng ở đầu vào hay công suất xử lý giảm? |
| Độ trễ | p50, p95, p99, timeout | Người dùng bị ảnh hưởng đến mức nào? Đuôi phân phối có xấu đi không? |
| Đồng thời và hàng đợi | In-flight request, queue depth, queue wait time | Công việc đang được xử lý hay đang chờ? Backlog có tăng liên tục không? |
| CPU | CPU usage, runnable thread, throttling | CPU thực sự bận hay container bị quota giới hạn? |
| JVM memory | Heap used/committed/max, mức sống sau GC, allocation rate, GC pause | Bộ nhớ tăng do allocation tạm thời, tập object sống hay rò rỉ? |
| Off-heap/container | Direct memory, native memory nếu có, container memory | Có phần tiêu thụ ngoài heap đang tăng không? |
| Thread | Tổng thread, trạng thái runnable/blocked/waiting, thread pool active/queue | Thread bị bận, bị khóa hay đang chờ? |
| Connection và I/O | Pool active/idle/pending, socket, file descriptor, thời gian giữ kết nối | Pool hoặc giới hạn hệ điều hành có bị chạm không? |

Một số nguyên tắc khi đọc số liệu:

- Xem p95 và p99 cùng p50. p50 ổn định nhưng p99 tăng thường cho thấy một phần request phải chờ hàng đợi, pool hoặc dependency.
- So sánh tốc độ đến với tốc độ hoàn tất. Nếu tốc độ đến cao hơn tốc độ xử lý trong một khoảng thời gian, backlog sẽ tăng.
- Quan sát xu hướng sau GC. Heap used tăng trong lúc tải tăng có thể bình thường; mức sống sau GC tăng đều qua nhiều chu kỳ là tín hiệu đáng điều tra.
- Phân biệt CPU bận với thread chờ. CPU thấp nhưng latency cao có thể do lock, pool, network hoặc dependency chậm.
- Gắn metric với từng instance/container và từng loại request. Số trung bình toàn cụm có thể che giấu một instance bị nóng hoặc một endpoint có chi phí cao.

## 5. Lập ngân sách tài nguyên từ hồ sơ tải

Ngân sách tài nguyên nên bắt đầu từ SLO và hồ sơ tải, sau đó được kiểm chứng bằng kiểm thử trên cấu hình gần với môi trường chạy thật. Các phép tính dưới đây giúp ước lượng ban đầu; chúng không thay thế phép đo vì chi phí request, GC, I/O và dependency có thể thay đổi theo dữ liệu và mức đồng thời.

### Bước 1: Mô tả các kịch bản tải

Ghi lại tải nền, đỉnh dự kiến, thời lượng đỉnh, tải kéo dài và tốc độ phục hồi. Với mỗi kịch bản, xác định loại request, payload, tỷ lệ cache hit, dependency được gọi và SLO latency/error.

Ví dụ hồ sơ tải:

| Kịch bản | Tốc độ đến | Thời lượng | Mục tiêu quan sát |
|---|---:|---:|---|
| Tải nền | 400 request/giây | 30 phút | Công suất ổn định và headroom |
| Đột biến | 900 request/giây | 2 phút | Hàng đợi, p99, timeout và khả năng phục hồi |
| Tải kéo dài | 400 request/giây | 6 giờ | Heap sau GC, off-heap, pool và xu hướng tài nguyên |

Các con số chỉ là ví dụ minh họa. Hãy thay bằng traffic thực tế hoặc dự báo có căn cứ của dịch vụ.

### Bước 2: Đo chi phí xử lý của một request

Dùng profiling hoặc metric trong điều kiện tải đại diện để ước lượng CPU time, allocation, bộ nhớ giữ trong lúc xử lý, số lần gọi dependency và thời gian giữ kết nối. Nên tách theo loại request vì một endpoint đọc cache và một endpoint tổng hợp nhiều dữ liệu có thể có chi phí rất khác nhau.

Đo nhiều lần và dùng phân phối hoặc mức đại diện phù hợp. Một giá trị trung bình duy nhất có thể bỏ qua request nặng, payload lớn hoặc nhánh xử lý hiếm nhưng tốn tài nguyên.

### Bước 3: Ước lượng nhu cầu CPU

Ước lượng số lõi CPU cần cho công việc ứng dụng bằng:

**CPU cores cần cho công việc ≈ request/giây × CPU giây/request**

Ví dụ, nếu hệ thống nhận 400 request/giây và mỗi request tiêu tốn trung bình 0,012 CPU giây:

**400 × 0,012 = 4,8 lõi CPU**

Nếu chọn mức sử dụng mục tiêu 65% để giữ khoảng trống cho biến động và công việc nền, công suất lập kế hoạch ban đầu là:

**4,8 / 0,65 ≈ 7,4 vCPU**

Đây là ước lượng cho tải nền theo giả định đã đo. Cần kiểm tra thêm tải đột biến, GC, tác vụ nền, giới hạn CPU quota và hiệu năng thực tế khi tăng số instance. Không nên lấy 65% làm ngưỡng bắt buộc cho mọi dịch vụ; mức mục tiêu phải phù hợp với SLO và khả năng mở rộng.

### Bước 4: Ước lượng concurrency và bộ nhớ theo request đang hoạt động

Định luật Little cho hệ thống ổn định cho quan hệ:

**Số công việc trung bình trong hệ thống ≈ tốc độ đến × thời gian trung bình trong hệ thống**

Nếu hệ thống nhận 400 request/giây và thời gian xử lý trung bình là 0,08 giây:

**Concurrency trung bình ≈ 400 × 0,08 = 32 request**

Khi tải tăng lên 900 request/giây và latency tăng lên 0,12 giây, concurrency có thể lên khoảng:

**900 × 0,12 = 108 request**

Nếu mỗi request đang hoạt động giữ trung bình 256 KiB bộ nhớ tạm, phần bộ nhớ gắn với request đang hoạt động tăng từ khoảng 8 MiB lên khoảng 27 MiB. Con số thực tế có thể cao hơn nếu request giữ payload lớn, buffer, object hoặc dữ liệu trả về; cũng có thể thấp hơn nếu phần lớn trạng thái nằm ngoài heap.

Định luật Little mô tả trung bình trong điều kiện ổn định. Trong lúc spike hoặc hàng đợi đang tăng, hãy đo trực tiếp concurrency và queue depth thay vì coi phép tính này là giới hạn peak.

### Bước 5: Tính ngân sách bộ nhớ tổng thể

Có thể phân rã ngân sách bộ nhớ thành:

**Bộ nhớ cần thiết ≈ bộ nhớ nền + bộ nhớ request đồng thời + cache + buffer/off-heap + native memory và thread stack + phần dự phòng**

Đối chiếu ngân sách này với giới hạn container, cấu hình heap JVM và giới hạn direct memory. Đảm bảo có chỗ cho GC và biến động tải. Không đặt heap bằng toàn bộ memory limit của container vì JVM và hệ điều hành còn cần vùng nhớ ngoài heap.

Theo dõi riêng heap và memory của container. Nếu heap có vẻ ổn định nhưng container tiến gần giới hạn, cần tìm phần tiêu thụ native/off-heap hoặc thread stack. Nếu heap sau GC tăng dần trong bài soak test, hãy kiểm tra retained object, cache và vòng đời tham chiếu.

### Bước 6: Đặt giới hạn cho thread, connection và file/socket

Dựa trên concurrency dự kiến và giới hạn của dependency để đặt kích thước thread pool, connection pool và hàng đợi. Cần tính cả công việc nền và các đường gọi khác dùng chung dependency.

Pool quá nhỏ gây chờ; pool quá lớn có thể làm database hoặc dịch vụ phía sau quá tải. Hãy đo thời gian chờ lấy connection, số connection active/pending, thời gian giữ kết nối và khả năng xử lý của dependency. Đặt timeout cho việc lấy kết nối và cho từng lời gọi I/O để tài nguyên không bị giữ vô hạn.

Với file và socket, xác định số lượng đồng thời có thể mở, thời gian sống, giới hạn của container/hệ điều hành và đường đi giải phóng tài nguyên. Dùng cơ chế đóng tài nguyên bảo đảm ngay cả khi có exception hoặc timeout.

### Bước 7: Chọn headroom và kiểm chứng

Headroom là phần công suất còn lại để hấp thụ biến động, GC, tác vụ nền, chênh lệch giữa các instance và độ trễ khi mở rộng. Chọn headroom dựa trên kịch bản peak và SLO; không áp dụng một tỷ lệ cố định mà không kiểm thử.

Sau khi lập ngân sách, chạy thử trên cấu hình gần production. Nếu tăng số instance, kiểm tra cả tổng công suất và giới hạn dùng chung như database, broker, network hoặc quota. Tăng số instance không giúp ích nếu bottleneck nằm ở một dependency không mở rộng tương ứng.

## 6. Thiết kế kiểm thử cho từng kiểu tải

Một bộ kiểm thử tốt cần có nhiều hình dạng tải, bởi một bài load test duy trì một mức request/giây không thể chứng minh hệ thống chịu được spike hoặc vận hành ổn định trong nhiều giờ.

| Kiểu kiểm thử | Cách tạo tải | Điều cần xác minh |
|---|---|---|
| Baseline | Chạy tải thấp hoặc không tải | Mức tài nguyên nền, cache warm-up, thread và pool ban đầu |
| Steady-state | Tăng đến một mức mục tiêu rồi giữ ổn định | Throughput, latency, error, CPU, GC và headroom |
| Ramp | Tăng tải theo từng nấc hoặc liên tục | Điểm bắt đầu bão hòa và giới hạn công suất |
| Spike | Tăng nhanh lên mức cao rồi giảm | Khả năng hấp thụ đỉnh, queue, timeout và phục hồi |
| Soak | Giữ tải đại diện trong nhiều giờ | Rò rỉ, xu hướng bộ nhớ, pool, socket và suy giảm hiệu năng |
| Recovery | Hạ tải sau spike hoặc soak | Backlog có được xử lý, tài nguyên có trở về mức bình thường không |

Trong bài spike, đừng chỉ ghi nhận thời điểm tải đạt đỉnh. Hãy đo thời gian hệ thống bắt đầu chậm, thời gian hàng đợi đạt cực đại và thời gian trở về trạng thái bình thường. Trong bài soak, ghi lại mức heap sống sau GC, direct memory, số thread, socket và connection theo thời gian. Một biểu đồ tăng đều có ý nghĩa hơn một snapshot đơn lẻ.

Kiểm thử cần dùng dữ liệu và tỷ lệ request gần thực tế. Nếu chỉ gửi một endpoint nhẹ, kết quả không đại diện cho endpoint có truy vấn database, xử lý payload lớn hoặc gọi nhiều dịch vụ.

## 7. Kiểm soát tải theo đặc điểm của từng kịch bản

### Với tải ổn định

- Đặt công suất mục tiêu dựa trên SLO và kết quả steady-state test.
- Giữ headroom đủ cho biến động bình thường, GC và tác vụ nền.
- Theo dõi xu hướng CPU, latency, queue và pool để phát hiện bão hòa sớm.
- Tối ưu đường xử lý có chi phí CPU hoặc allocation cao trước khi tăng tài nguyên.

### Với tải đột biến

- Dùng rate limit hoặc admission control để giới hạn lượng công việc được nhận.
- Giới hạn kích thước hàng đợi; từ chối hoặc trả lỗi có kiểm soát khi vượt khả năng tiếp nhận.
- Áp dụng backpressure để thành phần phía trước giảm tốc khi thành phần phía sau không theo kịp.
- Dùng load shedding cho công việc ít quan trọng khi cần bảo vệ luồng cốt lõi.
- Thiết kế autoscaling có tính đến thời gian khởi động và warm-up; autoscaling không thể thay thế giới hạn tải tức thời.
- Cấu hình retry có giới hạn, backoff và jitter. Retry dồn dập có thể khuếch đại spike.
- Đặt timeout theo ngân sách thời gian của request và từng dependency để tránh giữ thread, socket hoặc connection quá lâu.

### Với tải kéo dài

- Chạy soak test và xem xu hướng tài nguyên qua nhiều chu kỳ GC.
- Đảm bảo file, stream, socket, connection và buffer được giải phóng đúng vòng đời.
- Đặt giới hạn cho cache, pool, hàng đợi và số tác vụ đồng thời.
- Theo dõi CPU throttling, GC pause, allocation rate và thời gian chờ dependency.
- Kiểm tra việc mở rộng theo chiều ngang có làm tăng tải lên database, broker hoặc dịch vụ dùng chung vượt khả năng của chúng hay không.
- Đặt cảnh báo cho xu hướng tăng liên tục, không chỉ cho một ngưỡng tức thời.

## 8. Đọc tình huống để tìm điểm nghẽn

**Tình huống A: Tải tăng, CPU tăng, latency tăng, queue tăng.**  
Đây có thể là bão hòa CPU hoặc công suất xử lý không theo kịp tốc độ đến. Kiểm tra CPU usage, throttling, runnable thread và CPU time theo endpoint. Nếu CPU đã bão hòa, cần tối ưu xử lý, giới hạn tải hoặc tăng công suất phù hợp.

**Tình huống B: Latency tăng nhưng CPU thấp.**  
Request có thể đang chờ connection pool, lock, network hoặc dependency. Kiểm tra pool pending, thời gian lấy kết nối, thread ở trạng thái waiting/blocked và latency của dịch vụ phía sau. Tăng CPU thường không giải quyết được loại nghẽn này.

**Tình huống C: Heap tăng khi spike rồi giảm sau GC.**  
Đây có thể là allocation tạm thời do nhiều request đồng thời. Cần kiểm tra mức heap sống sau GC và khả năng đạt đỉnh trong giới hạn container. Nếu heap không giảm đủ hoặc baseline sau GC tăng dần qua nhiều chu kỳ, hãy điều tra retained object và cache.

**Tình huống D: Heap ổn định nhưng memory container tăng theo thời gian.**  
Kiểm tra direct buffer, native memory, thread stack, thư viện native và các vùng nhớ ngoài heap. Metric heap riêng lẻ không thể giải thích toàn bộ memory của container.

**Tình huống E: Số connection hoặc file descriptor tăng liên tục trong bài soak.**  
Kiểm tra nơi mở và đóng tài nguyên, exception path, timeout và việc trả connection về pool. Xác minh tài nguyên được giải phóng cả khi request thất bại hoặc bị hủy.

**Tình huống F: Spike kết thúc nhưng latency vẫn cao.**  
Backlog có thể chưa được xử lý hết, retry có thể tiếp tục tạo tải, hoặc dependency vẫn đang quá tải. Đo queue depth, tốc độ đến so với tốc độ hoàn tất và thời gian drain backlog. Không coi việc traffic đầu vào giảm là bằng chứng hệ thống đã phục hồi.

## 9. Ví dụ: ước lượng tác động của một đợt spike

Giả sử một dịch vụ xử lý được tối đa 650 request/giây trong điều kiện hiện tại. Trong 2 phút, traffic tăng lên 900 request/giây. Nếu không có cơ chế giới hạn hoặc mở rộng kịp thời, lượng công việc đến vượt công suất khoảng:

**(900 − 650) × 120 = 30.000 request**

Đây là ước lượng backlog nếu công suất xử lý giữ nguyên và các request đều được nhận. Hàng đợi cần đủ bộ nhớ để giữ công việc, nhưng chỉ tăng kích thước hàng đợi không giải quyết được chênh lệch công suất.

Khi traffic trở lại 400 request/giây và công suất vẫn là 650 request/giây, phần công suất dư để xử lý backlog là 250 request/giây. Thời gian drain lý tưởng xấp xỉ:

**30.000 / (650 − 400) = 120 giây**

Thời gian thực tế có thể dài hơn vì request trong backlog có thể hết hạn, chi phí xử lý thay đổi, retry tiếp tục đến hoặc dependency bị ảnh hưởng. Ví dụ này cho thấy một spike 2 phút có thể tạo ra ảnh hưởng kéo dài thêm vài phút sau khi traffic đã giảm.

Để bảo vệ dịch vụ, có thể giới hạn tốc độ nhận, đặt queue có giới hạn và ưu tiên công việc quan trọng. Nếu công việc không thể xử lý trong thời hạn hữu ích, từ chối sớm có kiểm soát thường tốt hơn giữ request trong hàng đợi quá lâu rồi trả timeout.

## 10. Quy trình thực hành khi lập ngân sách

1. Thu thập traffic thực tế và mô tả tải nền, peak, thời lượng peak, tải kéo dài và chu kỳ lặp lại.
2. Xác định SLO cho latency, tỷ lệ lỗi và thời gian phục hồi.
3. Đo CPU time, allocation, bộ nhớ giữ theo request, concurrency và thời gian giữ tài nguyên theo từng loại công việc.
4. Ước lượng CPU, bộ nhớ, thread, connection, file/socket và dung lượng hàng đợi.
5. Đối chiếu với giới hạn JVM, container, hệ điều hành và dependency.
6. Chạy steady-state, ramp, spike, soak và recovery test trên cấu hình đại diện.
7. Điều chỉnh giới hạn, timeout, pool, queue và headroom theo số liệu.
8. Đưa metric và cảnh báo vào vận hành; đánh giá lại khi traffic, payload, code hoặc dependency thay đổi.

Khi xem xét một ngân sách tài nguyên, hãy luôn hỏi: mức tải nào được hỗ trợ, trong bao lâu, với SLO nào, và hệ thống phục hồi trong bao lâu sau khi vượt mức bình thường? Câu trả lời cần dựa trên số liệu của cả ứng dụng, JVM, container và dependency. Phân biệt được tải ổn định, tải đột biến và tải kéo dài giúp chọn đúng bài kiểm thử, đặt giới hạn đúng chỗ và tránh để một đợt tăng traffic ngắn biến thành sự cố tài nguyên kéo dài.

