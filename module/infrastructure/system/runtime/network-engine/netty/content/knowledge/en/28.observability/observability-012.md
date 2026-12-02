# Cảnh báo theo mức bão hòa và ảnh hưởng người sử dụng trong hệ thống Netty

## 1. Bối cảnh và mục tiêu học tập

Trong một ứng dụng Netty, CPU tăng cao không phải lúc nào cũng có nghĩa người dùng đang gặp lỗi; ngược lại, dịch vụ có thể trả lời chậm nghiêm trọng dù CPU trung bình chỉ ở mức vừa phải. Một `EventLoop` bị chặn, `ChannelOutboundBuffer` tích tụ dữ liệu hoặc một luồng HTTP/2 không được xử lý kịp có thể làm tăng độ trễ đuôi (*tail latency*) và gây mất kết nối trước khi biểu đồ CPU toàn máy chủ báo động.

Chương **Quan sát hệ thống** của module **RUNTIME_NETWORK_ENGINE_NETTY** tập trung vào khả năng quan sát client/server bất đồng bộ dùng `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, `ByteBuf`, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`. Bài này hướng dẫn thiết kế cảnh báo từ tín hiệu **bão hòa tài nguyên** (*saturation*) đến **ảnh hưởng thực sự lên người sử dụng**, để nhóm trực vận hành phát hiện sớm, biết khi nào cần can thiệp và chọn đúng hướng xử lý.

Sau bài học, bạn có thể:

- Giải thích khác biệt giữa sử dụng tài nguyên, bão hòa, hàng đợi và triệu chứng phía người dùng.
- Chọn các tín hiệu quan trọng cho Netty: độ trễ `EventLoop`, trạng thái ghi của `Channel`, hàng đợi, bộ nhớ trực tiếp, kết nối, lỗi giao thức và thời gian phản hồi.
- Thiết kế SLI/SLO và cảnh báo có tính đến lưu lượng, độ trễ, tỉ lệ lỗi, phân vùng ảnh hưởng và **error budget**.
- Tách cảnh báo cần đánh thức người trực khỏi cảnh báo năng lực cần xử lý có kế hoạch.
- Viết truy vấn minh họa bằng PromQL, dựng dashboard và áp dụng runbook triage khi tải tăng.
- Tránh các cảnh báo gây nhiễu, bỏ lọt sự cố hoặc tạo động lực che giấu quá tải.

## 2. Hai lớp tín hiệu: tài nguyên và trải nghiệm

**Bão hòa** là trạng thái một thành phần đang tiến sát hoặc vượt khả năng xử lý bền vững, khiến công việc phải chờ, bị từ chối hoặc tiêu thụ bộ nhớ để xếp hàng. **Ảnh hưởng người sử dụng** là thay đổi mà client có thể quan sát: request thất bại, độ trễ cao, handshake không thành công, tin nhắn không được xác nhận hoặc phiên kết nối bị ngắt.

Hãy xem đường đi của một yêu cầu qua Netty:

```mermaid
flowchart LR
    A["Client"] --> B["LB / TLS"]
    B --> C["Channel + EventLoop"]
    C --> D["Decoder / Handler"]
    D --> E["Business / Downstream"]
    E --> F["Outbound Buffer"]
    F --> G["Network / Client"]
    C -. "lag, pending tasks" .-> H["Tín hiệu bão hòa"]
    E -. "hàng đợi, timeout" .-> H
    F -. "writability, pending bytes" .-> H
    G -. "thành công, latency, disconnect" .-> I["Tín hiệu ảnh hưởng"]
```

Một sơ đồ liên hệ đơn giản:

| Biểu hiện nội bộ | Khả năng ảnh hưởng bên ngoài | Lưu ý khi diễn giải |
| --- | --- | --- |
| `EventLoop` scheduling delay tăng | HTTP/WebSocket response chậm, heartbeat trễ | Cũng có thể do GC pause, CPU scheduling hay chặn luồng |
| Tỉ lệ channel không thể ghi tăng | Phản hồi/tin nhắn chờ gửi lâu, client chậm nhận | Có thể do client chậm hoặc mạng nghẽn; chưa chắc server thiếu CPU |
| Hàng đợi việc tăng liên tục | Latency tăng, timeout hoặc bị từ chối | Cần biết hàng đợi nào, có giới hạn hay không |
| Direct memory và số `ByteBuf` chờ giải phóng tăng | OOM, kết nối bị đóng, hiệu năng giảm | Phân biệt lưu lượng tăng, buffer tồn đọng và leak thật sự |
| Connection accept/handshake thất bại tăng | Người dùng mới không kết nối được | Có thể do TLS, network, giới hạn hệ điều hành hoặc tấn công |
| Downstream chậm | Thời gian trả kết quả tăng dù `EventLoop` còn rảnh | Kiểm tra thời gian dịch vụ phụ thuộc và cách chuyển việc ra executor |

Không nên suy ra mối quan hệ nhân quả chỉ từ một biểu đồ đồng thời tăng. Cảnh báo tốt kết hợp được **tín hiệu người dùng** với **tín hiệu dẫn đường điều tra**, nhưng vẫn phát hiện được các sự cố chỉ xuất hiện ở một trong hai lớp.

## 3. Định nghĩa các chỉ số bão hòa phù hợp với Netty

### 3.1. `EventLoop` lag và thời gian xử lý tác vụ

`EventLoop` của Netty thường đảm nhiệm nhiều `Channel` và thực thi callback theo cơ chế sự kiện. Nếu một handler gọi thao tác chặn (ví dụ JDBC đồng bộ, HTTP client đồng bộ, `Thread.sleep`) hoặc chạy tác vụ CPU dài, những channel khác cùng `EventLoop` sẽ phải chờ.

Hai tín hiệu khác nhau cần được phân biệt:

- **Scheduling delay / event-loop lag:** thời gian thực tế mà một tác vụ quan sát được bắt đầu trễ hơn thời điểm đã hẹn chạy. Đây là chỉ báo đơn giản cho khả năng `EventLoop` không kịp phục vụ lịch.
- **Thời gian thực thi callback/handler:** khoảng thời gian callback thực sự chiếm `EventLoop`. Dùng tracing hoặc đo theo từng loại handler để tìm thủ phạm, tránh ghi log cho mọi sự kiện với chi phí cao.

Nên quan sát p95/p99, max trong một cửa sổ hợp lý và số vòng lặp bị trễ, đồng thời so sánh với GC pause, CPU throttling, số connection và traffic. Một `EventLoop` bị nghẽn trong nhóm nhiều loop có thể bị che khuất khi chỉ nhìn trung bình toàn service.

### 3.2. `Channel.isWritable()` và outbound backpressure

Netty dùng cơ chế **write-buffer watermarks** để phản ánh khả năng ghi tiếp vào channel. Khi số byte chờ ghi vượt ngưỡng cao (*high watermark*), `Channel.isWritable()` có thể chuyển thành `false`; sau khi giảm xuống dưới ngưỡng thấp (*low watermark*), trạng thái có thể trở lại `true`. Ngoài giới hạn buffer, khả năng ghi còn chịu ảnh hưởng của cờ điều khiển writability riêng; luôn dựa trên semantics của API/phiên bản đang dùng.

Theo dõi:

- **Số và tỉ lệ active channel đang không writable**, phân theo instance, listener hoặc loại protocol.
- **Thời gian ở trạng thái không writable** và số lần thay đổi trạng thái, thay vì chỉ số lần chuyển trạng thái.
- **Số byte chờ ghi** và xu hướng tăng theo thời gian, nếu cách đo đáng tin cậy và chi phí thu thập phù hợp.
- **Khối lượng dữ liệu bị từ chối/throttle**, tốc độ producer và tốc độ flush hoàn tất.

Lưu ý: `Channel.isWritable()` **không đồng nghĩa socket đã truyền thành công toàn bộ dữ liệu đến ứng dụng client**. Callback thành công của write thường chỉ cho biết tiến trình ghi ở tầng transport đạt trạng thái tương ứng; nếu nghiệp vụ cần cam kết nhận tin, phải có ACK ở tầng ứng dụng.

### 3.3. Bộ nhớ, CPU, hàng đợi và khả năng nhận kết nối

| Thành phần | Metric hoặc phép đo gợi ý | Vì sao cần |
| --- | --- | --- |
| CPU | CPU process, CPU theo thread khi có thể, CPU throttling của container | Chẩn đoán tính toán nặng và bị giới hạn tài nguyên |
| Heap/GC | Heap used, GC pause duration, allocation rate | Phân biệt pause GC với callback xử lý chậm |
| Direct/native memory | Direct memory, allocator pool, lỗi cấp phát hoặc `OutOfDirectMemoryError` | `ByteBuf` và native transport có thể tiêu thụ ngoài heap |
| Queue | Executor pending tasks, queue wait, rejected tasks; kích thước queue nghiệp vụ | Hàng đợi tăng có thể báo mất cân bằng giữa tốc độ nhận và xử lý |
| Connections | Active/new/closed channels, accept rate, connection refusal | Nhận diện giới hạn kết nối, tăng tải, client reconnect storm |
| TLS | Handshake latency, failure ratio theo nguyên nhân tổng quát | Phát hiện người dùng không thể thiết lập kênh an toàn |
| Network | Inbound/outbound bytes, retransmission/drop nếu có nguồn đáng tin | Phân biệt nghẽn mạng với nghẽn logic ứng dụng |

Chọn metric khả dụng cho cấu hình runtime cụ thể; không phải mọi `EventLoop` hay transport đều công bố `pendingTasks` qua API chung. Nếu cần đo các cấu trúc nội bộ, hãy cân nhắc tác động hiệu năng và độ ổn định giữa các phiên bản.

### 3.4. Khi nào hàng đợi báo hiệu bão hòa?

Nếu hệ thống nhận việc với tốc độ trung bình \(\lambda\) cao hơn tốc độ hoàn tất \(\mu\) trong thời gian đủ lâu, hàng đợi sẽ tích tụ. Theo trực giác:

\[
\Delta Q \approx (\lambda - \mu)\,\Delta t \quad \text{khi } \lambda > \mu
\]

Với hệ tương đối ổn định, định luật Little \(L=\lambda W\) cho biết số yêu cầu trung bình đang trong hệ \(L\) liên hệ với thông lượng \(\lambda\) và thời gian lưu lại trung bình \(W\). Điều đó giải thích vì sao tăng thời gian chờ có thể làm số request đang xử lý tăng dù thông lượng không tăng tương ứng. Công thức không thay thế cho đo đạc, nhất là khi có rớt yêu cầu, timeout, retry hoặc traffic biến động mạnh.

**Nguyên tắc:** cảnh báo theo **tốc độ tích tụ, thời gian chờ và hậu quả**, tránh chỉ dựa trên một giá trị queue length tùy ý.

## 4. Đo ảnh hưởng theo góc nhìn của người sử dụng

Các chỉ số bên trong chỉ hữu ích khi liên hệ được với hành vi người dùng. Với mỗi endpoint, giao thức hoặc luồng nghiệp vụ quan trọng, xác định rõ **đơn vị công việc**, **thành công**, **thất bại** và **độ trễ**.

| Loại dịch vụ | Đơn vị đo phù hợp | Thành công/thất bại | Độ trễ cần đo |
| --- | --- | --- | --- |
| HTTP/1.1, HTTP/2 | Request | Response hợp lệ so với hợp đồng; 5xx/timeout thường là lỗi server | Từ nhận request đến hoàn tất phản hồi theo ranh giới đã công bố |
| TCP custom | Message hoặc RPC có request ID | Kết quả/ACK hợp lệ, timeout, frame invalid | Từ khi nhận bản tin đến khi có xác nhận nghiệp vụ |
| WebSocket | Message nghiệp vụ hoặc phiên | ACK trễ, gửi thất bại, disconnect bất thường | End-to-end message delivery/ACK hoặc handshake |
| UDP | Datagrams và transaction ứng dụng | Mất phản hồi, timeout hoặc kết quả sai | Request-response khi giao thức có cơ chế xác nhận |
| TLS | Kết nối/handshake | Handshake thành công, lỗi theo nguyên nhân | Handshake duration |

**Không dùng số lượng socket đang mở làm đại diện cho số người dùng đang được phục vụ tốt.** Một WebSocket vẫn connected nhưng message queue trì trệ có thể gây sự cố trải nghiệm nghiêm trọng. Ngược lại, nhiều HTTP 4xx do client gửi sai có thể là hành vi hợp lệ, không nên mặc định tính toàn bộ vào tỉ lệ lỗi server.

Các tín hiệu ảnh hưởng thiết yếu:

1. **Availability / success ratio:** số đơn vị công việc thành công chia tổng số đơn vị đủ điều kiện trong một khoảng thời gian.
2. **Latency SLI:** tỉ lệ request hoàn tất dưới ngưỡng, hoặc phân vị p95/p99 để mô tả phần đuôi; ghi rõ cách tính.
3. **Error/timeout/disconnect ratio:** phản ánh những thất bại client cảm nhận được; phân loại lỗi theo trách nhiệm của service.
4. **Synthetic checks và kiểm tra từ bên ngoài:** giúp phát hiện trường hợp không có request đi đến app do DNS, load balancer, routing hoặc ingress bị lỗi.
5. **Phân đoạn ảnh hưởng:** endpoint trọng yếu, khu vực, phiên bản client, giao thức và nhóm thuê bao khi có thể tính tổng hợp an toàn.

### 4.1. Độ trễ đuôi và phân đoạn theo endpoint

Nếu p50 vẫn ổn nhưng p99 tăng từ 100 ms lên 1.5 giây, chỉ một phần request bị chậm nhưng đó vẫn có thể là nhóm người dùng chịu ảnh hưởng. Không lấy p99 riêng của từng instance rồi cộng/trung bình như giá trị p99 toàn hệ thống. Với histogram, có thể tổng hợp số lượng theo bucket rồi tính phân vị xấp xỉ trên tập quan sát chung. Cần kiểm tra bucket đủ chi tiết gần ngưỡng SLO.

Đánh giá theo *route template* như `/orders/{id}` thay vì URL chứa ID thực; nếu gộp toàn service, một endpoint rất nhiều request thành công có thể che lỗi của endpoint ít traffic nhưng có tính quan trọng cao.

## 5. Xây dựng SLI, SLO và error budget

**SLI** (*Service Level Indicator*) là đại lượng đo chất lượng dịch vụ; **SLO** (*Service Level Objective*) là mục tiêu đã thống nhất cho SLI trong một cửa sổ. **Error budget** là số lượng hoặc tỉ lệ công việc có thể không đạt mục tiêu mà vẫn giữ được SLO.

Giả sử gateway HTTP có SLO availability:

> Trong cửa sổ cuộn 30 ngày, tối thiểu **99,9%** request hợp lệ phải hoàn tất thành công theo định nghĩa của service.

Với 1.000.000 request trong cửa sổ và giả định mỗi request có trọng số bằng nhau:

- Ngân sách lỗi = \(1-0{,}999=0{,}001\) = **0,1%**.
- Số request được phép không thành công theo ngân sách = \(1.000.000\times0{,}001=1.000\).
- Nếu có 3.000 request lỗi thì đã tiêu thụ 300% ngân sách, vượt mục tiêu.

Định nghĩa **burn rate** (tốc độ tiêu hao ngân sách) dựa trên lỗi quan sát:

\[
\text{burn rate} =
\frac{\text{tỉ lệ request lỗi thực tế}}{1-\text{SLO mục tiêu}}
\]

Ở SLO 99,9%, tỉ lệ lỗi **1%** tương ứng burn rate **10×** vì \(0{,}01/0{,}001=10\). Tỉ lệ lỗi **1,44%** tương ứng **14,4×**. Nếu traffic ổn định, mức 14,4× kéo dài một giờ sử dụng khoảng \(14{,}4\times1/720=2\%\) tổng error budget của cửa sổ 30 ngày (720 giờ). Đây là phép tính minh họa theo thời gian và giả định lưu lượng tương đối đều; với traffic không đều, số request lỗi thực tế là căn cứ chính.

Có thể đặt thêm SLO latency: **99% request hoàn tất trong không quá 250 ms**. Nếu histogram có bucket đúng 250 ms, số request trong bucket đó chia tổng request đủ điều kiện là một SLI rõ ràng. SLI latency và availability cần được tính riêng, bởi một request nhanh nhưng lỗi không phải trải nghiệm tốt.

### 5.1. Những điều bắt buộc phải định nghĩa trước khi đặt ngưỡng

- **Mẫu số:** request nhận tại gateway, request đủ điều kiện hay transaction nghiệp vụ? Có loại trừ health check, internal traffic, cancellation do client?
- **Lỗi:** 5xx, timeout, reject do overload, handshake fail hoặc bad response? Quy tắc gắn trách nhiệm cho client/server?
- **Cửa sổ:** rolling 30 ngày, lịch theo tháng hay từng phiên triển khai?
- **Ranh giới người dùng:** người dùng cuối, gateway, upstream hay dịch vụ nội bộ? Vấn đề trước gateway có được synthetic monitoring bao phủ?
- **Phạm vi:** dịch vụ, route trọng yếu, tenant tier, region hay loại protocol? Không bỏ sót nhóm nhỏ có ảnh hưởng kinh doanh lớn.

Không thể so sánh hai biểu đồ “error rate” nếu chúng có mẫu số và quy tắc phân loại lỗi khác nhau.

## 6. Chọn kiểu cảnh báo và mức độ phản ứng

Một hệ thống cảnh báo tốt cần trả lời: **ai đang bị ảnh hưởng, mức độ ra sao, liệu có cần can thiệp ngay và người trực nên làm gì?**

### 6.1. Phân biệt cảnh báo tác động và cảnh báo nguy cơ

| Loại | Tín hiệu chính | Hành động |
| --- | --- | --- |
| **Page / đánh thức người trực** | SLO đang bị tiêu hao nhanh, tỷ lệ lỗi/timeout cao, endpoint quan trọng bị gián đoạn hoặc synthetic check thất bại | Phản ứng khẩn, kiểm tra tác động và runbook |
| **Warning / ticket** | `EventLoop` lag tăng, channel không writable kéo dài, queue tăng, direct memory tiến sát giới hạn nhưng chưa thấy tác động rõ | Điều tra năng lực, tối ưu hoặc mở rộng có kế hoạch |
| **Thông tin / dashboard** | Lưu lượng, số kết nối, tỉ lệ sử dụng tài nguyên bình thường theo giờ/ngày | Quan sát xu hướng và lập capacity plan |

Một tín hiệu bão hòa đơn lẻ không nên mặc định tạo page nếu không có bằng chứng về nguy cơ gần kề hoặc không có hành động khẩn cấp khả thi. Tuy vậy, **ngưỡng hỏng tài nguyên rõ ràng có thể là ngoại lệ**: ví dụ memory allocation failure hoặc hàng đợi bị lấp kín có thể yêu cầu can thiệp ngay cả trước khi SLI chính thức phản ánh hậu quả.

### 6.2. Ma trận phối hợp tín hiệu

| Bão hòa | Ảnh hưởng người dùng | Cách diễn giải | Phản ứng ưu tiên |
| --- | --- | --- | --- |
| Cao | Cao | Dấu hiệu mạnh của nghẽn năng lực hoặc downstream | Page; tìm điểm nghẽn, giảm tải, phục hồi |
| Cao | Thấp/chưa thấy | Hệ thống tiến sát giới hạn hoặc đo SLI chưa đủ | Warning; kiểm tra hàng đợi, khách hàng chậm và độ trễ ngắn hạn |
| Thấp | Cao | Lỗi logic, dependency, network, TLS hoặc đo bão hòa chưa đúng | Page theo tác động; không chờ CPU/queue vượt ngưỡng |
| Thấp | Thấp | Trạng thái bình thường theo metric hiện có | Theo dõi và kiểm tra độ bao phủ đo lường |

### 6.3. Điều kiện cảnh báo phải có cửa sổ và độ tin cậy

Ví dụ **ngưỡng tham khảo cho môi trường giả định**, cần đo baseline và điều chỉnh:

| Tên rule | Điều kiện minh họa | Cấp độ | Vì sao |
| --- | --- | --- | --- |
| `HighErrorBudgetBurn` | Burn rate >= 14,4× trên cả cửa sổ 1h và 5m | Page | Bảo vệ error budget và hạn chế spike ngắn |
| `LatencySloBreached` | Tỉ lệ request vượt 250 ms vượt ngân sách latency trên 15m, đủ mẫu | Page hoặc warning theo mức nghiêm trọng | Tác động người dùng ngay cả khi không có 5xx |
| `EventLoopLagElevated` | p99 lag > 100 ms kéo dài 10m | Warning | Dấu hiệu callback chậm, GC hoặc CPU throttling |
| `NonWritableChannelsHigh` | > 20% active channels không writable kéo dài 10m, đủ số channel | Warning | Outbound đang bị dồn hoặc client chậm |
| `DirectMemoryRisk` | Bộ nhớ trực tiếp liên tục tăng gần giới hạn vận hành, kèm lỗi cấp phát | Page nếu sắp cạn; nếu chưa thì warning | Tránh OOM và đóng kết nối hàng loạt |
| `ConnectivityDrop` | Synthetic handshake/transaction lỗi trên nhiều điểm kiểm tra liên tiếp | Page | Phát hiện mất khả năng nhận kết nối, kể cả khi traffic app về 0 |

Ngưỡng 100 ms, 20%, 10 phút hoặc 250 ms ở bảng là **ví dụ**, không phải chuẩn Netty. Với ứng dụng realtime cần latency thấp, 100 ms có thể quá cao; với hệ thống batch có thể quá nhạy.

### 6.4. Multi-window, multi-burn-rate

Cảnh báo dựa trên error budget thường kết hợp:

- **Cửa sổ dài:** xác nhận có mức tiêu hao ngân sách đáng kể.
- **Cửa sổ ngắn:** kiểm tra sự cố vẫn đang diễn ra; hạn chế page khi hệ thống đã phục hồi.
- **Nhiều cặp burn rate:** một cặp nhanh (chẳng hạn 1h/5m, 14,4×) và một cặp chậm (6h/30m, 6×) để bắt sự cố kéo dài nhưng ít dồn dập hơn.

Với cùng giả định cửa sổ 30 ngày, mức 6× duy trì sáu giờ tương đương khoảng 5% error budget: \(6\times6/720=5\%\). Hai cặp là ví dụ thiết kế phổ biến, không tự động phù hợp với mọi SLO. Hãy đánh giá độ nhạy, tải traffic thấp và số lượng page thực tế trước khi bật production.

## 7. Ví dụ instrumentation và PromQL

### 7.1. Thiết kế metric có tên và label rõ ràng

Giả sử ứng dụng chủ động phát các metric **tự định nghĩa**, không mặc định có sẵn trong Netty:

| Metric minh họa | Loại | Label chính | Ngữ nghĩa |
| --- | --- | --- | --- |
| `netty_server_requests_total` | Counter | `service`, `route`, `protocol`, `outcome` | Số request; `outcome=server_error` là thất bại server đã thống nhất |
| `netty_server_request_duration_seconds` | Histogram | `service`, `route` | Latency từ mốc nhận đến mốc hoàn tất theo hợp đồng |
| `netty_event_loop_schedule_delay_seconds` | Histogram | `service`, `instance` | Độ trễ chạy tác vụ định kỳ trên `EventLoop` |
| `netty_active_channels` | Gauge | `service`, `instance`, `protocol` | Tổng channel đang hoạt động |
| `netty_non_writable_channels` | Gauge | `service`, `instance`, `protocol` | Số channel báo không writable tại thời điểm đo |
| `netty_business_queue_depth` | Gauge | `service`, `instance`, `queue` | Số công việc đang chờ xử lý |
| `netty_tls_handshakes_total` | Counter | `service`, `outcome` | Tổng handshake thành công/thất bại |

Với histogram Prometheus kiểu cổ điển, hệ thống xuất thêm các chuỗi `_bucket`, `_count` và `_sum`. Ở đây tên và label hoàn toàn là **hợp đồng instrumentation do đội phát triển định nghĩa**, nên cần triển khai đúng trước khi chạy truy vấn.

Không đưa `channelId`, IP, token, URL chứa ID, session hay user ID trực tiếp vào label: cardinality lớn và rủi ro rò rỉ dữ liệu. Dùng route template, mã lỗi có tập giá trị giới hạn và tổng hợp theo nhóm liên quan đến vận hành.

### 7.2. Truy vấn tỉ lệ lỗi và latency

Giả sử `netty_server_requests_total` là counter chứa mọi request và `outcome="server_error"` là tập lỗi được tính vào availability SLO.

```promql
# Error ratio của gateway trong 5 phút gần nhất.
sum(rate(netty_server_requests_total{
  service="gateway", outcome="server_error"
}[5m]))
/
clamp_min(
  sum(rate(netty_server_requests_total{service="gateway"}[5m])),
  1e-9
)
```

Mẫu số rất nhỏ được chặn chia cho 0 bằng `clamp_min`; **đừng hiểu kết quả khi traffic gần 0 là tình trạng ổn**. Đặt thêm quy tắc `absent`/synthetic monitoring hoặc cảnh báo “không có traffic bất thường” dựa trên lịch sử.

Histogram latency, nếu có bucket `le="0.25"`:

```promql
# Tỉ lệ request hoàn thành trong 250 ms.
sum(rate(netty_server_request_duration_seconds_bucket{
  service="gateway", le="0.25"
}[5m]))
/
clamp_min(
  sum(rate(netty_server_request_duration_seconds_count{
    service="gateway"
  }[5m])),
  1e-9
)
```

Với p99 để chẩn đoán:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(netty_server_request_duration_seconds_bucket{
      service="gateway"
    }[5m])
  )
)
```

Lưu ý `histogram_quantile` trả về ước lượng từ bucket, không phải p99 chính xác cho từng request. Nếu service dùng native histograms, truy vấn và cách tổng hợp sẽ khác.

### 7.3. Cảnh báo tiêu hao error budget nhanh

Với SLO 99,9%, burn 14,4× tương ứng tỉ lệ lỗi > **0,0144**. Ví dụ điều kiện kết hợp hai cửa sổ và yêu cầu có đủ lưu lượng:

```promql
(
  sum(rate(netty_server_requests_total{
    service="gateway", outcome="server_error"
  }[1h]))
  /
  clamp_min(
    sum(rate(netty_server_requests_total{service="gateway"}[1h])),
    1e-9
  )
) > 0.0144
and
(
  sum(rate(netty_server_requests_total{
    service="gateway", outcome="server_error"
  }[5m]))
  /
  clamp_min(
    sum(rate(netty_server_requests_total{service="gateway"}[5m])),
    1e-9
  )
) > 0.0144
and
sum(rate(netty_server_requests_total{service="gateway"}[5m])) > 1
```

Điều kiện 1 request/giây chỉ để minh họa **minimum sample volume**, phải hiệu chỉnh theo tải thực và luôn kết hợp synthetic check cho đường ít traffic. Trong hệ thống lớn, nên tạo recording rules cho error ratio từng cửa sổ, sau đó viết alert từ các biểu thức đã kiểm thử và gắn các label `severity`, `service`, `team`, `runbook_url`.

### 7.4. Biểu thức cảnh báo trạng thái channel và `EventLoop`

```promql
# Tỉ lệ channel hiện đang không writable.
sum by (service) (netty_non_writable_channels{service="gateway"})
/
clamp_min(
  sum by (service) (netty_active_channels{service="gateway"}),
  1
)
> 0.20
```

```promql
# p99 độ trễ scheduling của EventLoop, đơn vị giây.
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(netty_event_loop_schedule_delay_seconds_bucket{
      service="gateway"
    }[5m])
  )
) > 0.10
```

Cần thêm điều kiện **`for: 10m`** ở rule cảnh báo để giảm nhiễu, kiểm tra số active channel và tránh gộp quá rộng giữa các instance. Cũng nên kiểm tra **metric có còn được scrape không**; metric biến mất không tự động đồng nghĩa hệ thống đã khỏe.

### 7.5. Đo scheduling delay mà không chặn `EventLoop`

Ví dụ Java dưới đây minh họa đặt một tác vụ nhẹ lên mỗi `EventLoop`, đo độ trễ bằng đồng hồ đơn điệu. Đây là ý tưởng instrumentation tối giản, không phải một bộ metric recorder production hoàn chỉnh:

```java
import io.netty.channel.EventLoop;
import java.util.concurrent.TimeUnit;
import java.util.function.LongConsumer;

public final class EventLoopLagProbe {
    private static final long PERIOD_MS = 100;

    private EventLoopLagProbe() {}

    // Gọi một lần cho mỗi EventLoop; recorder chỉ ghi số liệu in-memory,
    // không thực hiện I/O đồng bộ hoặc thao tác chặn trong EventLoop.
    public static void start(EventLoop loop, LongConsumer recordLagNanos) {
        if (loop.isShuttingDown()) {
            return;
        }

        long scheduledAtNs = System.nanoTime();
        long expectedNs = scheduledAtNs
                + TimeUnit.MILLISECONDS.toNanos(PERIOD_MS);

        loop.schedule(() -> {
            long nowNs = System.nanoTime();
            long lagNs = Math.max(0L, nowNs - expectedNs);
            recordLagNanos.accept(lagNs);

            // Lên lịch tiếp sau khi quan sát để không tự tích lũy lượt đo.
            if (!loop.isShuttingDown()) {
                start(loop, recordLagNanos);
            }
        }, PERIOD_MS, TimeUnit.MILLISECONDS);
    }
}
```

`recordLagNanos` cần chuyển đổi sang giây khi xuất metric `*_seconds`. Mẫu đo này chỉ phản ánh sự trì hoãn khi thực thi tác vụ, bao gồm cả scheduling/GC/CPU; nó không tự chỉ rõ handler nào gây chặn. Trong hệ thống thật cần quản lý vòng đời probe khi shutdown, kiểm soát chi phí instrumentation và bổ sung đo xử lý callback nếu cần.

Để theo dõi backpressure, một `ChannelDuplexHandler` có thể quan sát `channelWritabilityChanged` và gọi tiếp `ctx.fireChannelWritabilityChanged()`. Nếu muốn duy trì gauge số channel không writable, phải cập nhật đúng khi channel active, đổi trạng thái và inactive để không tạo số đếm âm hoặc giữ số đếm của connection đã đóng.

## 8. Chọn ngưỡng dựa trên baseline và điều kiện tải

Ngưỡng cố định dễ sai trong môi trường traffic theo giờ/ngày. Hãy lấy mẫu khi tải thấp, tải thường và tải cao để xây dựng profile vận hành:

1. Thu p95/p99 latency, error ratio, event-loop lag, active connections, tỉ lệ channel không writable và queue wait cùng thời điểm.
2. Xác định vùng hoạt động bình thường, vùng có xu hướng tích tụ hàng đợi, điểm bắt đầu ảnh hưởng SLI và điểm hệ thống mất ổn định.
3. Thử tải tăng dần và tải đột biến trong môi trường cô lập; kiểm tra có retry storm, reconnect storm, OOM hoặc drop.
4. Đặt cảnh báo warning trước vùng có tác động; đặt page theo SLO/ảnh hưởng và mức cạn tài nguyên tức thời.
5. Ghi lại quyết định và điều chỉnh ngưỡng theo sự cố thực tế, kiến trúc mới và thay đổi traffic.

Nếu `EventLoop` đơn lẻ bị nghẽn mà CPU toàn máy chưa cao, autoscaling chỉ theo CPU trung bình có thể không kịp phản ứng. Xem cách phân bố connection/channel giữa các loop, có tác vụ dài trên loop hay không, và cách lập lịch công việc blocking lên executor chuyên biệt.

## 9. Thiết kế dashboard và payload cảnh báo

Dashboard trực vận hành nên đặt **trải nghiệm người dùng lên trước**, sau đó mới đến tín hiệu giúp tìm nguyên nhân:

| Hàng dashboard | Biểu đồ nên có | Mục đích |
| --- | --- | --- |
| 1. User impact | Success/error ratio, request volume, latency SLI, synthetic availability, disconnect bất thường | Xác định phạm vi và mức độ ảnh hưởng |
| 2. Netty runtime | Event-loop scheduling delay, callback duration, channel writability, active connections | Tìm bão hòa tại tầng network runtime |
| 3. Resource | CPU/thread CPU, direct memory, GC pause, executor/queue wait | Chẩn đoán CPU, bộ nhớ hoặc hàng đợi |
| 4. Network/dependency | TLS handshake, downstream latency, timeouts, network retransmit/drop | Phân biệt lỗi nội bộ và phụ thuộc |
| 5. Changes | Deploy timeline, release/build ID, cấu hình, rollout và traffic routing | Liên hệ bất thường với thay đổi gần đây |

Một thông báo cần đủ dữ kiện để hành động trong một lần mở:

```yaml
alert: GatewayHighErrorBudgetBurn
severity: page
service: gateway
environment: production
region: region-a
slo: "availability 99.9% / rolling 30d"
window: "1h AND 5m"
observed_burn_rate: "ví dụ 17x"
impact: "request server_error tăng; kiểm tra endpoint và tenant tier"
links:
  dashboard: "<đường dẫn dashboard thực tế>"
  runbook: "<đường dẫn runbook thực tế>"
  traces: "<truy vấn trace theo service/time window>"
action: "Xác định phạm vi; kiểm tra sự kiện deploy, EventLoop lag, writability, downstream"
```

Trường giá trị trong ví dụ cần được hệ thống cảnh báo điền theo dữ liệu thực tế, không viết cứng. Nếu alert gộp nhiều instance, nên hiển thị các instance/route có đóng góp lớn nhất, kèm số request lỗi và mẫu số để tránh đánh giá sai khi traffic thấp.

## 10. Runbook xử lý một cảnh báo theo ảnh hưởng người dùng

**Bước 1 — Xác nhận tác động.** Quan sát error ratio, latency SLI, synthetic check, tỉ lệ disconnect hoặc thời gian ACK của giao thức. Xác định sự cố đang diễn ra hay đã phục hồi, vùng nào và loại client nào bị ảnh hưởng.

**Bước 2 — Đặt sự cố vào bối cảnh tải.** So sánh request/connection rate hiện tại với baseline, số instance sẵn sàng, cân bằng traffic giữa instance và thay đổi trong vài phút trước đó (deploy, cấu hình, limit, sự cố downstream).

**Bước 3 — Tìm lớp nghẽn.**

- `EventLoop` lag cao: tìm handler chạy tác vụ dài hoặc chặn, GC pause, thread throttling và executor giao việc.
- Channel không writable tăng: so sánh inbound/outbound, lượng ghi tồn đọng, tốc độ client đọc, mạng và nhịp producer.
- Queue tăng nhưng lag thấp: kiểm tra worker pool, database/downstream latency, ngưỡng concurrency và rejected tasks.
- TLS fail/connection drop tăng: kiểm tra chứng thư/cấu hình, limits, file descriptors, LB và lỗi mạng.
- SLI xấu nhưng không có tín hiệu bão hòa: kiểm tra logic ứng dụng, bản triển khai, chất lượng dependency, timeout ở ingress và sai lệch trong instrumentation.

**Bước 4 — Giảm tác động trước khi tối ưu lâu dài.** Tùy nguyên nhân đã xác minh, có thể rollback bản triển khai lỗi, giới hạn lưu lượng, giảm tốc độ producer theo writability, bật cơ chế load shedding có kiểm soát, tăng năng lực xử lý hoặc cô lập dependency chậm. Dùng hàng đợi **có giới hạn**; không tiếp tục nhận vô hạn `ByteBuf` khi client đầu ra không kịp tiêu thụ.

**Bước 5 — Xác nhận phục hồi.** Error-budget burn hạ xuống, latency SLI hồi phục, queue ngừng tăng, writability trở về ổn định, không có lỗi phân bổ bộ nhớ và synthetic check thành công. Sau đó mới phân tích nguyên nhân gốc và điều chỉnh cảnh báo.

> **Cẩn trọng với backpressure:** `channel.config().setAutoRead(false)` có thể tạm ngưng việc tự động đọc thêm ở một channel; cần xác định lúc nào bật lại, xử lý dữ liệu đang chờ và bảo đảm phù hợp với protocol. Đây không phải biện pháp chữa mọi kiểu quá tải. Với HTTP/2, TCP và UDP, cơ chế flow control, buffer và semantics truyền dữ liệu khác nhau.

## 11. Tình huống minh họa: một gateway đang quá tải

Xét service gateway Netty xử lý HTTP/1.1 và WebSocket, có SLO availability 99,9% trong 30 ngày. Dữ liệu giả định trong 10 phút:

| Chỉ số | Bình thường | Trong sự cố |
| --- | ---: | ---: |
| Request/giây | 800 | 1.100 |
| Tỉ lệ `server_error` | 0,03% | 2,0% |
| p99 request latency | 120 ms | 1.200 ms |
| p99 `EventLoop` delay | 8 ms | 180 ms |
| Channel không writable | 1% | 28% |
| Queue nghiệp vụ | Dao động 5–30 | Tăng từ 200 đến 4.000 |
| WebSocket ACK p99 | 70 ms | 2.100 ms |

Tỉ lệ lỗi 2% ở SLO 99,9% tương đương \(0{,}02/0{,}001=20\times\) tốc độ tiêu hao ngân sách. Nếu tỉ lệ tăng duy trì qua cả cửa sổ 1h/5m của rule thì đủ điều kiện page theo mẫu 14,4×; số liệu “trong 10 phút” **chưa đủ để khẳng định cửa sổ 1h cũng vượt ngưỡng**, cần đọc metric lịch sử.

Triage nên đặt các giả thuyết cạnh nhau:

1. **Handler chặn `EventLoop`:** delay tăng trước khi lỗi tăng; thread dump cho thấy callback đang chờ I/O đồng bộ. Hướng xử lý: bỏ blocking khỏi loop, chuyển tác vụ sang executor được giới hạn.
2. **Client đầu ra chậm:** non-writable tăng trước khi ACK trễ; producer tiếp tục `writeAndFlush` nhiều dữ liệu. Hướng xử lý: tạm ngưng producer/giới hạn outbound theo writability, xác định client hay network gây nghẽn.
3. **Downstream không đáp ứng:** queue và timeout tăng nhưng `EventLoop` có thể bình thường. Hướng xử lý: giới hạn concurrency, timeout/circuit breaker hợp lý, phối hợp phục hồi dependency.

Thực tế có thể có nhiều nguyên nhân đồng thời. Cần sử dụng thời điểm bắt đầu, traces theo request, metrics từng instance và kết quả một hành động giảm tải để phân biệt; không kết luận chỉ từ bảng.

### 11.1. Trường hợp dễ bị bỏ sót: traffic giảm về gần 0

Nếu load balancer không thể mở kết nối tới gateway, counter request của app có thể không tăng nữa. Truy vấn error ratio thuần túy với mẫu số bằng 0 sẽ không phát hiện người dùng không vào được hệ thống. Cần bổ sung giám sát black-box/synthetic từ bên ngoài, điều kiện traffic rơi bất thường so với lịch sử và cảnh báo thiếu dữ liệu scrape. **Không có lỗi được ghi nhận** không tương đương **không có sự cố**.

### 11.2. Trường hợp warning sớm nhưng chưa cần page

Một cụm WebSocket ghi nhận 25% channel không writable trong 10 phút, song ACK latency và tỉ lệ thành công vẫn đạt SLO. Đây là cảnh báo năng lực cần xem ngay trong giờ làm việc, kiểm tra nhóm client chậm và xu hướng pending bytes. Nếu queue tăng liên tục hoặc sắp cạn direct memory, có thể nâng mức phản ứng dù SLO chưa xấu.

## 12. Vấn đề thực tế khi vận hành cảnh báo

### 12.1. Thiết lập độ ổn định của alert

- Dùng `for` để yêu cầu điều kiện kéo dài phù hợp, nhưng đừng trì hoãn những sự cố ngắt kết nối diện rộng cần phản ứng ngay.
- Giảm nhiễu bằng cách gom theo service/region/route đủ để thể hiện tác động; tránh phát hàng trăm page theo từng instance cho cùng một sự cố.
- Có **owner**, severity, nơi truy cập dashboard, runbook và hướng xử lý đầu tiên. Alert không có ai chịu trách nhiệm sẽ bị bỏ qua.
- Có cơ chế chống thiếu dữ liệu: `up`, missing series, synthetic probe và kiểm thử đường xuất metric.
- Đánh giá tình trạng `alert firing` sau deploy, canary và thay đổi topology; cập nhật rule khi label/metric đổi.

### 12.2. Chi phí quan sát và dữ liệu nhạy cảm

Quá nhiều metric hoặc label có cardinality cao sẽ tăng bộ nhớ và tải của hệ thống quan sát. Xuất bản metric qua công cụ bất đồng bộ/đệm cục bộ phù hợp; **không xuất logs, traces hoặc metrics bằng I/O chặn ngay trên `EventLoop`**. Nếu thu thập stack trace, payload TCP/HTTP hay thông tin TLS, che dữ liệu nhận dạng và bí mật (token, cookie, nội dung nhạy cảm). Đặt sampling và giới hạn dung lượng cho traces/logs.

### 12.3. Cần theo dõi sức khỏe hệ thống đo lường

Scrape lỗi, exporter nghẽn, đồng hồ sai, restart làm counter reset hoặc hết retention đều có thể làm dashboard lệch. `rate()` xử lý reset counter trong điều kiện thu thập thông thường, nhưng không khắc phục được dữ liệu bị mất hoàn toàn. Gắn timestamp, instance, version và kiểm tra chất lượng metric trước khi tự động ra quyết định.

## 13. Bài tập thực hành

**Bài tập 1 — Chọn SLI.** Với Netty HTTP gateway và một server WebSocket, hãy định nghĩa mỗi dịch vụ một SLI availability và một SLI latency. Nêu rõ numerator/denominator, ranh giới đo, cách tính timeout và nhóm user quan trọng.

**Bài tập 2 — Chọn ngưỡng.** Kết quả load test cho thấy khi non-writable channels vượt 15%, p99 ACK bắt đầu tăng; khi trên 30%, direct memory tăng liên tục. Hãy đề xuất warning, page, `for`, dashboard hỗ trợ và cách xác minh ngưỡng trên production. Giải thích trường hợp CPU tổng máy chủ vẫn thấp.

**Bài tập 3 — Tính burn rate.** Dịch vụ có SLO 99,95% availability, tỉ lệ lỗi quan sát 0,5%. Burn rate bằng bao nhiêu? Nếu mức lỗi tồn tại liên tục trong 1 giờ với lưu lượng đều, nó dùng khoảng bao nhiêu phần trăm ngân sách trong 30 ngày? Gợi ý: ngân sách lỗi 0,05%, burn = 0,5%/0,05%=10×; phần ngân sách ~\(10/720\approx1{,}39\%\).

**Bài tập 4 — Điều tra.** Sự cố A: error ratio tăng mạnh trong khi `EventLoop` lag thấp. Sự cố B: event-loop lag tăng và chỉ một số WebSocket client có ACK trễ. Với mỗi sự cố, đề xuất ba phép đo giúp khoanh vùng và một biện pháp giảm thiểu có điều kiện.

**Câu hỏi ôn tập**

1. Tại sao `EventLoop` lag là tín hiệu bão hòa nhưng không tự chứng minh người dùng đang bị ảnh hưởng?
2. `Channel.isWritable()` cung cấp thông tin gì và không cam kết điều gì?
3. Vì sao page dựa trên error-budget burn có thể hữu ích hơn chỉ page theo CPU > 80%?
4. Điều gì xảy ra với cảnh báo tỉ lệ lỗi nếu toàn bộ traffic không đi tới ứng dụng?
5. Làm sao để tránh làm nặng thêm `EventLoop` khi thu thập metrics/traces?

**Gợi ý đáp án:** (1) Lag đo việc loop chạy trễ; cần kết hợp success, latency, ACK, timeout để đánh giá ảnh hưởng. (2) Writability phản ánh trạng thái cho phép ghi thêm theo các giới hạn/cờ nội bộ, không xác nhận ứng dụng client đã nhận dữ liệu. (3) Burn gắn với chất lượng dịch vụ và ngân sách lỗi, còn CPU chỉ là một nguyên nhân tiềm năng. (4) Mẫu số biến mất, cần synthetic probes, cảnh báo thiếu traffic và scrape. (5) Thu thập nhẹ, gom/sampling, tránh I/O đồng bộ trong callback.

## 14. Tài liệu tham khảo và hướng học tiếp

- [Netty — Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html): semantics `isWritable()`, `bytesBeforeUnwritable()` và lifecycle channel.
- [Netty — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): ngưỡng high/low cho outbound buffer.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): tư duy error budget, burn rate và đa cửa sổ.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): thiết kế rule và thông báo có thể hành động.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): lựa chọn bucket, phân vị và tổng hợp latency.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): ngữ nghĩa và cách tổ chức telemetry dùng để truy vết request.

Một chương trình cảnh báo bền vững cho Netty bắt đầu từ **SLI người dùng**, bổ sung **saturation indicators để giải thích và dự báo**, rồi liên kết cả hai với SLO, runbook và phản hồi vận hành. Mục tiêu là phát hiện đúng lúc, cung cấp hành động cụ thể và xác minh được sự phục hồi từ đầu đến cuối.
