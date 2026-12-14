# Vẽ AST giản lược, bảng ký hiệu và CFG cho phương thức Java nhỏ

Khi đọc một cảnh báo phân tích tĩnh, ta thường nhìn thấy một dòng Java và một thông điệp như “possible null dereference”, “array index may be out of bounds” hoặc “unreachable code”. Nhưng analyzer không chỉ nhìn từng dòng riêng lẻ. Nó phân tích cấu trúc chương trình, xác định mỗi tên biến tham chiếu đến khai báo nào, rồi mô hình hóa những đường điều khiển mà chương trình có thể đi qua. Ba biểu diễn cơ bản giúp ta hiểu quá trình đó là **AST (Abstract Syntax Tree)**, **bảng ký hiệu (symbol table)** và **CFG (Control Flow Graph)**.

Trong bài thực hành này, bạn sẽ dùng một phương thức Java nhỏ để tự dựng ba biểu diễn trên. Ta sẽ đi từ source code đến cây cú pháp, xác định scope và binding của từng biến, sau đó vẽ các basic blocks và cạnh điều khiển. Cuối cùng, ta dùng chính những biểu diễn ấy để giải thích một số kết luận dataflow mà analyzer có thể đưa ra.

Bài thuộc chương **Thực hành tổng hợp** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Phạm vi module bao gồm phân tích tĩnh mã nguồn và bytecode Java, control flow, dataflow, abstract interpretation, bug/security rules, đọc cảnh báo và tích hợp analyzer vào build, IDE, CI. Bài này tập trung vào kỹ năng nền: chuyển một phương thức Java nhỏ thành những cấu trúc trung gian có thể kiểm tra bằng mắt.

> **Mục tiêu thực hành:** Từ một method Java, tạo được (1) AST lược giản có cấu trúc, (2) bảng ký hiệu có kiểu và scope, (3) CFG có nhánh true/false, loop, continue, break và điểm kết thúc; sau đó dùng chúng để giải thích luồng giá trị và các điều kiện an toàn.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

1. Phân biệt AST với source text, parse tree, symbol table và CFG.
2. Nhận diện node khai báo, câu lệnh, biểu thức, toán tử, điều kiện và lời gọi trong một method Java.
3. Rút gọn AST mà vẫn giữ được cấu trúc cần thiết cho rule đang phân tích.
4. Lập bảng ký hiệu gồm tên, loại symbol, kiểu dữ liệu, scope, nơi khai báo và các lần đọc/ghi.
5. Phân biệt tên biến với symbol mà tên đó được bind tới; hiểu shadowing và phạm vi sống của local variable.
6. Chia method thành basic blocks và nối các cạnh CFG theo điều kiện thực thi.
7. Mô hình hóa short-circuit evaluation của toán tử `&&`.
8. Xử lý đúng cạnh của `return`, `break` và `continue`.
9. Đọc CFG để suy luận reaching definitions, nullness, array bounds và các đường không thể đi tới.
10. Kiểm tra kết quả vẽ bằng cách lần theo từng nhánh và từng vòng lặp, tránh bỏ sót đường ngoại lệ hoặc nhánh điều kiện.

## 2. Phân biệt bốn biểu diễn

| Biểu diễn | Trả lời câu hỏi | Ví dụ nội dung |
| --- | --- | --- |
| **Source code** | Lập trình viên đã viết những ký tự nào? | Dòng lệnh, dấu ngoặc, comment |
| **AST** | Chương trình có cấu trúc cú pháp nào? | Method, if, while, binary expression, array access |
| **Symbol table** | Mỗi tên định danh là symbol nào, có kiểu và scope gì? | Parameter `values` có kiểu `int[]` |
| **CFG** | Chương trình có thể chuyển từ bước nào sang bước nào? | Nhánh true/false, back edge, return, break |

Các biểu diễn liên quan nhưng không thay thế nhau:

- AST có thể biết một node là phép gọi method, nhưng cần semantic analysis để biết nó gọi overload nào.
- Symbol table có thể cho biết `index` là biến local kiểu `int`, nhưng không tự cho biết tại một điểm cụ thể nó đang có giá trị bao nhiêu.
- CFG thể hiện đường điều khiển, nhưng không tự lưu mọi giá trị runtime; dataflow/abstract interpretation truyền trạng thái qua các node CFG.
- Bytecode có control flow và local-variable slots riêng; nó có thể khác cấu trúc source do compiler sinh bridge methods, synthetic code, lambda và tối ưu hóa.

### 2.1. Parse tree và AST

Parse tree thường phản ánh nhiều chi tiết của grammar, kể cả các node trung gian chỉ phục vụ cú pháp. AST thường loại bỏ bớt chi tiết đó để giữ cấu trúc có ý nghĩa cho compiler và analyzer. Ví dụ, dấu chấm phẩy kết thúc statement có thể không phải node độc lập trong AST; phép cộng vẫn được biểu diễn thành một node binary expression với hai toán hạng.

Một analyzer có thể sử dụng AST riêng của parser, compiler tree API hoặc mô hình trung gian đã chuẩn hóa. Vì vậy, tên class/node trong ví dụ bài học là **nhãn khái niệm**, không phải cam kết về API nội bộ của một công cụ cụ thể.

### 2.2. Symbol table và runtime memory

Symbol table mô tả **danh tính tĩnh** của biến, field, method, type và các tên được resolve. Runtime memory/store mô tả giá trị ở một thời điểm chạy. Ví dụ:

- Symbol: `total` là local variable kiểu `int`, khai báo tại một vị trí trong method.
- Runtime value: ở lần lặp thứ hai, `total` có thể đang bằng `60`.

Không được nhầm hai khái niệm này. Một symbol có thể được gán nhiều giá trị qua các đường điều khiển khác nhau.

## 3. Phương thức Java dùng xuyên suốt bài

Ta phân tích method sau. Giả định đây là method trong một class Java thông thường, dùng cú pháp tương thích Java 8 trở lên:

```java
static int sumWhileBelowLimit(int[] values, int limit) {
    if (values == null) {
        return 0;
    }

    int total = 0;
    int index = 0;

    while (index < values.length && total < limit) {
        int current = values[index];

        if (current < 0) {
            index++;
            continue;
        }

        if (current > 100) {
            break;
        }

        total += current;
        index++;
    }

    return total;
}
```

### 3.1. Hợp đồng và giả định

Method nhận một mảng số nguyên và một giới hạn. Nó:

1. Trả về `0` nếu mảng là `null`;
2. Bắt đầu với `total = 0` và `index = 0`;
3. Tiếp tục khi còn phần tử và tổng hiện tại nhỏ hơn `limit`;
4. Bỏ qua phần tử âm;
5. Dừng sớm khi gặp phần tử lớn hơn `100`;
6. Cộng phần tử từ `0` đến `100`;
7. Trả về tổng.

Method **không bảo đảm tổng cuối cùng nhỏ hơn hoặc bằng `limit`**. Điều kiện được kiểm tra trước mỗi vòng; một phần tử hợp lệ có thể làm tổng vượt qua giới hạn. Ví dụ `values = [60, 70]` và `limit = 100` có thể cho kết quả `130`. Ta giữ hành vi này để luyện đọc CFG: analyzer không được suy ra một invariant sai chỉ từ tên method.

Giả định trong bài:

- `values` là một tham số bình thường; nhánh null được xử lý ngay đầu method.
- `values.length` là độ dài cố định của mảng trong một lần chạy.
- Các phép toán `int` có thể overflow theo semantics Java; bài không thêm giả định rằng tổng luôn nằm trong miền số nguyên không tràn.
- Không xét exception do môi trường ngoài, nhưng có xét khả năng array access nếu điều kiện index bị thay đổi.

### 3.2. Vì sao chọn method này?

Method có đủ cấu trúc để luyện tập nhưng vẫn nhỏ:

- Method parameters và local variables;
- Null check;
- Variable declarations và assignments;
- Field-like array length access và array indexing;
- Toán tử logic short-circuit `&&`;
- Hai câu `if` lồng trong loop;
- `continue` và `break`;
- Loop back edge và return.

Đây là những cấu trúc thường xuất hiện trong các rule về nullness, array bounds, dead code, unreachable branches và dataflow.

## 4. Đọc source trước khi vẽ

Đừng bắt đầu bằng cách vẽ node ngay. Trước hết, chia method thành các vùng:

| Vùng | Source | Vai trò |
| --- | --- | --- |
| A | Method header | Khai báo tên method, parameters và return type |
| B | Null guard | Nếu mảng null thì return sớm |
| C | Initialization | Khởi tạo total và index |
| D | Loop condition | Kiểm tra index còn trong mảng và total còn dưới limit |
| E | Read element | Đọc values[index] vào current |
| F | Negative branch | Tăng index rồi continue |
| G | Upper-bound branch | Break nếu current > 100 |
| H | Accumulation | Cộng current vào total và tăng index |
| I | Final return | Trả total sau khi loop kết thúc |

Một lỗi phổ biến là coi mỗi dòng source là một CFG node. Điều đó không chính xác: một dòng có thể chứa nhiều điều kiện/operation, và một basic block có thể chứa nhiều statements liên tiếp. Ta sẽ phân biệt AST node và CFG basic block ở các phần sau.

## 5. Vẽ AST giản lược

AST mô tả cấu trúc lồng nhau của cú pháp. Với method này, ta không cần liệt kê mọi token hay dấu ngoặc. Ta cần giữ những node mà rule có thể quan tâm: khai báo, điều kiện, phép truy cập mảng, phép gán, loop control và return.

### 5.1. Cây AST cấp cao

```text
MethodDeclaration
├── Modifiers
│   └── static
├── ReturnType
│   └── int
├── Name
│   └── sumWhileBelowLimit
├── Parameters
│   ├── Parameter
│   │   ├── Type: int[]
│   │   └── Name: values
│   └── Parameter
│       ├── Type: int
│       └── Name: limit
└── Body: Block
    ├── IfStatement
    │   ├── Condition: values == null
    │   └── Then: ReturnStatement(0)
    ├── VariableDeclaration: int total = 0
    ├── VariableDeclaration: int index = 0
    ├── WhileStatement
    │   ├── Condition: (index < values.length) && (total < limit)
    │   └── Body: Block
    │       ├── VariableDeclaration: int current = values[index]
    │       ├── IfStatement
    │       │   ├── Condition: current < 0
    │       │   └── Then: Block
    │       │       ├── ExpressionStatement: index++
    │       │       └── ContinueStatement
    │       ├── IfStatement
    │       │   ├── Condition: current > 100
    │       │   └── Then: BreakStatement
    │       ├── ExpressionStatement: total += current
    │       └── ExpressionStatement: index++
    └── ReturnStatement(total)
```

Đây là AST **lược giản theo cấu trúc statement**. Mỗi expression có thể được mở rộng thành các node con; ví dụ:

```text
BinaryExpression: values == null
├── Identifier: values
├── Operator: ==
└── NullLiteral

BinaryExpression: (index < values.length) && (total < limit)
├── BinaryExpression: index < values.length
│   ├── Identifier: index
│   ├── Operator: <
│   └── ArrayLengthAccess
│       └── Identifier: values
└── BinaryExpression: total < limit
    ├── Identifier: total
    ├── Operator: <
    └── Identifier: limit

ArrayAccess
├── Identifier: values
└── Identifier: index
```

### 5.2. AST node quan trọng và lý do giữ lại

| Node khái niệm | Ví dụ | Analyzer có thể dùng để |
| --- | --- | --- |
| MethodDeclaration | `sumWhileBelowLimit` | Xác định method boundary, signature |
| Parameter | `values`, `limit` | Xác định nguồn dữ liệu đầu vào |
| VariableDeclaration | `int total = 0` | Tạo symbol và initial definition |
| IfStatement | `if (current < 0)` | Tạo hai nhánh điều khiển |
| WhileStatement | `while (...)` | Tạo loop header và back edge |
| BinaryExpression | `total < limit` | Phân tích điều kiện và constant/range |
| ArrayLengthAccess | `values.length` | Nhận diện array length và null-sensitive access |
| ArrayAccess | `values[index]` | Kiểm tra index/bounds và data read |
| CompoundAssignment | `total += current` | Đọc giá trị cũ và ghi giá trị mới |
| Increment | `index++` | Read-modify-write của biến index |
| ContinueStatement | `continue` | Chuyển điều khiển tới loop continuation |
| BreakStatement | `break` | Rời khỏi loop |
| ReturnStatement | `return total` | Kết thúc method |

### 5.3. Mở rộng expression thành AST con

Phép gán `total += current` không chỉ là một node “ghi total”. Về mặt ngữ nghĩa, nó đọc `total` hiện tại, đọc `current`, thực hiện phép cộng và ghi kết quả vào `total`. Một AST có thể biểu diễn nó bằng node compound assignment; một IR thấp hơn có thể chuẩn hóa thành:

```text
oldTotal = read(total)
rightValue = read(current)
newTotal = addInt(oldTotal, rightValue)
write(total, newTotal)
```

Tương tự, `index++` là read-modify-write. Khi phân tích dataflow, cần tính cả lần đọc giá trị cũ và lần ghi giá trị mới.

### 5.4. AST không phải CFG

Trong AST, `continue` nằm bên trong nhánh `if (current < 0)` và đứng sau `index++`. AST chỉ cho ta biết nó nằm ở đâu trong cấu trúc cú pháp. CFG mới thể hiện cạnh từ statement đó quay về điều kiện loop. Tương tự, `break` là con của nhánh if trong AST, nhưng CFG nối nó tới điểm thoát loop.

### 5.5. Bài tập nhỏ: tự mở rộng một node

Hãy mở rộng điều kiện:

```java
index < values.length && total < limit
```

thành hai node quan hệ và một node logic AND. Sau đó đánh dấu thứ tự đánh giá. Kết quả:

1. Đánh giá `index < values.length` trước;
2. Nếu false, không đánh giá vế phải;
3. Nếu true, đánh giá `total < limit`;
4. Kết quả AND là true chỉ khi cả hai vế true.

Thứ tự này quan trọng vì Java dùng short-circuit evaluation cho `&&`.

## 6. Lập bảng ký hiệu

Bảng ký hiệu ghi nhận các khai báo và binding. Trong bài này, ta lập bảng cho method và các block scope liên quan.

### 6.1. Các symbol được khai báo

| Symbol ID | Tên | Loại | Kiểu | Scope | Khai báo |
| --- | --- | --- | --- | --- | --- |
| M1 | `sumWhileBelowLimit` | Method | `static int(int[], int)` | Class | Method header |
| P1 | `values` | Parameter | `int[]` | Method | Tham số thứ nhất |
| P2 | `limit` | Parameter | `int` | Method | Tham số thứ hai |
| L1 | `total` | Local variable | `int` | Method body | `int total = 0` |
| L2 | `index` | Local variable | `int` | Method body | `int index = 0` |
| L3 | `current` | Local variable | `int` | While body block | `int current = values[index]` |

M1 là symbol của method. P1/P2 là parameter symbols. L1/L2/L3 là local variable symbols. Các lần xuất hiện của tên biến trong expressions sẽ được resolve về những symbol này.

### 6.2. Phạm vi (scope)

```text
Class scope
└── Method: sumWhileBelowLimit
    ├── Method scope
    │   ├── Parameter P1: values
    │   ├── Parameter P2: limit
    │   ├── Local L1: total
    │   ├── Local L2: index
    │   └── While body block scope
    │       └── Local L3: current
    └── Return type: int
```

`current` chỉ có scope trong block thân vòng lặp. Nó không thể được tham chiếu sau dấu đóng block của `while`. Ngược lại, `total` và `index` được khai báo trong method body nên có thể được tham chiếu trong loop và ở câu return cuối.

### 6.3. Phân biệt khai báo, đọc và ghi

| Tên | Khai báo/khởi tạo | Các lần đọc | Các lần ghi |
| --- | --- | --- | --- |
| `values` | Parameter entry | Null check, `values.length`, `values[index]` | Không có trong method |
| `limit` | Parameter entry | `total < limit` | Không có trong method |
| `total` | Khởi tạo `0` | Điều kiện loop, compound assignment, return | Khởi tạo và `total += current` |
| `index` | Khởi tạo `0` | Điều kiện loop, array access | Khởi tạo, hai nhánh `index++` |
| `current` | Gán từ array element | Hai điều kiện if, compound assignment | Một lần khi khai báo trong mỗi iteration |

Lưu ý: parameter không có phép gán lại trong method, nhưng điều đó không làm nó tự động trở thành `final`. Bảng ký hiệu có thể ghi thêm thuộc tính “effectively final” nếu analyzer cần kiểm tra capture trong lambda; method này không có lambda.

### 6.4. Binding: tên giống nhau không nhất thiết cùng symbol

Nếu method có một block bên trong khai báo biến cùng tên, ta phải xử lý shadowing theo quy tắc Java. Ví dụ:

```java
int total = 0;
{
    int local = 1;
    total += local;
}
return total;
```

Tên `total` trong block vẫn bind tới symbol L1 ở outer scope; `local` là symbol mới trong block con. Nếu một khai báo hợp lệ có tên trùng trong scope lồng nhau, identifier resolution sẽ chọn declaration phù hợp theo lexical scope. Một symbol table chỉ lưu một map tên → kiểu toàn method sẽ không đủ để biểu diễn shadowing.

### 6.5. Bảng ký hiệu còn có thể chứa gì?

Tùy analyzer/compiler, symbol table hoặc semantic model có thể giữ:

- Fully qualified type name và generic arguments;
- Declaring class/interface và inheritance;
- Method descriptor/overload;
- Visibility, static/final, annotations;
- Nullness contract và ownership annotations;
- Source location, bytecode location;
- Capture/closure information;
- Constant value hoặc compile-time constant;
- Module/package và classpath origin.

Không phải mọi thông tin này đều nằm trong một bảng duy nhất. Một compiler thường có nhiều cấu trúc semantic khác nhau; “symbol table” trong bài là cách gọi tổng quát cho tập thông tin khai báo và binding.

## 7. Từ AST sang CFG

CFG là đồ thị có hướng:

- **Node** đại diện basic block hoặc một đơn vị điều khiển;
- **Edge** đại diện khả năng chuyển điều khiển;
- **Entry** là điểm bắt đầu method;
- **Exit** là điểm kết thúc method;
- Nhánh có thể gắn điều kiện true/false;
- Loop tạo cạnh quay lại (back edge);
- Return kết thúc method; break/continue chuyển tới đích điều khiển tương ứng.

### 7.1. Basic block là gì?

Basic block là chuỗi statements có một điểm vào và một điểm ra theo control flow thông thường, không có nhánh đi vào giữa block và không có nhánh rẽ ra giữa block. Một CFG có thể gộp nhiều statements tuần tự vào cùng block.

Trong bài này, ta chọn các block nhỏ để dễ học. Vì vậy, mỗi điều kiện hoặc thao tác quan trọng thường được biểu diễn riêng. Một compiler thực tế có thể gộp/tách block khác đi nhưng vẫn bảo toàn các đường điều khiển.

### 7.2. Đánh số block cho method

| Block | Nội dung | Vai trò |
| --- | --- | --- |
| B0 | Entry | Bắt đầu method |
| B1 | `values == null?` | Null guard |
| B2 | `return 0` | Early return |
| B3 | `total = 0; index = 0` | Initialization |
| B4 | `index < values.length?` | Vế trái điều kiện loop |
| B5 | `total < limit?` | Vế phải điều kiện loop |
| B6 | `current = values[index]` | Đọc phần tử |
| B7 | `current < 0?` | Kiểm tra phần tử âm |
| B8 | `index++` (negative path) | Bỏ qua phần tử |
| B9 | `current > 100?` | Kiểm tra ngưỡng trên |
| B10 | `break` | Thoát loop |
| B11 | `total += current; index++` | Accumulate và tăng index |
| B12 | `return total` | Kết thúc bình thường |
| B13 | Exit | Điểm kết thúc method |

Để thể hiện `break` rõ hơn, ta có thể nối cạnh true từ B9 trực tiếp đến block sau loop (B12), thay vì cần một node break riêng. Bảng có B10 để nhấn mạnh semantics của câu lệnh; trong CFG tối giản, B9 true có thể đi thẳng B12.

### 7.3. CFG bằng sơ đồ

```mermaid
flowchart TD
    B0([Entry]) --> B1{"values == null?"}
    B1 -->|true| B2["return 0"]
    B1 -->|false| B3["total = 0; index = 0"]
    B2 --> X([Exit])
    B3 --> B4{"index < values.length?"}
    B4 -->|false| B12["return total"]
    B4 -->|true| B5{"total < limit?"}
    B5 -->|false| B12
    B5 -->|true| B6["current = values[index]"]
    B6 --> B7{"current < 0?"}
    B7 -->|true| B8["index++"]
    B8 --> B4
    B7 -->|false| B9{"current > 100?"}
    B9 -->|true: break| B12
    B9 -->|false| B11["total += current; index++"]
    B11 --> B4
    B12 --> X
```

Sơ đồ đã mở rộng điều kiện `&&` thành hai quyết định. Điều này thể hiện short-circuit evaluation và giúp xác định chính xác điểm nào có thể truy cập `values.length`.

### 7.4. Cạnh của continue

Trong nhánh `current < 0`:

```java
index++;
continue;
```

`continue` bỏ qua phần còn lại của loop body và chuyển tới điểm kiểm tra điều kiện vòng lặp kế tiếp. Vì vậy, cạnh từ B8 quay về B4. Nó **không** đi tới B9 hoặc B11.

### 7.5. Cạnh của break

Trong nhánh `current > 100`, `break` kết thúc vòng lặp gần nhất chứa nó và chuyển đến câu lệnh sau loop. Trong method này, câu lệnh sau loop là `return total`, nên cạnh break đi tới B12.

### 7.6. Cạnh của return

Nhánh `values == null` trả về ngay `0`. Nó không đi qua initialization hay loop. Cạnh từ B2 đi đến Exit, không quay về B3. Đây là lý do CFG cần biểu diễn early return rõ ràng.

## 8. Short-circuit evaluation và CFG của điều kiện

Điều kiện:

```java
index < values.length && total < limit
```

không tương đương với việc đánh giá đồng thời hai biểu thức. Java đánh giá từ trái sang phải và chỉ đánh giá vế phải khi vế trái true.

### 8.1. Vì sao phải tách hai decision nodes?

Nếu vế trái false, loop kết thúc và vế phải không được đánh giá. Nếu vế trái true, chương trình mới đánh giá `total < limit`. Vì vậy:

| Kết quả vế trái | Có đánh giá vế phải? | Kết quả điều kiện loop |
| --- | --- | --- |
| False | Không | False |
| True | Có | Bằng kết quả vế phải |

Nếu biểu thức trái chứa một thao tác có side effect hoặc có thể ném exception, thứ tự này càng quan trọng. Ở đây, `values.length` có thể gây NPE nếu `values` null; null guard ở đầu method cung cấp đường điều khiển chứng minh rằng loop chỉ được tới khi `values != null`.

### 8.2. Nullness theo đường đi

Tại B1:

- Nhánh true: `values == null`, method return;
- Nhánh false: điều kiện `values != null` được biết trên đường đi tiếp.

Tại B4, B5 và B6, trạng thái trên mọi đường tới các block này đã loại trường hợp `values == null`. Do đó, truy cập `values.length` và `values[index]` không có nguy cơ NPE do chính tham số `values` null, miễn CFG đúng và không có phép gán lại `values`.

### 8.3. Nếu bỏ null guard

Nếu xóa:

```java
if (values == null) {
    return 0;
}
```

thì CFG không còn nhánh nào chứng minh `values != null` trước B4. Analyzer có thể báo possible NPE ở `values.length`. Đây là ví dụ về việc một thay đổi AST nhỏ làm thay đổi dataflow state qua CFG.

## 9. Basic blocks và cạnh đầy đủ

Để tự kiểm tra sơ đồ, liệt kê các cạnh:

| Từ | Đến | Điều kiện/ý nghĩa |
| --- | --- | --- |
| B0 | B1 | Entry vào null guard |
| B1 | B2 | `values == null` |
| B1 | B3 | `values != null` |
| B2 | B13 | Return sớm |
| B3 | B4 | Khởi tạo xong |
| B4 | B5 | `index < values.length` |
| B4 | B12 | Vế trái false, loop kết thúc |
| B5 | B6 | `total < limit` |
| B5 | B12 | Vế phải false, loop kết thúc |
| B6 | B7 | Đã đọc current |
| B7 | B8 | `current < 0` |
| B7 | B9 | `current >= 0` |
| B8 | B4 | Continue sau khi tăng index |
| B9 | B12 | `current > 100`, break |
| B9 | B11 | `current <= 100` |
| B11 | B4 | Kết thúc iteration bình thường |
| B12 | B13 | Return tổng |

Điều kiện `current >= 0` ở cạnh false của B7 là phủ định của `current < 0` với kiểu int. Điều kiện `current <= 100` ở cạnh false của B9 là phủ định của `current > 100`. Ta có thể dùng các điều kiện này cho range reasoning.

### 9.1. Back edges

Hai cạnh B8 → B4 và B11 → B4 là back edges vì chúng quay lại loop condition. Back edges giúp xác định loop trong CFG. Một thuật toán phân tích có thể dùng dominator tree hoặc strongly connected components để nhận diện loop regions.

### 9.2. Exit edges

Method có hai đường return:

- Return sớm ở B2 với giá trị 0;
- Return sau loop ở B12 với giá trị total.

Một CFG chuẩn có thể gom chúng vào một virtual exit node B13. Virtual exit không phải statement Java; nó là node kỹ thuật giúp thuật toán phân tích có một điểm kết thúc chung.

### 9.3. Exceptional edges

CFG thực tế có thể cần cạnh ngoại lệ:

- `values.length` và `values[index]` có thể ném NullPointerException nếu nullness/bounds không được chứng minh;
- Array access có thể ném ArrayIndexOutOfBoundsException nếu index ngoài phạm vi;
- Phép toán số nguyên `int` không ném exception khi overflow; nó wrap theo semantics Java.

Trong sơ đồ cơ bản, ta chưa vẽ exceptional edges để tập trung vào normal control flow. Khi kiểm tra exception-sensitive rules, cần bổ sung các cạnh này tới exception handlers hoặc exceptional exit.

## 10. Kiểm tra array bounds bằng CFG

Ở đầu loop, chương trình kiểm tra:

```java
index < values.length
```

Vì `index` được khởi tạo bằng 0 và chỉ tăng 1, ta có thể suy ra trên đường điều khiển bình thường:

\[
0 \le index \le values.length
\]

Tại B6, nhánh loop condition đã yêu cầu `index < values.length`, vì thế:

\[
0 \le index < values.length
\]

Nếu ta cũng chứng minh `values != null`, array access `values[index]` an toàn khỏi NPE và out-of-bounds trong method này theo assumptions đã nêu.

### 10.1. Vì sao phải xét mọi đường quay lại?

Loop có hai đường quay về B4:

1. Nhánh phần tử âm: tăng index rồi continue;
2. Nhánh phần tử không âm và không vượt 100: cộng tổng, tăng index.

Cả hai đều tăng index đúng một lần. Nhánh break không quay lại loop. Vì vậy, không có đường lặp nào trong method này bỏ qua phép tăng index trước khi quay lại B4.

### 10.2. Nếu thiếu index++ ở một nhánh?

Giả sử sửa code thành:

```java
if (current < 0) {
    continue;
}
```

thì khi gặp số âm, index không đổi. CFG có back edge từ nhánh negative quay lại B4 mà không có definition mới cho index. Method có thể lặp vô hạn trên cùng phần tử. Một analyzer có thể phát hiện non-progress loop nếu có rule phù hợp.

### 10.3. Nếu tăng index hai lần?

Nếu nhánh negative vô tình tăng index hai lần, method sẽ bỏ qua một phần tử tiếp theo. Bounds có thể vẫn an toàn, nhưng behavior thay đổi. CFG cùng reaching definitions cho thấy số lần cập nhật trước mỗi back edge.

## 11. Dataflow trên CFG: định nghĩa và sử dụng

AST cho biết một phép gán là node nào; symbol table cho biết nó ghi symbol nào; CFG cho biết phép gán có thể chạy trước/sau những node nào. Kết hợp ba phần này mới phân tích được luồng dữ liệu.

### 11.1. Definitions

Definition là một thao tác tạo hoặc cập nhật giá trị của symbol:

| Definition | Symbol được ghi |
| --- | --- |
| `total = 0` | total |
| `index = 0` | index |
| `current = values[index]` | current |
| `index++` trong nhánh negative | index |
| `total += current` | total |
| `index++` trong nhánh normal | index |

### 11.2. Uses

Use là nơi đọc giá trị symbol:

| Use | Symbol được đọc |
| --- | --- |
| Null check | values |
| `index < values.length` | index, values |
| `total < limit` | total, limit |
| `values[index]` | values, index |
| `current < 0` | current |
| `current > 100` | current |
| `total += current` | total, current |
| `return total` | total |

Một compound assignment vừa đọc vừa ghi cùng symbol. Nếu analyzer chỉ đánh dấu `total += current` là write mà quên read của total, dataflow facts sẽ không đầy đủ.

### 11.3. Reaching definitions

Reaching definitions hỏi: tại một điểm, những definition nào có thể là definition gần nhất của một biến trên các đường đi tới đó?

Tại `return total`, giá trị total có thể đến từ:

- Definition ban đầu `total = 0` nếu loop không chạy;
- Một trong các lần `total += current` trên đường lặp.

Definition khởi tạo vẫn có thể reach return nếu không có iteration nào cộng giá trị. Mỗi lần cộng mới sẽ kill definition cũ của total trên đường đó và tạo definition mới.

### 11.4. Live variables

Một biến là live tại một điểm nếu giá trị hiện tại có thể được đọc trên một đường đi tương lai trước khi bị ghi đè. Ví dụ:

- `current` không còn cần sau khi loop body kết thúc; mỗi iteration khai báo và gán lại nó.
- `total` phải live qua back edge vì điều kiện loop kế tiếp và return đều đọc nó.
- `index` phải live qua back edge vì loop condition và array access đọc nó.

Liveness có thể hỗ trợ register allocation, dead-store detection và một số tối ưu hóa/compiler analyses.

## 12. Abstract state đơn giản cho method

Ta có thể gắn một abstract state tại mỗi CFG node. Ví dụ, thay vì lưu mọi giá trị runtime, lưu facts:

```text
values: NULL | NON_NULL | UNKNOWN
index: [lower, upper]
total: [lower, upper]
current: [lower, upper]
```

Đây là abstract domain minh họa. Analyzer thực tế có thể dùng interval domain, constant propagation, nullness lattice, symbolic constraints hoặc kết hợp nhiều domain.

### 12.1. Trạng thái sau null guard

Ở nhánh false của B1:

```text
values = NON_NULL
limit = UNKNOWN int
```

Sau initialization B3:

```text
total = 0
index = 0
values = NON_NULL
```

Tại loop body sau hai điều kiện true:

```text
0 <= index < values.length
total < limit
values = NON_NULL
```

Sau nhánh B7 false:

```text
current >= 0
```

Sau nhánh B9 false:

```text
0 <= current <= 100
```

Những facts này chỉ đúng trên đường đi tương ứng. Không được lấy fact từ một nhánh và áp cho mọi nhánh sau khi merge mà không join abstract states.

### 12.2. Join tại loop header

Ở B4, state đến từ:

- Lần đầu sau B3;
- Nhánh negative sau B8;
- Nhánh normal sau B11.

Các state được join để tạo trạng thái tổng quát tại loop header. Sau nhiều vòng, phân tích cần tìm fixed point. Nếu domain vô hạn hoặc hội tụ chậm, analyzer có thể dùng widening/limits; đổi lại, một số precision có thể mất.

### 12.3. Vì sao analyzer có thể báo MAYBE?

Nếu hai nhánh merge, một nhánh biết biến non-null, nhánh kia biết biến null, trạng thái hợp nhất có thể là MAYBE_NULL. Trong method hiện tại, null guard loại null trước loop nên state của values vẫn non-null. Nếu có đường gán lại values trong loop hoặc gọi method có side effect không được model, kết luận có thể khác.

## 13. Tự dựng CFG theo từng bước

Khi vẽ CFG bằng tay, dùng quy trình sau để không bỏ sót cạnh:

1. Đánh dấu entry và tất cả return/throw/exit.
2. Tìm điều kiện rẽ nhánh: if, while, for, switch, conditional expression và short-circuit operators.
3. Chia block tại điểm có nhiều successor hoặc nhiều predecessor.
4. Nối cạnh true/false theo semantics Java.
5. Nối back edge của loop.
6. Xử lý break/continue tới đúng loop hoặc label gần nhất.
7. Nếu cần phân tích exception, thêm exceptional edges.
8. Kiểm tra mọi statement có thể thực thi đều nằm trong một block reachable hoặc được giải thích là unreachable.

### 13.1. Thuật toán bằng tay cho method này

**Bước 1 — Entry và null guard**

- Tạo B0 là entry.
- Tạo B1 cho `values == null`.
- True đi B2 (`return 0`), rồi Exit.
- False đi B3 (khởi tạo).

**Bước 2 — Loop condition**

- Tạo B4 cho `index < values.length`.
- False đi B12 (return total).
- True đi B5 cho `total < limit`.
- False cũng đi B12.
- True đi B6 (đọc array element).

**Bước 3 — Hai nhánh trong loop**

- B6 đi B7 (`current < 0`).
- True đi B8 (`index++`), rồi back edge về B4.
- False đi B9 (`current > 100`).
- True của B9 là break, đi B12.
- False đi B11 (cộng total và tăng index), rồi back edge về B4.

**Bước 4 — Exit**

- B2 và B12 đều nối tới virtual exit B13.
- Không có cạnh từ return trở lại loop.

### 13.2. Kiểm tra từng statement

Đọc lại source từ trên xuống và đánh dấu block:

| Statement | Block | Có successor? |
| --- | --- | --- |
| `if (values == null)` | B1 | Có true/false |
| `return 0` | B2 | Chỉ tới exit |
| `total = 0; index = 0` | B3 | Tới loop condition |
| `while condition` | B4/B5 | Có exit/body |
| `current = values[index]` | B6 | Tới if đầu |
| `if (current < 0)` | B7 | Có true/false |
| `index++; continue` | B8 | Chỉ quay về loop header |
| `if (current > 100)` | B9 | Có break/normal |
| `break` | B10 (khái niệm) | Tới lệnh sau loop |
| `total += current; index++` | B11 | Quay về loop header |
| `return total` | B12 | Chỉ tới exit |

### 13.3. Kiểm tra tính đầy đủ bằng đường đi

Thử lần theo các kịch bản:

1. Mảng null: B0 → B1 true → B2 → Exit.
2. Mảng rỗng: B0 → B1 false → B3 → B4 false → B12 → Exit.
3. Limit bằng 0: B0 → B1 false → B3 → B4 true (nếu mảng có phần tử) → B5 false → B12.
4. Phần tử âm: B6 → B7 true → B8 → B4.
5. Phần tử trong [0, 100]: B6 → B7 false → B9 false → B11 → B4.
6. Phần tử lớn hơn 100: B6 → B7 false → B9 true → B12.

Nếu có một kịch bản không thể lần theo cạnh, CFG đang thiếu hoặc nối sai một cạnh.

## 14. Những lỗi thường gặp khi vẽ AST, symbol table và CFG

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Xem mỗi dòng là một AST node | Một dòng có thể chứa nhiều expression nodes | Tách statement và expression theo cấu trúc |
| Gộp mọi tên thành một string | Không phân biệt declaration và binding | Gán symbol ID cho từng khai báo |
| Dùng một map tên → kiểu cho cả method | Không mô hình hóa nested scope/shadowing | Ghi scope và declaration identity |
| Quên short-circuit | Vế phải có thể không được đánh giá | Tách decision nodes theo thứ tự |
| Nối continue tới câu lệnh sau if | Continue bỏ qua phần còn lại của body | Nối tới loop continuation/header |
| Nối break tới loop condition | Break rời loop | Nối tới statement sau loop |
| Nối return về exit chung như một normal successor | Return không tiếp tục thực thi statements sau nó | Dùng cạnh terminal tới virtual exit |
| Quên back edge | Mất vòng lặp, sai dataflow fixed point | Thêm cạnh quay về loop header |
| Coi array length như method call | Không phản ánh array length semantics | Biểu diễn array length access phù hợp |
| Cho rằng total luôn tăng | int overflow có thể wrap giá trị âm | Dùng domain hiểu integer overflow hoặc thận trọng |
| Xem absence of finding là proof of safety | Analyzer có thể thiếu scope/model hoặc timeout | Kiểm tra diagnostics và scan completeness |
| Bỏ exceptional edges trong rule exception | Mất đường throw/handler | Bổ sung exceptional control flow |

### 14.1. Một số phân biệt quan trọng

- `values.length` là truy cập độ dài của array; không phải lời gọi method `length()` như với một số collection/string APIs.
- `values[index]` là array access; nó vừa đọc reference array vừa đọc index và có thể phát sinh exception.
- `total += current` là compound assignment; nó đọc total trước khi ghi kết quả.
- `index++` có semantics hậu tăng; trong statement độc lập, giá trị expression không được dùng nhưng biến vẫn được đọc và ghi.
- `continue` và `break` có thể gắn label trong Java; bài này dùng dạng không label nên target là loop gần nhất.

## 15. Kiểm tra AST và symbol bằng Java Compiler Tree API

Khi muốn kiểm tra AST thực tế, có thể dùng các API công khai của JDK trong module `jdk.compiler`:

- `com.sun.source.tree` cung cấp interface cho các loại AST nodes;
- `com.sun.source.util.JavacTask` cho phép parse/analyze compilation units;
- `TreePathScanner` duyệt cây và giữ đường dẫn tới node hiện tại;
- `Trees` cung cấp semantic utilities;
- `Element` và `TypeMirror` mô tả symbol và kiểu sau semantic analysis.

### 15.1. Ý tưởng sử dụng

Quy trình tổng quát:

1. Tạo `JavaCompiler` bằng `ToolProvider.getSystemJavaCompiler()`.
2. Cung cấp source file và compiler options phù hợp.
3. Gọi `JavacTask.parse()` để tạo compilation unit trees.
4. Gọi `JavacTask.analyze()` để thực hiện semantic analysis.
5. Lấy `Trees.instance(task)`.
6. Dùng `TreePathScanner` để thăm `MethodTree`, `VariableTree`, `IfTree`, `WhileLoopTree` và expression nodes.
7. Tại mỗi node, lấy `TreePath` hiện tại rồi gọi `Trees.getElement(path)` hoặc `Trees.getTypeMirror(path)` khi phù hợp.

### 15.2. Ví dụ visitor khái niệm

Đoạn sau minh họa cách lấy symbol/type của variable declarations. Đây là phần lõi của một chương trình phân tích nhỏ; phần tạo compiler task và in diagnostics được lược giản:

```java
import com.sun.source.tree.VariableTree;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import javax.lang.model.element.Element;

final class VariableSymbolScanner
        extends TreePathScanner<Void, Void> {

    private final Trees trees;

    VariableSymbolScanner(Trees trees) {
        this.trees = trees;
    }

    @Override
    public Void visitVariable(VariableTree node, Void unused) {
        Element symbol = trees.getElement(getCurrentPath());
        String type = symbol == null
                ? "<unresolved>"
                : symbol.asType().toString();

        System.out.println(
                node.getName() + " : " + type);

        return super.visitVariable(node, unused);
    }
}
```

Với method mẫu, visitor có thể thấy parameters và local declarations. Để phân biệt symbol theo scope, không chỉ lưu tên/kiểu; hãy giữ `Element` identity hoặc tạo symbol ID ổn định trong pass của mình.

### 15.3. Giới hạn của Tree API

`Trees` giúp đọc AST và semantic bindings nhưng **không tự cung cấp CFG hoàn chỉnh cho mọi phân tích**. Bạn cần xây control-flow builder riêng hoặc dùng analyzer/framework có CFG model. Ngoài ra:

- Cần classpath/module path đúng để resolve external types;
- Annotation processing có thể cần được tắt hoặc cấu hình riêng trong fixture;
- Generated sources phải được đưa vào đúng compilation;
- Parser/compiler JDK phải hỗ trợ source level cần phân tích;
- Diagnostic/error recovery có thể tạo cây không đầy đủ nếu source lỗi.

### 15.4. Không hard-code tên implementation node

Dùng interface như `IfTree`, `WhileLoopTree`, `MethodTree` khi làm việc với Tree API. Tránh phụ thuộc vào tên class implementation nội bộ của javac; chúng có thể thay đổi giữa các JDK releases.

## 16. Liên hệ AST source với bytecode

Compiler chuyển source AST thành bytecode. Một statement source có thể thành nhiều bytecode instructions; nhiều source constructs có thể được hạ thành cùng một pattern bytecode.

Ví dụ:

```java
total += current;
index++;
```

có thể trở thành chuỗi load, arithmetic và store instructions. Array access có thể dùng các opcode như `iaload`; phép cộng int có thể dùng `iadd`; ghi local có thể dùng `istore`. Tên opcode cụ thể phụ thuộc bytecode shape của compiler.

### 16.1. Source CFG và bytecode CFG

Source CFG thường dễ gắn với statement và line numbers. Bytecode CFG dùng instruction offsets và branch targets. Khi compiler tạo synthetic instructions, source/bytecode graph không phải lúc nào cũng ánh xạ một-một.

### 16.2. Local variable slot không phải symbol ID

Bytecode local variable slot là vị trí lưu local value trong frame. Một slot có thể được tái sử dụng cho những local variables có lifetime không chồng nhau. Vì vậy:

- Symbol ID nhận diện declaration;
- Local slot nhận diện vị trí lưu trong bytecode frame tại một thời điểm;
- Tên trong debug information có thể không có nếu compiler không giữ debug metadata.

### 16.3. Dùng javap để quan sát bytecode

Sau khi compile class mẫu:

```bash
javac -g Example.java
javap -c -l -p Example
```

- `-c` in bytecode instructions;
- `-l` in line number/local variable tables khi có;
- `-p` hiển thị cả members không public.

Kết quả này hữu ích để nối source line với instruction offsets, nhưng không thay thế source AST hoặc CFG builder.

## 17. Bài thực hành có hướng dẫn

### Bước 1 — Chép method và đánh dấu declarations

Gạch chân:

- Method declaration;
- Hai parameters;
- Hai locals ở method scope;
- Một local trong loop body.

### Bước 2 — Gán symbol IDs

Dùng quy ước:

```text
M1 = method
P1, P2 = parameters
L1, L2, L3 = local variables
```

Không dùng tên biến làm ID duy nhất. Nếu thêm một local khác tên `current` trong một block khác, đó sẽ là symbol khác.

### Bước 3 — Vẽ AST statement-level

Giữ đủ:

- If null guard và return;
- Variable declarations;
- While condition/body;
- Hai if trong body;
- Increment, continue, break;
- Compound assignment và final return.

### Bước 4 — Tách điều kiện loop

Vẽ hai decision nodes cho `index < values.length` và `total < limit`. Gắn true/false edges.

### Bước 5 — Nối loop control

- Negative path: increment → continue → loop header;
- Normal path: add → increment → loop header;
- Upper-bound path: break → statement after loop.

### Bước 6 — Kiểm tra đường đi

Chạy sáu kịch bản ở mục 13.3 trên sơ đồ. Mỗi kịch bản phải có đường từ Entry tới Exit.

### Bước 7 — Thêm facts dataflow

Ghi:

- Sau null guard false: `values = NON_NULL`;
- Sau initialization: `total = 0`, `index = 0`;
- Trong body: `0 <= index < values.length`;
- Sau negative check false: `current >= 0`;
- Sau upper-bound check false: `current <= 100`.

### Bước 8 — Kiểm tra assumptions

Đánh dấu kết luận nào phụ thuộc:

- Source code không gán lại `values`;
- Loop increments index ở mọi đường back edge;
- Analyzer có đủ CFG edges;
- Không bỏ qua integer overflow khi phân tích range của total.

## 18. Một số kết luận analyzer có thể rút ra

| Rule/analysis | Evidence từ AST/symbol/CFG | Kết luận có thể có |
| --- | --- | --- |
| Null dereference | Null guard và false edge trước array access | `values` non-null tại loop |
| Array bounds | Initialization index=0, loop condition, increments | `values[index]` nằm trong bounds trên normal path |
| Dead code | CFG reachability | Statements không có đường vào có thể unreachable |
| Reaching definitions | Definitions của total/index/current và CFG edges | Xác định giá trị nào có thể tới return |
| Taint/dataflow | Parameter symbols và propagation nodes | Theo dõi dữ liệu từ source tới sink nếu có sink model |
| Loop analysis | Back edges và state join | Tìm fixed point/invariants |
| Unused variable | Symbol table và use sites | Phát hiện declaration không được đọc |
| Constant/range | Conditions và assignments | Suy ra range của current trên nhánh |

Không có kết luận nào chỉ dựa trên tên rule. Analyzer cần model và scope phù hợp; report phải cho biết analysis có hoàn tất hay không.

### 18.1. Một cảnh báo có thể bị false positive nếu mất path correlation

Trong method này, `current` được đọc từ array element và sau đó kiểm tra hai lần. Nếu analyzer merge trạng thái quá sớm, nó có thể mất tương quan:

- Nhánh `current < 0` đã continue;
- Nhánh tới `current > 100` chỉ nhận giá trị `current >= 0`.

Nếu analyzer không giữ path facts, một số range conclusions có thể kém chính xác. Điều này không có nghĩa mọi analyzer phải giữ path-sensitive state đầy đủ; độ nhạy là một trade-off precision/cost.

### 18.2. Cảnh báo không có nghĩa chắc chắn runtime bug

Static analysis suy luận trên mô hình và assumptions. Một finding có thể:

- Là lỗi thật với đường đi khả thi;
- Là false positive do thiếu contract/model;
- Là cảnh báo tiềm năng vì analyzer không chứng minh được tính an toàn;
- Bị giới hạn bởi unsupported syntax, missing classpath hoặc timeout.

Đọc finding phải đi kèm trace, source context, rule semantics và scan diagnostics.

## 19. Bài tập tự luyện có đáp án

### Bài 1. Đếm parameter và local variable

Trong method mẫu có bao nhiêu parameter và bao nhiêu local variables?

**Đáp án:** Có 2 parameters (`values`, `limit`) và 3 local variables (`total`, `index`, `current`). Method name và return type không phải local variables.

### Bài 2. Xác định scope của current

Có thể dùng `current` trong câu `return total` sau loop không?

**Đáp án:** Không. `current` được khai báo trong block thân while nên scope kết thúc tại dấu đóng block đó. Muốn dùng giá trị sau loop phải khai báo biến ở scope bên ngoài và gán trong loop.

### Bài 3. Phân biệt symbol và identifier

Hai lần xuất hiện của tên `total` ở điều kiện loop và câu return có phải hai symbols không?

**Đáp án:** Không. Cả hai identifier occurrences bind về cùng local variable symbol L1. Mỗi occurrence là một use site khác nhau.

### Bài 4. AST node cho array access

Trong `values[index]` có những thành phần chính nào?

**Đáp án:** Một ArrayAccess node với array expression là identifier `values` và index expression là identifier `index`. Semantic checks còn cần type của array, type của index và binding của cả hai.

### Bài 5. AST node cho compound assignment

`total += current` đọc hay chỉ ghi `total`?

**Đáp án:** Đọc giá trị cũ của `total`, đọc `current`, cộng theo int semantics rồi ghi giá trị mới vào `total`. Nó là read-modify-write.

### Bài 6. Nhánh short-circuit

Nếu `index < values.length` là false, vế `total < limit` có được đánh giá không?

**Đáp án:** Không. Toán tử `&&` short-circuit; vế phải chỉ được đánh giá khi vế trái true. CFG cần một cạnh false từ decision thứ nhất tới loop exit.

### Bài 7. Nullness tại array access

Điều gì chứng minh `values` non-null tại `values[index]`?

**Đáp án:** Đường đi tới loop đi qua nhánh false của `values == null`. Không có phép gán lại `values` trong method, nên fact non-null vẫn đúng trên đường đó.

### Bài 8. Cạnh continue

`continue` trong nhánh current âm phải đi tới đâu?

**Đáp án:** Tới loop condition/header, sau khi thực hiện `index++`. Nó bỏ qua kiểm tra `current > 100` và phần cộng total trong iteration hiện tại.

### Bài 9. Cạnh break

`break` trong nhánh `current > 100` đi tới đâu?

**Đáp án:** Tới statement ngay sau while, tức `return total`. Không quay lại loop condition.

### Bài 10. Đường đi với mảng rỗng

Nếu `values.length == 0`, method đi qua block nào sau initialization?

**Đáp án:** B3 → B4; điều kiện `0 < 0` false, nên đi B12 và trả `total` bằng 0. Không vào body.

### Bài 11. Giá trị limit bằng zero

Nếu mảng có phần tử nhưng `limit == 0`, loop chạy không?

**Đáp án:** Không. Sau initialization, `total` là 0 và `0 < 0` false. Điều kiện vế trái có thể true nhưng vế phải false, nên loop body không chạy.

### Bài 12. Tổng có luôn không vượt limit?

Với `values = [60, 70]` và `limit = 100`, kết quả có thể là bao nhiêu?

**Đáp án:** Có thể là 130. Trước lần lặp thứ hai, total=60 vẫn nhỏ hơn 100; phần tử 70 được cộng rồi mới kiểm tra lại loop condition. Method không giới hạn tổng cuối cùng ở 100.

### Bài 13. Definition nào reach return?

Những definition nào của `total` có thể tới B12?

**Đáp án:** Definition khởi tạo `total = 0` nếu loop không thực hiện phép cộng; hoặc một definition từ `total += current` trên một iteration đã chạy. Mỗi lần compound assignment thay thế definition trước đó trên đường tương ứng.

### Bài 14. Thiếu index increment

Nếu bỏ `index++` trước `continue` ở nhánh current âm, có nguy cơ gì?

**Đáp án:** CFG quay lại loop header với cùng index. Nếu phần tử tại vị trí đó vẫn âm, method lặp vô hạn. Đây là lỗi thiếu progress trong loop.

### Bài 15. Array bounds

Tại `values[index]`, fact nào giúp chứng minh index hợp lệ?

**Đáp án:** `index` bắt đầu từ 0; mọi đường back edge đều tăng index một lần; loop body chỉ được vào khi `index < values.length`. Kết hợp với invariant `index >= 0` cho ta `0 <= index < values.length`.

### Bài 16. Integer overflow

Có thể khẳng định `total` luôn tăng sau `total += current` không?

**Đáp án:** Không. `int` là số nguyên 32-bit có wraparound theo Java; cộng số dương khi gần Integer.MAX_VALUE có thể tạo số âm. Range analysis phải mô hình hóa overflow hoặc hạ độ chính xác khi không chứng minh được.

### Bài 17. Break node có bắt buộc tách riêng?

Trong CFG, có thể nối cạnh true của `current > 100` thẳng tới `return total` không?

**Đáp án:** Có. Node break riêng là lựa chọn trình bày để dễ đọc. CFG vẫn phải thể hiện chính xác cạnh thoát loop; không bắt buộc mọi implementation phải tạo một basic block chỉ chứa break.

### Bài 18. Symbol table thiếu scope

Một bảng chỉ lưu `current -> int` mà không lưu declaration scope có đủ không?

**Đáp án:** Không. Nó không cho biết biến được khai báo ở block nào, có thể tham chiếu ở đâu, hoặc có bị shadow bởi declaration khác hay không. Cần declaration identity và scope information.

### Bài 19. Source AST và bytecode slot

Local variable `index` có nhất thiết luôn nằm ở cùng một bytecode slot trên mọi compiler version không?

**Đáp án:** Không. Slot assignment là chi tiết của compiler và method frame; slot có thể được tái sử dụng. Symbol identity không đồng nghĩa local-variable slot.

### Bài 20. Phân biệt scan sạch và scan không hoàn tất

Analyzer không báo finding nhưng log cho biết thiếu classpath và một module timeout. Có thể kết luận method an toàn không?

**Đáp án:** Không. Kết quả là incomplete hoặc có giới hạn. Cần xử lý missing classpath/timeout, xác minh scope và đọc diagnostics trước khi xem absence of finding là bằng chứng.

## 20. Checklist tự đánh giá sơ đồ

### AST

- [ ] Có method declaration, return type, name và parameters?
- [ ] Có đủ statement nodes: if, while, declaration, assignment, continue, break, return?
- [ ] Các expression quan trọng được tách: binary operators, array length, array access, increment, compound assignment?
- [ ] Không nhầm AST với CFG hoặc liệt kê mỗi dòng như một node?

### Symbol table

- [ ] Có symbol riêng cho method, parameters và từng local declaration?
- [ ] Có type chính xác và scope của từng symbol?
- [ ] Phân biệt declaration với các identifier use sites?
- [ ] Ghi nhận read/write, kể cả read-modify-write?
- [ ] Không bỏ qua shadowing và nested block scope?

### CFG

- [ ] Có entry, exit và early return?
- [ ] Các điều kiện true/false có cạnh đầy đủ?
- [ ] Toán tử short-circuit được tách theo thứ tự đánh giá?
- [ ] Có back edges của loop?
- [ ] Continue quay về loop continuation/header?
- [ ] Break đi tới statement sau loop?
- [ ] Return kết thúc method?
- [ ] Có ghi rõ exceptional edges đang được bỏ qua hay đã mô hình hóa?

### Dataflow

- [ ] Xác định definitions và uses của các biến?
- [ ] Kiểm tra facts theo từng path trước khi join?
- [ ] Có tính tới loop fixed point?
- [ ] Range reasoning có xem xét integer overflow?
- [ ] Không coi timeout/unsupported analysis là “không có lỗi”?

## 21. Tổng kết

1. **AST** mô tả cấu trúc cú pháp; giữ các node cần thiết cho declarations, expressions, conditions và control statements.
2. **Symbol table** gắn identifier occurrences với declaration symbols, type và scope; symbol identity khác runtime value và bytecode slot.
3. **CFG** mô tả các đường điều khiển bằng basic blocks và directed edges; nó cần thể hiện branch, short-circuit, loop back edge, continue, break và return.
4. **Dataflow** kết hợp definitions/uses với CFG để suy luận giá trị có thể tới một điểm.
5. Nullness và array-bounds conclusions phụ thuộc vào facts trên đúng path; khi merge cần join abstract states.
6. Loop analysis cần fixed point; range analysis phải hiểu integer semantics của Java, kể cả overflow.
7. Java Compiler Tree API giúp duyệt AST và resolve symbols, nhưng CFG thường cần một pass riêng hoặc framework phân tích.
8. Source CFG và bytecode CFG có thể khác hình dạng; local variable slot không phải symbol identity.
9. Một finding phải được đọc cùng evidence, rule semantics, source context và scan completeness.

**Kết luận:** Tự vẽ AST, bảng ký hiệu và CFG cho một method nhỏ là cách trực tiếp để hiểu analyzer biến source Java thành mô hình có thể phân tích. Khi ba biểu diễn được nối đúng — AST xác định cấu trúc, symbol table xác định binding, CFG xác định đường thực thi — ta có nền tảng để theo dõi dataflow, kiểm tra nullness/array bounds, giải thích cảnh báo và nhận ra giới hạn của kết quả phân tích tĩnh.
