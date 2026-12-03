# Biên dịch trước khi chạy và tạo mã phù hợp nền tảng

## 1. Biên dịch trước khi chạy giải quyết vấn đề gì?

Trong quá trình thực thi một chương trình, **CPU thực hiện các lệnh máy** được định nghĩa bởi kiến trúc tập lệnh của bộ xử lý. Trong khi đó, phần mềm có thể được mô tả dưới dạng mã nguồn cấp cao, mã trung gian hoặc những biểu diễn không thể được CPU thực thi trực tiếp. Một cách chuyển những biểu diễn này thành công việc mà CPU hiểu là **biên dịch trước khi chạy**, còn gọi là *ahead-of-time compilation* (**AOT**).

**AOT** có nghĩa là hoạt động biên dịch cần thiết đã được thực hiện **trước thời điểm chương trình hoặc phần mã tương ứng được thực thi**. Một dạng rất phổ biến của AOT là biến mã nguồn hay mã trung gian thành **mã máy bản địa (native machine code)** dành cho một nền tảng đích, rồi phân phối chương trình đã được biên dịch để hệ điều hành nạp và chạy.

Bài học thuộc chương **Mô hình thực thi** của **RUNTIME_FUNDAMENTALS**. Phạm vi ở đây là **runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình**. Do đó, ta quan tâm đến quan hệ giữa quá trình xây dựng chương trình, tạo mã máy, định dạng tệp, hệ điều hành, CPU và các thư viện cần lúc chạy; những khác biệt cú pháp giữa các ngôn ngữ chỉ là chi tiết riêng của từng công cụ.

### Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| **Mã nguồn (source code)** | Mô tả chương trình ở dạng con người hoặc công cụ phát triển có thể xử lý; chưa mặc nhiên là lệnh CPU |
| **Biểu diễn trung gian (intermediate representation, IR)** | Dạng mã được trình biên dịch dùng để phân tích, tối ưu hóa hoặc chuyển đổi sang đích khác |
| **Mã máy bản địa** | Các lệnh được mã hóa theo **ISA** của một kiến trúc CPU cụ thể |
| **Tệp đối tượng (object file)** | Sản phẩm thường chứa mã máy và dữ liệu chưa được liên kết hoàn chỉnh; có thể còn ký hiệu và thông tin tái định vị |
| **Tệp thực thi (executable)** | Thành phẩm được đóng gói để bộ nạp của một môi trường hỗ trợ có thể khởi chạy |
| **Thư viện chia sẻ (shared library)** | Mã và dữ liệu có thể được liên kết hoặc nạp khi chương trình chạy, tùy cách đóng gói |
| **Build time** | Giai đoạn biến đầu vào thành các tạo phẩm để phân phối hoặc chạy |
| **Run time** | Giai đoạn chương trình thực sự được nạp, nhận tài nguyên, thực thi lệnh và tương tác với hệ thống |

**Biên dịch** và **liên kết** là hai việc liên quan nhưng không đồng nhất: biên dịch tạo hoặc chuyển đổi mã; liên kết kết hợp các phần mã, giải quyết tham chiếu và chuẩn bị tạo phẩm có thể nạp. Trong thực tế, một lệnh của công cụ build có thể gọi cả trình biên dịch lẫn linker nên người dùng dễ coi chúng là một bước.

## 2. Dòng đời điển hình: từ mô tả chương trình đến lúc CPU chạy

Một chuỗi xử lý thường gặp với AOT tạo mã bản địa là:

~~~mermaid
flowchart TD
    A["Mã nguồn / mã đầu vào"] --> B["Phân tích cú pháp, ý nghĩa, kiểu dữ liệu"]
    B --> C["IR / biểu diễn nội bộ"]
    C --> D["Tối ưu hóa"]
    D --> E["Sinh mã cho nền tảng đích"]
    E --> F["Tệp đối tượng / mã máy"]
    F --> G["Liên kết thư viện và ký hiệu"]
    G --> H["Executable / shared library"]
    H --> I["Triển khai và khởi chạy"]
    I --> J["OS loader, dynamic linker nếu cần"]
    J --> K["CPU thực thi lệnh và truy cập bộ nhớ"]
~~~

Sơ đồ mô tả **một pipeline phổ biến**, không phải quy tắc bắt buộc. Có trình biên dịch không dùng IR tách biệt công khai, có công cụ kết hợp sinh mã với liên kết, có hệ thống AOT nhận **bytecode** thay vì mã nguồn, và cũng có hệ thống tạo nhiều tạo phẩm cho nhiều nền tảng. Ranh giới AOT quan trọng là **phần biên dịch đã hoàn tất trước khi đoạn mã được chạy**.

### 2.1. Phân tích mã và tạo biểu diễn nội bộ

Trình biên dịch đọc đầu vào, xác định cấu trúc chương trình và những ràng buộc cần giữ. Ví dụ, từ một phép tính trừu tượng:

~~~text
result = left + right
~~~

Trình biên dịch cần hiểu các toán hạng, ngữ nghĩa của phép cộng, cách biểu diễn kết quả và nơi kết quả được sử dụng. Từ đó, nó có thể tạo các thao tác ở IR như “đọc hai giá trị”, “cộng” và “ghi kết quả”. Ngữ nghĩa phép cộng số nguyên, số thực hay một phép toán được định nghĩa riêng có thể khác nhau; **không có một chuỗi lệnh máy chung cho mọi cách diễn đạt phép cộng**.

### 2.2. Tối ưu hóa trước khi chạy

Trình biên dịch có thể loại bỏ phép tính không ảnh hưởng đến kết quả, chuyển một số giá trị thành hằng số, tối ưu vòng lặp, nội tuyến lời gọi hàm hoặc sắp xếp lại biểu diễn dữ liệu trong giới hạn ngữ nghĩa chương trình. Một số tối ưu dựa vào thông tin được biết khi build; những tối ưu khác có thể sử dụng kết quả đo từ các lượt chạy trước (**profile-guided optimization**, PGO).

Việc tối ưu hóa ở AOT có thể rất mạnh nhưng không mặc nhiên biết toàn bộ dữ liệu thực tế ở tương lai. Một chương trình còn có thể dùng **JIT** hoặc những cơ chế điều chỉnh riêng khi đang chạy. AOT không đồng nghĩa “mọi tối ưu đã đạt mức tối đa”.

### 2.3. Sinh lệnh máy cho đích

Ở giai đoạn *code generation*, trình biên dịch chọn những lệnh có trong ISA đích, phân bổ giá trị vào thanh ghi, lên kế hoạch truy cập bộ nhớ và tuân thủ quy ước gọi hàm (**calling convention**). Cùng một thao tác logic có thể tạo mã khác nhau.

Ví dụ minh họa **một lệnh cộng số nguyên đã có sẵn trong thanh ghi**:

~~~asm
; x86-64, cú pháp Intel: rax nhận giá trị rax + rbx
add rax, rbx

; AArch64: x0 nhận giá trị x1 + x2
add x0, x1, x2
~~~

Đây là hai ví dụ **lệnh độc lập**, không phải hai chương trình hay hai hàm tương đương hoàn chỉnh. Chúng dùng những mã máy và quy tắc thanh ghi khác nhau. Trình biên dịch thực tế có thể chọn thanh ghi khác, tối ưu bỏ phép toán hoặc thực hiện thêm lệnh để bảo toàn ngữ nghĩa.

### 2.4. Liên kết và chuẩn bị tạo phẩm

Một chương trình có thể gồm nhiều phần mã, thư viện và dữ liệu. **Linker** giải quyết cách những phần này tham chiếu lẫn nhau, thiết lập vị trí hoặc thông tin cần tái định vị (*relocation*) và chuẩn bị định dạng đầu ra phù hợp. Kết quả có thể là executable hoặc thư viện chia sẻ, tùy loại sản phẩm.

Việc liên kết có thể có hai dạng chính:

- **Liên kết tĩnh (static linking):** mã của thư viện phù hợp được kết hợp vào sản phẩm ở giai đoạn build; kết quả có thể lớn hơn nhưng bớt phụ thuộc vào thư viện đó lúc khởi chạy.
- **Liên kết động (dynamic linking):** chương trình tham chiếu thư viện chia sẻ mà bộ nạp/liên kết động tìm và nạp tại thời điểm chạy hoặc khi chương trình yêu cầu.

Hai lựa chọn có thể cùng xuất hiện trong một chương trình. **AOT không bắt buộc liên kết tĩnh**; một ứng dụng đã biên dịch thành mã máy vẫn có thể phụ thuộc rất nhiều vào shared libraries.

### 2.5. Hệ điều hành nạp và chạy

Khi khởi chạy, hệ điều hành đọc định dạng thực thi được hỗ trợ, tạo không gian địa chỉ tiến trình, ánh xạ những vùng mã/dữ liệu vào bộ nhớ, thiết lập ngăn xếp và các tài nguyên cần thiết. Bộ nạp và dynamic linker, khi có, xử lý thư viện phụ thuộc và những bước tái định vị còn cần thiết. Sau đó CPU được chuyển quyền thực thi tới **điểm bắt đầu được xác định cho chương trình**; mã khởi động còn có thể thiết lập runtime và gọi hàm chính của ứng dụng.

CPU thực hiện **lệnh máy đã có sẵn** khi gặp các đoạn mã AOT. Nhưng các hoạt động như cấp phát bộ nhớ, xử lý lỗi, scheduling, I/O, quản lý thư viện và dọn dẹp tài nguyên **vẫn xảy ra trong runtime**. Biên dịch trước không thay thế những dịch vụ đó.

## 3. “Phù hợp nền tảng” thực sự bao gồm những gì?

Một CPU chỉ hiểu lệnh thuộc ISA mà nó hỗ trợ; một hệ điều hành chỉ nạp được những loại tệp và giao diện chạy phù hợp; các thư viện và quy ước nhị phân phải tương thích với chương trình. Vì thế, nói rằng tệp đã “được biên dịch” là **chưa đủ** để khẳng định nó chạy được trên máy bất kỳ.

| Khía cạnh đích | Điều cần khớp | Ví dụ |
|---|---|---|
| **ISA/kiến trúc CPU** | Mã máy sử dụng bộ lệnh mà CPU có thể thực thi | x86-64 và AArch64 có mã lệnh khác nhau |
| **Tính năng CPU cụ thể** | Các phần mở rộng mà bản build yêu cầu phải được CPU hỗ trợ | Một binary dùng AVX2 không phù hợp với CPU x86-64 thiếu AVX2 |
| **ABI (Application Binary Interface)** | Cách gọi hàm, truyền tham số, trả kết quả, căn chỉnh dữ liệu, xử lý ký hiệu và các quy tắc giao tiếp ở mức nhị phân | Hai hệ điều hành cùng dùng x86-64 vẫn có thể dùng ABI khác |
| **Định dạng tệp thực thi** | Loader hiểu cách đọc các vùng lệnh, dữ liệu, ký hiệu, thư viện phụ thuộc | ELF, PE/COFF, Mach-O |
| **Hệ điều hành và giao diện hệ thống** | Chương trình dùng cơ chế khởi chạy, API, syscall và tài nguyên được hệ điều hành cung cấp | Linux, Windows, macOS |
| **Các thư viện/runtime cần thiết** | Phiên bản, ABI, đường dẫn nạp và phụ thuộc phải tương thích | Cần có thư viện chia sẻ tương ứng khi chạy |
| **Môi trường triển khai** | Quyền thực thi, cấu hình, kiến trúc máy chủ, chính sách bảo mật, tài nguyên | File đúng kiến trúc nhưng bị từ chối thực thi do quyền truy cập |

Ví dụ một số kết hợp đích thường gặp:

| Nền tảng | ISA điển hình | Định dạng file thực thi bản địa phổ biến |
|---|---|---|
| Linux trên x86-64 | x86-64 | ELF |
| Linux trên ARM 64-bit | AArch64 | ELF |
| Windows trên x86-64 | x86-64 | PE |
| macOS trên Apple Silicon | AArch64 | Mach-O |

**Tệp cùng định dạng chưa chắc chạy thay nhau được.** Hai ELF dành cho Linux có thể được xây dựng cho hai ISA khác nhau hoặc các ABI/thư viện khác nhau; loader phải đáp ứng toàn bộ điều kiện liên quan. Tương tự, cùng ISA x86-64 không làm tệp Windows PE trở thành chương trình Linux bản địa.

### 3.1. ISA khác ABI như thế nào?

- **ISA** là giao ước giữa phần mềm và CPU về các lệnh máy, thanh ghi, định dạng lệnh và hành vi kiến trúc.
- **ABI** là giao ước nhị phân giữa các thành phần phần mềm: gọi hàm như thế nào, thanh ghi nào được giữ lại, dữ liệu được bố trí ra sao, ký hiệu nào được xuất ra, cấu trúc tệp và giao diện hệ thống nào được sử dụng.

Chẳng hạn, một phép cộng dùng đúng lệnh x86-64 vẫn không đủ để biến một hàm được biên dịch theo quy ước gọi hàm của môi trường này thành hàm có thể dùng trực tiếp trong môi trường khác. Lệnh CPU là **một** phần của sự tương thích; ranh giới giữa thư viện và chương trình còn đòi hỏi ABI phù hợp.

### 3.2. “Target triple” và mô tả nền tảng đích

Nhiều toolchain diễn đạt đích biên dịch bằng một chuỗi thường được gọi là **target triple**, dù thực tế có thể gồm nhiều thành phần hơn ba trường. Ví dụ:

~~~text
x86_64-unknown-linux-gnu
aarch64-unknown-linux-gnu
x86_64-pc-windows-msvc
~~~

Những chuỗi này gợi ý **kiến trúc**, **nhà cung cấp/môi trường**, **hệ điều hành** và **môi trường ABI/toolchain** theo quy ước của một số hệ thống công cụ. Cú pháp chính xác và mức hỗ trợ tùy toolchain. Quan trọng hơn, target triple **không tự bảo đảm** rằng binary chạy trên mọi phiên bản OS, mọi CPU thuộc họ đó hoặc mọi phiên bản thư viện; các phụ thuộc và cờ lựa chọn tính năng CPU vẫn cần được kiểm tra.

## 4. Mã nguồn có thể di động, binary có thể không

Xét một chức năng trừu tượng: đọc các số nguyên từ đầu vào, tính tổng rồi ghi kết quả. Cùng một mô tả hành vi có thể được biên dịch trước thành nhiều tạo phẩm:

~~~mermaid
flowchart TD
    S["Một chương trình với cùng ngữ nghĩa"] --> T1["Build cho Linux x86-64"]
    S --> T2["Build cho Linux AArch64"]
    S --> T3["Build cho Windows x86-64"]
    T1 --> B1["Executable ELF / mã x86-64"]
    T2 --> B2["Executable ELF / mã AArch64"]
    T3 --> B3["Executable PE / mã x86-64"]
    B1 --> R1["Máy Linux x86-64 tương thích"]
    B2 --> R2["Máy Linux ARM64 tương thích"]
    B3 --> R3["Máy Windows x86-64 tương thích"]
~~~

Có thể nhìn thấy **một logic chương trình, nhiều sản phẩm nhị phân**. Cần phân biệt:

- **Tính di động của mã nguồn:** có thể chuyển hoặc biên dịch lại cho nền tảng khác với điều kiện mã nguồn và phụ thuộc của nó hỗ trợ nền tảng đó.
- **Tính di động của binary:** chính tệp đã tạo có thể chạy trên các môi trường tương thích **mà không cần biên dịch lại**.
- **Môi trường tương thích:** không chỉ là họ CPU, mà còn là định dạng tệp, ABI, OS, thư viện, tính năng CPU và các điều kiện chạy khác.

Nếu chương trình dùng API chỉ có trên một hệ điều hành, thay target của trình biên dịch **không tự làm API đó tồn tại** trên hệ khác. Đôi khi cần thay lớp giao tiếp nền tảng, dùng thư viện đa nền tảng hoặc cung cấp phần hiện thực riêng cho mỗi OS.

## 5. Build trên máy nào và chạy trên máy nào?

### 5.1. Native compilation

**Native compilation** ở đây là build trên một môi trường chủ (*host*) với đích tương thích môi trường đó. Ví dụ, build và chạy cùng trên Linux x86-64. Khái niệm “native” trong **native code** nhấn mạnh code phù hợp ISA/đích thực thi; còn **native build** nhấn mạnh quan hệ giữa host và target.

### 5.2. Cross-compilation

**Cross-compilation** là tạo mã cho **nền tảng khác với nơi đang chạy trình biên dịch**. Ví dụ, một máy build x86-64 tạo executable Linux AArch64 để triển khai lên máy chủ ARM64:

~~~text
Máy build: Linux x86-64
       |
       | cross-compiler + target libraries/sysroot
       v
Tạo phẩm: ELF cho Linux AArch64
       |
       v
Máy chạy: Linux AArch64
~~~

Để cross-compile thành công thường cần những phần phù hợp **đích**:

1. **Backend sinh mã** cho ISA đích, cùng cấu hình ABI thích hợp.
2. **Headers, SDK, sysroot hoặc metadata** mô tả môi trường đích nếu hệ thống build yêu cầu.
3. **Thư viện cho đích** và linker/toolchain có khả năng tạo định dạng đầu ra đúng.
4. Cơ chế quản lý các phụ thuộc có phần mã bản địa; chúng cũng cần được build hoặc cung cấp đúng kiến trúc.

Không phải mọi dự án đều cross-compile dễ dàng. Một bước build có thể cần **chạy** một chương trình phụ trợ vừa tạo; nếu chương trình đó dành cho ISA đích khác ISA host, không thể mặc nhiên chạy trực tiếp trên host. Cần tách công cụ chạy lúc build với chương trình chạy sau triển khai, hoặc dùng mô phỏng khi thích hợp.

### 5.3. Multi-target, multi-architecture

Một sản phẩm phân phối cho nhiều thiết bị thường tạo **nhiều bản build** và công bố chúng dưới các tên/nhãn nền tảng khác nhau. Một số hệ sinh thái hỗ trợ gói chứa nhiều lát mã máy (*multi-architecture/fat binary*) hoặc cơ chế chọn biến thể phù hợp khi cài đặt; đây là cách đóng gói **nhiều mã đích**, không có nghĩa một chuỗi lệnh máy duy nhất chạy được trên mọi ISA.

## 6. Biên dịch trước có loại bỏ “runtime” không?

**Không.** Biên dịch AOT quyết định **khi nào** việc tạo mã diễn ra; runtime mô tả **những gì diễn ra khi chương trình được nạp và thực thi**. Một binary được biên dịch AOT vẫn có thể cần:

- **OS loader** để nạp tệp, ánh xạ mã và dữ liệu, tạo tiến trình và bắt đầu luồng thực thi.
- **Thư viện hệ thống hoặc thư viện chia sẻ** cung cấp I/O, mạng, xử lý chuỗi, đồ họa hay chức năng khác.
- **Runtime library** để quản lý cấp phát, ngoại lệ, đồng bộ, các cấu trúc hỗ trợ hay thao tác do công cụ biên dịch sinh ra.
- **Bộ gom rác (garbage collector)** nếu mô hình quản lý bộ nhớ hoặc cách triển khai chương trình cần.
- **Tài nguyên và trạng thái động**: heap, stack, CPU cache, file descriptor, socket, tiến trình/luồng và dữ liệu đến từ người dùng.

Không phải chương trình nào cũng có đầy đủ những thành phần trên. Ví dụ, một ứng dụng không dùng garbage collector không cần chạy bộ gom rác chỉ vì nó được biên dịch; ngược lại, biên dịch sang native code **không chứng minh** ứng dụng không có GC.

Một binary **liên kết tĩnh** có thể giảm phụ thuộc vào một số shared libraries, nhưng vẫn phải tương tác với hệ điều hành, kiến trúc máy và môi trường đang chạy. Biên dịch trước **không** đồng nghĩa có thể bỏ qua hệ điều hành hoặc đem binary của Linux chạy như một executable Windows bản địa.

## 7. So sánh AOT với thông dịch và JIT

Có ba cách tiếp cận thường được đem so sánh ở mức **mô hình thực thi**:

| Khía cạnh | AOT tạo mã máy trước khi chạy | Thông dịch (*interpretation*) | Biên dịch khi chạy (*JIT*) |
|---|---|---|---|
| Thời điểm chuyển đổi chính | Trước khi chương trình/đoạn mã chạy | Bộ thông dịch đọc và thực hiện các thao tác từ biểu diễn đầu vào | Trong thời gian chương trình chạy |
| Dạng mã mà CPU thực thi trực tiếp | Mã máy đã tạo trước | Mã máy của chính bộ thông dịch, cùng phần mã bản địa hỗ trợ nếu có | Mã máy được JIT sinh ra, bên cạnh runtime |
| Đầu vào triển khai thường thấy | Binary bản địa cho một hoặc nhiều đích | Mã nguồn/bytecode và bộ thông dịch phù hợp | Bytecode/IR và runtime có JIT, hoặc hỗn hợp mã AOT/JIT |
| Chi phí khi khởi động | Có thể tránh bước JIT cho những phần đã biên dịch | Có chi phí khởi động bộ thông dịch; phụ thuộc cách hiện thực | Có thể có chi phí khởi tạo và biên dịch những đoạn mã cần chạy |
| Khả năng tối ưu theo hành vi thực tế | Dựa vào thông tin build, PGO hoặc những giả định có thể kiểm chứng | Phụ thuộc tối ưu của bộ thông dịch | Có thể quan sát dữ liệu chạy và chuyên biệt hóa các đoạn mã nóng |
| Điều kiện chạy | Binary phải tương thích đích | Cần môi trường thông dịch tương thích | Cần runtime hỗ trợ JIT trên môi trường đó |

Không thể kết luận đơn giản rằng “AOT luôn nhanh nhất” hoặc “JIT luôn tốn nhiều bộ nhớ nhất”. Kết quả phụ thuộc việc triển khai, thời gian khởi động, workload, thời gian chạy đủ dài để tối ưu phát huy hiệu quả, bộ nhớ, chất lượng trình biên dịch và môi trường vận hành.

Ngoài ra, các mô hình có thể **kết hợp**:

- Một hệ thống có thể **biên dịch mã nguồn thành bytecode trước khi chạy**, rồi thông dịch bytecode hoặc JIT nó khi chạy. Việc tạo bytecode trước **không tự đồng nghĩa** đã có mã máy bản địa dành cho CPU.
- Một runtime có thể đi kèm **thư viện nền tảng được AOT compile**, đồng thời tiếp tục thông dịch hoặc JIT những đoạn mã của ứng dụng.
- Một chương trình phần lớn được AOT compile vẫn có thể **nạp plugin, sinh mã hoặc dùng trình thông dịch** cho một phần chức năng lúc chạy.

Vì vậy, khi mô tả “phần mềm được biên dịch”, cần hỏi thêm: **biên dịch cái gì, thành dạng gì, vào thời điểm nào, để phần nào của hệ thống thực thi?**

## 8. Hiệu năng và các đánh đổi của AOT

### 8.1. Ưu điểm thường gặp

**Giảm công việc biên dịch khi khởi chạy.** Nếu mã đã được chuyển sang lệnh máy, runtime không phải dành thời gian biên dịch JIT chính phần mã đó ngay khi bắt đầu. Điều này có thể hỗ trợ hệ thống cần khởi động nhanh, chạy ngắn hoặc chạy nhiều lần.

**Kiểm soát tạo phẩm và mục tiêu triển khai.** Build có thể chọn ISA, mức hỗ trợ CPU, chế độ tối ưu, các thư viện và cách đóng gói. Nhà phát triển có thể kiểm tra binary trước khi phân phối và đảm bảo tạo phẩm gắn với một cấu hình đích được kiểm soát.

**Giảm nhu cầu sinh mã động.** Một số môi trường có quy tắc hạn chế tạo hoặc thực thi mã mới khi đang chạy. Với những phần đã được AOT compile, có thể giảm hoặc tránh nhu cầu JIT cho chúng, nhưng các quyền và chính sách khác vẫn phụ thuộc OS/runtime.

### 8.2. Chi phí và giới hạn

**Thời gian và tài nguyên build.** Tối ưu sâu, liên kết hoặc build nhiều đích có thể làm quá trình phát hành tốn thời gian và tài nguyên hơn.

**Nhiều tạo phẩm phải duy trì.** Sản phẩm cho x86-64, ARM64 và nhiều OS có thể cần quy trình build, kiểm thử và phân phối tương ứng.

**Thông tin lúc chạy chưa chắc đã biết.** JIT có thể dựa trên kiểu dữ liệu hoặc luồng thực thi thực tế để tối ưu các đoạn nóng. AOT cũng có thể dùng PGO hoặc tối ưu toàn chương trình, nhưng khó linh hoạt với thay đổi mà chưa được dự đoán ở thời điểm build.

**Giới hạn tương thích của mã sinh ra.** Nếu tối ưu cho tập lệnh quá mới, binary có thể không chạy trên CPU cũ. Nếu liên kết với một phiên bản thư viện/hệ điều hành cụ thể, một máy có cùng ISA vẫn có thể không chạy được.

### 8.3. Chọn tối ưu hóa theo mục tiêu đích

Hai chiến lược cần cân nhắc:

- **Tương thích rộng:** sinh mã cho mức tính năng CPU nền tảng mà tập thiết bị hỗ trợ; đổi lại có thể chưa khai thác hết các phần mở rộng mới.
- **Tối ưu cho máy/nhóm CPU cụ thể:** dùng tập lệnh nâng cao và lịch lệnh phù hợp để có cơ hội đạt hiệu năng tốt hơn; đổi lại phạm vi CPU chạy được có thể thu hẹp.

Một phương án khác là phân phối **nhiều biến thể mã** và chọn đường thực thi theo khả năng CPU, nếu toolchain và kiến trúc ứng dụng hỗ trợ. Trong mọi trường hợp, cần kiểm thử bằng workload và thiết bị thực tế: AOT tốt hay không còn phụ thuộc thuật toán, dữ liệu, bộ nhớ và I/O; chọn đúng ISA là điều kiện tương thích chứ không phải bảo đảm hiệu năng.

## 9. Tình huống thực tế: triển khai một dịch vụ trên hai loại máy chủ

Giả sử một dịch vụ xử lý yêu cầu mạng được phát triển một lần và cần triển khai trên **hai nhóm máy Linux**, một nhóm dùng x86-64, nhóm còn lại dùng AArch64. Chọn mô hình AOT tạo native executable.

**Bước 1 — Xác định đích.** Nhóm triển khai ghi nhận ISA, kiến trúc 64-bit, OS/ABI, bộ thư viện hệ thống và những tính năng CPU tối thiểu của hai nhóm máy.

**Bước 2 — Build hai sản phẩm.** Cùng logic nghiệp vụ được biên dịch thành hai executable tương ứng; mỗi sản phẩm được liên kết với các thư viện dành cho đích của nó. Các phụ thuộc có phần bản địa cũng được kiểm tra riêng.

**Bước 3 — Đóng gói.** Sản phẩm được phát hành theo nhãn nền tảng hoặc dưới dạng các biến thể trong một manifest đa kiến trúc. Nếu dùng container, **container chia sẻ kernel của máy chủ** theo mô hình triển khai thông dụng: container image không tự dịch lệnh x86-64 thành AArch64, và cũng không tự biến syscall Linux thành giao diện Windows.

**Bước 4 — Chạy và xác minh.** Trên mỗi máy, OS loader nạp executable tương thích và các thư viện cần thiết; tiến trình được khởi động, nhận kết nối mạng, cấp phát bộ nhớ và chạy mã máy đã biên dịch. Kiểm tra startup, xử lý request, bộ nhớ tiêu thụ và tải thực tế trên cả hai nhóm.

**Bước 5 — Điều tra lỗi nếu một nhóm không chạy.** Dựa vào lỗi, kiểm tra liệu đã phát hành sai kiến trúc, thiếu shared library, chọn CPU feature quá cao hoặc phụ thuộc hệ điều hành không phù hợp.

Tình huống này minh họa ranh giới trách nhiệm: **build** tạo mã cho từng đích; **triển khai** chọn đúng sản phẩm và chuẩn bị phụ thuộc; **runtime** thực thi các lệnh đã tạo trong môi trường được hệ điều hành cung cấp.

## 10. Vì sao binary biên dịch sẵn vẫn có thể không chạy?

| Dấu hiệu | Nguyên nhân có thể gặp | Hướng kiểm tra |
|---|---|---|
| OS báo không nhận dạng được tệp thực thi hoặc sai định dạng | ISA/định dạng executable không phù hợp; tệp không phải loại có thể chạy trực tiếp | Xác định kiến trúc CPU, định dạng tệp và OS đích |
| Bắt đầu chạy rồi gặp lỗi **illegal instruction** | Binary sử dụng lệnh/tính năng CPU mà máy thực tế không hỗ trợ; cũng có thể có lỗi nhảy vào vùng dữ liệu | Kiểm tra cờ biên dịch cho CPU, CPU feature và vị trí lệnh gây lỗi |
| Không tìm thấy shared library hoặc lỗi symbol | Thư viện thiếu, không đúng phiên bản, sai đường dẫn nạp hoặc ABI không tương thích | Kiểm tra danh sách thư viện cần lúc chạy và cách đóng gói |
| Chạy được trên một bản OS nhưng không chạy trên bản cũ hơn | API, thư viện hệ thống hoặc phiên bản ABI mới hơn yêu cầu | Xác nhận phiên bản OS/SDK tối thiểu và tương thích thư viện |
| Không được phép thực thi | Quyền file, chính sách bảo mật hoặc quy định của môi trường triển khai | Kiểm tra quyền và chính sách của hệ thống |
| Chạy được nhưng kết quả khác hoặc bị crash | Giả định phụ thuộc nền tảng: căn chỉnh dữ liệu, thứ tự byte, kích thước kiểu, race condition, hành vi phụ thuộc hệ thống | Kiểm thử đa nền tảng; kiểm tra giả định dữ liệu, đồng bộ và tương thích API |

Các công cụ đọc thông tin tệp nhị phân có thể hỗ trợ chẩn đoán, tùy hệ điều hành và toolchain. Ví dụ **file** và **readelf** thường được dùng để xem thông tin ELF trên Linux; **otool** để kiểm tra Mach-O trong hệ sinh thái Apple; **dumpbin** để đọc header của PE/COFF khi có môi trường công cụ phù hợp. Đây là công cụ **kiểm tra tạo phẩm**, không phải yêu cầu chung của mọi chương trình AOT.

### Những câu hỏi cần trả lời khi một build “đúng” nhưng chạy thất bại

1. Chương trình đang được chạy trên **OS và ISA nào**? CPU có đủ phần mở rộng lệnh mà binary đòi hỏi không?
2. Tạo phẩm hiện tại là **object file, executable, shared library hay bytecode**? Nó có phải định dạng loader mong đợi?
3. **ABI, quy ước gọi hàm, thư viện chia sẻ và phiên bản hệ thống** có phù hợp không?
4. Có nhầm giữa **host dùng để build** và **target dùng để chạy** hay không?
5. Runtime cần **cấu hình, tài nguyên, quyền hoặc dịch vụ** nào chưa sẵn có?

## 11. Tổng hợp cách tư duy về AOT trong runtime

~~~text
        ĐỊNH NGHĨA CHƯƠNG TRÌNH
                  |
     Biên dịch / tối ưu trước khi chạy
                  |
     Sinh mã phù hợp ISA + ABI + OS đích
                  |
         Liên kết và đóng gói
                  |
        Tạo phẩm để triển khai
                  |
  Loader / thư viện / tài nguyên lúc chạy
                  |
         CPU thực thi mã máy
~~~

Điểm cốt lõi của **biên dịch trước khi chạy** là **chuyển công việc tạo mã sang giai đoạn trước thực thi**. Điểm cốt lõi của **tạo mã phù hợp nền tảng** là xác định chính xác những yêu cầu về lệnh CPU, ABI, định dạng nhị phân, hệ điều hành và các phụ thuộc mà chương trình sẽ gặp.

Khi nghiên cứu runtime của bất kỳ phần mềm nào, hãy tách ba câu hỏi: **mã được tạo lúc nào; mã được tạo cho nền tảng nào; và hệ thống còn phải làm gì khi mã đó chạy?** Cách phân biệt này giúp giải thích vì sao cùng một chương trình có thể có nhiều bản build, vì sao một binary đã biên dịch vẫn cần runtime và vì sao sự tương thích của CPU không đủ để bảo đảm chương trình khởi chạy thành công.
