# Phân tích tĩnh từ mã nguồn, bytecode và các dạng biểu diễn trung gian

**SAST (Static Application Security Testing)** phân tích chương trình bằng cách khảo sát mã và các biểu diễn của chương trình **mà không cần chạy ứng dụng như một hệ thống đang phục vụ request thật**. Đầu vào có thể là mã nguồn, mã đã biên dịch như Java bytecode, hoặc các cấu trúc trung gian do trình phân tích tạo ra. Chúng cho phép công cụ tìm mẫu nguy hiểm, lần theo đường dữ liệu không tin cậy và xác định vị trí cần người phát triển kiểm tra.

Trong phần **Cơ chế SAST** của module DevSecOps SAST/DAST, điều quan trọng là hiểu **công cụ đã nhìn thấy chương trình dưới hình thức nào**. Cùng một lỗi có thể biểu hiện khác nhau ở mã nguồn và bytecode; cùng một đoạn mã có thể được mô tả bằng cây cú pháp, đồ thị luồng điều khiển và đồ thị luồng dữ liệu. Các công cụ như **Semgrep** và **CodeQL** tận dụng những biểu diễn và cách phân tích khác nhau để hỗ trợ phát hiện lỗ hổng trước khi chạy DAST bằng OWASP ZAP trên ứng dụng đã triển khai.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa phân tích mã nguồn, bytecode và biểu diễn trung gian.
- Đọc và diễn giải AST, CFG, data-flow graph, call graph và SSA ở mức căn bản.
- Mô tả cách SAST đi từ rule đến finding, nhất là với luồng **source → sink**.
- Hiểu vì sao cùng một đoạn code có thể tạo dương tính giả hoặc âm tính giả.
- Lựa chọn điểm phân tích phù hợp với Java/JVM, Python, JavaScript/TypeScript và dự án nhiều ngôn ngữ.
- Đọc kết quả Semgrep/CodeQL, đối chiếu lại mã và thiết kế kiểm thử DAST để xác minh.

## 1. “Tĩnh” nghĩa là gì?

Trong SAST, “tĩnh” mô tả **cách kiểm tra chương trình**: công cụ suy luận từ cấu trúc và ngữ nghĩa mã thay vì phải gửi tương tác tới một bản triển khai ứng dụng hoàn chỉnh rồi quan sát phản hồi như DAST.

Điều đó **không có nghĩa mọi SAST chỉ grep văn bản**, hoặc pipeline SAST không bao giờ chạy chương trình nào. Một số bộ phân tích phải gọi trình biên dịch, build project, trích xuất thông tin kiểu, hoặc tạo cơ sở dữ liệu phân tích; những bước hỗ trợ này có thể thực thi build script trong môi trường CI. Vì vậy, vẫn cần cô lập runner và quản lý quyền khi phân tích mã không tin cậy. Bản chất “tĩnh” nằm ở kỹ thuật phân tích lỗ hổng, không nằm ở việc toàn bộ quá trình máy tính tuyệt đối không thực thi lệnh nào.

Ví dụ:

```java
String q = "SELECT id FROM users WHERE email = '" + email + "'";
statement.executeQuery(q);
```

Đây là mẫu nối dữ liệu `email` vào cú pháp SQL. SAST có thể phát hiện bằng rule cú pháp hoặc luồng dữ liệu, ngay cả khi chưa có database hay HTTP server hoạt động. DAST thì cần endpoint đang chạy để gửi request, đánh giá phản hồi và thử xác minh điều kiện khai thác trong môi trường được cho phép.

**SAST tạo bằng chứng từ mã; DAST tạo bằng chứng từ hành vi khi chạy.** Hai loại bằng chứng bổ sung cho nhau. Một cảnh báo SAST không tự chứng minh đường mã có thể truy cập từ bên ngoài; DAST không tìm thấy lỗi cũng không tự phủ định cảnh báo SAST nếu scanner chưa đi qua đường xử lý tương ứng.

## 2. Ba lớp đầu vào: mã nguồn, bytecode và biểu diễn trung gian

| Lớp | Nội dung công cụ nhìn thấy | Điểm mạnh | Giới hạn điển hình |
| --- | --- | --- | --- |
| **Mã nguồn (source)** | Tệp `.java`, `.py`, `.ts`, `.js`, v.v.; khai báo, biểu thức, lời gọi hàm | Dễ chỉ chính xác file/dòng; giữ tên biến, cấu trúc framework, ý định của người lập trình | Có thể thiếu mã sinh sau build, mã đóng gói hoặc ngữ nghĩa khó hiểu nếu thiếu build/dependency |
| **Mã đã biên dịch/bytecode** | Java `.class`/`.jar`, .NET IL và các dạng mã trung gian thực thi của runtime | Có thể phản ánh phần logic đã được biên dịch/đóng gói; hữu ích khi chỉ có artifact | Mất một phần thông tin source; phụ thuộc debug metadata, trình biên dịch, tối ưu hóa và cách ánh xạ lại dòng |
| **Biểu diễn trung gian (IR)** | AST, CFG, SSA, biểu diễn phép gán, lời gọi hàm hoặc đồ thị quan hệ do bộ phân tích xây | Chuẩn hóa cú pháp, hỗ trợ truy vấn cấu trúc, luồng điều khiển và dữ liệu | Mức chi tiết/trừu tượng do công cụ chọn; có thể bỏ qua hoặc xấp xỉ hành vi động |

**Các lớp không hoàn toàn tách biệt.** Bytecode JVM cũng có thể được xem là một loại *intermediate representation* của hệ sinh thái JVM, vì nó được thiết kế để thực thi trên máy ảo thay vì là mã máy gốc. Trong bài này, ta phân biệt **bytecode do quy trình biên dịch tạo ra** với **IR phân tích do scanner xây dựng** để hiểu rõ đường đi dữ liệu. Một công cụ có thể đọc bytecode rồi tiếp tục chuyển nó thành CFG, SSA hoặc một IR khác.

### 2.1. Luồng chuyển đổi có thể gặp

```mermaid
flowchart TB
    S["Source code: Java, Python, TS..."] --> P["Parser / extractor"]
    P --> A["AST và thông tin cú pháp/ngữ nghĩa"]
    A --> G["CFG, data flow, call graph, IR"]
    S --> C["Compiler / build khi cần"]
    C --> B["Bytecode / artifact: .class, .jar, IL..."]
    B --> X["Bytecode reader / extractor"]
    X --> G
    G --> Q["Rules / queries / dataflow analysis"]
    Q --> F["Findings + vị trí + đường dữ liệu"]
```

Đây là sơ đồ khái niệm: **không phải mọi SAST đều đi qua đủ mọi hộp hoặc theo đúng trình tự này**. Chẳng hạn, công cụ chuyên tìm mẫu có thể kiểm tra cấu trúc AST mà không dựng mô hình luồng dữ liệu đầy đủ; bộ phân tích sâu có thể cần thông tin kiểu, quan hệ liên hàm và database mã. CodeQL sử dụng cơ sở dữ liệu mã và các thư viện truy vấn để diễn đạt phân tích; Semgrep dùng cách khớp mẫu có hiểu cú pháp và, với rule/cấu hình tương ứng, phân tích luồng dữ liệu.

### 2.2. Phân tích trước và sau biên dịch

Đối với dự án Java:

```text
OrderController.java      OrderService.java      Dependency sources
        \                       /                       /
         \                     /                       /
          \-------- javac / build pipeline ------------/
                              |
                      OrderService.class
                              |
                    application.jar / .war
                              |
                       JVM khi chạy thật
```

Một SAST đọc source có thể nhận biết tên tham số, khai báo, annotation và liên kết framework trong mã. Một SAST đọc `.class`/`.jar` có thể thấy lệnh gọi, kiểm tra nhánh, các kiểu và phép toán đã biên dịch; tuy nhiên các chi tiết như comment, một số tên biến cục bộ hoặc thông tin nguồn có thể không còn. Nếu có debug/source-map metadata phù hợp, công cụ có thể đưa finding về file/dòng gốc; nếu không, location có thể chỉ còn ở mức class/method/instruction.

Đối với JavaScript/TypeScript, mã được người phát triển viết có thể qua transpilation và bundling trước khi phát hành. Việc quét `src/`, `dist/` hay bundle production là **các phạm vi khác nhau**; nên chọn theo mục tiêu và đánh giá phần logic do build thêm vào. Source map hỗ trợ đối chiếu mã sinh với mã gốc nếu có và đáng tin cậy.

## 3. Từ ký tự thành cú pháp: token và AST

Một parser thường chuyển nguồn đầu vào thành những thành phần có cấu trúc, có thể bắt đầu bằng **token** (tên biến, từ khóa, dấu ngoặc, toán tử) rồi tạo **Abstract Syntax Tree (AST)**.

Giả sử có đoạn Python:

```python
query = "SELECT * FROM orders WHERE id = " + order_id
db.execute(query)
```

Một AST *minh họa, được giản lược* có thể biểu diễn:

```text
Module
├── Assign
│   ├── Target: Name(query)
│   └── Value: BinaryOperation(+)
│       ├── StringLiteral("SELECT * FROM orders WHERE id = ")
│       └── Name(order_id)
└── Call
    ├── Function: Attribute(Name(db), execute)
    └── Argument: Name(query)
```

AST giữ cấu trúc “đây là một phép nối chuỗi”, “đây là lệnh gọi `execute`” và “tham số của lệnh gọi là biến `query`”. Nó **khác** tìm văn bản bằng grep: đổi khoảng trắng, xuống dòng hoặc format thường không làm thay đổi ý nghĩa nút AST.

### 3.1. Khớp mẫu văn bản và khớp cấu trúc

| Cách tìm | Có thể phát hiện | Những gì có thể gây nhầm |
| --- | --- | --- |
| Regex/grep | Chuỗi `execute(`, `SELECT`, dấu `+` gần câu SQL | Comment, chuỗi trong tài liệu, format code, tên trùng ngữ cảnh |
| Rule có hiểu AST | Lời gọi hàm, phép toán, các nút cú pháp | Vẫn cần biết `execute` nào thực sự là sink; có thể khớp cả code không nguy hiểm |
| Rule có thông tin kiểu/biểu tượng | Phân biệt `db.execute` với method khác cùng tên | Thiếu dependency, dynamic dispatch, reflection hoặc type inference không đầy đủ |
| Phân tích dataflow/taint | Xem dữ liệu không tin cậy có đi tới sink hay không | Cần mô hình source, sanitizer, sink và luồng qua các hàm |

Ví dụ câu `execute(query)` không tự là lỗi: nếu `query` là hằng số an toàn và dùng đúng driver, một rule chỉ so tên hàm sẽ cảnh báo quá mức. Khi kết quả có ngữ cảnh, AST là **điểm bắt đầu**, chưa phải câu trả lời đầy đủ.

### 3.2. AST hỗ trợ rule kiểu gì?

Các rule dạng:

> “Tìm lời gọi `execute` nhận chuỗi SQL được xây bằng phép nối chuỗi.”

có thể được triển khai theo các cấu trúc AST; mức độ chính xác phụ thuộc rule có theo biến trung gian hay không. Nếu phép nối nằm ở hàm khác, khớp AST nội bộ một câu lệnh có thể bỏ sót, trong khi phân tích liên hàm có thể nối các bước.

## 4. CFG: mô hình hóa nhánh và đường thực thi

**Control Flow Graph (CFG)** là đồ thị trong đó node thường biểu diễn basic block hoặc bước điều khiển, cạnh biểu diễn khả năng chuyển tiếp giữa chúng. Nó trả lời: **“Những đoạn nào có thể thực thi tiếp theo từ một vị trí?”**

Ví dụ:

```python
def run_report(user, query, db):
    if user.is_admin:
        sql = query
    else:
        sql = "SELECT id FROM reports WHERE published = 1"
    return db.execute(sql)
```

Sơ đồ CFG giản lược:

```mermaid
flowchart TD
    A["Bắt đầu"] --> B{"user.is_admin?"}
    B -- "Có" --> C["sql = query"]
    B -- "Không" --> D["sql = câu truy vấn cố định"]
    C --> E["db.execute(sql)"]
    D --> E
    E --> F["Kết thúc"]
```

CFG cho thấy có **hai đường** đi tới lệnh gọi `execute`. Nếu `query` đến từ request không tin cậy, nhánh admin có thể nguy hiểm dù nhánh còn lại dùng chuỗi hằng. Nhưng muốn kết luận có lỗ hổng khai thác được, người phân tích còn cần biết ai có thể đạt điều kiện `user.is_admin`, nguồn của `query` và tác dụng thực của `db.execute`.

### 4.1. Khả năng đi tới (reachability) không đồng nghĩa khai thác được

Có thể tồn tại một đường trong CFG về mặt cú pháp nhưng không thể xảy ra do điều kiện hoặc bất biến chương trình. Ví dụ:

```python
if x > 10 and x < 0:
    dangerous_call(x)
```

Đường vào `dangerous_call` có trong cấu trúc `if`, nhưng điều kiện với một số thực thông thường là không khả thi. Một phân tích chỉ xét cấu trúc sẽ có thể giữ đường này; phân tích chính xác hơn với ràng buộc giá trị có thể loại nó.

Trong chương trình thật, điều kiện có thể phụ thuộc cấu hình, dữ liệu, thời gian, quyền và lời gọi động; việc chứng minh một đường không khả thi thường tốn kém. Vì vậy nhiều SAST chấp nhận một mức **xấp xỉ** để đánh đổi tốc độ và độ bao phủ.

## 5. DFG: theo dõi dữ liệu qua các phép gán

**Data-Flow Graph (DFG)** mô tả quan hệ giá trị/định nghĩa giữa các phép tính. Phân tích thường quan tâm **definition–use**: giá trị được tạo ra ở đâu, được sử dụng ở đâu và qua các phép biến đổi nào.

Ví dụ:

```python
request_value = request.args["sort"]
normalized = request_value.strip()
sql = "SELECT * FROM orders ORDER BY " + normalized
db.execute(sql)
```

Luồng dữ liệu minh họa:

```mermaid
flowchart LR
    A["request.args['sort']"] --> B["request_value"]
    B --> C["strip()"]
    C --> D["normalized"]
    D --> E["Ghép thành SQL"]
    E --> F["db.execute(sql)"]
```

Vấn đề nằm ở **mối quan hệ dữ liệu**: đầu vào từ request đi vào vị trí điều khiển cấu trúc SQL. Hàm `strip()` chỉ bỏ khoảng trắng ở đầu/cuối, không phải **sanitizer** có thể bảo đảm câu SQL an toàn. Với `ORDER BY`, tên cột và hướng sắp xếp thường không thể được tham số hóa như giá trị bình thường của SQL; cách phù hợp là **allowlist** các cột/hướng sắp xếp đã định nghĩa trước, sau đó vẫn dùng parameterized query cho các giá trị dữ liệu.

Ví dụ an toàn hơn:

```python
ALLOWED_SORTS = {
    "created": "created_at",
    "amount": "total_cents",
}
sort_key = request.args.get("sort", "created")
column = ALLOWED_SORTS.get(sort_key)
if column is None:
    raise ValueError("Sort option not allowed")

sql = f"SELECT id, total_cents FROM orders ORDER BY {column}"
rows = db.execute(sql).fetchall()
```

Trong ví dụ này, `column` chỉ có thể là **một trong các chuỗi hằng do ứng dụng định nghĩa**. Dữ liệu người dùng chỉ chọn một khóa trong allowlist, không được chèn trực tiếp vào SQL. Trong API thật cần bổ sung kiểm tra quyền, giới hạn kết quả và xử lý lỗi theo thiết kế.

### 5.1. DFG, taint analysis và giới hạn của “sanitizer”

Taint analysis gắn nhãn cho dữ liệu đến từ nguồn không tin cậy rồi xem nhãn có thể chảy đến sink nguy hiểm qua các bước trung gian không. Một số bộ phân tích có thể dùng mô hình luồng dữ liệu chặt chẽ hơn; **không phải mọi DFG đều là taint analysis**, và không phải mọi rule chỉ xét cú pháp đều có khả năng tìm luồng dữ liệu.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Source** | Nơi xuất hiện dữ liệu cần kiểm soát | HTTP query/body, header, message queue, tham số CLI |
| **Propagator** | Phép toán/hàm truyền, biến đổi hoặc kết hợp dữ liệu | Phép gán, nối chuỗi, hàm format, mapping |
| **Sanitizer / validator theo ngữ cảnh** | Kiểm soát hoặc hạn chế dữ liệu theo một cách phù hợp với sink cụ thể | Chọn cột SQL bằng allowlist; encode khi xuất HTML ở ngữ cảnh chính xác |
| **Sink** | Nơi sử dụng dữ liệu có thể gây rủi ro | SQL execution, shell command, HTML injection, file path, outbound HTTP request |
| **Finding** | Một đường nghi ngờ từ source tới sink, qua bước trung gian | Input request có thể đi vào lệnh SQL được ghép chuỗi |

Cần đặc biệt chú ý: **một sanitizer chỉ có giá trị trong ngữ cảnh phù hợp**. HTML escaping không phải cách khắc phục SQL injection; xóa dấu nháy bằng regex không thay thế parameterization; encode URL không tự ngăn SSRF. Một báo cáo “data passed through sanitize()” cần được xác minh bằng hành vi của hàm và sink đích.

## 6. SSA: giúp công cụ theo dõi các phiên bản của biến

**Static Single Assignment (SSA)** là dạng biểu diễn mà mỗi **phiên bản** của biến được gán đúng một lần. Nó giúp công cụ phân tích giá trị đến từ nhánh nào và có thể đi tới đâu. Khi có nhiều đường hợp nhất, IR kiểu SSA thường sử dụng hàm `φ` (phi) để biểu diễn giá trị được chọn theo đường đi.

Mã nguồn:

```python
value = request.args["name"]
if is_internal:
    value = "system"
send(value)
```

Dạng SSA *minh họa, không phải cú pháp đầu ra của công cụ cụ thể*:

```text
value_1 = request.args["name"]
if is_internal:
    value_2 = "system"
value_3 = φ(value_1, value_2)
send(value_3)
```

Nếu `is_internal` là false, `value_3` nhận `value_1` và có thể mang dữ liệu không tin cậy. Nếu nhánh true, giá trị là một hằng do hệ thống đặt. SSA có thể hỗ trợ xác định nguồn của giá trị, nhưng kết luận cụ thể còn phụ thuộc **đường điều khiển khả thi** và điều kiện ở mỗi nhánh.

**Điểm cần nhớ:** SSA là cách biểu diễn để phân tích thuận tiện hơn; người phát triển không cần viết mã nguồn theo SSA. Cũng không có nghĩa mọi công cụ SAST đều đưa ra SSA cho người dùng.

## 7. Call graph, type analysis và phân tích liên hàm

Một lỗ hổng hiếm khi nằm gọn trong một lệnh. Dữ liệu có thể đi qua controller, service, repository và thư viện:

```java
// Minh họa đường đi dữ liệu; chưa phải API web hoàn chỉnh.
void handle(String email) {
    userService.findByEmail(email);
}

void findByEmail(String email) {
    userRepository.lookup(email);
}

void lookup(String email) {
    String sql = "SELECT id FROM users WHERE email = '" + email + "'";
    statement.executeQuery(sql);
}
```

Một **call graph** mô hình hóa quan hệ giữa caller/callee:

```mermaid
flowchart LR
    A["handle(email)"] --> B["findByEmail(email)"]
    B --> C["lookup(email)"]
    C --> D["Statement.executeQuery(sql)"]
```

Khi kết hợp call graph và dataflow, bộ phân tích có thể truy ngược từ sink `executeQuery` về `email` trong handler. Nhưng độ chính xác phụ thuộc nhiều yếu tố:

- **Phân giải kiểu và method:** lời gọi `obj.run()` có thể gọi implementation nào, nhất là với interface, inheritance hoặc dependency injection?
- **Phân tích liên hàm:** công cụ có theo giá trị qua nhiều phương thức và module không?
- **Phân tích alias/points-to:** hai biến có thể cùng trỏ đến một đối tượng, và việc sửa trường đối tượng ở một nơi có ảnh hưởng nơi khác không?
- **Phân tích context-sensitive:** kết quả của một hàm có được tách theo những vị trí gọi khác nhau không, hay gộp mọi callsite?
- **Phân tích path-sensitive:** công cụ có xét ràng buộc của điều kiện nhánh không?
- **Mô hình framework:** annotation, route, dependency injection, reflection, ORM, template engine và sanitizer đặc thù có được nhận diện không?

Ví dụ, Java reflection, dynamic class loading hoặc lời gọi native làm khó việc biết chính xác hàm nào được thực thi. JavaScript/Python có tính động mạnh khiến phân giải kiểu và call graph cũng phức tạp. Một SAST có thể **xấp xỉ bằng cách mở rộng tập khả năng**, dẫn tới thêm cảnh báo, hoặc **bỏ qua những đường chưa mô hình hóa**, làm sót lỗi.

## 8. Bytecode: SAST còn thấy gì sau khi biên dịch?

### 8.1. Bytecode JVM là gì?

Trình biên dịch Java thường chuyển `.java` thành `.class` chứa lệnh JVM. Các lệnh có thể biểu diễn việc nạp giá trị, gọi phương thức, nhảy có điều kiện, thao tác với trường hoặc tạo đối tượng.

Ví dụ mã Java:

```java
public class OrderCheck {
    public static boolean isPositive(int count) {
        return count > 0;
    }
}
```

Một dạng chỉ dẫn JVM *minh họa* của `isPositive`:

```text
iload_0             // Nạp tham số count
ifle L_false        // Nếu count <= 0 thì rẽ nhánh
iconst_1            // true
ireturn
L_false:
iconst_0            // false
ireturn
```

Chỉ dẫn minh họa cho thấy **nhánh và phép toán** vẫn hiện diện trong bytecode, ngay cả khi không còn biểu thức `count > 0` như source. Tập instruction thực tế, nhãn và thứ tự có thể khác theo trình biên dịch/phiên bản; không dùng ví dụ này để suy ra `javap` sẽ in ra chính xác từng dòng.

Có thể tự quan sát trên máy phát triển đã cài JDK, trong thư mục thử nghiệm riêng:

```bash
javac -g OrderCheck.java
javap -c -l OrderCheck
```

Tùy JDK, `javap -c` cho thấy bytecode, `-l` cho biết bảng dòng/biến cục bộ nếu có thông tin tương ứng. Đây là thao tác đọc artifact minh họa; **không cần chạy chương trình web** để quan sát bytecode.

### 8.2. Lợi ích khi phân tích bytecode

- **Gần với thứ được đóng gói:** có thể khảo sát những class thực sự có trong `.jar`/`.war` thay vì chỉ dựa vào danh mục source.
- **Hữu ích khi thiếu source:** một số phần mềm hoặc dependency được phân phối chỉ dưới dạng artifact đã biên dịch.
- **Có ngữ nghĩa lệnh thống nhất hơn:** các cú pháp Java khác nhau có thể được trình biên dịch hạ xuống các thao tác JVM phù hợp, từ đó hỗ trợ xây CFG và dataflow.
- **Có thể nhận ra lời gọi thư viện/bytecode sinh ra:** mã do annotation processor hoặc compiler tạo có thể xuất hiện trong artifact nếu đã được đóng gói.

Tuy nhiên, SAST trên bytecode **không mặc nhiên đầy đủ hơn** SAST trên source. Một scanner chỉ đọc một phần `.jar` hoặc không xử lý được reflection vẫn có khoảng trống. Việc có bytecode cũng không tự cung cấp chính sách quyền, cấu hình production hoặc dữ liệu chạy thật.

### 8.3. Thông tin có thể mất sau biên dịch

| Thông tin | Ở source | Sau biên dịch có thể ra sao? | Ảnh hưởng triage |
| --- | --- | --- | --- |
| Comment, format | Thường có đầy đủ | Thường không còn trong bytecode | Khó hiểu dụng ý, khó đối chiếu tài liệu trong code |
| Tên biến cục bộ | Thường rõ | Có thể mất nếu thiếu debug metadata | Finding chỉ có offset/slot hoặc tên suy đoán |
| Dòng source | Có vị trí file/dòng | Có thể có line number table; không bắt buộc | Khó tự động tạo annotation chính xác trên PR |
| Cấu trúc biểu thức | Rõ theo syntax source | Có thể chuyển thành nhiều lệnh stack/nhánh | Cần nâng thành IR phù hợp để phân tích |
| Kiểu generic | Có trong khai báo source | Một số thông tin chịu ảnh hưởng của type erasure, có thể còn metadata chữ ký | Cần xem metadata và ngữ nghĩa runtime |
| Annotation | Có ở source | Tùy retention policy, không phải annotation nào cũng có mặt | Bộ phân tích bytecode có thể không thấy metadata chỉ dành cho source |
| Lambda, synthetic bridge, compiler-generated code | Viết gọn trong source | Có thể sinh class/method hoặc cấu trúc khác | Vị trí báo lỗi có thể ở synthetic method, cần map về source |
| Tên phương thức/lớp | Thường dễ đọc | Có thể bị obfuscate/minify theo build | Khó lần về code nếu thiếu mapping |

**Bytecode và binary là hai phạm trù khác nhau tùy nền tảng.** Ví dụ mã máy native sau biên dịch C/C++ yêu cầu kỹ thuật phân tích khác với JVM bytecode; không được áp dụng nguyên xi suy luận về `.class` cho mọi file thực thi. Một số SAST hỗ trợ binary analysis, nhưng phải kiểm tra phạm vi và khả năng cụ thể của công cụ.

### 8.4. Source, bytecode và bản triển khai có thể lệch nhau

Giả sử:
- SAST đọc `main` tại commit A.
- CI biên dịch từ commit B và thêm mã được sinh trong build.
- Staging chạy artifact khác nữa do dùng cache image cũ.

Ba kết quả đang nói về **ba tập mã** khác nhau. Để đánh giá đúng, hãy lưu commit SHA, build ID, artifact digest, cấu hình build và đường dẫn thực sự đã phân tích. Khi DAST báo lỗi trên staging, cần lần về **artifact đang chạy** rồi đối chiếu với source/bytecode mà SAST đã quét.

## 9. Quy trình từ rule SAST tới finding

Một quy trình phân tích điển hình có thể được hình dung như sau:

```mermaid
flowchart TB
    A["Xác định source/artifact + ngôn ngữ"] --> B["Parse hoặc extract"]
    B --> C["AST + type/symbol information"]
    C --> D["CFG / call graph / dataflow (nếu cần)"]
    D --> E["Áp rule, query, mô hình source/sink"]
    E --> F["Sinh vị trí + đường chứng cứ"]
    F --> G["Triage: giả thuyết có đúng không?"]
    G --> H["Sửa code + regression test + quét lại"]
```

### 9.1. Rule tìm mẫu nguy hiểm

Rule đơn giản có thể kiểm tra cách gọi một API vốn nguy hiểm hoặc mẫu mã bị cấm. Ví dụ: cấm dùng hàm thực thi shell với chuỗi đầu vào không được kiểm soát, hoặc gắn cảnh báo với lời gọi một hàm xử lý mật mã lỗi thời. Kiểu rule này thường nhanh, dễ giải thích và hữu ích trong pull request, nhưng có thể tạo dương tính giả khi không có bối cảnh dữ liệu.

### 9.2. Rule kiểm tra đường dữ liệu

Rule phức tạp hơn cần khai báo:
- **Nguồn:** giá trị từ request, message, file do người dùng kiểm soát.
- **Đích:** `executeQuery`, command runner, HTML sink, tạo đường dẫn file, request HTTP ra ngoài.
- **Bước lan truyền:** gán, nối, trả về hàm, dữ liệu qua field/collection.
- **Điểm loại trừ đúng ngữ cảnh:** parameterized SQL, allowlist, encoding đúng sink hoặc ràng buộc kiểu đã được chứng minh.
- **Điều kiện phân tích:** hàm được gọi, nhánh khả thi, dữ liệu thật có tới sink không.

Tùy công cụ và cấu hình, báo cáo có thể chỉ một dòng, một chuỗi lời gọi hoặc toàn bộ **data-flow path**. Đây là lý do khi đọc finding cần nhìn đường dữ liệu, không chỉ nhìn severity.

### 9.3. Ví dụ tìm lỗi SQL injection bằng luồng dữ liệu

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

class OrderRepository {
    ResultSet find(Connection conn, String orderId) throws SQLException {
        String sql = "SELECT id, owner_id FROM orders WHERE id = '" + orderId + "'";
        Statement statement = conn.createStatement();
        return statement.executeQuery(sql);
    }
}
```

Đoạn code minh họa **không an toàn**: `orderId` bị ghép vào cú pháp SQL. Một finding có thể mô tả:

```text
Nguồn giả định:  orderId nhận từ HTTP request
Biến đổi:        string concatenation vào sql
Đích nguy hiểm:  Statement.executeQuery(sql)
Lý do:           cấu trúc SQL phụ thuộc dữ liệu người gọi
Cần xác minh:    nguồn orderId, quyền gọi, câu lệnh và cơ chế bảo vệ khác
```

Sửa bằng `PreparedStatement` và truy vấn tham số hóa:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

class OrderRepository {
    ResultSet find(Connection conn, String orderId) throws SQLException {
        String sql = "SELECT id, owner_id FROM orders WHERE id = ?";
        PreparedStatement statement = conn.prepareStatement(sql);
        statement.setString(1, orderId);
        return statement.executeQuery();
    }
}
```

Đây chỉ là minh họa cơ chế parameterization, **chưa đầy đủ cho production**: code thực cần quản lý vòng đời `PreparedStatement` và `ResultSet`, đóng tài nguyên đúng cách, dùng kiểu ID phù hợp và kiểm tra phân quyền theo chủ sở hữu/tenant. Dù không còn SQL injection, truy vấn chỉ theo `id` vẫn có nguy cơ BOLA nếu người gọi có thể lấy đơn ngoài quyền.

## 10. Semgrep và CodeQL ở mức cơ chế

### 10.1. Semgrep: rule theo cú pháp, có thể dùng dataflow

Semgrep hữu ích với những quy tắc dựa trên **mẫu cấu trúc mã**: sự hiện diện của lời gọi, giá trị, phép toán hoặc tổ hợp điều kiện cụ thể. Với chế độ và rule hỗ trợ, có thể dùng **taint mode** để tìm nguồn dữ liệu đến đích nguy hiểm qua một số bước trung gian.

Ví dụ lệnh quét source bằng bộ rule được chọn tự động:

```bash
semgrep scan --config auto --json --output semgrep-findings.json .
```

Lệnh này minh họa cách tạo báo cáo JSON, **không phải bằng chứng mọi loại lỗ hổng đều đã được bao phủ**. Cần đọc log về tệp được quét, tệp bị exclude, lỗi parser, ngôn ngữ được hỗ trợ, rule đã chạy và dữ liệu ngoài scope. Khi cần rule tùy chỉnh, đội phát triển phải chọn mô hình source/sink hợp với framework và kiểm thử rule trên ví dụ có lỗi/có sửa lỗi.

Ví dụ một rule **khớp mẫu cục bộ** cho Python, chỉ để minh họa ý nghĩa rule:

```yaml
rules:
  - id: sample-string-sql-concat
    languages: [python]
    severity: WARNING
    message: "Kiểm tra phép nối chuỗi SQL trước khi thực thi"
    patterns:
      - pattern: $DB.execute($QUERY)
      - pattern-inside: |
          $QUERY = $LEFT + $RIGHT
          ...
```

Rule này chỉ bắt **một hình dạng cú pháp** và có thể báo cả trường hợp không có input không tin cậy; không được trình bày là giải pháp phát hiện SQL injection toàn diện. Đường dataflow qua hàm/biến phức tạp đòi hỏi rule phù hợp hơn, có thể là phân tích taint và mô hình framework. Cấu hình rule mẫu cần được thử với phiên bản công cụ thực tế trước khi đưa vào CI.

### 10.2. CodeQL: truy vấn quan hệ trên cơ sở dữ liệu mã

CodeQL dùng trình extractor để đưa thông tin mã vào một **CodeQL database**. Sau đó query và thư viện phân tích có thể sử dụng quan hệ cú pháp, kiểu, luồng dữ liệu và các khái niệm bảo mật khác để tạo finding.

Luồng minh họa:

```text
Repository / build
        |
 CodeQL extractor
        |
 CodeQL database
        |
  Query packs + libraries
        |
  Kết quả SARIF / báo cáo
```

Ví dụ lệnh đối với **dự án Python** đã có CodeQL CLI và query pack tương ứng:

```bash
codeql database create ./codeql-db --language=python --source-root=.
codeql database analyze ./codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Với các ngôn ngữ biên dịch như Java/C#, quá trình extraction có thể cần build phù hợp và các dependency tương ứng; lựa chọn chế độ build thay đổi theo ngôn ngữ, CLI và pipeline. Phải xác minh database phản ánh đúng **module, target, build profile và revision** dự kiến, chứ không chỉ nhìn việc tạo tệp SARIF thành công.

**Lưu ý:** Không nên mô tả CodeQL đơn giản là “quét bytecode”: điểm chính là **trích xuất mã và quan hệ ngữ nghĩa để truy vấn**, và cách trích xuất cụ thể phụ thuộc ngôn ngữ. Tương tự, không nên mô tả Semgrep chỉ là grep: công cụ sử dụng cú pháp mã và có khả năng phân tích sâu hơn trong các chế độ/rule thích hợp.

### 10.3. Chọn công cụ/phương pháp theo câu hỏi

| Cần kiểm tra | Cách tiếp cận hữu ích | Điều phải xác minh |
| --- | --- | --- |
| Mẫu dùng API nguy hiểm trong một file | AST/pattern rule, ví dụ Semgrep | Rule có khớp đúng API/framework và có bỏ sót cú pháp tương đương không? |
| Dữ liệu từ HTTP qua controller/service tới SQL | Taint/dataflow liên hàm, ví dụ rule hỗ trợ hoặc CodeQL query | Source, sink, sanitizer và call graph có đúng không? |
| Chỉ có `.jar` từ một thành phần JVM | Công cụ phân tích bytecode hỗ trợ JVM | Đã đọc đúng artifact, ánh xạ source và thư viện cần thiết chưa? |
| Mã TypeScript biến thành JS bundle | Phân tích source cùng metadata build; bổ sung phân tích output khi phù hợp | Source map, generated code, dependency và cấu hình compile |
| Lỗ hổng chỉ xuất hiện khi reverse proxy thêm header sai | DAST/config review; IaC scanning nếu cấu hình có trong phạm vi | Ứng dụng trên staging/production có cấu hình giống source dự kiến không? |
| Lỗ hổng nghiệp vụ giữa tenant A và B | Kiểm thử role/tenant có chủ đích + DAST khi phù hợp | Có hai danh tính, dữ liệu đúng chủ sở hữu và kịch bản chứng minh vi phạm không? |

## 11. Vì sao SAST có cảnh báo sai và bỏ sót?

**Dương tính giả (false positive)** là cảnh báo không tương ứng với lỗ hổng thực tế trong ngữ cảnh đã đánh giá. **Âm tính giả (false negative)** là lỗ hổng có thật nhưng công cụ không phát hiện. Cả hai có thể bắt nguồn từ biểu diễn mã và giới hạn phân tích.

### 11.1. Dương tính giả thường gặp

- **Mô hình source quá rộng:** mọi chuỗi đều bị xem là không tin cậy trong khi một giá trị thực ra chỉ đến từ allowlist hằng.
- **Thiếu thông tin đường thực thi:** CFG giữ một nhánh không khả thi, hoặc phân tích gộp kết quả nhiều callsite.
- **Không nhận sanitizer đúng:** công cụ không hiểu hàm riêng đã áp dụng allowlist hoặc parameterization.
- **Gắn nhầm method cùng tên:** rule khớp `execute` nhưng đó không phải API thực thi SQL/OS command.
- **Thiếu ngữ cảnh deployment:** mã nằm trong tính năng không bật hoặc chỉ chạy trong bộ test — vẫn cần xem tương lai và đường truy cập khác trước khi loại trừ.

Ví dụ: đoạn code nhận `sort` từ request nhưng chuyển nó qua dictionary allowlist. Một phân tích chỉ xem việc nối chuỗi SQL có thể báo, nhưng người review phải xác nhận `column` chỉ có thể là hằng được chọn và không có đường gán khác.

### 11.2. Âm tính giả thường gặp

- File/module không được đưa vào lượt quét, bị exclude hoặc parser lỗi.
- Ngôn ngữ/framework không được rule hỗ trợ; source và sink mới chưa được mô hình hóa.
- Dữ liệu đi qua callback, reflection, dynamic import, ORM, message queue hoặc native code mà call graph không theo được.
- Mã đã biên dịch/bundle chứa logic khác source được quét.
- Rule chỉ tìm mẫu cú pháp, bỏ lỡ cùng lỗi được viết theo hình dạng khác.
- Lỗi nằm ở runtime configuration, phân quyền nghiệp vụ hoặc tương tác các dịch vụ chứ không có mẫu rõ ràng trong mã đã quét.

### 11.3. Chọn độ chính xác và độ bao phủ

Một bộ phân tích có thể dùng mô hình **bảo thủ (over-approximation)**: tính cả những đường *có thể xảy ra* để giảm nguy cơ bỏ sót, nhưng thường tạo thêm đường không thực tế. Nếu giới hạn bớt đường để tập trung vào kết quả chắc chắn hơn, công cụ có thể bỏ qua một số trường hợp hiếm hoặc động.

Không có lời hứa thực tế rằng SAST trên mọi ngôn ngữ, mọi framework và mọi loại lỗ hổng sẽ vừa không có dương tính giả, vừa không có âm tính giả. Khi diễn giải kết quả phải nói rõ **phạm vi, quy tắc, giả định và bằng chứng**.

## 12. Cách đọc finding dựa trên biểu diễn mà công cụ dùng

Giả sử báo cáo có nội dung:

```text
Rule: possible-sql-injection
Location: src/repository/OrderRepository.java:8
Sink: java.sql.Statement.executeQuery
Source: parameter orderId
Flow: handle() -> findById() -> lookup() -> executeQuery()
Severity: HIGH (theo bộ rule)
```

Thông tin này đặt ra một loạt câu hỏi cụ thể:

1. **Tệp và phiên bản:** đường dẫn/line có thuộc commit đang chạy không? Đó là source đã quét hay kết quả map lại từ bytecode?
2. **Rule:** rule tìm mẫu lời gọi hay có dataflow liên hàm? Nó có hiểu API/framework đang dùng không?
3. **Nguồn:** `orderId` thực sự xuất phát từ HTTP input không tin cậy, hay đã được ràng buộc trước đó?
4. **Đường dữ liệu:** dữ liệu có thay đổi qua sanitizer, allowlist, converter hoặc hàm kiểm tra nào không? Công cụ có bỏ qua nó không?
5. **Sink:** method `executeQuery` có thực sự nhận câu SQL ghép chuỗi hay nhận statement đã tham số hóa?
6. **Điều kiện khai thác:** route có mở, người dùng có quyền gọi, nhánh có thể chạy, dữ liệu có ảnh hưởng tới DB không?
7. **Hướng sửa:** parameterize SQL, kiểm tra quyền theo đối tượng, bổ sung regression test và quét lại.
8. **Bằng chứng xác nhận:** nếu có môi trường staging và phạm vi kiểm thử được phép, dùng DAST/kiểm thử tích hợp để kiểm tra hành vi liên quan. Không dùng payload trên hệ thống ngoài quyền.

Severity do rule gắn là thông tin hỗ trợ ưu tiên, **không thay thế đánh giá ảnh hưởng và khả năng khai thác** trong hệ thống cụ thể.

### 12.1. Khi báo cáo chỉ trỏ tới bytecode

Một finding ở `com.example.OrderRepository.lookup()` hoặc offset bytecode cần được lần về:

- `.jar`/`.class` nào tạo finding và checksum/version của artifact.
- Class/method tương ứng thuộc module nào.
- Có line-number table, source archive, bản đồ obfuscation hoặc commit build không.
- Lệnh gọi nguy hiểm xảy ra trên đường nào; có dữ liệu từ bên ngoài đi tới hay không.
- Tài khoản/route/cấu hình nào kích hoạt nó trên ứng dụng đã triển khai.

Không phán đoán “line 8” của một source checkout bất kỳ là nơi lỗi nếu artifact được biên dịch từ một phiên bản khác.

## 13. Thực hành: cùng một vấn đề qua ba cách nhìn

Giả sử ứng dụng nhận tiêu chí tìm kiếm sản phẩm từ người dùng.

### 13.1. Mã nguồn

```python
def find_product(db, raw_category):
    category = raw_category.strip()
    sql = "SELECT id, title FROM products WHERE category = '" + category + "'"
    return db.execute(sql).fetchall()
```

**Quan sát source:** phép `strip()` không đảm bảo category không chứa ký tự ảnh hưởng tới SQL. Câu truy vấn dùng nối chuỗi. Nếu `raw_category` đến từ HTTP, tồn tại giả thuyết SQL injection.

### 13.2. AST và dataflow (minh họa)

```text
AST:
Assign(category, Call(raw_category.strip))
Assign(sql, Concat(StringLiteral, category, StringLiteral))
Call(db.execute, sql)

Taint/dataflow:
HTTP input -> raw_category -> strip() -> category
           -> concatenation -> sql -> db.execute(sql)
```

**Quan sát biểu diễn:** AST phát hiện cấu trúc; dataflow mô tả đường dữ liệu. Cần mô hình `strip` là **propagator**, không coi đó là sanitizer SQL. Việc có source thật sự hay không phụ thuộc caller.

### 13.3. Nếu chương trình được biên dịch sang bytecode/IR

Python không mặc định tạo bytecode JVM; Python có dạng bytecode của interpreter riêng. Một bộ phân tích có thể đọc source rồi dựng IR hoặc (nếu hỗ trợ) phân tích biểu diễn bytecode Python. Mọi lệnh, định dạng và khả năng map về source đều **phụ thuộc phiên bản Python/công cụ**.

Ở mức ý niệm, một IR của ví dụ có thể biểu diễn:

```text
v1 = arg(raw_category)
v2 = call str.strip(v1)
v3 = concat("SELECT ... category = '", v2, "'")
v4 = call db.execute(v3)
return call v4.fetchall()
```

IR giúp tách **ngữ nghĩa luồng dữ liệu** khỏi cách mã được format. Đây là pseudo-IR tự viết cho mục đích giảng dạy, không phải đầu ra thật của bytecode Python, Semgrep hoặc CodeQL.

### 13.4. Sửa và xác minh

```python
def find_product(db, raw_category):
    category = raw_category.strip()
    sql = "SELECT id, title FROM products WHERE category = ?"
    return db.execute(sql, (category,)).fetchall()
```

Ví dụ dùng placeholder `?` của driver tương thích như `sqlite3`. Việc trim input vẫn có thể phục vụ chuẩn hóa nghiệp vụ, nhưng **parameterized query** mới là biện pháp đảm bảo dữ liệu không thay đổi cấu trúc câu SQL. Sau sửa:

- Chạy unit/integration test với category hợp lệ, rỗng, Unicode và ký tự đặc biệt.
- Xem kết quả SAST và xác nhận không còn đường nối input vào SQL syntax ở nhánh này.
- Trên staging được phép, chạy kiểm thử API tương ứng với quyền và dữ liệu phù hợp nếu muốn xác minh hành vi runtime.
- Kiểm tra trường hợp khác ngoài function, nhất là các đường gọi tương tự trong repository.

## 14. Tích hợp SAST dựa trên chất lượng phân tích

```mermaid
flowchart LR
    A["PR: xác định commit + module"] --> B["Chọn rule và công cụ theo ngôn ngữ"]
    B --> C["Extract/parse/build theo yêu cầu"]
    C --> D["Phân tích AST, bytecode, IR"]
    D --> E["Lưu finding + lỗi phân tích + danh mục tệp"]
    E --> F["Triage + sửa + regression test"]
    F --> G["Kết hợp DAST trên staging khi thích hợp"]
```

Đưa SAST vào CI/CD không chỉ là làm cho command trả exit code thành công. Cần có **bằng chứng scanner thực sự hiểu và phân tích phần mã định kiểm**.

| Trước khi quét | Trong khi quét | Sau khi quét |
| --- | --- | --- |
| Ghi commit SHA, module/ngôn ngữ, phạm vi exclude | Theo dõi parser errors, extractor/build errors | Ghi file/module thật sự phân tích |
| Chọn rule bảo mật cho framework và sink | Bảo đảm bộ phân tích thấy dependency, kiểu khi cần | Kiểm tra findings cùng source-to-sink/context |
| Xác định source hoặc artifact phù hợp | Không bỏ lỗi phân tích âm thầm | Lưu SARIF/JSON, tách scanner failure với 0 findings |
| Xác định chính sách triage và baseline | Giới hạn quyền CI, giữ secret an toàn | Sửa nguyên nhân, regression test, đánh giá false positive |

### 14.1. Quyết định mức chặn pipeline

Bộ quy tắc có thể tạo nhiều cảnh báo ban đầu. Cần phân biệt:

- **Scanner failed:** không parse/extract được mã, không tạo được database, hoặc báo cáo thiếu dữ liệu. Đây là **sự cố độ bao phủ**, không phải “không có lỗi”.
- **Scanner completed, no findings:** không có finding theo **những rule và tập mã đã quét**.
- **Finding needs triage:** có đường mã nghi ngờ nhưng chưa xác minh.
- **Confirmed high-risk issue:** phát hiện đã được xác nhận với ngữ cảnh ảnh hưởng; có thể chặn merge/release theo chính sách đội.

Có thể bắt đầu bằng báo cáo và baseline, rồi chặn với lỗi mới đã được xác minh hoặc đạt tiêu chí rõ ràng. Không nên tự động hạ mức rủi ro chỉ vì công cụ khác không báo: DAST có thể chưa chạm đúng đường chạy.

## 15. Tình huống đánh giá hiểu biết

### Tình huống A: Source sạch nhưng artifact không khớp

Đội quét source tại commit A, trong khi staging chạy `orders.jar` được build từ commit B. DAST tìm thấy lỗi ở endpoint đơn hàng.

**Phân tích:** Phải xác nhận digest/build provenance của artifact và đối chiếu source revision thực. Cần quét đúng revision hoặc artifact liên quan. Không dùng báo cáo source commit A để kết luận về bytecode của B.

### Tình huống B: Finding chỉ có bytecode offset

Công cụ báo sink ở `OrderRepository.lookup`, bytecode offset `37`, không có dòng source.

**Phân tích:** Xác định phiên bản `.jar`, tìm class/method, line-number metadata nếu có, mapping obfuscation và source đúng bản build. Nếu không khôi phục được dòng chính xác, ghi nhận giới hạn thay vì gán bừa vào file source đang mở.

### Tình huống C: Rule phát hiện phép nối SQL nhưng không biết đường input

Một rule AST báo câu SQL ghép chuỗi trong hàm nội bộ. Người phát triển nói “chỉ có thể truyền hằng số”.

**Phân tích:** Tìm mọi caller/call graph, kiểm tra source thực tế và các nhánh chạy; nếu chỉ có allowlist hằng và không có đường khác, có thể là dương tính giả theo ngữ cảnh. Nếu dữ liệu từ request đi qua biến trung gian, đây có thể là lỗi thật. Ghi bằng chứng thay vì tắt toàn bộ rule.

### Tình huống D: SAST báo sai sau khi sửa

Công cụ vẫn cảnh báo SQL injection sau khi đã chuyển sang `PreparedStatement`.

**Phân tích:** Xem đường dữ liệu được báo có thuộc source mới không, query đã parameterized đúng API chưa, có nối chuỗi ở bước khác không và scanner có dùng database/cache từ build cũ không. Chỉ đánh dấu false positive khi đã xác minh cụ thể.

### Tình huống E: CodeQL phân tích thiếu module

Job tạo thành công database và SARIF, nhưng service Java dùng trong production không được build trong profile CI quét.

**Phân tích:** Kiểm tra quá trình extractor/build và danh sách module được đưa vào database; bổ sung profile/target thích hợp và chạy lại. Có SARIF không chứng minh toàn bộ code đã được phân tích.

### Tình huống F: Bytecode không có lỗi nhưng runtime lộ dữ liệu

Ứng dụng chạy sau reverse proxy trả cookie không có thuộc tính bảo vệ được yêu cầu. SAST mã Java không báo.

**Phân tích:** Rủi ro có thể xuất hiện ở middleware hoặc cấu hình reverse proxy/runtime. DAST kiểm tra response trên bản triển khai và review cấu hình có thể phù hợp hơn. Phải xem tập đầu vào SAST có bao gồm cấu hình tương ứng hay không.

## 16. Checklist đọc một kết quả phân tích tĩnh

- [ ] Xác định **đầu vào** của scanner: source, bytecode, binary, generated code hay IR.
- [ ] Ghi đúng **commit SHA, artifact version/digest, module, ngôn ngữ, build profile**.
- [ ] Kiểm tra danh mục file/class được phân tích và lý do exclude.
- [ ] Xác định scanner dùng **mẫu cú pháp, phân tích kiểu, dataflow hay liên hàm** trong finding này.
- [ ] Với dataflow, lần rõ **source, propagator, sanitizer và sink**.
- [ ] Đối chiếu các nhánh CFG, quyền, điều kiện chạy và đường đi thực tế.
- [ ] Với finding bytecode, tra đúng source/line mapping hoặc ghi nhận giới hạn.
- [ ] Xác minh cảnh báo bằng code, test hoặc DAST có kiểm soát; không suy từ severity.
- [ ] Khi sửa, thêm regression test và quét lại đúng revision/artifact.
- [ ] Ghi nhận scanner failure và khoảng trống độ bao phủ riêng với kết quả 0 finding.

### Ghi nhớ

- **Mã nguồn** giữ cấu trúc người viết và thường cho vị trí sửa dễ hiểu; **bytecode** cho thấy một dạng chương trình đã biên dịch, có thể mất metadata source và cần ánh xạ lại khi triage.
- **AST** mô tả cấu trúc cú pháp, **CFG** mô tả khả năng chuyển nhánh, **DFG** mô tả quan hệ dữ liệu, **call graph** mô tả quan hệ gọi hàm, còn **SSA** là một cách chuẩn hóa phép gán để hỗ trợ suy luận.
- **IR là phương tiện phân tích, không phải một công cụ bảo mật riêng.** Một scanner có thể kết hợp nhiều biểu diễn hoặc dùng một phần trong số đó.
- **Taint/dataflow** hỗ trợ phát hiện dữ liệu không tin cậy đi tới sink nguy hiểm; cần mô hình đúng source, sanitizer và ngữ cảnh để tránh kết luận sai.
- **Semgrep và CodeQL** hỗ trợ nhiều cách khảo sát source/quan hệ mã tùy cấu hình và ngôn ngữ. Kết quả chỉ có ý nghĩa khi biết chính xác tập mã/rule đã phân tích.
- **SAST bổ sung cho DAST**: phân tích mã cho thấy giả thuyết và đường sửa, kiểm thử động trên bản triển khai có thể cung cấp bằng chứng hành vi; cả hai đều có giới hạn phạm vi.
