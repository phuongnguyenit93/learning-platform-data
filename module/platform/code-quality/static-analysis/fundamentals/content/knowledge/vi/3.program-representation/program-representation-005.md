# Bảng ký hiệu, phạm vi biến và phân giải tên

## 1. Vì sao trình phân tích tĩnh cần biết một cái tên trỏ đến đâu?

Hãy xét biểu thức Java `value.length()`. Để đánh giá khả năng xảy ra `NullPointerException`, công cụ phân tích tĩnh không thể chỉ dựa vào chuỗi ký tự `value`. Nó phải xác định `value` tham chiếu **đúng biến nào**, biến đó được khai báo ở đâu, có kiểu gì, thuộc phạm vi nào và trạng thái dữ liệu của nó tại thời điểm gọi `length()`.

Trong Java, hai khai báo có thể cùng tên nhưng biểu thị các thực thể khác nhau: tham số `value` của phương thức, trường `value` của đối tượng, hay biến ở một phương thức khác. Nếu gộp nhầm các thực thể ấy, bộ phân tích luồng dữ liệu có thể kết luận sai rằng một kiểm tra `null` đang bảo vệ thao tác truy cập trường.

Chủ đề **“Bảng ký hiệu, phạm vi biến và phân giải tên”** thuộc chương **Biểu diễn chương trình** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Đây là nền tảng nối mã nguồn Java với cây cú pháp trừu tượng (AST), luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi/bảo mật. Khi hiểu cơ chế này, bạn sẽ dễ đọc cảnh báo của các công cụ như PMD, Error Prone, SpotBugs hoặc nền tảng tổng hợp như SonarQube, đồng thời nhận biết khi thiếu thông tin classpath khiến kết quả kém chính xác.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Giải thích ký hiệu (symbol), khai báo (declaration), tham chiếu (reference), phạm vi (scope) và phép gắn kết tên (binding).
2. Tạo bảng ký hiệu và sơ đồ phạm vi cho một phương thức Java có tham số, trường, biến cục bộ và lời gọi nạp chồng (overloading).
3. Phân biệt **phân giải tên lúc biên dịch** với **chọn phương thức ghi đè lúc chạy**.
4. Đọc được hậu quả của việc phân giải nhầm ký hiệu đối với phân tích null, luồng dữ liệu và cảnh báo false positive/false negative.
5. Biết các thông tin nào còn ở bytecode, thông tin nào có thể biến mất, và cách xác minh cấu hình công cụ phân tích dự án.

## 2. Năm khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ Java |
| --- | --- | --- |
| **Tên (name/identifier)** | Cách viết để chỉ một thực thể trong chương trình | `count`, `user`, `process` |
| **Khai báo (declaration)** | Nơi đưa thực thể vào chương trình, kèm thông tin như kiểu và phạm vi | `int count = 0;` |
| **Ký hiệu (symbol)** | Đại diện nội bộ của trình biên dịch/công cụ cho một khai báo cụ thể | Symbol của tham số `count` trong `update` |
| **Tham chiếu (reference/use)** | Một vị trí sử dụng tên, cần tìm được ký hiệu tương ứng | `count + 1` |
| **Gắn kết/phân giải tên (name binding/resolution)** | Ánh xạ tham chiếu đến khai báo hợp lệ dựa trên phạm vi, kiểu và quy tắc Java | `count` trong `update` gắn với tham số, không phải trường cùng tên |

**Bảng ký hiệu (symbol table)** là cấu trúc dữ liệu phục vụ các ánh xạ này. Trong triển khai thực tế, nó có thể là nhiều bảng theo từng phạm vi, các ánh xạ từ tên đến symbol, hoặc một đồ thị scope/symbol chứ không nhất thiết là một bảng phẳng duy nhất.

Một bản ghi symbol thường chứa một số thông tin sau:

- **Định danh nội bộ:** một ID ổn định trong lần phân tích để phân biệt các khai báo trùng tên.
- **Tên và loại ký hiệu:** biến cục bộ, tham số, trường, phương thức, lớp, interface, kiểu tham số, package…
- **Kiểu (type):** ví dụ `String`, `int[]`, kiểu generic hoặc kiểu đã suy luận.
- **Phạm vi chủ sở hữu:** block, phương thức, lớp hay package.
- **Thuộc tính truy cập và sửa đổi:** `private`, `public`, `static`, `final`…
- **Chữ ký và vị trí:** danh sách tham số/kiểu trả về cho phương thức, vị trí khai báo để tạo cảnh báo có đường dẫn và dòng.

Tùy nhiệm vụ, công cụ còn lưu annotation, trạng thái definite assignment, liên kết sang phương thức kế thừa, bytecode descriptor hoặc thông tin hỗ trợ phân tích luồng dữ liệu.

### Tên giống nhau không có nghĩa là cùng một biến

```java
class Account {
    private String id = "FIELD";

    void show(String id) {
        System.out.println(id);      // Tham số id
        System.out.println(this.id); // Trường id của đối tượng
    }
}
```

Hai biểu thức `id` và `this.id` đều liên quan đến chuỗi ký tự `id`, nhưng **tham chiếu đến hai symbol khác nhau**. Kiểm tra hay gán giá trị cho tham số không tự động làm thay đổi trường.

## 3. Phạm vi từ vựng trong Java: tên nào nhìn thấy ở đâu?

**Phạm vi (scope)** mô tả các vùng mã nơi một khai báo có thể được dùng theo quy tắc ngôn ngữ. Java chủ yếu dùng **phạm vi từ vựng (lexical scope)**: nhìn vào cấu trúc mã và các khối lệnh có thể xác định phần lớn vùng hiệu lực của biến mà không cần chạy chương trình.

Một số quy tắc thực hành thường gặp:

| Kiểu khai báo | Phạm vi điển hình | Lưu ý |
| --- | --- | --- |
| Biến cục bộ khai báo trong block `{ ... }` | Phần block từ điểm khai báo theo quy tắc Java | Không tồn tại về mặt tên ở ngoài block đó |
| Tham số phương thức/constructor | Phần thân phương thức/constructor liên quan | Có thể che trường cùng tên |
| Biến vòng `for (int i = …)` | Các phần của câu lệnh `for` theo quy tắc Java | `i` không dùng được sau vòng `for` |
| Tham số của `catch` | Block `catch` tương ứng | Không được tham chiếu từ block `catch` khác |
| Tham số lambda | Phần thân lambda | Có quy tắc trùng tên và capture riêng |
| Trường (field) | Thành viên của lớp/đối tượng, theo quy tắc Java về truy cập và ẩn tên | Có thể truy cập qua `this.field` từ phương thức instance |
| Kiểu và phương thức | Do cấu trúc khai báo, `package`, `import`, kế thừa và khả năng truy cập quyết định | Tên phương thức còn được phân biệt bằng overload/chữ ký |

Phải phân biệt ba khía cạnh:

1. **Phạm vi từ vựng:** tên có thể được tìm thấy ở vùng mã nào?
2. **Khả năng truy cập (accessibility):** nơi gọi có được phép dùng thành viên/kiểu đó không, chẳng hạn do `private` hay module Java?
3. **Thời gian sống của dữ liệu (lifetime):** đối tượng hoặc vùng lưu trữ tồn tại trong bao lâu khi chương trình chạy?

Ba khía cạnh có liên quan nhưng **không đồng nhất**. Một trường `private` có thể tồn tại suốt vòng đời đối tượng dù không truy cập được từ một lớp khác; biến cục bộ có phạm vi trong một block dù trình biên dịch có thể tái sử dụng ô lưu trữ của nó sau đó.

### Sơ đồ phạm vi lồng nhau

```text
Scope lớp SymbolScopeDemo
  ├─ field: label : String
  ├─ method: labelOf(Object)
  ├─ method: labelOf(String)
  └─ method: inspect(String)
       └─ Scope thân inspect
            ├─ parameter: label : String
            ├─ local: result : String
            └─ Scope block lồng
                 └─ local: suffix : int
```

Khi tìm tên không được phân giải rõ bằng `this` hay tên kiểu, trình phân tích thường phải xét các khai báo hợp lệ trong phạm vi hiện tại và các phạm vi bao quanh. Đây là **mô hình tư duy** cho việc tra cứu; thuật toán Java thực tế còn áp dụng quy tắc riêng cho từng loại tên, khả năng truy cập, import, overload và kế thừa.

## 4. Ví dụ chạy được: shadowing, block scope và overload

Tạo tệp `SymbolScopeDemo.java`:

```java
public class SymbolScopeDemo {
    private String label = "field";

    static String labelOf(Object value) {
        return "Object";
    }

    static String labelOf(String value) {
        return "String";
    }

    void inspect(String label) {
        String result = labelOf(label);

        {
            int suffix = 2;
            System.out.println(
                label + ":" + this.label + ":" + suffix + ":" + result
            );
        }

        // System.out.println(suffix); // Lỗi biên dịch: ngoài phạm vi
    }

    public static void main(String[] args) {
        new SymbolScopeDemo().inspect("parameter");

        Object text = "hello";
        System.out.println(labelOf(text));
        System.out.println(labelOf((String) text));
    }
}
```

Biên dịch và chạy bằng JDK:

```bash
javac SymbolScopeDemo.java
java SymbolScopeDemo
```

Kết quả:

```text
parameter:field:2:String
Object
String
```

Hãy lần lượt giải thích từng phần:

- `label` trong `inspect` là **tham số** có kiểu `String`. Nó che (shadow) trường `label` khi viết tên ngắn `label`. Biểu thức `this.label` vẫn trỏ đến trường của đối tượng, có giá trị `"field"`.
- `result` là biến cục bộ của thân `inspect`. Nó vẫn được nhìn thấy trong block lồng.
- `suffix` chỉ nằm trong block lồng. Nếu bỏ comment dòng sử dụng `suffix` sau block, `javac` báo không tìm thấy symbol đó.
- Lời gọi `labelOf(label)` nhận đối số có **kiểu tĩnh** `String`, nên chọn overload `labelOf(String)`.
- Trong `main`, biến `text` có kiểu tĩnh `Object` dù đối tượng đang chứa là `String`. Lời gọi `labelOf(text)` chọn `labelOf(Object)`; ép kiểu `(String) text` khiến lời gọi cuối chọn `labelOf(String)`.

### Bảng ký hiệu rút gọn cho ví dụ

ID trong bảng dưới là **minh họa**, do người học đặt, không phải ID xuất ra từ `javac`:

| Symbol ID | Tên/khai báo | Loại | Kiểu hoặc chữ ký | Phạm vi |
| --- | --- | --- | --- | --- |
| S01 | `label` tại khai báo trường | Field instance | `String` | Lớp `SymbolScopeDemo` |
| S02 | `label` ở tham số `inspect` | Parameter | `String` | Phương thức `inspect` |
| S03 | `result` | Local | `String` | Block thân `inspect` |
| S04 | `suffix` | Local | `int` | Block lồng trong `inspect` |
| S05 | `labelOf(Object)` | Static method | `(Object) → String` | Lớp `SymbolScopeDemo` |
| S06 | `labelOf(String)` | Static method | `(String) → String` | Lớp `SymbolScopeDemo` |
| S07 | `text` | Local | `Object` | Block thân `main` |

Một bảng tham chiếu nhỏ:

| Tham chiếu | Symbol được chọn | Lý do |
| --- | --- | --- |
| `label` trong `labelOf(label)` | S02 | Tham số che trường cùng tên |
| `this.label` trong `inspect` | S01 | `this` chỉ rõ receiver của trường instance |
| `suffix` bên trong block | S04 | Khai báo nằm trong phạm vi |
| `suffix` sau dấu `}` của block | Không có symbol hợp lệ | Phạm vi S04 đã kết thúc |
| `labelOf(text)` trong `main` | S05 | Đối số có kiểu tĩnh `Object` |
| `labelOf((String) text)` | S06 | Đối số sau cast có kiểu tĩnh `String` |

**Điểm cốt lõi:** tên chỉ là bề mặt cú pháp; mỗi chỗ dùng cần được liên kết tới một **khai báo cụ thể** và, với phương thức, tới một lời gọi hợp lệ theo kiểu/chữ ký.

## 5. Từ AST đến bảng ký hiệu: công cụ làm gì?

Một công cụ phân tích mã nguồn Java thường phải thực hiện một chuỗi bước gần như sau; thứ tự và cấu trúc nội bộ tùy sản phẩm:

```text
Mã nguồn Java
      |
      v
Phân tích cú pháp -> AST
      |
      v
Thu thập khai báo, thiết lập các scope và symbol
      |
      v
Gắn tham chiếu tên -> symbol (có xét kiểu, import, kế thừa)
      |
      v
Kiểm tra ngữ nghĩa, suy luận/đối chiếu kiểu và overload
      |
      v
AST/IR đã được gắn symbol và type
      |
      +--> CFG + phân tích luồng dữ liệu
      +--> Quy tắc lỗi, bảo mật, chất lượng mã
```

Ví dụ AST giản lược cho `label + ":" + this.label`:

```text
BinaryExpression (+)
  ├─ BinaryExpression (+)
  │    ├─ Identifier "label"  -> S02 (parameter)
  │    └─ StringLiteral ":"
  └─ FieldAccess
       ├─ ThisExpression
       └─ Identifier "label"  -> S01 (field)
```

Sau khi gắn symbol, hai node có chữ `label` được xử lý như **hai vị trí lưu giá trị khác nhau**. Nếu chỉ dùng tìm kiếm văn bản để nhận diện biến, công cụ sẽ dễ đánh đồng chúng.

### Quy trình phân giải một tham chiếu

Khi gặp một tên, hãy tự đặt các câu hỏi theo thứ tự:

1. **Đây là vị trí cú pháp nào?** Cần tìm tên biến, tên kiểu, phương thức, trường hay nhãn? Chúng không tuân theo một quy tắc tra cứu duy nhất.
2. **Có qualifier không?** `this.label`, `account.id` và `java.util.List` cung cấp thông tin khác với tên trần `label` hoặc `List`.
3. **Những khai báo nào hiện có hiệu lực?** Xác định block/phương thức/lớp, tham số, thành viên kế thừa, package và import liên quan.
4. **Khai báo có được truy cập không?** Xét `private`, `protected`, ngữ cảnh `static`/instance và các ràng buộc kiểu/module thích hợp.
5. **Nếu là lời gọi phương thức, overload nào áp dụng?** Xét số đối số, kiểu tĩnh của đối số, chuyển đổi hợp lệ, độ cụ thể và generic/varargs nếu có.
6. **Có một kết quả hợp lệ, nhiều kết quả mơ hồ hay không có kết quả?** Trình biên dịch sẽ chấp nhận lời gọi, yêu cầu chỉ rõ hơn, hoặc báo lỗi.

Lưu ý rằng việc đặt toàn bộ symbol vào một bảng rồi lấy “khai báo gần nhất có cùng tên” **không đủ** để triển khai đúng Java. Quy tắc thực tế còn phụ thuộc từng không gian tên và quy tắc ngôn ngữ.

## 6. Những tình huống Java dễ phân giải nhầm

### 6.1. Shadowing trường khác với khai báo lại biến cục bộ

Trong `inspect(String label)`, tham số `label` che trường `label`: **hợp lệ**.

Ngược lại, khai báo một biến cục bộ cùng tên với biến cục bộ đang còn hiệu lực trong block bao ngoài như sau là **không hợp lệ trong Java**:

```java
void invalid() {
    int number = 1;
    {
        int number = 2; // Lỗi: number đã được khai báo trong phạm vi bao
    }
}
```

Một bài giải thích đơn giản rằng “block bên trong luôn được khai báo lại tên ở block bên ngoài” là **sai đối với biến cục bộ Java**. Việc được phép shadow phụ thuộc loại khai báo và quy tắc cụ thể. Đừng dùng ví dụ của JavaScript hoặc Python để suy ra quy tắc Java.

### 6.2. Biến vòng lặp và tham số lambda

```java
for (int i = 0; i < 3; i++) {
    System.out.println(i); // i hợp lệ
}
// System.out.println(i); // i không còn trong phạm vi
```

Một lambda có thể đọc biến cục bộ của phạm vi bao nếu biến ấy là **final hoặc effectively final**:

```java
int threshold = 10;
java.util.function.IntPredicate above = x -> x > threshold;
// threshold++; // Lỗi biên dịch khi lambda đang capture threshold
```

Người đọc mã cần phân biệt việc lambda dùng tham chiếu đến một biến đã được capture với việc một trường instance có thể đổi giá trị theo thời gian. Phạm vi và quy tắc capture góp phần định hình đường đi dữ liệu của công cụ phân tích.

### 6.3. Ngữ cảnh static và instance

```java
class Service {
    private String endpoint;

    static void print() {
        // System.out.println(endpoint); // Không có đối tượng this ở đây
    }

    void printInstance() {
        System.out.println(this.endpoint); // Hợp lệ
    }
}
```

Trường tồn tại trong lớp không có nghĩa mọi phương thức của lớp có thể truy cập nó bằng tên không kèm receiver. Trong phương thức `static`, muốn đọc trường instance phải có tham chiếu đến một đối tượng cụ thể.

### 6.4. Package, import và tên kiểu trùng nhau

Hai package có thể cung cấp lớp cùng tên đơn giản. Ví dụ `java.awt.List` và `java.util.List` là các kiểu khác nhau. Với cả hai import theo wildcard:

```java
import java.awt.*;
import java.util.*;

class ImportsDemo {
    // List<String> values; // Mơ hồ: List đến từ package nào?
    java.util.List<String> values; // Tên đủ điều kiện, không mơ hồ
}
```

Việc phân giải kiểu phải kết hợp khai báo trong compilation unit, các import hợp lệ, package và các quy tắc ưu tiên/tên đủ điều kiện. Ngoài ra, dependency phải nằm trên classpath hoặc module path tương ứng; thiếu dependency có thể khiến công cụ không giải được tên hoặc kiểu.

### 6.5. Overload là chọn chữ ký; override là chọn triển khai

**Overloading:** các phương thức cùng tên có danh sách tham số khác nhau. `labelOf(Object)` và `labelOf(String)` được lựa chọn chủ yếu bằng **kiểu tĩnh của biểu thức đối số lúc biên dịch**. Không được suy luận rằng vì `text` đang chứa đối tượng `String` nên overload `String` sẽ được chọn nếu kiểu khai báo của `text` là `Object`.

**Overriding:** lớp con triển khai lại một phương thức instance có thể ghi đè. Ví dụ độc lập:

```java
class Parent {
    String describe() {
        return "parent";
    }
}

class Child extends Parent {
    @Override
    String describe() {
        return "child";
    }
}

class DispatchDemo {
    public static void main(String[] args) {
        Parent obj = new Child();
        System.out.println(obj.describe()); // child
    }
}
```

Khi biên dịch `obj.describe()`, Java kiểm tra phương thức hợp lệ dựa trên **kiểu tĩnh `Parent`** và chữ ký lời gọi. Khi chạy, cơ chế dynamic dispatch của phương thức instance chọn triển khai ghi đè tương ứng với **kiểu thực tế `Child`**. Công cụ phân tích tĩnh cần mô hình hóa cả tập đích gọi khả dĩ khi lập call graph; nếu chỉ nhìn tên `describe`, nó có thể bỏ sót một nhánh thực thi.

Không phải mọi lời gọi đều dùng dynamic dispatch theo cách đó: `static`, `private`, constructor và các hình thức gọi đặc biệt có quy tắc khác. Đừng gộp “chọn overload” và “chọn triển khai override” thành một bước.

## 7. Ký hiệu đi vào CFG và phân tích luồng dữ liệu như thế nào?

Xét ví dụ sau; giả định trường có thể chưa được khởi tạo:

```java
class Session {
    private String token;

    int lengthOfField(String token) {
        if (token != null) {
            return this.token.length();
        }
        return 0;
    }
}
```

Sơ đồ giản lược:

```text
           if (token != null)
            /             \
        true              false
          |                 |
 parameter token      return 0
  là NON_NULL
          |
 this.token.length()
          |
 field token vẫn có thể NULL
```

Ở nhánh đúng, **symbol của tham số** `token` đã biết là khác `null`, nhưng **symbol của trường** `this.token` không được kiểm tra. Trường `token` mặc định là `null` nếu chưa được gán; đường đi trong ví dụ có thể gây `NullPointerException`. Một bộ phân tích gắn cả hai tên với cùng một symbol sẽ đưa ra kết luận an toàn **sai**.

Có thể mô tả môi trường phân tích trừu tượng tại đầu phương thức:

| Symbol | Trạng thái ban đầu (không có thêm thông tin) | Sau nhánh `token != null` |
| --- | --- | --- |
| Tham số `token` | `MAYBE_NULL` | `NON_NULL` |
| Trường `this.token` | `MAYBE_NULL` hoặc `NULL` nếu chứng minh chưa gán | Không đổi chỉ nhờ phép kiểm tra tham số |

Ví dụ này cũng cho thấy vì sao cần phân biệt:

- **Scope/name resolution:** biết hai biểu thức đang tham chiếu symbol nào.
- **CFG:** biết nhánh điều kiện nào dẫn đến `this.token.length()`.
- **Data-flow/abstract interpretation:** giữ và chuyển trạng thái null cho từng symbol trên các nhánh.
- **Quy tắc phát hiện lỗi:** báo khả năng dereference null tại nơi dùng trường nếu thiếu bảo đảm an toàn.

Trong các biểu diễn trung gian như SSA (*Static Single Assignment*), một biến có thể được chia thành nhiều **phiên bản giá trị** sau các phép gán, ví dụ `count_1` và `count_2`. Đó là các phiên bản dữ liệu phục vụ phân tích, **không phải hai biến Java được khai báo cùng tên**. Phân giải symbol đúng là điều kiện đầu vào để xây dựng các quan hệ dữ liệu đó.

### Liên hệ phân tích bảo mật

Nếu tham số `requestParam` được đánh dấu là nguồn dữ liệu không tin cậy, công cụ có thể truyền thuộc tính *tainted* theo các phép gán, phép nối chuỗi và lời gọi phương thức tới một *sink* như thực thi SQL. Muốn tránh nhầm dữ liệu, công cụ phải biết chính xác tham số/field nào đang được đọc, overload nào được gọi, và phương thức đích nào có thể chạy.

Ví dụ, hai overload cùng tên nhưng một overload sử dụng `PreparedStatement` còn overload kia ghép chuỗi SQL sẽ có luồng rủi ro khác nhau. Xác định nhầm overload có thể dẫn đến **false positive** (báo nhầm) hoặc **false negative** (bỏ sót). Phân giải đúng không đảm bảo toàn bộ phân tích bảo mật đúng, nhưng thiếu bước này thì phép theo dõi nguồn → truyền → đích rất dễ mất độ tin cậy.

## 8. Phân giải tên ở mã nguồn và khi chỉ còn bytecode

Các công cụ trong hệ sinh thái Java có thể phân tích ở các tầng khác nhau:

| Nguồn thông tin | Có thể quan sát | Giới hạn cần nhớ |
| --- | --- | --- |
| **Mã nguồn + AST** | Tên viết trong mã, khai báo, block, import, biểu thức, kiểu và vị trí | Phân giải đầy đủ có thể cần compiler model và dependency |
| **Bytecode `.class`** | Lệnh JVM, tham chiếu trường/phương thức có tên và descriptor, kiểu lớp, constant pool, các ô local (slot) | Tên biến cục bộ có thể không được giữ lại nếu thiếu thông tin debug |
| **Debug metadata tùy chọn** | `LocalVariableTable`, vị trí dòng ở `LineNumberTable` nếu được sinh | Có thể thiếu, bị rút gọn hoặc không phản ánh mọi cấu trúc source |
| **Dependency/classpath/module path** | Các kiểu, lớp cha, interface và phương thức ở thư viện liên quan | Thiếu/sai version làm giải kiểu và call target không đầy đủ |

Với bytecode, trình biên dịch đã chọn overload và thường ghi thông tin tham chiếu phương thức gồm **owner, tên, descriptor** vào constant pool hoặc các cấu trúc liên quan. Ví dụ khác nhau về tham số `Object` và `String` sẽ cho những descriptor khác nhau.

```text
labelOf(Object) : (Ljava/lang/Object;)Ljava/lang/String;
labelOf(String) : (Ljava/lang/String;)Ljava/lang/String;
```

Descriptor phản ánh kiểu ở cấp JVM (và đã chịu tác động của type erasure với generic). Với lời gọi phương thức instance có tính đa hình, bytecode xác định phương thức được tham chiếu và quy tắc gọi tương ứng, còn lựa chọn triển khai cuối có thể phụ thuộc đối tượng lúc chạy.

Các biến cục bộ ở bytecode được truy cập qua **slot index**, không nhất thiết qua tên nguồn như `label` hay `suffix`. Phương thức instance thường dành slot đầu cho `this`, trong khi phương thức `static` không có tham số `this` ngầm định. Các giá trị kiểu `long` và `double` chiếm hai slot. Bảng tên biến cục bộ (nếu có) giúp debug nhưng không phải điều kiện để bytecode thực thi.

Có thể quan sát trên tệp lớp đã biên dịch bằng JDK:

```bash
javac -g SymbolScopeDemo.java
javap -c -p -l SymbolScopeDemo
```

- `-c` hiển thị bytecode.
- `-p` cho phép xem thành viên private.
- `-l` hiển thị bảng dòng/biến cục bộ nếu có; `javac -g` yêu cầu sinh thông tin debug.

Nếu biên dịch thiếu metadata debug, một công cụ đọc bytecode vẫn có thể tìm lỗi từ lệnh và tham chiếu kiểu/phương thức, nhưng khả năng chỉ rõ **tên biến nguồn và vị trí dòng** sẽ bị hạn chế. Vì vậy, báo cáo bytecode đôi khi dùng mô tả “local variable in slot …” hoặc chỉ ra vị trí ít cụ thể hơn báo cáo dựa trên AST.

## 9. Tình huống thực tế làm phân giải tên thất bại hoặc thiếu chính xác

### Thiếu dependency hoặc version không khớp

Nếu công cụ cần phân giải phương thức `client.fetch()` nhưng thư viện chứa `client` vắng khỏi classpath, việc xác định kiểu trả về và thân phương thức có thể thất bại. Tùy công cụ, kết quả có thể là lỗi cấu hình, tên/kiểu chưa phân giải, cảnh báo giảm độ tin cậy hoặc một số phép phân tích bị bỏ qua. **Không tự suy diễn rằng mọi cảnh báo còn lại đều sai hoặc mọi phần không có cảnh báo đều an toàn.**

### Generated code, annotation processor và Lombok

Trong dự án có mã được sinh khi build, AST thô trước khi xử lý có thể không phản ánh đủ constructor, getter, setter hoặc phương thức do annotation processor sinh ra. Cấu hình compilation model và thứ tự chạy công cụ cần phù hợp. Một lỗi “cannot resolve symbol” trong công cụ có thể do **mô hình dự án thiếu**, không nhất thiết do mã nguồn ứng dụng không biên dịch được.

### Kế thừa, interface và đa hình

Trong lời gọi qua interface, nhiều lớp triển khai có thể tồn tại. Công cụ phân tích phải ước lượng tập phương thức đích dựa trên call graph, class hierarchy và các giả định như reflection, dependency hoặc cấu hình runtime. Thiếu một triển khai có thể bỏ sót luồng nguy hiểm; đưa quá nhiều đích có thể tạo cảnh báo cần xác minh.

### Import trùng tên, access modifier và lỗi compile

Nếu chương trình không biên dịch vì tên mơ hồ, thiếu import, sai modifier hay vi phạm `static` context, trước hết cần phân biệt **lỗi phân giải ngôn ngữ** với **cảnh báo phân tích tĩnh trên chương trình hợp lệ**. Một số công cụ hoạt động tốt nhất khi mã biên dịch được và mọi dependency được cung cấp đúng.

### Hướng xử lý tại dự án

Khi một cảnh báo có vẻ vô lý hoặc một lời gọi không được phân tích sâu, kiểm tra:

1. Tên và đường dẫn **đúng khai báo** được công cụ hiển thị; cùng tên có thể là symbol khác nhau.
2. Kiểu tĩnh của receiver/đối số, overload, interface và các lớp có thể ghi đè.
3. Classpath, module path, source level, JDK, kết quả annotation processing và artifact đã compile.
4. Công cụ đang đọc **source/AST** hay **bytecode**, có đủ debug information và các tệp class tương ứng không.
5. Rule set, version và cấu hình IDE, build, CI có tương đương nhau không.

Điều này đặc biệt quan trọng khi phân loại false positive: phải có bằng chứng **đường đi không gây lỗi theo đúng symbol/kiểu thực tế** trước khi suppress một cảnh báo.

## 10. Bài thực hành: tự lập bảng symbol và đối chiếu công cụ

**Bài A — Phân giải theo phạm vi.** Từ `SymbolScopeDemo.java` ở mục 4, vẽ ba scope: lớp, thân `inspect`, block lồng. Đối với mỗi chỗ dùng `label`, `this.label`, `suffix` và `result`, chỉ ra symbol ID trong bảng và phạm vi của nó. Bỏ comment dòng dùng `suffix` sau block, biên dịch lại và ghi nguyên nhân lỗi.

**Bài B — Dự đoán overload.** Giữ nguyên `Object text = "hello";` rồi so sánh kết quả `labelOf(text)` và `labelOf((String) text)`. Giải thích bằng **kiểu tĩnh**. Đổi phép khai báo thành `String text = "hello";` và dự đoán kết quả trước khi chạy lại.

**Bài C — Phân biệt overload/override.** Với `DispatchDemo` ở mục 6, nêu phương thức được kiểm tra từ kiểu tĩnh `Parent` và phương thức thực tế chạy từ `Child`. Giải thích vì sao cùng tên `describe` không có nghĩa ta có thể biết sẵn một triển khai duy nhất trong mọi chương trình.

**Bài D — Chẩn đoán cảnh báo null.** Xem lại `Session.lengthOfField` ở mục 7. Ghi trạng thái null của hai symbol `token` ở đầu phương thức và ở nhánh đúng. Sửa phương thức theo **một hợp đồng rõ ràng**: hoặc trả độ dài của tham số đã được kiểm tra, hoặc kiểm tra trường trước khi đọc trường. Dùng ít nhất một test hoặc lời gọi với trường chưa khởi tạo để xác minh.

**Bài E — Soi bytecode.** Biên dịch `SymbolScopeDemo.java` bằng `javac -g`, chạy `javap -c -p -l`, tìm:

- Lệnh đọc trường `this.label` (ví dụ `getfield`).
- Các lời gọi overload chứa descriptor khác nhau.
- Tên biến trong `LocalVariableTable` (nếu được sinh) và vị trí slot liên quan.

Chạy lại với cấu hình biên dịch **không sinh local variable debug information**, chẳng hạn `javac -g:none SymbolScopeDemo.java`, rồi so sánh thông tin hiển thị. Ghi rõ điều gì đã biến mất và vì sao bytecode vẫn chạy được.

### Mẫu nộp kết quả

| Thành phần | Bằng chứng tối thiểu |
| --- | --- |
| Sơ đồ scope | Đúng các block/khai báo và phạm vi nhìn thấy của `suffix` |
| Bảng symbol | Phân biệt tham số `label` với trường `label` và hai overload |
| Dự đoán kết quả | Giải thích đúng kết quả `Object`/`String` từ kiểu tĩnh |
| Cảnh báo null | Phân biệt trạng thái tham số và trường, nêu đường đi gây NPE |
| Bytecode | Chỉ ra descriptor lời gọi và giới hạn thông tin biến cục bộ |
| Ghi chú áp dụng dự án | Liệt kê ít nhất một tác nhân cấu hình khiến symbol/type resolution thiếu chính xác |

## 11. Câu hỏi tự kiểm tra

1. Hai tham chiếu cùng được viết là `id` có bắt buộc trỏ đến cùng một symbol không? Cho ví dụ.
2. Vì sao `this.id` và `id` bên trong phương thức có tham số `id` có thể cần hai trạng thái luồng dữ liệu khác nhau?
3. Tại sao `int x` trong block lồng không luôn được phép che `int x` đang còn hiệu lực ở block ngoài trong Java?
4. Phân giải `labelOf(text)` dựa trên kiểu khai báo `Object` hay kiểu đối tượng `String` hiện chứa trong `text`? Dynamic dispatch liên quan đến bước nào?
5. AST có thể thể hiện cấu trúc block và tên biến nguồn rõ hơn bytecode ở điểm nào? `LocalVariableTable` giữ vai trò gì?
6. Vì sao thiếu classpath hoặc chưa sinh mã từ annotation processor có thể ảnh hưởng kết luận của một quy tắc phân tích tĩnh?
7. Khi nhận cảnh báo `possible null dereference` trên `this.token`, vì sao việc thấy `if (token != null)` chưa đủ chứng minh cảnh báo là false positive?

**Ghi nhớ:** Bảng ký hiệu trả lời **“tham chiếu này là thực thể nào?”**, phạm vi trả lời **“khai báo này dùng được ở đâu?”**, và phân giải tên trả lời **“ngôn ngữ chọn khai báo/khả năng gọi nào ở đây?”**. Trên nền đó, CFG và phân tích luồng dữ liệu mới có thể đưa trạng thái, rủi ro và cảnh báo về **đúng giá trị trong đúng ngữ cảnh**. Đây là kiến thức cần có khi đánh giá cảnh báo Java trong IDE, build và CI.
