# Hiểu giới hạn của obfuscation, root detection và jailbreak detection

> **Chương:** Bảo mật ứng dụng  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền; cân nhắc đa nền tảng theo rủi ro.  
> **Phạm vi bài:** Hiểu điều gì mà obfuscation, phát hiện root và phát hiện jailbreak **làm được và không làm được**; đặt chúng trong mô hình phòng vệ nhiều lớp, thay vì xem chúng là chứng nhận an toàn tuyệt đối. Mã, số liệu và kịch bản bên dưới là **ví dụ giáo dục**; không phải kết quả triển khai/kiểm thử thực tế của dự án.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một APK/AAB hoặc ứng dụng iOS đã cài **không thể được xem là môi trường đáng tin tuyệt đối**.
2. Phân biệt **obfuscation, code shrinking, optimization, anti-tamper, root detection, jailbreak detection, device/app attestation, server-side authorization**.
3. Nhận diện đúng asset, tác nhân, giả định tin cậy, attack surface và các giới hạn của kiểm tra tự thân trong client.
4. Nêu vì sao obfuscation chỉ làm tăng chi phí phân tích, **không mã hóa thuật toán, không bảo vệ secret hardcode và không thay cryptography**.
5. Sử dụng R8 ở mức khái niệm và cấu hình Android Gradle một cách có kiểm soát; hiểu keep rules, reflection, stack trace mapping và khả năng gây lỗi khi tối ưu.
6. Hiểu sự khác nhau giữa app iOS được compile/strip symbol với tính bí mật của mã trong binary.
7. Phân biệt tín hiệu root/jailbreak với chứng cứ ứng dụng đã bị sửa, tài khoản bị chiếm hoặc dữ liệu đã bị đánh cắp.
8. Hiểu **false positive, false negative**, độ biến động của hệ điều hành và tác động lên thiết bị hợp lệ, accessibility và người dùng nội bộ.
9. Đặt kiểm tra môi trường thiết bị vào đúng **thời điểm**, vòng đời và mức rủi ro của thao tác; thiết kế trạng thái `UNKNOWN` thay vì gộp thành `SAFE`.
10. Mô tả cách Android **Play Integrity API** và Apple **App Attest** giúp máy chủ đánh giá tính hợp lệ của app/device thông qua bằng chứng có thể kiểm chứng; nêu rõ giới hạn của cả hai.
11. Thiết kế server-side verification gắn với request cụ thể, nonce/request hash, freshness, chống replay và kiểm soát quyền độc lập.
12. Áp dụng chính sách phù hợp đối với các loại trạng thái `TRUSTED/DEGRADED/UNKNOWN/HIGH_RISK`, không “cấm máy root” một cách thiếu căn cứ.
13. Bảo vệ session, token, dữ liệu ngoại tuyến và local drafts mà không gửi dư thừa thông tin nhạy cảm lên hệ thống phát hiện root.
14. Viết logic Kotlin/Swift và kiểm thử risk policy **không thể cho phép giao dịch chỉ vì thiết bị báo không root**.
15. Lập ma trận QA cho clean device, emulator, custom ROM, modified OS, false positives, offline và mất dịch vụ attestation.
16. Giải bài thực hành có dữ liệu, tính tỉ lệ cảnh báo, quyết định server action và giải thích điều kiện phát hành.

## 1. Tình huống: ứng dụng nhanh và đã obfuscate nhưng vẫn bị lạm dụng

Ứng dụng giả định **Phiếu hiện trường** phục vụ kỹ thuật viên. Nó hỗ trợ đăng nhập, xem phiếu, chụp ảnh biên bản, lưu draft offline và gửi kết quả về backend khi có mạng.

Nhóm phát triển đã:
- Bật R8 minification trên Android.
- Viết `isRooted()` trên Android và `isJailbroken()` trên iOS; nếu trả `false`, app ghi `deviceSecure=true`.
- Kiểm tra quyền gửi phiếu trong UI, rồi tin rằng server có thể chấp thuận yêu cầu nếu client gửi `"deviceSecure": true`.
- Ghi token API trong cấu hình binary để giảm công việc lấy token khi khởi động.

Bốn lỗi tư duy:
1. **R8 không giấu được secret mà chính app phải sử dụng.**
2. **Một Boolean tự khai từ client có thể bị làm sai lệch** trên môi trường mà attacker kiểm soát.
3. **Không root/jailbreak được phát hiện ≠ không bị can thiệp**; ngược lại có root/jailbreak ≠ kẻ tấn công đã chiếm tài khoản.
4. **Backend không được giao quyết định authorization cho UI/client**, dù có một verdict integrity hợp lệ.

Cách giải là **threat modeling và defense in depth**: người dùng vẫn có thể làm việc hợp lệ, còn server xác thực/ủy quyền độc lập, kiểm soát replay, scope tài khoản, thay đổi dữ liệu và theo dõi bất thường.

## 2. Ba lớp kiểm soát thường bị nhầm

| Kỹ thuật | Câu hỏi nó cố trả lời | Giá trị | Giới hạn |
|---|---|---|---|
| **Obfuscation/minification** | Mã có khó đọc/chỉnh sửa hơn không? | Tăng công sức phân tích, có thể giảm size | Người kiểm soát binary vẫn quan sát được dữ liệu/chương trình chạy |
| **Root/jailbreak detection** | Có dấu hiệu môi trường OS bị thay đổi không? | Một tín hiệu rủi ro, điều chỉnh UX/policy | Heuristic sai được; không chứng minh app/tài khoản an toàn hay bị hại |
| **Attestation (Play Integrity/App Attest)** | Bên độc lập có xác nhận các thuộc tính app/device/key không? | Giúp server nhận **bằng chứng xác minh được** | Không phủ mọi attack, không thay authentication/authorization |

Các kỹ thuật này **có thể bổ sung nhau**. Không được hiểu là mỗi cái cao hơn tự động thay thế mọi cái thấp hơn.

## 3. Bắt đầu từ tài sản cần bảo vệ, không từ tên công cụ

| Asset | Rủi ro cụ thể | Kiểm soát chính |
|---|---|---|
| Access/refresh token | Đọc trộm, dùng lại token | TLS, short-lived/scope, rotation, secure OS storage, server session binding |
| Nội dung phiếu, ảnh, vị trí | Rò dữ liệu sai account, ảnh nhạy cảm bị thu thập | Backend authz, local isolation, encryption/storage policy, retention |
| Lệnh hoàn tất phiếu | Gửi giả, replay, duplicate mutation | Server verification, idempotency key, resource authorization, version conflict |
| Giao dịch giá trị cao | Fraud hoặc app bị sửa | Risk signals, verified attestation, step-up auth, quotas |
| Mô hình ML/thuật toán thương mại | Reverse engineering/trích xuất model | Giảm dữ liệu đặt trên client, remote decisions khi phù hợp, obfuscation phụ trợ |
| Outbox offline | Mất draft, gửi hai lần khi mạng trở lại | Atomic transactions, durable opId, receipt reconciliation |
| Chính sách kiểm quyền | Bypass client condition | **Server enforcement** thay vì chỉ if/else trong UI |
| Dữ liệu telemetry | Lộ chi tiết thiết bị, thông tin người dùng | Minimization, pseudonymous IDs, retention, access controls |

Một kiểm soát chỉ có ý nghĩa khi ta biết **asset, hành vi cần ngăn, đối thủ và nơi được phép tin cậy**. Root detection không phải đáp án chung cho mọi asset.

## 4. Mô hình tác nhân và mức năng lực

Phân chia để chọn biện pháp tương xứng:

| Tác nhân | Khả năng giả định | Không nên giả định |
|---|---|---|
| Người dùng hợp lệ trên máy chuẩn | Sử dụng app, có quyền trên tài khoản mình | Luôn không mắc lỗi/phishing |
| Người dùng hợp lệ trên máy custom ROM/jailbroken | Có thể dùng môi trường tùy biến vì lý do cá nhân/nghiên cứu | Là fraudster chỉ vì OS bị sửa |
| App khác trên máy | Có thể xin quyền, chồng overlay/screen recording theo khả năng OS | Luôn truy cập được sandbox của app khác |
| Người phân tích binary | Có file phát hành, công cụ disassembly/static analysis | Không đọc được mã vì tên lớp bị đổi |
| Người có quyền kiểm soát OS/hooking | Có thể quan sát/sửa execution của client | Một root check self-report luôn trung thực |
| Kẻ có tài khoản/token bị chiếm | Gửi request qua client giả hoặc trực tiếp | Device integrity thay được user auth |
| Nội gián/CI compromise | Có thể tiếp cận signing secrets/source/mapping | Obfuscation bảo vệ được build pipeline |

**Mức nguy cơ khác nhau**: game chống gian lận, ngân hàng, ứng dụng lưu nháp kỹ thuật viên và app đọc báo không nên áp cùng một hành động đối với máy root.

## 5. Ranh giới tin cậy: thiết bị người dùng không phải máy chủ

~~~mermaid
flowchart LR
    U["Người dùng và ứng dụng Android/iOS"] --> C["Client: dữ liệu & kiểm tra môi trường"]
    C -->|"TLS + credentials + request"| G["API Gateway"]
    G --> S["Server: xác thực + ủy quyền + business invariants"]
    S --> D["DB / audit / idempotency ledger"]
    C -. "Integrity token/attestation" .-> V["Nguồn xác nhận bên thứ ba"]
    V -. "Kết quả được server kiểm chứng" .-> S
    S --> R["Allow / Step-up / Restrict / Deny"]
~~~

- **Client:** hữu ích để hiển thị cảnh báo, giảm thiểu rủi ro cục bộ, thu tín hiệu; nhưng không được tự cấp quyền đọc dữ liệu A cho tài khoản B.
- **Server:** kiểm session, vai trò, chủ sở hữu tài nguyên, revision, hạn mức, fraud policy và receipt.
- **Attestation verifier:** giúp server tin hơn một số thuộc tính của app/device/request; **không thay user identity**.
- **Local durable data:** bảo vệ qua OS storage và encryption policy, nhưng người có toàn quyền thiết bị có thể truy cập được plaintext tại thời điểm app cần dùng.

**Nếu server tin `clientSaysRooted=false` để cho phép giao dịch thì cơ chế đó có thể bị bỏ qua bằng client khác**, dù bản phát hành chính thức đã obfuscate.

## 6. Đặt threat-specific defense-in-depth đúng vị trí

Các lớp thường bổ sung nhau:

1. **Build & supply-chain:** kiểm dependency, signing keys, SBOM, CI quyền tối thiểu, release artifacts.
2. **Client hardening:** R8/symbol stripping, code integrity checks/anti-tamper, root/jailbreak signals *nếu threat model cần*.
3. **Platform protection:** app sandbox, OS keystore/keychain, hardware-backed keys, managed entitlements.
4. **Attestation:** Play Integrity và App Attest khi hỗ trợ, verify tại server với challenge và request binding.
5. **Transport/auth:** HTTPS/TLS, short-lived tokens, refresh rotation, MFA/step-up phù hợp.
6. **Backend business logic:** resource owner checks, anti-replay/idempotency, rate limits, conflict handling.
7. **Detection/response:** anomalous activity, logs không PII, revocation, fraud review và rollback policy.

OWASP MASVS-RESILIENCE mô tả obfuscation/anti-debug/anti-tamper như **biện pháp tăng sức chống chịu theo mối đe dọa**, không tự xem sự thiếu vắng chúng là một lỗ hổng và không cho phép thay các lớp bảo mật khác. Đọc: [OWASP MASVS-RESILIENCE](https://mas.owasp.org/MASVS/11-MASVS-RESILIENCE/).

## 7. Obfuscation thực chất là gì?

**Obfuscation** là làm biểu diễn phần mềm khó đọc/phân tích hơn mà vẫn giữ hành vi chức năng. Các kỹ thuật có thể gồm:

- Rút ngắn/đổi tên identifier (`PaymentHandler` thành `a`), loại bỏ metadata không cần.
- Thay đổi cấu trúc luồng điều khiển hoặc bố trí class/method.
- String/constant transformation ở mức một số công cụ thương mại; có chi phí chạy và cần kiểm thử.
- Symbol stripping cho binary native; giảm tên hàm/debug symbols được phát hành.
- Packaging resource/data model phù hợp nhằm giảm thông tin thừa.

**Code shrinking** (loại dead code), **optimization** (inlining, class merging, cải tiến runtime) và **obfuscation** (minify identifier) là **ba chức năng khác nhau** dù Android R8 thường thực hiện cùng pipeline.

Obfuscation có thể tăng thời gian phân tích **nhưng không làm secret trở nên bí mật theo nghĩa mã hóa**; dữ liệu phải được chương trình sử dụng, do đó có thể xuất hiện trong binary/memory/traffic tùy threat model.

## 8. Android R8: cấu hình ở release, không dùng để thay kiểm quyền

Ví dụ Gradle Kotlin DSL tối giản; các tên plugin, `proguardFiles` và file rules cần khớp Android Gradle Plugin mà dự án dùng:

~~~kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }
}
~~~

`isMinifyEnabled` bật shrink/optimization/identifier obfuscation qua R8 theo cấu hình; `isShrinkResources` điều khiển resource shrinking có điều kiện. **Không lấy việc bật hai cờ làm chứng cứ API, dữ liệu hoặc key an toàn.**

Tài liệu R8: [About keep rules](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview), [Adopt optimizations incrementally](https://developer.android.com/topic/performance/app-optimization/adopt-optimizations-incrementally).

### Phải kiểm chính release variant

- Debug có thể PASS nhưng release R8 làm hỏng reflection/serialization/SDK callback.
- Build size/startup thay đổi, nhưng số đo hiệu năng phải theo đúng release-like build, device tier và baseline.
- Không tắt toàn bộ optimization để sửa một reflection lỗi; thêm keep rules **hẹp nhất cần thiết**, kiểm cấu trúc/mapping.
- Signing/key store, build environment variables và CI logs vẫn phải an toàn độc lập với R8.

## 9. R8 keep rules: đúng mức, không giữ mọi class “cho chắc”

Một thư viện dùng reflection để tạo class theo tên có thể cần giữ constructor hoặc tên trường cụ thể. Ví dụ minh họa:

~~~proguard
# Ví dụ giả định: thư viện phản chiếu constructor của một DTO.
# Cần xác minh cú pháp/kiểu truy cập theo library thực tế.
-keepclassmembers class com.example.mobile.dto.RemoteDto {
    public <init>();
}

# Không dùng rộng như thế này nếu không bắt buộc:
# -keep class com.example.mobile.** { *; }
~~~

**Keep rule quá rộng** khiến code optimization/minification kém hiệu quả, APK lớn hơn hoặc startup chậm hơn. Với kotlinx.serialization/Moshi/Gson/DI framework khác nhau, rules phải theo đúng cơ chế library và cấu hình được hỗ trợ; không copy một ví dụ rồi áp đại trà.

### Sự cố thực tế khi bật obfuscation

| Biểu hiện | Nguyên nhân khả dĩ | Cách chẩn đoán đúng |
|---|---|---|
| JSON parse lỗi chỉ trên release | Field/class metadata bị thay | Compare serialized contract, update serializer/keep |
| Reflection `ClassNotFoundException` | Tên class không được giữ theo yêu cầu | Narrow keep, test release |
| SDK callback không tới | Entry point bị loại vì R8 không thấy indirect use | SDK consumer ProGuard rules |
| Stacktrace toàn `a.b.c` | Mapping chưa được dùng giải mã | Upload mapping đúng build |
| App tăng size sau keep all | R8 không shrink hiệu quả | Keep Rule Analyzer, narrow exceptions |
| App crash sau update | Binary/mapping/version mismatch | Artifact SHA/version code mapping |

**Đừng đưa `-dontobfuscate`, `-dontshrink`, `-dontoptimize` tạm thời vào production chỉ vì dễ debug**, nếu không có quyết định có ý thức và giải pháp tương đương.

## 10. Mapping và dSYM: chẩn đoán sự cố là một phần của bảo mật

R8 sinh **mapping file** để deobfuscate stack traces đúng build. iOS có dSYM/symbolication của native code. Cần:

- Lưu mapping/dSYM theo **build ID/SHA, app version, platform và release channel**.
- Upload vào crash reporting có quyền truy cập phù hợp.
- Giữ retention đủ phục vụ production incidents nhưng không phát tán mapping công khai.
- Không ghi raw source paths, credentials, user data vào crash/event logs.
- Không dùng mapping của RC-02 cho production RC-03 rồi kết luận nhầm hot function.

**Obfuscation làm việc reverse engineering khó hơn một phần cũng làm debug khó hơn**; mapping/symbolication là chi phí vận hành phải chuẩn bị. Mapping không phải “master secret” thay signing key, nhưng nó là dữ liệu nội bộ nhạy cảm về cấu trúc mã nên quản lý truy cập.

## 11. iOS: compile, strip symbols và obfuscation không tương đương

iOS app thường được compile thành mã máy; Swift/Objective-C metadata, symbol names, selector strings, resources hoặc error messages vẫn có thể tiết lộ cấu trúc. Strip symbol có thể giảm metadata debug trong binary phân phối, **nhưng**:

- Không làm logic không thể bị quan sát hoặc phân tích động.
- Không bảo vệ `API_KEY` hardcoded.
- Không thay quyền truy cập Keychain, Secure Enclave hoặc xác thực server.
- Reflection, Objective-C runtime/Swift interop và dynamic linking có thể khiến tool obfuscation làm hỏng app.
- Cần giữ dSYM/symbols phục vụ crash diagnosis theo đúng build.

Không mặc định các công cụ obfuscate JVM/Kotlin cũng hoạt động với Swift/Obj-C native. Chọn công cụ iOS theo nhu cầu, support matrix, license, chất lượng và **thực nghiệm release build**.

## 12. Khi nào obfuscation có ích — và khi nào không?

| Mục tiêu | Có thể giúp | Không giải quyết |
|---|---|---|
| Ngăn phân tích mã tự động đơn giản | Làm tên/luồng code ít rõ hơn | Không ngăn disassembly/dynamic tracing |
| Bảo vệ công thức/thuật toán thương mại | Tăng chi phí đọc mã | Không bảo mật thuật toán chạy hoàn toàn trên máy đối phương |
| Chống sửa app casual | Tăng công sửa binary | Không ngăn người kiểm soát execution/hooking |
| Giảm size và cải thiện startup Android | R8 shrink/opt có thể giúp | Không đảm bảo mọi app nhanh hơn |
| Giảm lộ dữ liệu nhạy cảm | Không nên xem là kiểm soát chính | Secret hardcoded vẫn có thể bị lộ |
| Ngăn gọi API giả | Không | Server authz, app attestation, rate limit |
| Chống replay | Không | Request nonce, freshness, idempotency |
| Ngăn đọc cache A từ account B | Không | Isolation, authorization, encryption |

**Điều kiện dừng:** Nếu rủi ro là server cấp nội dung riêng tư dựa vào một Boolean trong binary, cần sửa mô hình tin cậy; không thêm nhiều vòng obfuscation để che lỗ hổng authorization.

## 13. Secret trong binary: giới hạn cơ bản của bảo vệ client

Giả sử app chứa:

~~~kotlin
// PHẢN VÍ DỤ: Không đưa khóa bí mật backend vào app.
object InternalConfig {
    const val MASTER_API_SECRET = "example-not-a-real-secret"
}
~~~

R8 có thể đổi tên `InternalConfig` hoặc loại code không dùng, nhưng **nếu ứng dụng cần chuỗi này để ký request, attacker kiểm soát app có thể quan sát quá trình sử dụng**. iOS Swift binary hay JavaScript bundle trong app đa nền tảng cũng gặp vấn đề tương tự.

**Phân biệt:**
- Public API key chỉ định dự án/SDK với restrictions là khác **server secret**; không coi mọi key trong client là credential bí mật nhưng vẫn áp restrictions và quota.
- Secret thực sự như HMAC signing key, private backend credential và signing credentials phải nằm server/CI secret manager có quyền tối thiểu.
- Access token được cấp theo user/session có thời hạn và scope; lưu tại OS secure storage, không hardcode, không log.
- TLS đảm bảo bảo vệ kênh và xác minh server khi triển khai đúng; **không ngăn attacker điều khiển chính client đã được cấp dữ liệu**.

Khi giá trị phải chạy bên trong client, hãy giả thiết người sở hữu thiết bị đủ năng lực có thể quan sát nó; giảm giá trị/rủi ro của credential hơn là cố giấu vĩnh viễn.

## 14. Phân tích root trên Android: trạng thái hệ điều hành và lợi ích chính đáng

**Root** thường chỉ trạng thái có đặc quyền cao trong Android user space/hệ thống, nhưng không phải mọi thiết bị có cùng cơ chế bootloader, ROM, update, OEM hoặc hình thức quản lý.

Các lý do hợp lệ khiến thiết bị khác cấu hình gốc:
- Người dùng phát triển/testing, nghiên cứu bảo mật trên máy của chính họ.
- Thiết bị dùng custom ROM/privacy-oriented distributions.
- Thiết bị doanh nghiệp với phần mềm quản lý/kiểm soát đặc thù.
- Emulator và automated test farm.
- Người dùng khắc phục lỗi hoặc kéo dài vòng đời thiết bị.

**Root có thể tăng rủi ro** bảo mật OS/app sandbox, nhưng **không tự xác nhận gian lận**. Mức độ rủi ro tùy asset: app gửi tiền hoặc xem tài liệu riêng tư có yêu cầu khác app đọc kiến thức công khai.

Không gọi “root detected = account compromised”; cũng không gọi “root not detected = device guaranteed safe”.

## 15. Những dấu hiệu root detection thường quan sát

Heuristic thường xem:
- OS/build properties hoặc boot state thay đổi so cấu hình phân phối mong đợi.
- Dấu hiệu binary/đường dẫn liên quan quyền đặc biệt có sẵn trong môi trường.
- Khả năng thực thi hành vi đòi quyền hệ thống khác app bình thường.
- Dấu hiệu hooking/runtime instrumentation hoặc hệ thống bảo vệ bị sửa.
- Kiểm tra permission/SELinux/system partition mang tính tương đối.
- Tín hiệu attestation nền tảng qua API được bên thứ ba xác minh.

**Không áp dụng một danh sách file/đường dẫn thành “root detector chuẩn” cho mọi Android**. Máy dùng custom ROM có thể có dấu hiệu nhưng vẫn được chủ thiết bị sử dụng hợp lệ; phương pháp đổi sang môi trường khác cũng thay đổi kết quả. Từ phía client, các giá trị trả về có thể bị can thiệp.

Trong bài này không hướng dẫn bypass hoặc che dấu root detector; trọng tâm là **thiết kế mô hình tin cậy và chính sách phòng thủ**.

## 16. False positive và false negative không thể loại bằng một hàm Boolean

| Kết quả detection | Trạng thái thực | Hậu quả |
|---|---|---|
| `SUSPECTED` | Môi trường thực có rủi ro cao | Tín hiệu hữu ích để đánh giá |
| `SUSPECTED` | Người dùng hợp lệ trên custom ROM/device test | **False positive**: khóa oan, UX/support |
| `NO_SIGNAL` | Thiết bị không có rủi ro đã biết | Không có dấu hiệu ở thời điểm đo |
| `NO_SIGNAL` | App đã bị sửa, nhưng tín hiệu bị che/không quan sát được | **False negative**: tự tin giả |
| `UNKNOWN` | Không đủ data/hết thời gian/không hỗ trợ | **Không được gộp thành `NO_SIGNAL`** |

Nếu thiết kế API:

~~~kotlin
enum class LocalEnvironmentSignal {
    NO_OBVIOUS_SIGNAL,
    SUSPECTED_MODIFICATION,
    UNAVAILABLE
}
~~~

Tên `NO_OBVIOUS_SIGNAL` tránh khẳng định “SAFE”. Với detection heuristic dựa client, **độ tin cậy của kết quả phụ thuộc threat model và khả năng attacker**. Không nên gắn nhãn “100% accuracy” nếu không có phép đo có ground truth.

## 17. Thời điểm kiểm và race do vòng đời Android

Một thiết bị/app có thể thay trạng thái trong quá trình:
- Khởi động app, Activity recreation, process death/relaunch.
- Đổi account, cấp/rút permission, cài app khác.
- Mạng chuyển Wi-Fi/cellular, mất mạng khi gọi Play Integrity.
- Bật tính năng accessibility/overlay hợp lệ.
- Cập nhật OS, Play services, Google Play app.
- App được debug trong môi trường QA nội bộ.

**Không chỉ kiểm một lần khi splash và lưu `isSecure=true` trọn đời**. Nhưng cũng **không** chạy root scan nặng trên mọi frame/touch hoặc poll mỗi vài giây, gây pin/UX và mở rộng data collection.

Với hành động rủi ro cao, server có thể yêu cầu **bằng chứng mới gắn request**, còn UI cần hiển thị rõ đang xác minh, timeout và đường hỗ trợ. Việc lấy verdict trên thiết bị bị can thiệp vẫn cần được xem là một phần assessment, không thay authorization.

## 18. Jailbreak trên iOS: khái niệm tương tự nhưng không đồng nhất

**Jailbreak** thường nói tới việc thay đổi cơ chế hạn chế của iOS nhằm đạt khả năng ngoài policy tiêu chuẩn của Apple. Những thay đổi có thể tác động sandbox, code signing, filesystem protections hoặc khả năng instrumentation theo loại jailbreak.

Các heuristic iOS thường tìm dấu hiệu về:
- Những khả năng API/file access không nên có trong sandbox bình thường.
- Runtime metadata/loading không nhất quán với bản app phát hành.
- Dấu hiệu hệ thống/app bị sửa đổi hoặc hooking trong môi trường đang chạy.
- Sự khác biệt với trạng thái được thiết bị/OS/platform attestation hỗ trợ.

**Không có một public iOS API chuẩn duy nhất trả `isJailbroken` với độ tin cậy tuyệt đối.** Bất kỳ hàm local nào chỉ trả kết quả trong điều kiện quan sát hiện tại và có thể sai. Trên simulator và developer builds, app có điều kiện đặc biệt không giống App Store production.

## 19. Vì sao jailbreak detection khó dùng làm cổng bảo mật duy nhất?

1. **App tự kiểm app:** một instance đã bị sửa có thể trả kết quả giả cho hàm detection.
2. **Thiết bị không đồng nhất:** iOS version, model, app extensions, enterprise configurations có API/cấu hình khác.
3. **Kết quả phụ thuộc trạng thái:** một hệ thống có thể không bộc lộ tín hiệu tại thời điểm kiểm.
4. **Developer/QA workflows:** simulator, jailbreak lab, device nghiên cứu tạo false positives nếu chính sách quá thô.
5. **Privacy/accessibility:** chặn người dùng hợp lệ chỉ vì hệ thống có một ứng dụng hỗ trợ/trợ năng sẽ gây hậu quả không cần thiết.
6. **Server vẫn cần quyền:** một app hợp lệ trên máy sạch vẫn có thể dùng token trộm, credential stuffing, replay hoặc API privilege flaw.

Apple nói rõ App Attest **không thể kết luận dứt khoát rằng OS đã bị chiếm quyền**, và khuyên dùng nhiều tín hiệu cho đánh giá fraud risk. [Apple DeviceCheck](https://developer.apple.com/documentation/DeviceCheck). Không diễn giải App Attest thành “Apple xác nhận iPhone chắc chắn chưa jailbreak”.

## 20. Không đồng nhất jailbreak/root với việc dùng debugger, proxy hoặc accessibility

Có nhiều công cụ hợp lệ:
- Accessibility service, screen reader, voice control, switch access.
- VPN/doanh nghiệp kiểm TLS đúng cấu hình, network debugging trong test.
- DevTools, simulator, UI tests, MDM/compliance monitoring.
- Screen recording theo quyền người dùng; đôi khi được dùng cho hỗ trợ kỹ thuật.
- Local developer devices để kiểm regression/camera/network.

**Chặn mọi máy có proxy, VPN, overlay hoặc debugger** có thể làm khó người dùng hợp lệ mà chưa ngăn kẻ tấn công có khả năng tùy chỉnh môi trường. Chọn signal phù hợp asset/risk và tham chiếu OS chính thức. Phải phân biệt **môi trường QA** đã được xác thực với **production** để không có debug bypass secret trong bản phát hành.

### Một lỗi chính sách dễ xảy ra

~~~text
if (isRooted() || isJailbroken() || hasVpn()) {
    blockAllUsersForever()
}
~~~

Đây là **phản ví dụ**: không phân biệt khả năng giao dịch, lý do người dùng dùng custom ROM/VPN, độ chắc của tín hiệu, quyền pháp lý, accessibility và khả năng hỗ trợ. Hãy đánh giá rủi ro theo **hành động**, server evidence và lựa chọn phục hồi có kiểm soát.

## 21. Hooking, debugging và tampering nằm ở tầng khác

| Thuật ngữ | Cốt lõi | Ví dụ tác động hợp lý để phòng vệ |
|---|---|---|
| **Static reverse engineering** | Phân tích binary không chạy | Lộ thuật toán/endpoint/chuỗi |
| **Runtime instrumentation** | Quan sát hành vi khi app thực thi | Thấy token/dữ liệu tại điểm ứng dụng dùng |
| **Hooking** | Can thiệp call path/return value | Client Boolean bị báo sai |
| **Repackaging/tampering** | Binary bị thay rồi phân phối | UI quảng cáo, policy bị thay |
| **Debugging** | Quan sát chương trình trong session | Có thể hợp lệ trong QA |
| **Replay** | Gửi lại request hợp lệ cũ | Duplicate business action |
| **API impersonation** | Gửi requests không qua UI chính thức | Client-only checks vô dụng |

**Không phải mọi hành vi instrumentation đều có ác ý**. Pentest, accessibility, crash diagnostics và nghiên cứu bảo mật có thể cần quan sát execution. Chính sách phải bảo vệ asset mà không tạo khó khăn tùy tiện cho nghiên cứu/QA có thẩm quyền.

## 22. Một root/jailbreak signal nên dẫn tới hành động gì?

Đề xuất ma trận theo **rủi ro nghiệp vụ**:

| Ngữ cảnh | `NO_OBVIOUS_SIGNAL` | `SUSPECTED` | `UNKNOWN` |
|---|---|---|---|
| Đọc nội dung công khai | Cho phép theo điều khoản thường | Có thể cho phép + cảnh báo tùy threat model | Cho phép |
| Xem phiếu riêng tư | **Server authz** trước mọi kết quả | Server authz; giảm cached secrets/step-up nếu cần | Server authz; có thể yêu cầu thêm tín hiệu |
| Sửa draft offline | Cho phép local save theo user session | Giữ dữ liệu bền vững, cảnh báo và kiểm sync sau | Không xóa draft |
| Xuất dữ liệu nhạy cảm hàng loạt | Server authz + hạn mức | Step-up/review/deny theo policy | Step-up hoặc chờ attestation mới |
| Thanh toán/đổi thông tin bảo mật | Authn/authz mạnh + request integrity khi hỗ trợ | Giữ xác minh phía server, step-up/restrict | Chờ kết quả hợp lệ hoặc đường thay thế |
| Login/khôi phục tài khoản | Risk-based authentication | Cơ chế hỗ trợ, không rò thông tin account | Không tự khóa vĩnh viễn |

**Không cho phép `NO_OBVIOUS_SIGNAL` tự cấp quyền**; hành động nhạy cảm vẫn kiểm account/resource trên backend. Không hủy draft người dùng vì thiết bị có tín hiệu nghi ngờ; điều đó tạo mất dữ liệu mà chưa chắc tăng an toàn.

## 23. UX khi có rủi ro thiết bị: chính xác, không kết tội

Thông điệp tốt:
> “Thiết bị hiện không đáp ứng một số yêu cầu bảo vệ cho tác vụ này. Bạn có thể lưu bản nháp trên thiết bị và thử xác minh lại khi kết nối ổn định, hoặc liên hệ hỗ trợ.”

Thông điệp tệ:
> “Thiết bị của bạn đã bị hack. Tài khoản đang bị đánh cắp.”

Nguyên tắc:
- Không khẳng định đã có xâm nhập khi chỉ có heuristic.
- Giải thích **tác vụ nào bị giới hạn, dữ liệu nào còn giữ, người dùng làm gì tiếp**.
- Có localization, VoiceOver/TalkBack, hỗ trợ khách hàng và cơ chế xem xét false positive.
- Không buộc người dùng xóa tất cả dữ liệu, đổi thiết bị hay chuyển tiền mà không có cơ sở.
- Không hiển thị chi tiết toàn bộ logic detector có thể gây lộ thông tin chống lạm dụng, nhưng vẫn minh bạch về chính sách và quyền khiếu nại.

## 24. Play Integrity API: nên hiểu vai trò như thế nào?

Google Play Integrity API giúp app lấy integrity token; backend **giải mã/xác minh verdict theo quy trình nền tảng** và đánh giá các thuộc tính theo chính sách: app integrity, device integrity, account-related hoặc environment signals khi có.

Quan trọng:
- App **không tự cấp verdict tin cậy** bằng việc parse một chuỗi tự trả về và ghi `secure=true`.
- Server phải kiểm request details, package/app identity, thời gian, request hash/nonce thích hợp, session/resource và policy.
- Verdict là **tín hiệu rủi ro có xác suất/điều kiện**, không là xác nhận toàn bộ runtime sạch.
- Play Integrity có lựa chọn **standard** và **classic** theo latency/khả năng, cách request binding khác nhau; không thể mô tả tất cả verdict bằng cùng một Boolean.
- Môi trường ngoài Google Play, Android distribution khác, emulator, thiết bị cũ/không chứng nhận có thể nhận verdict khác hoặc không dùng được; cần chính sách tương thích và `UNKNOWN`.
- Các chi tiết/labels có thể đổi theo Play services, Android version, policy Google Play Console; theo docs hiện hành.

Nguồn: [Google Play Integrity overview](https://developer.android.com/google/play/integrity/overview), [Integrity verdicts](https://developer.android.com/google/play/integrity/verdicts).

## 25. Play Integrity verdict: phân biệt “không đạt” và “không có kết quả”

Các field/hạng mục thường gặp (một số là tùy chọn và điều kiện phân phối):

| Nhóm | Ví dụ | Không được suy |
|---|---|---|
| `appIntegrity` | `PLAY_RECOGNIZED`, `UNRECOGNIZED_VERSION`, `UNEVALUATED` | `PLAY_RECOGNIZED` tự cấp user access |
| `deviceIntegrity` | `MEETS_BASIC_INTEGRITY`, `MEETS_DEVICE_INTEGRITY`, `MEETS_STRONG_INTEGRITY` tùy khả năng/chính sách | `MEETS_STRONG_INTEGRITY` = máy không bao giờ bị khai thác |
| `accountDetails` | Licensing/related context khi có | Có license = được xem phiếu người khác |
| `environmentDetails` | App access risk/Play Protect khi được bật và hỗ trợ | Overlay/other apps = malware chắc chắn |
| `requestDetails` | Request hash/nonce và thông tin request | Token tự động chống replay nếu server không kiểm binding |
| Trống/không hợp lệ | Không có label, `UNEVALUATED`, timeout | `false` = chắc chắn rooted hoặc `true` = safe |

**Các nhãn không phải cấp bậc tùy ý.** Đọc semantics và điều kiện theo **Android version** và Play Integrity tài liệu hiện hành; ví dụ `MEETS_STRONG_INTEGRITY` có yêu cầu bản vá bảo mật với điều kiện được Google định nghĩa. **Không dùng `hasAnyVerdict=true` làm authorization**.

## 26. Play Integrity: server phải bind verdict vào chính hành động

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Android App
    participant G as Google Play Integrity
    participant S as Backend
    U->>A: Hoàn tất phiếu 42
    A->>S: Xin thông tin challenge/action context
    S-->>A: actionId, binding data policy
    A->>G: Standard integrity token request with requestHash
    G-->>A: integrity token
    A->>S: POST action, session, token, opId
    S->>G: Decode/verify token via supported server API
    G-->>S: Verified payload/verdict
    S->>S: Check request binding, freshness, account authz
    S->>S: Idempotency/revision/rate/risk policy
    S-->>A: Authorized receipt / step-up / deny
~~~

Với standard request, `requestHash` nên được tạo từ **biểu diễn request có thể tái tạo, chống nhập nhằng** (ví dụ canonical action, owner scope, resource, intended mutation/nonce) rồi được server tính lại; không nhúng dữ liệu nhạy cảm thô vào field này. Với classic request, nonce policy khác và cần chống replay/uniqueness theo tài liệu.

**Kiểm tra `requestHash` không thay quyền truy cập**, vì attacker vẫn có thể yêu cầu action hợp lệ ở app thật nhưng trên resource họ không sở hữu. Đồng thời phải giới hạn thời gian chấp nhận, đối chiếu app identity, expected package và commit chỉ sau authz.

## 27. Apple App Attest: xác nhận nguồn gốc khóa và app instance

Apple **App Attest** thuộc DeviceCheck framework, dùng `DCAppAttestService`. Ý tưởng:

1. App kiểm `isSupported` trên thiết bị hiện tại.
2. Với thiết bị hỗ trợ, app tạo **cryptographic key** qua hệ thống Apple.
3. Backend gửi **challenge một lần**. App gửi attestation kèm hash challenge.
4. Backend **xác minh attestation** và liên kết public key với app instance/user/device context theo policy.
5. Với các hành động nhạy cảm tiếp theo, app tạo **assertion** cho client data/request; server xác minh signature, request binding, replay/counter và session trước khi xử lý.

Apple nói rõ: **app không thể tin logic tự xác thực của chính mình nếu đã bị compromise**. Backend là nơi xác minh, không phải UI. Tham khảo: [Establishing your app's integrity](https://developer.apple.com/documentation/DeviceCheck/establishing-your-app-s-integrity), [Validating apps that connect to your server](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server).

### Khác với DeviceCheck token

| Thành phần | Công dụng | Không nên đồng nhất |
|---|---|---|
| **DeviceCheck `DCDevice`** | Token phục vụ API server và trạng thái per-device giới hạn | Không phải proof request-specific giống App Attest |
| **App Attest `DCAppAttestService`** | Tạo/attest key, ký assertions cho request | Không phải “iOS jailbreak detector” tuyệt đối |
| **iOS Keychain/Secure Enclave** | Lưu/giữ material và bảo vệ key theo khả năng thiết bị | Key không thay user authz hoặc proof of intent |
| **Client jailbreak heuristic** | Tín hiệu local về môi trường | Không thể làm server tự tin 100% |

App Attest có compatibility constraints, entitlement/App ID, environments (development/production) và hạn chế theo SDK. Nếu `isSupported=false`, **không** coi là kẻ tấn công mặc định; policy server phải định nghĩa đường thay thế hợp lý cho thiết bị được hỗ trợ theo sản phẩm.

## 28. iOS App Attest handshake và server verification

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant I as iOS App
    participant A as App Attest Service
    participant B as Backend
    U->>I: Đăng nhập/hành động nhạy cảm
    I->>B: Xin challenge một lần
    B-->>I: challenge + context
    I->>A: Generate key / attestKey với clientDataHash
    A-->>I: keyId + attestation
    I->>B: keyId + attestation + challenge reference
    B->>B: Verify Apple chain, app identity, nonce, counters/context
    B-->>I: Registered key or compatible fallback
    U->>I: Hoàn tất phiếu #42
    I->>A: generateAssertion over request clientData hash
    A-->>I: assertion
    I->>B: session + action + assertion + opId
    B->>B: Verify signed data, key association, counter, authz
    B-->>I: Receipt / step-up / deny
~~~

**Attestation và assertion là hai pha khác nhau**. Một key đã được attested lần trước **không** cho phép dùng assertion trên một mutation khác nếu server không kiểm chính xác client data/hash, user scope, request id và freshness.

### Backend phải kiểm gì?

- Certificate chain và root trust theo tài liệu Apple; không chấp nhận attestation tự ký tùy ý.
- Bundle/App ID/team context khớp với app expected.
- Challenge/nonce được sinh server, ràng buộc context, single use và có expiry.
- Public key được lưu theo đúng user/device/app instance policy, không trộn account A/B.
- Assertions có signature hợp lệ, authenticator data và counter monotonic theo spec.
- `clientDataHash`/request binding đúng nội dung thực, không chỉ một literal `"OK"`.
- Authn, authz tài nguyên, idempotency và business invariants **độc lập** với App Attest.

**Không chèn mã verify certificate rút gọn tự viết vào bài như thể đã đủ an toàn**. Phần backend App Attest cần triển khai đúng đặc tả/canonicalization/certificate validation và kiểm bằng test vectors/SDK, có security review.

## 29. Giới hạn App Attest: cả thành công lẫn thất bại đều cần ngữ cảnh

| Tình huống | Cách diễn giải đúng |
|---|---|
| Attestation verified | Server có bằng chứng tốt hơn về key/app instance theo Apple spec |
| Assertion verified | Request được ký bởi key liên kết với instance đã đăng ký, theo đúng dữ liệu được ký |
| OS đã được sửa nhưng App Attest vẫn hoạt động | Không thể suy môi trường OS tuyệt đối không bị compromise |
| `isSupported=false` | Tính năng không khả dụng trên thiết bị/context đó, **không** tự suy jailbreak |
| Apple service/network tạm lỗi | `UNAVAILABLE/RETRYABLE`, không tự suy tội |
| Key bị xóa/app reinstall/account switch | Cần policy đăng ký lại, revoke/detach association |
| Replayed old assertion | Server phát hiện bằng challenge/request binding/counter policy |
| User có valid key nhưng thiếu quyền với phiếu | Server **403** độc lập với attestation |

Apple hướng dẫn đánh giá fraud risk bằng nhiều chỉ số; không có một chính sách nào loại hết fraud. [Assessing fraud risk](https://developer.apple.com/documentation/devicecheck/assessing-fraud-risk).

## 30. Không dùng App Attest như định danh người dùng vĩnh viễn

- Một user có thể có **nhiều thiết bị**, nhiều app instances; server lưu nhiều verified keys theo nhu cầu.
- Một thiết bị có thể đổi user; public key association cần theo policy, tránh dùng key đã liên kết user A để thực hiện request cho B mà không kiểm.
- App reinstall/restore hoặc device replacement có thể cần tạo key mới.
- Key ID không phải email, định danh người dùng hoặc quyền trên resource.
- Không ghép một key với nhiều người dùng tùy tiện vì yếu risk analysis.
- Không lưu raw attestation/thiết bị chi tiết lâu vô hạn; áp data minimization và retention.

**App Attest là tín hiệu về app instance/key**, còn user authentication và resource authorization nằm ở cơ chế riêng.

## 31. So sánh Play Integrity, App Attest và local root/jailbreak signals

| Tiêu chí | Android local detection | Play Integrity | iOS local detection | App Attest |
|---|---|---|---|---|
| Nguồn quyết định ban đầu | App heuristic | Dịch vụ Google + server verifier | App heuristic | Dịch vụ Apple + server verifier |
| Server có thể kiểm bằng chứng độc lập? | Không, nếu chỉ gửi Boolean | Có theo API/quy trình | Không nếu chỉ gửi Boolean | Có theo attestation/assertion |
| Chứng minh user là chủ phiếu? | Không | Không | Không | Không |
| Chứng minh OS không bao giờ compromise? | Không | Không | Không | Không |
| Có thể có false positive/unavailable? | Có | Có `UNEVALUATED`/constraints | Có | Có unsupported/network errors |
| Chặn replay? | Không tự động | Cần binding/freshness phù hợp | Không tự động | Cần nonce/counter/request validation |
| Chi phí vận hành | Heuristics/QA false alarms | Quotas/service latency/backend verification | Heuristics/QA false alarms | Key lifecycle, server cryptography, availability |
| UX khi không hỗ trợ | Policy theo risk | Policy theo distribution/cohort | Policy theo risk | Compatible policy |

**Không được viết `if (rooted) deny else if (attested) allow` như toàn bộ hệ thống authorization.** Mỗi câu trả lời chỉ là một input của risk engine, không phải sự thật tuyệt đối về người dùng.

## 32. Hành động nào đáng dùng attestation?

Không nhất thiết gọi attestation cho mọi lần cuộn danh sách. Đánh giá theo:
- Giá trị tài sản: thanh toán, phát hành quyền, xuất tài liệu nhạy cảm, thao tác thay đổi tài khoản.
- Rủi ro lạm dụng: automated scraping, fake clients, replay, mass downloads.
- Latency chấp nhận được và availability: có cần hoạt động offline, thiết bị nào hỗ trợ?
- Độ phủ: dùng kênh Play/App Store nào, enterprise distribution, OEM không có Google Play?
- Chi phí server: token verification, key registration, quota, logs, replay ledger, rate limiting.

**Một app bán hàng có thể chọn request integrity trước action có rủi ro cao và cache kết quả có giới hạn đúng docs**. Không dùng một verdict lấy khi launch từ nhiều tuần trước để cho mọi mutation; cũng không khiến người dùng mỗi lần tap phải đợi xác minh khi không cần.

## 33. Risk policy không thể chỉ có `true/false`

Một model domain giàu thông tin hơn:

~~~kotlin
enum class EnvironmentRisk {
    NO_OBVIOUS_SIGNAL,
    SUSPECTED_MODIFICATION,
    UNKNOWN
}

enum class AttestationResult {
    VERIFIED_RECENT_AND_BOUND,
    VERIFIED_BUT_NOT_BOUND,
    INVALID,
    UNAVAILABLE,
    UNSUPPORTED
}

enum class ActionClass {
    PUBLIC_READ,
    PRIVATE_READ,
    LOCAL_DRAFT_SAVE,
    HIGH_VALUE_MUTATION
}

enum class RiskDecision {
    ALLOW_WITH_AUTHZ,
    REQUIRE_STEP_UP,
    LIMIT_OPERATION,
    DENY,
    DEFER_AND_RETRY
}
~~~

Những enum này **không thay cryptographic verifier**. `VERIFIED_RECENT_AND_BOUND` chỉ được đặt bởi backend sau khi xác minh proof gắn đúng request và identity; client không được đặt tùy ý. Server luôn kiểm session/account/resource authorization trước hoặc trong xử lý, không lấy `EnvironmentRisk` làm danh sách quyền.

### Ba chiều cần giữ riêng

1. **Identity/authorization:** user A được phép sửa ticket #42 hay không?
2. **Device/app integrity:** có bằng chứng đáng tin về app/device/key cho request này không?
3. **Transaction correctness:** expected revision, idempotency, anti-replay, business rules có hợp lệ không?

Một giao dịch chỉ hoàn tất khi **cả ba** đạt yêu cầu theo mức nhạy cảm; không có phép cộng điểm để bù server 403.

## 34. Thiết kế ma trận chính sách có khả năng khôi phục

Ví dụ **policy nội bộ giả định**, không phải yêu cầu OS:

| Authz | Action | Attestation | Local signal | Quyết định |
|---|---|---|---|---|
| Denied | Bất kỳ private action | Bất kỳ | Bất kỳ | **DENY 403**, không có data |
| Granted | Public read | Unavailable | Suspected/Unknown | Cho nội dung công khai nếu bình thường |
| Granted | Private read | Unavailable | No signal | ALLOW nếu kiểm authn/authz/abuse độc lập |
| Granted | Local draft save | Unsupported | Suspected | ALLOW lưu an toàn local, hiện trạng thái pending |
| Granted | High-value mutation | Verified recent+bound | No signal | ALLOW sau idempotency/revision checks |
| Granted | High-value mutation | Verified recent+bound | Suspected | **REQUIRE_STEP_UP** theo risk policy |
| Granted | High-value mutation | Invalid | Bất kỳ | DENY/SECURITY_REVIEW |
| Granted | High-value mutation | Unavailable/Unsupported | No signal | REQUIRE_STEP_UP hoặc DEFER, theo policy |
| Granted | High-value mutation | Verified but not bound | No signal | DENY/DEFER: phải yêu cầu proof đúng action |

**Không có quyết định nào cho phép server trả private ticket nếu authz denied.** Ở đây `REQUIRE_STEP_UP` là hành động tạm, **không phải một server mutation đã commit**.

## 35. Offline-first: bảo vệ local draft mà không nhầm server trust

Với ứng dụng hỗ trợ offline:

- **Save locally:** ghi nội dung + outbox opId trong cùng transaction, namespace theo account; có thể thực hiện khi attestation service đang offline.
- **UI:** hiện “Đã lưu trên thiết bị, chưa đồng bộ”, không hiện ACK giả.
- **On reconnect:** server recheck session/resource authz, attestation policy phù hợp, idempotency, revision, lệnh sửa và khả năng conflict.
- **Từ chối server:** giữ draft để người dùng sửa/xuất hợp lệ theo policy, không mất dữ liệu.
- **Account switch:** không hiện/đồng bộ draft A qua B; cleanup sensitive cache theo policy, không xóa durable record bừa bãi.

**Root/jailbreak suspected không tự động cho phép hoặc xóa outbox**. Server vẫn bảo vệ resource, trong khi client phải tránh gây mất intent của user hợp lệ chỉ vì không xin được integrity token khi offline.

## 36. Privacy của detector và attestation telemetry

Rủi ro quyền riêng tư khi thu quá nhiều:
- Danh sách app đã cài, root package/file paths, details thiết bị, serial, UDID, network metadata, jailbreak artifacts.
- Correlate device signals liên tục xuyên app/session mà không có mục đích rõ ràng.
- Raw token, attestation certificate hoặc signed client data được log vào hệ thống rộng hơn yêu cầu.

**Thiết kế tối thiểu:**
- Chỉ lưu **signal category, source, timestamp window, app version, pseudonymous request ID, outcome**, không lưu user secrets/raw device inventory.
- Hash/truncate/redact identifiers theo nhu cầu truy vết; không dùng hash đơn thuần để coi một ID đã vô danh.
- Phân quyền cho security events, đặt retention và quyền xóa/chỉnh sửa theo pháp lý/chính sách.
- Không dùng kết quả detection để phân biệt đối xử với người dùng thiết bị tùy biến ngoài mục đích bảo vệ asset.
- Cân nhắc latency/energy nếu attestation request phát sinh thường xuyên.

Một hệ thống cố bảo vệ privacy bằng cách “quét tất cả ứng dụng đang cài và upload lên server” có thể tự tạo một **rủi ro privacy lớn hơn mục đích ban đầu**.

## 37. Observability: lưu lý do kỹ thuật, không gắn nhãn người dùng “hacker”

Một security audit event mẫu không chứa PII:

~~~json
{
  "event": "sensitive_operation_assessed",
  "policyVersion": "risk-v3",
  "platform": "android",
  "build": "4.1.0-rc02",
  "actionClass": "HIGH_VALUE_MUTATION",
  "attestation": "VERIFIED_RECENT_AND_BOUND",
  "localSignal": "SUSPECTED_MODIFICATION",
  "authorization": "GRANTED",
  "decision": "REQUIRE_STEP_UP",
  "requestId": "lab-rq-014",
  "isTestFixture": true
}
~~~

Đây là ví dụ **sự kiện kiểm tra chính sách**, không phải record rằng user thật đã gian lận. Backend vẫn phải lưu operation/audit record khác để điều tra state mutation và provenance; không đưa full ticket content, access token hay key vào log.

**Metrics cần theo dõi:** tỷ lệ `UNKNOWN`, false-positive appeals, attestation latency/availability, step-up completion, fraud attempts/accepted mutations, crash/ANR, phần trăm thiết bị bị hạn chế theo OS/cohort và support ticket rate.

## 38. Testing/QA: phải giả lập kẻ can thiệp mà không để lại bypass trong production

Test riêng:
1. **Unit policy:** fake verified signals và authz input, assert deny/step-up/allow.
2. **Client integration:** UI fallback khi no signal/unavailable, permissions/OS lifecycle.
3. **Backend verifier:** tampered/stale/replayed/wrong-account proof bị reject, positive test vectors PASS.
4. **QA devices:** certified Android, iOS chuẩn, custom ROM/emulator test, compromised OS lab trong môi trường được phép.
5. **Release build:** R8 minification/Swift stripping, reflection, SDK serialization, mapping/dSYM.
6. **Server API tests:** 401/403, idempotency, revision conflict, rate limits, negative authz.
7. **Privacy/a11y:** accessible warning, no device inventory leakage, support appeal.
8. **Canary:** monitor device cohorts & fraud metrics, no mass lockout on service outage.

**Không đưa `DEBUG_FORCE_TRUSTED`, developer backdoor hoặc bypass shared secret vào production**. Test harness cần build variant/credentials và server environment riêng, ký duyệt để không thể bị dùng làm đường tắt xác thực trên release.

## 39. Kotlin: chính sách server phải đánh giá authz trước integrity

Ví dụ là **pure domain policy**, đặt ở backend hoặc tầng server test, **không** nhận trực tiếp một Boolean `isRooted` từ body rồi xem là bằng chứng. Các enum sử dụng từ mục 33.

~~~kotlin
data class SecurityDecisionInput(
    val resourceAuthorized: Boolean,
    val replayOrConflictingOp: Boolean,
    val action: ActionClass,
    val attestation: AttestationResult,
    val environmentRisk: EnvironmentRisk
)

fun decideSensitiveAction(
    input: SecurityDecisionInput
): RiskDecision {
    // Điều kiện bất biến: server kiểm session/account/resource.
    if (!input.resourceAuthorized) {
        return RiskDecision.DENY
    }

    // Replay hoặc opId/body conflict không được tạo effect mới.
    if (input.replayOrConflictingOp) {
        return RiskDecision.DENY
    }

    return when (input.action) {
        ActionClass.PUBLIC_READ,
        ActionClass.PRIVATE_READ -> {
            // Chỉ qua khi resourceAuthorized đã là true.
            RiskDecision.ALLOW_WITH_AUTHZ
        }

        ActionClass.LOCAL_DRAFT_SAVE -> {
            // Mẫu logic cho policy; lưu local thực tế xảy ra
            // ở DB giao dịch theo user, không ở server.
            RiskDecision.ALLOW_WITH_AUTHZ
        }

        ActionClass.HIGH_VALUE_MUTATION -> {
            when (input.attestation) {
                AttestationResult.INVALID,
                AttestationResult.VERIFIED_BUT_NOT_BOUND ->
                    RiskDecision.DENY

                AttestationResult.UNAVAILABLE ->
                    RiskDecision.DEFER_AND_RETRY

                AttestationResult.UNSUPPORTED ->
                    RiskDecision.REQUIRE_STEP_UP

                AttestationResult.VERIFIED_RECENT_AND_BOUND ->
                    when (input.environmentRisk) {
                        EnvironmentRisk.NO_OBVIOUS_SIGNAL ->
                            RiskDecision.ALLOW_WITH_AUTHZ

                        EnvironmentRisk.SUSPECTED_MODIFICATION,
                        EnvironmentRisk.UNKNOWN ->
                            RiskDecision.REQUIRE_STEP_UP
                    }
            }
        }
    }
}
~~~

**Ranh giới cần giữ:** `SecurityDecisionInput.attestation` chỉ do **server verifier** tạo sau khi kiểm proof cryptographically. `resourceAuthorized` chỉ do server authz tạo sau khi kiểm token, account và ticket. Nếu JSON từ app được deserialise thẳng vào `SecurityDecisionInput`, một kẻ có client tùy chỉnh có thể giả cả hai giá trị, khiến toàn bộ policy vô dụng.

### Vì sao thứ tự quan trọng?

- User B gọi xem/sửa phiếu #42 của A: `resourceAuthorized=false` → `DENY` **dù proof hợp lệ**.
- A trên máy custom ROM `SUSPECTED`, App Attest/Play Integrity phù hợp: có thể yêu cầu step-up, **không** xóa local draft.
- Một token đã hết hạn, sai request binding: `INVALID` hoặc `VERIFIED_BUT_NOT_BOUND` → không được commit.
- Dịch vụ attestation gián đoạn: `DEFER_AND_RETRY`/phương án thay thế có policy, **không coi là “definitely rooted”**.

**Giới hạn skeleton:** `replayOrConflictingOp` gộp hai tình trạng chỉ để diễn đạt cổng ngăn mutation; trong backend đúng, retry **cùng opId + cùng body** sau khi server commit phải trả lại **receipt cũ** chứ không bị coi là xung đột. Idempotency ledger cần xử lý trường hợp này **trước** hoặc ngoài policy mới, và chỉ gọi `replayOrConflictingOp=true` với replay sai scope/nonce hoặc opId-body conflict. Xem mục 42.

## 40. Kotlin/JUnit: test chính sách với proof hợp lệ, không hỗ trợ và bị lạm dụng

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SecurityDecisionPolicyTest {
    private fun input(
        authorized: Boolean = true,
        action: ActionClass = ActionClass.HIGH_VALUE_MUTATION,
        attest: AttestationResult =
            AttestationResult.VERIFIED_RECENT_AND_BOUND,
        local: EnvironmentRisk =
            EnvironmentRisk.NO_OBVIOUS_SIGNAL,
        replay: Boolean = false
    ) = SecurityDecisionInput(
        resourceAuthorized = authorized,
        replayOrConflictingOp = replay,
        action = action,
        attestation = attest,
        environmentRisk = local
    )

    @Test
    fun goodProofDoesNotOverrideResourceAuthorization() {
        assertEquals(
            RiskDecision.DENY,
            decideSensitiveAction(
                input(authorized = false)
            )
        )
    }

    @Test
    fun goodProofOnUnmodifiedSessionCanProceedToBusinessRules() {
        assertEquals(
            RiskDecision.ALLOW_WITH_AUTHZ,
            decideSensitiveAction(input())
        )
    }

    @Test
    fun suspectedOsRequiresAdditionalAuthentication() {
        assertEquals(
            RiskDecision.REQUIRE_STEP_UP,
            decideSensitiveAction(
                input(
                    local =
                        EnvironmentRisk.SUSPECTED_MODIFICATION
                )
            )
        )
    }

    @Test
    fun missingSupportDoesNotMeanFraud() {
        assertEquals(
            RiskDecision.REQUIRE_STEP_UP,
            decideSensitiveAction(
                input(attest = AttestationResult.UNSUPPORTED)
            )
        )
    }

    @Test
    fun wrongBindingMustNotCommit() {
        assertEquals(
            RiskDecision.DENY,
            decideSensitiveAction(
                input(
                    attest =
                        AttestationResult.VERIFIED_BUT_NOT_BOUND
                )
            )
        )
    }

    @Test
    fun verificationOutageIsNotAutomaticTrust() {
        assertEquals(
            RiskDecision.DEFER_AND_RETRY,
            decideSensitiveAction(
                input(attest = AttestationResult.UNAVAILABLE)
            )
        )
    }
}
~~~

Đây là **unit tests của hàm policy**, chưa chạy Gradle/JUnit. Chúng không thay được integration test backend xác minh signature, app identity, token freshness và SQL resource authorization. Cần test thêm expired credentials, user switch, key rotation, 401/403, nonce replay và idempotency.

## 41. iOS Swift: App Attest availability và client-side key lifecycle

Dùng các API DeviceCheck chính thức làm **client wrapper minh họa**. Backend mới là nơi kiểm attestation. Mã này cần Xcode/entitlements/App ID và xử lý lỗi thật trước khi dùng production.

~~~swift
import Foundation
import DeviceCheck
import CryptoKit

enum AppAttestClientError: Error {
    case unsupported
    case missingResult
}

struct AppAttestClient {
    private let service = DCAppAttestService.shared

    var isSupported: Bool {
        service.isSupported
    }

    func generateKey() async throws -> String {
        guard service.isSupported else {
            throw AppAttestClientError.unsupported
        }

        return try await withCheckedThrowingContinuation {
            continuation in
            service.generateKey { keyId, error in
                if let keyId {
                    continuation.resume(returning: keyId)
                } else {
                    continuation.resume(
                        throwing: error ??
                            AppAttestClientError.missingResult
                    )
                }
            }
        }
    }

    func attest(
        keyId: String,
        serverChallenge: Data
    ) async throws -> Data {
        guard service.isSupported else {
            throw AppAttestClientError.unsupported
        }

        // Challenge do server sinh, dùng một lần;
        // chỉ gửi hash đến dịch vụ, không chứa secret.
        let challengeHash = Data(
            SHA256.hash(data: serverChallenge)
        )

        return try await withCheckedThrowingContinuation {
            continuation in
            service.attestKey(
                keyId,
                clientDataHash: challengeHash
            ) { attestation, error in
                if let attestation {
                    continuation.resume(returning: attestation)
                } else {
                    continuation.resume(
                        throwing: error ??
                            AppAttestClientError.missingResult
                    )
                }
            }
        }
    }

    func assertion(
        keyId: String,
        canonicalRequestData: Data
    ) async throws -> Data {
        guard service.isSupported else {
            throw AppAttestClientError.unsupported
        }

        // Server phải tái tạo chính xác canonical bytes
        // từ action/user/resource/opId/challenge.
        let requestHash = Data(
            SHA256.hash(data: canonicalRequestData)
        )

        return try await withCheckedThrowingContinuation {
            continuation in
            service.generateAssertion(
                keyId,
                clientDataHash: requestHash
            ) { assertion, error in
                if let assertion {
                    continuation.resume(returning: assertion)
                } else {
                    continuation.resume(
                        throwing: error ??
                            AppAttestClientError.missingResult
                    )
                }
            }
        }
    }
}
~~~

**Phải bổ sung ở app thực:**
- Tạo key **một lần theo registration policy**, lưu `keyId` và state phù hợp (Keychain/secure app storage), không `generateKey()` cho mỗi tap.
- Đăng ký attestation tại backend, backend kiểm chain/app identity/challenge; client không gửi `"verified":true` để tự cấp.
- Khi backend đã liên kết key/user/session, assertion chỉ hợp lệ với **canonical request data đã agreed**, có challenge freshness; nếu client và server encode khác nhau sẽ thất bại.
- Retry/cancellation/thay account phải tránh dùng key của A cho B ngoài policy; server giữ association.
- Với `isSupported=false` hoặc mạng offline, hiển thị đường hỗ trợ hợp lệ, không báo thiết bị chắc chắn bị jailbreak.
- Bắt network errors/timeouts có loại; không gộp mọi exception thành `compromised`.

Mã ở trên **không bao gồm server certificate/attestation assertion verification**; triển khai verifier phải theo tài liệu Apple, test vectors và review của team security. Không được coi việc gọi `attest()` thành công trên client là quyết định allow.

## 42. Idempotency và trust: một request hợp lệ không được làm mutation hai lần

Ví dụ flow an toàn:

~~~text
HTTP attempt 1: POST /tickets/42/complete
  account=A, opId="op-42-A1", bodyHash=H1, expectedRev=8
  proof bound to this action/request
  backend verifies proof + authz
  backend commits ticket rev9, writes receipt(op-42-A1,H1)
  response lost in network

HTTP attempt 2: same opId, same bodyHash, same account
  backend resolves existing ledger receipt rev9
  returns receipt; DOES NOT commit rev10

An attacker sends same opId with different bodyHash H2:
  opId-body conflict -> reject, no new effect

Another account B uses same opId:
  no cross-account receipt leak; authz/resource scope checked.
~~~

**Attestation không giải quyết idempotency.** Một request được ký đúng vẫn có thể bị gửi lại hoặc race; server phải giữ unique logical operation và metadata. Nếu backend chỉ kiểm proof rồi update revision trên mỗi HTTP attempt, hành vi vẫn sai.

### Cẩn trọng với token caching

- Proof validity window không phải vô hạn.
- Request hash/nonce cần gắn đúng mutation nếu protocol đòi.
- Local detector cache không được biến thành server permission cache.
- Với offline outbox, có thể phải **lấy proof mới khi sync**; không giả reuse một token cũ nhiều ngày vẫn hợp lệ.
- Mất response sau commit không tương đương operation thất bại, phải reconcile receipt.

## 43. Ma trận 80 ca kiểm thử ứng dụng chịu sửa đổi

Các mã **AS-01 đến AS-80** là **kế hoạch kiểm thử**, tất cả mặc định `NOT RUN` cho tới khi có test run/artifact/thiết bị/backend đúng scope. Không đánh các ca này là đã PASS chỉ vì chúng được liệt kê. Những ca cần thiết bị root/jailbreak chỉ thực hiện trên **thiết bị lab được phép**, bảo vệ dữ liệu và tuân thủ điều khoản sử dụng; bài không yêu cầu thực hiện bypass thực tế.

| ID | Kịch bản/biên | Oracle cần kiểm |
|---|---|---|
| AS-01 | Android release R8 bật minification | App build/install/launch hợp lệ |
| AS-02 | Android debug vs release reflection | Serialization giữ đúng contract |
| AS-03 | R8 keep rule quá rộng | Kiểm size/optimization, narrow exceptions |
| AS-04 | Dynamic class loading qua SDK | Required entry points không bị xóa |
| AS-05 | Android mapping không đúng build | Trace không được kết luận sai |
| AS-06 | Crash stacktrace release obfuscated | Deobfuscate bằng đúng mapping |
| AS-07 | API secret hardcoded trong client | Security review BLOCK, chuyển server |
| AS-08 | Public API key client có restrictions | Scope/quota đúng; không là server secret |
| AS-09 | R8 đổi tên class nhưng có thể gọi API giả | Backend authz vẫn cần |
| AS-10 | Android signing key bị lộ CI | Thu hồi/incident, R8 không giúp |
| AS-11 | iOS native symbols stripped | Crash symbolication qua dSYM |
| AS-12 | Swift/Obj-C runtime metadata | Không coi strip symbols là encryption |
| AS-13 | iOS binary có private signing secret | Block phát hành |
| AS-14 | iOS dynamic/reflective code sau optimization | Release tests PASS |
| AS-15 | Mã React Native/Flutter assets có logic client | Không coi bundle là bí mật |
| AS-16 | Root heuristic `NO_OBVIOUS_SIGNAL` trên máy lab sạch | Không tự kết luận device secure |
| AS-17 | Root heuristic `SUSPECTED` trên máy lab modified | Flag hữu ích, không tự cấp fraud verdict |
| AS-18 | Root detector false positive trên custom ROM hợp lệ | Có appeal/retry/support |
| AS-19 | Root detector false negative khi local signal bị vô hiệu | Server không tin Boolean |
| AS-20 | Android emulator trong QA | Policy distinguishes test environment |
| AS-21 | Android doanh nghiệp/OEM không có Play | Fallback đúng, không mass lockout |
| AS-22 | Root detection scan nặng lúc startup | Không gây ANR/battery regression |
| AS-23 | Device state đổi sau launch | Recheck risk ở sensitive boundary |
| AS-24 | Mạng mất khi hỏi integrity | `UNAVAILABLE`, không kết luận rooted |
| AS-25 | Play Integrity service timeout | Bounded retry/defer |
| AS-26 | `PLAY_RECOGNIZED` nhưng B truy cập ticket A | Server 403 |
| AS-27 | `UNRECOGNIZED_VERSION` trong release | Risk policy chặn sensitive mutation |
| AS-28 | `UNEVALUATED`/không có device label | UNKNOWN, không tự fraud |
| AS-29 | `MEETS_BASIC_INTEGRITY` tùy OS | Không nâng thành strong |
| AS-30 | `MEETS_DEVICE_INTEGRITY` và device-specific semantics | Đối chiếu đúng OS/docs |
| AS-31 | `MEETS_STRONG_INTEGRITY` | Vẫn cần resource authz |
| AS-32 | Play Integrity requestHash sai action | Reject sensitive action |
| AS-33 | RequestHash trùng nhưng body mutation đổi | Reject via server canonical binding |
| AS-34 | Token cũ được dùng lại quá window | Replay/stale reject |
| AS-35 | Integrity verdict app package/cert sai | Reject |
| AS-36 | Integrity token verified nhưng user session expired | 401/reauth |
| AS-37 | Play access risk môi trường overlay hợp lệ | Không xem malware chắc chắn |
| AS-38 | Classic vs Standard mode latency/quota | Đúng policy, không spam |
| AS-39 | Backend tạm mất quyền decode integrity token | Fail controlled, not trusted |
| AS-40 | Android sideload/alternative distribution | Compatible policy documented |
| AS-41 | iOS jailbreak heuristic `SUSPECTED` trên lab device | Risk signal, không kết tội user |
| AS-42 | iOS jailbreak detector false positive trong QA | Không làm release branch bypass |
| AS-43 | Jailbreak detector false negative | Server vẫn bảo vệ resource |
| AS-44 | iOS simulator App Attest unavailable | Fallback/test fixture |
| AS-45 | `DCAppAttestService.isSupported=false` | Unsupported, không coi là jailbreak |
| AS-46 | App Attest generateKey lỗi tạm thời | Retry/UX state theo policy |
| AS-47 | App Attest attestation đúng challenge | Server verifies chain/app ID/nonce |
| AS-48 | App Attest attestation challenge khác | Server reject |
| AS-49 | Server không lưu key public association | Cannot trust assertions |
| AS-50 | Assertion ký cho hành động A dùng vào B | Server reject binding |
| AS-51 | Assertion signature bị sửa | Server reject |
| AS-52 | Assertion counter/replay không hợp lệ | Server reject |
| AS-53 | App Attest key trộn giữa users A/B | Không cross-account association |
| AS-54 | App reinstall/key ID mất | Safe re-enrollment |
| AS-55 | iOS valid assertion nhưng B xem phiếu A | 403 |
| AS-56 | iOS OS compromise dù App Attest valid | Không kết luận chắc clean OS |
| AS-57 | Apple service unavailable | `UNAVAILABLE`, fallback/step-up |
| AS-58 | Development attestation dùng ở production | Reject môi trường sai |
| AS-59 | Signed request đúng nhưng token auth expired | 401 |
| AS-60 | Máy jailbroken nhưng app chỉ đọc công khai | UX hợp lý theo threat model |
| AS-61 | Android custom ROM offline lưu draft | Local save vẫn durable |
| AS-62 | iOS unsupported offline lưu draft | Không tự xóa outbox |
| AS-63 | Sync sau nhiều ngày với stale attestation | Xin proof mới theo action |
| AS-64 | HTTP timeout sau backend commit | Same opId receipt, 1 effect |
| AS-65 | OpId giống, payload khác | Conflict reject |
| AS-66 | User B thử lấy receipt opId của A | Authz isolation |
| AS-67 | App local `deviceSecure=true` do client cung cấp | Backend bỏ qua |
| AS-68 | `SUSPECTED` và private read có authz | Quyết định theo risk policy |
| AS-69 | `UNKNOWN` và high-value mutation | Step-up/defer, không auto allow |
| AS-70 | `INVALID` token và high-value mutation | Deny, log redacted |
| AS-71 | 401/403 xảy ra khi integrity verified | Không bypass authz |
| AS-72 | Accessibility service bị detector hiểu nhầm | Không khóa oan mặc định |
| AS-73 | VPN/corporate proxy hợp lệ | Không tự gắn nhãn malware |
| AS-74 | Root scan thu danh sách app cài đặt | Privacy minimization |
| AS-75 | Logs chứa token/challenge/private payload | Redaction test FAIL |
| AS-76 | Release chứa `DEBUG_FORCE_TRUSTED` | Security BLOCK |
| AS-77 | App account A logout→B, late callback | Không hiển thị phiếu A |
| AS-78 | Cảnh báo root/jailbreak không accessible | A11y/UX FAIL |
| AS-79 | Không chạy đủ test trên OS hỗ trợ | `INSUFFICIENT_EVIDENCE` |
| AS-80 | Canary tăng false-positive lockouts | Halt/review & rollback policy |

### Phân tầng để thực hiện

- **Unit:** AS-16–19, AS-26, AS-32–36, AS-47–55, AS-64–71 kiểm verifier/policy qua fake evidence, không phải tự tạo bằng chứng giả cho production.
- **Release/build:** AS-01–15 và AS-76 kiểm obfuscation, key hygiene, mapping/dSYM.
- **Device lab:** AS-20–25, AS-37–46, AS-56–63, AS-72–74.
- **Backend/security:** AS-26–36, AS-47–59, AS-64–71, AS-77.
- **Accessibility/privacy/ops:** AS-72–80; lưu first-attempt outcomes và support tickets.
- `NOT APPLICABLE` chỉ khi ca không áp cho distribution/channel/device và **ghi lý do**. Không tính N/A là PASS.

**Không thể lấy một lần chạy `isRooted()==false` để đóng 80 ca**. Cần đo từng lớp: build release, server verifier, authz, negative cases, privacy và UX.

## 44. Tình huống thực hành: app được bảo vệ khi client có thể bị sửa

### 44.1. Dữ kiện fixture và phạm vi

Đây là **một bài tập giả định tự chứa**, không phải kết quả test thực tế hay dữ liệu người dùng. Các sự kiện diễn ra ngày **15/12/2026, giờ Việt Nam (UTC+7)**.

**Ứng dụng:** Phiếu hiện trường `4.1.0-rc02` phục vụ hai user A/B. Android `versionCode=4102`, iOS `buildNumber=602`, backend test contract `tickets-v5`, risk policy `risk-v3`. Những thiết bị trong fixture là thiết bị/điều kiện **được quản lý trong lab**.

**Dữ liệu server tại T0:**
- Ticket `#42`: `owner=A`, `revision=8`, tiêu đề “Kiểm tra hiện trường”; chỉ A được xem/sửa.
- Ticket `#77`: `owner=B`, `revision=3`; chỉ B được xem/sửa.
- Hai account A, B có session hợp lệ riêng; không có account switch ngầm ngoài sự kiện được ghi.
- Backend đã có verified attestation verifier, resource-level authz, nonce/request binding, idempotency ledger `(account, opId, bodyHash)`, optimistic revision checking.
- `HIGH_VALUE_MUTATION` (hoàn tất phiếu) cần app/key integrity phù hợp chính sách; nếu local root/jailbreak signal `SUSPECTED`, server yêu cầu **step-up** dù proof verified. Một step-up **chỉ được tính hoàn tất** khi fixture ghi explicit thành công.
- Response bị mất sau commit không xóa server mutation. Retry **cùng account + opId + bodyHash** trả receipt cũ mà không ghi bản cập nhật thứ hai.
- Local draft save khi offline chỉ tạo outbox trên thiết bị và **không** tăng server revision.
- Không có hidden operations, server writes hoặc lần thử đăng nhập khác. Client-side `deviceSecure=true` trong body **bị server bỏ qua**.
- Các sự kiện test đều có đủ dữ liệu để tính verdict từ policy **trong fixture**; chúng không chứng minh môi trường production đã được kiểm định.

### 44.2. Sáu thiết bị/điều kiện

| Mã | Platform/owner | App/device state | Evidence kết nối server |
|---|---|---|---|
| **D-CERT** | Android A, máy certified Play | Local `NO_OBVIOUS_SIGNAL`, app Play-recognized và device integrity phù hợp | Play Integrity token verified **recent+bound** |
| **D-CUSTOM** | Android A, custom ROM hợp lệ trong lab | Local `SUSPECTED`; app version Play-recognized nhưng device integrity label mạnh thiếu | Token verified recent+bound về request/app; môi trường vẫn nghi ngờ |
| **D-REPACK** | Android A, bản app bị đóng gói lại trong lab | Local detector trả `NO_OBVIOUS_SIGNAL` dù app modified | App integrity không khớp version/certificate mong đợi, policy coi proof **không đạt** |
| **I-APP** | iPhone A, iOS chuẩn hỗ trợ | Local `NO_OBVIOUS_SIGNAL` | App Attest key registered; assertion verified recent+bound |
| **I-NOSUPPORT** | iPhone A, ngữ cảnh `isSupported=false` | Local `NO_OBVIOUS_SIGNAL`, không có App Attest | `UNSUPPORTED`, có phương án step-up |
| **I-MOD** | iPhone A, môi trường iOS modified trong lab | Local `SUSPECTED` | Một App Attest assertion có thể verified, **không chứng minh OS sạch** |

**User B** sử dụng chính **D-CERT** trong một phiên đăng nhập B riêng sau khi A logout và local cache được clear; A có thể đăng nhập lại khi đến lượt tiếp theo. Device integrity của D-CERT không tự cấp quyền cho B trên ticket #42.

Với D-CUSTOM, **Play Integrity token được server verify về nguồn/app và request binding**, nhưng device integrity signal không đủ mạnh; không được coi `VERIFIED_RECENT_AND_BOUND` đồng nghĩa `MEETS_STRONG_INTEGRITY`. Risk engine dùng cả các trường verdict và local signal theo policy.

### 44.3. Chính sách quyết định cố định cho bài

| Điều kiện | Kết quả |
|---|---|
| User không được phép với resource | **DENY 403** trước mọi mutation, dù attestation verified |
| `HIGH_VALUE_MUTATION`, app/proof không đạt expected app identity | **DENY**, không mutation |
| Proof verified nhưng **sai action/request binding** hoặc replay không hợp lệ | **DENY**, không mutation |
| Proof verified recent+bound, authz đúng, local `NO_OBVIOUS_SIGNAL`, revision/opId hợp lệ | **ALLOW + COMMIT** (hoặc trả receipt cũ nếu retry same opId/body) |
| Proof verified recent+bound, authz đúng, local `SUSPECTED` | **REQUIRE_STEP_UP**; chưa step-up thì không mutation |
| Attestation `UNSUPPORTED`, authz đúng, action nhạy cảm | **REQUIRE_STEP_UP**; không coi user gian lận |
| Attestation `UNAVAILABLE`, authz đúng | **DEFER_AND_RETRY**, giữ local draft |
| `LOCAL_DRAFT_SAVE` offline | Lưu local queue PENDING, không tạo server effect |
| Public content | Theo access policy, không cần high-value attestation gate |
| Thiếu evidence | `INSUFFICIENT_EVIDENCE`, không tự PASSED |

Mọi trường hợp server `ALLOW` còn phải qua idempotency/revision. `REQUIRE_STEP_UP` không tương đương đã gửi thành công; nếu sau này step-up được đáp ứng, phải mở **request mới được bind** hoặc làm lại theo protocol phù hợp.

### 44.4. Các logical operations cố định

| Mã op | Account/device | Hành động | Proof/risk | Outcome được dự kiến |
|---|---|---|---|---|
| `op-a1` | A / D-CERT | Hoàn tất #42, expectedRev8 | Valid recent+bound, no signal | Commit rev9, ACK mất; retry cùng op |
| `op-b1` | B / D-CERT | Sửa #42, expectedRev9 | Valid recent+bound, no signal | **403** vì owner không khớp |
| `op-a2` | A / D-CUSTOM | Sửa #42, expectedRev9 | Verified+bound, local suspected | Step-up pending |
| `op-a3` | A / D-REPACK | Sửa #42, expectedRev9 | App identity mismatch | Deny |
| `op-i1` | A / I-APP | Hoàn tất bước kiểm #42, expectedRev9 | App Attest verified+bound, no signal | Commit rev10 |
| `op-a4` | A / I-NOSUPPORT | Sửa #42, expectedRev10 | Unsupported | Step-up pending |
| `op-a5` | A / I-MOD | Sửa #42, expectedRev10 | Verified+bound, local suspected | Step-up pending |
| `op-a6` | A / D-CERT | Sửa #42, expectedRev10 | Reuse proof của `op-a1` không match action | Deny wrong binding |
| `op-off1` | A / D-CUSTOM offline | Sửa draft #42, expectedRev9 (snapshot local cũ) | Không có kết nối | **Chỉ local PENDING**, không HTTP; cần kiểm conflict khi sync |

**Các op cùng tên không được tự phát sinh thêm.** Một `op-a1` retry là lần gửi HTTP thứ hai của **cùng một logical operation**, không tạo `op-a1-retry` mới.

## 45. Đo false positive và false negative của heuristic qua lab

Một lô **20 thiết bị/sessions kiểm thử khác** với 6 tình huống ở mục 44.2, được lab phân loại bằng chứng độc lập:

- **12 môi trường được xác minh là chuẩn trong phạm vi lab:** heuristic báo `SUSPECTED` trên 2, không báo trên 10.
- **8 môi trường được xác minh modified:** heuristic báo `SUSPECTED` trên 5, không báo trên 3.
- Giả sử không có `UNKNOWN` trong lô đo accuracy này; đó là **điều kiện chỉ của bài tập**, không phải đặc tính detector ngoài đời.
- Lab ground truth chỉ đúng cho tập kiểm thử, không chứng minh mọi malware/tamper techniques hoặc production population đã được đại diện.

Ma trận nhầm lẫn:

| Actual lab status | Detector `SUSPECTED` | Detector `NO_OBVIOUS_SIGNAL` | Tổng |
|---|---:|---:|---:|
| Known modified | TP = **5** | FN = **3** | **8** |
| Known unmodified | FP = **2** | TN = **10** | **12** |
| **Tổng** | **7** | **13** | **20** |

Các công thức:

\[
\text{Sensitivity}=\frac{TP}{TP+FN},
\quad
\text{Specificity}=\frac{TN}{TN+FP}.
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN},
\quad
\text{False Negative Rate}=\frac{FN}{FN+TP}.
\]

\[
\text{Precision}=\frac{TP}{TP+FP}.
\]

**Cảnh báo thống kê:** Precision phụ thuộc tỷ lệ modified trong quần thể. 8/20 modified trong lab **không** nhất thiết đại diện production. Không nhân 2/12 với số user thật rồi kết luận sẽ khóa oan chính xác bao nhiêu người nếu không biết cohort và sampling.

## 46. Timeline T0–T20: một luồng kiểm chứng liên tục

| Mốc | Giờ (UTC+7) | Sự kiện và expected server effect |
|---|---|---|
| T0 | 08:00:00 | Backend fixture: ticket #42 owner A rev8, ticket #77 owner B rev3, ledger rỗng. |
| T1 | 08:03:00 | Lab đo heuristic trên 20 môi trường khác: 5 TP, 3 FN, 2 FP, 10 TN; không phát sinh server mutation. |
| T2 | 08:10:00 | Đối chiếu RC release-like binaries, mapping/dSYM và xác nhận không có `DEBUG_FORCE_TRUSTED`; đây là **fixture expectation**, không phải build thật đã chạy. |
| T3 | 08:15:00 | D-CERT Play Integrity token được server verify app/device verdict và request binding cho `op-a1`; no signal local. |
| T4 | 08:20:00 | I-APP key App Attest đã đăng ký/verified với backend; assertion cho `op-i1` sẽ được kiểm sau. |
| T5 | 08:25:00.000 | A/D-CERT gửi HTTP attempt 1 cho `op-a1`, expectedRev8. |
| T6 | 08:25:00.200 | Server authz + proof + idempotency hợp lệ, **commit ticket #42 rev9** và ghi receipt; **response/ACK bị mất**. |
| T7 | 08:25:00.600 | A/D-CERT retry `op-a1` **cùng account/bodyHash**, server trả lại receipt rev9, **không commit lại**. |
| T8 | 08:30:00 | B dùng phiên riêng trên D-CERT có proof verified, gửi `op-b1` sửa #42; **403**, rev9 giữ nguyên. Client tự khai `"deviceSecure":true` không ảnh hưởng. |
| T9 | 08:35:00 | A/D-CUSTOM gửi `op-a2`; app verdict/request verified nhưng local `SUSPECTED`; server `REQUIRE_STEP_UP`, **chưa có step-up**, không commit. |
| T10 | 08:40:00 | A/D-REPACK gửi `op-a3`; local detector `NO_OBVIOUS_SIGNAL` nhưng app integrity mismatch; server **DENY**, không commit. |
| T11 | 08:45:00 | A/I-APP gửi `op-i1` expectedRev9 với assertion verified recent+bound; server authz/ledger hợp lệ, **commit rev10**, receipt được nhận. |
| T12 | 08:50:00 | A/I-NOSUPPORT gửi `op-a4`; App Attest unavailable trên thiết bị theo `isSupported=false`; server yêu cầu step-up, **không commit**. |
| T13 | 08:55:00 | A/I-MOD gửi `op-a5`; assertion verified nhưng local jailbreak signal `SUSPECTED`; server yêu cầu step-up, **không commit**. |
| T14 | 09:00:00 | A đăng nhập lại trên D-CERT sau phiên B, rồi gửi `op-a6` expectedRev10; proof **chỉ bind `op-a1`** nên server reject mismatch, **không commit**. |
| T15 | 09:05:00 | A/D-CUSTOM **offline**, chỉ còn snapshot #42 rev9, lưu `op-off1` expectedRev9 vào local DB/outbox `PENDING`, **không gửi HTTP** và không xóa draft. |
| T16 | 09:07:00 | Mạng D-CUSTOM có lại nhưng chưa có attestation/step-up mới trong fixture; outbox vẫn `PENDING`, không tự coi server đã ACK. Nếu sau này gửi, server phải kiểm revision và có thể trả 409 do rev10. |
| T17 | 09:10:00 | Audit ledger: ticket #42 **rev10**, ticket #77 **rev3**; chỉ `op-a1`, `op-i1` tạo server effects. |
| T18 | 09:15:00 | Phân tích heuristic accuracy từ T1; QA yêu cầu ghi các trường hợp báo nhầm, bỏ sót và mẫu số. |
| T19 | 09:20:00 | Product/Security chấp thuận **policy phân tầng**: không khóa vĩnh viễn mọi custom ROM/jailbreak chỉ từ heuristic; high-value action cần verified proof hoặc step-up tùy trường hợp. |
| T20 | 09:30:00 | Đề xuất release gate **HOLD/INSUFFICIENT_EVIDENCE** cho triển khai production vì chưa có test thật trên app/backend/OS; cần real integration/QA. **Không có rollout production**. |

### Phép đếm không được nhầm

- **8 unique server-bound logical operations:** `op-a1`, `op-b1`, `op-a2`, `op-a3`, `op-i1`, `op-a4`, `op-a5`, `op-a6`.
- **9 HTTP mutating attempts:** `op-a1` gửi **2** lần, bảy op còn lại mỗi op gửi **1** lần. Trong 9 requests, có **2 server commits**.
- **2 accepted server effects:** T6 rev8→rev9; T11 rev9→rev10.
- **1 local-only operation:** `op-off1` không tạo HTTP request và không thay server.
- **9 logical intents nếu tính cả offline outbox**, nhưng chỉ **8 logical operations đã từng gửi** lên server trong timeline.
- Không có commit mới từ proof mismatch, 403, step-up pending hay local save.
- Không có hidden mutation vào ticket #77; B có quyền trên #77 nhưng đang cố truy cập **#42**.

**Mọi số liệu trên là kết quả suy luận từ fixture**, không phải log production đã đo. `HOLD` ở T20 không đồng nghĩa phát hiện security breach; nó là quyết định chưa đủ chứng cứ để phát hành thật.

## 47. Bài thực hành: 40 câu hỏi từ một kịch bản bảo mật

**Chỉ dùng dữ liệu mục 44–46.** Không tự thêm HTTP request, server mutation, tài khoản, thiết bị hay kết quả step-up. Những chữ `PASS`/`BLOCK` ở fixture là **expected outcomes**, chưa chứng minh code thật đã chạy.

### A. Giải thích giới hạn của kỹ thuật

1. Obfuscation giúp điều gì và vì sao không thể giấu vĩnh viễn `MASTER_API_SECRET` nếu client cần dùng secret đó?
2. Phân biệt R8 code shrinking, optimization và identifier obfuscation; keep rule quá rộng gây rủi ro gì?
3. Vì sao test release variant quan trọng hơn chỉ chạy debug khi bật R8/strip symbols?
4. Một máy báo local `NO_OBVIOUS_SIGNAL` có chứng minh ứng dụng nguyên bản và user là chủ ticket không?
5. Một máy báo `SUSPECTED` có đủ để kết luận fraud và xóa local draft không?
6. Vì sao Play Integrity `PLAY_RECOGNIZED` không cho phép user B sửa ticket #42 của A?
7. Play Integrity standard `requestHash` và App Attest assertion `clientDataHash` liên quan chống thay đổi request thế nào?
8. Vì sao App Attest verified không đồng nghĩa iOS không bị jailbreak?
9. Khi `isSupported=false` hoặc dịch vụ attestation timeout, app và server nên dùng trạng thái nào và vì sao?
10. Nêu ít nhất ba bất biến **phải ở server**, không thể chỉ kiểm client.

### B. Đọc ma trận detector, tính độ nhạy

11. Trong lô 20 môi trường lab, TP, FP, FN, TN là bao nhiêu?
12. Tính **sensitivity** của local detector.
13. Tính **specificity**.
14. Tính **false positive rate**.
15. Tính **false negative rate**.
16. Tính **precision** trong đúng lô lab.
17. Có bao nhiêu trong tổng 20 môi trường bị gắn `SUSPECTED`, tỷ lệ bao nhiêu?
18. Có bao nhiêu môi trường modified bị bỏ sót? Vì sao chỉ đọc “7/20 báo nghi ngờ” không đủ?
19. Tại sao không ngoại suy precision 71,43% sang toàn bộ user production nếu prevalence khác?
20. Nếu user hợp lệ trên custom ROM bị nghi ngờ, UX/policy nào hợp lý hơn việc khóa vĩnh viễn?

### C. Giải timeline và idempotency

21. T5/T6, ticket #42 tăng revision từ đâu đến đâu? Tại sao client chưa biết chắc dù server đã commit?
22. T7 retry `op-a1` có tạo revision mới không? Phân biệt số HTTP attempts và số business effects của op này.
23. T8 B dùng thiết bị D-CERT có proof verified để sửa ticket của A: kết quả chính xác và nguyên nhân?
24. T9 D-CUSTOM app recognized/bound nhưng local suspected: outcome là gì? Có server mutation không?
25. T10 D-REPACK local no signal nhưng app integrity mismatch: outcome và bài học?
26. T11 iPhone I-APP hoàn tất `op-i1`: server revision cuối sau op này là bao nhiêu?
27. T12 I-NOSUPPORT khác “jailbreak đã được phát hiện” ở điểm nào? Step-up có được ghi thành công không?
28. T13 I-MOD có App Attest verified nhưng local suspected: điều đó mâu thuẫn không? Server làm gì?
29. T14 dùng lại proof của `op-a1` cho `op-a6` vì sao không hợp lệ dù account A có quyền với ticket #42?
30. T15/T16 `op-off1` local snapshot rev9 khi server rev10: đã gửi request/ACK chưa và rủi ro nào khi đồng bộ sau?
31. Đếm **số unique logical operations đã gửi server**, **HTTP mutating attempts** và **server committed effects** trong T0–T20.
32. Nếu tính cả `op-off1`, có bao nhiêu logical intents tất cả? Tại sao không cộng nó vào HTTP attempts?
33. Ticket #42 và #77 có revision cuối lần lượt bao nhiêu? Có bao nhiêu write vào #77?
34. Một retry cùng opId/bodyHash khác gì reuse token/proof cũ cho **operation khác**? Cần ledger nào?

### D. Kiểm thử và quyết định phát hành

35. Chọn ít nhất **15 ca AS-xx** có R8, root/jailbreak false-positive, App Attest, Play Integrity, 403, replay, offline, privacy và accessibility.
36. Viết test oracle cho “attestation hợp lệ nhưng resource authz denied”.
37. Viết test oracle cho App Attest unsupported và failure tạm thời, gồm bảo toàn local draft.
38. Soạn một thông báo UI tiếng Việt khi thao tác nhạy cảm cần thêm xác minh do môi trường không đáp ứng.
39. Nếu backend vẫn tin `deviceSecure` từ client, chỉ thêm nhiều phép kiểm local hoặc R8 có sửa được gốc lỗi không? Cần đổi kiến trúc gì?
40. T20 nên đưa ra verdict production gì? Hãy ghi rõ kết quả bài tập, giới hạn bằng chứng và các test phải chạy trước rollout.

### Bài cần nộp

- Sơ đồ trust boundary và bảng ba lớp: local heuristic, attestation verifier, server authz/idempotency.
- Bảng T0–T20 gồm account, device, `opId`, request/receipt, server rev và UI state.
- Ma trận nhầm lẫn của detector kèm sensitivity/specificity/FPR/FNR/precision có mẫu số.
- Phép đếm logical ops vs HTTP attempts vs committed effects **không gộp `op-off1` vào server calls**.
- Tối thiểu 15 ca AS-xx với status `NOT RUN` nếu chưa có test thật.
- Release memo nêu rõ `HOLD/INSUFFICIENT_EVIDENCE` và đường để có bằng chứng thật.

## 48. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự tính detector, quyền truy cập và số server effects</summary>

### 48.1. Kỹ thuật và trust boundary (câu 1–10)

**1.** Obfuscation đổi hình thức biểu diễn mã để tăng công phân tích, không thay cơ chế mã hóa/giữ secret. Một private key/API secret phải được app dùng sẽ xuất hiện ở thời điểm vận hành trong binary/memory/call path tùy bối cảnh; đặt bí mật cần bảo vệ trên backend và cấp credentials có scope/ngắn hạn.

**2.** R8 shrinking loại code không dùng, optimization thay đổi cấu trúc chạy, obfuscation rút ngắn identifier. Keep rule quá rộng làm giảm tối ưu, tăng binary size và có thể tăng startup/memory; cần rules tối thiểu theo reflection/library.

**3.** R8/strip symbols thường khác debug; lỗi reflection/serialization/dynamic entry points và crash symbolication chỉ lộ ở release. Cần mapping/dSYM đúng SHA/version.

**4.** Không. Local `NO_OBVIOUS_SIGNAL` chỉ là **không có dấu hiệu theo heuristic đã chạy**; không chứng minh app nguyên bản, OS sạch, user identity hay quyền tài nguyên.

**5.** Không. `SUSPECTED` là rủi ro để điều tra/step-up theo action, có false positive. Không tự kết luận người dùng gian lận, không xóa local draft hoặc khóa tài khoản vĩnh viễn.

**6.** `PLAY_RECOGNIZED` nói tới app identity theo Google Play, không nói user B sở hữu ticket #42. Server owner check phải trả 403.

**7.** Play Integrity standard `requestHash` và App Attest `clientDataHash` được tạo từ dữ liệu request/challenge phù hợp để server phát hiện proof bị áp sai nội dung, replay/tamper theo protocol. Cần canonical representation, freshness/nonce/counter policy và **không** đưa dữ liệu nhạy cảm thô vào field.

**8.** Apple không bảo đảm App Attest chứng minh OS chưa bị compromise; key/assertion verified là bằng chứng về app instance/key/request theo platform spec. Local jailbreak signal có thể nghi ngờ dù proof valid; cả hai chỉ là inputs risk assessment.

**9.** `UNSUPPORTED` hoặc `UNAVAILABLE` (nếu mạng/service lỗi), **không** gộp thành rooted/jailbroken hay SAFE. Với thao tác nhạy cảm: step-up hoặc defer/retry có bounded policy; vẫn giữ draft hợp lệ và hướng dẫn hỗ trợ.

**10.** Ít nhất ba invariants: (i) authn/token/user session, (ii) authz chủ sở hữu/role của ticket, (iii) idempotency/revision/concurrency, (iv) request-binding/freshness/nonce verified, (v) limits/fraud policy và audit. Client có thể hỗ trợ nhưng không thay server.

### 48.2. Phép tính detector (câu 11–20)

| Câu | Phép tính | Kết quả |
|---|---|---|
| 11 | TP/FN/FP/TN từ lab | **TP=5, FN=3, FP=2, TN=10** |
| 12 | Sensitivity = 5/(5+3) | **62,50%** |
| 13 | Specificity = 10/(10+2) | **83,33%** |
| 14 | FPR = 2/(2+10) | **16,67%** |
| 15 | FNR = 3/(3+5) | **37,50%** |
| 16 | Precision = 5/(5+2) | **71,43%** |
| 17 | Suspected = TP+FP=5+2 | **7/20=35,00%** |
| 18 | Modified bị bỏ sót = FN | **3/8 = 37,50%** |

**19.** Precision phụ thuộc **prevalence** trong mẫu; tỷ lệ 8/20 môi trường modified là do lab lựa chọn. Production có thể rất khác; không thể dùng `71,43%` làm xác suất mọi cảnh báo đều đúng với user thật.

**20.** Chọn cảnh báo không kết tội, hỗ trợ người dùng, xác minh bổ sung cho thao tác nhạy cảm và giữ đường local/offline đúng quyền. Xem lại threshold khi false positive cao. Không tự tước mọi chức năng hoặc xóa dữ liệu vì `SUSPECTED`.

**Ý nghĩa quan trọng:** Detector bỏ sót **37,5% môi trường modified trong chính lô lab**; dù nó phát hiện được 5/8 cases, vẫn **không** thể làm server authz và proof verification trở nên tùy chọn. Ngược lại 2/12 môi trường chuẩn bị cảnh báo nhầm cho thấy blanket block gây hại người dùng hợp lệ.

### 48.3. Timeline và số mutation (câu 21–34)

**21.** T6 `op-a1` commit ticket #42 **rev8→rev9**, receipt được ghi nhưng response mất. Client đang ở `UNKNOWN_OUTCOME` cho tới khi reconcile/nhận lại receipt; timeout không có nghĩa server rollback.

**22.** T7 retry cùng account/opId/bodyHash, backend trả receipt **rev9**, không commit rev10. `op-a1` có **2 HTTP mutating attempts, 1 logical operation, 1 committed effect**.

**23.** B trên D-CERT có token/play verdict hợp lệ vẫn **403** vì `owner(#42)=A`. Attestation không chuyển quyền tài khoản; server rev9 không đổi.

**24.** D-CUSTOM local `SUSPECTED`; token verified về app/request, nhưng device signal có rủi ro. Policy fixture yêu cầu **step-up**, chưa đáp ứng nên **0 mutation**.

**25.** D-REPACK local `NO_OBVIOUS_SIGNAL` nhưng app integrity mismatch; server **DENY**. Đây là ví dụ **false negative hoặc thiếu phạm vi** của heuristic local và lợi ích của verification độc lập.

**26.** I-APP hợp lệ với `op-i1` expectedRev9: backend commit ticket #42 **rev10**.

**27.** I-NOSUPPORT là App Attest không khả dụng theo `isSupported=false`, không phải bằng chứng jailbreak. Step-up **chưa hoàn tất** trong fixture nên không commit.

**28.** Không mâu thuẫn. App Attest assertion valid có thể cùng tồn tại với local jailbreak signal suspected; App Attest không bảo đảm OS sạch. Server `REQUIRE_STEP_UP` theo policy, không commit.

**29.** Proof ban đầu gắn vào **request `op-a1`**. `op-a6` là operation mới với body/nonce/action khác; request binding không đúng nên **DENY**, dù A vẫn sở hữu resource.

**30.** `op-off1` **chỉ local PENDING**, expectedRev9 theo snapshot cũ; không HTTP và không ACK. Nếu sync sau khi server rev10, cần kiểm revision; có thể trả **409 conflict** và UI phải xử lý, không tự overwrite. Chưa có 409 xảy ra trong T0–T20 vì chưa gửi.

**31–33. Kết quả kiểm toán:**

| Đại lượng | Cách tính | Giá trị |
|---|---|---|
| Logical ops **đã gửi server** | `op-a1`, `op-b1`, `op-a2`, `op-a3`, `op-i1`, `op-a4`, `op-a5`, `op-a6` | **8** |
| HTTP mutating attempts | `op-a1` ×2 + bảy op khác ×1 | **9** |
| Successful business effects | `op-a1` (T6), `op-i1` (T11) | **2** |
| Logical intents tính cả offline | 8 server-bound + `op-off1` local | **9** |
| HTTP requests của `op-off1` | Offline, chưa sync | **0** |
| Ticket #42 cuối | rev8→9→10 | **rev10** |
| Ticket #77 cuối | Không có mutation | **rev3** |
| Writes vào ticket #77 | Không có | **0** |

**34.** Retry cùng opId/bodyHash là **reconciliation một logical operation**, ledger trả receipt cũ sau kiểm account/resource scope. Reuse proof/nonce cũ cho **op khác** vi phạm request binding và bị reject; cần cả **integrity proof validator** và **idempotency ledger**. Chúng giải hai vấn đề khác nhau.

### 48.4. Chọn test, UX và release (câu 35–40)

**35.** Tập 20 ca gợi ý: `AS-01`, `AS-02`, `AS-07`, `AS-18`, `AS-19`, `AS-26`, `AS-32`, `AS-34`, `AS-41`, `AS-45`, `AS-47`, `AS-48`, `AS-52`, `AS-55`, `AS-57`, `AS-61`, `AS-64`, `AS-67`, `AS-75`, `AS-78`, `AS-79`, `AS-80`. Đây là **22 ca đề xuất** chưa được chạy; mặc định `NOT RUN`, không tự báo PASSED.

**36.** Arrange account B trên D-CERT, ticket #42 owner A, proof verified and correctly bound. Act B gửi POST/GET #42. Assert server trả **403**, không trả nội dung/receipt của A, #42 revision không đổi, client không hiển thị cached A, audit redacted. Không bỏ kiểm chỉ vì proof trust cao.

**37.** Với iOS `UNSUPPORTED`: UI có trạng thái tính năng không khả dụng, backend yêu cầu step-up/alternative policy, không gọi user bị hack; local draft vẫn lưu. Với `UNAVAILABLE` do mạng/service: retry/defer bounded, giữ PENDING, không báo server ACK. Cả hai phải có tests không xóa outbox và không cross-account cache.

**38.** Ví dụ thông báo:

> “Để hoàn tất thao tác này, ứng dụng cần xác minh bổ sung. Bản nháp của bạn vẫn được lưu trên thiết bị; hiện chưa đồng bộ với máy chủ. Bạn có thể thử lại khi kết nối ổn định hoặc liên hệ bộ phận hỗ trợ.”

Nội dung cần accessibility label, localization và CTA phù hợp. Không khẳng định jailbreak/root bị phát hiện nếu chỉ thiếu App Attest.

**39.** Không. Vấn đề là backend tin client-controlled Boolean. Phải **bỏ** cơ chế dùng `deviceSecure` làm quyền, chuyển sang server authn/authz, valid attestation/request binding ở các tác vụ cần, nonce/replay/idempotency, access scope và risk engine; obfuscation/local checks chỉ phụ trợ.

**40.** T20 **HOLD / INSUFFICIENT_EVIDENCE**, không phải báo hệ thống đã PASS hoặc đã phát hành. Chưa chạy thật R8/release tests, Play Integrity server verifier, App Attest attestation/assertion test vectors, 401/403, replay, device OS matrix, false-positive review, privacy/accessibility; cần chạy đầy đủ, ghi evidence và security approval trước rollout.

### Kết luận tự đánh giá

- **Obfuscation làm tăng chi phí phân tích, không xác lập ranh giới tin cậy.**
- **Root/jailbreak detector cho tín hiệu có thể sai, không chứng nhận người dùng gian lận.**
- **Play Integrity/App Attest tăng độ tin cậy của một số tín hiệu khi server verify đúng, nhưng không thay user authz hoặc data integrity.**
- Trong fixture, **9 HTTP mutating attempts** tạo đúng **2 business effects**, và **một local outbox operation** vẫn chưa gửi.
- Mô hình heuristic nhỏ có **FPR 16,67%** và **FNR 37,50%**; blanket blocking vừa có thể khóa oan vừa không ngăn được các ca bị bỏ sót.
- Quyết định phát hành thật là **HOLD** cho tới khi có bằng chứng triển khai/kiểm thử đúng build, server và OS.

</details>

## 49. Những phản mẫu khiến kiểm soát client tạo cảm giác an toàn giả

| Phản mẫu | Rủi ro | Cách đúng |
|---|---|---|
| “Đã R8 nên không ai đọc được API secret” | Secret vẫn nằm trong binary/runtime | Giữ secret trên server, scope credentials |
| “Tên class đã đổi, server API không thể gọi giả” | Endpoint vẫn có thể bị gọi | Authn/authz, request binding, rate limit |
| “Máy không root là máy an toàn tuyệt đối” | False negatives, client tampering | `NO_OBVIOUS_SIGNAL`, independent server enforcement |
| “Máy root chắc chắn là fraudster” | Khóa oan, làm mất dữ liệu | Risk-based policy, appeal |
| “Jailbreak detected thì xóa app data ngay” | Mất draft/ảnh/người dùng hợp lệ | Bảo toàn dữ liệu theo account, chỉ giới hạn tác vụ |
| “App Attest verified chứng minh iOS sạch” | Không kết luận được OS uncompromised tuyệt đối | Xem bằng chứng app instance/key + context |
| “Play Integrity basic=strong” | Sai semantics Android/version | Kiểm đúng label và conditions |
| “Play-recognized cho phép mọi API” | Thiếu resource authz | Server owner/role checks |
| “Client tự verify token rồi gửi `trusted=true`” | Client có thể giả kết quả | Server verifier + request binding |
| “Attestation valid nên bỏ MFA/step-up” | Không thay user identity | Action-specific authn/step-up |
| “Một root detector đủ mọi Android ROM” | OEM/custom ROM/QA khác nhau | Diverse device tests, `UNKNOWN` |
| “Không biết root cũng coi là không root” | Che availability/false negative | Distinct `UNAVAILABLE/UNKNOWN` |
| “Kiểm root một lần khi startup là đủ mãi” | Proof stale, state thay đổi | Fresh proof tại boundary nhạy cảm |
| “Quét mọi file/app/serial của máy lên server” | Privacy breach/scope creep | Minimize categories, retention |
| “Có VPN là malware” | Người dùng enterprise bị khóa oan | Không blanket block |
| “Phát hiện screen reader là tampering” | Trở ngại accessibility | Tôn trọng assistive tech |
| “Để debug bypass trong production cho QA” | Lỗ hổng authz | Test-only build/server environment |
| “R8 keep tất cả để app khỏi lỗi” | Mất lợi ích optimize, che lỗi cấu hình | Narrow keep rules |
| “Không giữ mapping để mã bí mật hơn” | Khó điều tra crash/incident | Mapping/dSYM protected storage |
| “Cùng nonce proof dùng cho nhiều mutations” | Request-binding/replay weakness | Per-action verified proof, freshness |
| “HTTP 200 là server commit một lần” | Có thể duplicate hoặc response lost | Idempotency ledger + receipt |
| “Token hợp lệ thì bỏ kiểm ticket owner” | Cross-account data leak | Authorization independent |
| “Root signal nhẹ, backend tin nó để giảm step-up” | Attacker giả `NO_OBVIOUS_SIGNAL` | Server proofs và fraud signals |
| “Attestation outage=compromised device” | Mass lockout, false positives | Unavailable fallback/step-up/defer |
| “AppAttest keyId là ID người dùng” | Cross-account association | User-device instance mapping |
| “Đổi account nhưng giữ cache vì nhanh” | Lộ dữ liệu A/B | Scope + clearance |
| “Chỉ chặn emulator thì gian lận hết” | Emulator không đồng nghĩa malware | Correct threat model/real-device controls |
| “Pass 20 lab samples thì detector 100% accurate” | Nhầm mẫu số/confidence | FPR/FNR và test matrix |
| “Báo cáo 2 failed requests = 2 security breaches” | Không chứng minh compromise | Outcome/impact/evidence |
| “Release QA not run coi như PASS” | Không có bằng chứng | `INSUFFICIENT_EVIDENCE` |
| “Nhiều lớp anti-tamper thì khỏi patch backend” | Sai ranh giới tin cậy | Server enforcement bắt buộc |

**Cảnh báo:** `NO_OBVIOUS_SIGNAL` gửi từ client **không có tính xác thực độc lập**. Local `SUSPECTED` có thể khiến team chủ động tăng xác minh, nhưng không được dựa vào local `NO_OBVIOUS_SIGNAL` để giảm các kiểm tra quan trọng mà backend đáng lẽ phải thực hiện. Ưu tiên attestation được server verify, session risk và behavior signals đúng nguồn.

## 50. Checklist Android trước phát hành

### Build và code protection

- [ ] Release-like variant bật R8 shrink/minification theo policy; không chỉ thử debug.
- [ ] Keep rules hẹp đúng library/framework dùng reflection/serialization.
- [ ] Không giữ private backend secrets trong source/assets/resources/native binary.
- [ ] Dependency/SBOM/signing keys và Play release signing được bảo vệ độc lập R8.
- [ ] Không có `DEBUG_FORCE_TRUSTED` hay hardcoded bypass token trong release.
- [ ] Mapping tương ứng build SHA/version code, crash traces deobfuscate đúng.
- [ ] R8 size/startup và SDK entry points được test trên thiết bị thật.
- [ ] Không quảng bá R8 như cryptography hoặc server authorization.

### Root/integrity/risk

- [ ] Root detector có `NO_OBVIOUS_SIGNAL/SUSPECTED/UNKNOWN`, không nhãn `SAFE`.
- [ ] Custom ROM/OEM/enterprise/QA emulator không bị coi fraud mặc định.
- [ ] Chỉ thu signals đủ cho threat model; không upload device inventory vô hạn.
- [ ] Play Integrity verdict được backend decode/verify theo API hỗ trợ.
- [ ] `requestDetails`/`requestHash` hoặc `nonce` đối chiếu action/request.
- [ ] App identity/signing/package và device labels được đọc đúng Android version.
- [ ] `PLAY_RECOGNIZED` không tự cấp quyền; backend kiểm user/resource.
- [ ] Không cache verdict lâu tùy tiện; proof freshness theo policy.
- [ ] `UNEVALUATED`, API error, unsupported distribution không tự gộp fraud.
- [ ] Có xử lý quota, outage, timeout, latency và retry bounded.
- [ ] High-value action có server decision và đường step-up khi cần.
- [ ] Nếu root signal bị giả/mất, server vẫn không trả ticket account khác.
- [ ] Backend replay/idempotency/revision kiểm độc lập integrity token.
- [ ] Offline draft/outbox giữ nguyên khi attestation thất bại hoặc process death.

### Test và UX

- [ ] Các ca AS cho Android có status trên build/OS scope tương ứng.
- [ ] Negative 401/403, wrong binding, stale token, duplicate opId và cross-account chạy thật.
- [ ] Cảnh báo khi tác vụ bị giới hạn rõ, không kết tội user.
- [ ] TalkBack/font scaling/localization và đường support/appeal được test.
- [ ] Logs không chứa token, request body riêng tư hoặc device inventory quá mức.
- [ ] Policy có owner, version, audit và rollback an toàn.
- [ ] False-positive/false-negative có lab ground truth và sample counts.

## 51. Checklist iOS trước phát hành

### Binary và dữ liệu

- [ ] Swift/Obj-C release binary/stripping/optimization được thử trên iPhone phù hợp.
- [ ] dSYM/symbolication đúng build UUID và quyền truy cập được kiểm soát.
- [ ] Không hardcode server signing secrets hoặc lưu refresh token trong log/plaintext.
- [ ] Keychain/Secure Enclave được dùng theo threat model, accessibility và backup policy.
- [ ] Không xem code signing/symbol stripping là bảo đảm app không thể bị instrumentation.
- [ ] App đổi account thì cache, key association và queued work theo đúng user scope.

### Jailbreak/App Attest

- [ ] Jailbreak signals là heuristic có false positive/false negative.
- [ ] Không có `isJailbroken=false → secure` trong authorization.
- [ ] `DCAppAttestService.isSupported` được kiểm với fallback thiết bị không hỗ trợ.
- [ ] Key tạo theo per-user/device policy, key identifier lưu/khôi phục hợp lệ.
- [ ] Server challenge unique/single-use/time bounded và đúng account/action.
- [ ] Backend verify Apple attestation chain, App ID/bundle/team, key/challenge.
- [ ] Assertions được verify signature, authenticator data, counter, request binding.
- [ ] Không tin `clientVerified=true` hoặc kết quả client tự parse.
- [ ] Valid assertion không thay 401/403/revision/idempotency checks.
- [ ] Key của A không được tái dùng như quyền B trên cùng iPhone.
- [ ] App Attest `UNAVAILABLE` phân biệt `INVALID` và `UNSUPPORTED`.
- [ ] Jailbreak suspected cùng App Attest valid vẫn có risk policy rõ.
- [ ] Không sinh key hàng loạt cho mỗi tap/launch, tránh quota/lifecycle problems.
- [ ] Extension/App Clip/Simulator/Apple silicon được kiểm theo support matrix.
- [ ] Các ca AS-41 đến AS-80 có expected/actual evidence trên test builds.

### UX và privacy

- [ ] Cảnh báo không mô tả user là tội phạm; có localized step-up/help.
- [ ] VoiceOver/Dynamic Type và lưu draft dùng được khi thao tác nhạy cảm bị hạn chế.
- [ ] Không upload filesystem probes/app inventory/raw private content lên analytics.
- [ ] Development và production App Attest environments không bị trộn.
- [ ] Error/retry/audit logs có quyền truy cập và retention đúng policy.
- [ ] App Store build không chứa debug bypass hay endpoint staging nhạy cảm.

## 52. Checklist backend, QA và threat-model review

### Trust boundary và protocol

- [ ] Server bảo vệ mọi resource private bằng authn + authz độc lập client Boolean.
- [ ] Server authz kiểm resourceOwner, role, account scope và revocation.
- [ ] Token verifier nhận proof qua trusted backend integration, không tin client `"verified":true`.
- [ ] Play Integrity/App Attest verification dùng protocol hiện hành và test vectors.
- [ ] Expected app identity/certificate/team/bundle/package xác định theo environment.
- [ ] Request binding dùng canonical bytes, nonce/challenge/freshness đúng.
- [ ] Không đưa raw user data vào `requestHash`/attestation payload.
- [ ] App Attest public key/counter/key-user association có re-enroll/revoke policy.
- [ ] Replay/wrong action/different account/opId-body conflict bị reject.
- [ ] Same opId+same body after commit trả **same receipt**, không mutate lại.
- [ ] 401/403 chặn unauthorized resource dù proof verified.
- [ ] Offline queue không xóa khi network/attestation down.
- [ ] `UNKNOWN/UNSUPPORTED/UNAVAILABLE` được phân biệt, có bounded recovery.
- [ ] Security events redacted, không chứa raw tokens/PII quá policy.
- [ ] Rate limiting/abuse monitoring hoạt động độc lập attestation.

### Quality, accessibility và vận hành

- [ ] Threat model chỉ ra asset, attacker capability, required assurance và user impact.
- [ ] False-positive policy có owner, denominators, support/appeal.
- [ ] QA gồm certified Android, custom ROM/emulator, iPhone support matrix và relevant extensions.
- [ ] Detector có tests cho false positives/negatives, không tuyên 100% accuracy.
- [ ] User messages không kết tội, có CTA, localization, screen reader.
- [ ] R8 mapping/dSYM/dependency signing pipeline có kiểm quyền CI.
- [ ] Không có test-only bypass trong production.
- [ ] Release gate phân biệt `PASS/BLOCK/INSUFFICIENT_EVIDENCE`.
- [ ] Incident/rollback runbook có owner, phản ứng khi fraud hoặc mass false-positive tăng.
- [ ] Root/jailbreak status không thay authentication, ACL hoặc server validation.

## 53. Release gate và cách xử lý tình huống thực

Một bộ gate **ví dụ nội bộ** cho tính năng chống sửa app:

| Gate | Đủ điều kiện PASS | Khi không đạt |
|---|---|---|
| `SEC-AUTH` | 401/403, resource owner, revoked tokens được server enforce | **BLOCK** |
| `SEC-INTEGRITY` | Attestation verify/token binding/negative vectors đúng | BLOCK hoặc INSUFFICIENT |
| `SEC-REPLAY` | Wrong action/nonce reject; same opId receipt đúng | **BLOCK** |
| `SEC-SECRET` | No high-value secret hardcoded, no debug bypass | **BLOCK** |
| `SEC-DATA` | Draft/outbox recoverable, no cross-account cache | **BLOCK** |
| `SEC-FP` | Heuristic false positives đo được, không blanket block | HOLD nếu thiếu evidence |
| `SEC-A11Y` | Warning/help paths usable với accessibility | BLOCK nếu critical |
| `SEC-COMPAT` | Unsupported/unavailable/custom ROM/emulator paths rõ | HOLD/BLOCK theo scope |
| `SEC-OBS` | Audit minimal, no PII/token leak, monitoring owner | HOLD/BLOCK theo risk |
| `SEC-OPS` | Incident response, feature controls, safe rollback | HOLD |

**Các gate trên là ví dụ, không phải chính sách bắt buộc của Google/Apple hay một mức chấp nhận pháp lý.** Một lỗi truy cập cross-account, data loss hoặc debug bypass thật luôn phải được xử lý trước release; một lần service outage không tự là bằng chứng thiết bị bị tấn công.

### Khi có vấn đề ở production

- **Backend authz flaw/cross-account leak:** ngăn hành động liên quan, điều tra tác động, sửa backend, xem token/key revocation và nghĩa vụ thông báo.
- **Attestation service outage:** chuyển compatible fallback/step-up/defer, giữ draft, phân biệt availability với fraud.
- **False-positive spike:** pause rule mới, phân tích OS/device/OEM cohort, support appeals, version risk policy.
- **Replay/anomalous activity:** lưu event IDs pseudonymous, rate limiting và điều tra; không xóa user data.
- **Release-only R8 crash:** so mapping đúng build, sửa narrow keep rule; rollback nếu cần.
- **Proof verified nhưng sai owner:** sửa authz; thêm root check không giải quyết được.

### Ba trạng thái không được trộn

- **PASS:** chạy tests trên đúng build/OS/backend, đủ evidence.
- **BLOCK:** test fail hoặc vi phạm hard security/privacy/data integrity.
- **INSUFFICIENT_EVIDENCE:** chưa chạy, thiếu raw data, thiếu support matrix hay server test.

Ở fixture T20, dữ liệu là **giả định đào tạo**, nên verdict thực tế đối với phát hành production là **HOLD/INSUFFICIENT_EVIDENCE**, không được tuyên rằng app đã an toàn tuyệt đối.

## 54. Tài liệu tham khảo chính thức

Tài liệu dưới đây giúp xác minh hành vi SDK và xây dựng threat model phù hợp. Các đoạn Kotlin/Swift, enum và fixture trong bài là **mã giảng dạy chưa được build/chạy** trong repository được giao. Trước khi dùng production cần kiểm đúng Android Gradle Plugin, Android API, Google Play services, iOS/Xcode SDK, entitlement và verifier library version.

### Android / Google

- [Android Developers — About keep rules (R8)](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview): code shrinking, obfuscation, optimization và reflection.
- [Android Developers — Add keep rules](https://developer.android.com/topic/performance/app-optimization/add-keep-rules): các class/member giữ lại và phạm vi keep options.
- [Android Developers — Adopt optimizations incrementally](https://developer.android.com/topic/performance/app-optimization/adopt-optimizations-incrementally): build tối ưu release và debug R8 regressions.
- [Android Developers — R8 Configuration Analyzer](https://developer.android.com/topic/performance/app-optimization/r8-configuration-analyzer): phân tích keep rule tác động size/performance.
- [Android Developers — Play Integrity overview](https://developer.android.com/google/play/integrity/overview): standard/classic, request binding và tiered enforcement.
- [Android Developers — Play Integrity verdicts](https://developer.android.com/google/play/integrity/verdicts): `requestDetails`, app/device/account/environment signals.
- [Android Developers — Make a standard API request](https://developer.android.com/google/play/integrity/standard): `requestHash`, canonicalization và server verification.
- [Android Developers — Play Integrity setup](https://developer.android.com/google/play/integrity/setup): project/services support configuration.
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore): protected key material theo device capabilities.
- [Android Developers — App security](https://developer.android.com/privacy-and-security/security): permissions, storage và transport.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): production stability và monitoring.

### Apple / iOS

- [Apple Developer — DeviceCheck](https://developer.apple.com/documentation/DeviceCheck): `DCDevice`, App Attest, giới hạn chống fraud.
- [Apple Developer — Establishing your app's integrity](https://developer.apple.com/documentation/DeviceCheck/establishing-your-app-s-integrity): key generation, App Attest support và attestation.
- [Apple Developer — Validating apps that connect to your server](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server): server attestation/assertion verification.
- [Apple Developer — DCAppAttestService](https://developer.apple.com/documentation/devicecheck/dcappattestservice): `isSupported`, `generateKey`, `attestKey`, `generateAssertion`.
- [Apple Developer — Assessing fraud risk](https://developer.apple.com/documentation/devicecheck/assessing-fraud-risk): giới hạn của một tín hiệu đơn và đánh giá fraud.
- [Apple Developer — Security](https://developer.apple.com/security/): nền tảng bảo vệ thiết bị và app.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain-services): secure credential storage.
- [Apple Developer — Secure Enclave](https://developer.apple.com/documentation/security/secure-enclave): hardware-backed operations theo khả năng.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, hỗ trợ người dùng.

### OWASP và các nguyên tắc nền tảng

- [OWASP MASVS-RESILIENCE](https://mas.owasp.org/MASVS/11-MASVS-RESILIENCE/): obfuscation/anti-debug/anti-tamper là resilience layers, không thay thiết kế bảo mật.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security controls cho auth, storage, privacy, cryptography.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): phương pháp test reverse engineering resistance và runtime protections.
- [OWASP MASVS-AUTH](https://mas.owasp.org/MASVS/04-MASVS-AUTH/): authentication/authorization testing.
- [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): risk-informed authentication và assurance.

### Những câu cần hỏi trước khi copy một snippet bảo mật

1. API/version có còn đúng cho SDK/distribution hiện tại không?
2. Snippet này **chạy trên client hay server**? Bằng chứng verified bởi ai?
3. Có kiểm đúng app identity, user, resource, request content, nonce và freshness không?
4. Failure/unsupported có được tách khỏi “attack detected” không?
5. Cách xử lý 401/403/409, offline draft và rollback có được giữ không?
6. Có test vectors cho signature/chain/counter, không chỉ happy path không?
7. Có thu dư device inventory/token/PII không? User bị sai nhãn có đường hỗ trợ không?
8. Release build có thể phục hồi crash bằng đúng R8 mapping/dSYM không?

**Không tự viết verifier mật mã production chỉ dựa trên một đoạn mã rút gọn trong bài học.** Tích hợp đúng đặc tả và chạy security integration tests có reviewer phù hợp.

## 55. Kết luận

**Obfuscation, root detection và jailbreak detection đều có thể hữu ích — nhưng chúng làm tăng sức chống chịu và bổ sung tín hiệu rủi ro, không biến client thành môi trường đáng tin tuyệt đối.**

Mười nguyên tắc:

1. **Giả định client có thể bị quan sát và sửa đổi.** Không đưa quyết định authorization quan trọng vào một Boolean client tự báo.
2. **R8/obfuscation làm khó đọc mã, không mã hóa secret.** Cần backend secret management, key rotation và bảo vệ build pipeline.
3. **Root/jailbreak check chỉ là heuristic.** Có false positives, false negatives và phân phối OS/OEM/thiết bị khác nhau.
4. **Không phát hiện root không phải chứng minh OS sạch.** Client local có thể bị thay đổi hoặc không thấy tín hiệu.
5. **Play Integrity/App Attest có giá trị khi server xác minh.** Phải kiểm app identity, proof binding, freshness và các trường verdict phù hợp.
6. **Attestation không cấp quyền trên tài nguyên.** Authentication và authorization của account A/B vẫn bắt buộc.
7. **Replay và idempotency là hai kiểm soát khác nhau.** Một request được ký hợp lệ chưa chắc được phép lặp mutation.
8. **Offline draft phải được giữ bền vững.** `PENDING` không phải `ACKED`; integrity service outage không được làm mất intent.
9. **Tôn trọng privacy và accessibility.** Không quét/thống kê quá mức hoặc khóa oan tất cả custom ROM/jailbroken devices.
10. **Chỉ tuyên đủ điều kiện phát hành khi có bằng chứng thực.** Release build, server verifier, negative authz, test device matrix, audit và monitoring.

Trong fixture, local detector cảnh báo nhầm **2/12** môi trường chuẩn và bỏ sót **3/8** môi trường modified. App có attestation verified vẫn phải **403** khi user B yêu cầu ticket của A. Tổng **9 HTTP mutating attempts** chỉ tạo **2 server effects**, còn một operation offline giữ trạng thái local `PENDING` cho đến khi có thể xác minh và xử lý revision.

Câu hỏi đúng cho hệ thống bảo mật mobile không phải chỉ là “máy này root hay jailbreak?”. Nó là: **“Tài sản nào cần bảo vệ, bằng chứng nào có thể được máy chủ tự xác minh, user có quyền thực hiện hành động nào và hệ thống sẽ ứng xử ra sao khi tín hiệu không chắc chắn?”**

**Bảo mật bền vững nằm ở ranh giới tin cậy đúng, kiểm soát độc lập phía server và khả năng phục hồi an toàn — không ở một nhãn `deviceSecure=true`.**




