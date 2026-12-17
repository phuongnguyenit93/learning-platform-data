# Phân tích kích thước gói và nội dung ngoài ý muốn

Một ứng dụng ghi chú Android được xây dựng bằng **Kotlin và Jetpack Compose**, sử dụng **ViewModel/StateFlow**, **Room** để lưu ghi chú offline, **WorkManager** để đồng bộ khi có mạng. Nhóm phát triển vừa thêm tính năng đính kèm ảnh, nâng phiên thư viện và chuẩn bị phát hành qua Google Play. Tệp `app-release.aab` tăng 9 MiB. Một người đề xuất xóa tài nguyên ảnh, người khác muốn bật R8 mạnh hơn; nhưng **chưa ai biết 9 MiB tăng ở đâu**, liệu người dùng thực sự phải tải thêm 9 MiB hay có tệp `notes-test.db`, chứng thư, cấu hình staging hoặc ảnh mẫu bị đưa nhầm vào gói.

Bài thuộc chương **Ký và đóng gói** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Mục tiêu không chỉ là làm artifact nhẹ hơn mà là **đọc đúng đơn vị kích thước, phân tích được từng thành phần, phát hiện nội dung không được phép phân phối, sửa ở đúng nguồn rồi đo lại bằng cùng điều kiện**.

**Nguyên tắc trung tâm:** đừng tối ưu một con số “dung lượng APK/AAB” trước khi xác định nó đo **tệp nào, cấu hình thiết bị nào và nội dung nào**. Một gói nhỏ hơn nhưng mất migration Room, thiếu thư viện ABI cần thiết hoặc vẫn chứa khóa bí mật là **thất bại**, không phải tối ưu.

> **Phạm vi ví dụ:** Các số liệu, đường dẫn artifact, package `com.example.notebook` và nội dung scan là **dữ liệu học tập giả định**, không phải kết quả đo trên ứng dụng thật. Android Gradle Plugin, bundletool, APK Analyzer, R8 và Google Play có hành vi phụ thuộc phiên bản; những cấu hình/lệnh trong bài cần được kiểm lại theo toolchain đang dùng. Không có khóa ký thật nào được sử dụng, không có gói thực tế nào được quét trong bước soạn bài.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **APK**, **Android App Bundle (AAB)**, **APK set (.apks)**, **base/configuration/feature splits** và gói người dùng nhận.
2. Phân biệt **file size**, **estimated compressed download size**, **installed footprint** và dung lượng dữ liệu ứng dụng.
3. Đặt baseline đo **cùng variant, cùng device-spec, cùng toolchain**.
4. Đọc Android Studio **APK Analyzer**, so sánh hai builds và tìm file tăng bất thường.
5. Sử dụng `apkanalyzer` để xem kích thước, danh mục file, DEX và manifest của **APK**.
6. Dùng `bundletool` tạo `.apks` từ AAB và ước lượng download size theo thiết bị.
7. Hiểu vì sao **universal APK** thường lớn hơn tổ hợp split APK tối ưu cho một thiết bị.
8. Phân loại nguồn kích thước: `classes*.dex`, `res/`, `resources.arsc`, `assets/`, `lib/<ABI>/` và metadata.
9. Truy vết dependency trực tiếp/transitive, native binaries và consumer keep rules.
10. Bật/tinh chỉnh code shrinking và resource shrinking bằng **R8**, hiểu giới hạn reflection, JNI và tài nguyên tải động.
11. Giảm tài nguyên lặp, ảnh quá lớn, font/model không cần, dữ liệu test đóng gói sai.
12. Kiểm manifest hợp nhất để phát hiện permission, provider/service/receiver hay `android:debuggable` ngoài ý muốn.
13. Phân biệt **public identifiers/certificates** với **private keys, tokens, keystore và mật khẩu**.
14. Rà soát nguy cơ lộ dữ liệu trong `assets`, `res/raw`, DEX strings và native binaries; hiểu giới hạn của quét chuỗi.
15. Không nhầm **signing certificate** có thể công khai với khóa ký riêng phải được bảo vệ.
16. Kiểm **versionCode/applicationId, release signing, Play App Signing** và provenance của artifact.
17. Biết cách tạo **size budget**, allowlist và kiểm tra security trong CI mà không báo sai chỉ vì artifact lớn.
18. Bảo toàn khả năng lưu offline, migration Room, Worker, quyền, locale, ABI và accessibility sau khi tối ưu.
19. Thiết kế quy trình điều tra tăng size có thể tái hiện, với báo cáo trước–sau và bằng chứng.
20. Xây một **release gate** đồng thời kiểm kích thước, nội dung, tính tương thích và hành vi đúng.

## 2. Tình huống xuyên suốt: release tăng 9 MiB

Giả sử ở cùng build variant `productionRelease`:

| Thành phần giả định | Release R1 | Release R2 | Chênh lệch |
| --- | ---: | ---: | ---: |
| Tệp AAB trên CI | 28 MiB | 37 MiB | +9 MiB |
| APK universal phục vụ test | 42 MiB | 53 MiB | +11 MiB |
| Estimated device-specific download (máy P) | 17 MiB | 20 MiB | +3 MiB |
| Installed footprint trên máy P | 41 MiB | 48 MiB | +7 MiB |

**Các hàng không cùng đại lượng**; không thể cộng chênh lệch hoặc kết luận user tải thêm 9 MiB chỉ từ AAB. Cần xác minh sự khác nhau giữa R1 và R2:

- Một SDK xử lý ảnh kéo vào hai ABI native libraries.
- Thêm các ảnh mẫu dưới `src/main/assets/`.
- Một tập `Room test fixture` bị đặt nhầm dưới source set release.
- Một font family mới có nhiều weight.
- Thay đổi keep rules làm DEX giữ lại nhiều class.
- Thêm `assets/staging-config.json` có cấu hình môi trường không được phát hành.

### Ba câu hỏi trọng tâm

**(1)** Người dùng trên thiết bị mục tiêu phải tải bao nhiêu? **(2)** Phần nào chiếm kích thước và tại sao? **(3)** Gói có chứa thứ không được phép phân phối hay không?

## 3. Đừng đánh đồng bốn đại lượng kích thước

| Đại lượng | Đo đối tượng nào? | Phù hợp để quyết định gì? |
| --- | --- | --- |
| `AAB file size` | Kích thước artifact upload từ CI lên Play | Chi phí artifact lưu/upload, điều tra bundle |
| `APK file size` | Kích thước một file APK cụ thể | So build cùng loại APK/variant |
| `Estimated download size` | Ước lượng bytes truyền tới thiết bị sau nén | Trải nghiệm tải ứng dụng |
| `Installed footprint` | Dung lượng app code/resources sau cài, có thể kèm tối ưu/dữ liệu runtime tùy phép đo | Không gian lưu trữ thiết bị |
| `App data/cache` | Room DB, bản nháp, ảnh đính kèm, WorkManager DB, cache | Quản lý storage sau dùng, **không phải size gói** |

Tệp AAB là **đầu vào để tạo APKs**, không phải thứ Android cài trực tiếp theo đường phát hành Google Play. Installed footprint còn tùy OS, ABI, cách lưu bytecode/native libs và dữ liệu ứng dụng sau khi chạy.

### Một kết luận sai phổ biến

`“AAB giảm 5 MiB tức mọi người dùng tải nhanh hơn 5 MiB.”`

Điều đó **không luôn đúng**: 5 MiB bị giảm có thể thuộc ABI/language mà máy đó không nhận. Đo theo **thiết bị** hoặc phân bố device specs quan trọng.

## 4. APK, AAB, APK set và split APK

```mermaid
flowchart TD
    S["Source + Gradle productionRelease"] --> B["AAB (bundle)"]
    B --> T["bundletool / Play serving pipeline"]
    T --> P["APK set (.apks)"]
    P --> BASE["Base APK"]
    P --> ABI["Config APK: ABI"]
    P --> DPI["Config APK: density"]
    P --> LOC["Config APK: locale"]
    P --> FEAT["Feature APK nếu được giao"]
    BASE --> DEVICE["Một thiết bị Android"]
    ABI --> DEVICE
    DPI --> DEVICE
    LOC --> DEVICE
    FEAT --> DEVICE
```

### Phân biệt chính xác

- **AAB:** kho chứa các module và metadata cho việc tạo APK theo cấu hình; không phải file tự cài như APK thông thường.
- **APK set (`.apks`):** archive do bundletool tạo, chứa một hay nhiều APK và metadata hỗ trợ chọn/cài.
- **Base APK:** code/resources chung và manifest nền.
- **Configuration APK:** resources/native libs cho ABI, density, ngôn ngữ.
- **Feature APK:** module feature có delivery policy riêng, có thể cài ban đầu hoặc theo nhu cầu.
- **Universal APK:** một APK bao phủ nhiều cấu hình, thường lớn hơn các splits cần cho một máy.

Theo cơ chế Android App Bundle, thiết bị có thể cài **nhiều split APK** tạo thành một ứng dụng. Khi so size, phải ghi **đang so AAB với AAB, APK universal với universal, hay bộ splits trên cùng device spec**.

## 5. Vì sao universal APK có thể làm bạn hoảng nhầm

Giả sử bộ thư viện native chứa:

```text
lib/arm64-v8a/libimage.so     7 MiB
lib/armeabi-v7a/libimage.so   5 MiB
lib/x86_64/libimage.so        8 MiB
```

Một universal APK có thể bao gồm nhiều ABI để cài trên nhiều thiết bị. Một máy ARM64 thông thường chỉ cần ABI được chọn theo cấu hình delivery.

### Cách diễn giải

- Nếu universal tăng 8 MiB do `x86_64`, user ARM64 có thể **không phải nhận** 8 MiB ấy khi Play giao split phù hợp.
- Nếu chính `arm64-v8a` tăng, nhóm ARM64 bị ảnh hưởng thực.
- Khi cài APK universal nội bộ qua ADB, phép đo khác delivery theo AAB.
- Đừng xóa ABI `x86_64` chỉ vì nó lớn nếu sản phẩm vẫn cần emulator/x86_64 hoặc kênh phân phối khác.

**Đúng mục tiêu đo:** lấy size theo ít nhất vài **device specs đại diện**, không chỉ nhìn tổng AAB hay universal APK.

## 6. Lập baseline trước khi thay đổi

Mẫu metadata bắt buộc để so hai releases:

```text
Artifact R1 / R2:
  Commit SHA:
  Gradle Wrapper:
  JDK / AGP / Kotlin / Compose / Room / WorkManager:
  Build variant: productionRelease
  minSdk / targetSdk / compileSdk:
  applicationId / versionCode:
  R8/code shrinking settings:
  resource shrinking settings:
  ABI and language delivery policy:
  Signing stage:
  SHA-256 final artifact:
  Measurement tool versions:
  Device-specs (ABI, SDK, density, locales):
```

### Không được đổi nhiều điều cùng lúc rồi quy kết sai

So `debug` với `release` không công bằng vì R8, debugging metadata và signing khác. So build chỉ đổi một ảnh với build đồng thời nâng AGP, đổi SDK và thêm thư viện sẽ khó biết nguyên nhân. Nếu thay đổi lớn là bắt buộc, dùng **APK Analyzer diff + dependency diff + Gradle configuration diff** để khoanh vùng từng nguồn.

## 7. Thứ tự điều tra giảm chi phí

1. Chốt hai artifacts **đúng commit và variant**, lưu checksum.
2. Đo size các loại theo cùng công cụ.
3. Mở **APK Analyzer** để xác định delta ở `DEX/resources/assets/native`.
4. So **file-level diff** và dependency graph.
5. Kiểm manifest hợp nhất, debuggable, quyền và tệp không được phát hành.
6. Đặt một giả thuyết có thể kiểm: “SDK ảnh là nguồn +3 MiB device download”.
7. Chỉ thay một nhóm nguồn chi phí, rebuild cùng cấu hình.
8. Đo lại AAB/APK/device-specific size.
9. Chạy regression tests + release security review.
10. Giữ/reject tối ưu theo **bytes thực, nội dung đúng và tính tương thích**.

Xóa tệp “trông thừa” trước khi xác minh chỗ nào dùng nó có thể gây mất ảnh, lỗi font tiếng Việt hoặc crash sau R8.

## 8. Android Studio APK Analyzer: điểm bắt đầu trực quan

Dùng **Build > Analyze APK...** trong Android Studio rồi chọn đúng `.apk` hoặc `.aab`; có thể mở bằng cách kéo artifact vào IDE. Công cụ cho phép:

- Xem kích thước tuyệt đối và tỉ lệ các thư mục/tệp.
- Mở `AndroidManifest.xml` ở dạng đã merge/giải mã.
- Xem lớp/package/method trong các tệp DEX.
- Xem tài nguyên ở `res` và `resources.arsc`.
- So hai artifacts (Compare with previous APK).
- Tìm thư viện native, assets và image resources có kích thước lớn.

### Quy trình so hai builds

- Mở release R2.
- Chọn chức năng so với R1 cùng loại artifact.
- Sắp xếp delta theo đường dẫn thành phần.
- Ghi **raw/file size** và **ước lượng download size** nếu công cụ cung cấp.
- Kiểm các thay đổi lớn là intentional hay bất ngờ.
- Đối chiếu module/dependency chứa file trước khi loại bỏ.

**APK Analyzer chẩn đoán nội dung final output**, không tự nói file đó đến từ source/dependency nào trong Gradle graph.

## 9. Dạng cây của một APK và ý nghĩa

Một APK có thể chứa những mục như:

```text
app-release.apk
├── AndroidManifest.xml
├── classes.dex
├── classes2.dex
├── resources.arsc
├── res/
│   ├── drawable-xxxhdpi-v4/...
│   └── mipmap-xxxhdpi-v4/...
├── assets/
│   ├── templates/...
│   └── fonts/...
├── lib/
│   ├── arm64-v8a/libimage.so
│   └── x86_64/libimage.so
└── META-INF/...  (tùy định dạng/chiến lược ký)
```

Không phải APK nào cũng có `classes2.dex`, `lib/`, cùng tên thư mục hoặc `META-INF` giống nhau. APK signature schemes mới có thể lưu phần signature trong **APK Signing Block**, không phải toàn bộ thông tin ký là file nằm trong cây ZIP.

### Hỏi đúng câu hỏi

| Nhóm | Nguồn tăng size thường gặp |
| --- | --- |
| `classes*.dex` | Kotlin/Compose/SDK/transitive deps/keep rules |
| `resources.arsc` | Resources table/configs, resource qualifiers |
| `res/drawable*` | PNG/JPEG/WebP/Vector assets |
| `assets` | Font, JSON mẫu, model dữ liệu, ảnh/document |
| `lib/<ABI>` | Native dependencies, nhiều architectures |
| `META-INF` và metadata | Packaging/signing metadata, license files |
| Feature modules | Code/assets được đặt trong base thay vì on-demand |

Không xóa `resources.arsc` hoặc `classes.dex` như một cách làm gói nhỏ hơn; đây là thành phần thiết yếu cho runtime.

## 10. Đọc raw size và download size khác nhau

Trong APK Analyzer, bạn có thể thấy thông tin tương tự:

- **Raw File Size:** dung lượng thực của tệp/thành phần trong archive theo định nghĩa công cụ.
- **Download Size:** ước lượng dung lượng nén khi phân phối.
- **% of Total Download Size:** tỉ lệ đóng góp trong đại lượng ước lượng này.

Hai file cùng raw size 2 MiB có thể có download size rất khác nếu một file là text JSON dễ nén và file còn lại là JPEG/MP4 vốn đã nén.

### Kết luận

- Không coi tiết kiệm 2 MiB raw đồng nghĩa tiết kiệm đúng 2 MiB download.
- Tài nguyên mới đã nén có thể **ít** lợi hơn nếu nén ZIP lần nữa.
- Trước khi tối ưu texture/ảnh, xem chất lượng hiển thị và decode memory, không chỉ byte count.
- Dữ liệu size dùng để so nên ghi **MiB (1024² bytes)** hay **MB (10⁶ bytes)** rõ ràng, tránh trộn đơn vị.

## 11. `apkanalyzer`: kiểm nhanh APK bằng lệnh

Công cụ `apkanalyzer` nằm trong Android SDK Command-Line Tools được cài với SDK. Các ví dụ sau chỉ mang tính hướng dẫn trên **APK test không nhạy cảm**, với executable đã có trong `PATH`:

```bash
# Identity của APK:
apkanalyzer apk summary app-production-release.apk

# Kích thước file APK và ước lượng tải:
apkanalyzer apk file-size app-production-release.apk
apkanalyzer apk download-size app-production-release.apk

# Danh mục file và thư viện:
apkanalyzer files list app-production-release.apk

# Manifest cuối cùng:
apkanalyzer manifest print app-production-release.apk
apkanalyzer manifest permissions app-production-release.apk
apkanalyzer manifest debuggable app-production-release.apk

# DEX:
apkanalyzer dex list app-production-release.apk
apkanalyzer dex references app-production-release.apk
```

### Giới hạn quan trọng

- `apkanalyzer` nhận **APK**, không dùng lệnh `apk file-size` trực tiếp với AAB.
- Các lệnh chỉ có ý nghĩa với **artifact cuối đúng variant**.
- `apk download-size` là **ước lượng cho APK đó**, không thay phép đo bundletool theo cấu hình split.
- Kiểm exit code của từng lệnh; lỗi parse không được xem là kết quả “0 byte”.
- Nếu chạy Windows PowerShell, đặt đường dẫn có khoảng trắng trong dấu nháy phù hợp.

Nguồn chính thức: [apkanalyzer command-line](https://developer.android.com/tools/apkanalyzer).

## 12. Dùng `apkanalyzer apk compare` để phân tách delta

```bash
apkanalyzer apk compare old-release.apk new-release.apk
apkanalyzer apk compare --different-only old-release.apk new-release.apk
```

Một output giả định:

```text
Old size   New size   Difference   File
3,200,000  4,400,000  +1,200,000    /classes.dex
800,000    3,700,000  +2,900,000    /assets/demo/
5,000,000  9,000,000  +4,000,000    /lib/
```

### Đọc đúng

- Nếu `assets/demo` tăng 2,9 MB, mở cấu trúc để xem có sample files không.
- Nếu `lib` tăng, tách từng ABI và `.so`.
- Nếu `classes.dex` tăng, điều tra dependency/keep rules/codegen.
- Không kết luận 2,9 MB là download delta nếu output đang so **file sizes**.
- So **APK cùng loại**, không lấy một universal và một split rồi quy cho code.

## 13. AAB không được đo bằng lệnh APK đơn lẻ

Muốn đo download size từ AAB gần mô hình Play delivery hơn, cần dùng `bundletool`:

```text
AAB
 ↓ bundletool build-apks
APK set (.apks)
 ↓ bundletool get-size total + device spec
Estimated download size for target configuration
```

`bundletool` dùng cùng nền tảng công nghệ Google Play dùng để tạo APK từ AAB, nhưng **ước lượng cục bộ không bảo đảm giống chính xác con số Play Console trong mọi trường hợp phân phối, nén hoặc phục vụ**. Với quyết định release, so thêm số liệu hiển thị trên Play Console cho artifacts/tracks đang sử dụng.

## 14. Tạo APK set bằng bundletool

Ví dụ có file `bundletool-all.jar` đã tải từ nguồn tin cậy, phiên đã chốt:

```bash
java -jar bundletool-all.jar build-apks \
  --bundle=app-production-release.aab \
  --output=app-production.apks
```

Lệnh chạy ở Bash/Linux/macOS. Trên PowerShell cần viết trên một dòng hoặc nối bằng cú pháp PowerShell; không dùng `\` cuối dòng như Bash.

### Về ký

Nếu không cung cấp thông tin ký, `bundletool` có thể dùng khóa debug để tạo APKs phục vụ **test**. **Không lấy APK debug-signed đó để phát hành** hoặc dùng làm bằng chứng chứng thư trên Play.

**App Bundle không được ký bằng `apksigner`**; gói AAB cho Play có đường ký upload riêng, còn các APK sinh ra để cài cần chữ ký APK hợp lệ. Học thêm ở [bundletool](https://developer.android.com/tools/bundletool) và [Sign your app](https://developer.android.com/studio/publish/app-signing).

## 15. `bundletool get-size total` và device specs

```bash
# Một cấu hình thiết bị được mô tả bởi JSON test:
java -jar bundletool-all.jar get-size total \
  --apks=app-production.apks \
  --device-spec=device-arm64-vi-api35.json

# Khảo sát biến thiên ABI, màn hình, ngôn ngữ:
java -jar bundletool-all.jar get-size total \
  --apks=app-production.apks \
  --dimensions=SDK,ABI,SCREEN_DENSITY,LANGUAGE
```

`device-arm64-vi-api35.json` là **fixture giả định cần tạo bằng nguồn hợp lệ**, không có sẵn trong mọi dự án.

### Nội dung một device spec minh họa

```json
{
  "supportedAbis": ["arm64-v8a"],
  "supportedLocales": ["vi"],
  "screenDensity": 440,
  "sdkVersion": 35
}
```

Khi cần thông tin từ thiết bị test đã kết nối, bundletool có lệnh `get-device-spec --output=...`.

### Đọc số liệu

- `get-size total` đo **estimated compressed download size** cho bộ APK có trong `.apks`, không phải installed footprint.
- Nếu chỉ đưa một device spec, bạn mới có kết quả cho **một cấu hình**.
- `--dimensions` cho phép nghiên cứu phân bố theo ABI/SDK/density/language.
- Feature modules được giao on-demand có thể cần cách đo module/delivery riêng; mặc định không đồng nghĩa mọi module đều nằm trong lần tải ban đầu.

## 16. Ví dụ tính tăng trưởng tải trên ba thiết bị

| Thiết bị giả định | R1 | R2 | Delta | Tỉ lệ tăng |
| --- | ---: | ---: | ---: | ---: |
| P: ARM64, vi, API 35 | 17 MiB | 20 MiB | +3 MiB | +17,6% |
| Q: armv7, en, API 28 | 15 MiB | 16 MiB | +1 MiB | +6,7% |
| R: x86_64, en, API 33 | 19 MiB | 25 MiB | +6 MiB | +31,6% |

Các tỷ lệ được tính độc lập: `(R2 - R1) / R1 × 100%`, đã làm tròn một chữ số thập phân.

### Cần quyết định gì?

Nếu bản R2 tăng mạnh nhất ở x86_64, hãy điều tra `lib/x86_64/` và chính sách hỗ trợ. Nhưng nếu người dùng chủ yếu ARM64, không vì vậy mà bỏ qua nhóm x86_64 thuộc phạm vi sản phẩm. Size budget có thể đặt **ngưỡng theo nhóm thiết bị hoặc percentile** thay vì một con số cho AAB.

## 17. Mở trực tiếp ZIP để rà soát danh mục, không tùy tiện sửa nội dung

APK là cấu trúc ZIP có quy tắc Android bổ sung; AAB và `.apks` cũng là archive với định dạng riêng. Có thể **liệt kê** entries bằng công cụ ZIP trên bản test copy, nhưng:

- Không tự unzip rồi zip lại APK đã ký để “tiết kiệm vài byte”; chữ ký/aligning/delivery có thể không còn hợp lệ.
- Không coi mọi entry ZIP đều có ý nghĩa tương tự giữa APK và AAB.
- Không upload raw archive sản phẩm có dữ liệu nhạy cảm vào dịch vụ analyzer bên thứ ba không được phê duyệt.
- Không sử dụng ZIP path traversal/entry names không đáng tin khi giải nén từ nguồn bên ngoài.
- Ưu tiên APK Analyzer, `apkanalyzer` và bundletool cho thông tin theo format Android.

### Một nguyên tắc kiểm nội dung

Có file `assets/qa_notes.db`? Trước tiên **xác định đường đưa file vào output** (source set, dependency AAR, plugin generator, asset pack), rồi **loại từ nguồn hoặc cấu hình đóng gói**, thay vì sửa thủ công bản APK đã ký.

## 18. Báo cáo phân rã kích thước theo thành phần

Bảng giả định cho **một APK universal cùng build variant**:

| Nhóm | R1 | R2 | Delta |
| --- | ---: | ---: | ---: |
| DEX | 7,0 MiB | 8,1 MiB | +1,1 MiB |
| Resources | 8,0 MiB | 8,2 MiB | +0,2 MiB |
| Assets | 4,0 MiB | 7,0 MiB | +3,0 MiB |
| Native libs | 19,0 MiB | 25,0 MiB | +6,0 MiB |
| Metadata/khác | 4,0 MiB | 4,7 MiB | +0,7 MiB |
| **Tổng** | **42,0 MiB** | **53,0 MiB** | **+11,0 MiB** |

### Cách xác định ưu tiên

- `lib/` +6 MiB và `assets/` +3 MiB là mục tiêu điều tra đầu tiên.
- DEX +1,1 MiB có thể do thư viện ảnh mới/keep rules.
- Resources +0,2 MiB không ưu tiên nếu không có security issue.
- Mục `assets` chứa mật khẩu test thật thì **phải xử lý ngay**, dù size chỉ 2 KB.

**Kích thước và mức độ rủi ro là hai trục độc lập.** Không bỏ qua nội dung lộ bí mật chỉ vì chiếm ít byte.

## 19. DEX tăng: truy từ package tới dependency gốc

`classes.dex` và `classes2.dex` chứa bytecode đã chuyển đổi cho Android. Dung lượng có thể tăng vì:

- Thêm dependency trực tiếp hoặc transitive.
- Thêm tính năng xử lý ảnh, ML, logging hoặc serialization.
- Kotlin/Compose compiler/plugin version thay đổi output.
- Thay cấu hình R8/keep rules khiến code không được loại bỏ.
- Generated code từ Room/KSP tăng theo schema/DAO.
- Đưa test/debug-only library vào `implementation` thay vì `debugImplementation`/`testImplementation` đúng phạm vi.

### Cách điều tra

1. APK Analyzer → mở `classes*.dex`.
2. Xem packages/classes/methods tăng bất thường.
3. So với artifact release trước, có thể nạp mapping file đúng build để hiểu tên bị obfuscate.
4. Xem Gradle `dependencyInsight`/dependencies graph cho variant đúng.
5. Tìm declaration hoặc transitive source đưa SDK vào app.
6. Kiểm keep rules/consumer rules có giữ lại phần thư viện không dùng.
7. Đánh giá cách tách module/đổi library và regression tests.

### Cần tránh

Một package lớn trong DEX **không có nghĩa toàn bộ dependency của nó là dư thừa**. R8 có thể đã tối ưu phần cần thiết; cắt thư viện mà Room/Compose dùng lúc runtime sẽ gây crash. Chỉ loại sau khi xác minh chức năng và test release variant.

## 20. Đọc DEX với công cụ dòng lệnh

```bash
# Mô tả DEX file trong APK hiện tại:
apkanalyzer dex list app-production-release.apk

# Tham khảo tổng phương thức:
apkanalyzer dex references app-production-release.apk

# Cây package/class/method (có thể rất dài):
apkanalyzer dex packages --defined-only app-production-release.apk
```

### Dùng kết quả như thế nào?

- Dùng `dex references` để hiểu mức độ sử dụng method references và khi cần điều tra multidex.
- Đối chiếu package tree với danh sách dependency và build trước.
- Nếu class đã bị R8 rút ngắn thành `a.b.c`, phải dùng **mapping của đúng artifact** để deobfuscate.
- Đừng nhầm **method reference count** với byte size; không phải cứ tăng 500 references thì thêm đúng bao nhiêu KB.
- Không chạy quét toàn DEX rồi lưu kết quả có thể chứa nội dung nhạy cảm vào log công khai.

## 21. Gradle dependency graph là cầu nối giữa APK và mã nguồn

Thí dụ `productionRelease` của module `:app`:

```bash
./gradlew :app:dependencies \
  --configuration productionReleaseRuntimeClasspath

./gradlew :app:dependencyInsight \
  --configuration productionReleaseRuntimeClasspath \
  --dependency some-image-sdk
```

**Tên configuration ví dụ phụ thuộc product flavor/build type.** Dự án không có `productionRelease` phải thay bằng configuration thực. Khi nâng thư viện, đọc graph **đã resolve** thay vì chỉ nhìn `libs.versions.toml`.

### Phân biệt

- `implementation` ảnh hưởng cả debug/release theo luật variant.
- `debugImplementation` dành cho debug source set (ví dụ tooling).
- `releaseImplementation` có thể thêm riêng cho release, theo cấu hình app.
- `testImplementation` thuộc JVM unit tests, không nên vô tình đóng gói vào release.
- `androidTestImplementation` thuộc instrumentation test APK, không phải release base app.
- `ksp` dùng cho code generation, không nên giả định KSP compiler JAR được đóng gói như runtime dependency.

Nếu output APK chứa một thư viện chỉ dùng test, tìm xem **dependency runtime nào đã đưa nó vào**, hoặc file có bị copy thủ công vào `assets/lib` hay không.

## 22. Truy dependency trực tiếp và transitive

Ví dụ giả định:

```text
:app
  └─ implementation(image-editor-sdk)
       ├─ image-core
       │    └─ native-codec
       └─ optional-analytics
            └─ large-json-parser
```

### Thứ tự đánh giá

1. SDK có thật sự cần cho tính năng?
2. Có API nhỏ hơn mà không kéo toàn bộ thư viện không?
3. Tính năng chỉ cần ở màn phụ, có thể giao on-demand không?
4. Trường hợp dependency transitive không dùng, có **exclusion an toàn** theo hướng dẫn nhà phát triển thư viện không?
5. R8 có loại code không dùng khỏi DEX không?
6. Có license/security obligations khi phân phối không?
7. Test tính năng trên release có còn hoạt động không?

### Không sử dụng exclude một cách mù quáng

`exclude(group=..., module=...)` có thể làm DEX nhỏ nhưng crash `ClassNotFoundException` ở luồng hiếm gặp, ví dụ khi upload ảnh offline hoặc mở note sau process restart. Ưu tiên API/configuration chính thức để bỏ optional features và kiểm test runtime trước.

## 23. R8: code shrinking, optimization và obfuscation

R8 có thể:

- Loại class/method không reachable theo phân tích.
- Inline hoặc hợp nhất code.
- Thu nhỏ/đổi tên class, method, field theo quy tắc.
- Phối hợp với cơ chế resource shrinking theo AGP version.
- Giảm DEX, memory/startup trong các trường hợp phù hợp.

### Ví dụ legacy AGP DSL

```kotlin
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
```

### Quan trọng về phiên AGP

- Cấu hình ở trên minh họa **DSL truyền thống**, thường gặp với AGP 8.x.
- Với AGP 9.3+ đã có **`optimization { enable = true }`** và chính sách resource shrinking gắn với optimization; kiểm DSL của **phiên đang dùng**, không trộn các đoạn cấu hình.
- Resource shrinking theo DSL truyền thống đòi hỏi code shrinking được bật.
- AGP 8.12–8.13 có chế độ `android.r8.optimizedResourceShrinking=true` được hỗ trợ, và từ AGP 9.0 tối ưu này được bật mặc định theo tài liệu tương ứng.
- Bật R8 chỉ là bước đầu; cần **release-mode tests** về Room, serialization, WorkManager và các thành phần reflection/JNI.

Nguồn tham khảo: [Enable app optimization](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization).

## 24. R8 keep rules quá rộng có thể làm DEX phình

Một quy tắc quá rộng:

```proguard
# Cố ý minh họa anti-pattern:
-keep class com.example.** { *; }
```

Có thể làm R8 không được phép loại/đổi tên nhiều class thực tế không cần.

### Hướng thay thế

- Chỉ giữ đúng lớp/member được dùng qua reflection/JNI.
- Khi thư viện hỗ trợ, dùng consumer rules do tác giả SDK cung cấp.
- Điều tra ảnh hưởng của từng keep rule bằng báo cáo R8 và so DEX.
- Test đường cần reflection không hiện rõ trong call graph: Room converters, JSON parser, plugin SDK, navigation/deeplink và callback class loaders.
- Không xóa keep rules chỉ vì thấy DEX giảm: test release phải chứng minh không phá runtime.

### Đặc biệt với Room

Room/KSP tạo mã compile-time cho DAOs; không suy rằng **mọi** lớp Room đều cần keep thủ công, cũng không suy không có path nào dùng reflection ở library khác. Quyết định theo **bản library hiện dùng và cách app sử dụng**.

## 25. Resource shrinking: đừng để asset động biến mất

Một tài nguyên có thể được gọi bằng ID hoặc tên dựng động:

```kotlin
val iconId = resources.getIdentifier(
    dynamicIconName,
    "drawable",
    packageName
)
```

Nếu R8/resource shrinker không nhìn thấy reference tĩnh, cần cấu hình/resource keep policy phù hợp để tránh xóa nhầm.

### Quy trình

1. Lấy baseline `res/` và `resources.arsc`.
2. Bật shrink phù hợp version.
3. So tài nguyên bị loại và còn lại.
4. Kiểm các đường dùng động: remote config, widget, notification, XML reflection, library SDK.
5. Có test bản release sau shrink, trên các language/density cần hỗ trợ.
6. Chỉ dùng resource keep file khi thật sự cần, không giữ tất cả.

### Điều không thể trông chờ

`shrinkResources` không “phát hiện” và loại mọi dữ liệu thừa trong `assets/` tự động. Assets runtime mở theo đường dẫn, font/model/JSON thuộc package có thể tồn tại dù không có resource ID tham chiếu.

## 26. Tệp ảnh: tiết kiệm bytes mà không làm giao diện kém

Ảnh launcher, thumbnails mẫu, onboarding và hình minh họa thường làm `res/drawable*` tăng.

### Hướng kiểm

- Hình này có thực sự cần được đóng gói cục bộ không?
- Có thể dùng vector drawable thay nhiều PNG kích thước lớn không?
- Ảnh raster nên có dimensions và compression phù hợp?
- WebP/AVIF có được runtime/API/UI image loader hỗ trợ theo chính sách sản phẩm không?
- Có nhiều bản copy giống nhau ở `drawable-hdpi` và `assets` không?
- Ảnh có thể tải theo nhu cầu, lưu cache đúng offline policy không?
- Khi đổi format, chất lượng chữ/viền/icon/dark mode còn đúng không?

### Cảnh báo offline-first

Một ảnh onboarding có thể chuyển sang tải mạng nhưng app phải hoạt động khi chưa có mạng. Không biến một resource cần thiết trên màn Save hoặc trạng thái lỗi offline thành network-only chỉ để giảm APK.

## 27. Font: một family có thể kéo hàng loạt file

Giả sử thêm font:

```text
assets/fonts/notebook-regular.ttf    1.4 MiB
assets/fonts/notebook-medium.ttf     1.5 MiB
assets/fonts/notebook-bold.ttf       1.6 MiB
assets/fonts/notebook-italic.ttf     1.4 MiB
```

Tổng gần 5,9 MiB **raw** chỉ cho một family.

### Tối ưu có cân nhắc

- Định nghĩa weights/styles thực sự dùng; bỏ những file không cần.
- Cân nhắc variable font nếu thiết bị/runtime/Compose config hỗ trợ đúng.
- Subset glyph chỉ theo ngôn ngữ có cam kết; **tiếng Việt có dấu** phải còn đầy đủ.
- Test Latin, dấu sắc/huyền/hỏi/ngã/nặng, `đ/Đ` và tên người dùng đa ngôn ngữ.
- Đo lại kích thước và thời gian render/font fallback trên API thấp.
- Không strip glyph Unicode chỉ vì UI screenshot tiếng Anh trông đúng.

## 28. Language và density resource delivery

Android App Bundle cho phép Play phục vụ configuration-specific resources theo ngôn ngữ và screen density. Nhưng:

- Không phải mọi ứng dụng đều dùng split ngôn ngữ theo mặc định ở mọi kênh.
- Ứng dụng có **in-app language picker** cần kiểm việc thay đổi locale khi split tài nguyên ngôn ngữ chưa được cài.
- Loại resource configurations không dùng bằng build config có thể hữu ích, nhưng phải giữ ngôn ngữ/hardware được hỗ trợ.
- Không loại `values-vi` chỉ vì máy CI để `en-US`.
- Tablet/foldable/large fonts cần tài nguyên phù hợp density/form factor.

### Bẫy

`“Chúng ta chỉ phân phối vi và en để giảm size”` chỉ hợp lý khi đây là **chính sách hỗ trợ sản phẩm**, không phải thủ thuật bỏ qua người dùng ngôn ngữ khác hoặc màn hình hiện thông báo lỗi bằng tiếng khác.

## 29. Native libraries và ABI: nguồn delta lớn

Native `.so` thường nằm trong đường `lib/<ABI>/` khi đóng gói APK.

```text
lib/
├── arm64-v8a/libphoto_codec.so
├── armeabi-v7a/libphoto_codec.so
└── x86_64/libphoto_codec.so
```

### Các câu hỏi

- Tại sao thư viện native tồn tại? SDK nào kéo vào?
- ABI nào thật sự được sản phẩm hỗ trợ?
- Cùng một thư viện có ở nhiều dependency/AAR rồi bị chọn phiên không phù hợp không?
- Symbol/debug sections đã được strip theo build pipeline đúng chưa?
- Native debug symbols đã được upload riêng đúng chỗ để debug crash chưa?
- Thay codec có ảnh hưởng ảnh offline/thiết bị ARM32 không?
- Có thay đổi page size/ABI/runtime constraints theo phiên Android và Play policies không?

### Không được làm

Bỏ `armeabi-v7a` hoặc `x86_64` chỉ vì giảm file universal mà không kiểm chính sách hỗ trợ thiết bị. Nếu Play phục vụ splits, bỏ ABI có thể làm một số thiết bị không cài/chạy được app.

## 30. Native debug symbols khác thư viện cần chạy

Trong release pipeline, nên phân biệt:

- **Runtime `.so`:** cần để thực hiện JNI/native code.
- **Debug symbols:** dùng để symbolicate native stack traces; có thể được tạo/upload/lưu riêng theo quy trình.
- **Unstripped binaries:** hữu ích cho debug nội bộ nhưng có thể nặng và không nên bị đưa nhầm vào runtime package khi không cần.
- **Symbol archives:** là artifact riêng, không phải dependency runtime cho Play user.

### Cách kiểm

APK Analyzer mở `lib/<ABI>`, so raw sizes và biết bản release có strip không. Giữ artifacts native symbols an toàn để phân tích crash; **đừng xóa symbol files khỏi CI artifacts nếu việc này khiến crash native khó điều tra**, và cũng không cho upload symbols vào `assets` của APK.

## 31. Assets, res/raw và tài nguyên mẫu là nơi chứa “ngoài ý muốn”

Ví dụ source set sai:

```text
app/src/main/assets/
    templates/default-note.json      # Có thể hợp lệ
    demo/notes-test.db               # Không nên phát hành nếu là dữ liệu thử
    qa/screenshots.zip               # Không nên
    staging-config.json              # Cần review nghiêm ngặt
    signing/upload-key.jks           # Tuyệt đối không
```

### Kiểm ở hai tầng

- **Source:** file đang nằm dưới `main`, `debug`, `release`, `androidTest` hay một module/library?
- **Final artifact:** APK Analyzer/bundle inspection cho thấy đường nào thật sự đã được đóng gói?

### Sửa đúng

Di chuyển fixture sang `src/test/resources` hoặc `src/androidTest/assets` tùy bài kiểm, hoặc đặt ở kho fixture test riêng. Không dựa duy nhất vào tên file “test” vì một file tên `user_data.json` cũng có thể chứa dữ liệu mẫu, và một file tên `defaults.json` có thể là hợp lệ.

## 32. Source sets và variant: ranh giới phát hành

Một dự án có thể bố trí:

```text
app/src/main/
app/src/debug/
app/src/release/
app/src/androidTest/
app/src/test/
app/src/staging/
app/src/production/
```

### Quy tắc

- `main` đi vào các variants tương ứng.
- `debug` chỉ nên chứa tooling/debug sample không muốn phát hành.
- `release` chứa cấu hình release phù hợp, không chứa secret.
- `androidTest` đóng gói vào **test APK**, không phải release APK chính trong cách build thông thường.
- Product flavor `staging` và `production` có thể có resources khác nhau.
- Library AAR cũng có assets/resources/manifest hợp nhất vào app cuối.

**Chỉ nhìn `src/main` chưa đủ:** một AAR third-party có thể đem file/assets nhạy cảm hay quyền ngoài mong đợi vào output. Kiểm **artifact cuối cùng**.

## 33. Packaging exclusions: loại đúng thứ, không che nguồn rò rỉ

Android Gradle Plugin có các quy tắc đóng gói Java resources/JNI/resources tùy phiên bản. Ví dụ với DSL thông dụng:

```kotlin
android {
    packaging {
        resources {
            excludes += "/META-INF/AL2.0"
            excludes += "/META-INF/LGPL2.1"
        }
    }
}
```

**Đây là ví dụ cú pháp**, không phải lời khuyên xóa license files bằng mọi giá. Nghĩa vụ bản quyền/attribution của dependencies cần được đáp ứng theo giấy phép. Cũng không nên dùng `excludes += "**/*test*"` vô điều kiện: có thể loại file runtime cần thiết.

### Quy trình an toàn

1. Ghi đường dẫn cụ thể gây thừa.
2. Xác định file đến từ module nào.
3. Thử **sửa source/dependency** trước.
4. Nếu phải exclude, giới hạn path càng hẹp càng tốt.
5. Kiểm library license/attribution và behavior trên release.
6. Bật CI assertion để file đó không quay lại.
7. Không dùng excludes để che việc keystore đã tồn tại trong repo/history; cần xử lý bảo mật gốc.

## 34. Metadata/signing làm tăng size nhưng không phải “rác”

Một APK có metadata/signatures cần thiết cho xác minh integrity và cài đặt. AAB có manifest và metadata cho delivery.

### Không xóa tùy tiện

- APK Signing Block/certificates cần thiết cho xác minh APK.
- Manifest và resources table cần cho runtime.
- Metadata bundle để Play tạo APKs đúng.
- License/attribution bắt buộc theo thư viện.
- Các resource IDs/keep data cần cho code gọi dynamic.

Nếu chênh lệch ở mục `other/metadata`, xem signing configuration hoặc build tools change trước khi xóa file “không hiểu”.

## 35. Bảo mật: file nhỏ có thể nguy hiểm hơn 10 MiB rác

Ví dụ một tệp `assets/service-key.json` chỉ 2 KiB nhưng chứa private key có quyền production. Đây là lỗi **chặn release tức thì**, dù package size không tăng đáng kể.

### Phân loại scan

| Nội dung phát hiện | Mức rủi ro | Hành động |
| --- | --- | --- |
| Private signing key/keystore password | Rất cao | Dừng release; xử lý/rotate theo quy trình |
| Backend token có quyền đọc/ghi production | Rất cao | Thu hồi token, bỏ khỏi app và điều tra |
| Debug/staging endpoint | Tùy ngữ cảnh | Review, loại nếu trái chính sách |
| Test DB chứa dữ liệu người dùng thật | Rất cao | Dừng release, xử lý dữ liệu và lịch sử |
| Demo note vô hại, public | Thấp nhưng thừa | Di chuyển test source set, giảm size |
| Public API key bị hạn chế theo app | Cần đánh giá theo provider | Không tự coi là secret tuyệt đối hay vô hại |
| App signing **certificate public** | Bình thường | Không xóa chứng thư khỏi signature |
| License text được yêu cầu | Hợp lệ/cần giữ | Tuân nghĩa vụ license |
| Code/resources của Worker/Room | Hợp lệ nếu app cần | Không strip nếu làm hỏng tính năng |

### Một sự thật quan trọng

**Mọi byte nằm trong app được giao cho người dùng phải được xem là có thể bị đọc hoặc phân tích ngược.** R8 obfuscation, Base64, XOR hay “giấu trong native .so” **không biến một secret server thành an toàn**.

## 36. Cấu hình BuildConfig và resources không phải kho mật khẩu

Ví dụ anti-pattern:

```kotlin
// SAI: đây là giá trị giả, không dùng secret thật.
buildConfigField(
    "String",
    "BACKEND_ADMIN_TOKEN",
    "\"not-a-real-token\""
)
```

Một string được compile vào DEX hoặc resources có thể bị trích xuất; obfuscation không bảo vệ được secret.

### Đường đúng

- Server giữ token bí mật và thực hiện quyền privileged.
- App chỉ nhận credentials giới hạn của **người dùng/phiên**, theo flow xác thực phù hợp và lưu trữ an toàn.
- Public config như feature flags/endpoint có thể nằm trong gói nếu chính sách cho phép.
- API key vốn thiết kế để công khai trong mobile client vẫn cần giới hạn theo **package name/certificate/quota** theo hướng dẫn provider.
- Upload key/keystore private material chỉ tồn tại trong trusted release environment, không trong app.

**Không dán token thật vào ví dụ, bugreport, CI log hoặc file Markdown.**

## 37. Quét artifact cuối mới là bằng chứng phân phối

Một repository có thể sạch nhưng dependency AAR hoặc bước generate của plugin vẫn thêm file vào gói cuối. Vì vậy phải phân biệt:

```text
Source code review
  + dependency / AAR review
  + merged manifest review
  + APK / AAB final artifact scan
  + device install / runtime verification
```

### Những nơi đáng rà soát

- `assets/`, `res/raw/`: JSON, DB, CSV, log, screenshot, certificates.
- `classes*.dex`: chuỗi constants, URL, tên module debug, hard-coded keys.
- `lib/<ABI>/*.so`: symbol/strings, native SDK telemetry hoặc endpoints.
- Manifest hợp nhất: quyền, exported components, debuggable.
- Asset packs/feature modules: file có thể không có trong base APK nhưng vẫn có trong AAB.
- Packaging metadata, tệp license và resources thuộc dependencies.

**Không chỉ grep source tree rồi kết luận release không chứa secret.** Quét artifact là kiểm khác và cần làm gần bước phát hành.

## 38. Scan tên/path: nhanh, rẻ, nhưng không đủ

Một allowlist/denylist theo đường dẫn có thể cảnh báo:

```text
/assets/qa/
/assets/test-fixtures/
/assets/notes-test.db
/assets/.env
/assets/credentials.json
/assets/keystore.jks
/assets/production-dump.sql
/res/raw/debug_payload.*
/lib/*/libunused_demo.so
```

### Bằng chứng cần ghi

- Artifact name/commit SHA.
- Path của entry trong APK/AAB.
- Compressed/uncompressed byte counts, khi công cụ hỗ trợ.
- Hash artifact, verdict PASS/WARN/FAIL.
- Nguồn đã điều tra: source set hay dependency.
- Lý do allowlist nếu có.

### Các giới hạn

- Một file tên `config.json` có thể chứa token mà tên không nói gì.
- Một file tên `test_data.json` có thể là nội dung công khai cần cho tutorial.
- Một tệp bí mật có thể bị đổi tên thành `defaults.dat`.
- Tên `secret` có thể chỉ là placeholder trong thư viện test an toàn.

Vì vậy quét path là **lớp thứ nhất**, không đủ để chứng minh sạch nội dung.

## 39. Quét giá trị/chuỗi: ưu tiên bảo vệ dữ liệu

Nội dung có thể chứa:

- Private-key PEM markers, keystore binaries hoặc credential JSON.
- URL chứa user/password, API key trong query string.
- `Authorization: Bearer ...` đã bị hard-code.
- Tên host admin/staging/debug không được phép.
- PII trong seed DB: email/điện thoại/bản ghi người thật.
- Internal infrastructure URLs, đường dẫn file nội bộ.
- Debug toggles có thể bật chế độ bỏ qua xác thực.
- Tên package/class hay log message nhạy cảm.

### Cách thiết kế scanner

1. Chỉ chạy với artifacts thuộc **trusted CI environment**, tránh gửi cho dịch vụ ngoài không được phê duyệt.
2. Áp dụng rule theo encoding/format phù hợp: plain text, JSON, DEX strings hoặc native bytes.
3. Tách **high confidence** (private key marker) và **heuristic** (keyword `token`).
4. Chỉ xuất **file path, rule ID và vị trí đã redact**, không in nguyên secret vào logs.
5. Có allowlist được review, hết hạn và giới hạn path/giá trị cụ thể.
6. Kiểm cả false positives lẫn false negatives bằng fixture **giả lập**, không dùng secret thật.

### Điểm bắt buộc

**Một kết quả quét âm tính không chứng minh không có secret**: secret có thể được nén, mã hóa, tách chuỗi hoặc đặt trong native library. Giải pháp gốc là **không thiết kế app client mang thông tin bí mật có quyền server-side**.

## 40. Manifest cuối cùng: xem điều gì thực sự được phân phối?

Một dependency thêm permission hoặc provider qua manifest merge, nên file `src/main/AndroidManifest.xml` riêng có thể không phản ánh toàn bộ.

Các lệnh APK test:

```bash
apkanalyzer manifest print app-production-release.apk
apkanalyzer manifest permissions app-production-release.apk
apkanalyzer manifest debuggable app-production-release.apk
apkanalyzer manifest application-id app-production-release.apk
apkanalyzer manifest min-sdk app-production-release.apk
apkanalyzer manifest target-sdk app-production-release.apk
```

### Checklist

- `android:debuggable` có bị bật trên productionRelease không?
- `uses-permission` có ngoài chính sách privacy/store không?
- `exported` của activity/service/receiver/provider có đúng policy không?
- Provider authorities có trùng/lộ không?
- Có activity test/debug trong production APK không?
- `applicationId` và versionCode đúng cho track phát hành không?
- Có permission được một SDK transitive thêm nhưng không dùng nữa không?

### Không kết luận vội

Một permission xuất hiện trong manifest không có nghĩa app sẽ tự dùng nó ngay lập tức; nhưng vẫn có thể tác động đến quyền truy cập, trải nghiệm và Play policy. Cần review **vì sao có permission** và xác định có cần giữ/loại.

## 41. WorkManager manifest entries không tự là “rác”

WorkManager có thể cung cấp các component/initializer/scheduler metadata để lập lịch và khôi phục tác vụ nền. Khi mở manifest release, bạn có thể gặp các provider/receiver/service không do mình viết tay.

### Phân biệt

- **Hợp lệ:** thành phần do WorkManager/AndroidX cần để khởi tạo và schedule work.
- **Ngoài ý muốn:** component của một SDK debug hoặc initializer bị thêm dù tính năng đã bỏ.
- **Sai cấu hình:** hai initializer không tương thích hoặc exported/permission không đúng yêu cầu.

### Cách quyết định

Đối chiếu dependency đang dùng, tài liệu phiên AndroidX WorkManager, manifest merger blame và runtime tests. **Đừng xóa mọi provider/receiver lạ**: có thể khiến queue offline không đồng bộ sau khi khởi động lại app.

## 42. Room schema và dữ liệu test: hai thứ khác nhau

Trong dự án Room:

- `schemas/*.json` là mô tả schema phục vụ migration tests, có thể được version control hoặc đóng gói trong **test assets** theo cấu hình.
- `notes-test.db` là fixture dữ liệu cần kiểm trên JVM/instrumentation.
- `Room runtime SQLite/DAO` là thành phần ứng dụng thật.
- `NoteEntity` và generated code DAO là mã build cần để app chạy.

### Rủi ro

Một script copy cả thư mục `schemas` hoặc `fixtures` vào `src/main/assets` nhằm “để test cho dễ” có thể làm bundle phình và lộ dữ liệu thử nghiệm. Ngược lại, xóa generated runtime code để giảm DEX có thể làm DAO không tồn tại.

### Kiểm

- Migration test sử dụng fixture thuộc test APK/runner, không dùng data production.
- Test upgrade từ database schema cũ với note/outbox pending.
- App cài release mới vẫn mở DB cũ và giữ account IDs/revisions.
- Final APK/AAB không chứa `qa_notes.db` hoặc dữ liệu mẫu nhạy cảm.
- R8 không loại class/member mà Room/serialization runtime thực sự cần.

## 43. Debug URLs và nội dung cấu hình: phân loại có căn cứ

Ví dụ trong DEX/resources phát hiện:

```text
https://staging.example.invalid/api
https://api.example.invalid/v1
FeatureFlag.DEBUG_NETWORK_LOG=true
```

Các host trên là **giả lập, không truy cập được**.

### Điều tra

- Có build flavor/BuildConfig sai đưa staging vào production không?
- Chỉ là string vô hại ở code không reachable, hay có thể được dùng khi runtime?
- Có cơ chế remote-config fallback cho test không?
- Có ghi body ghi chú/token vào log khi debug flag bật không?
- R8 có loại code đường debug khỏi release thật chưa?
- Policy bảo mật có cấm phân phối host nội bộ hay không?

### Khắc phục

Chia cấu hình theo variant và giữ giá trị public có chủ đích. Những secret phải được xử lý server-side; **không chỉ xóa string khỏi APK rồi coi hệ thống được bảo vệ**.

## 44. Library license/notice: tránh tối ưu sai vì “trông không dùng”

Một tệp `META-INF/LICENSE` hoặc `NOTICE` có thể xuất hiện do dependency. Về dung lượng, văn bản license thường nhỏ; về pháp lý, một số giấy phép yêu cầu attribution.

### Quy trình

1. Xác định dependency và license obligations.
2. Kiểm nơi/định dạng cung cấp notice theo chính sách sản phẩm.
3. Nếu có file duplicate thật, xem hướng dẫn packaging của SDK.
4. Không xóa notice chỉ để giảm vài KB khi chưa đánh giá nghĩa vụ.
5. CI có thể kiểm allowlist licenses và SBOM, tách với size budget.

Cùng là “nội dung ngoài ý muốn”, nhưng **không phải mọi metadata lạ đều có thể loại bỏ**.

## 45. Play App Signing: upload key khác app signing key

Đối với app mới phân phối qua Google Play, Play App Signing là đường phổ biến và theo chính sách Play; app bundle được ký bằng **upload key**, Google Play ký các APK giao cho người dùng bằng **app signing key**.

```mermaid
flowchart LR
    CI["Trusted release CI"] --> AAB["AAB signed by upload key"]
    AAB --> PLAY["Google Play / Play App Signing"]
    PLAY --> APKS["Device-targeted APKs signed with app signing key"]
    APKS --> DEV["User devices"]
```

### Phân biệt ranh giới bảo mật

- **Upload key private:** phải giữ bí mật trên môi trường phát hành được bảo vệ.
- **App signing key private:** do Google Play quản lý khi Play App Signing được cấu hình theo chính sách.
- **Certificate public:** có thể dùng cho fingerprint, đăng ký với API provider; không phải private key.
- **APK signature:** cần để cài đặt/cập nhật; không xóa vì “tốn bytes”.
- **Local `bundletool` test keys:** không phải chứng cứ ký bằng app signing key của Play.

### Không nhầm

Nếu một APK lấy từ Play có fingerprint chứng thư khác bản test APK do CI ký upload key, đây có thể là **hành vi bình thường** của Play App Signing. Phải so đúng loại artifact/trust chain, không tự kết luận package bị sửa trái phép.

## 46. Kiểm release signing và identity của artifact

Với APK dùng để cài nội bộ, có thể dùng công cụ `apksigner` thuộc Android SDK Build Tools:

```bash
apksigner verify --verbose --print-certs app-production-release.apk
```

### Những gì xác nhận được

- Cấu trúc chữ ký APK được công cụ xác minh.
- Thông tin chứng thư/fingerprint (public) có thể đối chiếu.
- Có thể phát hiện APK bị sửa nội dung mà chữ ký không hợp lệ.

### Những gì chưa đủ

- Không chứng minh APK đúng commit hiện tại chỉ từ signature pass.
- Không chứng minh AAB được Play chấp nhận.
- Không chứng minh tất cả QA tests đã chạy.
- Không bảo đảm không chứa file debug/secret.
- Không so được với **upload-key fingerprint** khi APK được ký bằng **app signing key** mà không biết chính sách Play.

Bản AAB không dùng `apksigner` để ký. Với Play release, dùng đúng công cụ/quy trình signing và kiểm Play Console track artifact.

## 47. Artifact provenance: đúng build quan trọng hơn đúng tên file

Đừng nhận một file tên `app-release.aab` làm bằng chứng đủ.

### Metadata đề xuất

```text
Artifact: app-production-release.aab
Commit SHA: <sha-of-trusted-commit>
CI workflow run/attempt: <id>
Build variant: productionRelease
Gradle/AGP/Kotlin/Compose/Room: recorded versions
ApplicationId/versionCode: recorded
R8/resource shrinking settings: recorded
AAB SHA-256: <sha256>
Upload signing step: protected job
Size measurement: tool version and device specs
QA gates: unit + Room migration + UI + offline sync
Security scan: pass / exception reviewed
```

### Không lộ thông tin nhạy cảm

Report chứa checksum, public certificate fingerprint và tool versions là hữu ích; **không ghi private keystore, storePassword, keyPassword hoặc token Google Play** vào artifacts/logs.

## 48. Kiểm mã độc/nhầm file trước ký, và kiểm lại artifact sau ký

Một pipeline tin cậy có thể làm:

```text
Checkout protected commit
  → Build release variant
  → Analyze unsigned/staging artifact (nếu pipeline cho phép)
  → Size/security/manifest checks
  → Unit + integration + device regressions
  → Sign/upload bằng credential bảo vệ
  → Hash final artifact + provenance
  → Play internal track test
  → Approval/rollout
```

### Vì sao hai thời điểm?

- Scan trước ký giúp phát hiện file ngoài ý muốn trước khi dùng secrets phát hành.
- Sau ký phải xác minh **artifact cuối** là đúng version và không bị đổi/chọn nhầm file.
- Test track trên Play kiểm đường delivery/signing/splits thực tế.
- Không dùng file từ cache/artifact của PR không tin cậy làm đầu vào ký release.
- Không lưu secret trong Gradle project files hoặc cache chung để chạy được trên mọi nhánh.

## 49. Kích thước không phải một số có thể “đặt ngưỡng” vô điều kiện

Một size budget có thể gồm:

| Ngân sách giả định | Đơn vị | Ví dụ policy |
| --- | --- | --- |
| Initial download trên thiết bị P | MiB | Không vượt 22 MiB |
| Initial download trên nhóm RAM thấp Q | MiB | Không vượt 18 MiB |
| Delta thiết bị P so R1 | MiB | Cảnh báo nếu tăng trên 2 MiB |
| Asset file không được phép | Đường dẫn | **FAIL** nếu có bất kể size |
| Private key/credential pattern | Detection | **FAIL** nếu xác nhận |
| Production manifest debuggable | Boolean | **FAIL nếu true** |
| Native ABIs | Danh sách | Phải thỏa support matrix |
| VersionCode/applicationId | Giá trị | Đúng release track |

Các con số 22/18/+2 chỉ là **ngưỡng minh họa**, phải được quyết định theo sản phẩm, nhu cầu thị trường và khả năng mạng/thiết bị của người dùng.

### Budget kiểu gì có ích?

- Cảnh báo khi delta tăng bất thường.
- Chặn release nếu vi phạm yêu cầu bảo mật hay tương thích.
- Cho phép ngoại lệ về size **có lý do, chủ sở hữu, test và hạn hết hiệu lực**.
- Không làm false-positive “R8 tạo file nhỏ khác 1 byte” trở thành outage CI hàng ngày.

## 50. So sánh đúng bản trước, không so nhầm flavor

Một phép so đáng tin:

```text
R1: productionRelease, targetSdk 35, same ABI/language spec
R2: productionRelease, targetSdk 35, same ABI/language spec
                  ↓
Compare AAB-to-AAB, APK-to-APK, device download-to-download
                  ↓
Get deltas and identify contributors
```

Sai:

```text
Before: stagingDebug universal APK 65 MiB
After: productionRelease AAB 31 MiB
Conclusion: "Giảm 34 MiB nhờ code change".
```

Build type, artifact format, R8 và device targeting khác nên kết luận không hợp lệ.

## 51. Có thể lập size/security CI gate như thế nào?

Một job CI có thể gồm:

```mermaid
flowchart TD
    A["Build productionRelease AAB"] --> B["Verify artifact SHA / versionCode"]
    B --> C["Generate .apks with bundletool"]
    C --> D["Measure selected device specs"]
    D --> E["Analyze APK structure / manifest"]
    E --> F["Check prohibited paths, secrets, permissions"]
    F --> G{"Hard policies pass?"}
    G -- "Không" --> BLOCK["Fail release / security response"]
    G -- "Có" --> H["Compare sizes to baseline"]
    H --> I{"Size within budget?"}
    I -- "Không" --> REVIEW["Require reviewed exception"]
    I -- "Có" --> TEST["Regression suite"]
    REVIEW --> TEST
    TEST --> J{"All required tests pass?"}
    J -- "Có" --> APPROVE["Approve trusted release job"]
    J -- "Không" --> BLOCK
```

**Với nghi ngờ lộ secret, không được dùng nhánh “exception size” để cho qua:** bảo mật là một kiểm soát tách biệt.

## 52. Pseudocode cho một bộ kiểm size không phát tán secrets

Hợp đồng đầu vào:

```json
{
  "artifact": "app-production-release.aab",
  "artifact_sha256": "<sha256>",
  "baseline_commit": "<sha-r1>",
  "target_devices": [
    "arm64-vi-api35",
    "armv7-en-api28",
    "x86_64-en-api33"
  ],
  "max_growth_mib": 2.0
}
```

Pseudocode, **không phải CLI có sẵn**:

```text
function validateRelease(bundle, deviceSpecs, baseline):
  assert bundle identity, SHA, variant, versionCode
  apks = bundletool.buildApks(bundle)
  for spec in deviceSpecs:
      current = bundletool.estimateDownloadBytes(apks, spec)
      prior = baseline.estimateForSameSpec(spec)
      record current, prior, absoluteDelta, percentDelta
  paths = inspectAllBundleModulesAndGeneratedApks(bundle, apks)
  reject confirmed forbidden paths
  scan bytes/strings with redaction and allowlisted rules
  read final merged manifest and enforce policies
  report count, paths, rule IDs; NEVER print matching secret values
  assert required tests from current run passed
  return PASS / REVIEW_REQUIRED / FAIL
```

### Không coi pseudocode là một API thật

`bundletool.estimateDownloadBytes` ở trên là **tên minh họa**. Trong script thực tế, gọi CLI `get-size total --apks=... --device-spec=...` và parse output theo định dạng của phiên bundletool đã pin.

## 53. Một kế hoạch size regression theo CI

Ví dụ quy trình kiểm tra PR và trước release:

| Tầng | Chạy lúc nào | Mục tiêu |
| --- | --- | --- |
| PR build smoke | Mỗi PR | Compile và phát hiện dependency mới lớn |
| Release variant inspect | PR liên quan packaging/deps và release | Size delta, manifest và forbidden files |
| Nightly bundletool matrix | Theo lịch | Tương thích ABI/locale/density và size distribution |
| Security scanning | Mọi release candidate, có thể trên PR | Ngăn keys/test data/flags lộ |
| Room migration tests | Khi schema đổi + release | Không mất note/outbox offline |
| Device install/sync tests | Theo ma trận API/OEM | Tính năng không hỏng sau R8/splits |
| Play internal testing track | Release candidate | Xác nhận delivery/signing thật |
| Production telemetry | Sau rollout | Crash/ANR, install/update failures |

**Dùng caching để tải toolchain nhanh** nhưng không bỏ qua việc kiểm artifact cuối và kết quả test của commit hiện tại.

## 54. Báo cáo sự cố “gói tăng mà không hiểu vì sao”

Một báo cáo có thể kiểm chứng:

```text
Issue ID: SIZE-2026-001
Baseline SHA: <r1>
Candidate SHA: <r2>
Variant: productionRelease
AAB: 28 → 37 MiB (+9 MiB)
Universal APK: 42 → 53 MiB (+11 MiB)
ARM64/vi/API35 download: 17 → 20 MiB (+3 MiB)
Emulator x86_64 download: 19 → 25 MiB (+6 MiB)

Analysis (universal APK):
  DEX: +1.1 MiB
  Resources: +0.2 MiB
  Assets: +3.0 MiB
  Native: +6.0 MiB
  Other: +0.7 MiB

Hypotheses:
  Native image SDK contributed ABI libs.
  Demo assets were accidentally packaged.
  R8 keep rules changed.

Security:
  Forbidden-path/manifest/secret scan verdicts.
  Findings reported without leaking matched values.

Actions:
  Identify dependency/asset source.
  Remove only unintended content.
  Build same variant, re-measure same specs.
  Run Room/WorkManager/Compose/release-signing gates.

Decision:
  Keep / Reject / Need evidence.
```

**Đây là biểu mẫu dùng số giả định**, không phải đã đo thực tế. Khi ghi báo cáo thật, phải đính kèm công cụ và phiên bản, artifact checksums, dữ liệu diff và đường dẫn bằng chứng nội bộ được kiểm soát.

## 55. Tối ưu size không được làm mất ghi chú offline

Trong ứng dụng ghi chú, dữ liệu người dùng được giữ bền qua **Room**, còn đồng bộ dùng **WorkManager**. Loại SDK/tệp/assets khỏi gói release phải giữ các bất biến:

1. `NoteEntity`, DAOs, converters và Room migration vẫn chạy.
2. `note + outbox` lưu trong cùng transaction trước khi UI báo saved.
3. Offline creation/edit/archive/unarchive vẫn hoạt động khi không có mạng.
4. WorkManager vẫn enqueue, khôi phục và xử lý command theo đúng account.
5. Server ACK chỉ cập nhật revision tương ứng, không ghi đè dữ liệu mới.
6. Đổi từ A→B không phát lại note A hoặc dùng token B cho outbox A.
7. Process death không xóa note đã commit.
8. Các phiên API và ABI được hỗ trợ vẫn khởi chạy/cài app.
9. Nếu có ảnh/file cục bộ, URI permissions và preview/upload vẫn đúng.
10. Các resource strings tiếng Việt và thông báo lỗi offline vẫn hiển thị.

### Câu hỏi khi một thư viện bị loại

“Sau khi bỏ thư viện X, test `Create → Save offline → Relaunch → Online Sync → Archive` trên **release-minified build** còn đúng không?”

Chạy chỉ unit test debug có thể không phát hiện code bị R8 bỏ nhầm hoặc library native thiếu một ABI.

## 56. Kiểm thử feature delivery và các modules ngoài base

Nếu app đóng gói tính năng scan ảnh/biểu đồ trong **dynamic feature module**:

- Feature có được tải lúc cài lần đầu hay theo nhu cầu?
- Code/resources của feature có vô tình vẫn nằm trong base không?
- Trên thiết bị offline, user mở feature chưa tải thì UX thế nào?
- Khi module tải thất bại, bản nháp Note Editor có mất không?
- Có duplicate assets giữa base và feature không?
- Công cụ size đang tính **initial install** hay tổng tất cả modules?
- Khi thay đổi delivery mode, phân tích lại Play Console/device-specific size.

### Không coi on-demand là miễn phí

Chuyển 10 MiB từ base sang on-demand có thể giảm initial download, nhưng người dùng cần tính năng ấy vẫn phải tải sau. Tính năng cốt lõi offline (xem/sửa ghi chú) không nên bị đẩy ra một module buộc tải mạng nếu trái yêu cầu sản phẩm.

## 57. Test size theo ABI và phiên Android

Ma trận tối thiểu minh họa:

| Profile | Trọng tâm |
| --- | --- |
| ARM64 API mới | Đối tượng phổ biến và native SDK mới |
| ARMv7 API thấp nhất được hỗ trợ | Tương thích thư viện/ABI 32-bit nếu app còn hỗ trợ |
| x86_64 emulator | Test lab và ABI native tương ứng |
| Compact phone, vi-VN | Giao diện tiếng Việt và download locale split |
| Tablet/large-screen | Assets/layout theo density và feature modules |
| Thiết bị không có Google Play | Phân biệt kênh sideload với Play delivery |

### Kiểm sau cài đặt

- APK splits cài đủ, app mở không crash do `UnsatisfiedLinkError`.
- Room tạo/migrate database thành công.
- WorkManager tasks vẫn có đường scheduler phù hợp.
- Thư viện ảnh load được trên từng ABI.
- Back/IME/Edge-to-edge/localization hoạt động.
- Không có crash reflection sau R8.

Không suy rằng một emulator API 33 chạy được là mọi ABI/API đều hỗ trợ.

## 58. Khi tối ưu R8 và resource shrinking, luôn có regression suite release

Một test suite cần cả **behavior và quy tắc build**:

```text
Build:
  productionRelease minified with selected AGP/R8 config
  bundletool produces device-specific APKs
  manifest permissions + debuggable reviewed

Behavior:
  Login A
  Create note offline
  Save + verify Room row and outbox pending
  Relaunch after process death
  Turn network on and sync
  Verify server ACK/status
  Archive/unarchive
  Logout A; login B; ensure no A state visible
  Open image attachment (if enabled)
  Test app language switch, typography, font glyphs
  Run on supported ABI/API profiles
```

### Vì sao không đủ khi debug pass?

Debug variant có thể không minify, sử dụng dependencies khác, manifest khác, logging/initialization khác. Một bug reflection hoặc native ABI chỉ xuất hiện trong release.

### Quy tắc kết luận

Không chấp nhận giảm DEX 4 MiB nếu release build crash khi Worker khôi phục sau reboot hoặc khi Room migration chạy với DB cũ.

## 59. Gỡ bỏ file thừa: bắt đầu từ source of truth

Ví dụ thấy:

```text
/assets/qa/demo-notes.sqlite      +1.8 MiB
/assets/templates/default.json    +0.1 MiB
/lib/arm64-v8a/libphoto.so        +2.2 MiB
```

### Hành động

- `demo-notes.sqlite`: xác định nguồn, chuyển sang `androidTest`/test fixture; kiểm release không còn, migration tests vẫn seed được.
- `default.json`: xem liệu là template offline cần thiết; nếu có, giữ.
- `libphoto.so`: xác định SDK và nhu cầu, đo đúng size theo thiết bị; không xóa chỉ vì file lớn.
- Tất cả thay đổi phải **rebuild bundle**, không sửa APK trực tiếp.
- Sau rebuild, so file-level diff và device-specific download size.
- CI assertion phát hiện file QA quay lại.

**Không chỉ dựa vào tên file**: tệp “demo” có thể là một phần tutorial cố ý được phân phối, còn `defaults.json` có thể chứa URL nội bộ ngoài policy.

## 60. Nếu phát hiện private key trong artifact, phản ứng trước tối ưu

Giả sử một scan **được kiểm soát** chỉ ra fingerprint/rule match trong `assets/credentials.json` của release candidate. Quy trình:

1. **Dừng phát hành** artifact/track liên quan.
2. Xác nhận có private material thực hay false positive, **không sao chép giá trị ra logs/chat**.
3. Kiểm phạm vi artifact đã được upload/trao tay/delivered chưa.
4. Thu hồi/rotate credential hoặc thực hiện quy trình **upload-key reset** nếu loại khóa tương ứng cần như vậy.
5. Với app signing key được quản lý qua Play, theo quy trình key upgrade/support chính thức; không tự khẳng định có thể “đổi app signing key tùy ý”.
6. Xóa file khỏi packaging source, sửa quy trình secret injection, rà repository/history/CI caches.
7. Tạo scan regression bằng **fake fixture** thay vì dùng secret thật.
8. Giữ incident record đúng retention và ownership.

### Nếu đã phát hành?

Dù release mới bỏ file, người dùng có thể vẫn sở hữu APK cũ; bí mật **đã lộ** phải được coi không còn bí mật. Obfuscation hoặc gỡ khỏi bản mới **không làm khóa cũ an toàn trở lại**.

## 61. Những kết luận thiếu căn cứ hay gặp

| Nhận định sai | Phát biểu đúng |
| --- | --- |
| “AAB tăng 9 MiB nên mọi user tải thêm 9 MiB.” | Đo download size theo device splits. |
| “Universal APK là size chính xác trên Play.” | Play có thể giao base/config splits theo thiết bị. |
| “`assets` 3 MiB chắc chắn là rác.” | Xem runtime usage và nguồn file. |
| “DEX lớn tức thư viện ấy vô ích.” | Phải kiểm dependency graph và code usage. |
| “Bật R8 thì mọi file ngoài ý muốn bị xóa.” | R8/resource shrinking có phạm vi và giới hạn. |
| “Không thấy key bằng grep tức không có secret.” | Scan strings không chứng minh an toàn tuyệt đối. |
| “R8 obfuscation bảo vệ admin token.” | Client có thể bị reverse engineer; không nhúng secret server. |
| “`META-INF` và signature là rác.” | Có metadata/chữ ký và nghĩa vụ license cần giữ. |
| “Chứng thư ký công khai là private key.” | Public certificate khác private signing material. |
| “Gỡ ABI x86_64 luôn là tối ưu tốt.” | Có thể phá hỗ trợ emulator/thiết bị mục tiêu. |
| “Remove resource vi vì test CI tiếng Anh pass.” | Có thể phá localization/tiếng Việt có dấu. |
| “APK Analyzer thấy manifest lạ nên xóa hết provider.” | WorkManager/SDK có thể cần component hợp lệ. |
| “Debug test pass thì release R8 không có lỗi.” | Phải test release-minified variant. |
| “APK nhỏ hơn thì install luôn nhanh hơn.” | Installation/ART/disk/Play delivery có nhiều yếu tố. |
| “File `app-release.aab` tồn tại nghĩa là đúng release.” | Kiểm SHA, run, variant, signing/provenance. |
| “Scan size PASS thay mọi kiểm thử.” | Size, security, correctness và release signing là gates riêng. |

## 62. Bài thực hành

Các bài sau là **20 tình huống độc lập**. Số liệu MiB chỉ mang tính học tập; không cộng delta của những bài khác nhau. Trước khi xem đáp án ở mục 63, hãy ghi: **Quan sát → Giả thuyết → Công cụ → Cách sửa → Kiểm hồi quy → Kết luận**.

### Bài 1 — AAB tăng nhưng user chỉ tải thêm một phần

Release AAB từ 28 lên 37 MiB; `bundletool get-size total` cho ARM64/vi tăng từ 17 lên 20 MiB.

**Yêu cầu:** Tính hai delta và giải thích vì sao chúng khác nhau. Con số nào liên quan initial download cho máy đó?

### Bài 2 — Universal và ARM64

Universal APK tăng 8 MiB do `lib/x86_64/libcodec.so`, còn số đo ARM64 tương ứng không đổi.

**Yêu cầu:** Có thể tuyên bố “mọi người dùng tải thêm 8 MiB” không? Cần kiểm nhóm nào?

### Bài 3 — Cùng MiB nhưng không cùng đơn vị

Báo cáo R1 dùng 20 MB hệ thập phân, R2 dùng 20 MiB hệ nhị phân.

**Yêu cầu:** Hai lượng có bằng nhau không? Đổi 20 MiB sang MB xấp xỉ và giải thích rủi ro so sánh.

### Bài 4 — APK Analyzer chỉ ra tài nguyên ảnh

APK Analyzer cho thấy `res/drawable` tăng 3 MiB sau khi thêm onboarding. Designer muốn bỏ mọi ảnh khỏi ứng dụng.

**Yêu cầu:** Thứ tự điều tra và tiêu chí chọn vector/compressed raster/remote asset?

### Bài 5 — DEX tăng khi thêm SDK

`classes.dex` tăng 1,1 MiB sau khi thêm image SDK. Team đề xuất xóa SDK không kiểm runtime.

**Yêu cầu:** Cần dùng công cụ nào để truy thư viện và kiểm những đường sử dụng nào?

### Bài 6 — Keep rule quá rộng

Build release chứa `-keep class com.example.** { *; }` và DEX lớn. Khi bỏ rule toàn bộ, app crash lúc mở một plugin dùng reflection.

**Yêu cầu:** Phương án sửa đúng giữa hai cực giữ tất cả và xóa tất cả?

### Bài 7 — Resource dùng bằng tên động

Icon error được chọn qua `getIdentifier(dynamicName,...)`. Sau resource shrinking, icon không hiển thị.

**Yêu cầu:** Nguyên nhân và cách cấu hình/kiểm đúng?

### Bài 8 — Font bị subset thiếu tiếng Việt

Team subset font chỉ giữ ASCII để giảm 2 MiB. Trên bản vi-VN, `“Đặng, Nguyễn, Cà phê”` hiển thị sai.

**Yêu cầu:** Có chấp nhận tối ưu không? Bộ test/glyphs cần có?

### Bài 9 — ABI bị gỡ không theo chính sách

Để giảm APK, CI bỏ `armeabi-v7a` trong khi app vẫn công bố hỗ trợ ARM32. Test trên flagship ARM64 pass.

**Yêu cầu:** Vấn đề nằm ở đâu và cần test gì?

### Bài 10 — KSP/Room schema fixture trong main assets

APK chứa `assets/qa_notes.db` với kích thước 1,8 MiB và dữ liệu ghi chú thử nghiệm.

**Yêu cầu:** Chuyển fixture đi đâu? Giữ migration tests thế nào?

### Bài 11 — Cấu hình staging trong release

Từ `apkanalyzer files list` thấy `assets/staging-config.json`; trong DEX có URL `staging.example.invalid`.

**Yêu cầu:** Có phải mọi staging string đều là lỗi bảo mật đã xác nhận? Cần điều tra gì và sửa thế nào?

### Bài 12 — Private key 2 KiB

Một artifact 15 MiB có file private-key JSON chỉ 2 KiB. Size budget vẫn PASS.

**Yêu cầu:** Release có được phép tiếp tục không? Thứ tự ứng phó?

### Bài 13 — Public certificate

Scanner phát hiện chứng thư ký public trong APK và tự đặt `SECURITY_FAIL`.

**Yêu cầu:** Phân biệt public cert với private key; policy scanner nên làm gì?

### Bài 14 — Một permission do thư viện thêm

Manifest hợp nhất có permission mới mà app team không khai báo trực tiếp.

**Yêu cầu:** Nên xóa thủ công trong APK không? Truy nguồn và đánh giá thế nào?

### Bài 15 — WorkManager initializer nhìn như rác

Team muốn bỏ một provider/receiver AndroidX vì không thấy trong code tự viết.

**Yêu cầu:** Rủi ro gì cho offline sync? Test nào bắt lỗi?

### Bài 16 — Sai cặp artifact trong benchmark

Before là `stagingDebug.apk` universal 60 MiB, after là `productionRelease.aab` 33 MiB. Report nói “đã tối ưu 27 MiB”.

**Yêu cầu:** Vì sao vô hiệu? Thiết kế so sánh hợp lệ.

### Bài 17 — AAB và upload signing

Team chạy `apksigner` trực tiếp trên `app-release.aab` để ký upload lên Play.

**Yêu cầu:** Điểm sai, công cụ/quy trình khác biệt APK và AAB?

### Bài 18 — Size budget “tối ưu” bằng cách xóa Worker

Một PR giảm DEX 0,9 MiB sau khi bỏ WorkManager dependency. Khi mất mạng, các note không sync khi online lại.

**Yêu cầu:** Có được chấp nhận không? Những invariants nào hỏng?

### Bài 19 — Scan âm tính

CI quét `assets` tìm `password` và `secret`, không thấy gì nên kết luận artifact an toàn tuyệt đối.

**Yêu cầu:** Nêu tối thiểu bốn lỗ hổng của cách scan này và cách xây layered checks.

### Bài 20 — Đề xuất release gate tổng hợp

App có Compose, Room, WorkManager, module đính kèm ảnh native, Play App Signing, vi-VN và hai tài khoản. Release candidate tăng AAB 9 MiB, universal APK 11 MiB; ARM64 initial download tăng 3 MiB.

**Yêu cầu:** Thiết kế quy trình điều tra tối thiểu **10 bước**, gồm size đo đúng, truy nguồn, nội dung không được phép, chữ ký/provenance, test offline/ABI/localization và quyết định giữ/bỏ.

## 63. Tự đối chiếu và hướng giải

**Bài 1:** AAB tăng `37−28=9 MiB`, ARM64/vi estimated download tăng `20−17=3 MiB`. AAB chứa nhiều cấu hình/module; máy chỉ nhận phần được chọn. Với câu hỏi tải trên profile đó, dùng download estimate **3 MiB** (đối chiếu Play Console khi quyết định phát hành).

**Bài 2:** Không. Universal có thể chứa nhiều ABI; ARM64 không nhận x86_64 native library qua split delivery phù hợp. Kiểm x86_64/ABI khác trong support matrix và kênh sideload universal trước khi đổi chính sách.

**Bài 3:** Không. `20 MiB = 20 × 1.048.576 bytes = 20.971.520 bytes ≈ 20,97 MB`. Nếu trộn MB/MiB, delta báo cáo có thể sai gần 4,86% dù lượng dữ liệu như nhau.

**Bài 4:** Xác nhận source images/versions, xem có trùng/unused không, đo raw/download delta, ưu tiên vector cho icon đơn giản hoặc raster nén phù hợp chất lượng/API. Remote asset chỉ khi offline UX cho phép; test hiển thị trên density/theme/font scale.

**Bài 5:** Dùng APK Analyzer DEX tree và mapping đúng build, `apkanalyzer dex packages`, `dependencyInsight` theo releaseRuntimeClasspath. Kiểm image attach/preview/offline upload, native JNI, release-minified runtime và license; không xóa SDK chỉ từ byte delta.

**Bài 6:** Thu hẹp keep rules đúng reflection entry points, dùng consumer rules/keep annotations nếu có, kiểm R8 analyzer và test plugin runtime. Không giữ toàn package, không bỏ bảo vệ của entry points bắt buộc.

**Bài 7:** Shrinker khó thấy resource được tham chiếu bằng string động. Dùng resource keep policy hẹp hoặc thay bằng direct resource references khi được; test release-minified bản có flag/dynamicName và nhiều API/locale.

**Bài 8:** Không chấp nhận: font tiếng Việt bị hỏng. Giữ đầy đủ glyphs/Unicode composition, `Đ/đ` và tổ hợp dấu, kiểm vi-VN, title dài, TalkBack/text rendering; chỉ subset sau khi profile font usage và fallback đúng.

**Bài 9:** Bỏ ABI đang hỗ trợ có thể làm app không cài/chạy hoặc thư viện native không load trên ARM32. Xác nhận số liệu distribution/policy, test ARMv7 thật/emulator, Play split delivery và `UnsatisfiedLinkError`.

**Bài 10:** Đưa database fixture vào `src/androidTest/assets` hoặc kho test fixture phù hợp; migration tests dùng DB cũ/schema export để xác nhận dữ liệu note/outbox còn. Rebuild và assert APK release không còn `qa_notes.db`.

**Bài 11:** Chưa chắc là secret hay đường chạy reachable, nhưng là finding cần review. Đọc contents trong kênh bảo mật, xác định flavor/source set/BuildConfig, kiểm production runtime có dùng endpoint không, loại debug config trái policy và test release.

**Bài 12:** **Không.** Dừng release; xác nhận private content an toàn, thu hồi/rotate credential theo provider, kiểm artifact đã phát chưa, sửa source/CI và rà historical artifacts, tạo scanner regression không dùng secret thật. Size PASS không vượt security gate.

**Bài 13:** Certificate/public fingerprint được phân phối theo mô hình chữ ký, khác private key. Scanner phải phân loại đúng loại tài liệu và không tự xóa chữ ký; chỉ fail khi có private signing material/credential ngoài chính sách.

**Bài 14:** Không sửa thủ công APK. Dùng APK Analyzer merged manifest và manifest merger/dependency graph để tìm SDK đưa permission vào; đánh giá chức năng/policy, loại qua dependency hoặc manifest merge rule có căn cứ, kiểm runtime/Play policy.

**Bài 15:** Có thể làm WorkManager không khởi tạo/schedule hoặc recover outbox sau process restart. Kiểm tài liệu WorkManager version và manifest merger; chạy offline→online, process death/reboot tests trước khi gỡ component.

**Bài 16:** Không so cùng định dạng/variant/R8/delivery. So R1 vs R2 `productionRelease.aab`, hoặc universal APKs cùng variant, hoặc device-specific downloads cùng spec. Ghi SHA, AGP, R8, device specs.

**Bài 17:** `apksigner` dùng với APK, **không dùng để ký AAB**. AAB upload theo quy trình signing cho bundle (Gradle signing/jarsigner tương ứng), Play App Signing quản lý chữ ký APK giao cho thiết bị. Kiểm chứng thư upload và app signing theo Play Console.

**Bài 18:** Không. App mất chức năng offline queue sync; có thể vẫn lưu note nhưng không đồng bộ, phá contract dữ liệu. Size giảm phải qua regression WorkManager retry, account isolation, Room outbox và network restore; chỉ thay thư viện khi có giải pháp thay thế được kiểm.

**Bài 19:** Scanner chỉ tìm từ khóa trong assets; bỏ qua DEX/native/res, file đổi tên, encoding/compression/mã hóa, dependency AAR và false negatives. Kết hợp path rules, content signatures, manifest checks, dependency provenance, secret architecture, review, release tests; không coi scan âm tính là đảm bảo tuyệt đối.

**Bài 20:** (1) Ghi SHA/variant/build tools; (2) so R1/R2 cùng loại; (3) bundletool size theo ARM64/ARMv7/x86_64 và locales; (4) APK Analyzer diff DEX/res/assets/lib; (5) truy dependency/source set và keep rules; (6) scan final bundle/APKs cho forbidden paths/secret strings; (7) kiểm merged manifest debuggable/permissions; (8) xác minh upload signing, Play cert/provenance/hash; (9) cải tiến source/dependency thay vì sửa APK ký; (10) rebuild đo lại cùng spec; (11) test Room migration/offline note+outbox/Worker ACK/account A→B; (12) test tiếng Việt/ABI/minified/Play internal track; (13) ghi quyết định và ngoại lệ size được review. Bảo mật fail phải chặn release dù device size nằm trong ngân sách.

## 64. Quy trình điều tra có thể áp dụng trong dự án thật

Đây là quy trình đủ chặt để lặp lại mỗi khi kích thước package thay đổi ngoài dự kiến, nhưng không yêu cầu tải artifacts nhạy cảm ra khỏi mạng nội bộ:

### Pha 1 — Định danh và đo

1. Xác định chính xác `R1` và `R2` qua **commit SHA, versionCode, variant**.
2. Xác minh Gradle Wrapper/AGP/Kotlin/Compose/Room/WorkManager, R8 rules và targetSdk.
3. Kiểm checksum artifact để bảo đảm đang đo đúng file.
4. Dùng APK Analyzer so cấu trúc của **cùng loại artifact**.
5. Với AAB, tạo `.apks` bằng bundletool và đo **cùng device specs**.
6. Ghi raw AAB/APK, device download estimates và phương pháp đo installed footprint nếu có.

### Pha 2 — Phân loại nguyên nhân

7. Nếu DEX tăng: xem package/dependency graph, keep rules, compile/codegen.
8. Nếu `res` tăng: ảnh/font/string qualifiers, density/language splits.
9. Nếu `assets` tăng: tệp mẫu, fixture DB, model/JSON, file duplicated, nội dung ngoài policy.
10. Nếu `lib` tăng: ABI, native SDK, symbols, phiên thư viện.
11. Nếu manifest đổi: manifest merger, quyền, exported/debuggable/components.
12. Nếu delta không khớp từng file: xem sự thay đổi cách nén, signing, AGP/package format và phép đo.

### Pha 3 — Giảm size và bảo vệ release

13. Chọn **một giả thuyết có thể kiểm** và sửa ở source/config/dependency.
14. Không chạm trực tiếp vào artifact đã ký.
15. Rebuild release variant cùng pipeline, so lại device-specific download sizes.
16. Quét full output cho file/chuỗi nhạy cảm; phân loại findings, không lộ matched values.
17. Chạy unit, Room migration, offline/sync, account A→B, Compose UI và compatibility tests.
18. Kiểm signing/provenance và thử bản từ Play internal track khi phù hợp.
19. Giữ thay đổi nếu size có lợi **và** mọi ràng buộc security/correctness pass.
20. Công bố báo cáo gồm số liệu, công cụ, giới hạn, nguyên nhân và quyết định.

### Cách đánh giá kết quả

| Trường hợp | Quyết định |
| --- | --- |
| Download size giảm, test pass, scan pass | Có thể chấp nhận |
| Universal APK giảm, Play size không đổi | Ghi nhận đúng mức, không tuyên bố lợi ích user chưa có |
| Size tăng có lý do tính năng, security pass | Review ngoại lệ size theo policy |
| APK chứa credential private | **Chặn release, xử lý sự cố** |
| Size giảm nhưng WorkManager/Room hỏng | **Từ chối tối ưu** |
| Số liệu không cùng variant/device | **Đo lại**, chưa kết luận |
| Scanner phát hiện keyword mơ hồ | Triage, không tự kết luận leak |
| Không có artifact provenance | Không dùng cho phát hành tới khi được xác minh |

## 65. Checklist trước khi phê duyệt release package

| Hạng mục | Tiêu chí kiểm |
| --- | --- |
| Commit/variant | Đúng commit được review, `productionRelease` hay variant thực |
| AAB | Đúng package/versionCode/modules, hash được lưu |
| APK | Đúng loại universal/split khi so |
| Size baseline | R1/R2 cùng loại, toolchain và conditions tương ứng |
| Download estimate | Đo bằng bundletool trên device specs đại diện |
| Units | Ghi MB/MiB và định nghĩa compressed/raw |
| Device matrix | ABI, API, locale, density, form factor |
| DEX | Truy dependency trực tiếp/transitive khi delta bất thường |
| R8 | Chỉ giữ đúng entry points; không có keep rule vô cớ quá rộng |
| Resource shrinking | Release UI/notification/widget/icon vẫn hoạt động |
| Images | Không đóng gói ảnh full-resolution dư thừa, quality đúng |
| Fonts | Tiếng Việt và glyphs khác đúng, không cắt dấu |
| Native | ABIs hỗ trợ vẫn có `.so` cần thiết, JNI hoạt động |
| Assets | Không chứa sample DB/log/QA screenshots trái policy |
| Test fixtures | Đúng `test`/`androidTest` source set, không đi vào release |
| Secret scan | Không có private key, token privileged, password được xác nhận |
| Scanner output | Không in raw matching secrets hoặc body ghi chú |
| Public cert | Không nhầm certificate công khai với private key |
| Manifest | Merged permissions/components/exported được review |
| Debuggable | Release `android:debuggable` không bật ngoài policy |
| Room | Migration giữ note/outbox, không destructive fallback vô căn cứ |
| WorkManager | Sync/retry/recovery không hỏng khi minify/manifest đổi |
| Offline | Create/edit/archive hoạt động không cần mạng |
| Account isolation | Không rò note A dưới B, token đúng owner |
| Feature delivery | Base và on-demand modules đúng chính sách offline |
| Signing | Upload key/app signing key được phân biệt; release job trusted |
| Provenance | SHA-256, run ID/attempt, variant, build tools được lưu |
| Device tests | Install từ splits, API/ABI/runtime tests pass |
| Size budget | PASS hoặc ngoại lệ có chủ sở hữu/lý do |
| Security gate | Confirmed finding được xử lý; không cho pass bằng size exception |
| Play internal track | Có thử phân phối thực tế khi release policy yêu cầu |
| Evidence | Artifact/trace báo cáo được giữ đúng retention/quyền truy cập |

### Một lời nhắc quan trọng

**Size budget không thay security gate, còn scan security không thay functional regression.** Một ứng dụng nhỏ, ký đúng và sạch token vẫn có thể làm mất dữ liệu offline nếu Room migration/WorkManager bị loại nhầm.

## 66. Tài liệu Android chính thức

Các đường dẫn dưới đây được dùng làm cơ sở cho quy trình học tập; kiểm lại **phiên AGP/R8/bundletool** đang sử dụng trước khi áp dụng lệnh/cấu hình:

1. [Android Developers — Analyze your build with the APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): mở APK/AAB, phân rã DEX, manifest, resources, so hai builds.
2. [Android Developers — apkanalyzer command line](https://developer.android.com/tools/apkanalyzer): `apk summary`, `apk file-size`, `apk download-size`, `apk compare`, `files list`, `manifest` và `dex`.
3. [Android Developers — bundletool](https://developer.android.com/tools/bundletool): `build-apks`, `get-device-spec`, `get-size total`, cài tổ hợp APK trên thiết bị.
4. [Android Developers — Android App Bundle format](https://developer.android.com/guide/app-bundle/app-bundle-format): base/config/feature splits, module delivery, format AAB.
5. [Android Developers — Configure the base module](https://developer.android.com/guide/app-bundle/configure-base): versionCode, signing, resource configurations và language splitting.
6. [Android Developers — Reduce your app size](https://developer.android.com/topic/performance/reduce-apk-size): resources, dependencies, density/language alternatives.
7. [Android Developers — Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization): code shrinking, optimized resource shrinking và phiên AGP.
8. [Android Developers — Customize resources to keep](https://developer.android.com/topic/performance/app-optimization/customize-which-resources-to-keep): dynamic resource references, resource keep rules.
9. [Android Developers — Keep rules overview](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview): reflection/JNI và tác động của rules quá rộng.
10. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): upload key, Play App Signing, private key và certificates.
11. [Android Developers — Build your app from command line](https://developer.android.com/build/building-cmdline): Gradle variants và release outputs.
12. [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ dữ liệu qua phiên schema.
13. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background work và cơ chế khôi phục.
14. [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): kiểm regression crash/ANR sau tối ưu và phát hành.

> **Giới hạn triển khai:** Các `APK/APKS/AAB` và thiết bị P/Q/R, tỉ lệ tăng size, file path `qa_notes.db`, host `example.invalid`, Gradle DSL legacy, lệnh shell và chính sách kích thước là **ví dụ học tập**. Không có bộ APK/keystore/Google Play production nào được truy cập trong STEP 4 này, cũng không chạy Gradle, bundletool, apkanalyzer, apksigner hoặc thiết bị thật. Những phép thử và Content QA học thuật là công việc ở bước tiếp theo; việc viết Markdown và xác minh readback không đồng nghĩa bài học đã được build hay áp dụng vào một release thật.

## 67. Ghi nhớ

**Phân tích kích thước gói** bắt đầu bằng việc xác định đang đo gì: **AAB upload, universal APK, bộ split APK cho một thiết bị, estimated download size hay installed footprint**. Đừng kết luận user tải thêm 9 MiB khi chỉ thấy AAB tăng 9 MiB. Dùng **APK Analyzer** để phân rã DEX/resources/assets/native, `apkanalyzer` để đọc APK và manifest, `bundletool` để đo tổ hợp APK theo ABI/SDK/density/language. Mọi phép so phải cùng build variant, artifact format, toolchain và device spec.

**Nội dung ngoài ý muốn** không đồng nhất với “file lớn”. Một ảnh demo 3 MiB có thể là phần UX hợp lệ; một private key 2 KiB là lỗi chặn release. Rà source sets, dependencies/AAR, manifest hợp nhất, `assets`, `res/raw`, DEX/native strings và chữ ký. Phân biệt public certificate với private key; không coi R8 obfuscation là phương án bảo vệ bí mật client-side. Scan âm tính chỉ là bằng chứng của một lớp kiểm, không phải chứng minh bảo mật tuyệt đối.

**Tối ưu đúng nguồn**, không chỉnh ZIP của artifact đã ký: bỏ fixture test khỏi release, giảm ảnh/font dư thừa, thu hẹp R8 keep rules, tối ưu dependencies và kiểm phân phối ABI/language/feature modules. Sau mỗi thay đổi, đo lại **cùng thiết bị/cùng loại gói** và test release-minified: Compose/IME/locale, Room migration, ghi chú offline, outbox/WorkManager, cập nhật từ server và đổi tài khoản A→B.

**Bất biến cuối cùng:** gói chỉ được chấp nhận khi **tối ưu kích thước có bằng chứng**, **không chứa nội dung bị cấm**, **được ký/phân phối đúng**, và **mọi tính năng/dữ liệu của ứng dụng vẫn hoạt động** trên các Android/ABI/locale mà sản phẩm cam kết hỗ trợ. Đó là tiêu chuẩn phân tích và đóng gói release có trách nhiệm, chứ không phải chạy một bộ nén để tạo file nhỏ nhất có thể.
