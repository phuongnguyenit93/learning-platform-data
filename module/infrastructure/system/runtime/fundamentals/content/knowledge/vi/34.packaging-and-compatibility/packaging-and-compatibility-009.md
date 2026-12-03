# Bản phát hành có thông tin gỡ lỗi và khả năng đối chiếu đúng tạo tác

## Mục tiêu học tập

Trong chương **Đóng gói và tương thích** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Hiểu vì sao bản phát hành production vẫn cần thông tin gỡ lỗi.
2. Phân biệt executable, package, debug information và symbol file.
3. Hiểu build ID, UUID, GUID và các định danh dùng để ghép binary với symbol tương ứng.
4. Giải thích vì sao symbol phải khớp với đúng binary đã chạy khi sự cố xảy ra.
5. Hiểu cách symbolication biến địa chỉ trong crash dump thành module, hàm, file và dòng nguồn.
6. Nhận biết ảnh hưởng của optimization, stripping, LTO, inlining và source path tới khả năng gỡ lỗi.
7. Thiết kế quy trình build, lưu trữ và phát hành để giữ lại đúng binary cùng debug artifacts.
8. Sử dụng checksum, signature, provenance và retention policy để bảo đảm khả năng truy xuất tạo tác.
9. Nhận biết rủi ro bảo mật và riêng tư khi phát hành hoặc lưu debug information.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Tạo tác có thể là executable, shared library, plugin, package, firmware, container image hoặc thành phần triển khai khác. Định dạng debug và định danh phụ thuộc object format, compiler, linker, hệ điều hành và kiến trúc.

## 1. Vì sao bản phát hành cần thông tin gỡ lỗi?

Một chương trình production thường được tối ưu, đóng gói và triển khai trên máy không có source code hoặc công cụ phát triển. Khi process crash, phát sinh exception, access violation hoặc lỗi hiệu năng, dữ liệu thu được ban đầu có thể chỉ là:

- Địa chỉ instruction pointer tại thời điểm lỗi.
- Call stack hoặc các địa chỉ return.
- Tên module và địa chỉ tương đối bên trong module.
- Register, thread state và một phần memory snapshot.
- Mã lỗi, signal hoặc exception code.
- Thông tin phiên bản và môi trường triển khai.

Các địa chỉ này chưa đủ để người điều tra biết chính xác hàm, dòng nguồn hoặc biểu thức nào liên quan. **Debug information** và symbol tương ứng giúp ánh xạ địa chỉ máy về thông tin dễ hiểu hơn.

Thông tin gỡ lỗi còn hữu ích cho:

- Xác định hàm và module trong crash report.
- Dựng call stack và inline frame.
- Xem tên biến, kiểu dữ liệu hoặc phạm vi mã nếu compiler còn giữ metadata.
- Phân tích core dump hoặc minidump sau khi process đã kết thúc.
- Đối chiếu địa chỉ trong profiler với source.
- Điều tra lỗi chỉ xuất hiện ở bản release đã tối ưu.

Debug information không chỉ dành cho build debug. Có thể phát hành một binary đã tối ưu cho production nhưng lưu debug symbols riêng trong kho nội bộ.

## 2. Phân biệt binary, package và debug artifact

Các thành phần trong một lần phát hành có vai trò khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| **Executable/binary** | Mã máy hoặc nội dung có thể được loader/runtime nạp và thực thi |
| **Shared library/module** | Thành phần mã được nạp cùng process hoặc theo yêu cầu |
| **Package/release bundle** | Tập hợp binary, cấu hình, metadata và dependency được phân phối |
| **Debug information** | Metadata ánh xạ địa chỉ máy tới source, hàm, kiểu và thông tin gỡ lỗi khác |
| **Symbol file** | File chứa debug information hoặc symbol được tách khỏi binary |
| **Crash dump** | Snapshot hoặc bản ghi trạng thái process/thread khi có sự cố |
| **Manifest/provenance** | Metadata mô tả nguồn gốc, cấu hình build và quan hệ giữa các artifact |

Một package phát hành có thể không chứa symbol file. Tuy nhiên, quy trình build phải lưu giữ symbol file tương ứng ở một nơi có thể truy xuất khi cần.

Không nhầm debug artifact với source archive. Debug information có thể chứa tên file, đường dẫn, line table, kiểu và symbol, nhưng không nhất thiết chứa toàn bộ nội dung source.

## 3. Debug build và release build có debug information

Hai khái niệm này khác nhau:

- **Debug build:** thường ưu tiên khả năng phát triển và chẩn đoán; có thể tắt một số tối ưu hóa, giữ assertion hoặc bật runtime checks.
- **Release build có debug information:** vẫn dùng cấu hình tối ưu và điều kiện gần production, nhưng compiler/linker tạo thêm metadata cần thiết cho symbolication và debugging.

Một bản release có thể:

- Bật optimization.
- Bật LTO hoặc PGO.
- Loại bỏ symbol không cần công bố khỏi binary phân phối.
- Tách debug information thành file riêng.
- Giữ build ID hoặc định danh debug phù hợp.
- Lưu source revision, toolchain và build configuration trong manifest.

Điểm quan trọng là debug information phải mô tả **chính binary được phát hành**. Không thể lấy symbol từ một build debug khác chỉ vì hai build dùng cùng source revision.

## 4. Vì sao cùng source vẫn có thể tạo binary khác nhau?

Một commit source giống nhau không bảo đảm tạo ra binary giống nhau. Kết quả build còn phụ thuộc:

- Phiên bản compiler, assembler và linker.
- Compiler flags và optimization level.
- Target architecture, ABI và feature CPU.
- Dependency và phiên bản thư viện.
- Generated source, schema hoặc resource.
- Link order và lựa chọn module.
- Build environment, path, timestamp hoặc biến môi trường.
- LTO/PGO profile và dữ liệu profile.
- Signing, post-processing, stripping và packaging.

Chỉ một thay đổi trong các yếu tố này cũng có thể làm địa chỉ hàm, bố trí section hoặc mã máy thay đổi.

Vì vậy, nhãn phiên bản như 2.4.1 hoặc commit hash không đủ để chứng minh một symbol file khớp với binary cụ thể. Cần định danh artifact ở mức định dạng và lưu đúng cặp binary/debug.

## 5. Build ID và artifact identity

**Build ID** là một định danh được gắn với binary hoặc module trong một số định dạng/toolchain. Công cụ có thể dùng nó để tìm debug information tương ứng.

Một build ID hữu ích để:

- Ghép binary đã triển khai với debug file trong symbol store.
- Xác định module xuất hiện trong crash dump.
- Tránh dùng nhầm symbol từ build khác.
- Tra cứu artifact trong hệ thống lưu trữ.

Build ID không nhất thiết là checksum mật mã của toàn bộ file. Cách tạo, độ dài và semantics phụ thuộc toolchain. Không dùng build ID thay cho checksum hoặc chữ ký khi cần xác minh integrity/authenticity.

### Ba loại định danh thường gặp

| Định dạng/hệ sinh thái | Định danh thường dùng | Cách ghép khái quát |
| --- | --- | --- |
| **ELF** | GNU build ID hoặc định danh tương ứng của toolchain | Debug file được tra cứu theo build ID của ELF module |
| **PE/COFF trên Windows** | CodeView PDB signature gồm GUID và Age | PE debug directory chứa thông tin để tìm PDB có GUID/Age tương ứng |
| **Mach-O trên hệ sinh thái Apple** | UUID của Mach-O image | UUID của từng architecture slice được đối chiếu với UUID trong dSYM |

Các tên và quy tắc trên là ví dụ theo định dạng phổ biến. Hệ thống khác có thể dùng identifier hoặc metadata riêng.

## 6. Debug information được lưu ở đâu?

Debug information có thể được:

1. Nhúng trong executable hoặc object file.
2. Tách thành file riêng.
3. Chia thành nhiều phần, trong đó một phần nằm trong binary và phần còn lại nằm trong debug artifact.
4. Lưu ở symbol server hoặc artifact store nội bộ.

### Embedded debug information

Khi debug information nằm trong binary, việc lưu trữ và ghép cặp đơn giản hơn vì metadata đi cùng file. Đổi lại, binary có thể lớn hơn và lộ thêm thông tin về cấu trúc nội bộ hoặc source path.

### Separate debug information

Với cách tách riêng:

- Binary phát hành có thể nhỏ hơn.
- Debug file có thể được giới hạn quyền truy cập.
- Symbol store có thể lưu nhiều phiên bản để điều tra sự cố cũ.
- Công cụ symbolication cần định danh để tìm đúng file.

Tách file không có nghĩa được phép ghép tùy ý. Debug file vẫn phải tương ứng chính xác với binary sau các bước link, strip, sign hoặc post-process theo quy tắc nền tảng.

## 7. Ví dụ theo ELF, PE/COFF và Mach-O

### ELF

Trong hệ sinh thái ELF, debug information thường được biểu diễn bằng DWARF. Toolchain có thể giữ debug sections trong file hoặc tạo separate debug file. ELF binary có thể chứa GNU build ID để hỗ trợ tra cứu.

Một quy trình phổ biến có thể:

1. Build executable/shared object có DWARF và build ID.
2. Tạo bản debug riêng từ đúng output.
3. Strip debug sections khỏi bản phân phối theo quy trình toolchain.
4. Giữ liên kết giữa binary đã strip và debug file, ví dụ qua build ID hoặc debug link metadata.
5. Lưu cả hai artifact cùng manifest.

Tên section, cách tách và lệnh cụ thể phụ thuộc toolchain; cần xác minh sau post-processing rằng identifier vẫn khớp.

### PE/COFF và PDB

Trên Windows, compiler/linker có thể tạo PDB chứa symbol và debug information. PE image có debug directory với CodeView metadata dùng để tìm PDB tương ứng.

PDB matching thường dựa trên GUID và Age, không chỉ dựa vào tên file hoặc đường dẫn PDB. Hai file PDB cùng tên nhưng khác GUID/Age không thể thay thế nhau.

### Mach-O và dSYM

Trên hệ sinh thái Apple, debug information có thể được đóng gói trong dSYM bundle. UUID trong Mach-O image cần khớp UUID của architecture slice tương ứng trong dSYM.

Với universal/fat binary, mỗi architecture slice có thể có UUID riêng. Phải kiểm tra đúng slice mà process đã chạy.

## 8. Strip symbol và giữ khả năng điều tra

Stripping là quá trình loại bỏ một số symbol hoặc debug information khỏi binary. Mục đích thường là:

- Giảm kích thước file phân phối.
- Giảm thông tin nội bộ lộ ra ngoài.
- Chỉ giữ symbol cần thiết cho dynamic linking hoặc runtime.

Không nên strip bản duy nhất rồi xóa debug artifact. Quy trình release cần tạo và lưu bản debug trước hoặc trong quá trình strip theo hướng dẫn toolchain.

### Strip không đồng nghĩa xóa mọi symbol

Một binary có thể đã strip debug information nhưng vẫn còn dynamic symbols hoặc metadata cần cho loader. Ngược lại, một số symbol nội bộ có thể bị loại bỏ hoàn toàn.

Do đó, cần phân biệt:

- Debug symbols phục vụ debugger/symbolizer.
- Dynamic/exported symbols phục vụ linker/loader hoặc API công bố.
- Symbol names được giữ lại có chủ đích cho runtime hoặc plugin.

Đừng giả định một tùy chọn strip có semantics giống nhau trên mọi object format.

## 9. Quy tắc quan trọng: symbol phải khớp đúng binary

Đây là điều kiện cốt lõi của bài học.

Một symbol file chỉ có ích khi nó mô tả đúng mã máy đã tạo ra crash hoặc profile. Nếu dùng symbol từ build khác, địa chỉ có thể được ánh xạ sang:

- Một hàm khác.
- Một dòng source không liên quan.
- Một inline frame không tồn tại trong binary.
- Tên biến hoặc kiểu không đúng.
- Call stack có vẻ hợp lý nhưng sai nguyên nhân.

Lỗi nguy hiểm là symbol mismatch không phải lúc nào cũng gây thông báo lỗi rõ ràng. Một số công cụ có thể hiển thị kết quả sai hoặc chỉ giải mã được một phần.

### Không ghép chỉ bằng version hoặc tên file

Các điều kiện sau chưa đủ:

- Cùng version hiển thị.
- Cùng commit hash.
- Cùng tên executable.
- Cùng tên PDB hoặc dSYM.
- Cùng compiler major version.
- Cùng kiến trúc CPU.

Hãy dùng identifier theo định dạng, xác minh checksum và lấy artifact từ release record đã lưu.

### Binary sau deploy mới là binary cần symbol

Nếu pipeline thực hiện strip, patch, sign, compression, bundling hoặc post-processing, hãy xác định identifier ở đúng giai đoạn mà công cụ symbolication sẽ đối chiếu. Không chỉ lưu symbol cho intermediate object hoặc executable trước bước thay đổi cuối cùng.

Một số bước ký số không thay đổi phần code/debug identity theo cách làm mất match; một số bước post-process có thể làm thay đổi artifact. Cần xác minh thực tế sau từng bước thay vì giả định.

## 10. Symbolication là gì?

**Symbolication** là quá trình chuyển địa chỉ hoặc offset trong crash report/profiler thành thông tin có ý nghĩa như module, symbol, hàm, source file và dòng nguồn.

Quy trình khái quát:

~~~mermaid
flowchart TD
    A["Crash dump / stack addresses"] --> B["Xác định module và module identity"]
    B --> C["Tìm đúng binary và debug symbols"]
    C --> D["Kiểm tra build ID / UUID / GUID-Age"]
    D --> E["Ánh xạ address thành symbol và source location"]
    E --> F["Call stack / inline frames / source lines"]
~~~

Địa chỉ trong dump có thể là virtual address đã load hoặc module-relative address. Công cụ cần thông tin load address, module mapping và relocation để tính đúng offset trước khi tra symbol.

### Symbolication không phải tái tạo toàn bộ source execution

Debug information có thể giúp khôi phục hàm và dòng nguồn, nhưng tối ưu hóa có thể:

- Gộp hoặc loại bỏ biến.
- Inline hàm.
- Reorder instruction.
- Gộp nhiều dòng source vào cùng vùng code.
- Loại bỏ call frame vật lý.
- Tạo code version động trong JIT.

Kết quả symbolication là cách giải thích tốt nhất dựa trên binary và metadata còn có, không phải lúc nào cũng là bản ghi hoàn hảo từng bước source đã chạy.

## 11. Crash dump cần những gì?

Một crash dump hữu ích thường cần kết hợp:

- Dump hoặc minidump từ process.
- Module list tại thời điểm sự cố.
- Load address/base address của từng module.
- Architecture và process bitness.
- Binary chính xác đã được nạp.
- Debug symbols tương ứng.
- Runtime/OS version và thông tin lỗi.
- Build/release metadata.

Nếu chỉ lưu dump mà không lưu module identity hoặc không giữ artifact, việc điều tra sau nhiều tháng có thể rất khó.

### Module được nạp động

Một process có thể nạp plugin hoặc shared library theo yêu cầu. Crash dump cần nhận diện mọi module liên quan, không chỉ executable chính.

Một số module có thể đã unload trước thời điểm dump; một số module được nạp từ đường dẫn tạm hoặc cache. Hệ thống crash reporting nên lưu module identity và thông tin cần thiết khi module được load.

## 12. Debug information trong build đã tối ưu

Release build có optimization vẫn có thể giữ debug information. Tuy nhiên, nội dung debug không thể đảo ngược mọi biến đổi tối ưu.

Ví dụ:

- Biến source có thể được giữ trong register, bị constant-fold hoặc bị loại bỏ.
- Một hàm có thể được inline vào caller.
- Một dòng source có thể không có instruction tương ứng.
- Nhiều biến có thể dùng chung một register ở các khoảng thời gian khác nhau.
- Tail-call optimization có thể loại physical frame của caller.
- LTO có thể đổi ranh giới module và bố trí hàm.

Debugger có thể báo biến không khả dụng hoặc stack trace hiển thị inline frame. Đây không nhất thiết là lỗi của debug file; đó có thể là kết quả của tối ưu hóa.

### Vì sao không nên thay release bằng debug build để điều tra?

Một bug có thể chỉ xuất hiện khi:

- Optimization được bật.
- Timing hoặc scheduling thay đổi.
- Memory layout khác.
- Assertion hoặc runtime check bị loại.
- LTO/PGO thay đổi code path.
- Race condition phụ thuộc timing.

Debug build khác release binary và có thể không tái hiện lỗi. Cần giữ symbol cho chính release artifact để điều tra đúng môi trường đã gặp sự cố.

## 13. Inline frame và stack trace

Khi compiler inline một hàm, có thể không còn physical call frame riêng cho hàm đó. Debug information có thể lưu inline call-site metadata để symbolizer hoặc debugger dựng logical frame.

Nếu thiếu metadata, stack trace có thể chỉ hiển thị caller chứa code đã inline. Nếu symbol không khớp binary, inline frame có thể bị gán sai.

Vì vậy, khi kiểm tra crash:

- Xác minh binary/debug match trước.
- Dùng symbolizer có hỗ trợ inline frames.
- Kiểm tra optimization flags và compiler version.
- Phân biệt physical frame với logical inline frame.
- Không kết luận hàm không chạy chỉ vì nó không xuất hiện trong physical stack.

## 14. Source path và source revision

Debug information có thể lưu đường dẫn source tại thời điểm build. Trên máy build, đường dẫn có thể là:

~~~text
/build/agent-17/work/project/src/parser.c
~~~

Máy điều tra có thể không có đường dẫn đó. Source path remapping hoặc source server có thể giúp công cụ tìm đúng source revision.

Để đối chiếu source:

- Lưu commit/revision chính xác.
- Lưu trạng thái working tree và generated sources nếu có.
- Lưu submodule/dependency revision.
- Lưu source archive hoặc tham chiếu bất biến tới source.
- Cấu hình source path mapping nhất quán.
- Không thay source hiện tại vào vị trí source cũ nếu nội dung đã thay đổi.

Chỉ có đúng symbol mà không có đúng source revision vẫn có thể gây hiểu nhầm khi xem dòng code.

## 15. Reproducible build và build provenance

**Reproducible build** là khả năng tạo lại artifact giống hệt hoặc tương đương theo tiêu chí đã định từ cùng đầu vào và môi trường được kiểm soát.

Nó hỗ trợ:

- Xác minh binary có thực sự được tạo từ source và toolchain đã công bố.
- Điều tra khác biệt giữa hai lần build.
- Tăng độ tin cậy của release pipeline.
- Khôi phục artifact khi kho lưu trữ gặp sự cố.

Tuy nhiên, reproducible build không thay thế việc lưu artifact thực tế đã phát hành. Nếu có binary và symbol đúng trong immutable artifact store, có thể symbolicate mà không cần build lại.

### Provenance nên ghi gì?

- Source repository và revision.
- Build pipeline/run ID.
- Compiler, linker và toolchain version.
- Target architecture và ABI.
- Build flags và optimization profile.
- Dependency versions hoặc lockfile.
- Generated source/resource identity.
- Artifact hashes và build IDs.
- Signing identity và thời điểm phát hành.
- Quan hệ giữa package, executable, modules và debug files.

Provenance giúp giải thích artifact đến từ đâu; checksum xác minh nội dung; signature giúp xác minh nguồn phát hành. Ba chức năng liên quan nhưng không thay thế nhau.

## 16. Manifest cho release artifacts

Một release manifest có thể mô tả các artifact và quan hệ giữa chúng:

~~~yaml
release:
  name: example-service
  version: 4.2.0
  source_revision: 8f2a...
  build_run: ci-18452
  target: linux-x86_64
artifacts:
  - role: executable
    path: bin/example-service
    sha256: ...
    build_id: ...
  - role: debug_symbols
    path: symbols/example-service.debug
    matches:
      build_id: ...
  - role: shared_library
    path: lib/libexample.so
    sha256: ...
    build_id: ...
  - role: debug_symbols
    path: symbols/libexample.so.debug
    matches:
      build_id: ...
~~~

Đây là ví dụ minh họa, không phải schema chuẩn bắt buộc. Manifest thực tế cần định nghĩa rõ field, encoding, cách xác thực và phiên bản schema.

Với PDB hoặc dSYM, trường định danh sẽ tương ứng GUID/Age hoặc UUID theo từng architecture slice thay vì build ID của ELF.

## 17. Symbol store và retention

Symbol store là nơi lưu debug artifacts để debugger, crash processor hoặc operator tra cứu khi cần.

Một symbol store tốt nên:

- Lưu artifact bất biến theo identity.
- Hỗ trợ lookup tự động theo build ID, UUID hoặc GUID/Age.
- Lưu nhiều release và architecture.
- Có checksum và metadata xác minh.
- Có quyền truy cập hạn chế.
- Có retention policy phù hợp với tuổi thọ sản phẩm.
- Có backup và khả năng khôi phục.
- Không ghi đè symbol cũ bằng file mới cùng tên.

### Vì sao cần giữ lâu?

Crash có thể chỉ được báo sau nhiều ngày hoặc nhiều tháng. Một khách hàng có thể tiếp tục chạy phiên bản cũ trong thời gian dài. Nếu symbol file bị xóa ngay sau release kế tiếp, nhóm vận hành có thể không còn khả năng giải mã dump của phiên bản đó.

Retention nên dựa trên:

- Thời gian hỗ trợ mỗi release.
- Thời gian thiết bị/process có thể tiếp tục chạy phiên bản cũ.
- Yêu cầu pháp lý hoặc hợp đồng.
- Chi phí lưu trữ.
- Mức độ nhạy cảm của debug information.

Không xóa binary/debug artifacts của release còn được hỗ trợ chỉ vì package mới đã được phát hành.

## 18. Access control và bảo vệ debug artifacts

Debug information có thể tiết lộ:

- Tên hàm và cấu trúc module.
- Tên biến và kiểu dữ liệu.
- Source path nội bộ.
- Tên project, build directory hoặc username của build agent.
- Chi tiết layout và symbol của implementation.

Một số debug format có thể tham chiếu source nhưng không chứa source text. Một số pipeline có thể embed source hoặc dữ liệu bổ sung; cần kiểm tra cấu hình thực tế.

Biện pháp:

- Chỉ cấp quyền symbol store cho nhóm cần điều tra.
- Không đưa symbol nhạy cảm vào public package nếu không cần.
- Remap đường dẫn build để tránh lộ thông tin máy nội bộ.
- Không lưu secret trong source, debug metadata hoặc build arguments.
- Mã hóa artifact khi lưu/truyền nếu chính sách yêu cầu.
- Audit việc tải và chia sẻ debug files.

Debug symbols có thể làm việc reverse engineering dễ hơn, nhưng việc strip symbols không phải biện pháp bảo vệ bí mật. Secret không được đặt trong binary ngay từ đầu.

## 19. Release pipeline giữ đúng cặp binary và symbol

Một pipeline tổng quát:

~~~mermaid
flowchart TD
    A["Source revision + dependencies"] --> B["Build release binary with debug info"]
    B --> C["Generate build identity and debug artifacts"]
    C --> D["Strip / package / sign as required"]
    D --> E["Verify final binary identity"]
    E --> F["Verify symbol match"]
    F --> G["Create manifest and checksums"]
    G --> H["Publish package"]
    G --> I["Store immutable binary and symbols"]
    H --> J["Deploy"]
~~~

Các bước cần được thực hiện trong cùng một release transaction hoặc có metadata liên kết không thể nhầm lẫn:

1. Chọn source revision và dependency cố định.
2. Build binary theo cấu hình production.
3. Sinh debug information và identifier.
4. Tách symbol nếu cần.
5. Strip hoặc post-process binary theo policy.
6. Tính checksum và xác minh identifier của binary cuối.
7. Kiểm tra symbol file khớp binary cuối.
8. Tạo manifest/provenance.
9. Lưu binary và symbols vào artifact store bất biến.
10. Publish/deploy đúng package đã xác minh.

Không build lại một binary “giống hệt” để deploy sau khi đã lưu symbols, trừ khi pipeline xác minh artifact mới có identity và checksum đúng theo hợp đồng. Tốt nhất là deploy chính artifact đã được kiểm tra.

## 20. Kiểm tra match trước khi phát hành

Trước khi publish, cần xác minh:

- Binary và symbol cùng target architecture.
- Build ID, UUID hoặc GUID/Age khớp.
- Symbol file không bị ghi đè bởi build khác.
- Binary sau strip/sign/post-process vẫn có identifier cần thiết.
- Mọi shared library/plugin liên quan đều có debug artifact.
- Manifest chứa checksum và đường dẫn bất biến.
- Symbolication thử nghiệm có thể resolve một địa chỉ hoặc stack mẫu.
- Source revision và source mapping có thể truy xuất.

Tên file giống nhau không phải kiểm tra match. Cũng không nên chỉ kiểm tra một executable chính rồi bỏ qua các module được nạp động.

## 21. Kiểm tra symbol trong thực tế

Toolchain thường cung cấp công cụ để đọc identifier và debug metadata:

| Công cụ | Ví dụ mục đích |
| --- | --- |
| **readelf / objdump** | Xem ELF notes, sections, symbols và debug link |
| **llvm-dwarfdump** | Kiểm tra DWARF metadata |
| **nm** | Liệt kê symbol theo khả năng của object format |
| **dumpbin** | Kiểm tra PE/DLL và thông tin debug/export |
| **llvm-pdbutil** | Kiểm tra PDB metadata |
| **dsymutil / dwarfdump** | Tạo hoặc kiểm tra dSYM/DWARF trên hệ sinh thái Apple |
| **symbolizer/debugger** | Chuyển địa chỉ thành symbol/source location |

Ví dụ lệnh chỉ mang tính minh họa:

~~~sh
readelf -n ./example-service
readelf --debug-dump=info ./example-service.debug
objdump -h ./example-service
llvm-dwarfdump --uuid ./Example.app.dSYM
dumpbin /headers example.exe
~~~

Không phải công cụ nào cũng có trên mọi hệ điều hành. Hãy dùng tool tương ứng với định dạng binary và kiểm tra output thay vì suy luận từ tên file.

## 22. Điều tra crash từ production

Một quy trình điều tra thực tế:

1. Thu thập crash dump, timestamp, host/process identity và release version.
2. Lấy module list cùng load address và architecture từ dump.
3. Xác định build ID/UUID/GUID-Age của từng module.
4. Tra cứu binary và debug artifacts theo identifier.
5. Xác minh checksum và provenance.
6. Symbolicate stack và inline frames.
7. Lấy đúng source revision và generated sources nếu cần.
8. Đối chiếu log, trace, configuration và dependency versions.
9. Ghi lại kết luận cùng artifact identity để có thể tái kiểm tra.

Nếu không tìm thấy symbol:

- Kiểm tra module có bị thiếu trong symbol store không.
- Kiểm tra đúng architecture slice chưa.
- Kiểm tra identifier có khớp không.
- Kiểm tra dump có load address hoặc module metadata đủ không.
- Kiểm tra binary đã qua bước post-process khác không.
- Kiểm tra debug file có bị strip hoặc hỏng không.

Không nên chọn symbol gần giống theo version rồi diễn giải stack trace như kết quả chắc chắn.

## 23. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Symbolizer không tìm thấy symbol | Thiếu debug artifact hoặc lookup key sai | Kiểm tra build ID/UUID/GUID-Age và symbol store |
| Tên hàm hiển thị sai | Dùng symbol từ binary khác | Đối chiếu identifier và checksum |
| Stack trace chỉ có địa chỉ | Thiếu module mapping, symbol hoặc load address | Thu thập dump đầy đủ và module metadata |
| Một số frame không có tên | Symbol bị strip hoặc module không có debug info | Kiểm tra từng module và chính sách strip |
| Dòng source không khớp | Source revision/path mapping sai | Dùng đúng revision và source mapping |
| Inline frame biến mất | Thiếu inline metadata hoặc tool không hỗ trợ | Kiểm tra debug format và symbolizer |
| Release crash không tái hiện ở debug build | Optimization/timing/layout khác | Dùng symbol của chính release binary |
| PDB không được tìm thấy dù cùng tên | GUID/Age không khớp | Lấy PDB đúng theo PE debug metadata |
| dSYM không symbolicate đúng | UUID hoặc architecture slice khác | Đối chiếu UUID theo slice |
| Artifact không thể tái xác minh | Không lưu checksum/provenance | Bổ sung manifest và immutable artifact storage |
| Crash cũ không điều tra được | Symbol bị xóa quá sớm | Điều chỉnh retention theo support lifecycle |
| Thông tin nội bộ bị lộ | Public package chứa debug metadata không cần thiết | Tách symbol, giới hạn quyền và remap source paths |

## 24. Ví dụ thực tế

### Ví dụ A — ELF executable đã strip

Một service Linux được build với DWARF và build ID. Pipeline tách debug file, strip bản executable để phân phối và lưu cả hai theo build ID. Khi service crash, dump chứa build ID của module. Crash processor tìm debug file cùng ID rồi symbolicate stack.

Nếu pipeline build lại executable sau khi tách symbols thay vì dùng đúng artifact đã kiểm tra, binary mới có thể không còn khớp debug file.

### Ví dụ B — Windows PDB cùng tên nhưng khác build

Hai lần build đều tạo file có tên example.pdb. PDB của build thứ hai được copy vào thư mục của build thứ nhất. Tên file giống nhau nhưng GUID/Age khác; debugger không thể dùng PDB đó như symbol tương ứng.

Kho symbol cần lưu theo identity, không ghi đè theo tên.

### Ví dụ C — dSYM cho universal binary

Ứng dụng có cả hai architecture slice. Một crash report thuộc slice ARM64, nhưng nhóm điều tra chỉ lưu dSYM của slice khác hoặc dSYM từ build trước. Symbolication không thể đối chiếu đúng UUID. Cần lưu và kiểm tra dSYM tương ứng cho từng slice của artifact phát hành.

### Ví dụ D — Lỗi chỉ xuất hiện ở release

Một lỗi race không xuất hiện trong debug build vì timing và layout khác. Release build đã bật optimization và inline một số hàm. Nhóm điều tra lấy crash dump cùng debug symbols đúng release, từ đó thấy logical inline frame và call path liên quan.

### Ví dụ E — Source path trỏ tới máy build cũ

Symbol file chỉ tới đường dẫn source trên build agent đã bị xóa. Nhóm điều tra có binary và symbols nhưng không có source tương ứng. Lưu source revision bất biến và cấu hình source mapping giúp debugger mở đúng source.

## 25. Nguyên tắc thực hành

1. **Giữ debug information cho release:** dùng cấu hình tối ưu production nhưng tạo metadata đủ để điều tra.
2. **Ghép theo identity:** dùng build ID, UUID hoặc GUID/Age theo định dạng; không dựa vào tên/version.
3. **Lưu đúng binary đã phát hành:** giữ artifact cuối cùng sau strip, sign và post-processing.
4. **Lưu symbols bất biến:** không ghi đè artifact cũ cùng tên.
5. **Kiểm tra mọi module:** executable, shared library, plugin và component được nạp động.
6. **Lưu source revision:** gồm generated source và dependency identity khi cần.
7. **Tạo manifest/provenance:** liên kết source, toolchain, flags, binary, symbols và package.
8. **Dùng checksum và signature đúng mục đích:** checksum kiểm tra nội dung; signature xác minh nguồn phát hành.
9. **Thử symbolication trước release:** xác minh tool có thể tìm đúng symbol và source.
10. **Giữ retention đủ lâu:** dựa trên thời gian hỗ trợ và khả năng phiên bản cũ còn chạy.
11. **Bảo vệ symbol store:** giới hạn truy cập và audit tải xuống.
12. **Không nhúng secret:** debug information và binary đều không phải nơi lưu credential.
13. **Hiểu optimization:** inline, LTO và PGO có thể thay đổi call stack và khả năng quan sát.
14. **Deploy artifact đã xác minh:** tránh build lại sau bước kiểm tra rồi phát hành một file khác.

## 26. Bài tập tự kiểm tra

**Câu 1.** Vì sao release build vẫn cần debug information?

**Gợi ý trả lời:** Để ánh xạ địa chỉ trong crash dump hoặc profiler về module, hàm, inline frame và source location của chính binary production.

**Câu 2.** Debug build khác release build có debug information như thế nào?

**Gợi ý trả lời:** Debug build thường ưu tiên khả năng phát triển và có thể giảm optimization; release có debug information vẫn dùng cấu hình production nhưng giữ metadata để điều tra.

**Câu 3.** Vì sao cùng source revision chưa đủ để ghép symbol?

**Gợi ý trả lời:** Compiler, linker, flags, dependencies, architecture, generated source và post-processing có thể làm binary khác nhau.

**Câu 4.** ELF, PE và Mach-O thường dùng định danh nào để ghép debug artifacts?

**Gợi ý trả lời:** ELF thường dùng build ID; PE/PDB dùng GUID và Age; Mach-O/dSYM dùng UUID theo architecture slice.

**Câu 5.** Vì sao không nên lưu symbol theo tên file rồi ghi đè bản cũ?

**Gợi ý trả lời:** Nhiều build có thể cùng tên nhưng identity khác; ghi đè làm mất symbol cần cho crash dump cũ.

**Câu 6.** Stripping có nghĩa là có thể xóa debug file không?

**Gợi ý trả lời:** Không. Stripping bản phân phối thường làm tăng nhu cầu giữ separate debug artifacts ở kho nội bộ.

**Câu 7.** Vì sao stack trace release có thể khác debug build?

**Gợi ý trả lời:** Optimization, inlining, tail-call và register allocation có thể thay đổi physical frames; debug metadata có thể tái dựng một phần logical frames.

**Câu 8.** Checksum, signature và build provenance khác nhau thế nào?

**Gợi ý trả lời:** Checksum xác minh nội dung; signature xác minh tính xác thực từ chủ thể ký; provenance mô tả nguồn và quy trình tạo artifact.

**Câu 9.** Khi symbolizer không tìm thấy symbol, nên kiểm tra gì trước?

**Gợi ý trả lời:** Module identity và architecture, build ID/UUID/GUID-Age, đúng binary cuối, symbol store và module mapping trong dump.

## 27. Ghi nhớ

Một bản phát hành có thể được tối ưu và strip để triển khai, nhưng vẫn cần giữ **debug information khớp chính xác với binary đã phát hành**. Debug build và release build có debug symbols là hai cấu hình khác nhau; build cùng source hoặc cùng version không bảo đảm tạo cùng binary. Hãy ghép bằng build ID, UUID hoặc GUID/Age theo định dạng, đồng thời lưu checksum, manifest, provenance và source revision.

Khi có crash dump, symbolication cần đúng module identity, binary, debug artifacts, architecture và load information. Optimization có thể làm biến mất physical frame hoặc biến source variable, nên kết quả cần được đọc cùng inline metadata và toolchain tương ứng. **Lưu binary và symbols bất biến, kiểm tra match trước khi deploy và giữ chúng trong suốt thời gian hỗ trợ release** để có thể điều tra sự cố production về sau.
