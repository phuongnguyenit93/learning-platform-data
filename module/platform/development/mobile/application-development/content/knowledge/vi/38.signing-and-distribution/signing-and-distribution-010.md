# Kiểm tra cài mới, cập nhật và nâng cấp dữ liệu từ bản trước

## Bối cảnh, phạm vi và mục tiêu học tập

Ứng dụng giả định **Kho Di Động** phục vụ nhân viên kho và giao nhận trên **Android/iOS**. Người dùng tạo phiếu xuất nhập, quét mã, đính kèm ảnh chứng từ, đôi khi chụp vị trí xác nhận, lưu dữ liệu ngoại tuyến rồi đồng bộ qua một **outbox bền vững** khi có mạng. Ứng dụng được ký, phân phối qua các kênh phù hợp và có nhiều phiên bản cùng tồn tại trên thiết bị.

Nhóm phát hành bản **5.2** để thay schema cục bộ từ **v14 sang v15**, bổ sung nguồn ảnh chứng từ, cải thiện retry và đổi một thư viện lưu trữ. Trong đội kiểm thử, người mới có thể cài 5.2 từ đầu và thấy ứng dụng hoạt động tốt. Nhưng người đang dùng bản 5.0 có **23 phiếu PENDING, 5 lần upload mất ACK, 4 ảnh nằm trong App Group/Android app-specific storage và quyền camera đã bị thu hồi** có thể gặp lỗi hoàn toàn khác: update không cài được do signing, database không migrate, ảnh bị mất, tác vụ cũ gửi trùng phiếu hoặc dữ liệu của tài khoản A xuất hiện khi B đăng nhập.

Đây là bài thuộc chương **Ký và phân phối** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK native, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời xem xét lựa chọn đa nền tảng. Trọng tâm là **độ tin cậy của đường chuyển tiếp từ phiên bản đang được người dùng cài sang bản phát hành mới**, không chỉ là chạy lệnh build hoặc cài app trên máy sạch. Không có ghi chú đặc biệt bổ sung; tên ứng dụng, build, số liệu, chính sách sản phẩm và minh họa đều là **dữ liệu học tập**, không phải số đo từ một ứng dụng thật.

Sau bài, học viên có thể:

1. Phân biệt **fresh install, in-place app update, OS update, restore/reinstall, migration và account switch**.
2. Xác định những điều kiện nền tảng để **bản mới thực sự nâng cấp được bản đã cài**, gồm package name/application ID, signing lineage, version code trên Android và bundle identifier, Team/signing/distribution trên iOS.
3. Lập **upgrade compatibility matrix** từ các bản cũ được hỗ trợ, nhiều OS, trạng thái quyền, phiếu pending và dữ liệu đã đồng bộ.
4. Thiết kế migrations **versioned, transactional, idempotent/restart-safe** cho SQLite/Room/Core Data hoặc persistence layer tương ứng.
5. Bảo toàn **outbox, operation ID, thời điểm nghiệp vụ, account scope, encryption key references, file attachments và consent/retention**.
6. Viết **Kotlin/Swift/SQL tests** kiểm bất biến trên cài mới và cập nhật tại chỗ; không phụ thuộc vào việc xóa app trước khi test.
7. Kiểm sự khác biệt giữa **distribution channel, signing, backup/restore, permission state và background scheduling** trên thiết bị thật.
8. Định nghĩa **release gates, staged rollout, incident response và hotfix** khi người dùng đã cài bản lỗi.
9. Giải sáu tình huống thực hành độc lập và lập báo cáo kiểm thử có **tử số, mẫu số, evidence và kết luận**.

**Nguyên tắc quan trọng:** Một bản cài mới hoạt động hoàn hảo không chứng minh **dữ liệu từ bản trước vẫn tồn tại**. Một chữ ký hợp lệ không chứng minh migration đúng. Một migration báo “thành công” không chứng minh **mọi phiếu chờ vẫn thuộc đúng tài khoản và chưa bị gửi trùng**.

## 1. Định nghĩa: “cài mới”, “cập nhật” và “nâng cấp dữ liệu” là các đường khác nhau

### 1.1. Sáu đường cần đặt tên rõ

| Đường | Trình tự | Điều cần kiểm | Bẫy phổ biến |
|---|---|---|---|
| **Fresh install** | Thiết bị/profiles chưa có app → cài bản mới | Defaults, onboarding, quyền, schema mới, basic UX | Dùng kết quả thay cho upgrade |
| **In-place update** | Đang có bản cũ + dữ liệu → cài bản mới cùng app identity | Cài đặt thành công, giữ data, migrate, workers, auth, files | Gỡ app cũ trước khi cài |
| **OS update only** | Giữ binary cũ → nâng Android/iOS | Permission/background/storage policy theo OS mới | Gộp với app update |
| **App update + OS update** | Nâng app trước OS hoặc OS trước app | Thứ tự có thể làm thay grant/scheduler behavior | Test chỉ một thứ tự |
| **Reinstall/restore** | Gỡ app hoặc đổi thiết bị → cài + khôi phục dữ liệu theo cơ chế | Backup eligibility, keychain/keystore, cloud/server reconciliation | Giả local sandbox và keys luôn sống |
| **Account switch/logout** | Đang có data A → logout → login B, có thể ngay lúc update | Isolated DB/outbox/files/worker callbacks | Dùng token B gửi pending A |

**In-place update** nghĩa là hệ thống thay binary của app đã cài với **cùng app identity hợp lệ**, trong khi app-managed data được giữ theo OS contract. Nó **không** có nghĩa mọi cache/temp file, quyền, phiên đăng nhập hoặc job nền chắc chắn còn nguyên; những thứ đó cần đánh giá và kiểm thực tế.

### 1.2. Data migration không chỉ là SQL

Một bản app mới có thể thay:

- **Schema database:** thêm bảng, cột, chỉ mục, foreign key, constraints hoặc FTS.
- **Serialization format:** JSON/Kotlin serialization/Codable, tên enum, timezone và nullability.
- **File paths:** internal files, cache, Android scoped storage, iOS App Groups hoặc extension staging.
- **Encryption:** alias Android Keystore/iOS Keychain, key rotation, DB encryption metadata.
- **Account/session ownership:** user/account ID, token cache, namespace và PendingIntent/deep links.
- **Background work identity:** WorkManager Worker class/unique name; BGTask identifier, background URLSession identifier.
- **Remote contracts:** API schema, idempotency keys, server-side minimum supported version.
- **Privacy/permissions:** cờ consent, retention, quyền Photos limited, approximate location, notification preferences.

Vì vậy “migration SQL chạy được” chỉ là **một thành phần** của upgrade readiness.

### 1.3. Sơ đồ nâng cấp an toàn

```mermaid
flowchart TD
    OLD["Installed app N-1 with offline DB, files, grants, pending work"] --> IDENT["Check app identity, signing, version and channel"]
    IDENT --> VALID{"In-place installation possible?"}
    VALID -->|"No"| BLOCK["Block candidate; fix signing/package/bundle continuity"]
    VALID -->|"Yes"| UPDATE["Install new binary without uninstalling"]
    UPDATE --> MIG["Transactional migrations and file mapping"]
    MIG --> CHECK{"Integrity + account + outbox invariants?"}
    CHECK -->|"No"| SAFE["Preserve evidence and data; prevent unsafe sync"]
    CHECK -->|"Yes"| PERM["Refresh OS permissions/session/background eligibility"]
    PERM --> WORK["Reconcile pending work with stable operation IDs"]
    WORK --> ACK{"Authorized server ACK?"}
    ACK -->|"No"| PENDING["Keep durable PENDING/ERROR state and retry safely"]
    ACK -->|"Yes"| SYNC["Atomic update to SYNCED; cleanup according to policy"]
    PENDING --> MON["Monitor cohorts and support recovery"]
    SYNC --> MON
```

Một app có thể được hệ điều hành cài thành công nhưng không qua gate dữ liệu; khi đó **không tự xóa DB** hoặc ép người dùng gỡ app. Cần chặn những side effect nguy hiểm, hiển thị trạng thái khôi phục và chuẩn bị fix/migration theo policy.

### 1.4. Ba lớp “đã cập nhật thành công”

| Lớp | Dấu hiệu | Bằng chứng cần có |
|---|---|---|
| **OS installer/package layer** | Binary mới được cài thay app cũ | App/package/bundle identity và version/build mới trên thiết bị |
| **Local data layer** | DB/files/settings đọc được theo schema mới | Row counts, referential integrity, owner scope, file checksums |
| **Business/backend layer** | Outbox được reconcile, không mất/nhân bản | Stable operation IDs, server ACK, account auth, retention |

Chỉ thấy màn hình đăng nhập v5.2 chưa xác nhận cả ba lớp. Một báo cáo cần ghi **vượt qua lớp nào** và lớp nào còn UNKNOWN.

### 1.5. Không đồng nhất rollback và cài lại

Khi app 5.2 đã nâng DB từ v14 → v15, bản 5.1 có thể **không hiểu schema mới**. Rollback binary bằng công cụ không được kiểm, hoặc yêu cầu user uninstall/reinstall, có thể mất phiếu offline. Chiến lược nên ưu tiên **server backward compatibility, kill-switch an toàn, hotfix forward, migration recovery và backup theo chính sách**, không hứa App Store/Google Play tự hạ version trên mọi thiết bị.

## 2. Xác lập baseline trước khi bắt đầu test nâng cấp

### 2.1. Lập inventory của bản cũ và bản mới

Ví dụ contract cần điền bằng dữ liệu thực:

```text
Application: Kho Di Động (fictional)
Source old/new: commit OLD / commit NEW
Old app: 5.0 / build 500
New app: 5.2 / build 520
Android: applicationId, versionCode, signing lineage, SDK levels
iOS: CFBundleIdentifier, CFBundleVersion, Team/signing, app extensions
Distribution: debug, internal testing, TestFlight, App Store/Play
Data: schema v14 -> v15, migration graph, file layout
Auth: account-scoped tokens/key references
Pending work: WorkManager/BGTask names and formats
Backend: API versions, retry and idempotency contract
Privacy: permissions, consent and retention schema
Test devices: OS/build/architecture/storage/network state
```

**Đừng tự suy app version từ tên APK/IPA.** Kiểm metadata **trong artifact đã ký** và phiên bản thực tế hệ điều hành đang nhận; source config có thể bị build flavors/xcconfig overrides thay đổi.

### 2.2. Dữ liệu fixture phải mô phỏng trạng thái đang sống

Một fixture tốt không chỉ có 100 dòng dữ liệu hợp lệ:

| Trạng thái | Vì sao quan trọng | Ví dụ |
|---|---|---|
| **SYNCED** | Giữ server revision, không upload lại | Phiếu 12 đã ACK |
| **PENDING** | Chờ mạng, phải migrate/bền vững | Phiếu 13 offline |
| **IN_FLIGHT** | Có thể đã gửi, ACK chưa về | Phiếu 14 đang retry |
| **CONFLICT** | Có sửa đổi server/client đồng thời | Phiếu 15 revision cũ |
| **FAILED_RETRYABLE** | Cần backoff, phân loại đúng | HTTP 503/network timeout |
| **FAILED_PERMANENT/BLOCKED** | Không retry vô hạn | Authentication revoked |
| **FILE_STAGED** | Phiếu trỏ tới file/URI có lifetime cụ thể | Ảnh chứng từ local |
| **ACCOUNT_CHANGED** | Job/token cũ không được gửi sang account mới | A logout, B login |
| **PERMISSION_CHANGED** | OS có thể revoke/limit grant | Location approximate, camera denied |
| **LOW_STORAGE** | Migration phải xử lý hết dung lượng | Database/file rewrite fail |

**Fixture nên được tạo bằng bản cũ thật hoặc một snapshot được xác minh với schema cũ**, không chỉ dùng bản mới tự tạo vài record rồi gọi đó là upgrade.

### 2.3. Chọn các phiên bản cũ được hỗ trợ theo dữ liệu thực

Nếu vẫn có người dùng 4.8, 5.0 và 5.1, kiểm các đường **4.8→5.2, 5.0→5.2, 5.1→5.2**, không chỉ “bản ngay trước”. Cần biết:

- Cách cài trực tiếp từ old build lên new build theo kênh phân phối.
- Data migrations của mọi đường phiên bản; SQLite/Room/Core Data phải nối được schema.
- Feature flags/backend APIs còn phục vụ clients cũ.
- Quyền, cache/session và encryption formats của từng cohort.
- Đường nâng app trước OS và OS trước app nếu có rủi ro tương thích.

Không nhất thiết thử mọi bản từng phát hành trong lịch sử; cần công bố **minimum supported upgrade source**, dữ liệu adoption/telemetry liên quan và lý do chọn nhóm rủi ro cao.

## 3. Android: điều kiện để một APK/AAB là bản cập nhật hợp lệ

### 3.1. Application ID và chữ ký thuộc identity của app

Một app Android có **application ID/package name**; hệ thống dùng danh tính gói cùng những quy tắc **signing certificate/signing lineage** để quyết định có được cập nhật gói đang cài hay không. Một app tên hiển thị “Kho Di Động” giống nhau không có nghĩa chúng là cùng gói.

| Thuộc tính | Cài mới | Update tại chỗ | Bẫy |
|---|---|---|---|
| App display name | Hiển thị cho người dùng | Có thể thay | Không phải identity |
| `applicationId` | Tạo identity gói mới | Phải phù hợp identity gói đã cài | Flavor staging/production bị lẫn |
| Signing certificate/lineage | Có thể dùng signing hợp lệ mới của gói mới | Phải đáp ứng continuity/update policy của OS | Dùng debug keystore thay release signing |
| `versionCode` | Build đủ điều kiện cài/phân phối | Thông thường phải tăng theo update/store policy | Cùng/lùi version code bị từ chối |
| `versionName` | Marketing string | Có thể thay | Không thay versionCode |
| target/min SDK | Xác định compatibility/runtime | Thiết bị phải thỏa yêu cầu | Bản mới không hỗ trợ OS cũ |
| Local app data | Sandbox mới | OS thường giữ app-specific data | QA đã uninstall trước |

**Không hứa** mọi trường hợp version code “bằng nhau” hoặc downgrade đều được cài: package manager, flags, debug build, OS và store có quy tắc khác nhau. Với bản phân phối thật, thiết kế **versionCode tăng**, đúng package/signing lineage và kiểm kênh phân phối.

### 3.2. Play App Signing: upload key khác app signing key

Khi ứng dụng dùng **Google Play App Signing**, cần phân biệt:

- **Upload key:** xác thực App Bundle/APK upload từ developer tới Play theo setup.
- **App signing key:** Play dùng để ký APK phân phối tới thiết bị trong mô hình dịch vụ.
- **Play publishing API credential:** cấp quyền thao tác release/tracks, không phải một trong hai khóa ký trên.
- **Installed app signing identity:** identity thực được hệ thống dùng khi kiểm bản update được phân phối.

Do đó, tự ký AAB bằng **upload key** rồi đem certificate fingerprint của upload key so trực tiếp với APK người dùng nhận từ Play có thể dẫn đến kết luận sai. Cần biết **ký ở giai đoạn nào** và kiểm identity theo mô hình Play App Signing của app. Nếu phân phối APK trực tiếp ngoài Play, contract khác và signing key thực trên APK càng quan trọng.

### 3.3. Kịch bản update an toàn Android

Một lab trên thiết bị giả lập/thiết bị test có thể tiến hành như sau (các lệnh chỉ minh họa):

```bash
# Bản cũ và mới là hai APK test có cùng applicationId,
# signing lineage hợp lệ và versionCode tăng.
adb install "fixtures/KhoDiDong-v5.0.apk"

# Mở app v5.0, tạo phiếu offline + ảnh + token giả.
# Không chạy adb uninstall hoặc pm clear.

# Cài đè app mới vào đúng package.
adb install -r "fixtures/KhoDiDong-v5.2.apk"

# Đọc thông tin gói và kiểm DB/business state từ app/test harness.
adb shell dumpsys package com.example.warehouse
```

**Giới hạn:** đường dẫn APK chỉ là ví dụ, lệnh này không được chạy trong bài. `adb install -r` là thao tác **thay thế gói đang cài nếu hệ thống chấp thuận**; không tự bypass signature/version/OS policies. `dumpsys package` có output dài, phiên bản thay đổi và có thể chứa thông tin không phù hợp để upload lên public logs; trích xuất/test đúng trường cần thiết. Với AAB từ Play, cần **cài đúng artifacts/kênh hoặc sử dụng cơ chế test do Play hỗ trợ**, không mặc định sideload một APK khác chữ ký đại diện cho Play update.

### 3.4. Mismatch chữ ký khác lỗi migration

Nếu Android báo không thể cập nhật do certificate conflict/signature mismatch, **app mới chưa chạy migration**. Debug nên theo thứ tự:

1. Xác minh installed package name/application ID.
2. Xác minh certificate/signing lineage của bản đang cài và bản chuẩn bị update.
3. Kiểm channel: Play-signed device APK hay test sideload APK? Có đang nhầm upload key với app signing key?
4. Kiểm versionCode, minSdk, device OS/ABI và policy.
5. Chỉ sau khi **update cài thành công** mới xét DB migration, outbox, permissions.

Đừng sửa bằng cách “uninstall bản cũ rồi cài mới” rồi báo update PASS; điều đó **bỏ qua continuity** và có thể xóa dữ liệu.

### 3.5. Kiểm chữ ký và manifest trên artifact thực

Các công cụ được cung cấp trong Android SDK Build Tools như **apksigner** có thể kiểm APK signature theo các tùy chọn/OS rules tương ứng. Một AAB cần được kiểm bằng công cụ phù hợp với bundle và **Play signing flow**; không giả kiểm APK test là đủ kiểm toàn bộ APK splits do Play phân phối.

```bash
# Chạy trên APK test artifact thích hợp.
apksigner verify --verbose --print-certs \
  "fixtures/KhoDiDong-v5.2.apk"
```

Trong thực tế, nên đưa **fingerprint/certificate identity đã được phê duyệt** vào release record, không công khai private signing key. Nếu có key rotation/certificate lineage, cần **test đường nâng cấp theo OS/API levels được hỗ trợ**, kèm xem xét chính sách store và tính tương thích.

### 3.6. Device backup và Android Keystore không đồng nghĩa

Android có các cơ chế backup/restore với rule phụ thuộc phiên bản, target SDK, chính sách/transport và loại dữ liệu. **Một Android Keystore key thuộc thiết bị/app thường không được giả là một giá trị có thể restore trên thiết bị khác.**

Nếu backup DB chứa ciphertext dùng key chỉ tồn tại trên máy cũ, restore sang máy khác có thể **không giải mã được**. Cần thiết kế:

- Cái gì được backup: DB, preferences, document files, settings; cái gì bị loại trừ.
- Tách dữ liệu **có thể khôi phục từ server** khỏi dữ liệu chỉ ở máy và bản nháp chưa đồng bộ.
- Không backup plaintext secrets/long-lived access tokens.
- Nếu dùng encryption, xác định **key recovery contract** (server-side escrow theo policy, user key, hoặc đánh dấu local-only không restore).
- Test restore trên **máy/OS/profile khác** với user test account, không chỉ backup/restore cùng giả lập.
- Nếu restore không thể giải mã, **không xóa dữ liệu yên lặng**; thông báo và thực hiện recovery phù hợp.

**Đừng dùng backup làm cách chữa migration lỗi** khi chưa hiểu secret scope và retention.

### 3.7. Android Auto Backup/data extraction policy cần audit theo variant

Kiểm cấu hình backup/data extraction rules, app-specific storage và thư viện để biết file nào nằm trong phạm vi backup. App có thể chứa:

- Outbox DB và chứng từ chưa gửi.
- Shared preferences không có secret.
- Android Keystore aliases.
- Camera cache.
- Token/config/session metadata.

Mỗi loại có **quyền lưu/backup/restore** riêng. Đối với dữ liệu không thể khôi phục nếu key mất, test phải kiểm **recovery UX**, không chỉ đếm files đã được hệ thống restore. Cần xác minh rules với OS/target SDK và distribution method thực, vì cơ chế backup của các Android versions khác nhau.

### 3.8. Update và quyền truy cập

Quyền camera, vị trí, notifications hoặc selected photos là trạng thái do OS/user quản lý; **không lưu mãi một boolean “hasPermission” vào DB version 14 rồi khôi phục như chân lý trong version 15**. Một bản app mới:

- Đọc lại trạng thái quyền tại thời điểm dùng/foreground resume.
- Xử lý denied, reduced accuracy, user-selected photos và Settings changes.
- Không tự xin quyền rộng hơn chỉ vì có data cũ.
- Giữ outbox PENDING ngay cả khi notification permission denied; **hiển thị trong ứng dụng**.
- Không dùng permission mới để truy cập dữ liệu trái mục đích consent.

Ví dụ, user đã chụp một ảnh và lưu file có phép trong sandbox trước update; camera permission bị thu hồi sau đó. Việc **đọc file đã lưu** không nhất thiết cần quyền mở camera mới, nhưng xử lý/upload còn phải theo **user consent, retention và account authorization**.

## 4. iOS: bundle identity, signing và đường update qua TestFlight/App Store

### 4.1. Các thông số identity quan trọng

| Thuộc tính | Vai trò | Lỗi thường gặp |
|---|---|---|
| `CFBundleIdentifier` | Identity ứng dụng/bundle | Debug/Staging bundle ID lẫn với Production |
| Application identifier/Team signing | Entitlement/code-signing identity theo Apple model | Team/capability thay không đúng |
| `CFBundleShortVersionString` | Version marketing | Không đồng nghĩa build ID |
| `CFBundleVersion` | Build number của sản phẩm | Kênh phân phối từ chối/nhầm build |
| `.xcarchive` | Kết quả archive app/embedded products | Thiếu extension/metadata/dSYM |
| IPA/ExportOptions | Gói xuất cho kênh phân phối | Xuất Ad Hoc rồi tưởng là Store IPA |
| Provisioning profile | Mapping app ID, team, distribution/capabilities | Profile app đúng, extension sai |
| App Groups entitlement | Chia sẻ file/container giữa app và extension | Staging file không còn truy cập |

Một app được **cài mới** bằng bundle ID mới có thể chạy tốt nhưng **không cập nhật** app hiện có với bundle ID cũ. Khi thay Team/signing, App Groups hoặc capabilities, cần kiểm **cơ chế chuyển giao tài khoản/app theo chính sách Apple**, không tự giả update continuity.

### 4.2. Không lấy TestFlight như bản sao tuyệt đối của App Store

TestFlight và App Store có thể dùng cùng sản phẩm/bundle theo thiết lập, nhưng cơ chế beta distribution, receipt, beta entitlement/config và thời hạn bản beta khác production. Một TestFlight build cài được không chứng minh mọi điều kiện production review/distribution đã đạt. Khi kiểm **TestFlight → App Store** hoặc **App Store → TestFlight**, ghi rõ:

- Installed app channel, current build và signing identity.
- Dữ liệu app container/App Groups cần giữ.
- Subscription/IAP receipt/environment cần xử lý khác nếu tính năng có.
- Extension/notification access và backend flavor.
- Apple rules/các hành vi cụ thể của thiết bị đang test.

Không giả có thể lấy một IPA Development/Ad Hoc và “cài đè” ứng dụng App Store trên mọi thiết bị; phải dùng đường phát hành hợp lệ và bảo đảm identity.

### 4.3. Một đường test iOS với Simulator

Từ app cũ đã build cho Simulator, có thể dùng:

```bash
# Simulator phải đã boot, app packages phù hợp simulator.
xcrun simctl install booted \
  "fixtures/WarehouseOld.app"

# Tạo offline data bằng app v5.0/test harness.
# KHÔNG xcrun simctl uninstall trước update.

xcrun simctl install booted \
  "fixtures/WarehouseNew.app"

# Mở app mới và chạy kiểm thử migration/account/outbox.
xcrun simctl launch booted com.example.warehouse
```

Đây là **lệnh minh họa**, phụ thuộc signing/bundle/deployment target và trạng thái simulator. Trên Simulator, behavior **code-sign/store/notification/Keychain và backup** không hoàn toàn đại diện thiết bị thật; cần thêm TestFlight/App Store/device paths. Không cài nhầm macOS/iOS device archive vào Simulator vì architecture/platform slices khác.

### 4.4. iOS app container và App Group files

Với app có **Share Extension**, ngoài DB trong app sandbox còn có files trong **App Group container**. Một bản nâng cấp có thể đổi:

- Đường dẫn tương đối/naming file staging.
- Extension version/schema của payload.
- App Group identifier/entitlement.
- Consumer code parse `NSItemProvider` data.
- Mapping ảnh vào account và phiếu.

Không hard-code absolute sandbox path từ bản cũ: sandbox/container location có thể đổi theo cài đặt và OS. Lưu **relative file key/UUID** rồi resolve từ container hiện tại thông qua Foundation APIs. Nếu thay App Group/entitlement, cần **migration plan hợp lệ**; app mới không thể tự đọc container không được quyền truy cập.

### 4.5. iOS Keychain và “app data persists” là hai bài toán

iOS Keychain có semantics theo **access group, Team, accessibility class, device/passcode và backup/restore**. Không giả rằng:

- User defaults/SQLite và Keychain luôn được backup/restore giống nhau.
- Đổi signing Team/access group vẫn đọc được key cũ.
- Mọi Keychain item tồn tại sau uninstall trong mọi tình huống.
- Token còn đọc được nghĩa backend session vẫn còn hiệu lực.

Sau in-place update, **đọc keychain references có kiểm**, xử lý auth re-login nếu cần, không khôi phục tài khoản A dưới B. Nếu encryption key không thể truy cập và DB chỉ có ciphertext, cần phương án recovery/diagnostics phù hợp, không xóa DB im lặng.

### 4.6. iOS permission và background state khi cập nhật

Check:

- Camera/Photos library **denied/limited**; system picker khi phù hợp.
- Core Location authorized/reduced accuracy/Settings revoked.
- UserNotifications permission/Focus/scheduled summary.
- BGTaskScheduler identifiers, Background Modes và handler registration.
- Background URLSession identifier, file upload staging, delegates sau process relaunch.
- Share Extension import callbacks vào host app khi app mới có schema khác.

Không hứa iOS background task **chạy tại một mốc giờ cố định** sau update; một công việc bị OS hoãn không đồng nghĩa mất dữ liệu, nếu outbox bền vững và có **foreground recovery path**.

### 4.7. iOS archive/export gate của update path

Một IPA mới chỉ nên được coi là **update candidate** khi:

1. App bundle ID đúng.
2. Team/signing/profile/entitlements hợp lệ cho production channel.
3. Embedded extensions cũng được ký/đóng gói đúng.
4. Build number/version đáp ứng channel rules.
5. Source commit, scheme, Xcode version, release config và final IPA hash đã ghi.
6. Test **in-place update từ các bản cũ được hỗ trợ**, không chỉ fresh install.
7. dSYM/binary UUID và crash diagnostics được lưu.
8. Store processing/review/rollout được theo dõi riêng với test/build success.

**Không tự thay ký/chỉnh Info.plist trong IPA đã được phê duyệt** mà không tạo lại/kiểm chứng candidate cuối cùng: bytes và provenance có thể đã đổi.

## 5. Thiết kế database migration: không xóa dữ liệu để “làm cho chạy”

### 5.1. Bất biến phải giữ xuyên suốt schema version

Trước khi sửa DB cần định nghĩa **business invariants**:

1. Mọi phiếu được tạo thành công ở bản cũ vẫn có **stable record ID** và owner account hợp lệ.
2. Mọi outbox operation `PENDING/IN_FLIGHT/CONFLICT` còn dữ liệu cần retry/reconcile.
3. Server revision/ACK không bị mất hoặc biến thành “đã đồng bộ” giả.
4. Timestamp **nghiệp vụ xảy ra** được giữ, không thay bằng thời điểm migration.
5. Nullable/unknown fields không bị mặc định thành thông tin **chưa từng thu thập** (ví dụ precise location).
6. Migration không biến phiếu của account A thành phiếu của B.
7. Đường dẫn file/attachment còn resolve được, hoặc trạng thái lỗi cần phục hồi được ghi rõ.
8. Transaction không để lại **schema nửa cũ nửa mới** sau crash/mất pin.
9. Backup/restore, encryption và retention áp dụng đúng với old/new schema.
10. Không gọi `SYNCED` chỉ vì migration hay task scheduler hoàn tất.

### 5.2. Minh họa schema v14 → v15

Giả định bảng `receipts` version 14:

```sql
CREATE TABLE receipts (
    id TEXT NOT NULL PRIMARY KEY,
    account_id TEXT NOT NULL,
    observed_at_epoch_ms INTEGER NOT NULL,
    sync_state TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    server_revision INTEGER,
    attachment_key TEXT
);

CREATE UNIQUE INDEX idx_receipts_account_op
ON receipts(account_id, operation_id);
```

Version 15 bổ sung:

```sql
ALTER TABLE receipts
ADD COLUMN photo_source TEXT NOT NULL DEFAULT 'UNKNOWN';

ALTER TABLE receipts
ADD COLUMN location_accuracy_meters REAL;

-- nullable: dữ liệu cũ chưa có accuracy, không bịa 0m hoặc precise.
CREATE INDEX idx_receipts_account_sync
ON receipts(account_id, sync_state);
```

Đây là **migration đơn giản** trong hệ thống SQLite giả định, cần kiểm tên bảng/index đã được tạo, Room/Core Data schema model/identity, foreign keys và các phiên bản cũ. `DEFAULT 'UNKNOWN'` giữ semantic trung thực với dữ liệu cũ. Không tự gán `photo_source='CAMERA'` cho mọi phiếu chỉ vì phiên bản cũ từng có tính năng camera: file có thể đến từ Photos picker hoặc Share Extension.

### 5.3. Tại sao migration phải atomic?

Một kịch bản lỗi:

```text
Old DB v14: 1000 receipts, 36 PENDING.

Step 1: add photo_source column.
Step 2: rewrite 1000 rows.
Step 3: recreate index.
Step 4: set schema version 15.

Device loses power after Step 2.
```

Nếu các bước không được bao bọc bởi transaction hoặc recovery protocol phù hợp, app có thể thấy cấu trúc **một phần v15** nhưng metadata/schema version vẫn v14. Sau restart, migration có thể chạy lại, tạo duplicate column/index hoặc làm mất dữ liệu.

**SQLite hỗ trợ transaction cho nhiều thao tác DDL**; sử dụng một transaction phù hợp với SQLite/Room/Core Data API của framework, validate rồi commit. Một số migrations có side effects **ngoài DB** (copy file, gọi network, key changes) không atomic cùng transaction SQLite; phải thiết kế **staging + journal/recovery + idempotent steps** riêng.

### 5.4. Không dùng fallback phá hủy khi có outbox

Một phương án dễ thấy khi Room migration thiếu:

```kotlin
// ANTI-PATTERN nếu DB chứa phiếu ngoại tuyến chưa gửi:
Room.databaseBuilder(
    context,
    WarehouseDatabase::class.java,
    "warehouse.db"
).fallbackToDestructiveMigration().build()
```

Tùy Room version, hàm có thể có tham số/semantics riêng; điều quan trọng là **không coi destructive migration là cách phù hợp mặc định** khi DB chứa dữ liệu nghiệp vụ chưa đồng bộ. Hệ thống có thể mở app bằng DB trắng và trông như “lỗi đã sửa” trong khi phiếu đã biến mất.

Chỉ cân nhắc destructive policy cho dữ liệu thực sự **có thể tái tạo, không nhạy cảm, không có outbox**, đã được product/security owner chấp thuận; cần chứng minh loại DB/table đó không giữ thông tin quan trọng.

### 5.5. Version graph cần nối được đường nâng từ nhiều bản

Ví dụ migration graph:

```mermaid
flowchart LR
    V12["Schema 12: app 4.8"] --> M1213["Migration 12→13"]
    M1213 --> V13["Schema 13"]
    V13 --> M1314["Migration 13→14"]
    M1314 --> V14["Schema 14: app 5.0/5.1"]
    V14 --> M1415["Migration 14→15"]
    M1415 --> V15["Schema 15: app 5.2"]
    V15 --> VALID["Integrity + outbox + account checks"]
```

Một đường **12→15** phải chạy được cả chuỗi cần thiết hoặc migration trực tiếp có kiểm chứng; không chỉ test **14→15** rồi kết luận user 4.8 có thể update. Một số hệ thống dùng auto-migration hoặc schema mapping; vẫn cần kiểm preservation và business invariants, không xem compiler-generated migration là bằng chứng kết quả.

### 5.6. Migration cần idempotent hay restart-safe?

Phân biệt:

- **Atomic transaction:** hoặc toàn bộ DB schema change được commit, hoặc rollback các thay đổi trong transaction.
- **Idempotent step:** chạy nhiều lần có hiệu quả cuối giống một lần (quan trọng cho file/network/backfill).
- **Restart-safe process:** khi app bị kill bất kỳ bước nào, lần mở sau phát hiện state và tiếp tục/khôi phục đúng.
- **Forward-compatible output:** bản app mới và backend hiểu dữ liệu sau migration.

Không bắt buộc mọi câu `ALTER TABLE` có thể chạy hai lần; nếu transaction và schema version check bảo đảm nó chỉ chạy đúng khi DB ở v14, **restart-safety có thể đạt mà câu ALTER riêng lẻ không idempotent**. Với file-copy và network, nên dùng **stable IDs, staging và explicit migration journal**.

### 5.7. Checkpoint khi dữ liệu rất lớn

Ví dụ app có nhiều nghìn ảnh và phiếu; không nên đọc toàn bộ vào RAM trên main thread. Có thể:

1. Dùng DB transaction nhỏ, SQL set-based updates/indexes khi phù hợp.
2. Với file migration dài, giữ **migration progress journal theo content key/checksum**.
3. Copy/write tệp tới temporary target, flush theo yêu cầu, validate hash rồi **atomic rename** khi filesystem hỗ trợ.
4. Chỉ cập nhật database reference sau khi file đích chắc chắn sẵn sàng.
5. Sau crash, phân biệt file đích hoàn chỉnh, file tạm và file nguồn.
6. Không xóa file nguồn cho đến khi record mới đã verify và retention policy cho phép.
7. Với thiếu dung lượng, hiển thị **khôi phục được** thay vì xóa dữ liệu.

Một transaction SQL không tự bao bọc được filesystem + backend; dùng **two-phase local protocol/idempotent reconciliation** thay vì tuyên bố mọi thao tác đều atomic.

## 6. Android Room: migration và kiểm thử từ database version cũ

### 6.1. Kotlin migration v14 → v15

Giả định Room schema `receipts` đúng như phần trên:

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_14_15 = object : Migration(14, 15) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE receipts
            ADD COLUMN photo_source TEXT NOT NULL DEFAULT 'UNKNOWN'
            """.trimIndent()
        )
        db.execSQL(
            """
            ALTER TABLE receipts
            ADD COLUMN location_accuracy_meters REAL
            """.trimIndent()
        )
        db.execSQL(
            """
            CREATE INDEX IF NOT EXISTS idx_receipts_account_sync
            ON receipts(account_id, sync_state)
            """.trimIndent()
        )
    }
}
```

Room migrations được đăng ký với database builder và framework thực hiện theo cơ chế transaction/schema validation tương ứng. **Các class/API signatures thay đổi giữa các dòng phiên bản Room**, nên mã minh họa dựa trên Room/SupportSQLiteDatabase style và phải đối chiếu với dependency thực. Nếu project dùng Room driver/KMP/new APIs, adapter có thể khác.

### 6.2. Builder và migration graph

```kotlin
val database = Room.databaseBuilder(
    appContext,
    WarehouseDatabase::class.java,
    "warehouse.db"
)
    .addMigrations(
        MIGRATION_12_13, // App thật phải có định nghĩa migration này.
        MIGRATION_13_14,
        MIGRATION_14_15
    )
    .build()
```

Hai migration đầu chỉ là **tên tham chiếu giả định**; ví dụ không build được nếu không có class/code thật. Không đăng ký những tên này rồi bỏ qua việc test chuỗi 12→15. Migrations phải phù hợp **Room-generated expected schema, primary keys, indexes, nullability, foreign keys**; nếu sai, Room có thể từ chối mở DB để tránh dùng schema không tương thích.

### 6.3. Room migration test bằng schema export

Ví dụ cấu trúc instrumented test (rút gọn):

```kotlin
import androidx.room.testing.MigrationTestHelper
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.Rule
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ReceiptMigrationTest {
    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        WarehouseDatabase::class.java
    )

    @Test
    fun migrate14To15_preservesPendingAndUnknownSource() {
        helper.createDatabase("warehouse-test.db", 14).apply {
            execSQL(
                """
                INSERT INTO receipts(
                  id, account_id, observed_at_epoch_ms,
                  sync_state, operation_id, server_revision, attachment_key
                ) VALUES (
                  'receipt-1', 'acct-A', 1700000000000,
                  'PENDING', 'operation-1', NULL, 'photo-1'
                )
                """.trimIndent()
            )
            close()
        }

        val upgraded = helper.runMigrationsAndValidate(
            "warehouse-test.db",
            15,
            true,
            MIGRATION_14_15
        )
        upgraded.query(
            "SELECT photo_source, sync_state FROM receipts WHERE id='receipt-1'"
        ).use { cursor ->
            org.junit.Assert.assertTrue(cursor.moveToFirst())
            assertEquals("UNKNOWN", cursor.getString(0))
            assertEquals("PENDING", cursor.getString(1))
        }
        upgraded.close()
    }
}
```

**Giới hạn:** `MigrationTestHelper` constructors/method signatures và thư viện testing phụ thuộc Room version; ví dụ yêu cầu **exported schema JSON versions** được tạo/đóng gói vào androidTest assets theo cấu hình. Có thể cần import/context khác và cách tạo helper tương thích. Đây là **skeleton minh họa invariant**, không có cam kết copy-chạy ngay. Test production cần thêm:

- Row count trước/sau và unique operation IDs.
- Thử đầy đủ 12→13→14→15, không chỉ 14→15.
- Foreign keys/index/default/nullability.
- File staging/KeyStore/permissions/worker compatibility.
- Tạo DB bằng **binary cũ thật** trên thiết bị rồi cài đè binary mới.

### 6.4. Test lỗi thiếu dung lượng hoặc crash giữa migration

Không dễ mô phỏng `power loss` chính xác trong mỗi CI run; nên có:

- Tests thuần với **injectable migration step checkpoints** và fake failure.
- Instrumented tests kill process tại các điểm được kiểm soát.
- Kiểm DB integrity và retry/migration status sau reopen.
- Physical device test với storage pressure có kiểm soát; không làm hỏng dữ liệu thật.
- Backup/rollback protocol đánh giá theo khả năng framework.

Không đưa tests phá hủy sang thiết bị production hoặc yêu cầu user xóa data để test.

### 6.5. Nâng version WorkManager cùng lúc

Ngoài Room database của app, WorkManager có persistent data riêng. Nếu bản cũ enqueue `LegacyUploadWorker` và bản mới xóa class:

- WorkerFactory không tìm thấy class khi pending work được resume.
- Job có thể fail/retry theo framework nhưng **business outbox không được mất**.
- Cần compatibility wrapper/worker mapping hoặc scheduling reconciliation.
- Kiểm unique-work identifiers, tag và input schema.
- Không dùng cancellation toàn bộ jobs để “cấu hình mới sạch” nếu còn phiếu đang chờ.

Một test cần **tạo pending job ở app v5.0, cài đè v5.2 khi offline, bật mạng, xác minh một logical upload**.

### 6.6. Kotlin policy: kiểm transaction/data, không dựa vào UI

```kotlin
data class UpgradeSnapshot(
    val totalReceipts: Long,
    val pendingReceipts: Long,
    val distinctOperations: Long,
    val orphanAttachments: Long,
    val accountMismatches: Long
)

data class UpgradeGate(val passed: Boolean, val reasons: List<String>)

fun checkUpgrade(
    before: UpgradeSnapshot,
    after: UpgradeSnapshot
): UpgradeGate {
    val reasons = mutableListOf<String>()
    if (before.totalReceipts != after.totalReceipts) {
        reasons += "receipt_count_changed"
    }
    if (before.pendingReceipts != after.pendingReceipts) {
        reasons += "pending_count_changed_without_ack"
    }
    if (before.distinctOperations != after.distinctOperations) {
        reasons += "operation_identity_changed"
    }
    if (after.orphanAttachments != 0L) {
        reasons += "orphan_attachment"
    }
    if (after.accountMismatches != 0L) {
        reasons += "account_scope_violation"
    }
    return UpgradeGate(reasons.isEmpty(), reasons)
}
```

**Phạm vi đúng:** evaluator này chỉ hợp lệ nếu **không có upload/ACK/user action xảy ra trong cửa so sánh**. Nếu đồng bộ thực sự diễn ra đồng thời, pending count có thể giảm hợp lệ; khi đó phải đối chiếu **event/ACK log, snapshot isolation và operation transitions**, không dùng phép so đơn giản để báo FAIL giả. Real migration tests thường chạy offline hoặc đóng băng backend fixture để giữ điều kiện so.

## 7. iOS: nâng cấp SQLite, Core Data và tệp ngoài database

### 7.1. iOS persistence layer phải xác định rõ trước khi migration

Không nên viết SQL trực tiếp nếu app dùng abstraction khác mà chưa hiểu model:

| Tầng lưu trữ | Ví dụ | Migration strategy |
|---|---|---|
| **SQLite trực tiếp** | C API SQLite3, custom repository | Version table/`PRAGMA user_version`, transaction, data validation |
| **Core Data** | NSPersistentContainer, model versions | Lightweight/explicit model mapping, store migration |
| **SwiftData** | Schema versions và migration plan (theo OS/toolchain) | Versioned schema/migration stages, compatibility validation |
| **File JSON/Codable** | Phiếu cache/export | Versioned payload parser, safe defaults, atomic rewrite |
| **App Group files** | Share Extension staging | Relative keys, entitlement continuity, validation và cleanup |
| **Keychain-encrypted DB** | Encrypted payload file/database | Key availability, access-group migration/recovery |

Core Data/SwiftData có **APIs và migration constraints theo iOS SDK**, cần xác minh version đang dùng. Không dùng cùng một câu “add column” cho mọi framework; cần test bằng chính app model và device minimum-supported OS.

### 7.2. Swift SQLite migration transaction mẫu

Giả định app sử dụng **SQLite3** trực tiếp, DB đã mở an toàn ở **schema v14**, bảng có cấu trúc mục 5. Một migration v14→v15 thuần DB có thể viết:

```swift
import Foundation
import SQLite3

struct LocalMigrationError: Error {
    let message: String
}

func runSchema14To15(on db: OpaquePointer) throws {
    let begin = sqlite3_exec(
        db, "BEGIN IMMEDIATE TRANSACTION;", nil, nil, nil
    )
    guard begin == SQLITE_OK else {
        throw LocalMigrationError(
            message: String(cString: sqlite3_errmsg(db))
        )
    }

    var committed = false
    defer {
        if !committed {
            _ = sqlite3_exec(db, "ROLLBACK;", nil, nil, nil)
        }
    }

    let statements = [
        """
        ALTER TABLE receipts
        ADD COLUMN photo_source TEXT NOT NULL DEFAULT 'UNKNOWN';
        """,
        """
        ALTER TABLE receipts
        ADD COLUMN location_accuracy_meters REAL;
        """,
        """
        CREATE INDEX idx_receipts_account_sync
        ON receipts(account_id, sync_state);
        """,
        "PRAGMA user_version = 15;"
    ]

    for sql in statements {
        guard sqlite3_exec(db, sql, nil, nil, nil) == SQLITE_OK else {
            throw LocalMigrationError(
                message: String(cString: sqlite3_errmsg(db))
            )
        }
    }
    guard sqlite3_exec(db, "COMMIT;", nil, nil, nil) == SQLITE_OK else {
        throw LocalMigrationError(
            message: String(cString: sqlite3_errmsg(db))
        )
    }
    committed = true
}
```

**Điều kiện quan trọng:** đoạn code **chỉ được gọi sau khi xác định DB thật sự ở schema 14**, có các bảng/cột tương ứng, và không có connection khác ghi đè ngoài transaction. Với production cần:

1. Kiểm schema version hiện tại/unsupported version trước khi gọi.
2. Duy trì một **single-writer/migration lock**.
3. Dùng app-specific error/reporting; tránh gửi SQL errors có PII/path ra analytics.
4. Chạy DB integrity/foreign key checks và business invariant queries.
5. Đảm bảo các statements không vi phạm constraints/đã tồn tại index.
6. Xử lý rollback và không cho app mở dữ liệu chưa migrate.
7. Với DB mã hóa, đảm bảo key có thể mở được **trước** khi làm schema change.

Đoạn Swift này dùng API SQLite3 trực tiếp, không thay thế migration của Core Data/SwiftData. Nó không định nghĩa app storage location, mở connection, encryption, resource lifecycle hoặc UI progress. Khi thay đổi SQLite pragmas, journal mode hoặc concurrent access, phải kiểm **transaction semantics đúng** trên framework thực.

### 7.3. Không ghi `PRAGMA user_version=15` trước khi xong bước quan trọng

Nếu app update schema version ngay từ đầu rồi copy files sau, khi crash app lần sau có thể thấy “v15 completed” nhưng file chưa chuyển. Cần phân biệt:

- **DB migration completion**: transaction SQL đã commit, schema ở v15.
- **File migration completion**: mọi attachment references đã resolve/validated hoặc trạng thái recovery rõ.
- **Business upgrade readiness**: outbox/account/consent/permissions được reconcile.

Có thể cần một **migration journal có trạng thái theo từng resource**, chẳng hạn `PLANNED → COPIED → VERIFIED → LINKED → OLD_REMOVABLE`. Không gộp tất cả vào một boolean `isUpgraded=true`.

### 7.4. Core Data và lightweight migration

Core Data có thể hỗ trợ **lightweight migration** khi thay đổi model thuộc phạm vi framework suy ra được; thay đổi data model phức tạp có thể cần **mapping model, migration policy hoặc bước chuyển dữ liệu có kiểm**. Kiểm:

- Phiên bản model cũ còn đóng gói/kết nối.
- Quan hệ one-to-many, uniqueness, index, nullability và defaults.
- Dữ liệu “unknown” không tự suy thành giá trị nhạy cảm.
- Existing persistent store mở được với new model trên minimum iOS OS.
- Object IDs/cross-store references và external binary data/attachments.
- App Group extension có thể cùng đọc store hay cần coordination/migration contract.
- Keychain/Cloud sync và background tasks không truy cập store khi đang migrate.

Không mặc định `NSPersistentContainer` khởi tạo thành công nghĩa mọi business invariants đúng; cần **query thực tế** trên store sau migration.

### 7.5. Swift Codable payloads: versioning mà không làm mất trường cũ

Một bản phiếu lưu trong file có thể thay enum hoặc thêm field. Ví dụ **decode v14 payload**:

```swift
import Foundation

struct OldReceipt: Decodable {
    let id: String
    let accountId: String
    let observedAtEpochMs: Int64
    let operationId: String
    let attachmentKey: String?
}

enum PhotoSource: String, Codable {
    case camera
    case picker
    case shareExtension
    case unknown
}

struct CurrentReceipt: Codable {
    let id: String
    let accountId: String
    let observedAtEpochMs: Int64
    let operationId: String
    let attachmentKey: String?
    let photoSource: PhotoSource
}

func upgradePayload(_ old: OldReceipt) -> CurrentReceipt {
    CurrentReceipt(
        id: old.id,
        accountId: old.accountId,
        observedAtEpochMs: old.observedAtEpochMs,
        operationId: old.operationId,
        attachmentKey: old.attachmentKey,
        photoSource: .unknown
    )
}
```

Đây là **pure mapping** có thể unit test: giữ ID/owner/timestamps và chọn `unknown` trung thực. Không cố đoán ảnh đến từ camera nếu file cũ không chứa provenance. Với JSON files, phải xử lý **atomic write, content checksum, file permissions, large payload** và unsupported future schema; không ghi đè file cũ khi encoding mới chưa hoàn chỉnh.

### 7.6. App Group staging từ Share Extension

Một file do Share Extension tạo khi app v5.0 đang chạy có thể chờ host import tới v5.2. Cần contract:

```json
{
  "schemaVersion": 1,
  "attachmentId": "opaque-attachment-id",
  "ownerAccount": "opaque-account-key",
  "relativeFileKey": "staging/attachment-id.jpg",
  "operationId": "import-operation-id",
  "state": "PENDING_IMPORT",
  "contentSha256": "DIGEST_PLACEHOLDER"
}
```

**Không lưu absolute sandbox path** trong record để dùng sau update; resolve relative key từ App Group container hiện tại. Kiểm:

1. Entitlements của app và extension còn có quyền App Group phù hợp.
2. File có trong container và checksum/mime/size hợp lý; tránh path traversal.
3. Account A ở nguồn staging phải được **revalidate** khi B đăng nhập; không tự gán file A sang B.
4. Host import **idempotent** theo attachment/operation ID.
5. App mới vẫn hiểu schemaVersion cũ hoặc có migration path.
6. Khi bị kill giữa import, không có record nửa hoàn tất/không xóa file nguồn sớm.
7. Sau ACK hoặc user cancellation, cleanup theo retention/consent.

### 7.7. iOS file protection và khả năng đọc sau app restart

Các lựa chọn data protection/file accessibility và Keychain accessibility class quyết định khi nào dữ liệu có thể đọc (ví dụ thiết bị đang khóa, sau reboot/trước first unlock). Không nên chọn protection yếu chỉ để BGTask mở được file khi khóa màn hình. Thay vào đó đánh giá **sensitivity và background eligibility**, và thiết kế worker có thể chờ hợp lệ khi key/file chưa sẵn.

Một test nâng cấp trên Simulator không đủ xác nhận **physical-device lock state/File Protection**; cần device test với các trạng thái bảo vệ thích hợp, không đưa file chứng từ thật vào logs.

### 7.8. Kiểm storage quota và migration progress

Migration lớn có thể tiêu tốn disk tạm thời vì SQLite journal, file copy, backup và index rebuild. Đừng tính “file gốc 500 MB” là đủ 500 MB trống; peak disk có thể cao hơn. Cần:

- Dự trù dung lượng theo thực nghiệm trên thiết bị/OS.
- Chunked file processing, hạn chế RAM và foreground UI progress.
- Graceful `ENOSPC` handling, preserve source/rollback local state.
- Không xóa user documents hoặc pending operations chỉ để tạo chỗ.
- Khả năng resume sau process death và báo cáo thống kê integrity.

**Một phần dữ liệu chưa nâng cấp** phải có trạng thái recovery rõ ràng; app không được đánh dấu toàn bộ migration “PASS” chỉ vì onboarding mở được.

## 8. Offline outbox, lost ACK và account isolation khi cập nhật

### 8.1. Vì sao app update có thể gửi phiếu trùng?

Giả sử:

```text
T0: App 5.0 có receipt R42, operation ID O42, state PENDING.
T1: Worker gửi O42 tới backend.
T2: Backend commit thành công O42.
T3: Mạng mất, ACK không về; local vẫn PENDING.
T4: App 5.2 được cài đè.
T5: Worker mới thấy R42 PENDING và retry.
```

Nếu app mới **tạo operation ID mới** ở T5, backend có thể coi đó là một nghiệp vụ khác → duplicate. Nếu giữ cùng operation ID và backend có **idempotent commit contract** theo account/operation, retry sẽ nhận kết quả đã xử lý (hoặc reconcile), không tạo phiếu mới.

**Đúng-và-chỉ-một-lần thực hiện nghiệp vụ** không được giải quyết bằng `WorkManager.enqueueUniqueWork` hoặc `BGTaskScheduler` một mình: scheduler có thể gọi lại, process có thể bị kill và ACK có thể mất. Cần idempotency ở tầng **backend/business transaction**.

### 8.2. Hai hệ trạng thái phải tách

| Trạng thái local | Ý nghĩa | Không tự cho phép |
|---|---|---|
| `DRAFT` | Chưa gửi, còn chỉnh sửa | Tự upload ngoài user policy |
| `PENDING` | Đã lưu bền vững, chờ điều kiện | Gắn SYNCED khi chỉ có network |
| `IN_FLIGHT` | Đang thực hiện yêu cầu | Coi là server commit |
| `SYNCED` | Có ACK/server revision được xác nhận | Xóa tất cả file ngoài retention policy |
| `RETRYABLE_FAILURE` | Lỗi tạm thời, có backoff | Retry vô hạn không giới hạn |
| `BLOCKED_AUTH` | Session/quyền không hợp lệ | Dùng token account khác |
| `CONFLICT` | Revision/data conflict cần xử lý | Ghi đè server không kiểm |

Và trạng thái scheduler:

| Scheduler state | Ý nghĩa |
|---|---|
| Enqueued | Công việc được đăng ký |
| Running | Worker hiện được hệ thống cho chạy |
| Stopped/Canceled | Worker không còn chạy, có thể cần lịch mới |
| Succeeded/Failed | Tình trạng công việc theo framework, **không nhất thiết là toàn bộ phiếu đều ACK** |

**Số phiếu SYNCED phải tính từ dữ liệu nghiệp vụ/server**, không từ tỷ lệ WorkManager/BGTask completion.

### 8.3. SQL constraint giữ operation ID theo account

```sql
CREATE TABLE outbox_operations (
    operation_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    receipt_id TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_attempt_epoch_ms INTEGER,
    server_revision INTEGER,
    PRIMARY KEY (account_id, operation_id)
);

CREATE INDEX idx_outbox_account_state
ON outbox_operations(account_id, state);
```

Đây là thiết kế giản lược; cần foreign key đến receipts/account, domain operation type, retry/backoff fields và backend contract tương ứng. **Unique constraint local** ngăn trùng operation ID ở cùng account trong DB; nó không chứng minh **server idempotency**. Nếu hai thiết bị tạo IDs ngẫu nhiên trùng hoặc backend cho phép xử lý lặp, cần giải quyết phía server.

### 8.4. Race logout A → login B

Một lỗi rất dễ bị che bởi fresh-install tests:

```mermaid
sequenceDiagram
    actor User
    participant UI as App UI
    participant W as Pending sync worker
    participant DB as Account-scoped DB
    participant API as Backend
    UI->>DB: Create A's receipt R1 + operation O1
    W->>DB: Read A's O1
    W->>W: Suspend for network retry
    User->>UI: Logout A, login B
    UI->>UI: Current session changes to B
    W->>W: Resume old work
    Note over W: Must not use B's global access token
    W->>API: Request only if A session remains explicitly valid
    API-->>W: Authorized ACK or reject
    W->>DB: Update only A's O1 with session/owner verification
```

Đường đúng có thể **cancel/park** worker A khi logout, giữ outbox theo retention, và chỉ tiếp tục sau khi A re-authenticate; hoặc cho phép công việc hoàn tất bằng credential A vẫn hợp lệ nếu product/security policy thực sự cho phép. **Tuyệt đối không tráo credential B**. Backend vẫn phải kiểm token/resource owner chứ không tin trường accountId client gửi.

### 8.5. Kotlin eligibility evaluator (domain thuần)

```kotlin
data class PendingOperation(
    val operationId: String,
    val ownerAccount: String,
    val uploadApproved: Boolean
)

data class AuthSession(
    val accountId: String,
    val sessionGeneration: Long,
    val credentialValid: Boolean
)

enum class SyncBlockReason {
    NO_SESSION, ACCOUNT_MISMATCH, NO_APPROVAL,
    EXPIRED_CREDENTIAL, NO_NETWORK
}

sealed interface SyncEligibility {
    data object Allowed : SyncEligibility
    data class Blocked(val reason: SyncBlockReason) : SyncEligibility
}

fun canSync(
    operation: PendingOperation,
    session: AuthSession?,
    online: Boolean
): SyncEligibility {
    if (session == null) {
        return SyncEligibility.Blocked(SyncBlockReason.NO_SESSION)
    }
    if (session.accountId != operation.ownerAccount) {
        return SyncEligibility.Blocked(SyncBlockReason.ACCOUNT_MISMATCH)
    }
    if (!operation.uploadApproved) {
        return SyncEligibility.Blocked(SyncBlockReason.NO_APPROVAL)
    }
    if (!session.credentialValid) {
        return SyncEligibility.Blocked(SyncBlockReason.EXPIRED_CREDENTIAL)
    }
    if (!online) {
        return SyncEligibility.Blocked(SyncBlockReason.NO_NETWORK)
    }
    return SyncEligibility.Allowed
}
```

Hàm này **không thay auth backend** và chỉ đánh giá snapshot tại một thời điểm. Trước network side effect và trước ghi kết quả ACK vào DB, cần **revalidate account/session generation**, xử lý cancellation, và xác minh server revision. `online=true` không đảm bảo API reachable. Nếu build Kotlin cũ chưa có `data object`, dùng object bình thường theo language version.

### 8.6. Swift domain policy tương đương

```swift
import Foundation

struct PendingOperation: Sendable {
    let id: String
    let ownerAccount: String
    let uploadApproved: Bool
}

struct AuthSession: Sendable {
    let accountId: String
    let sessionGeneration: Int
    let credentialUsable: Bool
}

enum SyncDecision: Equatable {
    case allowed
    case blockedNoSession
    case blockedAccountMismatch
    case blockedNoApproval
    case blockedCredential
    case blockedNetwork
}

func decideSync(
    operation: PendingOperation,
    session: AuthSession?,
    networkAvailable: Bool
) -> SyncDecision {
    guard let session else { return .blockedNoSession }
    guard session.accountId == operation.ownerAccount
    else { return .blockedAccountMismatch }
    guard operation.uploadApproved else { return .blockedNoApproval }
    guard session.credentialUsable else { return .blockedCredential }
    guard networkAvailable else { return .blockedNetwork }
    return .allowed
}
```

Mã Swift chỉ biểu đạt policy; không tự triển khai `BGTaskScheduler`, `URLSession`, token access hay idempotent backend. Khi có `await` giữa kiểm và gửi, session có thể đổi; cần actor/session generation fence và auth checking tại điểm dùng.

### 8.7. Khi tăng version của worker/scheduler

**Android:** lưu ý class name/WorkerFactory, inputData schema, unique work name, network constraints, cancellation và package update. `WorkManager` schedule không bảo đảm thời gian chạy chính xác; worker có thể retry. Test bằng cách **enqueue ở bản cũ rồi cài đè app mới** khi offline.

**iOS:** `BGTaskSchedulerPermittedIdentifiers`, task registration, background transfer session identifier, file-based uploads, app relaunch và expiration handling cần tương thích. `earliestBeginDate` không hứa task sẽ chạy tại giờ cụ thể. Test pending upload do bản cũ tạo rồi app được update và OS trì hoãn/kill.

**Cả hai:** outbox DB/business operation ID là nguồn sự thật, scheduler chỉ là cách cấp cơ hội thực thi. Đừng xóa DB WorkManager/WorkRequest identifiers khi upgrade mà không có reconciliation.

### 8.8. Cho phép user thay đổi permission nhưng giữ phiếu

Giả sử user đã tạo phiếu có ảnh camera trước update, sau đó từ chối camera ở Settings:

- Không mở lại camera khi permission đã bị thu hồi.
- Không tự xóa ảnh/phiếu đã lưu hợp lệ ngoài retention policy.
- Nếu file đã được user duyệt upload, quá trình upload file đó **không nhất thiết cần runtime permission để mở camera**; vẫn cần authorization, consent và network eligibility đúng.
- Nếu user đã xóa phiếu/thu hồi consent cho mục đích xử lý dữ liệu, không dựa vào “file vẫn tồn tại” để upload trái yêu cầu.
- Khi không thể hoàn tất bước cần permission, giữ status rõ và có fallback (manual entry/picker/retry khi user chọn).

OS permission và **business data-use permission** là hai ranh giới khác; kiểm cả hai.

### 8.9. Invariants và metrics nên đo

```text
Before upgrade (frozen local fixture):
  receipts_total
  pending_operations
  distinct_account_operation_ids
  attachments_referenced_and_present
  account_mismatches = 0

After schema migration but before network:
  same receipt IDs and operation IDs
  no unexpected pending-to-synced transitions
  file checksums resolve
  no A->B ownership reassignment

After network and backend reconciliation:
  only ACK-confirmed rows SYNCED
  no duplicate business transactions
  pending errors remain discoverable and retryable
```

Nếu migration và network upload chạy đồng thời, không thể đòi pending count trước/sau giữ nguyên; phải có **transactionally consistent snapshot, event log hoặc test fixture freeze** để đối chiếu hợp lệ.

## 9. Backup, restore, bảo mật dữ liệu và ranh giới quyền riêng tư

### 9.1. Có phải mọi dữ liệu nên đi theo bản update?

| Dữ liệu | In-place update | Reinstall/restore | Quyết định bảo mật |
|---|---|---|---|
| Phiếu PENDING | **Phải bảo toàn theo product contract** | Phụ thuộc backup/server recovery design | Không xóa âm thầm |
| Phiếu SYNCED | Có thể phục hồi từ backend | Có thể tái tải nếu server còn | Theo ownership/retention |
| Access token | Không giả còn hợp lệ | Thường cần re-auth an toàn | Không backup plaintext |
| Camera cache | Không bảo đảm OS giữ cache | Thường không restore | Nếu phiếu cần ảnh, đừng chỉ dựa cache |
| Attachment đã commit cục bộ | Giữ theo contract | Phụ thuộc backup/encryption design | Kiểm checksum và key |
| Permission grants | Đọc lại OS state | Không giả giống máy cũ | Tôn trọng user choices |
| Consent/opt-out state | Giữ hoặc revalidate theo policy | Khôi phục theo policy/account | Không reset thành “đồng ý” |
| Crash/analytics IDs | Scope/retention riêng | Không tự copy cross-device | Privacy minimization |
| Keychain/Android Keystore key | Theo OS/device access rules | Có thể không khôi phục được | Có recovery/fallback |

Một file trong **cache directory** có thể bị OS xóa; không lưu chứng từ duy nhất chỉ ở cache nếu business yêu cầu bản nháp offline phải bền vững.

### 9.2. Restore trên thiết bị khác có thể thành công nửa chừng

Ví dụ:

```text
Backup:
  encrypted DB 100 MB + attachment files

New device restore:
  DB bytes restored
  Old device-only encryption key not available

Naive app result:
  "Corrupt database: delete and start over"

Safer product result:
  preserve encrypted files and metadata securely,
  classify missing key vs corrupt data,
  offer documented server/user-key recovery or re-auth,
  do not promise impossible decryption.
```

**Không có cách an toàn để “đọc lại” khóa không còn tồn tại bằng một mẹo UI.** Nếu thiết kế sản phẩm bắt buộc cross-device recovery cho drafts chưa sync, cần **thiết kế key management/backup từ trước**, theo security/privacy policy; không dựa vào may mắn của thiết bị.

### 9.3. Đừng trộn staging/production backup

Android application IDs và iOS bundle IDs/Team có thể khác giữa flavors, và backend tenants cũng khác. Không cho test restore staging fixture vào production account thật. Dùng:

- Synthetic test accounts và sample documents.
- Keys/keystore riêng môi trường.
- Explicit app ID/Team/version contracts.
- Gated import/restore với owner account xác thực.
- Privacy-safe logs và retention.

Một bản backup có đủ phiếu nhưng các phiếu thuộc **nhầm tenant** không phải restore thành công.

### 9.4. Privacy migration khi thêm field

Khi v15 thêm `photo_source` và `location_accuracy_meters`:

- Với dữ liệu v14 chưa từng thu, giữ `UNKNOWN/NULL`.
- Không dùng migration để thu GPS mới trong background.
- Xác minh Analytics SDK/Crash SDK có thêm data collection qua update không.
- Update Android Data safety/Apple App Privacy/privacy manifest và chính sách retention nếu thực sự có thay đổi data flows.
- Không in raw token, GPS/ảnh/PII trong migration errors.
- Khi user yêu cầu xóa dữ liệu, migration không được phục hồi ảnh từ backup trái retention policy.

**Dữ liệu có thể tồn tại ở DB cũ** không đồng nghĩa được dùng cho mục đích mới sau update. Thẩm định **privacy-purpose**, không chỉ technical ability.

### 9.5. Kiểm phiên bản cũ có dữ liệu từ người dùng khác

Một test đặc biệt:

1. App v5.0 login A, tạo phiếu offline với attachment.
2. Đăng xuất A khi upload vẫn pending; app cache session B hoặc chuyển tài khoản.
3. Update tại chỗ v5.2.
4. Mở v5.2 và đăng nhập B.
5. Kiểm UI, search index, notifications, App Group/share extension, worker queue và API đều **không lộ record A cho B**.
6. Đăng nhập lại A qua flow hợp lệ: dữ liệu A được phục hồi theo retention/security policy mà không tạo duplicate.

Một test chỉ query `SELECT COUNT(*)` tổng DB **không phát hiện** phiếu bị sai account nếu tổng dòng không đổi; cần assert **owner per record/operation**.

## 10. Chiến lược kiểm thử: bao nhiêu đường nâng cấp là đủ?

### 10.1. Các trục cần xét

| Trục | Ví dụ giá trị | Vì sao ảnh hưởng |
|---|---|---|
| Source version | 4.8, 5.0, 5.1 | Different schema/worker/file formats |
| Destination app | 5.2 Release | Test đúng binary dự định phát hành |
| Installation history | Fresh, in-place, restored | Data/key/permission khác |
| OS | Minimum supported, popular, newest target | Permission/background/storage behavior |
| App channel | Direct APK/TestFlight/internal/Store | Signing/receipt/distribution khác |
| Data state | Empty, synced, pending, conflict, missing ACK | Migration & business recovery |
| Account state | Signed out, A, A→B | Ownership/token guards |
| Permissions | Denied, partial, revoked, granted | Feature fallback, OS API access |
| Network/power | Offline, slow, metered, battery restriction | Background retry/timing |
| Storage | Healthy, low disk, bad/partial file | File/DB migration integrity |

Nếu các trục lần lượt có 3×3×3×4×4×5×3×4×4×3 giá trị, đầy đủ Cartesian matrix là rất lớn. Không nên hứa chạy mọi kết hợp. Hãy:

1. **Ưu tiên các paths được hỗ trợ và có adoption thực**, ví dụ v4.8→v5.2 với database schema cũ nhất.
2. **Bao phủ hard invariants** bằng các test có fault injection: lost ACK, account switch, crash, storage full.
3. Dùng pairwise/risk-based matrix cho phần kết hợp còn lại.
4. Tách tests thuần domain, DB migration, OS instrumented và Store-channel device validation.
5. Công bố **coverage, not-covered risks và owner**, không chỉ số test pass.

### 10.2. Ma trận theo tầng

| Tầng | Test tiêu biểu | Cái chưa chứng minh |
|---|---|---|
| Unit/domain | Map old receipt→new, account matching, retry policy | OS thật giữ app data |
| Database migration | Room/SQLite/Core Data v12/14→v15, rows/constraints | Signing, store channel, Keychain |
| Integration | Backend idempotency, ACK loss, API version | Battery/OS scheduling |
| Simulator/emulator | Fresh/in-place UI and permission flows | Full device/store/security semantics |
| Physical device | In-place update, low storage, lock state, background limitations | Mọi kiểu máy trên thị trường |
| Play/TestFlight/internal track | Phân phối, signing, version identity, phased update | Complete production review, mọi cohort |
| Small production cohort | Crash, pending age, data leak signals | Tất cả users đã cập nhật an toàn |

### 10.3. Test choreography cho in-place update

Một kịch bản Android/iOS đầy đủ:

```text
Prepare:
  source old app build with valid upgrade identity
  synthetic account A, account B
  synthetic backend with idempotency controls
  device OS/build/permissions known

Old version:
  install v5.0 as a clean old baseline
  login A; save 20 local records
  6 SYNCED, 14 PENDING including 3 lost-ACK cases
  stage two attachments and set camera denied
  enqueue pending background work

Upgrade:
  do NOT uninstall or clear app data
  update using intended app identity/channel to v5.2
  may kill/restart process as the installer normally does

Verify before reconnecting:
  installed version changed
  same IDs/owners/observed timestamps
  schema v15 and integrity PASS
  same PENDING count and file digests
  no credential cross-account mixing
  camera denied has safe UI fallback

Reconnect:
  retry same operation IDs
  expect server reconciliation, not duplicate commits
  verify states only move SYNCED after authenticated ACK

After:
  optional app/OS restart
  repeat reopen and network flip; no second duplicate
  collect redacted evidence and release decision
```

Số fixture ở đây chỉ là **ví dụ test**. Khi dùng một test account thật trong hệ thống được cấp phép, tránh ghi raw token/GPS/ảnh nhân viên vào artifact/report.

### 10.4. Thử cài mới không được bỏ

Cài mới vẫn quan trọng vì có thể:

- Schema v15 được tạo từ đầu khác schema v14→v15 do thiếu index/default.
- App config lấy nhầm staging endpoint hoặc default encryption.
- Onboarding/request permissions sai thời điểm.
- Setup App Groups/shared files không tạo đúng thư mục.
- New user có empty outbox và không nên tạo worker vô hạn.

**Một invariant quan trọng:** với cùng model version, **schema của fresh install và schema sau migration phải tương đương** theo framework validation (bảng, indexes, constraints, nullability, feature contracts), trong khi dữ liệu/payload là khác nhau. Test cả **fresh create và migrated DB**, không chỉ một.

### 10.5. Permission test sau app/OS update

Ví dụ:

| Case | Trạng thái cũ | Expected sau update |
|---|---|---|
| Camera denied | User từ chối trong v5.0 | Không crash, không request vô hạn |
| Android location approximate | User chỉ cho coarse | Không báo precise location |
| Photos library limited | Chỉ một tập ảnh | Chỉ truy cập ảnh được chọn |
| Notifications disabled | User đã tắt alerts | Vẫn thấy pending trong app |
| iOS reduced accuracy | User chọn reduced | Business fallback trung thực |
| OS update before app | Permissions/FGS/background rules thay | Đọc state thực, không tin cache |

Các trạng thái này **không được suy từ trạng thái local lưu v5.0**; phải query hệ điều hành ở điểm cần dùng.

### 10.6. UI test cần tránh kết luận giả từ thời gian chạy nền

Android WorkManager/JobScheduler và iOS BGTaskScheduler/background URLSession không hứa hoàn tất tại một giây xác định cho mọi trạng thái. Vì vậy:

- Unit test fake clock cho backoff/scheduling policy.
- Integration test gọi thẳng worker/service handler với fake network/DB.
- Device test xác minh OS behavior và recovery khi app được cho chạy.
- Operational tests đo **pending-age distribution** và rate theo OS/network cohort.
- Khi job chưa được OS chạy, **pending phải vẫn bền vững**, UI trung thực, foreground retry hợp lệ.

Không viết assertion “tại T+30s phải SYNCED” nếu OS không cung cấp contract đó.

### 10.7. Fault injection có giá trị hơn hàng trăm happy paths

| Fault point | Expected |
|---|---|
| Kill process sau DB local commit, trước enqueue | App mới reconcile and reschedule |
| Backend commit xong, ACK mất | Retry same ID, no duplicate |
| Network mất giữa file upload | File còn, pending/retry safe |
| Disk full giữa file migration | Không mất file nguồn, có recovery |
| Android Worker class đổi sau update | Compatibility/reenqueue, outbox preserved |
| iOS BGTask identifier đổi | Recover pending data, resubmit if eligible |
| User A logout khi callback của A đang chờ | Không ghi UI/DB B |
| Keychain/Keystore key không có sau restore | Error rõ, không xóa ciphertext |
| Permission bị revoke khi app background | Release sensor và fallback |
| OS hoãn background job | Không mất dữ liệu hoặc false SYNCED |

### 10.8. Bằng chứng cần gắn với đúng candidate

Không ghi “v5.2 PASS” nếu QA test một APK/IPA khác bản được phát hành. Ghi:

```json
{
  "releaseCandidateId": "RC-EXAMPLE-052",
  "sourceCommit": "SHA_COMMIT_EXAMPLE",
  "android": {
    "applicationId": "com.example.warehouse",
    "versionCode": 520,
    "artifactSha256": "SHA256_AAB_EXAMPLE"
  },
  "ios": {
    "bundleId": "com.example.warehouse",
    "build": "520",
    "ipaSha256": "SHA256_IPA_EXAMPLE"
  },
  "upgradeSources": ["4.8", "5.0", "5.1"],
  "testReportIds": ["schema", "device", "account", "background"],
  "policyVersion": "upgrade-policy-v3",
  "privacyApproved": false
}
```

Đây là **JSON ví dụ với placeholders**, không chứng minh candidate thực đã PASS. Thuộc tính `privacyApproved=false` là cố ý để minh họa **không thể publish** nếu approval quan trọng chưa có. Một record phải được lấy từ nguồn có integrity/authorization; không tin file do PR tự tạo.

## 11. CI/CD và điều kiện phát hành cho fresh/update/data migration

### 11.1. Release pipeline theo bốn cổng

```mermaid
flowchart TD
    SOURCE["Protected source commit + versioned old-build fixtures"] --> BUILD["Build signed candidate with pinned toolchain"]
    BUILD --> FRESH["Gate A: fresh install + fresh schema"]
    BUILD --> UPGRADE["Gate B: old→new in-place update + migration"]
    BUILD --> SECURITY["Gate C: account/permissions/privacy/signing"]
    FRESH --> JOIN{"All required evidence PASS?"}
    UPGRADE --> JOIN
    SECURITY --> JOIN
    JOIN -->|"FAIL or UNKNOWN"| STOP["Hold candidate: no production publish"]
    JOIN -->|"PASS"| APPROVE["Authorize exact final artifact hash/channel"]
    APPROVE --> TRACK["Test track / TestFlight / initial rollout"]
    TRACK --> MON["Monitor crash, migration, outbox and privacy by cohort"]
    MON --> DECIDE{"Expand criteria met?"}
    DECIDE -->|"No"| HALT["Pause, mitigate, hotfix; do not delete local data"]
    DECIDE -->|"Yes"| MORE["Expand rollout under scoped approval"]
```

Các cổng không có nghĩa phải chạy lần lượt; có thể chạy song song trên hạ tầng độc lập. Điều bắt buộc là **đúng candidate và đủ evidence** trước khi phê duyệt, cùng quyền publish phù hợp kênh.

### 11.2. Release gates theo loại lỗi

| Gate | PASS khi | FAIL/UNKNOWN nếu |
|---|---|---|
| **Identity/signing** | App cài đè được bằng đường kênh thật/được phê duyệt | Package/Bundle ID, Team, signing lineage sai |
| **Fresh install** | Schema new, onboarding/permissions đúng | DB mặc định không có index hoặc app crash |
| **In-place update** | Old→new cài đè, dữ liệu không mất | QA uninstall, signing mismatch |
| **Migration integrity** | Row IDs, owner, outbox/file references đúng | Row loss, silent delete, DB broken |
| **Lost ACK/idempotency** | Retry không tạo duplicates | Tạo operation ID mới |
| **Auth/account** | Không A→B data leak | Token B dùng để gửi phiếu A |
| **Privacy/permissions** | SDK data flow, runtime grant và disclosures đúng | GPS/token trái policy hoặc missing review |
| **OS/background** | Scheduler/foreground recovery an toàn | Crash, mất queue, false SYNCED |
| **Candidate provenance** | Tested hash/source/toolchain khớp publish artifact | Uploaded file khác candidate |
| **Release approval** | Scoped owner đã duyệt hash/channel | Thiếu evidence/reviewer không có quyền |

**Bất kỳ hard gate UNKNOWN phải được xem là chưa đủ điều kiện phát hành**; không tự chuyển sang PASS vì CI hỏng parser hoặc thiếu thiết bị thử.

### 11.3. Tách quyền của PR job khỏi release signing

Job chạy source từ PR có thể thực thi Gradle/Xcode scripts và third-party plugins. Nó cần **read-only/sandbox test access**, không cần:

- Android production upload key/keystore hoặc Play publisher credentials.
- Apple private signing certificates/.p12, provisioning portal access hoặc App Store Connect API key.
- Production account tokens, DB, raw telemetry.
- Quyền sửa branch/environment protections.
- Artifact alias production có thể overwrite.

**Sign/export/publish job** chỉ nhận reviewed commit/candidate đã kiểm provenance, chạy trên restricted/ephemeral runner và có protected approval; không copy “success=true” từ file unsigned của PR rồi cấp secrets.

### 11.4. CI skeleton minh họa, cố ý không publish

```yaml
name: Android and iOS upgrade gate (illustrative skeleton)

on:
  workflow_dispatch:
    inputs:
      candidate_id:
        description: Immutable candidate under review
        required: true
        type: string

permissions:
  contents: read

jobs:
  upgrade-tests:
    # Runner/toolchain/test commands must be configured for this project.
    runs-on: ubuntu-latest
    steps:
      - name: Guard until trusted candidate resolver is implemented
        run: |
          echo "Verify candidate source, old fixture, migrations and tests"
          exit 1

  production-publish:
    needs: upgrade-tests
    environment: production
    runs-on: ubuntu-latest
    steps:
      - name: Guard until final hash and approval are verified
        run: |
          echo "Verify exact approved artifact and publish permission"
          exit 1
```

**`exit 1` là cố ý:** mẫu chưa nối hệ thống test/publisher nên **không thể publish khi copy nguyên**. Production environment phải được cấu hình reviewers/protected refs trên CI host, không chỉ viết tên trong YAML. Với iOS, native build/test/archive thường cần macOS/Xcode; skeleton `ubuntu-latest` không chạy lệnh iOS. Phiên bản runner/actions/phương pháp OIDC/signing phải kiểm theo nhà cung cấp hiện tại.

### 11.5. Quản lý old-build fixtures

Để test v4.8→5.2, đội cần **binary v4.8 thật với ký phù hợp**, schema snapshots và synthetic test data. Có thể lưu:

- Immutable old APK/Simulator app/IPA test artifacts theo privacy policy và signing scope.
- Exported Room schema JSON/migration tests, Core Data model versions.
- Synthetic fixture generator của old version (không chạy code không tin cậy với production secrets).
- Test scenario manifest: version, OS, account, permissions, network.
- Content checksums và provenance cho old/new builds.

Không để old APK/IPA trong public repository nếu licensing, signing, privacy hoặc security policy cấm; dùng restricted artifact storage. Đừng dùng fixture tự chế bởi bản mới rồi gọi đó là old DB nếu chưa đối chiếu với schema và code phiên bản cũ.

### 11.6. Không để test-upgrade phá release artifact

Một số kiểm thử cài lại app trên test device hoặc ký bản dành cho Simulator; artifacts này có thể khác **final production AAB/IPA**. Release record cần ánh xạ:

1. Commit/dependencies/toolchain nguồn.
2. Build variants/packages cho testing với xác định khác biệt được chấp nhận.
3. Final signed artifact identity, hash và signing method.
4. Những tests **trực tiếp trên final/package kênh thực**, đặc biệt update continuity.
5. Approval scopes theo artifact/channel và rollout stage.

Nếu final binary re-signed/export khác approved hash, cần **kiểm lại transformation và approval subject**. Không dùng tên `latest-release.ipa` làm nguồn sự thật.

## 12. Ma trận 100 mục tiêu kiểm thử cài mới, cập nhật và dữ liệu cũ

Các mã `INSTALL-001` đến `INSTALL-100` là **mục tiêu kiểm thử/kiểm toán**, không có nghĩa phải chạy 100 UI tests trên mỗi PR. Nhiều mục là unit/integration tests, manifest/signing audit, migration/device tests hoặc release governance. Mỗi mục cần ghi **old app/build, destination artifact, OS, signing/channel, data fixture, account, expected oracle và evidence**. Khi một mục không áp dụng, ghi **N/A kèm lý do** thay vì im lặng bỏ.

### 12.1. Fresh install và default state

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-001 | Cài mới v5.2 trên máy sạch | App mở, schema mới được tạo |
| INSTALL-002 | Fresh DB version 15 | Tables, indexes, constraints đúng |
| INSTALL-003 | Không có user/session | Không tự upload hoặc lộ dữ liệu |
| INSTALL-004 | Default outbox trống | Không tạo infinite worker loop |
| INSTALL-005 | App chưa xin camera | Không mở camera/permission prompt vô cớ |
| INSTALL-006 | Notification permission denied | In-app status vẫn hoạt động |
| INSTALL-007 | Fresh install offline | Có thể tạo và lưu phiếu local |
| INSTALL-008 | Fresh install low storage | Error rõ, không false save |
| INSTALL-009 | Fresh app data encryption setup | Key/sandbox policy đúng |
| INSTALL-010 | Cấu hình production endpoint | Không vô tình trỏ staging |

### 12.2. Android package, signing và kênh phân phối

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-011 | Old/new applicationId khác | Không coi là in-place update |
| INSTALL-012 | Old release-sign vs new debug-sign | Signature continuity gate chặn |
| INSTALL-013 | Old/new versionCode không tăng phù hợp | Update/store policy gate chặn |
| INSTALL-014 | `versionName` giống nhau nhưng versionCode mới | Kiểm bằng code/build, không bằng tên |
| INSTALL-015 | Installed APK do Play signing | Kiểm đúng installed signing identity |
| INSTALL-016 | Nhầm upload key với app signing key | Nhận diện đúng contract |
| INSTALL-017 | AAB mới không hỗ trợ min OS của một cohort | Compatibility gate/report |
| INSTALL-018 | ABI/device variant khác | Kiểm đúng target artifact/install |
| INSTALL-019 | Update bằng `adb install -r` | Không uninstall/clear data trước |
| INSTALL-020 | Merged manifest Release thêm quyền | Permission/privacy audit |

### 12.3. iOS bundle/signing và TestFlight/App Store

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-021 | Bundle ID khác app đã cài | Không tuyên bố update path PASS |
| INSTALL-022 | Apple Team/profile sai kênh | Signing/export gate chặn |
| INSTALL-023 | App đúng nhưng Share Extension sai profile | Reject archive/candidate |
| INSTALL-024 | App Group entitlement thay | Staged files và quyền truy cập được kiểm |
| INSTALL-025 | CFBundleVersion invalid/duplicate theo channel | Distribution gate fail |
| INSTALL-026 | Simulator app thay cho device IPA test | Không suy Store signing PASS |
| INSTALL-027 | TestFlight build cập nhật từ build cũ | Dữ liệu/receipt/channel expectations rõ |
| INSTALL-028 | App Store build update từ bản đã cài | Cùng identity, in-place data verified |
| INSTALL-029 | dSYM sai UUID | Crash symbolication evidence fail |
| INSTALL-030 | Export/sign đổi IPA bytes | Final digest/approval revalidate |

### 12.4. Database/schema migration

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-031 | 14→15 trên Room/SQLite test DB | Schema đúng, records còn nguyên |
| INSTALL-032 | 12→13→14→15 từ app 4.8 | Full migration graph PASS |
| INSTALL-033 | Fresh schema15 vs upgraded schema15 | Structural contract equivalent |
| INSTALL-034 | Add non-null column không default phù hợp | Migration bị chặn/sửa |
| INSTALL-035 | Bản cũ thiếu `photo_source` | Backfill UNKNOWN, không suy Camera |
| INSTALL-036 | Bản cũ không có accuracy | NULL, không giả 0m/precise |
| INSTALL-037 | Process kill giữa SQL transaction | Rollback/recover atomic |
| INSTALL-038 | Missing migration path | Block, không destructive fallback |
| INSTALL-039 | Foreign key/index mất sau migration | Integrity gate FAIL |
| INSTALL-040 | DB v15 rồi reopen app nhiều lần | Không chạy lại migration phá data |

### 12.5. Files, backup và crypto keys

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-041 | Relative attachment keys sau update | Resolve đúng container |
| INSTALL-042 | File nguồn tồn tại nhưng dest chưa copy | Journal resume, no loss |
| INSTALL-043 | Copy file bị crash trước rename | Cleanup/recovery safe |
| INSTALL-044 | File đích checksum mismatch | Không mark completed |
| INSTALL-045 | Old cache file bị OS dọn | Safe missing-file path |
| INSTALL-046 | Android restore không có old Keystore key | Error/recovery, không xóa ciphertext |
| INSTALL-047 | iOS Keychain access group thay | Reauth/recovery đúng, không giả |
| INSTALL-048 | Backup chứa token/PII ngoài policy | Security gate FAIL |
| INSTALL-049 | App Group extension staging có file v1 | Parser/owner/schema migration |
| INSTALL-050 | Disk gần đầy khi migration | Preserve source, explicit retry |

### 12.6. Outbox/idempotency/server ACK

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-051 | Phiếu PENDING trước update | Vẫn PENDING trước ACK |
| INSTALL-052 | Server đã commit nhưng ACK mất | Retry same ID, no duplicate |
| INSTALL-053 | Operation ID bị tạo lại | Test phát hiện duplicate risk |
| INSTALL-054 | IN_FLIGHT khi update | Reconcile/retry safely |
| INSTALL-055 | Server 503/offline | Durable retry, backoff |
| INSTALL-056 | Server 401/token revoke | Không retry mù; auth BLOCKED |
| INSTALL-057 | Conflict server revision | Không ghi đè trái policy |
| INSTALL-058 | Worker class/identifier đổi | Compatibility or reschedule |
| INSTALL-059 | Backend ACK về trễ | Atomic state/revision update |
| INSTALL-060 | Scheduler success nhưng không ACK | Business record chưa SYNCED |

### 12.7. Accounts, permissions và privacy

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-061 | A logout, B login trong upload A | Không dùng token B |
| INSTALL-062 | DB migration đổi owner key | Không A→B mixing |
| INSTALL-063 | Extension stage file của A, host login B | Authorization gate |
| INSTALL-064 | Camera denied sau app update | Fallback/no sensor access |
| INSTALL-065 | Android approximate location | Không claim precise |
| INSTALL-066 | iOS Photos limited | Only selected photo access |
| INSTALL-067 | Notifications disabled | Pending status in-app |
| INSTALL-068 | SDK update gửi GPS không được duyệt | Privacy hard block |
| INSTALL-069 | Consent opt-out reset khi migrate | Preserve/revalidate, block default opt-in |
| INSTALL-070 | Old record thiếu privacy metadata | Unknown/default per policy |

### 12.8. OS/background/device conditions

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-071 | OS updated before app | Platform compatibility tested |
| INSTALL-072 | App updated before OS | Separate path and evidence |
| INSTALL-073 | Android WorkManager deferral | Pending persists |
| INSTALL-074 | iOS BGTask not called at T+15m | No false failure of exact timing |
| INSTALL-075 | Battery saver/restricted network | Business pending remains safe |
| INSTALL-076 | iOS background URLSession file transfer | Completion/reconcile on relaunch |
| INSTALL-077 | User force-stops app | No assumption of immediate worker |
| INSTALL-078 | Device reboots after migration | DB and outbox reopen safely |
| INSTALL-079 | Locked device limits file/key access | Safe retry, no weaker protection |
| INSTALL-080 | Large device DB/low RAM | No OOM/main-thread freeze |

### 12.9. CI/build/release provenance

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-081 | PR job có production signing key | Trust boundary FAIL |
| INSTALL-082 | Old build fixture không đúng schema thực | Test fixture invalid |
| INSTALL-083 | Test APK hash khác published AAB lineage | Explicit mapping/verification |
| INSTALL-084 | Test IPA hash khác production final IPA | Verify transformation/final subject |
| INSTALL-085 | Test report không có old/new version | Evidence incomplete |
| INSTALL-086 | Required upgrade tests bị skip | Release gate FAIL |
| INSTALL-087 | Migration parser/test helper error | UNKNOWN, not PASS |
| INSTALL-088 | Candidate source commit khác test commit | Provenance mismatch |
| INSTALL-089 | Release approval chỉ gắn branch name | Require hash/channel scope |
| INSTALL-090 | Store upload success nhưng review chưa xong | Distinct status, no false released |

### 12.10. Rollout, support và incident response

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| INSTALL-091 | Canary thiếu old-version heavy users | Record coverage gap |
| INSTALL-092 | Migration failure rate tăng | Hold rollout, investigate cohorts |
| INSTALL-093 | Pending-age p95 tăng | Separate scheduler vs server |
| INSTALL-094 | Có một confirmed lost pending receipt | Data integrity hard blocker |
| INSTALL-095 | Có một confirmed cross-account leak | Security incident/block |
| INSTALL-096 | Hotfix chưa test bad version→hotfix | Release gate incomplete |
| INSTALL-097 | Pause rollout nhưng máy đã update | Feature mitigation/hotfix plan |
| INSTALL-098 | User uninstall để rollback gây mất draft | Unsafe response prohibited |
| INSTALL-099 | Lỗi mới do DB encryption key không có | Secure recovery and ownership |
| INSTALL-100 | Đóng đợt nâng cấp | Evidence, data outcomes, approval, incident owner recorded |

### 12.11. Chọn test cho mỗi giai đoạn

- **PR:** unit mapping, migration schema tests, permission/account eligibility, static signing/app ID and privacy checks.
- **Merge/nightly:** legacy DB snapshots, backend lost ACK tests, old worker compatibility, OS/device matrix.
- **Pre-release:** full in-place upgrade bằng bản cũ ký hợp lệ, restore/keychain, low-storage/fault injection, candidate provenance.
- **Store internal/TestFlight:** test kênh/identity/phân phối thực, extension + device behavior.
- **Canary:** theo dõi migration failure, outbox pending age, duplicate records, crash, permissions/privacy và phê duyệt mở rộng.

Một checklist có 100 IDs không có nghĩa đã test 100 tổ hợp; **phải lưu bằng chứng từng case**, và ghi UNKNOWN khi hạ tầng không thực hiện được test bắt buộc.

## 13. Thực hành: sáu nhánh độc lập về cài đặt và nâng cấp dữ liệu

### 13.1. Quy ước chung

Các nhánh **A–F độc lập**, không cộng dữ liệu, số phiếu, số thiết bị, artifacts, thời gian hoặc quyền của nhánh này vào nhánh khác. Các chính sách/ngưỡng kiểm thử đều **giả định nội bộ của ứng dụng Kho Di Động**, không phải yêu cầu định lượng mặc định của Android/Apple. Với số lượng:

```text
Test pass rate (%) = passed / required-or-executed tests × 100
Coverage (%) = tested distinct combinations / full defined combinations × 100
Migration integrity rate (%) = valid-or-expected items / total items × 100
Upgrade eligible rate (%) = eligible candidates / reviewed candidates × 100
Parallel critical path = shared stages + max(lanes) + trailing stages
Percentage-point increase = new percent - old percent
Relative multiplier = new rate / old rate
```

**Mọi tỷ lệ cần ghi mẫu số.** Trong hard gate, một trường hợp data loss hoặc account mix có thể khiến release FAIL dù tổng tỷ lệ đẹp.

### 13.2. Nhánh A — Bao nhiêu trường hợp nâng cấp đã được chạy?

Một nhóm thiết kế matrix theo **ba trục**:

- **4 installation paths:** fresh install, in-place update từ 4.8, in-place update từ 5.0, restore sang thiết bị khác.
- **3 OS profiles:** Android phiên bản thấp trong phạm vi hỗ trợ, Android mới hơn, iOS được hỗ trợ (không suy signing artifact giống nhau).
- **4 data states:** empty, fully synced, offline PENDING, conflict/lost-ACK.

Đây là **ma trận học thuật**; một số tổ hợp trên thực tế có thể không applicable cho một artifact, nhưng trong đề bài nhóm giả định **cả 4×3×4 tổ hợp đều nằm trong phạm vi được định nghĩa** và có harness riêng theo OS. Nhóm chọn **10 trường hợp high-risk khác nhau** và **8 trường hợp bổ sung không trùng**. Trong 18 case đã chạy: **16 PASS, 2 FAIL**. Hai failures:

1. Bản cũ có phiếu PENDING, update lên 5.2 bị xóa outbox khi mở DB.
2. App Group file của A bị nhập vào phiếu của B sau khi B login trên iOS.

Câu hỏi:

1. Full Cartesian matrix có bao nhiêu tổ hợp?
2. Số tested combinations duy nhất là bao nhiêu?
3. Coverage by combination count là bao nhiêu %?
4. Pass rate trên cases đã chạy là bao nhiêu %?
5. Với release policy **zero data-loss/cross-account leaks**, gate PASS hay FAIL?
6. Nêu hai test bắt lỗi theo **cài đè không uninstall**, có expected data state rõ.
7. Vì sao không thể suy các untested combinations đều đạt?

### 13.3. Nhánh B — Android: 6 gói cài đè có điều kiện gì?

Trên một Android test device có:

```text
Installed app:
    applicationId = com.example.warehouse
    versionCode = 510
    device API level = 28
    signing certificate = S1
    channel = direct test APK (not Google Play)

Policy for this exercise:
    in-place upgrade only if package same,
    versionCode greater,
    device OS meets minSdk,
    signing certificate/lineage accepted by platform.
```

Sáu **candidate test APK** độc lập:

| Candidate | applicationId | versionCode / minSdk | Signing evidence |
|---|---|---|---|
| B1 | Same | 520 / 26 | S1 verified, accepted |
| B2 | Same | **509** / 26 | S1 verified |
| B3 | **com.example.warehouse.demo** | 520 / 26 | S1 verified |
| B4 | Same | 520 / 26 | S2 verified **không có lineage được OS chấp nhận** |
| B5 | Same | 520 / **29** | S1 verified |
| B6 | Same | 520 / 26 | S3, **chưa có bằng chứng lineage/acceptance** |

Giả định mọi thông số khác hợp lệ và không có dữ liệu Store Play App Signing trong kịch bản này.

Câu hỏi:

1. Phân loại từng candidate **ELIGIBLE / REJECT / UNKNOWN**.
2. Có bao nhiêu ELIGIBLE, REJECT, UNKNOWN?
3. Tỷ lệ eligible trên **6 candidates**?
4. Nếu B3 cài mới được như ứng dụng riêng, đó có chứng minh nó update đúng app cũ không?
5. Với B6, hành động kiểm nào giải quyết UNKNOWN mà **không xóa app cũ**?
6. Nếu app được cài từ Google Play thay vì direct test APK, việc so S1 với upload key có đủ không?
7. Vì sao `versionName=5.2` không giải quyết lỗi B2?

### 13.4. Nhánh C — Outbox mất ACK khi app đang nâng cấp

Trước update, account A có đúng **60 phiếu local**:

- **15 SYNCED** đã có server ACK và được local mark SYNCED.
- **45 PENDING**.
- Trong 45 PENDING có **7 operation IDs đã được backend commit, nhưng ACK mất**, và **38 chưa được commit**.
- Mỗi phiếu có **unique stable operation ID**, backend idempotent theo account+operation ID.

Khi v5.2 được cài đè, database migration giữ toàn bộ IDs và retry **45 PENDING**, với giả định network/backend trả kết quả thành công cho cả 45. Một implementation lỗi thay **ID mới cho đúng 7 phiếu mất ACK** và giữ ID cũ cho 38 phiếu còn lại, backend sẽ xem các ID mới là nghiệp vụ mới; không có hệ phát hiện duplicate khác.

Câu hỏi:

1. Local trước update có số SYNCED/PENDING/tổng?
2. Khi retry **đúng**, có bao nhiêu new backend commits và bao nhiêu “already processed” replies?
3. Sau ACK đúng, local có bao nhiêu SYNCED/PENDING?
4. Backend có bao nhiêu unique logical records sau retry đúng?
5. Với implementation sai thay 7 IDs, backend tạo bao nhiêu records tổng và bao nhiêu duplicates?
6. Vì sao Worker/BGTask success không thay thế ACK?
7. Nêu tests cần cho process kill, account switch và versioned worker compatibility.

### 13.5. Nhánh D — File migration: thành công 97,2% có đạt không?

Một bản update cần đối chiếu đúng **1.250 attachment references** của account test:

- **1.175** references có file nguồn, checksum hợp lệ và đã copy/move thành công.
- **40** references có tombstone **đã được user xóa hợp lệ trước update** và phải được giữ đúng trạng thái deleted, không khôi phục file.
- **35** references đáng lẽ có file nhưng **không tìm thấy file nguồn**; chưa có backup/server recovery nào trong dữ kiện.

Tất cả 1.175 files valid được xử lý theo batches **tối đa 100 files mỗi batch**, không có file thất bại trong nhóm valid. Chính sách release giả định: **không được có unexpected missing attachment** đối với phiếu chưa được người dùng xóa, và không được khôi phục file đã xóa.

Câu hỏi:

1. Có bao nhiêu references được xử lý/đối chiếu như kỳ vọng, bao nhiêu lỗi?
2. Integrity success rate trên **1.250 references**?
3. Số batches cần để xử lý 1.175 files với size tối đa 100?
4. Batch cuối có bao nhiêu files?
5. Gate PASS hay FAIL? Vì sao 97,2% không đủ?
6. Có nên tạo lại 40 file user đã xóa từ backup cũ không?
7. Nếu thiếu source file, recovery flow nên làm gì thay vì xóa record?

### 13.6. Nhánh E — Đường găng của pipeline fresh+upgrade tests

Một candidate có các giai đoạn (tất cả thời gian là số **giả định**):

```text
Shared preflight / prepare old fixtures:   4 min

Three independent lanes:
    Android fresh and upgrade tests:       18 min
    iOS fresh and upgrade tests:           26 min
    Backend migration/idempotency tests:   12 min

After all lanes pass, sequential:
    Artifact/provenance verification:        5 min
    Release approval:                       7 min
    Restricted signing/export:              9 min
    Store test-track upload confirmation:   3 min
```

Giả định có ba runners độc lập để chạy lanes song song, không có queue/transfer overhead; nếu chỉ một runner, ba lanes chạy tuần tự. Một tối ưu cải thiện **iOS lane từ 26 còn 14 phút**, mọi giai đoạn khác giữ nguyên.

Câu hỏi:

1. Wall-clock baseline nếu lanes chạy song song?
2. Wall-clock nếu lanes chạy tuần tự?
3. Parallel tiết kiệm bao nhiêu phút và % so tuần tự?
4. Critical lane ban đầu là lane nào?
5. Sau khi iOS còn 14 phút, wall-clock parallel mới và critical lane?
6. Tối ưu iOS tiết kiệm bao nhiêu phút so baseline parallel?
7. Nếu backend idempotency test FAIL, có thể chạy signing/upload để giữ lịch không?
8. Vì sao việc bỏ release approval không đơn thuần là tối ưu thời gian?

### 13.7. Nhánh F — Canary update và một hard blocker

Có **60.000 thiết bị đủ điều kiện cập nhật**. Nhóm phát hành canary **2%** theo approved release, và muốn mở lên **10%** khi đạt gates. Để so sánh, nhóm đo:

| Cohort | Sessions quan sát | Sessions có lỗi đồng bộ |
|---|---:|---:|
| Baseline app trước update, matched sample | 10.000 | 25 |
| Canary app mới | 1.400 | 28 |

Policy giả định:

- **PAUSE** nếu canary sync-failure session rate **lớn hơn 1%**.
- **PAUSE ngay** nếu có **một confirmed lost pending receipt** sau migration.
- Chỉ expand lên 10% với **approval mới cho scope 10%**.

Trong canary, đội xác nhận **một phiếu PENDING bị xóa trái ý định** sau migration; chưa có approval mở rộng.

Câu hỏi:

1. Canary 2% và target 10% tương ứng bao nhiêu devices?
2. Baseline failure rate, canary failure rate?
3. Absolute percentage-point increase và relative multiplier?
4. Có được mở lên 10% không theo từng gate?
5. Vì sao so raw 28 với 25 không phản ánh chất lượng giữa hai cohort?
6. Pause rollout có khôi phục phiếu đã mất hoặc hạ app đã cài không?
7. Những biện pháp mitigation/hotfix/data recovery nào cần cân nhắc?

### 13.8. Sản phẩm học viên cần nộp

1. Bảng **in-place upgrade identity** cho Android package/version/signing và iOS Bundle ID/Team/embedded extensions.
2. **Migration plan từ các schema cũ được hỗ trợ** và fresh schema equivalence.
3. Một **Android Room/SQLite migration test** có pending rows, một **Swift/Core Data/SQLite file/data migration plan**.
4. Một **outbox ACK-loss scenario** có stable operation ID và backend check.
5. Một **file/Keychain/Keystore/restore matrix** có privacy ownership.
6. Một **release gate plan** gắn candidate hash, test evidence, approval và rollout.
7. Đáp án **A–F** riêng biệt với công thức, đơn vị và mẫu số.
8. Ít nhất **4 pure unit cases, 4 DB/integration cases, 6 device/store upgrade checks và 3 release/privacy governance checks** từ `INSTALL-001`..`INSTALL-100`.

## 14. Đáp án và cách tự đối chiếu

### 14.1. Nhánh A — 48 tổ hợp, kiểm 18, có 2 hard failures

```text
Full matrix = 4 installation paths × 3 OS profiles × 4 data states
            = 48 combinations.

Selected distinct cases = 10 high risk + 8 sampled = 18.

Coverage by combination count
    = 18 / 48 × 100 = 37.50%.

Executed test results = 16 PASS + 2 FAIL = 18.
Pass rate on executed = 16 / 18 × 100 ≈ 88.89%.
```

**Release gate = FAIL**, mặc dù 88,89% cases được chạy PASS, vì có:

1. **Outbox data loss**: phiếu PENDING biến mất khi mở database v15.
2. **Cross-account data leak**: App Group file của A nhập vào phiếu B.

Test nên:

- Tạo **old app thực** với pending outbox, tính row counts/operation IDs và file checksums, **cài đè** new app không uninstall, kiểm DB/schema/account state trước network. Inject crash hoặc unsupported schema để tìm root cause.
- Trên iOS tạo Share Extension staged file thuộc A, logout A rồi login B, update app, gọi host import. Assert file không được tự ghi vào DB B; kiểm owner/session generation và server authorization. Không dùng production PII.

37,5% chỉ là **phần matrix combination được thử**, không phải 37,5% rủi ro đã được kiểm. Tỷ lệ 16/18 pass **không suy** những cases còn lại pass.

### 14.2. Nhánh B — Chỉ B1 eligible; B6 UNKNOWN

| Candidate | Kết luận | Giải thích |
|---|---|---|
| **B1** | **ELIGIBLE** | Same applicationId, accepted signer S1, 520 > 510, minSdk 26 ≤ API 28 |
| **B2** | **REJECT** | versionCode 509 thấp hơn installed 510 |
| **B3** | **REJECT** | applicationId khác, tạo package riêng nếu install mới |
| **B4** | **REJECT** | S2 không có lineage/signature continuity được OS chấp nhận |
| **B5** | **REJECT** | Device API 28 thấp hơn minSdk 29 |
| **B6** | **UNKNOWN/BLOCKED** | Chưa xác minh S3 có compatible signing lineage hay không |

```text
Eligible = 1
Rejected = 4
Unknown/blocked = 1
Total = 6

Eligible rate = 1 / 6 × 100 ≈ 16.67%.
```

B3 có thể cài được như một app riêng (nếu OS cho phép) nhưng **không cập nhật data sandbox của package cũ**. Với B6, cần kiểm **installed and candidate certificates/rotation lineage** bằng công cụ/cách kiểm của platform, test update trên thiết bị API 28 khi có quyền; không uninstall app cũ vì sẽ phá bài kiểm continuity.

Đề này là **direct APK**, không phải Google Play. Nếu dùng Play App Signing, **upload key và app signing key có vai trò khác**; phải kiểm identity thực của APK đến thiết bị/Play distribution contract, không chỉ so S1 với upload key. `versionName` là marketing string, không giải quyết versionCode B2.

### 14.3. Nhánh C — 38 commits mới, không được sinh 7 duplicates

```text
Local before:
  SYNCED = 15.
  PENDING = 45.
  TOTAL = 60.

Server before retry:
  Confirmed synced = 15.
  Already committed but ACK lost = 7.
  Existing server unique logical records = 15 + 7 = 22.

Correct retry:
  Requests for 45 PENDING:
      7 -> already processed (same operation ID).
     38 -> genuinely new commits.

Server after correct retry:
    22 existing + 38 new = 60 unique logical records.

Local after correct ACKs:
    SYNCED = 60
    PENDING = 0.
```

Implementation sai **thay operation ID cho 7 phiếu đã commit** khiến:

```text
Existing server records = 22.
38 genuine new commits = 38.
7 re-created logical duplicates = 7.
Backend records after wrong retry = 22 + 38 + 7 = 67.
Duplicate over intended 60 records = 67 - 60 = 7.
```

Worker/BGTask success chỉ phản ánh **task executor/scheduler**, không là backend ACK. Test cần phát hiện:

- Lost ACK ngay sau server commit rồi retry cùng ID.
- Process killed trước enqueue, giữa send, ngay sau ACK.
- Old WorkManager class/BGTask identifier còn pending lúc app được update.
- A logout→B login trong coroutine/async callback; không dùng B token để gửi A.
- DB migration bảo toàn IDs, observed timestamps, owner scope.
- Backend state reconciliation và no duplicate constraint.

### 14.4. Nhánh D — 97,2% integrity nhưng vẫn FAIL

```text
Total attachment references = 1,250.
Files present and verified = 1,175.
Expected deleted records/tombstones = 40.
Unexpected missing files = 35.

Correctly handled references = 1,175 + 40 = 1,215.
Integrity success rate = 1,215 / 1,250 × 100
                       = 97.20%.

Actual file copies/validations = 1,175.
Batch size maximum = 100 files.
Batch count = ceil(1,175 / 100) = 12 batches.
First 11 full batches = 1,100 files.
Last batch = 1,175 - 1,100 = 75 files.
```

**Gate = FAIL**: 35 attachments đáng lẽ tồn tại đã biến mất. 40 tombstones là **correct deleted state** và không được coi lỗi; việc khôi phục 40 file đó từ backup cũ có thể **vi phạm user deletion/retention policy**.

Recovery đúng cho 35 trường hợp: giữ record/owner/file key và lỗi có thể chẩn đoán, kiểm App Group/app-specific directory, available backups/server copies trong phạm vi quyền, checksum, migration journal, storage quota và khả năng user reselect file; **không đánh dấu SYNCED hoặc xóa record** nếu chưa có chứng cứ. Không upload raw chứng từ vào issue logs để debug.

### 14.5. Nhánh E — Parallel 54 phút, tuần tự 84 phút

```text
Shared preflight = 4 minutes.

Parallel lane duration = max(Android 18, iOS 26, backend 12)
                       = 26 minutes.

Sequential trailing stages = 5 + 7 + 9 + 3
                           = 24 minutes.

Baseline parallel wall-clock:
  4 + 26 + 24 = 54 minutes.

One-runner sequential wall-clock:
  4 + (18 + 26 + 12) + 24
  = 4 + 56 + 24 = 84 minutes.

Absolute saving = 84 - 54 = 30 minutes.
Relative saving = 30 / 84 × 100 ≈ 35.71%.
Baseline critical lane = iOS, 26 minutes.
```

Khi iOS giảm còn 14 phút:

```text
Critical lane = max(Android 18, iOS 14, backend 12)
              = Android, 18 minutes.

New parallel wall-clock = 4 + 18 + 24 = 46 minutes.
Improvement over baseline parallel = 54 - 46 = 8 minutes.
```

Nếu backend migration/idempotency lane **FAIL**, candidate chưa đủ điều kiện ký/upload; đừng cho release job bỏ qua chỉ vì các lane Android/iOS đã xanh. Release approval là **quyết định có thẩm quyền**, không nên bỏ ngoài policy để “cắt 7 phút”. Thời gian thật có queue, simulator/device startup, network và signing overhead; các số trên chỉ đúng giả định đề bài.

### 14.6. Nhánh F — Canary lỗi gấp 8 lần, có mất dữ liệu

```text
Eligible base = 60,000 devices.
Canary 2% = 60,000 × 0.02 = 1,200 devices.
Potential 10% = 60,000 × 0.10 = 6,000 devices.

Baseline failure rate = 25 / 10,000 × 100 = 0.25%.
Canary failure rate = 28 / 1,400 × 100 = 2.00%.

Absolute change = 2.00% - 0.25%
                = +1.75 percentage points.
Relative multiplier = 2.00 / 0.25 = 8×.
```

**Không được mở rộng lên 10%** vì:

1. Canary sync-failure rate **2,00% > 1%** stop threshold.
2. Có **một confirmed lost PENDING receipt** sau migration: hard data-loss blocker.
3. Chưa có **approval scope 10%**.

Canary có 28 lỗi trên **1.400 sessions**, baseline 25 trên **10.000 sessions**; raw counts **28 vs 25** không so sánh được chất lượng khi mẫu số khác. Tỷ lệ và cohort matching cần được xem xét. Số **1.200 devices** có thể tạo **1.400 sessions** trong cửa sổ đo; devices và sessions không cùng đơn vị.

Pause rollout chỉ chặn mở rộng theo channel policy, **không tự trả lại phiếu mất hoặc hạ bản v5.2** trên máy đã cài. Cần bảo toàn dữ liệu còn lại, kiểm backup/server audit theo quyền, xử lý migration root cause, thiết kế hotfix hỗ trợ **v5.2 lỗi → v5.2.x sửa**, giữ backend compatibility, giám sát cohort và thông tin tới user nếu cần.

### 14.7. Câu hỏi tự kiểm đúng/sai

1. “Fresh install PASS chứng minh in-place update PASS.” — **Sai**.
2. “Uninstall trước update vẫn là test migration hợp lệ.” — **Sai**.
3. “Android display app name là định danh gói khi update.” — **Sai**.
4. “Play upload key luôn là app signing key trên APK thiết bị.” — **Sai**.
5. “Room migration không cần kiểm schema indexes/foreign keys.” — **Sai**.
6. “Một field chưa từng thu thập nên default UNKNOWN thay vì bịa precise.” — **Đúng**.
7. “DB migration transaction tự bao atomic mọi file copy.” — **Sai**.
8. “Keychain và Android Keystore luôn restore được sang máy mới.” — **Sai**.
9. “Lost ACK có thể làm worker retry sau app update.” — **Đúng**.
10. “Retry cùng stable operation ID + backend idempotency giúp tránh duplicate.” — **Đúng**.
11. “Worker success nghĩa mọi phiếu đã ACK.” — **Sai**.
12. “Pause staged rollout tự hạ version và khôi phục outbox đã bị xóa.” — **Sai**.

## 15. Anti-patterns khi kiểm cài mới, cài đè và migration

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Test update bằng uninstall rồi install | Xóa app data nên không thử migration | In-place install, giữ sandbox |
| Dùng fresh schema làm bằng chứng old→new | Mất kiểm migration path | Old-binary DB fixtures |
| Chỉ test ngay phiên bản N−1 | Bỏ người dùng bản 4.8/5.0 | Supported source version matrix |
| Không ghi OS/SDK/chữ ký kênh test | Test không tái hiện/không đại diện | Provenance manifest |
| So Android app display name | Nhầm package identity | So applicationId thực |
| Đổi Android package để sửa signing | Tạo app khác, không update data | Fix signing/upgrade identity |
| Dùng Debug APK cập nhật bản Play-signed | Signature mismatch hoặc sai môi trường | Test Play-compatible channel |
| Nhầm Play upload key với app signing key | Certificate expectation sai | Document signing roles |
| `versionName` mới nhưng versionCode không tăng | Update không hợp lệ | Kiểm versionCode/store policy |
| Sideload một APK rồi gọi Play rollout PASS | Không cùng artifact/Store channel | Test distribution identity thực |
| iOS đổi Bundle ID để sửa provisioning | Tạo app khác, mất data continuity | Đúng App ID/Team/profiles |
| Chỉ ký app chính, quên Share Extension | Archive thiếu/extension lỗi | Inspect every embedded product |
| Tự giả TestFlight bằng App Store hoàn toàn | Receipt/review/build distinctions | Check channel-specific behavior |
| Sửa IPA sau approval | Hash/signature/provenance thay | Rebuild/re-approve final subject |
| Chỉ xem compilation exit 0 | Không chứng minh schema/outbox | Migration and business gates |
| Room fallback destructive cho DB phiếu | Xóa offline business records | Explicit migrations |
| Không có migration 12→13 | App 4.8 không đi tới schema15 | Full graph tests |
| Gán `photo_source=CAMERA` cho record cũ | Bịa provenance | UNKNOWN until known |
| Gán location accuracy=0 cho dữ liệu cũ | Bịa precise location | NULL/unknown |
| Thêm NOT NULL column không DEFAULT | Migration fail/giá trị sai | Explicit mapping/default |
| Chỉ test row count | Owner/key/index/file có thể sai | Rich invariant checks |
| Chỉ test schema table names | Index/FK/constraint lệch | Framework schema validation |
| Chuyển cột giữa transactions lẻ | Crash có schema nửa cũ | Transaction/recovery |
| Coi SQL transaction bao file moves | DB/file lệch nhau | Staging + journal + verify |
| Xóa source attachment ngay sau copy | Mất file nếu dest chưa commit | Checksum + atomic rename/link |
| Ghi absolute sandbox path trong DB | Path sai sau update/restore | Relative file key |
| Lưu ảnh chứng từ duy nhất vào cache | OS có thể dọn cache | Durable app-specific storage |
| Dùng app group cũ nhưng thay entitlement | Mất quyền file staging | Capability continuity/migration |
| Share Extension import không kiểm account | A file vào B | Owner/session guard |
| Đổi worker class name quên pending work | Job cũ không khởi tạo | Compatibility factory/reenqueue |
| Xóa WorkManager DB cho sạch | Pending execution metadata mất | Reconcile from business outbox |
| Dùng BGTask earliestBeginDate như deadline | False failures | Eventual recovery policy |
| Worker báo success ⇒ SYNCED tất cả | UI/backend sai | Per-operation ACK |
| Mất ACK rồi tạo operation ID mới | Backend duplicate | Stable idempotency key |
| Chỉ dựa unique work name | Không chống backend duplicate | Server idempotency |
| Dùng global current token cho worker A | A data gửi dưới B | Account-scoped credentials |
| Race sau await không revalidate session | ToCTOU cross-account | Generation fences |
| Không phân loại retryable vs unauthorized | Retry 401 vô hạn | BLOCKED_AUTH/reauth |
| OS tắt camera ⇒ xóa mọi phiếu có ảnh | Sai business/retention | Permission vs stored data separation |
| Đọc cached permission flag từ bản cũ | Revoke/partial access bị bỏ | Read current OS grants |
| Reset consent opt-out thành true sau migration | Privacy violation | Preserve/revalidate consent |
| Ghi GPS/PII vào logs để debug migration | Data exposure | Redact/synthetic fixtures |
| Mặc định Keychain/Keystore backup được | Restore không đọc ciphertext | Key recovery design |
| Không thử restore trên máy khác | Bỏ device-key issues | Cross-device restore tests |
| Khôi phục file user đã xóa từ backup cũ | Privacy/retention violation | Respect tombstones |
| Khi thiếu key thì xóa DB mã hóa | Mất dữ liệu có thể phục hồi | Non-destructive recovery |
| Giả Disk 500 MB đủ khi DB 500 MB | Journal/index/file staging cần thêm | Peak-storage measurement |
| Migration chạy trên UI thread không đo | App freeze/ANR | Profile/background migration approach |
| Test không có low storage/process kill | Half-finished files không lộ | Fault injection |
| Test pipeline có secrets prod trên PR | Supply-chain exfiltration risk | Trust-separated CI jobs |
| Test report không gắn artifact hash | Publish nhầm binary | Immutable provenance |
| Skip migration tests cho CI xanh | Critical regression lọt | Required gate |
| UNKNOWN test bị tự xem PASS | False green | Fail closed |
| Canary chỉ có máy sạch/mới | Bỏ old data heavy cohorts | Upgrade-history segmentation |
| So raw failure counts khác sample sizes | Sai phân tích | Rate + denominators |
| Chỉ theo dõi crash, không pending-age | Data loss/sync issues không thấy | Business metrics |
| Pause rollout tưởng mọi app tự downgrade | Người dùng còn bản lỗi | Hotfix/kill-switch |
| Uninstall để rollback khi có offline draft | Có thể xóa dữ liệu | Preserve/reconcile before any step |
| Bỏ backend compatibility khi client update | App cũ không sync được | Multi-version API contract |
| Để user tự giải quyết dữ liệu bị mất | Mất tin cậy/thiếu trách nhiệm | Incident recovery + owner |

### 15.1. Một lỗi có thể thuộc nhiều lớp

Khi app v5.2 hiển thị “không thấy phiếu”:

1. **Installer:** v5.2 có thực cài đè app cùng identity hay tạo app mới?
2. **Local DB:** DB mở đúng account/store không; schema version và migration status?
3. **Files:** attachments/App Group paths vẫn resolve, encryption keys còn không?
4. **Auth:** user có login account khác hoặc credential đổi?
5. **UI:** query/filter/search index sau update có làm phiếu ẩn đi không?
6. **Backend:** phiếu đã đồng bộ, mất ACK, hay server trả denied?
7. **Data deletion:** có tombstone/retention policy nào giải thích việc không hiện?

Không sửa bằng cách tăng permission hay xóa cache trước khi xác định **dữ liệu có thực mất hay chỉ không được query/display**.

### 15.2. Các con đường “nâng cấp thành công” giả

**Nhóm 1: mất dữ liệu rồi làm mới.** App crash do Room thiếu migration; developer thêm destructive fallback, app mở được nhưng phiếu offline mất.

**Nhóm 2: trộn identity.** Đổi `applicationId`/Bundle ID, app mới cài được nhưng app cũ vẫn nằm đó với data riêng; QA chỉ kiểm app mới.

**Nhóm 3: gửi lại dưới identity sai.** Worker cũ có pending A; sau update global session là B; retry dùng token B và server hoặc log nhận sai tenant.

**Nhóm 4: báo SYNCED giả.** BGTask/WorkManager hoàn thành việc quét queue, nhưng chưa có server ACK; UI thông báo “đã đồng bộ”.

**Nhóm 5: giảm dữ liệu quyền riêng tư giả.** App tắt một checkbox thu GPS nhưng SDK mới vẫn gửi raw GPS ở crash event.

**Nhóm 6: artifact không đồng nhất.** QA test app khác hash/signing với IPA/AAB được publish; tất cả tests PASS nhưng không chứng minh bản người dùng nhận.

### 15.3. Không bắt đầu bằng “Clear storage”

Các thao tác `pm clear`, xóa application data/container, uninstall app, xóa Keychain/Keystore hoặc xóa migration database **là các thao tác phá trạng thái kiểm thử và có thể phá dữ liệu user**. Chúng chỉ có chỗ trong **fresh-install fixture setup** hoặc môi trường test được chủ động tái tạo, **không được dùng để biến update failure thành PASS**.

## 16. Runbooks: xử lý lỗi cài đặt và migration

### 16.1. Runbook A — Android báo không thể cài đè

**Triệu chứng:** bản mới install thất bại khi thiết bị đã có app, nhưng cài được trên máy sạch.

```text
Record:
  installed applicationId, versionCode, signer identity
  intended new applicationId, versionCode, signer/lineage
  installed OS/API and new minSdk/ABI
  channel (Play-signed / direct signed test APK)
  sanitized exact installer error

Inspect:
  package mismatch
  versionCode downgrade/duplicate constraints
  signature lineage continuity
  OS/ABI/minSdk incompatibility
  storage/enterprise policy if relevant

Never:
  silently uninstall old app and report update PASS
```

Thứ tự xử lý:

1. Kiểm installed package metadata và new artifact metadata, không chỉ tên app.
2. Nếu từ Play, phân biệt **upload key và installed app signing identity**.
3. Kiểm update rules theo OS/Android signing configuration và versionCode.
4. Tạo candidate với identity hợp lệ; test update trên **thiết bị vẫn giữ bản cũ/dữ liệu**.
5. Sau khi installer PASS, chạy DB/outbox/account/files upgrade checks.

Không xin user xóa app cũ có phiếu chưa đồng bộ để “cài được bản mới”.

### 16.2. Runbook B — iOS Bundle ID/Team/extension không khớp

**Triệu chứng:** IPA/archive TestFlight/App Store không thay app cũ như kỳ vọng, hoặc Share Extension không truy cập được staged file.

Điều tra:

- Bundle IDs app và extension, Team/signing/provisioning profiles.
- Scheme Archive action Release config, ExportOptions channel.
- App Groups/Associated Domains/entitlements của từng target.
- Installed channel/TestFlight/App Store identity và version metadata.
- App sandbox/Keychain/App Group access, file references sau update.
- Store upload/processing/review status riêng với install state.

Giải pháp là **sửa identity/capability/provisioning theo đường được Apple hỗ trợ, ký/export lại candidate và test cài đè đúng kênh**. Không tắt extension chỉ để IPA pass nếu feature cần nó; không chỉnh IPA sau approval mà không revalidate hash/signing.

### 16.3. Runbook C — Room/Core Data migration fail khi user mở app

```text
Symptom:
  fresh install works; 5.0 -> 5.2 existing data fails.

Evidence:
  old schema version/exported model
  new expected schema, migration path and error
  row counts and foreign keys
  available disk storage
  encrypted DB/key status
  process crash/transaction boundary

Protect:
  do not clear database or apply destructive fallback;
  prevent new writes to partially migrated structures;
  preserve offline drafts and privacy-safe diagnostics.

Fix:
  implement missing migration path;
  correct defaults/indexes/foreign keys;
  repair file journal if needed;
  test all supported source versions with old binary fixtures.
```

Không cần đưa raw DB chứa PII vào bug tracker công khai; dùng **synthetic reproduction** và sanitized schema/row statistics. Nếu dữ liệu đã bị mất trong canary, xử lý incident và **đánh giá khả năng khôi phục**, không chỉ đẩy hotfix mới.

### 16.4. Runbook D — File staging biến mất sau update

**Triệu chứng:** DB record vẫn tồn tại nhưng ảnh chứng từ/Share Extension file không mở được.

Kiểm:

1. File key là relative hay absolute sandbox path?
2. Source file nằm ở cache (OS có thể dọn) hay durable directory?
3. App Group identifier và entitlements của app/extension có đổi?
4. Có migration journal: file đã COPY/VERIFY/LINK chưa?
5. Copy bị gián đoạn do low storage, checksum mismatch hoặc process death?
6. User đã xóa ảnh hợp lệ từ trước, có tombstone/retention record?
7. File encryption key hoặc scope có còn truy cập được không?

**Không tự tạo ảnh “mặc định” rồi báo upload thành công**. Giữ record ở trạng thái cần phục hồi/thiếu file, kiểm backup/server source trong quyền hạn và cho phép user reselect nếu phù hợp.

### 16.5. Runbook E — Duplicate receipt sau app update

**Triệu chứng:** server có hai phiếu cho một thao tác trước/sau nâng cấp.

```text
Correlate (without PII):
  logical receipt ID and stable operation ID
  local status before upgrade
  backend commit, lost ACK and retry attempts
  account-scoped authentication and idempotency key
  worker class/queue changes

Failure possibility:
  app regenerated operation ID after update.

Fix:
  preserve ID; enforce backend idempotent transaction;
  reconcile already committed operations;
  test ACK loss at every crash boundary.
```

Nếu duplicate đã tạo ra tác động nghiệp vụ, cần **reconcile theo transaction/authorization**, không xóa records không kiểm vì có thể làm mất audit trail. Cài lại app không xóa duplicates trên backend.

### 16.6. Runbook F — Restore không đọc được DB mã hóa

**Triệu chứng:** sau đổi thiết bị/restore, bytes DB còn nhưng ứng dụng không giải mã được.

- Kiểm backup/restore path và Android Keystore/iOS Keychain accessibility/access group theo thiết kế.
- Phân biệt key missing với ciphertext corrupt, wrong account hoặc schema mismatch.
- Không log secret/key/ciphertext nhạy cảm.
- Xác định recovery đã thiết kế: server re-download, user-managed key hoặc recovery credential theo policy.
- Không tự hứa có thể tạo lại khóa cũ từ một passcode nếu thiết kế không hỗ trợ.
- Giữ bản mã và metadata khi có khả năng phục hồi; cho phép user re-auth an toàn.
- Đánh dấu giới hạn sản phẩm: **local-only unbacked drafts** có thể không phục hồi giữa thiết bị, cần UX minh bạch ngay từ trước.

### 16.7. Runbook G — Canary có lỗi mất phiếu

Khi có **confirmed pending data loss, cross-account leakage hoặc unapproved data upload**:

1. **Pause rollout**/mở rộng theo quyền kênh thực.
2. Không chạm vào data người dùng qua một script “cleanup” chưa được phê duyệt.
3. Bảo toàn privacy-safe logs, candidate hashes, old/new versions, signing, OS cohorts.
4. Tắt feature/migration path không an toàn nếu có kill-switch khả thi.
5. Chẩn đoán nguyên nhân và phạm vi bản đã cài; phân biệt records thực mất với UI không hiển thị.
6. Đánh giá backup/server reconciliation, privacy/incident obligations.
7. Tạo hotfix **forward-compatible**, test **bad-version→hotfix** và **old-version→hotfix**.
8. Monitor migration errors, pending age, duplicate rates, crash và support contacts.

**Pause rollout không tự downgrade bản đã cài**. Một hotfix có thể cần hỗ trợ schema đã bị lỗi một phần, nên test dữ liệu từ bản “bad” cũng quan trọng như test từ bản cũ.

### 16.8. Mẫu báo cáo đóng sự cố

```text
Incident:
  Android app 5.2 loses pending receipts on in-place upgrade.

Scope:
  installed app 5.0/build 500 -> 5.2/build 520,
  OS cohort, signing channel, synthetic reproduction.

Evidence:
  old and new schema, operation IDs, migration path,
  transaction logs (redacted), affected row counts.

Root cause:
  missing Room migration, destructive fallback enabled.

Mitigation:
  pause rollout, preserve remaining user data,
  isolate failing migration, plan recovery if feasible.

Fix:
  explicit migration chain + verified integrity,
  remove destructive fallback for business data.

Validation:
  old binary -> hotfix in-place; zero silent data loss,
  ACK-loss account-scope tests pass.

Ownership:
  release/data/security owner, next action and evidence links.
```

Đây là **mẫu báo cáo giả định**, không mô tả sự cố có thật. Chỉ dùng kết luận PASS khi có test evidence gắn đúng build/OS/channel.

## 17. Checklist 80 điểm cho cài mới, cập nhật và nâng cấp dữ liệu

Checklist dành cho **một candidate/kênh phân phối và phạm vi old versions cụ thể**, không phải chứng nhận mọi phiên bản Android/iOS và mọi dữ liệu trên thế giới đã được kiểm. Ghi **PASS / FAIL / N/A có lý do** kèm owner và evidence. Nếu một hard gate FAIL hoặc UNKNOWN, không được chọn Production chỉ vì các mục khác đều xanh.

### 17.1. Baseline và bản cũ được hỗ trợ

1. [ ] Source commit, app version/build cũ và mới đã được ghi rõ.
2. [ ] Đã liệt kê tất cả **old versions được hỗ trợ update** theo adoption/policy.
3. [ ] Có old binary/legacy schema fixture từ nguồn được xác minh.
4. [ ] Có Android OS/API/target SDK và iOS/Xcode/SDK/device matrix.
5. [ ] Đã phân biệt fresh install, in-place update, restore/reinstall và OS update.
6. [ ] Đã xét app-first/OS-first upgrade paths khi có rủi ro.
7. [ ] Đã liệt kê local DB/files/cache/Keychain/Keystore và backup policy.
8. [ ] Đã lập inventory pending jobs/WorkManager/BGTask/URLSession identifiers.
9. [ ] Đã nêu backend API/idempotency/retention contract với bản cũ.
10. [ ] Không dùng fresh-install PASS làm bằng chứng cho old→new update.

### 17.2. Android identity, ký và phân phối

11. [ ] applicationId của candidate khớp installed package cần update.
12. [ ] Signing certificate/rotation lineage đáp ứng yêu cầu update của OS.
13. [ ] Đã phân biệt Play App Signing upload key với installed app signing key.
14. [ ] versionCode tăng/được phép theo policy update/store thực.
15. [ ] minSdk/ABI/OS compatibility khớp cohort cần hỗ trợ.
16. [ ] Release variant có endpoint, manifest và permission config đúng.
17. [ ] Đã kiểm Android merged manifest của artifact release, không chỉ source.
18. [ ] Lab dùng `adb install -r`/test channel mà không uninstall/clear data cũ.
19. [ ] Test từ Play/App Bundle phản ánh signing/distribution flow của sản phẩm khi cần.
20. [ ] Không có private upload key/Play publisher credential trong PR test job.

### 17.3. iOS identity, archive và TestFlight/App Store

21. [ ] CFBundleIdentifier/Team phù hợp app đã cài và distribution path.
22. [ ] CFBundleVersion/build đáp ứng release channel constraints.
23. [ ] Scheme Archive action dùng expected Release configuration.
24. [ ] App và embedded Share Extension đều có valid profiles/signatures.
25. [ ] App Groups/Associated Domains/entitlements đã kiểm theo target.
26. [ ] TestFlight/App Store/Simulator test paths được phân biệt rõ.
27. [ ] IPA final và .xcarchive provenance khớp candidate đã test.
28. [ ] dSYM app/extension UUID khớp binary được phân phối.
29. [ ] Đã thử iOS in-place update không `simctl uninstall`/xóa container trước.
30. [ ] App Store Connect API key và private signing certificate được bảo vệ/tách scope.

### 17.4. Database migration và integrity

31. [ ] Có migration graph từ mọi schema version cũ được hỗ trợ.
32. [ ] Fresh schema và migrated schema cùng model version có cấu trúc phù hợp.
33. [ ] Không bật destructive migration cho DB có offline business data.
34. [ ] DDL/data migration dùng transaction hoặc restart-safe protocol thích hợp.
35. [ ] Row IDs, account owners và stable operation IDs được giữ.
36. [ ] Indexes, FK constraints, uniqueness và nullability được verify.
37. [ ] Old unknown fields default UNKNOWN/NULL, không bịa dữ liệu vị trí/ảnh.
38. [ ] Reopen/app restart không làm migration chạy lại gây mất data.
39. [ ] Crash/low-storage giữa migration có recovery path và được test.
40. [ ] Migration không chạy blocking UI lâu hoặc gây OOM ngoài budget.

### 17.5. Tệp, encryption và restore

41. [ ] Attachment references dùng relative IDs/keys, không absolute sandbox paths.
42. [ ] App-specific durable files không bị nhầm với volatile cache.
43. [ ] File-copy journal bảo đảm source chưa bị xóa trước checksum/link commit.
44. [ ] Missing file/error state được hiển thị/phân loại, không false SYNCED.
45. [ ] File tombstones/user deletions không bị khôi phục trái retention policy.
46. [ ] Android backup/restore và Keystore key availability có test theo thiết kế.
47. [ ] iOS Keychain/access group/device protection có test theo thiết kế.
48. [ ] Cross-device restore có UX khi local ciphertext không giải mã được.
49. [ ] App Group/share extension staging được migrate/kiểm owner/capability.
50. [ ] Không log/copy raw token/GPS/ảnh/PII khi kiểm migration.

### 17.6. Outbox, account và quyền truy cập

51. [ ] Phiếu pending không mất sau update.
52. [ ] Lost ACK retry cùng business operation ID.
53. [ ] Backend có idempotency/reconciliation kiểm được.
54. [ ] Chỉ ACK/server-confirmed state được mark SYNCED.
55. [ ] IN_FLIGHT/CONFLICT/retryable/permanent failures có transitions đúng.
56. [ ] Logout A không cho pending worker gửi bằng credential B.
57. [ ] Account/session generation được kiểm trước side effect/callback update.
58. [ ] WorkManager WorkerFactory/class names và BGTask IDs có compatibility plan.
59. [ ] Permission bị revoke/limited có fallback, không xóa dữ liệu ngoài policy.
60. [ ] Consent/opt-out/retention không bị reset sai khi schema nâng cấp.

### 17.7. Test evidence, CI và release gates

61. [ ] Có unit tests của schema/payload/domain mapping và error states.
62. [ ] Có integration tests lost ACK, auth, backend conflict và retries.
63. [ ] Có device/emulator **in-place update** tests từ các bản được hỗ trợ.
64. [ ] Có fresh install tests riêng và schema equivalence check.
65. [ ] Required suites/case counts được verify, không bị skip/filter bất ngờ.
66. [ ] Có fault injection process death, low storage và missing attachments.
67. [ ] OS/platform permission/background test cases được gắn phiên bản thiết bị.
68. [ ] Test evidence gắn đúng source commit, old/new builds và artifact hashes.
69. [ ] CI chưa đủ evidence trả UNKNOWN, hard gate không fail-open.
70. [ ] Release signing/store credentials chỉ có ở job đã được bảo vệ và cho phép.

### 17.8. Staged rollout và phản ứng khi có lỗi

71. [ ] Có release approval đúng candidate, kênh và rollout stage.
72. [ ] Canary gồm user/OS/data cohorts có lịch sử nâng cấp thực tế.
73. [ ] Metric migration failures có mẫu số old-version eligible devices.
74. [ ] Theo dõi outbox pending-age p95, duplicate backend operations và conflicts.
75. [ ] Hard stop conditions cho data loss, cross-account leak và privacy violations.
76. [ ] Có thể pause rollout/disable feature an toàn, không xóa local drafts.
77. [ ] Hiểu pause không downgrade; có hotfix cho bad-version→fix.
78. [ ] Backend API còn phục vụ client cũ và dữ liệu pending.
79. [ ] Có runbook recovery/key rotation/incident/privacy evidence ownership.
80. [ ] Closure record lưu data integrity outcome, signing, test, approvals và quyết định rollout.

### 17.9. Khi có lỗi chưa giải quyết

**Không sửa số liệu hoặc bỏ case khỏi checklist để đạt tỷ lệ đẹp.** Khi mất một phiếu đang chờ, có lỗi ownership, một file không thể khôi phục hoặc signing identity sai, cần phân loại nguyên nhân **BLOCKED/FAIL/UNKNOWN**. Không tự xóa dữ liệu để bỏ trạng thái lỗi. Mỗi ngoại lệ chỉ được xem xét nếu **không vi phạm hard invariant**, có owner/phạm vi/time limit và release policy cho phép.

## 18. Tài liệu chính thức và cách đối chiếu theo phiên bản

Cần tra documentation **phù hợp Android OS/target SDK, Android Gradle Plugin/Room, iOS/Xcode, distribution channels và framework versions** đang dùng. Các đường dẫn sau là nguồn tham khảo kỹ thuật; bài chưa chạy builds/Store validation cho project thật. Một số API signatures/Store policies có thể thay đổi theo thời điểm triển khai.

| Chủ đề | Nguồn |
|---|---|
| Android app identity/application ID | [Android Developers — Configure your build](https://developer.android.com/build/configure-app-module) |
| Android app signing | [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) |
| Android App Bundle | [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle) |
| Android versioning | [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning) |
| Android package install/update | [Android Developers — adb](https://developer.android.com/tools/adb) |
| Room migrations | [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions) |
| Room migration tests | [Android Developers — Test and debug your database](https://developer.android.com/training/data-storage/room/testing-db) |
| WorkManager/background work | [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) |
| Android backup/restore | [Android Developers — Back up user data](https://developer.android.com/identity/data/backup) |
| Android Keystore | [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore) |
| Android permissions | [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting) |
| Google Play Developer API | [Google — Android Publisher API](https://developers.google.com/android-publisher) |
| Google Play data disclosures | [Google Play Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) |
| Apple Xcode distribution | [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) |
| Apple certificates and profiles | [Apple — Certificates, Identifiers & Profiles](https://developer.apple.com/help/account/) |
| Apple App Store Connect | [Apple — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) |
| Apple TestFlight | [Apple — TestFlight](https://developer.apple.com/testflight/) |
| Apple data persistence | [Apple — Core Data](https://developer.apple.com/documentation/coredata) |
| Apple SQLite3 | [Apple — SQLite3](https://developer.apple.com/documentation/sqlite3) |
| Apple SwiftData migrations | [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata) |
| Apple app extensions | [Apple — App Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/) |
| Apple Keychain | [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services) |
| Apple background tasks | [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) |
| Apple background transfers | [Apple — URLSessionConfiguration](https://developer.apple.com/documentation/foundation/urlsessionconfiguration) |
| Apple privacy disclosures | [Apple — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/) |
| SQLite transaction semantics | [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html) |
| Mobile security verification | [OWASP — MASVS](https://mas.owasp.org/MASVS/) |

### 18.1. Cách tra tài liệu để tránh lỗi version drift

1. Xác định installed old/new app versions, Android API levels/target SDK và Xcode/Room/SQLite/Core Data/SwiftData versions.
2. Kiểm source artifact thật (APK/AAB/IPA) và **signing identity**; không chỉ source project settings.
3. Kiểm release tool arguments/APIs theo version SDK đang dùng, nhất là migration test helper, Xcode export options và Store upload.
4. Kiểm quyền, backup/restore và platform lifecycle trên **thiết bị thật** nếu đó là điều kiện phát hành.
5. Khi guideline Store mới, cập nhật release gates theo policy có hiệu lực; không áp dụng blog cũ như bằng chứng.
6. Với dữ liệu cá nhân, đối chiếu privacy/legal requirements với owner được ủy quyền, không coi đoạn code ví dụ là tư vấn pháp lý.

### 18.2. Lưu ý về code và test mẫu

Mọi `com.example.warehouse`, `fixtures/*.apk`, `WarehouseOld.app`, schema versions 12..15, build numbers, JSON SHA placeholders, Room test helper skeleton và Swift SQLite migration đều là **minh họa**. Chúng chỉ trở thành implementation thực sau khi được điều chỉnh cho **schema/index/database file, dependencies/SDK, signing, device và account policy** của project. Không sử dụng production signing keys, người dùng thật hay tài liệu chưa được phép trong lab.

## 19. Kết luận

**Kiểm tra cài mới, cập nhật và nâng cấp dữ liệu từ bản trước** là một quá trình chứng minh **tính liên tục của ứng dụng và nghiệp vụ** từ binary đang cài sang binary mới. Android yêu cầu kiểm package/application ID, version code, signing lineage và phân biệt Play upload key với app signing identity. iOS yêu cầu kiểm bundle identifier, Team/provisioning/entitlements, extensions và đường phân phối TestFlight/App Store. **Fresh install** tạo schema mới trên sandbox sạch; **in-place update** phải bảo toàn local DB, files, outbox, account scope và quyền người dùng theo contract. **Restore/reinstall** lại là đường khác, chịu ràng buộc backup, Keychain/Keystore và thiết bị.

Ở tầng dữ liệu, migrations cần **version graph, transaction hoặc recovery journal, trung thực với UNKNOWN/NULL, integrity tests và fault injection**. Với phiếu ngoại tuyến, **stable operation IDs + backend idempotency + ACK** là nền tảng chống gửi trùng, không phải tỷ lệ hoàn thành scheduler. Với quyền riêng tư, app không được tạo dữ liệu chưa từng thu, hồi sinh file user đã xóa, hoặc gán dữ liệu A cho B sau update. Một candidate chỉ được phát hành khi **đúng signing/channel, đầy đủ fresh và old→new test evidence, đúng final artifact hash và approval**, sau đó tiếp tục theo dõi staged rollout và khả năng hotfix.

**Điểm cần nhớ:** **Đừng hỏi chỉ “bản mới có cài và mở được không?”; hãy kiểm “bản mới có cài đè đúng danh tính không, dữ liệu cũ có chuyển nguyên vẹn và đúng tài khoản không, phiếu pending có còn an toàn sau lỗi mạng/process death không, và người dùng có thể tiếp tục công việc mà không bị mất dữ liệu hay xâm phạm quyền riêng tư không?”** Nếu chưa có bằng chứng cho một hard gate, giữ candidate ở trạng thái chưa đủ điều kiện thay vì xóa dữ liệu để tạo kết quả xanh.











