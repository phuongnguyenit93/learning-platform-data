# Quyền sở hữu, vòng đời tài nguyên và giới hạn khi có alias

## Mục tiêu học tập

Trong Java, bộ gom rác (*garbage collector — GC*) giúp thu hồi bộ nhớ của các đối tượng không còn truy cập được. Tuy nhiên, điều đó không thay thế việc **đóng đúng lúc những tài nguyên có vòng đời riêng**, chẳng hạn file, socket, kết nối cơ sở dữ liệu hoặc tài nguyên giữ lock. Một lỗi dễ gặp là có nhiều tham chiếu cùng trỏ tới một đối tượng tài nguyên (**alias**): phương thức này tưởng tài nguyên thuộc mình, phương thức khác cũng đóng nó, hoặc không ai nhận trách nhiệm đóng.

Đối với phân tích tĩnh mã nguồn và bytecode Java, phát hiện rò rỉ tài nguyên không chỉ là đếm số lệnh `close()`. Công cụ cần trả lời **ai sở hữu tài nguyên, nó có thể đi qua những nhánh nào, có thể bị đóng bởi tham chiếu nào, và có thoát ra khỏi phạm vi phân tích hay không**.

Sau bài học, bạn có thể:

- Phân biệt **bộ nhớ heap do GC quản lý** với **tài nguyên cần giải phóng tường minh**, cùng vai trò của `AutoCloseable` và `try-with-resources`.
- Giải thích **quyền sở hữu** (*ownership*), **mượn tài nguyên** (*borrowing*) và **chuyển giao quyền sở hữu** (*ownership transfer*) dưới dạng hợp đồng API trong Java.
- Xác định **may-alias**, **must-alias** và **points-to set**, phân tích ảnh hưởng của alias tới đóng tài nguyên và cập nhật trạng thái trên heap.
- Lần theo vòng đời `OPEN → CLOSED`, đường thoát sớm, ngoại lệ, wrapper và tài nguyên trả về từ phương thức.
- Đọc cảnh báo *resource leak*, *use after close*, *double close*, phân biệt trường hợp lỗi thật với *false positive* do thiếu thông tin ownership hoặc alias.
- Áp dụng quy ước API, test và phân tích tĩnh trong IDE, build, CI của dự án Java.

Bài thuộc chương **Bộ nhớ và alias** của học phần phân tích tĩnh mã nguồn và bytecode Java. Các khái niệm về quyền sở hữu được dùng để **mô tả hợp đồng và suy luận**; Java thông thường không có một bộ kiểm tra ownership bắt buộc ở cấp ngôn ngữ giống một số ngôn ngữ được thiết kế cho mục đích đó.

## 1. GC quản lý bộ nhớ, nhưng không thay thế quản lý tài nguyên

Xét hai tình huống:

```java
String text = new String("hello");
text = null;
```

Sau khi đối tượng chuỗi không còn reachable, GC có thể thu hồi bộ nhớ của nó khi phù hợp. Người viết Java không phải tự `free` bộ nhớ như trong C.

Ngược lại:

```java
InputStream in = Files.newInputStream(path);
int first = in.read();
// Thiếu close() hoặc try-with-resources.
```

`Files.newInputStream` thường mở một tài nguyên I/O bên dưới. Dù tham chiếu `in` không còn được dùng, **không có bảo đảm** tài nguyên sẽ được giải phóng kịp thời nhờ GC. Phần cứng, file descriptor, socket, handle hoặc trạng thái phía máy chủ có thể vẫn bị giữ. Vì vậy, hợp đồng sử dụng stream yêu cầu đóng khi đã dùng xong.

### 1.1. Ba thứ dễ bị đánh đồng

| Khái niệm | Đơn vị được nói đến | Ai/cái gì xử lý? | Rủi ro khi nhầm |
| --- | --- | --- | --- |
| **Bộ nhớ managed heap** | Đối tượng Java | GC thu hồi các đối tượng không còn reachable theo cơ chế runtime | Nghĩ rằng GC cũng kịp thời đóng mọi tài nguyên |
| **Tài nguyên ngoài heap hoặc logic** | File handle, socket, database connection, lock, transaction... | API và hợp đồng quản lý vòng đời, thường có `close`/`release`/`commit` hoặc `rollback` | Cạn pool/handle, treo transaction, mất dữ liệu |
| **Tham chiếu/alias** | Biến, field hoặc phần tử mảng trỏ tới một đối tượng | Ngữ nghĩa Java và phân tích points-to | Đếm biến thay vì đếm tài nguyên; đóng sai đối tượng hoặc bỏ sót trách nhiệm |

Một đối tượng có thể được GC quản lý **và đồng thời đại diện một tài nguyên phải đóng**. `AutoCloseable` cho phép thể hiện hành động đóng, nhưng giao diện này không tự khiến mọi đối tượng được đóng: code sử dụng vẫn phải thực hiện đúng hợp đồng.

### 1.2. `close()` không đồng nghĩa “hủy đối tượng”

Với đối tượng tài nguyên, `close()` là **thao tác theo hợp đồng của API**. Sau khi đóng, đối tượng Java có thể vẫn tồn tại trên heap và vẫn có tham chiếu trỏ tới nó. Không phải mọi phương thức của nó đều bị cấm gọi sau `close()`; điều đó tùy API. Một số thao tác I/O sẽ ném `IOException` hoặc `IllegalStateException`, trong khi một số đối tượng có `close` không gây tác dụng đáng kể.

Nói cách khác:

- **Mất tham chiếu** không tự động bảo đảm đã đóng tài nguyên.
- **Đóng tài nguyên** không có nghĩa đối tượng Java biến mất ngay.
- **Có `close()`** chưa đủ để suy ra thao tác có cùng tính chất trên mọi lớp.

## 2. Quyền sở hữu là hợp đồng trách nhiệm

**Owner** của một tài nguyên là thành phần chịu trách nhiệm **kết thúc vòng đời** của tài nguyên đó theo hợp đồng. Quyền sở hữu trong ví dụ dưới đây là quy ước thiết kế và phân tích, không phải thuộc tính mà mọi chương trình Java được trình biên dịch tự chứng minh.

Ba kiểu quan hệ thường gặp:

| Quan hệ | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Sở hữu (*owns*)** | Bên này phải đóng/giải phóng khi vòng đời hợp lệ kết thúc | Phương thức tự mở `InputStream` và dùng trong phạm vi của nó |
| **Mượn (*borrows*)** | Có quyền dùng trong phạm vi được phép, **không tự ý đóng** nếu hợp đồng không giao trách nhiệm đó | Hàm đọc vài byte từ stream do caller quản lý |
| **Chuyển giao (*transfers*)** | Quyền đóng chuyển sang thành phần nhận; bên giao không tiếp tục sử dụng trái hợp đồng | Factory mở stream và trả về cho caller |

Ví dụ giao quyền sở hữu cho người gọi:

```java
static InputStream openReport(Path path) throws IOException {
    return Files.newInputStream(path);  // Caller chịu trách nhiệm đóng.
}

static void showFirstByte(Path path) throws IOException {
    try (InputStream stream = openReport(path)) {
        System.out.println(stream.read());
    }
}
```

`openReport` **không được** đóng stream trước khi trả về, nếu API hứa rằng caller nhận được một stream còn dùng được. Caller nhận quyền sở hữu và sử dụng `try-with-resources` để đóng.

Trong API thực tế cần ghi rõ chính sách này trong Javadoc, tên API, loại giá trị trả về hoặc annotation/framework hỗ trợ ownership. Không có một annotation ownership chuẩn chung mà mọi compiler/analyzer Java đều tự động hiểu như nhau.

### 2.1. Quyền sở hữu không nhất thiết gắn với “người tạo ra biến”

```java
InputStream resource = openReport(path);
InputStream otherName = resource;
```

Ở đây có **hai biến** nhưng chỉ **một đối tượng stream**, nên không tự nhiên xuất hiện hai owner chỉ vì có hai tham chiếu. Owner có thể là phương thức hiện tại; `otherName` chỉ là một alias trong cùng phạm vi đó.

Ngược lại, một phương thức có thể **nhận** stream từ caller nhưng được giao quyền đóng theo hợp đồng. Không nên suy luận “tham số thì luôn là borrowed” hoặc “stream do mình không trực tiếp `new` thì không phải đóng”.

### 2.2. Tư duy vòng đời kiểu trạng thái

Với một tài nguyên đóng được, bộ phân tích có thể dùng các trạng thái khái niệm:

- **`OPEN`**: tài nguyên còn mở và cần tuân thủ hợp đồng sử dụng.
- **`CLOSED`**: thao tác đóng đã được thực hiện thành công theo mô hình.
- **`TRANSFERRED`**: trách nhiệm đóng đã chuyển ra ngoài phạm vi hiện tại.
- **`UNKNOWN`**: không đủ thông tin xác định tài nguyên đã đóng, còn mở hay đã chuyển giao.

Một sơ đồ đơn giản:

```mermaid
flowchart TD
    A["Tạo/nhận tài nguyên"] --> B{"Hợp đồng ownership?"}
    B -->|"Sở hữu"| O["OPEN — current scope owns"]
    B -->|"Mượn"| L["BORROWED — caller/owner khác quản lý"]
    O -->|"close thành công"| C["CLOSED"]
    O -->|"trả về/giao hợp lệ"| T["TRANSFERRED"]
    O -->|"rời scope mà vẫn owns/open"| W["Potential resource leak"]
    L -->|"kết thúc sử dụng"| R["Trả quyền kiểm soát cho owner"]
    T --> N["Owner mới chịu trách nhiệm close"]
```

Đây là **mô hình để lập luận**, không phải máy trạng thái đúng nguyên xi của tất cả triển khai `AutoCloseable`. Một lời gọi `close` có thể ném ngoại lệ; API có thể quy định trạng thái sau lời gọi thất bại khác nhau. Bộ phân tích phải phản ánh hợp đồng cụ thể.

## 3. Alias: nhiều tham chiếu, một đối tượng

Trong Java, các biến kiểu tham chiếu giữ **tham chiếu tới đối tượng**, không tự sao chép đối tượng khi gán một biến cho biến khác.

```java
final class Box {
    int value;
}

Box first = new Box();
Box second = first;   // second là alias của first.
second.value = 42;

System.out.println(first.value);  // In 42.
System.out.println(first == second); // true
```

`first` và `second` trỏ tới **cùng một đối tượng**. Phép gán `second.value = 42` làm thay đổi trạng thái của đối tượng mà `first` cũng quan sát.

Điều tương tự xảy ra với tài nguyên:

```java
InputStream primary = Files.newInputStream(path);
InputStream alias = primary;

alias.close();
// primary vẫn là một tham chiếu Java, nhưng stream chung đã bị đóng.
```

Đây là lý do không thể phân tích vòng đời tài nguyên bằng cách theo dõi riêng từng **tên biến**. Trạng thái đóng gắn với **đối tượng/tài nguyên mà tham chiếu chỉ tới**, không chỉ tên tham chiếu thực hiện lời gọi `close`.

### 3.1. Must-alias, may-alias và không alias

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Must-alias** | Hai biểu thức tham chiếu **chắc chắn** cùng một đối tượng ở điểm đang xét (theo mô hình) | `b = a` và không có gán lại trước điểm xét |
| **May-alias** | Hai biểu thức **có thể** cùng trỏ tới một đối tượng, tùy đường đi | `chosen = flag ? a : b`; `a` hoặc `b` có thể khác nhau |
| **No-alias** | Hai biểu thức **không thể** trỏ cùng đối tượng trong phạm vi phân tích | Hai đối tượng được cấp phát riêng và chưa có phép gán nào làm các tham chiếu trùng nhau |

Đừng đồng nhất `equals` và alias. Hai đối tượng có thể có nội dung bằng nhau theo `equals` nhưng là **hai đối tượng khác nhau**. Phép `==` trên hai tham chiếu kiểm tra danh tính tham chiếu ở runtime; nó cũng không phải phương pháp đầy đủ để giải quyết alias tĩnh khi giá trị chưa biết.

### 3.2. Points-to set là mô hình của phân tích tĩnh

Công cụ **points-to analysis** thường gắn với mỗi biến một tập các đối tượng trừu tượng mà biến có thể trỏ tới.

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected;

if (useA) {
    selected = a;
} else {
    selected = b;
}
selected.close();
```

Gọi vị trí cấp phát cho `a` là `hA` và cho `b` là `hB`. Tại điểm sau `if`:

```text
Pts(a)        = {hA}
Pts(b)        = {hB}
Pts(selected) = {hA, hB}
```

Lệnh `selected.close()` có thể đóng tài nguyên **hA hoặc hB**, không phải cả hai trong một lần chạy. Tài nguyên **không được chọn** vẫn còn mở nếu không có đường xử lý khác. Nếu phương thức sở hữu cả hai, chỉ đóng `selected` là **không đủ**.

**Lưu ý:** points-to set được biểu diễn bằng đối tượng trừu tượng (thường gắn với vị trí cấp phát và có thể có ngữ cảnh), không bắt buộc là một đối tượng duy nhất cho mỗi lần cấp phát động. Điều này cũng tạo ra giới hạn độ chính xác.

### 3.3. Thay đổi alias theo thời gian

```java
Box a = new Box();
Box b = a;          // a và b must-alias.
b = new Box();      // b chuyển sang đối tượng khác.
b.value = 5;        // Không làm thay đổi a.value.
```

Một kết luận alias chỉ đúng tại **điểm chương trình và ngữ cảnh** đã phân tích. Sau phép gán lại `b`, quan hệ may/must-alias cần cập nhật.

## 4. Ví dụ lỗi: đóng qua alias rồi tiếp tục sử dụng

```java
static int readTwice(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    InputStream shared = stream;

    int first = shared.read();
    shared.close();

    int second = stream.read(); // Đọc sau khi tài nguyên chung đã đóng.
    return first + second;
}
```

`stream` và `shared` cùng trỏ tới một stream. Sau `shared.close()`, lệnh `stream.read()` không được coi là đọc từ một stream còn mở chỉ vì tên biến `stream` chưa hề xuất hiện trong lời gọi `close`.

Với các stream file chuẩn, thao tác đọc sau khi đóng thường ném `IOException`. Nhưng **không phải mọi lớp `InputStream` đều có hành vi use-after-close giống nhau**; muốn xác nhận ngoại lệ cụ thể phải xét triển khai.

### 4.1. Vì sao “đóng hai lần” không luôn giống “lỗi hai lần giải phóng bộ nhớ”?

```java
InputStream a = Files.newInputStream(path);
InputStream b = a;

a.close();
b.close();
```

Một số API cho phép gọi `close` lặp lại mà không có hiệu ứng mới; một số API có thể không hỗ trợ hoặc sinh hiệu ứng riêng. Ví dụ hợp đồng `Closeable` trong Java quy định đóng một stream đã đóng **không có tác dụng**, nhưng không nên áp dụng quy tắc này cho tất cả loại `AutoCloseable` và mọi thành phần tài nguyên tùy biến.

Trong Java, vấn đề thường là **không rõ trách nhiệm đóng**, **đóng trước thời điểm cần dùng**, hoặc **tác dụng phụ của close**, hơn là “double free heap” theo nghĩa quản lý bộ nhớ thủ công.

### 4.2. Sửa theo vòng đời sở hữu

Nếu phương thức tự mở và sử dụng tài nguyên, cách rõ ràng là **một owner, một vùng vòng đời**:

```java
static int readTwoBytes(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        int first = stream.read();
        int second = stream.read();

        return first + second;
    }
}
```

`try-with-resources` giúp đóng `stream` khi rời block, bao gồm cả trường hợp `return` và ngoại lệ thông thường trong block. Nếu stream chưa có đủ hai byte, `read()` có thể trả `-1`; ví dụ này chỉ minh họa vòng đời, không phải đặc tả đầy đủ cho việc đọc đủ hai byte.

## 5. Try-with-resources: quản lý vòng đời theo phạm vi

Từ Java 7, cú pháp `try-with-resources` cho phép khai báo tài nguyên triển khai `AutoCloseable` để được đóng tự động khi kết thúc khối `try`.

```java
static long countBytes(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        long count = 0;
        while (stream.read() != -1) {
            count++;
        }
        return count;
    }
}
```

Đường đi bình thường hay `return` sớm đều đưa chương trình qua cơ chế đóng tài nguyên. Nếu phép đọc ném `IOException`, Java vẫn cố gắng gọi `close()` theo quy tắc của `try-with-resources`.

### 5.1. Vì sao tốt hơn đóng thủ công?

Đoạn dễ lỗi:

```java
static String load(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    byte[] bytes = stream.readAllBytes();
    stream.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

Nếu `readAllBytes()` ném ngoại lệ, lệnh `stream.close()` bị bỏ qua. Phiên bản an toàn hơn:

```java
static String load(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        byte[] bytes = stream.readAllBytes();
        return new String(bytes, StandardCharsets.UTF_8);
    }
}
```

Ví dụ sử dụng `InputStream.readAllBytes()`, có từ Java 9. Nếu dự án dùng Java cũ hơn, cần một cách đọc khác; nguyên lý `try-with-resources` vẫn giữ nguyên.

### 5.2. Ngoại lệ trong thân và khi đóng tài nguyên

Một đặc điểm quan trọng của Java:

- Nếu thân `try` ném ngoại lệ và `close()` cũng ném, **ngoại lệ từ thân** thường là ngoại lệ chính (*primary exception*).
- Ngoại lệ phát sinh từ `close()` được ghi nhận là **suppressed exception** có thể truy xuất qua `Throwable.getSuppressed()`.
- Khi khai báo nhiều tài nguyên trong `try-with-resources`, chúng được đóng theo **thứ tự ngược với thứ tự khởi tạo thành công**.

```java
try (InputStream first = Files.newInputStream(path1);
     InputStream second = Files.newInputStream(path2)) {

    process(first, second);
}
// second được đóng trước first.
```

Nếu khởi tạo tài nguyên thứ hai thất bại sau khi tài nguyên thứ nhất đã tạo thành công, Java vẫn cố gắng đóng tài nguyên thứ nhất. Không nên nghĩ rằng “đã ghi vào `try`” bảo đảm đóng thành công trong mọi hoàn cảnh: hành vi chính xác còn tùy kết quả của `close`, nhưng cấu trúc này giải quyết được rất nhiều lỗi thoát sớm.

### 5.3. Java 9 cho phép tái sử dụng biến hiệu quả final

Có thể dùng tài nguyên đã khai báo sẵn nếu biến là `final` hoặc *effectively final*:

```java
InputStream stream = Files.newInputStream(path);
try (stream) {
    consume(stream);
}
```

Đây là cú pháp **Java 9+**. Nếu dùng nó, phải hiểu hợp đồng rằng `try` sẽ đóng **chính đối tượng mà biến trỏ tới**. Nếu tài nguyên là borrowed và caller vẫn cần dùng sau đó, việc đưa tham số borrowed vào `try (stream)` thường sai về trách nhiệm ownership.

## 6. Mượn tài nguyên: đừng đóng thứ caller còn cần

Giả sử hàm chỉ muốn đếm byte từ một stream đã được truyền vào:

```java
static long countRemainingBytes(InputStream stream) throws IOException {
    long count = 0;
    while (stream.read() != -1) {
        count++;
    }
    return count;
}
```

Hàm này **không đóng** `stream`, theo giả thiết hợp đồng: tham số là **borrowed**. Caller có trách nhiệm quản lý vòng đời.

```java
try (InputStream stream = Files.newInputStream(path)) {
    long count = countRemainingBytes(stream);
    // Nếu muốn, caller vẫn có thể dùng stream trong cùng vòng đời.
}
```

Nếu thay hàm borrowed bằng:

```java
static long countRemainingBytes(InputStream stream) throws IOException {
    try (stream) {  // Java 9+: đóng luôn stream do caller đưa vào.
        return stream.transferTo(OutputStream.nullOutputStream());
    }
}
```

thì trách nhiệm đã thay đổi: hàm này **sẽ đóng** stream truyền vào. Đây không phải bản refactor tương đương với API borrowed ban đầu. Ngoài ra, `OutputStream.nullOutputStream()` là API Java 11+, còn `transferTo` của `InputStream` có từ Java 9; đoạn này chỉ để nêu sự khác biệt về ownership, không phải hướng dẫn tối ưu hàm đếm.

### 6.1. Hợp đồng ownership cần rõ ràng ở ranh giới API

Một API nhận `InputStream` nên trả lời những câu hỏi sau:

- Phương thức **có quyền đóng** stream không?
- Nếu phương thức ném ngoại lệ, ai đóng stream?
- Sau khi phương thức trả về, caller có thể tiếp tục sử dụng stream không?
- Phương thức có lưu tham chiếu vào field hoặc truyền cho thread khác không?
- Stream có thể bị đóng bởi wrapper mà phương thức tạo ra không?

Không nên dựa vào giả định “hàm nhận tham số thì tự khắc mượn”. Nếu API có chủ đích **nhận quyền sở hữu**, phải ghi hợp đồng rõ ràng, ví dụ “method always closes supplied stream, including on failure”.

### 6.2. Factory trả về tài nguyên: ownership transfer

```java
static BufferedReader openReader(Path path) throws IOException {
    return Files.newBufferedReader(path, StandardCharsets.UTF_8);
}

static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = openReader(path)) {
        return reader.readLine();
    }
}
```

Factory tạo và **chuyển giao** trách nhiệm đóng cho caller. Một analyzer chỉ nhìn thấy `openReader` có đường thoát bằng `return` không nên kết luận ngay là leak: tài nguyên đã **escape có chủ đích**. Để xác nhận an toàn toàn hệ thống, phải tiếp tục theo dõi quyền sở hữu ở caller.

## 7. Wrapper: đóng đối tượng nào, có đóng tài nguyên bên dưới không?

Java thường xây **chuỗi wrapper** quanh một tài nguyên:

```java
static String readHeader(Path path) throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                    Files.newInputStream(path),
                    StandardCharsets.UTF_8))) {
        return reader.readLine();
    }
}
```

Trong ví dụ chuẩn này, đóng `BufferedReader` sẽ đóng `InputStreamReader` bên dưới, rồi đóng `InputStream` mà nó bọc. Vì vậy, một `try-with-resources` quản lý **wrapper ngoài cùng** là một cách hợp lệ theo hợp đồng của các lớp Java này.

### 7.1. Không suy diễn rằng mọi wrapper đều có chính sách giống nhau

Một số wrapper được thiết kế để:

- **Sở hữu** và đóng tài nguyên bên trong.
- **Mượn** tài nguyên bên trong và không đóng nó.
- Cho phép cấu hình chính sách “leave open”.
- Giữ lại tài nguyên để dùng trong callback hoặc thread khác.

Ví dụ, nếu hàm tạo wrapper mới quanh một stream **borrowed**, đóng wrapper có thể vô tình đóng luôn tài nguyên của caller. Cần tra hợp đồng của lớp wrapper chứ không chỉ nhìn cấu trúc `new Wrapper(stream)`.

### 7.2. Hai alias không phải hai tài nguyên

```java
InputStream stream = Files.newInputStream(path);
BufferedInputStream buffered = new BufferedInputStream(stream);
```

Ở đây có hai đối tượng Java (stream bên dưới và wrapper), nhưng có **quan hệ sở hữu/đóng phụ thuộc** giữa chúng. Đóng `buffered` thường đóng stream bên dưới. Một analyzer chỉ đếm “hai đối tượng `AutoCloseable`, một lời gọi `close`” có thể báo leak giả nếu không mô hình hóa quan hệ giữa wrapper và tài nguyên gốc.

Với wrapper tùy biến, công cụ có thể không biết sự lan truyền `close`. Đây là trường hợp thực tế cần **library model**, hợp đồng hoặc xác minh thủ công khi đánh giá cảnh báo.

## 8. Đường ngoại lệ và rời phương thức quyết định có leak hay không

Xét mã:

```java
static String firstLine(Path path, boolean skip) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);

    if (skip) {
        return "skipped"; // Đã mở nhưng không đóng.
    }

    String line = reader.readLine();
    reader.close();
    return line;
}
```

Có ít nhất hai rủi ro:

1. **Nhánh `skip == true`:** trả về mà không đóng tài nguyên.
2. **Ngoại lệ từ `readLine()`:** bỏ qua `close()` và rời phương thức.

Giải pháp:

```java
static String firstLine(Path path, boolean skip) throws IOException {
    if (skip) {
        return "skipped"; // Chưa mở tài nguyên.
    }

    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Đây là ví dụ cho thấy cần xem **CFG và đường ngoại lệ**, không chỉ đếm số lần có từ khóa `close` trong phương thức.

### 8.1. Những điểm thoát phải được phân tích

| Điểm thoát | Nguy cơ | Thông tin analyzer cần |
| --- | --- | --- |
| Kết thúc block bình thường | Resource mở mà chưa đóng | Trạng thái tài nguyên tại cuối scope |
| `return` sớm | Bỏ qua dòng `close` phía sau | Đường tới từng `return` |
| `throw` hoặc API ném ngoại lệ | Bỏ qua cleanup thủ công | Exceptional CFG và hợp đồng ném ngoại lệ |
| Chuyển tài nguyên ra ngoài qua `return` | Bị hiểu nhầm là leak ở factory | Có transfer ownership không? |
| Gán vào field / collection | Vòng đời dài hơn scope hiện tại | Escape/alias, ai chịu trách nhiệm cuối cùng? |
| Truyền cho thread/callback | Owner có thể thuộc tác vụ khác | Thời điểm bàn giao, đồng thời và lifetime |

Không nên đánh dấu “leak” chỉ vì một tài nguyên còn mở ngay trước `return`: nếu `return` **trả chính tài nguyên cho caller nhận ownership** thì trách nhiệm đóng đã chuyển. Ngược lại, nếu trả về một giá trị `String` không chứa tài nguyên và không có hiệu ứng lưu giữ có chủ đích, tài nguyên bị bỏ quên có khả năng là lỗi.

## 9. Escape và vòng đời dài: tài nguyên sống ngoài phạm vi tạo

Một tài nguyên **escape** khi tham chiếu tới nó thoát khỏi phạm vi phân tích cục bộ, ví dụ qua giá trị trả về, field, callback, thread hoặc collection.

```java
final class Holder implements AutoCloseable {
    private final InputStream stream;

    Holder(Path path) throws IOException {
        this.stream = Files.newInputStream(path);
    }

    int nextByte() throws IOException {
        return stream.read();
    }

    @Override
    public void close() throws IOException {
        stream.close();
    }
}
```

Ở đây `Holder` **sở hữu** `stream` như một thành phần tài nguyên của đối tượng. Constructor mở tài nguyên, phương thức `close` của holder đóng nó. Caller nên quản lý holder:

```java
try (Holder holder = new Holder(path)) {
    System.out.println(holder.nextByte());
}
```

Nếu bộ phân tích chỉ nhìn constructor và không tìm thấy `stream.close()` ở đó, báo leak ngay có thể sai: vòng đời được **chuyển sang đối tượng Holder**. Nhưng nếu caller không đóng holder, rủi ro leak vẫn có thể tồn tại.

### 9.1. Escape không chứng minh đã an toàn

```java
static InputStream leakedLater(Path path) throws IOException {
    InputStream stream = Files.newInputStream(path);
    GlobalCache.add(stream); // Tham chiếu thoát sang collection toàn cục.
    return stream;
}
```

Việc có nhiều alias hoặc resource escape **không tự động bảo đảm** có owner rõ ràng. Cần biết ai đóng stream cuối cùng, lúc nào lấy ra khỏi collection và liệu người dùng khác còn đang đọc không.

Trong phân tích liên phương thức, summary hữu ích có thể ghi:

```text
openReport:
  returns: OPEN resource
  ownership: transfers to caller

Holder.close:
  effect: closes field stream

countRemainingBytes:
  parameter: borrowed stream
  effect: advances stream position; does not close
```

Đây là **hợp đồng minh họa**, không phải cú pháp annotation được Java compiler nhận trực tiếp.

## 10. Phân tích alias trên heap: cập nhật mạnh và cập nhật yếu

Tại điểm có nhiều đích trỏ tiềm năng, analyzer cần quyết định cách cập nhật trạng thái.

Giả sử:

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected = useA ? a : b;

selected.close();
```

Với points-to set:

```text
Pts(selected) = {hA, hB}
```

Vì `selected` có thể là `hA` **hoặc** `hB`, sau lệnh `close`:

- Nếu phân tích đường `useA == true`: `hA` có thể CLOSED, `hB` vẫn OPEN.
- Nếu phân tích đường `useA == false`: `hB` có thể CLOSED, `hA` vẫn OPEN.
- Sau khi **gộp** hai đường, trạng thái của từng đối tượng có thể là `{OPEN, CLOSED}`, thay vì khẳng định cả hai đã CLOSED.

Đó là lý do một phép cập nhật trạng thái của đối tượng có **nhiều đích alias khả dĩ** thường cần **weak update** (cập nhật yếu) nếu không giữ đường đi riêng. Một **strong update** (cập nhật mạnh) chỉ hợp lý khi công cụ biết đích lưu trữ chính xác và có đủ giả thiết về khả năng quan sát, alias và ngữ nghĩa thao tác.

### 10.1. Minh họa miền trạng thái trừu tượng

| Đối tượng trừu tượng | Trước `selected.close()` | Sau phép gọi, nếu gộp nhánh |
| --- | --- | --- |
| `hA` | `OPEN` | `MAYBE_OPEN_OR_CLOSED` |
| `hB` | `OPEN` | `MAYBE_OPEN_OR_CLOSED` |

Nếu analyzer cập nhật cả `hA` và `hB` thành chắc chắn `CLOSED`, nó có thể bỏ sót leak của tài nguyên không được chọn. Ngược lại, nếu chỉ coi cả hai vẫn chắc chắn `OPEN`, nó có thể báo sai thao tác đóng thật đã xảy ra.

Bài toán chính xác hơn khi kết hợp **điều kiện đường đi** với points-to set; nhưng chi phí phân tích sẽ tăng.

### 10.2. Phân tích ownership cũng cần trạng thái tại điểm kiểm tra

Ví dụ:

```java
InputStream stream = Files.newInputStream(path);
InputStream alias = stream;
alias.close();
stream.read();
```

Nếu phân tích tracking trạng thái theo **đối tượng**, `close` qua `alias` có thể làm `stream` thành tham chiếu tới tài nguyên CLOSED, dẫn tới cảnh báo use-after-close. Nếu chỉ theo biến, analyzer có thể **bỏ sót** đường ảnh hưởng.

Ở phía ngược lại, khi hai tham chiếu chỉ **may-alias**, cảnh báo use-after-close chỉ là **nguy cơ** cho một số đường; không phải mọi lời gọi `read` đều chắc chắn thất bại.

## 11. Phân tích vòng đời theo CFG và liên phương thức

Một analyzer tìm rò rỉ tài nguyên có thể dùng **typestate**: gắn trạng thái cho từng đối tượng tài nguyên và truyền nó qua các lệnh, nhánh, lời gọi.

Ví dụ các phép chuyển trừu tượng:

```text
acquire()      : UNALLOCATED → OPEN
read(resource) : yêu cầu OPEN theo hợp đồng API
close(resource): OPEN → CLOSED, hoặc trạng thái không chắc nếu close thất bại
transfer(res)  : OPEN owned-here → OPEN owned-elsewhere
return/throw   : kiểm tra các OPEN resource vẫn thuộc phạm vi hiện tại
```

Phép chuyển này chỉ là khung tư duy. Một analyzer thực tế cần phân biệt **may-close**, **must-close**, ownership transfer, khả năng đóng thất bại, phạm vi luồng điều khiển và thư viện.

### 11.1. Khi hai nhánh hội tụ

```java
InputStream stream = Files.newInputStream(path);
if (shouldClose) {
    stream.close();
}
use(stream);
```

Sau `if`, trạng thái của stream có thể là:

- `CLOSED` nếu nhánh `shouldClose` chạy và việc đóng thành công.
- `OPEN` nếu nhánh không chạy.

Phân tích **may** hợp hai khả năng thành `MAYBE_OPEN_OR_CLOSED`. Khi `use(stream)` cần stream mở, analyzer có thể báo **possible use-after-close**. Đây là cảnh báo hợp lý nếu cả hai nhánh đều khả thi và `use` không chấp nhận đối tượng đã đóng.

Ngoài ra, nếu `shouldClose == false` và không có cleanup sau đó, ta còn có **possible leak** ở đường không đóng. Một vị trí có thể liên quan **hai vấn đề khác nhau**: đọc sau đóng và không đóng ở đường khác.

### 11.2. Trong caller/callee, ai đóng?

```java
static void send(InputStream stream) throws IOException {
    transmit(stream);
}

static void caller(Path path) throws IOException {
    try (InputStream stream = Files.newInputStream(path)) {
        send(stream);
    }
}
```

Nếu `send` chỉ mượn stream, đây là thiết kế hợp lý. Nhưng nếu `transmit` có tác dụng đóng stream, caller có thể thấy đối tượng đã đóng trước khi kết thúc `try`. Phân tích chỉ nội phương thức không biết hiệu ứng của `transmit`; để phân tích chính xác cần **summary thư viện** hoặc đi vào thân phương thức được gọi.

Những thông tin summary có thể bao gồm:

- Tham số nào được **đọc**, **ghi**, **đóng**, **escape**.
- Giá trị trả về có **alias** với tham số nào không.
- Tài nguyên mới có được tạo và chuyển quyền sở hữu cho caller không.
- Những loại ngoại lệ có thể thoát, cùng trạng thái tài nguyên ở từng đường.
- Call site nào có quyền sở hữu và hợp đồng có được giữ qua các nhánh hay không.

### 11.3. Alias và vòng lặp có thể cần fixed point

Nếu tài nguyên được lưu trong mảng, collection hoặc đồ thị đối tượng, vòng lặp có thể thay đổi nhiều tham chiếu và trạng thái. Bộ phân tích truyền thông tin qua CFG và gộp ở các điểm hội tụ; khi có **cạnh quay lại**, nó thường cần lặp đến **điểm cố định**.

Việc hội tụ chỉ nói rằng mô tả trừu tượng **không còn thay đổi** theo các phương trình đã thiết kế. Nó không chứng minh các mô hình ownership, alias hoặc thư viện là đầy đủ.

## 12. Ranh giới của phân tích tĩnh khi có alias

Phân tích alias và ownership là một trong những bài toán khó vì đối tượng có thể đi qua tham số, field, collection, đa hình, reflection và nhiều luồng.

| Giới hạn | Tác động tới kết luận | Ví dụ |
| --- | --- | --- |
| **Points-to quá rộng** | Có nhiều alias giả → cảnh báo use-after-close/leak bảo thủ | `selected` được coi có thể trỏ cả hai stream |
| **Points-to thiếu đích** | Bỏ sót alias thật → *false negative* | Tham chiếu tới tài nguyên qua reflection không được mô hình hóa |
| **Không biết ownership transfer** | Factory trả resource bị báo leak dù caller sẽ đóng | `return Files.newInputStream(path)` |
| **Không biết wrapper ownership** | Báo thiếu đóng tài nguyên bên trong dù wrapper đã đóng | `BufferedReader` bọc `InputStreamReader` |
| **Thiếu exceptional CFG** | Bỏ sót leak khi `read` ném ngoại lệ | `close` chỉ có trên đường bình thường |
| **Thiếu thư viện/callback model** | Không biết lời gọi đóng, giữ tham chiếu hoặc chuyển quyền sở hữu | API tùy biến nhận stream |
| **Không theo dõi escape** | Báo leak sớm hoặc bỏ sót trách nhiệm dài hạn | Stream được lưu vào field hoặc trả về |
| **Đồng thời/thread khác** | Thứ tự đóng và dùng bị phân tích sai | Thread A đóng khi thread B đang đọc |
| **Giới hạn độ sâu/phân tích liên hàm** | Không thấy đường tới lời gọi `close` hoặc điểm gây leak | Chuỗi helper nhiều tầng |
| **Khác biệt contract của `AutoCloseable`** | Suy luận sai về close lặp, exception hoặc state | Close của lớp tùy biến có hiệu ứng riêng |

### 12.1. False positive: báo leak dù quyền sở hữu đã chuyển

```java
static InputStream create(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Nếu tool chỉ nhìn thấy một tài nguyên OPEN ở điểm `return`, nó có thể cảnh báo. Nhưng theo hợp đồng factory **chuyển ownership**, tài nguyên không bị thất lạc tại đây. Cần kiểm tra **caller có đóng** hay không.

Kết luận đúng không phải “hễ return stream là an toàn”: nếu caller bỏ quên đóng, leak có thể tồn tại ở caller. Bằng chứng phải theo ranh giới trách nhiệm.

### 12.2. False positive: có hai alias nhưng chỉ một tài nguyên

```java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
```

Nếu analyzer ngây thơ theo tên biến và đòi `a.close()`, nó có thể báo sai vì `b.close()` đã thao tác lên cùng đối tượng. Phân tích points-to chính xác về must-alias có thể tránh cảnh báo này.

### 12.3. False negative: “đã thấy close” nhưng thiếu một đường

```java
InputStream in = Files.newInputStream(path);
if (useImmediately) {
    in.close();
}
return 42;
```

Có lệnh `close` trong phương thức nhưng nhánh `useImmediately == false` rời phương thức khi tài nguyên còn mở. Công cụ chỉ tìm sự hiện diện của `close` mà không phân tích CFG có thể bỏ sót.

### 12.4. Kết quả chưa xác định không phải bằng chứng an toàn

Nếu phân tích dừng do timeout hoặc không mô hình hóa callback, báo cáo cần ghi rõ hạn chế. Không được chuyển **UNKNOWN / incomplete** thành “no leak” mà không có căn cứ. Ngược lại, cũng không nên mặc định mọi cảnh báo đều là lỗi thật khi call graph có nhiều cạnh giả.

## 13. Đồng thời: ownership không chỉ là một biến tại một thời điểm

Giả sử một stream được chia sẻ giữa hai tác vụ:

```java
InputStream stream = Files.newInputStream(path);

// Pseudocode: tác vụ A đọc từ stream; tác vụ B cũng giữ tham chiếu và có thể close.
startReaderTask(stream);
startClosingTask(stream);
```

Nếu hai tác vụ chạy đồng thời, lệnh `close` từ một tác vụ có thể xảy ra trong lúc tác vụ khác còn đang đọc. Không có một ràng buộc về **thời điểm sử dụng và đóng**, chỉ biết “cuối cùng có lệnh close” là chưa đủ.

Đối với đối tượng chia sẻ, quy trình đúng có thể cần:

- Một **owner độc quyền** chịu trách nhiệm vòng đời.
- Quy tắc **bàn giao** hoặc đồng bộ khi người dùng cuối cùng hoàn tất.
- Tránh để các borrower đóng tài nguyên nếu không được phép.
- Phối hợp `Future`, `join`, callback hoặc cơ chế tương ứng để bảo đảm tác vụ đã dùng xong trước khi đóng.

Không nên cho rằng `volatile` hoặc `synchronized` đơn lẻ tự giải quyết mọi giao thức ownership. Chúng chỉ bảo đảm những phần nhất định của quan hệ bộ nhớ/đồng bộ theo cách được dùng.

**Giới hạn phân tích:** theo dõi alias giữa thread, thứ tự happens-before và trạng thái tài nguyên khi tương tranh thường khó hơn phân tích nội phương thức. Một số công cụ Java không kiểm tra loại giao thức vòng đời này hoặc chỉ có thể cảnh báo một tập con các trường hợp.

## 14. Kiểm thử vòng đời thay vì chỉ kiểm tra kết quả trả về

Một phương thức có thể trả về dữ liệu đúng nhưng vẫn để resource mở. Khi thiết kế kiểm thử, ngoài kết quả nghiệp vụ, cần có cách kiểm tra **resource thực sự được đóng** theo hợp đồng.

Có thể dùng một đối tượng `AutoCloseable` giả để quan sát thao tác đóng:

```java
final class TrackingResource implements AutoCloseable {
    boolean closed;

    int read() {
        if (closed) {
            throw new IllegalStateException("already closed");
        }
        return 7;
    }

    @Override
    public void close() {
        closed = true;
    }
}

static int consumeAndClose(TrackingResource resource) {
    try (resource) { // Java 9+; phương thức nhận ownership theo hợp đồng.
        return resource.read();
    }
}
```

Test JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ResourceTest {
    @Test
    void closesOwnedResource() {
        TrackingResource resource = new TrackingResource();

        assertEquals(7, consumeAndClose(resource));
        assertTrue(resource.closed);
        assertThrows(IllegalStateException.class, resource::read);
    }
}
```

Test này **chỉ xác nhận hành vi của `TrackingResource` và `consumeAndClose` theo mô hình giả**. Nó không chứng minh mọi triển khai `AutoCloseable` hoạt động giống nhau, hoặc không có leak trên mọi nhánh trong ứng dụng. Nếu muốn kiểm tra đường ngoại lệ, viết thêm ca khiến thao tác trong block ném ngoại lệ và xác nhận cleanup vẫn chạy.

### 14.1. Những ca nên có

| Ca kiểm thử | Câu hỏi |
| --- | --- |
| Đường bình thường | Resource được đóng sau khi dùng xong không? |
| `return` sớm | Có bỏ quên resource đã mở không? |
| Ngoại lệ trong thân | Cleanup có xảy ra không? |
| Hai alias | Đóng qua một alias có thay đổi trạng thái resource chung không? |
| Borrowed parameter | Hàm có vô tình đóng resource của caller không? |
| Factory trả resource | Caller có nhận và đóng đúng tài nguyên không? |
| Wrapper | Đóng wrapper có đóng tài nguyên bên dưới theo hợp đồng không? |
| Dùng sau đóng | Có thao tác nào trên resource đã CLOSED không? |
| Đóng trong đồng thời | Tài nguyên có bị đóng khi tác vụ khác đang dùng không? |

Kết hợp test với phân tích tĩnh giúp tìm những nhánh mà bộ test chưa chạy, còn test có thể xác nhận một số cảnh báo bằng hành vi thực.

## 15. Sử dụng IDE, build và CI để kiểm tra ownership

Phân tích vòng đời tài nguyên có thể được cung cấp dưới nhiều tên như *resource leak*, *unclosed stream*, *unsatisfied obligation*, *use after close* hoặc *double close*. Tên rule, khả năng phát hiện và mức độ soundness khác nhau theo công cụ/phiên bản.

### 15.1. IDE và review

Khi thấy một cảnh báo:

1. Xác định **vị trí acquire** tài nguyên, ví dụ `newInputStream`, `getConnection`, `open`.
2. Tìm owner theo **hợp đồng API**, không suy từ tên biến.
3. Lần theo **mọi đường** sau acquire: bình thường, `return`, ngoại lệ, callback.
4. Kiểm tra `close` có thực sự áp dụng lên **cùng đối tượng** nhờ alias/points-to không.
5. Tìm xem ownership có **chuyển giao** qua `return`, field, wrapper hoặc lời gọi khác không.
6. Nếu sửa, ưu tiên làm rõ trách nhiệm và sử dụng `try-with-resources` khi phù hợp; không tự động bọc mọi borrowed resource trong một `try` đóng nó.
7. Nếu xác nhận false positive, ghi căn cứ và chỉ suppress phạm vi nhỏ.

### 15.2. Build và CI trong Java

Công cụ phân tích mã nguồn có thể dựa trên AST/CFG; công cụ phân tích bytecode như SpotBugs cần `.class` sau biên dịch. Một số rule về tài nguyên có thể dựa trên phép phân tích liên phương thức và mô hình thư viện, nhưng không nên mặc định mọi analyzer đều hiểu ownership transfer hoặc wrapper như nhau.

Ví dụ lệnh Maven:

```bash
mvn -B clean verify
```

Lệnh này chạy các plugin/goal đã được cấu hình trong lifecycle; nó **không tự động bật** mọi rule về tài nguyên hoặc khả năng phân tích alias. Cần khai báo analyzer thích hợp, phiên bản/cấu hình và ngưỡng kiểm tra trong `pom.xml` hoặc pipeline, tương tự với Gradle.

Một báo cáo CI hữu ích nên cung cấp:

- Rule ID, phiên bản công cụ và vị trí acquire/close.
- Đường CFG/lời gọi khiến resource có thể bị bỏ quên hoặc dùng sai.
- Loại nghĩa vụ ownership theo hợp đồng: owned, borrowed, transferred hay unknown.
- Có thiếu mô hình thư viện, points-to hoặc exceptional path không.
- Phân loại sau điều tra: lỗi thật, false positive có chứng cứ hoặc chưa đủ kết luận.

**Không có cảnh báo** chỉ nghĩa là công cụ không báo vấn đề trong phạm vi rule và mô hình đã chạy; không phải bằng chứng toàn bộ ứng dụng không rò rỉ tài nguyên.

## 16. Bài tập thực hành

### Bài 1 — Hai tên, một tài nguyên

```java
InputStream x = Files.newInputStream(path);
InputStream y = x;
y.close();
```

**Câu hỏi:** bao nhiêu đối tượng stream được mở? `x` và `y` có must-alias không? Có nhất thiết phải gọi thêm `x.close()` không?

**Đáp án gợi ý:** một đối tượng stream được mở. `x` và `y` trỏ cùng stream tại điểm xét. Nếu `close` qua `y` đã hoàn tất theo hợp đồng, không cần một lời gọi thứ hai chỉ vì còn tham chiếu `x`; việc close lặp có thể có hành vi tùy API cụ thể.

### Bài 2 — Chọn một trong hai stream

```java
InputStream a = Files.newInputStream(pathA);
InputStream b = Files.newInputStream(pathB);
InputStream selected = flag ? a : b;
selected.close();
```

**Câu hỏi:** lệnh cuối có đóng cả hai resource không? Nếu phương thức sở hữu cả a và b thì còn trách nhiệm nào?

**Đáp án gợi ý:** một lần chạy chỉ đóng stream được chọn; stream còn lại vẫn mở nếu không có cleanup khác. Nếu phương thức sở hữu cả hai, phải bảo đảm cả hai được đóng theo mọi đường, ví dụ dùng hai tài nguyên trong `try-with-resources`.

### Bài 3 — Borrowed hay transferred?

```java
static void inspect(InputStream stream) throws IOException {
    System.out.println(stream.read());
}
```

**Câu hỏi:** nếu hợp đồng nói `stream` là borrowed, method có nên tự gọi `close` không? Ai chịu trách nhiệm?

**Đáp án gợi ý:** không nên đóng theo hợp đồng borrowed; caller/owner chịu trách nhiệm quản lý vòng đời. Method có thể đọc và thay đổi vị trí trong stream, nên cũng cần tài liệu hóa hiệu ứng này nếu quan trọng.

### Bài 4 — Đường ngoại lệ

```java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
```

**Câu hỏi:** có đường nào gây leak không? Hãy đề xuất bản sửa.

**Đáp án gợi ý:** nếu `read()` ném `IOException` thì `close()` không chạy. Dùng:

```java
try (InputStream in = Files.newInputStream(path)) {
    return in.read();
}
```

### Bài 5 — Wrapper có được quyền đóng?

Một hàm nhận `InputStream` borrowed, sau đó tạo `BufferedInputStream` bọc stream và đóng wrapper trước khi trả về.

**Câu hỏi:** liệu caller vẫn dùng được stream không? Vì sao cần xem hợp đồng?

**Đáp án gợi ý:** `BufferedInputStream.close()` đóng stream bên dưới theo hợp đồng chuẩn, nên caller không thể mặc nhiên tiếp tục đọc stream như thể còn mở. Cần thiết kế lại API hoặc chọn wrapper phù hợp chính sách leave-open nếu được hỗ trợ; không nên bọc borrowed stream rồi tự đóng wrapper nếu hành vi này vi phạm ownership.

### Bài 6 — Phân loại false positive

```java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Analyzer báo “resource leak at return”.

**Câu hỏi:** có thể kết luận ngay đây là leak không? Phải kiểm tra gì?

**Đáp án gợi ý:** chưa thể. Nếu API chuyển ownership cho caller và caller đóng stream, factory không làm mất tài nguyên. Cần xem hợp đồng, điểm caller nhận và đóng. Nếu không ai đóng, leak có thể tồn tại ở ngoài factory.

### Bài 7 — Use-after-close theo nhánh

```java
InputStream stream = Files.newInputStream(path);
if (cancel) {
    stream.close();
}
int result = stream.read();
```

**Câu hỏi:** analyzer nên báo chắc chắn hay có thể use-after-close? Còn nguy cơ gì?

**Đáp án gợi ý:** nếu cả hai nhánh khả thi, nguy cơ là **possible use-after-close** khi `cancel == true`; khi `cancel == false`, stream vẫn có thể mở và không được đóng ở đoạn code hiện tại. Cần cấu trúc lại vòng đời, ví dụ đưa thao tác đọc vào một `try-with-resources` và xử lý nhánh cancel theo hợp đồng.

### Bài 8 — Alias qua field

```java
final class Service {
    private InputStream current;

    void set(InputStream stream) {
        current = stream;
    }
}
```

**Câu hỏi:** chỉ nhìn thấy `current = stream` có đủ để xác định ai đóng không? Những câu hỏi API nào phải trả lời?

**Đáp án gợi ý:** chưa đủ. Phải biết `set` nhận ownership hay chỉ giữ borrowed alias, phương thức đóng nào tồn tại, khi thay `current` có phải đóng resource cũ không, và caller có được tiếp tục dùng/đóng stream không. Mơ hồ ownership dễ gây leak hoặc đóng trước hạn.

## 17. Những điểm cần nhớ

1. **GC thu hồi bộ nhớ, không bảo đảm giải phóng kịp thời mọi tài nguyên.** Các API như file, socket và database connection thường cần quản lý vòng đời tường minh.
2. **Ownership là trách nhiệm đóng theo hợp đồng**, không tự gắn với mỗi tên biến. Cần phân biệt owner, borrower và việc chuyển quyền sở hữu.
3. **Alias** nghĩa là nhiều tham chiếu có thể trỏ tới cùng một đối tượng. `close` qua một alias làm thay đổi trạng thái **đối tượng chung**, không chỉ biến thực hiện lời gọi.
4. **Must-alias** cho biết chắc chắn cùng đối tượng; **may-alias** nói có khả năng cùng đối tượng. Points-to analysis thường dùng tập vị trí cấp phát trừu tượng để xấp xỉ quan hệ này.
5. **Try-with-resources** giúp đóng tài nguyên khi thoát block hoặc có ngoại lệ; không dùng nó để tự ý đóng resource mà API chỉ cho mượn.
6. **Wrapper, field, return và thread** có thể làm trách nhiệm đóng vượt ra ngoài phạm vi tạo resource. Escape không mặc nhiên là leak hay an toàn.
7. **Đường ngoại lệ và nhánh điều khiển** quyết định có leak hay use-after-close. Không thể chỉ đếm lệnh `close`; cần CFG, typestate và thông tin alias/ownership.
8. **Alias không chính xác** có thể tạo false positive hoặc false negative. Library model, virtual dispatch, reflection, concurrency và giới hạn phân tích là những nguồn bất định quan trọng.
9. **Kết luận phải có phạm vi và hợp đồng rõ ràng:** đối tượng nào, owner nào, đường đi nào, mô hình nào. “Không thấy leak” chưa phải chứng minh cả hệ thống không có leak.

Một cách thực hành hiệu quả là theo chuỗi **acquire → xác định owner → theo alias/escape → sử dụng → đóng hoặc chuyển giao → kiểm tra mọi đường thoát**. Khi đã xác định được từng bước, bạn có thể đọc cảnh báo phân tích tĩnh Java có căn cứ hơn và thiết kế API rõ trách nhiệm vòng đời, thay vì chỉ thêm `close()` vào chỗ công cụ báo lỗi.
