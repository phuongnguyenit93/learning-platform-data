# Shading, classpath và native dependency trong đóng gói

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, ta xây dựng client và server mạng bất đồng bộ bằng Netty, làm việc với `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP. Khi ứng dụng chuyển từ môi trường phát triển sang máy chủ hoặc container, một câu hỏi quan trọng xuất hiện: làm thế nào để đóng gói đúng các lớp Java và thư viện native mà Netty cần ở thời điểm chạy?

Ba khái niệm thường được nhắc cùng nhau nhưng giải quyết các vấn đề khác nhau:

- **Classpath** xác định JVM tìm lớp Java và tài nguyên ở đâu.
- **Shading** gộp dependency vào artifact ứng dụng, đồng thời có thể đổi tên package để tránh xung đột.
- **Native dependency** cung cấp mã máy theo hệ điều hành và kiến trúc CPU, thường được Netty dùng để tăng hiệu năng hoặc cung cấp TLS dựa trên OpenSSL/BoringSSL.

Chọn sai một trong ba có thể khiến ứng dụng biên dịch thành công nhưng không khởi động được, chỉ lỗi trên một loại máy, hoặc âm thầm chạy bằng transport khác với dự kiến.

## 1. Theo dõi dependency từ lúc biên dịch đến lúc chạy

Một dependency có thể xuất hiện trong classpath biên dịch nhưng không có trong classpath chạy. Đây là lý do một chương trình có thể biên dịch thành công rồi gặp `ClassNotFoundException` hoặc `NoClassDefFoundError` khi khởi động.

```mermaid
flowchart LR
    A[Source code] --> B[Compile classpath]
    B --> C[Application artifact]
    C --> D[Runtime classpath]
    D --> E[Java classloader]
    E --> F[Netty classes]
    F --> G[Native library loader]
    G --> H[OS và CPU]
```

Classpath biên dịch chứa các lớp mà compiler cần để kiểm tra kiểu và liên kết tham chiếu. Runtime classpath phải chứa các lớp thực sự được nạp khi chương trình chạy, cùng những tài nguyên mà thư viện cần. Với Netty, runtime classpath còn có thể chứa các file native được đóng gói bên trong JAR để thư viện giải nén và nạp vào tiến trình.

Ví dụ, mã nguồn có thể tham chiếu `io.netty.channel.nio.NioEventLoopGroup` và `io.netty.channel.socket.nio.NioSocketChannel`. Các lớp này thuộc những module Netty tương ứng. Nếu dependency chỉ có ở cấu hình compile nhưng bị loại khỏi gói triển khai, JVM sẽ không tìm thấy chúng khi tạo event loop hoặc channel.

Một lỗi khác xuất hiện khi nhiều module Netty dùng các phiên bản khác nhau. Chẳng hạn, `netty-transport` được nạp từ một phiên bản nhưng `netty-handler` lại đến từ phiên bản khác. Các lớp vẫn có thể được tìm thấy, nhưng chữ ký phương thức không còn tương thích và ứng dụng gặp `NoSuchMethodError`, `AbstractMethodError` hoặc lỗi liên kết tương tự.

### Giữ phiên bản các module Netty đồng bộ

Netty được chia thành nhiều artifact như `netty-common`, `netty-buffer`, `netty-transport`, `netty-codec`, `netty-handler` và các module transport cụ thể. Hãy quản lý phiên bản tập trung bằng Netty BOM thay vì khai báo phiên bản độc lập cho từng module.

Ví dụ Maven:

```xml
<!-- Định nghĩa netty.version tại cấu hình quản lý phiên bản của dự án. -->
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
        <artifactId>netty-codec-http</artifactId>
    </dependency>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>
</dependencies>
```

Trong dự án thực tế, `${netty.version}` phải được định nghĩa tại một nơi quản lý phiên bản của dự án bằng một bản phát hành Netty đã được kiểm tra. Không dùng giá trị minh họa hoặc trộn các phiên bản `4.1.x` khác nhau giữa các module. BOM giúp dependency management nhất quán; nó không tự bảo đảm mọi thư viện bên thứ ba khác trong ứng dụng đều tương thích.

Có thể kiểm tra dependency graph đã phân giải bằng:

```bash
mvn dependency:tree -Dincludes=io.netty
```

Hãy xem cả dependency trực tiếp lẫn dependency bắc cầu. Nếu một thư viện khác kéo vào phiên bản Netty cũ, cần xử lý bằng dependency management hoặc exclusion có chủ đích, rồi kiểm tra lại graph.

## 2. Chọn cách phân phối: thin JAR hay fat JAR

Classpath là cách JVM tìm dependency; định dạng gói quyết định dependency được phân phối như thế nào.

| Cách đóng gói | Cấu trúc thường gặp | Khi phù hợp | Điểm cần kiểm tra |
|---|---|---|---|
| Thin JAR | JAR ứng dụng riêng, dependency nằm trong thư mục `lib/` hoặc được runtime cung cấp | Máy chủ có quy trình triển khai và quản lý dependency rõ ràng | Lệnh khởi chạy phải dựng đúng classpath; mọi dependency phải được phát hành cùng ứng dụng |
| Fat JAR / uber JAR | Lớp ứng dụng và nội dung dependency được gộp vào một JAR | Muốn phân phối một artifact đơn giản | Tài nguyên trùng tên, service descriptor, chữ ký JAR và native resource cần được xử lý đúng |
| Container image | JAR và dependency nằm trong image cùng JRE/JDK và hệ điều hành nền | Triển khai dịch vụ nhất quán theo môi trường | Image phải phù hợp với kiến trúc CPU, ABI hệ thống và native library được đóng gói |

Với thin JAR, một cách khởi chạy phổ biến là đặt dependency trong `lib/` và đưa toàn bộ thư mục đó vào classpath. Cú pháp classpath khác nhau giữa Windows và Unix-like systems; script khởi chạy nên tạo classpath phù hợp với nền tảng thay vì giả định dấu phân cách luôn giống nhau.

Với fat JAR, công cụ đóng gói phải kết hợp nội dung của nhiều JAR. Đây không đơn giản là nối các file lại với nhau: nhiều dependency có thể chứa cùng đường dẫn tài nguyên, chẳng hạn `META-INF/services/...`, file cấu hình hoặc metadata. Nếu công cụ chỉ giữ một bản, hành vi lúc chạy có thể thay đổi dù tất cả class file vẫn tồn tại.

## 3. Shading giải quyết vấn đề gì?

Shading là quá trình đưa dependency vào artifact ứng dụng và, nếu cần, đổi package của một số dependency. Có hai mục đích chính:

1. Tạo một artifact triển khai thuận tiện, thường là uber JAR.
2. Cô lập một thư viện bên thứ ba khỏi phiên bản cùng tên do ứng dụng khác hoặc plugin khác cung cấp.

Ví dụ, hai plugin trong cùng một tiến trình có thể cần hai phiên bản khác nhau của một thư viện JSON. Relocation có thể đổi package của bản thư viện được đóng gói trong một plugin để giảm xung đột tên lớp.

Shading không tự sửa được mọi xung đột. Nếu hai dependency dùng cùng một native library, cùng một giao thức hoặc cùng một tài nguyên toàn cục, đổi package Java chưa chắc cô lập được chúng. Shading cũng không thay thế việc quản lý phiên bản và kiểm tra tương thích.

### Ví dụ cấu hình Maven Shade Plugin

Đoạn cấu hình sau minh họa việc tạo uber JAR, gộp service descriptor và ghi `Main-Class` vào manifest:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>${maven-shade-plugin.version}</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.server.Main</mainClass>
                    </transformer>
                </transformers>
                <filters>
                    <filter>
                        <artifact>*:*</artifact>
                        <excludes>
                            <exclude>META-INF/*.SF</exclude>
                            <exclude>META-INF/*.DSA</exclude>
                            <exclude>META-INF/*.RSA</exclude>
                            <exclude>META-INF/*.EC</exclude>
                        </excludes>
                    </filter>
                </filters>
            </configuration>
        </execution>
    </executions>
</plugin>
```

`${maven-shade-plugin.version}` cần được định nghĩa tập trung trong dự án. `ServicesResourceTransformer` gộp các file `META-INF/services/*` để các provider của `ServiceLoader` không bị mất khi nhiều JAR có cùng descriptor. `ManifestResourceTransformer` thiết lập lớp bắt đầu khi chạy bằng `java -jar`.

Các file chữ ký như `.SF`, `.DSA`, `.RSA` hoặc `.EC` xác thực nội dung JAR gốc. Khi Shade thay đổi nội dung JAR, chữ ký cũ không còn xác thực được artifact mới, vì vậy các file chữ ký đó thường phải được loại khỏi gói đã shade. Việc loại chữ ký không có nghĩa là bỏ qua yêu cầu bảo toàn license và notice của dependency; hãy giữ lại thông tin giấy phép theo chính sách phân phối của dự án.

Không dùng filter rộng kiểu loại toàn bộ `META-INF/**` mà không kiểm tra. Cách đó có thể xóa service descriptor, metadata hoặc native resource mà Netty cần. Đặc biệt, kiểm tra `META-INF/native/**` trong artifact cuối nếu ứng dụng sử dụng native transport hoặc native TLS.

### Relocation: đổi tên package có kiểm soát

Ví dụ relocation một thư viện bên thứ ba:

```xml
<relocations>
    <relocation>
        <pattern>com.vendor.codec</pattern>
        <shadedPattern>com.example.internal.vendor.codec</shadedPattern>
    </relocation>
</relocations>
```

Sau relocation, bytecode tham chiếu package mới. Tuy nhiên, các tên lớp được lưu dưới dạng chuỗi trong file cấu hình, annotation, reflection hoặc service descriptor có thể cần xử lý riêng. Hãy kiểm tra những điểm tra cứu lớp theo tên, đồng thời kiểm tra tài nguyên và metadata mà thư viện đọc lúc chạy.

Với Netty, không nên mặc định relocation toàn bộ package `io.netty`. Netty có nhiều module liên kết chặt chẽ, cơ chế phát hiện nền tảng, tải native library và tài nguyên nội bộ. Thay đổi namespace của một phần hoặc toàn bộ Netty có thể làm lệch tham chiếu giữa các module hoặc khiến đường dẫn tài nguyên không còn khớp. Chỉ cân nhắc relocation Netty khi có yêu cầu cô lập cụ thể, hiểu rõ cách phiên bản đang dùng tải native resource, và có kiểm thử trên artifact cuối cùng ở từng nền tảng triển khai.

Tùy chọn rút gọn JAR theo phân tích bytecode cũng cần thận trọng. Một lớp được nạp qua reflection, `ServiceLoader`, tên cấu hình hoặc registry động có thể không được công cụ nhận ra là đang được sử dụng. Nếu bật tính năng minimize, phải có kiểm thử bao phủ các đường nạp động và các codec/provider được cấu hình lúc chạy.

## 4. Native dependency trong Netty

Netty có thể chạy bằng transport NIO thuần Java. Trên một số nền tảng, Netty còn cung cấp native transport để tận dụng API của hệ điều hành. Native transport và native TLS là hai lựa chọn độc lập.

### NIO, epoll và kqueue

| Transport | Nền tảng chính | Đặc điểm |
|---|---|---|
| NIO | Các nền tảng JVM hỗ trợ Java NIO | Lựa chọn di động, không cần native transport riêng |
| epoll | Linux | Dùng API epoll của Linux; cần native library tương thích |
| kqueue | macOS và một số hệ BSD được hỗ trợ | Dùng API kqueue; cần native library tương thích |

Các lớp thường gặp gồm `NioEventLoopGroup` và `NioSocketChannel` cho NIO; `EpollEventLoopGroup`, `EpollSocketChannel` và `EpollServerSocketChannel` cho epoll; `KQueueEventLoopGroup` và các channel tương ứng cho kqueue.

Native transport không phải là điều kiện để Netty hoạt động. Nếu ứng dụng không có native library tương thích, NIO vẫn là phương án dự phòng hợp lý trong nhiều dịch vụ. Chỉ chọn native transport khi lợi ích trên workload thực tế đã được đo và môi trường triển khai có thể cung cấp đúng binary.

### Khai báo epoll theo nền tảng triển khai

Ví dụ dependency cho Linux x86-64:

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport-native-epoll</artifactId>
    <classifier>linux-x86_64</classifier>
</dependency>
```

Đây là ví dụ cho một đích triển khai cụ thể. Classifier phải khớp với hệ điều hành và kiến trúc CPU mà ứng dụng sẽ chạy. Các bản phát hành Netty có thể hỗ trợ các classifier khác nhau; hãy kiểm tra artifact của đúng phiên bản đang quản lý. Một bản build dành cho Linux x86-64 không thể được xem là gói native dùng chung cho Windows, macOS hoặc Linux ARM64.

Nếu mã nguồn tham chiếu trực tiếp các lớp `Epoll*`, dependency cần có mặt trong classpath biên dịch. Nếu ứng dụng muốn tùy chọn native transport theo môi trường nhưng không muốn liên kết trực tiếp với các lớp nền tảng, có thể tách phần lựa chọn transport thành module riêng hoặc dùng một abstraction/provider được kiểm soát. Khi đó cần thiết kế rõ cách provider được phát hiện và cách fallback được thực hiện.

### Chọn epoll khi có thể, fallback về NIO

Ví dụ sau chọn transport cho một TCP server. Nó giả định dependency chứa lớp epoll đã có trên classpath; native library có thể vẫn không tải được trên nền tảng hiện tại.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class TcpServer {
    public static void start(int port) throws InterruptedException {
        EventLoopGroup bossGroup;
        EventLoopGroup workerGroup;
        Class<? extends ServerChannel> serverChannelClass;

        if (Epoll.isAvailable()) {
            bossGroup = new EpollEventLoopGroup(1);
            workerGroup = new EpollEventLoopGroup();
            serverChannelClass = EpollServerSocketChannel.class;
        } else {
            Throwable cause = Epoll.unavailabilityCause();
            System.err.println("Epoll unavailable; using NIO: " + cause);
            bossGroup = new NioEventLoopGroup(1);
            workerGroup = new NioEventLoopGroup();
            serverChannelClass = NioServerSocketChannel.class;
        }

        try {
            Channel server = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(serverChannelClass)
                    // .childHandler(...) cấu hình pipeline cho kết nối mới
                    .bind(port)
                    .sync()
                    .channel();

            server.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().syncUninterruptibly();
            bossGroup.shutdownGracefully().syncUninterruptibly();
        }
    }

    private TcpServer() {
    }
}
```

Trong ứng dụng hoàn chỉnh, hãy đặt `.childHandler(...)` để cài pipeline cho từng kết nối. Nếu dùng datagram hoặc client channel, chọn lớp channel tương ứng với transport thay vì dùng lớp server socket trong ví dụ.

`Epoll.isAvailable()` cho biết Netty có thể dùng epoll trong tiến trình hiện tại hay không. Khi trả về `false`, `Epoll.unavailabilityCause()` cung cấp nguyên nhân để ghi log. Nên ghi rõ transport thực tế được chọn khi ứng dụng khởi động; nếu production dự kiến dùng epoll nhưng liên tục fallback về NIO, cần phát hiện điều đó qua log hoặc metric.

### Native TLS là một lựa chọn riêng

Netty hỗ trợ TLS qua provider JDK và provider dựa trên OpenSSL/BoringSSL thông qua `netty-tcnative`. Việc ứng dụng dùng epoll không đồng nghĩa TLS đang dùng OpenSSL; ngược lại, có thể dùng native TLS cùng transport NIO.

Ví dụ chọn provider TLS theo khả năng sẵn có:

```java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslProvider provider = OpenSsl.isAvailable()
        ? SslProvider.OPENSSL
        : SslProvider.JDK;

SslContext sslContext = SslContextBuilder.forServer(certificateFile, privateKeyFile)
        .sslProvider(provider)
        .build();
```

Đoạn mã cần được đặt trong phần khởi tạo TLS phù hợp với server và đường dẫn chứng thư thực tế. Nếu OpenSSL không sẵn có, provider JDK là fallback; ứng dụng vẫn phải kiểm tra phiên bản TLS, cipher suite, chứng thư, private key và chính sách bảo mật của môi trường. Đừng xem việc `OpenSsl.isAvailable()` trả về `true` là bằng chứng cấu hình TLS đã an toàn hoặc đã đúng yêu cầu.

Khi dùng `netty-tcnative-boringssl-static` hoặc artifact tcnative có classifier nền tảng, cần kiểm tra cách phát hành của đúng phiên bản và tập nền tảng được hỗ trợ. Native TLS có vòng đời và binary riêng; nó không được thay thế bởi dependency epoll.

## 5. Những điều kiện môi trường ảnh hưởng đến native library

Một classifier đúng tên vẫn chưa đủ để bảo đảm native library tải được. Cần xem xét toàn bộ môi trường thực thi:

- **Hệ điều hành và kiến trúc CPU:** Linux x86-64, Linux ARM64 và macOS ARM64 cần binary phù hợp. Không suy ra kiến trúc từ máy build nếu artifact sẽ chạy ở máy khác.
- **ABI và libc:** image Linux dùng glibc và image dùng musl có thể không tương thích với cùng một binary. Kiểm tra yêu cầu ABI của native artifact và base image cuối cùng.
- **Quyền truy cập filesystem:** Netty có thể cần giải nén native resource ra thư mục tạm trước khi nạp. Thư mục không ghi được, mount với chính sách thực thi hạn chế hoặc môi trường container quá chặt có thể làm bước này thất bại.
- **Classloader:** ứng dụng plugin hoặc application server có thể nạp nhiều bản Netty qua các classloader khác nhau. Điều đó có thể gây xung đột lớp và vấn đề khi tải native library.
- **Artifact thực sự được triển khai:** dependency có trên máy phát triển không chứng minh nó đã được đưa vào image hoặc thư mục phát hành.

Đặc biệt, hãy kiểm tra native resource sau bước shading và sau khi tạo container image. Một dependency native có trong dependency tree nhưng bị filter loại khỏi JAR cuối vẫn không thể được nạp lúc chạy.

## 6. Chọn cấu hình tích hợp theo kiểu ứng dụng

| Bối cảnh | Cấu hình thường phù hợp | Lý do và đánh đổi |
|---|---|---|
| Dịch vụ Netty triển khai trên một nền tảng Linux cố định | Thin JAR hoặc container image, quản lý Netty bằng BOM, thêm epoll đúng classifier nếu benchmark chứng minh có ích | Dependency graph dễ kiểm tra; native binary có thể gắn với nền tảng triển khai |
| Ứng dụng cần chạy trên nhiều hệ điều hành | Thin JAR với NIO làm mặc định; đóng gói native transport theo từng bản phân phối nếu cần | Giảm rủi ro nạp nhầm native binary; phải quản lý nhiều biến thể phát hành nếu bật native transport |
| Ứng dụng yêu cầu một file JAR để triển khai | Fat JAR bằng Shade, gộp service descriptor và giữ native resource | Phân phối đơn giản; cần kiểm thử kỹ nội dung sau khi gộp |
| Plugin chạy trong tiến trình có nhiều dependency version | Cô lập dependency bên thứ ba bằng classloader hoặc relocation có chọn lọc | Giảm xung đột package; tăng độ phức tạp với reflection, service và native loading |
| Dịch vụ cần native TLS | Thêm tcnative phù hợp, kiểm tra provider thực tế và fallback JDK | TLS provider được kiểm soát riêng với transport; binary phải tương thích môi trường |

Một quy tắc ra quyết định thực dụng là bắt đầu từ NIO và dependency Java cần thiết. Sau đó đo tải CPU, số kết nối, độ trễ và thông lượng trên môi trường gần production. Nếu epoll hoặc native TLS mang lại lợi ích đủ rõ, thêm đúng native artifact cho từng đích triển khai và duy trì đường fallback hoặc cơ chế fail-fast theo yêu cầu vận hành.

Nếu native transport là yêu cầu bắt buộc của hệ thống, fallback im lặng có thể che giấu cấu hình triển khai sai. Trong trường hợp đó, kiểm tra lúc khởi động và dừng ứng dụng với thông báo rõ ràng khi native transport không sẵn có. Nếu native transport chỉ là tối ưu tùy chọn, fallback về NIO thường giúp ứng dụng dễ chạy trên nhiều môi trường hơn.

## 7. Quy trình kiểm tra artifact trước khi phát hành

Kiểm tra ở cấp dependency graph, nội dung gói và runtime. Mỗi bước trả lời một câu hỏi khác nhau.

### Bước 1: kiểm tra dependency graph

```bash
mvn dependency:tree -Dincludes=io.netty
```

Xác nhận các module Netty được phân giải về cùng một dòng phiên bản. Xem classifier native có đúng với đích triển khai không và có dependency bị exclusion ngoài dự kiến không.

### Bước 2: kiểm tra nội dung JAR

```bash
jar tf target/application.jar
```

Với fat JAR, kiểm tra lớp Netty, service descriptor và các đường dẫn native resource cần thiết. Nếu công cụ đóng gói đặt dependency trong thư mục con hoặc dùng định dạng executable JAR riêng, hãy dùng đúng cấu trúc của định dạng đó để kiểm tra.

### Bước 3: chạy artifact cuối trong môi trường đích

Chạy chính artifact sẽ phát hành trong image hoặc hệ điều hành tương ứng. Không chỉ chạy từ IDE hay classpath của Maven, vì hai môi trường đó có thể cung cấp dependency mà gói phát hành đang thiếu.

Khi ứng dụng khởi động, ghi nhận:

- Phiên bản Netty được sử dụng.
- Transport đã chọn: NIO, epoll hay kqueue.
- Nguyên nhân native transport không khả dụng, nếu có.
- TLS provider đã chọn: JDK hay OpenSSL.
- Phiên bản Java, hệ điều hành và kiến trúc runtime.

### Bước 4: kiểm tra hành vi thực tế

Thực hiện smoke test cho cả kết nối thành công và đóng kết nối. Với TCP server, kiểm tra bind, accept, đọc/ghi, timeout và shutdown. Với UDP, kiểm tra gửi/nhận datagram và xử lý địa chỉ. Nếu dùng TLS, kiểm tra handshake, xác thực chứng thư, hostname verification và lỗi chứng thư không hợp lệ.

Chạy thêm trên từng loại image hoặc kiến trúc mà sản phẩm cam kết hỗ trợ. Một bài test chạy tốt trên máy Linux x86-64 không xác nhận artifact tương thích với ARM64 hoặc image Alpine.

## 8. Chẩn đoán lỗi đóng gói thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
| `ClassNotFoundException` | Lớp không có trong runtime classpath hoặc bị thiếu trong artifact | Kiểm tra lệnh khởi chạy, dependency tree và nội dung JAR; bổ sung dependency runtime cần thiết |
| `NoClassDefFoundError` | Dependency bị thiếu, hoặc lớp trước đó khởi tạo thất bại | Đọc nguyên nhân gốc trong stack trace; kiểm tra cả lỗi khởi tạo static và native loading |
| `NoSuchMethodError` / `AbstractMethodError` | Các module hoặc thư viện phụ thuộc dùng phiên bản không tương thích | Kiểm tra dependency graph, BOM và dependency bắc cầu; đồng bộ phiên bản rồi build lại |
| `UnsatisfiedLinkError` | Native library không có, sai kiến trúc/ABI, không giải nén được hoặc không nạp được | Xem `unavailabilityCause()`, classifier, libc, quyền thư mục tạm và nội dung `META-INF/native/**` |
| `Epoll.isAvailable()` trả về `false` | Nền tảng không hỗ trợ hoặc native library không tải được | Ghi log `Epoll.unavailabilityCause()`; xác nhận môi trường và quyết định fallback hay fail-fast |
| `ServiceLoader` không tìm thấy provider sau shading | Service descriptor bị ghi đè hoặc bị loại khỏi uber JAR | Dùng `ServicesResourceTransformer`, kiểm tra `META-INF/services/*` trong artifact cuối |
| Ứng dụng hoạt động khi chạy từ IDE nhưng lỗi khi chạy JAR | IDE cung cấp classpath đầy đủ hơn gói phát hành | Chạy artifact đã build bằng đúng lệnh production; kiểm tra nội dung và manifest |
| Lỗi chỉ xuất hiện trong container | Base image, kiến trúc CPU, libc, quyền filesystem hoặc thư mục tạm khác máy build | Kiểm tra từ chính image cuối; xác nhận ABI và quyền giải nén/nạp native library |

Không nên xử lý `UnsatisfiedLinkError` bằng cách thêm ngẫu nhiên nhiều classifier vào một gói. Trước tiên xác định chính xác nền tảng runtime và native artifact mà Netty đang tìm. Đưa nhiều binary không tương thích vào cùng một gói có thể làm artifact lớn hơn và khiến việc chẩn đoán khó hơn.

## 9. Các lỗi thiết kế cần tránh

**Trộn phiên bản Netty.** Khai báo từng module với phiên bản riêng hoặc để dependency bắc cầu tự quyết định có thể tạo một graph không nhất quán. Dùng BOM và xác minh graph sau mỗi thay đổi dependency.

**Coi shading là cách sửa mọi xung đột.** Relocation chỉ thay đổi tên lớp và tham chiếu mà công cụ nhận diện được. Reflection, service descriptor, tài nguyên và native library vẫn cần được kiểm tra.

**Loại toàn bộ metadata khi tạo fat JAR.** Các file trong `META-INF` có thể ảnh hưởng đến service discovery, license, multi-release JAR và native loading. Chỉ loại các mục đã xác định là không cần thiết.

**Đóng gói native theo máy build.** Máy build và máy chạy có thể khác hệ điều hành hoặc CPU. Chọn classifier theo target deployment, không theo môi trường build một cách ngẫu nhiên.

**Giả định native transport luôn nhanh hơn.** Hiệu năng còn phụ thuộc workload, cấu hình event loop, kích thước message, số kết nối, pipeline và giới hạn hệ điều hành. Benchmark trên tải đại diện trước khi chọn.

**Fallback không được quan sát.** Nếu ứng dụng dự kiến dùng epoll nhưng thực tế chạy NIO, chỉ nhìn thấy server đã bind thành công sẽ bỏ sót khác biệt vận hành. Ghi log và metric cho transport/provider thực tế.

## 10. Bài tập áp dụng

Một dịch vụ TCP dùng Netty chạy tốt trên máy phát triển nhưng khi đóng gói thành uber JAR thì không tìm thấy provider TLS. Trên máy Linux x86-64, ứng dụng lại báo epoll không khả dụng và tự chuyển sang NIO.

Hãy lập kế hoạch điều tra theo thứ tự sau:

1. In dependency tree và xác nhận tất cả module Netty dùng cùng phiên bản.
2. Kiểm tra `META-INF/services/*` trong uber JAR để xác định service descriptor có bị ghi đè hay mất không.
3. Kiểm tra cấu hình Shade, đặc biệt các transformer và filter áp dụng cho `META-INF/**`.
4. Xác minh dependency tcnative và native epoll có đúng artifact/classifier cho Linux x86-64 hay không.
5. Kiểm tra native resource trong JAR cuối, quyền thư mục tạm và nguyên nhân mà `Epoll.unavailabilityCause()` trả về.
6. Chạy lại artifact cuối trong chính container production, ghi nhận TLS provider và transport thực tế.

Kết quả cần phân biệt được ba vấn đề: provider Java có được phát hiện qua service metadata không, native TLS có tải được không, và native epoll có tương thích với môi trường Linux đang chạy không. Chúng có thể cùng xuất hiện trong một lần triển khai nhưng cần được xác minh độc lập.

## 11. Ghi nhớ khi thiết kế gói Netty

Classpath quyết định JVM nhìn thấy lớp nào; shading quyết định dependency được gộp và có thể được đổi package ra sao; native dependency quyết định tiến trình có thể nạp mã máy phù hợp với hệ điều hành và CPU hay không. Ba lớp này liên quan nhưng không thay thế nhau.

Hãy đồng bộ phiên bản bằng BOM, giữ nguyên các resource cần thiết khi shading, chọn native artifact theo nền tảng triển khai và kiểm tra chính artifact cuối trong runtime thật. Với transport và TLS, luôn quan sát provider đang hoạt động và quyết định rõ khi nào fallback là chấp nhận được. Cách làm đó giúp Netty được đóng gói nhất quán, dễ chẩn đoán và có thể triển khai lặp lại trên các môi trường đã cam kết hỗ trợ.
