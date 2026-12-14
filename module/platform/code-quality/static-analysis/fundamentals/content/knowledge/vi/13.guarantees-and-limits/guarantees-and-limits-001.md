# Xác định thuộc tính, phạm vi và giả định trước khi nói về tính đúng

## Mục tiêu học tập

Một công cụ phân tích tĩnh báo **“không tìm thấy lỗi”** không đồng nghĩa toàn bộ chương trình Java đã đúng. Ngược lại, một cảnh báo **“possible null dereference”** cũng chưa tự động chứng minh rằng lỗi chắc chắn xảy ra khi chạy thật. Muốn đánh giá giá trị của kết quả, trước hết cần trả lời ba câu hỏi:

1. **Thuộc tính nào** đang được kiểm tra?
2. **Phạm vi nào** của chương trình và hành vi được đưa vào phân tích?
3. **Giả định nào** về đầu vào, môi trường và ngữ nghĩa phải đúng để kết luận có giá trị?

Bài này thuộc chương **Bảo đảm và giới hạn** trong học phần phân tích tĩnh mã nguồn và bytecode Java. Mục tiêu không phải học một công cụ cụ thể, mà là xây dựng cách diễn đạt và kiểm tra **tính đúng có điều kiện** khi sử dụng CFG, luồng dữ liệu, diễn giải trừu tượng, thực thi ký hiệu, rule bảo mật và kết quả từ IDE/build/CI.

Sau bài học, bạn có thể:

- Viết một **thuộc tính kiểm chứng rõ ràng**, phân biệt tính an toàn, kết quả tính toán, bảo toàn hợp đồng API và hành vi nghiệp vụ.
- Nêu **tiền điều kiện**, **hậu điều kiện**, bất biến, đường bình thường và đường ngoại lệ.
- Xác định ranh giới **phương thức, hệ thống, đầu vào, thời gian chạy, phụ thuộc và mô hình luồng**.
- Đọc đúng các từ **sound**, **complete**, **false positive**, **false negative**, **SAT**, **UNSAT** và **UNKNOWN** trong phạm vi cam kết của một phép phân tích.
- Nhận biết khi nào chứng minh trên số nguyên toán học khác với hành vi `int`/`long` của JVM.
- Viết một bản tóm tắt kết quả phân tích có thể kiểm tra lại trong pull request hoặc CI.

## 1. “Đúng” là đúng đối với điều gì?

Xét phương thức:

```java
static int divide(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException("count must be non-zero");
    }
    return total / count;
}
```

Ta có thể đặt nhiều câu hỏi khác nhau:

- **P1 — An toàn số học:** lệnh chia trong phương thức có bao giờ dùng mẫu số bằng 0 trên một đường thực thi bình thường tới lệnh đó không?
- **P2 — Hợp đồng đầu vào:** lời gọi với `count == 0` có ném đúng loại ngoại lệ yêu cầu không?
- **P3 — Đúng kết quả:** thương có được làm tròn theo quy tắc nghiệp vụ không?
- **P4 — Bảo mật:** người gọi có được phép xem giá trị `total` không?
- **P5 — Tính dừng:** phương thức có kết thúc với mọi đầu vào và môi trường phù hợp không?

Kiểm tra P1 **không chứng minh** P2–P5. Chẳng hạn, Java chia số nguyên bằng cách cắt phần thập phân về 0, nên `divide(5, 2)` trả 2. Nếu nghiệp vụ yêu cầu làm tròn lên, phép chia không gây lỗi nhưng kết quả vẫn sai yêu cầu.

**Tính đúng luôn là một quan hệ giữa hành vi thực tế và một đặc tả.** Không thể khẳng định “chương trình đúng” nếu chưa chỉ rõ đặc tả cần đáp ứng.

### 1.1. Ba lớp thông tin phải tách riêng

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đặc tả thuộc tính** (*property*) | Cần chứng minh hay phát hiện điều gì? | “Không có phép chia với mẫu số 0” |
| **Phạm vi** (*scope*) | Đối với những lời gọi, đường đi, thread và thành phần nào? | “Trong `divide`, mọi `int` được truyền trực tiếp vào method” |
| **Giả định** (*assumptions*) | Điều kiện nào được coi là đúng trước khi phân tích? | “Dùng ngữ nghĩa `int` Java; không thay đổi mã khi kiểm tra” |

Một tuyên bố thiếu một trong ba phần thường dễ bị diễn giải rộng hơn bằng chứng thực sự có.

### 1.2. Không có lỗi loại X khác với không có lỗi nào

Giả sử analyzer có rule kiểm tra `NullPointerException` và không báo gì. Điều này không xác nhận:

- Chương trình không có SQL injection.
- Chương trình không rò rỉ connection.
- Công thức giá/thuế đáp ứng hợp đồng kinh doanh.
- Mọi đường đệ quy đều kết thúc và không cạn stack.
- Ứng dụng tránh được race condition.

Mỗi loại thuộc tính cần quy tắc, biểu diễn dữ liệu và phạm vi phân tích phù hợp.

## 2. Viết thuộc tính theo dạng có thể kiểm tra

Một thuộc tính hữu ích phải đủ cụ thể để người khác biết **trạng thái nào là vi phạm**.

### 2.1. Thuộc tính an toàn (*safety property*)

Một thuộc tính an toàn điển hình nói rằng **một trạng thái hoặc sự kiện xấu không được xảy ra**.

Ví dụ:

- Không dereference `null`.
- Không truy cập mảng ngoài biên.
- Không chia số nguyên cho 0.
- Không sử dụng stream sau khi đóng.
- Không truyền dữ liệu chưa tin cậy trực tiếp vào SQL sink.

Với một điểm lệnh `L`, ta có thể biểu diễn một câu hỏi:

```text
bad(s) = (pc(s) == L) AND (denominator(s) == 0)
```

Mục tiêu là xét liệu có trạng thái **reachable** `s` nào thỏa `bad(s)` hay không. Nếu chứng minh được không có trạng thái như vậy trong mô hình bao phủ đầy đủ, ta loại trừ lỗi chia cho 0 **tại L**.

### 2.2. Thuộc tính về kết quả (*functional property*)

```java
static int max(int a, int b) {
    return a >= b ? a : b;
}
```

Một đặc tả kết quả có thể là:

```text
result >= a
result >= b
result == a OR result == b
```

Đặc tả này chính xác hơn lời nói “hàm trả số lớn nhất”. Nó nêu được điều cần kiểm tra trên tất cả lần trả về bình thường.

Tuy nhiên, để chứng minh cho code đầy đủ hơn, cần biết miền của `a` và `b`, các đường ném ngoại lệ, khả năng thay đổi trạng thái và ngữ nghĩa toán tử.

### 2.3. Thuộc tính sống (*liveness*) không phải lúc nào cũng là safety

Ví dụ: “Mỗi request được chấp nhận cuối cùng sẽ nhận phản hồi” là một thuộc tính về **tiến triển theo thời gian** (*liveness*). Một chương trình có thể không đi vào trạng thái lỗi cục bộ nào nhưng vẫn chờ mãi, bị deadlock hoặc liên tục bị bỏ đói tài nguyên.

Nhiều analyzer phát hiện bug pattern hoặc lỗi tại điểm lệnh **không chứng minh được liveness tổng quát**. Nếu bài toán cần liveness, phải mô tả các điều kiện về scheduler, đồng bộ, mạng và thời gian; dùng kỹ thuật và mô hình thích hợp.

| Loại thuộc tính | Ví dụ | Mô hình có thể cần |
| --- | --- | --- |
| **Safety** | Không dùng `null` làm receiver | Nullness + CFG/luồng dữ liệu |
| **Functional** | Kết quả nằm trong khoảng giá hợp lệ | Hậu điều kiện, số học, bất biến |
| **Resource** | Mỗi stream owned được đóng trước khi hết vòng đời | Typestate, ownership, exceptional CFG |
| **Information flow** | Đầu vào không tin cậy không tới SQL sink bằng nối chuỗi | Taint source/sink + call graph |
| **Liveness/termination** | Tác vụ cuối cùng kết thúc | Bất biến giảm, mô hình thời gian/đồng thời |

Không phải cứ một công cụ ghi “quality” hay “security” là nó kiểm tra tất cả các loại thuộc tính trên.

## 3. Tiền điều kiện, hậu điều kiện và bất biến

Một cách viết chặt chẽ cho tính đúng của một đoạn lệnh `C` là **Hoare triple**:

```text
{P} C {Q}
```

Trong đó:

- `P` là **tiền điều kiện** (*precondition*) về trạng thái trước khi chạy `C`.
- `C` là thao tác hoặc đoạn chương trình cần xét.
- `Q` là **hậu điều kiện** (*postcondition*) về trạng thái sau khi `C` kết thúc bình thường.

Với **partial correctness**, phát biểu thường có nghĩa: nếu `P` đúng và `C` **kết thúc bình thường**, thì `Q` đúng. Phát biểu này **không tự bảo đảm `C` sẽ kết thúc**. **Total correctness** còn đòi hỏi tính dừng theo mô hình và tiền điều kiện, cùng những yêu cầu khác tùy cách định nghĩa về đường ngoại lệ.

### 3.1. Ví dụ tính giá sau giảm

Đặc tả giả định:

- `price` là giá không âm, tính theo đơn vị tiền nhỏ nhất.
- `discountPercent` là số phần trăm nguyên từ 0 đến 100.
- Kết quả là phần giá còn lại, **làm tròn xuống** số đơn vị tiền nguyên.
- Các đầu vào không hợp lệ được từ chối rõ ràng.

```java
static int discountedPrice(int price, int discountPercent) {
    if (price < 0 || discountPercent < 0 || discountPercent > 100) {
        throw new IllegalArgumentException("invalid discount input");
    }

    return (int) (((long) price * (100 - discountPercent)) / 100);
}
```

Với miền đầu vào hợp lệ và không tính đến vấn đề tiến trình bị dừng bất thường từ môi trường, ta có thể nêu:

```text
P:
  0 <= price <= Integer.MAX_VALUE
  0 <= discountPercent <= 100

Q:
  result == floor(price * (100 - discountPercent) / 100)
  0 <= result <= price
```

Trong `Q`, phép nhân và phép chia được hiểu theo **số nguyên toán học** để diễn đạt đặc tả nghiệp vụ. Mã Java chuyển `price` sang `long` **trước phép nhân**, nên tích lớn nhất không vượt `Integer.MAX_VALUE * 100` và nằm trong `long`. Phép chia với các số không âm cắt phần thập phân về 0, bằng làm tròn xuống. Kết quả không vượt `price`, nên phép ép về `int` giữ nguyên giá trị.

### 3.2. Điều quan trọng: P phải có căn cứ

Nếu ai đó viết “giả sử `discountPercent` luôn từ 0 tới 100” nhưng dữ liệu đến trực tiếp từ HTTP và không có validation, **không được tự xem P là sự thật**.

Để áp dụng kết luận:

1. Chỉ rõ ai có trách nhiệm bảo đảm `P`.
2. Xác nhận guard, annotation, API contract hoặc bằng chứng gọi hàm thực sự thiết lập `P`.
3. Kiểm tra `P` được duy trì tại điểm sử dụng.
4. Nếu `P` có thể sai, phải kiểm tra riêng đường không hợp lệ và hành vi cần có.

Trong ví dụ, phương thức chủ động kiểm tra đầu vào và ném ngoại lệ trước tính toán; nhờ đó phần tính giá **chỉ chạy trên miền P** theo mã hiện tại.

### 3.3. Bất biến (*invariant*) nối nhiều bước

Một vòng lặp thường cần bất biến được duy trì sau mỗi lượt:

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            count++;
        }
    }
    return count;
}
```

Nếu giả định `values != null`, ta có bất biến:

```text
0 <= i <= values.length
0 <= count <= i
count == số phần tử dương trong values[0..i-1]
```

Bất biến này giúp lập luận rằng kết quả cuối là số phần tử dương. Nhưng **`values != null` là tiền điều kiện cần nêu**, còn bảo đảm không tràn `count` gắn với giới hạn thực của độ dài mảng và vòng lặp.

Không thể kết luận tính đúng chỉ từ việc code có `for` và `count++`. Cần đặc tả kết quả và bất biến phù hợp.

## 4. Phạm vi: chính xác là đang kiểm tra phần nào?

Một phát biểu tính đúng nên xác định ít nhất các chiều phạm vi sau:

| Chiều phạm vi | Câu hỏi cần trả lời | Vì sao quan trọng |
| --- | --- | --- |
| **Điểm vào** | Những method, endpoint hoặc event handler nào được xét? | Một entrypoint khác có thể đưa giá trị nguy hiểm vào |
| **Đường thực thi** | Có xét mọi nhánh, vòng lặp, recursion hay giới hạn độ sâu? | Các đường chưa duyệt có thể chứa vi phạm |
| **Đầu vào** | `int` bất kỳ hay chỉ giá trị qua validation? Có xét `null`? | Tiền điều kiện hẹp tạo bảo đảm hẹp |
| **Luồng điều khiển** | Có mô hình hóa `throw`, `catch`, `finally`, try-with-resources? | Lỗi có thể nằm trên đường ngoại lệ |
| **Lời gọi** | Phân tích nội hàm, liên hàm, call graph bảo thủ hay thư viện tóm tắt? | Bug có thể nằm sau ranh giới method |
| **Trạng thái heap** | Có points-to, alias, field, array, escape không? | Hai tham chiếu có thể là cùng đối tượng |
| **Đồng thời** | Có xét thread khác, interleaving, happens-before không? | Kết quả đơn luồng không tự bảo đảm race freedom |
| **Nền tảng** | Java/JVM version, thư viện, hệ điều hành, cấu hình nào? | Runtime thực có thể khác mô hình |
| **Thời gian/tài nguyên** | Có chứng minh termination, stack/heap budget không? | Logic hợp lệ chưa bảo đảm không OOM/StackOverflow |
| **Thuộc tính ngoài mã** | Có kiểm tra quyền, bí mật, yêu cầu nghiệp vụ không? | Code đúng cú pháp không tự đáp ứng nghiệp vụ |

### 4.1. “Mọi đường” cần được định nghĩa rõ

Một phân tích symbolic execution có thể giải tất cả truy vấn **nó đã tạo ra** nhưng vẫn bỏ qua đường do giới hạn unroll vòng lặp, chiều sâu đệ quy hoặc timeout. Khi đó:

```text
“Không có truy vấn gây lỗi đã được giải thành SAT”
≠
“Không tồn tại đường chạy gây lỗi trong toàn bộ chương trình”
```

Kết luận chỉ mạnh khi **độ bao phủ của việc sinh truy vấn** và **tính đúng của mô hình** cũng được giải thích.

### 4.2. Phạm vi nội phương thức và liên phương thức

```java
static String fetch(String id) {
    return repositoryLookup(id);
}

static int length(String id) {
    return fetch(id).length();
}
```

Nếu công cụ không biết hợp đồng của `repositoryLookup`, nó có thể coi kết quả là `MAYBE_NULL` và cảnh báo. Nếu công cụ đã chứng minh `repositoryLookup` không trả `null` trên mọi đường trả về bình thường theo mô hình, nó có thể loại cảnh báo **do return null** tại call site này.

Tuy vậy, kết luận không bao hàm:

- `repositoryLookup` không ném ngoại lệ.
- Repository luôn có kết nối mạng/DB.
- `id` là hợp lệ hoặc caller được quyền truy cập.
- Caller không bị hủy, timeout hoặc giới hạn tài nguyên.

Một **summary trả về non-null** không phải hợp đồng toàn diện về mọi hiệu ứng của callee.

### 4.3. Phạm vi đơn luồng và đa luồng

```java
final class Counter {
    int count;

    void increment() {
        count++;
    }
}
```

Trong một lời gọi tuần tự, `count++` đọc rồi ghi lại giá trị. Điều đó không đủ để chứng minh **không mất cập nhật** nếu nhiều thread gọi đồng thời, vì phép tăng không nguyên tử theo ngữ nghĩa Java thông thường.

Muốn khẳng định an toàn đồng thời, phải xét chính sách thread, đồng bộ và Java Memory Model. Kết quả từ một analyzer chỉ có CFG đơn luồng **không tự mở rộng** sang tính đúng dưới mọi interleaving.

## 5. Giả định: điều gì được xem là đúng trước khi chứng minh?

**Giả định** là điều kiện được đưa vào mô hình mà bản thân phép phân tích có thể **không chứng minh từ code đang xét**. Ví dụ:

- “Đầu vào `orderId` đã được xác thực.”
- “Object này không bao giờ là `null`.”
- “Thư viện thứ ba trả chuỗi khác `null`.”
- “Chỉ có một thread truy cập đối tượng.”
- “Một method annotated `@Pure` thực sự không có side effect.”
- “Không có code được tải động hoặc reflection cần xét.”
- “Môi trường triển khai luôn cung cấp secret/config cần thiết.”

Giả định giúp bài toán kiểm chứng khả thi, nhưng nếu **không khớp runtime**, kết luận có thể không còn giá trị.

### 5.1. Giả định có thể được chứng minh ở ranh giới khác

```java
static int squareNonNegative(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value < 0");
    }
    return value * value;
}
```

Guard chứng minh `value >= 0` ở nhánh tính toán. Nhưng thuộc tính “`result >= 0`” **không được chứng minh** chỉ bằng guard này vì `int` multiplication có thể tràn và cho kết quả âm.

Với `value = 50_000`, tích toán học `2_500_000_000` vượt `Integer.MAX_VALUE`; kết quả `int` Java bị wrap và là số âm. Do đó, kết luận “đầu vào không âm ⇒ bình phương không âm” **sai trong ngữ nghĩa Java `int`**.

Nếu muốn trả kết quả dưới dạng `long`:

```java
static long squareNonNegative(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value < 0");
    }
    return (long) value * value;
}
```

Với `value` trong `[0, Integer.MAX_VALUE]`, tích tối đa nhỏ hơn `Long.MAX_VALUE` nên không tràn `long`. Ở đây giả định về miền `int` và lựa chọn kiểu dữ liệu là thành phần của lập luận, không phải chi tiết triển khai có thể bỏ qua.

### 5.2. Kiểu dữ liệu Java không phải số học vô hạn

| Chủ đề | Ngữ nghĩa thực của Java | Sai lầm khi suy luận |
| --- | --- | --- |
| `int` | Số nguyên có dấu 32-bit; phép cộng/nhân có thể tràn | Dùng số nguyên toán học không giới hạn |
| `long` | Số nguyên có dấu 64-bit; cũng có thể tràn | Cho rằng chuyển sang `long` loại mọi tràn số |
| Chia số nguyên | Cắt phần thập phân về 0 | Mặc định làm tròn xuống cho mọi dấu |
| `null` | Tham chiếu có thể `null` nếu không có đảm bảo khác | Dựa vào tên biến hoặc annotation chưa được thực thi |
| Mảng | Có kiểm tra biên và có thể ném ngoại lệ | Giả sử chỉ số từ vòng lặp luôn hợp lệ dù mảng/alias thay đổi |
| Floating point | Có `NaN`, infinities, ±0 và làm tròn | Dùng luật số thực toán học không điều kiện |
| Thư viện | Có hợp đồng, ngoại lệ và side effect riêng | Coi mọi lời gọi như hàm thuần |

**Không nên gọi một chứng minh là “sound cho Java”** nếu mô hình số học, exception hoặc heap chỉ tương đương một phần của ngữ nghĩa Java thực.

### 5.3. Không được “mượn” kết quả từ annotation không đáng tin

Một annotation hay tài liệu có thể tuyên bố `@NonNull`, `@Pure` hoặc “thread safe”. Những công cụ khác nhau có thể:

- Kiểm tra việc thực thi hợp đồng trong method.
- Tin annotation như giả định.
- Không hỗ trợ annotation đó.
- Chỉ áp dụng annotation trên một phần luồng dữ liệu.

Vì vậy, báo cáo phân tích nên ghi rõ **nguồn giả định** và liệu nó đã được **xác minh** hay chỉ **được tin tưởng**.

## 6. Bảo đảm của phân tích tĩnh: soundness và completeness

Trong ngữ cảnh kiểm chứng thuộc tính an toàn, một phân tích **sound** theo hướng *over-approximation* giữ đủ mọi trạng thái có thể đạt tới trong mô hình, dù có thể đưa thêm trạng thái không thực tế.

Nếu:

```text
ReachableConcreteStates ⊆ AbstractStatesRepresented
```

và **không** có trạng thái xấu nào trong tập bên phải, ta có thể kết luận **không có trạng thái xấu** trong tập thực ở bên trái, **theo ngữ nghĩa và giả định đã chọn**.

Nhưng nếu tập trừu tượng chứa trạng thái xấu, điều đó **chưa chứng minh trạng thái đó reachable**. Nó có thể chỉ là hệ quả mất độ chính xác.

### 6.1. Ví dụ false positive do xấp xỉ

```java
static int divideBySign(boolean flag) {
    int divisor = flag ? -1 : 1;
    return 100 / divisor;
}
```

Tập mẫu số thực là `{-1, 1}`, không có 0. Nếu analyzer dùng miền khoảng đơn, sau khi hợp nhánh nó có thể lấy `[-1, 1]`, khoảng này chứa 0. Một rule chia cho 0 có thể cảnh báo vì **không loại trừ được** 0.

Đây có thể là **false positive** dù phép over-approximation vẫn sound: mô hình rộng hơn hành vi thật. Phải kiểm tra điều kiện đường đi trước khi kết luận.

### 6.2. False negative và giả định phân tích sai

```java
static int readLength(String input) {
    return input.length();
}
```

Nếu lời gọi có thể truyền `null` và không có guard, chương trình có đường gây `NullPointerException`. Một công cụ bỏ qua nullness trong phương thức này, tin annotation không có căn cứ hoặc không phân tích entrypoint liên quan có thể **không cảnh báo**.

Không phải mọi analyzer Java có cam kết sound toàn diện. Có công cụ chủ yếu tìm **mẫu lỗi phổ biến** với heuristic để tối ưu tốc độ và tỷ lệ cảnh báo hữu ích. Phải đọc tài liệu của từng rule, phạm vi và giới hạn cụ thể, không suy ra bảo đảm từ nhãn “static analysis”.

### 6.3. “Complete” cần biết đang dùng nghĩa nào

Trong logic và công cụ kiểm chứng, thuật ngữ **complete** có thể được dùng theo những nghĩa khác nhau: một thủ tục quyết định có thể giải được tất cả công thức trong một lớp lý thuyết, hoặc một cơ chế phát hiện có thể tìm được mọi vi phạm trong phạm vi đã xác định.

Để tránh mơ hồ, báo cáo nên ghi trực tiếp:

- Công cụ có **bao phủ đầy đủ hành vi liên quan** trong scope không?
- Nếu có lỗi thật trong scope, quy trình có **bảo đảm phát hiện** không?
- Nếu báo có lỗi, có **bảo đảm tồn tại phản ví dụ thực tế** không?
- Với UNKNOWN/timeout, kết quả có được giữ là **chưa kết luận** không?

Đừng sử dụng “complete” như từ đồng nghĩa với “chạy xong tiến trình”.

### 6.4. Bốn trạng thái báo cáo cần tách bạch

| Trạng thái công việc | Bằng chứng | Kết luận thích hợp |
| --- | --- | --- |
| **Đã chứng minh một thuộc tính trong scope** | Chứng minh/UNSAT toàn bộ nghĩa vụ liên quan trên mô hình sound, đầy đủ theo scope | Thuộc tính giữ **trong scope và giả định** |
| **Đã tìm lỗi có thể tái hiện** | Đường lỗi và đầu vào hợp lệ chạy thực tế hoặc bằng chứng tin cậy tương đương | Có vi phạm cụ thể cần xử lý |
| **Có cảnh báo chưa xác nhận** | Mô hình bảo thủ cho đường có thể vi phạm | Cần điều tra đường đi và giả định |
| **Chưa xác định/không hoàn tất** | Timeout, thiếu mô hình, giới hạn độ sâu hoặc rule không chạy | Không được khẳng định an toàn hoặc có lỗi |

Trạng thái “không có cảnh báo” có thể rơi vào nhiều hàng khác nhau tùy cam kết và độ bao phủ thực sự của công cụ.

## 7. SAT, UNSAT, UNKNOWN: luôn gắn với truy vấn

Với thực thi ký hiệu, một cách kiểm tra thuộc tính `Q` tại điểm được chọn là tìm **phản ví dụ**:

```text
PC ∧ NOT(Q)
```

Trong đó `PC` là điều kiện đường đi và `Q` là thuộc tính cần đúng.

- **SAT:** công thức có nghiệm trong mô hình; đó là **ứng viên phản ví dụ** cho `Q`.
- **UNSAT:** không có nghiệm vi phạm `Q` trên đường đã mã hóa.
- **UNKNOWN:** solver chưa kết luận được công thức có nghiệm hay không.

Ví dụ:

```java
static int ratio(int total, int count) {
    if (count <= 0) {
        return 0;
    }
    return total / count;
}
```

Tại phép chia, `PC` có `count > 0`. Với `Q = (count != 0)`:

```text
PC ∧ NOT(Q)
= (count > 0) ∧ (count == 0)
= UNSAT
```

Truy vấn UNSAT ở đây chứng minh không thể chia cho 0 tại phép chia **trên đường đã xét**. Nếu các đường tới phép chia đã bao phủ đầy đủ và mô hình đúng, có thể nâng kết luận thành thuộc tính an toàn tại lệnh này.

### 7.1. UNSAT không có nghĩa mọi đường của cả ứng dụng đều an toàn

Nếu một analyzer chỉ duyệt các đường có không quá 3 lần lặp, kết quả UNSAT nói về **những trường hợp được mô hình hóa trong giới hạn đó**, trừ khi có thêm bất biến/chứng minh rằng không còn trường hợp khác.

Nếu solver trả UNSAT cho 100 truy vấn nhưng symbolic executor bỏ dở đường thứ 101 do timeout, kết quả toàn hệ thống **chưa hoàn tất**, không phải UNSAT cho mọi hành vi.

### 7.2. SAT không luôn đồng nghĩa một lỗi thực đã được tái hiện

Một mô hình symbolic có thể:

- Xấp xỉ chuỗi/heap quá rộng.
- Thiếu ràng buộc về đối tượng hoặc alias.
- Không mô hình hóa chính xác exception.
- Không khớp bản thư viện đang chạy.
- Thiếu ràng buộc từ validation ở entrypoint thực tế.

Khi đó solver SAT với công thức đã xây, nhưng phản ví dụ có thể không khả thi trên JVM thực. Hãy cố tái hiện đầu vào và đường chạy trước khi khẳng định lỗi.

### 7.3. UNKNOWN là một kết quả cần báo cáo rõ

UNKNOWN không phải “an toàn vì chưa tìm được lỗi”, cũng không phải “có lỗi”. Nó có thể xuất hiện do timeout, thiếu hỗ trợ lý thuyết hoặc hết ngân sách tài nguyên. Hệ thống báo cáo nên giữ trạng thái **INCONCLUSIVE**, kèm nguyên nhân và phần scope chưa được giải quyết.

## 8. Ca nghiên cứu: thuộc tính hẹp nhưng kết quả sai nghiệp vụ

Giả sử hệ thống tính giá cuối cùng:

```java
static int amountAfterDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    return price * (100 - percent) / 100;
}
```

Công cụ có thể chứng minh:

- `100 - percent` nằm trong `[0,100]` trên đường tính.
- Mẫu số của phép chia cuối là hằng 100, **không thể bằng 0**.
- Các điều kiện input không hợp lệ được kiểm tra trước phép tính.

Nhưng điều đó **không chứng minh kết quả đúng nghiệp vụ**: phép nhân `int` có thể tràn.

### 8.1. Một phản ví dụ

Với `price = 50_000_000` và `percent = 10`, kết quả toán học là:

```text
price * (100 - percent) = 4,500,000,000
amount = floor(4,500,000,000 / 100) = 45,000,000
```

Tích vượt giới hạn `int` Java. Phép nhân thực hiện trước phép chia và có thể tràn, làm kết quả của biểu thức `int` **không bằng 45.000.000**.

Một rule “không chia cho 0” có thể **PASS hoàn toàn đúng** trong khi yêu cầu tính giá vẫn thất bại.

### 8.2. Sửa mã và điều chỉnh phát biểu bảo đảm

```java
static int amountAfterDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    return (int) (((long) price * (100 - percent)) / 100);
}
```

Để nói phiên bản sửa đúng, cần nêu:

**Thuộc tính Q:** với `price` và `percent` hợp lệ, trả `floor(price * (100 - percent) / 100)` trên số nguyên toán học và `result` thuộc `[0,price]`.

**Phạm vi:** mọi lời gọi phương thức với đầu vào Java `int`, theo luồng kết thúc bình thường của nhánh tính. Với đầu vào không hợp lệ, phương thức ném `IllegalArgumentException`.

**Giả định:** ngữ nghĩa Java của phép ép `(long)`, phép nhân/chia số nguyên; không có thao tác đồng thời hoặc thư viện ảnh hưởng tới kết quả trong phương thức này.

**Lý do:** `price` không âm và tối đa là `Integer.MAX_VALUE`, `(100-percent)` nằm trong `[0,100]`, nên tích nằm trong miền `long`. Chia cho 100 không âm tạo phần nguyên theo đúng đặc tả làm tròn xuống. Kết quả không vượt `price` nên ép về `int` không làm thay đổi kết quả.

Nếu nghiệp vụ yêu cầu **làm tròn tới đơn vị gần nhất**, vẫn cần đặc tả và phép tính khác. Một chứng minh toán học chỉ đúng **đối với Q đã nêu**.

### 8.3. Kiểm thử hỗ trợ, nhưng không thay đặc tả

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DiscountTest {

    static int amountAfterDiscount(int price, int percent) {
        if (price < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid input");
        }
        return (int) (((long) price * (100 - percent)) / 100);
    }

    @Test
    void computesLargeValidPrice() {
        assertEquals(45_000_000, amountAfterDiscount(50_000_000, 10));
    }

    @Test
    void supportsBoundaryDiscounts() {
        assertEquals(0, amountAfterDiscount(300, 100));
        assertEquals(300, amountAfterDiscount(300, 0));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(IllegalArgumentException.class,
                () -> amountAfterDiscount(100, 101));
    }
}
```

Những test này kiểm tra vài trường hợp quan trọng, gồm giá trị từng gây tràn. **Không được tuyên bố “đã chứng minh đúng với mọi `int`” chỉ vì ba test pass**. Phép lập luận theo miền và ngữ nghĩa số học mới là phần cần thiết để đi đến tuyên bố tổng quát như trên.

## 9. Thuộc tính bảo mật đòi hỏi phạm vi dữ liệu và mô hình thư viện

Xét:

```java
static ResultSet findUser(Connection connection, String name)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE username='" + name + "'";
    Statement statement = connection.createStatement();
    return statement.executeQuery(sql);
}
```

Một cảnh báo SQL injection không chỉ phụ thuộc vào việc có nối chuỗi. Để phát biểu thuộc tính bảo mật, cần làm rõ:

- **Source:** `name` có được truyền từ HTTP hoặc nguồn không tin cậy không?
- **Sink:** `Statement.executeQuery` có được dùng để thực thi SQL với cấu trúc do chuỗi quyết định không?
- **Phạm vi:** chỉ phương thức này hay cả controller/service/repository?
- **Giả định thư viện:** analyzer có mô hình hóa JDBC, truy vấn động và cách các driver thực thi SQL không?
- **Điều kiện bảo mật:** dữ liệu người dùng có thể thay đổi **cú pháp truy vấn** hay chỉ được đưa vào như **giá trị tham số**?

Cách thiết kế an toàn hơn là tham số hóa:

```java
static void printMatchingUsers(Connection connection, String name)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE username = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }
}
```

Truy vấn được tham số hóa giúp tách dữ liệu đầu vào khỏi cấu trúc SQL. Tuy nhiên, nó **không tự chứng minh**:

- Người gọi được quyền xem tài khoản đó.
- Không lộ dữ liệu qua log.
- Không có SQL injection ở câu truy vấn khác.
- Không có lộ dữ liệu do cấu hình quyền database.
- Mọi resource khác trong ứng dụng đều được đóng.

### 9.1. Taint analysis có thể bỏ sót hoặc báo giả

Nếu analyzer không biết `request.getParameter` là source hoặc không mô hình hóa đúng sink JDBC, nó có thể bỏ sót đường nguy hiểm (*false negative*). Nếu coi một chuỗi đã được ràng buộc bằng placeholder là vẫn có thể thay đổi cấu trúc SQL, nó có thể báo giả (*false positive*).

Kết luận “không có injection” phải được ghi theo **loại injection, các source/sink, entrypoint, call graph và mô hình thư viện đã được xét**, không phải chỉ theo việc công cụ chạy thành công.

## 10. Resource, alias và ngoại lệ: một ví dụ về phạm vi bị bỏ sót

```java
static int firstByte(Path path, boolean skip) throws IOException {
    InputStream stream = Files.newInputStream(path);

    if (skip) {
        return -1;
    }

    int value = stream.read();
    stream.close();
    return value;
}
```

Chỉ nhìn đường bình thường `skip == false` và giả định `read` luôn hoàn thành có thể thấy `close()`. Nhưng thuộc tính **“tài nguyên owned luôn được đóng khi phương thức kết thúc”** thất bại ở:

- Nhánh `skip == true` trả sớm.
- Đường `read()` ném `IOException`, làm bỏ qua `close()`.

Một bản sửa:

```java
static int firstByte(Path path, boolean skip) throws IOException {
    if (skip) {
        return -1;
    }
    try (InputStream stream = Files.newInputStream(path)) {
        return stream.read();
    }
}
```

Để đánh giá thuộc tính resource, cần xem **đường ngoại lệ**, trách nhiệm ownership và nghĩa vụ đóng. Trong các API khác, có thể có alias hoặc ownership transfer: một stream trả về cho caller còn mở **không mặc nhiên là leak ở factory**.

“Có một lệnh `close` trong source” không đủ làm bằng chứng về vòng đời tài nguyên đúng.

### 10.1. Phân tích có bao gồm exception không?

Một CFG chỉ xét cạnh bình thường có thể không đưa ra đường chuyển điều khiển khi `read` ném ngoại lệ. Nếu muốn kiểm tra leak theo mọi đường thoát, **exceptional CFG** hoặc mô hình tác dụng tương đương là yêu cầu quan trọng.

Cũng cần hỏi `close` có thể ném ngoại lệ và hợp đồng sau lỗi đóng là gì. `try-with-resources` bảo đảm cơ chế **cố gắng đóng theo cấu trúc của ngôn ngữ** trên các đường thoát đã định; nó không tự bảo đảm mọi close của mọi thư viện luôn thành công.

## 11. Thiết kế một “tuyên bố tính đúng” có thể kiểm tra lại

Một phát biểu dùng được trong code review hoặc báo cáo phân tích nên có cấu trúc:

```text
CLAIM_ID:
PROPERTY:
SCOPE:
ASSUMPTIONS:
SEMANTICS:
ANALYSIS_METHOD:
EVIDENCE:
RESULT:
EXCLUSIONS:
TOOL_AND_VERSION:
```

Ví dụ minh họa cho `amountAfterDiscount` đã sửa:

```text
CLAIM_ID: DISCOUNT-001

PROPERTY:
  Với giá và phần trăm giảm hợp lệ, trả về
  floor(price * (100 - percent) / 100) và 0 <= result <= price.

SCOPE:
  Phương thức amountAfterDiscount(int, int);
  đường trả về bình thường với mọi đầu vào hợp lệ trong miền int.

ASSUMPTIONS:
  price >= 0;
  percent thuộc [0, 100];
  đầu vào không hợp lệ phải ném IllegalArgumentException.

SEMANTICS:
  Java int có dấu 32-bit;
  long có dấu 64-bit;
  phép ép long trước nhân; phép chia nguyên cắt về 0.

ANALYSIS_METHOD:
  Kiểm tra guard và giới hạn toán học của từng phép tính;
  đối chiếu test biên và mã Java.

EVIDENCE:
  (long)price * (100 - percent) nằm trong miền long;
  tích không âm; quotient nằm trong [0, price];
  phép ép về int không tràn giá trị.

RESULT:
  Thuộc tính đã nêu giữ theo giả định/mô hình.

EXCLUSIONS:
  Không chứng minh rounding mode khác;
  không xét quyền truy cập, concurrency hoặc lỗi phần cứng.

TOOL_AND_VERSION:
  Không sử dụng solver/analyzer trong ví dụ minh họa này;
  cần điền thông tin thực nếu báo cáo từ công cụ.
```

Tuyên bố này **không cố biến toàn bộ chương trình thành “đã được chứng minh đúng”**. Nó có thể được kiểm tra từng phần và cập nhật khi yêu cầu hay code thay đổi.

### 11.1. Viết kết luận đúng mức bằng chứng

| Bằng chứng đang có | Cách diễn đạt phù hợp | Cách diễn đạt quá mức |
| --- | --- | --- |
| Ba test JUnit pass | “Các trường hợp đã kiểm thử đều pass” | “Đúng với mọi đầu vào” |
| Rule nullness không báo trong phương thức | “Không phát hiện vấn đề theo rule/phạm vi đã chạy” | “Không thể có NPE ở đâu trong ứng dụng” |
| UNSAT cho `PC ∧ bad` ở một vị trí | “Không có nghiệm gây lỗi tại vị trí này trong mô hình và PC đã xét” | “Mọi API an toàn tuyệt đối” |
| Model SAT có thể tái hiện lỗi | “Có phản ví dụ cụ thể cho thuộc tính P” | “Toàn bộ chương trình sai ở mọi đường” |
| Analyzer timeout | “Chưa có kết luận do giới hạn” | “Không tìm thấy lỗi nên PASS” |
| Review xác nhận tiền điều kiện | “Hợp đồng đầu vào được bảo đảm tại entrypoint đã xét” | “Mọi caller trong tương lai đều bảo đảm hợp đồng” |

Khả năng **nêu chính xác giới hạn** là một phần của năng lực kỹ thuật, không phải dấu hiệu của sự thiếu chắc chắn vô ích.

## 12. Cách đọc một cảnh báo trước khi sửa hoặc suppress

Khi analyzer đưa ra cảnh báo, có thể xử lý theo thứ tự sau:

1. **Đọc rule ID và thuộc tính.** Rule đang tìm lỗi cụ thể nào: NPE, SQL injection, dead store, resource leak hay một bug pattern heuristic?
2. **Xác định điểm chương trình.** Lỗi được nêu ở đâu? Tài nguyên/biến nào liên quan?
3. **Kiểm tra phạm vi.** Có đi qua caller/callee, ngoại lệ, vòng lặp và các entrypoint phù hợp không?
4. **Tìm giả định ngầm.** Annotation, mô hình API, tiền điều kiện, loại object hoặc kiểu số nào đang được tin tưởng?
5. **Lần theo đường dữ liệu và điều khiển.** Có một đường thực tế từ đầu vào đến điểm lỗi không? Điều kiện nào làm nó khả thi/bất khả thi?
6. **Xác nhận bằng chứng.** Nếu có phản ví dụ, thử tái hiện. Nếu cảnh báo có thể là false positive, chứng minh đường bị loại bỏ bằng điều kiện có căn cứ.
7. **Ưu tiên sửa lỗi thực.** Không chỉ che cảnh báo; sửa guard, hợp đồng, quyền sở hữu, truy vấn tham số hóa hoặc logic nghiệp vụ tùy trường hợp.
8. **Ghi lý do suppression hẹp nếu cần.** Nêu bất biến/giả định và phạm vi; tránh suppress toàn bộ nhóm rule vì một false positive.
9. **Chạy lại phân tích và kiểm thử.** Kiểm tra bản sửa không tạo đường lỗi mới.
10. **Lưu dấu vết.** Rule, phiên bản tool, cấu hình và phạm vi kiểm tra cần có trong PR/CI để người sau đối chiếu.

### 12.1. False positive không đồng nghĩa “công cụ vô ích”

Cảnh báo giả có thể là giá phải trả của xấp xỉ bảo thủ. Ví dụ, miền khoảng chứa 0 dù đường thực chỉ có giá trị `-1` hoặc `1`. Nếu công cụ không giữ được quan hệ nhánh, nó phải thận trọng khi suy luận.

Phản ứng đúng là **xác minh giả định và đường đi**. Không nên tắt toàn bộ nullness, taint hay resource analysis vì một cảnh báo không khả thi.

### 12.2. Không có cảnh báo không đồng nghĩa “đã kiểm chứng”

Rule có thể không được bật, class chưa được phân tích, thư viện thiếu mô hình hoặc công cụ dừng sớm. Khi một CI pipeline chạy thành công, hãy hỏi thêm **đã chạy những rule nào trên những module nào với các giới hạn nào**.

## 13. Đưa tuyên bố tính đúng vào build, IDE và CI Java

### 13.1. IDE: gắn thuộc tính với đoạn mã nhỏ nhất

Trong IDE, khi thấy cảnh báo `Possible null dereference`, đừng bắt đầu bằng câu “IDE sai”. Hãy xác định:

- Biến nào có thể `null`?
- Giá trị đó đến từ nơi nào?
- Guard có bao phủ mọi đường tới dereference không?
- Có lời gọi thư viện hoặc alias thay đổi điều kiện không?
- Vị trí bị cảnh báo có thể thực thi dưới input hợp lệ không?

Lập luận này thường giúp sửa lỗi nhanh hơn việc đổi annotation hoặc suppress một cách máy móc.

### 13.2. Build: bảo đảm cấu hình analyzer được thực thi

Ví dụ một lệnh Maven quen thuộc:

```bash
mvn -B clean verify
```

Lệnh này chạy lifecycle và các plugin đã cấu hình. Nó **không tự động bật** mọi rule của SpotBugs, PMD hoặc SonarJava. Công cụ phân tích bytecode cần chạy sau biên dịch ra `.class`; công cụ phân tích source có thể có yêu cầu riêng về classpath, JDK và cấu hình.

Muốn so sánh báo cáo qua các lần chạy, cần kiểm soát:

- Phiên bản JDK và cách build.
- Phiên bản analyzer và bộ rule.
- Module, source set và artifact được quét.
- Ngưỡng cảnh báo, suppression, baseline.
- Thư viện, annotation và cấu hình framework.
- Timeout, memory limit, depth limit, tùy khả năng công cụ.

Nếu cấu hình thay đổi, phạm vi và độ chính xác kết luận cũng có thể thay đổi.

### 13.3. CI: tránh “xanh giả”

Một pipeline chỉ chặn build khi có cảnh báo nghiêm trọng là **chính sách kiểm soát chất lượng**, không tự nó là chứng minh toàn hệ thống đúng. Có thể phân loại:

| Trạng thái CI/triage | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Verified violation** | Có lỗi được xác nhận trong phạm vi kiểm tra | Ưu tiên sửa và thêm test hồi quy |
| **Potential violation** | Có đường có thể gây lỗi nhưng chưa xác thực | Điều tra và kiểm soát rủi ro |
| **Proved for property/scope** | Có bằng chứng đủ để loại vi phạm theo giả định | Ghi rõ property, scope, assumptions |
| **Inconclusive** | Timeout, thiếu mô hình hoặc phân tích chưa xong | Báo chưa kết luận, không coi là chứng minh |
| **No reported issue** | Công cụ không phát hiện theo rule đã chạy | Không diễn đạt như bảo đảm tuyệt đối |

Hãy ưu tiên quy trình **biên dịch → phân tích tĩnh → kiểm thử → review bằng chứng → quyết định merge**. Sự kết hợp này giúp nhận diện cả lỗi lập trình và sai lệch nghiệp vụ mà một rule riêng lẻ không bao phủ.

## 14. Bài tập thực hành

### Bài 1 — Đặt lại phát biểu quá rộng

Một báo cáo viết:

> “Analyzer không báo NPE, vì vậy ứng dụng hoàn toàn an toàn.”

**Yêu cầu:** viết lại cho chính xác hơn.

**Gợi ý giải:** “Trong các phương thức/module được quét, với phiên bản, rule và mô hình nullness đã cấu hình, analyzer không phát hiện NPE. Điều này không chứng minh các thuộc tính khác, những đường chưa được phân tích hoặc những lời gọi thư viện thiếu mô hình đều an toàn.”

### Bài 2 — Phân biệt tiền điều kiện với bảo đảm do code thiết lập

```java
static int twice(int number) {
    return number * 2;
}
```

Có người nói “`number >= 0` nên kết quả luôn >= 0”.

**Yêu cầu:** nêu hai vấn đề trong lập luận.

**Gợi ý giải:** (1) Không thấy bằng chứng rằng mọi caller bảo đảm `number >= 0`; đó là giả định chưa chứng minh. (2) Ngay cả khi `number >= 0`, phép nhân `int` có thể tràn và tạo kết quả âm. Muốn bảo đảm kết quả không âm theo toán học cho toàn miền `int` không âm, có thể trả `long` với phép ép trước nhân.

### Bài 3 — Viết truy vấn phản ví dụ

```java
static int ratio(int total, int units) {
    if (units <= 0) {
        throw new IllegalArgumentException();
    }
    return total / units;
}
```

**Yêu cầu:** viết `PC ∧ bad` để tìm chia cho 0 tại `return`. Kết quả SAT hay UNSAT?

**Gợi ý giải:** `PC = units > 0`; `bad = units == 0`; truy vấn `units > 0 ∧ units == 0` là **UNSAT**. Kết luận áp dụng cho vị trí chia đã xét, không tự chứng minh công thức tỉ lệ đúng nghiệp vụ.

### Bài 4 — Đường ngoại lệ làm thay đổi phạm vi kết luận

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

**Yêu cầu:** vì sao nói “luôn đóng stream trước khi trả” là quá mạnh?

**Gợi ý giải:** nếu `readAllBytes` ném exception, `close` không chạy. Tuyên bố bỏ qua đường ngoại lệ. Có thể dùng `try-with-resources` để bảo đảm cơ chế đóng được gọi khi rời block; vẫn cần xét hợp đồng của `close` nếu quan tâm hiệu quả giải phóng thực tế.

### Bài 5 — “Đúng” theo hai đặc tả khác nhau

```java
static int half(int number) {
    return number / 2;
}
```

**Yêu cầu:** `half(-3)` trả bao nhiêu? Nó đúng nếu yêu cầu là “chia nguyên theo Java” không? Nó đúng nếu yêu cầu là “làm tròn xuống theo toán học” không?

**Gợi ý giải:** Java trả `-1` (cắt phần thập phân về 0). Theo đặc tả chia nguyên Java thì đúng; theo đặc tả `floor(-3 / 2) = -2` thì sai. Không được nói “phép chia sai” nếu chưa nêu quy tắc làm tròn.

### Bài 6 — Thiếu mô hình thư viện

Một công cụ taint không báo vấn đề ở pipeline HTTP → helper → JDBC. Helper dùng reflection để gọi một thư viện xây dựng câu SQL nhưng analyzer không hỗ trợ kiểu gọi đó.

**Yêu cầu:** kết luận “không có SQL injection” có hợp lệ không?

**Gợi ý giải:** chưa. Call graph và mô hình thư viện thiếu đường qua reflection, nên có thể bỏ sót đường source → sink. Cần kiểm tra runtime/API, bảo đảm tham số hóa, mở rộng mô hình hoặc bổ sung đánh giá bảo mật khác; báo phạm vi chưa đủ.

### Bài 7 — UNSAT nhưng phân tích chưa hoàn thành

Một symbolic executor giải mọi truy vấn đã sinh ra là UNSAT nhưng chỉ unroll vòng lặp tối đa 5 lần.

**Yêu cầu:** có thể kết luận thuộc tính giữ cho mọi số vòng lặp không?

**Gợi ý giải:** không, trừ khi có thêm chứng minh rằng giới hạn 5 đủ bao phủ tất cả hành vi liên quan hoặc bất biến loại trừ lỗi ngoài giới hạn. UNSAT của các truy vấn đã giải không bao phủ những đường chưa sinh.

### Bài 8 — Viết checklist cho một yêu cầu nghiệp vụ

Yêu cầu: “Khi khách hàng chưa đăng nhập thì không được xem thông tin đơn hàng của người khác”.

**Yêu cầu:** nêu property, scope, assumptions và bằng chứng tối thiểu nên thu thập.

**Gợi ý giải:**

- **Property:** với request chưa xác thực, mọi đường trả dữ liệu đơn hàng nhạy cảm phải từ chối hoặc không tiết lộ nội dung.
- **Scope:** các endpoint xem đơn hàng, service/repository được gọi, cache và đường lỗi/exception có thể lộ dữ liệu.
- **Assumptions:** trạng thái xác thực đáng tin; middleware xử lý đúng; token/session và mapping user–order đúng theo hợp đồng.
- **Bằng chứng:** kiểm tra authorization ở mọi entrypoint, phân tích luồng tới sink trả response, test truy cập chéo tài khoản, review cache/exception/log. Một nullness checker sạch lỗi không đủ để chứng minh thuộc tính quyền truy cập này.

## 15. Checklist trước khi tuyên bố “đã đúng”

Trước khi chấp nhận một kết luận về tính đúng, hãy rà soát:

- [ ] **Thuộc tính** được diễn đạt rõ, có thể xác định điều kiện vi phạm.
- [ ] **Phạm vi** nêu cụ thể entrypoint, method/module, đường bình thường và đường ngoại lệ.
- [ ] **Miền đầu vào** và tiền điều kiện được ghi rõ; biết ai bảo đảm chúng.
- [ ] **Ngữ nghĩa Java** được mô hình đúng cho kiểu số, null, heap, exception và thư viện có liên quan.
- [ ] **Call graph/alias/concurrency** được xử lý ở độ sâu cần thiết cho thuộc tính.
- [ ] **Giới hạn phân tích** (timeout, unroll, recursion, rule coverage) được ghi nhận.
- [ ] **Kết quả** phân biệt lỗi được xác nhận, cảnh báo tiềm năng, chứng minh trong scope và chưa kết luận.
- [ ] **Bằng chứng** có thể kiểm tra lại: công thức, bất biến, đường đi, test, phiên bản công cụ và cấu hình.
- [ ] **Những gì chưa chứng minh** được nêu minh bạch.
- [ ] **CI/review** không đánh đồng “không thấy cảnh báo” với “an toàn tuyệt đối”.

## 16. Kết luận

- **Tính đúng phải gắn với đặc tả**, không phải chỉ với việc biên dịch, chạy được hoặc không có cảnh báo.
- Một tuyên bố kiểm chứng cần đủ **property — scope — assumptions — semantics — evidence**.
- **Partial correctness** và **total correctness** khác nhau ở yêu cầu kết thúc; kiểm tra một thuộc tính safety không tự chứng minh liveness, hiệu năng hay đúng nghiệp vụ.
- **Soundness** có ý nghĩa theo một mô hình và thuộc tính đã chọn. Xấp xỉ bảo thủ có thể sinh false positive; phạm vi, heuristic hoặc mô hình thiếu có thể tạo false negative.
- **SAT/UNSAT/UNKNOWN** nói về công thức cụ thể; mức bao phủ đường đi của symbolic executor là một vấn đề riêng.
- **Số học Java, ngoại lệ, alias, thư viện và concurrency** là các nguồn giả định quan trọng. Bỏ qua chúng có thể biến một kết luận hợp lệ trên mô hình thành kết luận sai về runtime.
- Đưa phân tích tĩnh vào IDE, build và CI là cách **thu thập bằng chứng và kiểm soát rủi ro**, không phải tạo một nhãn “đã chứng minh đúng” cho toàn bộ hệ thống.

Cách diễn đạt đáng tin cậy nhất không phải “hệ thống đã đúng”, mà là: **“Thuộc tính nào đã được chứng minh hoặc kiểm tra, trong phạm vi nào, theo những giả định gì, bằng bằng chứng nào, và còn những giới hạn nào?”**. Khi trả lời đủ năm phần này, bạn mới có nền tảng vững chắc để đánh giá giá trị của cảnh báo phân tích tĩnh và đưa ra quyết định kỹ thuật có trách nhiệm.
