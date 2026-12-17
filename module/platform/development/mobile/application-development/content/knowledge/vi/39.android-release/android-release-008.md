# Kiểm tra signing, symbol hoặc mapping cần cho chẩn đoán lỗi

## Bối cảnh, phạm vi và kết quả học tập

Ứng dụng giả định **Kho Di Động** được xây dựng cho Android bằng Kotlin, Jetpack, Room và WorkManager. Nhân viên dùng camera để chụp chứng từ, lưu phiếu offline, sau đó đồng bộ với backend. Ứng dụng có một thư viện native C++ hỗ trợ xử lý ảnh, phát hành qua Google Play App Bundle và đôi khi cung cấp APK nội bộ cho kiểm thử. Phiên bản **5.2.0 (versionCode 520)** sau rollout phát sinh ba báo cáo:

- Trên máy cài từ Google Play, một API provider từ chối xác thực vì nhóm đăng ký **SHA-256 fingerprint của upload certificate**, không phải chứng chỉ **app signing** mà APK phân phối thật dùng.
- Android Vitals hoặc Crashlytics ghi exception dạng `at a.b.c(:87)`; tên class/method nguyên thủy không thể suy ra chỉ từ APK đã obfuscate. File `mapping.txt` của đúng build lại chưa được lưu.
- Một số thiết bị ARM64 gặp lỗi `SIGSEGV` trong `libimagecore.so`; báo cáo chỉ còn program counter và tên thư viện vì **native debug symbols** không tương ứng với binary đã phát hành.

Ba lỗi có gốc khác nhau: **identity/signing**, **R8 code mapping**, và **native ELF symbols/Build ID**. Nếu nhóm chỉ lưu file `app-release.aab` và xóa workspace sau CI, việc phân tích sự cố sau nhiều tuần có thể phải dựa vào suy đoán. Một bộ release artifacts đúng phải giúp truy ngược từ **một crash trên một phiên bản đang cài** đến **đúng binary, certificate, mapping và native symbols** mà không trao quyền đọc private keys cho người điều tra.

Bài nằm trong chương **Phát hành Android**, thuộc module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời, quyền, offline storage và background tasks, đồng thời đánh giá giải pháp đa nền tảng. Phần triển khai tập trung **Android release diagnostics**; khi nói tới Flutter, React Native, Unity hoặc Kotlin Multiplatform, cần xác minh thêm symbol/mapping của framework tương ứng. Không có ghi chú đặc biệt bổ sung. Số liệu, tên package, mã build, thư viện và dữ kiện tình huống ở đây **chỉ dùng để học**, không phải logs người dùng hoặc app thật.

Sau bài, học viên có thể:

1. Phân biệt **private signing key, public signing certificate, upload key, app signing key, Play publisher credential**.
2. Kiểm **APK signature, certificate fingerprints và sự liên tục danh tính** của đúng app/track, không nhầm AAB upload với APK được Play ký trên thiết bị.
3. Xác định **khi nào cần R8 `mapping.txt`**, cách lưu theo variant/versionCode/artifact digest, và cách dùng **R8 Retrace** để đọc stack trace đã obfuscate.
4. Xác định **khi nào cần native unstripped `.so`/debug symbols**; phân biệt ARM ABI, ELF Build ID, `SYMBOL_TABLE` và `FULL`.
5. Phân biệt **mapping để deobfuscate Java/Kotlin** với **NDK symbols để symbolicate C/C++** và các file nguồn gốc khác như source maps/Dart split-debug-info.
6. Thiết lập các bước CI **build → verify → archive → upload diagnostics → approval → publish**, ràng buộc artifacts với candidate được duyệt.
7. Điều tra crash, ANR và native tombstone theo **build identity, đúng symbol source, backend/OS cohort**; biết giới hạn khi thiếu evidence.
8. Bảo vệ signing keys, mapping, symbols, crash reports và PII theo **least privilege, retention, audit và incident procedure**.
9. Thực hiện 100 mục tiêu kiểm tra phát hành, sáu bài tập định lượng độc lập và checklist chẩn đoán để quyết định **PASS/FAIL/UNKNOWN**.

**Nguyên tắc cốt lõi:** Chữ ký chứng minh một phần **identity/integrity** của gói theo mô hình Android; mapping/symbols giúp **giải mã báo cáo lỗi**. **Có chữ ký đúng không có nghĩa đủ symbols; có symbols không sửa được sai signing; có mapping sai build còn nguy hiểm hơn không có mapping vì kết quả có thể đánh lừa người điều tra.**

## 1. Bản đồ các loại bằng chứng phát hành

### 1.1. Tài sản và mục đích riêng

| Tài sản | Dùng để | Cần khớp theo | Không làm được |
|---|---|---|---|
| **APK signing certificate** | Xác minh signer identity của APK tại thiết bị | Package, APK, OS signing scheme/lineage | Deobfuscate stack trace |
| **Play upload certificate** | Xác thực artifact nộp lên Play theo cấu hình app | App trong Play Console, upload artifact | Chứng minh fingerprint APK đã cài giống upload cert |
| **Play app signing certificate** | Chữ ký APK Play phân phối tới thiết bị | App + signing lineage/đường phân phối | Cung cấp C++ source lines |
| **Private signing key** | Ký artifact, phải giữ bí mật | Authorized signing operation | Nên chia sẻ cho QA để debug |
| **R8/ProGuard `mapping.txt`** | Khôi phục class/method/line Kotlin-Java đã đổi tên/optimize | **Đúng R8 output** của released variant/build | Symbolicate PC native trong `.so` |
| **Native unstripped `.so`/debug symbols** | Khôi phục function/source-line của lỗi ELF/NDK | **Đúng ABI, library, Build ID, offsets** | Phục hồi class đã bị R8 đổi |
| **Artifact hashes/provenance** | Ràng buộc commit, toolchain, output và bằng chứng | Digest của đúng binary/file | Tự chứng minh tests/security PASS |
| **Crash/ANR report** | Tín hiệu lỗi: stack, thread, device/OS | Release, variant, session, collector | Khẳng định nguyên nhân chỉ từ một frame |
| **dSYM iOS** | Symbolicate binary Apple native | Apple Mach-O UUID | Dùng thay Android ELF/NDK symbols |

Một app có thể cần đồng thời **R8 mapping cho Java/Kotlin** và **native symbols cho C/C++**. Nếu không dùng native code, kiểm soát NDK symbols là **N/A có bằng chứng**, không tự ép tạo file không có ý nghĩa. Ngược lại, một SDK bên thứ ba có thể nhúng `.so` dù nhóm không tự viết C++; inventory thư viện native vẫn cần thực hiện.

### 1.2. Chuỗi truy vết đúng

```mermaid
flowchart TD
    SRC["Protected source commit + locked dependencies"] --> BUILD["Android Release variant + AGP/R8/NDK toolchain"]
    BUILD --> AAB["Signed AAB upload artifact"]
    BUILD --> MAP["R8 mapping.txt + mapping metadata"]
    BUILD --> NDK["Unstripped native symbols + ELF Build IDs"]
    BUILD --> PROV["Artifact hashes and provenance manifest"]
    AAB --> PLAY["Google Play App Signing + track"]
    PLAY --> APK["Device-delivered signed APK splits"]
    APK --> REPORT["Crash / ANR / native tombstone"]
    REPORT --> CLASS{"Incident type?"}
    CLASS -->|"Java/Kotlin"| RETRACE["Find matching R8 mapping and Retrace"]
    CLASS -->|"Native C/C++"| SYMBOL["Match ABI and Build ID; symbolicate"]
    CLASS -->|"Install/API identity"| SIGN["Verify installed signing certificate"]
    MAP --> RETRACE
    NDK --> SYMBOL
    PROV --> RETRACE
    PROV --> SYMBOL
    PROV --> SIGN
```

**Điểm quan trọng:** APK được Play phân phối không nhất thiết có **cùng bytes/hash** với AAB upload vì Play tạo/signer APK splits. Liên hệ giữa chúng cần thông qua **release/version/Play artifact delivery evidence**, không dùng phép so SHA-256 của AAB với APK thiết bị để kết luận lỗi.

### 1.3. Tách “binary đang chạy” khỏi “source tag”

Một bản `v5.2.0` có thể tồn tại ở **nhiều artifacts**: internal flavor, production, hotfix, release rebuild hoặc artifact bị re-sign. Cùng marketing version không bảo đảm bytecode/mapping/native Build ID giống. Ít nhất phải ràng buộc:

- Application ID thực (ví dụ `com.example.warehouse`).
- Version code và version name của installed artifact.
- Channel/track/variant, build number, source commit.
- AAB/APK digest tại từng giai đoạn với nghĩa rõ ràng.
- Signing certificate fingerprint của **đúng phạm vi**: upload hoặc installed signer.
- R8 mapping digest và provenance ID.
- Native library list theo ABI và ELF Build ID.
- Collector/project ID, symbol/mapping upload status; approval cho production.

### 1.4. “Symbolication” và “deobfuscation” không đồng nghĩa hoàn toàn

- **Deobfuscation/Retrace:** khôi phục tên và frame Java/Kotlin sau khi R8/ProGuard đổi tên, inline và tối ưu dựa trên mapping.
- **Native symbolication:** kết hợp PC/native module load offset với symbol/unwind/debug info của ELF; có thể ra function hoặc source file/line tùy mức debug info.
- **Crash grouping:** collector ghép sự cố thành issue; một frame đã đọc được không bảo đảm grouping hoàn hảo, nhất là với Kotlin coroutines, R8 inlining hoặc native unwind bị thiếu.
- **Root cause analysis:** còn cần thời điểm, thread, trạng thái offline, quyền, thiết bị, backend và reproduction. Khôi phục tên function **không tự xác định nguyên nhân**.

### 1.5. Một release record tối thiểu

```json
{
  "candidateId": "ANDROID-RC-520",
  "applicationId": "com.example.warehouse",
  "versionCode": 520,
  "versionName": "5.2.0",
  "variant": "prodRelease",
  "channel": "production",
  "sourceCommit": "COMMIT_SHA_EXAMPLE",
  "agpVersion": "AGP_VERSION_EXAMPLE",
  "r8MappingSha256": "SHA256_MAPPING_EXAMPLE",
  "aabSha256": "SHA256_UPLOAD_AAB_EXAMPLE",
  "uploadCertificateSha256": "SHA256_UPLOAD_CERT_EXAMPLE",
  "playAppSigningCertificateSha256": "SHA256_APP_CERT_EXAMPLE",
  "nativeLibraries": [
    {
      "abi": "arm64-v8a",
      "name": "libimagecore.so",
      "elfBuildId": "ELF_BUILD_ID_EXAMPLE",
      "symbolsDigest": "SHA256_SYMBOL_PACKAGE_EXAMPLE"
    }
  ],
  "diagnosticEvidence": {
    "mappingArchived": true,
    "nativeSymbolsArchived": true,
    "collectorUploadStatus": "VERIFIED_IN_TARGET_PROJECT"
  },
  "policyVersion": "release-diagnostics-v1",
  "approvedForChannel": false
}
```

Mọi giá trị đều minh họa, **không phải một record được ký hoặc đã được xác minh**. Thuộc tính `approvedForChannel=false` cố ý nhắc rằng **có đủ symbols vẫn chưa được phép phát hành**. Hệ thống thật cần bảo vệ tính toàn vẹn provenance, scope actor, expiry và audit; một JSON do pull request tự khai `mappingArchived=true` không phải bằng chứng.

## 2. Android signing: xác minh đúng certificate, đúng artifact

### 2.1. Khóa ký, chứng chỉ và fingerprint

**Private key** là bí mật dùng tạo chữ ký; **public certificate** là thông tin định danh public key/signer được phép phân phối theo mô hình ký ứng dụng. **Certificate fingerprint** là digest của certificate, thường được báo dưới dạng SHA-256; nó **không phải secret**. Không yêu cầu copy private key vào laptop QA chỉ để đọc fingerprint.

Android có nhiều **APK Signature Schemes** được hỗ trợ theo phiên bản nền tảng (v1 JAR, v2, v3/v3.1, v4 phục vụ trường hợp khác). Không đặt gate “mọi APK phải có đủ v1, v2, v3, v4”: khả năng/scheme thích hợp phụ thuộc **min/max SDK, signing configuration, key rotation và đường cài đặt**. Kiểm APK trên OS/API levels mà sản phẩm thật hỗ trợ.

### 2.2. Google Play App Signing có hai vai trò key

| Vai trò | Ai thường giữ/sử dụng | Evidence cần kiểm |
|---|---|---|
| **Upload key/certificate** | Build/release team ký AAB rồi Play xác thực | Fingerprint trong Play app signing setup; đúng upload identity |
| **App signing key/certificate** | Google Play bảo vệ và dùng ký APK phân phối | Fingerprint của installed APK/Play app signing certificate |
| **Publishing API credential** | Service account có quyền release/track | Principal, app scope, track permissions |
| **APK sideload signer** | Bên phân phối APK ngoài Play | Certificate thực trong APK đó |

Upload key và app signing key **có thể khác**, đây là mô hình được khuyến nghị. Khi app dùng cùng key trong một số lịch sử cấu hình, cũng **không được mặc định** mọi dự án đều có fingerprint khác. Khi muốn đăng ký **OAuth/API provider fingerprint**, hỏi dịch vụ dùng fingerprint của **APK client đang chạy** hay upload artifact; với người dùng Play, thường cần **app signing certificate được Play dùng**. Đối chiếu [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing).

### 2.3. Lệnh kiểm APK: `apksigner verify`

```bash
# APK fixture đã ký, KHÔNG phải AAB. Chạy trên máy có Android SDK Build Tools.
apksigner verify --verbose --print-certs \
  "artifacts/warehouse-prod-release.apk"

# Khi cần kiểm khả năng xác minh trên dải SDK đã hỗ trợ:
apksigner verify --verbose --print-certs \
  --min-sdk-version 26 "artifacts/warehouse-prod-release.apk"
```

Kiểm **exit code** và signer certificate digests, cảnh báo verification, minSdk/schemes theo tài liệu của phiên bản Build Tools. `--print-certs` in certificate metadata chứ không in private key. Không chạy `apksigner sign` vào binary đã phê duyệt chỉ để lấy thông tin vì lệnh ký có thể **thay bytes/signature**. Đối chiếu [Android Developers — apksigner](https://developer.android.com/tools/apksigner).

### 2.4. AAB là bundle upload, không dùng `apksigner verify` như APK

Một Android App Bundle `.aab` là artifact **khác APK**. Đối với AAB, kiểm định dạng bundle/signature/producer theo công cụ phù hợp như **JAR signing verification** và bundle tooling, rồi kiểm Play upload receipt. Một lệnh minh họa cho JAR-style signature của AAB:

```bash
# Dùng cho AAB đã được ký theo cơ chế phù hợp; không phải kiểm APK device.
jarsigner -verify -verbose -certs "artifacts/app-prod-release.aab"

# Đọc public certificate được xuất an toàn (không phải private key):
keytool -printcert -file "certificates/upload_certificate.pem"
```

**Không suy** `jarsigner -verify` thành xác minh **installed APK app-signing identity**. Nếu ứng dụng do Play phân phối, phải đối chiếu **Play Console app signing certificate**, versionCode/track và installed APK; không so SHA256 của bundle upload với file split APK trên thiết bị.

### 2.5. Kiểm package, versionCode, minSdk và debuggable

Trước khi cho phép release:

1. Đọc applicationId đã đóng gói, không chỉ Gradle source vì flavors có thể override.
2. Đọc versionCode/versionName từ signed artifact và Store release record.
3. Kiểm `android:debuggable` của production phải theo policy (thông thường **false**).
4. Kiểm minSdk/targetSdk, build type, manifest merged và permissions.
5. Kiểm signing certificate/lineage, không dùng Debug keystore khi Play update cần release identity.
6. Với Dynamic Feature modules/asset delivery, kiểm artifact/module package và mapping/symbol provenance theo sản phẩm.
7. Nếu APK update không cài được do certificate mismatch, **điều tra signing trước** khi kết luận DB migration lỗi.

### 2.6. Key rotation khác với việc đổi tên file

Một keystore tên `release-2026.jks` không bảo đảm nó chứa đúng certificate. Đổi upload key hoặc app signing key qua cơ chế Play/Android khác nhau và có thể liên quan **signing lineage theo OS versions**. Một update bằng APK ký không tương thích có thể bị từ chối dù mapping native vẫn đầy đủ.

Sổ quản trị cần ghi **purpose, public certificate fingerprint, owner, scope, last rotation, recovery procedure**, không ghi private key vào tài liệu debug. Khi có compromise, xử lý **upload key reset, app signing key upgrade hoặc store API credential rotation** đúng loại tài sản, không đổi nhầm.

### 2.7. Cần kiểm chứng signing ở hai điểm riêng

```text
CI candidate:
    versionCode=520
    appId=com.example.warehouse
    upload-certificate fingerprint=U-52 (illustrative)
    signed-AAB digest=AAB-HASH-52

Play delivery:
    appId=com.example.warehouse
    versionCode=520
    app-signing certificate fingerprint=S-APP (illustrative)
    installed split APKs from Play delivery

Diagnostic expectation:
    U-52 may DIFFER from S-APP.
    The Play-signed installed app identity uses S-APP.
    AAB-HASH-52 is NOT a hash of on-device APK splits.
```

Nếu một external SDK dùng certificate pinning/package-signature validation mà vẫn đăng ký U-52 cho thiết bị Play nhận S-APP, API xác thực có thể lỗi. Giải pháp là **đăng ký đúng public certificate fingerprints theo phương thức phân phối** và kiểm native integration với nhà cung cấp; không xóa app, không xuất private signing key để “thử”.

## 3. R8 và `mapping.txt`: giải mã crash Kotlin/Java

### 3.1. R8 làm gì đối với release build?

Trong nhiều Android Release builds, R8 có thể:

- **Shrinking:** loại bỏ class/method/field không cần dùng theo phân tích.
- **Optimization:** inline, merge, viết lại code để cải thiện kích thước/tốc độ.
- **Obfuscation:** đổi tên class/method/field thành ngắn như `a.b.c`.
- **Resource shrinking** (một khâu liên quan của build pipeline theo phiên bản AGP) có thể loại resources không cần.

Stack trace trong ART/AndroidRuntime có thể dùng **tên lớp/phương thức sau tối ưu**. Một file `mapping.txt` do đúng R8 run tạo ra giúp khôi phục thông tin gốc khi công cụ có đủ metadata. Không được dùng một mapping từ build khác chỉ vì hai builds có cùng source Git tag: toolchain, rules, inputs hoặc optimization có thể thay đổi mapping.

### 3.2. Khi nào cần mapping?

| Cấu hình | Có cần `mapping.txt`? | Ghi chú |
|---|---|---|
| Release minify + obfuscate | **Có** cho stack Kotlin/Java dễ đọc | Lưu exact mapping của mỗi candidate |
| Release code shrink nhưng không obfuscate | Có thể vẫn hữu ích để phân tích transformations/inlining | Kiểm mapping output/thực tế |
| Debug không chạy R8 | Thường không có mapping tương ứng | Đừng giả mọi build sinh file |
| Native C/C++ crash | **Không đủ** | Cần ELF native symbols/Build ID |
| ANR với Java/Kotlin frames đã obfuscate | Hữu ích cho deobfuscation | Vẫn cần thread/timing context |
| Reflection/JSON breakage do obfuscation | Mapping giúp triage | Sửa keep rules/serialization policy |
| Flutter/Dart stack hoặc JS/Hermes stack | Không đủ khi lỗi thuộc Dart/JS | Thêm symbols/source maps của framework |

### 3.3. Ví dụ trace trước/sau deobfuscation

Trace đã obfuscate (giả định):

```text
FATAL EXCEPTION: DefaultDispatcher-worker-2
java.lang.IllegalStateException: receipt cannot be committed
    at a.b.c(SourceFile:87)
    at a.b.d(SourceFile:102)
    at kotlinx.coroutines.DispatchedTask.run(DispatchedTask.kt:104)
```

Với mapping **đúng build** và đủ thông tin, Retrace có thể trả:

```text
FATAL EXCEPTION: DefaultDispatcher-worker-2
java.lang.IllegalStateException: receipt cannot be committed
    at com.example.warehouse.sync.ReceiptSyncWorker.commitReceipt(ReceiptSyncWorker.kt:213)
    at com.example.warehouse.sync.SyncCoordinator.execute(SyncCoordinator.kt:97)
    at kotlinx.coroutines.DispatchedTask.run(DispatchedTask.kt:104)
```

Đây là **hai traces giả lập để minh họa**, không kết quả chạy Retrace thực. R8 inline một hàm có thể tạo nhiều frames hay frames mơ hồ; tên file/line có thể giới hạn nếu build không giữ metadata cần thiết. Công cụ Retrace dùng thông tin mapping, **không thể phục dựng chính xác giá trị biến cục bộ, thứ tự thực thi bất đồng bộ hoặc nguyên nhân nghiệp vụ chỉ từ trace**.

### 3.4. Nơi lấy mapping output

Trong dự án dùng Android Gradle Plugin, mapping thường nằm trong:

```text
app/build/outputs/mapping/<variant>/mapping.txt

Examples:
  app/build/outputs/mapping/release/mapping.txt
  app/build/outputs/mapping/prodRelease/mapping.txt
```

Tên thư mục thực phụ thuộc build flavors, modules, AGP và cấu hình toolchain. **Mapping có thể bị ghi đè khi build lại cùng variant**; CI phải **sao chép/bảo quản ngay trong release job** và tính SHA-256, không tin file còn trong workspace sau hôm sau. Với AAB, một số thông tin mapping có thể được **đóng gói/đưa tới Play Console theo AGP/version hiện hành**, nhưng đó không thay yêu cầu **archival copy và verification** cho crash collector/forensic nội bộ.

Đối chiếu: [Android Developers — Fix optimization problems](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization).

### 3.5. R8 Retrace command

Ví dụ sau yêu cầu Android SDK Command-line Tools đã có `retrace` và **mapping của chính version/variant gặp lỗi**:

```bash
# Linux/macOS, ví dụ đã được scrub PII khỏi crash report.
ANDROID_SDK_ROOT="/opt/android-sdk"
MAPPING="diagnostics/520/prodRelease/mapping.txt"
TRACE="diagnostics/520/prodRelease/stacktrace-redacted.txt"

"$ANDROID_SDK_ROOT/cmdline-tools/latest/bin/retrace" \
  "$MAPPING" "$TRACE"
```

Trong Windows dùng path/executable của toolchain phù hợp. Lệnh **đọc mapping và trace để viết kết quả ra stdout**, không ký hoặc sửa binary. Nếu Retrace version không tương thích với mapping metadata hoặc trace thiếu class/line, kết quả có thể không đầy đủ. Kiểm diagnostics/tool version theo Android SDK thực. Đối chiếu [Android Developers — R8 Retrace](https://developer.android.com/tools/retrace).

### 3.6. Chẩn đoán khi Retrace ra tên “trông hợp lý” nhưng sai

Một chuỗi lỗi thường gặp:

1. Crash thực ở `versionCode=520, prodRelease`.
2. Người điều tra lấy `app/build/outputs/mapping/release/mapping.txt` từ build đang có trên laptop (ví dụ `521, internalRelease`).
3. Retrace vẫn đổi vài tên class thành có vẻ có nghĩa.
4. Nhóm mở ticket nhầm function, sửa bug không tồn tại và **bỏ sót lỗi thật**.

**Gate đúng:** trước khi retrace, kiểm release manifest:

- `applicationId, versionCode, variant, sourceCommit`.
- `mapping.txt` digest nằm trong release record của **exact candidate**.
- Crash collector release/build tag, app versionCode và (nếu có) mapping ID.
- R8/AGP toolchain version cần thiết.
- Không dùng mapping được chọn chỉ bằng tên folder `latest`.

Nếu không chứng minh matching, phải gắn kết quả **UNKNOWN/UNVERIFIED**; không báo root cause “confirmed”.

### 3.7. Có cần keep rules để stack trace dễ đọc?

Không nên thêm rule kiểu `-dontobfuscate` cho toàn bộ production app chỉ vì thiếu quy trình mapping. Điều đó có thể tăng khả năng đọc stack trực tiếp nhưng làm thay hành vi/footprint tối ưu và không khắc phục việc thiếu provenance/symbols của native code.

Các keep rules nên có mục đích cụ thể:

- Runtime reflection/dynamic loading với classes/methods/fields theo tên.
- Framework serialization/DI/native callback cần metadata nhất định.
- JNI method names/entry points liên quan.
- Crash diagnostics metadata theo yêu cầu tool/framework.

Ví dụ:

```proguard
# Ví dụ tham khảo cho diagnostics; kiểm tương thích R8/AGP đang dùng.
-keepattributes SourceFile,LineNumberTable

# KEEP classes/members thực sự dùng qua reflection được định nghĩa
# bởi contract; KHÔNG giữ mọi class chỉ để tránh mapping management.
```

Luôn test **minified release variant**, không chỉ debug. Một bản debug hoạt động không chứng minh R8 không loại methods dùng qua reflection. Tham khảo [Firebase Crashlytics — Readable crash reports](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports) để hiểu yêu cầu SDK/tool versions, không copy keep rules ngoài context.

### 3.8. Khi mapping có ID hoặc metadata R8

Một số R8 mappings chứa metadata/marker như mapping identifier và version info để liên hệ artifact với dịch vụ symbolication. **Chỉ tin marker khi framework thực sự tạo nó và hệ thống đã xác minh mapping file provenance**. Marker có giá trị trợ giúp, không thể thay hash/signature verification. Không tự ghi một dòng `mapping-id=520` vào file rồi coi đó là ID cryptographic.

### 3.9. Kotlin coroutines, lambda, inline và grouping

Stack traces trong Kotlin có thể chứa:

- Suspend continuation và synthetic classes.
- Lambdas/inline functions đã optimize.
- Nhiều callbacks không nằm trên cùng call stack.
- Exception handling ngoài worker hoặc transaction boundary.
- SourceFile/line attributes bị giới hạn.

Retrace giúp **diễn giải tên/frame**, nhưng debugging vẫn cần **correlation ID an toàn**, operation state, retries, thread/dispatcher context và crash reproduction. Không log receipt body/token/GPS để có “bằng chứng tốt hơn”; dùng opaque IDs và trạng thái.

### 3.10. Mapping phải lưu bao lâu?

Tùy retention/support policy, bản release có thể còn được dùng nhiều tháng/năm sau khi Play rollout mới bắt đầu; production crash reports của bản cũ vẫn xuất hiện. Vì vậy retention không nên bằng lifetime của CI run cache (thường rất ngắn). Một chính sách thực tế xác định:

- Bao nhiêu thời gian bản cũ còn được hỗ trợ/được thiết bị chạy.
- Thời gian crash/support/incident evidence được giữ theo chính sách.
- Kiểm yêu cầu pháp lý/vận hành với bảo mật và quyền riêng tư.
- Mapping storage immutable, hạn chế access; có thể archive lạnh và purge có audit sau retention.
- Khi không còn file mapping, báo **không thể deobfuscate chính xác**, không chạy mapping khác để “có kết quả”.

## 4. Crash, ANR và lỗi ứng dụng: mapping nào giải được gì?

### 4.1. Java/Kotlin exception

Ví dụ `NullPointerException` hoặc `IllegalStateException` ở một Activity/Repository/Worker. Nếu code bị R8 obfuscate, dùng đúng mapping và Retrace. Sau đó kiểm:

1. Thread/coroutine và exception type.
2. Source frame top có phải original cause hay là wrapper/dispatch?
3. Device OS, app versionCode, rollout cohort và permissions.
4. DB/offline state, account session, WorkManager retry count.
5. Known regression từ dependency hoặc minified-only behavior.

### 4.2. ANR (Application Not Responding)

ANR có thể đến từ main thread bị block, binder calls, lock contention, I/O hoặc startup. Mapping giúp đọc tên class/method nếu trace obfuscate, nhưng ANR cần **toàn bộ thread states/time context** và lý do input dispatch/service timeout theo OS. Không chỉ đọc frame main thread rồi kết luận root cause. Một ANR sau Room migration dài có thể cần đo startup time, DB locks, file I/O và contention trên thiết bị.

### 4.3. Native crash

Với `SIGSEGV`, `SIGABRT`, memory corruption trong JNI/SDK `.so`, mapping R8 **không symbolicate địa chỉ native**. Cần symbols của **ELF library đang chạy**; kiểm ABI (arm64-v8a, armeabi-v7a, x86_64...) và Build ID. Nếu call stack chuyển JNI→Java, cả hai hệ dữ liệu có thể cần.

### 4.4. Crash service nhận report khác nghĩa local debugger

Các dịch vụ như **Play Console Android Vitals** và **Firebase Crashlytics** có thể thu thập/nhóm báo cáo khác nhau, khác nguồn dữ liệu, OS support và chính sách đồng ý. Một dashboard chưa hiện crash không chứng minh lỗi không xảy ra; có **processing delay, sampling, consent, SDK init, offline upload** và filter. Khi đánh giá release, đối chiếu với **số devices/sessions đủ điều kiện** và bên thu thập, không lấy hai dashboard khác nhau làm mẫu số tương đương.

### 4.5. Thiếu mapping là lỗi chẩn đoán, không nhất thiết lỗi installer

App đã được Play chấp nhận và người dùng cài được nhưng crash vẫn hiển thị tên `a.b.c`: installer/signing có thể đúng, còn **mapping upload/retention sai**. Ngược lại, app cài không được vì mismatch cert thì mapping đầy đủ **không sửa signature**. Phân loại đúng loại sự cố trước khi can thiệp:

| Triệu chứng | Đầu vào xác minh trước |
|---|---|
| Update bị từ chối | Signing, package, versionCode, Play channel |
| OAuth/API provider từ chối signature | Certificate fingerprint nào đang đăng ký và signer nào được cài |
| Java trace toàn tên ngắn | Exact R8 mapping + Retrace |
| Native trace chỉ PC/offset | ABI + ELF Build ID + native symbols |
| Reports không tới dashboard | SDK initialization, consent, network, collector config |
| ANR spike sau release | OS cohort, thread traces, app startup/DB/background |
| Crash khác giữa Debug và Release | Minify/optimization/configuration, release-only dependencies |

## 5. Native debug symbols: ELF, ABI, Build ID và tombstone

### 5.1. Vì sao native crash cần symbols riêng?

Một APK có thể chứa `lib/arm64-v8a/libimagecore.so` hoặc thư viện từ các SDK camera/image processing. Bản phát hành thường được **strip** một số symbol/debug sections để giảm kích thước. Một native crash report có thể chỉ chứa:

```text
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x0000000000000008
backtrace:
  #00 pc 000000000001a530  /data/app/.../lib/arm64/libimagecore.so
  #01 pc 000000000000f2c0  /data/app/.../lib/arm64/libimagecore.so
  #02 pc 00000000000abcd0  /apex/com.android.runtime/.../libart.so
```

Đây là **tombstone mẫu**, mọi địa chỉ được bịa. Nó cho thấy tín hiệu và PC offsets nhưng không cho biết function/source line của app vì report chưa symbolicate. File `mapping.txt` của R8 chỉ giúp với class/method thuộc code Java/Kotlin; **không phải bảng giải mã địa chỉ ARM64**.

### 5.2. ELF Build ID quan trọng hơn việc cùng tên `.so`

Hai bản build cùng tên `libimagecore.so` có thể có machine instructions khác nhau. Vì vậy symbol resolver nên kiểm:

1. **Tên module** và cấu trúc phân phối (app/base module/dynamic feature/SDK).
2. **ABI**: `arm64-v8a`, `armeabi-v7a`, `x86_64` ... theo artifacts hỗ trợ.
3. **ELF Build ID** nếu linker tạo ra và crash report/ELF có ghi.
4. **Library bytes/digest**, native toolchain/NDK và build flags.
5. Native symbol file/unstripped binary **khớp đúng compiled image**, không chỉ tên file.
6. Module load base/relative PC và unwind info khi công cụ cần.

Nếu Build ID của report khác Build ID của file symbols, **không dùng symbols đó để kết luận source line**. Tương tự, không áp symbol của x86_64 emulator cho crash arm64-v8a thật.

### 5.3. Mức symbol `SYMBOL_TABLE` và `FULL`

Android Gradle Plugin hỗ trợ cấu hình native debug symbol level cho Release variant:

| Mức | Mục đích | Trade-off |
|---|---|---|
| **Không cấu hình/không có symbols** | App có thể vẫn chạy | Native crash rất khó đọc |
| **`SYMBOL_TABLE`** | Cung cấp symbol/function names theo khả năng | Dung lượng nhỏ hơn, thường thiếu source lines |
| **`FULL`** | Thêm thông tin debug giúp hiện file/line | Debug artifact lớn hơn, có thể chứa source path/info cần bảo vệ |

Tham khảo [Android Developers — Include native symbols in your release build](https://developer.android.com/build/include-native-symbols). **FULL không bảo đảm mọi file/line có thể khôi phục**: thư viện prebuilt đã strip hoặc tối ưu compiler mạnh có thể không còn đầy đủ thông tin. Cần đánh giá kích thước, upload limits và quyền bảo vệ artifacts theo chính phiên bản AGP/Play đang dùng.

### 5.4. Gradle Kotlin DSL Release config minh họa

Ví dụ dưới đây dành cho dự án Android Gradle Plugin hỗ trợ DSL tương ứng:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            ndk {
                debugSymbolLevel = "FULL"
            }
        }
    }
}
```

**Lưu ý phiên bản:** cấu hình `isShrinkResources` và `ndk.debugSymbolLevel` có thể khác giữa các AGP/Kotlin DSL và các chế độ resource shrinking. Đoạn này **không thay cấu hình signing/SDK version**; triển khai phải đối chiếu `build.gradle.kts` thực. Nếu kích thước FULL quá lớn hoặc không cần source lines, cân nhắc `SYMBOL_TABLE`. Đừng phát hành native unstripped debug libraries trong APK chỉ để thuận tiện; thường giữ symbol package ngoài distribution binary.

### 5.5. Nơi lưu native debug symbols

Với AGP phù hợp và Android App Bundle, có thể cấu hình để **native debug symbols được đóng gói vào AAB** nhằm chuyển tới Play Console khi phát hành. Với APK workflow, plugin có thể tạo ZIP tại đường dẫn kiểu:

```text
app/build/outputs/native-debug-symbols/<variant>/native-debug-symbols.zip

Example:
app/build/outputs/native-debug-symbols/prodRelease/native-debug-symbols.zip
```

Đường dẫn phụ thuộc AGP, variant và module layout. **Không chỉ tin file tồn tại**; ZIP phải có đúng ABIs/libs, đủ symbol info và file hashes; với third-party prebuilt libraries đã strip, tool có thể **không trích được debug metadata**. Cần giữ local **unstripped symbols của chính build**, không chỉ upload service.

### 5.6. Cách xem ELF Build ID

Sử dụng NDK LLVM tools hoặc toolchain phù hợp:

```bash
# libimagecore.so là unstripped ELF test file; không cần private signing key.
llvm-readelf -n \
  "symbols/arm64-v8a/libimagecore.so"

# Với các thư viện đóng gói, kiểm kiến trúc/ELF header:
llvm-readelf -h \
  "symbols/arm64-v8a/libimagecore.so"
```

Tên lệnh có thể là `llvm-readelf` theo Android NDK location hoặc `readelf` khác; kiểm toolchain có sẵn. Xem **Build ID/architecture** rồi so với tombstone/report. Một số binary có thể không có Build ID theo thiết lập linker, khi đó cần **provenance/digest tương đương** và kết quả xác minh sẽ có mức tin cậy thấp hơn; không tự bịa Build ID.

### 5.7. Dùng `ndk-stack`

Android NDK cung cấp `ndk-stack` để symbolicate các stack trace native ở định dạng phù hợp khi có đường tới **unstripped shared libraries**:

```bash
# Lệnh minh họa, thư mục symbols chứa đúng .so unstripped của ABI gặp lỗi.
ndk-stack \
  -sym "symbols/arm64-v8a" \
  -dump "diagnostics/native-tombstone-redacted.txt"
```

Đầu vào tombstone cần giữ đủ lines/format mà tool parse; sanitize PII mà không làm mất module/PC/Build ID cần thiết. Nếu tool không tìm symbols hoặc Build ID không khớp, **không kết luận code đã được symbolicate thành công**. Với địa chỉ native riêng lẻ, `llvm-addr2line`/`llvm-symbolizer` có thể hỗ trợ sau khi **tính/hiểu offset và load address đúng**; đừng tùy tiện đưa absolute PC vào tool rồi coi file:line đúng.

### 5.8. NDK Build ID và symbol table khác Java mapping ID

| Đặc điểm | R8 Java/Kotlin | Native NDK/ELF |
|---|---|---|
| Loại code | DEX/bytecode sau shrink/obfuscate | Native machine code |
| Dữ liệu giải mã | `mapping.txt` | Unstripped ELF/debug symbols |
| Matching primary | Exact build/variant/R8 mapping digest | ABI + library + Build ID + digest |
| Tool | R8 Retrace/collector deobfuscation | ndk-stack/llvm-symbolizer/Play native symbols |
| Câu hỏi giải được | “a.b.c là method nào?” | “PC ở function/file:line nào?” |
| Không giải được | Load address/ARM assembly source | Obfuscated Kotlin method mapping |

Một Java exception ném ra từ JNI callback có thể cần **cả hai** loại bằng chứng. Nên giữ một release diagnostic manifest liên kết **APK/AAB, R8 map và native Build IDs** trong cùng candidate.

### 5.9. Native libraries của bên thứ ba

Giả sử app dùng SDK chụp ảnh đóng sẵn `libcameraengine.so`:

- Developer có thể không có unstripped symbols.
- Để có file:line, cần làm việc với vendor theo hợp đồng/chính sách.
- Việc `debugSymbolLevel="FULL"` trên app **không làm xuất hiện debug info đã bị vendor loại**.
- Ít nhất vẫn có thể lưu module name, ABI, Build ID, SDK version, crash signature để escalation.
- Nếu crash nằm trong library vendor, tránh dùng symbols của **version gần giống** để suy function.

Cần ghi **symbol coverage gap** trong release gate. Nếu native module cực kỳ quan trọng mà không có khả năng chẩn đoán, nhóm phải có acceptance/mitigation plan, không ghi `SYMBOLS_COMPLETE=true` sai thực tế.

### 5.10. Dynamic features và split APKs

Một Android App Bundle có thể phân phối **dynamic feature modules, ABI splits và resource splits**. Một người dùng có thể cài code native trong feature được download sau khi app hoạt động. Khi điều tra:

1. Xác minh **module name, versionCode, ABI, distribution state** và feature availability.
2. Tìm chính xác `.so`/DEX output của module phát hành trong candidate.
3. Không chỉ trích symbol file từ base app nếu crash ở dynamic feature.
4. Không giả APK của mọi thiết bị có cùng bytes hoặc library set.
5. Nếu feature thay đổi nhưng app version code giữ contract khác, kiểm khả năng xác minh theo Play delivery policy thực.

### 5.11. Tại sao không phát hành FULL symbols cho tất cả?

FULL debug info có thể chứa **source filenames/paths, function names, debug metadata** giúp chẩn đoán nhưng cũng mở rộng thông tin nội bộ bị lộ nếu artifact public. Phân biệt:

- **Release APK/AAB:** artifact dành cho cài đặt/upload; theo store rules, không nên nhét không cần thiết unstripped libraries.
- **Diagnostics symbol archive:** restricted, encrypted/controlled access, metadata với hashes/Build IDs.
- **Collector upload:** xác thực đúng project/app/version, vendor permissions và retention policy.
- **Security incident evidence:** cần log ai đã đọc/tải native symbols; không upload raw documents/tokens cùng symbol package.

Chọn `SYMBOL_TABLE` hay `FULL` theo nhu cầu **root cause analysis, size limit và security**. Một ngân sách lưu trữ hợp lý không nên đánh đổi bằng cách xóa symbols trước khi version còn hỗ trợ.

## 6. Play Console Android Vitals và Crashlytics: không nhầm nơi nhận mapping

### 6.1. Mỗi dịch vụ có một đường symbols riêng

| Nơi chẩn đoán | R8 mapping | Native symbols | Cần xác minh thêm |
|---|---|---|---|
| **Google Play Console / Android Vitals** | Có hỗ trợ nhận mapping cho app release; AAB có thể bao gồm mapping theo AGP | Native symbols từ AAB hoặc upload riêng theo format/platform | App package, versionCode, release track, upload/processing status |
| **Firebase Crashlytics** | Crashlytics Gradle plugin có thể tự upload mapping cho minified builds | NDK integration/task upload riêng theo setup | Firebase project/app ID, plugin versions, upload task, dashboard |
| **Internal crash service** | Cần tự triển khai mapping verification/Retace | Cần self-host symbol store và native unwind | Auth, retention, integrity, privacy |
| **Local logcat/tombstone** | Retrace thủ công với file đúng build | ndk-stack/LLVM với unstripped libs | Device OS, ABI, build version, data sanitization |

**Cài Crashlytics plugin không tự chứng minh Play Console đã có native symbols**, và việc AAB đã nộp Play không chứng minh Crashlytics đã nhận mapping. Hai nhà cung cấp có thể có **định dạng metadata, quyền upload, processing và thời gian nhận báo cáo khác nhau**.

### 6.2. R8 mapping trong Google Play

Đối với các cấu hình Android App Bundle/AGP hiện hành, mapping có thể được đưa vào bundle để phục vụ deobfuscation. Một APK-based/distribution khác có thể yêu cầu **upload thủ công** theo quy trình của Play Console. Do hành vi phụ thuộc AGP và hình thức phát hành, release gate nên kiểm:

1. Generated mapping có đúng source/variant.
2. Build artifact có mapping metadata theo cơ chế đang áp dụng hay không.
3. Play Console đã liên kết mapping tới **đúng versionCode/app**.
4. Sau processing, representative crash của bản test được deobfuscate.
5. Local archive giữ mapping riêng, bất kể Play đã có file.

Không ghi “mapping uploaded” chỉ vì artifact được tạo; cần **đọc được trạng thái ở đích nhận** hoặc verification tương đương.

### 6.3. Crashlytics R8 mapping upload

Theo tài liệu Firebase, plugin Gradle có thể phát hiện obfuscated builds và upload mapping; điều đó phụ thuộc **plugin versions, variant configuration và task execution**. Nếu `mappingFileUploadEnabled=false` trong release variant, báo cáo có thể vẫn obfuscated trên Crashlytics. Để kiểm:

- CI log đúng mapping upload task chạy trên candidate.
- Plugin/AGP/R8 version đáp ứng yêu cầu hiện hành.
- Firebase project/app ID đúng environment; staging không nhầm Production.
- Upload result/metadata khớp release build ID.
- Test crash synthetic của minified release hiện đúng Kotlin source name/line sau khi report xử lý.
- Không dùng một “test event” vô hạn ở production; có authorized test track/device.

Tài liệu: [Firebase — Get readable crash reports in Crashlytics](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports).

### 6.4. Crashlytics NDK không giống R8 mapping upload

Với NDK integration, Crashlytics có thêm SDK/plugin/NDK symbols upload tasks/requirements. Những thư viện native do **external dependencies hoặc custom CMake/ndk-build pipeline** tạo có thể không nằm ở vị trí plugin tự tìm. Khi thiếu:

1. Kiểm native symbols được sinh và lưu ở đâu.
2. Kiểm đúng ABI/Build ID.
3. Kiểm Crashlytics NDK configuration/task cho release variant.
4. Với external/vendor libraries, chỉ định symbol source đúng và có quyền dùng.
5. Kiểm upload status tại đúng Firebase project.

Tài liệu: [Firebase — Crashlytics Android NDK](https://firebase.google.com/docs/crashlytics/android/get-started-ndk).

### 6.5. Không so trực tiếp số ANR giữa dashboards

Play Vitals và Crashlytics có thể dùng **phương thức thu thập, reporting delay, OS support, consent và denominator khác**. Một dashboard hiển thị 42 ANRs, dashboard kia 28 ANRs không mặc nhiên nghĩa một bên bị thiếu 14 lỗi do mapping. Cần kiểm:

- **Observed sessions/users**, app versionCode/cohort, thời gian/timezone.
- Event collection mechanisms.
- Online/offline delivery, SDK initialization.
- Reporting aggregation/grouping.
- Consent/privacy settings.

Đo một chỉ số **theo chính nguồn và mẫu số của nó**; không cộng hoặc trừ raw counts từ hai hệ thống như hai cảm biến đồng nhất. Đối chiếu [Firebase — Crashlytics troubleshooting](https://firebase.google.com/docs/crashlytics/troubleshooting?platform=android).

### 6.6. Chẩn đoán tín hiệu ANR

Một báo cáo ANR có thể không cần mapping nếu app không obfuscate hoặc stack đã được deobfuscate, nhưng mapping vẫn nên lưu cho Release. Phân tích:

- **Main thread** đang block vào DB/IO/lock?
- Các worker/migration threads có giữ mutex lâu?
- OS API/permissions/foreground service lifecycle có thay do target SDK?
- Thời gian startup hoặc retry bursts sau app update?
- CPU/thermal/device storage/cohort?

Một stack trace có tên method rõ ràng **vẫn không chứng minh method đó gây ANR**; thường cần thread states/call chains, timing và reproduction.

### 6.7. Metadata/report privacy

Crash providers có thể thu:

- Stack traces, module names, app version, OS/device info.
- Breadcrumbs/custom logs, user IDs, network URLs.
- Exceptions với thông điệp có thể chứa phiếu/địa chỉ/GPS nếu app tạo.
- Screenshot/attachments tùy integration (không phải mọi dịch vụ đều tự thu).

Ứng dụng xử lý chứng từ/địa điểm cần **sanitize raw payload**, dùng opaque issue/operation IDs và retention/access control. Không gửi private signing keys, app customer data, access tokens hoặc raw documents chỉ để “đủ chẩn đoán”. Nếu sử dụng SDK mới, đánh giá data flow và disclosure theo quy định hiện hành.

## 7. Thiết kế release pipeline tạo bằng chứng chẩn đoán

### 7.1. Vị trí các cổng trong pipeline

```mermaid
flowchart TD
    PR["Untrusted PR validation: no production secrets"] --> REVIEW["Protected branch/tag + source review"]
    REVIEW --> TEST["Unit/integration/device tests; security/privacy checks"]
    TEST --> BUILD["Build exact prodRelease AAB on trusted runner"]
    BUILD --> MAP["Capture R8 mapping and hash"]
    BUILD --> NDK["Capture native symbols/Build IDs per ABI"]
    BUILD --> SIGN["Verify release signing/upload certificate"]
    MAP --> GATE{"All required diagnostics gates PASS?"}
    NDK --> GATE
    SIGN --> GATE
    GATE -->|"FAIL or UNKNOWN"| STOP["Hold candidate; investigate artifacts"]
    GATE -->|"PASS"| ARCHIVE["Immutable artifact + symbol archives/provenance"]
    ARCHIVE --> COLLECT["Upload mapping/symbols to intended collectors"]
    COLLECT --> STATUS{"Target service verification PASS?"}
    STATUS -->|"No"| HOLD["Block or exception per explicit release policy"]
    STATUS -->|"Yes"| APPROVE["Approve exact candidate/channel"]
    APPROVE --> PLAY["Publish staged release and monitor"]
```

**Không có một pipeline DSL duy nhất áp dụng cho mọi AGP/CI service.** Mục tiêu là **ràng buộc artifact ở mỗi biên**, không yêu cầu mọi nhóm chạy jobs theo thứ tự tĩnh. Symbol archiving và upload có thể chạy song song sau trusted build; release gate vẫn phải có đủ evidence theo policy trước promotion.

### 7.2. File nào phải được lưu ở đâu?

Một layout **minh họa bên trong artifact storage có access control**:

```text
android-releases/
  com.example.warehouse/
    520/
      prodRelease/
        candidate-manifest.json
        app-prod-release.aab
        upload-certificate-public.pem
        r8/
          mapping.txt
          mapping.sha256
        native/
          native-debug-symbols.zip
          arm64-v8a/
            libimagecore.unstripped.so
            build-id.txt
          armeabi-v7a/
            libimagecore.unstripped.so
            build-id.txt
        diagnostics/
          retrace-tool-version.txt
          symbol-upload-confirmation.json
          test-release-observation.json
```

Chỉ là cấu trúc ví dụ: **không lưu private keystore, password, Play API JSON secret hoặc PII** trong archive. File `mapping.txt` và unstripped ELF có thể chứa internal source metadata; phân quyền đọc nghiêm ngặt, mã hóa/lưu retention đúng policy. Với app không hỗ trợ armeabi-v7a, không tự tạo symbol path giả; ghi ABI inventory theo artifact thật.

### 7.3. Bắt buộc tính hash trước khi workspace biến mất

Ví dụ Bash trên runner được tin (không phải lệnh chạy trong bài):

```bash
set -euo pipefail

VARIANT="prodRelease"
AAB="app/build/outputs/bundle/prodRelease/app-prod-release.aab"
MAP="app/build/outputs/mapping/prodRelease/mapping.txt"
NATIVE="app/build/outputs/native-debug-symbols/prodRelease/native-debug-symbols.zip"

test -s "$AAB"
test -s "$MAP"
sha256sum "$AAB" "$MAP"

# Nếu app có native libs và diagnostic policy yêu cầu NDK symbols:
test -s "$NATIVE"
sha256sum "$NATIVE"
```

Đường dẫn biến thể phải được xác định bằng **CI artifact manifest hoặc task output thực**; AGP có thể thay output names. Với app **không có native code**, `test -s "$NATIVE"` không phải gate thích hợp: ghi **N/A (đã kiểm dependency tree/package không có ELF libs)**. Đối với app có native libs, chỉ ZIP tồn tại chưa chứng minh **mọi ABI/Build ID đúng**.

**Lưu ý shell:** `set -euo pipefail` giúp phát hiện nhiều lỗi thao tác, nhưng không tự đảm bảo logic kiểm và dữ liệu an toàn; pipeline commands của nhà cung cấp hoặc Windows PowerShell cần idioms khác.

### 7.4. Việc build lại không phải cách khôi phục exact mapping

Giả sử original release được build ngày T0, đến T1 cần mapping:

- Source Git SHA có thể giống nhưng R8/AGP/dependencies/toolchain/flags đã thay.
- Cache và dependency registry có thể phục vụ bản khác.
- Build timestamps/optimization nondeterminism hoặc environment có thể tạo output khác.
- Mapping local từ T1 **không tự khớp** với AAB đã phát hành T0.

Nếu muốn chứng minh rebuild tương đương, phải kiểm **binary/relevant dex/maps byte-level provenance và reproducibility** theo quy trình; thường cách bền vững hơn là **archive exact mapping tại T0**. Nếu không có, báo mức hạn chế điều tra; không đổ một file map ước đoán vào collector production.

### 7.5. Tách identity của symbols khỏi tên version

Một key lưu trữ tốt có các thành phần:

```text
applicationId
versionCode
buildVariant
sourceCommit
aabSha256
r8MappingSha256
nativeLibrary: abi + soname + ELF Build ID + symbolPackageSha256
collectorTargetProject
releaseChannel/track
```

Version code giúp tìm nhanh nhưng không đảm bảo đủ một mình. Một app có thể tồn tại các channels/build flavors dùng same versionCode trong môi trường khác, hoặc crash report bị gắn sai metadata. Một mã hash **được lưu ở nơi attacker có thể sửa** cũng không xác thực nguồn; dùng immutable/signature-protected manifest nếu threat model yêu cầu.

### 7.6. CI architecture trust boundaries

Tối thiểu chia:

| Pipeline domain | Nguồn code được chạy | Quyền | Output |
|---|---|---|---|
| **PR validation** | Chưa được duyệt, có thể có build scripts độc hại | Read-only/sandbox, no release signing/store tokens | Tests và reports bị giới hạn |
| **Protected candidate build** | Commit/tag đã review | Signing/build quyền tối thiểu | Exact artifact + mapping/symbols + digests |
| **Diagnostics upload** | Không cần chạy mã PR | Scoped collector project credentials | Upload confirmation, artifact associations |
| **Store publish** | Exact approved candidate | Restricted Play publishing credential | Track/version/rollout receipt |
| **Incident investigation** | Chỉ đọc, logs đã scrub PII | Read-only mapping/symbol archive | Retraced evidence, root-cause note |

Không đưa production keystore và Play publisher API key vào cùng một **public fork PR job**. Việc ẩn text secret trong CI logs không ngăn Gradle script độc hại đọc credential từ environment/network/keychain.

### 7.7. Kiểm ở bên nhận, không chỉ thấy upload task exit 0

Gate tốt nên có **ba lớp**:

1. **Generated:** mapping/symbols có trên CI, đủ size và schema/Build IDs.
2. **Archived:** bytes/digests nằm tại immutable storage, có thể tải lại đúng ID.
3. **Associated:** Play/Crashlytics **đã liên kết đúng app/variant/version** và có bằng chứng xử lý thành công.

Một `HTTP 200` của upload proxy hoặc một Gradle task exit 0 **có thể chỉ chứng minh request được nhận**, không chứng minh collector đã symbolicate báo cáo. Với dịch vụ hỗ trợ, dùng API/console status hoặc **synthetic test crash ở track nội bộ** (đúng consent/policy) để xác minh. Không gọi error tracker production bằng cách cố gây crash cho người dùng thật.

### 7.8. Giới hạn tự động hóa Play và bên thứ ba

Không phải API collector nào cũng công khai trạng thái chi tiết hoặc cho phép tự kiểm symbolication từ CI. Khi không có cách assert trực tiếp:

- Lưu upload request receipt, response, app/variant/build association.
- Định nghĩa `VERIFIED_UPLOAD_RECEIPT` và `SYMBOLICATED_TEST_EVENT` là **hai verdict khác nhau**.
- Cập nhật release gate theo rủi ro, đừng ghi “test event passed” nếu chưa chạy.
- Duy trì local retrace/ndk-stack có thể dùng khi dashboard chậm.
- Có người chịu trách nhiệm hậu kiểm symbol coverage sau rollout.

### 7.9. Khi symbols upload lỗi, có phát hành không?

Tùy policy và mức rủi ro: một ứng dụng có native code xử lý chứng từ quan trọng và đang rollout lớn có thể quy định **native symbols association là hard gate**. Với bản chỉ Kotlin và đã có verified R8 mapping, native symbols có thể **N/A**. Khi Play/collector tạm outage nhưng archive đầy đủ, team có thể định nghĩa **explicit exception** cho một noncritical channel với expiry/owner và follow-up, **không tự fail-open** cho Production.

Nếu **signing identity sai**, không dùng symbol availability làm lý do bypass: app có thể cài không đúng, API auth lỗi hoặc phá upgrade path. Signing là hard correctness/security gate độc lập.

## 8. Kotlin/Gradle ví dụ: kiểm đầy đủ “release diagnostic bundle”

### 8.1. Policy evaluator thuần cho release metadata

Một policy evaluator không cần truy cập keystore; nó nhận **evidence đã được verifier tin cậy xác thực**. Mô hình dưới đây có ba trạng thái:

```kotlin
enum class Verdict { PASS, FAIL, UNKNOWN, NOT_APPLICABLE }

data class DiagnosticEvidence(
    val applicationId: String,
    val versionCode: Long,
    val variant: String,
    val aabSha256: String,
    val uploadCertVerified: Verdict,
    val installedSignerModelVerified: Verdict,
    val r8Enabled: Boolean,
    val mappingVerified: Verdict,
    val nativeLibrariesPresent: Boolean,
    val nativeSymbolsVerified: Verdict,
    val provenanceVerified: Verdict,
    val collectorAssociationVerified: Verdict
)

data class ReleaseDiagnosticGate(
    val allowed: Boolean,
    val reasons: List<String>
)

fun decideDiagnosticGate(e: DiagnosticEvidence): ReleaseDiagnosticGate {
    val reasons = mutableListOf<String>()
    if (e.applicationId.isBlank()) reasons += "missing_app_id"
    if (e.versionCode <= 0) reasons += "invalid_version_code"
    if (e.variant.isBlank()) reasons += "missing_variant"
    if (e.aabSha256.isBlank()) reasons += "missing_aab_hash"

    fun requirePass(label: String, verdict: Verdict) {
        if (verdict != Verdict.PASS) {
            reasons += label + "_" + verdict.name.lowercase()
        }
    }

    requirePass("upload_certificate", e.uploadCertVerified)
    requirePass("installed_signer_model", e.installedSignerModelVerified)
    requirePass("provenance", e.provenanceVerified)
    requirePass("collector_association", e.collectorAssociationVerified)
    if (e.r8Enabled) {
        requirePass("r8_mapping", e.mappingVerified)
    } else if (e.mappingVerified != Verdict.NOT_APPLICABLE) {
        reasons += "unexpected_mapping_policy"
    }
    if (e.nativeLibrariesPresent) {
        requirePass("native_symbols", e.nativeSymbolsVerified)
    } else if (e.nativeSymbolsVerified != Verdict.NOT_APPLICABLE) {
        reasons += "unexpected_native_policy"
    }
    return ReleaseDiagnosticGate(
        allowed = reasons.isEmpty(),
        reasons = reasons
    )
}
```

Đây là **domain demo**. Những booleans `r8Enabled`/`nativeLibrariesPresent` phải được suy từ **kiểm package/build outputs và configuration đã xác minh**; nếu để PR tự viết `nativeLibrariesPresent=false` thì attacker có thể né gate. `Verdict.PASS` phải đến từ **trusted verification**, không từ một unsigned JSON. Policy thực còn cần source commit, channel, release approval, timestamp và signature/identity checks. Không dùng evaluator này thay việc chạy `apksigner`, Retrace hoặc ELF Build ID inspection.

### 8.2. Test thuần phủ định quan trọng

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReleaseDiagnosticGateTest {
    private fun valid() = DiagnosticEvidence(
        applicationId = "com.example.warehouse",
        versionCode = 520L,
        variant = "prodRelease",
        aabSha256 = "example-aab-digest",
        uploadCertVerified = Verdict.PASS,
        installedSignerModelVerified = Verdict.PASS,
        r8Enabled = true,
        mappingVerified = Verdict.PASS,
        nativeLibrariesPresent = true,
        nativeSymbolsVerified = Verdict.PASS,
        provenanceVerified = Verdict.PASS,
        collectorAssociationVerified = Verdict.PASS
    )

    @Test
    fun allEvidenceVerified_isEligibleForDiagnosticGate() {
        assertTrue(decideDiagnosticGate(valid()).allowed)
    }

    @Test
    fun missingMapping_isNotEligible() {
        val result = decideDiagnosticGate(
            valid().copy(mappingVerified = Verdict.UNKNOWN)
        )
        assertFalse(result.allowed)
        assertTrue(result.reasons.contains("r8_mapping_unknown"))
    }

    @Test
    fun missingNativeSymbols_isNotEligibleForNativeRelease() {
        val result = decideDiagnosticGate(
            valid().copy(nativeSymbolsVerified = Verdict.FAIL)
        )
        assertFalse(result.allowed)
    }

    @Test
    fun signerMismatch_blocksEvenWhenSymbolsPass() {
        val result = decideDiagnosticGate(
            valid().copy(installedSignerModelVerified = Verdict.FAIL)
        )
        assertFalse(result.allowed)
    }
}
```

Các tests này không kiểm chữ ký thật; chúng kiểm **logic ra quyết định sau khi verifiers đã sinh evidence**. Một test khác phải chứng minh `mappingVerified=PASS` chỉ khi đúng **mapping digest/provenance** của released build. Nếu nâng Kotlin/JUnit phiên bản khác, điều chỉnh imports và `copy` semantics theo code thật.

### 8.3. AAB, mapping, NDK outputs có lifecycle khác nhau

Với Gradle, `bundleProdRelease` có thể xuất AAB và R8 mapping (nếu minify), native symbol ZIP theo `ndk.debugSymbolLevel`. CI tasks còn có thể tự upload mapping theo plugin Crashlytics:

```text
Code commit and dependencies
          |
          +-- prodRelease build and tests
          |
          +-- signed AAB (upload artifact)
          |
          +-- R8 mapping.txt (exact variant/run)
          |
          +-- native debug symbols / ELF IDs
          |
          +-- Play/Crashlytics upload jobs (independent destinations)
          |
          +-- protected release archive and approval
```

Không mặc định mọi plugin tự chạy symbol upload khi chạy `bundleProdRelease`. Kiểm task graph và logs theo plugin version. **Không để đích collector/project tùy ý lấy từ untrusted PR input**, vì mapping/source metadata có thể bị lộ.

### 8.4. Native coverage policy

Một kiểm tra đầy đủ cần liệt kê:

```text
Distributed native libs (from AAB/APK modules):
  arm64-v8a/libimagecore.so
  arm64-v8a/libcompression.so
  x86_64/libimagecore.so

Available native symbols:
  arm64-v8a/libimagecore.so (Build ID MATCH)
  arm64-v8a/libcompression.so (Build ID MATCH)
  x86_64/libimagecore.so (Build ID MISSING)

Diagnostic gate:
  If all supported ABIs/libraries require symbol coverage:
      FAIL: x86_64 missing exact Build ID match.
  If x86_64 is not distributed to supported users:
      Evidence must prove N/A, not assume it.
```

Một ZIP có 2/3 libraries **không đạt 100% coverage** nếu policy yêu cầu toàn bộ distributed libraries. Không thay file x86_64 từ build mới chỉ vì cùng tên.

### 8.5. Unit/harness khác production CI

Một CI có thể dùng **synthetic APK** với test signing key và giả lập crashes để kiểm pipeline, nhưng chỉ **Production signing job** được phép dùng upload key/Play publisher credentials. Không đưa private keys hoặc Store API credentials vào JUnit/instrumented tests. Tách môi trường:

- Code/review check không có production secrets.
- Debug/staging crash tests dùng riêng Firebase/Play internal project khi được phép.
- Protected release signing, mapping/symbol archiving và production collector upload.
- Investigator role chỉ đọc đúng release evidence, không có quyền ký/upload.

Nếu build variants dùng cùng `versionName`, dùng **application ID + versionCode + variant + artifact digest**, không chỉ label trên dashboard.

## 9. Vận hành release và điều tra lỗi theo đúng bản phát hành

### 9.1. Có những “gate” nào?

| Gate | Câu hỏi quyết định | Nếu FAIL/UNKNOWN |
|---|---|---|
| **Identity/signing** | AAB/APK có đúng package, versionCode và certificates theo kênh? | Chặn release; điều tra trước khi phân phối |
| **R8 mapping** | Build minified có exact mapping đã archive/digest? | Không có khả năng retrace tin cậy |
| **NDK symbols** | Mọi distributed native libs quan trọng có symbols đúng ABI/Build ID? | Native crash diagnostic coverage thiếu |
| **Collector upload** | Play/Crashlytics đã nhận và associate đúng app/build? | Giữ evidence, retry/owner xử lý theo policy |
| **Functional/integration** | Camera, offline DB, outbox, background, auth tests đạt? | Chặn; signing đúng không khắc phục bugs |
| **Security/privacy** | Không lộ private keys/PII và SDK data collection được duyệt? | Hard security/privacy blocker |
| **Artifact provenance** | Tests, symbols, signing và publish cùng candidate? | Chặn artifact substitution |
| **Approval/channel** | Đúng actor đã duyệt đúng hash/track? | Không có quyền publish |
| **Rollout runtime** | Crash/ANR, business failures và privacy signals trong limits? | Pause/mitigate, không tự downgrade app đã cài |

Các gates này **cần owner và expected oracle**. Một file tồn tại không tự PASS cho gate tính tương thích; một upload task exit 0 không tự PASS cho collector processing. Nếu policy của project chấp nhận ngoại lệ không-critical, phải có **expiry/scope/approval**, không dùng ngoại lệ cho identity compromise hoặc unauthorized data leakage.

### 9.2. Chọn crash report bằng metadata

Khi nhận báo cáo từ hỗ trợ:

1. Xác định **application ID, installed versionCode, versionName, OS/API level và ABI**.
2. Xác định **installation channel**: Play production/internal track hay sideload/test.
3. Xác định exception kind: Java/Kotlin, ANR, native C/C++, installer/signing/API auth.
4. Lấy **release candidate record** đúng app/variant/versionCode và đúng artifact identity.
5. Với Java/Kotlin: dùng exact R8 mapping; nếu map đã upload, đối chiếu dashboard source frame.
6. Với native: tìm module/ABI/Build ID, unstripped ELF symbols hoặc native symbols package.
7. Kiểm report được scrub PII và access theo role.
8. Phân tích **root cause** bằng reproduction/hypotheses, không dừng ở function name.

### 9.3. Crash khi chạy WorkManager sau cập nhật

Một tình huống phổ biến trong ứng dụng mobile: bản mới rename Worker class hoặc thay DI/Room schema. WorkManager có persistent work từ bản cũ, sau update job tái hoạt:

- Crash Java/Kotlin có thể bị R8 obfuscate → cần mapping đúng 520.
- Native SDK xử lý ảnh có thể crash trong worker → cần ELF symbols.
- Job được gọi lại không đồng nghĩa dữ liệu đã sync → cần **business outbox/ACK**.
- Nếu user A logout, B login, report cần **ẩn identity** nhưng investigation phải kiểm account isolation.
- Không viết log token, ảnh, địa chỉ hoặc GPS để suy lỗi.

Sau khi retrace, test đặc biệt quan trọng là **old installed build→new release**, giữ pending outbox/job queue và offline files. Một fresh install 520 trên máy sạch không tạo đúng worker/state cũ nên có thể không tái hiện lỗi.

### 9.4. Crash khác giữa device ARM64 và emulator x86_64

Nguyên nhân có thể là:

- Native library implementation/build flags khác theo ABI.
- JNI memory bug phụ thuộc architecture/allocator.
- Dynamic feature có native `.so` chỉ phân phối cho ARM64.
- Vendor SDK có symbol coverage không đồng đều.
- Android OS/driver/device-specific factors.

Không gửi x86_64 symbols cho ARM64 PC dù tên `libimagecore.so` trùng. Đầu tiên match ABI/Build ID, sau đó reproduction trên đúng nhóm thiết bị hoặc tương đương. Một tệp symbol FULL cho một ABI **không phải coverage cho tất cả ABIs**.

### 9.5. Rủi ro dùng `mapping.txt` sai phiên bản trong incident

Điều tra crash với wrong mapping có thể:

- Chỉ ra method không tồn tại trong released binary.
- Trả file/line sai làm team thay code không gây lỗi.
- Làm dedup/grouping sai nếu collector nhập mapping không tương ứng.
- Dẫn đến đóng incident sớm.

Một dashboard hiển thị tên class “đọc được” **không chứng minh đã ghép đúng mapping**. Gate cần reference đúng artifact version/build/digest; khi nghi mapping sai, giữ raw obfuscated trace, tải lại exact archive, retrace nội bộ và so metadata.

### 9.6. Rollout metrics cần mẫu số

| Metric | Phép đo hữu ích | Giới hạn |
|---|---|---|
| Crash sessions | Failed sessions / observed sessions | Một session có thể nhiều crash events |
| Crash-free users | Users without crash / observed users | Khác với crash-free sessions |
| Native symbol coverage | Matched native libs/Build IDs / distributed native libs requiring symbols | Files có thể phân phối ở nhiều modules/ABIs |
| R8 mapping coverage | Minified releases with verified mapping / minified releases in scope | Không đo chất lượng mã |
| Symbol upload coverage | Correctly associated uploads / required collector targets | HTTP response chưa chắc xử lý xong |
| Release signing coverage | Candidates passing signer policy / candidates reviewed | Không thay code correctness |
| ANR rate | ANRs theo định nghĩa source / eligible sessions or users | Sources khác nhau không cộng thẳng |
| Outbox success | ACK-confirmed operations / eligible operations | Không phụ thuộc map/symbol riêng |

Tỷ lệ không có **tử số, mẫu số, time window, cohort và nguồn data** dễ gây kết luận sai. Với các **hard blockers như signature mismatch, confirmed privacy leak hoặc mất phiếu offline**, không lấy 99% test pass để cho phép mở rollout.

### 9.7. Rollback và hotfix

Dừng Play staged rollout **không tự hạ phiên bản** trên thiết bị đã cài. Khi phải hotfix:

1. Giữ source/AGP/R8/NDK và artifact evidence của **bad build** để điều tra.
2. Tạo **hotfix candidate mới**, versionCode tăng, signing identity/lineage đúng.
3. Sinh **mapping.txt và native symbols mới từ hotfix build**, không dùng lại file của bad build.
4. Test **bad build→hotfix** với DB/outbox/files còn tồn tại.
5. Review security/privacy, signing, symbol provenance và approvals.
6. Publish staged/track phù hợp, giám sát cả bad cohort lẫn hotfix cohort.

Ngay cả khi chỉ đổi một dòng Kotlin, R8 mapping có thể thay. **Không copy mapping của 520 sang hotfix 521** chỉ vì cùng ứng dụng và cùng crash fix.

### 9.8. Khi ứng dụng không dùng native code?

Một số app thuần Kotlin/Java không có `lib/*.so`. Tuy nhiên:

- Kotlin/Java/JNI dependencies có thể nhúng native libs.
- Analytics/cryptography/image-processing SDKs có thể có `.so`.
- Flutter/Unity/React Native app thường có native/framework runtimes.

Kiểm bằng artifact inspection, không tin tuyên bố “team chưa viết C++”. Nếu thực sự không có native libs trong sản phẩm phân phối, ghi `NATIVE_SYMBOLS=N/A, reason=no distributed ELF libs`. **N/A có chứng cứ** tốt hơn `FAIL vì không có ZIP` hoặc `PASS giả vì không kiểm`.

### 9.9. Chính sách bảo vệ diagnostic assets

Một sổ phân loại data:

| Asset | Sensitivity | Thực hành |
|---|---|---|
| Private upload/signing key | **Secret, critical** | Không đưa vào QA/artifact storage; restricted signer |
| Public signing certificate/fingerprint | Public metadata | Lưu với rõ mục đích upload/app signing |
| R8 mapping | Internal sensitive | Restricted archive; retention theo released versions |
| Unstripped ELF/FULL debug symbols | Internal sensitive | Hạn chế download/share; audit |
| Raw crash report | Có thể chứa PII/secret | Redaction, role access, retention |
| Sanitized stack trace | Internal incident evidence | Allowed investigator access |
| Release manifest/hashes | Integrity-critical | Immutable/signed/protected storage |
| SDK collector API credentials | Secret | Job scoped, rotate, không commit |

Một nhân viên cần retrace stack **không cần quyền ký bản phát hành**, và một bot upload symbols **không cần quyền xem production database**.

### 9.10. Một báo cáo điều tra tốt

```text
Incident ID: ANDROID-CRASH-052 (fictional)
App: com.example.warehouse, versionCode=520
Channel: Google Play production (verified)
OS/ABI: Android API XX, arm64-v8a
Crash type: native SIGSEGV in libimagecore.so
Library Build ID: 1a2b... (example, redacted)

Provenance:
  AAB candidate digest: verified
  Play-delivered signing identity: verified
  R8 map hash: archived (N/A for this native frame)
  Native symbol Build ID: matched
  Collector association: verified in production project

Hypothesis:
  native image buffer use-after-free during background retry.

Evidence:
  symbolicated function/line and sanitized reproduction,
  backend/outbox idempotency checks, no PII payload.

Status:
  root cause pending validation; candidate hotfix not yet approved.
```

Chỉ gọi **ROOT_CAUSE_CONFIRMED** khi đã có reproduction/evidence đầy đủ, không phải vì symbolicator in ra một tên hàm.

## 10. Ma trận 100 mục tiêu kiểm thử signing, mapping và symbols

Các mã `SYM-001` đến `SYM-100` là **mục tiêu kiểm thử hoặc audit** cho một release Android. Không phải mọi mục đều là JUnit test; có mục là APK/AAB/tool verification, CI integration, native device crash reproduction, Play/Crashlytics processing check, security review hoặc incident drill. Ghi **app/variant/versionCode, artifact digest, toolchain, signer/ABI/Build ID, expected oracle, nguồn evidence và owner**. Với điều kiện không áp dụng, ghi N/A kèm lý do được xác minh.

### 10.1. Signing identity và artifact metadata

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-001 | Release APK đã ký hợp lệ | `apksigner verify` PASS theo supported SDK |
| SYM-002 | APK thiếu chữ ký/hỏng integrity | Verification FAIL |
| SYM-003 | APK dùng Debug certificate nhầm | Release signing gate chặn |
| SYM-004 | Application ID không đúng production | Chặn release |
| SYM-005 | `versionCode` không khớp candidate | Reject/candidate mismatch |
| SYM-006 | Upload cert fingerprint sai trong Play config | Reject upload hoặc fix identity |
| SYM-007 | Nhầm Play upload cert với installed app signer | Phân loại/đối chiếu đúng hai roles |
| SYM-008 | Signing lineage rotation không được device hỗ trợ | Update/install gate FAIL |
| SYM-009 | AAB được kiểm bằng công cụ APK không phù hợp | Test approach rejected |
| SYM-010 | Installed Play split APK khác hash AAB upload | Không coi như signature bug nếu lineage đúng |

### 10.2. R8 mapping tạo và lưu trữ

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-011 | Minified prodRelease build | Exact mapping được tạo |
| SYM-012 | Mapping file trống | Archive gate FAIL |
| SYM-013 | Mapping file mất sau CI cleanup | Retention gate FAIL |
| SYM-014 | Build lại ghi đè cùng variant mapping | Original archived map không bị mất |
| SYM-015 | R8 map hash không trùng release manifest | Reject |
| SYM-016 | Source tag giống nhưng toolchain khác | Không giả mapping interchangeable |
| SYM-017 | Mapping từ internal flavor dùng cho prod crash | Reject cross-variant mapping |
| SYM-018 | R8 map metadata/parser version không tương thích | UNKNOWN, không gắn root cause |
| SYM-019 | App không obfuscate đúng policy | Mapping N/A có evidence |
| SYM-020 | Mapping archive có thể bị PR sửa/overwrite | Integrity/ACL gate FAIL |

### 10.3. R8 Retrace và Kotlin/Java diagnostics

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-021 | Retrace synthetic obfuscated crash | Expected original class/method |
| SYM-022 | Retrace với mapping của versionCode khác | Denied/flagged mismatch |
| SYM-023 | Trace không chứa line numbers | Kết luận giới hạn, không bịa line |
| SYM-024 | Kotlin inline frames | Diễn giải nhiều frames theo mapping |
| SYM-025 | Kotlin coroutine crash trên worker thread | Session/operation context không PII |
| SYM-026 | R8 reflection/serialization regression | Keep-rule/Release test bắt lỗi |
| SYM-027 | Debug app PASS, minified release FAIL | Release-only regression gate |
| SYM-028 | Mapping retrace trông đúng nhưng digest sai | Không gọi confirmed |
| SYM-029 | ANR Java frames đã obfuscate | Mapping dùng cùng thread context |
| SYM-030 | Custom Throwable message chứa token | Redact/privacy gate FAIL |

### 10.4. Native libraries, ABI và Build ID

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-031 | AAB chứa arm64-v8a ELF library | Inventory ABI/lib đầy đủ |
| SYM-032 | Native symbols arm64 đúng Build ID | Accepted symbol match |
| SYM-033 | Symbol file x86_64 cho crash ARM64 | Reject |
| SYM-034 | Same `.so` name, different Build ID | Reject mismatched symbols |
| SYM-035 | Vendor `.so` đã strip debug info | Coverage gap reported |
| SYM-036 | `debugSymbolLevel=SYMBOL_TABLE` | Function names đúng mức khả dụng |
| SYM-037 | `debugSymbolLevel=FULL` | Verify source lines khi info có |
| SYM-038 | Native debug symbols ZIP thiếu một ABI phân phối | Gate FAIL theo coverage policy |
| SYM-039 | Native symbols ZIP quá lớn cho upload channel | Reduce level/plan without losing required diagnostics |
| SYM-040 | Không có ELF libs trong artifact | N/A documented, not false PASS |

### 10.5. Tombstone/native symbolication

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-041 | `ndk-stack` với unstripped matching lib | Expected synthetic function/source |
| SYM-042 | Tombstone PC offset bị coi absolute address | Detect/address normalization |
| SYM-043 | Tombstone thiếu module/Build ID | Mark certainty limited |
| SYM-044 | Native crash SIGSEGV do SDK third party | Escalation with vendor symbol evidence |
| SYM-045 | JNI Java→native mixed stack | R8 and ELF symbol paths separated |
| SYM-046 | Native library ở dynamic feature | Correct feature module symbols |
| SYM-047 | Native Build ID output không có | Use alternative verified provenance or UNKNOWN |
| SYM-048 | ARM64 optimized/inlined function frames | No invented exact source claim |
| SYM-049 | Emulator x86 crash không tái hiện trên ARM | ABI-specific validation |
| SYM-050 | Native reports dùng stale symbols từ hotfix | Denied by Build ID |

### 10.6. Play Console, Crashlytics và collector upload

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-051 | AAB mapping được Play tiếp nhận | Link đúng versionCode |
| SYM-052 | Play native symbols chưa có dù app có NDK | Upload/association gate |
| SYM-053 | Crashlytics R8 mapping task bị skip | Collector gate FAIL/UNKNOWN |
| SYM-054 | Crashlytics mapping upload sang staging project | Production association FAIL |
| SYM-055 | NDK Crashlytics task thiếu vendor `.so` | Incomplete symbol coverage |
| SYM-056 | Upload HTTP success nhưng processing chưa xong | Distinct status, not automatic PASS |
| SYM-057 | Synthetic minified crash deobfuscated trong dashboard | Test event evidence verified |
| SYM-058 | Synthetic native crash reports unsymbolicated | Build ID/symbol upload investigation |
| SYM-059 | Play ANR count khác Crashlytics | Compare semantics/denominators |
| SYM-060 | Collector opt-out/consent disabled | Privacy respected, no forced telemetry |

### 10.7. CI, provenance và release governance

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-061 | Artifact AAB và mapping cùng source/variant | Provenance link PASS |
| SYM-062 | R8 mapping được lưu dưới `latest` mutable alias | Reject storage policy |
| SYM-063 | PR job truy cập private signing key | Security hard FAIL |
| SYM-064 | CI job có quyền write production symbol archive ngoài scope | Least privilege violation |
| SYM-065 | Private key nằm trong release evidence ZIP | Critical blocker |
| SYM-066 | Signing cert public và key private bị trộn | Asset inventory correction |
| SYM-067 | Signature verification tool fails | UNKNOWN/FAIL; no auto publish |
| SYM-068 | Manifest unsigned tự khai `uploaded=true` | Untrusted evidence rejected |
| SYM-069 | Candidate final hash đổi sau approval | Reverify and reapprove |
| SYM-070 | Signing/signature protected release artifact đúng | Release gate passes only with other gates |

### 10.8. Security, privacy và diagnostic retention

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-071 | Stack exception chứa email/receipt text | Redaction, no uncontrolled upload |
| SYM-072 | NDK FULL symbols chứa source path nội bộ | Access restricted/retention |
| SYM-073 | Mapping archive được public download | ACL/privacy/security FAIL |
| SYM-074 | Crash collector API token ở logs | Rotate and investigate |
| SYM-075 | Raw GPS/ảnh đi vào breadcrumb | Privacy gate FAIL |
| SYM-076 | Old version hết hỗ trợ nhưng vẫn crash | Retention/diagnostic limitation documented |
| SYM-077 | Incident responder tải mapping ngoài quyền | Audit/access violation |
| SYM-078 | Security report cần crash traces | Share sanitized evidence only |
| SYM-079 | Third-party SDK thay data collection khi update | Reapprove disclosure/data flow |
| SYM-080 | Symbol service unavailable khi release | Explicit policy/owner, no silent PASS |

### 10.9. Rollout và hotfix

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-081 | Canary Java crash spike | Mapping exact version available |
| SYM-082 | Canary native SIGSEGV spike | Build ID + ABI symbolicated |
| SYM-083 | Hotfix 521 dùng mapping 520 | Reject |
| SYM-084 | Hotfix 521 dùng native symbols 520 | Reject mismatched Build IDs |
| SYM-085 | Pause rollout nhưng 520 đã cài | Hotfix/mitigation plan |
| SYM-086 | Version code + app signing continuity | Upgrade path verified |
| SYM-087 | R8 release output thiếu vì minify tắt | N/A assessment, not false missing |
| SYM-088 | Play delivery dynamic feature thêm native lib | Additional ABI/module symbol gate |
| SYM-089 | Outbox background crash sau update | Reproduce in-place with old pending jobs |
| SYM-090 | Crash-free rate chỉ đếm raw crash events | Correct denominator/cohort |

### 10.10. Thao tác điều tra và đóng release

| ID | Tình huống | Oracle |
|---|---|---|
| SYM-091 | Incident không biết app variant | UNKNOWN, request evidence |
| SYM-092 | Incident được giải bằng mapping chưa xác minh | Reject root-cause claim |
| SYM-093 | Native tombstone đã scrub mất Build ID | Request safe re-collection |
| SYM-094 | Người debug đòi private Play signing key | Deny, use public fingerprints |
| SYM-095 | Upload mapping lại cho collector đúng version | Verify association/status |
| SYM-096 | Native symbols restore từ cold archive | Verify digest/Build IDs |
| SYM-097 | Crash causes lost offline receipt | Critical data-integrity response |
| SYM-098 | Staged rollout analytics có denominator lệch | Segment/normalize before decision |
| SYM-099 | Diagnostic artifacts bị mất bởi retention quá ngắn | Governance remediation |
| SYM-100 | Hoàn tất release Android | Identity, mapping, native symbols, collectors, privacy and approval recorded |

### 10.11. Cách phân bổ trong quy trình thật

- **PR:** check Gradle config, minification/keep rules, build/test Release variant không production secrets, static policy.
- **Protected main/release candidate:** ký AAB đúng scope, archive mapping/native symbols và hash, record toolchain/dependencies.
- **Pre-release:** verify signer/certificate, simulate Retrace và ndk-stack, confirm collector associations/permissions.
- **Internal/closed track:** synthetic crash tests để kiểm end-to-end deobfuscation/symbolication khi được phép.
- **Canary:** monitor Java crash/ANR/native ABI cohorts và report on diagnostic coverage.
- **Incident/long-term:** retrieve exact archives, scrub reports, recheck Build IDs/hashes, retain hotfix-specific mapping.

Đừng xem 100 mã chỉ cần điền PASS là xong. Những ô không áp dụng cần **bằng chứng N/A**; những ô chưa có dữ liệu cần **UNKNOWN**. Không chạy intentional crash trên user production để hoàn tất checklist.

## 11. Thực hành: sáu nhánh độc lập về signing, mapping và native symbols

### 11.1. Cách giải và giới hạn dữ liệu

Sáu nhánh **A–F hoàn toàn độc lập**. Không gộp số ứng viên ở nhánh A với release ở nhánh B, không cộng crashes ở nhánh D vào phiên quan sát ở nhánh F. Tất cả số lượng, times, versions, fingerprints, Build IDs, tolerances và thresholds là **dữ kiện giả định phục vụ học tập**, không phải tiêu chuẩn do Google Play/Crashlytics hoặc Android OS áp dụng. Trong đáp án phải chỉ ra **mẫu số, đơn vị, trạng thái PASS/FAIL/UNKNOWN và phạm vi kết luận**.

Các công thức:

```text
Eligible candidate (%) = eligible independent candidates / reviewed candidates × 100
Mapping coverage (%) = verified exact mappings / required minified releases × 100
Native symbol coverage (%) = matched ELF Build IDs / distributed ELF modules requiring symbols × 100
Readable trace rate (%) = valid readable traces / all traces in scope × 100
Parallel wall time = shared steps + max(parallel lanes) + downstream steps
Percentage-point change = new rate (%) - baseline rate (%)
Relative multiplier = new rate / baseline rate
```

Nếu dữ kiện thiếu **signer, mapping hash, Build ID hoặc collector association** mà policy yêu cầu, hãy chọn **UNKNOWN/BLOCKED** thay vì tự PASS.

### 11.2. Nhánh A — Chọn AAB có signing identity hợp lệ

Một nhóm dự định phát hành Google Play production cho:

```text
Application ID: com.example.warehouse
Target versionCode: 520
Accepted upload certificate: U1
Expected Play-distributed app signing certificate: S1
Approved AAB SHA-256: H1
Release gate: package, versionCode, U1 upload identity,
              Play signer S1 and AAB hash H1 must all be verified.
```

Có **8 phương án candidate độc lập** (không nộp chúng đồng thời vào cùng một track). Mọi trường không nói tới đều đúng và đã có evidence đáng tin:

| Candidate | Sự khác biệt với policy |
|---|---|
| A1 | Đầy đủ như yêu cầu; tất cả evidence hợp lệ |
| A2 | Upload certificate là **U2** |
| A3 | Application ID là **com.example.warehouse.demo** |
| A4 | versionCode là **519** |
| A5 | Upload U1, nhưng installed signer báo **S2**, chưa biết rotation/lineage có được chấp nhận |
| A6 | Khai upload U1 và signer S1 nhưng **thiếu receipt xác minh upload signature** |
| A7 | AAB hash **H2** chứ không phải approved H1 |
| A8 | Đầy đủ như yêu cầu; một candidate khác với evidence hợp lệ |

Câu hỏi:

1. Phân loại **ELIGIBLE / REJECT / UNKNOWN** từng candidate.
2. Có bao nhiêu ELIGIBLE, REJECT, UNKNOWN?
3. Tỷ lệ ELIGIBLE trên **8 candidates**?
4. Nếu A3 cài như app riêng, điều đó có chứng minh update production app không?
5. A5 cần kiểm gì trước khi có thể gọi PASS?
6. Vì sao không so certificate fingerprint U1 với S1 rồi kết luận signing sai chỉ vì hai chuỗi khác nhau?
7. Có thể dùng public certificate để debug mà cần private key không?
8. Có thể phát hành A6 vì metadata do script tự ghi “U1” không?

### 11.3. Nhánh B — Coverage R8 mapping của 12 releases

Trong một danh sách **12 production/internal release artifacts độc lập**, dữ kiện kiểm toán:

- **9 release artifacts có R8 obfuscation**; mỗi artifact cần exact mapping.
- Trong 9 artifacts này, **7 có đúng mapping được xác minh bằng digest/provenance**.
- **1 artifact có mapping file nhưng hash không khớp**.
- **1 artifact không còn mapping sau CI cleanup**.
- **3 artifacts không có obfuscation và đã được xác minh N/A**.

Một nhóm hỗ trợ nhận **480 stack trace reports** từ các artifacts trong đúng kỳ:

- **300 reports** thuộc các artifacts có verified mapping.
- **120 reports** thuộc artifact có wrong mapping.
- **60 reports** thuộc artifact mất mapping.

Giả sử 480 reports **đều là những Java/Kotlin traces cần deobfuscation**; reports thuộc ba release không obfuscate không nằm trong tập 480. Policy: mọi artifact minified có **exact mapping**, và mọi report chỉ được coi retraced reliable nếu có đúng map.

Câu hỏi:

1. Mapping coverage theo **9 release minified** là bao nhiêu %?
2. Có bao nhiêu artifacts minified chưa đáp ứng và thuộc loại lỗi nào?
3. Có bao nhiêu artifacts **đáp ứng mapping policy hoặc N/A hợp lệ** trên tổng 12? Tỷ lệ?
4. Trong 480 reports, bao nhiêu % có **verified mapping**?
5. Có nên lấy wrong mapping để cho 120 reports thành “readable” rồi báo 420/480 không?
6. Bản 521 build lại cùng source commit có được dùng thay mapping bản 520 không?
7. Nếu mapping của artifact mất hẳn, team nên phân loại chẩn đoán như thế nào?

### 11.4. Nhánh C — ELF Build ID coverage theo ABI

App phát hành đúng **12 native ELF libraries** trong các ABIs được hỗ trợ, đều có yêu cầu symbolication. Kết quả kiểm:

| ABI | Distributed libraries | Exact Build ID matches | Missing symbols | Wrong Build ID |
|---|---:|---:|---:|---:|
| arm64-v8a | 6 | 5 | 1 | 0 |
| armeabi-v7a | 4 | 3 | 0 | 1 |
| x86_64 | 2 | 2 | 0 | 0 |

Trong **10 symbol packages matched**, **7 ở mức SYMBOL_TABLE** và **3 ở mức FULL**. Giả định FULL packages thực sự có source line info; SYMBOL_TABLE chỉ có function names. Chính sách nhóm: **100% ELF library distributions phải có exact Build ID symbols** trước production. Một migration từ FULL sang SYMBOL_TABLE cho một package có kích thước **120 MiB → 45 MiB**, dùng cùng mức coverage Build ID và phù hợp mục tiêu chỉ cần function names của package này.

Câu hỏi:

1. Có bao nhiêu library matches, missing và wrong IDs?
2. Native symbol coverage tính theo **12 distributed libraries**?
3. Với 100% hard gate, release PASS hay FAIL?
4. Có bao nhiêu matched symbols hỗ trợ source lines theo giả định?
5. Giảm từ 120 xuống 45 MiB tiết kiệm bao nhiêu MiB và bao nhiêu %?
6. Một crash arm64 có thể dùng file symbol của x86_64 không?
7. Với vendor `.so` đã strip, việc đặt `debugSymbolLevel="FULL"` có tự tạo lại line numbers không?

### 11.5. Nhánh D — 100 crash reports, nhưng “readable” là loại nào?

Một ca hỗ trợ có đúng **100 Android crash reports**, tất cả metadata release/variant đã được xác minh:

- **64 Java/Kotlin traces đã bị R8 obfuscate**.
- **36 Java/Kotlin traces chưa obfuscate** nên đã có original class names trực tiếp; không cần mapping.
- Trong 64 obfuscated reports:
  - **38** được truy đúng **verified mapping**.
  - **18** người điều tra từng dùng **wrong mapping** (hash không khớp).
  - **8** chưa tìm được mapping.

Giả định các báo cáo chưa obfuscate (36) đọc được bình thường; nhóm security yêu cầu **không tính wrong-map output là hợp lệ**. Một team dùng sai cách báo “đã deobfuscate” cho cả 38+18 reports vì tool in ra tên class.

Câu hỏi:

1. Tỷ lệ chính xác trong **64 obfuscated reports** có verified mapping?
2. Có bao nhiêu reports trên tổng 100 hiện **reliably readable**?
3. Tỷ lệ reliably readable trên 100?
4. Team sai báo bao nhiêu deobfuscated reports, chênh bao nhiêu với số hợp lệ?
5. Vì sao output của wrong mapping không được dùng để xác nhận root cause?
6. Có nên ghi 36 non-obfuscated reports là mapping upload PASS?
7. Cách ưu tiên điều tra nhóm 18 và 8 reports như thế nào?

### 11.6. Nhánh E — Critical path của pipeline symbols

Các bước của một release build, thời lượng **chỉ để làm toán**:

```text
Shared preflight, immutable source lookup:      3 min

Three independent lanes after preflight:
    R8 mapping verification:                    9 min
    Native symbols/Build ID verification:      17 min
    Signing certificate verification:           8 min

After all three lanes:
    Immutable artifact archive:                 5 min

Two independent collector upload/association lanes:
    Play Console:                              12 min
    Crashlytics:                               15 min

After BOTH collectors verified:
    Authorized production approval:             6 min
    Store publish request:                      4 min
```

Giả định có đủ runners/network capacity để chạy lanes song song, không queue overhead hoặc retries, mọi bước PASS. Nếu chỉ có một runner cho **ba verification lanes** và sau đó một upload lane chạy tuần tự hai collector tasks, thời gian bằng tổng các bước. Một cải tiến giảm **native verification từ 17 còn 10 phút**.

Câu hỏi:

1. Wall-clock baseline với các lanes song song?
2. Wall-clock nếu tất cả lanes được nêu chạy tuần tự?
3. Song song tiết kiệm bao nhiêu phút và % so tuần tự?
4. Critical lane ban đầu của verification và collector?
5. Sau cải tiến, wall-clock song song mới?
6. Tiết kiệm tuyệt đối của cải tiến native trên pipeline song song?
7. Nếu Crashlytics association trả **UNKNOWN**, có được phát hành Production theo hard gate giả định?
8. Vì sao không bỏ approval 6 phút để giảm critical path?

### 11.7. Nhánh F — Canary crash spike và thiếu native symbol match

Ứng dụng có **80.000 thiết bị đủ điều kiện rollout**. Canary production ban đầu **2%** được duyệt, nhưng mở lên **10%** cần approval mới. Cùng cửa sổ quan sát giả định:

| Cohort | Observed sessions | Sessions có ít nhất một crash |
|---|---:|---:|
| Baseline release v5.1 | 8.000 | 24 |
| Canary release v5.2 | 2.000 | 28 |

Policy giả định:

- **PAUSE** nếu canary crash-session rate **lớn hơn 0,8%**.
- **PAUSE** nếu còn một **native library bắt buộc** không có exact Build ID symbols khi production có native crash.
- Mở 10% cần **approval theo rollout scope**.

Trong canary v5.2, app phân phối **8 native libraries** phải có symbols; **7 khớp Build ID**, **1 arm64-v8a library có symbols của bản cũ, Build ID khác**. Một crash native xảy ra trong library mismatched này. Nhóm chưa có approval mới cho 10%.

Câu hỏi:

1. Canary 2% và target 10% gồm bao nhiêu thiết bị đủ điều kiện?
2. Baseline và canary crash-session rate?
3. Canaray tăng bao nhiêu **percentage points**, gấp mấy lần baseline?
4. Native symbols coverage theo 8 libraries?
5. Có được mở rộng lên 10% không, theo từng điều kiện?
6. Dùng symbol của version 5.1 để in tên function cho crash 5.2 có đáng tin không?
7. Tại sao không chỉ so raw 28 crash sessions với 24 rồi kết luận app lỗi nhiều hơn mà bỏ sample size?
8. Pause rollout có thu hồi v5.2 đã cài không, và bước mitigation/hotfix nào cần thiết?

### 11.8. Bài nộp của học viên

1. **Bảng signing identity** phân biệt upload vs app signing certificate, APK vs AAB và Play app/track.
2. **R8 mapping archive contract** gồm variant/versionCode/sourceCommit/digest/Retrace verification.
3. **NDK symbol inventory** theo module/ABI/ELF Build ID; chỉ rõ FULL/SYMBOL_TABLE/N/A.
4. **CI release diagnostic gates** tách signing, mapping, native, collector association, QA/security/privacy và approval.
5. Một **synthetic obfuscated crash** và một **synthetic tombstone** cùng cách xử lý không chứa PII.
6. **Hồ sơ rollout/hotfix** có exact artifact identity và key/symbol retention.
7. Đáp án **A–F độc lập**, phép tính đơn vị/mẫu số và quyết định FAIL/UNKNOWN rõ.
8. Chọn ít nhất **4 signing checks, 4 mapping/Retrace tests, 4 native Build ID checks, 4 collector/CI gates và 2 incident drills** từ `SYM-001`..`SYM-100`.

## 12. Đáp án và cách tự đối chiếu sáu nhánh

### 12.1. Nhánh A — 2 eligible, 4 reject, 2 unknown

| Candidate | Kết quả | Vì sao |
|---|---|---|
| **A1** | **ELIGIBLE** | App, versionCode, upload cert U1, Play signer S1, AAB H1 đầy đủ |
| **A2** | **REJECT** | Upload certificate U2 không theo policy |
| **A3** | **REJECT** | Application ID không phải production app |
| **A4** | **REJECT** | VersionCode 519 khác release candidate 520 |
| **A5** | **UNKNOWN/BLOCKED** | Signer S2 có thể là rotation hoặc mismatch; thiếu lineage evidence |
| **A6** | **UNKNOWN/BLOCKED** | Chưa có receipt/verification cho upload signature |
| **A7** | **REJECT** | AAB H2 khác hash H1 đã phê duyệt |
| **A8** | **ELIGIBLE** | Một candidate độc lập khác, evidence đầy đủ |

```text
Eligible = 2
Rejected = 4
Unknown = 2
Total reviewed = 8

Eligible rate = 2 / 8 × 100 = 25.00%.
```

**Không đưa cả A1 và A8 lên cùng track với trùng versionCode trong một lần phát hành**; mỗi hàng chỉ là **phương án độc lập**. A3 nếu cài được như app khác không có nghĩa nó cập nhật được dữ liệu của `com.example.warehouse` cũ.

A5 cần kiểm **Play key-upgrade/signing lineage, app signing certificate theo OS device/channel, sự cho phép chính thức từ platform và artifact lineage**. A6 cần lấy **signed artifact verification/Play upload receipt từ nguồn tin cậy**, không dùng metadata script tự khai. U1 (upload cert) và S1 (Play app signing cert) được thiết kế có **vai trò khác**, nên khác fingerprint không tự là lỗi. Public cert/fingerprint đủ cho nhiều bước verification; **không cần private key** để điều tra.

### 12.2. Nhánh B — Mapping coverage 77,78%, 180 traces chưa verify

```text
Total release artifacts = 12.
Minified releases requiring mapping = 9.
Exact verified mapping = 7.
Wrong mapping = 1.
Mapping missing = 1.
Nonobfuscated releases with verified N/A = 3.

Mapping coverage among minified releases:
  7 / 9 × 100 ≈ 77.78%.

Not meeting mapping requirement:
  1 wrong-map release + 1 missing-map release = 2.

Artifacts satisfying mapping policy or verified N/A:
  7 + 3 = 10 of 12.
  10 / 12 × 100 ≈ 83.33%.

Of 480 obfuscated reports:
  Verified mapping = 300.
  Wrong mapping = 120.
  Missing mapping = 60.
  Total unresolved/unsafe = 120 + 60 = 180.

Reliable retrace coverage:
  300 / 480 × 100 = 62.50%.
```

**Không được tính 120 reports dùng wrong mapping là “reliably retraced”**, dù Retrace in ra class names dễ đọc. Dùng wrong mapping để báo `420/480=87,5%` là **false positive về diagnostic confidence**.

Với missing mapping, thử tìm **immutable original release archive, Play/Crashlytics đúng app/project/variant và CI output backed up**. Nếu không có exact mapping, đánh dấu **UNVERIFIED/UNKNOWN**, giữ raw obfuscated evidence, dùng reproduction/metrics khác và **không thay bằng một rebuild mapping chưa chứng minh byte/provenance match**. Release 521 xây lại từ cùng commit không tự phục hồi mapping 520.

### 12.3. Nhánh C — Exact native coverage 83,33%, hard gate FAIL

```text
Distributed ELF libraries:
  arm64-v8a = 6
  armeabi-v7a = 4
  x86_64 = 2
  Total = 6 + 4 + 2 = 12.

Verified exact Build ID matches:
  5 + 3 + 2 = 10.

Missing = 1.
Wrong Build ID = 1.
Unverified = 1 + 1 = 2.

Native symbol coverage:
  10 / 12 × 100 ≈ 83.33%.

Policy requires 100% -> FAIL.
```

Trong **10 matched libraries**, theo giả định của đề:

- **7 SYMBOL_TABLE** → có thể hiện function names, không giả file/line.
- **3 FULL** → có source line info nên có thể giúp file/line symbolication (còn phụ thuộc tối ưu/trace/tool).

Dung lượng:

```text
Original package = 120 MiB.
New package = 45 MiB.
Absolute saving = 120 - 45 = 75 MiB.
Relative saving = 75 / 120 × 100 = 62.50%.
```

Việc giảm dung lượng **chỉ cho một package**, không suy toàn bộ native archive tiết kiệm 62,5%. Không dùng x86_64 symbols cho ARM64; không dùng same name/different Build ID. Đặt `FULL` không tự tái tạo debug info đã bị vendor strip; cần đúng unstripped vendor binary hoặc hỗ trợ vendor.

### 12.4. Nhánh D — 38/64 R8 retraces hợp lệ, 74/100 traces đọc đáng tin

```text
All reports = 100.
R8-obfuscated Java/Kotlin = 64.
Already original/unobfuscated Java/Kotlin = 36.

Among 64 obfuscated:
  Exact mapping = 38.
  Wrong mapping = 18.
  Mapping not found = 8.
  Check: 38 + 18 + 8 = 64.

Reliable mapping coverage among obfuscated:
  38 / 64 × 100 = 59.375% ≈ 59.38%.

Reliably readable reports:
  38 verified retraced + 36 already readable = 74.
  74 / 100 × 100 = 74.00%.

Unverified or wrongly retraced:
  18 wrong + 8 missing = 26.

Incorrect team claimed deobfuscated:
  38 + 18 = 56.
Correctly deobfuscated with verified map:
  38.
Overstatement = 56 - 38 = 18 reports.
```

**Không tính 36 non-obfuscated reports là “mapping upload PASS”**: chúng đọc được **mà không cần mapping**, là mẫu số khác. 18 reports dùng sai map phải được reclassify unverified, kiểm mapping digest/provenance/version. 8 reports missing map phải truy đúng archive/Play/Crashlytics source; nếu không có evidence, không suy root cause. Dù 74 reports readable, điều đó chỉ liên quan **khả năng đọc trace**, không chứng minh app an toàn.

### 12.5. Nhánh E — Song song 50 phút, tuần tự 79 phút

```text
Shared preflight = 3 min.

Verification lanes in parallel:
  max(R8 9, Native 17, Signing 8) = 17 min.

Archive = 5 min.

Collector lanes in parallel:
  max(Play 12, Crashlytics 15) = 15 min.

Approval = 6 min.
Store publish = 4 min.

Baseline parallel wall-clock:
  3 + 17 + 5 + 15 + 6 + 4 = 50 min.

All lanes sequential:
  3 + (9 + 17 + 8) + 5 + (12 + 15) + 6 + 4
  = 3 + 34 + 5 + 27 + 10
  = 79 min.

Parallel saved:
  79 - 50 = 29 min.
  29 / 79 × 100 ≈ 36.71%.

Critical verification lane before optimization:
  Native = 17 min.

Critical collector lane:
  Crashlytics = 15 min.
```

Sau cải tiến native:

```text
Verification lanes now:
  max(R8 9, Native 10, Signing 8) = 10 min.

New parallel wall-clock:
  3 + 10 + 5 + 15 + 6 + 4 = 43 min.

Saving from native optimization:
  50 - 43 = 7 min.
```

Nếu Crashlytics association là **UNKNOWN**, policy giả định yêu cầu hai collectors đều xác minh nên **không chạy publish**, cho dù Play upload xong và R8 mapping có ở local archive. Không được bỏ manual approval 6 phút khi đây là control về **thẩm quyền** cho production, không phải CPU bottleneck có thể xóa bằng cách tối ưu lệnh.

### 12.6. Nhánh F — Crash rate gấp 4,67 và symbol coverage 87,5%

```text
Eligible device base = 80,000.
Canary 2% = 80,000 × 0.02 = 1,600 devices.
Target 10% = 80,000 × 0.10 = 8,000 devices.

Baseline crash-session rate:
  24 / 8,000 × 100 = 0.30%.

Canary crash-session rate:
  28 / 2,000 × 100 = 1.40%.

Absolute difference:
  1.40% - 0.30% = +1.10 percentage points.

Relative multiplier:
  1.40 / 0.30 ≈ 4.6667× ≈ 4.67×.

Native symbol coverage:
  7 matching / 8 distributed required = 87.50%.
```

**PAUSE, không mở sang 10%**, với ba lý do độc lập:

1. **Crash-session rate 1,40% > 0,8%** stop threshold của nhóm.
2. Có một **native library phải symbolicate nhưng Build ID mismatch**, trong khi native crash đã xuất hiện trong chính module đó.
3. Chưa có **approval scope 10%**.

Không dùng symbol 5.1 cho `.so` 5.2 có **Build ID khác**, kể cả khi tool in function name. Có thể cần tìm native symbol archive của chính bản 5.2, làm việc với vendor hoặc build tooling, rồi xác minh before interpreting crash.

Raw 28/24 crash sessions **không có cùng mẫu số** (2.000 và 8.000 sessions), vì vậy không chỉ so counts; dùng rates, matched cohorts và thời gian quan sát. **Pause rollout không tự xóa version 5.2 trên thiết bị đã cài**: cần preserved crash evidence, tắt feature không an toàn nếu phù hợp, sửa native bug, tạo hotfix 521 với **mapping/symbols/signing riêng**, test upgrade path và xin approval mới. Không giả hotfix 521 có cùng Build ID với 520.

### 12.7. Câu hỏi tự kiểm nhanh

1. “AAB upload certificate và APK Play app signing certificate luôn giống nhau.” — **Sai**.
2. “`apksigner verify` dùng trực tiếp cho mọi AAB như APK.” — **Sai**.
3. “Public cert fingerprint không cần private signing key để xem.” — **Đúng**.
4. “R8 mapping giúp symbolicate PC address trong C++ `.so`.” — **Sai**.
5. “Exact mapping của một minified build phải được lưu trước CI cleanup.” — **Đúng**.
6. “Wrong mapping có thể cho output dễ đọc nhưng sai.” — **Đúng**.
7. “Native symbols phải match ABI và Build ID, không chỉ tên file.” — **Đúng**.
8. “FULL tự tạo lại line info của vendor library đã strip.” — **Sai**.
9. “Crashlytics mapping upload success chứng minh Play native symbols đã xử lý.” — **Sai**.
10. “Native symbol ZIP tồn tại nghĩa tất cả distributed ELF libs đều covered.” — **Sai**.
11. “Signing đúng chứng minh app không crash sau update.” — **Sai**.
12. “Pause staged rollout tự downgrade app đã cài.” — **Sai**.

## 13. Anti-patterns: những cách chẩn đoán Android release sai

| Anti-pattern | Hậu quả | Cách đúng |
|---|---|---|
| Lưu duy nhất AAB, không lưu mapping/native symbols | Không giải mã được báo cáo sau CI cleanup | Archive full diagnostic bundle |
| Tin `versionName=5.2.0` đủ định danh | Nhiều variants/hotfix chung tên | App ID + versionCode + variant + digest |
| Dùng SHA-256 AAB so trực tiếp SHA-256 Play APK | Hai artifact khác định dạng/bytes | Play signing/delivery provenance |
| Đăng ký upload cert U1 cho API provider trên máy Play-signed S1 | API signature check có thể từ chối | Dùng installed app signer fingerprint |
| Gọi upload cert là private keystore | Lẫn public/private assets | Document role/secret classification |
| Đưa release private key cho QA để tính fingerprint | Lộ signing identity | Public certificate/keytool/apksigner |
| Kiểm AAB bằng APK verifier rồi coi PASS | Sai loại artifact/tool | AAB-aware verifier + Play receipt |
| Bắt mọi APK có đủ v1/v2/v3/v4 signatures | Không xét OS/policy scheme | Verify supported API compatibility |
| Đổi signer tùy tiện rồi “sửa” bằng uninstall | Mất update continuity/data | Signing lineage/Play key procedures |
| Không kiểm `android:debuggable` Release | Debuggable app/attack surface | Inspect packaged manifest |
| Chỉ đọc `build.gradle.kts`, không inspect artifact | Flavor/merged config khác | Verify final signed output |
| Gọi `bundleRelease` thành công là đủ publish | Không test/signature/privacy/diagnostics gates | Independent release checks |
| Minify Release nhưng không archive mapping | Traces vô nghĩa | Exact per-build mapping archive |
| Ghi đè mapping.txt mỗi lần build variant | Mất map bản đã phát hành | Immutable keyed archive |
| Mapping file tên “latest” | Dễ lấy sai version | Release candidate hash reference |
| Rebuild mapping từ cùng Git commit, mặc định giống hệt | R8/toolchain khác | Exact original mapping or verified reproducibility |
| Dùng mapping 521 để retrace crash 520 | Sai method/line, kết luận giả | Verify digest/version |
| Dùng mapping staging cho prod | Sai optimization/dependency | Variant/channel scoped mapping |
| Thấy Retrace in tên class là coi đúng | Wrong mapping vẫn tạo text | Provenance match trước |
| SourceFile line không có nhưng tự ghi file:line | Bịa evidence | “Không đủ dữ liệu” |
| Tắt toàn bộ obfuscation để sửa quy trình upload | Thay optimization/footprint | Fix mapping workflow |
| `-keep class * { *; }` trên toàn app để “dễ debug” | Giảm shrinking, ảnh hưởng Release | Specific keep rules/provenance |
| Debug build tests PASS nên Release minified chắc chắn PASS | Reflection/serialization errors | Test Release variant |
| Dùng R8 mapping cho SIGSEGV PC | Không giải mã native address | ELF symbolication |
| Chỉ giữ stripped `.so` trong APK | Thiếu DWARF/symbol info | Archive unstripped native symbols |
| Cùng tên `libimagecore.so` nghĩa cùng binary | Mismatch offsets/Build ID | Match ABI + Build ID/digest |
| Dùng x86_64 symbols cho ARM64 crash | Function/offset sai | Architecture-specific symbols |
| NDK FULL trên app, nghĩ sẽ khôi phục vendor stripped symbols | Không tạo lại thông tin đã mất | Vendor unstripped symbols/limitations |
| Ghi `SYMBOLS_COMPLETE=true` khi ZIP tồn tại | ZIP có thể thiếu ABI/module | Inventory every distributed ELF |
| Bỏ Dynamic Feature module khỏi symbol inventory | Native crash không covered | Include module delivery outputs |
| Chỉ lưu FULL symbols trong public CI artifact | Lộ source path/internal symbols | Restricted storage/retention |
| Copy native symbols hotfix 521 về 520 | Build IDs có thể khác | Separate per-build archives |
| Trích absolute PC tùy tiện rồi dùng addr2line | Sai offset/load base | Symbolizer aware of module addressing |
| `ndk-stack` không ra line → tự đoán từ source mới | Chẩn đoán sai | Check unstripped matching binary |
| Assume every native symbol binary has Build ID | Missing linker metadata | Verify presence/alternative provenance |
| Crashlytics upload mapping = Play native symbols đã có | Collector khác | Verify per-target uploads |
| Play AAB accepted = Crashlytics mapping verified | Không cùng collector | Check Firebase tasks/project |
| Gradle upload task exit 0 = crash đã được deobfuscate | Processing có thể chưa xong | Collector association/test event |
| Upload production mapping vào Firebase staging project | Prod crash vẫn obfuscated, metadata leak | Environment-scoped project identity |
| SDK NDK plugin tự tìm mọi vendor .so | External/custom paths có thể thiếu | Verify symbols per library |
| ANR Vitals và Crashlytics counts khác → coi mapping lỗi | Collection semantics khác | Compare denominators/time/OS |
| Không lưu crash report versionCode/ABI | Không thể match artifacts | Structured sanitized report metadata |
| Crash message/log chứa auth token/ảnh/GPS | Privacy incident | Redaction/opaque IDs |
| Dashboard auto-grouping là root cause | Inline frames/collector heuristics | Repro + source/state analysis |
| Chỉ xem Java top frame của ANR | Bỏ threads/locks/time | Thread state/time analysis |
| Native crash chỉ cần `mapping.txt` | Crash còn PC unsymbolicated | Native symbols + ELF Build ID |
| Một signing check PASS bỏ qua security/data correctness | Các loại gate độc lập | Separate signing, QA, privacy |
| Bỏ diagnostic gate khi collector tạm unavailable không có policy | Blind release | UNKNOWN with owner/explicit exception only where allowed |
| Dùng `UNKNOWN=PASS` để CI xanh | Mất tín nhiệm evidence | Fail closed for hard gates |
| PR job chạy với production signing key | Untrusted script đọc key | Runner/secret isolation |
| Store publisher token và upload key trong mọi job | Blast radius lớn | Least privilege per job |
| Đặt private keystore vào mapping archive ZIP | Key compromise | Never archive private keys |
| Mapping manifest unsigned do PR viết là evidence | Dễ giả `PASS`/hash | Trusted attestations/storage |
| Copy file log toàn bộ vào issue công khai | PII/credential leak | Sanitized scoped reports |
| Xóa symbols ngay khi bản mới lên Play | Users vẫn ở bản cũ | Retention tied to support |
| Pause rollout rồi báo “đã rollback tất cả thiết bị” | App lỗi đã cài vẫn tồn tại | Forward hotfix/mitigation |
| Coi crash count thấp hơn nghĩa rate thấp hơn | Khác sample/OS cohorts | Normalized rates |
| Không test in-place upgrade khi đổi worker/SDK | Crash sau update không tái hiện trên fresh install | Old→new device fixture |
| Gửi intentional crash vào production user base | Gây hại/telemetry nhiễu | Authorized synthetic test track |
| Giữ mapping công khai vì “không phải secret” | Lộ cấu trúc code nội bộ | Restricted diagnostic artifact |

### 13.1. Bốn mức lỗi cần phân biệt

**Lỗi ký/identity:** APK không được hệ điều hành chấp thuận hoặc SDK API provider từ chối certificate fingerprint. Khắc phục bằng **đúng certificate/Play signing configuration**, không bằng R8 mapping.

**Lỗi thiếu Java/Kotlin mapping:** app cài/hoạt động rồi crash, trace bị obfuscate. Khắc phục bằng **exact mapping, Retrace và collector association**.

**Lỗi thiếu native symbols:** crash PC trong `.so`, không hiện function/source. Khắc phục bằng **unstripped ELF cùng ABI/Build ID, ndk-stack/Play/Crashlytics NDK**.

**Lỗi runtime thực:** đã symbolicate đúng nhưng app vẫn crash. Khắc phục bằng **code/test/upgrade path/hotfix**; không xóa lỗi chỉ bằng đổi tool diagnostics.

Một sự cố có thể đồng thời có nhiều lớp: ví dụ wrong Play signer làm login lỗi, sau đó app crash vì null session. Khi đó đừng chỉ retrace null exception mà bỏ qua **nguyên nhân gốc signing/API provider**.

### 13.2. Kiểm đúng đầu vào trước khi chạy tool

```text
Incident intake:
  1. What was installed?  appId, versionCode, channel.
  2. What failed?          install / Java exception / ANR / SIGSEGV / API auth.
  3. Which artifact?       exact digest/variant/source commit.
  4. Which credentials?    public signer fingerprints only, never keys.
  5. Which mapping?        exact R8 map hash or N/A.
  6. Which native module?  ABI, library, ELF Build ID.
  7. Which collector?      Play, Crashlytics, internal.
  8. Which privacy scope?  sanitized traces, approved access.

If missing mandatory identity:
    return DIAGNOSTIC_UNVERIFIED / UNKNOWN.
    Do not fabricate a source line.
```

### 13.3. Không tối ưu quy trình bằng cách công bố symbols

Đưa mapping và FULL native symbols lên một nơi public để mọi thành viên truy cập dễ hơn có thể bộc lộ **tên package/class/source paths/vendor composition**. Tổ chức tốt sẽ:

- Cấp **read-only scoped role** cho investigator.
- Giữ storage versioned/immutable, audit downloads.
- Tách production private signing secrets khỏi diagnostic archive.
- Cho phép công cụ retrace/symbolicate hoạt động trong **trusted environment** khi không muốn phát tán raw symbols.
- Kiểm dữ liệu crash trước khi chuyển ra bên thứ ba.
- Xóa theo retention sau hỗ trợ/incident obligations, có trách nhiệm chủ sở hữu.

### 13.4. Bẫy “sửa việc báo lỗi bằng cách tắt crash reporting”

Nếu SDK crash reporting không có mapping và dashboard xấu, tắt SDK để tỷ lệ lỗi về 0 **không sửa crash**. Việc giảm/đổi telemetry cần cân nhắc privacy/user consent, nhưng khi đó phải ghi rõ **coverage thay đổi**, không dùng số crash mới thấp hơn làm bằng chứng app ổn định.

### 13.5. Ưu tiên root cause trước vanity metrics

Một developer có thể cải thiện “readable crash report rate” từ 60% lên 99% chỉ bằng upload mapping đúng, nhưng **crash rate app có thể không đổi**. Cần báo hai tiến độ riêng:

1. **Diagnosability:** có thể giải mã lỗi đến class/function/source bao nhiêu?
2. **Reliability:** crash/ANR/data loss/permission errors giảm bao nhiêu trên các cohorts?

Hai thước đo bổ sung nhau; không lấy cải thiện diagnostic coverage làm thay cải thiện chất lượng runtime.

## 14. Runbooks: xử lý sự cố signing, mapping và native symbols

### 14.1. Runbook A — Play-signed app không xác thực được với API provider

**Triệu chứng:** bản Debug hoặc APK nội bộ kết nối backend/OAuth/API dịch vụ bình thường, nhưng bản Google Play production đăng nhập bị từ chối do mismatch signature/certificate.

```text
Evidence:
  installed appId/versionCode/track
  signing cert fingerprint of installed Play-distributed APK
  upload certificate fingerprint from Play app-signing setup
  certificates registered with external API provider
  sanitized error code (no access token)

Check:
  U = expected upload certificate.
  S = actual Play app-signing certificate.
  U and S may be different.
  external provider may validate S for the installed client.

Do not:
  ask QA to export private signing key;
  change package/applicationId as a shortcut;
  uninstall existing production app to "fix" fingerprint.
```

Quy trình:

1. Kiểm **installed app identity** từ thiết bị/channel, không đoán dựa trên AAB upload.
2. Mở Play Console app-signing settings theo quyền đúng để lấy **public app signing fingerprint**; ghi lịch sử rotation nếu có.
3. Kiểm provider registration: đúng package/app signing cert cho production và test cert riêng khi có kênh internal.
4. Kiểm user/API consent, OAuth client ID, backend config, network nếu certificate đã đúng; đừng tự quy mọi 401 cho signing.
5. Thử trên test device/track được cấp phép, **không lộ access token**.
6. Ghi release/config fix, owner và bằng chứng API authentication được phục hồi.

**Kết thúc khi:** package + signer chain + provider config đã được xác minh, request synthetic hợp lệ được chấp nhận và không có thay đổi bảo mật không duyệt.

### 14.2. Runbook B — Java/Kotlin crash chỉ còn `a.b.c`

**Triệu chứng:** crash collector cho versionCode 520 hiển thị stack obfuscated, nhưng developer không nhớ mapping.

```text
Input:
  appId, installed versionCode, variant, channel
  exact source artifact hash
  obfuscated trace (sanitized)

Search:
  trusted release archive for versionCode/variant/digest;
  collector mapping association for exact app/version;
  original CI release run (not latest local build).

Verify:
  mapping file exists, nonempty
  mapping hash/provenance matches release record
  retrace tool supports mapping syntax/version

Output:
  retraced frames + confidence level + evidence link
```

Nếu có mapping đúng, dùng `retrace mapping.txt trace.txt` và đối chiếu representative frames với source/reproduction. Nếu mapping đã bị ghi đè:

- Tìm immutable archive/Play/Crashlytics mapping từ **chính build**.
- Chỉ dùng rebuild mapping nếu có **bằng chứng matching byte/provenance** theo chính sách.
- Nếu không thể xác minh, báo **UNKNOWN**: raw trace và dấu hiệu khác có giá trị, nhưng không được giả source line chính xác.
- Sửa release pipeline để **capture ngay sau R8**, retention đủ dài, symbol upload được kiểm đích nhận.

**Không khắc phục bằng cách tăng `-keep` toàn app rồi phát hành v521 nếu chưa phân tích crash 520**; một build mới không hồi tố deobfuscate bản cũ.

### 14.3. Runbook C — Native SIGSEGV trên ARM64 thiếu function name

**Triệu chứng:** tombstone ghi `SIGSEGV` ở `libimagecore.so`, PC offset có nhưng Play Vitals/Crashlytics không hiện function/file.

1. Thu report **đã scrub PII** với ABI, appId/versionCode, module name, PC và **ELF Build ID** nếu có.
2. Từ candidate archive, liệt kê native modules/ABIs được phân phối.
3. Tìm **unstripped .so/debug symbol file** có đúng ABI và Build ID; tính/kiểm hash.
4. Dùng `ndk-stack` hoặc công cụ LLVM phù hợp; không bỏ qua module load base/offset.
5. Nếu symbol tool chưa có file:line, xác minh `SYMBOL_TABLE` vs `FULL`, debug sections và compiler optimization.
6. Nếu library do vendor cung cấp và đã strip, hỏi **vendor build/symbol artifact**; không dùng binaries “phiên bản gần nhất”.
7. Kiểm Play native-symbol upload/Crashlytics NDK project riêng.
8. Triển khai repro test trên ARM64 thật/đúng OS cohort; đánh giá JNI/lifetime/buffer/thread race.

**Nếu Build ID khác:** trả `SYMBOL_MISMATCH`, **không xác nhận source line**, và chặn kết luận điều tra tới khi tìm đúng symbols.

### 14.4. Runbook D — Android Vitals/Crashlytics chưa có symbols sau khi upload

**Triệu chứng:** CI log ghi upload success nhưng dashboard vẫn hiển thị lỗi obfuscated/unsymbolicated.

Phân nhánh:

| Check | Nếu sai |
|---|---|
| App ID/project/release channel | Upload lại đúng app/project nếu quyền/policy cho phép |
| versionCode/source/variant | Tìm exact symbols/mapping, không reuse cross-build |
| R8 mapping file/format | Verify file hash/parser và toolchain |
| Native libs/ABIs/Build IDs | Bổ sung unstripped symbols đúng |
| Crashlytics NDK integration | Kiểm NDK SDK, Gradle upload task, custom/vendor lib paths |
| Play Console processing status | Đợi trạng thái xử lý theo service; không tuyên bố đã verify khi chưa |
| Test crash đã xảy ra/được upload | Dùng synthetic authorized internal track |
| Consent/SDK initialization | Tôn trọng privacy, không cưỡng ép gửi events |

Không giả hai dashboards có cùng schema/sampling/timing. Khi collector tạm unavailable, vẫn giữ **local exact archive** và theo release policy xử lý UNKNOWN; nếu mapping/symbol association là hard gate, không tự chuyển PASS.

### 14.5. Runbook E — Signing key hoặc CI runner có nguy cơ lộ

**Triệu chứng:** job PR bất thường có thể đọc keystore/Play service account hoặc archived debug bundle chứa secrets.

```text
Immediate:
  stop/contain compromised privileged runner as authorized;
  restrict affected release/publishing actions;
  preserve controlled incident evidence;
  revoke/rotate exposed credentials per asset type.

Classify:
  private app signing key?
  private upload key?
  Play publishing API credential?
  Crashlytics upload credential?
  public certificate only?

Do not:
  delete audit logs;
  assume changing Crashlytics key repairs Play app signing;
  ask affected worker to print all environment secrets.
```

Hành động khác theo asset:

- **Upload key compromise:** đánh giá reset/re-registration qua Play App Signing theo app/Play policy, kiểm uploaded artifacts.
- **App signing key compromise:** phối hợp quy trình key upgrade/continuity phù hợp theo Play/Android, kiểm tác động update/install.
- **Play publisher credential compromise:** revoke/rotate scoped role, audit track/release actions.
- **Crash collector credential compromise:** revoke/rotate, kiểm unauthorized data upload/symbol access.
- **Chỉ public fingerprint bị tiết lộ:** không đồng nghĩa private key bị lộ, cần đánh giá evidence cụ thể.

Sau containment, test **negative authorization paths**: PR không thể truy cập signing secrets, privileged runner không chạy untrusted build scripts và storage artifacts không bị overwrite. Giữ quyền incident responders theo nguyên tắc tối thiểu.

### 14.6. Runbook F — Hotfix sửa native crash nhưng dùng nhầm symbols cũ

**Triệu chứng:** hotfix 521 đã được Play chấp nhận, nhưng dashboard hiển thị line numbers từ 520 hoặc không symbolicate.

1. Ghi exact 520/521 AAB hashes, signing/track identity và source commits.
2. Kiểm 521 có **R8 mapping** mới và native lib Build IDs mới; không giả unchanged.
3. So module/ABI trong installed 521 vs archived 521 symbols.
4. Kiểm Crashlytics/Play upload association đúng **versionCode=521**.
5. Thử synthetic crash trên **521 internal track** nếu được phép; giữ data privacy.
6. Nếu symbol 521 bị thiếu, tìm exact build outputs, upload bổ sung khi supported.
7. Không dùng 520 symbols chỉ để dashboard trông có tên; chặn root-cause conclusion.
8. Đánh giá **520→521 in-place upgrade**, worker/Room/outbox và signing continuity riêng với symbol issue.

Nếu 521 crash rate vẫn cao, đánh giá **bug fix thực sự**; có symbols đúng chỉ làm dễ quan sát, không giảm lỗi tự động.

### 14.7. Runbook G — ANR tăng sau app update nhưng Java trace đã retrace

**Triệu chứng:** sau phát hành v5.2, một cohort thiết bị cũ có ANR tăng, dashboard đã hiện original class names.

Điều tra đúng:

- Phân đoạn **OS version, ABI, RAM/storage, app versionCode**, permission history, old→new upgrade path.
- Xem **main thread + blocked threads + locks**; không chỉ top frame.
- Kiểm Room migration/long file copy có chạy trên main thread.
- Kiểm WorkManager/foreground service restart sau update có cạnh tranh DB mutex không.
- Kiểm startup/content provider initializers, sync retry bursts, network on main thread.
- Kiểm collected ANR rates theo **mẫu số/source semantics**, không so raw count Play với Crashlytics.
- Thực hiện reproduction bằng synthetic old-version data và fault injection có kiểm soát.

Không đổi R8 keep rules nếu stack đã đúng và bug nằm ở **lock contention/main-thread I/O**. Release gate/hotfix vẫn cần signing và diagnostic artifacts mới.

### 14.8. Runbook H — Diagnostic artifact bị thất lạc do retention

**Triệu chứng:** versionCode 490 còn trên thiết bị người dùng nhưng mapping/native symbols đã bị tự xóa sau CI artifact retention.

```text
Audit:
  What versions are still active/supported?
  Was mapping stored in Play/Crashlytics/local cold archive?
  Can the original source/build/toolchain/provenance be verified?
  Is relevant crash trace still available with sanitized metadata?

If exact artifacts recovered:
  verify SHA-256/Build IDs and re-associate with matching release.

If not:
  report diagnostic limitation explicitly;
  avoid synthetic/wrong map substitution;
  reproduce on a supported build where possible.

Prevention:
  retention tied to supported release lifecycle,
  immutable symbol archive, disaster recovery drill.
```

Không đổi retention vào một giá trị “vô hạn” mà không xét data governance; mapping/symbols và crash logs có yêu cầu **bảo mật và retention khác nhau**.

### 14.9. Mẫu báo cáo incident đã có symbolication

```text
Incident:
  Android versionCode 520, arm64 native crash in libimagecore.so.

Verification:
  applicationId: matches expected prod
  channel/signing: installed Play app signer checked
  AAB candidate digest: archived and verified
  crash library ELF Build ID: matches unstripped archive
  native symbol level: FULL, with line info available
  Java mapping: archived (not used for native top frame)

Analysis:
  retraced/symbolicated stack with sanitized call site
  reproducible with old-version pending photo upload fixture
  hypothesis: buffer lifetime race during cancellation

Release:
  hotfix pending approval
  new mapping/symbols will be generated for new versionCode
  rollout monitoring and data integrity checks required

Status:
  ROOT_CAUSE_HYPOTHESIS, not confirmed until tested.
```

Đây là ví dụ báo cáo, **không phải sự cố có thật**. Nếu chưa chứng minh Build ID hoặc mapping match, hạ confidence xuống **UNVERIFIED**; không ghi giả một function/line.

## 15. Checklist 80 điểm trước khi phát hành Android

Checklist áp dụng cho **một candidate/variant/versionCode, một kênh phân phối và toolchain đã xác định**. Mỗi mục điền **PASS, FAIL, UNKNOWN hoặc N/A có lý do**, kèm owner, evidence link và thời điểm. Các câu dưới đây không thay professional security/privacy review hoặc platform verification. Với một mục **hard FAIL** không được đánh dấu toàn bộ release “xanh” nhờ những mục khác.

### 15.1. Nhận diện build và nguồn gốc

1. [ ] Đã ghi đúng source commit, repository và protected release ref.
2. [ ] Application ID trong artifact khớp app production dự kiến.
3. [ ] versionCode/versionName đã đọc từ artifact, không chỉ từ Gradle source.
4. [ ] Product flavor/build type/variant và backend environment được ghi rõ.
5. [ ] Android Gradle Plugin, R8, NDK, JDK/SDK toolchain versions có provenance.
6. [ ] Dependency locks và build inputs được kiểm theo policy.
7. [ ] Candidate AAB/APK có SHA-256 digest trong integrity-protected manifest.
8. [ ] Không dùng mutable `latest` artifact alias để publish.
9. [ ] Release tests/evidence gắn đúng source/variant và final candidate.
10. [ ] Artifact storage/retention đủ để truy xuất lại bản đang hỗ trợ.

### 15.2. Signing, Play App Signing và installed identity

11. [ ] Đã phân biệt private key, public certificate và fingerprint.
12. [ ] Upload key và Play app signing key có vai trò/fingerprints được ghi đúng.
13. [ ] Android AAB được kiểm bằng công cụ phù hợp AAB/upload signing.
14. [ ] APK test/distributed phù hợp được kiểm bằng `apksigner verify`.
15. [ ] Signature scheme/OS minSdk compatibility được kiểm đúng platform.
16. [ ] Release không vô tình dùng Debug signing identity.
17. [ ] App signing key rotation/lineage được kiểm ở OS/cohorts có hỗ trợ.
18. [ ] External API provider fingerprints gắn với **installed signer** đúng channel.
19. [ ] Store publisher credential tách private binary signing/upload key.
20. [ ] Private keystore/keys không có trong PR jobs, symbol archives hoặc crash logs.

### 15.3. R8 mapping và Java/Kotlin

21. [ ] Đã xác định release variant có obfuscation/minification hay không.
22. [ ] Với minified build, exact `mapping.txt` tồn tại và không rỗng.
23. [ ] Mapping được lưu ngay sau release build, trước CI cleanup.
24. [ ] Mapping digest gắn appId/versionCode/variant/candidate.
25. [ ] Mapping archive immutable, không bị build sau ghi đè.
26. [ ] Retrace tool version phù hợp và được ghi trong evidence.
27. [ ] Synthetic obfuscated Release trace được retrace đúng class/method theo expected test.
28. [ ] Wrong-map/different-version test bị phát hiện và đánh dấu không tin cậy.
29. [ ] R8 Reflection/serialization/JNI use cases có keep rules/test phù hợp.
30. [ ] ANR/worker/coroutine report được diễn giải cùng thread/business context, không chỉ tên frame.

### 15.4. Native libraries và debug symbols

31. [ ] Đã inventory mọi distributed ELF libraries từ app/modules/dependencies.
32. [ ] Inventory chia theo ABI và dynamic feature nếu có.
33. [ ] Native `debugSymbolLevel` được chọn có lý do giữa SYMBOL_TABLE/FULL.
34. [ ] Native symbol ZIP hoặc unstripped libs có tại đúng release build.
35. [ ] Với từng library cần coverage, có exact ELF Build ID match.
36. [ ] Không dùng symbol của ABI khác dù cùng tên `.so`.
37. [ ] Vendor/prebuilt stripped native libs có coverage gap được ghi.
38. [ ] Symbol package có SHA-256 digest/provenance và storage giới hạn quyền.
39. [ ] `ndk-stack`/LLVM symbolication đã được thử bằng tombstone synthetic phù hợp.
40. [ ] Khi app không có native code, N/A được chứng minh bằng artifact inventory.

### 15.5. Play Console và Crashlytics

41. [ ] Play Console nhận đúng AAB versionCode/app signing setup.
42. [ ] Play R8 mapping/metadata được associate với đúng app/release khi cần.
43. [ ] Play native symbols được đóng gói/upload đúng cơ chế của build.
44. [ ] Crashlytics mapping upload task đã chạy khi project dùng Crashlytics.
45. [ ] Crashlytics project/app ID đúng Production/Staging context.
46. [ ] Crashlytics NDK symbols upload có đúng ABI/vendor lib sources khi cần.
47. [ ] Upload receipt và **processing/association verdict** không bị đánh đồng.
48. [ ] Synthetic authorized report đã deobfuscate/symbolicate khi policy yêu cầu.
49. [ ] Collector errors/UNKNOWN không bị tự đổi PASS.
50. [ ] Play Vitals và Crashlytics metrics được so với mẫu số/semantics riêng.

### 15.6. Bảo mật và quyền riêng tư

51. [ ] Crash payloads được kiểm tránh token, email, raw phiếu, GPS và ảnh.
52. [ ] Custom breadcrumbs/attributes dùng opaque IDs và dữ liệu tối thiểu.
53. [ ] Quyền truy cập `mapping.txt` và FULL native symbols bị giới hạn.
54. [ ] Symbols/mapping không bị public artifact hoặc cache chia sẻ vô ý.
55. [ ] API tokens của collector được cấp đúng job/project/short lifetime khi có thể.
56. [ ] Release signing key/Play publisher credentials có rotation/revocation plan.
57. [ ] PR validation không có quyền ký hoặc sửa symbol archive production.
58. [ ] Incident logs/attachments có retention, audit và access control.
59. [ ] Third-party crash SDK data flow/consent/disclosure được review theo policy.
60. [ ] Không upload user data hoặc private keys để thử symbolication.

### 15.7. Điều kiện phát hành và hotfix

61. [ ] Unit/integration/UI/device tests quan trọng của app đạt theo required suites.
62. [ ] In-place update và offline outbox/ACK/account tests đạt nếu release có thay đổi liên quan.
63. [ ] Signing gate độc lập với mapping/native symbol availability.
64. [ ] Mapping requirement độc lập với native ELF symbol requirement.
65. [ ] Source → AAB → mapping/native symbols → approval có identity chain.
66. [ ] Release approval ràng buộc exact final artifact và Play track.
67. [ ] Signing, security, privacy hoặc critical diagnostic UNKNOWN chặn publish theo hard policy.
68. [ ] Hotfix mới sinh mapping/symbols riêng, không reuse bản lỗi.
69. [ ] Rollout có crash/ANR/native symbol coverage monitoring theo cohort.
70. [ ] Pause rollout có incident/hotfix plan, không hứa tự downgrade.

### 15.8. Điều tra và kiểm toán dài hạn

71. [ ] Có runbook xác định crash type trước khi chọn signing/mapping/native tool.
72. [ ] Support report ghi appId/versionCode/channel/OS/ABI tối thiểu.
73. [ ] Retraced/symbolicated findings có **confidence và artifact match evidence**.
74. [ ] Missing/wrong-map/Build ID được báo UNKNOWN/FAIL, không tự đoán source.
75. [ ] Có định nghĩa crash/ANR rate với tử số, mẫu số, time window.
76. [ ] Có người sở hữu mapping/native archive retention và restore drills.
77. [ ] Có phương án vendor escalation khi prebuilt native library stripped.
78. [ ] Có hồ sơ Play/Crashlytics upload confirmations đúng phiên bản.
79. [ ] Mọi sự cố key compromise/artifact substitution có plan containment/audit.
80. [ ] Release closure ghi signing fingerprints, artifact hashes, R8/native coverage, QA/privacy, collector status và người duyệt.

### 15.9. Cách xử lý FAIL/UNKNOWN

Không:

- Đổi `FAIL` thành `N/A` khi native library thực sự được phân phối.
- Dùng mapping bản mới để chữa missing mapping bản cũ rồi ghi `PASS`.
- Ghi “signing verified” vì AAB file có trong storage mà chưa kiểm signer.
- Bỏ full checksum/Build ID verification vì “đều tên libimagecore.so”.
- Cố tắt Crashlytics báo cáo để giảm số lỗi quan sát.

Thay vào đó ghi **tên gate, evidence còn thiếu, chủ sở hữu, mức độ ảnh hưởng và hành động khắc phục**. Với một hard gate liên quan certificate sai, private key exposure, confirmed PII leak hoặc artifact mismatch, giữ release **BLOCKED**. Một diagnostic quality gap có thể có quy trình exception riêng nếu tổ chức cho phép, nhưng phải được ghi rõ phạm vi và thời hạn; không tuyên bố sự kiện chưa kiểm đã đạt.

## 16. Nguồn tài liệu kỹ thuật và giới hạn phiên bản

Các nguồn dưới đây giúp kiểm **APIs, flags, đường dẫn tool, symbol upload và policies** theo **Android Gradle Plugin, Android SDK Build Tools, NDK, Play Console và Firebase/Crashlytics versions đang dùng**. Những đoạn code trong bài không được chạy trên ứng dụng thực, chưa ký/upload bản phát hành nào. URL có thể được điều chỉnh bởi nhà cung cấp theo thời gian.

| Chủ đề | Tài liệu chính thức |
|---|---|
| Android app signing và Play App Signing | [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) |
| APK signature verification | [Android Developers — apksigner](https://developer.android.com/tools/apksigner) |
| APK Signature Schemes | [Android Developers — APK Signature Scheme v2](https://source.android.com/docs/security/features/apksigning/v2) |
| Android App Bundle | [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle) |
| Bundle inspection/test APK delivery | [Android Developers — bundletool](https://developer.android.com/tools/bundletool) |
| Android versioning | [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning) |
| Code shrinking & R8 | [Android Developers — Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code) |
| Troubleshoot R8 optimization and mapping | [Android Developers — Fix optimization problems](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization) |
| R8 Retrace usage | [Android Developers — R8 Retrace](https://developer.android.com/tools/retrace) |
| Native symbols in Release builds | [Android Developers — Include native symbols](https://developer.android.com/build/include-native-symbols) |
| NDK native crash diagnostics | [Android Developers — Diagnose native crashes](https://developer.android.com/ndk/guides/ndk-stack) |
| Android debug symbols and native crashes | [Android Developers — NDK](https://developer.android.com/ndk) |
| Google Play Android Vitals | [Android Developers — Android Vitals](https://developer.android.com/topic/performance/vitals) |
| Google Play Developer API | [Google — Android Publisher API](https://developers.google.com/android-publisher) |
| Firebase Crashlytics R8 deobfuscation | [Firebase — Get readable crash reports](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports) |
| Firebase Crashlytics NDK integration | [Firebase — Crashlytics Android NDK](https://firebase.google.com/docs/crashlytics/android/get-started-ndk) |
| Crashlytics FAQ/ANR interpretation | [Firebase — Crashlytics troubleshooting](https://firebase.google.com/docs/crashlytics/troubleshooting?platform=android) |
| Crashlytics SDK setup | [Firebase — Get started with Crashlytics](https://firebase.google.com/docs/crashlytics/android/get-started) |
| Android logging privacy and app security | [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/) |
| Privacy data disclosures | [Google Play Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) |

### 16.1. Cách dùng tài liệu đúng phiên bản

1. Ghi **appId, versionCode, variant, AGP/R8/NDK/SDK Build Tools versions** trước khi chọn lệnh.
2. Kiểm lệnh `apksigner`/`retrace`/`ndk-stack` có thực trong toolchain, không copy path từ máy khác.
3. Kiểm **AAB vs APK** và **upload key vs Play app signing key**, không dùng chung phép kiểm.
4. Với R8, ghi **exact mapping digest/source candidate** chứ không dùng local latest.
5. Với NDK, kiểm **ABI/Build ID/unstripped binaries**, tránh symbol wrong version.
6. Với Play/Crashlytics, kiểm project/app/version/processing status theo dashboard/tooling hiện tại.
7. Với sdk/vendor crash logging, review **consent, retention và dữ liệu gửi**.
8. Với tính năng đa nền tảng, bổ sung source maps/Dart symbols/IL2CPP debug artifacts đúng framework thay vì tưởng R8 map giải tất cả.
9. Thử nghiệm trong **test/closed track** đã được phép trước khi kết luận Production.
10. Ghi **UNKNOWN** nếu API/docs/version hoặc evidence chưa được xác minh.

### 16.2. Android và ứng dụng đa nền tảng

Mặc dù module đề cập khi nào chọn giải pháp đa nền tảng, nguyên tắc release diagnostics vẫn có phần **native bắt buộc**:

| Framework/kiến trúc | Lớp crash cần symbols/mapping | Điều không được bỏ qua |
|---|---|---|
| Native Kotlin/Java | R8 mapping cho DEX obfuscation | Play signing, app version identity |
| Android Kotlin + NDK | R8 mapping **và** ELF symbols | ABI/Build ID/JNI boundary |
| Kotlin Multiplatform | Android DEX/NDK layers như project Android | Shared logic không thay Android signing |
| Flutter | Android wrapper R8 (nếu minified), Dart symbols theo obfuscation setup, ELF/framework nếu applicable | `--split-debug-info` artifacts phải đúng build |
| React Native | Android DEX R8 + JS/Hermes source maps + native symbols khi có | JS bundle/source map revision identity |
| Unity/IL2CPP | Android signing + IL2CPP/native symbols theo Unity build pipeline | Vendor/toolchain-specific native symbol formats |

Không tự áp `mapping.txt` của R8 lên stack Dart/JavaScript/IL2CPP. Release manifest nên ghi **mỗi loại diagnostic artifact cần thiết**, cách ghép với final binary, privacy/access và nhà cung cấp tool phù hợp.

### 16.3. Những điều chưa được làm ở STEP 4

Tài liệu này là **nội dung học tập**, chưa:

- Cài đặt/ký/tải artifact lên Google Play hoặc Firebase.
- Truy cập signing keystore/production API tokens.
- Chạy Gradle, R8 Retrace, `ndk-stack` hoặc tạo crash thật.
- Xác minh một app/SDK/ABI thực trên thiết bị.
- Thực hiện vòng **Content QA/refactor chuyên môn STEP 6**.

Các lệnh, cấu hình, certificates, filenames và metrics đều là **minh họa**. Khi áp dụng, nhóm cần thay bằng artifact/credentials/test fixtures thuộc quyền của mình và đối chiếu thông số version hiện tại.

## 17. Kết luận

**Kiểm tra signing, symbol hoặc mapping cần cho chẩn đoán lỗi** không phải việc “copy thêm một tệp khi release”. Đó là chuỗi kiểm chứng: **đúng application ID/versionCode, đúng public signing identity theo đường phân phối, đúng R8 mapping của mã Java/Kotlin đã obfuscate, đúng ELF debug symbols của native library/ABI/Build ID, và đúng collector association của bản đã phát hành**. Mỗi loại giải quyết một vấn đề khác nhau, nên không thể lấy chữ ký thay mapping, lấy mapping thay native symbols hoặc lấy upload task thành công thay root cause analysis.

Với Google Play App Signing, **upload certificate** và **app signing certificate trên thiết bị** có thể khác: cần hiểu vai trò trước khi đăng ký fingerprint cho API provider. Với R8, phải lưu **exact `mapping.txt` của variant/build đã publish** vì rebuild có thể tạo mapping khác. Với NDK, cần **unstripped ELF/debug symbols cùng ABI và Build ID**; `SYMBOL_TABLE` thường giúp function names, `FULL` giúp file/line khi metadata tồn tại. Với Crashlytics và Play Console, cần kiểm **đúng app/project/version và trạng thái xử lý**, chứ không tự suy một nơi đã nhận là nơi kia cũng có dữ liệu.

Quy trình đáng tin là **protected build → verify signing → archive mapping/native symbols và digests → upload/verify theo collector → approval đúng artifact/channel → staged rollout/incident recovery**, kèm kiểm tra security/privacy. Những kết quả `PASS/FAIL/UNKNOWN/N/A` phải có evidence, không được tự điền. Khi một symbol không khớp, giữ nguyên báo cáo và ghi hạn chế xác minh thay vì tạo tên function/line giả.

**Điểm cần nhớ:** **Muốn điều tra một crash Android đúng, trước hết phải xác định “thiết bị đang chạy binary nào, được ký bởi ai, mapping và native symbols nào thực sự thuộc binary đó”; chỉ sau khi bằng chứng khớp mới dùng stack trace để kết luận và sửa lỗi.** Chính chuỗi truy vết này giúp đội phát hành Android sửa sự cố nhanh hơn mà không đánh đổi signing keys, dữ liệu người dùng hay độ tin cậy của chẩn đoán.









