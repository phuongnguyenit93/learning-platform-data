# Đồ thị lời gọi và các đích có thể được thực thi

Khi đọc câu lệnh Java `processor.process(input)`, ta biết chương trình có một **lời gọi phương thức**, nhưng chưa chắc biết phương thức **của lớp nào** sẽ chạy lúc thực thi. Nếu `processor` có kiểu interface, nó có thể tham chiếu nhiều đối tượng hiện thực interface ấy. Trong chương trình lớn, lớp cụ thể còn có thể được chọn bởi dependency injection, factory, callback hoặc reflection.

**Đồ thị lời gọi** (*call graph*) giúp static analyzer mô hình hóa quan hệ đó: từ một **vị trí gọi** (*call site*), những **phương thức đích khả dĩ** (*possible callees/targets*) nào có thể được gọi? Đây là nền tảng của **phân tích liên phương thức** (*interprocedural analysis*), cho phép kiểm tra nullness, taint, lỗi tài nguyên và lộ trình ngoại lệ qua nhiều phương thức thay vì chỉ xem từng hàm riêng lẻ.

Bài này thuộc chương **Liên phương thức** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là ý nghĩa của cạnh call graph, cách Java chọn đích của lời gọi, các thuật toán dựng đồ thị từ mã nguồn hoặc JVM bytecode, giới hạn của phép xấp xỉ và cách đọc cảnh báo trong IDE, build và CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **caller**, **callee**, **call site**, **entry point**, **reachable method** và cạnh đồ thị.
2. Phân biệt đích gọi được xác định tĩnh với đích phụ thuộc kiểu runtime của receiver; nhận ra `invokestatic`, `invokespecial`, `invokevirtual`, `invokeinterface` và `invokedynamic` trong JVM bytecode.
3. Vẽ call graph với nhiều triển khai của một interface và phân biệt **cạnh có thể thực thi** với **cạnh chắc chắn thực thi**.
4. Giải thích mức xấp xỉ của **Class Hierarchy Analysis (CHA)**, **Rapid Type Analysis (RTA)** và **points-to analysis**.
5. Hiểu vì sao thiếu entry point, dependency, reflection, callback hoặc dynamic loading có thể làm đồ thị thiếu đích; trong khi phân tích quá rộng tạo đường đi giả.
6. Dùng call graph cùng CFG và phân tích luồng dữ liệu để điều tra một cảnh báo Java xuyên qua nhiều phương thức.

## 1. Đồ thị lời gọi là gì?

Trong dạng cơ bản, một call graph là đồ thị có hướng `G = (V, E)`, với:

- **Đỉnh `V`:** các phương thức mà bộ phân tích xét đến, thường được định danh bằng lớp sở hữu và chữ ký phương thức.
- **Cạnh `A → B`:** có ít nhất một vị trí gọi bên trong phương thức `A` mà bộ phân tích cho rằng **có thể chuyển điều khiển sang** phương thức `B`.
- **Call site:** vị trí cụ thể trong `A` gây ra cạnh, chẳng hạn dòng `service.execute(request)`.
- **Entry point:** vị trí khởi đầu mà công cụ giả định có thể được hệ thống gọi, chẳng hạn `main`, test method, HTTP handler hoặc framework callback.
- **Reachability:** một phương thức nằm trong phần đồ thị có thể đi đến từ các entry point đã chọn theo những cạnh mà bộ phân tích xây dựng.

Ví dụ:

```java
class Calculator {
    static int twice(int n) {
        return multiply(n, 2);
    }

    static int multiply(int a, int b) {
        return a * b;
    }

    static void run() {
        System.out.println(twice(4));
    }
}
```

Nếu `run` là entry point đang xét, có thể hình dung:

```text
Calculator.run()
  ├──> Calculator.twice(int)
  │       └──> Calculator.multiply(int,int)
  └──> java.io.PrintStream.println(int)
```

Phương thức `run` gọi `twice` và `println`; `twice` gọi `multiply`. Cạnh của `run` đến `multiply` **không phải cạnh lời gọi trực tiếp**, dù `multiply` **có thể đạt tới gián tiếp** từ `run`.

### 1.1. Một cạnh là một khả năng, không phải một sự kiện đã xảy ra

Cùng một chương trình có thể không gọi bất kỳ phương thức nào ở một call site trong một lần chạy cụ thể, vì có nhánh `if`, ngoại lệ, vòng lặp không chạy hoặc chương trình kết thúc sớm.

```java
static void maybeRun(boolean enabled) {
    if (enabled) {
        doWork();
    }
}
```

Call graph có thể chứa `maybeRun → doWork` dù `doWork` **không chạy** khi `enabled == false`. Đồ thị tĩnh cũng không cho biết số lần gọi, thứ tự các lời gọi, đầu vào cụ thể hay lời gọi có hoàn tất bình thường không.

**Cần tách ba câu hỏi:**

| Câu hỏi | Công cụ phù hợp | Ý nghĩa |
|---|---|---|
| Phương thức nào **có thể là đích** của call site? | Call graph, giải quyết dynamic dispatch | Tập ứng viên callee |
| Đường điều khiển có **đi tới call site** không? | CFG, path-sensitive analysis | Khả đạt của vị trí gọi |
| Lời gọi đó có **xảy ra trong một lần chạy cụ thể** không? | Ngữ nghĩa thực thi; tracing hoặc kiểm thử với đầu vào cụ thể | Sự kiện runtime thực tế |

Call graph thường là một **xấp xỉ bảo thủ** cho các đích gọi: nó có thể chứa đích thực tế không bao giờ được chọn. Không nên coi mọi cạnh đều là một lời gọi chắc chắn xảy ra.

### 1.2. Đồ thị theo phương thức hay theo call site?

Bản đơn giản dùng đỉnh `Method` và cạnh `caller → callee`. Nhưng hai call site khác nhau trong cùng một phương thức có thể có **tập đích khác nhau**:

```java
static void serve(Task first, Task second) {
    first.execute();   // Call site S1
    second.execute();  // Call site S2
}
```

Nếu chỉ lưu cạnh mà không lưu call site, ta có thể mất thông tin quan trọng: `S1` chỉ gọi một implementation còn `S2` gọi implementation khác. Một analyzer thực tế thường lưu quan hệ **(caller, call site, target)**; kết quả có thể được chiếu về đồ thị phương thức để dễ quan sát.

Trong phân tích **context-sensitive**, một phương thức còn có thể được tách thành nhiều nút có cùng mã nguồn nhưng **ngữ cảnh gọi** khác nhau. Điều này giúp phân biệt các đường dữ liệu vốn bị trộn trong call graph chỉ dùng một nút cho mỗi phương thức.

## 2. Java quyết định phương thức nào được gọi như thế nào?

Cần phân biệt **phân giải tên và chữ ký lúc biên dịch** với **chọn implementation lúc chạy**. Hai đoạn mã có cùng tên phương thức nhưng khác tham số, hoặc cùng chữ ký ở các lớp kế thừa, không nhất thiết có cùng cách chọn đích.

| Trường hợp Java | Ví dụ | Cách chọn đích quan trọng |
|---|---|---|
| Phương thức `static` | `Math.abs(n)` | Lời gọi gắn với phương thức static đã phân giải; không dynamic dispatch theo đối tượng |
| Constructor | `new Worker()` | Constructor của lớp được chỉ định và chuỗi khởi tạo tương ứng |
| Gọi `super` | `super.render()` | Không dispatch như lời gọi virtual thông thường trên kiểu runtime của `this` |
| Phương thức `private` | `this.helper()` trong lớp | Không thể bị override theo nghĩa dispatch virtual của Java |
| Phương thức instance có thể override | `animal.speak()` | Đích phụ thuộc lớp runtime của receiver |
| Gọi qua interface | `service.execute()` | Implementation thực tế phụ thuộc đối tượng receiver |
| Lambda/method reference | `callback.run()` | Có thể liên quan đối tượng hàm sinh ra từ `invokedynamic` và đích thông qua interface |
| Reflection/proxy | `method.invoke(target)` | Đích thực tế phụ thuộc metadata và đối tượng runtime, thường cần mô hình bổ sung |

### 2.1. Overloading và overriding không giống nhau

**Overloading** chọn phương thức theo kiểu tĩnh, tên và danh sách tham số tại lúc biên dịch (trong phạm vi các quy tắc overload của Java):

```java
class Printer {
    static void print(Object x) { System.out.println("Object"); }
    static void print(String x) { System.out.println("String"); }

    static void example() {
        Object value = "hello";
        print(value);             // Chọn print(Object), không phải print(String).
    }
}
```

**Overriding** cho phép lớp con thay thế implementation của một phương thức instance có thể override; đích phụ thuộc kiểu runtime:

```java
class Animal {
    String speak() { return "animal"; }
}

class Dog extends Animal {
    @Override String speak() { return "dog"; }
}

class Example {
    static String say(Animal a) {
        return a.speak(); // Nếu a là Dog, gọi Dog.speak().
    }
}
```

Nếu `a == null`, lời gọi instance có thể ném `NullPointerException` thay vì chạy một trong hai implementation. Call graph mô tả các **đích phương thức nếu dispatch xảy ra**; phân tích ngoại lệ và tính khả đạt cần được xử lý riêng.

### 2.2. Vai trò của JVM bytecode

Khi dùng `javap -c`, những instruction sau giúp nhận dạng kiểu gọi:

| Bytecode | Ý nghĩa thông thường | Hệ quả khi dựng call graph |
|---|---|---|
| `invokestatic` | Gọi phương thức static | Đích được định danh theo constant pool và resolution; vẫn có thể có tác động khởi tạo lớp |
| `invokespecial` | Constructor, lời gọi `super` và một số lời gọi đặc biệt | Có quy tắc resolution riêng; thường có đích cụ thể theo ngữ nghĩa JVM |
| `invokevirtual` | Gọi phương thức instance trên class | Có thể dispatch tới override của subclass |
| `invokeinterface` | Gọi qua interface | Tập đích phụ thuộc những implementation có thể làm receiver |
| `invokedynamic` | Điểm gọi được liên kết qua bootstrap method | Dùng với nhiều cơ chế, gồm lambda/method reference; không thể suy từ tên opcode ra một callee duy nhất |

Các instruction này không tự liệt kê đầy đủ mọi phương thức có thể được thực thi ở runtime. Chẳng hạn `invokeinterface TextProcessor.process` trong bytecode chứa tên/chữ ký interface method; analyzer vẫn phải tìm lớp receiver có thể xuất hiện và implementation tương ứng. Lời gọi `invokedynamic` còn phụ thuộc bootstrap và cơ chế liên kết.

**Cảnh báo về lời gọi có tác dụng phụ:** đối với lời gọi instance thông thường, Java đánh giá biểu thức receiver và các đối số theo thứ tự quy định; nếu xảy ra ngoại lệ trong quá trình đánh giá, callee có thể chưa được gọi. Không nên dùng một cạnh call graph để kết luận “mọi tác dụng phụ trong callee đã xảy ra”.

## 3. Ví dụ xuyên suốt: một call site, ba ứng viên

Đoạn sau có thể đặt trong file `Example.java`; các kiểu là package-private nên không cần tách thành nhiều file:

```java
interface TextProcessor {
    String process(String input);
}

final class RawProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input.trim(); // Có thể ném NPE nếu input == null.
    }
}

final class DefensiveProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input == null ? "" : input.trim();
    }
}

final class LegacyProcessor implements TextProcessor {
    @Override
    public String process(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}

final class Example {
    static String run(boolean defensive, String input) {
        TextProcessor processor =
            defensive ? new DefensiveProcessor() : new RawProcessor();

        return processor.process(input); // Call site S.
    }
}
```

Ở call site `S`, **kiểu tĩnh** của `processor` là `TextProcessor`. Nhưng tùy `defensive`:

- Nếu `defensive == true`, receiver thực sự là `DefensiveProcessor` và callee là `DefensiveProcessor.process(String)`.
- Nếu `defensive == false`, receiver thực sự là `RawProcessor` và callee là `RawProcessor.process(String)`.
- `LegacyProcessor` có cùng interface nhưng **không được tạo** trong đoạn `run`. Chỉ nhìn quan hệ interface/implementation có thể vẫn đưa nó vào tập đích; phân tích luồng đối tượng chính xác hơn có thể loại nó trong bối cảnh này.

### 3.1. Các đích ở từng lần chạy

| Input `defensive` | Input `input` | Đích được gọi | Kết quả / ngoại lệ |
|---|---|---|---|
| `true` | `null` | `DefensiveProcessor.process` | Trả `""` |
| `true` | `" a "` | `DefensiveProcessor.process` | Trả `"a"` |
| `false` | `null` | `RawProcessor.process` | Ném `NullPointerException` tại `trim()` |
| `false` | `" a "` | `RawProcessor.process` | Trả `"a"` |

Bảng mô tả hành vi cho **những đường đi qua `run` trong đoạn mã này**, không phải mọi đường gọi tới `TextProcessor.process` trong một ứng dụng có thể mở rộng. Nó cũng giả định việc tạo đối tượng hoàn tất bình thường.

### 3.2. Biểu diễn các tập đích có thể có

Một đồ thị dựa trên **mọi lớp thực thi interface đã biết** có thể vẽ:

```text
                    Example.run(boolean,String)
                           call site S
                       /        |         \
                      v         v          v
                 RawProcessor  Defensive   LegacyProcessor
                   .process     .process      .process
```

Đây là **ứng viên theo phân cấp kiểu** chứ không nhất thiết là đồ thị cuối của mọi thuật toán. Nếu analyzer chứng minh receiver tại `S` chỉ được khởi tạo ở hai nhánh của toán tử `?:`, đồ thị có thể hẹp hơn:

```text
                    Example.run(boolean,String)
                           call site S
                         /           \
                        v             v
                  RawProcessor   DefensiveProcessor
                    .process         .process
```

Không có cạnh tới `LegacyProcessor.process` trong đồ thị hẹp này vì không có đường nào của `run` tạo một đối tượng `LegacyProcessor`. Tuy vậy, nếu analyzer theo mô hình open-world hoặc coi `processor` có thể bị thay bởi giá trị từ framework/ngoài phạm vi, nó cần giả định khác.

### 3.3. Cạnh tồn tại không có nghĩa cả hai callee cùng chạy

Trong **một lần gọi** `Example.run`, phép toán `?:` chỉ chọn một nhánh và tạo một processor. Chỉ có **một** lời gọi `process` trong method. Vì vậy, không có lần gọi đơn lẻ nào thực hiện cả `RawProcessor.process` và `DefensiveProcessor.process` tại `S`.

Đồ thị có **hai cạnh may-call** nghĩa là: **tồn tại đầu vào** chọn đích này và **tồn tại đầu vào khác** chọn đích kia. Nó không khẳng định hai đích cùng xảy ra trong một đường chạy.

Điểm này đặc biệt quan trọng với cảnh báo bảo mật: nếu analyzer gộp kết quả của các callee mà không giữ điều kiện `defensive`, nó có thể báo một khả năng nguy hiểm ở mọi ngữ cảnh dù thực tế chỉ nhánh `false` mới đi tới `RawProcessor`.

## 4. Các thuật toán xác định tập đích: CHA, RTA và points-to

Dựng call graph là bài toán **phân giải các call site**. Không có một thuật toán duy nhất luôn vừa nhanh vừa chính xác. Ba họ kỹ thuật phổ biến:

### 4.1. Class Hierarchy Analysis (CHA)

**CHA** dùng phân cấp lớp/interface và chữ ký phương thức. Với một call site virtual hoặc interface, nó tìm những implementation có thể dispatch tương thích với **kiểu receiver** và thông tin phân cấp đã biết.

Đối với `processor.process(input)`, nếu trong tập class được phân tích có `RawProcessor`, `DefensiveProcessor` và `LegacyProcessor` cùng implement `TextProcessor`, CHA theo phân cấp kiểu đơn thuần có thể giữ **cả ba**.

**Ưu điểm:** tương đối nhanh, dễ triển khai, không cần theo dõi mọi phép gán đối tượng. **Hạn chế:** có thể thêm nhiều cạnh không khả thi vì lớp tương thích kiểu nhưng không có đối tượng nào của lớp ấy tới call site.

### 4.2. Rapid Type Analysis (RTA)

**RTA** kết hợp phân cấp kiểu với thông tin **những lớp nào được cấp phát** trong phần chương trình có thể đạt tới từ entry point. Các lớp được cấp phát tạo điều kiện cho việc dispatch tới implementation của chúng.

Trong ví dụ, nếu entry point chỉ xét `Example.run`, không có allocation nào tạo `LegacyProcessor` trong các phương thức có thể đạt tới, một RTA thông thường có thể loại `LegacyProcessor.process`. Tuy nhiên RTA kiểu toàn chương trình không nhất thiết phân biệt **đối tượng nào chảy đến call site nào**: một lớp được cấp phát ở một phương thức khác có thể khiến nó trở thành ứng viên rộng hơn thực tế.

**Giới hạn cần nói rõ:** RTA giả định mô hình entry point, cấp phát và tập class được xét là phù hợp. Reflection, dynamic class loading, framework allocation hoặc native code có thể khiến việc chỉ nhìn lệnh `new` trong chương trình đã biết **bỏ sót** lớp xuất hiện thật.

### 4.3. Points-to analysis

**Points-to analysis** suy luận một biến/reference hoặc vị trí heap **có thể trỏ tới các đối tượng trừu tượng nào**. Bộ phân tích có thể gắn đối tượng với allocation site, context hoặc một abstraction phù hợp.

Ở call site `S` trong ví dụ:

```text
pointsTo(processor, S) =
    { allocation@new DefensiveProcessor(),
      allocation@new RawProcessor() }

dispatch mỗi đối tượng trừu tượng qua TextProcessor.process
    -> DefensiveProcessor.process(String)
    -> RawProcessor.process(String)
```

Nếu points-to đủ chính xác, nó loại đích `LegacyProcessor` ngay cả khi lớp ấy được cấp phát ở một vị trí khác mà đối tượng không bao giờ chảy đến `S`. Ngoài việc dựng đồ thị, points-to còn hỗ trợ phân tích **alias**, field/heap và luồng dữ liệu qua lời gọi.

**Chi phí:** số lượng đối tượng trừu tượng, call site và ngữ cảnh có thể rất lớn; để giảm thời gian và bộ nhớ, công cụ có thể dùng mô hình context-insensitive hoặc hợp nhiều allocation site, làm tăng false positive.

### 4.4. So sánh theo cùng một ví dụ

| Kỹ thuật | Thông tin dùng | Tập đích điển hình ở `S` | Khả năng dư cạnh |
|---|---|---|---|
| CHA | Kiểu khai báo `TextProcessor` và class hierarchy | `Raw`, `Defensive`, `Legacy` | Cao nếu có nhiều implementation |
| RTA | CHA và tập lớp đã được cấp phát trong phần reachable | `Raw`, `Defensive` theo ví dụ khép kín | Có thể vẫn dư do không theo dõi dòng đối tượng tại từng call site |
| Points-to | Các đối tượng trừu tượng có thể đến receiver ở `S` | `Raw`, `Defensive` | Phụ thuộc alias, context, flow, heap abstraction |
| Path/context-sensitive analysis bổ sung | Điều kiện nhánh, ngữ cảnh caller, loại receiver trên từng đường | Có thể biết riêng đích ứng với `defensive = true/false` | Thường ít hơn nhưng tốn chi phí hơn |

Đây là **kết quả minh họa theo giả định** về entry point và tập class. Không phải mọi tool được gọi là “CHA”, “RTA” hay “points-to” đều dùng cùng quy tắc xử lý interface, default method, reflection hoặc thư viện ngoài.

## 5. Dựng call graph là một phép tính lặp

Call graph không phải lúc nào cũng được xác định trong một lượt quét. Với RTA, tập phương thức reachable quyết định **những allocation nào có thể xảy ra**, và các allocation mới lại quyết định **đích của call site virtual**, từ đó có thêm phương thức reachable.

Luồng khái niệm:

```text
1. Bắt đầu bằng tập entry point.
2. Duyệt các phương thức hiện reachable.
3. Ghi nhận class được cấp phát tại các phương thức đó.
4. Xác định các callee có thể có ở từng call site:
   - static/special: giải quyết theo quy tắc tương ứng;
   - virtual/interface: dựa hierarchy và tập class/points-to đã biết.
5. Thêm cạnh tới những callee mới, đánh dấu chúng reachable.
6. Lặp khi còn allocation, cạnh hoặc method reachable mới.
```

Mô hình này có thể đạt **điểm cố định trên tập cạnh và phương thức reachable**. Tuy nhiên, kết quả ổn định chỉ nói thuật toán dựng đồ thị đã hoàn tất **theo mô hình hiện tại**. Nếu mô hình bỏ sót một entry point, thư viện hoặc reflective allocation, “không còn cạnh mới” không chứng minh không có đích thực tế nào khác.

Đối với đồ thị thông thường, một chuỗi lời gọi có thể tạo **đệ quy**:

```java
static int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}
```

Call graph có cạnh từ `factorial` về chính `factorial`. Với nhiều phương thức gọi vòng nhau, ta có **strongly connected component** (SCC). Bộ phân tích liên phương thức thường cần giải summary hoặc trạng thái lặp trên SCC; chỉ có cạnh tự gọi không cho biết độ sâu thực thi hay chương trình có dừng hay không.

## 6. Entry point và giả định về phạm vi chương trình

Một call graph có ý nghĩa tương đối với **tập entry point**. Với ứng dụng Java chạy trực tiếp, `public static void main(String[] args)` là một điểm khởi đầu tự nhiên; nhưng nhiều hệ thống Java không hoạt động như vậy.

| Môi trường | Entry point hoặc callback có thể cần mô hình |
|---|---|
| Ứng dụng CLI | `main` và những phương thức được gọi từ đó |
| JUnit | Phương thức test, lifecycle method, extension/callback |
| Web framework | Controller/handler, filter, interceptor, lifecycle hook |
| Dependency injection | Factory/provider, constructor injection, proxy, bean lifecycle |
| Scheduler, consumer | Job, message listener, callback đăng ký với framework |
| Thư viện tái sử dụng | Public API có thể được chương trình bên ngoài gọi |

Nếu phân tích một **thư viện** mà chỉ chọn một `main` không tồn tại, rất nhiều phương thức công khai có thể bị coi là không reachable. Một call graph rỗng hoặc rất nhỏ trong trường hợp đó là dấu hiệu **thiếu gốc phân tích**, không phải bằng chứng thư viện không được dùng.

Phân biệt hai giả định:

- **Closed-world:** bộ phân tích biết đầy đủ những class, entry point và cơ chế tạo đối tượng có thể xảy ra trong phạm vi nghiên cứu. Giả định này làm CHA/RTA/points-to mạnh hơn nhưng cần căn cứ.
- **Open-world:** bên ngoài có thể cung cấp subclass, implementation, callback, dynamic loading hoặc lời gọi tới public API. Bộ phân tích phải bảo thủ hơn hoặc chấp nhận kết quả chỉ đúng cho phần thế giới đã biết.

**Kết quả “không có đường tới method này” chỉ đúng trong phạm vi entry point và giả định của đồ thị.** Đừng dùng kết luận ấy để quyết định một endpoint, authorization check hoặc security handler chắc chắn không bao giờ được thực thi khi chưa biết runtime framework.

## 7. Những cơ chế Java làm việc xác định đích khó hơn

### 7.1. Reflection

```java
Class<?> type = Class.forName(configuredClassName);
Object instance = type.getDeclaredConstructor().newInstance();
java.lang.reflect.Method method =
    type.getMethod("execute", String.class);
method.invoke(instance, "data");
```

Đây là **đoạn lệnh minh họa** đặt trong một phương thức có biến `configuredClassName` và có xử lý hoặc khai báo các checked exception liên quan tới reflection; nó không phải một lớp Java có thể biên dịch độc lập. Đích thực tế phụ thuộc nội dung `configuredClassName`, các class có mặt và quyền truy cập lúc chạy. Nếu bộ phân tích chỉ tìm instruction `invokevirtual`/`invokeinterface` trực tiếp tới `execute`, nó có thể **không nhìn thấy** phương thức được gọi qua reflection.

Có thể cải thiện bằng **constant propagation** cho tên lớp/phương thức, mô hình reflection API, cấu hình framework hoặc danh sách class có thể được load. Với tên đến từ dữ liệu runtime không biết, một đồ thị hoàn toàn chính xác thường không khả thi.

### 7.2. Lambda và method reference

```java
Runnable task = () -> System.out.println("run");
task.run();
```

Ở mức source, lambda chứa một thân code; ở bytecode JVM, các trình biên dịch Java phổ biến có thể sử dụng `invokedynamic` và cơ chế liên kết lambda. Call graph muốn theo đường `task.run()` tới thân lambda cần hiểu **bootstrap/linkage và đối tượng hàm được tạo**. Không thể kết luận “không có lời gọi thân lambda” chỉ vì không thấy `invokestatic` trỏ trực tiếp từ `task.run` tới method chứa code của lambda.

### 7.3. Dependency injection và dynamic proxy

```java
interface PaymentService {
    void charge(int amount);
}

final class Checkout {
    private final PaymentService payments;

    Checkout(PaymentService payments) {
        this.payments = payments;
    }

    void complete() {
        payments.charge(100);
    }
}
```

Constructor không cho biết implementation `PaymentService` nào sẽ được framework cấp ở runtime. Cấu hình dependency injection có thể chọn một concrete class hoặc proxy; proxy lại có thể gọi interceptor trước khi tới implementation. Để giải thích đường xử lý thanh toán, phải xem **nguồn đối tượng được inject** và **đường callback/proxy**; chỉ quét bytecode của `Checkout` chưa đủ.

### 7.4. Native methods, service loader và code sinh

Lời gọi JNI/native, `ServiceLoader`, code tạo ở build time, annotation processing, bytecode weaving hoặc class được tạo/định nghĩa động có thể bổ sung những đường gọi hoặc đối tượng chưa xuất hiện trong mã nguồn được quét. Một analyzer có thể dùng mô hình cụ thể, giả định thủ công hoặc coi call site chưa giải quyết là **unknown**. Không nên xem unknown là “không có callee”.

## 8. Call graph khác CFG và data-flow graph

Ba đồ thị thường được dùng cùng nhau nhưng trả lời câu hỏi riêng:

| Mô hình | Đỉnh/cạnh quan trọng | Câu hỏi chính |
|---|---|---|
| **CFG (control-flow graph)** | Basic block / cạnh true, false, normal, exception | Trong **một phương thức**, lệnh nào có thể chạy tiếp? |
| **Call graph** | Caller/call site / possible callee | Tại lời gọi này, **phương thức nào** có thể nhận điều khiển? |
| **Data-flow / def–use graph** | Định nghĩa, sử dụng, giá trị/heap abstraction | **Dữ liệu hoặc trạng thái** truyền qua các bước nào? |

Khi phân tích liên phương thức, công cụ nối các loại thông tin:

```text
CFG của caller:
    [read input] -> [call site p.process(input)] -> [use result]
                            |
                            | call graph edges
                            v
         +------------------+------------------+
         |                                     |
CFG của RawProcessor.process       CFG của DefensiveProcessor.process
    [input.trim()]                    [input == null ? ...]
         |                                     |
         +---------- data-flow summary --------+
                            |
                            v
                    Trạng thái ở caller
```

Call graph cho biết **những callee cần xem**; CFG của callee xác định đường đi và ngoại lệ; phân tích dữ liệu cung cấp **giá trị/trạng thái** đi vào, ra và qua heap. Có call graph đúng mà không theo dõi trạng thái ở từng nhánh thì vẫn có thể báo lỗi giả.

### 8.1. Summary liên phương thức

Một **method summary** tóm tắt tác động của callee lên những thông tin mà caller quan tâm, ví dụ:

- Điều kiện đầu vào: tham số có thể null, giá trị có thể nằm trong khoảng nào.
- Điều kiện đầu ra: return có thể null, quan hệ giữa return và input.
- **Side effects**: field/heap, tài nguyên, dữ liệu taint có thể bị thay đổi.
- Ngoại lệ: đường bình thường và đường ném, tác dụng phụ đã xảy ra trước khi ném.

Trong ví dụ `TextProcessor`:

- `DefensiveProcessor.process(null)` trả `""`.
- `RawProcessor.process(null)` ném `NullPointerException`.

Nếu caller truyền `input` chưa biết nullness và không biết `defensive`, summary kết hợp phải giữ cả **đường trả về** lẫn **đường NPE**. Nếu analyzer chứng minh `defensive == true`, nó có thể chỉ dùng summary của `DefensiveProcessor` để tránh cảnh báo sai.

### 8.2. Phân tích ngữ cảnh

Giả sử cùng phương thức `check(String)` được gọi từ hai nơi: nơi thứ nhất truyền chuỗi chắc chắn không null, nơi thứ hai truyền request parameter có thể null. Một phân tích **context-insensitive** có thể hợp hai loại trạng thái vào `check` và truyền cảnh báo về cả hai caller. Phân tích **context-sensitive** giữ riêng ngữ cảnh lời gọi, giảm nhầm lẫn.

**Có nhiều đích trong đồ thị** và **gộp nhiều ngữ cảnh ở một callee** là hai nguồn mất precision khác nhau. Chỉ đổi thuật toán dựng call graph chưa chắc giải quyết được mọi false positive của data-flow analysis.

## 9. Ứng dụng: lần theo lỗi null và luồng taint qua call graph

### 9.1. Null dereference giữa caller và callee

```java
static String normalize(String s) {
    return s.trim();
}

static int lengthOf(String raw) {
    String cleaned = normalize(raw);
    return cleaned.length();
}
```

Đây là ví dụ có **đích tĩnh rõ ràng**: `lengthOf → normalize`. Nếu `raw == null`, `normalize` ném NPE tại `trim()`; lệnh `cleaned.length()` trong caller **không chạy** ở đường đó. Một báo cáo chính xác phải chỉ rõ vị trí gây NPE và đường gọi `lengthOf → normalize`, thay vì khẳng định mọi dereference ở caller đều đã thực thi.

Nếu thêm guard:

```java
static int safeLengthOf(String raw) {
    if (raw == null) {
        return 0;
    }
    String cleaned = normalize(raw);
    return cleaned.length();
}
```

Theo hợp đồng của `String.trim()`, khi `raw` khác null thì `normalize(raw)` trả chuỗi khác null; do đó những dereference trong đoạn này được bảo vệ. Để analyzer chứng minh điều đó, nó cần **truyền trạng thái non-null qua cạnh gọi**, hiểu summary của `normalize`, rồi chuyển trạng thái trở lại caller.

### 9.2. Taint đến sink nguy hiểm

```java
interface QueryText {
    String build(String raw);
}

final class PassThrough implements QueryText {
    public String build(String raw) {
        return raw;
    }
}

final class FixedText implements QueryText {
    public String build(String raw) {
        return "fixed";
    }
}

static void submit(QueryText builder, String requestParam) {
    String value = builder.build(requestParam);
    sendToSensitiveSink(value);
}
```

`sendToSensitiveSink` là API minh họa cho một sink có chính sách cụ thể; không có định nghĩa ở ví dụ vì đang minh họa đường dữ liệu. Nếu `requestParam` được đánh dấu **tainted**, đích `PassThrough.build` truyền nguyên input tới sink, còn `FixedText.build` trả một hằng không lấy từ input. Với `builder` không biết chính xác, call graph có thể chứa cả hai đích, nên data-flow analysis theo chính sách may-taint cần giữ khả năng tồn tại đường rủi ro.

Nhưng **có cạnh tới `PassThrough` không đủ để kết luận exploit chắc chắn xảy ra**. Còn phải xét receiver khả thi, trạng thái taint của input, cách `sendToSensitiveSink` sử dụng dữ liệu, kiểm soát ngữ cảnh và các guard/sanitizer trên đường đi.

### 9.3. Rủi ro false positive và false negative

- **False positive:** CHA thêm implementation không bao giờ nhận receiver ở call site; analyzer lần theo đường taint của implementation ấy và phát cảnh báo không khả thi.
- **False negative:** analyzer bỏ qua reflective call đến implementation thực sự nguy hiểm; do thiếu cạnh call graph, đường từ source tới sink biến mất.
- **Mất precision liên hàm:** đồ thị có đúng đích nhưng analyzer gộp các context/nhánh, không chứng minh được điều kiện bảo vệ riêng.
- **Thiếu summary:** thư viện hoặc native callee không có mô hình side effect/exception; công cụ có thể trả unknown, cảnh báo bảo thủ hoặc bỏ qua tùy chính sách.

Với lỗi bảo mật, **thiếu cạnh có thể nguy hiểm hơn dư cạnh**: dư cạnh tăng cảnh báo giả, còn thiếu cạnh có thể che khuất luồng dữ liệu nguy hiểm thật.

## 10. Cách đọc call graph và điều tra cảnh báo trong IDE/build/CI

Khi gặp cảnh báo “possible null dereference in callee”, “tainted data reaches sink” hoặc “unsafe API reached from entry”, hãy làm rõ các bước sau:

1. **Xác định call site:** phương thức caller và dòng/bytecode instruction nào gây lời gọi? Có bao nhiêu call site gọi cùng tên phương thức?
2. **Kiểm tra cách dispatch:** là static, special, virtual, interface, lambda hay reflection? Tên method giống nhau có thể thuộc **những lớp và chữ ký khác nhau**.
3. **Xác định tập đích:** analyzer đưa những callee nào vào đồ thị? Vì sao chúng phù hợp kiểu hoặc points-to? Có **implementation không thể nhận receiver** hay không?
4. **Kiểm tra entry point:** từ đâu đi đến caller? Nếu là controller, test, callback hoặc library public API, framework đã được mô hình chưa?
5. **Xem điều kiện đường đi:** có `if`/short-circuit, giá trị null, exception hay early return ngăn call site không? Có điều kiện ràng buộc loại một target không?
6. **Lần theo luồng dữ liệu:** input, alias, return value, heap effect và sanitizer đi qua những method summary nào?
7. **Kiểm tra môi trường:** source set, Java version, classpath, compiled classes, generated code, dependency và cấu hình rule giữa IDE, build, CI có tương ứng không?
8. **Đối chiếu chứng cứ:** cảnh báo có đường gọi và đường dữ liệu **khả thi** không? Nếu có, sửa vấn đề; nếu không, tìm nguyên nhân xấp xỉ và ghi bằng chứng khi suppress.

### 10.1. Quan sát bytecode bằng JDK

Với ví dụ `Example.java` ở mục 3, có thể chạy trong dự án sử dụng JDK tương thích:

```bash
javac -g Example.java
javap -c -p Example
javap -c -p RawProcessor
```

Ở `Example.run`, lời gọi `processor.process(input)` thường được biểu diễn thành `invokeinterface TextProcessor.process`, chứ bytecode ở **chính call site** không liệt kê sẵn mọi implementation. Bộ phân tích cần dùng hierarchy, allocations hoặc points-to để suy ra tập đích.

Với chương trình thực tế, cần chỉ định classpath/module path và đúng artifact mà tool phân tích. Nếu không có đầy đủ `.class`/`.jar`, phép phân giải đích có thể thiếu chính xác hoặc kết quả bị giới hạn.

### 10.2. Một bảng thông tin hữu ích khi triage

| Thông tin cần ghi | Ví dụ |
|---|---|
| Entry point | `Example.run(boolean,String)` |
| Call site | `S: processor.process(input)` |
| Kiểu tĩnh receiver | `TextProcessor` |
| Tập đích được analyzer dùng | `RawProcessor.process`, `DefensiveProcessor.process`, có thể `LegacyProcessor.process` |
| Điều kiện nhánh | `defensive == false` để đi vào `RawProcessor` trong ví dụ |
| Tính chất được kiểm tra | Receiver của `trim()` có thể null |
| Nguyên nhân có thể gây nhiễu | CHA dư target; thiếu path/context sensitivity |
| Điều kiện tái hiện | Gọi `run(false, null)` |
| Giới hạn mô hình | Entry points, reflection, dependency, callback, class loader |

Cách ghi này giúp trao đổi rõ lý do cảnh báo giữa nhóm code review và nhóm vận hành pipeline, thay vì chỉ nói “công cụ có một call graph rất lớn”.

## 11. Bài tập tự kiểm tra

### Bài 1 — Vẽ call graph với interface

```java
interface Sender { void send(); }

class EmailSender implements Sender {
    public void send() {}
}
class LogSender implements Sender {
    public void send() {}
}

static void deliver(Sender sender) {
    sender.send();
}
```

Nếu `deliver` nhận một `Sender` chưa biết class cụ thể, những đích nào có thể được xét theo CHA khi cả hai class đều nằm trong chương trình? Nếu caller luôn truyền `new EmailSender()` và points-to đủ chính xác, tập đích có thể thay đổi ra sao?

### Bài 2 — Overloading và overriding

```java
class Base {
    void m(Object x) {}
    void m(String x) {}
}
class Child extends Base {
    @Override void m(Object x) {}
}
static void test(Base b) {
    Object value = "text";
    b.m(value);
}
```

Java chọn overload nào khi biên dịch? Nếu `b` có kiểu runtime `Child`, implementation nào thực thi? Nếu `b` là một `Base` thực tế, implementation nào thực thi?

### Bài 3 — Phân biệt cạnh và lần thực thi

Một call site có hai cạnh `A → B` và `A → C` trong call graph. Có thể kết luận một lần gọi `A` sẽ chạy cả `B` lẫn `C` không? Nêu một lý do khiến không callee nào chạy trong một lần thực thi cụ thể.

### Bài 4 — CHA so với RTA

Trong `Example.run`, `LegacyProcessor` được khai báo nhưng không tạo instance. Vì sao CHA có thể vẫn thêm `LegacyProcessor.process`? Vì sao RTA có thể loại đích đó trong một chương trình khép kín? Trường hợp nào khiến kết luận RTA cần thận trọng?

### Bài 5 — Call graph thiếu callback

Một công cụ quét service Java chỉ chọn `main` làm entry point và không biết handler được web framework gọi. Call graph không thấy phương thức xử lý HTTP request. Có thể dùng việc thiếu cạnh này để chứng minh endpoint không thể bị gọi không? Bạn sẽ kiểm tra gì?

### Bài 6 — Phân tích liên phương thức

Trong đoạn `safeLengthOf` ở mục 9, analyzer cần mang trạng thái nào từ caller vào `normalize`, và cần biết gì về return value để loại cảnh báo null? Vì sao chỉ biết có cạnh `safeLengthOf → normalize` là chưa đủ?

### Gợi ý đáp án

- **Bài 1:** CHA có thể giữ `EmailSender.send` và `LogSender.send`. Nếu points-to ở call site chứng minh receiver chỉ được tạo bằng `new EmailSender()`, đích là `EmailSender.send`.
- **Bài 2:** Overload được chọn là `m(Object)` do biến `value` có kiểu tĩnh `Object`. Với receiver `Child`, Java dispatch tới `Child.m(Object)`; với receiver `Base`, gọi `Base.m(Object)`.
- **Bài 3:** Không. Hai cạnh có thể biểu diễn những lựa chọn runtime khác nhau. Nếu call site nằm trong nhánh không chạy hoặc đánh giá receiver/argument ném ngoại lệ, không callee nào thực sự được gọi.
- **Bài 4:** CHA chỉ nhìn tương thích kiểu/interface. RTA cân nhắc tập class được cấp phát trong phần reachable nên có thể bỏ `LegacyProcessor`. Reflection, dynamic class loading, dependency injection, entry point chưa biết hoặc open-world có thể làm tập allocation quan sát được thiếu.
- **Bài 5:** Không. Cần xem entry point/callback do framework định nghĩa, cấu hình router, dependency, registration và cách công cụ mô hình framework.
- **Bài 6:** Caller biết `raw != null` trên nhánh gọi. Callee cần truyền/giữ trạng thái đó và có summary rằng `trim()` trả chuỗi non-null nếu receiver non-null và hoàn tất bình thường. Call graph chỉ chọn callee, không tự mang bằng chứng nullness.

## 12. Điểm cần ghi nhớ

**Đồ thị lời gọi trả lời “từ call site này, phương thức nào có thể nhận điều khiển?”**, không trả lời “mọi đích ấy chắc chắn được chạy”. Dynamic dispatch trên class/interface, nhiều implementation, reflection và callback khiến tập đích phải được **xấp xỉ**. CHA thường nhanh nhưng rộng; RTA dùng allocation trong phần reachable; points-to xét đối tượng nào có thể tới receiver; context/path sensitivity có thể giảm thêm đường gọi giả.

Để phát hiện lỗi và nguy cơ bảo mật, cần **kết hợp call graph với CFG, luồng dữ liệu, summary và mô hình ngoại lệ**. Một đồ thị ổn định vẫn có thể chứa cạnh không khả thi hoặc thiếu cạnh do môi trường chưa được mô hình. Khi đọc cảnh báo Java trong IDE, build, CI, hãy xác minh entry point, call site, kiểu receiver, tập target, điều kiện đường đi và classpath trước khi kết luận lỗi thật hay false positive.
