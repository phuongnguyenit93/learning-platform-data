# Biên dịch, thông dịch, AOT, JIT và các cách thực thi kết hợp

> **Chương:** Ngôn ngữ lập trình  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Khi chúng ta viết một lệnh như `total = price * quantity`, máy tính phải thực hiện điều gì để phép nhân thật sự diễn ra? Có ngôn ngữ được biên dịch thành chương trình chạy trực tiếp trên CPU, có ngôn ngữ thường chạy qua **máy ảo**, và có môi trường vừa **thông dịch** vừa **tạo mã máy trong lúc chương trình hoạt động**. Sự khác biệt không chỉ nằm ở tốc độ: nó còn liên quan tới cách phát hiện lỗi, phân phối phần mềm, thời gian khởi động, bộ nhớ, bảo mật và khả năng tối ưu cho phần cứng cụ thể.

Hai cách nói phổ biến — “C là ngôn ngữ biên dịch, Python là ngôn ngữ thông dịch” — giúp hình dung sơ bộ nhưng **dễ gây hiểu nhầm**. Một chương trình Python trong CPython thông thường được **biên dịch thành bytecode** rồi bytecode ấy được thực thi bởi một vòng thông dịch; một chương trình Java có thể được biên dịch AOT thành bytecode và sau đó được máy ảo **thông dịch hoặc JIT-compile** thành mã máy. Cùng một ngôn ngữ còn có thể có nhiều trình triển khai khác nhau.

Để hiểu chính xác, cần tách ba câu hỏi:

1. **Chương trình được biểu diễn bằng dạng nào?** Mã nguồn, cây cú pháp, mã trung gian, bytecode hay mã máy?
2. **Ai thực hiện nó?** CPU chạy mã máy, hay một chương trình khác đọc biểu diễn và thực thi từng bước?
3. **Nếu có biên dịch thành mã chạy, việc ấy diễn ra khi nào?** Trước khi triển khai/chạy (**AOT**) hay trong lúc chương trình đang hoạt động (**JIT**)?

Bài này đi từ khái niệm nền tảng đến những pipeline thực tế, rồi phân tích tại sao các hệ thống hiện đại thường kết hợp nhiều chiến lược thay vì chọn chỉ một.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mã nguồn**, **AST**, **IR**, **bytecode**, **mã máy**, **runtime** và **máy ảo**.
2. Giải thích biên dịch và thông dịch theo **vai trò trong một pipeline thực thi**, không gán cứng chúng thành thuộc tính duy nhất của một ngôn ngữ.
3. Trình bày quy trình cơ bản **source → compile → object files → link → executable → load → execute** và các trường hợp giản lược.
4. Giải thích **Ahead-of-Time compilation (AOT)**, **Just-in-Time compilation (JIT)** và mối quan hệ giữa chúng với thông dịch.
5. Theo dõi được cách một **trình thông dịch AST** và một **máy ảo bytecode dạng stack** thực thi cùng một biểu thức.
6. Mô tả các chiến lược **tiered execution**, phát hiện đoạn mã nóng, tối ưu có giả định, **deoptimization** và kết hợp AOT/JIT.
7. So sánh tác động của từng cách lên **startup latency**, **warm-up**, **throughput**, **tail latency**, **RAM**, **kích thước sản phẩm** và tính di động.
8. Nhận diện những kết luận sai như “JIT luôn nhanh”, “biên dịch bảo đảm không có lỗi runtime” hoặc “thông dịch tự động an toàn”.
9. Thiết kế phép đo công bằng và chọn pipeline thực thi phù hợp với mục tiêu sản phẩm.

## 2. Bản đồ khái niệm: tách ngôn ngữ khỏi cách thực thi

### 2.1. Ngôn ngữ là quy tắc; trình triển khai là cách thực hiện

**Ngôn ngữ lập trình** quy định cú pháp và ngữ nghĩa của chương trình: các từ khóa, biểu thức, kiểu dữ liệu, điều khiển luồng và kết quả quan sát được trong những điều kiện được xác định. **Trình triển khai (implementation)** là phần mềm/hệ thống biến chương trình thuộc ngôn ngữ ấy thành hành vi trên một nền tảng cụ thể.

Ví dụ:

- Một trình triển khai có thể đọc **mã nguồn** rồi thực thi trực tiếp các nút của cây cú pháp.
- Một trình triển khai khác có thể dịch mã nguồn thành **bytecode**, dùng một máy ảo chạy bytecode.
- Một trình triển khai có thể biên dịch mã nguồn thành **mã máy** trước khi chạy.
- Một môi trường khác có thể bắt đầu bằng thông dịch, sau đó **JIT** các phần thường được gọi.

Các cách đó không nhất thiết làm ngôn ngữ có **ngữ nghĩa khác nhau**. Theo mục tiêu thiết kế, những đầu ra đúng phải tương thích với quy tắc ngôn ngữ, dù cách xử lý bên trong khác nhau. Tuy vậy một chương trình dùng hành vi **không được đặc tả**, lỗi thực thi hoặc tính năng đặc thù của runtime có thể biểu hiện khác giữa các trình triển khai.

### 2.2. Biên dịch là chuyển đổi biểu diễn

**Biên dịch (compilation)** nói chung là quá trình **phân tích và chuyển một biểu diễn chương trình sang biểu diễn đích**, có thể kèm xác minh, tối ưu và sinh mã. Đích **không bắt buộc là mã máy native**.

Ví dụ các phép chuyển:

| Đầu vào | Đầu ra | Có thể xem là biên dịch? |
| --- | --- | --- |
| Mã C | Mã đối tượng cho CPU đích | Có |
| Mã Java | Bytecode của Java Virtual Machine | Có |
| Mã nguồn | IR cho bộ tối ưu | Có trong một pipeline biên dịch |
| AST | Bytecode của máy ảo tự thiết kế | Có |
| Bytecode | Mã máy được tạo trong lúc chạy | Có — đây là một dạng JIT |
| TypeScript | JavaScript | Có thể gọi là transpilation, một dạng chuyển đổi mã nguồn |

Các bước có thể được gộp thành một công cụ hoặc chia qua nhiều công cụ. Không phải mọi pipeline đều tạo ra **tệp trung gian công khai** trên đĩa; có hệ thống chỉ giữ IR và mã máy trong RAM.

### 2.3. Thông dịch là thực thi bằng cách đọc một biểu diễn

**Thông dịch (interpretation)** là cách một **chương trình thực thi** đọc biểu diễn của chương trình khác và thực hiện những thao tác tương ứng. Biểu diễn được đọc có thể là:

- Câu lệnh hoặc biểu thức ở dạng mã nguồn.
- Một cây cú pháp đã phân tích (**AST**).
- Một chuỗi **bytecode** của máy ảo.
- Một IR được thiết kế để thực thi trực tiếp.

Nếu một trình thông dịch nhận lệnh `ADD`, nó có thể lấy hai số từ stack và tính tổng bằng các lệnh máy của **chính trình thông dịch**. CPU không hiểu trực tiếp bytecode tùy ý; CPU chạy mã máy của trình thông dịch, còn trình thông dịch hiện thực ngữ nghĩa bytecode.

**Không nên định nghĩa thông dịch là “không hề biên dịch”.** Một hệ thống có thể biên dịch mã nguồn sang bytecode rồi thông dịch bytecode: cả **hai hoạt động** đều có mặt.

### 2.4. AOT và JIT trả lời câu hỏi về thời điểm

**AOT (Ahead-of-Time compilation)**: biên dịch một đơn vị chương trình thành biểu diễn đích **trước giai đoạn chạy mà ta đang xét** — thường là ở lúc xây dựng hoặc phát hành sản phẩm. Nhiều ví dụ AOT sinh mã máy, nhưng **AOT không buộc đầu ra phải là native code**.

**JIT (Just-in-Time compilation)**: tạo mã đích khi chương trình **đang khởi động hoặc thực thi**, để mã mới được dùng ngay trong quá trình chạy ấy. JIT thường chuyển bytecode/IR thành mã máy cho CPU hiện tại, nhưng có thể hoạt động theo nhiều mô hình.

Hai nhãn AOT/JIT được dùng **theo ranh giới thời gian trong một pipeline cụ thể**. Một ứng dụng có thể dùng AOT ở giai đoạn build, sau đó JIT một phần ở runtime. Một phần mềm có JIT cũng có thể có **bộ thông dịch dự phòng**.

### 2.5. Ma trận hai câu hỏi độc lập

| Phương án | Chuyển đổi trước khi chạy? | Chuyển đổi khi chạy? | Thành phần thực hiện mã |
| --- | --- | --- | --- |
| Thông dịch AST | Có thể parse thành AST | Không nhất thiết tạo mã máy cho chương trình | Trình thông dịch AST |
| AOT thành native | Có, tới mã máy | Không bắt buộc | CPU chạy mã máy |
| AOT thành bytecode, rồi thông dịch | Có, tới bytecode | Có thể chỉ nạp, không JIT | Trình thông dịch bytecode |
| AOT thành bytecode, rồi JIT | Có, tới bytecode | Có, dịch phần phù hợp thành native | CPU chạy mã JIT; có thể xen thông dịch |
| Thông dịch rồi JIT theo độ nóng | Có thể parse/compile ban đầu | Có, JIT sau khi quan sát runtime | Bộ thông dịch và CPU chạy mã JIT |
| AOT native cộng runtime/JIT | Có, mã native cho một số phần | Có thể JIT những phần khác | CPU chạy cả mã AOT và JIT |

Đây là **các kiến trúc có thể có**, không phải một bản phân loại loại trừ nhau tuyệt đối. Cụm “ngôn ngữ biên dịch” thường chỉ thói quen sử dụng một toolchain, chứ không chứng minh ngôn ngữ chỉ có thể chạy theo đúng một cách.

## 3. Chương trình đi từ mã nguồn tới hành vi như thế nào?

### 3.1. Những biểu diễn trung gian quan trọng

Một pipeline biên dịch tiêu biểu có thể gồm:

~~~mermaid
flowchart TD
    A["Mã nguồn (source text)"] --> B["Phân tích từ vựng (lexing)"]
    B --> C["Phân tích cú pháp (parsing)"]
    C --> D["AST: cây cú pháp"]
    D --> E["Phân tích ngữ nghĩa / kiểu / liên kết tên"]
    E --> F["IR: mã trung gian"]
    F --> G["Tối ưu hóa và hạ cấp biểu diễn"]
    G --> H["Sinh mã đích"]
    H --> I["Mã đối tượng / bytecode / mã máy"]
~~~

**Lexing** nhóm ký tự thành token; **parsing** tạo cấu trúc theo ngữ pháp; **phân tích ngữ nghĩa** giải quyết tên, ràng buộc kiểu hoặc các kiểm tra mà ngôn ngữ/triển khai yêu cầu; **IR (Intermediate Representation)** là dạng mã thuận tiện cho phân tích và biến đổi; **code generation** tạo dạng đích.

Không phải mọi triển khai đều có đúng sáu bước tách biệt hoặc cùng thứ tự. Ví dụ một compiler có thể trộn phân tích kiểu với xây AST, dùng nhiều IR, hoặc bỏ một số bước cho ngôn ngữ đơn giản. Sơ đồ giúp **phân biệt vai trò**, không phải một tiêu chuẩn quy trình duy nhất.

### 3.2. Source code, AST và IR không phải một thứ

Mã nguồn:

~~~text
(2 + 3) * 4
~~~

Một AST minh họa:

~~~text
Multiply
├── Add
│   ├── Integer(2)
│   └── Integer(3)
└── Integer(4)
~~~

AST diễn tả **cấu trúc cú pháp**; dấu ngoặc có thể không còn là một nút riêng vì quan hệ cha–con đã mang thông tin thứ tự thực hiện. IR thường bổ sung cấu trúc thuận tiện cho **điều khiển luồng, luồng dữ liệu, tối ưu và sinh mã**; bytecode có thể là một dạng IR thực thi được, nhưng **không phải mọi IR đều là bytecode**.

### 3.3. Bytecode khác mã máy

**Mã máy (machine code)** là chuỗi lệnh của một kiến trúc CPU như x86-64 hoặc AArch64, chịu các quy tắc nền tảng liên quan. **Bytecode** thường là bộ lệnh do một môi trường phần mềm định nghĩa, ví dụ `PUSH`, `ADD`, `CALL` của máy ảo.

| Thuộc tính | Bytecode của một VM | Mã máy native |
| --- | --- | --- |
| Bộ lệnh | Do thiết kế VM quy định | Do kiến trúc CPU quy định |
| Thực thi | VM thông dịch hoặc JIT/AOT nó | CPU thực hiện theo kiến trúc đích |
| Tính di động | Có thể chạy trên nhiều máy có VM phù hợp | Phụ thuộc kiến trúc, ABI và hệ điều hành liên quan |
| Mức trừu tượng | Có thể chứa kiểu, thao tác đối tượng, metadata | Lệnh máy và quy ước gọi ở mức thấp hơn |
| Bảo đảm an toàn | Phụ thuộc verifier, VM và chính sách runtime | Phụ thuộc ngôn ngữ, compiler, OS và các cơ chế bảo vệ |

Tên “bytecode” **không bảo đảm mọi lệnh đúng một byte**. Nhiều định dạng dùng opcode cùng toán hạng độ dài thay đổi; một số là định dạng nhị phân có cấu trúc phức tạp.

### 3.4. Runtime và thư viện chạy không biến mất khi đã biên dịch

Một tệp mã máy native có thể vẫn phụ thuộc **thư viện hệ thống, thư viện runtime, bộ cấp phát, bộ xử lý ngoại lệ, garbage collector hoặc dynamic linker**. Ví dụ một chương trình được AOT thành native vẫn có thể cần cơ chế quản lý bộ nhớ và dịch vụ hệ điều hành.

Vì vậy không thể suy rằng:

> “Biên dịch thành native” = “không có runtime” = “không còn chi phí khởi động hoặc lỗi”.

Một chương trình native vẫn phải được hệ điều hành **nạp, ánh xạ bộ nhớ, xử lý phụ thuộc và cấp tài nguyên** trước khi code của ứng dụng chạy.

## 4. Một trình thông dịch AST cực nhỏ

### 4.1. Tạo ngôn ngữ biểu thức có phạm vi xác định

Để thấy thông dịch làm gì, ta không cần viết cả một ngôn ngữ như Python. Hãy giới hạn ngôn ngữ minh họa ở ba loại biểu thức:

1. `Literal(n)`: một số nguyên.
2. `Add(left, right)`: cộng kết quả hai biểu thức con.
3. `Multiply(left, right)`: nhân kết quả hai biểu thức con.

Ngữ nghĩa:

\[
\begin{aligned}
\operatorname{eval}(\operatorname{Literal}(n))&=n,\\
\operatorname{eval}(\operatorname{Add}(a,b))
&=\operatorname{eval}(a)+\operatorname{eval}(b),\\
\operatorname{eval}(\operatorname{Multiply}(a,b))
&=\operatorname{eval}(a)\cdot\operatorname{eval}(b).
\end{aligned}
\]

Đây là định nghĩa **đệ quy trên cây cú pháp**. Ta có thể thực thi ngay AST mà không tạo mã máy riêng cho biểu thức.

### 4.2. Cài đặt trình thông dịch AST bằng Python

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Literal:
    value: int


@dataclass(frozen=True)
class Add:
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class Multiply:
    left: "Expr"
    right: "Expr"


Expr = Literal | Add | Multiply


def interpret_ast(node: Expr) -> int:
    if isinstance(node, Literal):
        return node.value
    if isinstance(node, Add):
        return interpret_ast(node.left) + interpret_ast(node.right)
    if isinstance(node, Multiply):
        return interpret_ast(node.left) * interpret_ast(node.right)
    raise TypeError("Nút AST không được hỗ trợ")


expression = Multiply(
    Add(Literal(2), Literal(3)),
    Literal(4),
)
assert interpret_ast(expression) == 20
assert interpret_ast(Literal(-7)) == -7
~~~

Chương trình Python này là **trình thông dịch của ngôn ngữ nhỏ do ta định nghĩa**, không phải trình biên dịch Python hoặc một engine JIT. Nó đọc từng nút AST và thực hiện phép toán tương ứng bằng các thao tác của runtime Python.

Đặc biệt, không có `eval(user_text)` trong ví dụ. Nếu phải nhận biểu thức từ chuỗi do người dùng cung cấp, cần **parser an toàn cho ngữ pháp đã định** và giới hạn độ sâu/kích thước biểu thức. Không dùng Python `eval` hoặc `exec` như một phương pháp “biến chuỗi bất kỳ thành ngôn ngữ nhỏ an toàn”.

### 4.3. Lần theo quá trình thông dịch

Với biểu thức \((2+3)\times4\):

~~~text
interpret_ast(Multiply(...))
  → interpret_ast(Add(...))
      → interpret_ast(Literal(2)) = 2
      → interpret_ast(Literal(3)) = 3
      → 2 + 3 = 5
  → interpret_ast(Literal(4)) = 4
  → 5 * 4 = 20
~~~

Một **lời gọi hàm** cho nút `Multiply` kéo theo các lời gọi cho nút con; số nút cần duyệt tương ứng kích thước biểu thức. Nếu mỗi phép toán số nguyên được tính là hằng số, thời gian là **\(O(m)\)** với m nút AST, và độ sâu stack đệ quy là **\(O(h)\)** với h là chiều cao AST. Với số nguyên có độ dài bit rất lớn, chi phí cộng/nhân còn phụ thuộc số bit; mô hình đơn vị ô không mô tả hết.

### 4.4. Vì sao không phải “thông dịch chậm vì không có biên dịch”?

Ví dụ AST này bỏ qua khâu parse/đánh giá cú pháp vì ta **đã tạo AST bằng constructor**. Trên một ngôn ngữ thật, engine có thể parse/biên dịch trước. Chi phí thực thi còn phụ thuộc:

- Có cần thực hiện phân nhánh theo loại nút cho mỗi bước không?
- Có cần tra cứu biến, kiểm tra kiểu hoặc quản lý đối tượng không?
- Có thể tối ưu cây hoặc hợp nhất thao tác trước khi chạy không?
- Biểu thức được thực hiện một lần hay một triệu lần?

Vậy việc một **trình thông dịch AST đơn giản** thường kém hiệu quả cho vòng tính toán nóng không chứng minh **mọi trình thông dịch** luôn chậm hơn mọi chương trình native, hoặc **JIT** luôn là lựa chọn tốt hơn.

## 5. Biên dịch sang bytecode rồi thông dịch bằng máy ảo stack

### 5.1. Thay cây cú pháp bằng dãy lệnh đơn giản

Thay vì mỗi lần đánh giá phải đi qua các đối tượng `Literal`, `Add`, `Multiply` và phân nhánh theo loại nút, ta có thể **biên dịch trước AST sang một dãy lệnh**:

~~~text
PUSH 2
PUSH 3
ADD
PUSH 4
MUL
~~~

Máy ảo dùng một **stack (ngăn xếp)**:

- `PUSH n`: đưa n lên đỉnh stack.
- `ADD`: lấy hai giá trị ở đỉnh, cộng và đẩy kết quả lên.
- `MUL`: lấy hai giá trị ở đỉnh, nhân và đẩy kết quả lên.

Lệnh `ADD` trong ngôn ngữ nhỏ này **không phải opcode trực tiếp của CPU**. Nó là opcode do ta tự đặt tên và có nghĩa nhờ chương trình **máy ảo** thực thi nó.

### 5.2. Trình biên dịch nhỏ: từ AST thành bytecode

Đoạn sau dùng các lớp `Literal`, `Add`, `Multiply` và kiểu `Expr` đã khai báo ở mục 4. Để dễ theo dõi, “bytecode” được mô hình hóa dưới dạng danh sách tuple thay vì một định dạng byte nhị phân đóng gói.

~~~python
# Chạy sau phần định nghĩa AST ở mục 4.
Instruction = tuple[str, int | None]


def compile_expression(node: Expr) -> list[Instruction]:
    program: list[Instruction] = []

    def emit(current: Expr) -> None:
        if isinstance(current, Literal):
            program.append(("PUSH", current.value))
        elif isinstance(current, Add):
            emit(current.left)
            emit(current.right)
            program.append(("ADD", None))
        elif isinstance(current, Multiply):
            emit(current.left)
            emit(current.right)
            program.append(("MUL", None))
        else:
            raise TypeError("Nút AST không được hỗ trợ")

    emit(node)
    return program


program = compile_expression(expression)
assert program == [
    ("PUSH", 2),
    ("PUSH", 3),
    ("ADD", None),
    ("PUSH", 4),
    ("MUL", None),
]
~~~

Đây là **một trình biên dịch thật theo nghĩa chuyển biểu diễn**, dù nó không phát ra mã x86-64 hay AArch64. Kết quả là chương trình cho VM nhỏ, sẵn sàng được thông dịch bởi một thành phần khác.

### 5.3. Máy ảo thực thi bytecode

~~~python
def run_stack_vm(program: list[Instruction]) -> int:
    stack: list[int] = []

    for opcode, argument in program:
        if opcode == "PUSH":
            if type(argument) is not int:
                raise ValueError("PUSH cần đối số nguyên")
            stack.append(argument)
        elif opcode in ("ADD", "MUL"):
            if len(stack) < 2:
                raise ValueError("Stack thiếu toán hạng")
            right = stack.pop()
            left = stack.pop()
            if opcode == "ADD":
                stack.append(left + right)
            else:
                stack.append(left * right)
        else:
            raise ValueError(f"Opcode không hợp lệ: {opcode}")

    if len(stack) != 1:
        raise ValueError("Chương trình phải để đúng một kết quả")
    return stack[0]


assert run_stack_vm(program) == 20
assert run_stack_vm(compile_expression(Literal(9))) == 9
~~~

Bộ thực thi này minh họa vòng lặp **fetch → decode → execute**:

1. **Fetch:** lấy lệnh hiện tại từ danh sách.
2. **Decode:** kiểm tra opcode có thuộc `PUSH`, `ADD`, `MUL` hay không.
3. **Execute:** thực hiện thao tác trên stack.
4. Chuyển tới lệnh kế tiếp cho đến hết chương trình.

Một máy ảo thực tế còn có **program counter**, nhảy có điều kiện, gọi hàm, biến cục bộ, thao tác object, xử lý ngoại lệ và nhiều loại lệnh khác. Chúng bị lược bỏ để tập trung vào khác biệt giữa **biên dịch thành dãy lệnh** và **thông dịch dãy lệnh**.

### 5.4. Truy vết stack sau từng lệnh

| Lệnh đã thực hiện | Stack sau lệnh (trái → phải từ đáy đến đỉnh) |
| --- | --- |
| Ban đầu | `[]` |
| `PUSH 2` | `[2]` |
| `PUSH 3` | `[2, 3]` |
| `ADD` | `[5]` |
| `PUSH 4` | `[5, 4]` |
| `MUL` | `[20]` |

Ta có thể phát biểu **bất biến kiểm tra tính đúng**: sau mỗi tiền tố lệnh được biên dịch hợp lệ, stack chứa những **kết quả trung gian chưa được kết hợp** theo thứ tự hậu tố đã xử lý; khi kết thúc toàn bộ chương trình, stack chứa đúng **một giá trị** bằng kết quả đánh giá AST ban đầu.

Muốn chứng minh tổng quát hơn, có thể quy nạp theo cấu trúc AST: biên dịch `Literal(n)` đẩy một giá trị n; biên dịch hai cây con theo thứ tự rồi `ADD` hoặc `MUL` kết hợp hai kết quả. Vì mỗi cây con để lại một kết quả trên đỉnh và không làm hỏng phần stack bên dưới, giá trị kết quả sau cùng đúng với ngữ nghĩa đệ quy ở mục 4.

### 5.5. Đổi từ interpreter AST sang interpreter bytecode có thể được gì?

**Lợi thế có thể có:** phân tích cấu trúc cây **một lần** trước khi chạy; biểu diễn lệnh **tuần tự** dễ duyệt và có thể được đóng gói gọn; áp dụng những tối ưu như **constant folding** trước lúc thực thi; bộ interpreter có thể triển khai vòng dispatch hiệu quả hơn một cơ chế đi cây bằng nhiều lời gọi đệ quy.

**Giá phải trả:** tốn thời gian và bộ nhớ để sinh bytecode; cần lưu hoặc nạp chương trình bytecode; cần định nghĩa, kiểm tra tính hợp lệ và duy trì **định dạng lệnh**. Một biểu thức chỉ được thực hiện một lần có thể không thu được lợi ích đáng kể từ bước biên dịch trước.

Điểm quan trọng: bytecode interpreter **vẫn là thông dịch**, nhưng chương trình nguồn **đã qua biên dịch**. Hai nhận xét không mâu thuẫn.

### 5.6. Bài học về tầng trừu tượng

~~~mermaid
flowchart LR
    A["Biểu thức nguồn"] --> B["AST"]
    B --> C["compile_expression"]
    C --> D["Bytecode của VM"]
    D --> E["run_stack_vm: vòng thông dịch"]
    E --> F["Các phép toán trên CPU qua runtime"]
~~~

Trong ví dụ này, **compiler** biết cách biến cây thành lệnh; **interpreter** chỉ biết cách thực hiện lệnh; **ngôn ngữ** được định nghĩa bởi ý nghĩa của các loại biểu thức. Có thể thay interpreter sang một implementation khác, hoặc viết một bộ tạo mã máy từ bytecode, mà vẫn giữ **ngữ nghĩa kỳ vọng** cho các biểu thức hợp lệ.

## 6. AOT: biên dịch trước khi chương trình chạy

### 6.1. Quy trình điển hình cho C

Xét một chương trình C đơn giản:

~~~c
/* File: sum_example.c */
#include <stdio.h>

static int sum_to_ten(void) {
    int result = 0;
    for (int i = 1; i <= 10; ++i) {
        result += i;
    }
    return result;
}

int main(void) {
    printf("%d\n", sum_to_ten());
    return 0;
}
~~~

Trong một môi trường có C compiler hỗ trợ giao diện lệnh thông dụng kiểu `cc`, có thể **minh họa**:

~~~sh
cc -O2 -c sum_example.c -o sum_example.o
cc sum_example.o -o sum_example
./sum_example
~~~

Kết quả theo mô hình môi trường POSIX:

~~~text
55
~~~

Các lệnh trên là **ví dụ tài liệu**, không phải lệnh đã chạy trong bài này. Công cụ `cc`, cờ `-O2`, tên file đầu ra và cách chạy có thể khác trên Windows hoặc toolchain cụ thể.

### 6.2. Compile, assemble, link, load và execute

Một pipeline AOT bản địa tiêu biểu:

~~~mermaid
flowchart TD
    A["sum_example.c"] --> B["Compiler: phân tích và tối ưu"]
    B --> C["IR / assembly tùy pipeline"]
    C --> D["Backend sinh mã / assembler nếu cần"]
    D --> E["Object file và thông tin relocations"]
    E --> F["Linker: ghép các object và thư viện"]
    F --> G["Executable / thư viện native"]
    G --> H["OS loader: nạp, ánh xạ, liên kết động"]
    H --> I["CPU chạy lệnh máy của chương trình"]
~~~

Các bước có thể được **gộp** trong compiler driver, chẳng hạn một lệnh `cc sum_example.c -o sum_example` có thể tự gọi nhiều thành phần. Không phải lúc nào cũng có một file assembly văn bản được lưu ra đĩa.

**Biên dịch:** chuyển từng đơn vị nguồn sang mã đối tượng hoặc một dạng đích. **Liên kết (linking):** kết hợp các đơn vị, giải quyết tham chiếu biểu tượng và ràng buộc thư viện. **Nạp (loading):** hệ điều hành thiết lập tiến trình, ánh xạ các đoạn chương trình và chuẩn bị để bắt đầu chạy. Đây là **những vai trò khác nhau**; việc người dùng chỉ gõ một lệnh không khiến chúng thành một hoạt động duy nhất.

### 6.3. Mã đối tượng không đồng nghĩa executable hoàn chỉnh

Một file `.o` hoặc `.obj` thường chứa mã máy và thông tin cần thiết để liên kết, nhưng chưa chắc chạy độc lập. Nó có thể còn **symbol chưa giải quyết**, dữ liệu relocation và phụ thuộc vào các thư viện.

Một file thực thi native đã được liên kết cũng chưa chắc tự chứa mọi thứ: nó có thể phụ thuộc **thư viện động**, cấu hình loader và thư viện hệ điều hành. Nhãn “AOT” không bảo đảm chương trình là **một file độc lập, chạy trên mọi máy**.

### 6.4. Kiến trúc CPU, ABI và khả năng di động

Mã máy nhắm tới một kiến trúc đích cụ thể, ví dụ **x86-64** hoặc **AArch64**. Chỉ cùng ngôn ngữ C không có nghĩa một executable x86-64 chạy trực tiếp được trên một CPU AArch64 nếu không có lớp tương thích hoặc giả lập.

Ngoài bộ lệnh CPU, còn có **ABI (Application Binary Interface)**: quy tắc gọi hàm, đặt đối số, bố trí cấu trúc dữ liệu, định dạng file và quy tắc liên kết theo nền tảng. Hai chương trình cùng bộ lệnh CPU nhưng khác hệ điều hành hoặc ABI có thể không tương thích nhị phân.

**Cross-compilation** là biên dịch trên máy chủ (*host*) để tạo sản phẩm cho một nền tảng đích (*target*) khác. Nó hữu ích cho firmware, ứng dụng nhúng, thiết bị di động và các hệ thống không có compiler chạy trực tiếp trên thiết bị.

### 6.5. Tối ưu AOT có lợi gì?

Khi compiler biết mã nguồn và cấu hình đích, nó có thể:

- **Constant folding:** tính trước biểu thức chỉ gồm hằng số.
- **Dead-code elimination:** bỏ đoạn mã không thể ảnh hưởng hành vi theo mô hình ngôn ngữ.
- **Inlining:** thay lời gọi hàm bằng phần triển khai phù hợp.
- **Loop optimization/vectorization:** chuyển đổi vòng lặp khi chứng minh được các điều kiện an toàn.
- **Register allocation:** quyết định giá trị nào đặt trong thanh ghi.

Một compiler tối ưu không được **tùy tiện thay đổi những hành vi mà ngôn ngữ cam kết**. Nhưng những trường hợp như undefined behavior trong C/C++ hoặc việc compiler dùng phép biến đổi không được phép bởi cấu hình có thể dẫn tới kết quả gây bất ngờ nếu người viết dựa trên giả định sai. Cần phân biệt lỗi chương trình với lỗi trình biên dịch và với khác biệt do quy tắc ngôn ngữ cho phép.

### 6.6. AOT và độ dài quá trình xây dựng

Một tối ưu mạnh hơn có thể làm **thời gian build tăng** hoặc tăng bộ nhớ dùng khi biên dịch, nhưng làm mã chạy nhanh hơn. Với một ứng dụng được biên dịch **một lần và chạy hàng triệu lần**, chi phí build có thể được phân bổ trên nhiều lần chạy. Với kịch bản phải build và chạy ngay theo từng yêu cầu, chi phí biên dịch có thể quan trọng hơn.

Không nên so “thời gian chạy của executable AOT” với “thời gian từ lúc gõ lệnh biên dịch tới lúc có kết quả” của một đối thủ mà không nói rõ **ranh giới đo**. Phân tích công bằng cần tách thời gian **build, startup và xử lý thực tế**.

### 6.7. AOT không tự loại bỏ tất cả kiểm tra runtime

Một chương trình AOT có thể vẫn kiểm tra bounds, quản lý ngoại lệ, xác minh null, cấp phát bộ nhớ và gọi thư viện động trong lúc chạy. Một số điều kiện chỉ biết lúc thực thi, ví dụ dữ liệu file, kết quả mạng và giá trị người dùng nhập.

**“Đã biên dịch thành native” không có nghĩa “mọi lỗi đã được phát hiện trước”**. Các lỗi như chia cho 0, truy cập tài nguyên không tồn tại, race condition hoặc sử dụng con trỏ sai trong những ngôn ngữ cho phép thao tác không an toàn vẫn có thể xảy ra theo mô hình tương ứng.

## 7. Thông dịch bytecode và những ví dụ ngôn ngữ thực tế

### 7.1. Python với CPython thường gặp

Một pipeline khái niệm của **CPython** (một trình triển khai Python) là:

~~~text
Mã nguồn Python (.py)
  → phân tích cú pháp và các bước biên dịch
  → Python code object / bytecode
  → CPython runtime thực thi
  → CPU chạy mã máy của runtime và các thư viện được gọi
~~~

Ví dụ:

~~~python
def add(a: int, b: int) -> int:
    return a + b


assert add(2, 3) == 5

import dis
dis.dis(add)  # Có thể xem bytecode theo phiên bản CPython đang dùng.
~~~

Kết quả disassembly **không được cam kết giống nhau** giữa các phiên bản CPython. Tên opcode, cách thực hiện các phép toán và các cơ chế tối ưu có thể thay đổi. Bytecode cache (thường là những tệp `.pyc` trong một số bối cảnh) phục vụ **tái sử dụng kết quả biên dịch**, không phải file mã máy native; không phải mọi lần chạy đều cần hoặc ghi ra một file cache.

Trong cách phân tích nền tảng, điều cần ghi nhớ là: **mã nguồn Python không nhất thiết được xử lý “từng dòng như văn bản gốc” mỗi lần thực thi**. CPython có giai đoạn biên dịch sang biểu diễn có thể thực thi, sau đó runtime thực hiện biểu diễn đó. Một số phiên bản/cấu hình có thể bổ sung các cơ chế tối ưu hoặc JIT; không nên coi đặc điểm của **một phiên bản CPython** là quy tắc bất biến của cả ngôn ngữ Python.

### 7.2. Java: mã nguồn, class file, máy ảo và JIT

Một pipeline Java phổ biến:

~~~text
Mã Java (.java)
  → javac
  → Java bytecode (.class, có thể đóng gói .jar)
  → JVM tải và xác minh class theo các quy tắc liên quan
  → thông dịch, biên dịch JIT và/hoặc các cơ chế thực thi khác của JVM
  → CPU thực thi mã máy do runtime sử dụng/tạo ra
~~~

Ví dụ:

~~~java
// File: Hello.java
public class Hello {
    public static int square(int x) {
        return x * x;
    }

    public static void main(String[] args) {
        System.out.println(square(7));
    }
}
~~~

Lệnh minh họa với bộ công cụ Java thích hợp:

~~~sh
javac Hello.java
java Hello
~~~

Kết quả:

~~~text
49
~~~

`javac` đã **biên dịch AOT sang bytecode**, nhưng runtime JVM vẫn có thể **JIT biên dịch những phần đáng tối ưu sang mã máy**. Điều này cho thấy “biên dịch” và “thông dịch/JIT” không là những lựa chọn chỉ được chọn một.

Không phải JVM nào cũng có cùng chiến lược, ngưỡng nóng, bộ tối ưu hoặc hỗ trợ AOT. Cần phân biệt **ngữ nghĩa Java** với **cách triển khai của JVM cụ thể**.

### 7.3. .NET: mã trung gian và runtime

Trong một quy trình .NET thông dụng:

~~~text
Mã C# hoặc ngôn ngữ .NET khác
  → compiler
  → Intermediate Language (IL/CIL) cùng metadata
  → runtime .NET
  → JIT hoặc phần mã đã được biên dịch trước
  → mã native
~~~

Có những chiến lược như **ReadyToRun** nhằm cung cấp mã được chuẩn bị trước cho những phần phù hợp, đồng thời runtime vẫn có thể dùng **tiered compilation/JIT** theo cấu hình và cách triển khai. **Native AOT** cũng là một hướng tạo executable native trước khi chạy cho những loại ứng dụng được hỗ trợ.

Điểm học thuật cần nhớ: **một hệ sinh thái có thể hỗ trợ nhiều pipeline**, với các đánh đổi khác nhau về startup, kích thước sản phẩm, yêu cầu metadata/phản chiếu và khả năng tối ưu tại runtime. Không nên gán “C# luôn JIT” như một định luật của ngôn ngữ.

### 7.4. JavaScript: trình triển khai có thể kết hợp nhiều tầng

Những engine JavaScript hiệu năng cao trong trình duyệt và runtime phía máy chủ có thể dùng nhiều tầng:

1. Parse và sinh biểu diễn nội bộ/bytecode.
2. Chạy bằng bộ thông dịch hoặc mã baseline.
3. Ghi nhận thông tin thực thi như loại giá trị và nhánh thường đi qua.
4. Tạo mã tối ưu cho một số hàm hoặc vòng lặp đáng đầu tư.
5. Quay về đường thực thi tổng quát khi giả định tối ưu không còn đúng.

Cấu trúc cụ thể — tên các tầng, ngưỡng, chiến lược và bộ tối ưu — **phụ thuộc engine và phiên bản**. Không nên dùng sơ đồ kiến trúc minh họa để khẳng định mọi engine JavaScript thực hiện đúng từng bước theo cùng thứ tự.

JavaScript thường có **kiểu động**, nhưng **kiểu động không đồng nghĩa bắt buộc phải thông dịch**. JIT có thể tạo mã máy cho một đường thực thi dựa trên thông tin kiểu quan sát được, rồi kiểm tra giả định khi chạy.

### 7.5. Cùng một ngôn ngữ có thể có nhiều đường thực thi

| Ngôn ngữ/hệ sinh thái | Một đường thực thi thường thấy | Điểm cần nhớ |
| --- | --- | --- |
| C/C++ | Biên dịch AOT sang native, liên kết, chạy | Native không có nghĩa không phụ thuộc runtime |
| Python/CPython | Biên dịch mã nguồn thành bytecode rồi runtime thực thi | Bytecode khác mã máy; phiên bản/triển khai có thể đổi |
| Java/JVM | AOT từ source thành bytecode, VM thực thi và có thể JIT | Kết hợp nhiều giai đoạn biên dịch |
| C#/.NET | Biên dịch sang IL, JIT hoặc phần AOT/native theo cấu hình | Không có một pipeline duy nhất cho mọi ứng dụng |
| JavaScript | Engine dùng parser/IR/bytecode, interpreter/baseline/optimizing code tùy triển khai | JIT và tiering là lựa chọn của engine, không phải cú pháp |
| WebAssembly | Module định dạng nhị phân được validation và chạy trong runtime phù hợp | Runtime có thể thông dịch/AOT/JIT, không tự đồng nghĩa native độc lập |

Bảng là **bản đồ khái niệm**, không liệt kê mọi compiler, interpreter hoặc cấu hình của từng hệ sinh thái. Để chọn công cụ cho dự án thật, cần kiểm tra **phiên bản và môi trường thực thi đích**.

## 8. JIT: biên dịch khi đã có thông tin từ chương trình đang chạy

### 8.1. Động lực của JIT

AOT thường phải ra quyết định khi chưa biết dữ liệu thực tế nào sẽ đi qua hàm, kiểu nào xuất hiện thường xuyên và nhánh nào được sử dụng nhiều nhất. **JIT** có thể tận dụng thông tin thu thập được **trong quá trình chương trình hoạt động**.

Ví dụ một hàm tính toán có thể được gọi:

- Một lần trong toàn bộ chương trình.
- Hàng triệu lần với cùng kiểu dữ liệu.
- Hàng nghìn lần với nhiều kiểu dữ liệu khác nhau.

Không phải cả ba trường hợp đều đáng **chi phí biên dịch tối ưu giống nhau**. Một chiến lược phổ biến là bắt đầu bằng cách thực thi rẻ để chuẩn bị, rồi chọn các phần **đủ nóng (hot)** để JIT.

### 8.2. “Hot code” là gì?

**Đoạn mã nóng** là code được chạy đủ nhiều hoặc chiếm đủ chi phí thực thi để compiler runtime thấy đáng đầu tư tối ưu. Các tín hiệu có thể gồm:

- Số lần gọi một hàm.
- Số lần chạy một vòng lặp hoặc **back-edge**.
- Mẫu kiểu dữ liệu thường xuất hiện.
- Tỷ lệ nhánh đúng/sai và kết quả lookup thường gặp.
- Dữ liệu profiling hoặc bộ đếm do runtime thu thập.

Ngưỡng nóng và chiến lược quyết định phụ thuộc runtime. **Không có một số lần gọi cố định** áp dụng cho mọi engine JIT.

### 8.3. Một vòng đời JIT đơn giản

~~~mermaid
flowchart TD
    A["Nạp chương trình / bytecode"] --> B["Chạy qua interpreter hoặc tầng baseline"]
    B --> C["Thu thập số lần chạy và thông tin kiểu"]
    C --> D{"Có phần đủ nóng để tối ưu?"}
    D -->|"Chưa"| B
    D -->|"Có"| E["JIT: tạo mã native chuyên biệt"]
    E --> F["Chạy mã JIT với guard phù hợp"]
    F --> G{"Giả định tối ưu còn đúng?"}
    G -->|"Có"| F
    G -->|"Không"| H["Deopt / fallback tới đường tổng quát"]
    H --> B
~~~

Sơ đồ minh họa **một họ kiến trúc**, không áp đặt rằng mọi JIT đều có interpreter, counters, guard và deopt theo cách giống nhau. Có JIT biên dịch trực tiếp trước khi một phương thức được gọi lần đầu; có runtime dùng nhiều tầng compiler, có runtime tạo mã ở nền và có runtime AOT là chủ yếu.

### 8.4. Tối ưu có giả định (*speculative optimization*)

Xét JavaScript:

~~~javascript
function combine(a, b) {
  return a + b;
}

console.log(combine(2, 3));    // 5
console.log(combine("2", 3));  // "23"
~~~

Phép `+` trong JavaScript có thể thực hiện **cộng số** hoặc **nối chuỗi** theo ngữ nghĩa của ngôn ngữ. Nếu engine quan sát rằng `combine` gần như luôn nhận hai số nguyên nhỏ trong một ngữ cảnh, nó có thể tạo đường chạy nhanh chuyên cho trường hợp ấy.

Nhưng **mã tối ưu không được đổi nghĩa của chương trình**. Nếu về sau một đối số là chuỗi, runtime cần một cách để phát hiện sự không phù hợp của giả định:

~~~text
Đường tối ưu cho hai số:
  kiểm tra giả định kiểu/đại diện của a, b
  nếu phù hợp → thao tác cộng nhanh
  nếu không phù hợp → về đường tổng quát của ngôn ngữ
~~~

Đây là **pseudo-code để minh họa**; engine thực tế có thể dùng những guard, inline cache, biểu diễn tag, specialized instructions và kế hoạch deoptimization rất khác nhau.

### 8.5. Guard và deoptimization

**Guard** là phép kiểm tra giả định cần thiết trước khi chạy một đoạn mã tối ưu. **Deoptimization (deopt)** là cơ chế đưa chương trình từ mã chuyên biệt về trạng thái thực thi tổng quát có cùng ngữ nghĩa khi các giả định không còn đúng.

Ví dụ, JIT có thể **inline** một lời gọi hàm vì profiling cho thấy tại vị trí ấy thường gọi đúng một implementation. Nếu đối tượng nhận lời gọi đổi loại, guard cần cho phép fallback theo quy tắc của ngôn ngữ.

Deopt có thể cần **tái dựng trạng thái logic** như stack frame, biến cục bộ và vị trí bytecode tương ứng. Đây là lý do một engine JIT tối ưu mạnh **phức tạp hơn** việc dịch từng opcode sang một câu lệnh máy.

### 8.6. Tối ưu dựa vào runtime không đồng nghĩa “lấy dữ liệu người dùng làm mã”

JIT dùng thông tin như **kiểu, số lần chạy và đặc trưng điều khiển** để lựa chọn mã thực thi. Điều đó không mặc nhiên có nghĩa runtime ghép chuỗi đầu vào từ mạng thành mã nguồn rồi thực hiện như `eval`. **JIT compilation** và **dynamic code evaluation** là hai khái niệm khác nhau.

Tuy vậy, một hệ thống cấp phát trang mã thực thi trong lúc chạy cần có cách bảo vệ quyền ghi/thực thi, kiểm tra mã được sinh và quản lý bộ nhớ phù hợp. Vấn đề an toàn của một JIT thực tế liên quan tới triển khai runtime và cơ chế bảo vệ hệ điều hành, không thể suy chỉ từ việc JIT có mặt.

### 8.7. JIT có thể làm hiệu năng không đồng đều theo thời gian

Một hàm được gọi lần đầu có thể thực thi ở tầng tổng quát; sau nhiều lượt gọi, compiler đầu tư tạo mã tốt hơn, nên thời gian mỗi lượt có thể giảm. Quá trình này gọi là **warm-up**. Nhưng JIT cũng có thể khiến một số lượt bị chậm do:

- Phải biên dịch hoặc nạp mã mới.
- Deopt và tái tối ưu.
- Cấp phát vùng chứa mã máy và metadata.
- Garbage collection hoặc tương tác với bộ nhớ quản lý.
- Biến đổi loại dữ liệu hoặc hình dạng object khiến giả định cũ không còn phù hợp.

Vì vậy một benchmark chỉ ghi thời gian **sau khi chạy đủ lâu** có thể bỏ qua chi phí **khởi động nguội**; còn benchmark chỉ đo lần chạy đầu có thể đánh giá thấp **throughput ổn định** của một workload chạy dài.

### 8.8. JIT cũng có thể thực hiện tối ưu tương tự AOT

Inlining, constant propagation, dead-code elimination, loop optimization và register allocation không phải độc quyền của AOT hay JIT. Khác biệt quan trọng là **thông tin sẵn có**, **mức chi phí biên dịch được phép trả** và **đối tượng tối ưu**. AOT có thể dùng dữ liệu profiling từ những lần chạy trước (**PGO — Profile-Guided Optimization**) để hưởng lợi từ quan sát runtime mà không phải JIT cùng quá trình chạy đó.

**Không nên khẳng định JIT “luôn tối ưu hơn” AOT** chỉ vì nó thấy dữ liệu thật. AOT có thể dành nhiều thời gian phân tích toàn bộ chương trình; JIT có thể bị giới hạn CPU, bộ nhớ hoặc phải chọn code tốt nhanh thay vì code tối ưu tuyệt đối.

## 9. Tiered compilation, baseline code và tracing JIT

### 9.1. Vì sao cần nhiều tầng?

Một runtime có thể cân bằng hai mục tiêu xung đột:

- **Khởi động nhanh:** bắt đầu thực thi trước khi compiler tối ưu nặng hoàn tất.
- **Chạy dài hiệu quả:** dành thêm chi phí biên dịch cho phần thường xuyên dùng.

Giải pháp là **tiered execution/tiered compilation**, nơi một đơn vị code có thể lần lượt được thực thi bằng những dạng khác nhau.

| Tầng minh họa | Chi phí chuẩn bị | Hiệu năng thực thi tiềm năng | Vai trò |
| --- | --- | --- | --- |
| Interpreter | Thường thấp cho mỗi đoạn code | Có dispatch/runtime overhead | Bắt đầu nhanh, hỗ trợ code ít chạy |
| Baseline compiler | Tạo mã nhanh, tối ưu nhẹ | Có thể bỏ nhiều overhead dispatch | Làm cầu nối giữa interpreter và optimizer |
| Optimizing JIT | Chi phí biên dịch cao hơn | Mã chuyên biệt có thể nhanh hơn | Tối ưu hot paths |
| AOT image/native | Đã trả chi phí trước lúc chạy | Có thể bắt đầu bằng mã được chuẩn bị | Tối ưu deployment/startup theo cấu hình |

Không phải runtime nào cũng có đủ bốn tầng. Một số chạy thẳng mã AOT; một số chỉ có interpreter; một số có các mức compiler rất khác nhau. Từ **tiered** chỉ ý tưởng lựa chọn nhiều cấp độ đầu tư tối ưu.

### 9.2. Baseline compiler khác optimizing compiler ra sao?

Một **baseline compiler** có thể chuyển bytecode sang mã máy bằng quy tắc tương đối trực tiếp, nhằm tạo mã **nhanh và ít tốn CPU biên dịch**. Nó có thể giữ nhiều kiểm tra runtime nhưng giảm chi phí vòng dispatch bytecode.

Một **optimizing compiler** có thể phân tích luồng dữ liệu, inline lời gọi, chuyên biệt theo type profile và chuyển đổi vòng lặp. Chi phí của nó lớn hơn, nên không nhất thiết đáng dùng cho hàm chỉ gọi một lần.

Hãy hình dung một hàm xuất hiện trong file rất lớn nhưng **không bao giờ được gọi**: tối ưu sâu hàm ấy có thể lãng phí thời gian startup và RAM. Runtime có tiered compilation có thể quyết định **không đầu tư tối ưu** cho những đoạn lạnh.

### 9.3. Method-based JIT và tracing JIT

Hai hướng tư duy:

- **Method/function-based JIT:** chọn một hàm, phương thức hoặc đơn vị biên dịch phù hợp rồi tạo mã cho nó.
- **Tracing JIT:** quan sát một **đường thực thi nóng** — thường là một luồng qua vòng lặp — và ghi lại một *trace* của các thao tác/nhánh xảy ra, từ đó tối ưu đường thường gặp.

Ví dụ một vòng:

~~~python
def sum_nonnegative(values: list[int]) -> int:
    total = 0
    for x in values:
        if x >= 0:
            total += x
    return total
~~~

Nếu trong một workload, phần lớn x không âm, một tracing JIT có thể thấy nhánh `x >= 0` thường đúng và lựa chọn tối ưu đường đó, kèm điểm thoát khi gặp trường hợp khác. Đây là **minh họa lý thuyết**, không khẳng định hàm Python này tự động được một runtime cụ thể tracing-JIT.

Trường hợp dữ liệu thay đổi khiến nhánh ít gặp trở nên phổ biến, hiệu năng trace chuyên biệt có thể giảm; runtime cần **fallback, ghi trace mới hoặc thay chiến lược**. Tracing JIT không tự bảo đảm nhanh trên mọi phân phối dữ liệu.

### 9.4. Thứ tự tối ưu và biên dịch nền

Một runtime có thể vừa chạy code cũ vừa **biên dịch code tối ưu trong một luồng nền**, rồi chuyển sang mã mới khi an toàn. Khi benchmark, cần xét:

- Phần CPU compiler chạy nền có dùng chung CPU với công việc chính không?
- Bản đo wall-clock có tính thời gian warm-up không?
- Mã tối ưu được dùng ở lượt chạy nào?
- Có deopt hoặc biên dịch lại giữa các lượt không?

JIT chỉ thực sự cải thiện trải nghiệm nếu lợi ích thực thi **bù được chi phí biên dịch, quản lý mã và tác động tải** theo mục tiêu đo.

### 9.5. Chi tiết ngôn ngữ có thể ảnh hưởng cơ hội tối ưu

Một trình biên dịch biết trước **kiểu cố định, hiệu ứng phụ và giới hạn aliasing** có thể chứng minh nhiều phép biến đổi an toàn. Trong ngôn ngữ có kiểu động, JIT có thể quan sát kiểu trong thực tế rồi đặt guard để chuyên biệt hóa. Nhưng **kiểu động không cấm AOT**, và **kiểu tĩnh không bắt buộc JIT**.

Những trục độc lập này cần ghi nhớ:

| Trục | Các lựa chọn ví dụ | Không suy ra điều gì? |
| --- | --- | --- |
| Hệ thống kiểu | Tĩnh / động | Không quy định sẵn AOT hay JIT |
| Cách dịch | Source → native, source → IR/bytecode | Không tự quy định có interpreter hay không |
| Thời điểm sinh mã | AOT / JIT / kết hợp | Không quyết định ngôn ngữ có GC hay không |
| Quản lý bộ nhớ | GC / ownership / thủ công / kết hợp | Không quyết định chương trình được thông dịch hay biên dịch |
| Đóng gói | Executable / bytecode / script / bundle | Không quyết định độc lập thời gian chạy hoặc tính an toàn |

Nhiều tranh luận “ngôn ngữ A nhanh hơn ngôn ngữ B vì A biên dịch” thường bỏ qua những yếu tố này. Tốc độ chịu ảnh hưởng của **thuật toán, runtime, compiler, cách biểu diễn dữ liệu và workload**.

## 10. Các pipeline kết hợp AOT, thông dịch và JIT

### 10.1. Vì sao kết hợp thay vì chọn một?

Một runtime hiện đại có thể:

1. **Biên dịch trước** mã nguồn thành bytecode để phân tích cú pháp một lần.
2. **Thông dịch** bytecode cho những phần ít chạy.
3. **JIT baseline** một số đoạn để giảm dispatch overhead.
4. **JIT tối ưu** đoạn chạy thường xuyên.
5. **Deopt** hoặc chuyển lại đường tổng quát nếu giả định không còn đúng.
6. **Lưu cache** một số dạng mã hoặc metadata theo chính sách triển khai.

Mỗi chiến lược xử lý một loại chi phí khác nhau: chi phí biên dịch ban đầu, chi phí chạy lặp, bộ nhớ lưu mã và độ phức tạp của runtime. Sự kết hợp là **quyết định kiến trúc theo bối cảnh**, không phải “vừa biên dịch vừa thông dịch nên bị trùng việc vô ích”.

### 10.2. Java: AOT đến bytecode, runtime có thể thông dịch và JIT

Khi chạy một `.class`, bytecode được biên dịch từ mã Java **trước khi JVM khởi chạy**. Trong runtime, những phần mã thường xuyên thực thi có thể được **JIT thành native**. Trên một số môi trường, có thể tồn tại **mã được chuẩn bị trước** hoặc chế độ AOT khác.

~~~mermaid
flowchart TD
    A["Java source"] --> B["javac: AOT"]
    B --> C["JVM bytecode"]
    C --> D["JVM: nạp, kiểm tra, chuẩn bị"]
    D --> E["Interpreter hoặc mã baseline"]
    D --> F["Mã AOT nếu pipeline có"]
    E --> G["Profiling + JIT phần nóng"]
    G --> H["Mã native được thực thi"]
    F --> H
~~~

Sơ đồ trên tổng hợp các **tùy chọn có thể có** trong hệ sinh thái, không có nghĩa mọi JVM tự động dùng đồng thời tất cả nhánh.

### 10.3. .NET: IL, ReadyToRun, tiering và Native AOT

Trong hệ sinh thái .NET, một số chiến lược thể hiện rõ sự kết hợp:

- **IL và JIT:** compiler tạo IL; runtime tạo native code khi cần.
- **ReadyToRun:** chuẩn bị mã native cho những phần thích hợp để giảm một số chi phí JIT ban đầu, nhưng runtime vẫn có thể JIT hoặc tối ưu lại các trường hợp phù hợp.
- **Tiered compilation:** code ban đầu có thể dùng một tầng nhanh chuẩn bị, rồi được biên dịch tối ưu khi runtime có thông tin đủ.
- **Native AOT:** biên dịch thành native trước khi triển khai cho những kịch bản được hỗ trợ, với những đánh đổi có thể liên quan tới metadata, reflection, dynamic loading và kích thước sản phẩm.

Không nên mô tả Native AOT như “giống hệt .NET IL+JIT nhưng không tốn CPU JIT”. Tập tính năng hỗ trợ và hành vi triển khai có thể khác; cần xác minh ràng buộc của nền tảng cụ thể.

### 10.4. WebAssembly: định dạng chương trình trung gian có thể chạy đa nền tảng

**WebAssembly (Wasm)** định nghĩa một định dạng mô-đun nhị phân cùng mô hình thực thi xác định. Một ứng dụng có thể biên dịch từ một ngôn ngữ nguồn thành Wasm trước khi triển khai:

~~~text
Ngôn ngữ nguồn
  → compiler AOT tạo module Wasm
  → runtime Wasm nạp và validation
  → interpreter / baseline compiler / optimizing compiler / AOT cache
  → thực thi trên CPU của thiết bị đích
~~~

Một runtime Wasm có thể chọn JIT hay AOT tùy môi trường, chính sách và chi phí. Wasm **không tự tương đương với một executable native cho mọi OS**. Muốn truy cập file, mạng hay dịch vụ host cần các **API hoặc quyền do môi trường host cung cấp**. Một module Wasm được validation không có nghĩa mọi logic nghiệp vụ đều đúng hoặc không thể gây tiêu tốn tài nguyên.

### 10.5. Chạy interpreter trên một chương trình đã AOT

Mã máy của **trình thông dịch** có thể được biên dịch AOT. Khi interpreter ấy chạy một script, quá trình script được **thông dịch** dù bản thân interpreter là một executable native.

Ví dụ: ta có thể biên dịch chương trình `run_stack_vm` (hoặc viết lại bằng C rồi biên dịch), sau đó dùng nó đọc một dãy lệnh VM. CPU chạy mã native của interpreter; lệnh `PUSH`, `ADD` vẫn là **lệnh logic của VM** được phần mềm diễn giải.

Điểm này giúp tránh ngộ nhận “vì interpreter đã biên dịch nên chương trình của tôi không còn được thông dịch”. Cần chỉ rõ **đối tượng nào đang được biên dịch** và **đối tượng nào đang được thực thi bởi chương trình khác**.

### 10.6. Tạo mã cho từng biểu thức ngay trước khi dùng

Một trình xử lý truy vấn, engine biểu thức hoặc ứng dụng chuyên biệt có thể biên dịch **một biểu thức do ứng dụng xây dựng** thành mã thực thi khi có yêu cầu, thay vì thông dịch nhiều lần. Theo ranh giới thời gian, đó có thể là **JIT cho biểu thức**.

Tương tự, một engine xử lý đồ họa có thể **biên dịch shader/kernels** tại thời điểm nạp hoặc dùng lại mã đã biên dịch trước. Các ví dụ mở rộng này cho thấy khái niệm AOT/JIT không chỉ xuất hiện trong ngôn ngữ lập trình tổng quát mà còn trong **cơ sở dữ liệu, đồ họa và tính toán tăng tốc**.

### 10.7. Cache bytecode khác cache mã JIT

Hai dạng cache cần phân biệt:

| Cache | Lưu gì? | Tiết kiệm phần nào? | Rủi ro/cân nhắc |
| --- | --- | --- | --- |
| Cache bytecode/IR | Kết quả phân tích hoặc biên dịch bước đầu | Giảm parse/compile lại từ source | Phụ thuộc phiên bản, tính hợp lệ, nguồn tương ứng |
| Cache native/JIT code | Mã native đã sinh hoặc ảnh mã tương ứng | Giảm sinh mã/biên dịch lại | Phụ thuộc CPU, ABI, runtime, quyền thực thi, đặc trưng môi trường |

Không nên giả định mọi runtime **ghi JIT code ra đĩa** giữa các lần chạy. Nhiều JIT tạo mã chỉ để dùng trong **tiến trình hiện tại**; những dạng cache bền vững nếu có cần cơ chế kiểm tra phiên bản, tính hợp lệ và bảo mật tương ứng.

## 11. Đánh đổi hiệu năng: startup, warm-up, throughput và chi phí biên dịch

### 11.1. Tách các loại thời gian

Để đánh giá một pipeline, ít nhất cần phân biệt:

| Giai đoạn/chỉ số | Câu hỏi | Tác động thường gặp |
| --- | --- | --- |
| **Build/compile time** | Tốn bao lâu để tạo sản phẩm trước khi chạy? | Chi phí phát triển, CI/CD, cài đặt |
| **Startup time** | Từ lúc yêu cầu chạy tới khi ứng dụng sẵn sàng? | CLI, serverless, service khởi động lại |
| **Warm-up time** | Mất bao lâu để runtime có mã/profiles ở trạng thái hiệu năng ổn định? | Benchmark, ứng dụng chạy dài |
| **Throughput** | Xử lý bao nhiêu thao tác mỗi giây khi đủ tải? | Dịch vụ xử lý liên tục, batch |
| **Latency/P95/P99** | Mỗi yêu cầu hoàn thành nhanh và ổn định tới mức nào? | API có SLO, giao diện tương tác |
| **CPU dành cho compiler** | JIT/tối ưu có chiếm CPU trong lúc phục vụ yêu cầu? | Độ trễ và tranh chấp tài nguyên |
| **Tài nguyên bộ nhớ** | Bytecode, mã native, metadata, heap và stack chiếm bao nhiêu? | Thiết bị RAM hạn chế |

Một chương trình JIT có thể **thông lượng tốt** sau khi nóng lên nhưng **startup chậm** do nạp runtime hoặc tạo mã. Một executable AOT có thể bắt đầu tính toán sớm nhưng **kích thước ảnh native lớn** hoặc thiếu lợi thế tối ưu theo kiểu dữ liệu thực tế. Không nên dùng chỉ một số liệu “chạy hết mất bao lâu” cho mọi kịch bản.

### 11.2. Mô hình hòa vốn giữa thông dịch và JIT

Giả sử một thao tác được gọi N lần, bỏ qua những chi phí chung như nạp dữ liệu và output. Đặt:

- \(c_I\): chi phí bình quân mỗi lần chạy ở interpreter.
- \(c_J\): chi phí bình quân mỗi lần chạy mã JIT tối ưu.
- \(C\): tổng chi phí biên dịch JIT.
- \(h\): số lần gọi ở interpreter trước khi JIT có mã sử dụng được.

Nếu \(N\ge h\), mô hình:

\[
\begin{aligned}
T_{\mathrm{interp}}(N)&\approx N c_I,\\
T_{\mathrm{JIT}}(N)
&\approx h c_I+C+(N-h)c_J.
\end{aligned}
\]

Khi \(c_I>c_J\), JIT có lợi về tổng thời gian trong mô hình nếu:

\[
C<(N-h)(c_I-c_J)
\quad\Longleftrightarrow\quad
N>h+\frac{C}{c_I-c_J}.
\]

Đây là **điểm hòa vốn có điều kiện**. Nếu mã JIT không chạy nhanh hơn mã thông dịch cho workload (\(c_I\le c_J\)), mô hình này không cho lợi thế thực thi từ JIT. Trong ứng dụng thật, \(C\), \(c_I\), \(c_J\) có thể thay đổi theo n, trạng thái cache, tốc độ CPU và những lần deopt.

### 11.3. Ví dụ số minh họa

Giả định thuần minh họa:

- Thông dịch mất \(5\ \mu s\) mỗi lần.
- Mã JIT mất \(2\ \mu s\) mỗi lần.
- Biên dịch JIT tốn **120 ms**, tức 120.000 \(\mu s\).
- Runtime chỉ chuyển qua JIT sau \(h=1{,}000\) lần gọi.

Khi đó cần:

\[
N>1000+\frac{120000}{5-2}=41000.
\]

Với **N = 10.000**, chi phí biên dịch chưa được bù trong mô hình, nên con đường JIT có thể tốn tổng thời gian hơn. Với **N = 1.000.000**, mức tiết kiệm \(3\ \mu s\) cho gần một triệu lượt có thể vượt xa chi phí biên dịch.

Những con số trên **không phải benchmark Java/Python/JavaScript**. Chúng chỉ minh họa nguyên tắc: JIT thường có ý nghĩa hơn khi đoạn code được **tái sử dụng đủ nhiều**, và lợi ích cuối phụ thuộc phần trăm thời gian thực sự chạy ở mã được tối ưu.

### 11.4. Nếu chi phí build AOT được dùng lại nhiều lần

Giả sử một executable AOT mất B giây để biên dịch, sau đó được chạy R lần. Mỗi lần khởi động tốn S và xử lý n thao tác với chi phí c:

\[
T_{\mathrm{lifecycle}}
\approx B+R(S+nc).
\]

Nếu sản phẩm được phát hành sẵn và người dùng chỉ quan tâm **thời gian mỗi lần chạy**, B thường nằm **ngoài** phép đo của người dùng. Nếu hệ thống **biên dịch theo từng yêu cầu**, B lại nằm trong đường đáp ứng. Phải nói rõ góc nhìn.

Vì thế câu “AOT chậm hơn JIT vì phải biên dịch trước” không có nghĩa chung khi chưa chỉ ra **chi phí build được tính cho ai, bao nhiêu lần và ở giai đoạn nào**.

### 11.5. Warm-up có thể làm benchmark sai lệch

Với chương trình dùng tiering:

~~~text
Lần gọi 1 → parse/resolve/nạp lớp, có thể thêm chi phí khởi động.
Lần gọi 2–1000 → interpreter hoặc baseline.
Lần gọi sau ngưỡng → tạo/nhận mã JIT.
Lần gọi về sau → đường tối ưu, trừ khi có deopt/GC/tranh chấp.
~~~

Nếu chạy hai lần và bỏ kết quả đầu, chưa chắc đã **đủ warm-up**. Nếu cứ tăng thời gian warm-up cho tới khi thấy tốc độ mong muốn, thí nghiệm có thể **thiên vị** một lựa chọn. Nên xác định trước **kịch bản đo**: startup lạnh, chạy tổng thể trong 10 giây, hoặc throughput ổn định sau warm-up được mô tả rõ.

### 11.6. Trường hợp xấu nhất và tail latency

Trong dịch vụ có SLA/SLO, một lần biên dịch JIT, garbage collection hoặc nạp class có thể xảy ra gần một yêu cầu nhạy cảm và làm P99 tăng. Việc compiler chạy nền có thể giảm một dạng tạm dừng, nhưng vẫn tiêu thụ CPU và bộ nhớ.

Ở chiều ngược lại, một ứng dụng AOT native vẫn có thể gặp page fault, I/O, paging và cấp phát làm tăng tail latency. **AOT không đồng nghĩa độ trễ được bảo đảm tuyệt đối**, cũng như JIT không đồng nghĩa mọi yêu cầu đều chịu compile overhead.

### 11.7. Đo hiệu quả phải giữ nguyên bài toán

Đừng so một bản interpreter **xử lý đầy đủ mọi bản ghi** với một bản native **chỉ xử lý mẫu** rồi kết luận native nhanh hơn vì cách thực thi. Khác biệt thuật toán, độ chính xác, thư viện, bố trí dữ liệu và I/O có thể lớn hơn khác biệt compile/interpret.

Để đánh giá chính cơ chế thực thi, cần giữ **đặc tả, đầu vào, thuật toán, mức tối ưu và kết quả** ở mức tương đương nhất có thể; nếu không thể giữ, phải công bố khác biệt và hạn chế kết luận.

## 12. Đánh đổi bộ nhớ, kích thước sản phẩm và khả năng triển khai

### 12.1. Bộ nhớ không chỉ là biến của chương trình

Tổng RAM một tiến trình có thể đến từ nhiều phần:

\[
S_{\mathrm{process}}
\approx
S_{\mathrm{runtime}}
+S_{\mathrm{code}}
+S_{\mathrm{heap}}
+S_{\mathrm{stack}}
+S_{\mathrm{metadata}}
+S_{\mathrm{buffers}}.
\]

Đây là **mô hình phân rã**, không phải công thức đếm byte hoàn toàn độc lập: vùng chia sẻ, các bản ánh xạ file, page cache và chi tiết hệ điều hành có thể khiến cách đo RSS, private memory và virtual memory khác nhau.

Một runtime dùng interpreter có thể phải giữ **bytecode/AST và bảng dispatch**; runtime JIT có thể giữ cả **bytecode, code cache native, profiling counters, deopt metadata** và cấu trúc GC; một binary AOT có thể chứa **mã native và dữ liệu đã nhúng**, cộng thư viện runtime tương ứng.

Không có quy luật rằng “interpreter luôn dùng ít RAM hơn” hoặc “AOT luôn nhỏ hơn JIT”. Kết quả phụ thuộc cách đóng gói, thư viện, workload, phần mã được nạp và chính sách memory management.

### 12.2. Code cache của JIT

Khi runtime tạo mã máy cho nhiều hàm hoặc vòng lặp, cần **bộ nhớ chứa mã thực thi**. Nếu code cache có giới hạn, runtime có thể phải lựa chọn mã nào giữ, loại bỏ hoặc ngừng một số tối ưu khi không còn chỗ.

Ngoài byte code executable, có thể cần metadata để **map địa chỉ máy về vị trí chương trình**, phục vụ deoptimization, exception handling và debugging. Những chi phí này có thể đáng giá với ứng dụng chạy lâu, nhưng lại đáng kể khi chương trình nhỏ và chỉ chạy vài lần.

### 12.3. Kích thước file phát hành khác RAM chạy

Một executable AOT có thể chứa sẵn mã native cho nhiều thành phần, tăng kích thước gói phát hành. Một gói bytecode nhỏ có thể cần **runtime lớn** đã được cài sẵn trên thiết bị. Một ứng dụng dùng JIT có thể sinh nhiều code native trong RAM dù file đĩa ban đầu nhỏ.

Do đó cần phân biệt:

- **Download size:** số byte người dùng tải về.
- **Installed size:** tổng dung lượng cài đặt, kể cả runtime/thư viện.
- **Startup memory:** RAM tại lúc bắt đầu chạy.
- **Peak memory:** đỉnh RAM trong workload thực tế.
- **Steady-state memory:** RAM sau warm-up hoặc trong xử lý ổn định.

Tối ưu một đại lượng không đảm bảo các đại lượng còn lại giảm.

### 12.4. Portability: một bản bytecode, nhiều nền tảng?

Một lợi ích tiềm năng của bytecode/IR trung lập phần cứng là có thể **phân phối cùng biểu diễn** tới nhiều CPU, miễn mỗi nơi có một runtime phù hợp. Tuy nhiên khả năng di động còn phụ thuộc:

- API hệ điều hành được sử dụng.
- Thư viện native hoặc extension đi kèm.
- Phiên bản định dạng bytecode/VM.
- Quy tắc encoding, locale, đường dẫn và quyền truy cập.
- Giới hạn bộ nhớ và tập tính năng runtime.

Một file bytecode chạy tốt trên desktop **không tự bảo đảm** mọi extension native hoặc lời gọi OS hoạt động trên một thiết bị nhúng.

### 12.5. Native executable và cross-compilation

AOT native thường cần **tạo sản phẩm cho nền tảng đích**. Một dự án có thể build thành nhiều executable cho các tổ hợp OS/kiến trúc/ABI. Đổi lại, máy đích có thể không cần tải compiler runtime hoặc cần ít cơ chế biên dịch lúc chạy hơn.

Đối với firmware hoặc thiết bị bị hạn chế khả năng cấp phát trang thực thi, AOT có thể thích hợp vì mã được sinh và kiểm tra trước khi triển khai. Nhưng phần mềm AOT vẫn cần **cập nhật bảo mật, kiểm soát tương thích và xử lý lỗi runtime**.

### 12.6. Reflection, dynamic loading và code generation

Những hệ thống cần **nạp plugin mới**, tạo kiểu tại runtime, reflection mạnh hoặc sinh mã động có thể dễ triển khai hơn trong môi trường có metadata và code generation linh hoạt. AOT vẫn có thể hỗ trợ **một phần** các tính năng ấy, nhưng có thể đòi cấu hình trước, giữ lại metadata, đăng ký sẵn kiểu hoặc hạn chế một số khả năng.

Ngược lại, hệ thống yêu cầu **ảnh nhỏ, khởi động nhanh và tập tính năng cố định** có thể hưởng lợi từ AOT và loại bỏ những thành phần không dùng tới (*trimming*). Sự đánh đổi ở đây là **khả năng động của chương trình** so với **dự đoán/chuẩn bị trước nội dung cần thực thi**.

### 12.7. Giới hạn nền tảng đối với JIT

Một số môi trường có chính sách bảo mật hoặc hạn chế quyền **tạo trang bộ nhớ có thể thực thi trong lúc chạy**. JIT có thể cần quyền, cơ chế ký mã, sandbox hoặc API chuyên biệt; đôi khi phải chạy interpreter hoặc mã AOT thay vì tự sinh mã native.

Điều đó không có nghĩa JIT **tự động không an toàn**; nó có nghĩa pipeline thực thi phải phù hợp với **mô hình bảo vệ của thiết bị và hệ điều hành**, không chỉ với kỳ vọng hiệu năng của lập trình viên.

## 13. Tính đúng, kiểm tra kiểu, lỗi runtime và an toàn

### 13.1. Thời điểm phát hiện lỗi phụ thuộc loại lỗi

Một số lỗi có thể được phát hiện trong quá trình parse hoặc biên dịch:

~~~python
# Sai cú pháp (chỉ để minh họa, không thực thi):
# if x >
#     print(x)
~~~

Một số lỗi chỉ xuất hiện khi một đường thực thi được đi qua:

~~~python
def inverse(x: float) -> float:
    return 1.0 / x


assert inverse(2.0) == 0.5
# inverse(0.0) sẽ gây ZeroDivisionError trong Python.
~~~

Đã compile bytecode hay native **không chứng minh** mọi giá trị `x` khác 0. Những điều kiện phụ thuộc dữ liệu trong file, mạng hoặc người dùng thường phải được kiểm tra **khi chạy**.

### 13.2. Typing tĩnh và động là trục khác

**Static typing** thường kiểm tra nhiều quan hệ kiểu khi biên dịch/phân tích trước chạy. **Dynamic typing** thường kiểm tra những thao tác kiểu khi chạy. Nhưng:

- Compiler của ngôn ngữ kiểu tĩnh vẫn có thể tạo bytecode cho interpreter/JIT.
- Compiler của ngôn ngữ kiểu động vẫn có thể tạo native code AOT/JIT.
- Một chương trình kiểu tĩnh vẫn có thể ném exception, tràn tài nguyên, race hoặc cần kiểm tra bounds.
- Một runtime kiểu động có thể dùng type specialization để tối ưu JIT.

Không nên suy:

> “Được biên dịch” ⇒ “mọi kiểu đã được xác minh” ⇒ “không thể xảy ra lỗi khi chạy”.

Ngay cả khi compiler có hệ thống kiểu mạnh, vẫn cần đặc tả và chứng minh về **giá trị đầu vào, trạng thái, tác dụng phụ, kết thúc và tài nguyên**.

### 13.3. Ngữ nghĩa số học không được phép thay đổi tùy tiện

Một phép cộng trong C với `int`, một phép cộng Python `int` và một phép cộng JavaScript `number` có thể có **ngữ nghĩa khác nhau khi số rất lớn**:

- Python `int` thông thường lưu số nguyên với độ dài bit tùy theo tài nguyên bộ nhớ.
- Kiểu nguyên C/C++ có độ rộng hữu hạn; một số trường hợp **signed overflow** có hành vi không xác định theo ngôn ngữ.
- JavaScript `number` thông dụng dựa trên số dấu phẩy động nhị phân, không biểu diễn chính xác mọi số nguyên có độ lớn tùy ý.

Đây là **khác biệt ngữ nghĩa kiểu và runtime**, không đơn thuần là AOT hay JIT. Một bản JIT tối ưu phải tôn trọng những kết quả mà ngôn ngữ yêu cầu, chẳng hạn cách xử lý tràn, chuyển kiểu và ngoại lệ.

### 13.4. Bytecode verifier và giới hạn của nó

Một số VM có cơ chế **xác minh mã trung gian (verification)** trước khi hoặc trong lúc nạp, nhằm kiểm tra những quy tắc như:

- Các opcode và vị trí nhảy hợp lệ.
- Cấu trúc stack/kiểu đáp ứng yêu cầu của VM.
- Một số quy tắc truy cập và chuyển điều khiển.

Verification có thể loại bỏ những lỗi hình thức hoặc làm giảm bề mặt lỗi, nhưng **không chứng minh logic nghiệp vụ đúng**. Một module có bytecode hợp lệ vẫn có thể tính sai thuế hoặc lặp vô hạn.

### 13.5. Interpreter không tự tạo sandbox

Đưa script vào một interpreter **không tự làm script đáng tin**. Nếu runtime có API đọc file, gọi mạng, cấp phát bộ nhớ hoặc gọi mã native, code được thực thi có thể dùng những khả năng ấy theo quyền mà môi trường cấp.

Việc chạy mã không tin cậy cần **cách ly, cấp quyền tối thiểu, giới hạn CPU/RAM/thời gian, kiểm soát syscall/API và bảo vệ host** theo bối cảnh. Một interpreter cũng có thể chứa lỗi bảo mật; không được dùng việc “không phát ra mã máy từ script” làm bằng chứng nó an toàn.

### 13.6. JIT và mã có thể thực thi trong RAM

JIT thường tạo mã native trong lúc tiến trình đang chạy. Việc quản lý vùng mã đặt ra yêu cầu về:

- Quyền ghi/truy cập thực thi của trang bộ nhớ (ví dụ nguyên tắc **W^X**, không để cùng vùng vừa ghi vừa thực thi theo chính sách phù hợp).
- Kiểm tra tính đúng của mã được sinh.
- Bảo vệ dữ liệu metadata, các địa chỉ nhảy và cơ chế guard/deopt.
- Cơ chế cách ly, sandbox và cập nhật lỗi runtime.

Một JIT viết lỗi có thể sinh mã sai hoặc có lỗ hổng thực thi, nhưng **AOT compiler cũng có thể có lỗi sinh mã**; mức an toàn không thể kết luận chỉ từ nhãn AOT/JIT. Phải xem **mô hình đe dọa, ngôn ngữ, runtime, OS và kiểm thử**.

### 13.7. Bản dịch không nên làm đổi hành vi đã cam kết

Nếu cùng một phép tính có đặc tả chính xác, trình thông dịch và mã AOT/JIT đúng cần thỏa **cùng hậu điều kiện** trên các đầu vào hợp lệ. Kiểm thử đối chiếu giữa nhiều đường thực thi là một cách tìm bug:

\[
\forall x\in D,\quad
\operatorname{Result}_{\mathrm{interp}}(x)
=\operatorname{Result}_{\mathrm{compiled}}(x),
\]

trong đó D là miền đầu vào và Result bao gồm những hành vi quan sát được mà hợp đồng yêu cầu (kết quả, lỗi, tác dụng phụ theo phạm vi).

Trên thực tế, kiểm thử hữu hạn không tự chứng minh \(\forall x\). Có thể kết hợp **kiểm thử khác biệt (differential testing)**, kiểm thử thuộc tính, chứng minh chuyển đổi, static analysis và những bộ kiểm thử chuẩn của ngôn ngữ.

Một số ngôn ngữ/cấu hình cho phép khác biệt nhất định như sai số dấu phẩy động hoặc hành vi không xác định; khi so, phải dùng **chuẩn ngữ nghĩa thực sự được cam kết**, không giả định bit kết quả luôn giống nhau nếu đặc tả không yêu cầu.

## 14. Benchmark công bằng giữa interpreter, AOT và JIT

### 14.1. Bắt đầu từ cùng một đặc tả và workload

Giả sử muốn so hai cách thực thi một hàm tính tổng số nguyên. Trước khi bấm đồng hồ, phải làm rõ:

- Tập đầu vào gồm **bao nhiêu phần tử**, thuộc miền số học nào, được tạo và lưu ở đâu?
- Có tính **thời gian parse/biên dịch, nạp, tạo runtime** hay chỉ tính phần thuật toán đã sẵn sàng?
- Chương trình chạy **một lần**, 1.000 lần hay liên tục hàng giờ?
- Có cùng kết quả và tác dụng phụ không?
- Có chạy cùng CPU, RAM, OS và cấu hình điều tiết điện năng không?
- Có dùng các thư viện khác nhau, có khả năng tận dụng SIMD/đa luồng khác nhau không?

Nếu trình AOT dùng thuật toán \(O(n)\) còn interpreter dùng \(O(n^2)\), chênh lệch thời gian không chứng minh AOT nhanh hơn **vì cách thực thi**. Đổi thuật toán hoặc cấu trúc dữ liệu có thể quan trọng hơn hẳn pipeline biên dịch.

### 14.2. Những chế độ đo cần tách

| Kịch bản | Bắt đầu tính thời gian từ | Kết thúc tại | Đánh giá được gì? |
| --- | --- | --- | --- |
| **Build** | Bắt đầu compiler | Có artifact hợp lệ | Chi phí biên dịch và tối ưu trước khi chạy |
| **Cold start** | Yêu cầu khởi chạy chương trình | Chương trình sẵn sàng hoặc trả kết quả đầu | Nạp runtime, khởi tạo, compiler ban đầu |
| **First request** | Gửi yêu cầu đầu tiên | Có kết quả đầu tiên | Độ trễ trải nghiệm ban đầu |
| **Warm steady-state** | Sau warm-up được xác định trước | Hoàn thành một số yêu cầu | Throughput/latency sau tối ưu |
| **Full lifecycle** | Build hoặc deploy (theo mục tiêu) | Hoàn thành toàn bộ batch/hành trình | Tổng chi phí từ góc nhìn đã chọn |
| **Mixed workload** | Khi tải bắt đầu | Hết khoảng đo | Cân bằng giữa hot/cold code, I/O và GC |

Không nên trộn thời gian **compile + run** của một phương án với chỉ **run** của phương án khác rồi gắn nhãn “đo tốc độ ngôn ngữ”. Cũng không nên chỉ báo **tốc độ đỉnh sau warm-up** nếu sản phẩm được người dùng chạy vài trăm mili giây rồi thoát.

### 14.3. Warm-up cho JIT phải được ghi rõ

Với một runtime JIT, thí nghiệm có thể:

1. Tạo dữ liệu đầu vào và kiểm tra đáp án tham chiếu.
2. Chạy một số lượt **warm-up đã định trước**; không chọn số lượt sau khi biết kết quả mong muốn.
3. Đo nhiều đợt độc lập, tránh ghi cả thời gian tạo dữ liệu nếu mục tiêu là phần xử lý.
4. Báo trung vị, P95/P99 hoặc khoảng phân tán phù hợp.
5. Ghi trạng thái compiler/GC khi có công cụ tương ứng.
6. Lặp thêm thí nghiệm **không warm-up** để đo cold start.

Không có một giá trị warm-up chung cho mọi runtime. Có thể quan sát đường cong thời gian theo số lượt để hiểu khi nào code ổn định; nhưng việc “thấy ổn định” trên một máy không tự làm bảo đảm hiệu năng ổn định trên mọi đầu vào.

### 14.4. Mẫu code đo thời gian cho một hàm Python

Đoạn sau chỉ minh họa **cách đo nhiều lần** trong cùng một môi trường Python; nó **không tự so được AOT với JIT**:

~~~python
from statistics import median
from time import perf_counter
from collections.abc import Callable


def measure_median(
    operation: Callable[[], object],
    repeats: int = 9
) -> float:
    if repeats <= 0:
        raise ValueError("repeats phải dương")

    operation()  # Một lượt gọi để loại bớt cold overhead đơn giản.
    samples: list[float] = []

    for _ in range(repeats):
        start = perf_counter()
        operation()
        samples.append(perf_counter() - start)

    return median(samples)


def example_work() -> int:
    return sum(range(10_000))


assert example_work() == 49_995_000
print(measure_median(example_work))
~~~

Đây là **mã cho người học chạy thử**, không phải số đo đã được thực hiện. Với thao tác rất nhanh, overhead của đồng hồ và lời gọi có thể chiếm tỷ lệ đáng kể; công cụ như `timeit` hoặc harness benchmark chuyên dụng thường phù hợp hơn. Một lượt gọi trước khi đo **không bảo đảm warm-up đủ** cho JVM/JavaScript/.NET.

### 14.5. Không để compiler loại bỏ toàn bộ công việc đang đo

Trong những ngôn ngữ biên dịch tối ưu mạnh, nếu kết quả phép tính **không được sử dụng**, compiler có thể loại bỏ cả đoạn code như một phần **dead-code elimination**. Một benchmark lúc ấy có thể đo gần như không có công việc.

Ví dụ:

~~~c
/* Mã minh họa tình huống có thể bị tối ưu bỏ. */
void benchmark_body(void) {
    long total = 0;
    for (int i = 0; i < 100000; ++i) {
        total += i;
    }
    /* total không được dùng: compiler có thể lược bỏ công việc. */
}
~~~

Muốn benchmark nghiêm túc cần một **harness ngăn tối ưu hóa sai mục tiêu** và xác minh kết quả mà không đưa quá nhiều overhead vào phần đo. Không nên chữa bằng cách in ra màn hình **trong từng lượt** vì chi phí I/O có thể lấn át thao tác cần đo. Với Java có thể dùng harness được thiết kế phù hợp với JVM; với C/C++ có công cụ benchmark có cơ chế giữ kết quả quan sát được. Chi tiết phụ thuộc runtime và mục tiêu.

### 14.6. Dữ liệu đầu vào ảnh hưởng tối ưu JIT

Hãy thử cùng hàm với:

- Một kiểu dữ liệu cố định.
- Nhiều kiểu dữ liệu luân phiên.
- Nhánh điều kiện gần như luôn đúng.
- Nhánh điều kiện phân bố khoảng 50/50.
- Dữ liệu nhỏ vừa cache CPU và dữ liệu lớn vượt cache.

Một JIT được tối ưu từ profiling của nhóm đầu vào thứ nhất có thể phản ứng khác khi loại dữ liệu thay đổi. Khi đánh giá sản phẩm, nên thử **phân phối đại diện với thực tế** và cả những ca biên, không chỉ một trường hợp giúp engine chạy nhanh nhất.

### 14.7. Memory, compiler CPU và P99 cũng cần báo

Kết quả “mã JIT nhanh hơn 20% về throughput” chưa hoàn chỉnh nếu nó phải dùng **gấp ba RAM**, có P99 tăng do deopt/GC hoặc làm chậm tác vụ khác cùng máy vì compiler chạy nền.

Một báo cáo có thể gồm:

~~~text
Runtime và phiên bản:
CPU, RAM, OS, cấu hình nguồn điện:
Đặc tả đầu ra và dữ liệu kiểm thử:
Thời gian build (nếu được tính):
Cold start:
Warm-up:
Throughput sau warm-up:
P50 / P95 / P99 latency:
Peak RSS / code-cache hoặc tổng RAM được đo:
Tần suất lỗi, timeout, OOM:
Ghi chú về compiler options và tính tái lập:
~~~

Khi có **nhiều yêu cầu đồng thời**, phải xét queueing và tranh chấp CPU. Một chương trình có tốc độ xử lý một luồng tốt chưa chắc đạt P99 tốt nhất ở mức tải 90–100% CPU.

### 14.8. Kết luận về benchmark

**Không có phép đo một con số cho “ngôn ngữ nào nhanh nhất”.** Cần xác định bộ compiler/runtime, thuật toán, dữ liệu, tỷ lệ gọi, trạng thái warm-up và mục tiêu latency/throughput. Các tuyên bố về AOT/JIT nên là **kết luận có điều kiện** trên một workload và môi trường được mô tả đủ rõ để người khác kiểm tra lại.

## 15. Chọn pipeline cho những mục tiêu khác nhau

### 15.1. CLI chạy một lệnh rồi thoát

Một công cụ dòng lệnh nhỏ thường phải:

1. Khởi động.
2. Đọc vài đối số.
3. Xử lý dữ liệu có quy mô vừa phải.
4. In kết quả và thoát.

Nếu tổng thời gian chỉ vài chục mili giây, **chi phí nạp runtime và JIT warm-up** có thể đáng kể so với phần tính toán. Một executable AOT với startup tốt có thể hấp dẫn; nhưng file size, thư viện cần nạp và I/O vẫn phải đo. Một script chạy trong interpreter đã có sẵn trên máy cũng có thể phù hợp hơn nếu ưu tiên **phát triển nhanh và phân phối nội bộ**, không nên khẳng định AOT luôn thắng.

### 15.2. Dịch vụ chạy liên tục nhiều ngày

Một server xử lý hàng triệu yêu cầu có thể tái sử dụng cùng hot paths. JIT/tiered compilation có cơ hội **trả chi phí biên dịch một lần cho nhiều lượt chạy** và chuyên biệt theo traffic thực tế.

Nhưng quyết định còn phụ thuộc:

- Thời gian khởi động khi deploy hoặc autoscale.
- Số tiến trình/replica; nếu mỗi tiến trình JIT lại, chi phí nhân lên.
- Bộ nhớ code cache và heap của từng instance.
- Tần suất restart và rollout.
- Tính ổn định của P99 dưới tải.

Một chiến lược **AOT hoặc AOT kết hợp JIT** vẫn có thể tốt hơn cho startup và vận hành, dù không chắc có throughput lớn nhất sau warm-up.

### 15.3. Serverless và scale-to-zero

Với các hàm được khởi tạo theo yêu cầu và có thể bị dừng khi không dùng:

- **Cold-start latency** là chỉ số quan trọng.
- Thời gian nạp VM, framework và tạo mã có thể chiếm phần lớn một lần gọi ngắn.
- Thời gian build có thể được trả trước trong CI/CD để giảm chi phí của người dùng.
- Một runtime có cơ chế snapshot/preinitialized state có thể thay đổi bức tranh hiệu năng.

Tuy vậy, các hệ thống serverless có chính sách giữ instance ấm khác nhau. Không nên kết luận mọi lời gọi đều cold start hoặc mọi runtime JIT đều kém trong serverless.

### 15.4. Thiết bị nhúng hoặc môi trường bị giới hạn

Với firmware hoặc thiết bị có RAM ít, CPU yếu và hạn chế quyền thực thi động:

- AOT có thể giảm nhu cầu chứa compiler runtime/JIT code cache.
- Mã được sinh trước cho **đúng kiến trúc đích**.
- Cần xem kích thước binary, stack, heap, yêu cầu thư viện và cập nhật.
- Một interpreter rất nhỏ vẫn có thể phù hợp với **tập lệnh điều khiển hạn chế**, nếu script cần thay đổi mà firmware không muốn build lại.

Một interpreter đơn giản có thể dùng ít code native hơn một runtime JIT phức tạp, nhưng nếu script chạy vòng tính toán dày đặc thì chi phí dispatch có thể cao. Lựa chọn phụ thuộc **điều kiện vận hành thực tế**.

### 15.5. IDE, REPL và môi trường giáo dục

Trong **REPL (Read–Eval–Print Loop)** hoặc notebook, người dùng muốn nhập một đoạn code và thấy kết quả ngay, sửa rồi chạy lại. Một interpreter hoặc compiler incremental có thể cung cấp **chu trình phản hồi nhanh** mà không phải build lại toàn bộ chương trình.

Một runtime REPL vẫn có thể JIT khi một hàm được gọi nhiều lần; một compiler AOT cũng có thể hỗ trợ incremental build. Tính tương tác **không bắt buộc** mọi phép toán đều được thông dịch AST.

### 15.6. Ứng dụng có plugin hoặc khả năng mở rộng động

Một ứng dụng cho phép người dùng cài plugin có thể dùng:

- Script chạy qua interpreter được cấp quyền rõ.
- Bytecode chạy qua một VM.
- Plugin native tuân thủ ABI và quy tắc cấp quyền.
- Module Wasm trong môi trường host được kiểm soát.

Yêu cầu quyết định gồm **khả năng tương thích, phiên bản, quản lý quyền, cô lập, chi phí tải, độ trễ thực thi và chính sách cập nhật**. Không có hình thức plugin nào **tự an toàn** nếu host cấp quyền quá rộng hoặc có lỗ hổng.

### 15.7. Bảng lựa chọn sơ bộ

| Bối cảnh | Yếu tố ưu tiên | Pipeline đáng cân nhắc | Điều phải đo/kiểm chứng |
| --- | --- | --- | --- |
| CLI ngắn | Cold start, gói cài đặt | AOT hoặc runtime nhẹ | Startup toàn phần, I/O, file size |
| Server chạy dài | Throughput, P99, RAM | JIT/tiered, AOT+JIT hoặc AOT | Warm-up, GC, code cache, tail latency |
| Serverless | Cold-start + scale-out | AOT, precompiled images, runtime tối ưu startup | Số lần cold start, thời gian sẵn sàng |
| Thiết bị RAM thấp | RAM, quyền thực thi, deadline | AOT hoặc interpreter gọn theo workload | Peak RAM, kích thước mã, worst-case latency |
| REPL/notebook | Thời gian phản hồi khi sửa code | Interpreter, incremental compiler, JIT nếu cần | Latency tương tác và độ ổn định phiên làm việc |
| Script cấu hình/plugin | Di động, cô lập và quyền | VM/interpreter/Wasm/native plugin theo mô hình | Giới hạn quyền, ABI/API, timeout, cập nhật |
| Batch xử lý lớn | Tổng CPU và I/O | AOT, JIT tối ưu hoặc vectorized engine | Throughput, thuật toán, memory bandwidth |

Đây là **gợi ý các hướng cần đánh giá**, không phải bảng xếp hạng hay cam kết rằng một phương án luôn thắng. Chọn sau khi xác định đặc tả, môi trường triển khai, ràng buộc về tính đúng và số liệu workload.

### 15.8. Một quy trình lựa chọn thực tế

1. **Xác định kết quả phải đúng thế nào** và những lỗi không được phép xảy ra.
2. **Xác định workload:** số lần gọi, số vòng lặp, input size, tỷ lệ code nóng/lạnh.
3. **Xác định môi trường:** kiến trúc CPU, OS, runtime cho phép, quyền JIT, RAM.
4. **Tách chi phí:** build, startup, warm-up, hot-loop, I/O và GC.
5. **Liệt kê giải pháp khả thi:** interpreter, native AOT, bytecode VM, JIT hoặc kết hợp.
6. **Làm prototype/baseline** giữ nguyên thuật toán và kiểm tra đầu ra.
7. **Benchmark công bằng** cả cold và warm, đo P95/P99/RAM nếu liên quan.
8. **Kiểm tra khả năng vận hành:** cập nhật, debug, monitoring, bảo mật và lỗi tài nguyên.
9. **Chọn phương án đáp ứng ràng buộc** với tổng chi phí hợp lý, không chỉ tốc độ đỉnh.

## 16. Liên hệ với hệ điều hành, mạng, cơ sở dữ liệu và phần cứng

### 16.1. Hệ điều hành nạp tiến trình, không “hiểu mọi ngôn ngữ”

Khi yêu cầu chạy một executable native, hệ điều hành thường tham gia:

1. Kiểm tra định dạng file thực thi và quyền truy cập.
2. Tạo ngữ cảnh tiến trình và không gian địa chỉ ảo.
3. Ánh xạ mã, dữ liệu và các thư viện cần thiết.
4. Chuẩn bị stack và thông tin khởi động.
5. Chuyển điều khiển tới điểm khởi chạy phù hợp theo ABI.

Với một script `app.py`, hệ điều hành thông thường **không trực tiếp hiểu từng lệnh Python**. Nó chạy **trình thông dịch/runtime** đã được triển khai bằng mã máy trên nền tảng, rồi runtime xử lý script. Một lệnh shell như `python app.py` thực chất yêu cầu chạy **executable Python** với đường dẫn script làm dữ liệu/đối số.

~~~mermaid
flowchart TD
    A["Yêu cầu chạy script"] --> B["OS nạp executable của Python runtime"]
    B --> C["Runtime đọc mã nguồn / bytecode"]
    C --> D["Interpreter / compiler runtime thực hiện chương trình"]
    D --> E["CPU chạy mã native của runtime hoặc mã được sinh"]
    E --> F["OS services: file, network, memory, scheduling"]
~~~

Ngay cả ở đường AOT, chương trình vẫn có thể cần **system call**, cấp phát bộ nhớ, I/O và lập lịch của OS. Một cách thực thi không “bỏ qua” hệ điều hành chỉ vì mã đã được biên dịch thành native.

### 16.2. CPU và máy ảo bytecode ở những tầng khác nhau

Các lệnh x86-64/AArch64 được CPU thực hiện theo kiến trúc máy. Một opcode tự thiết kế như `PUSH 2` trong VM của mục 5 được **phần mềm interpreter đọc và xử lý**. Máy ảo Java hay WebAssembly là các tầng mô hình thực thi do môi trường phần mềm cung cấp.

Đồng thời, từ **virtual machine** còn có nghĩa rộng khác trong hạ tầng điện toán: máy ảo hệ điều hành được hypervisor chạy trên phần cứng. **JVM/bytecode VM và máy ảo chạy một hệ điều hành khách** không phải cùng loại chỉ vì cùng có chữ “VM”.

Không nên suy rằng chạy Java bytecode qua JVM đồng nghĩa phải cài một máy ảo Linux hoàn chỉnh; cũng không nên nhầm **CPU emulator**, **hypervisor** và **bytecode interpreter** thành cùng một cơ chế.

### 16.3. Tương tác bộ nhớ và cache CPU

Độ trễ chương trình không chỉ do số lệnh được thông dịch hay biên dịch:

- CPU có các tầng cache, bộ dự đoán nhánh và thực thi ngoài thứ tự theo kiến trúc/microarchitecture.
- Phần dữ liệu không vừa cache có thể làm tăng chi phí đọc RAM.
- Runtime managed có thể dùng **garbage collection** và layout object khác với biểu diễn cấu trúc C.
- JIT có thể chuyên biệt code theo kiểu và hướng truy cập dữ liệu đã quan sát.
- AOT có thể dùng vectorization, link-time optimization hoặc profile-guided optimization.

Hai phiên bản dùng cùng số phép cộng có thể có tốc độ khác đáng kể nếu một bản tạo nhiều object rời rạc còn bản kia dùng mảng giá trị liên tiếp. Vì thế **chọn biểu diễn dữ liệu và thuật toán** thường có tác động lớn ít nhất ngang với chọn AOT hay JIT.

### 16.4. Mạng: truyền source, bytecode hay native artifact?

Một phần mềm phân phối qua mạng có thể gửi:

- **Source code:** máy nhận có công cụ parse/biên dịch hoặc interpreter phù hợp.
- **Bytecode/IR:** máy nhận cần VM/runtime hiểu định dạng.
- **Native binary:** máy nhận cần phù hợp OS/CPU/ABI hoặc lớp tương thích.
- **Container image:** gói filesystem và phụ thuộc runtime, nhưng **không biến mã máy của kiến trúc này thành mã chạy trực tiếp trên kiến trúc khác**.

Việc chọn hình thức phân phối ảnh hưởng **kích thước download, cập nhật, cache, kiểm tra chữ ký, tính tương thích và startup**. Một gói bytecode có thể rất di động khi runtime đã được cài, nhưng chi phí triển khai runtime không tự biến mất.

### 16.5. Database query engine cũng có các giai đoạn giống compiler

Một truy vấn SQL điển hình có thể qua:

~~~mermaid
flowchart LR
    A["Câu SQL"] --> B["Parser / binder / kiểm tra tên"]
    B --> C["Biểu diễn truy vấn logic"]
    C --> D["Query optimizer"]
    D --> E["Physical execution plan"]
    E --> F["Executor: operators / vectorization / codegen"]
    F --> G["Đọc dữ liệu và trả hàng"]
~~~

Một **query optimizer** có vai trò tương tự một compiler ở chỗ biến biểu diễn logic sang kế hoạch thực hiện. Một hệ quản trị có thể **thông dịch một execution plan**, thực hiện từng operator được cài sẵn, vectorize thao tác trên các batch, hoặc **sinh mã/JIT một phần biểu thức**.

Tuy nhiên, “compile SQL thành query plan” không mặc nhiên nghĩa là đã sinh **mã máy native cho toàn bộ truy vấn**. Cụ thể hơn:

- **Logical plan:** mô tả các phép biến đổi/quan hệ.
- **Physical plan:** chọn thao tác thực thi như scan, join, index lookup.
- **Generated code:** nếu engine hỗ trợ, có thể tạo mã thực hiện một số đoạn xử lý.

Lưu lại plan và tái sử dụng có thể giảm chi phí tối ưu, nhưng **có rủi ro kế hoạch cũ không phù hợp khi phân bố dữ liệu thay đổi**. Hiệu năng vẫn phụ thuộc chỉ mục, thống kê, bộ nhớ, I/O và mức độ chọn lọc, không chỉ chi phí “biên dịch truy vấn”.

### 16.6. Nhiều vòng lập trình trong một ứng dụng web

Trong một hệ thống web:

~~~text
Trình duyệt:
  JavaScript / Wasm runtime
        ↓ HTTP
Máy chủ:
  service viết bằng một ngôn ngữ có AOT/JIT/interpreter
        ↓ SQL
Cơ sở dữ liệu:
  parser + optimizer + executor
        ↓
Đĩa / bộ nhớ / network stack của OS
~~~

Có thể cùng lúc tồn tại:

- JavaScript JIT trong trình duyệt.
- Native executable hoặc .NET/JVM trên máy chủ.
- SQL query optimizer có thể sinh kế hoạch và runtime executor.
- Thư viện native thực hiện nén, TLS hoặc xử lý dữ liệu.

Độ trễ HTTP không thể được giải thích chỉ bằng “backend có JIT hay không”: mạng, kết nối, I/O, DB và số lượt gọi có thể chiếm phần lớn thời gian.

### 16.7. GPU, shader và các trình dịch chuyên biệt

Một ứng dụng đồ họa hoặc học máy có thể mô tả kernel/shader ở một ngôn ngữ trung gian. Driver và runtime có thể **biên dịch cho GPU cụ thể** ở lúc build, nạp shader hoặc thực thi lần đầu. Đây là một biến thể thực tế của việc **tách biểu diễn chương trình khỏi mã lệnh phần cứng cuối cùng**.

Một kernel GPU chạy nhanh chưa chắc làm cả chương trình nhanh nếu chi phí **truyền dữ liệu CPU↔GPU**, khởi tạo kernel hoặc đồng bộ quá lớn. Phải đo **pipeline đầy đủ** và biết các bước nào thực sự được thực hiện trên thiết bị.

### 16.8. Bảo mật và ranh giới tin cậy của một hệ thống nhiều runtime

Mỗi tầng có bề mặt tin cậy:

- Trình biên dịch/assembler/linker nhận dữ liệu build.
- Interpreter/JIT nhận bytecode, metadata và chương trình runtime.
- OS quản lý quyền tiến trình.
- Browser hoặc host quyết định cấp quyền cho WebAssembly, script hoặc extension.
- Cơ sở dữ liệu áp dụng quyền truy vấn và ràng buộc giao dịch.

Sự có mặt của một **VM hoặc verifier** là một lớp hỗ trợ, không thể thay thế **xác thực, phân quyền, kiểm tra dữ liệu, giới hạn CPU/RAM và cập nhật lỗi bảo mật**. Một chương trình hợp lệ về cú pháp và bytecode vẫn có thể gây ra truy vấn sai, tiêu tốn tài nguyên hoặc tiết lộ dữ liệu nếu được cấp quyền quá rộng.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng hơn |
| --- | --- |
| “Biên dịch nghĩa là luôn ra mã máy.” | Compiler có thể tạo IR, bytecode hoặc một ngôn ngữ nguồn khác. |
| “Thông dịch nghĩa là không có bước biên dịch.” | Một chương trình có thể biên dịch sang bytecode rồi thông dịch bytecode. |
| “AOT và JIT là hai loại ngôn ngữ.” | Chúng mô tả **thời điểm sinh mã** trong một pipeline cụ thể. |
| “Một ngôn ngữ chỉ có thể biên dịch hoặc thông dịch.” | Các trình triển khai và giai đoạn xử lý có thể kết hợp cả hai. |
| “Python chỉ được đọc từng dòng văn bản gốc rồi chạy.” | CPython thông thường biên dịch source thành bytecode trước khi runtime thực thi. |
| “Java bytecode là mã máy của CPU.” | Bytecode là lệnh của JVM, được VM thực thi bằng các chiến lược khác nhau. |
| “Bytecode chắc chắn có opcode dài đúng một byte.” | Định dạng có thể dùng opcode và toán hạng nhiều byte hoặc cấu trúc phức tạp. |
| “JIT luôn nhanh hơn AOT.” | JIT có warm-up/compile overhead; AOT có thể tối ưu mạnh, PGO và startup tốt. |
| “AOT luôn nhanh hơn interpreter.” | Phải so cùng thuật toán, dữ liệu, runtime, I/O và mục tiêu đo; trường hợp nhỏ có thể khác. |
| “JIT tối ưu thì không bao giờ phải quay lại interpreter.” | Guard/deopt/fallback có thể cần khi giả định runtime không còn đúng. |
| “Dùng ngôn ngữ kiểu tĩnh nghĩa là AOT.” | Kiểu tĩnh và thời điểm biên dịch là hai trục độc lập. |
| “Dùng kiểu động thì không thể sinh mã máy.” | JIT hoặc AOT có thể sinh native code cho ngôn ngữ kiểu động. |
| “Đã compile thì không còn lỗi runtime.” | Dữ liệu, I/O, lỗi logic, giới hạn bộ nhớ và concurrency vẫn có thể gây lỗi. |
| “Native binary không cần runtime.” | Có thể vẫn cần thư viện, bộ cấp phát, GC, loader và dịch vụ OS. |
| “Biên dịch trước bảo đảm mã chạy mọi nơi.” | Native phụ thuộc kiến trúc, OS, ABI và thư viện; bytecode cần VM phù hợp. |
| “JIT chỉ cần để chương trình chạy một lần rồi nó sẽ nóng.” | Warm-up phụ thuộc runtime, hotness, input và các tầng compiler. |
| “JIT code lúc nào cũng được lưu trên đĩa để dùng lần sau.” | Nhiều JIT chỉ giữ mã trong bộ nhớ tiến trình, không có cache bền vững. |
| “Interpreter tự tạo sandbox.” | Sandbox/phân quyền là cơ chế riêng; interpreter vẫn có thể truy cập quyền của host. |
| “Có verifier nghĩa là chương trình không thể chạy sai logic.” | Verifier kiểm tra những ràng buộc hình thức, không chứng minh nghiệp vụ. |
| “AOT không có độ trễ đột biến.” | I/O, page fault, GC, allocator, lock và tải OS vẫn có thể gây tail latency. |
| “JIT dùng profiling nên luôn biết đầu vào tương lai.” | Profiling chỉ thấy **những gì đã quan sát**, dữ liệu về sau có thể khác. |
| “SQL được compile nghĩa là toàn bộ query thành mã CPU.” | Nhiều engine chuyển SQL sang execution plan rồi interpret/execute operators. |
| “Một benchmark đủ nói tốc độ của cả ngôn ngữ.” | Cần so workload, thuật toán, runtime, compiler flags, cold/warm và phần cứng. |
| “AOT/JIT quyết định GC hay memory safety.” | Ngữ nghĩa ngôn ngữ và runtime quyết định nhiều bảo đảm; không suy trực tiếp từ thời điểm biên dịch. |

### 17.1. Năm cặp khái niệm cần phân biệt khi đọc tài liệu

**Compiler vs interpreter:** chuyển đổi biểu diễn chương trình **so với** thực thi biểu diễn bằng một thành phần phần mềm.

**AOT vs JIT:** thời điểm biên dịch **trước giai đoạn chạy** so với **trong lúc chạy**.

**Bytecode vs native code:** bộ lệnh của VM **so với** lệnh của kiến trúc CPU đích.

**Static vs dynamic typing:** thời điểm/cách kiểm tra quan hệ kiểu, **không quyết định** pipeline thực thi.

**Cold start vs steady-state throughput:** thời gian sẵn sàng/lần gọi đầu **so với** năng suất khi đã chạy ổn định.

Nếu một lời giải thích dùng một thuật ngữ để trả lời cả hai vế của một cặp, hãy hỏi lại “**đang nói đến biểu diễn, thời điểm, cách thực thi hay hành vi người dùng quan sát?**”.

## 18. Bài tập thực hành, kiểm tra hiểu biết và tổng kết

### Bài 1 — Xác định các tầng trong pipeline

**Đề:** Một công cụ chuyển mã nguồn ngôn ngữ X thành bytecode Y trước lúc ứng dụng phát hành. Khi chạy, một VM đọc bytecode Y và thực hiện từng lệnh. Hãy trả lời:

1. Có biên dịch không?
2. Có thông dịch không?
3. Có JIT không?
4. Bytecode Y có phải mã máy của CPU không?

**Đáp án định hướng:** (1) Có, từ source X sang Y trước lúc chạy; theo ranh giới này là **AOT tới bytecode**. (2) Có, VM **thông dịch bytecode**. (3) Chưa có thông tin nào cho thấy VM sinh mã máy khi chạy, nên **không thể khẳng định có JIT**. (4) Không nhất thiết; nếu Y là bộ lệnh do VM định nghĩa thì nó **khác native machine code**.

Điểm mấu chốt là phải chỉ ra **đối tượng nào được biên dịch** và **đối tượng nào được thông dịch**, thay vì dùng một nhãn cho toàn bộ hệ thống.

### Bài 2 — Tự tạo bytecode cho một biểu thức

**Đề:** Với ngôn ngữ nhỏ ở mục 4–5, hãy viết bytecode dạng postfix/stack cho biểu thức \(2\times(3+4)\) và truy vết stack.

**Gợi ý đáp án:**

~~~text
PUSH 2    stack = [2]
PUSH 3    stack = [2, 3]
PUSH 4    stack = [2, 3, 4]
ADD       stack = [2, 7]
MUL       stack = [14]
~~~

Vì kết quả cuối là 14 và stack chỉ còn một giá trị, đoạn code phù hợp với ngữ nghĩa biểu thức. Hãy tự dùng `compile_expression(Multiply(Literal(2), Add(Literal(3), Literal(4))))` để kiểm tra dãy lệnh.

### Bài 3 — Thêm lệnh SUB vào VM

**Đề:** Mở rộng ngôn ngữ AST và máy ảo stack để hỗ trợ `Subtract(left,right)`, tương ứng phép trừ **left − right**. Vì sao thứ tự lấy toán hạng từ stack quan trọng?

**Gợi ý:** với `SUB`, cần lấy:

~~~python
right = stack.pop()
left = stack.pop()
stack.append(left - right)
~~~

Nếu lấy `left` bằng pop đầu tiên rồi làm `left-right`, kết quả có thể bị đảo dấu. Ví dụ bytecode `PUSH 10; PUSH 3; SUB` phải ra **7**, không phải −7. Trong `compile_expression`, hãy phát sinh code cho cây con trái, sau đó cây con phải, cuối cùng phát sinh `SUB`. Đồng thời kiểm tra **stack có ít nhất hai phần tử** trước khi thực hiện.

### Bài 4 — Phát hiện bytecode không hợp lệ

**Đề:** Điều gì xảy ra nếu VM nhận `[("ADD", None)]` hoặc `[("PUSH", 5), ("PUSH", 7)]`?

**Đáp án:** trường hợp đầu **thiếu hai toán hạng** và cần báo lỗi; trường hợp sau kết thúc với **hai phần tử** trên stack, vi phạm hợp đồng một biểu thức phải có một kết quả. Một VM thực tế có thể dùng verifier để kiểm tra điều kiện stack và điều khiển luồng trước khi chạy, nhưng verifier **không thay thế** việc kiểm tra mọi quy tắc cần thiết trong runtime hoặc logic chương trình.

### Bài 5 — Trình bày chính xác các bước với C

**Đề:** Có file `hello.c` và lệnh `cc hello.c -o hello`. Hãy giải thích vai trò compile, link, load và execute. Liệu file `hello` có nhất thiết chạy trên mọi CPU/hệ điều hành không?

**Gợi ý:** compiler driver có thể thực hiện **biên dịch mã nguồn thành mã đối tượng**, liên kết các symbol/thư viện, sinh executable; khi yêu cầu chạy, hệ điều hành **nạp** rồi CPU thực hiện mã máy. Binary phụ thuộc **ISA, ABI, OS và thư viện**; “viết bằng C” không tạo khả năng chạy native trên mọi nền tảng.

### Bài 6 — Java đã compile sao vẫn JIT?

**Đề:** Một học viên nói: “`javac` đã biên dịch ra `.class`, nên JVM không có lý do gì để JIT.” Phản biện.

**Đáp án:** `javac` thường tạo **Java bytecode**, không nhất thiết native code cho CPU đang chạy. JVM có thể thông dịch bytecode hoặc **JIT** những phần hot thành native code, nhờ thông tin runtime và giảm chi phí thực thi lặp. Đây là **hai giai đoạn biên dịch với đầu ra và thời điểm khác nhau**.

### Bài 7 — Tính điểm hòa vốn của JIT

**Đề:** Một đoạn code được thông dịch với chi phí 8 \(\mu s\) mỗi lượt. Mã JIT chạy hết 3 \(\mu s\) mỗi lượt; compiler JIT tốn 50 ms. Giả sử có thể JIT ngay từ đầu (\(h=0\)) và bỏ qua chi phí khác. Cần bao nhiêu lượt gọi để JIT **thật sự tiết kiệm tổng thời gian**?

**Giải:**

\[
N>\frac{50{,}000}{8-3}=10{,}000.
\]

Vì muốn **nhỏ hơn nghiêm ngặt**, số lượt nguyên tối thiểu là **10.001**. Ở đúng 10.000 lượt, mô hình cho **hòa vốn**, không phải thắng. Nếu runtime chỉ JIT sau 2.000 lần gọi, ngưỡng chuyển lên \(N>12{,}000\), giả sử các chi phí khác giữ nguyên.

### Bài 8 — Cold start khác throughput

**Đề:** Hai phương án cùng trả kết quả đúng:

| Phương án | Startup mỗi tiến trình | Thời gian/yêu cầu sau startup |
| --- | ---: | ---: |
| A | 30 ms | 2 ms |
| B | 5 ms | 3 ms |

Giả sử một tiến trình xử lý N yêu cầu **tuần tự**, không warm-up khác, không I/O thêm. Với N nào A có tổng thời gian thấp hơn B?

**Giải:**

\[
30+2N<5+3N
\quad\Longleftrightarrow\quad N>25.
\]

A tốt hơn khi **N ≥ 26**, B tốt hơn khi **N ≤ 24**, hai bên hòa ở N = 25. Đây là mô hình minh họa: nếu nhiều tiến trình khởi động lại hoặc có JIT warm-up, cần thêm số lần restart và chi phí thay đổi theo thời gian.

### Bài 9 — JIT không được đổi nghĩa phép cộng JavaScript

**Đề:** Một JIT nhận thấy `combine(a,b)` luôn được gọi với số và tạo mã máy cộng số. Sau đó người dùng gọi `combine("2",3)`. Điều kiện nào phải được giữ?

**Gợi ý:** theo ngữ nghĩa JavaScript thông thường, kết quả phải là `"23"` trong ví dụ. Mã chuyên cho số phải có **guard hoặc cách fallback** phù hợp, thay vì tự trả 5. Tối ưu có giả định chỉ hợp lệ khi mọi đường thực thi **tuân thủ hợp đồng ngôn ngữ**.

### Bài 10 — Một benchmark có vấn đề gì?

**Đề:** Người A chạy chương trình Python đọc và phân tích 10 triệu dòng CSV, tính thời gian từ khi tiến trình bắt đầu tới khi in xong kết quả. Người B chạy executable C++ nhận **các số đã được parse sẵn trong RAM**, chỉ đo hàm cộng ở trạng thái nóng. B tuyên bố C++ nhanh hơn Python “do được AOT”.

**Gợi ý:** hai bài toán được đo **không tương đương**: A gồm startup, I/O, parse và tính tổng; B chỉ gồm phép cộng, dữ liệu đã được chuẩn bị. Cần giữ cùng dữ liệu, bước xử lý, đầu ra, ranh giới đo và môi trường; rồi phân biệt **ảnh hưởng thuật toán, thư viện, cấu trúc dữ liệu, compiler và runtime**. Kết quả hiện tại không chứng minh nguyên nhân được khẳng định.

### Bài 11 — Ưu tiên startup hay throughput?

**Đề:** Một hàm serverless thường bị scale-to-zero, nhận một request, xử lý 3 ms rồi instance biến mất. Một server khác chạy liên tục, xử lý một triệu request cùng loại mỗi giờ. Chọn hướng đánh giá cho AOT/JIT.

**Gợi ý:** serverless cần nhấn mạnh **cold-start và thời gian cả lời gọi**; AOT hoặc runtime có startup thấp có thể có lợi. Server sống lâu có cơ hội **phân bổ chi phí JIT**, nên đo throughput, RAM, P99 và phản ứng khi loại dữ liệu thay đổi. Không chọn chỉ từ nhãn AOT/JIT; phải chạy benchmark trên đúng runtime và workload.

### Bài 12 — Bytecode VM có tự bảo mật dữ liệu?

**Đề:** Một plugin người dùng được nạp vào interpreter bytecode có khả năng gọi API đọc file và gửi mạng của host. Liệu chỉ dùng bytecode thay cho native plugin đã đủ bảo vệ dữ liệu?

**Đáp án:** chưa. Nếu host cấp API đọc file và mạng quá rộng, plugin vẫn có thể làm những việc nguy hiểm **qua API hợp lệ**. Cần chính sách **quyền tối thiểu, sandbox/cách ly, giới hạn CPU/RAM/thời gian, xác minh module và kiểm soát API**. Một bytecode verifier chỉ kiểm tra một số tính chất hình thức, không phải hệ thống phân quyền toàn diện.

### Bài 13 — SQL có “biên dịch” hay không?

**Đề:** Một DBMS parse SQL thành logical plan, tối ưu thành physical plan, rồi chạy các operator bằng mã native có sẵn trong engine. Có thể nói SQL đã được compile? Có thể nói DB đã JIT toàn bộ truy vấn thành mã máy?

**Gợi ý:** có thể gọi việc chuyển SQL sang kế hoạch là **compilation/optimization của truy vấn** theo nghĩa biến đổi biểu diễn. Nhưng không đủ căn cứ để nói đã **JIT mã máy mới**: engine có thể chỉ **diễn giải/thực hiện một execution plan** bằng các operator native có sẵn. Cần biết runtime thực tế có làm code generation hay không.

### Bài 14 — Cùng ngôn ngữ, hai trình triển khai

**Đề:** Một ngôn ngữ X có compiler sinh native AOT và có interpreter AST. Hai cách thực thi có thể cùng đúng không? Khi nào kết quả có thể khác?

**Gợi ý:** nếu cả hai tuân thủ đặc tả ngôn ngữ, chúng nên trả **cùng hành vi được cam kết** cho đầu vào hợp lệ. Kết quả có thể khác khi chương trình dựa vào hành vi không được định nghĩa, phụ thuộc implementation, giới hạn tài nguyên, lỗi runtime hoặc trình triển khai có bug. Việc “đã biên dịch” không tự tạo ngữ nghĩa mới cho X.

### Bài 15 — AOT không làm mất runtime

**Đề:** Một executable AOT dùng thư viện TLS, garbage collector và ghi file log. Người dùng tuyên bố “không cần runtime nữa vì chương trình đã native”. Hãy chỉ ra điều thiếu.

**Gợi ý:** mã native vẫn có thể cần **runtime library**, bộ quản lý bộ nhớ, dynamic loader, TLS implementation và system call. AOT quyết định **thời điểm sinh mã**, không tự loại bỏ mọi thư viện và dịch vụ cần thiết khi chạy.

### Bài 16 — Thiết kế một báo cáo benchmark

**Đề:** Lập kế hoạch so một ứng dụng chạy qua bytecode interpreter và cùng ứng dụng được JIT tối ưu. Chỉ cần mô tả thí nghiệm, không cần chạy.

**Gợi ý:** công bố phiên bản compiler/runtime, CPU/OS, bộ dữ liệu, thuật toán và đáp án tham chiếu. Đo **startup**, **warm-up**, **throughput**, **P50/P95/P99**, **CPU compiler**, **RAM/code cache**, số lỗi. Thực hiện nhiều lần với dữ liệu **ổn định kiểu và thay đổi kiểu**, ghi điều kiện deopt nếu theo dõi được. Trình bày cả trường hợp chạy ngắn và chạy dài để phân biệt lợi ích JIT khi được tái sử dụng.

### 18.1. Câu hỏi tự kiểm tra nhanh

**1. Biên dịch có luôn tạo mã máy native không?**  
Không. Nó có thể tạo bytecode, IR hoặc dạng đích khác.

**2. Một chương trình đã được biên dịch thành bytecode còn được thông dịch không?**  
Có thể. Runtime có thể đọc và thực hiện từng opcode bytecode.

**3. AOT và JIT khác nhau ở điều gì cốt lõi?**  
Ở **thời điểm tạo dạng mã đích** so với giai đoạn chạy đang xét.

**4. JIT có bắt buộc phải chờ một hàm “nóng” mới biên dịch không?**  
Không. Một số pipeline biên dịch JIT khi bắt đầu thực thi một phương thức; hotness-based optimization là một chiến lược phổ biến, không phải định nghĩa JIT.

**5. Vì sao JIT cần guard và deopt?**  
Để bảo đảm code chuyên biệt theo giả định runtime không làm sai ngữ nghĩa khi dữ liệu hoặc điều kiện thay đổi.

**6. Python có bao giờ biên dịch không?**  
Có. Ví dụ CPython thông thường biên dịch source thành bytecode/code object rồi runtime thực thi.

**7. Java `.class` thường là mã máy của CPU đích?**  
Không. Nó thường chứa bytecode JVM, có thể được runtime thông dịch hoặc JIT/AOT tiếp.

**8. Một compiled binary có tự chạy trên mọi hệ điều hành?**  
Không. Phụ thuộc ISA, ABI, OS, thư viện và định dạng executable.

**9. Kiểu tĩnh có đồng nghĩa AOT?**  
Không. Static/dynamic typing là trục khác với AOT/JIT.

**10. JIT làm chương trình nhanh hơn ngay từ lần gọi đầu tiên?**  
Không được bảo đảm. Có thể phải trả chi phí compile, warm-up và runtime trước khi có lợi.

**11. Thông dịch có bảo đảm an toàn với mã không tin cậy?**  
Không. Cần sandbox, kiểm soát quyền và tài nguyên theo mô hình đe dọa.

**12. Phải đo gì khi so AOT/JIT trong một dịch vụ?**  
Ít nhất xác định ranh giới build/startup/warm-up/run, kết quả đúng, throughput, latency phân vị và bộ nhớ theo workload.

### 18.2. Sơ đồ tổng kết các con đường thực thi

~~~mermaid
flowchart TD
    A["Source code"] --> B["Parser / AST / IR"]
    B --> C["AOT compiler → native"]
    B --> D["Compiler → bytecode"]
    B --> E["AST interpreter"]
    C --> Z["CPU chạy mã native"]
    D --> F["Bytecode VM / interpreter"]
    D --> G["JIT compiler → native"]
    F --> H["Profiling / code hot"]
    H --> G
    G --> Z
    E --> I["CPU chạy native code của interpreter"]
    F --> I
~~~

Sơ đồ trên gom các **đường lựa chọn** của nhiều pipeline khác nhau; nó không ngụ ý một chương trình bắt buộc đi qua mọi nhánh. Biên dịch AOT sang bytecode và JIT từ bytecode có thể cùng có mặt trong một chương trình; một interpreter đơn giản có thể chạy mà không có JIT; một executable native có thể chạy mà không cần compiler runtime.

### 18.3. Kết luận

**Biên dịch** là chuyển đổi biểu diễn chương trình; **thông dịch** là thực thi một biểu diễn bằng một thành phần phần mềm; **AOT** và **JIT** mô tả khi nào công việc biên dịch được thực hiện so với quá trình chạy. **Bytecode/IR**, **mã máy** và **runtime** nằm ở những tầng khác nhau, nên không thể phân loại ngôn ngữ thành hai nhóm cứng “biên dịch” và “thông dịch” rồi suy ra mọi tính chất khác.

Các hệ thống hiện đại thường **kết hợp** nhiều cơ chế: AOT mã nguồn thành bytecode, thông dịch hoặc chạy mã baseline lúc đầu, JIT những đoạn được dùng nhiều và fallback khi giả định tối ưu không còn hợp lệ. Ngược lại, AOT native có thể ưu tiên startup và khả năng triển khai dự đoán được, nhưng vẫn phụ thuộc phần cứng, ABI và dịch vụ runtime.

Lựa chọn tốt nhất không bắt đầu bằng nhãn **AOT/JIT** mà bằng **đặc tả đúng đắn, thuật toán, dữ liệu và mục tiêu vận hành**. Hãy đo riêng **build, startup, warm-up, throughput, tail latency, RAM và kích thước sản phẩm**; cân nhắc portability, bảo mật, I/O và hệ điều hành; sau đó chọn pipeline đem lại lợi ích thực tế mà không làm sai các cam kết của chương trình.

Hiểu được các tầng ấy giúp liên kết **ngôn ngữ lập trình** với **logic và tính đúng chương trình**, **thuật toán và cấu trúc dữ liệu**, **phân tích chi phí** và cách chương trình thực thi trên **CPU, máy ảo, hệ điều hành, mạng và cơ sở dữ liệu**. Một chương trình được thiết kế tốt không chỉ cần “chạy được”, mà còn cần **được thực thi theo đúng ngữ nghĩa, trong ngân sách tài nguyên và môi trường mà nó phải phục vụ**.
