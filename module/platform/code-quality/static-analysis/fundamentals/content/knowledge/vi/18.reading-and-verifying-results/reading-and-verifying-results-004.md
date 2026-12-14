# Liên hệ cảnh báo với hợp đồng API hoặc yêu cầu nghiệp vụ

> **Bối cảnh:** Bài thuộc chương **Đọc và xác minh kết quả** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, từ CFG, data flow và abstract interpretation tới quy tắc phát hiện lỗi, nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, phân biệt false positive và tích hợp kiểm tra vào IDE, build, CI. Bài này tập trung vào một năng lực quan trọng: **đánh giá cảnh báo theo hợp đồng API và yêu cầu nghiệp vụ thực tế**, thay vì sửa máy móc theo thông báo của công cụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cảnh báo của analyzer**, **vi phạm hợp đồng API**, **vi phạm quy tắc lập trình** và **vi phạm yêu cầu nghiệp vụ**.
2. Chuyển một hợp đồng API thành các **tiền điều kiện**, **hậu điều kiện**, **bất biến**, **đường ngoại lệ** và **quyền sở hữu trạng thái/tài nguyên** có thể kiểm tra.
3. Truy ngược source, sink, call chain, path condition và dữ liệu heap để xác minh cảnh báo Java.
4. Xác định trách nhiệm sửa lỗi ở **caller**, **callee**, **hợp đồng**, **mô hình analyzer** hay **quy trình build**.
5. Nhận diện cảnh báo **true positive**, **false positive kỹ thuật**, **không phù hợp chính sách**, **rủi ro được chấp nhận** và **chưa đủ bằng chứng**.
6. Đánh giá các tình huống nullability, collection, parse/exception, SQL injection, quyền truy cập bản ghi, resource ownership và concurrency theo tiêu chí nghiệp vụ.
7. Xây regression test và ghi nhận quyết định triage để kết quả IDE/build/CI có thể được kiểm chứng về sau.

## 1. Vì sao một cảnh báo không tự quyết định đúng–sai của chương trình?

Một công cụ phân tích tĩnh có thể báo:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: ProfileService.java:42
Message: Result of findDisplayName() may be null
Sink: name.length()
```

Thông tin này có ích: một đường dữ liệu được công cụ mô hình hóa có thể đưa `null` tới phép dereference. Nhưng nó **chưa trả lời** những câu hỏi quan trọng:

- `findDisplayName` **được phép trả `null`** theo hợp đồng hay không?
- Nếu không tìm thấy tên, hệ thống phải **từ chối yêu cầu**, **trả mặc định** hay **dùng tên dự phòng**?
- Caller có bất biến bảo đảm tên luôn tồn tại trên đường tới `length()` không?
- Analyzer đã mô hình hóa đúng thư viện, điều kiện nhánh và phiên bản bytecode chưa?
- Nếu NPE thật sự xảy ra, đó có phải lỗi không chấp nhận được đối với nghiệp vụ này không?

Một cảnh báo là **tín hiệu cần kiểm tra một thuộc tính**. Hợp đồng API và yêu cầu nghiệp vụ cho biết **thuộc tính cần đúng là gì**; kiểm tra đường thực thi cho biết **mã có đáp ứng thuộc tính đó không**.

### 1.1. Ba lớp đánh giá độc lập

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Java semantics** | Mã có thể làm gì theo ngôn ngữ và JVM? | `null.length()` ném `NullPointerException` |
| **API contract** | Caller/callee được phép hoặc phải làm gì? | `findName` trả `Optional.empty()` khi không tìm thấy |
| **Business requirement** | Hệ thống cần hành xử thế nào cho người dùng/tài sản? | Nếu thiếu tên hiển thị, dùng `"Khách"`; không trả HTTP 500 |

Một đoạn code có thể đúng cú pháp Java nhưng vi phạm API contract. Một API có thể được gọi đúng hợp đồng nhưng **hợp đồng ấy không đủ để bảo vệ yêu cầu nghiệp vụ** (ví dụ truy cập sai tenant). Một rule style có thể phát hiện đúng vi phạm style nhưng không chỉ ra bug runtime.

### 1.2. Ví dụ phân biệt nhanh

```java
static String greeting(String name) {
    return "Xin chào, " + name;
}
```

Trong Java, nối chuỗi với tham chiếu `null` tạo văn bản `"null"`, không ném NPE tại phép nối đó.

- Nếu hợp đồng cho phép `null` biểu thị “chưa có tên”, code có thể **hợp lệ ở mức Java** nhưng trả nội dung `"Xin chào, null"` không mong muốn.
- Nếu yêu cầu nghiệp vụ là tên dự phòng `"Khách"`, code là **business bug** dù checker null dereference không cảnh báo.
- Nếu hợp đồng yêu cầu `name != null`, caller truyền `null` đã vi phạm tiền điều kiện, nhưng việc callee trả chuỗi lạ thay vì ném lỗi là lựa chọn cần được thiết kế/ghi rõ.

**Kết luận:** “Không có cảnh báo” không tương đương “đáp ứng nghiệp vụ”; “có cảnh báo” cũng không tương đương “hợp đồng bị vi phạm”.

## 2. Hợp đồng API gồm những gì?

**API contract** là tập giả định và cam kết có thể dùng khi gọi một thành phần. Nó có thể được thể hiện qua kiểu dữ liệu, tài liệu, annotation, interface, exception, test, specification hoặc quy tắc của framework.

Một cách tổ chức hữu ích:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Precondition (tiền điều kiện)** | Caller phải bảo đảm gì khi gọi? | `amount > 0`, `id != null` |
| **Postcondition (hậu điều kiện)** | Trên đường hoàn thành bình thường, callee phải bảo đảm gì? | Return khác `null`, balance không âm |
| **Invariant (bất biến)** | Điều gì phải luôn đúng tại những thời điểm quy định? | Stock không âm; order thuộc đúng tenant |
| **Exceptional behavior** | Khi đầu vào/trạng thái không hợp lệ, ném gì? | `IllegalArgumentException` nếu số lượng ≤ 0 |
| **Side effects** | Callee thay đổi những field, database hoặc tài nguyên nào? | Cập nhật stock sau giao dịch thành công |
| **Ownership/lifecycle** | Ai tạo, sử dụng, đóng tài nguyên? | Caller chịu trách nhiệm đóng `InputStream` |
| **Security contract** | Ai được phép thực hiện thao tác, dữ liệu nào được tin? | Chỉ chủ tenant mới xem được order |
| **Concurrency contract** | Có thread-safe, atomic hay idempotent không? | Đặt hàng đồng thời không được bán vượt tồn kho |

Không phải API nào cũng công bố đủ tám mục. Khi thiếu thông tin, cần hỏi người sở hữu API hoặc đối chiếu đặc tả nghiệp vụ; **không được tự đặt ra một hợp đồng chỉ vì analyzer báo**.

### 2.1. Cách diễn đạt bằng logic

Với một phương thức `f`, có thể viết theo dạng Hoare triple:

\[
\{P\}\ f\ \{Q\}
\]

Trong đó:

- `P`: tiền điều kiện trước khi thực hiện lời gọi;
- `Q`: hậu điều kiện mong đợi trên **đường hoàn thành bình thường**;
- Các đường `throw` cần điều kiện và kết quả ngoại lệ riêng.

Ví dụ khái niệm:

```text
API: applyDiscount(priceInCents, percent)

Precondition:
  priceInCents >= 0
  0 <= percent <= 100

Normal postcondition:
  result >= 0
  result <= priceInCents

Exceptional policy:
  invalid arguments -> IllegalArgumentException

Business invariant:
  không áp dụng chiết khấu vượt ngưỡng được phê duyệt
```

Đây là **hợp đồng giả định**. Công thức tính, làm tròn, giới hạn phần trăm và quyền phê duyệt đều phải được xác nhận với nghiệp vụ; analyzer không thể tự phát minh.

### 2.2. Hợp đồng thành văn và ngầm định

Hợp đồng có thể đến từ:

1. Tài liệu API và đặc tả sản phẩm đã phê duyệt;
2. Kiểu dữ liệu, chữ ký, Javadoc, annotation (`@Nullable`/`@NonNull` nếu được framework hỗ trợ);
3. Tiêu chuẩn giao tiếp và mã lỗi (HTTP status, domain exception);
4. Test được duy trì như acceptance criteria;
5. Bất biến trong domain model (quy tắc về tiền, quyền, tồn kho);
6. Thỏa thuận giữa caller/callee và phiên bản library cụ thể.

Một test hiện có là **bằng chứng về hành vi được mong đợi**, nhưng test cũng có thể cũ hoặc sai. Một comment có thể không còn đồng bộ với implementation. Khi hai nguồn mâu thuẫn, phải xác nhận **nguồn có thẩm quyền** thay vì chọn nguồn thuận tiện để bác cảnh báo.

## 3. Ví dụ trung tâm: `Map.get`, `null` và chính sách khi thiếu dữ liệu

Xét:

```java
import java.util.Map;

final class GreetingService {
    static int displayNameLength(Map<String, String> fields) {
        String name = fields.get("displayName");
        return name.length();
    }
}
```

Về Java semantics:

- Nếu `fields == null`, `fields.get(...)` có thể ném NPE;
- Nếu `fields` khác `null` nhưng khóa `"displayName"` thiếu hoặc giá trị ánh xạ là `null`, `name` là `null`;
- Nếu `name == null`, `name.length()` ném NPE.

Một analyzer báo `Possible null dereference` ở `name.length()` có thể có cơ sở.

**Nhưng cách sửa phụ thuộc hợp đồng:**

### 3.1. Hợp đồng A: tên hiển thị là trường bắt buộc

Nếu yêu cầu: *mọi yêu cầu hợp lệ phải có displayName khác null, thiếu thì báo lỗi đầu vào*, nên xác nhận rõ:

```java
import java.util.Map;
import java.util.Objects;

static int requiredDisplayNameLength(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields must not be null");
    String name = fields.get("displayName");

    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("displayName is required");
    }

    return name.length();
}
```

Ở đây `String.isBlank()` yêu cầu runtime Java hỗ trợ API tương ứng (từ Java 11). Cách kiểm tra `isBlank` là lựa chọn hợp đồng: một số hệ thống có thể cho phép tên chứa toàn khoảng trắng; cần đối chiếu nghiệp vụ.

**Kết quả:** Thay vì NPE ngẫu nhiên, đường dữ liệu thiếu hoặc trống được xử lý bằng ngoại lệ đã chọn. Nếu gọi từ HTTP controller, tầng web có thể map lỗi thành HTTP 400, nhưng Java method tự nó **không tự sinh HTTP status**.

### 3.2. Hợp đồng B: thiếu tên thì dùng dự phòng

Nếu yêu cầu: *không có displayName thì dùng "Khách"*, không nên ném lỗi:

```java
static String displayName(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields");

    String name = fields.get("displayName");
    if (name == null || name.isBlank()) {
        return "Khách";
    }
    return name;
}
```

Nơi sử dụng:

```java
String name = displayName(fields);
int length = name.length();
```

Hậu điều kiện của `displayName`: trên đường return bình thường và với đầu vào map hợp lệ, giá trị trả về **khác null**. Tuy nhiên chữ ký `String` một mình không truyền đạt đầy đủ hậu điều kiện cho mọi analyzer; cần model hoặc phân tích thân hàm.

### 3.3. Hợp đồng C: giá trị vắng mặt là một trạng thái được dự kiến

Có thể chọn API làm rõ tính tùy chọn:

```java
import java.util.Map;
import java.util.Optional;
import java.util.Objects;

static Optional<String> findDisplayName(Map<String, String> fields) {
    Objects.requireNonNull(fields, "fields");
    return Optional.ofNullable(fields.get("displayName"));
}
```

Caller phải chọn chính sách:

```java
String name = findDisplayName(fields).orElse("Khách");
```

Đừng viết:

```java
String name = findDisplayName(fields).get();
```

nếu không chắc `Optional` có giá trị: `Optional.get()` trên `Optional.empty()` ném `NoSuchElementException`, **không** phải NPE. Đổi `null` thành `Optional` chưa tự giải quyết xử lý trường hợp vắng mặt.

### 3.4. Một cảnh báo, ba sửa đổi không tương đương

| Hợp đồng | Khi `displayName` vắng mặt | Hướng xử lý |
| --- | --- | --- |
| Trường bắt buộc | Lỗi đầu vào | Validate và trả lỗi miền/API |
| Trường tùy chọn, có mặc định | Xử lý bình thường | Trả `"Khách"` hoặc giá trị dự phòng đã phê duyệt |
| Trường tùy chọn, cần caller quyết định | Trạng thái rõ ràng | `Optional<String>` hoặc kiểu kết quả miền |

Thêm `if (name == null) return 0;` chỉ để xóa cảnh báo có thể **sai nghiệp vụ** nếu thiếu tên phải bị từ chối hoặc cần tên dự phòng.

## 4. Lỗi thuộc caller hay callee?

Một số cảnh báo ở callee bắt nguồn từ việc caller vi phạm tiền điều kiện. Nhưng cũng có những API hứa chấp nhận `null` hoặc chuỗi rỗng, khi ấy việc callee dereference trực tiếp là lỗi của callee.

### 4.1. API yêu cầu input khác null

```java
import java.util.Objects;

static int requiredLength(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}

static int caller(String input) {
    return requiredLength(input);
}
```

Giả sử hợp đồng `requiredLength` yêu cầu `text != null`:

- Nếu `caller` nhận `null` hợp lệ từ API phía ngoài rồi truyền thẳng, caller chưa thực hiện bước chuyển hợp đồng thích hợp.
- `requiredLength` kiểm tra tiền điều kiện và ném NPE **chủ động**. Điều đó có thể đúng nếu API quy định NPE cho đầu vào vi phạm; nếu chính sách yêu cầu `IllegalArgumentException`, phải chỉnh cách báo lỗi.

Một checker báo “call with possibly null argument” có thể hữu ích ở **call site**, ngay cả khi callee đã dùng `requireNonNull`. Vấn đề đang được kiểm tra là **gọi đúng hợp đồng hay chưa**, không nhất thiết là “callee có thể crash bất ngờ”.

### 4.2. API hứa xử lý null

```java
static int optionalLength(String text) {
    // Hợp đồng: null được chấp nhận, nghĩa là "không có text"
    return text.length(); // Vi phạm hợp đồng nếu text == null
}
```

Ở đây caller truyền `null` có thể **đúng hợp đồng**; callee sai vì không xử lý nó.

Một implementation phù hợp với chính sách “thiếu trả 0”:

```java
static int optionalLength(String text) {
    return text == null ? 0 : text.length();
}
```

### 4.3. Kết luận trách nhiệm nên dựa trên contract boundary

| Trường hợp | Cần kiểm tra/sửa |
| --- | --- |
| Caller truyền giá trị ngoài precondition đã công bố | Caller hoặc tầng adapter trước boundary |
| Callee không đáp ứng postcondition với input hợp lệ | Callee |
| Precondition/postcondition không nhất quán với yêu cầu nghiệp vụ | Chủ sở hữu API và nghiệp vụ cùng làm rõ |
| Implementation đúng nhưng analyzer hiểu sai annotation/summary | Mô hình analyzer, rule hoặc context |
| Scanner quét bytecode cũ so với API mới | Build/scan provenance |
| Không có hợp đồng đáng tin, nhiều cách hiểu | Chưa kết luận TP/FP; cần xác định policy |

**Một lỗi có thể có nhiều điểm sửa hợp lệ.** Quyết định cuối cùng nên xét ownership, tính nhất quán API và ảnh hưởng tới các caller khác.

## 5. Ngoại lệ cũng là một phần của hợp đồng

Xét:

```java
static int parsePositive(String raw) {
    int quantity = Integer.parseInt(raw);
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    return quantity;
}
```

Java `Integer.parseInt` có thể ném `NumberFormatException` với dữ liệu không parse được, kể cả `null`; `NumberFormatException` là lớp con của `IllegalArgumentException`.

Hợp đồng cần phân biệt:

- Với `"12"`: hoàn thành bình thường và trả `12`;
- Với `"0"` hoặc `"-3"`: ném `IllegalArgumentException` do kiểm tra giá trị;
- Với `"abc"` hoặc số vượt giới hạn `int`: `parseInt` ném `NumberFormatException`;
- Với `null`: `parseInt` ném `NumberFormatException`.

### 5.1. Một static warning có thể báo đúng exception nhưng không phải bug

Giả sử một rule báo *unchecked exception may escape* vì `parsePositive(null)` có thể ném lỗi.

Nếu API contract viết rõ:

> Đầu vào không parse được hoặc không dương là lỗi validation và phải bị từ chối.

thì đường ngoại lệ có thể là **hành vi mong đợi**. Nhưng vẫn cần biết nó được map như thế nào ở **boundary**. Một tầng web để `NumberFormatException` biến thành HTTP 500 thay vì 400 có thể vi phạm yêu cầu người dùng, dù hàm parse làm đúng điều nó được thiết kế.

### 5.2. Chuẩn hóa lỗi tại boundary khi nghiệp vụ yêu cầu

```java
static int parseQuantityForRequest(String raw) {
    try {
        int value = Integer.parseInt(raw);
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return value;
    } catch (NumberFormatException error) {
        throw new IllegalArgumentException(
            "quantity must be a valid positive integer", error);
    }
}
```

Ví dụ lựa chọn **chuẩn hóa NumberFormatException** thành IllegalArgumentException và giữ nguyên cause. Với `value<=0`, code ném IllegalArgumentException riêng, không bị `catch (NumberFormatException)` bắt lại.

Tùy đặc tả, có thể cần domain exception riêng thay vì `IllegalArgumentException`. **Không nên bắt mọi `RuntimeException` và trả thành công mặc định**, vì dễ che bug thật hoặc tạo hành vi nghiệp vụ sai.

### 5.3. Checked và unchecked không có cùng ý nghĩa

- `IOException` là checked exception, thường được khai báo/handle theo quy tắc Java.
- `NullPointerException`, `IllegalArgumentException` và `ArithmeticException` là unchecked.
- Không có `throws` trong chữ ký **không có nghĩa phương thức không thể ném unchecked exception**.

Khi đọc cảnh báo, hỏi: ngoại lệ **được phép theo hợp đồng**, **đã được boundary xử lý**, hay **sẽ thoát ra ngoài trái yêu cầu**?

## 6. Liên hệ cảnh báo với bất biến nghiệp vụ

Không phải mọi bất biến đều được mã hóa trong kiểu dữ liệu. Hãy xét hệ thống tồn kho.

Hợp đồng giả định của thao tác đặt chỗ:

1. `quantity > 0`;
2. Không cho phép đặt vượt stock;
3. Không để stock âm;
4. Hai yêu cầu đồng thời không được đặt tổng số lượng lớn hơn stock ban đầu;
5. Thao tác thành công phải được ghi nhận bền vững nếu hệ thống giao dịch yêu cầu.

### 6.1. Một implementation đúng về số học tuần tự nhưng chưa đủ về đồng thời

```java
final class Inventory {
    private int available;

    Inventory(int available) {
        if (available < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = available;
    }

    boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        if (quantity > available) {
            return false;
        }

        available -= quantity;
        return true;
    }

    int remaining() {
        return available;
    }
}
```

Với một thread, caller tuân hợp đồng, `available` ban đầu không âm và `quantity > 0`, phép trừ sau guard không tạo stock âm.

Nhưng nếu **hai thread cùng dùng một instance `Inventory`** mà không có synchronization, chúng có thể cùng đọc số hàng cũ trước khi cập nhật. Không có bảo đảm atomicity đối với chuỗi kiểm tra rồi trừ.

Một bug checker chỉ kiểm tra **possible negative integer** có thể không báo, nhưng yêu cầu nghiệp vụ “không over-reserve khi đồng thời” vẫn chưa được bảo đảm.

### 6.2. Một lựa chọn sửa trong phạm vi một JVM/object

```java
final class Inventory {
    private int available;

    Inventory(int available) {
        if (available < 0) {
            throw new IllegalArgumentException("negative stock");
        }
        this.available = available;
    }

    synchronized boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }

    synchronized int remaining() {
        return available;
    }
}
```

`synchronized` giúp bảo vệ trạng thái của **cùng instance trong một JVM** khi tất cả truy cập đều tuân cách đồng bộ tương ứng.

Nó **không tự** bảo đảm tính nguyên tử giữa nhiều JVM, database, message processing và dịch vụ phân tán. Nếu stock được lưu ở database, cần giao dịch, điều kiện cập nhật/locking hoặc cơ chế nghiệp vụ tương ứng.

### 6.3. Phân biệt ba phát biểu

| Phát biểu | Kết luận |
| --- | --- |
| “Phương thức không chia cho 0.” | Có thể đúng và không liên quan trực tiếp tồn kho |
| “Stock không âm khi chạy tuần tự với đầu vào hợp lệ.” | Có thể chứng minh bằng guards |
| “Hệ thống không bao giờ over-reserve trong production.” | Cần thêm mô hình concurrency, persistence và phân phối |

**Quy tắc:** Đánh giá cảnh báo đúng **thuộc tính được rule kiểm tra**, đồng thời đánh giá yêu cầu nghiệp vụ còn thiếu qua test/review khác.

## 7. Bảo mật: SQL an toàn chưa đồng nghĩa quyền truy cập đúng

Giả sử một dịch vụ tìm order theo ID.

### 7.1. SQL injection và authorization là hai hợp đồng khác nhau

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static String lookupOrderStatus(Connection connection, long orderId)
        throws SQLException {
    String sql = "SELECT status FROM orders WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("status") : null;
        }
    }
}
```

Giả sử `orderId` đến từ HTTP request, câu SQL dùng **bind parameter** đúng cho giá trị ID. Một rule SQL injection có thể không báo.

Nhưng nếu người dùng của tenant A có thể gửi ID thuộc tenant B và đọc trạng thái order đó, hệ thống vi phạm **quy tắc phân quyền**, dù không có SQL injection.

### 7.2. Hợp đồng quyền truy cập cần được thể hiện

Ví dụ giả định: *người dùng chỉ được đọc order trong tenant đã xác thực của họ*.

```java
static String lookupOwnOrderStatus(Connection connection,
                                   long orderId,
                                   long authenticatedTenantId)
        throws SQLException {
    String sql = """
        SELECT status
        FROM orders
        WHERE id = ? AND tenant_id = ?
        """;

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, orderId);
        statement.setLong(2, authenticatedTenantId);

        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("status") : null;
        }
    }
}
```

Đây là Java text block (Java 15+). **Điều kiện quan trọng:** `authenticatedTenantId` phải đến từ **ngữ cảnh xác thực đáng tin**, không được lấy nguyên văn từ query parameter do client tự khai rồi coi là quyền hợp lệ. Hệ thống cũng phải xác định chính sách khi không tìm thấy hoặc không đủ quyền: trả `null`, domain result, 404/403 ở HTTP boundary tùy đặc tả.

### 7.3. Cảnh báo đúng về nguồn nhưng cần đối chiếu sink

Một taint analyzer có thể nói `orderId` chịu ảnh hưởng từ HTTP. Điều đó **không tự** chứng minh SQL injection khi ID được bind bằng `PreparedStatement`. Nhưng nó cũng **không chứng minh authorization đã đúng**.

| Rule/cảnh báo | Property đang xét | Câu hỏi nghiệp vụ bổ sung |
| --- | --- | --- |
| SQL injection | Dữ liệu đầu vào có thành cú pháp SQL không? | Có cần phân quyền bản ghi không? |
| Missing authorization | Caller có quyền truy cập tài nguyên không? | Tenant/user nào sở hữu order? |
| Possible null return | Query có thể không có dòng | Thiếu order nên trả 404, Optional hay lỗi miền? |
| Sensitive data exposure | Dữ liệu có đi tới nơi không được phép? | Trường nào được phép hiển thị? |

Sự khác nhau giữa những thuộc tính này là lý do **không thể dùng “scan sạch” làm bảo đảm đáp ứng mọi điều kiện bảo mật**.

## 8. Cảnh báo tài nguyên và hợp đồng quyền sở hữu

Một checker phát hiện “resource not closed” không thể được xử lý chính xác nếu không biết **ai sở hữu quyền đóng**.

### 8.1. API nhận tài nguyên do caller sở hữu

Giả sử hợp đồng:

> `firstLine(reader)` đọc tối đa một dòng; **không đóng** `reader`, caller quản lý vòng đời.

```java
import java.io.BufferedReader;
import java.io.IOException;

static String firstLine(BufferedReader reader) throws IOException {
    return reader.readLine();
}
```

`BufferedReader.readLine()` trả `null` khi EOF, nên caller còn cần xử lý hậu điều kiện này.

Một sửa đổi không đúng hợp đồng:

```java
static String firstLineAndClose(BufferedReader reader)
        throws IOException {
    try (reader) {
        return reader.readLine();
    }
}
```

Cú pháp `try (reader)` cần Java hỗ trợ resource đã khai báo trước và effectively final (Java 9+). Phương thức này **đóng** reader khi rời khối, trái hợp đồng “borrowed resource”. Có thể gây lỗi ở caller muốn tiếp tục đọc.

### 8.2. API tạo tài nguyên thì phải quản lý quyền sở hữu rõ ràng

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Ở đây phương thức **tạo** reader và không trả nó ra ngoài, nên tự đóng qua try-with-resources là hợp lý.

**Kết luận triage:** Nếu một rule đòi đóng reader ngay trong `firstLine` của trường hợp 8.1, cần xem model ownership; không tự sửa làm thay đổi hợp đồng. Nhưng nếu `readFirstLine` của 8.2 không đóng reader, đó có thể là bug thật về resource lifecycle.

### 8.3. Những câu hỏi cần kiểm tra

- Resource được tạo ở đâu?
- Được truyền vào như tài nguyên **borrowed** hay chuyển quyền ownership?
- Callee có thể đóng trước khi caller dùng tiếp không?
- Resource có thoát qua return hoặc field không?
- Khi ném exception, cơ chế cleanup có chạy không?
- Có nhiều alias cùng giữ cùng resource không?

## 9. Hợp đồng dữ liệu và những cảnh báo dễ bị sửa sai

### 9.1. Array bounds: chỉ số có hợp lệ theo nghiệp vụ?

```java
static String selectSeat(String[] seats, int position) {
    return seats[position];
}
```

Java có thể ném `NullPointerException` nếu `seats==null` hoặc `ArrayIndexOutOfBoundsException` nếu chỉ số ngoài phạm vi.

Nhưng yêu cầu nghiệp vụ có thể là:

- Seat positions được đánh số **từ 1**, trong khi chỉ số mảng Java từ 0;
- Giá trị `position == 0` không hợp lệ dù truy cập `seats[0]` không lỗi;
- Seat cuối đã đặt thì không được chọn dù index hợp lệ.

Một checker bounds chỉ chứng minh **an toàn chỉ số**; nó không chứng minh **đúng quy tắc đặt ghế**.

Ví dụ chuyển từ hợp đồng vị trí 1-based:

```java
static String selectSeat(String[] seats, int position) {
    if (seats == null) {
        throw new IllegalArgumentException("seats must not be null");
    }
    if (position < 1 || position > seats.length) {
        throw new IllegalArgumentException("seat position out of range");
    }
    return seats[position - 1];
}
```

Với `position >= 1`, phép trừ `position - 1` không overflow xuống miền âm. Nhưng code trên **chưa kiểm tra ghế trống/đã đặt**, vì yêu cầu đó chưa được mã hóa.

### 9.2. Số học đúng Java, sai đơn vị nghiệp vụ

```java
static long totalPrice(long priceInCents, long quantity) {
    return priceInCents * quantity;
}
```

Một rule integer overflow có thể cảnh báo phép nhân. Nếu dùng `long`, phép nhân có thể overflow do Java dùng số nguyên có biên. Cách xử lý kỹ thuật có thể là:

```java
static long totalPrice(long priceInCents, long quantity) {
    if (priceInCents < 0 || quantity < 0) {
        throw new IllegalArgumentException("negative amount");
    }
    return Math.multiplyExact(priceInCents, quantity);
}
```

`Math.multiplyExact` ném `ArithmeticException` khi overflow, thay vì cho kết quả wrap. Nhưng **hợp đồng nghiệp vụ** phải quyết định:

- Có cho phép quantity bằng 0 không?
- Có hạn mức số lượng/giá trị giao dịch không?
- Nếu overflow phải trả lỗi miền nào?
- Tiền có dùng đơn vị cents nguyên hay số thập phân, chính sách làm tròn thế nào?

Sửa overflow không tự giải quyết sai đơn vị, currency hoặc chính sách giá.

### 9.3. Default value có thể che dữ liệu bất hợp lệ

```java
static int requestedQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException error) {
        return 1;
    }
}
```

Một reviewer có thể thấy không còn lỗi parse thoát ra ngoài. Nhưng nếu nghiệp vụ yêu cầu **từ chối giá trị không hợp lệ**, cách trả `1` làm một yêu cầu sai trở thành thao tác hợp lệ không được người dùng xác nhận.

**Quy tắc:** Không đánh giá sửa lỗi chỉ bằng “cảnh báo biến mất”; phải đối chiếu các **đầu ra và đường ngoại lệ** với acceptance criteria.

## 10. Tài liệu và annotation: bằng chứng, không phải phép màu

Một API có thể công bố:

```java
/**
 * Finds a customer nickname.
 *
 * @return nickname or null when no nickname has been set.
 */
static String findNickname(long customerId) {
    // Implementation omitted in this teaching example.
    return null;
}
```

Javadoc đã thể hiện return có thể `null`. Caller không được dereference mù quáng.

Một framework có thể dùng annotation:

```java
// Ví dụ giả định: @Nullable thuộc bộ annotation được dự án hỗ trợ.
@Nullable
String findNickname(long customerId);
```

**Cẩn trọng:** `@Nullable` trong ví dụ không có import cụ thể. Java/JVM có nhiều hệ annotation với nghĩa/retention khác nhau. Phải đọc tài liệu của **đúng annotation và analyzer**, không giả định mọi annotation đều được hiểu giống nhau.

### 10.1. Annotation sai có thể tạo false negative

Nếu implementation thực sự trả `null` nhưng hợp đồng được ghi `@NonNull` và analyzer tin annotation mà không phân tích thân, nó có thể **không báo** tại caller. Vấn đề không biến mất trong runtime.

### 10.2. Quy tắc xác minh

1. Kiểm tra annotation có được scanner nhận không;
2. Kiểm tra version và retention/target nếu có liên quan;
3. Xác nhận implementation tuân thủ hợp đồng;
4. Tìm các wrapper hoặc interface implementation khác;
5. Nếu sửa annotation, chạy lại test và scan, không chỉ quan sát số cảnh báo giảm.

## 11. Từ cảnh báo đến bằng chứng: kiểm tra khả năng đường đi

Một trace có thể là:

```text
Source:
  repository.find(id) returns MaybeNull

Call chain:
  controller -> service -> mapper -> formatName

Sink:
  formatName: name.trim()

Analyzer state:
  name = MaybeNull
```

Để xác minh, không chỉ đọc các tên phương thức. Cần kiểm tra **điều kiện mà trace cần thỏa**.

### 11.1. Đường giả do mất tương quan

```java
static int lengthIfAllowed(boolean allowed) {
    String value = null;

    if (allowed) {
        value = "ready";
    }

    if (allowed) {
        return value.length();
    }

    return 0;
}
```

Một analyzer path-insensitive có thể gộp `value=null` và `value="ready"` sau `if` thứ nhất, rồi báo NPE ở `length()`.

Nhưng trên mọi đường thực tế đến `length()`, `allowed==true` nên `value=="ready"`. Cảnh báo chỉ do trạng thái trừu tượng giả là **false positive kỹ thuật** cho vị trí này.

**Lưu ý:** Cần xác định đúng source/bytecode và điều kiện nhánh; không phải cứ nhìn thấy hai `if (allowed)` là đủ trong chương trình có side effects, concurrency hoặc các hàm thay đổi trạng thái giữa hai lần kiểm tra.

### 11.2. Một thay đổi nhỏ biến cảnh báo thành lỗi thật

```java
static int lengthAlways(boolean allowed) {
    String value = null;

    if (allowed) {
        value = "ready";
    }

    return value.length();
}
```

Với `allowed=false`, `value==null` tại `length()`. Đây là witness cụ thể gây NPE.

### 11.3. Đừng đánh đồng “chưa tìm được witness” với “đã loại trừ lỗi”

Nếu dữ liệu đến từ database, thread khác, external service hoặc tập đầu vào lớn, vài test không tái hiện **không chứng minh** đường lỗi không khả thi.

Có thể phân loại:

- **Có chứng cứ vi phạm:** input/trạng thái và đường thực thi gây lỗi;
- **Có chứng cứ loại trừ:** precondition, invariant, guard hoặc API semantics chứng minh đường lỗi không thể xảy ra;
- **Chưa đủ chứng cứ:** trace có khả năng lỗi nhưng thiếu thông tin;
- **Ngoài phạm vi rule:** report không kiểm tra thuộc tính nghiệp vụ đang được hỏi.

## 12. Phân loại cảnh báo theo kỹ thuật và chính sách

Một nhãn “false positive” dễ bị lạm dụng khi nhóm không thích cảnh báo. Nên dùng các nhóm rõ ràng:

| Phân loại | Định nghĩa thực dụng | Ví dụ |
| --- | --- | --- |
| **True positive / bug thật** | Có đường khả thi vi phạm rule hoặc hợp đồng áp dụng | Caller truyền `null` vào API bắt buộc non-null |
| **Technical false positive** | Công cụ báo vi phạm nhưng đường được mô hình không khả thi theo đúng code/semantics | Join hai nhánh mâu thuẫn rồi báo NPE |
| **Policy mismatch** | Rule phát hiện đúng điều nó định nghĩa, nhưng chính sách không phù hợp phạm vi dự án | Rule JavaDoc bắt mọi method private cũng phải có JavaDoc |
| **Accepted risk** | Rủi ro thật, được phê duyệt chấp nhận với điều kiện/thời hạn | Lỗi hiệu năng trong chức năng sắp ngừng dùng |
| **Unknown / inconclusive** | Chưa đủ bằng chứng hoặc analyzer thiếu model | Return bên ngoài không có summary |
| **Version/scope mismatch** | Cảnh báo trên binary/module khác bản cần đánh giá | Scanner đọc JAR cũ |
| **Not applicable** | Rule không áp dụng với tài sản hay ngữ cảnh đã xác định | Rule SQL injection gắn nhầm API không thực thi SQL |

### 12.1. Không nên chữa policy mismatch bằng sửa logic tùy tiện

Nếu quy tắc yêu cầu JavaDoc ở một chỗ theo style nhưng nhóm cho rằng không cần, giải pháp có thể là **đổi rule config hoặc policy**, không phải thay hành vi API.

Ngược lại, nếu rule phát hiện một phép chia thật sự có thể bằng 0, không nên bỏ qua chỉ vì một customer hiện tại luôn gửi số khác 0; **hợp đồng đầu vào cần được ghi rõ và bảo vệ ở boundary**.

### 12.2. Severity khác mức ưu tiên nghiệp vụ

- **Severity của rule:** Mức hậu quả kỹ thuật mặc định nếu vấn đề xảy ra;
- **Confidence:** Mức tin cậy của detector;
- **Exploitability/reachability:** Điều kiện thực tế để gây lỗi hoặc tấn công;
- **Business criticality:** Mức quan trọng của hệ thống/chức năng;
- **Remediation priority:** Quyết định kết hợp tác động, tính khả thi, quyền truy cập và thời hạn.

Một NPE ở endpoint báo cáo dùng nội bộ có thể ưu tiên khác một lỗi tenant isolation ở API thanh toán. Tuy nhiên, **ưu tiên thấp không làm lỗi thành false positive**.

## 13. Quy trình triage cảnh báo có hệ thống

Một quy trình thao tác dành cho kỹ sư Java:

1. **Xác nhận đúng artifact:** commit, classpath, phiên bản JDK, scanner, rule, file và method. Nếu scanner quét bytecode cũ, kết quả không đại diện mã mới.
2. **Đọc đúng thuộc tính của rule:** Null dereference, overflow, resource leak, taint, SQL injection, race hay coding standard?
3. **Xác định sink:** Phép toán/API nào bị cho là vi phạm?
4. **Tìm source và đường truyền:** Đầu vào, return, heap field, mảng, static state, callback, external library.
5. **Đọc hợp đồng API:** Precondition, postcondition, ngoại lệ, side effects, ownership, nullability và trạng thái missing.
6. **Đọc yêu cầu nghiệp vụ:** Trạng thái nào được chấp nhận, lỗi nào phải báo, quyền nào cần bảo đảm?
7. **Kiểm tra đường đi:** Guard, path condition, điều kiện call-site, dynamic dispatch và lỗi xảy ra trước sink.
8. **Kiểm tra thông tin thiếu:** Unsupported call, annotation, summary, concurrency, timeout, suppression.
9. **Tạo witness hoặc chứng minh bất khả thi:** Test cụ thể hoặc lập luận về invariant; ghi giả định.
10. **Phân loại và giao trách nhiệm:** Caller, callee, API design, model, build, policy hoặc accepted risk.
11. **Chọn sửa đổi đúng hợp đồng:** Validation, fallback, API signature, authorization, prepared statement, resource management, đồng bộ.
12. **Xác minh và lưu bằng chứng:** Regression test, scan lại, review và CI report trên đúng artifact.

### 13.1. Checklist câu hỏi tối thiểu cho một issue

| Câu hỏi | Bằng chứng |
| --- | --- |
| Đây là rule nào và định nghĩa vi phạm ra sao? | Rule documentation, rule version |
| Code nào thực sự được scan? | Commit, class/JAR hash, build ID |
| Có đường dữ liệu tới sink không? | CFG/call graph/taint trace |
| Điều kiện nào cần đúng để xảy ra lỗi? | Path condition, constraints, input witness |
| API cho phép input/return nào? | Javadoc, type, annotation, spec |
| Nghiệp vụ đòi output hoặc exception nào? | Acceptance criteria, error code policy |
| Có quyền truy cập và invariant gì? | Authorization design, transaction requirements |
| Bảo vệ nào đang có và đúng ngữ cảnh không? | Guard, sanitizer, API semantics |
| Đã kiểm tra các đường ngoại lệ và side effects chưa? | Test/summary/exception CFG |
| Có thể kết luận TP/FP chưa? | Witness hoặc chứng minh loại trừ |
| Sau sửa có làm đổi hành vi được phép không? | Unit/integration/contract tests |
| Kết quả đã được ghi lại ở đâu? | Issue/PR/CI evidence |

## 14. Test phải kiểm tra hợp đồng, không chỉ làm cảnh báo biến mất

Một regression test tốt nên phân biệt **đầu vào hợp lệ**, **đầu vào không hợp lệ**, **ranh giới** và **đường ngoại lệ**.

Giả sử chính sách nghiệp vụ:

> Số lượng đặt hàng phải là số nguyên dương trong khoảng 1–1000; input ngoài miền phải bị từ chối.

Implementation:

```java
final class QuantityParser {
    static int parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("quantity is required");
        }

        final int quantity;
        try {
            quantity = Integer.parseInt(raw);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                "quantity must be an integer", error);
        }

        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException("quantity out of range");
        }

        return quantity;
    }
}
```

Các test minh họa với JUnit 5 (cần dependency JUnit trong dự án):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class QuantityParserTest {
    @Test
    void validBoundaries() {
        assertEquals(1, QuantityParser.parse("1"));
        assertEquals(1000, QuantityParser.parse("1000"));
    }

    @Test
    void invalidValuesAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse(null));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("0"));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("1001"));
        assertThrows(IllegalArgumentException.class,
            () -> QuantityParser.parse("abc"));
    }
}
```

Nếu “sửa” bằng `return 1` khi `raw == null`, các test sẽ phát hiện việc vi phạm hợp đồng dù một null warning nào đó đã biến mất.

### 14.1. Contract test khác implementation-detail test

- **Contract test:** Kiểm tra output, ngoại lệ, invariants và tác dụng phụ người gọi được phép kỳ vọng.
- **Implementation-detail test:** Kiểm tra việc dùng helper nội bộ hay thứ tự gọi một dependency cụ thể, đôi khi giòn khi refactor.

Ưu tiên contract tests cho hành vi nghiệp vụ; dùng implementation-specific tests khi cần xác minh những thuộc tính như API có dùng `PreparedStatement` thay vì ghép SQL.

### 14.2. Tập test không thể thay thế toàn bộ chứng minh tĩnh

Một số đầu vào hữu hạn không bao phủ mọi path, heap state, call graph và thread interleavings. Test là **bằng chứng cụ thể**; phân tích tĩnh cung cấp **bao phủ/xấp xỉ có điều kiện**. Kết hợp hai loại bằng chứng thay vì coi bên nào tuyệt đối.

## 15. Đưa kết quả triage vào IDE, build và CI

Một pipeline có thể hiển thị:

```text
Static analysis: SUCCESS
New High issues: 0
Existing issues: 18
Quality gate: PASS
```

Những dòng trên chỉ cho biết **gate đã được thỏa theo cấu hình và đầu vào được quét**. Chúng không chứng minh:

- 18 issue cũ đã được sửa;
- Tất cả endpoint đều tuân hợp đồng;
- Không có bug phân quyền hoặc bất biến nghiệp vụ;
- Mọi dependency và dynamic class được phân tích;
- Scanner hoàn tất không timeout;
- Artifact deploy trùng artifact đã quét.

### 15.1. Chuẩn hóa metadata cho quyết định review

```text
Rule ID / scanner version:
Code revision / artifact hash:
Finding location / sink:
Source and call chain:
API precondition/postcondition:
Business requirement / owner:
Expected exceptional behavior:
Path condition / witness:
Missing models or assumptions:
Classification: TP / FP / Policy mismatch / Unknown / Accepted risk
Remediation and regression tests:
Reviewer / review date / next action:
```

Không cần điền tất cả trong mọi issue nhỏ, nhưng với cảnh báo bảo mật hoặc lỗi quan trọng, bản ghi này giúp người khác hiểu tại sao issue được đóng hoặc chấp nhận.

### 15.2. Baseline và suppression

- **Baseline:** Chấp nhận tạm thời tập issue đã biết làm mốc so sánh; không đồng nghĩa đã sửa.
- **Suppression:** Chỉ định một cảnh báo/rule bị bỏ qua; cần lý do kỹ thuật, phạm vi hẹp và cơ chế xem lại.
- **False positive:** Có chứng cứ detector đánh giá sai tình huống cụ thể.
- **Accepted risk:** Vấn đề có thật nhưng quyết định quản trị chấp nhận, không được đổi nhãn thành FP.

Nếu một cảnh báo NPE thuộc đường không thể tới do framework guarantee nhưng tool thiếu model, có thể bổ sung contract/model hoặc suppress cục bộ với bằng chứng. Nếu là NPE thật, không dùng annotation để “hợp thức hóa” code runtime.

## 16. Một sơ đồ quyết định thực hành

```mermaid
flowchart TD
    A["Nhận cảnh báo static analysis"] --> B{"Đúng source/bytecode, rule, config?"}
    B -->|"Không"| M["Sửa phạm vi/build mapping rồi scan lại"]
    B -->|"Có"| C["Xác định property + sink"]
    C --> D["Đọc API contract + yêu cầu nghiệp vụ"]
    D --> E{"Có đường thực thi khả thi vi phạm không?"}
    E -->|"Có"| F{"Vi phạm contract/policy áp dụng?"}
    F -->|"Có"| G["True positive: sửa và thêm test"]
    F -->|"Không"| H["Rule/policy mismatch hoặc behavior được chấp nhận"]
    E -->|"Không, đã chứng minh"| I["Technical false positive / cải thiện model"]
    E -->|"Chưa đủ dữ liệu"| J["Unknown: nghiên cứu thêm, không tự đóng"]
    G --> K["Scan lại đúng artifact + lưu bằng chứng"]
    H --> K
    I --> K
    J --> L["Bổ sung thông tin: caller, heap, library, test"]
```

Sơ đồ là **quy trình suy luận**, không phải thuật toán quyết định hoàn hảo. Khi có đường vi phạm hợp đồng nhưng analyzer báo do một nguyên nhân khác, cần tách các vấn đề trước khi đóng issue.

## 17. Những sai lầm cần tránh

| Sai lầm | Vì sao sai | Thực hành tốt hơn |
| --- | --- | --- |
| Thấy NPE warning là trả 0 ngay | 0 có thể là dữ liệu sai nghiệp vụ | Xác nhận null/missing policy |
| Thấy exception là bắt rồi im lặng | Che lỗi, thay đổi hợp đồng | Xử lý theo boundary và error policy |
| Thấy taint là xóa mọi input đặc biệt | Phá dữ liệu hợp lệ mà không bảo đảm an toàn | Dùng safe API/encoding đúng sink |
| Thấy SQL dùng PreparedStatement là kết luận có phân quyền | SQL injection và authorization là hai property khác | Xác minh tenant/user ownership |
| Thấy `close()` warning là đóng tài nguyên trong callee | Có thể đóng tài nguyên caller sở hữu | Xác nhận ownership |
| Thấy static scan sạch là bỏ qua race | Rule có thể không hỗ trợ concurrency | Kiểm tra hợp đồng atomic/thread-safe |
| Không tái hiện sau vài test thì gọi FP | Test hữu hạn có thể thiếu đường lỗi | Tìm witness hoặc chứng minh bất khả thi |
| Số cảnh báo giảm thì coi đã cải thiện chất lượng | Có thể đã suppress hoặc thay hành vi sai | Xem contract tests và risk |
| Dùng severity làm mức ưu tiên duy nhất | Thiếu reachability và criticality | Kết hợp impact, exploitability, business |
| Scan xanh là chứng minh ứng dụng đúng yêu cầu | Scanner chỉ kiểm tra một tập property | Kiểm tra đặc tả, review và acceptance test |


## 18. Bài tập thực hành theo hợp đồng

Mỗi bài yêu cầu **phân biệt kết luận kỹ thuật** của analyzer với **hành vi phải có theo hợp đồng**. Khi chưa đủ thông tin, hãy nêu rõ phần cần xác minh thay vì suy đoán.

### Bài 1 — API bắt buộc khác null

Hợp đồng: `requireCode` chỉ nhận mã khác `null`; null là input không hợp lệ và phải bị từ chối.

```java
static int requireCode(String code) {
    return code.length();
}

static int process(String codeFromRequest) {
    return requireCode(codeFromRequest);
}
```

Analyzer báo `Possible null argument` ở `process` và `Possible null dereference` trong `requireCode`. Nên sửa caller, callee hay cả hai? Khi nào `Objects.requireNonNull` phù hợp?

### Bài 2 — Trường tùy chọn và giá trị dự phòng

Yêu cầu: nếu `nickname` vắng mặt, giao diện hiển thị `"Khách"`, không được trả lỗi HTTP 500.

```java
static String banner(java.util.Map<String, String> data) {
    String nickname = data.get("nickname");
    return nickname.toUpperCase();
}
```

Viết một bản sửa nhất quán với nghiệp vụ. Vì sao chỉ ném `IllegalArgumentException` khi thiếu nickname có thể không đúng?

### Bài 3 — Không có NPE nhưng sai nghiệp vụ

```java
static String greeting(String name) {
    return "Hello " + name;
}
```

Hợp đồng: tên rỗng/thiếu phải hiển thị `"Guest"`. Nếu `name == null`, câu trả lời của Java là gì? Static checker không báo NPE thì có được coi là đạt yêu cầu không?

### Bài 4 — Cảnh báo parse và chính sách lỗi

Yêu cầu: `quantity` từ request phải thuộc `[1,1000]`. Dữ liệu không hợp lệ phải được báo cho client dưới dạng lỗi, không được âm thầm dùng giá trị khác.

```java
static int parse(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException error) {
        return 1;
    }
}
```

Tại sao code này có thể không còn cảnh báo unchecked exception nhưng vẫn vi phạm hợp đồng? Nêu các test biên cần có.

### Bài 5 — Optional chưa tự giải quyết missing data

```java
static java.util.Optional<String> find(String name) {
    return java.util.Optional.ofNullable(name);
}

static int length(String name) {
    return find(name).get().length();
}
```

Khi `name == null`, ngoại lệ nào xảy ra? Nếu missing được phép, cách xử lý nào đúng? Nếu missing bị cấm, caller nên nhận tín hiệu lỗi nào?

### Bài 6 — Phân quyền khác injection

Ứng dụng truy vấn bằng:

```java
String sql = "SELECT status FROM orders WHERE id = ?";
statement.setLong(1, orderIdFromRequest);
```

Analyzer SQL injection không báo. Hợp đồng nghiệp vụ: người dùng của tenant A không được xem order của tenant B. Cần bổ sung kiểm tra nào? Có thể dùng `tenantId` lấy từ request để thỏa điều kiện không?

### Bài 7 — Quyền sở hữu resource

Hợp đồng API: `firstLine(BufferedReader reader)` nhận reader do caller tạo và **không được đóng** nó. Analyzer báo `Resource not closed` trong method.

Bạn nên thêm `try (reader)` vào method không? Đưa ra cách review hoặc annotation/model cần xác minh.

### Bài 8 — Hết hàng trong môi trường đa luồng

```java
static final class Stock {
    int quantity = 1;

    boolean reserve() {
        if (quantity <= 0) {
            return false;
        }
        quantity--;
        return true;
    }
}
```

Yêu cầu: chỉ một request được thành công khi tồn 1 sản phẩm, kể cả khi hai thread cùng gọi trên một instance. Một rule số học có thể không báo. Mã đã thỏa nghiệp vụ chưa? Giải pháp trong một JVM và trong hệ thống nhiều node khác nhau thế nào?

### Bài 9 — False positive vì mất tương quan nhánh

```java
static int safe(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Analyzer báo NPE vì `value = MaybeNull` sau join. Có thể tạo đầu vào làm lỗi tại `length()` không? Đường đi nào bị mô hình gộp sai?

### Bài 10 — True positive với thay đổi một dòng

```java
static int unsafe(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    return value.length();
}
```

Cho witness gây NPE. Có nên đóng issue vì phương thức trong Bài 9 tương tự mà an toàn không?

### Bài 11 — Severity và business criticality

Có hai issue:

- Issue A: NPE có thể gây lỗi trang báo cáo nội bộ ít sử dụng.
- Issue B: thiếu kiểm tra tenant trong endpoint tải hóa đơn, cho phép đọc dữ liệu tenant khác, nhưng rule SQL injection không báo.

Vấn đề nào cần ưu tiên xác minh/corrective action theo rủi ro? Có thể kết luận chính xác về mức ưu tiên mà không biết môi trường và dữ liệu thực không?

### Bài 12 — Bytecode khác source

Source đang xem có guard `if (name == null) return "Guest";` nhưng bytecode report vẫn báo dereference từ `Map.get` mà không có guard.

Nêu những xác minh về version/build/artifact trước khi quyết định cảnh báo là false positive. Nếu release vẫn dùng class cũ, có nên suppress không?

### Bài 13 — Cảnh báo về tràn số và hợp đồng tiền

```java
static long total(long cents, long count) {
    return cents * count;
}
```

Yêu cầu: tổng tiền không âm, không được overflow, và phải từ chối số lượng vượt ngưỡng đặt hàng.

Nếu dùng `Math.multiplyExact` để loại overflow im lặng, đã đáp ứng hết hợp đồng chưa? Còn những preconditions nào?

### Bài 14 — Annotation không thay đổi runtime

Một API được gắn annotation `@NonNull` tại return, nhưng implementation có đường trả `null`. Analyzer tin annotation nên không báo ở caller.

Kết quả “scan sạch” có đủ chứng minh caller an toàn không? Cần sửa gì để contract và implementation thống nhất?

### Bài 15 — Phân biệt policy mismatch và technical false positive

Một rule JavaDoc báo thiếu tài liệu ở method private. Nhóm chỉ yêu cầu JavaDoc cho public API, và rule đang cấu hình kiểm tra cả private. Đây là bug runtime, false positive kỹ thuật hay policy mismatch?

Nếu rule về NPE báo vì path condition sai, tình huống đó thuộc loại nào?

### Bài 16 — Tài nguyên và ngoại lệ

```java
static String read(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.BufferedReader reader =
        java.nio.file.Files.newBufferedReader(path);
    return reader.readLine();
}
```

Method tạo resource và không chuyển ownership ra ngoài, nhưng không đóng resource. Một resource leak warning có thể là true positive không? Sửa theo hợp đồng và kể cả khi `readLine` ném `IOException`.

### Bài 17 — Truy nguyên cảnh báo taint

Một cảnh báo đi từ `HttpServletRequest.getParameter("name")` qua helper `makeQuery` đến `Statement.executeQuery(sql)`. Developer nói “chúng tôi đã validate đầu vào không quá 40 ký tự”.

Hợp đồng “tối đa 40 ký tự” đã giải quyết SQL injection chưa? Phòng vệ nào phù hợp hơn, và còn điều kiện nghiệp vụ nào cần xác nhận?

### Bài 18 — Triager không có đủ dữ liệu

Analyzer ghi `unknown external call` trong đường đi dẫn tới sink. Một test đơn lẻ trên môi trường staging không tái hiện lỗi. Có nên đánh dấu `false positive` không? Hãy nêu tình trạng phân loại hợp lý và bước tiếp theo.

## 19. Gợi ý đáp án

- **Bài 1:** Cần thống nhất precondition. Caller ở boundary nên validate/thực hiện chuyển đổi hợp đồng trước khi gọi; callee có thể dùng `Objects.requireNonNull` để fail fast và làm rõ quy tắc không chấp nhận null. Nếu contract yêu cầu một domain exception cụ thể, dùng loại phù hợp. Đừng mặc định caller là nơi duy nhất có trách nhiệm vì còn nhiều caller khác.
- **Bài 2:** Có thể chọn `String name = data.get("nickname"); return (name == null || name.isBlank() ? "Khách" : name).toUpperCase();` nếu đúng policy về viết hoa. Hoặc áp dụng fallback sau `toUpperCase` nếu contract yêu cầu tên khác; tránh ném lỗi khi missing là trạng thái hợp lệ. Cũng cần xử lý `data==null` theo tiền điều kiện.
- **Bài 3:** Với `name==null`, Java trả `"Hello null"` do nối chuỗi, không tự ném NPE. Không đạt nghiệp vụ `"Guest"`; scanner null dereference im lặng không chứng minh đúng business contract.
- **Bài 4:** Trả `1` cho `"abc"` khiến yêu cầu sai âm thầm thành số lượng hợp lệ. Còn thiếu kiểm tra 0, âm, >1000. Test `null`, `"abc"`, `"0"`, `"-1"`, `"1"`, `"1000"`, `"1001"` và số quá giới hạn `int`. Chọn exception/error response theo hợp đồng.
- **Bài 5:** `Optional.get()` trên `empty` ném `NoSuchElementException`. Nếu missing được phép, dùng `orElse`/`map`/kiểu kết quả; nếu không, dùng `orElseThrow` với exception được hợp đồng quy định. `Optional` không tự chọn chính sách.
- **Bài 6:** Cần ràng buộc truy vấn hoặc bước authorization theo tenant đã xác thực, không tin tenant ID do request tự khai. `PreparedStatement` ngăn ghép SQL value thành cú pháp, nhưng không kiểm tra quyền xem bản ghi.
- **Bài 7:** Không nên thêm `try (reader)` nếu callee không sở hữu reader. Caller chịu trách nhiệm đóng; xác minh rule có model borrowed resource/ownership, ghi contract và xử lý cảnh báo bằng mô hình/suppression hẹp nếu chứng minh đúng.
- **Bài 8:** Chưa bảo đảm khi concurrent. Trong phạm vi một instance/JVM, có thể đồng bộ phần check-and-decrement; trong nhiều node, cần transactional update/locking hoặc cơ chế phân phối phù hợp. Không suy từ “không có arithmetic warning” ra tính nguyên tử.
- **Bài 9:** Không có input boolean làm NPE tại `length()`. Chỉ khi `enabled=true` mới đọc, và khi đó đã gán `"ok"`; mô hình join mất quan hệ giữa `enabled` và `value`.
- **Bài 10:** `enabled=false` khiến `value==null` khi dereference. Đây là lỗi thật; không được viện dẫn code tương tự nhưng có guard trước chỗ đọc.
- **Bài 11:** Thiếu tenant isolation thường có tác động bảo mật/dữ liệu nghiêm trọng và đáng ưu tiên xác minh, nhưng quyết định thứ tự cuối cần xét reachability, dữ liệu thực, quyền và SLA. Không áp dụng severity của SQL injection cho bug authorization riêng.
- **Bài 12:** Kiểm tra source commit, bytecode input path, build timestamp/ID, `javap`, JDK, dependency và JAR/hash release. Nếu release vẫn dùng class cũ có lỗi, cảnh báo có thể là true positive cho release; không suppress chỉ vì source mới đã sửa.
- **Bài 13:** `Math.multiplyExact` tránh overflow im lặng bằng cách ném `ArithmeticException`, nhưng còn kiểm tra `cents>=0`, `count` trong khoảng cho phép, currency/unit, hạn mức và error policy. Cần xác nhận exception phù hợp boundary.
- **Bài 14:** Không. Annotation là giả định cho analyzer, không tự buộc implementation runtime luôn khác null. Cần sửa code/return contract hoặc annotation và kiểm thử các đường có thể trả null.
- **Bài 15:** JavaDoc issue đúng theo rule đang cấu hình nhưng không phù hợp chính sách của nhóm → policy mismatch, không nhất thiết technical false positive. NPE từ path condition không khả thi trên đúng binary → technical false positive.
- **Bài 16:** Có cơ sở true positive resource leak vì callee tạo reader mà không đóng; dùng `try (BufferedReader reader = Files.newBufferedReader(path)) { return reader.readLine(); }` để đóng ở cả normal và exceptional exit.
- **Bài 17:** Giới hạn độ dài chưa bảo vệ cú pháp SQL; nên dùng `PreparedStatement` và bind value. Còn cần xác định quyền truy cập, hợp đồng trường name, trường hợp thiếu, loại DB và nghiệp vụ.
- **Bài 18:** Ghi `unknown/inconclusive`. Cần xác minh thư viện, call graph, summary, classpath, path condition và test thêm đường khả nghi; không gọi FP chỉ vì staging không tái hiện.

## 20. Cách ghi nhận kết quả một bài triage hoàn chỉnh

Ví dụ mẫu điền giả định:

```text
Issue: POSSIBLE_NULL_DEREFERENCE
Location: GreetingService.displayNameLength
Finding source: Map.get("displayName")
Sink: String.length()

API contract:
  displayName is optional; missing value must display fallback "Khách"

Business requirement:
  Missing displayName must not cause HTTP 500

Feasibility:
  Empty map -> Map.get returns null -> length() throws NPE

Classification:
  True positive under current API and business contract

Proposed fix:
  Return fallback name on missing/blank; keep boundary null policy explicit

Regression evidence:
  test missing, null, blank, valid name; rerun analyzer on current artifact

Reviewer note:
  Do not replace missing name with length 0 without business approval
```

Đây là một **mẫu minh họa**, không phải kết quả thực tế từ repository. Mẫu tốt ghi rõ **vì sao vấn đề vi phạm hợp đồng**, chứ không chỉ chép lại nội dung cảnh báo của scanner.

## 21. Tổng kết

- **Cảnh báo static analysis là đầu mối kỹ thuật, không phải bản đặc tả nghiệp vụ.** Muốn kết luận, phải đối chiếu với Java semantics, API contract và yêu cầu sản phẩm.
- **Hợp đồng API** gồm tiền điều kiện, hậu điều kiện, ngoại lệ, tác dụng phụ, quyền sở hữu tài nguyên, quyền truy cập và quy tắc đồng thời tùy loại API.
- **Với cùng một cảnh báo nullability**, xử lý “bắt buộc”, “tùy chọn có fallback” và “trả trạng thái Optional” có thể khác nhau hoàn toàn.
- **Caller hay callee chịu trách nhiệm** tùy hợp đồng tại boundary. Sửa bằng cách trả giá trị mặc định hoặc ném exception sai policy có thể làm hết cảnh báo nhưng tạo bug nghiệp vụ.
- **Không có NPE hoặc SQL injection warning không chứng minh nghiệp vụ đúng.** Chẳng hạn, một query có bind parameter vẫn có thể thiếu kiểm tra tenant.
- **Resource ownership và concurrency** đòi hỏi thuộc tính riêng: đóng tài nguyên trong callee có thể sai khi caller sở hữu; guard tồn kho tuần tự không tự bảo đảm atomicity.
- **False positive kỹ thuật**, **policy mismatch**, **accepted risk**, **unknown** và **bug thật** là những trạng thái khác nhau. Không dùng suppression hoặc số cảnh báo giảm để thay thế xác minh hành vi.
- **Trace phải được kiểm chứng:** source, sink, caller/callee, path condition, heap alias, thư viện và artifact được quét.
- **Regression test nên kiểm tra yêu cầu hợp đồng** qua input hợp lệ, thiếu dữ liệu, ranh giới và đường ngoại lệ; test hữu hạn bổ sung cho phân tích tĩnh chứ không thay thế hoàn toàn.
- **Trong IDE/build/CI**, ghi rule/version, commit/artifact, kết luận TP/FP/unknown, quyết định sửa, test và giới hạn còn lại để review có thể tái lập.

**Thuật ngữ:** API contract, precondition, postcondition, invariant, exceptional behavior, nullability, ownership, business rule, acceptance criteria, authorization, tenant isolation, taint source, sink, call chain, path condition, false positive, true positive, policy mismatch, accepted risk, incomplete analysis, regression test, source–bytecode provenance.

**Định hướng tham khảo:** *Java Language Specification* về điều kiện, ngoại lệ, số học, mảng và đánh giá biểu thức; tài liệu API/Javadoc của thư viện và framework đang sử dụng; các nguyên tắc secure coding về authorization, SQL parameterization và resource ownership. Tên rule, trace và hợp đồng nghiệp vụ trong bài là **ví dụ giảng dạy**, không phải khẳng định một sản phẩm static analysis cụ thể đã đưa ra những kết quả ấy.

