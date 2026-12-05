# Giới hạn đối với kiểu nguyên thủy và ngoại lệ khai báo khi dùng kiểu trả về đồng biến

## 1. Bối cảnh: ghi đè phương thức không có nghĩa được tùy ý đổi kiểu trả về

Từ Java 5, phương thức ghi đè (*overriding*) có thể trả về một **kiểu tham chiếu cụ thể hơn** kiểu trả về của phương thức ở lớp cha hoặc giao diện. Đây là **covariant return type** (kiểu trả về đồng biến), một quy tắc vẫn được dùng trong thiết kế API Java hiện đại.

Ví dụ:

```java
class Document {
}

class PdfDocument extends Document {
}

class DocumentFactory {
    Document create() {
        return new Document();
    }
}

class PdfFactory extends DocumentFactory {
    @Override
    PdfDocument create() {
        return new PdfDocument();
    }
}
```

`PdfDocument` là kiểu con của `Document`. Vì vậy, `PdfFactory.create()` có thể thu hẹp kiểu trả về từ `Document` sang `PdfDocument`, cho phép mã sử dụng `PdfFactory` biết kết quả cụ thể hơn mà không phải ép kiểu.

Tuy nhiên, quy tắc này **không có nghĩa** rằng mọi chuyển đổi Java đều được phép khi ghi đè. Hai giới hạn thường gây lỗi biên dịch là:

1. Kiểu trả về **nguyên thủy** (`int`, `long`, `double`, ...) không được đổi sang kiểu nguyên thủy khác hoặc lớp bao chỉ nhờ widening/boxing.
2. Phương thức ghi đè không được mở rộng tập **ngoại lệ checked** trong mệnh đề `throws` của phương thức bị ghi đè.

Bài thuộc chương **Kiểu trả về đồng biến** trong module `JAVA_VERSION_JAVA5`. Mục tiêu là nắm các quy tắc vẫn còn áp dụng trong Java hiện đại, hiểu những lỗi biên dịch thường gặp và thiết kế phương thức override có hợp đồng rõ ràng.

## 2. Điều kiện cơ bản để một phương thức override hợp lệ

Muốn đánh giá thay đổi kiểu trả về hoặc ngoại lệ, trước hết phải xác định đúng quan hệ **overriding**.

```java
class Base {
    Number value() {
        return 1;
    }
}

class Derived extends Base {
    @Override
    Integer value() {
        return 2;
    }
}
```

Ở đây:

- `Derived` kế thừa `Base`.
- Tên phương thức và danh sách tham số tạo chữ ký tương ứng cho overriding.
- `Integer` là kiểu con của `Number`, nên đáp ứng yêu cầu kiểu trả về.
- `@Override` yêu cầu trình biên dịch kiểm tra rằng đây thực sự là phương thức ghi đè, tránh trường hợp viết nhầm tên hoặc sai danh sách tham số.

**Không thể tạo hai overload chỉ khác kiểu trả về:**

```java
// Không thể cùng khai báo trong một lớp:
//
// Number value() { return 1; }
// Integer value() { return 2; }
//
// Lỗi: trùng chữ ký phương thức.
```

Trong Java, kiểu trả về và danh sách `throws` không được dùng như tham số để phân biệt hai phương thức nạp chồng. Trước khi xét tính đồng biến, cần xác định rõ phương thức nào đang ghi đè phương thức nào.

Ngoài kiểu trả về và `throws`, việc ghi đè vẫn phải tuân thủ những quy tắc khác: không giảm phạm vi truy cập, không ghi đè một instance method có `final`, và phân biệt overriding với việc che giấu phương thức `static`. Các quy tắc đó không thay thế hai điều kiện trọng tâm của bài này.

## 3. Vì sao kiểu tham chiếu có thể đồng biến?

Java có quan hệ **kiểu con** giữa các kiểu tham chiếu. Nếu một nơi gọi chỉ yêu cầu nhận `Document`, việc phương thức con trả `PdfDocument` vẫn đáp ứng hợp đồng đó:

```java
DocumentFactory generalFactory = new PdfFactory();
Document result = generalFactory.create();

PdfFactory specificFactory = new PdfFactory();
PdfDocument pdf = specificFactory.create();
```

Cả hai lời gọi đều có thể thực thi phần cài đặt của `PdfFactory` nhờ cơ chế điều phối phương thức tại runtime. Nhưng **kiểu trả về nhìn thấy ở thời điểm biên dịch** dựa trên kiểu tĩnh của biểu thức nhận lời gọi:

| Biểu thức gọi | Kiểu tĩnh của receiver | Kiểu tĩnh của kết quả |
| --- | --- | --- |
| `generalFactory.create()` | `DocumentFactory` | `Document` |
| `specificFactory.create()` | `PdfFactory` | `PdfDocument` |

Cùng một triển khai được gọi lúc chạy, nhưng trình biên dịch xác định kiểu kết quả theo khai báo phương thức mà kiểu tĩnh cho phép truy cập. Vì vậy, dòng sau không hợp lệ nếu thiếu ép kiểu hoặc một biến có kiểu tĩnh phù hợp:

```java
// Không biên dịch: kết quả có kiểu tĩnh Document.
// PdfDocument pdf = generalFactory.create();
```

Nếu cần truy cập API của `PdfDocument`, hãy dùng receiver có kiểu tĩnh phù hợp, hoặc thiết kế lại hợp đồng để người gọi nhận được kiểu mong muốn. Chỉ ép kiểu khi có cơ sở chắc chắn về giá trị runtime.

### 3.1. Trả về kiểu con vẫn phải là kiểu tương thích

Hợp lệ:

```java
class Animal {}
class Dog extends Animal {}

class AnimalProvider {
    Animal get() { return new Animal(); }
}

class DogProvider extends AnimalProvider {
    @Override
    Dog get() { return new Dog(); }
}
```

Không hợp lệ khi phương thức cha trả `Dog` nhưng override trả `Cat`, dù cả hai đều kế thừa `Animal`:

```java
class Cat extends Animal {}

class OriginalDogProvider {
    Dog get() { return new Dog(); }
}

// Đoạn minh họa lỗi, không đưa vào chương trình biên dịch:
// class CatProvider extends OriginalDogProvider {
//     @Override
//     Cat get() { return new Cat(); } // Lỗi kiểu trả về không tương thích.
// }
```

Kiểu con cần tương thích với **kiểu trả về cụ thể của phương thức bị ghi đè**, không chỉ với một tổ tiên chung.

### 3.2. Trường hợp generic và raw type

Trong các API generic, Java Language Specification sử dụng khái niệm **return-type-substitutability**. Trường hợp tham chiếu đồng biến thông thường là kiểu trả về của phương thức con là kiểu con phù hợp của kiểu trả về ở phương thức cha sau khi áp dụng quy tắc thay thế kiểu cần thiết.

Quy tắc đầy đủ còn có những trường hợp tương thích phục vụ mã generic/raw type với cảnh báo `unchecked`. Đừng hiểu “kiểu trả về đồng biến” là một giấy phép để ép bất kỳ `List<A>` thành `List<B>`: generic Java thường **bất biến** theo tham số kiểu.

Ví dụ:

```java
import java.util.List;

class Names {
    List<CharSequence> getNames() {
        return java.util.Collections.emptyList();
    }
}

// Không hợp lệ nếu thay bằng một override trả List<String>:
// List<String> không phải kiểu con của List<CharSequence>.
```

Còn ví dụ sau là hợp lệ vì `ArrayList<String>` là kiểu con của `List<String>`:

```java
class StringNames {
    List<String> getNames() {
        return java.util.Collections.emptyList();
    }
}

class MutableStringNames extends StringNames {
    @Override
    java.util.ArrayList<String> getNames() {
        return new java.util.ArrayList<>();
    }
}
```

Khi phân tích generic override, hãy xem kiểu trả về **đầy đủ cùng tham số generic**, không chỉ tên raw class.

## 4. Giới hạn số một: kiểu nguyên thủy không hỗ trợ trả về đồng biến

Giả sử lớp cha khai báo:

```java
class Counter {
    int count() {
        return 10;
    }
}
```

Phương thức ghi đè phải tiếp tục khai báo **cùng kiểu nguyên thủy `int`**:

```java
class FixedCounter extends Counter {
    @Override
    int count() {
        return 20;
    }
}
```

Không được thay `int` bằng `long` dù Java cho phép chuyển `int` sang `long` khi gán giá trị hoặc truyền tham số:

```java
// Lỗi biên dịch: kiểu trả về long không tương thích với int.
//
// class LongCounter extends Counter {
//     @Override
//     long count() { return 20L; }
// }
```

Tương tự, không được dùng boxing để thay `int` thành `Integer`:

```java
// Lỗi biên dịch: kiểu trả về Integer không tương thích với int.
//
// class BoxedCounter extends Counter {
//     @Override
//     Integer count() { return Integer.valueOf(20); }
// }
```

### 4.1. Bảng phân biệt những chuyển đổi dễ nhầm

Giả sử phương thức cha có kiểu trả về trong cột đầu và phương thức con chỉ đổi **kiểu trả về**, giữ nguyên chữ ký cần thiết để override.

| Kiểu trả về lớp cha | Kiểu trả về lớp con | Hợp lệ? | Lý do |
| --- | --- | --- | --- |
| `int` | `int` | Có | Cùng kiểu nguyên thủy |
| `int` | `long` | Không | Widening primitive không phải covariant return |
| `long` | `int` | Không | Narrowing primitive cũng không áp dụng |
| `int` | `Integer` | Không | Boxing không tạo quan hệ return-type-substitutability |
| `Integer` | `int` | Không | Unboxing không áp dụng cho kiểu trả về override |
| `Number` | `Integer` | Có | `Integer` là kiểu con của `Number` |
| `Object` | `String` | Có | `String` là kiểu con của `Object` |
| `void` | `void` | Có | Cùng khai báo không trả giá trị |
| `void` | `String` | Không | Không thể thay phương thức `void` bằng phương thức trả giá trị |
| `Object` | `void` | Không | Không thể bỏ kết quả khi hợp đồng yêu cầu kiểu tham chiếu |

**Phân biệt lời gọi với ghi đè:** một phương thức khai báo trả `long` có thể `return` một biểu thức kiểu `int` nhờ widening primitive:

```java
static long widenedResult() {
    int value = 10;
    return value; // Hợp lệ trong câu lệnh return của chính phương thức này.
}
```

Điều đó **không** cho phép override phương thức khai báo `int` bằng một phương thức khai báo `long`. Chuyển đổi biểu thức trong `return` và tính hợp lệ của **kiểu trả về trong chữ ký override** là hai câu hỏi khác nhau.

Tương tự, phương thức khai báo trả `int` vẫn có thể unbox một giá trị `Integer` trong câu lệnh `return`, miễn kiểu trả về trên chữ ký override vẫn là `int`:

```java
class BoxedValueCounter extends Counter {
    @Override
    int count() {
        Integer boxed = Integer.valueOf(20);
        return boxed; // Unboxing trong biểu thức return, không đổi chữ ký.
    }
}
```

### 4.2. Các mảng vẫn là kiểu tham chiếu

Mảng Java là **đối tượng tham chiếu**, không phải kiểu nguyên thủy. Vì vậy một số kiểu trả về mảng có thể đồng biến:

```java
class BaseStore {
    Number[] values() {
        return new Number[] {1, 2};
    }
}

class IntegerStore extends BaseStore {
    @Override
    Integer[] values() {
        return new Integer[] {1, 2};
    }
}
```

`Integer[]` là kiểu con của `Number[]` theo quy tắc hiệp biến của **mảng tham chiếu**. Tuy nhiên, nếu dùng một tham chiếu `Number[]` để gán phần tử không tương thích vào mảng thực `Integer[]`, chương trình có thể ném `ArrayStoreException`:

```java
Number[] values = new Integer[] {1, 2};
// values[0] = 3.14; // ArrayStoreException khi chạy.
```

Ngược lại, `int[]` **không** là kiểu con của `long[]`; các phần tử nguyên thủy không tham gia hiệp biến mảng. Dù `int[]` là một đối tượng và có thể được trả về khi phương thức cha khai báo `Object`, điều đó không làm `int` trở thành kiểu con của `long`.

## 5. Giới hạn số hai: kiểm soát ngoại lệ checked trong throws

Phương thức override có thể **thu hẹp hoặc bỏ bớt** các ngoại lệ checked mà phương thức cha khai báo, nhưng không thể thêm ngoại lệ checked rộng hơn hoặc không liên quan.

Ví dụ:

```java
import java.io.FileNotFoundException;
import java.io.IOException;

class DocumentReader {
    Document read(String id) throws IOException {
        return new Document();
    }
}

class PdfReader extends DocumentReader {
    @Override
    PdfDocument read(String id) throws FileNotFoundException {
        if (id == null) {
            throw new FileNotFoundException("Thiếu id");
        }
        return new PdfDocument();
    }
}
```

Đây là một override hợp lệ ở cả **hai chiều hợp đồng**:

- `PdfDocument` là kiểu con của `Document` ⇒ kiểu trả về đồng biến.
- `FileNotFoundException` là kiểu con của `IOException` ⇒ ngoại lệ checked được khai báo hẹp hơn.

Điều này bảo vệ mã đang làm việc qua biến kiểu cha: mã có thể trông đợi `Document` và đã chuẩn bị xử lý `IOException`. Phương thức con không làm người gọi phải đối mặt với một loại ngoại lệ checked rộng hơn hợp đồng ban đầu.

### 5.1. Các biến thể throws hợp lệ và không hợp lệ

Giả sử:

```java
class BaseReader {
    Object load() throws IOException {
        return new Object();
    }
}
```

| Khai báo trong override | Hợp lệ? | Giải thích |
| --- | --- | --- |
| `String load() throws IOException` | Có | Trả `String`, giữ nguyên ngoại lệ checked |
| `String load() throws FileNotFoundException` | Có | Ngoại lệ checked hẹp hơn |
| `String load()` | Có | Không khai báo ngoại lệ checked |
| `String load() throws RuntimeException` | Có | Ngoại lệ unchecked không bị ràng buộc như checked |
| `String load() throws Exception` | Không | `Exception` rộng hơn `IOException` |
| `String load() throws java.sql.SQLException` | Không | Ngoại lệ checked không phải kiểu con của `IOException` |

Quy tắc cốt lõi ở đây xét **ngoại lệ checked** trong khai báo `throws`, không xét nội dung thông báo hoặc việc ngoại lệ có thực sự xảy ra trong mọi lần gọi hay không.

Một phương thức cha **không khai báo checked exception** thì phương thức con cũng không thể tự bổ sung một checked exception trong `throws`:

```java
class FastReader {
    String read() {
        return "ok";
    }
}

// Không hợp lệ:
// class RemoteReader extends FastReader {
//     @Override
//     String read() throws IOException { return "remote"; }
// }
```

Nếu phần cài đặt cần gọi thao tác có thể ném `IOException`, phải xử lý nó bên trong phương thức, chuyển nó thành một ngoại lệ unchecked phù hợp với hợp đồng (khi có lý do chính đáng), hoặc thiết kế lại giao diện gốc nếu có quyền thay đổi API. Không thêm một checked exception chỉ ở override.

### 5.2. Ngoại lệ unchecked không bị giới hạn tương tự

`RuntimeException` và các lớp con của nó là ngoại lệ unchecked; tương tự với `Error` và các lớp con. Chúng có thể xuất hiện trong khai báo `throws` của override ngay cả khi lớp cha không khai báo:

```java
class StrictReader extends FastReader {
    @Override
    String read() throws IllegalStateException {
        throw new IllegalStateException("Nguồn chưa sẵn sàng");
    }
}
```

Việc được phép **không có nghĩa nên ném unchecked exception tùy tiện**. Cần phân biệt lỗi lập trình, trạng thái bất hợp lệ và lỗi có thể phục hồi; ghi rõ hợp đồng ngoại lệ trong tài liệu API và kiểm thử những trường hợp quan trọng.

### 5.3. Ngoại lệ checked nhiều loại

Một phương thức cha có thể khai báo nhiều ngoại lệ checked:

```java
import java.io.IOException;
import java.text.ParseException;

class Importer {
    Object importData() throws IOException, ParseException {
        return new Object();
    }
}
```

Một override có thể tiếp tục khai báo một nhóm ngoại lệ checked tương thích với các loại đã được cho phép, ví dụ:

```java
class CsvImporter extends Importer {
    @Override
    String importData() throws java.io.FileNotFoundException {
        return "ok";
    }
}
```

`FileNotFoundException` là kiểu con của `IOException`, nên việc không khai báo thêm `ParseException` vẫn hợp lệ. Nhưng khai báo `SQLException` làm ngoại lệ checked mới, không liên quan, sẽ bị từ chối.

Khi có các biến kiểu, khai báo generic và quan hệ kế thừa phức tạp, JLS áp dụng quy tắc về *erasure*, biến kiểu và khả năng thay thế ngoại lệ. Đối với API thông thường, nguyên tắc thực hành vẫn là: **mọi checked exception mới ở override phải phù hợp với một ngoại lệ checked mà hợp đồng bị ghi đè cho phép**.

## 6. Hai quy tắc kiểm tra độc lập

Kiểu trả về và `throws` là **hai điều kiện được xét riêng**. Thỏa một điều kiện không tự động thỏa điều kiện kia.

Giả sử:

```java
class BaseService {
    Number execute() throws IOException {
        return 1;
    }
}
```

Các khai báo sau cho thấy điểm khác nhau:

```java
class GoodService extends BaseService {
    @Override
    Integer execute() throws java.io.FileNotFoundException {
        return 2;
    }
}

// Sai throws:
// class BadThrowsService extends BaseService {
//     @Override
//     Integer execute() throws Exception { return 2; }
// }

// Sai return:
// class BadReturnService extends BaseService {
//     @Override
//     String execute() throws java.io.FileNotFoundException { return "x"; }
// }
```

`BadThrowsService` có kiểu trả về hợp lệ nhưng ngoại lệ checked không hợp lệ. `BadReturnService` có ngoại lệ checked hẹp hơn nhưng `String` không phải kiểu con của `Number`.

Đặc biệt, từ khóa `throws` **không ảnh hưởng tới việc xác định phương thức overload**; hai phương thức có cùng tên và danh sách tham số không thể cùng tồn tại trong một lớp chỉ vì khai báo ngoại lệ khác nhau:

```java
// Không thể đồng thời định nghĩa:
// Object execute() throws IOException;
// Object execute() throws ParseException;
// Cùng chữ ký execute().
```

## 7. Ví dụ Java đầy đủ: kiểu trả về và ngoại lệ theo kiểu tĩnh

Tạo tệp `CovariantReturnThrowsDemo.java`. Chương trình sau dùng các tính năng Java 5 còn phù hợp với Java hiện đại, không phụ thuộc thư viện ngoài:

```java
import java.io.FileNotFoundException;
import java.io.IOException;

public class CovariantReturnThrowsDemo {

    static class Document {
        private final String id;

        Document(String id) {
            this.id = id;
        }

        String getId() {
            return id;
        }
    }

    static final class PdfDocument extends Document {
        PdfDocument(String id) {
            super(id);
        }

        String render() {
            return "PDF:" + getId();
        }
    }

    static class Repository {
        Document find(String id) throws IOException {
            if (id == null) {
                throw new IOException("Thiếu id");
            }
            return new Document(id);
        }
    }

    static final class PdfRepository extends Repository {
        @Override
        PdfDocument find(String id) throws FileNotFoundException {
            if (id == null || id.length() == 0) {
                throw new FileNotFoundException("Không tìm thấy id");
            }
            return new PdfDocument(id);
        }
    }

    public static void main(String[] args) {
        PdfRepository specific = new PdfRepository();
        Repository general = specific;

        try {
            // Dựa trên Repository: kiểu biên dịch là Document,
            // checked exception được công bố là IOException.
            Document result = general.find("doc-1");
            System.out.println("general=" + result.getClass().getSimpleName());
        } catch (IOException ex) {
            System.out.println("generalError=" + ex.getClass().getSimpleName());
        }

        try {
            // Dựa trên PdfRepository: kiểu biên dịch là PdfDocument,
            // checked exception được công bố là FileNotFoundException.
            PdfDocument result = specific.find("doc-2");
            System.out.println("specific=" + result.render());
        } catch (FileNotFoundException ex) {
            System.out.println("specificError=" + ex.getClass().getSimpleName());
        }

        try {
            specific.find("");
        } catch (FileNotFoundException ex) {
            System.out.println("missing=" + ex.getClass().getSimpleName());
        }
    }
}
```

Chạy:

```bash
javac CovariantReturnThrowsDemo.java
java CovariantReturnThrowsDemo
```

Kết quả dự kiến:

```text
general=PdfDocument
specific=PDF:doc-2
missing=FileNotFoundException
```

**Giải thích chính xác:**

1. `general` có kiểu tĩnh `Repository` nên `general.find(...)` có kiểu kết quả được trình biên dịch biết là `Document`, và nơi gọi phải tính đến `IOException`.
2. Đối tượng receiver thực sự là `PdfRepository` nên phần cài đặt của `PdfRepository.find(...)` chạy ở runtime và tạo `PdfDocument`.
3. `specific` có kiểu tĩnh `PdfRepository` nên người gọi sử dụng trực tiếp `PdfDocument.render()`, đồng thời hợp đồng `throws` nhìn thấy chỉ còn `FileNotFoundException`.
4. Khi `id` rỗng, phương thức con ném một checked exception hẹp hơn ngoại lệ mà lớp cha đã khai báo.
5. Nếu biến `general` được dùng để gọi phương thức và không bắt hoặc khai báo `IOException`, trình biên dịch vẫn có thể báo lỗi, dù runtime chắc chắn là một `PdfRepository` ở ví dụ này.

Vì vậy, **chữ ký nhìn thấy khi biên dịch** và **triển khai thực tế được gọi khi chạy** phải được phân tích riêng.

## 8. Trường hợp giao diện và nhiều hợp đồng cùng tên

Quy tắc tương tự áp dụng khi một lớp hiện thực (*implements*) giao diện. Trong Java, phương thức hiện thực giao diện thường phải là `public` vì phương thức giao diện thông thường được công bố công khai.

```java
import java.io.FileNotFoundException;
import java.io.IOException;

interface GeneralLookup {
    Number lookup() throws IOException;
}

interface SpecificLookup {
    Integer lookup() throws FileNotFoundException;
}

final class CombinedLookup implements GeneralLookup, SpecificLookup {
    @Override
    public Integer lookup() throws FileNotFoundException {
        return 100;
    }
}
```

`CombinedLookup.lookup()` đáp ứng được hai hợp đồng:

- `Integer` có thể dùng thay `Number`, đồng thời khớp chính xác kiểu `Integer`.
- `FileNotFoundException` là ngoại lệ checked phù hợp với khai báo `IOException` ở `GeneralLookup` và khớp khai báo của `SpecificLookup`.

Ngược lại, khai báo `throws IOException` cho phương thức `CombinedLookup.lookup()` sẽ không phù hợp với hợp đồng hẹp hơn của `SpecificLookup`. Khi hiện thực nhiều interface có phương thức tương ứng, override phải đồng thời đáp ứng **mọi hợp đồng được kế thừa**, không chỉ một interface mà ta tình cờ nhìn thấy trước.

Cũng không thể kết hợp hai kiểu trả về tham chiếu **không thể thay thế cho nhau** thành một phương thức override hợp lệ chỉ bằng cách thêm ngoại lệ hoặc ép kiểu trong thân phương thức. Cần điều chỉnh thiết kế giao diện nếu chúng yêu cầu hai hợp đồng mâu thuẫn.

## 9. Liên hệ với generic, bridge methods và tương thích API

### 9.1. Generic có thể giúp giữ kiểu trả về cụ thể

Ví dụ:

```java
import java.io.IOException;

interface Factory<T> {
    T create() throws IOException;
}

final class User {
    final String name;

    User(String name) {
        this.name = name;
    }
}

final class UserFactory implements Factory<User> {
    @Override
    public User create() {
        return new User("Lan");
    }
}
```

Với `Factory<User>`, kiểu trả về hợp đồng sau khi thay thế `T` là `User`. Phần cài đặt `create()` trả `User` và không cần khai báo ngoại lệ checked nào. Trong mã thực tế, generic thường giúp các API factory hoặc repository giữ kiểu dữ liệu mà nơi gọi mong muốn.

Không nên nhầm điều này với việc generic type argument luôn tồn tại trong mỗi instance lúc chạy: Java vẫn có type erasure và trình biên dịch có thể phát sinh mã phụ trợ để bảo đảm lời gọi tương thích.

### 9.2. Vì sao đôi khi Reflection thấy bridge method?

Khi một phương thức override thay đổi kiểu trả về tham chiếu, chữ ký nhị phân ở JVM có thể cần tương thích với những lời gọi được biên dịch theo kiểu cha. Trình biên dịch Java có thể sinh **bridge method** (*synthetic method*) để duy trì hành vi override sau erasure hoặc khi kiểu trả về đồng biến.

Ví dụ `Base.value(): Number` và `Derived.value(): Integer` ở trên có thể dẫn đến bridge trong tệp `.class` của `Derived`. Khi quét `Class.getDeclaredMethods()` trong công cụ reflection, nên chú ý `Method.isBridge()` và `Method.isSynthetic()` để không coi phương thức sinh bởi trình biên dịch là một API nghiệp vụ độc lập.

Bridge method không cho phép lập trình viên tự viết hai overload Java chỉ khác kiểu trả về. Đây là chi tiết hỗ trợ tương thích khi biên dịch, không phải một dạng overloading mới.

### 9.3. Sửa hợp đồng của lớp cha là thay đổi có ảnh hưởng

Nếu sửa một phương thức cha từ trả `Document` thành trả `PdfDocument`, hoặc từ `throws IOException` sang một khai báo khác, mã nguồn của các lớp con và nơi gọi có thể cần biên dịch lại, cập nhật xử lý ngoại lệ hoặc sửa cách dùng kết quả.

Khi phát triển thư viện, phải xem xét cả **tương thích mã nguồn** và **tương thích nhị phân**, đặc biệt nếu có plugin hoặc thành phần được biên dịch ở thời điểm khác nhau. Đừng coi thay đổi chữ ký là an toàn chỉ vì các kiểu trông gần nhau trong cây kế thừa.

## 10. Các lỗi thường gặp và cách sửa

| Lỗi | Triệu chứng | Cách xử lý |
| --- | --- | --- |
| Override `int` bằng `long` | Lỗi kiểu trả về không tương thích | Giữ `int`, hoặc thay đổi hợp đồng cha khi thực sự cần |
| Override `int` bằng `Integer` | Lỗi dù boxing thường dùng trong biểu thức | Giữ cùng kiểu primitive trong chữ ký |
| Override `void` bằng `String` | Lỗi kiểu trả về | Dùng cùng `void` hoặc thiết kế API khác |
| Override `List<Number>` bằng `List<Integer>` | Lỗi do generic bất biến | Dùng kiểu trả về phù hợp với hợp đồng hoặc thiết kế generic thích hợp |
| Lớp cha `throws IOException`, lớp con `throws Exception` | Lỗi mở rộng checked exception | Giữ `IOException` hoặc thu hẹp bằng subtype |
| Lớp cha không khai báo checked, lớp con thêm `IOException` | Lỗi checked exception không được cho phép | Bắt/xử lý bên trong hoặc đổi hợp đồng gốc |
| Bắt chỉ `FileNotFoundException` khi gọi qua `Repository` | Chưa xử lý hết `IOException` theo kiểu tĩnh | Bắt/khai báo `IOException` cho lời gọi qua kiểu cha |
| Coi `throws` là một phần để phân biệt overload | Lỗi khai báo trùng chữ ký | Đặt tên phương thức khác hoặc thay danh sách tham số |
| Quên `@Override` | Có thể vô tình tạo overload thay vì override | Thêm `@Override` trên phương thức dự định ghi đè |

### 10.1. Kỹ thuật kiểm tra lỗi theo thứ tự

Khi một override báo lỗi, hãy kiểm tra:

1. **Phương thức cần ghi đè có tồn tại không?** Xem tên, tham số, quan hệ kế thừa và phạm vi truy cập.
2. **Kiểu trả về là primitive, `void` hay reference?** Primitive/`void` phải trùng chính xác; reference cần thỏa quy tắc return-type-substitutability.
3. **Nếu là generic, các type argument có tương thích không?** Không suy từ raw class rằng mọi tham số kiểu đều tương thích.
4. **Có thêm checked exception nào không?** So từng ngoại lệ checked với hợp đồng của phương thức bị ghi đè.
5. **Có nhiều interface/lớp cha liên quan không?** Cần thỏa toàn bộ các hợp đồng được kế thừa.
6. **Nơi gọi dùng biến kiểu gì?** Kiểu trả về và ngoại lệ checked nhìn thấy từ một lời gọi được quyết định theo khai báo có thể truy cập ở kiểu tĩnh.

## 11. Bài tập tự kiểm tra

Cho các khai báo:

```java
import java.io.IOException;
import java.io.FileNotFoundException;

class Result {}
class DetailedResult extends Result {}

class BaseProcessor {
    Result run() throws IOException {
        return new Result();
    }

    int count() {
        return 0;
    }

    void reset() {
    }
}
```

Hãy xác định từng override sau có hợp lệ hay không. Mỗi ví dụ giả sử là một lớp con **riêng** của `BaseProcessor`:

```java
// (1)
@Override
DetailedResult run() throws FileNotFoundException {
    return new DetailedResult();
}

// (2)
@Override
DetailedResult run() throws Exception {
    return new DetailedResult();
}

// (3)
@Override
String run() throws IOException {
    return "ok";
}

// (4)
@Override
long count() {
    return 1L;
}

// (5)
@Override
Integer count() {
    return Integer.valueOf(1);
}

// (6)
@Override
void reset() {
}

// (7)
@Override
String reset() {
    return "done";
}

// (8)
@Override
DetailedResult run() {
    return new DetailedResult();
}
```

**Câu hỏi thêm:** với một biến `BaseProcessor processor` đang tham chiếu tới một đối tượng con có override (1), nếu gọi `processor.run()` thì kiểu kết quả tại thời điểm biên dịch là gì và phải xử lý ngoại lệ checked nào?

**Đáp án:**

1. **Hợp lệ.** `DetailedResult` là subtype của `Result`, `FileNotFoundException` là subtype của `IOException`.
2. **Không hợp lệ.** Kiểu trả về đúng nhưng `Exception` rộng hơn `IOException`.
3. **Không hợp lệ.** `String` không phải subtype của `Result`; ngoại lệ không cứu được sai kiểu trả về.
4. **Không hợp lệ.** `int` không thể được thay bằng `long` trong kiểu trả về override.
5. **Không hợp lệ.** Không dùng boxing để đổi `int` sang `Integer` trong chữ ký override.
6. **Hợp lệ.** `void` được giữ nguyên, không thêm checked exception.
7. **Không hợp lệ.** Không thể đổi `void` sang `String` trong override.
8. **Hợp lệ.** Kiểu trả về cụ thể hơn và không khai báo checked exception nào.

Với lời gọi `processor.run()`, trình biên dịch vẫn xem kiểu kết quả là `Result` và ngoại lệ checked có thể phải xử lý là `IOException`, vì receiver có kiểu tĩnh `BaseProcessor`.

## 12. Nguồn tham khảo

- [JLS 8.4.5 — Method Result](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.5): kiểu trả về và khái niệm return-type-substitutability.
- [JLS 8.4.6 — Method Throws](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.6): khai báo ngoại lệ trong phương thức.
- [JLS 8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3): điều kiện kiểu trả về và ngoại lệ checked khi override.
- [JLS 9.4.1 — Inheritance and Overriding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.4.1): hợp đồng phương thức interface và điều kiện khi kế thừa.
- [Java SE API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `isBridge()` và `isSynthetic()` khi phân tích các phương thức reflection.

**Ghi nhớ:** kiểu trả về đồng biến áp dụng cho **kiểu tham chiếu tương thích**, không phải phép widening primitive hoặc boxing/unboxing. `void` phải được giữ nguyên khi override. Với ngoại lệ checked, phương thức con chỉ được giữ nguyên, thu hẹp hoặc bỏ khai báo so với hợp đồng cha; ngoại lệ unchecked không bị ràng buộc tương tự. Kiểm tra cả kiểu trả về và `throws`, vì hai điều kiện độc lập quyết định override có hợp lệ hay không.
