# Thông dịch mã nguồn hoặc biểu diễn trung gian

> **Chương:** Mô hình thực thi  
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với cú pháp hoặc hệ sinh thái của một ngôn ngữ lập trình. Bài học xem xét cách một chương trình được thực thi khi **bộ thông dịch đọc và thực hiện ý nghĩa của mã nguồn, cây cú pháp hoặc biểu diễn trung gian (IR)**.

## 1. Vấn đề: từ một biểu diễn đến hành vi chạy

Để chạy một chương trình, hệ thống cần biết **thao tác nào được thực hiện tiếp**, **thao tác đó dùng dữ liệu gì**, **làm thay đổi trạng thái nào**, và **kết quả hay lỗi được trả về đâu**. Một cách là chuyển chương trình thành mã máy để bộ xử lý thực thi. Một cách khác là dùng **bộ thông dịch (interpreter)**: một chương trình hoặc thành phần thực thi khác đọc biểu diễn của chương trình cần chạy, xác định ý nghĩa từng cấu trúc/lệnh rồi thực hiện hành vi tương ứng.

Khi gặp phép cộng hai giá trị, bộ thông dịch có thể lấy các toán hạng, áp dụng quy tắc cộng đã định và trả kết quả mà không cần tạo ra một đoạn mã máy riêng cho phép cộng đó. Tuy nhiên, **bản thân bộ thông dịch vẫn phải được thực thi** trên một cơ chế bên dưới, thường là CPU chạy mã của bộ thông dịch.

Sau bài học, bạn cần:

1. Phân biệt thông dịch mã nguồn, thông dịch cây cú pháp và thông dịch IR/bytecode.
2. Giải thích được vì sao **biên dịch** và **thông dịch** có thể cùng xuất hiện trong một đường thực thi.
3. Mô phỏng trạng thái của một máy thông dịch: vị trí lệnh, ngăn xếp giá trị, biến và đầu ra.
4. Phân tích đánh đổi về chi phí khởi động, tốc độ chạy, di động, gỡ lỗi và bảo vệ tài nguyên.
5. Dùng cùng bộ câu hỏi này để khảo sát các loại chương trình, ứng dụng và runtime khác nhau.

## 2. Những thuật ngữ cần thống nhất

| Thuật ngữ | Bản chất | Không nên đồng nhất với |
|---|---|---|
| **Mã nguồn (source code)** | Biểu diễn đầu vào theo cú pháp của một ngôn ngữ hoặc bộ quy tắc | Chỉ thị máy mà CPU trực tiếp hiểu |
| **Thông dịch (interpretation)** | Thực thi ý nghĩa của một biểu diễn bằng cơ chế đánh giá hoặc điều phối thao tác | Đọc tuần tự từng dòng văn bản thô |
| **Bộ thông dịch (interpreter)** | Thành phần triển khai quy tắc đánh giá/thực thi biểu diễn chương trình | Toàn bộ runtime system hoặc hệ điều hành |
| **Phân tích cú pháp (parsing)** | Chuyển đầu vào thành cấu trúc có thể hiểu và kiểm tra | Thực thi hành vi của chương trình |
| **AST (abstract syntax tree)** | Cây mô tả các cấu trúc có ý nghĩa, như phép toán, biểu thức, lời gọi | Dãy chỉ thị máy |
| **IR (intermediate representation)** | Dạng biểu diễn phục vụ phân tích, chuyển đổi, tối ưu hoặc thực thi tiếp | Mọi IR đều tự chạy được |
| **Bytecode** | Dãy lệnh trừu tượng cho một máy thực thi được định nghĩa trước | Mã máy của CPU vật lý |
| **Máy ảo thực thi (virtual machine)** | Máy/môi trường trừu tượng có mô hình lệnh, trạng thái và quy tắc thực thi | Luôn là VM hệ điều hành hoặc luôn có sandbox |
| **Runtime system** | Các cơ chế hỗ trợ chương trình đang chạy, tùy nền tảng | Bắt buộc có bytecode, JIT hoặc thu gom rác |

**Thông dịch** nói về *cách chương trình được thực thi*. **IR** nói về *cách chương trình được biểu diễn để xử lý tiếp*. Chúng có quan hệ, nhưng không phải cùng một khái niệm.

Trong module **RUNTIME_FUNDAMENTALS**, chúng ta học cơ chế runtime của phần mềm nói chung. Vì vậy ví dụ dùng mã giả và máy thực thi trừu tượng; các tên cú pháp, API và đặc điểm riêng của ngôn ngữ chỉ là cách hiện thực, không phải quy luật chung.

## 3. Các đường đi có thể từ mã nguồn đến thực thi

~~~mermaid
flowchart TD
    SOURCE["Mã nguồn"] --> PARSE["Phân tích cú pháp"]
    SOURCE -. "Phân tích tăng dần" .-> DIRECT["Thông dịch trực tiếp"]
    PARSE --> AST["AST / cấu trúc chương trình"]
    AST --> WALK["Thông dịch AST"]
    AST --> LOWER["Chuyển đổi biểu diễn"]
    LOWER --> IR["IR / bytecode"]
    IR --> IV["Thông dịch IR"]
    IR --> COMP["Biên dịch thành mã máy"]
    COMP --> NATIVE["CPU thực thi mã máy"]
    DIRECT --> BEHAVIOR["Hành vi chương trình"]
    WALK --> BEHAVIOR
    IV --> BEHAVIOR
    NATIVE --> BEHAVIOR
~~~

Sơ đồ thể hiện các **lộ trình có thể có**, không phải mọi chương trình đều phải đi qua tất cả các giai đoạn:

- **Thông dịch nguồn:** đọc và phân tích cấu trúc nguồn khi cần rồi thực hiện hành vi. Có thể phân tích trước một phần, phân tích tăng dần hoặc lưu kết quả đã phân tích.
- **Thông dịch AST:** đọc cấu trúc cây đã phân tích, đánh giá các nút theo ngữ nghĩa, cập nhật trạng thái và tạo hiệu ứng bên ngoài.
- **Thông dịch IR/bytecode:** xử lý các lệnh hay toán tử trung gian trên một máy trừu tượng, thường bằng vòng lặp lấy lệnh–phân loại–thực thi.
- **Biên dịch thành mã máy:** chuyển biểu diễn sang chỉ thị phù hợp với bộ xử lý mục tiêu; có thể xảy ra trước khi chương trình chạy hoặc trong lúc chạy.

Một hệ thống có thể **biên dịch mã nguồn thành bytecode, thông dịch bytecode, rồi biên dịch động một số đoạn chạy thường xuyên**. Do đó không nên gắn một nhãn “chỉ biên dịch” hoặc “chỉ thông dịch” cho một ngôn ngữ hay sản phẩm nếu chưa khảo sát triển khai thực tế.

## 4. Thông dịch mã nguồn và AST

Xét chương trình giả định:

~~~text
gán total = 2 + 3
hiển_thị total
~~~

Đây là mã giả, không được ràng buộc vào cú pháp của bất kỳ ngôn ngữ cụ thể nào. Sau khi phân tích cú pháp, chương trình có thể được biểu diễn như sau:

~~~mermaid
flowchart TD
    P["Chương trình"] --> ASSIGN["Gán: total"]
    P --> PRINT["Hiển thị"]
    ASSIGN --> ADD["Cộng"]
    ADD --> L["Hằng số 2"]
    ADD --> R["Hằng số 3"]
    PRINT --> READ["Đọc biến total"]
~~~

Một **AST interpreter** có thể:

1. Đọc nút gán và yêu cầu đánh giá biểu thức bên phải.
2. Đọc nút cộng, đánh giá các toán hạng, nhận giá trị 5.
3. Lưu liên kết **total → 5** vào môi trường biến.
4. Đọc nút hiển thị, tìm giá trị của **total**.
5. Yêu cầu môi trường đầu ra hiển thị giá trị **5**.

Mã giả diễn giải các biểu thức:

~~~text
ĐÁNH_GIÁ(biểu_thức, môi_trường):
    nếu loại là HẰNG_SỐ:
        trả về giá_trị

    nếu loại là ĐỌC_BIẾN:
        nếu biến chưa được định nghĩa:
            báo lỗi
        trả về môi_trường[tên_biến]

    nếu loại là CỘNG:
        trái = ĐÁNH_GIÁ(toán_hạng_trái, môi_trường)
        phải = ĐÁNH_GIÁ(toán_hạng_phải, môi_trường)
        trả về CỘNG_THEO_NGỮ_NGHĨA(trái, phải)

    báo lỗi "cấu trúc không được hỗ trợ"
~~~

**CỘNG_THEO_NGỮ_NGHĨA** là quy tắc được định nghĩa cho mô hình chương trình, có thể gồm kiểm tra kiểu hoặc quy tắc tràn số. Không nên mặc định ngữ nghĩa phép cộng của một ngôn ngữ cụ thể áp dụng cho mọi runtime.

Tương tự, việc đánh giá toán hạng trái trước phải trong mã giả là **quy ước của ví dụ**. Một hệ thống thực tế phải tôn trọng thứ tự đánh giá do ngữ nghĩa của ngôn ngữ/mô hình đó định nghĩa, đặc biệt khi có tác dụng phụ.

### Thông dịch “trực tiếp” có thực sự đọc từng dòng không?

Không bắt buộc. Một interpreter có thể nhận diện token, biểu thức hoặc cấu trúc theo yêu cầu, hoặc đọc toàn bộ nguồn để tạo cây trước khi thực thi. Mã nguồn có thể có nhiều cấu trúc trên một dòng hoặc một biểu thức trải qua nhiều dòng. Ranh giới dòng là chi tiết cú pháp; **đơn vị thực thi thực tế là cấu trúc có ngữ nghĩa** mà bộ thông dịch nhận diện.

## 5. Thông dịch biểu diễn trung gian: ví dụ máy bytecode

Cùng chương trình trên có thể được hạ thành bộ lệnh của một **máy ngăn xếp trừu tượng (stack-based VM)**:

~~~text
0  PUSH_CONST 2
1  PUSH_CONST 3
2  ADD
3  STORE total
4  LOAD total
5  PRINT
6  HALT
~~~

Đây là **tập lệnh tự định nghĩa để học**, không phải bytecode chuẩn của một hệ sinh thái.

| Lệnh | Quy tắc thực thi |
|---|---|
| **PUSH_CONST x** | Đẩy giá trị x lên ngăn xếp |
| **ADD** | Lấy toán hạng phải ra trước, toán hạng trái ra sau, cộng theo ngữ nghĩa đã định rồi đẩy kết quả vào stack |
| **STORE name** | Lấy đỉnh stack và ghi vào biến name |
| **LOAD name** | Tìm biến name rồi đẩy giá trị lên stack |
| **PRINT** | Lấy đỉnh stack, yêu cầu ghi giá trị ra đầu ra |
| **HALT** | Kết thúc phiên thực thi chương trình |

Máy của ví dụ giữ bốn thành phần:

- **pc:** chỉ số của lệnh bytecode sắp được thực thi; đây là program counter **của máy ảo trừu tượng**, không đồng nghĩa thanh ghi chỉ thị của CPU vật lý.
- **stack:** ngăn xếp lưu các giá trị trung gian.
- **env:** bảng tên biến → giá trị.
- **output:** tập hợp các giá trị đã được yêu cầu xuất.

Trạng thái khởi tạo là **pc = 0**, **stack = []**, **env = {}**, **output = []**.

### Bảng diễn tiến từng lệnh

| pc trước lệnh | Lệnh | stack sau lệnh | env sau lệnh | output |
|---:|---|---|---|---|
| 0 | PUSH_CONST 2 | [2] | {} | [] |
| 1 | PUSH_CONST 3 | [2, 3] | {} | [] |
| 2 | ADD | [5] | {} | [] |
| 3 | STORE total | [] | {total: 5} | [] |
| 4 | LOAD total | [5] | {total: 5} | [] |
| 5 | PRINT | [] | {total: 5} | [5] |
| 6 | HALT | [] | {total: 5} | [5] |

Với các lệnh thông thường, pc tăng một. Với lệnh rẽ nhánh, pc có thể thay đổi đến vị trí khác. Khi gặp HALT, phiên thực thi kết thúc.

### Vòng lặp lấy lệnh và thực hiện (dispatch loop)

~~~text
pc = 0
stack = []
env = {}

lặp:
    nếu pc không chỉ đến lệnh hợp lệ:
        báo lỗi "vị trí lệnh không hợp lệ"

    instruction = chương_trình[pc]

    nếu instruction là PUSH_CONST(x):
        stack.push(x)
        pc = pc + 1

    nếu instruction là ADD:
        yêu_cầu_stack_có_ít_nhất(2)
        phải = stack.pop()
        trái = stack.pop()
        stack.push(CỘNG_THEO_NGỮ_NGHĨA(trái, phải))
        pc = pc + 1

    nếu instruction là STORE(name):
        yêu_cầu_stack_có_ít_nhất(1)
        env[name] = stack.pop()
        pc = pc + 1

    nếu instruction là LOAD(name):
        yêu_cầu_biến_tồn_tại(name)
        stack.push(env[name])
        pc = pc + 1

    nếu instruction là PRINT:
        yêu_cầu_stack_có_ít_nhất(1)
        ghi_đầu_ra(stack.pop())
        pc = pc + 1

    nếu instruction là HALT:
        kết_thúc()

    nếu instruction không hợp lệ:
        báo lỗi "opcode không hỗ trợ"
~~~

Mã giả trên mô tả **cơ chế chung**. Triển khai thật còn cần định nghĩa chính xác kiểu dữ liệu, lỗi, thao tác I/O, chính sách hủy tác vụ, giới hạn tài nguyên và trạng thái còn lại khi một lệnh thất bại.

### Mở rộng sang rẽ nhánh, vòng lặp và hàm

- **JUMP k:** chuyển pc đến lệnh k; một bước nhảy ngược có thể tham gia tạo vòng lặp.
- **JUMP_IF_FALSE k:** lấy hoặc đọc giá trị điều kiện theo quy ước, rồi lựa chọn pc tiếp theo.
- **CALL:** thiết lập ngữ cảnh lời gọi, có thể gồm tham số, biến cục bộ, địa chỉ quay về.
- **RETURN:** lấy kết quả nếu có, khôi phục ngữ cảnh gọi trước và tiếp tục.

Máy dùng **stack** có thể lưu toán hạng trên ngăn xếp; máy dùng **thanh ghi ảo** có thể dùng lệnh như **ADD r3, r1, r2**. Không phải mọi bộ thông dịch đều thao tác push/pop. Cách lưu khung gọi và giá trị còn phụ thuộc ngữ nghĩa và chiến lược triển khai của VM.

## 6. Phân biệt các dạng biểu diễn

**Biểu diễn trung gian (IR)** là khái niệm rộng. AST có thể được xem là một biểu diễn trung gian của mã nguồn, nhưng thường được phân biệt với IR dạng lệnh vì cấu trúc và mục đích sử dụng khác nhau.

| Khía cạnh | Thông dịch nguồn / phân tích tăng dần | Thông dịch AST | Thông dịch bytecode/IR dạng lệnh |
|---|---|---|---|
| Đầu vào trực tiếp | Văn bản hoặc cấu trúc được nhận diện dần | Cây biểu diễn chương trình | Lệnh trừu tượng/đồ thị IR |
| Chuẩn bị | Có thể phân tích tăng dần | Phân tích tạo cây | Phân tích và chuyển đổi sang IR |
| Đơn vị thực thi | Cấu trúc nguồn đã nhận diện | Nút AST | Opcode/toán tử/khối IR |
| Trạng thái tiêu biểu | Vị trí nguồn, môi trường biến | Cây, môi trường và ngữ cảnh đánh giá | pc, stack hoặc thanh ghi ảo, khung gọi |
| Thuận lợi có thể có | Linh hoạt với đầu vào ngắn, ngôn ngữ nhỏ | Gần với cấu trúc nguồn, dễ giải thích | Gọn, lưu kết quả phân tích, dễ tổ chức dispatch |
| Chi phí có thể có | Phân tích lặp lại nếu không lưu kết quả | Truy cập nút cây và dispatch theo loại nút | Tạo IR, kiểm tra IR và ánh xạ về nguồn |

Không có lựa chọn nào **mặc nhiên nhanh hơn** trên mọi công việc. Chi phí chuẩn bị, tải CPU, cache, cấu trúc dữ liệu và lượng công việc quyết định kết quả.

Một số IR được thiết kế chủ yếu cho **phân tích và tối ưu** — chẳng hạn các phép gán dạng ba địa chỉ hoặc SSA — chứ không trực tiếp là bytecode có thể dispatch. Muốn diễn giải một IR như vậy, ta vẫn phải định nghĩa đầy đủ **ngữ nghĩa và cơ chế thực thi của nó**. Ngược lại, bytecode cho một VM thường có tập lệnh và quy tắc chuyển trạng thái rõ ràng để thực thi.

## 7. Thông dịch và biên dịch có thể kết hợp

**Biên dịch** là chuyển một biểu diễn chương trình sang biểu diễn khác. **Thông dịch** là thực hiện ngữ nghĩa của một biểu diễn bằng một bộ diễn giải đang chạy.

| Mô hình | Đường đi tiêu biểu | Điểm cần hiểu |
|---|---|---|
| Thông dịch trực tiếp | Nguồn → phân tích/đánh giá → hành vi | Có thể phân tích trước một phần hoặc tăng dần |
| Thông dịch AST | Nguồn → AST → đánh giá cây | Có bước phân tích nhưng không cần tạo mã máy cho từng cấu trúc |
| Biên dịch bytecode rồi thông dịch | Nguồn → bytecode → VM thông dịch | Vừa có **biên dịch**, vừa có **thông dịch** |
| Biên dịch trước khi chạy (AOT) | Nguồn/IR → mã máy → CPU | Ứng dụng vẫn có thể cần runtime và dịch vụ của môi trường |
| Biên dịch trong lúc chạy (JIT) | IR/bytecode → mã máy lúc runtime | Có thể tối ưu đoạn chạy thường xuyên, với chi phí biên dịch phát sinh |
| Kết hợp | Một số đoạn được thông dịch, một số đoạn được biên dịch | Chiến lược có thể thay đổi theo giai đoạn và mức tải |

~~~mermaid
flowchart LR
    A["Nguồn"] --> B["Phân tích"]
    B --> C["Bytecode"]
    C --> D["Thông dịch"]
    D --> E["Theo dõi tần suất thực thi"]
    E --> F["JIT một số đoạn"]
    F --> G["Mã máy được tối ưu"]
~~~

Đây chỉ là **ví dụ về một mô hình hỗn hợp**, không phải mọi runtime đều có JIT hoặc theo dõi đoạn mã chạy thường xuyên. Một runtime có tối ưu động còn phải đảm bảo bảo toàn trạng thái và hành vi khi chuyển giữa các đường thực thi.

**Hai điều cần nhớ:** Có bytecode không có nghĩa bytecode bắt buộc được thông dịch; thông dịch không có nghĩa không dùng mã máy, vì chính bộ thông dịch hoặc những thư viện nó gọi cũng được thực thi bằng cơ chế của môi trường chủ.

## 8. Trạng thái, ngữ nghĩa và tương tác với runtime

### 8.1. Giá trị, tên biến và tác dụng phụ

Trong ví dụ, **env** lưu tên và giá trị. Một bộ thông dịch thực tế phải xác định:

1. **Ràng buộc tên:** tên nào hợp lệ, tên nào nhìn thấy được trong phạm vi hiện tại?
2. **Loại giá trị:** số, chuỗi, đối tượng, tham chiếu hoặc loại dữ liệu khác.
3. **Quy tắc thao tác:** cộng, so sánh, chuyển kiểu, tràn số, lỗi và thứ tự đánh giá.
4. **Tác dụng phụ:** ghi tệp, xuất nội dung, sửa dữ liệu dùng chung, gọi dịch vụ.

Hai đường thực thi AST và bytecode của **cùng mô hình ngữ nghĩa** cần tạo ra kết quả và hành vi có thể quan sát tương đương theo đặc tả. Nếu phép tính có tác dụng phụ hoặc có thể báo lỗi, **thứ tự thực hiện** là phần quan trọng của tính đúng đắn.

### 8.2. Ngăn xếp, khung lời gọi và bộ nhớ

Hãy phân biệt:

- **Ngăn xếp của interpreter trên máy chủ (host):** nơi chương trình thông dịch đang chạy có thể giữ các lời gọi và dữ liệu nội bộ.
- **Ngăn xếp giá trị của VM:** một cấu trúc dữ liệu do máy trừu tượng quản lý để xử lý toán hạng.
- **Khung lời gọi của chương trình được thông dịch:** dữ liệu mô tả tham số, biến cục bộ, nơi quay về; có thể được lưu trên một stack ảo hoặc nơi khác.

Không có quy luật một lời gọi hàm trong chương trình được thông dịch luôn tương ứng đúng một lời gọi hàm của host. Một interpreter dùng vòng lặp dispatch có thể giữ toàn bộ ngữ cảnh lời gọi bằng cấu trúc dữ liệu riêng.

AST, IR, bảng biến, stack, đối tượng và cache đều chiếm tài nguyên. Quản lý bộ nhớ có thể là thu hồi thủ công, đếm tham chiếu, thu gom rác hoặc cấp phát theo vùng. **Thông dịch không yêu cầu mặc định có GC**; và GC cũng có thể xuất hiện ở những hệ thống thực thi mã máy.

### 8.3. I/O, chờ và concurrency

Một opcode có thể gọi dịch vụ của môi trường chủ, chẳng hạn đọc tệp hoặc gửi yêu cầu mạng. Bộ thông dịch phải xác định kết quả được trả về khi nào, tác vụ có bị chặn trong lúc đợi không, hoặc trạng thái thực thi có được lưu để tiếp tục sau.

Thông dịch và bất đồng bộ là **hai chiều độc lập**: interpreter có thể chạy một tác vụ, nhiều tác vụ xen kẽ, hoặc điều phối công việc trên nhiều luồng. Không thể suy ra số luồng chỉ từ việc chương trình được thông dịch hay được biên dịch.

### 8.4. Lỗi phát sinh ở đâu?

| Giai đoạn | Tình huống | Thông tin cần báo |
|---|---|---|
| Phân tích nguồn | Biểu thức không đúng cú pháp | Vị trí nguồn, cấu trúc mong đợi |
| Tạo/kiểm tra IR | Opcode không hợp lệ, thiếu toán hạng | Vị trí lệnh, quy tắc bị vi phạm |
| Đánh giá ngữ nghĩa | Biến chưa tồn tại, phép toán không hợp lệ | Ngữ cảnh, trạng thái có ích, quy tắc gây lỗi |
| Giao tiếp host | Thiếu quyền, lỗi mạng, không thể đọc tệp | Thao tác, lỗi môi trường và cách lan truyền |
| Tài nguyên | Vượt giới hạn bước, bộ nhớ, thời gian hoặc độ sâu gọi | Giới hạn nào bị vượt và cách dừng phiên |

Khi chuyển mã nguồn thành bytecode, hệ thống có thể cần **metadata ánh xạ lệnh về vị trí nguồn** để thông báo lỗi và gỡ lỗi. Một thay đổi IR hoặc tối ưu có thể khiến quan hệ giữa lệnh và ký tự nguồn không còn một-một.

## 9. Hiệu năng: nên đo điều gì?

| Khía cạnh | Lợi ích có thể có của thông dịch | Chi phí hoặc rủi ro cần kiểm chứng |
|---|---|---|
| **Chuẩn bị/khởi động** | Có thể bắt đầu nhanh với chương trình ngắn, ít tối ưu trước | Vẫn cần nạp, phân tích, tạo cấu trúc và khởi tạo |
| **Công việc chạy lặp** | Có thể lưu AST/bytecode để không parse lặp | Dispatch opcode, truy cập cấu trúc và kiểm tra kiểu có chi phí |
| **Tính di động** | Cùng IR có thể chạy trên nhiều môi trường có bộ thực thi tương thích | Phụ thuộc phiên bản IR, khả năng host, thư viện và quy tắc ngữ nghĩa |
| **Quan sát** | Dễ theo dõi từng nút AST/opcode, đặt giới hạn số bước | Thu thập trace có thể làm chậm chương trình |
| **Gỡ lỗi** | Có thể dừng tại từng thao tác trừu tượng | Phải ánh xạ chính xác vị trí nguồn/IR và trạng thái |
| **Tối ưu** | Có thể thu thập thông tin chạy thật để tối ưu các đoạn phù hợp | JIT, cache, profiling làm tăng độ phức tạp và bộ nhớ |

Một cách phân rã thời gian để tìm điểm nghẽn:

~~~text
Tổng thời gian thực
  = thời gian nạp/phân tích/chuẩn bị
  + thời gian đánh giá/dispatch/thao tác
  + thời gian chờ I/O và các trì hoãn khác
  + thời gian kết thúc/thu dọn
~~~

Đây là **mô hình phân tích**, không phải công thức đo luôn cộng độc lập, vì các giai đoạn có thể chồng lấp hoặc có nhiều tác vụ chạy đồng thời.

### Ví dụ đo một bộ diễn giải quy tắc

Giả sử một dịch vụ phải áp dụng cùng quy tắc 10.000 lần:

- Nếu mỗi lần đều phân tích lại văn bản, **chi phí parse** có thể tỷ lệ với số lượt.
- Nếu đã lưu bytecode, chi phí parse ít hơn nhưng **dispatch và đánh giá** có thể chiếm chủ yếu.
- Nếu mỗi lần đánh giá đều gọi dịch vụ ngoài, **thời gian chờ I/O** có thể lớn hơn nhiều chi phí diễn giải.

Chỉ nhìn thời gian tổng thể khó phân biệt ba trường hợp. Hãy đo riêng **số lần parse, thời gian chuẩn bị, số opcode hoặc nút được xử lý, thời gian CPU, thời gian thực và dấu vết I/O**. Đừng kết luận về tối ưu chỉ từ số lượng lệnh: mỗi opcode có thể có chi phí rất khác nhau.

## 10. Tình huống thực tế: công cụ diễn giải quy tắc

Một phần mềm nhận quy tắc tính phí từ cấu hình quản trị. Thay vì sinh và triển khai mã máy mới cho mỗi quy tắc, hệ thống có thể:

1. Nhận quy tắc được viết theo cú pháp được phép.
2. Phân tích và kiểm tra cấu trúc, các tên biến và phép toán.
3. Chuyển thành AST hoặc bytecode.
4. Lưu kết quả phân tích để tái sử dụng.
5. Với mỗi yêu cầu, cấp dữ liệu đầu vào và chạy bộ thông dịch.
6. Trả kết quả kèm trạng thái thành công/lỗi và ghi lại những chỉ số quan sát cần thiết.

Quy tắc mẫu:

~~~text
NẾU tổng_đơn >= 100
    THÌ phí_vận_chuyển = 0
    NGƯỢC_LẠI phí_vận_chuyển = 10
~~~

Trên máy ngăn xếp, biểu thức so sánh có thể được đánh giá rồi dùng **JUMP_IF_FALSE** để chọn nhánh. Ngữ nghĩa so sánh, thứ tự đánh giá và phép gán cần được xác định rõ ràng.

~~~mermaid
sequenceDiagram
    participant U as Nguồn quy tắc
    participant P as Bộ phân tích và kiểm tra
    participant I as Bộ thông dịch
    participant H as Dịch vụ chủ
    U->>P: Nộp quy tắc
    P->>P: Parse, kiểm tra và tạo IR
    P-->>I: Biểu diễn hợp lệ
    H->>I: Chạy với tổng_đơn = 120
    I->>I: Đánh giá điều kiện và chọn nhánh
    I-->>H: phí_vận_chuyển = 0
~~~

**Lợi ích:** Quy tắc được thay đổi theo phạm vi được cho phép mà không cần thay toàn bộ chương trình chủ. **Trách nhiệm bổ sung:** Phải xác định quyền của quy tắc và đặt giới hạn. Nếu đầu vào không đáng tin cậy, cần kiểm tra IR, giới hạn số bước, thời gian, bộ nhớ, độ sâu lời gọi và các thao tác host. **Có bytecode hoặc VM không tự động tạo sandbox an toàn.**

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| “Thông dịch nghĩa là CPU đọc từng dòng mã nguồn.” | CPU chạy bộ thông dịch; bộ này nhận diện và thực hiện cấu trúc/lệnh theo ngữ nghĩa. |
| “Có bytecode thì chắc chắn đang thông dịch.” | Bytecode có thể được thông dịch hoặc được biên dịch tiếp thành mã máy. |
| “Thông dịch thì không có bất kỳ bước biên dịch nào.” | Nhiều đường đi có bước biên dịch từ nguồn sang bytecode trước khi thông dịch. |
| “AST và bytecode là một.” | Cùng là biểu diễn chương trình nhưng có cấu trúc và mục tiêu sử dụng khác nhau. |
| “IR nào cũng chạy trực tiếp được.” | Phải có bộ thực thi hiểu được quy tắc và ngữ nghĩa của IR cụ thể. |
| “JIT là đặc điểm cố định của một ngôn ngữ.” | JIT là một chiến lược triển khai runtime, có thể có hoặc không. |
| “VM thông dịch luôn chậm, nhưng luôn an toàn.” | Tốc độ cần đo với công việc cụ thể; an toàn cần thiết kế và kiểm tra riêng. |
| “Một chương trình được thông dịch không dùng mã máy.” | Bộ thông dịch và các thư viện của nó vẫn chạy bằng cơ chế thực thi của môi trường chủ. |
| “Runtime thông dịch bắt buộc có GC hoặc event loop.” | Quản lý bộ nhớ, điều phối tác vụ và cách thực thi là các lựa chọn thiết kế độc lập. |

## 12. Bài tập vận dụng

### Bài 1 — Theo dõi trạng thái một chương trình bytecode

Dùng quy tắc lệnh ở mục 5, với **stack = []**, **env = {}**:

~~~text
0  PUSH_CONST 4
1  STORE x
2  LOAD x
3  PUSH_CONST 6
4  ADD
5  PRINT
6  HALT
~~~

Hãy lập bảng pc, lệnh, stack, env và output sau mỗi bước. Kết quả cuối là **10**, còn env chứa **x = 4**. Giải thích vì sao lệnh STORE làm stack rỗng mà giá trị của biến x vẫn được duy trì.

### Bài 2 — Cùng một biểu thức, hai dạng biểu diễn

Với biểu thức **a × (b + 2)**:

1. Vẽ AST biểu diễn đúng cấu trúc của phép cộng và phép nhân.
2. Tạo chuỗi lệnh cho máy ngăn xếp với **LOAD, PUSH_CONST, ADD, MUL**.
3. Giải thích vì sao thứ tự đánh giá và nhóm phép toán phải tôn trọng ngữ nghĩa, nhất là khi có lỗi hoặc tác dụng phụ.

### Bài 3 — Tìm ngưỡng giữa chi phí chuẩn bị và chi phí chạy

Hai cách thực thi cùng công việc có số đo **giả định**, đơn vị mili giây:

| Phép đo | Cách A | Cách B |
|---|---:|---:|
| Chuẩn bị một lần | 2 | 25 |
| Chạy một lượt sau khi chuẩn bị | 9 | 4 |

Giả sử chi phí chuẩn bị chỉ trả một lần, thời gian mỗi lượt ổn định, không có chồng lấp. Với N lượt:

~~~text
T_A(N) = 2 + 9N
T_B(N) = 25 + 4N
~~~

Hãy tìm số lượt nguyên dương nhỏ nhất mà B nhanh hơn A. Đáp án kiểm tra: **N = 5** vì điều kiện B nhanh hơn tương đương **N > 23/5**. Thảo luận vì sao dữ liệu thực tế có thể lệch công thức: tải máy, cache, warm-up, thời gian I/O, biến động cấp phát và chi phí đo.

### Bài 4 — Bảo vệ bộ diễn giải nhận đầu vào không tin cậy

Đề xuất các quy tắc về quyền gọi hàm host, kiểm tra bytecode thiếu toán hạng, giới hạn bước, thời gian, bộ nhớ, độ sâu gọi và cách báo lỗi mà không tiết lộ dữ liệu nhạy cảm. Phân biệt điều nào kiểm tra **trước khi chạy** và điều nào cần giám sát **trong lúc chạy**.

## 13. Checklist khảo sát một mô hình thông dịch mới

1. **Đầu vào được thông dịch là gì?** Văn bản nguồn, AST, bytecode hay một IR khác?
2. **Ai phân tích và kiểm tra đầu vào?** Trước khi chạy hay tăng dần lúc chạy?
3. **Ai thực hiện thao tác?** Hàm đánh giá cây, vòng lặp dispatch, mã máy hay kết hợp?
4. **Trạng thái nằm ở đâu?** pc, stack, thanh ghi ảo, biến, khung lời gọi và vùng nhớ?
5. **Mỗi thao tác có ngữ nghĩa gì?** Thứ tự đánh giá, kiểu giá trị, tác dụng phụ và lỗi?
6. **Có ranh giới nào với môi trường chủ?** Tệp, mạng, thiết bị, thư viện, quyền truy cập?
7. **Cơ chế kiểm soát nào có mặt?** Kiểm tra IR, quota bước, thời gian và bộ nhớ, quyền thực hiện?
8. **Có thể quan sát điều gì?** Thời gian parse, dispatch, CPU, bộ nhớ, I/O và trace vị trí nguồn?
9. **Chiến lược có thay đổi trong lúc chạy không?** Cache, JIT hoặc chuyển từ thông dịch sang mã máy?

**Thông dịch mã nguồn hoặc IR** là việc dùng một cơ chế thực thi để đọc biểu diễn chương trình và triển khai ngữ nghĩa của nó. Nhận diện **biểu diễn đầu vào, trạng thái máy trừu tượng, quy tắc đánh giá/dispatch, tác dụng phụ và môi trường chủ** giúp hiểu đúng mô hình này với bất kỳ loại chương trình hoặc runtime phần mềm nào, không phụ thuộc ngôn ngữ lập trình.
