# Phân tích từng phần, liên module và toàn chương trình

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **phân tích từng phần** (*partial-program analysis*), **phân tích liên module** (*cross-module analysis*) và **phân tích toàn chương trình** (*whole-program analysis*) khi kiểm tra mã nguồn hoặc bytecode Java.
- Giải thích vì sao một lỗi đi qua nhiều phương thức không thể luôn được kết luận chính xác nếu chỉ xem thân hàm đang mở.
- Xác định vai trò của **đồ thị lời gọi** (*call graph*), **tóm tắt phương thức** (*method summary*), thông tin kiểu, luồng dữ liệu và các giả định ở ranh giới phân tích.
- Phân tích ảnh hưởng của gọi động qua interface, kế thừa, reflection, thư viện ngoài, đa module và mã chưa có trong phạm vi quan sát.
- So sánh khả năng bao phủ, độ chính xác, chi phí và thời điểm sử dụng các cấp độ phân tích trong IDE, build và CI.
- Đọc cảnh báo **false positive** và **false negative** dựa trên đường gọi, tiền điều kiện, hậu điều kiện và những thành phần thực sự đã được phân tích.

Bài thuộc chương **Liên phương thức** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun hướng tới nguyên lý phân tích tĩnh mã nguồn và bytecode Java, từ CFG, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi, nguy cơ bảo mật và đưa công cụ vào IDE, build, CI. Trong bối cảnh này, câu hỏi quan trọng không chỉ là **“công cụ đã nhìn thấy những dòng mã nào?”** mà còn là **“công cụ đã hiểu được những lời gọi và giả định nối chúng với nhau đến đâu?”**

## 1. Ba phạm vi phân tích và hai trục cần phân biệt

Xét một ứng dụng Java có ba thành phần:

```text
     Application/API
          |
          | call
          v
     Business Service
          |
          | call
          v
     Shared Library
```

Nếu lỗi phát sinh từ dữ liệu đầu vào ở API, được biến đổi ở service rồi gây ngoại lệ tại thư viện, ta cần theo dõi thông tin **qua nhiều ranh giới phương thức**. Nhưng điều đó **không nhất thiết buộc công cụ phải tải và phân tích toàn bộ mã của cả hệ thống ngay từ đầu**.

Có hai trục khác nhau:

1. **Phạm vi mã có sẵn:** một phương thức, một tập phương thức/tệp, một module, nhiều module hoặc toàn bộ tập mã được xem là chương trình.
2. **Mức liên kết ngữ nghĩa:** chỉ phân tích từng phương thức riêng lẻ (*intraprocedural*), hay theo dõi thông tin đi qua lời gọi và kết quả trả về (*interprocedural*).

Một công cụ có thể làm **phân tích liên phương thức trên một phần chương trình** bằng cách dùng tóm tắt cho những phương thức không có mã. Ngược lại, dù quét mọi tệp trong repository, nó vẫn có thể chỉ thực thi những quy tắc **nội phương thức** và bỏ qua đường dữ liệu xuyên hàm.

### Các khái niệm

| Phạm vi | Phần mã công cụ xem trực tiếp | Mục đích thường gặp | Giới hạn quan trọng |
|---|---|---|---|
| **Từng phần** (*partial*) | Một hoặc vài tệp, package, phương thức, phần mã thay đổi hoặc một đoạn đường gọi | Trả kết quả nhanh, khoanh vùng lỗi, kiểm tra ngay trong IDE | Những lời gọi vượt phạm vi cần có giả định hoặc summary; thiếu dữ kiện có thể giảm precision |
| **Liên module** (*cross-module*) | Nhiều module/artifact/phần hệ thống có quan hệ phụ thuộc | Theo dữ liệu từ API sang service, thư viện, repository | Cần biết phiên bản dependency, interface và hành vi có thể gọi tới |
| **Toàn chương trình** (*whole-program*) | Tập mã được xác định là “toàn bộ chương trình” ở một cấu hình/phạm vi phân tích | Xem các đường gọi, luồng dữ liệu, đối tượng và hiệu ứng trên phạm vi lớn | Phụ thuộc giả định *closed world*; hệ thống thực tế có reflection, native, mạng, plugin hoặc thư viện chưa mô hình |

Các cách tiếp cận **không loại trừ nhau**. Ví dụ, một công cụ có thể phân tích toàn bộ ứng dụng gồm nhiều Gradle module, nhưng dùng method summary cho JDK và thư viện ngoài. Hoặc phân tích một module và dùng summary của module khác mà không đọc lại toàn bộ bytecode.

### “Module” trong Java có thể chỉ nhiều thứ

**Module** ở đây chủ yếu có nghĩa một **đơn vị xây dựng, triển khai hoặc sở hữu mã** như Gradle subproject, Maven module, artifact JAR hoặc library. Java còn có **Java Platform Module System (JPMS)** với `module-info.java`, mô tả các `requires` và `exports`. Hai khái niệm có liên hệ nhưng không đồng nhất:

- Một Gradle/Maven module có thể đóng gói JAR **không phải JPMS module**.
- Quan hệ phụ thuộc lúc build không đồng nghĩa mọi lời gọi runtime đã được biết.
- Thông tin JPMS có thể giúp xác định khả năng truy cập module, nhưng **không tự chứng minh chính xác đồ thị lời gọi hoặc luồng dữ liệu**.

## 2. Ví dụ xuyên ba thành phần: nguy cơ `NullPointerException`

Đây là một ví dụ Java hoàn chỉnh ở mức cú pháp, được viết chung để dễ đọc nhưng có thể được đặt trong ba module thực tế:

```java
class Gateway {
    static String handle(String rawUser) {
        return GreetingService.greet(rawUser);
    }
}

class GreetingService {
    static String greet(String user) {
        String normalized = TextTools.normalize(user);
        return normalized.toUpperCase(java.util.Locale.ROOT);
    }
}

class TextTools {
    static String normalize(String input) {
        if (input == null) {
            return null;
        }
        return input.strip();
    }
}

class Demonstration {
    static void run() {
        String result = Gateway.handle(null);
        System.out.println(result);
    }
}
```

`String.strip()` có trong Java 11 trở lên. Khi `Demonstration.run()` gọi `Gateway.handle(null)`, `null` đi qua `Gateway` đến `GreetingService`, rồi vào `TextTools.normalize`. Phương thức `normalize` trả lại `null`, vì vậy `normalized.toUpperCase(...)` gây `NullPointerException`. Dòng `println` không được thực thi.

Đồ thị lời gọi và luồng giá trị:

```text
  Demonstration.run()
       |
       | rawUser = null
       v
  Gateway.handle(rawUser)
       |
       | user = rawUser
       v
  GreetingService.greet(user)
       |
       | normalized = TextTools.normalize(user)
       v
  TextTools.normalize(input)
       |  input == null
       v
     return null
       |
       | normalized == null
       v
  normalized.toUpperCase(...) ---> NullPointerException
```

Trong một phương thức độc lập, thông tin có thể không đủ để kết luận:

- Nhìn **chỉ `GreetingService.greet`**: chưa biết `TextTools.normalize` trả gì nếu không có mã hay summary.
- Nhìn **`GreetingService` và `TextTools`**: biết rằng `greet(null)` gây lỗi, nhưng chưa chắc có caller thực tế truyền `null`.
- Nhìn **toàn bộ đường gọi từ `Demonstration.run()`**: có một ca tái hiện cụ thể `Gateway.handle(null)`.

Sự khác biệt giữa **khả năng có lỗi** và **đường đi lỗi đã được chứng minh khả thi** là lý do phân tích liên phương thức cần nêu rõ phạm vi.

## 3. Phân tích từng phần: nhanh nhưng phải minh bạch về ranh giới

Phân tích từng phần có thể bắt đầu từ một phương thức đang được chỉnh sửa:

```java
static String greet(String user) {
    String normalized = TextTools.normalize(user);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

Nếu mã `TextTools` không được đưa vào phiên phân tích, một analyzer có các lựa chọn:

1. **Coi kết quả lời gọi là chưa biết**: `normalized` có thể là `null` hoặc không `null`; cảnh báo *possible null dereference* vẫn có cơ sở về **nguy cơ**.
2. **Dùng summary đã lưu hoặc annotation đáng tin cậy**: ví dụ biết `normalize(null) = null` và `normalize(nonNull)` cho kết quả non-null.
3. **Giả định một hợp đồng**: chỉ hợp lệ nếu ràng buộc ấy được xác nhận; giả định mọi kết quả đều non-null mà không có cơ sở có thể bỏ sót bug.
4. **Không phân tích sâu** và đánh dấu hạn chế, thay vì đưa ra kết luận mạnh về tính an toàn.

Ở cách 1, kết quả có thể bảo thủ nhưng **dễ cảnh báo dư** nếu thư viện thật luôn trả non-null. Ở cách 3, nếu giả định quá lạc quan, công cụ có thể phát sinh **false negative**.

### Phân tích từng phần không đồng nghĩa phân tích kém

Một phân tích cục bộ có thể rất chính xác đối với lỗi nằm trọn trong cùng một phương thức:

```java
static int broken(int x) {
    int divisor = x - x;
    return 100 / divisor;
}
```

Vì `x-x` bằng 0 với Java `int`, không cần đọc một caller nào để phát hiện phép chia nguy hiểm. Trái lại, bài toán xem một giá trị từ API có thể đi qua 5 lớp service tới SQL sink hay không thường không thể giải đầy đủ bằng phân tích nội phương thức riêng lẻ.

**Nguyên tắc:** chọn phạm vi đủ rộng theo **đường phụ thuộc cần chứng minh**, không mặc định phạm vi lớn nhất luôn hiệu quả nhất.

### “Chỉ phân tích các dòng thay đổi” cần cẩn trọng

Một lần sửa nhỏ trong phương thức dùng chung có thể ảnh hưởng hàng trăm caller. Nếu CI chỉ xét nội dung thay đổi mà bỏ qua những nơi sử dụng kết quả cũ, nó có thể bỏ sót hồi quy liên phương thức. Phân tích incremental tốt cần biết **thay đổi nào làm mất hiệu lực summary hoặc kết quả của các caller** và tính lại phần bị ảnh hưởng.

## 4. Tóm tắt phương thức: chìa khóa để phân tích theo thành phần

Thay vì mở lại toàn bộ thân hàm mỗi lần một caller xuất hiện, công cụ có thể tạo **method summary** — mô tả tác động quan trọng của lời gọi.

Một summary có thể ghi:

| Loại thông tin | Ví dụ về `TextTools.normalize` |
|---|---|
| **Điều kiện đầu vào** (*precondition*) | Chấp nhận cả `input == null` và non-null |
| **Quan hệ đầu vào–đầu ra** | `input == null ⇒ result == null` |
| **Quan hệ còn lại** | `input != null ⇒ result != null` |
| **Ngoại lệ** | Giả định không có ngoại lệ cho hai trường hợp đầu vào bình thường trong ví dụ |
| **Tác dụng phụ** | Không sửa trạng thái dùng chung trong thân ví dụ |
| **Vùng dữ liệu liên quan** | Tham số `input` và kết quả trả về |

Có thể mô tả quan hệ nullness dưới dạng:

\[
S_{\mathrm{normalize}}(\mathrm{NULL})=\mathrm{NULL},
\qquad
S_{\mathrm{normalize}}(\mathrm{NON\_NULL})=\mathrm{NON\_NULL}.
\]

Với đầu vào `MAYBE_NULL`, summary cho đầu ra `MAYBE_NULL`, vì cả hai trường hợp đều có thể xảy ra.

### Không nên chỉ ghi “phương thức trả `String`”

Chữ ký Java `static String normalize(String input)` nói rằng kiểu trả về là `String`, **không bảo đảm giá trị khác `null`**. Một summary nullness giúp hiểu ý nghĩa **giá trị** thay vì chỉ kiểu tĩnh.

Ở mức tổng quát, summary có thể là quan hệ:

\[
S_f\subseteq \mathrm{InputState}\times\mathrm{Outcome},
\]

trong đó `Outcome` có thể bao gồm **giá trị trả về bình thường, ngoại lệ, trạng thái heap sau gọi và những hiệu ứng quan sát được**. Tùy công cụ, summary có thể là công thức logic, tập biến taint, miền abstract, đường gọi đã rút gọn hoặc đồ thị hiệu ứng.

Nếu chỉ lưu một summary “luôn trả NON_NULL” cho `normalize` ở ví dụ, kết quả đó **sai** với `input == null`. Một công cụ dùng summary sai có thể không cảnh báo ở `normalized.toUpperCase` dù chương trình có lỗi.

### Phân tích tổng hợp theo thành phần (*compositional analysis*)

Đây là cách phân tích:

1. Tạo summary cho **callee** (phương thức được gọi).
2. Ở **caller**, sử dụng summary như một phép chuyển trạng thái mà không cần mở lại mọi dòng của callee.
3. Khi callee thay đổi, cập nhật summary và phân tích lại caller bị ảnh hưởng.

Phân tích compositional thường phù hợp dự án nhiều module hoặc các thư viện tái sử dụng. **Phân tích từng phần** và **phân tích compositional** không đồng nghĩa: từng phần nói về **phạm vi hiện có**, compositional nói về **cách ghép kết quả** từ những đơn vị đã phân tích.

## 5. Truyền thông tin qua lời gọi và giá trị trả về

Một lời gọi liên phương thức có ba bước khái niệm:

```text
     Caller trước lời gọi
              |
       gán tham số thực tế
              v
     Callee tại Entry
              |
     phân tích thân hàm hoặc summary
              |
       trả về / ném ngoại lệ
              v
     Caller sau lời gọi
```

Trong một mô hình nullness đơn giản:

```java
static String format(String raw) {
    String normalized = TextTools.normalize(raw);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

Ta theo dõi:

| Vị trí | `raw` | `normalized` | Kết luận |
|---|---|---|---|
| Entry của `format` | MAYBE_NULL nếu caller chưa ràng buộc | Chưa được gán | Chưa thể khẳng định an toàn |
| Trước lời gọi | MAYBE_NULL | Chưa được gán | Truyền trạng thái của `raw` vào `input` |
| Sau summary `normalize` | MAYBE_NULL | MAYBE_NULL | Có đường callee trả `null` |
| Trước `toUpperCase` | Không đổi | MAYBE_NULL | Có nguy cơ `NullPointerException` |

Nếu caller đã kiểm tra:

```java
static String safeCall(String raw) {
    if (raw == null) {
        return "UNKNOWN";
    }
    return format(raw);
}
```

trên đường đến `format(raw)`, `raw` đã được tinh chỉnh thành **NON_NULL**. Nếu phân tích theo dõi đúng điều kiện xuyên lời gọi và biết summary, nó có thể chứng minh `normalized` không `null` cho **đường gọi này**. Nhưng `format` vẫn có thể không an toàn với caller khác truyền `null`.

Đây là sự khác nhau giữa câu hỏi **“hàm an toàn với mọi đầu vào hợp lệ?”** và **“lời gọi cụ thể này an toàn?”**.

## 6. Đồ thị lời gọi (*call graph*) và mục tiêu gọi thực tế

Để phân tích liên phương thức, công cụ cần biết **phương thức nào có thể được thực thi tại một vị trí gọi**.

Với lời gọi tĩnh:

```java
TextTools.normalize(input);
```

đích gọi thường có thể phân giải rõ khi classpath và phiên bản thư viện đã biết.

Nhưng Java hỗ trợ **đa hình** và **dynamic dispatch**:

```java
interface Cleaner {
    String clean(String input);
}

class SafeCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input == null ? "" : input.strip();
    }
}

class IdentityCleaner implements Cleaner {
    @Override
    public String clean(String input) {
        return input;
    }
}

class ReportService {
    static String render(Cleaner cleaner, String raw) {
        String text = cleaner.clean(raw);
        return text.toUpperCase(java.util.Locale.ROOT);
    }
}
```

Ở lời gọi `cleaner.clean(raw)`, kiểu tĩnh của `cleaner` là `Cleaner`. Phương thức thực thi phụ thuộc **lớp runtime của đối tượng**:

| Đối tượng runtime | Khi `raw == null` | Kết quả tiếp theo |
|---|---|---|
| `new SafeCleaner()` | `clean` trả `""` | `toUpperCase` an toàn với `null` |
| `new IdentityCleaner()` | `clean` trả `null` | `toUpperCase` gây `NullPointerException` |

Không thể khẳng định gọi `Cleaner.clean` **luôn an toàn** chỉ vì một implementation có kiểm tra `null`.

### Cách công cụ dựng tập đích gọi

Một số hướng thông dụng:

- **Class Hierarchy Analysis (CHA):** dựa trên quan hệ kế thừa/interface để tìm các mục tiêu gọi có thể phù hợp.
- **Rapid Type Analysis (RTA):** thường tinh chỉnh đích gọi bằng thông tin lớp được cấp phát trong tập mã quan sát.
- **Points-to analysis:** ước lượng những đối tượng mà một tham chiếu có thể trỏ tới; từ đó tinh chỉnh đích gọi.
- **Context-sensitive call analysis:** phân biệt các ngữ cảnh gọi khác nhau để tránh gộp những trạng thái không liên quan.

Một thuật toán có thể dùng kết hợp nhiều kỹ thuật; danh sách trên là **các ý tưởng**, không phải lời khẳng định mọi công cụ Java đều cài đặt giống nhau.

### Không biết hết implementation là chuyện bình thường

Một thư viện giao diện có thể được triển khai ở module khác hoặc được nạp động. Khi phân tích trong mô hình **open world**, không thể mặc định mọi class triển khai đã xuất hiện trong repository. Nếu chỉ xét hai implementation hiện có mà không tính tới plugin của người dùng, bộ phân tích có thể bỏ sót đích gọi runtime.

Phân tích *closed world* được phép coi tập lớp/điểm vào đã xác định là đầy đủ **chỉ khi giả định ấy phù hợp mục tiêu và môi trường chạy**.

## 7. Phân tích liên module: phụ thuộc biên dịch không đủ để hiểu hành vi

Một hệ thống Java có thể được chia thành:

```text
api-module
    |
    v
service-module
    |
    +----------> shared-utils.jar
    |
    +----------> persistence-module
                        |
                        v
                    database
```

Những đường phụ thuộc ở build cho biết **artifact nào phải có để biên dịch/chạy**, nhưng chưa cho biết chính xác **caller nào gọi callee nào** hoặc **giá trị nhạy cảm có chảy qua không**.

Để phân tích liên module đáng tin cậy, cần:

1. **Đồng bộ đúng phiên bản:** mã nguồn/bytecode của dependency phải phù hợp version thực tế mà ứng dụng sử dụng.
2. **Giải quyết kiểu và lời gọi:** gồm overload, override, generic, interface và dynamic dispatch.
3. **Truyền trạng thái qua ranh giới:** tham số, giá trị trả về, ngoại lệ, biến trường, đối tượng heap và alias.
4. **Tóm tắt khi không có mã:** phương thức thư viện, native hoặc bên ngoài phạm vi cần có mô hình có phạm vi cam kết.
5. **Đánh giá thay đổi:** cập nhật các summary và caller liên quan khi module thấp hơn thay đổi.

### Ví dụ bảo mật: dữ liệu đi qua nhiều module tới SQL

Giả sử API nhận một chuỗi do người dùng cung cấp:

```java
// api-module: giả sử "rawUserId" đến từ request bên ngoài.
class UserApi {
    static void handle(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        UserService.find(rawUserId, connection);
    }
}

// service-module
class UserService {
    static void find(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        UserRepository.lookup(rawUserId, connection);
    }
}

// persistence-module
class UserRepository {
    static void lookup(String rawUserId, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawUserId + "'";
        try (java.sql.Statement statement = connection.createStatement();
             java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

Trong ví dụ này, nguy cơ **SQL injection** nằm ở việc chuỗi đầu vào không tin cậy được nối trực tiếp vào câu lệnh SQL. Phân tích chỉ phần `api-module` nhìn thấy *source* nhưng không thấy *sink*; chỉ `persistence-module` thấy sink nhưng nếu không có thông tin caller sẽ không biết dữ liệu tới đó có đáng tin hay không.

Một phân tích **taint liên phương thức và liên module** truyền nhãn “untrusted” qua `handle → UserService.find → UserRepository.lookup` và đánh dấu lời gọi `executeQuery(sql)` khi chuỗi SQL chứa dữ liệu chưa được ràng buộc.

Phiên bản phòng ngừa dùng **truy vấn tham số hóa**:

```java
static void safeLookup(String rawUserId, java.sql.Connection connection)
        throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";
    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, rawUserId);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

Sửa này tách giá trị dữ liệu khỏi cú pháp SQL trong truy vấn đã tham số hóa. Một công cụ bảo mật cần **mô hình thư viện JDBC và đặc tính sanitizer/sink** phù hợp; không nên tự mặc định mọi hàm có tên `escape` đều đủ an toàn.

## 8. Phân tích toàn chương trình: “toàn” theo ranh giới nào?

**Whole-program analysis** thường bắt đầu từ một tập **entry points** rồi phân tích những phần mã được xem là có thể tới từ các điểm đó, hoặc quét toàn bộ tập lớp thuộc chương trình theo một mô hình đóng.

Các entry point có thể gồm:

- `public static void main(String[] args)` cho ứng dụng dòng lệnh.
- Phương thức do web framework gọi (controller, handler, callback).
- Tác vụ chạy định kỳ, consumer message, listener và entry point do cấu hình đăng ký.
- Lời gọi đi vào một thư viện public API từ mã khác chưa có trong repository.
- Test entry points nếu đang kiểm tra hành vi kiểm thử.

Chỉ chọn `main` là entry point **không đủ** cho nhiều ứng dụng Java dùng framework, injection, reflection, scheduler hoặc plugin. Nếu tập entry point thiếu, call graph có thể bỏ sót các đường đi runtime và tạo **false negative**.

### Closed world và open world

**Closed-world assumption**: coi tập lớp, điểm vào và cách nạp mã đã xác định là đầy đủ. Nó có thể hợp lý với ứng dụng đóng gói và triển khai được kiểm soát chặt.

**Open-world assumption**: cho phép các caller, subclass, plugin hoặc hành vi thư viện ngoài tập mã quan sát. Cách này thường phù hợp hơn khi phân tích library hoặc hệ thống mở rộng động.

| Giả định | Lợi ích | Rủi ro nếu dùng sai |
|---|---|---|
| Closed world đúng với hệ triển khai | Loại bớt đích gọi không thể xảy ra, tăng precision | Nếu thực tế có plugin/entry point ngoài mô hình thì có thể bỏ sót bug |
| Open world được mô hình bảo thủ | Không dễ loại bỏ những caller/implementation chưa biết | Call graph lớn hơn, tăng khả năng cảnh báo dư |

**Phân tích toàn chương trình không có nghĩa là đã mô hình được toàn bộ môi trường.** Database, hệ thống file, mạng, native code, các luồng khác, lớp nạp động và tác động từ máy chủ bên ngoài vẫn cần được biểu diễn hoặc coi là đầu vào chưa biết.

### Cả chương trình vẫn có thể chưa chứng minh an toàn

Ngay cả khi có tất cả `.class` trong một bản build, công cụ vẫn có thể:

- Dừng ở giới hạn thời gian/bộ nhớ.
- Sử dụng abstraction làm mất quan hệ biến.
- Bỏ qua một đường ngoại lệ hoặc mô hình concurrency chưa đầy đủ.
- Không hỗ trợ đầy đủ reflection, JNI, method handle hoặc dynamic proxy.
- Chưa có đặc tả rõ về thuộc tính nghiệp vụ cần kiểm tra.

Vì thế “quét toàn bộ mã” chỉ mô tả **phạm vi**; không tự động bảo đảm **soundness**, **precision** hoặc độ bao phủ mọi loại lỗi.

## 9. Độ nhạy theo ngữ cảnh và vấn đề gộp caller

Hai caller có thể truyền trạng thái rất khác nhau tới cùng một phương thức:

```java
static int size(String value) {
    return value.length();
}

static int fromTrustedValue() {
    return size("hello");
}

static int fromUnknownValue(String external) {
    return size(external);
}
```

Một phân tích **không nhạy ngữ cảnh** (*context-insensitive*) có thể gộp thông tin đầu vào của `size` từ cả hai nơi gọi thành MAYBE_NULL. Khi đưa trạng thái đó quay lại `fromTrustedValue`, nó có thể cảnh báo `size("hello")` cũng có khả năng dereference null, dù riêng đường ấy giá trị đã biết non-null.

Một phân tích **nhạy ngữ cảnh** (*context-sensitive*) giữ riêng ít nhất một phần thông tin theo caller/đường gọi:

| Ngữ cảnh | Tham số của `size` | Kết luận |
|---|---|---|
| Từ `fromTrustedValue` | NON_NULL | Không có NPE do `value` là `null` |
| Từ `fromUnknownValue` | MAYBE_NULL | Còn nguy cơ nếu `external == null` |

Một số cách tổ chức context sensitivity:

- **Call-site sensitivity:** phân biệt chuỗi `k` vị trí gọi gần nhất.
- **Object sensitivity:** phân biệt ngữ cảnh theo đối tượng nhận lời gọi trong các phân tích hướng đối tượng.
- **Value-sensitive summary / precondition:** summary của phương thức giữ quan hệ giữa trạng thái tham số và kết quả, không buộc mọi caller dùng một trạng thái đã gộp.

Không có lựa chọn nào miễn phí. Ngữ cảnh càng phong phú thường càng tăng số trạng thái/phương thức được phân tích; recursion và call chain dài làm chiến lược giới hạn ngữ cảnh trở nên cần thiết.

### Đừng nhầm tính không nhạy ngữ cảnh với thiếu call graph

Một công cụ có thể biết chính xác cả hai vị trí gọi `size` nhưng vẫn **gộp trạng thái** của chúng để tiết kiệm chi phí. Đó là vấn đề **precision của phân tích liên phương thức**, không nhất thiết là lỗi dựng đồ thị lời gọi.

## 10. Recursion, vòng lặp lời gọi và điểm bất động

Đồ thị lời gọi có thể chứa chu trình:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

Phương thức gọi lại chính nó. Khi tính method summary của `factorial`, kết quả của lời gọi trong thân phụ thuộc vào summary của chính phương thức đó.

Ví dụ này cũng cho thấy giới hạn ngữ nghĩa: `int` Java có thể tràn số khi tính giai thừa với `n` đủ lớn, nên summary “trả số dương” không đúng cho mọi `n > 1`. Ngoài ra, giới hạn độ sâu ngăn xếp có thể dẫn tới `StackOverflowError` với dữ liệu gây đệ quy sâu. Summary cần phù hợp **thuộc tính được phân tích**, không khẳng định quá mức.

### Tính summary qua nhóm phương thức đệ quy

Với đệ quy trực tiếp hoặc gián tiếp:

```text
          A()
         /   \
       B()   C()
         \   /
           A()
```

các summary có thể phụ thuộc vòng. Công cụ thường:

1. Dựng các quan hệ gọi liên quan.
2. Nhận diện thành phần liên thông mạnh (*strongly connected components – SCC*) của đồ thị lời gọi.
3. Giải phương trình dữ liệu trên các phương thức trong SCC bằng lặp tới **fixed point**, hoặc áp dụng widening/tóm tắt phù hợp.
4. Công bố summary đủ bảo thủ cho các caller ngoài SCC.

Đây là một tầng fixed point **trên các phương thức**, bổ sung cho fixed point của luồng dữ liệu **bên trong từng CFG**. Phân tích đệ quy bằng cách mở rộng lời gọi vô hạn không thể là chiến lược tổng quát cho toàn chương trình.

## 11. Source, bytecode, classpath và metadata Java

Phân tích Java có thể làm việc trên **mã nguồn** hoặc **bytecode**:

| Nguồn phân tích | Ưu điểm | Vấn đề cần kiểm tra |
|---|---|---|
| **Mã nguồn** | AST, chú giải kiểu, comment/annotation, dòng nguồn phù hợp chỉnh sửa IDE | Cần resolve dependency/processor, generated source, compiler level |
| **Bytecode `.class`/JAR** | Phân tích được thư viện đã biên dịch, hình thức lời gọi/nhảy sau compiler | Có thể thiếu tên biến và metadata nguồn; bytecode biến đổi so với source |
| **Kết hợp** | Có thể nối đường gọi/source location từ nhiều nguồn | Cần bảo đảm source khớp đúng artifact và phiên bản |

Các thông tin ảnh hưởng phân tích liên module bao gồm:

- **Classpath/module path**: sai phiên bản JAR có thể khiến summary hoặc cấu trúc kế thừa khác runtime.
- **Overloading và overriding**: chọn overload dựa trên kiểu tĩnh; chọn hiện thực ghi đè dựa trên đối tượng runtime ở lời gọi động.
- **Lambda/method reference**: compiler có thể biểu diễn qua `invokedynamic` và cơ chế runtime; công cụ cần hiểu các đường gọi liên quan.
- **Reflection / MethodHandle / dynamic proxy**: đích gọi có thể được quyết định lúc chạy.
- **Annotation processor và generated code**: một số mã chỉ tồn tại sau giai đoạn build; quét source chưa sinh mã có thể thiếu đường gọi.
- **Class loader, service provider, JNI**: thành phần được nạp/triển khai ngoài tập lớp ban đầu cần mô hình rõ.

Không nên kết luận một phương thức **không thể được gọi** chỉ vì không tìm thấy cú pháp `someMethod()` trong nguồn đang quét. Nó có thể được framework gọi, đưa vào một callback hoặc kích hoạt qua reflection.

## 12. So sánh chi phí và độ chính xác: phạm vi lớn chưa chắc tốt hơn

| Tiêu chí | Từng phần | Liên module | Toàn chương trình |
|---|---|---|---|
| **Phản hồi** | Thường nhanh, phù hợp chỉnh sửa tức thời | Phụ thuộc số module, summary và cache | Có thể tốn CPU/bộ nhớ hơn |
| **Đường dữ liệu xuyên hàm** | Cần summary cho phần ngoài phạm vi | Theo được giữa các thành phần được nạp/mô hình | Theo được trên tập entry point đã cấu hình |
| **Nguy cơ false positive** | Unknown callee có thể làm trạng thái quá rộng | Giảm khi giải được summary và hành vi phụ thuộc | Vẫn có do abstraction, call graph và giới hạn môi trường |
| **Nguy cơ false negative** | Bỏ sót đường gọi ngoài phạm vi nếu giả định quá lạc quan | Có thể bỏ sót thư viện/đích gọi động không mô hình | Có thể bỏ sót entry point, plugin, native, ngoại lệ… |
| **Chi phí incremental** | Thường nhỏ | Cần quản lý dependency graph và cache summary | Có thể phải cập nhật nhiều vùng bị ảnh hưởng |
| **Trường hợp phù hợp** | IDE, pre-commit, câu hỏi cục bộ | PR CI, pipeline multi-module, thư viện dùng chung | Nightly build, phát hành, security audit theo cấu hình |

**Không có quan hệ đơn giản “phạm vi càng rộng thì false positive càng ít”.** Tăng số đường gọi có thể mang thêm đường nguy hiểm hợp lệ hoặc làm miền trừu tượng phải hợp nhiều trạng thái hơn, dẫn tới giảm precision nếu ngân sách phân tích cố định.

### Ngân sách phân tích làm thay đổi kết quả

Một công cụ có thể đặt giới hạn:

- Độ sâu liên phương thức tối đa.
- Số context/call site giữ riêng.
- Số đối tượng hoặc trường được theo dõi trong points-to.
- Thời gian và bộ nhớ cho một rule, phương thức hoặc toàn lần quét.
- Mức độ tóm tắt và tinh chỉnh đường đi.

Khi vượt giới hạn, công cụ có thể **mở rộng sang UNKNOWN/TOP**, chỉ báo các kết quả có trong phạm vi đã xét, hoặc bỏ qua một số đường theo chế độ best effort. Đọc log và cấu hình để biết giới hạn nào đã tác động; **không có cảnh báo không đồng nghĩa đã kiểm tra mọi đường**.

## 13. Một cấu hình quy trình: IDE, PR CI, phân tích sâu

Thay vì cố chạy cùng một độ sâu trên mọi lần nhấn phím, có thể tổ chức ba lớp kiểm tra:

### Lớp 1 — IDE và pre-commit

Ưu tiên:

- Quy tắc nhanh và định vị chính xác: sử dụng biến, tài nguyên, nullness cục bộ, điều kiện lỗi rõ ràng.
- Summary sẵn có của API phổ biến và module phụ thuộc.
- Chỉ tái phân tích những phương thức/tệp bị ảnh hưởng.
- Thông báo rõ ràng khi chưa có đủ dependency hoặc kết quả tạm thời.

Mục tiêu: phản hồi nhanh để lập trình viên sửa ngay, không hứa bao phủ toàn bộ đường dữ liệu của ứng dụng.

### Lớp 2 — PR/build CI liên module

Ưu tiên:

- Tạo đầy đủ source/bytecode của các module liên quan đến thay đổi.
- Resolve chính xác dependency và cập nhật summary bị mất hiệu lực.
- Phân tích các luồng quan trọng từ API vào service/repository.
- Chạy rule security hoặc nullness xuyên các module chịu ảnh hưởng.
- So sánh kết quả mới với baseline theo cùng quy tắc và phiên bản công cụ.

Không tự giới hạn chỉ **các dòng vừa sửa**: một thay đổi trong shared library có thể làm thay đổi cảnh báo tại nhiều caller không sửa trực tiếp.

### Lớp 3 — Phân tích sâu theo chu kỳ hoặc trước phát hành

Ưu tiên:

- Xác định entry points và tập artifact triển khai.
- Chạy phân tích quy mô lớn hơn cho các loại lỗi nghiêm trọng hoặc đường dữ liệu bảo mật.
- Dùng mô hình phù hợp cho framework, database, thư viện ngoài, reflection và code generated.
- Đối chiếu các cảnh báo có độ nghiêm trọng cao với **đường đi**, **điều kiện** và ca tái hiện khi khả thi.

Có thể tạo báo cáo phạm vi: module nào đã quét, thư viện nào chỉ có summary, giả định closed/open world nào được dùng và giới hạn nào khiến phân tích chưa hoàn tất.

## 14. Cách triage cảnh báo khi nguyên nhân nằm ngoài phương thức hiện tại

Giả sử công cụ báo:

```text
Finding: POSSIBLE_NULL_DEREFERENCE
Location: GreetingService.greet, normalized.toUpperCase(...)
Path: Gateway.handle -> GreetingService.greet -> TextTools.normalize
Reason: The returned value can be null.
```

Đây chỉ là **mẫu cách trình bày**, không phải thông báo nguyên văn của một công cụ cụ thể.

Khi đánh giá:

1. **Xác định phạm vi:** công cụ đã đọc thân `TextTools.normalize` hay dùng summary/annotation/giả định?
2. **Xác định nguồn null:** tham số `rawUser` có thể `null` từ một caller thật không? Có điều kiện chặn tại nơi gọi không?
3. **Xác định callee thực tế:** lời gọi tĩnh hay interface có nhiều implementation?
4. **Theo dõi luồng:** tham số đầu vào vào đâu, summary trả ra gì, có đường `return` sớm hoặc `throw` không?
5. **Kiểm tra ngữ nghĩa Java:** kiểu `String` không loại trừ `null`; `toUpperCase` trên receiver `null` gây `NullPointerException`.
6. **Tìm phản ví dụ:** `Gateway.handle(null)` là đầu vào trực tiếp tái hiện trong ví dụ.
7. **Xác nhận hợp đồng:** nếu API cấm `null`, có validation ở ranh giới không? Nếu cho phép `null`, nên xử lý ở đâu?
8. **Sửa và kiểm chứng:** bổ sung kiểm tra, chỉnh hợp đồng hoặc thay kết quả trả về, kiểm thử cả đường hợp lệ và đầu vào không hợp lệ.

### Cách sửa phụ thuộc hợp đồng

Nếu chính sách là “đầu vào `null` tương ứng người dùng ẩn danh”, có thể dùng:

```java
class GreetingServiceFixed {
    static String greet(String user) {
        String normalized = TextTools.normalize(user);
        if (normalized == null) {
            return "GUEST";
        }
        return normalized.toUpperCase(java.util.Locale.ROOT);
    }
}
```

Nếu chính sách là “caller không được truyền `null`”, có thể dùng `Objects.requireNonNull(user, "user")` để kiểm tra tiền điều kiện một cách tường minh. Cách đó **vẫn ném ngoại lệ có chủ đích** khi vi phạm; nó không phải phương án tương đương với giá trị fallback ở trên.

## 15. Những sai lầm phổ biến khi so sánh các phạm vi

| Nhận định dễ sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “Quét đủ mọi file tức là liên phương thức.” | Rule có thể không theo lời gọi nào. | Cần truyền được trạng thái/summary qua lời gọi. |
| “Chỉ quét một module thì không thể liên phương thức.” | Nhiều phương thức nằm trong một module; có thể dùng summary ngoài module. | Phạm vi và mức liên kết là hai trục. |
| “Toàn chương trình nghĩa là hết false positive.” | Abstraction, unknown inputs, call graph và path merging vẫn có thể bao phủ dư. | Toàn phạm vi không đồng nghĩa đủ chính xác. |
| “Đủ source/JAR là biết mọi caller.” | Framework, reflection, plugin và API công khai có thể tạo lời gọi ngoài tập mã. | Cần entry-point và open-world assumptions phù hợp. |
| “Kiểu trả về `String` thì chắc non-null.” | Java reference có thể là `null`. | Cần summary, contract hoặc kiểm tra dữ liệu. |
| “Callee có một implementation an toàn thì mọi lời gọi an toàn.” | Dynamic dispatch có thể chọn implementation khác. | Phải xem tập đối tượng runtime khả dĩ. |
| “Không còn cảnh báo trong PR nghĩa là cả ứng dụng an toàn.” | Phân tích thay đổi có thể không theo dependency/caller chưa xét. | Báo rõ phạm vi, giới hạn và baseline. |
| “Thiếu body thư viện thì giả định lời gọi không có tác dụng.” | Lời gọi có thể sửa heap, ném ngoại lệ hoặc trả dữ liệu không tin cậy. | Dùng mô hình hiệu ứng bảo thủ và summary đáng tin. |

## 16. Bài tập tự kiểm tra

Các bài sau dùng ví dụ Java trong bài. Hãy trả lời theo **phạm vi, đường gọi và thông tin mà công cụ thực sự có** thay vì đoán dựa trên tên class.

### Bài A — Một module nhưng vẫn liên phương thức

Trong một module, `A.run()` gọi `B.parse()`, rồi `B.parse()` gọi `C.check()`. Công cụ theo dõi đầu vào từ `A` qua `B` đến `C`. Đây có phải phân tích liên phương thức không? Có bắt buộc là phân tích liên module không?

### Bài B — Không có thân callee

`GreetingService.greet` gọi `TextTools.normalize` từ JAR ngoài, nhưng bản phân tích không có mã hay summary của JAR. Có thể khẳng định `normalized != null` chỉ từ chữ ký trả về `String` không?

### Bài C — Tóm tắt có điều kiện

Biết `normalize(null)=null` và `normalize(nonNull)` trả non-null. Caller đã kiểm tra `raw != null` trước khi gọi. Một bộ phân tích theo dõi guard và summary có cần cảnh báo NPE do kết quả của lời gọi đó bằng `null` không?

### Bài D — Đích gọi động

`ReportService.render` nhận tham số `Cleaner cleaner`. Với `raw == null`, khi nào lời gọi `toUpperCase` có thể ném `NullPointerException` trong hai implementation đã viết?

### Bài E — Phân tích taint xuyên module

Đầu vào `rawUserId` đến từ HTTP request, đi từ API qua service rồi tới `Statement.executeQuery` với chuỗi SQL nối trực tiếp. Nếu chỉ quét `api-module`, công cụ nhìn thấy điều gì và còn thiếu gì?

### Bài F — Ý nghĩa “toàn chương trình”

Một công cụ quét toàn bộ JAR ứng dụng nhưng không biết rằng framework có thể gọi controller qua annotation và reflection. Có thể khẳng định đã phủ mọi entry point runtime không?

### Bài G — Hai caller của một hàm

`size("hello")` và `size(external)` gọi chung một phương thức, trong đó `external` có thể null. Phân tích không nhạy ngữ cảnh có thể tạo cảnh báo dư ở đâu? Cách cải thiện?

### Bài H — Đệ quy

Hai phương thức `A` và `B` gọi qua lại. Vì sao một công cụ không nên mở rộng lần lượt mọi lời gọi mãi mãi? Kỹ thuật nào giúp tạo summary cho nhóm phương thức này?

### Bài I — Incremental CI

Một thay đổi nhỏ trong `TextTools.normalize` khiến kết quả `null` xuất hiện trong một trường hợp trước đây luôn trả non-null. Tại sao CI chỉ kiểm tra các dòng mới của `TextTools` có thể bỏ sót nguy cơ tại `GreetingService.greet`?

### Bài J — Đánh giá phạm vi và kết luận

Một công cụ whole-program dùng giả định closed world cho hệ có plugin được nạp động. Báo cáo không có cảnh báo. Có thể kết luận chương trình an toàn trước mọi implementation của plugin không?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Có**, vì theo dõi dữ liệu qua các lời gọi. **Không bắt buộc** liên module: cả ba phương thức có thể cùng một module. |
| **B** | **Không**. Chữ ký `String` không loại trừ `null`; cần body, summary, hợp đồng hoặc giả định có bằng chứng. |
| **C** | Với summary đúng và guard đã được mô hình, kết quả ở đường gọi này **NON_NULL**; cảnh báo NPE chỉ dựa trên giá trị trả về null là **không có cơ sở**. |
| **D** | Với `IdentityCleaner` và `raw == null`, `clean` trả null nên dereference gây NPE. `SafeCleaner` trả `""` nên không có NPE do receiver null ở đoạn đó. |
| **E** | Thấy nguồn dữ liệu không tin cậy và lời gọi sang service; chưa thấy SQL sink và nối chuỗi ở repository nếu không có summary. |
| **F** | **Không**. Thiếu entry point của framework/reflective call có thể làm call graph thiếu đường đi. |
| **G** | Có thể cảnh báo dư ở đường gọi `size("hello")` do hợp trạng thái với caller truyền `external`. Tăng context sensitivity hoặc dùng summary theo tham số giúp tách kết luận. |
| **H** | Mở rộng vô hạn không kết thúc. Dùng **SCC** của call graph và giải summary lặp đến điểm bất động, có thể kết hợp widening và giới hạn ngữ cảnh. |
| **I** | Hậu điều kiện/summary của `normalize` đã thay đổi; caller `greet` có thể dereference kết quả mới là null mà không sửa dòng nào. CI incremental phải **làm mất hiệu lực summary** và phân tích lại nơi phụ thuộc. |
| **J** | **Không**. Nếu plugin runtime nằm ngoài tập lớp đóng, giả định closed world không phù hợp; phân tích có thể bỏ sót implementation gây lỗi. |

## 17. Checklist và tổng kết

Khi một báo cáo nói đã “phân tích liên phương thức”, hãy hỏi:

1. **Phạm vi mã nào thực sự được nạp?** Một phương thức, module, một nhóm artifact hay cả tập chương trình triển khai?
2. **Có truyền dữ liệu qua lời gọi không?** Tham số, kết quả, ngoại lệ, heap, alias và tác dụng phụ có được mô hình hóa?
3. **Callee thiếu mã được xử lý thế nào?** Không biết, summary có bằng chứng, hay giả định quá lạc quan?
4. **Call graph có bao gồm lời gọi động không?** Interface, override, reflection, callback, plugin, native?
5. **Entry points và closed/open world có hợp môi trường chạy không?** Framework và các caller ngoài repository có được xét?
6. **Có giữ quan hệ đầu vào–đầu ra và ngữ cảnh gọi không?** Một phương thức an toàn cho caller này chưa chắc an toàn cho caller khác.
7. **Mã nguồn và bytecode có cùng phiên bản không?** Dependency, generated code và artifact build đã được giải quyết đúng?
8. **Giới hạn thời gian/bộ nhớ ảnh hưởng kết quả ra sao?** Công cụ có bỏ qua hoặc mở rộng những phần vượt ngân sách?
9. **Cảnh báo có đường đi và phản ví dụ đáng tin không?** Ghi rõ kết luận được chứng minh với phạm vi nào và điều gì còn chưa biết.
10. **Quy trình IDE/CI có tương ứng chi phí và mục tiêu không?** Phản hồi nhanh cho lỗi cục bộ, phân tích liên module cho thay đổi và phân tích sâu cho đường đi quan trọng.

**Ghi nhớ:** **phân tích từng phần** nói về giới hạn mã đang xét; **phân tích liên module** mở rộng hoặc ghép thông tin qua những đơn vị phụ thuộc; **phân tích toàn chương trình** sử dụng tập mã và entry point được xem là bao phủ toàn bộ ứng dụng trong một mô hình xác định. Cả ba có thể thực hiện **phân tích liên phương thức** nếu theo dõi lời gọi và summary. Mức độ đáng tin của cảnh báo phụ thuộc không chỉ phạm vi mà còn vào **giả định ở ranh giới, call graph, mô hình thư viện, ngữ nghĩa Java, độ chính xác phân tích và khả năng kiểm chứng đường đi**.
