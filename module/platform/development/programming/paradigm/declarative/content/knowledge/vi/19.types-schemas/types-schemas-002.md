# Kiểu tĩnh, kiểu động và thời điểm phát hiện đặc tả không hợp lệ

Khi mô tả một phép tính, truy vấn, quy tắc hoặc trạng thái mong muốn, hệ thống cần xác định dữ liệu nào được phép xuất hiện và thao tác nào có ý nghĩa với dữ liệu đó. Một phần hợp đồng được thể hiện qua kiểu dữ liệu; phần khác nằm trong schema, điều kiện nghiệp vụ, ràng buộc hoặc môi trường thực thi.

Trong hệ kiểu tĩnh, nhiều lỗi về kiểu có thể được phát hiện trước khi chương trình chạy. Trong hệ kiểu động, kiểu của giá trị được kiểm tra khi thao tác thực sự được thực hiện. Tuy nhiên, không nên kết luận rằng kiểu tĩnh phát hiện được mọi đặc tả sai hoặc kiểu động không thể được kiểm tra sớm. Một chương trình tĩnh vẫn cần kiểm tra dữ liệu bên ngoài và điều kiện nghiệp vụ lúc chạy; một ngôn ngữ động vẫn có thể được phân tích trước bằng type checker, linter hoặc schema validator.

Điều quan trọng là phân biệt **thời điểm kiểm tra** với **loại hợp đồng đang được kiểm tra**. Parser kiểm tra cú pháp; type checker kiểm tra tính tương thích kiểu; schema validator kiểm tra cấu trúc và miền giá trị; domain logic kiểm tra quy tắc nghiệp vụ; engine hoặc hệ thống bên ngoài mới xác nhận yêu cầu có thực hiện được trong môi trường hiện tại hay không.

Bài học này so sánh kiểu tĩnh và kiểu động, chỉ ra những lớp lỗi khác nhau, rồi liên hệ thời điểm phát hiện lỗi với SQL, Java Stream, logic/constraint, DSL cấu hình và desired state.

## 1. Kiểu tĩnh và kiểu động nói về thời điểm kiểm tra kiểu

Một hệ kiểu (type system) quy định những giá trị nào có thể được gán cho biến, truyền vào hàm, trả về từ hàm hoặc sử dụng với một phép toán. Hệ kiểu cũng quy định khi nào chương trình được xem là hợp lệ về mặt kiểu.

### 1.1. Kiểu tĩnh (static typing)

Trong hệ kiểu tĩnh, kiểu được xác định và kiểm tra trước khi thực thi phần chương trình tương ứng, thường trong quá trình biên dịch hoặc phân tích tĩnh.

Ví dụ Java:

~~~java
String name = "Ada";
int count = name;
~~~

Compiler báo lỗi vì một giá trị String không thể gán trực tiếp cho biến int. Chương trình không cần chạy đến dòng gán mới phát hiện lỗi này.

Một hàm có chữ ký kiểu:

~~~java
int add(int left, int right) {
    return left + right;
}
~~~

Compiler kiểm tra lời gọi hàm và biểu thức theo các kiểu đã biết. Nếu gọi add với đối số String và int, Java từ chối ở thời điểm biên dịch.

Lợi ích thường thấy:

- Phát hiện sớm nhiều lỗi tương thích kiểu.
- Công cụ IDE có thể gợi ý và refactor dựa trên kiểu.
- Hợp đồng hàm và module rõ hơn.
- Compiler có thể tối ưu dựa trên thông tin kiểu.
- Nhiều lỗi được phát hiện trước khi triển khai chương trình.

Nhưng kiểu tĩnh không bảo đảm dữ liệu thực tế luôn hợp lệ. Một chuỗi đọc từ HTTP vẫn có thể rỗng; một số nguyên vẫn có thể âm; một ID có thể không tồn tại trong database; một giao dịch vẫn có thể bị từ chối bởi hệ thống ngoài.

### 1.2. Kiểu động (dynamic typing)

Trong hệ kiểu động, kiểu gắn với giá trị tại runtime và thao tác được kiểm tra khi thực thi. Một biến có thể lần lượt tham chiếu các giá trị thuộc những kiểu khác nhau.

Ví dụ Python:

~~~python
value = 10
value = "ten"
value = [1, 2, 3]
~~~

Tên value không bị ràng buộc vào một kiểu tĩnh duy nhất. Runtime xác định kiểu của object hiện được tham chiếu.

Phép toán không phù hợp có thể thất bại lúc chạy:

~~~python
price = "100"
total = price + 25
~~~

Python báo TypeError khi thực hiện phép cộng giữa chuỗi và số nguyên.

Lợi ích thường thấy:

- Linh hoạt khi xử lý dữ liệu có cấu trúc thay đổi.
- Dễ thử nghiệm ý tưởng và viết code ngắn.
- Phù hợp với một số DSL, scripting và xử lý dữ liệu không đồng nhất.
- Runtime có thể hỗ trợ kiểu dữ liệu phát sinh từ input hoặc plugin.

Đổi lại, một số lỗi chỉ xuất hiện khi đường code cụ thể được chạy. Nếu một nhánh ít được kiểm thử, lỗi kiểu có thể tồn tại lâu trước khi được kích hoạt.

### 1.3. So sánh trực tiếp

| Khía cạnh | Kiểu tĩnh | Kiểu động |
|---|---|---|
| Kiểu được kiểm tra chủ yếu khi nào? | Trước khi chạy, thường lúc compile | Khi thao tác được thực hiện |
| Kiểu biến/biểu thức | Được xác định trong mô hình kiểu tĩnh | Giá trị có kiểu runtime; biến có thể tham chiếu kiểu khác |
| Ví dụ ngôn ngữ | Java, C#, Rust, Kotlin | Python, Ruby, JavaScript |
| Lỗi không tương thích kiểu | Thường bị chặn trước runtime | Có thể xuất hiện lúc chạy |
| Công cụ | Compiler, static analyzer, IDE | Runtime, test, linter/type checker tùy chọn |
| Tính linh hoạt | Hợp đồng kiểu thường rõ và chặt | Dễ làm việc với giá trị có hình dạng thay đổi |
| Giới hạn | Không tự chứng minh mọi quy tắc nghiệp vụ | Có thể trì hoãn phát hiện lỗi đến đường chạy cụ thể |

Bảng này mô tả xu hướng, không phải ranh giới tuyệt đối. Một ngôn ngữ có thể có hệ kiểu tĩnh nhưng vẫn thực hiện runtime checks; ngôn ngữ động có thể được bổ sung phân tích kiểu tĩnh.

## 2. Kiểu tĩnh không đồng nghĩa với biên dịch, kiểu động không đồng nghĩa với thông dịch

Đây là hai khái niệm khác nhau:

- **Static/dynamic typing** nói về cách và thời điểm hệ kiểu kiểm tra chương trình.
- **Compiled/interpreted execution** nói về cách chương trình được chuyển đổi và thực thi.

Java thường được biên dịch thành bytecode và có hệ kiểu tĩnh. Python thường được thực thi qua runtime và có hệ kiểu động. Nhưng không thể suy ra quy tắc chung rằng cứ compiled là static hoặc interpreted là dynamic.

Một ngôn ngữ động vẫn có thể được biên dịch thành bytecode hoặc machine code. Một ngôn ngữ tĩnh vẫn có thể thực hiện kiểm tra bổ sung lúc runtime.

Ví dụ, Java compiler kiểm tra kiểu tĩnh, nhưng runtime vẫn kiểm tra ép kiểu tham chiếu không an toàn, null dereference và các điều kiện khác. Ngược lại, Python có thể được phân tích trước bằng công cụ như type checker dù interpreter không bắt buộc thực thi các type hint.

## 3. Kiểu được suy luận (type inference) vẫn có thể là kiểu tĩnh

Người viết không phải lúc nào cũng cần ghi kiểu tường minh. Compiler có thể suy luận kiểu từ biểu thức và ngữ cảnh.

Ví dụ Java:

~~~java
var customerName = "Linh";
var quantity = 3;
~~~

Compiler suy luận customerName có kiểu String và quantity có kiểu int. Sau khi suy luận, các biểu thức vẫn được kiểm tra theo hệ kiểu tĩnh.

Tương tự:

~~~java
var names = List.of("Ada", "Grace");
~~~

Compiler suy luận kiểu phần tử và kiểu collection phù hợp từ đối số. Việc bỏ annotation kiểu khỏi source không biến Java thành ngôn ngữ kiểu động.

Type inference giúp giảm cú pháp lặp lại, trong khi type checker vẫn kiểm soát tính tương thích.

### 3.1. Inference có giới hạn

Compiler chỉ suy luận được khi có đủ thông tin. Với biểu thức mơ hồ, có thể cần kiểu tường minh hoặc thông tin từ ngữ cảnh.

Trong các ngôn ngữ có generic, lambda hoặc overload, inference còn phải giải các ràng buộc kiểu. Khi hệ ràng buộc không có nghiệm duy nhất hoặc không thỏa quy tắc ngôn ngữ, compiler báo lỗi.

### 3.2. Kiểu tĩnh có thể được kiểm tra ở nhiều mức

Một dự án có thể dùng:

- Compiler kiểm tra kiểu bắt buộc của ngôn ngữ.
- Static analyzer kiểm tra nullability, resource usage hoặc quy tắc bổ sung.
- Linter kiểm tra quy ước.
- Annotation processor hoặc compiler plugin kiểm tra hợp đồng chuyên biệt.
- Test kiểm tra hành vi thực tế.

Những công cụ này bổ sung nhau. Một chương trình biên dịch thành công chỉ vượt qua các kiểm tra đã được cấu hình, không đồng nghĩa mọi thuộc tính đều đúng.

## 4. Ngôn ngữ động vẫn có thể dùng type checker trước khi chạy

Python là ví dụ rõ về sự khác nhau giữa runtime typing và static analysis.

~~~python
def total(prices: list[int]) -> int:
    return sum(prices)

result = total([10, 20, 30])
~~~

Type hint list[int] và -> int mô tả hợp đồng kiểu. Công cụ như mypy hoặc Pyright có thể kiểm tra lời gọi và phát hiện:

~~~python
result = total(["10", "20"])
~~~

Tuy nhiên, Python runtime mặc định không tự bắt buộc mọi type hint. Nếu chương trình chạy dòng code này, lỗi có thể xuất hiện khi sum thực hiện phép cộng không hỗ trợ cho chuỗi theo cách đó.

Vì vậy, cần phân biệt:

- Runtime type system của ngôn ngữ.
- Type annotation được ghi trong source.
- Static type checker bên ngoài.
- Runtime validation thực sự được gọi khi nhận dữ liệu.

Type hint có thể giúp IDE và static checker hiểu ý định, nhưng không tự xác thực JSON, database row hoặc request từ mạng.

### 4.1. JavaScript và TypeScript

JavaScript là ngôn ngữ có kiểu động. TypeScript bổ sung một hệ kiểu tĩnh trên source và thường xóa phần lớn thông tin kiểu khi chuyển thành JavaScript.

~~~typescript
function add(left: number, right: number): number {
  return left + right;
}
~~~

TypeScript compiler có thể từ chối lời gọi sai kiểu trước khi chạy. Nhưng type annotation không tự tồn tại như một bộ kiểm tra runtime trong JavaScript output.

Ví dụ:

~~~typescript
const payload = JSON.parse(responseText) as {
  id: string;
  quantity: number;
};
~~~

as là một khẳng định kiểu cho compiler; nó không kiểm tra payload thực tế có id là string hay quantity là number. Nếu dữ liệu bên ngoài sai, chương trình vẫn có thể nhận object không đúng hình dạng.

Cần dùng runtime schema validator hoặc code kiểm tra rõ ràng tại ranh giới dữ liệu không đáng tin cậy.

## 5. Static, dynamic và gradual typing

Không phải mọi ngôn ngữ đều thuộc một trong hai cực. Một số ngôn ngữ và công cụ hỗ trợ gradual typing: cho phép kết hợp vùng có kiểu tĩnh với vùng có kiểu linh hoạt.

Ví dụ Python cho phép type hint một phần chương trình:

~~~python
def normalize_name(name: str) -> str:
    return name.strip().title()

def process_payload(payload):
    # Vùng này chưa khai báo hợp đồng kiểu.
    return normalize_name(payload["name"])
~~~

Static checker có thể phân tích hàm normalize_name rõ hơn hàm process_payload. Mức độ kiểm tra phụ thuộc cấu hình và strictness của công cụ.

Gradual typing hữu ích khi:

- Chuyển dần một codebase động sang có kiểu.
- Tích hợp thư viện chưa có type information đầy đủ.
- Giữ linh hoạt ở ranh giới dữ liệu thay đổi.
- Tăng mức kiểm tra ở phần logic quan trọng trước.

Tuy nhiên, một vùng có kiểu tĩnh không tự bảo đảm dữ liệu đi vào vùng đó hợp lệ. Cần xác thực ở ranh giới trước khi tin vào type assertion hoặc cast.

## 6. Structural typing và nominal typing

Ngoài thời điểm kiểm tra, hệ kiểu còn khác nhau ở cách xác định một giá trị có phù hợp với kiểu hay không.

### 6.1. Nominal typing

Trong nominal typing, sự tương thích dựa vào tên kiểu và quan hệ khai báo như kế thừa hoặc implement interface.

Ví dụ Java:

~~~java
interface Payable {
    Money amountDue();
}

class Invoice implements Payable {
    public Money amountDue() {
        return total;
    }
}
~~~

Invoice phù hợp với Payable vì class khai báo implement interface đó và đáp ứng hợp đồng.

Một class khác có method cùng tên nhưng không khai báo quan hệ phù hợp không mặc nhiên trở thành Payable trong Java.

### 6.2. Structural typing

Trong structural typing, sự tương thích dựa trên hình dạng hoặc tập thành viên cần có.

Ví dụ TypeScript:

~~~typescript
type HasName = {
  name: string;
};

function greet(value: HasName) {
  return "Hello " + value.name;
}

const customer = {
  name: "Mai",
  id: "C-1"
};

greet(customer);
~~~

Object customer có thành viên name kiểu string nên phù hợp với HasName. Không cần khai báo implements HasName trên object literal.

Structural typing phù hợp với dữ liệu có hình dạng, object composition và nhiều API. Nominal typing giúp phân biệt các khái niệm có cấu trúc giống nhau nhưng ý nghĩa khác nhau, ví dụ CustomerId và OrderId đều là String nhưng không nên hoán đổi.

### 6.3. Kiểu cấu trúc không thay thế quy tắc nghiệp vụ

Một object có đủ trường id, quantity và price vẫn có thể không phải đơn hàng hợp lệ. Có thể quantity bằng 0, price âm hoặc customer không được phép đặt hàng.

Type checker xác nhận hình dạng dữ liệu theo hợp đồng kiểu; domain validation xác nhận dữ liệu có hợp lệ theo nghiệp vụ hay không.

## 7. Phân biệt lỗi cú pháp, lỗi kiểu và lỗi ngữ nghĩa

Cụm từ “đặc tả không hợp lệ” thường gộp nhiều loại lỗi. Muốn biết lỗi được phát hiện khi nào, cần xác định nó thuộc lớp nào.

| Loại lỗi | Nội dung | Ví dụ | Thời điểm thường phát hiện |
|---|---|---|---|
| Lexical/syntax error | Văn bản không đúng cú pháp | Thiếu dấu ngoặc, JSON sai dấu phẩy | Parse |
| Name/resolution error | Tên hoặc symbol không tồn tại | Gọi method không được khai báo | Compile/type resolution |
| Type error | Thao tác không phù hợp kiểu | Cộng String với int trong Java | Static check hoặc runtime |
| Static semantic error | Vi phạm quy tắc có thể kiểm tra trước | Return type sai, modifier không hợp lệ | Compile/static analysis |
| Schema validation error | Cấu trúc hoặc giá trị không theo schema | Thiếu field required | Khi validator chạy |
| Domain rule violation | Vi phạm quy tắc nghiệp vụ | Đơn hàng rỗng | Khi domain logic đánh giá |
| Constraint unsatisfiable | Các ràng buộc không thể đồng thời thỏa | x > 10 và x < 3 | Khi solver kiểm tra |
| Environment/runtime error | Điều kiện bên ngoài không đáp ứng | Thiếu quyền, hết quota, database unavailable | Runtime/deployment |
| Temporal/concurrency error | Kết quả phụ thuộc trạng thái hoặc thời điểm | Resource bị thay đổi giữa kiểm tra và sử dụng | Runtime |

Một lỗi có thể được phát hiện sớm hoặc muộn tùy công cụ và thời điểm có đủ dữ liệu. Ví dụ schema JSON có thể được validate ngay khi nhận request, trong CI, lúc load cấu hình hoặc trước khi triển khai.

## 8. Pipeline phát hiện lỗi trong một đặc tả

Một pipeline điển hình có thể gồm:

~~~text
Văn bản / source / request
          |
          v
     Lexing + Parsing
          |
          v
   Name & type resolution
          |
          v
   Static semantic checks
          |
          v
   Schema / domain validation
          |
          v
     Plan / interpretation
          |
          v
    Runtime execution
          |
          v
 External state / permissions /
 quota / availability / effects
~~~

Không phải hệ thống nào cũng có đủ mọi bước hoặc chạy chúng theo đúng thứ tự này. Một số schema validation xảy ra ở runtime boundary; một số constraint được giải khi tạo plan; một số điều kiện chỉ biết sau khi gọi hệ thống ngoài.

Điểm quan trọng là mỗi lớp chỉ có thể kiểm tra những gì nó biết:

- Parser biết grammar.
- Type checker biết type declarations và type rules.
- Schema validator biết schema và payload.
- Domain model biết quy tắc nghiệp vụ được lập trình.
- Solver biết variables, domains và constraints.
- Runtime biết dữ liệu, trạng thái và tài nguyên tại thời điểm thực thi.

## 9. Khi nào lỗi được phát hiện trong hệ kiểu tĩnh?

Trong hệ kiểu tĩnh, compiler có thể từ chối chương trình nếu biểu thức không phù hợp với hệ kiểu.

Ví dụ:

~~~java
int quantity = "five";
Money total = quantity * 100;
~~~

Hai lỗi có thể được phát hiện khi biên dịch:

- String không thể gán cho int.
- Kết quả phép nhân số nguyên không tự trở thành Money nếu không có phép chuyển đổi phù hợp.

Compiler không cần biết nghiệp vụ bán hàng. Nó chỉ áp dụng quy tắc kiểu Java.

### 9.1. Lỗi tên và API

~~~java
customer.getAdress();
~~~

Nếu Customer không có method getAdress, compiler có thể báo lỗi symbol không tồn tại. Đây là lỗi resolution, thường phát hiện trước runtime.

### 9.2. Lỗi generic

~~~java
List<String> names = new ArrayList<Integer>();
~~~

Java compiler từ chối vì tham số kiểu không tương thích.

Generic giúp compiler kiểm tra quan hệ kiểu ở source. Nhưng do type erasure, một số thông tin generic không còn đầy đủ ở runtime. Việc dùng raw type hoặc unchecked cast có thể bỏ qua một phần kiểm tra:

~~~java
List raw = new ArrayList<Integer>();
raw.add(42);

List<String> names = raw;
String first = names.get(0); // ClassCastException có thể xảy ra ở runtime
~~~

Unchecked warning là tín hiệu cho biết một phần hợp đồng kiểu đã bị bỏ qua. Nếu bỏ qua cảnh báo, lỗi có thể xuất hiện khi lấy phần tử và ép kiểu.

### 9.3. Null và giá trị biên

Kiểu String trong Java không tự đảm bảo biến không null. Một lời gọi:

~~~java
String name = null;
int length = name.length();
~~~

vẫn có thể biên dịch nhưng ném NullPointerException lúc chạy.

Tương tự, int quantity có thể là 0 hoặc số âm. Kiểu int không diễn đạt điều kiện quantity phải lớn hơn 0. Cần validation, value object hoặc constraint bổ sung.

### 9.4. Compiler thành công không có nghĩa đặc tả hoàn toàn hợp lệ

Một chương trình có thể compile nhưng:

- Đọc file không tồn tại.
- Kết nối database thất bại.
- Không có quyền truy cập tài nguyên.
- Gửi request tới endpoint sai.
- Tính toán ra kết quả vi phạm policy.
- Gặp race condition.
- Không đạt yêu cầu hiệu năng.

Static typing giải quyết một lớp lỗi, không chứng minh toàn bộ chương trình đúng.

## 10. Khi nào lỗi được phát hiện trong hệ kiểu động?

Trong hệ kiểu động, một số phép toán chỉ có thể được xác nhận khi runtime biết object thực tế.

Ví dụ:

~~~python
def average(values):
    return sum(values) / len(values)

average([10, 20, 30])
average(["10", "20", "30"])
~~~

Lời gọi đầu tiên có thể thành công. Lời gọi thứ hai có thể thất bại khi sum thực hiện phép cộng không hỗ trợ cho chuỗi theo cách đó.

Nếu code không đi qua nhánh thứ hai trong test hoặc production, lỗi có thể chưa xuất hiện.

### 10.1. Duck typing

Một số ngôn ngữ động ưu tiên khả năng thực hiện thao tác hơn là tên kiểu cụ thể. Cách tiếp cận này thường được diễn đạt bằng câu “nếu một object có hành vi cần thiết thì có thể dùng nó”.

Ví dụ:

~~~python
def render(item):
    return item.to_html()
~~~

Hàm render không yêu cầu class cụ thể. Nó chỉ giả định item có method to_html.

Điều này linh hoạt, nhưng nếu object không có method đó, lỗi xuất hiện lúc gọi. Protocol hoặc static type checker có thể mô tả hợp đồng này trước khi chạy.

### 10.2. Runtime type checks

Ngôn ngữ động có thể kiểm tra kiểu rõ ràng:

~~~python
def set_quantity(value):
    if not isinstance(value, int):
        raise TypeError("quantity phải là số nguyên")
    if value <= 0:
        raise ValueError("quantity phải lớn hơn 0")
~~~

Kiểm tra runtime giúp bảo vệ boundary, nhất là khi dữ liệu đến từ JSON, plugin hoặc người dùng.

### 10.3. Static analysis bổ sung cho ngôn ngữ động

Một type checker có thể phát hiện một số lời gọi sai trước khi chạy. Nhưng nếu vùng code dùng Any, dữ liệu không có annotation hoặc thư viện thiếu type information, khả năng phát hiện giảm.

Mức strictness và chất lượng type stubs ảnh hưởng trực tiếp đến phạm vi kiểm tra.

## 11. Type system, schema và validation là những hợp đồng khác nhau

Các khái niệm này liên quan nhưng không thay thế nhau.

| Cơ chế | Mô tả | Ví dụ |
|---|---|---|
| Type system | Giá trị và phép toán tương thích kiểu nào | String, int, Order |
| Schema | Cấu trúc dữ liệu được chấp nhận | JSON Schema, XSD, Avro schema |
| Domain invariant | Điều kiện luôn phải đúng trong mô hình nghiệp vụ | Order không rỗng |
| Policy/rule | Điều kiện quyết định một hành động có được phép không | Chỉ chủ đơn hoặc quản lý được hủy |
| Constraint | Quan hệ phải thỏa giữa nhiều biến/giá trị | startDate <= endDate |
| Environment contract | Điều kiện hệ thống ngoài cần đáp ứng | Database tồn tại, quota còn đủ |

Một schema có thể yêu cầu trường quantity là integer và minimum bằng 1. Nhưng schema đó không tự xác nhận sản phẩm tồn tại hoặc khách hàng có quyền mua sản phẩm.

Một type Order có thể bảo đảm object chứa những trường cần thiết, nhưng nếu constructor không kiểm tra invariant thì object vẫn có thể chứa dữ liệu nghiệp vụ không hợp lệ.

### 11.1. Schema validation thường diễn ra ở boundary

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    }
  },
  "additionalProperties": false
}
~~~

Validator có thể phát hiện:

- Thiếu productId hoặc quantity.
- productId không phải chuỗi.
- quantity không phải số nguyên.
- quantity nhỏ hơn 1.
- Có trường không được cho phép.

Nhưng validator chỉ có tác dụng khi được gọi với payload. Việc file schema tồn tại không tự kiểm tra mọi request.

### 11.2. Structural validation và semantic validation

Một payload có thể hợp lệ về cấu trúc nhưng sai về ý nghĩa:

~~~json
{
  "startDate": "2026-12-20",
  "endDate": "2026-12-10"
}
~~~

Nếu schema chỉ kiểm tra cả hai trường là chuỗi có định dạng ngày, payload có thể vượt qua. Quy tắc startDate <= endDate cần một validator hỗ trợ quan hệ giữa trường hoặc domain logic riêng.

Ngay cả khi ngày hợp lệ, hệ thống vẫn cần kiểm tra phòng còn trống hay không. Điều đó phụ thuộc dữ liệu ngoài và thời điểm kiểm tra.

## 12. SQL: kiểu cột, kiểm tra truy vấn và ràng buộc dữ liệu

SQL kết hợp nhiều lớp kiểm tra.

### 12.1. Kiểm tra cú pháp và kiểu truy vấn

Database parser kiểm tra cú pháp câu lệnh. Query analyzer có thể giải quyết tên bảng, cột, function và kiểu biểu thức trước khi thực thi.

Ví dụ:

~~~sql
SELECT quantity * unit_price AS line_total
FROM order_lines;
~~~

Nếu quantity là integer và unit_price là numeric, database có thể xác định kiểu kết quả theo quy tắc của hệ quản trị.

Nếu tên cột không tồn tại, lỗi có thể xuất hiện trong giai đoạn phân tích/prepare, trước khi truy vấn đọc dữ liệu.

### 12.2. Ràng buộc dữ liệu được kiểm tra khi ghi

~~~sql
CREATE TABLE order_lines (
    order_id VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

CHECK, NOT NULL, UNIQUE và FOREIGN KEY là các ràng buộc do database thực thi khi thao tác dữ liệu theo quy tắc của hệ quản trị.

Câu SQL có thể hợp lệ về cú pháp và kiểu, nhưng INSERT vẫn thất bại vì quantity bằng 0 hoặc khóa ngoại không tồn tại.

### 12.3. Query hợp lệ không đồng nghĩa có kết quả

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

Câu truy vấn có thể hợp lệ nhưng trả về zero rows. Đây không phải lỗi kiểu hoặc cú pháp. Nó là kết quả của dữ liệu hiện tại.

### 12.4. Khác biệt giữa các hệ quản trị

Mức độ nghiêm ngặt về kiểu, coercion và schema khác nhau giữa database engine. Một số hệ có kiểu cột chặt; một số hệ dùng type affinity hoặc cho phép chuyển đổi rộng hơn.

Không nên giả định mọi SQL engine sẽ từ chối cùng một dữ liệu sai ở cùng thời điểm. Cần dựa vào semantics của hệ quản trị cụ thể và kiểm thử migration/constraint trên engine được triển khai.

## 13. Java Stream: kiểm tra kiểu trước, đánh giá dữ liệu khi chạy

Java Stream API dùng generic type để mô tả kiểu phần tử của pipeline.

~~~java
List<String> names = List.of("Ada", "Grace");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
~~~

Compiler biết:

- Stream đầu vào có phần tử String.
- String::length trả về int.
- Pipeline map tạo Stream<Integer>.
- toList trả List<Integer>.

Nếu thay String::length bằng method không phù hợp với String, compiler thường phát hiện lỗi.

### 13.1. Predicate được kiểm tra kiểu, nhưng kết quả phụ thuộc dữ liệu runtime

~~~java
List<String> activeNames = names.stream()
    .filter(name -> !name.isBlank())
    .toList();
~~~

Compiler xác nhận lambda nhận String và trả boolean. Nhưng việc một tên cụ thể có blank hay không chỉ được đánh giá khi pipeline chạy.

### 13.2. Lazy evaluation làm thay đổi thời điểm lỗi

Intermediate operations như map và filter thường tạo pipeline lazy. Terminal operation như toList, count hoặc forEach mới kích hoạt đánh giá.

~~~java
Stream<String> stream = names.stream()
    .map(name -> {
        if (name == null) {
            throw new IllegalArgumentException("name is null");
        }
        return name.toUpperCase();
    });
~~~

Tạo pipeline chưa chắc chạy lambda. Exception chỉ xuất hiện khi có terminal operation tiêu thụ stream và phần tử null được xử lý.

Điều này cho thấy thời điểm phát hiện lỗi không chỉ phụ thuộc static/dynamic typing, mà còn phụ thuộc thời điểm engine đánh giá biểu thức.

### 13.3. Generic không kiểm tra dữ liệu bên ngoài tự động

Một List<String> lấy từ API hoặc deserialize không tự chứng minh mọi phần tử thực tế đều là String nếu dữ liệu đi qua raw type, unchecked cast hoặc thư viện không an toàn kiểu.

Cần validate tại boundary và tránh suppress unchecked warning tùy tiện.

## 14. Logic và constraint solving: lỗi mô hình khác lỗi kiểu

Trong lập trình logic hoặc constraint, người viết mô tả facts, rules, variables và các quan hệ cần thỏa. Engine suy diễn hoặc tìm nghiệm.

Ví dụ:

~~~text
x là số nguyên
1 <= x <= 10
x > 20
~~~

Mỗi biểu thức có thể đúng cú pháp và kiểu. Nhưng tập ràng buộc không có nghiệm vì không tồn tại số nguyên nào đồng thời nằm trong khoảng 1 đến 10 và lớn hơn 20.

Đây là lỗi **unsatisfiable constraint set**, không phải lỗi cú pháp hoặc type error.

### 14.1. Phân biệt invalid model và unsatisfiable model

- Invalid model: biểu diễn sai grammar, dùng biến chưa khai báo, gán kiểu không hợp lệ hoặc vi phạm quy tắc của solver.
- Unsatisfiable model: model hợp lệ về cấu trúc/kiểu nhưng các constraint mâu thuẫn.
- Satisfiable model: tồn tại ít nhất một nghiệm.
- Optimal solution: có nghiệm và solver tìm được nghiệm tối ưu theo objective.
- Unknown/timeout: solver chưa kết luận trong giới hạn tài nguyên hoặc thời gian.

Không nên gộp timeout thành unsatisfiable. Solver chưa tìm được nghiệm không chứng minh không tồn tại nghiệm.

### 14.2. Một số lỗi chỉ được phát hiện khi giải

Một ràng buộc có thể hợp lệ về cú pháp và kiểu nhưng mâu thuẫn với các ràng buộc khác. Việc phát hiện có thể cần chạy solver.

Nếu mô hình nhỏ, có thể kiểm tra tính nhất quán trước. Với mô hình lớn, solver có thể trả về unsat core hoặc diagnostic giúp tìm nhóm constraint mâu thuẫn, tùy công cụ.

### 14.3. Ràng buộc có thể phụ thuộc dữ liệu runtime

Một bài toán phân lịch có thể có biến và rule cố định, nhưng danh sách nhân sự, ngày nghỉ và tài nguyên chỉ có sau khi tải dữ liệu. Tính hợp lệ cuối cùng chỉ được xác định khi solver nhận đủ input.

## 15. DSL và cấu hình: parse đúng chưa đủ

Một DSL thường có nhiều tầng hợp đồng:

1. Grammar xác định văn bản có parse được không.
2. Name resolution xác định tham chiếu có tồn tại không.
3. Type checking xác định các biểu thức tương thích kiểu không.
4. Schema/domain validation kiểm tra trường và quy tắc.
5. Interpreter/engine đánh giá đặc tả.
6. Runtime kiểm tra khả năng thực hiện trong môi trường hiện tại.

Ví dụ cấu hình:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
~~~

Parser có thể đọc YAML thành mapping. Schema có thể kiểm tra replicas là số nguyên dương, name là chuỗi và image không rỗng.

Nhưng điều đó chưa xác nhận:

- Image tồn tại trong registry.
- Cluster có đủ CPU và memory.
- Người gửi có quyền triển khai.
- Port không xung đột.
- Service thực sự đạt trạng thái Ready.

### 15.1. YAML không phải type checker

YAML là định dạng biểu diễn. Nó có quy tắc parse scalar, mapping và sequence nhưng không biết ý nghĩa của replicas hay image.

Ứng dụng cần schema hoặc model binding để kiểm tra kiểu và semantics. Một scalar parse thành số vẫn có thể nằm ngoài miền giá trị cho phép.

### 15.2. Unknown fields và default

Nếu schema cho phép trường tùy ý, typo như repilcas có thể bị bỏ qua và ứng dụng dùng default ngoài dự kiến.

Nếu một trường bị bỏ qua, null hoặc rỗng có ý nghĩa khác nhau, cần quy định rõ. Defaulting có thể xảy ra khi parse, bind model, validate hoặc ở API server. Không nên để các tầng tự suy đoán khác nhau.

## 16. Desired state: validation trước, reconciliation sau

Một hệ thống desired state thường nhận đặc tả trạng thái đích, kiểm tra cấu trúc và policy, rồi controller cố gắng đưa trạng thái thực tế về trạng thái mong muốn.

~~~text
Manifest
   |
   v
Parse
   |
   v
Schema / type validation
   |
   v
Policy / authorization checks
   |
   v
Store desired state
   |
   v
Controller reconciliation
   |
   v
Observed state and conditions
~~~

Một manifest có thể vượt qua schema validation nhưng không thể triển khai vì thiếu tài nguyên, image không truy cập được hoặc dependency chưa sẵn sàng.

Đây là sự khác biệt giữa:

- Đặc tả hợp lệ về cú pháp và kiểu.
- Yêu cầu được phép theo policy.
- Yêu cầu có thể thực hiện trong môi trường.
- Trạng thái thực tế đã hội tụ hay chưa.

Controller có thể retry khi điều kiện thay đổi. Một trạng thái chưa Ready không nhất thiết có nghĩa manifest sai; có thể hệ thống đang chờ tài nguyên hoặc dependency.

### 16.1. Admission validation và runtime conditions

Một API server có thể từ chối manifest ngay khi nhận nếu schema hoặc admission policy không đạt. Controller sau đó theo dõi tài nguyên đã được chấp nhận và cập nhật status/conditions.

Không nên dùng một trường valid duy nhất để đại diện mọi giai đoạn. Cần phân biệt accepted, scheduled, provisioned, ready hoặc failed theo semantics của hệ thống.

## 17. Vì sao phát hiện lỗi càng sớm thường càng rẻ?

Lỗi được phát hiện gần nơi tạo ra thường có ngữ cảnh tốt hơn và ít gây tác động dây chuyền.

Ví dụ:

- Syntax error có thể báo ngay vị trí ký tự sai.
- Type error có thể chỉ ra expected và actual type.
- Schema error có thể chỉ ra JSON path và giá trị vi phạm.
- Domain error có thể chỉ ra quy tắc nghiệp vụ không thỏa.
- Runtime integration error có thể chỉ xuất hiện sau khi gọi dịch vụ ngoài.

Tuy nhiên, không phải mọi quy tắc đều có thể kiểm tra sớm. Kiểm tra quyền, tồn kho hoặc quota cần dữ liệu có thẩm quyền tại thời điểm quyết định. Cố đưa tất cả vào static analysis có thể tạo kết quả sai hoặc stale.

Nguyên tắc là **đưa kiểm tra về thời điểm sớm nhất mà tại đó có đủ thông tin và quyền quyết định đáng tin cậy**.

### 17.1. Static checks nên xử lý những gì?

Phù hợp với:

- Cú pháp.
- Tên symbol và API.
- Tương thích kiểu.
- Một số nullability và flow rules.
- Annotation/DSL contracts có thể phân tích từ source.
- Dependency cycle có thể xác định từ graph.
- Schema cố định và cấu trúc đã biết.
- Quy tắc coding và security tĩnh.

### 17.2. Runtime checks vẫn cần cho những gì?

Phù hợp với:

- Payload từ user hoặc mạng.
- Dữ liệu database hiện tại.
- Quyền và policy thay đổi.
- Tài nguyên, quota và availability.
- Kết quả gọi hệ thống ngoài.
- Race condition và concurrency.
- Các invariant cần được bảo vệ khi state thay đổi.
- Điều kiện phụ thuộc thời gian.

## 18. Rủi ro khi tin quá mức vào kiểu hoặc schema

### 18.1. Type assertion không phải validation

Ví dụ TypeScript:

~~~typescript
const user = JSON.parse(text) as User;
~~~

Đây chỉ là một lời khẳng định với compiler. Không có bước nào kiểm tra JSON thực sự có đủ trường User.

Nên parse thành unknown rồi validate:

~~~typescript
const raw: unknown = JSON.parse(text);

if (!isUser(raw)) {
  throw new Error("Invalid user payload");
}

const user: User = raw;
~~~

isUser cần kiểm tra cấu trúc và giá trị theo hợp đồng. Có thể dùng schema validator để tránh tự viết logic lặp lại.

### 18.2. Cast và raw type làm suy yếu hệ kiểu

Trong Java, raw type hoặc unchecked cast có thể làm compiler mất khả năng kiểm tra generic. Warning không nên bị bỏ qua mà không có lý do và kiểm soát.

Nếu dữ liệu không đáng tin cậy, chuyển đổi nên đi qua validation hoặc parsing có kiểm tra.

### 18.3. Schema quá rộng làm lỗi lọt qua

Schema cho phép additional properties hoặc chỉ kiểm tra kiểu cơ bản có thể bỏ sót typo và quan hệ giữa trường. Cần cân bằng extensibility với strictness.

Có thể cho phép extension trong một namespace riêng nhưng vẫn từ chối trường lạ ở vùng cấu hình cốt lõi.

### 18.4. Validation cũ không bảo đảm điều kiện còn đúng

Ví dụ, ứng dụng kiểm tra tồn kho còn 1 sản phẩm rồi chờ vài giây trước khi đặt hàng. Một request khác có thể mua sản phẩm đó trước.

Kiểm tra trước không thay thế atomic update, transaction, optimistic locking hoặc cơ chế reservation. Điều kiện có thể thay đổi giữa thời điểm kiểm tra và sử dụng (time-of-check to time-of-use).

## 19. Thiết kế validation ở ranh giới dữ liệu

Một ứng dụng có thể tổ chức kiểm tra thành nhiều bước:

| Bước | Mục tiêu | Ví dụ |
|---|---|---|
| Parse | Chuyển bytes/text thành cấu trúc | JSON parser |
| Shape validation | Trường và kiểu cơ bản | required, string, integer |
| Normalization | Chuẩn hóa định dạng | trim, canonical ID, timezone |
| Domain validation | Quy tắc nghiệp vụ | quantity > 0, trạng thái cho phép |
| Authorization | Người gọi có quyền không | actor được hủy đơn |
| Consistency check | Trạng thái có còn đúng lúc commit không | tồn kho, version, unique key |
| Execution/result | Hành động có thành công không | DB commit, API response |

Không phải bước nào cũng cần nằm trong một hàm. Hãy đặt ở lớp có đủ ngữ cảnh và quyền quyết định.

### 19.1. Parse không nên âm thầm biến đổi dữ liệu sai

Nếu parser tự ép chuỗi "12" thành số 12, cần xác định đó là semantics được chấp nhận hay một coercion gây bất ngờ. Với API contract nghiêm ngặt, có thể cần từ chối kiểu sai thay vì tự chuyển đổi.

### 19.2. Chuẩn hóa trước khi so sánh

Email, mã định danh, tiền tệ và ngày tháng có thể có nhiều cách biểu diễn. Validation nên xác định chuẩn hóa nào được phép và ở đâu.

Ví dụ, ngày giờ cần timezone rõ ràng; số tiền cần currency; identifier có thể cần canonical case. Không nên chỉ kiểm tra kiểu chuỗi rồi giả định ý nghĩa đã đúng.

### 19.3. Tránh validation lặp lại với semantics khác nhau

Nếu controller, application và domain đều kiểm tra cùng điều kiện nhưng dùng quy tắc khác nhau, người dùng có thể nhận lỗi không nhất quán.

Có thể kiểm tra sớm ở boundary để phản hồi tốt, nhưng domain vẫn cần bảo vệ invariant. Tốt nhất chia rõ:
- Boundary validation: dữ liệu đầu vào đúng hình dạng và có thể chuyển đổi.
- Domain invariant: trạng thái nghiệp vụ luôn hợp lệ.
- Infrastructure constraint: database hoặc hệ thống ngoài bảo vệ tính nhất quán cuối cùng.

## 20. Kiểm thử thời điểm phát hiện lỗi

Kiểm thử không chỉ xác nhận một input hợp lệ hoặc không hợp lệ; nó còn xác nhận lỗi xuất hiện ở đúng tầng.

### 20.1. Kiểm thử compile-time

Với ngôn ngữ tĩnh, có thể thêm compile test hoặc negative compilation test để xác nhận source sai kiểu bị từ chối.

Ví dụ cần bảo đảm compiler từ chối:

~~~java
int quantity = "3";
~~~

Một số framework kiểm thử có thể biên dịch fixture riêng và xác nhận diagnostic mong đợi.

### 20.2. Kiểm thử static checker

Với Python/TypeScript, chạy type checker trong CI và coi lỗi type như lỗi build theo policy dự án.

Nên kiểm tra mức strictness, cấu hình bỏ qua file và type stubs để tránh tạo cảm giác đã kiểm tra toàn bộ code trong khi một số vùng bị loại trừ.

### 20.3. Kiểm thử schema

Tạo tập fixture:

- Payload hợp lệ.
- Thiếu trường required.
- Sai kiểu.
- Giá trị ngoài range.
- Trường không biết.
- Null/empty.
- Quan hệ giữa các trường sai.
- Phiên bản schema cũ/mới.

Xác nhận validator báo đúng đường dẫn và lý do.

### 20.4. Kiểm thử domain rules

Kiểm tra invariant qua mọi đường tạo hoặc thay đổi object. Không chỉ test controller vì domain có thể được gọi từ batch, message hoặc test.

### 20.5. Kiểm thử runtime integration

Dùng integration test để xác nhận những điều static checker không thể biết:

- Database constraint.
- Quyền truy cập.
- API ngoài.
- Quota và resource availability.
- Transaction/concurrency.
- Reconciliation và trạng thái quan sát.

### 20.6. Kiểm thử lỗi đúng tầng

Ví dụ:

| Input sai | Kỳ vọng |
|---|---|
| Java source sai kiểu | Compile failure |
| JSON sai cú pháp | Parse failure |
| JSON thiếu required field | Schema validation failure |
| Đơn hàng rỗng | Domain rule violation |
| Người dùng không đủ quyền | Authorization failure |
| Database không khả dụng | Infrastructure/runtime failure |
| Constraint mâu thuẫn | Solver trả unsatisfiable |
| Solver hết thời gian | Timeout/unknown, không coi là unsat |

## 21. So sánh thời điểm kiểm tra trong các mô hình khai báo

| Mô hình | Hợp đồng được kiểm tra | Thời điểm thường gặp | Lỗi có thể còn lại |
|---|---|---|---|
| Java static typing | Kiểu biểu thức, method, generic | Compile | Null, domain rule, environment |
| Python dynamic typing | Khả năng thực hiện thao tác trên object | Runtime | Nhánh chưa chạy, input không được validate |
| Python + type checker | Hợp đồng kiểu được khai báo | CI/editor trước runtime | Type hints thiếu, dữ liệu ngoài |
| SQL | Grammar, name/type resolution, constraints | Parse/prepare và khi ghi/đọc | Dữ liệu rỗng, lock, permission, runtime |
| Java Stream | Kiểu pipeline | Compile; lambda được đánh giá khi terminal chạy | Giá trị runtime, exception trong lambda |
| JSON Schema | Shape, type, range, required | Khi validator được gọi | Domain/external state |
| Constraint solver | Cấu trúc, kiểu, tính thỏa mãn | Model build và solve | Timeout, môi trường thay đổi |
| Desired state | Schema, policy và khả năng hội tụ | Admission và reconciliation | Thiếu tài nguyên, dependency chưa sẵn sàng |

Không có một thời điểm duy nhất mà mọi đặc tả được chứng minh hợp lệ. Hệ thống thường kết hợp nhiều tầng kiểm tra với mục tiêu khác nhau.

## 22. Quy trình chọn kiểu và thời điểm validation

1. **Xác định hợp đồng.** Dữ liệu có cấu trúc nào, phép toán nào và quy tắc nghiệp vụ nào cần được bảo đảm?
2. **Chọn mức kiểu.** Dùng kiểu tĩnh cho phần logic có cấu trúc ổn định; dùng kiểu động hoặc vùng linh hoạt khi cần xử lý cấu trúc thay đổi.
3. **Mô tả schema ở boundary.** Định nghĩa trường bắt buộc, kiểu, range, nullability và unknown-field policy.
4. **Kiểm tra sớm điều có thể biết.** Parse, resolve tên, type check và static analysis trong build/CI.
5. **Bảo vệ invariant trong domain.** Không dựa duy nhất vào DTO hoặc schema bên ngoài.
6. **Kiểm tra dữ liệu có thẩm quyền lúc quyết định.** Quyền, tồn kho, version và quota cần được xác nhận ở server hoặc hệ thống sở hữu dữ liệu.
7. **Phân biệt lỗi và trạng thái chưa biết.** Unsatisfiable khác timeout; invalid khác pending; unavailable khác forbidden.
8. **Tạo diagnostic có ngữ cảnh.** Nêu vị trí, expected/actual, rule và cách sửa.
9. **Kiểm thử từng tầng.** Compile, static checker, schema, domain, integration và end-to-end.
10. **Đưa kiểm tra vào CI/deployment.** Cấu hình, schema và DSL cần được validate trước khi áp dụng nếu có thể.

## 23. Nguyên tắc ghi nhớ

Kiểu tĩnh và kiểu động khác nhau chủ yếu ở cách và thời điểm kiểm tra kiểu. Kiểu tĩnh thường phát hiện lỗi tương thích trước khi chạy; kiểu động thường xác định khả năng thao tác trên giá trị khi runtime. Type inference không biến hệ kiểu tĩnh thành động, và type hint trong ngôn ngữ động không tự bảo đảm runtime validation.

Một đặc tả có thể sai ở nhiều lớp: cú pháp, tên, kiểu, schema, domain rule, constraint hoặc điều kiện môi trường. SQL, Java Stream, logic solver, DSL cấu hình và desired-state controller đều có thời điểm kiểm tra riêng. Kiểm tra sớm giúp giảm chi phí, nhưng chỉ kiểm tra được những điều đã có đủ thông tin.

**Hãy kiểm tra mỗi hợp đồng ở thời điểm sớm nhất mà dữ liệu và ngữ cảnh đã đủ tin cậy.** Dùng static checks để chặn lỗi có thể biết trước, schema và domain validation để bảo vệ dữ liệu, rồi dùng runtime checks để xác nhận trạng thái và tài nguyên thực tế.
