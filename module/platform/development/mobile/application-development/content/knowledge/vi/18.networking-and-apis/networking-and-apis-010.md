# Kiểm tra TLS, lỗi chứng chỉ và cấu hình kết nối an toàn

Khi ứng dụng di động không gọi được API, người dùng thường chỉ thấy “Không thể kết nối”. Nhưng phía sau thông báo này có thể là nhiều nguyên nhân rất khác nhau: thiết bị mất mạng, tên miền sai, máy chủ trả lỗi HTTP, **chứng chỉ TLS hết hạn**, **chứng chỉ không khớp tên miền**, **thiếu CA trung gian**, hoặc một bản debug đang tin chứng chỉ thử nghiệm trong khi bản release không tin. Nếu sửa mọi lỗi bằng cách “bỏ qua SSL verification”, ứng dụng có thể mở đường cho kẻ tấn công đọc hoặc thay đổi dữ liệu đăng nhập, ảnh, vị trí và công việc của người dùng.

Bài thuộc chương **API và kết nối mạng** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; làm việc với vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trọng tâm là **định nghĩa và kiểm tra kết nối HTTPS/TLS đáng tin cậy**, cấu hình phù hợp từng nền tảng và **chẩn đoán nguyên nhân khi bắt tay TLS thất bại**.

**Nguyên tắc chính:** chứng chỉ không hợp lệ là một **lỗi bảo mật**, không phải một lỗi mạng tạm thời cần tự động vượt qua. Ứng dụng phải từ chối kết nối không xác thực được, bảo toàn dữ liệu đã lưu trên máy, báo lỗi an toàn và sửa từ cấu hình đúng ở client/server hoặc quy trình phát hành chứng chỉ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **HTTPS, TLS, chứng chỉ X.509, hostname verification, chuỗi chứng chỉ và trust store** trong ứng dụng Android/iOS.
2. Phân biệt lỗi **DNS, TCP, TLS handshake, xác minh chứng chỉ, HTTP status, auth/authorization** và lỗi parse payload.
3. Cấu hình **Android Network Security Configuration**, phân tách certificate authority phục vụ debug với cấu hình release; tránh bật cleartext hoặc trust-all.
4. Dùng **OkHttp/Retrofit** trên Android và **URLSession/App Transport Security (ATS)** trên iOS mà không tắt kiểm tra tên miền/chứng chỉ.
5. Đánh giá rủi ro của **certificate/public-key pinning**, vòng đời thay khóa, backup pin và hậu quả khi pin không còn phù hợp.
6. Kiểm thử các lỗi: hết hạn, chưa có hiệu lực, sai SAN/hostname, chain không hoàn chỉnh, CA không tin, TLS protocol không tương thích, đồng hồ thiết bị sai và chuyển hướng không an toàn.
7. Bảo vệ access token, log, endpoint theo môi trường; giữ dữ liệu offline và retry đúng loại lỗi.
8. Lập ma trận kiểm thử debug/release, thiết bị thật, máy giả lập và backend thử, kèm expected/actual có thể kiểm chứng.

## 2. Tình huống xuyên suốt: Nhật ký công việc

Ứng dụng **Nhật ký công việc** cho nhân viên hiện trường tạo/sửa công việc ngay cả khi offline. Khi có kết nối, ứng dụng đồng bộ với API. Nhóm có các môi trường và dữ liệu giả định dùng riêng trong bài:

| Môi trường | Endpoint minh họa | Chứng chỉ dự kiến | Dùng để |
|---|---|---|---|
| Development | `https://api.dev.example.invalid/` | CA thử nghiệm của nhóm được cài đặt có kiểm soát | Kiểm tra tính năng, TLS lỗi chủ đích |
| Staging | `https://api.staging.example.invalid/` | Chứng chỉ có chain đáng tin hoặc PKI test được cấu hình riêng | Hồi quy cấu hình giống release |
| Production | `https://api.example.invalid/` | Chứng chỉ và hostname hợp lệ, do CA/PKI theo chính sách triển khai | Kết nối người dùng thực |

Các domain `example.invalid` là **placeholder không có máy chủ thật**. Khi làm bài tập, thay bằng domain/PKI **được phép sử dụng** của môi trường kiểm thử; không gửi token thật tới host từ ví dụ, không thử quét hệ thống của người khác.

Dữ liệu gồm công việc `CV-101`, `CV-102` và `CV-103`:

- `CV-101` đã ghi local, đang chờ đồng bộ bản sửa.
- `CV-102` có ảnh cần upload sau khi mạng/chứng chỉ hợp lệ.
- `CV-103` đã đồng bộ trước đó nhưng người dùng đang mở chi tiết từ cache.

Nếu certificate của staging hết hạn, **không xóa CV-101 khỏi database và không báo CV-102 đã được upload**. App phải phân biệt “đã lưu trên thiết bị” với “đã đồng bộ”, đưa việc gửi vào trạng thái chờ/blocked phù hợp và hiển thị lỗi kết nối **không làm lộ thông tin kỹ thuật hoặc token**.

## 3. TLS bảo vệ điều gì — và không bảo vệ điều gì?

TLS cung cấp các thuộc tính quan trọng khi client kết nối tới **đúng server đã được xác thực**:

- **Bảo mật đường truyền:** người quan sát mạng khó đọc nội dung HTTP được bảo vệ.
- **Toàn vẹn:** phát hiện dữ liệu bị sửa trong đường truyền TLS.
- **Xác thực máy chủ:** client kiểm tra chứng chỉ, chuỗi tin cậy và tên miền để có căn cứ đang kết nối đúng endpoint.
- **Chống can thiệp ở cấp kênh:** nhiều kiểu tấn công man-in-the-middle sẽ thất bại nếu xác minh TLS đúng và khóa/tin cậy không bị chiếm.

TLS **không** tự đảm bảo:

- Người dùng đã đăng nhập hoặc được backend phân quyền xem CV-103.
- Server không có lỗi logic, lộ database hay trả dữ liệu sai.
- Thiết bị không bị xâm nhập, root/jailbreak hoặc bị cài CA tin cậy ngoài chính sách.
- Access token không bị ghi vào log, analytics, clipboard hoặc local storage.
- Payload JSON hợp lệ, không bị injection khi app đưa dữ liệu vào HTML/SQL.
- API có thể hoạt động offline, server không bị lỗi 500 hay hết quota.

**HTTPS là điều kiện cần của API nhạy cảm, không phải toàn bộ mô hình bảo mật.** Server vẫn phải xác thực token, phân quyền tài nguyên và trả lỗi phù hợp; ứng dụng vẫn phải bảo vệ secret và dữ liệu trên thiết bị.

## 4. Hành trình một request: lỗi xảy ra ở đâu?

```mermaid
flowchart TD
    APP["App gọi GET /v1/tasks/CV-103"] --> URL["Kiểm tra URL / scheme / host"]
    URL --> DNS["DNS: tìm địa chỉ IP"]
    DNS --> CONN["TCP/QUIC hoặc kết nối nền tảng"]
    CONN --> TLS["TLS handshake + server certificate"]
    TLS --> TRUST{"Trust chain + SAN + thời hạn hợp lệ?"}
    TRUST -->|Không| BLOCK["Dừng: lỗi TLS/chứng chỉ"]
    TRUST -->|Có| SEND["Gửi HTTPS request"]
    SEND --> HTTP{"HTTP response"}
    HTTP -->|401/403| AUTH["Xử lý session / authorization"]
    HTTP -->|429/5xx| RETRY["Phân loại và retry theo policy"]
    HTTP -->|2xx| PARSE["Kiểm tra schema / decode payload"]
    PARSE --> REPO["Cập nhật repository có kiểm soát"]
    BLOCK --> UI["Hiển thị lỗi an toàn; giữ dữ liệu local"]
    AUTH --> UI
    RETRY --> UI
```

Sơ đồ đơn giản hóa chi tiết HTTP/2, HTTP/3, TLS 1.3, proxy và connection reuse. Điều quan trọng là **lỗi TLS xuất hiện trước khi có HTTP response đáng tin từ server đích**. Một HTTP 403 không phải certificate error; một JSON parse error sau 200 không chứng minh TLS có vấn đề.

### 4.1. Bảng phân lớp lỗi

| Lớp | Ví dụ triệu chứng | Cách phân loại |
|---|---|---|
| URL/config | `http://` bị cấm, thiếu host, URL staging trong release | Lỗi cấu hình/endpoint |
| DNS | `UnknownHostException`, `cannotFindHost` | Không phân giải được host, mạng/DNS/config |
| Kết nối | Connection refused, timeout | Đường mạng/server/port; chưa chắc TLS |
| TLS handshake | Không có cipher/protocol chung, handshake alert | TLS version/config/endpoint |
| Chứng chỉ | Expired, not yet valid, unknown CA, hostname mismatch | **Trust/identity failure — không bypass** |
| HTTP | 401, 403, 404, 429, 500 | Server đã trả response ứng dụng cần xử lý |
| Payload | JSON thiếu field, sai kiểu, invalid UTF-8 | Decode/schema/contract |
| Auth nghiệp vụ | Tài khoản B không được xem CV-103 | Backend authorization; không sửa bằng CA |
| Offline | Thiết bị không có mạng | Dùng dữ liệu local, chờ đồng bộ khi điều kiện cho phép |

Khi nhận báo lỗi, **ghi rõ đang ở lớp nào** trước khi quyết định retry, yêu cầu đăng nhập lại hay điều tra chứng chỉ.

## 5. Hiểu handshake và chứng chỉ X.509

Một kết nối HTTPS hiện đại thường dùng TLS 1.2 hoặc TLS 1.3 theo hỗ trợ của client/server. Ở mức ý niệm, quá trình gồm:

1. Client gửi thông tin khả năng TLS và tên server mong muốn (*Server Name Indication*, SNI, khi phù hợp).
2. Server trả thông tin handshake và certificate chain theo giao thức.
3. Client kiểm tra **chuỗi tin cậy**, **mục đích sử dụng**, **thời hạn**, **tên host** và các chính sách TLS hiện hành của nền tảng.
4. Client và server thiết lập khóa phiên; request HTTP sau đó được bảo vệ.
5. Nếu xác thực thất bại, client **không gửi token/payload nhạy cảm** qua kết nối mà nó không tin.

Trong TLS 1.3, thứ tự bản tin và cách trao đổi khóa có khác TLS 1.2; sơ đồ ở đây là khái niệm. Không tự viết TLS handshake cho app, hãy dùng networking stack đáng tin cậy của hệ điều hành/thư viện.

### 5.1. Những trường thường phải kiểm tra

| Thuộc tính | Vai trò | Lỗi phổ biến |
|---|---|---|
| `Subject Alternative Name (SAN)` | Chứa tên DNS/IP mà chứng chỉ được cấp cho | Cert của `api.staging...` dùng nhầm cho `api...` |
| `notBefore` | Thời điểm chứng chỉ bắt đầu có hiệu lực | Cert mới nhưng device clock sai |
| `notAfter` | Thời điểm chứng chỉ hết hạn | Rotation trễ, server phục vụ cert cũ |
| `Issuer` và chữ ký chain | Cho phép xác minh chuỗi về trust anchor | Thiếu intermediate, CA không tin |
| `Basic Constraints` | Phân biệt khả năng làm CA trong chain | Intermediate sai thuộc tính |
| `Key Usage / Extended Key Usage` | Chứng chỉ phù hợp mục đích server TLS | Certificate cấp cho mục đích khác |
| Public key/thuật toán | Phù hợp phiên bản/chính sách TLS | Thuật toán yếu hoặc bị OS từ chối |
| Trust store của thiết bị | Hệ thống hoặc CA được app tin theo cấu hình | Private root CA không hiện diện/trusted |

**Hostname validation** thường dựa vào SAN dNSName (hoặc iPAddress khi kết nối theo IP), không nên dựa vào Common Name như cơ chế thay thế hiện đại. Wildcard certificate cũng có phạm vi nhất định: `*.example.invalid` không mặc định bao trùm `a.b.example.invalid`. Kiểm tra đúng hostname của URL request, không phải tên IP/CDN mà DNS trả về.

### 5.2. Chuỗi tin cậy

```text
Trust anchor (root CA) — nằm trong trust store theo chính sách
          |
          v
Intermediate CA — cần được client tìm/nhận đúng
          |
          v
Leaf certificate — dành cho api.example.invalid
          |
          v
Hostname verification + TLS handshake
```

Server thường gửi leaf và các intermediate cần thiết, nhưng không nhất thiết gửi root CA. Nếu server thiếu intermediate, **một số thiết bị có thể tự tìm hoặc cache được còn thiết bị khác fail**, tạo lỗi khó tái hiện. Đừng sửa bằng cách tắt chain validation trên client; kiểm tra và sửa cấu hình chain của server.

Root CA hoặc intermediate được cấp bởi doanh nghiệp **không tự được mọi Android/iOS tin**. Nếu sản phẩm dùng PKI riêng, phải có quy trình phân phối trust anchor/MDM hoặc cấu hình được phê duyệt; không âm thầm bật trust-all cho mọi host.

### 5.3. Thời gian, thu hồi và chứng chỉ trung gian

- Thiết bị đặt ngày/giờ sai có thể báo certificate **chưa hiệu lực** hoặc **đã hết hạn** dù server vừa renew.
- Chứng chỉ bị thu hồi và các cơ chế CRL/OCSP/OCSP stapling/certificate transparency có cách thực thi khác nhau theo OS, thư viện và chính sách; **không giả định mọi mobile client kiểm tra thu hồi giống nhau**.
- Một cert đã bị thay trên load balancer chính nhưng một node/CDN khác còn phục vụ cert cũ sẽ gây lỗi không đều. Test nhiều đường kết nối và vùng mạng được phép.
- Cần theo dõi cả **ngày hết hạn của intermediate** và quy trình rotation của server, không chỉ leaf.

## 6. Định nghĩa baseline TLS cho một API di động

### 6.1. Những chính sách nên có

- **HTTPS** cho toàn bộ API có đăng nhập, dữ liệu cá nhân hoặc đồng bộ; không cho phép chuyển xuống HTTP.
- Chứng chỉ **đúng host, còn hiệu lực, chain hợp lệ**, thuật toán/chính sách được OS hỗ trợ.
- Server hỗ trợ TLS hiện đại tương ứng với phiên bản OS dự định phát hành; ưu tiên TLS 1.2/1.3 theo chính sách của tổ chức.
- Dùng **system trust evaluation** của Android/iOS; chỉ thêm trust anchor khi có yêu cầu PKI được quản lý và có phạm vi.
- Không gắn `TrustManager` “accept all”, `HostnameVerifier` luôn `true` hoặc URLSession trust handler “useCredential” vô điều kiện.
- Endpoint theo môi trường được cấu hình qua **build config có kiểm soát**; production không đọc URL host tùy ý từ deep link/remote config thiếu xác minh.
- Network request có timeout, cancellation, phân loại lỗi và không chứa secrets trong debug logs.
- Retry **đúng lỗi tạm thời**; lỗi hostname/CA/expired không được tự động vượt qua bằng kết nối kém an toàn.

### 6.2. Phân biệt trust và pinning

**System trust** kiểm tra chain về các CA theo chính sách, tên host và các điều kiện hiện hành. **Pinning** đặt thêm giới hạn rằng leaf/intermediate phải chứa public key (thường là SPKI hash) đã được ứng dụng chấp nhận.

Pinning có thể giảm một số rủi ro trong mô hình đe dọa đặc thù, nhưng cũng có thể **tự làm ứng dụng mất kết nối hàng loạt** khi server đổi khóa/cert hoặc khi app cũ không nhận bản cập nhật. Không coi pinning là bắt buộc cho mọi app và không dùng nó để “sửa chứng chỉ không tin cậy”. Pinning **bổ sung** trust bình thường, không thay thế bước xác thực mặc định.

### 6.3. Redirect và endpoint substitution

Một request ban đầu tới `https://api.example.invalid` có thể nhận HTTP redirect tới URL khác. Cần kiểm tra:

1. Có chuyển từ HTTPS sang HTTP không? **Không được gửi thông tin nhạy cảm qua downgrade**.
2. Có chuyển sang host không nằm trong allowlist không? Không vô điều kiện chuyển Authorization header hoặc body cho host mới.
3. URL động do server hoặc deep link tạo có bị dùng làm đường “open redirect” để gửi dữ liệu không?
4. Thư viện networking đang follow redirects và copy headers theo chính sách nào? **Đo hành vi thực tế**, không đoán.

Nếu không cần redirect ở API, có thể tắt tự động follow và xử lý theo allowlist/contract rõ; khi redirect hợp lệ, kết nối HTTPS tới **host mới** vẫn cần xác minh TLS riêng.

## 7. Android Network Security Configuration

Android có **Network Security Configuration (NSC)** để đặt một số chính sách như cleartext traffic, trust anchors và debug overrides. Nó giúp mô tả policy bằng resource XML thay vì viết code `TrustManager` tùy tiện.

### 7.1. Manifest liên kết tới chính sách

Trong `AndroidManifest.xml` của module app, cấu hình liên kết (chỉ thể hiện phần liên quan):

```xml
<application
    android:networkSecurityConfig="@xml/network_security_config"
    android:usesCleartextTraffic="false">
    <!-- Activities, services và các thành phần khác -->
</application>
```

Đoạn trên là **phần `<application>` minh họa**, chưa gồm phần tử gốc `<manifest>`, các component và các thuộc tính khác của ứng dụng thật. Khi đã khai báo NSC, **chính sách cleartext thực tế còn phụ thuộc NSC và phiên bản Android**, không nên tin rằng thêm một flag vào manifest giải quyết mọi client/hệ WebView bên ngoài framework.

### 7.2. Cấu hình release chỉ tin CA hệ thống

Ví dụ ở `src/main/res/xml/network_security_config.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="false">
        <domain includeSubdomains="false">api.example.invalid</domain>
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </domain-config>
</network-security-config>
```

**Giải thích:**

- `cleartextTrafficPermitted="false"` nhằm chặn HTTP cleartext trong phạm vi API áp dụng chính sách.
- `src="system"` sử dụng nguồn trust anchor hệ thống; không tin vô điều kiện mọi chứng chỉ do người dùng cài hoặc private CA thử nghiệm.
- `includeSubdomains="false"` không tự mở rộng policy cho các subdomain ngoài host được khai báo; đây là lựa chọn có chủ đích.
- Không có `<debug-overrides>` và không có `@raw/debug_ca` trong cấu hình release.
- NSC quyết định chính sách trust của các kết nối tương thích trên Android; SDK riêng/native networking có thể dùng stack khác, cần kiểm tra từng thư viện.
- Nếu app thực sự cần domain khác như upload CDN, phải có thiết kế riêng cho host đó, **không tự chấp nhận mọi endpoint chỉ vì đã dùng HTTPS**.

**Lưu ý kỹ thuật:** hostname verification vẫn phải được stack TLS thực hiện; NSC mô tả trust anchors/cleartext policy, **không phải một danh sách hostname tự động khóa mọi URL của app**. Cần thêm kiểm tra endpoint/allowlist ở application layer khi sản phẩm yêu cầu.

### 7.3. Certificate authority thử nghiệm chỉ dành cho debug

Khi test với backend sử dụng CA nội bộ, nhóm đôi khi muốn tin root CA đó **trong debug build**. Cách kiểm soát tốt hơn trust-all:

1. Giữ cấu hình main/release như mục 7.2.
2. Tạo **resource overlay chỉ ở `src/debug`** cho NSC; không thay release.
3. Đặt CA thử nghiệm vào `src/debug/res/raw/debug_ca`, không thêm vào source set chính.
4. Dùng `debug-overrides` để chỉ thêm trust anchor khi app có `android:debuggable=true`, trong phạm vi backend thử có kiểm soát.
5. Kiểm tra APK/AAB release thực sự **không chứa hoặc không tin CA thử nghiệm**.

Ví dụ `src/debug/res/xml/network_security_config.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <debug-overrides>
        <trust-anchors>
            <certificates src="@raw/debug_ca" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
```

Đây là ví dụ **CA test**, không phải cách bỏ hostname verification: leaf certificate của server debug **vẫn phải khớp hostname**, có thời hạn và chain hợp lệ dưới CA test. Android `debug-overrides` thêm trust anchors cho ứng dụng debug theo cơ chế platform; **không đặt CA secret/private key vào app**. File `debug_ca` chỉ là public certificate CA, còn private signing key phải được bảo vệ ở hệ thống phát hành chứng chỉ, tuyệt đối không nhúng vào APK.

Đối với những kiểm thử cần so hành vi khác nhau giữa debug và release, **đừng chỉ dựa vào debug build đã cấp CA test**: phải thử một release-like build với cấu hình tin cậy thật.

### 7.4. Vì sao không nên bật tất cả user CA trong release?

Khi thiết bị có CA do người dùng/MDM cài, hành vi trust phụ thuộc chính sách app/target SDK và cấu hình NSC. Mở rộng tin cậy sang `src="user"` không phải là bước khắc phục an toàn mặc định: nó có thể cho một proxy hoặc CA không được sản phẩm quản lý chặn và giải mã kết nối. Nếu môi trường doanh nghiệp thực sự yêu cầu user CA hoặc MDM, hãy ghi rõ threat model, cách cài đặt, thiết bị, phạm vi domain và chính sách tin cậy, rồi kiểm thử riêng.

**Sai lầm phải loại bỏ:**

```kotlin
// PHẢN VÍ DỤ NGUY HIỂM — KHÔNG DÙNG TRONG ỨNG DỤNG:
val unsafeHostnameVerifier = javax.net.ssl.HostnameVerifier { _, _ ->
    true
}
// Bất kỳ giải pháp nào luôn chấp nhận hostname đều làm mất một
// phần cốt lõi của xác thực máy chủ TLS.
```

Không dùng đoạn phản ví dụ ở trên trong client hoặc test thành công; nó chỉ giúp người học nhận diện anti-pattern khi code review.

## 8. Android: OkHttp và Retrofit giữ TLS mặc định

OkHttp dựa trên cơ chế TLS của nền tảng và có khả năng xác minh hostname/certificate. Khi không có nhu cầu PKI đặc biệt, **đừng tự thay SSLSocketFactory, X509TrustManager hoặc HostnameVerifier**. Cấu hình timeout/retry ở tầng application, không tắt trust checks.

### 8.1. Khung client Kotlin

```kotlin
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.http.GET
import retrofit2.http.Path
import java.util.concurrent.TimeUnit

data class TaskDto(
    val id: String,
    val title: String,
    val revision: Long
)

interface TaskApi {
    @GET("v1/tasks/{id}")
    suspend fun getTask(@Path("id") id: String): TaskDto
}

fun createTaskApi(): TaskApi {
    val http = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        // Không thêm trust-all manager hoặc hostname verifier tùy ý.
        .build()

    val retrofit = Retrofit.Builder()
        .baseUrl("https://api.example.invalid/")
        .client(http)
        // Ví dụ cần addConverterFactory(...) của JSON converter
        // được dự án chọn (Moshi/Gson/kotlinx.serialization...).
        .build()

    return retrofit.create(TaskApi::class.java)
}
```

**Tính hoàn chỉnh:** `TaskDto` là mô hình ví dụ; để Retrofit decode JSON thành `TaskDto`, dự án cần thêm converter dependency và `addConverterFactory(...)` tương thích, hoặc đổi phương thức trả về type phù hợp. Đoạn mã minh họa **cách giữ TLS default** và không thực hiện request thật tới placeholder host. `suspend` API nên được gọi từ coroutine gắn owner phù hợp; việc sync lâu dài sau khi UI đóng thuộc WorkManager/repository, không thuộc `GlobalScope`.

**Quan trọng:** cấu hình timeout **không xử lý lỗi cert**. Khi server trả chứng chỉ sai SAN, tăng `readTimeout` chỉ khiến chẩn đoán lâu hơn, không làm endpoint đáng tin hơn.

### 8.2. Gắn token mà không rò dữ liệu

Nếu API cần bearer token:

- Lấy token tại thời điểm request qua auth repository bảo vệ credential; không hardcode vào BuildConfig/URL.
- Chỉ đính kèm token cho **host và scheme HTTPS đã được phê duyệt**.
- Xem xét redirect: không gửi token cho host mới một cách mặc định.
- Không bật logging body/Authorization header trong bản release.
- Trong debug, nếu logging network, **redact** header `Authorization`, cookie và payload nhạy cảm, không chia sẻ log lên kênh công khai.
- 401 cần xử lý session/refresh theo contract; 403 là authorization theo API, **không** tự xử lý bằng cách đổi CA hay bỏ TLS verification.
- Nếu token được refresh, tránh nhiều request đồng thời refresh vô hạn; chủ sở hữu session cần điều phối.

### 8.3. Đừng “sửa” với certificate pinning sai cách

OkHttp hỗ trợ `CertificatePinner`, nhưng chỉ nên đưa vào khi đã thiết kế:

1. Có lý do bảo mật/threat model cụ thể.
2. Pin **SPKI public key**, không lưu private key hoặc raw credential.
3. Có **ít nhất một pin dự phòng** cho khóa/cert khác thực sự được chuẩn bị.
4. Có kế hoạch rotation, thử staging và các phiên bản app cũ còn hoạt động.
5. Có kịch bản khôi phục khi khóa bị thay khẩn cấp; không “fail open” sang trust-all.
6. Biết pinning kết hợp với trust mặc định, không thay thế certificate chain/hostname validation.

Mã giả minh họa policy:

```text
Host: api.example.invalid
Trust: system CA + hostname verification
Optional SPKI pin set:
  - sha256/<base64-SPKI-hash-of-active-key>
  - sha256/<base64-SPKI-hash-of-backup-key>

Nếu leaf/intermediate không thỏa pin hoặc chain sai:
  -> TLS connection fails
  -> Không tự retry bằng HTTP hoặc disable verification
  -> Log mã lỗi an toàn + hiển thị trạng thái pending
```

Đây **không phải giá trị pin có thể copy vào app**. Không tự tính pin từ một cert không được xác thực rồi đẩy vào production; phải có quy trình phát hành/kiểm thử rotation. Một số sản phẩm có thể **không nên pin** vì chi phí vận hành và rủi ro gây outage cho người dùng.

## 9. iOS: App Transport Security và URLSession

Trên iOS, **App Transport Security (ATS)** đặt các yêu cầu an toàn cho những kết nối qua các API được ATS quản lý. `URLSession` dùng đánh giá trust của hệ thống cho HTTPS theo chính sách nền tảng. Không cần tự viết delegate chấp nhận mọi `serverTrust`.

### 9.1. Chính sách ATS trong Info.plist

Với một app dùng HTTPS hợp lệ, **không cần ngoại lệ ATS rộng**. Nếu muốn thể hiện policy rõ trong `Info.plist`:

```xml
<key>NSAppTransportSecurity</key>
<dict>
    <key>NSAllowsArbitraryLoads</key>
    <false/>
</dict>
```

Đoạn trên nằm trong cấu trúc dictionary của Info.plist thật, **không phải plist đầy đủ**. `NSAllowsArbitraryLoads=false` thường tương đương việc không bật ngoại lệ rộng; việc đặt key này không tự làm cert sai hostname trở nên hợp lệ. Không đặt `NSAllowsArbitraryLoads=true` vào production để qua lỗi TLS.

Nếu một dịch vụ nội bộ thực sự cần ngoại lệ ATS hẹp vì yêu cầu chuyển đổi, hãy giới hạn theo domain, quy trình phê duyệt và thời hạn loại bỏ; **không dùng ngoại lệ để che cấu hình TLS yếu của production**. Một ngoại lệ ATS cho HTTP/TLS minimum theo chính sách **không mặc nhiên bỏ qua kiểm tra trust/hostname**.

### 9.2. Request Swift URLSession với URL có kiểm soát

```swift
import Foundation

struct TaskPayload: Decodable {
    let id: String
    let title: String
    let revision: Int
}

enum TaskApiError: Error {
    case invalidTaskID
    case invalidURL
    case unexpectedResponse
    case httpStatus(Int)
}

func loadTask(_ id: String) async throws -> TaskPayload {
    // ID là định danh, không phải raw URL/deep link tùy ý.
    let validID = id.range(
        of: "^[A-Za-z0-9_-]{1,64}$",
        options: .regularExpression
    ) != nil
    guard validID else { throw TaskApiError.invalidTaskID }

    var parts = URLComponents()
    parts.scheme = "https"
    parts.host = "api.example.invalid"
    parts.path = "/v1/tasks/" + id
    guard let url = parts.url else {
        throw TaskApiError.invalidURL
    }

    var request = URLRequest(url: url)
    request.timeoutInterval = 20
    let (data, response) = try await URLSession.shared.data(for: request)
    guard let http = response as? HTTPURLResponse else {
        throw TaskApiError.unexpectedResponse
    }
    guard (200..<300).contains(http.statusCode) else {
        throw TaskApiError.httpStatus(http.statusCode)
    }
    return try JSONDecoder().decode(TaskPayload.self, from: data)
}
```

Đoạn mã là **khung minh họa**: cần backend test thay cho host giả, JSON schema tương ứng, auth repository, cancellation, retry/error mapping và giới hạn kích thước response. HTTPS và trust validation thuộc URLSession/system; `URLComponents` giúp xây URL đúng cấu trúc, còn ID được validate bằng allowlist riêng. **Không để user nhập một URL tùy ý để request kèm token production.**

### 9.3. Không chấp nhận serverTrust vô điều kiện

Khi dùng `URLSessionDelegate`, một số code cũ trả “use credential” cho mọi server trust challenge mà không đánh giá trust/hostname. Đây là anti-pattern có thể **làm mất một phần bảo vệ mặc định**. Nếu không có yêu cầu PKI/pinning được kiểm toán, **để URLSession thực hiện default handling**.

Nếu app dùng private enterprise PKI, cần cách phân phối CA và API `SecTrust`/networking policy phù hợp với OS được hỗ trợ; không viết một đoạn `SecTrustEvaluateWithError` tùy biến rồi kết luận “mọi chứng chỉ có chữ ký đều an toàn” nếu chưa kiểm tra đúng hostname/policy.

### 9.4. Lỗi URLSession và cách xử lý

```swift
import Foundation

enum ConnectionFailure: Equatable {
    case trustOrTLS
    case offline
    case timeout
    case cancelled
    case other
}

func categorizeTransportError(_ error: Error) -> ConnectionFailure {
    guard let urlError = error as? URLError else { return .other }
    switch urlError.code {
    case .serverCertificateUntrusted,
         .serverCertificateHasBadDate,
         .serverCertificateHasUnknownRoot,
         .serverCertificateNotYetValid,
         .secureConnectionFailed:
        return .trustOrTLS
    case .notConnectedToInternet, .networkConnectionLost:
        return .offline
    case .timedOut:
        return .timeout
    case .cancelled:
        return .cancelled
    default:
        return .other
    }
}
```

**Giới hạn:** nhóm `trustOrTLS` là nhóm chẩn đoán, **không khẳng định một mã lỗi duy nhất xác định chính xác nguyên nhân**; lỗi bắt tay có thể liên quan protocol/cipher/proxy và underlying errors. Không log nguyên URL có query chứa secrets. Một `URLError` sau khi TLS thành công có thể thuộc đường mạng; lỗi HTTP được xử lý riêng qua `HTTPURLResponse`.

## 10. Debug proxy, certificate thử nghiệm và giới hạn tin cậy

Một nhóm kiểm thử có thể dùng proxy HTTPS trên máy test để xem traffic **của chính ứng dụng mà họ được phép kiểm tra**. Proxy thường trình một certificate chain ký bởi CA thử nghiệm. Android/iOS release có thể từ chối, và đây thường là **điều đúng**.

### 10.1. Cách tổ chức thử nghiệm an toàn

1. Dùng thiết bị/lab và tài khoản test được phép, không dùng dữ liệu cá nhân production.
2. Tạo CA test có quản lý private key, đặt leaf phù hợp SAN host lab.
3. Chỉ thêm CA vào **debug flavor/device policy dành riêng cho lab**, theo cơ chế OS. Không copy private key vào app.
4. Trên Android, dùng overlay `debug-overrides`; trên iOS, quản lý certificate trust ở thiết bị test/lab bằng cơ chế được nền tảng hỗ trợ.
5. Không bật “allow any certificate”, “disable ATS”, “trust all hosts” trong mã nguồn dùng chung.
6. Thử release-like build **không tin CA lab**; nếu release vẫn kết nối qua proxy không được quản lý, điều tra cấu hình.
7. Khi kết thúc test, thu hồi/loại bỏ CA test ở thiết bị theo chính sách và đảm bảo production không phụ thuộc vào nó.

**Lưu ý:** một proxy có thể hoạt động với một app không pin nhưng không hoạt động với app có pin; đó là một kết quả cần giải thích về **pinning**, không chứng minh TLS nói chung sai. Đừng đề xuất bỏ pin trong production chỉ để debug dễ hơn.

### 10.2. Dùng endpoint lỗi chứng chỉ trong test như thế nào?

Trong lab có kiểm soát, tạo các endpoint với đặc tính riêng:

- Chứng chỉ đã hết hạn.
- Chứng chỉ chưa tới `notBefore`.
- SAN chỉ có `wrong.example.invalid` nhưng request tới `api.dev.example.invalid`.
- CA gốc không nằm trong trust store.
- Server chỉ gửi leaf và thiếu intermediate cần thiết.
- Certificate đúng nhưng server chỉ cho protocol/cipher không được client hỗ trợ.
- Chứng chỉ hợp lệ nhưng HTTP response là 401, 403, 429 hoặc 500.

Mục đích là **xác nhận app từ chối đúng ở lớp TLS**, không phải buộc client kết nối thành công với endpoint sai. Test pass cho lỗi cert là app **fail closed**, không gửi token/body và giữ dữ liệu pending.

## 11. Chẩn đoán chứng chỉ và TLS theo từng bước

Một báo lỗi `SSLHandshakeException` hoặc `URLError.secureConnectionFailed` chỉ là **đầu mối**. Quy trình tốt phải phân biệt lỗi endpoint, trust, hostname, chain và protocol.

### 11.1. Bước 1 — Xác nhận endpoint thực sự được gọi

Trước tiên ghi rõ:

- App ID, build variant, version, Android API/target SDK hoặc iOS version.
- Môi trường: dev, staging hay production; hostname và scheme (không ghi token/query nhạy cảm).
- Cơ chế gọi mạng: OkHttp, Retrofit, URLSession, WebView hay SDK bên thứ ba.
- Thời điểm lỗi và request ID nội bộ không nhạy cảm.
- Mạng thử: Wi-Fi, di động, VPN, proxy công ty, DNS đặc biệt hoặc captive portal.
- Lỗi xảy ra ở **mọi máy** hay chỉ một thiết bị/vùng mạng.
- Certificate có vừa renew, rotate key, thay intermediate, load balancer hoặc CDN không.

Nếu bản production gọi nhầm `api.dev.example.invalid`, sửa **build configuration và đường đi endpoint**, không thêm CA debug vào release. Nếu app bị redirect tới HTTP, cần sửa redirect/server/client policy, không hạ bảo mật trên thiết bị.

### 11.2. Bước 2 — Kiểm tra server bằng công cụ chuẩn

Trên máy kiểm thử **được phép truy cập endpoint**, một lệnh OpenSSL minh họa:

```bash
# Thay host placeholder bằng hostname thật thuộc môi trường kiểm thử.
openssl s_client \
  -connect api.staging.example.invalid:443 \
  -servername api.staging.example.invalid \
  -verify_hostname api.staging.example.invalid \
  -verify_return_error \
  -showcerts
```

Ý nghĩa quan trọng:

- `-connect` xác định máy/port được kết nối.
- `-servername` gửi SNI để server chọn đúng certificate cho virtual host.
- `-verify_hostname` yêu cầu kiểm tra tên host; **không** chỉ dựa vào việc verify chain trả mã thành công.
- `-verify_return_error` cho phép quá trình báo lỗi xác minh thay vì lặng lẽ tiếp tục.
- `-showcerts` hỗ trợ quan sát các certificate server gửi; điều đó **không tự xác minh** mọi cấu hình trust/hostname.

Ví dụ ở đây không chạy được với tên miền `example.invalid` vì đó là placeholder. OpenSSL có thể dùng **CA bundle/trust store khác** Android hoặc iOS; kết quả thành công trên laptop **không chứng minh** app release thành công trên điện thoại. Nếu endpoint dùng private CA, phải xác định trust roots đúng môi trường; không cố kết nối production bằng `-verify 0` hay tùy chọn bỏ kiểm chứng.

Để xem thông tin của certificate **đã thu thập hợp lệ** trong tệp PEM:

```bash
openssl x509 -in leaf.pem -noout \
  -subject -issuer -dates -ext subjectAltName
```

Nhìn vào:

1. Leaf cert có SAN chứa **đúng hostname** mà app gọi không?
2. `notBefore`/`notAfter` có phù hợp giờ hiện tại và chính sách không?
3. Issuer có khớp đường chain server thực sự cung cấp không?
4. Hostname được giải mã qua SNI có đúng không khi nhiều tên miền cùng dùng IP?
5. Có node/CDN khác đang dùng leaf hoặc intermediate cũ không?

**Không nên chỉ nhìn Subject/CN.** Client hiện đại dựa chủ yếu vào SAN và chính sách hostname verification của platform.

### 11.3. Bước 3 — Dùng curl để tách TLS và HTTP

Với host được phép, thử kết nối HTTPS, chỉ cho phép redirect tiếp tục qua HTTPS:

```bash
curl --verbose \
  --proto '=https' \
  --proto-redir '=https' \
  --location \
  https://api.staging.example.invalid/health
```

Không thêm access token thật vào dòng lệnh/lịch sử shell. Tùy phiên bản curl, certificate store và TLS backend có thể khác của mobile OS. Trường hợp `curl` trả mã lỗi xác minh chứng chỉ **không đồng nghĩa** server đã trả HTTP 4xx/5xx; có thể request chưa tới application handler.

Tránh các mẹo “chứng minh API chạy” như `curl -k`/`--insecure`. Chúng bỏ qua bước kiểm chứng TLS quan trọng, nên **không thể được tính là test kết nối an toàn PASS**. Nếu lab cần đọc một chain không tin để điều tra, tách việc xem thông tin cert khỏi quyết định app có nên tin nó.

### 11.4. Bước 4 — So sánh với chính ứng dụng di động

| Trên công cụ máy tính | Trên điện thoại | Hướng điều tra |
|---|---|---|
| OpenSSL/curl PASS | Android release FAIL | Trust store khác, NSC, cert pin, target SDK, SDK mạng riêng |
| Android debug PASS | Android release FAIL | Debug CA/overlay, endpoint flavor, debug-only proxy, certificate chain |
| iOS Simulator PASS | iPhone FAIL | Trust/ATS, clock, mạng/proxy/VPN, OS version, domain |
| Wi-Fi FAIL | Mạng di động PASS | Proxy, captive portal, DNS/router/MDM, không tự tắt TLS |
| Chỉ một vùng mạng FAIL | Vùng khác PASS | CDN/LB cert, SNI routing, cache/certificate path |
| TLS PASS nhưng UI lỗi | HTTP 401/403/schema, session, repository | Không thay chứng chỉ khi lỗi ở tầng ứng dụng |

**Phải giữ nguyên loại lỗi** khi báo kết quả. Nếu debug CA được cấu hình để tin proxy test, việc debug PASS chỉ có nghĩa **CA test đã được dùng đúng cấu hình**, không chứng minh endpoint production đáng tin ở release.

## 12. Phân loại lỗi trong Android và chính sách retry

Đôi khi app nhận được một `IOException` tổng quát bao bọc nguyên nhân cụ thể. Với OkHttp/Java, các class cần biết:

| Loại exception | Ví dụ | Hướng xử lý |
|---|---|---|
| `SSLPeerUnverifiedException` | Hostname mismatch, pin mismatch | Không bypass; điều tra identity/pinning |
| `SSLHandshakeException` | Cert chain, protocol hoặc handshake fail | Thu thập nguyên nhân đã lọc; không fallback HTTP |
| `CertificateException` / `CertPathValidatorException` | Cert không đáng tin/hết hạn/chain | Kiểm tra CA, SAN, time, chain |
| `UnknownHostException` | DNS không phân giải được | Kiểm tra endpoint/mạng, retry có giới hạn nếu tạm |
| `SocketTimeoutException` | Timeout kết nối/đọc | Retry có backoff theo loại request/idempotency |
| `UnknownServiceException` | Chính sách giao thức/cleartext không được phép, tùy stack | Kiểm tra URL và policy, không mở HTTP |
| `IOException` khác | Socket reset/mạng rớt/transport | Phân loại kỹ trước khi retry |

**Một `SSLHandshakeException` không phải lúc nào cũng là certificate error.** Nó có thể đến từ TLS version/cipher/proxy hoặc lỗi bắt tay khác. Ngược lại, `SSLPeerUnverifiedException` có thể liên quan tới certificate pinning. Dùng cause chain, log phân loại và test endpoint để điều tra thay vì so khớp một chuỗi message tiếng Anh cứng.

### 12.1. Ví dụ phân loại đơn giản, không hạ TLS

```kotlin
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException

enum class NetworkFailureKind {
    TLS_IDENTITY,
    TLS_HANDSHAKE,
    DNS,
    TIMEOUT,
    POLICY,
    TRANSPORT,
    OTHER
}

fun classifyNetworkFailure(error: Throwable): NetworkFailureKind =
    when (error) {
        is SSLPeerUnverifiedException -> NetworkFailureKind.TLS_IDENTITY
        is SSLHandshakeException -> NetworkFailureKind.TLS_HANDSHAKE
        is UnknownHostException -> NetworkFailureKind.DNS
        is SocketTimeoutException -> NetworkFailureKind.TIMEOUT
        is UnknownServiceException -> NetworkFailureKind.POLICY
        is IOException -> NetworkFailureKind.TRANSPORT
        else -> NetworkFailureKind.OTHER
    }
```

Đây là **classifier nhập môn**, chưa duyệt `cause` của lỗi bao bọc hoặc đo certificate path sâu; production cần mapping nguyên nhân thống nhất với stack thực tế. `TLS_IDENTITY` và `TLS_HANDSHAKE` là **lỗi cần fail closed**, không gọi API bằng `http://` hay cài trust-all manager sau khi gặp lỗi.

### 12.2. Không retry mù quáng mọi lỗi

| Nhóm | Có nên tự thử lại? | Vì sao |
|---|---|---|
| Mất mạng/timeout tạm thời | Có thể, với backoff, giới hạn và idempotency | Điều kiện có thể thay đổi |
| HTTP 429/503 | Theo chính sách API và hướng dẫn backoff | Server yêu cầu giảm tải/đợi |
| DNS fail nhất thời | Có thể sau khi kiểm tra URL/mạng | Có thể do offline hoặc DNS tạm |
| Sai SAN/expired/unknown root | **Không retry liên tục; không bypass** | Không tự lành chỉ nhờ spam request |
| Pin mismatch (nếu pin) | **Không bỏ pin tự động** | Cần điều tra rotation/trust |
| HTTP 401 | Theo quy trình auth/refresh/reauth | Không phải lỗi certificate |
| HTTP 403 | Không retry vô hạn | Quyền nghiệp vụ cần được giải quyết |
| JSON/schema sai | Không retry vô hạn cùng dữ liệu | Contract có thể không tương thích |
| User hủy/coroutine cancelled | Không tự gọi lại nếu request không còn cần | Tôn trọng owner và tránh side effect |

Với kết nối bất định, server có thể đã nhận request dù client timeout. Nếu có thao tác tạo/sửa dữ liệu, cần **idempotency key** và phiên bản bản ghi để retry không gây ghi trùng; TLS không bảo đảm semantics exactly once của nghiệp vụ.

## 13. Lỗi TLS khi đồng bộ nền và dữ liệu ngoại tuyến

Một yêu cầu đồng bộ có thể được khởi tạo sau khi người dùng đã rời màn hình. Trên Android, WorkManager có thể thực thi khi có mạng; trên iOS, BGTaskScheduler hoặc background URLSession được hệ điều hành điều phối theo phạm vi tương ứng. Tuy nhiên **cơ chế background không có quyền bỏ qua TLS**.

### 13.1. State machine cho công việc chờ đồng bộ

```mermaid
stateDiagram-v2
    [*] --> SavedLocal: Local transaction commit
    SavedLocal --> PendingSync: Tạo pending operation
    PendingSync --> Sending: OS cho chạy + có mạng
    Sending --> Synced: Server ACK đúng operation/revision
    Sending --> Retryable: Timeout/5xx/429
    Retryable --> PendingSync: Backoff/Retry phù hợp
    Sending --> BlockedTLS: Cert/hostname/trust failure
    Sending --> BlockedAuth: 401/403 theo policy
    BlockedTLS --> PendingSync: Trust được sửa + policy cho kiểm tra lại
    BlockedAuth --> PendingSync: Reauth/authorization hợp lệ
```

**Lưu ý:** `BlockedTLS` là trạng thái **của một operation**, không phải kết luận dữ liệu đã mất hay phải xóa. Khi backend thay chứng chỉ hợp lệ, app có thể thử lại theo policy, nhưng không tạo một vòng retry nóng liên tục trong thời gian cert chưa được sửa.

### 13.2. Phân biệt ACK với “request đã được xếp”

| Sự kiện | Dữ liệu local | UI được phép nói gì? |
|---|---|---|
| User bấm Lưu, chưa commit | Draft chưa lưu | “Đang lưu...” |
| Transaction local thành công | Đã có record + pending ID | “Đã lưu trên thiết bị” |
| Enqueue WorkManager/BG request thành công | Pending còn | “Chờ đồng bộ” |
| TLS handshake thất bại | Pending còn, chưa ACK | “Không kết nối an toàn được; sẽ thử lại khi khắc phục” |
| HTTP request thành công nhưng ACK chưa commit local | Chưa được chứng minh local synced | “Đang xác nhận đồng bộ” hoặc pending theo state |
| Server ACK đúng operation ID/revision, local cập nhật thành công | Đã synchronized theo hợp đồng | “Đã đồng bộ” |

**Không để kết quả `WorkInfo.SUCCEEDED` hoặc BG task completion thay thế kiểm tra ACK**. Scheduler hoàn tất một lượt xử lý không tự chứng minh tất cả operation đều thành công.

### 13.3. Một timeline thất bại có thể phục hồi

```text
T0: Người dùng lưu CV-103 revision 7 offline.
T1: Local DB commit task + operation op-103-r7.
T2: WorkManager/iOS scheduling có một yêu cầu chờ.
T3: Có mạng; client gọi https://api.example.invalid.
T4: Leaf certificate của môi trường test bị hết hạn.
T5: TLS handshake fail -> không gửi payload nhạy cảm.
T6: Queue giữ op-103-r7, state blocked_tls/pending theo policy.
T7: Backend triển khai certificate chain hợp lệ.
T8: App thử lại theo policy, dùng cùng operation ID.
T9: Server ACK; local cập nhật r7 synced.
```

Đây là timeline **giả định** cho bài học; không phải kết quả đã chạy. Bài kiểm thử phải chứng minh dữ liệu local còn ở T5, app không tự downgrade HTTP và chỉ báo synced khi có ACK ở T9.

### 13.4. Hai vấn đề độc lập: TLS và quyền tài khoản

Nếu người dùng đăng xuất trong khi queue còn pending:

- Không lấy token của tài khoản B để gửi operation thuộc A.
- Phân quyền vẫn do backend quyết định sau khi TLS thành công.
- Không dùng lỗi 401/403 để kết luận CA hết hạn; cũng không dùng TLS error để bắt user nhập lại mật khẩu vô ích.
- Khi chứng chỉ được sửa, request vẫn phải **kiểm tra tài khoản hiện tại** trước khi gửi lại.
- Với ảnh riêng tư chưa tải lên, file phải còn và thuộc storage policy của đúng tài khoản; không đưa ảnh vào log điều tra TLS.

## 14. Pinning và thay chứng chỉ: kế hoạch vận hành

Đội phát triển đôi khi muốn pin khóa vì lo một CA bị lạm dụng. Trước khi quyết định, xem xét **chi phí giữ kết nối lâu dài trên các phiên bản app đã phát hành**.

### 14.1. Các sự kiện có thể làm pin thất bại

| Sự kiện | Trust hệ thống | Nếu có pin |
|---|---|---|
| Renew cert với **cùng public key** theo chính sách | Thường vẫn hợp lệ nếu chain/SAN đúng | SPKI pin cũ có thể vẫn khớp |
| Renew cert với **public key mới** | Có thể hợp lệ theo CA/host | Pin cũ fail nếu chưa có pin dự phòng |
| Chuyển CDN/provider | Cert/chain thay đổi | Pin phải bao phủ khóa mới nếu policy yêu cầu |
| CA/intermediate rotation | Chain có thể đổi | Pin intermediate có thể bị ảnh hưởng |
| Key bị nghi xâm nhập | Cần đổi ngay | Không được ép app dùng khóa nghi bị lộ chỉ vì pin cũ |
| App cũ ngoài vòng hỗ trợ | System trust có thể vẫn hoạt động | Pin cũ có thể khiến app không thể cập nhật qua API |

Pinning không phải nút bật/tắt có thể cập nhật từ **chính endpoint đang bị pin làm chặn**. Nếu app cần lấy remote config để sửa pin từ một server mà client không còn kết nối được, có thể bị khóa đường khôi phục. Cần có kế hoạch **out-of-band** hoặc dự phòng đã được phân phối trước.

### 14.2. Quy trình rotation tối thiểu

1. Chuẩn bị khóa/certificate thay thế và **backup pin** trước khi cần chuyển.
2. Đưa tập pin hợp lệ vào phiên bản app được phát hành theo thời gian triển khai.
3. Đảm bảo đủ người dùng/phiên bản còn được hỗ trợ đã nhận tập pin cần thiết, hoặc có chiến lược tương thích khác.
4. Thay cert/khóa trên staging và thử đầy đủ Android/iOS, debug/release, các node CDN.
5. Thay trên production có giám sát lỗi handshake, pin mismatch và availability.
6. Có runbook rollback **không yêu cầu chấp nhận cert giả**.
7. Sau giai đoạn chuyển, loại pin cũ bằng quy trình có kế hoạch.

Nếu không thể vận hành các bước này, **system trust bình thường và giám sát chứng chỉ chặt** có thể an toàn hơn một pinning được làm nửa vời.

### 14.3. “Pin certificate” khác “pin public key”

Pin nguyên **certificate bytes** sẽ thay đổi khi leaf được reissue dù giữ cùng khóa. Pin **public key/SPKI** có thể ổn định hơn qua một số lần renew dùng cùng khóa, nhưng lại yêu cầu quản trị key rotation. Không dùng cùng một private key vô hạn chỉ để pin dễ sống. Nếu có mTLS/client certificate, thêm trách nhiệm lưu khóa riêng ở phần cứng/secure storage và vòng đời chứng chỉ client; **mTLS không thay thế auth/authorization của từng thao tác**.

## 15. Các đặc thù ngoài HTTP API thông thường

### 15.1. WebView và nội dung hỗn hợp

Một app có thể dùng HTTPS cho Retrofit nhưng lại mở WebView tải trang HTTP, script/ảnh từ host khác hoặc file/content URI. **Network Security Configuration và ATS không thay thế toàn bộ chính sách WebView**.

Với WebView/WKWebView:

- Tránh mixed content (trang HTTPS tải tài nguyên HTTP) theo chính sách an toàn.
- Không bật JavaScript bridge tùy tiện cho trang không tin cậy; xác minh origin trước khi cấp capability.
- Không tự override lỗi SSL để WebView “vẫn mở được”; Android `WebViewClient.onReceivedSslError` phải **không proceed** khi chứng chỉ không hợp lệ.
- Không truyền bearer token API vào query URL của WebView hoặc log.
- Kiểm tra redirect/cookie/session/origin theo yêu cầu sản phẩm, không suy rằng một navigation HTTPS ban đầu bảo vệ mọi nội dung thứ ba.

Nếu phải dùng một SDK tự triển khai TLS/native stack, cần **review cấu hình và hành vi riêng của SDK**, thay vì mặc định nó dùng NSC/ATS giống OkHttp/URLSession.

### 15.2. HTTPS cho upload và CDN

Với ảnh CV-102 có thể có đường đi:

```text
App --HTTPS--> API: tạo yêu cầu upload
API --HTTPS response--> App: URL upload đã được cấp phép
App --HTTPS--> Upload host/CDN: gửi file
Upload host --> API/backend: kết quả được xác nhận
App --HTTPS--> API: hoàn tất metadata công việc
```

URL upload có thể dùng host **khác** API chính. Cần cho phép host đó theo thiết kế và xác minh **chứng chỉ của host upload**, không coi nó tự được tin vì link do API trả về. Với signed upload URL, hạn chế log URL đầy đủ (query có thể chứa chữ ký/secret) và không tự đổi host/scheme để “cho chạy”. Đảm bảo upload hoàn tất trước khi báo synced.

### 15.3. HTTP/2, HTTP/3, CDN và proxy

HTTP/2 thường chạy trên TLS, còn HTTP/3 sử dụng QUIC và có cơ chế TLS 1.3 trong transport. **Bản chất xác thực máy chủ vẫn cần được bảo vệ**, nhưng cách bắt tay, log, proxy và lỗi cụ thể khác nhau. Không chẩn đoán mọi sự cố HTTP/3 bằng một giả định rằng có TCP/TLS như HTTP/1.1.

Nếu CDN có nhiều region, endpoint có thể cho kết quả khác nhau tùy IP, SNI, giao thức hoặc điểm phục vụ. Cần kiểm tra đúng URL/host và bản dựng mobile, thay vì chỉ nhìn certificate được trả từ một máy test ở một khu vực.

## 16. Quan sát lỗi TLS mà không tiết lộ bí mật

Một log hữu ích không cần chứa Authorization header hay toàn bộ response:

| Trường log/telemetry | Có thể ghi? | Ghi chú |
|---|---|---|
| App build/variant, OS API/phiên bản | Có, theo chính sách bảo vệ dữ liệu | Giúp truy nguyên thay đổi release |
| Environment/loại endpoint | Có thể | Dùng mã `prod_api`/`staging_api` thay raw URL nhạy cảm |
| Loại lỗi `tls_identity`/`tls_handshake`/`dns` | Có | Không ghi thông điệp exception nguyên văn nếu có dữ liệu nhạy cảm |
| HTTP status | Có thể | Không nhầm với lỗi TLS chưa có response |
| Operation ID giả hoặc mã nội bộ đã giảm nhạy cảm | Có thể | Tránh ánh xạ tới cá nhân khi không cần |
| Certificate fingerprint/public cert metadata | Chỉ khi thật sự cần và theo policy | Không lấy từ nguồn không tin rồi tự coi là pin hợp lệ |
| Raw access/refresh token, cookie, OTP | **Không** | Secret tuyệt đối không vào logs |
| URL đầy đủ có query signed upload | **Không** | Có thể chứa bearer-like secret |
| Payload JSON/ảnh công việc/camera | **Không** | Dữ liệu cá nhân/nghiệp vụ |
| Private key hoặc CA signing key | **Không** | Không bao giờ nhúng/log |

### 16.1. Error code cho UI

UI nên đưa ra thông điệp **có ích nhưng không phơi bày nội bộ bảo mật**:

| Loại | Thông điệp người dùng gợi ý | Việc tiếp theo |
|---|---|---|
| Offline | “Không có kết nối. Dữ liệu đã lưu trên thiết bị.” | Thử lại khi có mạng |
| Timeout | “Kết nối chậm. Vui lòng thử lại.” | Retry có kiểm soát |
| TLS/chứng chỉ | “Không thể thiết lập kết nối an toàn. Dữ liệu chưa được đồng bộ.” | Không bypass; liên hệ hỗ trợ nếu kéo dài |
| 401/session hết hạn | “Phiên đăng nhập đã hết hạn.” | Đăng nhập/refresh theo chính sách |
| 403 | “Bạn không có quyền thực hiện thao tác này.” | Không tự mở quyền chỉ vì TLS hoạt động |
| 429 | “Hệ thống đang bận. Vui lòng thử lại sau.” | Theo backoff |
| 5xx | “Dịch vụ tạm thời không khả dụng.” | Pending/retry theo policy |
| Parse/schema | “Không thể đọc dữ liệu từ dịch vụ.” | Báo lỗi hỗ trợ; không lưu payload hỏng |

Không hiển thị cho người dùng cuối nguyên chain stack trace hoặc mã nội bộ của certificate có thể chứa hostname hệ thống; cung cấp **mã lỗi hỗ trợ an toàn** nếu cần đối soát.

### 16.2. Kiểm soát việc retry sau lỗi TLS

Hệ thống có thể:

1. Giữ pending operation và `lastErrorClass=tls` trong repository.
2. Tránh retry liên tục gây hao pin, log noise và tải server vô ích.
3. Theo dõi certificate rotation ở backend và ghi nhận lỗi tập trung.
4. Khi cấu hình được sửa và có điều kiện, thử lại theo policy (app foreground, kỳ retry được lập lịch, user bấm Retry).
5. Khi retry, vẫn dùng **system trust và hostname validation** đầy đủ; không cấp phép tạm qua HTTP hay trust-all.

Việc một server lỗi chứng chỉ hôm nay không có nghĩa toàn bộ dữ liệu người dùng phải bị xóa. Khả năng **làm việc offline an toàn** và cơ chế phản hồi kết nối là một phần thiết kế mobile.

## 17. Ma trận kiểm thử cấu hình TLS, chứng chỉ và mạng

Các kịch bản sau là **đề xuất thực thi trong môi trường kiểm thử được phép**, chưa phải kết quả đã chạy. Một ca chỉ được đánh dấu `PASS` khi có quan sát và bằng chứng đúng expected. Nếu thiếu certificate fixture, backend lab, thiết bị hay quyền kiểm thử, dùng `BLOCKED`; nếu feature không áp dụng, dùng `N/A` kèm lý do.

| Mã | Điều kiện / thao tác | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| **TLS-01** | API HTTPS đúng host, cert hợp lệ, server trả 200 | Request thành công; schema được validate | App + test backend |
| **TLS-02** | Endpoint dùng leaf tự ký không được tin | Kết nối bị từ chối, không gửi token/body | TLS lab + app logs an toàn |
| **TLS-03** | Chứng chỉ đã quá `notAfter` | Fail closed với lỗi TLS; pending còn | TLS fixture + device |
| **TLS-04** | Chứng chỉ chưa đến `notBefore` | Fail closed; không tự đổi giờ hoặc bỏ check | Fixture + clock kiểm soát |
| **TLS-05** | SAN chỉ chứa host khác | Hostname mismatch, request bị từ chối | Fixture SAN + logs |
| **TLS-06** | URL theo IP trong khi SAN chỉ có DNS name | Từ chối theo hostname policy, không suy IP = hostname | Client/fixture |
| **TLS-07** | Dùng wildcard certificate sai mức subdomain | Từ chối hostname ngoài phạm vi | SAN fixture |
| **TLS-08** | Server bỏ thiếu intermediate cần thiết | Thiết bị không tự dựng được chain phải fail; sửa server | Kiểm tra chain trên các OS |
| **TLS-09** | CA gốc không ở trust store | Release từ chối, không trust-all | Android/iOS release |
| **TLS-10** | CA do user/proxy cài trên máy thử, không nằm trong policy release | Release không chấp nhận ngoài policy | Device trust test |
| **TLS-11** | Android debug có CA lab được cấu hình và cert khớp host | Debug chỉ kết nối khi chain lab hợp lệ | Debug overlay + app |
| **TLS-12** | Android release không chứa CA debug | Release không tin CA lab; config chính giữ nguyên | Inspect artifact + device |
| **TLS-13** | Android request HTTP cleartext tới API | Bị chặn bởi policy tương ứng; không gửi secret | NSC + device |
| **TLS-14** | iOS ATS không có ngoại lệ rộng, request HTTP | Không tạo kết nối không an toàn qua URLSession | Info.plist + iOS |
| **TLS-15** | HTTPS endpoint chuyển hướng xuống HTTP | Không follow downgrade cho request nhạy cảm | Mock redirect + app |
| **TLS-16** | HTTPS redirect sang host lạ | Không gửi Authorization/payload cho host lạ | Request audit an toàn |
| **TLS-17** | Server chỉ chấp nhận protocol/cipher bị client cấm | Handshake thất bại; không ép TLS yếu | TLS lab + OS matrix |
| **TLS-18** | Thiết bị OS cũ không tin root/cipher mới | Báo lỗi rõ, xác định chính sách min OS/PKI | OS thật/emulator |
| **TLS-19** | Đồng hồ thiết bị thử lệch lớn | Có thể thấy lỗi thời hạn; không bỏ validation | Device lab |
| **TLS-20** | CDN/load balancer có một node phục vụ cert cũ | Tìm được node khác biệt; tất cả đường phục vụ được sửa | Server/CDN test |
| **TLS-21** | Rotate leaf với chain/SAN hợp lệ, không pin | App còn kết nối nếu policy hệ thống tin | Release-like build |
| **TLS-22** | App có pin, server đổi SPKI ngoài tập pin | Từ chối; không tự tắt pin | Test pin có kiểm soát |
| **TLS-23** | Có backup pin cho khóa mới (nếu pin) | Rotation theo policy không gián đoạn | Version matrix |
| **TLS-24** | App cũ chưa có backup pin mới | Ghi nhận tác động/thay kế hoạch triển khai | Regression/compatibility |
| **TLS-25** | Mất kết nối khi CV-101 đang pending | Giữ local, không báo synced | Offline integration |
| **TLS-26** | Tên host sai/DNS không phân giải | Phân loại DNS, không gọi là expired cert | Network test |
| **TLS-27** | Backend chậm dẫn đến timeout | Timeout và retry theo policy/idempotency | Mock server |
| **TLS-28** | TLS thành công, API trả 401 | Xử lý session, không thay trust | Auth integration |
| **TLS-29** | TLS thành công, API trả 403 | Báo không đủ quyền, không tự retry vô hạn | Authz integration |
| **TLS-30** | TLS hợp lệ, JSON response sai schema | Báo lỗi decode/schema, không coi là TLS | API fixture |
| **TLS-31** | API trả 429/503 khi TLS vẫn hợp lệ | Backoff theo policy; không flood server | Mock server |
| **TLS-32** | Production build gọi nhầm dev endpoint | Phát hiện trước phát hành, không phát hành CA test | Build config test |
| **TLS-33** | Ghi log request thất bại có token/signed URL | Log không chứa secrets và nội dung công việc | Review sanitized logs |
| **TLS-34** | WorkManager/BG sync gặp TLS error sau khi app vào nền | Outbox giữ operation, không xóa và không báo sync | DB + scheduler test |
| **TLS-35** | So Android/iOS debug/release trên máy thật | Đúng policy trust/ATS/NSC và endpoint đã thiết kế | Device matrix |
| **TLS-36** | Server sửa cert và client gửi lại pending có operation ID cũ | Server xử lý idempotent, app chỉ báo synced sau ACK | Backend + DB audit |

**Lưu ý về expected:** với `TLS-08`, hệ điều hành có thể cache/tìm intermediate theo cơ chế riêng; một thiết bị PASS trong khi server thiếu chain **không có nghĩa server đã cấu hình đúng**. Cần kiểm tra chứng chỉ thực tế được trả và dùng client test không có intermediate cache như một phép thử bổ sung.

### 17.1. Những ca phải kiểm tra trên thiết bị thật

Ít nhất xem xét:

- Android debug/release: `TLS-03`, `TLS-05`, `TLS-09`, `TLS-11`, `TLS-12`, `TLS-13`.
- iOS/iPadOS: `TLS-03`, `TLS-05`, `TLS-09`, `TLS-14`.
- Mạng Wi-Fi có proxy/VPN/captive portal: `TLS-16`, `TLS-18`/`TLS-20` trong phạm vi môi trường thử.
- Offline/background: `TLS-25`, `TLS-34`, `TLS-36`.
- Pinning: chỉ `TLS-22`–`TLS-24` nếu **ứng dụng thật có pinning**; nếu không, đánh dấu `N/A` thay vì tự thêm pin để có thêm test.

**Máy giả lập không thay thế hoàn toàn thiết bị thật:** trust store, CA do người dùng/MDM cài, phiên bản TLS provider, mạng doanh nghiệp, thời gian máy, background scheduling và certificate chain cache có thể khác nhau.

### 17.2. Mẫu báo cáo kiểm thử chứng chỉ

```text
Case: TLS-05
App: [package/bundle ID, version, build, variant]
Platform: Android API [x] / iOS [y]
Device: [model thật hoặc emulator/simulator profile]
OS trust configuration: [system roots/CA lab có hay không]
Client stack: OkHttp/Retrofit / URLSession / SDK khác
Endpoint: https://api.staging.example.invalid/ (host fixture)
TLS fixture: leaf SAN = wrong.example.invalid
Network: [Wi-Fi/mobile/VPN/proxy được phép]
Steps:
  1. Xác minh cert fixture và SNI trên server lab.
  2. Gọi API bằng bản build tương ứng.
  3. Quan sát lỗi handshake/trust; kiểm tra request body không được gửi.
  4. Kiểm tra local pending CV-101 giữ nguyên.
Expected: hostname mismatch -> kết nối bị từ chối,
          không fallback HTTP, không báo "đã đồng bộ".
Actual: [ghi lỗi phân loại và trạng thái đã quan sát]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [certificate metadata, safe logs, state DB;
           tuyệt đối không chứa bearer token/private key/PII]
```

Đây là **mẫu chưa chạy**. Với test certificate trong điều kiện kiểm soát, ghi SAN, issuer, notBefore/notAfter và cách tạo fixture nhưng không đính kèm private key. Nếu cần so sánh server/mobile, ghi chính xác thời gian kiểm thử và timezone.

## 18. Ví dụ kiểm thử phân loại lỗi trong Kotlin

Phần logic phân loại có thể được unit test mà **không cần kết nối tới server chứng chỉ lỗi**, nhưng nó chỉ chứng minh classifier, không chứng minh TLS validation thật.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException

class NetworkFailureClassifierTest {
    @Test
    fun wrongPeerIdentityIsNotNetworkTimeout() {
        val actual = classifyNetworkFailure(
            SSLPeerUnverifiedException("Peer identity rejected")
        )
        assertEquals(NetworkFailureKind.TLS_IDENTITY, actual)
    }

    @Test
    fun failedHandshakeIsNotHttpForbidden() {
        val actual = classifyNetworkFailure(
            SSLHandshakeException("Handshake rejected")
        )
        assertEquals(NetworkFailureKind.TLS_HANDSHAKE, actual)
    }

    @Test
    fun unknownHostIsDnsProblem() {
        val actual = classifyNetworkFailure(
            UnknownHostException("Unknown test host")
        )
        assertEquals(NetworkFailureKind.DNS, actual)
    }

    @Test
    fun timeoutMayBeRetryableByPolicy() {
        val actual = classifyNetworkFailure(
            SocketTimeoutException("Test timeout")
        )
        assertEquals(NetworkFailureKind.TIMEOUT, actual)
    }
}
```

Test này dùng **đối tượng exception dựng sẵn**. Nó không mở một kết nối TLS, không chứng minh CA/SAN được platform xác minh. Cần thêm integration/device tests thực với fixture certificate trên server do nhóm kiểm soát, và test không rò credentials khi handshake bị từ chối.

### 18.1. Swift test classifier ở cấp logic

Với classifier `categorizeTransportError` trong mục 9, có thể dùng XCTest:

```swift
import Foundation
import XCTest

final class ConnectionFailureTests: XCTestCase {
    func testUntrustedCertificateIsTLSFailure() {
        let error = URLError(.serverCertificateUntrusted)
        XCTAssertEqual(
            categorizeTransportError(error),
            .trustOrTLS
        )
    }

    func testOfflineIsNotCertificateFailure() {
        let error = URLError(.notConnectedToInternet)
        XCTAssertEqual(
            categorizeTransportError(error),
            .offline
        )
    }
}
```

Code ở mục 9 đã khai báo `ConnectionFailure: Equatable`; vì enum **không có associated values**, Swift có thể tổng hợp phép so sánh cho các case. Những test này **không thay chứng cứ ATS và URLSession hoạt động trên iPhone thật**.

## 19. Bài tập tổng hợp: certificate lỗi ở staging và đồng bộ ngoại tuyến

### Đề bài

Nhóm phát triển **Nhật ký công việc** chuẩn bị release Android/iOS. API staging vừa thay certificate nhưng một node trả chứng chỉ đã hết hạn; node khác trả chứng chỉ mới nhưng thiếu intermediate. Dev Android có một CA lab được thêm theo debug flavor; bản release không được phép tin CA đó. iOS đang dùng URLSession và ATS không có ngoại lệ rộng. Người dùng có:

- `CV-101`: thay đổi title đã commit local; operation `op-101-r2` đang pending.
- `CV-102`: ảnh cần upload, file nguồn chưa bị xóa; operation `op-102-media1` đang pending.
- `CV-103`: công việc đã từng đồng bộ, dữ liệu local có thể đọc offline theo quyền đã định.

Backend test hỗ trợ idempotency key bằng `operationId`. Không có yêu cầu bắt buộc xử lý trong một số giây cố định. Nhóm có quyền chỉnh cấu hình **môi trường kiểm thử** và dùng certificate fixture giả để tạo lỗi; không dùng private key production trong bài tập.

### Yêu cầu thực hiện

1. Vẽ lại đường đi request theo các lớp: DNS → kết nối → TLS/hostname/chain → HTTP → JSON → repository. Gắn **mỗi symptom** vào một lớp.
2. Xác định SAN, issuer, notBefore/notAfter, intermediate và trust store được dùng cho hai node staging. Giải thích vì sao debug có thể khác release.
3. Dùng OpenSSL/curl trên **host test được phép**, gồm `-servername` và `-verify_hostname`; không dùng `-k` làm kết quả thành công.
4. Tạo Android NSC release chỉ tin hệ thống và một debug overlay có CA lab; chứng minh APK release không chứa CA debug.
5. Tạo iOS ATS policy không có ngoại lệ rộng và gọi API bằng URLSession mặc định; nếu cần private CA ở lab, mô tả cách thiết bị test tin CA có kiểm soát.
6. Viết classifier lỗi Android/iOS và giữ lỗi certificate riêng với DNS, timeout, HTTP 401/403/429/5xx và JSON schema.
7. Khi handshake fail, xác minh CV-101/CV-102 vẫn pending; không xóa ảnh và không báo đã đồng bộ.
8. Sau khi server sửa chain và certificate, gửi lại operations với **cùng operationId**; chứng minh backend không tạo hiệu ứng trùng.
9. Thử redirect HTTPS→HTTP và HTTPS→host lạ; kiểm tra không rò Authorization header hoặc payload.
10. Nếu nhóm cân nhắc pinning, viết kế hoạch backup pin/rotation/phiên bản app cũ; nếu không pin, giải thích lý do vận hành hợp lý.
11. Thực thi hoặc lên kế hoạch có trạng thái rõ cho ít nhất `TLS-01`, `TLS-03`, `TLS-05`, `TLS-08`, `TLS-11`, `TLS-12`, `TLS-14`, `TLS-15`, `TLS-16`, `TLS-25`, `TLS-33`, `TLS-34` và `TLS-36`.
12. Nộp biên bản có build, thiết bị, OS, endpoint, SAN/chain fixture, expected/actual, operation ID và bằng chứng **không chứa secret**.

### Tự đối chiếu kết quả thiết kế

| Tình huống | Kết quả mong đợi |
|---|---|
| Debug có CA thử nghiệm đúng policy | Có thể tin CA lab trong phạm vi debug, hostname vẫn phải đúng |
| Release gặp CA lab không được phép | Fail TLS; không tự bật trust-all |
| Cert staging hết hạn | Fail closed; app giữ dữ liệu local |
| Leaf hợp lệ nhưng thiếu intermediate cần thiết | Kiểm tra/sửa chain server; không tắt trust |
| Cert đúng nhưng backend trả 401 | Xử lý session; không gọi là lỗi chứng chỉ |
| HTTPS redirect sang HTTP | Không gửi token/body qua HTTP |
| App offline | Hiển thị local, pending sync còn |
| Bản sửa đã enqueue | Chỉ có ý nghĩa “chờ đồng bộ”, chưa có backend ACK |
| Server nhận operation rồi client mất ACK | Retry cùng key và reconcile/idempotency |
| Server sửa chứng chỉ hợp lệ | Chỉ sync khi TLS và authorization hợp lệ, rồi ACK đúng revision |
| Pin mismatch (nếu có pin) | Không tự vô hiệu hóa pin; áp dụng runbook rotation |

### Checklist trước khi nộp

- [ ] Phân biệt lỗi TLS/certificate với DNS, timeout, HTTP, JSON và authorization.
- [ ] Cấu hình host HTTPS theo đúng môi trường và chặn cleartext/HTTPS downgrade.
- [ ] Android release không chứa debug CA hoặc trust-all manager; NSC được kiểm tra theo variant.
- [ ] iOS ATS không có ngoại lệ rộng không cần thiết; URLSession dùng trust mặc định hoặc policy PKI được quản lý.
- [ ] Kiểm tra SAN, time validity, issuer/intermediate và trust store, không chỉ Common Name.
- [ ] Có test hostname mismatch/expired/unknown CA; test PASS là từ chối kết nối sai.
- [ ] Có xử lý clock sai và thiết bị/OS trust khác nhau.
- [ ] Có chính sách redirect và không rò token/signed URL vào host lạ/log.
- [ ] Nếu có pinning, có backup pin, rotation, rollback và đánh giá app cũ.
- [ ] Local operation và file ảnh tồn tại khi mạng/TLS lỗi; “synced” chỉ sau ACK.
- [ ] Retry có backoff/idempotency và không flood khi certificate vẫn sai.
- [ ] Báo cáo PASS/FAIL/BLOCKED/N/A trung thực, có device/build/fixture và không chứa private key/secrets.

### Câu hỏi tự kiểm tra

1. Vì sao `https://` chưa đủ để khẳng định đang kết nối đúng máy chủ?
2. Vai trò khác nhau của SAN, notAfter, issuer, intermediate CA và trust store là gì?
3. Vì sao certificate hợp lệ trên laptop nhưng bị Android release từ chối?
4. Tại sao có thể Android debug kết nối thành công với CA lab còn release thất bại và điều đó **có thể là đúng**?
5. Vì sao phải có `-verify_hostname` khi chẩn đoán với OpenSSL, thay vì chỉ nhìn chứng chỉ đã được CA ký?
6. Khi client báo `SSLHandshakeException`, đã có HTTP 403 từ API chưa? Cần kiểm tra những lớp nào?
7. Vì sao không dùng `HostnameVerifier { _, _ -> true }` hoặc `NSAllowsArbitraryLoads=true` để sửa lỗi production?
8. App ATS có được “sửa” một certificate sai SAN chỉ bằng ngoại lệ HTTP không? Tại sao?
9. Nếu API HTTPS redirect sang một host khác, cần kiểm tra những gì trước khi gửi Authorization header?
10. Pinning có thể tăng bảo vệ nhưng cũng làm app ngừng hoạt động sau key rotation như thế nào?
11. Nếu local có CV-101 pending và backend certificate hết hạn, UI nên nói gì và có được xóa pending không?
12. Tại sao `WorkInfo.SUCCEEDED` hoặc việc BGTask được schedule chưa đủ để hiển thị “Đã đồng bộ”?
13. Vì sao phép thử `curl -k` không chứng minh ứng dụng đáp ứng yêu cầu TLS?
14. Cần những thông tin build, OS, mạng và certificate fixture nào để một đồng nghiệp có thể tái hiện lỗi handshake?

**Kết luận:** kiểm tra TLS trong ứng dụng di động là **kiểm tra danh tính và tính đáng tin của kết nối**, không chỉ kiểm tra “có Internet” hay “API trả 200”. Hãy bảo đảm đúng HTTPS endpoint, chuỗi chứng chỉ và SAN, để Android/iOS xác minh TLS theo chính sách hệ thống, phân tách CA debug khỏi release, quản lý pinning/rotation cẩn trọng và tuyệt đối không bypass trust khi lỗi. Khi network hoặc certificate không hợp lệ, dữ liệu đã lưu local và hàng đợi đồng bộ phải được bảo toàn; ứng dụng chỉ báo thành công sau **kết nối an toàn, authorization hợp lệ và ACK nghiệp vụ thực sự**. Những kết luận đó cần được chứng minh trên bản build và thiết bị phù hợp, không chỉ từ một câu lệnh kết nối trên máy phát triển.

