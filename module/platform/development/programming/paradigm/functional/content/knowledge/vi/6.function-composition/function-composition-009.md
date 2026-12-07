# Kết hợp các điều kiện bằng and, or và not

Một chương trình thường phải đưa ra quyết định dựa trên **nhiều điều kiện**: đơn hàng đủ giá trị *và* tài khoản được xác minh; người mua là thành viên *hoặc* địa chỉ thuộc vùng phục vụ; khoản thanh toán không nằm trong danh sách bị chặn. Nếu viết tất cả trong một biểu thức dài, người đọc dễ bỏ sót dấu phủ định, nhầm thứ tự đánh giá hoặc không nhận ra một điều kiện đang âm thầm đọc trạng thái bên ngoài.

Trong lập trình hàm, ta có thể biểu diễn mỗi điều kiện bằng **predicate** — một hàm nhận dữ liệu và trả về giá trị đúng/sai — rồi **hợp thành predicate bằng AND, OR và NOT** để tạo quy tắc lớn hơn. Những phép kết hợp này gắn trực tiếp với đại số Boolean, nhưng khi đi vào code phải xét thêm **thứ tự gọi, short-circuit, lỗi, giá trị null, tác dụng phụ và nguồn dữ liệu đáng tin**.

Bài thuộc chương **Hợp thành hàm** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là hiểu pure function, tính bất biến, hàm bậc cao, hợp thành và cách suy luận về tác dụng phụ; vì vậy ta không chỉ học ba toán tử logic mà còn học cách biến chúng thành **các quy tắc có tên, có kiểu, kiểm thử được và tái sử dụng được**. Ví dụ chính dùng **Java 8+ với Predicate<T>**, sau đó đối chiếu **TypeScript** để thấy cơ chế hàm bậc cao không phụ thuộc riêng vào cú pháp Java.

**Ranh giới ví dụ:** các quy tắc giảm phí vận chuyển hoặc đủ điều kiện hiển thị trong bài là giả định để học. Chúng **không thay thế** quy trình xác thực danh tính, phân quyền, chống gian lận, giao dịch thanh toán hay các điều kiện pháp lý thật của một hệ thống thương mại điện tử.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích predicate là **hàm trả Boolean** và vì sao nó là giá trị hàm phù hợp để hợp thành.
2. Diễn giải đúng ý nghĩa của **AND, OR và NOT**, kể cả bảng chân trị và quy tắc ngoặc.
3. Sử dụng **Predicate.and, Predicate.or và Predicate.negate** trong Java 8.
4. Phân biệt **Predicate.negate()** ở Java 8 với **Predicate.not(...)** chỉ xuất hiện từ Java 11.
5. Tạo các combinator generic **and, or, not, allOf, anyOf, noneOf** bằng TypeScript.
6. Lý giải **short-circuit**: vế phải không phải lúc nào cũng được gọi; thứ tự có thể tránh lỗi null nhưng cũng có thể thay đổi tác dụng phụ.
7. Dùng các luật **De Morgan, phần tử đơn vị, tính kết hợp, giao hoán** khi những giả định toán học phù hợp.
8. Tách điều kiện con có tên khỏi biểu thức dài, kiểm soát ưu tiên toán tử và đọc chính sách nghiệp vụ chính xác.
9. Kiểm thử **bảng chân trị, ca biên, trường hợp rỗng, lỗi và đầu vào không hợp lệ**.
10. Tránh các lỗi thiết kế như đặt I/O trong predicate, cho phép điều kiện không đáng tin quyết định quyền truy cập hoặc dùng phép phủ định sai phạm vi.

## 1. Predicate: một điều kiện được biến thành hàm

### 1.1. Từ biểu thức Boolean sang function value

Một biểu thức điều kiện có thể được viết trực tiếp:

~~~typescript
const amount = 700;
const eligible = amount >= 500;
console.log(eligible); // true
~~~

Nếu muốn **áp dụng cùng quy tắc cho nhiều giá trị**, ta biến điều kiện thành một hàm:

~~~typescript
const atLeast500 = (amount: number): boolean =>
  amount >= 500;

console.log(atLeast500(700)); // true
console.log(atLeast500(300)); // false
~~~

**atLeast500** là một *predicate*: nó nhận một số và trả Boolean. Ta có thể gán nó cho biến, truyền vào filter, hợp thành với điều kiện khác hoặc lưu trong một cấu trúc dữ liệu — nhờ **hàm là giá trị hạng nhất**.

### 1.2. Predicate và Function thông thường

Về kiểu, predicate là trường hợp đặc biệt:

\[
p:T\rightarrow\{\mathrm{true},\mathrm{false}\}
\]

Một Function<T,R> tổng quát trả R bất kỳ, còn Predicate<T> trả Boolean. Trong Java:

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> hasAtLeastFiveChars =
    s -> s.length() >= 5;

System.out.println(length.apply("functional")); // 10
System.out.println(
    hasAtLeastFiveChars.test("hello")
); // true
~~~

Phương thức chính của **Predicate<T>** là **boolean test(T value)**. Một Predicate có thể được dùng như callback của Stream.filter hoặc gọi trực tiếp bằng test.

### 1.3. Predicate không tự thuần túy

~~~java
Predicate<Integer> greaterThanTen = n -> n > 10;
~~~

Predicate trên có thể thuần túy với đầu vào Integer hợp lệ. Nhưng:

~~~java
java.util.concurrent.atomic.AtomicInteger counter =
    new java.util.concurrent.atomic.AtomicInteger();

Predicate<Integer> counted = n -> {
    counter.incrementAndGet();
    return n > 10;
};
~~~

Predicate **counted** có side effect dù kiểu trả vẫn là boolean. AtomicInteger giúp tăng một cách nguyên tử nhưng **không biến hàm thành pure**. Phép hợp thành điều kiện bằng and/or/not không tự loại bỏ tác dụng phụ của các predicate con.

### 1.4. Điều kiện kiểm tra và hành động là hai khái niệm khác nhau

~~~text
Predicate<Order>:
  Order -> boolean
  "Đơn có đáp ứng quy tắc không?"

Consumer<Order>:
  Order -> void
  "Hãy thực hiện một hành động lên đơn."
~~~

Khi sử dụng predicate, hãy ưu tiên **tính toán quyết định** rồi trả dữ liệu. Các hành động như trừ tiền, lưu DB, gửi thông báo nên nằm ở nơi điều phối có hợp đồng lỗi/transaction riêng.

## 2. Đại số Boolean: ba phép toán cốt lõi

Gọi p và q là hai điều kiện trả true hoặc false.

### 2.1. AND — phải đúng cả hai

\[
(p\land q)(x)=p(x)\land q(x)
\]

Ví dụ: khách hàng **đã xác thực** và **đủ số điểm** mới được nhận ưu đãi.

~~~typescript
const verified = true;
const hasEnoughPoints = false;
console.log(verified && hasEnoughPoints); // false
~~~

**AND** chỉ đúng khi cả hai mệnh đề đúng.

### 2.2. OR — ít nhất một điều kiện đúng

\[
(p\lor q)(x)=p(x)\lor q(x)
\]

Ví dụ: người mua là **thành viên** hoặc thuộc **khu vực giao hàng miễn phí**.

~~~typescript
const isMember = false;
const isDomestic = true;
console.log(isMember || isDomestic); // true
~~~

**OR** bao gồm trường hợp cả hai vế đều đúng; nó không phải **exclusive OR (XOR)**.

### 2.3. NOT — phủ định một điều kiện

\[
(\neg p)(x)=\neg(p(x))
\]

Ví dụ: đơn **không bị chặn**:

~~~typescript
const blocked = false;
console.log(!blocked); // true
~~~

Phép phủ định áp dụng lên **toàn bộ điều kiện được chỉ định**. Vì vậy **not(A or B)** khác **not(A) or B**.

### 2.4. Bảng chân trị

| p | q | p AND q | p OR q | NOT p |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

Hãy kiểm tra cả bốn hàng khi viết test cho một cặp predicate. Nhiều lỗi không xuất hiện ở ca “cả hai đúng”, mà ở **đúng một điều kiện**.

### 2.5. AND và OR không thay thế nhau

Giả sử:

- V = tài khoản đã xác minh.
- P = đủ điểm.
- M = thành viên.

**V AND P** đòi cả hai. **V OR P** cho phép một trong hai. Trong điều kiện có liên quan bảo mật hoặc tiền, sai một toán tử có thể **mở rộng quyền** hoặc **từ chối nhầm**.

Không nên chọn OR chỉ vì muốn “linh hoạt hơn”. Phép toán phải khớp **ngữ nghĩa được chủ nghiệp vụ xác nhận**.

## 3. Ưu tiên toán tử và vai trò của dấu ngoặc

### 3.1. NOT, AND, OR được nhóm thế nào?

Trong Java/JavaScript/TypeScript, với toán tử Boolean thông dụng **!, &&, ||**, thứ tự ưu tiên lần lượt là:

1. **!** — phủ định.
2. **&&** — hội.
3. **||** — tuyển.

Vì vậy:

~~~typescript
const a = true;
const b = false;
const c = false;

console.log(a || b && c);   // true
console.log((a || b) && c); // false
~~~

Biểu thức thứ nhất được hiểu là **a || (b && c)**, không phải **(a || b) && c**. Cùng ba điều kiện, chỉ đổi ngoặc đã đổi quyết định.

### 3.2. Viết chính sách theo ý nghĩa, không dựa vào trí nhớ về ưu tiên

~~~typescript
type Customer = Readonly<{
  verified: boolean;
  member: boolean;
  vip: boolean;
}>;

function eligible(customer: Customer): boolean {
  return customer.verified &&
    (customer.member || customer.vip);
}
~~~

Quy tắc này đọc được thành **đã xác thực VÀ (thành viên HOẶC VIP)**. Nếu bỏ ngoặc và viết **verified && member || vip**, một VIP chưa xác thực có thể được chấp nhận vì nhánh vip đứng ngoài AND.

### 3.3. Predicate có tên làm rõ nhóm điều kiện

~~~typescript
const verified = (c: Customer) => c.verified;
const membership = (c: Customer) => c.member;
const vip = (c: Customer) => c.vip;

const membershipOrVip = (c: Customer) =>
  membership(c) || vip(c);

const accepted = (c: Customer) =>
  verified(c) && membershipOrVip(c);
~~~

Việc **đặt tên cho nhóm điều kiện** giúp review tốt hơn một biểu thức dài, đặc biệt khi có NOT ở nhiều cấp. Đây là ích lợi của hợp thành ở mức thiết kế, không chỉ giảm số ký tự.

### 3.4. Đảo phạm vi NOT dẫn tới lỗi

~~~typescript
const isLate = true;
const isFraud = false;

console.log(!(isLate || isFraud));  // false
console.log(!isLate || isFraud);    // false

const a2 = false;
const b2 = true;
console.log(!(a2 || b2)); // false
console.log(!a2 || b2);   // true
~~~

Hai biểu thức có thể vô tình cho cùng kết quả trên một ca, nhưng **không tương đương** trên mọi cặp giá trị. Đó là lý do cần bảng chân trị/test biên thay vì chỉ một ví dụ.

## 4. Java 8: Predicate.and, Predicate.or và Predicate.negate

Từ **Java 8**, giao diện **java.util.function.Predicate<T>** cung cấp các phép kết hợp đã định nghĩa sẵn:

| Phương thức | Ý nghĩa | Khi nào chạy điều kiện thứ hai? |
| --- | --- | --- |
| **p.and(q)** | p AND q | Chỉ khi p trả true |
| **p.or(q)** | p OR q | Chỉ khi p trả false |
| **p.negate()** | NOT p | Không có điều kiện thứ hai |

Đây là các **default methods** trả về một Predicate mới. Việc gọi and/or/negate tạo **một quy tắc được hợp thành**; các predicate con chưa được chạy chỉ vì ta tạo quy tắc đó.

### 4.1. Viết bằng Java 8

~~~java
import java.util.function.Predicate;

Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> positiveAndEven =
    positive.and(even);
Predicate<Integer> positiveOrEven =
    positive.or(even);
Predicate<Integer> notPositive =
    positive.negate();

System.out.println(positiveAndEven.test(4)); // true
System.out.println(positiveAndEven.test(3)); // false
System.out.println(positiveOrEven.test(-2)); // true
System.out.println(notPositive.test(-1));    // true
~~~

Ở đây **positive**, **even** và các kết quả hợp thành đều có kiểu Predicate<Integer>. Ta có thể lưu, truyền và dùng lại chúng như những function values.

### 4.2. Vì sao .and trả Predicate mới thay vì boolean?

~~~java
Predicate<Integer> combined = positive.and(even);
// combined là quy tắc chưa đánh giá trên số cụ thể.

boolean result = combined.test(8);
// Đây mới là lúc quy tắc được đánh giá.
~~~

**positive.and(even)** dùng mô hình hàm hạng nhất: nó tạo giá trị hàm kết hợp. **combined.test(8)** mới đưa dữ liệu vào phép tính.

Tương tự, Java có toán tử trực tiếp cho boolean:

~~~java
boolean direct = 8 > 0 && 8 % 2 == 0;
~~~

Hai cách có thể cho cùng kết quả, nhưng Predicate phù hợp khi cần **truyền quy tắc** vào Stream, service hoặc một hàm nhận điều kiện.

### 4.3. Phủ định trong Java 8: .negate()

~~~java
Predicate<String> empty = String::isEmpty;
Predicate<String> nonEmpty = empty.negate();

System.out.println(nonEmpty.test("A")); // true
System.out.println(nonEmpty.test(""));  // false
~~~

Với **chuỗi null**, cả String::isEmpty và predicate phủ định vẫn có thể ném NullPointerException. **Phủ định kết quả** không đồng nghĩa **biến một hàm partial thành một hàm an toàn cho null**.

**Điểm tương thích phiên bản:** Java 8 dùng **predicate.negate()**. Tiện ích tĩnh **Predicate.not(predicate)** chỉ được bổ sung từ **Java 11**; không dùng nó trong ví dụ được tuyên bố chạy trên Java 8.

### 4.4. So sánh .negate và Predicate.not

~~~java
// Java 8:
Predicate<String> nonEmpty8 =
    ((Predicate<String>) String::isEmpty).negate();

// Java 11+ có thể dùng:
// Predicate<String> nonEmpty11 =
//     Predicate.not(String::isEmpty);
~~~

Hai hình thức đều tạo predicate phủ định, nhưng **chữ ký/API level khác nhau**. Trong Java 8, có thể định nghĩa helper riêng nếu muốn viết giống not:

~~~java
static <T> Predicate<T> not(Predicate<T> p) {
    return p.negate();
}
~~~

Để tránh lỗi do overload hoặc suy luận kiểu, đôi khi cần **đặt rõ target type** của method reference.

### 4.5. Kết hợp từng nhóm có tên

~~~java
Predicate<Integer> adultAge = age -> age >= 18;
Predicate<Integer> seniorAge = age -> age >= 65;
Predicate<Integer> youngAdult =
    adultAge.and(seniorAge.negate());

System.out.println(youngAdult.test(20)); // true
System.out.println(youngAdult.test(70)); // false
~~~

**youngAdult** đọc thành “ít nhất 18 và không từ 65 trở lên”. Khi chính sách thay đổi, ta có thể cập nhật predicate con tương ứng và test độc lập.

### 4.6. Một lỗi ngoặc điển hình với not

~~~java
Predicate<Integer> divisibleByTwo = n -> n % 2 == 0;
Predicate<Integer> divisibleByThree = n -> n % 3 == 0;

Predicate<Integer> neither =
    divisibleByTwo.or(divisibleByThree).negate();

Predicate<Integer> mistaken =
    divisibleByTwo.negate().or(divisibleByThree);

System.out.println(neither.test(3));  // false
System.out.println(mistaken.test(3)); // true
~~~

Ở **neither**, negate phủ định **toàn bộ OR** vì được gọi sau khi hai predicate đã kết hợp. Ở **mistaken**, negate chỉ phủ định điều kiện chia hết cho 2; sau đó mới OR với điều kiện chia hết cho 3.

## 5. Short-circuit: điều kiện sau có thể không chạy

### 5.1. Quy tắc đánh giá từ trái sang phải

Trong **Java Predicate.and**, khi p trả false, q **không được đánh giá**. Trong **Predicate.or**, khi p trả true, q **không được đánh giá**. Điều này tương ứng với short-circuit của toán tử Java **&&** và **||**.

~~~text
p AND q:
  p = false -> kết quả false -> bỏ qua q
  p = true  -> phải kiểm tra q

p OR q:
  p = true  -> kết quả true -> bỏ qua q
  p = false -> phải kiểm tra q
~~~

### 5.2. Minh họa bằng callback có dấu vết

~~~java
import java.util.function.Predicate;

Predicate<Integer> first = n -> {
    System.out.print("A ");
    return n > 0;
};
Predicate<Integer> second = n -> {
    System.out.print("B ");
    return n % 2 == 0;
};

boolean firstResult = first.and(second).test(-2);
// In: A
// firstResult == false

System.out.println();
boolean secondResult = first.or(second).test(2);
// In: A
// secondResult == true
~~~

**Print là side effect**, nên ví dụ chỉ dùng để quan sát cách đánh giá. Trong các predicate nghiệp vụ, ưu tiên không ghi log hay thay state bên trong từng nhánh để phép kết hợp dễ suy luận.

### 5.3. Short-circuit hỗ trợ null safety

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> startsWithA = s -> s.startsWith("A");

Predicate<String> safe =
    notNull.and(startsWithA);

System.out.println(safe.test(null));    // false
System.out.println(safe.test("Apple")); // true
~~~

Khi input là null, notNull trả false, startsWithA **không chạy**, nên tránh được lỗi dereference. Nhưng nếu đổi thứ tự:

~~~java
Predicate<String> unsafe =
    startsWithA.and(notNull);
// unsafe.test(null) có thể ném NullPointerException.
~~~

**AND có tính giao hoán về chân trị** với các giá trị boolean đã xác định, nhưng **hoán đổi thứ tự gọi hai predicate partial có thể làm chương trình khác về lỗi và hiệu ứng**.

### 5.4. OR có thể dùng guard cho giá trị mặc định

~~~java
Predicate<String> isMissing = s -> s == null;
Predicate<String> isBlank = s -> s.trim().isEmpty();

Predicate<String> missingOrBlank =
    isMissing.or(isBlank);

System.out.println(missingOrBlank.test(null)); // true
System.out.println(missingOrBlank.test("  ")); // true
~~~

Với null, isMissing trả true nên isBlank không được gọi. Nếu đảo thứ tự thành isBlank.or(isMissing), lời gọi null sẽ gây lỗi. Trong ứng dụng thực, thường cũng có thể **gộp thành một predicate total rõ ràng**:

~~~java
Predicate<String> missingOrBlankSimple =
    s -> s == null || s.trim().isEmpty();
~~~

Một biểu thức đơn giản hơn có thể tốt hơn khi không có nhu cầu tái sử dụng hai phần.

### 5.5. So sánh &&, || với &, |

Với operand boolean trong Java, **&&** và **||** short-circuit; **&** và **|** trên boolean đánh giá **cả hai vế**. Không tự thay chúng cho nhau trong code có thể ném lỗi hoặc effect.

~~~java
String name = null;
boolean okay = name != null && name.length() > 0;
// boolean broken = name != null & name.length() > 0;
// broken sẽ đánh giá vế phải và gây lỗi.
~~~

Predicate.and và Predicate.or có **hợp đồng short-circuit**, không tương đương với phép đánh giá eager cả hai điều kiện.

### 5.6. Nếu predicate ném exception thì sao?

Java Predicate.and/or **không nuốt exception** của predicate đã được gọi. Khi một điều kiện ném exception, điều kiện tiếp theo chưa chạy sẽ không được đánh giá trong đường thực thi đó. Ví dụ:

~~~java
Predicate<String> mustParse = s ->
    Integer.parseInt(s) > 10;
Predicate<String> allowed = s -> true;

// mustParse.and(allowed).test("abc")
// -> NumberFormatException.
~~~

Không nên coi exception là false rồi tự động **OR với quy tắc dự phòng** trong các quyết định quan trọng. Lỗi dữ liệu, lỗi I/O và điều kiện thực sự sai **khác nhau về ngữ nghĩa**; cần xác định chính sách lỗi rõ ở tầng thích hợp.

## 6. Những luật đại số giúp đọc và biến đổi biểu thức

Đối với các predicate **toàn phần, thuần túy và xác định**, các luật Boolean giúp kiểm tra tính đúng và biến đổi biểu thức. Nếu callback phụ thuộc mutable state, ném lỗi hoặc ghi tác dụng phụ, **sự tương đương của các giá trị boolean** chưa đủ để bảo đảm **tương đương hành vi chương trình**.

### 6.1. Phần tử đơn vị

Gọi **TRUE** là predicate luôn trả true, **FALSE** là predicate luôn trả false:

\[
p\land\mathrm{TRUE}=p,\qquad
p\lor\mathrm{FALSE}=p
\]

~~~typescript
const always = <T>(_value: T): boolean => true;
const never = <T>(_value: T): boolean => false;
~~~

Điều này hữu ích khi xây **allOf** hoặc **anyOf** từ một danh sách điều kiện có thể rỗng.

### 6.2. Phần tử hấp thụ

\[
p\land\mathrm{FALSE}=\mathrm{FALSE},\qquad
p\lor\mathrm{TRUE}=\mathrm{TRUE}
\]

Ở mức giá trị Boolean, hai luật luôn đúng. Nhưng **p.and(alwaysFalse)** vẫn có thể gọi p trước khi trả false; nếu p có side effect hoặc ném exception, việc tối ưu thành luôn false **không giữ nguyên dấu vết thực thi**. Chỉ dùng biến đổi đại số tự do khi điều kiện đủ thuần túy và hợp đồng lỗi phù hợp.

### 6.3. Tính kết hợp

\[
(p\land q)\land r=p\land(q\land r)
\]

\[
(p\lor q)\lor r=p\lor(q\lor r)
\]

Với các predicate thuần túy, ta có thể nhóm các điều kiện mà không đổi kết quả. Trong Java, việc nhóm **p.and(q).and(r)** và **p.and(q.and(r))** vẫn thể hiện thứ tự trái-sang-phải của các điều kiện khi được gọi, nhưng code có side effect nên được xem xét ở cấp hợp đồng cụ thể, không chỉ dựa vào đại số.

### 6.4. Tính giao hoán

\[
p\land q=q\land p,\qquad
p\lor q=q\lor p
\]

Đây là luật **về giá trị Boolean**. Về chương trình, p.and(q) và q.and(p) có thể khác **thứ tự thực thi, lỗi, thời gian và side effects**. Ví dụ null guard phải đi trước predicate dereference; một predicate được đặt sau có thể bị short-circuit và không chạy.

### 6.5. Phủ định hai lần

\[
\neg(\neg p)=p
\]

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> sameTruth =
    positive.negate().negate();
~~~

Kết quả Boolean của sameTruth giống positive với mọi input hợp lệ. Chúng không nhất thiết cùng **object identity**; đừng dùng === hoặc == để so hai predicate về nghĩa.

### 6.6. Luật De Morgan

Hai luật rất quan trọng:

\[
\neg(p\land q)=\neg p\lor\neg q
\]

\[
\neg(p\lor q)=\neg p\land\neg q
\]

Ví dụ:

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    positive.and(even).negate();
Predicate<Integer> notBothExpanded =
    positive.negate().or(even.negate());

Predicate<Integer> neither =
    positive.or(even).negate();
Predicate<Integer> neitherExpanded =
    positive.negate().and(even.negate());
~~~

**notBoth** và **notBothExpanded** có cùng bảng chân trị khi predicate là phép tính toàn phần. **neither** và **neitherExpanded** cũng vậy. Khi rewrite, cần giữ đúng **phạm vi NOT** và thứ tự callback nếu code có lỗi/side effects.

### 6.7. Luật phân phối

\[
p\land(q\lor r)=(p\land q)\lor(p\land r)
\]

\[
p\lor(q\land r)=(p\lor q)\land(p\lor r)
\]

Hai luật có thể giúp tái cấu trúc điều kiện, nhưng ở cách viết bên phải **p có thể được gọi hai lần** trên những đường đi nhất định, khác với cách viết bên trái. Nếu p tốn chi phí hoặc có effect, cần cân nhắc và giữ snapshot/giá trị chung khi phù hợp.

### 6.8. Luật hấp thụ

\[
p\lor(p\land q)=p
\]

\[
p\land(p\lor q)=p
\]

Rất hữu ích để loại bỏ nhánh thừa trong biểu thức logic thuần túy. Nhưng nếu p có side effect, viết lại bỏ một lần gọi có thể đổi hành vi; tốt hơn hãy **loại bỏ side effects khỏi predicate** trước khi tối ưu algebraic.

## 7. Hợp thành danh sách điều kiện: allOf, anyOf và noneOf

Khi số điều kiện được xác định theo cấu hình hoặc danh sách quy tắc, không tiện viết p.and(q).and(r) với số lượng cố định. Ta có thể dùng **một hàm bậc cao nhận nhiều predicate**, rồi kết hợp chúng.

### 7.1. allOf: mọi điều kiện đều phải đúng

~~~java
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

static <T> Predicate<T> allOf(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    Predicate<T> combined = value -> true;
    for (Predicate<T> rule : rules) {
        combined = combined.and(
            Objects.requireNonNull(rule, "rule")
        );
    }
    return combined;
}
~~~

allOf dùng **true** làm phần tử đơn vị của AND. Nó trả một **Predicate mới**; các điều kiện con chỉ chạy khi caller gọi test.

### 7.2. anyOf: ít nhất một điều kiện đúng

~~~java
static <T> Predicate<T> anyOf(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    Predicate<T> combined = value -> false;
    for (Predicate<T> rule : rules) {
        combined = combined.or(
            Objects.requireNonNull(rule, "rule")
        );
    }
    return combined;
}
~~~

anyOf dùng **false** làm phần tử đơn vị của OR.

### 7.3. noneOf: không điều kiện nào đúng

~~~java
static <T> Predicate<T> noneOf(
        List<Predicate<T>> rules) {
    return anyOf(rules).negate();
}
~~~

Không có điều kiện nào đúng tương đương với **NOT (p1 OR p2 OR ...)**. Nếu cần **không vi phạm bất kỳ quy tắc cấm nào**, noneOf có thể làm rõ ý định, với giả định predicate con là những **điều kiện bị cấm**.

### 7.4. Danh sách rỗng có nghĩa gì?

Theo phần tử đơn vị:

| Hàm | Khi danh sách không có predicate | Ý nghĩa |
| --- | --- | --- |
| **allOf([])** | true | Không có điều kiện bắt buộc nào bị vi phạm |
| **anyOf([])** | false | Không có điều kiện nào để thỏa |
| **noneOf([])** | true | Không có điều kiện cấm nào đúng |

Đây là các quy ước toán học tự nhiên, nhưng **không tự động phù hợp mọi chính sách nghiệp vụ**. Ví dụ nếu hệ thống thiếu toàn bộ danh sách quyền truy cập do lỗi cấu hình, **allOf([]) = true** có thể tạo nguy cơ **fail-open**. Shell cần validate rằng danh sách chính sách **không rỗng khi nghiệp vụ yêu cầu**, hoặc trả lỗi cấu hình thay vì dùng identity vô điều kiện.

### 7.5. allOf/anyOf giữ thứ tự nhập vào

~~~java
List<Predicate<Integer>> rules = java.util.Arrays.asList(
    n -> n > 0,
    n -> n < 100,
    n -> n % 2 == 0
);
Predicate<Integer> accepted = allOf(rules);

System.out.println(accepted.test(20)); // true
System.out.println(accepted.test(-2)); // false
~~~

Nhờ cách dùng and/or, thuật toán có **short-circuit theo thứ tự List**. Ở ví dụ cuối, số -2 thất bại ngay ở điều kiện đầu tiên, các điều kiện sau không cần đánh giá.

### 7.6. Không đánh đồng allOf với validation tích lũy lỗi

allOf thường chỉ trả boolean và **dừng ở false đầu tiên**. Nếu API nhập liệu cần báo **tất cả** lỗi của từng field, boolean AND không cung cấp đủ thông tin:

~~~text
allOf:
  "Có thỏa tất cả không?"
  -> true / false

collectValidationErrors:
  "Những quy tắc nào bị vi phạm?"
  -> danh sách lỗi
~~~

Với nhu cầu tích lũy lỗi, dùng **List<ValidationError>**, một kiểu Validation phù hợp hoặc các hàm kiểm tra trả Result; đừng cố gắn logging vào từng Predicate rồi dựa vào and để “gom mọi lỗi”, vì short-circuit sẽ bỏ qua điều kiện sau.

### 7.7. Chi phí và độ sâu chuỗi kết hợp

Đoạn allOf ở trên tạo nhiều Predicate thông qua các lời gọi and. Với **vài điều kiện hoặc vài chục điều kiện**, cách đó thường dễ đọc. Với **hàng chục nghìn điều kiện**, một chuỗi hàm lồng sâu có thể tăng overhead và nguy cơ stack-depth khi evaluate, tùy implementation/runtime.

Một lựa chọn đơn giản hơn trong trường hợp nhiều rule là trả **một Predicate có vòng lặp**:

~~~java
static <T> Predicate<T> allOfLoop(
        List<Predicate<T>> rules) {
    Objects.requireNonNull(rules, "rules");
    List<Predicate<T>> snapshot =
        new java.util.ArrayList<Predicate<T>>(rules);
    for (Predicate<T> p : snapshot) {
        Objects.requireNonNull(p, "rule");
    }
    return value -> {
        for (Predicate<T> p : snapshot) {
            if (!p.test(value)) return false;
        }
        return true;
    };
}
~~~

Hàm **allOfLoop vẫn là HOF** vì nhận và trả hành vi; vòng for chỉ là cách thực thi duyệt. Ở đây snapshot List tránh caller sửa danh sách quy tắc sau khi tạo hàm, nhưng **không bảo đảm các predicate con không capture mutable state**.

## 8. Java 8 hoàn chỉnh: quy tắc ưu đãi vận chuyển có nhiều điều kiện

Hãy mô hình hóa một tình huống rõ ràng: đơn được miễn phụ phí xử lý nếu đồng thời:

1. **Không bị chặn** bởi hệ thống chính sách đã được xác thực.
2. **Tổng tiền đạt ngưỡng 500 minor units**.
3. **Giao trong nước hoặc người mua là thành viên**.

Công thức:

\[
\text{eligible}(o)=
\neg\text{blocked}(o)
\land\text{enough}(o)
\land(\text{domestic}(o)\lor\text{member}(o))
\]

Đây là ví dụ kiểm tra **quy tắc trên dữ liệu đã được tin cậy**, không phải mô hình phân quyền thực tế. Shell phải xác minh trạng thái blocked/member và chính sách áp dụng từ nguồn đáng tin trước khi tạo snapshot.

### 8.1. Chương trình độc lập Java 8

Lưu toàn bộ khối mã sau trong file **PredicateCompositionDemo.java** của môi trường thực hành Java 8+ nếu muốn tự biên dịch. Chương trình dùng JDK tiêu chuẩn, không có database hoặc gateway và có các phép kiểm tra kết quả trong main.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class PredicateCompositionDemo {
    private PredicateCompositionDemo() { }

    // Snapshot chỉ chứa dữ liệu cần cho phép quyết định.
    static final class Order {
        final String id;
        final long subtotalMinor;
        final String country;
        final boolean member;
        final boolean blocked;

        Order(
                String id,
                long subtotalMinor,
                String country,
                boolean member,
                boolean blocked) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Order ID rỗng");
            }
            if (subtotalMinor < 0L) {
                throw new IllegalArgumentException("Subtotal âm");
            }
            if (country == null || country.trim().isEmpty()) {
                throw new IllegalArgumentException("Country rỗng");
            }
            this.id = id;
            this.subtotalMinor = subtotalMinor;
            this.country = country;
            this.member = member;
            this.blocked = blocked;
        }
    }

    static <T> Predicate<T> allOf(
            List<Predicate<T>> rules) {
        Objects.requireNonNull(rules, "rules");
        Predicate<T> result = item -> true;
        for (Predicate<T> rule : rules) {
            result = result.and(
                Objects.requireNonNull(rule, "rule")
            );
        }
        return result;
    }

    static <T> Predicate<T> anyOf(
            List<Predicate<T>> rules) {
        Objects.requireNonNull(rules, "rules");
        Predicate<T> result = item -> false;
        for (Predicate<T> rule : rules) {
            result = result.or(
                Objects.requireNonNull(rule, "rule")
            );
        }
        return result;
    }

    static <T> Predicate<T> noneOf(
            List<Predicate<T>> rules) {
        return anyOf(rules).negate();
    }

    static void check(
            String name,
            boolean actual,
            boolean expected) {
        if (actual != expected) {
            throw new AssertionError(
                name + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        long minimumMinor = 500L;

        Predicate<Order> blocked = o -> o.blocked;
        Predicate<Order> notBlocked = blocked.negate();
        Predicate<Order> enough =
            o -> o.subtotalMinor >= minimumMinor;
        Predicate<Order> domestic =
            o -> "VN".equals(o.country);
        Predicate<Order> member = o -> o.member;

        Predicate<Order> domesticOrMember =
            domestic.or(member);

        // Cách trực tiếp: kết hợp có ngoặc rõ ràng.
        Predicate<Order> eligible =
            notBlocked.and(enough).and(domesticOrMember);

        // Cách dùng hàm bậc cao: tạo từ danh sách rule.
        Predicate<Order> eligibleFromList = allOf(
            Arrays.asList(
                notBlocked, enough, domesticOrMember
            )
        );

        List<Order> orders = Arrays.asList(
            new Order("VN-1", 700, "VN", false, false),
            new Order("US-MEMBER", 700, "US", true, false),
            new Order("US-GUEST", 700, "US", false, false),
            new Order("SMALL", 300, "VN", true, false),
            new Order("BLOCKED", 1000, "VN", true, true)
        );
        boolean[] expected = {
            true, true, false, false, false
        };

        for (int i = 0; i < orders.size(); i++) {
            Order current = orders.get(i);
            check("Direct " + current.id,
                  eligible.test(current), expected[i]);
            check("allOf " + current.id,
                  eligibleFromList.test(current),
                  expected[i]);
        }

        List<Order> accepted = orders.stream()
            .filter(eligible)
            .collect(Collectors.toList());
        if (accepted.size() != 2 ||
            !"VN-1".equals(accepted.get(0).id) ||
            !"US-MEMBER".equals(accepted.get(1).id)) {
            throw new AssertionError("Filter sai");
        }

        // OR của hai điều kiện lựa chọn.
        Predicate<Order> either = anyOf(
            Arrays.asList(domestic, member)
        );
        check("anyOf domestic",
            either.test(orders.get(0)), true);
        check("anyOf guest",
            either.test(orders.get(2)), false);

        // noneOf: không thuộc bất kỳ nhóm bị cấm.
        Predicate<Order> noBan = noneOf(
            Collections.singletonList(blocked)
        );
        check("noneOf blocked",
            noBan.test(orders.get(4)), false);

        // Quy ước theo phần tử đơn vị khi không có rule.
        List<Predicate<Order>> empty =
            Collections.<Predicate<Order>>emptyList();
        check("allOf empty",
            allOf(empty).test(orders.get(0)), true);
        check("anyOf empty",
            anyOf(empty).test(orders.get(0)), false);
        check("noneOf empty",
            noneOf(empty).test(orders.get(0)), true);

        // Short-circuit được kiểm chứng trong một test cục bộ.
        final int[] calls = {0};
        Predicate<Order> never = o -> false;
        Predicate<Order> counted = o -> {
            calls[0]++;
            return true;
        };
        check("Short circuit", never.and(counted)
            .test(orders.get(0)), false);
        if (calls[0] != 0) {
            throw new AssertionError("Đã gọi vế phải");
        }

        System.out.println(
            "PASS: Java 8 predicate composition"
        );
        System.out.println(
            accepted.stream()
                .map(o -> o.id)
                .collect(Collectors.toList())
        ); // [VN-1, US-MEMBER]
    }
}
~~~

### 8.2. Vì sao dùng Predicate ở đây có lợi?

Mỗi predicate con **có một ý nghĩa miền rõ ràng**: blocked, enough, domestic, member. Khi quy tắc chính đổi thành “cần ở VN *và* là thành viên”, chỉ cần đổi **domestic.or(member)** thành **domestic.and(member)**, sau khi product owner chấp thuận và cập nhật test.

Code cũng dùng được quy tắc **eligible** ở nhiều nơi: duyệt đơn, tạo danh sách hiển thị hoặc tính một quyết định dự kiến. Tuy nhiên, mỗi nơi vẫn phải bảo đảm **Order snapshot được tạo từ nguồn đáng tin**, không tự xem boolean blocked trong payload client là một xác nhận phân quyền.

### 8.3. Hàm bậc cao xuất hiện ở đâu?

- **allOf/anyOf/noneOf** nhận collection các hàm và trả một hàm.
- **List.stream().filter(eligible)** nhận một Predicate function value.
- **.map(o -> o.id)** nhận một Function để biến đổi kết quả.

Như vậy một quy tắc Boolean được hợp thành có thể trở thành đầu vào của các hàm bậc cao khác mà không cần sửa thuật toán duyệt.

### 8.4. Mutation cục bộ trong test không biến core thành stateful

Mảng **calls** trong main chỉ dùng để quan sát short-circuit. **eligible** và các predicate nghiệp vụ không sửa đầu vào, không ghi database và chỉ đọc snapshot; chúng có thể được suy luận như pure predicates. Nếu đưa việc tăng calls vào **rule dùng ở production**, tính thuần túy không còn được bảo đảm.

### 8.5. Tại sao không triển khai Predicate.not của Java 11?

Chương trình hướng tới **Java 8+** nên dùng **blocked.negate()**, không dùng **Predicate.not(blocked)**. Cú pháp sau hợp lệ trên Java 11+ nhưng sẽ không biên dịch nếu dự án target Java 8. Phiên bản JDK là một phần hợp đồng của ví dụ học tập.

## 9. TypeScript: tự viết combinator and, or, not

JavaScript/TypeScript không có sẵn đối tượng Predicate<T> với các default methods giống Java. Ta có thể viết các **hàm bậc cao trả function value**:

~~~typescript
type Predicate<T> = (value: T) => boolean;

function and<T>(
  first: Predicate<T>,
  second: Predicate<T>
): Predicate<T> {
  return value => first(value) && second(value);
}

function or<T>(
  first: Predicate<T>,
  second: Predicate<T>
): Predicate<T> {
  return value => first(value) || second(value);
}

function not<T>(predicate: Predicate<T>): Predicate<T> {
  return value => !predicate(value);
}
~~~

**and/or/not là HOF** vì nhận các function values và **trả một function value mới**. Chúng thực hiện short-circuit khi được gọi, nhờ toán tử JavaScript **&&** và **||**.

### 9.1. Sử dụng combinator với dữ liệu miền

~~~typescript
type Order = Readonly<{
  id: string;
  subtotalMinor: number;
  country: string;
  member: boolean;
  blocked: boolean;
}>;

const enough: Predicate<Order> =
  order => order.subtotalMinor >= 500;
const domestic: Predicate<Order> =
  order => order.country === "VN";
const member: Predicate<Order> =
  order => order.member;
const blocked: Predicate<Order> =
  order => order.blocked;

const eligible: Predicate<Order> = and(
  and(not(blocked), enough),
  or(domestic, member)
);
~~~

Đọc đúng là **(NOT blocked) AND enough AND (domestic OR member)**. Nếu thiếu ngoặc, phạm vi của NOT hoặc OR có thể thay đổi. Việc gán tên cho predicate con là một cách thiết kế giúp tránh lỗi đó.

### 9.2. Kết quả minh họa

~~~typescript
const examples: ReadonlyArray<Order> = [
  { id: "VN", subtotalMinor: 700,
    country: "VN", member: false, blocked: false },
  { id: "US-MEMBER", subtotalMinor: 700,
    country: "US", member: true, blocked: false },
  { id: "US-GUEST", subtotalMinor: 700,
    country: "US", member: false, blocked: false },
  { id: "SMALL", subtotalMinor: 300,
    country: "VN", member: true, blocked: false },
  { id: "BLOCKED", subtotalMinor: 900,
    country: "VN", member: true, blocked: true }
];

console.log(examples.filter(eligible).map(x => x.id));
// ["VN", "US-MEMBER"]
~~~

Array.filter gọi eligible trên từng Order, nhưng không sửa mảng đầu vào. Mảng kết quả chứa **tham chiếu tới những Order được chọn**; nếu các Order thực sự mutable ở runtime, Readonly của TypeScript không tự làm deep copy.

### 9.3. Các combinator nhiều điều kiện

~~~typescript
function allOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const rules = [...predicates];
  return value =>
    rules.every(rule => rule(value));
}

function anyOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const rules = [...predicates];
  return value =>
    rules.some(rule => rule(value));
}

function noneOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  return not(anyOf(...predicates));
}
~~~

**Array.every** dừng khi gặp false; **Array.some** dừng khi gặp true. Vì vậy allOf/anyOf cũng có short-circuit. Với danh sách rỗng:

~~~typescript
console.log(allOf<number>()(5));  // true
console.log(anyOf<number>()(5));  // false
console.log(noneOf<number>()(5)); // true
~~~

Dòng **const rules = [...predicates]** giữ một bản snapshot của danh sách callback, nhưng không thể bảo đảm các callback không đọc biến bên ngoài đang thay đổi. **Snapshot danh sách hàm** và **snapshot dữ liệu mà hàm phụ thuộc** là hai vấn đề khác nhau.

### 9.4. Tính tương đương của allOf lồng nhau

~~~typescript
const eligibleViaAll = allOf(
  not(blocked),
  enough,
  or(domestic, member)
);

for (const item of examples) {
  if (eligible(item) !== eligibleViaAll(item)) {
    throw new Error("Hai quy tắc khác nhau");
  }
}
~~~

Với các predicate chỉ đọc snapshot như trên, hai cách tổ chức trả cùng kết quả. **Tương đương về hành vi trên tất cả đầu vào** là điều cần được kiểm thử bằng nhiều trường hợp và đánh giá từ đặc tả, không chỉ dựa trên một ví dụ thành công.

## 10. Nhóm điều kiện phức tạp: đọc đặc tả trước khi viết code

### 10.1. Tách yêu cầu ngôn ngữ tự nhiên thành cây logic

Cho quy tắc:

> Một đơn được tham gia chương trình nếu tài khoản đã xác minh, không bị chặn và **hoặc** người dùng có hạng GOLD **hoặc** tổng tiền đạt ít nhất 1.000.

Đặt:

- V = verified.
- B = blocked.
- G = gold.
- A = amountAtLeast1000.

Biểu thức chính xác:

\[
V\land\neg B\land(G\lor A)
\]

Sơ đồ:

~~~mermaid
flowchart TD
    R["AND: Quyết định đủ điều kiện"] --> V["verified"]
    R --> N["NOT"]
    N --> B["blocked"]
    R --> O["OR"]
    O --> G["gold"]
    O --> A["amount >= 1000"]
~~~

Trong một hệ thống kiểm soát quyền truy cập, hãy coi giá trị verified/blocked/gold là **dữ liệu đã được xác thực từ ranh giới tin cậy**. Không tin những boolean này chỉ vì có trong JSON của client.

### 10.2. Sai ngoặc có thể mở rộng quyền

~~~typescript
type Account = Readonly<{
  verified: boolean;
  blocked: boolean;
  gold: boolean;
  amountMinor: number;
}>;

const good = (a: Account) =>
  a.verified &&
  !a.blocked &&
  (a.gold || a.amountMinor >= 1000);

const wrong = (a: Account) =>
  a.verified &&
  !a.blocked &&
  a.gold ||
  a.amountMinor >= 1000;

const unverifiedHighAmount: Account = {
  verified: false,
  blocked: false,
  gold: false,
  amountMinor: 2000
};

console.log(good(unverifiedHighAmount));  // false
console.log(wrong(unverifiedHighAmount)); // true
~~~

Vì **&& ưu tiên cao hơn ||**, biểu thức sai có thể trở thành **(verified AND notBlocked AND gold) OR enoughAmount**. Nếu enoughAmount true, kết quả true bất kể verified/blocked.

### 10.3. Tạo nhóm điều kiện có tên trong Java

~~~java
Predicate<Account> verified = a -> a.verified;
Predicate<Account> blocked = a -> a.blocked;
Predicate<Account> gold = a -> a.gold;
Predicate<Account> enough = a -> a.amountMinor >= 1000L;

Predicate<Account> goldOrEnough = gold.or(enough);
Predicate<Account> rule = verified
    .and(blocked.negate())
    .and(goldOrEnough);
~~~

Đoạn Java này là **phác thảo sử dụng một class Account do ứng dụng định nghĩa**, không phải đoạn độc lập. Điểm chính là việc đặt tên **goldOrEnough** buộc ta xác định phạm vi OR rõ ràng.

### 10.4. Điều kiện dương thường dễ đọc hơn phủ định hai lần

So sánh:

~~~text
NOT( isNotVerified OR isNotMember )

với

isVerified AND isMember
~~~

Hai biểu thức có thể tương đương theo luật De Morgan nếu các predicate có nghĩa đối ngẫu chính xác. Nhưng trong nghiệp vụ, tên như **isNotVerified** có thể chứa cả trường hợp **UNKNOWN**, nên cần làm rõ domain thay vì biến đổi bằng đại số mù quáng.

### 10.5. Chia nhóm theo ý nghĩa nghiệp vụ

Một quy tắc lớn có thể được xây bằng những nhóm:

~~~text
identityRequirements = verified AND active
eligibilityGroup = member OR domestic
restrictionGroup = NOT blocked AND NOT expired

finalRule =
  identityRequirements AND
  eligibilityGroup AND
  restrictionGroup
~~~

Khi điều kiện được đặt tên theo nghiệp vụ, người review dễ kiểm tra: yêu cầu nào bắt buộc, yêu cầu nào là lựa chọn thay thế và yêu cầu nào là điều kiện cấm.

## 11. Null, kiểu dữ liệu và ba trạng thái đúng/sai/chưa biết

### 11.1. Boolean chỉ có hai giá trị, dữ liệu nghiệp vụ có thể chưa biết

Giả sử người dùng chưa xác minh danh tính, nhưng trường verified trong JSON bị thiếu. Không nên tự động coi **not verified** là **verified** chỉ vì dùng not sai phạm vi. Trong TypeScript/Java, dữ liệu có thể chứa null/undefined hoặc một mã **UNKNOWN**.

~~~typescript
type Verification =
  | "VERIFIED"
  | "NOT_VERIFIED"
  | "UNKNOWN";

function isVerified(value: Verification): boolean {
  return value === "VERIFIED";
}

console.log(isVerified("UNKNOWN")); // false
~~~

Ở đây quyết định chấp nhận chỉ khi có xác minh rõ ràng. **UNKNOWN** không được tự coi là một trạng thái đủ quyền.

### 11.2. “Không bị cấm” không tự đồng nghĩa với “được phép”

~~~text
NOT isBlocked = true
không tự chứng minh:
  - danh tính đã xác thực,
  - quyền hiện tại hợp lệ,
  - dữ liệu đánh giá chính sách còn mới,
  - nguồn xác minh đã phản hồi thành công.
~~~

Một chính sách an toàn phải bao gồm **các điều kiện cho phép dương** ở đúng ranh giới, không chỉ phủ định một cờ cấm. Khi dữ liệu policy bị thiếu hoặc backend không truy vấn được, shell cần một **quy tắc fail-closed/đưa về kiểm tra bổ sung** theo yêu cầu hệ thống; không đơn giản biến lỗi thành false rồi negate thành true.

### 11.3. Dùng một Result có kiểu khi cần phân biệt lỗi

~~~typescript
type CheckResult =
  | Readonly<{ kind: "PASS" }>
  | Readonly<{ kind: "FAIL"; reason: string }>
  | Readonly<{ kind: "UNKNOWN"; reason: string }>;

function verifiedCheck(
  state: Verification
): CheckResult {
  switch (state) {
    case "VERIFIED":
      return { kind: "PASS" };
    case "NOT_VERIFIED":
      return { kind: "FAIL", reason: "Chưa xác minh" };
    case "UNKNOWN":
      return { kind: "UNKNOWN", reason: "Không có kết quả" };
  }
}
~~~

Nếu chỉ trả boolean, **FAIL** và **UNKNOWN** có thể bị gộp thành false. Sự gộp ấy có thể đúng cho quyết định **không cấp quyền**, nhưng không đủ cho **thông báo, retry, báo cáo hoặc đánh giá chất lượng dữ liệu**.

### 11.4. Cần định nghĩa AND/OR ở mức domain khi có UNKNOWN

Đừng lấy bảng chân trị hai giá trị rồi ngầm áp lên ba trạng thái. Nếu muốn logic ba giá trị, phải định nghĩa cách kết hợp riêng; ví dụ một lựa chọn bảo thủ:

~~~text
PASS AND UNKNOWN -> UNKNOWN
FAIL AND UNKNOWN -> FAIL
PASS OR UNKNOWN  -> PASS
FAIL OR UNKNOWN  -> UNKNOWN
~~~

Đây chỉ là **một chính sách logic ba giá trị tham khảo**, không được dùng thay luật phân quyền. Đặc biệt, **UNKNOWN** có thể do service gặp lỗi — không phải một giá trị truthy/falsy tùy ý.

### 11.5. Cẩn trọng với Boolean có thể null trong Java

~~~java
Boolean flagged = null;

// Có thể ném NullPointerException do unboxing:
// boolean denied = !flagged;

boolean explicitlyTrue =
    Boolean.TRUE.equals(flagged);  // false
~~~

Sử dụng **Boolean.TRUE.equals** giúp tránh NPE khi so giá trị hộp có thể null; nhưng **việc coi null là false có được phép hay không** phải phụ thuộc nghĩa của field. Với quyền truy cập, cần phân biệt thiếu thông tin với xác nhận không bị chặn.

### 11.6. Type guards và Predicate<T> thông thường

TypeScript có những hàm **type predicate** để thu hẹp kiểu:

~~~typescript
function isString(value: unknown): value is string {
  return typeof value === "string";
}

const raw: unknown = "abc";
if (isString(raw)) {
  console.log(raw.toUpperCase()); // ABC
}
~~~

Combinator generic có kiểu **Predicate<T> = (value:T)=>boolean** chỉ bảo toàn Boolean, **không tự bảo toàn thông tin type guard** của mỗi nhánh. Nếu cần hợp thành type guards mà compiler hiểu kiểu đã được thu hẹp, phải thiết kế một API chuyên biệt có **type predicate signatures** tương ứng; không ép kiểu mù quáng bằng as.

### 11.7. SQL thường có NULL/UNKNOWN

Trong SQL tiêu chuẩn, biểu thức so sánh với NULL thường cho **UNKNOWN** và logic WHERE không đơn giản giống boolean hai giá trị trong Java. Ví dụ:

~~~sql
-- flag NULL không được hiểu mặc định là false.
SELECT *
FROM orders
WHERE NOT (blocked = TRUE);
~~~

Với blocked là NULL, biểu thức **blocked = TRUE** có thể là UNKNOWN; NOT UNKNOWN vẫn UNKNOWN, nên row không vượt qua điều kiện WHERE. Trong Java/TypeScript, phải **tự mô hình hóa null/unknown** để đạt chính sách tương đương; không coi việc chuyển predicate từ code sang SQL chỉ là sao chép toán tử.

### 11.8. Validation phải diễn ra trước phép tính miền

Nếu input đến từ HTTP/JSON hoặc database cũ, cần kiểm tra:

- Field tồn tại và đúng kiểu.
- Số tiền, quantity, timestamp nằm trong miền hợp lệ.
- Cờ boolean thực sự là boolean, không phải chuỗi "false".
- Phân biệt missing, null và giá trị được xác nhận.
- Nguồn actor/role/trạng thái chặn được tin cậy.

Một **Predicate<Order>** chỉ là interface phép quyết định, không phải validator tự động cho object nhận từ thế giới bên ngoài.

## 12. Điều kiện có lỗi: fail-fast, gom lỗi hay retry?

### 12.1. Boolean false khác exception

~~~java
Predicate<String> validCode =
    code -> code.matches("[A-Z]{3}[0-9]{2}");

Predicate<String> nonNull =
    value -> value != null;

Predicate<String> safeValidCode =
    nonNull.and(validCode);
~~~

Với null, safeValidCode trả false vì guard. Nhưng nếu validCode ném lỗi vì một bug khác, Java sẽ truyền exception ra ngoài; **Predicate.and không tự biến exception thành false**.

### 12.2. Khi cần trả lý do từ chối

Đối với một bộ lọc đơn giản, boolean là đủ: được chọn hay không. Với validation đầu vào, người dùng thường cần biết **field nào và tại sao bị từ chối**.

~~~typescript
type ValidationError = Readonly<{
  field: string;
  message: string;
}>;

type ValidationResult =
  | Readonly<{ ok: true }>
  | Readonly<{
      ok: false;
      errors: ReadonlyArray<ValidationError>;
    }>;
~~~

Nếu muốn **tích lũy mọi lỗi**, hãy chạy các validator cần thiết và tạo danh sách lỗi. Không nên dùng allOf Boolean short-circuit rồi hy vọng thu được tất cả nguyên nhân.

### 12.3. Lọc dữ liệu khác với xác thực dữ liệu

| Mục tiêu | Hình thức phù hợp |
| --- | --- |
| Chọn các số dương từ List | Predicate + filter |
| Kiểm tra có ít nhất một item hợp lệ | anyMatch / anyOf |
| Kiểm tra mọi item thỏa bất biến | allMatch / allOf |
| Xác định lỗi đầu tiên | Result/Either hoặc vòng lặp fail-fast |
| Tích lũy nhiều lỗi nhập liệu | Validation/list errors |
| Đọc quyền từ service ngoài | Shell adapter, lỗi hạ tầng tường minh |

Không dùng một boolean để gộp cả **điều kiện không đúng, dữ liệu bị thiếu, lỗi network và lỗi lập trình**. Những tình huống đó có cách phản ứng khác nhau.

### 12.4. Đặt tác dụng phụ ở ranh giới

~~~text
Application shell:
  authenticate actor
  load trusted membership / blocklist / policy snapshot
  validate input & policy version
        |
        v
Pure core:
  notBlocked AND enough AND (domestic OR member)
        |
        v
  true / false hoặc Domain Decision
        |
        v
Shell:
  quyết định thực thi, ghi audit, lưu trạng thái
~~~

Trong hệ thống cần phân quyền thật, core có thể trả **decision data**, nhưng shell vẫn chịu trách nhiệm **enforce** với kiểm soát thời điểm, transaction và identity thật. Một phép kiểm tra thuần túy được thực hiện từ snapshot cũ không tự chứng minh quyền hiện tại chưa đổi.

## 13. Predicate bất đồng bộ: vì sao không thể chỉ dùng && với Promise?

### 13.1. Promise<boolean> chưa phải boolean

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

// Không nên viết:
// const result = asyncCheckA(order) && asyncCheckB(order);
~~~

Trong JavaScript, một Promise object là **truthy** dù Promise ấy sẽ resolve false. Toán tử && không tự chờ kết quả Promise; vì vậy biểu thức trên **không thực hiện AND trên hai giá trị Boolean bất đồng bộ**.

### 13.2. Một combinator async có short-circuit tuần tự

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

function andAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    const passed = await first(value);
    if (!passed) return false;
    return await second(value);
  };
}

function orAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    const passed = await first(value);
    if (passed) return true;
    return await second(value);
  };
}

function notAsync<T>(
  predicate: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => !(await predicate(value));
}
~~~

Các hàm trên **thực sự chờ Promise** và giữ thứ tự từ trái sang phải. Nếu first reject, lỗi Promise lan ra; second không chạy. Việc tải service ngoài vẫn là **hiệu ứng**: andAsync không biến những lời gọi network thành pure.

### 13.3. Chạy song song không tự giữ short-circuit

~~~typescript
// Hai lời gọi được bắt đầu ngay:
// const [a, b] = await Promise.all([
//   first(value), second(value)
// ]);
// return a && b;
~~~

Nếu first trả false, second **vẫn đã khởi chạy**. Điều này có thể hữu ích khi hai phép kiểm tra độc lập, rẻ và không có hiệu ứng nguy hiểm, nhưng **không tương đương về số lời gọi và dấu vết tác dụng phụ** với andAsync tuần tự.

Với API chậm, cần thiết kế **timeout, rate limit, max concurrency, cancellation và retry policy**. Nếu backend cần chứng minh quyền truy cập, thời điểm đánh giá và độ mới của dữ liệu cũng phải được kiểm soát.

### 13.4. Async predicate không phải nơi lý tưởng cho hành động không thể đảo ngược

Không dùng một predicate đặt tên **hasPaid** để tự gọi gateway **charge** rồi trả boolean. “Đã thanh toán?” là **phép kiểm tra sự kiện đã xác nhận**; “thực hiện thanh toán” là một **command có side effect** cần idempotency, xử lý lỗi, transaction/reconciliation. Nhét chúng vào AND/OR dễ làm hệ thống bỏ qua hoặc lặp hành động do short-circuit/retry.

### 13.5. Nếu có thể, tách dữ liệu bất đồng bộ khỏi phép hợp thành Boolean

Một hướng dễ suy luận:

~~~text
Shell:
  verified = await identityService.verify(...)
  membership = await memberService.getSnapshot(...)
  policy = loadValidatedPolicy(...)

Core:
  eligible = notBlocked(snapshot)
    AND enough(snapshot)
    AND (domestic(snapshot) OR member(snapshot))
~~~

Nếu yêu cầu nhất quán nghiêm ngặt giữa các fact từ hệ thống khác nhau, **không mặc định các lời gọi độc lập là một snapshot nguyên tử**. Cần xác định phiên bản, thời điểm hiệu lực hoặc giao thức phối hợp phù hợp. Mục tiêu của tách lớp là làm lộ phụ thuộc, không che đi vấn đề phân tán.

## 14. Kiểm thử predicate composition

Kiểm thử tốt phải bao gồm cả **giá trị Boolean** lẫn những điều kiện mà implementation có thể bỏ qua hoặc thất bại: **thứ tự short-circuit, null, dữ liệu thiếu, danh sách rule rỗng và cách nhóm ngoặc**.

### 14.1. Kiểm tra bảng chân trị đủ bốn trường hợp

Một test TypeScript tự chứa:

~~~typescript
type Flags = Readonly<{ a: boolean; b: boolean }>;
type Predicate<T> = (item: T) => boolean;

const and = <T>(
  p: Predicate<T>, q: Predicate<T>
): Predicate<T> => x => p(x) && q(x);

const or = <T>(
  p: Predicate<T>, q: Predicate<T>
): Predicate<T> => x => p(x) || q(x);

const not = <T>(
  p: Predicate<T>
): Predicate<T> => x => !p(x);

const p: Predicate<Flags> = x => x.a;
const q: Predicate<Flags> = x => x.b;
const values = [false, true];

for (const a of values) {
  for (const b of values) {
    const flags = { a, b };
    if (and(p, q)(flags) !== (a && b)) {
      throw new Error("AND sai");
    }
    if (or(p, q)(flags) !== (a || b)) {
      throw new Error("OR sai");
    }
    if (not(p)(flags) !== !a) {
      throw new Error("NOT sai");
    }
  }
}
console.log("PASS: truth table");
~~~

Đây là **bốn tổ hợp giá trị**, không phải chỉ bốn ví dụ tùy chọn. Khi biểu thức phức tạp có nhiều điều kiện, nên ưu tiên **bộ ca biên có tính phân biệt** và property-based tests.

### 14.2. Test hai luật De Morgan

~~~typescript
type Flag = Readonly<{ p: boolean; q: boolean }>;
const combinations: Flag[] = [
  { p: false, q: false },
  { p: false, q: true },
  { p: true, q: false },
  { p: true, q: true }
];

for (const { p, q } of combinations) {
  if (!(p && q) !== (!p || !q)) {
    throw new Error("De Morgan AND sai");
  }
  if (!(p || q) !== (!p && !q)) {
    throw new Error("De Morgan OR sai");
  }
}
~~~

Đoạn này kiểm tra **kết quả Boolean**. Nếu dùng các callback có state, phải bổ sung kiểm tra **số lần gọi và lỗi** khi đó là một phần hợp đồng.

### 14.3. Kiểm tra thứ tự và short-circuit

~~~typescript
const visited: string[] = [];
const first = (_: number) => {
  visited.push("first");
  return false;
};
const second = (_: number) => {
  visited.push("second");
  return true;
};
const combined = (value: number) =>
  first(value) && second(value);

if (combined(1) !== false ||
    visited.join(",") !== "first") {
  throw new Error("Short-circuit AND sai");
}
~~~

Ở đây callback có **side effect chỉ để quan sát trong test**. Nó chứng minh vế phải không chạy sau khi vế trái false. Đối với OR, đặt vế trái true và kiểm tra vế phải không chạy.

### 14.4. Test null safety

~~~java
Predicate<String> notNull = s -> s != null;
Predicate<String> lengthAtLeast3 = s -> s.length() >= 3;

Predicate<String> safe = notNull.and(lengthAtLeast3);

if (safe.test(null) ||
    safe.test("ab") ||
    !safe.test("abc")) {
    throw new AssertionError("Null guard sai");
}
~~~

Đoạn này minh họa một test đặt bên trong ngữ cảnh có import **java.util.function.Predicate**. Không nên giả định **lengthAtLeast3.negate()** tự an toàn cho null.

### 14.5. Test chính sách miền theo tổ hợp

Với **notBlocked AND enough AND (domestic OR member)**, tối thiểu phải test:

| Blocked | Enough | Domestic | Member | Expected |
| --- | --- | --- | --- | --- |
| false | true | true | false | true |
| false | true | false | true | true |
| false | true | false | false | false |
| false | false | true | true | false |
| true | true | true | true | false |
| true | false | false | false | false |

Các trường hợp này phân biệt rõ **AND bắt buộc** và **OR lựa chọn**, phát hiện nguy cơ một nhánh OR vô tình nằm ngoài phần AND.

### 14.6. Test list rỗng

~~~typescript
function allOf<T>(
  rules: ReadonlyArray<(x: T) => boolean>
): (x: T) => boolean {
  return x => rules.every(rule => rule(x));
}

function anyOf<T>(
  rules: ReadonlyArray<(x: T) => boolean>
): (x: T) => boolean {
  return x => rules.some(rule => rule(x));
}

if (!allOf<number>([])(123) ||
    anyOf<number>([])(123)) {
  throw new Error("Identity sai");
}
~~~

Trong TypeScript ví dụ này allOf/anyOf nhận **một mảng**, khác với chữ ký **rest parameters** ở mục 9. Hai API đều có ý nghĩa nhưng phải dùng nhất quán: **allOf([p,q])** so với **allOf(p,q)**. Nếu framework nạp rule từ config, cần test cả trường hợp config rỗng là **hợp lệ về cú pháp nhưng không hợp lệ về nghiệp vụ**.

### 14.7. Property-based tests

Với predicate thuần túy, total và xác định trên cùng miền đầu vào:

- **Double negation:** not(not(p))(x) = p(x).
- **De Morgan:** not(and(p,q))(x) = or(not(p),not(q))(x).
- **Identity:** and(p,true)(x) = p(x), or(p,false)(x) = p(x).
- **Commutativity:** and(p,q)(x) = and(q,p)(x) về kết quả Boolean.
- **Associativity:** and(and(p,q),r)(x) = and(p,and(q,r))(x).
- **Absorption:** or(p,and(p,q))(x) = p(x).
- **Empty rules:** allOf([]) true; anyOf([]) false.
- **Rule consistency:** cả hai cách mô tả cùng một chính sách business phải đưa cùng quyết định.

Property-based testing không thay **test bảo mật/tích hợp**. Một kết quả Boolean chính xác trên snapshot không chứng minh actor đã được xác thực hoặc dữ liệu policy đúng phiên bản.

### 14.8. Mutation test như một kỹ thuật đánh giá test

Thử **đổi AND thành OR**, **bỏ negate**, **đổi thứ tự null guard** trong một môi trường test có kiểm soát. Nếu test vẫn xanh sau thay đổi ngữ nghĩa quan trọng, bộ test chưa đủ phân biệt các trường hợp. Đây là ý tưởng của **mutation testing**, không phải hướng dẫn thay code production để thử tùy tiện.

## 15. Hiệu năng, độ rõ ràng và lựa chọn nơi đặt điều kiện

### 15.1. Đặt điều kiện rẻ trước có thể giảm số phép kiểm tra

~~~java
Predicate<Order> cheap = order -> order.subtotalMinor > 0L;
Predicate<Order> expensive = order ->
    complexPureCalculation(order);

Predicate<Order> combined = cheap.and(expensive);
~~~

Đây là **phác thảo**, complexPureCalculation là hàm ứng dụng phải cung cấp. Nếu cheap thường false, expensive ít được gọi hơn. Nhưng điều đó chỉ là một **giả thuyết hiệu năng** cần đo; thay thứ tự còn có thể ảnh hưởng tính an toàn khi một điều kiện làm nhiệm vụ guard cho điều kiện sau.

### 15.2. Không tối ưu bằng cách phá thứ tự phụ thuộc

~~~java
Predicate<String> exists = s -> s != null;
Predicate<String> longEnough = s -> s.length() >= 5;

Predicate<String> correct = exists.and(longEnough);
// longEnough.and(exists) không an toàn với null.
~~~

Không được chuyển longEnough lên trước chỉ vì nghĩ nó lọc được nhiều hơn nếu input vẫn có thể null. Một phép đánh giá nhanh không có giá trị nếu sai hợp đồng.

### 15.3. Không nhầm composition với nested database queries

~~~text
for each Order:
  isMember = database.query(memberId)
  isBlocked = remoteRiskService.check(orderId)
  eligible = isMember AND NOT isBlocked
~~~

Trong trường hợp này, chi phí chính có thể là **I/O N+1, độ trễ mạng và độ mới dữ liệu**, không phải overhead của Predicate.and. Có thể batch fetch hoặc nạp snapshot trước; sau đó dùng pure predicates trên dữ liệu trong RAM. Quyết định kiến trúc quan trọng hơn việc đổi cú pháp and/or.

### 15.4. Java Stream.filter liên tiếp và Predicate.and

~~~java
List<Order> acceptedA = orders.stream()
    .filter(notBlocked.and(enough))
    .collect(java.util.stream.Collectors.toList());

List<Order> acceptedB = orders.stream()
    .filter(notBlocked)
    .filter(enough)
    .collect(java.util.stream.Collectors.toList());
~~~

Nếu predicate thuần túy và điều kiện giống nhau, **hai phiên bản thường chọn cùng phần tử**. Các Stream.filter đều lazy trước terminal operation, nhưng cấu trúc pipeline/dispatch có thể khác; không khẳng định một bên luôn nhanh hơn. Nếu callback có side effect hoặc dữ liệu bị thay đổi đồng thời, khó suy luận tương đương tổng quát.

### 15.5. anyMatch, allMatch và noneMatch kiểm tra các phần tử

Java Stream có:

~~~java
boolean existsEligible =
    orders.stream().anyMatch(eligible);

boolean allEligible =
    orders.stream().allMatch(eligible);

boolean noneEligible =
    orders.stream().noneMatch(eligible);
~~~

**Predicate.and/or/not** kết hợp **các điều kiện trên cùng một phần tử**. Ngược lại **Stream.anyMatch/allMatch/noneMatch** kết hợp **kết quả kiểm tra trên các phần tử của Stream**.

Đây là hai tầng kết hợp logic khác nhau:

~~~text
eligible(order) = notBlocked(order) AND enough(order)

orders.stream().anyMatch(eligible)
  = tồn tại một order đủ điều kiện

orders.stream().allMatch(eligible)
  = mọi order đều đủ điều kiện
~~~

Với Stream rỗng, anyMatch false, allMatch true, noneMatch true — tương ứng với các identity Boolean. Cần kiểm tra dữ liệu đầu vào có **ít nhất một phần tử** nếu nghiệp vụ yêu cầu điều đó.

### 15.6. Parallel Stream và callback có trạng thái

Một predicate chứa counter mutable, ghi log có thứ tự hoặc sửa collection chia sẻ không an toàn khi được dùng trên **parallelStream**. Ngay cả với AtomicInteger, việc đếm số lần test có thể không phải hợp đồng của pipeline nếu stream short-circuit.

Ưu tiên predicate **stateless, non-interfering** cho các phép lọc song song. Với dữ liệu lớn, đo hiệu năng trên workload thật, chú ý allocation, thread pool, CPU contention và tỷ lệ phần tử bị loại bỏ.

### 15.7. Vòng lặp có thể là cách thể hiện tốt nhất

~~~java
static boolean eligibleFast(
        boolean blocked,
        long amount,
        boolean domestic,
        boolean member) {
    return !blocked &&
        amount >= 500L &&
        (domestic || member);
}
~~~

Nếu quy tắc chỉ có một nơi dùng và không cần cấu hình/chuyển hành vi, một hàm Boolean có tên có thể **rõ ràng hơn** một chuỗi Predicate dài. Composition phù hợp khi **điều kiện con có khả năng tái sử dụng, cần test độc lập hoặc được chọn theo chính sách**, không phải vì muốn tránh mọi biểu thức trực tiếp.

### 15.8. Chi phí của một danh sách predicate

Nếu có hàng nghìn quy tắc, cần phân biệt:

- **Thời gian dựng pipeline**: tạo object hàm, capture cấu hình và kiểm tra danh sách.
- **Thời gian evaluate**: gọi các predicate trên từng dữ liệu.
- **Khả năng short-circuit**: những quy tắc đầu có thể lọc hầu hết phần tử.
- **Khả năng tái sử dụng**: dựng một lần theo policy version hay dựng lại mỗi item.
- **Mức độ sâu**: chuỗi and/or lồng nhau hay một vòng lặp trong callback.

Không có quy tắc “HOF nhanh hơn loop” hay ngược lại cho mọi runtime; xác định **bottleneck trước rồi mới tối ưu**.

## 16. Chương trình TypeScript độc lập: các combinator và bảng chân trị

Để không chỉ dựa vào những đoạn mã rời, chương trình sau cho thấy **định nghĩa combinator**, **kiểm thử luật Boolean** và **đánh giá quy tắc đơn hàng** trong một module. Có thể đặt vào file thực hành **PredicateCompositionDemo.ts** trong một dự án TypeScript hỗ trợ ES2015+ rồi biên dịch và chạy JavaScript đầu ra. Bài này chỉ chứa code minh họa trong Markdown; không tạo file mã bên ngoài tài liệu.

~~~typescript
type Predicate<T> = (value: T) => boolean;

function and<T>(
  p: Predicate<T>,
  q: Predicate<T>
): Predicate<T> {
  return value => p(value) && q(value);
}

function or<T>(
  p: Predicate<T>,
  q: Predicate<T>
): Predicate<T> {
  return value => p(value) || q(value);
}

function not<T>(p: Predicate<T>): Predicate<T> {
  return value => !p(value);
}

function allOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...predicates];
  return value =>
    snapshot.every(predicate => predicate(value));
}

function anyOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...predicates];
  return value =>
    snapshot.some(predicate => predicate(value));
}

function noneOf<T>(
  ...predicates: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  return not(anyOf(...predicates));
}

type Order = Readonly<{
  id: string;
  subtotalMinor: number;
  country: string;
  member: boolean;
  blocked: boolean;
}>;

function requireOrder(order: Order): Order {
  if (typeof order.id !== "string" ||
      !order.id.trim() ||
      typeof order.subtotalMinor !== "number" ||
      !Number.isSafeInteger(order.subtotalMinor) ||
      order.subtotalMinor < 0 ||
      typeof order.country !== "string" ||
      !/^[A-Z]{2}$/.test(order.country) ||
      typeof order.member !== "boolean" ||
      typeof order.blocked !== "boolean") {
    throw new Error("Order snapshot không hợp lệ");
  }
  return Object.freeze({ ...order });
}

function assertBoolean(
  label: string,
  actual: boolean,
  expected: boolean
): void {
  if (actual !== expected) {
    throw new Error(label + ": sai Boolean");
  }
}

function main(): void {
  // Các predicate chỉ đọc Order, không có side effect.
  const blocked: Predicate<Order> = o => o.blocked;
  const enough: Predicate<Order> =
    o => o.subtotalMinor >= 500;
  const domestic: Predicate<Order> =
    o => o.country === "VN";
  const member: Predicate<Order> = o => o.member;

  // NOT blocked AND enough AND (domestic OR member).
  const eligible: Predicate<Order> =
    and(and(not(blocked), enough),
        or(domestic, member));

  const eligibleViaList = allOf(
    not(blocked), enough, or(domestic, member)
  );

  const input: ReadonlyArray<Order> = [
    {
      id: "VN", subtotalMinor: 700,
      country: "VN", member: false, blocked: false
    },
    {
      id: "US-MEMBER", subtotalMinor: 700,
      country: "US", member: true, blocked: false
    },
    {
      id: "US-GUEST", subtotalMinor: 700,
      country: "US", member: false, blocked: false
    },
    {
      id: "SMALL", subtotalMinor: 300,
      country: "VN", member: true, blocked: false
    },
    {
      id: "BLOCKED", subtotalMinor: 900,
      country: "VN", member: true, blocked: true
    }
  ];
  const orders = input.map(requireOrder);
  const expected = [true, true, false, false, false];

  orders.forEach((order, index) => {
    assertBoolean(
      order.id,
      eligible(order),
      expected[index]
    );
    assertBoolean(
      order.id + " via allOf",
      eligibleViaList(order),
      expected[index]
    );
  });

  const acceptedIds =
    orders.filter(eligible).map(o => o.id);
  if (acceptedIds.join(",") !== "VN,US-MEMBER") {
    throw new Error("Filter không đúng chính sách");
  }

  assertBoolean("anyOf([])", anyOf<number>()(5), false);
  assertBoolean("allOf([])", allOf<number>()(5), true);
  assertBoolean("noneOf([])", noneOf<number>()(5), true);

  // Bảng chân trị và luật De Morgan.
  type Flag = Readonly<{ a: boolean; b: boolean }>;
  const pa: Predicate<Flag> = x => x.a;
  const pb: Predicate<Flag> = x => x.b;
  for (const a of [false, true]) {
    for (const b of [false, true]) {
      const flags = { a, b };
      assertBoolean(
        "AND",
        and(pa, pb)(flags),
        a && b
      );
      assertBoolean(
        "OR",
        or(pa, pb)(flags),
        a || b
      );
      assertBoolean(
        "De Morgan 1",
        not(and(pa, pb))(flags),
        or(not(pa), not(pb))(flags)
      );
      assertBoolean(
        "De Morgan 2",
        not(or(pa, pb))(flags),
        and(not(pa), not(pb))(flags)
      );
    }
  }

  // Kiểm tra vế phải không chạy nếu AND đã false.
  let secondCalls = 0;
  const falseFirst: Predicate<number> = () => false;
  const countedSecond: Predicate<number> = () => {
    secondCalls += 1;
    return true;
  };
  assertBoolean(
    "Short circuit",
    and(falseFirst, countedSecond)(42),
    false
  );
  if (secondCalls !== 0) {
    throw new Error("Không giữ short-circuit");
  }

  console.log("PASS: predicate composition");
  console.log(acceptedIds); // ["VN", "US-MEMBER"]
}

main();
~~~

### 16.1. Những gì chương trình minh họa

Đoạn main kiểm tra **hai cách xây chính sách**, danh sách rỗng, cả bốn tổ hợp p/q, hai luật De Morgan và việc vế phải của AND bị bỏ qua. Chương trình dùng **Object.freeze** cho snapshot do chính nó dựng. Đầu vào từ một API thực tế vẫn phải được decode/validate trước khi tin là Order: TypeScript type annotation **không phải runtime decoder**.

### 16.2. Đầu vào khác kiểu có thể thay đổi kết quả

Nếu một payload bên ngoài có member là chuỗi "false", JavaScript coi chuỗi không rỗng là truthy trong biểu thức OR, dù người dùng mong false. **requireOrder** kiểm tra boolean runtime để minh họa ranh giới validation, nhưng còn phải kiểm tra **actor/tenant, provenance và policy version** ở shell khi đưa vào hệ thống thật.

### 16.3. Bảo toàn thứ tự kiểm tra

Trong **eligible**, điều kiện not(blocked) được chạy trước. Khi blocked true, amount và domestic/member không cần chạy. Đây là một quyết định phù hợp với rule, nhưng **không phải bằng chứng tự thân rằng blocklist được cập nhật tức thời**. Tính mới của snapshot do tầng ứng dụng bảo đảm theo hợp đồng.

### 16.4. Vì sao không chỉ viết một biểu thức?

~~~typescript
function eligibleDirect(order: Order): boolean {
  return !order.blocked &&
    order.subtotalMinor >= 500 &&
    (order.country === "VN" || order.member);
}
~~~

Nếu quy tắc chỉ dùng một lần, **eligibleDirect** có thể rõ hơn. Combinator có giá trị khi các điều kiện **được tái sử dụng, đặt tên, chọn theo dữ liệu cấu hình hoặc cần kiểm thử riêng**. Mục tiêu là làm logic rõ và đúng, không phải biến mọi biểu thức Boolean thành một framework.

## 17. Những lỗi thiết kế và anti-pattern thường gặp

### 17.1. Dùng OR khi yêu cầu hai điều kiện bắt buộc

~~~text
Đặc tả: verified AND paid
Sai:     verified OR paid
~~~

OR có thể cho phép một đơn chưa thanh toán chỉ vì tài khoản đã xác minh, hoặc ngược lại. Đây là **thay đổi luật nghiệp vụ**, không phải tối ưu code.

### 17.2. Không nhóm OR trong một chuỗi AND

~~~typescript
// Yêu cầu: verified AND (member OR domestic).
// Sai: verified && member || domestic.
~~~

Khi domestic true, biểu thức sai có thể trả true ngay cả nếu verified false. Dùng ngoặc tường minh hoặc predicate group có tên.

### 17.3. Phủ định sai phạm vi

~~~text
NOT (blocked OR expired)
khác:
(NOT blocked) OR expired
~~~

Cách thứ hai có thể chấp nhận đơn **đã hết hạn**. Kiểm tra De Morgan và bảng chân trị để xác định nghĩa thật.

### 17.4. Đổi thứ tự guard và dereference

~~~java
Predicate<String> notNull = x -> x != null;
Predicate<String> longName = x -> x.length() >= 5;

// An toàn:
Predicate<String> valid = notNull.and(longName);
// Không tương đương về lỗi trên null:
Predicate<String> unsafe = longName.and(notNull);
~~~

Tính giao hoán của phép AND trong đại số Boolean không có nghĩa ta có thể tùy tiện đổi thứ tự **các hàm partial**.

### 17.5. Đặt một hành động vào predicate

~~~text
boolean charged = chargeCard(order) && hasReceipt(order)
~~~

Việc gọi chargeCard có side effect và có thể bị lặp hoặc bỏ qua khi biểu thức đổi nhóm. Thanh toán cần command, idempotency, gateway result và reconciliation, **không nên bị biến thành điều kiện kiểm tra thuần túy**.

### 17.6. Dùng negate để che lỗi dữ liệu

Nếu một hàm **isBlocked** trả false khi service blocklist timeout, thì **isBlocked.negate()** sẽ trả true, có thể vô tình cấp quyền. Lỗi **UNKNOWN/TIMEOUT** cần được mô hình tường minh thay vì ép thành false.

### 17.7. Dùng allOf([]) để suy ra quyền truy cập

allOf([]) = true theo toán học, nhưng nếu danh sách policy trống vì **config bị mất**, nó có thể làm fail-open. Yêu cầu shell kiểm tra danh sách rule bắt buộc **không được rỗng** trước khi vào pure core.

### 17.8. Dùng anyOf cho các điều kiện bắt buộc

Một trong các điều kiện **ageValid OR permissionValid OR paymentValid** đúng không chứng minh toàn bộ quy trình hợp lệ. Hãy phân biệt **lựa chọn thay thế thực sự** với **yêu cầu bắt buộc** trong đặc tả.

### 17.9. Ghi log trong mọi predicate rồi kỳ vọng luôn đủ log

Predicate.and/or short-circuit nên một số callback không chạy. Muốn audit **mọi lý do thất bại**, hãy thiết kế một bước validation/audit riêng, không dựa vào side effects trong các predicate.

### 17.10. Ghép danh sách điều kiện quá sâu

Hàng nghìn nested Predicate.and có thể khó debug hoặc gặp overhead call-depth. Với nhiều rule, dùng **một callback duyệt List** hoặc một engine quy tắc có hợp đồng tường minh; đo trước khi chọn tối ưu.

### 17.11. Cho rằng allMatch và allOf giống nhau

**allOf([p,q])(order)** kiểm tra nhiều predicate trên một Order. **orders.stream().allMatch(p)** kiểm tra p trên mọi Order. Nhầm hai cấp có thể biến luật “đơn phải thỏa mọi điều kiện” thành “mọi đơn thỏa một điều kiện”.

### 17.12. Nhầm SQL NULL với false

Trong SQL ba giá trị, NOT UNKNOWN vẫn UNKNOWN. Nếu dùng logic Java với Boolean có thể null hoặc ép null thành false, kết quả có thể lệch so với WHERE trong database. Cần có chính sách cho null và test hai tầng.

### 17.13. Hoán đổi predicate có exception

~~~java
Predicate<String> parse = s -> Integer.parseInt(s) > 5;
Predicate<String> nonNull = s -> s != null;
~~~

parse.and(nonNull) có thể lỗi trước khi kiểm tra null. Đổi thành nonNull.and(parse) tránh được null nhưng không làm parse an toàn cho chuỗi "abc". Cần validate format riêng nếu đó là input hợp lệ về mặt kiểu nhưng có thể sai nội dung.

### 17.14. Dùng Promise trực tiếp trong AND

Promise là object truthy. Biểu thức **asyncA(x) && asyncB(x)** không thực hiện AND trên kết quả hai Promise. Phải await rồi dùng toán tử Boolean, hoặc một combinator async có hợp đồng short-circuit rõ.

### 17.15. Tối ưu thứ tự trước khi hiểu policy

Đặt điều kiện có xác suất false cao trước có thể giảm số lần gọi vế sau, nhưng không được phá **null guard, thứ tự phải có hoặc audit semantics**. Một phép tối ưu phải có kiểm thử tương đương và dữ liệu đo đại diện.

### 17.16. Dùng Predicate như một trình kiểm tra quyền đầy đủ

Một predicate chỉ so các giá trị đã có. Quyền thực thi thật còn cần **xác thực actor, nguồn policy, dữ liệu mới nhất, kiểm soát concurrency và enforcement**. Không mở quyền chỉ vì client gửi field isAdmin=true.

### 17.17. Giấu remote lookup vào một lambda ngắn

~~~java
// Phác thảo có I/O, không pure:
// Predicate<Order> member = o -> gateway.isMember(o.userId);
~~~

Code ngắn không làm side effects biến mất. Với đánh giá một batch, cần cân nhắc **snapshot, batching, retry và thời điểm hiệu lực**, sau đó xây predicate thuần túy trên dữ liệu đã được lấy.

### 17.18. Dùng Boolean object như primitive không-null

Java Boolean có thể null và **auto-unboxing** có thể ném NPE. Nếu null mang nghĩa **UNKNOWN**, hãy mô hình hóa thành trạng thái riêng; không tự chuyển null thành false rồi phủ định để thành true.

### 17.19. Phân phối các biểu thức mà không xét số lần gọi

Biến đổi **p AND (q OR r)** thành **(p AND q) OR (p AND r)** là đúng về bảng chân trị, nhưng p có thể bị gọi hai lần trên đường xử lý mới. Với callback có state hoặc tốn I/O, khác biệt có thể đáng kể. Làm predicate thuần túy và benchmark nếu muốn biến đổi.

### 17.20. Để người dùng cấu hình JavaScript code cho predicate

Nếu cho phép chuỗi điều kiện từ client chạy qua eval hay reflection tùy ý, rủi ro bảo mật vượt xa bài toán Boolean. Một hệ thống policy cấu hình được nên dùng **schema rule data, parser/validator và tập phép toán được cho phép**, không thực thi mã không đáng tin.

## 18. Bài tập thực hành

Các bài tập bên dưới dùng những quy tắc rõ ràng, không đòi một framework ngoài JDK hoặc TypeScript. Mỗi đáp án nên nêu **phạm vi của NOT, nhóm ngoặc, lúc nào callback chạy và trường hợp dữ liệu không hợp lệ**. Nếu chuyển từ biểu thức trực tiếp sang Predicate/Function, hãy kiểm tra ngữ nghĩa không đổi.

### Bài 1 — Predicate là gì?

Định nghĩa predicate dưới dạng một hàm. Viết predicate TypeScript nhận số nguyên n và trả true khi n là số dương. Vì sao một predicate không tự mặc định pure?

### Bài 2 — Bảng chân trị

Tự lập bảng cho AND, OR và NOT với p/q nhận true/false. Trường hợp **p=true, q=false**, kết quả của p AND q và p OR q là gì?

### Bài 3 — Không nhầm OR với XOR

Đối với p=true và q=true, p OR q trả gì? Viết biểu thức XOR có thể dùng trong TypeScript khi cả hai là boolean.

### Bài 4 — Ưu tiên toán tử

Cho a=true, b=false, c=false. Tính **a || b && c** và **(a || b) && c**. Vì sao kết quả khác?

### Bài 5 — Phạm vi phủ định

So sánh **!(blocked || expired)** với **!blocked || expired**. Cho một cặp giá trị làm hai biểu thức trả kết quả khác nhau.

### Bài 6 — Java Predicate cơ bản

Viết hai Predicate<Integer> kiểm tra **n > 0** và **n chia hết cho 2**. Kết hợp bằng and, or và negate; tính kết quả trên n=4, n=-2 và n=3.

### Bài 7 — Phiên bản Java

Trong Java 8, muốn phủ định một Predicate có sẵn phải dùng phương thức nào? API tĩnh Predicate.not bắt đầu từ phiên bản Java nào?

### Bài 8 — Short-circuit AND

Một Predicate p luôn trả false; q tăng counter mỗi khi được gọi. Sau khi chạy p.and(q).test(5), counter tăng bao nhiêu? Vì sao?

### Bài 9 — Short-circuit OR

Một Predicate p luôn trả true; q ném exception khi được gọi. p.or(q).test(5) sẽ trả gì? Có gọi q không?

### Bài 10 — Null guard

Cho Predicate<String> exists kiểm tra s != null và hasPrefix kiểm tra s.startsWith("VIP-"). Hãy chọn thứ tự and an toàn với null và giải thích vì sao đảo thứ tự không tương đương về lỗi.

### Bài 11 — Guard dạng OR

Viết Predicate<String> missingOrBlank xử lý cả null và chuỗi toàn dấu cách bằng isMissing.or(isBlank), bảo đảm không ném NPE.

### Bài 12 — Luật De Morgan thứ nhất

Viết hai Predicate<Integer> **notBoth** và **notBothExpanded** dùng p = số dương, q = số chẵn. Một cái dùng **p.and(q).negate()**, cái còn lại dùng phủ định từng điều kiện và OR. Vì sao chúng tương đương về truth table?

### Bài 13 — Luật De Morgan thứ hai

Đối với p/q như bài 12, viết **neither** dùng phủ định OR và một biểu thức chỉ dùng AND cùng các phủ định. Test với n = -2, -3, 2.

### Bài 14 — Luật phân phối và tác dụng phụ

Đối chiếu **p AND (q OR r)** với **(p AND q) OR (p AND r)**. Chúng có cùng kết quả Boolean không? Nếu p ghi log, hai cách có nhất thiết gọi p cùng số lần không?

### Bài 15 — Quy tắc nghiệp vụ đúng ngoặc

Một đơn đủ điều kiện khi **không bị chặn AND tổng tiền >= 500 AND (giao trong nước OR thành viên)**. Viết một expression TypeScript và một chuỗi Java Predicate tương đương.

### Bài 16 — Phát hiện lỗi mở rộng quyền

Một developer viết **verified && member || amount >= 1000** cho yêu cầu **verified && (member || amount >= 1000)**. Chọn một test input phân biệt hai biểu thức và giải thích rủi ro.

### Bài 17 — allOf/anyOf rỗng

Khi không có predicate nào, allOf, anyOf và noneOf trả gì theo quy ước toán học? Vì sao **allOf([]) = true** có thể nguy hiểm nếu dùng nguyên xi cho policy authorization?

### Bài 18 — Xây bộ kết hợp nhiều điều kiện

Viết TypeScript **allOf<T>(...rules)** dùng Array.every và **anyOf<T>(...rules)** dùng Array.some. Cả hai phải giữ short-circuit và không cần sửa mảng input.

### Bài 19 — Phân biệt cấp điều kiện

Phân biệt **allOf([p,q])(order)** và **orders.stream().allMatch(p)**. Chúng kết hợp Boolean trên đối tượng nào? Nếu orders rỗng, allMatch trả gì?

### Bài 20 — Missing/UNKNOWN

Một dịch vụ kiểm tra quyền trả ba trạng thái **ALLOW, DENY, UNKNOWN**. Vì sao không được ép UNKNOWN thành DENY rồi dùng NOT để suy ra ALLOW? Hãy đề xuất một kiểu Result phù hợp.

### Bài 21 — Null và SQL

Trong SQL, nếu blocked là NULL, biểu thức **NOT (blocked = TRUE)** cho giá trị logic gì? Điều đó khác thế nào với Java khi dùng Boolean.TRUE.equals(blocked) rồi phủ định?

### Bài 22 — Predicate có exception

Một Predicate<String> gọi Integer.parseInt(s) rồi kiểm tra n > 10. Nếu s = "abc", Predicate.and có biến exception thành false không? Bạn nên đặt validation ở đâu?

### Bài 23 — Async AND

Viết async combinator nhận hai hàm trả Promise<boolean>. Nó phải chờ kết quả hàm thứ nhất và **không gọi hàm thứ hai nếu kết quả thứ nhất false**. Vì sao không dùng trực tiếp promiseA && promiseB?

### Bài 24 — Parallel evaluation

Khi dùng Promise.all để chạy đồng thời hai kiểm tra, điều gì khác với AND short-circuit tuần tự nếu kết quả kiểm tra đầu là false? Khi nào hai cách có thể được lựa chọn hợp lý?

### Bài 25 — Kiểm thử tổng quát

Đề xuất ít nhất **sáu thuộc tính** để property-based test cho các combinator and, or, not, allOf và anyOf với predicate thuần túy. Những thuộc tính nào không thể áp dụng tùy tiện khi callback có side effect?

### Bài 26 — Thiết kế quy tắc từ policy-as-data

Một ứng dụng lấy policy từ database:

~~~json
{
  "minimumMinor": 500,
  "allowDomestic": true,
  "allowMembers": true,
  "denyBlocked": true,
  "version": "v3"
}
~~~

Hãy mô tả cách tạo các predicate cần thiết từ **snapshot đã validate**, dùng AND/OR/NOT có ngoặc, tránh đọc lại config trên từng Order và bảo đảm không tự chấp nhận nếu policy hoặc dữ liệu xác minh thiếu.

## 19. Gợi ý đáp án và tiêu chí đối chiếu

### Bài 1 — Định nghĩa

Predicate là hàm có kiểu khái quát **T → boolean**, dùng để kiểm tra một điều kiện trên T. Ví dụ:

~~~typescript
const positive = (n: number): boolean => n > 0;
~~~

Nó có thể thuần túy nếu chỉ dùng n; nhưng một predicate khác có thể đọc Date.now, database hoặc sửa counter. **Kiểu trả Boolean không chứng minh purity**.

### Bài 2 — Bảng chân trị

| p | q | p AND q | p OR q | NOT p |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

Với p=true, q=false: **AND=false**, **OR=true**.

### Bài 3 — OR và XOR

Nếu p và q đều true, **p OR q = true**. XOR trả true chỉ khi đúng **chính xác một** vế:

~~~typescript
function xor(p: boolean, q: boolean): boolean {
  return p !== q;
}
~~~

Không thay OR bằng XOR nếu nghiệp vụ cho phép cả hai điều kiện cùng đúng.

### Bài 4 — Ưu tiên

**a || b && c = true**, vì thực hiện b&&c trước rồi OR với a. **(a || b) && c = false**, vì nhóm OR ra true rồi AND với c=false. Với quy tắc quan trọng, dùng dấu ngoặc để biểu đạt ngữ nghĩa thay vì dựa vào trí nhớ về precedence.

### Bài 5 — Phủ định đúng phạm vi

Chọn blocked=false, expired=true:

~~~typescript
const blocked = false;
const expired = true;

console.log(!(blocked || expired)); // false
console.log(!blocked || expired);   // true
~~~

Biểu thức đầu nghĩa là **không bị chặn và không hết hạn**. Biểu thức sau có thể chấp nhận một thứ đã hết hạn.

### Bài 6 — Java AND/OR/NOT

~~~java
Predicate<Integer> positive = n -> n > 0;
Predicate<Integer> even = n -> n % 2 == 0;

Predicate<Integer> both = positive.and(even);
Predicate<Integer> either = positive.or(even);
Predicate<Integer> notPositive = positive.negate();
~~~

| n | both | either | notPositive |
| ---: | --- | --- | --- |
| 4 | true | true | false |
| -2 | false | true | true |
| 3 | false | true | false |

Đây là các kết quả Boolean; nếu nhận Integer null cần chính sách/guard riêng.

### Bài 7 — Phiên bản Java

Trong **Java 8**, dùng **p.negate()**. **Predicate.not(p)** là phương thức tiện ích tĩnh được thêm từ **Java 11**. Cần kiểm tra JDK target trước khi dùng ví dụ từ tài liệu phiên bản mới hơn.

### Bài 8 — Short-circuit AND

Counter **không tăng** vì p trả false và Predicate.and không gọi q. Đây là short-circuit. Một predicate q với side effect có thể không chạy ở nhiều trường hợp, nên không được kỳ vọng q sẽ dùng để ghi audit bắt buộc.

### Bài 9 — Short-circuit OR

**p.or(q).test(5) trả true** và không gọi q vì p đã true. Do q không chạy, exception từ q không xuất hiện. Nếu đảo thứ tự q.or(p), exception có thể xảy ra; việc đổi thứ tự không nhất thiết bảo toàn hành vi với callback không thuần túy/partial.

### Bài 10 — Null guard

~~~java
Predicate<String> exists = s -> s != null;
Predicate<String> hasPrefix = s -> s.startsWith("VIP-");
Predicate<String> safe = exists.and(hasPrefix);

System.out.println(safe.test(null)); // false
~~~

Nếu đảo thứ tự, hasPrefix chạy trước, dereference null và ném NullPointerException. **Guard trước, phép cần guard sau**.

### Bài 11 — OR với missing/blank

~~~java
Predicate<String> missing = s -> s == null;
Predicate<String> blank = s -> s.trim().isEmpty();
Predicate<String> missingOrBlank = missing.or(blank);

System.out.println(missingOrBlank.test(null)); // true
System.out.println(missingOrBlank.test(" "));  // true
~~~

Missing trả true trên null nên blank không chạy. Đảo thứ tự có thể ném lỗi trên null.

### Bài 12 — De Morgan của NOT AND

~~~java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> notBoth =
    p.and(q).negate();
Predicate<Integer> expanded =
    p.negate().or(q.negate());
~~~

Theo luật **NOT(p AND q) = (NOT p) OR (NOT q)**, hai predicate có cùng truth table với đầu vào hợp lệ. Dùng nhiều ca thử, gồm p/q chỉ một cái đúng, để kiểm tra.

### Bài 13 — De Morgan của NOT OR

~~~java
Predicate<Integer> p = n -> n > 0;
Predicate<Integer> q = n -> n % 2 == 0;

Predicate<Integer> neither =
    p.or(q).negate();
Predicate<Integer> expanded =
    p.negate().and(q.negate());
~~~

Kết quả: n=-2 ⇒ false (chẵn); n=-3 ⇒ true (không dương, không chẵn); n=2 ⇒ false (dương và chẵn). Phép **NOT(p OR q)** tương đương **NOT p AND NOT q** về kết quả Boolean.

### Bài 14 — Phân phối

Hai biểu thức **p AND (q OR r)** và **(p AND q) OR (p AND r)** tương đương trên mọi cặp giá trị Boolean thuần túy, nhưng không nhất thiết cùng **số lần gọi p**. Chẳng hạn khi p=true, q=false, ở biểu thức thứ hai p có thể được gọi ở cả hai nhánh, còn biểu thức đầu gọi p một lần. Nếu p ghi log, logic refactor có thể đổi số dòng log; nếu p gọi HTTP, tăng chi phí hoặc tạo lỗi khác. Ưu tiên pure predicates trước khi thực hiện biến đổi đại số.

### Bài 15 — Quy tắc đơn hàng

TypeScript:

~~~typescript
type Order = Readonly<{
  blocked: boolean;
  amountMinor: number;
  domestic: boolean;
  member: boolean;
}>;

function eligible(o: Order): boolean {
  return !o.blocked &&
    o.amountMinor >= 500 &&
    (o.domestic || o.member);
}
~~~

Java với một Order class có các field tương ứng:

~~~java
Predicate<Order> blocked = o -> o.blocked;
Predicate<Order> enough = o -> o.amountMinor >= 500L;
Predicate<Order> domestic = o -> o.domestic;
Predicate<Order> member = o -> o.member;

Predicate<Order> eligible = blocked.negate()
    .and(enough)
    .and(domestic.or(member));
~~~

Điểm cốt lõi là **OR được nhóm bên trong AND** và **NOT chỉ áp dụng lên blocked**.

### Bài 16 — Lỗi ngoặc mở rộng quyền

Chọn **verified=false, member=false, amount=2000**. Quy tắc đúng trả false vì chưa xác minh; quy tắc sai **verified && member || amount >= 1000** trả true. Đây là một ca kiểm thử phát hiện việc nhánh amount bị đặt **ngoài điều kiện xác minh bắt buộc**.

### Bài 17 — Quy ước danh sách rỗng

- **allOf([]) → true**: AND có phần tử đơn vị true.
- **anyOf([]) → false**: OR có phần tử đơn vị false.
- **noneOf([]) → true**: phủ định anyOf([]).

Đây là kết quả toán học. Với policy authorization, danh sách rỗng do **lỗi tải config** không nên tự tạo quyền; shell cần xác minh policy bắt buộc tồn tại/đúng version hoặc từ chối đánh giá theo chính sách an toàn.

### Bài 18 — allOf/anyOf bằng TypeScript

~~~typescript
type Predicate<T> = (value: T) => boolean;

function allOf<T>(
  ...rules: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...rules];
  return value => snapshot.every(rule => rule(value));
}

function anyOf<T>(
  ...rules: ReadonlyArray<Predicate<T>>
): Predicate<T> {
  const snapshot = [...rules];
  return value => snapshot.some(rule => rule(value));
}
~~~

every/some dùng short-circuit, còn snapshot giữ danh sách callback không bị thay đổi từ phía caller sau khi hàm được tạo. Tuy nhiên, callback vẫn có thể giữ **state bên ngoài**; cần snapshot dữ liệu policy nếu muốn phép tính xác định.

### Bài 19 — Hai cấp kết hợp

**allOf([p,q])(order)** kiểm tra **p AND q** trên **một order**. **orders.stream().allMatch(p)** kiểm tra **p(order1) AND p(order2) AND ...** trên các order của Stream. Khi orders rỗng, allMatch trả **true** vì không có phần tử nào vi phạm điều kiện — *vacuous truth*. Nếu phải có ít nhất một order, kiểm tra danh sách không rỗng riêng.

### Bài 20 — UNKNOWN

UNKNOWN không phải “đã xác minh bị từ chối”; nó có thể nghĩa **service không trả kết quả**. Nếu ép UNKNOWN thành DENY rồi phủ định, có thể tạo ALLOW không có bằng chứng. Một kiểu phù hợp:

~~~typescript
type AccessCheck =
  | Readonly<{ kind: "ALLOW" }>
  | Readonly<{ kind: "DENY"; reason: string }>
  | Readonly<{ kind: "UNKNOWN"; cause: string }>;
~~~

Quy tắc cấp quyền phải xử lý riêng nhánh UNKNOWN, thường **không cấp quyền tự động** và có thể yêu cầu retry/manual review, tùy hệ thống.

### Bài 21 — SQL NULL

Nếu blocked là NULL, **blocked = TRUE** nhận UNKNOWN trong SQL logic ba giá trị, và **NOT UNKNOWN** vẫn UNKNOWN. Trong WHERE, hàng ấy không vượt qua điều kiện. Với Java:

~~~java
Boolean blocked = null;
boolean blockedIsTrue =
    Boolean.TRUE.equals(blocked); // false
boolean notBlocked = !blockedIsTrue; // true
~~~

Hai chương trình **khác ý nghĩa**: Java gộp null vào false ở bước blockedIsTrue, rồi negate. Nếu yêu cầu xử lý UNKNOWN rõ ràng, phải mô hình hóa/trả lỗi phù hợp thay vì coi hai phép phủ định này tương đương.

### Bài 22 — Exception trong predicate

**Predicate.and không biến NumberFormatException thành false**. Với "abc", Integer.parseInt ném exception; phép kết hợp dừng tại đó. Nếu chuỗi từ người dùng, hãy kiểm tra format hoặc viết một parser **Result/Optional** ở boundary; sau khi có một số nguyên hợp lệ, pure predicate chỉ cần so sánh với ngưỡng. Lỗi không phải là một trường hợp Boolean false tùy ý.

### Bài 23 — AND async có thứ tự

~~~typescript
type AsyncPredicate<T> =
  (value: T) => Promise<boolean>;

function andAsync<T>(
  first: AsyncPredicate<T>,
  second: AsyncPredicate<T>
): AsyncPredicate<T> {
  return async value => {
    if (!(await first(value))) {
      return false;
    }
    return await second(value);
  };
}
~~~

Một Promise là object truthy; do đó **promiseA && promiseB** không đợi Boolean bên trong các Promise và có thể trả Promise thứ hai trực tiếp. **await** là bắt buộc để dựa trên kết quả đã hoàn tất, còn network vẫn là hiệu ứng cần quản lý lỗi.

### Bài 24 — Parallel so với tuần tự

Nếu dùng Promise.all, hai kiểm tra có thể **được khởi chạy ngay** trước khi biết kết quả kiểm tra đầu tiên; khi first=false, second có thể vẫn tiêu thụ network hoặc có side effect. AND async tuần tự tránh gọi second trong tình huống đó. Chạy đồng thời có thể giảm latency nếu hai tác vụ **độc lập, an toàn và thực sự cần cả hai kết quả**, nhưng cần max concurrency/timeout/cancellation và không ngầm coi nó giống short-circuit.

### Bài 25 — Thuộc tính kiểm thử

Với predicate **total, thuần túy, xác định**:

1. not(not(p))(x) = p(x).
2. and(p,true)(x) = p(x).
3. or(p,false)(x) = p(x).
4. not(and(p,q))(x) = or(not(p),not(q))(x).
5. not(or(p,q))(x) = and(not(p),not(q))(x).
6. and(p,q)(x) = and(q,p)(x) về kết quả Boolean.
7. and(and(p,q),r)(x) = and(p,and(q,r))(x).
8. allOf([])(x) = true; anyOf([])(x) = false.
9. allOf([p,q])(x) = and(p,q)(x).
10. anyOf([p,q])(x) = or(p,q)(x).

Không được áp dụng mù quáng tính giao hoán, phân phối hoặc biến đổi rút gọn khi predicate có side effect/exception, vì **thứ tự, số lần gọi và dấu vết lỗi** có thể khác.

### Bài 26 — Policy-as-data

Tầng shell nên:

1. **Đọc policy v3** theo tenant/phạm vi đã xác thực, validate các cờ và minimumMinor không âm.
2. **Lấy Order snapshot** với blocked/member từ nguồn tin cậy, kiểm tra dữ liệu hợp lệ.
3. Giữ một bản policy snapshot bất biến trong phạm vi quyết định; không query config sau mỗi item.
4. Dựng các điều kiện có tên: **notBlocked, enough, domestic, member**.
5. Kết hợp **notBlocked AND enough AND (domestic OR member)** nếu các cờ v3 được định nghĩa là cho phép cả hai lựa chọn; nếu một cờ false, phải **loại nhánh không được cho phép**, không mặc định false cờ thành bypass các điều kiện bắt buộc.
6. Nếu policy hoặc fact bắt buộc là UNKNOWN/thiếu, **trả lỗi hoặc từ chối theo policy**, không dùng allOf([])=true để mở quyền.

Một phiên bản dữ liệu tường minh:

~~~typescript
type Policy = Readonly<{
  minimumMinor: number;
  allowDomestic: boolean;
  allowMembers: boolean;
  denyBlocked: boolean;
  version: string;
}>;

type Order = Readonly<{
  subtotalMinor: number;
  domestic: boolean;
  member: boolean;
  blocked: boolean;
}>;

function evaluate(
  order: Order,
  policy: Policy
): boolean {
  // Chỉ gọi khi policy đã được validate và có nguồn tin.
  const amountEnough =
    order.subtotalMinor >= policy.minimumMinor;
  const oneAllowedPath =
    (policy.allowDomestic && order.domestic) ||
    (policy.allowMembers && order.member);

  // Giá trị denyBlocked chỉ có thể được bỏ qua khi
  // chính sách được xác thực thực sự cho phép điều đó.
  const passesBlockRule =
    !policy.denyBlocked || !order.blocked;

  return passesBlockRule &&
    amountEnough && oneAllowedPath;
}
~~~

Đây là **phác thảo tính toán theo policy đã chốt**, không phải authorization engine hoàn chỉnh. Nếu hệ thống **bắt buộc** không cho blocked tham gia trong mọi hoàn cảnh, không nên đưa denyBlocked thành cờ có thể tắt; luôn yêu cầu **!order.blocked** ở ranh giới đúng. Cần đánh giá **nguồn, hiệu lực và quyền thay đổi policy** trước khi sử dụng bất kỳ cờ mở/tắt nào.

## 20. Tổng kết và checklist áp dụng

### 20.1. Sơ đồ tư duy kết hợp điều kiện

~~~mermaid
flowchart TD
    A["Quy tắc nghiệp vụ có nhiều điều kiện"] --> B["Tách predicate có tên"]
    B --> C{"Quan hệ giữa điều kiện?"}
    C -->|"Bắt buộc cùng đúng"| D["AND"]
    C -->|"Chỉ cần một đúng"| E["OR"]
    C -->|"Phủ định một nhóm"| F["NOT + dấu ngoặc"]
    D --> G["Predicate hợp thành"]
    E --> G
    F --> G
    G --> H["Kiểm tra short-circuit và thứ tự"]
    H --> I["Kiểm tra null/UNKNOWN/exception"]
    I --> J["Truth table + test biên"]
    J --> K["Dùng trong pure core trên snapshot tin cậy"]
    K --> L["Shell xử lý I/O, quyền và audit"]
~~~

### 20.2. Bảng ghi nhớ ba phép kết hợp

| Phép kết hợp | Java 8 | TypeScript | Kết quả và cách gọi |
| --- | --- | --- | --- |
| AND | p.and(q) | x => p(x) && q(x) | Cần cả hai đúng; bỏ q khi p false |
| OR | p.or(q) | x => p(x) || q(x) | Cần ít nhất một đúng; bỏ q khi p true |
| NOT | p.negate() | x => !p(x) | Phủ định kết quả của p |
| AND nhiều rule | allOf(list) | rules.every(...) | Rỗng: true |
| OR nhiều rule | anyOf(list) | rules.some(...) | Rỗng: false |
| Không rule nào đúng | anyOf(list).negate() | !rules.some(...) | Rỗng: true |

**Cú pháp Java 11+:** Predicate.not(p) là một tiện ích bổ sung; trên Java 8, chọn **p.negate()**. Với TypeScript, Boolean expression có thể viết trực tiếp; combinator chỉ cần khi giúp **tái sử dụng hoặc hợp thành hành vi**.

### 20.3. Checklist trước khi chấp nhận một rule

1. **Đặc tả rõ:** phần nào bắt buộc AND, phần nào là lựa chọn OR, phạm vi của NOT ở đâu?
2. **Đặt tên nhóm:** biểu thức dài đã được tách thành predicate có ý nghĩa nghiệp vụ chưa?
3. **Đúng kiểu:** predicate nhận đúng dữ liệu và trả Boolean; Java target JDK có hỗ trợ API dùng không?
4. **Thứ tự an toàn:** guard null/validation chạy trước predicate cần điều kiện bảo vệ chưa?
5. **Short-circuit dự kiến:** callback nào có thể không chạy? Có tác dụng phụ bị bỏ sót không?
6. **Dữ liệu hoàn chỉnh:** null/UNKNOWN/lỗi network có bị ép nhầm thành false rồi phủ định thành true không?
7. **Danh sách rỗng:** identity của allOf/anyOf có phù hợp chính sách hay phải báo thiếu rule?
8. **Snapshot tin cậy:** nguồn member, blocked, role, policyVersion được xác thực và chốt ở ranh giới thích hợp chưa?
9. **Phân biệt lỗi:** false có nghĩa “điều kiện không thỏa”, không được dùng để che exception/timeout.
10. **Kiểm thử:** có đủ truth table, trường hợp biên, phủ định đúng phạm vi và policy group chưa?
11. **Đồng thời:** có callback capture mutable state, dùng chung resource hoặc chạy parallel không?
12. **Hiệu năng:** có tránh truy vấn database lặp hoặc xây chain quá sâu mà không đo không?
13. **Bảo mật:** kết quả pure predicate có được thực thi đúng ở server với authentication/authorization không?
14. **Tính dễ hiểu:** có cần HOF/combinator hay một biểu thức Boolean có tên đã đủ rõ?

### 20.4. Năm điểm cốt lõi

**Thứ nhất:** Predicate biến một điều kiện thành **function value**; nhờ đó ta truyền và kết hợp các điều kiện như những thành phần nhỏ.

**Thứ hai:** AND, OR, NOT có các luật Boolean chính xác. **Dấu ngoặc và phạm vi phủ định** phải phản ánh đặc tả, không dựa vào cảm giác.

**Thứ ba:** Java Predicate.and/or thực hiện **short-circuit**; việc hoán đổi hoặc biến đổi biểu thức có thể thay đổi thứ tự, số lần gọi và lỗi nếu predicate có side effects.

**Thứ tư:** **Boolean false, UNKNOWN và exception** là những tình huống khác nhau. Một hệ thống cần quyền hoặc dữ liệu từ bên ngoài phải validate và mô hình hóa trạng thái chưa biết thay vì phủ định tùy tiện.

**Thứ năm:** Kết hợp predicate phát huy lợi thế lớn nhất khi phần core chỉ tính **quyết định thuần túy trên dữ liệu đã chốt**, còn shell quản lý **I/O, chính sách mới nhất, quyền, transaction và quan sát hệ thống**.

### 20.5. Kết luận

**Kết hợp các điều kiện bằng and, or và not** không chỉ là một phép viết ngắn cho biểu thức Boolean. Khi mỗi điều kiện được biểu diễn thành một predicate có tên và có kiểu, ta có thể **hợp thành các quy tắc miền**, tái sử dụng, kiểm thử và giải thích được vì sao một đầu vào được chấp nhận hoặc từ chối. Các luật De Morgan, phần tử đơn vị, tính kết hợp và bảng chân trị giúp đưa lập luận toán học vào kiểm tra phần mềm.

Để làm đúng trong một ứng dụng thật, hãy giữ **short-circuit, thứ tự guard, phạm vi NOT, ranh giới null/UNKNOWN và độ tin cậy của dữ liệu**. Không dùng phép phủ định để biến lỗi thành quyền, không giấu thao tác mạng hoặc thanh toán vào callback, và không nhầm các phép toán trên một phần tử với các phép lượng hóa trên cả tập dữ liệu. Khi làm rõ những giới hạn này, predicate composition trở thành một công cụ thực tế của **FUNCTIONAL_PROGRAMMING**: tổ chức các quyết định phức tạp từ những hàm nhỏ, xác định và dễ suy luận.
