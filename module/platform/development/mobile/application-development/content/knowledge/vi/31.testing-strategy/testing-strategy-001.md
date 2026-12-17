# Xây dựng ma trận Android, iOS, phiên bản hệ điều hành và thiết bị

## 1. Vì sao “đã test trên điện thoại” chưa phải chiến lược kiểm thử?

Ứng dụng có thể hoạt động tốt trên một máy Android trong phòng phát triển nhưng lỗi trên Android phiên bản cũ, một hãng máy có chính sách tiết kiệm pin khác, iPad khi xoay ngang, hoặc iPhone đang chạy iOS mới. **Ma trận kiểm thử** là phương pháp có cấu trúc để lựa chọn, mô tả và theo dõi **những tổ hợp nền tảng — phiên bản hệ điều hành — phần cứng — điều kiện thực thi** cần được kiểm tra, dựa trên nhu cầu hỗ trợ và rủi ro chứ không dựa trên danh sách thiết bị ngẫu nhiên.

Bài **“Xây dựng ma trận Android, iOS, phiên bản hệ điều hành và thiết bị”** thuộc chương **“Chiến lược kiểm thử”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trong bài này, hai nền tảng cần có **chung mục tiêu chất lượng** nhưng **khác môi trường, SDK, giới hạn phần cứng và cách thu thập bằng chứng**.

**Tình huống học xuyên suốt — Delivery:** nhân viên giao hàng **A** thuộc `org-1` được phép xử lý đơn **73**, chụp chứng từ, lưu nháp offline và đồng bộ sau khi có mạng. Nhân viên **B** chỉ có quyền đơn **91**, có thể đăng nhập trên cùng thiết bị sau A. Ứng dụng cần camera, vị trí khi đang dùng, thông báo, local DB, liên kết sâu và background upload. Lỗi **B nhìn thấy chứng từ A** có mức nghiêm trọng cao hơn việc icon lệch 2 px. Còn upload thất bại khi mất mạng có thể làm mất chứng từ — cũng phải ưu tiên trong ma trận.

Tất cả phiên bản, mã thiết bị `A-26`/`I-26`, số lượng, kích thước, ngân sách, build, thời hạn và điểm rủi ro dưới đây là **fixture bài học**. Chúng **không phải** kết quả phân tích thị trường, không khẳng định có sẵn kho máy đó, cũng không tuyên bố đây là mọi phiên bản hiện hành. Đội sản phẩm phải cập nhật OS/SDK policy và thống kê thiết bị thực trước mỗi đợt phát hành.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **nền tảng, OS version/API level, SDK targets, loại thiết bị, OEM, màn hình, kiến trúc, môi trường và trạng thái**.
2. Chọn một **tập thiết bị đại diện** theo hỗ trợ chính thức, mức độ sử dụng, đường đi rủi ro cao và thay đổi OS.
3. Giải thích vì sao **Android minSdk/targetSdk/compileSdk** và **iOS deployment target/Xcode SDK** không thay thế nhau.
4. Lập bảng có ID, cấu hình, hành trình kiểm thử, kết quả, bằng chứng và chủ sở hữu.
5. Dùng **risk-based selection + equivalence classes + boundary tests + pairwise/t-wise** để giảm số tổ hợp mà không bỏ kiểm tra quan trọng.
6. Tách **unit, integration, simulator/emulator, cloud device lab, physical-device và release-build** tests.
7. Đo coverage bằng **obligations và weight**, không dùng số test chạy hoặc “code coverage 90%” làm bằng chứng duy nhất.
8. Đưa vào ma trận permission, camera, location, offline, background, process death, account isolation, UX lớn/nhỏ và accessibility.
9. Biết cách chạy test matrix trên Android Studio/Firebase Test Lab và Xcode test plans/XCTest trên nhiều thiết bị.
10. Xây **release gates**, quản lý flaky/quarantine và nêu trung thực những tổ hợp chưa có bằng chứng.

## 2. Phân biệt “thiết bị mục tiêu” và “một ca test”

Một **device profile** là tổ hợp đặc điểm cơ bản của máy hoặc môi trường thử nghiệm. Một **test case** là hành động/câu hỏi có điều kiện đầu vào, kỳ vọng, bước thực hiện và bằng chứng. Chạy `testCase=UploadInterrupted` trên `device=A-36P` là một **execution**, không phải tạo một device mới.

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Platform** | Android, iOS/iPadOS | Chọn SDK/runtime/hệ sinh thái |
| **OS version / API level** | Android 13 API 33, iOS 18 | Hành vi OS, permission và availability |
| **App build config** | `minSdk=26`, `targetSdk=36`, iOS deployment 17 | Tập thiết bị hỗ trợ và thay đổi hành vi |
| **Device model/OEM** | Phone Samsung, Pixel, iPhone, iPad | Chipset, camera, lifecycle/OEM policy |
| **Form factor/window** | Phone compact, foldable, tablet, split-screen | Layout/insets/navigation |
| **Hardware capability** | NFC/camera/GPS/Bluetooth/biometric | Feature detection và fallback |
| **Environment** | Emulator/Simulator, cloud physical, local physical | Khả năng tái lập và giới hạn phần cứng |
| **Runtime state** | Online/offline, permission denied, low storage | Điều kiện phát sinh lỗi |
| **Account/tenant** | A/`org-1`, B/`org-2` | Bảo vệ dữ liệu và quyền |
| **Test case** | `TM-14` camera permission bị từ chối | Câu hỏi kiểm thử cụ thể |
| **Execution record** | `TM-14 × A-33 × build-42` | PASS/FAIL/BLOCKED có bằng chứng |

**Đừng đếm một test chạy 100 lần trên cùng AVD như “100 loại máy đã được bao phủ”.** Tần suất chạy giúp phát hiện flaky; độ phủ nền tảng/thiết bị là trục khác.

### 2.1. Ma trận là một tập quan hệ, không phải bảng khổng lồ tất cả tổ hợp

Có thể hình dung một record:

~~~text
Execution:
  testCaseId: TM-14
  profileId: A-33
  buildId: delivery-2.4.0-rc2
  deviceType: physical
  platform: Android
  osVersion: 13
  apiLevel: 33
  manufacturer: OEM-A
  network: offline
  permissionState: camera-denied
  accountFixture: B
  expected: Scanner không mở, có lý do và fallback
  outcome: PASS
  evidenceRef: artifact://.../tm14-a33-rc2
  observedAt: 2026-12-15T09:00:00+07:00
~~~

Đây là **schema minh họa**, không phải một test execution đã thực sự xảy ra hay URL có thật. `evidenceRef` là một liên kết nội bộ **giả**; bài không tự tạo artifact. Production cần quản lý loại data nhạy cảm trong logs/screenshots; không xuất raw token, tên khách hay ảnh chứng từ lên CI public.

## 3. OS version khác SDK target, và khác cả hardware generation

### 3.1. Android: ba lớp SDK

| Trường | Ý nghĩa | Tác động vào ma trận |
| --- | --- | --- |
| `minSdk` | API Android tối thiểu mà APK/AAB định hỗ trợ | Cần test cận dưới, không gọi API mới thiếu guard |
| `targetSdk` | Mức hành vi OS mà app tuyên bố hướng tới | Một số breaking changes chỉ áp dụng khi target đạt mức nhất định |
| `compileSdk` | API dùng để compile, không phải OS chạy thực | Không đủ để chứng minh runtime compatibility |
| `Build.VERSION.SDK_INT` | API level **của thiết bị đang chạy** | Chọn code path/permission/availability đúng |
| Play target API requirement | Quy định Play theo loại app và thời điểm | Cần kiểm tra theo release date, không tự dùng năm cũ |
| Manufacturer firmware | ROM/OEM build, security patch | Có thể ảnh hưởng background, camera, notification |

Ví dụ **fixture** Delivery Android: `minSdk=26`, `targetSdk=36`, `compileSdk=36`. APK có thể chạy trên Android 8.0 API 26 nếu app code/dependencies tương thích, nhưng code có `NotificationManager` hoặc camera API riêng cho 33/34/36 phải guard. Test chạy trên API 36 **không thay** test min API 26; ngược lại, test API 26 **không thấy** thay đổi predictive back/edge-to-edge của API 35–36 khi target 36.

**Android 16 = API 36**, và thay đổi đối với app **target API 36** bao gồm edge-to-edge/predictive back và large-screen windowing tùy điều kiện; kiểm thử phải ghi cả **OS API và targetSdk**. Không suy “nếu SDK build thành công trên 36 thì mọi OEM/OS thấp đều an toàn”.

### 3.2. iOS: deployment target không phải phiên bản SDK của Xcode

- **Minimum Deployment Target** xác định phiên bản iOS/iPadOS thấp nhất app được cài/chạy.
- **SDK/Xcode version** quyết định API compile và một số hành vi phát hành; không có thuật ngữ `targetSdkVersion` tương đương trực tiếp Android.
- **Availability checks** như `if #available(iOS 18.0, *)` quyết định lúc nào dùng API mới.
- **Device model/SoC** giới hạn OS có thể cài, feature hardware và framework support; không thể chọn tuỳ ý một iPhone mới chạy mọi iOS cũ.
- **iPadOS** cần kiểm tra form factor/multiwindow/keyboard/Stage Manager nếu app tuyên bố hỗ trợ; đừng coi simulator iPhone tương đương iPad.
- **Simulator runtime** là OS mô phỏng trên Mac, không phải firmware/hiệu năng của iPhone thật.

Ví dụ fixture: Deployment Target `iOS 17`, môi trường kiểm tra gồm iOS 17, 18, 26 và iPadOS 26 **nếu thiết bị thực sự tương thích với phiên bản đó**. Đó là tập minh họa, **không tuyên bố đầy đủ mọi phiên bản đang tồn tại**. Khi danh mục OS hoặc support policy thay đổi, cập nhật ma trận trước vòng release mới.

### 3.3. Chuẩn hóa cách ghi phiên bản

Ghi `Android 14 / API 34`, `Android 15 / API 35`, `Android 16 / API 36`; không chỉ ghi “Android mới”. Với iOS, ghi cả version chính và patch nếu lỗi cụ thể, ví dụ `iOS 18.x`, kèm build hệ điều hành khi debug regression. Khi cập nhật targetSdk mà giữ OS, một số hành vi cũng có thể đổi: **build config là chiều độc lập**, không được bỏ khỏi báo cáo.

## 4. Phân tách ba loại ma trận: hỗ trợ, thực thi và bằng chứng

| Ma trận | Câu hỏi | Hàng/ô ví dụ |
| --- | --- | --- |
| **Support matrix** | App **cam kết** chạy ở nền tảng/hardware nào? | Android API 26–36, iOS từ 17 trên máy Apple hỗ trợ |
| **Execution selection matrix** | Team **chọn** chạy test nào ở cấu hình nào? | `TM-28` trên A-36P và I-26 |
| **Evidence/results matrix** | Đã chạy **build nào, ngày nào, ra kết quả gì**, có logs không? | `TM-28/A-36P/rc2 = PASS` |
| **Release gate matrix** | Tổ hợp nào bắt buộc PASS để phát hành? | `P0 account isolation` trên 2 platform và real device |
| **Production monitoring** | Sau rollout, ngoài lab đang có sự cố theo OS/OEM nào? | Crash/ANR/error theo API/OS/firmware (đã ẩn danh) |

**Không nhầm support = đã test**. Có thể app cam kết Android API 26–36 nhưng lab chỉ có 6 API boundary samples; những mức ở giữa được hỗ trợ dựa trên **equivalence/telemetry/coverage justification**, không phải bằng chứng đã chạy từng patch. Báo cáo cần công khai “chưa test tổ hợp nào” và lý do rủi ro chấp nhận.

### 4.1. Khi nào cần mở rộng hỗ trợ thay vì chỉ thêm một thiết bị test?

Nếu ứng dụng cần camera chuyên dụng hoặc NFC bắt buộc, điều kiện support phải phản ánh feature availability, không chỉ `minSdk`. Nếu app được thiết kế cho phone nhưng Play cho cài trên tablet/Chromebook, cần test adaptive UI/fallback hoặc khai báo supported devices đúng chính sách. Apple App Store cho iPad/iPhone tùy build và deployment target; danh sách thiết bị tương thích cần khớp product specification, không tự cấm sau login vì QA thiếu máy.

## 5. Dữ liệu đầu vào để chọn thiết bị: không chỉ thị phần

Ưu tiên nguồn có thể giải thích được:

1. **Danh sách thiết bị được hỗ trợ** do product quyết định (OS min, form factor, hardware).
2. **Phân bố người dùng thật** từ analytics đã giảm thiểu dữ liệu (Android API/OEM/model, iOS/iPadOS versions, tỷ lệ thiết bị), không cần ID cá nhân.
3. **Crash/ANR/regression clusters** theo OS/thiết bị phiên bản app (nếu đã có production).
4. **Thay đổi OS và target SDK**: permission, edge-to-edge, background restrictions, storage, system UI.
5. **Những chức năng đòi máy thật**: camera image processing, GPS, biometrics, Bluetooth/NFC, thermal, battery, notification delivery.
6. **Tính đa dạng thiết bị**: máy RAM ít, nhiều màn, foldable, iPad đa cửa sổ, OEM background restrictions, screen readers.
7. **Nhóm người dùng và accessibility**: font lớn, giảm chuyển động, TalkBack/VoiceOver, keyboard/switch input.
8. **Rủi ro bảo mật/nghiệp vụ**: A→B account switch, mất chứng từ, auth refresh, offline outbox idempotency.
9. **Chi phí duy trì lab và CI**: thời gian test, thiết bị vật lý, dịch vụ cloud, runner/tooling.
10. **Mức độ tin cậy của dữ liệu**: tránh dùng thị phần toàn cầu để thay thế phân bố users doanh nghiệp của Delivery.

### 5.1. Ví dụ ưu tiên theo số liệu giả định

Giả định báo cáo telemetry 30 ngày của Delivery cho thấy **Android API 33/34 chiếm 55% phiên**, Android API 35/36 chiếm **30%**, Android API 26–32 chiếm **15%**. Các tỷ lệ **cộng 100%** và **chỉ là dữ kiện bài học**, không phải thống kê thị trường 2026. Ma trận cần có đại diện mỗi strata nhưng **không phân bổ đúng 55/30/15 số ca** vì một API cũ ít người vẫn có rủi ro crash/không cài được, còn API mới có breaking changes.

Ví dụ **P0 “không rò data A sang B”** phải test cả Android/iOS bất kể nhóm nào có nhiều người; **P2 màu icon** có thể chạy snapshot ở vài kích thước và locale mà không nhân trên mọi OS.

## 6. Chọn trục: nền tảng, OS, form factor và môi trường

Một danh sách chiều đầy đủ thường gồm:

| Trục | Giá trị ví dụ | Điều muốn phát hiện |
| --- | --- | --- |
| Platform | Android / iOS / iPadOS | SDK và OS differences |
| OS/API band | Android API 26,31,33,34,35,36; iOS 17,18,26 | Permission, API availability, behavior |
| Target/build config | debug / rc / release, targetSdk 35/36 nếu đang migrate | Target-gated regressions |
| OEM/model | Pixel-like, Samsung-like, low-end OEM, iPhone, iPad | Vendor policy, chipset, screens |
| CPU/ABI | ARM64, x86_64 emulator, device supported ABI | Native libraries/packaging |
| RAM/thermal/storage | Low RAM, disk low, heat/throttle | Process death, ENOSPC, performance |
| Form factor | Compact phone, large phone, foldable, tablet | Insets, split screen, orientation |
| OS display settings | Font 100/200%, dark mode, display size, contrast | Clipping/legibility |
| Accessibility | TalkBack, VoiceOver, Reduce Motion, switch controls | Focus order, labels, usability |
| Network | Wi-Fi, cellular/metered, offline/captive/roaming | Retry, auth, battery data cost |
| Permissions | Never asked, allowed, denied, limited, revoked | OS prompt/fallback |
| App lifecycle | cold, warm, background, process death, reboot | Restore state, job correctness |
| Account/tenant | A, B, logged out, expired session | Data isolation and auth |
| Locale/timezone | `vi-VN/Asia/Ho_Chi_Minh`, `en-US/America/Los_Angeles` | Text, dates, decimal, sorting |
| Data scale | Empty, 1 item, 1000 offline rows, large image | Pagination, migrations, memory |
| Distribution | Play internal, TestFlight/sandbox, production-like | Signing, entitlements, store behavior |

**Không tạo full Cartesian product vô điều kiện**. Cần liên kết *trục nào thực sự ảnh hưởng test nào*. Test logic tính tổng giá không cần chạy trên từng OEM; test background upload cần mạng/pin/OS thật. Ma trận có ý nghĩa khi mỗi ô có **lý do được chọn** và kết quả có bằng chứng.

## 7. Số tổ hợp tăng nhanh: cần phương pháp giảm có kiểm soát

Giả sử ban đầu có:

- **12** hành trình nghiệp vụ.
- **12** device profiles đại diện Android/iOS.
- **3** network states (online unmetered, metered, offline).
- **2** account states (A, B).
- **2** locales (vi-VN, en-US).

Nếu thử mọi tổ hợp: \(12 \times 12 \times 3 \times 2 \times 2 = 1.728\) lượt execution, **chưa kể** permission/rotation/low storage/release build. Con số này minh họa **bùng nổ tổ hợp**, không có nghĩa cần chạy đủ 1.728 lần để đảm bảo chất lượng.

### 7.1. Ba kỹ thuật giảm ma trận

- **Equivalence partitioning:** gom OS thành nhóm có cùng hành vi liên quan. Với thông báo, Android trước API 33 và API 33+ khác nhau về `POST_NOTIFICATIONS`; nhưng mỗi nhóm vẫn cần điểm boundary và targetSdk phù hợp.
- **Boundary value analysis:** test chính tại ngưỡng thay đổi như `minSdk=26`, OS permission API 33, OS UI API 35/36, iOS minimum deployment 17 và model hỗ trợ mới/cũ.
- **Pairwise/t-wise:** chọn tập cấu hình để **mọi cặp** (hoặc bộ ba) giá trị của các trục quan trọng xuất hiện ít nhất một lần, dưới **ràng buộc khả thi**. Pairwise không thay test riêng cho race 3–4 yếu tố hay security exploit.

Một ví dụ test trọng yếu là **“B login + process death + offline outbox A + callback retry”** — tương tác bốn chiều. Nếu chỉ pairwise mà không tạo test này một cách có chủ đích, vẫn có thể bỏ sót rò dữ liệu nghiêm trọng.

### 7.2. Những kết hợp không hợp lệ phải được loại

- iPhone model không hỗ trợ một phiên bản iOS giả định.
- Emulator không có cảm biến/NFC/biometric thực, nhưng test lại mong đo sensor accuracy.
- Android API 26 mà test `POST_NOTIFICATIONS` runtime dialog như API 33.
- iOS simulator và yêu cầu “xác minh camera chất lượng vật lý” — **không tương đương**.
- Một build có `minSdk=26` nhưng native dependency chỉ hỗ trợ ABI khác máy.
- Một app không có iPad target/capability nhưng test cố xem đó là platform được cam kết.

Khi pairwise generator tạo tổ hợp không khả thi, phải có **constraint solver/feasibility filter**, không báo “test pass” bằng cách bỏ qua nguyên nhân.

## 8. Profile catalog mẫu: 12 cấu hình có mục đích khác nhau

Dưới đây là **fixture kho lab được giả định có thể cung cấp**, không phải danh sách đề xuất mua cụ thể. Nhóm Android API thấp nên dùng máy đã giữ phiên bản OS thích hợp (không mặc định downgrade chính hãng được). iPhone được chọn phải hỗ trợ và đang thực sự chạy phiên bản nêu trong record.

| Profile ID | Nền tảng và phiên bản | Thiết bị/môi trường | Lý do chọn | Nhóm test phù hợp |
| --- | --- | --- | --- | --- |
| **A-26** | Android 8.0 / API 26 | Phone thấp RAM, **physical**, ROM cũ | Boundary `minSdk=26`, process/memory/legacy permission | Install, startup, DB, offline |
| **A-31** | Android 12 / API 31 | Phone OEM B, **physical** | Background/OEM, location approximate, lifecycle | WorkManager, auth, GPS |
| **A-33** | Android 13 / API 33 | Phone tầm trung, **physical** | Runtime notification permission | Push/permissions |
| **A-34** | Android 14 / API 34 | Phone **AVD emulator** | Permissions/selected photos, automation ổn định | UI automation, intent picker |
| **A-35** | Android 15 / API 35 | **Foldable AVD** | Adaptive layout, edge-to-edge/insets | Rotation, hinge, large font |
| **A-36P** | Android 16 / API 36 | Phone **physical** | Target 36 changes, camera/performance thật | Navigation, camera, jobs |
| **A-36T** | Android 16 / API 36 | Tablet/large screen **AVD** | `sw600dp` resize/multiwindow behavior | Layout, orientation, split view |
| **I-17** | iOS 17.x | iPhone tương thích **physical** | Minimum deployment boundary | Install, auth, storage |
| **I-18** | iOS 18.x | iPhone tương thích **physical** | OS regression + permissions | Photo picker, push, URLSession |
| **I-26** | iOS 26.x | iPhone tương thích **physical** | Newer OS/system UI + hardware | Camera, lifecycle, accessibility |
| **I-26S** | iOS 26.x | iPhone **Simulator** | CI deterministic UI/locale/permissions | XCTest/UI snapshots |
| **P-26** | iPadOS 26.x | iPad tương thích **physical** | Windowing, tablet, pointer/keyboard | Adaptive UI, multiwindow |

**Đây là tối thiểu một tập mẫu**, không phải “12 máy đủ cho mọi ứng dụng”. Nếu Delivery cần NFC, Bluetooth thiết bị chuyên dụng, camera định vị barcode hoặc smartwatch companion, phải bổ sung cấu hình có capability đó. Nếu business chỉ hỗ trợ iPhone mà không hỗ trợ iPad, hãy cập nhật support matrix và lý do, không dùng máy iPad làm gánh nặng không cần.

### 8.1. Những khoảng trống được ghi rõ

- Android API 27–30/32 và iOS patch versions không có từng máy riêng trong fixture; bù bằng AVD/snapshot/telemetry/compatibility tests khi rủi ro xuất hiện.
- iOS 17.x trên máy đời cũ cần lab giữ OS đó; **không giả có thể downgrade thiết bị mới**.
- A-36T là **AVD**, không thay kiểm tra tablet vật lý cho nhiệt, cảm biến và OEM windowing.
- Foldable AVD kiểm tra layout/hinge logic nhưng không tái hiện toàn bộ behavior phần cứng thật.
- Một bản phát hành có thêm OS mới sau thời điểm lập bảng phải cập nhật profile và regression obligations trước release.

## 9. Chọn “smoke”, “risk” và “extended” matrix theo vòng CI

Thay vì chạy tất cả 12 profiles và mọi test sau mỗi commit, xây ba tầng:

| Tầng | Khi chạy | Chọn cấu hình | Nội dung |
| --- | --- | --- | --- |
| **PR smoke** | Mỗi pull request | 1–2 AVD (boundary trọng yếu) + 1 iOS Simulator hợp lệ | Unit, fast integration, login, basic nav, API contracts |
| **Daily risk matrix** | Hàng ngày/qua đêm | OS boundary samples, selected physical/cloud | Permission, offline, account switch, crash, main UI |
| **Pre-release extended** | Trước phát hành | Toàn bộ baseline profiles khả dụng + high-risk combinations | Real camera/GPS/notification, lifecycle/OS changes, accessibility/performance |
| **Post-release monitoring** | Canary/phát hành dần | Telemetry OS/OEM theo cohort đã ẩn danh | Crash-free users, ANR, auth failures, sync/data-loss signals |

**Đây là nhịp gợi ý**, không SLA bắt buộc. PR không phải lúc nào cũng cần mọi physical device; một thay đổi camera stack nên kích hoạt **on-demand physical camera suite**, còn thay đổi auth/DB cần mở rộng risk matrix ngay trước merge. Dùng path/feature risk để quyết định khi nào nâng tầng.

### 9.1. Release build phải được kiểm tra riêng

Debug build khác release bởi **R8/ProGuard**, optimization, signing, entitlements, push configuration, API keys, network security, app groups và StoreKit/Billing test setup. Một bài kiểm thử SDK xanh trên emulator debug **không thay** việc cài **signed release candidate** từ kênh nội bộ/TestFlight lên thiết bị thật. Apple khuyến cáo **luôn test release build trên thiết bị vật lý**; Simulator không thể mô phỏng đủ hardware/performance.

## 10. Bản đồ rủi ro ưu tiên trước khi chọn máy

Risk-based selection cần định nghĩa cả **hậu quả** và **khả năng gặp**, không đơn thuần đếm thiết bị. Dùng thang ví dụ:

- **Impact (I):** 1 = cosmetic, 3 = mất tính năng tạm, 5 = rò dữ liệu/mất chứng từ/thu phí sai.
- **Likelihood (L):** 1 = hiếm với bằng chứng, 5 = thường xuyên qua telemetry/repro.
- **Exposure (E):** 1 = ít người/tính năng phụ, 5 = hành trình cốt lõi/nhóm người lớn.
- **Risk score = I × L × E**. Điểm **từ 1 đến 125**, chỉ là **heuristic của lớp học**, không phải thang chuẩn ISO.

Ví dụ:

| Rủi ro | I | L | E | Điểm | Bắt buộc |
| --- | ---: | ---: | ---: | ---: | --- |
| B xem ảnh chứng từ A sau account switch | 5 | 3 | 5 | **75** | **P0, cả hai platform** |
| Mất outbox khi process death/offline | 5 | 3 | 4 | **60** | **P0, real device ở mỗi platform** |
| Server nhận duplicate retry tạo 2 receipt | 5 | 2 | 4 | **40** | **P0, integration/backend** |
| Camera crash khi permission bị thu hồi | 4 | 3 | 4 | **48** | P1, OS permission boundaries |
| App chạy sai trên Android 16 target36 large screen | 3 | 4 | 3 | **36** | P1, API36/foldable/tablet |
| Font lớn cắt chữ “Gửi chứng từ” | 3 | 3 | 3 | **27** | P1, screen reader/font |
| Icon có bóng lệch ở dark mode | 1 | 3 | 2 | **6** | P2, snapshot subset |

**P0 không bị hạ ưu tiên chỉ vì risk score của lỗi camera cao/thấp hơn.** Security/privacy, data loss, không thể hoàn tác và requirement pháp lý có thể đặt **criticality override**. Rủi ro từ telemetry phải được đánh giá lại sau release.

### 10.1. Ma trận theo nghĩa vụ phủ (coverage obligations)

Thay vì “mọi ô xanh”, tạo mỗi nghĩa vụ kiểm thử như:

~~~text
OBL-01:
  "A/B account isolation"
  priority: P0
  mandatory:
    - Android physical >= 1
    - iOS physical >= 1
    - backend authorization test >= 1
  required states:
    - A -> logout -> B
    - B opens A deep link/push/cache
  evidence:
    - no PII leak; server denies unauthorized request

OBL-02:
  "Offline file + outbox survival"
  priority: P0
  mandatory:
    - Android physical
    - iOS physical
  states:
    - offline, process death, restart, reconnect
  evidence:
    - file checksum stable; operationId unchanged; one receipt
~~~

Mỗi obligation rõ **platform/device type, conditions, pass criteria**, nên dù CI có 10.000 unit tests, **OBL-01 vẫn chưa đạt** nếu thiếu kiểm thử thiết bị và backend cho ca A→B.

## 11. Đo coverage đúng nghĩa: row pass, dimensions và rủi ro

Ba KPI khác nhau:

1. **Execution pass rate** = số executions `PASS` / số executions đã chạy ra kết quả `PASS/FAIL`; **không đưa BLOCKED vào mẫu số rồi lờ đi**. Đây chỉ đo test đã thực thi.
2. **Obligation coverage** = số obligations **đã có bằng chứng đạt** / tổng obligations cần cho một gate. BLOCKED/NOT_RUN **không được xem là đạt**.
3. **Risk-weighted obligation coverage** = tổng trọng số nghĩa vụ đạt / tổng trọng số nghĩa vụ **được cam kết**. Vẫn cần quy định P0 nào tuyệt đối không được thiếu.

Ví dụ tám nghĩa vụ với trọng số đã quy định từ trước:

| Nghĩa vụ | Trọng số | Kết quả ví dụ |
| --- | ---: | --- |
| O1 — A/B privacy | 5 | PASS |
| O2 — Offline no-data-loss | 5 | PASS |
| O3 — Backend idempotency | 5 | PASS |
| O4 — Camera permission | 4 | PASS |
| O5 — Background recovery | 4 | PASS |
| O6 — Large-screen layout | 3 | PASS |
| O7 — Accessibility text/screen reader | 3 | PASS |
| O8 — Secondary locale | 2 | BLOCKED |

Tổng trọng số: \(5+5+5+4+4+3+3+2=31\). Phần đã có bằng chứng PASS: \(29\). Risk-weighted coverage là \(29/31 \approx 93,55\%\); obligation coverage không trọng số \(7/8=87,5\%\). **O8 vẫn BLOCKED, không được đổi thành PASS chỉ để vượt ngưỡng 90%**. Một release gate có thể yêu cầu O1/O2/O3 tuyệt đối PASS, tổng trọng số ≥90%, không có Sev1 đang mở, và **chủ sở hữu ký chấp nhận O8** nếu policy cho phép. Nếu O8 là nghĩa vụ pháp lý/accessibility bắt buộc, thì **không thể waiver chỉ vì số phần trăm cao**.

### 11.1. Tránh “code coverage = device coverage”

Line coverage 90% trong JUnit/XCTest có thể không hề chạm permission prompt, microphone device, camera autofocus hoặc OS process death. Ngược lại, chạy một UI test trên 12 máy có thể cho device coverage lớn nhưng chỉ chạm màn login. Cần **hai chiều: logic/behavior và môi trường**. Đếm đúng cặp `(obligation, profile, environment)` theo requirement, và lưu kết quả của đúng **release build**.

## 12. Phân tầng kiểm thử: cùng một lỗi, bằng chứng khác nhau

Không nên chuyển toàn bộ regression thành UI automation chạy trên thiết bị thật: chậm, khó kiểm soát và tốn công debug. Một chiến lược hợp lý dùng nhiều tầng với trách nhiệm khác nhau:

| Tầng | Ví dụ kiểm thử | Môi trường điển hình | Phát hiện tốt | Không thay thế |
| --- | --- | --- | --- | --- |
| **Pure unit** | Session epoch A→B, retry policy, checksum, date formatting | JVM/JUnit, Swift Testing/XCTest | Logic deterministic/edge cases | Permission/OS callback thật |
| **Component/contract** | Repository, database migration, API error mapping | In-memory DB, local DB, fake server | Tích hợp model/storage/protocol | OEM power policy/hardware |
| **Android instrumentation** | Compose UI, Activity/Fragment, permission flow | AVD/physical Android | OS integration, navigation, lifecycle | Tất cả OEM/device quirks |
| **iOS XCTest UI/integration** | SwiftUI/UIKit navigation, screen states, scene callbacks | Simulator/physical iPhone | Hành vi UI/OS và accessibility | Camera/thermal/push behavior thật |
| **Cloud device lab** | Nhiều API/OEM/form factor được hỗ trợ | Firebase Test Lab/managed devices | Heterogeneity và run artifacts | Mọi cấu hình private network/physical accessory |
| **Manual exploratory** | Camera bóng tối, độ trễ GPS, TalkBack/VoiceOver, stylus | Máy thật | Human UX/sensors/edge cases | Deterministic regression toàn bộ |
| **End-to-end backend** | Auth, idempotency, push tap, upload checksum | Staging có dữ liệu giả | Cross-system state and security | Đặc thù màn hình/OEM |
| **Release build verification** | R8, signing, entitlements, cold start | Signed RC trên thiết bị thật | Khác biệt cấu hình production | Coverage logic ở unit |

### 12.1. Quy tắc chọn tầng rẻ nhất nhưng đủ tin cậy

- Logic “tại `t=300s` command hết hạn” → **unit fake clock**.
- “Android API 33 user nhấn Deny trên `POST_NOTIFICATIONS`” → **instrumentation/physical** với OS 33+; unit chỉ kiểm tra reducer.
- “Ảnh chụp bằng CameraX khác màu trên một chip camera cụ thể” → **physical device**; emulator không có camera thật.
- “SwiftUI dynamic type 200% không cắt nút” → **XCTest snapshot/UI** và **iPhone/iPad physical** mẫu.
- “A logout khi offline, B login, WorkManager retry dùng token ai?” → **repository/backend integration + real lifecycle test**, không chỉ fake network.
- “FCM/APNs có hiển thị notification sau user permission denied không?” → **thiết bị thật + cấu hình provider/sandbox** khi có.
- “Graph layout thích ứng khi Android tablet bị split screen” → AVD large screen đủ để catch nhiều layout faults, thêm physical khi UX/hardware risk lớn.

### 12.2. Golden test không đồng nghĩa test release

Một screenshot giống golden trên Simulator không chứng minh push/permissions/battery đúng; ngược lại một physical smoke xanh không chứng minh các trường hợp đồng thời. Chia **assertions theo đúng ý nghĩa bằng chứng** để giảm câu “đã test rồi” không kiểm chứng được.

## 13. Android Studio, Gradle Managed Devices và Firebase Test Lab

### 13.1. Chạy instrumentation trên nhiều Android configs

Android Studio hỗ trợ **Select Multiple Devices** khi chạy instrumented test, hiển thị **Test Matrix** theo các thiết bị đã chọn. Điều này hữu ích cho một suite nhỏ cần biết cùng test có fail trên AVD API 26, API 33 hay API 36 không.

**Firebase Test Lab** cho phép khai báo các chiều như model, OS version, locale và orientation để chạy trên thiết bị lab phù hợp. Lưu ý: nếu đưa nhiều giá trị vào mỗi chiều và provider tạo **mọi tổ hợp hợp lệ**, số executions/chi phí có thể tăng nhanh — cần giới hạn hoặc phân chia matrix runs theo risk.

Không mặc định cloud lab có mọi OEM/OS patch, camera accessory hoặc account đã đăng nhập dịch vụ nội bộ. Trước khi đặt gate, kiểm tra **device catalog thật**, auth access, data reset, test account và vùng lab.

### 13.2. Ví dụ Android instrumentation ở mức ý tưởng

~~~kotlin
// Ví dụ UI test; thay resource IDs theo ứng dụng thật.
@RunWith(AndroidJUnit4::class)
class MainScreenSmokeTest {

    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun openTasksShowsAppropriateState() {
        // Test app inject fake authenticated A and repository,
        // not a production account or network token.
        rule.onNodeWithTag("open_tasks")
            .assertIsDisplayed()
            .performClick()

        rule.onNodeWithTag("tasks_screen")
            .assertExists()

        // Không khẳng định task list đã sync thành công;
        // test dữ liệu A/B cần suite riêng.
    }
}
~~~

**Snippet cần dependency `androidx.compose.ui.test`/`AndroidJUnit4`, project test tags và fake fixtures tương ứng; không phải file có thể build nguyên xi không cần setup.** Để test nhiều thiết bị, chạy cùng APK/test APK trên matrix cấu hình. Android instrumentation có thể kiểm tra permission UI ở thiết bị thật nhưng vẫn cần kiểm soát dialog state và cleanup.

### 13.3. Gradle Managed Devices/AVD theo cấu hình mẫu

~~~kotlin
// build.gradle.kts — đoạn cấu hình định hướng;
// yêu cầu Android Gradle Plugin version hỗ trợ.
android {
    testOptions {
        managedDevices {
            localDevices {
                create("phoneApi33") {
                    device = "Pixel 6"
                    apiLevel = 33
                    systemImageSource = "aosp"
                }
                create("phoneApi36") {
                    device = "Pixel 8"
                    apiLevel = 36
                    systemImageSource = "aosp"
                }
            }
        }
    }
}
~~~

Đây là **mẫu minh họa**, plugin/import/system image và device catalog khả dụng phải đối chiếu **AGP đã dùng**. `aosp` image có thể khác Google APIs/Google Play system image: nếu kiểm tra Play Billing/FCM/Maps cần image và dịch vụ tương ứng, không lấy kết quả AOSP làm bằng chứng đầy đủ. Với CI không cài API 36 image, báo **BLOCKED/SETUP_REQUIRED**, không thay âm thầm API 35 rồi gắn nhãn 36.

### 13.4. Quản lý test data

- Mỗi execution bắt đầu bằng backend dataset giả có **ID riêng/namespace** để chạy song song không tranh chấp.
- Đưa về state quyền permission qua OS commands/test APIs được hỗ trợ; không phụ thuộc trạng thái máy của tester khác.
- Không hardcode production access token vào test APK.
- A/B fixtures cần khác tenant, role và order ownership; một app account duy nhất không kiểm tra được isolation.
- Capture `adb shell getprop ro.build.version.sdk`, manufacturer/model và actual device OS, không suy từ tên emulator.
- Lưu video/logcat/screenshot **đã redact**; rollback image/media/files chứa PII giả khi test kết thúc.
- Phân biệt fail từ test script/ADB/infrastructure với fail thực của app.

## 14. Android OS/API boundaries phải thành test obligations riêng

Mỗi phiên bản có thay đổi áp dụng cho **mọi app** hoặc **chỉ app target API đó**. Đây là vài mốc ảnh hưởng Delivery, **không phải danh sách thay đổi Android đầy đủ**:

| Android | API | Nguy cơ cần test | Kết quả mong đợi |
| --- | ---: | --- | --- |
| Android 8.0 | 26 | `minSdk`, notification channels, legacy storage/process behavior | Cài/chạy, DB, foreground UX đúng |
| Android 12 | 31 | Approximate location, background/FGS restrictions, PendingIntent mutability | Không crash hoặc dùng quyền vị trí sai |
| Android 13 | 33 | `POST_NOTIFICATIONS` runtime, granular media permissions | Denied vẫn dùng app/inbox, không ép |
| Android 14 | 34 | Selected Photos Access, FGS types và permission enforcement theo target/config | Picker/FGS hợp lệ, fallback khi denied |
| Android 15 | 35 | Edge-to-edge enforcement cho target35+ (với ngoại lệ/version), window insets | Form/camera controls không bị che |
| Android 16 | 36 | Predictive back, edge-to-edge target36, large-screen adaptive/windowing | Back stack/insets/tablet resize đúng |

**Android 16 API 36** có thay đổi với **target API 36** về edge-to-edge, predictive back và giới hạn orientation/resizability trên màn có `smallest width ≥ 600dp` với ngoại lệ và các opt-out tạm thời. Vì thế **A-36P** và **A-36T** cùng API nhưng phát hiện lỗi khác nhau. Một test chỉ trên A-36P (phone) có thể bỏ sót tablet bị ép resizable và layout sai.

### 14.1. Cần test hai chiều `OS API × targetSdk` khi nâng SDK

Trong release targetSdk migration 35→36, một gate nên kiểm tra:

| OS thực | Build target35 | Build target36 | Vì sao? |
| --- | --- | --- | --- |
| API 34 | Smoke regression | Smoke regression | Không làm hỏng OS cũ |
| API 35 | Layout/back behavior đã biết | Tương thích OS35 theo target36 | Tách thay đổi target |
| API 36 phone | Baseline | Target-gated predictive back/edge-to-edge | Route/back UI |
| API 36 large screen | Baseline/resizable | Target36 windowing rules | Split/rotate/adaptive |

Không phải tổ hợp nào cũng phải được đưa vào release candidate cuối, nhưng **trong giai đoạn migrate**, so sánh baseline vs new target trên cùng OS giúp chỉ ra nguyên nhân. Đừng nâng targetSdk rồi đổ mọi lỗi cho “OS mới” khi behavior target-gated mới là tác nhân.

### 14.2. Kiểm thử quyền không chỉ ở lần cấp đầu

Trên mỗi boundary liên quan, kiểm tra:
- Permission **never asked** rồi user chọn Allow/Deny.
- “Allow only while using the app”, approximate vs precise nếu feature hỗ trợ.
- Quyền bị user thu hồi trong Settings khi app background.
- OS auto-reset permission sau thời gian không dùng, nơi được hỗ trợ.
- User chọn ảnh giới hạn thay vì thư viện toàn bộ, nơi có API.
- Bấm Back/đóng dialog, xoay màn hoặc activity recreate khi prompt đang mở.
- Quyền tồn tại ở OS nhưng user/account không được backend cấp quyền nghiệp vụ.

Không mô phỏng **`POST_NOTIFICATIONS` runtime dialog trên API 26** như API33; đó là một **invalid case**, không phải FAIL. Với nền tảng API cũ, cần kiểm tra notification settings/channels nếu có.

## 15. Android OEM, RAM, camera, năng lượng và form factor thật

**API level giống nhau không đồng nghĩa thiết bị hành xử hệt nhau**. OEM có thể tùy chỉnh power saver, launcher, permission screens, camera drivers, battery optimization và background process policies. Pixel-like AVD chạy tốt không bác bỏ báo cáo của user trên một model Samsung/Xiaomi/OEM khác.

### 15.1. Nhóm nghĩa vụ phụ thuộc phần cứng

| Feature | Emulator có thể giúp | Cần physical vì |
| --- | --- | --- |
| Camera permission UI | Có | Autofocus, low light, image orientation, hardware codec |
| Barcode/QR scan | Có thể feed ảnh giả | Khoảng cách, rung, ánh sáng, độ trễ thật |
| GPS/location state | Inject mock location | Precision/accuracy/time-to-first-fix, indoor behavior |
| Bluetooth/NFC | Test app policy qua fakes | Chip/antenna/permission/OEM behavior |
| Offline outbox/reboot | Có thể tạo OS lifecycle | Flash/disk pressure, OEM eviction, battery policies |
| Long-running upload | Network shaping | Radio switching/thermal/battery/data cost |
| Biometric | Fake prompts trong test | Enrollment/hardware class và security UX |
| Background jobs | Test constraints APIs | Doze/quota/OEM policy trên máy thật |
| Large-screen foldable | AVD resize/hinge | Posture sensor, transition/frame jank và touch thật |
| Push notification | Fake payload/FCM test | OS/Play services/OEM notification delivery |

### 15.2. RAM thấp và storage low là hai trục khác nhau

- **RAM thấp** khiến OS thu hồi process và làm lộ bug khôi phục state; đừng dùng `System.gc()` như cách mô phỏng process death.
- **Storage low** khiến SQLite/Room, file staging hoặc downloads báo `ENOSPC`; không phải lỗi mạng.
- **Thermal throttling** làm giảm tốc độ camera/encoding và gây app-not-responding; đừng chỉ chạy benchmark trên AVD.
- **ABI/native library** như camera codec/ML kit có thể crash trên ARM64 dù x86_64 emulator xanh; cần ABI coverage theo `minSdk`/supported devices.
- **OEM permissions/battery saver** có thể thay đổi dispatch latency, không có nghĩa WorkManager hứa SLA.
- **Accessibility services** tiêu hao CPU/ảnh hưởng focus: test TalkBack cùng text size và màn nhỏ, không chỉ kiểm tra labels ở component tests.

## 16. iOS/Xcode: Test Plans, Simulator destinations và thiết bị vật lý

### 16.1. Một test plan có nhiều cấu hình chạy

Trong Xcode, **Test Plans** cho phép gom test targets/suites và cấu hình **language, region, launch arguments, environment variables, simulated location** cùng các lựa chọn test liên quan. Có thể dùng cùng test logic chạy trên iPhone Simulator 17/26, thay locale, hoặc chạy physical destinations trong workflow CI phù hợp.

Ví dụ cấu trúc định hướng:

~~~text
DeliveryRelease.xctestplan (conceptual)
  Config: FastSmoke
    device: iPhone Simulator available runtime
    language: vi-VN
    mockServer: true
    tests: LoginTests, NavigationSmokeTests

  Config: LocaleAndA11y
    device: iPhone Simulator
    language: en-US
    contentSizeCategory: extraExtraExtraLarge
    tests: FormsAccessibilityTests

  Config: Integration
    device: physical supported iPhone
    mockServer: false (staging)
    tests: CameraProofTests, AccountIsolationTests

  Config: TabletUI
    device: compatible iPad / iPad Simulator
    multiwindow: targeted scenarios
    tests: AdaptiveLayoutTests
~~~

Đây là **sơ đồ test strategy**, không phải định dạng JSON thực của `.xctestplan` hay cú pháp Xcode có thể chạy trực tiếp. Test Plan configuration có thể đặt nhiều giá trị, nhưng device destination cụ thể còn phụ thuộc scheme, Xcode CLI/CI routing và máy đã kết nối; **đừng coi `device: ...` là field Xcode plan đã được xác nhận**.

### 16.2. XCTest, Swift Testing và UI tests

- **XCTest unit/integration:** logic Swift, data flow, app services với fakes; UI tests dùng XCTest UI testing APIs.
- **Swift Testing:** framework mới cho nhiều test logic Swift với traits/tags, clock/data fixtures; vẫn cần kiểm tra khả năng tích hợp từng target/runner.
- **Xcode Test Plans:** tổ chức suites, configurations; thích hợp tạo nhóm smoke/regression/locale.
- **Repeated testing:** chạy nhiều lần để phát hiện flaky, không nhầm “5 lần trên simulator” với “5 device models”.
- **Result bundles/xccresult:** capture test results, attachments, screenshots, build/run destination.
- **Xcode Cloud hoặc CI trên Mac:** có thể chạy nhiều cấu hình khi có hardware/runtimes; không giả có tất cả iPhone models/runtimes cùng lúc.

### 16.3. Simulator không thay iPhone thật

Apple nêu rõ Simulator có thể thiếu khả năng phần cứng hoặc hiệu năng khác thiết bị thật; khi xác minh **release build**, nên luôn chạy trên **physical device**. Những thứ cần thiết bị thực tùy feature gồm sensor accuracy, camera focus, thermal/low power behavior, APNs background handling, Face ID/Touch ID ở mức thật, accessory Bluetooth và radio. Simulator vẫn tốt để test **layout, localization, navigation, deterministic mock services**, vì chạy nhanh và điều khiển được.

## 17. iOS/iPadOS device coverage: nhỏ, lớn, cũ, mới và nhiều cửa sổ

Một “iOS device” không phải tất cả Apple devices:

| Loại | Rủi ro | Test nên có |
| --- | --- | --- |
| iPhone còn được hỗ trợ chạy minimum iOS | API availability, keychain/accessibility khác | Install/cold start, auth, DB migration |
| iPhone OS gần nhất trong lab | Changes in UI/sheet/navigation/permission | Full core journeys và restore |
| iPhone nhỏ | Keyboard, safe area, Dynamic Type | Forms, buttons, orientation |
| iPhone lớn | One-handed UX, edge cases in layout | Scan/review, split views nếu có |
| iPad | Split view, keyboard/pointer, scene life cycle | Multiwindow, list-detail, account scope |
| iPhone camera hardware khác | Lens, depth/capture formats | Camera permission/scan, photo orientation |
| iPhone đang Low Power Mode | Background/sync timing | URLSession/BGTask fallback |
| Thiết bị không có capability cần | Feature availability | Disable gracefully, no crash |

### 17.1. Cẩn thận với iPad nhiều Scene

Một iPad có hai cửa sổ Delivery: window 1 đang hiển thị A, window 2 hiển thị B (nếu app hỗ trợ multi-account). Ma trận phải quyết định **session là global hay scene-scoped** và test theo thiết kế, không tự dùng một `currentUser` mutable singleton làm giả. Khi logout A, cache của A không được lộ trong cửa sổ B, pending navigation hoặc background completion. Với app không hỗ trợ nhiều account đồng thời, test đúng policy “một active account” và đảm bảo mọi scene phản ánh logout.

### 17.2. App version và OS patch nên được ghi

Không đủ ghi “đã test iPhone 13”. Cần `model identifier` nếu được phép, iOS/iPadOS major/minor/patch, app build, Xcode build, test device type, screen dimensions nếu liên quan, language/region và state. Nếu bug chỉ xảy ra iOS 18.x với một notification permission setting, việc thiếu patch version khiến khó tái hiện.

## 18. Ma trận quyền truy cập: đối chiếu nghĩa, không ép API hai nền tảng giống nhau

| Nhu cầu | Android | iOS/iPadOS | Điều kiện cần thử |
| --- | --- | --- | --- |
| Camera | `Manifest.permission.CAMERA` và CameraX/Camera2 | `AVCaptureDevice.requestAccess` + Info.plist privacy description | Never asked/denied/granted/revoked |
| Vị trí khi dùng | FINE/COARSE, approximate/precise tùy OS | `CLLocationManager` when-in-use + accuracy authorization | Approximate, denied, reduced accuracy |
| Ảnh từ thư viện | Android system Photo Picker / MediaStore grants | PhotosPicker/PHPicker, limited photo library khi áp dụng | Selected subset, revoke, URI lifetime |
| Microphone | `RECORD_AUDIO` | `AVAudioApplication`/`AVAudioSession` permission tùy SDK | Denied/suspended, không thu ngầm |
| Notifications | Android 13+ `POST_NOTIFICATIONS`, channel settings | `UNUserNotificationCenter` authorization/settings | Denied≠token invalid, Focus |
| Background location | Permission riêng và OS policy nghiêm | Always authorization và background mode khi được phép | Không tự suy quyền từ shortcut |
| Files | Scoped storage / Storage Access Framework | Sandbox/Files picker/security-scoped URLs | No permanent access without consent |
| Biometrics | `BiometricPrompt` + Keystore | `LocalAuthentication` + Keychain | No enrollment/unavailable/cancel |
| Bluetooth/NFC | Permission/hardware version dependent | Capability/usage description framework specific | Missing hardware, denied, reset |

**Một test “requestPermission” chung có thể kiểm tra reducer**, nhưng OS UI semantics cần **test native riêng**. Không triển khai abstraction gộp Camera và Location thành một Boolean `hasPermission`; khi user chọn approximate trên Android/iOS, app có thể dùng vị trí đủ hay phải giải thích yêu cầu chính xác theo nghiệp vụ.

### 18.1. Quyền OS ≠ quyền nghiệp vụ

A có thể có camera permission trên thiết bị nhưng B không được xem đơn 73. Test `cameraGranted=true` không chứng minh `canUploadProofForOrder73=true`. Khi account switch, phải kiểm tra **tenant/owner authorization** trên backend và local DB scope. Trên màn xin quyền, không để preview/cached photo của A hiện trên giao diện B.

### 18.2. Số tổ hợp permission nên giới hạn theo feature

Đừng chạy **camera denied × notification denied × GPS denied** trên mọi API nếu chúng không tương tác trong use case. Chọn:
- Single-permission boundary cho từng loại/OS.
- Pairwise cho các quyền có interaction thật (camera + photo library khi import ảnh).
- Explicit P0 triple cho **auth session A/B × camera permission × stale draft** khi có nguy cơ rò ảnh.
- Denial/Settings revoke sau app background và process death trên thiết bị đại diện.

## 19. Ma trận vòng đời: cold start, process death, rotation và multi-scene

### 19.1. Một hành trình, nhiều điểm ngắt

**Hành trình Delivery:** A chụp `proof-73`, lưu file tạm và outbox operation `op-73`. Trong lúc upload:
- user bấm Home/chuyển app;
- Android OS có thể thu hồi process;
- iOS background URLSession có thể tiếp tục transfer theo OS;
- mạng từ Wi-Fi sang cellular metered;
- A logout và B login;
- server commit rồi ACK bị mất;
- app khôi phục từ deep link hoặc notification.

**Mỗi điểm ngắt là một scenario có expected outcome riêng**, không cộng tất cả vào một test quá dài không thể debug. Có thể có một test stress tổng hợp, nhưng regression chính nên tách thành những ca định danh độc lập.

### 19.2. Expected invariants

1. File staged đã commit không biến mất nếu OS kill process trước upload completion.
2. Outbox operation ID `op-73` giữ nguyên khi retry cùng nghiệp vụ.
3. Server chỉ commit một receipt `BB-73` theo idempotency contract.
4. B không dùng token B để hoàn tất upload của A.
5. UI B không hiển thị ảnh/địa chỉ/cache A.
6. Android WorkManager reschedules theo OS; không khẳng định dispatch đúng thời gian.
7. iOS background URLSession có file-based upload và session delegate restoration đúng; user force-quit **khác** OS termination.
8. Deep link sau cold start đi qua auth/permission, không mở màn chi tiết trước khi session ready.
9. Android rotation/fold posture thay đổi không mất state và không tạo hai upload.
10. iPad multi-scene không đưa callback A sang scene B sai account.

### 19.3. Dụng cụ fault injection

- **Fake clock/scheduler** cho retry policy và debounce trong unit tests.
- **Mock server** mô phỏng 401/403/429/503, delayed ACK, partial upload và request IDs.
- **Local DB test** đảm bảo transaction/outbox atomic, account composite keys.
- **Android process recreation** dùng instrumentation/test APIs phù hợp, không coi `Activity.recreate()` bằng OS kill process.
- **Real physical lifecycle** để quan sát OS stop/kill/Doze và iOS background execution policy.
- **Network shaping** simulate offline/latency/loss trên test network; thu nhập network cost/transport thực.
- **Storage pressure** trên máy thử riêng, không làm đầy thiết bị cá nhân của tester.
- **Server-side fixture audit** kiểm tra không có một receipt bị commit nhiều lần dù client retry.

Không “sleep 30 giây rồi assert WorkManager RUNNING” vì OS dispatch có độ trễ/quotas. Đo **state invariants và server receipt**, ghi BLOCKED/INCONCLUSIVE nếu môi trường không dispatch trong cửa sổ có ý nghĩa.

## 20. Ma trận kết nối, dữ liệu offline và background work

| Điều kiện | Android trọng tâm | iOS/iPadOS trọng tâm | Câu hỏi nghiệp vụ |
| --- | --- | --- | --- |
| Online Wi-Fi unmetered | `NetworkType.UNMETERED`, upload | `URLSession` policy, expensive/constrained | Có gửi đúng file/account không? |
| Cellular/metered | `CONNECTED` vs `UNMETERED` | `allowsCellularAccess`, `allowsExpensiveNetworkAccess` | Có tôn trọng user data-cost policy không? |
| Low Data Mode/hạn chế dữ liệu | Transport/OS capability | `allowsConstrainedNetworkAccess` | Deferred action có chờ và feedback đúng? |
| Offline khi chụp | Room/file staging | SwiftData/Core Data/file staging | File/metadata có bền không? |
| Mạng rớt giữa upload | Worker stopped/retry | URLSession error/resume policy | Có duplicate commit không? |
| Battery low/charging | WorkManager constraints | BGProcessing external power/Low Power Mode | Không giả OS chạy đúng giờ |
| App background | WorkManager/JobScheduler quota | BGTaskScheduler/background URLSession | Policy OS phù hợp, có checkpoint |
| Process death | Worker recreation, DB/outbox | App relaunch/URLSession delegate | Không mất operation/owner |
| User force-stop/force-quit | OS restrictions khác process death | User force-quit hạn chế background relaunch | Không hứa tự chạy |
| Network captive portal | `CONNECTED` vẫn chưa đến backend | Network path available vẫn chưa auth | HTTP/TLS retry đúng |
| Low storage | `ENOSPC`, `StorageNotLow` chưa đủ bytes | File staging/volume availability | Không mất bản gốc/chứng từ |
| A→B account switch | Owner-scoped Worker/repository | Owner-scoped session/URLSession mapping | Không cross-account leak |

### 20.1. “Cùng request thành công trên emulator” không chứng minh sản phẩm đã hoạt động

Ví dụ AVD gửi file 18 MiB thành công qua giả lập mạng **không** chứng minh:
- dữ liệu tồn tại khi Android OEM có memory pressure;
- file của A không bị B thấy;
- iPhone có upload sau OS terminate;
- server xử lý idempotency khi ACK lost;
- 18 MiB thành công trên mạng metered với user policy chặn;
- hóa đơn/notification đã được hiển thị;
- app có đủ storage khi cùng lúc tải bản đồ offline.

Mỗi kết luận đòi **trục bằng chứng riêng**.

### 20.2. Dữ liệu fixture nhất quán cho kiểm thử

- Ảnh chứng từ **18 MiB = 18 × 1.048.576 = 18.874.368 byte**.
- Owner **A**, tenant `org-1`, order **73**, operation `op-73`, server receipt `BB-73`.
- B chỉ có quyền order **91**; truy cập order 73 phải trả **403** theo policy bài.
- Chụp offline phải ghi staged file và outbox transaction, không tạo một file 0 byte.
- Mỗi retry cùng `op-73` chỉ có **một commit** ở backend, dù HTTP callbacks lặp.
- Android upload có thể bị OS stop theo constraints; iOS background transfer có quy tắc riêng.
- Thiết bị/mạng/timeouts trong fixture là **điều kiện thử**, không hứa thời gian thực thi.

## 21. Thuật toán chọn thiết bị: phủ nghĩa vụ trước, tối ưu thời gian sau

Có thể biến chọn thiết bị thành một **bài toán set cover có trọng số**: mỗi profile bao phủ tập nghĩa vụ quan trọng, mỗi lượt chạy có chi phí (thời gian, hạ tầng, công sức chuẩn bị). Mục tiêu là chọn tập chạy vừa đủ cho **mọi nghĩa vụ bắt buộc** trong ngân sách, rồi bổ sung các tổ hợp rủi ro cao. Đây là công cụ ra quyết định, **không thay threat model hoặc chuyên môn tester**.

### 21.1. Một bộ lựa chọn giả định

| Device | Bao phủ chính | Chi phí smoke phút (fixture) |
| --- | --- | ---: |
| `A-26` | Android min API, low memory, legacy storage | 18 |
| `A-33` | Notification permission, OEM phone | 15 |
| `A-35` | Foldable adaptive UI | 12 |
| `A-36P` | Target36 phone, camera, background | 20 |
| `A-36T` | Target36 tablet/multiwindow | 13 |
| `I-17` | Minimum iOS, keychain/cold start | 19 |
| `I-26` | Current iPhone lab, camera/background | 20 |
| `I-26S` | iOS Simulator CI localization | 10 |
| `P-26` | iPad multiwindow | 22 |

**Các phút là số giả định**, không đo benchmark thực tế. Không cần cộng tất cả để ra “thời gian test 1 release” vì các máy có thể chạy song song và còn chi phí setup. Nếu chọn `A-36P` vì camera, vẫn cần `A-36T` để kiểm tra windowing dù cả hai cùng API36; nếu chọn `I-26S` vì chạy nhanh, vẫn cần physical `I-26` cho camera và release.

### 21.2. Kotlin: một heuristic chọn profile tham khảo

~~~kotlin
data class MatrixCandidate(
    val id: String,
    val covers: Set<String>,
    val minutes: Int
)

data class MatrixSelection(
    val chosen: List<String>,
    val covered: Set<String>,
    val uncovered: Set<String>,
    val plannedMinutes: Int
)

// Heuristic "most uncovered obligations per minute".
// Không bảo đảm optimal và không thay mandatory physical flags.
fun chooseProfilesGreedy(
    required: Set<String>,
    candidates: List<MatrixCandidate>,
    budgetMinutes: Int
): MatrixSelection {
    require(budgetMinutes >= 0)
    require(candidates.all { it.minutes > 0 })
    require(candidates.map { it.id }.distinct().size ==
        candidates.size)

    var left = required.toSet()
    var spent = 0
    val chosen = mutableListOf<String>()
    val covered = mutableSetOf<String>()

    while (left.isNotEmpty()) {
        val candidate = candidates
            .filter {
                it.id !in chosen &&
                spent + it.minutes <= budgetMinutes
            }
            .map { it to it.covers.intersect(left) }
            .filter { (_, newCoverage) -> newCoverage.isNotEmpty() }
            .maxWithOrNull(
                compareBy<Pair<MatrixCandidate, Set<String>>> {
                    it.second.size.toDouble() /
                        it.first.minutes.toDouble()
                }.thenBy { it.first.id }
            ) ?: break

        val (profile, newCoverage) = candidate
        chosen += profile.id
        covered += newCoverage
        left = required - covered
        spent += profile.minutes
    }

    return MatrixSelection(
        chosen, covered, left, spent
    )
}
~~~

**Giới hạn:** đây là thuật toán tham khảo, không biết chi phí song song, inventory thực, permission readiness, OS feasibility hoặc P0 bắt buộc trên **cả Android lẫn iOS**. Một obligation tên `"account_isolation"` được cover bởi A-36P **không có nghĩa** đã cover iOS. Trong production phải định nghĩa key cụ thể như `"account_isolation_android_physical"` và `"account_isolation_ios_physical"`, áp constraint tối thiểu trước khi tối ưu.

### 21.3. Khi nào heuristic sai?

- Chọn 3 AVD rẻ bao phủ nhiều key nhưng bỏ mọi iPhone **physical** dù release hỗ trợ iOS.
- Gộp `GPS` và `camera` thành một nghĩa vụ “sensors” khiến cloud emulator bị coi là đủ.
- Không test đúng OS min vì A-36P bao phủ nhiều features hơn.
- Chọn tablet AVD thay mọi foldable/phone khi UI có bug safe area khác.
- Chi phí test một model không phản ánh chi phí setup account, entitlement, network shaping hoặc clean-room environment.
- Một profile bị hỏng/không khả dụng mà selection vẫn giả device chạy được.

Do đó thuật toán chỉ tạo **đề xuất**, sau đó phải validate hard constraints và risk review. **Không ghi PASS cho một nghĩa vụ chỉ vì profile được chọn**; PASS chỉ đến từ execution evidence thực.

## 22. Chuẩn hóa execution manifest và dữ liệu bằng chứng

Thiết kế record **không phụ thuộc công cụ chạy** để ghép kết quả JUnit, XCTest, Firebase Test Lab, Xcode Cloud và manual test.

~~~json
{
  "runId": "release-rc2-matrix-2026-12-15",
  "build": {
    "versionName": "2.4.0-rc2",
    "gitRevision": "example-commit-sha",
    "distribution": "internal-release-signed"
  },
  "testCaseId": "TM-31",
  "obligationId": "OBL-02",
  "profileId": "A-36P",
  "platform": "android",
  "os": {
    "name": "Android",
    "major": 16,
    "apiLevel": 36,
    "manufacturer": "example",
    "model": "example-device",
    "physical": true
  },
  "runtime": {
    "network": "offline-then-online",
    "locale": "vi-VN",
    "accountFixture": "acct-A",
    "processInterruption": "os-process-kill"
  },
  "expected": "proof-73 checksum stable; op-73 has 1 receipt",
  "outcome": "PASS",
  "observed": {
    "receiptCount": 1,
    "operationId": "op-73",
    "attachmentRedacted": true
  },
  "evidenceUri": "artifact://example/matrix/run/tm31",
  "executedAt": "2026-12-15T09:00:00+07:00"
}
~~~

**Đây là JSON ví dụ, `artifact://` không phải file/link đã tạo.** Timestamp, device model, commit và PASS cũng chỉ là dữ liệu giả. Trong báo cáo thật, kết quả phải dẫn tới screenshot/video/log/trace từ đúng test run; không chép fixtures giả làm bằng chứng.

### 22.1. Quy tắc chất lượng evidence

1. Record luôn có **build identity**, profile/OS thật, test case ID, setup, outcome và ngày.
2. **PASS** chỉ khi assertions thực đạt; **BLOCKED** do thiếu môi trường không được đổi PASS.
3. **NOT_APPLICABLE** phải có lý do như “API26 không có runtime `POST_NOTIFICATIONS` dialog”; không dùng cho case khó chạy.
4. **FAIL** cần link reproduction, severity, owner, ticket và commit fix dự kiến.
5. **FLAKY** là thông tin bổ sung chứ không đổi fail thành pass bằng cách retry đến khi xanh.
6. Bằng chứng cho server data phải được **redact** raw token, tên/địa chỉ khách, ảnh proof thật.
7. Đảm bảo device cloud không vô tình tải production PII lên dịch vụ test.
8. Có manifest/inventory snapshot: nếu profile `A-33` đã được nâng OS lên API35, execution không còn là test API33.
9. Test code và app build khác revision không được ghép vào một report `release-rc2`.
10. Với manual runs, reviewer/QA ký xác nhận và nêu rõ môi trường đã reset.

### 22.2. Không xóa dấu vết FAIL bằng re-run

Một test `TM-31` FAIL lần đầu và PASS lần thứ hai chỉ được đánh dấu **“flaky/investigate”** nếu chưa tìm nguyên nhân; “green on retry” không chứng minh đường đi không rò hoặc không mất dữ liệu. Giữ tất cả attempts với run IDs, không overwrite result cũ. Khi app thay commit/bản build, tạo execution record mới; không sửa PASS của release trước thành PASS cho build mới.

## 23. Kotlin: tự động đánh giá release gate có P0 và coverage trọng số

Một cách giảm tranh cãi “đã đủ test chưa?” là khai báo **obligations** và rule **trước khi chạy**. Hàm thuần dưới đây tính điểm trên những nghĩa vụ có đúng **profile bắt buộc PASS**; thiếu evidence hoặc BLOCKED không được tính PASS.

~~~kotlin
enum class SeverityGate { P0, P1, P2 }

enum class EvidenceOutcome {
    PASS, FAIL, BLOCKED, NOT_RUN, NOT_APPLICABLE
}

data class CoverageRequirement(
    val id: String,
    val weight: Int,
    val severity: SeverityGate,
    val requiredProfiles: Set<String>
)

data class EvidenceRow(
    val requirementId: String,
    val profileId: String,
    val outcome: EvidenceOutcome
)

data class ReleaseGateResult(
    val passedRequirements: Set<String>,
    val missingRequirements: Set<String>,
    val weightedPercent: Double,
    val canRelease: Boolean
)

fun evaluateReleaseGate(
    requirements: List<CoverageRequirement>,
    evidence: List<EvidenceRow>,
    approvedP2Waivers: Set<String>,
    thresholdPercent: Double = 90.0
): ReleaseGateResult {
    require(requirements.isNotEmpty())
    require(requirements.all {
        it.weight > 0 && it.requiredProfiles.isNotEmpty()
    })
    require(requirements.map { it.id }.distinct().size ==
        requirements.size)

    val passed = requirements.filter { requirement ->
        requirement.requiredProfiles.all { profile ->
            evidence.any {
                it.requirementId == requirement.id &&
                it.profileId == profile &&
                it.outcome == EvidenceOutcome.PASS
            } && evidence.none {
                it.requirementId == requirement.id &&
                it.profileId == profile &&
                it.outcome == EvidenceOutcome.FAIL
            }
        }
    }.map { it.id }.toSet()

    val missing = requirements
        .map { it.id }.toSet() - passed

    val totalWeight = requirements.sumOf { it.weight }
    val passedWeight = requirements
        .filter { it.id in passed }
        .sumOf { it.weight }

    val unresolvedBlocking = requirements.any {
        it.id in missing && (
            it.severity != SeverityGate.P2 ||
            it.id !in approvedP2Waivers
        )
    }

    val hasExplicitFailure = evidence.any { row ->
        row.outcome == EvidenceOutcome.FAIL &&
        requirements.any { it.id == row.requirementId }
    }

    val percent = 100.0 * passedWeight / totalWeight

    return ReleaseGateResult(
        passedRequirements = passed,
        missingRequirements = missing,
        weightedPercent = percent,
        canRelease =
            !unresolvedBlocking &&
            !hasExplicitFailure &&
            percent >= thresholdPercent
    )
}
~~~

**Đây là công cụ minh họa**, không phải SDK có sẵn. Production cần evidence schema rõ thứ tự attempts/build ID để tránh **PASS của build cũ + FAIL của build mới** gộp sai. Hàm cố ý bảo thủ: bất kỳ explicit FAIL trong input đều chặn, và chỉ cho waiver **P2 thiếu bằng chứng**, không waiver FAIL. Vẫn cần reviewer xét lỗ hổng thực tế và các quy định bảo mật/accessibility bắt buộc. Một số test `NOT_APPLICABLE` hợp lệ nên được loại khỏi obligation applicability **trước khi đưa vào gate**, có ghi lý do; không tự tính N/A là PASS.

### 23.1. JUnit: 8 obligations và ngưỡng

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReleaseGatePolicyTest {
    private val requirements = listOf(
        CoverageRequirement(
            "O1", 5, SeverityGate.P0, setOf("A-36P", "I-26")
        ),
        CoverageRequirement(
            "O2", 5, SeverityGate.P0, setOf("A-26", "I-26")
        ),
        CoverageRequirement(
            "O3", 5, SeverityGate.P0, setOf("backend")
        ),
        CoverageRequirement(
            "O4", 4, SeverityGate.P1, setOf("A-33")
        ),
        CoverageRequirement(
            "O5", 4, SeverityGate.P1, setOf("I-26")
        ),
        CoverageRequirement(
            "O6", 3, SeverityGate.P1, setOf("A-36T")
        ),
        CoverageRequirement(
            "O7", 3, SeverityGate.P1, setOf("I-26S")
        ),
        CoverageRequirement(
            "O8", 2, SeverityGate.P2, setOf("locale-en")
        )
    )

    private val allButP2 = requirements
        .filter { it.id != "O8" }
        .flatMap { r ->
            r.requiredProfiles.map {
                EvidenceRow(r.id, it, EvidenceOutcome.PASS)
            }
        }

    @Test fun highCoverageWithExplicitP2WaiverCanRelease() {
        val result = evaluateReleaseGate(
            requirements,
            allButP2 + EvidenceRow(
                "O8", "locale-en", EvidenceOutcome.BLOCKED
            ),
            approvedP2Waivers = setOf("O8")
        )
        assertEquals(29.0 / 31.0 * 100.0,
            result.weightedPercent, 0.001)
        assertEquals(setOf("O8"), result.missingRequirements)
        assertTrue(result.canRelease)
    }

    @Test fun blockedP2WithoutWaiverIsNotPass() {
        val result = evaluateReleaseGate(
            requirements, allButP2,
            approvedP2Waivers = emptySet()
        )
        assertFalse(result.canRelease)
    }

    @Test fun criticalFailureBlocksDespiteWaiver() {
        val evidence = allButP2 + EvidenceRow(
            "O1", "A-36P", EvidenceOutcome.FAIL
        )
        val result = evaluateReleaseGate(
            requirements, evidence,
            approvedP2Waivers = setOf("O8")
        )
        assertFalse(result.canRelease)
        assertTrue("O1" in result.missingRequirements)
    }

    @Test fun thresholdStillMattersWithP2Waiver() {
        val result = evaluateReleaseGate(
            requirements, allButP2,
            approvedP2Waivers = setOf("O8"),
            thresholdPercent = 95.0
        )
        assertFalse(result.canRelease)
    }
}
~~~

**Ví dụ có một vấn đề dữ liệu cố ý cần hiểu:** `EvidenceRow("backend")` không phải một thiết bị mobile; đó là **một execution scope** của backend contract test. Một gate thật nên dùng `requiredExecutionTargets` hoặc tách platform/device obligations để tránh lẫn semantics. Quan trọng nhất là **trọng số 5+5+5+4+4+3+3+2=31**, 7 nghĩa vụ đạt tổng **29**, nên ngưỡng 90% pass với waiver P2, còn ngưỡng 95% không pass.

### 23.2. Vì sao code chưa đủ cho production?

- Không loại **stale evidence từ RC1** khi xác nhận RC2; cần build/test revision match.
- Một FAIL và PASS trên hai lần chạy được xử lý bảo thủ; production có thể yêu cầu flaky triage có review.
- Không chứng minh hardware/simulator source cho `A-36P`, `I-26` thực sự physical; cần validated inventory.
- Không so tính khả thi của OS/device model hoặc permission state setup.
- Không đánh giá backend auth policy/camera behavior — code chỉ đọc **kết quả đã thu**.
- Không thay quyết định acceptance của Security, Accessibility, Product và Release Owner.

## 24. Swift: gating thuần cho các test destinations và XCTest

Trên iOS, có thể dùng cùng nguyên lý dù tên device/runtime khác Android. Ví dụ model nhỏ cho điều kiện **một tính năng phải PASS trên cả iPhone thật và iPad thật**, không nhầm hai simulator chạy hai lần.

~~~swift
import Foundation

enum AppleTargetKind: Hashable {
    case iPhonePhysical
    case iPadPhysical
    case iPhoneSimulator
    case iPadSimulator
}

enum SimpleOutcome: Equatable {
    case pass, fail, blocked, notRun
}

struct PlatformEvidence: Equatable {
    let caseId: String
    let targetKind: AppleTargetKind
    let buildId: String
    let outcome: SimpleOutcome
}

struct AppleRequirement: Equatable {
    let caseId: String
    let requiredKinds: Set<AppleTargetKind>
}

func isCovered(
    _ obligation: AppleRequirement,
    evidence: [PlatformEvidence],
    buildId: String
) -> Bool {
    obligation.requiredKinds.allSatisfy { kind in
        let results = evidence.filter {
            $0.caseId == obligation.caseId &&
            $0.targetKind == kind &&
            $0.buildId == buildId
        }
        return results.contains { $0.outcome == .pass } &&
            !results.contains { $0.outcome == .fail }
    }
}
~~~

### 24.1. Swift XCTest: không cho simulator thay physical

~~~swift
import XCTest

final class AppleDeviceMatrixPolicyTests: XCTestCase {
    private let obligation = AppleRequirement(
        caseId: "TM-28",
        requiredKinds: [.iPhonePhysical, .iPadPhysical]
    )

    func testTwoSimulatorsCannotClaimPhysicalCoverage() {
        let evidence = [
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPhoneSimulator,
                buildId: "rc2",
                outcome: .pass
            ),
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPadSimulator,
                buildId: "rc2",
                outcome: .pass
            )
        ]
        XCTAssertFalse(
            isCovered(obligation, evidence: evidence, buildId: "rc2")
        )
    }

    func testCorrectPhysicalDestinationsCoverRequirement() {
        let evidence = [
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPhonePhysical,
                buildId: "rc2",
                outcome: .pass
            ),
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPadPhysical,
                buildId: "rc2",
                outcome: .pass
            )
        ]
        XCTAssertTrue(
            isCovered(obligation, evidence: evidence, buildId: "rc2")
        )
    }

    func testOldBuildDoesNotCountForNewRelease() {
        let evidence = [
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPhonePhysical,
                buildId: "rc1",
                outcome: .pass
            ),
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPadPhysical,
                buildId: "rc1",
                outcome: .pass
            )
        ]
        XCTAssertFalse(
            isCovered(obligation, evidence: evidence, buildId: "rc2")
        )
    }

    func testFailureOnPhysicalTargetBlocksCoverage() {
        let evidence = [
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPhonePhysical,
                buildId: "rc2",
                outcome: .pass
            ),
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPhonePhysical,
                buildId: "rc2",
                outcome: .fail
            ),
            PlatformEvidence(
                caseId: "TM-28",
                targetKind: .iPadPhysical,
                buildId: "rc2",
                outcome: .pass
            )
        ]
        XCTAssertFalse(
            isCovered(obligation, evidence: evidence, buildId: "rc2")
        )
    }
}
~~~

**XCTest này kiểm tra cách tính độ phủ, chưa tự chạy trên iPhone/iPad**. Mỗi outcome phải được hệ thống CI nhập từ `xccresult`/device lab đã biết ID và OS. Code không quyết định OS có thể cài được lên máy nào, hay test có thật sự dùng camera/GPS. Một targetKind “iPhonePhysical” cũng chưa đại diện cho đủ mọi thế hệ thiết bị — cần thêm OS/model constraints ở ma trận thật.

## 25. Tổ chức CI và phân công trách nhiệm cho ma trận

### 25.1. Gợi ý pipeline, không phải cấu hình CI copy chạy trực tiếp

~~~yaml
# PSEUDOCODE YAML - không là GitHub Actions workflow hoàn chỉnh.
pipeline:
  pull_request:
    jobs:
      - android_unit
      - android_avd_api33_smoke
      - ios_unit
      - ios_simulator_smoke
      - backend_contract
    gate:
      - zero_p0_regression

  nightly:
    jobs:
      - android_min_api26
      - android_target36_large_screen
      - android_physical_oem
      - ios_minimum_supported
      - ios_physical_current
      - ipad_multiscene
      - localization_and_accessibility
    artifact:
      - android_test_reports
      - xcode_xcresult
      - device_inventory_snapshot

  release_candidate:
    jobs:
      - signed_release_install
      - all_p0_obligations
      - purchase_and_push_staging
      - offline_process_death
      - real_camera_and_location
      - A_to_B_isolation
      - accessibility_review
    gate:
      required_p0: pass
      weighted_obligation_percent: 90
      no_unwaived_sev1: true
      evidence_bound_to_build: true
~~~

**Đây chỉ là kế hoạch**, không phải workflow có sẵn, không tự chạy Gradle/Xcode, không tạo job/project file. Team sẽ triển khai bằng CI hệ thống đang dùng, đúng test tasks/device names, signing/test accounts và chi phí cloud thực tế. **Không** chia sẻ Android keystore, Apple signing private keys, APNs provider token hoặc production credentials qua test artifacts.

### 25.2. Thiết lập chuẩn cho mỗi job

1. Reset app data/test account trong môi trường staging, đảm bảo isolation khi jobs chạy song song.
2. Capture **app build SHA + test APK/bundle revision + OS/SDK/tool version**.
3. Validate profile thật tồn tại (API/OS/model/physical vs simulator).
4. Chạy setup fixtures; thất bại setup = **BLOCKED_INFRA**, không thành **PASS**.
5. Chạy test, capture results có phân biệt assert FAIL/timeouts/infrastructure.
6. Redact PII/tokens/screenshots ảnh thật và giới hạn retention.
7. Upload evidence bằng đường dẫn ổn định gắn đúng run/build.
8. Compute obligation coverage theo policy đã định, không dựa vào số test methods.
9. Báo regression theo profile clusters; gắn owner của feature/OS.
10. Chặn phát hành nếu còn P0/P1 blocking chưa giải quyết theo policy.

### 25.3. Ma trận test nên có người sở hữu

| Vai trò | Trách nhiệm |
| --- | --- |
| QA/test architect | Duy trì support/selection/evidence matrix, risk obligations |
| Android engineer | TargetSdk/API/OEM/permission/WorkManager/release regression |
| iOS engineer | Deployment target, UIScene, URLSession, StoreKit/permissions |
| Backend engineer | Auth A/B, idempotency, contracts, server notification |
| Product/security | Rủi ro quyền riêng tư, criticality và release acceptance |
| Accessibility/UX | Dynamic type, focus, large/small screens, user fallback |
| Release manager | Signed artifact identity, go/no-go, waiver có căn cứ |
| Operations | Post-release anomalies theo OS/device và rollback plan |

**Waiver không là nút để biến FAIL thành PASS.** Một P2 không chạy được vì thiết bị lab hỏng có thể được chấp nhận có thời hạn, với lý do, owner, telemetry fallback và thời hạn sửa; P0 rò dữ liệu A/B không được “waive” chỉ vì chiếm ít phiên.

## 26. Phát hiện flaky test, chọn lại ma trận và kiểm tra khi OS thay đổi

### 26.1. Phân biệt nguyên nhân thất bại

| Dấu hiệu | Loại lỗi khả dĩ | Bước điều tra |
| --- | --- | --- |
| Fail chỉ API26 | API availability/minSdk/legacy behavior | Review guards/dependencies + repro |
| Fail API36 target36, pass target35 | Target-gated OS behavior | Inspect Android 16 behavior changes |
| Fail chỉ OEM B khi background | Battery/Doze/OEM restrictions | Physical tracing/work scheduling |
| Fail khi font 200% | Layout/a11y bug | Screenshot focus/semantics |
| Fail khi B login sau A | Account isolation/data leak | Backend auth, DB scope, pending callbacks |
| Fail random trong CI khi network chậm | Flaky test timing or real timeout bug | Fake clock/service logs, traces |
| Fail một emulator nhưng physical pass | Emulator image/service capability | Confirm test environment and real-device meaning |
| Fail physical iPhone khi Simulator pass | Hardware/permissions/thermal | Real device diagnostics |
| Test never starts: cloud quota/device unavailable | Infra | BLOCKED, reassign pool, no fake PASS |
| Retry “xanh” mà run cũ “đỏ” | Flaky hoặc intermittent production bug | Preserve both attempts, isolate race |

### 26.2. Đo flaky rate nhưng không che lỗi

Nếu một test chạy **20 lần**, trong đó **3 lần FAIL** và **17 lần PASS**, tỷ lệ fail thực nghiệm là \(3/20=15\%\). Không ghi “test đạt 17/20 nên PASS”; phải triage vì 15% lỗi có thể là race của app. Với một test cần mạng thật, tỷ lệ fail có thể do lab/provider, nhưng cần có **dữ liệu log phân biệt** để kết luận, không áp dụng “retry 3 lần rồi bỏ qua”.

### 26.3. Khi nào phải cập nhật device matrix?

- Thêm Android/iOS version mới vào support hoặc tăng `targetSdk`/deployment target.
- Thay CameraX/Camera2/AVFoundation, push, Bluetooth, authentication, storage hoặc background scheduler.
- Thêm foldable/tablet/multi-window support.
- Telemetry tăng crash/ANR ở một OEM/API đáng kể.
- Khách hàng enterprise yêu cầu thiết bị chuyên dụng/barcode/NFC.
- Add new locales, accessibility commitments, right-to-left layouts.
- Bỏ hỗ trợ OS cũ theo product policy và đã thông báo hợp lý.
- Security patch/OS update làm đổi permission/implicit intent behavior.
- Thay app signing/distribution, Firebase/Play services, App Store entitlements.
- Có incident production gây mất dữ liệu/cross-account leak; thêm **regression obligation** P0.

### 26.4. Retire profile không được làm mất kiến thức đã có

Nếu `A-26` hỏng và team đổi `minSdk` lên 28/29 trong tương lai, phải xác nhận **product/business decision**, cập nhật support matrix rồi mới retire test; không chỉ xóa dòng test để CI xanh. Nếu vẫn hỗ trợ API26, cần thuê cloud device/AVD tương ứng hoặc báo gap rõ ràng. Khi thay một iPhone cũ bằng iPhone mới, **không** coi đã giữ được minimum deployment OS coverage nếu máy mới không cài được iOS cũ.

## 27. Ma trận 48 ca kiểm thử nền tảng, phiên bản OS và thiết bị

Mỗi ca **độc lập** trừ khi mô tả rõ một chuỗi bước. Tất cả thiết bị `A-26…P-26`, bản build `rc2` và dữ liệu Delivery đều là **fixture**, không phải kết quả đã được thực thi. A/`org-1` được quyền đơn 73, B chỉ quyền đơn 91. Chứng từ `proof-73` có dung lượng **18 MiB**, outbox `op-73` và backend receipt `BB-73`; số liệu này **chỉ áp dụng các ca liên quan**. Mỗi test phải ghi profile, OS/target/deployment, loại máy physical/emulator, setup, expected, observed và outcome.

| ID | Profile/tình huống | Kỳ vọng độc lập |
| --- | --- | --- |
| **TM-01** | A-26 physical, Android API26, `minSdk=26`, cold install | APK/RC cài/chạy được; API mới được guard |
| **TM-02** | A-31 physical, Android 12, location approximate | App xử lý vị trí không chính xác và UX fallback |
| **TM-03** | A-33 physical, Android 13, notification chưa hỏi | Runtime `POST_NOTIFICATIONS` theo policy và denied vẫn mở inbox |
| **TM-04** | A-34 AVD, Android 14, user chỉ chọn vài ảnh | Scoped/selected photo access, không đọc ảnh ngoài grant |
| **TM-05** | A-35 foldable AVD, target35, edge-to-edge | Nút Gửi/Back không bị system bars che |
| **TM-06** | A-36P physical, target36, predictive back | Back gesture và navigation đúng state |
| **TM-07** | A-36T large-screen AVD API36, target36 | Responsive/resize/split window; không cố khóa portrait sai OS |
| **TM-08** | A-26 ABI khác với x86_64 emulator trước đó | Native libs phải có ABI support/fallback, không crash |
| **TM-09** | I-17 physical, iOS minimum deployment 17 | Install/cold launch, API availability và DB restore |
| **TM-10** | I-18 physical, iOS18, camera/media picker | Không regression API permission/media flows |
| **TM-11** | I-26 physical, iOS26, real camera/navigation | Capture thực và auth transitions đúng |
| **TM-12** | P-26 iPadOS physical, multiwindow | Scene/window không lộ account khác |
| **TM-13** | A-33, `POST_NOTIFICATIONS` denied | Push registration không tự suy notification được hiển thị |
| **TM-14** | A-33 physical, `CAMERA` denied rồi ScanProof | Scanner không mở, có giải thích/fallback |
| **TM-15** | A-36P, camera permission bị revoke ở Settings | Recheck khi resume, không capture trái phép |
| **TM-16** | A-34, Android selected photo access | Chỉ dùng URI/ảnh user chọn, không quét thư viện |
| **TM-17** | A-31, location approximate, Delivery cần tọa độ giao | Ghi rõ độ chính xác và xin nâng quyền theo OS/UX nếu cần |
| **TM-18** | I-26, camera denied và app trở lại foreground | AVFoundation không mở camera; có fallback |
| **TM-19** | I-18, reduced location accuracy | Không coi tọa độ approximate là precise |
| **TM-20** | I-26, PhotosPicker/limited selection | Không đọc ảnh ngoài quyền; xử lý revoke |
| **TM-21** | A-36P, A logout → B login, mở cache A | B không thấy đơn 73/ảnh proof, backend từ chối |
| **TM-22** | I-26, A logout → B login, callback cũ của A đến | Không cập nhật UI B bằng dữ liệu A |
| **TM-23** | I-17 hoặc A-26, deep link đơn 73 khi B active | Auth check, không render cached order 73 |
| **TM-24** | P-26, iPad hai scenes rồi logout A | Không còn preview/token A ở scene khác |
| **TM-25** | A-26 physical, process death lúc nháp chưa sync | Local draft/outbox khôi phục đúng owner |
| **TM-26** | I-26 physical, OS terminate khi URLSession upload | File/task mapping và callback/reconcile đúng, không hứa force-quit |
| **TM-27** | A-36P, chụp `proof-73` 18 MiB khi offline | File size/checksum, DB/outbox đồng bộ, chưa báo “Đã gửi” |
| **TM-28** | I-26 và P-26 physical, app restore với draft A | Data bảo toàn và account isolation trên iPhone/iPad |
| **TM-29** | Backend cùng `op-73` nhận 3 attempts | Chỉ **1** server receipt/commit |
| **TM-30** | Server commit `BB-73`, HTTP ACK mất | Client retry/reconcile cùng operation ID |
| **TM-31** | A-36P, Wi-Fi unmetered → metered giữa upload | Tôn trọng constraint/user choice; không mất outbox |
| **TM-32** | I-26, Low Data Mode/expensive network | Background URLSession cost policy theo user preference |
| **TM-33** | A-26, storage gần đầy khi stage 18 MiB | ENOSPC có fallback, không xóa bản gốc |
| **TM-34** | I-17, file staging không đủ chỗ | Không báo commit, tránh file 0 B/corrupt |
| **TM-35** | A-33 và I-26, user tắt alert OS | Không suy SDK token invalid; inbox vẫn là nguồn sự thật |
| **TM-36** | B tap notification về đơn 73 của A | Không mở đơn 73/PII dù provider đã deliver |
| **TM-37** | A-35 foldable mở/đóng posture khi scanner UI | Camera/viewport/overlay không lệch, không tạo hai capture |
| **TM-38** | A-36T tablet landscape/split screen target36 | Layout/insets/Back và item selection thích ứng |
| **TM-39** | P-26 iPad với bàn phím/pointer + nhiều window | Focus order và account scope đúng |
| **TM-40** | A-26 và A-36P, font 200% + TalkBack | Tên nút, thứ tự focus và action khả dụng |
| **TM-41** | I-17 và I-26, Dynamic Type lớn + VoiceOver | Không cắt field/nút chính, labels chính xác |
| **TM-42** | I-26S simulator, vi-VN và en-US + timezone khác | Ngày/đơn vị và văn bản không lẫn locale |
| **TM-43** | I-18, OS camera/location permission bị thu hồi khi background | Recheck + user-friendly denial; không crash |
| **TM-44** | Signed Android RC bật minify/R8, A-36P real | Không mất class/reflection/serialization, cold login và upload chạy |
| **TM-45** | iOS signed Release/TestFlight, I-26 physical | Provisioning/entitlements/push/keychain đúng release config |
| **TM-46** | Cloud test A-33 unavailable/quota hết | Ghi **BLOCKED_INFRA**, không mặc định PASS |
| **TM-47** | Inventory `A-33` thực tế đã OTA lên API35 | Reject mislabel; reroute sang thiết bị API33 thật |
| **TM-48** | `TM-27` chạy 20 lần, 3 FAIL/17 PASS | Flaky rate **15%**, không bỏ failure hoặc báo release sạch |

### 27.1. Nhóm P0 nào buộc chạy trên máy thật?

Theo fixture Delivery, **account isolation và offline data preservation** nên có ít nhất **một execution physical Android và một physical iOS**, cùng backend authorization/idempotency tests. Camera/image capture, system permission và release build cũng cần các máy thật được chọn theo feature. Một test thuần Kotlin/Swift chứng minh policy đúng không đồng nghĩa OS đã thực thi theo policy.

### 27.2. Các ca nào không nên cố thử trên mọi OS?

- `TM-03/TM-13` về runtime `POST_NOTIFICATIONS`: API33+; API26 có notification channels/settings nhưng không cùng runtime permission.
- `TM-07/TM-38` target36 large-screen behavior: yêu cầu OS API36, target36 và kích thước màn đủ điều kiện; phone nhỏ không thay tablet.
- `TM-26` iOS background URLSession: **không** lấy Android WorkManager result làm pass thay.
- `TM-44` Android R8 và `TM-45` iOS signing: hai pipeline build riêng.
- `TM-40/TM-41`: TalkBack và VoiceOver có semantics khác, không thể dùng screenshot golden làm proof voice focus.
- `TM-29/TM-30` là backend obligations có thể chạy một lần theo product/backend revision; không nhân hàng nghìn cloud executions nếu không có rủi ro cần thiết.

### 27.3. Quy tắc đọc một dòng ma trận

Một dòng `TM-27` ghi **A-36P × offline × owner A × 18 MiB**. Nếu chạy nó trên **A-34 AVD** thay thế, test có thể vẫn có ích nhưng **không tự đáp ứng** nghĩa vụ physical API36. Ghi thêm execution theo cấu hình thực, không sửa tên profile hoặc copy PASS giả. Tương tự, khi `TM-28` yêu cầu hai target physical iPhone và iPad, một simulator xanh chỉ là **bằng chứng bổ sung**, không đủ release gate nếu policy bắt buộc vật lý.

## 28. Bài thực hành: lựa chọn device matrix cho Delivery trong ngân sách giới hạn

### 28.1. Dữ liệu duy nhất của bài

Delivery hỗ trợ trong **bài giả định**:
- Android **`minSdk=26`**, **`targetSdk=36`**, **`compileSdk=36`**; OS versions cần thử theo profiles `A-26, A-31, A-33, A-34, A-35, A-36P, A-36T`.
- iOS minimum deployment **iOS 17**; profiles `I-17, I-18, I-26, I-26S` và iPad `P-26`.
- **12** hành trình nghiệp vụ, **12** device profiles, **3** network states, **2** account states A/B và **2** locales. Chưa tính các permission states.
- A/`org-1` được quyền đơn **73**; B chỉ đơn **91**. A chụp file `proof-73` **18 MiB = 18.874.368 byte**, operation `op-73` và receipt `BB-73`.
- Tập nguy cơ chính gồm A/B cross-account leak, offline data loss, backend duplicate commit, camera permission, background recovery, large screen, accessibility và secondary locale.
- **Risk weights** của tám nghĩa vụ lần lượt: **5, 5, 5, 4, 4, 3, 3, 2**, tổng **31**.
- Kết quả fixture đã đo trong bài chỉ để tập tính toán: **O1–O7 PASS**, **O8 BLOCKED**. Không phải test thực.
- Gate giả định: O1/O2/O3 **P0 bắt buộc**, P1 không unresolved, risk-weighted coverage **≥90%**, O8 P2 chỉ được bỏ qua khi **có waiver của release owner** và không có explicit FAIL.
- Với profile selection ở mục 21, thời gian **giả định** tính theo phút, không phải benchmark.
- Không có quyền đọc danh sách model/OS runtime thật từ bài toán; người học phải ghi **feasibility condition** trước khi dùng một profile.

### 28.2. Các nhánh độc lập và câu hỏi

**Không cộng các nhánh thành một timeline** nếu không có yêu cầu cụ thể; mỗi nhánh có đầu vào/đầu ra riêng.

| Nhánh | Đầu vào | Cần tính/giải thích |
| --- | --- | --- |
| **P01 — Cartesian** | 12 hành trình × 12 profiles × 3 mạng × 2 account × 2 locales | Bao nhiêu combinations trước permission? |
| **P02 — Weighted coverage** | O1–O7 PASS, O8 BLOCKED, weights 5,5,5,4,4,3,3,2 | Coverage weighted/unweighted? |
| **P03 — Waiver** | O8 P2 BLOCKED, release owner chưa ký | Có release được ngay dù ≥90%? |
| **P04 — Hard gate** | O1 A/B leak FAIL trên iOS, các O khác PASS | Có được release nếu weighted vẫn cao? |
| **P05 — Minimum Android** | minSdk=26, thiết bị API26 | Test điều gì mà API36 không thay? |
| **P06 — Target change** | targetSdk từ 35 lên 36 trên Android16 | Vì sao phải so hai builds/cùng OS? |
| **P07 — Large screen** | API36 phone vs tablet `sw600dp` | Vì sao hai profiles? |
| **P08 — Notification** | Android API26 và API33 | Runtime `POST_NOTIFICATIONS` test áp dụng ở đâu? |
| **P09 — iOS minimum** | Deployment iOS17 nhưng test chỉ iOS26 | Khoảng trống nào? |
| **P10 — Simulator** | Simulator iOS26 PASS camera UI | Có chứng minh autofocus trên iPhone thật? |
| **P11 — Device inventory** | Profile A-33 tự động OTA lên API35 | Báo kết quả thế nào? |
| **P12 — Offline owner** | A chụp 18 MiB, logout/B login trước upload | Cần invariants nào? |
| **P13 — ACK lost** | Server đã commit BB-73, app retry op-73 | Có bao nhiêu receipt? |
| **P14 — Flaky** | 20 chạy, 3 FAIL, 17 PASS | Tỷ lệ fail và release outcome? |
| **P15 — Low storage** | Chỉ còn 10 MiB trống, cần stage file 18 MiB | Có được báo “Đã lưu” không? |
| **P16 — Localization** | vi-VN vs en-US trên I-26S | Những gì phải được assert? |
| **P17 — Auth regression** | Backend test PASS, mobile UI chưa test B mở deep link A | Obligation account isolation đã đủ chưa? |
| **P18 — Cloud device gap** | Firebase Test Lab không có đúng OS/physical model | Kết quả PASS/FAIL/BLOCKED? |

### 28.3. Nhiệm vụ người học

1. Viết **support matrix** gồm Android 26–36, iOS từ 17 và form factors cam kết.
2. Viết **device profile catalog** cho đúng **12 profile IDs** ở mục 8; thêm tính khả thi của OS/model và type physical/virtual.
3. Tính Cartesian count của P01; giải thích vì sao không chạy mọi tổ hợp.
4. Lập **risk-based test selection**: P0 full obligatory coverage, P1 pairwise/boundaries, P2 subset.
5. Chọn ít nhất hai **OS boundary** Android và một minimum iOS; giải thích thay đổi hành vi liên quan.
6. Chọn ca cần **real camera/real background** thay vì AVD/Simulator; ghi lý do.
7. Với Android target35→36, thiết kế ma trận `OS API × targetSdk` ít nhất bốn ô.
8. Với iPad/iPhone, thiết kế test cho multi-scene và Dynamic Type 200%.
9. Với quyền camera/location/photo/notifications, chỉ rõ case nào platform-specific.
10. Từ `TM-01…TM-48` chọn **tối thiểu 24 ca** cho một pre-release matrix có cả hai nền tảng, OS boundaries và account P0.
11. Lập `ExecutionRecord` cho `TM-27/A-36P/rc2` với network offline, owner A, expected checksum/receipt, nhưng **outcome ban đầu NOT_RUN** vì chưa có chứng cứ.
12. Tính coverage P02 và phân biệt với pass rate/line coverage.
13. Với P03/P04, quyết định release gate và yêu cầu ký waiver hợp lệ.
14. Với P11, đề xuất cách validate device inventory và phân lại execution.
15. Với P12/P13/P15, ghi expected file byte count, owner/operation ID và backend receipt.
16. Viết Kotlin JUnit tests cho weighted coverage và chặn P0 khi thiếu profile.
17. Viết Swift XCTest test `iPhonePhysical`/`iPadPhysical` vs Simulator.
18. Xây bộ setup/teardown để A/B tests độc lập, không dùng production credentials.
19. Chọn ít nhất một ca UI TalkBack/VoiceOver với large text/locale; nêu evidence.
20. Viết **go/no-go report** có gaps, test failures, flaky rate, sign-off, rollback monitoring và những giả định chưa được chứng minh.

### 28.4. Hướng tự đối chiếu

| Nhánh | Kết quả mong đợi |
| --- | --- |
| P01 | **1.728** combinations, chưa tính permission/data scale |
| P02 | Trọng số PASS **29/31≈93,55%**, obligation count **7/8=87,5%**; O8 vẫn BLOCKED |
| P03 | **Chưa release** theo policy giả định vì P2 waiver chưa được phê duyệt |
| P04 | **Chặn release**, vì A/B P0 FAIL bất kể tổng điểm |
| P05 | Test install/runtime lower API và guards, không chỉ compile/target36 |
| P06 | Target-gated behavior có thể đổi dù OS API vẫn 36 |
| P07 | Target36 large-screen policies/windowing khác phone; `sw600dp` |
| P08 | Runtime notification permission trên Android **13 API33+**; API26 không có cùng dialog |
| P09 | Không có bằng chứng minimum deployment 17, cần device/simulator compatible |
| P10 | Không; camera hardware/performance phải test physical |
| P11 | Loại khỏi execution API33, ghi inventory mismatch/BLOCKED và thay profile |
| P12 | B không thấy proof A, không dùng token B upload op-73; file/DB/checksum bảo toàn |
| P13 | **Một** receipt BB-73, reconcile cùng op-73 |
| P14 | **3/20=15% FAIL**; investigation required, không chỉ retry đến xanh |
| P15 | **Không**, 10 MiB ít hơn 18 MiB; phải xử lý insufficient space/ENOSPC |
| P16 | Kiểm tra ngày, vùng, text clipping, số, accessibility labels, đúng locale |
| P17 | **Chưa**, thiếu mobile/deep-link/device evidence của obligation P0 |
| P18 | **BLOCKED_INFRA**, chọn khả thi khác/ghi gap, không chuyển thành PASS |

**Tiêu chí đạt:** người học lập được một ma trận **giải thích được**: có support scope và OS boundaries, ưu tiên theo risk, evidence đúng build/máy, quy tắc PASS/FAIL/BLOCKED, không lấy simulator thay physical, và P0 account privacy/data-loss không bị bỏ qua bởi coverage phần trăm.

## 29. Checklist phát hành, anti-pattern và quy trình điều chỉnh

### 29.1. Ba mươi lỗi phổ biến khi lập device matrix

| Sai lầm | Tác hại | Cách sửa |
| --- | --- | --- |
| “Test trên Android” không có API/OEM | Không biết hỗ trợ phiên nào | Ghi profile đầy đủ |
| Dùng `targetSdk` thay OS runtime | Không thấy minSdk behavior | Ma trận OS × target |
| Compile thành công trên SDK36 ⇒ chạy được API26 | Runtime API/linking crash | minSdk physical/AVD test |
| Chỉ test Pixel AVD ⇒ mọi Android OEM ổn | Background/camera khác | Chọn OEM physical |
| iOS Simulator thay physical camera | Kết luận chất lượng ảnh sai | Real device tests |
| iPhone mới thay test minimum iOS17 | Bỏ sót availability | Giữ compatible iOS17 destination |
| iPad xem như iPhone màn lớn | Bỏ multi-scene/split | iPadOS riêng |
| Chạy full Cartesian product vô hạn | Lãng phí, CI quá tải | Equivalence, pairwise, risk |
| Chỉ pairwise, bỏ B+offline+process death+retry | Mất/rò dữ liệu | Explicit high-order P0 |
| Pairwise sinh device/OS không hợp lệ | False failures | Feasibility constraints |
| Test case pass = mọi cấu hình pass | Gán nhãn sai | Execution × profile |
| 100 test methods = 100 device coverage | KPI sai | Obligation coverage |
| Line coverage cao = permission đúng | Không kiểm tra OS dialog | Instrumentation/real devices |
| Sensor fake = đã test GPS thật | Không đo accuracy/time-to-fix | Physical location tests |
| Không ghi build SHA | Bằng chứng không truy nguồn | Build-bound manifest |
| Có FAIL rồi retry PASS, bỏ log FAIL | Che intermittent production bug | Preserve attempts/flaky triage |
| Infra quota hết => PASS mặc định | Release không có bằng chứng | BLOCKED_INFRA |
| Không phân biệt N/A vs BLOCKED | Bóp méo metrics | Feasibility reason |
| Profile A-33 đã OTA thành API35 nhưng vẫn báo A-33 | Báo cáo sai | Validate OS inventory |
| Sợ chi phí nên bỏ P0 trên iOS | Security blind spot | Mandatory cross-platform tests |
| Android13 permission dialog áp lên API26 | Invalid test | Version-conditioned cases |
| Android16 target36 không test tablet | Resize/cutoff | Large-screen boundary |
| Test debug rồi phát hành release không test | R8/signing bugs | Signed RC on physical |
| Test StoreKit fake rồi tuyên bố purchase live | Sai sandbox/prod semantics | Store-specific integration |
| Test background bằng sleep 30 s cố định | Flaky OS scheduling | Invariants + time/window evidence |
| Chỉ kiểm tra online | Offline/outbox mất file | Network transition scenarios |
| Chỉ kiểm tra A login, không test B | Cross-account leak | Account switch/isolation obligation |
| Chụp ảnh khách thật vào screenshot CI | Rò PII | Synthetic fixtures/redaction |
| Không có owner/waiver deadline | Gap tồn tại vô hạn | Explicit risk acceptance |
| Không cập nhật sau OS mới/incident | Matrix lỗi thời | Review mỗi release/change |

### 29.2. Checklist release gate

- [ ] Support matrix khớp `minSdk`/`targetSdk`/iOS deployment target, Play/App Store distribution và product policy.
- [ ] Ghi rõ Android OS/API level và iOS/iPadOS major/minor/patch trên mỗi device.
- [ ] Có thiết bị cận dưới, OS mới, thay đổi API quan trọng, form factors và OEM representative.
- [ ] Không gán OS/thiết bị không tương thích vào matrix; profile đã được inventory validate.
- [ ] Tách physical/emulator/Simulator rõ; hardware-specific tests có thiết bị thật.
- [ ] Có đại diện Android API33 notifications, API34 photos, API35/36 edge-to-edge, API36 tablet/Back theo support.
- [ ] iOS minimum deployment, iPhone/iPad scenes, UI/accessibility và native hardware paths được chọn theo rủi ro.
- [ ] Unit/contract tests không bị nhầm thành device/OS tests.
- [ ] P0 security/data loss/duplicate purchase-or-upload có obligations explicit trên cả hai nền tảng nếu liên quan.
- [ ] Có A/B account isolation với auth backend, local DB/cache, deep link/notification/pending callback.
- [ ] Có kiểm tra permission granted/denied/revoked theo OS thực; khác permission với business authorization.
- [ ] Có offline/outbox/process death/ACK lost/low storage và thông báo đúng trạng thái cho user.
- [ ] Có camera/GPS/thermal/ABI/RAM tests trên physical profiles phù hợp.
- [ ] Có large screen/foldable/window resize, rotation, safe area, keyboard và Dynamic Type/font lớn.
- [ ] Có vi-VN và một locale khác với timezone/date formatting, không lộ dữ liệu thật trong fixtures.
- [ ] Có TalkBack/VoiceOver focus/navigation và đường tương đương khi gesture khó.
- [ ] Mỗi matrix execution có build identity, profile, setup, outcome, evidence và người chịu trách nhiệm.
- [ ] Chỉ PASS khi assertions đạt trên đúng release build; NOT_RUN/BLOCKED/N/A không tự chuyển PASS.
- [ ] Tỷ lệ coverage weighted và unweighted được tính từ **obligations đạt**, không chỉ số test xanh.
- [ ] Không waiver P0 và không nhầm điểm >90% là đủ nếu còn security FAIL.
- [ ] Flaky test có issue/owner và giữ mọi attempts, không retry cho đến khi xanh.
- [ ] Signed Android release + iOS release/TestFlight đã được kiểm tra trên máy thật.
- [ ] CI/cloud quota, device inventory, credentials và signed build availability đã được theo dõi.
- [ ] QA report nêu tổ hợp **chưa test**, lý do loại, rủi ro còn lại và ngày review.
- [ ] Có canary monitoring OS/OEM/crash/ANR/auth/sync và rollback/fix-forward plan sau phát hành.
- [ ] Team xem lại matrix khi tăng targetSdk, deployment target, thêm SDK/hardware hoặc xuất hiện incident.
- [ ] Không chạy vòng Content QA học thuật STEP6 ở bước biên soạn bài này; test code trong bài là ví dụ cần tích hợp theo project.

### 29.3. Mẫu quyết định phát hành

~~~text
RELEASE CANDIDATE: delivery-2.4.0-rc2 (fixture)
SUPPORT: Android API26–36, iOS >=17 + supported iPadOS
EXECUTION: 12 profiles catalogued; actual assigned subset: TBD
MANDATORY P0:
  O1 A/B isolation: PASS? evidence must include Android+iOS
  O2 Offline no data loss: PASS? evidence must include real devices
  O3 Backend idempotency: PASS? evidence must include server tests
RISK-WEIGHTED COVERAGE:
  passedWeight / committedWeight, e.g. 29/31=93.55% (fixture)
OPEN ISSUES:
  P0/P1 FAIL -> NO-GO
  P2 BLOCKED -> explicitly reviewed waiver required
FLAKY:
  list attempts/causes; not hidden by retries
GO/NO-GO:
  release owner decision with date/signature and rollback plan

Tất cả dấu PASS? phải được điền bằng chứng thật.
Nếu thiếu bằng chứng thì kết quả phải là NOT_RUN/BLOCKED,
không được coi dữ liệu minh họa là báo cáo kiểm thử.
~~~

## 30. Tài liệu chính thức, câu hỏi ôn tập và kết luận

### 30.1. Android — OS changes và kiểm thử nhiều thiết bị

- Android — [Test apps on Android](https://developer.android.com/training/testing/fundamentals): unit/instrumented tests, cách tổ chức test phù hợp.
- Android — [Test in Android Studio](https://developer.android.com/studio/test/test-in-android-studio): chạy nhiều thiết bị và Test Matrix tool window.
- Android — [Firebase Test Lab for Android](https://firebase.google.com/docs/test-lab/android/get-started): cloud device matrix theo device/OS/locale/orientation.
- Android — [Build-managed devices](https://developer.android.com/studio/test/managed-devices): tạo và chạy AVD qua Gradle khi plugin hỗ trợ.
- Android — [Android platform behavior changes](https://developer.android.com/about/versions): phân biệt all-app và target-specific changes.
- Android — [Android 16 behavior changes — target API36](https://developer.android.com/about/versions/16/behavior-changes-16): edge-to-edge, predictive back, large screens.
- Android — [Android 16 changes for all apps](https://developer.android.com/about/versions/16/behavior-changes-all): runtime/device-wide behaviors.
- Android — [Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android 13+.
- Android — [Partial access to photos and videos](https://developer.android.com/about/versions/14/changes/partial-photo-video-access): selected photos Android 14.
- Android — [Testing Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): background WorkManager tests theo library version.
- Android — [Build adaptive apps](https://developer.android.com/develop/ui/compose/layouts/adaptive): phone/tablet/foldable window classes.
- Android — [Request app permissions](https://developer.android.com/training/permissions/requesting): denied/conditional permission flows.
- Android — [Android vitals](https://developer.android.com/topic/performance/vitals): crash/ANR performance monitoring sau phát hành.

### 30.2. Apple — Xcode/Test Plans và release hardware verification

- Apple — [Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): test nhiều device/OS và release trên physical device.
- Apple — [Running your app on simulated or physical devices](https://developer.apple.com/documentation/xcode/running-your-app-on-simulated-or-physical-devices): Simulator limitations và hardware.
- Apple — [Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): XCTest/Swift Testing, reports, repetitions.
- Apple — [Organizing tests with test plans](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback): language/region, launch config và simulated location.
- Apple — [XCTest](https://developer.apple.com/documentation/xctest): unit/UI tests, expectations, CI use.
- Apple — [Swift Testing](https://developer.apple.com/documentation/testing): modern Swift test framework và tags.
- Apple — [Xcode Test Plans](https://developer.apple.com/documentation/xcode/test-plans): test plan configurations.
- Apple — [App lifecycle and scenes](https://developer.apple.com/documentation/uikit/uiscene): scene/window lifecycle.
- Apple — [URLSession background configuration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): uploads/OS background behavior.
- Apple — [UserNotifications authorization](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter): notification permission/settings.
- Apple — [Accessibility for iOS](https://developer.apple.com/accessibility/ios/): VoiceOver/Dynamic Type.
- Apple — [Crash reports](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): device/OS/build diagnostics.

**Đối chiếu phiên bản tại mỗi release:** link Apple/Android mô tả API và giới hạn có thể được sửa theo Xcode/SDK hoặc phiên bản OS mới. Ma trận trong bài dùng Android API 26/31/33/34/35/36 và iOS/iPadOS 17/18/26 **để học kỹ thuật chọn**, không là danh sách cố định cho mọi release năm 2026. Khi có OS mới, cập nhật supported versions và test obligations từ nguồn chính thức.

### 30.3. Câu hỏi tự đánh giá

1. Vì sao chỉ có một chiếc Android đang chạy tốt chưa chứng minh app tương thích mọi thiết bị đã hỗ trợ?
2. `minSdk`, `targetSdk` và `compileSdk` khác nhau ra sao trong kế hoạch kiểm thử?
3. Vì sao Android API36 phone không thay việc thử large-screen tablet API36 với target36?
4. Minimum iOS deployment và Xcode SDK khác nhau ra sao?
5. Simulator có thể thay physical iPhone để kiểm thử camera autofocus hoặc APNs background delivery không?
6. Tại sao ma trận cần tách support scope, selected executions và evidence?
7. Naive product 12×12×3×2×2 cho bao nhiêu lượt?
8. Pairwise có thay test P0 khi A logout+B login+offline+process death không?
9. Khi một profile bị cập nhật OS bằng OTA, cần làm gì với execution label?
10. `POST_NOTIFICATIONS` runtime permission có test theo kiểu Android13 trên API26 không?
11. Vì sao coverage 29/31 ≈93,55% không tự biến O8 BLOCKED thành PASS?
12. Khi O1 P0 FAIL, coverage còn cao có cho release không?
13. Có thể dùng code line coverage để chứng minh runtime permission UI không?
14. Khi test FAIL một lần rồi PASS sau retry, báo cáo thế nào?
15. Vì sao cần giữ evidence gắn đúng release build, thay vì chỉ lưu screenshot?
16. Khi Android WorkManager không dispatch trong 30 giây, có thể tuyên bố app FAIL luôn không?
17. iPad có hai scenes và A/B khác nhau, cần test những bất biến privacy nào?
18. Ảnh chứng từ 18 MiB có chính xác bao nhiêu byte?
19. Mất mạng sau upload và ACK lost có đồng nghĩa tạo operationId mới không?
20. Khi có thiết bị/OS release mới, quy trình nâng ma trận cần cập nhật gì?

**Hướng đáp án:** (1) OS/OEM/hardware đa dạng; (2) min install, target behaviors, compile APIs; (3) large-screen window policy; (4) minimum runtime vs compile SDK; (5) không; (6) cam kết ≠ đã test; (7) **1.728**; (8) không; (9) validate inventory/reassign, không fake PASS; (10) không; (11) thiếu evidence vẫn thiếu; (12) không; (13) không; (14) giữ attempts, triage flaky; (15) traceability; (16) chưa chắc, OS scheduler; (17) cache/token/owner/scene; (18) **18.874.368 byte**; (19) không, retry cùng op-73; (20) support, boundary risk, inventory, tests và release gates.

**Kết luận:** ma trận kiểm thử Android/iOS là **hệ thống cam kết — chọn lựa — thực thi — bằng chứng — quyết định phát hành**. Một ma trận tốt không đòi test mọi tổ hợp 1.728 lần; nó phân vùng OS/device theo hành vi, test các ngưỡng quan trọng, dùng pairwise cho rủi ro vừa phải và **luôn bổ sung kịch bản P0 đa chiều** cho dữ liệu/ủy quyền. Kết quả phải ghi đúng build, OS/API, loại thiết bị, account, network/permission state và PASS/FAIL/BLOCKED; Simulator/AVD không thể thay mọi physical test. Khi ma trận được review cùng backend, QA, Android/iOS, Security và Product, việc phát hành có thể đưa ra quyết định dựa trên **nguy cơ còn lại và chứng cứ thực**, thay vì số lượng test “xanh” không có ngữ cảnh.

