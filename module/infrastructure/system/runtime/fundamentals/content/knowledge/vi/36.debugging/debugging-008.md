# Ký hiệu gỡ lỗi và đối chiếu đúng phiên bản mã

Khi chương trình crash hoặc tạo ra stack trace, debugger cần chuyển địa chỉ lệnh, frame và thông tin runtime thành tên hàm, tên module, vị trí mã nguồn hoặc dữ liệu có thể giúp người phát triển hiểu sự cố. Những thông tin này thường nằm trong **debug symbols** hoặc các dạng debug metadata được tạo cùng binary, module hay artifact. Nếu thiếu symbols, debugger có thể chỉ hiển thị địa chỉ hoặc tên hàm đã bị rút gọn. Nếu symbols thuộc một build khác, debugger có thể hiển thị tên hàm, source line hoặc stack frame sai dù thao tác phân tích có vẻ thành công.

Vì vậy, gỡ lỗi đáng tin cậy cần hai việc: tạo và lưu debug information phù hợp; sau đó xác định chính xác artifact đã chạy khi sự cố xảy ra và ghép nó với đúng symbols, source và metadata. Tên file giống nhau, version string giống nhau hoặc source code hiện tại giống gần đúng đều chưa đủ để chứng minh hai artifact là cùng một build.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem quá trình gỡ lỗi ở cấp chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Native executable, shared library, managed module, bytecode, JIT-generated code và source-mapped artifact có thể dùng định dạng symbols khác nhau, nhưng đều cần identity và provenance đủ chính xác để ánh xạ thông tin runtime về đúng mã đã tạo ra nó.

## 1. Debug symbols là gì?

### 1.1. Thông tin bổ sung để giải thích mã đã biên dịch

**Debug symbols** là thông tin được tạo hoặc lưu kèm với một binary/module để công cụ gỡ lỗi diễn giải artifact dễ hơn. Tùy định dạng và toolchain, chúng có thể mô tả:

- Tên function, method hoặc symbol.
- Ánh xạ địa chỉ máy với function và source line.
- Tên source file và compilation unit.
- Kiểu dữ liệu, cấu trúc và layout cần cho debugger.
- Tham số, local variable và vị trí lưu giá trị.
- Quan hệ inline giữa function được gọi và vị trí gọi.
- Thông tin unwind stack và call frame.
- Source path, macro hoặc metadata phục vụ debug.
- Mapping từ mã sinh ra sang mã nguồn hoặc mã trung gian.

Không phải mọi artifact đều chứa đủ các loại thông tin này. Mức độ chi tiết phụ thuộc compiler, runtime, build mode và lựa chọn phát hành.

### 1.2. Vì sao binary cần symbols?

Sau khi biên dịch và tối ưu, binary thường không còn giữ nguyên cấu trúc dễ đọc của source. Compiler có thể:

- Đổi tên hoặc mã hóa symbol.
- Gộp hoặc inline function.
- Loại bỏ code không được dùng.
- Sắp xếp lại instruction.
- Chuyển biến local vào register hoặc loại bỏ chúng.
- Sinh code từ template, generic hoặc runtime specialization.

Debugger cần metadata để hiểu mối quan hệ giữa code đã tạo và source ban đầu. Symbols không đảo ngược hoàn toàn mọi phép biến đổi; chúng cung cấp thông tin mà compiler/runtime giữ lại.

### 1.3. Debug symbols không phải source code

Debug symbols thường mô tả cách binary liên hệ với source, nhưng không nhất thiết chứa toàn bộ source code. Một số định dạng có thể chứa source path, macro hoặc source text được nhúng, nhưng không nên mặc định rằng có symbols là có thể tái tạo đầy đủ repository.

Muốn xem source line, debugger thường cần source tree hoặc source bundle tương ứng, trừ khi source đã được nhúng hoặc có source server cung cấp.

### 1.4. Symbols có thể nằm ngoài binary

Debug information có thể:

- Được nhúng trực tiếp trong executable/module.
- Được tách thành file riêng.
- Được lưu trong symbol server hoặc artifact repository.
- Được đóng gói cùng release metadata.
- Được tạo động và đăng ký với debugger bởi runtime.

Tách symbols khỏi binary giúp giảm kích thước và tránh phát hành thông tin debug không cần thiết cho người dùng cuối, nhưng đòi hỏi quy trình lưu trữ và truy xuất chính xác.

## 2. Phân biệt symbol table và debug information

### 2.1. Symbol table

Symbol table mô tả các symbol mà linker, loader hoặc công cụ khác cần để liên kết và định danh thành phần. Nó có thể chứa tên hàm, biến toàn cục, symbol được export hoặc địa chỉ/section liên quan.

Một binary có thể giữ một phần symbol table để dynamic linking hoạt động dù debug information đã bị loại bỏ.

### 2.2. Debug information

Debug information chi tiết hơn symbol table thông thường. Nó có thể mô tả source line, kiểu dữ liệu, biến local, tham số, inline frame và các quan hệ cần thiết để debugger diễn giải trạng thái chương trình.

### 2.3. Exported symbols

Exported symbols là các tên mà module công bố cho module khác hoặc dynamic loader. Chúng phục vụ linking/API boundary. Chúng không nhất thiết chứa thông tin source line hoặc local variable.

### 2.4. Bảng phân biệt

| Thành phần | Mục đích chính | Có đủ để xem source line không? |
|---|---|---|
| Symbol table | Định danh symbol cho linker/loader/tool | Thường không |
| Exported symbols | Công bố symbol cho module khác | Không nhất thiết |
| Debug information | Ánh xạ binary về function, source, type và variable | Thường có nếu được tạo và giữ |
| Source map | Ánh xạ artifact đã biến đổi/minify về source gốc | Có thể, nếu map và source khớp |
| Runtime/JIT metadata | Ánh xạ code sinh động về method/frame/source | Phụ thuộc runtime |

### 2.5. Strip symbols

**Stripping** loại bỏ một phần hoặc toàn bộ symbol/debug information khỏi artifact. Điều này có thể giảm kích thước binary và hạn chế thông tin nội bộ được phát hành.

Strip không nhất thiết loại bỏ mọi symbol cần cho dynamic linking hoặc crash handling. Mức độ strip phụ thuộc toolchain và định dạng.

### 2.6. Split debug information

Một số toolchain hỗ trợ tách debug information ra file riêng, còn binary phát hành giữ thông tin nhận diện để công cụ tìm đúng file symbols. Binary và symbol file phải được liên kết bằng build identity hoặc cơ chế tương ứng.

Không nên ghép file symbols chỉ vì tên file hoặc version giống nhau.

## 3. Debug information theo loại artifact

### 3.1. Native executable

Native executable thường chứa hoặc tham chiếu debug information do compiler/linker tạo. Debugger dùng địa chỉ instruction, symbol và source mapping để hiển thị stack, breakpoint và biến.

### 3.2. Shared library và plugin

Mỗi shared library hoặc plugin có thể có build identity và debug information riêng. Một process thường nạp nhiều module từ nhiều release/build khác nhau.

Khi crash trong một thư viện, symbols của executable chính không đủ; cần đúng symbols cho module chứa instruction gây lỗi.

### 3.3. Managed module hoặc bytecode

Managed runtime có thể giữ metadata về type, method, sequence point, source file, line mapping hoặc compiler-generated state machine. Debugger dùng metadata này để hiển thị source-level frame và biến theo khả năng runtime.

### 3.4. Source map

Một số pipeline biến đổi source thành bundle, minified file hoặc generated code. Source map ánh xạ vị trí trong artifact cuối về file và vị trí source gốc.

Source map chỉ đúng khi nó thuộc chính artifact được triển khai. Bundle được rebuild, minify hoặc thay đổi plugin có thể làm map cũ ánh xạ sai.

### 3.5. JIT-generated code

JIT compiler tạo native code trong lúc chạy. Địa chỉ code có thể thay đổi giữa process hoặc lần chạy. Runtime cần cung cấp metadata cho debugger/profiler, ví dụ:

- Quan hệ địa chỉ code với method hoặc function.
- Inline frame mapping.
- Code range và generation/lifetime.
- Unwind information.
- Source line hoặc sequence point.

Nếu runtime không đăng ký hoặc lưu metadata phù hợp, stack có thể chỉ hiện địa chỉ hoặc frame không đầy đủ.

### 3.6. Generated code và dynamic module

Code sinh từ template, expression engine, query compiler hoặc plugin loader cũng cần identity nếu muốn gỡ lỗi. Có thể lưu generated artifact, source input hash, generator version và mapping để tái hiện.

## 4. Build identity: định danh chính xác một artifact

### 4.1. Vì sao version string không đủ?

Hai binary có thể cùng tên và cùng version string nhưng được tạo từ:

- Source revision khác nhau.
- Compiler version hoặc flags khác nhau.
- Dependency version khác nhau.
- Build configuration khác nhau.
- Target architecture khác nhau.
- Generated code hoặc resource khác nhau.

Vì vậy, version như 2.4.1 thường mô tả release/API level, không phải định danh duy nhất của một binary.

### 4.2. Build ID

**Build ID** là định danh được gắn vào artifact để phân biệt build cụ thể. Một số định dạng/toolchain hỗ trợ build ID hoặc UUID trong binary; định dạng khác dùng debug identifier hoặc checksum.

Debugger hoặc symbol server có thể dùng identity này để tìm đúng debug file. Cơ chế cụ thể phụ thuộc platform và toolchain.

### 4.3. Hash và content identity

Cryptographic hash của artifact có thể xác định chính xác nội dung file. Hash hữu ích cho integrity và provenance, nhưng một số symbol format dùng identifier riêng được nhúng trong binary thay vì so hash toàn bộ file.

Nếu binary bị strip sau khi build, hash file đã strip sẽ khác hash của unstripped binary. Pipeline cần lưu quan hệ giữa các biến thể và identity theo contract toolchain.

### 4.4. UUID hoặc debug identifier

Một số hệ sinh thái dùng UUID hoặc identifier riêng để ghép binary với symbol bundle. Ví dụ, một số định dạng trên nền tảng Apple dùng UUID để liên kết executable với dSYM; hệ sinh thái Windows thường dùng CodeView/PDB signature và age để xác định PDB phù hợp.

Đây là ví dụ theo nền tảng, không phải một chuẩn chung áp dụng cho mọi binary.

### 4.5. Source revision

Source commit hoặc revision giúp xác định code đã được build. Tuy nhiên, cùng source revision vẫn có thể tạo binary khác nếu compiler, dependency, build flags, environment hoặc generated inputs thay đổi.

Do đó, source revision là một phần provenance, không thay thế artifact identity.

### 4.6. Build configuration

Thông tin build nên gồm:

- Source revision.
- Compiler/linker/runtime toolchain version.
- Build flags và optimization level.
- Target OS/architecture/ABI.
- Dependency lock hoặc resolved dependency list.
- Generated source/resource identity.
- Build environment hoặc build recipe.
- Artifact hash/build ID.

### 4.7. Một release có thể có nhiều artifact

Một release có thể phát hành nhiều binary cho các architecture, OS, feature set hoặc build mode khác nhau. Mỗi artifact cần identity riêng và symbol bundle tương ứng.

Không nên gắn một bộ symbols chung cho mọi artifact chỉ vì chúng có cùng release version.

## 5. Ghép symbols với đúng binary

### 5.1. Quy tắc cốt lõi

Debugger phải dùng debug information được tạo cho đúng artifact hoặc module đang được phân tích. Matching cần dựa trên build identity/UUID/signature hoặc cơ chế chính thức của toolchain.

Tên file, đường dẫn, timestamp và version string chỉ là gợi ý; chúng không phải bằng chứng đủ mạnh khi có nhiều build.

### 5.2. Executable và symbol file

Với executable đã strip, symbol file tương ứng cần được tìm bằng identifier mà binary giữ lại. Nếu symbols thuộc build khác, địa chỉ có thể ánh xạ sang function hoặc source line không đúng.

### 5.3. Mỗi module cần matching riêng

Một process có thể nạp:

- Main executable.
- Nhiều shared library.
- Plugin.
- Runtime module.
- Native extension.
- JIT code.

Mỗi module có thể đến từ một package hoặc build khác. Symbolication phải đối chiếu từng module, không chỉ executable chính.

### 5.4. Module load address

Debugger cần biết module được nạp ở địa chỉ nào trong process. Với address space layout randomization (ASLR), base address có thể thay đổi giữa các lần chạy.

Debug symbols mô tả offset hoặc địa chỉ theo artifact; debugger kết hợp module load address và runtime mapping để quy đổi địa chỉ thực tế về symbol phù hợp.

### 5.5. Module unload và reload

Plugin hoặc shared library có thể được unload rồi load lại. Địa chỉ cũ có thể được tái sử dụng cho module khác. Debugger/profiler cần theo dõi module lifetime và mapping theo thời điểm, không chỉ lưu một bảng address-to-name bất biến.

### 5.6. Binary bị patch hoặc post-process

Binary có thể bị strip, sign, rewrite, compress hoặc patch sau build. Một số thao tác giữ nguyên debug identifier; một số làm thay đổi identity hoặc địa chỉ. Pipeline cần xác định artifact cuối cùng được triển khai và cách symbol identity được bảo toàn.

## 6. Symbol server và lưu trữ debug artifacts

### 6.1. Vì sao cần symbol repository?

Debug artifacts có thể lớn và không phù hợp để đưa vào mọi deployment package. Symbol server hoặc artifact repository giúp lưu trữ và truy xuất theo build identity.

### 6.2. Symbol server

Symbol server thường nhận yêu cầu theo identifier của binary/module rồi trả symbol file phù hợp. Nó có thể hỗ trợ:

- Lưu nhiều build cùng tên.
- Tìm symbol theo build ID/UUID/signature.
- Cache artifact đã tải.
- Phân quyền truy cập.
- Lưu metadata provenance.
- Phục vụ debugger, crash processor và symbolication service.

### 6.3. Lưu symbols cùng release metadata

Mỗi release nên lưu:

- Binary/artifact cuối cùng.
- Debug symbols tương ứng.
- Build ID hoặc debug identifier.
- Source revision.
- Build manifest và dependency metadata.
- Source bundle hoặc source retrieval reference nếu cần.
- Mapping giữa artifact trước/sau strip hoặc sign.

### 6.4. Retention

Symbols cần được giữ lâu ít nhất tương ứng với vòng đời hỗ trợ của binary và dữ liệu crash có thể xuất hiện muộn. Xóa symbols quá sớm khiến crash dump cũ không thể symbolicate đầy đủ.

### 6.5. Access control

Debug symbols có thể tiết lộ:

- Tên hàm nội bộ.
- Cấu trúc type và layout.
- Đường dẫn source trên build machine.
- Tên module và thành phần chưa công bố.
- Một số thông tin giúp phân tích binary.

Vì vậy, symbol repository cần quyền truy cập, audit và retention phù hợp. Không nhất thiết phải public toàn bộ symbols của production binary.

## 7. Source path và source retrieval

### 7.1. Source path trong debug info

Compiler có thể ghi đường dẫn source tại thời điểm build. Đường dẫn đó có thể là path tuyệt đối trên build agent, ví dụ thư mục workspace hoặc mount cụ thể.

Trên máy debugger, path này có thể không tồn tại. Debugger cần source mapping, source server hoặc source bundle để tìm đúng file.

### 7.2. Source mapping

Source mapping ánh xạ path được ghi trong debug info sang vị trí source hiện có. Mapping cần dựa trên repository/revision chính xác, không chỉ đổi prefix path tùy tiện.

### 7.3. Source revision matching

Ngay cả khi file có cùng tên và cùng path tương đối, nội dung có thể đã thay đổi. Source cần khớp với revision tạo ra binary để line mapping và variable scope có ý nghĩa.

### 7.4. Source bundle

Một pipeline có thể lưu source archive hoặc immutable source reference cùng release. Cách này giúp tái hiện điều tra khi repository đã thay đổi hoặc branch đã bị xóa.

### 7.5. Source map cho artifact đã biến đổi

Với minified/bundled/generated artifact, source map phải thuộc đúng output cuối cùng. Cần lưu map theo artifact identity và bảo vệ map nếu nó chứa path hoặc source content nhạy cảm.

## 8. Stripped binary và split debug information

### 8.1. Vì sao strip?

Strip có thể:

- Giảm kích thước artifact.
- Giảm thông tin nội bộ được phát hành.
- Giảm số section không cần khi chạy.
- Phù hợp chính sách phân phối hoặc đóng gói.

### 8.2. Binary vẫn cần giữ identity

Sau khi strip, binary cần giữ đủ identifier hoặc metadata để công cụ tìm debug file tương ứng. Nếu quy trình strip làm mất thông tin matching, việc symbolication có thể thất bại.

### 8.3. Split symbols

Split debug information tạo một binary deploy và một symbol artifact riêng. Pipeline cần xác minh hai artifact cùng build identity trước khi publish.

### 8.4. Không rebuild để lấy symbols sau sự cố

Build lại từ cùng source revision không đảm bảo tạo ra symbols khớp binary cũ. Compiler, linker, dependencies, build flags, generated input hoặc environment có thể khác.

Phải giữ symbols từ chính lần build đã tạo artifact được triển khai. Rebuild chỉ có thể dùng khi quy trình reproducible build chứng minh artifact identity và nội dung tương ứng.

### 8.5. Debug build và release build

Debug build thường giữ nhiều metadata và có thể ít tối ưu hơn. Release build có thể strip, inline hoặc tối ưu mạnh. Debugging production cần symbols của chính release build; dùng symbols của debug build cùng source revision vẫn có thể ánh xạ sai.

## 9. Stack trace và symbolication

### 9.1. Stack trace là gì?

Stack trace là biểu diễn các frame đang hoạt động hoặc đã tồn tại tại thời điểm lỗi/điều tra. Mỗi frame có thể chứa địa chỉ return, function/module hoặc thông tin runtime tương ứng.

### 9.2. Symbolication

**Symbolication** là quá trình chuyển địa chỉ hoặc frame thô thành tên symbol, module, source file và line number bằng cách kết hợp:

- Crash address hoặc program counter.
- Module identity và load mapping.
- Debug symbols.
- Source mapping.
- Runtime/JIT metadata nếu có.
- Unwind information.

### 9.3. Địa chỉ phải thuộc đúng module

Một địa chỉ code chỉ có ý nghĩa khi biết nó thuộc module nào và module được nạp ở đâu. Nếu dùng symbols của module khác, debugger có thể hiển thị tên hàm có vẻ hợp lệ nhưng sai hoàn toàn.

### 9.4. Stack unwinding

Stack unwinding tái dựng các frame caller từ trạng thái register/stack. Nó có thể dựa vào frame pointer, unwind metadata, calling convention và runtime support.

Nếu unwind metadata thiếu hoặc stack bị hỏng, trace có thể bị cắt, sai hoặc chứa frame không đáng tin.

### 9.5. Inline frame

Compiler có thể inline function, khiến function không còn một call frame vật lý riêng. Debug info có thể mô tả inline call site để debugger hiển thị frame logic.

Nếu symbols thiếu inline metadata, stack trace có thể bỏ qua các hàm đã inline hoặc chỉ hiển thị frame đã được tối ưu.

### 9.6. Tail call và frame elision

Tail-call optimization hoặc các phép biến đổi khác có thể loại bỏ frame trung gian. Stack trace phản ánh execution artifact và metadata, không nhất thiết giống call sequence trong source.

### 9.7. Source line không phải lúc nào cũng chỉ một instruction

Một source line có thể sinh nhiều instruction; nhiều source line có thể bị gộp hoặc loại bỏ. Khi tối ưu mạnh, debugger có thể không dừng đúng vị trí trực quan hoặc hiển thị biến không còn tồn tại.

Line mapping là chỉ dẫn gần đúng theo debug metadata, không phải cam kết rằng mọi biểu thức source còn có một vị trí thực thi riêng.

## 10. Optimization ảnh hưởng debugging

### 10.1. Inlining

Inlining thay lời gọi bằng thân hàm tại call site. Debugger cần inline metadata để tái dựng quan hệ logical call.

### 10.2. Dead-code elimination

Code không ảnh hưởng hành vi quan sát được theo semantics có thể bị loại bỏ. Breakpoint trong code đã bị loại bỏ có thể không được bind hoặc không bao giờ hit.

### 10.3. Register allocation

Biến local có thể nằm trong register, được spill ra stack, dùng chung vị trí với biến khác hoặc không còn tồn tại ở một số thời điểm. Debugger có thể không đọc được giá trị ở mọi instruction.

### 10.4. Code motion và reordering

Compiler có thể di chuyển instruction khi semantics cho phép. Source line hiển thị có thể không phản ánh thứ tự thực thi trực quan.

### 10.5. Tail-call optimization

Tail call có thể bỏ frame của caller. Điều này làm trace ngắn hơn nhưng có thể gây khó khăn khi mong đợi một chuỗi call stack giống source.

### 10.6. Debugging release code

Không nên mặc định tắt toàn bộ optimization trong production chỉ để dễ debug. Thay vào đó, lưu symbols phù hợp với release, dùng crash dump/trace/metrics và có thể tạo build chẩn đoán có cấu hình gần production khi cần.

### 10.7. Reproducibility

Một lỗi chỉ xuất hiện ở release optimization có thể biến mất trong debug build. Điều tra cần tái hiện đúng compiler flags, dependency, runtime version, architecture và cấu hình gần với artifact bị lỗi.

## 11. Breakpoint và source mapping

### 11.1. Source breakpoint

Source breakpoint đặt tại file/line. Debugger cần symbols và source mapping để tìm instruction tương ứng. Một line có thể không có instruction riêng hoặc bị tối ưu loại bỏ.

### 11.2. Function breakpoint

Function breakpoint dựa vào symbol/function name. Nếu symbol bị strip, đổi tên hoặc có nhiều module cùng tên, debugger có thể không đặt được breakpoint hoặc đặt nhầm module.

### 11.3. Address breakpoint

Address breakpoint đặt tại địa chỉ cụ thể. Nó hữu ích khi có địa chỉ từ crash dump hoặc disassembly, nhưng phải xác định đúng module load mapping và artifact.

### 11.4. Breakpoint trong code JIT

JIT code có thể được sinh sau khi debugger attach. Runtime cần thông báo code range mới và metadata tương ứng; nếu không, debugger có thể không nhận diện được function hoặc line.

### 11.5. Source mapping mismatch

Nếu source map hoặc debug info không khớp bundle/binary, breakpoint có thể dừng ở dòng sai. Đây không nhất thiết là lỗi debugger; nguyên nhân có thể là artifact identity mismatch.

## 12. Core dump và crash artifact

### 12.1. Core dump

Core dump là snapshot hoặc bản ghi trạng thái process khi crash hoặc khi được yêu cầu dump, tùy OS và cấu hình. Nó có thể chứa:

- Memory mapping.
- Register state.
- Thread state và stack.
- Process metadata.
- Loaded module information.
- Một phần memory của process.

Không phải core dump nào cũng chứa toàn bộ memory; dump policy có thể loại trừ vùng hoặc dữ liệu nhạy cảm.

### 12.2. Core dump cần binary và symbols tương ứng

Để phân tích, cần executable và shared libraries đúng với thời điểm dump, cùng symbols tương ứng. Nếu process đã được deploy lại sau crash, binary trên disk có thể đã bị thay thế.

### 12.3. Module inventory tại thời điểm crash

Crash artifact hoặc runtime diagnostics nên lưu module list, load address, version/build ID và path hoặc package identity tại thời điểm sự cố.

### 12.4. Core dump chứa dữ liệu nhạy cảm

Dump có thể chứa credential, token, request payload hoặc dữ liệu người dùng trong memory. Cần mã hóa khi lưu/truyền, hạn chế quyền truy cập, audit download và retention phù hợp.

### 12.5. Crash symbolication pipeline

~~~text
Crash event
    |
    v
Capture dump + module inventory
    |
    v
Identify executable and each module
    |
    v
Retrieve exact symbols by build identity
    |
    v
Retrieve matching source revision
    |
    v
Unwind and symbolize frames
    |
    v
Analyze root cause
~~~

### 12.6. Dump không phải lúc nào cũng tái hiện đầy đủ

Dump có thể thiếu memory page, bị truncate hoặc được tạo sau khi stack đã hỏng. Cần ghi rõ dump type và giới hạn dữ liệu; không coi một frame được symbolicate là bằng chứng tuyệt đối nếu unwind state không hợp lệ.

## 13. JIT và runtime-generated symbols

### 13.1. Code address động

JIT compiler có thể tạo nhiều phiên bản native code cho cùng method qua tiering, specialization hoặc recompilation. Mỗi code version có địa chỉ và lifetime riêng.

### 13.2. Runtime registration

Runtime có thể đăng ký code range, symbol name, source mapping và unwind metadata với debugger hoặc profiler. Khi code bị thay thế hoặc thu hồi, runtime cần cập nhật mapping.

### 13.3. Deoptimization

Khi runtime deoptimize, execution có thể chuyển từ optimized code về interpreter hoặc baseline code. Debugger cần hiểu mapping giữa optimized frame và logical source state.

### 13.4. Generated code cache

Một số runtime lưu code cache hoặc JIT dump để phân tích sau. Artifact này cần gắn runtime version, process instance, code version và mapping cần thiết.

### 13.5. Dynamic language và source map

Một số runtime giữ source metadata hoặc source map cho function được sinh động. Cần lưu đúng source input, generator version và mapping để tái dựng frame.

### 13.6. Runtime không có JIT

Nếu runtime chỉ chạy native code hoặc bytecode interpreter, phần JIT-specific không áp dụng. Nhưng yêu cầu matching module, source metadata và build identity vẫn còn.

## 14. Managed runtime và debug metadata

### 14.1. Method/type metadata

Managed runtime có thể giữ type, method, parameter, sequence point và source metadata trong module hoặc symbol artifact. Debugger dùng chúng để hiển thị frame theo tên logic thay vì địa chỉ máy.

### 14.2. Generated state machine

Async operation, coroutine hoặc iterator có thể được compiler/runtime chuyển thành state machine. Debugger cần mapping giữa state machine frame và source-level operation.

### 14.3. Optimized managed code

JIT/AOT có thể inline method, loại bỏ biến hoặc tạo code version khác. Debug metadata cần theo đúng artifact và runtime version để diễn giải frame.

### 14.4. Bytecode và runtime version

Bytecode format hoặc metadata version có thể thay đổi. Debugger và runtime cần tương thích với artifact; symbols của một module khác version có thể không giải mã đúng metadata.

### 14.5. Reflection metadata không đồng nghĩa debug symbols

Metadata phục vụ reflection hoặc runtime type system có thể còn trong production dù debug information đã bị loại bỏ. Nó không nhất thiết chứa source line, local variable hoặc inline mapping.

## 15. Source map và artifact đã biến đổi

### 15.1. Generated/bundled artifact

Build pipeline có thể bundle, minify, transpile, generate hoặc rewrite code. Artifact cuối cùng khác source tree ban đầu.

### 15.2. Source map

Source map ánh xạ vị trí trong output về source file, line và column. Nó có thể chứa tên file, source content hoặc mapping metadata tùy cấu hình.

### 15.3. Map phải thuộc đúng output

Nếu output được minify lại, đổi chunk order hoặc thay plugin, source map cũ có thể sai. Cần gắn map với hash hoặc artifact identity của output cuối.

### 15.4. Upload source map

Một số hệ thống upload source map vào error monitoring service nhưng không public cùng ứng dụng. Cần xác minh release identifier và artifact hash khớp với bundle được deploy.

### 15.5. Privacy

Source map có thể tiết lộ source path, tên module hoặc source code. Cần giới hạn quyền, không public nếu không cần và kiểm tra nội dung trước khi upload.

## 16. Matching source, binary và symbols trong release pipeline

### 16.1. Một build tạo ra nhiều đầu ra liên quan

Một build có thể tạo:

- Executable hoặc module deploy.
- Unstripped binary hoặc intermediate artifact.
- Split debug symbols.
- Source map.
- Source archive/reference.
- Build manifest.
- SBOM và provenance.

Những đầu ra này cần được liên kết với cùng build identity.

### 16.2. Lưu artifact bất biến

Sau khi release, không overwrite symbol file của build cũ bằng file cùng tên từ build mới. Dùng immutable artifact path hoặc content-addressed storage để giữ nhiều build cùng tồn tại.

### 16.3. Ghi manifest

Manifest có thể ghi:

- Artifact name và hash.
- Build ID/UUID/debug identifier.
- Source revision.
- Toolchain version.
- Target OS/architecture/ABI.
- Dependency identities.
- Symbol artifact location và identity.
- Image digest hoặc package version.

### 16.4. Build và deploy phải giữ provenance

Khi triển khai container image, cần lưu image digest và module identity bên trong image. Tag có thể thay đổi nội dung theo thời gian; digest giúp xác định image cụ thể.

Nếu host mount shared library hoặc plugin từ volume ngoài image, module inventory cần ghi nhận chúng riêng vì image digest không nhận diện nội dung mount đó.

### 16.5. Rollback và điều tra sau release

Rollback có thể khôi phục binary cũ nhưng không nên xóa symbols của binary mới. Crash report có thể đến muộn sau rollback; symbol repository cần giữ đủ release history để điều tra.

## 17. Triệu chứng khi symbols không khớp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Debugger chỉ hiện địa chỉ | Symbols thiếu hoặc không tìm thấy | Kiểm tra symbol path và build identity |
| Tên hàm có vẻ hợp lệ nhưng source line sai | Symbols thuộc build khác | So sánh build ID/UUID/signature |
| Một số module có symbols, module khác không | Chỉ có symbols cho executable chính | Kiểm tra module inventory và symbol repository |
| Breakpoint không bind | Code bị strip, tối ưu loại bỏ hoặc mapping sai | Kiểm tra source mapping và artifact |
| Local variable không hiển thị | Debug info thiếu hoặc biến đã optimize out | Kiểm tra build mode và location metadata |
| Stack trace bị cắt | Unwind info thiếu hoặc stack hỏng | Kiểm tra dump completeness và unwind metadata |
| Function name sai sau deploy | Module khác version hoặc symbol cache cũ | Xác minh module build identity |
| Source map trỏ sai file/line | Map không thuộc bundle được deploy | So hash/release ID của bundle và map |
| JIT frame không có tên | Runtime không đăng ký code metadata hoặc dump thiếu | Kiểm tra JIT symbol registration/dump |
| Chỉ crash trên release build | Optimization, flags hoặc dependency khác | Tái hiện đúng release artifact/config |
| Debugger không tìm được PDB/dSYM | Identifier không khớp hoặc artifact bị thiếu | Kiểm tra UUID/signature/build manifest |
| Binary đã strip nhưng không có split symbols | Pipeline không lưu debug artifact | Kiểm tra build/release archive |

### 17.1. Không sửa mismatch bằng cách ép nạp symbols

Một số công cụ cho phép chỉ định thủ công symbol file. Nếu ép nạp file không khớp, debugger có thể vẫn hiển thị dữ liệu nhưng kết quả sai. Cần xác minh identity trước khi tin symbolication.

### 17.2. Symbol cache có thể cũ

Debugger hoặc crash service có thể cache symbol file theo tên/path. Nếu cache key không dùng build identity đầy đủ, symbol cũ có thể được tái sử dụng. Xóa cache chỉ là bước chẩn đoán sau khi xác minh mapping; không thay thế việc lưu symbols đúng.

## 18. Quy trình điều tra crash với symbols

1. **Giữ crash artifact.** Lưu dump, timestamp, process identity và context sự cố.
2. **Xác định executable.** Thu thập đúng binary hoặc image digest đã chạy.
3. **Lập module inventory.** Ghi từng shared library, plugin và module cùng load address và build identity.
4. **Xác minh build identity.** Dùng build ID, UUID, signature hoặc identity chính thức của format.
5. **Truy xuất symbols.** Tìm symbol artifact theo identity, không chỉ theo tên/version.
6. **Xác minh source revision.** Lấy đúng source hoặc source map của build.
7. **Kiểm tra unwind.** Đảm bảo dump và unwind metadata đủ tin cậy.
8. **Symbolicate từng module.** Không giả định một bộ symbols áp dụng cho toàn process.
9. **Đọc trace trong bối cảnh tối ưu.** Xem xét inline, tail call, code motion và biến bị optimize out.
10. **Đối chiếu runtime state.** Xem thread/task/request context, module version và runtime/JIT metadata nếu có.
11. **Tái hiện có kiểm soát.** Dùng đúng artifact/config/architecture gần với môi trường sự cố.
12. **Ghi nhận nguyên nhân và provenance.** Lưu kết quả phân tích cùng build identity để có thể kiểm chứng lại.

## 19. Ví dụ tổng hợp: crash trong shared library sau khi triển khai

Một service được phát hành với executable version 5.2.0 và hai shared library. Một tuần sau, process crash trong một library khi xử lý request tải dữ liệu.

### 19.1. Thu thập sự kiện

Crash report lưu process instance ID, PID, host/container identity, timestamp, request/trace ID, dump và module inventory.

### 19.2. Xác định module

Crash address nằm trong địa chỉ range của shared library B. Debugger xác định load base và module build ID từ dump hoặc metadata được lưu tại crash time.

### 19.3. Truy xuất đúng symbols

Symbol server tìm debug file có build identity khớp library B. Symbols của executable chính và library A được truy xuất riêng theo identity của từng artifact.

### 19.4. Đối chiếu source

Build manifest chỉ ra source revision, toolchain, dependency và release configuration. Source tree tương ứng được lấy từ revision đó thay vì branch mới nhất.

### 19.5. Phân tích stack

Debugger unwind các thread, symbolicate từng frame và xem inline mapping. Một biến local đã được optimize out nên không thể đọc; điều đó không tự chứng minh dump bị hỏng.

### 19.6. Tái hiện

Nhóm dựng lại môi trường bằng đúng image digest, library B build identity, runtime version và cấu hình liên quan. Rebuild từ source hiện tại không được dùng làm binary thay thế cho crash artifact.

### 19.7. Kết luận

Nhờ giữ module inventory và symbols theo build identity, nhóm có thể xác định frame thuộc đúng library và source revision. Nếu chỉ dùng executable mới nhất cùng version string, stack có thể bị ánh xạ sai.

## 20. Nguyên tắc quản lý debug symbols

1. **Tạo symbols trong build pipeline.** Đừng đợi đến lúc crash mới nghĩ cách tạo debug information.
2. **Giữ symbols của đúng release build.** Debug build cùng source revision không thay thế symbols của release binary.
3. **Gắn build identity.** Dùng build ID, UUID, signature hoặc identifier phù hợp định dạng.
4. **Lưu artifact bất biến.** Không overwrite symbols cũ bằng file cùng tên.
5. **Lưu cho từng module.** Executable, shared library, plugin và native extension có identity riêng.
6. **Lưu source revision.** Ghi commit/source archive và generated input cần thiết.
7. **Ghi toolchain và build config.** Compiler, linker, flags, target và dependency ảnh hưởng artifact.
8. **Xác minh trước symbolication.** Không tin symbols chỉ vì tên file hoặc version giống.
9. **Giữ module inventory.** Lưu module load address và identity tại thời điểm crash.
10. **Bảo vệ symbol repository.** Symbols và source map có thể tiết lộ thông tin nội bộ.
11. **Giữ retention phù hợp.** Crash có thể được báo cáo sau khi release đã kết thúc.
12. **Xử lý JIT metadata.** Runtime cần đăng ký code range và mapping khi hỗ trợ dynamic code.
13. **Hiểu optimization.** Inline, code motion và optimize-out ảnh hưởng cách debugger hiển thị.
14. **Test crash pipeline.** Thử symbolicate một crash artifact của release trước khi cần điều tra production.

## 21. Checklist trước khi phát hành

- Binary/module có debug information hoặc split symbol artifact?
- Strip step có giữ build identifier cần cho symbol lookup?
- Symbol file có identity khớp binary cuối cùng sau strip/sign/packaging?
- Mỗi shared library và plugin có symbols riêng?
- Source revision và generated inputs có được lưu?
- Compiler, linker, flags, target và dependency có trong build manifest?
- Symbol server/repository có immutable storage và access control?
- Source map có khớp chính xác bundle cuối?
- JIT runtime có đăng ký code mapping và unwind metadata?
- Crash dump có module inventory và load address?
- Dump/symbols/source có được bảo vệ vì có thể chứa dữ liệu nhạy cảm?
- Retention đủ để điều tra crash đến muộn?
- Pipeline đã test symbolication trên release artifact?
- Có cách tái tạo đúng runtime, architecture và deployment image?

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Debug symbols là gì?

**Trả lời:** Là metadata giúp debugger ánh xạ binary/module về symbol, function, source location, type, variable hoặc thông tin unwind.

**Câu 2.** Symbol table có giống debug information không?

**Trả lời:** Không. Symbol table chủ yếu phục vụ linker/loader và định danh symbol; debug information có thể chứa source line, local variable, type và inline mapping.

**Câu 3.** Vì sao version string không đủ để tìm symbols?

**Trả lời:** Nhiều build có thể cùng version nhưng khác source revision, compiler, flags, dependency, architecture hoặc generated input.

**Câu 4.** Build ID hoặc UUID dùng để làm gì?

**Trả lời:** Chúng giúp định danh artifact cụ thể và ghép binary/module với debug information tương ứng theo contract của toolchain.

**Câu 5.** Vì sao cần symbols riêng cho shared library?

**Trả lời:** Mỗi module có build identity riêng và crash address có thể nằm trong bất kỳ module nào được process nạp.

**Câu 6.** ASLR ảnh hưởng symbolication thế nào?

**Trả lời:** Module có thể được nạp ở base address khác nhau; debugger cần module load mapping để quy đổi runtime address về symbol offset đúng.

**Câu 7.** Vì sao rebuild từ cùng source chưa chắc tạo symbols khớp?

**Trả lời:** Toolchain, flags, dependency, build environment hoặc generated input có thể khác, làm binary và debug metadata thay đổi.

**Câu 8.** Strip binary có nghĩa là không thể debug nữa không?

**Trả lời:** Không nhất thiết. Nếu split symbols được lưu và identity được giữ, debugger vẫn có thể tìm debug information tương ứng.

**Câu 9.** Vì sao release symbols quan trọng hơn debug-build symbols khi điều tra production?

**Trả lời:** Release có optimization và build configuration riêng; debug symbols phải mô tả đúng binary thực sự đã chạy.

**Câu 10.** Optimization có thể làm source line và stack khác source như thế nào?

**Trả lời:** Inlining, code motion, dead-code elimination và tail-call optimization có thể thay đổi hoặc loại bỏ frame/line/variable so với hình dung source-level.

**Câu 11.** Source map cần điều kiện gì để đúng?

**Trả lời:** Nó phải được tạo cho đúng output artifact cuối cùng và khớp identity/release của bundle được triển khai.

**Câu 12.** Vì sao core dump cần module inventory?

**Trả lời:** Debugger cần biết module nào được nạp, ở load address nào và có build identity gì để chọn đúng symbols.

**Câu 13.** Trace ID có thay thế build identity không?

**Trả lời:** Không. Trace ID nhận diện operation; build identity nhận diện artifact code. Cả hai có thể được liên kết trong crash context nhưng phục vụ mục đích khác nhau.

**Câu 14.** Vì sao debug symbols cần access control?

**Trả lời:** Chúng có thể tiết lộ tên hàm nội bộ, type layout, source path hoặc thông tin hỗ trợ phân tích binary.

## 23. Tóm lược tư duy

Debug symbols và debug metadata giúp debugger chuyển địa chỉ thực thi thành thông tin có ý nghĩa như function, source line, type, variable và stack frame. Symbol table, exported symbols, source map và runtime/JIT metadata có mục đích khác nhau; không nên xem chúng là một loại dữ liệu có thể thay thế nhau.

Điều kiện quan trọng nhất là matching đúng artifact. Version string hoặc tên file không đủ; cần build ID, UUID, signature hoặc identity chính thức, cùng module inventory tại thời điểm chạy. Mỗi executable, shared library, plugin và module có thể cần symbols riêng. Source revision, toolchain, flags, dependency, architecture và image digest giúp tái dựng provenance.

Stripping có thể tách symbols khỏi binary nhưng pipeline phải giữ symbol artifact tương ứng. Optimization có thể inline, loại bỏ hoặc di chuyển code, nên stack/source mapping không luôn giống cấu trúc source ban đầu. Core dump và JIT code còn cần module mapping, load address, unwind information và runtime metadata phù hợp.

Hãy tạo symbols trong build pipeline, lưu bất biến theo build identity, bảo vệ symbol repository, giữ retention phù hợp và kiểm thử symbolication bằng artifact release thực tế. Khi sự cố xảy ra, đối chiếu executable, từng module, source và symbols trước khi kết luận từ stack trace. Đây là nền tảng để sử dụng ký hiệu gỡ lỗi và đối chiếu đúng phiên bản mã trong runtime của chương trình và phần mềm nói chung.
