# Phân tích trong một phương thức và liên phương thức

## Mục tiêu bài học

Một công cụ phân tích tĩnh Java có thể xét từng phương thức riêng lẻ hoặc suy luận qua chuỗi lời gọi giữa nhiều phương thức. Sự khác biệt này quyết định công cụ nhìn thấy được bao nhiêu điều kiện gây lỗi, nguồn dữ liệu không tin cậy và ràng buộc bảo vệ.

Sau bài học, bạn có thể:

- Phân biệt **phân tích trong một phương thức** (*intraprocedural analysis*) và **phân tích liên phương thức** (*interprocedural analysis*).
- Đọc luồng điều khiển, luồng dữ liệu trong một phương thức và giải thích vì sao một lời gọi khác là ranh giới quan trọng.
- Mô tả vai trò của **đồ thị lời gọi (call graph)**, **tóm tắt hàm (function summary)** và truyền thông tin giữa bên gọi và bên được gọi.
- Giải thích ảnh hưởng của đa hình, trạng thái đối tượng, ngoại lệ, đệ quy và lựa chọn độ nhạy ngữ cảnh đối với cảnh báo.
- Đánh giá vì sao một lỗi bị bỏ sót hoặc một cảnh báo giả có thể xuất hiện khi cấu hình công cụ phân tích Java trong IDE, build và CI.

## 1. Hai phạm vi phân tích

**Phân tích trong một phương thức** xem các câu lệnh và các đường thực thi **bên trong một phương thức**, thường dưới dạng đồ thị luồng điều khiển (*control-flow graph*, CFG). Nó theo dõi cách giá trị thay đổi qua phép gán, điều kiện, vòng lặp, ngoại lệ và điểm trả về. Khi gặp lời gọi hàm khác, công cụ cần một mô hình bên ngoài: chữ ký kiểu, annotation, hợp đồng thư viện, tóm tắt có sẵn hoặc giả định bảo thủ.

**Phân tích liên phương thức** theo dõi thông tin **qua ranh giới lời gọi**: đối số của bên gọi trở thành tham số của bên được gọi; kết quả trả về quay lại bên gọi; ngoại lệ và thay đổi trên đối tượng có thể ảnh hưởng đến trạng thái phía sau lời gọi. Công cụ có thể đọc thân phương thức được gọi, tạo tóm tắt rồi kết hợp các tóm tắt theo đồ thị lời gọi.

| Tiêu chí | Trong một phương thức | Liên phương thức |
| --- | --- | --- |
| Đơn vị xem xét chính | Một thân phương thức và các nhánh của nó | Nhiều thân phương thức và các đường gọi nối chúng |
| Luồng dữ liệu | Giá trị giữa các biến, lệnh và nhánh trong một phương thức | Giá trị qua tham số, trả về, trường đối tượng, ngoại lệ và side effect |
| Xử lý lời gọi | Dựa vào hợp đồng/tóm tắt/giả định đã có; không nhất thiết vào thân hàm được gọi | Phân tích hoặc kết hợp thông tin từ các phương thức liên quan |
| Chi phí | Thường nhanh, dễ khoanh vùng | Có thể tốn CPU, bộ nhớ và thời gian hơn khi call graph lớn |
| Khả năng phát hiện | Mạnh với lỗi và bất biến nội bộ | Nhận diện lỗi/đường bảo vệ trải qua nhiều tầng chương trình |
| Giới hạn điển hình | Không đủ ngữ cảnh để kết luận về kết quả lời gọi | Độ chính xác phụ thuộc mô hình call graph, thư viện, heap và độ nhạy phân tích |

Không nên hiểu hai loại là hai sản phẩm tách biệt. Một analyzer liên phương thức thường **dùng phân tích trong từng phương thức làm nền tảng**, rồi trao đổi thông tin qua lời gọi. Ngược lại, một phép kiểm tra nội bộ có thể dùng tóm tắt thư viện mà không cần phân tích trực tiếp mã của thư viện.

## 2. Ví dụ Java: ràng buộc nằm ở một phương thức, phép chia ở phương thức khác

Xét hai cách chuyển chuỗi thành số lượng rồi chia ngân sách cho số lượng đó:

```java
public final class BudgetCalculator {
    // Nhánh bình thường luôn trả về số nguyên dương.
    static int parsePositive(String raw) {
        int count = Integer.parseInt(raw);
        if (count <= 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return count;
    }

    // Chủ ý trả về 0 khi thiếu đầu vào để minh họa rủi ro.
    static int parseOrZero(String raw) {
        if (raw == null || raw.trim().isEmpty()) {
            return 0;
        }
        return Integer.parseInt(raw);
    }

    static int costPerItem(String raw, int budget) {
        int count = parsePositive(raw);
        return budget / count;
    }

    static int costPerItemUnsafe(String raw, int budget) {
        int count = parseOrZero(raw);
        return budget / count;
    }
}
```

### 2.1. Chỉ xét bên trong từng phương thức

Ở `parsePositive`, công cụ có thể suy luận:

1. `Integer.parseInt(raw)` có thể ném `NumberFormatException` nếu đầu vào không phân tích được; nếu có kết quả bình thường thì `count` là một `int`.
2. Khi `count <= 0`, luồng điều khiển kết thúc bằng ngoại lệ.
3. Vì vậy, trên **đường trả về bình thường**, giá trị trả về luôn lớn hơn 0.

Ở `parseOrZero`, công cụ thấy ngay `raw == null` hoặc chuỗi trống sau `trim()` dẫn đến `return 0`. Ngoài ra, `raw = "0"` cũng trả về 0 sau khi phân tích chuỗi. Đây là các thông tin hữu ích, nhưng chúng đang nằm trong phương thức trợ giúp.

Ở `costPerItem` và `costPerItemUnsafe`, phép chia diễn ra sau một lời gọi khác. Nếu công cụ chỉ biết kiểu trả về `int` và không có hợp đồng gì thêm, thì **kiểu `int` không loại trừ số 0**. Công cụ có thể đánh dấu mẫu số chưa chắc khác 0; cũng có công cụ không phát cảnh báo vì quy tắc hoặc mức độ phân tích của nó khác. Chỉ nhìn cú pháp của phương thức gọi chưa đủ chứng minh trường hợp nào an toàn.

### 2.2. Xét qua ranh giới lời gọi

Khi kết nối các phương thức, phân tích liên phương thức suy ra:

- `costPerItem` chỉ tới phép chia nếu `parsePositive` trả về bình thường; khi đó `count > 0`. Vì vậy **không có phép chia cho 0 trên đường thực thi bình thường này**, dù đầu vào không hợp lệ có thể gây ngoại lệ trước đó.
- `costPerItemUnsafe(null, 100)` gọi `parseOrZero(null)`, nhận `0` rồi thực hiện `100 / 0`. Đây là một đường thực thi cụ thể gây `ArithmeticException`.
- `costPerItemUnsafe("0", 100)` cũng chia cho 0. Các đầu vào như `"5"` có thể trả về kết quả bình thường; không phải mọi lần gọi đều lỗi.

```mermaid
flowchart TD
    C1["costPerItem(raw, budget)"] --> P["parsePositive(raw)"]
    P --> PCheck{"count <= 0?"}
    PCheck -- "Có" --> PX["Ném ngoại lệ"]
    PCheck -- "Không" --> PR["Trả về count > 0"]
    PR --> CS["budget / count: mẫu số dương"]
    C2["costPerItemUnsafe(raw, budget)"] --> Z["parseOrZero(raw)"]
    Z --> ZCheck{"raw thiếu/trống hoặc phân tích ra 0?"}
    ZCheck -- "Có" --> ZR["Trả về 0"]
    ZR --> ZE["budget / 0: ArithmeticException"]
    ZCheck -- "Không" --> ZO["Có thể trả về giá trị khác 0 hoặc ném ngoại lệ"]
```

Điểm chính là **vị trí xảy ra phép chia và vị trí tạo ra bảo đảm an toàn có thể nằm ở hai phương thức khác nhau**. Phân tích liên phương thức giúp chứng minh quan hệ này, hoặc tái dựng đường đi dẫn tới lỗi.

## 3. Công cụ liên kết các phương thức như thế nào?

### 3.1. Đồ thị lời gọi — call graph

Call graph biểu diễn phương thức nào **có thể gọi** phương thức nào. Một nút là phương thức; một cạnh là lời gọi khả thi theo mô hình của công cụ. Với ví dụ trên:

```text
costPerItem          → parsePositive → Integer.parseInt
costPerItemUnsafe    → parseOrZero   → String.trim
                                  └─→ Integer.parseInt
```

Đây là mô hình giản lược; để chính xác hơn, công cụ còn phải xét nhánh điều kiện và các điểm gọi cụ thể. **Có cạnh trong call graph không có nghĩa cạnh đã được thực thi**, và không phải lúc nào mọi cạnh khả thi cũng được công cụ tìm thấy.

Đối với lời gọi tĩnh như `BudgetCalculator.parsePositive(...)`, đích gọi tương đối rõ. Với lời gọi ảo thông qua interface hoặc class cha, một điểm gọi có thể có nhiều đích:

```java
interface Formatter {
    String format(String value);
}

static String render(Formatter formatter, String input) {
    return formatter.format(input); // Đích thực tế phụ thuộc đối tượng.
}
```

Phân tích liên phương thức phải ước lượng những lớp triển khai nào có thể được truyền vào `render`. Một số cách thường gặp:

- **Class Hierarchy Analysis (CHA):** dựa trên quan hệ kế thừa/triển khai để tìm các đích tương thích; có thể bao gồm nhiều đích không xuất hiện ở lần chạy cụ thể.
- **Rapid Type Analysis (RTA):** kết hợp phân cấp kiểu với các lớp được tạo đối tượng mà công cụ biết tới nhằm thu hẹp tập đích.
- **Points-to analysis:** ước lượng các đối tượng mà một biến tham chiếu có thể trỏ đến; có thể giúp chọn đích gọi và theo dõi alias chính xác hơn.

Reflection, dynamic proxy, dependency injection, class loading động, native code và thư viện không có bytecode đầy đủ khiến call graph khó xây dựng. Tùy thiết kế, công cụ có thể mở rộng tập đích một cách bảo thủ hoặc bỏ sót đích thực tế.

### 3.2. Chuyển thông tin ở điểm gọi

Một lời gọi có nhiều luồng thông tin hơn giá trị trả về:

```text
Phương thức gọi                               Phương thức được gọi
  actual argument  ────────────────────────→  formal parameter
  receiver object  ────────────────────────→  this
  field/heap state ────────────────────────→  trạng thái được đọc hoặc sửa
  result variable  ←────────────────────────  return value
  exceptional edge ←────────────────────────  exception
  heap sau lời gọi ←────────────────────────  side effect
```

Ví dụ, nếu `update(Order order)` sửa `order.status`, kết luận của phương thức gọi sau `update(order)` phụ thuộc cả thay đổi trên heap, dù `update` trả về `void`. Trong Java, tham chiếu đối tượng được **truyền bằng giá trị**; hai biến vẫn có thể cùng trỏ đến một đối tượng và cùng nhìn thấy sự thay đổi thuộc tính của đối tượng đó. Đây là lý do phân tích alias/heap quan trọng.

### 3.3. Tóm tắt phương thức — function summary

Để không phân tích lại toàn bộ thân hàm tại mỗi chỗ gọi, công cụ có thể lưu một **tóm tắt** về tác động của hàm. Với ví dụ:

| Phương thức | Tóm tắt đơn giản trên đường kết thúc bình thường | Khả năng kết thúc bất thường |
| --- | --- | --- |
| `parsePositive(raw)` | `return > 0` | `NumberFormatException` hoặc `IllegalArgumentException` |
| `parseOrZero(raw)` | Giá trị trả về có thể bằng 0 | `NumberFormatException` với chuỗi không hợp lệ |
| `costPerItem(raw, budget)` | Phép chia sử dụng mẫu số dương | Có thể truyền tiếp ngoại lệ từ `parsePositive` |
| `costPerItemUnsafe(raw, budget)` | Không bảo đảm mẫu số khác 0 | Có thể ném `ArithmeticException` |

Đây là các tóm tắt minh họa, không phải định dạng hay cam kết của một công cụ cụ thể. Công cụ thực tế có thể theo dõi khoảng giá trị, thuộc tính null, điều kiện tiền/hậu, dòng dữ liệu bị nhiễm, trạng thái tài nguyên hoặc hiệu ứng lên heap. **Summary càng chi tiết thì thường càng tốn tài nguyên để tính và lưu.**

## 4. Ví dụ liên phương thức trong phân tích bảo mật

Xét chương trình nhận một giá trị người dùng từ tầng HTTP rồi truyền qua hàm tạo truy vấn:

```java
// requestName được giả định nhận từ tham số HTTP không đáng tin cậy.
static String buildSql(String requestName) {
    return "SELECT id FROM accounts WHERE owner = '" + requestName + "'";
}

static void lookupAccount(java.sql.Connection connection, String requestName)
        throws java.sql.SQLException {
    String sql = buildSql(requestName);
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rs = statement.executeQuery(sql)) {
        while (rs.next()) {
            System.out.println(rs.getLong("id"));
        }
    }
}
```

**Nếu chỉ phân tích riêng `buildSql`:** có thể thấy giá trị tham số bị nối vào SQL, nhưng chưa thấy nơi câu SQL được thực thi. **Nếu chỉ phân tích riêng `lookupAccount`:** thấy `executeQuery(sql)`, nhưng không biết `buildSql` tạo `sql` ra sao nếu thiếu tóm tắt. **Phân tích liên phương thức:** theo dõi luồng *source* (đầu vào HTTP không đáng tin cậy) → tham số `requestName` → chuỗi được xây trong `buildSql` → giá trị trả về `sql` → *sink* `executeQuery`.

Một quy tắc **taint analysis** có thể cảnh báo SQL injection trên đường này. Đó là cảnh báo về **đường dữ liệu có thể xảy ra**, không phải kết luận rằng hệ thống đã bị tấn công. Độ chắc chắn còn phụ thuộc vào việc analyzer có biết `requestName` thực sự đến từ nguồn không tin cậy, biết API JDBC là sink, và mô hình hóa đúng các phép biến đổi hay không.

Khắc phục điển hình là tham số hóa SQL bằng `PreparedStatement`:

```java
static void lookupAccountSafely(java.sql.Connection connection, String requestName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM accounts WHERE owner = ?";
    try (java.sql.PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, requestName);
        try (java.sql.ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong("id"));
            }
        }
    }
}
```

Về mặt luồng dữ liệu, đầu vào vẫn đi đến truy vấn, nhưng đi qua **tham số được bind** thay vì ghép thành cú pháp SQL. Một analyzer hiểu ngữ nghĩa JDBC có thể xem đây là cách sử dụng an toàn cho nguy cơ SQL injection nêu trên.

## 5. Các mức độ nhạy: không đồng nghĩa với phạm vi liên phương thức

Phạm vi (*intra* hay *interprocedural*) là **một trục**. Mức độ nhạy của phân tích là các trục khác:

| Thuộc tính | Công cụ phân biệt điều gì? | Ảnh hưởng thực tế |
| --- | --- | --- |
| **Flow-sensitive** | Trạng thái **trước và sau** các lệnh theo thứ tự điều khiển | Hiểu `x = null; x = new Object(); x.toString();` khác với truy cập ngay sau khi gán null. |
| **Path-sensitive** | Ràng buộc riêng cho các nhánh và đường đi | Giảm cảnh báo từ tổ hợp điều kiện mâu thuẫn; tăng chi phí khi số đường đi lớn. |
| **Context-sensitive** | Ngữ cảnh các **vị trí gọi** hoặc chuỗi lời gọi khác nhau | Tránh trộn thông tin của lời gọi an toàn và không an toàn vào cùng một summary quá thô. |
| **Object-sensitive / heap-sensitive** | Đối tượng nhận lời gọi, đối tượng và trường có thể được tham chiếu | Quan trọng khi nhiều instance cùng class nhưng mang trạng thái khác nhau. |
| **Field-sensitive** | Các trường riêng biệt của đối tượng | Giảm nhầm lẫn giữa `user.id` và `user.role` khi theo dõi dữ liệu. |

Ví dụ về **context sensitivity**:

```java
static String identity(String value) {
    return value;
}

String trusted = identity("fixed");
String untrusted = identity(userInput);
```

Nếu analyzer gộp mọi lần gọi `identity` vào một ngữ cảnh chung và chỉ biết “kết quả hàm **có thể** chứa dữ liệu không tin cậy”, nó có thể đánh dấu cả `trusted` là nhiễm dữ liệu, gây false positive khi giá trị đó đi đến sink. Phân tích có độ nhạy theo điểm gọi có thể giữ tách biệt hai luồng này.

**Lưu ý:** “Liên phương thức” tự nó không bảo đảm *context-sensitive* hay *path-sensitive*. Công cụ có thể phân tích qua hàng trăm hàm nhưng dùng mô hình ngữ cảnh thô. Ngược lại, phân tích trong một phương thức vẫn có thể rất nhạy với đường đi.

## 6. Đặc thù Java làm phân tích liên phương thức khó hơn

### Đa hình và dispatch động

Các lệnh `invokevirtual`/`invokeinterface` trong bytecode có thể hướng đến nhiều phương thức triển khai. Với interface, câu hỏi “phương thức nào thật sự chạy?” cần kết hợp kiểu động và khả năng tạo đối tượng. Một call graph quá rộng có thể tạo false positive; call graph thiếu đích có thể làm bỏ sót lỗi.

### Ngoại lệ và tài nguyên

Luồng điều khiển không chỉ nối `return` với bên gọi. Phương thức được gọi có thể ném ngoại lệ hoặc đóng tài nguyên:

```java
static void consume(java.io.InputStream input) throws java.io.IOException {
    input.close();
}
```

Sau `consume(stream)`, việc đọc lại `stream` có thể gây lỗi I/O do tài nguyên đã đóng. Một analyzer liên phương thức kiểm tra trạng thái tài nguyên phải truyền hiệu ứng `close()` từ thân `consume` về bên gọi. Phân tích chỉ nhìn kiểu trả về `void` sẽ bỏ qua tác động này nếu không có hợp đồng phù hợp.

### Đệ quy và vòng gọi

`a()` có thể gọi `b()`, còn `b()` lại gọi `a()`. Đồ thị lời gọi khi đó có chu trình. Phân tích tĩnh thường dùng lặp đến **điểm bất động (fixed point)** trên các tóm tắt hoặc trạng thái trừu tượng, đôi khi cần *widening* để đảm bảo hội tụ. Không thể đơn giản “mở hết” mọi lời gọi đệ quy đến vô hạn.

### Thư viện, framework và mã sinh

Spring có thể nối các thành phần qua dependency injection; reflection chọn method theo tên; lambda và `invokedynamic` tạo đường gọi mà phân tích source/bytecode cần mô hình hóa riêng. Khi chỉ có một phần dependency hoặc mã thư viện, analyzer có thể phải dùng stub/hợp đồng, mô hình thư viện hoặc giả định bảo thủ. Cần kiểm tra công cụ đang phân tích **source**, **bytecode**, hay cả hai; chúng đều thuộc phân tích tĩnh nếu không cần chạy ứng dụng.

## 7. Đọc cảnh báo: lỗi thật, thiếu ngữ cảnh hay xấp xỉ thô?

Giả sử analyzer báo `Possible division by zero` tại `return budget / count`. Một quy trình phân loại hữu ích là:

1. **Xác định điểm phát cảnh báo và phương thức chứa nó.** Đây là *sink* cần một điều kiện an toàn, ví dụ mẫu số khác 0.
2. **Truy ngược nguồn của biến.** `count` đến từ tham số, hằng số, trường đối tượng hay kết quả phương thức khác?
3. **Đi theo cạnh gọi phù hợp.** Với `parsePositive`, tìm điều kiện `count <= 0` rồi `throw`. Với `parseOrZero`, tìm đường `return 0`.
4. **Kiểm tra giả định của analyzer.** Công cụ có phân tích thân hàm được gọi không, có summary thư viện không, có đọc được dependency, có nhầm đích đa hình hay đang giới hạn call depth không?
5. **Đối chiếu khả năng thực tế.** Tạo một bộ đầu vào khả thi và test tái hiện. Với mã minh họa, `costPerItemUnsafe(null, 100)` là trường hợp chia cho 0; `costPerItem("0", 100)` ném `IllegalArgumentException` trước khi chia.
6. **Ghi quyết định.** Sửa lỗi khả thi, tăng độ chính xác của hợp đồng/phân tích nếu cần, hoặc suppress cảnh báo giả có giải thích rõ.

Hai điều cần tránh: **không có cảnh báo** không chứng minh phần mềm không lỗi; **có cảnh báo** không tự chứng minh đường đi khả thi ở cấu hình production. Cảnh báo liên phương thức là một kết quả suy luận dưới những giả định cụ thể.

### Ví dụ về nguyên nhân cảnh báo sai

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| Báo chia cho 0 sau `parsePositive` | Chỉ biết return là `int`, chưa khai thác bảo đảm `> 0` | Mở thân hàm và xem summary/annotation, kiểm tra đường kết thúc bình thường |
| Bỏ sót chia cho 0 sau `parseOrZero` | Không truyền giá trị trả về qua ranh giới phương thức hoặc giới hạn độ sâu | Kiểm tra phạm vi liên phương thức, entry point và đường gọi |
| Cảnh báo SQL injection ở dữ liệu cố định | Nhiều caller bị gộp vào chung summary không nhạy ngữ cảnh | Kiểm tra đường source → sink và call context |
| Bỏ sót nguy cơ ở implementation cụ thể | Thiếu đích gọi do reflection, classpath thiếu hoặc mô hình dispatch | Kiểm tra artifact, dependency và danh sách target của call graph |

## 8. Chọn mức phân tích phù hợp trong IDE, build và CI

Không có một cấu hình luôn tối ưu. Cần cân bằng thời gian phản hồi, số cảnh báo có thể xử lý và yêu cầu an toàn:

- **IDE / lúc viết mã:** các quy tắc nội bộ nhanh giúp bắt lỗi cục bộ như unreachable code, null dereference trong cùng phương thức hoặc điều kiện thừa. Một số công cụ còn dùng summary hoặc phân tích liên phương thức có giới hạn để phản hồi đủ nhanh.
- **Build / kiểm tra pull request:** chạy tập quy tắc ổn định hơn, có dependency cần thiết; phân tích liên phương thức hữu ích với đường dữ liệu qua service, helper, repository hoặc validation.
- **CI định kỳ / phân tích bảo mật chuyên sâu:** dành thêm tài nguyên cho các luồng source → sink dài, call graph rộng, truy vết liên phương thức và những quy tắc đòi hỏi mô hình framework.

Ví dụ, **Error Prone** thực hiện kiểm tra trong quá trình biên dịch Java; **SpotBugs** làm việc trên bytecode; **CodeQL** hỗ trợ truy vấn luồng dữ liệu giữa các thành phần chương trình theo mô hình của từng ngôn ngữ. Đây là các năng lực và điểm tích hợp khác nhau, **không phải cam kết rằng mọi quy tắc của công cụ đều liên phương thức hoặc nhạy ngữ cảnh**. Hãy đọc tài liệu phiên bản/rule cụ thể và xem báo cáo đã bao phủ những module, entry point và dependency nào.

Khi một cảnh báo mới xuất hiện, nên lưu **rule ID, vị trí sink, chuỗi bước dữ liệu/đường gọi (nếu có), mức tin cậy, giả định và phiên bản artifact**. Nhờ vậy nhóm phát triển có thể tái hiện và giải thích vì sao cảnh báo được chấp nhận, sửa hoặc loại trừ.

## 9. Tự kiểm tra

**Câu 1.** Phân tích trong `parsePositive` có thể chứng minh thuộc tính nào mà không cần đi qua lời gọi khác?

**Trả lời:** Trên đường `return` bình thường, `count > 0`. Các đầu vào không thỏa điều kiện sẽ ném ngoại lệ trước khi phương thức trả về.

**Câu 2.** Vì sao `costPerItem` có thể bị cảnh báo chia cho 0 khi analyzer chỉ nhìn riêng phương thức này?

**Trả lời:** Nó chỉ thấy một biến `int` đến từ `parsePositive(raw)` và phép chia. Nếu không có hợp đồng hoặc summary, analyzer chưa biết giá trị trả về luôn dương; đây là giới hạn thông tin tại ranh giới lời gọi, không phải bằng chứng lỗi thật.

**Câu 3.** Đường lỗi khả thi của `costPerItemUnsafe` là gì?

**Trả lời:** `raw = null` hoặc `raw = "0"` → `parseOrZero` trả `0` → `budget / count` chia cho 0 và ném `ArithmeticException` (khi không có ngoại lệ sớm hơn).

**Câu 4.** Một công cụ liên phương thức luôn phân biệt được hai lần gọi `identity("fixed")` và `identity(userInput)` hay không?

**Trả lời:** Không. Điều đó còn phụ thuộc độ nhạy ngữ cảnh và cách công cụ biểu diễn, kết hợp thông tin từ nhiều caller.

**Câu 5.** Tại sao cần xem cả tác động lên heap và ngoại lệ khi phân tích liên phương thức?

**Trả lời:** Phương thức có thể thay đổi trạng thái đối tượng hoặc kết thúc bằng ngoại lệ mà không trả về giá trị; những tác động đó quyết định đường thực thi và tính đúng đắn của các lệnh ở bên gọi.

## Ghi nhớ

- **Trong một phương thức:** theo dõi CFG, luồng dữ liệu và các điều kiện nội bộ; lời gọi ra ngoài cần thông tin bổ sung.
- **Liên phương thức:** nối lời gọi, tham số, giá trị trả về, ngoại lệ và trạng thái đối tượng; có thể tìm lỗi và chứng minh điều kiện bảo vệ nằm ở nhiều lớp mã.
- **Call graph và function summary** giúp mở rộng phạm vi phân tích, nhưng tính đúng đắn phụ thuộc các đích gọi, giả định về thư viện và mức xấp xỉ.
- **Phạm vi phân tích khác với độ nhạy đường đi/ngữ cảnh/đối tượng.** Phạm vi rộng không tự động có nghĩa chính xác.
- **Thực hành:** khi đọc cảnh báo, truy ngược cả luồng trong phương thức lẫn qua phương thức, xác minh một đường thực thi khả thi và ghi lại bằng chứng trước khi sửa hoặc suppress.
