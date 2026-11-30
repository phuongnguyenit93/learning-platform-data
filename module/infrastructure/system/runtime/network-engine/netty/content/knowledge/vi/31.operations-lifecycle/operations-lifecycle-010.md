# Giới hạn CPU, RAM và socket khi chạy trong container

Một ứng dụng Netty có thể xử lý hàng nghìn kết nối đồng thời, nhưng khả năng đó luôn bị giới hạn bởi tài nguyên mà container được cấp. Khi CPU bị throttling, EventLoop xử lý chậm và độ trễ tăng. Khi bộ nhớ vượt giới hạn cgroup, kernel có thể kết thúc JVM dù heap chưa đầy. Khi hết file descriptor hoặc cổng nguồn, ứng dụng không thể mở thêm kết nối dù máy chủ vẫn còn CPU và RAM.

Bài học này hướng dẫn cách đọc giới hạn tài nguyên của container, lập ngân sách cho JVM và Netty, cấu hình số EventLoop và socket phù hợp, rồi chẩn đoán sự cố trong môi trường Docker hoặc Kubernetes. Các ví dụ tập trung vào ứng dụng TCP client/server; những nguyên tắc về CPU, bộ nhớ và file descriptor cũng áp dụng cho UDP.

## 1. Nhìn tài nguyên theo ba lớp

Khi vận hành Netty trong container, cần phân biệt ba lớp có liên quan:

| Lớp | Tài nguyên cần theo dõi | Khi cạn tài nguyên |
|---|---|---|
| JVM và Netty | CPU mà JVM nhìn thấy, heap, direct buffer, thread, hàng đợi tác vụ | EventLoop chậm, cấp phát thất bại, `OutOfMemoryError`, độ trễ tăng |
| Container và cgroup | CPU quota, memory limit, số process/thread nếu có giới hạn | CPU bị throttling hoặc container bị OOM kill |
| Kernel và network namespace | File descriptor, socket buffer, hàng đợi TCP, cổng nguồn | Không mở được socket, kết nối bị từ chối hoặc gói tin bị rơi |

Các lớp này không có cùng một cách tính. `-Xmx` chỉ đặt trần heap Java; nó không phải giới hạn tổng RAM của container. Số CPU mà `Runtime.availableProcessors()` trả về cũng cần được kiểm chứng với giới hạn CPU thực tế. Tương tự, số kết nối ứng dụng mong muốn phải thấp hơn giới hạn file descriptor và phải tính đến các socket cùng tài nguyên phụ trợ khác.

Một quy trình vận hành tốt bắt đầu bằng việc đọc giới hạn từ container đang chạy, sau đó cấu hình JVM/Netty theo các giới hạn đó và cuối cùng quan sát số liệu khi tải tăng.

## 2. Giới hạn CPU và cách chọn EventLoop

### 2.1 CPU request, CPU limit và throttling

Trong Kubernetes, `resources.requests.cpu` giúp scheduler quyết định nơi đặt Pod và là cơ sở cho phân bổ CPU tương đối. `resources.limits.cpu` đặt giới hạn sử dụng CPU. Trong Docker, `--cpus` thường được chuyển thành quota và period của CFS. Vì vậy, container có thể nhìn thấy nhiều CPU trên host nhưng chỉ được dùng một phần thời gian CPU.

Với cgroup v2, các tệp thường gặp ở `/sys/fs/cgroup` gồm:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
```

`cpu.max` có dạng `quota period`, tính bằng micro giây. Ví dụ:

```text
200000 100000
```

Quota 200.000 micro giây trong period 100.000 micro giây tương đương tối đa khoảng hai CPU. Giá trị `max 100000` biểu thị không đặt quota ở cấp cgroup đó. `cpu.stat` có các bộ đếm như `nr_throttled` và `throttled_usec`; nếu các bộ đếm này tăng nhanh trong lúc tải cao, container đang bị giới hạn thời gian CPU.

Ở cgroup v1, các tệp tương ứng thường là `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpu.stat`. Đường dẫn mount thực tế có thể khác tùy runtime và cấu hình namespace, vì vậy hãy xác định mount cgroup của container trước khi kết luận rằng một tệp không tồn tại.

CPU throttling thường biểu hiện bằng latency tăng theo đợt, throughput không tăng dù thêm request, và thời gian xử lý callback trong EventLoop kéo dài. Một máy chủ vẫn có thể báo CPU tổng thể thấp nếu quan sát ở host, trong khi riêng container đã dùng hết quota được cấp.

### 2.2 Chọn số EventLoop theo quota và loại công việc

Netty dùng EventLoop để xử lý I/O và các callback gắn với Channel. Một EventLoop thường phục vụ nhiều Channel; không cần tạo một thread cho mỗi kết nối. Tuy nhiên, một callback chạy lâu sẽ giữ EventLoop và làm chậm các Channel khác đang được phục vụ bởi thread đó.

Netty có thể chọn số thread mặc định dựa trên số processor JVM nhìn thấy và thuộc tính hệ thống của phiên bản đang dùng. Không nên mặc định rằng con số đó đã khớp với CPU quota. Hãy kiểm tra JDK có hỗ trợ nhận biết cgroup, xác minh `Runtime.getRuntime().availableProcessors()` bên trong chính container, rồi cấu hình rõ ràng khi cần. Với JDK hỗ trợ, `-XX:ActiveProcessorCount=N` có thể dùng để điều chỉnh số processor JVM nhìn thấy; chỉ đặt giá trị này khi đã đối chiếu với quota triển khai.

Ví dụ cấu hình số thread I/O qua thuộc tính ứng dụng:

```java
int ioThreads = Integer.getInteger(
    "app.netty.io-threads",
    Math.max(1, Runtime.getRuntime().availableProcessors())
);

EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup(ioThreads);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class);
```

Có thể truyền `-Dapp.netty.io-threads=2` khi chạy ứng dụng để đặt cấu hình theo môi trường. Con số trong ví dụ chỉ minh họa cách cấu hình; số EventLoop phù hợp phải được xác định bằng thử tải với quota, số kết nối và mức độ xử lý CPU thực tế.

Các nguyên tắc lựa chọn:

- Với tác vụ I/O chủ yếu, một EventLoop có thể quản lý nhiều kết nối. Tăng số thread không tự động làm throughput tăng nếu CPU quota đã bão hòa.
- Với callback tiêu tốn CPU, thêm EventLoop có thể làm tăng tranh chấp CPU và throttling. Hãy đo thời gian callback và cân nhắc chuyển phần tính toán sang executor riêng có kích thước hữu hạn.
- Không thực hiện truy vấn đồng bộ, chờ khóa lâu, đọc/ghi file đồng bộ hoặc gọi dịch vụ từ xa theo kiểu blocking trên EventLoop.
- Giữ hàng đợi của executor ở mức hữu hạn. Một pool lớn với hàng đợi không giới hạn có thể biến tình trạng quá tải CPU thành tăng RAM và latency.

Ví dụ, một handler cần chạy công việc blocking hoặc tính toán nặng có thể được gắn với `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

pipeline.addLast(businessGroup, new BusinessHandler());
```

Kích thước pool và hàng đợi cần được giới hạn theo tải, đồng thời phải đóng group khi ứng dụng dừng. Việc chuyển handler sang executor khác cũng cần xem xét thứ tự xử lý và thread-safety của trạng thái mà handler chia sẻ.

## 3. Lập ngân sách RAM cho JVM và Netty

### 3.1 Memory limit của container khác với heap

Container bị giới hạn tổng bộ nhớ bởi cgroup. JVM có thể sử dụng nhiều vùng ngoài heap, còn kernel có thể tính một phần bộ nhớ socket vào ngân sách memory của cgroup. Do đó, container có thể bị OOM kill trong khi heap vẫn còn dung lượng.

Với cgroup v2, kiểm tra:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

`memory.max` là giới hạn, `memory.current` là mức sử dụng hiện tại. `memory.events` ghi nhận các sự kiện như `oom` và `oom_kill`. `memory.stat` phân rã bộ nhớ theo loại; trên kernel hỗ trợ, trường `sock` giúp quan sát bộ nhớ socket được tính vào cgroup. Với cgroup v1, các tên thường gặp là `memory.limit_in_bytes`, `memory.usage_in_bytes` và `memory.failcnt`.

Khi container bị kết thúc bởi OOM killer, log của JVM có thể không có `OutOfMemoryError` vì tiến trình bị kernel kết thúc trước khi JVM xử lý được lỗi cấp phát. Hãy đối chiếu trạng thái container, sự kiện cgroup và log nền tảng triển khai.

### 3.2 Những thành phần phải đưa vào ngân sách

Ngân sách bộ nhớ cần tính ít nhất các thành phần sau:

| Thành phần | Nguồn sử dụng | Cách theo dõi hoặc kiểm soát |
|---|---|---|
| Java heap | Object, collection, trạng thái phiên và dữ liệu ứng dụng | `-Xms`, `-Xmx`, heap metrics, GC logs |
| Direct buffer | `ByteBuffer` trực tiếp và các đường cấp phát buffer ngoài heap | Direct memory metrics, `BufferPoolMXBean`, giới hạn JVM phù hợp |
| Netty `ByteBuf` | Buffer heap hoặc direct do allocator của Netty quản lý | `PooledByteBufAllocator` metrics, cấu hình allocator, leak detection khi debug |
| Metaspace và code cache | Metadata class, mã JIT | JVM memory metrics, các cờ giới hạn khi có cơ sở |
| Thread stack | Stack của EventLoop, executor và các thread JVM khác | Số thread, `-Xss`, thread dump |
| Native memory | JNI, TLS/OpenSSL, thư viện native và cấu trúc nội bộ JVM | Native memory tracking nếu được bật, RSS và công cụ hệ điều hành |
| Socket buffer | Bộ đệm gửi/nhận TCP hoặc UDP trong kernel | Socket metrics, `ss`, `memory.stat` nếu có |

`-Xmx` chỉ giới hạn heap. `-XX:MaxDirectMemorySize` áp dụng cho cơ chế direct buffer của JVM; đường cấp phát direct memory của Netty còn phụ thuộc phiên bản Netty và khả năng native/Unsafe của nền tảng. Vì vậy, không được xem một cờ JVM đơn lẻ là trần RSS của toàn bộ ứng dụng. Hãy theo dõi allocator của Netty và xác nhận giới hạn thực tế bằng thử tải trong đúng image triển khai.

Netty thường dùng pooled allocator để tái sử dụng buffer. Bộ nhớ đã được pool giữ lại có thể không giảm ngay khi lưu lượng giảm; điều đó tự nó chưa chứng minh có rò rỉ. Hãy phân biệt bộ nhớ pool đang giữ để tái sử dụng với buffer bị giữ tham chiếu ngoài ý muốn. Nếu `ByteBuf` không được giải phóng đúng vòng đời, direct memory có thể tăng dần và gây áp lực lên container.

### 3.3 Chọn heap và direct memory có dự phòng

Không đặt `-Xmx` bằng toàn bộ memory limit. Hãy dành chỗ cho direct buffer, metaspace, code cache, thread stack, native library, socket buffer và khoảng dự phòng cho biến động tải.

Ví dụ minh họa với container có memory limit 1 GiB:

| Khoản ngân sách | Mức dự kiến ban đầu |
|---|---:|
| Java heap tối đa | 384 MiB |
| Direct buffer dự kiến | 128 MiB |
| Phần còn lại | 512 MiB |

512 MiB còn lại phải đủ cho metaspace, code cache, thread stack, native memory, socket buffer và headroom. Đây không phải cấu hình mặc định cho mọi ứng dụng; cần điều chỉnh dựa trên số liệu RSS, allocator, số kết nối và GC trong thử tải. Nếu workload có nhiều kết nối hoặc payload lớn, socket buffer và direct `ByteBuf` có thể chiếm phần đáng kể.

Một bộ cờ minh họa cho môi trường đã đo đạc có thể là:

```bash
java \
  -Xms384m -Xmx384m \
  -XX:MaxDirectMemorySize=128m \
  -Xss512k \
  -Dapp.netty.io-threads=2 \
  -jar application.jar
```

Các giá trị phải được kiểm chứng trên đúng JDK, Netty và hệ điều hành. Giảm `-Xss` quá mức có thể gây `StackOverflowError`; tăng số thread làm tăng tổng stack memory. Chỉ điều chỉnh sau khi đo số thread và nhu cầu stack của ứng dụng.

### 3.4 Kiểm soát buffer và áp lực ngược

Dung lượng bộ nhớ của một kết nối không chỉ là kích thước payload đang xử lý. Nó còn có thể gồm buffer nhận, buffer gửi, frame đang chờ giải mã, dữ liệu đang nằm trong hàng đợi ứng dụng và các object liên quan. Nếu cho phép hàng đợi tăng vô hạn, một đợt chậm ở phía downstream có thể làm bộ nhớ tăng theo số kết nối.

Đặt giới hạn kích thước frame khi decode, giới hạn số request đang chờ trên mỗi kết nối và giới hạn hàng đợi công việc. Với ghi dữ liệu, dùng write buffer watermark để phát hiện Channel đang bị dồn dữ liệu:

```java
WriteBufferWaterMark waterMark =
    new WriteBufferWaterMark(32 * 1024, 64 * 1024);

ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
```

Giá trị low/high watermark cần phù hợp với kích thước message và số kết nối. Khi `channel.isWritable()` trả về `false`, ứng dụng cần giảm hoặc tạm dừng việc phát sinh thêm dữ liệu; có thể tiếp tục khi nhận `channelWritabilityChanged` và Channel trở lại trạng thái writable. Watermark không tự giới hạn mọi hàng đợi do ứng dụng tạo ra, vì vậy vẫn phải có giới hạn ở tầng business.

Với TCP, áp lực ngược có thể truyền về phía gửi thông qua việc tạm dừng đọc hoặc điều tiết tốc độ ghi. Với UDP, không có cơ chế điều khiển luồng đầu cuối tương đương TCP; ứng dụng cần giới hạn tốc độ, kích thước datagram và có chiến lược xử lý khi receiver không theo kịp.

## 4. File descriptor và giới hạn socket

### 4.1 Mỗi kết nối tiêu thụ file descriptor

Trên Linux, socket là một file descriptor. Một server TCP cần descriptor cho socket lắng nghe và thường cần một descriptor cho mỗi kết nối được chấp nhận. Client cũng dùng descriptor cho từng kết nối outbound. Tiến trình còn cần descriptor cho log, file cấu hình, metrics, DNS hoặc các tài nguyên khác.

Giới hạn quan trọng ở cấp tiến trình là `RLIMIT_NOFILE`, thường được quan sát bằng:

```bash
cat /proc/1/limits
ls /proc/1/fd | wc -l
```

Thay `1` bằng PID của JVM nếu JVM không chạy với PID 1. Trên hệ thống có `lsof`, có thể dùng `lsof -p <PID>` để phân loại descriptor. Không dựa riêng vào `ulimit -n` của một shell khác: cần kiểm tra giới hạn của chính tiến trình Java.

Hãy lập ngân sách kết nối theo giới hạn descriptor:

```text
FD cần thiết = socket lắng nghe
            + kết nối TCP/UDP đang mở
            + kết nối outbound
            + file và descriptor phụ trợ
            + phần dự phòng vận hành
```

Ví dụ, nếu đặt `nofile` là 8192 thì không nên thiết kế ứng dụng để luôn giữ đủ 8192 socket. Cần chừa chỗ cho log, metrics, DNS, kết nối quản trị và các biến động ngắn hạn. Nếu ứng dụng có cả server lẫn client, phải cộng số socket của cả hai phía.

Trong Docker, giới hạn có thể được cấu hình khi tạo container:

```bash
docker run \
  --cpus=2 \
  --memory=1g \
  --ulimit nofile=8192:8192 \
  my-netty-service:latest
```

Giá trị trên chỉ là ví dụ. Runtime, chính sách triển khai và giới hạn của host có thể ảnh hưởng đến giá trị thực tế; hãy đọc `/proc/<PID>/limits` sau khi container khởi động.

### 4.2 Cổng nguồn và kết nối outbound

Khi mở kết nối TCP outbound, kernel chọn một cổng nguồn tạm thời nếu ứng dụng không bind cổng cụ thể. Dải cổng này có thể xem bằng:

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
```

Với nhiều kết nối đồng thời đến cùng một đích, số cổng nguồn khả dụng, địa chỉ IP nguồn và cách NAT ánh xạ kết nối có thể trở thành giới hạn. Các kết nối ở trạng thái `TIME_WAIT` cũng có thể làm tăng áp lực lên việc tái sử dụng tuple kết nối. Đây là một nguyên nhân khiến client không mở thêm kết nối được dù số FD chưa chạm giới hạn.

Các biện pháp ở tầng ứng dụng thường hiệu quả hơn việc tùy tiện thay đổi sysctl:

- Tái sử dụng kết nối và dùng connection pool có giới hạn.
- Đặt timeout kết nối, timeout request và chính sách đóng kết nối rõ ràng.
- Tránh tạo rồi đóng liên tục số lượng lớn kết nối ngắn đến cùng một endpoint.
- Giới hạn số kết nối đồng thời và tốc độ tạo kết nối mới.
- Kiểm tra giới hạn NAT hoặc conntrack ở hạ tầng khi client chạy sau NAT.

Không thay đổi các tham số TCP toàn host như `tcp_tw_reuse` theo một hướng dẫn chung mà chưa hiểu kernel, network namespace và yêu cầu tương thích của hệ thống.

### 4.3 Backlog và socket buffer

`SO_BACKLOG` quy định độ dài hàng đợi kết nối đã hoàn tất handshake đang chờ ứng dụng `accept`. Giá trị hiệu lực còn chịu giới hạn của `net.core.somaxconn`. Hàng đợi SYN có cơ chế và tham số riêng, chẳng hạn `net.ipv4.tcp_max_syn_backlog`. Backlog lớn giúp hấp thụ burst ngắn; nó không làm tăng khả năng xử lý lâu dài của EventLoop và không phải giới hạn số kết nối đang hoạt động.

Ví dụ cấu hình server:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .option(ChannelOption.SO_BACKLOG, 256)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_RCVBUF, 64 * 1024)
    .childOption(ChannelOption.SO_SNDBUF, 64 * 1024);
```

Các socket option phải được chọn theo workload. Kích thước `SO_RCVBUF` và `SO_SNDBUF` còn chịu ảnh hưởng của kernel và cơ chế autotuning; giá trị ứng dụng yêu cầu không nhất thiết bằng giá trị kernel thực tế. Tăng buffer có thể giúp throughput ở một số đường truyền nhưng cũng làm tăng lượng RAM tiềm năng trên mỗi socket. Với hàng nghìn kết nối, chỉ tăng buffer thêm vài chục KiB trên mỗi kết nối cũng có thể tạo ra mức tiêu thụ bộ nhớ đáng kể.

Đối với UDP, `SO_RCVBUF` ảnh hưởng đến lượng datagram có thể đợi ứng dụng đọc. Nếu EventLoop xử lý chậm, receive queue có thể đầy và datagram bị rơi. Cần theo dõi số packet drop, tốc độ đọc và năng lực xử lý của handler.

## 5. Đưa giới hạn vào cấu hình triển khai

Ví dụ Kubernetes khai báo request và limit:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: netty-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: netty-service
  template:
    metadata:
      labels:
        app: netty-service
    spec:
      containers:
        - name: app
          image: my-netty-service:latest
          resources:
            requests:
              cpu: "1"
              memory: "768Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Xms384m -Xmx384m -XX:MaxDirectMemorySize=128m -Dapp.netty.io-threads=2"
```

Đây là manifest minh họa cách liên kết giới hạn container với cấu hình JVM. Cần điều chỉnh request/limit theo tải đo được và chính sách cluster. CPU request không phải cam kết rằng container luôn nhận đúng lượng CPU đó tại mọi thời điểm; CPU limit mới là giới hạn quota. Memory limit là ranh giới quan trọng vì vượt quá có thể khiến container bị OOM kill.

Không nên tăng memory limit hoặc CPU limit chỉ để che một hàng đợi không giới hạn, rò rỉ `ByteBuf`, hoặc callback blocking. Trước khi tăng tài nguyên, hãy xác định thành phần nào đang tiêu thụ tài nguyên và liệu mức tiêu thụ đó có tăng theo số kết nối hay theo thời gian.

## 6. Quan sát và chẩn đoán trong container

Các lệnh sau giúp đối chiếu cấu hình với trạng thái thực tế. Tùy image, một số công cụ như `ss`, `ps`, `lsof` hoặc `top` có thể không được cài; khi đó lấy số liệu từ node hoặc công cụ quan sát của nền tảng.

| Câu hỏi | Lệnh hoặc chỉ số | Cách diễn giải |
|---|---|---|
| Container có quota CPU bao nhiêu? | `cat /sys/fs/cgroup/cpu.max` | Đọc quota/period của cgroup v2 |
| Có bị throttling không? | `cat /sys/fs/cgroup/cpu.stat` | Theo dõi `nr_throttled`, `throttled_usec` qua thời gian |
| Dùng bao nhiêu RAM? | `cat /sys/fs/cgroup/memory.current` | So sánh với `memory.max` |
| Có sự kiện OOM không? | `cat /sys/fs/cgroup/memory.events` | Kiểm tra `oom` và `oom_kill` |
| Có bao nhiêu socket? | `ss -s` | Xem tổng quan trạng thái socket |
| Có nhiều kết nối TIME_WAIT không? | `ss -tan state time-wait` | Tìm áp lực do vòng đời kết nối outbound |
| Có bao nhiêu FD? | `ls /proc/<PID>/fd | wc -l` | So sánh với `Max open files` của tiến trình |
| Kernel có thống kê socket không? | `cat /proc/net/sockstat` | Quan sát socket và bộ nhớ liên quan theo giao thức |

Với container dùng cgroup v2, có thể xem thêm `memory.stat` để tìm trường `sock`. Trên Kubernetes, đối chiếu số liệu trong container với trạng thái Pod và sự kiện từ node. Trên Docker, `docker stats` hữu ích để quan sát tổng quan nhưng không thay thế việc đọc cgroup và số liệu JVM.

### Tình huống A: latency tăng và CPU throttling tăng

1. Đọc `cpu.max` để xác nhận quota.
2. Lấy hai mẫu `cpu.stat` cách nhau một khoảng thời gian trong lúc tải đang tăng; so sánh tốc độ tăng của `nr_throttled` và `throttled_usec`.
3. Kiểm tra số EventLoop, số executor thread và thời gian callback. Xác định có handler blocking hoặc tính toán nặng trên EventLoop hay không.
4. Thử tải với quota và số EventLoop được kiểm soát. Chỉ tăng CPU hoặc thay đổi thread count khi số liệu cho thấy CPU là nút thắt.

### Tình huống B: container bị OOM kill dù heap chưa đầy

1. Kiểm tra `memory.events`, `memory.current` và giới hạn `memory.max`.
2. Đối chiếu heap, direct buffer, allocator metrics, số thread và RSS của JVM.
3. Kiểm tra số kết nối, kích thước socket buffer, hàng đợi ghi và số `ByteBuf` đang được giữ.
4. Nếu memory tăng theo thời gian, kiểm tra vòng đời `ByteBuf` và các hàng đợi ứng dụng. Nếu memory tăng theo số kết nối, đo chi phí bộ nhớ trên mỗi kết nối và giới hạn số kết nối.
5. Điều chỉnh ngân sách heap/direct/native hoặc memory limit dựa trên kết quả đo, rồi thử tải lại với thời gian đủ dài để quan sát xu hướng.

### Tình huống C: không mở được kết nối mới

1. Đọc `/proc/<PID>/limits` và đếm `/proc/<PID>/fd` để kiểm tra `nofile`.
2. Dùng `ss -s`, `ss -tan` và `/proc/net/sockstat` để xem số socket cùng trạng thái kết nối.
3. Với client outbound, kiểm tra dải `ip_local_port_range`, số `TIME_WAIT`, địa chỉ nguồn và giới hạn NAT/conntrack.
4. Với server, kiểm tra backlog, `somaxconn`, hàng đợi SYN và tốc độ `accept`.
5. Sửa nguyên nhân ở tầng ứng dụng như connection pool không giới hạn, tạo kết nối quá nhanh hoặc không đóng Channel đúng lúc; sau đó xác minh giới hạn descriptor và cổng nguồn còn đủ headroom.

## 7. Quy trình đặt giới hạn trước khi phát hành

1. **Đo tải mục tiêu:** xác định kết nối đồng thời, tốc độ mở kết nối, throughput, kích thước message, tỷ lệ đọc/ghi và latency mục tiêu.
2. **Đọc giới hạn container:** ghi lại CPU quota, memory limit, `nofile`, cổng nguồn và các giới hạn socket liên quan.
3. **Đặt ngân sách JVM:** chọn heap có dự phòng cho direct memory, native memory, thread stack và socket buffer; kiểm tra JVM nhận biết CPU container.
4. **Cấu hình Netty:** chọn số EventLoop, executor hữu hạn, allocator phù hợp, frame limit, write watermark và giới hạn kết nối.
5. **Thử tải và thử quá tải:** tăng tải theo từng bước, quan sát throttling, RSS, allocator metrics, FD, socket state, queue depth và latency.
6. **Kiểm tra khi giảm tải và khởi động lại:** xác nhận hàng đợi được giải phóng, kết nối được đóng, bộ nhớ pool ổn định và ứng dụng phục hồi sau khi container được tạo lại.
7. **Đặt cảnh báo:** cảnh báo sớm khi CPU throttling, memory usage, FD usage, số kết nối hoặc queue depth tiến gần ngưỡng đã xác định.

Các ngưỡng cảnh báo cần dựa trên headroom và đặc điểm tải của dịch vụ. Không dùng một tỷ lệ phần trăm cố định cho mọi môi trường. Một dịch vụ duy trì nhiều kết nối lâu dài có thể cần cảnh báo theo số FD và socket; dịch vụ xử lý message lớn có thể cần cảnh báo theo direct memory và queue depth.

## 8. Những lỗi vận hành thường gặp

- Đặt `-Xmx` bằng memory limit rồi bỏ qua direct buffer, metaspace, thread stack và socket buffer.
- Để Netty tự chọn quá nhiều EventLoop so với CPU quota, sau đó thấy thread tăng nhưng throughput không cải thiện.
- Chạy tác vụ blocking trên EventLoop khiến nhiều Channel cùng bị chậm.
- Tăng `SO_SNDBUF`, `SO_RCVBUF` hoặc backlog mà không tính chi phí bộ nhớ trên số lượng socket thực tế.
- Đặt `nofile` thấp hơn số kết nối cần thiết, hoặc kiểm tra `ulimit` của shell thay vì tiến trình JVM.
- Mở/đóng kết nối outbound liên tục và bỏ qua áp lực cổng nguồn, `TIME_WAIT` hoặc giới hạn NAT.
- Dùng hàng đợi không giới hạn khiến dữ liệu chờ xử lý chiếm RAM khi downstream chậm.
- Tăng resource limit để che một rò rỉ buffer hoặc lỗi quản lý vòng đời Channel.

## 9. Checklist vận hành

- [ ] CPU quota và số processor JVM nhìn thấy đã được xác minh trong container.
- [ ] Số EventLoop và executor thread phù hợp với quota và workload đã thử tải.
- [ ] Callback trên EventLoop không thực hiện công việc blocking kéo dài.
- [ ] Memory budget bao gồm heap, direct buffer, Netty allocator, metaspace, stack, native memory và socket buffer.
- [ ] `ByteBuf`, frame size và hàng đợi ứng dụng có giới hạn rõ ràng.
- [ ] `nofile` của tiến trình JVM đủ cho socket và descriptor phụ trợ, có headroom.
- [ ] Số kết nối outbound và tốc độ tạo kết nối không vượt khả năng cổng nguồn/NAT.
- [ ] Backlog và socket buffer được cấu hình dựa trên số liệu, không tăng tùy tiện.
- [ ] Có dashboard hoặc lệnh kiểm tra CPU throttling, memory events, FD, socket state và queue depth.
- [ ] Đã thử tải ở giới hạn dự kiến và xác minh ứng dụng phục hồi khi tải giảm hoặc container khởi động lại.

Khi các giới hạn được đo và cấu hình đồng bộ, Netty có thể tận dụng tốt mô hình I/O bất đồng bộ mà vẫn giữ được giới hạn tài nguyên có thể dự đoán. CPU quota quyết định ngân sách xử lý, memory limit quyết định ngân sách cho heap và các vùng ngoài heap, còn file descriptor cùng giới hạn network quyết định quy mô kết nối thực tế. Vận hành ổn định phụ thuộc vào việc theo dõi cả ba nhóm này trong cùng một bài thử tải.
