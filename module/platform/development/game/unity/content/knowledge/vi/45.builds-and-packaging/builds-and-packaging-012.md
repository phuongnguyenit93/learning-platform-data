# Tạo bản Android thử nghiệm và kiểm tra nâng cấp trên thiết bị đang có dữ liệu lưu

## Mục tiêu học tập

Một bản Android có thể **build thành công, cài thành công và chạy được trên máy mới**, nhưng vẫn thất bại khi được cài **đè lên phiên bản cũ đang có dữ liệu người chơi**. Rủi ro thường nằm ở `applicationId`, chữ ký, `versionCode`, biến thể bản dựng, cấu trúc save, quá trình migrate, thời điểm ứng dụng bị đưa về nền và các lỗi chỉ xuất hiện sau một thời gian chạy trên thiết bị.

Bài thuộc chương **Build và đóng gói**, module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject/prefab, hành vi C#/MonoBehaviour, vật lý, đồ họa, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **tạo bản Android thử nghiệm có thể truy vết**, giữ nguyên dữ liệu khi nâng cấp và quyết định phát hành dựa trên bằng chứng. iOS và WebGL được đối chiếu như các tuyến kiểm tra bổ sung của cùng bản phát hành, không thay thế trọng tâm Android.

**Tình huống xuyên suốt — `kiem-thu-ban-dung`, “Kiểm tra bản phát hành trên thiết bị”:** bản **41** có hồ sơ đã mở **3 màn**, giữ **20 pha lê**. Bản **42** bổ sung lựa chọn **giảm chuyển động**. Có **hai tuyến độc lập**: **cài mới bản 42** và **nâng cấp trực tiếp 41→42**. Cùng cảnh, đường đi và độ sáng màn hình khi so hiệu năng. Dữ liệu hiệu năng dưới đây là **mẫu giả lập để học cách quyết định**, **không phải số đo Unity Profiler của một thiết bị thật**.

Sau bài học, bạn có thể:

1. Phân biệt **APK, AAB, Gradle export, Development Build và bản kiểm tra gần production**.
2. Lập manifest của bản build: Unity/engine version, package ID, `versionCode`, chữ ký, ABI, graphics API, build variant và hash artifact.
3. Kiểm đúng **merged AndroidManifest.xml** thay vì chỉ nhìn template từ Unity.
4. Cài mới và cài đè bản Android **mà không vô tình xóa dữ liệu gốc**.
5. Viết kiểm tra/migration save có schema và đối chiếu checkpoint **3 màn/20 pha lê**.
6. Ghi **frame time P95**, bộ nhớ đỉnh, trạng thái nhiệt do hệ thống báo nếu có, và loại bỏ suy đoán nguyên nhân.
7. Kiểm UI sát mép sau xoay, app background/resume khi đang tải scene, âm thanh và input.
8. Đối chiếu chứng cứ iOS/Xcode và WebGL/Brotli/HTTP cache khi bản phát hành có thêm các target này.
9. Ra quyết định **PASS / BLOCK / RECHECK** theo ngưỡng và lưu hồ sơ QA có thể tái hiện.

> **Điểm quyết định:** build thành công không đồng nghĩa nâng cấp thành công. **Không được đánh đổi tiến trình người chơi để lấy một bản build chạy nhanh.** Khi còn lỗi nghiêm trọng, tạm dừng mở rộng phân phối và giữ bản sao hồ sơ 41 để kiểm lại.

---

## 1. Ba cấp độ kiểm tra của một bản phát hành

| Cấp độ | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| **Build integrity** | Artifact có đúng target, cấu hình, plugin, package và ký không? | Unity build log, Build Profile, manifest đã merge, Gradle variant, artifact hash. |
| **Install/upgrade integrity** | Cài mới có chạy? Cài đè có giữ nguyên dữ liệu? | Android install logs, app IDs/signing/version, checkpoint save trước–sau. |
| **Runtime quality** | 20 phút sau còn mượt, không quá bộ nhớ, điều khiển đúng? | P95 từng cửa sổ thời gian, memory peak, log, UI/input/audio/device evidence. |

Chúng **không thay thế nhau**. Ví dụ một APK được ký đúng có thể vẫn làm mất 10 pha lê vì code deserialize/migration mới ghi đè `crystals`. Một bản có Save đúng có thể bị tụt P95 phút 20 vượt ngân sách.

### Ghi “41” và “42” cho đúng

Trong bối cảnh học, **41 và 42 là nhãn bản phát hành**, không mặc nhiên bằng:
- `Application.version`, chẳng hạn `1.4.1` / `1.4.2`;
- Android `versionCode`, một số nguyên tăng dần;
- save `schemaVersion` (có thể giữ nguyên nếu format không đổi);
- Gradle `debug` / `release` variant;
- mã Unity 6 như `6000.0.x`.

Trong hồ sơ bản build, **ghi riêng từng giá trị**. Nếu muốn dùng Android version codes 41 và 42 trong lab, đó là một *quy ước minh họa cần cấu hình đúng*, không phải Unity tự suy ra từ tên “Bản 42”.

## 2. Khóa điều kiện kiểm thử trước khi đo

### 2.1. Ma trận hai tuyến độc lập

| Tuyến | Điểm bắt đầu | Thao tác | Điều kiện PASS |
| --- | --- | --- | --- |
| **F — Fresh install** | Thiết bị/profile kiểm thử **không có dữ liệu app**; không mượn profile 41 gốc. | Cài 42, mở game, đi đúng scene/đường đi, bật/tắt giảm chuyển động. | Không crash, save mới hợp lệ, UI/input/audio đúng; P95/bộ nhớ đạt ngưỡng. |
| **U — Upgrade** | Cài 41 cùng application identity và tạo hồ sơ **3 màn, 20 pha lê**; chụp bản sao được phép. | **Cài đè 42 không uninstall/clear data**, mở app, kiểm checkpoint trước khi chơi tiếp. | Vẫn **3 màn, 20 pha lê**, có setting giảm chuyển động, không crash; P95/bộ nhớ đạt ngưỡng. |

**Tuyệt đối không chạy tuyến F trên chính thiết bị/profile đang giữ bản gốc U** nếu việc cài mới cần uninstall/xóa dữ liệu. Dùng thiết bị khác, user/profile khác hoặc backup phục hồi được để tách hai tuyến. Nếu có cloud-save, điều khiển và ghi trạng thái đăng nhập/sync trước–sau; nếu không, đồng bộ cloud có thể che một lỗi migration local.

### 2.2. Các điều kiện phải cố định hoặc ghi lại

- **Cùng scene, đường di chuyển, số lần mở menu, mục tiêu và khoảng thời gian chạy**; nếu game ngẫu nhiên, cố định seed hoặc replay hợp lệ.
- **Cùng độ sáng** và trạng thái cắm sạc (hoặc ít nhất ghi chúng), quality level, FPS cap, graphics API/refresh mode.
- **Cùng nhiệt độ môi trường ban đầu** nếu có khả năng kiểm, tình trạng nền của máy, tình trạng pin và mức công suất.
- **Mỗi bản build**: engine version, `Application.version`, package/build number, build profile, Development vs Release, backend/IL2CPP, ARM64/ABI, signing identity, artifact SHA-256.
- **Mỗi lần chạy**: mã thiết bị nội bộ **Android A/B, iOS C**, OS/version, số lần chạy, tuyến F/U, phút đo, lỗi, log, trạng thái nhiệt do thiết bị báo (nếu có).
- Không dùng `SystemInfo.deviceUniqueIdentifier` hoặc serial thật trong báo cáo chia sẻ nếu không cần. **Mã thiết bị giả danh** đủ để ghép số liệu và vẫn tôn trọng riêng tư.

**So sánh P95** phải cùng phương pháp lấy mẫu; không so một trace Player Development Build với FPS overlay từ bản Release rồi kết luận tiến bộ chính xác.

## 3. Đọc ngân sách: P95, memory và tính toàn vẹn save

### 3.1. Dữ liệu học tập từ `kiem-thu-ban-dung`

| Máy | P95 phút đầu | P95 phút 20 | Bộ nhớ đỉnh | Sau nâng cấp 41→42 |
| --- | ---: | ---: | ---: | --- |
| **Android A** | **26 ms** | **31 ms** | **640 MB** | Còn **3 màn, 20 pha lê** |
| **Android B** | **30 ms** | **46 ms** | **920 MB** | Còn **3 màn, 20 pha lê** |
| **iOS C** | **21 ms** | **27 ms** | **700 MB** | Còn **3 màn, nhưng chỉ 10 pha lê** |

**Ngưỡng bắt buộc cho mọi máy:**
- P95 **không quá 33,3 ms** ở **cả phút đầu và phút 20**;
- bộ nhớ đỉnh **không quá 800 MB**;
- **không mất tiến trình** khi nâng cấp: vẫn đủ **3 màn và 20 pha lê**.

Một máy chỉ PASS phát hành khi **cả ba điều kiện** đều đạt. Chỉ đạt frame time không đủ bù cho mất dữ liệu.

### 3.2. Hiểu đúng P95

P95 frame time là giá trị sao cho khoảng **95% mẫu khung hình không vượt quá** giá trị ấy, theo định nghĩa lượng tử được chọn. Không phải FPS trung bình và không phải mọi frame đều nhanh bằng P95. Nếu so với ngân sách **33,3 ms**, mức tương đương khoảng \(1000/33{,}3\approx30{,}03\) FPS, nhưng **không** thể lấy nghịch đảo P95 rồi gọi là FPS trung bình.

Để tái hiện, thống nhất cửa sổ thời gian trong lab:

- **Phút đầu**: từ t=0:00 đến trước t=1:00 sau mốc bắt đầu gameplay đã quy định.
- **Phút 20**: từ t=19:00 đến trước t=20:00.
- Khi app vào nền, **đánh dấu đoạn đó** và tách khỏi phép đo gameplay liên tục; vẫn kiểm sự kiện pause/resume như ca chức năng độc lập.
- Ghi frame samples/Profiler timeline và phương thức tính P95; đừng coi một khung hình cực chậm đơn lẻ là toàn bộ P95.

Các con số trong bảng **đã được cung cấp sẵn**. Không cần tự bịa thêm P50/P99 hay nhiệt độ.

### 3.3. Tính khoảng vượt ngưỡng

| Máy | P95 thời gian | Memory | Save | Phán định |
| --- | --- | --- | --- | --- |
| **A** | \(26\le33{,}3\) và \(31\le33{,}3\): **PASS**. | \(640\le800\): **PASS**. | 3 màn/20 pha lê: **PASS**. | **PASS cả ba chỉ số**. |
| **B** | Phút đầu 30 PASS; phút 20 **46 > 33,3**, vượt **12,7 ms**. | **920 > 800**, vượt **120 MB**. | 3 màn/20 pha lê: PASS. | **BLOCK** vì vượt P95 và memory. |
| **C** | 21 và 27 đều **≤33,3**: PASS. | 700 ≤800: PASS. | Chỉ **10/20 pha lê**, thiếu **10 pha lê**. | **BLOCK** vì mất tiến trình. |

Không cộng “12,7 ms + 120 MB + 10 pha lê” thành một thang điểm chung: **ba loại lỗi là các điều kiện chặn độc lập**.

Ở B, P95 tăng từ 30 lên 46 ms, tức **16 ms**; đây là tín hiệu đáng điều tra. **Không được khẳng định thermal throttling là nguyên nhân** chỉ vì P95 tăng. Cần bằng chứng về thermal state/CPU-GPU frequency/power, tải nền, GC, asset residency, memory pressure và các nguyên nhân khác.

### 3.4. Quyết định có trách nhiệm

- **A:** đạt cả ba ngưỡng trên bộ dữ liệu mẫu; tiếp tục kiểm các ca chức năng/UI và thử lặp lại.
- **B:** tạm dừng phát hành/mở rộng tới nhóm máy tương ứng; **đo lại** cùng cảnh/đường đi/độ sáng, đối chiếu trace phút 1 và phút 20, phân tích memory.
- **C:** **chặn nâng cấp** vì mất 10 pha lê dù hiệu năng đạt; **khôi phục bản sao profile gốc 41** và chạy lại tuyến U để tìm lỗi migration/ghi đè/restore.
- **Toàn đợt:** **tạm dừng mở rộng** cho đến khi B được kiểm lại và tuyến nâng cấp trên C không còn mất tiến trình. Không “cho qua” vì A đã PASS.

---

## 4. Tạo artifact Android thử nghiệm có thể truy vết

### 4.1. Chọn target và biến thể

Trong Unity 6, dùng **File > Build Profiles** (với bản cũ là **Build Settings**) và chọn Android. Trước khi build:

1. Xác nhận scene cần phát hành nằm trong danh sách/Build Profile, scene bắt đầu đúng.
2. Chọn **APK** để cài thử trực tiếp; **AAB** dành cho pipeline Google Play (có thể phân phối qua Play Internal testing hoặc công cụ phù hợp).
3. Ghi **Development Build/Script Debugging/Autoconnect Profiler** ở bản đo. Sau đó thử **bản gần Release** với cùng logic và data; Development có overhead, không dùng số liệu của nó làm chuẩn performance sản xuất.
4. Chọn scripting backend (thường IL2CPP), CPU ABI/ARM64, Min/Target API level, graphics API, texture compression, stripping và managed code stripping có chủ đích.
5. Ghi `Application Identifier` / `Package Name`, Version, Android `Bundle Version Code`; mã version code **phải tăng** cho bản nâng cấp theo chính sách Android/store.
6. Dùng **signing key/certificate tương thích** với bản 41 đã cài. Không xuất hoặc chụp mật khẩu keystore/private key.
7. Lưu artifact, build log và **SHA-256** để biết chính xác QA đã cài file nào.

**Build Profile/variant là dữ liệu bắt buộc.** Không so bản `debug` dùng nhiều logging với bản `release` đã bật stripping/proguard rồi gọi đó là khác biệt giữa 41 và 42.

### 4.2. APK, AAB và Gradle export

| Artifact | Dùng để | Cảnh báo |
| --- | --- | --- |
| **APK** | Cài trực tiếp lên thiết bị kiểm thử, adb install. | Chữ ký phải tương thích bản đang có; APK debug không đại diện AAB từ Play. |
| **AAB** | Google Play/Internal testing. | Play có app-signing/delivery/split APK; test tuyến nâng cấp qua đúng kênh phân phối nếu cần chứng cứ store. |
| **Exported Gradle project** | Xem `launcher`, `unityLibrary`, plugin, merged manifest, chạy build variants trong Android Studio/Gradle. | Không tự sửa output rồi quên đưa thay đổi về Unity/CI. |

Trong Unity export Gradle, module **`launcher`** đóng gói app; **`unityLibrary`** chứa Unity runtime/assets và Android libraries có thể thêm manifest/permissions. Android App Manifest cuối cùng là kết quả **merge** từ launcher, unityLibrary, plugins và các Gradle manifests tương ứng.

### 4.3. Merged Manifest mới là sự thật đóng gói

Kiểm bằng **Android Studio > Merged Manifest** của **đúng module/build variant** hoặc output manifest merger tương ứng. Đối chiếu:

- Package/application ID của output;
- Activity chính, `android:exported` nếu component có intent filter theo yêu cầu API level;
- permissions phát sinh từ plugins (network, microphone, storage v.v.);
- `minSdkVersion`, target SDK, features/queries/deep links nếu dự án dùng;
- `android:allowBackup`/backup rules hoặc data extraction rules nếu liên quan save/cloud;
- `usesCleartextTraffic`/network security config nếu có dịch vụ HTTP trong môi trường thử;
- manifest placeholders, activity resize/orientation/configChanges;
- xung đột merge từ plugins và biến thể `debug/release`.

**Không kết luận từ template `Assets/Plugins/Android/AndroidManifest.xml`:** plugin hoặc Gradle variant có thể thay đổi file **sau merge**. Cũng không sửa file build output tạm rồi xem là sửa nguồn. Nếu dự án export Gradle, ghi rõ path của merged manifest theo module/variant, hoặc dùng manifest viewer thay vì đoán path trong mỗi phiên bản Android Gradle Plugin.

### 4.4. Phiếu artifact tối thiểu

~~~yaml
artifactId: arena-android-42-qa
releaseLabel: "42"
unityVersion: "ghi bản thật, ví dụ 6000.0.x"
buildProfile: Android_QA
gradleVariant: "launcherDebug hoặc launcherRelease: ghi thực tế"
format: APK
packageName: com.example.arenalab
versionName: "ghi thực tế"
versionCode: "ghi thực tế và kiểm lớn hơn bản 41"
scriptingBackend: IL2CPP
abi: ARM64
signingCertificateFingerprint: "chỉ hash/fingerprint, KHÔNG khóa riêng"
sha256: "hash artifact thực tế"
manifestEvidence: "merged manifest đã kiểm với variant"
buildLog: "đường dẫn log đã lưu trong hồ sơ QA"
~~~

Các trường trên là **mẫu biểu**, không phải thông số bản 42 thật được cấp trong đề. Đừng điền các dòng ví dụ rồi khẳng định đã kiểm chứng.

Nguồn: [Unity 6 — Android Player Settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html), [Gradle project structure](https://docs.unity3d.com/6000.0/Documentation/Manual/android-gradle-project-structure.html), [Android Build/Export](https://docs.unity3d.com/6000.0/Documentation/Manual/android-BuildProcess.html).

## 5. Hai đường cài Android không được trộn

### 5.1. Tuyến F — Fresh install bản 42

1. Dành thiết bị/profile kiểm thử riêng, hoặc xác minh dữ liệu app đã được sao lưu và **được phép xóa**.
2. Nếu app chưa có, cài `v42-test.apk`; nếu cần reset hoàn toàn, làm trên profile thử riêng, không phải hồ sơ 41 gốc.
3. Khởi động, kiểm các scene, audio, touch, settings, lưu/đọc một tiến trình mới.
4. Kiểm tùy chọn `Reduce Motion` có thể bật/tắt và không khóa input/gameplay.
5. Chạy đường đi chuẩn đến phút 20, chụp P95/memory và lỗi.
6. Ghi **Fresh/42** trong hồ sơ; **không dùng tuyến này để kết luận dữ liệu 41 được giữ**.

Ví dụ lệnh thiết bị test khi được quyền chạy (không chạy tại bước soạn tài liệu):

~~~bash
adb devices
adb -s <DEVICE_SERIAL> install path/to/v42-test.apk
adb -s <DEVICE_SERIAL> logcat -d -v time > install_fresh_v42.log
~~~

`<DEVICE_SERIAL>` là placeholder **trong lệnh dùng tại phòng QA**; không chép serial thật vào hồ sơ công khai. Log cần được lọc để không lộ token/PII. Nếu nhiều thiết bị, `-s` bắt buộc chọn đúng máy.

### 5.2. Tuyến U — Upgrade 41→42, giữ nguyên hồ sơ

1. Trên thiết bị/profile kiểm thử đã chọn, cài **bản 41** có application ID và chữ ký thuộc cùng luồng phát hành.
2. Tạo/khôi phục **hồ sơ gốc**: **3 màn đã mở, 20 pha lê**; xác nhận từ **UI + dữ liệu nguồn có thể kiểm** (save/cloud nếu được phép).
3. Sao lưu **bản sao profile 41** trước mọi thử nâng cấp. Ghi hash/checkpoint để có thể **lặp lại từ cùng trạng thái** nếu cần. Kiểm backup được phép restore thật.
4. Cài **đè** bản 42 bằng cơ chế upgrade; **không uninstall**, không clear data, không đổi package name, signing identity hoặc hồ sơ người dùng.
5. Mở bản 42, **đọc kết quả ngay trước khi người chơi tiêu/nhặt pha lê mới**: 3 màn và 20 pha lê phải còn đủ.
6. Kiểm Reduce Motion: trạng thái mặc định hoặc migrated setting đúng policy, thao tác bật/tắt không đổi số pha lê/unlocked levels.
7. Chạy đường đi chuẩn/đo P95/memory theo cùng điều kiện, rồi đưa app về nền giữa tải scene và tiếp tục.
8. Lưu artifact IDs/installation log, checkpoint trước–sau, crash/ANR và các bước để tái tạo.

Ví dụ cho **APK cài cùng certificate**:

~~~bash
# Trên máy QA: lệnh này giữ dữ liệu app nếu upgrade hợp lệ.
adb -s <DEVICE_SERIAL> install -r path/to/v42-test.apk

# Đọc package/version từ hệ điều hành, không tin tên APK:
adb -s <DEVICE_SERIAL> shell dumpsys package com.example.arenalab

# Log cài đặt và lỗi runtime sau quá trình upgrade:
adb -s <DEVICE_SERIAL> logcat -d -v time > upgrade_41_to_42.log
~~~

Tùy thiết bị/toolchain, còn có thể dùng **Play Internal testing** để chứng minh nâng cấp đúng pipeline store, bởi **Play App Signing** và local signing có thể khác. Một APK ký bằng upload key không nhất thiết cài đè lên app đã được Play ký bằng **app signing key**. Nếu `adb install -r` trả `INSTALL_FAILED_UPDATE_INCOMPATIBLE` hoặc `VERSION_DOWNGRADE`, **dừng lại điều tra**; không “giải quyết” bằng uninstall, vì như vậy đã phá tuyến U.

Nguồn: [Android Debug Bridge — install -r giữ data](https://developer.android.com/tools/adb), [Unity Android Logcat](https://docs.unity3d.com/6000.0/Documentation/Manual/com.unity.mobile.android-logcat.html).

### 5.3. Khi cài đè không được

| Lỗi | Giả thuyết | Điều tra mà không phá profile |
| --- | --- | --- |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Certificate/signing lineage khác. | So signer fingerprints của 41/42 và kênh Play vs sideload. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | VersionCode của 42 không cao hơn version đã cài. | Kiểm final output version code; rebuild đúng rồi cài lại. |
| App mới xuất hiện như app khác | Application ID/package khác. | So final merged manifest và `dumpsys package`; không đánh giá là upgrade. |
| Mở được nhưng save mất | Save schema/path/keys/account/backup policy đổi. | So bản sao 41 với dữ liệu thực 42; xem first-run migration, PlayerPrefs/cloud. |
| Install OK, activity crash | Missing native lib/ABI, manifest/API/IL2CPP code stripping, plugin hoặc data corrupt. | Logcat/crash log, ABI, variant, stack trace/symbols. |
| Chỉ Debug chạy | Minification/IL2CPP stripping, permission, network config khác. | Reproduce Release-like, đối chiếu Build Profile/Gradle variant. |

**Nguyên tắc phòng QA:** tuyệt đối không “clear app storage” trên hồ sơ U gốc khi gặp lỗi, trừ khi **đã clone/backup và chủ ý chuyển sang nhánh thử khác**.

---

## 6. Dữ liệu lưu: không nhầm bản phát hành với schema

Bản 42 thêm tùy chọn **giảm chuyển động**. Thay đổi đó **không được tự làm giảm pha lê hoặc khóa lại màn**. Có thể đặt setting vào save schema mới hoặc một kho Settings độc lập; nhưng nếu cùng file save, phải có migration rõ.

### 6.1. Hợp đồng dữ liệu ví dụ

Đề bài **không cung cấp format save thật của bản 41**. Để minh họa migration, **giả định riêng cho đoạn mã**:

~~~json
{
  "saveSchemaVersion": 1,
  "unlockedLevels": 3,
  "crystals": 20
}
~~~

Bản 42 mở rộng thêm setting và nâng **save schema** ví dụ lên 2:

~~~json
{
  "saveSchemaVersion": 2,
  "unlockedLevels": 3,
  "crystals": 20,
  "reduceMotion": false
}
~~~

**Đây là schema học tập, không khẳng định bản 41 thực tế dùng JSON hoặc save schema=1.** `reduceMotion=false` chỉ là default của demo; sản phẩm có thể dùng accessibility preference khác (ví dụ tự đề xuất theo setting hệ điều hành), nhưng không nên thay game state khi đọc tùy chọn này.

### 6.2. C# — Migration thuần dữ liệu, không ghi đè trên lỗi

Tạo `ProgressMigration.cs`. Đoạn mã parse/validate trong bộ nhớ, chưa tự ghi vào ổ, phù hợp để unit test trước khi tích hợp `Application.persistentDataPath`/cloud.

~~~csharp
using System;
using UnityEngine;

[Serializable]
public sealed class SaveHeader
{
    public int saveSchemaVersion;
}

[Serializable]
public sealed class SaveData41
{
    public int saveSchemaVersion;
    public int unlockedLevels;
    public int crystals;
}

[Serializable]
public sealed class SaveData42
{
    public int saveSchemaVersion;
    public int unlockedLevels;
    public int crystals;
    public bool reduceMotion;
}

public static class ProgressMigration
{
    public static bool TryLoadFor42(
        string json,
        out SaveData42 result,
        out string error)
    {
        result = null;
        error = string.Empty;

        if (string.IsNullOrWhiteSpace(json))
        {
            error = "Empty save";
            return false;
        }

        try
        {
            var header = JsonUtility.FromJson<SaveHeader>(json);

            if (header == null)
            {
                error = "Invalid header";
                return false;
            }

            if (header.saveSchemaVersion == 1)
            {
                SaveData41 oldData =
                    JsonUtility.FromJson<SaveData41>(json);

                if (oldData == null ||
                    !ValidProgress(
                        oldData.unlockedLevels,
                        oldData.crystals))
                {
                    error = "Invalid v41 progress";
                    return false;
                }

                result = new SaveData42
                {
                    saveSchemaVersion = 2,
                    unlockedLevels = oldData.unlockedLevels,
                    crystals = oldData.crystals,
                    reduceMotion = false
                };

                return true;
            }

            if (header.saveSchemaVersion == 2)
            {
                SaveData42 current =
                    JsonUtility.FromJson<SaveData42>(json);

                if (current == null ||
                    !ValidProgress(
                        current.unlockedLevels,
                        current.crystals))
                {
                    error = "Invalid v42 progress";
                    return false;
                }

                result = current;
                return true;
            }

            error = "Unsupported save schema";
            return false;
        }
        catch (Exception ex)
        {
            error = "Parse failed: " + ex.GetType().Name;
            return false;
        }
    }

    private static bool ValidProgress(
        int unlockedLevels,
        int crystals)
    {
        // Giới hạn minh họa phải phù hợp game thật.
        return unlockedLevels >= 0 &&
               unlockedLevels <= 100 &&
               crystals >= 0 &&
               crystals <= 1000000;
    }
}
~~~

### 6.3. Giá trị hợp lệ không đồng nghĩa không mất dữ liệu

Bản iOS C từ **20 còn 10 pha lê** sẽ **vẫn qua** hàm `ValidProgress` vì 10 là số hợp lệ. Do đó cần **hai lớp kiểm tra khác nhau**:

1. **Schema validation:** save đọc được, đúng kiểu và nằm trong phạm vi.
2. **Upgrade regression check:** khi chạy **đúng đường đi không phát sinh tiêu/nhặt pha lê**, các trường bất biến phải **bằng checkpoint trước nâng cấp**.

Trên tuyến U của bài, đối chiếu phải là:

~~~text
BEFORE v41: unlockedLevels=3, crystals=20
AFTER  v42: unlockedLevels=3, crystals=20

iOS C thực tế mẫu:
BEFORE v41: unlockedLevels=3, crystals=20
AFTER  v42: unlockedLevels=3, crystals=10
RESULT: FAIL_CRYSTAL_MISMATCH (thiếu 10 pha lê)
~~~

**Không tự động “bù 10 pha lê” chỉ dựa trên một log QA**: trong sản phẩm thật phải phân biệt lỗi migration, giao dịch mua/tiêu hợp lệ, cloud sync conflict và dữ liệu nguồn. Với dữ kiện lab, đường đi được cố định **không có chi tiêu**, nên mất 10 là lỗi cần điều tra.

### 6.4. Ghi save an toàn

Tuyến nâng cấp nên:

1. Đọc **đúng file/slot/account** đã có trước khi ghi.
2. Parse **v41** thành dữ liệu thuần; nếu lỗi, **không overwrite bản gốc**.
3. Chạy migration trong memory, validate invariants và các quan hệ schema.
4. Ghi ra **file tạm** trên cùng vùng lưu, flush theo API/platform được hỗ trợ.
5. Giữ **backup của bản gốc**, commit bằng cơ chế ghi/đổi tên có bảo đảm phù hợp filesystem hoặc transaction theo platform; xác minh đọc lại sau ghi.
6. Khi crash ở giữa, app cần biết chọn **bản gốc/backup/bản mới** theo version, checksum/journal; không mặc định “ghi tạm rồi rename là atomic trên mọi nền tảng”.
7. Nếu có cloud save, cần **version/ETag/optimistic concurrency** và chính sách conflict, không dùng “last write wins” mù quáng.
8. Chỉ xóa backup khi save mới đã được kiểm ổn và có chính sách retention.

`Application.persistentDataPath` giúp truy cập vùng lưu bền theo platform, **không tự bảo đảm migration đúng hoặc lưu qua uninstall**. `PlayerPrefs` thường thích hợp cho setting nhỏ, không phải nơi đáng tin để cất kinh tế online. iOS dùng app container riêng; cloud restore và offload/reinstall phải được kiểm theo kênh tương ứng.

Nguồn: [Application.persistentDataPath — Unity](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html), [JsonUtility.FromJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.FromJson.html).

## 7. C# — Ghi dấu vết checkpoint và trạng thái ứng dụng

Tạo một probe QA nhỏ để ghi **những gì ứng dụng đang hiển thị/đã đọc từ save**. Nó **không sửa save** và không chứng minh performance hay dữ liệu DB khi đứng riêng.

~~~csharp
using UnityEngine;

public sealed class ReleaseCheckpointProbe : MonoBehaviour
{
    [Header("QA metadata, không dùng device serial thật")]
    [SerializeField] private string deviceCode = "Android_A";
    [SerializeField] private string buildVariant = "QA_ReleaseLike";

    private void Start()
    {
        Debug.Log(
            "QA_START device=" + deviceCode +
            " platform=" + Application.platform +
            " os=" + SystemInfo.operatingSystem +
            " engine=" + Application.unityVersion +
            " appVersion=" + Application.version +
            " variant=" + buildVariant +
            " safeArea=" + Screen.safeArea);
    }

    // Gọi SAU khi save manager thực đã đọc từ nguồn
    // authoritative trong app và TRƯỚC khi QA chơi tiếp.
    public void LogUpgradeCheckpoint(
        string route,
        int unlockedLevels,
        int crystals)
    {
        Debug.Log(
            "QA_PROGRESS route=" + route +
            " device=" + deviceCode +
            " unlockedLevels=" + unlockedLevels +
            " crystals=" + crystals);

        if (route == "UPGRADE_41_TO_42" &&
            (unlockedLevels != 3 || crystals != 20))
        {
            Debug.LogError(
                "QA_FAIL_PROGRESS_AFTER_UPGRADE");
        }
    }

    private void OnApplicationPause(bool paused)
    {
        Debug.Log(
            "QA_PAUSE state=" +
            (paused ? "BACKGROUND" : "FOREGROUND"));
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        Debug.Log(
            "QA_FOCUS state=" +
            (hasFocus ? "FOCUSED" : "NOT_FOCUSED"));
    }
}
~~~

**Giới hạn rất quan trọng:**
- `3 màn, 20 pha lê` được hardcode **chỉ làm assertion của tuyến U trong lab**; game production không nên reset/migrate dữ liệu theo con số này.
- Device code/variant phải được điền bởi QA/CI, không tự suy từ tên model. Không đưa signing credentials, private IDs hoặc token vào logs.
- `OnApplicationPause` và `OnApplicationFocus` là bằng chứng lifecycle **không phải** bảo đảm một scene đang tải đã được resume đúng. Phải kiểm trạng thái scene/loading UI/Save Manager trên thiết bị.
- Có thể có nhiều callback theo platform/OS. Không dùng callback duy nhất làm phép đo “thời gian tải” hay đặt logic gameplay phụ thuộc tuyệt đối vào số lần gọi.
- Console logging trên mỗi frame làm méo hiệu năng; probe chỉ log **mốc sự kiện**.

## 8. Cập nhật tùy chọn giảm chuyển động mà không đổi luật game

Bản 42 thêm **Reduce Motion**: hạn chế camera shake, parallax, flash, rung camera và hiệu ứng trang trí cường độ cao. Tùy chọn này **không được** làm enemy dừng AI, pause timer vật lý hoặc bỏ qua animation event có chứa logic gameplay.

Ví dụ lựa chọn thiết kế:

| Thành phần | Khi Reduce Motion bật | Không nên làm |
| --- | --- | --- |
| Camera shake | Tắt hoặc giảm amplitude. | Tắt cả camera follow/aim. |
| Parallax background | Dừng chuyển động trang trí. | Xóa background có ý nghĩa định hướng nếu ảnh hưởng đọc. |
| Decorative particles | Giảm số lượng/cường độ. | Tắt hiệu ứng biểu thị nguy hiểm quan trọng mà không có thay thế. |
| UI transitions | Cross-fade/hiện ngay, giảm zoom/slide. | Đổi thứ tự input/clickable state không kiểm. |
| Gameplay timers | **Giữ đúng**. | `Animator.speed=0` trên object chứa gameplay event khiến logic treo. |
| Save progress | Giữ unlocked levels/crystals. | Reinitialize profile mới chỉ vì key reduceMotion chưa có. |

### C# minh họa policy hiển thị

~~~csharp
using UnityEngine;

public sealed class ReduceMotionPresenter : MonoBehaviour
{
    [SerializeField]
    private Behaviour optionalCameraShake;

    [SerializeField]
    private GameObject decorativeParticlesRoot;

    public void ApplyVisualPreference(bool reduceMotion)
    {
        if (optionalCameraShake != null)
            optionalCameraShake.enabled = !reduceMotion;

        if (decorativeParticlesRoot != null)
            decorativeParticlesRoot.SetActive(!reduceMotion);

        // Không đổi Time.timeScale, enemy scripts,
        // physics hoặc phần thưởng gameplay.
    }
}
~~~

Chọn đúng tham chiếu chỉ dành cho **hiệu ứng trang trí**. Test cả Fresh và Upgrade, bật/tắt trong menu và sau resume; text label, focus/touch target, trạng thái đã lưu phải đúng. Với accessibility, giảm chuyển động có thể kết hợp giảm flash, chớp và camera field-of-view motion, nhưng phải có UI kiểm chứng hiệu quả.

## 9. Đo P95 và memory trên Player thực

### 9.1. Công cụ theo mục đích

| Công cụ | Đo/quan sát | Giới hạn |
| --- | --- | --- |
| **Unity Profiler** kết nối Android Player | CPU Usage, Rendering, GC Alloc, Timeline, frame time. | Development/Autoconnect có overhead; so cùng cấu hình. |
| **Memory Profiler** và device memory tools | Managed/native/graphics allocations, texture heap, snapshot. | `Profiler.GetTotalAllocatedMemoryLong()` không bằng RSS/peak memory toàn tiến trình. |
| **Android Logcat / adb** | Crash/ANR, plugin exceptions, lifecycle, graphics errors, install. | Log không thay profiler frame trace; cần lọc PII. |
| **Android Studio Profiler / Perfetto / FrameTimeline** | CPU/GPU/scheduling/memory pressure/thermal signals khi có. | Mức hỗ trợ khác theo OS/driver/device. |
| **Xcode Instruments/Organizer (iOS)** | Memory/CPU/energy/crash, thread and rendering evidence. | Không quy đổi trực tiếp giống metric Android nếu cách đo khác. |
| **Manual observation** | Hình UI, tiếng, touch, gamepad, orientation, resume. | Không thay P95 hoặc memory measurement. |

**Bộ nhớ đỉnh 800 MB** trong bài là ngưỡng thử nghiệm đã cho. Phải thống nhất **đang đo đại lượng memory nào** (ví dụ peak process resident/footprint từ công cụ hệ điều hành); không lấy managed heap nhỏ hơn rồi kết luận toàn app đạt.

### 9.2. P95 được tính ra sao?

Nếu có các mẫu **frame time millisecond** của một cửa sổ kiểm tra, sắp xếp tăng dần và dùng **nearest-rank**:

\[
P95 = x_{\lceil 0{,}95n\rceil}
\]

với chỉ số toán học bắt đầu từ **1** và \(n\) là số frame samples. Ghi chính sách xử lý outliers/pause khi so các bản. Đây là một định nghĩa đơn giản, còn các công cụ có thể dùng nội suy khác; **không trộn phương pháp**.

C# utility tính toán từ **mảng mẫu đã được thu đúng**:

~~~csharp
using System;

public static class QaPercentile
{
    public static float P95Milliseconds(float[] samples)
    {
        if (samples == null || samples.Length == 0)
            throw new ArgumentException(
                "Non-empty samples required.");

        float[] sorted = (float[])samples.Clone();

        for (int i = 0; i < sorted.Length; i++)
        {
            if (float.IsNaN(sorted[i]) ||
                float.IsInfinity(sorted[i]) ||
                sorted[i] < 0f)
                throw new ArgumentException(
                    "Frame time sample invalid.");
        }

        Array.Sort(sorted);

        int index = (int)Math.Ceiling(
            0.95 * sorted.Length) - 1;

        return sorted[Math.Max(0, index)];
    }
}
~~~

**Hàm chỉ tính phần trăm vị từ dữ liệu được đưa vào**, không tự đo GPU frame time. Nếu lấy `Time.unscaledDeltaTime` từ Unity để tạo sample, đó chỉ là phép đo vòng lặp game/render ở mức API và **có thể khác timing mà OS/Profiler ghi lại cho frame được trình bày**. Khi kiểm acceptance, ưu tiên trace/Profiler đã thống nhất của Player trên target.

### 9.3. Điều tra B mà không khẳng định thermal throttling

Đã có P95 B: **30 ms đầu** và **46 ms phút 20**. Các giả thuyết cần phân tách:

- **Memory pressure** vì 920 MB >800 MB; asset/texture cache, leaked objects, Addressables không release, duplicate scene resources.
- **CPU spikes** vì allocations/GC, AI/physics/animation, UI rebuild hoặc logging.
- **GPU cost** vì overdraw, post-processing, render scale, dynamic shadows, resolution.
- **Asset streaming/loading** ở phút 20, shader variants, decompression, file I/O.
- **Thermal/frequency changes** nếu device thực sự báo, nhưng **chưa có chứng cứ** trong bảng.
- **Background/system activity, pin, độ sáng, trạng thái sạc** nếu các điều kiện chưa được khóa.

Cách điều tra: lặp lại cùng route với **A và B**, thu CPU/GPU/memory traces ở phút đầu và phút 20, ghi thermal state do OS cung cấp **nếu có**. Không thay nhiều yếu tố cùng lúc; thử từng nghi phạm rồi so lại P95/memory.

**Nếu thiết bị không cung cấp thermal state**, ghi `NOT AVAILABLE`; không tự đặt “hot” dựa trên 46 ms.

## 10. Test xoay màn hình, Safe Area và Resume khi tải scene

### 10.1. Nút sát mép sau đổi hướng

Trên cả tuyến F và U:

1. Ghi `Screen.width`/`Screen.height` và `Screen.safeArea` trước khi xoay.
2. Đổi Portrait→Landscape (nếu game cho phép) rồi đổi lại, hoặc chuyển hai hướng landscape.
3. Xác nhận nút Pause, Settings, Reduce Motion, Back và joystick **không chui vào notch/cutout/home gesture area**.
4. Chạm lần lượt từng nút sát mép, không chỉ xem ảnh; kiểm EventSystem/CanvasScaler/Input System.
5. Kiểm kích thước mục tiêu chạm đủ dùng, focus khi dùng gamepad/keyboard và sự kiện long-press/drag không bị kẹt.
6. Ghi ảnh/video màn hình trước/sau và lỗi; test lại sau khi app resume.

`Screen.safeArea` tính bằng **pixel từ góc dưới trái** trong uGUI; với UI Toolkit dùng hệ tọa độ/layout khác. Nếu Player window đã được OS thu nhỏ để tránh cutout, safeArea có thể bằng toàn màn Player; không áp inset thêm một lần nữa.

### 10.2. App về nền khi đang tải scene

Đây là ca **chức năng riêng**, không thay phép đo P95 20 phút:

~~~text
t0:  Ở scene A, nhấn chuyển sang scene B.
t1:  Khi loading spinner/progress đang hiện,
     bấm Home hoặc chuyển app về nền.
t2:  Giữ ở nền một khoảng thời gian có ghi trong QA.
t3:  Mở lại từ app switcher.
t4:  Kiểm app không crash/kẹt, scene/Save Manager ổn,
     buttons và audio/input hoạt động.
t5:  Đọc lại profile; 3 màn, 20 pha lê vẫn giữ
     trên tuyến nâng cấp trước khi gameplay thay đổi.
~~~

- `SceneManager.LoadSceneAsync` có thể tạm dừng hoặc hoàn tất ở thời điểm khác giữa platform. Không giả định `OnApplicationPause` là một lock bảo vệ I/O save.
- Nếu dùng `allowSceneActivation=false`, phải có state machine resume/cancel và không để progress mãi dừng 0,9.
- Nếu app bị OS **kill khi đang ở nền**, `OnApplicationQuit` có thể không chạy; save cần được commit đúng checkpoint trước đó.
- Tách **sự kiện tải cảnh**, **đồng bộ save**, **cache asset** và **UI spinner**. Điều tra log biết bước nào đã commit.
- Nếu resume làm âm thanh lặp hoặc Input System mất focus/joystick stuck, ghi lỗi rõ và thử lại.

## 11. Bằng chứng Android: manifest, Gradle và cài nâng cấp

Với hai APK 41/42, hồ sơ tối thiểu:

| Bằng chứng | Cần chứa | Không được chứa |
| --- | --- | --- |
| **Unity build report/log** | Unity version, Build Profile, target Android, scenes, variant, result, build time. | Mật khẩu signing hoặc access token. |
| **Final merged Manifest** | Package, launcher Activity, permissions, SDK levels, manifest merges từ plugins. | Chỉ template gốc rồi gọi là kết quả cuối. |
| **Gradle artifact info** | Variant `debug/release`, ABI, application ID, versionCode/Name, APK/AAB path, artifact hash. | Keystore riêng hay thông tin ký bí mật. |
| **Installation history** | Fresh hoặc `adb install -r`/Play Internal testing, status code, timestamp, cùng app ID. | Lệnh “uninstall rồi cài” được trình bày là upgrade. |
| **Startup/crash log** | Thời điểm mở v41/v42, exception/ANR, `QA_PROGRESS` checkpoint, device ID giả danh. | PII, token, nguyên nội dung save nhạy cảm. |
| **Profiler** | P95 phút đầu/phút 20, memory peak, target FPS và method. | Số đo Editor giả làm số đo mobile. |

Nếu export Gradle, đối chiếu manifest trong **`launcher` + `unityLibrary`** và plugins. Android Studio có **Merged Manifest** view theo variant; đường dẫn output khác nhau theo Android Gradle Plugin, không đoán cứng một file trong `Temp` rồi cho là artifact chính thức.

**Kiểm chứng chữ ký:** so certificate fingerprint/cách ký từ `apksigner` hoặc tool ký phù hợp trong môi trường QA. **Không copy keystore, private key hoặc passwords** lên hồ sơ. Nếu ký qua Google Play App Signing, nâng cấp qua **Play Internal testing** mới là phép thử đúng cho luồng phân phối đó.

## 12. Bằng chứng iOS đối chiếu — vì sao C không được “qua” chỉ vì nhanh

Tình huống có **iOS C** để so cùng tiêu chí giữ save; không biến bài Android thành hướng dẫn đóng gói iOS đầy đủ.

Khi Unity xuất Xcode project và tạo bản iOS thử nghiệm:

1. Ghi Unity version, build number, `CFBundleIdentifier` (tên định danh bundle) và scheme/configuration của Xcode.
2. Xác minh **bundle identifier** của bản 41/42 khớp để nâng cấp đúng app container.
3. Đối chiếu **Team/Signing & Capabilities, provisioning profile, entitlements** phù hợp với môi trường thử. Nếu TestFlight, ghi kênh phân phối và build number.
4. Giữ app container/profile gốc, **không delete app** giữa hai bản khi đang test upgrade. Ghi cách bảo toàn dữ liệu/restore trên thiết bị thử.
5. Lưu **log khởi động, crash, Xcode device console/Instruments**; nếu có save migration log, đối chiếu với bản sao 41.
6. Không chia sẻ **private certificates, .p12, API keys, provisioning secrets** hoặc thông tin cá nhân.

**Đối chiếu C:**
- P95 **21/27 ms** ≤33,3 ms: **đạt**.
- Memory **700 MB** ≤800 MB: **đạt**.
- Còn **3 màn nhưng chỉ 10 pha lê**: **không đạt**.
- Cần **chạy lại tuyến U trên bản sao hồ sơ 41**, chụp snapshot trước/sau lần migration đầu tiên, kiểm liệu save v42 bị ghi mặc định, cloud conflict, key migration sai hay phát sinh giao dịch ngoài dự kiến.
- Không quy nguyên nhân cho signing, iOS, hay cloud chỉ vì có mất pha lê: đó là **danh sách giả thuyết cần bằng chứng**, không phải kết luận đã đo.

Nguồn: [Unity PlayerSettings iOS](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.iOS.html), [Application identifier mapping](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.GetApplicationIdentifier.html).

## 13. WebGL: hai trình duyệt, Brotli và Content-Encoding

Dù trọng tâm của bài là bản Android, tình huống phát hành cũng yêu cầu một **nhánh kiểm chứng WebGL riêng**. Không dùng số liệu P95 Android/iOS để chấm WebGL vì trình duyệt và WebAssembly có bộ nhớ/rendering constraints khác.

### 13.1. Lỗi cấu hình được cho trước

**Máy chủ thử nghiệm phục vụ file Unity build đã nén Brotli, nhưng thiếu HTTP `Content-Encoding`, đồng thời không bật `Decompression Fallback`.**

Vì vậy browser không có tín hiệu để giải nén native trước khi nạp .wasm/.js/.data; WebGL loader có thể không khởi chạy hoặc báo lỗi định dạng. Đó là một **lỗi triển khai máy chủ cần sửa**, không nên xử lý bằng cách bật ngẫu nhiên một setting gameplay.

Một bản đã nén phải có response headers **khớp bytes thực của artifact**:

| File thực trên server | `Content-Encoding` | `Content-Type` mong đợi |
| --- | --- | --- |
| `game.wasm.br` | `br` | `application/wasm` |
| `game.framework.js.br` | `br` | `application/javascript` |
| `game.data.br` | `br` | `application/octet-stream` |
| `index.html` thường không nén sẵn | Theo response thực (không ép `br` nếu không nén). | `text/html` |
| Unity `.unityweb` nén theo cấu hình | `br` nếu bytes thật là Brotli. | Theo nội dung gốc/loại asset tương ứng; kiểm loader và server config. |

**Chỉ gắn `Content-Encoding: br` với bytes thực sự được nén Brotli**. Nếu file đã được server giải nén hoặc không nén, header `br` là sai và có thể gây lỗi ngược lại. Nếu server/CDN tự nén thêm, tránh **double compression**.

**Decompression Fallback** của Unity có thể hỗ trợ server không gắn header, nhưng nhánh bài tập **đã tắt fallback**. Cách sửa ưu tiên là cấu hình server headers/định dạng đúng rồi test lại, thay vì coi việc đổi fallback là bằng chứng server đáp ứng yêu cầu.

Nguồn: [Unity — Deploying compressed Web builds](https://docs.unity3d.com/6000.0/Documentation/Manual/webgl-deploying.html), [WebGL Nginx server configuration](https://docs.unity3d.com/6000.0/Documentation/Manual/web-server-config-nginx.html), [Decompression Fallback API](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.WebGL-decompressionFallback.html).

### 13.2. Minh họa cấu hình Nginx (không phải tệp cần chỉnh trong bài)

~~~nginx
# Chỉ ví dụ: đặt trong server block đang phục vụ
# đúng các file .br được Unity build ra.
location ~ \.wasm\.br$ {
    gzip off;
    add_header Content-Encoding br always;
    types { }
    default_type application/wasm;
}

location ~ \.js\.br$ {
    gzip off;
    add_header Content-Encoding br always;
    types { }
    default_type application/javascript;
}

location ~ \.data\.br$ {
    gzip off;
    add_header Content-Encoding br always;
    types { }
    default_type application/octet-stream;
}
~~~

Trong môi trường thật phải kiểm quy tắc location khác, proxy/CDN và module Brotli động có làm nén thêm không; một số Unity build xuất đuôi `.unityweb` thay cho `.br` trực tiếp. **Không sao chép mẫu này nếu tên file/loader khác** mà chưa đọc output build và server response.

### 13.3. Hai trình duyệt, cache trống rồi reload

**Ma trận WebGL tối thiểu:**

1. Chọn **hai trình duyệt độc lập**, ví dụ Chrome và Firefox trên phiên bản được hỗ trợ; ghi tên/version/OS.
2. Xóa cache/site data hoặc dùng profile sạch cho origin thử; **đảm bảo service worker/Cache Storage cũ không chi phối**.
3. Mở build, bật DevTools > Network, ghi URL thật của `.data`, `.wasm`, `.js`.
4. So `Response Headers` với **file nén thật**, đặc biệt `Content-Encoding: br` và MIME type.
5. Kiểm payload không phải HTML 404/CDN error trang giả đội response 200; kiểm status/size/initiator và console errors.
6. Sau khi server được sửa, tải lại, xác nhận app boot, scene và interaction; chụp Network panel/log.
7. Đổi **build version** và reload; kiểm không lấy **asset cũ từ browser cache, service worker, CDN hoặc stale index.html**.
8. Lặp lại hai trình duyệt, gồm **lần tải cache trống** và **reload sau đổi phiên bản**; ghi PASS/FAIL/BLOCKED theo từng browser.

Đối với file có cache dài, khuyến khích **versioned/hashed URLs** cho immutable assets và chính sách revalidation cho HTML/loader/manifest thay đổi; phải đồng bộ với pipeline Unity đang dùng. Không khẳng định “bấm Ctrl+R là xóa hết cache” hay “200 OK là chắc chắn tải nội dung mới”.

**Kiểm header bằng công cụ dòng lệnh khi được quyền thử server:**

~~~bash
# Chỉ là hướng dẫn kiểm; thay URL bằng artifact thật.
curl -I -H "Accept-Encoding: br" https://example.test/Build/game.wasm.br

# HEAD chỉ cho xem header; cần GET + DevTools/bytes
# để kiểm response trả đúng payload nén và build version.
~~~

Ở `curl -I`, response của HEAD cũng phải phản ánh chính sách metadata, nhưng **HEAD không chứng minh bytes GET đúng**. Kết quả cuối cần test browser thật với DevTools và compare phiên bản artifact.

## 14. Audio, bàn phím và tay cầm: trước/sau thao tác đầu tiên

Phát hành đa nền tảng có các rào cản **user activation**: trên WebGL/browser, AudioContext có thể cần người dùng tương tác trước khi âm thanh phát; gamepad/touch/keyboard có thể cần focus, permission hoặc cách khởi tạo input khác nhau.

### Quy trình kiểm

| Thời điểm | Âm thanh | Keyboard | Gamepad/touch |
| --- | --- | --- | --- |
| **Ngay sau khi app mở, trước tương tác** | Nhạc/âm thanh có chạy không, bị mute/pause do OS? | Text field, ESC/back, focus có hoạt động? | Controller được nhận diện, joystick/touch target hiển thị đúng? |
| **Sau thao tác đầu tiên** | Có unlock/resume audio đúng, không phát chồng? | Phím đầu tiên có bị “nuốt” hay mắc focus? | Gamepad A/Confirm, touch lần đầu có được xử lý chính xác? |
| **Sau xoay/resume** | Audio listener/mixer không bị mất tiếng/dup. | Đầu vào text/Back hoạt động, virtual keyboard không che. | Controls không lệch, drag không kẹt, focus vẫn đúng. |
| **Sau nâng cấp 41→42** | Không mất tùy chọn âm lượng hợp lệ. | Binding/remapping cũ không bị reset vô cớ. | Tùy chọn Reduce Motion không phá feedback input. |

Chỉ có thể xác minh **cảm giác điều khiển thật, loa/tai nghe, OS audio policy, touch vùng notch, gamepad firmware và browser user gesture restrictions** bằng **Player trên thiết bị/trình duyệt thật**. Editor Game view, Device Simulator, unit tests và log không thay cho bước này.

Để kiểm WebGL, không phát âm thanh một lần ở `Awake` rồi tuyên bố fail khi browser chặn autoplay. Thiết kế nút **Bắt đầu/Chạm để tiếp tục** phù hợp; sau user gesture kiểm AudioContext/audio mixer và gameplay input lần đầu.

## 15. Ma trận kiểm thử cho bản 42

| ID | Tuyến | Tình huống | Tiêu chí PASS |
| --- | --- | --- | --- |
| **B01** | Build | Android APK 42 được build từ Build Profile đã ghi. | Có build log, Unity version, variant, SHA-256. |
| **B02** | Build | Merged Manifest/Gradle 42. | Đúng package, permissions, SDK/Activity, variant. |
| **B03** | Build | Signing + versionCode 41→42. | Cùng app/signing lineage, code tăng, không cần uninstall. |
| **B04** | Fresh | Cài mới 42 trên profile sạch. | Khởi động/save mới hoạt động, không mượn dữ liệu U. |
| **B05** | Upgrade | Bản 41 có **3 màn, 20 pha lê**. | Checkpoint trước upgrade đúng và có bản sao gốc. |
| **B06** | Upgrade | Cài đè `adb install -r` hoặc Play Internal testing. | 42 thay 41, không clear data/uninstall. |
| **B07** | Upgrade | Đọc dữ liệu ngay sau mở 42. | Còn **3 màn và 20 pha lê**. |
| **B08** | Fresh/Upgrade | Reduce Motion ON/OFF. | Chỉ giảm hiệu ứng trang trí, không đổi gameplay/tiến trình. |
| **B09** | Run | Android A phút 1/20 và memory. | P95 ≤33,3 ms, peak ≤800 MB. |
| **B10** | Run | Android B phút 1/20 và memory. | P95 phút 20 ≤33,3 ms, peak ≤800 MB; mẫu hiện **FAIL**. |
| **B11** | Upgrade | iOS C profile trước/sau. | Còn 3 màn/20 pha lê; mẫu hiện **FAIL**. |
| **B12** | Run | Theo dõi thermal state, nếu OS báo. | Có giá trị thực hoặc `NOT AVAILABLE`; không tự suy nguyên nhân. |
| **B13** | UI | Xoay máy, nút sát mép. | Các nút có thể thấy/chạm, safe area không sai. |
| **B14** | Lifecycle | Đưa app về nền giữa tải scene rồi resume. | Không crash/kẹt, save/scene còn đúng. |
| **B15** | Input | Âm thanh/keyboard/gamepad trước và sau thao tác đầu. | Trạng thái và lỗi được ghi trên Player thực. |
| **B16** | iOS evidence | Xcode bundle ID/signing/build number, device startup log. | Đã đối chiếu, không lộ khóa ký. |
| **B17** | WebGL | Brotli build trên server test. | `Content-Encoding: br`, MIME đúng bytes thật. |
| **B18** | WebGL | Hai browser cache trống + reload. | Cả hai boot được, headers đúng, không lấy asset cũ. |
| **B19** | Upgrade | Restore bản sao 41 và thử lại C. | Có kết quả tái lập/cơ chế migration được xác minh. |
| **B20** | Release gate | Quyết định phát hành. | Chỉ mở rộng khi B đạt performance/memory và C không mất save. |

**Đừng ghi PASS cho B10/B11 trên dữ liệu mẫu**. Cũng không suy B17/B18 đã PASS từ việc có ví dụ Nginx ở trên: phải có server response và browser trace thật.

## 16. Bài thực hành — `kiem-thu-ban-dung`: Kiểm tra bản phát hành trên thiết bị

### 16.1. Đề bài có đủ dữ kiện

Có bản **41** lưu **3 màn đã mở** và **20 pha lê**. Bản **42** thêm tùy chọn **giảm chuyển động**. Test **hai tuyến riêng**: **cài mới 42** và **nâng cấp 41→42**, giữ **cùng scene, đường đi và độ sáng**; ghi mã thiết bị, hệ điều hành, engine version, build variant và lỗi.

Ba dòng số liệu **giả lập**:

| Thiết bị | P95 phút đầu / phút 20 | Bộ nhớ đỉnh | Kết quả nâng cấp |
| --- | --- | ---: | --- |
| **Android A** | **26 / 31 ms** | **640 MB** | **3 màn, 20 pha lê** |
| **Android B** | **30 / 46 ms** | **920 MB** | **3 màn, 20 pha lê** |
| **iOS C** | **21 / 27 ms** | **700 MB** | **3 màn, 10 pha lê** |

Ngưỡng: **P95 ≤33,3 ms**, **memory peak ≤800 MB**, **không mất tiến trình**. Kiểm nút sát mép sau đổi hướng và sau khi về nền giữa lúc tải scene. Nếu có thermal state do OS báo thì ghi lại; **không suy do nhiệt chỉ vì P95 tăng**.

Các bằng chứng bắt buộc: Android **merged manifest, Gradle variant, upgrade install log**; iOS **Xcode bundle ID, signing configuration, startup log** (không đưa khóa ký); WebGL **hai browser cache trống rồi reload, Brotli/Content-Encoding/MIME và stale asset sau đổi phiên bản**. Ghi trạng thái **audio, keyboard, gamepad trước/sau thao tác đầu**; đánh dấu việc chỉ kiểm trên thiết bị.

**Lưu ý:** dữ kiện không cho biết Unity patch version, versionCode, tên package, OS version, nhiệt độ, artifact hash hay profiler traces; người học phải **để trống/điền sau khi đo**, không tự bịa các giá trị đó.

### 16.2. Yêu cầu người học thực hiện

1. Vẽ sơ đồ pipeline **Unity Build Profile → Android Gradle/APK → cài mới hoặc cài đè → data migration → runtime profiling → release gate**.
2. Lập phiếu metadata artifact 41/42, phân biệt release label, Android versionCode, Unity version, app ID, signing identity và variant.
3. Liệt kê cách tìm **merged Manifest** theo variant, điều gì cần so với 41 và những manifest changes có thể ảnh hưởng upgrade.
4. Viết checklist tuyến **F** và tuyến **U** riêng; xác định đúng bước có thể làm mất dữ liệu nếu vô tình uninstall/clear data.
5. Giải thích vì sao có bản sao profile 41 trước khi test, và vì sao **không dùng dữ liệu sau upgrade lỗi** làm baseline thử lại.
6. Từ bảng số liệu, tính từng điều kiện PASS/FAIL cho A, B, C; nêu rõ máy nào vi phạm **P95**, máy nào vi phạm **memory**, máy nào mất **pha lê**.
7. Tính B vượt P95 phút 20 bao nhiêu ms và vượt memory bao nhiêu MB.
8. Đề xuất **ít nhất ba giả thuyết kỹ thuật** cho B và bằng chứng cần thu; không chốt thermal throttling khi chưa có thermal/frequency data.
9. Vẽ migration/save flow cho việc thêm `reduceMotion`, ghi quy tắc không thay `unlockedLevels`/`crystals`.
10. Chạy hoặc mô phỏng bằng unit tests `ProgressMigration.TryLoadFor42` với v41 3/20; kiểm output v42 vẫn 3/20 và reduceMotion default.
11. Thiết kế ca **xoay màn hình + nút sát mép**, gồm ảnh, safeArea, thao tác chạm và trạng thái UI.
12. Thiết kế ca **background/resume giữa scene load**, nêu cách xác nhận save không mất, loading không kẹt.
13. Điền danh sách bằng chứng iOS Xcode/bundle ID/signing/log phù hợp và xử lý riêng sự cố pha lê C.
14. Với WebGL, nêu lỗi server **Brotli thiếu Content-Encoding, fallback tắt**, đề xuất sửa headers đúng cho `.wasm`/`.js`/`.data` rồi kiểm **hai browser cache sạch/reload**.
15. Ghi âm thanh, bàn phím và tay cầm trước/sau thao tác đầu, sau xoay và sau resume; chỉ rõ phần cần hardware/browser thật.
16. Hoàn thành bảng B01–B20 bằng **PASS/FAIL/BLOCKED/NOT APPLICABLE**, kèm bằng chứng, chủ sở hữu lỗi và kế hoạch kiểm lại.
17. Viết quyết định **go/no-go** cho bản 42 và chỉ định hai công việc bắt buộc trước khi mở rộng phát hành.

### 16.3. Mẫu báo cáo quyết định (chưa có dữ liệu mới)

~~~text
TEST_CAMPAIGN: kiem-thu-ban-dung
RELEASE: 41 -> 42
ROUTES: FRESH_42 / UPGRADE_41_TO_42 (độc lập)
THRESHOLDS: P95 <= 33.3 ms; peak memory <= 800 MB;
            upgrade preserves 3 unlocked levels + 20 crystals

Android A: PASS sample measurements and progress;
           continue functional/device verification.
Android B: BLOCK - P95 minute 20 46 ms, peak 920 MB;
           repeat fixed-route profiling + memory analysis.
iOS C:     BLOCK - only 10 of 20 crystals after upgrade;
           restore copy of original v41 profile and rerun.
WebGL:     BLOCK until Content-Encoding/MIME and cache
           behavior verified in two browsers.
ROLLOUT:   PAUSED; no broadening while B/C unresolved.
~~~

Dòng WebGL `BLOCK` trong mẫu có nghĩa **chưa xác nhận sau khi sửa máy chủ**, không khẳng định đã chạy browser test thật. Có thể ghi `NOT TESTED` trong hệ QA của nhóm nếu phân biệt “có lỗi đã biết” và “chưa có chứng cứ xác nhận đã sửa”.

### 16.4. Tự đối chiếu kết quả

- **Android A:** P95 26 và 31 ms đều ≤33,3; 640 MB ≤800; vẫn **3 màn, 20 pha lê** → **PASS ba nhóm tiêu chí**.
- **Android B:** phút đầu **30 ms đạt**, phút 20 **46 ms không đạt**, vượt **12,7 ms**; memory **920 MB không đạt**, vượt **120 MB**; giữ save đúng → **BLOCK vì performance + memory**.
- **iOS C:** P95 21/27 ms đạt, 700 MB đạt, nhưng **chỉ còn 10 pha lê**, mất **10/20 (50%)** → **BLOCK vì data loss**.
- **Quyết định chung:** **TẠM DỪNG MỞ RỘNG**. Cần **đo/điều tra lại B** và **chạy lại nâng cấp C từ bản sao profile 41 nguyên vẹn**, đồng thời không giải phóng WebGL khi Brotli headers/cache còn lỗi.
- **Thermal:** P95 B tăng không tự chứng minh throttling; cần thermal state/CPU/GPU traces nếu muốn quy nguyên nhân.
- **Android evidence:** **merged manifest + Gradle variant + install/upgrade log**, không chỉ source manifest.
- **iOS evidence:** bundle identifier, ký ứng dụng qua Xcode, startup log; **không chia sẻ khóa ký**.
- **WebGL:** `Content-Encoding: br` phải khớp **bytes Brotli thật**; `Content-Type` của Wasm/JS/data phải phù hợp, và cache/service worker không được giữ artifact cũ sau đổi version.
- **Audio/input:** test trạng thái trước và sau thao tác đầu; kết luận trên hardware/browser cần **chạy thực**, không suy từ Editor.
- **Fresh khác Upgrade:** fresh thành công **không chứng minh** progress 41 còn nguyên sau khi cài đè.

## 17. Quy trình quyết định và phát hành lại

1. **Freeze phân phối rộng bản 42**, giữ lại thông tin đầy đủ artifact đang thử.
2. Giao owner **Android B** tái đo ở ít nhất một lượt có điều kiện cố định, lấy Profiler CPU/GPU/memory và thermal data nếu có. Đặt tiêu chí chốt: P95 phút đầu và phút 20 ≤33,3 ms, peak ≤800 MB.
3. Giao owner **iOS C** bảo toàn bản sao 41, kiểm script migration/save/cloud; chạy lại upgrade và xác nhận **3 màn/20 pha lê** trước khi chơi thêm.
4. Giao owner **WebGL deploy** sửa Content-Encoding/MIME trên server, kiểm bytes đúng; hai browser cache trống, reload sau đổi build version, kiểm không dùng artifact cũ.
5. Chạy lại các case **Reduce Motion, nút sát mép sau rotate, background/resume khi scene đang tải, audio/input** trên Player thật theo tuyến F/U.
6. Chạy build candidate mới có version/certificate phù hợp; lưu hash và map từng lỗi tới bản sửa.
7. **Chỉ quyết định mở rộng** khi có evidence PASS của các tiêu chí blocking và không xuất hiện regression mới; ghi những gì chưa thử là BLOCKED/NOT APPLICABLE.

Không ép một **fix performance** thành một **fix save**: mỗi lỗi phải có bằng chứng riêng. Khi có một issue chưa khép lại, release manager không nên suy “đã sửa” chỉ từ commit code hoặc số liệu một thiết bị khác.

## 18. Checklist triển khai thực tế

- [ ] Hai tuyến Fresh 42 và Upgrade 41→42 có dữ liệu/thiết bị/profile độc lập.
- [ ] Baseline 41 có 3 màn/20 pha lê, có bản sao có thể phục hồi.
- [ ] Bản 42 giữ application ID, signing lineage và versionCode phù hợp nâng cấp.
- [ ] Có artifact hash, Build Profile, Gradle variant, Unity version và build logs.
- [ ] Đã kiểm **merged** AndroidManifest của đúng variant và plugins.
- [ ] Không uninstall/clear data trong tuyến Upgrade.
- [ ] Save schema/migration chỉ thêm Reduce Motion; không sửa unlocked levels/crystals.
- [ ] Có bản sao/backup và policy phục hồi nếu app bị kill giữa lúc ghi.
- [ ] P95 phút đầu và phút 20 dùng cùng phương pháp tính và route.
- [ ] Peak memory đo từ công cụ thích hợp; không nhầm managed heap với process footprint.
- [ ] Mỗi device có mã, OS, engine, variant, route, lỗi và bằng chứng.
- [ ] Thermal state được ghi từ OS khi có; không tự suy từ frame time.
- [ ] Có test xoay, safe area, touch targets và gamepad navigation.
- [ ] Có test background/resume giữa tải scene, không phụ thuộc OnApplicationQuit.
- [ ] Audio, keyboard, gamepad/touch đã được kiểm trước/sau thao tác đầu.
- [ ] Có bằng chứng iOS bundle ID/signing/launch log; không lộ private keys.
- [ ] WebGL Brotli có đúng Content-Encoding/MIME; hai browser thử cache sạch/reload.
- [ ] Browser cache/CDN/service worker không phục vụ asset cũ sau đổi version.
- [ ] Đã phân loại A PASS, B/C BLOCK theo ngưỡng trong bài.
- [ ] Không mở rộng phát hành khi lỗi P95/memory B hoặc mất pha lê C chưa khép.
- [ ] Không tuyên bố build/Profiler/QA đã PASS nếu chỉ có dữ liệu giả lập.

## 19. Kết luận và tài liệu tham khảo

**Đóng gói tốt là khả năng nâng cấp mà không mất dữ liệu, chạy ổn định và có bằng chứng truy vết**, không chỉ là tạo được APK/AAB. Với tuyến **41→42** có thêm Reduce Motion, hãy kiểm **application ID/chữ ký/versionCode**, manifest **sau merge**, log cài, schema migration và checkpoint **3 màn/20 pha lê**. Performance phải nhìn cả **P95 phút đầu và phút 20**, memory peak và điều kiện chạy trên máy thật; không suy nguyên nhân từ nhiệt khi chưa có dữ liệu.

Tình huống `kiem-thu-ban-dung` đưa đến quyết định rõ: **A đạt các ngưỡng trong mẫu**, **B vượt P95 phút 20 và memory**, **C mất 10 pha lê**. Do đó **tạm dừng mở rộng**, kiểm lại B và dùng **bản sao hồ sơ 41** chạy lại C. Các nhánh iOS/Xcode và WebGL/Brotli giúp kiểm một đợt phát hành nhiều target nhưng không được đánh đồng với bằng chứng Android upgrade.

**Tài liệu tham khảo chính thức:**

1. [Unity 6 — Android Player Settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html): application ID, versionCode, signing và build options.
2. [Unity 6 — Build Android apps](https://docs.unity3d.com/6000.0/Documentation/Manual/android-BuildProcess.html): APK/AAB, Build & Run và export.
3. [Unity 6 — Gradle project structure](https://docs.unity3d.com/6000.0/Documentation/Manual/android-gradle-project-structure.html): launcher/unityLibrary và manifest merge.
4. [Unity — Override Android Manifest](https://docs.unity3d.com/2022.3/Documentation/Manual/overriding-android-manifest.html): template so với merged manifest.
5. [Android Developers — adb](https://developer.android.com/tools/adb): `install -r`, package commands và logcat.
6. [Unity Android Logcat](https://docs.unity3d.com/6000.0/Documentation/Manual/com.unity.mobile.android-logcat.html): logs, crash, device screen capture.
7. [Unity 6 — Application.persistentDataPath](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html): vùng dữ liệu bền theo platform.
8. [Unity 6 — JsonUtility.FromJson](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/JsonUtility.FromJson.html): deserialize/migration ví dụ.
9. [Unity 6 — Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/GPU/Memory/GC và Player profiling.
10. [Unity 6 — iOS Player Settings](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.iOS.html): bundle identifier, signing/team và build number.
11. [Unity — GetApplicationIdentifier](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.GetApplicationIdentifier.html): Android package / iOS CFBundleIdentifier mapping.
12. [Unity — Deploy compressed Web builds](https://docs.unity3d.com/6000.0/Documentation/Manual/webgl-deploying.html): Brotli/gzip, fallback, Content-Encoding và MIME.
13. [Unity 6 — Nginx Web server config](https://docs.unity3d.com/6000.0/Documentation/Manual/web-server-config-nginx.html): phản hồi .data.br/.js.br/.wasm.br.
14. [Unity 6 — WebGL Decompression Fallback](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/PlayerSettings.WebGL-decompressionFallback.html): fallback khi host không gắn header.
15. [Unity 6 — Screen.safeArea](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Screen-safeArea.html): tránh cutout và vùng UI sát mép.

> **Phạm vi và giới hạn:** số liệu Android A/B và iOS C là **mẫu giả lập do đề cung cấp**, không phải kết quả đo mới. Bản 41/42 chưa được build, cài, mở trên điện thoại, ký Xcode, deploy WebGL hoặc thu Profiler trong bước tạo tài liệu. Save schema 1→2, tên app, lệnh và cấu hình server là ví dụ học tập, **không khẳng định phản ánh repository thực**. Xác minh chuyên sâu tính đúng/học thuật và kiểm thử device thuộc STEP 6 và các nhóm QA chuyên trách.
