# Phân biệt lỗi tính đúng, mùi mã, vi phạm quy ước và phép đo thiết kế

Một báo cáo phân tích tĩnh Java có thể chứa những phát hiện rất khác nhau: **“có thể ném `NullPointerException`”**, **“phương thức quá dài”**, **“tên biến không theo camelCase”**, hoặc **“độ phức tạp chu trình là 18”**. Tất cả đều đáng quan tâm, nhưng không thể xem chúng là cùng một loại **lỗi** hay áp cùng mức ưu tiên sửa.

Bài học nằm trong chương **Luật và mẫu lỗi** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu của module là hiểu phân tích tĩnh mã nguồn/bytecode, luồng điều khiển và dữ liệu, các quy tắc phát hiện lỗi và rủi ro bảo mật, đồng thời học cách đọc cảnh báo, nhận diện false positive và đưa công cụ Java vào IDE, build, CI. Để sử dụng kết quả đúng, trước tiên phải phân biệt bốn nhóm:

1. **Lỗi tính đúng** (*correctness defect / bug*): hành vi có thể vi phạm đặc tả hoặc hợp đồng.
2. **Mùi mã** (*code smell*): dấu hiệu cấu trúc khiến mã khó hiểu, khó thay đổi hoặc dễ phát sinh lỗi về sau; chưa nhất thiết là một lỗi đang xảy ra.
3. **Vi phạm quy ước** (*convention/style violation*): mã không tuân theo chuẩn đặt tên, bố cục hoặc thực hành mà nhóm đã chọn; có thể không đổi hành vi.
4. **Phép đo thiết kế** (*design metric*): con số mô tả một khía cạnh của mã, dùng để quan sát và đặt ngưỡng xem xét, **không tự nó là một lỗi**.

Sau bài này, bạn có thể phân loại cảnh báo theo ý nghĩa thay vì theo màu sắc trên dashboard; giải thích mối liên hệ giữa **rule**, **metric**, **warning** và **bằng chứng**; đọc ví dụ Java; đánh giá độ tin cậy, tác động và ngưỡng cảnh báo; và xây chính sách IDE/build/CI không biến mọi phát hiện thành một “bug” giả.

## 1. Bốn nhóm: cùng là tín hiệu nhưng khác câu hỏi

| Nhóm | Câu hỏi cốt lõi | Ví dụ Java | Bằng chứng cần để kết luận | Phản ứng thường phù hợp |
| --- | --- | --- | --- | --- |
| **Lỗi tính đúng** | Chương trình có hành vi trái hợp đồng hoặc thuộc tính an toàn không? | Dereference một receiver có thể null; truy cập mảng sai chỉ số; dùng API bảo mật sai | Đường đi, ngữ nghĩa Java, precondition, input tái hiện hoặc chứng minh | Điều tra và sửa theo ảnh hưởng thực |
| **Mùi mã** | Cấu trúc có khiến mã khó bảo trì hoặc khó suy luận không? | Long Method, Duplicate Code, God Class, nhiều nhánh lồng nhau | Ngữ cảnh thiết kế, trách nhiệm, độ thay đổi và độ khó kiểm thử | Lên kế hoạch refactor, ưu tiên nơi đang thay đổi |
| **Vi phạm quy ước** | Mã có theo chuẩn đã thống nhất không? | Tên biến `user_name` thay vì `userName` theo quy định nhóm | Quy tắc style và phạm vi áp dụng rõ ràng | Formatter, linter hoặc sửa cùng lần chỉnh mã |
| **Phép đo thiết kế** | Mã có giá trị định lượng nào? Có vượt mức cần xem xét không? | Cyclomatic complexity = 12, method length = 110 dòng | Công thức, phạm vi tính, phiên bản công cụ, ngưỡng và xu hướng | Quan sát, so sánh, chọn điểm review/refactor |

Bốn nhóm **không hoàn toàn tách biệt**. Một phương thức quá phức tạp có thể chứa lỗi logic thật; vi phạm quy ước về xử lý exception có thể ảnh hưởng độ an toàn; một ngưỡng metric có thể tạo cảnh báo mùi mã. Tuy nhiên, **nguồn gốc bằng chứng** và **ý nghĩa kết luận** vẫn phải được tách rõ.

### Từ một phát hiện đến một kết luận có căn cứ

```text
Rule hoặc phép đo phát hiện dấu hiệu
              │
              ▼
        Cảnh báo / số liệu
              │
              ▼
Đọc ngữ nghĩa, đường đi, hợp đồng, ngữ cảnh
              │
              ├── Lỗi tính đúng được xác nhận
              ├── Nguy cơ cần kiểm tra thêm
              ├── Mùi mã / nợ thiết kế đáng xử lý
              ├── Vi phạm quy ước
              └── Phép đo theo dõi, chưa cần hành động
```

Không nên tự động chuyển mọi `finding` thành `defect`. **Một cảnh báo là kết quả của một quy tắc đã chạy**, không phải một lần thực thi chương trình đã chứng minh lỗi xảy ra.

## 2. Lỗi tính đúng: phải có hành vi hoặc hợp đồng bị vi phạm

**Correctness defect** là sai lệch giữa hành vi thực tế hoặc hành vi có thể xảy ra với **đặc tả/hợp đồng** được chấp nhận. Đặc tả có thể là: “không trả null”, “không trừ quá số dư”, “mọi request được phân quyền”, hoặc “đầu vào hợp lệ không gây exception”.

Xét ví dụ:

```java
static int lengthOf(String input) {
    return input.length();
}
```

Nếu hợp đồng cho phép caller truyền `null` nhưng yêu cầu phương thức trả `0` khi input không có giá trị, thì `lengthOf(null)` ném `NullPointerException` và **vi phạm hợp đồng**. Có thể sửa:

```java
static int lengthOf(String input) {
    return input == null ? 0 : input.length();
}
```

Nhưng nếu hợp đồng của API là “`input` bắt buộc khác null”, câu hỏi đổi khác: **caller truyền null vi phạm precondition**, và phương thức có thể chủ động kiểm tra bằng `Objects.requireNonNull(input)`. Cần xác định **ai chịu trách nhiệm kiểm tra** trước khi gắn nhãn một lỗi.

### Bug pattern khác với bug đã được xác nhận

Một công cụ có thể nhận ra mẫu:

```text
MethodInvocation:
  receiver type = String
  receiver nullness = MAYBE_NULL
```

Và báo “possible null dereference”. Trong phân tích trừu tượng, `MAYBE_NULL` có thể xuất hiện do hai nhánh bị hợp lại, caller chưa được mô hình hóa, hoặc một library summary quá rộng. Vì vậy:

- **Finding / candidate:** công cụ chưa loại trừ được đường lỗi.
- **Reproduced behavior:** chạy trên bản build xác định với input cụ thể và quan sát NPE.
- **Confirmed defect:** hành vi được xác minh **và** trái với yêu cầu/thuộc tính an toàn.
- **False positive:** có bằng chứng rằng cảnh báo không ứng với lỗi thực trong phạm vi đã xác định.

Đây không phải lý do để bỏ qua cảnh báo chưa tái hiện. Nó là lý do **phân biệt độ tin cậy của kết quả** với mức độ nghiêm trọng có thể có.

### Ví dụ lỗi logic không phải lỗi cú pháp

```java
static boolean canWithdraw(int balance, int amount) {
    return amount >= 0 && amount >= balance; // Sai nếu muốn amount <= balance
}
```

Đoạn mã biên dịch, nhưng nếu hợp đồng là “chỉ cho rút số tiền không âm và không vượt số dư không âm”, phép so sánh `amount >= balance` đã bị đảo chiều.

Với `balance = 100` và `amount = 20`, kết quả là `false` dù lẽ ra phải cho phép. Với `balance = 100` và `amount = 150`, kết quả là `true` dù phải từ chối.

Sửa theo ý định:

```java
static boolean canWithdraw(int balance, int amount) {
    return balance >= 0 && amount >= 0 && amount <= balance;
}
```

**Phát hiện lỗi này đòi hỏi biết hợp đồng**; không phải mọi biểu thức `>=` là đáng ngờ. Phân tích tĩnh có thể phát hiện một số pattern điều kiện bất thường nhưng không thể tự suy ra mọi quy tắc nghiệp vụ.

## 3. Mùi mã: vấn đề chủ yếu nằm ở khả năng thay đổi và hiểu mã

**Code smell** là dấu hiệu mã có thể có vấn đề về cấu trúc, phân chia trách nhiệm hoặc tính dễ kiểm thử. Nó là **giả thuyết cần xem xét**, không phải bằng chứng một input sẽ tạo kết quả sai.

Các ví dụ phổ biến:

- **Long Method:** một phương thức xử lý quá nhiều bước, khó nhìn thấy toàn bộ luồng.
- **Large Class / God Class:** một lớp ôm nhiều trách nhiệm, phụ thuộc nhiều phần hệ thống.
- **Duplicate Code:** cùng logic được chép ở nhiều nơi, sửa một bản dễ quên bản khác.
- **Long Parameter List:** khó nhớ thứ tự/thời điểm các tham số liên quan.
- **Feature Envy:** một phương thức phụ thuộc quá nhiều vào dữ liệu/hành vi của đối tượng khác.
- **Deep Nesting:** nhiều nhánh lồng nhau khiến khó theo dõi điều kiện.
- **Primitive Obsession:** dùng primitive/string khắp nơi cho một khái niệm nghiệp vụ cần ràng buộc riêng.

### Ví dụ: phương thức ôm nhiều trách nhiệm

```java
static void handleOrder(
        Order order,
        Repository repository,
        MailSender mailSender,
        AuditWriter auditWriter) {

    if (order == null || order.items().isEmpty()) {
        throw new IllegalArgumentException("order invalid");
    }

    repository.save(order);
    mailSender.sendConfirmation(order.customerEmail());
    auditWriter.record("Order created: " + order.id());
}
```

Ở đây `Order`, `Repository`, `MailSender` và `AuditWriter` là các kiểu giả định của ứng dụng. Phương thức thể hiện ba trách nhiệm: **lưu dữ liệu**, **gửi thông báo**, **ghi audit**. Tùy kiến trúc, điều này có thể là một **application service điều phối hợp lý**, hoặc là dấu hiệu một lớp đang ôm quá nhiều vai trò. Không thể kết luận `handleOrder` là bug chỉ vì có ba lời gọi.

Một lựa chọn refactor có thể tách các lớp thành phần theo ranh giới nghiệp vụ:

```java
final class OrderService {
    private final OrderRepository orders;
    private final OrderNotifier notifier;
    private final AuditService audit;

    void create(Order order) {
        validate(order);
        orders.save(order);
        notifier.confirm(order);
        audit.recordCreation(order.id());
    }

    private void validate(Order order) {
        if (order == null || order.items().isEmpty()) {
            throw new IllegalArgumentException("order invalid");
        }
    }
}
```

Các kiểu trong ví dụ mang tính minh họa. Việc tách thành nhiều phương thức **không tự sửa** tính nhất quán giữa lưu DB, gửi mail và ghi audit. Nếu yêu cầu là “lưu thành công nhưng mail thất bại vẫn phải phục hồi”, cần giải quyết thêm transaction, outbox/idempotency hoặc retry theo hợp đồng thực. **Refactor cấu trúc và sửa lỗi chức năng là hai hoạt động khác nhau.**

### Mùi mã không được đo chỉ bằng độ dài

Một phương thức 100 dòng chỉ chuyển đổi bảng dữ liệu tuyến tính có thể dễ đọc hơn phương thức 20 dòng chứa nhiều nested ternary và side effect. “Long Method” là dấu hiệu có ích, nhưng **ngưỡng dòng không thay được phán đoán về tính dễ hiểu**.

Một số smell phản ánh **rủi ro thay đổi trong tương lai** hơn là sai lệch hiện tại. Khi lên kế hoạch sửa, có thể ưu tiên những vùng **thường xuyên thay đổi, có lỗi lặp lại và khó kiểm thử**, thay vì bắt mọi phương thức vượt một ngưỡng được sửa ngay.

## 4. Vi phạm quy ước: không nhất thiết đổi hành vi runtime

**Coding convention / style rule** đề cập đến định dạng hoặc quy tắc thống nhất trong nhóm: đặt tên, ngoặc, thứ tự import, khoảng trắng, chiều dài dòng, bố cục class, JavaDoc bắt buộc...

```java
final class order_processor {
    private int MAX_ITEMS = 100;

    int Calc_Total(int first_item,int second_item){
        return first_item + second_item;
    }
}
```

Đoạn code vẫn hợp lệ về mặt cú pháp Java (bỏ qua ngữ cảnh chương trình khác). Nó có thể vi phạm quy ước thường dùng:

- Tên lớp theo `UpperCamelCase`: `OrderProcessor`.
- Tên method và tham số theo `lowerCamelCase`: `calculateTotal`, `firstItem`, `secondItem`.
- Khoảng trắng hợp lý và brace formatting.
- Constant được khai báo `static final` nếu thực sự là hằng của lớp; việc đổi `MAX_ITEMS` thành `static final` **có thể đổi semantics** nếu trước đó field được phép sửa, nên không coi là chỉnh format đơn thuần.

Một bản chỉnh **chỉ về tên/bố cục** có thể là:

```java
final class OrderProcessor {
    private int maxItems = 100;

    int calculateTotal(int firstItem, int secondItem) {
        return firstItem + secondItem;
    }
}
```

Ví dụ vẫn chưa cam kết đây là refactor tương thích tuyệt đối: đổi tên public API, class được reflection hoặc framework tìm theo tên, field được serialize theo tên hay cấu hình ngoài mã có thể ảnh hưởng runtime/integration. Với dự án thực phải xem phạm vi API và cách công cụ rename xử lý references.

### Convention khác luật ngôn ngữ

- Thiếu `;` ở vị trí bắt buộc hoặc sai kiểu đến mức compiler từ chối là **lỗi biên dịch**, không phải chỉ “style”.
- Dùng dấu ngoặc theo cách khác nhưng vẫn cùng luồng điều khiển thường là **style choice**.
- Bắt buộc ghi `try-with-resources` có thể được đặt thành **best practice rule** với tác động tính đúng (resource leak), không đơn thuần là thẩm mỹ.
- Lệnh `if (authorized);` có thể xuất phát từ style thụt lề kém, nhưng thân `if` rỗng đã tạo **ngữ nghĩa điều khiển cụ thể**, có thể thành lỗi tính đúng.

Không nên tự động xếp một quy tắc vào “style” chỉ vì tên công cụ hoặc category mà nó được gắn. Hãy đọc **điều kiện phát hiện** và **hậu quả**.

## 5. Phép đo thiết kế: con số không phải phán quyết

**Design metrics** biến một thuộc tính của mã thành số liệu có thể quan sát theo thời gian. Chúng có thể phục vụ lựa chọn vùng cần review hoặc refactor, nhưng **không chứng minh mã sai**.

| Metric | Đo khái niệm gì? | Cách diễn giải phù hợp | Không được suy ra |
| --- | --- | --- | --- |
| **Lines of Code (LOC)** | Kích thước theo quy tắc đếm dòng | Phần mã lớn có thể cần chia nhỏ để quản lý | Nhiều dòng luôn xấu hoặc chứa bug |
| **Cyclomatic complexity** | Số đường độc lập tuyến tính trong CFG theo một định nghĩa | Nhiều điểm rẽ nhánh làm tăng công việc hiểu/test | M = 15 có nghĩa là có 15 bug |
| **Cognitive complexity** | Độ khó đọc luồng điều khiển theo heuristic của một công cụ | Nhiều lồng nhau và đổi ngữ cảnh gây khó hiểu | Mọi tool dùng cùng một công thức |
| **Coupling** | Mức phụ thuộc giữa lớp/module | Phụ thuộc rộng có thể làm thay đổi lan truyền | Lớp phụ thuộc nhiều là sai nghiệp vụ |
| **Cohesion** | Mức các thành phần một lớp cùng phục vụ trách nhiệm | Cohesion thấp có thể gợi ý tách lớp | Một con số LCOM quyết định thiết kế tốt/xấu |
| **Depth of Inheritance (DIT)** | Độ sâu một lớp trong hệ kế thừa | Kế thừa sâu có thể khó theo dõi hành vi | Kế thừa sâu luôn là bug |
| **Duplication ratio** | Mức đoạn mã được đánh giá là trùng lặp | Cơ hội tái sử dụng hoặc thống nhất logic | Mọi đoạn giống nhau phải trích hàm chung |
| **Fan-in / fan-out** | Lượng phụ thuộc đến/đi một thành phần theo mô hình | Xác định điểm trung tâm hoặc vùng lan truyền thay đổi | Giá trị lớn luôn cần chặn CI |

**Chú ý:** các tên metric có thể có nhiều **biến thể định nghĩa**. Ví dụ “LOC” có thể là dòng vật lý, dòng không trống, dòng không comment hoặc số câu lệnh; “coupling” có thể đếm class, package, dependency hoặc quan hệ gọi. Khi so sánh báo cáo, phải giữ **cùng công thức, phạm vi, cấu hình và phiên bản công cụ**.

## 6. Độ phức tạp chu trình (*cyclomatic complexity*) cụ thể là gì?

Với một đồ thị luồng điều khiển (*CFG*) thỏa giả định đếm chuẩn, độ phức tạp chu trình có thể được tính:

\[
M = E - N + 2P
\]

Trong đó:
- `E`: số cạnh CFG.
- `N`: số nút CFG.
- `P`: số thành phần kết nối của đồ thị theo quy ước đang dùng (với một CFG được mô hình thành một thành phần, `P = 1`).

Với một số CFG phương thức đơn giản và một cách đếm điều kiện nhất quán:

\[
M \approx 1 + \text{số điểm quyết định nhị phân}
\]

Dấu `≈` ở đây nhắc rằng **tool có quy tắc đếm khác nhau** cho `&&`, `||`, `switch`, `catch`, toán tử `?:`, pattern matching hoặc các cạnh exception.

### Ví dụ đếm thủ công

```java
static int calculateDiscountedPrice(
        int price, boolean member, boolean coupon) {

    if (price < 0) {          // Quyết định 1
        throw new IllegalArgumentException();
    }

    int discounted = price;
    if (member) {             // Quyết định 2
        discounted -= 10;
    }
    if (coupon) {             // Quyết định 3
        discounted -= 5;
    }
    return Math.max(discounted, 0);
}
```

Nếu cách đếm đơn giản tính **mỗi `if` là một quyết định nhị phân** và không đi vào implementation của `Math.max`, ta có:

\[
M = 1 + 3 = 4
\]

Giá trị `4` là **độ phức tạp theo mô hình đếm này**, không phải số input phải test chính xác hay một chứng minh không có lỗi. Để kiểm tra đường đi, vẫn cần xét giá trị `price`, điều kiện `member`/`coupon` và hành vi ở nhánh exception.

Một công cụ khác có thể tăng số đếm vì các phép boolean tổng hợp, exception edges hoặc quy tắc riêng. Đọc **định nghĩa của công cụ trước khi áp ngưỡng**.

### Metric không phải số testcase tối thiểu bảo đảm chất lượng

Cyclomatic complexity thường được dùng để suy nghĩ về **basis path testing**: số đường độc lập liên quan tới cấu trúc CFG. Nhưng:

- Một đường có thể cần nhiều dữ liệu biên khác nhau để kiểm tra đúng.
- Một số đường trong CFG trừu tượng có thể không khả thi vì điều kiện mâu thuẫn.
- Một phương thức có độ phức tạp nhỏ vẫn có thể chứa lỗi nghiêm trọng.
- Test coverage là bằng chứng về những gì đã được chạy, không phải chứng minh toàn bộ thuộc tính đúng.

Mục tiêu tốt là dùng metric như **tín hiệu ưu tiên kiểm thử và review**, không phải một chỉ tiêu máy móc “đạt 4 thì an toàn”.

## 7. Cognitive complexity và cyclomatic complexity không giống nhau

Hai phương thức có số nhánh tương tự nhưng độ khó đọc có thể khác:

```java
static boolean independentChecks(int a, int b, int c) {
    if (a < 0) {
        return false;
    }
    if (b < 0) {
        return false;
    }
    if (c < 0) {
        return false;
    }
    return true;
}
```

```java
static boolean nestedChecks(int a, int b, int c) {
    if (a >= 0) {
        if (b >= 0) {
            if (c >= 0) {
                return true;
            }
        }
    }
    return false;
}
```

Cả hai ví dụ có ba câu `if`. Theo phép đếm đơn giản ở trên, mỗi phương thức có `M = 4`. Nhưng bản `nestedChecks` có nhiều lồng nhau, thường đòi hỏi người đọc giữ nhiều điều kiện trong đầu. Một metric **cognitive complexity** có thể cho điểm khác vì tính thêm mức lồng.

Không nên khẳng định điểm cognitive complexity cụ thể khi chưa chỉ rõ công thức/phiên bản công cụ. **Cognitive complexity là heuristic về khả năng đọc hiểu**, không phải công thức tương đương `E - N + 2P`.

### Refactor cũng cần biết semantics

Bản `independentChecks` và `nestedChecks` trên trả cùng kết quả với ba tham số `int` và không có side effect trong điều kiện. Tuy nhiên, nếu thay các biểu thức bằng lời gọi có side effect, tự động đổi cấu trúc có thể đổi thứ tự đánh giá hoặc số lần gọi. Không được giả định “giảm nesting luôn an toàn” mà không kiểm tra điều kiện, exception và tác dụng phụ.

## 8. Coupling, cohesion và kích thước lớp

**Coupling** là mức độ một thành phần phụ thuộc những thành phần khác. **Cohesion** là mức độ các thành viên trong cùng một thành phần liên quan tới một trách nhiệm hợp lý.

Ví dụ một lớp:

```java
final class UtilityCenter {
    void exportCsv(...) { /* ... */ }
    void sendEmail(...) { /* ... */ }
    void resetPassword(...) { /* ... */ }
    void calculateTax(...) { /* ... */ }
}
```

Đoạn này là **mã phác thảo** với `...`, không phải Java có thể biên dịch. Nó minh họa một lớp giả định ôm nhiều trách nhiệm không liên quan rõ ràng. Đây có thể là **Large Class / Low Cohesion smell**. Một thiết kế hợp lý có thể tách thành `CsvExporter`, `EmailService`, `AccountSecurityService` và `TaxCalculator` theo trách nhiệm và ranh giới nghiệp vụ.

Tuy nhiên, không thể dựa duy nhất vào tên phương thức để khẳng định low cohesion. Một facade điều phối nhiều service có thể là một abstraction hợp lệ, dù có nhiều dependency. Để đánh giá, cần xem:
- Các phương thức có cùng sử dụng một tập trạng thái liên quan không?
- Thành phần có một lý do chính để thay đổi không?
- Đường phụ thuộc có tạo vòng giữa package/module không?
- Test có buộc dựng quá nhiều dependency không?
- Các thay đổi nghiệp vụ thường đụng tới bao nhiêu phần của class?

Các metric như CBO (*Coupling Between Objects*), LCOM (*Lack of Cohesion of Methods*), WMC (*Weighted Methods per Class*) có nhiều cách định nghĩa/triển khai. **So sánh xu hướng trên cùng tool có ý nghĩa hơn lấy một con số và gắn nhãn “thiết kế sai”.**

## 9. Một đoạn mã có thể đồng thời thuộc nhiều nhóm

Xét ví dụ cố ý chứa nhiều vấn đề:

```java
final class order_handler {
    int process_order(boolean authorized, int quantity) {
        if (authorized);                    // ① Thân if rỗng
        {
            if (quantity > 0) {             // ② Một nhánh xử lý
                System.out.println("Processed");
                return quantity;
            }
        }
        return 0;
    }
}
```

Giả sử **hợp đồng nghiệp vụ** yêu cầu không được xử lý đơn hàng nếu `authorized == false`.

| Quan sát | Phân loại chính | Giải thích |
| --- | --- | --- |
| `if (authorized);` có thân rỗng | **Ứng viên lỗi tính đúng** có bằng chứng cú pháp mạnh | Khối xử lý phía sau không chịu điều kiện `authorized`; nếu quantity dương, người chưa được phép vẫn kích hoạt xử lý |
| `order_handler` và `process_order` không theo camelCase thường dùng | **Vi phạm quy ước**, nếu nhóm yêu cầu | Không phải nguyên nhân trực tiếp của lỗi phân quyền |
| Khối lồng bổ sung sau `if` rỗng | Có thể là **mùi mã** khó đọc | Làm người đọc dễ hiểu sai phạm vi điều kiện |
| Hai câu `if` tạo các nhánh | **Phép đo**, chẳng hạn M=3 theo phép đếm đơn giản | Con số không chứng minh mức độ nghiêm trọng của lỗi |
| `println` ở đây | Hành vi minh họa | Không tự động đại diện cho thanh toán thật hay một lỗ hổng đã khai thác |

Test cụ thể có thể chứng minh hành vi của bản minh họa:

```java
order_handler handler = new order_handler();
int result = handler.process_order(false, 2);
// result == 2: phương thức đã xử lý trường hợp unauthorized
```

Nếu “xử lý” ở ví dụ được hiểu là in thông điệp và trả về số lượng, đây là **vi phạm hợp đồng đặt ra**. Không nên từ một dòng `println` suy ra một hệ thống thanh toán thực đã bị xâm nhập.

Sửa ý định kiểm soát quyền trước khi xử lý:

```java
final class OrderHandler {
    int processOrder(boolean authorized, int quantity) {
        if (!authorized || quantity <= 0) {
            return 0;
        }
        System.out.println("Processed");
        return quantity;
    }
}
```

Ở bản sửa này có hai thao tác:
1. **Sửa lỗi tính đúng:** thực thi điều kiện phân quyền trước logic xử lý.
2. **Đổi quy ước/đơn giản cấu trúc:** tên và luồng dễ đọc hơn.

Bản sửa **cố ý đổi hành vi** với đầu vào `authorized == false` và `quantity > 0`; đó là bug fix, không phải refactor giữ nguyên semantics. Trong ứng dụng thật, nên bổ sung test hồi quy cho trường hợp unauthorized và kiểm tra side effect nhạy cảm không xảy ra.

## 10. Công cụ phát hiện từng nhóm bằng cách nào?

**Cơ chế phát hiện** quyết định loại bằng chứng mà ta nhận được. Một vài khả năng:

| Cơ chế | Thông tin có | Phù hợp với | Điểm yếu cần lưu ý |
| --- | --- | --- | --- |
| **Text/token/formatter** | Ký tự, token, layout | Quy ước khoảng trắng, naming heuristic, comment | Không hiểu đầy đủ ngữ nghĩa |
| **AST pattern** | Cấu trúc `if`, `try`, `catch`, expression | Mùi mã về nesting; cấu trúc đáng ngờ | Không luôn biết kiểu/đường đi |
| **Type/symbol resolution** | Kiểu tĩnh, overload, khai báo đích | Dùng sai API, so sánh reference, naming có ngữ cảnh | Không tự biết giá trị runtime |
| **CFG / data-flow** | Nhánh, def–use, trạng thái tại điểm mã | NPE, resource misuse, giá trị chưa kiểm tra | Xấp xỉ có thể thừa hoặc thiếu |
| **Alias/taint/interprocedural** | Heap, lời gọi, đường source–sink | Rủi ro bảo mật/luồng dữ liệu, side effect | Cần framework/library models, tốn tài nguyên |
| **Metric computation** | Số nút/cạnh/quy tắc đếm, kích thước và dependency | Complexity, LOC, coupling, duplication | Giá trị không trực tiếp là bug |

Ví dụ rule phát hiện **vi phạm quy ước tên** có thể chỉ cần AST để biết declaration đang là class hay method. Rule “`String == String`” cần **type information** để không báo sai mọi toán tử `==`. Rule “có thể dereference null” cần **luồng dữ liệu**; rule “SQL injection khả thi” còn có thể cần **source–sink/alias** và mô hình API.

Một số công cụ **biên dịch thành rule cảnh báo** khi metric vượt ngưỡng: đó là **ngưỡng của metric**, không biến con số thành chứng minh lỗi. Đọc category mà rule được gắn chỉ là bước đầu; cần nhìn **logic phát hiện và thông báo**.

## 11. Severity, confidence và priority: ba trục khác nhau

Một bảng dashboard có thể hiển thị “Critical”, “High”, “Major” hoặc biểu tượng màu sắc. Nhưng nhãn ấy phụ thuộc **chính sách phân loại của công cụ/nhóm**, không bảo đảm tương đương nhau giữa các engine.

- **Severity / impact:** nếu lỗi thật, tác động về bảo mật, dữ liệu, vận hành hoặc tính đúng lớn đến đâu?
- **Confidence:** bằng chứng phân tích có đủ để tin phát hiện là lỗi thật không? Có witness, proof hay chỉ heuristic?
- **Priority:** nhóm cần xử lý khi nào, xét thêm khả năng xảy ra, vùng ảnh hưởng, khối lượng công việc, deadline và rủi ro phát hành?

Ví dụ:

| Finding | Ảnh hưởng tiềm tàng | Độ tin cậy phát hiện | Cách hành động hợp lý |
| --- | --- | --- | --- |
| Đường source–sink tới SQL query nối input | Có thể cao nếu tới API thực và input điều khiển được | Tùy độ đầy đủ của path/model | Ưu tiên xác minh và sửa nếu đường khả thi |
| Dấu `;` sau `if (authorized)` | Có thể cao khi sai kiểm soát quyền | Cao về cú pháp, cần biết ý định | Kiểm tra hợp đồng và viết test |
| Naming không đúng chuẩn nhóm | Thường thấp về runtime | Rất cao về quy tắc style | Autofix/formatter nếu an toàn |
| Complexity vượt ngưỡng | Dự báo khó bảo trì, không phải tác động trực tiếp | Cao về con số nếu phép đo đúng | Review, test, refactor theo rủi ro |
| Duplicate code ở hai module | Nguy cơ sửa không đồng bộ | Tùy độ giống và lý do tách | Cân nhắc hợp nhất hoặc chấp nhận trùng có chủ ý |

**Mức độ cao không đồng nghĩa độ tin cậy cao.** Một công cụ có thể đánh dấu nguy cơ bảo mật nghiêm trọng ở đường đi **chưa được xác minh**, trong khi một lỗi style rất chắc chắn nhưng ảnh hưởng thấp.

Đừng biến bảng ranking thành cơ chế “mọi Critical là true positive” hoặc “mọi Info đều bỏ qua”.

## 12. Mùi mã và metric có quan hệ nhưng không đồng nghĩa

Một smell có thể được nhận diện bằng **ngưỡng số**:

```text
Rule: Long Method
Condition: method length > chosen threshold
Output: "Review method responsibilities"
```

Nhưng metric “method length = 94 nonblank lines” và kết luận “phương thức có Long Method smell” khác nhau:

1. **Metric**: kết quả phép đo theo định nghĩa đã công bố.
2. **Threshold rule**: so sánh số đo với mức do tổ chức chọn.
3. **Finding**: một cảnh báo “cần xem xét”.
4. **Nhận định thiết kế**: người review xác định có thật sự nên tách hay không.

Một hàm có thể dài vì xử lý nhiều trường hợp cấu hình, nhưng mỗi trường hợp tuyến tính và được test đầy đủ. Một lớp có coupling cao vì cố ý làm **composition root** hoặc adapter tích hợp. Những trường hợp này không tự chứng minh thiết kế kém.

### Rủi ro đặt ngưỡng làm mục tiêu

Nếu nhóm ép “mọi method phải ít hơn 30 dòng”, lập trình viên có thể chia một phương thức thành mười helper thiếu ý nghĩa chỉ để qua CI. Điều này **giảm LOC theo phương thức** nhưng có thể tăng độ khó lần theo luồng dữ liệu và số mức gọi.

Tương tự, chạy theo “cyclomatic complexity phải dưới 10” có thể chuyển mọi nhánh vào bảng callback hoặc các abstraction không cần thiết. Số đo giảm ở vị trí đang xét chưa chắc làm hệ thống dễ hiểu hơn.

Ngưỡng tốt nên là **tín hiệu để review**, dựa trên loại mã, lịch sử lỗi, độ thay đổi và giá trị bảo trì thực, không phải con số thiêng liêng áp cho tất cả.

## 13. Khi nào một vi phạm quy ước trở thành vấn đề tính đúng?

Không có đường ranh bất biến giữa “style” và “correctness”. Cùng một rule có thể có **mục đích khác nhau** theo ngữ cảnh.

Ví dụ:

- **Thiếu dấu ngoặc quanh thân `if`:** nhiều khi chỉ là convention; nhưng nếu người sửa thêm lệnh thứ hai và hiểu nhầm phạm vi nhánh, có thể phát sinh lỗi sau này.
- **Tắt cảnh báo compiler/annotation không lý do:** có thể che một vấn đề kiểu hoặc nullness; đây không chỉ là việc format.
- **Bỏ qua một exception:** có thể là convention yêu cầu log, nhưng cũng có thể làm mất tín hiệu rollback/cancellation.
- **Đặt tên trường không theo serializer contract:** có thể khiến JSON binding, reflection hoặc persistence mapping sai khi dựa vào naming convention; lúc đó vi phạm có hậu quả runtime.
- **Tên biến gây hiểu nhầm:** không đổi semantics JVM trực tiếp, nhưng có thể khiến lập trình viên triển khai nhầm hợp đồng.

Vì vậy, khi phân loại một finding, hãy hỏi:

1. Có **input/đường chạy** dẫn đến hành vi không mong muốn không?
2. Có **hợp đồng nội bộ/ngoài hệ thống** phụ thuộc vào quy ước ấy không?
3. Công cụ đã chứng minh lỗi hay chỉ báo điều kiện dễ tạo lỗi trong tương lai?
4. Nếu bỏ qua finding, ta chấp nhận **rủi ro hiện tại** hay **nợ bảo trì**?

Ví dụ kiểu “naming convention” có thể trở thành lỗi trong hệ thống cấu hình dựa vào tên, nhưng không được mặc định mọi đổi tên là “bug fix”.

## 14. Triage: bằng chứng cần cho từng loại finding

Đặt cùng một quy trình **phân loại ban đầu** rồi tách hướng xử lý.

### Đối với lỗi tính đúng

1. **Xác định thuộc tính:** phép chia cho 0, nullness, ràng buộc nghiệp vụ, rò rỉ tài nguyên hay dữ liệu không tin cậy tới sink?
2. **Lần theo đường:** input, nhánh CFG, các phép gán, alias, lời gọi và exception.
3. **Kiểm tra hợp đồng:** có precondition ngăn đường lỗi không? Caller/framework có thực thi nó không?
4. **Xác minh:** unit/integration test, concrete replay hoặc lập luận đủ chặt trong phạm vi mô hình.
5. **Ưu tiên theo tác động:** chặn phát hành nếu vi phạm quan trọng đã xác nhận hoặc rủi ro đủ lớn theo chính sách.

### Đối với mùi mã

1. **Xem trách nhiệm thực:** lớp/method có bao nhiêu lý do phải thay đổi?
2. **Xem tính dễ test:** có phải dựng quá nhiều dependency để kiểm tra logic cốt lõi?
3. **Xem lịch sử thay đổi:** vùng này có hay phát sinh lỗi, conflict hoặc sửa cùng nhiều file không?
4. **Đặt phương án refactor:** tách trách nhiệm, đổi dữ liệu đại diện, loại trùng lặp khi đáng làm.
5. **Bảo vệ hành vi:** có test hồi quy trước, sau đó xác nhận không vô tình đổi contract.

### Đối với vi phạm quy ước

1. Chuẩn nhóm đã **thống nhất và áp dụng** cho module này chưa?
2. Đây có phải style thuần túy hay ảnh hưởng API/tooling?
3. Formatter/quick fix có bảo toàn semantics và integration không?
4. Có thể xử lý hàng loạt ở phạm vi an toàn thay vì review thủ công từng trường hợp không?

### Đối với metric

1. Công thức tính và phạm vi báo cáo là gì?
2. Ngưỡng dùng cho **cảnh báo hay gate**?
3. Giá trị có bất thường so với **chính module đó theo thời gian** không?
4. Có tín hiệu khác như churn, test khó, defect history và feedback review hỗ trợ không?
5. Giảm metric có thực sự tăng chất lượng hay chỉ “lách” ngưỡng?

Không nên dùng một nhãn **“fixed”** cho việc đổi cấu hình metric mà không làm thay đổi chất lượng mã; cũng không nên dùng **“false positive”** cho một phép đo complexity chính xác nhưng nhóm không muốn refactor. Trường hợp sau có thể là **ngưỡng không phù hợp** hoặc **finding được chấp nhận có lý do**.

## 15. False positive và false negative áp dụng khác nhau

Với **lỗi tính đúng**, khái niệm false positive có nghĩa khá rõ: công cụ báo một lỗi mà theo phạm vi/hợp đồng đã xác minh **không xảy ra**. False negative là có lỗi thực nhưng công cụ **không phát hiện**.

Với **smell** và **style**, “false positive” thường được dùng lỏng hơn:

- Rule nói “Tên này không khớp regex” và tên thực sự không khớp: phát hiện **đúng theo rule**, kể cả khi nhóm có ngoại lệ chưa được mã hóa.
- Rule nói “Method này dài > 80 dòng” và phép đo đúng: không phải lỗi tính toán; người review có thể kết luận **không cần refactor**.
- Rule heuristic nói “Feature Envy” nhưng thực tế đây là một facade thiết kế có chủ đích: có thể coi là **không phù hợp theo chính sách**, nhưng cần giải thích tiêu chí thiết kế.

Vì vậy, nên tách:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Confirmed defect** | Có bằng chứng vi phạm hành vi/hợp đồng |
| **Potential bug** | Có đường/mẫu nguy hiểm, cần thêm xác minh |
| **False positive (behavioral)** | Cảnh báo lỗi runtime không khả thi theo phạm vi đã chứng minh |
| **Valid style violation** | Vi phạm đúng chuẩn đang áp dụng |
| **Accepted exception** | Style/smell được chấp nhận có lý do, không phải bug |
| **Metric threshold exceeded** | Con số vượt mức chú ý; không tự xác nhận lỗi |
| **Needs investigation** | Thiếu bằng chứng hoặc mô hình/đường gọi còn mơ hồ |

Đặc biệt với security SAST, không thể coi mọi thứ chưa tái hiện được là false positive; có thể đang thiếu fixture, mô hình framework hoặc quyền chạy test. Giữ trạng thái **chưa xác minh** nếu bằng chứng chưa đủ.

## 16. Quy tắc trong IDE, build và CI nên được thiết kế khác nhau

Một hệ thống chất lượng Java thường kết hợp nhiều cách phát hiện:

- **Compiler và kiểm tra kiểu:** loại mã không hợp lệ về cú pháp/ngữ nghĩa ngôn ngữ.
- **Formatter và style linter:** tự động giữ quy ước nhất quán.
- **AST/type-aware bug patterns:** tìm những cách sử dụng Java/API đáng ngờ.
- **Data-flow/SAST sâu hơn:** tìm nguy cơ runtime, security, nullness, resource và nguồn–đích dữ liệu.
- **Metric dashboard:** theo dõi độ phức tạp, duplication, coupling và xu hướng.

Ví dụ các công cụ như **Checkstyle**, **PMD**, **Error Prone**, **SpotBugs** và nhiều engine SAST chuyên sâu có cách biểu diễn mã và khả năng khác nhau. Không nên suy ra “công cụ A chỉ kiểm tra style” hoặc “công cụ B chứng minh mọi nullness” từ tên hoặc mô tả khái quát. Cần xem **rule, phiên bản, classpath, module được quét và giới hạn mô hình**.

### Chính sách quality gate mẫu

| Nhóm phát hiện | Tại IDE | Trong build/CI | Lưu ý |
| --- | --- | --- | --- |
| Lỗi biên dịch và kiểm tra kiểu bắt buộc | Hiện ngay | **Fail** | Không thể phát hành artifact hợp lệ khi compiler từ chối |
| Bug pattern có độ tin cậy cao | Highlight + giải thích | Có thể fail với rule đã được chọn/triage | Xem các ngoại lệ theo contract |
| Security finding rủi ro cao | Cảnh báo và path trace | Ưu tiên review, có thể gate theo chính sách rủi ro | Không dùng severity thay cho xác minh hoàn toàn |
| Style thuần túy | Formatter/autofix | Fail hoặc tự format nếu team đã thống nhất | Tránh diff format lớn làm che diff logic |
| Code smell | Gợi ý review | Warn, backlog/refactor theo thay đổi mới | Không nhất thiết chặn mọi commit cũ |
| Metric vượt ngưỡng | Hiển thị số và hotspot | Báo xu hướng; gate chọn lọc nếu có cơ sở | Không gọi số đo là “bug confirmed” |

Đây là **gợi ý phân loại**, không phải cấu hình bắt buộc hay mô tả mặc định của một sản phẩm.

### New-code policy và baseline

Dự án lớn có thể có nhiều finding cũ. Bật fail tất cả ngay có thể khiến CI luôn đỏ mà không thúc đẩy sửa đúng thứ tự.

Một chính sách hợp lý thường là:
- Ghi **baseline** của cảnh báo hiện có.
- Ngăn **lỗi mới có tác động cao** xuất hiện trong phạm vi thay đổi, với cơ chế kiểm tra/ngoại lệ minh bạch.
- Chuẩn hóa formatting/style cho mã mới và code đang chạm tới.
- Theo dõi xu hướng metric theo module và các vùng có churn cao.
- Lập kế hoạch refactor có test cho nợ thiết kế tích tụ.

Baseline không “xóa” lỗi. Nó chỉ giúp quản lý nợ hiện có mà vẫn cải thiện phần mã mới.

## 17. Một quality gate tốt cần tránh hai cực đoan

### Cực đoan 1: mọi phát hiện đều làm fail CI

Nếu mọi cảnh báo style, smell và metric đều chặn build giống một lỗi phân quyền, nhóm có thể rơi vào các hành vi phản tác dụng:
- Suppress hàng loạt để CI xanh.
- Dành thời gian giảm số metric thay vì xử lý bug thực.
- Tách mã thành những helper khó hiểu chỉ để thấp hơn ngưỡng.
- Bỏ qua mức nghiêm trọng vì dashboard có quá nhiều cảnh báo.

### Cực đoan 2: chỉ quan tâm lỗi đã tái hiện

Nếu bỏ qua mọi finding chưa có test tái hiện, nhóm sẽ đánh mất giá trị của **phân tích tĩnh bảo thủ**, vốn có thể chỉ ra một đường bảo mật hoặc trạng thái hiếm gặp chưa thể kích hoạt dễ trong test.

Một chính sách cân bằng:
1. Phân loại **bản chất phát hiện**.
2. Gán **impact** và **confidence** riêng.
3. Chọn **điều kiện gate** theo rủi ro, không theo màu chung của dashboard.
4. Ghi **lý do** nếu chấp nhận ngoại lệ.
5. Kiểm tra lại những thay đổi lớn về rule engine/baseline để tránh false negative mới.

## 18. Lưu kết quả và chứng cứ để người khác kiểm tra được

Một mẫu hồ sơ phân loại:

```text
Finding:
  id: JAVA-EXAMPLE-001
  rule: empty-if-body
  category: candidate-correctness-defect
  source: OrderHandler.processOrder
  location: IfStatement with EmptyStatement as body

Evidence:
  syntax: if (authorized);  // block after is unconditional
  contract: do not process unauthorized orders
  test input: authorized=false, quantity=2
  observed behavior (in example): method returns 2

Disposition:
  confirmed defect under declared contract
  change: remove empty-body mistake; enforce authorization guard
  regression test: assert unauthorized is not processed

Separate findings:
  naming conventions: class/method name
  structural smell: unnecessary nested block
  metric: branch count according to the selected counting rule
```

Tên ID, vị trí và kết quả ở trên là **mẫu minh họa**, không phải kết quả của một lượt quét thật. Hồ sơ có chủ ý lưu riêng:
- **Cảnh báo do công cụ tạo**.
- **Bằng chứng mã/đường đi/test**.
- **Hợp đồng làm căn cứ kết luận**.
- **Quyết định của nhóm**.
- **Phát hiện style/smell/metric liên quan nhưng không bị gộp vào bug**.

Nếu chỉ lưu nhãn “High” và trạng thái “Fixed”, người đến sau khó xác định nhóm đã sửa lỗi hành vi, thay formatter hay chỉ giảm ngưỡng metric.

## 19. Bài tập: phân loại, giải thích và quyết định hành động

### Bài 1 — Phân loại bốn phát hiện

Một công cụ xuất ra:

```text
A. Possible NullPointerException at customer.name.length()
B. Class OrderService has 60 methods
C. Field order_id violates configured lowerCamelCase convention
D. Cyclomatic complexity of process() is 14
```

Hãy gắn nhóm phù hợp nhất cho từng phát hiện. Với phát hiện A, cần thông tin gì trước khi khẳng định là lỗi?

### Bài 2 — Hợp đồng thay đổi kết luận

```java
static int sizeOf(String text) {
    return text.length();
}
```

Nếu API chỉ chấp nhận `text != null`, đó có chắc là bug không? Nếu API quy định `null` phải trả `0` thì sao?

### Bài 3 — Một smell không phải bug

Lớp `ReportCoordinator` gọi năm service khác nhau để tạo báo cáo. Có thể kết luận đây là God Class chỉ vì nó có năm dependency không? Nêu ít nhất hai bằng chứng thiết kế cần xem.

### Bài 4 — Phép đo chu trình

```java
static int classify(int x) {
    if (x < 0) {
        return -1;
    }
    if (x == 0) {
        return 0;
    }
    return 1;
}
```

Theo quy ước **1 + số `if` nhị phân**, tính cyclomatic complexity. Con số đó chứng minh điều gì và **không** chứng minh điều gì?

### Bài 5 — Hai cách viết cùng hành vi

So sánh `independentChecks` và `nestedChecks` ở phần 7. Vì sao hai phương thức có thể có cùng giá trị cyclomatic complexity theo cách đếm đơn giản nhưng khác mức khó đọc?

### Bài 6 — Lỗi thực hay style?

```java
static int authorize(boolean allowed, int amount) {
    if (allowed);
    {
        return amount;
    }
}
```

Nếu hợp đồng là “không trả số tiền khi `allowed == false`”, hãy phân loại phát hiện. Nếu không có hợp đồng này, công cụ vẫn có thể khẳng định điều gì từ cú pháp?

### Bài 7 — Triage security

Một analyzer báo SQL injection vì có lời gọi `Statement.executeQuery(sql)`. Nhưng `sql` được gán hằng `"SELECT 1"` và không có đường ghi/alias nào khác. Có thể cần kết luận gì về cảnh báo trong phạm vi đó? Điều gì có thể làm kết luận thay đổi?

### Bài 8 — Chọn chính sách CI

Một dự án cũ có 200 cảnh báo naming và 4 cảnh báo NPE mới có đường đi. Có nên coi tất cả 204 cảnh báo như nhau để chặn release không? Đề xuất cách ưu tiên và baseline.

### Bài 9 — Ngưỡng không phải mục đích

Một phương thức có 120 dòng, được chia thành mười helper mỗi helper 12 dòng, nhưng toàn bộ luồng xử lý trở nên khó lần theo hơn. Metric nào đã giảm? Vì sao không thể kết luận chất lượng chắc chắn tăng?

### Bài 10 — Đánh giá công cụ khác nhau

Tool A báo `complexity = 11`, tool B báo `complexity = 14` cho cùng một phương thức. Điều này có chứng minh một công cụ sai không? Cần đối chiếu những yếu tố nào?

### Gợi ý lời giải

1. A: ứng viên **lỗi tính đúng**; cần nullness, CFG, caller/precondition và đường thực thi. B: có thể là **mùi mã** Large Class; 60 là số đo kích thước. C: **vi phạm quy ước**. D: **metric** về complexity; nếu có ngưỡng thì thêm finding cần review.
2. Chưa chắc là lỗi của implementation nếu caller phải bảo đảm non-null; vẫn có thể dùng guard rõ ràng. Nếu hợp đồng cho phép null và yêu cầu trả 0, phương thức vi phạm vì `sizeOf(null)` ném NPE.
3. Chưa. Coordinator/facade có thể hợp lý. Cần xem trách nhiệm thực, khả năng thay đổi độc lập, liên kết state, lịch sử thay đổi và khả năng kiểm thử.
4. Có 2 `if`, nên `M = 3` theo cách đếm đã nêu. Con số mô tả cấu trúc nhánh; không chứng minh có ba bug hoặc mọi đầu vào được test.
5. Hai method đều có ba `if` nên cùng điểm theo quy tắc đơn giản. Bản nested giữ nhiều điều kiện lồng, khó đọc hơn; cognitive complexity có thể phân biệt.
6. Với hợp đồng đã nêu, việc `if` có thân rỗng làm phương thức trả `amount` bất kể `allowed`: đây là **lỗi tính đúng**. Nếu không biết hợp đồng, công cụ vẫn xác nhận **cú pháp thân `if` rỗng**, nhưng không thể tự biết ý định.
7. Nếu truy vấn thật sự cố định và đường dữ liệu không thể thay đổi nó, một báo cáo SQL injection dựa chỉ trên `executeQuery` là false positive trong phạm vi đã xác minh. Cần kiểm tra còn alias, callback, framework, nguồn input hay summary bị thiếu không.
8. Không nên đánh đồng. Ưu tiên xác minh/sửa 4 cảnh báo NPE mới theo tác động; đưa naming cũ vào baseline và chuẩn hóa mã mới, xem khả năng formatter. Chỉ chặn release theo quality gate có lý do.
9. **LOC theo phương thức** giảm, có thể đồng thời giảm threshold Long Method; nhưng độ phức tạp tổng thể, số mức gọi và khả năng hiểu luồng có thể tệ hơn.
10. Không tự chứng minh sai. Cần so định nghĩa CFG, xử lý `&&`/`||`, `switch`, `catch`, toán tử ba ngôi, exception, generated code và phiên bản/config.

**Ghi nhớ:** **Lỗi tính đúng** hỏi chương trình có vi phạm hành vi/hợp đồng; **mùi mã** gợi ý vấn đề bảo trì; **vi phạm quy ước** so với chuẩn nhóm; **phép đo thiết kế** định lượng cấu trúc để theo dõi và ưu tiên review. Một dòng mã có thể liên quan nhiều nhóm, nhưng **cảnh báo, con số, nguy cơ và bug đã xác nhận không phải một**. Khi tích hợp phân tích tĩnh Java vào IDE, build hoặc CI, hãy đọc đúng **loại rule, bằng chứng, severity, confidence, phạm vi và ngưỡng**, rồi quyết định sửa hành vi, refactor, định dạng hay chỉ theo dõi một cách có căn cứ.
