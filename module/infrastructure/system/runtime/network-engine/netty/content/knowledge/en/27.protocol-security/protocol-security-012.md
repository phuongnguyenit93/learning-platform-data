# Theo dõi phụ thuộc và xử lý cảnh báo bảo mật trong ứng dụng Netty

## 1. Vì sao an toàn giao thức phụ thuộc vào thư viện?

Một máy chủ Netty có thể tự kiểm tra kích thước bản tin, dùng TLS và tránh chặn `EventLoop`, nhưng vẫn bị ảnh hưởng nếu thư viện giải mã giao thức có lỗ hổng. Điểm yếu có thể nằm ở Netty, một thành phần kéo theo (*transitive dependency*), thư viện TLS native, JDK hoặc thư viện đóng gói trong container. Các đầu vào từ mạng là dữ liệu không đáng tin: kẻ tấn công có thể gửi HTTP header bất thường, chuỗi HTTP/2 frame không hợp lệ, WebSocket frame quá lớn hoặc luồng TLS handshake được thiết kế để kích hoạt lỗi.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server bất đồng bộ bằng `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, `ByteBuf`, backpressure, TLS và `EmbeddedChannel`. Vì thế, bảo vệ giao thức không kết thúc ở việc viết handler đúng: nhóm vận hành phải biết **mã thư viện nào thực sự chạy trong sản phẩm, cảnh báo nào tác động đến đường nhận dữ liệu mạng, cần sửa gì và bằng chứng nào chứng minh bản sửa đã được triển khai**.

Mục tiêu sau bài học:

- Lập danh mục phụ thuộc trực tiếp, gián tiếp và thành phần native liên quan đến Netty.
- Phân biệt **có tên trong cơ sở dữ liệu lỗ hổng**, **có mặt trong bản phát hành** và **có khả năng khai thác trong cấu hình đang chạy**.
- Tiếp nhận, phân loại, ưu tiên và xử lý cảnh báo bảo mật có người phụ trách và thời hạn.
- Nâng cấp, giảm thiểu tạm thời, kiểm thử hồi quy, triển khai và lưu bằng chứng đóng cảnh báo.
- Tích hợp quét phụ thuộc vào quy trình phát triển, phát hành và giám sát sản phẩm đang hoạt động.

## 2. Phạm vi tài sản cần theo dõi

### 2.1. Đừng chỉ xem một dependency khai báo trực tiếp

Ví dụ một dịch vụ nhận HTTPS, xử lý HTTP/2 và chuyển dữ liệu sang WebSocket có thể liên quan đến:

| Lớp | Ví dụ cần kiểm kê | Vì sao liên quan |
| --- | --- | --- |
| Netty core/transport | `netty-common`, `netty-buffer`, `netty-transport` | `ByteBuf`, quản lý kết nối, vận chuyển dữ liệu và vòng đời tài nguyên |
| Codec giao thức | `netty-codec-http`, `netty-codec-http2`, `netty-codec` | Phân tích dữ liệu mạng do bên ngoài điều khiển |
| Bảo vệ kênh | `netty-handler` và pipeline có `SslHandler` | TLS, timeout và các handler liên quan |
| Native transport/TLS | Module `netty-transport-native-*`, `netty-tcnative`, thư viện native mà runtime nạp | Hành vi phụ thuộc nền tảng, ABI và engine TLS |
| Runtime/đóng gói | JDK, hệ điều hành, base image, thư viện được shade vào JAR | Có thể chứa phiên bản bị ảnh hưởng dù file build không khai báo rõ |
| Thành phần tích hợp | Framework máy chủ, HTTP gateway, SDK sử dụng Netty gián tiếp | Có thể kéo một tập phiên bản Netty khác vào runtime |

Danh sách trên là ví dụ; chỉ kiểm kê những thành phần thực sự sử dụng. Đặc biệt, **dependency xuất hiện trong compile classpath chưa chắc đã có mặt trong runtime**, còn JAR được đóng gói lại (*shaded/fat JAR*) có thể khiến kết quả quét theo tên gói không đầy đủ.

Đối với mỗi thành phần, nên ghi ít nhất: tên chuẩn (group/artifact), phiên bản được *resolve*, đường kéo phụ thuộc, phạm vi sử dụng, digest của artifact nếu có, hệ điều hành/kiến trúc, phiên bản ứng dụng và nơi triển khai. Bản kiểm kê cần phản ánh **artifact phát hành**, không chỉ mô tả mong muốn trong file build.

### 2.2. BOM, dependency tree và SBOM đảm nhiệm vai trò khác nhau

- **BOM (Bill of Materials trong quản lý phiên bản của công cụ build):** giúp các module thuộc cùng họ Netty thống nhất phiên bản; BOM không tự chứng minh toàn bộ artifact an toàn.
- **Dependency tree:** giải thích vì sao một thư viện xuất hiện, ai kéo nó vào và phiên bản nào được chọn khi giải quyết xung đột.
- **SBOM (Software Bill of Materials):** bản kê thành phần có định dạng máy đọc được, thường là CycloneDX hoặc SPDX, gắn với một build/release cụ thể. SBOM hữu ích cho truy vết khi xuất hiện cảnh báo mới.
- **Bản kê runtime/container:** bổ sung JDK, thư viện native và gói hệ điều hành mà dependency tree của Java có thể không nhìn thấy.

Ví dụ, file build có thể khai báo `netty-handler` phiên bản A nhưng framework khác kéo `netty-codec-http2` phiên bản B. Cần xác minh **phiên bản resolved cuối cùng** trước khi đưa ra kết luận. Đồng thời cần kiểm tra module nào đã có bản vá: thay riêng một JAR không đúng nhánh có thể tạo bất tương thích.

## 3. Thu thập cảnh báo và xác định mức độ liên quan

Không nên trông chờ một công cụ hay một nguồn thông báo duy nhất. Nguồn đầu vào thường gồm:

1. Thông báo bảo mật của nhà duy trì thư viện và kho advisory của hệ sinh thái (ví dụ GitHub Security Advisories của dự án Netty).
2. Dữ liệu lỗ hổng từ OSV, NVD, GHSA và công cụ SCA (*Software Composition Analysis*).
3. Cảnh báo do nền tảng quản lý dependency hoặc dịch vụ CI sinh ra khi lockfile, SBOM hay kho artifact có thay đổi.
4. Bản tin của nhà cung cấp JDK, bản phân phối Linux và thư viện TLS/native được đóng gói.
5. Tín hiệu trong sản phẩm: tăng lỗi giải mã, bất thường số lượng kết nối, tăng tiêu thụ bộ nhớ trực tiếp, CPU, TLS handshake thất bại hoặc dấu hiệu lạm dụng giao thức.

Nguồn có thể cập nhật thông tin vào các thời điểm khác nhau. Một mã CVE có thể chưa được ánh xạ đúng đến tọa độ Maven, phạm vi phiên bản bị ảnh hưởng có thể được sửa lại, hoặc bản vá đã phát hành nhưng công cụ quét chưa nhận ra. Vì vậy hãy lưu **mã advisory, nguồn, ngày kiểm tra, phạm vi phiên bản bị ảnh hưởng và căn cứ cho quyết định**.

> Phân biệt ba mức: **phát hiện** (công cụ báo có khả năng trùng phiên bản), **xác nhận hiện diện** (thành phần nằm trong artifact đang chạy) và **xác nhận khả năng khai thác** (điều kiện khai thác khớp cấu hình, đường dữ liệu và môi trường). Không đánh đồng ba mức này.

### 3.1. Nhìn theo đường tấn công giao thức

Khi triage cảnh báo Netty, đặt các câu hỏi cụ thể:

| Câu hỏi | Bằng chứng cần thu |
| --- | --- |
| Thành phần nào bị ảnh hưởng? | Tọa độ dependency, phiên bản resolved, checksum/SBOM, bản vá do upstream công bố |
| Thành phần có được nạp ở production? | Runtime classpath, nội dung JAR/container, native libraries đã nạp |
| Giao thức có được bật? | HTTP/1.1, HTTP/2, WebSocket, TCP custom, UDP, TLS/ALPN và cấu hình pipeline thực tế |
| Đầu vào độc hại đến được đoạn xử lý nào? | Luồng `ChannelPipeline`, decoder/aggregator, proxy đứng trước, xác thực và giới hạn đầu vào |
| Điều kiện tiên quyết của advisory có tồn tại? | Phiên bản JDK, transport, kích thước frame, chế độ nén, khả năng kết nối từ Internet |
| Có đang bị khai thác thực tế hay không? | Bản tin khai thác, tín hiệu trong log/metrics, danh mục lỗ hổng đang bị khai thác nếu áp dụng |
| Hậu quả có thể xảy ra? | DoS, rò rỉ dữ liệu, sai lệch phân tích request, vượt ranh giới tin cậy, thực thi mã… tùy advisory |

Ví dụ, lỗi thuộc `netty-codec-http2` thường không cùng mức phơi nhiễm với một dịch vụ chỉ chạy TCP custom và không hề nạp codec HTTP/2. Tuy nhiên, kết luận “không bị ảnh hưởng” phải chứng minh được runtime không dùng đường xử lý đó; **không thể dựa riêng vào việc không thấy `Http2FrameCodec` trong một file nguồn** khi framework có thể khởi tạo pipeline gián tiếp.

## 4. Quy trình xử lý cảnh báo từ đầu đến cuối

```mermaid
flowchart TD
    A["Nhận advisory hoặc phát hiện từ SCA"] --> B["Chuẩn hóa mã, phiên bản, phạm vi"]
    B --> C["Đối chiếu SBOM và artifact đang chạy"]
    C --> D{"Thành phần hiện diện?"}
    D -- "Không" --> E["Ghi bằng chứng loại trừ, theo dõi thay đổi"]
    D -- "Có" --> F["Phân tích reachability, phơi nhiễm và hậu quả"]
    F --> G["Gán mức ưu tiên, người phụ trách, thời hạn"]
    G --> H{"Có phiên bản đã vá phù hợp?"}
    H -- "Có" --> I["Nâng cấp nhất quán và kiểm thử"]
    H -- "Chưa" --> J["Giảm thiểu tạm thời hoặc xử lý ngoại lệ có hạn"]
    I --> K["Quét lại + kiểm thử giao thức và tải"]
    J --> K
    K --> L{"Đủ bằng chứng an toàn?"}
    L -- "Không" --> F
    L -- "Có" --> M["Triển khai, giám sát và đóng ticket"]
```

Quy trình này chỉ coi ticket hoàn tất khi có bằng chứng từ **bản build triển khai**. Sửa file khai báo dependency nhưng chưa deploy không làm giảm nguy cơ của phiên bản cũ đang phục vụ lưu lượng.

### Bước 1 — Tiếp nhận và chuẩn hóa

Tạo một mục theo dõi có mã riêng. Gộp thông báo trùng nhau nếu chúng cùng một lỗi, nhưng giữ liên kết tới các nguồn và các ứng dụng bị ảnh hưởng. Ghi các phiên bản *affected*, *fixed*, trạng thái bản vá và độ tin cậy của thông tin; không tự suy diễn rằng phiên bản mới nhất luôn là bản vá bắt buộc.

### Bước 2 — Đối chiếu với bản đang chạy

Lấy dependency tree, SBOM và danh sách bản phát hành/môi trường. Xem production, staging và từng vùng/cluster còn bản cũ hay không. Nếu có nhiều service dùng cùng thành phần, lập phạm vi ảnh hưởng và người sở hữu cho từng service.

### Bước 3 — Đánh giá mức độ nghiêm trọng theo bối cảnh

CVSS hỗ trợ mô tả đặc tính lỗ hổng; EPSS hỗ trợ ước lượng xác suất bị khai thác; thông tin khai thác đã quan sát được và mức phơi nhiễm của dịch vụ cũng đáng xem xét. **Không dùng một con số CVSS làm quyết định duy nhất.** Một lỗ hổng gây DoS từ Internet có thể phải xử lý nhanh hơn một cảnh báo cùng điểm số chỉ ảnh hưởng công cụ build không vào production.

Một khung ưu tiên minh họa (đội dự án cần xác định SLA chính thức của mình):

| Mức | Tình huống điển hình | Hành động gợi ý |
| --- | --- | --- |
| Khẩn cấp | Có khai thác thực tế, đầu vào từ Internet đến được đoạn lỗi, hậu quả nghiêm trọng | Kích hoạt ứng phó, áp dụng giảm thiểu ngay, ưu tiên vá và theo dõi liên tục |
| Cao | Cảnh báo đáng tin, điều kiện tấn công khả thi, có bản sửa | Tạo bản vá ưu tiên, kiểm thử tập trung, triển khai theo thời hạn ngắn |
| Trung bình | Thành phần hiện diện nhưng cần điều kiện bổ sung hoặc có lớp chặn đã xác minh | Lập kế hoạch sửa có thời hạn, giữ bằng chứng đánh giá |
| Thấp/chưa áp dụng | Không nằm trong artifact chạy hoặc không thỏa điều kiện khai thác đã kiểm chứng | Ghi lý do, bằng chứng và điều kiện phải đánh giá lại |

Mỗi mức cần **owner**, thời hạn, trạng thái ticket và quy tắc quá hạn. Khi chưa có thông tin đủ chắc chắn, ghi “đang xác minh” cùng bước điều tra tiếp theo; đừng đóng như false positive chỉ để làm sạch dashboard.

### Bước 4 — Chọn phương án

Thứ tự thường phù hợp là nâng lên **phiên bản đã sửa trong nhánh tương thích**, kiểm thử và triển khai. Nếu chưa thể vá ngay, xem xét tắt tính năng bị ảnh hưởng (chẳng hạn vô hiệu hóa HTTP/2 nếu sản phẩm cho phép), chặn nguồn lưu lượng, giới hạn số kết nối/độ lớn frame, cấu hình timeout và giám sát bất thường. Đây là **biện pháp giảm thiểu**, cần kiểm chứng nó thực sự cắt đường tấn công; giới hạn frame không thể tự động sửa mọi lỗi parser.

Nếu phải tạm chấp nhận rủi ro, ghi người phê duyệt, căn cứ, phạm vi, biện pháp bù trừ, ngày hết hạn và điều kiện mở lại. Ngoại lệ không được biến thành cách bỏ qua cảnh báo vô thời hạn.

### Bước 5 — Xác minh và đóng

Quét lại artifact đã build, chạy kiểm thử chức năng và bảo mật phù hợp, triển khai theo quy trình có thể rollback, đo các tín hiệu runtime và xác nhận phiên bản mới trên các instance. Ticket đóng kèm build ID, commit, SBOM/digest, môi trường, kết quả kiểm thử và các liên kết quyết định.

## 5. Triển khai kiểm kê và nâng cấp với Gradle

Ứng dụng Java dùng Gradle có thể tận dụng BOM của Netty để quản lý đồng bộ phiên bản nhiều module. Đoạn dưới minh họa về **cấu trúc khai báo**, phiên bản được quản trị qua `gradle.properties` hoặc hệ thống quản lý dependency; hãy chọn phiên bản đã sửa dựa trên advisory hiện hành và nhánh tương thích của dự án.

```groovy
// build.gradle (minh họa)
plugins {
    id 'java'
}

def nettyVersion = providers.gradleProperty("nettyVersion").get()

dependencies {
    implementation(platform("io.netty:netty-bom:${nettyVersion}"))
    implementation("io.netty:netty-transport")
    implementation("io.netty:netty-handler")
    implementation("io.netty:netty-codec-http")
    implementation("io.netty:netty-codec-http2") // chỉ khai báo khi ứng dụng dùng HTTP/2
    testImplementation("io.netty:netty-transport")
}
```

Để xem **đúng phiên bản Gradle resolve** và nguồn kéo một dependency:

```bash
# Chạy trong dự án thực tế; thay :app bằng module của bạn.
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight \
  --dependency io.netty:netty-codec-http2 \
  --configuration runtimeClasspath
```

Trên Windows có thể dùng `gradlew.bat`. Nếu module không có HTTP/2, thay tên dependency bằng artifact thực sự xuất hiện trong báo cáo.

Khi duyệt một PR nâng cấp:

1. Xác nhận lý do thay đổi và advisory liên quan; tránh tăng hàng loạt dependency không liên quan.
2. Xem dependency tree sau nâng cấp, kiểm tra mọi `io.netty` module liên quan có phù hợp BOM và không tồn tại ràng buộc phiên bản xung đột.
3. Kiểm tra framework tích hợp, engine TLS, classifier native và nền tảng triển khai; việc đổi phiên bản có thể làm thay đổi API hoặc hỗ trợ JDK.
4. Sinh lại SBOM từ artifact thực tế và chạy SCA trên bản build hoặc container đã đóng gói.
5. Gắn kết quả vào PR và kiểm tra lại khi deploy.

**Lưu ý:** BOM không tự cưỡng chế mọi thư viện native nằm ngoài hệ giải quyết phụ thuộc của Gradle. Một container vẫn có thể mang thư viện hệ thống lỗi thời. Với fat JAR/shaded JAR, cần phương pháp kiểm kê nhận diện được các thành phần đã đóng gói lại.

## 6. Thiết kế kiểm thử bảo mật theo nơi thay đổi

Sửa một CVE có thể làm thay đổi hành vi parser hoặc giới hạn giao thức. Một bộ unit test chạy qua `EmbeddedChannel` hữu ích để kiểm tra decoder/handler xác định, nhưng chưa thay thế được kiểm thử mạng, TLS hoặc native transport thực. Chọn phép thử dựa trên điều kiện khai thác trong advisory.

| Khu vực bị ảnh hưởng | Kiểm thử nên thêm/chạy |
| --- | --- |
| HTTP/1.1 parser, aggregation | Header, chunked request, request sai định dạng, body quá giới hạn, kết nối keep-alive |
| HTTP/2 | Frame lỗi, stream reset, giới hạn stream đồng thời, flow control và tiêu thụ CPU/bộ nhớ |
| WebSocket | Handshake, masking, fragmentation, kích thước frame/message, ping/pong |
| TLS/`SslHandler` | Handshake thành công/thất bại, chứng thư, SNI/ALPN, đóng kết nối, timeout; thử cả JDK provider và native provider nếu sử dụng |
| `ByteBuf`/codec custom | Reference count, release khi exception, ranh giới frame, payload thiếu byte/dài bất thường |
| Transport/timeout | Nhiều kết nối, ngắt kết nối bất thường, backpressure, event-loop latency, leak detection ở môi trường thử nghiệm |

Ví dụ cấu hình giới hạn cơ bản cho một pipeline HTTP/1.1:

```java
// Minh họa trong ChannelInitializer của Netty.
// Giả định TLS handler đã được thêm đúng vị trí nếu đây là cổng HTTPS.
ChannelPipeline pipeline = ch.pipeline();
pipeline.addLast("readTimeout", new ReadTimeoutHandler(15));
pipeline.addLast("httpCodec", new HttpServerCodec());
pipeline.addLast("aggregator", new HttpObjectAggregator(64 * 1024));
pipeline.addLast("application", new MyHttpHandler());
```

`HttpObjectAggregator` giới hạn nội dung HTTP đã được gom trong ví dụ này; `ReadTimeoutHandler` phát hiện khoảng thời gian không có dữ liệu đọc. Kích thước 64 KiB và 15 giây **chỉ là thông số minh họa**: cần chọn theo hợp đồng API và hành vi client. Chúng cũng không bảo đảm chặn được một lỗi bảo mật cụ thể; ví dụ client gửi chậm nhưng liên tục có thể không bị ngắt bởi read timeout. Với HTTP/2/WebSocket hoặc custom TCP, cần dùng các giới hạn và phép thử phù hợp từng codec.

Nếu test một decoder bằng `EmbeddedChannel`, hãy gửi payload hợp lệ, payload bị cắt cụt, payload vượt giới hạn và payload có độ dài khai báo không nhất quán. Kiểm tra exception, kết quả channel, số byte tích lũy và trạng thái release của `ByteBuf`. Khi kiểm thử TLS hoặc tác động của HTTP/2 trên nhiều stream, bổ sung bài test tích hợp client/server và kiểm thử tải trong môi trường cô lập.

Các tiêu chí quan trọng sau vá gồm: tính năng kết nối không hỏng, không có leak hoặc tăng bộ nhớ không kiểm soát, không chặn `EventLoop`, giới hạn kích thước và backpressure vẫn có tác dụng, những payload độc hại được từ chối an toàn, hiệu năng trong ngưỡng chấp nhận được.

## 7. Tích hợp theo dõi liên tục vào CI/CD và vận hành

Một nhịp kiểm soát thực tế có thể như sau:

| Thời điểm | Hoạt động | Đầu ra cần giữ |
| --- | --- | --- |
| Khi mở PR | Quét manifest/lockfile; phát hiện dependency mới, license hoặc advisory liên quan | Kết quả quét, phiên bản resolved, nhận xét reviewer |
| Khi build release | Quét artifact/container, tạo SBOM gắn digest và build ID | SBOM, báo cáo SCA, provenance của build |
| Theo lịch | Đối chiếu SBOM những release còn chạy với dữ liệu advisory mới | Ticket phát hiện mới, danh sách service ảnh hưởng |
| Khi có cảnh báo quan trọng | Triage chủ động theo mức phơi nhiễm và bằng chứng runtime | Người phụ trách, thời hạn, phương án xử lý |
| Sau triển khai | Xác nhận runtime đã chạy bản sửa, theo dõi lỗi giao thức và resource | Bằng chứng triển khai, biểu đồ/metrics, quyết định đóng |

Có thể sử dụng Dependabot/Renovate để đề xuất PR nâng cấp và công cụ SCA như OWASP Dependency-Check, OSV-Scanner, Grype hoặc công cụ tương đương trong pipeline. Mỗi công cụ có giới hạn về hệ sinh thái, cơ sở dữ liệu và khả năng dò component; chọn theo loại artifact thực tế. Không nên coi “scan xanh” là bằng chứng duy nhất: dữ liệu quét có độ trễ, phụ thuộc native và shaded artifact có thể bị bỏ sót.

Một chính sách CI hợp lý chặn release với **lỗi đã xác nhận tác động ở mức khẩn cấp/cao** trừ khi có ngoại lệ được phê duyệt và còn hiệu lực. Tránh chặn vô điều kiện mọi phát hiện chưa xác minh vì có thể khiến nhóm tự động bỏ qua kết quả. Đồng thời, log và dashboards không nên ghi payload tấn công chứa token, cookie hoặc dữ liệu nhạy cảm dưới dạng thô.

## 8. Tình huống minh họa: cảnh báo HTTP/2 trong một gateway Netty

Giả sử hệ thống có gateway HTTPS dùng ALPN để đàm phán HTTP/2. Công cụ SCA phát hiện một **cảnh báo giả định** `SEC-DEMO-042` đối với một phiên bản `netty-codec-http2`. Advisory mô tả rủi ro tiêu tốn tài nguyên khi nhận chuỗi frame có cấu trúc đặc biệt. Đây là tình huống để thực hành quy trình, **không phải mã CVE có thật**.

**Thông tin ghi nhận ban đầu**

```yaml
alert_id: SEC-DEMO-042
component: io.netty:netty-codec-http2
detected_in: gateway-service
environment: production
source: "SCA + advisory của nhà duy trì"
presence: confirmed-in-runtime
protocol_enabled: "HTTP/2 trên cổng HTTPS công khai"
reachability: "đầu vào Internet đi tới HTTP/2 frame decoder"
priority: urgent
owner: "Nhóm gateway"
action: "Chọn bản đã vá phù hợp, triển khai có kiểm chứng"
closure_evidence:
  - "dependency tree và SBOM bản vá"
  - "kết quả kiểm thử frame/stream, CPU, bộ nhớ"
  - "build ID và xác nhận các instance đã cập nhật"
```

**Cách xử lý**

1. Đối chiếu phạm vi affected/fixed từ upstream với `runtimeClasspath` và artifact production; xác nhận HTTP/2 được bật tại gateway.
2. Phân tích lưu lượng và giới hạn hiện hành, đánh giá dấu hiệu khai thác; nếu cần, áp dụng giảm thiểu ngay tại gateway/edge trong khi chuẩn bị bản vá.
3. Nâng các module Netty liên quan theo phiên bản đã vá được upstream xác nhận. Chạy kiểm thử HTTP/1.1, HTTP/2, ALPN, backpressure và tải nhiều kết nối.
4. Đóng gói lại, quét artifact, cập nhật SBOM; triển khai theo canary, quan sát p95/p99 latency, CPU, direct memory, số kết nối, stream reset và tỷ lệ lỗi.
5. Xác nhận không còn instance cũ. Đóng ticket cùng bản ghi chứng minh thay đổi đã đến runtime.

Nếu gateway chỉ hỗ trợ HTTP/1.1, nhóm vẫn cần kiểm tra framework có vô tình bật HTTP/2 qua ALPN hoặc một listener khác không. Một kết luận “không khai thác được” sẽ chỉ đáng tin khi dựa trên cấu hình/runtime kiểm chứng được, và phải đánh giá lại nếu feature flag hoặc kiến trúc thay đổi.

## 9. Mẫu hồ sơ triage có thể tái sử dụng

Một ticket tốt đủ để người khác kiểm tra lại quyết định nhiều tuần sau:

| Trường | Nội dung tối thiểu |
| --- | --- |
| Danh tính cảnh báo | CVE/GHSA/OSV hoặc mã nội bộ, đường dẫn advisory, thời điểm cập nhật |
| Phạm vi | Ứng dụng, môi trường, artifact digest, phiên bản hiện diện, dependency path |
| Khả năng khai thác | Giao thức được bật, reachability, điều kiện tiên quyết, lớp kiểm soát hiện có |
| Đánh giá rủi ro | Hậu quả, phơi nhiễm, tín hiệu khai thác, độ tin cậy, mức ưu tiên |
| Quyết định | Vá, tắt tính năng, giảm thiểu, không áp dụng hoặc ngoại lệ có thời hạn |
| Trách nhiệm | Owner, reviewer bảo mật nếu cần, hạn xử lý, ngày đánh giá lại |
| Kiểm chứng | Dependency tree, SBOM, test, scan, build/deploy ID và quan sát runtime |

Khi báo false positive, nêu rõ *tại sao* công cụ gắn nhầm: ví dụ một tọa độ Maven không nằm trong artifact triển khai, hoặc phiên bản được nhà duy trì xác nhận không thuộc phạm vi affected. Lưu kết quả truy vết và đánh giá lại khi dependency hoặc phạm vi cảnh báo thay đổi. Không xóa cảnh báo bằng cách bỏ scanner khỏi pipeline.

## 10. Những sai lầm cần tránh

- **Chỉ sửa manifest:** phiên bản được resolve hoặc artifact production vẫn có thể là bản cũ.
- **Chỉ nhìn CVSS:** bỏ qua khả năng tiếp cận parser từ Internet, tính khả thi của khai thác và hậu quả thực tế.
- **Chỉ quét Java dependency:** bỏ sót JDK, hệ điều hành, native TLS/transport hoặc thư viện được shade.
- **Trộn phiên bản Netty tùy ý:** có thể gây lỗi liên kết/API, lỗi runtime hoặc khác biệt hành vi xử lý giao thức.
- **Đánh đồng giảm thiểu với bản vá:** timeout, giới hạn frame hay WAF có phạm vi bảo vệ cụ thể và phải được kiểm chứng.
- **Đóng ticket khi merge PR:** các instance production chưa chắc đã được nâng cấp; phải xác minh bản đang chạy.
- **Tin hoàn toàn vào một scanner:** nguồn advisory cập nhật theo thời gian, kết quả có thể thiếu, sai hoặc cần ngữ cảnh.
- **Không đặt ngày hết hạn ngoại lệ:** rủi ro tồn tại qua nhiều lần phát hành mà không còn người chịu trách nhiệm.

## 11. Bài tập thực hành

**Bài tập 1 — Kiểm kê.** Với một ứng dụng Netty sử dụng `netty-handler`, HTTP/1.1 và WebSocket, hãy vẽ đường dependency đến các codec được dùng. Chỉ ra nguồn để xác minh bản trong JAR/container, rồi tạo danh sách tối thiểu cho SBOM và thông tin runtime.

**Bài tập 2 — Triage.** Một scanner báo lỗ hổng ảnh hưởng `netty-codec-http2`; service tự nhận chỉ có TCP custom. Hãy viết những bằng chứng cần kiểm tra trước khi phân loại “không áp dụng”. Gợi ý: runtime classpath, framework tự lắp pipeline, cổng listener và cấu hình ALPN.

**Bài tập 3 — Kế hoạch vá.** Một service public-facing dùng `SslHandler` với native TLS provider, và một advisory công bố bản sửa. Hãy lập checklist về phiên bản Netty, `netty-tcnative`/engine TLS, JDK, thử nghiệm handshake, khả năng rollback và xác nhận phiên bản sau deploy.

**Câu hỏi tự kiểm tra**

1. Tại sao BOM, dependency tree và SBOM đều hữu ích nhưng không thay thế cho nhau?
2. Khi nào một kết quả SCA được coi là “hiện diện” và khi nào có thể khẳng định “khả năng khai thác”?
3. Vì sao `EmbeddedChannel` rất hữu ích cho decoder nhưng chưa đủ để xác nhận một bản vá TLS native?
4. Cần những bằng chứng nào để đóng một cảnh báo nghiêm trọng sau khi nâng cấp?

**Đáp án định hướng:** (1) BOM quản lý phiên bản; dependency tree giải thích bản được resolve; SBOM liệt kê thành phần của build/release. (2) Hiện diện cần đối chiếu artifact/runtime, khai thác cần chứng minh điều kiện advisory và đường dữ liệu phù hợp. (3) `EmbeddedChannel` kiểm thử handler trong bộ nhớ và không mô phỏng đầy đủ TLS handshake, JNI/native hay vận chuyển mạng. (4) Cần bản sửa được chọn đúng, dependency tree/SBOM mới, test và scan phù hợp, mã build/deploy, xác nhận production chạy bản mới cùng kết quả giám sát.

## 12. Tài liệu tra cứu

- [Netty — Security Advisories](https://github.com/netty/netty/security/advisories): xem thông báo và hướng dẫn của dự án.
- [OSV](https://osv.dev/), [GitHub Advisory Database](https://github.com/advisories), [NVD](https://nvd.nist.gov/): đối chiếu dữ liệu lỗ hổng và phạm vi affected/fixed.
- [Gradle — Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): kiểm tra dependency tree và lý do chọn phiên bản.
- [CycloneDX](https://cyclonedx.org/) và [SPDX](https://spdx.dev/): định dạng SBOM.
- [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/): tham khảo một phương án phân tích dependency.

Điều cần giữ xuyên suốt quy trình là **liên kết từ cảnh báo → thành phần thực sự đang chạy → mức phơi nhiễm → bản sửa/giảm thiểu → bằng chứng sau triển khai**. Với Netty, mỗi mắt xích phải được kiểm tra theo giao thức, pipeline và môi trường runtime cụ thể của hệ thống.
