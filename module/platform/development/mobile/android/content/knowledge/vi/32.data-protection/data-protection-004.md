# Dùng HTTPS và Network Security Configuration theo môi trường

## 1. Bối cảnh: ứng dụng học tập có ba môi trường nhưng chỉ một yêu cầu bảo vệ dữ liệu

Bạn xây dựng ứng dụng học tập Android bằng **Kotlin và Jetpack Compose**. Người học đăng nhập, tải danh sách bài qua API, viết ghi chú vào **Room**, lưu tuỳ chọn bằng DataStore, và dùng **WorkManager** đồng bộ ghi chú khi có mạng. Màn hình được quản lý bằng ViewModel/Flow; ứng dụng cuối cùng được phát hành qua Google Play.

Bài học thuộc mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu trữ qua Room, đồng bộ khi mất mạng và xử lý tác vụ nền bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trong phạm vi **Bảo vệ dữ liệu**, bài này tập trung bảo vệ kết nối mạng theo môi trường, không thay thế các bài về bảo vệ dữ liệu tại chỗ hay kiểm soát quyền truy cập.

Dự án có ba môi trường mạng:

| Môi trường | Ví dụ hostname | Ai dùng? | Yêu cầu cơ bản |
| --- | --- | --- | --- |
| **Development** | `dev-api.learning.example` | Lập trình viên, emulator, CI test | Ưu tiên HTTPS; nếu cần CA nội bộ, chỉ tin trong bản debug |
| **Staging** | `staging-api.learning.example` | QA, kiểm thử tích hợp | HTTPS với certificate/hostname hợp lệ; không tự bỏ kiểm tra TLS |
| **Production** | `api.learning.example` | Người học thật | HTTPS bắt buộc, không cho HTTP, không mang debug CA vào bản phát hành |

Các hostname có đuôi `.example` **chỉ để minh hoạ**, không phải endpoint thật có thể gọi được. Khi tích hợp, thay bằng hostname bạn sở hữu/cấu hình DNS và TLS đúng.

Lỗi thường gặp:

- Bản debug không truy cập được server nội bộ vì certificate của CA chưa được Android tin cậy; nhóm sửa bằng cách thêm `trustAllCertificates` rồi vô tình đẩy sang release.
- API production dùng HTTPS nhưng một endpoint upload ghi chú được gắn nhầm `http://` trong BuildConfig.
- Một WebView trong bài học tải trang `https://` nhưng ảnh, iframe hoặc script lại dùng `http://`.
- Nhóm bật `cleartextTrafficPermitted="true"` ở `base-config` để test máy ảo, quên tắt trước khi phát hành.
- Người thử nghiệm cài CA vào máy rồi nghĩ rằng ứng dụng Android hiện đại mặc nhiên tin mọi user CA.
- WorkManager retry liên tục vì SSL handshake thất bại; người dùng chỉ thấy “Đang đồng bộ” mà không biết đó là cấu hình TLS sai.
- Bản staging có chứng chỉ private CA được đóng gói vào production vì dùng chung một cấu hình không được kiểm tra theo variant.

**Mục tiêu của bài:** xây dựng quy tắc **HTTPS nghiêm ngặt mặc định**, chỉ mở rộng trust hoặc ngoại lệ HTTP trong phạm vi môi trường được kiểm soát; kiểm thử đúng **ứng dụng đã đóng gói** chứ không chỉ đọc XML trong thư mục nguồn.

### Kết quả học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích HTTPS/TLS bảo vệ nội dung, xác thực máy chủ và tính toàn vẹn trong tình huống người học gửi token và ghi chú.
2. Phân biệt `applicationId`, build type/flavor, `BuildConfig.API_BASE_URL` và **Network Security Configuration (NSC)**.
3. Biết mặc định về cleartext và trusted CAs thay đổi theo **target SDK** và phiên bản Android.
4. Tạo một `src/main/res/xml/network_security_config.xml` an toàn cho release.
5. Gắn NSC vào `AndroidManifest.xml` và kiểm tra merged manifest sau build.
6. Dùng **resource overlay** để bản debug có thêm trust anchor hoặc ngoại lệ HTTP đúng **một domain**.
7. Sử dụng `debug-overrides` đúng ngữ nghĩa `android:debuggable`; không nhầm với mọi build mang tên “staging”.
8. Dựng Retrofit/OkHttp trên HTTPS và biết tại sao base URL đúng **chưa đủ** nếu có redirect, WebView, SDK bên thứ ba hoặc custom networking.
9. Tránh `TrustManager` chấp nhận mọi certificate, `HostnameVerifier` trả true và trust store mở rộng toàn cục.
10. Viết test kiểm tra `NetworkSecurityPolicy`, thử certificate hợp lệ/không hợp lệ và nghiệm thu release artifact.
11. Phân tích lỗi TLS trên emulator/thiết bị và cách sửa phù hợp từng môi trường.
12. Đưa ra checklist trước khi phát hành Google Play, bao gồm dữ liệu offline được đồng bộ bởi WorkManager.

## 2. HTTPS bảo vệ điều gì, và không bảo vệ điều gì?

HTTP gửi thông điệp không được mã hóa và không cung cấp xác thực endpoint ở mức TLS. Trên mạng Wi-Fi công cộng hoặc hệ thống mạng có trung gian độc hại, lưu lượng HTTP có thể bị quan sát hoặc chỉnh sửa.

HTTPS là HTTP chạy qua **TLS**. Với certificate và hostname được xác minh đúng, TLS cung cấp:

- **Bảo mật nội dung truyền tải:** token đăng nhập, ghi chú, thông tin khoá học không được gửi rõ qua mạng.
- **Tính toàn vẹn:** kẻ đứng giữa không thể dễ dàng thay đổi response/download mà không làm phiên TLS bị lỗi.
- **Xác thực endpoint:** client kiểm tra server nắm certificate hợp lệ cho hostname được truy cập theo chuỗi tin cậy.

~~~mermaid
flowchart LR
    UI["Compose / ViewModel"] --> Repo["Repository"]
    Repo --> Room["Room: ghi chú và pendingSync"]
    Repo --> HTTP["Retrofit / OkHttp HTTPS"]
    Worker["WorkManager sync"] --> HTTP
    HTTP --> TLS["TLS + xác minh CA, hostname"]
    TLS --> API["API đúng môi trường"]
    API --> TLS
    TLS --> Repo
~~~

**HTTPS không tự giải quyết:**

- **Phân quyền:** token hợp lệ của người A không được đọc ghi chú người B; server phải xác thực và kiểm soát quyền.
- **Lưu trữ cục bộ:** Room, cache, logcat và file đính kèm có thể cần chính sách mã hoá/backup riêng.
- **XSS / nội dung web độc hại:** HTTPS chỉ xác thực kênh, không chứng minh HTML hoặc JavaScript vô hại.
- **Dữ liệu nhập sai hoặc xung đột:** TLS không thay việc xác minh ACK đúng `localRevision` trong hàng đợi sync.
- **Máy chủ đã bị xâm nhập:** nếu endpoint hợp lệ trả nội dung độc hại, chứng chỉ TLS hợp lệ không bảo đảm ứng dụng đó an toàn về nghiệp vụ.

### 2.1. Đừng nhầm “có ổ khóa HTTPS” với mọi kết nối đều an toàn

Một màn có thể gọi:

~~~text
https://api.learning.example/v1/lessons       (đúng)
https://api.learning.example/v1/login         (đúng)
http://dev-api.learning.example/v1/notes      (sai nếu ở release)
http://cdn.learning.example/avatar.png         (sai)
ws://api.learning.example/events              (không được TLS bảo vệ)
wss://api.learning.example/events             (WebSocket qua TLS)
~~~

Bên cạnh Retrofit, hãy kiểm kê:

- URL ảnh của Coil/Glide.
- API upload/download và link đính kèm.
- Tài liệu trong WebView.
- Deep links do server trả về.
- SDK analytics, crash, quảng cáo, đăng nhập.
- WebSocket hoặc SDK dùng kết nối riêng.
- Redirect và endpoints được tạo trong background Worker.

Một `API_BASE_URL="https://..."` không kiểm soát tự động những kênh này.

## 3. Hai lớp cấu hình khác nhau: chọn máy chủ và đặt chính sách tin cậy

Có thể xem đường đi của một request như hai câu hỏi:

1. **Đến máy chủ nào?** Ví dụ `BuildConfig.API_BASE_URL` chọn URL cho debug, staging hoặc production.
2. **Kết nối tới máy chủ đó có hợp lệ và được bảo vệ không?** NSC điều chỉnh cleartext policy, trusted CA và một số tính năng TLS theo domain.

~~~text
Build variant
    |
    +-- BuildConfig.API_BASE_URL  -> hostname & scheme dự định gọi
    |
    +-- Merged AndroidManifest   -> networkSecurityConfig resource ID
                                      |
                                      v
                           resource overlay theo variant
                                      |
                          Network Security Configuration XML
                                      |
                          Platform TLS / HTTP stacks phù hợp
~~~

| Thuộc tính | Có làm gì? | Không làm gì? |
| --- | --- | --- |
| `API_BASE_URL` | Chọn hostname/scheme mà repository gọi | Không xác minh certificate thay TLS stack |
| `android:networkSecurityConfig` | Chỉ đến XML NSC đã được đóng gói | Không tự đổi URL HTTP thành HTTPS |
| `cleartextTrafficPermitted` | Chỉ định có cho phép cleartext ở scope phù hợp hay không | Không mã hoá gói HTTP thành HTTPS |
| `trust-anchors` | Xác định CA tin cậy cho các kết nối TLS chịu quản lý NSC | Không thay server certificate hợp lệ và hostname verification |
| `debug-overrides` | Thêm debug trust anchors khi app debuggable | Không đồng nghĩa “mọi staging build đều được debug trust” |
| `android:debuggable` | Cho biết package được chạy ở chế độ debug | Không phải cách thiết lập endpoint backend |

**Chính sách mục tiêu của bài:**

> Production và staging phải gọi HTTPS. Development cũng ưu tiên HTTPS với CA tin cậy. Chỉ dùng HTTP allowlist trong **debug variant tạm thời** khi một endpoint test chưa có TLS, với giới hạn rõ và test bảo đảm không lọt vào release.

## 4. NSC và các mặc định Android phải hiểu đúng

### 4.1. Android 7.0 trở lên: khai báo bằng XML

**Network Security Configuration** được hỗ trợ từ **Android 7.0, API 24**. Bạn khai báo `res/xml/network_security_config.xml` rồi tham chiếu từ `AndroidManifest.xml`, thay vì viết Java/Kotlin code để bỏ qua các kiểm tra certificate.

NSC quản lý một số chính sách, trong đó:

- `base-config`: cấu hình mặc định khi không có domain rule phù hợp.
- `domain-config`: cấu hình riêng theo hostname, có thể lồng và phân cấp.
- `trust-anchors`: các CA được phép tin.
- `debug-overrides`: trust anchors bổ sung khi ứng dụng `android:debuggable=true`.
- `pin-set`: certificate/public-key pinning tùy chọn, có rủi ro vận hành.
- Một số tính năng bảo mật mới như Certificate Transparency và Encrypted Client Hello tùy **API level và networking library**.

### 4.2. Mặc định cleartext và CA theo target SDK

| Nhóm target SDK | Mặc định cleartext khi không override | Trusted CAs mặc định theo NSC |
| --- | --- | --- |
| Target API 23 hoặc thấp hơn | Cho phép cleartext theo các mặc định lịch sử | System CAs và user-added CAs trong nhiều trường hợp |
| Target API 24–27 | Cho phép cleartext theo mặc định lịch sử | System CAs |
| Target API 28 trở lên | Cleartext **không được phép mặc định** | System CAs |

Đây là **mặc định theo target SDK**, không phải chỉ do số phiên bản hệ điều hành đang cài. Một ứng dụng Android mới có thể nhắm API cao hơn nhưng vẫn cần kiểm tra hành vi thực tế trên các thiết bị và thư viện được hỗ trợ.

**Chú ý bảo mật quan trọng:** target API 28+ đã mặc định chặn cleartext, nhưng viết rõ `cleartextTrafficPermitted="false"` trong `base-config` giúp thể hiện chủ đích, hỗ trợ việc review cấu hình và tránh vô tình mở rộng khi thay mục tiêu build.

### 4.3. Chuyện gì xảy ra với `android:usesCleartextTraffic`?

Thuộc tính manifest:

~~~xml
<application
    android:usesCleartextTraffic="false"
    ... />
~~~

có ý nghĩa với một số phiên bản và stack, nhưng **không nên là cơ chế duy nhất**:

- Trên Android **API 24+**, khi ứng dụng có NSC, việc kiểm soát cleartext nên được định nghĩa bằng NSC; thuộc tính `usesCleartextTraffic` không phải nguồn quyết định thay XML.
- Thuộc tính này được Android documentation đánh dấu đang tiến tới **deprecated / ignored cho app target API 38+**; vì vậy thiết kế lâu dài cần dựa vào NSC.
- Nếu còn hỗ trợ Android API 23, có thể cần cả `android:usesCleartextTraffic="false"` để quản lý nền tảng cũ không hỗ trợ NSC.
- Một số kết nối socket tự viết hoặc thư viện mạng với TLS stack riêng có thể không tuân theo policy như platform HTTP; phải kiểm thử các client được dùng trong app.

**Đừng coi một dòng manifest là firewall tổng quát ngăn được mọi byte plaintext.** Đây là chính sách ở lớp networking có hỗ trợ, không thay mã nguồn và kiểm thử.

### 4.4. Ngoại lệ localhost trên Android mới

Tài liệu Android hiện hành mô tả: từ **Android 17 (API 37)**, nếu không có cấu hình localhost tường minh, nền tảng có thể thêm **localhost configuration ngầm** cho `localhost` và các loopback address như `127.0.0.1`. Cấu hình ngầm này **cho phép cleartext** và có một số ngoại lệ CT/pinning phù hợp phát triển cục bộ.

Vì thế:

- **Không** viết test release giả định `isCleartextTrafficPermitted("localhost")` luôn false trên mọi Android.
- Với release, ưu tiên không sử dụng loopback HTTP cho luồng dữ liệu người dùng. Nếu sản phẩm bắt buộc dùng localhost, cần khai báo/test chính sách tường minh theo các API mục tiêu.
- `10.0.2.2` trên Android Emulator là **alias truy cập host máy tính**, không phải địa chỉ loopback `127.0.0.1` trong máy Android; đừng tự suy luận nó có cùng ngoại lệ localhost.
- Không dùng ngoại lệ localhost để suy ra HTTP tới `api.learning.example` hay mạng LAN được phép.

### 4.5. Domain rule không phải URL đầy đủ

Trong XML:

~~~xml
<domain-config cleartextTrafficPermitted="false">
    <domain includeSubdomains="false">api.learning.example</domain>
</domain-config>
~~~

`<domain>` chứa **hostname**, không phải `https://api.learning.example:443/path`. Đừng chèn scheme, cổng hoặc route vào trường này.

`includeSubdomains="false"` chỉ áp dụng hostname đó; bật true mới áp dụng cả các subdomain theo rule. Khi có nhiều domain rule cùng bao phủ một hostname, **quy tắc cụ thể hơn** được dùng. Cần xem cả scope thực và cấu hình kế thừa, không chỉ lướt một dòng có `cleartextTrafficPermitted=false`.

## 5. Cấu hình nền an toàn cho production

### 5.1. Manifest dùng một resource name thống nhất

Trong `app/src/main/AndroidManifest.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:networkSecurityConfig="@xml/network_security_config"
        android:usesCleartextTraffic="false">
        <!-- Activities, services, receivers của ứng dụng -->
    </application>

</manifest>
~~~

**Ghi chú:**

- `android.permission.INTERNET` cần thiết nếu app truy cập mạng.
- `networkSecurityConfig` trỏ đến tên resource được merge theo **build variant**.
- `usesCleartextTraffic=false` hữu ích khi còn hỗ trợ một số thiết bị cũ; trên API 24+ có NSC, **NSC là cấu hình chính**.
- Đây là **mảnh manifest minh hoạ**. Trong app thật, application còn `android:name`, theme, components; không được thay cả manifest bằng đoạn ngắn này và làm mất khai báo đang có.
- Nếu thư viện hoặc flavor khai báo manifest riêng, kiểm tra **merged manifest**, không chỉ đọc file `src/main`.

### 5.2. NSC chính — mặc định không HTTP, chỉ tin system CA

Trong `app/src/main/res/xml/network_security_config.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

Cấu hình này thể hiện hai chủ đích:

1. Những hostname không có ngoại lệ sẽ **không được phép cleartext** với các networking stack tuân theo NSC.
2. Các kết nối HTTPS được xác minh theo **system CAs**; ứng dụng không tự tin các CA người dùng thêm vào hoặc CA tùy ý đóng gói.

**Quan trọng:** XML **không cấp HTTPS** cho một server vốn chỉ có HTTP. Server phải cung cấp TLS với certificate hợp lệ và client phải gọi URL `https://`.

### 5.3. Nếu cần cấu hình rõ domain production

Bạn có thể thêm một `domain-config` chỉ rõ hostname quan trọng, dù `base-config` đã nghiêm ngặt:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="false">
        <domain includeSubdomains="false">api.learning.example</domain>
    </domain-config>
</network-security-config>
~~~

Ở ví dụ này `domain-config` không thay đổi behavior so với base; nó làm rõ domain cần kiểm thử. Nếu không có nhu cầu khác biệt, **giữ cấu hình nhỏ** thường dễ review và ít mắc lỗi hơn.

Không sử dụng `includeSubdomains=true` theo thói quen nếu các subdomain có mục đích/CA khác nhau. Hãy mô tả rõ hosts thực tế được phép gọi; release không cần allowlist HTTP cho staging hay debug.

## 6. Build variants và resource overlay: tách môi trường đúng lớp

Gradle có thể tạo build variants từ **build types** và **product flavors**. Với bài này, cần phân biệt tên variant với bản thân cấu hình bảo mật.

Một cách dễ học:

~~~text
app/
  src/
    main/
      AndroidManifest.xml
      res/xml/network_security_config.xml   <-- strict default
    debug/
      res/xml/network_security_config.xml   <-- debug overlay
      res/raw/dev_root_ca.pem                 <-- CA debug only (nếu dùng)
    release/
      (không cần NSC riêng: dùng strict main)
~~~

Với cấu hình này:

- **debug:** resource cùng tên trong `src/debug` override cấu hình main.
- **release:** không có overlay debug nên dùng XML ở `src/main`.
- Manifest có thể **giữ nguyên resource reference** `@xml/network_security_config` ở mọi variant, nhưng **nội dung resource được đóng gói khác nhau**.
- CA file trong `src/debug/res/raw` không được đưa vào source set main hoặc release.
- **Đừng dựa vào chữ “release” trên file name.** Cần kiểm tra resource và merged manifest của APK/AAB thực tế; flavor-specific/variant-specific overlays có thể thay kết quả.

### 6.1. Tách URL và chính sách bảo mật

Một ví dụ trong `app/build.gradle.kts`:

~~~kotlin
android {
    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        getByName("debug") {
            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://dev-api.learning.example/\""
            )
        }
        getByName("release") {
            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://api.learning.example/\""
            )
        }
    }
}
~~~

- `API_BASE_URL` đổi endpoint theo build type.
- XML NSC đổi trust/cleartext policy theo resource overlay.
- Cả hai phải được **kiểm tra cùng nhau** trong variant cuối cùng.
- Nếu dự án có flavor **staging** hoặc production, URL phải có cấu hình flavor/variant phù hợp, ví dụ `stagingDebug` và `productionRelease`. Các giá trị trong ví dụ trên chỉ dành cho thiết lập **hai build types** đơn giản; không tự áp vào mọi flavor mà không cấu hình lại.

**Không** biến URL môi trường thành một TextField người dùng có thể sửa trên bản production, rồi cho phép họ trỏ token thật vào server HTTP. Nếu ứng dụng có tính năng chọn server, cần policy riêng, xác thực host và xác nhận bảo mật kỹ hơn.


## 7. Debug vẫn nên dùng HTTPS: thêm một CA nội bộ mà không làm yếu release

Giả sử `dev-api.learning.example` đã hỗ trợ HTTPS nhưng certificate do CA nội bộ ký. Android mặc định tin **system CAs**, không nhất thiết tin CA nội bộ này. Cách khắc phục đúng là cung cấp **đúng CA tin cậy của môi trường debug**, không bỏ qua kiểm tra chứng chỉ.

### 7.1. NSC trong debug resource overlay

Trong `app/src/debug/res/xml/network_security_config.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <debug-overrides>
        <trust-anchors>
            <certificates src="@raw/dev_root_ca" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
~~~

Đặt certificate công khai của **CA debug** ở:

~~~text
app/src/debug/res/raw/dev_root_ca.pem
~~~

`@raw/dev_root_ca` là **Android resource identifier**, không kèm extension. Nội dung resource phải là chứng chỉ CA hợp lệ ở định dạng PEM hoặc DER theo tài liệu; **không bao giờ** đóng gói private key của CA vào APK.

**Quan trọng:** các đường dẫn trên là ví dụ về vị trí file. Bài học không cung cấp một certificate thật và không yêu cầu bạn tin một CA không rõ nguồn gốc. Nhóm vận hành phải tự cấp, xác minh fingerprint/nguồn cấp CA và quản lý vòng đời certificate.

### 7.2. Vì sao `debug-overrides` tốt hơn TrustManager bỏ xác thực?

`debug-overrides`:

- Chỉ có hiệu lực **khi `android:debuggable=true`**.
- Trust anchors trong `debug-overrides` được **thêm vào mọi cấu hình TLS của ứng dụng debug**, không chỉ hostname dev. Vì vậy chỉ dùng CA thử nghiệm đáng tin cậy do nhóm kiểm soát; nếu cần giới hạn một domain, đặt CA ở `domain-config` trong source set riêng của variant đó.
- Cấu hình declarative ở lớp Android platform, dễ review.
- Cho phép app tiếp tục thực hiện hostname verification và path validation theo TLS stack, thay vì chấp nhận mọi thứ.
- Không yêu cầu code `if (BuildConfig.DEBUG) trustAll` xuất hiện trong thư viện HTTP.
- Cho phép **CA của debug** không được đưa vào source set release nếu dùng resource overlay đúng.

### 7.3. Một điểm cần biết nếu sản phẩm có certificate pinning

Theo tài liệu Android, CA trust anchor được thêm trong `debug-overrides` có thể **bỏ qua pinning** cho certificate chain được ký bởi debug CA (hành vi `overridePins` mặc định của debug-overrides). Đây là mục đích phục vụ debug/TLS interception có kiểm soát.

Vì thế:

- Không lấy kết quả “debug qua CA nội bộ thành công” để kết luận release sẽ qua pinning hoặc CA policy.
- Không đóng gói debug CA vào release.
- Không dùng pinning như giải pháp duy nhất; cần TLS, hostname validation, quản lý server cert, backup pins nếu quyết định pin.
- Khi kiểm thử release, dùng **release-like build không debuggable** với trust store và resource thực tế.

### 7.4. Vì sao cài CA vào thiết bị chưa chắc giúp app tin CA?

Từ các cấu hình Android hiện đại nhắm API 24+, system CAs được tin mặc định; **user-added CA** không mặc nhiên được tin như các app target rất cũ. Proxy debug cài certificate vào “User credentials” có thể vẫn gặp TLS error.

Không khắc phục bằng cách khai báo rộng:

~~~xml
<!-- CỐ TÌNH SAI: không dùng trong cấu hình release thông thường. -->
<base-config>
    <trust-anchors>
        <certificates src="system" />
        <certificates src="user" />
    </trust-anchors>
</base-config>
~~~

Cấu hình này cho phép **mọi CA do người dùng/quản trị thiết bị thêm** trở thành trust anchor của app theo scope, mở rộng đáng kể phạm vi tin cậy. Nếu doanh nghiệp có yêu cầu MDM/proxy riêng, hãy đánh giá rủi ro theo deployment model và khoanh vùng domain phù hợp; không đưa vào production đại trà chỉ để “hết lỗi SSL”.

## 8. Nếu buộc dùng HTTP trong development: ngoại lệ chỉ cho domain cụ thể

**Khuyến nghị:** cung cấp HTTPS cho backend dev bằng certificate hợp lệ hoặc CA debug. Chỉ khi một server test tạm chưa có TLS và dữ liệu hoàn toàn giả lập, mới cân nhắc cho phép HTTP **ở đúng debug variant**.

### 8.1. Ví dụ debug NSC có ngoại lệ HTTP hẹp

Thay nội dung `app/src/debug/res/xml/network_security_config.xml` bằng cấu hình **thay thế** sau (không tạo hai file XML cùng đường dẫn):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">dev-api.learning.example</domain>
    </domain-config>

    <debug-overrides>
        <trust-anchors>
            <certificates src="@raw/dev_root_ca" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
~~~

Điều này **chỉ cho phép** cleartext tới `dev-api.learning.example` trong variant đóng gói XML này; các hostname khác tiếp tục theo `base-config=false`.

Cần hiểu:

- `cleartextTrafficPermitted=true` **không chuyển request thành HTTP**; nó chỉ cho phép các client chịu NSC thực hiện HTTP nếu code thật gọi `http://dev-api.learning.example`.
- `domain` không chứa `http://`, port hoặc path; một rule domain áp dụng cho hostname, không chỉ `/v1/debug` hoặc port `8080`.
- `includeSubdomains=false` tránh vô tình mở toàn bộ `*.dev-api.learning.example`.
- Cấu hình này **không được** chép vào `src/main` hoặc production flavor.
- HTTP dev chỉ nên mang dữ liệu test, không có token thật, thông tin cá nhân, credential hay nội dung ghi chú thật; ưu tiên mạng test cô lập.
- `debug-overrides` thêm trust anchor cho **HTTPS**, không tự tạo hoặc bảo vệ kết nối HTTP. Hai cơ chế riêng biệt nằm cùng một XML.

### 8.2. Nếu không cần CA debug

Nếu chỉ kiểm tra server HTTP giả lập, bạn **có thể bỏ toàn bộ `debug-overrides`** khỏi cấu hình HTTP-debug và không cần `@raw/dev_root_ca`. Không nên giữ CA không cần thiết chỉ để XML “trông đầy đủ”.

### 8.3. Chặn fail-open khi URL dev được dùng nhầm trên release

Trong code khởi tạo networking, thực hiện kiểm tra scheme:

~~~kotlin
import okhttp3.HttpUrl.Companion.toHttpUrl

fun validateHttpsBaseUrl(baseUrl: String) {
    val url = baseUrl.toHttpUrl()
    require(url.isHttps) {
        "Ứng dụng phải dùng HTTPS cho API này"
    }
}
~~~

Gọi hàm trong **mọi variant dùng dữ liệu thật**, nhất là production và staging. Với debug-only HTTP server dành cho dữ liệu giả, tạo một nhánh cấu hình chuyên biệt có thể kiểm thử/loại khỏi release; **không đặt một Boolean global cho mọi request** kiểu `allowInsecureConnections=true`.

### 8.4. Emulator, địa chỉ host và localhost

Có thể bạn từng thấy:

~~~text
Android Emulator -> 10.0.2.2 -> dịch vụ trên máy host
Android emulator localhost -> 127.0.0.1 của chính emulator
Thiết bị thật -> không dùng 10.0.2.2 theo cách tương tự
~~~

Các địa chỉ có ý nghĩa khác nhau. Nếu dùng HTTP tới host computer qua `10.0.2.2`, bạn cần kiểm tra NSC cho **đúng host/address và API level** hoặc dùng một HTTPS development hostname đã định tuyến/được chứng nhận. **Không giả định** rule `<domain>localhost</domain>` sẽ áp dụng cho `10.0.2.2`.

Với dev HTTP trên emulator, có thể cân nhắc reverse proxy HTTPS có CA debug, hoặc local test server được điều khiển bởi test framework. Cách này gần với production hơn và tránh việc thay đổi network policy để giải quyết một vấn đề routing cục bộ.

## 9. Staging không phải mặc nhiên là Debug

Một nhóm có thể tạo hai loại build:

- **stagingDebug:** `android:debuggable=true`, dùng để debug API staging hoặc dev.
- **stagingRelease:** `android:debuggable=false`, ký/chạy giống release nhằm kiểm tra behaviour sát production.

Chữ **staging** nói về backend; chữ **Debug/Release** nói về build type và một số đặc tính ứng dụng. Chúng **không đồng nghĩa**.

### 9.1. Cấu hình khuyến nghị cho staging

**Phương án ưu tiên:** staging backend có certificate do CA mà Android system tin cậy cấp, hostname khớp `staging-api.learning.example`. Bản staging gọi **HTTPS** và dùng strict base config tương tự production. Khi đó bạn không cần bất cứ `debug-overrides` hoặc `cleartextTrafficPermitted=true` nào.

**Khi staging bắt buộc dùng private CA:**

- Với `stagingDebug`, có thể dùng `debug-overrides` và CA debug/staging đã phê duyệt.
- Với `stagingRelease` không debuggable, `debug-overrides` **không có hiệu lực**. Đừng cố bật `android:debuggable=true` chỉ để qua TLS.
- Nếu phải ship riêng bản staging không debuggable với private CA, đưa trust anchor vào **một domain-config đúng hostname**, chỉ trong source set của variant/flavor staging, và bảo đảm production artifact không có CA đó.

### 9.2. Mẫu domain-scoped private CA cho một variant staging nội bộ

Ví dụ resource dành **riêng** cho một variant staging đã xác định (không phải `src/main`):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="false">
        <domain includeSubdomains="false">staging-api.learning.example</domain>
        <trust-anchors>
            <certificates src="system" />
            <certificates src="@raw/staging_root_ca" />
        </trust-anchors>
    </domain-config>
</network-security-config>
~~~

Hàm ý quan trọng: `trust-anchors` của `domain-config` không tự động “cộng thêm” anchors của base; trong ví dụ có **cả system và staging root CA** để diễn tả chủ đích tin hai nguồn đối với domain staging. Nếu muốn chỉ tin private CA, có thể bỏ `system` **ở domain-config đó** theo hợp đồng an ninh.

Với Gradle variant `stagingRelease`, ví dụ đường dẫn tách biệt:

~~~text
app/src/stagingRelease/res/xml/network_security_config.xml
app/src/stagingRelease/res/raw/staging_root_ca.pem
~~~

Đường dẫn thực tế phụ thuộc các flavors/build types đã cấu hình. **Không tạo nó dưới `src/main`** và không copy vào `productionRelease`.

### 9.3. Matrix cấu hình đề xuất

| Variant | API URL | NSC cleartext | CA policy | Debuggable |
| --- | --- | --- | --- | --- |
| `developmentDebug` | `https://dev-api.learning.example/` | false toàn cục | system + debug CA (debug-only) | true |
| `developmentDebug` tạm HTTP | `http://dev-api.learning.example/` | true chỉ dev host | system, và debug CA nếu cần HTTPS khác | true |
| `stagingDebug` | `https://staging-api.learning.example/` | false | system + debug CA nếu cần | true |
| `stagingRelease` | `https://staging-api.learning.example/` | false | system; private CA theo domain nếu thực sự bắt buộc | false |
| `productionRelease` | `https://api.learning.example/` | **false** | **system**, không debug/staging CA | **false** |

Các tên variants trong bảng chỉ để minh họa **khi dự án có flavors development/staging/production**; nếu chỉ có `debug/release`, sử dụng thiết kế nguồn ở mục 6. Không nên copy cùng một cấu hình release vào mọi environment mà không xem endpoint và CA được dùng.

## 10. Retrofit/OkHttp: dùng HTTPS theo variant, giữ xác minh TLS mặc định

Network Security Configuration là lớp chính sách. **Client code vẫn phải gọi HTTPS và không vô tình vô hiệu hóa TLS**.

### 10.1. Một client Retrofit tối giản

~~~kotlin
import okhttp3.OkHttpClient
import okhttp3.HttpUrl.Companion.toHttpUrl
import retrofit2.Retrofit
import retrofit2.http.GET

data class LessonDto(
    val id: String,
    val title: String
)

interface LessonsApi {
    @GET("v1/lessons")
    suspend fun listLessons(): List<LessonDto>
}

fun makeLessonsApi(baseUrl: String): LessonsApi {
    val parsed = baseUrl.toHttpUrl()
    require(parsed.isHttps) {
        "Lessons API chỉ được phép gọi qua HTTPS"
    }

    val client = OkHttpClient.Builder()
        // Không tự thêm trust-all SSL socket factory,
        // hostnameVerifier luôn true hoặc proxy MITM không kiểm soát.
        // Với API có token, từ chối tự follow redirect cho đến
        // khi server/endpoint policy đã được kiểm tra.
        .followRedirects(false)
        .followSslRedirects(false)
        .build()

    return Retrofit.Builder()
        .baseUrl(parsed)
        .client(client)
        .build()
        .create(LessonsApi::class.java)
}
~~~

**Mảnh code trên minh họa cơ chế URL/TLS/redirect.** Muốn Retrofit deserialize JSON thành `LessonDto`, dự án cần thêm converter (Moshi/Gson/Kotlinx Serialization theo stack chọn) cùng dependency và factory tương ứng. Không coi snippet riêng lẻ là app build-ready có thể parse JSON ngay.

Có thể truyền `BuildConfig.API_BASE_URL` khi khởi tạo qua DI:

~~~kotlin
val lessonsApi: LessonsApi = makeLessonsApi(
    baseUrl = BuildConfig.API_BASE_URL
)
~~~

**Quan trọng:**

- `toHttpUrl()` chỉ parse URL, `isHttps` đảm bảo scheme ở bước khởi tạo.
- `OkHttpClient.Builder()` mặc định dùng cơ chế kiểm tra TLS/hostname của stack; không sửa `sslSocketFactory` hoặc `hostnameVerifier` nếu không có lý do an ninh được phê duyệt.
- `followRedirects(false)` ở ví dụ là **quyết định bảo thủ** cho API có token: response 3xx sẽ được xử lý theo contract thay vì tự follow sang host/scheme khác. Nó không bắt buộc cho mọi ứng dụng, nhưng kiểm tra HTTPS tại base URL **không đủ** nếu có redirect/dynamic URL.
- Nếu sản phẩm cần redirect, kiểm tra `Location` có HTTPS, hostname allowlist, không forward Authorization tới host không tin, rồi chỉ follow theo quy tắc đã định nghĩa.
- URL ví dụ không liên kết mạng được vì dùng domain tài liệu `.example`.

### 10.2. Khi development có HTTP đặc biệt

Không sửa production `makeLessonsApi` để bỏ `require(parsed.isHttps)` cho mọi variant. Một thiết kế rõ ràng là:

~~~kotlin
interface EnvironmentEndpoints {
    val apiBaseUrl: String
    val allowInsecureMockHttp: Boolean
}
~~~

Bản production cấp `allowInsecureMockHttp=false`, debug-only fake có thể cấp true **chỉ với host test được allowlist** và không mang token thật. Runtime policy của networking client **phải đồng bộ** với NSC. Nếu một trong hai lớp từ chối kết nối, request phải fail an toàn.

### 10.3. Worker, Room và API phải dùng chung policy

Dữ liệu được gửi bởi WorkManager **không trở nên an toàn chỉ vì UI đã qua test HTTPS**. Worker có thể được khởi chạy khi Activity không còn sống và lấy endpoint từ repository/DI. Bảo đảm:

- Worker dùng cùng HTTPS client/policy đã kiểm tra.
- Work input không chứa bearer token, mật khẩu hoặc payload nhạy cảm; tìm note pending trong Room khi chạy.
- Không log body ghi chú, header Authorization hoặc nội dung lỗi chứa token.
- Nếu TLS handshake thất bại, giữ `pendingSync=true` và phân loại lỗi phù hợp; không đánh dấu đã đồng bộ.
- Nếu hostname/certificate cấu hình sai, **retry vô hạn sẽ không tự sửa lỗi**; cần quan sát và sửa cấu hình server/ứng dụng.
- Khi account đổi, token phải được lấy từ session có quyền với đúng account; HTTPS không thay kiểm tra phân quyền.

### 10.4. Đừng chọn URL ở Composable

Không dùng:

~~~kotlin
// SAI: UI chọn endpoint và networking side effect
// trực tiếp trong lần recomposition.
@Composable
fun LessonScreen() {
    val url = if (BuildConfig.DEBUG) {
        "http://dev-api.learning.example/"
    } else {
        "https://api.learning.example/"
    }
    // Gọi trực tiếp URL trên trong thân Composable.
}
~~~

Composable có thể được recomposed nhiều lần; không phải nơi quản lý token/TLS client/scope backend. Đặt endpoint cấu hình tại app start/DI layer, gọi qua repository từ ViewModel. UI chỉ quan sát Flow/StateFlow.

## 11. Các cấu hình rất nguy hiểm: nhìn giống “sửa lỗi SSL” nhưng phá bảo vệ

### 11.1. TrustManager chấp nhận tất cả certificate

~~~kotlin
// CỐ TÌNH SAI VÀ NGUY HIỂM — không sử dụng ở bất kỳ build nào.
val unsafeTrustManager = object : javax.net.ssl.X509TrustManager {
    override fun getAcceptedIssuers():
        Array<java.security.cert.X509Certificate> = emptyArray()

    override fun checkClientTrusted(
        chain: Array<java.security.cert.X509Certificate>,
        authType: String
    ) {
        // Chấp nhận mọi client chain.
    }

    override fun checkServerTrusted(
        chain: Array<java.security.cert.X509Certificate>,
        authType: String
    ) {
        // Chấp nhận mọi server chain.
    }
}
~~~

Cách này có thể làm request “chạy” nhưng loại bỏ bảo vệ xác thực của TLS. Nó không phải giải pháp development an toàn, vì code debug có thể bị copy sang production hoặc một thư viện chung.

**Sửa đúng:** cấp certificate hợp lệ cho hostname, thêm đúng CA vào `debug-overrides` hoặc một domain-specific trust store có phạm vi phù hợp, rồi thử negative cases.

### 11.2. HostnameVerifier luôn trả true

~~~kotlin
// CỐ TÌNH SAI: không dùng.
val unsafeVerifier =
    javax.net.ssl.HostnameVerifier { _, _ -> true }
~~~

Một certificate dành cho `attacker.example` không được chấp nhận khi client yêu cầu `api.learning.example` chỉ vì certificate có chữ ký hợp lệ từ một CA được tin. Hostname verification là phần thiết yếu của xác thực máy chủ.

**Sửa đúng:** server certificate có Subject Alternative Name (SAN) đúng hostname; DNS và endpoint phải thống nhất. Không “lách” bằng verify-always-true.

### 11.3. Mở HTTP toàn ứng dụng chỉ để chạy một API debug

~~~xml
<!-- CỐ TÌNH SAI: không đưa vào main/release. -->
<network-security-config>
    <base-config cleartextTrafficPermitted="true" />
</network-security-config>
~~~

Mẫu này cho phép cleartext đến **mọi destination** theo các networking stacks tuân theo NSC. Nó có thể làm biến mất một thông báo lỗi nhưng mở rủi ro lộ token, nội dung bài và dữ liệu học viên.

**Sửa đúng:** ưu tiên HTTPS; nếu thật sự cần HTTP trong debug, dùng `domain-config` chỉ định hostname cụ thể ở `src/debug`, không mở base-wide.

### 11.4. Thêm `src="user"` vào release theo cảm tính

Cấu hình tin user CAs có thể cần trong deployment có MDM/corporate proxy được quản trị, nhưng **không phải** cách khắc phục TLS chung. Nó mở rộng tập CA có thể xác nhận server. Nên dùng domain-specific CA và policy được phê duyệt; không ship cấu hình rộng tới mọi người dùng chỉ để test proxy.

### 11.5. Trộn CA riêng và server certificate

Certificate server (leaf) khác CA root/intermediate. NSC `certificates src="@raw/..."` dùng như **nguồn trust anchors**; không đồng nghĩa cứ copy leaf bất kỳ là giải quyết được chain, hostname, rotation và expiry.

Một lỗi “trust anchor not found” có thể do thiếu CA tin, sai resource/variant hoặc server gửi chain sai. Lỗi “hostname mismatch” cần sửa SAN/URL, **không** được giải bằng cách thêm CA khác. Lỗi “expired/not yet valid” cần gia hạn chứng chỉ hoặc kiểm tra đồng hồ thiết bị, **không** vô hiệu hóa verify.

## 12. WebView, ảnh, redirect và thư viện bên thứ ba

### 12.1. Mixed content trong WebView

Nếu ứng dụng học tập hiển thị nội dung web qua WebView, bạn có thể có trang HTTPS nhưng ảnh/script/iframe HTTP. Không nên cho phép mixed content chỉ vì trang chính có ổ khóa.

~~~kotlin
import android.webkit.WebSettings
import android.webkit.WebView

fun configureLessonWebView(webView: WebView) {
    webView.settings.mixedContentMode =
        WebSettings.MIXED_CONTENT_NEVER_ALLOW

    // Nếu nội dung bài không cần JavaScript, tắt để giảm rủi ro.
    webView.settings.javaScriptEnabled = false
}
~~~

Đây chỉ là phần policy mixed content/JS, **không phải một cấu hình WebView an toàn đầy đủ**. App phải quản lý navigation, host allowlist, file access, JavaScript bridge, cookies và nội dung được render theo nhu cầu sản phẩm. API `mixedContentMode` có từ API 21; dự án hỗ trợ API cũ hơn cần điều kiện tương thích.

Nếu WebView tải `https://learning.example` nhưng bên trong một ảnh `http://cdn.learning.example`, lựa chọn an toàn là sửa nguồn ảnh thành HTTPS, không mở cleartext toàn app.

### 12.2. Ảnh từ Coil/Glide

Nhiều UI Compose tải ảnh bằng thư viện riêng và URL do server trả. Hãy bảo đảm URL ảnh avatar, banner, file đính kèm dùng **HTTPS** và không tự trust-all. Kiểm tra redirect 302 từ CDN tới HTTP; đừng chỉ xem Retrofit baseUrl.

### 12.3. Redirect và domain allowlist

Server có thể trả:

~~~text
GET https://api.learning.example/v1/lesson
302 Location: http://other.example/download
~~~

Nếu HTTP bị NSC chặn, request có thể lỗi — đó là **fail-closed** mong muốn. Nhưng ở debug, domain có exception hoặc client custom có thể xử lý khác. Với endpoint có Authorization:

- Không tự follow sang HTTP.
- Không gửi token tới host không được phép.
- Xác minh final URL/scheme/hostname khi xử lý redirect.
- Nếu cần tải file được ký qua CDN, chỉ cho phép HTTPS với host và thời hạn link được định nghĩa rõ.
- Không dựa vào redirect để “nâng cấp” HTTP ban đầu; request đầu qua HTTP có thể đã lộ thông tin.

### 12.4. SDK bên thứ ba hoặc kết nối native

NSC chỉ áp dụng với những networking stacks **tích hợp với chính sách Android**. Một SDK dùng TLS stack riêng, socket raw, NDK hoặc native library có thể có hành vi khác. Hãy:

1. Kiểm kê SDK tạo kết nối ra ngoài.
2. Xem tài liệu library về CA trust và TLS.
3. Kiểm thử thật cả bản debug và release với certificate hợp lệ/không hợp lệ.
4. Chặn những endpoint không đáp ứng chính sách từ architecture và CI.
5. Không thay `OkHttpClient` mặc định bằng thư viện tự trust-all rồi cho rằng NSC vẫn bảo vệ toàn bộ.

**Chính sách mặc định:** yêu cầu thư viện có xác thực TLS phù hợp với Android; ngoại lệ phải có giải thích về rủi ro và phạm vi, không phải giải pháp tạm không thời hạn.


## 13. Certificate pinning, CT và ECH: tính năng nâng cao không thay nền tảng HTTPS

### 13.1. Certificate pinning không phải bước mặc định bắt buộc

**Certificate pinning** giới hạn tập public keys/chains được tin ngay cả khi certificate có thể được CA thông thường xác nhận. Nó có thể giảm rủi ro từ một số CA bị lạm dụng, nhưng cũng tạo **rủi ro gián đoạn dịch vụ** khi certificate/key đổi, backup pin sai hoặc ứng dụng cũ chưa cập nhật.

Một thiết kế pinning đúng cần:

- Pin theo **Subject Public Key Info (SPKI)** phù hợp (Android NSC dùng SHA-256 SPKI digest), không tự lấy hash của raw certificate DER và nghĩ hai giá trị giống nhau.
- **Backup pins** đại diện cho khoá dự phòng chưa được dùng, với quy trình rotation được kiểm thử.
- Chính sách update app khi key quay vòng hoặc certificate được phát lại.
- Theo dõi hết hạn pinning và sự khác biệt giữa các API/clients.
- Xác định rõ có cần pinning không; nhiều ứng dụng nên dựa vào TLS với CA trust mặc định và server certificate management tốt.

Một dạng XML **minh hoạ cấu trúc, không build được vì chưa có digest thật**:

~~~xml
<domain-config cleartextTrafficPermitted="false">
    <domain>api.learning.example</domain>
    <pin-set expiration="2030-12-31">
        <pin digest="SHA-256">BASE64_SHA256_SPKI_PRIMARY</pin>
        <pin digest="SHA-256">BASE64_SHA256_SPKI_BACKUP</pin>
    </pin-set>
</domain-config>
~~~

**Không chép hai giá trị placeholder vào production**; pinning không được yêu cầu trong ví dụ NSC cơ bản ở mục 5. Nếu pinning hết hạn theo cấu hình, chính sách pinning có thể ngừng áp dụng, không có nghĩa TLS/CA kiểm tra bị tắt. Tài liệu Android cũng có lưu ý về tương tác `debug-overrides` và `overridePins` — test debug qua CA nội bộ **không chứng minh pinning của release**.

### 13.2. Certificate Transparency không giống certificate pinning

**Certificate Transparency (CT)** giúp phát hiện certificate được cấp mà không có log minh bạch theo chính sách. Theo tài liệu Android:

- **Android 16 (API 36):** hỗ trợ CT, mặc định không bắt buộc; có thể bật theo cấu hình.
- **Android 17 (API 37):** CT được bật theo mặc định theo điều kiện nền tảng.
- Với **custom trust anchors**, một số trường hợp CT không được áp dụng; đừng giả định private CA luôn có thể đi qua CT như CA public.

NSC có thể chứa `<certificateTransparency>` trên các phiên bản hỗ trợ, nhưng **không cần bật/tắt tùy tiện** trong bài thực hành HTTPS cơ bản. Trước khi dùng, kiểm tra phiên bản Android, backend certificate chain và chính sách hiện hành.

### 13.3. Encrypted Client Hello chỉ có khi cả platform và library hỗ trợ

**Encrypted Client Hello (ECH)** hỗ trợ bảo mật một phần metadata TLS handshake, nhất là hostname trong SNI. Theo tài liệu Android hiện hành, Android 17 (API 37) có hỗ trợ ECH; networking library phải tương thích thì tính năng mới được dùng, và chế độ yêu cầu ECH có thể làm kết nối thất bại nếu server/DNS/library chưa đáp ứng.

Bài học này **không yêu cầu bạn thêm `<domainEncryption>` vào NSC** chỉ để “đạt chuẩn bảo mật”. Kết nối HTTPS đáng tin trước hết cần URL HTTPS, trust anchors và hostname validation đúng. CT/ECH có version support matrix riêng; phải test từng library và API level.

### 13.4. Không “chồng” nhiều cơ chế khi chưa hiểu tương tác

| Cơ chế | Bảo vệ chính | Vẫn cần điều gì? |
| --- | --- | --- |
| HTTPS/TLS | Nội dung, toàn vẹn và xác thực endpoint | Hostname và CA validation, server cert hợp lệ |
| NSC cleartext policy | Chặn accidental HTTP ở các stack hỗ trợ | App code thực sự dùng HTTPS |
| Trust anchors | Quy định CAs được tin | Không trust-all, không chấp nhận sai SAN |
| Pinning | Thu hẹp khoá/cert chain được chấp nhận | Rotation, backup pins, release testing |
| Certificate Transparency | Chính sách minh bạch việc cấp certificate | API support, public CA và certificate hợp lệ |
| ECH | Giảm lộ hostname SNI | Library + DNS + server hỗ trợ |
| Server authorization | Đúng người được đọc/ghi dữ liệu | Xác thực token, kiểm soát quyền |
| Room security | Bảo vệ dữ liệu đã lưu local | Chính sách lưu trữ/backup/thiết bị |

## 14. Mô hình môi trường đầy đủ cho Android học tập

Giả sử ứng dụng có ba luồng:

1. **Đăng nhập:** token chỉ được gửi tới API của account/session tương ứng.
2. **Tải bài học:** Repository gọi HTTPS; Room cache dữ liệu; Compose đọc Flow.
3. **Đồng bộ offline:** WorkManager gửi ghi chú pending tới API, xác minh ACK và update Room có điều kiện.

### 14.1. Data flow an toàn

~~~mermaid
sequenceDiagram
    actor Student as Người học
    participant UI as Compose
    participant VM as ViewModel
    participant DB as Room
    participant W as WorkManager
    participant HTTP as Retrofit/OkHttp TLS
    participant API as Server

    Student->>UI: Lưu ghi chú B
    UI->>VM: onSave(B)
    VM->>DB: Commit B, pending=true, rev8
    DB-->>UI: Flow: đã lưu trên thiết bị
    W->>DB: Đọc snapshot pending rev8
    W->>HTTP: uploadNote(rev8)
    HTTP->>API: HTTPS với cert và hostname valid
    API-->>HTTP: ACK rev8
    HTTP-->>W: TLS validated response
    W->>DB: ACK CAS WHERE rev8/op8
    DB-->>UI: Flow: pending=false nếu CAS 1 hàng
~~~

**Điều quan trọng:** HTTPS đảm bảo tính bảo vệ của **đường truyền**, còn SQL conditional ACK đảm bảo **phiên bản dữ liệu** không bị đánh dấu sai. Một app cần cả hai, nhưng chúng giải quyết hai loại nguy cơ khác nhau.

### 14.2. Khi TLS lỗi trong lúc đồng bộ

~~~text
User lưu ghi chú offline
   -> Room pending=true
   -> WorkManager chạy khi có mạng
   -> HTTPS handshake thất bại
   -> không có ACK hợp lệ
   -> Room pending vẫn true
   -> Worker phân loại lỗi và retry hoặc báo cần cấu hình
~~~

**Không được** coi lỗi chứng chỉ là lý do xóa pending. Cũng không nên để Worker retry cực nhanh vô hạn; đây thường là **lỗi cấu hình khó tự hồi phục**, cần ghi nhận bằng telemetry và sửa certificate/CA/hostname ở server hoặc bản phát hành tiếp theo.

### 14.3. Vì sao Room cache không cần cho phép HTTP?

Room lưu dữ liệu **đã tải/đã sửa** trên thiết bị; việc app có khả năng dùng offline không liên quan tới việc cho phép HTTP không mã hoá. Khi mạng trở lại, WorkManager vẫn dùng HTTPS để đồng bộ. **Offline-first không đồng nghĩa “insecure networking fallback”**.

Nếu API không có TLS và WorkManager thất bại, giữ pending và sửa backend/network configuration. Đừng chuyển tự động sang HTTP để “đồng bộ cho xong”.

### 14.4. Bảo vệ khác khi phát hành lên Google Play

Trước release:

- Không có domain HTTP ngoại lệ cho user data.
- Không có certificate CA debug trong production artifact.
- Không có trust-all hoặc verifier-true code path.
- Không log token, mật khẩu hoặc nội dung ghi chú (kể cả trong body logging interceptor).
- Login, lesson API, ảnh, file, WebView và Worker đều dùng HTTPS phù hợp.
- Backup/logging/Room data được đánh giá riêng; HTTPS chỉ bảo vệ khi dữ liệu đang truyền.
- Đã test trường hợp server certificate hết hạn/sai hostname khiến request **bị từ chối**, thay vì lặng lẽ chấp nhận.

## 15. Troubleshooting: phân biệt lỗi DNS, TLS, HTTP và backend

Khi request HTTPS thất bại, đừng dùng một giải pháp chung “bật allow cleartext” hoặc “trust all”. Hãy xác định **lớp xảy ra lỗi**.

| Triệu chứng | Lớp có thể lỗi | Hướng khắc phục |
| --- | --- | --- |
| `CLEARTEXT communication to ... not permitted` | NSC/HTTP scheme | Dùng HTTPS; debug HTTP chỉ theo domain cụ thể |
| `SSLHandshakeException: Trust anchor for certification path not found` | CA trust/chain | Kiểm tra chain, CA system/debug resource, variant |
| `SSLPeerUnverifiedException: Hostname ... not verified` | SAN/hostname | Cấp đúng cert cho host hoặc sửa URL; không dùng HostnameVerifier=true |
| `CertificateExpiredException` | Cert hết hạn | Gia hạn/rotate đúng, test chain mới |
| `CertificateNotYetValidException` | Cert chưa hợp lệ hoặc đồng hồ sai | Kiểm tra validity và thời gian thiết bị |
| `UnknownHostException` | DNS/hostname | Kiểm tra DNS, VPN, tên host; không phải lỗi certificate |
| `ConnectException: connection refused` | Server/port/firewall | Khởi động server, kiểm tra địa chỉ/port |
| `SocketTimeoutException` | Network latency/server response | Chính sách timeout/retry, telemetry |
| HTTP 401 | Token/session | Làm mới phiên hợp lệ; không liên quan trust-all |
| HTTP 403 | Phân quyền | Xử lý permission/account, không sửa TLS |
| HTTP 404 | Route sai | Kiểm tra base URL/path, không đổi NSC |
| HTTP 409 | Conflict dữ liệu | Giải quyết revision/merge trong sync queue |
| HTTP 429 | Rate limit | Backoff/Retry-After, không retry nóng |
| HTTP 500/503 | Backend | Báo lỗi/temporary retry, giữ pending |
| HTTPS API OK nhưng ảnh không hiện | CDN URLs/mixed content | Kiểm tra URL ảnh, WebView, redirects |
| API debug lỗi trên emulator, host browser OK | DNS/emulator routing/CA | Kiểm tra `10.0.2.2`, hostname, cert SAN và CA |
| HTTPS chạy debug, release không chạy | Debug CA chỉ hoạt động khi debuggable, đúng chủ đích | Dùng CA hợp lệ cho release, không bật debug |
| Release kết nối được một HTTP server | NSC override/libraries/local rules | Kiểm tra merged manifest, packaged XML, API level, stack |
| Proxy không đọc được HTTPS debug | Android không tin user CA, pinning hoặc proxy chưa đúng | Debug CA có phạm vi, không sửa release |

### 15.1. “Trust anchor not found” không nhất thiết do thiếu debug CA

Một số nguyên nhân có thể dẫn tới lỗi trust:

1. Server gửi chuỗi chứng chỉ thiếu intermediate.
2. Root CA không thuộc system store và chưa được app tin theo policy.
3. App đang chạy **stagingRelease** nên `debug-overrides` không có hiệu lực.
4. Bạn đặt CA trong `src/debug` nhưng thực tế đang cài một variant khác.
5. Resource `@raw/dev_root_ca` không được merge đúng.
6. File CA không đúng PEM/DER hoặc chứa nội dung dư.
7. Hệ điều hành và thư viện có khác biệt về thuật toán/certificate policy.

Đừng chẩn đoán chỉ từ thông báo ngoại lệ đầu tiên. Kiểm tra chain server và variant đã cài, **không** dùng trust-all làm bước tiếp theo.

### 15.2. Hostname mismatch là lỗi độc lập

Ví dụ bạn gọi:

~~~text
https://10.0.2.2:8443/v1/lessons
~~~

nhưng certificate được cấp cho:

~~~text
dev-api.learning.example
~~~

Nếu certificate không chứa IP `10.0.2.2` trong SAN phù hợp, hostname verification có thể thất bại dù chain do CA debug ký. **Thêm CA không sửa hostname mismatch.** Nên dùng hostname tương ứng với SAN và cấu hình routing/DNS phù hợp, hoặc cấp certificate có SAN hợp lệ cho địa chỉ test.

### 15.3. Bản build sai nguồn XML

Khi app chạy được ở debug nhưng release thất bại:

1. Xác nhận variant đang được cài/được test.
2. Xem `android:debuggable` ở final manifest.
3. Xem `android:networkSecurityConfig` trỏ resource nào.
4. Xem **nội dung resource XML được merge vào APK**, không chỉ file nguồn.
5. Xem CA raw resources có/không trong artifact.
6. Xem base URL và redirect cuối.
7. Chạy TLS negative tests với chính artifact release-like.

Đôi khi release thất bại **là hành vi bảo vệ đúng**, vì debug CA không được ship. Khi đó sửa staging/server CA, không nới chính sách production.

## 16. Kiểm thử NSC ở cấp nền tảng: kiểm tra host cụ thể

Android có `android.security.NetworkSecurityPolicy` để hỏi liệu cleartext có được phép tới một hostname hay không. Đây là cách kiểm tra **policy được áp dụng** nhanh hơn chỉ đọc một XML trong source tree.

### 16.1. Kiểm tra mọi variant không cho HTTP tới production

Một instrumentation test AndroidX Test với ứng dụng đã cấu hình NSC:

~~~kotlin
import android.security.NetworkSecurityPolicy
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ProductionCleartextPolicyTest {

    @Test
    fun productionAndStagingApiDisallowHttp() {
        val policy = NetworkSecurityPolicy.getInstance()

        assertFalse(
            policy.isCleartextTrafficPermitted(
                "api.learning.example"
            )
        )
        assertFalse(
            policy.isCleartextTrafficPermitted(
                "staging-api.learning.example"
            )
        )
    }
}
~~~

**Kỳ vọng:** chạy test với artifact/variant phù hợp, theo API level hỗ trợ overload `isCleartextTrafficPermitted(hostname)` (Android 7.0/API 24 trở lên). Nếu minSdk thấp hơn, có thể chỉ dùng API này khi thiết bị đang chạy API ≥24; trên API cũ, cần bài test integration network và manifest flag tương ứng.

### 16.2. Test dành riêng cho biến thể Debug HTTP

**Chỉ chạy** đoạn sau với variant debug mà bạn đã **cố tình** tạo exception cho `dev-api.learning.example` ở mục 8. Không chạy với debug-HTTPS strict hoặc release:

~~~kotlin
import android.security.NetworkSecurityPolicy
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class DevelopmentHttpExceptionTest {

    @Test
    fun onlyTheNamedDevHostAllowsCleartext() {
        val policy = NetworkSecurityPolicy.getInstance()

        assertTrue(
            policy.isCleartextTrafficPermitted(
                "dev-api.learning.example"
            )
        )
        assertFalse(
            policy.isCleartextTrafficPermitted(
                "api.learning.example"
            )
        )
        assertFalse(
            policy.isCleartextTrafficPermitted(
                "other.learning.example"
            )
        )
    }
}
~~~

Phép test này cho thấy **domain scope** của ngoại lệ, **không chứng minh** TLS hoạt động. Nó cũng không kiểm tra HTTP tới một domain do thư viện socket tự viết kết nối bất chấp policy. Cần kiểm thử network client cụ thể và một release artifact độc lập.

### 16.3. Test release kiểm tra không debuggable

~~~kotlin
import android.content.Context
import android.content.pm.ApplicationInfo
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertFalse

fun assertApplicationIsNotDebuggable() {
    val context =
        ApplicationProvider.getApplicationContext<Context>()
    val debuggable =
        (context.applicationInfo.flags and
            ApplicationInfo.FLAG_DEBUGGABLE) != 0

    assertFalse("Artifact này phải là release-like", debuggable)
}
~~~

Đây là helper minh hoạ cho **test chạy trên release-like application**, không phải assertion phù hợp cho mọi `androidTest` ở debug. Chạy đúng biến thể/bản cài, kiểm tra cả merged manifest và artifact bằng công cụ build.

### 16.4. Không assert localhost chung trên mọi API

Vì Android 17 có localhost configuration ngầm nếu không khai báo khác, đoạn:

~~~kotlin
// SAI như một quy tắc universal cho mọi Android version:
assertFalse(
    NetworkSecurityPolicy.getInstance()
        .isCleartextTrafficPermitted("localhost")
)
~~~

có thể thất bại dù production NSC base nghiêm ngặt. Nếu sản phẩm thực sự cần chính sách localhost, viết domain rule/test riêng phù hợp API; **không** dùng test localhost để kết luận tất cả Internet hosts đều bị chặn hay được phép.

### 16.5. Kiểm thử “policy cho phép” khác “connect thực sự thành công”

`NetworkSecurityPolicy.isCleartextTrafficPermitted(host)` chỉ trả về **quy tắc**. Khi cấu hình CA/TLS:

- Kết nối HTTPS với CA + SAN hợp lệ phải **thành công** nếu server và mạng hoạt động.
- Certificate tự ký **không được tin** ở production phải **thất bại**.
- Certificate đúng CA nhưng **sai hostname/SAN** phải **thất bại**.
- Certificate hết hạn hoặc chưa đến ngày hiệu lực phải **thất bại**.
- HTTP tới production API phải **thất bại** ở client chịu NSC.
- Debug HTTP exception chỉ cho host được allowlist; host khác bị chặn.
- Debug CA chỉ có hiệu lực trong package debuggable, không tồn tại hay không được áp dụng trong production.

Không viết test “nếu HTTPS lỗi thì tự fallback HTTP” — fallback đó đánh mất mục tiêu bảo vệ dữ liệu.

## 17. Integration test: server giả lập điều khiển được certificate và phản hồi

NSC XML chỉ là một phần. Với `MockWebServer` hoặc test HTTP server được thiết lập đúng TLS, bạn có thể kiểm thử client và phản hồi HTTP.

### 17.1. Test matrix không cần dựa vào Internet công cộng

| Test | Server/trình huống | Client được kiểm thử | Mong đợi |
| --- | --- | --- | --- |
| T1 | HTTPS với public CA và SAN hợp lệ | production-like | Kết nối thành công |
| T2 | HTTPS với CA debug được tin và SAN hợp lệ | debug | Kết nối thành công |
| T3 | Chính HTTPS CA debug đó | release | Từ chối nếu CA không thuộc trust policy release |
| T4 | HTTPS certificate có CA tin nhưng SAN sai | debug/release | Từ chối |
| T5 | HTTPS certificate hết hạn | debug/release | Từ chối |
| T6 | HTTP tới `api.learning.example` | release | Bị chặn |
| T7 | HTTP tới dev host có debug exception | debug HTTP variant | Có thể kết nối dữ liệu test |
| T8 | HTTP tới host khác | cùng debug HTTP variant | Bị chặn |
| T9 | Redirect HTTPS → HTTP | release | Không tự follow đến endpoint không an toàn |
| T10 | Server trả 401 | debug/release | Xử lý auth, không thay CA |
| T11 | Server trả 409 cho WorkManager sync | debug/release | Giữ pending, conflict policy |
| T12 | TLS lỗi trong lúc sync | worker | Không có ACK; Room giữ pending |
| T13 | Test cùng hostname nhưng library khác | OkHttp và WebView/media client | Hành vi tuân security policy đúng stack |
| T14 | Certificate rotation hợp lệ | production-like | Không lỗi nếu trust policy đúng |
| T15 | Certificate đã bị thu hồi/invalid theo chính sách | production-like | Xử lý theo capability và contract test |

### 17.2. Thận trọng khi dựng test server HTTPS

Để test TLS:

- Đặt **host/certificate SAN khớp** với tên mà client truy cập; nếu test server thực chạy ở loopback, thiết kế routing/certificate phù hợp hoặc dùng custom trust **chỉ trong test**.
- Không viết một `TrustManager` toàn chấp nhận rồi tuyên bố vừa kiểm thử CA trust.
- Không giữ debug private CA keys trong app/repository công khai.
- Cố ý kiểm thử **negative cases** để chứng minh certificate sai thực sự bị từ chối.
- Nếu dùng `MockWebServer`, có thể dùng các tiện ích TLS test để tạo certificate và CA test; nhưng test phải giữ được **khả năng fail đúng**.
- Cấu hình test HTTP client và server minh hoạ nên có setup/teardown rõ, không để một proxy/CA của test trước ảnh hưởng ca sau.

### 17.3. Test WorkManager khi certificate dev hết hạn

Một ca offline-sync có thể dựng:

~~~text
Seed Room:
  noteId=N-42, localRevision=8, pendingSync=true

Run Worker against fake HTTPS API with invalid certificate:
  client refuses connection
  no valid server ACK
  Room remains revision=8, pendingSync=true

Fix server/test CA and retry under the allowed policy:
  server accepts exact revision 8
  Room conditional ACK updates 1 row
  pendingSync becomes false
~~~

Điều cần kiểm tra là **tính đúng dữ liệu** (note không bị đánh dấu đã sync khi TLS fail) và **chính sách mạng** (client không bypass validation). Không cần ép Worker chạy ở một giây cố định; dùng WorkManager test tools/fake server rồi đợi trạng thái cuối hợp lệ.


## 18. Kiểm tra bản build được phát hành, không chỉ kiểm tra source XML

Một thay đổi trong `src/debug` có thể không ảnh hưởng release, nhưng một thay đổi vô tình ở `src/main` hoặc flavor source set **có thể** ảnh hưởng nhiều biến thể. Nghiệm thu bảo mật phải nhìn vào **merged manifest và resource của artifact cuối**.

### 18.1. Quy trình review theo variant

~~~mermaid
flowchart TD
    A["Chọn variant cần phân phối"] --> B["Kiểm tra BuildConfig API_BASE_URL"]
    B --> C["Xem merged manifest và networkSecurityConfig"]
    C --> D["Xem XML resource merged/packaged"]
    D --> E["Kiểm tra debug CA và cleartext exceptions"]
    E --> F["Build APK/AAB release-like"]
    F --> G["Runtime NSC policy test"]
    G --> H["Positive/negative TLS tests"]
    H --> I["Kiểm tra login, lessons, Room sync Worker"]
    I --> J{"Tất cả PASS?"}
    J -->|"Có"| K["Cho phép đưa lên kênh phát hành"]
    J -->|"Không"| L["Chặn phát hành, sửa policy/cert/URL"]
~~~

**Bước 1 — Chọn đúng variant:** ví dụ `productionRelease`, không lấy kết quả `developmentDebug` làm bằng chứng production an toàn.

**Bước 2 — Kiểm tra endpoint:** nhìn `BuildConfig.API_BASE_URL` của artifact. Nó phải là `https://api.learning.example/` (thay bằng hostname production thực), không phải URL debug hoặc HTTP.

**Bước 3 — Kiểm tra Manifest Merger:** trong Android Studio, chọn variant và mở **Merged Manifest**. Xác minh `android:networkSecurityConfig` trỏ resource dự kiến và release không debuggable.

**Bước 4 — Kiểm tra XML cuối cùng:** dùng APK Analyzer hoặc một phương pháp inspect packaged resources phù hợp để xác minh release `base-config=false`, không có `domain-config cleartextTrafficPermitted=true` không được phê duyệt.

**Bước 5 — Kiểm tra trust anchors:** không có `@raw/dev_root_ca`, `@raw/staging_root_ca` hoặc `src="user"` bất ngờ trong production policy. Nếu có pinning, phải kiểm tra cả pins đúng/backup/rotation.

**Bước 6 — Chạy TLS tests:** HTTPS hợp lệ chạy được; certificate không tin, sai hostname, hết hạn phải thất bại.

**Bước 7 — Kiểm tra nhiều networking paths:** Retrofit API, tải ảnh, WebView/mixed content, redirect, Worker đồng bộ, WebSocket nếu có.

**Bước 8 — Kiểm tra hậu quả lỗi:** khi handshake lỗi, app vẫn giữ dữ liệu Room pending, không gửi HTTP fallback và không báo “đã đồng bộ”.

**Bước 9 — Thử với Android/API level trong support matrix:** ít nhất những API ảnh hưởng NSC, WebView, user CA, localhost và TLS library nếu app còn hỗ trợ.

### 18.2. Ví dụ lệnh build minh hoạ, không chạy trong bước tạo nội dung

Trên Windows PowerShell, dự án Gradle thường có thể dùng:

~~~powershell
# Nếu chỉ có hai build types debug/release:
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:assembleRelease

# Nếu có product flavor production và build type release:
.\gradlew.bat :app:assembleProductionRelease
~~~

**Đây là lệnh ví dụ**, không được thực thi trong bước tạo bài STEP 4. Tên task thực tế phụ thuộc cấu hình AGP/flavors. Sau khi build, phải xem **artifact** chứ không suy từ tên task rằng manifest/NSC đã an toàn.

Với AAB, hãy dùng công cụ phân tích bundle/APK đã được bộ pipeline dự án xác nhận. “Build thành công” chỉ chứng minh toolchain tạo artifact, không chứng minh TLS/CA/cleartext policy hợp lệ.

### 18.3. Một release gate tự động cần kiểm tra gì?

| Gate | Điều kiện pass |
| --- | --- |
| **G1 — URL** | Tất cả endpoint nhạy cảm production dùng HTTPS |
| **G2 — Merged manifest** | `networkSecurityConfig` đúng, `debuggable=false` |
| **G3 — NSC** | Không có cleartext allowlist trái chính sách trong release |
| **G4 — CA** | Không đưa CA debug/staging không được phê duyệt vào release |
| **G5 — Dangerous code** | Không có TrustManager trust-all, HostnameVerifier accept-all |
| **G6 — TLS positive** | Certificate hợp lệ + SAN đúng được chấp nhận |
| **G7 — TLS negative** | CA không tin, SAN sai, expired bị từ chối |
| **G8 — Redirect** | Không tự downgrade sang HTTP khi có credentials |
| **G9 — WebView/media/SDK** | Không có kết nối nhạy cảm dạng HTTP hoặc bypass TLS |
| **G10 — Offline sync** | TLS error giữ Room pending; ACK hợp lệ mới clear |
| **G11 — Variant isolation** | debug-only exceptions không được merge vào production |
| **G12 — Release QA** | Kết quả ghi rõ variant, API level, test host và source of truth |

Một kiểm tra XML tĩnh chỉ là **một phần** của gate. Một thư viện socket custom hoặc API URL tự tạo vẫn cần test hành vi. Ngược lại, một test TLS pass trên máy debug không chứng minh release cũng có trust anchors giống nó.

### 18.4. Chính sách ngoại lệ cần có hạn

Khi nhóm buộc phải mở HTTP trong development, nên ghi nhận:

- Domain được phép và chủ sở hữu.
- Lý do chưa có HTTPS.
- Loại dữ liệu test; xác nhận không có thông tin cá nhân hoặc token thật.
- Variant nào chứa ngoại lệ.
- Điều kiện đóng ngoại lệ (ví dụ khi dev backend cấp TLS cert).
- Test tự động để production không cho phép HTTP host đó.
- Người phê duyệt và đợt review tiếp theo.

Không để “ngoại lệ tạm” trở thành hành vi mặc định trong source set main.

## 19. Bài thực hành tổng hợp: chọn cấu hình an toàn đúng môi trường

### Dữ kiện chung

Một ứng dụng Android học tập có các endpoints:

| Endpoint | Scheme | Certificate | Mục đích |
| --- | --- | --- | --- |
| `api.learning.example` | HTTPS | CA công khai được Android tin, SAN đúng | Production API |
| `staging-api.learning.example` | HTTPS | CA công khai được Android tin, SAN đúng | Staging API |
| `dev-api.learning.example` | HTTPS | CA nội bộ `DevRootCA`, SAN đúng host | Development API |
| `legacy-dev.learning.example` | HTTP | Không có TLS | Server test cũ, dữ liệu giả |
| `cdn.learning.example` | HTTPS | CA công khai, SAN đúng | Ảnh và file |
| `bad-cert.learning.example` | HTTPS | Certificate không được trust | Negative TLS test |

Các hostname trên là ví dụ phi thực, không dùng để kết nối thực tế. App dùng Room để giữ các ghi chú và WorkManager để upload note pending qua API đã chọn.

Build variants trong bài thực hành:

~~~text
developmentDebug  : debuggable=true, chỉ dành nội bộ
stagingRelease    : debuggable=false, test gần release
productionRelease : debuggable=false, phát hành cho người học
~~~

Mục tiêu chung: không gửi **token thật, ghi chú thật hoặc thông tin cá nhân** qua HTTP; release không tin CA debug.

### Phần A — productionRelease (ca độc lập)

Dự án có manifest trỏ tới `@xml/network_security_config` và URL `https://api.learning.example/`.

**Câu hỏi:**

1. Viết NSC ngắn nhất có `base-config cleartextTrafficPermitted=false` và `trust-anchors system`.
2. `productionRelease` có nên thêm `@raw/dev_root_ca` hoặc `src="user"` không? Giải thích.
3. Một request `http://api.learning.example/v1/notes` từ client tuân NSC phải được cho phép hay từ chối?
4. Nếu backend trả `302 Location: http://cdn.learning.example/file`, cần xử lý thế nào?
5. Nếu một request HTTPS tới `bad-cert.learning.example` bị từ chối, đó có thể là test pass hay không?
6. Những gì phải kiểm tra **trên artifact**, không chỉ trong source XML?

### Phần B — developmentDebug có HTTPS nội bộ (ca độc lập)

Backend `dev-api.learning.example` có certificate do **DevRootCA** ký, SAN đúng host. Debug build cần gọi HTTPS.

**Câu hỏi:**

1. Đặt CA certificate ở source set nào? Có cần private key trong app không?
2. Viết `debug-overrides` dùng `@raw/dev_root_ca`.
3. Nếu certificate đúng CA nhưng bạn gọi `https://10.0.2.2:8443/`, có mặc định chạy không?
4. Khi chuyển từ developmentDebug sang productionRelease, debug CA có tiếp tục được tin không?
5. `debug-overrides` có tự cho phép HTTP hay không?
6. Nếu dev app có certificate pinning, tại sao test debug với CA nội bộ không chứng minh release pinning sẽ hoạt động?

### Phần C — HTTP legacy chỉ trong debug (ca độc lập)

Một máy test cũ ở `legacy-dev.learning.example` chỉ hỗ trợ HTTP. Dữ liệu **chỉ là mẫu**, không chứa token thật.

**Câu hỏi:**

1. Viết XML debug cho phép cleartext **chỉ** tới `legacy-dev.learning.example`; các host khác false.
2. Có cần `includeSubdomains=true` cho tất cả host con của `legacy-dev.learning.example` không?
3. Ứng dụng có được phép đổi cả `base-config` thành true cho nhanh không?
4. Khi tạo productionRelease, `isCleartextTrafficPermitted("legacy-dev.learning.example")` nên là gì?
5. Nếu cần tiếp tục dùng endpoint `legacy-dev.learning.example` ở stagingRelease, nên làm gì thay vì copy exception HTTP?

### Phần D — phân biệt lỗi network (ca độc lập)

Một tester gặp các lỗi sau; hãy xác định lớp nguyên nhân và cách xử lý **không bỏ TLS validation**:

- **D1:** `CLEARTEXT communication ... not permitted`
- **D2:** `Trust anchor for certification path not found`
- **D3:** `Hostname ... not verified`
- **D4:** `UnknownHostException`
- **D5:** HTTP 401 sau khi handshake TLS thành công
- **D6:** WebView mở trang HTTPS nhưng script từ HTTP không chạy

### Phần E — WorkManager và kết quả nghiệp vụ (ca độc lập)

Room đã commit:

~~~text
accountId         = account-A
noteId            = N-42
body              = Bản B
localRevision     = 8
pendingSync       = true
pendingMutationId = op-8-def
~~~

**Kịch bản E1:** Worker gọi HTTPS nhưng certificate server hết hạn, handshake thất bại.

**Kịch bản E2:** Server đã sửa certificate hợp lệ; Worker gửi payload revision 8 và nhận ACK đúng rev8/op8; trong thời gian đó người học **không sửa thêm**.

**Kịch bản E3:** Bắt đầu lại từ dữ liệu ban đầu. Worker gửi rev8; người học sửa tiếp thành **Bản C/rev9/op9** trước khi ACK rev8 về.

Câu hỏi:

1. Trong E1 có được set `pendingSync=false` không? Có nên fallback HTTP không?
2. Trong E2, khi ACK đúng rev8/op8 và Room vẫn rev8, điều kiện CAS có thể cập nhật mấy hàng?
3. Trong E3, ACK rev8 đến sau khi Room đã rev9 thì cập nhật mấy hàng?
4. Muốn chứng minh E3 cuối cùng an toàn, test phải xác minh những gì ở Room và server?

**Không cộng trạng thái giữa E1, E2, E3.** Mỗi kịch bản bắt đầu từ cùng fixture nêu trên, trừ khi đề bài ghi rõ.

### Phần F — test plan

Lập ít nhất **tám test cases** cho ba variants; phải bao gồm:

- Production HTTP bị chặn.
- Production HTTPS certificate hợp lệ thành công.
- Production cert không tin bị từ chối.
- Debug CA nội bộ đúng hostname thành công.
- Certificate đúng CA nhưng hostname không khớp bị từ chối.
- Debug HTTP exception có phạm vi đúng một host.
- Release không mang debug CA.
- WorkManager TLS thất bại vẫn giữ Room pending.

Mỗi test cần **variant, đầu vào, hành động và điều kiện nghiệm thu**.

## 20. Tự đối chiếu bài thực hành

### Đáp án A — production

**A1.** NSC mặc định:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

**A2.** Không thêm `@raw/dev_root_ca` và không tin `src=user` đại trà. Cấu hình release chỉ tin những CAs phù hợp theo chính sách sản phẩm; ví dụ này tin system CAs.

**A3.** **Từ chối** HTTP tới `api.learning.example` với client tuân NSC.

**A4.** Không tự theo redirect làm lộ dữ liệu/credentials sang HTTP. Cần backend trả link HTTPS hoặc chặn redirect theo policy.

**A5.** **Có**; nếu test xác minh một certificate không tin phải bị từ chối và app từ chối đúng, đó là hành vi an toàn.

**A6.** Kiểm tra merged manifest, debuggable flag, packaged NSC, trust anchors, URL cuối, redirect và TLS negative cases, bao gồm WorkManager network path.

### Đáp án B — debug HTTPS

**B1.** CA certificate công khai đặt ở `src/debug/res/raw/dev_root_ca.pem`, **không bao giờ đưa private key** vào app.

**B2.**

~~~xml
<debug-overrides>
    <trust-anchors>
        <certificates src="@raw/dev_root_ca" />
    </trust-anchors>
</debug-overrides>
~~~

Đặt trong `<network-security-config>` của debug resource overlay; vẫn giữ `base-config cleartextTrafficPermitted=false`.

**B3.** **Không mặc định.** Cert SAN cho `dev-api.learning.example` không xác thực IP `10.0.2.2` nếu SAN không chứa IP đó theo quy tắc TLS. Cần dùng hostname phù hợp và routing đúng hoặc cấp cert phù hợp.

**B4.** **Không nên.** Release không có debug overlay/CA và `debug-overrides` không hoạt động khi `android:debuggable=false`.

**B5.** **Không.** `debug-overrides` chỉ mở rộng trust anchors, không bật cleartext.

**B6.** Debug CA trong `debug-overrides` có thể bỏ qua pinning cho chain được ký bởi debug CA. Release phải được test bằng trust/pinning thật; tránh nhầm kết quả debug với release.

### Đáp án C — HTTP legacy

**C1.** XML debug allowlist:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">legacy-dev.learning.example</domain>
    </domain-config>
</network-security-config>
~~~

**C2.** **Không** nếu chỉ cần đúng hostname này.

**C3.** **Không.** Mở `base-config=true` ảnh hưởng mọi host, kể cả những endpoint bất ngờ từ SDK/redirect nếu stack tuân theo NSC.

**C4.** **False** trên release với strict NSC đã thiết kế.

**C5.** Chuyển endpoint staging sang HTTPS với CA đúng; nếu dùng CA nội bộ cho stagingRelease, chọn domain-scoped private CA trong riêng variant staging, không copy allowlist HTTP sang release.

### Đáp án D — lỗi mạng

| Ca | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| D1 | HTTP bị NSC chặn | Dùng HTTPS; debug HTTP chỉ khi có exception có phạm vi |
| D2 | CA không tin hoặc chain thiếu | Kiểm tra CA/server chain và đúng variant |
| D3 | SAN/hostname mismatch | Dùng đúng hostname hoặc cấp cert có SAN phù hợp |
| D4 | DNS không phân giải được | Sửa DNS/routing/VPN/hostname |
| D5 | Token hoặc quyền đăng nhập | Refresh token hợp lệ/đăng nhập lại, không sửa TLS |
| D6 | WebView mixed content hoặc nguồn HTTP bị chặn | Đưa script/asset về HTTPS, không nới policy |

### Đáp án E — WorkManager

**E1.** Không được clear pending và không fallback HTTP. Room giữ **Bản B/rev8/op8**, Worker xử lý failure/retry theo chính sách, báo lỗi cấu hình nếu lỗi cert không thể tự hết.

**E2.** Khi ACK đúng rev8/op8 và Room vẫn rev8, CAS có thể cập nhật **1 hàng**, đưa `pendingSync=false` và lastAckedRevision=8 nếu schema có.

**E3.** **0 hàng** vì Room hiện đã rev9/op9. Không dùng ACK rev8 để đánh dấu rev9 đã đồng bộ hoặc ghi đè Bản C.

**E4.** Test phải giữ Bản C/rev9/op9 pending sau ACK rev8, rồi gửi và nhận ACK đúng rev9/op9, xác minh Room `body=C, localRevision=9, lastAckedRevision=9, pendingSync=false` và server đã nhận/áp dụng đúng rev9. Chỉ WorkInfo SUCCEEDED không đủ chứng minh.

### Đáp án F — ma trận test mẫu

| Test | Variant | Dữ liệu/hành động | Kết quả |
| --- | --- | --- | --- |
| F1 | productionRelease | `http://api.learning.example` | Bị từ chối |
| F2 | productionRelease | HTTPS CA/SAN hợp lệ | Kết nối thành công |
| F3 | productionRelease | HTTPS CA không tin | TLS fail, không trust-all |
| F4 | developmentDebug | HTTPS DevRootCA, SAN đúng | Thành công khi debug CA đã cấu hình |
| F5 | developmentDebug | HTTPS DevRootCA, SAN sai | TLS fail |
| F6 | debug HTTP exception | HTTP `legacy-dev.learning.example` | Được phép với dữ liệu giả |
| F7 | cùng debug exception | HTTP host không có rule | Bị từ chối |
| F8 | productionRelease | Inspect merged XML/resources | Không chứa debug CA và exception |
| F9 | productionRelease | WebView HTTPS có HTTP script | Không tự cho mixed content |
| F10 | productionRelease | HTTPS → HTTP redirect với token | Bị chặn/không tự follow |
| F11 | worker + Room test | TLS handshake fail | Room rev8 vẫn pending |
| F12 | worker + Room test | ACK rev8 sau edit rev9 | 0 hàng, rev9 pending |
| F13 | stagingRelease | HTTPS CA public, SAN đúng | Thành công không dùng debug CA |
| F14 | productionRelease | CA debug-only server | Bị từ chối |
| F15 | debug/release | API 24–37+ theo support matrix | Policy không dựa vào giả định localhost sai |

**Ý chính:** Các ca F1–F15 đều là **bằng chứng về một điều kiện xác định**. Không suy từ test debug thành bảo đảm release hoặc từ một TLS success thành bảo đảm authorization/Room sync hoàn chỉnh.


## 21. Checklist nghiệm thu trước khi phát hành

### 21.1. Kiểm tra môi trường

- [ ] Có danh sách endpoints thật của **development, staging và production**, bao gồm API, CDN, auth, upload, WebView và WorkManager.
- [ ] Production và staging dùng **HTTPS** với certificates được trust và SAN đúng host.
- [ ] `BuildConfig.API_BASE_URL` đã được kiểm tra theo **variant thực tế**, không chỉ nhìn vào `build.gradle.kts`.
- [ ] Manifest cuối cùng trỏ tới `@xml/network_security_config` dự kiến.
- [ ] `base-config cleartextTrafficPermitted=false` trong production artifact.
- [ ] Các ngoại lệ HTTP, nếu có, được giữ **chỉ trong debug source set** và có domain allowlist hẹp.
- [ ] Không có debug/trust-all CA, `src="user"` ngoài chính sách, hoặc `debuggable=true` trong production.
- [ ] Nếu staging dùng private CA, nó được giới hạn ở **variant và hostname staging**; production artifact không mang nó.
- [ ] Có test certificate không tin và hostname mismatch **phải thất bại**.
- [ ] Có test HTTPS hợp lệ **phải thành công** ở đúng môi trường.

### 21.2. Kiểm tra luồng dữ liệu và tính đúng nghiệp vụ

- [ ] Login token không đi qua HTTP, redirect xuống HTTP hoặc host không tin.
- [ ] Ghi chú, lịch sử học tập và file đính kèm dùng HTTPS trên đường truyền.
- [ ] WebView không cho mixed content trái policy và không tải tài nguyên HTTP nhạy cảm.
- [ ] Worker đồng bộ offline dùng **cùng policy HTTPS** như các repository API khác.
- [ ] TLS error **không** clear `pendingSync` hoặc làm mất outbox mutation.
- [ ] ACK server được đối chiếu đúng identity/revision; việc dùng HTTPS không thay CAS của Room.
- [ ] Khi không có mạng, người học vẫn thấy **đã lưu cục bộ/chờ đồng bộ** theo Room Flow.
- [ ] Không có token, private keys hay body ghi chú thực trong Logcat, WorkManager input/output, debug interceptor hoặc analytics.

### 21.3. Kiểm tra tiến trình phát hành

- [ ] CI/QA đã kiểm tra **merged manifest, packaged resource XML và CA raw resources**.
- [ ] Bản kiểm thử release-like đã chạy trên API levels thuộc support matrix.
- [ ] Mọi test biết **variant + OS API level + hostname + loại certificate** được dùng.
- [ ] Có quy trình rotate certificate trước hết hạn và xử lý sự cố CA/cert.
- [ ] Nếu sử dụng certificate pinning, đã có backup pins, rotation và thử nghiệm với release.
- [ ] Đã phân biệt rõ **correctness** của TLS, **độ trễ** của WorkManager và **quyền truy cập** ở backend.
- [ ] Không cho phép “sửa lỗi SSL bằng trust-all” như một hướng xử lý hợp lệ trong code review.
- [ ] Các ngoại lệ tạm của dev có hạn đóng và người chịu trách nhiệm.

## 22. Tổng kết và tài liệu chính thức

### Sơ đồ ghi nhớ

~~~mermaid
flowchart TD
    A["Ứng dụng Android có nhiều môi trường"] --> B["Chọn endpoint theo build variant"]
    B --> C["HTTPS là mặc định"]
    C --> D["Network Security Configuration"]
    D --> E["base-config: cleartext=false; system CA"]
    D --> F["debug resource overlay"]
    F --> G["debug-overrides: CA nội bộ khi debuggable"]
    F --> H["Nếu bất khả kháng: HTTP đúng một dev host"]
    E --> I["Production release: không debug CA/HTTP exception"]
    G --> J["Debug: HTTPS + đúng CA + đúng SAN"]
    H --> K["Chỉ fake data và variant debug"]
    I --> L["Runtime test: policy + certificate + app data flow"]
    J --> L
    K --> L
    L --> M["Release artifact gate & WorkManager sync validation"]
~~~

**Mười nguyên tắc phải nhớ:**

1. **HTTPS là yêu cầu của dữ liệu đang truyền**, không phải một nhãn trang trí cho màn hình.
2. **Endpoint theo môi trường và NSC là hai lớp khác nhau:** một lớp chọn URL, một lớp điều chỉnh cleartext/trust theo domain.
3. **`base-config cleartextTrafficPermitted=false` cho production** và chỉ tin các CA phù hợp; không sử dụng HTTP fallback cho token hoặc ghi chú.
4. **`debug-overrides` chỉ có hiệu lực khi debuggable** và là trust-anchor override, **không** tự cho phép HTTP.
5. **Cẩn thận scope debug CA:** `debug-overrides` có thể thêm CA cho các TLS connections của app, không chỉ một hostname. Nếu cần giới hạn theo domain, dùng cấu hình trust anchors theo domain ở variant phù hợp.
6. **Staging không đương nhiên là Debug:** `stagingRelease` không bật `debug-overrides`; hãy dùng certificate được system trust hoặc private CA tách riêng có scope rõ.
7. **Không bao giờ trust-all hoặc bỏ hostname verification** để vượt qua SSL error.
8. **Test release artifact thật:** merged manifest và resource merge có thể khác file trong `src/main`. Đồng thời chạy HTTPS positive/negative tests.
9. **WorkManager không được đánh dấu synced khi TLS fail:** Room pending phải giữ tới khi có ACK hợp lệ của đúng phiên bản.
10. **Đọc API-specific defaults cẩn thận:** cleartext, user CAs, localhost, CT/ECH và các networking libraries có hành vi phụ thuộc target SDK/API level.

### Tài liệu đọc thêm

1. [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config) — cấu trúc XML, `base-config`, `domain-config`, `debug-overrides`, cleartext, localhost và trust anchors.
2. [Android Developers — Application manifest: `<application>`](https://developer.android.com/guide/topics/manifest/application-element) — `android:networkSecurityConfig`, `android:usesCleartextTraffic` và `android:debuggable`.
3. [Android Developers — NetworkSecurityPolicy](https://developer.android.com/reference/android/security/NetworkSecurityPolicy) — kiểm tra cleartext policy ở runtime.
4. [Android Developers — Android app security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — khuyến nghị bảo vệ dữ liệu/kết nối.
5. [Android Developers — Configure build variants](https://developer.android.com/build/build-variants) — build types, product flavors và source set/resource overlays.
6. [Android Developers — WebView mixed content](https://developer.android.com/reference/android/webkit/WebSettings#MIXED_CONTENT_NEVER_ALLOW) — chặn mixed content trong WebView.
7. [Android Developers — Network operations](https://developer.android.com/develop/connectivity/network-ops/connecting) — tổ chức networking và quyền Internet.
8. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là nguồn dữ liệu local, đồng bộ chờ và conflict.
9. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — tác vụ nền bền vững, constraints và retry.
10. [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing) — kiểm thử điều phối Worker.
11. [OWASP MASVS — Network Communication](https://mas.owasp.org/MASVS/controls/MASVS-NETWORK/) — mô hình yêu cầu bảo vệ kết nối của ứng dụng di động.
12. [OWASP MASTG — Android Network Security Configuration](https://mas.owasp.org/MASTG/knowledge/android/MASVS-NETWORK/MASTG-KNOW-0014/) — cấu hình NSC và lưu ý khi đánh giá ứng dụng.
13. [OkHttp documentation](https://square.github.io/okhttp/) — client TLS, redirects, interceptors và hành vi networking.
14. [Android Developers — Debuggable apps](https://developer.android.com/studio/debug) — hiểu build debuggable và tooling.

*Ghi chú triển khai:* Bài viết dùng hostname `.example`, code Kotlin và XML để học khái niệm, không cung cấp endpoint, CA certificate hoặc private key thật. Các đoạn code là ví dụ độc lập và cần dependencies/DI, JSON converter, server certificate/hostname, manifest merger, Gradle variants và kiểm thử thiết bị theo cấu hình dự án trước khi chạy thật. Không đánh đồng việc chỉ build được với việc đã kiểm thử TLS. **Bước STEP 4 chỉ ghi bài Markdown và cập nhật trường status trong YAML sau readback; chưa chạy Gradle, instrumentation tests hay Content QA chuyên môn STEP 6.**
