# JSSE, OpenSSL và điều kiện đóng gói native

Một Netty server có thể sử dụng TLS mà không viết trực tiếp một dòng `SSLEngine.wrap()` hay `SSLEngine.unwrap()`. Thông thường ứng dụng cấu hình `SslContext`, đặt `SslHandler` ở đầu `ChannelPipeline` và để Netty mã hóa/giải mã dữ liệu đi qua kết nối. Nhưng lựa chọn **TLS provider** ảnh hưởng đáng kể đến cách ứng dụng được build, đưa vào Docker/container, triển khai đa nền tảng, giám sát native memory và xử lý lỗi khi khởi động.

Trong Netty 4.x có hai họ triển khai thường cần phân biệt: **JSSE/JDK** dựa trên `javax.net.ssl.SSLEngine` của Java, và **OpenSSL-based provider** do Netty tích hợp qua JNI/tcnative (có thể sử dụng OpenSSL hoặc BoringSSL theo loại thư viện native). Một file JAR thêm vào classpath chưa chắc làm native provider hoạt động: hệ điều hành, CPU architecture, ABI, thư viện native, bản phát hành Netty và khả năng nạp JNI đều phải tương thích.

Bài thuộc chương **TLS và bảo mật đường truyền** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Module xây dựng client/server mạng bất đồng bộ với Netty, tìm hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; đặc biệt chú trọng `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` và tránh chặn EventLoop. Bài này tập trung vào **JSSE, OpenSSL và điều kiện đóng gói native**: khi nào nên chọn từng provider, cách build/đóng gói an toàn, sử dụng `SslContext`/`SslHandler` đúng vòng đời, kiểm tra ALPN, SNI, hostname verification/mTLS và xác minh lựa chọn ở môi trường chạy thật.

## 1. TLS trong Netty nằm ở đâu?

TLS hoạt động trên kênh transport, dưới HTTP/WebSocket/custom protocol logic nhưng trên TCP bytes. Trong pipeline Netty, `SslHandler` phải thấy **ciphertext inbound** trước các decoder ứng dụng và phải xử lý **plaintext outbound** trước khi dữ liệu ra socket.

~~~text
                        Netty TCP Channel
                              |
Encrypted TCP inbound         v
                        +------------+
                        | SslHandler |  JSSE hoặc OpenSSL engine
                        +------------+
                              |
                          plaintext
                              v
                      +---------------+
                      | HTTP/codec/   |
                      | frame decoder |
                      +---------------+
                              |
                              v
                      +---------------+
                      | Business logic|
                      +---------------+

Outbound đi chiều ngược:
Business -> app encoder -> SslHandler -> encrypted TCP.
~~~

Ví dụ đặt `SslHandler` đúng thứ tự:

~~~java
SslHandler ssl = sslContext.newHandler(channel.alloc());
channel.pipeline().addFirst("ssl", ssl);

// Các protocol codec đứng SAU TLS ở inbound direction.
channel.pipeline().addLast("applicationDecoder", appDecoder);
channel.pipeline().addLast("applicationHandler", appHandler);
~~~

Đoạn trên minh họa thứ tự, các biến `sslContext`/`channel`/`appDecoder`/`appHandler` do ứng dụng cung cấp. Không đặt HTTP decoder trước `SslHandler` trên listener HTTPS; HTTP parser không hiểu TLS ciphertext.

**TLS có handshake, record framing, encryption, peer certificate verification và close_notify; nó không đồng nghĩa application authentication/authorization.** TLS server certificate giúp client xác thực đúng server khi kiểm tra hostname và chain, nhưng một request hợp lệ qua TLS vẫn cần quyền truy cập riêng.

### Những đối tượng và trách nhiệm

| Thành phần | Trách nhiệm |
|---|---|
| `SslContext` | Cấu hình TLS và tài nguyên có thể được chia sẻ để tạo handler/engine cho nhiều Channel |
| `SslContextBuilder` | Xây dựng context với certificate/key/trust, provider, protocols, ALPN |
| `SslHandler` | Điều phối SSLEngine/TLS record trên ChannelPipeline |
| `SSLEngine` | Giao diện TLS engine; implementation là JSSE hoặc Netty/native engine |
| `SslProvider.JDK` | Chọn JDK/JSSE provider |
| `SslProvider.OPENSSL` | Chọn OpenSSL-based provider khi native engine khả dụng |
| `SslProvider.OPENSSL_REFCNT` | OpenSSL-based context có yêu cầu quản lý reference count |
| `OpenSsl.isAvailable()` | Kiểm tra liệu native OpenSSL provider của Netty đang sử dụng được hay không |
| `OpenSsl.unavailabilityCause()` | Lý do chẩn đoán nếu native provider không khả dụng |
| `SslHandshakeCompletionEvent` | Sự kiện handshake thành công hoặc thất bại |
| `ApplicationProtocolNegotiationHandler` | Điều phối pipeline sau ALPN, ví dụ HTTP/2 và HTTP/1.1 |

`SslContext` thường được khởi tạo ở startup và tái sử dụng; `SslHandler` được tạo **riêng cho từng Channel**. Không tạo một `SslHandler` dùng chung cho tất cả kết nối, vì nó giữ TLS session/engine state.

## 2. JSSE/JDK và OpenSSL có cùng vai trò nhưng khác triển khai

Netty không bắt buộc mọi dịch vụ phải dùng native TLS.

| Khía cạnh | JSSE / `SslProvider.JDK` | OpenSSL / `SslProvider.OPENSSL` |
|---|---|---|
| Engine | Java `SSLEngine` từ JDK/security provider | Engine của Netty tích hợp thư viện native qua JNI/tcnative |
| Phụ thuộc native Netty TLS | Không cần `netty-tcnative` | Cần native runtime phù hợp có thể nạp thành công |
| Khả năng chạy đa nền tảng | Phụ thuộc bản JDK/platform, thường dễ triển khai | Phụ thuộc JAR classifier, OS, CPU, ABI, native deps |
| Quản lý bản vá TLS | Chủ yếu theo JDK/provider được cài | Theo Netty/tcnative + OpenSSL/BoringSSL build được đóng gói |
| Native memory | JDK vẫn có thể dùng native allocations; không bằng 0 | Thêm state native/allocator/SSL engine cần giám sát |
| ALPN, TLS versions, cipher suites | Phụ thuộc JDK/security provider/version | Phụ thuộc bản native library và Netty |
| Hiệu năng | Có thể rất tốt tùy JDK/hardware/workload | Có thể có lợi với một số workload; không bảo đảm nhanh hơn |
| Quản lý triển khai | Ít biến số packaging ngoài JDK | Nhiều biến số runtime và supply chain |
| Refcount | Không yêu cầu release native OpenSSL context như REFCNT variant | `OPENSSL_REFCNT` yêu cầu lifecycle rõ ràng |

### JSSE không đồng nghĩa toàn bộ cryptography viết bằng Java thuần

`JSSE` là API/framework TLS trong Java; underlying security providers có thể sử dụng các tối ưu phần cứng hoặc native code ở các lớp khác. Vì vậy không nên kết luận “JDK luôn chậm” hay “native luôn nhanh” dựa trên nhãn gọi.

### OpenSSL trong Netty không phải chỉ gọi OpenSSL CLI

Khi nói `SslProvider.OPENSSL`, Netty đang dùng **native TLS engine** thông qua JNI, không phải chạy lệnh `openssl s_server` như một process phụ. Các API ứng dụng vẫn là `SslContext`/`SslHandler` và được Netty tích hợp vào EventLoop/pipeline.

### BoringSSL nằm ở đâu?

Một cách phân phối native TLS phổ biến là `netty-tcnative-boringssl-static`: nó đóng gói tcnative tích hợp **BoringSSL** trong artifact native được build sẵn cho platform tương ứng. Đây vẫn là giải pháp **native/JNI**, không phải thư viện Java thuần; “static” chỉ nói về cách đóng gói/linking của thành phần crypto, không làm cho mọi OS/CPU đều dùng được một binary.

Không coi OpenSSL và BoringSSL là cùng một binary hay có cùng lifecycle cập nhật. Các lựa chọn phải được kiểm tra theo **đúng thư viện được nạp ở runtime**.

## 3. Chọn TLS provider bằng SslContextBuilder

Ví dụ tạo server context với key/certificate chain do cấu hình cung cấp:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;
import javax.net.ssl.SSLException;

public final class ServerTls {
    private ServerTls() {}

    public static SslContext create(
            File certificateChainPem,
            File privateKeyPem,
            SslProvider provider) throws SSLException {

        return SslContextBuilder
                .forServer(certificateChainPem, privateKeyPem)
                .sslProvider(provider)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }
}
~~~

`certificateChainPem` cần chứa chain hợp lệ theo yêu cầu TLS và `privateKeyPem` là khóa riêng tương ứng. Các giá trị đường dẫn được cấp từ cấu hình deployment, không từ input của client. Khóa có thể được cung cấp qua keystore/HSM/secret management với API tương ứng; ví dụ PEM chỉ nhằm làm rõ provider selection.

**Không bỏ trống `sslProvider(...)` nếu hạ tầng phải có tính xác định.** Tùy Netty/config, builder có thể chọn provider mặc định dựa trên native availability. Một container được đóng gói khác có thể làm lựa chọn thay đổi. Với chính sách bảo mật/ALPN/compliance đã xác định, chọn provider rõ ràng và fail startup khi điều kiện chưa đủ.

### Lựa chọn provider theo chính sách

~~~java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;

enum TlsMode {
    JDK_ONLY,
    NATIVE_REQUIRED,
    NATIVE_PREFERRED
}

static SslProvider selectProvider(TlsMode mode) {
    return switch (mode) {
        case JDK_ONLY -> SslProvider.JDK;

        case NATIVE_REQUIRED -> {
            if (!OpenSsl.isAvailable()) {
                IllegalStateException error =
                        new IllegalStateException(
                                "Native TLS is required but unavailable");
                Throwable cause = OpenSsl.unavailabilityCause();
                if (cause != null) {
                    error.initCause(cause);
                }
                throw error;
            }
            yield SslProvider.OPENSSL;
        }

        case NATIVE_PREFERRED ->
                OpenSsl.isAvailable()
                        ? SslProvider.OPENSSL
                        : SslProvider.JDK;
    };
}
~~~

Trong production, fallback tự động chỉ nên có khi policy **cho phép** và khả năng cả hai provider đã được kiểm thử; đừng âm thầm fallback từ native sang JDK nếu việc đó đổi ALPN, cipher policy hoặc yêu cầu tuân thủ.

**Native available không đồng nghĩa mọi feature đều hỗ trợ.** `OpenSsl.isAvailable()` xác minh cơ chế native ở mức tổng quát. TLSv1.3, cipher suites, ALPN, OCSP, cipher ordering, hostname verification hoặc loại private key có thể cần kiểm tra thêm trên version thực tế.

### Provider OPENSSL_REFCNT và ownership

`SslProvider.OPENSSL_REFCNT` là lựa chọn cho native SSL context có reference-counted lifecycle trong các Netty 4.x releases hỗ trợ. Khi dùng nó, hãy xác định ai **sở hữu context** và ai chịu trách nhiệm release sau khi tất cả Channel dùng context đã dừng.

~~~text
Application owner
       |
       v
Shared SslContext (OPENSSL_REFCNT)
       |
       +--> SslHandler/SSLEngine của Channel A
       +--> SslHandler/SSLEngine của Channel B
       +--> SslHandler/SSLEngine của Channel C
       |
       v
Stop accepting + drain/close Channels A/B/C
       |
       v
Owner releases SslContext exactly once
~~~

Không release shared context ngay sau `newHandler(...)` vì nhiều Channel có thể còn đang handshake/sử dụng context. Không cố gọi `release()` trên class không implement `ReferenceCounted`. Có thể dùng `ReferenceCountUtil.release(context)` khi lifecycle đã xác định; nó là helper an toàn với object không có reference count, nhưng **không sửa được lỗi release quá sớm**.

## 4. Native TLS khác native transport

Trong cùng hệ sinh thái Netty có nhiều thứ mang chữ “native” nhưng thuộc lớp khác nhau:

| Artifact/feature | Mục đích | Có bắt buộc dùng cùng nhau? |
|---|---|---|
| `netty-tcnative` / `netty-tcnative-boringssl-static` | TLS engine qua JNI | Không phụ thuộc epoll/kqueue |
| `netty-transport-native-epoll` | Transport EventLoop/Channel native Linux | Có thể dùng TLS JDK |
| `netty-transport-native-kqueue` | Transport EventLoop/Channel native trên platform phù hợp | Có thể dùng TLS JDK |
| `NioSocketChannel` / `NioEventLoopGroup` | Java NIO TCP transport | Vẫn có thể sử dụng native OpenSSL TLS |
| `SslHandler` | TLS state trong pipeline | Dùng được với JSSE hoặc native TLS provider |

Một Netty server chạy `NioServerSocketChannel` trên Linux **vẫn có thể dùng `SslProvider.OPENSSL`** nếu tcnative đã được nạp. Ngược lại, server dùng epoll hoàn toàn có thể chọn `SslProvider.JDK`. **Đừng thêm epoll rồi kết luận OpenSSL đã sẵn sàng**; kiểm tra native SSL riêng.

## 5. Điều kiện để native provider hoạt động

Một dependency khai báo trong Maven/Gradle là **điều kiện cần nhưng không đủ**. Native TLS cần toàn bộ chuỗi tương thích:

~~~text
Maven / Gradle dependency
     |
     v
netty-tcnative artifact đúng loại và version
     |
     v
Runtime classpath thực sự chứa JNI resources
     |
     v
OS + CPU architecture + ABI/libc phù hợp
     |
     v
Loader có quyền extract/load native binary
     |
     v
Dependencies/native linker symbols khả dụng
     |
     v
Netty handler/tcnative ABI tương thích
     |
     v
OpenSsl.isAvailable() == true
     |
     v
Selected TLS protocol/cipher/ALPN supported
     |
     v
SslContextBuilder.build() thành công
     |
     v
Real TLS handshake thành công
~~~

### 5.1. Hệ điều hành và CPU architecture

Một native binary build cho `linux-x86_64` không thể mặc nhiên chạy trên `linux-aarch_64`, macOS hoặc Windows. Hãy kiểm tra runtime `os.name`, `os.arch`, container architecture và classifier thực sự được xuất bản cho version tcnative chọn.

Ví dụ matrix cần xác minh:

| Runtime | Những thứ cần khớp |
|---|---|
| Linux x86-64 | Linux native binary đúng architecture, libc/runtime ABI |
| Linux ARM64 | Native binary cho AArch64/ARM64, không copy x86-64 |
| macOS Intel | macOS artifact tương ứng, signing/loader constraints nếu có |
| macOS Apple Silicon | macOS ARM64, không mặc nhiên dùng x86-64 nếu runtime native ARM64 |
| Windows x86-64 | DLL phù hợp kiến trúc và runtime loader |
| Linux musl/Alpine | Cần binary tương thích musl hoặc image/toolchain được hỗ trợ |

**Điểm rất hay gây lỗi:** image Docker `alpine` dùng musl libc, còn binary được build cho glibc. Dù artifact tên “static” và có chứa BoringSSL, nó vẫn có thể phụ thuộc ABI của hệ điều hành và không load được trong container hiện tại. Kiểm tra binary tương thích thực tế, hoặc chọn base image đã được kiểm thử.

### 5.2. JVM architecture và native loader

JVM 64-bit không thể tùy tiện load native library 32-bit. User chạy process cũng cần quyền đọc/extract và hệ thống cần cho phép native loader sử dụng tệp thư viện. Những môi trường bị khóa `noexec` ở temp mount có thể gây lỗi nếu loader extract library vào đó rồi cố load. Cách cấu hình native library workdir/loader phải theo Netty version và policy bảo mật, không khắc phục bằng cách mở quyền nguy hiểm cho cả filesystem.

### 5.3. Phiên bản Netty và netty-tcnative

Không lấy số version của `netty-handler` rồi gán y hệt cho `netty-tcnative`. Hai dòng artifact có thể có versioning/release cadence khác nhau. Hãy chọn **bộ version được phát hành và kiểm thử tương thích**, pin trong dependency management, tránh nhiều bản tcnative khác nhau cùng nằm trên runtime classpath.

Đặc biệt khi Spring/Quarkus/Vert.x hoặc service platform đã mang Netty transitive dependencies, phải biết bản nào thực sự được tải ở runtime. Một native binary có thể load thành công nhưng chức năng API lại không khớp, gây lỗi khó chẩn đoán khi handshake.

### 5.4. Native dynamic dependencies

Nếu dùng một biến thể liên kết động với OpenSSL hệ thống, cần tương thích với thư viện OpenSSL và native runtime mà loader sẽ tìm ở máy/container. Một số cách đóng gói khác tích hợp BoringSSL vào artifact để giảm phụ thuộc `libssl` bên ngoài, nhưng không xóa sạch yêu cầu OS/ABI và JNI.

**Không sửa lỗi load bằng cách download ngẫu nhiên `libssl.so` từ Internet**, bỏ vào `/usr/lib` hoặc vô hiệu hóa kiểm tra chữ ký/bảo mật. Chọn artifact có nguồn đáng tin cậy, bản vá hiện hành, provenance và version phù hợp với OS image.

## 6. Chọn artifact: tcnative và boringssl-static

### 6.1. Static BoringSSL distribution

Một lựa chọn phổ biến:

~~~xml
<dependencies>
    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-handler</artifactId>
        <version>PINNED_NETTY_VERSION</version>
    </dependency>

    <dependency>
        <groupId>io.netty</groupId>
        <artifactId>netty-tcnative-boringssl-static</artifactId>
        <version>PINNED_COMPATIBLE_TCNATIVE_VERSION</version>
        <!-- Để build system lựa chọn runtime platform classifier
             được phát hành và kiểm thử khi cần. -->
    </dependency>
</dependencies>
~~~

**Hai version ở đây cố ý là placeholder**, không phải các giá trị có thể paste để build. Trong dự án thực cần pin version thật, dùng dependency management theo Netty stack và artifact/classifier được phát hành cho OS/architecture mục tiêu. Một số cách phân phối sử dụng artifact chung tập hợp nhiều platform, cách khác dùng classifier riêng; kiểm tra nội dung thực của dependency đã resolve.

Ví dụ một dependency platform-specific khi đã xác minh classifier có sẵn:

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-tcnative-boringssl-static</artifactId>
    <version>PINNED_COMPATIBLE_TCNATIVE_VERSION</version>
    <classifier>linux-x86_64</classifier>
</dependency>
~~~

`linux-x86_64` ở đây chỉ minh họa một loại classifier thường gặp, **không** bảo đảm artifact/version đó có mọi classifier hay tương thích mọi Linux image. Nếu build image multi-arch, build/publish đúng image và dependency theo từng architecture hoặc dùng packaging đa platform đã được kiểm thử.

### 6.2. Dynamic OpenSSL distribution

Các artifact `netty-tcnative` không bundled BoringSSL theo kiểu static có thể cần native OpenSSL library và native dependencies ở host/container, tùy cách build và classifier. Nó có thể phù hợp tổ chức đã có chính sách vá OpenSSL cấp hệ điều hành, nhưng làm tăng trách nhiệm vận hành:

- Version OpenSSL trên host/container có tương thích JNI wrapper?
- Bản vá CVE có được rollout cùng image/library không?
- Loader có chọn đúng `libssl` và `libcrypto`?
- Có conflict với các thư viện native khác trong process?
- Build/runtime architectures có đồng nhất?
- Có test handshake/ALPN/certificates sau mỗi lần cập nhật image?

Không suy luận “dynamic” có nghĩa lúc nào cũng dùng đúng OpenSSL của OS. Tài liệu build/packaging tcnative của phiên bản thực mới quyết định library nào được link và load.

### 6.3. Chỉ dùng JSSE thì cần gì?

Nếu chọn `SslProvider.JDK`, có thể triển khai với Netty handler trên JDK phù hợp mà **không cần netty-tcnative**. Đây thường là baseline tốt cho ứng dụng cần ít biến thể native hơn. Tuy nhiên vẫn cần JDK được vá, security providers đúng cấu hình, trust store/certificate hợp lệ và test ALPN/TLS versions.

## 7. Fat JAR, shading và resource META-INF/native

Các phương thức đóng gói thường gặp: Spring Boot executable JAR, shaded/uber-JAR, phân phối libs directory, Docker image lớp JAR, native-image. Một dependency xuất hiện ở compile classpath chưa bảo đảm loader tìm được native resource trong artifact cuối.

~~~text
Build-time dependency tree
    |
    v
Packaging / shading / repackaging
    |
    +-- Java classes
    +-- META-INF/native/**  <-- native binaries/resources
    +-- Service metadata
    +-- Manifest / module metadata
    |
    v
Runtime classloader extracts native resource
    |
    v
System.load / JNI loader
~~~

### Những lỗi packaging thường gặp

- Exclude nhầm `META-INF/native/**` để giảm dung lượng JAR.
- “Minimize JAR” xóa các class/resource được nạp bằng reflection hoặc native loader.
- Shading/relocation các package JNI-sensitive mà không có quy tắc hỗ trợ của Netty.
- Chồng hai version `netty-tcnative` với binary resources trùng tên.
- Đóng gói chỉ binary x86-64 rồi chạy ARM64.
- Nested-JAR classloader/resource extraction không được test.
- Chỉ thử trong IDE (dependency classpath đầy đủ) mà không thử artifact cuối.
- Docker multi-stage build copy JAR nhưng quên native dependency hoặc OS runtime phù hợp.
- Temp mount không cho extract/load native file do filesystem policy.

**Không có một chỉ dẫn “shade mọi thứ rồi sẽ chạy”** cho tất cả framework. Hãy xây **final artifact đúng như production** rồi chạy smoke test `OpenSsl.isAvailable()` và handshake thật trong chính image đó.

### Hướng tiếp cận an toàn với fat JAR

1. Giữ dependency tree được kiểm soát, tránh trùng Netty versions.
2. Không tự động loại bỏ `META-INF/native/**`.
3. Xác nhận native resources còn trong artifact sau repackaging.
4. Nếu cần relocation, dùng hướng dẫn tương thích của chính Netty/tcnative version.
5. Chạy thử ứng dụng bằng lệnh/entrypoint giống production.
6. Chạy lại trên từng architecture đích.
7. Ghi nhận provenance/SBOM của binary native để có thể vá CVE.
8. Đặt fallback policy rõ thay vì “chạy được với JDK thì bỏ qua native failure” ngoài ý muốn.

### Điều kiện trích xuất native resource

Netty có thể giải nén native library từ classpath xuống một thư mục làm việc rồi dùng native loader để nạp. Một environment có filesystem read-only, mount `noexec` hoặc chặn native extraction có thể làm `OpenSsl.isAvailable()` trả false dù JAR hợp lệ.

Khi giải quyết, chọn thư mục phù hợp quyền tối thiểu và chính sách container, kiểm tra hướng dẫn cấu hình workdir theo version. Không bật quyền root hoặc bỏ sandbox chỉ để tránh một lỗi packaging; ưu tiên image và loader setup được hỗ trợ.

## 8. Docker/Kubernetes: image là một phần của TLS provider

Một nguyên tắc quan trọng: “Build thành công trên laptop” không xác nhận native TLS chạy trên Kubernetes.

~~~text
Developer laptop:
  Windows / macOS, x86_64
  JDK 17
  IDE includes all dependencies

Production:
  Linux container ARM64 or x86_64
  Minimal base image (glibc or musl)
  JDK/JRE runtime image
  Read-only root / noexec temp
  Different cert mount / permissions

=> Native availability can be different.
~~~

### Checklist cho container image

| Hạng mục | Cần kiểm tra |
|---|---|
| Base image | OS, libc, runtime libs phù hợp native binary |
| Architecture | Image/manifest và dependency classifier đúng x86-64/ARM64 |
| JDK runtime | Version/protocols/security policy đã được test |
| Native resources | JAR/image chứa đúng JNI files |
| Loader access | Đủ quyền đọc/extract, không vướng noexec |
| Certificates | Secret mount đúng permission, đúng path |
| Trust roots | Trust store đúng môi trường và được cập nhật |
| Container memory | Cả heap, direct/native TLS context, allocator, stacks |
| Seccomp/AppArmor | Không chặn hành vi loader cần thiết |
| Supply chain | Pin digest, vulnerability scanning, SBOM |
| Startup checks | Log provider, OpenSsl availability, ALPN/protocol support |
| End-to-end check | TLS handshake với hostname/cert validation thực |

### Không gắn cứng đường dẫn Windows/macOS vào Linux container

Tệp chứng chỉ/key cần lấy từ deployment configuration hoặc secret mount với path trong filesystem container. Không commit private key vào source/JAR hoặc in nội dung PEM lên log. Với Secret Manager/HSM, kiểm tra Netty provider hỗ trợ loại `KeyManagerFactory`/engine nào; không phải mọi native provider hỗ trợ cùng key types hoặc hardware key handles.

### Memory trong container

`-Xmx` chỉ giới hạn heap Java, không bao gồm toàn bộ native memory của process. Nhiều TLS connections có thể tiêu thụ direct ByteBuf, native SSL state, TLS packet buffers, thread stack và allocator pools. Với memory limit pod quá thấp, ứng dụng có thể bị OOMKilled mà Java không báo `OutOfMemoryError: Java heap space`.

Phải đo **RSS/container working set**, heap, direct allocator, native engine, số active Channels và peak handshake concurrency. Nếu cần, giới hạn số kết nối/handshake đồng thời, request in-flight và outbound queues; chỉ đổi JSSE → OpenSSL không làm biến mất chi phí tài nguyên.

## 9. ALPN, HTTP/2 và sự khác biệt giữa providers

HTTP/2 qua TLS thường sử dụng **ALPN** (Application-Layer Protocol Negotiation) để hai bên chọn `h2` hoặc `http/1.1` trong TLS handshake. Cả JDK JSSE và native provider có thể hỗ trợ ALPN, nhưng điều này phụ thuộc JDK/provider/native version.

Netty cho phép cấu hình `ApplicationProtocolConfig`:

~~~java
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

static SslContext h2ServerContext(
        File cert, File key, SslProvider provider) throws Exception {

    ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1);

    return SslContextBuilder.forServer(cert, key)
            .sslProvider(provider)
            .protocols("TLSv1.3", "TLSv1.2")
            .applicationProtocolConfig(alpn)
            .build();
}
~~~

Đoạn code cấu hình negotiation, **chưa xây toàn bộ HTTP/2 pipeline**. Ở Netty, sau handshake có thể dùng `ApplicationProtocolNegotiationHandler` để chọn `Http2FrameCodec` hoặc `HttpServerCodec` đúng protocol:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;

final class AlpnRouter extends ApplicationProtocolNegotiationHandler {

    AlpnRouter() {
        super(ApplicationProtocolNames.HTTP_1_1);
    }

    @Override
    protected void configurePipeline(
            ChannelHandlerContext ctx, String protocol) {

        if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
            ctx.pipeline().addLast(
                    "h2Codec",
                    Http2FrameCodecBuilder.forServer().build());

            // Production: add multiplexing + stream handlers
            // ở vị trí phù hợp trước khi nhận request.
            return;
        }

        if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
            ctx.pipeline().addLast(
                    "http1Codec", new HttpServerCodec());

            // Production: add bounded HTTP aggregator/router.
            return;
        }

        throw new IllegalStateException(
                "Unsupported negotiated ALPN: " + protocol);
    }
}
~~~

Đây là **mẫu chọn codec**, chưa phải full HTTP/2/HTTP/1.1 server: cần stream multiplexing, handlers và protocol policy phù hợp. `ApplicationProtocolNegotiationHandler` phải đứng sau `SslHandler` trên inbound path, và không được gửi HTTP response trước khi biết protocol đã được thương lượng.

### Không chỉ kiểm tra isAvailable

- JDK 17 có JSSE/ALPN tiêu chuẩn, nhưng provider/config cụ thể vẫn quyết định khả năng.
- Native library cũ có thể thiếu version/protocol/cipher mà service yêu cầu.
- Hai provider có thể có danh sách cipher suites, defaults và behavior khác nhau.
- HTTP/2 có quy tắc TLS/cipher/h2 negotiation; không để fallback tạo connection “TLS có rồi thì cứ gửi HTTP/2” sai giao thức.
- **ALPN negotiation success** không thay authorization và cũng không bảo đảm HTTP/2 codec được cài đúng.

Ví dụ nếu server yêu cầu HTTP/2-only nhưng `AlpnRouter` mặc định fallback `http/1.1`, policy đang cho phép một giao thức khác mong muốn. Dùng configuration rõ ràng và reject nếu protocol khác với yêu cầu của endpoint.

## 10. SNI: chọn chứng chỉ theo hostname, không theo IP socket

Khi một listener HTTPS phục vụ nhiều domain, server có thể dùng **SNI (Server Name Indication)** trong ClientHello để chọn `SslContext`/chứng chỉ phù hợp. Netty có `SniHandler` với domain mapping.

~~~text
Client connects TCP to 203.0.113.10:443
             |
             v
TLS ClientHello includes SNI: api.example.test
             |
             v
SniHandler
    |
    +-- api.example.test -> SslContext A (certificate A)
    |
    +-- dashboard.example.test -> SslContext B (certificate B)
    |
    +-- fallback -> configured default SslContext
             |
             v
TLS handshake / ALPN / application pipeline
~~~

SNI **không phải authentication**, và client có thể tự khai báo SNI. Nó giúp server chọn chứng chỉ và cấu hình TLS cho domain, nhưng authorization của HTTP request vẫn phải được thực hiện theo authenticated identity/Host policy.

Một mẫu cấu hình:

~~~java
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.util.DomainNameMapping;
import io.netty.util.DomainNameMappingBuilder;

static SniHandler newSniHandler(
        SslContext defaultContext, SslContext apiContext) {

    DomainNameMapping<SslContext> contexts =
            new DomainNameMappingBuilder<>(defaultContext)
                    .add("api.example.test", apiContext)
                    .build();

    return new SniHandler(contexts);
}
~~~

Nếu dùng SNI, thường đặt `SniHandler` ở đầu pipeline **thay cho một `SslHandler` cố định ban đầu**, vì nó sẽ chọn context và lắp SSL handler trong quá trình xử lý ClientHello. Không lắp cả `SslHandler` cố định và `SniHandler` cho cùng TLS layer một cách chồng chéo.

**Vòng đời quan trọng:** mapping giữ các contexts nhiều Channel sử dụng. Nếu dùng `OPENSSL_REFCNT`, không release context trong mapping khi vẫn còn kết nối hoặc handshake sử dụng. Khi xoay chứng chỉ, tạo context mới, đổi mapping an toàn, drain references cũ và release theo ownership, không đổi private key đang dùng dưới chân engine.

## 11. TLS client: trust chain và hostname verification

Với HTTPS/TLS client, chỉ **mã hóa** dữ liệu mà không xác thực certificate/hostname có thể cho phép man-in-the-middle. Phải làm cả hai:

1. Xác minh certificate chain tới trust anchors phù hợp.
2. Xác minh certificate đúng **DNS hostname đích** mà application định kết nối.

Khi dùng Netty client context:

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;

import javax.net.ssl.SSLParameters;

static SslHandler createVerifiedClientHandler(
        SslContext clientContext,
        io.netty.buffer.ByteBufAllocator allocator,
        String expectedDnsHost,
        int port) {

    // peerHost hỗ trợ SNI/host-bound TLS behavior.
    SslHandler handler = clientContext.newHandler(
            allocator, expectedDnsHost, port);

    SSLParameters params = handler.engine().getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    handler.engine().setSSLParameters(params);

    return handler;
}
~~~

`expectedDnsHost` phải là host mục tiêu do ứng dụng tin cậy hoặc đã chọn theo policy, không phải một hostname tùy ý lấy từ response. Khi kết nối tới IP nhưng yêu cầu certificate cho DNS host, phải truyền đúng expected DNS host và điều phối connect address riêng. Việc SNI và endpoint identification được hỗ trợ trên native engine có thể phụ thuộc Netty/version, nên cần **test bằng certificate sai hostname với đúng provider**.

Ví dụ tạo client context:

~~~java
SslContext clientContext = SslContextBuilder
        .forClient()
        .sslProvider(SslProvider.JDK) // Hoặc native đã kiểm chứng.
        .protocols("TLSv1.3", "TLSv1.2")
        .build();
~~~

`forClient()` không tự chứng minh “hostname verification đã được bật” trên mọi API và provider. Hãy thiết lập endpoint identification, giữ host context đúng và test chứng chỉ mismatch. Không tắt hostname verification để xử lý một certificate hết hạn hoặc sai SAN; sửa certificate/trust policy thay vì làm client tin mọi peer.

### Không dùng InsecureTrustManagerFactory trong production

~~~java
// CỐ Ý KHÔNG DÙNG TRONG PRODUCTION:
// .trustManager(InsecureTrustManagerFactory.INSTANCE)
~~~

Việc tin mọi certificate làm TLS chỉ còn mã hóa mà không xác thực server. Một attacker kiểm soát đường mạng có thể mạo danh endpoint với certificate bất kỳ. Với hệ thống nội bộ, hãy dùng CA nội bộ hoặc pin/trust policy được quản lý, không dùng trust-all.

## 12. mTLS: xác thực client certificate qua TLS

Với **mutual TLS**, server ngoài việc trình certificate của mình còn yêu cầu client trình certificate hợp lệ. Netty `SslContextBuilder` hỗ trợ `ClientAuth.REQUIRE` cho server:

~~~java
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

static SslContext mtlsServer(
        File serverChain,
        File serverPrivateKey,
        File trustedClientCa,
        SslProvider provider) throws Exception {

    return SslContextBuilder
            .forServer(serverChain, serverPrivateKey)
            .sslProvider(provider)
            .trustManager(trustedClientCa)
            .clientAuth(ClientAuth.REQUIRE)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
}
~~~

Phía client cần certificate/key của mình để server xác minh:

~~~java
static SslContext mtlsClient(
        File clientChain,
        File clientPrivateKey,
        File trustedServerCa,
        SslProvider provider) throws Exception {

    return SslContextBuilder
            .forClient()
            .sslProvider(provider)
            .trustManager(trustedServerCa)
            .keyManager(clientChain, clientPrivateKey)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
}
~~~

Phải **xác minh subject/SAN/issuer của client certificate và ánh xạ tới principal/quyền cụ thể**. `ClientAuth.REQUIRE` không có nghĩa mọi certificate do CA nội bộ cấp đều có quyền gọi mọi API. Cần policy về certificate revocation, expiry, rotation, authorization và audit, tùy môi trường.

Trong hệ thống rất lớn, mTLS handshake có thêm CPU/certificate validation cost. Giới hạn handshake concurrency, timeout và logging để tránh connection flood; không chặn EventLoop bằng truy vấn DB đồng bộ khi xác minh identity.

## 13. Ví dụ Netty 4.x: TLS echo server với provider xác định

Ví dụ dùng Java 17 và Netty 4.x, cố ý bind **loopback** để minh họa lựa chọn provider mà không mở dịch vụ công cộng. Phần khởi tạo lấy `SslContext` từ `ServerTls.create(...)` ở mục 3; mỗi Channel có `SslHandler` riêng. Echo xử lý **TCP byte stream**, không giả định ranh giới message.

### 13.1. Quan sát handshake bằng user event

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class HandshakeObserver extends ChannelInboundHandlerAdapter {

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent tls) {
            if (!tls.isSuccess()) {
                // Production: metric handshake failures theo reason code;
                // log có sampling, không ghi secret hoặc private key.
                ctx.close();
            } else {
                // TLS đã handshake xong. Application auth/authorization
                // vẫn là bước độc lập, không tự động cấp quyền.
            }
        }

        ctx.fireUserEventTriggered(event);
    }
}
~~~

`SslHandshakeCompletionEvent` là tín hiệu TLS handshake, không phải HTTP request hợp lệ hay xác thực application user. Khi có mTLS, certificate có thể được xác minh bởi trust manager, nhưng server vẫn phải ánh xạ certificate identity thành principal có quyền phù hợp.

**Không dùng `sslHandler.handshakeFuture().sync()` trong EventLoop callback.** Nó có thể block chính thread cần nhận/gửi TLS handshake records. Dùng listener hoặc event bất đồng bộ; chỉ thread startup/control mới nên chờ `sync()` khi cần.

### 13.2. Echo bytes với reference counting đúng

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class TlsByteStreamEcho
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {

        // Auto-release inbound sau callback.
        // Retained view sống độc lập đủ lâu cho outbound write.
        ctx.writeAndFlush(inbound.retainedDuplicate())
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

TLS record boundaries không trở thành message boundaries của ứng dụng. Handler trên echo những bytes nhận được qua TLS; nếu muốn gửi gói ứng dụng có length prefix, hãy đặt frame decoder/encoder **sau `SslHandler`**.

`SimpleChannelInboundHandler` auto-release inbound `ByteBuf`. `retainedDuplicate()` tăng reference để outbound write vẫn hợp lệ; không tự release retained view ngay sau `writeAndFlush` vì ownership đã chuyển cho Netty outbound pipeline.

### 13.3. Bootstrap, handshake timeout và shutdown context

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.io.File;

public final class TlsEchoServer {
    private TlsEchoServer() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Need certificate-chain.pem and private-key.pem");
        }

        // Baseline JDK: không đòi netty-tcnative.
        // Với native-required, gọi selectProvider(...) và fail-fast.
        SslProvider provider = SslProvider.JDK;

        SslContext tlsContext = ServerTls.create(
                new File(args[0]), new File(args[1]), provider);

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        ChannelGroup clients =
                new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
        Channel listener = null;

        try {
            listener = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            clients.add(ch);

                            SslHandler ssl =
                                    tlsContext.newHandler(ch.alloc());
                            ssl.setHandshakeTimeoutMillis(10_000);

                            ChannelPipeline p = ch.pipeline();
                            p.addLast("ssl", ssl);
                            p.addLast("tlsEvent",
                                    new HandshakeObserver());
                            p.addLast("echo",
                                    new TlsByteStreamEcho());
                        }
                    })
                    .bind("127.0.0.1", 8443)
                    .sync()  // Chỉ chờ tại startup/main thread.
                    .channel();

            System.out.println("TLS echo: 127.0.0.1:8443");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().sync();
            }

            // Child Channels phải kết thúc trước khi release
            // context native có refcount.
            clients.close().awaitUninterruptibly();
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();

            // JDK/plain objects: no-op; OPENSSL_REFCNT:
            // context owner release đúng một lần.
            ReferenceCountUtil.release(tlsContext);
        }
    }
}
~~~

Đây là **mẫu học tập**, không phải server production hoàn chỉnh. Nó chưa có application auth, connection/handshake quota, bounded application queue hoặc graceful business drain. `ChannelGroup.close().awaitUninterruptibly()` dùng ở startup/control thread, không đặt trong EventLoop callback.

`SslContext` được tạo **một lần ở startup**, tái sử dụng bởi nhiều Channel. `SslHandler`/engine được tạo **riêng cho từng child Channel** vì chứa TLS session state và negotiated keys. Không khởi tạo context riêng cho mỗi accept; thao tác đó tốn CPU/native memory và khó cleanup.

Nếu dùng `OPENSSL_REFCNT`, lifecycle phải được kiểm chứng theo đúng Netty version; `ReferenceCountUtil.release(context)` không tự giải quyết việc một Channel vẫn giữ tham chiếu. Với SNI mapping và hot reload certificate, có thể có nhiều generations của context cùng tồn tại; release từng generation khi không còn Channel nào dùng nó.

## 14. Handshake timeout, close_notify và hủy kết nối

TLS handshake có thể bị kéo dài bởi client mạng chậm, máy bị overload hoặc người gửi ác ý. Một TLS connection chưa hoàn tất vẫn tiêu thụ TCP socket, Channel, state và CPU.

~~~text
TCP accept
    |
    v
Admission (global/per-source quota)
    |
    v
SslHandler handshake
    |
    +---- fail / timeout ----> close Channel, trả quota lease
    |
    +---- success ----------> protocol/ALPN, user authentication
    |
    v
Application data
    |
    v
TLS close_notify / transport close
    |
    v
ChannelInactive -> cleanup
~~~

Nên có **giới hạn số concurrent handshakes**, timeout và rate limit trước khi thực hiện công việc như mTLS authorization hoặc query backend. `ssl.setHandshakeTimeoutMillis(10_000)` trong ví dụ chỉ là ngưỡng minh họa, cần điều chỉnh theo RTT và SLA. Không dùng timeout như một cách thay thế resource budgets.

### TLS close_notify không phải chỉ TCP close

TLS có `close_notify` để báo kết thúc dữ liệu đã mã hóa. `SslHandler` quản lý TLS record/engine shutdown tùy Netty/provider; gọi `ctx.close()` ở application level không nên bị hiểu là luôn hoàn tất một close-notify exchange lý tưởng.

Với normal shutdown, hãy xác định hành vi drain, pending writes, close_notify flush deadline và peer read timeout. Với fatal security/protocol error có thể đóng nhanh hơn. Không tự ghi các bytes TLS alert trong business handler và không chờ TLS close future trên EventLoop.

### Error event không phải luôn một cuộc tấn công

Handshake failure có thể do certificate hết hạn, SAN sai, mTLS thiếu client cert, cipher/protocol mismatch, ALPN bất tương thích, plaintext gửi vào TLS port hoặc abrupt disconnect. Phân loại lỗi với metrics/log sampling; đừng coi mọi failure là malicious để rồi vô tình chặn client hợp lệ.

## 15. Hiệu năng và memory: native có nhanh hơn JSSE không?

**Không có câu trả lời chung.** Native OpenSSL/BoringSSL có thể mang lợi thế ở một số workload; JDK/JIT/hardware crypto hiện đại cũng có thể cho hiệu năng tốt. Các yếu tố quan trọng:

| Biến số | Ảnh hưởng |
|---|---|
| TLS 1.2/1.3 và cipher | Đường code handshake/record khác nhau |
| CPU hỗ trợ AES-NI/ARM crypto | AES-GCM vs ChaCha20 có trade-off khác |
| RSA/ECDSA và certificate chain | Chi phí ký/xác minh handshake |
| Số concurrent handshakes | CPU burst, native state, latency |
| Connection lifetime | Chi phí handshake có được amortize không |
| TLS record/message size | Nhiều record nhỏ tạo overhead |
| JDK/provider/native version | Intrinsics, bugs, feature support |
| Heap vs direct ByteBuf | Memory copy/allocator pressure |
| EventLoop count | Lịch chạy và contention |
| Network RTT/bandwidth | Bottleneck có thể không ở TLS |
| ALPN/http2 multiplexing | Nhiều streams cùng connection |
| mTLS/rotation | Trust validation và cert lifecycle |

Cần benchmark **cùng protocol, cipher, payload mix và môi trường**. Không so “JSSE trên laptop debug” với “OpenSSL trên production build”.

### Memory không chỉ có heap

~~~text
TLS server process memory
  |
  +--> Java heap: Channel objects, app sessions, handlers
  +--> Direct ByteBuf memory / Netty pools
  +--> Native SSL engine state and working buffers
  +--> TLS packet/application buffers
  +--> TLS session caches / security provider state
  +--> Thread stacks and event-loop allocations
  +--> Application queues and backend buffers
~~~

`-Xmx` không giới hạn toàn bộ native/direct memory. Trong container, process có thể bị OOMKilled khi RSS vượt memory limit dù Java heap chưa đầy. Theo dõi active TLS Channels, heap/direct/native allocations, allocator pools, RSS, EventLoop lag và outbound pending bytes.

### Backpressure vẫn cần sau khi bật TLS

`Channel.isWritable()` và `WriteBufferWaterMark` có thể báo áp lực outbound Netty, nhưng không tự ngăn application tạo triệu `ByteBuf` trước khi kiểm tra. Dùng bounded producer queues và giới hạn request/work-in-flight. TLS records có overhead; số plaintext bytes, ciphertext bytes và bytes trong socket buffer là các số đo khác nhau.

**Không block EventLoop** bằng `handshakeFuture().sync()`, JDBC blocking hay file I/O khi khởi tạo SSL contexts per Channel. Với delegated tasks của JSSE, cấu hình executor/Netty API theo đúng version, có giới hạn và giữ handshake ordering.

## 16. Công cụ chẩn đoán native TLS ở runtime

Để xác minh runtime chứ không chỉ Maven classpath, dùng `OpenSsl.isAvailable()` và `OpenSsl.unavailabilityCause()`.

~~~java
import io.netty.handler.ssl.OpenSsl;

public final class NativeTlsProbe {

    public static void main(String[] args) {
        boolean available = OpenSsl.isAvailable();

        System.out.println(
                "Netty native TLS available: " + available);

        if (available) {
            System.out.println(
                    "Native TLS version: " + OpenSsl.versionString());
        } else {
            Throwable cause = OpenSsl.unavailabilityCause();
            System.out.println(
                    "Unavailable cause: " +
                    (cause == null
                        ? "not reported"
                        : cause.getClass().getName()
                          + ": " + cause.getMessage()));
        }
    }
}
~~~

Nên chạy probe **trong final image/JAR và entrypoint production**. Không chỉ chạy trong IDE, nơi classpath, OS và native loader environment có thể khác hoàn toàn. `OpenSsl.isAvailable()` kiểm tra provider chung, **chưa** chứng minh TLS 1.3, ALPN, cipher suite hoặc certificate/key cụ thể đều dùng được.

| Hiện tượng | Nguyên nhân có thể | Xử lý |
|---|---|---|
| `OpenSsl.isAvailable() == false` | JNI artifact thiếu/incompatible/loader error | Xem unavailability cause, classifier và image |
| `UnsatisfiedLinkError` | Native binary hoặc dependency không load | Kiểm tra architecture, ABI, loader paths |
| `GLIBC_... not found` | Image libc không khớp binary | Dùng image/native build tương thích |
| Wrong ELF class/machine | JDK/native không cùng 32/64-bit hoặc CPU | Align architecture/image/classifier |
| `Permission denied` khi load | File extraction/workdir/noexec restriction | Cấu hình workdir và quyền tối thiểu |
| Classpath có nhiều Netty/tcnative versions | Linkage/ABI conflict | Pin/exclude dependencies rõ |
| `SslContextBuilder.build()` thất bại | Key/cert/cipher/protocol/provider mismatch | Kiểm tra cấu hình và khả năng provider |
| Native available trong IDE, false trong Docker | Artifact/image/runtime khác nhau | Test final artifact trong container |
| TLS handshake báo `handshake_failure` | Cert/mTLS/cipher/protocol/ALPN mismatch | Test peer/provider thực, diagnostics sampled |
| Native bật rồi RSS tăng mạnh | SSL state/queues/allocator/reference leak | Đo active Channels, direct/native/RSS và cleanup |
| h2 không được negotiate | ALPN hoặc peer protocol config sai | Kiểm tra ALPN result và routing |

### Không sửa native load failure bằng cách nới lỏng TLS

Không tắt hostname verification, dùng trust-all, hạ xuống SSLv3/TLSv1, chuyển TLS listener thành plaintext hoặc tải `libssl.so` từ nguồn không xác thực. Phải sửa binary/ABI/loader hoặc policy fallback được phê duyệt và kiểm thử.

Nếu chỉ JDK provider được phép, **không cần** thêm tcnative để có TLS. Nếu native-required, fail-fast tại startup và báo rõ dependency/runtime issue thay vì fallback lặng lẽ.

## 17. Kiểm thử chọn provider bằng JUnit 5

Tách policy selection khỏi business server để xác minh dễ dàng:

~~~java
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslProvider;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TlsProviderSelectionTest {

    @Test
    void jdkOnlyKhongCanNative() {
        assertEquals(
                SslProvider.JDK,
                selectProvider(TlsMode.JDK_ONLY));
    }

    @Test
    void nativeRequiredPhaiAvailableHoacFail() {
        if (OpenSsl.isAvailable()) {
            assertEquals(
                    SslProvider.OPENSSL,
                    selectProvider(TlsMode.NATIVE_REQUIRED));
        } else {
            assertThrows(
                    IllegalStateException.class,
                    () -> selectProvider(TlsMode.NATIVE_REQUIRED));
        }
    }

    @Test
    void nativePreferredFallbackTheoPolicy() {
        assertEquals(
                OpenSsl.isAvailable()
                    ? SslProvider.OPENSSL
                    : SslProvider.JDK,
                selectProvider(TlsMode.NATIVE_PREFERRED));
    }
}
~~~

`TlsMode` và `selectProvider(...)` là khai báo ở mục 3; khi đưa vào project cần đặt chúng trong class/helper có visibility phù hợp. Test trên xác minh policy, **không** chứng minh native engine handshake được với certificate thật.

### 17.1. Tạo JDK SslContext trong test

~~~java
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.ssl.util.SelfSignedCertificate;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkTlsContextTest {

    @Test
    void jdkProviderTaoServerEngine() throws Exception {
        SelfSignedCertificate cert =
                new SelfSignedCertificate("localhost");

        SslContext context = null;
        try {
            context = SslContextBuilder
                    .forServer(
                            cert.certificate(), cert.privateKey())
                    .sslProvider(SslProvider.JDK)
                    .protocols("TLSv1.3", "TLSv1.2")
                    .build();

            SslHandler ssl = context.newHandler(
                    UnpooledByteBufAllocator.DEFAULT);

            assertFalse(ssl.engine().getUseClientMode());
            ssl.engine().closeOutbound();
        } finally {
            ReferenceCountUtil.release(context);
            cert.delete();
        }
    }
}
~~~

`SelfSignedCertificate` chỉ thích hợp cho test/demo; test có thể phụ thuộc khả năng tạo certificate của JDK hoặc thư viện test/provider hiện diện. Trong production cần certificate chain/CA đúng và secret management. Đây là test xây context/engine, **chưa** chạy TLS handshake.

### 17.2. EmbeddedChannel test handshake state, không giả mạo đã test cryptography

Có thể unit-test logic ứng dụng sau handshake bằng một gate:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.util.ReferenceCountUtil;

final class TlsReadyGate extends ChannelInboundHandlerAdapter {
    private boolean ready;

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) {
        if (event instanceof SslHandshakeCompletionEvent e) {
            ready = e.isSuccess();
            if (!ready) {
                ctx.close();
            }
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void channelRead(
            ChannelHandlerContext ctx, Object msg) {
        if (!ready) {
            ReferenceCountUtil.release(msg);
            ctx.close();
            return;
        }
        ctx.fireChannelRead(msg);
    }
}
~~~

JUnit 5/`EmbeddedChannel`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import org.junit.jupiter.api.Test;

import javax.net.ssl.SSLHandshakeException;
import static org.junit.jupiter.api.Assertions.*;

class TlsReadyGateTest {

    @Test
    void dataTruocHandshakeBiRelease() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());
        ByteBuf input =
                Unpooled.wrappedBuffer(new byte[] {1, 2});

        try {
            ch.writeInbound(input);
            assertFalse(ch.isActive());
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void dataSauHandshakeDuocForward() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());

        try {
            ch.pipeline().fireUserEventTriggered(
                    SslHandshakeCompletionEvent.SUCCESS);

            ByteBuf input =
                    Unpooled.wrappedBuffer(new byte[] {3, 4});
            assertTrue(ch.writeInbound(input));

            ByteBuf forwarded = ch.readInbound();
            assertSame(input, forwarded);
            forwarded.release();
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void handshakeFailureDongChannel() {
        EmbeddedChannel ch =
                new EmbeddedChannel(new TlsReadyGate());

        try {
            ch.pipeline().fireUserEventTriggered(
                    new SslHandshakeCompletionEvent(
                            new SSLHandshakeException(
                                    "test-only handshake rejection")));
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test tự phát `SslHandshakeCompletionEvent`, nên **không** kiểm chứng wire TLS, native loader, cipher hoặc certificate verification. Nó kiểm tra application event handling/ownership. Trong pipeline thật, `SslHandler` thường chỉ đưa plaintext lên business handler sau handshake; gate ở đây bổ sung defense-in-depth và test lifecycle.

## 18. Integration test TLS thật: JDK và OpenSSL interop

Một test loopback cần:

1. Tạo server certificate có SAN đúng hostname thử nghiệm (`localhost`).
2. Server dùng `SslContext` với provider cần kiểm tra.
3. Client có trust roots tương ứng, **không dùng trust-all**.
4. Client truyền expected DNS host vào `newHandler(alloc, host, port)` và bật `HTTPS` endpoint identification theo API/provider thực tế.
5. Chờ `SslHandshakeCompletionEvent` hoặc handshake future bất đồng bộ.
6. Sau success gửi application bytes và xác minh echo/HTTP response.
7. Test wrong hostname, unknown CA, expired certificate, missing mTLS client cert — phải fail an toàn.
8. Test ALPN chọn `h2`/`http/1.1` và pipeline routing sau handshake.
9. Test SNI chọn certificate đúng khi listener đa domain.
10. Test handshake timeout, abrupt disconnect và cleanup native context.
11. Test hai chiều TLS 1.2/1.3, cipher mà policy cho phép.
12. Chạy trong **final JAR/container**, trên OS/CPU architecture thực tế.

| Server | Client | Ý nghĩa |
|---|---|---|
| JDK | JDK | Baseline về trust, hostname, cipher |
| Native | JDK | Interop OpenSSL/BoringSSL ↔ JSSE |
| JDK | Native | Khả năng native client ALPN/SNI/hostname |
| Native | Native | Kiểm tra native engine cả hai hướng |
| JDK/native + mTLS | JDK/native client cert | Certificate validation + authorization |
| JDK/native + h2 | h2-capable client | ALPN result và HTTP/2 frames |
| Bất kỳ | Wrong hostname/cert | Fail handshake đúng chính sách |
| Bất kỳ | Client handshake chậm | Timeout và release resources |

Không dùng `OpenSsl.isAvailable()` làm thay thế cho những bài test này. Nó chỉ là bước kiểm tra đầu tiên; nhiều lỗi xảy ra khi tạo context, chọn cipher, verify chain hoặc bắt đầu TLS handshake thật.

## 19. FIPS, secret management và native-image

### FIPS không tự động có chỉ vì dùng OpenSSL

Nếu yêu cầu tuân thủ FIPS/crypto module certification, phải có chứng cứ về **module/build được chứng nhận**, version, approved mode, cryptographic boundary và algorithm policy. `SslProvider.OPENSSL` hay một artifact BoringSSL không tự bảo đảm tuân thủ FIPS.

Không dùng tên provider làm bằng chứng compliance. Với security invariant, chọn cấu hình/crypto module đã được xác nhận trong kiến trúc, fail startup nếu môi trường không phù hợp và ghi nhận audit evidence.

### Private keys, trust và rotation

- Không commit private key vào repository/JAR.
- Không log PEM, keystore password, token.
- Dùng secret mount/HSM/keystore có quyền tối thiểu.
- Tránh nạp private key mỗi connection.
- Khi certificate/CA rotation, tạo context mới, thay mapping ở thời điểm có kiểm soát.
- Giữ context cũ cho các Channel đang sử dụng, sau khi drain mới release native reference.
- Kiểm tra cross-tenant boundaries của SNI/authorization.
- Xác minh SAN và trust path bằng integration tests trước khi rollout.

### Native-image khác netty-tcnative

`netty-tcnative` cung cấp JNI TLS provider cho ứng dụng JVM. `native-image` (AOT binary) là cơ chế build ứng dụng thành executable OS, có các hạn chế/điều kiện khác về reflection, resources và JNI. Hai khái niệm **không đồng nghĩa**; muốn dùng native OpenSSL trong native-image phải kiểm tra thêm support/toolchain/runtime của framework và Netty version.

## 20. Case study: đổi Docker base image làm native TLS biến mất

Một service Netty dùng OpenSSL-based provider trên Linux. Đội vận hành chuyển container base image từ Debian/Ubuntu sang Alpine nhằm giảm dung lượng. CI vẫn build JAR thành công, nhưng pod mới báo:

~~~text
Netty native TLS available: false
UnsatisfiedLinkError: native library could not be loaded
~~~

Nguyên nhân có thể:

1. JAR và Java classes đều còn.
2. Base image mới dùng **musl**, còn native library cũ yêu cầu **glibc**.
3. JNI loader không nạp được binary hoặc phụ thuộc runtime.
4. Nếu service có native-required policy, startup fail; nếu fallback không kiểm soát, provider có thể đổi âm thầm sang JDK.
5. Khác provider có thể kéo theo khác biệt về ALPN/cipher/CPU/RSS.

Cách khắc phục:

- Xác định architecture/ABI/libc của image mới.
- Chọn binary/classifier hợp lệ hoặc quay lại image đã kiểm chứng.
- Test `OpenSsl.isAvailable()` và handshake/ALPN trong final image.
- Pin dependency versions và SBOM/certificate resources.
- Không copy ngẫu nhiên `libssl.so`/`libc.so` vào container.
- Dùng canary và readiness check cho chức năng TLS thật; không chỉ test TCP port mở.
- Nếu fallback JDK được phép, ghi lại provider thực tế và đo tính tương đương chức năng/hiệu năng.

**Bài học:** thay Docker base image cũng là thay điều kiện vận hành của TLS provider, không chỉ thay dung lượng image.

## 21. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Có tcnative JAR thì cho rằng native luôn chạy | JNI loader/ABI có thể fail | `OpenSsl.isAvailable()` trong final runtime |
| Dùng Linux x86-64 native lib cho ARM64 | Architecture mismatch | Platform artifact/image đúng |
| Dùng binary glibc trên musl không kiểm tra | Native load failure | Image hoặc build phù hợp |
| Shade JAR và xóa `META-INF/native` | Resource loading lỗi | Giữ resources và test artifact cuối |
| Hai bản Netty/tcnative trên classpath | ABI/linkage conflict | Align dependency management |
| Native optional nhưng để fallback mập mờ | Môi trường khác hành vi | Chọn JDK_ONLY/NATIVE_REQUIRED/PREFERRED |
| Dùng `OPENSSL_REFCNT` rồi không release | Native context leak | Owner release sau khi đóng Channels |
| Release context ngay trong `initChannel` | Use-after-release khi handshake | Shared context lifecycle rõ |
| Tạo `SslContext` per-connection | Tốn CPU/memory, khó cleanup | Tạo một lần/bootstrap hoặc theo generation |
| Chia sẻ `SslHandler` giữa các Channel | Trộn TLS session state | Handler mới cho mỗi Channel |
| Đặt HTTP codec trước TLS | Decode ciphertext thành HTTP | `SslHandler` đầu inbound pipeline |
| Dùng trust-all để chữa lỗi certificate | MITM | Trust chain + hostname verification |
| Có SNI là nghĩ đã auth user | SNI do client khai báo | App authentication/authorization |
| mTLS cert hợp lệ là cho mọi quyền | Role/tenant không được kiểm | Mapping principal và ACL |
| Chỉ đo heap khi dùng native SSL | Bỏ sót direct/native/RSS | Giám sát process memory |
| Chặn EventLoop bằng handshakeFuture.sync() | Stall hoặc deadlock | Async listener/event |
| Tưởng epoll tự cung cấp native SSL | Sai tầng dependency | Tcnative riêng |
| Chọn OPENSSL là mặc nhiên FIPS | Không có evidence compliance | Module certification và approved mode |
| Coi TLS handshake là business ACK | Sai semantics | Response/idempotency ở application |
| Hạ TLS xuống protocol cũ vì handshake fail | Mất bảo mật | Sửa client/provider/cert hợp lệ |

## 22. Checklist triển khai

- Đã chọn `SslProvider` rõ ràng và có fallback policy hợp lệ?
- Đã kiểm tra `OpenSsl.isAvailable()` trong chính image cuối?
- Đã kiểm tra certificate/key/trust phù hợp provider, hỗ trợ TLSv1.2/TLSv1.3 theo policy?
- Có test ALPN h2, hostname verification và SNI nếu sử dụng?
- Có mTLS test client certificate nếu yêu cầu?
- Native classifier đúng OS/arch/ABI/libc?
- `META-INF/native` còn trong final shaded/fat JAR?
- Netty/tcnative versions có được pin và kiểm thử tương thích?
- Container filesystem/loader permissions có đúng chính sách an toàn?
- Có test cross-provider handshake trong image thật?
- Có khởi tạo `SslContext` ở startup và `SslHandler` riêng mỗi Channel?
- `SslHandler` có đứng trước application codec?
- Nếu `OPENSSL_REFCNT`, ai release shared context và vào thời điểm nào?
- Có handshake timeout, concurrent handshake limit và connection admission?
- EventLoop có tránh blocking certificate/DB/file I/O?
- Có bounded outbound producer/queue và backpressure?
- Có monitor RSS, heap/direct/native, EventLoop latency và handshake failures?
- Có quy trình certificate rotation/CA update và rollback?
- Có SBOM/CVE scanning cho OpenSSL/BoringSSL/native distribution?
- Có test close_notify/shutdown, disconnect giữa handshake và reference cleanup?
- Nếu yêu cầu FIPS, có evidence compliance cụ thể?
- Có canary rollout và alert khi provider/ALPN khác cấu hình dự kiến?
- Không dùng trust-all hoặc tắt hostname validation ở production?

### Câu hỏi tự kiểm tra

1. **JSSE trong Netty là gì?** TLS dựa trên Java `SSLEngine`/security provider.
2. **OpenSSL provider trong Netty được tích hợp qua đâu?** JNI/tcnative.
3. **Chọn JDK provider có cần netty-tcnative không?** Không.
4. **`OpenSsl.isAvailable()` phản ánh điều gì?** Native TLS provider đang khả dụng ở runtime.
5. **Native available có đủ xác minh TLS 1.3/ALPN/cert support không?** Không.
6. **BoringSSL-static có chạy trên mọi OS/arch không?** Không, vẫn cần binary/ABI tương thích.
7. **Vì sao Alpine có thể gây lỗi với artifact Linux cũ?** Khác biệt musl/glibc.
8. **Vì sao fat JAR có thể làm lỗi JNI?** Native resources bị lọc, relocate hoặc pack sai.
9. **Native epoll có tự bật native TLS không?** Không.
10. **Một `SslHandler` dùng chung nhiều Channels được không?** Không; TLS engine giữ state riêng.
11. **`SslContext` có nên được build mỗi lần accept không?** Thông thường không.
12. **`OPENSSL_REFCNT` cần chú ý gì?** Context ownership/refcount và thời điểm release.
13. **ALPN làm gì?** Chọn application protocol như `h2` trong TLS handshake.
14. **SNI có phải user authentication không?** Không.
15. **Tại sao phải xác minh hostname ngoài certificate chain?** Để certificate đúng endpoint mong đợi.
16. **mTLS có thay thế authorization không?** Không.
17. **Trust-all có thể dùng production không?** Không.
18. **`-Xmx` có giới hạn hết native SSL memory không?** Không.
19. **Handshake timeout có thay global connection quota không?** Không.
20. **Có thể đợi handshakeFuture.sync() trong EventLoop callback không?** Không.
21. **`NioSocketChannel` có thể dùng OPENSSL không?** Có, native transport và native TLS độc lập.
22. **OpenSSL có tự bảo đảm FIPS compliance không?** Không.
23. **Native-image có phải netty-tcnative không?** Không, đây là hai cơ chế riêng.
24. **Để xác minh cuối cùng native TLS trong Docker cần gì?** Availability probe, build context và handshake thật.
25. **TLS write future thành công có chứng minh business transaction đã commit không?** Không.

**Ghi nhớ:** Netty TLS dùng `SslContext` + `SslHandler` bất kể provider. **JSSE/JDK** thường đơn giản về native packaging; **OpenSSL/BoringSSL qua tcnative** đòi native artifact, version, OS/CPU/ABI/libc, loader và final container image tương thích. Một Maven dependency không chứng minh native TLS hoạt động: hãy kiểm tra `OpenSsl.isAvailable()`, xây context, thử ALPN/hostname/mTLS và chạy handshake thật trong chính artifact production. Không release `OPENSSL_REFCNT` trước khi Channel đã drain, không chặn EventLoop, không dùng trust-all hoặc giảm TLS security để khắc phục lỗi packaging, và luôn đo cả heap/direct/native/RSS khi thay provider.

