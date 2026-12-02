# Lỗi native library do nền tảng, kiến trúc hoặc phụ thuộc

Netty có thể dùng mã native để cung cấp transport tối ưu theo hệ điều hành hoặc TLS dựa trên OpenSSL/BoringSSL. Khi thư viện native không tương thích với máy chạy ứng dụng, JVM có thể không nạp được thư viện, khởi tạo transport thất bại hoặc báo lỗi khi tạo `Channel`. Những lỗi này thường xuất hiện khi chuyển ứng dụng giữa máy phát triển, máy chủ, container hoặc khi thay đổi JDK và phiên bản dependency.

Bài này tập trung vào cách nhận diện đúng lớp lỗi, kiểm tra artifact native được đóng gói, đối chiếu kiến trúc và thư viện hệ thống, sau đó chọn cách khắc phục phù hợp. Với Netty, NIO là transport Java thuần có tính di động cao; epoll, kqueue và OpenSSL là các lựa chọn native cần được kiểm tra theo môi trường triển khai.

## 1. Native library tham gia vào Netty ở đâu?

Netty có một số thành phần native thường gặp:

| Thành phần | Mục đích | Điều kiện môi trường |
|---|---|---|
| Epoll transport | Dùng API epoll trên Linux cho socket và event loop | Linux, kiến trúc CPU và ABI phù hợp với binary được đóng gói |
| KQueue transport | Dùng kqueue trên macOS và một số hệ BSD | Hệ điều hành và kiến trúc được artifact hỗ trợ |
| OpenSSL/BoringSSL provider | Cung cấp TLS qua native provider thay cho provider JDK | Native tcnative và các thư viện phụ thuộc tương thích |
| NIO transport | Dùng API mạng chuẩn của Java | JVM và hệ điều hành có hỗ trợ NIO; không cần Netty native transport |

Một ứng dụng có thể chạy Netty mà không cần epoll, kqueue hay OpenSSL. Native transport chỉ cần khi ứng dụng chủ động chọn transport đó hoặc chọn provider TLS native. Vì vậy, trước khi xử lý lỗi, hãy xác định chính xác thành phần nào đang được nạp: native transport, native TLS hay một thư viện native khác được ứng dụng sử dụng.

Các lớp như `Epoll`, `EpollEventLoopGroup`, `EpollSocketChannel` và `EpollServerSocketChannel` thuộc phần epoll transport. `KQueue` và các lớp `KQueue...` thuộc transport kqueue. Với TLS, `OpenSsl` cho biết khả năng sử dụng native provider. Những lớp kiểm tra khả dụng này giúp ứng dụng ghi lại nguyên nhân native không dùng được trước khi quyết định transport hoặc provider thay thế.

## 2. Nhận diện nhóm lỗi qua thông báo

Không nên kết luận mọi `UnsatisfiedLinkError` đều có cùng nguyên nhân. Hãy đọc toàn bộ stack trace, đặc biệt là phần `Caused by` đầu tiên và thông báo do `NativeLibraryLoader` phát ra.

| Dấu hiệu | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `NoClassDefFoundError` hoặc `ClassNotFoundException` với lớp `io.netty.channel.epoll...` | Thiếu artifact Java chứa lớp epoll trong runtime classpath | Kiểm tra dependency runtime và dependency bị loại trừ |
| `UnsatisfiedLinkError` khi nạp `netty_transport_native_epoll` hoặc `netty_tcnative` | Thiếu binary native, sai classifier, không giải nén được hoặc loader không tìm thấy thư viện | Kiểm tra JAR, log loader, thư mục tạm và classifier |
| `wrong ELF class` hoặc thông báo sai định dạng binary | Binary 32-bit/64-bit hoặc định dạng không khớp tiến trình | So sánh `os.arch`, kiến trúc JVM và kiến trúc file native |
| `GLIBC_2.xx not found` | Binary cần phiên bản glibc mới hơn phiên bản có trong runtime | Kiểm tra glibc của image hoặc máy đích và nguồn build binary |
| `libc.so.6 not found`, `Error loading shared library` | Thiếu libc hoặc thư viện động phụ thuộc; thường gặp khi dùng image tối giản hoặc Alpine/musl | Kiểm tra libc, thư viện phụ thuộc và biến thể artifact phù hợp |
| `failed to map segment` hoặc lỗi nạp file trong thư mục tạm | Quyền truy cập, mount `noexec`, chính sách bảo mật hoặc filesystem tạm không phù hợp | Kiểm tra `java.io.tmpdir`, quyền ghi và quyền thực thi/nạp thư viện |
| `NoSuchMethodError` giữa các lớp `io.netty...` | Các module Netty khác phiên bản hoặc dependency bị kéo lệch | Kiểm tra dependency tree và căn chỉnh phiên bản |
| Lỗi tạo `Channel` do event loop không tương thích | Ghép `EventLoopGroup` của một transport với lớp `Channel` của transport khác | Đảm bảo group và channel cùng họ NIO, epoll hoặc kqueue |

Thông báo lỗi của JVM có thể chỉ ra nơi thất bại cuối cùng, không nhất thiết chỉ ra nguyên nhân gốc. Ví dụ, `UnsatisfiedLinkError` có thể xuất hiện vì file `.so` đã được tìm thấy nhưng một thư viện hệ thống mà file đó phụ thuộc lại bị thiếu. Cần kiểm tra cả thông báo loader lẫn dependency động của binary.

## 3. Kiểm tra nền tảng và kiến trúc thực tế

Thông tin quan trọng là môi trường của tiến trình JVM đang chạy, không chỉ là máy dùng để biên dịch. Một ứng dụng được đóng gói trên máy x86-64 có thể được triển khai trên ARM64; một JDK trong container có thể khác kiến trúc với host; một image Linux có thể dùng glibc hoặc musl.

Trên Linux, có thể thu thập thông tin bằng các lệnh sau:

```bash
uname -s
uname -m
ldd --version
java -XshowSettings:properties -version 2>&1 | grep -E 'os.name|os.arch|java.version|java.home'
```

`uname -m` mô tả kiến trúc kernel/host, còn `os.arch` mô tả kiến trúc mà JVM báo cáo. Khi chạy container, hãy chạy lệnh kiểm tra bên trong đúng container và đúng image production. Nếu có nhiều lớp runtime hoặc image đa kiến trúc, hãy kiểm tra cả image thực tế được kéo về cho node triển khai.

Sau khi xác định được JAR native, kiểm tra nội dung và định dạng file:

```bash
jar tf netty-transport-native-epoll.jar | grep -E 'META-INF/native|\.so$'
file /path/to/libnetty_transport_native_epoll_x86_64.so
ldd /path/to/libnetty_transport_native_epoll_x86_64.so
```

Tên file trong ví dụ chỉ mang tính minh họa; tên resource và binary thay đổi theo module, phiên bản và kiến trúc. `ldd` giúp phát hiện các thư viện động không được tìm thấy. Nếu cần điều tra sâu hơn, `readelf -d` có thể cho biết các mục `NEEDED` mà binary yêu cầu.

Trên macOS, dùng `uname -m` và `file` để phân biệt binary Intel với Apple Silicon. Trên Windows, kiểm tra kiến trúc JVM và kiến trúc DLL bằng công cụ phù hợp với môi trường build. Không lấy tên hệ điều hành hoặc kiến trúc từ máy phát triển làm bằng chứng cho runtime production.

## 4. Kiểm tra dependency và classifier native

Các module Netty nên được căn chỉnh về cùng một phiên bản. Khi một dependency kéo `netty-transport` ở phiên bản khác với `netty-handler` hoặc `netty-transport-native-epoll`, ứng dụng có thể gặp lỗi liên kết lớp, thiếu phương thức hoặc hành vi không nhất quán.

Với Maven, xem dependency tree thực tế:

```bash
mvn dependency:tree -Dincludes=io.netty
```

Kiểm tra cả scope runtime, dependency bị loại trừ và dependency bắc cầu. Dependency có trong compile classpath chưa chắc đã có trong runtime image hoặc gói triển khai cuối cùng.

Có thể dùng Netty BOM để quản lý phiên bản tập trung:

```xml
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
```

Sau đó khai báo các module Netty cần dùng mà không tự gán nhiều phiên bản khác nhau. Với native transport, artifact phải chứa binary phù hợp với hệ điều hành và kiến trúc runtime. Ví dụ cấu hình epoll cho một target Linux x86-64 có dạng:

```xml
<dependency>
  <groupId>io.netty</groupId>
  <artifactId>netty-transport-native-epoll</artifactId>
  <classifier>linux-x86_64</classifier>
</dependency>
```

Classifier trên chỉ là ví dụ cho target cụ thể. Hãy tra artifact được phát hành cho đúng phiên bản Netty đang dùng và đúng target triển khai; không sao chép classifier của máy phát triển sang mọi môi trường. Với kqueue, tcnative hoặc các kiến trúc khác, tên artifact/classifier và phạm vi hỗ trợ có thể khác nhau theo phiên bản.

Khi build một gói chạy trên nhiều nền tảng, cần quyết định cách phân phối native binary: đóng gói các biến thể cần thiết, tạo artifact riêng cho từng target, hoặc dùng NIO/JDK TLS để giữ một gói portable. Nếu gói chứa nhiều biến thể native, hãy xác minh cơ chế chọn resource và không để bước đóng gói ghi đè các file cùng tên.

## 5. Kiểm tra Netty có nạp được native transport hay không

Netty cung cấp API kiểm tra khả dụng và nguyên nhân không khả dụng. Ghi lại nguyên nhân này ở lúc khởi động giúp phân biệt lỗi native với lỗi cấu hình server ở các bước sau.

Ví dụ chọn epoll khi có thể sử dụng, nếu không thì dùng NIO:

```java
EventLoopGroup bossGroup;
EventLoopGroup workerGroup;
Class<? extends ServerChannel> serverChannelClass;

if (Epoll.isAvailable()) {
    bossGroup = new EpollEventLoopGroup(1);
    workerGroup = new EpollEventLoopGroup();
    serverChannelClass = EpollServerSocketChannel.class;
} else {
    Throwable cause = Epoll.unavailabilityCause();
    logger.warn("Epoll không khả dụng; chuyển sang NIO", cause);
    bossGroup = new NioEventLoopGroup(1);
    workerGroup = new NioEventLoopGroup();
    serverChannelClass = NioServerSocketChannel.class;
}

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(serverChannelClass);
```

Đây là phần chọn transport; ứng dụng vẫn cần cấu hình handler, bind, shutdown và giải phóng `EventLoopGroup` theo vòng đời server. Nếu dùng client, hãy chọn lớp `SocketChannel` tương ứng. Nếu ứng dụng bắt buộc dùng epoll vì yêu cầu vận hành, hãy coi trường hợp `Epoll.isAvailable()` trả về `false` là lỗi khởi động có chủ đích thay vì âm thầm chuyển sang NIO.

Khi dùng kqueue, áp dụng cùng nguyên tắc với `KQueue.isAvailable()`, `KQueue.unavailabilityCause()`, `KQueueEventLoopGroup` và các lớp `KQueue...Channel`. Không trộn `EpollEventLoopGroup` với `NioServerSocketChannel`, hoặc `NioEventLoopGroup` với `EpollSocketChannel`. Event loop và channel phải thuộc cùng họ transport.

## 6. Kiểm tra native TLS và OpenSSL

Netty có thể dùng provider JDK hoặc provider OpenSSL thông qua tcnative. Nếu lỗi chỉ xuất hiện khi tạo `SslContext`, hãy xác định provider TLS đang được chọn trước khi điều tra transport TCP.

Có thể kiểm tra native OpenSSL như sau:

```java
if (OpenSsl.isAvailable()) {
    logger.info("Netty native OpenSSL khả dụng: {}", OpenSsl.versionString());
} else {
    logger.warn("Netty native OpenSSL không khả dụng", OpenSsl.unavailabilityCause());
}
```

Nếu không có yêu cầu bắt buộc về native provider, có thể chọn provider JDK rõ ràng:

```java
SslContext context = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .build();
```

Khi cần OpenSSL, kiểm tra đúng artifact `netty-tcnative` và classifier, kiến trúc, libc cùng các thư viện động mà binary yêu cầu. Đừng chỉ kiểm tra sự hiện diện của JAR: một JAR có thể nằm trong classpath nhưng binary bên trong không chạy được trên image đích. Cũng cần phân biệt lỗi native provider với lỗi chứng chỉ, hostname verification, trust store hoặc cấu hình TLS; các lỗi sau có thể xảy ra ngay cả khi provider đã nạp thành công.

## 7. Kiểm tra thư mục giải nén và cách đóng gói ứng dụng

Netty thường tải native library từ resource trong JAR và giải nén ra filesystem trước khi gọi JVM nạp thư viện. Vì vậy, môi trường có thể tìm thấy JAR nhưng vẫn thất bại nếu thư mục tạm không ghi được, filesystem bị mount `noexec`, hoặc chính sách bảo mật chặn thao tác nạp thư viện.

Kiểm tra các điểm sau trong đúng user và container chạy JVM:

- Giá trị `java.io.tmpdir`, dung lượng filesystem và quyền ghi của tiến trình.
- Log của `io.netty.util.internal.NativeLibraryLoader` để biết resource nào được tìm và lỗi ở bước giải nén/nạp nào.
- Nếu cần chỉ định vị trí giải nén, xem xét system property `io.netty.native.workdir` và bảo đảm thư mục đó tồn tại, có quyền truy cập phù hợp.
- Các thư viện phụ thuộc của file `.so`/`.dylib`/`.dll` có được cài đặt và nằm trong đường tìm kiếm của loader hệ điều hành hay không.
- Image production có giữ lại native JAR và các file resource trong `META-INF/native` sau bước đóng gói hay không.

Nếu ứng dụng dùng Maven Shade Plugin hoặc công cụ đóng gói fat JAR, kiểm tra resource native không bị loại bỏ hoặc ghi đè. Việc relocate package Netty cũng cần được kiểm thử cùng cơ chế nạp native của đúng phiên bản. Không tự đổi tên hoặc chép thủ công file `.so` vào một vị trí tùy ý để che lỗi classifier; cách đó dễ tạo ra gói chạy được trên một máy nhưng không thể tái lập ở môi trường khác.

## 8. Quy trình xử lý có thứ tự

Khi gặp lỗi native trên một môi trường cụ thể, thực hiện lần lượt:

1. **Ghi lại môi trường:** phiên bản Netty, JDK, hệ điều hành, `os.arch`, kiến trúc container, libc và image tag. Ghi lại lệnh khởi động cùng stack trace đầy đủ.
2. **Xác định thành phần lỗi:** epoll, kqueue, OpenSSL/tcnative hay thư viện native khác. Dùng lớp kiểm tra khả dụng và nguyên nhân mà Netty cung cấp.
3. **Phân loại lỗi:** thiếu lớp Java, thiếu binary, sai kiến trúc/ABI, thiếu thư viện động, lỗi giải nén, xung đột phiên bản hay ghép sai channel với event loop.
4. **Kiểm tra runtime dependency:** xem dependency tree và nội dung gói triển khai. Xác nhận module native và classifier thực sự có mặt ở runtime.
5. **Đối chiếu binary với runtime:** kiểm tra định dạng, kiến trúc, libc và thư viện `NEEDED`. Thực hiện trong cùng image và user chạy ứng dụng.
6. **Sửa nguồn gốc:** căn chỉnh phiên bản Netty, chọn classifier đúng, bổ sung thư viện hệ thống cần thiết, sửa quyền thư mục tạm hoặc điều chỉnh cấu hình đóng gói.
7. **Chọn phương án dự phòng:** dùng NIO cho transport hoặc JDK provider cho TLS nếu yêu cầu ứng dụng cho phép. Ghi log rõ transport/provider thực tế được chọn.
8. **Kiểm thử lại trên target:** khởi động server/client, mở kết nối, trao đổi dữ liệu, đóng kết nối và xác nhận không còn lỗi nạp native. Kiểm thử trên từng kiến trúc/image được hỗ trợ.

Không nên xử lý bằng cách tải một file `.so` bất kỳ từ máy khác rồi chép vào container. Binary phải được build/phát hành cho đúng ABI, kiến trúc, libc và phiên bản phụ thuộc. Hãy ưu tiên artifact chính thức, dependency lock/version management và image có thể tái tạo.

## 9. Ví dụ điều tra một lỗi chỉ xảy ra trong container

Giả sử server chạy tốt trên máy phát triển Linux x86-64 nhưng khi triển khai vào image Alpine thì báo lỗi nạp epoll native. Một quy trình điều tra hợp lý là:

1. Xác nhận JVM trong container thực sự báo `os.arch` là kiến trúc mong đợi; không suy ra điều đó từ máy host.
2. Kiểm tra `mvn dependency:tree -Dincludes=io.netty` và JAR cuối cùng để xác nhận `netty-transport-native-epoll` cùng classifier đã được đóng gói.
3. Đọc nguyên nhân từ `Epoll.unavailabilityCause()` và log `NativeLibraryLoader`; tìm thông báo về libc hoặc thư viện động bị thiếu.
4. Dùng `file` và `ldd` trên binary native được giải nén để xác định định dạng và dependency không được tìm thấy.
5. Nếu binary yêu cầu glibc nhưng image cung cấp musl, chọn artifact/runtime tương thích đã được hỗ trợ, dùng base image phù hợp, hoặc chuyển sang NIO nếu không bắt buộc epoll.
6. Chạy lại kiểm thử trong image cuối cùng, không chỉ trong stage build của Dockerfile.

Điểm quan trọng là build stage và runtime stage có thể dùng image khác nhau. Việc build thành công không chứng minh native library có thể nạp trong image cuối cùng.

## 10. Phòng ngừa tái diễn

- Quản lý tất cả module Netty bằng một phiên bản thống nhất và xem lại dependency tree khi nâng cấp framework hoặc thư viện bên thứ ba.
- Xác định ma trận target được hỗ trợ: hệ điều hành, CPU, JDK, libc và transport/provider được bật.
- Với gói đa nền tảng, kiểm tra nội dung native resource sau khi shade, repackage hoặc tạo container image.
- Thêm kiểm tra khởi động cho transport/provider bắt buộc; log phiên bản provider và nguyên nhân không khả dụng khi chọn fallback.
- Chạy smoke test trên từng image/kiến trúc production. Kiểm thử cả đường kết nối, TLS handshake và shutdown.
- Theo dõi cập nhật bảo mật của Netty, tcnative, OpenSSL/BoringSSL và thư viện hệ thống; cập nhật đồng bộ rồi kiểm thử lại trên target.
- Giữ lại thông tin build, classifier và image digest để có thể tái hiện lỗi của một bản triển khai.

Một cấu hình native tốt phải được xác minh ở runtime đích. Khi không thể bảo đảm binary native phù hợp cho mọi target, NIO và JDK TLS là lựa chọn rõ ràng, dễ triển khai và vẫn cho phép ứng dụng sử dụng các thành phần cốt lõi của Netty.
