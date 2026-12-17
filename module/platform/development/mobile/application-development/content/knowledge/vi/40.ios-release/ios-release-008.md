# Kiểm tra symbol và thông tin chẩn đoán crash của bản phân phối

Một ứng dụng iOS có thể vượt qua XCTest, chạy ổn định trên simulator và vượt qua bước upload TestFlight, nhưng sau khi cài từ App Store lại phát sinh crash chỉ trên thiết bị thật. Khi đó, thông điệp “crashed at 0x1000012A0” gần như không giúp kỹ sư sửa lỗi nếu **không có symbol tương ứng với đúng binary đã được phát hành**. Mặt khác, một stack trace đã được giải mã đẹp nhưng gắn nhầm bản build, extension hay framework cũng có thể dẫn đội đi sai hướng. Kiểm tra chất lượng phát hành phải bảo đảm **định danh bản phân phối, dSYM, crash report, nguồn thu và chính sách quyền riêng tư** khớp nhau.

Bài học thuộc chương **Phát hành iOS** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, đồng thời đánh giá khi nào dùng giải pháp đa nền tảng. Trọng tâm là **kiểm tra symbol và thông tin chẩn đoán crash của bản phân phối iOS**, không phải chỉ hướng dẫn bấm Archive hoặc chụp ảnh một màn hình crash dashboard.

> **Nguyên tắc:** Để chẩn đoán chính xác một frame, phải xác định **đúng binary image, kiến trúc, UUID của Mach-O slice, địa chỉ runtime và dSYM chứa DWARF tương ứng**. `versionName`, tên file dSYM hay cùng source Git commit **không đủ** thay thế việc so UUID. Một sự kiện không có stack trace cũng chưa chắc là “không có lỗi”: iOS còn có watchdog termination, memory pressure, Jetsam, hang, app exit và telemetry/reporting delays.

**Giới hạn bài:** mọi app IDs, UUID, địa chỉ, thời điểm, số sự kiện, phát hành, outputs lệnh và kết quả điều tra dưới đây đều là **dữ liệu tổng hợp (synthetic)**. Các đoạn shell/Swift là ví dụ **chưa được chạy**, không phải xác nhận ứng dụng thực đã phân phối. Chi tiết giao diện Apple, ngưỡng/định dạng diagnostics và quyền truy cập có thể đổi theo Xcode/iOS/App Store Connect; khi vận hành cần đối chiếu tài liệu chính thức và cấu hình của phiên bản hiện dùng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt binary `.app`, archive `.xcarchive`, exported IPA, executable Mach-O, `.dSYM`, DWARF, symbol table, stack trace, crash report và build metadata.
2. Giải thích tại sao **UUID của từng Mach-O slice/architecture** phải khớp với dSYM thay vì chỉ so `CFBundleShortVersionString`/`CFBundleVersion`.
3. Kiểm tra `dwarfdump --uuid` trên executable và dSYM, đối chiếu `arm64/arm64e`, framework/extension và archive đúng release.
4. Dùng các địa chỉ **load address, instruction pointer, slide, image offset** để hiểu phép symbolication; biết giới hạn của `atos`, optimization/inlining và stripped symbols.
5. Phân biệt crash report `.ips`/`.crash`, termination reason, exception type, thread state, binary images, UUID, environment và thời điểm.
6. Biết khi nào Xcode Organizer, App Store Connect/Apple diagnostics, TestFlight và hệ thống crash-reporting bên thứ ba cung cấp dữ liệu khác nhau hoặc còn delay.
7. Phân loại crash Swift/Objective-C/native C/C++, memory faults, watchdog, background termination, out-of-memory/Jetsam và UI hangs mà không gọi tất cả là cùng một loại.
8. Thiết kế CI/CD lưu đúng dSYM của **bản phân phối**, mapping build/UUID/source, symbols cho frameworks và privacy-safe artifact retention.
9. Nhận biết dSYM **thiếu, sai phiên bản, sai kiến trúc, sai image** hoặc upload thành công nhưng symbolication chưa hoàn tất.
10. Tái hiện lỗi bằng device/OS/đường nâng cấp phù hợp, không nhầm simulator với App Store build đã cài.
11. Triển khai tiêu chí release/incident triage có mức độ chắc chắn, quyền truy cập và nguyên tắc không đưa secrets/PII vào crash reports.
12. Tự giải bài kiểm tra đối chiếu UUID, offset, phiên bản, crash signature và ra quyết định giữ/phát hành bản sửa.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường” trên iOS

Nhóm phát triển **Nhật ký hiện trường**: người dùng lưu ghi chú và ảnh khi offline rồi đồng bộ khi trở lại mạng. Bản `2.4.0` thay đổi đường đọc metadata ảnh và cách khôi phục tác vụ upload sau process death. Một số người dùng cài bản TestFlight hoặc App Store báo app thoát đột ngột khi mở ghi chú có ảnh cũ.

### 2.1. Định danh và dữ kiện nền

| Trường | Giá trị **giả định** | Ý nghĩa |
|---|---|---|
| Application | `FieldJournal` | App iOS minh họa |
| Bundle ID | `com.example.fieldjournal.ios` | Chỉ là tên trong bài học |
| Marketing version | `2.4.0` | `CFBundleShortVersionString` |
| Build number | `240107` | `CFBundleVersion` |
| Candidate ID | `IOS-REL-084` | Ticket release giả |
| Tested Git SHA | `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | Full 40-hex SHA giả |
| Distribution | TestFlight → App Store | Hai chặng có bằng chứng riêng |
| Archive A | `FieldJournal-A.xcarchive` | Archive **được phê duyệt** trong fixture |
| Archive B | `FieldJournal-B.xcarchive` | Archive rebuild từ source tương tự, **không mặc định tương đương** |
| dSYM A | `FieldJournal.app.dSYM` trích từ Archive A | Bản đúng kỳ vọng |
| dSYM B | `FieldJournal.app.dSYM` trích từ Archive B | Bản đối chiếu cố ý sai |
| Local note | `NOTE-084` | Bản nháp có ảnh giả |
| Pending operation | `OP-084` | Tác vụ upload ngoại tuyến giả |
| Crash sample | `CR-084-A` | Report được thu giả lập |

Các nhãn `Archive A/B`, `CR-084-A` không phải file/tài khoản hoặc crash report được tạo thật. Không dùng tên ứng dụng, identifier hoặc version number làm bằng chứng xác nhận đúng binary khi thiếu UUID.

### 2.2. Bộ UUID, kiến trúc và địa chỉ giả định

| Binary image | Architecture | UUID trong fixture | Nguồn |
|---|---|---|---|
| `FieldJournal` executable của Archive A | arm64 | `11111111-2222-3333-4444-555555555555` | Binary đã phân phối |
| `FieldJournal.app.dSYM` trong Archive A | arm64 | `11111111-2222-3333-4444-555555555555` | **Khớp** |
| `FieldJournal.app.dSYM` trong Archive B | arm64 | `99999999-AAAA-BBBB-CCCC-DDDDDDDDDDDD` | **Không khớp** |
| `MediaDecoder.framework` của Archive A | arm64 | `AAAA1111-BBBB-2222-CCCC-333333333333` | Image SDK riêng |
| `MediaDecoder.framework.dSYM` tương ứng | arm64 | `AAAA1111-BBBB-2222-CCCC-333333333333` | **Khớp** |
| Một dSYM `MediaDecoder` khác | arm64 | `FFFF1111-BBBB-2222-CCCC-333333333333` | **Không khớp** |

Một report giả chứa program counter của frame:

```text
Binary image: FieldJournal
Architecture: arm64
Image UUID: 11111111-2222-3333-4444-555555555555
Runtime image load address: 0x100000000
Frame instruction address: 0x1000012A0
Frame offset from load address: 0x12A0
```

Phép trừ địa chỉ:

\[
0x1000012A0-0x100000000=0x12A0
\]

và:

\[
0x12A0=1\times4096+2\times256+10\times16+0=4768
\]

byte offset (decimal). Đây là **offset trong loaded image theo giả định**, không phải tự động là source line number hoặc “offset từ đầu file Mach-O”. Với image layout/segments, slide, ASLR và crash-report encoding phải đọc đúng trường địa chỉ khi dùng tool. Không áp công thức một cách mù quáng cho mọi frame.

### 2.3. Hai nhánh kết quả độc lập

**Nhánh A — đúng symbol:** Crash `CR-084-A` có UUID executable khớp Archive A/dSYM A, architecture arm64 và addresses hợp lệ; tool có thể giải ra symbol/function/line **nếu DWARF đủ thông tin**. Tuy vậy, symbolication tốt **không chứng minh root cause**.

**Nhánh B — sai symbol:** Một kỹ sư lấy dSYM B (từ lần rebuild) có cùng tên bundle/version nhưng UUID `9999…`. Việc symbolicate nhầm có thể thất bại hoặc ra thông tin thiếu/sai; không được “cố gắn” dSYM B để có stack đẹp. Phải tìm dSYM A theo UUID.

**Nhánh C — framework khác:** Frame lỗi thuộc `MediaDecoder.framework` (UUID `AAAA1111…`), nhưng bạn chỉ có app dSYM khớp. App frames có thể hiện tên, riêng SDK frame vẫn unresolved; cần **framework dSYM tương ứng**, không dùng dSYM app để giải image khác.

Ba nhánh này là các tình huống **tách biệt**; không giả một crash cùng lúc có cả main binary UUID sai và đúng.

### 2.4. Tại sao ví dụ liên quan release chứ không chỉ debugging?

Trong phát hành, team cần xác minh **ngay khi export/submit**, trước khi xảy ra incident:

- Archive và dSYM có thể truy ra từ đúng CI run/attempt/Git revision.
- UUID của distributed Mach-O có thể được xác minh với dSYM và uploaded report.
- Bên thứ ba (Crashlytics/Sentry/vendor tương đương) có đúng dSYM và nhận diện build.
- Quyền truy cập crash/report/symbols hợp lệ, retention đủ khi app vẫn đang được cài.
- Có runbook điều tra crash TestFlight/App Store, watchdog/Jetsam/hang với dữ liệu thiếu.
- Không upload private keys, user notes/photos, auth tokens hoặc customer identifiers ngoài policy.

Chờ đến khi khách hàng báo crash rồi mới tìm “bản dSYM gần giống” là **rủi ro vận hành** cần tránh bằng artifact provenance.

## 3. Những khái niệm phải phân biệt

### 3.1. Binary, archive, IPA và dSYM

| Đối tượng | Chứa gì/chức năng | Giới hạn |
|---|---|---|
| `.app` bundle | Executable Mach-O, resources, Info.plist, embedded frameworks, entitlements/signature | Không luôn chứa debug symbols đầy đủ |
| `.xcarchive` | Sản phẩm archive, metadata, `Products/Applications/...` và có thể có `dSYMs/...` | Archive cùng source chưa chắc cùng bytes/UUID |
| `.ipa` | Gói phân phối (ZIP với `Payload/*.app` và metadata liên quan) | Không phải một dSYM archive; symbol có thể nằm ngoài IPA |
| Mach-O executable | Code/data, load commands, UUID và kiến trúc slices | Có thể đã strip symbols, tối ưu hóa |
| `.dSYM` bundle | Debug symbol package chứa DWARF cho binary/slice tương ứng | Phải khớp UUID/architecture; không phải signing key |
| DWARF | Debug information: function/source mappings, type/line metadata theo build | Không phải source code đầy đủ; optimization ảnh hưởng |
| Crash report `.ips`/`.crash` | Metadata, threads, exception/termination info, images/offsets | Có thể thiếu, ẩn danh hoặc chưa symbolicate |
| Crash dashboard | Aggregate, issues, reports, device/app versions theo vendor | Dễ delay, sampling, format/definition khác |

**dSYM không phải IPA, cũng không phải certificate ký app.** Một IPA ký hợp lệ vẫn có thể không symbolicate khi dSYM bị mất. Một dSYM khớp UUID không chứng minh mã đã an toàn hoặc privacy-compliant.

### 3.2. Mach-O UUID là điểm đối chiếu kỹ thuật

Mach-O có load command `LC_UUID` cho một binary image/slice. dSYM tương ứng chứa thông tin debug cho **build output đúng image/architecture**. Các công cụ symbolication sử dụng mối liên kết này để tránh gắn nhầm address vào code khác.

Một ứng dụng có thể có nhiều images:

```text
FieldJournal.app/FieldJournal
FieldJournal.app/Frameworks/MediaDecoder.framework/MediaDecoder
FieldJournal.app/Frameworks/NetworkClient.framework/NetworkClient
FieldJournal.app/PlugIns/ShareExtension.appex/ShareExtension
System images: UIKitCore, libswiftCore, libsystem_kernel, ...
```

Mỗi **app binary**, **dynamic framework** và **extension executable** có UUID riêng nếu là Mach-O tương ứng. System images có symbolication thông qua OS/symbol infrastructure, thường không cần team lưu dSYM Apple như dSYM của app. Static libraries có thể được liên kết vào app executable và không tạo một runtime image riêng; không giả mọi dependency đều có dSYM độc lập.

### 3.3. Tại sao “cùng Git SHA” vẫn có thể ra UUID khác?

- Toolchain/Xcode/compiler/linker settings thay đổi.
- Rebuild lại không bảo đảm artifact byte-for-byte identical.
- Build flags, symbol stripping, optimization, architectures khác.
- Third-party XCFramework/Swift packages/native libraries khác.
- Entitlements hoặc bước export/sign/packaging khác.

Vì vậy lưu **Git SHA + CI run/attempt + archive ID + binary digest + UUID manifest**. Khi crash phát sinh, search theo **UUID của image** trước, không duy nhất theo marketing version hoặc commit.

### 3.4. Không đồng nhất dSYM UUID với certificate fingerprint

| Giá trị | Dùng làm gì? | Có đủ giải crash? |
|---|---|---|
| `CFBundleIdentifier` | App identity | Không |
| `CFBundleShortVersionString` | Marketing version | Không |
| `CFBundleVersion` | Build number | Không |
| Full Git SHA | Source revision | Không |
| SHA-256 của IPA/AAB | Integrity của artifact bytes | Không tự map source lines |
| Public code-signing certificate fingerprint | Trust/signature identity | Không |
| Mach-O UUID của image | Match binary↔dSYM slice | **Cần, chưa đủ** nếu debug info bị hạn chế |
| Architecture | Chọn đúng binary slice | Cần khi có nhiều slices |
| PC/load address/offset | Xác định địa chỉ cần resolve | Cần cùng UUID/arch/slide |

Một release validation đúng sẽ kiểm **cả** provenance/artifact digest **và** UUID/dSYM mapping, chứ không chọn một thay cho cái kia.

## 4. Định nghĩa “symbolicate được” theo mức độ

### 4.1. Các tầng kết quả

| Mức | Ví dụ output | Kết luận hợp lý |
|---|---|---|
| **RAW** | `0x1000012A0`, image UUID | Có địa chỉ, chưa xác định function |
| **FUNCTION** | `FieldJournal.NoteStore.restoreDraft(...)` | Đã xác định function, chưa chắc line |
| **SOURCE_LINE** | `NoteStore.swift:184` | Có source location gắn với build |
| **INLINE_AWARE** | Inlined call stack/source mapping khi thông tin có | Tốt hơn nhưng vẫn phụ thuộc compiler |
| **PARTIAL** | App frame resolve, framework frame `0x...` | Thiếu/không đúng symbols cho một số images |
| **UNKNOWN** | Image UUID thiếu hoặc không có dSYM | Chưa thể xác minh symbolication |

Một crash report với function name nhưng không có line number **không mặc định là hoàn toàn thất bại**; Swift optimization, stripped debug info, framework binaries hoặc linker inlining có thể hạn chế vị trí dòng. Ngược lại, một line number được tool in ra **không chứng minh** đã match đúng UUID nếu tool tự dùng symbol không được kiểm.

### 4.2. Symbolication và root cause là hai việc

Stack đã resolve có thể trỏ tới `Data(contentsOf:)` hoặc `Swift fatalError`, nhưng nguyên nhân thật có thể là:

- Xử lý hình ảnh lỗi trên file đã bị dọn trước khi upload.
- Race giữa app foreground và một URLSession background callback.
- Migrated metadata sai sau update, input bị giả.
- Mất quyền truy cập sandbox/Keychain khi đổi tài khoản.
- Memory pressure và large image decode.
- Remote config bất tương thích với build cũ.

**Symbolicate → triage → reproduce → fix → verify** là chuỗi phân tích. Không nhảy từ một frame cuối lên kết luận “framework X là nguyên nhân” nếu có nguyên nhân sâu hơn hoặc crash bị phát hiện muộn.

## 5. Thu và bảo vệ symbols của đúng bản phân phối

### 5.1. Chọn đúng source of truth cho release

Trong CI/CD, nên lưu **archive được tạo bởi release job đáng tin cậy** và dSYM đi kèm, thay vì sau khi gặp crash mới build lại:

```text
Reviewed source commit / locked dependency versions
  |
  v
Trusted macOS runner + pinned Xcode/build settings
  |
  v
xcodebuild archive / Xcode Archive
  |
  +--> FieldJournal.xcarchive/Products/Applications/FieldJournal.app
  |
  +--> FieldJournal.xcarchive/dSYMs/FieldJournal.app.dSYM
  |
  +--> dSYMs for framework/extension images when produced
  |
  v
UUID manifest + file digests + signed/archive metadata
  |
  v
Approved export/IPA -> TestFlight/App Store upload
  |
  v
Release receipt / build identity / crash monitoring symbols
```

Một archive có thể gồm nhiều app extensions và dynamic frameworks; hãy inventory **từng binary image cần chẩn đoán**. Nếu một dSYM không hiện trong archive, cần tìm lý do: build setting, prebuilt XCFramework packaging, vendor symbols, stripping, CI cleanup hoặc artifact retention. Không kết luận “Xcode luôn tạo đủ dSYM” mà không kiểm output thật.

### 5.2. Cấu hình build information theo mục tiêu

Trong Xcode, mục tiêu thường được kiểm gồm:

- **Configuration/Scheme:** archive release config, không nhầm `Debug` trên simulator với app phát hành.
- **Debug Information Format:** `DWARF with dSYM File` hoặc cấu hình có output dSYM phù hợp với version Xcode/toolchain.
- **Optimization Level:** release optimization có thể inline/reorder code và giảm line mapping.
- **Strip Linked Product/Deployment Postprocessing:** symbol table runtime có thể bị strip mà dSYM vẫn cung cấp DWARF.
- **Architectures & Build Active Architecture Only:** biết slice có trong binary.
- **Third-party frameworks:** dSYM cho prebuilt XCFramework nếu vendor cung cấp.
- **Extension targets:** share extension, notification extension, widget extension nếu nằm trong release.
- **Swift compilation flags, linker, bitcode history:** không gán giả thiết của Xcode đời cũ lên pipeline hiện tại.

**Lưu ý về bitcode:** những quy trình iOS cũ từng tải dSYM sau khi App Store xử lý bitcode/recompilation. Các toolchain hiện đại thay đổi/loại bỏ nhiều bước bitcode trước đây. Không mặc định bắt buộc bật bitcode hoặc sẽ nhận App Store-generated dSYM cho mọi bản; kiểm theo Xcode/Apple workflow đang dùng và giữ **archive dSYM gốc**. Với build legacy, cần đối chiếu **actual distributed binary UUID** chứ không áp kinh nghiệm mới một cách máy móc.

### 5.3. Ví dụ tạo archive trên trusted macOS

```bash
# Illustrative only; paths, scheme, signing and workspace are synthetic.
# Do not run this on an untrusted PR with production signing secrets.
xcodebuild \
  -workspace FieldJournal.xcworkspace \
  -scheme FieldJournal \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath ./out/FieldJournal-A.xcarchive \
  archive
```

Lệnh này **chưa được chạy** và không tự bảo đảm archive thành công: dự án cần workspace/scheme, SDK, signing configuration và quyền đúng. Trong pipeline có ghi log, phải giữ **exit code thực** của `xcodebuild`, không che bằng `|| true` hoặc pipeline `tee` trả success của command cuối. Sau archive, kiểm tồn tại file **thực**, UUID, dSYM, entitlements, product version và quyền upload.

### 5.4. Kiểm đường dẫn archive thay vì đoán tên

Cấu trúc minh họa (có thể khác khi có extensions/frameworks):

```text
out/
  FieldJournal-A.xcarchive/
    Info.plist
    Products/
      Applications/
        FieldJournal.app/
          FieldJournal
          Info.plist
          Frameworks/
            MediaDecoder.framework/
              MediaDecoder
          PlugIns/
            ShareExtension.appex/
              ShareExtension
    dSYMs/
      FieldJournal.app.dSYM/
        Contents/Resources/DWARF/FieldJournal
      MediaDecoder.framework.dSYM/
        Contents/Resources/DWARF/MediaDecoder
      ShareExtension.appex.dSYM/
        Contents/Resources/DWARF/ShareExtension
```

Các tên dSYM khác nhau theo target/vendor. Đừng tự tạo một dSYM rỗng để gate xanh nếu binary symbols chưa sinh; `dwarfdump --uuid` phải đọc được UUID slice và liên hệ tới image tương ứng.

### 5.5. Kiểm bản build, bundle ID và nhãn phân phối

Một số lệnh shell read-only minh họa:

```bash
ARCHIVE="./out/FieldJournal-A.xcarchive"
APP="$ARCHIVE/Products/Applications/FieldJournal.app"

/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' \
  "$APP/Info.plist"
/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' \
  "$APP/Info.plist"
/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' \
  "$APP/Info.plist"

codesign -dv --verbose=4 "$APP"
codesign -d --entitlements :- "$APP"
```

Những lệnh này cho biết **metadata bundle và code-signing identity**, **không** thay thế kiểm UUID/dSYM. Code signature hợp lệ không chứng minh dSYM khớp. Các output như team ID, bundle ID và entitlement values có thể nhạy cảm trong môi trường doanh nghiệp; chỉ lưu metadata tối thiểu, đúng quyền. Không nhúng credential hay private signing key vào lệnh/log.

### 5.6. Kiểm checksum archive/IPA/dSYM đúng boundary

Một pipeline nên ghi:

```text
sourceSHA: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
ciRunId: RUN-IOS-084
ciAttempt: 1
scheme/configuration: FieldJournal / Release
xcodeVersion/buildNumber: <actual values from trusted runner>
bundleId: com.example.fieldjournal.ios
marketingVersion: 2.4.0
bundleBuildNumber: 240107
archiveArtifactId: ARCHIVE-A-084
archiveChecksumManifest: <real checksums per file/archive>
ipaArtifactId: IPA-A-084
ipaSHA256: <actual 64-hex SHA-256>
symbolManifestId: DSYM-MANIFEST-A-084
binaryUUIDs: <per image and architecture>
distribution: TestFlight or App Store
storeBuildReceipt: <provider-generated identifier>
```

**Không dùng một hash duy nhất cho “toàn bộ thư mục” mà không định nghĩa cách archive/đóng gói.** Đối với thư mục, kiểm một manifest checksums theo files hoặc hash của file archive được tạo deterministic rõ ràng; binary SHA-256, IPA ZIP SHA-256 và dSYM DWARF checksum là **ba đối tượng khác nhau**. Re-sign/export/repack có thể làm IPA bytes thay đổi; xác định checksum sau bước biến đổi được duyệt.

### 5.7. Giữ dSYM ở kho có kiểm soát, không chỉ trong CI artifacts ngắn hạn

Một crash từ bản 2.4.0 có thể được báo **nhiều tuần/tháng sau** khi các users lâu không mở app quay lại; nếu CI chỉ giữ artifact 7–14 ngày, mapping UUID→source line có thể mất. Cần:

- Inventory release binaries vẫn được dùng/support.
- Lưu đúng dSYM mỗi version/build/UUID, kể cả extensions/frameworks do tổ chức quản.
- Kho có encrypted storage, access controls, retention và audit downloads.
- Bản backup/khôi phục khi CI provider xóa job artifacts.
- Quyền tách giữa người xem symbolized frames và người được tải toàn bộ dSYM.
- Không lưu private signing keys, `.p12`, App Store Connect `.p8` cùng bundle symbols.
- Chính sách xóa khi hết hạn phục vụ/đã được phép, cân nhắc yêu cầu điều tra/sự cố.

dSYM có thể chứa **symbol names, source paths, debug metadata** nhạy cảm về kiến trúc nội bộ; không coi nó là public artifact vô hại chỉ vì không chứa private signing key.

## 6. Kiểm UUID giữa binary và dSYM bằng công cụ Xcode

### 6.1. Lệnh quan trọng nhất: `dwarfdump --uuid`

```bash
ARCHIVE="./out/FieldJournal-A.xcarchive"
APP="$ARCHIVE/Products/Applications/FieldJournal.app"
BIN="$APP/FieldJournal"
DSYM="$ARCHIVE/dSYMs/FieldJournal.app.dSYM"

# Mach-O UUID for each architecture found in the executable:
xcrun dwarfdump --uuid "$BIN"

# UUID embedded in the dSYM's DWARF binary:
xcrun dwarfdump --uuid "$DSYM"
```

Fixture output mô phỏng:

```text
UUID: 11111111-2222-3333-4444-555555555555 (arm64)
  FieldJournal.app/FieldJournal

UUID: 11111111-2222-3333-4444-555555555555 (arm64)
  FieldJournal.app.dSYM/Contents/Resources/DWARF/FieldJournal
```

Đầu ra trên **không được lấy từ terminal thật**. Tại release gate, kiểm:

1. UUID của executable chính trong archive.
2. UUID của dSYM tương ứng, **cùng architecture**.
3. Image name/target: app, extension hay framework; tránh trùng tên.
4. UUID trong crash report khi có sự cố.
5. CI artifact digest/manifest để liên kết UUID với **release đã submit**.

### 6.2. Kiểm cả framework và extension

```bash
ARCHIVE="./out/FieldJournal-A.xcarchive"
APP="$ARCHIVE/Products/Applications/FieldJournal.app"

xcrun dwarfdump --uuid \
  "$APP/Frameworks/MediaDecoder.framework/MediaDecoder"
xcrun dwarfdump --uuid \
  "$ARCHIVE/dSYMs/MediaDecoder.framework.dSYM"

xcrun dwarfdump --uuid \
  "$APP/PlugIns/ShareExtension.appex/ShareExtension"
xcrun dwarfdump --uuid \
  "$ARCHIVE/dSYMs/ShareExtension.appex.dSYM"
```

Nếu framework dSYM được vendor giao riêng, path có thể không nằm dưới `archive/dSYMs`; phải có mapping/vị trí trong artifact inventory. Cũng không được giả ShareExtension dSYM tồn tại nếu target/project không sinh nó. Một extension crash có **process name và bundle ID khác app chính**; crash collection và filter theo application/extension cần phù hợp.

### 6.3. Cùng tên, khác UUID phải coi là mismatch

```text
REQUIRED:
  image=FieldJournal/arm64
  crashUUID=11111111-2222-3333-4444-555555555555

AVAILABLE:
  dSYM A = 11111111-2222-3333-4444-555555555555 (arm64)
  dSYM B = 99999999-AAAA-BBBB-CCCC-DDDDDDDDDDDD (arm64)

ACCEPT:
  dSYM A

REJECT:
  dSYM B, even if filename, bundle ID, build number or source SHA match
```

Không sửa UUID trong manifest để “khớp” một dSYM khác. Không symbolicate bằng nearest build, không chép function names đoán được vào báo cáo như kết quả tool.

### 6.4. Lỗi chỉ có dSYM của simulator

Simulator thường có architecture/target SDK khác thiết bị phân phối, và debug build có UUID khác archive release. Kiểm dSYM lấy từ **đúng device Release archive**, không chỉ tìm file tên `FieldJournal.app.dSYM` trong DerivedData rồi dùng. Dù simulator hiện đại trên Apple Silicon có thể dùng arm64, **trùng architecture chưa đủ**, vẫn phải so UUID và build identity.

### 6.5. Kiểm architecture và slice

Lệnh bổ trợ:

```bash
ARCHIVE="./out/FieldJournal-A.xcarchive"
BIN="$ARCHIVE/Products/Applications/FieldJournal.app/FieldJournal"

file "$BIN"
lipo -info "$BIN"
xcrun dwarfdump --uuid "$BIN"
```

Các image có thể chứa một hoặc nhiều slices. Crash sample dùng `arm64` thì resolver phải có UUID/symbols của chính slice tương ứng; dSYM `arm64e` với UUID khác không được lấy làm thay thế chỉ vì cả hai là ARM64 family. Cần kiểm report image metadata/architecture thực của incident.

## 7. Hiểu crash report iOS trước khi symbolicate

### 7.1. Những nguồn report thường gặp

| Nguồn | Giá trị | Giới hạn |
|---|---|---|
| Xcode Organizer crash diagnostics | Apple-collected crash reports liên quan apps/builds có quyền | Quyền/độ trễ/mức đầy đủ có thể thay đổi |
| App Store Connect/Apple diagnostics views | Build/release context và crash/vitals tùy khu vực sản phẩm | Không phải log realtime hoàn chỉnh |
| TestFlight feedback/crash reports | Tester reports, thiết bị/build/circumstances | Không tự đại diện production population |
| Device Analytics/Diagnostic Logs | Báo cáo hệ thống từ device được phép | Cần quyền/consent và lọc PII |
| Xcode Devices and Simulators | Logs của thiết bị test đã kết nối/phê duyệt | Không phải users production |
| Crash SDK bên thứ ba | Báo cáo exception, stack, breadcrumbs, aggregates | SDK init, consent, sampling, networking, vendor processing |
| MetricKit | Performance/diagnostic payloads được OS cung cấp cho app theo API/hỗ trợ | Không bảo đảm tức thì/toàn bộ incidents |
| Server/support | Request failures, báo cáo người dùng, session correlation | Không thay raw native stack hoặc OS reason |

Không một nguồn nào mặc định cho **100% mọi crash trên mọi máy ngay tức thì**. Nếu nguồn Apple và crash SDK ghi số khác, cần đối chiếu **metric definitions, population, build filters, thời gian, sampling và collection consent**, không lấy một số chia một mẫu số từ nguồn khác.

### 7.2. Cấu trúc một báo cáo

Một crash report thường cho phép tìm:

- App/process identifier, executable/bundle, app version và build.
- Crash time/OS/device model/architecture (theo mức dữ liệu có).
- **Exception type, exception codes, termination reason** và triggered/crashed thread.
- Thread backtraces (symbolicated hoặc raw addresses).
- **Binary images** với load addresses, sizes, UUID, paths/image names.
- Parent process, launch information, app state và các diagnostics bổ sung tùy format.
- Thông tin privacy-sensitive có thể cần scrub trước khi chia sẻ.

Apple có nhiều định dạng (ví dụ `.ips` là cấu trúc JSON hoặc biến thể với metadata; `.crash` kiểu văn bản). Không giả mọi `.ips` đều có schema field names giống nhau xuyên iOS/Xcode releases.

### 7.3. JSON chuẩn hóa mô phỏng, KHÔNG phải raw Apple `.ips` schema

```json
{
  "schema": "synthetic-normalized-crash-v1",
  "crashId": "CR-084-A",
  "bundleId": "com.example.fieldjournal.ios",
  "appVersion": "2.4.0",
  "buildNumber": "240107",
  "process": "FieldJournal",
  "architecture": "arm64",
  "exceptionCategory": "EXC_BAD_ACCESS",
  "triggeredThread": 0,
  "image": "FieldJournal",
  "imageUUID": "11111111-2222-3333-4444-555555555555",
  "imageLoadAddress": "0x100000000",
  "programCounter": "0x1000012A0",
  "imageOffset": "0x12A0",
  "distribution": "TestFlight",
  "hasSymbols": false,
  "diagnosticPayloadSanitized": true,
  "isSynthetic": true
}
```

Đây là **dạng tổng hợp do bài học tự định nghĩa**, không phải payload có thể nạp thẳng vào Apple/Crashlytics/MetricKit. Trường `EXC_BAD_ACCESS` chỉ là loại exception giả trong fixture, **không xác nhận** đúng lỗi `NOTE-084`. Khi xử lý report thực, parse schema đúng version, kiểm giá trị với raw report và tránh mất thông tin khi chuẩn hóa.

### 7.4. Exception và termination reason không thay cho root cause

| Dấu hiệu | Có thể gợi ý | Không được suy |
|---|---|---|
| `EXC_BAD_ACCESS` | Truy cập vùng nhớ không hợp lệ/lỗi native bridge/race | Mọi lỗi chắc do use-after-free |
| `SIGABRT`/abort | Assertion/fatalError/termination | Luôn do một dòng source duy nhất |
| `EXC_CRASH` + termination code | Process đã bị terminate theo điều kiện cụ thể | Không cần đọc termination reason |
| Watchdog termination | App quá lâu ở một phase/hành vi cụ thể | Mọi watchdog đều do CPU 100% |
| Jetsam/OOM/memory pressure | OS giải phóng process do bộ nhớ/ưu tiên | Luôn có Swift exception stack đầy đủ |
| Hang metric | UI responsiveness giảm | Mọi hang đều là crash |
| Background task expiration/termination | Hệ điều hành hạn chế/đóng process | Công việc sync chắc đã thất bại vĩnh viễn |

Một số trường hợp app bị user force-quit, system termination hoặc memory pressure **không có crash stack giống EXC_BAD_ACCESS**. Phải xem OS diagnostic category và app lifecycle trước khi đưa tất cả vào mẫu số “crashes” hoặc tuyên bố lỗi mã.

### 7.5. Crashed thread không phải luôn là nơi bắt đầu lỗi

Một thread có thể crash trong `libsystem_kernel`/`libswiftCore` do một invariant bị vi phạm ở code khác. Với Swift concurrency, task có thể tiếp tục sau khi view owner biến mất, callback chạm dữ liệu sai account, hoặc native image decoder giải phóng memory sai. Cần xem:

1. Full triggered-thread stack và các threads liên quan.
2. Exception/termination reason; thread state/registers nếu có.
3. App/extension/third-party frames và image UUID tương ứng.
4. Các breadcrumbs/event timings **đã scrub**.
5. Version-specific changes và migration paths.
6. Reproduction trong release-like build.

**Không nói “frame 0 thuộc Apple framework nên lỗi chắc của Apple”**. Symbolicated frames là dữ kiện, không thay điều tra causal chain.

## 8. Symbolication từng frame: từ địa chỉ tới function và source line

### 8.1. Vì sao có ASLR và “slide”?

ASLR (Address Space Layout Randomization) có thể làm địa chỉ nạp runtime của image khác địa chỉ liên kết/biên dịch. Vì vậy hai thông tin đều quan trọng:

- **Runtime load address (image base):** image đã nạp vào process ở đâu theo report.
- **Instruction address/PC:** địa chỉ của instruction liên quan frame.
- **Image offset:** theo mẫu report, thường là một offset tương đối với image base.
- **Mach-O UUID/architecture:** xác định binary thực để dịch offset thành symbol.
- **Slide/mapping:** các điều chỉnh địa chỉ cần thiết theo binary và report format.

Trong fixture, image base `0x100000000` và PC `0x1000012A0` có hiệu `0x12A0`. Nhưng `0x12A0` **không phải mặc định là file offset**; không dùng nó tìm trực tiếp byte thứ 4768 trong IPA rồi khẳng định đó là instruction. Tool đọc Mach-O load commands/segments để diễn giải.

### 8.2. Dùng `atos` với đúng file và địa chỉ

Ví dụ chạy trên máy macOS có bộ Xcode phù hợp (không thực thi trong bài):

```bash
ARCHIVE="./out/FieldJournal-A.xcarchive"
DWARF="$ARCHIVE/dSYMs/FieldJournal.app.dSYM/Contents/Resources/DWARF/FieldJournal"

# The synthetic crash reports an arm64 image base and frame PC.
xcrun atos \
  -arch arm64 \
  -o "$DWARF" \
  -l 0x100000000 \
  0x1000012A0
```

`-l` nhận địa chỉ nạp theo ngữ cảnh của image; tham số cuối là **instruction address** trong runtime address space, **không** phải phiên bản app, số crash hay hash. Không nhầm `-l 0x100000000` với `-l 0x12A0`; những sai lệch này có thể làm symbolication thất bại hoặc cho kết quả không liên quan.

Đầu ra đúng **không được bịa** khi chưa có Mach-O/dSYM bytes thật. Kết quả kỳ vọng kiểm thử là “tool trả symbol/function hợp lý, liên kết chính xác UUID và frame address”; line number phụ thuộc DWARF/optimization. Bài **không khẳng định** địa chỉ `0x1000012A0` tương ứng `NoteStore.swift:184`.

### 8.3. Không ép dSYM sai UUID

```text
Crash frame:
  image=FieldJournal
  arch=arm64
  uuid=11111111-2222-3333-4444-555555555555

dSYM B:
  image=FieldJournal
  arch=arm64
  uuid=99999999-AAAA-BBBB-CCCC-DDDDDDDDDDDD

decision:
  SYMBOL_MISMATCH
  do not publish source-line conclusion
  search artifact inventory for exact UUID
```

Ngay cả khi chạy `atos` trên dSYM B và nhận một tên hàm, đó có thể là mapping **không đáng tin**. Cần kiểm UUID **trước** khi dùng kết quả tool làm chứng cứ. Có thể gặp dSYM có tên image tương tự, bundle ID giống và build number giống nhưng build output khác.

### 8.4. Framework frame cần framework dSYM

Fixture crash tại `MediaDecoder.framework`:

```text
Process: FieldJournal
Binary image for frame: MediaDecoder.framework/MediaDecoder
Image UUID: AAAA1111-BBBB-2222-CCCC-333333333333
Architecture: arm64
Frame: MediaDecoder + offset 0x1F40 (synthetic)
```

Không thể lấy dSYM `FieldJournal.app.dSYM` có UUID app `11111111…` để giải frame `MediaDecoder`. Phải tìm symbol bundle của **framework image** có UUID `AAAA1111…`, từ archive hoặc vendor. Nếu framework được liên kết tĩnh, frame có thể nằm **trong image app**; phân loại theo crash report binary images, không chỉ tên package dependency.

### 8.5. Swift mangling và demangling

Swift symbol names có thể ở dạng mangled, ví dụ tên dài bắt đầu bằng ký hiệu đặc trưng của compiler. Xcode/`atos` hoặc crash services có thể hiển thị tên đã demangle. Khi có tên mangled thật:

```bash
# Example: feed an ACTUAL mangled Swift symbol produced by your build.
# No real symbol string is provided in this lesson.
printf '%s\n' '<MANGLED_SWIFT_SYMBOL_FROM_REAL_REPORT>' \
  | xcrun swift-demangle
```

**Demangle chỉ đổi tên biểu tượng**, không thay UUID matching hoặc cung cấp line numbers từ không khí. Không in raw function arguments/custom telemetry chứa dữ liệu khách hàng. Generic specialization và compiler optimizations có thể làm backtrace khó đọc; cần source/release build context.

### 8.6. Tối ưu hóa, inline và tail calls

Trong release optimization:

- Một hàm có thể được inline vào caller và không xuất hiện như frame độc lập.
- Compiler có thể bỏ biến/local debugging metadata.
- Một địa chỉ có thể được báo theo location gần instruction, line mapping không trực giác.
- Swift generics/concurrency thậm chí tạo nhiều generated functions.
- Tail-call optimizations có thể làm thay đổi call stack.
- Binary stripped vẫn có thể symbolicate với external dSYM chính xác.

Vì vậy tiêu chí **“100% mọi frame đều hiện dòng Swift”** thường không thực tế. Gate cần bảo đảm **các app/framework images quan trọng có dSYM hợp lệ**, sample symbolication hoạt động trong phạm vi toolchain, và những frame còn raw được ghi rõ lý do.

### 8.7. Khi dùng `atos` trên address của image khác

```text
Wrong:
  PC belongs to MediaDecoder.framework
  -o points to FieldJournal.app.dSYM
  -l uses FieldJournal executable load address

Correct:
  identify image containing PC from crash report
  verify its UUID and architecture
  choose the corresponding dSYM DWARF binary
  choose that image's load address
  pass the PC for the same image
```

Nếu frame offset nằm ngoài image range, image list không đầy đủ hoặc crash data malformed, dừng và tìm report gốc. Không dùng nearest image vì “nghe có vẻ hợp lý”.

### 8.8. Kiểm đường dẫn source trong debug information

dSYM có thể lưu source paths từ CI runner như `/Users/ci/agent/work/.../NoteStore.swift`. Những paths:

- Có thể hỗ trợ điều tra build/revision.
- Có thể chứa project/username/host metadata nhạy cảm.
- **Không** có nghĩa source file đang tồn tại trên máy người điều tra.
- Không tự chứng minh source mới nhất trên branch giống source lúc archive.

Muốn xem line code, checkout **đúng tested Git SHA** hoặc symbol source index được tổ chức quản lý. Không tự lấy `main` hiện tại rồi ghép line numbers của build cũ.

## 9. Apple/Xcode diagnostics, TestFlight và crash SDK bên thứ ba

### 9.1. Luồng lấy report từ người dùng thật

```mermaid
flowchart TD
  A["Device with distributed iOS build"] --> B{"Diagnostic source and consent available?"}
  B -->|"Apple path"| C["Apple diagnostic collection/aggregation"]
  B -->|"Third-party SDK path"| D["SDK capture and upload when permitted"]
  B -->|"Device/test path"| E["Authorized device diagnostic export"]
  C --> F["Xcode Organizer / provider interface"]
  D --> G["Vendor issue dashboard"]
  E --> H["Sanitized .ips/.crash report"]
  F --> I["Check build/version/images/UUID"]
  G --> I
  H --> I
  I --> J["Find exact dSYM per image"]
  J --> K["Symbolicate; classify reason and severity"]
  K --> L["Reproduce on device, fix and verify"]
```

Không có đường tự động bảo đảm mọi crash sẽ xuất hiện ở F, G hoặc H. Người dùng có thể tắt chia sẻ diagnostics, app offline, SDK chưa init, hệ thống tổng hợp trễ; loại lỗi (jetsam/watchdog) cũng ảnh hưởng report content.

### 9.2. Xcode Organizer phải lọc đúng app/build

Khi truy cập diagnostics được Apple cung cấp:

1. Đăng nhập team/account có quyền hợp lệ với app được phát hành.
2. Xác định bundle ID và đúng app/store account.
3. Chọn **version/build** hoặc filter mà Xcode/Organizer hỗ trợ.
4. Xem crash issue, device/OS, report time và availability.
5. Kiểm triggered thread, exception/termination reason và binary image UUID.
6. Xác minh symbols trong IDE hoặc sử dụng dSYM của release nếu cần.
7. Ghi báo cáo tối thiểu đã scrub, không chia sẻ toàn bộ diagnostics công khai.

**Organizer không phải realtime SLA**. Không nhìn thấy issue chưa chứng minh crash không xảy ra; cũng không chứng minh build khác nhau chỉ vì cùng marketing version được nhóm vào một hiển thị.

### 9.3. TestFlight feedback có những khác biệt quan trọng

- Tester population có thể nhỏ, kỹ thuật hơn và dùng app nhiều theo workflow kiểm thử.
- Một người dùng internal tester có thể bật developer logs/debug route khác production.
- Build trên TestFlight có build number cụ thể; những builds khác phải phân biệt.
- App extensions/entitlements/capabilities có thể phát sinh issue khi signing/export.
- Feedback gồm bước tái hiện người dùng cung cấp, **không tự là crash stack chuẩn**.
- Crash chỉ xảy ra khi process background bị OS đóng có thể cần xem device diagnostics/MetricKit.
- Một TestFlight build thành công **không đủ** suy crash-rate của App Store production.

Khi dùng cùng archive hoặc phân phối từng binary khác nhau, cần kiểm **actual executable UUID** của bản đã cài. Không khẳng định TestFlight và App Store có bytes/UUID luôn tương đương nếu một bên được rebuild hoặc export theo workflow khác.

### 9.4. Crash SDK: upload symbols không chỉ là “file tồn tại”

Một quy trình có thể như sau:

```text
Trusted release archive:
  dSYMs -> validate UUID manifest
          |
          v
Upload via vendor's supported CLI/API
          |
          v
Check upload response and processing status
          |
          v
Verify vendor knows UUIDs for app/framework images
          |
          v
Process synthetic/sample report (where supported)
          |
          v
Keep vendor project/app/build mapping and audit
```

**Không xem exit code 0 của upload tool là bằng chứng mọi frame đã symbolicate**. Vendor có thể nhận zip nhưng xử lý async, chỉ index một số architectures, hoặc symbols gắn nhầm project. Lưu tool version, dSYM UUIDs, upload receipt, processing state và release identity. Dừng/alert khi symbol bundle required bị thiếu hoặc không được index.

### 9.5. Data source rates không cộng gộp tùy tiện

Một dashboard Apple cho 12 reports, crash SDK cho 15 reports và support nhận 4 tickets **không có nghĩa 31 crashes độc lập**. Có thể cùng một crash được nhiều nguồn ghi, có sampling/consent, duplication và definitions khác nhau. Không cộng chúng vào một denominator “daily users” không cùng nguồn.

Thiết kế hai loại báo cáo:

| Phục vụ | Dữ liệu | Cách dùng |
|---|---|---|
| **Issue triage** | Crash signature, exception, UUID, frame, OS/device, breadcrumbs có scrub | Tìm nguyên nhân, fix |
| **Quality monitoring** | Aggregate crashes/crash-free users/sessions theo định nghĩa từng nguồn | Đánh giá rollout/trends, kèm uncertainty |

Hãy ghi rõ metric source, as-of timestamp, time window và bộ lọc version/build. Không dùng số issue count để suy người dùng bị ảnh hưởng khi mỗi user có thể bị nhiều lần.

### 9.6. Apple crash symbolication và nguồn legacy

Đối với các sản phẩm dùng build đời cũ hoặc các công cụ khác, quy trình download symbols từ App Store Connect/Xcode có thể khác. **Không viết runbook phụ thuộc vào menu “Download dSYMs” luôn tồn tại hoặc vào bitcode mặc định.** Cách bền là lưu archive/UUID manifest do CI tạo, đối chiếu crash UUID của actual distribution, xem provider có symbols bổ sung hay không theo toolchain, và giữ đường dự phòng khi Apple UI thay đổi.

## 10. iOS diagnostics ngoài crash: watchdog, Jetsam, hang và MetricKit

### 10.1. Khi app biến mất nhưng không có EXC_BAD_ACCESS

“Ứng dụng tự đóng” theo mô tả người dùng có thể thuộc:

- Crash với exception/invalid memory access.
- Fatal error/uncaught exception tạo stack.
- OS terminate do **watchdog** (ví dụ khởi động/ứng dụng không đáp ứng đúng hạn trong context nhất định).
- Jetsam vì **memory pressure**; không phải luôn có stack exception bình thường.
- Người dùng force-quit; không mặc nhiên là app bug.
- OS reclaim process nền theo chính sách; đây có thể là hành vi vòng đời bình thường.
- App được hệ thống restart/không được resume do background processing.
- UI hang khiến người dùng nghĩ app crash nhưng process vẫn sống.

Trước khi chẩn đoán, xác định process death reason/diagnostic class và timeline. Một “0 crash event” từ SDK có thể vẫn đi kèm Jetsam/hang khiến UX rất xấu.

### 10.2. So sánh loại chẩn đoán

| Trường hợp | Dấu hiệu | Tìm bằng chứng | Đề phòng |
|---|---|---|---|
| Swift fatalError/assertion | Signal/abort và stack ở error path | Exception reason, symbolicated crash | Không gọi mọi abort là OS bug |
| Obj-C uncaught exception | Exception name/reason, call stack | Apple report, exception tracker khi hợp lệ | Không bỏ qua init/runtime bridge |
| Native memory fault | `EXC_BAD_ACCESS`/SIGSEGV thường gặp | Thread state, UUID, C/C++/Swift frames | Address sanitizer chỉ hỗ trợ test, không production |
| Watchdog | Termination reason liên quan watchdog | OS diagnostics, launch/background timeline | Không suy deadline OS thành SLA cố định |
| Jetsam/memory | Memory pressure, termination/process exit | Device logs, memory diagnostics/MetricKit | Có thể thiếu triggered crash thread |
| Main-thread hang | UI freeze dài | Hang diagnostics/performance profiling | Một hang không phải crash count |
| Background expiration | OS chấm dứt tác vụ được cấp thời gian hữu hạn | BGTask expiration, URLSession state, logs | Không đồng nhất với user-visible crash |
| Force-quit bởi người dùng | User action/lifecycle | Repro steps, session continuity | Không xếp mặc định vào bug severity |

Sự phân loại phụ thuộc vào OS version/report provider; không dựa một string duy nhất mà bỏ qua các phần khác của diagnostics.

### 10.3. Đặc điểm Jetsam/OOM trong app xử lý ảnh

Ứng dụng hiện trường có thể mở 30 ảnh full-resolution, giữ nhiều `UIImage` trong cache, hoặc decode bitmap trên main thread. Trên thiết bị RAM thấp, OS có thể giải phóng process khi memory pressure cao mà **không tạo stack giống một crash Swift**.

Các bằng chứng có ích:

- Peak memory/footprint (nếu nguồn cung cấp), app background/foreground state.
- Đường đi ảnh/codec/size, device model/OS.
- Cache retention, image downsampling và concurrency.
- MetricKit memory metrics hoặc device Instruments trên môi trường kiểm thử.
- Jetsam/diagnostic reports có quyền và privacy review.

Không log raw ảnh/EXIF/location để “chứng minh ảnh lớn”. Dùng fixture ảnh synthetic cùng dimensions/format và metadata về kích thước.

### 10.4. UI hang: frame đã symbolicate chưa đủ

Một report về hang có thể chỉ ra call stack đang chặn main thread, nhưng nguyên nhân có thể là:

- IO/SQLite/migration chạy đồng bộ trên main.
- Decode ảnh lớn trong `viewDidAppear` hoặc `body` SwiftUI path.
- Deadlock giữa lock/queue hoặc semaphore đợi network.
- Swift concurrency code dùng blocking call sai context.
- Layout/accessibility/rendering làm work quá lâu.

Đo trên thiết bị thật trong release-like configuration, dùng signposts/Time Profiler/Hangs/diagnostics được hỗ trợ; không chỉ chạy UI test simulator rồi kết luận App Store build không hang.

### 10.5. MetricKit là nguồn bổ trợ, không phải giải pháp thần kỳ

MetricKit cung cấp cơ chế hệ thống chuyển **metric/diagnostic payloads** tới ứng dụng theo OS availability (ví dụ crash/hang-related diagnostics và metrics hiệu năng/bộ nhớ ở các bản iOS hỗ trợ). Tùy version, payload được thu và gửi bất đồng bộ, **không tức thời**, không phải bảo đảm mọi thiết bị/vụ việc đều có payload. Không giả một report sẽ tới ngay trong cùng launch session.

Swift mẫu thiết lập subscriber trong app có support API tương ứng:

```swift
import Foundation
import MetricKit

final class AppMetricSubscriber: NSObject, MXMetricManagerSubscriber {
    func didReceive(_ payloads: [MXMetricPayload]) {
        // Example only: inspect aggregate metrics on a trusted path.
        // Do not dump raw payloads with user data to public logs.
        for _ in payloads {
            // Queue a privacy-reviewed aggregation if permitted.
        }
    }

    func didReceive(_ payloads: [MXDiagnosticPayload]) {
        for _ in payloads {
            // Classify supported diagnostics: crash, hang, CPU, etc.
            // Forward only approved/sanitized fields with build identity.
        }
    }
}

final class AppMetricsRegistrar {
    private let subscriber = AppMetricSubscriber()

    func register() {
        MXMetricManager.shared.add(subscriber)
    }

    func unregister() {
        MXMetricManager.shared.remove(subscriber)
    }
}
```

Đoạn Swift này là **minh họa chưa biên dịch**, cần đối chiếu deployment target, API availability, supported payload classes và vòng đời subscriber trong dự án thật. Đối tượng registrar phải được giữ sống phù hợp vòng đời; không instantiate rồi giải phóng ngay. **Không đưa raw metric/diagnostic payload, logs chứa user identifiers, notes hoặc tokens** lên server nếu chưa có privacy/consent basis.

### 10.6. MetricKit không thay Crashlytics hoặc Xcode Organizer

| Nguồn | Phù hợp để | Không thể tự chứng minh |
|---|---|---|
| MetricKit | OS-level metrics và diagnostics trong phạm vi availability | Real-time completeness của mọi crash |
| Xcode Organizer | Apple crash diagnostics theo app/build/provider data | Mọi lỗi ngoài OS Apple data collection |
| Crash SDK | Issues/stacks, breadcrumbs và nonfatal signals từ SDK | Process death trước SDK init, mọi Jetsam |
| Instruments/device lab | Reproduce/profiling memory/cpu/hangs | Production population rate |
| Backend | Sync/API failures, server receipts | Native program counter/source line |
| Support | User journey, data-loss reports | Thống kê không thiên lệch |

Kết hợp nguồn để hiểu **điều xảy ra với người dùng**, không chỉ tăng số dashboard. Nếu thiếu một nguồn, báo `UNKNOWN/NOT_OBSERVED` với lý do, không tự chuyển thành `PASS`.

## 11. Kiểm dSYM và crash diagnostics trong CI/CD của bản phân phối

### 11.1. Không chỉ “build succeeded”

Một release job có thể build/Archive/Export/Upload thành công nhưng dSYM chưa được giữ hoặc vendor symbol upload thất bại. CI nên có các gates độc lập:

| Gate | Bằng chứng cần | Fail mode |
|---|---|---|
| **Archive** | `.xcarchive` tồn tại, đúng target/scheme/configuration | Build không xong, tạo debug app |
| **Identity** | Bundle ID, version/build, signed app, tested Git SHA | Nhầm app/build |
| **Binary UUID** | UUID theo image/architecture từ Mach-O | Không có nguồn match |
| **dSYM UUID** | Tương ứng đủ images bắt buộc | Missing/mismatch dSYM |
| **DWARF usable** | dSYM đọc được và có debug info cần thiết | Trống, corrupt, wrong content |
| **Artifact integrity** | Immutable ID/checksum và trusted provenance | Thay file sau duyệt |
| **Vendor upload** | Gửi đúng bundle, response và processing status | Upload thất bại/index chậm |
| **Sample symbolication** | Frame thử có source mapping trong phạm vi hợp lý | Resolver không hiểu UUID/format |
| **Distribution** | IPA/store upload receipt đúng app/build | Upload bị chặn/nhầm bản |
| **Retention** | Archive/dSYMs được giữ đủ thời hạn hỗ trợ | Không điều tra được crash cũ |

Một số gates có thể chạy song song; **store upload không được coi là hoàn tất đầy đủ chứng cứ crash diagnostics** nếu dSYM bắt buộc đang missing. Team cần quyết định mức độ nghiêm trọng và có owner cho ngoại lệ; không chuyển tất cả `UNKNOWN` thành `PASS`.

### 11.2. Build matrix và đường dẫn artifact

Đặt danh tính rõ ràng:

```text
Release:
  id: IOS-REL-084
  platform: ios
  project: FieldJournal
  scheme: FieldJournal
  configuration: Release
  destination: generic/platform=iOS
  bundle: com.example.fieldjournal.ios
  marketingVersion: 2.4.0
  buildNumber: 240107
  testedSHA: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  ciRun/attempt: RUN-IOS-084/1

Expected outputs:
  archive: ARCHIVE-A-084
  app Mach-O: FieldJournal
  app dSYM: FieldJournal.app.dSYM
  framework dSYMs: each required image
  archive checksum manifest: immutable
  IPA: signed export file with separate SHA-256
```

Không giả `2.4.0 (240107)` là duy nhất toàn bộ tổ chức: app khác vẫn có thể cùng build number. Kho dSYM nên index theo **bundle/team + binary image + UUID + arch + release artifact/run ID**.

### 11.3. Workflow xác minh theo bước

```mermaid
flowchart TD
  A["Trusted Xcode archive job"] --> B{"Archive + app binary exist?"}
  B -->|"No"| X["FAIL build evidence"]
  B -->|"Yes"| C["Collect Mach-O UUID per image/arch"]
  C --> D["Find matching dSYM and UUID"]
  D --> E{"Every required image matched?"}
  E -->|"No"| Y["BLOCK release / investigate missing symbols"]
  E -->|"Yes"| F["Record SHA-256 / immutable artifact IDs"]
  F --> G["Archive dSYMs in access-controlled storage"]
  G --> H["Upload symbols to crash provider"]
  H --> I{"Provider processing / matching verified?"}
  I -->|"No"| Z["BLOCK or authorized exception with owner"]
  I -->|"Yes"| J["Approved export + TestFlight/App Store upload"]
  J --> K["Link store build receipt + symbols manifest"]
```

Điểm cần cân bằng: một số workflows upload IPA trước khi provider processing symbols xong vì vendor xử lý bất đồng bộ. Khi đó **release readiness status** cần hiển thị `SYMBOLS_PROCESSING`, có guardrail/hạn chờ và quyền quyết định riêng; không được báo “symbols verified” khi chưa xác minh.

### 11.4. Mẫu pseudocode kiểm manifest UUID

```text
function validateDistributionSymbols(archive, policy):
  images = scanMachOBinaries(archive.appAndExtensions)
  expected = policy.requiredCrashRelevantImages

  if images is empty: FAIL("NO_EXECUTABLE")

  for each image in images:
    for each architectureSlice in image:
      uuid = readLC_UUID(architectureSlice)
      record(imagePath, architecture, uuid)

      if image is systemImage:
        record("SYMBOLICATION_SOURCE_OS")
        continue

      if image has debug symbols embedded and policy allows:
        verifyUsability(architectureSlice)
        continue

      matching = findDSYMByExactUUIDAndArchitecture(uuid, architecture)
      if matching absent and image is required:
        FAIL("MISSING_DSYM", imagePath, uuid)
      if matching exists:
        verifyDWARFReadable(matching)
        recordDSYMChecksum(matching)

  writeImmutableManifest(
    testedSHA, archiveDigest, ipaDigestWhenExported,
    appBundleId, buildNumber, xcodeVersion, runAttempt,
    imageUUIDsAndSymbols, vendorUploadReceipts
  )
```

Đây là **pseudocode**, không phải lệnh shell runnable. Không bắt buộc mọi system framework có dSYM do team sản xuất; thiết kế policy theo **images do team/vendor kiểm soát và có thể nhận symbols**. Với một số prebuilt/static libraries, mapping image khác dynamic framework; inventory theo crash image thực.

### 11.5. Lệnh hash file để kiểm tính toàn vẹn

```bash
# On macOS, illustrative paths; do not substitute a filename for hash.
ARCHIVE="./out/FieldJournal-A.xcarchive"
DSYM_DWARF="$ARCHIVE/dSYMs/FieldJournal.app.dSYM/Contents/Resources/DWARF/FieldJournal"

shasum -a 256 "$DSYM_DWARF"

# Only after IPA export, for the actual exported file:
shasum -a 256 "./out/export/FieldJournal.ipa"
```

Checksum xác minh **bytes đúng artifact/reference**; checksum dSYM không thay cho UUID match, còn checksum IPA không thay cho App Store receipt. Dùng trusted manifest/immutable storage để bảo vệ cả expected values; attacker sửa được cả file và manifest có thể qua phép so sánh cùng một trust boundary.

### 11.6. Crash SDK upload symbols thất bại

Một số nguyên nhân:

- dSYM upload step chỉ chạy khi mọi tests PASS, nên mất logs/symbols khi release job fail giữa chừng.
- Vendor credential/token hết hạn hoặc scope sai project.
- Upload zip có dSYM sai architecture hoặc thiếu frameworks.
- Vendor xử lý asynchronous, CI không đợi/verify result.
- Release app/build mapping ở vendor sai.
- Network timeout nhưng server đã nhận, retry tạo duplicate/processing confusion.
- Tool version/API thay đổi, script cũ không báo lỗi đúng.

Quy trình phục hồi:

1. Không công khai secret/token trong logs hoặc screenshots.
2. Kiểm dSYM UUID từ archive gốc và crash binary image trước.
3. Kiểm vendor project/team/app mapping và upload receipt.
4. Nếu retry, dùng same exact immutable dSYM artifact, tránh rebuild để lấy symbol thay thế.
5. Xác minh post-processing/report function resolution nếu vendor hỗ trợ.
6. Cập nhật state `SYMBOLS_VERIFIED` chỉ khi có bằng chứng; nếu không `UNKNOWN/BLOCKED`.

Không phải **upload failure** đồng nghĩa một crash thật đã xảy ra; đó là **observability readiness failure** có thể làm điều tra về sau khó khăn.

### 11.7. Symbols của frameworks do bên thứ ba cung cấp

Khi dùng XCFramework/SDK:

- Đối chiếu vendor version, checksum và binary architectures có trong app archive.
- Xác định thư mục chứa dSYM đi kèm XCFramework/binary distribution.
- Nếu vendor cung cấp separate dSYM package, lưu inventory và UUID của từng slice.
- Với static XCFramework, object code có thể liên kết vào app executable; kiểm crash report binary image.
- Không tự giả vendor luôn có full source-level DWARF: proprietary SDK có thể chỉ cho function-level symbols hoặc không cung cấp.
- Khi thiếu, ghi **symbolication gap** và vendor escalation contact; đừng dựng stack trace bịa.
- Hạn chế upload vendor symbols sang bên thứ ba nếu license/data handling không cho phép.

### 11.8. Quyền riêng tư và provenance cho symbols package

Một dSYM không trực tiếp chứa user photos nhưng có thể tiết lộ symbol names, source-path metadata, internal architecture. Do đó:

- Chỉ release CI/service và security/incident responders thích hợp được download.
- Vendor symbol upload phải qua tài khoản/project đúng, có audit và retention policy.
- Không commit dSYM/archives/derived data vào repo public.
- Không đưa dSYM cùng signing private keys trong một ZIP.
- Không public crash reports có stack function names gắn session identifiers.
- Lưu legal/third-party license handling, dùng checksum và at-rest encryption.

## 12. Release manifest và dashboard truy vết bản crash

### 12.1. Mẫu manifest minh họa

```yaml
schema: ios-distribution-diagnostics-demo-v1
releaseId: IOS-REL-084
application:
  bundleId: com.example.fieldjournal.ios
  marketingVersion: "2.4.0"
  buildNumber: "240107"
source:
  testedSha: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  ciRunId: RUN-IOS-084
  ciRunAttempt: 1
  xcodeVersion: "<actual-Xcode-version>"
artifacts:
  archiveId: ARCHIVE-A-084
  ipaId: IPA-A-084
  ipaSha256: "<actual-64-hex-SHA256>"
  symbolManifestId: DSYM-MANIFEST-A-084
images:
  - name: FieldJournal
    architecture: arm64
    machoUuid: 11111111-2222-3333-4444-555555555555
    dSYMStatus: UUID_MATCHED
  - name: MediaDecoder
    architecture: arm64
    machoUuid: AAAA1111-BBBB-2222-CCCC-333333333333
    dSYMStatus: UUID_MATCHED
distribution:
  channel: TestFlight
  storeReceipt: "<provider-receipt-if-uploaded>"
diagnostics:
  appleReportState: NOT_OBSERVED
  vendorSymbolUpload: NOT_RUN
  sampleSymbolication: NOT_RUN
```

Đây là **file YAML giáo trình**, không phải format Apple yêu cầu và không chứng minh upload đã xảy ra. Các giá trị chứa `<actual...>` là **mô tả trường bắt buộc** trong ví dụ, không phải placeholder để parser sản xuất mặc định chấp nhận. Khi triển khai thực, validate schema strict: thiếu digest/version/symbol UUID thì fail/review, không tự điền một giá trị giả rồi báo PASS.

### 12.2. Khóa nối incident tới artifact

```text
crashReport:
  bundleId + CFBundleVersion + binary image UUID
               |
               v
symbolsInventory:
  image name + architecture + exact Mach-O UUID
               |
               v
releaseManifest:
  tested SHA + CI run/attempt + archive + IPA checksum
               |
               v
distributionReceipt:
  team/app + TestFlight/App Store build + release stage
               |
               v
rootCause:
  source revision + mapping + reproduction + fix evidence
```

Đừng nối chỉ bằng `buildNumber` khi apps/schemes khác nhau; cũng đừng nối crash SDK bằng versionName nhưng bỏ UUID. Đôi khi report version/build thiếu hoặc bị obfuscate; đánh `UNMAPPED` và tìm evidence bổ sung.

### 12.3. Dashboard tối thiểu cho release health

| Khối | Cần hiển thị | Cảnh báo |
|---|---|---|
| Distribution | Bundle/build, archive ID, TestFlight/App Store state, rollout stage | Nhầm build |
| Symbol coverage | Matched UUIDs/arch; missing framework/extension dSYMs | Symbol gap |
| Report data | Source, latest complete timestamp, sample size, device/OS | Trễ/thiếu dữ liệu |
| Crash issues | Exception category, affected users/sessions theo nguồn, top signatures | Spike theo build |
| Non-crash diagnostics | Watchdog, Jetsam, hang, app exit | “0 crash” nhưng UX xấu |
| User journey | Note/photo restore, offline sync, permission flow | Lỗi dữ liệu im lặng |
| Release gate | Hold/continue/hotfix, owner, approval, incident | Không có quyết định |
| Evidence | CI run, source SHA, IPA checksum, UUID manifest, upload receipt | Không truy nguồn |

Một dashboard chỉ có số crash events mà không ghi **source/definition/window/build/UUID coverage** có nguy cơ dẫn đến kết luận sai. Nên hiển thị `UNKNOWN/NOT_RUN` khi chưa có evidence.

### 12.4. Một metric quan sát chỉ đúng trong phạm vi nguồn đo

Nếu Crash SDK báo 8 users có ít nhất một crash trong 1.600 valid active users (cùng source, cùng ngày) thì tỷ lệ synthetic:

\[
\frac{8}{1\,600}\times100\%=0{,}50\%.
\]

Nếu ngày khác có 30 affected users trên 2.000 active users:

\[
\frac{30}{2\,000}\times100\%=1{,}50\%.
\]

Chênh lệch tuyệt đối:

\[
1{,}50\%-0{,}50\%=1{,}00\ \text{điểm phần trăm},
\]

còn mức tăng tương đối:

\[
\frac{1{,}50-0{,}50}{0{,}50}\times100\%=200\%.
\]

Đây là **hai cửa sổ độc lập W1/W2** với cùng định nghĩa custom SDK metric trong **fixture**, không phải số liệu Apple/Xcode Organizer hoặc official crash rate. Không gọi “crash tăng 200 điểm phần trăm” hay cộng 8+30 thành unique affected users qua hai ngày nếu chưa dedupe.

### 12.5. Không biến symbolication thành một KPI vô nghĩa

“100% frames symbolicated” thường không phải chỉ số chính xác vì:

- System images và proprietary vendor frames khác chủ sở hữu.
- Optimized/inlined code có thể không có line mapping.
- Dữ liệu crash bị truncation hoặc privacy filtering.
- Jetsam/hang không nhất thiết có exception stack như crash.
- Một report có nhiều images; một image thiếu dSYM khiến partial.

KPI thực tế hơn:

1. **100% required app/extension binary images trong release có UUID inventory**.
2. **100% required dSYMs lưu được, match theo UUID/arch và được giải mã bởi tool** trong scope nội bộ.
3. Mọi missing vendor dSYM được ghi owner/mitigation.
4. Crash monitoring vendor upload có receipt, processing status khi cần.
5. Sample report thử được match và resolve ở mức phù hợp.
6. Incidents không thể symbolicate được báo rõ `SYMBOL_GAP` chứ không silently bỏ qua.

### 12.6. Cảnh báo phải gắn build identity chính xác

```text
ALERT (SYNTHETIC)
  releaseId: IOS-REL-084
  bundleId: com.example.fieldjournal.ios
  version: 2.4.0 (240107)
  imageUUID: 11111111-2222-3333-4444-555555555555
  metricSource: example-crash-sdk
  timeWindow: W2
  affectedActiveUsers: 30 / 2000 = 1.50%
  baselineW1: 8 / 1600 = 0.50%
  symbolStatus: APP_MATCHED / FRAMEWORK_CHECK_PENDING
  decision: INVESTIGATE; rollout action NOT_EXECUTED
```

Số 1,50% **không mặc nhiên vượt một ngưỡng chính thức của Apple**. Nhãn cảnh báo được dùng để minh họa cách ra quyết định có evidence; phải có policy riêng của dự án, severity, đủ sample, consent coverage, device cohorts và thời gian điều tra. Nếu là mất dữ liệu, phản ứng an toàn không cần chờ một tỷ lệ thống kê đẹp.

## 13. Runbook xử lý crash trên bản đã phân phối

### 13.1. Mục tiêu: xác định crash nào, binary nào, người dùng bị gì

Một incident triage đáng tin trả lời theo thứ tự:

1. **Ảnh hưởng:** người dùng bị thoát app, treo, mất bản nháp, mất ảnh hay phải đăng nhập lại?
2. **Nguồn:** report Apple, crash SDK, MetricKit, device hoặc support? Có consent/coverage/delay gì?
3. **Identity:** bundle ID, marketing version, build number, distribution channel, binary image UUID/arch.
4. **Symbols:** image/UUID nào đã match dSYM, image nào còn unresolved?
5. **Reason:** exception, signal, termination reason, triggered thread, background/foreground state.
6. **Reproduction:** OS/device/RAM, upgrade path, account permissions, camera/media/offline state.
7. **Containment:** có feature flag/server action/halt/phased release control đúng thẩm quyền không?
8. **Fix:** code, data migration, tests, archive/dSYM và release approval mới.
9. **Verification:** behavior tốt trên test devices và real distribution cohort, reports nhận đủ.
10. **Closure:** user-impact/data-integrity được xử lý, không chỉ issue marked resolved trong tracker.

Không mở đầu bằng “hãy gửi nguyên crash log chứa số điện thoại/ảnh” nếu chưa có cơ sở xử lý dữ liệu và secure channel phù hợp.

### 13.2. Phân loại severity trước khi đợi báo cáo đầy đủ

| Mức minh họa | Dấu hiệu | Hành động |
|---|---|---|
| **P0** | Mất dữ liệu offline trên diện rộng, lộ dữ liệu người dùng, lỗi xác thực nghiêm trọng | Contain ngay, bảo vệ người đã cài, incident command, store action theo policy |
| **P1** | Crash mỗi lần mở app trên nhóm thiết bị đáng kể, không thể truy cập công việc chính | Hold/halt expansion khi có quyền, triage/hotfix khẩn |
| **P2** | Crash lặp lại ở flow phụ, có workaround | Chặn tăng rollout tùy policy, fix và theo dõi |
| **P3** | Crash ít ảnh hưởng hoặc đã có workaround ổn định | Backlog có owner, không tự coi an toàn cho mọi nhóm |

Đây là **bảng severity gợi ý**, không phải quy định Apple. Một crash ít người bị ảnh hưởng nhưng **gây mất dữ liệu** có thể thuộc P0. Không đợi Apple crash count đủ cỡ mẫu mới kích hoạt containment khi có evidence nghiêm trọng.

### 13.3. Chuỗi xử lý symbol mismatch trong incident

```mermaid
flowchart TD
  A["Receive sanitized crash report"] --> B["Identify process and binary image"]
  B --> C["Read UUID, architecture, image base and PC"]
  C --> D{"Trusted dSYM with exact UUID/arch?"}
  D -->|"Yes"| E["Symbolicate using correct image and load address"]
  D -->|"No"| F["Find archive/store/vendor symbols by exact UUID"]
  F --> G{"Found and verified?"}
  G -->|"No"| H["SYMBOL_GAP: triage with partial evidence, escalate"]
  G -->|"Yes"| E
  E --> I["Verify result plausibility and debug info"]
  I --> J["Correlate source SHA, device/OS and affected workflow"]
  J --> K["Reproduce, fix, QA and monitor new build"]
```

**Không bỏ qua nhánh F/H:** việc thiếu symbols là một sự cố quan sát cần có owner, nhưng có thể vẫn phân loại severity và bảo vệ người dùng bằng thông tin khác. Tránh sửa đổi raw report để UUID “trông như” một file sẵn có.

### 13.4. Bước 1: xác thực crash report

- File không bị cắt/hỏng hoặc nhiễm thêm markup khi copy từ công cụ hỗ trợ?
- Crash timestamp và timezone có rõ không?
- Process/bundle ID là app chính hay extension?
- Version/build có trùng artifact đang điều tra không?
- Có thể report đến từ **TestFlight build khác** hoặc internal tool không?
- Architecture và binary images list đầy đủ không?
- Có chủng loại exception/termination reason không?
- Có thể report đã được symbolicated bởi vendor ở mức function nhưng thiếu dSYM source line?
- Mức độ nhạy cảm có cần redact trước khi chia sẻ không?

Nếu không chắc report thuộc V1, đặt `BUILD_UNKNOWN`; không tự gắn vào bản mới chỉ vì crash xảy ra sau ngày phát hành.

### 13.5. Bước 2: tìm archive và dSYM theo UUID

```text
Input:
  crash image UUID = 11111111-2222-3333-4444-555555555555
  architecture = arm64
  image name = FieldJournal

Search trusted artifact inventory:
  index by UUID + arch + app/team + image name
  -> ARCHIVE-A-084
  -> FieldJournal.app.dSYM in Archive A

Independent confirmation:
  dwarfdump --uuid distributed app image
  dwarfdump --uuid dSYM
  check release artifact/CI/store receipt mapping
```

Nếu không có archive A, kiểm CI artifact registry, retained release vault và vendor symbol storage; không build lại HEAD/main để giả đó là symbols. Nếu có dSYM match UUID nhưng không rõ nguồn, cần kiểm trusted provenance trước khi coi nó là release symbol.

### 13.6. Bước 3: symbolicate và đánh dấu độ tin cậy

Một báo cáo có thể ghi:

```text
Image: FieldJournal
UUID: 11111111-2222-3333-4444-555555555555
Architecture: arm64
dSYM: Archive A, UUID_MATCHED
Address context: runtime PC/base present
Symbolication: FUNCTION_ONLY / SOURCE_LINE / PARTIAL / UNKNOWN
Source revision: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Root cause: NOT_DETERMINED
```

Không được ghi “Root cause = wrong pointer in NoteStore.swift” chỉ vì output gợi một function. Kiểm thread/stack/context/reproduction và các code paths tạo input.

### 13.7. Bước 4: phân nhóm signature, tránh gộp nhầm

Hai reports cùng `EXC_BAD_ACCESS` chưa chắc cùng bug. Ngược lại, một bug có thể xuất hiện với offsets/stack khác do compiler optimization, thread timing hoặc framework version. Gợi ý group theo:

- Verified image UUID + architecture.
- Top relevant symbolicated app frames.
- Exception/termination reason.
- OS version/device class.
- Build number, route/feature exposure/upgrade path.
- Sanitized error context, không raw user data.

Group heuristic phải được review, không tự coi hash của stack là truth. Một bug mới trong V2 có thể giống signature V1 nhưng root cause khác.

### 13.8. Bước 5: tái hiện trên release-like device

Cho `NOTE-084` có ảnh cũ:

1. Cài bản **2.3.x** được hỗ trợ trên thiết bị test, tạo note/media tổng hợp.
2. Mô phỏng offline và pending upload `OP-084`.
3. Nâng cấp bằng đường phát hành thử hợp lệ tới build `240107`.
4. Kiểm migration, launch, mở ảnh/camera, background return, account switch.
5. Dùng memory profiling/diagnostics và test thất bại mạng.
6. So bug reproduce với crash signature, symbolicated frames và OS details.
7. Kiểm bản sửa với **new build number/UUID/dSYM**.

Không lấy ảnh/ghi chú thực của người dùng để bỏ vào repo test. Không giả simulator đủ tái hiện code signing, low-memory Jetsam hay device camera behavior.

### 13.9. Bước 6: khép vòng với build sửa lỗi

Một fix được coi có bằng chứng khi:

- Root cause có test tái hiện/trước-sau (khi khả thi).
- Unit/integration/UI/device test ở đúng target devices/OS.
- Không phá offline data/migration/outbox/permissions behavior.
- Build number mới theo quy định store, binary hash mới và dSYM UUID **mới được lưu**.
- Symbol upload provider đã được xác minh.
- TestFlight/App Store release stage và user exposure được đo, không tự nghĩ mọi người đã cập nhật.
- Crash/hang/Jetsam/business errors theo **new build** giảm/không tái phát trong exposure đủ.
- Người trên build cũ vẫn được hỗ trợ; incident data loss cần recovery, không chỉ crash count.

### 13.10. Khi vendor chưa symbolicate nhưng cần xử lý P0

Không phải chờ full symbols:

1. Nếu có credible user data loss/security evidence, kích hoạt incident phù hợp.
2. Giữ/điều chỉnh staged/phased release theo capabilities của App Store/TestFlight, **không hứa rollback người đã cài**.
3. Dùng server-side containment/feature flag chỉ khi safe với offline data và app version cũ.
4. Tìm archive/dSYM đúng UUID song song.
5. Test hotfix/recovery với synthetic data, phát hành qua approval riêng.
6. Ghi rõ evidence gap và mức uncertainty trong biên bản.

## 14. Quyền riêng tư, bảo mật và lưu trữ dữ liệu chẩn đoán

### 14.1. Crash report có thể chứa dữ liệu nhạy cảm

Những phần cần chú ý:

- Device ID, account/user identifier, email, correlation ID có thể truy người.
- Process paths, file paths, stack variables/exception messages.
- Breadcrumbs/network URLs có query tokens.
- Screenshot/video/camera photo và image metadata/EXIF/location.
- Attachments/database dumps có note content.
- API response bodies, Authorization headers hoặc cookies.
- Debug logs chứa private endpoints, signed URLs, Keychain reference.

**Không giả Apple crash report luôn chứa tất cả các trường trên**; rủi ro đến từ các nguồn/vender SDK/attachments và cách team thu thêm dữ liệu. Tối thiểu hóa collection theo nhu cầu điều tra và quy định áp dụng.

### 14.2. Phân loại và quyền truy cập

| Dữ liệu | Nguyên tắc quản lý |
|---|---|
| Public app/binary version metadata | Có thể chia sẻ cho release dashboard theo policy |
| UUID/dSYM manifest | Internal engineering evidence; kiểm access |
| Full dSYM DWARF | Restricted developer/security access, retention |
| Aggregate crash rates | Privacy-reviewed dashboards, minimum sample thresholds |
| Raw `.ips`/stack threads | Incident-specific access, redact khi chia sẻ |
| Diagnostic screenshots/attachments | High sensitivity; tránh thu khi không cần |
| Local notes/photos | Không upload vào crash system mặc định |
| Auth tokens/private signing keys | **Không bao giờ dùng như diagnostic payload** |
| Vendor API credentials | Vault/secret manager, không trong logs/artifacts |

Một auditor có thể đọc quyết định phát hành/UUID manifest mà không cần xem raw screenshots của user. Một release operator có quyền xem tỷ lệ crash theo build **không tự có quyền truy xuất dữ liệu cá nhân**.

### 14.3. Redaction nhưng không phá khả năng symbolicate

Giữ lại:

- Bundle/build number và binary UUID.
- Architecture, PC, image base/offset, exception/termination reason.
- Thread backtrace và non-sensitive timing.
- OS/device class nếu policy cho phép.
- Opaque incident reference và source/version linkage.

Ẩn hoặc mã hóa theo policy:

- Personal file paths/account names, network secrets, raw note text.
- Session IDs/correlation IDs có thể nối trực tiếp người dùng.
- Attachments có vị trí GPS/ảnh khách hàng.
- Internal service keys/credential messages.

**Không xóa UUID hoặc địa chỉ trước khi symbolicate** nếu chúng là dữ liệu tối thiểu để resolve; thực hiện symbolication trong môi trường kiểm soát và chia sẻ kết quả đã scrub. Không phát tán full raw reports sang tài khoản vendor không được duyệt.

### 14.4. Retention phù hợp vòng đời phiên bản

Một lỗi có thể chỉ xảy ra khi user trở lại mạng sau 30 ngày; dSYM cần giữ đủ lâu. Khuyến nghị theo risk:

1. Lưu dSYM/UUID manifest cho mỗi bản đang được hỗ trợ/trên thiết bị thật.
2. Lưu IPA/archive/provenance ở kho được phân quyền theo chính sách release.
3. Raw crash reports có thể cần retention ngắn hơn symbols để giảm privacy exposure.
4. Việc xóa phải qua policy, audit và incident/legal hold nếu áp dụng.
5. Khi đổi crash vendor, bảo đảm vẫn có dSYM gốc và mapping từ nguồn cũ.
6. Test restore artifact sau kỳ retention CI mặc định.

Không quy định một số ngày universal cho mọi công ty hoặc quốc gia; cần cân nhắc vòng đời app, mức nhạy cảm, SLA hỗ trợ và nghĩa vụ áp dụng.

### 14.5. Giám sát quyền tải symbols

Một attacker có dSYM có thể học tên hàm/đường dẫn và nội bộ app, dù không có private signing key. Vì thế:

- Theo dõi unusual downloads/bulk exports.
- Hạn quyền cho vendor API upload credentials; rotate khi nghi lộ.
- Không dùng cùng token để upload symbols và publish App Store nếu không cần.
- Giữ archive/dSYM ở bucket không public, signed URLs ngắn hạn khi bắt buộc.
- Không trộn signing private key, App Store Connect `.p8` và dSYM trong artifact bundle.
- Phân biệt access logs cho symbol storage và release/publishing actions.

## 15. Bài thực hành: kiểm symbol của release `IOS-REL-084`

### 15.1. Dữ kiện chung — không có file thật

Bạn là release engineer và on-call iOS. App **Nhật ký hiện trường** chuẩn bị phát hành `2.4.0 (240107)`. Các file, crash logs, UUID và kết quả đều **synthetic**; không chạy một công cụ thật trong bài.

```text
RELEASE:
  Bundle ID: com.example.fieldjournal.ios
  Version: 2.4.0 (240107)
  Source SHA: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  Approved archive: ARCHIVE-A-084
  Exported IPA: IPA-A-084
  Distribution: TestFlight (later App Store by separate approval)

MAIN APP:
  Image name: FieldJournal
  Architecture: arm64
  Image UUID: 11111111-2222-3333-4444-555555555555
  dSYM A UUID: 11111111-2222-3333-4444-555555555555
  dSYM B UUID: 99999999-AAAA-BBBB-CCCC-DDDDDDDDDDDD

SDK FRAMEWORK:
  Image name: MediaDecoder
  Image UUID: AAAA1111-BBBB-2222-CCCC-333333333333
  Correct framework dSYM UUID: same UUID
  Wrong framework dSYM UUID: FFFF1111-BBBB-2222-CCCC-333333333333

CRASH CR-084-A:
  Image: FieldJournal
  PC: 0x1000012A0
  Runtime load address: 0x100000000
  Exception category: EXC_BAD_ACCESS (fixture)
  Crash time: 2026-11-20 08:00:00 UTC

SIGNALS (independent hypothetical observations):
  SDK report available: 2026-11-20 08:18:00 UTC
  Apple diagnostic available: 2026-11-21 21:10:00 UTC
```

Các timestamps **không phải cam kết độ trễ SDK hoặc Apple**. Chúng chỉ tạo bài tính thời gian. Không suy báo cáo Apple và SDK chắc chắn là cùng một incident nếu không có đủ identifier/evidence để đối chiếu.

### 15.2. Bài A — chọn dSYM nào?

**Đề:** crash report thuộc `FieldJournal`/arm64 UUID `11111111-2222-3333-4444-555555555555`; có dSYM A và B. Chọn symbol nào và giải thích tại sao.

**Tự đối chiếu:** chọn **dSYM A** vì UUID+architecture khớp **exactly**. Từ chối dSYM B dù tên file và marketing version giống nhau. Không giả UUID khớp đã giải xong root cause; vẫn cần valid address, DWARF và report metadata.

### 15.3. Bài B — tính offset từ PC

**Đề:** image base `0x100000000`, PC `0x1000012A0`. Tính image-relative offset (theo giả định report) ở hex và decimal.

**Tự đối chiếu:**

\[
0x1000012A0-0x100000000=0x12A0=4768.
\]

Nếu tool có syntax `-l` dành cho load address, chọn `0x100000000`; pass PC `0x1000012A0`. Không đưa `0x12A0` vào `-l` rồi kỳ vọng line mapping đúng. Dù phép tính đúng, không có DWARF bytes để chứng minh địa chỉ tương ứng dòng source nào.

### 15.4. Bài C — framework frame bị thiếu symbol

**Nhánh độc lập C:** crash report frame thuộc `MediaDecoder.framework` arm64 UUID `AAAA1111-BBBB-2222-CCCC-333333333333`, image base `0x104000000`, PC `0x104001F40`.

**Tự đối chiếu:**

\[
0x104001F40-0x104000000=0x1F40=8000.
\]

Phải lấy **MediaDecoder dSYM** có UUID `AAAA1111…` và dùng **load address của MediaDecoder**, không dùng dSYM app hoặc base của app. Nếu chỉ tìm được dSYM có UUID `FFFF1111…`, kết quả là **FRAMEWORK_SYMBOL_MISMATCH**, không “app đã có dSYM nên crash giải đầy đủ”.

### 15.5. Bài D — cùng version nhưng rebuild khác UUID

**Nhánh độc lập D:** archive B được build lại từ cùng tested Git SHA và vẫn báo `2.4.0 (240107)`, nhưng dSYM B UUID `99999999…`.

**Tự đối chiếu:** Git SHA/version chưa chứng minh identical executable. Archive B không được thay dSYM A để giải report từ Archive A. Tìm exact dSYM từ trusted archive A/store; nếu thiếu, ghi `SYMBOL_GAP` và điều tra provenance. Không tự chạy rearchive rồi coi symbols mới đúng nếu UUID khác.

### 15.6. Bài E — crash không có stack vì memory pressure

**Nhánh độc lập E:** device bị Jetsam sau khi người dùng mở nhiều ảnh. Crash SDK không có report `EXC_BAD_ACCESS`; support vẫn báo app thoát.

**Tự đối chiếu:** tìm memory pressure/OS diagnostics, MetricKit nếu có và device Instruments/reproduction. Không tuyên bố “không crash, không lỗi” chỉ vì SDK thiếu exception event. Có thể cần giảm image decode/caching, kiểm low-memory devices, lifecycle và privacy-safe metrics. Không giả Jetsam luôn có triggered stack phải symbolicate.

### 15.7. Bài F — crash function đã hiện, thiếu source line

**Nhánh độc lập F:** tool có dSYM đúng UUID, trả tên function Swift nhưng không hiện `File.swift:line`.

**Tự đối chiếu:** đánh `FUNCTION_ONLY`, không tự coi false hoặc hoàn toàn đủ. Kiểm DWARF line info, optimization, inlining, SDK symbols và source revision. Nếu là proprietary vendor framework có limited symbols, ghi limitation/owner; không in line number đoán.

### 15.8. Bài G — metric từ hai nguồn khác nhau

**Nhánh độc lập G:** Apple diagnostics liệt kê 12 reports, SDK 15 và support 4 tickets trong khoảng thời gian gần nhau.

**Tự đối chiếu:** **không được kết luận 31 distinct crashes hoặc 31 affected users**. Các nguồn có thể trùng event, sampling/consent và definitions khác. Phải giữ source-specific counts; khi có phép nối đáng tin mới dedupe/aggregate. Không sử dụng số tổng để tính “crash rate” trên denominator của một nguồn khác.

### 15.9. Bài H — đo lag theo các timestamp giả định

**Đề:** crash lúc 08:00 ngày 20/11/2026 UTC, SDK có report lúc 08:18 cùng ngày, Apple diagnostic hiển thị lúc 21:10 ngày 21/11/2026 UTC. Tính elapsed times.

**Tự đối chiếu:**

```text
Crash -> SDK availability:
  2026-11-20 08:18 - 2026-11-20 08:00 = 18 minutes.

Crash -> Apple diagnostic availability:
  2026-11-20 08:00 -> 2026-11-21 08:00 = 24 hours
  2026-11-21 08:00 -> 2026-11-21 21:10 = 13 h 10 m
  total = 37 h 10 m.
```

Đây là **độ trễ giả định trong fixture**, không là SLA của Apple hay SDK. Nguồn có thể chưa lưu report, report tới muộn do offline/consent, hoặc đồng hồ/UTC không thống nhất. Khi một report không đến đúng 18 phút, **không** coi vendor hỏng chỉ vì fixture.

### 15.10. Bài I — tính rate mà không gộp crash events

**Nhánh độc lập I:** cùng một crash SDK với custom metric định nghĩa “distinct active users có ít nhất một crash trong ngày”:

| Window | Active users | Distinct crash-affected users | Crash events giả |
|---|---:|---:|---:|
| W1 | 1.600 | 8 | 19 |
| W2 | 2.000 | 30 | 75 |

**Tự đối chiếu:**

\[
\text{W1}=8/1600=0{,}50\%,\quad
\text{W2}=30/2000=1{,}50\%.
\]

Chênh lệch W2–W1 = **+1,00 điểm phần trăm**, tăng **200% tương đối** từ baseline 0,50%. **Không** dùng `19/1600` hay `75/2000` làm distinct-user crash rates; đó là số events, người dùng có thể crash nhiều lần. Không cộng daily uniques across days mà gọi unique users trong toàn kỳ.

### 15.11. Bài J — TestFlight và App Store cùng marketing version

**Nhánh độc lập J:** TestFlight đã phát `2.4.0 (240107)` từ Archive A. Sau đó team build Archive B cũng có `2.4.0 (240107)` để định gửi App Store, nhưng có UUID khác.

**Tự đối chiếu:** đây là **hai binaries khác nhau**; không được nói “bản đã kiểm TestFlight chính là bản chuẩn bị App Store” chỉ bằng version/build text. Cần giải quyết conflict version/build numbering theo quy tắc store hiện hành, phê duyệt bytes/archive mới và giữ dSYM tương ứng nếu chọn B. Không ép Apple nhận trùng build number khi provider policy không cho; làm theo process phát hành chính thức.

### 15.12. Bài K — crash trong Share Extension

**Nhánh độc lập K:** user share ảnh qua Share Extension và extension process crash. App chính không có matching incident, nhưng crash report image thuộc `ShareExtension`.

**Tự đối chiếu:** đối chiếu **extension process/executable/UUID/dSYM**, kiểm entitlements, sandbox, app group storage, memory limits và photo import context; không tìm dSYM app chính rồi bỏ qua extension. Tái hiện trên thiết bị thật với synthetic media và không ghi ảnh người dùng vào logs.

### 15.13. Bài L — data loss mặc dù crash rate thấp

**Nhánh độc lập L:** crashes chưa đủ mẫu, nhưng support có báo cáo được xác minh rằng V1 làm mất nội dung offline `NOTE-084` sau khi upload lỗi.

**Tự đối chiếu:** ưu tiên **P0 data integrity containment** theo policy, không đợi Apple/Xcode crash reports đủ mẫu. Bảo vệ raw local data, ngăn ghi đè/đồng bộ sai account, phát triển repair/hotfix. dSYM hỗ trợ hiểu fault path nếu có; **không đủ** để xác nhận khôi phục dữ liệu.

### 15.14. Phiếu ghi kết quả thực hành

```text
EXERCISE: IOS-REL-084 / branch [A-L]
All values synthetic: YES

Release:
  bundleId, version/build, channel: [...]
  testedSHA, CI run/attempt: [...]
  archive ID and digest: [...]
  IPA and store receipt: NOT_RUN unless proven

Crash/diagnostic:
  source + as-of + completeness: [...]
  device OS/model/arch: [...]
  process + image: [...]
  image UUID + dSYM UUID: [...]
  image base + PC + derived offset: [...]
  exception/termination reason: [...]
  symbolication status: RAW / FUNCTION_ONLY / SOURCE_LINE / PARTIAL / UNKNOWN
  reproduction status: NOT_RUN until tested

Triage:
  possible impact on NOTE-084/OP-084: [...]
  privacy review/redaction: [...]
  hypothesis vs confirmed root cause: [...]
  next artifact/CI evidence required: [...]
  decision and approver: [...]
  residual uncertainty: [...]
```

Không điền một source line hay store receipt chưa có bằng chứng. Nếu report không chứa UUID/architecture, ghi **MISSING** và xác định nguồn cần lấy bổ sung; không suy từ tên dSYM.

## 16. Ma trận 80 ca kiểm thử symbols và diagnostics

Các mã **`SYM-01…SYM-80`** dưới đây là **test designs chưa được thực thi**. Người chạy cần lưu actor, release ID, bundle/build, machine/OS/Xcode version, exact dSYM UUID/arch, test input, expected vs observed, logs đã scrub, artifact refs và kết quả:

- **PASS:** đã chạy trong môi trường được phép và có evidence đúng expected.
- **FAIL:** đã chạy và observed trái expected.
- **NOT_RUN:** chưa có execution/evidence; **không** mặc định PASS.
- **BLOCKED:** thiếu thiết bị, account, report, dSYM, quyền hoặc cơ sở cần thiết.
- **N/A:** không áp dụng cho target được duyệt, ghi lý do và reviewer.

Tests trên macOS/Xcode, TestFlight test app và crash vendor cần **quyền hợp pháp**. Không cố tạo crash trên app production của người khác, dùng private keys thật trong ví dụ hoặc trích xuất crash logs của user không có authorization.

### 16.1. Archive, binary identity và DWARF (SYM-01…SYM-16)

| Mã | Đầu vào/tình huống | Expected result | Lớp |
|---|---|---|---|
| **SYM-01** | CI tạo Release archive từ reviewed SHA | Archive ID, full source SHA, run/attempt được ghi | CI |
| **SYM-02** | App Info.plist không đúng bundle ID | Release gate FAIL, không submit sai app | Identity |
| **SYM-03** | `CFBundleVersion` khác approved build | Block/review, không gắn crash nhầm version | Identity |
| **SYM-04** | `.xcarchive` có executable nhưng thiếu app dSYM required | `MISSING_DSYM`, chưa đánh symbols ready | Artifact |
| **SYM-05** | App Mach-O arm64 UUID khớp dSYM A | `UUID_MATCHED` và lưu manifest | UUID |
| **SYM-06** | App dSYM B cùng tên nhưng UUID sai | `UUID_MISMATCH`, không dùng để symbolicate | UUID |
| **SYM-07** | Dsym arm64e khác UUID arm64 crash | Reject wrong slice/architecture | UUID |
| **SYM-08** | Một dSYM rỗng/corrupt vẫn có tên đúng | DWARF validation FAIL | Integrity |
| **SYM-09** | App archive build lại từ cùng Git SHA | Bắt buộc recheck binary UUID/digest, không giả identical | Provenance |
| **SYM-10** | `.ipa` re-export sau approval | Lưu digest mới và authorization boundary | Signing/export |
| **SYM-11** | Xcode debug settings không tạo dSYM cần thiết | CI báo thiếu thay vì silently pass | Build config |
| **SYM-12** | Product đã strip runtime symbols | dSYM đúng UUID vẫn được giữ để symbolicate | Release |
| **SYM-13** | Binary có nhiều architecture slices | Manifest ghi mỗi slice UUID tương ứng | Mach-O |
| **SYM-14** | dSYM filename bị đổi nhưng UUID vẫn khớp | Match dựa UUID+arch, vẫn kiểm provenance | Resolver |
| **SYM-15** | `.xcarchive` không có checksum/immutable ID | Release evidence BLOCKED | Storage |
| **SYM-16** | SHA-256 IPA hợp lệ nhưng app dSYM sai UUID | Symbol readiness FAIL, không lấy checksum thay UUID | Integrity |

### 16.2. Framework, extension, report image và địa chỉ (SYM-17…SYM-32)

| Mã | Đầu vào/tình huống | Expected result | Lớp |
|---|---|---|---|
| **SYM-17** | MediaDecoder framework UUID khớp vendor dSYM | Resolve theo image riêng | Framework |
| **SYM-18** | Framework dSYM UUID `FFFF…` khác crash `AAAA…` | `FRAMEWORK_SYMBOL_MISMATCH` | UUID |
| **SYM-19** | Crash thuộc ShareExtension process | Tìm extension executable/dSYM, không app-only | Extension |
| **SYM-20** | Static linked library không tạo runtime image riêng | Đối chiếu UUID of containing executable | Linking |
| **SYM-21** | PC `0x1000012A0`, image base `0x100000000` | Offset đúng `0x12A0` = 4.768 decimal | Address |
| **SYM-22** | MediaDecoder base `0x104000000`, PC `0x104001F40` | Offset đúng `0x1F40` = 8.000 decimal | Address |
| **SYM-23** | `atos -l` được cấp image offset thay load address | Kiểm/deny địa chỉ sai input contract | Tool |
| **SYM-24** | PC thuộc framework nhưng `-o` trỏ app dSYM | Reject image mapping mismatch | Resolver |
| **SYM-25** | Crash report binary image UUID thiếu | `UNKNOWN/MISSING`, không tự gắn dSYM gần nhất | Parser |
| **SYM-26** | Crash image arch sai với dSYM | Block resolution dù image name giống | Architecture |
| **SYM-27** | Raw `.ips` định dạng khác parser kỳ vọng | Preserve raw report và báo parser unsupported | Parser |
| **SYM-28** | Report có frame address ngoài image range | Validate fail, không suy function | Address |
| **SYM-29** | dSYM match nhưng optimized code thiếu line | `FUNCTION_ONLY` không bịa line number | DWARF |
| **SYM-30** | Swift mangled name được demangle | Chỉ đổi tên symbol, không gán root cause | Tool |
| **SYM-31** | Source HEAD khác tested commit | Dùng exact source SHA, không đối chiếu nhầm line | Source |
| **SYM-32** | Frame thuộc Apple system image | Không đòi team tự tạo Apple dSYM | System symbolication |

### 16.3. Apple/SDK/MetricKit, loại diagnostic và thời gian (SYM-33…SYM-48)

| Mã | Đầu vào/tình huống | Expected result | Lớp |
|---|---|---|---|
| **SYM-33** | Xcode Organizer chưa có crash mới | Ghi freshness/coverage UNKNOWN, không nói 0 lỗi | Apple |
| **SYM-34** | TestFlight report thuộc build khác | Không gộp vào App Store build đang xét | Distribution |
| **SYM-35** | Vendor dSYM upload command exit 0, processing pending | `SYMBOLS_PROCESSING`, chưa `VERIFIED` | SDK |
| **SYM-36** | Vendor upload sai project/app mapping | Báo symbols unavailable for target build | SDK |
| **SYM-37** | Crash SDK bị disable/consent missing | Báo coverage gap, app vẫn hoạt động | Privacy/telemetry |
| **SYM-38** | Crash ngay trước SDK initialization | Có thể thiếu SDK event, tìm OS/Apple evidence | Observability |
| **SYM-39** | Apple reports 12, SDK 15, support 4 | Không kết luận 31 unique crashes | Aggregation |
| **SYM-40** | Crash 08:00, SDK available 08:18 | Synthetic delay = 18 phút | Arithmetic |
| **SYM-41** | Crash 20/11 08:00, Apple 21/11 21:10 UTC | Synthetic delay = 37 giờ 10 phút | Arithmetic |
| **SYM-42** | EXC_BAD_ACCESS có frame chưa symbolicate | Không khẳng định root cause chỉ từ exception string | Triage |
| **SYM-43** | Watchdog termination khi launch chậm | Xem termination reason, main-thread/cold launch evidence | OS |
| **SYM-44** | Jetsam do ảnh lớn, crash SDK không có stack | Không coi missing crash event = không có issue | Memory |
| **SYM-45** | Main-thread hang nhưng process chưa chết | Phân loại hang khác crash; profile trên device | Performance |
| **SYM-46** | Background process OS-reclaimed | Không mặc định là app crash hoặc sync success | Lifecycle |
| **SYM-47** | MetricKit diagnostic tới muộn | Không claim realtime SLA, liên kết version khi có | MetricKit |
| **SYM-48** | MetricKit payload được log raw chứa dữ liệu nhạy cảm | Privacy gate FAIL; sanitize trước khi xuất | Security |

### 16.4. Release telemetry, quyền riêng tư và gate CI (SYM-49…SYM-64)

| Mã | Đầu vào/tình huống | Expected result | Lớp |
|---|---|---|---|
| **SYM-49** | SDK W1 8 affected users/1.600 active | Tính user-based rate 0,50% | Math |
| **SYM-50** | SDK W2 30 affected users/2.000 active | Tính user-based rate 1,50% | Math |
| **SYM-51** | W2–W1 cùng metric definition | +1,00 pp, +200% tương đối | Math |
| **SYM-52** | SDK W1 có 19 crash events từ 8 users | Giữ user rate 8/1600, không 19/1600 | Metrics |
| **SYM-53** | Distinct affected users qua W1/W2 có overlap | Không cộng daily uniques thành unique toàn kỳ | Analytics |
| **SYM-54** | Dashboard trộn build `240107` và `240108` | Tách cohort theo build/image UUID | Analytics |
| **SYM-55** | Vendor reports đến từ TestFlight và production | Filter đúng channel/cohort khi được hỗ trợ | Reporting |
| **SYM-56** | Crash reporting nguồn A và MetricKit nguồn B có mẫu số khác | Không chia numerators/denominators chéo nguồn | Metrics |
| **SYM-57** | Source freshness chưa complete | Gate `BLOCKED/NEEDS_REVIEW` thay vì PASS | Gate |
| **SYM-58** | Full dSYM chứa source path nội bộ bị upload public | Security policy FAIL, hạn access | Privacy |
| **SYM-59** | Crash report chứa signed URL/API token | Scrub/revoke secret nếu lộ, hạn chế chia sẻ | Security |
| **SYM-60** | Media screenshot chứa ảnh hiện trường thật | Không đưa vào công khai, xử lý incident privacy | Privacy |
| **SYM-61** | dSYM giữ 14 ngày nhưng app còn hỗ trợ 6 tháng | Retention policy FAIL, thiết kế release vault | Storage |
| **SYM-62** | PR không tin cậy đọc App Store credentials | CI secret isolation DENY | CI/IAM |
| **SYM-63** | CI archived dSYM nhưng không check SHA/UUID | Gate symbols readiness chưa đủ | CI |
| **SYM-64** | Artifact same filename bị ghi đè ở rerun | Immutable CI run/attempt/UUID IDs ngăn nhầm | CI |

### 16.5. Tái hiện, incident, hotfix và lifecycle (SYM-65…SYM-80)

| Mã | Đầu vào/tình huống | Expected result | Lớp |
|---|---|---|---|
| **SYM-65** | V0 note NOTE-084 + ảnh → build 240107 | Test migration/readability trước crash | Device |
| **SYM-66** | OP-084 pending, app killed during background upload | Không đánh SYNCED trước server receipt | Offline |
| **SYM-67** | App crash khi account A→B | Không ghi note A vào data/session B | Security |
| **SYM-68** | App launch crash chỉ trên low-RAM iPhone | Reproduce device/OS/memory cohort | Device |
| **SYM-69** | Ảnh HEIC lớn gây memory spike | Downsampling/cache fix được verify | Media |
| **SYM-70** | MediaDecoder SDK không cung cấp full DWARF | Ghi `FRAMEWORK_SYMBOL_GAP` và vendor escalation | Vendor |
| **SYM-71** | Build mới `240108` vẫn marketing `2.4.0` | UUID/dSYM và release receipt mới, không tái dùng A | Hotfix |
| **SYM-72** | Build `240108` thay dSYM A nhưng UUID khác | Reject old dSYM cho new build | UUID |
| **SYM-73** | Đúng function nhưng test không tái hiện root cause | State `HYPOTHESIS`, không claim confirmed | Investigation |
| **SYM-74** | Crash rate giảm nhưng NOTE-084 data corruption còn | Incident chưa đóng, cần data repair evidence | Data |
| **SYM-75** | App Store upload thành công, symbols upload fail | Không đánh full diagnostics readiness | Release |
| **SYM-76** | Release decision thiếu app/build/UUID/approval | BLOCKED hoặc yêu cầu evidence | Governance |
| **SYM-77** | Third-party vendor credential bị lộ | Revoke key, audit uploads, tách signing/private data | Incident |
| **SYM-78** | Crash report của Share Extension nhưng app chart vẫn xanh | Phân tích extension riêng theo process/build | Distribution |
| **SYM-79** | Crash từ user offline chỉ xuất hiện khi reconnect | Ghi delivery lag, không giả crash time=ingest time | Telemetry |
| **SYM-80** | Các nhánh bài tập A–L được chấm độc lập | Không cộng/join sai sources và không bịa test results | Exercise |

### 16.6. Tầng xác minh và evidence

| Tầng | Thực hiện trên | Chứng minh được | Chưa chứng minh |
|---|---|---|---|
| Pure unit | Parser/UUID matcher/address arithmetic trên fixture | Logic kiểm chuỗi/maths/decisions | dSYM thật có DWARF dùng được |
| macOS build CI | Archive thật, `dwarfdump`/hash/entitlements | UUID matched cho target output | App Store build đã serving |
| Symbol provider integration | Upload dSYM, verify UUID indexed | Vendor có symbol theo identity | Mọi user crashes sẽ được thu |
| Device diagnostics | App trên iPhone/iPad được phép, test note/media | Behavior ở OS/device cụ thể | Toàn population production |
| TestFlight | Tester/build từ Apple distribution, report availability | Signed distribution experience | Tỉ lệ crash App Store |
| Production monitoring | Apple/SDK/support/MetricKit sources | Issue/impact trong population quan sát | Người không gửi diagnostics, dữ liệu đã delay |

Một unit test có thể nhận kết quả `MATCHED` chỉ vì **hai chuỗi UUID bằng nhau**, trong khi dSYM thật corrupt hoặc không đủ source info. Vì vậy release QA phải kết hợp **file-level inspection, realistic symbolication, provider processing và data-source validation**, không chỉ test helper. Ngược lại, không bắt buộc chạy một live production crash để chứng minh pipeline; dùng **test app/test device và synthetic fixtures** ở nơi phù hợp.

## 17. Checklist trước, trong và sau khi phát hành

### 17.1. Trước khi tạo `.xcarchive`

- [ ] Đúng Xcode/toolchain version được release policy phê duyệt.
- [ ] Checkout đúng **full tested Git SHA**, không tin branch `main` mutable.
- [ ] Workspace/project, scheme, configuration và generic iOS destination rõ ràng.
- [ ] `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion` đúng app/build.
- [ ] Code signing certificate, team, provisioning/entitlements phù hợp distribution intent.
- [ ] Debug information settings sinh dSYM cần thiết cho app/extension.
- [ ] Release optimization và symbol stripping được document để interpret stack.
- [ ] Dependencies/Swift packages/XCFramework checksums được khóa theo policy.
- [ ] Third-party prebuilt framework symbols được inventory và đủ quyền sử dụng.
- [ ] Không có production signing secrets trong untrusted PR runner.
- [ ] Unit/integration/UI/device/migration/privacy checks có trạng thái trung thực.
- [ ] Offline note/photo/outbox data dùng **synthetic fixtures**, không dữ liệu thật.

### 17.2. Sau archive nhưng trước khi export/upload

- [ ] Archive tồn tại và có app executable đúng target, không chỉ exit 0 trên logs.
- [ ] `Info.plist` app/extension, version/build, bundle/team/entitlements được xác minh.
- [ ] `xcrun dwarfdump --uuid` đọc từng required app executable/arch.
- [ ] dSYM app chính tồn tại, cùng UUID và architecture.
- [ ] Extension dSYMs được kiểm nếu có share/widget/notification extensions.
- [ ] Framework dSYMs đúng UUID và architecture, không nhầm static/dynamic binaries.
- [ ] dSYM DWARF có thể đọc được và sample symbolication hợp lý khi khả thi.
- [ ] Archive/dSYM/manifest được lưu theo immutable CI run/attempt/release ID.
- [ ] Có checksum từ actual bytes và trusted manifest; không dùng tên file thay hash.
- [ ] Người duyệt biết binary UUIDs và source SHA, không chỉ marketing version.
- [ ] Không có `.p12`, API `.p8`, passwords, tokens trong symbol zip/logs.
- [ ] Kho dSYM có quyền truy cập/retention đủ cho users chưa update.

### 17.3. Sau khi export IPA và đưa tới TestFlight/App Store

- [ ] IPA thực tế có file checksum SHA-256 và artifact ID được ghi.
- [ ] Build number/distribution channel/store receipt khớp release record.
- [ ] Nếu re-export/re-sign hoặc Apple processing đổi binary, đối chiếu UUID thực trong crash report và symbols hiện có.
- [ ] Upload symbol bundle tới vendor project đúng, không nhầm staging/prod.
- [ ] Kiểm vendor upload acknowledgment **và** indexing/processing nếu vendor hỗ trợ.
- [ ] Liên kết vendor build identity với bundle/version/build/UUID manifest.
- [ ] Xcode Organizer/Apple diagnostics access được kiểm bằng tài khoản có quyền.
- [ ] Không tự gán `SYMBOLS_VERIFIED` khi chỉ mới gửi upload request.
- [ ] TestFlight crash reports/feedback được nhận diện theo build, không trộn production.
- [ ] Có người trực incident, đường truy dSYM/CI archive khi vendor unavailable.
- [ ] Crash dashboard có source freshness và metric definition rõ ràng.
- [ ] Privacy/retention và quyền xem raw crashes/attachments được rà soát.

### 17.4. Khi nhận một crash report

- [ ] Ghi source, ngày/giờ/time zone và mức đầy đủ của raw report.
- [ ] Xác định process (app, share extension, notification extension...), bundle ID.
- [ ] Lọc đúng version/build/channel, không chỉ “crash hôm nay”.
- [ ] Đọc exception/termination reason và triggered thread nếu có.
- [ ] Tìm binary image chứa PC và kiểm address ranges.
- [ ] Đối chiếu image UUID+architecture với dSYM thực.
- [ ] Chọn đúng image load address khi dùng `atos`/resolvers.
- [ ] Phân biệt raw, function-only, source-line và partial symbolication.
- [ ] Nếu không có crash stack, xem Jetsam/watchdog/hang/background context.
- [ ] Phân tích cùng build/device/API equivalent, low RAM, app lifecycle.
- [ ] Kiểm app startup/migration/camera/photo/offline sync invariants.
- [ ] Không suy root cause chỉ vì first frame có tên Apple library.
- [ ] Không ghép số reports Apple/SDK/support thành unique users khi chưa dedupe.
- [ ] Redact PII/secrets, không gửi raw attachments lên kênh public.
- [ ] Khi thiếu dSYM, ghi owner và tìm exact archive, không rebuild gần giống.

### 17.5. Khi xử lý sự cố và phát hành bản sửa

- [ ] Phân loại severity dựa user impact, không chỉ số crashes.
- [ ] Có đường containment khi dữ liệu offline/ảnh/auth bị ảnh hưởng.
- [ ] Không tự hứa có thể ép mọi người về bản iOS cũ bằng một nút.
- [ ] Root cause có hypothesis/evidence/repro/fix rõ ràng.
- [ ] Fix build có `CFBundleVersion` mới phù hợp policy, archive/dSYM UUID mới.
- [ ] Test cả nâng cấp từ build cũ và app fresh install nếu liên quan.
- [ ] Kiểm note/media recoverability và outbox owner/idempotency.
- [ ] DSYM build sửa được upload/verified trước hoặc cùng release theo policy.
- [ ] TestFlight/App Store statuses có provider receipts, không gọi “released” khi mới `SUBMITTED`.
- [ ] Theo dõi crashes/hangs/Jetsam, business correctness và user feedback trên build sửa.
- [ ] Không đóng incident khi crash rate giảm nhưng dữ liệu thật chưa phục hồi.
- [ ] Retention/archive ownership và postmortem actions được ghi.

## 18. Sai lầm chẩn đoán phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chọn dSYM theo tên file | Ghép nhầm symbols từ bản rebuild | Match exact Mach-O UUID + arch |
| Chọn dSYM chỉ vì `2.4.0 (240107)` trùng | Cùng build label nhưng binary khác | Kiểm UUID/image và CI artifact provenance |
| Rebuild `main` để tạo dSYM khi crash xảy ra | DWARF có thể khác release binary | Giữ exact release archive từ CI |
| Dùng simulator dSYM cho device release | UUID/build khác | Lấy device Release archive |
| Chỉ kiểm app dSYM | Extension/framework frames unresolved | Inventory mỗi runtime image |
| Lấy app dSYM giải MediaDecoder PC | Output sai/không resolve | Chọn image dSYM/load address riêng |
| Cho `atos -l` nhận offset thay image base | Address mapping sai | Dùng actual load address theo report |
| Coi `0x12A0` là source line | Nhầm address offset và line number | DWARF resolver và source revision |
| Demangle thành công = symbolicate hoàn chỉnh | Có function name nhưng không source mapping | Ghi FUNCTION_ONLY nếu thiếu |
| `EXC_BAD_ACCESS` = chắc chắn lỗi một pointer | Root cause có thể là race/invalid state | Thread/context/repro và memory tools |
| Watchdog/Jetsam = SDK crash event | Thiếu diagnostics/nhầm mẫu số | Xem OS termination reason/MetricKit |
| Không có Organizer crash = 0 crash | Data delay/consent/coverage gaps | Ghi UNKNOWN và triangulate nguồn |
| Cộng Apple+SDK+support counts | Double count cùng incident | Giữ nguồn riêng, dedupe khi có khóa nối |
| Dùng crash event count làm distinct affected users | Tỷ lệ người dùng sai | Dedupe và thống nhất metric contract |
| Bắt buộc mọi frame hiện source line | False failure vì compiler/vendor optimization | Định nghĩa symbol coverage thực tế |
| Upload dSYM trả HTTP 200 = mọi stack đã resolve | Vendor xử lý async/index sai | Check processing và sample resolve |
| Chỉ lưu CI symbols 7 ngày | Không điều tra crash từ users cũ | Release vault retention đủ vòng đời |
| Đưa `.p12` hoặc `.p8` cùng dSYM để tiện | Lộ signing/publishing secret | Tách secrets và symbol storage |
| Public raw crash report có ảnh/URL/token | Privacy/security exposure | Redact/hạn quyền/incident policy |
| Code-signature verify pass = dSYM match | Hai loại kiểm khác nhau | Kiểm cả signature và UUID |
| Same Git SHA = same Mach-O UUID | Rebuild/toolchain khác | Digest và UUID của actual binary |
| Fix crash rồi không test NOTE-084 data | Lỗi mất dữ liệu chưa được chữa | Business invariants + recovery checks |
| Dùng app dSYM để kiểm static library có image riêng | Sai cấu trúc linking | Đọc actual binaryImages, static code nằm trong containing image |
| Dùng W2 30 crash users/2.000 DAU + 75 events | Lẫn event rate và affected-user rate | 1,50% users, events báo riêng |
| Thấy 0 crash trên build chưa phát hành | Mẫu số 0, suy an toàn giả | `NOT_RELEASED/NOT_OBSERVED` |
| Đổi vendor và không còn symbols gốc | Mất khả năng kiểm crash cũ | Archive/UUID manifest sở hữu nội bộ |

### 18.1. Kịch bản “dSYM có nhưng vẫn không tìm được line”

Đừng kết luận ngay provider lỗi. Kiểm:

1. Report có UUID/arch và PC/load address thật hay bị cắt.
2. dSYM có đúng UUID/arch và file DWARF đọc được.
3. Frame thuộc app, framework, extension hay OS image.
4. Debug Information Format/release optimization có line table không.
5. Address thuộc image mapping hợp lệ và tool version dùng đúng.
6. Source revision có đúng code lúc build không.
7. Vendor processing/report status đã complete chưa.

Nếu chỉ tìm được function, ghi FUNCTION_ONLY. Nếu framework proprietary chỉ có stripped symbols, báo limited symbols/vender owner. **Không tự lấy một dòng “gần đúng” từ bản mới hơn**.

### 18.2. Kịch bản “crash tăng nhưng người dùng nói app chỉ lag”

Có thể đang trộn:

- User-visible crash khi nhấn mở ảnh.
- Watchdog termination sau khi main thread bị blocking.
- Hang không làm process chết.
- Jetsam khi device memory quá thấp.
- Network timeout khiến user tưởng app bị treo.

Phải tách categories/report sources, đặt đúng numerator/denominator và tái hiện từng đường. Không lấy tất cả logs tên “error” thành số crash events rồi báo App Store health.

### 18.3. Kịch bản “dSYM không nhạy cảm vì chỉ là debug file”

dSYM có thể tiết lộ source paths, symbol names, type metadata, app internal architecture. Dù không chứa private signing material, vẫn cần hạn access. Trong điều tra, chia sẻ **symbolicated subset đã scrub** cho người cần đọc thay vì full DWARF công khai.

## 19. Phân biệt các dạng phân phối, extension và ứng dụng đa nền tảng

### 19.1. TestFlight, App Store, Ad Hoc và enterprise

| Hình thức | Cần kiểm | Điều không được mặc định |
|---|---|---|
| **TestFlight** | Build/receipt, tester feedback, crash source, binary/dSYM UUID | Mọi TestFlight report đại diện production |
| **App Store** | Production app/build, approved binary and symbols, Apple diagnostics coverage | Tất cả người dùng cập nhật cùng lúc |
| **Ad Hoc/dev distribution** | Device provisioning, certificate/entitlements, app executable UUID | Có App Store aggregation như production |
| **Enterprise/MDM** | Enterprise signing/MDM rollout và device telemetry đúng kênh | App Store Connect sẽ có toàn bộ reports |
| **Simulator development** | Local debug symbols, test reports, Xcode console | Có cùng executable UUID và OS termination behavior với device release |

Nếu team có nhiều kênh, telemetry cần ghi **distribution/build context** ở mức mà source cho phép. Một dSYM có thể phù hợp cùng binary nếu UUID thật sự giống, nhưng không được suy “mọi kênh cùng versionName dùng dSYM giống nhau”.

### 19.2. Phased release không làm mất nhu cầu symbol coverage

Trên App Store, đội có thể dùng cách phân phối theo giai đoạn/phased release khi provider hỗ trợ. Dù bắt đầu với số người dùng nhỏ:

- Giữ dSYM của bản mới **ngay từ khi build được phân phối**.
- Tách crash analytics theo build number, device/OS, user journey.
- Có người có thẩm quyền quản release action/hold theo quy trình Apple hiện hành.
- Không giả một thao tác pause/halt sẽ **gỡ binary đã được cài**.
- Người đang giữ bản cũ vẫn có thể báo crash; giữ symbols các versions còn support.
- Hotfix là bản build mới với source/UUID/provenance riêng.

Phased release là **điều khiển phân phối**, không phải “bản app tự rollback” hoặc đảm bảo báo cáo crash tới ngay lập tức.

### 19.3. CocoaPods, Swift Package Manager và XCFramework

Khi app dùng thư viện bên thứ ba:

- **Swift Package Manager** có source packages hoặc binary targets; binary products có symbols/UUID riêng khi được đóng gói dynamic.
- **CocoaPods** có thể tích hợp source/static hoặc dynamic frameworks, tùy pod/project settings.
- **XCFramework** bao gồm các platform/architecture variants; dSYM đôi khi đi kèm từng binary slice/distribution.
- Mỗi runtime image trong crash report cần được gán đúng symbol source, không dựa tên package manager.
- Các Swift frameworks do tổ chức tự build nên giữ dSYM đúng release version/UUID.
- Các thư viện native C/C++ có optimized frames và DWARF issues riêng.

Nếu vendor SDK không có dSYM matching, cần hỏi vendor về symbol package/API/version và escalation, không trích xuất bí mật/proprietary files trái phép. Tài liệu license/privacy của SDK cũng có thể ảnh hưởng quyền upload symbols lên crash vendor.

### 19.4. Flutter: Dart stack khác native iOS stack

Ứng dụng Flutter có thể có:

- Dart framework/app logic và symbolization của Dart AOT tùy build mode/toolchain.
- Native iOS Runner/Swift/Objective-C code, plugins và các framework images.
- iOS crash reports chứa binary images/UUID/addresses như một ứng dụng iOS khác.
- Flutter-specific symbol files nếu bật split debug info/obfuscation theo toolchain và yêu cầu debug stack Dart.

**iOS dSYM không nhất thiết giải hoàn toàn obfuscated Dart stack**, và Dart symbols không thay dSYM cho native iOS/plugin crash. Cần lưu **cả artifacts thuộc Flutter toolchain và native Xcode archive** theo đúng release, kiểm UUID/mapping riêng. Không coi `flutter build ipa` thành công nghĩa mọi symbol backend đã sẵn sàng.

### 19.5. React Native: JavaScript source maps và iOS dSYM

React Native có thể có:

- JavaScript/TypeScript bundle và source maps cho JS stack (có thể bị minify/obfuscate).
- Hermes/JSC runtime và engine-specific debug artifacts theo toolchain.
- Native iOS Swift/Objective-C/C++ code, CocoaPods/frameworks và dSYMs.
- Crash phát sinh trên native thread không thể được giải chỉ bằng JavaScript source map.

Phải gắn **JS bundle/source map identity** với **native build number/UUID**. Nếu một JS OTA update được sản phẩm sử dụng, cần track OTA update ID để tránh trộn JS source maps, nhưng **native binary UUID/dSYM vẫn thuộc bản app đã ký**. Không suy mọi React Native app đều dùng OTA hoặc Hermes; chỉ cấu hình theo app thực.

### 19.6. Kotlin Multiplatform và Swift native

Kotlin Multiplatform có shared Kotlin/native frameworks cho iOS và phần Swift/Obj-C UI/interop:

- Framework binary/dSYM vẫn là Mach-O cần match UUID/architecture.
- Kotlin/Native symbol names và optimized code có thể đòi metadata/toolchain phù hợp để interpret stack.
- SwiftUI/UIKit native app executable cần dSYM riêng.
- Shared business logic source revisions/lockfiles phải liên kết với actual iOS archive.
- Android R8 mapping/native symbols thuộc release Android **khác** iOS dSYM; không tráo hai loại.

Trong tất cả mô hình đa nền tảng, **crash diagnostic là hoạt động native-platform-specific ở mức binary**, dù code nghiệp vụ có thể được dùng chung.

### 19.7. Không trộn Android và iOS crash rates

Android vitals thường dùng định nghĩa metrics khác crash/diagnostics nguồn Apple, với population, SDK coverage, denominator và OS behavior khác. Không cộng:

```text
Android:
  60 crash-affected DAU / 8000 DAU (source A)

iOS:
  30 crash-affected DAU / 2000 DAU (source B)

Wrong:
  one unlabeled "cross-platform crash rate"

Better:
  two platform-specific metrics with source and definition
  plus an explicitly defined business-level incident impact model
```

Khi một backend bug ảnh hưởng cả hai, có thể có một incident chung nhưng **mỗi platform giữ riêng app build identity, crash symbolication, device/OS và release decision**. Giữ owner và coordination, không trộn mẫu số không tương thích.

### 19.8. TestFlight với nhiều builds cùng marketing version

Trong quá trình QA, marketing version có thể giữ `2.4.0` nhưng build number tăng từ `240107` lên `240108` để sửa crash. Mỗi build phải:

1. Có archive/IPA/provenance riêng.
2. Dùng UUID/dSYM đúng binary mới.
3. Có crash diagnostics filter theo build, không gộp hai phiên bản chỉ theo title.
4. Kiểm tester đã cài build nào khi báo issue.
5. Reproduce migration từ build trước nếu có dữ liệu cần giữ.
6. Kiểm upload/approval và trạng thái store theo current rules.
7. Giữ symbols của build cũ vì users có thể vẫn cài nó.

Marketing version là **nhãn cho sản phẩm**, còn **build number + actual image UUID + source/CI artifact** phục vụ chẩn đoán.

## 20. Câu hỏi tự kiểm tra

1. Vì sao một IPA đã ký hợp lệ vẫn có thể không symbolicate crash?
2. dSYM khác gì source files, symbol table và DWARF?
3. Mach-O LC_UUID có vai trò gì trong crash symbolication?
4. Nếu hai dSYM cùng tên `FieldJournal.app.dSYM` nhưng UUID khác, nên chọn bằng tiêu chí nào?
5. Tại sao `CFBundleShortVersionString`/`CFBundleVersion` chưa đủ khẳng định đúng dSYM?
6. Một Git commit được build lại có chắc tạo UUID giống hệt không? Vì sao?
7. Để giải frame, cần những trường nào ngoài UUID?
8. Architecture `arm64` và `arm64e` có thể dùng dSYM thay nhau khi UUID khác không?
9. App executable, dynamic framework và share extension có UUID riêng thế nào?
10. Static library code có luôn tạo runtime binary image riêng không?
11. Vì sao cần tìm đúng **image chứa PC** thay vì chỉ process name?
12. `xcrun dwarfdump --uuid` đọc thông tin gì từ binary và dSYM?
13. `codesign -dv` có chứng minh dSYM match UUID không?
14. Chênh lệch giữa image load address và PC trong fixture `0x1000012A0 - 0x100000000` là bao nhiêu hex?
15. Đổi `0x12A0` sang decimal được bao nhiêu?
16. Với MediaDecoder PC `0x104001F40` và base `0x104000000`, offset bao nhiêu hex/decimal?
17. Trong `atos`, `-l` cần địa chỉ nào khi symbolicate runtime PC?
18. Nếu đưa app dSYM để giải framework PC, lỗi logic là gì?
19. Vì sao `0x12A0` chưa phải source line number hoặc byte offset trong ZIP IPA?
20. Swift demangling có thể làm gì, và không thể tự cung cấp thông tin gì?
21. Compiler optimization/inlining ảnh hưởng stack và line mapping thế nào?
22. Khi dSYM khớp nhưng chỉ hiện function name, nên ghi trạng thái nào?
23. Vì sao phải checkout tested SHA thay vì đọc source `main` mới nhất?
24. Apple Xcode Organizer khác crash SDK về population và thời gian thu thập như thế nào?
25. TestFlight feedback có tự là crash report được symbolicate không?
26. Nếu vendor báo upload dSYM thành công, còn cần kiểm gì để chắc symbols đã xử lý?
27. Vì sao Crash SDK có thể không ghi crash xảy ra trước SDK initialization?
28. Apple có 12 reports và SDK 15 reports, có được suy 27 unique crashes không?
29. `EXC_BAD_ACCESS` có tự xác nhận một use-after-free ở code app không?
30. Phân biệt watchdog termination, Jetsam, hang và crash exception.
31. Một app bị OS reclaim khi chạy background có mặc nhiên là bug không?
32. MetricKit có bảo đảm gửi payload ngay sau mỗi crash không?
33. Làm sao phân biệt nguồn metrics để không trộn các mẫu số?
34. Với SDK W1 có 8 affected users/1.600 active users, tỷ lệ là bao nhiêu?
35. Với SDK W2 có 30 affected users/2.000 active users, tỷ lệ là bao nhiêu?
36. Chênh lệch W2 và W1 là bao nhiêu điểm phần trăm và tương đối?
37. Vì sao 75 crash events không dùng thay 30 affected users trong W2?
38. Theo fixture, crash 08:00 và SDK nhận 08:18 cùng ngày: elapsed time bao nhiêu?
39. Crash 20/11/2026 08:00 và Apple hiển thị 21/11/2026 21:10 UTC: chênh bao nhiêu giờ/phút?
40. Khi chỉ có dSYM B sai UUID, tại sao không được gắn vào Archive A dù hai bản có cùng version?
41. Một release symbol manifest tối thiểu cần những trường nào?
42. Vì sao cần lưu dSYM lâu hơn thời gian giữ artifact CI mặc định ở một số sản phẩm?
43. Những dữ liệu nào trong raw crash report cần scrub trước khi gửi sang kênh công khai?
44. Một dSYM có thể có thông tin nội bộ nhạy cảm dù không chứa private signing key không?
45. Nếu Share Extension crash mà app chính không có report, cần tìm image/symbol nào?
46. Nếu một issue xảy ra trên low-RAM iPhone và không có Swift crash stack, nên xem evidence nào?
47. Nếu hotfix build `240108` vẫn có marketing version `2.4.0`, cần gắn dSYM thế nào?
48. Flutter Dart symbols và native iOS dSYM có thay cho nhau không?
49. React Native JS source map có thể giải toàn bộ native Objective-C crash stack không?
50. Cần những bằng chứng gì để nói “crash của đúng bản phân phối đã được symbolicate đáng tin và sẵn sàng điều tra” mà không tuyên bố quá mức?

## 21. Kết luận: một crash report chỉ đáng tin khi có chuỗi nguồn gốc hoàn chỉnh

Kiểm symbol không phải một nút bấm “Upload dSYM” rồi đóng công việc. Một quá trình chẩn đoán chuẩn nối **binary đã thực sự phân phối**, **image UUID theo architecture**, **dSYM DWARF matching**, **program counter/load address**, **raw crash report**, **source revision** và **bằng chứng user impact**:

```text
REVIEWED BUILD
  tested full Git SHA + CI run/attempt + Xcode/scheme/config
       |
       v
ARCHIVE / DISTRIBUTION
  .xcarchive + .app executable + IPA checksum / store receipt
       |
       v
SYMBOL INVENTORY
  image name + UUID + architecture + exact dSYM + DWARF
       |
       v
CRASH DIAGNOSTIC
  .ips/.crash/SDK/MetricKit, exception/termination reason
  triggered thread + binaryImages + PC + image load address
       |
       v
VERIFIED SYMBOLICATION
  exact UUID/arch match + address resolution + confidence level
       |
       v
ROOT CAUSE TRIAGE
  device/OS + release code + lifecycle + notes/media/sync
       |
       v
FIX / RELEASE / OBSERVE
  new source/build/UUID/dSYM + TestFlight/device tests
  + privacy-safe monitoring + user-data recovery as needed
```

Trong fixture **Nhật ký hiện trường**, crash `CR-084-A` trên `FieldJournal`/arm64 có UUID `11111111-2222-3333-4444-555555555555`, phù hợp **dSYM A**, **không phù hợp dSYM B** dù cùng nhãn marketing version. Với base `0x100000000`, PC `0x1000012A0`, offset minh họa là `0x12A0 = 4.768 bytes`. Nếu frame nằm trong `MediaDecoder.framework`, phải dùng **framework UUID/dSYM/load address riêng**, không lấy symbols của app chính. Một report đầy đủ symbols giúp tìm nguyên nhân nhanh hơn, nhưng không thay việc tái hiện, kiểm data integrity và đo impact thực tế.

Các số liệu **8/1.600 = 0,50%**, **30/2.000 = 1,50%**, chênh **+1,00 điểm phần trăm**, độ trễ **18 phút/37 giờ 10 phút**, các UUID, đường dẫn và **80 ca SYM** đều là **dữ kiện synthetic**; chúng không xác nhận crash nào đã xảy ra hoặc symbol tool đã trả một source line cụ thể. Khi chỉ có function name, ghi `FUNCTION_ONLY`; khi thiếu image UUID/dSYM hoặc report chưa về, ghi `UNKNOWN/SYMBOL_GAP`; không bịa thông tin để dashboard trông đầy đủ.

Với ứng dụng có ảnh, dữ liệu ngoại tuyến và tác vụ nền, cần phân biệt **crash thực, watchdog, Jetsam, UI hang và background process termination**, đồng thời bảo vệ ghi chú/ảnh của người dùng và giới hạn dữ liệu chẩn đoán. Với ứng dụng Flutter, React Native hay Kotlin Multiplatform, phải giữ **symbols của runtime shared code lẫn native iOS images** phù hợp từng toolchain; iOS dSYM vẫn cần UUID matching cho binary phân phối.

**Thông điệp cuối:** bản phân phối iOS chỉ thực sự **sẵn sàng điều tra crash** khi team chứng minh được **đây là đúng binary, symbols của đúng binary đã được lưu và truy cập theo quyền, diagnostics được diễn giải đúng loại, dữ liệu đo có giới hạn được nêu rõ, và có đường an toàn để bảo vệ người dùng cùng dữ liệu nếu lỗi xảy ra**. Chưa chạy build hoặc chưa có report thật thì ghi **NOT_RUN/UNKNOWN**, không thay bằng một kết luận bảo đảm chất lượng.









