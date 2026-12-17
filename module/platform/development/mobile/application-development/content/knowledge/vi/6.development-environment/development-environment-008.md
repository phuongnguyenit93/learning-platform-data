# Quản lý biến môi trường mà không đưa bí mật vào mã nguồn

## 1. Vì sao ứng dụng di động cần quản lý cấu hình?

Trong quá trình thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, cùng một codebase thường chạy ở môi trường phát triển (`development`), thử nghiệm (`staging`), beta và production. Mỗi môi trường có thể có địa chỉ API, tính năng đang thử, tên ứng dụng, định danh build và quyền truy cập dịch vụ khác nhau. Các bước ký APK/AAB hoặc IPA còn cần chứng chỉ, khóa ký và tài khoản phát hành.

Viết cố định các thông tin này vào mã nguồn có thể khiến build production kết nối nhầm server thử nghiệm, hoặc làm lộ mật khẩu và khóa riêng trong Git. Nhưng **chuyển một mật khẩu sang biến môi trường lúc build không làm nó bí mật nếu giá trị vẫn được đóng vào ứng dụng**. Người dùng có thể kiểm tra gói cài đặt trên thiết bị họ kiểm soát.

Mục tiêu là phân biệt nơi dùng cấu hình và **ranh giới tin cậy**: giá trị nào được phép xuất hiện trong app, giá trị nào chỉ nên tồn tại trong quy trình ký/phát hành, và credential nào chỉ được giữ phía backend.

Sau bài học, bạn có thể:

- Phân loại cấu hình công khai, bí mật build, bí mật backend và token phát sinh khi người dùng đăng nhập.
- Tổ chức biến môi trường và cấu hình local/staging/production trên Android, iOS và giải pháp đa nền tảng.
- Cấp credential cho CI/CD, ký/phát hành mà không đưa chúng vào mã nguồn hoặc artifact ứng dụng.
- Chọn Keychain/Android Keystore phù hợp với token runtime, nhận ra giới hạn bảo mật của thiết bị.
- Phát hiện đường rò rỉ qua Git, log, build cache, gói cài đặt và xử lý khi credential đã lộ.

## 2. Biến môi trường được sử dụng ở giai đoạn nào?

**Environment variable** là tên và giá trị mà một tiến trình nhận từ môi trường chạy, chẳng hạn `PUBLIC_API_HOST=api-staging.example.invalid`. Trên máy lập trình viên, shell hoặc IDE cấp biến cho Gradle/Xcode. Trên CI, runner có thể nhận biến từ cấu hình và secret manager. Giá trị có thể được dùng **chỉ lúc build**, hoặc bị **nhúng vào sản phẩm build**.

| Giai đoạn | Ví dụ | Rủi ro và cách xử lý |
|---|---|---|
| **Máy phát triển** | Host API thử nghiệm, credential test giới hạn quyền, thiết lập IDE. | Tránh commit tệp local; hạn chế quyền đọc và không in secret lên terminal/log. |
| **Tiến trình build** | Tên môi trường, host API công khai, cờ tính năng. | Nếu đưa vào BuildConfig/Info.plist/JS bundle, coi như **công khai**. |
| **Ký và phát hành** | Keystore Android, chứng chỉ iOS, credential upload cửa hàng. | Chỉ cấp cho bước được phép; không đưa khóa riêng vào gói cài đặt. |
| **Ứng dụng đang chạy** | Host API, ID công khai, token phiên cấp sau đăng nhập. | Cấu hình bundle có thể bị đọc ra; token phiên cần được bảo vệ và giới hạn thời hạn/quyền. |
| **Backend** | Mật khẩu database, service account private key, token của dịch vụ có đặc quyền. | Bí mật phải nằm ở backend hoặc secret manager server; không cấp cho client. |

Tên có tiền tố `PUBLIC_` trong các ví dụ chỉ là **quy ước** biểu thị giá trị có thể bị xem công khai; không phải một cơ chế mã hóa hay chuẩn áp dụng tự động trên mọi công cụ.

### 2.1. Phân loại theo quyền hạn, không theo tên

| Giá trị | Có thể đưa vào bản phát hành mobile? | Nơi sử dụng đúng |
|---|---|---|
| API hostname, địa chỉ CDN, tên môi trường, app ID, feature flag UI. | **Có**, nếu được thiết kế là công khai. | Build configuration hoặc remote config; server vẫn phải kiểm tra quyền. |
| OAuth **public client ID** của native app. | **Có**. | Client được nhận diện là public client; dùng luồng OAuth phù hợp như Authorization Code với PKCE. |
| SDK client configuration / API key của một số dịch vụ. | **Tùy phạm vi key**; có loại được thiết kế để công khai. | Đối chiếu tài liệu nhà cung cấp, restriction, quota và chính sách server. |
| Khóa ký Android, private key chứng chỉ iOS, mật khẩu ký. | **Không**. | Máy build/CI được bảo vệ, chỉ phục vụ thao tác ký. |
| Credential App Store Connect, Google Play API để upload build. | **Không**. | Bước phát hành trong CI với quyền giới hạn. |
| Database password, thanh toán server secret, service account private key. | **Không bao giờ**. | Backend/secret manager, không đi vào mobile. |
| Access token/refresh token **của người dùng**. | **Không nhúng từ trước**. | Nhận sau đăng nhập, giữ đúng thời hạn bằng cơ chế runtime phù hợp. |

Không thể mặc định mọi chuỗi tên “API key” đều là bí mật, hoặc ngược lại đều an toàn để công bố. Điều quyết định là key thực sự có thể truy cập tài nguyên gì, có bị giới hạn theo ứng dụng/người dùng hay không và có thể thu hồi khi cần không.

## 3. Vì sao gói mobile không phải nơi giữ secret?

Khi ứng dụng được phân phối, người dùng có thể phân tích APK/AAB, IPA, resource, mã máy hoặc JavaScript bundle, quan sát hành vi của chính thiết bị và kiểm tra dữ liệu được lưu ở đó. Cách đổi tên biến, obfuscation, mã hóa chuỗi rồi đặt khóa giải mã cùng ứng dụng hoặc đưa secret vào tệp `.env` được bundle chỉ tăng độ khó khai thác, **không tạo ra nơi bí mật đáng tin cậy**.

~~~mermaid
flowchart LR
    D[Mã nguồn + cấu hình công khai] --> C[CI Build]
    K[Kho bí mật ký/phát hành] -->|Cấp tạm thời| C
    C --> A[APK / AAB / IPA]
    A --> U[Thiết bị người dùng]
    U --> B[Backend API có xác thực]
    S[Kho bí mật server] --> B
~~~

Ví dụ một ứng dụng cần gọi API xử lý hóa đơn có token quản trị. **Không đặt token quản trị ở BuildConfig, Info.plist, Dart define hoặc mã React Native.** App xác thực người dùng với backend; backend xác minh người dùng có quyền xử lý hóa đơn, sau đó dùng token đặc quyền **ở phía server** để gọi API bên thứ ba và trả kết quả phù hợp. Cần bổ sung quota, giới hạn quyền và theo dõi lạm dụng; một host API hoặc client ID công khai không thay thế xác thực/ủy quyền.

Ngay cả khi client lấy credential ngắn hạn từ server, hãy giả định credential đó có thể bị lộ trong thời gian còn hiệu lực. Giới hạn scope, thời hạn, thu hồi và cơ chế phát hiện sử dụng bất thường là các lớp bảo vệ cần thiết.

## 4. Quy ước cấu hình cho nhóm phát triển

Nhóm nên khai báo rõ tên biến, mục đích, môi trường sử dụng, nguồn cấp, người chịu trách nhiệm và liệu giá trị có được nhúng vào app hay không. Một ví dụ chỉ có **giá trị giả và công khai**, có thể commit để hướng dẫn người mới:

~~~dotenv
# .env.example — mẫu, không chứa secret thật
APP_ENV=development
PUBLIC_API_HOST=api-dev.example.invalid
PUBLIC_FEATURE_MODE=demo
~~~

Trên máy lập trình viên, có thể sử dụng tệp override local được ignore hoặc biến tiến trình. Với secret dùng cho thao tác build, ưu tiên cơ chế lưu trữ bí mật phù hợp của máy/CI; đừng lẫn tệp local với tệp sẽ được bundle.

Các nguyên tắc Git:

1. Tạo quy tắc `.gitignore` cho tệp local nhạy cảm **trước khi** nhập secret.
2. Commit tệp mẫu chỉ chứa placeholder và thông tin công khai, không sao chép credential production để “cho dễ chạy”.
3. `.gitignore` **không loại bỏ tệp đã được Git theo dõi**, và xóa khỏi nhánh hiện tại **không xóa các commit lịch sử**.
4. Kiểm tra diff trước khi push; bật secret scanning nếu tổ chức hỗ trợ. Tránh để secret trong test fixture, tài liệu, ảnh chụp màn hình và bình luận Pull Request.
5. Cấu hình `production` phải được xác nhận tường minh; khi thiếu biến bắt buộc, **dừng build** thay vì âm thầm trỏ đến staging hoặc development.

Một quy ước tên có thể dùng:

~~~text
PUBLIC_API_HOST                 # Công khai, có thể vào client
APP_ENV                         # Công khai, chọn cấu hình build
ANDROID_SIGNING_STORE_PASSWORD  # Bí mật, chỉ bước ký Android
IOS_SIGNING_CERT_PASSWORD       # Bí mật, chỉ bước ký iOS
BACKEND_PAYMENT_SECRET          # Bí mật, chỉ backend
~~~

## 5. Android: cấu hình Gradle và ranh giới bảo mật

### 5.1. Đưa **host công khai** vào BuildConfig

Gradle có thể nhận biến môi trường từ tiến trình build. Ví dụ Kotlin DSL:

~~~kotlin
// app/build.gradle.kts - minh họa trong module Android app
android {
    buildFeatures {
        buildConfig = true
    }

    defaultConfig {
        val host = providers.environmentVariable("PUBLIC_API_HOST")
            .orElse("api-dev.example.invalid")
            .get()

        require(Regex("[A-Za-z0-9.-]+").matches(host)) {
            "PUBLIC_API_HOST không hợp lệ"
        }
        buildConfigField("String", "PUBLIC_API_HOST", "\"$host\"")
    }
}
~~~

Ở mã ứng dụng:

~~~kotlin
val baseUrl = "https://" + BuildConfig.PUBLIC_API_HOST + "/"
~~~

`BuildConfig` được biên dịch vào app, do đó `PUBLIC_API_HOST` **có thể trích xuất từ bản phát hành**. Ví dụ dùng default chỉ minh họa cho môi trường phát triển; bản production nên yêu cầu giá trị rõ ràng, kiểm tra hostname hợp lệ và ngăn host thử nghiệm lọt vào release. Đoạn kiểm tra ký tự trên chỉ tránh giá trị bất thường khi tạo hằng mã nguồn, chưa phải phép xác thực tên miền/TLS đầy đủ.

Không dùng `buildConfigField`, `resValue`, `strings.xml` hoặc asset để nhúng credential có đặc quyền, kể cả khi giá trị đọc từ biến của CI. Việc đưa mật khẩu vào “mã sinh tự động” vẫn là đưa mật khẩu vào ứng dụng.

### 5.2. Khóa ký khác cấu hình app

Khóa ký Android, mật khẩu keystore, key alias và mật khẩu khóa riêng cần được cấp cho quy trình ký qua cơ chế bảo vệ trên máy phát triển/CI. Tên biến **minh họa**, không phải giá trị thật:

~~~text
ANDROID_KEYSTORE_PATH=<đường dẫn đến file tạm trên runner>
ANDROID_KEYSTORE_PASSWORD=<secret từ CI>
ANDROID_KEY_ALIAS=<alias>
ANDROID_KEY_PASSWORD=<secret từ CI>
~~~

Tệp keystore phải được bảo vệ bằng quyền truy cập phù hợp, không đưa vào repository, Docker image, cache và artifact; xóa khỏi runner khi không còn cần. Không in mật khẩu hoặc nội dung tệp trong log. Với **Play App Signing**, phân biệt upload key và app signing key; thay đổi khóa cần đúng quy trình phân phối, vì chữ ký liên quan khả năng cập nhật bản đã cài.

### 5.3. Khác biệt mạng phát triển

`localhost` từ thiết bị Android thường trỏ về **chính thiết bị**. Emulator có thể cung cấp đường truy cập host đặc thù, còn điện thoại thật cần địa chỉ máy chủ có thể kết nối. Đây là vấn đề mạng, không phải lý do hardcode mật khẩu vào app hoặc bỏ xác thực HTTPS ở release. Khi chạy debug với backend nội bộ, sử dụng cấu hình chứng chỉ và network security phù hợp cho môi trường thử nghiệm.

## 6. iOS: Xcode configuration và xcconfig

Xcode hỗ trợ các build configuration như Debug/Release và tệp `.xcconfig`. Những giá trị **công khai** có thể được đặt theo môi trường:

~~~xcconfig
// Debug.xcconfig - chỉ chứa cấu hình công khai
PUBLIC_API_HOST = api-dev.example.invalid
APP_ENV = development
~~~

Trong `Info.plist`:

~~~xml
<key>PublicAPIHost</key>
<string>$(PUBLIC_API_HOST)</string>
<key>AppEnvironment</key>
<string>$(APP_ENV)</string>
~~~

Trong Swift:

~~~swift
import Foundation

guard let host = Bundle.main.object(
    forInfoDictionaryKey: "PublicAPIHost"
) as? String,
!host.isEmpty,
let baseURL = URL(string: "https://\(host)/")
else {
    fatalError("Thiếu host API công khai hợp lệ")
}
~~~

Địa chỉ host ở `Info.plist` có thể bị xem từ app đã phân phối. Vì `//` còn là cú pháp comment trong `.xcconfig`, cách điền hostname riêng và lắp HTTPS lúc chạy giúp ví dụ tránh lỗi do viết thẳng URL. Khi dùng URL phức tạp hơn, cần làm theo cách escape của Xcode.

Không ghi mật khẩu database, private key hoặc credential service account vào `.xcconfig` rồi xuất vào `Info.plist` hay hằng Swift. Mật khẩu và private key chứng chỉ ký iOS phải được giữ tại hệ thống build có kiểm soát; provisioning và ký cần theo quy trình của Apple. Nếu dùng dịch vụ build macOS từ xa, chỉ cấp secret cho runner và bước thực sự cần chúng.

## 7. Công cụ đa nền tảng vẫn có cùng giới hạn

| Công nghệ / cách truyền cấu hình | Thực tế trong bản build | Kết luận |
|---|---|---|
| **Flutter** `--dart-define` | Giá trị được tham chiếu bởi code có thể trở thành hằng trong app. | Chỉ dùng cho cấu hình được phép công khai. |
| **React Native** và JS bundle | Chuỗi cấu hình/`.env` do plugin đưa vào JavaScript có thể đọc từ bundle. | Không nhúng client secret hay credential backend. |
| **Expo** `EXPO_PUBLIC_*` | Công cụ đưa giá trị client vào mã ứng dụng theo quy ước Expo. | Tiền tố chỉ rõ giá trị công khai. |
| **Native module / platform channel** | Dữ liệu chuyển giữa Dart/JS và Kotlin/Swift vẫn ở trên thiết bị. | Đưa một token qua native bridge không tạo nơi giấu secret đáng tin cậy. |
| **Remote config** | Client tải tham số khi đang chạy. | Phù hợp bật/tắt tính năng; quyền truy cập tài nguyên vẫn phải kiểm tra ở backend. |

Ví dụ Flutter:

~~~dart
const apiHost = String.fromEnvironment(
  'PUBLIC_API_HOST',
  defaultValue: 'api-dev.example.invalid',
);

final apiBaseUri = Uri.https(apiHost, '/');
~~~

Biến được truyền qua `--dart-define=PUBLIC_API_HOST=...` và được app đọc lúc chạy có thể hiện diện trong binary. Không coi `--dart-define` là secret manager. Nếu ứng dụng đa nền tảng cần SDK gốc, adapter Kotlin/Swift có thể thực hiện quyền, Bluetooth, camera hoặc tác vụ nền, nhưng không nên chứa khóa quản trị dịch vụ.

## 8. Thiết kế pipeline CI/CD bảo vệ secret

Một pipeline hiệu quả cần tách **build và kiểm thử bằng cấu hình công khai** khỏi **bước ký/phát hành cần credential**:

~~~mermaid
flowchart TD
    A[Commit hoặc tag hợp lệ] --> B[Build + test]
    B --> C{Kiểm tra đạt?}
    C -->|Không| D[Dừng]
    C -->|Có| E[Job phát hành đã kiểm soát quyền]
    V[Secret manager CI] -->|Cấp tạm thời| E
    E --> F[Ký và tải build qua kênh được phép]
    F --> G[Dọn tệp tạm và ghi báo cáo không nhạy cảm]
~~~

Quy tắc vận hành:

- **Least privilege:** mỗi token chỉ có quyền cần thiết; tài khoản CI dùng cho staging khác production, chỉ những job đã phê duyệt mới sử dụng credential production.
- **Không cấp secret cho mọi Pull Request:** code từ nhánh không tin cậy không nên chạy với khóa ký hoặc token upload có đặc quyền. Hạn chế quyền chỉnh sửa workflow, secret và release environment.
- **Cấp ở thời điểm dùng:** ưu tiên token ngắn hạn hoặc cơ chế liên kết danh tính CI với secret manager nếu có; tránh lưu lâu trong runner, image và cache.
- **Không in secret:** không chạy lệnh in toàn bộ environment, không echo token, không đưa vào tham số lệnh khi tool/process list có thể ghi lại; lỗi chỉ nên báo **tên biến bị thiếu**.
- **Kiểm soát artifact:** keystore, private key, file chứa credential và log debug không được upload cùng APK/IPA, báo cáo test hoặc cache.
- **Dọn sau bước ký:** thu hồi quyền file tạm, dọn workspace và thiết lập chính sách giữ log, quyền xem build output.
- **Rotation:** biết ai sở hữu credential, cách thu hồi, thay thế và thử lại pipeline sau thay đổi.

**Log masking không phải bảo đảm tuyệt đối.** Secret bị tách thành nhiều đoạn, biến đổi, encode hoặc viết vào artifact có thể không được bộ lọc log nhận ra. Bảo vệ tốt nhất là **không tạo output chứa secret** từ đầu.

## 9. Cấu hình build không thay thế bảo vệ token lúc chạy

Token phiên người dùng được cấp sau đăng nhập khác với khóa ký hoặc secret của backend. App có thể cần lưu token để duy trì phiên, nhưng **không nhúng sẵn một token chung trong APK/IPA**.

| Trường hợp | Android | iOS |
|---|---|---|
| Token chỉ cần trong phiên hiện tại | Giữ trong bộ nhớ khi phù hợp. | Giữ trong bộ nhớ khi phù hợp. |
| Cần lưu thông tin phiên giữa các lần mở app | Dùng cơ chế mã hóa dữ liệu với khóa được bảo vệ qua **Android Keystore** hoặc API/thư viện phù hợp. | Dùng **Keychain** với mức truy cập và ràng buộc thiết bị phù hợp. |
| Mật khẩu dịch vụ dùng chung cho toàn bộ ứng dụng | **Không lưu ở client**. | **Không lưu ở client**. |

Android Keystore chủ yếu quản lý và bảo vệ **khóa mã hóa**, không tự biến thành nơi lưu mọi loại chuỗi secret. iOS Keychain là cơ chế phù hợp để lưu các mục thông tin bí mật nhỏ. Cả hai vẫn chịu mô hình đe dọa của thiết bị đã bị xâm nhập và không thay thế việc giới hạn scope, thời hạn hoặc thu hồi token từ backend.

### 9.1. Đặc biệt chú ý ứng dụng ngoại tuyến và tác vụ nền

Ứng dụng ghi chú ngoại tuyến có thể xếp hàng thao tác khi mất mạng. Hàng đợi nên lưu **ý định nghiệp vụ và dữ liệu cần đồng bộ**, không sao chép access token vào từng bản ghi. Khi hệ điều hành cho phép chạy công việc nền, worker lấy credential hợp lệ từ nguồn được bảo vệ (nếu được phép), gửi yêu cầu rồi cập nhật trạng thái đồng bộ bền vững.

Nếu token hết hạn hoặc bị thu hồi, không thử lại vô hạn. Cần xử lý lỗi xác thực, chờ người dùng đăng nhập lại khi cần, giữ dữ liệu offline theo chính sách và phân biệt “đã lưu trên máy” với “đã đồng bộ lên server”. Kotlin/Swift, Flutter hay React Native đều không vượt qua được giới hạn hệ điều hành về thời điểm chạy tác vụ nền.

## 10. Đường rò rỉ bí mật thường gặp

| Nơi rò rỉ | Tình huống | Cách phòng ngừa |
|---|---|---|
| **Git và lịch sử commit** | Commit `.env`, file JSON service account, private key, mật khẩu trong test. | Ignore file local; review diff và secret scanning; tệp mẫu không chứa secret thật. |
| **Binary, resource, JS bundle** | Đưa token quản trị vào `BuildConfig`, `Info.plist`, `strings.xml` hoặc `--dart-define`. | Chỉ nhúng cấu hình công khai; đưa tác vụ đặc quyền về backend. |
| **Build log/terminal** | In toàn bộ environment, bật verbose mode hoặc ghi câu lệnh có secret. | Chỉ báo tên biến thiếu; không in credential; giới hạn người xem log. |
| **CI artifact/cache** | Nén workspace chứa keystore hoặc tệp chứa token; cache thư mục build có credential. | Chỉ xuất bản artifact được phép; dọn tệp tạm, kiểm soát cache. |
| **Crash report và analytics** | Ngoại lệ chứa access token, request header, dữ liệu người dùng. | Lọc/redact, thu thập tối thiểu, kiểm thử telemetry và retention. |
| **HTTP log** | Ghi header `Authorization`, URL query chứa credential. | Redact header/body, không truyền token qua URL nếu có cơ chế phù hợp hơn. |
| **Ảnh chụp và hỗ trợ kỹ thuật** | Developer chụp màn hình cấu hình bí mật hoặc dán token lên issue/chat. | Dùng tên biến và mã lỗi được làm sạch; không gửi giá trị thật. |
| **Máy và thiết bị thử nghiệm** | Credential staging có quyền production, token không hết hạn. | Tách môi trường, giảm phạm vi quyền, giới hạn thời gian sống. |
| **Backend API** | Server chỉ kiểm tra một chuỗi “secret của app”, không xác thực người dùng. | Auth và authorization phía server, rate limit và kiểm soát tài nguyên. |

Một ứng dụng có thể dùng mã nguồn sạch nhưng vẫn lộ secret qua **dependency, script build hoặc log**. Vì vậy, kiểm tra cần bao phủ đường đi từ nơi cấp giá trị → máy build → artifact → thiết bị → API. Không nên chỉ tìm tên biến bắt đầu bằng `SECRET` rồi kết luận an toàn.

### 10.1. Phát hành debug và release phải khác nhau

Chế độ debug có thể cho phép backend cục bộ, logging thêm và cấu hình thử nghiệm. Bản release cần được kiểm tra độc lập: endpoint đúng môi trường, TLS hoạt động theo chính sách production, không bật debug flag hoặc logging nhạy cảm và không dựa vào mật khẩu test. Biến môi trường giúp cấu hình build, nhưng **quy tắc kiểm tra khi đóng gói** mới ngăn việc lựa chọn nhầm môi trường.

Một số tính năng cần permission hoặc entitlement khác giữa debug và production; cấu hình sai có thể làm ứng dụng bị từ chối phân phối hoặc chạy khác trên thiết bị thật. Không sử dụng secret để “bỏ qua” quy trình xin quyền và kiểm tra điều kiện nền tảng.

## 11. Nếu secret đã bị commit, in log hoặc đóng gói

Khi phát hiện thông tin có thể bị lộ, hành động cần ưu tiên theo **mức ảnh hưởng thực tế của credential**, không đơn thuần theo vị trí lưu:

1. **Phân loại:** đây là giá trị client công khai, token có đặc quyền, password, khóa ký hay thông tin của người dùng? Còn hiệu lực hay không? Nó có thể truy cập dữ liệu gì?
2. **Thu hồi hoặc xoay vòng credential có nguy cơ lộ** càng sớm càng tốt theo quy trình quản trị. Nếu là khóa ký, phải phối hợp người quản lý tài khoản phân phối và hiểu giới hạn thay khóa của Android/iOS.
3. **Kiểm tra hoạt động bất thường và phạm vi ảnh hưởng:** tìm dấu hiệu sử dụng trái phép, xác định môi trường, thời gian, thiết bị và tài nguyên liên quan.
4. **Sửa đường cấp phát:** chuyển secret về server/secret manager hoặc giới hạn việc dùng trong CI, xóa khỏi mã và đầu ra build đang sử dụng.
5. **Xử lý lịch sử Git, bản sao và artifact:** lịch sử, fork, cache hoặc gói cài đặt đã tải xuống có thể còn giữ giá trị cũ. Viết lại lịch sử Git là một thay đổi cần phối hợp và **không thay thế thu hồi khóa**.
6. **Phòng tái diễn:** kiểm tra secret scanning, quyền CI, logging, tài liệu onboarding và test build release.

Ví dụ: một token thanh toán đã từng nằm trong app phiên bản `1.3.0`. Việc xóa token khỏi mã `1.3.1` không khiến `1.3.0` biến mất khỏi các thiết bị hoặc kho tải về. Nếu là credential có đặc quyền, phải xử lý **ở phía nhà cung cấp dịch vụ/backend**, vô hiệu hóa token cũ và thiết kế lại đường truy cập. Không nên tạo một token có đặc quyền mới rồi nhúng vào bản hotfix.

## 12. Tình huống thực hành: ứng dụng ghi chú offline có ba môi trường

Giả sử đội phát triển ứng dụng **Sổ tay di động**, hỗ trợ Android và iOS. Người dùng đăng nhập, tạo ghi chú khi mất mạng, đính kèm ảnh và đồng bộ khi kết nối trở lại. Đội có ba môi trường `development`, `staging`, `production`. Một dịch vụ bên ngoài hỗ trợ quét nội dung ảnh nhưng yêu cầu private API key.

Yêu cầu:

- Bản production phải gọi đúng API production; staging chỉ dùng dữ liệu thử nghiệm.
- Ứng dụng phải giữ ghi chú đã lưu khi mất mạng, kể cả khi token đăng nhập hết hạn.
- Quá trình ký/phát hành cần khóa được bảo vệ.
- Private API key của dịch vụ quét ảnh **không được hiện diện trong app**.
- Worker nền phải tuân thủ giới hạn Android/iOS và không phụ thuộc màn hình đang mở.

### 12.1. Thiết kế phân vai

| Thành phần | Nguồn giá trị | Đến thiết bị? | Cách dùng |
|---|---|---|---|
| `PUBLIC_API_HOST` | Build config được review cho từng môi trường. | **Có**. | App kết nối backend qua HTTPS. |
| `APP_ENV`, feature flag giao diện | Build config hoặc remote config công khai. | **Có thể có**. | Hỗ trợ chọn trải nghiệm; không tự quyết quyền API. |
| Token đăng nhập từng người dùng | Backend cấp sau xác thực. | **Có, tại runtime**. | Bộ nhớ hoặc lưu an toàn phù hợp; có hạn dùng/thu hồi. |
| Private key dịch vụ quét ảnh | Secret manager của backend. | **Không**. | Backend kiểm tra quyền rồi gọi dịch vụ quét ảnh. |
| Keystore/chứng chỉ ký và password | Secret manager của CI/nhà quản trị phát hành. | **Không**. | Chỉ dùng ký và upload bản phát hành. |
| Hàng đợi đồng bộ offline | Database cục bộ của app. | **Dữ liệu runtime**. | Lưu thao tác và trạng thái, không lưu token trong từng job. |

### 12.2. Luồng xử lý an toàn

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Mobile app
    participant L as Local DB
    participant B as Backend
    participant X as Dịch vụ quét ảnh
    U->>A: Tạo ghi chú có ảnh
    A->>L: Lưu ghi chú + trạng thái chờ sync
    A-->>U: Đã lưu trên thiết bị
    Note over A,L: Mất mạng: không gửi token vào hàng đợi
    A->>B: Gửi dữ liệu khi mạng & auth hợp lệ
    B->>B: Xác thực và kiểm tra quyền
    B->>X: Gọi bằng secret chỉ backend giữ
    X-->>B: Kết quả xử lý
    B-->>A: Kết quả phù hợp người dùng
    A->>L: Cập nhật trạng thái đã đồng bộ
    A-->>U: Đồng bộ hoàn tất
~~~

Nếu backend trả lỗi `401 Unauthorized`, ứng dụng cần xử lý refresh hoặc yêu cầu đăng nhập lại theo cơ chế auth; không gửi đi gửi lại vô hạn. Các bản ghi cục bộ được giữ theo chính sách sản phẩm. Nếu app bị đưa vào nền, việc đồng bộ phải do thành phần công việc nền phù hợp đảm nhận, không dựa vào Activity, ViewController hoặc ViewModel còn sống.

### 12.3. Tiêu chí nghiệm thu cho bài thực hành

Một bản phát hành chỉ đạt khi:

1. Build `production` **không** rơi về hostname `staging` nếu thiếu biến; pipeline dừng với thông báo nêu tên biến cấu hình.
2. Không có secret đặc quyền trong mã nguồn, resource, gói ứng dụng, JS bundle, log hoặc artifact được phân phối.
3. Credential ký/upload chỉ được cấp cho job release phù hợp; job chạy Pull Request không có quyền đó.
4. Trên cả Android và iOS, đã thử lưu ngoại tuyến, token hết hạn, tái kết nối và xử lý đồng bộ thất bại mà không mất dữ liệu.
5. Backend xác thực và ủy quyền cho tác vụ quét ảnh, giữ private key trong secret manager và có cơ chế xử lý lạm dụng.

Kiểm tra bằng việc xem **đường cấp cấu hình**, quét secret theo quy tắc dự án, kiểm tra build thực tế và thực thi kịch bản thiết bị. Việc tìm chuỗi trong một file không thể chứng minh tuyệt đối không có rò rỉ ở những đầu ra khác.

## 13. Checklist áp dụng cho dự án thật

- [ ] Đã phân loại cấu hình client công khai, secret ký/phát hành, secret chỉ backend và token runtime.
- [ ] Đã đặt tên biến, quy định nơi cấp, chủ sở hữu, quyền truy cập và vòng đời.
- [ ] Tệp mẫu chứa giá trị giả/công khai; tệp local được ignore, secret scanning hoạt động.
- [ ] Không có credential đặc quyền trong `BuildConfig`, `Info.plist`, `.env` bundle, Dart define, JavaScript hoặc native module.
- [ ] Build production yêu cầu host đúng môi trường; thiếu giá trị bắt buộc làm build thất bại.
- [ ] Chứng chỉ, keystore và credential upload được bảo vệ trong bước phát hành có quyền giới hạn.
- [ ] Secret CI không xuất hiện trong log, cache, artifact, ảnh, báo cáo hay script debug.
- [ ] Backend giữ private key, database password và service credential; endpoint nhạy cảm kiểm tra quyền.
- [ ] Token phiên được cấp theo người dùng, có thời hạn và phương án thu hồi; lưu trữ runtime phù hợp trên từng OS.
- [ ] Hàng đợi offline không lưu access token; các lỗi xác thực trong background sync được xử lý rõ.
- [ ] Đã kiểm tra TLS, quyền, vòng đời, tác vụ nền và đường nâng cấp trên Android/iOS mục tiêu.
- [ ] Có quy trình ứng cứu khi secret bị lộ, bao gồm rotation, đánh giá tác động và xử lý lịch sử/artifact.

## 14. Câu hỏi vận dụng

**Câu 1.** Một đội viết `BuildConfig.ADMIN_API_KEY` trên Android nhưng đọc giá trị từ secret manager của CI khi build. Giá trị này có còn là secret khi app đến tay người dùng không? Vì sao?

**Câu 2.** Trong Xcode, một tệp `Release.xcconfig` không theo dõi Git chứa `DATABASE_PASSWORD`, sau đó Xcode xuất giá trị đó vào Info.plist. Tại sao cấu hình này vẫn không an toàn? Nên thay bằng luồng nào?

**Câu 3.** Dự án Flutter dùng `--dart-define=PAYMENT_SECRET=...`, React Native dùng tệp `.env.production` và CI không in ra log. Việc không commit các tệp đã đảm bảo secret không bị lộ chưa?

**Câu 4.** Sau khi xóa token production khỏi nhánh hiện tại và thêm `.gitignore`, token vẫn còn trong commit cũ. Đâu là các bước ưu tiên và tại sao viết lại lịch sử không đủ?

**Câu 5.** Một ứng dụng có lưu token trong iOS Keychain hoặc cơ chế dựa trên Android Keystore nhưng vẫn bị lỗi đăng nhập khi worker chạy nền. Vì sao chọn nơi lưu an toàn chưa đủ? Cần xử lý thêm những trạng thái nào?

**Câu 6.** Với job CI `test-pull-request` và `release-production`, job nào cần token upload lên cửa hàng? Hậu quả của việc cấp cùng quyền production cho cả hai là gì?

### Gợi ý tự đối chiếu

1. Không. Giá trị được biên dịch vào APK/AAB, có thể trích xuất; môi trường CI chỉ bảo vệ giai đoạn **trước khi đóng gói**.
2. Mật khẩu được xuất vào gói ứng dụng dù tệp gốc không commit. Cần để credential database trên backend; client chỉ dùng API đã xác thực/ủy quyền.
3. Chưa. Nếu chuỗi xuất hiện trong app bundle, người dùng có thể đọc được. Đưa secret đặc quyền về backend, giữ trong secret manager và dùng client credential giới hạn khi cần.
4. Thu hồi/rotation token, đánh giá phạm vi lộ, sửa đường cấp phát rồi phối hợp xử lý lịch sử, cache và artifact. Các bản sao và gói đã phát hành có thể giữ token dù lịch sử nguồn thay đổi.
5. Token có thể hết hạn, bị thu hồi, không sẵn có theo trạng thái khóa thiết bị hoặc giới hạn runtime OS. Worker cần trạng thái chờ xác thực, retry có giới hạn, lưu queue bền vững và không giả định chạy đúng giờ.
6. Chỉ job release đủ điều kiện cần token upload và thông tin ký. Cấp cho job PR làm tăng bề mặt rủi ro nếu code không tin cậy được thực thi trong pipeline.

## 15. Tài liệu tham khảo

- [Android Developers — Configure your build](https://developer.android.com/build)
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing)
- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [Apple Developer — Xcode build configuration files](https://developer.apple.com/documentation/xcode/adding-a-build-configuration-file-to-your-project)
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services)
- [Flutter — Build flavors](https://docs.flutter.dev/deployment/flavors)
- [Expo — Environment variables](https://docs.expo.dev/guides/environment-variables/)
- [OWASP — Mobile Application Security](https://mas.owasp.org/)
- [IETF — OAuth 2.0 for Native Apps (RFC 8252)](https://www.rfc-editor.org/rfc/rfc8252)

Khi triển khai, cần đối chiếu phiên bản Gradle, SDK, Xcode, dịch vụ CI và chính sách cửa hàng hiện hành. Tên biến, đường dẫn và hostname trong ví dụ chỉ để giải thích quy trình; chúng không phải thông số của một hệ thống production cụ thể.

**Kết luận:** biến môi trường giúp tách cấu hình khỏi mã nguồn và kiểm soát việc cấp phát lúc build, nhưng **không giữ an toàn một bí mật đã đóng vào ứng dụng mobile**. Cách tiếp cận đúng là đưa cấu hình công khai vào client, giữ khóa ký trong môi trường phát hành được bảo vệ, để credential dịch vụ ở backend và quản lý token người dùng theo vòng đời trên thiết bị. Cần kiểm tra toàn bộ chuỗi mã nguồn → CI → artifact → runtime để phát hiện và ngăn rò rỉ.
