# Đọc dấu vết lỗi bằng tệp ký hiệu đúng bản dựng và thử đường chạy khi nền tảng thiếu plugin trong Unity

Một bản **ForestRunner 1.8.0** viết bằng Unity chạy bình thường trong Editor, nhưng bản Android ARM64 thỉnh thoảng thoát đột ngột khi gọi SDK C++. Báo cáo lỗi chỉ có địa chỉ trong `libnative_probe.so`, không thấy tên hàm hay dòng nguồn. Một bản Windows khác lại hiện `DllNotFoundException` trên máy không có plugin, trong khi WebGL được thiết kế **không dùng plugin native** nhưng vẫn phải chơi được. Hai tình huống này đòi hỏi hai năng lực khác nhau: **symbolicate đúng bản dựng để hiểu native crash** và **thiết kế đường chạy thay thế có kiểm thử** khi native plugin không khả dụng.

Bài thuộc chương **Plugin C++ cho Unity** trong module **GAME_UNITY**: phát triển và phát hành trò chơi Unity với Scene, GameObject/prefab, C# và MonoBehaviour, tích hợp đồ họa/vật lý/âm thanh, quản lý tài nguyên, đóng gói và đo hiệu năng trên thiết bị đích. Ta sử dụng một hàm C ABI nhỏ để mô phỏng đường gọi native, tập hợp dấu vết lỗi theo platform và đối chiếu **binary ↔ symbol file** bằng định danh do linker tạo. Sau đó triển khai **adapter + fallback managed** cho một phép tính tùy chọn, có NUnit và ma trận Player tests. Các đường dẫn, địa chỉ, mã build và log dưới đây là **dữ kiện minh họa**, không phải bằng chứng đã chạy công cụ hoặc thu crash từ một người chơi thực.

**Phạm vi phiên bản:** cách xuất symbol của Unity/IL2CPP, C++ toolchain và nơi tải crash reports thay đổi theo Unity version, NDK/Xcode/Visual Studio và dịch vụ phân phối. Bài dùng nguyên lý phổ biến — **PDB GUID/Age trên Windows, ELF Build ID trên Android/Linux, dSYM/Mach-O UUID trên Apple** — và nhắc kiểm tài liệu chính thức của đúng SDK. Không có một lệnh symbolicate chung áp dụng nguyên xi cho mọi OS/CPU hoặc tất cả các phiên bản Unity.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài học, bạn có thể:

1. Phân biệt **managed C# exception**, lỗi **native loader/binding**, **native crash** và **build/link failure**.
2. Hiểu vì sao chỉ có file `.dll`/`.so`/`.dylib` chưa đủ để đọc stack, và tại sao **symbols phải khớp chính xác binary phát hành**.
3. Xác minh **PDB GUID + Age**, **ELF Build ID**, **Mach-O/dSYM UUID** và architecture trước khi symbolicate.
4. Thu dấu vết từ Windows dump, Android tombstone/logcat, Linux core dump hoặc Apple crash report mà không phát tán secrets/PII.
5. Tách stack native của **plugin C++**, stack **Unity engine/IL2CPP**, và stack **managed C#** để quy đúng chủ sở hữu lỗi.
6. Xây wrapper P/Invoke **đúng ABI** có đường chạy không dùng plugin trên platform không hỗ trợ và đường fallback có dấu vết khi loader báo thiếu thư viện.
7. Biết lỗi nào C# `try/catch` có thể phản hồi và lỗi nào là **process crash phải sửa native code**.
8. Kiểm logic fallback bằng **EditMode NUnit**, sau đó lập ma trận smoke/negative test trên **Player thực**.

**Kết quả thực hành:** với cùng `releaseId + plugin binary identity`, nhóm tìm được đúng symbol để biến địa chỉ thành hàm/nguồn có thể điều tra, không đánh dấu địa chỉ đã giải mã từ một bản SDK khác là thành công. Trên WebGL (không có native binary), chức năng tùy chọn chạy qua managed fallback; trên Android/Windows có plugin tương thích, hệ dùng native; khi plugin bị thiếu, hệ thông báo **trạng thái degrade rõ ràng**, không âm thầm coi build release đạt.

## 2. Phân loại lỗi trước khi tìm symbols

Không phải lỗi nào nhắc đến `native_probe` cũng là segmentation fault cần `addr2line`. Hãy phân loại **thời điểm** và **tầng xảy ra lỗi**:

| Nhóm | Ví dụ dấu hiệu | Loại evidence cần trước |
| --- | --- | --- |
| **Managed C# exception** | `NullReferenceException`, `InvalidOperationException` với stack C# còn nguyên. | Unity Player.log, C# stack traces, version/scene, bước tái hiện. |
| **Loader không mở được plugin** | `DllNotFoundException`, Android `dlopen failed`, Apple `dyld: Library not loaded`. | File/ABI của package, dependency tree, OS loader log. |
| **Không tìm thấy export** | `EntryPointNotFoundException` hoặc `UnsatisfiedLinkError` do JNI/signature. | Tên `DllImport`/JNI, C ABI, exported symbols, đúng version. |
| **Sai binary/architecture** | `BadImageFormatException`, `wrong ELF class` hoặc linker “wrong architecture”. | OS, process architecture, binary format/ABI, SDK target. |
| **Native runtime crash** | Windows access violation, Android SIGSEGV/SIGABRT, Apple `EXC_BAD_ACCESS`. | Crash dump/tombstone + chính xác binary/debug symbols. |
| **Build/link failure** | `undefined symbol` lúc tạo iOS Player, thiếu `.a`, Android Gradle failure. | Compiler/linker/build logs; chưa có runtime crash để symbolicate. |
| **Logic plugin sai nhưng không crash** | SDK trả mã lỗi, số đo sai, timeout/callback mất. | API status codes, telemetry và test contract; stack symbols có thể không cần. |

**Hai quy tắc không được nhầm:**

- `DllNotFoundException` **không chắc file chính bị thiếu**: thư viện chính có thể tồn tại nhưng một **transitive dependency** không tìm thấy. Trước hết kiểm package và OS loader.
- `SIGSEGV`/`EXC_BAD_ACCESS` **không phải managed exception thông thường**. `try/catch (DllNotFoundException)` không bảo vệ process khỏi native code dereference con trỏ rỗng, ghi quá buffer hoặc stack corruption.

### 2.1. Lỗi xảy ra ở đâu trong đường gọi?

~~~text
Unity Scene / MonoBehaviour
          |
          v
C# wrapper / DllImport
          |
          +--> assembly/compile/stripping issue
          |
          v
OS loader (load PE/ELF/Mach-O + dependencies)
          |
          +--> missing library / wrong ABI / missing symbol
          |            -> loader diagnostics / explicit fallback
          v
Native C ABI export (function pointer + marshaling)
          |
          +--> native status code -> handle as expected failure
          |
          +--> invalid pointer / allocator / thread / race
                       -> crash dump / tombstone / dSYM/PDB/ELF debug
~~~

Nếu `DLL có mặt` nhưng `EntryPoint` sai, **đổi symbol name hoặc recompile binary hợp lệ**; không chỉ cung cấp PDB. Nếu symbolicated stack chỉ ra `std::vector`/`memcpy` trong SDK, cần điều tra **caller + lifetime + ABI**; không mặc định thư viện hệ thống là tác nhân gốc.

## 3. “Đúng bản dựng” có nghĩa gì?

Một file ký hiệu (**debug symbols**) ánh xạ **instruction addresses** về tên hàm, file/dòng nguồn và đôi khi inline frames. Compiler/linker có thể thay hoàn toàn địa chỉ khi thay **optimization flags, link order, LTO, stripping, compiler version hoặc source code**. Vì vậy “cùng version 1.8.0” không đủ.

| Platform | Runtime binary | Symbol/identity quan trọng | Điều phải khớp |
| --- | --- | --- | --- |
| **Windows** | `native_probe.dll` dạng PE x64. | `native_probe.pdb`, thường có **PDB GUID + Age** trong CodeView/RSDS. | PE tham chiếu đúng PDB identity; đúng architecture, release artifact. |
| **Android/Linux** | `libnative_probe.so` dạng ELF từng ABI. | Unstripped ELF/debug info, `.debug` tách rời, **ELF Build ID** hoặc GNU debuglink tùy toolchain. | Build ID/debuglink/addresses đúng thư viện thực đang chạy. |
| **iOS/macOS** | Mach-O, framework hoặc static-linked code trong app/framework. | `.dSYM`, **Mach-O UUID** của từng architecture slice. | UUID + architecture + module chứa crash frame. |
| **Unity IL2CPP** | Binary Player/`libil2cpp.so`/framework tùy target. | **IL2CPP/native symbols** được Unity/toolchain xuất từ **đúng Player build**. | Không dùng PDB/dSYM của plugin để symbolicate engine/IL2CPP frames. |
| **Managed C#** | Managed assemblies/code converted theo backend. | C# stack traces, line info/debugging symbols khi có; IL2CPP mapping tùy pipeline. | Build revision, scripting backend, debug symbol settings tương ứng. |

### 3.1. Windows PDB: GUID và Age

`native_probe.pdb` không chỉ cần **cùng tên file** với DLL. PE thường giữ một **CodeView RSDS record** tham chiếu tới PDB signature (GUID) và **Age**. Symbol loader phù hợp sẽ kiểm identity trước khi dùng. Một PDB của build hôm qua có thể vẫn có hàm `NP_TryMeasure` nhưng **địa chỉ nguồn sai**, khiến điều tra nhầm.

Không dùng mẹo **tắt kiểm signature/force load PDB không khớp** để ghi nhận “symbolication PASS”. Có thể dùng symbols không khớp để thăm dò có nhãn cảnh báo trong lab, nhưng **không** dựa vào nó làm kết luận production.

### 3.2. Android/Linux ELF: Build ID khác tên `.so`

ELF Build ID thường nằm trong note `.note.gnu.build-id`, ví dụ một chuỗi hex được linker gắn khi tạo binary. Có thể tách debug info bằng `objcopy`/`llvm-objcopy`, giữ file unstripped hoặc `.debug` tương ứng và kiểm bằng **Build ID/GNU debuglink**. Với cùng `libnative_probe.so` trên `arm64-v8a` và `x86_64`, phải giữ **hai bộ symbol riêng**; không ghép do cùng tên.

**Nên lấy Build ID của thư viện trong artifact thực được phát** (APK/AAB split/Player package), không chỉ file tạm trong thư mục build trung gian. Nếu package chép nhầm `.so` cũ, symbols của bản build mới sẽ **không khớp với binary chạy**.

### 3.3. Apple dSYM: UUID và architecture slice

Với Mach-O, công cụ như `dwarfdump --uuid` cho biết **UUID của binary** và của `.dSYM`. Một `.xcframework` có thể mang các slices cho **iOS device ARM64**, **iOS simulator ARM64/x86_64** và macOS; **ARM64 trên simulator không phải slice của iOS device**. Khi đọc crash log `arm64`, phải khớp cả **UUID và platform/architecture** của module có frame.

Nếu native plugin được link **static vào executable/UnityFramework**, stack có thể nằm trong module lớn đó thay vì một file `native_probe.dylib` riêng. Cần đúng dSYM của **module đã chứa mã**, không chỉ tên SDK.

### 3.4. Symbols không thay đổi binary đã gửi người chơi

Thông thường release binary được **strip debug information** để giảm kích thước, còn symbols nhạy cảm được lưu riêng trong artifact store có quyền hạn. Symbolication dùng các file debug đó ở hệ thống điều tra hoặc dịch vụ được cấp quyền. **Không nhúng source map chứa đường dẫn nhạy cảm và symbols đầy đủ vào bản phát hành công khai** nếu không có lý do đã được duyệt.

## 4. Release manifest và kho symbols bất biến

Một đội khó đọc crash nếu chỉ lưu `ForestRunner.apk` mà không biết plugin được build từ commit nào. Tạo manifest nội bộ liên kết **game build → plugin binary → symbols → crash report**:

~~~json
{
  "releaseId": "forestrunner-1.8.0-rc2",
  "clientVersion": "1.8.0",
  "sourceRevision": "example-commit-8fd2",
  "unityVersion": "<actual Unity version>",
  "scriptingBackend": "IL2CPP",
  "target": "Android",
  "abi": "arm64-v8a",
  "nativePlugin": {
    "libraryName": "libnative_probe.so",
    "pluginRevision": "example-native-commit-b14",
    "binarySha256": "<sha256 of packaged .so>",
    "elfBuildId": "<actual ELF Build ID>",
    "symbolArtifactId": "<internal symbol archive ID>",
    "symbolSha256": "<sha256 of matching symbol artifact>"
  },
  "playerSymbolsId": "<IL2CPP/player symbols for same release>",
  "distributionChannel": "closed-test",
  "symbolAccessPolicy": "restricted-to-debugging-team"
}
~~~

**Ví dụ chỉ là manifest**, không chứa bytes của symbol, private key ký ứng dụng hay upload token. **SHA-256 của file** dùng kiểm integrity của artifact, còn **Build ID/GUID+Age/UUID** là định danh để symbol loader đối chiếu mã máy; hai loại không thay thế nhau. Nếu tổ chức lưu symbol archive nén, hash archive khác hash file `.pdb`/`.dSYM` hoặc unstripped `.so` bên trong — ghi rõ đối tượng đang băm.

### 4.1. Đường lưu trữ đề xuất

~~~text
CI đã build đúng revision, build profile và target
         |
         +--> Player đã ký / APK-AAB / executable
         |            |
         |            +--> checksum, releaseId, ABI
         |
         +--> native plugin unstripped / PDB / dSYM
         |            |
         |            +--> Build ID / GUID+Age / UUID
         |
         +--> Unity IL2CPP/player symbols (nếu có)
         |
         v
KHO ARTIFACTS KHÔNG THAY THẾ (theo quyền truy cập)
         |
         +--> production package -> kênh phân phối
         |
         +--> private symbols -> crash/symbolication service
         |
         +--> manifest mapping -> release/on-call
~~~

**Không rebuild lại rồi gọi đó là “symbols của bản lỗi”** trừ khi đã kiểm định danh chính xác. Rebuild cùng commit có thể tạo binary khác do timestamps, toolchain hoặc nondeterministic linkage; hơn nữa người chơi có thể đang chạy bản native plugin trước khi team sửa cache/SDK.

### 4.2. Chính sách lưu symbols

- Giữ cả **binary phát hành đã đóng gói** và symbols liên quan, phân chia theo **releaseId, platform và ABI**.
- Lưu **PDB GUID/Age, ELF Build ID, Mach-O UUID** vào manifest hoặc chỉ mục symbol server; không chỉ lưu một thư mục `latest`.
- Quyền đọc symbols có thể làm lộ tên hàm, source paths, kiểu dữ liệu hoặc thông tin kiến trúc; hạn chế theo **role**, log truy cập và retention.
- Không gửi dump chứa token người dùng, bộ nhớ nhạy cảm, đường dẫn cá nhân hay keys lên issue công khai; thực hiện redaction/consent theo chính sách.
- Khi upload symbols cho Play Console hoặc crash reporter, kiểm **đúng release/ABI** và phương thức upload của version SDK/service; việc upload thành công **không chứng minh** một crash đã symbolicate đúng.

## 5. Windows: từ access violation đến PDB đúng GUID/Age

Trên Windows Standalone, native plugin `native_probe.dll` được nạp vào Unity Player. Khi native code đọc/ghi vùng nhớ sai, hệ điều hành có thể báo **access violation (0xC0000005)** và tạo dump nếu ứng dụng được cấu hình thu thập. `Player.log` có thể ghi vài frame trước sự cố nhưng **không phải lúc nào giữ được native stack đầy đủ**.

### 5.1. Bộ evidence cần giữ

| Thành phần | Vai trò |
| --- | --- |
| **Dump của process bị lỗi** (minidump/full dump theo policy) | Thread, instruction pointer, loaded modules, exception context. |
| **Player và plugin binaries thực** | Tên module, architecture, địa chỉ/offset của mã máy. |
| **PDB của chính build đó** | Map địa chỉ tới hàm/line info khi có debug info. |
| **Release manifest** | Unity version, IL2CPP/Mono, commit, symbol IDs, package checksum. |
| **Repro** | Scene, thao tác, input/SDK call, thời điểm, build channel, máy/OS/GPU. |

Dump có thể chứa **dữ liệu bộ nhớ nhạy cảm**. Không upload full dump lên chat công khai hoặc issue chung cho toàn công ty; cấp quyền cho nhóm điều tra và tuân chính sách privacy/retention.

### 5.2. Quy trình đọc bằng debugger có kiểm soát

Trên một máy chẩn đoán Windows có công cụ phù hợp (ví dụ WinDbg/Visual Studio), hướng thao tác thường là:

~~~text
1. Mở dump trong debugger.
2. Kiểm native_probe.dll có mặt trong loaded modules không.
3. Đối chiếu path, version, image architecture, binary hash.
4. Nạp PDB từ kho symbols NỘI BỘ có quyền truy cập.
5. Kiểm debugger báo symbols đã khớp/được nạp đúng.
6. Đọc crashing thread + call stack, source/line nếu có.
7. Kiểm các frames trước/sau biên P/Invoke và thời điểm quản lý lifetime.
~~~

Ví dụ các lệnh **được minh họa để chạy trong WinDbg** sau khi mở dump:

~~~text
!analyze -v
lmvm native_probe
.sympath+ C:\internal-symbols
.reload /f native_probe.dll
~* k
~~~

`!analyze -v` giúp bắt đầu phân tích, `lmvm` liệt kê thông tin module và tình trạng symbol, `.sympath+` thêm đường nội bộ, `.reload /f` thử nạp symbols lại và `~* k` xem stack các threads. **Không dùng nguyên tên folder như bằng chứng PDB đã khớp**: cần kiểm output debugger thực sự chọn đúng symbols và không có cảnh báo mismatched/no symbols. Lệnh/syntax có khác biệt tùy debugger, phiên bản và kiểu dump.

Nếu muốn so export/format của DLL, có thể dùng lệnh từ Visual Studio Developer Command Prompt:

~~~text
dumpbin /headers native_probe.dll
dumpbin /dependents native_probe.dll
dumpbin /exports native_probe.dll
~~~

Các lệnh này **không thay thế việc kiểm GUID + Age của PDB**. Một số toolchain có `llvm-readobj --codeview` hoặc `llvm-pdbutil` để đọc metadata liên quan, nhưng format và mức độ hỗ trợ phụ thuộc bản LLVM/Visual Studio. Nguồn xác nhận cuối cùng là debugger/symbol tool cho biết **PDB identity khớp** với module trong dump.

### 5.3. Đọc stack theo tầng, không đoán từ tên hàm cuối

Một stack giả định đã symbolicate có thể như sau:

~~~text
Exception: 0xC0000005 (Access violation)
Faulting module: native_probe.dll
Thread: Worker-3

native_probe!ReadSensorBuffer + 0x2A
native_probe!NP_TryMeasure + 0x71
GameAssembly!<IL2CPP/native wrapper frame>
UnityPlayer!<engine scheduling frame>
~~~

**Không kết luận chỉ từ `ReadSensorBuffer` rằng sensor API của OS sai.** Kiểm con trỏ đã được cấp phát/chuyển từ C#, chiều dài buffer, lifecycle của native object, callback thread và memory allocator. Dấu offset `+0x2A` giúp tìm instruction gần nhất, nhưng **source line còn phụ thuộc mức tối ưu/inlining**; compiler tối ưu có thể gộp/chuyển lệnh và một dòng C++ ứng với nhiều machine instructions.

Nếu dump cho thấy thread đang crash trong `vcruntime`/`memcpy` nhưng caller là plugin, vẫn cần phân tích **đối số và bộ nhớ** chứ không tự gắn lỗi cho thư viện hệ thống.

## 6. Android: tombstone, ABI và unstripped ELF đúng Build ID

Trên Android, native crash có thể xuất hiện dưới dạng `SIGSEGV`, `SIGABRT`, `SIGBUS` hay lỗi linker. Android crash diagnostics/tombstone thường chứa **backtrace của thread**, `pc` và đường dẫn tới ELF module. Nơi lấy dữ liệu tùy quyền: `adb logcat`/bugreport trên thiết bị debug, công cụ native crash reporter, Google Play Android vitals hoặc nền tảng telemetry có hỗ trợ NDK.

### 6.1. Một tombstone giả định

~~~text
Build: ForestRunner 1.8.0 (Android arm64-v8a)
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)

backtrace:
  #00 pc 0000000000003a18  .../lib/arm64/libnative_probe.so
       (BuildId: a1b2c3d4...example)
  #01 pc 0000000000012240  .../lib/arm64/libil2cpp.so
       (BuildId: 9f8e7d6c...example)
  #02 pc 000000000000d0b0  .../lib/arm64/libunity.so

Thread: UnityMain (example only)
~~~

Chuỗi `BuildId` và địa chỉ trên chỉ **minh họa**. Trong thực tế, bản cắt ngắn Build ID không đủ để xác nhận khớp; dùng **giá trị đầy đủ** và kiểm ABI. Những frame `libil2cpp.so`/`libunity.so` cần **symbols của Player/engine đúng bản**, không thể dùng `libnative_probe.so.debug` để giải mã mọi địa chỉ.

### 6.2. Lấy đúng file trước khi symbolicate

1. Xác định `releaseId`/versionCode và kênh phân phối của người gặp lỗi.
2. Xác định **ABI thực** trên máy: `arm64-v8a`, `armeabi-v7a` hoặc `x86_64` nếu sản phẩm hỗ trợ; không lấy symbols x86_64 cho ARM64.
3. Từ **APK/AAB split đã phân phối**, xác nhận tên/sha256/Build ID của `libnative_probe.so`. AAB có thể phân phối ABI-specific splits, nên tên AAB không chứng minh mỗi thiết bị nhận cùng một `.so`.
4. Từ kho artifact CI, lấy **unstripped ELF** hoặc `.debug` matching Build ID cho ABI đó.
5. Chỉ sau khi đối chiếu Build ID và frame module mới tra địa chỉ bằng toolchain.
6. Đọc **cả crashing thread và các threads liên quan**, kiểm callback ownership, allocator và hoạt động trước crash.

Với Android NDK/LLVM, các lệnh minh họa:

~~~text
llvm-readelf -h libnative_probe.so
llvm-readelf -n libnative_probe.so
llvm-readelf -d libnative_probe.so

llvm-addr2line -C -f -i \
  -e <matching-arm64-unstripped-libnative_probe.so> \
  0x0000000000003a18
~~~

`llvm-readelf -h` xác định `Machine: AArch64` và class ELF, `-n` xem Build ID, `-d` xem dependencies khi cần. `llvm-addr2line` cố giải mã address thành function/file:line, `-C` demangle C++, `-f` in function và `-i` thử hiển thị inline frames. Tên binary ví dụ có angle brackets; trong shell thực, thay bằng **đường dẫn được cấp quyền**, không paste ký tự placeholder.

**Địa chỉ cực kỳ quan trọng:** một địa chỉ trên stack có thể là **PC đã tương đối với module** (như nhiều Android tombstone entries) hoặc **địa chỉ ảo tuyệt đối**. Trước khi nhập vào `addr2line`, phải xác minh định dạng của report và **load bias/ASLR**. Không gửi thẳng một absolute virtual address rồi báo `??:0` là “thiếu symbol” nếu chưa chuyển đúng offset. Những executable có PIE và shared libraries được loader đặt lại base tại runtime.

### 6.3. Dùng `ndk-stack` khi log phù hợp

Android NDK có công cụ `ndk-stack` để biến backtrace logcat/tombstone thành biểu diễn có tên hàm:

~~~text
ndk-stack -sym <matching-unstripped-symbol-directory> \
          -dump <captured-logcat.txt>
~~~

Thư mục symbols phải có binary **unstripped tương ứng với ABI và build** mà công cụ mong đợi. Nếu file có cùng tên nhưng Build ID khác, kết quả không đáng tin. Một số crash reporter tự làm symbolication sau khi upload **native debug symbols** đúng phiên bản; vẫn phải xác minh release/ABI mapping trong dashboard.

Khi phát hành bằng Google Play App Bundle, nhiều workflow cho phép upload **native debug symbols** qua cơ chế được Play hỗ trợ; cấu trúc `native-debug-symbols.zip`, cách đóng gói và giới hạn có thể khác theo Android Gradle/Unity/Play version. Không chỉ dựa vào “upload succeeded”; lấy một crash test từ chính bản phát hành và kiểm frame thực sự được giải mã với đúng Build ID.

### 6.4. Điều tra `SIGABRT` khác `SIGSEGV`

- `SIGSEGV` thường cho biết truy cập bộ nhớ không hợp lệ, nhưng có thể do memory corruption xảy ra **trước thời điểm crash**.
- `SIGABRT` có thể đến từ `abort()`, assert, C++ runtime terminate, allocator báo lỗi hoặc kiểm tra safety của thư viện; xem **abort message** trong tombstone.
- `SIGBUS` có thể liên quan alignment/truy cập bộ nhớ hoặc mmap/file state; không quy kết một lý do duy nhất.
- Crash ở Unity render/audio thread có thể phát sinh từ plugin callback sai thread hoặc lifecycle dispose; cần kiểm thread names và thời điểm Scene/App shutdown.

**Không thêm `try/catch` trong C# để “bắt SIGSEGV”.** Hãy sửa native pointer ownership, ABI, thread sync, memory lifetime và tăng độ phủ test instrumentation. Trên Android/Linux, AddressSanitizer/UBSan có thể hữu ích cho **native library debug builds** nếu toolchain/OS/Unity integration hỗ trợ, nhưng không xem đây là nút bật không tốn chi phí trên mọi Player release.

## 7. Linux: core dump, ELF Build ID và môi trường runtime

Với Linux Standalone, native library cũng là `.so` ELF; có thể dùng core dump với `gdb`/`lldb` trên hệ thống cho phép. Quy tắc **Build ID matching** giống Android nhưng ABI/`glibc`/system dependencies khác.

Trình tự:

1. Xác minh cơ chế tạo core dumps được hệ điều hành/ứng dụng cho phép; một số môi trường chặn core dump hoặc chuyển sang crash collector.
2. Bảo vệ core dump vì có thể chứa memory của process, player tokens và tài nguyên nhạy cảm.
3. Lấy **binary Player + libnative_probe.so chính xác** và debug info thuộc build đã chạy.
4. So `readelf -n`/Build ID, `readelf -d` dependencies, sau đó nạp binary/core vào debugger tương thích architecture.
5. Đọc faulting thread, thread ownership, plugin callsite và core/backtrace cùng release manifest.

Lệnh minh họa chỉ thực hiện trên **máy điều tra được phép**:

~~~text
readelf -h libnative_probe.so
readelf -n libnative_probe.so
readelf -d libnative_probe.so

gdb <exact-player-executable> <restricted-core-file>
(gdb) info sharedlibrary
(gdb) thread apply all bt
~~~

Nếu shared library trong core map một đường dẫn không còn tồn tại, debugger có thể phải được cấu hình **sysroot/solib-search-path** tương ứng runtime package; không lấy `.so` từ máy developer tùy tiện. Một binary được build với `glibc` mới hơn thiết bị đích có thể fail loader **trước khi chạy hàm plugin**, khi đó phải xem `GLIBC_x.y not found` và toolchain compatibility, không tìm một C++ stack không tồn tại.

## 8. iOS/macOS: đối chiếu UUID trước khi dùng dSYM

Trong hệ Apple, crash report thường chỉ ra **exception type**, thread bị lỗi, danh sách **Binary Images** và các stack frames với module/addresses. Với Mach-O và `.dSYM`, nguyên tắc chính là **đúng UUID cho đúng architecture slice**.

### 8.1. Kiểm UUID của binary và dSYM

Trên macOS với Xcode command-line tools, có thể kiểm:

~~~text
dwarfdump --uuid ForestRunner.app/ForestRunner
dwarfdump --uuid ForestRunner.app.dSYM

dwarfdump --uuid NativeProbe.framework/NativeProbe
dwarfdump --uuid NativeProbe.framework.dSYM
~~~

Các đường dẫn chỉ là ví dụ; sản phẩm thật có thể đặt plugin trong `UnityFramework.framework` hoặc liên kết static vào app. **Chỉ những module có mặt trong crash Binary Images mới quyết định chọn dSYM**. Nếu UUID của `ForestRunner.app.dSYM` khớp executable nhưng crash frame nằm trong `UnityFramework`, bạn vẫn cần đúng dSYM của `UnityFramework`.

### 8.2. Phép tính địa chỉ load base

Giả sử báo cáo minh họa có:

~~~text
Module: NativeProbe.framework/NativeProbe
Architecture: arm64 (iOS device)
Loaded image base: 0x0000000102300000
Faulting address  : 0x0000000102341234
Image UUID        : <UUID from matching crash report>
~~~

Hiệu số offset là:

`0x102341234 − 0x102300000 = 0x41234`.

Với file dSYM tương ứng và công cụ `atos`, ví dụ:

~~~text
atos -arch arm64 \
  -o <NativeProbe.framework.dSYM/Contents/Resources/DWARF/NativeProbe> \
  -l 0x0000000102300000 \
  0x0000000102341234
~~~

**Không cộng/trừ slide hai lần.** `atos -l` đã nhận load address để giải mã runtime address theo cách của công cụ. Nếu dùng `llvm-symbolizer` hay một crash reporter khác, cần đối chiếu rõ công cụ nhận **runtime PC**, **unslid address** hay **offset**. Kiểm frame symbolicated với known frame/địa chỉ gần đó trước khi coi file/line là chính xác.

### 8.3. Những sai sót hay gặp trên Apple

- Chọn dSYM của **iOS Simulator arm64** cho crash **iOS device arm64** vì chỉ thấy chữ “arm64”.
- Chọn dSYM sau khi **rebuild lại Xcode project**, dù app version/bundle ID không đổi.
- Đọc dSYM của app trong khi crash module là **UnityFramework** hoặc dynamic framework khác.
- Chỉ xem frame `objc_msgSend`/`libsystem` mà bỏ qua callback native plugin cấp trước đó.
- Không có dSYM trong CI artifacts vì export/upload workflow đã cleanup sau khi archive.
- Không kiểm **dSYM UUID thực** với crash Binary Images hoặc với archive gốc.

Với **App Store Connect/Xcode Organizer**, việc lấy/symbolicate crash theo phương thức Apple có thể tự động khi upload symbols phù hợp. Dữ liệu crash có thể tới trễ, thiếu trên một số máy hoặc phụ thuộc quyền/privacy settings; không coi “chưa có crash report” là bằng chứng plugin không crash.

## 9. Điều tra root cause sau khi đã symbolicate

Một stack có tên hàm **chỉ thu hẹp vị trí crash**, không chứng minh nguyên nhân. Khi chuyển từ địa chỉ sang file/line, kiểm hợp đồng C# ↔ C ABI:

| Câu hỏi | Ví dụ sai | Kiểm/sửa |
| --- | --- | --- |
| **Calling convention** | Native dùng một quy ước, `DllImport` khai báo quy ước khác. | C ABI header và `CallingConvention` thống nhất từng platform. |
| **Độ rộng dữ liệu** | C++ `long` được hiểu giống C# `long` trên mọi OS. | Dùng `int32_t`/`int64_t`, `IntPtr` cho pointer và test ABI layout. |
| **Marshaling buffer** | Native nhận con trỏ tới array đã hết lifetime. | Gắn pin/copy buffer đúng, chiều dài rõ và owner giải phóng có hợp đồng. |
| **C++ object lifetime** | `Destroy` Scene object nhưng native callback vẫn giữ handle. | Shutdown/unsubscribe, reference count và thread sync rõ ràng. |
| **Thread affinity** | Callback background thread sửa GameObject/Transform. | Queue event về Unity main thread; native worker không gọi Unity API tùy ý. |
| **ABI version** | Wrapper mới gọi thư viện native cũ với struct size khác. | Export `GetAbiVersion`, kiểm version trước call; artifact lock. |
| **Exception boundary** | C++ exception ném xuyên C ABI/P/Invoke. | Bắt exception trong native, trả status code và resource cleanup. |
| **Race/allocator** | C# dispose handle khi thread C++ đang dùng. | Đồng bộ lifetime, theo dõi ownership, test shutdown/stress. |
| **Build configuration** | Chỉ Release/LTO crash, debug không tái hiện. | Giữ symbols của Release, dùng instrumentation ở build test tương đương. |

**Phân biệt lỗi thuộc Unity và lỗi thuộc plugin:** frame `libunity.so` hoặc `GameAssembly` ngay trước crash **không tự kết luận engine có bug**. Cần call chain, tham số, trạng thái object, thread và report có thể tái hiện. Nếu symbols khớp nhưng `??:0` do function inlining/stripping/no line tables, ghi đúng độ tin cậy thay vì tự bịa dòng nguồn.

### 9.1. Các mức kết luận

| Mức evidence | Ví dụ | Có thể ghi gì vào issue? |
| --- | --- | --- |
| **E0 – chưa xác minh binary** | Chỉ có địa chỉ và tên `.so`. | “Nghi liên quan module X, chưa symbolicate.” |
| **E1 – khớp symbol identity** | ELF Build ID/PDB GUID+Age/dSYM UUID đúng. | “Frame tại symbol X, đang kiểm tính đúng callsite.” |
| **E2 – tái hiện được** | Có bước reproducer hoặc crash harness nhất quán. | “Lỗi xảy ra khi gọi X trong điều kiện Y.” |
| **E3 – root cause đã kiểm** | ASan/trace/code review + patch + regression. | “Nguyên nhân đã xác nhận, patch kiểm trên target Z.” |

Không chuyển E1 thành E3 chỉ vì frame có tên `memcpy`, `NP_TryMeasure` hoặc vì stack nhìn “hợp lý”.

## 10. Thiết kế native API nhỏ, rõ trạng thái lỗi

Để thử fallback an toàn, ta dùng một chức năng **không quan trọng đối với quyền truy cập hoặc số dư vật phẩm**: plugin nhận số mẫu từ 0 tới 100.000 rồi trả về `sample × 3`. Việc tính trong C++ ở đây chỉ là bài test P/Invoke, không nhằm chứng minh có lợi thế hiệu năng; game thực nên dùng native plugin khi có yêu cầu SDK/hardware/cấp phép hoặc chi phí xử lý đã được đo.

Hợp đồng C ABI:

| Export symbol | Input/output | Trạng thái |
| --- | --- | --- |
| `NP_GetAbiVersion()` | Trả số nguyên ABI version. | `1` cho ví dụ này. |
| `NP_TryMeasure(int32_t sample, int32_t* output)` | `sample` từ 0 đến 100.000; ghi kết quả qua output pointer. | `0` = OK; `1` = input ngoài phạm vi; `2` = output pointer null. |

Tạo mã nguồn `native_probe.cpp` trong dự án C++ riêng **khi triển khai thực tế**:

~~~cpp
#include <cstdint>

#if defined(_WIN32)
    #define NP_EXPORT extern "C" __declspec(dllexport)
    #define NP_CALL __cdecl
#else
    #define NP_EXPORT extern "C" __attribute__((visibility("default")))
    #define NP_CALL
#endif

NP_EXPORT int32_t NP_CALL NP_GetAbiVersion() noexcept
{
    return 1;
}

NP_EXPORT int32_t NP_CALL NP_TryMeasure(
    int32_t sample, int32_t* output) noexcept
{
    if (output == nullptr)
        return 2;

    *output = 0;
    if (sample < 0 || sample > 100000)
        return 1;

    // 100000 * 3 = 300000, nằm trong int32_t.
    *output = sample * 3;
    return 0;
}
~~~

**Vì sao code nhỏ vẫn cần chú ý ABI?**

- `extern "C"` tránh C++ name mangling, để `EntryPoint` C# tìm đúng symbol.
- `int32_t` có chiều rộng cố định và tương ứng C# `int` trên các target đã chọn.
- `__cdecl` được khai báo ở Windows; phía C# cần `CallingConvention.Cdecl`.
- `noexcept` và mã trạng thái tránh ném C++ exception qua biên native–managed.
- Output pointer phải hợp lệ. Ví dụ C# sẽ truyền `out int`, không cố dùng `std::string` hoặc con trỏ C++ object.
- `NP_GetAbiVersion` giúp từ chối thư viện khác version trước khi gọi hàm còn lại, dù tên file cùng `native_probe`.

**Đường đóng gói minh họa:** Windows x64 dùng `native_probe.dll` (PE); Android ARM64 dùng `libnative_probe.so` (ELF) trong `arm64-v8a`. Để demo platform thiếu plugin, **macOS, Linux, iOS và WebGL** không có binary này và được xác định là **không hỗ trợ native path**, nên chỉ dùng managed fallback; nếu sản phẩm cần native trên các target đó, phải cung cấp binary/ABI và chính sách build tương ứng.

### 10.1. Không biến fallback thành cách che crash native

Ta xử lý được **loader/binding failures có exception managed** và native status codes được trả về bình thường. Nhưng nếu `NP_TryMeasure` làm hỏng bộ nhớ hay phát `SIGSEGV`, process có thể chết ngay, không chạy tiếp đoạn fallback. Vì vậy phải **kiểm soát chất lượng native plugin trước phát hành**, đồng thời giữ crash symbols để điều tra.

## 11. C#: gateway có kiểm tra platform và loader errors

Tách mã gọi plugin khỏi logic gameplay để kiểm được **không có plugin** mà không cần cố tình làm Player crash. Một interface `INativeProbeGateway` chỉ trả về **kết quả hoặc mã lý do thất bại**; không tự cộng item, lưu game hay phát network RPC.

Tạo `NativeProbeGateway.cs` trong Unity runtime:

~~~csharp
using System;
using System.Runtime.InteropServices;

public enum NativeCallStatus
{
    Success,
    UnsupportedPlatform,
    LibraryMissing,
    EntryPointMissing,
    InvalidBinary,
    AbiMismatch,
    NativeRejected,
    CorruptResult
}

public readonly struct NativeCall
{
    public readonly NativeCallStatus Status;
    public readonly int Value;

    public NativeCall(NativeCallStatus status, int value = 0)
    {
        Status = status;
        Value = value;
    }
}

public interface INativeProbeGateway
{
    NativeCall TryMeasure(int sample);
}

public sealed class UnityNativeProbeGateway : INativeProbeGateway
{
    // Chỉ compile P/Invoke trên các Player có native build
    // theo sản phẩm minh họa: Android và Windows Standalone.
#if !UNITY_EDITOR && (UNITY_ANDROID || UNITY_STANDALONE_WIN)
    private const string LibraryName = "native_probe";

    [DllImport(LibraryName,
        EntryPoint = "NP_GetAbiVersion",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int GetNativeAbiVersion();

    [DllImport(LibraryName,
        EntryPoint = "NP_TryMeasure",
        CallingConvention = CallingConvention.Cdecl)]
    private static extern int InvokeNative(
        int sample, out int output);
#endif

    public NativeCall TryMeasure(int sample)
    {
#if !UNITY_EDITOR && (UNITY_ANDROID || UNITY_STANDALONE_WIN)
        try
        {
            if (GetNativeAbiVersion() != 1)
                return new NativeCall(
                    NativeCallStatus.AbiMismatch);

            int status = InvokeNative(sample, out int value);
            return status == 0
                ? new NativeCall(NativeCallStatus.Success, value)
                : new NativeCall(NativeCallStatus.NativeRejected);
        }
        catch (DllNotFoundException)
        {
            return new NativeCall(
                NativeCallStatus.LibraryMissing);
        }
        catch (EntryPointNotFoundException)
        {
            return new NativeCall(
                NativeCallStatus.EntryPointMissing);
        }
        catch (BadImageFormatException)
        {
            return new NativeCall(
                NativeCallStatus.InvalidBinary);
        }
#else
        return new NativeCall(
            NativeCallStatus.UnsupportedPlatform);
#endif
    }
}
~~~

### 11.1. Ý nghĩa của preprocessor guards

- **Trong Editor:** ví dụ cố ý trả `UnsupportedPlatform` để chạy EditMode/PlayMode mà không cần binary native trùng architecture với máy phát triển.
- **Android/Windows Player:** compiler giữ `DllImport("native_probe")`; loader tìm `libnative_probe.so` hoặc `native_probe.dll` tương ứng khi method được gọi.
- **macOS/Linux/iOS/WebGL Player:** không biên dịch native imports từ ví dụ, nên không còn đường gọi `DllImport` cho file không tồn tại ở target này. Việc lựa chọn platform **do build quyết định**, không trông chờ tải thất bại mới rẽ nhánh.
- **iOS static plugin thật:** nếu sản phẩm hỗ trợ, thường cần linkage và có thể dùng `DllImport("__Internal")` với C symbols đã link; không thêm `__Internal` vào bài demo khi không có library iOS, vì lỗi linker có thể xảy ra **trước runtime fallback**.
- **Cùng tên thư viện logic:** `native_probe` không biến DLL Windows thành thư viện Android; mỗi target vẫn phải nhận **PE/ELF đúng ABI** qua Plugin Inspector và packaging.

### 11.2. Giới hạn của `catch`

`DllNotFoundException` có thể do thư viện chính hoặc một dependency không load được. `EntryPointNotFoundException` cho thấy tên C export không khớp hoặc thiếu symbol. `BadImageFormatException` chỉ là một cách một số runtime biểu diễn binary không hợp lệ; **không phải mọi sai ABI đều phát đúng exception này**, vì OS loader/IL2CPP có thể log lỗi khác hoặc chấm dứt process.

**Không catch `Exception` rồi lặng lẽ dùng fallback**. Vấn đề có thể là lỗi logic C#, memory corruption hoặc trạng thái không còn an toàn. Với một plugin tùy chọn, có thể bắt **tập lỗi loader/binding được thiết kế trước**, ghi reason code và chuyển hướng. Với plugin **anti-cheat, payment, identity, server-authoritative inventory** hoặc tính năng có ràng buộc bảo mật, thiếu plugin thường phải **chặn tính năng/fail closed**, không tự thay bằng đường giả lập thành công.

## 12. C#: service cho phép fallback nhưng không báo thành công giả

`UnityNativeProbeGateway` chỉ phản ánh khả năng gọi C ABI. `OptionalProbeService` quyết định liệu fallback có được phép dùng hay không và giữ **lý do** của trường hợp không đi đường native.

Tạo `OptionalProbeService.cs`:

~~~csharp
public enum ProbeSource
{
    RejectedInput,
    Native,
    ManagedFallback
}

public readonly struct ProbeOutcome
{
    public readonly ProbeSource Source;
    public readonly int Value;
    public readonly NativeCallStatus NativeStatus;

    public ProbeOutcome(
        ProbeSource source, int value,
        NativeCallStatus nativeStatus)
    {
        Source = source;
        Value = value;
        NativeStatus = nativeStatus;
    }
}

public sealed class OptionalProbeService
{
    private readonly INativeProbeGateway gateway;

    public OptionalProbeService(INativeProbeGateway gateway)
    {
        this.gateway = gateway ??
            throw new System.ArgumentNullException(
                nameof(gateway));
    }

    public ProbeOutcome Measure(int sample)
    {
        if (sample < 0 || sample > 100000)
            return new ProbeOutcome(
                ProbeSource.RejectedInput,
                0,
                NativeCallStatus.NativeRejected);

        NativeCall native = gateway.TryMeasure(sample);
        int expected = sample * 3; // Kiểm contract của demo.

        if (native.Status == NativeCallStatus.Success &&
            native.Value == expected)
        {
            return new ProbeOutcome(
                ProbeSource.Native,
                native.Value,
                NativeCallStatus.Success);
        }

        // Thành công nhưng trả dữ liệu không hợp contract
        // cũng phải đánh dấu, không coi là native PASS.
        NativeCallStatus reason =
            native.Status == NativeCallStatus.Success
                ? NativeCallStatus.CorruptResult
                : native.Status;

        // Fallback chỉ hợp lệ vì đây là phép đo demo
        // không ảnh hưởng thanh toán, bảo mật hoặc game state.
        return new ProbeOutcome(
            ProbeSource.ManagedFallback,
            expected,
            reason);
    }
}
~~~

**Điểm khác biệt có chủ đích:** `Measure(7)` có thể cho kết quả **21** ở cả hai nhánh, nhưng status phải phân biệt:

| Native outcome | `ProbeSource` | `Value` | `NativeStatus` |
| --- | --- | ---: | --- |
| Native chạy đúng, trả 21 | `Native` | 21 | `Success` |
| Build WebGL không có native path | `ManagedFallback` | 21 | `UnsupportedPlatform` |
| Android loader không thấy .so | `ManagedFallback` | 21 | `LibraryMissing` |
| Android có .so nhưng sai ABI version | `ManagedFallback` | 21 | `AbiMismatch` |
| Native trả 999 dù yêu cầu 7 | `ManagedFallback` | 21 | `CorruptResult` |
| Input -5 | `RejectedInput` | 0 | `NativeRejected` |

**Kết quả fallback dùng được không đồng nghĩa release packaging PASS.** Nếu product specification yêu cầu native plugin trên Android và Windows, bất cứ báo cáo `ManagedFallback/LibraryMissing/AbiMismatch` trong Player **phải chặn publish** hoặc có exception chính thức từ release owner. Trên WebGL, `UnsupportedPlatform` là **kết quả dự kiến** theo thiết kế, không tự báo “thiếu plugin” như một sự cố.

### 12.1. Gắn vào MonoBehaviour mà không spam log

Tạo `OptionalProbeSmoke.cs` để chạy **một lần** trong Scene smoke/test:

~~~csharp
using UnityEngine;

public sealed class OptionalProbeSmoke : MonoBehaviour
{
    private void Start()
    {
        var service = new OptionalProbeService(
            new UnityNativeProbeGateway());

        ProbeOutcome result = service.Measure(7);

        if (result.Source == ProbeSource.RejectedInput ||
            result.Value != 21)
        {
            Debug.LogError(
                "OptionalProbe FAIL: invalid result.");
            return;
        }

        Debug.Log(
            "OptionalProbe source=" + result.Source +
            " reason=" + result.NativeStatus +
            " value=" + result.Value);
    }
}
~~~

`Start` chạy một lần khi component được khởi tạo/enabled trong ngữ cảnh bình thường; **không gọi lại mỗi `Update`** và không tự tạo nhiều service instances trong UI. Log demo **không chứa secret**, chỉ có enum và số mẫu. Nếu muốn gửi telemetry, đặt `releaseId, platform, ABI, plugin ABI version` và reason code một cách hạn chế; không gửi access token, raw native pointers hoặc địa chỉ bộ nhớ nhạy cảm.

**Không dùng log `value=21` làm bằng chứng plugin native hoạt động:** WebGL/Editor cũng có thể in 21 qua managed fallback. Acceptance test phải xác nhận **`Source=Native`** ở target bắt buộc có plugin, **`Source=ManagedFallback` + `UnsupportedPlatform`** ở target cố ý không hỗ trợ, và kiểm errors trên một build thử cố tình thiếu plugin.

## 13. EditMode NUnit: thử mọi nhánh fallback mà không cần plugin

Unit test nên tách **logic quyết định** khỏi **OS loader/native ABI**. Nếu bắt buộc plugin phải vắng mặt ngay trong Editor để test, team sẽ dễ viết test không ổn định vì máy CI nào cũng khác nhau. Với interface `INativeProbeGateway`, ta đưa một fake gateway trả về trạng thái có kiểm soát; EditMode tests chạy được mà không mở DLL hay `.so`.

Tạo `OptionalProbeServiceTests.cs` trong một **EditMode Test Assembly** tham chiếu assembly chứa `OptionalProbeService`:

~~~csharp
using NUnit.Framework;

public sealed class OptionalProbeServiceTests
{
    private sealed class FakeGateway : INativeProbeGateway
    {
        private readonly NativeCall outcome;
        public int Calls { get; private set; }

        public FakeGateway(
            NativeCallStatus status, int nativeValue = 0)
        {
            outcome = new NativeCall(status, nativeValue);
        }

        public NativeCall TryMeasure(int sample)
        {
            Calls++;
            return outcome;
        }
    }

    [Test]
    public void NativeSuccess_UsesNativeResult()
    {
        var fake = new FakeGateway(
            NativeCallStatus.Success, 21);

        ProbeOutcome result =
            new OptionalProbeService(fake).Measure(7);

        Assert.AreEqual(ProbeSource.Native, result.Source);
        Assert.AreEqual(21, result.Value);
        Assert.AreEqual(
            NativeCallStatus.Success, result.NativeStatus);
        Assert.AreEqual(1, fake.Calls);
    }

    [TestCase(NativeCallStatus.UnsupportedPlatform)]
    [TestCase(NativeCallStatus.LibraryMissing)]
    [TestCase(NativeCallStatus.EntryPointMissing)]
    [TestCase(NativeCallStatus.InvalidBinary)]
    [TestCase(NativeCallStatus.AbiMismatch)]
    [TestCase(NativeCallStatus.NativeRejected)]
    public void UnavailableOrRejected_UsesFallbackWithReason(
        NativeCallStatus reason)
    {
        var fake = new FakeGateway(reason);
        ProbeOutcome result =
            new OptionalProbeService(fake).Measure(7);

        Assert.AreEqual(
            ProbeSource.ManagedFallback, result.Source);
        Assert.AreEqual(21, result.Value);
        Assert.AreEqual(reason, result.NativeStatus);
        Assert.AreEqual(1, fake.Calls);
    }

    [Test]
    public void UnexpectedNativeValue_IsNotMarkedAsNativeSuccess()
    {
        var fake = new FakeGateway(
            NativeCallStatus.Success, 999);

        ProbeOutcome result =
            new OptionalProbeService(fake).Measure(7);

        Assert.AreEqual(
            ProbeSource.ManagedFallback, result.Source);
        Assert.AreEqual(21, result.Value);
        Assert.AreEqual(
            NativeCallStatus.CorruptResult,
            result.NativeStatus);
    }

    [TestCase(-1)]
    [TestCase(100001)]
    public void InvalidInput_IsRejectedBeforeCallingPlugin(int sample)
    {
        var fake = new FakeGateway(
            NativeCallStatus.Success, 999);

        ProbeOutcome result =
            new OptionalProbeService(fake).Measure(sample);

        Assert.AreEqual(
            ProbeSource.RejectedInput, result.Source);
        Assert.AreEqual(0, result.Value);
        Assert.AreEqual(0, fake.Calls);
    }

    [Test]
    public void BoundaryValue_RemainsWithinInt32Range()
    {
        var fake = new FakeGateway(
            NativeCallStatus.LibraryMissing);

        ProbeOutcome result =
            new OptionalProbeService(fake).Measure(100000);

        Assert.AreEqual(
            ProbeSource.ManagedFallback, result.Source);
        Assert.AreEqual(300000, result.Value);
    }
}
~~~

**Không được hiểu sai unit tests:** mock giả lập `DllNotFoundException` ở mức **mã trạng thái đã chuyển hóa**, chứ không chứng minh Android loader thực sự ném exception như ta mong đợi. Cần một **negative Player test** tách riêng trong môi trường có kiểm soát, nơi binary bị cố tình bỏ khỏi package thử; tuyệt đối không đưa bản thiếu plugin đó vào production mà không có phê duyệt.

### 13.1. Các trường hợp không dùng lỗi crash làm kiểm thử thường ngày

- **Không** thêm nút “Crash Native Now” vào game ship tới người chơi; mọi fault-injection phải chạy trong test harness được hạn chế và không có user data.
- **Không** tạo `AccessViolationException` giả rồi khẳng định xử lý được SIGSEGV: lỗi native ngoài process state cần crash reporter/dump, không phải NUnit C#.
- **Không** tắt tính năng crash reporter khi test fallback; khi plugin thực sự crash, vẫn cần đủ evidence phục vụ triage.
- **Không** nuốt mọi exception trong `OptionalProbeService`; test phải xác nhận chỉ đúng nhánh được hỗ trợ mới fallback.

## 14. Ma trận smoke/negative tests trên Unity Player

Các test thực tế cần phân biệt **nền tảng không hỗ trợ theo thiết kế** và **nền tảng đáng lẽ có plugin nhưng đóng gói lỗi**.

| Ca | Môi trường | Có native binary hợp lệ? | Kỳ vọng |
| --- | --- | --- | --- |
| **E1** | Unity Editor Windows/macOS | Không bắt buộc. | `ManagedFallback`/`UnsupportedPlatform`, giá trị 21. |
| **W1** | Windows x64 Player release-candidate | `native_probe.dll` đúng PE x64 + dependencies. | `Native`/`Success`, giá trị 21. |
| **W2** | Windows x64 test package **cố tình bỏ DLL** | Không. | `ManagedFallback`/`LibraryMissing` nếu loader trả lỗi tương ứng; CI packaging gate **FAIL** do target này bắt buộc plugin. |
| **W3** | Windows Player với DLL export sai tên | DLL nạp được nhưng thiếu `NP_TryMeasure`. | `ManagedFallback`/`EntryPointMissing` khi lỗi binding được báo; gate FAIL. |
| **A1** | Android ARM64 IL2CPP Player | `arm64-v8a/libnative_probe.so` đúng Build ID + dependencies. | `Native`/`Success`, giá trị 21. |
| **A2** | Android ARM64 test package bỏ `.so` | Không. | `ManagedFallback`/`LibraryMissing` **nếu runtime tiếp tục chạy**; gate FAIL. |
| **A3** | Android có `.so` version ABI 2 thay vì 1 | Có library nhưng sai contract. | `ManagedFallback`/`AbiMismatch`, gate FAIL. |
| **A4** | Android chỉ gói `armeabi-v7a`, Player/thiết bị ARM64-only | Không có ABI thích hợp. | Có thể fail install/load; **không** suy chắc chắn sẽ đến nhánh fallback. |
| **M1** | macOS Player theo design demo | Không được cung cấp. | `ManagedFallback`/`UnsupportedPlatform`, giá trị 21. |
| **L1** | Linux Player theo design demo | Không được cung cấp. | `ManagedFallback`/`UnsupportedPlatform`, giá trị 21. |
| **I1** | iOS Player theo design demo | Không có static/plugin native path. | `ManagedFallback`/`UnsupportedPlatform`, giá trị 21. |
| **B1** | WebGL Player/browser | Không có OS-native binary. | `ManagedFallback`/`UnsupportedPlatform`, giá trị 21. |

**Kỳ vọng phụ thuộc runtime:** một lỗi load plugin ở thời điểm rất sớm hoặc ABI sai nặng có thể làm app dừng trước khi C# nhận `DllNotFoundException`. Không dùng bảng như lời hứa rằng mọi “thiếu thư viện” đều fallback êm. Giữ sự khác nhau giữa test **logic (NUnit)**, test **packaging (artifact inspection)**, test **loader (Player)** và test **crash symbolication (dump/stack)**.

### 14.1. Các test bắt buộc khi tạo native release

1. **Binary audit:** build artifact chứa đúng `.dll`/`.so` và đúng target/ABI; không có duplicate cùng tên khác version.
2. **Version check:** `NP_GetAbiVersion()==1`, export `NP_TryMeasure` có thể tìm được.
3. **Behavior smoke:** `Measure(7)` trả `Source=Native, Value=21` trên Windows/Android yêu cầu plugin.
4. **Negative scenario:** một test package thiếu plugin trả `LibraryMissing` (nếu loader cho phép), đồng thời release gate **đánh dấu FAIL**.
5. **Unsupported scenario:** WebGL/macOS/Linux/iOS theo demo không có native import và chạy fallback đúng; không có link errors hoặc JavaScript bridge giả.
6. **Lifecycle:** thử Scene reload, pause/resume, background/foreground và shutdown; không giữ native handle/callback sau dispose.
7. **Crash evidence rehearsal:** trên build debug riêng có crash reporter/diagnostics, xác nhận khả năng thu native stack và đối chiếu symbols thuộc đúng bản build; không gây crash trên thiết bị người dùng.
8. **Privacy:** scrub crash reports/logs, giới hạn quyền kho symbols và thời gian lưu.

### 14.2. CI không nên coi fallback là “tích hợp plugin PASS”

Ví dụ quy tắc phát hành:

~~~text
if target in {Windows x64, Android arm64-v8a}:
    require native binary present and expected ABI
    require correct plugin/build identity in symbol manifest
    require Player smoke Source == Native and Value == 21
else:
    require no unresolved native imports for unsupported target
    require Player smoke Source == ManagedFallback
    require NativeStatus == UnsupportedPlatform

independently:
    require critical platform logs and crash symbols retained
    require no unresolved release-blocking native crash
~~~

Đây là **pseudocode chính sách**, không phải script CI chạy sẵn. Đường fallback ở Windows/Android chỉ giúp trải nghiệm không bị chặn bởi một phép đo tùy chọn, nhưng **không cho phép ship một SDK native bị đóng gói lỗi mà không có chấp thuận và kế hoạch sửa**.

### 14.3. Những dữ kiện nên log cùng smoke result

| Field | Ví dụ | Lưu ý |
| --- | --- | --- |
| `releaseId` | `forestrunner-1.8.0-rc2` | Đối chiếu với manifest và crash dashboard. |
| `clientVersion` | `1.8.0` | Không đủ để xác định symbols nếu build khác nhau. |
| `platform` | `Android` | Kiểm runtime, không suy từ Editor Build Target. |
| `abi` | `arm64-v8a` | Dùng đúng kiến trúc của binary thực. |
| `pluginAbiVersion` | `1` nếu gọi được native. | Không ghi “1” khi native library không load. |
| `symbolIdentity` | `ELF Build ID/PDB GUID+Age/dSYM UUID` đã lưu nội bộ. | Không cần gửi raw symbol file cho client. |
| `probeSource` | `Native` hoặc `ManagedFallback`. | Tránh chỉ ghi giá trị 21. |
| `nativeFailureCode` | `LibraryMissing`, `AbiMismatch`, v.v. | Không log raw token/pointer memory. |
| `scene/action` | `Arena / launch smoke`. | Không gửi user input chứa PII nếu không cần. |

**Không nhúng địa chỉ nguồn nội bộ, đường dẫn máy build và private debug symbols vào Player** để tiện log. Một identifier không nhạy cảm giúp đội tra đúng bản symbols trên hệ thống có quyền.

## 15. Bài thực hành: một đợt release, ba báo cáo crash và đường fallback

### 15.1. Dữ kiện tình huống

Team **ForestRunner** phát hành bản **1.8.0-rc2** bằng Unity IL2CPP. Các plugin phát hành được team lưu trong kho artifact nội bộ, mỗi target có binary riêng:

| Build | Runtime target | Plugin binary | Identity trong package đã phát |
| --- | --- | --- | --- |
| **A-1** | Android ARM64 | `libnative_probe.so` ELF `arm64-v8a` | Build ID `8f7c2a911d40b036`. |
| **A-2** | Android x86_64 test emulator | `libnative_probe.so` ELF `x86_64` | Build ID `c82d01478ba56d2e`. |
| **W-1** | Windows x64 | `native_probe.dll` PE x64 | PDB GUID `11111111-2222-4333-8444-555555555555`, Age **3**. |
| **I-1** | iOS device ARM64 (plugin được link theo SDK Apple giả định) | Mã native nằm trong `UnityFramework` | UUID `aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee`. |
| **B-1** | WebGL | **Không có native plugin**. | Fallback C# được yêu cầu. |

**Lưu ý bài tập:** iOS `I-1` là **tình huống symbolication giả định của một bản sản phẩm khác có hỗ trợ plugin iOS**. Nó không thay đổi chính sách wrapper ở mục 11, nơi iOS demo cố ý dùng fallback. Không trộn hai build configurations làm một kết quả smoke. Các IDs được tạo cho bài tập; không phải Build ID/GUID/UUID của file đã đọc trên máy.

Kho symbols có các ứng viên:

| Ứng viên | Dạng | Identity/ABI |
| --- | --- | --- |
| **S-A** | `libnative_probe.so.debug` | Android ARM64, Build ID `8f7c2a911d40b036`. |
| **S-B** | `libnative_probe.so.debug` | Android ARM64, Build ID `8f7c2a911d40b037`. |
| **S-C** | Unstripped `libnative_probe.so` | Android x86_64, Build ID `c82d01478ba56d2e`. |
| **S-D** | `native_probe.pdb` | Windows PDB GUID như W-1, Age **2**. |
| **S-E** | `native_probe.pdb` | Windows PDB GUID như W-1, Age **3**. |
| **S-F** | `UnityFramework.dSYM` | iOS device ARM64, UUID `aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee`. |
| **S-G** | `UnityFramework.dSYM` | iOS simulator ARM64, UUID `bbbbbbbb-cccc-4ddd-8eee-ffffffffffff`. |

Ba báo cáo được chuyển đến nhóm vận hành:

| Báo cáo | Nội dung giả định |
| --- | --- |
| **C1** | Android `A-1`: tombstone `SIGSEGV`, frame `#00 pc 0000000000003a18 .../lib/arm64/libnative_probe.so`. |
| **C2** | Windows `W-1`: dump báo `0xC0000005` trong `native_probe.dll`; có `native_probe.pdb` cùng tên từ hai bản khác nhau. |
| **C3** | iOS `I-1`: crash `EXC_BAD_ACCESS` trong `UnityFramework`, device ARM64, loaded base `0x102300000`, faulting address `0x102341234`. |

Ba kết quả smoke khác nhau:

| Ca | Runtime | Native call/expectation |
| --- | --- | --- |
| **P1** | Android ARM64, `NP_GetAbiVersion()==1`, `NP_TryMeasure(7)` trả `status=0, output=21`. | Cần native PASS. |
| **P2** | Windows x64, `native_probe.dll` tồn tại nhưng thiếu dependency `vendorcodec.dll`. | Chức năng demo có thể fallback; release gate cần chặn lỗi đóng gói. |
| **P3** | WebGL, không có plugin OS-native theo thiết kế. | Cần managed fallback PASS. |

### 15.2. Nhiệm vụ

1. Với C1, chọn đúng một symbol ứng viên giữa S-A/S-B/S-C. Giải thích vì sao **cùng tên .so** chưa đủ.
2. Với C2, chọn S-D hay S-E; nêu hai trường của PDB identity cần khớp.
3. Với C3, chọn S-F hay S-G; tính **offset** từ loaded image base và faulting address.
4. Với C1, viết lệnh `llvm-addr2line` minh họa sau khi đã xác nhận Build ID, và giải thích khi nào phải xử lý `load bias/ASLR`.
5. Với C2, nêu hai nguồn dữ liệu cần có ngoài PDB để triage: native crash dump và **binary/version đã chạy thực**.
6. Với P1, cho kết quả `OptionalProbeService.Measure(7)` gồm `Source`, `Value` và `NativeStatus`.
7. Với P2, giải thích vì sao `DllNotFoundException` không chứng minh file `native_probe.dll` bị thiếu; nêu trạng thái fallback có thể nhận và release gate.
8. Với P3, cho kết quả tương tự P1; tại sao WebGL không phải bug đóng gói plugin trong thiết kế hiện tại?
9. Giả sử Android plugin trả `NP_GetAbiVersion()==2`. Hệ có được tiếp tục gọi `NP_TryMeasure` từ wrapper ABI 1 không?
10. Giả sử thay `NP_TryMeasure` bằng một plugin xác nhận **mua hàng**. Có nên fallback bằng cách tự trả “đã mua thành công” không?
11. Nếu ký hiệu của C1 khớp nhưng báo `??:0`, bạn kết luận root cause đã được tìm thấy chưa?
12. Liệt kê các mục trong release manifest giúp điều tra khi sau một hotfix cùng `clientVersion` vẫn có hai binary khác nhau.

### 15.3. Đáp án tự đối chiếu

| Câu hỏi | Lời giải |
| --- | --- |
| **1 — Android C1** | Chọn **S-A**: cùng **ARM64 và Build ID `8f7c2a911d40b036`**. S-B lệch một ký tự Build ID; S-C đúng Build ID của x86_64 A-2, không phải bản A-1. |
| **2 — Windows C2** | Chọn **S-E**: **GUID đúng và Age=3**. S-D cùng GUID nhưng Age=2 nên không phải PDB identity của W-1. |
| **3 — iOS C3** | Chọn **S-F**, khớp device ARM64 và UUID của `UnityFramework`. Offset = `0x102341234 − 0x102300000 = 0x41234`. |
| **4 — Android PC** | Dùng `llvm-addr2line -C -f -i -e <matching ARM64 unstripped ELF> 0x3a18` **chỉ khi** tombstone PC là module-relative theo format report. Nếu là absolute PC thì chuyển theo load base/bias của report. |
| **5 — Windows dump** | Cần **dump**, module/binary thực (hash/version/architecture) và đúng PDB; PDB riêng lẻ không nói thread nào bị lỗi. |
| **6 — Android P1** | `Source=Native`, `Value=21`, `NativeStatus=Success`. |
| **7 — Windows P2** | Loader có thể thất bại do **`vendorcodec.dll`** là dependency; `Source=ManagedFallback`, `Value=21`, `NativeStatus=LibraryMissing` **nếu runtime báo ngoại lệ được catch**. **Release gate FAIL** vì W-1 phải có plugin hợp lệ. |
| **8 — WebGL P3** | `Source=ManagedFallback`, `Value=21`, `NativeStatus=UnsupportedPlatform`. PASS cho đường fallback được thiết kế; không có native Windows DLL/Android .so trong browser. |
| **9 — ABI mismatch** | **Không gọi tiếp** hàm có contract ABI 1; `AbiMismatch` và fallback chỉ khi tính năng thật sự optional. |
| **10 — Payment** | **Không**. Thanh toán/quyền sở hữu server-authoritative phải fail closed hoặc dùng đường xác minh có thẩm quyền, không trả “success” giả. |
| **11 — `??:0`** | Chưa đủ kết luận; kiểm debug info, optimization, đúng loại address và Build ID, rồi tái hiện/kiểm callsite. |
| **12 — Manifest** | `releaseId`, sourceRevision, pluginRevision, Unity/toolchain version, platform/ABI, binary SHA-256, PDB GUID+Age/ELF Build ID/dSYM UUID, symbol artifact ID/hash và distribution channel. |

**Không cộng các ca độc lập thành một sự cố:** C1/C2/C3 là ba reports thuộc module/OS khác nhau; P1/P2/P3 là ba kết quả smoke độc lập. Kết quả fallback P2 **không xóa evidence C2** và không chứng minh lỗi access violation đã được sửa.

### 15.4. Mẫu báo cáo triage có thể điền sau khi chạy

~~~text
Game                 : ForestRunner
ReleaseId            : forestrunner-1.8.0-rc2
Unity / scripting    : <exact Unity version> / IL2CPP
Platform / ABI       : <actual OS + CPU architecture>
Crash class          : <loader error | native crash | managed error>
Faulting module      : <exact binary>
Binary SHA-256       : <computed from packaged artifact>
Symbol identity      : <PDB GUID+Age | ELF Build ID | Mach-O UUID>
Symbol match status  : MATCHED / MISMATCHED / UNKNOWN
Crash PC / offset    : <from report with address type>
Symbolicated frame   : <function/file:line or unavailable>
Confidence           : E0 / E1 / E2 / E3
Reproduction         : <steps, scene, supported device>
Fallback source      : <Native / ManagedFallback / RejectedInput>
Fallback reason      : <NativeCallStatus>
Release gate         : PASS / FAIL / NOT TESTED
Owner                : <native SDK or gameplay engineer>
Next step            : <verified action and test>
~~~

**Không ghi raw full dump hoặc secrets vào báo cáo tóm tắt.** Link tới dữ liệu hạn chế quyền và nêu rõ chưa đo/thử mục nào; thiếu stack hoặc symbol file phải ghi **UNKNOWN**, không bịa kết quả.

## 16. Các lỗi lặp lại khi debug plugin native

| Triệu chứng | Sai lầm thường gặp | Hướng xử lý |
| --- | --- | --- |
| Stack chỉ có hex addresses | Không giữ symbols hoặc crash collector chưa nhận đúng version. | Lấy release manifest, đối chiếu binary identity rồi nạp symbols đúng. |
| PDB “có tên đúng” nhưng không có file:line | PDB không khớp GUID/Age hoặc không có line info. | Kiểm identity, compiler/link flags và matching release. |
| `addr2line` ra `??:0` | Dùng stripped ELF, sai PC-relative/absolute hoặc thiếu DWARF/optimization. | Chọn unstripped/debug file, kiểm Build ID và load bias. |
| Dùng ARMv7 symbols cho Android ARM64 | Chọn theo tên lib thay vì ABI. | Phân kho theo ABI, xác minh ELF Machine và Build ID. |
| Apple dSYM UUID mismatch | Dùng archive build khác hoặc simulator slice. | So Binary Images UUID + platform/architecture. |
| Crash trong `libil2cpp.so` không giải mã được | Chỉ lưu symbols của plugin. | Lưu IL2CPP/Player symbols riêng của đúng Unity build. |
| Windows `DllNotFoundException` dù DLL có mặt | Thiếu DLL phụ thuộc hoặc VC runtime, search path sai. | Dependency inspection trên máy QA sạch, không copy DLL không rõ nguồn. |
| Android `dlopen failed` trên một ABI | AAR/APK thiếu ABI .so hoặc `DT_NEEDED` phụ thuộc. | Kiểm `lib/<abi>` trong artifact thực và NDK/linker logs. |
| `EntryPointNotFoundException` | C++ mangling, export visibility hoặc ABI version khác. | `extern "C"`, `EntryPoint`, symbol table, rebuild đúng SDK. |
| C# catch nhưng app vẫn crash | Native memory violation/abort không biến thành managed exception. | Crash dump, ASan/UBSan debug, fix C++ lifetime/ABI/thread. |
| WebGL build link lỗi | Không loại P/Invoke OS-native khỏi WebGL. | `#if UNITY_WEBGL`/platform guards, dùng fallback hoặc WebGL-compatible implementation. |
| iOS link lỗi dù “runtime fallback” | `__Internal` static symbol thiếu khi link Player. | Không khai báo/gọi native path iOS khi library chưa có; kiểm Xcode linker. |
| Editor pass nhưng Android fail | Editor dùng fallback hoặc máy x64 có DLL khác. | Player smoke yêu cầu Source=Native đúng ARM64 và build artifact. |
| Nhận Value=21 rồi đánh dấu native PASS | Managed fallback cũng trả 21. | Kiểm `ProbeSource` + `NativeStatus`, store/CI packaging gate. |
| Plugin ABI 2 chạy với C# wrapper 1 | Không kiểm `NP_GetAbiVersion`. | Đồng bộ version, fail closed với đường quan trọng. |
| Crash chỉ khi đổi Scene hoặc thoát ứng dụng | Callback/thread vẫn dùng handle đã free. | Xem lifetime, unsubscribe, shutdown order, native thread join. |
| Upload crash dump lên issue công khai | Lộ memory, user data, token hoặc source paths. | Kho hạn chế quyền, redaction, retention và incident workflow. |
| Bản rebuild “cùng commit” được dùng làm symbols | Linker output khác release thật. | Giữ immutable artifact đúng checksum/Build ID/GUID/UUID. |
| Có symbols nhưng không tái hiện được lỗi | Coi frame tên hàm là root cause. | Kết hợp debugger, controlled repro, instrumentation và code review. |

### 16.1. Chẩn đoán theo thứ tự có lợi nhất

1. **Xác định loại lỗi:** build/link, loader/binding, managed exception hay native crash.
2. **Khóa release identity:** đúng phiên bản Player, plugin, ABI và artifact checksum.
3. **Nếu loader:** kiểm plugin files, dependencies, symbols export và API signature; **chưa cần stack symbolication**.
4. **Nếu crash native:** lấy dump/tombstone/crash report, kiểm module identity và nạp symbols đúng.
5. **Đọc stack có ngữ cảnh:** thread, callers, callback, data lifetime và boundary C#/C ABI.
6. **Tái hiện:** ưu tiên device/build cấu hình gần release, dụng cụ debug/ASan nếu có thể.
7. **Kiểm fallback:** chỉ với tính năng tùy chọn, log source+reason và release gate phân biệt target supported/unsupported.
8. **Sửa và regression:** rebuild symbols của bản hotfix, chạy unit/Player smoke, không reuse symbols của RC cũ.

## 17. Checklist trước khi đánh dấu bài thử PASS

- **Biết rõ loại lỗi:** managed exception, OS loader, ABI mismatch, native crash hoặc linker; không dùng một phương pháp debug cho tất cả.
- **Có đúng binary:** từ artifact phát hành, kèm target, CPU ABI, build revision và SHA-256.
- **Symbols khớp:** Windows PDB **GUID+Age**, Android/Linux **ELF Build ID** (hoặc debuglink phù hợp), Apple **Mach-O/dSYM UUID + architecture**.
- **Không trộn IL2CPP và plugin symbols:** mỗi module/frame cần đúng bộ symbol thuộc chính nó.
- **Địa chỉ đúng format:** phân biệt absolute PC, module-relative PC, image base/load bias và compiler optimization.
- **Có crash evidence:** dump/tombstone/Xcode crash report trong kho riêng, được redaction/giới hạn quyền.
- **C ABI rõ:** exported names, calling convention, fixed-width types, buffer lifetime, ABI version và native status codes.
- **Platform guards chính xác:** chỉ compile P/Invoke khi Player target có binary được thiết kế, không để WebGL/iOS không hỗ trợ đụng OS-native linkage.
- **Loader fallback có chủ đích:** catch những lỗi nạp/bind có thể dự liệu, không giả vờ bắt được SIGSEGV.
- **Fallback không biến thành lỗ hổng:** chỉ cho optional feature; không dùng để xác nhận purchase, token, anti-cheat hoặc quyền server.
- **NUnit kiểm logic:** injection fake gateway cho success/missing/unsupported/ABI mismatch/corrupt output và input boundary.
- **Player kiểm native thực:** Windows/Android phải trả `Source=Native`; WebGL/macOS/Linux/iOS theo demo trả `UnsupportedPlatform`.
- **Release gate chặt:** supported platform bị fallback do thiếu plugin là **FAIL**, dù phép toán vẫn trả 21.
- **Có rehearsal symbolication:** lấy một báo cáo debug hợp lệ, đối chiếu symbols đúng bản dựng, nêu mức evidence E0–E3.
- **Có runbook sau hotfix:** lưu symbols mới, không thay bản cũ trong symbol server, kiểm kết quả trên Player đích.

## Ghi nhớ

**Muốn hiểu native crash, phải có đúng tệp ký hiệu của chính binary đã chạy — không chỉ cùng tên file hoặc cùng số version.** Với plugin C++ trong Unity, hãy kiểm **Windows PDB GUID+Age, Android/Linux ELF Build ID, Apple dSYM UUID và CPU architecture**, đồng thời giữ **IL2CPP/Player symbols riêng** cho các frame thuộc Unity. Phân loại **loader/binding failure** trước khi tìm stack; chỉ khi có crash dump/tombstone và symbol identity khớp mới xem địa chỉ được giải mã là bằng chứng kỹ thuật đáng tin. Với nền tảng **không hỗ trợ native plugin**, hãy loại P/Invoke bằng điều kiện biên dịch và chạy **fallback tùy chọn có báo nguồn/lý do**; với target bắt buộc có plugin, fallback vì thiếu DLL/.so **vẫn là release failure**. `try/catch` không cứu được native memory crash: phải sửa C++/ABI/lifetime, kiểm NUnit và thử lại trên **Unity Player thực**.
