# Ví dụ từ số, chuỗi, danh sách và phép kết hợp điều kiện

Trong **Functional Programming (lập trình hàm)**, nhiều thao tác tưởng chừng khác nhau lại chia sẻ cùng một cấu trúc: **kết hợp hai giá trị thành một giá trị cùng loại**. Cộng hai số, nối hai chuỗi, ghép hai danh sách và kết hợp hai điều kiện kiểm tra đều là những ví dụ quen thuộc. Khi phép kết hợp tuân theo những **luật đại số**, ta có thể suy luận về chương trình bằng các phương trình thay vì phải mô phỏng từng bước thực thi.

Bài thuộc chương **Đại số và quy luật** của module `FUNCTIONAL_PROGRAMMING`. Ta sẽ dùng các phép toán cụ thể để hiểu **tính kết hợp** (*associativity*), **phần tử đơn vị** (*identity*), **giao hoán** (*commutativity*) và **lũy đẳng** (*idempotence*), từ đó vận dụng vào `fold`, hàm bậc cao và kết hợp quy tắc nghiệp vụ. Phần cuối bàn về những giới hạn thực tế: sai số số dấu phẩy động, thứ tự dữ liệu, thực thi ngắn mạch, dữ liệu bất biến, tác dụng phụ và chi phí bộ nhớ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết và giải thích các luật kết hợp, phần tử đơn vị, giao hoán và lũy đẳng.
2. Xác định phép cộng, phép nhân, nối chuỗi, nối danh sách và các phép Boolean thỏa những luật nào trong miền dữ liệu cụ thể.
3. Nhận biết **Semigroup** (nửa nhóm) và **Monoid** (vị nhóm) qua các ví dụ gần gũi, đồng thời phân biệt chúng với Functor và Monad.
4. Thiết kế một hàm `fold` dùng chung cho các phép kết hợp và phân tích điều kiện để gộp các phần dữ liệu.
5. Kết hợp các predicate bằng `AND`, `OR`, phủ định và các luật De Morgan mà vẫn hiểu tác động của đánh giá ngắn mạch.
6. Nhận ra các trường hợp phương trình toán học không còn đúng nguyên vẹn ở runtime vì kiểu dữ liệu, sai số, mutation hoặc I/O.

## 2. Các luật cốt lõi của phép kết hợp

Xét một tập giá trị \(A\) và phép toán nhị phân:

\[
\oplus : A \times A \rightarrow A.
\]

Ký hiệu \(a\oplus b\) là kết quả kết hợp hai giá trị thuộc \(A\). Tính chất **đóng** có nghĩa kết quả vẫn thuộc \(A\), nên có thể tiếp tục kết hợp nó với các giá trị khác cùng loại.

Các luật thường gặp:

| Luật | Phương trình | Câu hỏi thực tế |
|---|---|---|
| Kết hợp (*associative*) | \((a\oplus b)\oplus c=a\oplus(b\oplus c)\) | Đổi **cách đặt ngoặc** có đổi kết quả không? |
| Đơn vị hai phía (*identity*) | \(e\oplus a=a=a\oplus e\) | Có giá trị nào ghép vào mà không làm thay đổi \(a\) không? |
| Giao hoán (*commutative*) | \(a\oplus b=b\oplus a\) | Đổi **thứ tự** hai giá trị có đổi kết quả không? |
| Lũy đẳng (*idempotent*) | \(a\oplus a=a\) | Kết hợp giá trị với chính nó có giữ nguyên kết quả không? |

**Không nhầm kết hợp với giao hoán:** luật kết hợp chỉ cho phép thay ngoặc mà **giữ nguyên thứ tự phần tử**. Ví dụ \(a+b+c\) có thể được nhóm thành \((a+b)+c\) hoặc \(a+(b+c)\), còn đổi chỗ \(a\) và \(b\) dựa vào luật **giao hoán**, là một yêu cầu khác.

### Semigroup và Monoid là gì?

- **Semigroup** là một tập \(A\) với phép toán nhị phân **đóng và kết hợp**.
- **Monoid** là semigroup có thêm **phần tử đơn vị hai phía** \(e\).
- Giao hoán và lũy đẳng **không bắt buộc** đối với một monoid.

Ví dụ, chuỗi với phép nối và chuỗi rỗng là monoid, dù nối chuỗi không giao hoán. Danh sách với phép nối và danh sách rỗng cũng vậy. Trong thiết kế API, hiểu luật đại số giúp ta biết khi nào có thể gom nhóm, thêm dữ liệu, khởi tạo fold hoặc chia batch một cách an toàn theo **giá trị**.

### Sơ đồ biến đổi hợp lệ

~~~text
          (a ⊕ b) ⊕ c     ==     a ⊕ (b ⊕ c)
           /      \                  /     \
        a ⊕ b      c                a      b ⊕ c

               ĐỔI NHÓM, KHÔNG ĐỔI THỨ TỰ
~~~

Những phương trình trên giả định \(\oplus\) là phép toán theo **giá trị** và các điều kiện của luật được thỏa. Khi chương trình có tác dụng phụ, «bằng nhau» còn phụ thuộc ta có tính cả các hành động quan sát được hay không; phần cuối sẽ phân tích cụ thể.

## 3. Ví dụ từ số: cộng và nhân

Trên tập số nguyên \(\mathbb{Z}\), phép cộng có:

\[
(a+b)+c=a+(b+c),\quad a+0=0+a=a,\quad a+b=b+a.
\]

Phép nhân cũng kết hợp và giao hoán, nhưng phần tử đơn vị là \(1\):

\[
(ab)c=a(bc),\quad a\cdot1=1\cdot a=a.
\]

**Khác nhau ở phần tử đơn vị:** dùng `0` cho tổng; dùng `1` cho tích. Đây là lý do `reduce` tính tổng thường bắt đầu với `0` còn tính tích bắt đầu với `1`.

~~~ts
const numbers = [2, 3, 4];

const sum = numbers.reduce((acc, n) => acc + n, 0);    // 9
const product = numbers.reduce((acc, n) => acc * n, 1); // 24

const sumEmpty = ([] as number[]).reduce(
  (acc, n) => acc + n,
  0
); // 0

const productEmpty = ([] as number[]).reduce(
  (acc, n) => acc * n,
  1
); // 1
~~~

### Phép trừ và phép chia không kết hợp

Phép trừ **không kết hợp**:

\[
(10-4)-2=4,\qquad10-(4-2)=8.
\]

Phép chia cũng vậy:

\[
(24/6)/2=2,\qquad24/(6/2)=8.
\]

Vì vậy, không thể tùy tiện tính phép trừ hoặc phép chia bằng cách chia danh sách thành từng nhóm rồi kết hợp kết quả theo cùng phép toán.

Phép trừ trên số nguyên không có đơn vị hai phía: \(a-0=a\), nhưng \(0-a\neq a\) nói chung. Hơn nữa, nó đã không thỏa luật kết hợp nên không tạo semigroup trên \(\mathbb{Z}\) với phép trừ.

### Luật phân phối: một luật khác, không đồng nghĩa với kết hợp

Hai phép toán cộng và nhân liên hệ với nhau qua luật phân phối:

\[
a(b+c)=ab+ac.
\]

Luật này rất hữu ích để rút gọn hoặc biến đổi biểu thức, nhưng **khác** luật kết hợp của từng phép. Cần nêu rõ **miền giá trị** và **phép toán** khi áp dụng bất cứ quy luật nào.

## 4. Cẩn thận: số toán học khác với `number` của JavaScript

Về toán học, phép cộng số nguyên có tính kết hợp. Trong JavaScript/TypeScript, kiểu `number` chủ yếu sử dụng số dấu phẩy động IEEE 754. Sai số làm tròn khiến phép cộng **không kết hợp tuyệt đối**:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c;  // 1
const right = a + (b + c); // 0

console.log(left === right); // false
~~~

Vì `-1e16 + 1` làm tròn về `-1e16`, việc đổi ngoặc thay đổi kết quả. Ngay cả với những phần tử đều hữu hạn, gộp song song hoặc đổi thứ tự một phép tính tổng dấu phẩy động có thể cho kết quả hơi khác. Ngoài ra, `NaN`, vô cực và tràn/thiếu độ chính xác khiến các giả định của toán học số thực không thể chuyển thẳng sang runtime.

Nếu cần ví dụ bám sát **phép cộng số nguyên chính xác**, JavaScript có `bigint`:

~~~ts
const leftExact = (10n + 20n) + 30n;
const rightExact = 10n + (20n + 30n);
console.assert(leftExact === rightExact); // Cùng bằng 60n.
~~~

`bigint` biểu diễn số nguyên với độ chính xác tùy ý trong phạm vi tài nguyên môi trường chạy. Tuy vậy, phép nhân/chia vẫn cần xét miền và quy tắc ngữ nghĩa; ví dụ, phép chia `bigint` lấy thương nguyên và không được chia cho `0n`. Không nên khẳng định một luật trên toàn bộ kiểu dữ liệu nếu toán tử có thể phát sinh lỗi cho những đầu vào ấy.

**Bài học thiết kế:** Khi dựa vào luật kết hợp để tối ưu, hãy quyết định xem cần **bằng nhau chính xác** hay chỉ **gần đúng trong sai số cho phép**. Với tiền tệ, thường cần số nguyên theo đơn vị nhỏ nhất hoặc mô hình số thập phân chính xác phù hợp nghiệp vụ.

## 5. Ví dụ từ chuỗi: nối văn bản

Xét tập các chuỗi với phép nối \(\Vert\):

\[
("ab"\Vert"cd")\Vert"ef"
= "abcdef"
= "ab"\Vert("cd"\Vert"ef").
\]

Phần tử đơn vị là chuỗi rỗng \(\varepsilon=""\):

\[
\varepsilon\Vert s=s=s\Vert\varepsilon.
\]

Nhưng phép nối **không giao hoán**:

\[
"xin "\Vert"chào"="xin chào"\neq"chàoxin "="chào"\Vert"xin ".
\]

Vì thế, tập chuỗi cùng phép nối và chuỗi rỗng là **monoid không giao hoán**.

~~~ts
const words = ["Lập", " trình", " hàm"];
const sentence = words.reduce(
  (text, part) => text + part,
  ""
);
// "Lập trình hàm"

const byLeft = ("ab" + "cd") + "ef";
const byRight = "ab" + ("cd" + "ef");
console.assert(byLeft === byRight);
~~~

Hãy chú ý hai đặc điểm:

1. **Cách nhóm:** có thể ghép một đoạn văn từ nhiều phần rồi nối các đoạn mà vẫn giữ nội dung nếu **thứ tự không đổi**.
2. **Vị trí:** đoạn cuối không thể tùy tiện chuyển lên đầu; dữ liệu văn bản phụ thuộc thứ tự.

Khi nhiều phần tử và chuỗi dài, nối lặp lại có thể tạo ra nhiều chuỗi trung gian và tiêu tốn bộ nhớ. Trong JavaScript, `array.join("")` thường là lựa chọn dễ đọc, còn các runtime có thể tối ưu nối chuỗi theo cách riêng. Một luật đại số cho biết **biểu thức bằng nhau về nội dung**, chứ không mặc nhiên khẳng định chi phí tính toán giống nhau.

~~~ts
const parts = ["A", "B", "C"];
const text = parts.join(""); // "ABC", không tạo dấu phân cách.
~~~

Lưu ý: ghép chuỗi với `""` thỏa luật identity, nhưng ghép với `","` hoặc một separator khác **không** tự có luật đơn vị cho mọi thao tác nối có dấu phân cách; phải định nghĩa phép toán và giá trị đơn vị một cách nhất quán.

## 6. Ví dụ từ danh sách: phép nối và danh sách rỗng

Với các danh sách cùng kiểu phần tử, đặt \(\mathbin{+\!\!+}\) là phép nối:

\[
([1]\mathbin{+\!\!+}[2,3])\mathbin{+\!\!+}[4]
=[1,2,3,4]
=[1]\mathbin{+\!\!+}([2,3]\mathbin{+\!\!+}[4]).
\]

Danh sách rỗng là phần tử đơn vị:

\[
[]\mathbin{+\!\!+}xs=xs=xs\mathbin{+\!\!+}[].
\]

Phép nối danh sách không giao hoán:

\[
[1]\mathbin{+\!\!+}[2]=[1,2]\neq[2,1]=[2]\mathbin{+\!\!+}[1].
\]

Trong TypeScript, `concat` hoặc cú pháp spread có thể tạo danh sách mới:

~~~ts
const xs: readonly number[] = [1, 2];
const ys: readonly number[] = [3, 4];

const combined = [...xs, ...ys]; // [1, 2, 3, 4]
console.assert(xs.length === 2); // xs không bị sửa.
console.assert(ys.length === 2); // ys không bị sửa.
~~~

Trên **danh sách các giá trị**, nối danh sách là phép toán có tính kết hợp và đơn vị. Nhưng có hai cạm bẫy runtime:

- `[...xs, ...ys]` tạo **mảng mới**, nhưng không clone sâu các object bên trong. Nếu hai danh sách chia sẻ object mutable, thay đổi các object đó vẫn có thể làm «nội dung quan sát được» của cả hai thay đổi.
- `push` và `splice` sửa mảng tại chỗ. Nếu reducer dùng chung accumulator mutable giữa nhiều lần chạy, một phép toán dự định có nghĩa «nối danh sách» có thể gây tác dụng phụ và phá vỡ suy luận về các biểu thức thay thế.

Ví dụ kém an toàn:

~~~ts
const shared: string[] = [];

function collectBad(rows: readonly string[]): string[] {
  return rows.reduce((acc, row) => {
    acc.push(row);
    return acc;
  }, shared);
}

const first = collectBad(["A"]);
const second = collectBad(["B"]);
// first và second cùng tham chiếu đến shared = ["A", "B"].
~~~

Giải pháp dễ hiểu là tạo một accumulator mới trong phạm vi mỗi lần gọi, và không để tham chiếu mutable bị chia sẻ. Nếu yêu cầu bất biến từng bước, dùng phép nối trả mảng mới hoặc một **persistent data structure** phù hợp.

### Chi phí khi nối danh sách trong fold

~~~ts
const groups = [[1, 2], [3, 4], [5, 6]];
const flattened = groups.reduce<readonly number[]>(
  (acc, group) => [...acc, ...group],
  []
);
// [1, 2, 3, 4, 5, 6]
~~~

Đây là biểu thức theo giá trị rõ ràng nhưng sao chép toàn bộ phần đã tích lũy ở từng bước. Với \(n\) nhóm nhỏ, tổng số phần tử được sao chép có thể tăng \(O(n^2)\). Khi cần hiệu năng, có thể dùng `groups.flat()`, xây mảng riêng bằng mutation cục bộ, hoặc dùng cấu trúc persistent; **tối ưu chi phí** không yêu cầu bỏ đi hợp đồng sở hữu dữ liệu và tính dễ suy luận ở ranh giới hàm.

## 7. Điều kiện Boolean: kết hợp bằng AND, OR, XOR

Giả sử ta có các điều kiện kiểu Boolean. Chúng là những giá trị `true` hoặc `false`, và ta có thể kết hợp theo nhiều cách.

| Phép toán | Dạng toán học | Phần tử đơn vị | Tính kết hợp | Giao hoán | Lũy đẳng |
|---|---|---|---|---|---|
| AND | \(a\land b\) | `true` | Có | Có | Có |
| OR | \(a\lor b\) | `false` | Có | Có | Có |
| XOR | \(a\oplus b\) | `false` | Có | Có | Không |

Ví dụ:

- `true && x` có cùng **giá trị Boolean** với `x`, nên `true` là đơn vị của AND.
- `false || x` có cùng **giá trị Boolean** với `x`, nên `false` là đơn vị của OR.
- `false XOR x = x`; nhưng `x XOR x = false`, vì vậy XOR không lũy đẳng.
- Cả AND và OR đều lũy đẳng: `x && x` và `x || x` có cùng **giá trị Boolean** với `x`.

### Bảng chân trị

| \(a\) | \(b\) | \(a\land b\) | \(a\lor b\) | \(a\oplus b\) |
|---|---|---|---|---|
| false | false | false | false | false |
| false | true | false | true | true |
| true | false | false | true | true |
| true | true | true | true | false |

Ta có thể gộp hàng loạt điều kiện bằng `every`/`some` hoặc `reduce`:

~~~ts
const checks = [true, true, false];

const allPass = checks.reduce(
  (acc, passed) => acc && passed,
  true
); // false

const anyPass = checks.reduce(
  (acc, passed) => acc || passed,
  false
); // true

console.assert([].every(() => false) === true);
console.assert([].some(() => true) === false);
~~~

Kết quả trên tập rỗng không tùy ý: AND không có điều kiện nào để bác bỏ nên trả **đơn vị `true`**; OR không có điều kiện nào để xác nhận nên trả **đơn vị `false`**. Hai giá trị này chính là cơ sở toán học cho `every([])` và `some([])` trong JavaScript.

Một khác biệt thực thi cần nhớ: `reduce` vẫn gọi callback cho từng phần tử được duyệt, ngay cả khi accumulator Boolean đã là `false` đối với AND hoặc `true` đối với OR. Ngược lại, `every` và `some` có thể **ngừng duyệt sớm** khi kết quả đã được quyết định. Cùng kết quả Boolean không có nghĩa cùng số lần gọi callback.

### Phép phủ định, De Morgan và phân phối

Hai luật De Morgan:

\[
\neg(a\land b)=(\neg a)\lor(\neg b),\qquad
\neg(a\lor b)=(\neg a)\land(\neg b).
\]

Ví dụ:

~~~ts
const isAdult = true;
const hasConsent = false;

const notEligible = !(isAdult && hasConsent);
const equivalent = !isAdult || !hasConsent;
console.assert(notEligible === equivalent);
~~~

Các luật phân phối của Boolean:

\[
a\land(b\lor c)=(a\land b)\lor(a\land c),
\]
\[
a\lor(b\land c)=(a\lor b)\land(a\lor c).
\]

Chúng giúp đơn giản hóa các quy tắc điều kiện phức tạp khi **các toán hạng là giá trị Boolean thuần**.

## 8. Kết hợp hàm điều kiện (predicate) thành quy tắc nghiệp vụ

Thay vì gộp những kết quả Boolean đã có, ta có thể gộp **hàm kiểm tra**. Một *predicate* có chữ ký \(P:A\rightarrow\mathrm{Bool}\): nhận dữ liệu kiểu \(A\), trả kết quả đúng/sai.

Ví dụ với người dùng:

~~~ts
type User = {
  readonly age: number;
  readonly verified: boolean;
  readonly banned: boolean;
};

type Predicate<T> = (value: T) => boolean;

const isAdult: Predicate<User> = user => user.age >= 18;
const isVerified: Predicate<User> = user => user.verified;
const isAllowed: Predicate<User> = user => !user.banned;

function and<T>(
  left: Predicate<T>,
  right: Predicate<T>
): Predicate<T> {
  return value => left(value) && right(value);
}

function or<T>(
  left: Predicate<T>,
  right: Predicate<T>
): Predicate<T> {
  return value => left(value) || right(value);
}

const eligible = and(and(isAdult, isVerified), isAllowed);
const sample: User = { age: 22, verified: true, banned: false };
console.assert(eligible(sample) === true);
~~~

Ta đã **nâng phép AND** từ giá trị Boolean lên hàm điều kiện: ghép hai predicate thành một predicate mới. Chữ ký của `and` có thể diễn đạt:

\[
\operatorname{and}:(A\to\mathrm{Bool})\times
(A\to\mathrm{Bool})\to(A\to\mathrm{Bool}).
\]

Phần tử đơn vị là hàm luôn trả `true`:

~~~ts
const alwaysTrue = <T>(_value: T): boolean => true;
const alwaysFalse = <T>(_value: T): boolean => false;

const adultOrIdentity = and(alwaysTrue<User>, isAdult);
const verifiedOrFalse = or(alwaysFalse<User>, isVerified);
~~~

Nếu các predicate **thuần và toàn phần**, kết hợp bằng AND và OR kế thừa các luật tương ứng **theo kết quả cho mọi đầu vào**. Tức là với mọi người dùng `u`:

\[
\operatorname{and}(\operatorname{and}(p,q),r)(u)
=\operatorname{and}(p,\operatorname{and}(q,r))(u).
\]

Điều đó cho phép xây dựng các bộ lọc, quy tắc truy cập và điều kiện nghiệp vụ từ những hàm nhỏ có thể tái sử dụng.

### Xây quy tắc từ danh sách predicate

~~~ts
function allOf<T>(
  checks: readonly Predicate<T>[]
): Predicate<T> {
  return value => checks.every(check => check(value));
}

function anyOf<T>(
  checks: readonly Predicate<T>[]
): Predicate<T> {
  return value => checks.some(check => check(value));
}

const canPurchase = allOf<User>([
  isAdult,
  isVerified,
  isAllowed
]);

const canEnterDemo = anyOf<User>([
  isVerified,
  isAdult
]);
~~~

`allOf([])` luôn đúng và `anyOf([])` luôn sai, phù hợp với phần tử đơn vị của AND và OR. Nếu quy tắc kinh doanh muốn «không có luật nào» tương ứng với **từ chối**, cần nêu rõ ràng buộc danh sách luật phải không rỗng hoặc quy định mặc định khác thay vì tự suy ra từ `every`.

## 9. Ngắn mạch, đánh giá lười và tác dụng phụ của điều kiện

Trong JavaScript, `&&` và `||` đánh giá **ngắn mạch** (*short-circuit*):

- `a && b` không đánh giá `b` nếu `a` là `false`.
- `a || b` không đánh giá `b` nếu `a` là `true`.
- `every` dừng khi gặp phần tử không thỏa; `some` dừng khi gặp phần tử thỏa.

Điều này làm các hàm kết hợp predicate hoạt động hiệu quả: điều kiện rẻ hoặc thường loại bỏ phần tử có thể đặt trước điều kiện tốn kém. Nhưng đó cũng là lý do **đẳng thức về giá trị** không nhất thiết đồng nghĩa với **đẳng thức về tác dụng phụ**.

~~~ts
const trace: string[] = [];
const p = (_n: number) => {
  trace.push("p");
  return false;
};
const q = (_n: number) => {
  trace.push("q");
  return true;
};

const result = and(p, q)(123);
// result === false
// trace === ["p"]: q không chạy.
~~~

Trong Boolean thuần, \(p\land q=q\land p\). Nhưng khi `p` và `q` ghi log, hai cách gọi `and(p,q)` và `and(q,p)` có thể có **chuỗi log khác nhau**. Nói cách khác, kết quả cuối giống nhau nhưng **hành vi quan sát được** không còn tương đương. Một điều kiện có thể ném lỗi, đọc thời gian hoặc thay đổi trạng thái; hoán đổi điều kiện có thể làm thay đổi ngoại lệ hoặc dữ liệu được cập nhật.

### Đặc thù JavaScript: `&&` và `||` không luôn trả Boolean

~~~ts
const fallback = "" || "mặc định"; // "mặc định"
const raw = "xin chào" && 7;        // 7
~~~

Hai toán tử thường trả về **một trong các toán hạng theo cơ chế truthy/falsy**, không tự chuyển mọi đầu vào thành Boolean. Các luật ở mục 7 nói về tập \(\{\text{false},\text{true}\}\); khi dùng `null`, `undefined`, chuỗi rỗng, đối tượng hoặc số, phải tách rõ **ngữ nghĩa Boolean** và **cơ chế chọn toán hạng của JavaScript**.

**Quy tắc thiết kế:** Nếu cần chứng minh luật và tái sắp xếp điều kiện, hãy giữ predicate **thuần**, tránh thay đổi trạng thái bên ngoài, và quy định rõ miền đầu vào. Nếu cần ghi nhận mọi lỗi, không nên dùng `&&` để thay cho cơ chế **tích lũy lỗi**; xem mục sau.

## 10. AND ngắn mạch so với tích lũy mọi lỗi kiểm tra

Trong xác thực dữ liệu, đôi lúc ta chỉ cần biết mọi điều kiện có đúng không:

~~~ts
const isPositive = (n: number): boolean => n > 0;
const isSmall = (n: number): boolean => n < 100;

const valid = [isPositive, isSmall].every(check => check(10));
// true
~~~

Nhưng nếu muốn trả **mọi thông báo lỗi**, biểu thức Boolean ngắn mạch chưa đủ. Một lựa chọn là mỗi kiểm tra trả một danh sách lỗi; kết hợp bằng phép nối danh sách:

~~~ts
type Validation<T> = (value: T) => readonly string[];

const positive: Validation<number> = n =>
  n > 0 ? [] : ["Phải lớn hơn 0"];

const lessThan100: Validation<number> = n =>
  n < 100 ? [] : ["Phải nhỏ hơn 100"];

function collectErrors<T>(
  checks: readonly Validation<T>[],
  value: T
): string[] {
  return checks.reduce<string[]>(
    (errors, check) => errors.concat(check(value)),
    []
  );
}

const errors = collectErrors(
  [positive, lessThan100],
  150
);
// ["Phải nhỏ hơn 100"]
~~~

Ở đây, phép kết hợp **danh sách lỗi** tuân theo luật nối danh sách; tất cả kiểm tra đều có cơ hội chạy theo thứ tự. Việc tích lũy thông báo khác với chọn một nhánh thành công/thất bại có ngắn mạch theo dạng `Result` hoặc `Either`. Trong nhiều thư viện functional, đây là khác biệt giữa kiểu **validation tích lũy** và chuỗi phép tính **monadic** dừng ở lỗi đầu tiên.

Nếu các kiểm tra có tác dụng phụ (gửi mạng, ghi cơ sở dữ liệu), gọi tất cả chúng vẫn có chi phí và rủi ro. Muốn tính toán luật đại số sạch, nên dùng **kiểm tra thuần** để tạo dữ liệu lỗi; thực thi tác dụng phụ ở lớp khác nếu cần.

## 11. Một giao diện Monoid chung cho bốn nhóm ví dụ

Khi thấy nhiều phép kết hợp tuân cùng luật, ta có thể viết một API tổng quát:

~~~ts
type Monoid<A> = {
  readonly empty: A;
  readonly combine: (left: A, right: A) => A;
};

function foldMonoid<A>(
  items: readonly A[],
  monoid: Monoid<A>
): A {
  return items.reduce(monoid.combine, monoid.empty);
}
~~~

Kiểu `Monoid<A>` **mô tả hình dạng API**, chứ không chứng minh giá trị của `combine` thực sự kết hợp hoặc `empty` là phần tử đơn vị. Trách nhiệm kiểm chứng luật vẫn thuộc về người tạo instance.

~~~ts
const bigIntSum: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b
};

const stringJoin: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b
};

function listConcat<T>(): Monoid<readonly T[]> {
  return {
    empty: [],
    combine: (a, b) => [...a, ...b]
  };
}

const allTrue: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b
};

const anyTrue: Monoid<boolean> = {
  empty: false,
  combine: (a, b) => a || b
};

foldMonoid([2n, 3n, 5n], bigIntSum);    // 10n
foldMonoid(["a", "b", "c"], stringJoin); // "abc"
foldMonoid([[1], [2, 3]], listConcat<number>()); // [1, 2, 3]
foldMonoid([true, false], allTrue);     // false
foldMonoid([true, false], anyTrue);     // true
~~~

### Kết hợp predicate cũng là một ví dụ Monoid

Với kiểu `Predicate<T>` đã có, ta có thể tạo monoid theo AND:

~~~ts
function predicateAnd<T>(): Monoid<Predicate<T>> {
  return {
    empty: (_value: T) => true,
    combine: (p, q) => value => p(value) && q(value)
  };
}

const rules = foldMonoid(
  [isAdult, isVerified, isAllowed],
  predicateAnd<User>()
);

rules({ age: 22, verified: true, banned: false }); // true
~~~

Ở đây, **phép kết hợp hai hàm** là tạo hàm mới nhận một đầu vào chung và thực hiện AND hai kết quả. Luật Monoid đúng theo **tính tương đương về giá trị của hàm**, với giả định các predicate thuần, trả Boolean và kết thúc. Nếu kiểm tra bằng `===` hai hàm mới sinh, JavaScript thường thấy **hai đối tượng hàm khác nhau** dù chúng tương đương với mọi đầu vào; đây không phải cách thích hợp để kiểm chứng luật về hàm.

### Một quy tắc không thể tùy tiện gán Monoid

Không phải phép toán nào cũng có một `empty` phù hợp: trên số nguyên, phép `Math.max` không có phần tử đơn vị nằm trong \(\mathbb{Z}\), vì cần một số nhỏ hơn hoặc bằng **mọi** số nguyên. Trong mô hình mở rộng có \(-\infty\), giá trị \(-\infty\) là đơn vị cho phép lấy max, nhưng phải quyết định có đưa vô cực vào miền hợp lệ hay không.

Tương tự, không thể đặt `empty: 0` cho phép trừ rồi gọi nó là monoid chỉ vì `a - 0 = a`; ta còn thiếu luật kết hợp và đơn vị phía trái.

## 12. Từ Monoid tới foldMap và tổng hợp dữ liệu

Một lợi ích quan trọng của các luật đại số là ta có thể **ánh xạ từng phần tử sang giá trị cần tích lũy**, rồi dùng cùng một cơ chế fold:

~~~ts
function foldMap<A, B>(
  items: readonly A[],
  map: (item: A) => B,
  monoid: Monoid<B>
): B {
  return items.reduce(
    (acc, item) => monoid.combine(acc, map(item)),
    monoid.empty
  );
}

type Order = {
  readonly id: string;
  readonly amountInCents: bigint;
  readonly paid: boolean;
};

const orders: readonly Order[] = [
  { id: "A", amountInCents: 1200n, paid: true },
  { id: "B", amountInCents: 800n, paid: false },
  { id: "C", amountInCents: 500n, paid: true }
];

const paidTotal = foldMap(
  orders.filter(order => order.paid),
  order => order.amountInCents,
  bigIntSum
); // 1700n
~~~

`foldMap` chỉ cần biết phép kết hợp và đơn vị của kiểu kết quả \(B\). Ta có thể thay tổng tiền bằng nối mã đơn hàng, ghép danh sách thông báo, hoặc AND các đánh giá mà không đổi cấu trúc thuật toán.

### Tổng hợp nhiều chỉ số trong một lượt

Một trạng thái gồm **tổng tiền** và **số đơn hàng** có thể kết hợp theo từng thành phần:

~~~ts
type OrderStats = {
  readonly sumCents: bigint;
  readonly count: bigint;
};

const statsMonoid: Monoid<OrderStats> = {
  empty: { sumCents: 0n, count: 0n },
  combine: (a, b) => ({
    sumCents: a.sumCents + b.sumCents,
    count: a.count + b.count
  })
};

const stats = foldMap(
  orders,
  order => ({ sumCents: order.amountInCents, count: 1n }),
  statsMonoid
);
// { sumCents: 2500n, count: 3n }

// Tránh chia khi count === 0n.
const averageCents =
  stats.count === 0n
    ? null
    : Number(stats.sumCents) / Number(stats.count);
~~~

Phần kết hợp trạng thái là monoid vì cộng số nguyên theo từng thành phần. **Trung bình cộng trực tiếp** không có cùng tính chất nếu ta chỉ giữ trung bình của mỗi nhóm: trung bình của hai trung bình không bằng trung bình toàn bộ khi kích thước nhóm khác nhau. Giữ cặp **(tổng, số lượng)** giúp gộp các nhóm đúng về số học. Việc chuyển `bigint` sang `number` để chia chỉ phù hợp khi bảo đảm được giới hạn độ chính xác và quy tắc làm tròn.

## 13. Tại sao luật đại số giúp chia nhóm và xử lý song song?

Cho tập dữ liệu được chia thành các khối liên tiếp \(X\), \(Y\), \(Z\). Với phép toán monoid:

\[
\operatorname{fold}(X \mathbin{+\!\!+}Y)
=\operatorname{fold}(X)\oplus\operatorname{fold}(Y).
\]

Đây là cơ sở để gom kết quả cục bộ:

~~~ts
const batches: readonly (readonly bigint[])[] = [
  [1n, 2n],
  [3n, 4n],
  [5n, 6n]
];

const partialSums = batches.map(batch =>
  foldMonoid(batch, bigIntSum)
);

const total = foldMonoid(partialSums, bigIntSum);
// 21n
~~~

Tuy nhiên, cần phân biệt:

1. **Có tính kết hợp** mới cho phép đổi cách **nhóm** mà giữ kết quả giá trị.
2. **Có tính giao hoán** mới cho phép tùy ý đổi **thứ tự các nhóm**. Nối chuỗi hoặc danh sách là phép kết hợp nhưng không giao hoán, nên muốn gộp song song cần giữ thứ tự gốc.
3. Nếu hàm bước có **tác dụng phụ**, số lần chạy hoặc thứ tự thực hiện còn ảnh hưởng log, I/O và state; luật toán học về kết quả không tự cấp quyền chạy lại hoặc phân chia tùy ý.
4. Với kiểu `number` dấu phẩy động, phép cộng không kết hợp chính xác như số nguyên; thuật toán phân nhóm có thể gây khác biệt nhỏ về kết quả.
5. Việc xử lý song song có lợi khi chi phí xử lý đủ lớn; với danh sách nhỏ, chi phí chia việc và gộp lại có thể vượt lợi ích.

### Liên hệ với đệ quy và tính lười

Một fold là cách đóng gói mẫu **đệ quy qua một cấu trúc dữ liệu**: kết quả của phần trước được kết hợp với phần sau. Với phép toán kết hợp, một số thuật toán còn dùng cây giảm (*tree reduction*) để giảm độ sâu kết hợp. Nhưng trong một ngôn ngữ đánh giá lười, phép toán như `&&` có thể không cần đánh giá phần còn lại khi đã biết kết quả; thay thế toàn bộ chuỗi bằng cách tính sẵn mọi phần tử sẽ **đánh mất khả năng dừng sớm** và có thể làm một phép tính vốn kết thúc trở thành không kết thúc nếu phần chưa cần đến là vô hạn hoặc không dừng.

Do đó, **bằng nhau về kết quả theo luật đại số** và **bằng nhau về chiến lược đánh giá/chi phí** là hai yêu cầu cần được xem xét riêng.

## 14. Chỗ đứng của Functor và Monad

Ở module lập trình hàm, các tên **Functor**, **Monad** và **Monoid** thường xuất hiện gần nhau, nhưng chúng mô tả những cấu trúc khác nhau:

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Semigroup | Kết hợp hai giá trị cùng loại theo luật kết hợp | Nối hai chuỗi |
| Monoid | Semigroup cộng thêm phần tử đơn vị | Nối danh sách với `[]` |
| Functor | `map` biến đổi giá trị trong một ngữ cảnh mà giữ cấu trúc của ngữ cảnh | `array.map(f)` |
| Monad | `flatMap`/`bind` nối các phép tính có ngữ cảnh, thỏa những luật riêng | `Option`, `Result`, `Array` trong những mô hình phù hợp |

Một danh sách có thể đồng thời tham gia **nhiều cấu trúc**: nối danh sách tạo monoid; ánh xạ phần tử là ví dụ về functor; `flatMap` có thể biểu diễn chuỗi tính toán nhiều kết quả. Dùng cùng tên kiểu dữ liệu không có nghĩa các phép toán là một.

Có một luật thú vị khi `f` là hàm thuần:

\[
\operatorname{map}(f, xs\mathbin{+\!\!+}ys)
=\operatorname{map}(f,xs)\mathbin{+\!\!+}\operatorname{map}(f,ys).
\]

Tức là **map phân phối qua phép nối danh sách** theo giá trị. Quy luật này giúp lý giải nhiều tối ưu pipeline. Nhưng khi `f` ghi log, gọi mạng hoặc sửa object dùng chung, phải xét lại việc thay đổi thứ tự đánh giá và tác dụng phụ trước khi biến đổi chương trình.

## 15. Kiểm chứng luật bằng ví dụ và kiểm thử tính chất

Để khẳng định một `combine` có thể dùng như monoid, cần kiểm tra ba luật với các giá trị thuộc miền hợp lệ:

\[
\begin{aligned}
\operatorname{combine}(\operatorname{combine}(a,b),c)
&=\operatorname{combine}(a,\operatorname{combine}(b,c)),\\
\operatorname{combine}(e,a)&=a,\\
\operatorname{combine}(a,e)&=a.
\end{aligned}
\]

Các phép thử cụ thể giúp phát hiện lỗi, nhưng không phải bằng chứng cho **mọi** giá trị của miền vô hạn. Với các kiểu đơn giản, có thể kiểm toàn bộ miền hữu hạn; với miền lớn, *property-based testing* sinh nhiều trường hợp và thu nhỏ ví dụ phản chứng (*shrinking*).

### Ví dụ: kiểm toàn bộ luật AND trên Boolean

~~~ts
const bools = [false, true] as const;

for (const a of bools) {
  for (const b of bools) {
    for (const c of bools) {
      const left = (a && b) && c;
      const right = a && (b && c);
      console.assert(left === right);
    }
  }

  console.assert((true && a) === a);
  console.assert((a && true) === a);
}
~~~

Việc tách hai vế thành biến giúp tránh nhầm thứ tự ưu tiên toán tử và giúp biểu thức cần kiểm tra hiện rõ trong mã.

### Ví dụ: thử luật nối chuỗi

~~~ts
const samples = ["", "A", "B", "AB", "x y"];

for (const a of samples) {
  for (const b of samples) {
    for (const c of samples) {
      const left = (a + b) + c;
      const right = a + (b + c);
      console.assert(left === right);
    }
  }
  console.assert(("" + a) === a);
  console.assert((a + "") === a);
}
~~~

Với danh sách, nên so sánh **nội dung phần tử theo giá trị** thay vì so sánh tham chiếu của mảng:

~~~ts
const a = [1], b = [2, 3], c = [4];
const left = a.concat(b).concat(c);
const right = a.concat(b.concat(c));

console.assert(
  JSON.stringify(left) === JSON.stringify(right)
);
~~~

`JSON.stringify` ở đây chỉ phù hợp vì mảng chứa số đơn giản và kết quả không có cấu trúc đặc biệt. Với cấu trúc phức tạp, dùng phép so sánh sâu phù hợp với ngữ nghĩa mong muốn; hai đối tượng có cùng nội dung nhưng tham chiếu khác nhau vẫn có thể là hai giá trị **tương đương** theo luật thiết kế.

### Phân biệt luật và phép thử hành vi

Nếu callback có side effect, hãy kiểm tra cả thứ tự, số lần gọi và trạng thái bên ngoài. Một bộ test chỉ so sánh giá trị trả về có thể bỏ lọt hiệu ứng. Những luật algebraic thường được áp dụng an toàn nhất cho **hàm thuần**, dữ liệu bất biến và phép kết hợp được định nghĩa rõ ràng.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| «Kết hợp nghĩa là đổi được thứ tự» | Kết hợp cho đổi ngoặc, giao hoán mới cho đổi thứ tự |
| «Mọi phép cộng trong chương trình đều kết hợp» | Với số dấu phẩy động, làm tròn có thể phá vỡ luật kết hợp chính xác |
| «Phần tử đơn vị của AND là `false`» | AND có đơn vị `true`; OR có đơn vị `false` |
| «Monoid bắt buộc giao hoán» | Monoid chỉ cần đóng, kết hợp và có đơn vị |
| «Mảng nối có thể đảo thứ tự khối bất kỳ» | Nối danh sách không giao hoán; cần giữ thứ tự phần tử |
| «Dùng `push` tương đương hoàn toàn với nối bất biến» | `push` thay đổi đối tượng, có thể tác động tham chiếu chia sẻ |
| «Vì \(p\land q=q\land p\), đổi chỗ hai lời gọi kiểm tra luôn an toàn» | Ngắn mạch và side effect có thể làm thay đổi thứ tự và số lần thực thi |
| «`&&` trong JavaScript luôn trả Boolean» | Toán tử có thể trả trực tiếp giá trị của một toán hạng |
| «Có `empty` và `combine` là chắc chắn có monoid» | Kiểu API không chứng minh luật; cần kiểm định phép toán |
| «Trung bình các trung bình bằng trung bình chung» | Chỉ đúng trong điều kiện phù hợp, ví dụ trọng số nhóm bằng nhau; thường cần giữ cặp tổng và số lượng |

## 17. Bài tập vận dụng

**Bài 1 — Phân loại phép toán.** Với mỗi phép dưới đây, hãy xác định tính kết hợp, phần tử đơn vị (nếu có) và tính giao hoán trên miền được nêu: cộng số nguyên, nhân số nguyên, trừ số nguyên, nối chuỗi, nối danh sách và AND Boolean.

**Bài 2 — Đơn vị cho fold.** Giải thích tại sao `[].every(predicate)` trả `true` và `[].some(predicate)` trả `false`. Nếu hệ thống «không có điều kiện nào thì từ chối», bạn cần thiết kế thế nào?

**Bài 3 — Kiểm tra thứ tự.** Cho các đoạn `["Chào ", "thế ", "giới"]`. Nếu kết hợp trên nhiều worker rồi gộp kết quả, có thể đổi thứ tự các worker trả kết quả tùy ý không? Khi nào cách nhóm vẫn cho cùng câu?

**Bài 4 — Dữ liệu không chính xác.** Đánh giá hai biểu thức `(1e16 + -1e16) + 1` và `1e16 + (-1e16 + 1)` trong JavaScript. Vì sao chúng khác nhau dù luật cộng số thực nói kết hợp?

**Bài 5 — Kết hợp predicate.** Tạo rule cho phép xem tài liệu nếu `isEmployee` hoặc `isManager`, **và** người dùng không bị khóa. Viết bằng các hàm `and`/`or`; giải thích ngắn mạch có thể bỏ qua kiểm tra nào.

**Bài 6 — Tổng hợp đúng.** Hai nhóm có tổng/số lượng lần lượt là `(100, 2)` và `(900, 9)`. Vì sao lấy trung bình `(50 + 100) / 2` không cho trung bình chung? Hãy gộp đúng bằng cặp `(sum, count)`.

**Bài 7 — Tìm phép toán giả Monoid.** Một người định nghĩa `combine(a, b) = a - b`, `empty = 0`. Chỉ ra ít nhất hai luật bị vi phạm, nêu phản ví dụ cụ thể.

**Bài 8 — Tích lũy lỗi.** Với hai kiểm tra độc lập, khi nào dùng phép AND Boolean, khi nào dùng nối các danh sách lỗi? Nêu tác động của việc dừng ở lỗi đầu tiên đối với người dùng và chi phí tính toán.

### Đáp án gợi ý

1. Cộng và nhân số nguyên: kết hợp, giao hoán, đơn vị lần lượt là `0` và `1`. Trừ: không kết hợp, không giao hoán, không có đơn vị hai phía. Nối chuỗi/danh sách: kết hợp và có đơn vị `""`/`[]` nhưng không giao hoán. AND: kết hợp, giao hoán, đơn vị `true` và lũy đẳng.
2. Với AND, phần tử đơn vị là `true`; với OR, là `false`. Nếu thiếu luật phải từ chối, kiểm tra danh sách luật **không rỗng** trước khi gọi `every`, hoặc dùng một biểu diễn điều kiện có hợp đồng mặc định rõ.
3. Không thể tùy ý hoán đổi thứ tự kết quả worker vì nối chuỗi không giao hoán. Có thể đổi cách nhóm nhưng vẫn phải ghép các đoạn theo đúng thứ tự ban đầu.
4. Kết quả lần lượt là `1` và `0` do làm tròn IEEE 754; số thực toán học và `number` không có cùng luật chính xác.
5. `and(or(isEmployee, isManager), isAllowed)`, với `isAllowed = user => !user.locked`. Khi `isEmployee` đúng, `isManager` có thể không chạy; khi hai điều kiện vai trò đều sai, `isAllowed` có thể không chạy.
6. Trung bình đúng là \((100+900)/(2+9)=1000/11\approx90{,}91\), không phải `75`. Gộp bằng phép cộng từng thành phần rồi chia ở bước cuối, khi `count > 0`.
7. `(10-4)-2=4` khác `10-(4-2)=8`: không kết hợp. `0-3=-3` khác `3`: không có đơn vị phía trái.
8. AND phù hợp khi chỉ cần **đúng/sai** và có thể ngắn mạch. Nối danh sách lỗi phù hợp khi cần thông báo **mọi lỗi độc lập**; nó chạy nhiều kiểm tra hơn và cần bảo đảm các kiểm tra là thuần hoặc tác dụng phụ đã được quản lý rõ.

## 18. Checklist áp dụng luật vào thiết kế phần mềm

1. **Xác định miền:** Phép kết hợp đóng trên tập nào? Có ngoại lệ như `NaN`, `null`, tràn số hoặc đầu vào không hợp lệ không?
2. **Kiểm tra luật:** Phép toán có kết hợp không? Có đơn vị hai phía không? Có giao hoán hay lũy đẳng không, và có thật sự cần các luật ấy không?
3. **Thiết kế fold:** Giá trị khởi tạo có đúng là phần tử đơn vị không? Hành vi với danh sách rỗng có phù hợp nghiệp vụ không?
4. **Sở hữu dữ liệu:** Kết hợp có sửa đầu vào hoặc chia sẻ accumulator mutable giữa các lần chạy không?
5. **Thứ tự:** Có được phép hoán đổi phần tử hoặc batch không? Nếu chỉ có tính kết hợp, phải giữ thứ tự.
6. **Tác dụng phụ:** Những phép biến đổi điều kiện hoặc fold có ghi log, I/O, ném lỗi hay đọc thời gian khiến tái sắp xếp thay đổi hành vi không?
7. **Hiệu năng:** Chi phí nối chuỗi/danh sách, tính lại predicate và chia batch có chấp nhận được không?
8. **Kiểm chứng:** Có kiểm thử luật kết hợp và đơn vị trên dữ liệu đại diện, phản ví dụ và các trường hợp biên chưa?

Các ví dụ từ **số, chuỗi, danh sách và điều kiện** cho thấy một ngôn ngữ chung để thiết kế chương trình: xác định phép kết hợp, hiểu phần tử đơn vị, rồi dùng cùng cấu trúc `fold` hoặc hợp thành hàm để xử lý dữ liệu. Sức mạnh của phương pháp này nằm ở những **luật có thể phát biểu và kiểm tra**, đồng thời ở việc biết **khi nào luật toán học không đủ để kết luận về hành vi chương trình**: số dấu phẩy động, thứ tự đánh giá, mutation và tác dụng phụ đều có thể làm thay đổi kết quả hoặc trạng thái quan sát được.
