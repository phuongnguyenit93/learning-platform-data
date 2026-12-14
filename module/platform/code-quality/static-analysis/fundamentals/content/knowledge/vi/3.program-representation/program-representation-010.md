# Thông tin được giữ hoặc mất khi chuyển giữa các biểu diễn

Phân tích tĩnh không suy luận trực tiếp từ toàn bộ văn bản Java như người đọc mã. Công cụ chuyển chương trình qua nhiều **biểu diễn**: văn bản nguồn, token, cây cú pháp, cấu trúc đã phân giải tên/kiểu, đồ thị luồng điều khiển, biểu diễn trung gian, bytecode và trạng thái trừu tượng. Mỗi biểu diễn làm nổi bật một loại thông tin để phục vụ nhiệm vụ nhất định. Trong quá trình chuyển đổi, có thông tin **được giữ**, có thông tin **bị lược bỏ**, và có thông tin **mới được suy ra hoặc bổ sung**.

Bài học thuộc chương **Biểu diễn chương trình** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Hiểu sự thay đổi thông tin ở từng bước giúp giải thích vì sao công cụ phân tích mã nguồn và bytecode có khả năng khác nhau, tại sao một cảnh báo có thể thiếu đường đi hoặc vị trí chính xác, và vì sao một mô hình đơn giản hóa có thể gây **false positive** hoặc bỏ sót lỗi. Đây cũng là nền tảng để học sâu hơn về CFG, luồng dữ liệu, diễn giải trừu tượng và tích hợp công cụ Java vào IDE, build, CI.

## 1. Phân biệt ba loại thay đổi thông tin

Khi chuyển từ biểu diễn A sang B, hãy hỏi ba câu:

1. **Giữ lại gì?** Những đặc tính, quan hệ hoặc metadata nào còn quan sát được trong B?
2. **Lược bỏ hoặc gộp gì?** Những khác biệt tồn tại trong A nhưng không thể phân biệt chỉ từ B là gì?
3. **Bổ sung hoặc tính ra gì?** B có thêm thông tin nào nhờ phân giải tên, kiểu, mô hình điều khiển hoặc phân tích dữ liệu?

Ví dụ, hai dòng sau có thể mang cùng ý nghĩa tính toán nhưng khác văn bản:

~~~java
int amount = 16;     // cách viết thập phân
~~~

Hoặc, ở cùng vị trí trong một phiên bản mã khác:

~~~java
int amount = 0x10;   // cách viết thập lục phân
~~~

Nếu chỉ giữ **giá trị số nguyên 16**, biểu diễn mới không còn phân biệt được hai cách viết. Nếu token hoặc AST vẫn lưu **lexeme gốc** và vị trí, công cụ định dạng hoặc linter vẫn có thể phân biệt. Việc mất cách viết **không tự động** đồng nghĩa mất ý nghĩa thực thi; nó có thể lại rất quan trọng với luật phong cách mã, sửa tự động hoặc truy vết nguồn.

> **Quy tắc quan trọng:** Không có danh sách thông tin bị mất áp dụng tuyệt đối cho mọi công cụ. AST, IR và bytecode là các họ biểu diễn; từng triển khai có thể giữ thêm comment, vị trí nguồn, tên cục bộ, annotation, metadata hoặc bảng ánh xạ riêng.

## 2. Bản đồ các biểu diễn của một chương trình Java

~~~mermaid
flowchart TD
    S["Mã nguồn .java: ký tự, comment, bố cục"] --> L["Token / CST / AST"]
    L --> T["AST đã phân giải tên và kiểu"]
    T --> R["IR / CFG / SSA"]
    R --> A["Trạng thái trừu tượng: nullness, taint, khoảng giá trị"]
    A --> F["Finding: luật, vị trí, bằng chứng, mức độ"]
    S --> C["Biên dịch Java"]
    C --> B["Bytecode .class: lệnh, kiểu, thuộc tính"]
    B --> J["Bộ đọc bytecode và IR"]
    J --> R
~~~

Đây là **sơ đồ khái niệm**, không phải pipeline bắt buộc theo đúng thứ tự cho mọi sản phẩm. Một số công cụ kiểm tra trực tiếp token/AST; một số đọc bytecode; số khác kết hợp nhiều nguồn. CFG và SSA có thể là các cấu trúc khác nhau cùng được dựng từ IR, không nhất thiết mỗi chương trình đều đi qua đầy đủ mọi nút của sơ đồ.

| Biểu diễn | Điều nó làm dễ quan sát | Điều có thể khó quan sát nếu không có metadata bổ sung |
| --- | --- | --- |
| **Văn bản nguồn** | Chính xác ký tự, comment, khoảng trắng, cách xuống dòng, tên viết trong mã | Đường đi thực thi, kiểu đã phân giải, luồng giá trị liên hàm |
| **Token** | Ranh giới từ khóa, định danh, literal, toán tử, dấu phân tách | Cây cú pháp, tham chiếu tên đến khai báo, giá trị biến qua nhánh |
| **CST/AST** | Cấu trúc biểu thức, câu lệnh, toán tử, quan hệ cha–con | Một số chi tiết định dạng, comment hoặc dấu ngoặc dư nếu AST không giữ |
| **AST có ngữ nghĩa / IR** | Khai báo được tham chiếu, kiểu, phép toán đã chuẩn hóa | Một số cú pháp gốc và đường ánh xạ ngược về đoạn mã |
| **CFG / SSA** | Khối, cạnh rẽ nhánh, luồng định nghĩa–sử dụng biến | Bố cục mã, dạng viết vòng lặp, tên biến nguồn trong một số triển khai |
| **Bytecode Java** | Lệnh JVM, lời gọi, kiểu ở mức JVM, luồng thực thi đã biên dịch | Comment, khoảng trắng, một số tên cục bộ và thông tin kiểu nguồn |
| **Trạng thái trừu tượng** | Các tính chất cần cho luật: có thể null, tainted, khoảng giá trị | Giá trị cụ thể hoặc tương quan mà miền trừu tượng không biểu diễn |
| **Finding / báo cáo** | Luật nào phát hiện điều gì, vị trí và bằng chứng được chọn | Toàn bộ đường suy luận nội bộ và mọi trạng thái có thể có |

**CST** (*concrete syntax tree*) thường bảo toàn nhiều chi tiết cú pháp hơn **AST** (*abstract syntax tree*), nhưng cách dùng hai thuật ngữ này phụ thuộc thư viện. **IR** (*intermediate representation*) là tên chung cho biểu diễn trung gian phục vụ phân tích hoặc biến đổi mã.

## 3. Ví dụ xuyên suốt: một phương thức, nhiều cách nhìn

Xét mã Java sau:

~~~java
class Names {
    // Dùng tên mặc định nếu người gọi không truyền tên.
    static String normalize(String raw) {
        String name = raw;
        if (name == null) {
            name = "guest";
        }
        return name.trim();
    }
}
~~~

**Hành vi mong muốn:** nếu `raw` là `null`, `name` trở thành `"guest"`; nếu không, `name` giữ giá trị đầu vào. Sau câu `if`, `name` khác `null` trên mọi đường thực thi bình thường và có thể gọi `trim()`.

### 3.1. Từ nguồn sang token: phân biệt chữ viết, chưa hiểu hành vi

Dòng:

~~~java
if (name == null) {
~~~

có thể được lexer tách thành:

~~~text
KEYWORD(if)  (  IDENTIFIER(name)  OPERATOR(==)
NULL_LITERAL(null)  )  {
~~~

Thông tin **giữ lại** gồm thứ tự các token và văn bản `name`, `==`, `null` nếu đối tượng token có lưu lexeme. Thông tin **có thể bị lược bỏ** là khoảng trắng và comment. Một lexer phục vụ IDE có thể giữ chúng dưới dạng *trivia*, token ẩn hoặc dữ liệu nguồn đi kèm.

Dãy token không đủ để biết `name` tham chiếu biến cục bộ nào hoặc nhánh `if` có bảo đảm không còn `null` trước `trim()` hay không.

### 3.2. Từ token sang AST: giữ cấu trúc, lược chi tiết bề mặt

Một AST giản lược cho phần thân phương thức:

~~~text
Method normalize(raw: String): String
├─ VariableDeclaration(name: String, initializer: raw)
├─ IfStatement
│  ├─ Condition: Equal(name, null)
│  └─ Then: Assign(name, "guest")
└─ Return
   └─ Call(receiver: name, method: trim, arguments: [])
~~~

AST làm rõ `name == null` là một **biểu thức so sánh**, còn `name.trim()` là một **lời gọi phương thức**. Nếu một AST chỉ giữ các nút trên, comment mô tả ý định, số khoảng trắng và cách xuống dòng không còn ở cây. Những chi tiết ấy vẫn có thể được lưu ở bảng token hoặc tệp nguồn song song.

**Thông tin mới:** parser đã kết hợp các token thành câu lệnh và biểu thức theo ngữ pháp Java. Tuy nhiên, riêng cây cú pháp chưa nhất thiết chứng minh tên `trim` là phương thức nào; điều đó cần phân giải kiểu và thành phần chương trình.

### 3.3. Sau phân giải tên và kiểu: thêm liên kết ngữ nghĩa

Khi có classpath và thông tin kiểu thích hợp, công cụ có thể xác định:

- `raw` là tham số `java.lang.String`; `name` là biến cục bộ kiểu `String`.
- Hai lần ghi và những lần đọc `name` đều trỏ đến **cùng một khai báo biến cục bộ**.
- `name.trim()` gọi `String.trim()`; receiver là biến `name`.
- Nhánh `name == null` kiểm tra trạng thái null của đúng biến sẽ được dùng ở câu `return`.

Thông tin này **được bổ sung** so với dãy token/AST thuần cú pháp. Nếu thiếu thư viện, kiểu, phiên bản Java hoặc mô hình của framework, độ chính xác phân giải tên/kiểu có thể giảm; điều đó tác động trực tiếp đến các luật phân tích.

### 3.4. Từ cấu trúc sang CFG: đổi cách nhìn từ khối lệnh sang đường đi

~~~mermaid
flowchart TD
    A["name = raw"] --> B{"name == null?"}
    B -->|Đúng| C["name = \"guest\""]
    B -->|Sai| D["Giữ name"]
    C --> E["Nối nhánh"]
    D --> E
    E --> F["return name.trim()"]
~~~

Đồ thị luồng điều khiển (**CFG**) giữ những đường thực thi có thể đi qua các khối. Trong ví dụ này, hai cạnh từ điều kiện đều tới `trim()`, nhưng nhánh đúng có phép gán `"guest"`.

CFG không nhất thiết giữ nguyên hình thức `if`, dấu ngoặc hoặc comment. Một phép biến đổi hợp lệ có thể cho ra CFG tương đương từ hai cách viết nguồn khác nhau; nếu không giữ ánh xạ về AST/nguồn, chỉ nhìn CFG khó khôi phục đúng văn bản đã viết.

CFG **chưa tự kết luận** receiver của `trim()` khác `null`: muốn có kết luận đó, phân tích phải kết hợp đường đi với thông tin giá trị.

### 3.5. Biểu diễn SSA: làm rõ giá trị được định nghĩa và sử dụng

Trong **Static Single Assignment** (SSA), mỗi tên biến phiên bản hóa được gán một lần. Một cách viết *minh họa* cho ví dụ:

~~~text
name_0 = raw
if (name_0 == null) goto THEN else ELSE

THEN:
    name_1 = "guest"
    goto JOIN

ELSE:
    goto JOIN

JOIN:
    name_2 = phi(name_1 từ THEN, name_0 từ ELSE)
    result_0 = call String.trim(receiver = name_2)
    return result_0
~~~

`phi` là phép chọn giá trị ứng với **cạnh điều khiển đã được đi qua**, không phải lời gọi hàm Java hay một câu lệnh JVM tương ứng trong mã nguồn. SSA làm rõ nguồn gốc của `name_2` sau nhánh và giúp nhiều thuật toán luồng dữ liệu hoạt động dễ hơn.

**Được giữ:** quan hệ giữa phiên bản giá trị, nhánh và lời gọi. **Được thay đổi:** một biến nguồn `name` trở thành nhiều tên phiên bản; cấu trúc cú pháp nguồn không còn nguyên dạng. Tên `name_0`, `name_1`, `name_2` là ký hiệu giả định, không phải tên nhất thiết xuất hiện trong công cụ thực tế.

### 3.6. Từ CFG/SSA sang trạng thái trừu tượng: chỉ giữ điều luật cần

Một bộ phân tích nullness có thể dùng miền:

- `NULL`: chắc chắn null.
- `NON_NULL`: chắc chắn khác null.
- `MAYBE_NULL`: có thể null hoặc khác null.

Xét diễn biến của `name`:

| Vị trí | Thông tin nullness có thể suy ra |
| --- | --- |
| Sau `name = raw` | `MAYBE_NULL` nếu chưa có hợp đồng non-null cho `raw` |
| Vào nhánh `name == null` đúng | `NULL` |
| Sau `name = "guest"` ở nhánh đúng | `NON_NULL` |
| Vào nhánh sai | `NON_NULL` do điều kiện sai |
| Tại điểm nối nhánh | `NON_NULL` vì cả hai đường vào đều khác null |
| Lúc gọi `name.trim()` | `NON_NULL`, không có nguy cơ dereference null theo giả định này |

Bộ phân tích không cần biết chuỗi đầu vào chính xác là `"Alice"` hay `"Bob"` để chứng minh điều kiện cuối. Đây là ưu điểm của **trừu tượng hóa**: nhiều giá trị cụ thể được đại diện bởi một trạng thái đáp ứng mục tiêu kiểm tra. Ngược lại, nếu cần kiểm tra một mẫu nội dung cụ thể, chỉ giữ nullness là không đủ.

## 4. Biên dịch sang bytecode: giữ ý nghĩa thực thi, thay đổi dạng biểu diễn

Với đường phân tích từ bytecode, `javac` (hoặc trình biên dịch Java khác) chuyển mã nguồn sang file `.class`. Máy ảo JVM thực thi **lệnh bytecode**, không thực thi trực tiếp câu lệnh nguồn. Một đoạn lệnh tương đương ở mức khái niệm có thể có dạng:

~~~text
aload_0               ; nạp raw, giả sử đây là phương thức static
astore_1              ; lưu vào slot cục bộ name
aload_1
ifnonnull L_join      ; nếu name khác null thì qua nhánh gán
ldc "guest"
astore_1
L_join:
aload_1
invokevirtual java/lang/String.trim:()Ljava/lang/String;
areturn
~~~

Đây là **minh họa ở mức lệnh**, không cam kết thứ tự, offset hoặc cách đặt nhãn của một phiên bản compiler cụ thể. Các nhánh và slot cục bộ có thể được trình biên dịch tổ chức khác đi nhưng vẫn giữ hành vi tương đương.

### Thông tin thường được giữ trong `.class`

- Tên lớp, tên phương thức, descriptor của phương thức và kiểu cần cho việc liên kết, kiểm tra bytecode và thực thi.
- Constant pool, lời gọi phương thức, nhãn/offset nhảy, bảng ngoại lệ, chỉ dẫn liên quan đến thực thi.
- Một số metadata như annotation, signature generic, tên tham số hoặc thông tin debug **nếu thuộc tính tương ứng được sinh và giữ lại**.

### Thông tin thường bị lược bỏ hoặc biến đổi

- Comment và phần lớn bố cục văn bản nguồn.
- Ranh giới trực tiếp giữa các cấu trúc cú pháp bậc cao và lệnh JVM: ví dụ `if`, `for`, `switch`, lambda hoặc xử lý tài nguyên có thể được hạ xuống các dạng lệnh, phương thức tổng hợp và nhánh điều khiển.
- Một số tên biến cục bộ và vị trí dòng nếu không có thuộc tính debug thích hợp; slot như `1` không tự cho biết biến nguồn tên `name`.
- Thông tin generic ở mức kiểu thực thi do **type erasure**. Chẳng hạn, tham số `List<String>` dùng descriptor đã xóa kiểu phần tử; thuộc tính `Signature` có thể lưu thông tin generic cho công cụ đọc, nhưng không nên mặc định mọi `.class` đều chứa đủ.
- Chi tiết không liên quan đến thực thi: cách viết literal (`16` và `0x10`), dấu ngoặc dư, cách thụt dòng.

Một tệp `.class` có thể chứa `LineNumberTable`, `LocalVariableTable`, `LocalVariableTypeTable`, `Signature` và các thuộc tính khác. **Khả năng có mặt của chúng phụ thuộc compiler, cờ build và quá trình xử lý artifact**, nên không được kết luận rằng "bytecode luôn có đầy đủ vị trí và tên nguồn" hoặc "bytecode không bao giờ có metadata nguồn".

Lưu ý: phát biểu "biên dịch giữ hành vi" có điều kiện là mã nguồn hợp lệ, compiler tuân theo quy tắc ngôn ngữ và xét hành vi quan sát được theo đặc tả. Việc hạ cấp cú pháp, chèn kiểm tra và tối ưu hóa có thể khiến lệnh bytecode khác hẳn cấu trúc nguồn; các khác biệt như thông tin debug không được coi là hành vi nghiệp vụ chính.

### Cơ chế đảo ngược: vì sao decompile không lấy lại đúng nguồn?

Decompiler có thể suy ra cấu trúc Java tương đương từ bytecode, nhưng không có đủ bằng chứng để tái tạo chính xác comment, whitespace, tên biến cục bộ bị xóa hoặc cách viết literal. Một chương trình có thể có **nhiều cách viết nguồn** cho cùng cấu trúc bytecode. Kết quả decompile là *nguồn được tái dựng*, không phải bản sao có thể kiểm chứng của văn bản gốc.

## 5. Mất thông tin cú pháp khác với mất thông tin ngữ nghĩa

Không phải mọi kiểu "mất" đều giống nhau:

| Loại thông tin | Ví dụ | Ảnh hưởng thực tế |
| --- | --- | --- |
| **Bề mặt** | Khoảng trắng, comment, dấu ngoặc dư | Có thể không ảnh hưởng thực thi nhưng ảnh hưởng format, quick fix, giải thích ý định |
| **Cú pháp nguồn** | `for` được hạ thành nhảy có điều kiện | Khó khôi phục dạng vòng lặp nguồn khi báo lỗi |
| **Liên kết tên** | Tên `name` trở thành slot cục bộ | Cần metadata hoặc ánh xạ để hiện tên dễ hiểu |
| **Kiểu cấp cao** | Generic bị xóa trong descriptor JVM | Luật cần biết `List<String>` có thể thiếu dữ liệu nếu không có `Signature` hoặc nguồn |
| **Đường đi** | Gộp nhiều nhánh khi tóm tắt CFG | Có thể không chứng minh được điều kiện chỉ đúng trên một nhánh |
| **Quan hệ giá trị** | Chỉ theo dõi nullness, bỏ quan hệ giữa biến `flag` và `input` | Có thể sinh cảnh báo quá thận trọng |
| **Nguồn gốc dữ liệu** | Chỉ giữ "tainted" mà không lưu đường propagation | Có thể cảnh báo đúng nhưng khó giải thích source → sink |
| **Vị trí nguồn** | Chỉ còn offset bytecode | Cảnh báo có thể không chỉ chính xác cột/dòng Java nếu không có bản đồ phù hợp |

Một pipeline được thiết kế tốt thường **giữ thêm metadata bên cạnh biểu diễn chính**: vị trí nguồn, liên kết tới AST, thông tin loại token, bảng phiên bản SSA, provenance của biến, map từ lệnh IR về đoạn mã, v.v. Cái bị bỏ khỏi biểu diễn tính toán *có thể* vẫn được lưu ở nơi khác để phục vụ chẩn đoán.

## 6. Phân tích trừu tượng: đổi độ chi tiết lấy khả năng mở rộng

Việc chuyển từ CFG/SSA sang miền trừu tượng không giống biên dịch. Đối tượng cần giữ không nhất thiết là hành vi chi tiết của chương trình mà là **tính chất đủ dùng để trả lời một câu hỏi**.

Ví dụ, miền nullness không phân biệt hai chuỗi khác nhau:

~~~text
Concrete values: null, "guest", "Alice", "Bob", ...
                         |
                         v
Abstract nullness: NULL, NON_NULL, MAYBE_NULL
~~~

Một bộ phân tích theo miền khoảng số có thể ánh xạ `x` thành khoảng `[0, 100]` thay vì lưu tất cả giá trị từ `0` đến `100`. Một bộ phân tích **taint** có thể chỉ giữ thông tin dữ liệu đã qua nguồn không tin cậy hay chưa.

### Vì sao có false positive?

Xét ví dụ:

~~~java
static int lengthIfPresent(String input) {
    boolean present = input != null;
    if (present) {
        return input.length();
    }
    return 0;
}
~~~

Trên đường thực thi gọi `input.length()`, `input` chắc chắn khác `null` vì `present` được gán trực tiếp từ kết quả `input != null`. Tuy nhiên, một phân tích thô chỉ theo dõi độc lập:

~~~text
input   -> MAYBE_NULL
present -> TRUE_OR_FALSE
~~~

và **không lưu quan hệ** `present ⇔ (input != null)` có thể đánh dấu lời gọi `length()` là nguy cơ NPE. Phân tích tinh hơn biết quan hệ hoặc lần ngược định nghĩa của `present` sẽ loại trừ đường lỗi. Đây là ví dụ **false positive do mô hình quá thô**; không phải bằng chứng rằng chương trình có lỗi.

### Vì sao có false negative?

Một luật có thể bỏ sót lỗi khi nguồn dữ liệu, lời gọi động, reflection, alias, thư viện, ngoại lệ hoặc đường đi liên hàm nằm ngoài phạm vi được mô hình hóa; hoặc do công cụ đặt giả định không phù hợp. Việc miền trừu tượng bị thu gọn **không tự động** tạo false negative: một phân tích bảo thủ, bao phủ đúng mọi trường hợp có thể vẫn báo thừa nhưng không bỏ sót theo thuộc tính đang chứng minh. Muốn đánh giá khả năng bỏ sót, phải xem **giả định và bảo đảm** của thuật toán cùng phạm vi chương trình nó xử lý.

### Hai chiều của độ chính xác

- **Chi tiết hơn:** phân biệt nhánh, ngữ cảnh gọi, đối tượng hoặc quan hệ giữa biến; thường giảm false positive nhưng tốn bộ nhớ và thời gian hơn.
- **Gộp nhiều hơn:** giải quyết bài toán lớn nhanh hơn và bảo thủ hơn đối với một số thuộc tính; có thể tạo nhiều cảnh báo cần xác minh.

Đội phát triển cần chọn mức độ phân tích phù hợp với chi phí và rủi ro, không mặc định mô hình có nhiều trạng thái hơn luôn là lựa chọn tối ưu.

## 7. Ánh xạ nguồn và provenance: giữ được lời giải thích cho người đọc

Một công cụ phân tích chỉ hữu ích nếu người viết mã có thể đối chiếu phát hiện với đoạn nguồn phù hợp. Vì vậy việc chuyển đổi thường lưu **source location** và **provenance** (nguồn gốc thông tin):

~~~text
Lệnh nguồn: return name.trim();      (Names.java:8)
               |
               v
AST: Call(receiver = name, trim)
               |
               v
IR: invoke String.trim(name_2)
               |
               v
Finding: receiver NON_NULL / không cảnh báo NPE
~~~

Số dòng trên **chỉ để minh họa tọa độ**; ví dụ mã có thể được chèn hoặc định dạng lại khiến dòng thực tế khác.

Các phương án giữ khả năng truy vết:

1. **Khoảng vị trí**: lưu offset đầu/cuối, dòng/cột của node trong nguồn gốc; đôi khi cả source file và bản dịch vị trí sau Unicode escape.
2. **Bảng ánh xạ**: nối node AST với câu lệnh IR, khối CFG, lệnh bytecode hoặc SSA value.
3. **Dấu vết dữ liệu**: với taint analysis, lưu hoặc dựng lại đường `source → propagation → sink` và tên thành phần liên quan.
4. **Bằng chứng điều khiển**: lưu điều kiện nhánh, lời gọi, đường ném ngoại lệ hoặc predecessor hỗ trợ kết luận.
5. **Thông tin phát sinh mã**: gắn vị trí mã generated với nguồn sinh ra nếu công cụ/build cung cấp bản đồ tương ứng.

Khi một phép biến đổi gộp nhiều biểu thức nguồn vào một node IR, một dòng nguồn có thể ánh xạ tới nhiều lệnh và ngược lại. Vì thế tọa độ cảnh báo không luôn có quan hệ một-một với node. Nếu không có metadata, thông báo có thể chỉ hiển thị phương thức, file hoặc vị trí gần đúng.

## 8. Áp dụng khi đọc cảnh báo an ninh và chất lượng mã

Xét luồng dữ liệu giả định:

~~~java
String id = request.getParameter("id");  // dữ liệu đầu vào
String sql = "SELECT * FROM users WHERE id = '" + id + "'";
statement.executeQuery(sql);
~~~

- **Token/AST** nhận ra lời gọi, biến và phép nối chuỗi.
- **Phân giải kiểu/lời gọi** xác định `request.getParameter` và `executeQuery` có vai trò gì trong môi trường đang phân tích.
- **Luồng dữ liệu/taint** gắn nhãn `id` là dữ liệu chưa tin cậy (nếu quy tắc source nhận diện API tương ứng), theo dõi qua phép nối chuỗi tới `sql`, rồi tới sink.
- **Finding** nên chỉ ra đường `getParameter → id → sql → executeQuery`; phân tích phụ thuộc những model thư viện và quy tắc source–sink đang bật.

Nếu biểu diễn hoặc luật mất thông tin về nguồn gốc, công cụ có thể chỉ báo ở `executeQuery` mà thiếu đoạn trace; nếu nó không biết `getParameter` là source, có thể **bỏ sót** rủi ro. Nếu công cụ gộp mọi chuỗi thành tainted mà không phân biệt tham số hóa truy vấn, cảnh báo có thể **báo thừa**.

Biện pháp sửa thực tế là dùng truy vấn tham số hóa như `PreparedStatement` thay vì nối dữ liệu không tin cậy thành cú pháp SQL. **Sự tồn tại của token `PreparedStatement` không đủ để khẳng định an toàn**: công cụ còn cần hiểu lệnh gọi cụ thể và cách tham số được đưa vào câu truy vấn.

### Câu hỏi nên đặt ra khi kiểm tra một finding

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Công cụ đọc `.java` hay `.class`? | Ảnh hưởng đến thông tin cú pháp, generic, annotation, tên biến và vị trí nguồn có sẵn |
| Cảnh báo dựa trên mẫu AST hay phân tích luồng? | Quyết định độ mạnh của kết luận về đường thực thi |
| Có model cho framework và thư viện không? | Thiếu model dễ gây suy luận sai hoặc bỏ sót source/sink |
| Có đường đi hoặc trạng thái cụ thể không? | Giúp phân biệt nguy cơ thực tế và cảnh báo do gộp trạng thái |
| Có đủ metadata ánh xạ về nguồn không? | Giải thích vì sao cảnh báo chỉ hiển thị phương thức hoặc offset |
| Ngữ cảnh build/CI có giống IDE không? | Khác classpath, JDK, compiler flags, tập luật hay artifact có thể tạo finding khác nhau |

## 9. Thực hành: xác định cái gì đã được giữ hoặc mất

**Tình huống A.** Một AST chỉ lưu `BinaryExpression(+, 1, 2)` cho hai đoạn `1+2` và `1 + 2`. Có thể tái tạo **đúng** khoảng trắng nguồn chỉ từ cây này không?

**Trả lời:** Không. AST đang giữ phép cộng và toán hạng nhưng không giữ chi tiết khoảng trắng. Cần văn bản nguồn, token có trivia hoặc thông tin vị trí bổ sung.

**Tình huống B.** Phân tích bytecode tìm thấy `invokevirtual java/lang/String.trim`. Có biết tên biến cục bộ trong mã nguồn chắc chắn là `name` không?

**Trả lời:** Không. Lệnh JVM cho biết lời gọi và receiver trên stack; tên biến nguồn có thể chỉ còn trong debug metadata nếu được sinh, giữ và ánh xạ phù hợp.

**Tình huống C.** Hai nhánh cùng cho một biến trạng thái `NON_NULL`. Trạng thái sau điểm nhập nhánh là gì?

**Trả lời:** `NON_NULL`, nếu mọi đường đến điểm nhập nhánh đều đã được bao phủ và không có phép cập nhật khác. Một phân tích nullness phù hợp có thể chứng minh lời gọi tiếp theo không dereference `null`.

**Tình huống D.** Một công cụ nhận dạng `List<String>` trong nguồn, nhưng khi chỉ đọc descriptor của phương thức trong `.class` lại thấy `java.util.List`. Điều đó có chứng minh compiler bị lỗi không?

**Trả lời:** Không. Type erasure trong Java làm loại bỏ kiểu tham số ở descriptor mức JVM; một số thông tin generic vẫn có thể nằm trong thuộc tính `Signature`. Cần kiểm tra loại metadata đang có trước khi kết luận.

**Tình huống E.** Bộ phân tích chỉ giữ `input = MAYBE_NULL` và `present = TRUE_OR_FALSE`, dù `present` được tính từ `input != null`. Một cảnh báo ở nhánh `if (present)` có thể xuất phát từ đâu?

**Trả lời:** Mô hình đã gộp mất quan hệ giữa hai biến. Phân tích quan hệ, theo vết định nghĩa hoặc phân tích nhạy theo nhánh có thể cung cấp bằng chứng chính xác hơn.

## 10. Kết luận và nguyên tắc sử dụng

Có thể ghi nhớ ba tầng:

1. **Biểu diễn nguồn và cú pháp** trả lời *đã viết gì và viết theo cấu trúc nào*.
2. **Biểu diễn ngữ nghĩa và điều khiển/dữ liệu** trả lời *chương trình có thể làm gì, giá trị đi theo đường nào*.
3. **Biểu diễn trừu tượng và finding** trả lời *tính chất nào công cụ đủ cơ sở để kiểm tra, cảnh báo nào cần người viết mã xử lý*.

Một bước chuyển đổi tốt **không nhất thiết phải giữ mọi thông tin trong mô hình chính**. Nó cần bảo toàn các thuộc tính có liên quan tới mục tiêu và lưu những liên kết nguồn thiết yếu để chẩn đoán có thể được giải thích. Hiểu thông tin nào được giữ, mất hoặc bổ sung sẽ giúp đánh giá cảnh báo Java chính xác hơn, xác định giới hạn của công cụ và chọn cách tích hợp phù hợp vào IDE, build và CI.
