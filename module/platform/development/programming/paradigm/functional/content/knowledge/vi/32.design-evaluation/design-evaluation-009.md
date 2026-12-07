# Tự đánh giá bằng mô hình rõ ràng, kiểm thử và số liệu thực thi

## Mục tiêu học tập

Một thiết kế phần mềm có thể **trông hợp lý**, sử dụng hàm thuần, dữ liệu bất biến và các phép hợp thành thanh lịch, nhưng vẫn sai ở biên số học, khó thay đổi với đội ngũ đang vận hành hoặc chậm khi chạy trên dữ liệu thực. Ngược lại, một vòng lặp đơn giản có thể dễ kiểm chứng, dễ debug và hoàn toàn thuần theo nghĩa không sửa trạng thái quan sát được.

Vì vậy, trong chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**, câu hỏi không nên chỉ là *“Mã đã functional đủ chưa?”* mà phải là:

> **Mô hình đang thể hiện điều gì? Kiểm thử chứng minh được những hợp đồng nào? Số liệu thực thi trong điều kiện đại diện nói gì? Và quyết định thiết kế nào còn hợp lý sau khi xét cả ba loại bằng chứng?**

Bài này hướng dẫn tự đánh giá một thiết kế theo chu trình **mô hình → giả thuyết → phép kiểm tra → số liệu → quyết định có ghi nhận → đánh giá lại**. Ta dùng một tình huống tính báo giá để so sánh các triển khai thuần: dùng vòng lặp có biến cục bộ và dùng Java Stream. Mục tiêu **không phải chứng minh Stream luôn tốt hơn** hoặc “functional luôn nhanh hơn”, mà là học cách chọn giải pháp bằng lập luận có thể kiểm chứng.

Sau bài học, bạn có thể:

1. Viết mô hình đầu vào, đầu ra, bất biến và các điều kiện biên của một quyết định nghiệp vụ.
2. Phân biệt **tính đúng đắn bắt buộc** với **thuộc tính chất lượng có thể đánh đổi** như tốc độ, độ dễ đọc và chi phí sửa đổi.
3. Làm rõ dữ liệu bất biến, quyền sở hữu đối tượng, nguồn thời gian/ngẫu nhiên, tác dụng phụ và ranh giới I/O.
4. Đề xuất ít nhất hai phương án có **cùng semantics** trước khi so sánh.
5. Xây oracle độc lập, ca biên, kiểm thử thuộc tính và kiểm thử hồi quy cho các phương án.
6. Dùng kiểm thử khác biệt (*differential testing*) mà không nhầm sự đồng thuận của hai implementation là bằng chứng chúng đều đúng.
7. Thiết kế benchmark Java với warmup, forks, số liệu độ biến thiên và công việc không bị JVM loại bỏ.
8. Diễn giải latency, throughput, CPU, allocation và GC theo workload thay vì suy luận từ cú pháp.
9. Đánh giá khả năng bảo trì của nhóm, độ phức tạp abstraction và rủi ro vận hành.
10. Lập **decision record** nêu tiêu chí, bằng chứng, giả định, đánh đổi và điều kiện đánh giá lại.
11. Xác định các trường hợp phải **dừng chọn phương án** vì hợp đồng hoặc tính đúng chưa đạt.
12. Tự áp dụng khung này cho pure core, collection transformation, reduce, concurrency, Functor/Monad và hệ thống có hiệu ứng.

> **Ngôn ngữ và phạm vi:** Ví dụ dùng **Java 17+**. Một chương trình đầy đủ có thể chạy không cần thư viện ngoài; ví dụ JMH là mã benchmark riêng và cần dependency/harness tương ứng. Những bảng thời gian hoặc điểm số được ghi rõ **giả định** chỉ để thực hành tính toán; bài học **không cung cấp số đo thật trên máy của bạn**. Không thực hiện Content QA thay cho STEP 6.

## 1. Ba loại bằng chứng và một quyết định có trách nhiệm

Tự đánh giá thiết kế không phải một lần review bằng cảm giác. Ba nguồn bằng chứng bổ sung nhau:

| Nguồn | Câu hỏi | Bằng chứng có thể thu |
| --- | --- | --- |
| **Mô hình rõ ràng** | Hành vi nào đúng? Dữ liệu và tác dụng phụ đi đâu? | Kiểu dữ liệu, invariant, state transition, sơ đồ |
| **Kiểm thử** | Với ca điển hình và ca biên, implementation giữ hợp đồng không? | Expected độc lập, test results, counterexamples |
| **Số liệu thực thi** | Trên workload thật, giải pháp tốn bao nhiêu thời gian/tài nguyên? | JMH, profile, latency, throughput, allocation, GC |

Cả ba vẫn cần **ngữ cảnh quyết định**: đội ngũ sẽ bảo trì, giới hạn hạ tầng, SLA, rủi ro thay đổi, dữ liệu nhạy cảm và chi phí của giải pháp.

### 1.1. Vì sao không chỉ dựa vào test?

Một bộ test có thể pass nhưng không bao phủ số tiền lớn nhất, xử lý đồng thời hoặc lỗi thời gian. Ngoài ra, một thiết kế có thể chính xác mà không đáp ứng latency yêu cầu.

### 1.2. Vì sao không chỉ dựa vào benchmark?

Benchmark có thể chứng minh một phép tính chạy nhanh hơn **trong một môi trường đo**, nhưng không cho biết liệu kết quả có đúng hay có mất dữ liệu khi truy cập cạnh tranh. Tối ưu hóa kết quả sai là một thất bại của thiết kế.

### 1.3. Vì sao mô hình chưa đủ?

Một mô hình `Order → Quote` có thể đẹp và nhất quán về kiểu, nhưng nếu số học `long` tràn hoặc runtime phân bổ bộ nhớ vượt ngân sách, thiết kế vẫn không phù hợp. Mô hình cần được **chạy qua các phép thử và đo đạc**.

### 1.4. Nguyên tắc cổng chất lượng

Trước khi chấm điểm tốc độ hoặc độ dễ đọc, bắt buộc vượt qua các **cổng (hard gates)**:

- Phù hợp đặc tả và luật nghiệp vụ.
- Không vi phạm quyền riêng tư, bảo mật hoặc yêu cầu an toàn liên quan.
- Không sửa input nếu hợp đồng hứa bất biến.
- Có chính sách lỗi và xử lý overflow rõ.
- Phù hợp yêu cầu transaction/idempotency nếu có I/O.
- Có bằng chứng kiểm thử tối thiểu cho những đường quan trọng.

**Một phương án sai nghiệp vụ không được “bù điểm” bằng việc chạy nhanh.**

## 2. Bắt đầu bằng câu hỏi thiết kế, không bằng sở thích cú pháp

Giả sử một dịch vụ phải tính báo giá từ các dòng hàng:

```text
Order
  id
  lines: [LineItem(sku, unitPriceCents, quantity), ...]
Policy
  discountPercent

Quote
  orderId
  grossCents
  discountCents
  payableCents
```

Một yêu cầu minh họa:

```text
BOOK: 2 × 12.000 cent = 24.000 cent
PEN:  1 ×  6.000 cent =  6.000 cent
Giảm giá: 10%

gross    = 30.000 cent
discount = floor(30.000 × 10 / 100) = 3.000 cent
payable  = 27.000 cent
```

Hai ứng viên:

- **Phương án A — vòng lặp thuần:** tích lũy `gross` qua biến local, không sửa input.
- **Phương án B — Stream thuần:** biến đổi từng dòng thành tiền rồi `reduce` theo phép cộng có kiểm tra overflow.

Cả hai dùng **cùng hàm kiểm tra input** và **cùng hàm hoàn tất báo giá**, để thí nghiệm không vô tình so sánh hai quy tắc khác nhau.

### 2.1. Viết câu hỏi thành giả thuyết có thể bác bỏ

Không viết:

> Stream hiện đại nên bảo trì tốt hơn.

Thay bằng các giả thuyết kiểm chứng được:

- **H1:** Hai phương án trả cùng `Outcome` trên miền input hợp lệ và sai đã định nghĩa.
- **H2:** Không phương án nào sửa `Order` hoặc `LineItem` của caller.
- **H3:** Với số dòng nhỏ, độ chênh thời gian có thể không đáng kể hoặc overhead Stream lớn hơn.
- **H4:** Khi tính toán mỗi dòng tăng độ phức tạp, tương quan thời gian có thể thay đổi.
- **H5:** Thành viên nhóm có thể định vị lỗi và thêm quy tắc mới với chi phí thấp ở ít nhất một phương án.

H1/H2 liên quan tính đúng; H3/H4 cần **benchmark**; H5 cần hoạt động đọc/sửa/debug có tiêu chí, không suy ra từ cú pháp.

## 3. Mô hình đầu vào, đầu ra và miền giá trị

Một mô hình rõ phải chỉ ra cả **điều được chấp nhận** lẫn **điều bị từ chối**.

### 3.1. Giá trị đầu vào

```java
record LineItem(String sku, long unitPriceCents, int quantity) {}

record Order(String id, List<LineItem> lines) {}

record DiscountPolicy(int discountPercent) {}
```

Khi triển khai, cần thêm **defensive copy** cho collection và giới hạn null. Một `record` chỉ bất biến nông nếu component có object mutable.

### 3.2. Quy tắc hợp lệ

Trong bài:

- `id` và `sku` không rỗng hoặc toàn khoảng trắng.
- Một đơn có **ít nhất một dòng**.
- `quantity > 0` và `unitPriceCents ≥ 0`.
- `discountPercent` là số nguyên từ `0` đến `100`.
- Tất cả phép nhân/cộng tiền phải nằm trong miền biểu diễn của `long`.
- Tiền dùng **cent nguyên**, không dùng `double` làm tiền tổng quát.
- Chiết khấu được làm tròn **xuống** một lần trên tổng đơn.

Đối với hệ thống nhiều loại tiền, thuế, refund hoặc ngoại tệ, cần mở rộng mô hình. Không coi ví dụ một currency này là mô hình tài chính production.

### 3.3. Đầu ra và lỗi có kiểu

```java
enum ErrorCode {
    INVALID_ORDER,
    EMPTY_ORDER,
    INVALID_LINE,
    INVALID_POLICY,
    OVERFLOW
}

sealed interface Outcome permits Success, Failure {}

record Success(Quote quote) implements Outcome {}
record Failure(ErrorCode code) implements Outcome {}
```

Không dùng `null` để trộn các lỗi “đơn rỗng”, “sai giá” và “tràn số”. Khi lỗi có tên rõ, test và caller hiểu được lý do quyết định.

### 3.4. Tính toán phải tuân theo đơn vị

`unitPriceCents` và `payableCents` đều là cent; `quantity` là số lượng nguyên. Nếu trộn cent với đồng hoặc USD với VND, một phép cộng **đúng về cú pháp** vẫn có thể **sai về miền**. Trong sản phẩm, nên thêm value object `Money` với currency và conversion policy tường minh.

## 4. Viết invariant và quan hệ giữa các giá trị

Với báo giá thành công:

\[
gross = \sum_{i=1}^{n}(unitPriceCents_i \times quantity_i)
\]

\[
discount = \left\lfloor\frac{gross \times discountPercent}{100}\right\rfloor
\]

\[
payable = gross-discount
\]

Trong miền giá trị hợp lệ và không overflow:

\[
0 \le discount \le gross,\qquad 0 \le payable \le gross
\]

Đối với đơn giá không âm, tăng số lượng một dòng (vẫn trong miền hợp lệ) **không thể làm gross giảm**. Tuy nhiên, payable có thể có bước nhảy theo quy tắc làm tròn; không suy ra công thức tuyến tính tuyệt đối cho mọi phép làm tròn.

### 4.1. Kiểm soát overflow là một phần hợp đồng

```java
long lineTotal = Math.multiplyExact(
    item.unitPriceCents(),
    (long) item.quantity()
);

long gross = Math.addExact(previousGross, lineTotal);
```

Nếu `Math.multiplyExact` hoặc `Math.addExact` ném `ArithmeticException`, implementation trả `Failure(OVERFLOW)` theo chính sách của bài.

Một biến thể có thể dùng `BigInteger` để hỗ trợ miền lớn hơn; đó là **phương án thiết kế khác** cần đánh giá chi phí và yêu cầu tương ứng.

### 4.2. Cẩn thận với thứ tự làm tròn

Giảm `10%` mỗi dòng rồi cộng có thể khác với cộng gross trước, sau đó giảm `10%` một lần:

```text
Dòng A = 5 cent
Dòng B = 5 cent

Giảm mỗi dòng:
floor(5×10/100) + floor(5×10/100) = 0

Giảm trên tổng:
floor((5+5)×10/100) = 1
```

Chỉ lựa chọn thứ hai đúng với **hợp đồng đã nêu trong bài**. Nếu hai phương án so sánh sử dụng hai cách làm tròn khác nhau, chúng không còn cùng semantics.

### 4.3. Tiền điều kiện cho property tests

Một property như `payable + discount == gross` chỉ áp dụng khi `Outcome` là `Success` và các giá trị ở miền hợp lệ. Nếu input invalid hoặc overflow, expected là `Failure`; không áp dụng property số học lên những giá trị không tồn tại.

## 5. Vẽ luồng dữ liệu và ranh giới hiệu ứng

Thiết kế pure core có thể biểu diễn:

```mermaid
flowchart TD
    A["Order + DiscountPolicy bất biến"] --> B["Validate miền dữ liệu"]
    B --> C{"Hợp lệ?"}
    C -->|Không| E["Failure(ErrorCode)"]
    C -->|Có| D["Tính gross từ từng LineItem"]
    D --> F["Kiểm tra overflow"]
    F --> G["Tính discount và payable"]
    G --> H["Success(Quote)"]
```

Một service thật cần lấy đơn và chính sách từ DB, clock hoặc API bên ngoài. Những thao tác đó đặt ở lớp ngoài:

```mermaid
flowchart TD
    R["HTTP request / Scheduled job"] --> S["Imperative shell"]
    S --> L["Load dữ liệu + snapshot policy"]
    L --> P["Pure core: quote(order, policy)"]
    P --> Q["Success / Failure dữ liệu"]
    Q --> W["Shell: log / persist / response"]
```

### 5.1. Tính thuần phụ thuộc toàn bộ đường gọi

```java
orders.stream()
    .map(order -> {
        auditRepository.save(order.id());
        return calculate(order);
    })
    .toList();
```

Dù có `stream().map`, callback ghi DB. Toàn bộ phép tính có tác dụng phụ, khó kiểm thử và có thể thay đổi số lần/đường đi hiệu ứng khi pipeline đổi.

### 5.2. Mutation local không nhất thiết làm hàm impure

```java
long sum = 0L;

for (LineItem item : order.lines()) {
    sum = Math.addExact(sum, calculateLineTotal(item));
}
```

Biến `sum` được tạo cho lời gọi hiện tại, không bị chia sẻ hay rò rỉ. Nếu không sửa input hoặc state ngoài, đây có thể là **chi tiết hiện thực của một phép tính thuần**.

### 5.3. Hợp đồng ranh giới phải được ghi rõ

Đối với một order do caller giữ, cần xác định:

- `Order.lines()` có defensive copy hay không?
- `LineItem` có object lồng mutable không?
- Core có gọi clock, random hoặc logger không?
- Core có phụ thuộc cache global không?
- Có tạo object result mới nhưng vẫn giữ alias mutable của input không?

Một sơ đồ đẹp không ngăn được hiệu ứng ẩn; phải kiểm tra implementation và cách dữ liệu được tạo.

## 6. Xác định những quyết định đánh đổi được và những điều không thể đánh đổi

Trước khi tạo rubric, chia tiêu chí thành hai lớp.

### 6.1. Cổng bắt buộc

| Cổng | Điều kiện ví dụ |
| --- | --- |
| Chính xác | Đơn ví dụ tính `30.000/3.000/27.000` |
| Miền số | Không âm thầm overflow `long` |
| Lỗi có nghĩa | Input sai nhận đúng `ErrorCode` |
| Non-interference | Không sửa input/alias của caller |
| Bảo mật | Không vô tình log dữ liệu nhạy cảm |
| Phù hợp cấu trúc hệ thống | Không đưa DB/I/O vào pure core |
| Tương đương | Hai phương án giữ cùng hợp đồng làm tròn |

Mỗi phương án **phải qua cổng** trước khi xét hiệu năng.

### 6.2. Tiêu chí có thể đánh đổi

- Khả năng đọc của nhóm.
- Chi phí đổi quy tắc.
- Chi phí học abstraction mới.
- Latency một lần tính.
- Throughput ở tải đại diện.
- Allocation rate và GC.
- Độ phức tạp triển khai.
- Sự dễ dàng của debugger và stack trace.
- Khả năng tái sử dụng / composition.
- Chi phí migration và rollback.

Không gán điểm cho tất cả như thể cùng đơn vị đo. Một số phải đo, một số dựa vào nhiệm vụ review cụ thể, một số là đánh giá rủi ro có giải trình.

## 7. Ba phương án thiết kế đáng so sánh

### 7.1. A — Pure loop

```java
long gross = 0L;

for (LineItem item : order.lines()) {
    long lineTotal = Math.multiplyExact(
        item.unitPriceCents(),
        (long) item.quantity()
    );

    gross = Math.addExact(gross, lineTotal);
}
```

Ưu điểm: ít abstraction, dễ đặt breakpoint, dễ giữ accumulator là biến local.

Hạn chế: nếu có nhiều bước transform tương tự, code vòng lặp có thể lặp lại; khi logic gộp phức tạp phải kiểm soát state cẩn thận.

### 7.2. B — Pure Stream

```java
long gross = order.lines().stream()
    .mapToLong(item -> Math.multiplyExact(
        item.unitPriceCents(),
        (long) item.quantity()
    ))
    .reduce(0L, Math::addExact);
```

Ưu điểm: cho thấy rõ “mỗi dòng thành tổng dòng → gộp các tổng”; hợp thành với thao tác collection quen thuộc.

Hạn chế: đối với người mới, callback và terminal operation có thể khó debug hơn vòng lặp; Stream có overhead tùy workload.

### 7.3. C — Trừu tượng Result/State sâu hơn

Có thể xây pipeline `Result`/`flatMap` để biểu diễn validation nhiều bước và xử lý lỗi. Cách đó hữu ích nếu nghiệp vụ có **nhiều thao tác dạng `A → Result<B,E>`** và đội ngũ đã có thư viện đáng tin cậy.

Nhưng với đúng một phép tính tổng, tạo một monad framework riêng có thể chỉ làm tăng file, generic type và thời gian debug. **Không chấm C cao hơn chỉ vì mang tên Functor/Monad.**

### 7.4. Cùng một hợp đồng mới được so hiệu năng

Không benchmark A khi A trả danh sách và B khi B trả tổng; không cho A xác thực input nhưng B bỏ qua validation; không tính discount từng dòng ở một phương án và trên tổng ở phương án kia.

Các ví dụ code trong mục 19 cố tình dùng chung `validate` và `finish` để đối chiếu **cách cộng tổng** mà không thay đổi semantics.

## 8. Thiết kế oracle độc lập trước khi triển khai

**Oracle** là nguồn expected không phụ thuộc vào code đang được kiểm tra. Một oracle yếu có thể sao chép cùng bug.

Ví dụ đúng:

```text
Order: BOOK (12.000×2), PEN (6.000×1)
Policy: 10%

Expected = Success(
    Quote("ord-1", 30_000, 3_000, 27_000)
)
```

Đây là expected được tính tay, không cần chạy vòng lặp hay Stream để tạo nó.

### 8.1. Tránh một oracle có cùng lỗi

```java
Outcome expected = quoteWithLoop(order, policy);
Outcome actual = quoteWithStream(order, policy);

assertEquals(expected, actual);
```

Nếu hai phương án cùng tính giảm giá theo dòng thay vì trên gross, test trên vẫn pass. **Differential testing không thay oracle độc lập.**

### 8.2. Chọn ca nhỏ đủ dễ tính tay

Một bộ mẫu hữu ích:

| Input | Expected |
| --- | --- |
| Một dòng `10.000×1`, giảm 0% | Gross 10.000, discount 0, payable 10.000 |
| Một dòng `10.000×1`, giảm 100% | Gross 10.000, discount 10.000, payable 0 |
| Hai dòng `5×1`, giảm 10% | Gross 10, discount 1, payable 9 |
| Một dòng `0×2`, giảm 10% | Gross 0, discount 0, payable 0 |
| Hai dòng 12.000×2 và 6.000×1, giảm 10% | Gross 30.000, discount 3.000, payable 27.000 |

Các ca này phát hiện bug làm tròn, tính số lượng, giảm giá và trường hợp 0.

### 8.3. Cùng input không có nghĩa cùng object identity

Hai implementation có thể trả hai `Quote` record khác tham chiếu nhưng **bằng nhau theo `equals`**. Trong đánh giá mô hình giá trị, so kết quả theo nội dung thích hợp; không ép hai hàm cấp phát cùng một object vật lý.

## 9. Kiểm thử điểm biên và vùng lỗi

Một lỗi thường xuất hiện ở **ranh giới hợp đồng**, không ở trung điểm thông thường.

### 9.1. Bảng biên theo chiều input

| Chiều | Ca biên | Kết quả mong đợi |
| --- | --- | --- |
| Order ID | `""`, khoảng trắng | `INVALID_ORDER` |
| Số dòng | 0 | `EMPTY_ORDER` |
| SKU | `""` hoặc khoảng trắng | `INVALID_LINE` |
| Quantity | 0, âm | `INVALID_LINE` |
| Unit price | Âm | `INVALID_LINE` |
| Discount | -1, 101 | `INVALID_POLICY` |
| Discount | 0, 100 | Thành công nếu dữ liệu còn lại hợp lệ |
| Phép nhân dòng | `Long.MAX_VALUE × 2` | `OVERFLOW` |
| Tổng nhiều dòng | `Long.MAX_VALUE + 1` | `OVERFLOW` |
| Phép nhân giảm giá | Gross lớn × 100 | `OVERFLOW` theo chính sách intermediate exact |
| Dòng giá 0 | `0 × 1` | Thành công, không tự bỏ dòng |

### 9.2. Đặt thứ tự validation có chủ ý

Ví dụ đơn rỗng đồng thời policy sai. Hàm nên trả lỗi nào? Trong chương trình mẫu, thứ tự là:

```text
INVALID_ORDER → EMPTY_ORDER → INVALID_POLICY → INVALID_LINE
```

nếu nhiều lỗi xảy ra cùng lúc. Nếu API cần tích lũy mọi lỗi thay vì dừng lỗi đầu tiên, phải **thiết kế một kiểu kết quả khác**, không tự thay đổi hợp đồng trong lúc refactor.

### 9.3. Overflow của trung gian có thể khác overflow kết quả

Nếu `gross = Long.MAX_VALUE` và discount 10%, phép `gross × 10` tràn dù giá trị toán học của discount cuối có thể biểu diễn. Mẫu dùng `Math.multiplyExact` nên trả `OVERFLOW`.

Thiết kế khác có thể chia trước nhân sau, dùng `BigInteger` hoặc kiểu decimal chính xác để hỗ trợ miền lớn hơn. **So sánh các phương án chỉ công bằng nếu chính sách số học được thống nhất**.

## 10. Property-based testing và luật biến đổi

Từ mô hình có thể suy ra tính chất cần kiểm tra trên nhiều input hợp lệ.

### 10.1. Các property của `Success`

```text
gross >= 0
discount >= 0
payable >= 0
discount <= gross
payable + discount == gross
```

Trong miền tính toán chính xác của ví dụ, các thuộc tính này phải giữ cho mọi `Quote` thành công.

### 10.2. Tính độc lập với cách nhóm tổng

Khi line totals không âm và gross nằm trong miền `long`, tổng có tính kết hợp về giá trị:

```text
sum(all lines)
    = sum(first chunk) + sum(second chunk)
```

với các phần chia liên tiếp. Nhưng cần chú ý `Math.addExact` là **phép tính có thể thất bại**. Tính tương đương chỉ được khẳng định cho miền bảo đảm **các tổng trung gian hợp lệ**, ví dụ mọi line total không âm và tổng chung không vượt `Long.MAX_VALUE`.

### 10.3. Property hoán vị

Nếu việc tính gross và giảm giá **không phụ thuộc thứ tự dòng**, hoán vị các dòng hợp lệ không làm đổi các trường số của `Quote`:

```text
quote([BOOK, PEN], p).payable
  = quote([PEN, BOOK], p).payable
```

Đây là một **metamorphic relation**: thay input theo một phép biến đổi có ngữ nghĩa rõ, rồi so kết quả phù hợp.

Không suy ra property này cho những domain có ưu đãi theo thứ tự, dãy giao dịch hoặc thứ tự thực hiện event.

### 10.4. Property chia/tổng và idempotence phải đúng miền

`sum(xs ++ ys) = sum(xs)+sum(ys)` áp dụng khi không overflow theo định nghĩa đã chọn. Nhưng `quote(xs ++ xs) = quote(xs)` **không phải** luật của báo giá vì hai lần cùng dòng sẽ làm gross tăng. Đừng gán tên luật FP mà không kiểm tra nội dung nghiệp vụ.

### 10.5. Property không thay expected thủ công

Hai hàm cùng sai theo một công thức nhưng vẫn có thể giữ `payable + discount == gross`. Vì vậy property-based testing là **bổ sung**, không thể thay toàn bộ các ca đã tính tay.

## 11. Differential testing, mutation testing và khả năng tái hiện

Khi có hai implementation tương đương, ta có thể kiểm tra:

```java
Outcome a = quoteWithLoop(order, policy);
Outcome b = quoteWithStream(order, policy);

if (!a.equals(b)) {
    throw new AssertionError("Phương án khác nhau");
}
```

Kiểu test này rất tốt khi refactor: nó tìm trường hợp hai đường không còn cùng hành vi.

### 11.1. Sinh input có seed

```java
Random random = new Random(2026L);
```

Sinh số dòng, đơn giá, số lượng và discount trong miền hợp lệ để kiểm tra nhiều trường hợp. Khi thất bại, ghi:

- Seed và vòng lặp.
- Input cụ thể.
- Outcome A, Outcome B.
- Expected tính tay nếu là ca oracle.
- Cấu hình runtime/test version nếu liên quan.

Dùng seed cố định giúp **tái hiện**; dùng generator đa dạng và các ca biên giúp **mở rộng độ bao phủ**.

### 11.2. Counterexample nhỏ có giá trị lớn

Nếu lỗi chỉ xảy ra khi gross = 10 cent và giảm 10%, rút từ input 200 dòng xuống hai dòng giá 5 cent sẽ làm rõ bug **giảm từng dòng thay vì giảm trên tổng**.

Framework property-based có thể hỗ trợ *shrinking*, nhưng phải giữ những constraint cần thiết như quantity dương và tổng nằm trong miền.

### 11.3. Mutation testing kiểm tra chất lượng test

Có thể chủ động tạo mutation:

- Đổi `quantity > 0` thành `quantity >= 0`.
- Đổi `Math.addExact` thành phép cộng thường.
- Tính discount trên từng dòng thay vì tổng.
- Xóa defensive copy.
- Đổi `percent > 100` thành `percent >= 100`.

Nếu test không phát hiện, có thể còn khoảng trống. **Mutation score không phải thước đo duy nhất của chất lượng**, vì còn phụ thuộc mutation operator và phạm vi quan trọng.

## 12. Kiểm thử bất biến, aliasing và non-interference

Một pure function không chỉ cần trả đúng số: nó phải không làm thay đổi dữ liệu mà caller có thể quan sát.

### 12.1. Defensive copy ở boundary

```java
record Order(String id, List<LineItem> lines) {
    Order {
        Objects.requireNonNull(id);
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` tạo list không cho phép sửa qua interface trả về và từ chối các phần tử null. Nó **không deep-copy từng phần tử**. Trong ví dụ, `LineItem` là record chỉ chứa `String` và primitive, nên phần tử ổn định theo giá trị.

### 12.2. Không mặc định record làm bất biến sâu

Nếu record chứa `List<MutableLine>`, caller có thể sửa `MutableLine` qua alias khác. Khi đó cần defensive copy đúng tầng hoặc thay bằng value object bất biến.

### 12.3. Test non-interference

```java
List<LineItem> external = new ArrayList<>(List.of(
    new LineItem("BOOK", 12_000, 2),
    new LineItem("PEN", 6_000, 1)
));

Order order = new Order("ord-1", external);
external.clear();

if (order.lines().size() != 2) {
    throw new AssertionError("Order không snapshot list");
}
```

Khi test `quoteWithLoop` và `quoteWithStream`, cũng kiểm tra `order.lines()` không đổi và các giá trị nội dung vẫn như trước.

### 12.4. Closure và callback có thể phá purity

Nếu mapper được truyền vào từ nơi khác và ghi log, cập nhật global hoặc đọc clock, một pipeline nhìn thuần có thể không còn thuần. Trong code cần review **đường gọi thực**, không chỉ nhìn chữ ký `Function<T,R>`.

## 13. Đánh giá lỗi và hiệu ứng ở cấp service

Một pure pricing core có thể chính xác, nhưng dịch vụ thực vẫn có:

- Repository đọc giá từ database.
- External pricing service.
- Clock hoặc configuration động.
- Cache.
- Ghi biên nhận.
- Gửi email hoặc event.
- Transaction và retry.

Các thành phần này thuộc **imperative shell** và cần kiểm tra ở cấp phù hợp.

### 13.1. Chia trách nhiệm bằng dữ liệu

```text
Shell: load snapshot Order + Policy
          ↓
Core: quote(Order, Policy) → Outcome
          ↓
Shell: persist / log / respond / outbox
```

Core nên trả **Outcome có kiểu**, không gọi `repository.save` hoặc `email.send` khi tính tổng.

### 13.2. Test lõi và test vỏ trả lời câu hỏi khác nhau

| Lớp test | Câu hỏi |
| --- | --- |
| Core unit test | Input này tính đúng fee và discount? |
| Shell unit test | Bị từ chối có dừng commit không? |
| DB integration test | Transaction rollback và unique constraint hoạt động đúng? |
| Concurrency test | Hai request ghi cùng phiên bản có bị mất cập nhật không? |
| Delivery integration test | Retry/outbox có quan sát và không làm mất intent? |
| Load test | Khi nhiều request đồng thời, SLA và tài nguyên thế nào? |

Không nên suy luận từ “pure core pass mọi unit tests” rằng transaction và delivery của hệ thống thật chắc chắn đúng.

### 13.3. Idempotency và snapshot

Nếu một request bị gửi lặp, chỉ dùng `Outcome.equals` không bảo đảm không ghi DB hai lần. Cần xử lý request ID, transaction và trạng thái đã commit tại shell. Chính sách replay cũng phải xác định chính xác **đọc lại kết quả cũ hay tính lại từ snapshot mới**.

### 13.4. Rủi ro không thể đánh đổi bằng vài mili giây

Nếu một phương án có khả năng charge hai lần hoặc làm lộ dữ liệu log, lợi ích tốc độ nhỏ không làm nó chấp nhận được. Những điều này thuộc **cổng bắt buộc**, không phải tiêu chí “hiệu năng so với tính đúng” để lấy điểm trung bình.

## 14. Chọn số liệu thực thi từ mục tiêu, không từ công cụ có sẵn

Cùng một thiết kế, các mục tiêu khác nhau cần số đo khác nhau.

| Mục tiêu | Số liệu nên quan sát |
| --- | --- |
| Tốc độ hàm tính báo giá | `ns/op` hoặc `µs/op` trong benchmark |
| Chi phí cấp phát | `B/op`, allocations, GC profile |
| Một job xử lý hàng triệu dòng | Thời gian hoàn tất, CPU và peak heap |
| Dịch vụ web dưới tải | Throughput, p50/p95/p99 latency, error rate |
| Giới hạn tài nguyên | CPU quota, memory peak, GC pause |
| Dễ sửa đổi | Thời gian hoàn thành thay đổi, lỗi hồi quy, mức phụ thuộc trợ giúp |
| Khả năng gỡ lỗi | Thời gian tái hiện/khoanh vùng sự cố có kiểm soát |

Không thể thay câu hỏi “có đáp ứng p95 của API?” bằng kết quả một microbenchmark `mapToLong`.

### 14.1. Đo có đơn vị và điều kiện

Không ghi:

```text
Stream nhanh hơn 23%.
```

nếu chưa biết nó được đo trên JDK nào, kích thước input nào, số lần lặp, warmup, độ biến thiên và workload ra sao.

Một kết quả đáng lưu phải kèm:

```text
environment: JDK vendor/version, flags, CPU quota, heap
workload   : N lines, percent distribution, object layout
measurement: tool, warmup, forks, iterations, unit
result     : average + error/variation hoặc percentile phù hợp
decision   : threshold và mục tiêu nghiệp vụ
```

### 14.2. Tính speedup

Nếu trên cùng một phép đo thời gian:

\[
speedup = \frac{T_{\text{baseline}}}{T_{\text{candidate}}}
\]

Giả sử **minh họa, không phải số đo thật**: baseline 10 ms, candidate 8 ms, thì speedup là `1,25×`. Đây chỉ là phép tính tỷ lệ; chưa biết mức biến động và tính đại diện.

### 14.3. Tốc độ và allocation có thể đánh đổi

Một phương án có thể nhanh hơn trên input nhỏ nhưng tạo nhiều object hơn và gây GC khi chạy liên tục. Cần xem **đường nóng thật của ứng dụng**, không chỉ một con số trung bình riêng lẻ.

## 15. Những bẫy benchmark thường gặp trên JVM

Java có JIT, class loading, inlining, escape analysis, GC và các tối ưu phụ thuộc thời gian chạy.

### 15.1. Một vòng `System.nanoTime()` chưa đủ

```java
long start = System.nanoTime();
Outcome result = quoteWithLoop(order, policy);
long elapsedNanos = System.nanoTime() - start;
```

Đoạn này có thể giúp điều tra sơ bộ, nhưng dễ bị méo bởi warmup, clock resolution, scheduling, GC, dead-code elimination và đầu vào quá nhỏ.

### 15.2. JMH phù hợp hơn cho microbenchmark

**JMH (Java Microbenchmark Harness)** hỗ trợ warmup, measurement iterations, forks, sử dụng kết quả benchmark đúng cách và báo số liệu. Nhưng JMH cũng không biến một workload giả không đại diện thành số liệu production.

### 15.3. Không so các công việc khác nhau

- A đã validate đầy đủ, B bỏ validation: không công bằng.
- A dùng `long` exact, B dùng overflow im lặng: khác hợp đồng.
- A làm giảm trên gross, B giảm theo dòng: khác nghiệp vụ.
- A xử lý 1.000 dòng, B xử lý 100 dòng: khác input.
- A được JIT warmup, B đo cold start: khác điều kiện.

### 15.4. Terminal operation và lazy evaluation

Một pipeline Stream chỉ được khai báo chưa chạy. Nếu đo:

```java
Stream<Long> pipeline = values.stream().map(this::expensive);
```

thì chưa đo việc map thật. Một số terminal operation có thể tối ưu bỏ intermediate work không ảnh hưởng kết quả; ví dụ `count()` trên nguồn `SIZED` có thể không cần gọi mapper. Hãy đảm bảo kết quả thực sự được tiêu thụ.

### 15.5. Mức tải một request khác với nhiều request

Một hàm tính báo giá nhanh hơn trong JMH có thể không cải thiện p99 API khi database, network hoặc lock chiếm đa số thời gian. Đây là một phiên bản thực tế của **Amdahl**: tối ưu phần không chiếm thời gian lớn sẽ có lợi ích tổng hạn chế.

## 16. Thiết kế thí nghiệm lặp lại được và có kết quả chẩn đoán

Một thí nghiệm tốt cần **giữ mọi biến không liên quan ổn định**.

### 16.1. Ma trận workload

| Trục | Ví dụ |
| --- | --- |
| Kích thước `N` | 1, 10, 100, 1.000, 10.000 dòng |
| Giá trị | 0, nhỏ, gần giới hạn an toàn |
| Discount | 0%, 10%, 100% |
| Phân bố | Đồng đều, vài dòng rất lớn |
| Dữ liệu | List bất biến, cùng cấu trúc object |
| Đường thực thi | Loop, Stream, tùy chọn Parallel sau khi xét luật |
| Môi trường | JDK, CPU quota, heap, GC |
| Tải ngoài | Một job, nhiều request đồng thời |

Không phải mọi tổ hợp đều cần benchmark ngay. Chọn những tổ hợp **đại diện cho việc ra quyết định**, sau đó mở rộng quanh chỗ hai phương án giao nhau.

### 16.2. Kiểm tra đúng trước rồi mới đo

Trước benchmark, phải chạy:

- Oracle tính tay.
- Test lỗi và overflow.
- Non-interference.
- Property/differential tests.
- Kiểm tra biến thể implementation không làm thay đổi policy.

Nếu benchmark báo candidate nhanh hơn nhưng test fail, không thể lấy tốc độ đó làm cơ sở lựa chọn.

### 16.3. Ghi môi trường

Một bản ghi có thể theo khuôn:

```text
Benchmark version:
Git revision:
JDK version/vendor:
CPU availability/quota:
Heap/GC settings:
Input generator & seed:
Warmup:
Measurement iterations:
Forks:
Metric unit:
Observed result + variation:
```

Đừng điền những trường này bằng số phỏng đoán khi chưa chạy.

### 16.4. Khả năng lặp lại quan trọng hơn một lần thắng

Nếu phương án A nhanh hơn trong một lần nhưng chậm hơn ở nhiều lần kế tiếp với noise lớn, chưa đủ bằng chứng có khác biệt đáng tin. Cần xem độ biến thiên, phân bố kết quả và load thực, không chỉ chọn số đẹp nhất.

## 17. Đánh giá khả năng đọc, sửa đổi và hiểu biết nhóm

Không phải chất lượng nào cũng đo bằng microsecond.

Một nhóm có nhiều mức kinh nghiệm FP có thể thấy:

- Vòng lặp thuần dễ breakpoint.
- Stream ngắn dễ đọc khi dùng `map`/`filter`/`reduce` quen thuộc.
- `Result`/`flatMap` giảm lặp khi có nhiều nhánh lỗi.
- Một abstraction Functor/Monad tự xây có thể tăng chi phí onboarding nếu thiếu tài liệu.
- Dữ liệu bất biến và ranh giới I/O tốt giúp cả người dùng OOP lẫn FP kiểm thử logic dễ hơn.

### 17.1. Thử bằng nhiệm vụ cụ thể

Đưa cho người không viết bản gốc:

1. Giải thích cách tính discount và luật overflow.
2. Thêm discount tối đa 20.000 cent với hợp đồng mới.
3. Tìm bug đổi `>` thành `>=` ở một ranh giới.
4. Thêm ca lỗi giá âm.
5. Xác định nơi cần đặt log cho một lỗi hạ tầng.

Đo **mức hoàn thành và lỗi mắc phải**, không chỉ hỏi thích code nào hơn.

### 17.2. Giảm sai lệch và không xếp hạng nhân sự

- Phân nhóm theo kinh nghiệm để hiểu bối cảnh, không gán nhãn năng lực.
- Đảo thứ tự trình bày A/B.
- Dùng bài tập có độ khó tương đương, không để phiên bản thứ hai chỉ cần nhớ đáp án.
- Cung cấp cùng IDE, tài liệu và thời gian đọc.
- Thu nhận phản hồi định tính: chỗ nào khó, tài liệu nào thiếu.

Mục tiêu là **cải thiện code và quy trình**, không tạo KPI cá nhân từ một thí nghiệm nhỏ.

### 17.3. Độ ngắn không phải metric bảo trì đủ tốt

Một expression một dòng có thể ẩn nhiều trạng thái; một function 20 dòng có tên rõ có thể dễ đổi hơn. Hãy đánh giá **thời gian hiểu và rủi ro sửa đổi theo tác vụ**, không chỉ `LOC` hoặc số helper.

### 17.4. Khi nào abstraction xứng đáng?

Một helper hoặc combinator nên có lý do:

- Đóng gói một invariant lặp lại.
- Giảm logic xử lý lỗi trùng lặp.
- Cải thiện tên miền và API dùng chung.
- Có test cho quy luật của abstraction.
- Có tài liệu và nhiều người đủ khả năng bảo trì.

Không biến một bài toán nhỏ thành thư viện trừu tượng vì muốn “functional hơn”.

## 18. Scorecard, cổng quyết định và decision record

Sau các cổng bắt buộc, ta có thể dùng một scorecard để thảo luận.

### 18.1. Rubric minh họa (điểm hoàn toàn giả định)

| Tiêu chí | Trọng số | Loop thuần | Stream thuần |
| --- | ---: | ---: | ---: |
| Dễ kiểm tra mô hình và sửa luật | 30% | 5 | 5 |
| Chi phí thay đổi thường gặp | 20% | 4 | 4 |
| Khả năng debug của nhóm hiện tại | 15% | 5 | 3 |
| Mức quen thuộc / onboarding | 15% | 5 | 3 |
| Kết quả hiệu năng giả định | 10% | 3 | 3 |
| Tính nhất quán với codebase | 10% | 4 | 4 |

Giả sử thang 1–5, tính:

\[
Score = \sum_i(weight_i\times rating_i)
\]

\[
Score_{\text{loop}}=4{,}50,\quad Score_{\text{stream}}=3{,}90
\]

**Đây chỉ là ví dụ phép tính**, không phản ánh bất kỳ nhóm hay số đo JVM thật nào. Nếu nhóm đã dùng Stream thành thạo, hoặc benchmark thực tế và đặc tính nghiệp vụ khác, điểm sẽ khác.

### 18.2. Không dùng điểm để thông qua một phương án sai

Nếu Stream vô tình không validate giá âm, nó **không đạt cổng chính xác**, dù bảng cộng điểm vẫn cho 4.9/5. Cần sửa rồi đánh giá lại, không lấy điểm tốc độ bù lỗi.

### 18.3. Decision record tối thiểu

```text
Decision ID:
Ngày đánh giá:
Bối cảnh và mục tiêu:
Các phương án:
Mô hình dữ liệu và invariant:
Các cổng bắt buộc đã kiểm tra:
Ca oracle và kiểm thử:
Benchmark method / môi trường:
Số liệu, khoảng biến động:
Khả năng đọc và vận hành:
Những đánh đổi được chấp nhận:
Giả định chưa kiểm chứng:
Phương án chọn và lý do:
Điều kiện đánh giá lại:
Người chịu trách nhiệm:
```

### 18.4. Điều kiện đánh giá lại

Một quyết định hôm nay có thể không phù hợp sau khi:

- Dữ liệu tăng 100 lần.
- Chính sách giảm giá phức tạp hơn.
- Hệ thống chuyển sang CPU quota thấp.
- Đội ngũ thay đổi kiến thức, quy ước hoặc framework.
- SLA p95 bị vi phạm.
- Một lỗi mới cho thấy invariant hoặc error model còn thiếu.

Ghi trước **trigger** giúp quyết định trở thành giả thuyết có trách nhiệm, không phải kết luận vĩnh viễn.

## 19. Chương trình Java 17+ hoàn chỉnh để tự đánh giá hai triển khai

Lưu đoạn mã dưới đây thành `DesignSelfEvaluationDemo.java`. Chương trình:

- Dùng `record` để biểu diễn input/output.
- Copy danh sách input bằng `List.copyOf`.
- Dùng `Outcome` có kiểu thành công/lỗi.
- Cung cấp hai đường `quoteWithLoop` và `quoteWithStream` cùng hợp đồng.
- Chạy expected được tính tay, test biên, overflow, non-interference, các property và phép thử differential với seed cố định.
- **Không đo thời gian trong chương trình**, vì những phép kiểm tra trên tập nhỏ không phải benchmark đáng tin cho quyết định hiệu năng.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Random;

public class DesignSelfEvaluationDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
        }
    }

    record Order(
        String id,
        List<LineItem> lines
    ) {
        Order {
            Objects.requireNonNull(id, "id");
            lines = List.copyOf(lines);
        }
    }

    record DiscountPolicy(int discountPercent) {}

    record Quote(
        String orderId,
        long grossCents,
        long discountCents,
        long payableCents
    ) {}

    enum ErrorCode {
        INVALID_ORDER,
        EMPTY_ORDER,
        INVALID_POLICY,
        INVALID_LINE,
        OVERFLOW
    }

    sealed interface Outcome permits Success, Failure {}

    record Success(Quote quote) implements Outcome {}

    record Failure(ErrorCode code) implements Outcome {}

    // Chỉ phụ thuộc các giá trị đã được đưa vào.
    static Optional<ErrorCode> validate(
        Order order,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        if (order.id().isBlank()) {
            return Optional.of(ErrorCode.INVALID_ORDER);
        }

        if (order.lines().isEmpty()) {
            return Optional.of(ErrorCode.EMPTY_ORDER);
        }

        int percent = policy.discountPercent();

        if (percent < 0 || percent > 100) {
            return Optional.of(ErrorCode.INVALID_POLICY);
        }

        for (LineItem item : order.lines()) {
            if (item.sku().isBlank()
                || item.unitPriceCents() < 0
                || item.quantity() <= 0) {
                return Optional.of(ErrorCode.INVALID_LINE);
            }
        }

        return Optional.empty();
    }

    static Outcome finishQuote(
        Order order,
        DiscountPolicy policy,
        long gross
    ) {
        long scaled = Math.multiplyExact(
            gross,
            (long) policy.discountPercent()
        );

        long discount = scaled / 100L;
        long payable = Math.subtractExact(gross, discount);

        return new Success(new Quote(
            order.id(),
            gross,
            discount,
            payable
        ));
    }

    // A: vòng lặp với accumulator local.
    static Outcome quoteWithLoop(
        Order order,
        DiscountPolicy policy
    ) {
        Optional<ErrorCode> problem = validate(order, policy);

        if (problem.isPresent()) {
            return new Failure(problem.orElseThrow());
        }

        try {
            long gross = 0L;

            for (LineItem item : order.lines()) {
                long lineTotal = Math.multiplyExact(
                    item.unitPriceCents(),
                    (long) item.quantity()
                );

                gross = Math.addExact(gross, lineTotal);
            }

            return finishQuote(order, policy, gross);
        } catch (ArithmeticException overflow) {
            return new Failure(ErrorCode.OVERFLOW);
        }
    }

    // B: Stream, cùng validation và finish.
    static Outcome quoteWithStream(
        Order order,
        DiscountPolicy policy
    ) {
        Optional<ErrorCode> problem = validate(order, policy);

        if (problem.isPresent()) {
            return new Failure(problem.orElseThrow());
        }

        try {
            long gross = order.lines().stream()
                .mapToLong(item -> Math.multiplyExact(
                    item.unitPriceCents(),
                    (long) item.quantity()
                ))
                .reduce(0L, Math::addExact);

            return finishQuote(order, policy, gross);
        } catch (ArithmeticException overflow) {
            return new Failure(ErrorCode.OVERFLOW);
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void checkBoth(
        Order order,
        DiscountPolicy policy,
        Outcome expected
    ) {
        Outcome loop = quoteWithLoop(order, policy);
        Outcome stream = quoteWithStream(order, policy);

        check(loop.equals(expected),
            "Loop: expected " + expected + ", got " + loop);
        check(stream.equals(expected),
            "Stream: expected " + expected + ", got " + stream);
    }

    static void checkProperties(Outcome outcome) {
        if (outcome instanceof Success success) {
            Quote q = success.quote();

            check(q.grossCents() >= 0L, "Gross âm");
            check(q.discountCents() >= 0L, "Discount âm");
            check(q.payableCents() >= 0L, "Payable âm");

            check(q.discountCents() <= q.grossCents(),
                "Discount vượt gross");

            check(Math.addExact(
                q.discountCents(),
                q.payableCents()
            ) == q.grossCents(), "Mất invariant cộng tiền");
        }
    }

    public static void main(String[] args) {
        List<LineItem> external = new ArrayList<>(List.of(
            new LineItem("BOOK", 12_000L, 2),
            new LineItem("PEN", 6_000L, 1)
        ));

        Order baseline = new Order("ord-1", external);
        DiscountPolicy tenPercent = new DiscountPolicy(10);

        // Oracle tính tay từ yêu cầu, không từ implementation.
        Outcome expected = new Success(
            new Quote("ord-1", 30_000L, 3_000L, 27_000L)
        );

        checkBoth(baseline, tenPercent, expected);

        // Kiểm tra copy input: sửa list caller không ảnh hưởng Order.
        external.clear();

        check(baseline.lines().size() == 2,
            "Order không snapshot input list");

        checkBoth(baseline, tenPercent, expected);

        // Các mốc chiết khấu và làm tròn.
        checkBoth(
            new Order("zero", List.of(
                new LineItem("A", 0L, 2)
            )),
            tenPercent,
            new Success(new Quote("zero", 0L, 0L, 0L))
        );

        checkBoth(
            new Order("round", List.of(
                new LineItem("A", 5L, 1),
                new LineItem("B", 5L, 1)
            )),
            tenPercent,
            new Success(new Quote("round", 10L, 1L, 9L))
        );

        checkBoth(
            new Order("all", List.of(
                new LineItem("A", 100L, 2)
            )),
            new DiscountPolicy(100),
            new Success(new Quote("all", 200L, 200L, 0L))
        );

        // Các trường hợp không hợp lệ.
        checkBoth(
            new Order("", List.of(
                new LineItem("A", 10L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.INVALID_ORDER)
        );

        checkBoth(
            new Order("empty", List.of()),
            tenPercent,
            new Failure(ErrorCode.EMPTY_ORDER)
        );

        checkBoth(
            baseline,
            new DiscountPolicy(101),
            new Failure(ErrorCode.INVALID_POLICY)
        );

        checkBoth(
            new Order("bad", List.of(
                new LineItem("A", -1L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.INVALID_LINE)
        );

        checkBoth(
            new Order("overflow-line", List.of(
                new LineItem("A", Long.MAX_VALUE, 2)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        checkBoth(
            new Order("overflow-sum", List.of(
                new LineItem("A", Long.MAX_VALUE, 1),
                new LineItem("B", 1L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        checkBoth(
            new Order("overflow-discount", List.of(
                new LineItem("A", Long.MAX_VALUE, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        // Seed cố định: so hai implementations và properties.
        Random random = new Random(2026L);

        for (int round = 0; round < 1_000; round++) {
            int count = random.nextInt(1, 21);
            List<LineItem> lines = new ArrayList<>();

            for (int i = 0; i < count; i++) {
                lines.add(new LineItem(
                    "SKU-" + i,
                    random.nextInt(0, 5_001),
                    random.nextInt(1, 9)
                ));
            }

            Order order = new Order("rnd-" + round, lines);
            DiscountPolicy policy =
                new DiscountPolicy(random.nextInt(0, 101));

            Outcome loop = quoteWithLoop(order, policy);
            Outcome stream = quoteWithStream(order, policy);

            check(loop.equals(stream),
                "Differential failed at round " + round
                + ": " + order);

            checkProperties(loop);
            checkProperties(stream);

            // Tính xác định theo cùng input.
            check(loop.equals(quoteWithLoop(order, policy)),
                "Loop không ổn định");
        }

        System.out.println(
            "PASS: model, oracle, errors, properties, differential"
        );
        System.out.println(expected);
    }
}
```

Đầu ra kỳ vọng:

```text
PASS: model, oracle, errors, properties, differential
Success[quote=Quote[orderId=ord-1, grossCents=30000, discountCents=3000, payableCents=27000]]
```

### 19.1. Điểm tự đánh giá đã kiểm tra được

- **Mô hình:** Order, LineItem, Policy, Quote và ErrorCode có kiểu.
- **Oracle:** một báo giá được tính tay, không phụ thuộc implementation.
- **Đúng biên:** 0, 100%, gross nhỏ có làm tròn, lỗi order, lỗi line, overflow.
- **Tính thuần:** phép tính không gọi DB/clock/network và chỉ dùng accumulator local.
- **Defensive copy:** sửa list caller không làm thay đổi Order.
- **Differential test:** hai triển khai chạy cùng input ngẫu nhiên với seed cố định.
- **Property:** các trường gross/discount/payable hợp lệ và giữ tổng.
- **Không đánh đồng hiệu năng:** chưa đo `ns/op` hoặc `B/op`.

### 19.2. Vì sao còn cần QA/test bổ sung?

- Input random chỉ sinh số nhỏ trong miền đã chọn; có thể chưa tìm được lỗi ở đầu miền `long`.
- Hai implementation **dùng chung validate và finish**: một bug trong các helper chung có thể không bị differential test phát hiện.
- Một nghìn input thành công không phải bằng chứng đúng cho mọi input.
- Không có test transaction, email hoặc payment trong chương trình; chúng nằm ngoài pure core.
- Không có benchmark production; một chương trình self-check không thể tự khẳng định phương án nào nhanh hơn.

### 19.3. Sửa một luật mới để tự đánh giá thiết kế

Ví dụ yêu cầu: giảm giá không vượt quá `20.000` cent. Trước khi sửa code:

1. Định nghĩa rõ discount tính theo phần trăm rồi áp trần, hay áp trần theo từng dòng.
2. Viết expected cho gross 100.000, percent 50% và ca sát trần.
3. Giữ validation và numeric policy giống nhau giữa hai phương án.
4. Đổi một pure helper ở `finishQuote` hoặc tạo helper tên rõ.
5. Chạy lại oracle và property tests; cập nhật property cần thiết.
6. Đánh giá effort review, không chỉ xem diff số dòng.

### 19.4. Cẩn thận với cùng một logic dùng chung

Việc dùng chung `validate`/`finishQuote` làm so sánh loop/Stream công bằng hơn ở **chi phí phần tích lũy**, nhưng đồng thời khiến các lỗi trong helper chung **không thể được phát hiện bằng differential test**. Đó là lý do cần expected độc lập và ca biên, không chỉ so A với B.

## 20. Benchmark JMH minh họa và cách diễn giải

Lớp sau là ví dụ **riêng** để chạy khi dự án đã cấu hình JMH đúng cách. Nó không thuộc tệp Java demo ở mục 19, và không chạy bằng `javac` thuần nếu thiếu dependency JMH.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class QuoteDesignBenchmark {

    @Param({"10", "100", "10000"})
    public int size;

    private DesignSelfEvaluationDemo.Order order;
    private DesignSelfEvaluationDemo.DiscountPolicy policy;

    @Setup(Level.Trial)
    public void setup() {
        List<DesignSelfEvaluationDemo.LineItem> lines =
            IntStream.range(0, size)
                .mapToObj(i ->
                    new DesignSelfEvaluationDemo.LineItem(
                        "SKU-" + i,
                        100L + (i % 17),
                        1 + (i % 3)
                    )
                )
                .toList();

        order = new DesignSelfEvaluationDemo.Order(
            "bench", lines
        );

        policy = new DesignSelfEvaluationDemo.DiscountPolicy(10);
    }

    @Benchmark
    public DesignSelfEvaluationDemo.Outcome loop() {
        return DesignSelfEvaluationDemo.quoteWithLoop(
            order, policy
        );
    }

    @Benchmark
    public DesignSelfEvaluationDemo.Outcome stream() {
        return DesignSelfEvaluationDemo.quoteWithStream(
            order, policy
        );
    }
}
```

### 20.1. Đọc benchmark này đúng cách

- `@Param` thay đổi số dòng `N` nhưng dùng cùng công thức tạo dữ liệu.
- `@Setup` tạo input ngoài phần thời gian đo theo mức `Trial`.
- Hai phương thức trả `Outcome` để JMH có thể tiêu thụ kết quả.
- `@Warmup`, `@Measurement`, `@Fork` giúp đo ổn định hơn một vòng bấm đồng hồ.
- Benchmark đo **toàn bộ call gồm validate + tính gross + finish**, không chỉ `reduce`.

Không thể kết luận chỉ từ mã benchmark rằng phương án A hay B nhanh hơn. Cần chạy harness và lưu số liệu có đơn vị.

### 20.2. Những phép đo bổ sung đáng cân nhắc

- Allocation rate/`B/op` qua profiler của JMH nếu công cụ được cấu hình.
- CPU và GC khi xử lý nhiều request.
- Throughput end-to-end, p95/p99 latency của API thật.
- Tải với phân bố `N`/giá trị đại diện.
- Chi phí khi thêm các quy tắc validation mới.

### 20.3. Phải chọn phương án phù hợp workload thật

Nếu mỗi request chỉ có 3 dòng, benchmark ở `N=10000` không đại diện. Nếu job xử lý mảng lớn nhưng không gọi HTTP, kết quả microbenchmark core có thể hữu ích hơn load test web.

Đừng dùng benchmark để lựa chọn **parallelStream** ngay: một vấn đề độc lập khác là tính kết hợp, chi phí chia/gộp và contention. Với số tiền không âm, phép cộng có kiểm tra overflow và tổng trong miền, các cây gộp hợp lệ có thể cho cùng giá trị; nhưng vẫn cần kiểm thử trên miền đó và đo speedup thực.

### 20.4. Báo cáo kết quả không tự bịa số

Mẫu ghi số liệu sau khi **thực sự chạy**:

| N | Loop, µs/op | Stream, µs/op | Variation | B/op | Nhận định |
| ---: | ---: | ---: | ---: | ---: | --- |
| 10 | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa kết luận |
| 100 | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa kết luận |
| 10.000 | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa kết luận |

Nếu không thể đo trong một sprint, đưa hạn chế đó vào decision record và chọn giải pháp bảo thủ dựa trên tính đúng và khả năng bảo trì; **không thay khoảng trống bằng một con số tưởng tượng**.

## 21. Những nhầm lẫn thường gặp khi tự đánh giá thiết kế

1. **“Mã sử dụng nhiều `map`/`flatMap` nên chắc thiết kế tốt.”** Sai: phải nhìn mô hình và hệ quả thực.
2. **“Vòng lặp có biến `sum` local thì không thuần.”** Sai nếu không có hiệu ứng quan sát được.
3. **“Record bảo đảm bất biến sâu mọi collection.”** Sai: cần defensive copy và kiểm soát phần tử lồng.
4. **“Thiết kế đúng kiểu nên chắc đúng nghiệp vụ.”** Không: kiểu `long` không ngăn nhầm đơn vị hoặc chính sách làm tròn.
5. **“Input hợp lệ thông thường chạy đúng thì khỏi test biên.”** Sai: overflow, zero và limit rất quan trọng.
6. **“Hai implementation trả giống nhau nghĩa là cả hai đúng.”** Sai: có thể cùng chứa một lỗi hoặc dùng chung helper sai.
7. **“Oracle là output của implementation trước refactor.”** Chưa đủ: baseline cũ có thể có bug.
8. **“Property-based tests thay hoàn toàn expected tính tay.”** Không: một invariant có thể giữ dù giá trị sai.
9. **“Một nghìn random cases bảo đảm toàn bộ miền số nguyên.”** Không: generator và miền quan trọng.
10. **“Thêm `@Benchmark` nghĩa là có số đo.”** Không: phải chạy JMH với môi trường và kết quả ghi lại.
11. **“`System.nanoTime()` một lần đủ để chọn design.”** Không: warmup, JIT, GC và noise.
12. **“`count()` luôn chạy mọi mapper trong Stream.”** Không: có thể tối ưu theo kích thước nguồn.
13. **“Ít cấp phát luôn đồng nghĩa latency end-to-end thấp.”** Chưa chắc: còn CPU, DB, network, scheduler.
14. **“Một phiên bản nhanh hơn ở 10.000 dòng sẽ nhanh hơn ở 10 dòng.”** Không: workload có thể đảo ngược kết quả.
15. **“JMH đo tốt thì DB transaction cũng an toàn.”** Không: cần integration/concurrency tests.
16. **“Điểm rubric cao có thể bù lỗi bảo mật hoặc mất tiền.”** Không: cổng bắt buộc không có cơ chế bù.
17. **“Điểm rubric có số thập phân nghĩa là khách quan.”** Không: điểm phải có nguồn quan sát và giả định rõ.
18. **“Một design decision đúng mãi mãi.”** Không: dữ liệu, đội ngũ và hạ tầng thay đổi.
19. **“Pure core giúp khỏi cần log/trace.”** Không: shell vẫn cần observability.
20. **“Ghi log trong pure mapper giúp debug mà không có hệ quả.”** Sai: nó là I/O và có thể ảnh hưởng chi phí/bảo mật.
21. **“Exception do overflow có thể bị nuốt để trả số 0.”** Sai trừ khi hợp đồng quy định rõ ý nghĩa số 0.
22. **“Tổng tiền nên dùng `double` vì nhanh và ngắn.”** Không theo mặc định; cần chính sách chính xác tiền tệ.
23. **“Giảm giá trên mỗi dòng rồi cộng luôn giống giảm trên gross.”** Sai với làm tròn.
24. **“Một benchmark dùng hai input khác nhau vẫn công bằng nếu cùng số phần tử.”** Sai: còn phân bố giá trị và nhánh logic.
25. **“Chọn abstraction khó nhất sẽ giúp đội ngũ trưởng thành.”** Không nhất thiết: phải có nhu cầu và kế hoạch học.
26. **“Khả năng bảo trì đo bằng LOC là đủ.”** Không: còn sửa lỗi, hiểu hợp đồng, vận hành và hồi quy.
27. **“Không cần ghi số liệu môi trường vì công thức speedup không đổi.”** Sai: speedup thực thay đổi theo CPU/JVM/workload.
28. **“Parallelism luôn là bước tối ưu tiếp theo.”** Không: overhead, memory và phép gộp có luật riêng.
29. **“Kết quả giả định trong bảng có thể trích làm nghiên cứu thực tế.”** Không: phải phân biệt mô phỏng với dữ liệu đo.
30. **“Tự đánh giá kết thúc khi chọn xong một phương án.”** Không: cần theo dõi trigger và đánh giá lại.

## 22. Bài tập thực hành

**Bài 1 — Ba nguồn bằng chứng.** Nêu ví dụ một bằng chứng từ mô hình, một từ test và một từ số liệu chạy thật cho chức năng tính báo giá. Vì sao không thể dùng chỉ một nguồn?

**Bài 2 — Cổng bắt buộc.** Một phương án Stream nhanh hơn 20% nhưng âm thầm tràn `long` với một đơn hàng lớn. Có được chọn nhờ scorecard cao không? Giải thích.

**Bài 3 — Mô hình dữ liệu.** Viết các kiểu `Order`, `LineItem`, `DiscountPolicy`, `Quote` và ít nhất bốn invariant. Chỉ ra nơi cần defensive copy.

**Bài 4 — Tính tay.** BOOK giá 12.000, số lượng 2; PEN giá 6.000, số lượng 1; discount 10%. Tính gross/discount/payable.

**Bài 5 — Làm tròn.** Hai dòng mỗi dòng 5 cent, giảm 10%. Tính discount trên gross và discount từng dòng rồi cộng. Kết quả khác nhau như thế nào?

**Bài 6 — Overflow.** Với `unitPriceCents=Long.MAX_VALUE`, quantity 2, expected outcome là gì? Đề xuất lựa chọn số học nếu sản phẩm phải hỗ trợ miền lớn hơn.

**Bài 7 — Alternative implementations.** Viết loop và Stream để tính gross với phép toán exact. Vì sao không nên dùng kết quả Stream làm expected duy nhất cho loop?

**Bài 8 — Kiểm thử miền lỗi.** Hãy viết expected cho order ID rỗng, list rỗng, quantity 0, unit price âm và discount 101%.

**Bài 9 — Invariant.** Viết ba assert property cho `Success(Quote)`. Những property nào không áp dụng khi outcome là `Failure`?

**Bài 10 — Metamorphic.** Đổi thứ tự hai dòng hàng đã hợp lệ, giá trị báo giá nào nên giữ? Khi nào property này không phù hợp?

**Bài 11 — Differential.** Chạy hai phiên bản trên cùng danh sách ngẫu nhiên có seed. Khi phát hiện khác biệt, cần lưu những thông tin gì để tái hiện?

**Bài 12 — Mutation testing.** Đề xuất hai mutation của hàm validation/discount và test nào sẽ phát hiện chúng.

**Bài 13 — Aliasing.** `Order` chứa `List<LineItem>`. Vì sao `List.copyOf` hữu ích? Nếu `LineItem` chứa một list mutable, cần làm thêm gì?

**Bài 14 — Side-effect boundary.** Một service tính Quote, ghi DB và gửi email trong một method. Đề xuất sơ đồ functional core/imperative shell và cách test ở mỗi lớp.

**Bài 15 — Benchmark.** Vì sao một lần đo `nanoTime` trên JDK chưa warmup không đủ? Nêu vai trò của JMH forks, warmup và measurement.

**Bài 16 — Đọc kết quả.** Trong một ví dụ giả định, loop mất 10 ms và Stream 8 ms. Tính speedup; còn cần bằng chứng gì trước khi thay đổi production?

**Bài 17 — Hiệu năng đa mục tiêu.** Một phương án giảm `ns/op` nhưng tăng `B/op` rõ rệt. Cần quan sát gì ở môi trường chạy lâu hoặc nhiều request?

**Bài 18 — Nhóm bảo trì.** Thiết kế thử nghiệm nhỏ để so độ dễ hiểu và đổi quy tắc với hai phiên bản loop/Stream, tránh xếp hạng cá nhân.

**Bài 19 — Rubric.** Với điểm và trọng số giả định ở mục 18, tính hai điểm tổng. Vì sao không được xem chúng là dữ liệu đo?

**Bài 20 — ADR.** Viết một decision record ngắn, có phương án, cổng bắt buộc, test, benchmark chưa đo và trigger để đánh giá lại.

**Bài 21 — Review số liệu.** Một báo cáo nói “Stream luôn nhanh gấp đôi” nhưng thiếu JDK, N, variation và seed. Bạn sẽ yêu cầu bổ sung những trường nào?

**Bài 22 — Bài tổng hợp.** Một dự án phải xử lý một triệu giao dịch và có yêu cầu giữ thứ tự, không ghi trùng, p95 thấp và chính sách thay đổi thường xuyên. Xây khung đánh giá gồm mô hình, test, runtime metrics, tiêu chí cổng và kế hoạch rollout.

### Gợi ý đáp án

- **Bài 1:** Mô hình: `payable=gross-discount`; test: BOOK/PEN cho `27000`; runtime: thời gian và allocation đo trên cùng workload. Mỗi nguồn giải quyết một câu hỏi khác.
- **Bài 2:** Không. Overflow sai hợp đồng; phải sửa hoặc đổi thiết kế số học trước khi cân nhắc tốc độ.
- **Bài 3:** Record cho các giá trị; `Order` dùng `List.copyOf`, `sku/id` không rỗng, quantity dương, price không âm, percent 0–100, không overflow.
- **Bài 4:** Gross 30.000, discount 3.000, payable 27.000 cent.
- **Bài 5:** Trên gross 10 cent: discount 1; từng dòng 5 cent: mỗi discount 0, tổng 0; hai policy khác nhau.
- **Bài 6:** `Failure(OVERFLOW)` với `Math.multiplyExact`; dùng `BigInteger` hoặc giới hạn miền theo đặc tả.
- **Bài 7:** Loop tích lũy `Math.addExact`, Stream `mapToLong(...).reduce(0L,Math::addExact)`; cần expected độc lập vì có thể cùng bug.
- **Bài 8:** Theo thứ tự: `INVALID_ORDER`, `EMPTY_ORDER`, `INVALID_LINE`, `INVALID_LINE`, `INVALID_POLICY`.
- **Bài 9:** `gross≥0`, `0≤discount≤gross`, `payable+discount=gross`; không áp dụng số học lên `Failure`.
- **Bài 10:** Gross, discount, payable giữ nguyên trong hợp đồng không xét thứ tự; không áp dụng khi có ưu đãi theo thứ tự/sequence.
- **Bài 11:** Seed, vòng, order input, policy, outcome của mỗi phương án, môi trường liên quan.
- **Bài 12:** Đổi `quantity<=0` thành `quantity<0`: test quantity=0; đổi làm tròn trên gross sang từng dòng: test hai dòng 5 cent.
- **Bài 13:** Cách ly list structure khỏi caller; với phần tử mutable, cần copy đúng tầng hoặc value object bất biến.
- **Bài 14:** Shell load/persist/email; core `quote(Order,Policy)→Outcome`; unit tests core, fake ports shell, integration tests transaction/email.
- **Bài 15:** JIT/GC/scheduling ảnh hưởng; JMH quản lý warmup, số mẫu và JVM forks để giảm sai lệch phép đo.
- **Bài 16:** Speedup `10/8=1,25×`; cần variation, benchmark lặp, môi trường production và kiểm tra correctness/maintainability.
- **Bài 17:** Đo allocation rate, GC, peak heap, p95/p99, throughput và CPU dưới tải dài.
- **Bài 18:** Cùng domain và test, đổi thứ tự A/B, nhiệm vụ hiểu/sửa/debug, phản hồi định tính; không dùng KPI cá nhân.
- **Bài 19:** Điểm giả định `Loop=4,50` và `Stream=3,90`; đây là dữ liệu minh họa phép cộng trọng số.
- **Bài 20:** Ghi bối cảnh, lựa chọn, bằng chứng cổng/test, benchmark “chưa đo”, giả định và trigger N/SLA/team thay đổi.
- **Bài 21:** Yêu cầu JDK vendor/version, flags, CPU, heap, GC, N, phân bố input, warmup, forks, iterations, đơn vị, variation và code benchmark.
- **Bài 22:** Mô hình thứ tự/idempotency/transaction, test oracle+concurrency+delivery, đo p95/throughput/CPU/GC, cổng không mất/trùng dữ liệu, rollout có canary/rollback/ADR.

## Kết luận

**Tự đánh giá thiết kế là quá trình tạo bằng chứng, không phải chọn một phong cách lập trình theo cảm giác.** Mô hình rõ cho biết đầu vào, đầu ra, invariant và ranh giới hiệu ứng; kiểm thử kiểm tra hợp đồng qua ca tính tay, điểm biên, thuộc tính và các implementation khác nhau; số liệu thực thi cho biết chi phí trên workload có ý nghĩa. **Không loại bằng chứng nào thay thế hoàn toàn hai loại còn lại.**

Trong Functional Programming, hàm thuần, dữ liệu bất biến, composition, `Result` và các luật đại số giúp giảm vùng suy luận và tăng khả năng kiểm chứng — khi được áp dụng đúng miền. Nhưng **vòng lặp cục bộ vẫn có thể thuần**, Stream vẫn có overhead, Functor/Monad không tự làm code dễ bảo trì và kết quả benchmark không có ý nghĩa nếu semantics khác nhau.

Một quyết định trưởng thành phải **qua các cổng đúng đắn và an toàn trước**, sau đó ghi rõ đánh đổi về hiệu năng, tài nguyên, khả năng bảo trì và vận hành. Cuối cùng, lưu lại **dữ liệu đo, giới hạn của phép thử và điều kiện đánh giá lại** để thiết kế tiếp tục phù hợp khi sản phẩm, dữ liệu và đội ngũ thay đổi.
