# Phân tích tĩnh là gì và bài toán suy luận về chương trình mà không chạy chương trình đích

> **Bối cảnh:** Bài học thuộc chương **Tổng quan** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Trọng tâm là hiểu vì sao một công cụ có thể cảnh báo về lỗi, rủi ro bảo mật hoặc hành vi đáng ngờ chỉ từ mã nguồn hay bytecode Java, trước khi chương trình đích được chạy. Các khái niệm về luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và tích hợp công cụ sẽ được giới thiệu ở mức nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **phân tích tĩnh** (static analysis) và phân biệt nó với kiểm thử, gỡ lỗi hoặc giám sát khi chạy.
2. Mô tả cách công cụ xây dựng các khả năng thực thi từ cấu trúc chương trình, thay vì cần một bộ dữ liệu đầu vào cụ thể.
3. Đọc một cảnh báo như **giả thuyết có căn cứ về đường đi và trạng thái chương trình**, biết cách kiểm tra cảnh báo đúng hoặc sai.
4. Hiểu vì sao phân tích tĩnh phải xấp xỉ, dẫn đến **false positive**, **false negative** và các đánh đổi về thời gian, tài nguyên, độ chính xác.
5. Nhận diện những nhóm lỗi/rủi ro có thể phát hiện và vị trí của công cụ phân tích Java trong IDE, build và CI.

## 1. Phân tích tĩnh là gì?

**Phân tích tĩnh mã nguồn** là việc kiểm tra một biểu diễn của chương trình — chẳng hạn mã nguồn, cây cú pháp (AST), bytecode, đồ thị luồng điều khiển — **mà không cần thực thi chương trình đích với đầu vào thử nghiệm** để quan sát kết quả. Công cụ phân tích vẫn là một chương trình đang chạy: nó đọc, giải mã, xây dựng mô hình và suy luận trên chương trình khác.

Ví dụ, trước khi chạy phương thức Java dưới đây, ta đã có thể thấy nguy cơ truy cập đối tượng `null`:

```java
static int getLength(String text) {
    return text.length();
}
```

Để nhận xét điều này, công cụ không cần gọi `getLength(null)`. Nó chỉ cần biết rằng tham số `text` có thể là `null` và lệnh `text.length()` đòi hỏi đối tượng khác `null`. Nếu không có hợp đồng hoặc thông tin tại nơi gọi chứng minh `text` luôn khác `null`, công cụ có cơ sở báo **khả năng xảy ra** `NullPointerException`.

Điểm mấu chốt: một kết quả phân tích tĩnh thường nói về **tập những hành vi có thể xảy ra**, chứ không phải một lần chạy đã xảy ra. “Có khả năng lỗi” và “đã quan sát được lỗi” là hai phát biểu khác nhau.

### Phân tích tĩnh, kiểm thử và theo dõi runtime

| Cách tiếp cận | Đầu vào chủ yếu | Bằng chứng thu được | Giới hạn đặc trưng |
| --- | --- | --- | --- |
| **Phân tích tĩnh** | Mã nguồn, AST, bytecode, thông tin kiểu, cấu hình quy tắc | Đường đi hoặc trạng thái *có thể* dẫn đến lỗi; vi phạm quy tắc; đôi khi bằng chứng không thể xảy ra lỗi trong một phạm vi xác định | Phải xấp xỉ hành vi; phụ thuộc mô hình và giả định |
| **Kiểm thử tự động** | Chương trình thực thi, ca kiểm thử, dữ liệu đầu vào và môi trường | Kết quả thực tế của *những lần chạy được chọn* | Có thể bỏ sót đường đi chưa được thử |
| **Gỡ lỗi (debugging)** | Một lần chạy cụ thể, điểm dừng, trạng thái runtime | Giá trị và chuỗi sự kiện quan sát được | Thường chỉ giải thích tình huống được tái hiện |
| **Giám sát runtime** | Ứng dụng đang chạy, log, metric, trace | Hành vi thực tế của hệ thống trong môi trường vận hành | Chỉ thấy những gì đã xảy ra và được ghi nhận |

Các kỹ thuật này bổ trợ nhau. Một kiểm thử cho thấy lỗi đã xuất hiện với một đầu vào cụ thể; một phân tích tĩnh có thể tìm thêm đường đi có nguy cơ mà bộ kiểm thử hiện tại chưa kích hoạt.

## 2. “Suy luận về chương trình” thực sự có nghĩa gì?

Hãy coi chương trình như một tập các quy tắc biến đổi trạng thái. Trạng thái có thể gồm giá trị biến, đối tượng trên heap, tham chiếu, tệp đang mở, dữ liệu đầu vào, ngoại lệ và vị trí lệnh kế tiếp. Tùy điều kiện, một trạng thái có thể dẫn tới nhiều trạng thái kế tiếp.

Với một chương trình `P`, điều ta muốn biết có thể là:

- Có tồn tại đầu vào nào khiến `P` truy cập `null`, chia cho 0 hoặc vượt giới hạn mảng?
- Có đường đi nào từ đầu vào không đáng tin cậy đến câu lệnh SQL nguy hiểm?
- Tài nguyên đã mở có được đóng trên **mọi** đường đi hay không?
- Có câu lệnh nào không thể đạt tới, hoặc biến nào có giá trị chắc chắn bằng một hằng số?

Đây là những câu hỏi về **hành vi và đường đi khả dĩ**. Nếu một phương thức có 10 nhánh điều kiện, ta không chỉ xem 10 dòng `if` riêng lẻ: cần xét những tổ hợp điều kiện nào có thể cùng đúng, và mỗi tổ hợp làm thay đổi trạng thái thế nào. Vòng lặp, lời gọi phương thức, đa hình và nhiều đối tượng liên kết khiến số khả năng tăng mạnh.

### Một ví dụ suy luận đường đi

```java
static int lengthOrZero(String text, boolean bypass) {
    if (text == null && !bypass) {
        return 0;
    }
    return text.length();
}
```

Nếu chỉ thấy phép gọi `text.length()` và biết `text` có thể bằng `null`, ta có thể nêu một cảnh báo chung. Nhưng phân tích chính xác hơn cần xét điều kiện ở nhánh trước đó:

| `text` | `bypass` | Đường đi | Kết quả |
| --- | --- | --- | --- |
| `null` | `false` | Điều kiện `if` đúng → `return 0` | An toàn |
| `null` | `true` | Bỏ qua `return` → `text.length()` | **Ném `NullPointerException`** |
| Khác `null` | `false` hoặc `true` | Đi tới `text.length()` | Không lỗi `null` tại lệnh này |

Như vậy, đầu vào `(null, true)` là **chứng cứ về một đường đi gây lỗi**, ngay cả khi chưa thực thi phương thức. Một sửa chữa đúng với mục tiêu trả 0 khi thiếu văn bản là:

```java
static int lengthOrZero(String text, boolean bypass) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Trong phiên bản sửa, tham số `bypass` không còn ảnh hưởng đến kết quả và có thể được loại khỏi chữ ký nếu không cần để tương thích API. Điều quan trọng là ta đã tạo một **điều kiện bảo vệ áp dụng cho mọi đường đi** trước phép truy cập.

### Đọc đường đi dưới dạng đồ thị

```mermaid
flowchart TD
    A["Bắt đầu: text, bypass"] --> B{"text == null && !bypass?"}
    B -->|"Đúng"| C["return 0"]
    B -->|"Sai"| D["Gọi text.length()"]
    D --> E{"text có null?"}
    E -->|"Có"| F["NullPointerException"]
    E -->|"Không"| G["Trả về độ dài"]
```

Sơ đồ thể hiện **luồng điều khiển** (control flow): chương trình có thể đi từ khối lệnh nào sang khối lệnh nào. Để quyết định nhánh đi được hay không, công cụ còn cần biết dữ liệu có những giá trị khả dĩ nào tại từng điểm; đó là **luồng dữ liệu** (data flow).

## 3. Công cụ phân tích tĩnh nhìn thấy gì?

Các công cụ không nhất thiết hoạt động giống nhau. Một trình kiểm tra quy ước có thể chỉ duyệt AST; công cụ tìm lỗi phức tạp hơn có thể phân tích liên phương thức, giả lập giá trị trừu tượng hoặc truy vết dữ liệu giữa nhiều hàm.

Một quy trình điển hình:

1. **Thu thập đầu vào:** tệp `.java`, thư viện phụ thuộc, classpath, cấu hình compiler hoặc tệp `.class`/JAR.
2. **Xây dựng biểu diễn:** phân tích cú pháp thành **AST** hoặc giải mã bytecode JVM, xác định kiểu, biến, lời gọi và quan hệ giữa các phương thức.
3. **Tạo mô hình điều khiển:** dựng **CFG** (control-flow graph) chứa nhánh, vòng lặp, `return`, `throw` và các cạnh ngoại lệ khi cần.
4. **Tính thông tin trạng thái:** truyền thông tin như “biến này có thể `null`”, “giá trị này đến từ người dùng”, “tài nguyên có thể đang mở” qua các cạnh CFG.
5. **Áp dụng quy tắc:** kiểm tra tại điểm nhạy cảm (deref, truy cập mảng, sử dụng API, thực thi SQL...), sinh cảnh báo kèm vị trí và lý do.
6. **Hiển thị và xử lý:** kết quả về IDE, báo cáo build hoặc CI, cho phép người phát triển xác minh và sửa.

| Biểu diễn | Thể hiện điều gì? | Thích hợp cho |
| --- | --- | --- |
| **Mã nguồn/AST** | Cấu trúc khai báo, biểu thức, kiểu và cú pháp | Quy tắc cú pháp, quy ước API, kiểm tra mẫu mã |
| **Bytecode JVM** | Các lệnh JVM sau biên dịch, cả khi không có mã nguồn của thư viện | Phát hiện mẫu lỗi ở mã đã biên dịch, phân tích phụ thuộc |
| **CFG** | Các khối lệnh và đường chuyển điều khiển khả dĩ | Reachability, đường đi lỗi, phân tích biến qua nhánh |
| **Thông tin luồng dữ liệu** | Thuộc tính của giá trị tại các điểm trong chương trình | Nullability, constant propagation, taint, tài nguyên |
| **Call graph** | Các quan hệ gọi phương thức có thể xảy ra | Phân tích qua nhiều phương thức, nguồn → đích dữ liệu |

**Mã nguồn và bytecode là hai điểm vào khác nhau**, không phải hai định nghĩa khác nhau của phân tích tĩnh. Ví dụ, công cụ dựa trên compiler Java có thể biết kiểu và vị trí AST; công cụ dựa trên bytecode có thể tìm lỗi trong class đã biên dịch. Với lời gọi ảo, reflection hoặc nạp lớp động, call graph có thể thiếu thông tin nên công cụ phải dùng giả định bảo thủ.

### Ví dụ luồng dữ liệu qua các nhánh

```java
static void printName(String input, boolean shouldPrint) {
    String name = null;

    if (shouldPrint) {
        name = input;
    }

    System.out.println(name.length());
}
```

Ngay trước `name.length()`, ta có thể suy luận:

- Đi qua nhánh `shouldPrint == false`: `name` chắc chắn `null`.
- Đi qua nhánh `shouldPrint == true`: `name` bằng `input`, vốn cũng **có thể** `null`.
- Khi hợp nhất hai đường đi, thông tin an toàn nhất là `name` **có thể `null`**.

Không cần lựa chọn cụ thể một giá trị cho `input` và chạy chương trình để đưa ra nhận xét này. Quá trình **hợp nhất thông tin từ các nhánh** là thao tác quan trọng trong nhiều phương pháp phân tích tĩnh.

## 4. Vì sao phân tích tĩnh phải xấp xỉ?

Với các chương trình tổng quát, không tồn tại thuật toán luôn kết luận đúng và đầy đủ về mọi tính chất hành vi không tầm thường, đồng thời luôn dừng trên mọi đầu vào. Bài toán dừng (halting problem) là rào cản kinh điển: một chương trình phân tích bất kỳ không thể luôn xác định một chương trình khác có dừng hay không. Các bài toán như “liệu lỗi có thể xuất hiện trên một đường đi nào đó?” cũng gặp giới hạn tương tự trong trường hợp tổng quát.

Vì thế, công cụ thực tế giới hạn phạm vi hoặc **xấp xỉ tập trạng thái có thể xảy ra**. Thay vì lưu mọi giá trị và mọi đối tượng, nó có thể chỉ theo dõi các thuộc tính cần thiết.

Chẳng hạn với nullability, một miền giá trị trừu tượng đơn giản là:

| Giá trị trừu tượng | Ý nghĩa |
| --- | --- |
| `Unreachable` | Không có đường đi hợp lệ đến vị trí này |
| `Null` | Chắc chắn là `null` |
| `NonNull` | Chắc chắn khác `null` |
| `MaybeNull` | Có thể `null` hoặc khác `null` |

Khi hai nhánh gặp nhau, `Null` và `NonNull` hợp nhất thành `MaybeNull`. Khi đi qua `if (x != null)`, một công cụ đủ khả năng theo dõi nhánh có thể thu hẹp `x` thành `NonNull` trên nhánh đúng. Với vòng lặp, quá trình cập nhật trạng thái được lặp lại tới một **điểm bất động** (fixpoint), đôi khi dùng kỹ thuật mở rộng (widening) để bảo đảm thuật toán kết thúc.

Đây là ý tưởng nhập môn của **diễn giải trừu tượng** (abstract interpretation): tính trên một miền thông tin hữu hạn hoặc có cấu trúc, thay cho mọi trạng thái thực. Khi một phép xấp xỉ trên bao phủ đầy đủ hành vi thực theo mô hình giả định, ta gọi nó là *over-approximation*:

```text
Tập hành vi thực có thể xảy ra  ⊆  Tập hành vi mà phân tích xem là có thể
```

Hệ quả là công cụ có thể xem một đường đi **không khả thi trong thực tế** như đường đi khả thi và sinh cảnh báo dư.

### False positive và false negative

- **True positive:** cảnh báo chỉ ra một vấn đề có thật trong điều kiện/phạm vi đang xét.
- **False positive:** cảnh báo xuất hiện nhưng đường đi hoặc điều kiện gây lỗi không thể xảy ra trong thực tế theo các tiền đề đúng của hệ thống.
- **False negative:** có vấn đề thật nhưng công cụ không phát hiện.
- **True negative:** trường hợp không có vấn đề và công cụ cũng không cảnh báo.

Trong phân tích hướng **chứng minh an toàn**, một phép xấp xỉ bao phủ đầy đủ các hành vi có thể giúp khẳng định “không có lỗi thuộc loại đã mô hình hóa” khi phân tích không tìm được đường đi lỗi. Đổi lại, nó có thể tạo false positive. Nhiều công cụ tìm lỗi thực dụng chọn heuristic, giới hạn độ sâu, thời gian hoặc mô hình thư viện để giảm nhiễu và tăng tốc; vì thế **không thể mặc định rằng không có cảnh báo đồng nghĩa với không có lỗi**.

> Thuật ngữ *sound* và *complete* có thể được định nghĩa theo hướng mục tiêu khác nhau giữa hệ kiểm chứng và bộ phát hiện lỗi. Khi đọc tài liệu công cụ, hãy kiểm tra rõ: công cụ cam kết không bỏ sót hành vi nào, không báo sai, hay chỉ đưa ra những phát hiện có độ tin cậy cao trong phạm vi quy tắc cụ thể?

### Một cảnh báo có thể là false positive như thế nào?

```java
static int safeLength(String input) {
    String value = null;
    boolean ready = false;

    if (input != null) {
        value = input;
        ready = true;
    }

    if (ready) {
        return value.length();
    }
    return 0;
}
```

Ở đây, nếu `ready` là `true` thì nhánh gán `value = input` đã xảy ra khi `input != null`; do đó `value.length()` an toàn. Phân tích **không theo dõi quan hệ giữa các biến** có thể hợp nhất `value` thành `MaybeNull` và cảnh báo. Phân tích nhạy theo đường đi (path-sensitive) hoặc theo dõi quan hệ `ready ⇒ value != null` có thể loại cảnh báo này.

Tuy nhiên, không nên mặc định mọi cảnh báo ở một đoạn mã “trông có vẻ an toàn” đều là false positive. Phải kiểm tra tiền đề, các nhánh, ngoại lệ, tác dụng phụ của lời gọi và dữ liệu thực sự có thể đến từ đâu.

## 5. Từ quy tắc đơn giản đến truy vết nguy cơ bảo mật

Không phải mọi cảnh báo đều cần suy luận phức tạp. Các quy tắc có thể trải từ so khớp mẫu cú pháp đến phân tích theo luồng giữa nhiều phương thức.

| Nhóm quy tắc | Câu hỏi công cụ đặt ra | Ví dụ kết quả |
| --- | --- | --- |
| Cú pháp/quy ước | Mã có vi phạm quy ước hoặc API bị cấm? | Import không dùng, gọi API đã cấm |
| Điều khiển | Có đường đi tới lệnh này, hoặc nhánh nào không bao giờ chạy? | Dead code, điều kiện luôn sai |
| Dữ liệu/giá trị | Tại lệnh này, biến có thể chứa giá trị nguy hiểm nào? | Null dereference, chia cho 0 |
| Tài nguyên | Có đường đi kết thúc mà tài nguyên vẫn chưa được giải phóng? | Chưa đóng stream/connection |
| Bảo mật/taint | Dữ liệu không đáng tin có tới thao tác nhạy cảm mà chưa được xử lý đúng? | SQL injection, command injection |
| Liên phương thức | Giá trị hoặc tác động đi qua các lời gọi nào? | Nguồn từ controller tới truy vấn DAO |

### Ví dụ: từ HTTP input tới SQL injection

```java
static boolean userExists(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT 1 FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        return results.next();
    }
}
```

Một phân tích **taint** cơ bản theo dõi ba yếu tố:

1. **Source:** `request.getParameter("name")` lấy dữ liệu bên ngoài không đáng tin cậy.
2. **Propagation:** phép nối chuỗi truyền dữ liệu này vào `sql`.
3. **Sink:** `executeQuery(sql)` thực thi câu SQL có cấu trúc bị ảnh hưởng bởi dữ liệu đầu vào.

Với đầu vào như `' OR '1'='1`, giá trị người dùng có thể biến đổi ý nghĩa câu truy vấn. Công cụ có thể chỉ ra đường truyền dữ liệu nguy hiểm ngay cả khi chưa gửi HTTP request hay kết nối tới cơ sở dữ liệu.

Một cách khắc phục đúng là **tham số hóa truy vấn**:

```java
static boolean userExists(HttpServletRequest request, Connection connection)
        throws SQLException {
    String sql = "SELECT 1 FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, request.getParameter("name"));

        try (ResultSet results = statement.executeQuery()) {
            return results.next();
        }
    }
}
```

Dữ liệu đầu vào lúc này được truyền qua tham số ràng buộc, không được ghép trực tiếp thành cú pháp SQL. Kiểm tra hợp lệ dữ liệu vẫn có thể cần cho nghiệp vụ; riêng việc escape chuỗi thủ công thường không thay thế được prepared statement.

Cần hiểu rằng phát hiện taint phụ thuộc vào mô hình **source**, **sink**, các hàm truyền dữ liệu và cách xử lý an toàn (**sanitizer**). Nếu luồng đi qua thư viện không được mô hình hóa, reflection, truy vấn tạo động hoặc logic tùy biến, công cụ có thể báo thiếu hoặc báo dư. Một cảnh báo bảo mật cần được đánh giá trong bối cảnh đường truyền cụ thể.

## 6. Đọc một cảnh báo tĩnh như thế nào?

Một cảnh báo nên được đọc thành câu hỏi có thể kiểm chứng: **“Có đường đi hợp lệ nào dẫn tới hành vi này, dưới những giả định nào?”** Ví dụ:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: UserService.java:42
Message: "user" may be null when calling getName()
Trace (if available):
  repository.findById(...)  →  user
  missing-value branch      →  user may be null
  user.getName()            →  potential dereference
```

Mẫu này là minh họa, không phải định dạng chuẩn của mọi công cụ.

Khi xử lý, nên đi theo thứ tự:

1. **Xác định điểm báo lỗi:** file, dòng, phép toán và quy tắc. Đọc cả biểu thức và đoạn code xung quanh.
2. **Kiểm tra điều kiện tới được:** biến nhận giá trị từ đâu, qua nhánh nào, lời gọi nào; có trường hợp làm điều kiện báo lỗi trở thành đúng không?
3. **Kiểm tra hợp đồng và giả định:** `@NonNull`, kiểu nullable, validation đầu vào, mô hình thư viện, cấu hình framework, các giả định mà công cụ biết hoặc không biết.
4. **Thử dựng một phản ví dụ:** với null dereference, xác định đầu vào và điều kiện cụ thể gây dereference; với SQL injection, xác định source, các bước truyền và sink.
5. **Chọn cách xử lý:** sửa lỗi thực, cải thiện hợp đồng/kiểu để công cụ hiểu, điều chỉnh quy tắc/mô hình khi cảnh báo sai, hoặc suppress có lý do rõ ràng nếu không có lựa chọn tốt hơn.

Đừng chỉ dựa vào mức **severity**. Severity thường phản ánh tác động hoặc phân loại chính sách; **confidence** phản ánh mức tin cậy của phát hiện, và cả hai còn tùy cấu hình, mô hình công cụ. Một cảnh báo “cao” vẫn cần được tái kiểm tra theo bối cảnh; một cảnh báo “thấp” ở đường xử lý dữ liệu nhạy cảm vẫn có thể đáng ưu tiên.

Một suppress không làm lỗi biến mất. Nếu suppression cần thiết, nên gắn với đoạn mã hẹp nhất, ghi lý do và điều kiện an toàn, rồi xem xét lại khi code hoặc môi trường thay đổi.

## 7. Những giới hạn nên ghi nhớ

**Độ chính xác và chi phí:** Phân tích nhạy theo đường đi, bối cảnh gọi hàm (context-sensitive), đối tượng (object-sensitive) và luồng (flow-sensitive) có thể tìm ra nhiều quan hệ hơn, nhưng thường tốn CPU/bộ nhớ. Phân tích nhanh trong IDE có thể chấp nhận ít chi tiết hơn phân tích sâu ở CI.

**Phụ thuộc vào biểu diễn:** Kiểm tra mã nguồn thường hiểu cấu trúc cú pháp và chú thích tốt hơn; phân tích bytecode thấy hành vi sau biên dịch nhưng có thể mất một số thông tin nguồn. Mã sinh tự động, annotation processor và thư viện ngoài có thể ảnh hưởng kết quả. Dù quá trình build có thể chạy công cụ hoặc plugin biên dịch, điều đó khác với việc thực thi luồng nghiệp vụ của chương trình đích để kiểm thử.

**Tính động của Java:** Reflection, dynamic proxy, class loading, dependency injection và lời gọi qua interface làm tập đích gọi khó xác định chính xác. Native code, tài nguyên bên ngoài và cấu hình runtime cũng có thể nằm ngoài mô hình.

**Ngoại lệ và đồng thời:** Các cạnh `throw`/`catch`/`finally`, rò rỉ tài nguyên khi ném ngoại lệ, nhiều luồng, race condition và thứ tự sự kiện làm không gian trạng thái tăng. Không phải bộ phân tích nào cũng mô hình hóa đầy đủ.

**Nguy cơ bảo mật phụ thuộc ngữ cảnh:** Chỉ thấy đầu vào đi tới một hàm chưa đủ để kết luận khai thác được. Quyền hạn, lớp kiểm soát, dạng dữ liệu và API cụ thể ảnh hưởng đến khả năng và mức độ nghiêm trọng của lỗ hổng.

Vì vậy, phân tích tĩnh hỗ trợ việc viết và đánh giá mã an toàn hơn, nhưng **không thay thế kiểm thử, code review, kiểm tra cấu hình và quan sát runtime**.

## 8. Phân tích tĩnh nằm ở đâu trong quy trình phát triển Java?

Trong Java, công cụ phân tích có thể hoạt động ở nhiều giai đoạn. Đầu vào và chi phí quyết định vị trí hợp lý.

| Vị trí | Cách dùng | Lợi ích chính |
| --- | --- | --- |
| **IDE** | Chạy quy tắc nhẹ khi chỉnh sửa, hiển thị gạch chân/cảnh báo trong editor | Phản hồi nhanh trước khi commit |
| **Build cục bộ** | Chạy source analysis hoặc bytecode analysis bằng Maven/Gradle | Kết quả có thể lặp lại trong môi trường build |
| **Pull request / CI** | Chạy bộ quy tắc thống nhất, báo phát hiện trên diff hoặc tổng dự án | Kiểm soát chất lượng trước khi merge |
| **Phân tích định kỳ** | Chạy quy tắc chuyên sâu, phân tích nhiều module, cập nhật mô hình | Phát hiện các vấn đề tốn tài nguyên phân tích |

Ví dụ một pipeline khái niệm:

```text
Thay đổi mã
    ↓
Kiểm tra quy tắc mã nguồn / biên dịch Java
    ↓
Phân tích mã đã biên dịch (nếu công cụ cần bytecode)
    ↓
Kiểm thử tự động và các kiểm tra khác
    ↓
Báo cáo phát hiện, ưu tiên sửa, quyết định merge
```

Các công cụ thường gặp minh họa phạm vi:

- **Checkstyle:** tập trung vào quy ước và cấu trúc mã Java.
- **PMD:** kiểm tra các mẫu mã đáng ngờ và quy tắc về thiết kế/chất lượng nguồn.
- **SpotBugs:** phân tích bytecode Java để tìm mẫu lỗi tiềm ẩn.
- **Error Prone:** phát hiện mẫu lỗi trong quá trình biên dịch Java.
- **Công cụ SAST/data-flow:** phân tích đường truyền dữ liệu và những nguy cơ bảo mật theo mô hình của từng công cụ.

Đây là các nhóm khả năng minh họa; tập quy tắc, hỗ trợ phiên bản Java và cách tích hợp cụ thể phải được đối chiếu với cấu hình thực của dự án.

Một cách triển khai thực tế là bắt đầu với các quy tắc có tín hiệu tốt, đo số cảnh báo hiện có, sửa lỗi có tác động lớn và thiết lập chuẩn cho **mã mới**. Nếu lập tức bắt mọi cảnh báo lịch sử thành lỗi build, nhóm dễ bị ngập trong nhiễu và bỏ qua các cảnh báo quan trọng. Khi bộ quy tắc ổn định, CI có thể fail theo ngưỡng hoặc nhóm quy tắc đã thống nhất.

## 9. Bài tập tự kiểm tra

**Bài 1 – Phân biệt tĩnh và động.** Một công cụ không gọi phương thức Java nhưng chỉ ra rằng `array[index]` có thể bị truy cập khi `index < 0`. Đây là loại bằng chứng nào? Nếu unit test gọi phương thức với `index = -1` và thu được `ArrayIndexOutOfBoundsException`, bằng chứng mới khác gì?

**Bài 2 – Tìm đường đi gây lỗi.** Phân tích phương thức:

```java
static int divide(int value, boolean useDefault) {
    if (value == 0 && useDefault) {
        return 1;
    }
    return 100 / value;
}
```

Hãy xác định một cặp đầu vào dẫn đến `ArithmeticException`. Sau đó sửa điều kiện để phép chia luôn tránh mẫu số bằng 0.

**Bài 3 – Cảnh báo có thể sai.** Trong ví dụ `safeLength` ở mục 4, tại sao phân tích chỉ hợp nhất trạng thái từng biến riêng lẻ có thể cảnh báo `value.length()`, trong khi phân tích giữ quan hệ giữa `ready` và `value` có thể kết luận an toàn?

**Bài 4 – Truy vết dữ liệu.** Trong ví dụ SQL ở mục 5, hãy chỉ ra source, bước propagation, sink và lý do `PreparedStatement` làm thay đổi kết luận về SQL injection.

### Gợi ý đáp án

- **Bài 1:** Cảnh báo tĩnh là suy luận về một đường đi *có thể* xảy ra; kết quả unit test là quan sát trực tiếp trên một đầu vào cụ thể.
- **Bài 2:** `value = 0` và `useDefault = false` khiến chương trình thực hiện `100 / 0`. Cần kiểm tra `if (value == 0) return 1;` trước phép chia nếu chính sách nghiệp vụ cho phép giá trị mặc định đó.
- **Bài 3:** Khi `ready == true` thì `value` đã được gán từ `input != null`. Phân tích không giữ tương quan có thể nhìn `value` như `MaybeNull` dù nhánh lỗi không khả thi.
- **Bài 4:** Source là HTTP parameter; propagation là nối chuỗi; sink là `executeQuery`. Prepared statement tách dữ liệu tham số khỏi cú pháp của câu SQL.

## 10. Những điều cần nắm trước khi học sâu hơn

- **Phân tích tĩnh** suy luận từ biểu diễn chương trình mà không cần chạy chương trình đích bằng những đầu vào cụ thể; công cụ phân tích tự nó vẫn thực thi.
- Bản chất công việc là suy luận về **đường đi** và **trạng thái có thể xảy ra**. CFG mô tả đường điều khiển, data-flow mô tả thuộc tính của dữ liệu dọc theo đường đó.
- Vì số trạng thái rất lớn và có giới hạn lý thuyết, phân tích dùng **xấp xỉ**. Cảnh báo có thể là false positive, và việc không có cảnh báo không chứng minh hệ thống tuyệt đối an toàn.
- Một cảnh báo tốt được đọc cùng **đường dẫn chứng**, giả định, nguồn dữ liệu, điểm sử dụng nhạy cảm và phạm vi mà công cụ thật sự phân tích.
- Trong dự án Java, dùng phân tích ngay tại IDE và build/CI giúp phát hiện vấn đề sớm; vẫn cần kiểm thử, review và các kiểm tra vận hành để hoàn thiện bằng chứng về chất lượng phần mềm.

**Thuật ngữ cần nhớ:** static analysis, AST, bytecode, CFG, data flow, abstract interpretation, fixpoint, soundness, false positive, false negative, source, sink, taint, path sensitivity.
