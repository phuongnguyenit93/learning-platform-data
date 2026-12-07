# Hàm thuần, tác dụng phụ và tính xác định

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Phân biệt **hàm thuần (pure function)**, phép biến đổi có trạng thái và thao tác có **tác dụng phụ (side effect)** trong đồ thị dataflow.
- Giải thích **tính trong suốt tham chiếu** (*referential transparency*) và vì sao nó giúp ghép pipeline, lập lịch và kiểm thử dễ hơn.
- Phân biệt **tính xác định của kết quả** với **thứ tự thực thi**, đồng thời nhận diện các nguồn bất định như trạng thái chia sẻ, thời gian, ngẫu nhiên, dữ liệu đến trễ và phép tổng hợp không kết hợp.
- Thiết kế ranh giới giữa các nút tính toán và các nút I/O, tránh ghi trùng khi retry hoặc phát lại thông điệp.
- Hiện thực một DAG dùng `CompletableFuture` với lõi tính toán thuần và nút đích có tác dụng phụ tường minh; nhận biết những vấn đề tương tự trong Reactive Streams và xử lý phân tán.

Trong module **Dataflow Programming**, nút thực thi khi các dữ liệu mà nó phụ thuộc đã sẵn sàng. Đồ thị mô tả luồng giá trị và quan hệ phụ thuộc; **ngữ nghĩa thực thi** trả lời câu hỏi sâu hơn: khi một nút chạy lần nữa, chạy ở thời điểm khác, chạy song song hoặc được khôi phục sau sự cố, **kết quả và những thay đổi quan sát được có còn như trước không?** Hàm thuần, tác dụng phụ và tính xác định là ba khái niệm cốt lõi để trả lời câu hỏi đó.

## 1. Từ cấu trúc đồ thị đến ngữ nghĩa của từng nút

Xét một pipeline tính quyết định đơn hàng:

```mermaid
flowchart LR
    SRC["Đọc đơn hàng"] --> VALIDATE["Kiểm tra dữ liệu"]
    VALIDATE --> PRICE["Tính tổng tiền"]
    VALIDATE --> RISK["Đánh giá rủi ro"]
    PRICE --> JOIN["Ghép kết quả"]
    RISK --> JOIN
    JOIN --> SAVE["Lưu quyết định"]
    SAVE --> EMIT["Phát sự kiện"]
```

Nhìn trên đồ thị, các nhánh `Tính tổng tiền` và `Đánh giá rủi ro` có thể chạy độc lập sau khi xác thực đầu vào. Tuy nhiên, nếu `Đánh giá rủi ro` âm thầm đọc một biến toàn cục thay đổi theo thời gian, nó có thể trả về hai kết quả khác nhau cho cùng một đơn. Nếu `Lưu quyết định` bị chạy lại sau lỗi mạng, cơ sở dữ liệu có thể nhận hai bản ghi hoặc hai lần cập nhật.

Vì thế, để hiểu đúng đồ thị, cần hỏi **nút nhận gì, trả gì, đọc hoặc sửa trạng thái nào, có tác động ra bên ngoài không và có được phép chạy lại không**. Một cạnh phụ thuộc trong DAG không tự loại bỏ lỗi đồng thời hoặc bảo đảm tính đúng đắn khi retry.

| Loại nút | Ví dụ | Đặc điểm quan trọng |
| --- | --- | --- |
| Biến đổi thuần | `total = quantity × unitPrice` | Đầu ra chỉ phụ thuộc vào đầu vào; không làm thay đổi trạng thái quan sát được |
| Biến đổi có trạng thái | Cộng dồn số lượt theo khách hàng | Phụ thuộc vào trạng thái trước đó và thứ tự sự kiện |
| Nguồn I/O | Đọc sự kiện từ Kafka, gọi HTTP | Nội dung và thời điểm dữ liệu có thể thay đổi theo môi trường |
| Đích có tác dụng phụ | Ghi database, gửi email, xuất sự kiện | Tạo thay đổi bên ngoài, có thể bị lặp lại khi chạy lại |
| Nút kết hợp | Join hai kết quả theo `orderId` | Phải xác định khóa, phiên bản và chính sách thiếu/trễ dữ liệu |

## 2. Hàm thuần là gì?

**Hàm thuần** thỏa mãn đồng thời hai tính chất:

1. Với cùng các giá trị đầu vào và cùng quy tắc tính toán, hàm tạo **cùng kết quả** (hoặc cùng kết quả lỗi được xác định bởi đầu vào).
2. Việc gọi hàm **không tạo tác dụng phụ có thể quan sát** như sửa biến ngoài, thay đổi đối tượng đầu vào, ghi file, cập nhật database hay gửi thông điệp.

Ví dụ Java 17:

```java
static long totalCents(int quantity, long unitPriceCents) {
    if (quantity < 0 || unitPriceCents < 0) {
        throw new IllegalArgumentException("Gia tri am");
    }
    return Math.multiplyExact((long) quantity, unitPriceCents);
}
```

Ở đây `totalCents(3, 2_500)` luôn trả `7_500` trong cùng ngữ nghĩa số nguyên Java. Hàm không thay đổi dữ liệu bên ngoài. Ngoại lệ khi đầu vào không hợp lệ hoặc phép nhân tràn số cũng phụ thuộc vào đầu vào. Có thể coi đây là một phép tính thuần dù không phải mọi đầu vào đều trả giá trị thành công.

Ngược lại:

```java
static long calculateAndRecord(int quantity, long unitPriceCents) {
    long total = Math.multiplyExact((long) quantity, unitPriceCents);
    System.out.println("Total = " + total); // tac dung phu I/O
    return total;
}
```

Giá trị trả về có thể vẫn giống nhau, nhưng lời gọi làm phát sinh một dòng log. Việc gọi hàm hai lần tạo hai dòng log, nên hàm **không thuần**.

### 2.1. Tính trong suốt tham chiếu

Một biểu thức có tính **trong suốt tham chiếu** nếu có thể thay biểu thức đó bằng giá trị của nó mà không làm thay đổi hành vi quan sát được của chương trình. Với hàm thuần, nếu `totalCents(3, 2_500) = 7_500`, ta có thể thay lời gọi bằng `7_500` tại nơi sử dụng.

Tính chất này mở ra những cách tối ưu quan trọng cho dataflow:

- **Sắp lịch linh hoạt:** hai nút thuần độc lập có thể chạy trước hoặc sau nhau mà vẫn giữ kết quả logic.
- **Ghi nhớ kết quả (*memoization*):** có thể tái sử dụng kết quả cho cùng đầu vào khi quy tắc và phiên bản tính toán tương đương.
- **Thử lại (*retry*):** gọi lại phép tính thuần không tạo thêm thay đổi bên ngoài.
- **Chia sẻ kết quả:** một nút thuần có thể cấp đầu ra cho nhiều nhánh mà không bị ảnh hưởng bởi việc nhánh nào chạy trước.
- **Kiểm thử riêng lẻ:** đưa đầu vào xác định vào nút rồi so sánh trực tiếp với kết quả mong đợi.

Hàm thuần giúp **dễ suy luận về tính đúng đắn**; nó không mặc nhiên làm chương trình nhanh hơn. Một nút tốn CPU có thể hưởng lợi từ chạy song song, còn một phép tính rất nhỏ có thể bị chi phí lập lịch lấn át.

### 2.2. Tham số không chỉ là những gì nằm trong dấu ngoặc

Xét hai hàm:

```java
static long shippingCents(long subtotal, long freeShippingThreshold) {
    return subtotal >= freeShippingThreshold ? 0 : 3_000;
}

static long shippingUsingClock(long subtotal) {
    int hour = java.time.LocalTime.now().getHour();
    return hour < 18 ? 3_000 : 5_000;
}
```

Hàm đầu có chính sách được đưa vào bằng tham số, nên cho cùng kết quả với cùng đầu vào. Hàm sau còn phụ thuộc vào **đồng hồ hệ thống**; gọi cùng `subtotal` ở hai thời điểm có thể cho ra hai mức phí. `LocalTime.now()` làm cho nút không còn là một hàm chỉ của `subtotal`.

Cách thiết kế dễ kiểm soát hơn là đưa thời điểm quyết định thành đầu vào rõ ràng:

```java
static long shippingForHour(long subtotal, int hour) {
    if (hour < 0 || hour > 23) {
        throw new IllegalArgumentException("Gio khong hop le");
    }
    return hour < 18 ? 3_000 : 5_000;
}
```

Tương tự, nếu nút cần tỷ giá, bảng chính sách, trạng thái mô hình hay kết quả ngẫu nhiên, nên xem chúng như **đầu vào có phiên bản hoặc ngữ cảnh xác định**, thay vì đọc ngầm từ một nguồn luôn thay đổi. Mức độ thuần của phép tính phụ thuộc vào việc nó có còn đọc hoặc sửa trạng thái ẩn hay không.

## 3. Những dạng tác dụng phụ thường gặp

**Tác dụng phụ** là thay đổi có thể quan sát ở bên ngoài kết quả trả về của phép tính. Chúng không mặc nhiên là lỗi; hệ thống hữu ích phải đọc dữ liệu, lưu trạng thái và trả kết quả ra thế giới. Vấn đề là đặt tác dụng phụ ở đâu và làm thế nào để kiểm soát việc lặp lại.

| Tác dụng phụ | Ví dụ | Nguy cơ khi một nút bị chạy lại hoặc chạy đồng thời |
| --- | --- | --- |
| Ghi cơ sở dữ liệu | `INSERT`, `UPDATE` | Bản ghi trùng hoặc cộng giá trị hai lần |
| Phát sự kiện | Gửi thông điệp đến broker | Subscriber nhận sự kiện lặp |
| Gọi dịch vụ bên ngoài | Thu tiền qua API | Gửi yêu cầu thu tiền lần hai |
| Thay đổi biến chia sẻ | `counter++` | Mất cập nhật khi nhiều thread cùng ghi |
| Ghi file/log | `println`, ghi audit | Thứ tự log khó đoán hoặc ghi trùng |
| Đọc trạng thái thay đổi | `now()`, dữ liệu cấu hình động | Cùng đầu vào nhưng kết quả khác nhau |

Cần phân biệt **đọc một nguồn không ổn định** với **sửa trạng thái**: thao tác đọc đồng hồ không nhất thiết thay đổi trạng thái bên ngoài, nhưng nó làm kết quả phụ thuộc vào môi trường và khiến phép tính không thuần. Trong thực hành, cả hai được xếp vào vùng cần kiểm soát vì chúng làm giảm khả năng tái lập kết quả.

### 3.1. Tách lõi tính toán và biên I/O

Một cách thiết kế thường hiệu quả là đặt các phép biến đổi thuần ở phần giữa đồ thị và làm rõ những nút tương tác với môi trường:

```mermaid
flowchart LR
    INPUT["Source: đọc dữ liệu (I/O)"] --> DECODE["Parse + validate (thuần)"]
    DECODE --> CALC["Tính giá (thuần)"]
    DECODE --> RISK["Tính điểm (thuần)"]
    CALC --> DECIDE["Quyết định (thuần)"]
    RISK --> DECIDE
    DECIDE --> STORE["Sink: lưu kết quả (I/O)"]
    STORE --> PUBLISH["Sink: phát sự kiện (I/O)"]
```

Ở đây việc gọi database và phát sự kiện là các hành động có chủ đích tại **ranh giới** của pipeline. Các nút thuần phía trong có thể được kiểm thử bằng dữ liệu mẫu, cache hoặc chạy lại mà không làm thay đổi hệ thống ngoài.

Không phải mọi pipeline đều có thể làm toàn bộ phần giữa thành thuần: `join` có bộ đệm, `window` hay `aggregate` có trạng thái tích lũy. Khi đó, ta vẫn nên làm cho **quy tắc cập nhật trạng thái** trở nên rõ ràng và xác định từ đầu vào.

### 3.2. Bất biến dữ liệu giúp tránh tác dụng phụ ngoài ý muốn

Một nút có thể làm thay đổi dữ liệu của nút khác nếu hai nút cùng giữ tham chiếu đến đối tượng có thể sửa (*mutable object*):

```java
java.util.List<Integer> prices = new java.util.ArrayList<>();
prices.add(100);

// Nhánh A đọc prices, nhánh B đồng thời sửa prices:
prices.add(200);
```

Kết quả của nhánh A phụ thuộc vào lúc nhánh B sửa danh sách. Thay vì chia sẻ đối tượng có thể sửa, hãy ưu tiên giá trị bất biến hoặc bản sao không thể sửa:

```java
java.util.List<Integer> snapshot = java.util.List.copyOf(prices);
```

`List.copyOf` tạo danh sách không cho phép sửa qua tham chiếu `snapshot`, nhưng đây chỉ là **bất biến nông**: nếu phần tử là đối tượng có thể sửa, nội dung bên trong phần tử vẫn có thể thay đổi. Cần bảo đảm cả những phần tử quan trọng đều bất biến, hoặc sao chép sâu khi cần.

## 4. Tính xác định: cùng đầu vào có luôn cho cùng kết quả?

Một phép tính là **xác định** (*deterministic*) khi cùng đầu vào và cùng ngữ cảnh được đặc tả dẫn đến cùng kết quả quan sát được. Trong dataflow, phải nói rõ **đối tượng quan sát** là gì:

- **Giá trị cuối:** tổng tiền hay quyết định nghiệp vụ.
- **Tập kết quả:** tất cả bản ghi xuất ra, không quan tâm thứ tự.
- **Chuỗi kết quả:** các bản ghi và đúng thứ tự xuất hiện.
- **Thay đổi bên ngoài:** số lần ghi database, số lần thu tiền, thứ tự thông báo.

Một DAG có thể cho **giá trị cuối xác định** dù **lịch thực thi không xác định**. Ví dụ hai nhánh `Tính tiền` và `Chấm điểm` có thể hoàn thành theo thứ tự khác nhau; `thenCombine` vẫn lấy đúng hai giá trị để tạo cùng kết quả.

Ngược lại, nếu một sink ghi log ngay khi từng nhánh hoàn thành, **thứ tự dòng log** có thể thay đổi. Nói pipeline “xác định” mà không nói rõ thứ tự log có được xem là đầu ra hay không sẽ gây hiểu lầm.

```mermaid
flowchart LR
    S["Input bất biến"] --> A["Hàm f: thuần"]
    S --> B["Hàm g: thuần"]
    A --> JOIN["Join có khóa"]
    B --> JOIN
    JOIN --> OUT["Giá trị kết quả xác định"]
```

Nếu `f`, `g` và phép join đều xác định, không có trạng thái ẩn và đầu vào phù hợp, việc `A` xong trước hay `B` xong trước không ảnh hưởng kết quả logic.

### 4.1. Thuần, xác định, idempotent là ba khái niệm khác nhau

| Khái niệm | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Hàm thuần** | Có kết quả chỉ từ đầu vào và không tác dụng phụ? | `subtotal = quantity × price` |
| **Tính xác định** | Cùng đầu vào và ngữ cảnh có cùng kết quả quan sát? | Quy tắc cập nhật một state machine với chuỗi sự kiện có thứ tự |
| **Tính lũy đẳng (idempotency)** | Lặp lại cùng thao tác có tạo trạng thái cuối giống thực hiện một lần? | `set status = APPROVED` có khóa yêu cầu duy nhất |

Hàm thuần thường có tính xác định. Tuy nhiên, một **nút có trạng thái** vẫn có thể xác định nếu biết trạng thái khởi tạo, thứ tự sự kiện, quy tắc cập nhật và phiên bản mã. Một thao tác ghi database có thể **lũy đẳng** mà vẫn không thuần; việc ghi luôn làm thay đổi hoặc truy cập hệ thống ngoài. Tính lũy đẳng cũng chỉ bảo đảm trạng thái quan sát cuối trong một phạm vi đã định nghĩa, không có nghĩa mọi lần gọi không gây I/O hoặc không tạo audit log phụ.

### 4.2. Những nguồn bất định phổ biến

1. **Thời gian và ngẫu nhiên:** `now()`, `Math.random()` hoặc đọc nguồn ngẫu nhiên trong nút. Nếu cần tái lập, dùng timestamp/seed như một phần dữ liệu và kiểm soát thứ tự sử dụng seed.
2. **Trạng thái chia sẻ có thể sửa:** nhiều worker thay đổi biến hoặc bộ sưu tập không đồng bộ; lịch thread làm kết quả khác nhau.
3. **Thứ tự đến của thông điệp:** `merge` hai nguồn có thể xuất phần tử theo thứ tự phụ thuộc vào mạng và bộ lập lịch.
4. **Nút tổng hợp không phù hợp:** nếu phép cộng không kết hợp theo ngữ nghĩa số học thực tế, đổi thứ tự nhóm có thể đổi kết quả.
5. **Nguồn bên ngoài:** tỷ giá, cấu hình hoặc dữ liệu HTTP thay đổi giữa những lần gọi lại.
6. **Lỗi và retry:** số lần thực hiện side effect phụ thuộc timeout, trạng thái mạng và vị trí sự cố.
7. **Cấu hình chạy:** múi giờ, locale, phiên bản thư viện, cơ chế làm tròn và nguồn dữ liệu khác nhau.

Trong hệ thống phân tán, tính xác định thường được đánh giá trên **ảnh chụp dữ liệu và trạng thái đã chốt**, chứ không thể mặc định mọi nguồn bên ngoài luôn giống nhau.

## 5. Thứ tự, song song và các phép tổng hợp

### 5.1. Đổi thứ tự thực thi có thể an toàn hoặc không

Hai phép tính thuần độc lập `f(x)` và `g(y)` có thể chạy theo thứ tự bất kỳ. Nhưng nếu đầu ra của `g` phụ thuộc vào `f`, cạnh `f → g` phải được giữ lại. Nếu hai nút cùng ghi một biến, thay đổi thứ tự có thể làm đổi kết quả ngay cả khi đồ thị trông như hai nhánh độc lập.

Ví dụ phép cập nhật:

```text
balance = 100
Event A: balance = balance + 20
Event B: balance = balance * 2
```

Nếu xử lý `A` trước `B`: `(100 + 20) × 2 = 240`. Nếu xử lý `B` trước `A`: `100 × 2 + 20 = 220`. **Cả hai lịch đều hợp lệ nếu không có ràng buộc thứ tự**, nhưng hai kết quả khác nhau. Đây là bài toán ngữ nghĩa sự kiện, không thể sửa chỉ bằng tăng số thread.

Để kết quả nhất quán, có thể xác định thứ tự theo `sequenceNumber` cho cùng khóa `accountId`, đưa dữ liệu cùng khóa về cùng chuỗi xử lý, hoặc thiết kế phép cập nhật giao hoán nếu nghiệp vụ cho phép. Sắp xếp toàn bộ dữ liệu ở mọi thời điểm thường tốn kém và có thể không khả thi với luồng vô hạn.

### 5.2. Tính kết hợp và giao hoán ảnh hưởng tới reduce

Giả sử `reduce` kết hợp các phần kết quả từ nhiều worker. Việc gom nhóm linh hoạt chỉ giữ kết quả như mong đợi khi phép toán có tính chất thích hợp:

- **Kết hợp (*associative*):** `(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)`.
- **Giao hoán (*commutative*):** `a ⊕ b = b ⊕ a`.
- **Phần tử đơn vị:** `e ⊕ a = a ⊕ e = a`.

Với các số nguyên toán học, phép cộng vừa kết hợp vừa giao hoán, nên các nhóm worker có thể cộng từng phần rồi cộng các tổng. Nhưng **số thực dấu phẩy động** có làm tròn và không bảo đảm tính kết hợp:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Nếu một engine song song thay đổi cách phân nhóm phép cộng `double`, kết quả có thể khác chút ít dù mọi nút tính toán đều không gây tác dụng phụ. Cần chọn chiến lược theo yêu cầu: thứ tự gom nhóm cố định, kỹ thuật cộng bù sai số, số nguyên theo đơn vị nhỏ nhất cho tiền tệ, hoặc `BigDecimal` với chính sách làm tròn rõ ràng.

**Phép tính thuần vẫn có thể cho đầu ra khác giữa các lần chạy nếu cấu trúc ghép dữ liệu, thứ tự xử lý hoặc ngữ cảnh không được giữ cố định.** Tính thuần của từng node và tính xác định của toàn hệ thống là hai cấp độ cần đánh giá riêng.

### 5.3. Stateful operator có thể xác định khi điều kiện rõ ràng

Một hàm cập nhật trạng thái có thể được viết thuần theo dạng:

\[
s_{k+1} = update(s_k, e_k)
\]

Ở đó `s_k` là trạng thái trước và `e_k` là sự kiện tiếp theo. Ví dụ:

```java
record Balance(long cents) {}
record Deposit(long cents) {}

static Balance apply(Balance current, Deposit event) {
    return new Balance(Math.addExact(current.cents(), event.cents()));
}
```

`apply` là phép biến đổi thuần: với cùng `Balance` và `Deposit` trả cùng trạng thái mới. Operator vận hành nó vẫn **có trạng thái** vì phải nhớ `s_k`, quyết định sự kiện `e_k` kế tiếp và lưu lại kết quả. Chỉ khi có **trạng thái khởi tạo, chuỗi sự kiện, thứ tự và quy tắc replay xác định**, kết quả toàn luồng mới có thể tái lập.

## 6. Java `CompletableFuture`: lõi thuần, ranh giới I/O rõ ràng

Ví dụ sau dùng Java 17 để thực thi hai nút tính toán độc lập, kết hợp chúng bằng `thenCombine`, rồi xuất kết quả qua một nút sink. Mỗi đơn hàng là một record bất biến, giúp hai nhánh đọc cùng giá trị đầu vào.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PureDataflowExample {
    record Order(String orderId, int quantity,
                 long unitPriceCents, int riskScore) {}

    record Decision(String orderId, long totalCents,
                    boolean approved) {}

    // Pure node A: chi phu thuoc vao du lieu dau vao
    static long subtotalCents(Order order) {
        if (order.quantity() < 0 || order.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Order khong hop le");
        }
        return Math.multiplyExact(
            (long) order.quantity(), order.unitPriceCents()
        );
    }

    // Pure node B: quy tac nghiep vu duoc khai bao ro
    static boolean acceptableRisk(Order order) {
        return order.riskScore() >= 0 && order.riskScore() < 50;
    }

    // Pure join: ghep hai ket qua theo cung mot Order
    static Decision decide(Order order, long totalCents,
                           boolean riskAccepted) {
        return new Decision(order.orderId(), totalCents, riskAccepted);
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", 3, 2_500, 12);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Long> price =
                CompletableFuture.supplyAsync(
                    () -> subtotalCents(order), pool
                );

            CompletableFuture<Boolean> risk =
                CompletableFuture.supplyAsync(
                    () -> acceptableRisk(order), pool
                );

            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (total, accepted) -> decide(order, total, accepted)
            );

            // Side-effect boundary: chi tai day moi ghi ra ben ngoai
            decision.thenAccept(d -> System.out.println(d)).join();
        } finally {
            pool.shutdown();
        }
    }
}
```

Chạy:

```bash
javac PureDataflowExample.java
java PureDataflowExample
```

Kết quả minh họa:

```text
Decision[orderId=O-101, totalCents=7500, approved=true]
```

```mermaid
flowchart LR
    ORDER["Order bất biến"] --> PRICE["subtotalCents: thuần"]
    ORDER --> RISK["acceptableRisk: thuần"]
    ORDER --> DECIDE["decide: thuần"]
    PRICE --> DECIDE
    RISK --> DECIDE
    DECIDE --> SINK["println: side effect"]
```

Những điểm cần chú ý:

1. Hai lời gọi `supplyAsync` có thể được executor lập lịch theo thứ tự khác nhau; điều đó không làm thay đổi kết quả của các hàm thuần.
2. `thenCombine` chỉ kết hợp sau khi cả hai future hoàn tất thành công. Hàm kết hợp không cần biết nhánh nào hoàn thành trước.
3. `thenAccept` không trả một giá trị nghiệp vụ mới; nó thực hiện side effect `println` tại biên đồ thị. Trong ví dụ này sink chỉ được nối một lần; khi mở rộng thành hệ thống phát lại hay retry, cần thiết kế việc ghi trùng riêng.
4. Nếu `subtotalCents` ném ngoại lệ, đường xử lý thành công không xuất kết quả. Trong sản phẩm thật, phải định nghĩa nhánh lỗi, retry và hủy công việc liên quan.
5. Bất biến của `record` là bất biến ở các field tham chiếu, không tự tạo bản sao sâu của mọi object; ở đây chỉ dùng `String` và primitive nên dễ kiểm soát.

Ví dụ phục vụ việc minh họa **phụ thuộc và ngữ nghĩa**. Với phép tính rất nhỏ, dùng hai thread thường tốn kém hơn thực hiện trực tiếp. Mục đích của `CompletableFuture` là kết hợp các tác vụ bất đồng bộ có ý nghĩa, đặc biệt khi có I/O hoặc công việc đủ lớn; việc dùng future không tự bảo đảm song song hiệu quả.

## 7. Khi side effect bị lặp lại: retry, replay và idempotency

Trong mạng xử lý thực tế, một tác vụ có thể bị chạy lại vì timeout, worker chết, cân bằng lại partition, khôi phục checkpoint hoặc phát lại thông điệp. Với nút thuần, tính lại chỉ tốn thêm tài nguyên. Với sink, chạy lại có thể gây hậu quả nghiệp vụ.

Giả sử hệ thống nhận lệnh thanh toán `P-502`:

```mermaid
sequenceDiagram
    participant P as Processor
    participant S as Payment service
    P->>S: charge(P-502, 100000)
    S->>S: Ghi nhận thanh toán
    S--xP: Phản hồi bị mất
    Note over P: Timeout: không biết phía S đã thành công chưa
    P->>S: Retry charge(P-502, 100000)
```

Nếu service không hỗ trợ nhận diện lần gọi lặp, giao dịch có thể bị thu tiền hai lần. Điểm khó là **không thể suy ra tác vụ thất bại ở server chỉ vì client không nhận được phản hồi**.

### 7.1. Ba chính sách truyền/hoàn tất thường gặp

| Chính sách | Ý nghĩa đơn giản | Đánh đổi |
| --- | --- | --- |
| **At-most-once** | Một thao tác có thể bị bỏ lỡ, nhưng không cố phát lại để đảm bảo nhận | Có thể mất dữ liệu/tác vụ |
| **At-least-once** | Hệ thống có thể thực hiện lại để tăng cơ hội xử lý thành công | Có thể thấy bản sao hoặc thực hiện side effect nhiều lần |
| **Exactly-once effect** | Tác động nghiệp vụ cuối được áp dụng đúng một lần trong phạm vi đã định nghĩa | Cần phối hợp checkpoint, transaction, idempotency và phạm vi sink cụ thể |

Không thể kết luận toàn hệ thống có **exactly-once** chỉ vì dùng DAG, `CompletableFuture`, Reactive Streams hay một broker có chế độ giao nhận nhất định. Bảo đảm end-to-end còn tùy nguồn, trạng thái, sink và ranh giới giao dịch.

### 7.2. Thiết kế sink lũy đẳng

Các phương án phổ biến:

- **Idempotency key:** gửi `paymentId` hoặc `operationId` ổn định. Bên nhận ghi nhớ khóa này và trả cùng kết quả nghiệp vụ cho yêu cầu lặp trong phạm vi hỗ trợ.
- **Unique constraint + transaction:** tạo bản ghi kết quả kèm khóa duy nhất; nếu đã tồn tại thì lấy lại kết quả thay vì tạo thêm bản ghi.
- **Upsert có điều kiện:** thay đổi trạng thái có kiểm tra phiên bản hoặc điều kiện chuyển trạng thái hợp lệ.
- **Transactional outbox:** khi cập nhật trạng thái nghiệp vụ, đồng thời ghi bản ghi sự kiện vào outbox trong cùng một giao dịch database; một publisher riêng đọc outbox để phát. Publisher vẫn có thể phát lặp, nên consumer cần dedup/idempotency.
- **Transactional sink/checkpoint tương thích:** khi công nghệ hỗ trợ, phối hợp việc xác nhận tiến độ xử lý với commit kết quả để khôi phục nhất quán trong phạm vi được bảo đảm.

Lưu ý, `SET status = 'PAID'` nhiều lần có thể cho **trạng thái cuối** giống nhau, nhưng nếu mỗi lần đồng thời kích hoạt gửi email thì *toàn bộ quy trình* chưa lũy đẳng. Cần xác định **ranh giới quan sát** của tính lũy đẳng, không chỉ một trường trong database.

### 7.3. Đặt retry ở đâu?

Retry cho hàm thuần thường đơn giản vì không có tác dụng phụ. Retry với I/O nên có giới hạn, backoff, phân loại lỗi tạm thời/vĩnh viễn, timeout và khóa idempotency. Nếu một tác vụ vừa **ghi database** vừa **phát thông điệp**, retry giữa hai bước có thể tạo trạng thái lệch. Khi đó cần outbox, giao dịch hoặc cơ chế bù trừ tùy mô hình nghiệp vụ.

Điều kiện kiểm thử quan trọng là lỗi xảy ra **ngay sau khi sink đã thành công nhưng trước khi processor ghi nhận thành công**. Đây là cửa sổ dễ làm phát sinh bản sao nhất.

## 8. Tính xác định trong Reactive Streams và hệ thống phân tán

Trong Reactive Streams, `Publisher` phát nhiều phần tử; `Subscriber` sử dụng `Subscription.request(n)` để yêu cầu một lượng dữ liệu phù hợp năng lực xử lý. **Backpressure** giúp hạn chế việc nguồn đẩy quá nhiều phần tử vào phần tiêu thụ, nhưng nó **không quyết định** giá trị của hàm map, thứ tự của merge đa nguồn hoặc tính lũy đẳng của sink.

Ví dụ pipeline logic:

```mermaid
flowchart LR
    SOURCE["Publisher<Order>"] --> VALIDATE["filter: kiểm tra"]
    VALIDATE --> MAP["map: tính toán thuần"]
    MAP --> GROUP["aggregate theo orderId"]
    GROUP --> SINK["Subscriber: lưu kết quả"]
    SINK -.->|"request(n)"| SOURCE
```

Sơ đồ mũi tên `request(n)` chỉ là cách minh họa **demand phản hồi theo chuỗi subscription**, không có nghĩa một subscriber luôn gọi trực tiếp về source xuyên qua mọi operator. Từng operator trung gian phải truyền hoặc điều chỉnh demand theo hợp đồng thực thi; `java.util.concurrent.Flow` cung cấp các giao diện cơ bản, còn toán tử `filter/map/group` cụ thể cần thư viện hoặc hiện thực bổ sung.

Các tình huống cần định nghĩa ngữ nghĩa rõ:

| Tình huống | Câu hỏi về tính xác định | Cách tiếp cận |
| --- | --- | --- |
| `map` chạy nhiều luồng | Mỗi phần tử có cùng kết quả không? | Hàm thuần, dữ liệu đầu vào bất biến |
| `merge` từ nhiều nguồn | Thứ tự kết quả có ổn định không? | Nếu cần thứ tự, dùng khóa và chính sách sắp xếp/tái thứ tự |
| `flatMap` gọi API | Phần tử đến trễ có thay đổi thứ tự không? | Giới hạn đồng thời, mô hình hóa kết quả cùng ID, chọn toán tử bảo toàn thứ tự khi cần |
| `window` theo thời gian | Sự kiện đến trễ được tính vào cửa sổ nào? | Event time, watermark, quy tắc late data rõ ràng |
| `aggregate` theo khóa | Các cập nhật cùng khóa có đúng thứ tự không? | Partition theo khóa, tuần tự hóa cập nhật hoặc dùng quy tắc giao hoán |
| Sink có retry | Có lưu/gửi cùng bản ghi nhiều lần không? | Idempotency, checkpoint và giao dịch phù hợp |

### 8.1. Thời gian sự kiện và khả năng tái lập

Hai sự kiện có `eventTime` lần lượt 10:00:02 và 10:00:01 có thể đến theo thứ tự ngược nếu mạng chậm. Nếu tính cửa sổ theo **processing time**, chúng có thể rơi vào các cửa sổ khác nhau khi chạy lại. Nếu tính theo **event time** với timestamp trong dữ liệu, kết quả có thể nhất quán hơn, nhưng vẫn phải thống nhất watermark, giới hạn dữ liệu trễ, chính sách cập nhật kết quả đã phát và cách hồi phục trạng thái.

Trong hệ thống phân tán, không nên suy ra **thứ tự toàn cục** từ thứ tự nhận ở một worker. Tính xác định có thể chỉ được bảo đảm **theo từng khóa hoặc partition**. Nếu cần đúng thứ tự trên toàn hệ thống, phải thiết kế cơ chế sắp thứ tự và chấp nhận chi phí/độ trễ kèm theo.

### 8.2. Checkpoint và replay

Một checkpoint dùng để khôi phục trạng thái operator và vị trí đọc dữ liệu ở một điểm nhất quán. Sau sự cố, engine có thể đọc lại một số sự kiện và tính lại. Nếu các nút tính toán là hàm thuần hoặc có quy tắc cập nhật trạng thái xác định, việc replay **dễ tái lập giá trị logic** hơn. Tuy vậy, để tác dụng phụ ở sink không bị lặp, cần xem sink có tham gia checkpoint, giao dịch hay hỗ trợ idempotency hay không.

## 9. Hướng dẫn thiết kế và kiểm thử

### 9.1. Mô tả hợp đồng ngữ nghĩa cho từng nút

Khi vẽ đồ thị, có thể ghi thêm bảng sau:

| Nút | Input rõ ràng | State/nguồn ẩn | Side effect | Chính sách khi retry |
| --- | --- | --- | --- | --- |
| `Normalize` | `RawOrder`, `schemaVersion` | Không | Không | Tính lại |
| `Price` | `ValidOrder`, `pricePolicyVersion` | Không | Không | Tính lại hoặc cache theo phiên bản |
| `Score` | `ValidOrder`, `modelVersion` | Không nếu model là snapshot | Không | Tính lại với cùng model |
| `Aggregate` | Sự kiện theo `orderId` | State theo khóa | Ghi state nội bộ | Replay từ checkpoint, dedup theo yêu cầu |
| `Persist` | `Decision`, `operationId` | Database | Ghi database | Unique key/transaction |
| `Publish` | `DecisionSaved` | Broker | Phát sự kiện | Outbox + consumer idempotent |

Những câu hỏi nên trả lời cho mỗi node: **đầu vào đã mô tả đủ chưa; nó có sửa dữ liệu chia sẻ không; chạy lại có khác kết quả hoặc tạo hiệu ứng lặp không; có cần bảo toàn thứ tự theo khóa không; điều gì xảy ra nếu lỗi giữa chừng?**

### 9.2. Chiến lược kiểm thử có giá trị

1. **Unit test hàm thuần:** dùng nhiều bộ dữ liệu, bao gồm giá trị biên, số âm, tràn số và các phiên bản chính sách; kỳ vọng kết quả cố định.
2. **Test thay đổi thứ tự:** hoàn thành hai future độc lập theo thứ tự ngược nhau, kiểm tra quyết định logic vẫn tương đương nếu hợp đồng không yêu cầu thứ tự.
3. **Test dữ liệu bất biến:** xác minh một nhánh không thể thay đổi dữ liệu của nhánh khác, đặc biệt với collection hoặc đối tượng lồng nhau.
4. **Test replay/duplicate:** gửi cùng sự kiện hai lần, xác nhận hiệu ứng nghiệp vụ theo idempotency key không bị nhân đôi.
5. **Test lỗi tại biên:** mô phỏng sink đã commit nhưng phản hồi bị mất; bảo đảm retry không làm phát sinh thanh toán thứ hai.
6. **Test sự kiện đến trễ:** thay đổi thứ tự các sự kiện cùng khóa, áp dụng chính sách event-time và kiểm tra kết quả dự kiến.
7. **Test tải và backpressure:** đo queue depth, tốc độ nhập/xử lý và thời gian chờ; phát hiện tồn đọng tăng vô hạn hoặc retry gây bão yêu cầu.

Không nhất thiết ép **thứ tự luồng chạy** giống nhau giữa các lần test. Hãy xác định điều gì thực sự phải ổn định: giá trị, thứ tự theo khóa, số hiệu ứng bên ngoài hoặc trạng thái sau khi khôi phục.

## 10. Bài tập thực hành

### Bài 1: phân loại hàm

Cho các đoạn xử lý sau:

```java
static int f(int x) { return x * x; }

static long g(long cents) {
    return cents + java.time.Instant.now().getEpochSecond();
}

static int h(java.util.concurrent.atomic.AtomicInteger counter) {
    return counter.incrementAndGet();
}

static String k(String orderId, int score) {
    return orderId + ":" + (score < 50 ? "OK" : "REVIEW");
}
```

Hãy xác định nút nào là hàm thuần, nút nào không, và nêu lý do. Với các nút không thuần, hãy đề xuất cách thiết kế lại để dễ tái lập kết quả.

### Bài 2: lịch thực thi và tính xác định

Hai nút thuần `A(x) = x + 10` và `B(x) = x × 2` đều nhận `x = 5` và được kết hợp bằng `max(A(x), B(x))`.

1. Nếu `B` hoàn tất trước `A`, kết quả cuối có khác không?
2. Nếu đổi `max` thành “lấy kết quả của nút hoàn thành đầu tiên”, tính xác định có còn được bảo đảm không?
3. Nếu thay kết quả số nguyên bằng tổng `double` nhiều nhánh, cần lưu ý điều gì khi đổi cách phân nhóm phép cộng?

### Bài 3: retry một sink

Processor lưu đơn `O-700` rồi phát thông điệp `OrderApproved`. Database commit thành công, nhưng processor bị ngắt trước khi gửi sự kiện.

1. Nếu retry toàn bộ bước bằng cách ghi và gửi lại, có những nguy cơ gì?
2. Hãy nêu cách dùng **transactional outbox** và **idempotency key** để thu hẹp nguy cơ.
3. Vì sao đặt một hàm thuần trước `Persist` không tự khắc phục được vấn đề này?

### Đáp án tham khảo

- **Bài 1:** `f` và `k` thuần. `g` đọc đồng hồ nên cùng `cents` có thể cho kết quả khác; nên đưa thời điểm vào tham số. `h` sửa `counter` bên ngoài và có kết quả phụ thuộc trạng thái; có thể thay bằng `nextCount(currentCount)` trả trạng thái mới rồi quản lý cập nhật ở một operator có trạng thái rõ ràng.
- **Bài 2:** `A(5) = 15`, `B(5) = 10`, nên `max = 15` bất kể nhánh nào hoàn tất trước. Nếu chọn kết quả “xong đầu tiên”, kết quả phụ thuộc lịch thực thi và có thể là `15` hoặc `10`. Cộng số thực dấu phẩy động có thể đổi kết quả do làm tròn khi thay nhóm/thứ tự; cần chiến lược tổng hợp phù hợp yêu cầu.
- **Bài 3:** Có thể ghi trùng đơn hoặc phát trùng sự kiện, hoặc phát thiếu sự kiện nếu dừng giữa các bước. Dùng giao dịch database ghi trạng thái đơn **và** bản ghi outbox, rồi một publisher đọc outbox để phát; consumer dedup theo ID sự kiện, và thao tác ghi đơn dùng khóa duy nhất. Hàm thuần chỉ làm phép tính dễ chạy lại, không thay thế sự phối hợp nhất quán giữa các side effect.

## Tổng kết

Trong dataflow, **hàm thuần** biến đầu vào thành kết quả mà không thay đổi môi trường, nhờ đó dễ ghép nhánh, lập lịch, cache, kiểm thử và tính lại. **Tác dụng phụ** vẫn cần thiết ở nguồn, sink và operator có trạng thái, nhưng phải được khai báo rõ và được bảo vệ khi retry hoặc replay. **Tính xác định của toàn đồ thị** đòi hỏi nhiều hơn hàm thuần tại từng nút: cần cố định đầu vào và phiên bản chính sách, bảo toàn đúng phụ thuộc và thứ tự cần thiết, kiểm soát phép tổng hợp, quản lý trạng thái và xác định phạm vi các hiệu ứng bên ngoài. Những nguyên tắc này là nền tảng để xây pipeline tin cậy bằng `CompletableFuture`, Reactive Streams và các engine dataflow phân tán.
