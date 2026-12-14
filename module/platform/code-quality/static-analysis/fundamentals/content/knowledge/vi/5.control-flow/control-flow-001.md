# Đồ thị luồng điều khiển (CFG), nút, cạnh, điểm vào và điểm ra

Khi đọc mã Java, con người nhìn thấy các câu lệnh `if`, `while`, `return` hoặc `try/catch` và tự hình dung thứ tự chương trình có thể thực hiện chúng. Một công cụ phân tích tĩnh cần biểu diễn thứ tự đó một cách tường minh. **Đồ thị luồng điều khiển** (*Control-Flow Graph*, viết tắt **CFG**) là cấu trúc giúp công cụ biểu diễn các bước thực thi khả dĩ bên trong một phương thức và các nhánh chuyển giữa chúng.

Bài học thuộc chương **Luồng điều khiển** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. CFG là nền tảng cho các phép phân tích luồng dữ liệu, diễn giải trừu tượng, tìm mã không thể đến, phát hiện nguy cơ `NullPointerException`, rò rỉ tài nguyên và nhiều quy tắc chất lượng hoặc bảo mật. Hiểu CFG cũng giúp lập trình viên đọc đường đi mà công cụ Java trình bày trong IDE, build và CI, đồng thời nhận diện khi một cảnh báo xuất phát từ đường đi không khả thi.

## 1. CFG là gì và giải quyết vấn đề nào?

Một CFG thường được ký hiệu là đồ thị có hướng `G = (V, E)`, trong đó:

- `V` là tập **nút** (*nodes*): có thể biểu diễn một lệnh, một câu lệnh, một biểu thức điều kiện hoặc một **khối cơ bản** (*basic block*) gồm nhiều lệnh thực hiện tuần tự.
- `E` là tập **cạnh** (*directed edges*): cạnh `u → v` biểu diễn khả năng chương trình chuyển điều khiển từ nút `u` đến nút `v`.
- **Entry** là điểm bắt đầu xem xét phương thức hoặc phạm vi phân tích.
- **Exit** là điểm kết thúc luồng trong phạm vi đó. Công cụ có thể dùng một nút kết thúc tổng hợp (*synthetic exit*) hoặc phân biệt lối thoát bình thường và bất thường.

CFG trả lời câu hỏi **“tiếp theo có thể thực thi ở đâu?”**. Bản thân đồ thị chưa đủ để trả lời **“biến đang có giá trị gì?”**; muốn kết luận điều đó, công cụ phải kết hợp thông tin về phép gán, điều kiện, lời gọi và phân tích luồng dữ liệu.

~~~mermaid
flowchart TD
    EN([Entry]) --> A["Câu lệnh A"]
    A --> D{"Điều kiện?"}
    D -->|Đúng| B["Câu lệnh B"]
    D -->|Sai| C["Câu lệnh C"]
    B --> J["Điểm nối"]
    C --> J
    J --> EX([Exit])
~~~

Trong đồ thị trên, từ nút điều kiện có hai cạnh tương ứng hai kết quả `true` và `false`. Sau hai nhánh, điều khiển nhập lại tại cùng một điểm. Đây là mô hình khái niệm; mức chi tiết thực tế phụ thuộc công cụ.

### CFG khác gì với mã nguồn, AST và đồ thị lời gọi?

| Biểu diễn | Điều được làm rõ | Điều chưa thể kết luận chỉ từ biểu diễn đó |
| --- | --- | --- |
| **Mã nguồn / AST** | Cấu trúc khai báo, biểu thức, `if`, `while`, `return` và quan hệ cú pháp | Mọi đường thực thi được nối với nhau ra sao |
| **CFG** | Nút nào có thể được thực thi sau nút nào; nhánh, vòng lặp, thoát hàm | Giá trị chính xác của biến hoặc mọi đường đi có khả thi hay không |
| **Call graph** | Phương thức nào có thể gọi phương thức nào | Trình tự câu lệnh bên trong từng phương thức |
| **Data-flow facts** | Tại một nút, biến có thể `null`, chưa khởi tạo, `tainted`, v.v. | Không phải cấu trúc điều khiển độc lập; thường được tính *trên* CFG |

Phân tích CFG thường thực hiện **nội phương thức** (*intraprocedural*). Phân tích liên phương thức có thể kết hợp nhiều CFG với quan hệ gọi/trả về và mô hình thư viện.

## 2. Một ví dụ Java từ mã nguồn đến CFG

Xét phương thức:

~~~java
public static int reward(int score) {
    int level = 0;
    if (score >= 80) {
        level = 2;
    } else {
        level = 1;
    }
    if (level == 2) {
        return 100;
    }
    return level * 10;
}
~~~

Hành vi của phương thức: nếu `score >= 80`, gán `level = 2` và trả `100`; ngược lại gán `level = 1` rồi trả `10`.

Một CFG ở mức câu lệnh hoặc khối nhỏ có thể được biểu diễn như sau:

~~~mermaid
flowchart TD
    ENTRY([Entry]) --> N1["N1: level = 0"]
    N1 --> D1{"D1: score >= 80?"}
    D1 -->|true| N2["N2: level = 2"]
    D1 -->|false| N3["N3: level = 1"]
    N2 --> D2{"D2: level == 2?"}
    N3 --> D2
    D2 -->|true| R1["R1: return 100"]
    D2 -->|false| R2["R2: return level * 10"]
    R1 --> EXIT([Exit])
    R2 --> EXIT
~~~

Trong hình, **N** là nút phép gán, **D** là nút điều kiện, **R** là nút trả kết quả. Những nhãn này chỉ nhằm minh họa, không phải tên chuẩn bắt buộc.

### Xác định từng thành phần

| Thành phần | Nội dung | Ý nghĩa |
| --- | --- | --- |
| `Entry` | Bắt đầu phương thức `reward` | Điểm bắt đầu của luồng điều khiển trong phạm vi đang xét |
| `N1` | `level = 0` | Phép gán đầu tiên trong phương thức |
| `D1` | `score >= 80` | Điểm rẽ thành hai nhánh `true` và `false` |
| `N2` / `N3` | `level = 2` / `level = 1` | Hai đường thực hiện sau `D1` |
| `D2` | `level == 2` | Kiểm tra thứ hai sau khi nhập hai nhánh |
| `R1` / `R2` | Hai câu `return` | Kết thúc luồng bình thường theo những đường khác nhau |
| `Exit` | Nút tổng hợp | Hợp nhất các lối kết thúc bình thường để tiện phân tích |

Từ `D1` đến `D2` có **hai đường đi**. Trong chương trình thực, đường `D1(false) → N3 → D2(true) → R1` **không khả thi**, vì `N3` gán `level = 1`. Tuy nhiên, CFG thuần túy vẫn có cạnh `D2 → R1`: cạnh ấy khả thi khi chương trình đi qua `N2`. Đây là khác biệt giữa **đường đi nhìn thấy trên đồ thị** và **đường đi thực thi khả thi theo giá trị biến**.

### Liệt kê các cạnh để tự kiểm tra

~~~text
Entry -> N1
N1    -> D1
D1    --true--> N2
D1    --false-> N3
N2    -> D2
N3    -> D2
D2    --true--> R1
D2    --false-> R2
R1    -> Exit
R2    -> Exit
~~~

Với một thiết kế CFG khác, nút `Entry` và `N1` có thể được gộp, hoặc mỗi phép gán được tách thành nhiều lệnh trung gian. Điều bất biến cần xem xét là **ý nghĩa các đường chuyển điều khiển**, chứ không phải số lượng nút trong mọi công cụ phải bằng nhau.

## 3. Nút CFG: câu lệnh hay khối cơ bản?

Định nghĩa nút tùy mức biểu diễn:

- **Mức câu lệnh**: một nút ứng với một phép gán, một lời gọi hoặc một phép kiểm tra.
- **Mức lệnh trung gian/bytecode**: một nút ứng với một lệnh hoặc điểm chương trình ở dạng IR/JVM.
- **Mức basic block**: một nút gom dãy lệnh chạy tuần tự mà không có nhánh vào giữa hay nhánh ra giữa.

**Khối cơ bản (basic block)** theo cách xây dựng thường dùng là một dãy lệnh liên tiếp có **một điểm vào ở đầu** và **một điểm ra về cuối**. Ngoại trừ điểm vào, không có chỗ để điều khiển nhảy vào giữa khối; ngoại trừ lệnh cuối, không có chỗ để nhảy ra ngoài khối. Các lệnh trong khối được thực hiện theo thứ tự khi khối được đi vào bình thường.

Ví dụ:

~~~java
int a = 2;
int b = a + 3;
int c = b * 2;
if (c > 8) {
    System.out.println(c);
}
~~~

Ba phép gán có thể được gộp vào cùng một basic block; điều kiện `c > 8` thường là điểm kết thúc khối trước khi rẽ nhánh:

~~~text
B1:
    a = 2
    b = a + 3
    c = b * 2
    if (c > 8) goto B2 else B3

B2:
    println(c)
    goto B3

B3:
    kết thúc đoạn mã
~~~

**Lưu ý về ngoại lệ:** nếu mô hình CFG tính cả cạnh ngoại lệ từ những thao tác có thể ném ngoại lệ (như lời gọi `println` hoặc một phép toán khác), ranh giới basic block có thể thay đổi. Ví dụ trên cố ý giản lược luồng ngoại lệ để giới thiệu cách nhóm lệnh.

### Vì sao gộp basic block?

Với một dãy dài các phép gán không rẽ nhánh, CFG từng lệnh tạo rất nhiều nút và cạnh tuyến tính. Gom chúng thành khối giúp đồ thị nhỏ hơn, tiết kiệm chi phí duyệt và cho phép áp dụng một hàm chuyển trạng thái (*transfer function*) cho toàn khối. Khi cần vị trí lỗi chính xác ở một lệnh cụ thể, công cụ vẫn có thể giữ danh sách lệnh và ánh xạ vị trí bên trong khối.

## 4. Cạnh CFG: loại cạnh và ý nghĩa

CFG là **đồ thị có hướng**: `A → B` không đồng nghĩa `B → A`. Cạnh biểu thị khả năng chuyển điều khiển, không mặc nhiên cho biết đường đi đó sẽ được chọn với dữ liệu hiện tại.

| Loại cạnh | Trường hợp Java | Ý nghĩa |
| --- | --- | --- |
| **Tuần tự** (*fall-through*) | Phép gán rồi đến phép gán khác | Chuyển sang lệnh hoặc khối kế tiếp |
| **Nhánh đúng** | `if (ready)` với `ready == true` | Đi vào nhánh `then` |
| **Nhánh sai** | `if (ready)` với `ready == false` | Bỏ qua hoặc vào nhánh `else` |
| **Quay lại** (*back edge*) | `while`, `for` | Đi từ thân vòng lặp về điều kiện hoặc điểm cập nhật |
| **Thoát vòng lặp** | `break`, điều kiện lặp sai | Đi ra khỏi vòng lặp bao quanh |
| **Bỏ qua đến lần kế** | `continue` | Đi về điểm cập nhật/kiểm tra vòng lặp theo cấu trúc cụ thể |
| **Trả về** | `return` | Kết thúc thực thi phương thức bình thường |
| **Ngoại lệ** | `throw` hoặc lệnh có thể ném exception | Đi đến handler phù hợp hoặc lối thoát bất thường |

Một số công cụ còn chú thích cạnh bằng điều kiện nhánh, nguồn ngoại lệ, nhãn `switch` hoặc lời gọi. Các chú thích bổ sung giúp giải thích đường đi nhưng **không phải** thuộc tính bắt buộc của định nghĩa CFG cơ bản.

### Cạnh không phải là quan hệ dữ liệu

Trong:

~~~java
int x = 5;
int y = x + 1;
~~~

có cạnh tuần tự từ phép gán `x` tới phép gán `y`. Quan hệ `y` sử dụng giá trị `x` là **phụ thuộc dữ liệu**, được suy ra từ định nghĩa/sử dụng hoặc mô hình dữ liệu; một cạnh CFG riêng lẻ không đủ diễn đạt quan hệ ấy.

## 5. Entry và Exit: một điểm vào, nhiều cách thoát

Trong CFG nội phương thức thông thường, **Entry** là nút tổng hợp đại diện lúc bắt đầu thực thi phương thức. Với phương thức có nhiều câu `return`, công cụ thường tạo một **Exit tổng hợp** nhận cạnh từ các đường trả về bình thường:

~~~java
static int sign(int value) {
    if (value > 0) {
        return 1;
    }
    if (value < 0) {
        return -1;
    }
    return 0;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> C1{"value > 0?"}
    C1 -->|true| R1["return 1"]
    C1 -->|false| C2{"value < 0?"}
    C2 -->|true| R2["return -1"]
    C2 -->|false| R3["return 0"]
    R1 --> X([Exit bình thường])
    R2 --> X
    R3 --> X
~~~

**Exit tổng hợp** là một thủ thuật mô hình hóa thuận tiện, không phải câu lệnh Java được trình biên dịch sinh ra ở cuối mọi phương thức. Một triển khai khác có thể giữ các câu `return` như các nút kết thúc riêng, hoặc tạo nút kết thúc cho từng loại kết quả.

Cần phân biệt:

- **Normal exit**: phương thức hoàn thành theo đường bình thường, bằng `return` hoặc đến cuối phương thức `void`.
- **Exceptional exit**: ngoại lệ thoát khỏi phương thức mà không được xử lý trong phạm vi đang xét.
- **Không có đường thoát**: một đường thực thi có thể lặp vô hạn hoặc chờ mãi. CFG không được tự thêm cạnh Exit cho một vòng lặp không có đường thoát chỉ để đồ thị trông đầy đủ.

Trong mô hình có ngoại lệ, một phép gọi phương thức cũng có thể dẫn đến `Exceptional exit` dù mã nguồn không viết `throw` ngay tại vị trí đó.

## 6. Điều kiện phức hợp: một câu if có thể có nhiều nút quyết định

Xét Java với toán tử `&&`:

~~~java
static boolean allowed(User user) {
    if (user != null && user.isActive()) {
        return true;
    }
    return false;
}
~~~

Java **đánh giá ngắn mạch** (*short-circuit evaluation*): chỉ gọi `user.isActive()` nếu `user != null` là đúng. CFG chi tiết cần phản ánh quy tắc này:

~~~mermaid
flowchart TD
    EN([Entry]) --> D1{"user != null?"}
    D1 -->|false| F["return false"]
    D1 -->|true| D2{"user.isActive()?"}
    D2 -->|true| T["return true"]
    D2 -->|false| F
    T --> EX([Normal exit])
    F --> EX
~~~

Nếu công cụ gom nguyên biểu thức `user != null && user.isActive()` vào một nút điều kiện, nó vẫn phải duy trì **ngữ nghĩa đánh giá ngắn mạch** ở mức mô hình/transfer function. Không thể giả định `isActive()` luôn được gọi: làm vậy có thể tạo cảnh báo dereference sai ở nhánh `user == null`.

Với `||`, nếu vế trái đúng, vế phải không được đánh giá. Đối với biểu thức điều kiện `condition ? a : b`, công cụ cần biểu diễn chỉ một trong hai nhánh biểu thức được chọn theo kết quả điều kiện.

## 7. Vòng lặp tạo chu trình trong CFG

Xét:

~~~java
static int sumBelow(int limit) {
    int i = 0;
    int sum = 0;
    while (i < limit) {
        sum += i;
        i++;
    }
    return sum;
}
~~~

~~~mermaid
flowchart TD
    E([Entry]) --> INIT["i = 0; sum = 0"]
    INIT --> TEST{"i < limit?"}
    TEST -->|true| BODY["sum += i; i++"]
    BODY --> TEST
    TEST -->|false| RET["return sum"]
    RET --> X([Exit])
~~~

Cạnh `BODY → TEST` làm đồ thị **có chu trình**. CFG không phải lúc nào cũng là DAG (đồ thị có hướng không chu trình). Nếu `limit <= 0` ngay từ đầu, thân vòng lặp không chạy; nếu `limit > 0`, thân có thể được lặp nhiều lần.

### break và continue

~~~java
static int countValid(int[] numbers) {
    int count = 0;
    for (int i = 0; i < numbers.length; i++) {
        if (numbers[i] < 0) {
            continue;
        }
        if (numbers[i] == 0) {
            break;
        }
        count++;
    }
    return count;
}
~~~

Trong vòng `for` này:

- `continue` chuyển điều khiển tới bước cập nhật `i++`, **sau đó** mới kiểm tra lại `i < numbers.length`.
- `break` ra khỏi vòng lặp, chuyển đến `return count`.
- Nhánh bình thường sau `count++` cũng đi qua bước cập nhật `i++` rồi quay lại kiểm tra.
- Truy cập `numbers[i]` có thể ném ngoại lệ, ví dụ `NullPointerException` nếu tham số `numbers` là `null`; mô hình có cạnh ngoại lệ phải phản ánh trường hợp này.

Đối với `while`, `continue` thường đưa điều khiển về điểm kiểm tra điều kiện của vòng; đối với `do/while`, nó dẫn đến bước kiểm tra ở cuối vòng. Với vòng lặp lồng nhau và `break`/`continue` có nhãn, đích của cạnh phải tương ứng **đúng vòng lặp được chỉ định**, không đơn giản là vòng ở gần nhất.

### Phân tích luồng dữ liệu trên chu trình

Các nút vòng lặp thường được thăm nhiều lần trong thuật toán **worklist** để cập nhật trạng thái đến khi đạt điểm cố định (*fixed point*) hoặc điều kiện hội tụ tương ứng. Chẳng hạn, phân tích giá trị có thể cần gộp trạng thái của `i` tại đầu vòng trước và sau một vòng lặp. CFG tạo cấu trúc tuần hoàn; miền trừu tượng và thuật toán lặp quyết định cách tìm kết quả có thể tính toán được.

## 8. Ngoại lệ, try/catch/finally và cạnh bất thường

Một CFG chỉ vẽ các nhánh `if/else` có thể bỏ sót những đường quan trọng trong Java. Xét:

~~~java
static int parseOrZero(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
~~~

Một đồ thị giản lược có thể là:

~~~mermaid
flowchart TD
    EN([Entry]) --> CALL["Integer.parseInt(text)"]
    CALL -->|thành công| R1["return số đã parse"]
    CALL -->|NumberFormatException| CATCH["catch NumberFormatException"]
    CATCH --> R2["return 0"]
    R1 --> NX([Normal exit])
    R2 --> NX
    CALL -->|ngoại lệ khác không được bắt, nếu có| XX([Exceptional exit])
~~~

Cạnh `CALL → CATCH` là **cạnh ngoại lệ**; nó không có nghĩa là `parseInt` chắc chắn ném ngoại lệ. Các loại ngoại lệ khả dĩ và cơ chế bắt thực tế phụ thuộc lời gọi, loại ngoại lệ, mã thư viện và mức chính xác của công cụ. Sơ đồ trên giả định bộ phân tích có thể mô hình hóa một lối thoát ngoại lệ không được bắt nếu phù hợp.

### finally và try-with-resources

- Với `try/finally`, khối `finally` được thực thi khi rời phần `try` theo đường bình thường hoặc do ngoại lệ, kể cả khi có `return`, ngoại trừ các trường hợp đặc biệt như tiến trình JVM dừng đột ngột. Nếu `finally` tự ném ngoại lệ hoặc hoàn thành đột ngột, nó có thể thay đổi kết quả dự kiến của đường trước đó.
- Với `try-with-resources`, việc đóng tài nguyên diễn ra tự động và có thể ném ngoại lệ hoặc tạo ngoại lệ bị `suppressed`. CFG/IR dùng cho kiểm tra tài nguyên phải biểu diễn các đường đóng tương ứng.
- Khi phân tích rò rỉ tài nguyên, chỉ kiểm tra đường `return` thường là chưa đủ: đường `throw` cũng có thể cần đóng tài nguyên.

Mức độ chi tiết của đồ thị ngoại lệ là **quyết định thiết kế**: một số phân tích mô hình hóa cạnh ngoại lệ ở từng lệnh có thể ném; một số tập trung vào những ngoại lệ hoặc lời gọi có liên quan tới luật. Không nên suy đoán mọi công cụ Java có cùng tập cạnh.

## 9. Tạo CFG từ AST hoặc bytecode: quy trình khái niệm

Đối với mã nguồn Java, trình phân tích thường xây AST rồi tạo CFG/IR từ các cấu trúc cú pháp. Đối với công cụ đọc `.class`, đồ thị có thể được dựng từ các lệnh nhảy, đích nhảy, bảng exception handler và thứ tự lệnh JVM.

Một quy trình đơn giản ở mức basic block:

1. **Chọn phạm vi**: một phương thức, một đoạn mã hoặc biểu diễn trung gian cụ thể.
2. **Xác định đầu khối** (*leaders*): điểm vào, đích nhảy, những lệnh bắt đầu sau chuyển điều khiển có điều kiện/không điều kiện và các điểm cần tách do xử lý ngoại lệ.
3. **Nhóm lệnh** liên tiếp vào khối cho đến nơi cần rẽ, nhảy, `return`, `throw` hoặc điểm tách khác.
4. **Nối cạnh** theo luồng tuần tự, nhánh đúng/sai, nhảy vòng lặp, xử lý ngoại lệ và trả về.
5. **Tạo điểm vào/ra** phù hợp; với đồ thị có exception, quyết định có dùng exit riêng.
6. **Giữ ánh xạ nguồn**: nút CFG liên kết với dòng/cột AST, offset bytecode hoặc vị trí IR để chẩn đoán có thể được giải thích.

Pseudocode minh họa:

~~~text
function buildCFG(method):
    instructions = lowerToInstructions(method)
    leaders = identifyBlockStarts(instructions)
    blocks = partitionIntoBasicBlocks(instructions, leaders)
    for block in blocks:
        for successor in possibleControlTransfers(block):
            addDirectedEdge(block, successor)
    connectSyntheticEntryAndExits(blocks)
    return CFG(blocks, edges)
~~~

Đây chỉ là **khung thuật toán**. `possibleControlTransfers` cần xử lý ngữ nghĩa Java tương ứng: điều kiện đánh giá ngắn mạch, `switch`, `break`/`continue`, `finally`, ngoại lệ, mã sinh bởi compiler và các trường hợp khác.

### Một phương thức có thể có nhiều CFG khác nhau

Hai công cụ có thể tạo đồ thị với số nút khác nhau mà đều có ích và đúng với mục tiêu:

- Công cụ theo AST có thể biểu diễn mỗi câu `if` bằng một nút quyết định.
- Công cụ trên bytecode có thể giữ các nhánh ở mức lệnh JVM.
- Công cụ tối ưu hóa có thể gộp khối, chia cạnh hoặc bỏ những khối đã chứng minh không tới được.
- Công cụ bảo mật có thể thêm nhãn source/sink và đường liên phương thức.

Khi so sánh, hãy xem **ngữ nghĩa cạnh và độ bao phủ** thay vì đòi số nút/cạnh trùng nhau.

## 10. CFG hỗ trợ luật phân tích tĩnh như thế nào?

### 10.1. Kiểm tra null trước khi dùng

~~~java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

Trong CFG, nhánh `input == null` kết thúc bằng `return 0`; nhánh còn lại tới `input.length()`. Phân tích nullness dựa trên nhánh biết rằng receiver khác `null` ở đường đi bình thường đến lời gọi.

Ngược lại:

~~~java
static int riskyLength(String input) {
    if (input == null) {
        System.out.println("missing");
    }
    return input.length();
}
~~~

Hai nhánh đều nhập lại trước `input.length()`; đường `input == null` vẫn đi đến dereference. Một luật phân tích luồng điều khiển và dữ liệu có thể phát hiện nguy cơ `NullPointerException`.

### 10.2. Mã không thể tới và dead code

~~~java
static int answer() {
    return 42;
    // int x = 1; // nếu bỏ comment sẽ là mã không tới được, Java báo lỗi biên dịch
}
~~~

Lập trình viên không thể dùng Java hợp lệ để đưa câu lệnh thật vào sau một `return` vô điều kiện trong cùng khối. Nhưng mã được tạo ra, CFG từ bytecode hoặc điều kiện mà compiler không chứng minh được có thể cho thấy những khối không được nối từ `Entry`. **Reachability analysis** đánh dấu khối chỉ khi có đường đi từ Entry tới khối đó trên CFG. Nếu toàn bộ đường đi không khả thi do điều kiện giá trị, cần phân tích sâu hơn CFG thuần để chứng minh.

### 10.3. Kiểm tra khởi tạo, tài nguyên và taint

- **Khởi tạo chắc chắn** (*definite assignment*): mọi đường đến điểm đọc biến đã có phép gán hợp lệ hay chưa?
- **Tài nguyên**: có đường nào rời phương thức mà luồng `open → close` chưa hoàn tất hay không, kể cả nhánh ngoại lệ?
- **Taint analysis**: dữ liệu từ nguồn không tin cậy có đi qua các khối, lời gọi và nhánh để tới sink nhạy cảm hay không?
- **Diễn giải trừu tượng**: theo dõi trạng thái trừu tượng qua các nút/cạnh, gộp tại điểm nối nhánh và lặp ở vòng lặp.

CFG **không tự động** giải được các bài toán này. Cần một miền trạng thái, quy tắc truyền trạng thái và mô hình thư viện/lời gọi phù hợp. Cùng CFG có thể là đầu vào cho nhiều bộ luật khác nhau.

## 11. Đọc CFG để đánh giá chẩn đoán và false positive

Một finding thường chỉ vị trí hậu quả, chẳng hạn dòng `input.length()`. Để hiểu vì sao có cảnh báo, cần lần lại một **đường đi** từ Entry đến vị trí đó:

1. **Xác định lệnh bị cảnh báo và nút CFG chứa nó.** Nếu công cụ đưa đường trace, đối chiếu từng bước với mã nguồn.
2. **Lần ngược các cạnh điều khiển.** Điểm rẽ nào cho phép trạng thái nguy hiểm tới nút này?
3. **Kiểm tra phép gán và điều kiện trên đường đi.** Một nút `if` có thực sự chặn đường nguy hiểm, hay nhánh chỉ ghi log rồi tiếp tục?
4. **Xem lời gọi và ngoại lệ.** CFG có thiếu handler, đường `finally`, thư viện hoặc một đường `return` không?
5. **Phân biệt đường đi trên đồ thị và đường đi khả thi.** Một chuỗi cạnh nối thông không chắc tương ứng bộ giá trị đầu vào nào cũng thực hiện được.

Ví dụ phương thức `reward` ở mục 2: đồ thị chứa đường `D1(false) → N3 → D2(true)`, nhưng các phép gán/điều kiện làm đường đó **không khả thi**. Nếu một luật chỉ duyệt CFG mà không theo dõi giá trị `level`, nó có thể suy luận quá thận trọng. Đó là một nguồn **false positive**.

Ngược lại, một công cụ bỏ qua cạnh ngoại lệ hoặc lời gọi có thể bỏ sót đường gây lỗi (**false negative**) nếu sự đơn giản hóa không được bù bằng giả định bảo thủ phù hợp. Chẩn đoán cần được đánh giá theo **cấu trúc CFG, các giả định phân tích và bằng chứng dữ liệu**; không nên chỉ xem màu sắc hoặc mức độ cảnh báo trong IDE.

## 12. Bài tập tự kiểm tra

### Bài 1: xác định entry, exit và nhánh

~~~java
static String label(int n) {
    if (n < 0) {
        return "negative";
    }
    return "non-negative";
}
~~~

**Câu hỏi:** Có bao nhiêu đường trả về bình thường? Một CFG có cần hai nút `Exit` không?

**Đáp án:** Có hai câu `return` trên hai nhánh; công cụ có thể nối cả hai tới **một Exit tổng hợp**. Không cần bắt buộc hai Exit riêng, dù mô hình khác vẫn có thể biểu diễn hai nút kết thúc trước khi gộp.

### Bài 2: nhận diện cạnh quay lại

~~~java
int x = 0;
while (x < 3) {
    x++;
}
System.out.println(x);
~~~

**Câu hỏi:** Cạnh nào tạo chu trình và khi nào đến `println`?

**Đáp án:** Từ thân `x++` quay lại nút kiểm tra `x < 3` là cạnh quay lại. Khi điều kiện sai, điều khiển chuyển đến `println`; với đoạn mã này, sau ba lần tăng `x` bằng `3`.

### Bài 3: có phải mọi đường CFG đều khả thi?

~~~java
int flag = 0;
if (n > 10) {
    flag = 1;
}
if (flag == 1) {
    use(n);
}
~~~

**Câu hỏi:** Đường "nhánh `n <= 10`, rồi nhánh `flag == 1`" có thực sự đi được không?

**Đáp án:** Không, nếu không có phép thay đổi `flag` khác. Trên nhánh `n <= 10`, `flag` giữ `0`. CFG có cạnh tới nhánh `use(n)` từ nút điều kiện thứ hai, nhưng phải kết hợp dữ liệu để loại đường không khả thi.

### Bài 4: ngắn mạch và nullness

~~~java
if (obj == null || obj.isClosed()) {
    return;
}
obj.use();
~~~

**Câu hỏi:** Có thể vẽ cạnh từ `obj == null` đúng đến `obj.isClosed()` không?

**Đáp án:** Không, vì `||` đánh giá ngắn mạch: khi `obj == null` đúng thì không gọi `isClosed()`. Nếu qua được câu `if` để đến `obj.use()` theo luồng bình thường, `obj` phải khác `null` và `isClosed()` đã trả `false` (giả sử lời gọi hoàn tất bình thường).

### Bài 5: đường ngoại lệ

~~~java
try {
    process();
} finally {
    cleanup();
}
~~~

**Câu hỏi:** Chỉ nối `process() → cleanup()` trên đường thành công đã đầy đủ chưa?

**Đáp án:** Chưa. `cleanup()` cũng phải được xét khi `process()` ném ngoại lệ hoặc kết thúc bất thường theo ngữ nghĩa `finally`. Ngoại lệ từ `cleanup()` còn có thể ảnh hưởng luồng thoát cuối cùng.

## 13. Ghi nhớ

**Nút** biểu diễn điểm chương trình hoặc basic block, **cạnh** biểu diễn khả năng chuyển điều khiển, **Entry** là nơi bắt đầu và **Exit** mô tả cách luồng kết thúc trong phạm vi phân tích. `if` tạo nhánh, vòng lặp tạo chu trình, `return` đưa tới lối thoát bình thường và `throw` hoặc lệnh có thể ném ngoại lệ có thể tạo luồng bất thường.

CFG là **khung đường đi** để các thuật toán luồng dữ liệu và diễn giải trừu tượng suy luận. Khi đọc một cảnh báo Java, cần xem cả **đường điều khiển** lẫn **trạng thái dữ liệu** để xác định có lỗi thật hay chỉ là đường đi không khả thi do mô hình xấp xỉ. Nắm rõ các nút, cạnh, điểm vào và điểm ra giúp giải thích chính xác hơn những finding xuất hiện trong IDE, build và CI.
