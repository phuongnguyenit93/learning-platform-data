# Chuẩn bị thông tin sản phẩm, hình ảnh, phiên bản và kênh phân phối

> **Chương:** Phát hành và vận hành  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo **bộ hồ sơ phát hành thống nhất** gồm thông tin sản phẩm, ngôn ngữ, hình ảnh, phiên bản, định danh ứng dụng, cấu hình kênh và người phụ trách.
2. Viết mô tả cửa hàng **đúng khả năng đã có trong bản build**, kiểm tra quyền sử dụng hình ảnh/âm thanh, thông tin hỗ trợ, quyền riêng tư và phân loại nội dung.
3. Chuẩn bị **icon, screenshot, key art và trailer** theo yêu cầu của từng cửa hàng, giữ dấu vết bản build/thiết bị đã dùng để chụp.
4. Phân biệt **phiên bản hiển thị**, **số bản dựng**, **save schema**, **giao thức mạng**, **content catalog** và **release ID**, tránh phát hành nhầm gói hoặc làm hỏng dữ liệu nâng cấp.
5. Thiết lập ma trận phát hành cho **Android, iOS, PC và WebGL**, chọn đúng kênh nội bộ/beta/production và xác minh artifact tương ứng.
6. Dùng C# và NUnit để tự động kiểm tra một số điều kiện metadata, định danh và thứ tự build trước khi chuyển gói cho người duyệt.
7. Tổ chức quy trình **preflight → kiểm thử trên thiết bị → duyệt kênh → phát hành có kiểm soát → theo dõi → xử lý sự cố**, với tiêu chí quyết định rõ ràng.

## 1. “Build chạy được” khác “bản phát hành đủ hồ sơ”

Một trò chơi Unity có thể chạy tốt trong Editor nhưng vẫn chưa thể đưa cho người chơi: chưa có tên/mô tả nhất quán, screenshot sai phiên bản, thiếu chính sách quyền riêng tư, khác `Bundle Identifier` so với bản trước, ký nhầm gói hoặc đẩy build thử lên kênh production.

**Bộ hồ sơ phát hành (release package)** không chỉ là file APK/AAB/IPA/EXE/WebGL. Nó liên kết năm nhóm bằng chứng:

| Nhóm | Cần chuẩn bị | Vì sao quan trọng |
| --- | --- | --- |
| **Sản phẩm** | Tên, mô tả, thể loại, tính năng, ngôn ngữ, liên hệ hỗ trợ, thông tin quyền riêng tư và nội dung. | Người dùng và cửa hàng hiểu **chính xác** game sẽ được cung cấp. |
| **Hình ảnh/truyền thông** | Icon, ảnh chụp gameplay, hình đại diện cửa hàng, trailer, bản quyền, phiên bản asset. | Tránh nội dung quảng bá sai, ảnh cũ và lỗi tỷ lệ/độ phân giải. |
| **Định danh/phiên bản** | Package/Bundle ID, version, build number/version code, source commit, save schema và network protocol khi cần. | Đảm bảo cài đặt, nâng cấp và chẩn đoán lỗi đúng ứng dụng/bản build. |
| **Kênh phân phối** | Cửa hàng/website, track, quyền truy cập beta, cấu hình ký, endpoint, địa bàn và trạng thái duyệt. | Không đưa build debug, dữ liệu test hay artifact sai kênh ra công chúng. |
| **Vận hành** | QA matrix, crash/hiệu năng, rollback/hotfix plan, ghi chú phát hành, owner và mốc quan sát. | Biết khi nào được mở rộng, dừng hoặc khắc phục. |

```mermaid
flowchart TD
    A[Source commit + Unity project] --> B[Build artifacts theo nền tảng]
    A --> C[Product metadata + localization]
    A --> D[Ảnh, icon, trailer gắn build]
    B --> E[Release manifest + QA evidence]
    C --> E
    D --> E
    E --> F{Preflight / review đạt?}
    F -->|Chưa| G[Sửa rồi build/duyệt lại]
    F -->|Đạt| H[Internal / beta / staging]
    H --> I{Đạt tiêu chí mở rộng?}
    I -->|Có| J[Production có kiểm soát]
    I -->|Không| K[Dừng, khắc phục, retest]
    J --> L[Giám sát và hỗ trợ]
```

**Phạm vi bài:** chủ yếu là **chuẩn bị và điều phối một lần phát hành**. Việc triển khai backend, đăng ký tài khoản cửa hàng, ký khóa thật, mua/thu tiền và đánh giá pháp lý chuyên sâu thuộc các quy trình riêng. Đừng ghi “đã đạt cửa hàng” nếu mới xuất xong file trong Unity.

## 2. Một nguồn dữ liệu sản phẩm rõ ràng và có người chịu trách nhiệm

Ví dụ xuyên suốt là game Unity 2D giả định **“Hải Đăng Nhỏ”**, phiên bản dự kiến `1.4.0`, có các màn giải đố ngắn, chơi một người, hỗ trợ tiếng Việt và tiếng Anh. Những tên, địa chỉ, số phiên bản và mốc ở đây **chỉ để học**, không phải listing đã tồn tại trên cửa hàng.

| Trường hồ sơ | Giá trị minh họa | Quy tắc kiểm tra |
| --- | --- | --- |
| Product key nội bộ | `hai-dang-nho` | Bền vững, không thay khi đổi tên hiển thị. |
| Tên tiếng Việt | `Hải Đăng Nhỏ` | Thống nhất trong màn khởi động, website, store listing và hỗ trợ. |
| Tên tiếng Anh | `Little Lighthouse` | Được duyệt về ngữ nghĩa, không chỉ dịch máy nguyên văn. |
| Thể loại | Giải đố phiêu lưu 2D | Đúng gameplay hiện tại, không dùng thể loại chỉ có trong kế hoạch. |
| Chế độ chơi | Một người; offline cho nội dung đã cài | Chỉ ghi online/co-op nếu thực sự đã triển khai và kiểm thử. |
| Ngôn ngữ | `vi`, `en` | Phân biệt ngôn ngữ **mô tả cửa hàng** với ngôn ngữ **trong game**. |
| Hỗ trợ | URL hoặc kênh hỗ trợ chính thức | URL hoạt động, có người nhận và chính sách phản hồi. |
| Quyền riêng tư | URL chính sách phù hợp game và nền tảng | Phản ánh SDK, analytics, crash reporting, quảng cáo, đăng nhập đang dùng. |
| Tuổi/nội dung | Khai báo dựa trên nội dung thật | Trả lời bảng phân loại của từng kênh, không tự chọn hạng tuổi thấp để dễ bán. |
| Bản phát hành | `1.4.0`, release ID `HDN-140-RC2` | Có dấu vết commit và artifact để tra cứu. |
| Owner | Product/QA/Release/Support được chỉ định | Có người chịu trách nhiệm phê duyệt từng nhóm dữ liệu. |

### Viết nội dung cửa hàng bằng “hợp đồng tính năng”

Trước khi viết mô tả, lập bảng **đã có / đang thử / chưa phát hành**:

| Tính năng | Trạng thái ví dụ | Có được quảng bá là tính năng bản 1.4.0? |
| --- | --- | --- |
| Giải đố bằng ánh sáng và chuyển động 2D | Đã có trong build thử và được QA xác nhận | **Có**. |
| Hai ngôn ngữ trong UI chính | Có, nhưng cần soát bản dịch màn cuối | **Chỉ sau khi QA bản dịch đạt**. |
| Chơi ngoại tuyến nội dung đã cài | Có, đã kiểm tra đường cài mới | Có, với phạm vi mô tả chính xác. |
| Đồng bộ tiến trình giữa điện thoại và PC | Mới có trong kế hoạch | **Không**. |
| Chơi hợp tác trực tuyến | Chưa triển khai | **Không**. |

Một mô tả có ích nên trả lời nhanh: game làm gì, người chơi điều khiển ai, cách chơi cốt lõi, nền tảng và phạm vi kết nối; tránh **“tốt nhất”, “không bao giờ giật”, “100% offline”** nếu không có bằng chứng/ngoại lệ. Với game có mua hàng trong ứng dụng, quảng cáo, đăng nhập hoặc yêu cầu kết nối ở một tính năng, phải công bố theo yêu cầu của kênh.

### Bộ nội dung mẫu (chưa dùng để đăng thật)

```text
Tên: Hải Đăng Nhỏ
Mô tả ngắn: Giải những câu đố ánh sáng trong chuyến thám hiểm 2D.
Điểm nổi bật: Điều khiển đơn giản; những màn giải đố ngắn;
               lưu tiến trình cục bộ; hỗ trợ tiếng Việt và tiếng Anh.
Ghi chú 1.4.0: Cải thiện bố cục màn chơi và thêm lựa chọn giảm chuyển động
               [chỉ công bố nếu feature đã có và được kiểm thử].
Thông tin hỗ trợ: [điền URL chính thức đã xác minh]
Quyền riêng tư: [điền URL chính sách áp dụng cho build thực tế]
```

**Không invent URL/email thật** cho sản phẩm demo; bản release chính thức phải có liên hệ thật được kiểm tra. Nếu chưa có địa chỉ hỗ trợ/chính sách hợp lệ, hồ sơ là **BLOCKED** chứ không điền placeholder rồi nộp.

### Kiểm tra localization

- Chữ trong ảnh/cảnh quay là **ngôn ngữ phù hợp listing**; nếu chỉ có một bộ hình tiếng Việt, đừng gắn nhãn “English screenshots”.
- So từng thị trường: tên, mô tả ngắn/dài, từ khóa khi kênh hỗ trợ, chú thích, release notes, đường dẫn hỗ trợ; giới hạn ký tự và trường bắt buộc có thể khác từng cửa hàng.
- Kiểm tra ngôn ngữ thực trong build, kể cả fallback, font tiếng Việt, xuống dòng, layout khi chữ dài và thông báo lỗi mạng.
- Xác nhận bản dịch được người có trách nhiệm phê duyệt; dùng version/tag cho metadata như với source code, không sửa trực tiếp trong console mà không ghi lại.

## 3. Hình ảnh và video: chất lượng, tính xác thực và quyền sử dụng

Mỗi kênh có tên slot, tỷ lệ, kích thước và định dạng riêng. **Không dùng một ảnh 16:9 cho mọi nơi** rồi kéo giãn để vừa khung. Đối chiếu thông số **hiện hành tại trang quản trị kênh phát hành** trước khi nộp; các yêu cầu này có thể thay đổi theo thời gian.

| Asset | Công dụng | Kiểm tra bắt buộc |
| --- | --- | --- |
| **App icon** | Nhận diện trên máy và store; một số kênh tự bo góc/mask. | Logo rõ ở kích thước nhỏ, không chứa viền được thêm sai quy chuẩn, không mờ/giãn méo. |
| **Screenshot gameplay** | Người dùng biết giao diện và hình ảnh thực tế. | Chụp từ **build có thể chạy**, độ phân giải/thiết bị đúng kênh, HUD/text đọc được, không trình bày mock như gameplay. |
| **Key art / capsule / feature graphic** | Quảng bá trên trang cửa hàng và sự kiện. | Có bố cục riêng theo slot, sản phẩm/nhân vật đúng, quyền sử dụng đã kiểm tra. |
| **Trailer/gameplay video** | Minh họa vòng lặp chơi, điều khiển, phong cách. | Ghi nội dung thật, không cắt dựng khiến tính năng chưa có trông như đã có. |
| **Ảnh hỗ trợ/báo chí** | Hỗ trợ truyền thông, help center, bản tin. | Có alt text/caption khi hệ thống hỗ trợ, metadata bản quyền và ngôn ngữ. |

### Chụp screenshot có dấu vết

1. Chốt **build ID, commit, nền tảng và cấu hình graphics/quality**, ví dụ `HDN-140-RC2` trên Android A; ghi chính xác khi chụp.
2. Vào **scene có thể chơi thật**, chọn khung hình cho thấy nhân vật, mục tiêu giải đố và một phần HUD; tắt debug console, gizmos, thông báo profiler và tài khoản nội bộ.
3. Tạo bộ ảnh cho **điện thoại dọc/ngang** hoặc PC tùy định hướng thật; nếu game chỉ khóa ngang, không dàn dựng ảnh dọc gây hiểu nhầm.
4. Kiểm tra độ sắc nét, color space, phông chữ, chữ UI, nút sát mép và việc screenshot có vô tình lộ dữ liệu cá nhân của người chơi/tester không.
5. Nếu thêm nhãn chú thích ngoài ảnh, ghi rõ **lớp marketing**, không giả vờ là UI tương tác trong game. Không quảng cáo “co-op” từ hình ghép nhiều người nếu build chỉ chơi một người.
6. Xuất từng ảnh theo yêu cầu thực tế của Android/iOS/PC store; lưu danh sách **tên, kích thước, ngôn ngữ, build ID, người duyệt, hash file**.

### Ma trận asset quản lý bằng chứng

| Asset ID | Mục đích | Nguồn | Ngôn ngữ | Trạng thái |
| --- | --- | --- | --- | --- |
| `icon-main-v3` | Icon ứng dụng | Artwork có quyền sử dụng | Không có chữ | Cần duyệt kích thước theo kênh |
| `shot-android-vi-01` | Android screenshot | Gameplay build `HDN-140-RC2` | `vi` | Chờ kiểm tra trên thiết bị |
| `shot-ios-en-01` | iOS screenshot | Gameplay bản build iOS cùng feature set | `en` | Chưa chụp |
| `capsule-pc-01` | PC storefront capsule | Hình minh họa được cấp quyền | Không có chữ | Chờ xác nhận license |
| `trailer-gameplay-01` | Trailer | Capture gameplay + âm thanh hợp pháp | `vi`/subtitle `en` | Chờ QA nội dung |

“Đã tạo file” **không đồng nghĩa** “được phép đăng”. Với asset từ freelancer, nhạc thương mại, stock art hoặc AI-generated imagery, đội cần có quyền sử dụng/phân phối và công bố theo yêu cầu kênh/luật áp dụng. Không xuất bản hình nhân vật, thương hiệu, UI hoặc tài khoản của bên thứ ba khi chưa có quyền.

## 4. Phân biệt những loại phiên bản thường bị nhập nhằng

Trong Unity, trường **Version** của Player Settings chỉ là một phần của câu chuyện. Một lần phát hành có thể gắn với sáu loại ID/phiên bản:

| Loại | Ví dụ cho “Hải Đăng Nhỏ” | Ai sử dụng | Lưu ý |
| --- | --- | --- | --- |
| **Public version** | `1.4.0` | Người chơi, release notes, hỗ trợ | Không đủ để phân biệt hai lần build cùng version. |
| **Release/build ID nội bộ** | `HDN-140-RC2` | QA, CI, log sự cố, artifact registry | Phải truy ngược được source commit và cấu hình build. |
| **Android versionCode** | `14002` | Android/Play để kiểm soát thứ tự bản cài | Đặt theo chính sách tăng phù hợp với mọi track/split liên quan; không đồng nhất với chuỗi Version. |
| **iOS CFBundleVersion** | `140` | iOS/Xcode/TestFlight và quản lý build | Là ví dụ dùng số nguyên theo quy ước nhóm; yêu cầu phiên bản và kênh cần kiểm tra riêng. |
| **Save schema** | `3` | Loader/migrator dữ liệu lưu | Không có lý do phải tăng mỗi lần cập nhật hình ảnh/cửa hàng. |
| **Content catalog version** | `cat-140-r2` | Addressables/CDN/patcher (nếu dùng) | Có thể thay đổi độc lập với binary; cần cơ chế cache/invalidation. |

Với game multiplayer, thêm **network protocol version** và luật tương thích client–server. Với game một người demo ở đây, **không tự gắn thêm tính năng co-op** chỉ vì bài trước của module từng nói về Netcode.

### Định danh ứng dụng không phải tên game

- **iOS:** `CFBundleIdentifier` trong app đã build và Bundle Identifier ở Xcode/Unity phải thuộc cùng app được phân phối. Nếu thay ID, hệ thống có thể coi đó là một ứng dụng khác, ảnh hưởng nâng cấp và dữ liệu lưu.
- **Android:** `applicationId` hiệu lực của Gradle variant/đóng gói dùng để xác định package; không nhầm với tên C# namespace hoặc `applicationLabel`.
- **PC:** cửa hàng như Steam có **app/depot/branch/build identity** riêng. Tên file `.exe` và tên hiển thị không thay thế ID của kênh phát hành.
- **WebGL:** URL, đường dẫn build và versioned assets quyết định bản được tải; không có “nâng cấp APK” hay code signing Xcode trên web. Cache/CDN có thể giữ bản cũ nếu tên asset/chính sách cache không đổi.

**Đừng sửa package/Bundle ID chỉ để đổi nhãn tên game.** Việc giữ hay đổi ID tác động tới kho dữ liệu, receipt và các cấu hình dịch vụ; phải có quyết định migration/phân phối riêng.

### Version, save và backend phải có khả năng tương thích

Giả sử bản `1.3.0` ghi save schema `2`, còn `1.4.0` dùng schema `3` vì thêm trường `reduceMotion`. Cần kiểm tra:

1. Bản mới **đọc được save cũ** hoặc có migration kiểm thử được; không tự tạo hồ sơ rỗng khi parse lỗi.
2. Migration **không làm mất** tiến trình, tiền/entitlement hoặc dữ liệu quan trọng và không ghi đè bản sao trước khi validate.
3. Nếu có cloud sync, cần revision/conflict strategy; phiên bản public **không** thay thế version dữ liệu.
4. Nếu có nội dung tải thêm, client phải biết catalog nào tương thích với binary; đừng để `1.3.0` tải cấu trúc level chỉ có ở `1.4.0` nếu code cũ không hiểu.
5. Nếu có online services, kiểm tra cấu hình endpoint, API version, quyền và chính sách kết thúc hỗ trợ cho client cũ trước khi mở rộng rollout.

### Số bản dựng và sự lặp lại

Một artifact có thể có cùng `1.4.0` nhưng khác `RC1`, `RC2` do sửa lỗi. Trong release registry cần:

```text
productKey=hai-dang-nho
publicVersion=1.4.0
releaseId=HDN-140-RC2
sourceCommit=<commit thật khi build>
unityVersion=<đọc từ môi trường build>
platform=Android
channel=internal-test
androidVersionCode=14002
saveSchema=3
contentCatalog=cat-140-r2
artifactName=<tệp AAB/APK thật>
artifactSha256=<hash tính trên tệp đã xuất>
```

**Không đặt giá trị hash giả trong báo cáo.** Chỉ ghi hash sau khi tính trên artifact thực đã lưu; nếu thay file sau khi duyệt, hash và release ID phải được cập nhật theo quy trình. Version hiển thị và build number phải được kiểm tra từ **artifact cuối cùng**, bởi hậu xử lý Unity/Gradle/Xcode có thể thay cấu hình so với giá trị trong Editor.

## 5. Ma trận kênh: cùng nội dung, cách đóng gói và duyệt khác nhau

Một “bản release” ở mức sản phẩm có thể tạo **nhiều artifact**. Không tải một file lên mọi kênh chỉ vì chúng cùng số version.

| Kênh ví dụ | Artifact/định danh cần kiểm tra | Đường thử trước production | Điều kiện điển hình cần xác minh |
| --- | --- | --- | --- |
| **Google Play Android** | AAB hoặc gói được hỗ trợ; `applicationId`, `versionCode`, signing/ABI/SDK. | Internal testing, closed testing hoặc track phù hợp. | Store listing, policy declarations, data safety, thiết bị, quyền truy cập, nâng cấp từ bản trước. |
| **Apple App Store iOS** | iOS app qua Xcode/đường phân phối hỗ trợ; Bundle ID, Version/Build, Team/signing/entitlements. | TestFlight (internal/external theo điều kiện chương trình). | Metadata, screenshots theo nhóm thiết bị, privacy labels, age rating, first launch và nâng cấp thực. |
| **PC qua Steam hoặc cửa hàng tương đương** | Executable + data, app/depot/build/branch ID, runtime dependency. | Beta branch/password hoặc kênh kiểm thử của nhà cung cấp. | Cài mới/cập nhật, save path, DPI/input, màn hình, kiến trúc và các yêu cầu duyệt store. |
| **PC phân phối trực tiếp** | Package/installer/zip được ký nếu chính sách yêu cầu, có checksum/URL tải. | Private link/staging download. | Installer/update/uninstall, OS cảnh báo, chữ ký, antivirus false positive, hỗ trợ người dùng. |
| **Unity WebGL trên website/CDN** | Loader/framework/Wasm/data + cấu hình compression, MIME, caching và build ID. | Staging URL độc lập với production. | HTTPS, `Content-Encoding`/`Content-Type` đúng, browser compatibility, cache-busting, audio/input sau user gesture. |

**Các track, quy tắc duyệt, yêu cầu hình ảnh, quyền riêng tư và đóng gói có thể thay đổi.** Trước khi phát hành, tra lại **chính sách hiện hành ở dashboard/tài liệu chính thức của từng kênh**. Bài không cố định pixel screenshot, số build, thời gian xét duyệt hay yêu cầu tester như thể chúng bất biến.

### Bốn lớp phân tách khi tạo artifact

1. **Nguồn:** source commit, Unity version, package lock, scene list và build scripts.
2. **Cấu hình môi trường:** API endpoint, feature flags, analytics environment, content catalog và signing **theo kênh**.
3. **Bản build:** file output, app ID, public version, numeric build code, symbols/debug settings, hashing.
4. **Phân phối:** portal/track, release notes, vùng phân phối, số người được thử, kết quả review, trạng thái rollout.

Ví dụ, một build **Android internal-test** có thể dùng server staging và log rộng hơn; đừng quảng bá artifact đó là **production** chỉ vì chạy tốt. Nếu build release dùng endpoint khác hoặc minification khác, cần QA **chính artifact thực phát hành**, không thay kết quả bằng test trên bản Debug.

### “Promote” artifact hay “build lại”?

Nếu kênh hỗ trợ promote **chính artifact đã kiểm thử** từ track thử lên track phát hành, đội có lợi thế giữ nguyên binary/hash. Nếu buộc build lại hoặc đổi signing/channel, coi đó là **artifact mới** phải xác minh tương ứng, kể cả khi cùng source commit. Một bản khác hash có thể khác resource import, scripting define, backend endpoint hoặc code stripping.

### Kênh và các trường nghiệp vụ

| Câu hỏi phải ghi trong release manifest | Ví dụ quyết định |
| --- | --- |
| Bản này dành cho ai? | QA nội bộ, beta testers hay người dùng production? |
| Có cần đăng nhập/online không? | Demo chỉ chơi offline; URL chính sách và store description phải nhất quán. |
| Khu vực/ngôn ngữ nào được mở? | `vi` và `en`, chỉ những khu vực đội có thể hỗ trợ. |
| Ai giữ quyền phát hành? | Người phụ trách release có quyền submit; lập trình viên không giữ credential cá nhân trong project. |
| Có thể rút lại không? | Kênh có thể ngừng rollout/thu hồi quyền phân phối; **thiết bị đã cập nhật không tự quay về binary cũ**. |
| Nếu bản mới gây lỗi dữ liệu? | Dừng rollout, giữ snapshot/hotfix migration và kế hoạch hỗ trợ; không xóa save khi downgrade. |

## 6. Mã hóa checklist thành một “release manifest” có thể đối chiếu

Một release manifest giúp **cùng một bản phát hành** có chứng cứ xuyên suốt giữa QA, nội dung cửa hàng và artifacts. Nó **không chứa khóa ký, password, token, provisioning private data**.

```json
{
  "productKey": "hai-dang-nho",
  "publicVersion": "1.4.0",
  "releaseId": "HDN-140-RC2",
  "sourceCommit": "<fill-from-CI>",
  "androidApplicationId": "com.example.haidangnho",
  "androidVersionCode": 14002,
  "iosBundleId": "com.example.haidangnho",
  "iosBuildNumber": 140,
  "saveSchema": 3,
  "contentCatalog": "cat-140-r2",
  "plannedChannels": [
    "android-internal",
    "ios-testflight",
    "pc-beta",
    "webgl-staging"
  ]
}
```

**Các chuỗi `com.example...` và `<fill-from-CI>` là dữ liệu mô phỏng.** Manifest trên **không sẵn sàng để submit** nếu chưa thay bằng các ID/commit/artifacts và quyền thật. Trường `iosBuildNumber` dùng số nguyên theo **quy ước nội bộ của bài**, không phải tuyên bố rằng mọi định dạng `CFBundleVersion` trên mọi hệ thống đều là integer đơn.

### Ai cập nhật phần nào?

| Vai trò | Trách nhiệm trước khóa release |
| --- | --- |
| Product/content | Duyệt mô tả, tính năng, từ ngữ, ngôn ngữ, rating answers. |
| Art/marketing | Xuất screenshot/icon/trailer đúng slot, xác minh nguồn và quyền sử dụng. |
| Unity/build engineer | Build profiles, package/Bundle IDs, phiên bản, Addressables, artifact hashes. |
| QA | Fresh/update tests trên thiết bị, P95/memory khi cần, UI/input, bug list, evidence. |
| Security/privacy/legal owner | SDK inventory, dữ liệu thu thập, chính sách và quyền sử dụng theo phạm vi dự án. |
| Release/operations | Chọn track, ký phê duyệt, publish, theo dõi và ngừng rollout/hotfix. |

Đội nhỏ có thể một người kiêm nhiều vai, nhưng nên có **checklist và người duyệt** để tránh một thay đổi ảnh marketing hoặc gói ký “đi tắt” qua kiểm thử.

## 7. C# — phát hiện sai định danh và version trước khi submit

Tạo **`ReleaseManifestRules.cs`** trong một assembly C# sử dụng được bởi Unity. Code dưới đây là **bộ kiểm tra quy tắc nội bộ** cho manifest ví dụ, không thay thế validator của Apple/Google/Steam hay bước kiểm tra metadata tại portal.

```csharp
using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

[Serializable]
public sealed class ReleaseManifest
{
    public string productKey;
    public string publicVersion;
    public string releaseId;
    public string sourceCommit;
    public string androidApplicationId;
    public int androidVersionCode;
    public string iosBundleId;
    public int iosBuildNumber;
    public int saveSchema;
    public string contentCatalog;
    public string[] plannedChannels;
}

public static class ReleaseManifestRules
{
    private static readonly HashSet<string> AllowedChannels =
        new HashSet<string>(StringComparer.Ordinal)
        {
            "android-internal",
            "android-production",
            "ios-testflight",
            "ios-production",
            "pc-beta",
            "pc-production",
            "webgl-staging",
            "webgl-production"
        };

    // Quy ước NỘI BỘ demo: public version chỉ gồm major.minor.patch;
    // numeric iOS build tăng giữa các bản theo pipeline của nhóm.
    // Không coi đây là toàn bộ quy tắc hợp lệ của các cửa hàng.
    public static List<string> Validate(
        ReleaseManifest current, ReleaseManifest previous)
    {
        var errors = new List<string>();

        if (current == null)
        {
            errors.Add("Thiếu release manifest.");
            return errors;
        }

        if (string.IsNullOrWhiteSpace(current.productKey))
            errors.Add("Thiếu productKey.");
        if (string.IsNullOrWhiteSpace(current.releaseId))
            errors.Add("Thiếu releaseId.");
        if (string.IsNullOrWhiteSpace(current.contentCatalog))
            errors.Add("Thiếu contentCatalog.");
        if (string.IsNullOrWhiteSpace(current.sourceCommit) ||
            current.sourceCommit.Contains("<"))
            errors.Add("Thiếu sourceCommit thực tế.");

        bool versionFormatOk =
            !string.IsNullOrWhiteSpace(current.publicVersion) &&
            Regex.IsMatch(current.publicVersion,
                @"^\d+\.\d+\.\d+$");
        if (!versionFormatOk)
            errors.Add("publicVersion phải là major.minor.patch.");

        if (string.IsNullOrWhiteSpace(
                current.androidApplicationId) ||
            string.IsNullOrWhiteSpace(current.iosBundleId))
            errors.Add("Thiếu application/Bundle Identifier.");

        if (current.androidVersionCode <= 0 ||
            current.iosBuildNumber <= 0)
            errors.Add("Build code/number phải dương.");
        if (current.saveSchema < 1)
            errors.Add("saveSchema phải >= 1.");

        if (current.plannedChannels == null ||
            current.plannedChannels.Length == 0)
        {
            errors.Add("Chưa chọn kênh phân phối.");
        }
        else
        {
            var unique = new HashSet<string>(
                StringComparer.Ordinal);

            foreach (string channel in current.plannedChannels)
            {
                if (string.IsNullOrWhiteSpace(channel) ||
                    !AllowedChannels.Contains(channel))
                    errors.Add("Kênh không hỗ trợ: " + channel);
                else if (!unique.Add(channel))
                    errors.Add("Trùng kênh: " + channel);
            }
        }

        if (previous != null)
        {
            if (!string.Equals(
                    current.productKey, previous.productKey,
                    StringComparison.Ordinal))
                errors.Add("productKey không khớp bản trước.");
            if (!string.Equals(
                    current.androidApplicationId,
                    previous.androidApplicationId,
                    StringComparison.Ordinal))
                errors.Add("Android applicationId đã đổi.");
            if (!string.Equals(
                    current.iosBundleId, previous.iosBundleId,
                    StringComparison.Ordinal))
                errors.Add("iOS Bundle ID đã đổi.");

            if (current.androidVersionCode <=
                previous.androidVersionCode)
                errors.Add("Android versionCode chưa tăng.");
            if (current.iosBuildNumber <=
                previous.iosBuildNumber)
                errors.Add("iOS build number chưa tăng.");
            if (current.saveSchema < previous.saveSchema)
                errors.Add("saveSchema giảm; kiểm tra migration.");
            if (string.Equals(current.releaseId,
                    previous.releaseId, StringComparison.Ordinal))
                errors.Add("releaseId bị dùng lại.");

            if (versionFormatOk &&
                Version.TryParse(previous.publicVersion,
                    out Version oldVersion) &&
                Version.TryParse(current.publicVersion,
                    out Version newVersion) &&
                newVersion.CompareTo(oldVersion) < 0)
                errors.Add("Public version giảm.");
        }

        return errors;
    }
}
```

### Những điều đoạn code **không** xác minh

- Không đối chiếu **`Info.plist` của app iOS đã ký** hay Android `versionCode` trong artifact đóng gói cuối; chúng có thể bị post-build script/Gradle variant thay đổi.
- Không xác minh chữ ký, provisioning, tài khoản phát hành, quyền icon/screenshot, địa chỉ support/privacy **có truy cập được** hoặc game thực sự hỗ trợ tiếng Anh.
- Không quyết định phiên bản `1.4.0` có vượt `1.3.9` theo mọi quy tắc kênh nếu dữ liệu không theo chuẩn `major.minor.patch` của demo. Dự án có prerelease như `1.4.0-rc.2` cần chính sách parse riêng.
- Không thay backend migration: nếu `saveSchema=3`, vẫn phải có test nâng cấp từ schema cũ, cả trên thiết bị thật.
- `AllowedChannels` là danh sách **nội bộ minh họa**, không phải danh sách đầy đủ các cửa hàng hoặc API.

### Thông tin bản đang chạy để hỗ trợ chẩn đoán

Một script nhẹ có thể log version/platform của Unity player trong **Development Build**. Tạo **`ReleaseBuildStamp.cs`**, đặt trên bootstrap scene và điền `releaseId` đúng từ CI/manifest khi build:

```csharp
using UnityEngine;

public sealed class ReleaseBuildStamp : MonoBehaviour
{
    [SerializeField] private string releaseId;
    [SerializeField] private string buildChannel;

    private void Start()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log(
            $"[RELEASE] id={releaseId} channel={buildChannel} " +
            $"app={Application.identifier} " +
            $"version={Application.version} " +
            $"unity={Application.unityVersion} " +
            $"platform={Application.platform}");
#endif
    }
}
```

Đây là dữ liệu từ **runtime player**, hữu ích để gắn crash/bug report với build, nhưng không chứng minh toàn bộ signing/capabilities cuối. Với biến thể Android có `applicationIdSuffix` hoặc cấu hình riêng, phải kiểm tra cả effective artifact/app installation. Không ghi secret, token hoặc thông tin tài khoản vào log; không để `releaseId` trong Inspector cũ khi CI đã tạo bản mới.

## 8. NUnit — kiểm chứng quy tắc bản phát hành trước khi dựng binary

Tạo **`ReleaseManifestRulesTests.cs`** trong Edit Mode test assembly có reference tới runtime assembly. Các test không gọi web/store và không cần ký ứng dụng.

```csharp
using NUnit.Framework;

public sealed class ReleaseManifestRulesTests
{
    private static ReleaseManifest CreateCandidate()
    {
        return new ReleaseManifest
        {
            productKey = "hai-dang-nho",
            publicVersion = "1.4.0",
            releaseId = "HDN-140-RC2",
            sourceCommit = "0123456789abcdef",
            androidApplicationId = "com.example.haidangnho",
            androidVersionCode = 14002,
            iosBundleId = "com.example.haidangnho",
            iosBuildNumber = 140,
            saveSchema = 3,
            contentCatalog = "cat-140-r2",
            plannedChannels = new[]
            {
                "android-internal", "ios-testflight",
                "pc-beta", "webgl-staging"
            }
        };
    }

    private static ReleaseManifest CreatePrevious()
    {
        var old = CreateCandidate();
        old.publicVersion = "1.3.0";
        old.releaseId = "HDN-130-R3";
        old.androidVersionCode = 13003;
        old.iosBuildNumber = 130;
        old.saveSchema = 2;
        return old;
    }

    [Test]
    public void Candidate_WithHigherBuildCodes_PassesLocalPolicy()
    {
        Assert.IsEmpty(ReleaseManifestRules.Validate(
            CreateCandidate(), CreatePrevious()));
    }

    [Test]
    public void AndroidCodeNotIncreasing_IsRejected()
    {
        var next = CreateCandidate();
        next.androidVersionCode = 13003;
        var errors = ReleaseManifestRules.Validate(
            next, CreatePrevious());

        Assert.That(errors, Has.Some.Contains(
            "Android versionCode chưa tăng"));
    }

    [Test]
    public void IosIdentifierChanged_BlocksUpgradeReview()
    {
        var next = CreateCandidate();
        next.iosBundleId = "com.example.othergame";

        Assert.That(ReleaseManifestRules.Validate(
            next, CreatePrevious()),
            Has.Some.Contains("iOS Bundle ID đã đổi"));
    }

    [Test]
    public void DuplicateChannelAndMissingCommit_AreRejected()
    {
        var next = CreateCandidate();
        next.sourceCommit = "<fill-from-CI>";
        next.plannedChannels =
            new[] { "ios-testflight", "ios-testflight" };

        var errors = ReleaseManifestRules.Validate(next, null);
        Assert.That(errors, Has.Some.Contains(
            "Thiếu sourceCommit"));
        Assert.That(errors, Has.Some.Contains("Trùng kênh"));
    }

    [Test]
    public void SaveSchemaRegression_IsRejected()
    {
        var next = CreateCandidate();
        next.saveSchema = 1;

        Assert.That(ReleaseManifestRules.Validate(
            next, CreatePrevious()),
            Has.Some.Contains("saveSchema giảm"));
    }
}
```

Các test tạo dữ liệu mẫu để chứng minh **cảnh báo manifest**, không phải làm thật bước kiểm tra App Store Connect, Play Console, Steamworks hoặc WebGL CDN. Một bài kiểm thử tích hợp cần build file thực và đọc thông tin **từ gói đã ký/cài**; thử version upgrade phải cài bản trước, giữ save, rồi cập nhật đúng kênh.

## 9. Preflight trước khi gửi gói cho cửa hàng hoặc mở URL production

**Mục tiêu của preflight** là bắt lỗi từ sớm: ảnh sai ngôn ngữ, versionCode không tăng, mô tả sai tính năng, ký nhầm biến thể hoặc build chạy được nhưng không giữ dữ liệu sau nâng cấp.

### Bốn cổng kiểm tra theo thứ tự

**Cổng 1 — Nội dung và nghĩa vụ của sản phẩm**

- Tên/mô tả đúng **build cụ thể**; thông tin nền tảng, offline/online, quảng cáo/mua hàng phù hợp thực tế.
- Ảnh chụp/video xuất từ gameplay đúng và các bản dịch đã duyệt; có quyền đối với hình ảnh, font, âm thanh và thương hiệu.
- Các biểu mẫu về tuổi/nội dung, quyền riêng tư, thu thập dữ liệu, SDK, quyền thiết bị và liên hệ hỗ trợ được điền theo **tính năng thực**. Nếu game có analytics/crash reporting, cần kiểm tra dữ liệu SDK gửi thực tế.
- URL hỗ trợ/chính sách mở được bằng thiết bị ngoài môi trường nội bộ. Không nhúng token hoặc số điện thoại cá nhân trong URL thử nghiệm.

**Cổng 2 — Đóng gói và định danh**

- Unity Build Profile/Settings trỏ đúng scene, scripting define, graphics target, input configuration và endpoint.
- Với **Android**: xem **merged Manifest và variant** sau build, effective applicationId/versionCode, chứng chỉ ký và các quyền được đóng gói. Với **iOS**: kiểm tra Xcode app target, Bundle ID, Team, signing, provisioning, `Info.plist`/entitlements cuối.
- Với **PC**: chạy installer/gói từ máy sạch, kiểm tra runtime dependency, file data, save path và asset bundle. Với **WebGL**: kiểm tra HTTP `Content-Encoding` cho asset nén (ví dụ Brotli), `Content-Type` của Wasm/JS/data và cache versioning.
- Ghi SHA-256 artifact thật trong registry; không dùng một đường dẫn file chung bị overwrite mà không đổi hash.

**Cổng 3 — Thiết bị và dữ liệu**

- **Cài mới** và **nâng cấp từ bản trước** là hai ca riêng; giữ lại snapshot dữ liệu gốc để retest.
- Chạy trên những thiết bị/màn hình/OS nằm trong phạm vi hỗ trợ; thử nút sát mép và orientation, phím/chuột/touch/gamepad và âm thanh sau thao tác đầu tiên.
- Chạy scenario chung cho P95 frame time, memory, startup, scene transition; log `releaseId`, `publicVersion`, platform, thiết bị và build variant.
- Kiểm tra đường mất kết nối, hủy request, background giữa scene load, không gây giao dịch trùng hay ghi mất save.

**Cổng 4 — Điều phối và bằng chứng**

- Tài liệu release notes, ảnh, metadata, kênh và thời điểm đều gắn với **cùng releaseId**.
- QA gửi PASS/FAIL/BLOCKED kèm evidence; release owner chỉ approve khi các lỗi blocker được giải quyết hoặc có quyết định rủi ro chính thức phù hợp.
- Có cách **ngừng rollout**, cảnh báo người dùng, sửa backend/remote config khi an toàn, và bản hotfix đã chuẩn bị đường QA.
- Khả năng rollback phải được mô tả **đúng theo kênh**: không hứa rằng mọi thiết bị đã nâng cấp sẽ tự quay về binary cũ.

### Bản kiểm tra theo nền tảng

| Hạng mục | iOS | Android | PC | WebGL |
| --- | --- | --- | --- | --- |
| Tên/version trong bản cài cuối | Bundle ID/CFBundleVersion | applicationId/versionCode | App ID, version, depot/installer | URL/build ID và asset hashes |
| Chữ ký/cấp quyền | Xcode Team/provisioning/entitlements | Keystore/signing lineage | Theo chính sách phân phối/chứng chỉ code signing | HTTPS và cấu hình máy chủ |
| Cài mới/cập nhật | Thiết bị thật, đường thử TestFlight/app | Thiết bị thật, store track/update | Branch/installer update và save path | Cold load, reload, CDN cache |
| Hình ảnh | Screenshot cho nhóm thiết bị của kênh | Screenshot/graphic của track | Capsule/hero và gameplay | Header/thumbnail + trang web |
| Quyền riêng tư/nội dung | Khai báo theo app/store | Data safety/policy theo app/store | Policy và luật/nhà cung cấp tương ứng | Cookie/storage/analytics/privacy |
| Chặn phát hành khi thiếu | Metadata/signing/QA | Manifest/signing/version/QA | Depot/config/QA | Headers/cache/binary content/QA |

Một bản iOS có chữ ký hợp lệ có thể vẫn bị từ chối do nội dung store, quyền SDK hay crash khi mở. Ngược lại, ảnh đẹp và mô tả đúng cũng không sửa được bản Android ký sai. **Các cổng kiểm tra độc lập nhưng cùng dẫn tới quyết định phát hành.**

## 10. Phát hành có kiểm soát, ghi trạng thái và xử lý khi có sự cố

Sau khi nội bộ/beta đạt, nhóm có thể mở rộng người dùng theo **những cơ chế được kênh hỗ trợ** (phased/staged rollout, release tracks, beta branch, progressive traffic hoặc CDN release switch). Không giả định mọi cửa hàng đều cho chọn chính xác tỷ lệ rollout hay thu hồi tức thì.

### Những trạng thái hữu ích cho một release

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> ContentReady: Metadata/images approved
    ContentReady --> BuildReady: Artifacts verified
    BuildReady --> InTesting: Internal/beta deployment
    InTesting --> ReadyForReview: QA and policy pass
    ReadyForReview --> InReview: Submit
    InReview --> Blocked: Rejected/needs change
    InReview --> RollingOut: Approved + scheduled release
    RollingOut --> Released: Expansion gates pass
    RollingOut --> Paused: Incident or gate fails
    Paused --> InTesting: Hotfix/retest
    Blocked --> ContentReady: Correct and reapprove
    Released --> Monitoring
```

**Lưu ý về thời điểm:** trạng thái `InReview` không phải kênh nào cũng có (ví dụ WebGL tự host), và `Paused` có thể chỉ dừng **người nhận bản mới**, không thể hủy việc cài của người đã nhận. Với nhiều kênh, **cùng public version có nhiều trạng thái phân phối khác nhau**; release registry phải ghi theo platform + track.

### Tiêu chí mở rộng: phải xác định **trước** khi nhìn dữ liệu

Ví dụ nhóm tự chọn các ngưỡng dưới đây cho lần thử `1.4.0` (không phải chuẩn của Apple/Google/Unity):

| Tín hiệu | Ngưỡng thử nội bộ | Nguồn |
| --- | --- | --- |
| Crash-free sessions | **≥ 99,5%** trong cửa sổ quan sát được định nghĩa | Crash reporting/analytics đã cấu hình và được phép sử dụng. |
| P95 frame time trên nhóm thiết bị mục tiêu | **≤ 33,3 ms** theo kịch bản đo đã thống nhất | Unity Profiler và profiler/device telemetry tương ứng. |
| Bảo toàn save trên tuyến update | **100% ca upgrade bắt buộc đạt** | Hồ sơ trước/sau và log migrate trên thiết bị. |
| Khởi động và tải scene | Không có lỗi blocker/crash; thời gian mục tiêu được định nghĩa theo project | Player logs, timing, bug reports. |
| Nội dung/metadata | **100% slot bắt buộc được duyệt** | Checklist của từng cửa hàng và người phụ trách. |

**Crash-free sessions không đồng nghĩa crash-free users.** Nếu một người mở 10 phiên rồi crash một lần, phép đo theo sessions khác phép đo theo users; phải ghi **định nghĩa, mẫu số, cửa sổ thời gian và nguồn dữ liệu**. Với mẫu ít, tỷ lệ đẹp chưa bảo đảm sẽ giữ nguyên ở production; quyết định phải xét khoảng tin cậy, thiết bị/OS phân bố và loại lỗi.

### Một ví dụ đọc tín hiệu mà không vội suy nguyên nhân

Giả sử trong hai lượt thử **độc lập** của kênh beta:

| Lượt | Phiên không crash / tổng | Crash-free sessions | P95 | Save upgrade | Quyết định minh họa |
| --- | ---: | ---: | ---: | --- | --- |
| **Beta A** | 997 / 1.000 | **99,7%** | 29 ms | Các ca bắt buộc đạt | Đạt ba chỉ số **trong mẫu thử**, tiếp tục đánh giá điều kiện còn lại. |
| **Beta B** | 991 / 1.000 | **99,1%** | 35 ms | Có một hồ sơ không được bảo toàn | **Dừng mở rộng**, điều tra cả crash/hiệu năng/save. |

Với Beta B: **99,1% < 99,5%**, **35 ms > 33,3 ms** và **một ca save lỗi làm tiêu chí 100% không đạt**. Không cộng 997 và 991 để tuyên bố một lượt đã đạt; cũng không kết luận crash gây P95 cao chỉ vì hai tín hiệu cùng xấu.

### Nếu phát hành gặp lỗi

1. **Dừng mở rộng hoặc tắt đường phát hành đang có rủi ro** nếu kênh cho phép. Ghi thời điểm và phạm vi affected builds.
2. **Giữ bằng chứng**: releaseId, artifact hash, crash signature, OS/thiết bị, log, request ID không nhạy cảm, bước tái hiện.
3. Xác định lỗi nằm ở **binary**, nội dung cập nhật từ xa, metadata/cửa hàng, hạ tầng backend hay dữ liệu save. Mỗi loại có đường sửa khác nhau.
4. Nếu sửa bằng **remote config/feature flag**, chỉ áp dụng khi tính năng đã được thiết kế an toàn và không cần schema mới; không dùng flag để lách nghĩa vụ duyệt hoặc kích hoạt tính năng chưa được phép.
5. Với lỗi cần binary hotfix, **tăng build code/number theo kênh**, tạo artifact mới, QA lại tuyến cài mới/nâng cấp và submit lại.
6. Nếu có mất dữ liệu, **giữ bản sao/backup**, tạm dừng thao tác ghi nguy hiểm, lên kế hoạch phục hồi; đừng “rollback” về app cũ có thể không đọc được save schema mới.
7. Sau sửa, mở lại theo đợt có kiểm soát và quan sát metric theo **releaseId/track/platform**, không chỉ theo phiên bản hiển thị.

**Rollback nội dung web/CDN khác downgrade mobile app.** Có thể trỏ web tới artifact cũ sau khi kiểm tra cache/data compatibility; một APK/iOS app đã update thường không thể tự động quay về bản cũ chỉ vì đội chuyển track. Chính sách hỗ trợ/hotfix phải được tính ngay từ đầu.

## 11. Sau phát hành: release notes, hỗ trợ và quan sát đúng phiên bản

Sau khi bản đã đến tay người dùng, hồ sơ phát hành còn phục vụ **giải thích thay đổi, xử lý yêu cầu hỗ trợ và quyết định có nên mở rộng tiếp**.

### Release notes không nên là bản sao mô tả sản phẩm

Mô tả cửa hàng trả lời “game này là gì?”, còn **release notes** trả lời “bản này thay đổi điều gì?”. Với game ví dụ:

```text
Hải Đăng Nhỏ — 1.4.0 (bản nháp, chờ QA)

- Điều chỉnh bố cục của một số câu đố ánh sáng.
- Bổ sung tùy chọn giảm chuyển động trong Cài đặt
  (chỉ công bố sau khi đã có trong build và kiểm thử đạt).
- Sửa lỗi giao diện bị che ở mép màn hình trên một số tỷ lệ.

Thông tin hỗ trợ: [liên kết chính thức đã xác minh]
```

Đừng thêm “sửa mọi lỗi hiệu năng” nếu chỉ đo một thiết bị, hoặc “đã có cloud save” nếu chưa đưa vào build. Khi phát hành theo từng đợt/kênh, release notes phải đúng **artifact thực được người dùng tải**; nếu `RC2` sửa khác `RC1`, cần ghi rõ bản được promote.

### Khả năng truy dấu từ một báo lỗi

Một ticket hỗ trợ tối thiểu cần biết:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| Release ID | `HDN-140-RC2` | Phân biệt hai bản cùng `1.4.0`. |
| Public version / build code | `1.4.0` / Android `14002` | So đúng build đã cài. |
| Nền tảng/kênh | Android internal test | Biết endpoint/signing/cấu hình nào được dùng. |
| Thiết bị/OS (không nhận dạng cá nhân) | Mẫu máy thử và OS được cung cấp tự nguyện | Tái hiện lỗi tương thích. |
| Bước tái hiện | Mở level 2 → Pause → về nền → quay lại | Tìm nguyên nhân cụ thể. |
| Crash ID / log đã khử dữ liệu nhạy cảm | Mã sự cố, timestamp, stack trace phù hợp | Ghép telemetry mà không cần trích toàn bộ hồ sơ cá nhân. |
| Loại tác động | Crash, mất save, lỗi UI, mua hàng, mismatch metadata | Quyết định mức ưu tiên và người xử lý. |

**Không gửi khóa ký, token auth, toàn bộ save chứa dữ liệu cá nhân, identifier thiết bị cố định hoặc hình ảnh phòng/giọng nói người dùng chỉ để debug.** Crash reporting/analytics cần giới hạn dữ liệu, thời gian lưu, quyền truy cập và disclosure/consent theo chính sách áp dụng. Không kích hoạt SDK telemetry ở build production mà chưa kiểm tra các biểu mẫu quyền riêng tư.

### Một bảng điều hành đơn giản

| Mốc | Cần xác nhận | Người phụ trách |
| --- | --- | --- |
| Trước internal/beta | Manifest/ảnh/metadata đã khóa, build đã được ký và đăng tải đúng track. | Release + build engineer. |
| Sau đợt beta đầu | Crash-free sessions, P95/memory, save upgrade, lỗi thiết bị/OS. | QA + engineer. |
| Trước mở rộng | Điều kiện gate đạt; known issues/mitigation được duyệt; support sẵn sàng. | Release owner. |
| Khi xuất hiện blocker | Dừng mở rộng; giữ bằng chứng; công bố hướng dẫn nếu ảnh hưởng người chơi. | Incident owner. |
| Sau hotfix | Build mới được kiểm tra, metadata/release notes cập nhật, theo dõi kết quả riêng theo release ID. | QA + release + support. |

Nếu phát hành đồng thời nhiều nền tảng, **không bắt buộc đẩy cùng phút**. Có thể một kênh được duyệt trước kênh khác. Khi backend dùng chung, giữ tương thích với các client cũ trong khoảng thời gian chuyển tiếp hoặc khóa tính năng có điều kiện. Không quảng cáo crossplay/đồng bộ nếu hai kênh chưa có phiên bản thực sự tương thích.

## 12. Bài thực hành: chốt hồ sơ “Hải Đăng Nhỏ” phiên bản 1.4.0

### Bối cảnh và bộ dữ kiện

Đội có một game Unity 2D giải đố một người. Bản **`1.3.0`** đã được phát hành thử; bản **`1.4.0`** bổ sung lựa chọn giảm chuyển động và cập nhật nội dung màn. Nhóm đang chuẩn bị `HDN-140-RC2` cho **Android internal**, **iOS TestFlight**, **PC beta** và **WebGL staging**. Không có tính năng chơi hợp tác trong build.

| Thông số | Bản trước | Bản dự kiến |
| --- | --- | --- |
| Public version | `1.3.0` | `1.4.0` |
| Release ID | `HDN-130-R3` | `HDN-140-RC2` |
| Android applicationId | `com.example.haidangnho` | **Giữ nguyên** |
| Android versionCode | `13003` | `14002` |
| iOS Bundle ID | `com.example.haidangnho` | **Giữ nguyên** |
| iOS build number (quy ước nhóm) | `130` | `140` |
| Save schema | `2` | `3`, có migration từ `2` |
| Content catalog | `cat-130-r3` | `cat-140-r2` |
| Tiếng trong game/listing | `vi`, `en` | `vi`, `en` sau kiểm thử bản dịch |
| Kênh mục tiêu | Các kênh thử tương ứng | Android internal, iOS TestFlight, PC beta, WebGL staging |

**Các ca bên dưới độc lập:** mỗi ca bắt đầu từ bộ dữ kiện chung, thay **một điều kiện** để đưa ra quyết định. Không mang lỗi đổi Bundle ID ở ca B sang ca C hay coi beta B là cùng phiên với beta A.

### Phần A — Chuẩn bị metadata và artwork

1. Viết tên, mô tả ngắn/dài, điểm nổi bật, release notes cho `vi` và `en`; đánh dấu rõ tính năng đã có/đang thử. Không đưa “co-op” vào thông điệp vì game demo chỉ chơi một người.
2. Tạo danh sách icon, ảnh gameplay, trailer/capsule theo **slot thực tế** của Android/iOS/PC/WebGL. Kiểm tra quyền hình, nhạc và font.
3. Gắn **sourceBuildId** cho từng screenshot; ảnh từ `RC1` phải được kiểm tra lại nếu `RC2` đã sửa UI/gameplay. Ghi asset nào đủ chuẩn, asset nào cần chụp lại.
4. Kiểm tra các URL support/privacy thật trên máy ngoài nội bộ; nếu còn placeholder, đánh dấu **BLOCKED** trước submit.
5. Chuẩn hóa release manifest với product key, source commit thật, version/build codes, save schema và channels. Chạy NUnit, rồi so các field trong **artifact cuối**, không chỉ JSON.

### Phần B — Bốn ca thay đổi độc lập

**Ca A — Manifest chuẩn:** cả Android versionCode `14002 > 13003`, iOS build `140 > 130`, Bundle/application ID giữ nguyên, save schema tăng `2 → 3` và có test migration. `ReleaseManifestRules.Validate` sẽ trả gì nếu mọi trường khác đầy đủ?

**Ca B — Đổi nhầm định danh:** sau export Xcode, Bundle ID hiệu lực của app lại là `com.example.haidangnho.beta`, trong khi bản cũ là `com.example.haidangnho`. Có được đánh dấu “upgrade đã đạt” và nộp thẳng production không? Cần sửa/kiểm tra ở đâu?

**Ca C — Hình ảnh và mô tả sai:** screenshot tiếng Việt được chụp từ `HDN-140-RC1` trước khi thay UI. Bản `RC2` đã đổi bố cục, nhưng metadata vẫn dùng ảnh cũ và mô tả “chơi hợp tác hai người”. Trường hợp này thuộc lỗi nào và có được phép submit không?

**Ca D — WebGL phân phối sai asset:** trang staging báo `1.4.0`, nhưng browser vẫn tải **`cat-130-r3`** từ cache/CDN, trong khi manifest yêu cầu **`cat-140-r2`**. Có đủ cơ sở gọi bản WebGL “đã được cập nhật” không? Cần kiểm tra những gì khi tải lại?

### Phần C — Hai lượt đo rollout độc lập

Nhóm áp tiêu chí **crash-free sessions ≥ 99,5%**, **P95 ≤ 33,3 ms**, và **không có lỗi mất tiến trình trong các ca upgrade bắt buộc**. Số liệu mô phỏng:

| Lượt | Phiên không crash / tổng | P95 | Nâng cấp save |
| --- | ---: | ---: | --- |
| Beta A | **997 / 1.000** | **29 ms** | Các ca bắt buộc đạt |
| Beta B | **991 / 1.000** | **35 ms** | Có một ca mất dữ liệu |

Hãy tính tỷ lệ crash-free sessions, phân loại từng tiêu chí và chọn một hành động: tiếp tục đánh giá/mở rộng có điều kiện, hay dừng mở rộng để điều tra. Không suy ra nguyên nhân crash từ P95 hoặc kết luận “production an toàn” từ mẫu thử ngắn.

### Bảng tự đối chiếu

| Ca | Kết quả đúng |
| --- | --- |
| **A** | Các rule của manifest ví dụ **PASS** nếu commit thật/kênh hợp lệ và giữ các trường khác đúng. Vẫn cần kiểm tra signing, migration, metadata, ảnh và device QA. |
| **B** | **BLOCKED** đường nâng cấp iOS: effective Bundle ID sai; sửa Unity/Xcode/post-build settings, tạo artifact mới, xác minh app identity/signing và cài đè bản trước trên máy thử. |
| **C** | **BLOCKED** duyệt nội dung: screenshot không phản ánh UI mới; mô tả co-op sai tính năng. Chụp lại/duyệt ảnh và sửa mô tả, cập nhật asset manifest. |
| **D** | **FAIL** xác minh WebGL mới: `cat-130-r3` không phải `cat-140-r2`; kiểm tra file hashes, URL, HTTP cache headers, CDN purge/versioning và service worker/IndexedDB khi liên quan; cold load rồi reload lại. |
| **Beta A** | \(997/1000=99{,}7\%\) **đạt ngưỡng tỷ lệ**, P95 **29 ≤ 33,3 ms**, ca upgrade đạt. Có thể **tiếp tục đánh giá các gate khác**, chưa tự động bảo đảm production. |
| **Beta B** | \(991/1000=99{,}1\%\) **thấp hơn 99,5%**, P95 **35 > 33,3 ms**, có mất save ⇒ **dừng mở rộng**, điều tra và retest. |

Không lấy **`1.4.0`** trong UI làm bằng chứng rằng người chơi đã tải đúng binary, content catalog và metadata. Luôn đối chiếu **releaseId/build code/hash**, nguồn dữ liệu thật và trạng thái phê duyệt của kênh.

## 13. Các lỗi thường gặp và cách xử lý trước khi người dùng gặp phải

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
| --- | --- | --- |
| Store description quảng cáo tính năng chưa có | Marketing dựa trên roadmap, không đối chiếu build thật. | Feature matrix theo release ID, QA duyệt mô tả và thay nội dung sai. |
| Ảnh trên store khác UI khi cài game | Screenshot từ build cũ, thiết bị/locale khác, mock chưa được gắn nhãn. | Gắn `sourceBuildId`, chụp lại bản mới, kiểm tra trên thiết bị và ngôn ngữ thật. |
| Icon bị cắt, mờ hoặc không hiện | Sai tỷ lệ/alpha/safe inset, asset không đúng slot/cấu hình. | Xem preview từng kênh, mask, kích thước và cách sinh icon trong Unity/Xcode/Android. |
| Metadata `en` nhưng game vẫn hiện chữ `vi` | Locale listing và locale runtime không khớp; thiếu font/bản dịch. | Test cả store listing lẫn UI game, font và fallback trên thiết bị. |
| Android versionCode bị từ chối hoặc update lỗi | Code không tăng, nhầm product flavor, signing lineage khác. | Đối chiếu effective versionCode, applicationId, merged manifest, signing và đường nâng cấp. |
| iOS cài song song với ứng dụng cũ | Bundle ID đã đổi, app target/post-build script khác. | So effective `CFBundleIdentifier`, Team, distribution route và app đã build. |
| iOS build chạy Debug nhưng bản phân phối lỗi | Khác provisioning, entitlements, optimization, stripping hoặc SDK permissions. | Kiểm tra **build configuration và artifact phát hành thực**, không dùng Debug thay. |
| PC beta chạy được nhưng production thiếu DLL/data | Depot/installer manifest khác, dependency chưa được đóng gói. | Cài từ kênh test trên máy sạch, kiểm tra depot/files và runtime dependencies. |
| WebGL reload vẫn chạy bản cũ | HTML/service worker/CDN/data cache giữ artifact cũ. | Versioned URLs/hashes, response headers, cold reload và kiểm tra build ID trong runtime. |
| WebGL Brotli tải lỗi | Máy chủ trả body nén nhưng thiếu `Content-Encoding: br` hoặc sai MIME. | Kiểm tra response GET thực, `Content-Encoding`, `Content-Type`, không tin đuôi `.br` một mình. |
| Hệ thống analytics không có số crash | SDK chưa bật, người dùng không đồng ý, network fail hoặc instrumentation thiếu. | Ghi **không có dữ liệu** chứ không tự coi 100% crash-free. |
| Sau update mất save dù bản cũ hoạt động | Schema migration, path/container, cloud revision hoặc ghi đè khi background. | Sao lưu hồ sơ gốc, retest đường nâng cấp, log read/migrate/write và xử lý xung đột. |
| Tắt staged rollout nhưng lỗi vẫn xuất hiện | Người dùng đã nhận bản mới, caches/backend còn thay đổi. | Xác định nhóm đã cài, phát thông báo/hotfix hoặc safe feature flag; không hứa downgrade tự động. |
| Hai artifact có cùng version nhưng báo lỗi khác | Khác build ID/hash, environment flag hoặc hậu xử lý theo kênh. | So release manifest, commit, artifact hash, symbols và runtime log. |
| Đội không biết ai có quyền nộp bản mới | Thiếu owner/approval hoặc chia sẻ credentials tùy tiện. | Chỉ định release owner và quyền theo vai trò, kiểm toán thao tác, không lưu secret trong Git/bài học. |

### Một checklist “Release Ready” gọn để ký duyệt

1. [ ] **Product:** tên, mô tả, tính năng, địa chỉ hỗ trợ, privacy/rating/disclosures chính xác theo build.
2. [ ] **Assets:** icon/screenshot/trailer đúng slot/ngôn ngữ, có quyền sử dụng, source build được ghi và ảnh được duyệt.
3. [ ] **Versions:** public version, release ID, source commit, Android/iOS build codes, save schema, catalog và protocol (nếu có) được đối chiếu.
4. [ ] **Artifacts:** file/variant theo platform/track, signing, package/Bundle ID, checksum và thông tin build thực tế trùng release manifest.
5. [ ] **Testing:** fresh install, in-place update, input/audio/UI/safe area, scene load, offline behavior và thiết bị đích được thử.
6. [ ] **Operations:** tiêu chí mở rộng, crash/hiệu năng, dữ liệu save, owner, incident plan và hỗ trợ người dùng đã có.
7. [ ] **Distribution:** bản đang nộp đúng kênh, vùng, ngôn ngữ, track và trạng thái review; không nhầm beta với production.
8. [ ] **Handoff:** log/ảnh/artifact IDs đã lưu đúng nơi, không đính kèm khóa ký hoặc thông tin người dùng không cần thiết.

Nếu một mục bắt buộc còn trống, đánh dấu **BLOCKED** kèm owner và việc cần hoàn thành. Không tích checkbox chỉ vì chưa phát hiện vấn đề.

## 14. Câu hỏi tự kiểm tra

1. Vì sao một Unity build chạy được vẫn có thể chưa sẵn sàng phát hành?
2. `productKey`, tên hiển thị và Bundle Identifier có bắt buộc là cùng một chuỗi không?
3. `publicVersion=1.4.0` đã đủ để xác định đúng artifact `RC1` hay `RC2` chưa?
4. Android `versionCode`, iOS `CFBundleVersion` và Unity Player Version khác nhau ở vai trò nào?
5. Save schema có cần tăng mỗi lần phát hành một ảnh/icon mới không?
6. Vì sao không nên quảng bá “chơi hợp tác hai người” nếu mới chỉ có trong roadmap?
7. Một screenshot của bản `RC1` có được dùng ngay cho `RC2` sau khi UI đổi bố cục không?
8. Bằng chứng tối thiểu nào giúp xác minh ảnh/gameplay thực, ngôn ngữ và quyền sử dụng?
9. Khác biệt giữa TestFlight, Android internal track, PC beta branch và WebGL staging URL?
10. Tại sao không nên so bản Debug có Deep Profile với bản Release để quyết định FPS production?
11. Khi Android applicationId hoặc iOS Bundle ID đổi, vì sao phải dừng và kiểm tra đường nâng cấp?
12. Nếu WebGL hiển thị Version `1.4.0` nhưng CDN trả catalog `cat-130-r3`, có thể coi bản mới đúng chưa?
13. Trong dữ liệu Beta A, `997/1000` có phải **100% crash-free** không?
14. Beta B có `991/1000`, P95 35 ms và một ca mất save: có được mở rộng rollout không?
15. Tại sao “dừng rollout” không đồng nghĩa các máy đã cài bản mới sẽ tự quay về bản cũ?
16. Vì sao crash reporting cần chỉ rõ mẫu số, phạm vi thời gian và quy định dữ liệu/consent?
17. Nội dung cửa hàng, release notes và build artifacts nên liên kết bằng những ID nào?
18. Sau khi hotfix, chỉ cần thay chữ trong release notes hay cần tạo artifact/test lại?

**Gợi ý đáp án:** (1) Còn metadata, nội dung, ký, quyền, kênh, QA và vận hành. (2) Không; chúng có vai trò riêng. (3) Không, cần release ID/commit/hash. (4) Public version hiển thị cho người dùng, numeric build để quản lý thứ tự/định danh bản theo kênh. (5) Không, chỉ theo thay đổi hợp đồng dữ liệu lưu. (6) Quảng cáo sai bản build. (7) Cần kiểm tra và thường chụp lại nếu ảnh không phản ánh UI mới. (8) Build ID, nền tảng/locale, nguồn asset, quyền cấp phép và phê duyệt. (9) Các đường phân phối thử theo từng nền tảng, có artifact và quy tắc khác nhau. (10) Instrumentation và build configuration làm khác chi phí. (11) Có thể thành app khác, mất đường cài đè/save. (12) Chưa; phải kiểm tra cache, versioned content và binary/metadata. (13) Không, **99,7%**. (14) **Không**, vi phạm cả ba ngưỡng. (15) Không có cơ chế downgrade đồng loạt tự động chỉ vì dừng phân phối. (16) Tránh diễn giải sai và bảo vệ người dùng. (17) Product key, public version, release ID, source commit, artifact hash, app IDs và content catalog. (18) Cần xác minh lại artifact thực, version/build, đường cập nhật và QA liên quan.

## Kết luận

Chuẩn bị phát hành Unity là công việc kết nối **thông tin sản phẩm, hình ảnh đúng gameplay, định danh phiên bản, artifact theo từng nền tảng và trách nhiệm vận hành**. Một bộ metadata đẹp không thay thế kiểm thử trên thiết bị; một bản build chạy tốt cũng không chứng minh nội dung cửa hàng, signing, nâng cấp save và cache phân phối đã đúng. Hãy tạo **release manifest có dấu vết**, phân biệt **public version** với **build number, save schema và content version**, gắn ảnh với build nguồn, kiểm tra riêng Android/iOS/PC/WebGL và dùng checklist trước khi submit. Sau khi lên kênh, chỉ mở rộng khi **tiêu chí crash, hiệu năng và bảo toàn dữ liệu** được đo và đạt theo phạm vi đã định; nếu có blocker, dừng mở rộng, thu bằng chứng và retest. Làm được những bước đó, nhóm phát triển có thể biến một Unity build thành **một phiên bản phát hành nhất quán, có thể xác minh và có phương án hỗ trợ người chơi khi sự cố xảy ra**.




