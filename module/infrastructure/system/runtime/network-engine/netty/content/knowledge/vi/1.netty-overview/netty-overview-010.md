# Chọn bộ phiên bản, Java và mô-đun thư viện tương thích

> **Chương:** Tổng quan Netty  
> **Phạm vi:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec, TCP/UDP; làm việc với ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel.

Một ứng dụng Netty có thể biên dịch thành công nhưng lỗi ngay khi chạy vì **các JAR Netty không cùng phiên bản**, Java chạy thấp hơn Java dùng để biên dịch, hoặc thư viện native không tương ứng với hệ điều hành và kiến trúc CPU. Vì vậy, trước khi viết server, cần chọn được một **bộ tương thích** gồm phiên bản Netty, JDK, các mô-đun chính, thư viện bổ sung và môi trường triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn dòng Netty được hỗ trợ theo vòng đời dự án, phân biệt phiên bản ổn định và phiên bản thử nghiệm.
2. Phân biệt **Java tối thiểu mà thư viện hỗ trợ**, **JDK biên dịch** và **JRE/JDK thực sự chạy ứng dụng**.
3. Chọn đúng các artifact như `netty-transport`, `netty-codec`, `netty-handler`, `netty-codec-http` và native transport.
4. Dùng `netty-bom` để đồng bộ phiên bản trong Maven hoặc Gradle, phát hiện dependency bắc cầu bị lệch phiên bản.
5. Kiểm tra khả năng hoạt động trên TCP/UDP, TLS, Linux/macOS/Windows và chuẩn bị nâng cấp từ Netty 4.1 sang 4.2.

## 2. Chọn dòng Netty trước khi chọn số phiên bản

**Ảnh chụp tại ngày 30/11/2026:** Netty phát hành `4.2.21.Final` vào ngày 16/11/2026; nhánh 4.1 có `4.1.141.Final` cùng ngày. Netty thông báo **4.1 sẽ kết thúc hỗ trợ vào 01/07/2027**. Đây là mốc tham khảo tại thời điểm viết; khi bắt đầu dự án mới hoặc cập nhật bảo mật, hãy kiểm tra [trang thông báo phát hành](https://netty.io/news/) và [Maven Central](https://central.sonatype.com/artifact/io.netty/netty-bom/versions) để chọn bản vá mới nhất được phép triển khai.

| Dòng | Trạng thái và ý nghĩa | Khi nào chọn? |
| --- | --- | --- |
| **4.2.x.Final** | Nhánh ổn định được dự án Netty khuyến nghị cho triển khai mới; nhận tính năng và bản vá. | **Lựa chọn mặc định** cho ứng dụng TCP/UDP mới, nếu thư viện/framework tích hợp đã tương thích. |
| **4.1.x.Final** | Nhánh bảo trì, chủ yếu nhận bản sửa lỗi và bảo mật; ngày EOL đã công bố là **01/07/2027**. | Hệ thống hiện hữu còn ràng buộc với 4.1; cần lên kế hoạch chuyển sang 4.2. |
| **4.0.x, 3.x** | Đã hết vòng đời hỗ trợ. | Không dùng cho dự án mới; ứng dụng cũ cần kế hoạch thay thế. |
| **5.0 Alpha / snapshot** | Phiên bản thử nghiệm, không phải đường nâng cấp ổn định cho ứng dụng production. | Chỉ nghiên cứu hoặc thử nghiệm có chủ đích; không tự xem `5.x` là bản nên dùng vì số lớn hơn. |

`Final` là nhãn phát hành ổn định. `Alpha`, `Beta`, `RC` và `SNAPSHOT` thể hiện các mức phát triển hoặc chuẩn bị phát hành, không phải lựa chọn mặc định cho môi trường vận hành. **Không tự động lấy phiên bản cao nhất của mọi dòng rồi trộn vào cùng classpath.** Netty 4.1 và 4.2 dùng nhiều package trùng nhau nhưng không được cùng tồn tại trong một classpath của ứng dụng.

### Quy trình ra quyết định ngắn

~~~mermaid
flowchart TD
    A["Ứng dụng Netty cần chạy ở đâu?"] --> B{"Framework hoặc thư viện cấp trên quản lý Netty?"}
    B -->|Có| C["Kiểm tra ma trận hỗ trợ và BOM của framework"]
    B -->|Không| D["Ưu tiên nhánh Netty 4.2.Final đang được hỗ trợ"]
    C --> E["Chọn bộ Netty được tích hợp hỗ trợ"]
    D --> E
    E --> F{"Java và OS/CPU đáp ứng?"}
    F -->|Không| G["Điều chỉnh Java, OS hoặc phương án transport"]
    F -->|Có| H["Đồng bộ BOM, chọn modules và transport"]
    G --> F
    H --> I["Kiểm tra cây phụ thuộc, build và kiểm thử runtime"]
~~~

Ví dụ, một ứng dụng viết Netty trực tiếp trên Java 17 có thể chọn Netty 4.2.21.Final ở thời điểm nêu trên. Trái lại, một ứng dụng dùng Spring Boot, Reactor Netty, Vert.x hoặc gRPC cần kiểm tra phiên bản do chính hệ sinh thái đó hỗ trợ trước khi ghi đè BOM. Thư viện cấp trên có thể dùng API nội bộ hoặc kỳ vọng một phiên bản Netty cụ thể; việc build thành công chưa đủ xác nhận tương thích khi chạy.

## 3. Java: yêu cầu tối thiểu khác với lựa chọn vận hành

| Trường hợp | Mức Java / lưu ý | Quyết định thực tế |
| --- | --- | --- |
| Netty **4.2** phần lõi | **Java 8 trở lên**. | Có thể dùng Java 8 về mặt tương thích Netty, nhưng dự án mới nên chọn bản JDK được tổ chức hỗ trợ dài hạn, ví dụ Java 17 hoặc 21, khi phù hợp các dependency khác. |
| Netty **4.1** phần lõi | Dòng 4.1 lịch sử có mức bytecode tối thiểu Java 6; đó là ngưỡng kỹ thuật, **không phải khuyến nghị vận hành Java 6**. | Kiểm tra cả Java tối thiểu của framework và các thư viện phụ trợ. |
| Netty **4.2 + io_uring** | **Java 9 trở lên** cho transport `io_uring`, ngoài điều kiện Linux/kernel. | Chọn JDK hiện đại, xác minh API/native library và thiết bị đích trước khi bật. |
| Netty **4.2 + epoll/kqueue** | JDK đáp ứng mức lõi vẫn chưa đủ: cần đúng hệ điều hành, kiến trúc, native binary và libc khi áp dụng. | Bắt đầu với NIO rồi đánh giá transport native riêng. |
| Ứng dụng dùng **JPMS** (`module-info.java`) | Cần Java 9+ để chạy module path; Netty 4.2 có các mô-đun JPMS tường minh. | Kiểm tra tên mô-đun, `requires`, thư viện native và tham số runtime. |

Ba phiên bản Java cần ghi trong thiết kế:

- **Build JDK:** Java dùng để chạy Maven hoặc Gradle và biên dịch mã.
- **Target bytecode:** mức class file đặt bằng `--release` hoặc `maven.compiler.release`; ví dụ 17.
- **Runtime JDK:** Java thực sự có trong Docker image, máy chủ hoặc môi trường chạy test/CI.

Ví dụ, build bằng JDK 21 với `--release 17` tạo bytecode tương thích Java 17, **nếu mọi thư viện và API được dùng cũng tương thích Java 17**. Ngược lại, build cho Java 21 nhưng chạy trên Java 17 dễ gặp `UnsupportedClassVersionError`. Chỉ đặt phiên bản JDK trong IDE mà bỏ qua JDK của pipeline CI hoặc image chạy ứng dụng là một lỗi cấu hình phổ biến.

Với TLS, tương thích còn phụ thuộc vào tính năng của JDK và nhà cung cấp TLS (JDK TLS hay OpenSSL/BoringSSL qua `netty-tcnative`). Đặc biệt khi dùng HTTP/2 cần kiểm tra ALPN, cipher suites và phiên bản giao thức TLS trên **runtime thực tế**, thay vì kết luận chỉ từ mức Java tối thiểu.

## 4. Bản đồ các mô-đun Netty

Netty được chia thành nhiều Maven artifact trong group `io.netty`. Các artifact có phụ thuộc bắc cầu, vì vậy chỉ khai báo trực tiếp những thành phần ứng dụng **thực sự cần** và để công cụ build giải quyết dependency còn lại.

| Artifact | Vai trò | Ví dụ cần dùng |
| --- | --- | --- |
| `netty-common` | Tiện ích chung, executor, reference counting và hạ tầng nội bộ. | Được kéo theo bởi các mô-đun khác. |
| `netty-buffer` | `ByteBuf`, `ByteBufAllocator` và quản lý bộ đệm. | Xử lý frame nhị phân, zero-copy hoặc kiểm tra leak. |
| `netty-transport` | `Channel`, `EventLoop`, bootstrap, TCP/UDP với Java NIO và `EmbeddedChannel`. | Client/server mạng cơ bản, kiểm thử pipeline. |
| `netty-resolver` / `netty-resolver-dns` | Phân giải địa chỉ, DNS bất đồng bộ khi cần. | Client kết nối hostname, DNS tùy biến. |
| `netty-codec` | Hạ tầng codec và frame decoder/encoder như `ByteToMessageDecoder`. | TCP protocol tự định nghĩa, giao thức có delimiter hoặc length field. |
| `netty-handler` | Các handler bổ sung, bao gồm `SslHandler` và timeout/traffic shaping. | TLS, idle timeout, quản lý tương tác pipeline. |
| `netty-codec-http` | HTTP/1.1, request/response codec, WebSocket liên quan. | Xây dựng HTTP server/client hoặc nâng cấp WebSocket. |
| `netty-codec-http2` | Frame và connection handler cho HTTP/2. | HTTP/2, gRPC tích hợp theo phiên bản tương thích. |
| `netty-codec-mqtt`, `netty-codec-dns`, v.v. | Codec theo giao thức chuyên biệt. | Chỉ thêm khi có yêu cầu giao thức cụ thể. |
| `netty-transport-native-epoll` | Native transport Linux dựa trên epoll. | Tối ưu Linux sau khi đã đo hiệu năng. |
| `netty-transport-native-kqueue` | Native transport macOS/BSD dựa trên kqueue. | Tối ưu môi trường phù hợp. |
| `netty-transport-native-io_uring` | Native transport io_uring trong **Netty 4.2**. | Linux phù hợp và Java 9+, cần kiểm tra riêng. |
| `netty-pkitesting` | Công cụ tạo chứng chỉ phục vụ **kiểm thử**, được đưa vào 4.2. | Test TLS/certificate chain; không phải thành phần triển khai production mặc định. |

**Các bộ thông dụng:**

1. **TCP/UDP với codec tự viết:** `netty-transport` + `netty-codec`; thêm `netty-handler` khi cần TLS, timeout hoặc các handler tương ứng.
2. **HTTP/1.1 và WebSocket:** thêm `netty-codec-http` trên nền transport và handler.
3. **HTTP/2:** thêm `netty-codec-http2`; luôn kiểm tra các yêu cầu TLS/ALPN và thư viện ứng dụng cấp trên.
4. **DNS client tùy chỉnh:** thêm `netty-resolver-dns`.
5. **Native transport:** thêm artifact/classes và JAR native đúng nền tảng; **không** tự thay transport NIO nếu runtime không hỗ trợ.

`netty-all` thuận tiện để thử nghiệm ngắn vì gom nhiều phần Netty dưới một dependency. Với hệ thống cần kiểm soát kích thước, audit thư viện và phụ thuộc bắc cầu, nên dùng **BOM + artifact cụ thể**. `netty-all` cũng không có nghĩa là mọi native binary của mọi nền tảng đều sẽ sẵn sàng trong runtime.

## 5. Maven: một BOM, nhiều artifact đồng phiên bản

Ví dụ dưới đây dành cho dự án Java 17 dùng TCP codec, TLS và tùy chọn HTTP/1.1. Bản `4.2.21.Final` chỉ là **mốc đã xác minh ngày 30/11/2026**; khi triển khai cần rà soát bản vá mới và compatibility với framework của dự án.

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <netty.version>4.2.21.Final</netty.version>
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
    <!-- TCP/UDP, EventLoop, Channel, EmbeddedChannel -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport</artifactId>
    </dependency>

    <!-- Frame decoder/encoder, ByteToMessageDecoder -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec</artifactId>
    </dependency>

    <!-- TLS, timeout, các handler có sẵn -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
    </dependency>

    <!-- Chỉ thêm nếu ứng dụng xử lý HTTP/1.1 -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-codec-http</artifactId>
    </dependency>
</dependencies>
~~~

Ý nghĩa:

- `dependencyManagement` **quản lý phiên bản**; chỉ import BOM chưa tự mang `netty-transport` hay `netty-handler` vào project.
- Các dependency được chọn **không ghi version riêng**: Maven lấy version được khai báo trong `netty-bom`.
- `netty-buffer`, `netty-common` và các dependency cần thiết khác có thể được kéo theo. Có thể khai báo trực tiếp một artifact nếu mã nguồn sử dụng nó và muốn thể hiện dependency tường minh.
- Khi thay bản vá, cập nhật **một** `netty.version`; sau đó kiểm tra lại toàn bộ cây phụ thuộc.
- BOM Netty chủ yếu quản lý các artifact được liệt kê trong BOM, **không bảo đảm** mọi thư viện thuộc hệ sinh thái khác (ví dụ incubator, thư viện framework hoặc mọi codec bên thứ ba) tự tương thích.

Nếu trong dự án đã có BOM của framework, không import thêm BOM Netty theo cảm tính. Trước hết xác định BOM nào quản lý phiên bản cuối cùng và đối chiếu tài liệu hỗ trợ của framework; nếu cần override vì bản vá bảo mật, phải kiểm thử lại các thư viện tích hợp.

## 6. Gradle (Kotlin DSL): cùng một nguyên tắc

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

dependencies {
    implementation(platform("io.netty:netty-bom:4.2.21.Final"))
    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-codec")
    implementation("io.netty:netty-handler")

    // Bỏ dòng dưới nếu không dùng HTTP/1.1
    implementation("io.netty:netty-codec-http")
}
~~~

Gradle `platform(...)` nhập các version constraints từ BOM. Nếu project có nhiều platform hoặc dependency quy định phiên bản khác, hãy kiểm tra **resolved version** trong `runtimeClasspath`, không chỉ đọc file `build.gradle.kts`. `enforcedPlatform(...)` có thể ép phiên bản mạnh hơn nhưng dễ ảnh hưởng các thư viện cấp trên; chỉ dùng khi hiểu rõ xung đột mà nó tạo ra.

**Maven và Gradle đều cần một nguồn quyết định phiên bản Netty** cho từng ứng dụng. Không đặt `4.2.x` cho `netty-handler` rồi để dependency khác kéo `4.1.x` chỉ vì lệnh build chưa báo lỗi.

## 7. Chọn transport theo hệ điều hành và native library

`NIO` là lựa chọn đầu tiên tốt cho ứng dụng đa nền tảng. Native transport có thể mang lại cải thiện đáng kể trong một số tải nhưng phải xác minh OS, CPU, libc, môi trường container và đặc tính workload.

| Transport | Runtime | Có cần JAR native/classifier? | Khi nào cân nhắc? |
| --- | --- | --- | --- |
| **Java NIO** | Windows, Linux, macOS với JVM được hỗ trợ | Không cần JAR transport native. | Bắt đầu phát triển, CI đa nền tảng, mặc định khi chưa đo hiệu năng. |
| **epoll** | Linux và bản native phù hợp | Có, ví dụ `linux-x86_64` hoặc `linux-aarch_64`. | Server Linux nhiều kết nối, đã có benchmark so sánh NIO. |
| **kqueue** | macOS/BSD tương thích | Có, ví dụ `osx-x86_64` hoặc `osx-aarch_64` khi artifact cung cấp. | Dịch vụ chạy trên nền tảng tương ứng. |
| **io_uring (4.2)** | Linux hỗ trợ io_uring, **Java 9+** | Có, thêm artifact/classifier đúng kiến trúc. | Khi cần đặc tính io_uring và đã kiểm chứng kernel/container/native. |

Ví dụ Maven cho **Linux x86_64 + epoll**, dựa trên BOM ở phần 5:

~~~xml
<dependencies>
    <!-- API/classes cho epoll -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
    </dependency>

    <!-- Native binary đúng hệ điều hành/CPU, dùng khi chạy -->
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-transport-native-epoll</artifactId>
        <classifier>linux-x86_64</classifier>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

`classifier` chính là phần định danh biến thể native. Docker image Linux chạy trên ARM64 **không** thể dùng JAR `linux-x86_64` rồi kỳ vọng JVM tự chuyển kiến trúc. Trên Alpine Linux dùng musl libc, các binary chính thức của Netty Linux native được xây dựng với **glibc**, do đó không được mặc định coi chúng tương thích với musl. Với Netty 4.2, tài liệu migration nêu mốc glibc tối thiểu là **2.17** cho native transport; vẫn phải kiểm tra release cụ thể và image đích, vì một bản phát hành có thể thay đổi yêu cầu thư viện nền. Chẳng hạn Netty 4.2.21 đã sửa lỗi tăng yêu cầu glibc ngoài ý muốn ở 4.2.20.

Đoạn chọn epoll có fallback về NIO:

~~~java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollIoHandler;
import io.netty.channel.nio.NioIoHandler;

EventLoopGroup group = Epoll.isAvailable()
    ? new MultiThreadIoEventLoopGroup(EpollIoHandler.newFactory())
    : new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

// Nếu đi cùng ServerBootstrap, chọn channel class tương ứng:
// epoll: EpollServerSocketChannel.class
// NIO:   NioServerSocketChannel.class
// Khi kết thúc vòng đời ứng dụng: group.shutdownGracefully()
~~~

Ví dụ áp dụng API được khuyến nghị trong Netty 4.2; ở ứng dụng 4.1 API/EventLoopGroup có khác biệt. Khi dùng epoll, kiểm tra `Epoll.isAvailable()` và nguyên nhân từ `Epoll.unavailabilityCause()`; không chỉ dựa vào việc hệ điều hành có tên Linux. Cần bảo đảm loại `Channel` khớp với transport `EventLoopGroup`.

Đối với UDP, dùng `NioDatagramChannel` cho NIO hoặc DatagramChannel của native transport tương ứng; không dùng `SocketChannel` của TCP. Chọn native transport là quyết định về I/O, không tự động giải quyết backpressure, lỗi ByteBuf, hoặc thao tác chặn EventLoop.

## 8. TLS, JPMS và mô-đun phụ trợ cần kiểm tra riêng

### TLS và nhà cung cấp mật mã

`netty-handler` chứa các lớp như `SslHandler`, `SslContextBuilder`. Ứng dụng có thể bắt đầu với TLS do JDK cung cấp. Nếu sử dụng OpenSSL/BoringSSL, sẽ xuất hiện dependency `netty-tcnative` hoặc `netty-tcnative-boringssl-static` với **lịch phiên bản khác Netty core** và có thể cần native classifier. Khi đó:

1. Xác minh phiên bản tcnative được BOM/Netty khuyến nghị và artifact có binary cho OS/CPU hiện tại.
2. Chạy bắt tay TLS thực tế với certificate chain, SNI, hostname verification, protocol/cipher và ALPN cần dùng.
3. Kiểm tra cả đường kết nối thành công lẫn đường từ chối chứng chỉ không hợp lệ; không tắt xác minh hostname để làm bài test “xanh”.

Khi đổi từ Netty 4.1 sang 4.2, **TLS client bật hostname verification theo mặc định** (mặc định `HTTPS` thay cho `null`). Điều này sửa hành vi thiếu an toàn trước đây nhưng có thể làm lộ lỗi certificate hoặc tên miền của hệ thống cũ. Hãy cấu hình rõ ràng `SslContextBuilder.endpointIdentificationAlgorithm("HTTPS")` và sửa certificate/SNI phù hợp trước khi nâng cấp.

### Java Platform Module System

Netty 4.2 chuyển từ automatic modules sang các mô-đun JPMS tường minh. Dự án dùng `module-info.java` phải đưa JAR thích hợp lên **module path** và khai báo các `requires` cần thiết, chẳng hạn `io.netty.transport`, `io.netty.codec` hay `io.netty.handler` theo nội dung mã. Các tên module cần được xác minh trên chính JAR sẽ đóng gói; classpath và module path có khác biệt về cơ chế nạp lớp và quyền truy cập. Nếu dự án chỉ dùng classpath, không cần thêm `module-info.java` để sử dụng Netty.

### Codec hoặc native ngoài phần lõi

Không suy rằng `netty-bom` đồng bộ tất cả thư viện liên quan. Protobuf, BouncyCastle, tcnative, QUIC/HTTP3 và các artifact `io.netty.incubator` (nếu framework còn sử dụng) phải được đối chiếu theo **từng bản Netty và từng thư viện tích hợp**. Ví dụ hướng dẫn Netty 4.2 lưu ý thay đổi các artifact BouncyCastle từ `*-jdk15on` sang `*-jdk18on`, cập nhật Protobuf và việc `netty-codec` được chia nhỏ thành nhiều JAR phụ thuộc nhau.

## 9. Nâng cấp Netty 4.1 → 4.2 có kiểm soát

Netty 4.2 nhìn chung tương thích API với 4.1 nhưng **không phải** thay số phiên bản là xong. Có thay đổi hành vi TLS, bộ cấp phát bộ nhớ, native transport và dependency. Quy trình triển khai nên theo thứ tự:

1. **Chụp trạng thái hiện tại:** ghi lại Java runtime, Netty 4.1 hiện hành, dependency tree, native classifier, TLS provider, throughput, memory/direct memory và số lượng connection trước nâng cấp.
2. **Đưa 4.1 lên bản bảo trì phù hợp** và bảo đảm toàn bộ thành phần sử dụng cùng dòng, cùng bản vá; sửa trước các cảnh báo API và lỗi hiện hữu.
3. **Xác minh hostname của TLS client:** cấu hình tường minh `endpointIdentificationAlgorithm("HTTPS")` ở các client thích hợp và kiểm tra certificate chain/SNI.
4. **Giữ allocator cũ trong vòng nâng cấp đầu:** đặt `-Dio.netty.allocator.type=pooled` để giảm số thay đổi đồng thời. Netty 4.2 đổi mặc định thành `adaptive`, trong khi 4.1 dùng `pooled` mặc định.
5. **Nâng BOM lên 4.2.Final đồng loạt:** kiểm tra không còn phiên bản 4.1 trong `runtimeClasspath`; cập nhật các framework/client được tích hợp.
6. **Sửa điểm không tương thích:** `netty-codec` tách thành các module phụ; các dependency BouncyCastle/Protobuf, JPMS, glibc/native cần được rà soát. Nếu đang dùng `netty-incubator-transport-io_uring`, chuyển sang `netty-transport-native-io_uring` và API `IoUring*` của 4.2; đây không phải thao tác đổi artifact đơn thuần.
7. **Chạy kiểm thử và triển khai theo giai đoạn:** TCP, UDP, TLS, HTTP nếu có, kiểm tra `EmbeddedChannel`, leak ByteBuf, xử lý lỗi, backpressure, native loading và tải dài hạn.
8. **Đánh giá allocator adaptive trong vòng riêng:** bỏ cấu hình `pooled` sau khi hệ thống ổn định, so sánh direct memory, GC, latency và throughput. Nếu workload không phù hợp, có thể tiếp tục giữ `pooled`.

Ví dụ, trong Netty 4.1 có thể gặp `new NioEventLoopGroup()`; ở 4.2 API mới được khuyến nghị là `new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory())`. Cách cũ có thể còn hoạt động nhưng đã bị deprecated ở dòng mới. Khi thay đổi, nhớ kiểm tra phần `Bootstrap.channel(...)` cùng loại transport.

## 10. Kiểm tra dependency và runtime trước khi bàn giao

**Mục tiêu của việc kiểm tra:** đảm bảo ứng dụng thực sự chạy cùng bộ thư viện đã chọn, trên Java và máy đích được dự kiến.

~~~bash
# Xác minh JDK trên máy build hoặc container
java -version
mvn -version

# Maven: hiển thị các artifact Netty và phiên bản được resolve
mvn dependency:tree -Dincludes=io.netty

# Gradle: xem classpath thực chạy và nguyên nhân chọn một phiên bản
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency netty-transport --configuration runtimeClasspath
~~~

Trên Windows có thể dùng `gradlew.bat`. Ở Gradle, kiểm tra cả `compileClasspath` và `runtimeClasspath` khi cần. Kết quả cần chứng minh:

- Các artifact lõi Netty trong runtime được resolve theo cùng **một bản** của dòng đã chọn.
- Không tồn tại hai biến thể 4.1/4.2 cùng classpath, cũng không có thư viện tự đóng gói (shading) làm mờ xung đột.
- Không xuất hiện `SNAPSHOT`, `Alpha` hoặc dependency bị pin cứng ngoài ý muốn.
- JDK chạy thực tế đủ mức bytecode; native artifact đúng OS, CPU và libc nếu có.
- Thư viện cấp trên (Reactor Netty, gRPC, v.v.) đã được kiểm chứng với phiên bản cuối cùng.

### Smoke test không cần mở cổng mạng

`EmbeddedChannel` giúp xác minh các mô-đun lõi/codec đã có mặt và pipeline xử lý được một frame đơn giản. Ví dụ dưới đây tiêu thụ `ByteBuf` đúng cách:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public class NettyDependencySmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LineBasedFrameDecoder(1024));
        try {
            ByteBuf input = Unpooled.copiedBuffer("ping\n", StandardCharsets.UTF_8);
            channel.writeInbound(input); // Decoder nhận quyền xử lý/release input.

            ByteBuf frame = channel.readInbound();
            if (frame == null) {
                throw new AssertionError("Không giải mã được frame");
            }
            try {
                String value = frame.toString(StandardCharsets.UTF_8);
                if (!"ping".equals(value)) {
                    throw new AssertionError("Sai nội dung: " + value);
                }
                System.out.println("Netty codec OK: " + value);
            } finally {
                frame.release(); // Bên nhận sở hữu frame và phải release.
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Đoạn này kiểm tra bộ class Netty cơ bản và codec, **không chứng minh** native transport, DNS, TLS hoặc benchmark. Với native, phải chạy một integration test trên máy/container đích (bao gồm `Epoll.isAvailable()` hoặc kiểm tra tương ứng) và test kết nối thật. Với TLS, kiểm thử cả certificate hợp lệ và certificate không khớp hostname; với backpressure, dùng tải đủ lớn để quan sát `Channel.isWritable()`, hàng đợi outbound và độ trễ.

### Bảng chẩn đoán lỗi tương thích

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra/xử lý |
| --- | --- | --- |
| `NoSuchMethodError` / `NoSuchFieldError` | JAR Netty khác version hoặc framework biên dịch với API khác. | In dependency tree và xác định class đến từ JAR nào; đồng bộ BOM/framework rồi thử lại. |
| `ClassNotFoundException` / `NoClassDefFoundError` | Thiếu module codec/handler/native class hoặc dependency bị loại khỏi runtime. | Kiểm tra artifact, scope và `runtimeClasspath`. |
| `UnsupportedClassVersionError` | Java chạy thấp hơn bytecode đã biên dịch. | So sánh `java -version` của máy chạy với target bytecode và thư viện. |
| `UnsatisfiedLinkError` hoặc `Epoll.isAvailable() == false` | Thiếu native binary, classifier/CPU sai, kernel/libc hoặc quyền môi trường không hợp lệ. | Xem `unavailabilityCause()` và xác minh OS/CPU/image; fallback NIO khi phù hợp. |
| TLS handshake/hostname verification thất bại sau nâng cấp | Chứng chỉ, SNI, hostname hoặc TLS provider không tương thích; 4.2 bật xác minh hostname client mặc định. | Xác minh endpoint, chain, tên chứng chỉ, ALPN và cấu hình TLS. |
| `IllegalReferenceCountException` / cảnh báo leak | `ByteBuf` bị release trùng, dùng sau release hoặc không release. | Kiểm tra quyền sở hữu buffer và handler; dùng leak detector/test. Đây không nhất thiết là lỗi version. |
| Chỉ lỗi khi chạy ở module path | Cấu hình JPMS hoặc quyền truy cập module khác classpath. | Kiểm tra module descriptor, `requires` và dependency có module tương thích. |

## 11. Tình huống lựa chọn và thực hành

**Tình huống A — TCP server mới, phát triển trên Windows, triển khai Linux, Java 17.** Chọn Netty 4.2.Final được hỗ trợ, dùng BOM với `netty-transport`, `netty-codec` và `netty-handler` nếu cần TLS/timeout. Triển khai **NIO trước** để chương trình chạy trên cả môi trường phát triển và môi trường CI; benchmark epoll sau khi đã có số liệu cơ sở.

**Tình huống B — TCP client cũ dùng Netty 4.1, Java 8, phải duy trì dịch vụ.** Java 8 không phải trở ngại kỹ thuật đối với lõi Netty 4.2; trở ngại có thể nằm ở framework hoặc dependency khác. Lập kế hoạch nâng 4.1 lên bản bảo trì mới nhất phù hợp, chuẩn hóa TLS client, đồng bộ BOM và chuyển 4.2 trước ngày EOL của 4.1.

**Tình huống C — gateway Linux ARM64 muốn dùng epoll.** Chọn native classifier tương ứng ARM64 và xác nhận hệ thống dùng glibc phù hợp. Không sao chép máy móc `linux-x86_64` từ ví dụ Maven; luôn có kiểm thử trên image ARM64 thật.

**Tình huống D — dự án dùng Reactor Netty/gRPC đã phụ thuộc Netty 4.1.** Không thêm `netty-bom:4.2.x` để ép toàn bộ ứng dụng ngay. Trước tiên tra ma trận tương thích của phiên bản framework hiện dùng và lên kế hoạch nâng framework hoặc thư viện tích hợp cùng nhau.

**Bài tập tự kiểm tra:**

1. Tạo bảng quyết định cho một server TCP/UDP Java 21 chạy trên Linux x86_64 và Windows: version Netty, module tối thiểu, transport mặc định, native tùy chọn, cách fallback.
2. Tạo cấu hình Maven hoặc Gradle cùng BOM; thêm một codec có framing, kiểm tra resolved dependency và chạy ví dụ `EmbeddedChannel` trên Java runtime của CI.
3. Giả lập nâng 4.1 lên 4.2 trong một ứng dụng TLS client: chỉ ra những thay đổi phải kiểm tra về hostname verification, allocator, native classifier và các thư viện bắc cầu.

**Tiêu chí hoàn thành:** Bạn giải thích được *vì sao* một tập hợp phiên bản và mô-đun chạy được cùng nhau, đưa ra dependency tree đã đồng bộ, chứng minh mức Java hợp lệ và có ít nhất một kiểm thử runtime thành công. Chọn đúng artifact mới là bước đầu; hệ thống Netty ổn định còn đòi hỏi quản lý ByteBuf, không chặn EventLoop, kiểm soát backpressure và TLS đúng cách.

## 12. Tài liệu tham khảo chính thức

- [Netty — danh sách bản phát hành](https://netty.io/news/) và [Netty 4.2.21.Final, 16/11/2026](https://netty.io/news/2026/11/16/4-2-21-Final.html).
- [Netty — thông báo EOL dòng 4.1 vào 01/07/2027](https://netty.io/news/2026/09/09/4-1-EOL-announcement.html).
- [Netty 4.2 Migration Guide](https://netty.io/wiki/netty-4.2-migration-guide.html): Java, TLS, allocator, io_uring, codec, JPMS và quá trình nâng cấp.
- [Netty — Native transports](https://netty.io/wiki/native-transports.html): classifier và các giới hạn nền tảng.
- [Netty trên GitHub — System requirements](https://github.com/netty/netty) và [Netty BOM trên Maven Central](https://central.sonatype.com/artifact/io.netty/netty-bom).

> **Lưu ý về thời điểm:** Các ví dụ version trong bài dùng thông tin tại **30/11/2026**. Khi áp dụng cho dự án thật, chọn bản vá hiện hành từ nguồn phát hành chính thức và kiểm tra lại toàn bộ cây phụ thuộc trước khi đưa vào vận hành.
