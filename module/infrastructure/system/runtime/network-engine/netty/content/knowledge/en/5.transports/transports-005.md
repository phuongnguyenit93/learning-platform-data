# Đóng gói native artifact theo hệ điều hành và kiến trúc CPU

## 1. Native artifact xuất hiện ở đâu trong ứng dụng Netty?

Một ứng dụng Netty viết bằng Java có thể biên dịch thành bytecode rồi chạy trên những hệ điều hành khác nhau. Nhưng nếu ứng dụng chọn **native transport** (chẳng hạn *epoll* trên Linux hay *kqueue* trên macOS), nó cần thêm một thư viện đã được biên dịch cho **hệ điều hành và kiến trúc CPU của tiến trình đang chạy**.

Ví dụ, cùng một gateway TCP có thể được build trên máy macOS Apple Silicon, trong CI Linux x86-64 và deploy lên container Linux ARM64. Code Java gần như giữ nguyên, nhưng JAR chứa native binary dùng cho `linux-x86_64` **không thay thế** JAR chứa binary dành cho `linux-aarch_64`. Nếu chọn sai, ứng dụng có thể biên dịch tốt nhưng không nạp được thư viện ở runtime.

Trong chương **Transport** của học phần `RUNTIME_NETWORK_ENGINE_NETTY`, bài này giải thích cách đóng gói native artifact cho client/server mạng bất đồng bộ, lựa chọn `EventLoopGroup` và `Channel`, giữ tính tương thích với pipeline/codec, `ByteBuf`, reference counting, backpressure và TLS. Mục tiêu là biết chọn đúng dependency theo **nền tảng deploy**, kiểm tra thư viện thực sự nạp được và quyết định khi nào dùng Java NIO làm fallback.

```text
io.netty:netty-transport-native-epoll:<version>:linux-x86_64
         └── artifactId ────────────────┘ └classifier┘

JAR Java: chứa class có thể dùng trên nhiều JVM tương thích.
JAR native: chứa binary phụ thuộc hệ điều hành / CPU / ABI.
```

**Điểm quan trọng:** classifier được chọn theo môi trường **chạy ứng dụng**, không mặc định theo máy phát triển hay kiến trúc của runner CI.

## 2. Java NIO, epoll và kqueue trong Netty

Netty cung cấp những transport có mô hình lập trình thống nhất nhưng cách tích hợp hệ điều hành khác nhau:

| Transport | Môi trường thường dùng | EventLoopGroup | TCP server Channel | TCP client Channel |
| --- | --- | --- | --- | --- |
| Java NIO | JVM trên những nền tảng Java NIO hỗ trợ | `NioEventLoopGroup` | `NioServerSocketChannel` | `NioSocketChannel` |
| Native epoll | Linux, với binary/ABI tương thích | `EpollEventLoopGroup` | `EpollServerSocketChannel` | `EpollSocketChannel` |
| Native kqueue | macOS/BSD, với binary/ABI tương thích | `KQueueEventLoopGroup` | `KQueueServerSocketChannel` | `KQueueSocketChannel` |

Với UDP, có những lớp tương ứng như `NioDatagramChannel`, `EpollDatagramChannel` và `KQueueDatagramChannel` nếu transport và bản phát hành hỗ trợ. Việc chọn native transport không thay đổi ngữ nghĩa của giao thức: **TCP là byte stream; UDP có ranh giới datagram**.

Java NIO là lựa chọn dễ triển khai xuyên nền tảng. Trên Linux, chính JDK cũng có thể dùng epoll ở tầng dưới để triển khai selector; vì thế chọn native epoll của Netty **không tự động đồng nghĩa hiệu năng cao hơn**. Lựa chọn nên dựa trên tính năng cụ thể, benchmark và yêu cầu vận hành.

Không được trộn sai loại event loop và channel:

```java
// Cặp tương thích:
new NioEventLoopGroup();   // dùng NioServerSocketChannel
new EpollEventLoopGroup(); // dùng EpollServerSocketChannel
new KQueueEventLoopGroup();// dùng KQueueServerSocketChannel
```

Nếu nhóm event loop là NIO nhưng channel lại là epoll, quá trình đăng ký channel có thể thất bại. Đây là lỗi cấu hình của ứng dụng, khác với lỗi thiếu native binary.

## 3. Class Java khác binary native như thế nào?

Một số phiên bản thuộc dòng Netty 4.x tách phần *class Java* và phần binary native thành các module:

| Thành phần | Vai trò |
| --- | --- |
| `netty-transport` | API/channel infrastructure chung |
| `netty-transport-classes-epoll` | Class Java để tham chiếu epoll |
| `netty-transport-native-epoll` kèm classifier | Native binary của epoll |
| `netty-transport-classes-kqueue` | Class Java để tham chiếu kqueue |
| `netty-transport-native-kqueue` kèm classifier | Native binary của kqueue |
| `netty-transport-native-unix-common` và dependency khác | Thành phần dùng chung cho những native transport tùy phiên bản |

Tùy phiên bản Netty, cách chia module có thể khác. Hãy kiểm tra dependency tree của **bản Netty thực sự sử dụng**.

Lỗi dễ gặp nhất: dự án có class `Epoll` nên code compile được, nhưng runtime thiếu JAR chứa thư viện native. Ngược lại, có một JAR chứa native binary nhưng thiếu module class cũng không đủ để ứng dụng tham chiếu `EpollEventLoopGroup`.

Cần phân biệt ba câu hỏi:

1. **Compile:** class `Epoll`/`KQueue` có trên compile classpath không?
2. **Package:** JAR native đúng classifier có trên runtime classpath và còn trong artifact deploy không?
3. **Load:** JVM trên hệ đích có nạp được binary, bao gồm các phụ thuộc native/ABI, không?

Chỉ khi bước thứ ba thành công thì mới có thể khởi tạo và sử dụng native transport thực tế.

## 4. Classifier theo OS và CPU

Trong Maven, một coordinate có thể chứa `groupId`, `artifactId`, `version`, `type` và `classifier`. Với native artifact, classifier phân biệt các biến thể binary có cùng artifactId/version.

| Nền tảng đích | Kiến trúc | Classifier ví dụ | Native transport thường xét |
| --- | --- | --- | --- |
| Linux | x86-64 / AMD64 | `linux-x86_64` | epoll |
| Linux | ARM64 / AArch64 | `linux-aarch_64` | epoll |
| macOS | Intel x86-64 | `osx-x86_64` | kqueue |
| macOS | Apple Silicon ARM64 | `osx-aarch_64` | kqueue |
| Windows | x86-64 hoặc ARM64 | epoll/kqueue không áp dụng | Java NIO |

Đây là **các tên thường gặp ở những bản Netty 4.x hỗ trợ nền tảng tương ứng**. Không phải mọi phiên bản/module đều xuất bản đủ mọi biến thể. Cần xác minh artifact/version/classifier thực sự tồn tại trên repository trước khi sử dụng.

Các chuỗi kiến trúc không nhất thiết giống thông tin JVM trả về. Chẳng hạn, Java có thể báo `os.arch=amd64` hoặc `aarch64`; tên classifier thường dùng `x86_64` và `aarch_64`. Không nối thẳng `System.getProperty("os.name")` với `os.arch` rồi coi đó là tên classifier chính xác.

### Nền tảng build khác nền tảng deploy

| Build trên | Deploy tới | Native dependency cần xét |
| --- | --- | --- |
| Windows x86-64 | Linux x86-64 | epoll `linux-x86_64`, nếu muốn dùng native |
| macOS ARM64 | Linux ARM64 | epoll `linux-aarch_64`, không phải macOS classifier |
| Linux x86-64 CI | macOS ARM64 | kqueue `osx-aarch_64` |
| Linux x86-64 CI | Windows | Java NIO |

Trong Docker, phải xét kiến trúc **JDK trong container và image thực thi**, nhất là khi build multi-architecture. Nếu macOS dùng Rosetta hoặc container dùng giả lập CPU, kiến trúc của tiến trình cũng cần được xác minh thay vì chỉ dựa vào CPU vật lý.

## 5. Maven: cấu hình dependency theo nền tảng chạy

Dưới đây là các đoạn cấu hình **minh họa cho Netty 4.x có module classes-epoll/classes-kqueue**. Hãy thay `YOUR_NETTY_VERSION` bằng một version Netty thật đã được dự án kiểm tra. Không được dùng nguyên placeholder đó để build.

Dùng BOM để đồng bộ phiên bản các module Java:

```xml
<properties>
    <netty.version>YOUR_NETTY_VERSION</netty.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.netty</groupId>
            <artifactId>netty-bom</artifactId>
            <version>${netty.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-classes-epoll</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-classes-kqueue</artifactId>
    </dependency>
</dependencies>
```

Maven dùng cú pháp `${netty.version}` để đọc giá trị từ phần `properties`. Các module như `netty-handler` cũng cần được thêm khi sử dụng `SslHandler` hoặc handler tương ứng.

Tiếp theo, tạo profile cho **target Linux x86-64** và **target macOS ARM64**:

```xml
<profiles>
    <profile>
        <id>native-linux-amd64</id>
        <dependencies>
            <dependency>
                <groupId>io.netty</groupId>
                <artifactId>netty-transport-native-epoll</artifactId>
                <version>YOUR_NETTY_VERSION</version>
                <classifier>linux-x86_64</classifier>
                <scope>runtime</scope>
            </dependency>
        </dependencies>
    </profile>

    <profile>
        <id>native-macos-arm64</id>
        <dependencies>
            <dependency>
                <groupId>io.netty</groupId>
                <artifactId>netty-transport-native-kqueue</artifactId>
                <version>YOUR_NETTY_VERSION</version>
                <classifier>osx-aarch_64</classifier>
                <scope>runtime</scope>
            </dependency>
        </dependencies>
    </profile>
</profiles>
```

Có thể thêm profile Linux ARM64 bằng cách dùng `netty-transport-native-epoll` và `linux-aarch_64`, hoặc macOS Intel bằng `netty-transport-native-kqueue` và `osx-x86_64`, nếu bản phát hành thực tế hỗ trợ.

```bash
mvn -Pnative-linux-amd64 package
mvn -Pnative-macos-arm64 package
```

Maven profile thường được kích hoạt trong **pipeline theo target**. Việc build profile macOS trên Linux có thể chỉ resolve/đóng gói dependency; đó **không phải** kiểm thử native kqueue hoạt động trên Linux. Cần chạy smoke test trên máy macOS đích.

**Vì sao khai báo version tường minh cho artifact classifier?** Maven dependency management có cơ chế matching coordinate bao gồm classifier và type. Tùy BOM/module, một dependency có classifier có thể cần version riêng. Ghi version rõ và kiểm tra tree giúp tránh lỗi resolution khó hiểu; quan trọng nhất là không trộn module Netty khác version.

## 6. Gradle: thêm native binary ở runtimeClasspath

Ví dụ dưới đây là **Groovy DSL**. Nó giữ lớp Java trên compile classpath và chỉ thêm binary khi target platform được chọn:

```groovy
def nettyVersion = "YOUR_NETTY_VERSION"
def targetPlatform = providers.gradleProperty("targetPlatform").orNull

dependencies {
    implementation platform("io.netty:netty-bom:$nettyVersion")
    implementation "io.netty:netty-transport"
    implementation "io.netty:netty-codec"
    implementation "io.netty:netty-transport-classes-epoll"
    implementation "io.netty:netty-transport-classes-kqueue"

    if (targetPlatform == "linux-x86_64") {
        runtimeOnly "io.netty:netty-transport-native-epoll:$nettyVersion:linux-x86_64"
    } else if (targetPlatform == "linux-aarch_64") {
        runtimeOnly "io.netty:netty-transport-native-epoll:$nettyVersion:linux-aarch_64"
    } else if (targetPlatform == "osx-aarch_64") {
        runtimeOnly "io.netty:netty-transport-native-kqueue:$nettyVersion:osx-aarch_64"
    }
}
```

```bash
./gradlew -PtargetPlatform=linux-x86_64 build
./gradlew -PtargetPlatform=linux-aarch_64 build
```

Các thông số trên là ví dụ kiến trúc build; ứng dụng thực tế có thể chọn profile, variant hoặc convention plugin theo pipeline. Với **fat JAR, Docker image, bản phân phối ứng dụng**, hãy đảm bảo runtime dependency thật sự được đưa vào artifact cuối, bởi `runtimeOnly` chỉ xác định configuration của Gradle, không tự quyết định plugin đóng gói đã copy JAR thế nào.

## 7. Chọn transport khi chạy: availability và fallback

Đừng giả định native transport hoạt động chỉ vì hệ điều hành là Linux hoặc macOS. Các API:

- `Epoll.isAvailable()` và `Epoll.unavailabilityCause()`.
- `KQueue.isAvailable()` và `KQueue.unavailabilityCause()`.

cho phép ứng dụng xác định native transport có khả dụng **trên JVM đang chạy** hay không.

Mẫu lựa chọn cho TCP server:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.kqueue.KQueue;
import io.netty.channel.kqueue.KQueueEventLoopGroup;
import io.netty.channel.kqueue.KQueueServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TransportSelection {
    public final String name;
    public final EventLoopGroup bossGroup;
    public final EventLoopGroup workerGroup;
    public final Class<? extends ServerChannel> serverChannel;

    private TransportSelection(
            String name,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            Class<? extends ServerChannel> serverChannel) {
        this.name = name;
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
        this.serverChannel = serverChannel;
    }

    public static TransportSelection choose() {
        if (Epoll.isAvailable()) {
            return new TransportSelection(
                "epoll",
                new EpollEventLoopGroup(1),
                new EpollEventLoopGroup(),
                EpollServerSocketChannel.class
            );
        }
        if (KQueue.isAvailable()) {
            return new TransportSelection(
                "kqueue",
                new KQueueEventLoopGroup(1),
                new KQueueEventLoopGroup(),
                KQueueServerSocketChannel.class
            );
        }
        return new TransportSelection(
            "nio",
            new NioEventLoopGroup(1),
            new NioEventLoopGroup(),
            NioServerSocketChannel.class
        );
    }

    public void shutdown() {
        bossGroup.shutdownGracefully();
        workerGroup.shutdownGracefully();
    }
}
```

Cách dùng trong hàm khởi động server (giả sử đã import `ServerBootstrap`, `ChannelInitializer`, `SocketChannel` và các codec):

```java
TransportSelection t = TransportSelection.choose();
try {
    ServerBootstrap bootstrap = new ServerBootstrap()
        .group(t.bossGroup, t.workerGroup)
        .channel(t.serverChannel)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast(
                    new LineBasedFrameDecoder(8192),
                    new StringDecoder(StandardCharsets.UTF_8),
                    new StringEncoder(StandardCharsets.UTF_8),
                    new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String text) {
                            ctx.writeAndFlush("ACK:" + text + "\n");
                        }
                    }
                );
            }
        });

    Channel listener = bootstrap.bind(9000).sync().channel();
    System.out.println("transport=" + t.name);
    listener.closeFuture().sync();
} finally {
    t.shutdown();
}
```

**Giới hạn của mẫu:** dự án phải có **class epoll và kqueue trên runtime classpath** để tham chiếu trực tiếp từ code. Nếu một module class hoàn toàn vắng mặt, có thể gặp `NoClassDefFoundError` trước khi `isAvailable()` kịp trả về false. Khi xây dựng cơ chế plugin tùy chọn, cần cô lập mã phụ thuộc vào class native hoặc kiểm tra sự hiện diện của class trước khi tham chiếu.

Điểm khác biệt giữa các nhánh là **event loop + channel class**, còn pipeline nghiệp vụ, framing và `ByteBuf` vẫn dùng cùng API Netty.

```java
System.out.println("os.name=" + System.getProperty("os.name"));
System.out.println("os.arch=" + System.getProperty("os.arch"));
System.out.println("Epoll available=" + Epoll.isAvailable());
if (!Epoll.isAvailable()) {
    System.out.println("Epoll reason=" + Epoll.unavailabilityCause());
}
System.out.println("KQueue available=" + KQueue.isAvailable());
if (!KQueue.isAvailable()) {
    System.out.println("KQueue reason=" + KQueue.unavailabilityCause());
}
```

Với ứng dụng **bắt buộc** có epoll/kqueue vì một tính năng native cụ thể, nên fail fast kèm thông báo nguyên nhân. Với ứng dụng dùng native như tối ưu tùy chọn, fallback sang Java NIO là lựa chọn hợp lý, nhưng cần ghi rõ transport thực tế trong log/metrics.

## 8. File native được đóng gói và nạp thế nào?

Nhiều native JAR của Netty chứa binary ở resource như `META-INF/native`. Khi transport khởi tạo, Netty tìm và nạp native library thông qua cơ chế native loading của JVM; tùy nền tảng/phiên bản, việc tải có thể cần trích xuất resource ra thư mục tạm.

```mermaid
flowchart TD
    C["CI build theo OS/CPU mục tiêu"]
    R["Resolve artifact + classifier"]
    P["Đóng gói JAR hoặc image"]
    J["Chạy JVM trên môi trường đích"]
    A{"Class + binary + ABI<br/>có tương thích?"}
    N["Native transport available"]
    E["Native transport không khả dụng"]
    F{"Chính sách ứng dụng?"}
    NIO["Fallback sang Java NIO"]
    FAIL["Fail fast với nguyên nhân"]
    C --> R --> P --> J --> A
    A -->|có| N
    A -->|không| E --> F
    F -->|optional| NIO
    F -->|required| FAIL
```

Các lỗi có thể đến từ classifier sai, JAR không nằm trong runtime classpath, thiếu thư viện động, libc không phù hợp hoặc thư mục trích xuất native library không có quyền ghi/thi hành. Trong container hardened hoặc filesystem chỉ đọc, cần kiểm tra môi trường phù hợp với cơ chế loader đang sử dụng; tránh nới rộng quyền bừa bãi.

### 8.1. Thin JAR kèm dependency riêng

Một cấu trúc dễ quan sát:

```text
app/
  app.jar
  lib/
    netty-common-<version>.jar
    netty-buffer-<version>.jar
    netty-transport-<version>.jar
    netty-transport-classes-epoll-<version>.jar
    netty-transport-native-epoll-<version>-linux-x86_64.jar
    ... các thư viện khác cần thiết ...
```

Đây là **mô hình minh họa**, không phải danh sách tất cả dependency. Giữ JAR native nguyên bản và sử dụng classpath/launcher phù hợp có thể đơn giản hóa việc kiểm tra resource.

### 8.2. Fat JAR, shaded JAR và resource filtering

Khi dùng Maven Shade, Gradle Shadow hoặc plugin repackaging, cần xác minh:

1. Resource `META-INF/native` trong native JAR vẫn tồn tại ở artifact cuối cùng.
2. Không có quy tắc lọc/loại bỏ resource hoặc ghi đè file trùng tên khiến binary biến mất.
3. Việc *relocate* tên class/thư viện không phá vỡ cơ chế native loading.
4. Module Java và binary native tương thích về phiên bản.
5. Chạy **artifact đã đóng gói cuối cùng**, không chỉ chạy bằng IDE classpath.

Một dependency tree trông đúng chưa chứng minh file publish vẫn chứa native binary.

## 9. Docker multi-architecture, glibc và musl

### 9.1. Image cho AMD64 và ARM64

Hai target điển hình:

```text
linux/amd64:
  Linux x86-64 base image + JDK x86-64
  + native epoll classifier linux-x86_64

linux/arm64:
  Linux ARM64 base image + JDK ARM64
  + native epoll classifier linux-aarch_64
```

Với image multi-platform, CI có thể build hai biến thể rồi đưa chúng vào manifest. Mỗi biến thể cần base image, JDK và native dependency phù hợp với **target image**. Không dùng `uname -m` trên host build làm cơ sở duy nhất nếu đang cross-build.

### 9.2. Linux x86-64 chưa đủ để bảo đảm ABI

Trên Linux, cùng kiến trúc CPU nhưng runtime library khác nhau vẫn có thể gây lỗi nạp binary. Đặc biệt, Debian/Ubuntu thường dùng **glibc**, còn Alpine Linux thường dùng **musl**.

| Điều kiện | Cần xác nhận |
| --- | --- |
| Kernel/OS | Binary được phát hành cho đúng OS và môi trường được hỗ trợ |
| CPU architecture | x86-64 hay AArch64, kiến trúc của **JVM process** |
| libc/ABI | glibc, musl hoặc các thư viện/ABI khác mà binary cần |
| Dynamic dependency | Thư viện liên kết động và version tối thiểu có mặt |
| Filesystem/quyền | Resource native được tìm thấy, trích xuất và nạp được |
| Netty version | Class Java/native binary có bộ version phù hợp |

**Không tự chế classifier** như `linux-musl-x86_64` nếu chưa kiểm tra artifact/version cụ thể có được phát hành hay không. Nếu không có binary tương thích, có thể chọn image dựa trên libc phù hợp hoặc Java NIO.

### 9.3. Thông tin tối thiểu để chẩn đoán

Trong JVM:

```java
System.out.println(System.getProperty("os.name"));
System.out.println(System.getProperty("os.arch"));
System.out.println(System.getProperty("java.version"));
```

Trên Linux/container thực tế:

```bash
uname -s
uname -m
ldd --version
```

Lưu ý `ldd` có thể không có hoặc có cách hiển thị khác nhau giữa các image tối giản. Cần dùng phương thức phát hiện libc thích hợp với môi trường.

## 10. Phân biệt native transport với native TLS

Native transport và native SSL/TLS không phải một dependency:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Native epoll/kqueue | Xử lý socket/event I/O | `netty-transport-native-epoll` / `netty-transport-native-kqueue` |
| TLS handler của Netty | Tích hợp mã hóa/giải mã vào pipeline | `SslHandler`, `SslContext` |
| TLS provider | Triển khai TLS engine | `SslProvider.JDK` hoặc `SslProvider.OPENSSL` nếu native provider khả dụng |

Có thể dùng **NIO + native TLS**, hoặc **epoll + JDK TLS**. Tính sẵn có của `Epoll` không chứng minh `OpenSsl` khả dụng.

`netty-tcnative` hoặc `netty-tcnative-boringssl-static` là các dòng artifact liên quan native TLS. Phiên bản của chúng **có thể theo hệ version riêng**; không mặc định gán phiên bản TLS native bằng `netty.version`. Cần tra bộ tương thích của phiên bản Netty đang dùng và classifier nền tảng tương ứng.

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;

SslProvider provider = OpenSsl.isAvailable()
        ? SslProvider.OPENSSL
        : SslProvider.JDK;

// Sử dụng provider khi tạo SslContext phù hợp.
// Chứng chỉ, trust, hostname verification và chính sách
// TLS vẫn phải được cấu hình theo mô hình đe dọa thực tế.
```

Khi native SSL không tải được, `OpenSsl.unavailabilityCause()` cung cấp thông tin chẩn đoán. Đừng sửa lỗi TLS bằng cách chỉ đổi loại TCP channel.

## 11. Kiểm tra artifact và chạy thử trên môi trường đích

### 11.1. Kiểm tra resolved dependencies

Với Maven:

```bash
mvn dependency:tree -Dincludes=io.netty
mvn dependency:build-classpath
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --configuration runtimeClasspath --dependency netty-transport-native-epoll
```

Cần xác nhận đúng module, đúng version, đúng classifier, đúng runtime scope, không có hai bộ Netty xung đột và không mất resource native khi đóng gói.

### 11.2. Chạy smoke test thực sự

Trên **chính OS, kiến trúc CPU và base image sẽ deploy**, thực hiện:

1. Ghi thông tin JVM/OS và xác nhận `Epoll.isAvailable()` hoặc `KQueue.isAvailable()`.
2. Nếu không khả dụng, ghi `unavailabilityCause()` thay vì suy đoán.
3. Tạo nhóm event loop và channel tương thích, bind cổng TCP/UDP và trao đổi dữ liệu thật.
4. Xác minh decoder/encoder và chính sách timeout hoạt động như khi chạy NIO.
5. Nếu dùng TLS, kiểm tra handshake riêng và xem `OpenSsl.isAvailable()` nếu chọn native TLS.
6. Đóng channel/group, quan sát không rò rỉ thread, descriptor hoặc `ByteBuf`.

**EmbeddedChannel không kiểm thử native packaging.** Nó chạy pipeline/handler trong bộ nhớ JVM, rất hữu ích cho framing, codec và reference counting nhưng không mở socket kernel và không xác nhận epoll/kqueue đã nạp thành công. Cần test tích hợp với socket thật.

## 12. Ma trận kiểm thử đa nền tảng

| Môi trường triển khai | Kỳ vọng hợp lý | Kiểm thử bắt buộc |
| --- | --- | --- |
| Linux AMD64 glibc tương thích | epoll với `linux-x86_64` nếu đóng gói | Native available + TCP smoke test |
| Linux ARM64 glibc tương thích | epoll với `linux-aarch_64` nếu artifact được phát hành | Native available trên ARM64 |
| macOS Intel | kqueue với `osx-x86_64` nếu artifact được phát hành | Native available + TCP smoke test |
| macOS Apple Silicon | kqueue với `osx-aarch_64` nếu artifact được phát hành | Native available trên ARM64 |
| Windows | Java NIO | Server/client NIO chạy bình thường |
| Linux musl / image hạn chế | NIO hoặc native binary đã được xác minh | Test nạp native trong image thật |

Nếu SLA hoặc cấu hình hạ tầng **bắt buộc native**, test phải fail khi runtime fallback ngoài dự kiến. Nếu native chỉ để tối ưu, test phải xác nhận fallback có giám sát và vẫn phục vụ đúng giao thức.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `Epoll.isAvailable() == false` trên Linux | Thiếu JAR, sai classifier, lỗi ABI hoặc loader | In `unavailabilityCause()`, kiểm tra runtime classpath và image |
| `KQueue.isAvailable() == false` trên macOS ARM64 | Chỉ có artifact Intel, thiếu native hoặc binary incompatible | Kiểm tra kiến trúc JVM và artifact `osx-aarch_64` |
| `NoClassDefFoundError` với `Epoll`/`KQueue` | Thiếu module chứa class ở runtime | Thêm class module đúng version/scope |
| `UnsatisfiedLinkError` | Binary native không nạp được | Kiểm tra `META-INF/native`, ABI, dependency hệ thống, quyền |
| Build thành công nhưng container fail | OS/CPU/libc của CI khác target | Build/deploy theo target, smoke test image cuối cùng |
| Alpine lỗi, Debian chạy | Khác biệt libc hoặc dependency native | Xác minh binary hỗ trợ musl; cân nhắc base image hoặc NIO |
| Bind lỗi sau khi chuyển NIO sang epoll | EventLoopGroup và Channel khác loại | Chọn cặp tương thích |
| Fat JAR có code nhưng không có native | Resource bị filter/ghi đè | Kiểm tra artifact cuối, sửa cấu hình đóng gói |
| TLS lỗi dù epoll chạy | TLS provider/chứng chỉ/trust cấu hình riêng | Kiểm tra `OpenSsl.isAvailable()` và handshake |
| Handler chậm dù native available | CPU, blocking task, outbound queue | Đo event loop latency, `ByteBuf`, backpressure và dịch vụ downstream |

Cần tách **lỗi native loading lúc khởi động** khỏi **lỗi nghiệp vụ hoặc hiệu năng sau khi server đã chạy**. Thay codec, tăng backlog hoặc đổi allocator không giải quyết lỗi nạp binary sai kiến trúc.

## 14. Tình huống thực tế: gateway chạy trên Linux AMD64 và ARM64

Một gateway Netty nhận frame TCP từ hàng nghìn thiết bị, xác thực, cập nhật trạng thái và gửi ACK. Đội phát triển dùng Windows/macOS; production có các node Linux AMD64 và ARM64.

Quy trình triển khai:

1. **Giữ pipeline chung.** `ChannelInitializer` cấu hình framing decoder, handler xác thực, codec ACK và TLS nếu cần. Không viết lại handler khi đổi transport.
2. **Tách quyết định transport.** Một lớp lựa chọn `EventLoopGroup`/`Channel` phù hợp, kiểm tra `Epoll.isAvailable()`, chọn fallback hoặc fail fast theo yêu cầu.
3. **Build hai image.** Image Linux AMD64 chứa native binary `linux-x86_64`; image ARM64 chứa `linux-aarch_64` khi có artifact tương thích.
4. **Kiểm tra đóng gói.** Xem resolved dependency và native resource trong artifact đã publish, không chỉ classpath của IDE.
5. **Smoke test trên đúng CPU/image.** Bind cổng, gửi frame bị chia qua nhiều lần TCP đọc, nhận ACK, đóng socket và event loop group.
6. **Giới hạn tải.** Sau khi native hoạt động, vẫn phải giới hạn frame, bộ nhớ `ByteBuf`, queue ghi, lượng tác vụ blocking và theo dõi `isWritable()`. Native transport không tự loại bỏ backpressure.

Cách triển khai này cho phép thay nền tảng CPU mà không thay đổi hợp đồng giao thức.

## 15. Câu hỏi tự kiểm tra và thực hành

1. Vì sao ứng dụng Java biên dịch được trên Windows nhưng `Epoll.isAvailable()` vẫn có thể false trên Linux production?
2. Build trên Mac Apple Silicon để chạy container Linux ARM64 thì chọn native artifact nào, và dựa vào kiến trúc nào?
3. Class `EpollServerSocketChannel` có trên classpath đã đủ để dùng epoll chưa?
4. Tại sao cần khớp `EpollEventLoopGroup` với `EpollServerSocketChannel`?
5. Một dependency native được Maven resolve thành công có chứng minh binary tồn tại trong fat JAR cuối cùng không?
6. Vì sao Linux x86-64 trên Alpine có thể gặp lỗi native dù classifier là `linux-x86_64`?
7. Phân biệt `Epoll.isAvailable()` và `OpenSsl.isAvailable()`. Hai API trả lời hai câu hỏi khác nhau như thế nào?
8. Vì sao `EmbeddedChannel` không thể xác nhận native epoll/kqueue đã được đóng gói chính xác?
9. Khi native là yêu cầu bắt buộc, vì sao việc fallback âm thầm sang NIO có thể gây sai hợp đồng triển khai?
10. Ma trận CI cần chạy những gì để kiểm chứng artifact phát hành cho Linux AMD64 và Linux ARM64?

**Thực hành:** thêm bộ lựa chọn `TransportSelection.choose()` vào TCP echo server, log loại transport được chọn, đóng gói theo classifier target, chạy smoke test trên Linux phù hợp và một môi trường fallback NIO. Thử loại JAR native khỏi runtime classpath, quan sát `unavailabilityCause()` và xác minh ứng dụng xử lý đúng chính sách fallback/fail fast. Tiếp tục dùng `EmbeddedChannel` kiểm thử codec để thấy rõ phạm vi mà test pipeline bao phủ.

## 16. Ghi nhớ

**Native artifact phụ thuộc OS, CPU và ABI của runtime**, dù phần lớn code Netty vẫn là Java. Khi dùng epoll/kqueue, cần chọn classifier theo target, quản lý phiên bản module thống nhất, kiểm tra class và native binary trên runtime classpath, giữ `META-INF/native` trong artifact cuối và thực sự gọi `isAvailable()` trên hệ đích. Java NIO là phương án xuyên nền tảng phù hợp khi native không sẵn dùng. Việc lựa chọn transport độc lập với giao thức ứng dụng và phần lớn pipeline; quản lý `ByteBuf`, không chặn event loop, backpressure, TLS và kiểm thử kết nối thật vẫn là trách nhiệm thiết kế/vận hành.
