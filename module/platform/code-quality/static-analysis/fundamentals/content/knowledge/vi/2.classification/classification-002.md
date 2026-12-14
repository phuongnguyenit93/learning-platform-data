# Kiểm tra văn bản, token, cú pháp và ngữ nghĩa

Trong phân tích tĩnh mã nguồn, một quy tắc có thể chỉ tìm một chuỗi ký tự, nhận diện chuỗi token, so khớp cấu trúc cú pháp hoặc suy luận về ý nghĩa và đường đi của dữ liệu. Bốn mức **văn bản → token → cú pháp → ngữ nghĩa** giúp giải thích vì sao hai công cụ cùng kiểm tra Java nhưng phát hiện những loại vấn đề khác nhau, cần lượng thông tin khác nhau và có thể đưa ra cảnh báo khác nhau.

Bài học thuộc mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**: nắm nguyên lý phân tích tĩnh mã nguồn và bytecode, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi và nguy cơ bảo mật; biết đọc cảnh báo, đánh giá *false positive* và tích hợp bộ phân tích Java vào IDE, build, CI. Phạm vi ở đây là **phân loại cách quy tắc quan sát chương trình**, không phải xếp hạng công cụ từ “tốt” đến “kém”. Một công cụ thực tế thường kết hợp nhiều mức.

## 1. Bức tranh tổng thể

| Mức kiểm tra | Biểu diễn chính | Có thể phát hiện | Giới hạn điển hình |
|---|---|---|---|
| **Văn bản** (*textual*) | Ký tự, dòng, biểu thức chính quy | Khoảng trắng cuối dòng, từ khóa bị cấm trong chú thích, mẫu tên đơn giản | Không phân biệt chắc chắn mã thực thi với chuỗi ký tự/chú thích; dễ lệ thuộc định dạng |
| **Token** (*lexical*) | Từ khóa, định danh, toán tử, dấu phân cách, literal | Quy ước về từ khóa/toán tử, chuỗi token đáng chú ý, cấu trúc nông | Biết loại token nhưng chưa hiểu đầy đủ cây lệnh, phạm vi và kiểu của tên |
| **Cú pháp** (*syntactic*) | Cây cú pháp trừu tượng (**AST**) | `catch` rỗng, khối `if` không có ngoặc theo chính sách, dạng lời gọi hoặc biểu thức | Cấu trúc giống nhau có thể mang ý nghĩa khác nhau tùy kiểu, đối tượng và đường chạy |
| **Ngữ nghĩa** (*semantic*) | AST + bảng ký hiệu, kiểu, quan hệ lời gọi; có thể thêm **CFG**, luồng dữ liệu | Dùng sai kiểu/API, truy cập có nguy cơ `null`, tài nguyên chưa đóng, dữ liệu không tin cậy đi vào SQL | Phụ thuộc classpath, mô hình thư viện và giả định phân tích; có thể tốn tài nguyên, vẫn có báo sai/bỏ sót |

**Cần phân biệt:** “Cú pháp” trả lời *chương trình được viết theo cấu trúc nào?*; “ngữ nghĩa” trả lời *các tên, kiểu và đường chạy có ý nghĩa gì trong bối cảnh này?*. Trình biên dịch `javac` cũng kiểm tra cú pháp và kiểu; các công cụ phân tích tĩnh bổ sung quy tắc chất lượng, lỗi tiềm ẩn và bảo mật, đôi khi cần suy luận sâu hơn quá trình biên dịch thông thường.

Một pipeline đơn giản cho Java trông như sau:

```mermaid
flowchart LR
    A["Nguồn .java"] --> B["Tách token (lexer)"]
    B --> C["Token"]
    C --> D["Phân tích cú pháp (parser)"]
    D --> E["AST"]
    E --> F["Phân giải tên và kiểu"]
    F --> G["CFG / phân tích luồng dữ liệu"]
    G --> H["Áp dụng quy tắc, sinh cảnh báo"]
    P["Classpath, thư viện, mã nguồn liên quan"] --> F
    Q["Bytecode .class"] --> R["Đọc lệnh JVM, tạo đồ thị luồng"]
    R --> G
```

Sơ đồ thể hiện những bước *có thể* có, không phải công cụ nào cũng chạy toàn bộ pipeline. Một kiểm tra khoảng trắng không cần parser; một kiểm tra dữ liệu đi đến truy vấn SQL thường cần biết lời gọi nào thực sự là nơi thực thi SQL và dữ liệu được truyền đến đó ra sao.

## 2. Kiểm tra văn bản: nhìn mã như một tệp ký tự

Quy tắc văn bản dựa vào ký tự hoặc dòng; có thể dùng so khớp chuỗi hay regex. Nó phù hợp với **kiểu trình bày**, danh sách thuật ngữ, chỉ thị đặc biệt trong comment hoặc chính sách đơn giản áp dụng cho mọi tệp.

Ví dụ, giả sử có quy định không để dấu cách ở cuối dòng và cần rà soát các nhãn `TODO`. Một phép tìm mẫu ký tự giải quyết việc đó nhanh, không cần phân tích mã Java.

Tuy nhiên, khi tìm `System.out.println` bằng cách quét tệp, cả ba vị trí dưới đây đều trùng mẫu văn bản:

```java
class MessageDemo {
    String example = "System.out.println(\"hello\")"; // chỉ là chuỗi

    void run() {
        // System.out.println("old code"); // chú thích
        System.out.println("real call");  // lời gọi thực sự
    }
}
```

Nếu mục tiêu là cấm lời gọi in trực tiếp trong mã chạy, hai kết quả đầu là **false positive**: chuỗi và comment không thực thi lời gọi. Regex có thể bổ sung vài ngoại lệ nhưng sẽ khó xử lý nhất quán literal nhiều dòng, escape, comment và biến thể định dạng. Ngược lại, nếu mục tiêu thực sự là tìm *mọi nơi có chuỗi ký tự* để thực hiện chuyển đổi tài liệu, quét văn bản là đúng yêu cầu.

**Khi dùng:** quy tắc format, phát hiện nhãn trong tài liệu/comment, rà soát thô trước khi phân tích sâu. **Không nên dùng một kết quả so khớp chuỗi đơn lẻ để kết luận có đường thực thi nguy hiểm.**

## 3. Kiểm tra token: nhận biết đơn vị từ vựng

**Lexer** (bộ tách từ vựng) đọc ký tự và tạo các token như `if` (từ khóa), `name` (định danh), `(`, `)`, `==` (toán tử), `"abc"` (literal). Khoảng trắng/comment thường được bỏ qua trong luồng token phục vụ parser, dù nhiều công cụ vẫn lưu chúng ở kênh riêng để kiểm tra style.

Chẳng hạn hai câu sau được định dạng khác nhau nhưng đều có chuỗi token cơ bản `if`, `(`, `ready`, `)`, `{`, `run`, `(`, `)`, `;`, `}`:

```java
if (ready) { run(); }

if(ready){
    run();
}
```

Nhờ đó, một quy tắc dựa trên token không bị tác động bởi nhiều khác biệt về khoảng trắng. Bộ quét token cũng có thể bỏ qua chữ `System.out.println` khi nó nằm trong literal hoặc comment ở ví dụ trước và chỉ giữ phần lời gọi có token mã.

Tuy vậy, token `executeQuery` chỉ cho biết đây là một *tên xuất hiện trong biểu thức*. Không có phân giải ký hiệu/kiểu, ta chưa biết tên đó gắn với phương thức nào hay có thực sự là API JDBC nhạy cảm. Tương tự, chuỗi token `a == b` chưa chứng minh là so sánh sai: với số nguyên, `==` thường hợp lệ; với hai chuỗi `String`, nó so sánh **tham chiếu** nên thường không đúng khi muốn so sánh nội dung.

**Khi dùng:** quy tắc từ vựng, quy ước token, tiền lọc mẫu trước các bước đắt hơn. Quét token chưa thay thế parser trong việc hiểu một biểu thức thuộc điều kiện nào, hoặc tên nào nằm trong phạm vi nào.

## 4. Kiểm tra cú pháp: hiểu cấu trúc AST

**Parser** dùng ngữ pháp Java để dựng cây cú pháp trừu tượng (*Abstract Syntax Tree – AST*). AST biểu diễn quan hệ lồng nhau: khai báo lớp chứa phương thức; phương thức chứa lệnh `if`; điều kiện của `if` có thể là biểu thức so sánh; một lời gọi có tên phương thức và danh sách đối số.

Với đoạn mã:

```java
if (user != null) {
    audit(user.getName());
}
```

có thể hình dung phần AST rút gọn như sau:

```text
IfStatement
├── condition: BinaryExpression (!=)
│   ├── Name(user)
│   └── NullLiteral
└── then: Block
    └── ExpressionStatement
        └── MethodInvocation audit(...)
            └── MethodInvocation user.getName()
```

Đây là mô tả để học cấu trúc; tên node thực tế tùy parser. AST giúp viết quy tắc như “phát hiện `catch` có khối rỗng” vì biết `catch` nào gắn với `try`, và nội dung khối có bao nhiêu lệnh:

```java
try {
    service.send();
} catch (Exception e) {
    // bỏ qua mọi lỗi
}
```

Một rule AST phát hiện khối rỗng ngay cả khi khoảng trắng và dòng comment thay đổi. Nhưng **không phải `catch` rỗng nào cũng chắc chắn là lỗi**: đôi khi đó là chính sách có chủ đích, cần kiểm tra bối cảnh và đưa ra ghi chú/biện minh hợp lý. AST chỉ cung cấp cấu trúc, không tự xác nhận ý định của người viết.

AST cũng có thể phát hiện biểu thức `a == b`, nhưng nếu muốn cảnh báo riêng trường hợp so sánh nội dung `String`, quy tắc cần **thông tin kiểu** (mức ngữ nghĩa), chứ không thể chỉ dựa vào toán tử.

**Khi dùng:** quy tắc cấu trúc mã, code style có nhận thức về ngữ pháp, *code smell* có mẫu AST rõ ràng, hoặc làm nền cho các phân tích sâu hơn.

## 5. Kiểm tra ngữ nghĩa: hiểu tên, kiểu và hành vi có thể xảy ra

Phân tích ngữ nghĩa có nhiều độ sâu. Không nhất thiết phải có toàn bộ các bước dưới đây mới gọi là “ngữ nghĩa”:

1. **Phân giải ký hiệu (name/symbol resolution):** tên `db.executeQuery(...)` trỏ đến khai báo nào; hai biến cùng tên ở hai phạm vi là hai ký hiệu khác nhau.
2. **Phân giải kiểu và quan hệ API:** biểu thức có kiểu `String`, `int`, `Connection` hay một lớp con? Lời gọi nạp chồng (*overload*) thực sự gọi phương thức nào?
3. **Luồng điều khiển (Control Flow Graph – CFG):** từ một lệnh có thể đi sang nhánh `if`, vòng lặp, `return`, `throw`, `catch`, `finally` nào?
4. **Luồng dữ liệu (data flow):** giá trị được định nghĩa ở đâu, có thể là `null` không, tài nguyên đã đóng chưa, dữ liệu có nguồn gốc không tin cậy có đi đến một thao tác nhạy cảm không?
5. **Diễn giải trừu tượng (abstract interpretation):** thay vì chạy với mọi dữ liệu cụ thể, theo dõi một trạng thái xấp xỉ, ví dụ `NULL`, `NON_NULL`, `MAYBE_NULL`; hợp nhất trạng thái tại các điểm nối nhánh để phân tích kết thúc trong thời gian hữu hạn.

### 5.1. Ví dụ kiểu: cùng cú pháp, ý nghĩa khác

```java
int retries = 3;
boolean sameCount = (retries == 3);      // so sánh giá trị số nguyên

String name = request.getParameter("name");
boolean isAdmin = (name == "admin");    // so sánh tham chiếu String
```

Ở dòng cuối, mục đích thường là so sánh *nội dung*. Có thể sửa thành `"admin".equals(name)` để tránh `NullPointerException` khi `name == null`. Một rule chỉ nhìn AST thấy hai toán tử `==` giống nhau; rule có type resolution mới phân biệt `int` và `String`. Đôi khi so sánh tham chiếu `String` là cố ý, nên cảnh báo cần được đọc theo ngữ cảnh.

### 5.2. Ví dụ CFG và nullness: kiểm tra theo đường đi

```java
static int length(String input) {
    if (input == null) {
        System.out.println("missing input");
    }
    return input.length(); // nhánh input == null vẫn tới được đây
}
```

Sơ đồ đường chạy rút gọn:

```mermaid
flowchart TD
    A["input == null ?"] -->|Có| B["In thông báo"]
    A -->|Không| C["Bỏ qua nhánh if"]
    B --> D["input.length()"]
    C --> D
```

Một kiểm tra chỉ dựa vào sự có mặt của `if (input == null)` có thể nhầm rằng biến đã được bảo vệ. CFG cho thấy cả nhánh `null` vẫn đến phép truy cập `input.length()`. Nếu thay lệnh in bằng `return 0;`, nhánh `null` kết thúc sớm và phép truy cập ở dưới an toàn hơn theo bằng chứng của phương thức này.

Để suy luận, bộ phân tích có thể mang thông tin trừu tượng `input ∈ {NULL, NON_NULL}` trên từng nhánh. Khi gặp lệnh gán, lời gọi, hoặc điểm hợp nhất, nó cập nhật thông tin dựa trên quy tắc. Đây là ý tưởng của **diễn giải trừu tượng**; mức chi tiết tùy công cụ, không có nghĩa bộ phân tích đã thử mọi đầu vào thực tế.

### 5.3. Ví dụ bảo mật: từ nguồn dữ liệu đến nơi sử dụng nguy hiểm

```java
import java.sql.*;

class AccountLookup {
    void unsafe(Connection db, String email) throws SQLException {
        String sql = "SELECT id FROM account WHERE email = '" + email + "'";
        try (Statement stmt = db.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }

    void safer(Connection db, String email) throws SQLException {
        String sql = "SELECT id FROM account WHERE email = ?";
        try (PreparedStatement stmt = db.prepareStatement(sql)) {
            stmt.setString(1, email);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
```

Trong `unsafe`, nếu `email` đến từ HTTP request hoặc một nguồn không tin cậy, giá trị được nối thành câu SQL và chuyển đến `Statement.executeQuery`: đây là **luồng dữ liệu có nguy cơ SQL injection**. Một phân tích *taint* theo dõi **source** (nguồn chưa tin cậy) → **propagation** (phép nối chuỗi) → **sink** (điểm thực thi SQL). Chỉ nhìn tên biến `sql` hoặc tìm chuỗi `executeQuery` là chưa đủ để chứng minh đường đi đó.

Ở `safer`, câu lệnh sử dụng tham số `?` và `PreparedStatement.setString`, nên giá trị email được truyền như **dữ liệu**, không trở thành một phần cú pháp SQL. Cần lưu ý: việc một phương thức có tên `safer` không làm nó an toàn; chính cơ chế tham số hóa mới là lý do.

Phân tích taint xuyên phương thức có thể khó khi dữ liệu đi qua wrapper, callback, reflection, framework hoặc thư viện không có mô hình. Vì vậy cảnh báo bảo mật vẫn cần đọc **đường đi chứng cứ** và xem công cụ đã biết những nguồn, sink, thao tác trung gian nào.

## 6. Phân tích mã nguồn và phân tích bytecode khác nhau thế nào?

Với Java, có hai điểm vào thường gặp:

- **Mã nguồn `.java`:** parser xây AST; thuận lợi để báo vị trí câu lệnh, biểu thức, comment, quy ước định dạng và đưa ra quick fix. Để phân giải kiểu chính xác, công cụ thường cần đúng JDK, classpath và các mã nguồn/phần phụ thuộc liên quan.
- **Bytecode `.class`/`.jar`:** bộ phân tích đọc lệnh JVM, các nhánh nhảy, thao tác stack, lời gọi và kiểu đã được biên dịch; thuận lợi khi kiểm tra artifact đã build và thư viện không có source. Thông tin như comment, cách viết gốc, một số tên biến cục bộ và cú pháp nguồn không còn hoặc phụ thuộc debug metadata; generic có thể chịu *type erasure*.

Bytecode **vẫn có cú pháp lệnh và cấu trúc luồng điều khiển**, và công cụ vẫn có thể phân tích ngữ nghĩa trên bytecode. Không nên đồng nhất “source = cú pháp” và “bytecode = ngữ nghĩa”. Chẳng hạn, kiểm tra nguy cơ `null` có thể làm trên AST có thông tin kiểu hoặc trên lệnh bytecode với CFG; ngược lại quy tắc dấu cách cuối dòng chỉ có ý nghĩa trên tệp nguồn.

Ví dụ về hệ sinh thái Java (phân loại theo đặc điểm nổi bật, **không phải ranh giới tuyệt đối**):

| Công cụ | Nơi tập trung thường gặp | Ví dụ việc phù hợp |
|---|---|---|
| **Checkstyle** | Quy ước/style từ source, token và AST | Đặt tên, bố cục, dấu ngoặc, import |
| **PMD** | Quy tắc trên source/AST, một số phân tích dữ liệu tùy rule | Khối `catch` rỗng, code smell, mẫu lỗi |
| **Error Prone** | Tham gia biên dịch Java, dùng AST cùng kiểu/ký hiệu | Mẫu lỗi Java cần ngữ cảnh kiểu |
| **SpotBugs** | Bytecode và các mẫu luồng dữ liệu | Khả năng lỗi ở mã đã biên dịch |

Danh sách giúp định hướng chọn công cụ; một rule cụ thể mới quyết định nó cần mức phân tích nào. Tính năng và tập quy tắc có thể khác nhau theo phiên bản và cấu hình.

## 7. Đọc và đánh giá một cảnh báo cho đúng

Xét cảnh báo giả định:

```text
AccountLookup.java:6
SQL_INJECTION_RISK: Untrusted value 'email' reaches Statement.executeQuery
```

Hãy xác minh theo thứ tự:

1. **Quy tắc đang khẳng định điều gì?** Ở đây là luồng dữ liệu không tin cậy đến điểm thực thi truy vấn, không đơn thuần “có chữ SQL”.
2. **Bằng chứng nằm ở đâu?** Kiểm tra vị trí nguồn đầu vào, các bước truyền giá trị và lời gọi sink; xét đường chạy có khả thi không.
3. **Bối cảnh phân tích đầy đủ chưa?** Classpath, thư viện, wrapper, annotation hoặc mã sinh tự động thiếu có thể khiến bộ phân tích suy luận không đủ.
4. **Mã có biện pháp bảo vệ thật không?** Với SQL, tham số hóa truy vấn có cơ sở hơn là đổi tên biến, xóa chuỗi cảnh báo hoặc chỉ escape thủ công không đúng ngữ cảnh.
5. **Kết luận và hành động:** lỗi thực (*true positive*) thì sửa nguyên nhân; báo sai (*false positive*) thì xác minh và ghi rõ lý do khi suppression; lỗi bị bỏ qua (*false negative*) thì xem giới hạn/quy tắc/cấu hình.

Một quy tắc rất đơn giản có thể ít tốn thời gian nhưng báo sai nhiều vì thiếu ngữ cảnh. Một phân tích sâu có thể tăng độ chính xác đối với một nhóm lỗi nhưng cũng có thể báo sai khi phải xấp xỉ nhánh chạy hoặc giả định hành vi của thư viện. **Không có bảo đảm “mức càng sâu thì luôn đúng”.** Khi đọc cảnh báo, hãy xét cả dữ liệu đầu vào, đường đi chứng cứ và giới hạn của rule.

## 8. Chọn mức kiểm tra theo mục tiêu và tích hợp vào quy trình

| Nhu cầu | Mức khởi đầu hợp lý | Điều kiện để nâng cấp |
|---|---|---|
| Cấm dấu cách cuối dòng | Văn bản | Hầu như không cần AST |
| Nhận diện token bị hạn chế trong mã, bỏ qua comment | Token | Cần AST nếu muốn giới hạn trong một loại câu lệnh |
| Cảnh báo `catch` rỗng | Cú pháp/AST | Cần phân tích rộng hơn nếu muốn xét hành vi xử lý lỗi |
| Phân biệt `String == String` với `int == int` | AST + kiểu | Cần type resolution của biểu thức |
| Cảnh báo dereference có thể `null` | Ngữ nghĩa + CFG/luồng dữ liệu | Cần xét nhánh, gán lại và đường chạy khả thi |
| Tìm dữ liệu HTTP đi vào JDBC | Ngữ nghĩa + taint xuyên hàm khi cần | Cần mô hình source, propagation, sink và phụ thuộc |

Trong một dự án Java thực tế, có thể bố trí các lớp kiểm tra như sau:

1. **IDE:** quy tắc nhanh về văn bản, token, AST và các phân tích kiểu có sẵn để nhận phản hồi khi sửa mã.
2. **Build:** chạy các quy tắc yêu cầu biên dịch, classpath hoặc bytecode; quản lý cấu hình quy tắc trong repository để tái lập kết quả.
3. **CI:** chạy lại cùng cấu hình, công bố cảnh báo theo tệp/dòng/rule, ưu tiên lỗi mới và vấn đề nghiêm trọng; quản lý ngoại lệ có lý do, tránh bật tắt rule theo cảm tính.
4. **Triage:** với cảnh báo có thể tác động bảo mật hoặc chất lượng, đọc đường chứng cứ và tái kiểm tra sau khi sửa; với kết quả không chắc chắn, xác nhận bằng review hoặc kiểm thử phù hợp.

Việc thêm nhiều công cụ có ích khi chúng **bổ sung mức quan sát và loại lỗi**, nhưng cũng cần kiểm soát cảnh báo trùng lặp, thời gian chạy và số lượng false positive khiến nhóm bỏ qua tín hiệu quan trọng.

## 9. Tự kiểm tra khả năng phân loại

Xác định mức tối thiểu hợp lý cho từng quy tắc, rồi đối chiếu phần giải thích:

| Tình huống | Mức phù hợp | Vì sao? |
|---|---|---|
| A. Tìm dòng chứa `TODO:` trong comment | Văn bản (hoặc token nếu cần phân biệt comment) | Mục tiêu là chuỗi ký tự; yêu cầu chỉ comment thì cần nhận diện vùng comment. |
| B. Phát hiện `catch (Exception e) {}` dù xuống dòng khác nhau | AST | Cần biết node `catch` và khối thân rỗng. |
| C. Cảnh báo `a == b` khi cả hai toán hạng là `String` | AST + ngữ nghĩa kiểu | Cần kiểu của `a`, `b`, không chỉ toán tử. |
| D. Chứng minh nhánh `input == null` vẫn đến `input.length()` | CFG + phân tích luồng dữ liệu | Cần theo dõi đường chạy và trạng thái nullness. |
| E. Cảnh báo SQL injection khi input đi qua hai hàm helper rồi đến JDBC | Taint analysis liên thủ tục | Cần nối nguồn dữ liệu, bước truyền qua lời gọi và sink. |

**Ghi nhớ:** văn bản nhận diện *chữ viết*; token nhận diện *đơn vị từ vựng*; AST nhận diện *cấu trúc chương trình*; ngữ nghĩa suy luận về *tên, kiểu và hành vi có thể xảy ra*. Khi gặp một cảnh báo Java, câu hỏi đầu tiên nên là: **công cụ đã quan sát được thông tin nào để đưa ra kết luận này?**
