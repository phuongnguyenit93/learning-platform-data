# Phân biệt cú pháp hợp lệ và hành vi đúng theo yêu cầu

## Mục tiêu học tập

Khi đánh giá chất lượng mã Java, câu hỏi “chương trình có chạy được không?” không đồng nghĩa với “chương trình có làm đúng điều người dùng cần không?”. Một đoạn mã có thể đúng cú pháp, hợp lệ về kiểu, vượt qua kiểm tra biên dịch và vẫn trả về kết quả sai, gây ngoại lệ hoặc tạo nguy cơ bảo mật.

Sau bài học, bạn có thể:

- Phân biệt **cú pháp hợp lệ**, **ràng buộc kiểu và ngữ nghĩa tĩnh**, **hành vi khi chạy**, và **tính đúng đắn đối với đặc tả yêu cầu**.
- Giải thích những gì trình biên dịch Java, công cụ phân tích tĩnh, kiểm thử và người rà soát mã có thể hoặc không thể kết luận.
- Đọc một ví dụ Java có lỗi nghiệp vụ dù `javac` chấp nhận; xác định điều kiện đầu vào, đầu ra và trường hợp biên.
- Dùng luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng để phát hiện nguy cơ, đồng thời hiểu vì sao “không có cảnh báo” chưa phải bằng chứng đáp ứng yêu cầu.
- Biến yêu cầu thành hợp đồng, trường hợp kiểm thử và tiêu chí review có thể kiểm chứng.

Bài học nằm trong chủ đề **Kiểu và ngữ nghĩa** của học phần phân tích tĩnh mã nguồn và bytecode Java. Trọng tâm là phân biệt **tính hợp lệ theo quy tắc ngôn ngữ** với **tính đúng đắn theo mục tiêu của hệ thống**.

## 1. Bốn lớp câu hỏi về một chương trình

| Lớp | Câu hỏi | Ai/cái gì thường kiểm tra? | Ví dụ kết quả |
| --- | --- | --- | --- |
| **Cú pháp (syntax)** | Các token, dấu ngoặc, từ khóa và biểu thức có tuân theo ngữ pháp Java không? | Bộ phân tích từ vựng/cú pháp trong `javac`, IDE | Thiếu dấu `;` hoặc đóng ngoặc: lỗi biên dịch |
| **Ngữ nghĩa tĩnh (static semantics)** | Tên, kiểu dữ liệu, quyền truy cập, tính gán trước và các quy tắc compile-time có hợp lệ không? | Bộ kiểm tra kiểu và các phép phân tích của `javac`, IDE | Không thể gán `String` cho `int`: lỗi biên dịch |
| **Ngữ nghĩa thực thi (runtime semantics)** | Với một đầu vào/trạng thái cụ thể, chương trình tính gì, thay đổi gì, ném ngoại lệ gì? | JVM khi thực thi; kiểm thử, debugger, quan sát hệ thống | Chia cho 0 gây `ArithmeticException` |
| **Đúng theo đặc tả (requirements correctness)** | Hành vi thực tế có thỏa điều người dùng, hợp đồng API và quy tắc nghiệp vụ yêu cầu không? | Đặc tả, test oracle, kiểm thử, code review; công cụ kiểm chứng khi thuộc tính được mô tả đủ rõ | Giá giảm 20% phải còn 80% giá gốc, kể cả giá trị lớn |

Các lớp có quan hệ nhưng không thay thế nhau:

```mermaid
flowchart TD
    A[Mã nguồn Java] --> B{Cú pháp hợp lệ?}
    B -->|Không| C[Lỗi parse / biên dịch]
    B -->|Có| D{Ràng buộc ngữ nghĩa tĩnh hợp lệ?}
    D -->|Không| E[Lỗi kiểu / compile-time]
    D -->|Có| F[Chương trình có thể biên dịch]
    F --> G[Thực thi với đầu vào và môi trường]
    G --> H[Hành vi có thể quan sát]
    I[Đặc tả và hợp đồng] --> J{Hành vi có đáp ứng yêu cầu?}
    H --> J
    J -->|Không| K[Lỗi chức năng hoặc lỗi an toàn]
    J -->|Có trong phạm vi kiểm tra| L[Bằng chứng phù hợp đặc tả]
```

**Điểm mấu chốt:** kiểm tra kiểu là một dạng *phân tích tĩnh*, nhưng chỉ phát biểu về những ràng buộc mà ngôn ngữ quy định. Các quy tắc nghiệp vụ thường không tự xuất hiện trong hệ kiểu Java. Tính hợp lệ theo kiểu vì thế **không suy ra** tính đúng theo yêu cầu.

### 1.1. Hai lỗi không vượt qua biên dịch

Ví dụ **sai cú pháp**:

```java
int quantity = 2
System.out.println(quantity);
```

Dấu `;` bị thiếu. Trình phân tích cú pháp không thể chấp nhận chuỗi lệnh như chương trình Java hoàn chỉnh.

Ví dụ **cú pháp có cấu trúc hợp lệ nhưng sai kiểu**:

```java
int quantity = "two"; // incompatible types
```

Cú pháp của một phép khai báo gán biến là hợp lệ, nhưng vế phải có kiểu `String` và không thể chuyển trực tiếp sang `int`. Đây là vi phạm quy tắc **ngữ nghĩa tĩnh**, thường được trình biên dịch phát hiện.

Không phải mọi thứ mà người ta thường gọi “lỗi compiler” đều là lỗi cú pháp. Phân biệt lỗi parse với lỗi kiểu giúp đọc chẩn đoán chính xác hơn.

### 1.2. Biên dịch được nhưng runtime có thể thất bại

```java
static int itemsPerBox(int items, int boxes) {
    return items / boxes;
}
```

Hàm này hợp lệ và biên dịch được. Tuy nhiên, `itemsPerBox(10, 0)` ném `ArithmeticException`. Java cho phép phép chia `int` trong mã nguồn; điều kiện mẫu số khác 0 phụ thuộc giá trị khi thực thi. Công cụ phân tích luồng dữ liệu có thể cảnh báo nếu suy ra `boxes` có thể bằng 0, nhưng `javac` không từ chối phương thức chỉ vì tham số có *khả năng* bằng 0.

Lưu ý: ngữ nghĩa runtime không chỉ là ngoại lệ. Chương trình có thể **chạy xong bình thường và trả về kết quả sai**. Trường hợp này thường khó phát hiện hơn vì không có stack trace.

## 2. Ví dụ xuyên suốt: tính giá sau giảm giá

Giả sử một dịch vụ bán hàng có yêu cầu sau:

> Với giá ban đầu `priceCents` là số nguyên không âm và tỷ lệ giảm `discountPercent` trong khoảng 0–100, trả về số tiền còn lại tính theo đơn vị cent. Phần tiền được giảm tính bằng phép chia nguyên lấy phần nguyên xuống của `priceCents × discountPercent / 100`. Đầu vào ngoài phạm vi phải bị từ chối.

Đặc tả trên cung cấp ba thông tin quan trọng:

1. **Tiền điều kiện** (*precondition*): `priceCents >= 0` và `0 <= discountPercent <= 100`.
2. **Hậu điều kiện** (*postcondition*): kết quả bằng `priceCents - floor(priceCents × discountPercent / 100)`.
3. **Chính sách đầu vào không hợp lệ**: từ chối rõ ràng, không âm thầm tính tiếp.

### 2.1. Phiên bản biên dịch thành công nhưng không bảo đảm đúng

```java
final class Pricing {
    static int finalPriceCents(int priceCents, int discountPercent) {
        return priceCents - (priceCents * discountPercent / 100);
    }
}
```

Mọi toán hạng đều có kiểu `int`; chương trình hoàn toàn hợp lệ về cú pháp và kiểu. Với `priceCents = 1_000`, `discountPercent = 20`, kết quả là `800` như mong muốn.

Nhưng có ít nhất hai vấn đề:

- **Không kiểm tra miền đầu vào:** tỷ lệ giảm âm, vượt 100% hoặc giá âm vẫn được tính.
- **Tràn số nguyên trước phép chia:** phép nhân `priceCents * discountPercent` chạy bằng kiểu `int`. Java dùng phép toán `int` theo quy tắc tràn modulo 2³²; lỗi tràn số học kiểu này **không tự động ném ngoại lệ**. Với giá lớn và tỷ lệ giảm hợp lệ, trung gian có thể tràn và khiến kết quả sai.

Chẳng hạn `priceCents = 2_000_000_000`, `discountPercent = 20`. Trong toán học, phần giảm phải là `400_000_000` và giá cuối là `1_600_000_000`. Nhưng tích toán học `40_000_000_000` vượt xa `Integer.MAX_VALUE`; biểu thức `int` không còn biểu diễn đúng giá trị đó.

Đây là lỗi đặc biệt dễ bỏ qua: **dữ liệu nhỏ cho kết quả đúng, dữ liệu lớn cho kết quả sai mà không nhất thiết gây crash**.

### 2.2. Phiên bản tuân thủ hợp đồng đã nêu

```java
final class Pricing {
    static int finalPriceCents(int priceCents, int discountPercent) {
        if (priceCents < 0) {
            throw new IllegalArgumentException("priceCents must be >= 0");
        }
        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException(
                "discountPercent must be between 0 and 100"
            );
        }

        // Cast trước phép nhân để phép nhân được thực hiện bằng long.
        long discountCents =
                ((long) priceCents * discountPercent) / 100;

        return priceCents - (int) discountCents;
    }
}
```

Với tiền điều kiện đã kiểm tra, tích của `int` không âm và tỷ lệ tối đa 100 không vượt miền `long`. Do phép chia lấy phần nguyên và tỷ lệ nằm trong 0–100, `0 <= discountCents <= priceCents`; phép ép `discountCents` về `int` và phép trừ cuối đều an toàn theo hợp đồng này.

Điều cần chú ý:

- `(long) priceCents * discountPercent` **khác** `(long) (priceCents * discountPercent)`. Ở biểu thức thứ hai, phép nhân `int` đã có thể tràn trước khi ép kiểu.
- Chọn làm tròn xuống là một **quy tắc nghiệp vụ được nói rõ trong đặc tả**. Nếu ứng dụng yêu cầu làm tròn tới cent gần nhất, công thức phải thay đổi.
- Nếu giá trị đầu vào có thể lớn hơn `int` hoặc có thêm thuế/chiết khấu kết hợp, kiểu dữ liệu và phép tính cần được thiết kế lại theo yêu cầu thực tế.

Phần sửa chỉ được gọi là “đúng” **trong phạm vi đặc tả của ví dụ**. Không có một thuật toán tính tiền đúng cho mọi hệ thống bán hàng nếu chưa biết chính sách làm tròn, thuế, đồng tiền và các ràng buộc khác.

## 3. Đặc tả là cầu nối giữa mã và hành vi mong đợi

Trình biên dịch hiểu ngữ pháp và kiểu Java; nó **không biết** “giảm 20%” có được áp dụng trước thuế hay không. Để kiểm tra yêu cầu, ta cần chuyển câu chữ thành các mệnh đề quan sát/đo được.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ với `finalPriceCents` |
| --- | --- | --- |
| **Tiền điều kiện** | Đầu vào nào được chấp nhận? | Giá không âm, tỷ lệ trong [0, 100] |
| **Hậu điều kiện** | Nếu thực thi thành công thì kết quả phải thỏa gì? | Giá cuối = giá gốc − phần giảm đã làm tròn xuống |
| **Bất biến** (*invariant*) | Điều gì cần luôn đúng tại những điểm xác định? | Trên đường trả về hợp lệ, `0 <= result <= priceCents` |
| **Hành vi lỗi** | Đầu vào không hợp lệ dẫn đến gì? | Ném `IllegalArgumentException` |
| **Đơn vị và miền giá trị** | Giá trị đang đo bằng gì, có thể lớn đến đâu? | Cent, kiểu `int`, tỷ lệ % nguyên |
| **Quy tắc làm tròn** | Phần lẻ được xử lý thế nào? | Chia nguyên lấy phần nguyên xuống (với số không âm) |

Một đặc tả **mơ hồ** có thể khiến hai cách triển khai đều có vẻ hợp lý. Ví dụ “làm tròn tiền giảm” có thể hiểu là làm tròn xuống, làm tròn gần nhất, hay làm tròn theo quy định từng loại tiền. Reviewer và kiểm thử phải xác nhận chính sách trước khi tuyên bố chương trình đúng.

### 3.1. “Đúng theo đặc tả” khác “đúng trên mọi đầu vào”

Một phương thức có thể chỉ được yêu cầu xử lý đầu vào thỏa tiền điều kiện. Khi đó cần phân biệt:

- **Hành vi với đầu vào hợp lệ:** phải đáp ứng hậu điều kiện đã công bố.
- **Hành vi với đầu vào không hợp lệ:** phải theo hợp đồng lỗi, hoặc không được cam kết nếu API quy định rõ như vậy.

Trong ví dụ này, chúng ta **cố ý** chọn hợp đồng từ chối đầu vào không hợp lệ. Đó là một quyết định thiết kế có thể kiểm thử. Không nên ngầm giả định rằng mọi API Java phải ném cùng một loại ngoại lệ.

### 3.2. Đúng một phép tính không có nghĩa toàn hệ thống đúng

Một phép tính có thể chính xác nhưng hệ thống vẫn sai do:

- Gọi phương thức vào sai thời điểm hoặc hai lần.
- Chuyển tiền tệ/đơn vị không nhất quán.
- Kiểm tra quyền truy cập sai; người dùng nhìn thấy dữ liệu không được phép.
- Giao dịch không đồng bộ gây cập nhật mất dữ liệu.
- Bỏ qua điều kiện nghiệp vụ ở thành phần khác.

Vì vậy, bài toán về tính đúng đắn còn có **phạm vi**: một biểu thức, phương thức, lớp, luồng nghiệp vụ hay toàn hệ thống.

## 4. Phân tích tĩnh giúp phát hiện điều gì?

Phân tích tĩnh đọc mã nguồn hoặc bytecode mà không cần chạy mỗi đầu vào cụ thể. Các công cụ Java có thể kết hợp cây cú pháp (AST), đồ thị luồng điều khiển (CFG), luồng dữ liệu và diễn giải trừu tượng để tìm những nguy cơ vượt ngoài bộ kiểm tra kiểu của `javac`.

### 4.1. Phân tích luồng điều khiển: đường đi nào có thể tới lỗi?

Với mã kiểm tra giá sau giảm giá:

```java
if (discountPercent < 0 || discountPercent > 100) {
    throw new IllegalArgumentException();
}
long discount = ((long) priceCents * discountPercent) / 100;
```

CFG có hai nhánh chính: đầu vào sai miền đi tới `throw`, đầu vào vượt qua guard đi tới phép tính. Trên đường đi bình thường sau guard, ta suy ra `0 <= discountPercent <= 100`.

Nếu guard chỉ là `discountPercent < 0`, các tỷ lệ lớn hơn 100 vẫn có đường tới phép tính. Công cụ có thể chứng minh một thuộc tính về **miền giá trị** nếu mô hình đủ chính xác; nhưng nó chỉ biết “tối đa 100%” là yêu cầu khi ràng buộc này được viết trong mã, annotation hoặc đặc tả phân tích.

### 4.2. Phân tích luồng dữ liệu: giá trị và trạng thái đến từ đâu?

Giả sử có mã:

```java
int percentage = request.discountPercent();
int result = Pricing.finalPriceCents(price, percentage);
```

Công cụ cần theo dõi giá trị `percentage` từ nguồn request qua lời gọi để biết liệu một phép kiểm tra đã xảy ra hay chưa. Quy tắc bảo mật có thể theo dấu dữ liệu **không tin cậy** từ tham số HTTP đến những điểm nhạy cảm như truy vấn SQL hoặc lệnh hệ thống.

Tuy nhiên, việc dữ liệu đến từ request **không tự động** làm mọi phép tính sai. Bộ phân tích phải biết thuộc tính cụ thể cần chứng minh. Với phép tính giá, ta quan tâm **miền tỷ lệ, tràn số và quy tắc làm tròn**. Với SQL, ta quan tâm dữ liệu không tin cậy có thể thay đổi **cấu trúc câu lệnh SQL** hay không.

### 4.3. Diễn giải trừu tượng: kiểm tra nhiều giá trị cùng lúc

Thay vì thử tất cả giá trị `int`, bộ phân tích có thể đại diện tập giá trị bằng một khoảng:

| Điểm phân tích | Khoảng trừu tượng cho `discountPercent` | Nhận xét |
| --- | --- | --- |
| Đầu hàm | [−2³¹, 2³¹−1] | Chưa biết gì ngoài kiểu `int` |
| Sau khi guard hợp lệ được vượt qua | [0, 100] | Không còn tỷ lệ âm hoặc >100 trên đường bình thường |
| Tại phép nhân kiểu `long` | Tích nằm trong miền `long` theo tiền điều kiện của giá | Có thể loại trừ tràn `long` nếu theo dõi cả `priceCents >= 0` |
| Tại kết quả | [0, `priceCents`] | Cần suy luận quan hệ giữa giá, tỷ lệ, phần giảm và kết quả |

Không phải công cụ nào cũng suy ra được quan hệ cuối; phân tích khoảng đơn giản thường mất thông tin quan hệ giữa các biến. Công cụ có miền trừu tượng mạnh hơn hoặc có hợp đồng rõ ràng có thể làm tốt hơn, nhưng chi phí phân tích cũng cao hơn.

### 4.4. Công cụ phát hiện lỗi khác công cụ chứng minh thuộc tính

- **Bug-pattern analysis:** cảnh báo phép nhân số nguyên có khả năng tràn, dereference `null` hoặc dùng API đáng ngờ. Cảnh báo là điểm bắt đầu điều tra.
- **Property checking:** cố chứng minh thuộc tính như “không tràn trong miền đầu vào hợp lệ”, “mọi đường tới phép chia có mẫu số khác 0”. Kết quả phải đi kèm phạm vi và giả thiết.
- **Compiler analysis:** dùng luồng dữ liệu phục vụ kiểm tra ngôn ngữ, truyền hằng hoặc tối ưu. Compiler không tự biết công thức giảm giá của doanh nghiệp.

Không nên kết luận một chương trình đúng chỉ vì không có cảnh báo. Phân tích tĩnh có thể có **false positive** khi cảnh báo một đường đi không khả thi và **false negative** khi bỏ sót lỗi do giới hạn quy tắc, mô hình thư viện hoặc độ sâu phân tích.

## 5. Những ví dụ dễ nhầm giữa “hợp lệ” và “đúng”

### 5.1. So sánh `String` bằng `==`

```java
static boolean hasAdminRole(String role) {
    return role == "ADMIN";
}
```

Cú pháp và kiểu đều hợp lệ. Nhưng `==` so sánh **tham chiếu**, không so sánh nội dung. Nếu yêu cầu là kiểm tra chuỗi có nội dung `ADMIN`, cách viết phù hợp hơn là:

```java
return "ADMIN".equals(role);
```

Một số trường hợp `==` trả về `true` vì cơ chế intern chuỗi; test chỉ dùng literal có thể che lỗi. Trái lại, nếu yêu cầu thực sự là so sánh danh tính đối tượng, `==` có thể là lựa chọn đúng. Ý định nghiệp vụ quyết định cách đánh giá.

### 5.2. Dùng phép chia nguyên nhưng muốn kết quả thập phân

```java
static double completionRate(int completed, int total) {
    return completed / total;
}
```

Phép chia diễn ra giữa hai `int` **trước khi** kết quả được chuyển thành `double`. Với 1/2, kết quả là `0.0`, không phải `0.5`. Nếu yêu cầu tỷ lệ thực và `total > 0`:

```java
static double completionRate(int completed, int total) {
    if (total <= 0) {
        throw new IllegalArgumentException("total must be positive");
    }
    return (double) completed / total;
}
```

Thêm kiểm tra `total > 0` là thiết kế hợp đồng; ép kiểu trước phép chia xử lý lỗi ngữ nghĩa số học. Nếu miền nghiệp vụ còn yêu cầu `0 <= completed <= total` thì cũng cần kiểm tra điều đó.

### 5.3. Nhầm toán tử điều kiện

```java
static boolean eligible(int age, boolean hasConsent) {
    return age >= 18 || hasConsent;
}
```

Đây là một biểu thức boolean đúng kiểu và có hành vi xác định. Nhưng nếu quy tắc nghiệp vụ là “từ đủ 18 tuổi **và** có đồng ý”, toán tử phải là `&&`. Compiler không biết nên dùng “và” hay “hoặc” vì cả hai đều hợp lệ trong Java.

### 5.4. Đếm đúng dòng code nhưng sai về bảo mật

```java
String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";
```

Mã có thể biên dịch và trả về kết quả đúng với đầu vào bình thường, nhưng việc ghép giá trị không tin cậy vào SQL có thể mở ra SQL injection. Nếu dùng JDBC, cần tham số hóa:

```java
String sql = "SELECT id FROM accounts WHERE owner = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, owner);
    try (ResultSet rs = ps.executeQuery()) {
        // Xử lý kết quả...
    }
}
```

Kiểu `String` không tự mang ý nghĩa “an toàn để ghép SQL”. Phân tích taint có thể cảnh báo đường từ nguồn dữ liệu không tin cậy tới SQL sink, nhưng vẫn cần hiểu API và ngữ cảnh trước khi kết luận.

## 6. Kiểm thử biến đặc tả thành bằng chứng về hành vi

Bộ kiểm thử không tự nghĩ ra “kết quả đúng”. Nó cần **test oracle**: một giá trị hoặc điều kiện mong đợi suy ra từ đặc tả.

Với phương thức `Pricing.finalPriceCents` đã sửa, bộ test JUnit 5 có thể bao gồm:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void appliesTwentyPercentDiscount() {
        assertEquals(800, Pricing.finalPriceCents(1_000, 20));
    }

    @Test
    void worksForLargeValidPrice() {
        assertEquals(
            1_600_000_000,
            Pricing.finalPriceCents(2_000_000_000, 20)
        );
    }

    @Test
    void handlesBoundaryPercentages() {
        assertEquals(999, Pricing.finalPriceCents(999, 0));
        assertEquals(0, Pricing.finalPriceCents(999, 100));
    }

    @Test
    void followsRoundingPolicy() {
        // floor(101 * 1 / 100) = 1 cent discount.
        assertEquals(100, Pricing.finalPriceCents(101, 1));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(1_000, -1));
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(1_000, 101));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
            () -> Pricing.finalPriceCents(-1, 10));
    }
}
```

Các test này đưa ra bằng chứng **trên các đầu vào đã chạy**; không phải chứng minh tự động cho mọi giá trị `int`. Để tăng khả năng tìm lỗi, nên bổ sung kiểm thử theo biên, dữ liệu lớn, property-based testing hoặc mô hình hóa thuộc tính.

Ví dụ, với mọi `priceCents >= 0` và `0 <= discountPercent <= 100`, ta mong đợi:

```text
0 <= finalPriceCents(priceCents, discountPercent) <= priceCents
finalPriceCents(priceCents, 0) == priceCents
finalPriceCents(priceCents, 100) == 0
```

Đó là **thuộc tính có thể kiểm tra**. Tuy nhiên, các bất biến này **chưa đủ** để xác nhận công thức giảm giá chính xác: một triển khai luôn trả 0 cho mọi tỷ lệ vẫn thỏa điều kiện khoảng nhưng sai ở nhiều tình huống. Cần kiểm tra cả **công thức hoặc oracle độc lập**, không chỉ vài bất biến dễ thỏa.

## 7. Bốn nguồn bằng chứng nên bổ trợ nhau

| Nguồn | Có thể bảo đảm/đề xuất điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Trình biên dịch Java** | Mã thỏa những ràng buộc cú pháp, kiểu và compile-time được Java quy định | Kết quả nghiệp vụ đúng; không tràn `int`; không có mọi lỗi runtime |
| **Công cụ phân tích tĩnh** (PMD, SpotBugs, SonarJava, checker chuyên biệt…) | Phát hiện bug pattern, suy luận luồng dữ liệu/đường đi và kiểm tra một số thuộc tính | Không có lỗi ngoài phạm vi quy tắc; mọi cảnh báo đều chắc chắn xảy ra; toàn bộ yêu cầu đã được đáp ứng |
| **Kiểm thử** (JUnit, integration, end-to-end…) | Hành vi thực tế khớp oracle ở những kịch bản được chạy | Mọi dữ liệu, mọi đường đi và mọi môi trường đều đúng |
| **Code review + đặc tả** | Ý định của thay đổi có phù hợp yêu cầu, kiến trúc, bảo mật và ngữ cảnh không | Reviewer sẽ nhìn thấy mọi mẫu lỗi lặp lại hoặc mọi nhánh hiếm |

Cần phân biệt các trạng thái khi đọc cảnh báo:

- **True positive:** tồn tại vấn đề thực sự theo quy tắc/thuộc tính được kiểm tra.
- **False positive:** công cụ báo vấn đề nhưng đường đi hay trạng thái được nêu không khả thi trong điều kiện hợp lệ.
- **False negative:** vấn đề thực tồn tại nhưng công cụ không phát hiện.
- **Chưa đủ thông tin:** chưa thể xác nhận cảnh báo; cần xem thêm tiền điều kiện, annotation, đường dữ liệu hoặc môi trường chạy.

Một cảnh báo có thể là false positive đối với mô hình cũ nhưng trở thành lỗi thật khi điều kiện gọi API thay đổi. Khi suppress, phải ghi căn cứ và giới hạn phạm vi. Việc “test xanh” không đủ để đánh dấu cảnh báo là giả.

## 8. Quy trình áp dụng trong dự án Java

### Bước 1 — Làm rõ yêu cầu trước khi viết hoặc sửa mã

Viết ra: đầu vào hợp lệ, đầu ra mong đợi, trường hợp biên, chính sách lỗi và giả thiết về môi trường. Với những giá trị nhạy cảm như tiền và thời gian, ghi rõ **đơn vị** và **quy tắc làm tròn**.

### Bước 2 — Để compiler bắt các lỗi thuộc thẩm quyền của ngôn ngữ

Cho IDE hoặc `javac` kiểm tra cú pháp, kiểu, tính gán trước, tham chiếu tên và quyền truy cập. Không nên cố viết unit test để chứng minh một đoạn Java sai kiểu bị từ chối; compiler đã đảm nhận việc đó.

### Bước 3 — Bổ sung phân tích tĩnh cho rủi ro vượt ngoài kiểm tra kiểu

Chọn quy tắc phù hợp: nullness, arithmetic bugs, resource handling, security dataflow, API misuse. Phân tích mã nguồn có thể hoạt động trước khi biên dịch tùy công cụ; bộ đọc bytecode cần file `.class` đã được tạo. Gắn báo cáo với rule ID, vị trí và thông tin giải thích đường đi nếu có.

### Bước 4 — Xây dựng test từ đặc tả, đặc biệt ca biên

Thử đầu vào bình thường, cực trị, đầu vào không hợp lệ, các nhánh điều kiện và tương tác hệ thống. Với phép tính giá, một ca nhỏ như 1.000 cent không thay thế ca 2 tỷ cent; với truy vấn SQL, dữ liệu bình thường không thay thế kiểm thử về ranh giới tin cậy.

### Bước 5 — Tích hợp build/CI và review

Với Maven, lệnh thông dụng là:

```bash
mvn -B clean verify
```

Lệnh trên chạy các bước trong lifecycle và những plugin đã được cấu hình/ràng buộc. Nó **không tự động bật toàn bộ công cụ phân tích tĩnh**. Cần cấu hình goal, ngưỡng chất lượng và điều kiện thất bại trong `pom.xml` hoặc tương đương với Gradle. Trên pull request, reviewer xem cả diff, cảnh báo mới, kết quả test và căn cứ nghiệp vụ.

### Bước 6 — Kiểm tra kết quả sau sửa

Một thay đổi chỉ nên được coi là đã xử lý khi:

1. Hiểu rõ **yêu cầu** và nguyên nhân lỗi.
2. Có sửa đổi đúng nguyên nhân, không chỉ tắt cảnh báo.
3. Có kiểm thử hồi quy hoặc bằng chứng phù hợp với loại lỗi.
4. Phân tích lại không còn phát hiện liên quan, hoặc ngoại lệ có lý do được ghi nhận.
5. Reviewer xác nhận hành vi mong đợi và các tác động phụ quan trọng.

## 9. Bài tập tự kiểm tra

### Bài 1 — Phân biệt lỗi cú pháp, lỗi kiểu và lỗi hành vi

Xét ba đoạn mã:

```java
// A
int count = 3

// B
int count = "3";

// C
int count = 3;
int average = 10 / (count - 3);
```

**Câu hỏi:** đoạn nào sai cú pháp, đoạn nào sai kiểu, đoạn nào có nguy cơ lỗi khi chạy?

**Đáp án gợi ý:** A thiếu `;` nên sai cú pháp. B sai kiểu `String` → `int`. C hợp lệ về cú pháp/kiểu nhưng phép chia có mẫu số 0 khi chạy, dẫn tới `ArithmeticException`.

### Bài 2 — Đúng trong test chưa chắc đúng theo yêu cầu

Một hàm tính giảm giá đã vượt qua test `finalPriceCents(1_000, 20) == 800`, nhưng chưa chạy ca giá lớn, tỷ lệ âm và tỷ lệ 100%.

**Câu hỏi:** có thể kết luận hàm đáp ứng đặc tả không? Cần bổ sung bằng chứng nào?

**Đáp án gợi ý:** chưa thể kết luận. Cần kiểm thử biên, đầu vào không hợp lệ, xác nhận chính sách làm tròn và phân tích tràn số; có thể bổ sung property-based testing với oracle độc lập.

### Bài 3 — Thuộc tính nào công cụ có thể chứng minh?

```java
static int half(int value) {
    if (value < 0) {
        throw new IllegalArgumentException();
    }
    return value / 2;
}
```

**Câu hỏi:** bộ phân tích tĩnh có thể suy ra thuộc tính gì trên đường trả về? Nó có thể khẳng định đây là công thức đúng nghiệp vụ không?

**Đáp án gợi ý:** khi tới phép chia, `value >= 0`; mẫu số hằng 2 khác 0, nên không có nguy cơ chia cho 0. Nhưng nếu yêu cầu thực tế là làm tròn lên thay vì xuống, cách chia nguyên đang dùng có thể sai. Bộ phân tích chỉ phát biểu được điều có mô hình hoặc đặc tả tương ứng.

### Bài 4 — Cảnh báo và hợp đồng

Công cụ cảnh báo dereference `null` trong một hàm. Nhóm lập trình nói “hàm chỉ nhận đối tượng khác `null`”, nhưng hợp đồng API không có annotation và không kiểm tra đầu vào ở ranh giới.

**Câu hỏi:** đây chắc chắn là false positive chưa? Có những hướng giải quyết nào?

**Đáp án gợi ý:** chưa. Cần chứng minh tiền điều kiện được bảo đảm ở mọi nơi gọi liên quan, bổ sung annotation/hợp đồng phù hợp nếu hệ thống hỗ trợ, hoặc thêm kiểm tra tại ranh giới API. Chỉ suppress khi có căn cứ chắc chắn và ghi lý do rõ ràng.

## 10. Ghi nhớ

- **Cú pháp đúng** nghĩa là mã tuân theo ngữ pháp Java; **kiểu đúng** nghĩa là mã thỏa các quy tắc compile-time tương ứng.
- **Hành vi runtime** trả lời chương trình thực sự làm gì; **đúng theo yêu cầu** trả lời điều đó có phải thứ hệ thống cần không.
- Một chương trình **biên dịch được** vẫn có thể tính sai do tràn số, làm tròn, nhầm toán tử, dùng `==` cho chuỗi, bỏ sót guard hoặc lỗi bảo mật.
- Không thể đánh giá đúng sai nghiệp vụ khi thiếu **đặc tả đầu vào, đầu ra, điều kiện biên và hành vi lỗi**.
- **Phân tích tĩnh** giúp phát hiện những vấn đề mà trình biên dịch không bắt buộc từ chối; **kiểm thử** xác nhận các hành vi đã chạy; **review** gắn bằng chứng kỹ thuật với ý định nghiệp vụ.
- Kết luận có giá trị phải nêu rõ **thuộc tính, phạm vi và giả thiết**. “Không có cảnh báo” hoặc “test xanh” không phải chứng chỉ rằng hệ thống đã đáp ứng mọi yêu cầu.

Thực hành hiệu quả là đi từ **đặc tả → mã hợp lệ → phân tích nguy cơ → kiểm thử hành vi → review ngữ cảnh → kiểm tra lại trên CI**. Quy trình này giúp phân biệt một đoạn mã chỉ *được ngôn ngữ chấp nhận* với một đoạn mã *thực sự thực hiện đúng công việc được giao*.
