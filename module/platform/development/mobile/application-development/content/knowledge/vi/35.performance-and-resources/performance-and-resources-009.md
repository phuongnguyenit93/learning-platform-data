# Phân tích kích thước artifact và nội dung được đóng gói

Một nhóm phát hành FieldNotes thấy file `app-release.aab` tăng từ 112 MiB lên 128 MiB nên vội yêu cầu bỏ tính năng bản đồ. Cùng lúc đó, người thử nghiệm iOS thấy `.xcarchive` nặng 420 MiB và kết luận bản App Store chắc chắn “hơn 400 MB”. Cả hai kết luận đều thiếu cơ sở: **artifact dùng để upload, gói tải thực tế cho một cấu hình thiết bị, dung lượng ứng dụng đã cài và dữ liệu do ứng dụng tạo ra là những đại lượng khác nhau**. Muốn tối ưu hóa, phải biết chính xác *đang đo cái gì*, *nội dung nào thật sự đóng gói*, *phiên bản nào* và *ai sẽ nhận những byte đó*.

Bài **Phân tích kích thước artifact và nội dung được đóng gói** thuộc chương **Hiệu năng và tài nguyên** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và quyết định khi nào giải pháp đa nền tảng phù hợp. Nội dung kết nối quy trình build/phân phối, kiểm tra tệp thực tế, đo ngân sách tải/cài đặt, kiểm nội dung nhạy cảm và kiểm thử sau tối ưu. `SPECIAL_NOTE` được giao rỗng; không có ràng buộc bổ sung.

Tình huống xuyên suốt là **FieldNotes**, một ứng dụng giả định cho khảo sát hiện trường: ghi chú text ngoại tuyến, đính ảnh, bản đồ tùy chọn, xử lý camera/vị trí theo quyền, đồng bộ với API. Các số `MiB`, mô-đun, phiên bản và đường dẫn minh họa trong bài là **fixtures học tập tự đặt**; chúng **không phải số đo của sản phẩm thực, kết quả chạy build hay PRACTICE_CONTEXT** được Prime cấp.

> **Thông điệp chính:** Đừng lấy độ lớn `.aab` hoặc `.xcarchive` làm dung lượng người dùng phải tải. Hãy đo **đúng artifact phát hành, đúng cấu hình thiết bị, đúng giai đoạn phân phối**, rồi truy vết các file được đóng gói. “Giảm vài MiB” cũng không phải thành công nếu làm mất quyền truy cập offline, thiếu ngôn ngữ, phá ABI, làm lộ key hoặc khiến ứng dụng không mở được trên thiết bị được hỗ trợ.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích chính xác `APK`, `AAB`, `APKS`, split APK, `.ipa`, `.app`, `.xcarchive` và báo cáo App Thinning.
2. Phân biệt kích thước upload artifact, kích thước tải về theo cấu hình, kích thước app đã cài, Documents & Data và tổng footprint theo thời gian.
3. Giải thích việc nén ZIP, `Compressed size`, `Uncompressed/raw size`, alignment, native library extraction và server-side distribution làm số đo khác nhau.
4. Dùng Android Studio **APK Analyzer** để xem DEX, `resources.arsc`, `res/`, `assets/`, `lib/*.so`, manifest và so sánh hai builds.
5. Dùng **bundletool** để sinh bộ APK, xác định gói theo device spec và ước tính **download size**, không lẫn universal package với device-optimized delivery.
6. Phân biệt R8 code shrinking/obfuscation, resource shrinking, density/language splits, ABI targeting và Play Feature/Asset Delivery.
7. Kiểm native `.so` theo ABI và tính tương thích page size 16 KiB mà không chỉ nhìn kích thước file.
8. Tạo Xcode **App Thinning Size Report.txt**, xem app-size information theo device variants và dùng App Store Connect làm số đo sau phân phối.
9. Kiểm nội dung `Payload/*.app`, binary/frameworks, `Assets.car`, localizations, app extensions, embedded frameworks và resource bundles.
10. Hiểu app thinning, asset catalogs, on-demand resources và vì sao `.xcarchive`/upload `.ipa` không phản ánh size người dùng nhận.
11. Audit **bất ngờ đóng gói**: debug datasets, credentials, private certificates, test media, config sai môi trường, models lớn, duplicate libraries và dependencies.
12. Phân biệt audit tệp với **quét bảo mật**: “không thấy key” không bảo đảm binary không chứa secret; “đã rút file ra” không bảo đảm runtime/OSS licenses hợp lệ.
13. Lập bảng size delta trước/sau theo **cùng build type, device spec, symbol settings và công cụ**.
14. Ưu tiên tối ưu hóa dựa trên đóng góp byte, mức độ an toàn, ảnh hưởng UX/offline/OS compatibility và nỗ lực kỹ thuật.
15. Viết kiểm thử/scripting Kotlin và Swift giúp liệt kê đóng gói thực tế, kiểm resource cần có và resource tuyệt đối không được đi kèm.
16. Thiết kế budgets, CI gates, variance tolerance, release evidence và bài tập có đáp án.

## 2. Một chữ “size” có ít nhất sáu nghĩa

| Thước đo | Android | iOS | Trả lời câu hỏi |
| --- | --- | --- | --- |
| **Upload artifact size** | Tệp `.aab` gửi Play hoặc `.apk` phân phối trực tiếp | `.ipa` upload, `.xcarchive` build archive | Pipeline gửi/lưu bao nhiêu byte? |
| **Universal/distribution package** | APK chứa nhiều ABI/density/language; không phải luôn được Play phân phối như vậy | Universal IPA nếu export theo tùy chọn | Một gói không được thin nặng bao nhiêu? |
| **Device-specific download estimate** | APK set chọn theo device spec và server compression | App Thinning variant compressed size | Thiết bị cụ thể tải bao nhiêu? |
| **App installation footprint** | Các APK/splits/native artifacts được cài và các chi phí liên quan | Thinned app bundle sau giải nén theo size report | App hiện chiếm bao nhiêu storage? |
| **App data footprint** | Databases, files, cache, downloaded packs | Documents, caches, app container, downloaded content | Sau khi dùng app vài tuần, dữ liệu tăng bao nhiêu? |
| **Update download size** | Patch/delta/version-specific delivery tùy kênh | App Store update package theo phiên bản | Update từ bản cũ cụ thể mất bao nhiêu? |

Không có một phép cộng chung kiểu `size(.aab)+size(.ipa)` để so Android với iOS; hai kênh build, nén và phân phối khác nhau. Ngay trong một nền tảng, số ghi trong `ls -l` của file upload và số trên Play Console/App Store Connect **không nhất thiết trùng**.

### 2.1. Định nghĩa đơn vị để không tranh luận sai số

- **B** là byte.
- **kB/MB** (hệ thập phân) thường tương ứng 1.000/1.000.000 B.
- **KiB/MiB** (hệ nhị phân) tương ứng 1.024/1.048.576 B.
- Nếu ghi “50 MB” mà không nêu đơn vị, chênh lệch với 50 MiB khoảng 4,86% ở cấp megabyte.
- Khi tính ngân sách trong bài, dùng **MiB** và chỉ làm tròn kết quả ở bước cuối.

Với báo cáo công cụ bên ngoài, giữ **đơn vị đúng theo công cụ**, đừng tự đổi MB↔MiB rồi nhận chênh lệch giả là “tối ưu hóa”.

### 2.2. Các phép đo không thể tráo đổi

~~~text
Build / Upload                    Store processing
+----------------+                +-----------------------------+
| Android .aab   |  ----------->  | split APKs + optimization   |
| iOS .ipa       |                | thinning + recompression    |
+----------------+                +-----------------------------+
                                                |
                             download/device/configuration
                                                |
                                 app installed on device
                                                |
                         app data + cache + offline files grow
~~~

Với Android direct APK/enterprise distribution, cơ chế có thể không đi qua Play splits; với iOS TestFlight/App Store, binary được Apple xử lý khác với Ad Hoc export. **Ghi kênh phân phối trước khi so số.**

## 3. “Bằng chứng” kích thước phải có nhãn

Một record đủ tái lập nên chứa:

~~~yaml
# Metadata fixture only, not actual measured output.
scenario_id: FIELDNOTES-SIZE-001
platform: android
app_version: "2.4.0"
build_id: "release-example-204"
source_revision: "synthetic-sha"
build_variant: "release"
channel: "google-play"
artifact: "app-release.aab"
artifact_hash_sha256: "<compute-from-real-file>"
device_profile:
  sdk: 35
  abi: arm64-v8a
  density: xxhdpi
  language: vi
metrics:
  upload_aab_mib: 128.0
  estimated_device_download_mib: 78.0
  package_installed_mib: 150.0
  app_data_mib: 60.0
measurement:
  method: "bundletool + device storage observation"
  note: "illustrative; no tool was run"
~~~

**Không ghi SHA-256 giả như thể là hash thật.** Những số trên là ví dụ. Trong CI thật lưu: commit, build configuration, dependency lock, tool versions (AGP/Gradle/bundletool/Xcode), signing/export method, device specification, timestamp, nguồn tính metric, hash và phân biệt `estimated` với `measured`.

### 3.1. Cùng kênh và cùng cohort mới so được

So `release .aab` của bản trước với `debug universal.apk` bản sau là so hai thực thể khác nhau. So App Store variant của iPhone A với universal IPA bản sau cũng sai phương pháp. Để tìm regression, pin ít nhất **channel, build configuration, device model/profile, language, ABI và thủ tục đo**.

### 3.2. Đừng dùng một chỉ số để giải thích mọi tác động

Giảm tải xuống 15 MiB có thể cải thiện trải nghiệm kết nối chậm, nhưng nếu app cần tải ngay 40 MiB bản đồ khi mở lần đầu thì tổng tải thực lại cao hơn. Tương tự, một mô hình ML được nén 5 MiB trong IPA vẫn có thể cần 120 MiB RAM khi giải mã. **Artifact size, startup latency, RAM, battery và network footprint cần các phép đo riêng.**

## 4. Bản đồ các artifact Android

| Artifact | Nội dung/ý nghĩa | Điều **không** được giả định |
| --- | --- | --- |
| `.aab` (Android App Bundle) | Build/upload format chứa base module, metadata và có thể dynamic features/asset packs | Thiết bị cài trực tiếp file `.aab` |
| `.apk` | Gói cài có manifest, DEX, resources, assets, native libs tùy cấu hình | Mọi thiết bị cùng tải y chang một APK |
| `.apks` | Container do bundletool tạo, chứa các APK được xây cho tập cấu hình | Toàn bộ `.apks` được một điện thoại tải |
| **Base APK** | Mã/resources cần ở lần cài đầu | Dynamic feature nào cũng đã nằm trong base |
| **Configuration APKs** | Split theo ABI/density/language theo nhu cầu | Tất cả ngôn ngữ/density đều hiện trên mọi máy |
| **Dynamic feature APKs** | Module feature có điều kiện/delivery mode | Mọi module đều hiện ở lần khởi chạy đầu |
| **Asset packs** | Content lớn phân phối theo chế độ Play Asset Delivery | Mọi pack đều tính vào initial download giống nhau |
| **Universal APK** | APK lớn phục vụ các cấu hình khác nhau theo lựa chọn buildtool | Đây là số người dùng Play tải trong đa số trường hợp |
| `mapping.txt` | Mapping obfuscation cho giải mã stack khi R8 | Nhất thiết nằm trong APK app người dùng |
| Native debug symbols | Symbol files hỗ trợ native crash analysis, có thể là upload artifact riêng | Dữ liệu symbol debug là cùng một phần của download base APK |

Nguồn nền: [Android App Bundle format](https://developer.android.com/guide/app-bundle/app-bundle-format), [Bundletool](https://developer.android.com/tools/bundletool).

### 4.1. Hình dung AAB và APK được chọn cho thiết bị

~~~text
release.aab
├── base/
│   ├── dex/
│   ├── manifest/
│   ├── res/
│   ├── assets/
│   └── lib/
├── map_feature/                   # optional feature
├── survey_models/                 # optional asset pack
└── BundleConfig.pb                # bundle configuration

bundletool / distribution service
    ↓
APK set (.apks)
    ├── base-master.apk
    ├── base-arm64_v8a.apk
    ├── base-xxhdpi.apk
    ├── base-vi.apk
    ├── map_feature-master.apk     # may be deferred
    └── ...
    ↓
Android device receives selected pieces, not the entire archive
~~~

Cây chỉ **minh họa khái niệm**: tên entry/structure và chính sách delivery phụ thuộc phiên bản bundletool và cấu hình app. Một số entries có thể không được sinh, các bản Android cũ có đường fallback, asset packs có cơ chế khác. Đừng hardcode cây này làm parser production.

### 4.2. Phân biệt bundle và installed APKs

Tệp `.aab` chứa mã và assets cho **nhiều** ABI, density, language, dynamic feature; Google Play/bundletool tạo gói tối ưu theo yêu cầu. Vì vậy `.aab = 128 MiB` và profile arm64/vi tải `78 MiB` **không mâu thuẫn**. Nếu làm direct sideload với universal APK, lại phải đo theo đường direct release thực.

## 5. Tệp nào chiếm byte trong một APK?

| Nhóm trong APK | Dấu hiệu | Lý do tăng thường gặp |
| --- | --- | --- |
| `classes.dex`/`classes2.dex`... | DEX bytecode | Dependency mới, codegen, R8 config, SDK |
| `lib/<abi>/*.so` | Native shared objects | Camera/ML/map/codec runtime, nhiều ABI, debug symbols |
| `res/drawable*`, `mipmap*` | Images/vector resources | Ảnh trùng nhiều density, raster quá lớn |
| `resources.arsc` | Compiled resource table | Nhiều resources/configuration/locales |
| `assets/` | Arbitrary files | Bundled maps, fonts, models, sample DB/video |
| `res/raw/` | Raw packaged resources | Models/audio/data gắn resource IDs |
| `AndroidManifest.xml` | Merged manifest | Providers/permissions/features từ libraries |
| `META-INF/` và signing metadata | Packaging/signatures | Metadata/certificates; nội dung phụ thuộc format |
| Assets của dynamic feature | Theo module | Tính vào tổng chỉ khi được giao cho device |
| `kotlin/`, license, notices | Library metadata / compliance | Duplicates hoặc requirements từ dependencies |

Có file được **ZIP-compress**, có file **stored/uncompressed** để memory map hoặc phục vụ runtime/packaging. Kích thước file uncompressed trong APK không đồng nghĩa toàn bộ bytes sẽ được copy thêm lên đĩa. Không nhân đôi native library bytes trong “installed size” nếu chưa kiểm chính sách extraction của OS/package manager.

### 5.1. Tính năng không dùng vẫn có thể nằm trong binary

Một SDK camera/ML/maps có thể kéo vào `.so`, hình ảnh, protobuf, XML và DEX dù UI chỉ dùng một API nhỏ. Kiểm **output artifact thực**, không chỉ dependency name trong Gradle. R8 có thể loại code không dùng, nhưng reflection/JNI/keep rules và resources có thể còn.

### 5.2. Kích thước trên archive khác kích thước nội dung

ZIP entry có `compressedSize` và `size`; với một ảnh JPEG/HEIC đã nén, ZIP không nhất thiết tiết kiệm đáng kể. Với JSON/text, độ nén thường cao. Số “raw file size” của APK Analyzer và “download size estimate” không cùng công thức. Các tệp có alignment/padding và ZIP central directory làm tổng file size khác tổng các entries.

## 6. Android Studio APK Analyzer: quy trình quan sát

**APK Analyzer** của Android Studio hỗ trợ mở APK/AAB, xem file tree, contribution theo bytes, DEX, resources, merged manifest và so sánh trước/sau.

1. Build **release-like** artifact của đúng variant muốn phân phối.
2. Trong Android Studio chọn **Build → Analyze APK…** (hoặc mở artifact theo hướng dẫn của IDE).
3. Mở `.apk` hoặc `.aab`, xác nhận tên/variant/hash trùng CI record.
4. Sắp xếp theo đóng góp `Download Size` hoặc file-size metric mà UI đang hiển thị.
5. Phân nhóm DEX, native libs theo ABI, `res/`, `assets/` và các file khác.
6. Xem `AndroidManifest.xml` **sau khi merge**, phát hiện component/permission bất ngờ.
7. So với **bản release trước cùng loại artifact** bằng chức năng Compare.
8. Ghi “top contributors” kèm byte delta, route module/dependency và trạng thái cần giữ.
9. Xác nhận số tải thật theo device bằng bundletool/Play Console sau đó.
10. Sau khi sửa, build lại cùng cấu hình và đo tất cả metrics, không chỉ thanh tổng trong Analyzer.

Nguồn: [Analyze your build with APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer).

### 6.1. Một màn hình Analyze APK chưa phải lời giải

Nếu thấy `libvision.so` chiếm 20 MiB, phải xác minh nó thuộc SDK nào, cần cho camera OCR trên profile nào, và có ABI split không. Xóa file theo tên có thể làm app crash trên thiết bị arm64. Nếu thấy `resources.arsc` lớn, phải xác định language/density/feature resources nào thực sự cần; không tự xóa `values-vi` để tiết kiệm 100 KiB rồi làm localization lỗi.

### 6.2. Xem DEX để điều tra dependencies

APK Analyzer có thể duyệt classes/packages/referenced methods của DEX. Một tăng `classesN.dex` không chỉ do mã nhóm viết; check dependency upgrades, annotation processing/code generation và keep rules. Đừng biến metric “method count” thành mục tiêu duy nhất: file size và startup behavior có thể khác, và chỉ giảm method count không bảo đảm giảm install/download bytes.

## 7. Tại sao không thể kết luận qua một ảnh chụp size?

Một số liệu tốt cần có **denominator** và **đường phân phối**. “Assets chiếm 40%” là 40% của APK raw size, Play download size, hay installation bytes? “Android giảm 10 MB” là universal APK hay device-specific app? Ghi rõ metric trên mọi bảng.

~~~text
Size claim:
  Metric       : estimated download size
  Input        : same .aab release variant
  Device spec  : arm64-v8a / xxhdpi / vi / API 35
  Tool         : pinned bundletool version
  Baseline     : 78.0 MiB
  Candidate    : 54.0 MiB
  Delta        : -24.0 MiB
  Percent      : -30.77%
  Not included : on-demand map download, user data, RAM
~~~

Đây là **claim minh họa, không phải kết quả phép đo đã chạy**. Công thức tính sẽ được kiểm ở case study; chỉ số sau tối ưu phải đến từ actual tool khi triển khai.

## 8. bundletool: biến AAB thành bằng chứng theo thiết bị

**bundletool** là công cụ Android chính thức để xây, chọn và tính kích thước APK từ AAB. Nó mô phỏng nhiều cơ chế mà Google Play sử dụng, giúp đo một **tập gói cụ thể** thay vì nhìn mỗi byte của upload artifact.

### 8.1. Bộ lệnh khái niệm dùng trong máy build được cấp phép

~~~bash
# Run in your own authorized build/test environment.
# Pin bundletool.jar version and use an actual release AAB.
java -jar bundletool.jar build-apks \
  --bundle=app-release.aab \
  --output=fieldnotes.apks \
  --mode=default

# If a supported Android device/emulator is connected:
java -jar bundletool.jar get-device-spec \
  --output=device-spec.json

# Estimate selected APK download size for one profile:
java -jar bundletool.jar get-size total \
  --apks=fieldnotes.apks \
  --device-spec=device-spec.json

# Extract the selected APKs to inspect actual selection:
java -jar bundletool.jar extract-apks \
  --apks=fieldnotes.apks \
  --device-spec=device-spec.json \
  --output-dir=selected-apks
~~~

**Chưa chạy bất kỳ lệnh nào ở trên trong nhiệm vụ này.** File jar, AAB, device JSON, device connection và output dir phải là **file thực của môi trường xây dựng ứng dụng**. Các options/phiên bản bundletool cần được pin để tái lập; `get-device-spec` dùng thiết bị đang kết nối và ADB phù hợp.

Nguồn: [bundletool documentation](https://developer.android.com/tools/bundletool).

### 8.2. Ý nghĩa của `get-size total`

- `--apks`: APK set phải tồn tại, không phải trực tiếp `.aab`.
- `--device-spec`: chỉ chọn cấu hình phù hợp; nếu không truyền hoặc dùng dimensions khác, công cụ có thể trả dải min/max/ước tính theo nhiều cấu hình.
- `--modules`: có thể giới hạn module theo intent; **default khác đo tất cả optional modules có thể tải trong tương lai**.
- `--instant`: đo APK instant-enabled khi áp dụng, không thay cho installable app.
- `--dimensions=ALL`: dùng khi cần khảo sát sự biến thiên SDK/ABI/density/language; không phải “một số duy nhất cho người dùng toàn cầu”.

`get-size total` ước tính **compressed download size** như APK được phân phối, không phải chính xác amount of storage consumed sau install hay tổng network bytes bao gồm HTTP/TLS/update. Ghi label `estimated_download` rõ ràng.

### 8.3. Universal mode có ích nhưng không phải chuẩn đo theo thiết bị

~~~bash
java -jar bundletool.jar build-apks \
  --bundle=app-release.aab \
  --output=fieldnotes-universal.apks \
  --mode=universal
~~~

Gói universal chứa nhiều tài nguyên/ABI để chạy trên nhiều cấu hình, hữu ích cho kiểm tương thích/sideload. **Không lấy size universal làm size Play download** cho một điện thoại cụ thể. Tương tự, tổng byte của mọi APK trong `.apks` không phải thứ thiết bị tải về.

### 8.4. Thiếu hoặc sai device spec thì sao?

Nếu profile không có ABI/language/density đúng như target, số đo có thể khác thiết bị người dùng. Lưu device-spec JSON đã làm sạch; tránh thu thập serial/user IDs; tạo profiles synthetic cho representative cohorts và một cấu hình bất lợi (nhiều languages / ABI supported / min SDK). Mỗi row báo cáo phải ghi **profile source: actual device vs synthetic**.

## 9. CLI phân tích gói và cấu trúc file

APK/AAB/IPA dùng những định dạng/packaging mà công cụ ZIP có thể liệt kê nội dung, nhưng **không dùng việc giải nén làm bước tối ưu phát hành**: sửa trực tiếp sau signing có thể phá chữ ký, alignment hoặc Play/App Store verification.

### 9.1. Một số lệnh đọc-only

~~~bash
# Examples only; requires a terminal with these tools.
unzip -l app-release.apk
unzip -l app-release.aab
unzip -lv app-release.apk

# Android SDK command-line analyzer installed with SDK:
apkanalyzer files list app-release.apk
apkanalyzer apk summary app-release.apk

# More focused: inspect entries and aggregate with a script.
# Do not assume every package entry is present.
~~~

`apkanalyzer` syntax/SDK location phụ thuộc Android SDK version; xác nhận `apkanalyzer --help` trên SDK đã pin. PowerShell/Windows có thể dùng `jar tf` hoặc các thư viện ZIP; không cần đổi extension file để kiểm cấu trúc.

Nguồn: [APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer), [apkanalyzer command-line](https://developer.android.com/studio/command-line/apkanalyzer).

### 9.2. Đọc ZIP table có ba hạn chế

1. Tổng `uncompressed` của ZIP entries chưa tính OS install layout/duplication/cache.
2. Tổng `compressed` của entries có thể khác file length vì central directory, headers, signing blocks/alignment.
3. Mục đích phân phối có thể xử lý lại archive (thinning, compression, signing), nên **ZIP length không tự động bằng Store download**.

### 9.3. Kiểm manifest cuối cùng

Dùng APK Analyzer xem manifest **sau merge**. Một dependency thừa có thể thêm `ContentProvider`, permission hoặc queries section dù module app không khai báo trực tiếp. Kích thước manifest thường không phải thủ phạm lớn, nhưng **an toàn và chất lượng bản phát hành** yêu cầu kiểm thành phần được đóng gói, không chỉ bytes.

## 10. Kotlin: một công cụ nhỏ liệt kê ZIP entries theo nhóm

Ví dụ chạy trong **JVM tool/test project** có quyền đọc artifact test đã build. Không đưa phân tích ZIP `.aab` vào runtime app; đây là công cụ local/CI sau build. Nó đo **kích thước entries trong archive**, không đo download/install của Play.

~~~kotlin
import java.io.File
import java.util.zip.ZipFile

data class ZipBucket(
    var compressedBytes: Long = 0L,
    var uncompressedBytes: Long = 0L,
    var files: Int = 0
)

fun category(path: String): String = when {
    path.endsWith(".dex") -> "dex"
    path.endsWith(".so") -> "native"
    path.endsWith(".arsc") -> "compiled-resources"
    path.startsWith("res/") ||
        path.contains("/res/") -> "resources"
    path.startsWith("assets/") ||
        path.contains("/assets/") -> "assets"
    path.contains("META-INF/") -> "metadata"
    else -> "other"
}

fun bucketSizes(archive: File): Map<String, ZipBucket> {
    require(archive.isFile) {
        "Input archive does not exist"
    }

    val buckets = sortedMapOf<String, ZipBucket>()
    ZipFile(archive).use { zip ->
        val entries = zip.entries()
        while (entries.hasMoreElements()) {
            val entry = entries.nextElement()
            if (entry.isDirectory) continue

            val size = entry.size
            val compressed = entry.compressedSize

            // -1 means size is not reported. Do not
            // silently count it as a zero-byte file.
            if (size < 0 || compressed < 0) {
                error("Unknown size: " + entry.name)
            }

            val group = category(entry.name)
            val bucket = buckets.getOrPut(group) {
                ZipBucket()
            }
            bucket.uncompressedBytes += size
            bucket.compressedBytes += compressed
            bucket.files += 1
        }
    }
    return buckets
}

fun main(args: Array<String>) {
    require(args.size == 1) {
        "Usage: analyzer <file.apk-or-aab-or-ipa>"
    }
    val result = bucketSizes(File(args.single()))
    result.forEach { (name, stats) ->
        println(
            name + " files=" + stats.files +
                " compressedBytes=" +
                stats.compressedBytes +
                " uncompressedBytes=" +
                stats.uncompressedBytes
        )
    }
}
~~~

### 10.1. Code trên đang làm và không làm gì?

- Chỉ đọc ZIP metadata từ một file được chọn; không chạm các file dự án khác trừ khi được chạy chủ động trong môi trường thật.
- Phân nhóm rất đơn giản: một native lib trong `base/lib/...` của AAB được bắt nhờ đuôi `.so`; một tệp DEX tương tự.
- Không parse app size sau Play processing; không xác nhận signature/ABI compatibility.
- Không phát hiện nội dung nhạy cảm trong bytecode/resource blob bị đổi tên hoặc mã hóa.
- Không đảm bảo ZIP entry path hợp lệ để **giải nén an toàn**; đoạn mã không extract nên không phát sinh zip-slip.
- Có thể cộng các bytes vào `Long` vì artifacts thông thường nhỏ; hệ thống xử lý file cực lớn cần kiểm overflow.
- `ZipFile` đọc `.ipa` (ZIP) được, nhưng category method này **Android-centric** nên kết quả iOS cần phân nhóm khác.

### 10.2. Không dùng regex filename thay mọi bộ phân tích

Một file `assets/data.bin` có thể chứa full database test 40 MiB; chỉ nhìn extension `.bin` không biết đó là AI model hay debug data. Khi phát hiện top entries lớn, phải truy ngược **nguồn build và owner**: module/dependency/asset pipeline, file hash, feature thực dùng và policy đóng gói.

## 11. Android: code shrinking, resource shrinking và keep rules

Có ba nhóm tối ưu dễ bị trộn:

| Nhóm | Công cụ/thiết lập | Loại bytes tác động |
| --- | --- | --- |
| **Code shrinking** | R8/D8 + Gradle optimization settings | DEX/JVM bytecode sau compile |
| **Resource shrinking** | Android Gradle Plugin/resource optimizer | Resources Android có thể chứng minh không dùng |
| **Asset selection/compression** | Asset pipeline/ABI/language splits/Play delivery | Images, models, native libs, optional packs |

Code shrinker có thể loại code không được tham chiếu, inline/obfuscate, nhưng **không hứa loại hết mọi asset/so file**. Resource shrinker cần nhận biết reference qua XML/IDs/reflection. Với runtime lookup tên resource qua string, keep policies và test thật là bắt buộc để tránh xóa nhầm.

### 11.1. Cấu hình kiểu AGP trước 9.3

Trong nhiều dự án dùng AGP trước 9.3, Kotlin DSL có dạng:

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

**Không copy cấu hình này mù quáng** nếu module dùng AGP 9.3+ với optimization DSL mới, hoặc project đã có thiết lập release khác. Theo docs Android hiện tại, AGP 9.3+ cung cấp DSL `optimization.enable` và resource shrinking sẽ được bật khi optimization bật; DSL legacy còn hỗ trợ. Kiểm version/documentation đã pin và Gradle model thực.

Nguồn: [Customize which resources to keep](https://developer.android.com/topic/performance/app-optimization/customize-which-resources-to-keep), [Reduce your app size](https://developer.android.com/topic/performance/reduce-apk-size).

### 11.2. R8 rules: “keep tất cả” làm số đo giả

Nếu cấu hình `-keep class com.vendor.** { *; }` quá rộng, library có thể không được shrink dù chỉ dùng 2 API. Tuy nhiên **xóa keep rule hàng loạt để giảm số** có thể phá serialization/JNI/reflective instantiation. Hãy:

1. Xác định module/classes thực đóng góp DEX.
2. Kiểm vì sao class được giữ: entry points, manifest, reflection, JNI, serialization.
3. Rút keep rules theo contract của SDK và generated consumer rules khi có bằng chứng.
4. Chạy full release-like startup/feature/regression tests.
5. Lưu mapping cho crash analysis; so cả method count và byte delta.

### 11.3. Resource shrinking không nhận mọi file thừa

Android lint `UnusedResources` không quét như nhau đối với `assets/`, code của libraries và runtime string lookups. Resource shrinking không thay review thủ công các sample MP4, test JSON hay model nằm trong assets. Thực tế đôi khi **xóa file nguồn khỏi variant** an toàn/hữu ích hơn bật thêm shrinker rule không rõ hậu quả.

## 12. Android splits: ABI, screen density và language

Khi app chứa `lib/armeabi-v7a`, `lib/arm64-v8a`, `lib/x86_64`, một universal artifact có thể mang native libs của nhiều kiến trúc. Android App Bundle chọn splits phù hợp device, trong khi universal APK có thể chứa toàn bộ. Do đó **số giảm lớn ở universal APK không đảm bảo giảm tương ứng trên arm64 download**.

| Cắt theo | Lợi ích kỳ vọng | Rủi ro nếu tối ưu sai |
| --- | --- | --- |
| ABI | Thiết bị không tải native libs kiến trúc khác | Loại nhầm ABI đang phục vụ |
| Density | Không tải đủ bản raster của density khác | Ảnh mờ/missing nếu config sai |
| Language | Chọn resource ngôn ngữ phù hợp thiết bị | In-app language switch/offline fallback lỗi |
| Feature module | Download khi cần | Feature không khả dụng khi offline/OS scheduling |
| Asset pack | Thời điểm tải tùy delivery mode | Tải lại tốn data, startup blocking |

### 12.1. Không loại bỏ ngôn ngữ chỉ để đẹp size report

Nếu FieldNotes hỗ trợ tiếng Việt và tiếng Anh trong cài đặt nội bộ, tách language splits phải bảo đảm user đổi ngôn ngữ được kể cả khi offline **theo chính sách sản phẩm**. Android docs nêu khả năng app cần disable language split hoặc chủ động download languages để hỗ trợ picker. Mức tiết kiệm phụ thuộc nội dung localization; phải cân tác động offline và trải nghiệm.

Nguồn: [Configure the base module](https://developer.android.com/guide/app-bundle/configure-base).

### 12.2. ABI targeting không làm tương thích tự động

Nếu app dùng native OCR library mới chỉ có `arm64-v8a`, cần xác nhận thiết bị target được hỗ trợ; việc xóa `armeabi-v7a` để giảm upload bytes có thể **loại một cohort thiết bị khỏi hỗ trợ**, không phải tối ưu tương đương. Đọc hỗ trợ ABI từ product/device policy, không chỉ từ artifact đang mở.

## 13. Native .so: size, symbols và 16 KiB page alignment

Một native library lớn có thể gồm machine code, constant data, symbol/debug data (tùy stripping), ABI variants và runtime dependencies. Các bước có rủi ro kỹ thuật riêng:

- Xác định `.so` thuộc SDK nào, version và license.
- Kiểm stripped vs unstripped symbols, kho lưu native debug symbols cho crash.
- Kiểm ABI target và dependency chain; một thư viện bị load qua JNI dù không thấy gọi trực tiếp.
- Kiểm **ELF segment alignment** và **ZIP alignment** theo yêu cầu page size của thiết bị hỗ trợ.
- Không bật compression/extraction một cách tùy tiện để giảm upload size nếu tăng installed footprint hoặc làm hỏng install/runtime.
- Chạy test thực trên 16 KiB page-size environment nếu app/native dependencies có liên quan.

### 13.1. 16 KiB alignment không phải lỗi “file hơi lớn”

Android hiện có yêu cầu hỗ trợ thiết bị với page size 16 KiB đối với app chứa native code. Tài liệu Android hướng dẫn kiểm `lib/*.so` bằng APK Analyzer/ELF alignment, dùng toolchain/AGP/NDK phù hợp và test trên device 16 KiB. Một artifact nhỏ hơn nhưng `.so` không aligned **không thể phát hành an toàn cho profile đó**.

~~~bash
# Validate an already built APK; tools/versions must match.
zipalign -c -P 16 -v 4 app-release.apk

# On a supported Android test device:
adb shell getconf PAGE_SIZE
# 16384 means 16 KiB environment.
~~~

`zipalign` kiểm archive alignment; **không thay** ELF LOAD segment alignment check. Kiểm cả hai theo hướng dẫn nền tảng. Đừng tự giải quyết bằng cách ép mọi `.so` nén lại: docs lưu ý native libraries được nén rồi extract có thể tăng dung lượng đã cài.

Nguồn: [Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes).

### 13.2. Nguồn tăng size không phải lúc nào là bug

Thêm arm64 native codec cần để xử lý ảnh người dùng có thể tăng 8 MiB hợp lý, miễn đo được và có giá trị sản phẩm. Tối ưu là **quyết định có căn cứ**, không phải ép mọi lần release nhỏ hơn lần trước bằng mọi giá.

## 14. Play Feature Delivery và Play Asset Delivery: “không nằm trong lần tải đầu” có giá phải trả

Một nguồn tăng kích thước là **assets chỉ dùng ở tính năng ít người mở**: bản đồ offline toàn quốc, bộ mẫu OCR đa ngôn ngữ, hình demo video hoặc thư viện âm thanh lớn. Android có dynamic feature delivery và Play Asset Delivery tùy kênh hỗ trợ. Chuyển dữ liệu sang “tải khi cần” **không làm biến mất byte**; nó thay thời điểm, địa điểm lưu và rủi ro mạng.

| Chế độ | Khi nào nhận dữ liệu? | Điều kiện UX/test |
| --- | --- | --- |
| **Install-time** | Cùng quá trình cài | Có ngay khi khởi động, tính vào footprint ban đầu |
| **Fast-follow asset pack** | Play tự tải sau install | Feature cần placeholder, progress/error/retry |
| **On-demand asset pack** | App yêu cầu khi feature cần | Offline lúc mở lần đầu có thể không có dữ liệu |
| **On-demand feature module** | Module mã/resources được tải khi cần theo Play Feature Delivery | Dependency/load state, class availability |
| **Tải qua backend/CDN riêng** | App quản lý theo chính sách sản phẩm | TLS, integrity/version, cache, download cost, privacy |

Play Asset Delivery docs phân biệt install-time, fast-follow và on-demand. **Fast-follow/on-demand asset packs không đóng góp vào app size liệt kê trên Google Play theo cách install-time**, nhưng chúng vẫn tiêu thụ network/storage khi được tải. Không dùng số nhỏ hơn trên Play Store làm bằng chứng tổng chi phí thấp hơn.

Nguồn: [Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery), [Integrate Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery/integrate-java).

### 14.1. Khi FieldNotes cần bản đồ offline

Nếu 30 MiB tiles chỉ cần cho 20% user và app được phép tải khi mở Map, on-demand có thể giảm initial footprint. Nhưng FieldNotes làm việc **ở vùng không có mạng**, nhiều người cần bản đồ ngay khi tới hiện trường. Hãy định nghĩa:

- Có “Tải bản đồ khu vực” trước chuyến đi và dung lượng rõ ràng?
- Bản đồ có phiên bản/region/checksum và được lưu qua app restart?
- Lần đầu offline chưa có pack thì UI trả thông báo gì?
- Khi pack bị xóa hoặc app upgrade, có tải lại? Chi phí/policy thế nào?
- Có route fallback (map nhỏ cài sẵn, text coordinates) nếu content vắng?

**Không nên chuyển một tài nguyên thiết yếu sang on-demand** chỉ để qua size budget nếu người dùng cốt lõi cần offline.

### 14.2. Một pack chưa tải vẫn là dependency của feature

Cần test: first launch, online download, cancellation, retry, unavailable, low storage, reinstall/update, permission changes và offline read. Native library/dynamic module code không thể được reference như luôn hiện diện nếu delivery mode là deferred. Dùng Play Core APIs đúng version để xác nhận trạng thái.

## 15. Android: kiểm việc packaging theo variant, dependency và asset pipeline

| Nguồn cấu hình | Có thể ảnh hưởng gói cuối | Cách kiểm |
| --- | --- | --- |
| `buildTypes` | Debug symbols, minification, build config | Build riêng release/staging/debug |
| `productFlavors` | Environment endpoints, resources, SDK options | So từng flavor, tránh sample keys |
| `sourceSets` | `src/debug/assets` vs `src/main/assets` | Đảm bảo test file không lẫn main |
| Manifest merging | Components/permissions từ libraries | Inspect merged manifest của artifact |
| Dependencies/transitives | DEX, resources, native .so, metadata | Gradle dependency report + APK view |
| `packaging.resources`/excludes | Licenses và META-INF files | Review compliance/runtime requirements |
| R8 keep rules | Code/library bytes | Inspect final DEX, release smoke |
| Resource shrinker | Unused Android resources | Test runtime lookups, locales |
| ABI/density/lang splits | Device-specific deliverables | bundletool device-spec analysis |
| Dynamic feature modules | Module install timing | Initial download vs on-demand |
| Asset packs | Pack timing/storage/network | Play delivery integration tests |

### 15.1. Tìm dependency thật, không chỉ “SDK mới có trong Gradle”

Một thư viện transitive có thể đi vào binary do một plugin. Xem dependency graph của **runtime classpath tương ứng variant** để biết nguồn; sau đó kiểm APK Analyzer xem byte đóng góp **sau R8 và packaging**. Nói “dependency X có AAR 8 MiB nên APK tăng 8 MiB” không đáng tin: AAR chưa shrink, có resources bị merge, native libs có các ABIs khác nhau.

~~~bash
# Example Gradle invocations ONLY, for a real Android project:
./gradlew :app:dependencies \
  --configuration releaseRuntimeClasspath

./gradlew :app:dependencyInsight \
  --configuration releaseRuntimeClasspath \
  --dependency com.example:vision-sdk
~~~

Configuration name phụ thuộc flavor/variant, version AGP và Gradle. Đây là **công cụ giải thích nguồn**, không phải đo final device download. Chỉ chạy khi được phép trong project, bài học không thực thi build.

### 15.2. Kiểm assets bị đóng gói nhầm

Các nhóm đáng tìm: `assets/debug.json`, `assets/large-demo-video.mp4`, `res/raw/sample.db`, `res/raw/test-secret.pem`, screenshot goldens, thư mục training data, fonts/tiles trùng, license files. **Không xóa license/notice bắt buộc** để lấy vài KiB; xử lý theo legal/compliance policy. Với các test datasets, đảm bảo chúng nằm trong test target/source set chứ không bị copy vào Release.

## 16. Một test Android xác minh resource thật đã được đóng gói

Đối với một tài nguyên bắt buộc offline, **không chỉ kiểm kích thước**. Tạo instrumentation test có thể kiểm file có mặt trong đúng release-like APK hoặc asset pack (nếu install-time). Test example:

~~~kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class PackagedAssetsContractTest {
    private val ctx: Context =
        ApplicationProvider.getApplicationContext()

    @Test
    fun essentialOfflineSchemaExists() {
        val file = "offline/schema-v3.json"
        val names = ctx.assets.list("offline")
            ?.toList().orEmpty()
        assertTrue(names.contains("schema-v3.json"))

        ctx.assets.open(file).use { stream ->
            assertTrue(stream.read() >= 0)
        }
    }

    @Test
    fun debugFixtureIsNotAvailable() {
        val names = ctx.assets.list("")
            ?.toList().orEmpty()
        assertFalse(names.contains("production-keys.json"))
    }
}
~~~

**Giới hạn:** nếu test này chạy trên Debug artifact mà file chỉ bị copy nhầm vào Release, nó sẽ không phát hiện lỗi. Cần một **post-build Release archive audit** ở CI với output thực; instrumented tests vẫn hữu ích để xác nhận resource cần thiết hoạt động. Việc không thấy `production-keys.json` không chứng minh không có secret đổi tên/nhúng trong classes/native libs.

### 16.1. Tránh đưa test harness vào bản phát hành

Một test chỉ chạy được khi app có “bypass feature gates” hoặc fake camera adapter có thể là lỗ hổng nếu code/config test bị đưa vào Release. Tách test-only source sets, ký/channels rõ và kiểm phân phối artifact cuối trước khi upload.

### 16.2. Audit số lượng language/density assets

Với app đa ngôn ngữ, chọn một số profile: `arm64/vi/xxhdpi` và `arm64/en/xxxhdpi`; đo size và kiểm UI translations. Nếu user chọn ngôn ngữ trong app, test đổi ngôn ngữ **khi offline** nếu đó là tính năng được cam kết, vì language split có thể cần tải bổ sung.

## 17. iOS artifact: `.xcarchive`, `.ipa`, `.app` và App Store variant

| Artifact | Vai trò | Tại sao không dùng làm size cuối? |
| --- | --- | --- |
| `.xcarchive` | Archive chứa app, debug symbols, metadata và các tài nguyên phục vụ distribution | Có file không được giao cho người dùng, đặc biệt dSYM |
| Upload `.ipa` | Tệp ZIP/gói được upload hoặc export theo distribution method | App Store có thể xử lý/recompress/DRM/thin khác |
| `Payload/FieldNotes.app` | App bundle trong một IPA được export | Có thể là universal hoặc thinned variant, không bao gồm user data |
| `.appex` | App extension embedded nếu có | Có thể tăng bundle và có startup/extension budgets riêng |
| `Frameworks/*.framework` | Frameworks và libraries embedded | Có thể mang symbols/assets/duplicates |
| `Assets.car` | Compiled asset catalog output | Không tương ứng 1:1 với files trong `.xcassets` |
| `*.lproj` | Localizations, storyboards/strings | Thin/language behavior cần verify |
| `App Thinning Size Report.txt` | Estimates theo variants khi export thinned | Gần đúng, không phải số cuối trên App Store |
| App Store Connect app size | Size theo versions/device variants được phân phối | Không phải tổng dữ liệu app tạo sau khi dùng |

Apple docs nhấn mạnh **`.app`, `.xcarchive` và IPA upload lên App Store Connect không phù hợp để đo final download/install size**. Khi dev cần ước tính, tạo App Thinning Size Report; sau release lấy số theo variant trong App Store Connect. TestFlight còn có additional data nên size có thể khác bản App Store.

Nguồn: [Apple — Reducing your app's size](https://developer.apple.com/documentation/xcode/reducing-your-app-s-size).

### 17.1. iOS bundle tree có thể trông như sau

~~~text
FieldNotes.xcarchive/
├── Products/
│   └── Applications/
│       └── FieldNotes.app/
│           ├── FieldNotes              # Mach-O executable
│           ├── Info.plist
│           ├── Assets.car
│           ├── Frameworks/
│           │   └── OptionalSDK.framework/
│           ├── PlugIns/
│           │   └── FieldNotesShare.appex/
│           ├── vi.lproj/
│           └── en.lproj/
├── dSYMs/
│   └── FieldNotes.app.dSYM/
└── Info.plist

Exported / thinned IPA:
  Payload/
    FieldNotes.app/
      ...
  (signing, symbols and delivery details depend on method)
~~~

**Đây là cây minh họa, không phải output đã được đọc**. Archive chứa debug symbols trong `dSYMs`; **không cộng toàn bộ `dSYMs` vào download size của người dùng**. App extensions có bundle, entitlements, dependencies và lifecycle riêng; giảm size mà xóa extension đang được hệ thống gọi có thể phá share sheet/widget.

## 18. Quy trình tạo App Thinning Size Report của Apple

### 18.1. Qua Xcode

1. Chọn đúng `Release` configuration, destination hỗ trợ, code signing và build variant.
2. Archive app bằng Xcode (Product → Archive).
3. Mở archive trong Xcode Organizer và chọn **Distribute App**.
4. Export theo phương thức được hỗ trợ để tạo size report, chẳng hạn Ad Hoc/Development/Enterprise theo docs.
5. Ở tùy chọn app thinning, chọn **All compatible device variants**.
6. Export; kiểm output folder có `App Thinning Size Report.txt` và các IPA variants.
7. Đọc compressed/uncompressed size của **device variant quan tâm**, không tự chọn universal IPA.
8. Lưu report + metadata về Xcode version/export method/device profile.
9. Nếu app đã có trên App Store/TestFlight, ưu tiên số theo phiên bản và variant trong App Store Connect khi cần độ chính xác sau phân phối.
10. So sánh với baseline theo **cùng phương pháp**, cộng số resource on-demand theo định nghĩa metric.

### 18.2. Qua xcodebuild trong CI

~~~bash
# Example on a macOS runner with Xcode and signing setup.
xcodebuild -exportArchive \
  -archivePath FieldNotes.xcarchive \
  -exportPath Release/FieldNotesSizeReport \
  -exportOptionsPlist SizeReportOptions.plist
~~~

Trong plist `exportOptionsPlist` có cấu hình distribution/export signing và thinning. Theo tài liệu Apple, khóa `thinning` có giá trị `<thin-for-all-variants>` để yêu cầu các biến thể phù hợp; nếu ghi trong XML, ký tự `<` và `>` phải được escape (hoặc tạo plist bằng API đúng kiểu). **Không tự bịa một plist chạy được** khi chưa biết signing/provisioning/team/project; đây là quy trình minh họa cần thiết lập thực tế.

Nguồn: [Apple — Reducing your app's size](https://developer.apple.com/documentation/xcode/reducing-your-app-s-size).

### 18.3. Đọc report thế nào?

~~~text
App Thinning Size Report (ILLUSTRATIVE EXCERPT)

Variant: FieldNotes-iPhoneProfile.ipa
App size: 64.0 MiB compressed, 124.0 MiB uncompressed
On Demand Resources size: 0.0 MiB initial (illustrative)
...
Variant: FieldNotes-OtherProfile.ipa
App size: 68.0 MiB compressed, 131.0 MiB uncompressed
...
~~~

Apple report có định dạng/đơn vị riêng theo tool; ví dụ trong bài **đã chuẩn hóa sang MiB để tính**, không phải nguyên văn Xcode. Theo Apple, `compressed` là ước tính download và `uncompressed` xấp xỉ installed app size; khi phát hành, App Store Connect có số sau server processing. **Không cộng compressed và uncompressed**, vì đó là hai cách đo cùng nội dung ở hai giai đoạn.

## 19. Kiểm trực tiếp nội dung IPA: đọc ZIP nhưng không sửa signed bundle

Một IPA có cấu trúc ZIP. Trên một máy macOS/test runner được cấp phép:

~~~bash
# Read-only inspection of an exported test IPA:
unzip -lv FieldNotes-thinned.ipa
unzip -l FieldNotes-thinned.ipa

# For a secure, isolated staging directory only,
# inspect the payload with Finder or safe ZIP tooling.
# Never modify then re-sign ad hoc and claim this is
# the same binary users receive from the App Store.
~~~

Có thể kiểm `Payload/*.app`, `Frameworks/`, `PlugIns/*.appex`, `Assets.car`, `*.lproj`, `*.bundle`, fonts và data files. Nhưng **ZIP listing không thay App Thinning Size Report**: archive có thể là universal/thinned theo export method và App Store có xử lý lại.

### 19.1. Những file đáng ngờ trên iOS

- `FieldNotes.app/demo-notes.sqlite` 80 MiB còn sót từ UI preview.
- `FieldNotes.app/PrivateKeys.p12` hoặc file `.mobileprovision`/`.env` copy nhầm; **thông tin nhạy cảm phải được xử lý bằng incident policy**, không paste lên issue.
- `FieldNotes.app/Assets.car` to bất thường vì screenshot/marketing images đưa nhầm.
- `FieldNotes.app/Frameworks/` chứa hai bản SDK gần giống nhau, hoặc framework debug-only.
- `FieldNotes.app/PlugIns/` có extension không sử dụng (chỉ loại nếu thực sự không còn product feature).
- `FieldNotes.app/*.lproj` chứa translations trùng/không còn dùng nhưng phải tôn trọng localization.
- `FieldNotes.app/*.mlmodelc` hoặc model weights dùng chỉ cho optional OCR.
- `FieldNotes.app/Resources/` chứa media gốc 4K thay thumbnail.

Không phải mọi tên file có dấu “debug” đều sai (ứng dụng có thể cố ý tích hợp diagnostics được bảo mật); đánh giá theo **nguồn, tính cần thiết, chính sách riêng tư và build target**.

### 19.2. Build membership là nguồn gốc thường gặp

Trong Xcode, một tệp có target membership hoặc Copy Bundle Resources không đúng sẽ đi vào app. Xóa file khỏi Finder sau build không phải fix bền: phải sửa project configuration/build phases/SPM resource rules, build lại, so report và kiểm runtime. Không đổi `Assets.car` bằng tay vì Xcode cần compile đúng asset catalog và code signing.

## 20. iOS asset catalogs, thinning và nội dung được tối ưu

Apple `Assets.xcassets` cho phép lưu nhiều biến thể ảnh/font/texture theo thiết bị, appearance, language/scale/gamut và được compile thành asset catalog. App thinning chọn/ưu tiên những variants cần cho thiết bị cụ thể.

| Loại nội dung | Có thể tối ưu | Phải kiểm |
| --- | --- | --- |
| High-resolution icons/images | Catalog variants, compression, kích thước nguồn | Retina/appearance/dynamic type |
| PNG/JPEG/HEIF assets | Format và chất lượng thích hợp | Color fidelity/transparency/decoder |
| Storyboards/nibs | Xóa unused assets/flows | Navigation/features thật |
| Fonts | Chỉ đóng gói weights/charsets cần thiết theo license | Vietnamese glyphs, accessibility |
| Localization | Loại trùng không dùng theo policy | Fallback, RTL, user settings |
| ML models | Model size/precision/optional delivery | Correctness, privacy, offline |
| Embedded frameworks | Linkage/dependency choices | Binary compatibility, extensions |
| Media samples | Không đưa test/demo file vào Release | Preview/test target vẫn hoạt động |

Apple khuyên sử dụng asset catalogs, giảm unused assets và chọn format phù hợp, nhưng không có một công thức “mọi PNG luôn đổi sang HEIF”. Ảnh có alpha/format constraints, color profile, system version và runtime decoding khác nhau; đo và kiểm visual regression.

Nguồn: [Apple — Asset management](https://developer.apple.com/documentation/xcode/asset-management), [Managing assets with asset catalogs](https://developer.apple.com/documentation/xcode/managing-assets-with-asset-catalogs), [Basic app size optimization](https://developer.apple.com/documentation/xcode/doing-basic-optimization-to-reduce-your-app-s-size).

### 20.1. Duplicate bundled resource khác duplicate reference

Một ảnh được tham chiếu ở hai screens có thể là **một asset catalog entry**, nhưng nếu copy vào hai resource bundles/framework targets, nó có thể xuất hiện nhiều lần trong output. Kiểm actual `Payload/*.app` và resource bundles, không đếm số lần reference trong SwiftUI/Storyboard.

### 20.2. App extensions và frameworks

Nếu FieldNotes có Share Extension để nhận ảnh từ app khác, extension có bundle riêng; có thể nhúng framework chung hay duplicate resources tùy cấu hình. Khi điều chỉnh linkage/embedding, phải test **app chính và extension đều load đúng** trong môi trường release signing. Tối ưu vài MiB mà phá extension là thất bại sản phẩm.

## 21. iOS On-Demand Resources: giảm initial download, tăng ràng buộc runtime

Apple On-Demand Resources (ODR) cho phép nhóm tài nguyên ít dùng thành packs được tải khi ứng dụng cần, thay vì luôn đi cùng app initial download. Đây là **chiến lược phân phối**: tổng bytes không biến mất, và các pack phải có lifecycle/cache/availability policy.

| Điều kiện | Nếu nội dung bundled | Nếu nội dung on-demand |
| --- | --- | --- |
| App mở offline lần đầu | Có resource cơ bản được đóng gói | Pack chưa từng tải có thể vắng |
| Dung lượng cài ban đầu | Cao hơn | Thường thấp hơn nếu pack lớn được hoãn |
| Người dùng cần feature hiếm | Sẵn sàng ngay | Phải chờ download/handle failure |
| App update | Resource có thể đi cùng cập nhật | Pack update/caching theo hệ thống |
| Quản lý storage | App bundle cố định theo release | OS có quyền quản lý/evict on-demand |
| Test cần có | Installation/smoke/visual | Download, cancel, unavailable, low storage, offline |

Nguồn: [Apple — Advanced app size optimization](https://developer.apple.com/documentation/xcode/doing-advanced-optimization-to-further-reduce-your-app-s-size).

### 21.1. Sai lầm “asset không nằm trong App size thì miễn phí”

Giả sử nhóm bỏ mô hình OCR 30 MiB khỏi initial bundle, đưa sang ODR. Báo cáo App size compressed có thể giảm, nhưng người dùng vào màn hình OCR sẽ tải pack đó. Nếu 90% người dùng cần OCR mỗi ngày, hoãn tải có thể chỉ chuyển gánh nặng sang lúc dùng, gây lag/offline failure. Cần đo **initial download, feature-entry download, update delivery và cache retention** theo cohort.

### 21.2. Mã Swift minh họa yêu cầu resource ODR

API Foundation hỗ trợ `NSBundleResourceRequest`/`BundleResourceRequest` để bắt đầu truy cập nhóm tags của on-demand resources. Pseudocode giữ trọng tâm vào khả năng không có pack:

~~~swift
import Foundation

enum OfflinePackError: Error {
    case notAvailable
}

// A skeleton. Use actual asset tags and lifecycle state
// from the Xcode project; no real request was run here.
final class OptionalMapPack {
    private var request: NSBundleResourceRequest?

    func prepare() async throws {
        let req = NSBundleResourceRequest(
            tags: ["fieldnotes-region-map"]
        )
        request = req

        try await withCheckedThrowingContinuation {
            (continuation: CheckedContinuation<Void, Error>) in
            req.beginAccessingResources {
                error in
                if let error {
                    continuation.resume(
                        throwing: error
                    )
                } else {
                    continuation.resume()
                }
            }
        }
    }

    func release() {
        request?.endAccessingResources()
        request = nil
    }
}
~~~

**Giới hạn:** đây là sườn workflow; trong production cần quản lý lifecycle/cancellation/duplicate requests, trọng số priority, UI progress, app background và release đúng lúc. Vị trí resource sau khi `beginAccessingResources` thành công phải được truy cập bằng API Bundle tương ứng; không giả rằng pack luôn ở một filesystem path bất biến. Không dùng `endAccessingResources` trước khi consumer đã dùng xong content.

### 21.3. Đừng để ODR phá offline-first

Với FieldNotes, nếu user chọn tải sẵn bản đồ cho chuyến đi, cần có UX **kiểm pack downloaded, version, checksum nếu phù hợp, available offline**, và thông báo storage/refresh. Nếu ODR có thể bị OS evict, đừng hứa nội dung sẽ tồn tại mãi theo nghĩa app không kiểm soát. Nếu offline map là tính năng cốt lõi, cân nhắc tài nguyên nhỏ packaged install-time hoặc app-owned downloaded file theo policy/backup/retention thay vì hoãn toàn bộ.

## 22. iOS: tránh sử dụng `.xcarchive` để đo dung lượng ứng dụng người dùng

Một archive có thể chứa:

- App product đã build.
- `dSYMs` của binary và frameworks phục vụ symbolication crash.
- Metadata/directory structure phục vụ Xcode distribution.
- Có thể chứa các sản phẩm bổ sung theo cấu hình dự án.

Vì thế `FieldNotes.xcarchive = 420 MiB` không cho biết app trên iPhone sẽ cài 420 MiB. Nếu export thinned variant và report cho biết **compressed 64 MiB, uncompressed 124 MiB**, đó là cặp metric **gần trải nghiệm user hơn**, nhưng App Store Connect vẫn là nguồn size sau App Store processing.

### 22.1. dSYM không phải “file thừa để xóa cho nhẹ”

dSYM giúp symbolicate crash đúng phiên bản; **xóa dSYM khỏi kho CI không phải tối ưu download của người dùng** nếu dSYM vốn không giao trong App Store payload. Giữ archive dSYM đúng UUID và kiểm pipeline upload symbol an toàn. Nếu muốn giảm executable symbols, hiểu rõ build stripping/optimization settings của release và bảo toàn khả năng chẩn đoán.

### 22.2. “Build for Running” và “Build for Distribution” khác nhau

Một build Debug cho Simulator/x86_64/arm64-simulator chứa instrumentation và libraries khác với Release cho iPhone. Đừng mở simulator `.app` trong DerivedData để đo kích thước người dùng nhận từ App Store. Lấy archive/export theo đúng channel và device variants.

## 23. Swift: liệt kê file bên trong Bundle.main để audit runtime

Ví dụ dùng `FileManager` để đo **byte length của file thực trong app bundle đang chạy**. Đây là **runtime diagnostic hoặc app-hosted XCTest**, không đo App Store download và không nên chạy đệ quy trên mọi app launch production.

~~~swift
import Foundation

struct BundleEntry: Equatable {
    let relativePath: String
    let bytes: Int64
}

enum BundleAuditError: Error {
    case cannotEnumerate
}

func listBundledFiles(
    in bundle: Bundle
) throws -> [BundleEntry] {
    let root = bundle.bundleURL
    let keys: [URLResourceKey] = [
        .isRegularFileKey,
        .fileSizeKey
    ]

    guard let enumerator = FileManager.default.enumerator(
        at: root,
        includingPropertiesForKeys: keys,
        options: [],
        errorHandler: nil
    ) else {
        throw BundleAuditError.cannotEnumerate
    }

    var result: [BundleEntry] = []
    for case let url as URL in enumerator {
        let values = try url.resourceValues(
            forKeys: Set(keys)
        )
        guard values.isRegularFile == true else {
            continue
        }

        let prefix = root.path + "/"
        let relative = url.path.hasPrefix(prefix)
            ? String(url.path.dropFirst(prefix.count))
            : url.lastPathComponent

        result.append(
            BundleEntry(
                relativePath: relative,
                bytes: Int64(values.fileSize ?? 0)
            )
        )
    }
    return result.sorted {
        if $0.bytes == $1.bytes {
            return $0.relativePath < $1.relativePath
        }
        return $0.bytes > $1.bytes
    }
}
~~~

### 23.1. Cách sử dụng trong app-hosted diagnostic/test

~~~swift
let files = try listBundledFiles(
    in: Bundle.main
)
for entry in files.prefix(10) {
    print(
        entry.relativePath + " " +
        String(entry.bytes) + " B"
    )
}
~~~

**Lưu ý:** không tự log full filenames nếu chúng chứa thông tin người dùng hoặc proprietary resource names; khi chạy trên app bundle thực, chỉ gửi báo cáo internal/CI đã được rà soát. Kết quả là file byte lengths trong **bản app đang chạy**, không bao gồm app container Documents/Cache và không phản ánh ZIP compressed store download.

### 23.2. Kích thước của `Assets.car` có gì đặc biệt?

Asset catalogs được compile thành binary catalog `Assets.car` (tùy project/device). Một entry lớn cho `Assets.car` không phân giải được mọi ảnh nguồn, tags và thinning decisions. Muốn đi sâu, xem asset source metadata/Xcode output và các công cụ asset catalog theo toolchain của Apple, đối chiếu visual correctness. Không sửa `Assets.car` trực tiếp sau signing.

## 24. Swift XCTest: kiểm file bắt buộc và file không được đóng gói

Một test thực sự bảo vệ release không chỉ assert `Bundle.main.bundleURL` tồn tại. Với app-hosted tests hoặc tool chạy trên **đúng signed release-like app bundle**, kiểm những tệp user cần offline có mặt, còn fixture debug/sensitive resources không xuất hiện.

~~~swift
import Foundation
import XCTest

final class AppBundleContractTests: XCTestCase {
    func testRequiredOfflineSchemaExists() {
        let url = Bundle.main.url(
            forResource: "offline-schema-v3",
            withExtension: "json"
        )
        XCTAssertNotNil(
            url,
            "Offline schema must ship with this variant"
        )
    }

    func testDebugKeyFixtureIsNeverBundled() throws {
        let entries = try listBundledFiles(
            in: Bundle.main
        )
        XCTAssertFalse(
            entries.contains {
                $0.relativePath.localizedCaseInsensitiveContains(
                    "test-private-key"
                )
            }
        )
    }
}
~~~

### 24.1. Những điều test này chưa chứng minh

- Test hostless XCTest có thể có `Bundle.main` khác app bundle mong muốn; cần cấu hình **host application đúng** hoặc truyền explicit product bundle URL trong test runner.
- Không thấy chuỗi `test-private-key` trong tên file không loại trừ secret đổi tên, code constant, binary sections hoặc network response.
- Test này không chạy trong App Store processed variant cuối cùng; CI cần **post-export archive inspection và size report**.
- App vẫn có thể crash khi đọc offline schema malformed; cần một test parser/domain riêng.
- Tên `offline-schema-v3.json` là file giả định; app thật phải sở hữu resource đó mới nên kiểm như contract.

## 25. Swift Packages, third-party frameworks và resources

Khi dùng Swift Package Manager, CocoaPods hoặc binary XCFrameworks, package source size **không đồng nghĩa size app cuối**. Một XCFramework có slices cho iOS, iOS Simulator, macOS; chỉ các slices phù hợp đích build thường được liên kết/nhúng theo build configuration. Nhưng resources của package có thể được copy vào app bundles thông qua Build Phases.

| Nguồn | Điều cần quan sát | Rủi ro |
| --- | --- | --- |
| SPM target resources (`.process`/`.copy`) | Bundle resources thật sau compile | Copy sample fixtures/logo thừa |
| Binary XCFramework | Đúng platform/architecture slice | Pack lỗi platform/duplicate libs |
| Static/dynamic framework | Link/embed policy | Không load được ở runtime nếu đổi |
| Multiple extensions | Shared framework/resources embedding | Byte duplication/extension size |
| Custom build scripts | Copy outputs theo variant | File debug/secret bị copy sang Release |
| Localization bundles | String tables/asset catalogs | Thừa/thiếu ngôn ngữ |
| Privacy manifests | Policy required by ecosystem | Không xóa để tiết kiệm vài KiB |

### 25.1. Debug symbol, source maps và licenses không cùng loại

- **dSYM/mapping:** artifacts phục vụ debugging; quản trị theo build/version.
- **License/notice:** nghĩa vụ pháp lý, có thể phải có trong gói hoặc trong cách phân phối phù hợp; không loại bừa.
- **Privacy manifest/entitlements:** metadata ảnh hưởng compliance/security, không được xóa chỉ vì size.
- **Test fixture:** nên nằm test target/build-time artifact, không copy vào Release.
- **Secrets:** không nên có trong mobile binary; nếu phát hiện, xử lý như credential exposure chứ không chỉ “xóa bớt bytes”.

### 25.2. Dịch vụ đa nền tảng cần audit cả native bên dưới

Flutter/React Native/Kotlin Multiplatform có thể kéo engine/runtime, Dart/JS bundle, embedded assets và native plugins. Không chỉ đo `bundle.js`/`flutter_assets` mà bỏ qua `.so` và `Frameworks`. Dùng **cùng một bộ metric theo nền tảng**, nhưng không kết luận một phương án đa nền tảng “nặng hơn 20 MiB” khi so Debug của framework với Release Native đã thin.

## 26. Audit nội dung nhạy cảm nằm trong artifact

**Mobile binaries không phải kho lưu secret.** Người dùng/attacker có thể tải, giải nén, phân tích bytecode, native binary, resource tables hoặc strings. Cấu hình build đúng phải kiểm **không gói credentials/keys/private data**, không chỉ “file size xuống”.

### 26.1. Các loại nội dung cần phát hiện

| Loại | Dấu hiệu cần tìm | Hành động nếu gặp |
| --- | --- | --- |
| Private API key/client secret | `.env`, `credentials.json`, hardcoded token | Revoke/rotate, remove from client, server-side proxy |
| Private certificate/`.p12` | File trong assets/resources | Security incident; loại bản Release |
| Debug user database | `demo-users.sqlite` có email thật | Không phát hành; synthetic data policy |
| Access/refresh tokens | Text resources/code constants | Revoke and secure session design |
| Internal staging URL | `staging-api.example` trong Release | Kiểm environment routing/flags |
| Admin/debug feature switches | Test-only permission bypass flags | Loại from shipping variant |
| Personal images/audio | Test screenshot/media fixtures | Dùng synthetic/blur và target cleanup |
| ML training samples | Large bundled dataset | Chỉ ship inference model/data cần |
| Dependency licenses | Legal notices | **Không xóa tùy tiện**; review obligations |
| Metadata/entitlements | Permissions/privacy descriptors | Review correctness, không size-only |

### 26.2. Quét mà không làm lộ nội dung

Trong CI, ưu tiên **scan trong môi trường tin cậy**, chỉ xuất file path đã được redacted, loại rủi ro, build ID và severity. Không dump giá trị token vào CI stdout hoặc issue. Nếu cần đối chiếu hash, dùng secret scanner với baseline/allowlist được kiểm soát. Bytecode/`Assets.car`/native strings cần phương pháp chuyên biệt; một file listing **không thể chứng minh** absence toàn diện.

### 26.3. “API key trong mobile” không phải lúc nào cùng mức nhạy cảm

Một số public client identifiers được thiết kế hiển thị ở client và phải được **ràng buộc theo package/signing certificate/app ID hoặc hạn mức**. Nhưng *server secret* có quyền cao không được ẩn trong app dù có obfuscation; nếu không chắc phân loại credential, xác minh với owner và security policy thay vì kết luận tất cả strings “key” đều là vấn đề như nhau.

### 26.4. App binary không được chứa dữ liệu người dùng thật

Trước khi phát hành, rà `assets/`, `res/raw`, `Payload/*.app`, optional packs và binary strings để tìm dữ liệu cá nhân. Một “test dataset” 60 MiB chứa địa điểm khảo sát thật có vấn đề **privacy nghiêm trọng hơn size**; đừng xem việc xóa nó là một optimization PR thông thường mà bỏ qua incident handling/credential rotation nếu đã phát hành.

## 27. License/SBOM/supply-chain đi cùng size audit

Một app có thể phân phối third-party code/assets với licenses khác nhau. Có hai câu hỏi độc lập:

- **Dependency graph** nói ứng dụng build phụ thuộc vào package nào (direct/transitive)?
- **Packaged artifact** cho thấy bytecode/native/framework/assets nào **thực sự đi vào bản phân phối**?

Hai tập không đồng nhất hoàn toàn: unused dependency bị shrink có thể không góp byte, runtime download từ CDN không thấy trong binary, hoặc SDK vendored trực tiếp không hiện đầy đủ trong Gradle dependency graph. Kết hợp **SBOM/dependency inventory, signed artifact audit, provenance và legal compliance**.

### 27.1. Sửa size không được xóa notices bắt buộc

Đừng dùng packaging excludes phủ định mọi `META-INF/LICENSE*` chỉ để giảm size. Cần xem requirements của license/distribution channel và bố trí notices đúng theo pháp chế. Một số metadata nhỏ nhưng cần thiết cho attribution hoặc security scanning; tác động bytes không đủ lý do xóa.

### 27.2. Nội dung tải từ server cũng có vòng đời pháp lý/bảo mật

Đẩy model, fonts hoặc tiles ra remote endpoint có thể chuyển trách nhiệm sang **bảo mật transport, integrity validation, consent, cache và licensing**. Một optimization khiến app offline-first phụ thuộc vào CDN có thể vi phạm product requirement; cần acceptance tests cho offline initial/first feature use.

## 28. Dung lượng đã cài không dừng ở bundle

App người dùng còn sinh dữ liệu: SQLite/Room, Core Data/SwiftData, WAL, thumbnails, downloaded images, offline maps, cache, upload outbox, logs. Dung lượng này **không nằm trong `.aab` hay IPA upload** nhưng ảnh hưởng khả năng cài/update và storage pressure.

| Thành phần | Tính chất | Chính sách |
| --- | --- | --- |
| App package/assets | Theo binary release | Tối ưu build/thinning |
| Local user notes/media | Dữ liệu cần giữ | Không xóa chỉ để qua size budget |
| Local DB/WAL | Dữ liệu app, journal | Transaction/durability/checkpoint theo DB |
| Cache thumbnails | Có thể tái tạo | LRU/quota/eviction |
| Offline tiles downloaded | Có thể rất lớn | User choice/quota/version |
| Pending outbox uploads | Dữ liệu chưa ACK | Retain/retry safely |
| Temp downloads | Không bền | Cleanup khi hoàn tất/cancel |
| Crash/log attachments | Diagnostics | Privacy/retention/size policy |
| On-demand packs | OS/Store-managed tùy nền tảng | Reacquire if evicted, don't assume permanent |

### 28.1. Không tính install size bằng tổng các tệp sau khi dùng 30 ngày

Nếu user có 800 MiB ảnh offline, app trên Settings có thể báo số lớn hơn nhiều so với Store download. Điều đó không chứng minh binary đã phình; cần đo riêng **App size** và **Documents & Data** khi platform hỗ trợ. App Store/Xcode có báo cáo storage metrics, Android có app info/storage stats nhưng cách phân loại/caches khác nhau.

Nguồn: [Apple — Reducing app disk usage](https://developer.apple.com/documentation/xcode/reducing-your-app-s-disk-usage), [Monitoring app storage metrics](https://developer.apple.com/documentation/xcode/monitoring-your-app-s-storage-metrics).

### 28.2. Một tối ưu sai có thể mất dữ liệu

Xóa `*.sqlite-wal` thủ công, purge pending outbox hoặc chuyển user-uploaded attachments vào purgeable cache mà không có bản bền **có thể làm mất dữ liệu**. Storage optimization phải được kiểm cùng migration, process death, offline/reconnect và data retention, không chỉ “đã dọn 50 MiB”.

## 29. Phương pháp so sánh trước/sau: một thay đổi có thể tác động bốn size metrics

### 29.1. Ghi baseline trước khi sửa

~~~text
Baseline record (illustrative):
  Product        FieldNotes
  Build          2.3.0-release, signed
  Channel        Google Play
  Device spec    API 35 / arm64-v8a / xxhdpi / vi
  Artifact       AAB 128.0 MiB
  Universal APK  105.0 MiB
  Device download estimated 78.0 MiB
  App installed footprint   150.0 MiB
  App data (same synthetic test state) 60.0 MiB
  User storage total          210.0 MiB
~~~

Chỉ sau baseline mới sửa assets/SDK/ABI/feature packaging. Nếu không ghi baseline với cùng tool/profile, con số candidate đẹp lên có thể đơn giản vì đo một variant khác.

### 29.2. Công thức thống nhất

Cho baseline `B`, candidate `C`:

\[
\Delta = C - B
\]

\[
\text{Giảm tuyệt đối} = B-C,\qquad
\text{Tỷ lệ giảm} = \frac{B-C}{B}\times100\%\quad(B>0)
\]

Nếu metric là bytes, đổi về MiB bằng `bytes / 1.048.576`; không chia `1.000.000` nhưng vẫn gắn nhãn MiB. Nếu `B=0`, tỷ lệ phần trăm **không xác định**, report absolute delta thay vì 0%.

### 29.3. Không cộng size estimates không cùng phạm vi

`download MiB + installed MiB` là cộng hai trạng thái của **cùng nội dung** theo giai đoạn khác nhau; phép cộng đó không có ý nghĩa “tổng dung lượng người dùng”. Khi tính storage người dùng, chỉ cộng các thành phần trên thiết bị ở cùng thời điểm không bị double-count, ví dụ **installed app footprint + app data** nếu platform báo hai đại lượng tách biệt. Khi đo network, cộng các transfers thực tế có định nghĩa (initial download, deferred pack, delta update) và tránh đếm lại một payload.

## 30. FieldNotes case study: số liệu Android minh họa có thể tự tính

### 30.1. Một phép đo device-specific theo cùng profile

Giả sử CI đã đo cùng profile Android `API35/arm64/xxhdpi/vi`, cùng release config, same installed data fixture. Dữ kiện:

| Metric | Baseline | Candidate | Chú giải |
| --- | ---: | ---: | --- |
| Upload AAB | 128.0 MiB | 112.0 MiB | Server upload artifact |
| Universal APK | 105.0 MiB | 93.0 MiB | Gói universal giả định |
| **Estimated device download** | **78.0 MiB** | **54.0 MiB** | Metric dùng để tính budget |
| Installed app package | 150.0 MiB | 128.0 MiB | Không gồm app data |
| App data synthetic | 60.0 MiB | 60.0 MiB | Fixture cùng trạng thái |
| **Total device storage** | **210.0 MiB** | **188.0 MiB** | Installed app + app data |

Đây là **bảng bài tập với số liệu tổng hợp**, không phải build kết quả thật. Không tự suy tương quan chính xác giữa AAB/Universal APK/selected APK/installed footprint; các số được đặt để minh họa nhiều metrics độc lập.

### 30.2. Phân rã **estimated device download** theo nhóm

| Nhóm compressed contribution | Baseline | Candidate | Giảm |
| --- | ---: | ---: | ---: |
| DEX/code | 18.0 MiB | 16.0 MiB | 2.0 MiB |
| Native libs | 24.0 MiB | 16.0 MiB | 8.0 MiB |
| Android resources | 20.0 MiB | 10.0 MiB | 10.0 MiB |
| App assets | 12.0 MiB | 8.0 MiB | 4.0 MiB |
| Others/overhead | 4.0 MiB | 4.0 MiB | 0 MiB |
| **Tổng** | **78.0 MiB** | **54.0 MiB** | **24.0 MiB** |

Các nhóm là **phân bổ giả định đã chuẩn hóa cho metric download**; công cụ trên thực tế có compression/overhead/splits và phân nhóm khác. Chỉ dùng các dòng cộng được vì case đã **định nghĩa** chúng như các đóng góp không chồng lặp trong một profile; đừng tùy tiện cộng các raw ZIP sizes từ APK Analyzer vào estimate Play.

### 30.3. Kết quả có thể kiểm bằng tay

- Giảm device download: `78 - 54 = 24 MiB`.
- Tỷ lệ giảm: `24 / 78 × 100 = 30,7692…% ≈ 30,77%`.
- Upload AAB giảm: `128 - 112 = 16 MiB = 12,5%`.
- Universal APK giảm: `105 - 93 = 12 MiB ≈ 11,43%`.
- Installed app package giảm: `150 - 128 = 22 MiB ≈ 14,67%`.
- Tổng storage giảm: `210 - 188 = 22 MiB ≈ 10,48%`; app data không đổi.
- Nhóm tài nguyên đóng góp lớn nhất cho cải thiện download: **resources 10/24 MiB ≈ 41,67% của tổng mức giảm**.
- **Không** nói “app nhỏ đi 30,77% về mọi mặt” vì 30,77% chỉ áp vào một metric.

### 30.4. Đọc kết quả để quyết định

Có thể ưu tiên loại 10 MiB resource thừa và 8 MiB native library không còn dùng **sau khi chứng minh feature/ABI được bảo toàn**. Nếu 8 MiB .so là thư viện OCR bắt buộc offline, “xóa” có thể làm app không hoạt động trên máy không có mạng — không phải một cải thiện hợp lệ. Chính vì vậy, mọi dòng “giảm” phải gắn nguồn và release acceptance tests.

## 31. FieldNotes case study: số liệu iOS minh họa có thể tự tính

### 31.1. Dùng App Thinning report cho một iPhone profile cố định

Một ví dụ thứ hai **độc lập với Android**:

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| `.xcarchive` | 420.0 MiB | 388.0 MiB |
| Export/upload `.ipa` | 98.0 MiB | 88.0 MiB |
| **Thinned iPhone download estimate** | **64.0 MiB** | **46.0 MiB** |
| Thinned iPhone uncompressed app | 124.0 MiB | 100.0 MiB |
| Documents & Data synthetic | 42.0 MiB | 42.0 MiB |
| **Total device storage** | **166.0 MiB** | **142.0 MiB** |

Các trị số đều là dữ liệu học tập **theo cùng iPhone variant và cùng export method**, không là giá trị chuẩn của Xcode. `.xcarchive` có symbols và metadata không nhất thiết phân phối tới user.

### 31.2. Phân rã compressed thinned estimate giả định

| Nhóm đóng góp | Baseline | Candidate | Giảm |
| --- | ---: | ---: | ---: |
| Main executable | 24.0 MiB | 22.0 MiB | 2.0 MiB |
| Frameworks/libraries | 18.0 MiB | 12.0 MiB | 6.0 MiB |
| Assets/resources | 18.0 MiB | 8.0 MiB | 10.0 MiB |
| Others/overhead | 4.0 MiB | 4.0 MiB | 0 MiB |
| **Tổng** | **64.0 MiB** | **46.0 MiB** | **18.0 MiB** |

### 31.3. Tính đúng theo iOS metric

- Download estimate giảm: `64 - 46 = 18 MiB`.
- Tỷ lệ giảm download: `18 / 64 × 100 = 28,125% ≈ 28,13%`.
- Uncompressed app giảm: `124 - 100 = 24 MiB ≈ 19,35%`.
- Storage tổng sau data: `166 - 142 = 24 MiB ≈ 14,46%`.
- `.xcarchive` giảm 32 MiB không có nghĩa user tải ít hơn 32 MiB; metric download giảm chỉ 18 MiB trong case này.
- Resources chiếm `10 / 18 ≈ 55,56%` mức cải thiện compressed download giả định.

### 31.4. Bẫy “tiết kiệm initial download”

Giả sử candidate sau tối ưu có initial iPhone download **46 MiB**, nhưng **phát sinh một optional ODR pack 30 MiB compressed** khi user bật bản đồ. Với user cần pack, network transfer ban đầu + pack là `46 + 30 = 76 MiB` theo phép cộng giả định, **cao hơn baseline initial 64 MiB**. Đây chưa chắc sai sản phẩm nếu feature mới hoặc chỉ ít user cần, nhưng không thể tuyên bố “mọi user luôn tải ít hơn” chỉ dựa vào initial metric.

Để đánh giá **feature parity**, phải chắc baseline và candidate đang cung cấp cùng nội dung/tính năng/quality; nếu 30 MiB là nội dung **mới**, không được gọi nó là “phần đã tiết kiệm” hay đổ lỗi cho thay đổi packaging trước đó.

## 32. So sánh size cần đối chứng: các nhánh độc lập

Đặt thử nghiệm:

| Nhánh | Thay đổi duy nhất | Dự kiến ảnh hưởng metric nào? | Không được suy |
| --- | --- | --- | --- |
| A | Bỏ asset debug thật sự thừa 6 MiB | Assets compressed/upload/installed | Download luôn giảm đúng 6 MiB |
| B | Bật R8 optimize phù hợp | DEX/code | Native .so tự giảm |
| C | Chuyển ảnh sang asset catalog | iOS thinned resources | App Store size luôn giảm cùng tỷ lệ |
| D | Bỏ ABI không còn hỗ trợ theo policy | Android AAB/universal | Per-device arm64 luôn giảm |
| E | Chuyển map thành optional pack | Initial download | Tổng network theo user giảm |
| F | Thay native codec bằng API hệ thống | APK .so/DEX | Codec support/quality không đổi |
| G | Bỏ unused app extension | iOS embedded binaries/assets | Feature share vẫn hoạt động |
| H | Xóa old offline DB schema fixture | Resource size | User migration không bị ảnh hưởng |

**Tám nhánh bắt đầu từ cùng baseline**, không cộng savings A+B+C nếu chưa build một candidate tích hợp và đo lại: compressor, R8, deduplication và dependency graph có thể tạo tương tác phi tuyến. Nếu cần thử tổ hợp, ghi riêng experiment IDs và exact changes.

### 32.1. Kiểm “có giảm thật” bằng thiết kế AB

1. Chốt commit baseline và current release variant.
2. Thay **một** yếu tố có hypothesis.
3. Build candidate cùng toolchain/config, kiểm artifacts tương thích.
4. So cùng device profile và download/install size.
5. Chạy feature/permission/offline tests chịu ảnh hưởng.
6. Nếu không giảm hoặc gây regression, revert hypothesis và giữ đo lường.
7. Sau một số thay đổi đã chọn, đo lại **combined candidate**; không cộng tự động isolated deltas.
8. Báo total change, top contributors, confidence và known limitations.

## 33. Ưu tiên tối ưu hóa bằng giá trị và rủi ro

Có thể dùng một bảng quyết định:

| Ứng viên | Lợi ích tiềm năng | Độ rủi ro | Quyết định minh họa |
| --- | --- | --- | --- |
| Xóa video demo không dùng | Cao | Thấp nếu fixture không cần runtime | Ưu tiên |
| Loại debug test database | Cao + security | Thấp, nhưng cần incident review | Bắt buộc |
| Giảm ảnh preview không thiết yếu | Trung bình/cao | Trung bình với chất lượng ảnh | Thử nghiệm |
| Rút keep rule quá rộng | Trung bình | Cao với reflection/JNI | Test release sâu |
| Loại một ABI | Cao cho upload/universal | Cao nếu còn cohort | Chỉ theo support policy |
| ODR/PAD bản đồ offline | Cao cho initial download | Cao cho offline UX | Chỉ khi có predownload/fallback |
| Bỏ license/notice | Nhỏ | Compliance cao | Không làm kiểu tùy tiện |
| Bỏ dSYM/mapping archive | Không giảm user download | Rất cao cho diagnostics | Không |
| Thay SDK maps lớn bằng lightweight lib | Có thể cao | API/compatibility/security migration | Proof-of-concept |
| Nén toàn bộ `.so` để rút AAB | Có thể giảm package | Installed footprint/alignment/install risk | Xét chính sách nền tảng trước |

### 33.1. Không tối ưu bằng duy nhất một điểm số

Một scoring model nội bộ có thể cho điểm **size saved × affected user cohort × startup benefit**, trừ cost implementation/quality/security risk. Nhưng các rủi ro **mất dữ liệu, vi phạm privacy, thiếu ABI được hỗ trợ, lộ key, license** phải là **hard constraints**, không bị điểm cộng “tiết kiệm 20 MiB” bù trừ.

### 33.2. Người dùng nào hưởng lợi?

Một giảm 15 MiB universal APK có thể gần như không ảnh hưởng user arm64 Play vì các ABI khác vốn không tải. Một giảm 5 MiB asset chung có thể tác động tới mọi user hơn. Tính hiệu quả theo **distribution profile** và device cohort được phép thu thập, không tập trung một máy benchmark duy nhất.

## 34. Size budgets trong CI: hard cap, delta cap và content gate

Bộ size gate nên có **ba loại điều kiện**:

1. **Hard budget:** profile Android `arm64/vi` initial download không vượt `65 MiB`; iPhone profile compressed size không vượt `50 MiB` (chỉ là budget giả định).
2. **Regression budget:** nếu tăng hơn `2 MiB` hoặc `5%` so với baseline đã pin, yêu cầu review/justification — threshold do team đặt.
3. **Content/security gate:** không có test secret fixture, private cert, production user data; resources bắt buộc còn, licenses/security policies không bị xóa, app vẫn chạy.

Theo case study candidate Android `54 MiB ≤ 65` và iOS `46 MiB ≤ 50`, cả hai **đạt hard initial download budgets giả định**. Baselines `78` và `64` vượt. Nhưng điều này **chưa chứng minh** installed size, optional downloads, runtime correctness hoặc secrets gate pass.

### 34.1. Chính sách cho delta khi product thêm tính năng

Nếu feature mới bắt buộc cần 6 MiB, có thể được approved exception với owner, chứng cứ user value, budget mới và rollback plan. **Không** dùng exception để bỏ qua private key leak hoặc 16KiB compatibility. Size budget là một quyết định sản phẩm, không phải hard law của mọi store.

### 34.2. Kotlin logic budget gate chỉ nhận metrics đã đo đúng nguồn

~~~kotlin
data class SizeGateInput(
    val metric: String,
    val bytes: Long,
    val budgetBytes: Long,
    val method: String,
    val profile: String
)

data class SizeGateResult(
    val passed: Boolean,
    val excessBytes: Long
)

fun evaluateSizeGate(
    item: SizeGateInput
): SizeGateResult {
    require(item.bytes >= 0L)
    require(item.budgetBytes >= 0L)
    require(item.method.isNotBlank())
    require(item.profile.isNotBlank())

    val passed = item.bytes <= item.budgetBytes
    return SizeGateResult(
        passed = passed,
        excessBytes = if (passed) {
            0L
        } else {
            item.bytes - item.budgetBytes
        }
    )
}

fun mibToBytes(mib: Long): Long =
    Math.multiplyExact(mib, 1_048_576L)

fun exampleBudget() {
    // These values are educational, NOT measured files.
    val android = SizeGateInput(
        metric = "device_download_estimate",
        bytes = mibToBytes(54),
        budgetBytes = mibToBytes(65),
        method = "bundletool get-size total",
        profile = "API35/arm64/xxhdpi/vi"
    )
    check(evaluateSizeGate(android).passed)
}
~~~

**Cực kỳ quan trọng:** hàm trên **không đo file thật**. Nó chỉ đánh giá ngưỡng khi được truyền **số byte của metric đúng** từ bundletool, App Thinning report/Store Connect hoặc một công cụ khác có metadata. Đừng lấy `File.length()` của AAB rồi đặt tên metric là `device_download_estimate` để tạo CI “pass giả”.

### 34.3. Không cho phép một số đo không có provenance đi qua gate

Nếu chưa tạo được App Thinning Size Report do signing failure, trạng thái phải là **MEASUREMENT_MISSING/INFRA_FAILURE**, không coi zero byte nghĩa là “0 MiB, pass”. Tương tự, nếu device-spec JSON sai/không hỗ trợ thì không dùng giá trị fallback tùy tiện để so.

## 35. CI pipeline mẫu: artifact → measurement → audit → decision

~~~mermaid
flowchart TD
    SRC["Pinned source, dependencies and toolchain"]
    SRC --> A["Build signed/release-like artifacts"]
    A --> META["Archive SHA, build ID, signing metadata"]
    META --> AND["Android: APK Analyzer / bundletool"]
    META --> IOS["iOS: Thinning Size Report / store metrics"]
    AND --> SIZE["Per-device size metrics"]
    IOS --> SIZE
    A --> FILES["Package content inspection"]
    FILES --> SCAN["Secrets / forbidden files / compliance scan"]
    SIZE --> POLICY["Budgets + delta + profile validity"]
    SCAN --> POLICY
    POLICY --> TEST["Release-like smoke: offline, ABI, UI, install"]
    TEST --> GATE{"All critical gates pass?"}
    GATE -->|"Yes"| REPORT["Publish size evidence and release decision"]
    GATE -->|"No"| STOP["Block, record owner and root cause"]
~~~

### 35.1. Báo cáo đầu ra của một candidate

~~~yaml
# Illustrative CI report, not an actual run.
build: "fieldnotes-2.4.0-release"
artifact_hash_sha256: "<compute-when-built>"
android:
  profile: "API35/arm64/xxhdpi/vi"
  estimated_download_mib: 54.0
  hard_budget_mib: 65.0
  size_gate: PASS_EXAMPLE
ios:
  profile: "one supported iPhone variant"
  estimated_download_mib: 46.0
  hard_budget_mib: 50.0
  size_gate: PASS_EXAMPLE
content:
  sample_private_keys: "NOT_RUN"
  required_offline_assets: "NOT_RUN"
runtime:
  install_16kb_native: "NOT_RUN"
  language_switch_offline: "NOT_RUN"
  startup: "NOT_RUN"
overall_release: "NOT_APPROVED_WITHOUT_ALL_REQUIRED_GATES"
~~~

Các trường `PASS_EXAMPLE` chỉ diễn giải toán học của case; **không phải kết quả đo thực** và không cho phép kết luận release ready. Khi chạy thật, báo status PASS/FAIL/NOT_RUN riêng cho size, secrets, compliance, runtime compatibility, security và offline acceptance.

### 35.2. Một pipeline chỉ đo upload bytes vẫn có giá trị hạn chế

Có thể đặt cảnh báo AAB/IPA upload tăng nhanh để giảm chi phí build storage, nhưng **phải thêm per-device metrics** nếu mục tiêu của product là giảm lượng tải/cài người dùng. Một cảnh báo AAB tăng có thể kích hoạt audit, không đủ để kết luận user download regression.

## 36. Ma trận hồi quy 60 ca về artifact và nội dung đóng gói

Quy ước: **B** = build/package inspection, **M** = size measurement theo đúng channel/device, **R** = runtime integration trên app thiết bị, **S** = security/compliance validation. Một case có thể yêu cầu nhiều tầng; không có case nào dưới đây đã thực thi trong bài học.

| ID | Điều kiện/ca kiểm | Tầng | Expected/bằng chứng cần |
| --- | --- | --- | --- |
| TC01 | Release AAB tồn tại và hash được ghi | B | Đúng build artifact ID |
| TC02 | Debug APK không dùng làm baseline Release | B+M | Metadata phân biệt |
| TC03 | AAB upload size tăng sau dependency | B | Source/variant và byte delta |
| TC04 | Universal APK lớn hơn device-targeted set | M | Không coi universal là profile download |
| TC05 | bundletool build-apks từ AAB thực | B+M | APK set hợp lệ |
| TC06 | bundletool get-device-spec từ test device | M | ABI/SDK/density/language rõ |
| TC07 | bundletool get-size total cùng profile | M | Estimated compressed download |
| TC08 | .apks chứa nhiều splits | B | Không cộng toàn archive vào one-device size |
| TC09 | Selected APKs không có ABI khác | B+M | Correct targeting |
| TC10 | Android language split vi được chọn | B+R | Tiếng Việt không thiếu text |
| TC11 | User đổi ngôn ngữ offline | R | Hành vi đúng product contract |
| TC12 | Density split xxhdpi | B+R | Resource phù hợp, ảnh sắc nét |
| TC13 | DEX tăng bất thường | B | Class/dependency owner identified |
| TC14 | R8 code shrinking bật theo AGP version | B+R | Mã cần dùng còn |
| TC15 | Resource shrinker làm mất runtime lookup | B+R | Resource reflectively used còn |
| TC16 | Main asset catalog compile thành Assets.car | B | Không đưa source/preview dư |
| TC17 | App Thinning report tạo từ archive | M | Variant compressed/uncompressed values |
| TC18 | Chọn iPhone variant đúng | M | Not universal IPA |
| TC19 | Upload IPA khác thinned IPA | M | Metric labels phân biệt |
| TC20 | XCARCHIVE có dSYMs | B | Không cộng dSYMs vào download |
| TC21 | dSYM UUID khớp release binary | B | Khả năng symbolicate crash |
| TC22 | iOS framework duplicate | B | Cùng bản/library được review |
| TC23 | Share Extension vẫn mở sau giảm size | R | Embedded extension hoạt động |
| TC24 | Asset Catalog language/appearance variants | B+R | Visual/dark mode/localization đúng |
| TC25 | iOS app có thử nghiệm simulator-only artifact | B | Không dùng làm App Store baseline |
| TC26 | ODR pack không nằm initial app | M+R | Download semantics ghi rõ |
| TC27 | ODR pack không tải được khi offline | R | Fallback, không crash |
| TC28 | ODR pack bị OS evict | R | Reacquire đúng và user feedback |
| TC29 | iOS TestFlight size khác App Store | M | Ghi channel/processing khác |
| TC30 | App Store Connect size theo device variant | M | Dùng dữ liệu đúng version/cohort |
| TC31 | Asset debug sample.db lẫn Release | B+S | Block, remove/test-only fix |
| TC32 | Private certificate .p12 lẫn app | B+S | Security incident, rotate/remove |
| TC33 | Staging config đi nhầm production flavor | B+S+R | Correct environment |
| TC34 | Hardcoded credential trong DEX/native | B+S | Scan chuyên biệt, fail unsafe |
| TC35 | Android merged manifest thêm permission lạ | B+S | Review permission surface |
| TC36 | iOS privacy manifest bị loại để giảm size | B+S | Compliance failure |
| TC37 | License notices bị loại bỏ vô cớ | B+S | Review obligations, không size-only |
| TC38 | Dependency graph có package nhưng không in APK | B | Ghi graph vs packaged distinction |
| TC39 | Vendored native SDK không hiện đầy đủ graph | B+S | Source/provenance review |
| TC40 | Asset URL tải lúc chạy chứa secrets | S+R | TLS/integrity/auth policy |
| TC41 | Native .so chỉ có arm64 | B+R | Support policy/ABI target |
| TC42 | Native .so ELF 16KiB alignment | B+R | Compatibility theo Android docs |
| TC43 | APK zip alignment 16KiB | B+R | Validation bằng zipalign |
| TC44 | .so compressed tăng installed footprint | M+R | Đo storage, không chỉ upload |
| TC45 | Mapping.txt bị mất sau size cleanup | B | Archive đúng release mapping |
| TC46 | App có Offline schema cần thiết | B+R | Resource hiện diện trong Release |
| TC47 | Android map pack install-time | B+M | Tính vào initial size/feature |
| TC48 | Fast-follow map pack bị delayed | R | Placeholder/progress/retry |
| TC49 | On-demand map pack offline first use | R | Fallback hoặc pre-download |
| TC50 | Asset pack update bị mất cache | R | Version/integrity/data policy |
| TC51 | Local user DB bị xóa để giảm storage | R+S | Data-loss release blocker |
| TC52 | Pending outbox upload bị cache eviction | R+S | Preserve unacked drafts |
| TC53 | Android per-device download vượt hard cap | M | Size gate FAIL |
| TC54 | iOS thinned download vượt hard cap | M | Size gate FAIL |
| TC55 | Candidate chỉ có upload size, thiếu device report | M | MEASUREMENT_MISSING |
| TC56 | So old Release với new Debug | M | Comparison invalid |
| TC57 | Cùng asset bị copy vào nhiều iOS bundles | B+M | Attribution chính xác |
| TC58 | SDK upgrade thay ABI/asset footprint | B+M+R | Deltas + functionality |
| TC59 | Optional pack tải thêm 30 MiB khi user vào map | M+R | Total transfer được khai báo |
| TC60 | 59 case pass nhưng secret audit FAIL | S | BLOCK RELEASE bất kể tỉ lệ pass |

### 36.1. Ma trận là test design, không phải báo cáo kết quả

- **B:** xem đúng signed/packaged artifacts và dependency/source attribution, không đo network Store theo giả định.
- **M:** dùng bundletool/App Thinning report/Store metrics theo profile, không chỉ ZIP length.
- **R:** chạy ứng dụng trên emulator/simulator/physical device đúng khả năng, bảo đảm assets/ABI/permissions/offline.
- **S:** kiểm secrets, PII, licensing và supply chain bằng công cụ/policy phù hợp; một filename scan chỉ là một lớp.
- Với ca `TC60`, dù `59/60 = 98,33%`, lỗi lộ key trong Release là **hard blocker**; không “chấp nhận 1 ca fail” bằng điểm trung bình.

### 36.2. Các case nên test trên thiết bị thật

`TC41–44` (native ABI/alignment/install), `TC48–50` (delivery/storage/availability), và các ca offline/hardware liên quan có thể cần physical device vì emulator hoặc Simulator không chứng minh hết platform behavior. Với `TC17/30`, số liệu store/report phải được lấy từ kênh/thiết bị hợp lệ, không suy bằng app running trên máy developer.

### 36.3. Nhóm tối thiểu cho CI nhanh

Trong mỗi PR, ưu tiên static archive audit, secret scan, delta metric và essential resource tests theo device profiles có sẵn. Trước release candidate, thêm App Store/Play delivery estimates, native page-size checks, deferred-pack offline journeys, app extensions và nhiều OS/device cohorts. Không cần thực thi 60 ca trên mỗi commit để có chất lượng.

## 37. Anti-patterns trong phân tích kích thước và nội dung đóng gói

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lấy `.aab` length làm Play download size | Over/underestimate theo split | bundletool + Play Console |
| Lấy `.xcarchive` size làm App Store install size | Cộng symbols và metadata | App Thinning report/Store Connect |
| So universal APK Android với iPhone thinned IPA | Chỉ số không cùng ngữ nghĩa | Separate platform profiles |
| So Debug và Release để đo regression | Build optimizations khác | Same variant/channel |
| So một device ABI mới với ABI cũ | Denominator sai | Pin device-spec |
| Không ghi MiB vs MB | Sai khoảng 4–5% | Ghi đơn vị/bytes |
| Cộng download + installed thành tổng footprint | Double count | Storage components tại một thời điểm |
| Cộng raw ZIP sizes thành Play compressed download | Khác nén/alignment | Correct metric tool |
| Tính % giảm trên B=0 | Chia 0 | Report absolute delta |
| Cộng “savings” từ các PR độc lập không đo combined build | Phi tuyến/overlap | Build integrated candidate |
| Chỉ xem file extension | Đổi tên debug DB lọt | Audit content/provenance |
| Dựa vào Gradle graph thay APK thực | R8/ABI/resources thay kết quả | Inspect packaged artifact |
| Dựa vào APK tree thay dependency tree | Không biết owner SDK | Kết hợp cả hai |
| Xóa mọi META-INF licenses | Compliance risk | Review/legal policy |
| Xóa .dSYM khỏi archive để “giảm size” | Không giảm App Store download, mất symbols | Preserve matching dSYM |
| Xóa mapping.txt R8 để nhẹ upload | Crash unretraceable | Separate artifact archive |
| Bỏ ABI chỉ để giảm AAB | Mất cohort users | Product support matrix |
| Nén .so vô điều kiện | Tăng installed footprint/alignment risk | Follow Android 16KiB guidance |
| Bỏ resource bằng raw string lookup | Crash/blank UI | Keep rule + runtime tests |
| R8 keep rules quá rộng | Code shrink yếu | Audit từng reflection contract |
| R8 keep rules quá hẹp | Serialization/JNI lỗi | Release-like regression tests |
| Xóa tiếng Việt vì ít user | Thiếu localization/offline switch | Language policy tests |
| Tối ưu DPI image làm ảnh mờ | Poor UX | Visual screen-density QA |
| Thay ảnh có alpha bằng format không hỗ trợ | Missing UI image/transparency | Asset quality/platform tests |
| Nhúng mọi ảnh 4K vào Assets.car | IPA lớn và memory use | Thumbnail/responsive assets |
| Chuyển toàn bộ bản đồ offline sang ODR | Không mở feature khi mất mạng | Predownload/fallback/ownership |
| Coi on-demand bytes là “0 chi phí” | Network/storage xuất hiện sau | User journey cost |
| Giả native libs ABI x86_64 chỉ là debug | Ảnh hưởng host emulators hoặc platforms | Correct ABI/classification |
| Chạy test resource trên Debug và nghĩ Release an toàn | File copy sai ở variant | Post-Release audit |
| `Bundle.main` trong hostless test trỏ sai bundle | False pass/fail | Explicit app bundle/host |
| File listing không thấy key rồi kết luận không secret | Key có thể trong code/binary | Secret scanning & policy |
| Chỉ grep path rồi dump token vào CI log | Leak nghiêm trọng hơn | Safe scanner/redacted output |
| Hardcode secret vào app rồi R8 obfuscate | Không an toàn | Server-side secret handling |
| Tự ý xóa Privacy Manifest | Compliance/OS issue | Preserve/review |
| Đẩy asset lên CDN mà không kiểm TLS/integrity | Tamper/leak/offline failure | Signed manifest/checksum/tls |
| Giảm binary bằng cách xóa local user DB | Data loss | Cache-vs-durable distinction |
| Dùng stale baseline report | So nhầm release | Exact version/hash metadata |
| Không lưu artifact hash/tool version | Không tái lập | Provenance in CI |
| Report AAB -16 MiB nghĩa download -16 MiB | Suy metric này từ metric khác | Đo từng kênh riêng |
| Report giảm size mà chưa chạy install/startup | Có thể crash | Release-like smoke |
| Report 100% PASS khi device metric NOT_RUN | Đánh tráo tình trạng đo | Separate statuses |
| Size budget bù được privacy failure | Release unsafe | Hard security gate |
| Test trên iPhone Simulator rồi tuyên App Store size | Build platform khác | Archive + report |
| App extension không mở sau size cleanup | Hỏng product feature | Extension end-to-end tests |
| Xóa test assets khiến QA không còn tái hiện | Test pipeline mất fixture | Move to test target, not Release |
| Thay đổi native strip mà không lưu symbols | Crash analysis mù | Native symbols archive |
| Báo user data sau 30 ngày là install size | Lẫn hai nguồn | App package vs Documents & Data |
| Nếu ZIP compressed lớn, cho rằng RAM cũng lớn | RAM phụ thuộc runtime decoder | Separate memory profiling |

### 37.1. Một cách tự kiểm “tối ưu hóa hay gian lận metric?”

Hãy hỏi: **“Nếu một người dùng cần tính năng này trong trạng thái offline/low-storage, bản candidate vẫn làm được mọi việc đã cam kết không?”** Nếu câu trả lời là không, việc chuyển tài nguyên ra khỏi initial package không tương đương cải thiện sản phẩm. Đồng thời, nếu tool báo size giảm nhưng secret audit fail hoặc file license biến mất, mục tiêu size đang che một regression nghiêm trọng.

### 37.2. Mục tiêu đúng thường là giảm byte không tạo giá trị

Xóa synthetic demo content thừa, trim unused resources, tránh duplicate frameworks, dùng per-device thinning và tối ưu ảnh theo chất lượng là những hướng đáng thử. Xóa những phần bảo vệ crash, privacy, legal, accessibility hoặc offline data chỉ để báo cáo đẹp là cách tối ưu sai.

## 38. Bài tập A–Z: đo đúng, phân loại đúng, tối ưu an toàn

**Quy ước:** Dùng đơn vị **MiB** đúng như đề, các số là số liệu **giả định do bài học cung cấp**. Nếu bài ghi “nhánh riêng”, bắt đầu lại từ cùng baseline, không cộng dồn các thay đổi. Mỗi đáp án nên nêu **metric, nguồn đo, kết luận và một phép kiểm an toàn**.

### Bài A — Gọi đúng tên artifact

Một nhóm có `app-release.aab` 128 MiB, `universal.apk` 105 MiB và bundletool đo profile arm64/vi download 78 MiB. Người dùng Play với profile đó thường tải bao nhiêu theo bộ số này? Tại sao hai số còn lại không được dùng thay?

### Bài B — Tính download giảm

Android device estimate từ 78 xuống 54 MiB. Tính MiB giảm và phần trăm giảm, làm tròn hai chữ số thập phân.

### Bài C — Tính upload thay đổi

AAB từ 128 xuống 112 MiB. Tính phần trăm giảm và giải thích vì sao không được nói “user download giảm đúng bằng số này”.

### Bài D — Tổng storage

Android installed app từ 150 xuống 128 MiB; user data luôn 60 MiB. Tính tổng storage trước/sau và tỷ lệ giảm tổng.

### Bài E — Đóng góp tài nguyên

Trong tổng 24 MiB download saved ở case study Android, resources giảm 10 MiB. Tính tỷ trọng của resources trong tổng cải thiện; có nghĩa resources chiếm 41,67% kích thước app mới không?

### Bài F — ABI làm số đo khác nhau

Universal APK chứa arm64-v8a, x86_64 và armeabi-v7a native libs; profile thử chỉ arm64. Vì sao bỏ x86_64 có thể giảm universal APK mà device download arm64 gần như không đổi?

### Bài G — Mất resource khi bật shrink

Bật shrink resources làm crash khi truy cập file qua tên resource tính động. Hãy nêu tối thiểu ba bước khoanh vùng/sửa có kiểm chứng; có nên tắt mọi optimization vô điều kiện không?

### Bài H — Gradle dependency và binary

`releaseRuntimeClasspath` báo 80 MiB AAR, nhưng APK Analyzer cho thấy 18 MiB DEX. Có thể quy kết “SDK chiếm 80 MiB Play download” không? Nêu hai lý do.

### Bài I — 16 KiB native compatibility

Một `.so` giảm 3 MiB sau stripping nhưng APK Analyzer cảnh báo alignment trên thiết bị 16 KiB. Có nên phát hành bản nhỏ hơn không? Cần kiểm những gì?

### Bài J — Language split và đổi ngôn ngữ

FieldNotes có in-app picker Việt/Anh ngay cả khi offline. Bật language split làm một số offline devices không có resource ngôn ngữ đích. Đâu là yêu cầu sản phẩm và những giải pháp theo Android docs?

### Bài K — Play Asset Delivery

So sánh install-time, fast-follow và on-demand cho bản đồ hiện trường. Cái nào được bảo đảm sẵn ngay khi app mở lần đầu? Tính năng offline phải xử lý gì nếu pack chưa có?

### Bài L — iOS XCARCHIVE

`FieldNotes.xcarchive` = 420 MiB, iPhone thinned compressed estimate = 64 MiB. Người dùng phải tải 420 MiB không? Những file nào trong archive có thể không nằm ở payload phân phối?

### Bài M — iOS App Thinning

Nhóm mở upload `.ipa` 98 MiB và muốn biết iPhone A tải bao nhiêu. Quy trình đo đáng tin trong Xcode là gì? Khi app đã lên Store, nên lấy nguồn nào?

### Bài N — Tính iOS download giảm

Thinned iPhone compressed download estimate từ 64 xuống 46 MiB. Tính số MiB và tỷ lệ giảm.

### Bài O — Installed vs Documents & Data trên iOS

Uncompressed app từ 124 xuống 100 MiB, Documents & Data giữ 42 MiB. Tính tổng storage trước/sau và tỷ lệ giảm tổng.

### Bài P — ODR không miễn phí

Candidate initial download 46 MiB, sau đó user cần thêm optional pack 30 MiB compressed. Tổng lượng nội dung user tải trong hành trình đó là bao nhiêu (giả sử hai phép đo có thể cộng, không có overhead)? Nó có lớn hơn baseline initial 64 MiB không? Được kết luận điều gì và không điều gì?

### Bài Q — DSYM và crash diagnostics

Team muốn xóa `.xcarchive/dSYMs` để “giảm App Store download 200 MiB”. Vì sao phép lập luận sai? Thứ gì cần được giữ cho crash symbolication?

### Bài R — Swift Package resource duplication

Một ảnh lớn tồn tại trong `Assets.car` của app chính và resource bundle của Share Extension. Có thể đo thế nào, và cần regression test gì trước khi deduplicate?

### Bài S — Test file trong Release

APK có `assets/debug-users.sqlite` 60 MiB chứa dữ liệu synthetic. Chỉ xét size có thể xóa, nhưng còn những điều gì phải kiểm trước khi release?

### Bài T — Private key bị đóng gói

Một file `PrivateKeys.p12` nhỏ 4 KiB xuất hiện trong IPA export. Kích thước không đáng kể; quyết định phát hành thế nào? Biện pháp bảo mật cần là gì nếu artifact đã phân phối?

### Bài U — License notice

Một Gradle exclude làm mất `META-INF/LICENSE` và tiết kiệm 50 KiB. Có nên merge ngay không? Những yếu tố cần review?

### Bài V — App size vs RAM

Một mô hình ML 5 MiB compressed trong APK decode thành 150 MiB RAM khi chạy. Giảm ZIP xuống 4 MiB có giải quyết memory pressure không? Cần đo gì riêng?

### Bài W — Size budget missing measurement

Xcode export thất bại, không có App Thinning Size Report. Pipeline gán iOS download size=0 MiB và PASS budget 50 MiB. Đánh giá tính đúng và status hợp lệ.

### Bài X — So số khác variant

Baseline Android đo `release arm64 vi`; candidate đo `debug x86_64 en` rồi tuyên size giảm 30%. Có được chấp nhận không? Nêu metadata phải giữ cố định.

### Bài Y — Phần trăm test PASS

Trong ma trận 60 case, 59 PASS và TC60 FAIL vì private key trong Release. Tính pass rate và quyết định release; giải thích vì sao không dựa vào trung bình.

### Bài Z — Kế hoạch audit từ đầu đến cuối

Hãy thiết kế quy trình sáu bước cho FieldNotes khi thêm tính năng OCR offline có native .so và ML model mới. Phải bao gồm Android/iOS size metrics, packaged contents, security, 16 KiB/ABI, offline functionality và CI release evidence.

## 39. Đáp án gợi ý A–Z

<details>
<summary>Mở lời giải, phép tính và tiêu chí đối chiếu</summary>

- **A:** Người dùng Play theo profile đang xét được ước tính tải **78 MiB** từ bundletool. `128 MiB` là upload AAB cho nhiều cấu hình, `105 MiB` là universal APK; không đại diện selected device download.
- **B:** `78 - 54 = 24 MiB`; `24/78×100 ≈ 30,77%`. Ghi rõ “estimated device download size for fixed arm64/vi profile”.
- **C:** `128 - 112 = 16 MiB`; `16/128 = 12,5%`. AAB là build upload artifact; per-device splits/compression làm download giảm theo tỷ lệ khác, phải đo riêng.
- **D:** Tổng trước `150+60 = 210 MiB`, sau `128+60 = 188 MiB`; giảm `22 MiB`, tỷ lệ `22/210 ≈ 10,48%`. Không nói 30,77% total storage.
- **E:** `10/24×100 ≈ 41,67%` **mức giảm download**, không phải % kích thước candidate. Resources candidate chiếm `10/54 ≈ 18,52%` trong mô hình phân rã.
- **F:** Arm64 device chỉ cần ABI arm64; x86_64 libraries không nằm selected APK set trong profile khi bundle splits đúng. Universal APK/AAB có thể giảm nhưng measured download arm64 ít hoặc không đổi; vẫn phải giữ architecture support chính thức.
- **G:** Tái hiện trên release-like variant, kiểm final resource table/lookup và shrinker logs; xác định runtime string-reflection; bổ sung keep rule/source reference đúng, test lại startup/flow và size. Có thể tạm tắt shrink để khoanh vùng, **không xem đó là bản sửa tối ưu cuối**.
- **H:** Không. AAR chưa qua dex/shrink/resources/native splits; dependency graph và final APK khác nhau. AAR 80 MiB có thể chứa nhiều ABI/assets không phát cho profile, hoặc R8 đã loại code.
- **I:** Không release ngay. Kiểm cả ELF LOAD alignment và APK ZIP alignment, 16 KiB test device, ABI/native dependencies và installation. Một thư viện nhỏ hơn nhưng không load/install được là release regression.
- **J:** Yêu cầu: chuyển Việt/Anh offline theo product contract. Có thể disable language split với cấu hình phù hợp hoặc dùng on-demand language delivery/pre-download và fallback; đo size impact và test offline switch.
- **K:** `Install-time` bảo đảm asset pack hiện khi app được cài theo kênh/hỗ trợ. Fast-follow và on-demand phải có loading/error/cancel/retry/available state; tính năng offline cần pre-download hoặc install-time essential data.
- **L:** Không. `.xcarchive` gồm archive metadata/dSYMs và file phục vụ distribution; variant estimate compressed **64 MiB** gần user download hơn. App Store Connect là nguồn sau phân phối.
- **M:** Archive→Distribute App→thinning **All compatible device variants**→export→`App Thinning Size Report.txt`, đọc compressed variant iPhone A. Sau release đọc size theo variant trong App Store Connect; ghi channel/version.
- **N:** `64-46 = 18 MiB`; `18/64×100 = 28,125% ≈ 28,13%`.
- **O:** Trước `124+42 = 166 MiB`; sau `100+42 = 142 MiB`; giảm `24 MiB`; `24/166×100 ≈ 14,46%`. Download percentage **khác** installed/storage percentage.
- **P:** `46+30 = 76 MiB` nếu giả thiết packets đo cùng units và không có overhead; lớn hơn baseline initial `64 MiB` **12 MiB**. Chỉ chứng minh user journey có thể tải thêm, không tự chứng minh candidate tổng kém hơn nếu feature/content khác, device/version, cache/delta delivery thay đổi.
- **Q:** dSYM không mặc định là App Store app download; xóa archive symbols có thể **không giảm download** nhưng làm mất symbolication. Giữ dSYM đúng build/binary UUID ở kho riêng an toàn.
- **R:** Liệt kê `Payload/*.app` và embedded bundles/frameworks trên thinned export, phân loại file sizes/hashes. Chỉ deduplicate khi app chính và Share Extension vẫn đọc resource, ký đúng và visual/release tests pass.
- **S:** Xóa khỏi shipping source sets/Copy Bundle Resources, xác nhận file thật sự không còn trong Release; kiểm không có PII/secrets trong fixture, kiểm regression/test target vẫn có synthetic data riêng và scan archive.
- **T:** **Block release** bất kể 4 KiB. Nếu artifact đã phân phối, đánh security incident, thu hồi/rotate credentials, điều tra phạm vi và thông báo theo quy trình. Không đưa giá trị private key vào CI log/issue.
- **U:** Chưa được merge chỉ vì tiết kiệm 50 KiB; review obligations của dependencies, legal policy, cách phân phối attribution và package functionality. Nếu bắt buộc, phải giữ notice.
- **V:** Không nhất thiết. ZIP savings 1 MiB không giải quyết peak decoded/model runtime memory 150 MiB. Profile RAM/allocations, load timing/streaming/quantization, OS device memory pressure và model accuracy riêng.
- **W:** Sai; report missing là `MEASUREMENT_MISSING/INFRA_FAILURE`, không phải size zero. Không PASS cho tới khi có báo cáo hợp lệ theo đúng variant.
- **X:** Không. Giữ variant/channel/ABI/SDK/density/language/toolchain/signing/measurement method và source build metadata. Nếu khác, report non-comparable, không tính % cho release decision.
- **Y:** `59/60×100 ≈ 98,33%`. **Block release** vì TC60 là private-key exposure, hard security gate, không bù trừ bằng case pass khác.
- **Z:** Một phương án: (1) Pin baseline release Android/iOS theo device profiles; (2) build signed/release-like artifacts và size reports từ bundletool/App Thinning; (3) phân tích DEX/.so/Assets.car/models và dependency owner; (4) audit secrets/licenses/test assets và source provenance; (5) chạy Android 16 KiB/ABI, iOS bundle/extension, OCR accuracy, camera permissions và offline-first tests; (6) compare before/after download/install + deferred assets, ghi hash/method/CI PASS/FAIL/NOT_RUN, block security/data loss.

</details>

### 39.1. Rubric chấm bài

Một lời giải đạt phải:

1. Gọi đúng **metric** (upload artifact, universal package, device download, installed app, app data hoặc update download).
2. Ghi **đơn vị và cách tính** rõ ràng; phần trăm giảm luôn có baseline denominator.
3. Nêu **nguồn phép đo** đủ đáng tin cho metric, không tráo AAB/Archive ZIP length thành Store download.
4. Chỉ ra **artifact content owner** và liệu bytes có thật sự đóng gói hay không.
5. Có một **regression/compatibility test** khi xóa hoặc deferred resources.
6. Giữ **security, licensing, privacy và offline data** như hard constraints, không tối ưu bằng cách loại bỏ chúng.
7. Phân biệt dữ liệu bài tập giả với các output đo/build thật.

## 40. Checklist cho người phụ trách build, QA và release

**Định danh phép đo**

- [ ] Ghi app/service, version/build ID, source SHA, release variant và channel.
- [ ] Ghi Android AGP/Gradle/bundletool phiên bản thực và iOS Xcode/export method.
- [ ] Lưu artifact hash SHA-256 **được tính từ file thật**.
- [ ] Ghi metric/đơn vị B/MB/MiB, không bỏ denominator.
- [ ] Cùng profile SDK/ABI/density/language khi so Android.
- [ ] Cùng iPhone/iPad device variant và export method khi so iOS.
- [ ] Không so Debug với Release hoặc simulator với device distribution.
- [ ] Ghi estimated vs measured, source và sai số/known limitations.
- [ ] Không báo “giảm 20%” khi baseline metric bằng zero.
- [ ] Có baseline last shipped artifact, không lấy bất kỳ build cũ nào tiện tay.

**Android AAB/APK**

- [ ] Đã mở đúng Release APK/AAB trong Android Studio APK Analyzer.
- [ ] Đã kiểm DEX/packages, resources.arsc, res, assets, native libs và manifest.
- [ ] Đã so top contributors với last release cùng artifact class.
- [ ] Đã sinh APK set bằng bundletool từ đúng AAB và tool version.
- [ ] Device spec có ABI/SDK/density/language đủ để tái lập.
- [ ] `get-size total` được ghi là estimated compressed download.
- [ ] Không cộng tất cả APKs trong `.apks` cho một thiết bị.
- [ ] Không dùng universal APK làm đại diện Play delivery nếu có splits.
- [ ] Đã kiểm dynamic feature/asset pack initial vs deferred modes.
- [ ] Có kiểm language switching/offline fallback và density correctness.
- [ ] R8/code shrinker/resource shrinker theo version AGP có regression coverage.
- [ ] Runtime reflection/JNI/resource lookup không bị shrink nhầm.
- [ ] Native `.so` còn đầy đủ ABI được product hỗ trợ.
- [ ] Có kiểm ELF và ZIP alignment trên thiết bị 16 KiB khi native applicable.
- [ ] Không tùy tiện nén `.so` khiến installed footprint tăng.
- [ ] R8 mapping và native symbols được lưu riêng đúng build.

**iOS IPA/thinning**

- [ ] Archive Release đúng Xcode version, signing và distribution channel.
- [ ] Không lấy `.xcarchive` hoặc upload IPA length làm App Store install/download size.
- [ ] Đã xuất **All compatible device variants** hoặc cấu hình equivalent để lấy báo cáo.
- [ ] Có `App Thinning Size Report.txt`, chọn đúng device variant.
- [ ] Đã phân biệt compressed estimate, uncompressed app và Documents & Data.
- [ ] Nếu app đã phát hành, đối chiếu App Store Connect theo variant/version.
- [ ] TestFlight size được phân biệt với App Store production size.
- [ ] `Payload/*.app` đã được liệt kê để tìm unexpected contents.
- [ ] `Assets.car`, `Frameworks`, `PlugIns/*.appex`, localizations được review.
- [ ] App extensions/Share sheet/widgets vẫn hoạt động sau thay đổi.
- [ ] Asset catalogs/appearance/scale/locale có visual tests phù hợp.
- [ ] ODR packs có lifecycle/download/unavailable/eviction UX test.
- [ ] dSYM trùng UUID với release binary và được archive an toàn.
- [ ] Xcode bundle copy phases/SPM resources không copy nhầm debug fixtures.

**Nội dung và bảo mật**

- [ ] Không có user data/test production database/private images trong app payload.
- [ ] Không có access token, private certificate/`.p12`, refresh secret, debug admin key.
- [ ] Có cả name/path scan và appropriate binary/resource content scan.
- [ ] Scanner không in raw secret vào CI logs/artifacts.
- [ ] Các public client identifiers được review theo restriction policy, không nhầm server secret.
- [ ] Manifest/Info.plist/entitlements/privacy manifest đúng môi trường và chức năng.
- [ ] License notices/attributions được giữ theo legal obligations.
- [ ] Dependencies/SBOM và packaged runtime contents được đối chiếu.
- [ ] Remote-delivered content có TLS/integrity/version/permission policies.
- [ ] Không xóa durable notes, outbox hay SQLite WAL thủ công để “làm nhẹ”.
- [ ] Không để test-only DI/bypass configs lẫn Release.
- [ ] Nếu phát hiện secret đã phân phối, có incident/rotation owner.

**Chất lượng và vận hành**

- [ ] Startup, OCR, camera, maps, attachment, localization, accessibility vẫn hoạt động.
- [ ] Offline-first essential content còn dùng được sau fresh install.
- [ ] On-demand feature offline không có pack có fallback, không crash hoặc mất note.
- [ ] Có test ít nhất một low-storage install/update scenario theo risk.
- [ ] Có test process death/cache eviction và local data retention.
- [ ] Upload retry giữ operation ID và không phá outbox.
- [ ] Có separate app size vs user data storage metrics.
- [ ] Có release budgets cho selected device cohorts và regression delta.
- [ ] Thiếu measurement được báo NOT_RUN/MEASUREMENT_MISSING, không pass bằng zero.
- [ ] Size exceptions có người phê duyệt, nguyên nhân và thời hạn xử lý.
- [ ] Không merge nếu secret/compliance/ABI/data loss gate fail.
- [ ] Nếu một change không giảm metric mong đợi, có giải thích và số đo.
- [ ] Final combined build được đo lại, không cộng isolated savings.
- [ ] Báo cáo cuối liên kết artifacts/method/hash/CI results và known limitations.

## 41. Runbook khi thấy một artifact đột ngột tăng kích thước

### 41.1. Android AAB tăng sau khi thêm camera SDK

1. Xác định artifact có phải **cùng release variant**, flavor, toolchain và code shrink policy không.
2. Mở APK Analyzer và compare last shipped AAB/APK phù hợp.
3. Tìm nhóm tăng: DEX/`lib/*.so`/`assets/`/`res/`/resource table.
4. Nếu native libs tăng, kiểm ABI variants và 16 KiB compatibility; nếu assets tăng, tìm sample/model/texture.
5. Xem `releaseRuntimeClasspath` và owners/SDK transitive; hỏi vendor có bản lightweight phù hợp không.
6. Dùng bundletool đo per-device selected APKs theo arm64/vi/...; xác định user cohort chịu tác động thật.
7. Tạo candidate một thay đổi, đo lại và chạy camera/permission/offline/release-like tests.
8. Báo rõ AAB delta và device download delta **riêng biệt**; nếu security problem thì block.

### 41.2. iOS XCARCHIVE tăng nhưng App Store download gần như không đổi

1. Kiểm archive tăng ở dSYM/debug artifacts hay app product.
2. Xác định signing/export method và archive UUID/build ID.
3. Tạo App Thinning report theo đúng device variants, so compressed/uncompressed.
4. Xem IPA variant và `Payload/*.app` nếu app product thực tăng.
5. Nếu chỉ dSYM tăng và thinned compressed không đổi, giữ symbols, không mở một “size regression” giả ở user download.
6. Nếu app product tăng, truy `Assets.car`, frameworks, extensions, resource bundles.
7. Kiểm asset catalogs/source/target membership, tiến hành một-change experiment.
8. Lưu report và so với App Store Connect sau phát hành.

### 41.3. Store size giảm nhưng user than thiếu bản đồ offline

1. Kiểm map bị chuyển install-time sang on-demand/fast-follow hay remote URL không.
2. Xác minh user journey: first install → offline → open map.
3. Kiểm delivery state, progress/error/cache availability, version và low storage.
4. Nếu bản đồ là chức năng phải có offline, khôi phục essential pack/pre-download theo product contract.
5. Đo lại **initial download + feature-entry download + installed footprint**.
6. Chạy A/B test feature parity, không chỉ score kích thước ban đầu.
7. Cập nhật release note/UX nếu có hành vi tải về mới, theo chính sách.
8. Không “sửa” bằng cách xóa hoặc làm sai tính năng offline đã cam kết.

### 41.4. Phát hiện credentials trong archive đã upload

1. Không đưa raw secret/`.p12` hoặc artifact có chứa nó lên issue tracker công khai.
2. Cô lập quyền truy cập artifact/CI logs, liên hệ security incident owner.
3. Nếu credential có thể đã phân phối, **revoke/rotate** và đánh giá phạm vi ảnh hưởng theo policy.
4. Sửa nguồn build/Copy Resources/flavor, chuyển secret sang server-side hoặc cơ chế được phép.
5. Quét artifact cuối bằng tool đáng tin; không chỉ xóa filename.
6. Kiểm feature vẫn hoạt động với server/API credential architecture mới.
7. Tạo content/security regression gate để chặn tái diễn.
8. Ghi kết luận theo incident response, **không coi là optimization size bình thường**.

## 42. Tổng kết và nguyên tắc mang đi thực hành

- **Số byte của artifact ≠ số byte người dùng tải/cài.** AAB/xcarchive/upload IPA và device-specific packages có vai trò khác nhau.
- **Android:** APK Analyzer giúp truy file/DEX/resources/manifest; bundletool giúp ước lượng download từ AAB theo **device spec**. Universal APK và tổng `.apks` không thay selected delivery.
- **iOS:** Archive đúng, export “All compatible device variants”, xem **App Thinning Size Report**, dùng App Store Connect khi app đã phân phối. Không lấy `.xcarchive` làm size người dùng.
- **Compression, splits, asset catalogs và on-demand delivery** đổi thời điểm/định dạng byte; không tự chứng minh tổng network/disk/memory giảm.
- **Tối ưu an toàn:** truy top contributors tới source/dependency, giảm nội dung thừa, kiểm R8/ABI/languages/16 KiB, giữ features và offline UX.
- **Các yếu tố nhỏ có thể là hard constraints:** dSYM, mapping, required resources, privacy manifests và legal notices không nên xóa để lấy size nhỏ.
- **Bảo mật là một phần package audit:** binary mobile có thể bị reverse engineer; không gói private keys, auth secrets, dữ liệu người dùng, test bypass vào Release.
- **Dữ liệu người dùng sau cài đặt phải đo riêng** với app package; không dọn local notes/outbox theo cách gây data loss.
- **Mọi tuyên bố “giảm x%” đều phải có metric, baseline, profile, source tool, đơn vị, hash và công thức.**
- **CI readiness có nhiều cổng:** size budgets, secret/compliance audit, install compatibility, runtime/offline/accessibility tests và evidence trước/sau. Một cổng bảo mật fail không được bù bằng 59/60 test xanh.
- **Các con số bài tập là tổng hợp để học**, không thay cho việc build và đo thực tế trong dự án của người học.

Với FieldNotes, kết quả tốt không phải một AAB/IPA nhìn nhỏ trên máy build, mà là **một bản Android/iOS người dùng tải nhanh hơn trên đúng thiết bị, vẫn có đầy đủ tính năng cần thiết — đặc biệt khi offline — và không mang theo dữ liệu nhạy cảm, tài nguyên thừa hay rủi ro tương thích mới**.

## Tài liệu tham khảo chính thức

- Android Developers — [Analyze your build with APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer).
- Android Developers — [apkanalyzer command-line](https://developer.android.com/studio/command-line/apkanalyzer).
- Android Developers — [bundletool](https://developer.android.com/tools/bundletool).
- Android Developers — [Android App Bundle format](https://developer.android.com/guide/app-bundle/app-bundle-format).
- Android Developers — [Configure base module](https://developer.android.com/guide/app-bundle/configure-base).
- Android Developers — [Build and test Android App Bundles](https://developer.android.com/guide/app-bundle/test).
- Android Developers — [Reduce your app size](https://developer.android.com/topic/performance/reduce-apk-size).
- Android Developers — [Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code).
- Android Developers — [Customize which resources to keep](https://developer.android.com/topic/performance/app-optimization/customize-which-resources-to-keep).
- Android Developers — [Troubleshoot app optimization](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization).
- Android Developers — [Play Feature Delivery](https://developer.android.com/guide/playcore/feature-delivery).
- Android Developers — [Play Asset Delivery](https://developer.android.com/guide/playcore/asset-delivery).
- Android Developers — [Integrate asset delivery with Kotlin/Java](https://developer.android.com/guide/playcore/asset-delivery/integrate-java).
- Android Developers — [Support 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes).
- Android Developers — [JNI tips](https://developer.android.com/training/articles/perf-jni).
- Android Developers — [Android Gradle Plugin](https://developer.android.com/build/releases/gradle-plugin).
- Android Developers — [Manage build variants](https://developer.android.com/build/build-variants).
- Android Developers — [Configure your build](https://developer.android.com/build).
- Android Developers — [Test Android apps](https://developer.android.com/training/testing/fundamentals).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Data and file storage overview](https://developer.android.com/training/data-storage).
- Android Developers — [Android app security best practices](https://developer.android.com/privacy-and-security/security-tips).
- Android Developers — [Android Keystore](https://developer.android.com/privacy-and-security/keystore).
- Android Developers — [Profile runtime performance](https://developer.android.com/studio/profile).
- Apple Developer — [Reducing your app's size](https://developer.apple.com/documentation/xcode/reducing-your-app-s-size).
- Apple Developer — [Basic optimizations for app size](https://developer.apple.com/documentation/xcode/doing-basic-optimization-to-reduce-your-app-s-size).
- Apple Developer — [Advanced optimizations for app size](https://developer.apple.com/documentation/xcode/doing-advanced-optimization-to-further-reduce-your-app-s-size).
- Apple Developer — [Asset management](https://developer.apple.com/documentation/xcode/asset-management).
- Apple Developer — [Managing assets with asset catalogs](https://developer.apple.com/documentation/xcode/managing-assets-with-asset-catalogs).
- Apple Developer — [NSBundleResourceRequest](https://developer.apple.com/documentation/foundation/nsbundleresourcerequest).
- Apple Developer — [On-Demand Resources Guide](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/On_Demand_Resources_Guide/).
- Apple Developer — [Reducing your app's disk usage](https://developer.apple.com/documentation/xcode/reducing-your-app-s-disk-usage).
- Apple Developer — [Monitoring your app's storage metrics](https://developer.apple.com/documentation/xcode/monitoring-your-app-s-storage-metrics).
- Apple Developer — [Performance and metrics](https://developer.apple.com/documentation/xcode/performance-and-metrics).
- Apple Developer — [Creating an App Clip with Xcode](https://developer.apple.com/documentation/appclip/creating-an-app-clip-with-xcode).
- Apple Developer — [Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report).
- Apple Developer — [Adding symbol names to crash reports](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/).
- Apple Developer — [Code signing](https://developer.apple.com/documentation/xcode/code-signing).
- Apple Developer — [Bundle](https://developer.apple.com/documentation/foundation/bundle).
- Apple Developer — [FileManager](https://developer.apple.com/documentation/foundation/filemanager).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [Swift package resources](https://docs.swift.org/package-manager/PackageDescription/PackageDescription.html).
- Apple Developer — [App Store Connect](https://developer.apple.com/help/app-store-connect/).
- Apple Developer — [App extensions](https://developer.apple.com/app-extensions/).
- Apple Developer — [SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
- SPDX — [Software Package Data Exchange Specification](https://spdx.dev/specifications/).
