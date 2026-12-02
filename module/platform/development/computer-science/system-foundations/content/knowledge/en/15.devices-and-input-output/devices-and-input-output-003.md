# Thăm dò, ngắt và lựa chọn cơ chế nhận biết hoàn tất I/O

## 1. Vì sao CPU cần biết khi nào thiết bị hoàn tất I/O?

CPU và thiết bị vào ra có tốc độ, cách hoạt động và cơ chế điều khiển khác nhau. Khi ứng dụng yêu cầu đọc dữ liệu từ ổ lưu trữ, nhận gói mạng hoặc gửi dữ liệu tới thiết bị, thao tác có thể hoàn tất sau một khoảng thời gian. Trong lúc đó, CPU có thể tiếp tục xử lý công việc khác.

Hệ điều hành và trình điều khiển thiết bị cần biết khi nào yêu cầu I/O đã hoàn tất, thất bại hoặc cần được xử lý tiếp. Có hai cách cơ bản để nhận biết sự kiện:

- **Thăm dò (polling):** CPU hoặc trình điều khiển chủ động kiểm tra trạng thái thiết bị hay hàng đợi để xem công việc đã hoàn tất chưa.
- **Ngắt (interrupt):** thiết bị hoặc bộ điều khiển báo cho CPU biết có sự kiện cần xử lý; CPU tạm dừng luồng phù hợp và chuyển tới trình xử lý ngắt.

Nhiều hệ thống kết hợp cả hai cách, chẳng hạn thăm dò trong một khoảng thời gian ngắn rồi chuyển sang chờ ngắt, hoặc dùng ngắt để báo có việc rồi thăm dò hàng đợi để lấy nhiều kết quả cùng lúc.

Không có cơ chế nào tốt nhất trong mọi tình huống. Lựa chọn phụ thuộc vào số lượng sự kiện, tần suất I/O, độ trễ cần đạt, chi phí CPU, đặc điểm thiết bị và khả năng hỗ trợ của hệ điều hành.

## 2. Trạng thái và hoàn tất của một yêu cầu I/O

### 2.1. Một yêu cầu I/O thường đi qua những trạng thái nào?

Một yêu cầu I/O thường được gửi tới trình điều khiển, đưa vào hàng đợi của thiết bị hoặc bộ điều khiển, được thực hiện rồi trả về kết quả. Có thể mô hình hóa bằng các trạng thái:

1. **Submitted:** yêu cầu đã được ứng dụng hoặc hệ điều hành gửi đi.
2. **Queued:** yêu cầu đang chờ thiết bị hoặc bộ điều khiển xử lý.
3. **In progress:** thiết bị đang thực hiện thao tác.
4. **Completed:** thao tác hoàn tất thành công.
5. **Failed / canceled:** thao tác kết thúc với lỗi hoặc bị hủy.

Trạng thái cụ thể do giao diện I/O và driver quy định. Một yêu cầu cũng có thể hoàn tất một phần, chẳng hạn chỉ đọc được một số byte trước khi gặp EOF hoặc lỗi.

### 2.2. Hoàn tất thiết bị khác với hoàn tất ứng dụng

Thiết bị báo đã hoàn thành một thao tác không nhất thiết đồng nghĩa ứng dụng đã nhận và xử lý dữ liệu. Ví dụ, card mạng có thể báo một gói đã được đưa vào bộ đệm nhận; driver còn phải xử lý mô tả gói, cập nhật ngăn xếp mạng và đánh thức tiến trình đang chờ. Tương tự, thiết bị lưu trữ có thể báo DMA hoàn tất; driver và hệ thống tệp vẫn cần xác nhận trạng thái, kiểm tra lỗi và đưa dữ liệu tới nơi tiêu thụ.

Vì vậy, cần xác định rõ “hoàn tất” ở tầng nào:

- Thiết bị hoàn tất truyền hoặc nhận dữ liệu.
- Bộ điều khiển hoàn tất lệnh và cập nhật trạng thái.
- Driver đã xử lý sự kiện và cập nhật cấu trúc kernel.
- Yêu cầu I/O của hệ điều hành được đánh dấu hoàn tất.
- Ứng dụng được thông báo và có thể lấy kết quả.

### 2.3. Thanh ghi trạng thái và hàng đợi hoàn tất

Thiết bị thường cung cấp thanh ghi trạng thái (status register) hoặc cấu trúc mô tả (descriptor) để phần mềm biết trạng thái hiện tại. Driver có thể đọc thanh ghi qua giao diện I/O port hoặc memory-mapped I/O (MMIO), tùy kiến trúc.

Thiết bị hiện đại thường hỗ trợ hàng đợi lệnh và hàng đợi hoàn tất. Driver gửi một hoặc nhiều lệnh; thiết bị xử lý; sau đó ghi kết quả vào completion queue hoặc cập nhật descriptor. CPU cần biết có mục hoàn tất mới để thu hồi tài nguyên, xác nhận kết quả và đánh thức thành phần đang chờ.

## 3. Thăm dò (Polling)

### 3.1. Cách hoạt động

Với polling, CPU đọc trạng thái theo một vòng lặp hoặc theo lịch định kỳ cho đến khi điều kiện hoàn tất được thỏa mãn.

Ví dụ giả mã đơn giản:

```c
submit_io(request);

while (!device_done(request)) {
    // tiếp tục kiểm tra trạng thái
}

handle_result(request);
```

Trong ví dụ này, CPU liên tục kiểm tra trạng thái. Đây là **busy polling** (thăm dò bận): lõi CPU dành thời gian thực thi vòng lặp thay vì chuyển sang công việc khác.

Một dạng khác là thăm dò theo chu kỳ: driver hoặc tiến trình kiểm tra sau một khoảng thời gian, rồi làm việc khác giữa các lần kiểm tra. Cách này giảm thời gian CPU bị chiếm liên tục nhưng có thể tăng độ trễ phát hiện hoàn tất.

### 3.2. Ưu điểm

- **Độ trễ phát hiện thấp:** khi kiểm tra liên tục, phần mềm có thể nhận ra trạng thái mới gần như ngay sau khi thiết bị cập nhật.
- **Luồng điều khiển đơn giản:** không cần thiết lập hoặc xử lý một lần chuyển ngắt cho mỗi sự kiện.
- **Có thể hiệu quả khi sự kiện rất thường xuyên:** nếu thiết bị liên tục có kết quả, một lần polling có thể thu thập nhiều kết quả trong một lượt.
- **Giảm chi phí ngắt trong tải cao:** polling theo lô có thể tránh việc CPU liên tục vào và ra trình xử lý ngắt.

### 3.3. Nhược điểm

- **Tiêu thụ CPU:** busy polling lặp lại việc đọc trạng thái ngay cả khi chưa có dữ liệu mới.
- **Lãng phí khi sự kiện thưa:** CPU có thể kiểm tra hàng nghìn lần trước khi một yêu cầu hoàn tất.
- **Tốn năng lượng:** lõi CPU hoạt động liên tục có thể làm tăng công suất và nhiệt.
- **Cạnh tranh tài nguyên:** polling quá nhiều có thể chiếm thời gian CPU của ứng dụng hoặc luồng khác.
- **Thăm dò định kỳ có độ trễ:** nếu chỉ kiểm tra mỗi 1 ms, sự kiện có thể phải chờ gần một chu kỳ mới được phát hiện.

### 3.4. Chu kỳ polling và đánh đổi độ trễ

Giả sử driver kiểm tra trạng thái mỗi T mili giây và thời điểm hoàn tất phân bố đều trong chu kỳ. Nếu bỏ qua thời gian xử lý, độ trễ chờ phát hiện trung bình xấp xỉ T/2, còn trường hợp xấu nhất gần T.

Giảm T giúp phát hiện nhanh hơn nhưng tăng số lần kiểm tra. Tăng T giảm chi phí polling nhưng làm sự kiện phải chờ lâu hơn. Trong thực tế, độ trễ còn phụ thuộc lịch CPU, hàng đợi, chi phí đọc thanh ghi và cơ chế đồng bộ.

### 3.5. Khi polling phù hợp?

Polling thường phù hợp khi:

- Yêu cầu độ trễ cực thấp và có thể dành riêng một lõi CPU.
- Tần suất sự kiện cao, có nhiều kết quả để thu thập theo lô.
- Thiết bị hoặc giao thức cung cấp hàng đợi mà driver có thể đọc hiệu quả.
- Thời gian chờ rất ngắn và chi phí chuyển ngắt lớn hơn chi phí polling.
- Môi trường nhúng hoặc hệ thống thời gian thực cần thời gian phản hồi có thể kiểm soát.

Polling bận không nên được dùng mặc định cho mọi thao tác I/O kéo dài. Nếu yêu cầu có thể chờ hàng mili giây hoặc lâu hơn và CPU cần phục vụ tác vụ khác, cơ chế chờ hoặc ngắt thường tiết kiệm tài nguyên hơn.

## 4. Ngắt (Interrupt-driven I/O)

### 4.1. Cách hoạt động

Với I/O dựa trên ngắt, CPU gửi yêu cầu rồi tiếp tục thực thi công việc khác hoặc đưa luồng yêu cầu vào trạng thái chờ. Khi thiết bị có sự kiện cần xử lý, nó phát tín hiệu ngắt thông qua bộ điều khiển ngắt. CPU nhận ngắt, lưu trạng thái cần thiết và chuyển tới trình xử lý ngắt tương ứng.

Luồng khái quát:

    CPU / driver                         Thiết bị
        |                                   |
        |---- gửi yêu cầu I/O ------------>|
        |                                   |
        | tiếp tục công việc khác           |
        |                                   | xử lý I/O
        |                                   |
        |<--- tín hiệu interrupt -----------|
        |                                   |
        v                                   |
    Trình xử lý ngắt                         |
        |                                   |
        | xác nhận / ghi nhận trạng thái    |
        | lên lịch xử lý tiếp                |
        v                                   |
    Đánh thức luồng chờ / hoàn tất yêu cầu

Ngắt giúp CPU không phải liên tục đọc trạng thái thiết bị trong lúc chờ. Tuy nhiên, xử lý ngắt cũng có chi phí: lưu và khôi phục trạng thái, chuyển điều khiển, cập nhật cấu trúc dữ liệu, đồng bộ và có thể đánh thức luồng.

### 4.2. Trình xử lý ngắt (ISR)

**Interrupt Service Routine (ISR)** là đoạn mã được gọi để xử lý một ngắt. ISR thường cần thực hiện nhanh các công việc thiết yếu:

- Xác định nguồn ngắt hoặc sự kiện liên quan.
- Đọc trạng thái cần thiết và xác nhận ngắt theo giao thức thiết bị.
- Ghi nhận sự kiện hoặc lấy thông tin tối thiểu.
- Lên lịch phần xử lý tiếp theo nếu công việc cần nhiều thời gian.
- Kết thúc để CPU có thể tiếp tục xử lý luồng bị gián đoạn hoặc sự kiện khác.

Không nên thực hiện toàn bộ công việc nặng trong ISR nếu có thể trì hoãn. Một ISR kéo dài làm tăng thời gian các ngắt khác phải chờ và ảnh hưởng độ phản hồi của hệ thống.

### 4.3. Deferred work: xử lý phần việc còn lại

Nhiều hệ điều hành chia xử lý ngắt thành phần trên (top half) và phần dưới (bottom half), hoặc các cơ chế tương đương như softirq, tasklet, work queue hay deferred procedure call. Tên và ngữ nghĩa khác nhau theo hệ điều hành.

Phần xử lý nhanh ghi nhận sự kiện và lên lịch công việc. Phần xử lý trì hoãn có thể chạy sau đó trong ngữ cảnh cho phép thực hiện nhiều thao tác hơn, chẳng hạn xử lý gói mạng, hoàn tất I/O hoặc đánh thức tiến trình.

Việc trì hoãn giúp ISR ngắn và giảm thời gian giữ CPU ở ngữ cảnh ngắt. Tuy nhiên, nó cũng tạo thêm một bước lập lịch nên kết quả không nhất thiết được chuyển tới ứng dụng ngay trong ISR.

### 4.4. Interrupt controller và chia sẻ ngắt

Bộ điều khiển ngắt nhận tín hiệu từ thiết bị, quản lý ưu tiên và chuyển ngắt tới CPU phù hợp. Hệ thống đa lõi có thể phân phối ngắt tới các CPU khác nhau để cân bằng tải hoặc giữ tính cục bộ cache.

Một số thiết bị có thể chia sẻ đường ngắt. Khi đó, ISR phải xác định thiết bị nào thực sự tạo sự kiện bằng cách kiểm tra trạng thái. Các kiến trúc hiện đại còn hỗ trợ MSI/MSI-X, trong đó thiết bị gửi thông điệp ngắt thay vì dùng một đường tín hiệu vật lý cố định; nhiều vector cho phép phân phối sự kiện linh hoạt hơn.

### 4.5. Ưu điểm và nhược điểm

| Khía cạnh | Ưu điểm của ngắt | Chi phí / giới hạn |
|---|---|---|
| CPU khi chờ | CPU có thể chạy tác vụ khác | Phải xử lý chuyển ngắt và đồng bộ |
| Sự kiện thưa | Không cần liên tục kiểm tra trạng thái | Độ trễ phụ thuộc thời gian nhận và xử lý ngắt |
| Tiêu thụ năng lượng | CPU có thể giảm hoạt động hoặc ngủ chờ | Ngắt thường xuyên làm CPU thức dậy nhiều |
| Tải cao | Có thể gom sự kiện bằng interrupt moderation | Quá nhiều ngắt có thể gây interrupt storm hoặc quá tải CPU |
| Độ phức tạp | Cơ chế báo sự kiện rõ ràng | Cần quản lý ISR, deferred work, race condition và trạng thái |

## 5. DMA và cách báo hoàn tất truyền dữ liệu

### 5.1. DMA là gì?

**Direct Memory Access (DMA)** cho phép thiết bị hoặc bộ điều khiển DMA truyền dữ liệu giữa thiết bị và bộ nhớ mà CPU không phải tự sao chép từng byte hoặc từng từ dữ liệu. CPU vẫn tham gia thiết lập yêu cầu, vùng đệm, hướng truyền và xử lý kết quả; DMA đảm nhiệm phần truyền dữ liệu theo cấu hình.

Ví dụ khi đọc một khối từ thiết bị lưu trữ:

1. Driver chuẩn bị buffer trong bộ nhớ và thông tin DMA phù hợp.
2. Driver cấu hình descriptor hoặc thanh ghi điều khiển.
3. Driver gửi lệnh cho thiết bị.
4. Thiết bị hoặc DMA engine truyền dữ liệu vào RAM.
5. Khi hoàn tất hoặc gặp lỗi, thiết bị cập nhật trạng thái và có thể phát ngắt.
6. Driver xử lý kết quả, đồng bộ bộ nhớ nếu nền tảng yêu cầu và đánh thức luồng chờ.

DMA giảm công việc sao chép trực tiếp của CPU nhưng không làm mất nhu cầu đồng bộ và thông báo hoàn tất. Hệ điều hành cần bảo đảm vùng nhớ được ghim hoặc ánh xạ DMA đúng cách, địa chỉ thiết bị có thể sử dụng và cache coherency được xử lý phù hợp.

### 5.2. DMA không đồng nghĩa với I/O không đồng bộ

DMA mô tả cơ chế truyền dữ liệu giữa thiết bị và bộ nhớ. I/O không đồng bộ mô tả cách ứng dụng hoặc hệ điều hành quản lý thời gian chờ và thông báo kết quả. Một yêu cầu DMA có thể hoàn tất bằng ngắt, polling hoặc một cơ chế hàng đợi hoàn tất; ngược lại, không phải mọi I/O bất đồng bộ đều dùng DMA.

## 6. Các cách nhận biết hoàn tất trong hệ thống hiện đại

Ngoài polling thuần và ngắt thuần, thiết bị và hệ điều hành hiện đại thường dùng hàng đợi và cơ chế lai.

### 6.1. Polling hàng đợi hoàn tất

Driver có thể đọc completion queue để tìm các mục đã hoàn tất. Một mục thường chứa định danh yêu cầu, trạng thái, số byte truyền hoặc mã lỗi. Driver xử lý mục đó, thu hồi tài nguyên và cập nhật trạng thái yêu cầu.

Polling hàng đợi cho phép xử lý nhiều completion trong một lượt, giảm chi phí vào ngắt cho từng yêu cầu. Tuy nhiên, nếu hàng đợi trống mà CPU vẫn liên tục kiểm tra, chi phí polling có thể cao.

### 6.2. Ngắt báo có completion

Một lựa chọn là thiết bị phát ngắt khi có một hoặc nhiều mục mới trong completion queue. ISR hoặc phần xử lý trì hoãn đọc hàng đợi, xử lý các mục đang chờ rồi cập nhật vị trí tiêu thụ.

Ngắt có thể được **coalescing** hoặc **moderation**: thiết bị trì hoãn hoặc gộp nhiều sự kiện để phát ít ngắt hơn. Cách này giảm overhead khi tải cao, nhưng có thể tăng độ trễ cho completion đầu tiên trong nhóm.

### 6.3. Adaptive polling và cơ chế lai

Một số hệ thống dùng polling khi tải cao và chuyển sang ngắt khi tải thấp. Khi hàng đợi có nhiều sự kiện, polling có thể thu thập nhiều completion với chi phí thấp hơn xử lý từng ngắt. Khi hàng đợi rỗng lâu, hệ thống cho CPU làm việc khác hoặc chờ ngắt.

Cách thích nghi có thể dựa vào độ sâu hàng đợi, số completion mỗi vòng, thời gian polling hoặc mức tải CPU. Mục tiêu là giữ độ trễ thấp khi có nhiều sự kiện mà không lãng phí CPU khi ít việc.

Ví dụ trong mạng, Linux NAPI kết hợp ngắt và polling: driver dùng ngắt để nhận biết có dữ liệu, sau đó tạm giảm ngắt và xử lý một lượng gói theo ngân sách polling. Khi xử lý hết backlog, cơ chế ngắt được bật lại. Đây là một ví dụ thực tế của cách lai để tránh quá nhiều ngắt khi lưu lượng cao.

### 6.4. Completion notification ở tầng ứng dụng

Ứng dụng có thể nhận thông báo hoàn tất qua nhiều API:

- **Blocking I/O:** lời gọi đọc/ghi có thể chặn luồng cho đến khi có kết quả hoặc điều kiện phù hợp.
- **Non-blocking I/O:** lời gọi trả về ngay nếu chưa thể hoàn tất; ứng dụng kiểm tra hoặc chờ sự kiện tiếp theo.
- **Readiness notification:** hệ thống báo một socket hoặc đối tượng I/O sẵn sàng để thao tác; ứng dụng vẫn thực hiện lời gọi đọc/ghi để lấy dữ liệu.
- **Completion notification:** hệ thống báo một yêu cầu I/O cụ thể đã hoàn tất và cung cấp kết quả.
- **Callback hoặc event loop:** runtime nhận sự kiện và gọi hàm xử lý tương ứng.

Readiness và completion khác nhau. Readiness nói rằng thao tác có thể tiến hành mà không bị chặn theo điều kiện hiện tại; completion nói rằng một yêu cầu đã gửi trước đó đã kết thúc. Ví dụ, epoll thường thông báo readiness cho socket; IOCP trên Windows là mô hình completion port; io_uring trên Linux cung cấp hàng đợi submission và completion. Chi tiết API và ngữ nghĩa phụ thuộc nền tảng.

## 7. So sánh và lựa chọn cơ chế

| Tiêu chí | Polling | Interrupt-driven | Lai / adaptive |
|---|---|---|---|
| Cách phát hiện | Chủ động kiểm tra trạng thái hoặc hàng đợi | Thiết bị báo sự kiện | Kết hợp kiểm tra chủ động và báo sự kiện |
| Độ trễ khi tải cao | Có thể rất thấp nếu CPU luôn kiểm tra | Có thể tăng do nhiều ngắt và xử lý ngắt | Có thể duy trì độ trễ thấp bằng polling theo lô |
| Chi phí CPU khi tải thấp | Có thể lãng phí nếu busy poll | Thường thấp hơn vì CPU làm việc khác | Có thể chuyển sang chờ ngắt |
| Chi phí điều khiển | Vòng lặp kiểm tra đơn giản | Cần ISR, deferred work và đồng bộ | Phức tạp hơn vì phải chuyển chế độ |
| Phù hợp | Tải dày, yêu cầu độ trễ cực thấp, có CPU dành riêng | Sự kiện thưa hoặc không đều | Tải thay đổi mạnh theo thời gian |

Có thể dùng các câu hỏi sau để lựa chọn:

1. Sự kiện xảy ra thường xuyên hay thưa?
2. Độ trễ tối đa và phân vị p99 yêu cầu là bao nhiêu?
3. Có thể dành riêng một lõi CPU cho polling không?
4. Chi phí xử lý ngắt có đáng kể khi thiết bị phát nhiều sự kiện không?
5. Thiết bị hỗ trợ hàng đợi completion, MSI-X, interrupt moderation hay không?
6. Hệ điều hành và driver có API polling hoặc cơ chế lai phù hợp không?
7. Hệ thống ưu tiên thông lượng, độ trễ, công suất hay tính công bằng CPU?

Một máy chủ mạng tải rất cao có thể ưu tiên xử lý theo lô và polling có kiểm soát; máy tính cá nhân với thiết bị ít hoạt động thường hưởng lợi từ ngắt; thiết bị lưu trữ hoặc mạng có tải biến động có thể dùng cơ chế thích nghi.

## 8. Race condition và những lỗi thường gặp khi chờ I/O

### 8.1. Mất tín hiệu đánh thức (lost wakeup)

Một lỗi kinh điển xảy ra khi luồng kiểm tra trạng thái chưa hoàn tất rồi chuẩn bị ngủ, trong khi thiết bị hoàn tất và gửi thông báo ngay trước khi luồng thực sự được đưa vào hàng đợi chờ. Nếu việc kiểm tra trạng thái và đăng ký chờ không được phối hợp nguyên tử, luồng có thể ngủ mãi dù yêu cầu đã hoàn tất.

Một mẫu đúng thường là:

1. Đăng ký trạng thái chờ hoặc đưa luồng vào hàng đợi chờ theo cơ chế đồng bộ của kernel.
2. Kiểm tra lại điều kiện hoàn tất trong khi bảo vệ trạng thái cần thiết.
3. Nếu chưa hoàn tất, cho phép luồng ngủ.
4. Khi sự kiện xảy ra, handler cập nhật trạng thái và đánh thức luồng.
5. Luồng thức dậy kiểm tra lại điều kiện trước khi tiếp tục.

Điều kiện cần được kiểm tra trong vòng lặp vì luồng có thể thức dậy giả (spurious wakeup), bị đánh thức bởi sự kiện khác hoặc trạng thái đã thay đổi trước khi nó chạy lại.

### 8.2. Ngắt đến trước khi luồng chờ

Một yêu cầu có thể hoàn tất rất nhanh, thậm chí trước khi ứng dụng bắt đầu chờ. API và driver phải lưu trạng thái completion để lần kiểm tra sau nhìn thấy kết quả. Không nên dựa vào giả định “gửi yêu cầu xong thì ứng dụng chắc chắn chờ trước khi thiết bị hoàn tất”.

### 8.3. Đọc trạng thái và memory ordering

CPU, thiết bị và driver có thể quan sát dữ liệu theo thứ tự khác nhau nếu thiếu cơ chế đồng bộ phù hợp. Khi thiết bị DMA ghi dữ liệu rồi cập nhật cờ hoàn tất, driver cần bảo đảm đọc cờ và dữ liệu theo đúng thứ tự mà nền tảng yêu cầu. Một số kiến trúc cần memory barrier hoặc thao tác đồng bộ DMA/cache cụ thể.

Từ khóa volatile trong ngôn ngữ lập trình không tự thay thế mọi memory barrier, cache maintenance hoặc quy tắc truy cập MMIO. Driver phải dùng API và primitive đồng bộ được hệ điều hành, kiến trúc và bus thiết bị quy định.

### 8.4. Xử lý ngắt quá nhiều

Nếu thiết bị phát ngắt liên tục trong khi CPU không xử lý kịp, hệ thống có thể rơi vào tình trạng **interrupt storm**. CPU dành phần lớn thời gian xử lý ngắt, khiến ứng dụng ít có cơ hội chạy. Cơ chế coalescing, giới hạn ngân sách xử lý, polling theo lô và kiểm soát nguồn phát ngắt giúp giảm nguy cơ này.

## 9. Ví dụ tổng hợp: đọc dữ liệu từ ổ NVMe

Ổ NVMe dùng hàng đợi lệnh để trao đổi yêu cầu giữa driver và thiết bị. Một đường đi khái quát:

1. Driver tạo command descriptor trong submission queue.
2. Driver cập nhật vị trí hàng đợi và thông báo cho thiết bị bằng cơ chế doorbell.
3. Bộ điều khiển NVMe lấy lệnh, truy cập vùng dữ liệu qua DMA và thực hiện thao tác lưu trữ.
4. Khi lệnh hoàn tất, bộ điều khiển ghi completion entry vào completion queue.
5. Thiết bị có thể phát MSI-X để báo CPU có completion mới; tùy cấu hình, driver cũng có thể polling completion queue.
6. Driver kiểm tra trạng thái completion, cập nhật yêu cầu, giải phóng tài nguyên và đánh thức tiến trình hoặc thông báo cho API bất đồng bộ.

Nếu tải I/O thấp, ngắt có thể giúp CPU ngủ hoặc chạy tác vụ khác trong lúc chờ. Nếu có nhiều lệnh hoàn tất liên tục, polling theo lô có thể giảm chi phí xử lý ngắt. Một số cấu hình NVMe hỗ trợ interrupt coalescing hoặc nhiều queue gắn với các CPU khác nhau để tăng khả năng mở rộng.

Đây là mô tả khái quát; chi tiết như số queue, ánh xạ CPU, DMA mapping và cơ chế báo hoàn tất phụ thuộc driver, hệ điều hành và cấu hình thiết bị.

## 10. Những nhầm lẫn thường gặp

**“Polling luôn chậm hơn ngắt.”** Polling bận có thể phát hiện sự kiện rất nhanh khi CPU liên tục kiểm tra; ngắt có chi phí chuyển điều khiển. Đổi lại, polling có thể lãng phí CPU khi sự kiện thưa.

**“Dùng ngắt thì CPU không phải làm gì khi chờ.”** CPU có thể chạy tác vụ khác hoặc ngủ, nhưng vẫn cần xử lý ISR, deferred work và hoàn tất yêu cầu.

**“DMA tự thông báo cho ứng dụng khi hoàn tất.”** DMA chỉ mô tả truyền dữ liệu. Driver vẫn cần phát hiện trạng thái hoàn tất bằng ngắt, polling hoặc cơ chế khác rồi cập nhật yêu cầu.

**“Một interrupt tương ứng với đúng một yêu cầu I/O.”** Thiết bị có thể gộp nhiều completion trước khi phát một ngắt; ISR có thể xử lý nhiều mục trong hàng đợi.

**“Readiness notification có nghĩa yêu cầu đọc đã hoàn tất.”** Readiness chỉ báo thao tác có thể tiến hành; completion notification báo yêu cầu đã kết thúc.

**“Mỗi lần chuyển vào ISR đều phải chuyển sang tiến trình khác.”** Xử lý ngắt có thể kết thúc rồi quay lại cùng luồng; chuyển ngữ cảnh chỉ xảy ra khi bộ lập lịch chọn luồng khác.

## 11. Kết nối với nền tảng hệ thống máy tính

Polling và interrupt-driven I/O liên kết nhiều cơ chế phần cứng và phần mềm:

- **CPU và chế độ đặc quyền:** CPU nhận ngắt, chuyển tới handler và thực thi mã driver trong ngữ cảnh đặc quyền.
- **Mạch số và bộ điều khiển:** thiết bị cập nhật bit trạng thái, descriptor và tín hiệu ngắt theo giao thức phần cứng.
- **Bộ nhớ:** DMA ghi dữ liệu vào RAM; cache coherency và memory barrier bảo đảm CPU nhìn thấy dữ liệu đúng thứ tự.
- **Hệ điều hành:** driver, scheduler, wait queue, ISR và deferred work phối hợp hoàn tất yêu cầu.
- **Mạng:** driver mạng có thể dùng interrupt moderation và polling theo lô để xử lý packet ở tải cao.
- **Lưu trữ:** NVMe và các thiết bị hiện đại dùng submission/completion queue để quản lý nhiều I/O đồng thời.
- **Hiệu năng và năng lượng:** polling giảm độ trễ trong một số trường hợp nhưng tiêu tốn CPU; ngắt tiết kiệm CPU khi tải thấp nhưng có overhead khi sự kiện dày.

Khi thiết kế hoặc phân tích đường đi I/O, hãy xác định ai phát hiện sự kiện hoàn tất, trạng thái được lưu ở đâu, dữ liệu đã sẵn sàng ở tầng nào, và thành phần nào đánh thức ứng dụng. Từ đó có thể chọn polling, ngắt hoặc cơ chế lai phù hợp với yêu cầu độ trễ, thông lượng và tài nguyên của hệ thống.

