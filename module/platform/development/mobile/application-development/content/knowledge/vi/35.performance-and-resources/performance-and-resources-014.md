# Đối chiếu mã bản dựng với ký hiệu gỡ lỗi khi đọc báo cáo lỗi native từ Android NDK và iOS

## 1. Khi stack trace có tên hàm “hợp lý” nhưng chỉ nhầm dòng nguồn

Một ứng dụng Android dùng C++ để nén ảnh; ứng dụng iOS dùng Swift và thư viện native giải mã ảnh. Sau khi phát hành, một thiết bị gửi báo cáo `SIGSEGV` hoặc `EXC_BAD_ACCESS` chỉ gồm địa chỉ hex. Kỹ sư tìm thấy symbol file và giải mã địa chỉ thành tên hàm. **Nhưng nếu symbols thuộc build khác, hàm và line có thể trông rất đáng tin dù hoàn toàn sai.** Chẩn đoán native phải bắt đầu từ việc **chứng minh crash image và symbols được sinh từ cùng một native binary**, rồi mới xét nguyên nhân.

Bài **“Đối chiếu mã bản dựng với ký hiệu gỡ lỗi khi đọc báo cáo lỗi native từ Android NDK và iOS”** thuộc chương **“Hiệu năng và tài nguyên”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module hướng dẫn thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng. Native crash thường liên quan memory, codec, I/O hoặc ảnh; nếu symbolication sai, kỹ sư có thể sửa nhầm source và bỏ sót lỗi tài nguyên nghiêm trọng.

### 1.1. Tình huống Delivery (fixture giảng dạy)

- Nhân viên **A**, tenant `org-1`, có đơn **73** và chứng từ `proof-73` kích thước **18 MiB = 18.874.368 byte**, upload qua operation `op-73`.
- Nhân viên **B**, tenant `org-2`, chỉ có đơn **91**. B không được xem ảnh/cache A, kể cả callback codec A đến sau B login.
- Backend bảo đảm **tối đa một receipt `BB-73`** cho cùng operation `op-73`, kể cả khi client retry.
- Android sử dụng thư viện C++ **`libproofcodec.so`**; iOS dùng một module giả định **`ProofCodec.framework`**. Đây là tên minh họa, không phải dependency có sẵn trong project.
- Hai bản phát hành cùng versionName **2.4.0** nhưng mã build lần lượt **420** và **421**.

Các identity **giả lập, không phải ID từ máy thật**:

| Artifact | Release 420 | Release 421 |
| --- | --- | --- |
| Android `versionCode` | `420` | `421` |
| Android `libproofcodec.so`, ABI `arm64-v8a`, ELF Build ID | `7ac40f28e906b153` | `de21f7accc104e2b` |
| iOS `Delivery.app/Delivery`, `arm64`, Mach-O UUID | `A1B2C3D4-1111-2222-3333-444455556666` | `A1B2C3D4-1111-2222-3333-444455557777` |
| Test case | Crash xảy ra ở 420 | Chỉ có symbols 421: **KHÔNG ĐƯỢC dùng** |

Một app có thể chứa **nhiều** image `.so`, framework, extension và nhiều ABI khác nhau; **mỗi native image/slice có identity riêng**. Không được lấy UUID app chính để symbolicate frame của `ProofCodec.framework` hoặc lấy Build ID của `libc.so` thay cho `libproofcodec.so`.

### 1.2. Mục tiêu học tập

Sau bài, học viên có thể:

1. Phân biệt app version/build number, Git SHA, build variant/ABI, native image identity và symbol artifact.
2. Đọc Android tombstone: signal, PC, fault address, `.so` path, thread, ABI và ELF Build ID.
3. Dùng `ndk-stack`, `llvm-readelf` và symbol tools với đúng unstripped `.so`/Build ID.
4. Phân biệt symbols **NDK C++** với **R8 `mapping.txt` cho Kotlin/Java DEX**.
5. Cấu hình native debug symbol level `SYMBOL_TABLE`/`FULL` và lưu `native-debug-symbols.zip`.
6. Đọc iOS `.ips`, binary image UUID, architecture và load addresses.
7. Đối chiếu `dSYM` bằng `dwarfdump --uuid` rồi symbolicate đúng bằng Xcode, `atos` hoặc `xcrun crashlog`.
8. Phát hiện khi same filename, versionName hoặc Git SHA **không đủ khẳng định build match**.
9. Thiết kế release artifact manifest, validation “fail closed”, retention, upload CI và kiểm third-party symbols.
10. Triển khai runbook triage, bộ kiểm thử và bài thực hành đối chiếu mà không bịa source line khi thiếu symbols.

## 2. Năm lớp danh tính không được đánh đồng

| Lớp | Android | iOS | Công dụng |
| --- | --- | --- | --- |
| **App release** | package, `versionCode`, signed AAB/APK, variant | bundle ID, CFBundleVersion, signed archive/IPA | Tìm release artifact candidate |
| **Mã nguồn/toolchain** | Git SHA, NDK/Clang/AGP/CMake, flags | Git SHA, Swift/Clang/Xcode, build settings | Tái hiện, audit thay đổi |
| **Native image** | ELF `.so` + ABI + `.note.gnu.build-id` | Mach-O executable/framework + architecture + `LC_UUID` | **Khóa matching chủ yếu** |
| **Debug symbols** | Unstripped `.so`/native symbols ZIP, DWARF | `.dSYM`/DWARF binary của từng image | Khôi phục function/file/line |
| **Runtime address** | Tombstone PC relative address, maps/ASLR | Raw crash address, image load base/slide, UUID | Chọn đúng offset để giải mã |

**Fail-closed rule:** filename giống **chưa đủ**; versionName giống **chưa đủ**; commit giống **chưa đủ**; SHA-256 của ZIP symbols **không thay thế** Build ID/UUID. Phải xác minh **đúng image + đúng kiến trúc + đúng native identity** rồi mới chấp nhận tên hàm/line.

### 2.1. Vì sao cùng commit có thể sinh hai binaries?

- Debug/release, `-O0`/`-O2`, sanitizers, LTO và link flags khác.
- Thay compiler/NDK/Xcode, native dependencies, generated sources hoặc linker.
- Build nondeterminism; CI runner và build system khác.
- Android multi-ABI `arm64-v8a`/`armeabi-v7a`/`x86_64`.
- iOS có main executable, framework, app extension hoặc XCFramework slices khác.
- Một số thư viện third-party có lịch build/phát hành **độc lập** với app.
- AAB có thể được phân phối thành split APKs/ABI-targeted artifacts trên thiết bị.

Git SHA rất hữu ích để truy source, nhưng không **chứng minh** unstripped symbols thuộc native image đã crash. Cần Build ID/UUID của image thực tế.

## 3. Quy trình hai pha: xác minh danh tính, rồi điều tra nguyên nhân

~~~mermaid
flowchart TD
    A["Nhận report và app/build metadata"]
    B{"Nền tảng native?"}
    C["NDK: ELF image + ABI + Build ID"]
    D["iOS: Mach-O image + arch + UUID"]
    E["Tra kho release artifacts"]
    F{"Native identity khớp?"}
    G["Unstripped .so và native symbols"]
    H["dSYM đúng UUID/slice"]
    I["Symbolicate PC/address"]
    J["Đối chiếu exact source revision và optimizations"]
    K["Repro / hypothesis / regression"]
    L["Không khớp: MISSING/MISMATCH; dừng gán line"]
    A --> B
    B -->|Android| C --> E
    B -->|Apple| D --> E
    E --> F
    F -->|Sai hoặc thiếu| L
    F -->|Đúng Android| G --> I
    F -->|Đúng iOS| H --> I
    I --> J --> K
~~~

**Pha 1 — build/symbol match:** trả lời “tôi có đúng ký hiệu của binary này không?”. **Pha 2 — root cause:** từ frame đã giải mã đi sang caller, regs, heap/buffer ownership, input và OS lifecycle. Một dòng `proof::decodeRow` chỉ là **điểm gần lỗi**, không tự chứng minh buffer được tạo sai ở đâu.

## 4. Phân biệt R8, ELF và Mach-O symbols

| Trace | File đúng | Tool | Không dùng |
| --- | --- | --- | --- |
| Android Java/Kotlin `a.b.c(SourceFile:7)` | R8 `mapping.txt` cùng DEX build | `retrace`/Play/Crashlytics nếu đã cấu hình | `ndk-stack` cho Java names |
| Android C/C++ `pc ... libproofcodec.so` | Unstripped `.so`/`native-debug-symbols.zip` cùng Build ID và ABI | `ndk-stack`/`llvm-symbolizer` | R8 `mapping.txt` |
| iOS Swift/Obj-C/C++ `Delivery 0x...` | dSYM cùng image UUID và arch | Xcode, `xcrun crashlog`/`atos` | Android native symbols |
| Flutter/Dart hoặc React Native JS frames | AOT/JS symbols + source map đúng bundle | Tool theo framework layer | Một dSYM giải tất cả JS |
| Thư viện bên thứ ba/native engine | Symbols đúng binary vendor và ID riêng | Tool theo binary format | Symbols của app main executable |

**Android Kotlin/Java và C/C++ có thể cùng xuất hiện trong một incident**. Một báo cáo đã R8 retrace Java frames **không chứng minh** NDK native frames đã symbolicate. Tương tự iOS app dSYM đúng UUID **không tự đủ** cho third-party `ProofCodec.framework`.

## 5. Android tombstone: đọc đúng image, ABI, PC và Build ID

Ví dụ log/tombstone **giả lập**:

~~~text
*** *** *** *** *** *** *** *** *** *** *** *** *** *** *** ***
Build fingerprint: 'fixture/android/deviceX:16/...'
ABI: 'arm64'
Timestamp: 2026-12-15 10:01:07.000+0700
pid: 8821, tid: 8930, name: ProofCodecWorker
>>> com.example.delivery <<<
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
fault addr 0x0000000000000000
    x0  0000000000000000
    pc  0000007fabc12a40
backtrace:
    #00 pc 0000000000012a40 /data/app/.../lib/arm64/libproofcodec.so
        (proof::decodeRow(unsigned char*)+84)
        (BuildId: 7ac40f28e906b153)
    #01 pc 0000000000008b90 /data/app/.../lib/arm64/libproofcodec.so
        (proof::resizeAndEncode()+120)
        (BuildId: 7ac40f28e906b153)
    #02 pc 0000000000034d10 /system/lib64/libc.so (...)
        (BuildId: <system-build-id>)
~~~

Tombstone thực có format khác nhau theo Android/ABI; không phải frame nào cũng có symbol names. Khi đọc:

1. `SIGSEGV` là invalid memory access; `fault addr=0` gợi ý null-near access, **chưa là root product cause**.
2. `pid` khác `tid`: native fault ở **worker**. Main UI stack có thể không thể hiện đầy đủ đường gọi trước đó.
3. `ABI: arm64` → tìm `arm64-v8a` symbols; không sử dụng `x86_64` simulator library.
4. `libproofcodec.so` và `BuildId: 7ac40f28e906b153` → chọn **release 420**.
5. Backtrace `pc 0x12a40` được tombstone trình bày là **giá trị tương đối phục vụ symbolication**; không đưa register PC địa chỉ tuyệt đối `0x7fabc12a40` thẳng vào tool cần relative address.
6. `libc.so` có Build ID riêng của OS; dùng system symbols phù hợp OS nếu cần, không gán line app.
7. Nên giữ full tombstone/memory map/registers đã được **redact**, vì source line chưa giải thích toàn bộ buffer lifetime.

### 5.1. Tại sao versionCode chỉ giúp khoanh vùng?

AAB/split APK/native third-party dependencies có thể khiến một bản app chứa nhiều image IDs; versionCode giúp chọn **tập release artifacts**, còn Build ID của **đúng image trong crash** mới chốt symbol file. Nếu report thiếu Build ID, cần tìm fuller tombstone/memory map hoặc binary inventory từ release/device; chỉ dùng fallback path/hash với **confidence thấp và ghi rõ chưa xác nhận**, không suy chắc.

## 6. ELF Build ID và kiểm binary đã strip/unstripped

ELF `.so` có thể mang note `.note.gnu.build-id`. Android tombstone thường hiển thị Build ID khi binary có note tương ứng. Dùng tool đọc metadata của **file phân phối** và **file unstripped**:

~~~bash
# Chỉ là ví dụ; thay host-tag/NDK/version/ABI cho dự án thực.
NDK_BIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"

"$NDK_BIN/llvm-readelf" -n \
  release420/arm64-v8a/libproofcodec.so

"$NDK_BIN/llvm-readelf" -n \
  symbols420/arm64-v8a/libproofcodec.so

# Hai ELF phải có cùng Build ID của frame trong tombstone.
# Không chọn lib 421 chỉ vì filename cũng là libproofcodec.so.
~~~

`linux-x86_64` chỉ là host tag minh họa; Windows/macOS cần host toolchain phù hợp. `llvm-readelf`/`readelf` và các tiện ích trong NDK có thể thay đường dẫn giữa các phiên bản. Đây là lệnh **đọc**, không build lại. Một `sha256sum` dùng để kiểm integrity lưu trữ có ích, nhưng **stripped và unstripped .so thường có hash khác nhau** dù chia sẻ Build ID. Vì vậy hash file **không thay** Build ID matching.

### 6.1. Build ID không phải chữ ký xác thực

Build ID là identity kỹ thuật do linker phát sinh, **không là chữ ký tin cậy trước attacker**. Release registry vẫn phải bảo vệ:
- signed AAB/APK, integrity và artifact SHA-256;
- archive immutable hoặc versioned retention;
- CI permissions, audit ai upload symbols;
- manifest cho từng ABI/image, không chỉ một thư viện;
- third-party symbols theo supply-chain provenance;
- không ghi đè symbols 420 bằng 421 khi build mới.

## 7. Cấp native symbols trong Android Gradle Plugin

Android hướng dẫn cấu hình `ndk.debugSymbolLevel` ở release:

~~~kotlin
// build.gradle.kts — ví dụ Android Gradle Plugin hỗ trợ.
android {
    buildTypes {
        getByName("release") {
            ndk {
                debugSymbolLevel = "FULL"
            }
        }
    }
}
~~~

| Native symbol level | Khả năng khôi phục | Cần kiểm |
| --- | --- | --- |
| **`SYMBOL_TABLE`** | Chủ yếu tên hàm/symbol, phù hợp grouping | Thường thiếu file/line |
| **`FULL`** | Hàm, file và line nếu DWARF có đủ | Dung lượng symbol ZIP, quyền truy cập |
| **Không có symbols** | Raw `pc` và tên library ít chi tiết | Ghi MISSING, truy archive |
| **Vendor .so stripped trước khi nhập** | AGP không thể tái tạo DWARF đã mất | Yêu cầu vendor unstripped/symbol bundle |

Với AAB, AGP có thể đóng gói native debug metadata để Google Play sử dụng; với APK/manual upload, build thường tạo **`app/build/outputs/native-debug-symbols/release/native-debug-symbols.zip`** (đường dẫn phụ thuộc variant/AGP). Play Console/Android Vitals chỉ hiện symbolicated native stacks nếu file symbols được cung cấp và khớp. Google nêu giới hạn khoảng **1,6 GiB** cho debug-symbols archive, cần chọn level theo policy.

**Không nhầm `FULL` với ship unstripped .so cho mọi người dùng.** Mô hình phổ biến: ship stripped binary để giảm kích thước, lưu symbols **ngoài app** theo đúng build. Nếu dependency đã strip toàn bộ debug info trước khi cung cấp, không thể yêu cầu AGP tạo lại source lines đã mất.

### 7.1. Những artifact cần giữ theo release

- Final signed APK/AAB, applicationId, versionCode, variant, source SHA và hashes.
- Native images **theo ABI**, mỗi image `BuildId` và SHA-256 (để kiểm integrity).
- Unstripped image/symbol ZIP từ đúng final link; metadata `SYMBOL_TABLE` hay `FULL`.
- R8 mapping tương ứng cùng DEX build nếu app Kotlin/Java đã obfuscate.
- NDK/Clang/CMake/AGP flags, version, third-party binary + symbol provenance.
- Bằng chứng symbol upload to Play/Crashlytics nếu tích hợp, không chỉ “đã chạy task”.
- Kiểm ảnh/module thứ ba **riêng**, không gắn Build ID app main cho mọi image.

**Không** đóng gói chứng từ khách hàng hoặc raw crash dump chứa PII vào release symbol registry; hai loại lưu trữ có chính sách riêng.

## 8. Android `ndk-stack`: dùng unstripped image đúng ABI và Build ID

`ndk-stack` thuộc Android NDK dùng để biến các địa chỉ của crash từ `adb logcat` hoặc tombstone thành tên hàm/`source-file:line` khi có **unstripped shared libraries** đúng build. Công cụ dùng `-sym` chỉ tới directory symbols và `-dump` đọc log. Theo hướng dẫn Android, khi copy tombstone **đừng bỏ dòng header dấu sao**, vì parser cần nhận diện block. Tham khảo [Android: ndk-stack](https://developer.android.com/ndk/guides/ndk-stack).

### 8.1. Cấu trúc artifact archive độc lập release

~~~text
artifacts/
  android/
    release-420/
      signed/
        delivery-420.aab
      symbols/
        arm64-v8a/
          libproofcodec.so       # unstripped, BuildId 7ac40f28e906b153
        armeabi-v7a/
          libproofcodec.so       # DIFFERENT ABI, BuildId riêng
      native-debug-symbols.zip
      mapping.txt               # chỉ cho Java/Kotlin
    release-421/
      symbols/
        arm64-v8a/
          libproofcodec.so       # BuildId de21f7accc104e2b
~~~

Tên thư mục là mẫu; điều quan trọng là **không trộn artifacts 420/421**. Đường dẫn unstripped AGP thường nằm trong `app/build/intermediates/cxx/<build-type>/<hash>/obj/<abi>` theo toolchain hiện dùng; không hardcode một hash vì thay đổi sau mỗi build.

### 8.2. CLI giải dump từ đúng symbols

~~~bash
# Trên developer workstation có NDK phù hợp.
# Đã xác thực Build ID 7ac40f28e906b153 của symbols420/arm64-v8a.
"$ANDROID_NDK_HOME/ndk-stack" \
  -sym symbols420/arm64-v8a \
  -dump native-crash-420.txt
~~~

Thứ tự kiểm:
1. Đây là **native signal/tombstone**, không phải `NullPointerException` Java.
2. Crash xảy ra ở `versionCode=420`, ABI `arm64`, module `libproofcodec.so`.
3. Build ID của unstripped library **trùng đúng** `7ac40f28e906b153` trên report.
4. Dump còn header `*** ...` và full backtrace, không bị cắt khi copy.
5. Tool version hỗ trợ cú pháp và ABI này.
6. Result được lưu kèm identity của symbol file và source revision.

**Không tái biên dịch cùng Git SHA rồi coi unstripped output mới là symbols của bản đã phát hành.** Rebuild có thể đổi layout, Build ID, inlining và line mapping. `ndk-stack` giải được tên hàm nhưng chưa có DWARF source line thì vẫn không được tự ghi “file:line”.

### 8.3. Xử lý output không đủ

| Dấu hiệu | Giả thuyết cần kiểm |
| --- | --- |
| Chỉ raw PC address | Sai ABI/build, stripped symbols, address convention |
| Parser không nhận diện | Thiếu header dấu sao, dump không đầy đủ |
| Có function, không có line | Chỉ `SYMBOL_TABLE` hoặc DWARF thiếu |
| Chỉ `libc/libart` có tên hàm | Symbols của app image chưa đúng/chưa có |
| Source line sai logic | **Tái kiểm Build ID**, toolchain và optimization |
| Third-party native SDK thiếu symbols | Yêu cầu vendor unstripped artifact đúng ID |

## 9. LLVM NDK tools: đọc ELF notes và giải relative PC đúng địa chỉ

Sau khi khớp identity, có thể dùng `llvm-addr2line` hoặc `llvm-symbolizer` để giải từng address. Tombstone Android thường in frame `pc` dưới dạng image-relative value phù hợp symbol tools, nhưng register PC/memory map dùng **địa chỉ tuyệt đối**; không trộn hai loại.

### 9.1. Ví dụ đọc và giải address

~~~bash
# Host tag trong ví dụ là linux-x86_64, cần thay cho máy thật.
NDK_BIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
SO="symbols420/arm64-v8a/libproofcodec.so"

# Bắt buộc so Build ID trước:
"$NDK_BIN/llvm-readelf" -n "$SO"

# Tombstone backtrace chứa các relative pc này:
"$NDK_BIN/llvm-addr2line" -C -f -i -e "$SO" 0x12a40 0x8b90

# Một cách khác theo phiên bản LLVM:
"$NDK_BIN/llvm-symbolizer" --obj="$SO" 0x12a40
~~~

`-C` demangle C++; `-f` hiển thị function; `-i` xem inlining khi tool/version hỗ trợ. Nếu trả `??:0`, chưa chắc compiler lỗi: có thể DWARF không có, PC cần normalize theo image, wrong ABI hoặc Build ID mismatch.

### 9.2. Ví dụ phân biệt PC và absolute address

Giả sử một bộ trace giả có ELF base `0x0000007fabc00000` và register PC tuyệt đối `0x0000007fabc12a40`. Phép trừ toán học của **chính giả thiết này**:

\[
0x7fabc12a40 - 0x7fabc00000 = 0x12a40.
\]

Tuy nhiên thực tế ELF có `p_vaddr`/`p_offset`, load bias, PC adjustments theo ABI và tombstone có thể **đã chuẩn hóa PC**. Không lấy mọi report rồi trừ base tùy tiện. Nếu tombstone đã in `#00 pc 0000000000012a40` thì hãy bắt đầu từ relative value ấy, kiểm tool docs/program headers trước khi chuyển đổi.

### 9.3. Tác động của tối ưu native

LTO/`-O2`/inlining/tail calls có thể:
- làm thiếu caller frame hoặc trả nhiều inlined functions;
- khiến source line trỏ vào template/macro/helper;
- tối ưu biến mất khỏi DWARF;
- khiến fault xảy ra ở `decodeRow()` dù buffer đã bị hỏng từ callback khác.

Đối chiếu binary/symbol là **điều kiện cần**, không tự là root-cause confirmation. Sau symbolication còn cần registers, heap/buffer lifetime, JNI parameters, OS state, data race và test tái hiện.

## 10. JNI nối Kotlin/Java với C++: một incident có thể cần nhiều loại symbol

Ví dụ hành trình Delivery:

~~~text
Android Compose: user chọn chứng từ
 -> Kotlin ProofViewModel.prepareProof()
  -> Kotlin ProofRepository.stage()
   -> JNI ProofCodecBridge.decodeNative()
    -> libproofcodec.so / proof::decodeRow()
     -> SIGSEGV
~~~

- Nếu DEX `ProofRepository` được R8 obfuscate, dùng `mapping.txt` đúng Kotlin/Java build.
- Nếu `libproofcodec.so` phát `SIGSEGV`, dùng Build ID + unstripped `.so` đúng ABI.
- Một `JNI DETECTED ERROR IN APPLICATION` có thể là contract violation ở JNI boundary.
- Function fault nằm ở native chưa chứng minh vendor bug: buffer có thể đã giải phóng/tái dùng sau logout/session switch.
- `libc`/`libart` thuộc system image với symbols/build IDs riêng của OS.
- Swift/Flutter/React Native cũng cần theo **ngôn ngữ/layer thực tế**, không một loại file symbols giải hết.

Muốn tái hiện memory corruption, cân nhắc AddressSanitizer/HWASan/CheckJNI theo toolchain và thiết bị hỗ trợ; không nói các công cụ này luôn chạy được trên mọi physical device hoặc production release.

## 11. iOS `.ips`: Binary Images chứa UUID của từng native image

iOS crash report có exception/termination reason, crashed thread(s), raw stack addresses và metadata loaded binaries. Mach-O images có **UUID theo slice architecture**. dSYM chứa DWARF symbols và được ghép với **đúng Mach-O UUID**. Đọc [Apple: Adding identifiable symbol names](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report/).

### 11.1. Mẫu crash report iOS giả lập

~~~text
Incident Identifier: fixture-ips-native-420
Process: Delivery [802]
Identifier: com.example.delivery
Version: 2.4.0 (420)
Code Type: ARM-64 (Native)
OS Version: iPhone OS 26.x (fixture)
Exception Type: EXC_BAD_ACCESS (SIGSEGV)
Triggered by Thread: 8

Thread 8 Crashed:
0   ProofCodec 0x0000000104c012a0 0x104c00000 + 4768
1   ProofCodec 0x0000000104c008b0 0x104c00000 + 2224
2   Delivery   0x00000001040020d0 0x104000000 + 8400
3   libswift_Concurrency.dylib ...

Binary Images:
0x104000000 - 0x1045fffff Delivery arm64
    <A1B2C3D4-1111-2222-3333-444455556666> /.../Delivery.app/Delivery
0x104c00000 - 0x104dfffff ProofCodec arm64
    <B9A10000-4444-5555-6666-777788889999> /.../ProofCodec.framework/ProofCodec
~~~

**Tất cả địa chỉ và UUID là fixture**, không là Apple crash thật. Report thực có thể có format `.ips` JSON với `usedImages`/`threads`/`imageOffset` thay vì khối text. Cần phân biệt:
- Frame #0 thuộc **ProofCodec**, UUID `B9A10000-4444-5555-6666-777788889999`; cần **ProofCodec.framework.dSYM** đúng UUID.
- Frame #2 thuộc **Delivery**, UUID `A1B2C3D4-1111-2222-3333-444455556666`; cần **Delivery.app.dSYM** đúng UUID.
- dSYM Delivery không giải được ProofCodec chỉ vì cả hai nằm trong cùng IPA.
- Architecture `arm64` từ crash cần trùng **slice** của dSYM. Simulator/x86_64 symbols không hợp lệ cho iPhone physical.
- `EXC_BAD_ACCESS` gợi ý memory access fault; không chứng minh cụ thể “nil optional” hoặc lỗi trong Swift.

### 11.2. Những trường nên lưu ngay

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| Bundle/build | `com.example.delivery, 420` | Tra archive candidate |
| OS/architecture | `iOS26/arm64` | Chọn đúng slice |
| Exception/thread | `EXC_BAD_ACCESS, Thread 8` | Bắt đầu từ fault thread |
| Image | `ProofCodec` | Biết module chứa frame |
| Image UUID | `B9A10000-4444-5555-6666-777788889999` | **Tìm dSYM chính xác** |
| Load base | `0x104c00000` | Giải absolute address bằng atos |
| PC | `0x104c012a0` | Address to symbolicate |
| Source commit | Tra release artifact manifest | Đối chiếu source sau decode |
| Other images | `Delivery/libswift...` | Có thể cần symbols khác |

## 12. iOS `dSYM`: chỉ khớp theo UUID và architecture, không theo filename

`.dSYM` chứa DWARF debug info cho compiled Mach-O; Xcode archive thường giữ dSYM app/framework. Theo Apple, binary và dSYM chỉ tương thích khi **build UUID trùng**. Xem [Apple: Locating a missing debug symbol file](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file).

### 12.1. Lấy UUID từ binary và dSYM

~~~bash
# Chỉ chạy trên macOS có Xcode Command Line Tools.
# Đường dẫn .xcarchive giả định của bản phân phối 420.
xcrun dwarfdump --uuid \
  "Delivery.xcarchive/Products/Applications/Delivery.app/Delivery"

xcrun dwarfdump --uuid \
  "Delivery.xcarchive/dSYMs/Delivery.app.dSYM"

# Native framework cần kiểm riêng UUID của nó:
xcrun dwarfdump --uuid \
  "Delivery.xcarchive/dSYMs/ProofCodec.framework.dSYM"
~~~

Với fixture:
- `Delivery` arm64 UUID và `Delivery.app.dSYM` arm64 UUID phải đều là `A1B2C3D4-1111-2222-3333-444455556666`.
- `ProofCodec.framework.dSYM` arm64 UUID phải là `B9A10000-4444-5555-6666-777788889999` để tra frame #0.
- `Delivery.app.dSYM` từ release421 có UUID `A1B2C3D4-1111-2222-3333-444455557777`, **không được dùng** cho crash420.

Tên .dSYM giống, build display name giống hoặc source SHA giống vẫn chưa đủ. Với XCFramework/multi-arch, phải chọn **đúng architecture slice**.

### 12.2. Tìm dSYM missing theo UUID

~~~bash
# Spotlight indexing trên macOS cần tìm thấy thư mục archive.
mdfind "com_apple_xcode_dsym_uuids == A1B2C3D4-1111-2222-3333-444455556666"

# Luôn xác minh lại file được tìm:
xcrun dwarfdump --uuid "/path/to/Delivery.app.dSYM"
~~~

Nếu crash ở ProofCodec, dùng UUID **ProofCodec** trong lệnh tìm, không phải UUID Delivery. Nếu không tìm thấy, kiểm Xcode archive đúng build và symbols từ vendor. Nếu không phục hồi được dSYM đúng UUID, ghi `MISSING_DSYM`, không đoán line Swift từ binary “tương tự”.

## 13. iOS `atos`/`crashlog`: dùng địa chỉ và loaded image tương ứng

Apple hướng dẫn dùng Xcode Crashes, `xcrun crashlog` cho full report hoặc `atos` cho từng address nếu có **đúng DWARF binary, architecture, load address và UUID**.

### 13.1. `atos` cho đúng framework image

~~~bash
# macOS/Xcode, SYMBOLS ĐÃ MATCH UUID trước đó.
xcrun atos \
  -arch arm64 \
  -o "ProofCodec.framework.dSYM/Contents/Resources/DWARF/ProofCodec" \
  -l 0x104c00000 \
  -i \
  0x104c012a0

# Main app frame dùng base và dSYM khác:
xcrun atos \
  -arch arm64 \
  -o "Delivery.app.dSYM/Contents/Resources/DWARF/Delivery" \
  -l 0x104000000 \
  0x1040020d0
~~~

Theo fixture, `0x104c012a0 − 0x104c00000 = 0x12a0 = 4.768 byte`. **Không** dùng base của Delivery `0x104000000` để giải frame ProofCodec. Đối với crash kernel/special address spaces Apple có `-textExecAddress`; với report thông thường dùng đúng image load address và format. Không tự trừ một offset trừ khi biết convention của tool.

### 13.2. `crashlog` và auto symbolication

~~~bash
# Khi Xcode/LLDB phiên bản sử dụng hỗ trợ crashlog:
xcrun crashlog "/path/to/native-crash-420.ips"
~~~

Xcode Organizer có thể tự symbolicate khi dSYMs cần thiết đã được tìm; đừng coi “dashboard có crash group” là bằng chứng **mọi native images** đã symbolicate. Nếu output chỉ là raw hex hoặc tên hàm thiếu line, hãy ghi **partial symbols**; nguyên nhân có thể là optimization, third-party stripped framework, missing OS symbols hoặc không khớp UUID.

### 13.3. ASLR và compiler optimizations

- ASLR làm **absolute loaded address** thay giữa các lần chạy; Mach-O UUID vẫn nhận diện build.
- `atos -l` và PC dùng **cùng image**; frame #0 ProofCodec không dùng Delivery load base.
- Optimized builds inline/tail-call Swift/C++; line có thể chỉ vào compiler-generated/macro/template.
- Swift `async/await` làm caller trước `await` biến mất khỏi stack hiện tại; dùng correlation breadcrumbs.
- Không sửa source chỉ vì `atos` trả một line có tên hợp lý; phải đối chiếu code đúng commit và tái hiện.

## 14. iOS release artifacts: archive theo app, framework và extension

Một release archive cần giữ riêng symbols của **mỗi native image có thể xuất hiện trên thiết bị**:

~~~text
release-420/
  Delivery.xcarchive/
    Info.plist
    Products/
      Applications/Delivery.app/Delivery
      Applications/Delivery.app/Frameworks/ProofCodec.framework/ProofCodec
    dSYMs/
      Delivery.app.dSYM
      ProofCodec.framework.dSYM
      [other generated image dSYMs]
  distribution/
    Delivery-420.ipa
  artifact-manifest.json
  integrity/
    sha256-records
~~~

Các đường dẫn chỉ minh họa; cấu trúc thực phụ thuộc Xcode/dependencies. **Dynamic framework** có image UUID/dSYM riêng. **Static .a** được linked vào final executable/framework thường **không là image riêng trong crash**: symbols cần tìm trong dSYM của **containing final Mach-O image**, không tự giả có dSYM runtime cho .a.

### 14.1. Quy trình khi thiếu dSYM

1. Đọc UUID/arch của **image xuất hiện trong report**.
2. Tra đúng archive build420 và kiểm binary/dSYM UUID.
3. Tra crash reporting service upload status và actual symbolication.
4. Với third-party dynamic frameworks, xin vendor dSYM **đúng UUID**.
5. Nếu vẫn thiếu, ghi `SYMBOLS_MISSING`, không khẳng định source line.
6. Không build lại source mới để “bù” dSYM cho binary đã ship.
7. Với bản App Store lịch sử có workflow Bitcode/recompile, có thể cần symbols dành cho **store-produced binary**; không mặc định quy trình Bitcode còn áp dụng trên Xcode/iOS hiện đại.

## 15. Artifact pipeline: không để build 421 ghi đè symbols 420

Một CI chạy nhiều `assembleRelease` hoặc `archive` có thể ghi đè thư mục output `release`, trong khi version/build đã khác. Giải pháp:

- Đặt release key gồm **platform + bundle/package + code/build number + variant + signed artifact digest**.
- Lưu một bản ghi **mỗi native image**: tên/path, architecture, Build ID/UUID, symbol path, symbol hash và toolchain.
- Archive symbols **ngay ở final link/distribution**, trước `clean`/rebuild.
- Dùng object storage immutable/versioned; tránh `latest/symbols.zip`.
- CI kiểm image ID **trước symbolication**, không chỉ file tồn tại.
- Nếu ID thiếu hoặc mismatched, trả `MISSING/MISMATCH` và **không fallback gần nhất**.
- Android AAB/split ABIs phải có manifests theo ABI; iOS app/framework/extensions theo UUID riêng.
- Vendor prebuilt symbols có provenance/version matching, không chỉ tag package.
- Bảo vệ native symbols khỏi public download vì có thể lộ source paths/function names.

**Quy tắc audit:** một phép giải mã line phải có liên kết có thể kiểm lại từ incident → image ID → symbols file → binary manifest → source revision.

## 16. Release manifest: chứng từ kỹ thuật nối signed build với symbols

Một **manifest artifact** là cách biến “chúng tôi đã lưu symbols” thành dữ liệu có thể kiểm được. Mỗi bản phân phối cần bản ghi build-level và tập image-level, trong đó **image ID không được ghi chung như một field duy nhất cho toàn app**.

### 16.1. Manifest Android giả định

~~~json
{
  "schemaVersion": 1,
  "platform": "android",
  "applicationId": "com.example.delivery",
  "versionName": "2.4.0",
  "versionCode": 420,
  "variant": "release",
  "sourceRevision": "example-source-rev-420",
  "signedArtifact": {
    "name": "delivery-420.aab",
    "sha256": "VERIFY_FROM_ACTUAL_BINARY"
  },
  "nativeImages": [
    {
      "image": "libproofcodec.so",
      "abi": "arm64-v8a",
      "identityType": "ELF_BUILD_ID",
      "identity": "7ac40f28e906b153",
      "symbolsFile": "symbols/arm64-v8a/libproofcodec.so",
      "symbolLevel": "FULL",
      "symbolsSha256": "VERIFY_FROM_ACTUAL_SYMBOL_FILE"
    }
  ],
  "r8Mapping": "mapping.txt",
  "symbolUpload": "NOT_RUN",
  "verification": "NOT_RUN"
}
~~~

Các hash `VERIFY_FROM_ACTUAL_BINARY` và status `NOT_RUN` **cố ý chưa điền**; không được chép vào manifest production như dữ liệu thật. Manifest này phải được **CI sinh từ artifacts thực**, ký/xác thực quyền truy cập tùy policy, rồi archive immutable.

### 16.2. Manifest iOS giả định

~~~json
{
  "schemaVersion": 1,
  "platform": "ios",
  "bundleId": "com.example.delivery",
  "shortVersion": "2.4.0",
  "buildNumber": "420",
  "sourceRevision": "example-source-rev-420",
  "archive": "Delivery.xcarchive",
  "images": [
    {
      "name": "Delivery",
      "architecture": "arm64",
      "identityType": "MACH_O_UUID",
      "identity": "A1B2C3D4-1111-2222-3333-444455556666",
      "dSYM": "dSYMs/Delivery.app.dSYM",
      "symbolUUID": "A1B2C3D4-1111-2222-3333-444455556666"
    },
    {
      "name": "ProofCodec",
      "architecture": "arm64",
      "identityType": "MACH_O_UUID",
      "identity": "B9A10000-4444-5555-6666-777788889999",
      "dSYM": "dSYMs/ProofCodec.framework.dSYM",
      "symbolUUID": "B9A10000-4444-5555-6666-777788889999"
    }
  ],
  "symbolUpload": "NOT_RUN",
  "verification": "NOT_RUN"
}
~~~

Lưu ý **runtime image “ProofCodec”** độc lập với “Delivery”; nếu `Delivery.app.dSYM` UUID đúng nhưng `ProofCodec.framework.dSYM` mất, frame native ProofCodec vẫn **không thể được symbolicate chính xác**. Có thể lưu signed IPA hash và Xcode archive hash riêng để truy provenance distribution.

### 16.3. Mối quan hệ giữa native identity và integrity hash

- ELF Build ID/Mach-O UUID để **đối chiếu binary và symbols**.
- SHA-256 signed artifact và symbol file để **kiểm integrity/quản lý registry**.
- Code signature để **kiểm phân phối** theo nền tảng; không thay debug UUID.
- Git SHA để **đọc source đúng revision** sau khi symbolication.
- Build toolchain/version để **giải thích khác biệt optimization** và tái tạo bug.
- Release ID/tenant môi trường để **nhóm crash reports**, không thay image-level identity.

Không sử dụng một hash của cả AAB/IPA để đoán UUID của third-party framework bên trong nếu không có manifest liên kết cụ thể.

## 17. Kiểm tra “fail closed” bằng Kotlin trước khi giải native address

Sau khi parser đọc crash report thành cấu trúc **đã kiểm dạng**, một gate thuần Kotlin có thể kiểm **platform, image name, ABI, kind và ID** trước khi cho phép tool symbolication. Code ví dụ chạy được về logic trong JVM unit module, **không tự parse tombstone hay thực thi native debugger**.

### 17.1. Policy matching rõ ràng

~~~kotlin
enum class NativePlatform { ANDROID, IOS }
enum class IdentityKind { ELF_BUILD_ID, MACH_O_UUID }

data class NativeImageIdentity(
    val platform: NativePlatform,
    val imageName: String,
    val architecture: String,
    val kind: IdentityKind,
    val identifier: String
)

enum class SymbolMatch {
    MATCH,
    SYMBOLS_MISSING,
    IDENTITY_MISSING,
    WRONG_PLATFORM,
    WRONG_IMAGE,
    WRONG_ARCHITECTURE,
    WRONG_KIND,
    WRONG_ID
}

fun matchNativeSymbols(
    crash: NativeImageIdentity,
    symbol: NativeImageIdentity?
): SymbolMatch {
    if (symbol == null) return SymbolMatch.SYMBOLS_MISSING

    val crashId = crash.identifier.trim()
    val symbolId = symbol.identifier.trim()
    if (crashId.isEmpty() || symbolId.isEmpty()) {
        return SymbolMatch.IDENTITY_MISSING
    }
    if (crash.platform != symbol.platform) {
        return SymbolMatch.WRONG_PLATFORM
    }
    if (crash.imageName != symbol.imageName) {
        return SymbolMatch.WRONG_IMAGE
    }
    if (crash.architecture != symbol.architecture) {
        return SymbolMatch.WRONG_ARCHITECTURE
    }
    if (crash.kind != symbol.kind) {
        return SymbolMatch.WRONG_KIND
    }
    return if (crashId.equals(symbolId, ignoreCase = true)) {
        SymbolMatch.MATCH
    } else {
        SymbolMatch.WRONG_ID
    }
}
~~~

**Giới hạn:** code giả định **parser đã chuẩn hóa tên image và architecture đúng quy ước**. Android tombstone `ABI arm64` cần mapping rõ sang artifact `arm64-v8a`, nhưng **không** được map `arm64e` iOS sang `arm64` hoặc x86_64/arm64 simulator một cách tùy tiện. Cũng cần kiểm image path/module namespace nếu có trùng tên, và nếu một toolchain dùng định dạng ID khác nhau, kiểm parser chứ không chỉ so text. Gate này là **mẫu policy**, không đủ xác thực chữ ký supply chain.

### 17.2. JUnit với build420 đúng và build421 sai

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NativeImageSymbolMatchTest {
    private val crash420 = NativeImageIdentity(
        platform = NativePlatform.ANDROID,
        imageName = "libproofcodec.so",
        architecture = "arm64-v8a",
        kind = IdentityKind.ELF_BUILD_ID,
        identifier = "7ac40f28e906b153"
    )

    @Test fun exactBuildAndAbiCanProceed() {
        assertEquals(
            SymbolMatch.MATCH,
            matchNativeSymbols(crash420, crash420.copy())
        )
    }

    @Test fun newerBuildMustNotBeUsed() {
        val symbols421 = crash420.copy(
            identifier = "de21f7accc104e2b"
        )
        assertEquals(
            SymbolMatch.WRONG_ID,
            matchNativeSymbols(crash420, symbols421)
        )
    }

    @Test fun wrongAbiIsRejectedEvenIfIdIsCopied() {
        val x86Symbols = crash420.copy(architecture = "x86_64")
        assertEquals(
            SymbolMatch.WRONG_ARCHITECTURE,
            matchNativeSymbols(crash420, x86Symbols)
        )
    }

    @Test fun missingSymbolsDoNotBecomeSuccess() {
        assertEquals(
            SymbolMatch.SYMBOLS_MISSING,
            matchNativeSymbols(crash420, null)
        )
    }

    @Test fun missingIdCannotBeSilentlyAccepted() {
        assertEquals(
            SymbolMatch.IDENTITY_MISSING,
            matchNativeSymbols(
                crash420,
                crash420.copy(identifier = "")
            )
        )
    }
}
~~~

Một hệ thống thật còn phải:
- kiểm symbols **lấy từ manifest đã xác thực**, không phải user input tùy ý;
- xác minh ID bằng **đọc ELF/Mach-O file thật**, không tin riêng tên file JSON;
- chặn source-line conclusion nếu `MATCH` chưa đạt;
- giữ immutable audit entry về crash file, symbol file hash, tool version và output;
- kiểm arch/image một cách an toàn thay vì loại bỏ trên heuristic.

## 18. Swift/XCTest: kiểm UUID của đúng image iOS, không chỉ app main

Trên iOS, identity native nên được mô hình hóa theo **image name + architecture + UUID**. Một report có frame `ProofCodec` nên tìm `ProofCodec.framework.dSYM`; cho dù `Delivery.app.dSYM` của build420 đúng UUID, nó **không giải ProofCodec**.

### 18.1. Swift pure matcher

~~~swift
import Foundation

struct MachOIdentity: Equatable {
    let imageName: String
    let architecture: String
    let uuid: String
}

enum DsymMatch: Equatable {
    case match
    case missing
    case invalidIdentity
    case wrongImage
    case wrongArchitecture
    case wrongUUID
}

func verifyDsym(
    for crash: MachOIdentity,
    candidate: MachOIdentity?
) -> DsymMatch {
    guard let candidate else { return .missing }

    let crashUUID = crash.uuid.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).uppercased()
    let symbolUUID = candidate.uuid.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).uppercased()

    guard UUID(uuidString: crashUUID) != nil,
          UUID(uuidString: symbolUUID) != nil else {
        return .invalidIdentity
    }
    guard crash.imageName == candidate.imageName else {
        return .wrongImage
    }
    guard crash.architecture == candidate.architecture else {
        return .wrongArchitecture
    }
    return crashUUID == symbolUUID ? .match : .wrongUUID
}
~~~

Ở cấp production phải **parse thật UUID từ report và `dwarfdump`**, không tin chuỗi lấy từ tên archive; xử lý case architecture slices, third-party frameworks và app extension. Hàm chỉ kiểm equality, **không có quyền quyết định nguyên nhân SIGSEGV**.

### 18.2. XCTest minh họa các trường hợp

~~~swift
import Foundation
import XCTest

final class NativeDsymMatchTests: XCTestCase {
    private let proof420 = MachOIdentity(
        imageName: "ProofCodec",
        architecture: "arm64",
        uuid: "B9A10000-4444-5555-6666-777788889999"
    )

    func testMatchingProofCodecUUID() {
        XCTAssertEqual(
            verifyDsym(for: proof420, candidate: proof420),
            .match
        )
    }

    func testMainAppDsymCannotDecodeFramework() {
        let mainApp = MachOIdentity(
            imageName: "Delivery",
            architecture: "arm64",
            uuid: "A1B2C3D4-1111-2222-3333-444455556666"
        )
        XCTAssertEqual(
            verifyDsym(for: proof420, candidate: mainApp),
            .wrongImage
        )
    }

    func testWrongVersionBuildIsRejected() {
        let newer = MachOIdentity(
            imageName: "ProofCodec",
            architecture: "arm64",
            uuid: "B9A10000-4444-5555-6666-777788887777"
        )
        XCTAssertEqual(
            verifyDsym(for: proof420, candidate: newer),
            .wrongUUID
        )
    }

    func testMissingDsymIsNotAValidMatch() {
        XCTAssertEqual(
            verifyDsym(for: proof420, candidate: nil),
            .missing
        )
    }
}
~~~

Đây là **unit tests policy**, không là Xcode crash symbolication đã chạy. Lúc release thật phải đọc report/dSYM **qua tools** và gắn evidence; một fixture UUID match do programmer nhập **không chứng minh artifact .dSYM ngoài ổ đĩa thực sự hợp lệ**.

## 19. CI có thể kiểm symbol provenance mà không cần chờ production crash

Một pipeline lý tưởng có giai đoạn **pre-release symbol validation**:

~~~text
Android release job:
  assemble/sign final AAB or APK
  -> extract native images per ABI from actual release artifact
  -> read ELF Build ID of each distributed .so
  -> read Build ID of matching unstripped symbols
  -> require exact image+ABI+Build ID matching
  -> require expected debug level and third-party coverage
  -> upload native-debug-symbols & mapping; verify provider status
  -> save signed artifact/symbol hashes + immutable manifest

iOS release job:
  archive with intended configuration
  -> list Mach-O images/slices in app+frameworks+extensions
  -> dwarfdump UUID for each image and corresponding dSYM
  -> require exact image+architecture+UUID
  -> confirm dSYMs present in archive/registry and upload
  -> export signed IPA; record build/UUID provenance
  -> retain XCArchive and integrity manifest
~~~

### 19.1. Release gates cho symbol integrity

- `PASS`: mỗi image bắt buộc có **matching symbol identity và debug level**.
- `MISSING`: image chưa có symbol asset; release/triage may be blocked theo policy.
- `MISMATCH`: found symbol asset nhưng Build ID/UUID khác → **không được dùng**.
- `PARTIAL`: chỉ function symbols, thiếu DWARF file/line (ví dụ chỉ `SYMBOL_TABLE`), được chấp nhận **chỉ nếu policy cho phép**.
- `THIRD_PARTY_BLOCKED`: vendor không cung cấp symbols mà requirement cần triage native SDK.
- `NOT_RUN`: pipeline hoặc device validation chưa chạy, **không giả PASS**.
- `INCONCLUSIVE_INFRA`: registry unavailable, token/CI timeout; không suy thành app bug hoặc success.
- `MANIFEST_INVALID`: file manifest thiếu image/ABI hoặc hashes chưa được điền thật.

**Đừng** buộc team upload full DWARF vào một service công khai chỉ để được PASS; có thể giữ private artifacts và cho trusted crash service quyền phù hợp. Chính sách privacy/security của tổ chức quyết định nơi giữ/retention.

### 19.2. Khi CDN/store delivery làm binary artifact khác

- Google Play AAB chuyển thành optimized/split APKs; phải inventory **.so được phân phối** trên ABI/device cụ thể.
- iOS signed archive/export/TestFlight/App Store có pipeline distribution; xác định actual UUID trong **crash report** là cuối cùng.
- Repacking/chỉnh binary sau link có thể ảnh hưởng integrity và symbol compatibility; không suy từ source file trong build dir.
- Nếu ký code lại mà bytes thay **không tác động Mach-O UUID** thì dSYM matching theo UUID vẫn là trọng tâm; signing provenance kiểm riêng.
- Không dùng “same release tag” để vượt qua **explicit ID mismatch**.

## 20. Đọc native crash sau khi đã chứng minh symbols khớp

Khi report và symbols chính xác, vẫn cần **bức tranh nguyên nhân**:

| Dạng | Điều quan sát | Không nên kết luận ngay |
| --- | --- | --- |
| `SIGSEGV / SEGV_MAPERR` | PC và fault addr; memory map | “Chắc chắn là null pointer của codec” |
| `SIGABRT` | Abort message, assertion, native caller | “Bug libc” vì PC ở abort |
| `SIGBUS` | Alignment/mapping I/O issues | “Chắc chắn là RAM hỏng” |
| `EXC_BAD_ACCESS` | iOS memory access failure, thread, address | “Swift optional nil” không có source |
| `EXC_BREAKPOINT` / `SIGTRAP` | Swift trap/assert/fatalError có thể | “Chắc chắn force unwrap nil” |
| `JNI DETECTED ERROR` | Android JNI contract may be violated | “SDK crash bất khả kiểm” |
| iOS Jetsam | OS memory termination, không luôn có crashed thread | Tự bịa một C++ line gây jetsam |
| Android ANR | Main nonresponsive thread traces | Dùng `ndk-stack` cho mọi ANR |
| Callback race không crash | B thấy A thumbnail/receipt | “Không có crash nghĩa là data an toàn” |

### 20.1. Đường dữ liệu gây crash khác điểm phát hiện crash

Giả sử app bắt đầu `op-73` khi A active, sau đó A logout/B login. C++ image worker vẫn giữ pointer tới byte buffer đã được free khi screen A hủy. Worker gọi `proof::decodeRow()` và `SIGSEGV`. Stack sẽ chỉ tới decoder, nhưng **giả thuyết root** nằm ở **ownership/lifetime/cancellation**. Cần test:
- ai cấp phát/giải phóng buffer và lúc nào;
- callback/session epoch có tránh update UI B không;
- native object lifetime có bảo vệ qua JNI/Swift async/actor boundaries không;
- liệu file staging 18 MiB còn nguyên qua OS termination;
- server receipt `op-73` có duy nhất không.

**Kết quả symbolication đúng không thay thế thí nghiệm native memory lifetime và privacy**.

## 21. Thu thập crash evidence Android mà không phá quyền riêng tư

Có ba loại nguồn evidence:
1. **Android Vitals/Crashlytics và crash service**: native crash issue, versionCode/ABI/symbolicated frames nếu symbols đúng và service hỗ trợ; phải xác minh upload symbols thực.
2. **Development device `adb logcat` và bugreport**: có thể thu full trace khi được phép; production app không có quyền đọc tự do logs/tombstones của app khác.
3. **`ApplicationExitInfo`** trên Android 11 (API30) và thông tin tombstone native qua `getTraceInputStream()` từ Android 12 (API31) khi phù hợp. Theo hướng dẫn NDK, trace stream native tombstone có thể là **protocol buffer**, không phải text; parser phải đúng schema/version. API có giới hạn retention, loại exit record, quyền và hành vi OS; **không hứa mọi crash đều có stream**.

### 21.1. Một ví dụ phân loại exit reason (Android)

~~~kotlin
import android.app.ActivityManager
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build

fun recentNativeExitReasons(
    context: Context
): List<Pair<Long, Int>> {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        return emptyList()
    }
    val manager = context.getSystemService(
        ActivityManager::class.java
    )
    return manager.getHistoricalProcessExitReasons(
        null, 0, 20
    ).filter {
        it.reason == ApplicationExitInfo.REASON_CRASH_NATIVE
    }.map { it.timestamp to it.reason }
}
~~~

Mã này **không lấy protobuf hoặc tự upload tombstone**, chỉ minh họa cách lọc native process exits theo API có sẵn trên Android 11+. Để truy trace, cần kiểm Android API31+/`getTraceInputStream()`, xử lý đọc/cancel/error, cài protobuf parser tương ứng và chính sách privacy. Có thể phải dùng đúng process ID/name nếu app multi-process. Đừng ghi log raw memory maps/addresses/file paths trong telemetry public.

## 22. Thu thập report iOS: build/UUID, crashed thread và archive

Trên iOS, crash reports có thể xuất hiện từ **Xcode Organizer/Devices**, TestFlight/App Store telemetry khi người dùng đồng ý chia sẻ diagnostics, hoặc crash service đã cài. Quy trình:
1. Xác nhận bundle/build, iOS version, architecture/SoC.
2. Lấy `.ips` (hoặc processed report) **đúng incident**; không thay bằng screenshot mất UUID/binary images.
3. Ghi exception type, termination reason, crashed thread và toàn bộ image UUIDs cần giải.
4. Tra `.xcarchive` của build đó và dSYM **cho đúng image**.
5. Kiểm UUID qua `dwarfdump --uuid` và symbolication output; dùng Xcode hoặc `atos/crashlog`.
6. Nếu report đã symbolicate tự động, vẫn có thể **verify UUID** khi kết luận source line quan trọng.
7. Thu breadcrumbs đã redact: user action, account epoch category, task/operation ID, codec input size bucket, app lifecycle.
8. Nếu crash do memory pressure, kiểm `Jetsam`/memory report; không bịa native PC khi không có.
9. Nếu third-party binary missing dSYM, liên hệ vendor; không dùng main app dSYM thay.
10. Ghi mức độ chắc chắn và next experiment, không gọi `SOURCE_LINE_CONFIRMED` khi dSYM mismatch.

### 22.1. Redaction và retention

Native tombstone/`.ips` có thể chứa:
- raw file paths, app bundle identifiers và thread names;
- heap/register values hay memory map addresses;
- tên hàm nội bộ/path source và framework versions;
- breadcrumbs/request IDs nếu SDK ghi thêm;
- log nội dung URI hoặc ảnh nếu app cấu hình sai.

**Không đính kèm** bearer tokens, địa chỉ khách, raw `content://...`, proof-73 thật hoặc crash dump memory đầy đủ vào issue công khai. Sử dụng tài khoản/ảnh synthetic, opaque correlation ID, restricted evidence vault, retention và access-control log rõ. **Binary symbols không chứa dữ liệu khách theo thiết kế**, nhưng vẫn có thể tiết lộ logic nội bộ nên lưu riêng với quyền truy cập hợp lệ.

## 23. Khi symbolication trả tên hàm nhưng vẫn không nên kết luận source line

Một output có thể **trông đúng cú pháp** nhưng độ tin cậy thấp. Phân biệt **mismatch identity**, **insufficient debug info**, **address normalization error** và **compiler optimization**.

| Output | Giải thích khả dĩ | Quyết định |
| --- | --- | --- |
| `libproofcodec.so!decodeRow+84`, Build ID khớp | Có symbol name, chưa chắc DWARF line | Có thể phân loại function, tìm full symbols |
| `ProofCodec+0x12a0`, dSYM UUID chưa có | Chưa symbolicate; offset chỉ là bằng chứng raw | Giữ offset, status `MISSING_DSYM` |
| `ProofCodec.decodeRow(Proof.cpp:87)` với dSYM UUID mismatch | **Nguồn không đáng tin** dù line hợp lý | **Reject** và tìm đúng dSYM |
| `libc.so!abort`, SIGABRT | Native runtime chủ động abort | Tìm assertion/abort reason và caller |
| `??:0` dù Build ID đúng | Có thể chỉ `SYMBOL_TABLE`, optimize/no line, PC convention | Kiểm DWARF/tool flags, không bịa line |
| Cùng UUID nhưng frame Swift async thiếu UI caller | Stack đã đi qua `await`/Task | Ghép breadcrumbs/operation context |
| Lib native do vendor strip | Name/PC có nhưng không có line vendor | Xin vendor symbols đúng image ID |
| iOS Jetsam report chỉ memory pressure | Có thể không có crash PC | Phân tích memory/state; không tự tạo frame |
| Android `SIGSEGV` trong `libproofcodec.so` ở worker | Fault trong native image đã xác minh | Kiểm owner/lifetime/heap, không mặc định thư viện lỗi |
| Hai frames cùng source line sau inline | Compiler mapping nhiều điểm | Xem disassembly/inlining/source revision |

**Mức độ kết luận nên được lưu riêng:**
1. `IDENTITY_CONFIRMED` — image ID/architecture khớp binary+symbols.
2. `SYMBOLIZED_FUNCTION` — có tên hàm đáng tin, line có thể thiếu.
3. `SOURCE_LINE_AVAILABLE` — có thông tin line từ debug info, cần xét optimization.
4. `ROOT_CAUSE_HYPOTHESIS` — có giả thuyết dựa trên event/data flow.
5. `ROOT_CAUSE_CONFIRMED` — có phép thử tái hiện/counterexample, fix và kiểm regression đúng build.

Không gộp năm cấp vào một boolean `symbolicated=true`. **Đọc được dòng** không đồng nghĩa **đã sửa được bug**.

### 23.1. Crash signature sau symbolication có thể thay đổi

Một crash trước đây group theo `ProofCodec+0x12a0`, sau upload đúng dSYM có thể group theo `proof::decodeRow(ProofCodec.cpp:87)`. Thay đổi grouping **không chứng minh crash đã biến mất hoặc tăng lên**. Khi so release420 vs421, phải gắn reports theo app build/device/OS và có sample denominator, không đọc raw counts của groups đã đổi signature rồi báo “fix thành công”.

### 23.2. Khi nào nên mở một issue release-engineering riêng?

- Native symbol ZIP của release420 mất hoặc upload sai.
- iOS framework vendor không cung cấp dSYM đúng UUID.
- CI thay symbols theo release421 dù crash420 vẫn còn.
- Cross-platform service chỉ ingest dSYM main app, không ingest dynamic frameworks.
- AGP phát cảnh báo native dependency đã strip trước khi đóng gói.
- Runtime crash report bị pipeline làm mất `BuildId` hoặc `Binary Images`.
- Crash triage tool tự “chọn bản gần nhất” thay vì trả `MISMATCH`.
- Release archiving thiếu signed artifact digest/ABI inventory.

Những vấn đề này là **observability/provenance defects**, không tự chứng minh app đúng/sai chức năng. Chúng có thể là **release blocker** nếu tổ chức yêu cầu có khả năng chẩn đoán native crash trên production.

## 24. Phương pháp thử CI: “negative tests” có ích như “happy path”

Nếu CI chỉ kiểm một file ký hiệu của build420 giải được một frame420, vẫn có thể tồn tại lỗi nguy hiểm: service nhận file421 **khi file420 vắng**. Hãy test chính sách **từ chối trước symbolication**, nhất là các trường hợp âm.

### 24.1. Ma trận thử artifact matcher

| Thí nghiệm CI | Input chính | Expected |
| --- | --- | --- |
| A1 — Android exact | ELF `libproofcodec.so` arm64-v8a BuildId420 + symbols420 | `MATCH` |
| A2 — Android newer | Crash420 + symbols421 cùng filename | `MISMATCH_WRONG_ID` |
| A3 — Android ABI khác | arm64-v8a crash + x86_64 symbols dù ID bị copy | `MISMATCH_ARCH` |
| A4 — Android image khác | `libproofcodec.so` vs `libc.so` | `MISMATCH_IMAGE` |
| A5 — Android no ID | Tombstone thiếu Build ID và registry thiếu provenance | `IDENTITY_MISSING`, không line |
| A6 — Android no DWARF | Build ID match, chỉ `SYMBOL_TABLE` | `PARTIAL_SYMBOLS`, không bịa file/line |
| I1 — iOS exact app | Delivery420 UUID + Delivery.app.dSYM420 | `MATCH` |
| I2 — iOS wrong build | Delivery420 UUID + Delivery.app.dSYM421 | `MISMATCH_UUID` |
| I3 — iOS wrong module | ProofCodec UUID + Delivery main dSYM | `MISMATCH_IMAGE` |
| I4 — iOS wrong slice | iPhone arm64 crash + simulator x86_64 symbols | `MISMATCH_ARCH` |
| I5 — iOS no vendor dSYM | ProofCodec frame, only app dSYM exists | `THIRD_PARTY_SYMBOLS_MISSING` |
| I6 — iOS same UUID but no line | Identity confirmed, DWARF insufficient | `PARTIAL_SYMBOLS` |

**Thứ tự validate quan trọng:** nếu app versionCode match nhưng ELF Build ID mismatch, **không được override**; nếu iOS source Git SHA match nhưng dSYM UUID mismatch, **không override**. Khi test status nằm ngoài `MATCH`, tool cần trả error state **có ý nghĩa** và giữ raw address để điều tra sau.

### 24.2. Synthetic canary symbolication mà không phải crash production

Một bộ canary trên CI **có thể**:
1. Biên dịch native test library và capture **bản cuối** cùng unstripped symbols.
2. Sinh một trace/địa chỉ đã biết từ binary này theo toolchain/capture test harness.
3. Verify ELF Build ID/UUID và giải address thành function đã biết.
4. Thử symbols **của lần link khác** và bắt buộc từ chối.
5. Thử symbols thiếu file/line và kiểm status partial.
6. Kiểm saved artifacts sau `clean`/upload/download vẫn giữ identity.
7. Archive test report có build/tool versions và artifact hashes.
8. **Không** cố ý gây crash trên người dùng/production; test trên CI/device lab được phép.

Bài học trọng tâm không phải tạo nhiều “mã độc gây crash” mà là kiểm **artifact matching** của pipeline trước khi ứng dụng phát hành. `ndk-stack`/`atos` chỉ là bước cuối sau ID gate.

### 24.3. Nếu upload Crashlytics/Play thành công có nên xem là done?

Chưa. Cần kiểm:
- service xác nhận **sử dụng đúng symbols** cho build/image có issue;
- Android native images third-party/ABI đủ coverage;
- iOS frameworks/extensions dSYM riêng được nhận;
- khi crash report có raw offset, dashboard có transform đúng và không gán sai source;
- quan hệ issue→build/image→symbols vẫn có thể truy sau nhiều tháng;
- retention/versioning phù hợp compliance.

Đừng suy từ log `upload completed` rằng mọi symbol file đã được ingest và index.

## 25. Triage incident Delivery: ghép symbol provenance với vòng đời và quyền dữ liệu

Một incident hợp lệ có thể chứa **hai vấn đề độc lập**:
- **Native crash:** worker trong `libproofcodec.so` đọc buffer không hợp lệ và `SIGSEGV`.
- **Privacy state:** callback ảnh A sau logout hiển thị ảnh `proof-73` trong UI B dù backend đã chặn B→order73.

Symbolication giải **đường source fault** của issue native; **không thể từ đó tự xác nhận** backend authorization hay client owner-fencing đã đúng. Nếu B thấy A, đó là lỗi nghiêm trọng **dù ứng dụng không crash**.

### 25.1. Timeline giả định cần điều tra

~~~text
10:00:00.000  account=A epoch=7; start op=op-73
10:00:00.100  codec receives proof-73: 18874368 bytes on worker
10:00:00.400  A logout; UI clears account-A state
10:00:00.500  B login, account=B epoch=8
10:00:00.710  native callback for A finishes processing
10:00:00.711  [CASE X] worker accesses freed buffer -> SIGSEGV
10:00:00.712  [CASE Y] callback renders A thumbnail into B row
~~~

**CASE X và CASE Y là hai nhánh giả định**; chúng không đồng thời diễn ra sau process crash trong một execution như trên. X minh họa invalid memory/lifetime; Y minh họa privacy leak **không crash**. Không cộng hai kết quả hoặc lấy crash stack của X để khẳng định đã quan sát UI leak của Y.

### 25.2. Năm câu hỏi phải trả lời sau khi symbolication khớp

1. **Bản chạy đúng không?** Android crash420 Build ID `7ac40f28e906b153`/arm64-v8a hay iOS ProofCodec UUID `B9A10000-4444-5555-6666-777788889999`/arm64?
2. **Địa chỉ được giải đúng không?** Relative PC/ASLR/load base và DWARF level có đủ?
3. **Ai sở hữu native buffer?** Java/Kotlin/Swift/ObjC/C++ allocate/free, references qua `suspend`/`await` và account switch?
4. **Đường đi nghiệp vụ đúng không?** Session epoch và tenant scope; WorkManager/iOS URLSession callback route về đúng owner, B bị server 403 với đơn73?
5. **Có tái hiện không?** Dùng proof synthetic đúng kích thước/định dạng, background/foreground, cancellation, memory pressure; fail-before/pass-after trên **cùng loại signed build/OS**.

### 25.3. Nếu user báo “chỉ release crash”, debug lại bằng symbols nào?

Không lấy một `libproofcodec.so` Debug hoặc `Delivery.app.dSYM` Debug để giải release. Hãy:
- archive đúng release420 artifacts;
- tìm tombstone/report **của release420** và ID từng image;
- xác nhận unstripped/dSYM corresponding final release link;
- kiểm optimization flags, ABI, ProGuard/R8 cho Java path, bitcode historical (nếu thực sự có);
- nếu cần tái hiện, tạo **bản test có điều kiện đủ giống release** và **so chính build của test**; không lấy ID report release420 rồi áp symbols của test build421.

### 25.4. Báo cáo sự cố cần phân biệt symptom và root cause

~~~yaml
# Example incident record ONLY; không phải YAML bài học cần ghi thêm.
issueId: "NATIVE-420-001"
platform: "android"
appVersionCode: 420
crashedImage: "libproofcodec.so"
architecture: "arm64-v8a"
reportBuildId: "7ac40f28e906b153"
candidateSymbolBuildId: "de21f7accc104e2b"
symbolMatch: "MISMATCH"
sourceLine: null
signal: "SIGSEGV"
rootCause: "UNCONFIRMED"
nextAction: "Locate exact release420 symbols; investigate buffer lifetime"
privacyQuestion: "Verify B never displays A thumbnail"
actualTestStatus: "NOT_RUN"
~~~

**`sourceLine: null` là chủ ý đúng** vì candidate symbols thuộc build421. Không viết `ProofCodec.cpp:87` chỉ để có tệp và dòng trong issue. Sau khi tìm được symbols đúng và tái hiện, cập nhật bằng evidence có owner/time/build.

## 26. Bài toán địa chỉ, tỷ lệ coverage và ý nghĩa định lượng

### 26.1. Hex offset của iOS trong fixture

Trong frame #0 của `ProofCodec`:
- `loadBase = 0x104c00000`;
- `crashPC = 0x104c012a0`.

Khi cả hai thuộc **cùng loaded image theo fixture**:

\[
\text{offset}=0x104c012a0-0x104c00000=0x12a0.
\]

Và:

\[
0x12a0=4096+512+160=4768\text{ byte}.
\]

**Một lỗi rất thường gặp:** lấy `0x104000000` làm base vì đó là Delivery app, cho ra offset của **image khác**, khiến `atos` tìm nhầm hoặc không giải được. Một frame thuộc `ProofCodec` phải dùng **ProofCodec image base**.

### 26.2. Android absolute vs relative PC trong fixture

Với `loaded image base = 0x7fabc00000` và `absolute PC = 0x7fabc12a40`, phép trừ đơn giản (theo giả thiết không có bias khác) là `0x12a40`. Nhưng **tombstone backtrace đã có `pc 0x12a40`**, nên không trừ lần nữa. Khi xử lý report khác format, kiểm ELF headers và tool conventions trước khi tính.

### 26.3. Coverage symbols phải có mẫu số rõ ràng

Giả sử một **release fixture** có 8 image/slice cần symbols, 6 image có matching UUID/Build ID, 1 image missing và 1 mismatch:

\[
\text{identity-match coverage}=\frac{6}{8}\times100\%=75\%.
\]

Đây là **coverage theo image/slice count**, không phải 75% frames symbolicated và **không phải 75% crashes có root cause**. Nếu một image rất phổ biến trong crashes bị missing, coverage theo ảnh không phản ánh tác động. Báo các metric tách:
- `matchingImages / requiredImages`;
- `framesWithFunction / nativeFrames`;
- `framesWithSourceLine / nativeFrames`;
- `incidentsWithExactArtifact / nativeIncidents`;
- `incidentsRootCauseConfirmed / incidentsInvestigated`.

**Không cộng tỷ lệ ở các tầng khác nhau** hoặc xem “100% uploaded symbols” là 100% root causes. Với third-party library đã stripped, số frame thiếu line có thể hợp lệ về mặt technical nhưng vẫn **không đạt mục tiêu triage** theo policy.

### 26.4. Tự động hóa cần đo lỗi “sai nhưng plausible”

Một pipeline có thể trả names từ symbols421 cho crash420 (giả định tool không tự kiểm ID). Nếu chỉ test “output có dấu ngoặc tên hàm” thì phép thử sẽ PASS sai. Test hữu ích phải **đưa intentionally wrong ID** và yêu cầu **reject before any source mapping**. Khi report không có Build ID/UUID, kết quả phải là **UNVERIFIED**, không nhận `MATCH` vì filename giống nhau.

## 27. Ma trận 48 ca đối chiếu bản dựng, symbols và native crash

Ma trận sau là **bộ tiêu chí học tập chưa thực thi**. Mỗi ca độc lập trừ khi mô tả rõ chuỗi thời gian. Dữ kiện cố định nếu được viện dẫn: Android release420 `libproofcodec.so` arm64-v8a Build ID `7ac40f28e906b153`, release421 Build ID `de21f7accc104e2b`; iOS Delivery420 UUID `A1B2C3D4-1111-2222-3333-444455556666`, Delivery421 UUID `A1B2C3D4-1111-2222-3333-444455557777`, ProofCodec framework420 UUID `B9A10000-4444-5555-6666-777788889999`. Không dùng fixture `MATCH` để tuyên bố đã đọc artifact thực.

| ID | Input độc lập | Kết quả mong đợi và hành động |
| --- | --- | --- |
| **NS-01** | Crash Android420, ABI arm64-v8a, Build ID `7ac40f28e906b153` | Tìm **đúng image/symbols420** trước mọi địa chỉ |
| **NS-02** | Crash420 nhưng chỉ có unstripped `.so` Build ID `de21f7accc104e2b` | **MISMATCH**, không giải dòng |
| **NS-03** | App versionName cả hai là `2.4.0` | Không đủ để so binary; cần versionCode + native ID |
| **NS-04** | Git SHA 420 đúng nhưng `.so` được relink lần khác | Kiểm Build ID, không nhận theo SHA |
| **NS-05** | `libproofcodec.so` của x86_64 cùng tên với arm64-v8a | **WRONG_ARCHITECTURE**, reject |
| **NS-06** | Tombstone `ABI: arm64` và manifest `arm64-v8a` | Chuẩn hóa ABI có kiểm soát trước gate |
| **NS-07** | Tombstone `BuildId` thiếu, chỉ biết filename | `IDENTITY_MISSING`, cần full report/manifest |
| **NS-08** | File stripped và unstripped khác SHA-256 nhưng cùng ELF Build ID | Có thể phù hợp; kiểm signature/provenance riêng |
| **NS-09** | Tombstone có `SIGSEGV, pc=0x12a40` | Dùng relative PC đúng tool, không đoán line |
| **NS-10** | Register PC tuyệt đối `0x7fabc12a40`, module base giả `0x7fabc00000` | Theo fixture offset 0x12a40; xem load bias thật |
| **NS-11** | `ndk-stack` nhận file dump không có header dấu sao | Parser có thể không nhận; giữ complete tombstone |
| **NS-12** | `ndk-stack -sym` trỏ thư mục `.so` đã strip | Có thể thiếu line; dùng unstripped đúng build |
| **NS-13** | `llvm-readelf -n` trên symbols cho Build ID khác report | Gate phải **MISMATCH** |
| **NS-14** | `llvm-addr2line` trả `??:0` với ID đúng | Kiểm DWARF, PC convention, optimization |
| **NS-15** | Android `debugSymbolLevel = SYMBOL_TABLE` | Khôi phục function names, có thể thiếu file/line |
| **NS-16** | Android `debugSymbolLevel = FULL`, vendor lib stripped trước | Không tự tạo DWARF; cần vendor symbols |
| **NS-17** | Android native SIGSEGV bị nhầm là Java NPE | Dùng NDK tombstone, không R8 retrace |
| **NS-18** | Android obfuscated `a.b.c(SourceFile:7)` | Dùng R8 `mapping.txt` đúng DEX build, không dSYM |
| **NS-19** | AAB native-debug-symbols ZIP upload, dashboard còn raw PC | Kiểm ingestion/ABI/Build ID và provider status |
| **NS-20** | Android system `libc.so` frame có Build ID OS | Dùng OS image symbols, không app `libproofcodec` |
| **NS-21** | iOS Delivery app420 frame, app dSYM420 đúng UUID/arm64 | `MATCH`, có thể symbolicate |
| **NS-22** | iOS Delivery420 frame, dSYM421 cùng tên | **WRONG_UUID**, từ chối |
| **NS-23** | iOS `ProofCodec` frame, chỉ có `Delivery.app.dSYM` | **WRONG_IMAGE**, tìm framework dSYM |
| **NS-24** | iOS ProofCodec frame UUID `B9A10000-4444-5555-6666-777788889999` | Cần dSYM ProofCodec **đúng UUID+arm64** |
| **NS-25** | Crash iPhone arm64, symbols simulator x86_64 | **WRONG_ARCH**, không dùng |
| **NS-26** | dSYM đúng image nhưng UUID không khớp | `MISSING_MATCH`, không gán source line |
| **NS-27** | Xcode crash report chỉ còn hex addresses | Tra `Binary Images`, UUID, archived dSYM |
| **NS-28** | iOS `atos` được cấp base của main app để giải framework PC | Address pairing sai, dùng base framework |
| **NS-29** | `0x104c012a0` và base `0x104c00000` | Image offset `0x12a0` = **4.768 byte** |
| **NS-30** | `atos` có dSYM đúng UUID nhưng thiếu file/line | Optimization/DWARF; ghi partial symbols |
| **NS-31** | `xcrun crashlog` tìm thấy only app dSYM, vendor framework thiếu | Ghi partial/missing framework, không đoán |
| **NS-32** | Dynamic app extension crash với UUID riêng | Tìm **extension image dSYM**, không mặc định app dSYM |
| **NS-33** | Static library đã linked vào final Mach-O app | Tra symbols của **containing image**, không yêu cầu runtime .a |
| **NS-34** | Historical App Store Bitcode pipeline tạo binary khác local archive | Tra distribution provenance/actual UUID, không mặc định hiện hành |
| **NS-35** | Vendor NDK `.so` có tên trùng version nhưng Build ID khác | Xin vendor symbols khớp hoặc triage partial |
| **NS-36** | Vendor iOS XCFramework có arm64/arm64e slices | Match exact architecture UUID; không gộp |
| **NS-37** | CI rebuild cùng source SHA để tạo “symbols bị mất” | Không thay được final linked counterpart, status MISSING |
| **NS-38** | CI ghi đè release420 symbols bằng release421 | Storage/versioning defect, từ chối và phục hồi archive |
| **NS-39** | CI manifest thiếu Build ID một image bắt buộc | `MANIFEST_INVALID`/`IDENTITY_MISSING`, không PASS |
| **NS-40** | Hash ZIP trùng record nhưng Build ID sai tombstone | Integrity hash đúng file sai; **MISMATCH** |
| **NS-41** | 8 image cần symbols, 6 match, 1 missing, 1 mismatch | Coverage identity **6/8=75%**, không là crash-free |
| **NS-42** | `SYMBOL_TABLE` có function, chưa có line | `PARTIAL_SYMBOLS`, không tuyên bố root cause confirmed |
| **NS-43** | Crash group đổi tên sau dSYM upload | Có thể do grouping/symbolication, không chứng minh fix |
| **NS-44** | Native SIGSEGV khi ảnh proof 18 MiB được decode | Sau match ID, điều tra buffer lifetime, size/format/threads |
| **NS-45** | A logout, B login, codec callback A đến sau | Check epoch/owner, B không được thấy proof A |
| **NS-46** | Same `op-73` retry ba lần do ACK mất | Backend tối đa **một `BB-73`**, không suy từ native stack |
| **NS-47** | iOS Jetsam hoặc Android OS kill không có native PC | Không bịa stack; dùng memory/exit-state evidence |
| **NS-48** | Crash420 còn unresolved, fix/test ở release421 | Không dùng symbols421 cho crash420; verify fix trên đúng build421 và reports phân tách |

### 27.1. Tách “symbol match” và “crash root cause” khi chấm ca

- **NS-01–16** tập trung identity/ABI/NDK/toolchain.
- **NS-17–20** kiểm chọn **đúng tầng runtime** và publish/ingestion.
- **NS-21–34** tập trung Mach-O UUID/dSYM/Xcode, address/ASLR.
- **NS-35–43** tập trung vendor/CI provenance và coverage.
- **NS-44–48** kiểm cách dùng symbols đúng mà **không quên sự cố native memory, privacy, offline hoặc idempotency**.

Một test `MATCH` trong matcher **không phải** test đã chạy `ndk-stack`/`atos` trên release thật. Một tool trả `function:line` trong native stack cũng không chứng minh backend không tạo receipt trùng; đây là **các obligations khác nhau**.

### 27.2. Ma trận evidence theo tool/platform

| Evidence | Android NDK | iOS | Quyết định |
| --- | --- | --- | --- |
| Package/bundle version | `versionCode/variant` | `CFBundleVersion/archive` | Tìm release candidate |
| Binary image identity | ELF Build ID + ABI | Mach-O UUID + architecture | **Exact match** |
| Symbols debug level | `SYMBOL_TABLE/FULL`, DWARF | `dSYM` DWARF | Mức giải mã khả dụng |
| Raw frame | Tombstone `pc`/maps | `.ips` crash address/image load | Tính offset đúng image |
| Symbolization | `ndk-stack/llvm-symbolizer` | Xcode/`crashlog/atos` | Function/file/line nếu có |
| DEX/JS/Dart alternative | R8 mapping/engine symbols | JS/Dart maps khi có | Không nhầm layer |
| Root cause | JNI/heap/source/event chronology | Swift/ObjC/heap/actor chronology | Reproducer + regression |
| Data/privacy correctness | A/B owner, file staging, backend dedup | A/B owner, background callback, backend dedup | Không thay bằng crash score |

### 27.3. Không biến “expected” trong bài thành kết quả thực nghiệm

Khi chạy CI thực, mỗi case cần có **actual observed**, artifact path/hashes, tool version, build identity, test device/OS/architecture, matching IDs, verdict, timestamp và liên kết evidence (đã redact). Nếu chưa thực thi: `NOT_RUN`. Nếu không có dSYM/vendor symbols: `BLOCKED_MISSING_SYMBOLS`; nếu service lỗi: `INCONCLUSIVE_INFRA`. Không tự điền `PASS` từ bảng đáp án lý thuyết.

## 28. Bài thực hành: chọn đúng symbols cho sáu hồ sơ crash Delivery

### 28.1. Dữ kiện đầy đủ cho bài

Mỗi **hồ sơ Hxx** và **nhánh Pxx** dưới đây là **tình huống độc lập**, không tự nối thời gian, không cộng số crash/receipt/địa chỉ giữa các nhánh. App Delivery có Android `applicationId=com.example.delivery` và iOS `bundleId=com.example.delivery`; versionName/shortVersion **2.4.0** cho cả release420/421.

Bảng identities cần giữ nguyên:

| Tài sản | Release 420 | Release 421 |
| --- | --- | --- |
| Android `versionCode` | 420 | 421 |
| Android `libproofcodec.so` arm64-v8a Build ID | `7ac40f28e906b153` | `de21f7accc104e2b` |
| iOS `Delivery` arm64 UUID | `A1B2C3D4-1111-2222-3333-444455556666` | `A1B2C3D4-1111-2222-3333-444455557777` |
| iOS `ProofCodec` framework arm64 UUID (420 only known) | `B9A10000-4444-5555-6666-777788889999` | **UNKNOWN; không tự bịa** |

Một nhân viên **A/org-1** có order **73**, staged proof **18 MiB=18.874.368 byte**, operation `op-73`; nhân viên **B/org-2** chỉ có order **91**. Backend chấp nhận idempotent `op-73` và tạo nhiều nhất một `BB-73`. Đây là fixture, không phải data người dùng thật. Các code/ID của Android/iOS là **synthetic**.

### 28.2. Sáu hồ sơ nguồn độc lập

**H-A — Android native crash420, symbols có cả 420 và 421**

~~~text
Platform: Android 16 / arm64 / release versionCode 420
Crashed image: libproofcodec.so
Tombstone: signal 11, pc 0x12a40
BuildId: 7ac40f28e906b153
Candidate S1: symbols420/arm64-v8a/libproofcodec.so
              BuildId=7ac40f28e906b153, FULL DWARF
Candidate S2: symbols421/arm64-v8a/libproofcodec.so
              BuildId=de21f7accc104e2b, FULL DWARF
~~~

**H-B — Android native crash420, chỉ có symbols421**

~~~text
Platform: Android 16 / arm64 / versionCode 420
Crashed image: libproofcodec.so
BuildId: 7ac40f28e906b153
Local file: symbols/latest/arm64-v8a/libproofcodec.so
BuildId: de21f7accc104e2b
Old symbols420: not found
~~~

**H-C — Android Kotlin crash420, lẫn native report**

~~~text
Java/Kotlin exception:
java.lang.IllegalStateException
  at a.b.c.a(SourceFile:13)

Native issue in separate event:
SIGSEGV pc 0x12a40 in libproofcodec.so
BuildId=7ac40f28e906b153

Artifacts:
 mapping420.txt
 native-symbols420/arm64-v8a/libproofcodec.so
~~~

Đây là **hai event reports độc lập**, dù có thể xuất hiện trong dashboard cùng release; không ép một tập stack giả thành cùng một cause chain khi không có correlation.

**H-D — iOS main app crash420, dSYM cùng tên từ 421**

~~~text
Platform: iOS26 / arm64 / app build 420
Crashed image: Delivery
UUID: A1B2C3D4-1111-2222-3333-444455556666
Candidate: Delivery.app.dSYM (from build 421)
UUID: A1B2C3D4-1111-2222-3333-444455557777
No valid build420 dSYM found yet
~~~

**H-E — iOS framework crash420, app dSYM đúng nhưng framework dSYM thiếu**

~~~text
Platform: iOS26 / arm64 / app build 420
Thread 8 Crashed:
0 ProofCodec  0x104c012a0  0x104c00000 + 4768
1 Delivery    0x1040020d0  0x104000000 + 8400
Binary Images:
 ProofCodec UUID B9A10000-4444-5555-6666-777788889999
 Delivery   UUID A1B2C3D4-1111-2222-3333-444455556666
Available:
 Delivery.app.dSYM UUID A1B2C3D4-1111-2222-3333-444455556666
 ProofCodec.framework.dSYM MISSING
~~~

**H-F — Native crash đã symbolicate, còn nghi vấn quyền truy cập**

~~~text
Android native build 420:
 libproofcodec.so BuildId=7ac40f28e906b153
 frame #00 resolved as proof::decodeRow()
Owner A epoch7 started processing proof-73
A logout, B epoch8 login
Old callback owner A completes after account switch
No actual B UI screenshot or server authorization trace yet
~~~

**Điểm chính của H-F:** symbolication **đúng** mà chưa đủ kết luận B đã thấy proof A. Cần instrumentation/server evidence. Không nhầm “callback tới” với “callback đã được áp dụng vào UI”.

### 28.3. Hai mươi nhánh câu hỏi

| Nhánh | Input | Hãy xác định |
| --- | --- | --- |
| **P01 — H-A** | Crash Build ID420, candidates S1/S2 | Chọn file nào và vì sao? |
| **P02 — H-A** | Tombstone `pc=0x12a40` | `ndk-stack` dùng `-sym` trỏ đâu? |
| **P03 — H-B** | Chỉ symbols421 có tên trùng | Có được “best effort” symbolication bằng 421 không? |
| **P04 — H-B** | Git SHA của source module có thể giống | Có thể bỏ qua Build ID mismatch không? |
| **P05 — H-C** | `a.b.c(SourceFile:13)` | Tool/file nào giải Java/Kotlin? |
| **P06 — H-C** | Native SIGSEGV `libproofcodec.so` | Tool/file nào giải C++? |
| **P07 — H-D** | Delivery UUID420, dSYM421 | Kết luận status và bước tiếp theo? |
| **P08 — H-E** | ProofCodec frame #0, only Delivery dSYM | Frame nào có thể giải, frame nào chưa? |
| **P09 — H-E** | ProofCodec absolute PC 0x104c012a0, base 0x104c00000 | Offset hex và decimal? |
| **P10 — H-E** | Delivery frame PC 0x1040020d0, base 0x104000000 | Offset hex và decimal? |
| **P11 — H-E** | Dùng base Delivery cho frame ProofCodec | Vì sao kết quả sai? |
| **P12 — Android ABI** | Crash arm64, file unstripped x86_64 | Trạng thái match? |
| **P13 — Android symbols** | `SYMBOL_TABLE` match ID, không có DWARF line | Có được ghi source line “đã xác định” không? |
| **P14 — iOS symbols** | UUID đúng, but compiler optimized/inlined | Line output có bằng chứng gì và còn giới hạn gì? |
| **P15 — Coverage** | 8 image bắt buộc, 6 match, 1 missing, 1 mismatch | Coverage theo image và ý nghĩa? |
| **P16 — Proof size** | File 18 MiB | Tính byte, giải thích không dùng ảnh thật trong logs |
| **P17 — H-F** | Callback A sau B login | Cần gì để xác nhận/rule out privacy leak? |
| **P18 — Idempotency** | `op-73` retry ba lần, một `BB-73` kỳ vọng | Native stack chứng minh receipt count không? |
| **P19 — CI** | Pipeline có upload symbols nhưng symbols bị thay theo bản mới | Thiết kế guard/retention? |
| **P20 — Release** | Native build420 chưa giải được nhưng app421 unit tests xanh | Có thể tuyên bố đã tìm root cause crash420? |

### 28.4. Nhiệm vụ thực hành cần nộp

1. Viết cây quyết định để chọn **một symbol file cho một native frame** và nêu lý do refuse khi ID thiếu.
2. Với H-A, điền manifest exact `Build ID+ABI`, chỉ ra `ndk-stack -sym` và CLI `llvm-readelf/addr2line` tương ứng.
3. Với H-B, viết issue `MISSING_SYMBOLS_420` thay vì giả một source line từ 421.
4. Với H-C, tách hai events, chọn **R8 mapping** cho Kotlin và **NDK symbols** cho native.
5. Với H-D, thiết kế lệnh `dwarfdump --uuid`, bước tìm archive420 và status mismatch.
6. Với H-E, xác định image/base riêng cho mỗi frame; viết hai lệnh `atos` có argument đúng image, ghi frame nào bị BLOCKED do thiếu dSYM.
7. Viết test matcher Kotlin/Swift **negative case**: same filename but ID different → reject.
8. Mô tả trường hợp symbol file có function name nhưng thiếu DWARF line; không “nâng cấp confidence” giả.
9. Đề xuất release manifest cho Android ABI arm64-v8a và iOS main/framework, không trộn UUIDs.
10. Lập hồ sơ H-F với **hai** câu hỏi độc lập: native buffer lifetime và account isolation, gồm kiểm backend B→73 trả 403 và UI không render A.
11. Tính image-offset và coverage theo đúng đơn vị, không gộp image count với frame count.
12. Lập checklist kiểm **third-party dynamic** symbols, app extensions và static code linked into main.
13. Thử cách CI tránh symbols421 ghi đè symbols420 bằng immutable object keys/artifact hashes.
14. Nêu khi nào có thể dùng `ApplicationExitInfo` và vì sao native trace stream có thể là protobuf.
15. Đề xuất privacy policy cho tombstone/`.ips`, không đưa ảnh khách hoặc raw memory dump lên issue public.
16. Phân biệt `SIGSEGV` với ANR/Jetsam không có native PC; chọn công cụ đúng loại bằng chứng.
17. Tạo báo cáo kiểm **ít nhất 24/48 ca NS**, với `actualStatus=NOT_RUN` trước khi chạy.
18. Nếu vendor không cung cấp symbols, nêu root-cause confidence và bước yêu cầu vendor.
19. Thiết kế release gate P0: nếu B thấy chứng từ A hoặc server tạo receipt trùng thì **NO_GO** dù native frames đã giải.
20. Viết quyết định cuối cùng cho từng H-A...H-F, phân biệt **MATCH** với **ROOT_CAUSE_CONFIRMED**.

### 28.5. Đáp án định hướng — không phải kết quả đã thực thi

| Nhánh | Tự đối chiếu |
| --- | --- |
| P01 | Chọn **S1 symbols420** vì ELF Build ID `7ac40f28e906b153` + arm64-v8a match; S2 reject |
| P02 | `-sym symbols420/arm64-v8a` đã xác minh ID; file dump giữ header dấu sao |
| P03 | **Không**, `MISMATCH`; thiếu symbols420, giữ raw `pc` |
| P04 | **Không**; source SHA giống không thay final image Build ID |
| P05 | R8 `mapping420.txt` với `retrace` cho DEX Kotlin/Java obfuscation |
| P06 | Unstripped `libproofcodec.so` build420/arm64-v8a + `ndk-stack/llvm-symbolizer` |
| P07 | `WRONG_UUID/MISSING_DSYM_420`, tìm exact archive/dSYM matching UUID420 |
| P08 | Frame Delivery (#1) có dSYM đúng nên **có thể** giải; frame ProofCodec (#0) **BLOCKED** |
| P09 | `0x12a0 = 4.768 byte`, vì 0x104c012a0−0x104c00000 |
| P10 | `0x20d0 = 8.400 byte`, vì 0x1040020d0−0x104000000 |
| P11 | PC thuộc ProofCodec image; wrong load base tạo wrong offset/invalid mapping |
| P12 | **WRONG_ARCH**, không chấp nhận file x86_64 |
| P13 | **Không**; function-level/partial symbols, source line chưa đủ DWARF |
| P14 | UUID đúng → mapping có provenance; vẫn xem inlining/optimization và source revision |
| P15 | **6/8=75% image coverage**, không phải 75% frames/crashes đã root-cause |
| P16 | **18×1.048.576 = 18.874.368 byte**; synthetic file/metadata, redact PII |
| P17 | Session epoch/owner gate, UI screenshot/state và backend auth 403; không suy chỉ từ callback event |
| P18 | **Không**; backend contract/DB uniqueness tests mới chứng minh tối đa một `BB-73` |
| P19 | Immutable archive per build, image ID/ABI/UUID check, forbid “latest” fallback, upload receipt |
| P20 | **Không**; build421 tests khác crash420, còn MISSING/UNCONFIRMED |

**Rubric:** (a) đúng **identity/module/architecture** (35%); (b) chọn công cụ/address conventions đúng (25%); (c) nhận diện missing/mismatch/partial, không bịa root cause (20%); (d) giữ privacy/correctness/release evidence và tính toán đúng (20%). Mỗi hồ sơ phải có **điều đã biết, điều chưa biết, bước xác minh tiếp**, không được chuyển `NOT_RUN` thành `PASS` chỉ vì đáp án đã cho.

## 29. Runbook điều tra native crash theo release và checklist lưu symbols

### 29.1. Runbook từ báo cáo raw tới quyết định đã xác minh

1. **Nhận diện loại incident:** Android `SIGSEGV/SIGABRT`, iOS `EXC_BAD_ACCESS/SIGABRT`, ANR/watchdog/jetsam hay managed exception? Nếu không có native PC, không ép bài toán sang `ndk-stack`/`atos`.
2. **Lưu evidence gốc an toàn:** crash timestamp, `appVersion/buildCode`, OS/model, architecture, exception/termination, threads và full `BuildId` hoặc `Binary Images`. Redact đúng chính sách.
3. **Khoanh crashed image/frame:** `libproofcodec.so` hay `ProofCodec.framework`, không nhầm main app/system library chỉ vì tên gần đó.
4. **Xác định candidate artifact:** tra **release420** trong immutable registry; không dùng `latest` hay source HEAD.
5. **Kiểm image-level identity:** Android ELF `Build ID+ABI`, iOS Mach-O `UUID+architecture`, cả khi filename/versionName giống.
6. **Kiểm symbol content:** `SYMBOL_TABLE/FULL`, DWARF line info; dSYM đúng image kể cả framework/extension.
7. **Reject mismatched:** nếu khác ID, trả `MISMATCH` và giữ raw PC/offset; nếu thiếu, `MISSING`. Không ghi một dòng code theo suy đoán.
8. **Chạy đúng symbolizer:** `ndk-stack`/LLVM cho Android native, Xcode `crashlog/atos` cho iOS; R8 `retrace` chỉ cho JVM/DEX.
9. **Kiểm output:** function/line có khớp source revision và frame ownership? Có inline/tail-call/compiler-generated path không?
10. **Dựng event/data flow:** JNI/Swift actor task, file staging, buffer allocation/lifetime, owner/epoch, login/logout, low-memory/background callbacks.
11. **Đặt hai giả thuyết cạnh tranh:** ví dụ use-after-free so với corrupt input, codec bug so với caller race. Xác định phép thử để phân biệt.
12. **Tái hiện với synthetic data** trên build/profile phù hợp (ABI, release optimization, OS); không dùng ảnh/chứng từ thật.
13. **Sửa root cause**, kiểm static/instrumentation/native sanitizers khi hỗ trợ và unit logic + backend A/B/idempotency tests.
14. **Kiểm regression trên patched signed build**, lưu identity native của build fix mới; không dùng symbols fix mới để giải crash release cũ.
15. **Báo kết luận theo mức tin cậy**: `MISSING_SYMBOLS`/`MATCHED`/`SOURCE_LINE_AVAILABLE`/`ROOT_CAUSE_CONFIRMED`/`FIXED_VERIFIED`, kèm evidence links và owner.
16. **Điều tra release pipeline nếu thiếu ký hiệu:** đảm bảo không ghi đè archived artifacts, chuẩn hóa upload/registry cho vòng phát hành sau.
17. **Xem data correctness song song:** không giảm độ ưu tiên vụ B thấy proof A hay hai `BB-73` chỉ vì native crash-free metric tăng.
18. **Ghi GO/NO_GO** theo policy severity, coverage symbols bắt buộc, test thật và rollback monitoring.

### 29.2. Những sai lầm cần loại bỏ

| Sai lầm | Nguy cơ | Sửa |
| --- | --- | --- |
| `versionName` giống nên symbols giống | Rất nhiều builds khác bytecode/native layout | Match ID+ABI+image |
| `versionCode` giống là đủ | Multi-ABI, vendor images, repackage | Verify per image |
| Git SHA giống là đủ | Compiler flags/toolchain/linker khác | Final binary identity |
| Hash ZIP symbols giống record là đủ | ZIP có thể chứa symbols của build khác | Check Build ID/UUID |
| Lấy `latest/libproofcodec.so` | Có thể release421 thay release420 | Immutable per release |
| Dùng R8 mapping để giải `SIGSEGV` | Sai runtime/layer | NDK unstripped ELF |
| Dùng `ndk-stack` giải `a.b.c(SourceFile:7)` | Sai loại trace | R8 retrace |
| `SYMBOL_TABLE` nghĩa là đủ source line | Không có DWARF file/line | Full symbols khi cần |
| AGP `FULL` có thể tái tạo DWARF vendor đã strip | Data đã mất | Xin vendor symbols |
| Chọn x86_64 symbols cho arm64 | ABI wrong | Match architecture |
| Không giữ header tombstone dấu sao | `ndk-stack` có thể không parse | Lưu raw header |
| Đưa absolute register PC thẳng cho addr2line | Tool mong relative address | Theo tombstone/ELF mapping |
| Trừ image base lần nữa khi PC đã relative | Wrong address | Kiểm source/offset convention |
| Lấy UUID Delivery cho ProofCodec | Mỗi dynamic image có UUID riêng | Read Binary Images |
| Dùng dSYM simulator cho iPhone | Slice khác | Check UUID+arch |
| dSYM “cùng tên” là đúng | UUID khác | `dwarfdump --uuid` |
| `atos` dùng base main app cho framework PC | Wrong offset | Pair image-specific base |
| Dùng dSYM 421 cho crash420 | False source line | Reject mismatch |
| Tự rebuild dSYM from HEAD | Không phải final link | Restore exact archive/vendor |
| Khẳng định source line do symbolizer trả output có vẻ hợp lý | Wrong artifact có thể resolve plausible | Match ID trước |
| Nhầm `SIGABRT` tại libc với bug libc | Abort do app/assert trước đó | Inspect abort reason/caller |
| Nhầm native `SIGSEGV` là always null dereference | Memory fault có nhiều nguyên nhân | Fault addr/registers/heap evidence |
| Crash nằm ở `decode()` ⇒ chắc codec vendor lỗi | JNI caller/buffer lifetime có thể sai | Repro/data ownership |
| Một frame có line ⇒ root cause confirmed | Cần causality proof | Hypothesis+test |
| Group đổi sau upload symbols ⇒ fixed | Grouping/indexing đã thay | Compare build/cohorts |
| Android Play symbol upload hoàn tất ⇒ every ABI covered | Vendor/ABI có thể thiếu | Check per image |
| iOS app dSYM có ⇒ all frameworks decoded | Third-party dSYM có thể thiếu | Audit dynamic images |
| Không lưu dSYM/archives cũ | Crash months later không giải được | Retention/versioning |
| Đẩy raw tombstone chứa memory lên public tracker | Data leak/security exposure | Restricted sanitized evidence |
| Crash-free rate xanh ⇒ A/B privacy đúng | Có thể rò mà không crash | Functional privacy tests |
| App mới pass ⇒ crash cũ đã có root cause | Build-bound evidence khác | Root cause vs fix verification |
| Retry `op-73` rồi thấy hai receipt nhưng coi “native issue” | Backend idempotency defect độc lập | P0 backend gate |
| Viết `PASS` cho ca chỉ có đề/đáp án | Falsify test result | `NOT_RUN` cho tới execution |

### 29.3. Checklist kỹ thuật trước khi đóng incident

- [ ] Report có **native signal/exception type**, đúng crashed thread và image/module.
- [ ] Android ghi `versionCode/ABI/ELF Build ID` từ tombstone hoặc provenance tương đương có mức tin cậy.
- [ ] Android `llvm-readelf -n` đã kiểm **unstripped image** đúng Build ID khi có.
- [ ] Android `ndk-stack` dump có header/backtrace đầy đủ; không dùng wrong ABI.
- [ ] Android symbol level `SYMBOL_TABLE/FULL` được ghi rõ; line nếu thiếu thì không bịa.
- [ ] Android R8 mapping chỉ áp cho DEX Java/Kotlin đúng versionCode/variant.
- [ ] iOS `.ips` có Binary Images, UUID/arch/load base/PC của từng frame cần giải.
- [ ] iOS `dwarfdump --uuid` đã so đúng dSYM file và Mach-O image.
- [ ] iOS `atos/crashlog` dùng **đúng image load address** và DWARF path, không dùng app main cho framework.
- [ ] App extensions, dynamic frameworks và ABI slices đã được inventory đầy đủ theo release.
- [ ] Third-party SDK có symbols đúng version hoặc ghi blocker `THIRD_PARTY_SYMBOLS_MISSING`.
- [ ] Source file/line được liên kết với **đúng source revision** sau symbolication.
- [ ] Đã cân nhắc inlining/optimization và fault site khác root cause.
- [ ] Nếu thiếu symbols/UUID, incident giữ `UNKNOWN/MISSING`; không tìm source line bằng đoán.
- [ ] CI có immutable release symbols registry và không ghi đè build420 bằng 421.
- [ ] Signed AAB/IPA, archive, symbols và manifest có integrity hashes và access control.
- [ ] Crash reporting service ingestion được verify theo đúng image/ABI/UUID, không chỉ upload success.
- [ ] Có native memory/buffer lifetime và callback/cancellation tests khi incident liên quan.
- [ ] Có owner/tenant A/B authorization và B→73 server 403 test khi user journey liên quan.
- [ ] Backend idempotency key `op-73` tạo tối đa một `BB-73`, không đánh đổi correctness lấy crash-free rate.
- [ ] Reproducer và regression gắn đúng source SHA, app build, SDK, OS và device.
- [ ] Logs/tombstones/dSYM paths được xử lý theo privacy policy, không chứa PII/tokens/ảnh thật.
- [ ] Phân biệt `MISSING_SYMBOLS` với app defect, `MISMATCH` với `ROOT_CAUSE_CONFIRMED`.
- [ ] Release GO/NO_GO phản ánh P0/P1 thực tế và những bài test còn `NOT_RUN/BLOCKED`.
- [ ] Vòng STEP 4 **chỉ viết bài Markdown và đánh status WRITTEN**, chưa chạy STEP6 academic QA hoặc native SDK/device build/test.

### 29.4. Mẫu báo cáo bàn giao có thể copy và điền evidence

~~~text
ISSUE: NATIVE-SYMBOL-420 (example, NOT_RUN)
SERVICE: MOBILE_APPLICATION_DEVELOPMENT
TITLE: Android NDK / iOS native crash symbol provenance
PLATFORM: Android / iOS (fill actual one)
APP: bundle/package, versionCode/build, signed artifact SHA-256
DEVICE: OS build, architecture, physical/simulator
REPORT: full redacted tombstone/.ips reference, crashed thread
CRASH IMAGE: libproofcodec.so OR ProofCodec.framework
CRASH IMAGE ID: ELF Build ID OR Mach-O UUID (exact from report)
CANDIDATE SYMBOL FILE: immutable archive path
CANDIDATE SYMBOL ID: exact readelf/dwarfdump output
MATCH STATUS: MATCH / MISMATCH / MISSING / PARTIAL / NOT_RUN
DEBUG INFO LEVEL: SYMBOL_TABLE / FULL / dSYM DWARF / UNKNOWN
SYMBOLIZER: ndk-stack/LLVM OR Xcode/crashlog/atos (version)
SOURCE LINE: UNKNOWN until verified exact ID and line info
ROOT CAUSE: UNCONFIRMED until reproduction/causality evidence
USER FLOW: synthetic owner A->B, proof-73, op-73 if relevant
PRIVACY: B never sees A, backend B->order73 returns 403
IDEMPOTENCY: one BB-73 per op-73
EVIDENCE: redacted links, hashes and owner
FIX BUILD: next signed release ID + source revision (after patch)
GO/NO_GO: governed by actual release policy
~~~

Mẫu này phân biệt **symbol matching** với **root-cause confirmation**, và **một báo cáo crash đã giải được** với **bài thử phát hành thực tế đã chạy**. Điền `UNKNOWN` thay vì tạo line giả nếu thiếu artifacts.

## 30. Nguồn chính thức, câu hỏi tự kiểm và kết luận

### 30.1. Android NDK, ELF symbols và crash reports

- Android Developers — [Include native symbols in your release build](https://developer.android.com/build/include-native-symbols): `ndk.debugSymbolLevel`, `SYMBOL_TABLE/FULL`, AAB/APK, Play Console và native-debug-symbols archive.
- Android Developers — [ndk-stack](https://developer.android.com/ndk/guides/ndk-stack): giải native tombstone/logcat bằng unstripped `.so` và `-sym/-dump`, giữ crash header.
- Android Developers — [Debug your project with Android NDK](https://developer.android.com/ndk/guides/debug): debugging native code, tombstones và symbols; thông tin `ApplicationExitInfo` khi được hỗ trợ.
- Android Developers — [Android ABIs](https://developer.android.com/ndk/guides/abis): ABI `arm64-v8a`, `armeabi-v7a`, `x86_64` và cách native libs được đóng gói.
- Android Open Source Project — [Diagnosing native crashes](https://source.android.com/docs/core/tests/debug/native-crash): ý nghĩa signal, `BuildId` trong tombstone, registers/memory map và false assumptions.
- Android Developers — [ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo): process exit reasons, native crash và trace stream theo API availability.
- Android Developers — [Fix optimization problems](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization): `mapping.txt`, `retrace` cho R8 DEX, tách với native symbols.
- Android Developers — [APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): đọc artifact và ánh xạ Java/Kotlin obfuscated code.
- Firebase — [Crashlytics NDK](https://firebase.google.com/docs/crashlytics/ndk-reports): thiết lập/báo cáo crash C++ khi dùng Crashlytics và symbol upload.
- Android Developers — [Android app bundles](https://developer.android.com/guide/app-bundle): phân phối AAB/split APK và sự khác biệt với một file APK duy nhất.

### 30.2. Apple Mach-O, dSYM và Xcode crash report

- Apple Developer Documentation — [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): thu, quản lý và phân tích crash reports.
- Apple Developer Documentation — [Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report): đọc backtrace và tìm frame quan trọng.
- Apple Developer Documentation — [Examining the fields in a crash report](https://developer.apple.com/documentation/xcode/examining-the-fields-in-a-crash-report): exception/termination, triggered thread và Binary Images.
- Apple Developer Documentation — [Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report): symbolication, `crashlog`, `atos`, architecture và image address.
- Apple Developer Documentation — [Locating a missing debug symbol file](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file): dSYM, Mach-O UUID matching, `mdfind` và `dwarfdump --uuid`.
- Apple Developer Documentation — [Identifying the cause of common crashes](https://developer.apple.com/documentation/xcode/identifying-the-cause-of-common-crashes): `EXC_BAD_ACCESS`/`SIGABRT`/common report patterns.
- Apple Developer Documentation — [Identifying high-memory use with jetsam reports](https://developer.apple.com/documentation/xcode/identifying-high-memory-use-with-jetsam-event-reports): OS memory termination không đồng nghĩa native fault stack.
- Apple Developer Documentation — [Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): debug symbols và archive settings.
- Apple Developer Documentation — [Testing a release build](https://developer.apple.com/documentation/xcode/testing-a-release-build): release-only differences và verification.
- Apple WWDC21 — [Symbolication: Beyond the basics](https://developer.apple.com/videos/play/wwdc2021/10211/): UUIDs, image load addresses, dSYM, inlined functions và debugger tools.

**Phiên bản công cụ:** Android NDK/AGP, Crashlytics, Xcode/LLDB, SDK iOS/Android và Play/App Store pipelines có thể thay đổi đường dẫn/tùy chọn. Trước khi chạy lệnh minh họa, đối chiếu tài liệu với **toolchain thực**, xác định file được quyền truy cập và giữ exact binary provenance. Một ví dụ phiên bản `Android16/iOS26` trong bài là **fixture**, không phải máy thật đã được kiểm. Không tự suy một cơ chế distribution cũ như Bitcode vẫn áp dụng cho bản mới.

### 30.3. Câu hỏi tự đánh giá

1. Vì sao cùng `versionName=2.4.0` không chứng minh native symbols khớp?
2. ELF `Build ID` là identity của toàn APK hay của từng image?
3. Điều gì khác nhau giữa Git commit SHA, signed artifact SHA-256 và ELF Build ID?
4. Khi stripped `.so` khác SHA-256 với unstripped `.so`, có thể vẫn matching không?
5. Android `tombstone pc 0x12a40` khác register PC tuyệt đối như thế nào?
6. `ndk-stack` cần những thông số/artifacts tối thiểu nào?
7. Vì sao không dùng `mapping.txt` để giải `SIGSEGV` trong `.so`?
8. `SYMBOL_TABLE` khác `FULL` về mức thông tin ra sao?
9. Khi vendor đã strip mất DWARF, AGP `FULL` có khôi phục source line được không?
10. Android AAB đa ABI khiến “versionCode đủ để chọn symbols” sai ở đâu?
11. Trong iOS `.ips`, Binary Images cung cấp thông tin nào?
12. Vì sao UUID của `Delivery.app` không dùng được cho frame `ProofCodec.framework`?
13. Khi `dSYM` có cùng tên file nhưng khác UUID với report, cần làm gì?
14. `atos` cần `-arch`, `-o`, `-l` và address gắn với điều gì?
15. `0x104c012a0−0x104c00000` bằng bao nhiêu theo hex và byte?
16. Vì sao matching UUID đúng chưa đủ xác nhận root cause native?
17. Khi report chỉ có Jetsam, có thể bịa một crashed-thread PC không?
18. Nếu 6/8 image/slice có symbols đúng, có được gọi “75% crashes đã giải được” không?
19. Khi B thấy ảnh A mà không crash, symbols có chứng minh data isolation đúng không?
20. Vì sao release421 có native unit tests xanh không thay thế symbols của crash420?

**Hướng đối chiếu:** (1) nhiều builds khác native layout; (2) từng ELF image/ABI; (3) source/integrity/native linkage identity khác nhau; (4) có, strip thay bytes nhưng Build ID có thể giữ; (5) relative vs loaded absolute PC; (6) raw log/tombstone, correct ABI và unstripped .so; (7) R8 cho DEX, không C++; (8) function vs function+DWARF file/line; (9) không; (10) mỗi ABI và third-party image có ID riêng; (11) image/load address/UUID/arch; (12) image khác; (13) reject và tìm đúng archive; (14) đúng crashed image/slice; (15) `0x12a0 = 4.768 byte`; (16) cần data flow/reproducer; (17) không; (18) không, là image coverage; (19) không, cần authorization/UI tests; (20) build-bound symbols và root-cause evidence.

### 30.4. Mười nguyên tắc chốt bài

1. **Không chọn symbol bằng filename hay “latest”.**
2. **Android: ELF Build ID + ABI + image name/path.**
3. **iOS: Mach-O UUID + architecture + image name.**
4. **R8 `mapping.txt` và NDK debug symbols có nhiệm vụ khác nhau.**
5. **Một app có nhiều dynamic/native images, mỗi image có danh tính riêng.**
6. **Stripped binary và symbols có thể khác hash nhưng cùng identity được kiểm.**
7. **Kết quả có tên hàm không đồng nghĩa đã có file/line hoặc root cause.**
8. **Symbols sai/missing phải fail closed, không bịa dòng source.**
9. **Lưu artifacts đúng bản dựng, hạn chế quyền truy cập và gắn evidence.**
10. **Native crash investigation không được quên bảo mật, offline durability và idempotency.**

**Kết luận:** kỹ năng cốt lõi khi đọc native crash không phải là biết nhiều lệnh debugger nhất, mà là thiết lập một chuỗi chứng cứ **crash report → image + ABI/architecture + Build ID/UUID → đúng symbols của final build → địa chỉ/frame đã giải mã → source revision → thí nghiệm xác nhận nguyên nhân**. Trên Android, dùng tombstone/ELF Build ID và unstripped NDK symbols; trên iOS, dùng Binary Images/Mach-O UUID và đúng dSYM từng executable/framework. Nếu một mắt xích bị thiếu hoặc mismatch, hãy ghi **MISSING/MISMATCH/UNCONFIRMED** chứ không lấy build kế cận để gắn tên hàm “có vẻ đúng”. Sau khi giải mã được frame, vẫn phải kiểm **buffer lifetime, async callbacks, quyền tài khoản A/B, chứng từ ngoại tuyến và idempotent receipt**. Bài này cung cấp **tài liệu, code mẫu và test cases giả định**; không tuyên bố đã biên dịch SDK, chạy crash trên thiết bị hoặc hoàn tất QA học thuật của bước tiếp theo.

