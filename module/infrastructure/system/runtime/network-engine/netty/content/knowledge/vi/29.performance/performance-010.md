# Lựa chọn transport bằng phép đo trên nền tảng triển khai

## Mục tiêu

Trong Netty, transport quyết định cách `Channel` và `EventLoop` sử dụng cơ chế I/O của hệ điều hành. Nó có thể ảnh hưởng tới chi phí CPU, thông lượng, khả năng phục vụ nhiều kết nối và độ trễ ở tải cao, nhưng không có transport nào mặc nhiên nhanh nhất trên mọi môi trường.

Sau bài học, bạn có thể phân biệt NIO, epoll và kqueue; thiết kế benchmark công bằng trên **chính nền tảng triển khai**; đo p99, thông lượng hữu ích, CPU, lỗi và backpressure; cuối cùng đưa ra lựa chọn có chứng cứ theo SLO và rủi ro vận hành.

Bối cảnh là một TCP gateway bất đồng bộ dùng Netty: `EventLoop` điều phối kết nối, `ChannelPipeline` chứa codec/handler, `ByteBuf` giữ dữ liệu và backpressure bảo vệ bộ nhớ. Cách đo tương tự có thể dùng cho UDP, nhưng không so sánh trực tiếp TCP với UDP vì ngữ nghĩa giao thức khác nhau.

## 1. Các lựa chọn transport và giới hạn nền tảng

| Transport | Nền tảng phù hợp | Các lớp Netty TCP tiêu biểu | Đặc điểm |
|---|---|---|---|
| **NIO** | Hệ điều hành có JDK/Netty hỗ trợ | `NioEventLoopGroup`, `NioServerSocketChannel`, `NioSocketChannel` | Dùng Java NIO `Selector`, baseline dễ triển khai và đa nền tảng. |
| **epoll native** | Linux và kiến trúc có native library tương thích | `EpollEventLoopGroup`, `EpollServerSocketChannel`, `EpollSocketChannel` | Dùng epoll của Linux; hiệu quả phụ thuộc workload, kernel và cách cấu hình. |
| **kqueue native** | macOS/BSD trong cấu hình Netty hỗ trợ | `KQueueEventLoopGroup`, `KQueueServerSocketChannel`, `KQueueSocketChannel` | Dùng kqueue; đo đối chứng với NIO trên cùng máy/OS. |

Một số dòng Netty còn có transport dựa trên **io_uring** qua module riêng. Trạng thái API và hỗ trợ của nó phụ thuộc phiên bản Netty, kernel và kiến trúc CPU. Chỉ thêm vào thí nghiệm nếu đã xác nhận tài liệu và native artifact của đúng phiên bản đang sử dụng.

**Transport không thay thế xử lý nghiệp vụ.** Ví dụ, handler gọi database đồng bộ trên `EventLoop` vẫn làm chậm cả NIO và epoll. Tương tự, TLS, codec, phân phối payload và reference counting của `ByteBuf` có thể chi phối toàn bộ phép đo. Cần xử lý nút thắt blocking và lỗi bộ nhớ trước khi quy hiệu năng cho transport.

Nền tảng đích gồm OS, kernel, CPU architecture, JDK, phiên bản Netty, native dependency, container image và CPU quota. Container Linux sử dụng kernel của host; không suy diễn kết quả của laptop macOS sang cluster Linux.

### Kiểm tra transport khả dụng

1. Chốt chính xác JDK/Netty version, artifact native và classifier phù hợp OS/CPU; bảo đảm các module Netty có phiên bản tương thích.
2. Kiểm tra `Epoll.isAvailable()` hoặc `KQueue.isAvailable()` tại startup; nếu lỗi, lấy nguyên nhân bằng `unavailabilityCause()`.
3. Trong **benchmark**, chọn epoll/kqueue mà không khả dụng thì **fail fast**. Fallback ngầm về NIO sẽ khiến lượt đo bị gắn sai nhãn.
4. Trong **production**, có thể fallback về NIO theo chính sách đã định, nhưng phải log và giám sát **transport thực chạy**.

Phải ghép đúng `EventLoopGroup` với `ServerSocketChannel` hoặc `SocketChannel` thuộc cùng transport. Không ghép `EpollEventLoopGroup` với `NioSocketChannel` rồi kỳ vọng kết quả hợp lệ.

### Ví dụ Java: tách transport khỏi pipeline TCP

Ví dụ sau là bộ chọn transport. Ứng dụng cần bổ sung phần `ServerBootstrap`, pipeline và handler nghiệp vụ của chính mình; dependency epoll/kqueue phải được khai báo đúng nền tảng trước khi biên dịch/chạy.

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.kqueue.KQueueSocketChannel;

import java.util.Locale;

public final class TransportSelection {
    public static final class Choice {
        public final EventLoopGroup boss;
        public final EventLoopGroup workers;
        public final Class<? extends ServerChannel> serverChannel;
        public final Class<? extends SocketChannel> clientChannel;

        Choice(EventLoopGroup boss, EventLoopGroup workers,
               Class<? extends ServerChannel> serverChannel,
               Class<? extends SocketChannel> clientChannel) {
            this.boss = boss;
            this.workers = workers;
            this.serverChannel = serverChannel;
            this.clientChannel = clientChannel;
        }

        public void shutdown() {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }

    public static Choice create(String requested, int ioThreads) {
        if (ioThreads < 1) {
            throw new IllegalArgumentException("ioThreads must be >= 1");
        }
        switch (requested.toLowerCase(Locale.ROOT)) {
            case "nio":
                return new Choice(
                    new NioEventLoopGroup(1),
                    new NioEventLoopGroup(ioThreads),
                    NioServerSocketChannel.class, NioSocketChannel.class);
            case "epoll":
                if (!Epoll.isAvailable()) {
                    throw new IllegalStateException(
                        "epoll unavailable", Epoll.unavailabilityCause());
                }
                return new Choice(
                    new EpollEventLoopGroup(1),
                    new EpollEventLoopGroup(ioThreads),
                    EpollServerSocketChannel.class, EpollSocketChannel.class);
            case "kqueue":
                if (!KQueue.isAvailable()) {
                    throw new IllegalStateException(
                        "kqueue unavailable", KQueue.unavailabilityCause());
                }
                return new Choice(
                    new KQueueEventLoopGroup(1),
                    new KQueueEventLoopGroup(ioThreads),
                    KQueueServerSocketChannel.class, KQueueSocketChannel.class);
            default:
                throw new IllegalArgumentException(
                    "Unknown transport: " + requested);
        }
    }
}
~~~

Một server có thể lấy lựa chọn từ cấu hình:

~~~java
String name = System.getProperty("transport", "nio");
int threads = Integer.parseInt(System.getProperty("ioThreads", "4"));
TransportSelection.Choice selected = TransportSelection.create(name, threads);
try {
    // new ServerBootstrap().group(selected.boss, selected.workers)
    //     .channel(selected.serverChannel)
    //     .childHandler(cungMotPipelineChoMoiTransport);
    // Bind, chạy kịch bản tải và chờ server đóng.
} finally {
    selected.shutdown();
}
~~~

Ví dụ cách chạy một ứng dụng benchmark **đã tích hợp** lựa chọn trên (đây là tên JAR minh họa, không phải một công cụ Netty được cung cấp sẵn):

~~~bash
java -Dtransport=nio   -DioThreads=4 -jar netty-benchmark-server.jar
java -Dtransport=epoll -DioThreads=4 -jar netty-benchmark-server.jar
~~~

Hai lượt phải chạy **lần lượt**, cùng cấu hình và trên cùng host Linux. Ở macOS/BSD có hỗ trợ kqueue, so kqueue với NIO **trên chính máy đó**. Không dùng kết quả epoll trên Linux so trực tiếp với kqueue trên macOS để kết luận nguyên nhân chênh lệch là do transport.

## 2. Định nghĩa workload và SLO trước khi thử

Giả sử gateway cần duy trì 20.000 kết nối TCP, nhận message 1 KiB và gửi response tương ứng; tại 30.000 request/s phải giữ p99 dưới 25 ms, timeout dưới 0,1%. Đây là **một** hồ sơ cụ thể, không đại diện cho mọi ứng dụng Netty.

Cần ghi trước: số kết nối hoạt động/nhàn rỗi, tần suất mở/đóng, phân phối kích thước bản tin, tỷ lệ đọc/ghi, nhịp request, có TLS hay không, mục tiêu p99/p99.9, mức lỗi chấp nhận được, CPU quota và giới hạn bộ nhớ/mạng.

| Hồ sơ tải | Thao tác tạo tải | Tín hiệu quan trọng |
|---|---|---|
| Nhiều kết nối nhàn rỗi | Mở rất nhiều kết nối, ít truyền message | Bộ nhớ/kết nối, chi phí wakeup, CPU nền |
| Message nhỏ, tốc độ cao | 128 B–2 KiB, nhiều kết nối gửi thường xuyên | CPU/response, syscall, p99/p99.9 |
| Payload lớn, ít kết nối | Streaming block lớn | Băng thông thực, copy/buffer, nghẽn NIC |
| Connection churn | Liên tục connect/close, TLS handshake nếu có | Accept, lỗi, timeout, thời gian kết nối |
| Tải vượt khả năng xử lý | Tăng offered load qua điểm bão hòa | Pending outbound, `isWritable()`, p99, lỗi, memory |

Nếu production bật TLS thì bài đo để chọn transport cũng phải bật TLS, với cùng cipher suite, phiên bản TLS, chính sách session resumption và pipeline. Một lượt chạy không TLS chỉ hữu ích để chẩn đoán chi phí I/O thuần, không thay thế kết quả sản xuất.

## 3. Đo throughput cùng tail latency và chi phí tài nguyên

Nếu chỉ chọn transport theo request/s cao nhất, ta có thể chọn nhầm cấu hình làm độ trễ p99 tăng mạnh khi hàng đợi đầy. **Cùng một mức offered load** cần đo đủ các tín hiệu:

| Chỉ số | Ý nghĩa và điều cần ghi |
|---|---|
| **Offered load** | Tốc độ client dự định gửi yêu cầu, tách biệt với số yêu cầu thật sự xử lý. |
| **Completed ops/s hoặc goodput** | Response thành công mỗi giây hoặc số byte payload hữu ích/giây; không đếm timeout như thành công. |
| **p50, p95, p99, p99.9** | Độ trễ end-to-end từ phía client, gồm thời gian chờ; giữ raw histogram và số mẫu. |
| **Timeout, error rate** | Reset, lỗi giao thức, response sai, timeout và connection failure. |
| **CPU và quota** | CPU process/container; chuẩn hóa theo số core/quota được cấp, theo dõi throttling, user/system time. |
| **GC/heap/direct memory** | Heap, direct buffer, GC pause, số connection; phát hiện rò rỉ `ByteBuf`. |
| **Backpressure** | Tỉ lệ thời gian `Channel.isWritable() == false`, pending outbound bytes và hàng đợi ứng dụng. |
| **Network/OS** | NIC utilization, retransmission, packet drop, socket errors, file descriptor, context switch. |

Đo latency từ phía client, tính từ **thời điểm request được lên lịch** tới khi nhận response hợp lệ nếu hệ thống có nhịp request độc lập. Mô hình closed-loop (chờ response rồi mới gửi request kế tiếp) tự giảm tải khi server chậm và dễ che lấp thời gian xếp hàng, hiện tượng gọi là **coordinated omission**. Có thể dùng bộ phát tải open-loop hoặc bộ đo có tính bù thời gian bị bỏ sót; luôn công bố cách phát tải và cách tính latency.

Nên xem ba đường **offered load → completed ops/s**, **offered load → p99**, **offered load → CPU** theo từng transport. Điểm quan trọng là mức tải bắt đầu bão hòa, p99 tăng vọt hoặc timeout xuất hiện; số đo tại lúc chưa bão hòa có thể không thể hiện hết khác biệt.

Một vài lưu ý giúp tránh kết luận sai:

- Nếu CPU, mạng hoặc socket của **load generator** bão hòa trước server, ta đang đo giới hạn của client.
- Nếu dùng một máy cho cả server và generator, chúng tranh CPU/cache/mạng; tốt hơn dùng máy phát tải riêng, xác minh đủ dư địa CPU và NIC.
- P99.9 cần lượng mẫu đủ lớn, nhãn rõ cửa sổ thời gian; percentile của vài trăm request không có ý nghĩa để kết luận SLO chặt.
- Khi tỉ lệ lỗi tăng, throughput thành công có thể giảm trong khi số attempt vẫn cao. Phải báo cả hai.

## 4. Thiết kế benchmark công bằng

### 4.1. Cố định mọi yếu tố khác transport

Trong một phép so sánh NIO–epoll hoặc NIO–kqueue, phải giữ nguyên OS/kernel, host/instance type, CPU architecture, container image, CPU quota/affinity, JVM heap/direct memory, JDK, Netty version, network topology, cấu hình socket và bộ phát tải.

Trong ứng dụng, cố định số `boss`/`worker EventLoop`, pipeline, handler, codec, allocator, `TCP_NODELAY`, socket buffer/backlog, `WriteBufferWaterMark`, chính sách flush, cách offload tác vụ blocking và cấu hình TLS. Cùng một bộ dữ liệu, trạng thái cache và dependency backend.

**Tách hai giai đoạn thử nghiệm:** trước hết cố định mọi tham số để đo riêng hiệu ứng transport; sau đó, nếu cần tối ưu, tuning từng ứng viên và báo cáo rõ cấu hình đã thay đổi. So NIO với 4 worker và epoll với 16 worker sẽ không cho biết transport nào là nguyên nhân.

### 4.2. Quy trình chạy có thể lặp lại

1. **Snapshot môi trường:** ghi OS/kernel, JDK, Netty, native artifact, số core/quota, memory, số worker, socket options, transport thực tế và commit/version ứng dụng. Kiểm tra không có workload nền bất thường.
2. **Preflight đường tải:** kiểm tra generator tạo đủ tốc độ, kết nối không rơi bất thường và băng thông mạng còn dư. Xác nhận kết quả response có kiểm tra dữ liệu, không chỉ đếm write thành công.
3. **Warm-up:** tạo kết nối, làm nóng class loading/JIT/codec và các cache liên quan; bỏ số liệu lúc khởi động khỏi phần thống kê chính.
4. **Sweep nhiều mức tải:** thử dưới mục tiêu, tại mục tiêu và tăng dần tới gần bão hòa. Giữ từng mức đủ lâu để ổn định, ví dụ 3–5 phút nếu workload cho phép.
5. **Lặp lại xen kẽ:** chạy vài lượt độc lập cho mỗi transport, thay đổi thứ tự giữa các lượt để hạn chế sai lệch do cache, nhiệt độ máy, workload nền hoặc biến động mạng.
6. **Lưu raw data và biến động:** so median của nhiều lượt và độ phân tán; kiểm tra lỗi, p99, memory, CPU và backpressure trước khi xếp hạng.

Mỗi hàng dữ liệu là **một lượt chạy**. Có thể dùng định dạng CSV như sau:

~~~text
run_id,os_kernel,jdk,netty_version,transport,io_threads,
connections,payload_bytes,offered_rps,completed_rps,
p99_ms,p999_ms,error_pct,cpu_cores,direct_mem_mb,
gc_pause_ms,retransmits,pending_outbound_bytes
~~~

Nếu một transport khác transport kia chỉ 1–2% nhưng dao động giữa các lượt là 5%, dữ liệu chưa chứng minh có ưu thế. Không xóa các lượt thất bại/timeout khỏi thống kê để làm đẹp đường p99.

### 4.3. Ví dụ phân tích số liệu (giả định)

Giả sử tiêu chí tại mức offered load **40.000 request/s** là p99 dưới 25 ms, lỗi dưới 0,1% và CPU dưới 75% quota. Bảng dưới là **số giả định minh họa cách quyết định**, không phải số benchmark thực của Netty:

| Transport trên cùng Linux host | Completed req/s | p99 | Lỗi | CPU/quota |
|---|---:|---:|---:|---:|
| NIO | 39.900 | 28 ms | 0,05% | 78% |
| epoll | 39.960 | 21 ms | 0,03% | 70% |

Nếu nhiều lần chạy xác nhận chênh lệch này, epoll đạt cả tiêu chí latency và CPU, còn NIO không đạt. Nhưng vẫn cần kiểm tra p99.9, độ dao động, memory và khi vượt tải. Nếu cả hai đều đáp ứng SLO và khác biệt nằm trong nhiễu đo, khả năng đa nền tảng và tính đơn giản của NIO có thể là lý do lựa chọn hợp lý.

Tuyệt đối không quy kết rằng epoll sẽ hơn NIO 7 ms trên các hệ thống khác; các số ở bảng này chỉ để tập đọc dữ liệu.

## 5. Khi kết quả bất thường: tìm nguyên nhân trước khi đổi transport

### p99 cao trong khi CPU server thấp

Xem hàng đợi ở load generator, network RTT, lock contention, GC pause, dependency backend, lịch flush và handler chặn `EventLoop`. CPU thấp không có nghĩa pipeline không nghẽn; một điểm tuần tự hóa hoặc thread đang chờ I/O đồng bộ vẫn làm request tích tụ.

### Thông lượng không tăng khi chuyển sang native

Kiểm tra CPU quota, TLS encryption, giới hạn NIC, serialized handler, database, pool kết nối và network retransmit. Khi phần lớn thời gian nằm ở logic nghiệp vụ hoặc phía network, tối ưu cơ chế dispatch I/O có thể không đủ lớn để nhìn thấy.

### epoll/kqueue không khả dụng trong container

Đọc `unavailabilityCause()` và kiểm tra phiên bản Netty/native, OS/architecture, artifact/classifier, runtime image và các giới hạn môi trường. Không vội quy lỗi cho kernel: một nguyên nhân thường gặp là thiếu hoặc không tương thích thư viện native. Lượt benchmark đó không hợp lệ; ghi rõ lỗi thay vì âm thầm đo bằng NIO.

### Direct memory hoặc pending outbound bytes tăng mãi

Kiểm tra ai sở hữu `ByteBuf` và có `release()` đúng lúc hay chưa. Handler dùng reference counting sai, giữ buffer sau release hoặc không tôn trọng `Channel.isWritable()` có thể tạo ra số throughput tốt ban đầu rồi cạn direct memory. Theo dõi watermark và kích thước hàng đợi ứng dụng; hạn chế nhận thêm dữ liệu hoặc giảm nhịp gửi khi backpressure xuất hiện.

### Kết quả NIO và native đảo chiều giữa các lượt

Xác thực transport thực chạy, log môi trường, CPU throttling, workload nền, retransmission, warm-up và tình trạng GC. Chạy theo thứ tự xen kẽ và so median/độ phân tán thay vì chỉ giữ lượt có điểm đẹp. Nếu chênh lệch nhỏ hơn biến động đo, ghi kết quả **chưa phân biệt được**.

## 6. Quyết định đưa vào production và cách kiểm chứng

Một quyết định chọn transport cần có bằng chứng ở các nhóm dưới đây:

| Câu hỏi | Bằng chứng cần lưu |
|---|---|
| Có chạy đúng trên nền tảng đích? | OS/kernel, architecture, JDK/Netty, native dependency, kết quả `isAvailable()` |
| Workload có đại diện? | Kết nối, payload, request rate, TLS, tỷ lệ đọc/ghi, connection churn |
| Có đạt SLO? | p99/p99.9, completed ops/s, error/timeout ở mức mục tiêu và gần bão hòa |
| Có tiết kiệm tài nguyên? | CPU/core được cấp, direct memory, GC, pending bytes, network utilization |
| Chênh lệch có đáng tin? | Số lượt lặp lại, độ phân tán, raw data, cấu hình và kịch bản tái lập |
| Có vận hành/rollback được? | Transport thực chạy được log/metric, canary, fallback NIO và cảnh báo lỗi native |

Sau khi chọn, thử trên môi trường tương đương production, xác minh native startup, canary một phần lưu lượng rồi so p99, error, CPU và memory với baseline. Chỉ tăng lưu lượng khi kết quả thực tế phù hợp kịch bản đo. Nếu thay đổi lớn về kernel, OS, CPU quota, Netty/JDK, TLS hoặc hồ sơ tải, hãy chạy lại các kịch bản quyết định.

Trong hệ thống đa nền tảng, một cấu hình thực tế là để NIO làm baseline, bật epoll trên Linux hoặc kqueue ở nền tảng tương thích sau khi đã chứng minh lợi ích. Fallback chỉ hữu ích khi được test và được quan sát rõ: metric phải ghi **transport đã nạp**, không chỉ giá trị yêu cầu trên command line.

## 7. Các sai lầm dễ làm sai kết luận

- So epoll trên Linux với kqueue hoặc NIO trên máy khác OS/phần cứng rồi gán mọi chênh lệch cho transport.
- Thay đồng thời transport, số worker, codec, socket buffers hoặc TLS, khiến kết quả không thể quy nguyên nhân.
- Dùng duy nhất throughput tối đa hoặc mean latency mà không đo p99/p99.9, timeout, retry và overload.
- Để load generator, mạng hoặc hệ thống phụ thuộc bão hòa trước server nhưng không phát hiện.
- Đo kiểu closed-loop và bỏ qua coordinated omission, làm độ trễ đuôi trông thấp hơn thực tế.
- Dùng số liệu không TLS cho dịch vụ chạy TLS hoặc quên kiểm tra connection churn/handshake.
- Cho rằng có class epoll/kqueue là chắc chắn native library đã load thành công trong image.
- Đo CPU theo toàn bộ host trong khi container bị giới hạn quota; không nhìn thấy throttling.
- Bỏ qua handler chặn event loop, rò rỉ `ByteBuf` và cơ chế backpressure.
- Coi chênh lệch ở một lượt chạy là kết luận vĩnh viễn, bất kể phiên bản và workload thay đổi.

## 8. Bài thực hành: lựa chọn cho gateway Netty

**Yêu cầu:** Gateway TCP triển khai trên Linux, có TLS, giữ 10.000 kết nối đồng thời, message 512 B, cần đạt **25.000 response/s**, **p99 dưới 20 ms**, timeout dưới 0,1% và CPU không vượt 80% quota.

1. Chuẩn bị cùng image/JDK/Netty/pipeline/TLS, chọn hai cấu hình NIO và epoll với cùng số `EventLoop` và socket options.
2. Tại startup, ghi transport thực chạy và kiểm tra `Epoll.isAvailable()`. Nếu epoll không khả dụng, ghi nguyên nhân; không thay thế lượt đó bằng fallback NIO.
3. Dùng bộ phát tải ở máy riêng; thử lần lượt 10k, 20k, 25k, 30k offered request/s với cùng số kết nối và phân phối message.
4. Warm-up, đo steady state và lặp lại nhiều lượt xen kẽ NIO/epoll; lưu mỗi lượt thành một hàng CSV theo mẫu mục 4.
5. Vẽ đường completed ops/s, p99 và CPU theo offered load; đánh dấu lúc timeout/backpressure tăng và lúc SLO bị vi phạm.
6. Viết một quyết định ngắn nêu transport đáp ứng SLO, độ chắc chắn của kết quả, các rủi ro native và cách rollback về NIO.

**Tự đánh giá:** Bạn đã kiểm soát biến số? Phân biệt offered load với throughput thành công? Xác nhận generator không nghẽn? Theo dõi tail latency và lỗi khi vượt tải? Lặp lại đủ để phân biệt tín hiệu với nhiễu? Nếu chưa, kết luận phù hợp là **cần thêm số liệu**, không phải chọn theo cảm giác.

## 9. Tài liệu tham khảo

- Netty API Javadoc: `io.netty.channel.nio.NioEventLoopGroup`, `io.netty.channel.epoll.Epoll`, `io.netty.channel.kqueue.KQueue`, `ServerBootstrap` và các loại `SocketChannel`.
- Tài liệu Netty về **native transports**, artifact/classifier theo OS và quản lý **ByteBuf reference counting**.
- Java NIO `java.nio.channels.Selector`; tài liệu hệ điều hành về **epoll** (Linux) và **kqueue** (BSD/macOS).
- Tài liệu về benchmarking độ trễ tail, **coordinated omission** và kiểm thử tải với offered rate độc lập.

## Ghi nhớ

**Chọn transport bằng số đo trên môi trường sẽ triển khai.** NIO là baseline dễ mang sang nhiều OS; epoll/kqueue là ứng viên native có thể có lợi ở những mẫu tải cụ thể. Chỉ chấp nhận độ phức tạp native khi dữ liệu lặp lại cho thấy lợi ích đủ lớn về SLO hoặc chi phí, trong khi lỗi, backpressure và khả năng vận hành vẫn được kiểm soát.
