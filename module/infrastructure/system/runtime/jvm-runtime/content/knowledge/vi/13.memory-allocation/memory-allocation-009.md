# Chi phí sao chép, boxing và tạo chuỗi trong đường xử lý thường xuyên

Trong một đường xử lý chạy hàng nghìn hoặc hàng triệu lần, một thao tác nhỏ như tạo wrapper số nguyên, nối chuỗi hoặc sao chép mảng có thể tạo ra lượng allocation và dữ liệu di chuyển đáng kể. Từng thao tác riêng lẻ có vẻ rẻ, nhưng khi nhân với số request, số bản ghi hoặc số vòng lặp, chúng làm tăng allocation rate, áp lực lên garbage collector (GC), băng thông bộ nhớ và độ trễ.

Để tối ưu đúng, cần phân biệt **cấp phát (allocation)** với **sao chép (copying)**. Allocation tạo vùng lưu trữ mới; copying chuyển dữ liệu hoặc tham chiếu sang vùng khác. Một thao tác có thể làm cả hai, ví dụ `Arrays.copyOf()` thường tạo mảng mới rồi sao chép phần tử. Một thao tác khác có thể tạo view mà không sao chép dữ liệu, ví dụ `ByteBuffer.slice()`. Boxing lại tạo wrapper object trong ngữ nghĩa Java, nhưng một số allocation không escape có thể được JIT loại bỏ. Vì vậy, không nên đếm số lần xuất hiện `new` trong source rồi kết luận ngay chi phí runtime.

Bài học này tập trung vào các nguồn chi phí thường gặp trong hot path: boxing/unboxing, tạo chuỗi, sao chép array/collection, chuyển đổi buffer và cách đo allocation thực tế bằng JMH, Java Flight Recorder (JFR) cùng GC metrics.

## 1. Allocation và copying là hai loại chi phí khác nhau

### 1.1 Allocation tạo vùng lưu trữ mới

Khi chương trình tạo một object hoặc array, runtime cần cung cấp vùng nhớ để lưu trạng thái của nó. Trong HotSpot, nhiều object nhỏ có thể được cấp phát nhanh trong **Thread-Local Allocation Buffer (TLAB)**: mỗi luồng có một vùng cấp phát riêng, và allocation thông thường chỉ cần tăng con trỏ trong vùng đó nếu còn đủ chỗ.

TLAB giúp giảm tranh chấp giữa các luồng và làm allocation nhỏ thường khá rẻ. Tuy nhiên, allocation vẫn có chi phí:

- Object cần header, field và alignment theo cách bố trí của JVM.
- Vùng nhớ phải được khởi tạo theo ngữ nghĩa Java, bao gồm giá trị mặc định của field.
- Khi TLAB không đủ chỗ, runtime có thể cấp phát TLAB mới hoặc dùng đường cấp phát khác.
- Object lớn có thể không phù hợp với TLAB và đi qua đường cấp phát riêng.
- Object sống lâu làm tăng live set; object ngắn hạn làm tăng allocation rate và công việc thu gom.

Do đó, “allocation trong TLAB rất nhanh” không đồng nghĩa “tạo object bao nhiêu cũng miễn phí”. Tác động thường xuất hiện ở tổng lượng byte cấp phát, GC frequency, cache locality, memory bandwidth và độ trễ dưới tải.

### 1.2 Copying di chuyển dữ liệu hoặc tham chiếu

Copying có thể bao gồm:

- Sao chép từng byte hoặc phần tử từ array này sang array khác.
- Tạo collection mới rồi sao chép các reference từ collection cũ.
- Nối chuỗi bằng cách tạo nội dung mới chứa dữ liệu từ nhiều chuỗi.
- Serialize object thành byte array hoặc deserialize ngược lại.
- Copy buffer giữa heap memory, direct memory và native memory.

Copying có thể tiêu tốn CPU và memory bandwidth ngay cả khi không tạo object mới. Ngược lại, nhiều thao tác tạo object mới cũng đồng thời copy dữ liệu vào object đó.

### 1.3 Một thao tác có thể vừa allocation vừa copying

```java
int[] source = {1, 2, 3, 4};
int[] copy = java.util.Arrays.copyOf(source, source.length);
```

`Arrays.copyOf()` tạo một array mới và copy các phần tử. Chi phí có quy mô O(n) theo số phần tử, cùng với chi phí allocation của array đích. Với array primitive, giá trị primitive được copy; với array tham chiếu, các reference được copy nhưng object mà chúng trỏ tới không được clone.

```mermaid
flowchart TD
    A[Thao tác trong hot path] --> B{Có tạo vùng nhớ mới?}
    B -- Có --> C[Allocation và khởi tạo vùng nhớ]
    B -- Không --> D[Không có allocation mới]
    C --> E{Có copy dữ liệu?}
    D --> E
    E -- Có --> F[CPU và memory bandwidth]
    E -- Không --> G[Chỉ tạo view hoặc cập nhật trạng thái]
    F --> H[Đo bytes/op, allocation rate và latency]
    G --> H
```

Khi đọc code, hãy hỏi riêng hai câu: có vùng lưu trữ mới không, và có bao nhiêu dữ liệu được copy? Cách phân loại này giúp tìm đúng nguyên nhân thay vì chỉ tìm mọi chỗ có `new`.

## 2. Chi phí allocation trong JVM và vai trò của JIT

### 2.1 Tại sao allocation nhỏ có thể nhanh?

HotSpot thường dùng TLAB cho nhiều allocation nhỏ. Nếu TLAB còn chỗ, cấp phát có thể gần với thao tác tăng con trỏ và khởi tạo object. Việc cấp phát nhanh là một lý do Java có thể sử dụng object tạm mà vẫn đạt hiệu năng tốt trong nhiều workload.

Nhưng một hot path tạo 10 triệu object mỗi giây vẫn có thể tạo hàng trăm MB hoặc nhiều GB allocation mỗi giây, tùy kích thước object. Khi đó GC phải liên tục xử lý vùng nhớ mới, và CPU dành cho ứng dụng giảm vì phải thực hiện GC hoặc copy/scan object.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Allocation rate | Số byte được cấp phát mỗi giây. |
| Bytes per operation (B/op) | Số byte cấp phát trung bình cho một thao tác nghiệp vụ. |
| Object allocation count | Số object được tạo, hữu ích khi nhiều object nhỏ có chi phí header đáng kể. |
| Live set / heap after GC | Lượng object còn sống sau GC, phản ánh phần bộ nhớ phải tiếp tục giữ. |
| GC frequency và pause | Tần suất và thời gian các pha GC. |
| CPU và latency distribution | Chi phí CPU, p50/p95/p99 và độ biến động khi tải tăng. |

Allocation rate cao không tự động có nghĩa là memory leak. Nếu object ngắn hạn được thu gom đều và live set ổn định, đây có thể là workload bình thường. Ngược lại, live set tăng dần sau GC có thể cho thấy object đang bị giữ tham chiếu lâu hơn dự kiến.

### 2.2 Escape analysis và scalar replacement

JIT có thể phân tích object có thoát khỏi phạm vi sử dụng hay không. Nếu object không escape và compiler có thể thay object bằng các giá trị field riêng lẻ, **scalar replacement** có thể loại bỏ allocation vật lý.

```java
final class Coordinate {
    final int x;
    final int y;

    Coordinate(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared() {
    Coordinate point = new Coordinate(3, 4);
    return point.x * point.x + point.y * point.y;
}
```

Nếu `point` chỉ được dùng trong phương thức và JIT chứng minh có thể thay bằng hai giá trị `int`, object có thể không được cấp phát trên heap. Đây là tối ưu hóa phụ thuộc implementation, mức biên dịch, profiling và cấu trúc code; không phải cam kết của ngôn ngữ Java cho mọi object.

Nếu object được đưa vào collection, trả về cho caller, lưu vào field hoặc truyền tới code mà JIT không thể phân tích, object có thể escape và cần tồn tại thực tế. Đừng dựa vào scalar replacement để bảo đảm một API không allocation; hãy đo trên đúng JDK và workload.

### 2.3 Đừng nhầm object tạm với stack allocation

Khi JIT loại bỏ allocation bằng scalar replacement, không nên mô tả đơn giản rằng object đã được “chuyển lên stack”. Có thể không còn object vật lý nào cả; các field được giữ trong register hoặc vị trí lưu trữ do compiler chọn. Java không cung cấp một quy tắc portable rằng object được tạo bằng `new` sẽ được cấp phát trực tiếp trên stack.

## 3. Boxing và unboxing

### 3.1 Boxing chuyển primitive thành wrapper

Boxing chuyển một giá trị primitive thành object wrapper tương ứng:

| Primitive | Wrapper |
|---|---|
| `boolean` | `Boolean` |
| `byte` | `Byte` |
| `short` | `Short` |
| `char` | `Character` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |

Ví dụ:

```java
int count = 42;
Integer boxed = count; // autoboxing

Integer explicit = Integer.valueOf(count);
int value = boxed;     // auto-unboxing
```

Về mặt ngôn ngữ, autoboxing tương đương với việc dùng các phương thức chuyển đổi như `Integer.valueOf()` trong các tình huống tương ứng. Unboxing đọc giá trị primitive từ wrapper.

### 3.2 Boxing trong generic collection

Java generics với kiểu tham số thông thường không nhận primitive type. Vì vậy, `List<Integer>` lưu reference tới `Integer`, không lưu trực tiếp các `int` như một mảng primitive.

```java
List<Integer> values = new ArrayList<>();
for (int i = 0; i < 1_000_000; i++) {
    values.add(i); // boxing từ int sang Integer
}
```

Đường xử lý này có thể tạo nhiều wrapper object nếu giá trị không được cache và allocation không bị JIT loại bỏ. Vì collection giữ các wrapper trong backing array, chúng escape khỏi vòng lặp và thường phải tồn tại cho tới khi entry bị loại bỏ.

Nếu dữ liệu chỉ là số primitive, hãy cân nhắc `int[]`, `long[]` hoặc một cấu trúc chuyên biệt lưu primitive. Điều này giảm wrapper allocation và số lần dereference. Tuy nhiên, nếu cần semantics của collection tổng quát, nullability hoặc API tương thích, wrapper vẫn có thể là lựa chọn phù hợp.

### 3.3 Wrapper cache và vì sao không so sánh bằng `==`

Một số wrapper factory như `Integer.valueOf()` có cache cho một khoảng giá trị. Với `Integer`, các giá trị từ -128 đến 127 được cache theo hợp đồng Java; implementation có thể cache thêm giá trị khác.

```java
Integer first = 100;
Integer second = 100;
Integer third = 1000;
Integer fourth = 1000;

System.out.println(first == second); // thường true theo cache bắt buộc
System.out.println(third == fourth); // không được dựa vào kết quả
System.out.println(third.equals(fourth)); // true
```

`==` kiểm tra cùng object, không kiểm tra giá trị số. Cache có thể khiến một số phép so sánh `==` tình cờ cho kết quả `true`, nhưng không làm `==` trở thành cách so sánh wrapper đúng. Dùng `equals()`, `compareTo()` hoặc unbox sang primitive khi semantics cho phép.

### 3.4 Unboxing có thể gây NullPointerException

Wrapper có thể là `null`, primitive thì không. Khi unbox một wrapper null, chương trình ném `NullPointerException`:

```java
Integer maybeCount = null;
int count = maybeCount; // NullPointerException
```

Trong hot path, ngoài chi phí runtime còn phải xét tính đúng đắn. Nếu dữ liệu có thể vắng mặt, hãy xử lý null rõ ràng hoặc dùng kiểu primitive cùng một giá trị/trạng thái riêng phù hợp.

### 3.5 Boxing trong biểu thức và API tổng quát

Boxing có thể xuất hiện mà không dễ nhận ra:

```java
List<Integer> numbers = List.of(1, 2, 3);

long sum = 0;
for (Integer number : numbers) {
    sum += number; // unboxing mỗi lần đọc
}
```

Nếu một API nhận `Object`, generic `T` hoặc `Function<Integer, Integer>`, primitive có thể bị box khi truyền qua ranh giới API. Ví dụ `Function<Integer, Integer>` khác `IntUnaryOperator`: loại đầu làm việc với wrapper, loại sau nhận/trả `int`.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

Function<Integer, Integer> boxedIncrement = x -> x + 1;
IntUnaryOperator primitiveIncrement = x -> x + 1;
```

Trong vòng lặp lớn, API primitive như `IntUnaryOperator`, `LongConsumer` và `IntStream` có thể giảm boxing. `OptionalInt` biểu diễn giá trị int có thể vắng mặt mà không bọc giá trị bên trong thành `Integer`, nhưng bản thân `OptionalInt` vẫn là một object và có thể cần allocation nếu escape. Chọn API theo semantics và khả năng tích hợp, rồi đo chênh lệch thực tế.

### 3.6 Stream object và primitive stream

`Stream<Integer>` xử lý object wrapper. `IntStream` xử lý giá trị `int` primitive:

```java
int[] data = {1, 2, 3, 4, 5};

int boxedStyle = java.util.Arrays.stream(data)
        .boxed()
        .map(value -> value + 1)
        .reduce(0, Integer::sum);

int primitiveStyle = java.util.Arrays.stream(data)
        .map(value -> value + 1)
        .sum();
```

Primitive stream tránh wrapper ở các bước trung gian liên quan đến phần tử. Nhưng không phải cứ stream là chậm hoặc cứ vòng lặp là nhanh: pipeline, lambda, nguồn dữ liệu, JIT, mức song song và workload đều ảnh hưởng. Hãy đo thay vì viết lại toàn bộ code theo một quy tắc tuyệt đối.

## 4. Chi phí tạo chuỗi trong hot path

### 4.1 String là immutable

`String` là immutable: các thao tác nối, thay thế hoặc chuyển đổi tạo giá trị chuỗi mới theo ngữ nghĩa API, không sửa nội dung của object hiện tại.

```java
String message = "user=";
message += userId;
message += ",status=";
message += status;
```

Mỗi phép gán nối tạo kết quả chuỗi mới theo ngữ nghĩa. Compiler/JIT có thể tối ưu một số biểu thức, nhưng trong vòng lặp, chuỗi trung gian lặp lại có thể gây allocation và copying đáng kể.

### 4.2 Nối chuỗi bằng `+`

Với một biểu thức nối đơn giản, dùng `+` thường là lựa chọn rõ ràng và compiler có thể chuyển thành cơ chế nối hiệu quả. Từ Java 9, `javac` thường dùng `invokedynamic` và `StringConcatFactory` cho string concatenation; các phiên bản/compiler cũ có thể tạo chuỗi thao tác `StringBuilder`.

Ví dụ một biểu thức:

```java
String label = "user=" + userId + ", status=" + status;
```

Không cần thay mọi phép `+` thành `StringBuilder` thủ công. Compiler/runtime đã có thể tối ưu biểu thức nối trong một lần tính toán.

### 4.3 Nối chuỗi lặp trong vòng lặp

Trường hợp đáng chú ý hơn là nối vào biến tích lũy qua nhiều vòng:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Mỗi vòng có thể tạo một chuỗi mới chứa nội dung cũ cộng phần mới. Khi tổng độ dài tăng dần, các ký tự đã có có thể bị copy lại nhiều lần. Với n phần có độ dài tương tự, tổng lượng copy có thể tăng theo quy mô bậc hai O(n²).

Dùng `StringBuilder` để gom nội dung vào buffer có thể mở rộng:

```java
StringBuilder builder = new StringBuilder(estimatedLength);
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

`StringBuilder` thường giảm số chuỗi trung gian và copy tích lũy. Nó vẫn có buffer cần cấp phát, có thể mở rộng và cuối cùng cần tạo `String` kết quả. Nếu ước lượng được kích thước, truyền capacity ban đầu giúp giảm các lần mở rộng buffer.

### 4.4 Buffer tăng dung lượng cũng có chi phí copy

Khi `StringBuilder` không còn đủ capacity, nó cần buffer lớn hơn và copy nội dung hiện tại sang buffer mới. Đây là một lần allocation cộng copying. Chọn capacity quá lớn cũng lãng phí bộ nhớ, nên ước lượng hợp lý thay vì luôn cấp phát tối đa.

Không nên gọi `toString()` trong mỗi vòng nếu chỉ cần kết quả cuối cùng:

```java
// Tránh tạo String trung gian mỗi vòng
for (String part : parts) {
    builder.append(part);
    log(builder.toString());
}
```

Nếu việc log mỗi trạng thái là yêu cầu nghiệp vụ thì allocation là một phần của chức năng. Nếu chỉ cần kết quả cuối cùng, hãy chuyển `toString()` ra ngoài vòng lặp.

### 4.5 `String.format`, formatter và regex

Các API tiện lợi như `String.format()` hoặc tạo `Pattern` mới trong mỗi request có thể tốn thêm allocation và công việc xử lý:

```java
for (Record record : records) {
    String line = String.format("%s,%d,%s", record.id(), record.count(), record.status());
    output.append(line).append('\n');
}
```

Nếu format rất thường xuyên và mẫu cố định, hãy đo so sánh với cách nối/append trực tiếp hoặc formatter được tái sử dụng đúng cách. `Pattern.compile()` cũng nên được đặt ngoài hot path nếu pattern không đổi:

```java
private static final java.util.regex.Pattern TOKEN =
        java.util.regex.Pattern.compile("[A-Z]{2}-\\d+");

boolean valid(String value) {
    return TOKEN.matcher(value).matches();
}
```

`Matcher` có trạng thái nên không chia sẻ tùy tiện giữa các luồng; tạo matcher cho mỗi lần kiểm tra thường phù hợp hơn. Pattern có thể được chia sẻ vì immutable/thread-safe theo hợp đồng API.

## 5. String copy và các phép chuyển đổi dễ bị bỏ qua

### 5.1 `substring()` và backing storage

`substring()` trả về một chuỗi đại diện cho phần nội dung được chọn. Trên các JDK hiện đại, chuỗi kết quả thường có backing storage riêng cho phần ký tự/byte của nó; không nên dựa vào giả định substring chỉ giữ một view nhỏ vào toàn bộ chuỗi gốc. Lịch sử triển khai đã thay đổi: một số JDK rất cũ từng chia sẻ mảng ký tự với chuỗi gốc, nhưng hành vi đó không phải hợp đồng Java portable.

```java
String line = readLargeLine();
String key = line.substring(0, 20);
```

Nếu `substring()` được gọi hàng triệu lần, chuỗi kết quả và dữ liệu backing của chúng có thể tạo allocation. Nếu chỉ cần kiểm tra một vùng, cân nhắc dùng `regionMatches`, `startsWith`, `indexOf` hoặc xử lý trực tiếp trên `CharSequence` nếu API phù hợp.

Ví dụ:

```java
if (line.regionMatches(0, "ERROR", 0, 5)) {
    handleError(line);
}
```

Cách này tránh tạo chuỗi con chỉ để kiểm tra prefix. Nếu thực sự cần lưu substring như một giá trị độc lập, tạo String mới là hành vi hợp lệ và có thể cần thiết.

### 5.2 Chuyển String sang byte array hoặc char array

Các thao tác như `getBytes(Charset)`, `toCharArray()` hoặc `new String(char[])` thường tạo array mới hoặc chuỗi mới và copy/chuyển đổi nội dung:

```java
byte[] bytes = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
char[] chars = text.toCharArray();
```

Chuyển đổi charset còn cần encode/decode, có thể tốn CPU và allocation. Hãy chỉ thực hiện khi ranh giới giao thức hoặc API cần byte/char array. Luôn chỉ định charset rõ ràng, ví dụ `StandardCharsets.UTF_8`, thay vì phụ thuộc charset mặc định của máy.

### 5.3 Compact Strings trong HotSpot

Từ JDK 9, HotSpot dùng Compact Strings để có thể lưu nội dung `String` bằng `byte[]` cùng coder biểu diễn Latin-1 hoặc UTF-16 khi phù hợp. Đây là chi tiết triển khai nhằm giảm footprint cho nhiều chuỗi chỉ chứa ký tự Latin-1.

Ứng dụng không được dựa vào `String` luôn dùng `char[]` hoặc luôn chiếm hai byte cho mỗi ký tự. API Java chỉ cam kết ngữ nghĩa chuỗi; cách lưu trữ nội bộ có thể thay đổi giữa JVM và phiên bản.

## 6. Chi phí sao chép array và collection

### 6.1 `Arrays.copyOf()` và `System.arraycopy()`

`Arrays.copyOf()` tạo array mới có kích thước yêu cầu và copy các phần tử từ array gốc. `System.arraycopy()` copy dữ liệu vào vùng đích đã có. JVM có thể tối ưu các thao tác copy phổ biến bằng intrinsic hoặc đường native phù hợp, nhưng lượng dữ liệu vẫn phải được di chuyển.

```java
int[] expanded = java.util.Arrays.copyOf(values, values.length * 2);
```

Đoạn code này vừa cấp phát array lớn hơn, vừa copy toàn bộ phần tử cũ. Nếu dùng trong mỗi lần thêm phần tử mà không có chiến lược capacity, tổng copy có thể lớn. Các collection như `ArrayList` đã dùng chiến lược tăng capacity theo đợt; nếu biết gần đúng kích thước, tạo collection với capacity phù hợp giúp giảm resize.

### 6.2 Copy collection thường là shallow copy

```java
List<Customer> snapshot = new ArrayList<>(customers);
```

Constructor này tạo backing array/collection mới và copy các reference. Nó không clone từng `Customer`. Hai collection có cấu trúc riêng nhưng vẫn tham chiếu cùng các object Customer.

Điều này quan trọng với tính đúng đắn: thay đổi cấu trúc list gốc không nhất thiết thay đổi cấu trúc list snapshot, nhưng sửa một Customer được cả hai list tham chiếu vẫn được nhìn thấy từ cả hai phía.

`List.copyOf()` tạo một list không sửa đổi được theo hợp đồng API và không cho phép phần tử null. Nó cũng không phải deep copy object graph. Chọn copy hay view phải dựa trên yêu cầu ownership, mutability và isolation, không chỉ dựa vào hiệu năng.

### 6.3 Defensive copy có thể cần thiết

Copying không phải lúc nào cũng là lãng phí. Nếu class nhận một array do caller sở hữu và giữ trực tiếp, caller có thể thay đổi dữ liệu nội bộ sau khi constructor kết thúc. Defensive copy bảo vệ invariant:

```java
public final class DigestInput {
    private final byte[] bytes;

    public DigestInput(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Hai lần clone có chi phí allocation và copying, nhưng có thể là điều kiện cần để bảo đảm encapsulation. Chỉ bỏ copy nếu có thể thay đổi ownership contract một cách an toàn, ví dụ chuyển quyền sở hữu rõ ràng hoặc dùng API immutable/view có kiểm soát.

### 6.4 View không copy dữ liệu

Một số API tạo view thay vì copy:

```java
ByteBuffer view = buffer.slice();
ByteBuffer duplicate = buffer.duplicate();
ByteBuffer readOnly = buffer.asReadOnlyBuffer();
```

Các buffer này có trạng thái position/limit riêng, nhưng thường chia sẻ nội dung bộ nhớ với buffer gốc. Thay đổi bytes qua một view có thể được nhìn thấy từ view khác. `asReadOnlyBuffer()` chặn ghi qua view đó, nhưng nội dung vẫn có thể bị thay đổi qua một view writable khác.

View tránh copy payload lớn nhưng làm ownership và aliasing phức tạp hơn. Cần bảo đảm vùng nhớ nền vẫn còn sống, không bị đóng hoặc tái sử dụng khi view còn được dùng, và các luồng đồng bộ truy cập nếu có chia sẻ.

## 7. Copy buffer và dữ liệu I/O

### 7.1 Heap buffer và direct buffer

`ByteBuffer.allocate()` tạo buffer dùng heap array theo implementation; `allocateDirect()` yêu cầu buffer trực tiếp, thường dùng vùng nhớ native. Direct buffer có thể hữu ích cho một số I/O native vì giảm một số lần copy giữa heap và native boundary, nhưng allocation/giải phóng có thể đắt hơn và chịu giới hạn direct memory.

Không nên chuyển mọi buffer sang direct chỉ vì nghe nói direct nhanh hơn. Với buffer nhỏ, tạo và quản lý direct buffer có thể tốn hơn lợi ích I/O. Tái sử dụng buffer hoặc dùng pool có thể phù hợp nếu lifecycle và concurrency được quản lý rõ.

### 7.2 Copy giữa các buffer

```java
source.get(targetArray);
target.put(sourceBuffer);
```

Các thao tác này copy bytes và cập nhật position của buffer. Khi xử lý dữ liệu lớn, số lần copy giữa các tầng (socket → native buffer → heap buffer → decoder → String) có thể là phần chi phí đáng kể.

Hãy lập bản đồ luồng dữ liệu:

```text
Socket / native I/O
        |
        v
Direct ByteBuffer
        |
        | copy
        v
Heap ByteBuffer / byte[]
        |
        | decode UTF-8
        v
String / object model
        |
        | mapping / serialization
        v
Output buffer
```

Mỗi mũi tên copy hoặc chuyển đổi có thể tạo chi phí CPU, allocation và memory bandwidth. Nếu API hỗ trợ đọc trực tiếp vào buffer đích hoặc decode theo từng chunk, có thể giảm dữ liệu trung gian. Nhưng tối ưu zero-copy thường phức tạp về ownership, lifetime, backpressure và khả năng tương thích; chỉ áp dụng khi profiling cho thấy copy là bottleneck.

### 7.3 Buffer pooling

Pool buffer giúp tái sử dụng vùng nhớ thay vì cấp phát mới liên tục. Đổi lại, pool cần quản lý:

- Giới hạn tổng dung lượng và số buffer.
- Trả buffer về pool ở mọi đường thoát, kể cả exception/cancel.
- Không cho hai request cùng ghi vào buffer đang được mượn.
- Xóa dữ liệu nhạy cảm trước khi tái sử dụng nếu cần.
- Tránh giữ buffer quá lớn cho request nhỏ sau khi pool đã phình ra.

Pool có thể giảm allocation rate nhưng làm tăng live set và giữ memory lâu hơn. Nếu pool không giới hạn hoặc trả buffer sai vòng đời, nó có thể gây memory pressure và lỗi dữ liệu khó phát hiện.

## 8. Các nguồn allocation ẩn trong hot path

Ngoài `new`, một số API tiện lợi có thể tạo object hoặc dữ liệu trung gian:

| Mẫu code | Chi phí có thể phát sinh | Hướng xem xét |
|---|---|---|
| `list.stream().map(...).toList()` | Pipeline, lambda/captured state, kết quả collection và phần tử trung gian tùy kiểu. | Dùng primitive stream nếu dữ liệu primitive; tránh materialize list nếu chỉ cần aggregate. |
| `String.format(...)` | Formatter, buffer và String kết quả. | So sánh với append trực tiếp hoặc formatter tái sử dụng đúng cách. |
| `text.substring(...)` | String kết quả và backing storage tùy JDK. | Dùng `regionMatches`, index hoặc view khi chỉ cần kiểm tra. |
| `new ArrayList<>(source)` | Collection/backing array mới và copy reference. | Chỉ snapshot khi cần isolation; cân nhắc view/ownership nếu phù hợp. |
| `Integer` trong generic API | Boxing hoặc unboxing. | Dùng primitive API/array nếu workload và semantics phù hợp. |
| `Optional` trong vòng lặp rất nóng | Có thể tạo object nếu JIT không loại bỏ; `Optional<T>` còn có thể giữ wrapper của primitive. | Không tránh `Optional` một cách máy móc; `OptionalInt` tránh boxing giá trị `int` bên trong nhưng bản thân nó vẫn là object. Hãy đo. |
| `Pattern.compile()` mỗi request | Compile regex và tạo object liên quan. | Reuse immutable `Pattern`, tạo `Matcher` theo lần dùng. |
| Lambda capture | Có thể tạo object closure nếu không được tối ưu hoặc phải escape. | Dùng API primitive/loop khi profiling chứng minh allocation đáng kể. |
| Logging bằng nối chuỗi | String được tạo ngay cả khi log level bị tắt. | Dùng parameterized logging; tránh tính toán đối số đắt nếu log không bật. |

Không phải mọi lambda, stream hoặc Optional đều chắc chắn tạo allocation mỗi lần. JIT có thể inline và loại bỏ một số object không escape. Bảng trên là danh sách điểm cần đo, không phải lệnh cấm sử dụng API hiện đại.

### 8.1 Logging và string construction

Ví dụ dễ tạo chuỗi không cần thiết:

```java
logger.debug("Request payload: " + serialize(request));
```

Java đánh giá đối số trước khi gọi `debug`, nên `serialize(request)` và phép nối chuỗi vẫn chạy ngay cả khi debug log bị tắt.

Parameterized logging tránh nối chuỗi trước:

```java
logger.debug("Request id={} status={}", request.id(), request.status());
```

Tuy nhiên, các biểu thức `request.id()` và `request.status()` vẫn được đánh giá khi gọi method. Nếu tạo đối số có chi phí lớn, hãy kiểm tra level:

```java
if (logger.isDebugEnabled()) {
    logger.debug("Request payload: {}", serialize(request));
}
```

Kiểu API logging cụ thể có thể hỗ trợ supplier/lazy argument khác nhau. Chọn cơ chế theo thư viện đang dùng và tránh đưa payload nhạy cảm vào log.

## 9. Tối ưu hot path mà không làm sai semantics

### 9.1 Ưu tiên giảm dữ liệu trung gian

Nếu một pipeline chỉ cần tính tổng, không cần tạo collection kết quả:

```java
// Tạo collection trung gian
List<Integer> adjusted = values.stream()
        .map(value -> value + 1)
        .toList();
int sum = adjusted.stream().mapToInt(Integer::intValue).sum();
```

Có thể gộp phép biến đổi và aggregate:

```java
int sum = values.stream()
        .mapToInt(value -> value + 1)
        .sum();
```

Nếu nguồn đã là primitive array/list chuyên biệt, tránh boxing từ đầu có thể hiệu quả hơn. Mục tiêu là không materialize dữ liệu mà caller không cần.

### 9.2 Dùng capacity hợp lý

Nếu biết số phần tử dự kiến, cấp capacity ban đầu cho collection hoặc builder:

```java
List<Event> events = new ArrayList<>(expectedCount);
StringBuilder output = new StringBuilder(expectedCharacters);
```

Điều này có thể giảm resize và copy backing storage. Nhưng nếu estimate quá lớn hoặc input không đáng tin cậy, allocation ban đầu có thể lãng phí hoặc tạo rủi ro cạn bộ nhớ. Có thể giới hạn estimate theo ngân sách.

### 9.3 Chọn primitive API khi phù hợp

Với phép tính số học trên lượng dữ liệu lớn, primitive array hoặc primitive collection có thể giảm wrapper và pointer chasing:

```java
long total = 0;
for (int value : valuesArray) {
    total += value;
}
```

Nếu dữ liệu cần null, identity, polymorphism hoặc API generic, wrapper có thể phản ánh mô hình tốt hơn. Không hy sinh readability và semantics nếu phần chi phí chưa được đo là đáng kể.

### 9.4 Tái sử dụng object có giới hạn

Tái sử dụng `StringBuilder`, byte buffer hoặc formatter trong một scope có thể giảm allocation. Nhưng không chia sẻ mutable object giữa các request/threads nếu chưa có synchronization hoặc ownership riêng. ThreadLocal pool cũng cần được giới hạn vì thread pool sống lâu có thể giữ object lớn trong suốt vòng đời worker.

Một object pool tổng quát cho object nhỏ thường không tự động nhanh hơn allocation TLAB. Pool làm tăng logic quản lý, giữ object lâu hơn, có thể tăng cache contention và khiến object không được thu gom. Chỉ dùng pool khi đối tượng có chi phí khởi tạo/tài nguyên lớn hoặc đo đạc chứng minh lợi ích.

## 10. Đo allocation và copying bằng JMH

### 10.1 Vì sao không đo bằng vòng lặp `System.nanoTime()` đơn giản?

Benchmark tự viết dễ bị sai do:

- JIT chưa warm up hoặc biên dịch ở mức khác nhau.
- Dead-code elimination loại bỏ kết quả không được dùng.
- Constant folding làm phép tính biến thành hằng số.
- Garbage collection và scheduling tạo nhiễu.
- Fork, class loading và trạng thái JVM làm kết quả giữa các lần chạy khác nhau.
- Benchmark vô tình đo framework, I/O hoặc setup thay vì thao tác cần so sánh.

JMH (Java Microbenchmark Harness) xử lý nhiều vấn đề benchmark JVM phổ biến bằng warmup, measurement iteration, fork và Blackhole.

### 10.2 Ví dụ benchmark boxing và primitive

Đây là skeleton minh họa; dự án cần thêm dependency/plugin JMH theo cấu hình build riêng:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class BoxingBenchmark {
    private final int[] primitiveValues = new int[10_000];
    private final List<Integer> boxedValues = new ArrayList<>();

    public BoxingBenchmark() {
        for (int i = 0; i < primitiveValues.length; i++) {
            primitiveValues[i] = i + 1_000;
            boxedValues.add(i + 1_000);
        }
    }

    @Benchmark
    public long sumPrimitive() {
        long sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long sumBoxed() {
        long sum = 0;
        for (Integer value : boxedValues) {
            sum += value;
        }
        return sum;
    }
}
```

Benchmark này so sánh traversal và unboxing trên hai cấu trúc đã được tạo trước; nó **không** đo chi phí tạo `Integer` trong vòng lặp. Muốn đo allocation của boxing, cần thiết kế benchmark riêng sao cho wrapper thực sự escape hoặc được giữ lại, đồng thời tránh cache range và tránh dead-code elimination.

Khi so sánh, hãy:

1. Dùng cùng dữ liệu và semantics.
2. Tách setup khỏi phần được đo nếu setup không thuộc workload.
3. Dùng nhiều fork và warmup đủ dài.
4. Trả kết quả hoặc dùng `Blackhole` để ngăn loại bỏ phép tính.
5. Đo throughput/latency cùng allocation (`-prof gc` trong JMH khi phù hợp).
6. Chạy trên đúng JDK, flags, CPU và workload triển khai.

### 10.3 Đo bytes/op với JMH

JMH có GC profiler trong nhiều môi trường hỗ trợ:

```bash
java -jar target/benchmarks.jar BoxingBenchmark -prof gc
```

Kết quả có thể báo `gc.alloc.rate`, `gc.alloc.rate.norm` (bytes/op) và các metric liên quan. Bytes/op giúp phát hiện một phiên bản nhanh hơn do giảm allocation hay chỉ thay đổi CPU time.

Đừng kết luận từ một benchmark nhỏ rằng toàn bộ ứng dụng sẽ nhanh hơn cùng tỷ lệ. Trong production, cache hit, payload size, concurrency, network và GC collector có thể thay đổi kết quả.

## 11. Quan sát allocation trong ứng dụng bằng JFR

Java Flight Recorder ghi nhận các sự kiện runtime với overhead thường thấp khi dùng cấu hình phù hợp. JFR allocation sampling có thể chỉ ra lớp nào được cấp phát, stack trace nào tạo object và khu vực nào có allocation pressure.

Trên JDK hỗ trợ JFR, có thể khởi động recording:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile,duration=60s \
     -jar service.jar
```

Hoặc attach vào tiến trình đang chạy bằng `jcmd`:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Sau đó mở file bằng Java Mission Control và xem các mục allocation, object class, stack trace, GC và thread. Có thể dùng công cụ `jfr` để in một số sự kiện:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

`jdk.ObjectAllocationSample` là sự kiện sampling, không nhất thiết ghi mọi allocation. Dữ liệu sample giúp tìm hotspot; không nên cộng số sample như thể đó là số object chính xác nếu chưa hiểu sampling semantics của recording.

Một quy trình phân tích thực tế:

1. Ghi recording trong một khoảng có workload đại diện.
2. Tìm class có allocation pressure cao.
3. Mở stack trace để tìm method tạo object.
4. Xem object được tạo do boxing, String, array, collection, serializer hay framework.
5. Đối chiếu với GC log và latency p95/p99.
6. Thử thay đổi nhỏ, ghi recording lại và so sánh allocation rate, B/op, CPU và latency.

JFR recording có thể chứa class name, stack trace, thông tin ứng dụng và một số dữ liệu nhạy cảm tùy event. Hãy lưu và chia sẻ theo chính sách bảo vệ dữ liệu của hệ thống.

## 12. Kết nối allocation với GC và latency

Allocation rate cao thường làm vùng nhớ mới đầy nhanh hơn. Collector phải thực hiện nhiều chu kỳ hoặc nhiều công việc concurrent hơn để tái sử dụng vùng nhớ. Tác động phụ thuộc collector, live set, heap size và tốc độ allocation.

Các tình huống khác nhau:

| Quan sát | Diễn giải có thể | Hướng kiểm tra |
|---|---|---|
| Allocation rate cao, live set ổn định | Nhiều object ngắn hạn; GC thu gom được đều. | Tìm hot path tạo object và xem có giảm được B/op mà không tăng độ phức tạp không. |
| Allocation rate cao, CPU GC tăng | Tốc độ tạo object khiến collector phải làm nhiều việc. | JFR allocation sample, GC log, bytes/op, buffer/string/boxing. |
| Heap sau GC tăng dần | Object sống lâu hơn, cache/queue giữ tham chiếu hoặc leak. | Heap dump, dominator tree, GC roots và retained size. |
| Copy bytes cao nhưng allocation thấp | Có thể copy vào buffer tái sử dụng hoặc vùng native. | Profile CPU/memory bandwidth, trace đường I/O và buffer operations. |
| p99 tăng khi GC pause tăng | Pause có thể góp phần vào tail latency. | Correlate timestamp JFR, GC log và request latency. |
| Tăng direct memory nhưng heap ổn định | Vùng native/direct buffer tăng hoặc chưa được giải phóng. | Theo dõi direct memory, buffer pool metrics và lifecycle. |

Không phải mọi allocation đều gây pause ngay lập tức. Một số collector xử lý phần lớn công việc concurrent; tuy vậy, allocation pressure vẫn có thể tăng CPU, cạnh tranh memory bandwidth hoặc làm collector khó theo kịp.

## 13. Ví dụ tổng hợp: tối ưu xử lý bản ghi

Giả sử một service đọc nhiều bản ghi, chuyển mỗi bản ghi thành dòng CSV và cộng tổng số lượng.

Phiên bản có nhiều dữ liệu trung gian:

```java
List<Integer> quantities = new ArrayList<>();
String output = "";

for (Record record : records) {
    quantities.add(record.quantity()); // boxing
    output += record.id() + "," + record.quantity() + "\n"; // string trung gian
}

int total = quantities.stream().mapToInt(Integer::intValue).sum();
```

Những điểm cần xem:

- `List<Integer>` cần wrapper references và có thể tạo `Integer` object.
- `output += ...` trong vòng lặp có thể tạo nhiều chuỗi trung gian và copy nội dung đã tích lũy.
- `quantities` materialize dữ liệu chỉ để tính tổng, dù có thể cộng ngay trong vòng lặp.
- `StringBuilder` hoặc output buffer cần capacity hợp lý nếu kích thước có thể ước lượng.

Phiên bản giảm dữ liệu trung gian:

```java
StringBuilder output = new StringBuilder(estimatedCharacters);
long total = 0;

for (Record record : records) {
    int quantity = record.quantity();
    total += quantity;

    output.append(record.id())
          .append(',')
          .append(quantity)
          .append('\n');
}

String csv = output.toString();
```

Phiên bản này không tạo list wrapper chỉ để tính tổng và không nối vào một String mới ở mỗi vòng. `StringBuilder` vẫn cấp phát buffer và `toString()` tạo kết quả; nếu output rất lớn, có thể ghi trực tiếp vào `Writer`, channel hoặc buffer theo chunk để tránh giữ toàn bộ kết quả trong heap.

Không phải lúc nào phiên bản thứ hai cũng tốt hơn về mọi mặt. Nếu output phải được giữ nguyên trong bộ nhớ, tạo `String` cuối cùng là chi phí cần thiết. Nếu `Record.id()` tạo chuỗi mới hoặc format phức tạp, vẫn cần profile phần đó. Hãy đo cùng semantics và payload đại diện.

## 14. Checklist đánh giá một hot path

Khi thấy CPU cao, GC nhiều hoặc latency không ổn định, hãy kiểm tra theo trình tự:

1. **Xác định hot path:** method nào được gọi nhiều nhất hoặc chiếm thời gian lớn nhất?
2. **Đo allocation:** bytes/op, allocation rate và class được cấp phát nhiều nhất là gì?
3. **Tìm boxing:** có primitive đi qua generic/object API hoặc collection wrapper không?
4. **Tìm String churn:** có nối chuỗi trong loop, format mỗi record, substring hoặc encode/decode lặp lại không?
5. **Tìm copy:** array resize, defensive copy, collection snapshot, buffer copy hoặc serialization có cần thiết không?
6. **Kiểm tra ownership:** copy có đang bảo vệ dữ liệu mutable khỏi bị thay đổi ngoài ý muốn không?
7. **Kiểm tra JIT:** object có escape không, JIT có thể scalar-replace không, benchmark có warmup chưa?
8. **Đo sau thay đổi:** so sánh B/op, allocation rate, GC CPU, p95/p99, throughput và footprint.
9. **Kiểm tra tải đồng thời:** tối ưu đơn luồng có thể làm tăng contention hoặc giữ buffer lâu khi chạy nhiều luồng.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Mọi `new` đều có chi phí heap allocation đúng như source. | JIT có thể loại bỏ một số allocation không escape; cần đo runtime. |
| Allocation trong TLAB là miễn phí. | Nó thường nhanh nhưng vẫn tạo byte allocation và có thể tăng GC pressure. |
| Copy array luôn chậm vì dùng vòng lặp Java. | JVM có thể tối ưu `System.arraycopy`; nhưng dữ liệu vẫn phải được di chuyển và array đích vẫn có thể được cấp phát. |
| `Integer` và `int` có thể thay thế nhau mà không có chi phí. | Boxing/unboxing có thể tạo wrapper, cache hoặc NPE khi unbox null. |
| `==` so sánh giá trị của wrapper. | Nó so sánh identity; dùng `equals()` hoặc primitive comparison. |
| Nối chuỗi bằng `+` luôn xấu. | Một biểu thức nối đơn giản thường được compiler tối ưu; nối tích lũy trong loop mới là điểm cần kiểm tra. |
| `StringBuilder` không allocation. | Builder có buffer, có thể resize và `toString()` tạo kết quả. |
| `substring()` luôn là view không copy. | Không có bảo đảm đó; các JDK hiện đại thường lưu nội dung substring độc lập. |
| `List.copyOf()` deep-copy mọi phần tử. | Nó tạo list không sửa đổi được, nhưng không clone object graph của phần tử. |
| Direct buffer luôn nhanh hơn heap buffer. | Lợi ích phụ thuộc workload, kích thước, I/O và chi phí lifecycle/native memory. |
| Object pool luôn nhanh hơn TLAB allocation. | Pool có thể tăng contention, live set và độ phức tạp; chỉ dùng khi có bằng chứng. |

## 16. Những điểm cần ghi nhớ

- Allocation tạo vùng nhớ mới; copying di chuyển dữ liệu hoặc reference. Một thao tác có thể làm cả hai.
- TLAB giúp nhiều allocation nhỏ nhanh, nhưng allocation rate cao vẫn tạo áp lực GC và memory bandwidth.
- Escape analysis/scalar replacement có thể loại bỏ allocation không escape; đây là tối ưu phụ thuộc JIT, không phải cam kết cho mọi object.
- Boxing đưa primitive vào wrapper; generic collection và object API có thể tạo boxing/unboxing ẩn. Primitive array/API giúp giảm wrapper khi phù hợp.
- Wrapper cache khiến một số giá trị có thể dùng chung object; không dùng `==` để so sánh giá trị wrapper.
- String immutable; `+` trong một biểu thức thường được tối ưu, nhưng nối tích lũy trong vòng lặp có thể tạo nhiều chuỗi trung gian và copy lặp lại.
- `StringBuilder` giảm intermediate String nhưng vẫn có buffer allocation, resize và kết quả `toString()`.
- Array/collection copy có thể cần để bảo vệ ownership; view tránh copy nhưng tạo aliasing và yêu cầu quản lý lifetime.
- Direct buffer và FFM native memory có vòng đời riêng; pool chỉ có lợi khi giới hạn, ownership và concurrency được quản lý.
- Dùng JMH để benchmark có warmup/fork/Blackhole và `-prof gc` để đo B/op; dùng JFR để tìm allocation stack trong workload thực.
- Tối ưu chỉ được xác nhận khi so sánh cùng semantics, tải đại diện, allocation rate, GC, CPU, throughput và tail latency.
