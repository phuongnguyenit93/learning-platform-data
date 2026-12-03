# Máy ảo thực thi bytecode và các dạng mã trung gian

Khi một ứng dụng chạy, bộ xử lý vật lý cuối cùng vẫn thực hiện **chỉ thị máy** của kiến trúc phần cứng. Tuy vậy, chương trình không nhất thiết phải được chuyển thẳng từ mã nguồn sang chỉ thị máy trước lúc phân phối. Một thiết kế phổ biến đưa chương trình qua **mã trung gian** và dùng **máy ảo thực thi** để hiểu, chuyển đổi hoặc tổ chức việc chạy mã đó.

Trong phạm vi **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này xem máy ảo, bytecode và các dạng biểu diễn trung gian như **các cơ chế thực thi phần mềm nói chung**. Đây không phải cơ chế dành riêng cho bất kỳ ngôn ngữ nào. Các ví dụ đều nhằm làm rõ kiến trúc; một runtime cụ thể có thể sử dụng một phần, tất cả hoặc những cơ chế khác.

Mục tiêu sau bài học là trả lời được: bytecode khác mã máy và mã nguồn thế nào, máy ảo thực thi bytecode ra sao, tại sao cần những dạng mã trung gian khác nhau, và diễn giải, JIT, AOT thay đổi con đường chạy chương trình như thế nào.

## 1. Vì sao tồn tại một lớp mã trung gian?

Xét hai con đường thực thi ở mức khái niệm:

~~~mermaid
flowchart LR
    subgraph Native["Đường đi có mã máy tạo trước khi chạy"]
        S1["Mã nguồn hoặc mô tả chương trình"] --> C1["Trình biên dịch"]
        C1 --> N["Mã máy cho nền tảng đích"]
        N --> OS1["OS / bộ nạp"]
        OS1 --> CPU1["CPU thực thi"]
    end
    subgraph Virtual["Đường đi qua mã trung gian"]
        S2["Mã nguồn hoặc đầu vào cấp cao"] --> C2["Bộ dịch / bộ biên dịch"]
        C2 --> B["Mã trung gian / bytecode"]
        B --> V["Máy ảo thực thi"]
        V --> CPU2["CPU thực thi mã máy của engine và/hoặc mã được tạo"]
    end
~~~

Con đường qua mã trung gian tạo thêm một ranh giới: **bên tạo chương trình** phát ra dạng biểu diễn đã thỏa thuận; **bên chạy chương trình** triển khai cách thực hiện các thao tác biểu diễn đó trên thiết bị thực tế.

Điều này có thể mang lại nhiều lợi ích:

- **Tách chương trình khỏi chi tiết CPU/OS:** cùng một định dạng mã trung gian có thể được runtime tương thích thực hiện trên nhiều nền tảng.
- **Dời một số quyết định tới lúc chạy:** máy ảo có thể chọn mã máy, tối ưu theo đặc điểm phần cứng, hoặc điều chỉnh dựa vào hành vi thực tế.
- **Thêm lớp quản lý thực thi:** runtime có thể cung cấp kiểm tra mã, quản lý bộ nhớ, hạn mức tài nguyên, theo dõi lỗi hoặc API của môi trường chủ.
- **Hỗ trợ phân phối và mở rộng:** chương trình, plugin hay quy tắc có thể được đóng gói dưới dạng trung gian mà môi trường chủ biết cách nạp.
- **Tạo điểm chung cho công cụ:** nhiều dạng đầu vào có thể cùng được hạ xuống một biểu diễn mà bộ tối ưu hoặc bộ máy thực thi hiểu.

Đây là **khả năng thiết kế**, không phải đặc tính tự động của mọi bytecode. Mã trung gian có thể bị ràng buộc phiên bản, định dạng dữ liệu, thư viện và cơ chế nền tảng; VM cũng có thể tạo thêm chi phí hoặc hạn chế.

## 2. Phân biệt mã nguồn, mã trung gian, bytecode và mã máy

| Khái niệm | Bản chất | Ai thường xử lý? | Lưu ý |
| --- | --- | --- | --- |
| **Mã nguồn** | Cách biểu diễn chương trình ở mức con người hoặc công cụ tạo mã có thể thao tác. | Parser, trình biên dịch, trình thông dịch. | Không nhất thiết được CPU hiểu trực tiếp. |
| **AST (cây cú pháp trừu tượng)** | Cấu trúc cây thể hiện quan hệ cú pháp và cấu trúc chương trình. | Parser, bộ phân tích, bộ chuyển đổi. | Có thể là một biểu diễn trung gian sớm; thường còn gần cấu trúc nguồn. |
| **IR (Intermediate Representation)** | Tên chung cho các dạng biểu diễn ở giữa các bước xử lý chương trình. | Trình biên dịch, bộ tối ưu, runtime, VM. | Có thể là cây, đồ thị, chuỗi lệnh hoặc dữ liệu dạng khác; không nhất thiết là một tệp chạy được. |
| **Bytecode** | Tập lệnh trừu tượng được mã hóa theo một định dạng cụ thể, thường để một VM/engine nạp hoặc thực thi. | Bộ nạp, bộ thông dịch, JIT, máy ảo. | Không bắt buộc mỗi lệnh đúng một byte; cấu trúc có thể là lệnh ngăn xếp, thanh ghi hay mô hình khác. |
| **Mã máy (native machine code)** | Chỉ thị thuộc tập lệnh của CPU đích, có thể được thực hiện trực tiếp trên CPU khi được nạp phù hợp. | Bộ nạp/OS, CPU. | Phụ thuộc kiến trúc CPU, định dạng chương trình, ABI và môi trường triển khai. |
| **Runtime / execution engine** | Phần mềm tạo điều kiện và cơ chế để chương trình chạy. | Ứng dụng hoặc môi trường chủ sử dụng. | Có thể chứa VM, thư viện, bộ cấp phát, bộ quản lý lỗi, bộ lập lịch; không phải runtime nào cũng có VM. |

**IR là phạm trù rộng hơn bytecode.** Bytecode là một *kiểu biểu diễn trung gian* hữu ích cho việc thực thi, trong khi IR còn bao gồm dạng chỉ dùng nội bộ khi tối ưu hóa hoặc sinh mã máy. Một bộ biên dịch có thể dùng nhiều IR liên tiếp; một máy ảo cũng có thể dịch bytecode sang IR riêng trước khi tạo mã máy.

Tên gọi “bytecode” bắt nguồn từ cách mã hóa nhỏ gọn của một số hệ thống đầu tiên, nhưng **không có quy tắc chung rằng một opcode luôn dài một byte**. Lệnh có thể có toán hạng độ dài biến đổi, bảng hằng số, offset nhảy, metadata kiểu hoặc định dạng nhị phân phức tạp.

## 3. Máy ảo thực thi là máy gì?

**Máy ảo thực thi chương trình** (*process virtual machine*, *language virtual machine* trong một số tài liệu) là phần mềm cung cấp một **mô hình máy trừu tượng** để chương trình chạy trên đó. Mô hình có thể quy định:

1. **Tập lệnh trừu tượng:** cách biểu diễn cộng, so sánh, rẽ nhánh, gọi hàm, tạo giá trị, truy cập bộ nhớ.
2. **Trạng thái thực thi:** con trỏ lệnh, ngăn xếp hoặc thanh ghi ảo, khung gọi hàm, vùng nhớ, bảng hàm hoặc module.
3. **Quy tắc ý nghĩa:** mỗi lệnh được phép thay đổi trạng thái nào, lỗi xảy ra khi nào, kết quả được biểu diễn ra sao.
4. **Cách gặp thế giới bên ngoài:** gọi thư viện và API của môi trường chủ, truy cập dữ liệu, đồng hồ, tệp hoặc mạng theo quyền được cấp.
5. **Vòng đời:** tải và xác thực đầu vào khi cần, khởi tạo, chạy, báo lỗi, trả kết quả và dọn dẹp.

Máy ảo **không phải một CPU vật lý thứ hai nằm trong ứng dụng**. Engine của VM cũng là phần mềm chạy bằng mã máy trên CPU thật. Tên “ảo” nói rằng chương trình được viết cho một **bộ quy tắc thực thi trừu tượng**, thay vì phụ thuộc trực tiếp vào tập lệnh máy của CPU đang chạy.

### 3.1. Các thành phần thường gặp

~~~mermaid
flowchart TD
    ART["Tệp hoặc module mã trung gian"] --> LOAD["Bộ nạp và phân giải phụ thuộc"]
    LOAD --> VERIFY["Kiểm tra định dạng / xác thực nếu có"]
    VERIFY --> EXEC["Bộ máy thực thi"]
    EXEC --> INTERP["Interpreter"]
    EXEC --> JIT["JIT compiler nếu có"]
    INTERP --> STATE["Trạng thái VM: frame, thanh ghi/ngăn xếp, heap"]
    JIT --> STATE
    STATE --> HOST["Thư viện runtime / Host API"]
    HOST --> OS["Hệ điều hành"]
    OS --> HW["CPU, RAM, thiết bị"]
~~~

Sơ đồ mô tả **các vai trò**, không áp đặt thứ tự hoặc sự hiện diện của từng thành phần. Có VM chỉ có interpreter; có engine vừa thông dịch vừa JIT; có VM sử dụng trình biên dịch AOT bên ngoài. Kiểm tra/verify có thể không tồn tại, hoặc tồn tại ở nhiều giai đoạn. Thành phần quản lý bộ nhớ và API môi trường chủ có thể nằm cùng engine.

### 3.2. Khác với máy ảo hệ thống

Cụm “máy ảo” còn có nghĩa **máy ảo hệ thống** chạy trên hypervisor: nó mô phỏng hoặc ảo hóa một máy tính, có thể khởi động một hệ điều hành khách với kernel, tiến trình và driver riêng.

| Máy ảo thực thi chương trình | Máy ảo hệ thống |
| --- | --- |
| Cung cấp tập lệnh, dữ liệu và API ở cấp chương trình/module. | Cung cấp tài nguyên máy tính ảo ở cấp hệ thống. |
| Thường tồn tại bên trong một tiến trình hoặc môi trường chủ. | Có thể chạy toàn bộ OS khách. |
| Ví dụ: engine đọc bytecode và thực hiện phép tính. | Ví dụ: một máy ảo chứa OS riêng đang chạy một dịch vụ. |
| Mục đích thường là tương thích, quản lý thực thi, phân phối hoặc tối ưu mã. | Mục đích thường là cô lập hệ thống, phân bổ hạ tầng, chạy hệ điều hành khác. |

Hai loại có thể kết hợp: một máy ảo hệ thống chạy OS khách; trong OS khách, một ứng dụng lại được chạy bởi VM thực thi bytecode.

## 4. Chuỗi chuyển đổi và thực thi từ chương trình đến CPU

Một pipeline phổ biến có những bước sau, dù thứ tự cụ thể tùy kiến trúc:

~~~mermaid
flowchart TD
    S["Mã nguồn / DSL / chương trình đầu vào"]
    P["Phân tích cú pháp và ý nghĩa"]
    H["IR mức cao / AST"]
    O["Hạ cấp và tối ưu tùy thiết kế"]
    I["IR mức thấp hoặc bytecode có thể phân phối"]
    L["Nạp, phân giải, kiểm tra tùy VM"]
    D{"Chiến lược thực thi"}
    IN["Diễn giải từng lệnh ảo"]
    J["JIT: tạo mã máy lúc chạy"]
    A["AOT: tạo mã máy trước lúc chạy"]
    CPU["CPU thực thi mã máy"]
    S --> P --> H --> O --> I --> L --> D
    D --> IN --> CPU
    D --> J --> CPU
    I -.->|"Một luồng AOT độc lập"| A --> CPU
~~~

Trên đường diễn giải, CPU thực hiện **mã máy của interpreter**; interpreter đọc opcode của chương trình ảo và thực hiện hành động tương ứng. Trên đường JIT, một phần bytecode được **biên dịch thành mã máy** trong quá trình chạy; CPU có thể thực thi phần mã mới đó. Trên đường AOT, việc sinh mã máy diễn ra trước thời điểm chạy phần chương trình cần thiết. Một hệ thống có thể phối hợp các con đường này.

Dù biểu đồ bắt đầu từ “mã nguồn”, hệ thống còn có thể nhận **bytecode từ mạng, từ một công cụ khác, hoặc được tạo động**. Có VM không biết mã nguồn ban đầu trông ra sao. Ngược lại, trình biên dịch native cũng dùng IR nội bộ, dù ứng dụng cuối cùng chạy không cần VM bytecode.

## 5. Bytecode trông như thế nào?

Không tồn tại một tập lệnh bytecode duy nhất. Hai kiểu thiết kế quen thuộc là **máy ngăn xếp (stack-based VM)** và **máy thanh ghi (register-based VM)**.

### 5.1. Ví dụ máy ngăn xếp

Giả sử ta muốn tính: **kết quả = (7 + 5) × 2**.

Một tập lệnh bytecode **giả định** có thể được ghi ở dạng dễ đọc:

~~~text
PUSH_CONST 7
PUSH_CONST 5
ADD
PUSH_CONST 2
MUL
STORE_LOCAL result
~~~

Máy ảo dùng **operand stack** để giữ các giá trị tạm. Quy ước ví dụ là lệnh ADD lấy hai giá trị trên đỉnh ngăn xếp, cộng rồi đẩy kết quả trở lại; tương tự với MUL.

| Bước | Lệnh | Ngăn xếp sau lệnh (đáy → đỉnh) | Ý nghĩa |
| --- | --- | --- | --- |
| 1 | PUSH_CONST 7 | [7] | Đưa hằng số 7 vào ngăn xếp. |
| 2 | PUSH_CONST 5 | [7, 5] | Đưa thêm 5. |
| 3 | ADD | [12] | Lấy 7 và 5, đẩy tổng 12. |
| 4 | PUSH_CONST 2 | [12, 2] | Đưa thêm 2. |
| 5 | MUL | [24] | Nhân, đẩy kết quả 24. |
| 6 | STORE_LOCAL result | [] | Lấy 24 ra khỏi ngăn xếp và lưu vào biến cục bộ. |

Giá trị cuối cùng của biến **result** là **24**. Cú pháp trên chỉ mô phỏng ý tưởng: tên opcode, cách xử lý kiểu dữ liệu, lỗi tràn số và cấu trúc ngăn xếp sẽ khác giữa các VM thực tế.

**Ưu điểm của kiểu ngăn xếp:** nhiều lệnh không cần mã hóa rõ ràng từng toán hạng vì chúng lấy dữ liệu từ đỉnh ngăn xếp. **Đánh đổi:** việc đọc một chuỗi lệnh có thể yêu cầu theo dõi liên tục trạng thái ngăn xếp; một số phép toán cần nhiều thao tác chuyển dữ liệu. Hiệu quả phụ thuộc định dạng lệnh, runtime và bộ tối ưu.

### 5.2. Cùng phép tính trên máy thanh ghi ảo

~~~text
LOAD_CONST r0, 7
LOAD_CONST r1, 5
ADD        r2, r0, r1
LOAD_CONST r3, 2
MUL        r4, r2, r3
STORE      result, r4
~~~

Ở đây **r0 ... r4** là **thanh ghi ảo** theo mô hình VM, không nhất thiết là thanh ghi vật lý của CPU. Toán hạng xuất hiện rõ trong lệnh; VM hoặc bộ sinh mã có thể ánh xạ chúng tới vị trí bộ nhớ hay thanh ghi máy phù hợp.

Cả hai dạng đều mô tả cùng phép tính. **Không thể kết luận kiểu VM nào nhanh hơn chỉ từ việc nó dùng ngăn xếp hay thanh ghi**: còn phụ thuộc chi phí giải mã lệnh, số lệnh, bộ nhớ, cache, cơ chế JIT và workload.

### 5.3. Những lệnh khác mà VM thường cần

Một chương trình hữu ích còn cần lệnh **đọc/ghi biến**, **so sánh**, **rẽ nhánh có điều kiện**, **nhảy**, **gọi/trả về từ hàm**, và có thể có **tạo đối tượng**, **truy cập bộ nhớ**, **xử lý ngoại lệ**, **gọi hàm của môi trường chủ**. Một số VM dùng hệ kiểu tĩnh với kiểm tra rõ ràng; một số mã hóa thao tác trên giá trị động; một số dựa trên bộ nhớ tuyến tính.

Bytecode chỉ là **ngôn ngữ chỉ thị trừu tượng của máy ảo đó**. Muốn hiểu chính xác tác dụng của opcode phải xem **đặc tả VM**, không suy từ tên gọi chung.

## 6. Máy ảo thực hiện một lệnh bytecode ra sao?

Một **interpreter** đơn giản có thể dùng chu trình *fetch → decode → execute*:

~~~text
state = create_vm_state(module)
while state.running:
    opcode, operands = fetch_next_instruction(state)
    check_or_decode_operands(opcode, operands)
    execute_semantics(opcode, operands, state)
~~~

Đây là **giả mã**, không phải mã thực thi trong một ngôn ngữ cụ thể. Trong triển khai thật, bộ thực thi có thể dùng bảng dispatch, threaded code, inline cache, bộ vi lệnh trung gian hoặc các cách tối ưu khác. Một opcode trừu tượng có thể mất nhiều chỉ thị CPU để hoàn thành. Chẳng hạn lệnh ADD có thể cần kiểm tra kiểu giá trị, phân biệt số nguyên và số thực, xử lý tràn hoặc gọi hàm hỗ trợ, tùy quy tắc của VM.

Mô hình trạng thái thường gồm:

- **Instruction pointer / program counter ảo:** chỉ vị trí lệnh tiếp theo trong chương trình ảo.
- **Operand stack hoặc thanh ghi ảo:** lưu giá trị tạm thời.
- **Call stack / frame:** theo dõi lời gọi, tham số, biến cục bộ, vị trí quay lại.
- **Heap / vùng dữ liệu:** chứa đối tượng và dữ liệu có vòng đời dài hơn một thao tác; có VM dùng GC, có VM quản lý vùng nhớ bằng cách khác.
- **Metadata:** bảng hằng số, chữ ký hàm, thông tin kiểu, phụ thuộc module, bảng ngoại lệ hoặc thông tin gỡ lỗi, tùy định dạng.
- **Trạng thái môi trường chủ:** những handle, quyền hoặc API giúp chương trình ảo giao tiếp với bên ngoài.

Các vùng nhớ logic của VM **không tự động trùng** với stack, thanh ghi hay heap theo cách tổ chức ở cấp CPU/OS. Một VM có thể lưu thanh ghi ảo trong mảng ở RAM; stack ảo cũng có thể là một vùng dữ liệu do engine tự cấp phát.

Khi chương trình gọi một hàm, VM có thể tạo frame mới, chuyển tham số và ghi địa chỉ trả về. Khi gặp nhánh, VM cập nhật con trỏ lệnh ảo. Khi cần I/O, VM thường chuyển qua thư viện hoặc **host API**; OS và driver mới quản lý truy cập phần cứng theo quyền tương ứng. Không có nghĩa mọi lệnh bytecode đều phải gọi OS.

## 7. Bốn chặng khi nạp và chuẩn bị bytecode

Định dạng bytecode nghiêm ngặt thường giúp engine kiểm tra trước một số lỗi. Các chặng điển hình:

1. **Đọc và giải mã:** nhận diện định dạng, phiên bản, danh sách hàm, opcode, hằng số và metadata.
2. **Kiểm tra cấu trúc/verify:** xác định lệnh hợp lệ, đích nhảy nằm trong phạm vi, stack không bị thiếu phần tử, quy tắc kiểu được giữ nếu VM yêu cầu. Có VM kiểm tra một phần khi nạp; có VM kiểm tra trong lúc chạy.
3. **Phân giải và liên kết:** tìm hàm, module, symbol, thư viện hoặc capability mà mã tham chiếu; một số liên kết chỉ xảy ra khi gọi lần đầu.
4. **Khởi tạo:** tạo trạng thái chương trình, vùng nhớ và biến, rồi chuyển quyền điều khiển tới điểm bắt đầu hoặc hàm được môi trường chủ gọi.

Không phải hệ thống nào cũng có đủ bốn bước dưới cùng tên gọi. Một VM cho mã đáng tin cậy có thể không cần trình kiểm tra kiểu; một engine nạp từng phần có thể chỉ phân giải một số thành phần lúc chạy; bộ nạp và linker có thể nằm ở các thư viện riêng.

Một chương trình **hợp lệ về bytecode** vẫn có thể thất bại vì phụ thuộc thiếu, kiểu dữ liệu lúc chạy không đúng, tài nguyên cạn hoặc API bị từ chối quyền. Ngược lại, lỗi “unknown opcode” hoặc “unsupported module version” thường phát sinh sớm tại chặng nạp/giải mã.

## 8. Interpreter, JIT và AOT: ba cách biến ý nghĩa thành thực thi

| Cơ chế | Khi nào chuyển đổi / thực hiện? | Cách CPU chạy chương trình | Chi phí và lợi ích có thể có |
| --- | --- | --- | --- |
| **Interpreter** | Trong lúc chạy, engine đọc và xử lý lệnh ảo. | CPU chạy mã máy của interpreter thực hiện ý nghĩa opcode. | Khởi động có thể gọn, dễ kiểm soát và quan sát; lặp lại dispatch có thể tốn chi phí. |
| **JIT (Just-In-Time)** | Biên dịch một phần mã trung gian thành mã máy trong lúc chạy. | CPU chạy mã máy vừa được tạo cho đoạn tương ứng. | Có thể tối ưu dựa trên thông tin lúc chạy; phải trả chi phí biên dịch, bộ nhớ và quản lý mã sinh ra. |
| **AOT (Ahead-Of-Time)** | Biên dịch trước thời điểm chạy đoạn mã cần thiết, thường trong bước build hoặc cài đặt. | CPU chạy mã máy đã tạo trước. | Giảm công việc biên dịch lúc chạy; mức tối ưu theo hành vi thực tế có thể hạn chế hơn. |

**Interpreter và JIT không loại trừ nhau.** Một runtime có thể thông dịch những đoạn chạy ít, ghi nhận tần suất hoặc kiểu giá trị, rồi JIT các đoạn thường xuyên được sử dụng. Một số engine còn dùng **nhiều tầng mã**: mã ít tối ưu tạo nhanh trước, mã được tối ưu mạnh hơn tạo sau nếu đáng giá. Hệ thống khác chỉ dùng interpreter hoặc chỉ dùng AOT.

### 8.1. JIT có thể tối ưu dựa trên điều gì?

Nếu một phép toán lặp đi lặp lại với cùng loại giá trị, JIT có thể tạo mã máy chuyên biệt cho trường hợp thường gặp. Các kỹ thuật khả dĩ gồm **inline lời gọi**, loại bỏ phép tính thừa, tối ưu kiểm tra kiểu hoặc cấp phát, và bố trí lại đường đi thực thi.

Một số runtime sử dụng **giả định có thể kiểm tra**: khi giả định vẫn đúng, mã tối ưu chạy; khi nó bị phá vỡ, runtime có thể chuyển về đường thực thi tổng quát hoặc **deoptimization**. Không phải JIT nào cũng sử dụng deoptimization và không thể đảm bảo một điểm tối ưu sẽ luôn nhanh hơn.

### 8.2. Những hiểu nhầm về thời gian chạy

- **“Bytecode luôn được thông dịch.”** Sai. Nó có thể được JIT hoặc AOT chuyển thành mã máy; cùng một chương trình có thể dùng nhiều chiến lược.
- **“JIT luôn nhanh hơn AOT.”** Sai. Kết quả phụ thuộc ứng dụng, profile thực tế, cách tối ưu, mục tiêu khởi động, giới hạn bộ nhớ và thời gian chạy.
- **“Dùng AOT tức không còn runtime.”** Chưa chắc. Mã AOT vẫn có thể cần thư viện runtime, xử lý lỗi, GC, API host hoặc hỗ trợ của OS.
- **“VM tạo ra chỉ thị vật lý mới.”** Sai. VM định nghĩa *chỉ thị trừu tượng*; interpreter và bộ sinh mã vẫn dùng khả năng của CPU thật.

## 9. Các dạng mã trung gian khác nhau phục vụ mục tiêu khác nhau

Trình biên dịch và runtime có thể dùng nhiều IR ở các cấp độ trừu tượng khác nhau:

| Dạng biểu diễn | Đặc điểm | Mục đích chính thường gặp |
| --- | --- | --- |
| **AST / biểu diễn cú pháp** | Cấu trúc dựa trên thành phần của chương trình như phép toán, khối, biểu thức, lời gọi. | Phân tích cấu trúc, kiểm tra quy tắc, biến đổi nguồn. |
| **IR mức cao (High-level IR)** | Giữ những khái niệm như hàm, đối tượng, phép toán có kiểu, control flow ở mức cao. | Phân tích ý nghĩa, biến đổi cấp cao, tối ưu độc lập CPU. |
| **IR luồng điều khiển / SSA** | Mô tả các khối cơ bản và quan hệ chuyển nhánh; SSA thường quy định mỗi biến trung gian được gán một lần theo hình thức. | Phân tích phụ thuộc dữ liệu, loại bỏ phép tính thừa, truyền hằng số, tối ưu control flow. |
| **IR mức thấp (Low-level IR)** | Thao tác gần máy hơn, chẳng hạn nạp/lưu, nhánh, gọi hàm, biểu diễn dữ liệu cụ thể. | Hạ cấp, chọn lệnh, phân bổ thanh ghi, sinh mã máy. |
| **Bytecode để chạy trên VM** | Tập lệnh ảo và định dạng đã được engine thỏa thuận. | Phân phối module, thông dịch, JIT/AOT, công cụ kiểm tra. |
| **Mã máy** | Chỉ thị CPU đích cùng quy ước nhị phân. | Thực thi trực tiếp trên CPU tương thích. |

Thứ tự này là **một cách phân loại**, không phải pipeline bắt buộc. Một dạng bytecode có thể gần mức cao hoặc mức thấp; một bộ JIT có thể biến bytecode thành SSA IR nội bộ trước khi tạo mã máy; trình biên dịch có thể bỏ qua vài cấp IR hoặc thêm nhiều cấp hơn.

### 9.1. Một ví dụ tối ưu hóa trong IR

Đoạn biểu diễn giả định:

~~~text
t0 = ADD_INT 7, 5
t1 = MUL_INT t0, 2
RETURN t1
~~~

Nếu ngữ nghĩa số nguyên của hệ thống cho phép, bộ tối ưu có thể tính trước:

~~~text
RETURN_CONST 24
~~~

Thay đổi này gọi là **constant folding**. Tuy nhiên, tối ưu đúng còn phải bảo toàn quy tắc về tràn số, ngoại lệ, độ chính xác, kiểu dữ liệu và các tác dụng phụ. Không được coi mọi phép biến đổi toán học là hợp lệ với mọi runtime.

### 9.2. IR không phải lúc nào cũng là định dạng phân phối

Một IR nội bộ có thể chứa con trỏ tới cấu trúc bộ nhớ của trình biên dịch, thông tin phân tích tạm thời hoặc các giả định dành cho một phiên bản engine. Nó **không nhất thiết có chuẩn lưu tệp, có thể tải trên máy khác hoặc có thể chạy bởi một VM công khai**.

Ngược lại, khi một định dạng bytecode được dùng để trao đổi giữa công cụ tạo mã và runtime, nó cần quy định rõ **cách mã hóa, ngữ nghĩa lệnh, xử lý lỗi, mô hình kiểu/bộ nhớ và tương thích phiên bản**. Một số định dạng còn được xác định bởi đặc tả mở; số khác là triển khai nội bộ có thể thay đổi bất cứ lúc nào.

## 10. Tính di động: “viết một lần, chạy nhiều nơi” có điều kiện

Bytecode có thể tách chương trình khỏi **một bộ chỉ thị CPU cụ thể**. Chẳng hạn, nếu có cùng định dạng và ngữ nghĩa bytecode, các engine cho nhiều kiến trúc CPU khác nhau có thể thực hiện cùng chương trình.

Tuy nhiên, để một module chạy được ở nơi khác, còn cần đáp ứng:

- **Phiên bản và tập tính năng:** VM đích phải hiểu opcode, định dạng module, cơ chế bộ nhớ và những extension mà module dùng.
- **Thư viện và host API:** những hàm được import hoặc thư viện runtime phải có mặt và tương thích.
- **Quyền và tài nguyên:** quyền mạng, tệp, đồng hồ, bộ nhớ, số luồng hoặc hạn mức phải đáp ứng nhu cầu chương trình.
- **Phụ thuộc nền tảng:** chương trình có thể giả định đường dẫn, mã hóa văn bản, kích thước dữ liệu, thứ tự byte, giao thức hay hành vi OS cụ thể.
- **Khả năng triển khai và tính đúng:** engine cần tuân thủ ngữ nghĩa của định dạng trong phần tính năng được hỗ trợ.

Vì thế, **cùng bytecode không đồng nghĩa cùng hành vi bên ngoài trong mọi môi trường**. Một phần tính toán thuần túy có thể cho kết quả giống nhau, trong khi đoạn mở tệp hoặc truy cập mạng có thể thành công ở nơi này và bị từ chối ở nơi khác.

Ví dụ minh họa những hướng thiết kế đã tồn tại gồm bytecode của một số VM ứng dụng, **Common Intermediate Language (CIL)** của hệ sinh thái .NET, **WebAssembly (Wasm)** cho một mô hình máy trừu tượng với các giao diện host phù hợp, và những định dạng bytecode nội bộ của trình thông dịch hoặc script engine. Chúng **không tương thích lẫn nhau chỉ vì cùng được gọi là bytecode**. Tên gọi ở đây để so sánh kiến trúc, không gắn bài học với một ngôn ngữ cụ thể.

## 11. Kiểm tra, sandbox và an toàn thực thi

Một lợi ích tiềm năng của VM là runtime có thể **kiểm soát những thao tác chương trình ảo được phép biểu diễn và thực hiện**. Nhưng mức độ an toàn phụ thuộc **đặc tả, triển khai và môi trường chủ**, không tự phát sinh từ việc dùng bytecode.

### 11.1. Verification giúp được điều gì?

Trong một VM có hệ kiểu và bộ kiểm tra bytecode, verification có thể phát hiện sớm lỗi như:

- Đích nhảy rơi vào vị trí không hợp lệ.
- Một nhánh tạo trạng thái ngăn xếp không tương thích với nhánh khác.
- Một opcode yêu cầu hai toán hạng nhưng đường thực thi chưa tạo đủ.
- Thao tác sử dụng kiểu dữ liệu trái với quy tắc của VM.

Các kiểm tra cụ thể khác nhau giữa VM. Verification **không có nghĩa** chương trình không còn lỗi logic, không vượt thời gian xử lý hay không truy cập dữ liệu nhạy cảm qua API được cấp quyền.

### 11.2. Sandbox giới hạn năng lực của chương trình

Một môi trường sandbox có thể chỉ cấp một tập **capability** như “đọc dữ liệu này” hoặc “gửi yêu cầu tới dịch vụ kia”. Những tác vụ khác không có API, handle hoặc quyền để thực hiện. VM còn có thể giới hạn **bộ nhớ, thời gian CPU, số lượng lệnh, lời gọi, thời gian chờ và recursion** theo thiết kế.

Tuy nhiên, sandbox có thể bị yếu đi nếu runtime cho phép **gọi mã native**, truy cập bộ nhớ không kiểm soát hoặc cung cấp host API quá rộng. Những giới hạn tài nguyên cũng phải được thực thi đúng; chương trình hợp lệ vẫn có thể tạo vòng lặp vô hạn, cạn bộ nhớ, hoặc kích hoạt lỗi của engine.

### 11.3. Tách ba loại an toàn

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **An toàn định dạng / kiểu** | Mã có tuân thủ ngữ nghĩa và cấu trúc mà VM cho phép? | Tránh nhảy vào opcode hỏng hoặc dùng sai kiểu theo quy định. |
| **An toàn bộ nhớ trong môi trường VM** | Một thao tác có vượt ranh giới vùng nhớ mà VM bảo vệ? | Kiểm tra chỉ số mảng, quyền truy cập vùng nhớ, quản lý lifetime. |
| **An toàn quyền truy cập hệ thống** | Chương trình có được phép đọc tệp hoặc gửi dữ liệu ra ngoài? | Sandbox, capability, quyền OS, chính sách ứng dụng. |

Một chương trình có thể **hợp lệ và an toàn bộ nhớ** nhưng vẫn thực hiện hành động không mong muốn nếu môi trường chủ cấp cho nó quyền quá rộng. An toàn thực tế cần kết hợp nhiều lớp.

## 12. Máy ảo nằm ở đâu trong chuỗi phần cứng – OS – runtime – ứng dụng?

~~~mermaid
flowchart TB
    APP["Ứng dụng / plugin dạng bytecode"]
    VM["VM và các dịch vụ runtime<br/>interpreter, JIT, bộ nhớ, host API"]
    OS["Hệ điều hành<br/>tiến trình, bộ nhớ, I/O, quyền"]
    HW["Phần cứng<br/>CPU, RAM, thiết bị"]
    APP --> VM
    VM -->|"Yêu cầu OS khi cần tài nguyên đặc quyền"| OS
    OS --> HW
    VM -.->|"Mã engine hoặc JIT được CPU thực hiện"| HW
~~~

Sơ đồ thể hiện **quan hệ trách nhiệm**, không phải chuỗi mà mọi chỉ thị phải truyền qua. CPU thực thi mã máy của engine hoặc mã máy do JIT/AOT sinh ra; khi cần I/O hoặc tài nguyên do OS kiểm soát, mã native bên dưới engine có thể gọi OS.

Có hai ngữ cảnh thực thi khác nhau:

1. **Chương trình bytecode (guest ở cấp chương trình):** nhìn thấy lệnh ảo, bộ nhớ logic, API hoặc capability mà VM cung cấp.
2. **VM/host ở cấp tiến trình:** bản thân nó là phần mềm chạy trên OS, chịu quyền tiến trình, giới hạn bộ nhớ, scheduling và các nguyên tắc phần cứng như mọi chương trình khác.

Khác biệt này giải thích vì sao một lỗi của chương trình ảo có thể được runtime bắt và báo lại, nhưng lỗi triển khai trong chính engine hoặc host API vẫn có thể làm hỏng tiến trình hoặc dẫn tới rủi ro bảo mật.

## 13. Các bối cảnh triển khai thực tế

| Bối cảnh | Vai trò của VM / bytecode | Điểm cần nhớ |
| --- | --- | --- |
| **Ứng dụng đóng gói với runtime** | Chương trình được phân phối dưới dạng module bytecode; runtime tương thích có sẵn hoặc đi cùng gói. | Khả năng chạy phụ thuộc phiên bản VM, thư viện và OS. |
| **Script/extension trong ứng dụng lớn** | Ứng dụng chủ nhúng engine để chạy quy tắc hoặc plugin do bên khác cung cấp. | Host API và quyền được cấp quyết định phạm vi truy cập của plugin. |
| **Engine trong trình duyệt** | Bộ máy thực thi có thể dùng bytecode/IR nội bộ rồi thông dịch/JIT các tác vụ do trang cung cấp. | Định dạng nội bộ có thể không phải chuẩn ổn định để người dùng phân phối. |
| **Định dạng module có đặc tả chạy trên nhiều host** | Nhiều runtime triển khai cùng tập lệnh trừu tượng; module import năng lực từ host. | Cần kiểm tra tập tính năng được hỗ trợ và API host thực tế. |
| **Trình biên dịch dùng IR nội bộ** | IR phục vụ tối ưu trước khi tạo tệp native; có thể không có VM tại thời điểm chạy. | Có IR không đồng nghĩa sản phẩm cuối cùng phụ thuộc interpreter. |
| **Hệ thống nhúng / giới hạn tài nguyên** | VM nhỏ có thể chạy luật hoặc chương trình ngắn trên firmware/OS tối giản. | Chi phí RAM, ROM, CPU và độ trễ phải được đánh giá theo thiết bị. |

Một ứng dụng có thể vừa chạy mã native vừa nhúng VM cho một phần logic. Đó là **mô hình lai**: đường nghiệp vụ, giao diện hoặc plugin đi qua VM, còn thư viện/hàm hệ thống thực thi bằng mã máy native. Lời gọi xuyên ranh giới (interop) cần quy ước về dữ liệu, ownership, lỗi và luồng.

## 14. Hiệu năng: những chi phí và cơ hội tối ưu

Chọn VM hay mô hình sinh mã ảnh hưởng nhiều thước đo. Không chỉ nhìn vào thời gian chạy một phép toán.

| Thước đo | Cơ chế ảnh hưởng | Câu hỏi nên đo |
| --- | --- | --- |
| **Thời gian khởi động** | Nạp module, verify, khởi tạo heap/runtime, sinh mã lúc khởi chạy. | Từ lúc yêu cầu đến khi ứng dụng sẵn sàng mất bao lâu? |
| **Tốc độ chạy ổn định** | Chi phí dispatch của interpreter hoặc chất lượng mã native từ JIT/AOT. | Sau warm-up, thông lượng và độ trễ ra sao? |
| **Chi phí warm-up** | JIT có thể cần thu thập thông tin, biên dịch và chuyển tầng. | Hiệu năng thay đổi trong những giây/phút đầu không? |
| **RAM và bộ nhớ mã** | Trạng thái VM, heap, metadata, cache mã máy, trình biên dịch JIT. | Mức sử dụng tối đa và áp lực bộ nhớ có phù hợp? |
| **Độ ổn định độ trễ** | Biên dịch JIT, GC nếu có, tải module và tác vụ nền. | Các yêu cầu đuôi dài có độ trễ bất thường không? |
| **Chi phí tương tác với host** | Chuyển đổi kiểu, sao chép dữ liệu, kiểm tra quyền, vượt qua ABI/API. | Phần nào tốn thời gian tại ranh giới VM và hệ thống? |
| **Khả năng quan sát** | Stack trace ảo, ánh xạ địa chỉ mã native với bytecode, profile, biểu tượng gỡ lỗi. | Có thể chỉ ra hàm và lệnh ảo gây chậm/lỗi không? |

Một chương trình nhỏ chạy một lần có thể hưởng lợi từ khởi động đơn giản của interpreter hoặc mã AOT. Một dịch vụ chạy lâu với đường xử lý lặp nhiều lần có thể tận dụng JIT. Một thiết bị hạn chế bộ nhớ có thể không phù hợp engine cần lưu nhiều tầng mã máy. **Kết luận hiệu năng phải dựa trên mục tiêu và đo đạc workload**, không chỉ nhãn “interpreter”, “JIT” hay “AOT”.

Đôi khi nút thắt nằm ở **I/O, mạng, khóa đồng bộ, dữ liệu lớn hoặc truy cập bộ nhớ**, nên việc thay cách chạy bytecode ít tác động tới tổng độ trễ. Cần tách thời gian biên dịch, thời gian chờ và thời gian thực thi thật khi đo.

## 15. Chẩn đoán lỗi qua ranh giới bytecode, VM và OS

Giả sử một plugin được nạp vào ứng dụng chủ, tính kết quả và ghi ra tệp. Những lỗi sau có thể xuất hiện tại các thời điểm khác nhau:

| Hiện tượng | Vị trí cần kiểm tra trước | Nguyên nhân thường gặp |
| --- | --- | --- |
| **Không nhận dạng được định dạng hoặc opcode** | Parser và bộ nạp bytecode. | Phiên bản module không tương thích, tệp hỏng, tính năng chưa được hỗ trợ. |
| **Verification thất bại** | Bộ kiểm tra / quy tắc kiểu và điều khiển của VM. | Đích nhảy sai, trạng thái stack không hợp lệ, vi phạm ràng buộc định dạng. |
| **Thiếu hàm hoặc module khi liên kết** | Dependency loader và resolver. | Thiếu import, tên symbol không khớp, host API không được cấp. |
| **Ngoại lệ khi chạy một lệnh** | Stack trace của VM, dữ liệu đầu vào, ngữ nghĩa opcode. | Chia cho 0, truy cập ngoài phạm vi, sai kiểu hoặc lỗi logic. |
| **Chậm ở lần chạy đầu nhưng nhanh hơn sau đó** | Profiler, JIT và giai đoạn warm-up. | Nạp mã, biên dịch hoặc tối ưu phát sinh chi phí ban đầu. |
| **Chạy lâu rồi tăng RAM** | Heap VM, GC nếu có, cache mã, tài nguyên host. | Dữ liệu còn được giữ, tăng cache, tài nguyên không được giải phóng. |
| **Ghi tệp thất bại dù bytecode hợp lệ** | Host API, quyền OS, đường dẫn và hệ thống tệp. | Thiếu quyền, thư mục không tồn tại, hết dung lượng, môi trường bị cô lập. |

Ví dụ lỗi **“module import không tìm thấy”** chưa chắc là “bytecode sai”. Bytecode có thể hợp lệ về định dạng nhưng yêu cầu một API mà host không cung cấp. Tương tự, **“out of memory”** có thể do heap VM đạt hạn mức, hoặc do tiến trình/OS cạn tài nguyên; cần xem thông báo cụ thể và đo tài nguyên ở cả hai lớp.

Cách điều tra hữu ích là: ghi lại **phiên bản định dạng và engine**, điểm tải/phân giải thất bại, **stack trace hoặc offset lệnh ảo**, thông tin module/import, **quyền và giới hạn của host**, cùng số liệu CPU/RAM và I/O khi lỗi xảy ra. Nếu có JIT, lưu cả thông tin chế độ chạy hoặc mức tối ưu để so sánh khi cần.

## 16. Những nhầm lẫn cần tránh

**“Bytecode chỉ là mã máy nén lại.”** Không đúng. Bytecode quy định *tập lệnh trừu tượng* của một VM, có thể khác hẳn chỉ thị của CPU. Việc mã hóa gọn hay dài là một lựa chọn độc lập với ý nghĩa thực thi.

**“IR và bytecode là hai công nghệ đối lập.”** Không đúng. Bytecode là một dạng IR; ngoài bytecode còn có nhiều IR phục vụ phân tích và tối ưu mà không phải định dạng thực thi trực tiếp.

**“Có bytecode thì chắc chắn phải có JIT.”** Không đúng. Interpreter đủ để chạy nhiều thiết kế; JIT là một chiến lược tùy chọn. Cũng có thể biên dịch bytecode thành mã máy trước khi chạy.

**“Có VM tức chương trình đã được cô lập an toàn.”** Không đúng. VM chỉ đặt nền tảng để kiểm tra hoặc giới hạn. Mức cô lập phụ thuộc cách triển khai và những năng lực host/OS cho phép.

**“Bytecode luôn độc lập với nền tảng.”** Không hoàn toàn. Định dạng có thể độc lập CPU, nhưng module vẫn có thể phụ thuộc phiên bản engine, API host, thư viện, quyền và đặc tính OS.

**“Máy ảo thực thi bytecode là hypervisor.”** Không đúng. Hypervisor tạo và quản lý máy ảo hệ thống. VM trong bài học vận hành một mô hình chương trình và thường chạy như phần mềm trên OS.

**“Runtime và VM là một.”** Không đúng. Runtime có thể chứa VM, nhưng còn có thể chứa thư viện, bộ quản lý tài nguyên, cơ chế thực thi không có bytecode và các dịch vụ ứng dụng cần khi chạy.

## 17. Bài tập tư duy: từ định dạng lệnh tới hành vi thực tế

### Tình huống A: hai thiết bị có CPU khác nhau

Một module bytecode tính tổng dữ liệu có thể chạy trên thiết bị A và B, nhưng phải có engine triển khai cùng ngữ nghĩa lệnh trên cả hai. Nếu module cần một host API không tồn tại ở B, chương trình vẫn có thể thất bại dù **định dạng bytecode được hỗ trợ**.

Câu hỏi tự kiểm tra: **Tính tương thích CPU, tính tương thích bytecode và tính tương thích host API khác nhau ở đâu?**

### Tình huống B: phiên bản mới thêm opcode

Nhà phát triển thêm lệnh **VECTOR_ADD** vào VM và trình biên dịch mới bắt đầu phát ra opcode đó. Runtime cũ có thể không hiểu module mới. Để bảo toàn tương thích, hệ thống cần chiến lược như yêu cầu phiên bản tối thiểu, khai báo tính năng, fallback qua lệnh cũ hoặc nâng cấp engine.

Câu hỏi tự kiểm tra: **Vì sao việc “cùng chạy một VM” chưa đủ chứng minh hai bản runtime luôn hiểu cùng module?**

### Tình huống C: dịch vụ chạy nhanh sau khi khởi động một lúc

Ứng dụng xử lý yêu cầu lặp lại. Trong giai đoạn đầu, interpreter xử lý nhiều lệnh; sau đó JIT tạo mã máy tối ưu cho đường nóng. Hiện tượng xử lý nhanh lên có thể do JIT, nhưng cũng có thể do cache dữ liệu, kết nối mạng hoặc bộ nhớ đã được làm nóng.

Câu hỏi tự kiểm tra: **Cần đo gì để phân biệt tác động của JIT với cache và I/O?**

### Tình huống D: bytecode hợp lệ nhưng mất quyền ghi

VM nạp và verify module thành công. Khi chương trình gọi API ghi tệp, host/OS từ chối quyền. Việc kiểm tra lệnh và kiểu dữ liệu của VM không thể thay cho chính sách quyền đối với tệp.

Câu hỏi tự kiểm tra: **Lỗi thuộc giai đoạn nạp, ngữ nghĩa chương trình hay ranh giới tài nguyên của môi trường chủ?**

## 18. Ghi nhớ

**Máy ảo thực thi bytecode** là phần mềm hiện thực một máy trừu tượng cho chương trình: nó nhận biểu diễn lệnh trung gian, quản lý trạng thái thực thi và chuyển các thao tác của chương trình thành hoạt động mà CPU thật có thể thực hiện. Engine có thể **diễn giải, JIT hoặc sử dụng mã đã AOT**; không có chiến lược duy nhất cho mọi runtime.

**Mã trung gian (IR)** là phạm trù rộng hơn bytecode, phục vụ nhiều công đoạn từ phân tích cú pháp, tối ưu, hạ cấp đến tạo mã. **Bytecode** là một dạng IR được thiết kế để VM/engine nạp và thực thi hoặc làm đầu vào cho bước biên dịch tiếp theo.

Khi đánh giá một runtime độc lập với ngôn ngữ lập trình, hãy hỏi rõ: **định dạng nào được nạp, VM bảo đảm ngữ nghĩa và an toàn đến đâu, mã được thực thi theo chiến lược nào, API host nào khả dụng, và hệ điều hành/phần cứng cung cấp những tài nguyên gì?** Năm câu hỏi này giúp phân biệt chính xác vai trò của bytecode, VM, runtime, OS và CPU.
