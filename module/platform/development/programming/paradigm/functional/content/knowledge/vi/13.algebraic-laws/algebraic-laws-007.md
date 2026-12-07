# Phép toán số thực và giới hạn khi dựa vào tính kết hợp

Trong **Functional Programming**, các luật đại số giúp ta hiểu vì sao có thể đổi cách nhóm phép toán, chia dữ liệu thành nhiều khối, hợp thành hàm và tối ưu hóa `fold`, `reduce`, `scan`. Một trong những luật được dùng nhiều nhất là **tính kết hợp (associativity)**. Nhưng khi giá trị được biểu diễn bằng **số dấu phẩy động** (*floating-point number*) của máy tính, phép cộng và phép nhân có thể **không thỏa luật kết hợp**, dù các phép tương ứng trên số thực trong toán học thì có.

Ví dụ trên JavaScript/TypeScript:

~~~typescript
const a = 1e16;
const b = -1e16;
const c = 1;

console.log((a + b) + c); // 1
console.log(a + (b + c)); // 0
~~~

Ba toán hạng giống hệt nhau. Chỉ đổi **vị trí dấu ngoặc**, kết quả thay đổi từ **1** thành **0**. Đây không phải lỗi của `reduce` hay tính toán bất đồng bộ; nó xuất phát từ cách biểu diễn số hữu hạn và làm tròn ở **từng bước tính**.

Bài học thuộc chương **Đại số và quy luật** trong module **FUNCTIONAL_PROGRAMMING**. Ta sẽ dùng ví dụ có thể chạy, lập luận đại số và bài toán tổng hợp dữ liệu để hiểu lúc nào các phép biến đổi FP là hợp lệ, lúc nào phải lưu ý giới hạn số học và cách cân bằng độ chính xác, hiệu năng, tính tái lập.

Sau bài này, bạn có thể:

- Phân biệt **số thực toán học** với **số dấu phẩy động hữu hạn độ chính xác**; giải thích vì sao `0.1 + 0.2` và các phép nhóm tổng có thể gây bất ngờ.
- Nêu phản ví dụ cho **tính không kết hợp** của cộng/nhân dấu phẩy động, phân tích sai số làm tròn và triệt tiêu.
- Nhận diện các giả thiết đại số cần có khi **tách hoặc song song hóa fold/reduce/scan**.
- Xây dựng lựa chọn kỹ thuật để giảm sai số: thứ tự cộng, **pairwise summation**, **compensated summation**, số nguyên đơn vị nhỏ nhất, số thập phân độ chính xác phù hợp.
- Thiết kế kiểm thử số học, xử lý `NaN`/`Infinity` và phân biệt **kết quả gần đúng** với **tính tái lập theo bit**.

## 1. Luật kết hợp thực sự phát biểu điều gì?

Một phép toán nhị phân \(\circ\) trên một tập \(S\) được gọi là **kết hợp** nếu:

\[
\forall a,b,c\in S:\quad (a\circ b)\circ c=a\circ(b\circ c).
\]

Luật này cho phép **đổi cách đặt dấu ngoặc mà vẫn giữ nguyên thứ tự phần tử**. Nó khác với **tính giao hoán**:

\[
a\circ b=b\circ a.
\]

Ví dụ, ghép chuỗi là kết hợp nhưng không giao hoán:

~~~text
("ab" + "c") = ("a" + "bc") = "abc"
"ab" + "c"  ≠  "c" + "ab"
~~~

Với phép cộng và nhân trên **số thực chính xác** \(\mathbb{R}\):

\[
(a+b)+c=a+(b+c),\qquad (ab)c=a(bc).
\]

Hai phép toán này còn giao hoán. Ngược lại, trừ và chia nói chung **không kết hợp** ngay cả trong toán học chính xác:

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

Sự khác biệt khi lập trình là: **kiểu `number`, `float` hoặc `double` thường không lưu được mọi số thực**, nên toán tử của máy tính không hoàn toàn giống phép toán trên \(\mathbb{R}\).

| Khái niệm | Câu hỏi | Tại sao quan trọng với FP? |
| --- | --- | --- |
| **Kết hợp** | Có đổi vị trí dấu ngoặc được không? | Cho phép xây cây giảm, gộp kết quả từng khối |
| **Giao hoán** | Có đổi thứ tự hai toán hạng được không? | Cần nếu muốn hoán vị phần tử tùy ý |
| **Phần tử đơn vị** | Có giá trị \(e\) sao cho \(e\circ x=x\circ e=x\) không? | Cung cấp seed cho fold và kết quả của tập rỗng |
| **Đóng trên tập** | Kết quả của phép toán có còn thuộc tập đã chọn không? | Cần để xác định cấu trúc đại số một cách nhất quán |

## 2. Vì sao máy tính không biểu diễn chính xác mọi số thực?

Đa số ngôn ngữ dùng số dấu phẩy động nhị phân theo họ chuẩn **IEEE 754**. Loại **binary64** (thường gọi là *double*) có độ chính xác hữu hạn: khoảng **53 bit có nghĩa** (bao gồm bit dẫn đầu ngầm định đối với số chuẩn hóa). JavaScript dùng binary64 cho kiểu `number` thông thường; `float` trong nhiều hệ thống thường là binary32.

Trong một mô hình đơn giản, máy lưu một số ở dạng:

\[
(-1)^{s}\times m\times 2^e,
\]

trong đó \(m\) chứa số bit có nghĩa hữu hạn, \(e\) là số mũ, còn \(s\) là dấu. Phân số như **1/2**, **1/4**, **3/8** có biểu diễn nhị phân hữu hạn; nhưng phần lớn phân số thập phân quen thuộc **không** có biểu diễn nhị phân hữu hạn.

Ví dụ:

~~~typescript
console.log(0.1 + 0.2);         // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3); // false
console.log(0.5 + 0.25 === 0.75); // true
~~~

Giá trị thập phân `0.1` và `0.2` được **làm tròn khi chuyển thành binary64**. Sau đó kết quả cộng lại được làm tròn về một giá trị biểu diễn được. Điều này không có nghĩa mọi phép toán số thực sẽ sai lớn; nó có nghĩa **độ chính xác là hữu hạn và phải được đưa vào mô hình suy luận**.

### 2.1. Kết quả làm tròn sau mỗi phép toán

Ký hiệu \(\operatorname{fl}(x)\) là kết quả làm tròn số thực \(x\) về dạng dấu phẩy động đang dùng. Nếu không có ngoại lệ và dùng chế độ làm tròn thông thường, ta có thể mô hình hóa:

\[
a\oplus b=\operatorname{fl}(a+b),
\qquad
a\otimes b=\operatorname{fl}(ab).
\]

Khi đổi nhóm, ta đang so sánh:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\quad\text{với}\quad
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

**Hai chỗ làm tròn xảy ra với các giá trị trung gian khác nhau**. Vì thế, dù phép cộng chính xác kết hợp, hai kết quả tính trên máy không nhất thiết bằng nhau.

Ký hiệu \(\oplus\) chỉ phép cộng dấu phẩy động để tránh nhầm với phép cộng chính xác \(+\). Tùy ngôn ngữ, compiler, phần cứng và cấu hình, còn có thể có các chi tiết như chế độ làm tròn, tính toán trung gian ở độ chính xác khác hoặc tối ưu hóa phép toán.

## 3. Phản ví dụ: cộng dấu phẩy động không kết hợp

Xét:

\[
a=10^{16},\quad b=-10^{16},\quad c=1.
\]

Các số \(10^{16}\), \(-10^{16}\) và \(1\) đều biểu diễn được trong binary64. Nhưng ở độ lớn \(10^{16}\), **khoảng cách giữa các số binary64 kề nhau** lớn hơn 1; khi cộng thêm 1, kết quả có thể bị làm tròn về giá trị cũ.

### Nhóm trái

\[
(a\oplus b)\oplus c
=\operatorname{fl}(\operatorname{fl}(10^{16}-10^{16})+1)
=1.
\]

Hai số lớn triệt tiêu chính xác thành 0, sau đó mới cộng 1.

### Nhóm phải

\[
a\oplus(b\oplus c)
=\operatorname{fl}(10^{16}+\operatorname{fl}(-10^{16}+1))
=0.
\]

Trong bước \(-10^{16}+1\), phần thay đổi **1** quá nhỏ so với khoảng cách biểu diễn ở độ lớn đó, nên kết quả làm tròn vẫn là \(-10^{16}\). Hai số lớn sau đó triệt tiêu và phần nhỏ đã **mất hẳn**.

~~~typescript
const a = 10_000_000_000_000_000;
const b = -10_000_000_000_000_000;
const c = 1;

const left = (a + b) + c;
const right = a + (b + c);

console.log({ left, right });        // { left: 1, right: 0 }
console.log(left === right);         // false
console.log(1e16 + 1 === 1e16);     // true
~~~

Kết luận phải phát biểu chính xác: **phép cộng binary64 không kết hợp trên toàn miền các giá trị của nó**. Không phải mọi phép cộng đều cho kết quả khác khi đổi nhóm; chỉ cần **một phản ví dụ** là đủ để phủ định luật đại số áp dụng phổ quát.

## 4. Vì sao nhân dấu phẩy động cũng gặp vấn đề?

Phép nhân trên số thực chính xác cũng kết hợp, nhưng **làm tròn, tràn số hoặc giảm độ lớn** có thể khiến phép nhân dấu phẩy động mất tính kết hợp.

Ví dụ trên binary64:

~~~typescript
const x = 1e308;
const y = 1e308;
const z = 1e-308;

console.log((x * y) * z); // Infinity
console.log(x * (y * z)); // một số hữu hạn xấp xỉ 1e308
~~~

Giải thích:

- Nhóm trái tính **`x * y` trước**, tạo \(10^{616}\) về mặt số thực, vượt miền biểu diễn hữu hạn của binary64 nên thành **`Infinity`**; nhân với một số dương khác 0 vẫn là `Infinity`.
- Nhóm phải tính **`y * z` trước**, cho giá trị xấp xỉ 1, rồi nhân với `x`; kết quả vẫn hữu hạn, gần \(10^{308}\).

Ví dụ này làm lộ **overflow**. Một phép nhóm khác có thể làm lộ **underflow** (kết quả quá nhỏ, bị làm tròn về số dưới chuẩn hoặc 0). Kể cả khi không tràn hay hụt, **làm tròn trung gian** vẫn có thể tạo sai khác.

Vì vậy, cả cộng lẫn nhân dấu phẩy động đều không cung cấp luật kết hợp vô điều kiện như trên số thực chính xác.

## 5. Làm tròn, mất chữ số nhỏ và triệt tiêu

Ba hiện tượng liên quan nhưng khác nhau:

| Hiện tượng | Điều xảy ra | Ví dụ/ý nghĩa |
| --- | --- | --- |
| **Sai số biểu diễn** | Số đầu vào không biểu diễn đúng trong kiểu đang dùng | `0.1` ở binary64 |
| **Sai số làm tròn phép toán** | Mỗi bước tính có thể làm tròn giá trị trung gian | `1e16 + 1` thành `1e16` |
| **Triệt tiêu chữ số có nghĩa** (*cancellation*) | Trừ hai giá trị gần nhau làm độ chính xác tương đối của phần chênh lệch trở nên nhạy cảm | Lấy hiệu hai tổng lớn gần bằng nhau |

Điểm đáng chú ý: **phép trừ hai số gần nhau không nhất thiết là bước bị làm tròn tệ nhất**; nó có thể chính xác trong số học dấu phẩy động, nhưng lại làm **lộ** sai số đã tích lũy khi hai số lớn được tính từ trước. Trong ví dụ \((a+b)+c\), việc triệt tiêu `a+b` trước giúp bảo toàn 1; trong nhóm còn lại, 1 đã bị mất trước khi triệt tiêu.

Một ví dụ nghiệp vụ: tổng doanh thu gồm nhiều giao dịch rất lớn và một số khoản điều chỉnh rất nhỏ. Cách gộp số liệu theo ngày, phòng ban hoặc nhóm xử lý song song có thể khiến **chữ số cuối** của tổng khác nhau; khi các số lớn triệt tiêu, **sai khác tương đối so với kết quả nhỏ** có thể đáng kể.

### 5.1. Machine epsilon không phải một dung sai chung

Với JavaScript:

~~~typescript
console.log(Number.EPSILON);          // 2.220446049250313e-16
console.log(Number.MAX_SAFE_INTEGER); // 9007199254740991
~~~

`Number.EPSILON` là khoảng cách từ **1** đến số binary64 biểu diễn kế tiếp lớn hơn 1, **không phải** sai số tuyệt đối tối đa cho mọi phép toán. Khoảng cách giữa các số biểu diễn phụ thuộc **độ lớn của giá trị**; ở vùng rất lớn, sai số làm tròn tuyệt đối cũng có thể lớn.

`MAX_SAFE_INTEGER` còn là một ranh giới khác: ngoài phạm vi số nguyên an toàn, binary64 không thể biểu diễn chính xác mọi số nguyên liên tiếp. Điều đó quan trọng nếu dùng `number` để đếm phần tử hoặc cộng số tiền đơn vị nhỏ nhất.

## 6. Luật kết hợp quyết định việc gấp và gộp dữ liệu như thế nào?

Trong FP, **fold** biến nhiều phần tử thành một kết quả bằng hàm tích lũy. Chẳng hạn:

~~~typescript
const values = [1e16, -1e16, 1];

const sumLeft = values.reduce(
  (acc, value) => acc + value,
  0
);

console.log(sumLeft); // 1
~~~

`Array.prototype.reduce` trên mảng này xử lý theo thứ tự từ trái sang phải, với seed là 0. Nhưng nếu thay bằng một phép **gộp theo cây** hoặc đổi cách chia mảng thành các nhóm, các phép cộng trung gian có thể khác.

~~~text
Giữ thứ tự, nhóm trái:
((1e16 + -1e16) + 1) = 1

Giữ thứ tự, nhóm phải:
(1e16 + (-1e16 + 1)) = 0
~~~

Cả hai đều **không đảo thứ tự phần tử**. Chúng chỉ thay dấu ngoặc, vốn là việc sẽ hợp lệ nếu phép toán thật sự kết hợp. Đây là lý do phép cộng dấu phẩy động cần được xem xét riêng khi tối ưu hóa các phép gấp.

### 6.1. Tách reduce thành các khối

Với toán tử kết hợp \(\circ\) và phần tử đơn vị \(e\), ta có thể muốn:

\[
\operatorname{fold}(xs\mathbin{+\!\!+}ys)
=\operatorname{fold}(xs)\circ\operatorname{fold}(ys).
\]

Ở đây \(+\!\!+\) ký hiệu phép nối dãy. Công thức này dựa trên các giả thiết đại số rõ ràng (và cùng thứ tự các phần tử nếu toán tử không giao hoán).

Với `number` dấu phẩy động, hai kết quả **có thể chỉ gần đúng**:

~~~typescript
const all = [1e16, -1e16, 1];
const sequential = all.reduce((a, b) => a + b, 0);

const leftBlock = [1e16].reduce((a, b) => a + b, 0);
const rightBlock = [-1e16, 1].reduce((a, b) => a + b, 0);
const chunked = leftBlock + rightBlock;

console.log(sequential); // 1
console.log(chunked);    // 0
~~~

Đây là **hai thuật toán có thứ tự nhóm khác nhau**, dù cùng sử dụng callback `a + b`. Không nên coi chúng là phép thay thế bảo toàn **chính xác bit** cho mọi đầu vào dấu phẩy động.

### 6.2. Scan và kết quả tiền tố

**Scan** giữ kết quả tích lũy sau mỗi bước:

~~~text
scanl (+) 0 [1e16, -1e16, 1]
  → [0, 1e16, 0, 1]  (mô hình cộng binary64 tuần tự)
~~~

Nếu dùng **parallel prefix scan**, thuật toán thường kết hợp từng khối theo một cây. Với số thực chính xác và phép cộng, đổi nhóm là an toàn. Với dấu phẩy động, **độ chính xác và thậm chí từng tiền tố được trả** có thể phụ thuộc cấu trúc cây tính.

Hãy phân biệt hai hợp đồng:

1. **Scan tuần tự cố định thứ tự**: kết quả phản ánh đúng trình tự tính đã chọn.
2. **Scan dùng phép gộp kết hợp**: muốn tối ưu/song song hóa, cần chứng minh toán tử đáp ứng các luật yêu cầu, hoặc chấp nhận một hợp đồng sai số phù hợp.

## 7. Monoid: khi giả thiết đại số trở thành hợp đồng API

Một **Monoid** trên tập \(S\) gồm phép toán nhị phân \(\circ:S\times S\to S\) **kết hợp** và phần tử đơn vị \(e\):

\[
(a\circ b)\circ c=a\circ(b\circ c),
\qquad
e\circ a=a\circ e=a.
\]

Đây là cấu trúc nền tảng cho nhiều API tổng hợp dữ liệu, vì các kết quả của từng khối có thể được gộp theo bất kỳ cách đặt ngoặc nào mà **giữ nguyên thứ tự**.

Ví dụ những cấu trúc có luật rõ ràng:

- **Danh sách với phép nối**, đơn vị là danh sách rỗng: kết hợp nhưng không giao hoán.
- **Chuỗi với phép nối**, đơn vị là chuỗi rỗng: kết hợp nhưng không giao hoán.
- **Số nguyên chính xác với phép cộng**, đơn vị 0: kết hợp và giao hoán.
- **Số nguyên chính xác với phép nhân**, đơn vị 1: kết hợp và giao hoán.

Với kiểu số nguyên cố định, tính kết hợp còn phụ thuộc **ngữ nghĩa tràn số**: phép cộng **modulo \(2^w\)** vẫn kết hợp trong mô hình số học modulo, còn phép cộng có cơ chế **báo lỗi khi tràn** cần phân tích thêm cách và thứ tự quan sát lỗi.

### 7.1. Tại sao `float` không phải Monoid cộng theo nghĩa vô điều kiện?

Nếu dùng `float/double/number` và phép cộng máy thông thường, luật kết hợp không đúng trên toàn miền. Ngoài ra, việc xem miền giá trị có bao gồm **NaN, vô cực và số 0 mang dấu** hay không còn tạo các câu hỏi về phần tử đơn vị và quan hệ bằng nhau.

Vì vậy, gọi `Sum<Float>` là "monoid" trong một API **có thể là trừu tượng tiện dụng** nếu hệ thống chấp nhận sai số, giả định đầu vào hợp lệ và định nghĩa rõ quan hệ quan sát. Nhưng nếu định nghĩa cần **đúng luật với phép bằng nhau chính xác** cho mọi giá trị floating-point, ta **không thể** đơn giản khẳng định phép cộng `float` là Monoid.

Phải phân biệt:

| Trường hợp | Có thể đổi nhóm tùy ý mà bảo toàn giá trị chính xác? |
| --- | --- |
| Cộng số nguyên toán học | Có |
| Nối chuỗi/danh sách | Có, nếu giữ đúng thứ tự |
| Cộng binary64 thông thường | Không bảo đảm |
| Nhân binary64 thông thường | Không bảo đảm |
| Trừ/chia số thực | Không, ngay cả số học chính xác |

**Functor** và **Monad** cũng có các luật đại số riêng để hợp thành phép tính trong ngữ cảnh. Dù biểu thức dùng `map`, `flatMap` hay `bind` trông thuần, luật kết hợp của **toán tử số học ở bên trong** vẫn không tự xuất hiện. Tính thuần và tính kết hợp là **hai thuộc tính khác nhau**.

## 8. Song song hóa: lợi ích và giới hạn về tính tái lập

Khi một tập dữ liệu lớn được chia cho nhiều worker:

~~~text
Input: [a, b, c, d, e, f]
          |        |
        khối 1   khối 2
          |        |
        sum1     sum2
           \      /
             gộp
              |
             tổng
~~~

Nếu phép gộp thật sự kết hợp, việc chia khối và xây cây gộp có thể thay đổi mà không ảnh hưởng kết quả toán học. Với phép cộng floating-point, kết quả có thể phụ thuộc:

- Ranh giới các khối, kích thước batch và số luồng/worker.
- Cấu trúc cây gộp, thứ tự nhận kết quả trong hệ phân tán.
- Cơ chế làm tròn, độ chính xác trung gian và các tối ưu hóa số học được cho phép.
- Tình huống tràn số, hụt độ lớn, `NaN` hoặc vô cực.

Điều này có hai mục tiêu cần tách rõ:

**Độ chính xác số (numerical accuracy):** kết quả gần giá trị toán học lý tưởng tới mức nào?

**Tính tái lập (reproducibility):** chạy lại với cùng dữ liệu và cùng hợp đồng thực thi có ra **cùng bit kết quả** hay không?

Một thuật toán có thể **chính xác hơn** mà vẫn thay đổi đôi chút khi chia khối khác nhau; một thuật toán cố định thứ tự có thể **tái lập** nhưng sai số khá lớn ở bộ dữ liệu mất cân bằng. Vì vậy, xác định rõ tiêu chí là điều kiện đầu tiên trước khi tối ưu hiệu năng.

### 8.1. Cố định thứ tự gộp

Nếu ứng dụng cần **cùng kết quả theo bit giữa các lần chạy trong cùng môi trường**, có thể quy định thứ tự phần tử và cấu trúc cây cộng cố định, rồi không để thời điểm worker hoàn tất quyết định cách gộp. Việc cố định một cây là **biện pháp tái lập**, không bảo đảm kết quả đó chính xác nhất.

Nếu cần tái lập **giữa nhiều nền tảng, compiler và thiết bị**, cần xác định thêm kiểu, chế độ làm tròn, các phép toán được phép, xử lý giá trị đặc biệt và thuật toán tổng hợp; chỉ cố định thứ tự ở mã nguồn có thể chưa đủ.

### 8.2. Compiler và tùy chọn tối ưu hóa

Các compiler/hệ thống vector hóa có thể được cấu hình cho phép **reassociation** và các biến đổi số học nhanh hơn, thường gắn với những tùy chọn như `-ffast-math` trong một số compiler C/C++. Những biến đổi này có thể thay đổi kết quả ở bit cuối hoặc cách xử lý trường hợp đặc biệt.

Không nên suy ra rằng **mọi engine JavaScript tự ý đảo dấu ngoặc** của các phép cộng `number`: trong phép tính JavaScript thông thường, thứ tự đánh giá và kết quả toán tử chịu ràng buộc bởi ngữ nghĩa của ngôn ngữ. Sự khác biệt trong ví dụ `reduce` là do **thuật toán ta lựa chọn để nhóm các phép tính**.

## 9. Các cách giảm sai số khi phải cộng nhiều số

Không có một cách cộng tổng quát nào vừa nhanh nhất, dùng ít bộ nhớ nhất, lại bảo đảm kết quả chính xác tuyệt đối trong mọi trường hợp floating-point. Có những kỹ thuật cải thiện chất lượng kết quả tùy dữ liệu và yêu cầu.

### 9.1. Dùng số nguyên cho đại lượng rời rạc, ví dụ tiền

Nếu tiền tệ có đơn vị nhỏ nhất xác định, thay vì dùng `number` để lưu 10,25 đơn vị tiền, có thể lưu **1025 đơn vị nhỏ nhất** và cộng số nguyên:

~~~typescript
type MoneyMinorUnits = bigint;

const prices: readonly MoneyMinorUnits[] = [
  1025n, // 10.25 đơn vị tiền nếu mỗi đơn vị có 100 phần nhỏ
  299n,  // 2.99
  100n   // 1.00
];

const totalMinor = prices.reduce((acc, value) => acc + value, 0n);
console.log(totalMinor); // 1424n
~~~

`bigint` hỗ trợ số nguyên chính xác và không có vấn đề làm tròn binary64 khi cộng. Đổi lại, cần quy tắc **đơn vị, làm tròn thuế/chiết khấu, cách chia và chuyển đổi tiền**, vì nghiệp vụ tiền tệ không chỉ gồm phép cộng nguyên.

Nếu dùng `number` cho số nguyên đơn vị nhỏ nhất, phải bảo đảm mọi số và mọi tổng trung gian đều nằm trong **giới hạn số nguyên an toàn**; không chỉ từng phần tử riêng lẻ.

### 9.2. Tích lũy theo cặp cân bằng (*pairwise summation*)

Thay vì gộp toàn bộ từ trái sang phải, ta gộp các phần tử thành một cây tương đối cân bằng:

~~~typescript
function pairwiseSum(values: readonly number[]): number {
  function sumRange(start: number, end: number): number {
    const length = end - start;
    if (length === 0) return 0;
    if (length === 1) return values[start];

    const mid = start + Math.floor(length / 2);
    return sumRange(start, mid) + sumRange(mid, end);
  }

  return sumRange(0, values.length);
}
~~~

Với nhiều tập dữ liệu, **pairwise summation** giảm độ sâu chuỗi tích lũy của sai số so với cách cộng tuần tự đơn giản và thích hợp cho triển khai song song. Nhưng nó **không thể trả cùng bit với fold tuần tự cho mọi input** và cũng không bảo đảm chính xác tuyệt đối. Cây được xác định rõ thì có thể hỗ trợ tính tái lập trong một môi trường thực thi được kiểm soát.

### 9.3. Compensated summation: theo dõi phần bị bỏ lại

Các kỹ thuật như **Kahan summation** hoặc **Neumaier summation** lưu thêm giá trị bù để theo dõi phần nhỏ bị mất do làm tròn. Ví dụ biến thể Neumaier:

~~~typescript
function neumaierSum(values: readonly number[]): number {
  let sum = 0;
  let correction = 0;

  for (const x of values) {
    const next = sum + x;

    if (Math.abs(sum) >= Math.abs(x)) {
      correction += (sum - next) + x;
    } else {
      correction += (x - next) + sum;
    }

    sum = next;
  }

  return sum + correction;
}

const amounts = [1e16, 1, -1e16];

console.log(amounts.reduce((a, b) => a + b, 0)); // 0
console.log(neumaierSum(amounts));                // 1
~~~

Ở đây mảng `amounts` được cộng từ trái sang phải: **1 bị mất** khi cộng `1e16 + 1`, còn biến bù của Neumaier ghi lại phần bị mất để cộng vào cuối. Đối với ví dụ này, thuật toán bù khôi phục đúng tổng toán học là **1**.

**Lưu ý giới hạn:** compensated summation không chữa được mọi trường hợp, nhất là khi phép toán trung gian overflow thành vô cực hoặc dữ liệu đã mất độ chính xác **trước khi** đưa vào hàm. Khi xử lý bộ dữ liệu thực tế, cần xác định quy tắc đối với `NaN`/`Infinity` và kiểm tra kết quả bằng tập dữ liệu đại diện.

### 9.4. Số thập phân và độ chính xác tùy ý

Trong tính toán kế toán hoặc số liệu cần quy tắc làm tròn thập phân, có thể dùng:

- **Số nguyên theo đơn vị cố định**, khi dải giá trị và độ chia nhỏ phù hợp.
- **Kiểu decimal** được thiết kế cho nghiệp vụ và cấu hình mức chính xác/cách làm tròn rõ ràng.
- **Số hữu tỉ hoặc số nguyên độ chính xác tùy ý**, nếu muốn lưu phép tính chính xác và có thể chịu được chi phí tài nguyên.

Không nên mặc định **decimal hữu hạn độ chính xác sẽ làm cho phép cộng luôn kết hợp**. Nếu mỗi bước decimal vẫn được làm tròn theo số chữ số giới hạn, việc đổi nhóm cũng có thể thay đổi kết quả. Việc chọn decimal là để có **mô hình biểu diễn và quy tắc làm tròn phù hợp**, không tự tạo ra mọi luật số học chính xác.

## 10. Kiểm thử số học: bằng nhau chính xác hay gần đúng?

Một bài kiểm thử số học cần xác định **hợp đồng kết quả**. Nếu thuật toán yêu cầu bảo toàn chính xác bit, kiểm thử bằng nhau chính xác là phù hợp. Nếu thuật toán chấp nhận sai số dấu phẩy động, nên dùng một tiêu chí gần đúng có lý do.

~~~typescript
function approximatelyEqual(
  a: number,
  b: number,
  absoluteTolerance: number,
  relativeTolerance: number
): boolean {
  if (a === b) return true;
  if (!Number.isFinite(a) || !Number.isFinite(b)) return false;
  return Math.abs(a - b) <=
    absoluteTolerance +
    relativeTolerance * Math.max(Math.abs(a), Math.abs(b));
}

console.log(approximatelyEqual(0.1 + 0.2, 0.3, 1e-12, 1e-12));
// true
~~~

Ở ví dụ này, `absoluteTolerance` hữu ích gần **0**, còn `relativeTolerance` phản ánh sai số theo **độ lớn** của giá trị. Những ngưỡng cụ thể cần gắn với đơn vị đo, độ lớn dữ liệu và mức sai số nghiệp vụ có thể chấp nhận. Không nên lấy `Number.EPSILON` làm ngưỡng mặc định cho mọi bài toán.

Quan hệ “xấp xỉ bằng nhau” với một dung sai thường **không có tính bắc cầu**; đừng dùng nó như một quan hệ tương đương toán học để thay thế toàn bộ các luật Monoid trong chứng minh.

### 10.1. Những trường hợp đặc biệt phải nêu rõ

~~~typescript
console.log(Number.NaN === Number.NaN); // false
console.log(Infinity === Infinity);     // true
console.log(Object.is(+0, -0));         // false
console.log(1 / +0);                    // Infinity
console.log(1 / -0);                    // -Infinity
~~~

**NaN**, **Infinity**, **-Infinity** và **số 0 có dấu** có thể làm các kiểm tra, thứ tự sắp xếp và phép gộp khác trực giác trên số thực hữu hạn. Chẳng hạn, `+0` và `-0` được coi là bằng nhau bởi `===`, nhưng có thể phân biệt qua `Object.is` hoặc phép chia lấy nghịch đảo.

Với phép cộng dấu phẩy động, việc xem `0` là **phần tử đơn vị hai phía** cũng cần xét chính xác kiểu bằng nhau và các giá trị đặc biệt được cho phép. Phép cộng với `+0` có thể làm thay đổi dấu của `-0` trong chế độ làm tròn thông thường, nên không giữ nguyên mọi đặc tính quan sát nếu coi dấu số 0 là quan trọng.

Một chính sách kiểm thử có thể yêu cầu: từ chối mọi giá trị không hữu hạn, kiểm tra `Number.isFinite`, quy định cách xử lý `-0`, hoặc mô tả riêng hành vi từng loại. Tránh để các trường hợp này vô tình lọt qua các giả thiết đại số.

### 10.2. Kiểm thử dựa trên tính chất (*property-based testing*)

Với một phép toán **thật sự kết hợp**, một tính chất phổ biến:

~~~typescript
// Với mọi a,b,c trong miền hợp lệ:
// op(op(a,b),c) === op(a,op(b,c))
~~~

Nếu thử điều này với `number` và `+`, test sẽ có phản ví dụ. Thay vì “chữa” test bằng dung sai tùy ý rồi tuyên bố luật kết hợp chính xác, hãy ghi rõ **tính chất mong muốn**:

1. **Đại số chính xác** cho kiểu dữ liệu và phép toán đáp ứng luật.
2. **Độ sai lệch bị chặn** cho thuật toán số gần đúng, với giả thiết về miền và điều kiện số học.
3. **Tính tái lập** cho thuật toán tổng hợp có thứ tự nhóm cố định.

Thử nghiệm cần bao phủ giá trị có độ lớn rất khác nhau, cặp số gần triệt tiêu, tập rỗng, giá trị rất nhỏ/rất lớn và đầu vào chứa số đặc biệt nếu hợp đồng API cho phép.

## 11. Bài toán thực tế: tính doanh thu cho một báo cáo phân tán

Giả sử hệ thống có nhiều giao dịch, trả hàng và điều chỉnh. Các worker tính tổng doanh thu từng ngày hoặc từng vùng rồi gộp thành báo cáo. Yêu cầu có thể là một trong ba kiểu:

| Yêu cầu sản phẩm | Thiết kế phù hợp | Lý do |
| --- | --- | --- |
| **Số tiền phải đúng theo đơn vị nhỏ nhất và quy định làm tròn** | Dùng số nguyên chính xác/decimal phù hợp nghiệp vụ | Bảo toàn phép cộng trong miền được định nghĩa |
| **Tổng thống kê đo đạc cần gần giá trị thực với sai số nhỏ** | Pairwise hoặc compensated summation; đặt ngưỡng sai số | Ưu tiên ổn định số theo đặc tính dữ liệu |
| **Phải lặp lại cho ra cùng bit trên một nền tảng được kiểm soát** | Cố định thứ tự nguồn và cây tổng hợp; cố định môi trường số học | Giảm sự phụ thuộc vào lịch hoàn tất của worker |

Nếu chọn `number` để cộng doanh thu rồi ngầm mặc định `merge(merge(A,B),C)` bằng `merge(A,merge(B,C))` cho mọi đầu vào, logic báo cáo có thể không ổn định ở những trường hợp cực trị. Điều này đặc biệt khó phát hiện nếu chỉ thử với các số nhỏ, dương và có độ lớn tương đương nhau.

Ngoài độ chính xác, còn cần xác định **đơn vị**, **cách làm tròn tại từng dòng hay cuối kỳ**, **cách hoàn tiền âm**, **quy tắc khử trùng giao dịch** và **thứ tự cập nhật**. Các quy tắc đó là vấn đề nghiệp vụ độc lập với số học floating-point; thay đổi biểu diễn số không tự giải quyết hết.

### 11.1. Khi cần tốc độ hơn độ chính xác bit

Trong mô phỏng khoa học, xử lý đồ họa, học máy hoặc tổng hợp telemetry, chấp nhận một mức sai số có thể là đánh đổi hợp lý để tận dụng GPU, vectorization và xử lý song song. Tuy nhiên, cần:

- Quy định **mức sai số chấp nhận** và cách đo nó trên dữ liệu đại diện.
- Theo dõi trường hợp **overflow/underflow** và giá trị không hữu hạn.
- Phân biệt **lỗi thuật toán**, **sai số làm tròn** và **sự khác nhau hợp lệ do thứ tự nhóm**.
- Ghi nhận cách tính và môi trường để giải thích khi kết quả không giống nhau tuyệt đối.

Đổi lại, nếu kết quả trực tiếp quyết định thanh toán, phân bổ quỹ hoặc đối soát, nên chọn một biểu diễn số và chính sách làm tròn có thể **giải trình**, thay vì dựa vào giả thiết cộng dấu phẩy động kết hợp.

## 12. Mối liên hệ với các nguyên tắc Functional Programming

Giới hạn của số thực trên máy **không phủ nhận** giá trị của hàm thuần hay lập trình hàm. Nó nhắc rằng **suy luận đại số chỉ hợp lệ khi phép toán cụ thể thỏa đúng luật cần sử dụng**.

**Hàm thuần:** Một hàm cộng `number` với hai đầu vào đã biết vẫn có thể là hàm thuần trong ngữ nghĩa và môi trường thực thi được xác định. Cùng đầu vào cho cùng kết quả và không gây tác dụng phụ. Nhưng **tính thuần không kéo theo tính kết hợp**; `(a+b)+c` và `a+(b+c)` là hai biểu thức khác nhau.

**Dữ liệu bất biến:** Một danh sách `readonly number[]` không bị sửa ngầm, giúp ta nắm rõ thứ tự và tập giá trị đầu vào. Tuy nhiên, bất biến **không ngăn mất độ chính xác do làm tròn**.

**Hàm bậc cao và hợp thành:** `map`, `fold`, `reduce` nhận hàm xử lý; vì thế ta có thể thử thuật toán tổng hợp khác nhau mà giữ giao diện xử lý dữ liệu. Nhưng nếu **thay cấu trúc fold bằng một phép gộp song song**, phải kiểm tra giả thiết của reducer.

**Đệ quy và lazy evaluation:** Gấp danh sách bằng đệ quy hoặc tính lười không thay đổi quy tắc số học binary64. Một phép gấp lười có thể thay **khi nào** phép tính được thực hiện và giữ lại bao nhiêu kết quả trung gian, nhưng không tự bảo đảm cộng chính xác.

**Functor/Monad:** Các cấu trúc này cung cấp luật để biến đổi/hợp thành phép tính trong ngữ cảnh, không “sửa” phép cộng floating-point thành kết hợp. Nếu nội dung trong `Maybe`, `Result` hoặc `IO` chứa các phép cộng có làm tròn, giới hạn số học vẫn tồn tại.

**Tác dụng phụ:** Việc giữ reducer thuần giúp việc thử nghiệm thay đổi cấu trúc tính toán an toàn hơn ở cấp *hiệu ứng*, nhưng đúng luật đại số là yêu cầu riêng ở cấp *giá trị*. Một reducer thuần vẫn có thể cho kết quả khác khi bị đổi nhóm.

## 13. Những ngộ nhận dễ dẫn tới lỗi

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Cộng số thực có tính kết hợp nên `number` cũng thế.” | Luật trên số thực chính xác không tự chuyển sang phép cộng đã làm tròn trên máy. |
| “Nếu reducer thuần thì gộp theo cây nào cũng giống nhau.” | Thuần và kết hợp là hai tính chất độc lập. |
| “Không đổi thứ tự phần tử thì kết quả chắc chắn giống nhau.” | Chỉ đổi dấu ngoặc cũng có thể làm tổng float khác nhau. |
| “`0.1 + 0.2` khác `0.3` là vì JavaScript tính sai.” | Đó là hệ quả của biểu diễn hữu hạn và làm tròn nhị phân; cần chọn kiểu hoặc dung sai thích hợp. |
| “`Number.EPSILON` là sai số tuyệt đối tối đa.” | Nó là khoảng cách giữa 1 và số biểu diễn kế tiếp, không phải ngưỡng áp dụng mọi độ lớn. |
| “Cứ dùng decimal là phép toán kết hợp tuyệt đối.” | Decimal có độ chính xác giới hạn vẫn có thể làm tròn trung gian. |
| “Kahan/Neumaier cho tổng đúng tuyệt đối với mọi input.” | Chúng có thể cải thiện độ chính xác nhưng không giải quyết mọi trường hợp overflow, dữ liệu mất chính xác và giá trị đặc biệt. |
| “Cố định thứ tự gộp làm tổng chính xác nhất.” | Cố định thứ tự giúp tái lập, còn độ chính xác cần đánh giá riêng. |
| “Dùng dung sai cho mọi property test là đã chứng minh associativity.” | Gần đúng không đồng nghĩa luật bằng nhau chính xác; phải nêu rõ hợp đồng sai số. |
| “Song song hóa tổng float luôn sai.” | Song song hóa vẫn hữu ích nếu hệ thống chấp nhận sai số và dùng phương pháp kiểm soát tính tái lập phù hợp. |

## 14. Thực hành có lời giải

### Bài 1 — Tìm phản ví dụ cho tính kết hợp

Cho `a = 1e16`, `b = -1e16`, `c = 1`. Tính hai biểu thức:

~~~typescript
const left = (a + b) + c;
const right = a + (b + c);
~~~

**Lời giải:** `left = 1`, `right = 0`. Trong nhóm phải, **`b + c` làm mất số 1 do làm tròn** trước khi cộng với `a`. Bất đẳng thức giữa hai kết quả là bằng chứng cộng binary64 không thỏa luật kết hợp phổ quát.

### Bài 2 — Có phải đổi dấu ngoặc là đổi thứ tự?

So sánh `(a + b) + c` và `a + (b + c)`. Chúng có hoán đổi phần tử hay không? Muốn đổi từ `a + b` sang `b + a` cần luật nào?

**Lời giải:** hai biểu thức đầu **giữ nguyên thứ tự a, b, c**, chỉ thay nhóm; cần **tính kết hợp** để khẳng định tương đương. Đổi `a + b` thành `b + a` cần **tính giao hoán**.

### Bài 3 — Chia khối và kết quả giảm

Dữ liệu `[1e16, -1e16, 1]`. Phương án A cộng tuần tự từ trái sang phải, phương án B cộng `[-1e16, 1]` trước, rồi cộng kết quả với `1e16`. Hãy cho kết quả và giải thích khả năng tác động của số lượng worker.

**Lời giải:** A cho **1**, B cho **0**. Số lượng worker, ranh giới khối và cây gộp có thể thay cách đặt dấu ngoặc; ở reducer float, điều đó có thể đổi kết quả. Cần thiết kế thứ tự/tính tái lập và ngưỡng sai số theo yêu cầu.

### Bài 4 — Chọn kiểu cho tiền tệ

Một đơn hàng có 3 dòng: 10,25; 2,99; 1,00 (cùng đơn vị tiền, hai chữ số sau dấu phẩy). Làm cách nào cộng chính xác nếu đơn vị nhỏ nhất bằng một phần trăm đơn vị tiền?

**Lời giải:** chuyển thành **1025, 299, 100** đơn vị nhỏ nhất, cộng số nguyên để được **1424**, tương đương **14,24** đơn vị tiền. Nên dùng `bigint` nếu cần số nguyên lớn chính xác; phải có quy tắc rõ ràng khi phát sinh phép chia, tỷ lệ hoặc thuế.

### Bài 5 — Đánh giá một phép kiểm thử

Một nhóm viết:

~~~typescript
const associative = (a: number, b: number, c: number) =>
  (a + b) + c === a + (b + c);
~~~

Vì sao phép kiểm thử này không thể luôn trả `true` với kiểu `number`? Có nên thay `===` bằng so sánh gần đúng để **chứng minh** phép cộng kết hợp?

**Lời giải:** các giá trị binary64 có làm tròn trung gian, nên có phản ví dụ `1e16, -1e16, 1`. Thay bằng dung sai chỉ có thể kiểm tra một **hợp đồng gần đúng** trong miền đầu vào đã mô tả, không chứng minh luật kết hợp chính xác. Cần định nghĩa miền, độ lớn, ngưỡng sai số và các giá trị đặc biệt.

### Bài 6 — Tối ưu tổng thống kê

Một dịch vụ cộng hàng triệu mẫu đo bằng `number`, chấp nhận sai số nhỏ nhưng cần tốc độ. Đề xuất hai cách cải thiện so với cộng tuần tự đơn giản, đồng thời nêu đánh đổi.

**Gợi ý lời giải:** **pairwise summation** có thể cải thiện độ ổn định số và phù hợp chia khối; **compensated summation** như Neumaier giúp giữ phần bị mất do làm tròn. Cả hai có chi phí khác nhau và không bảo đảm đúng tuyệt đối; phải thử trên bộ dữ liệu có chênh lệch độ lớn, triệt tiêu, overflow và so với tham chiếu có độ chính xác cao.

### Bài 7 — Một luật đúng nhưng vẫn cần điều kiện

Vì sao phép nối chuỗi có thể gộp theo cây mà vẫn ra đúng chuỗi, nhưng không được tùy ý đổi thứ tự các nhánh?

**Lời giải:** nối chuỗi **kết hợp**, nên `("ab" + "c")` bằng `("a" + "bc")`; nhưng không giao hoán, nên `"a" + "b"` khác `"b" + "a"`. Tính kết hợp bảo toàn kết quả khi đổi **dấu ngoặc**, không tự cho phép **hoán vị phần tử**.

## 15. Checklist trước khi dựa vào luật đại số

Trước khi chọn một reducer và dùng nó cho fold, scan, pipeline hoặc hệ phân tán, hãy tự hỏi:

1. **Kiểu giá trị thực tế là gì?** Số nguyên chính xác, `number` binary64, decimal độ chính xác giới hạn hay kiểu số có kiểm tra overflow?
2. **Phép toán có kết hợp trên đúng miền này không?** Đã xét dữ liệu cực lớn, cực nhỏ, triệt tiêu và giá trị đặc biệt chưa?
3. **Có yêu cầu giao hoán không?** Thuật toán chỉ đổi dấu ngoặc hay còn đảo thứ tự các phần tử?
4. **Seed có đúng là phần tử đơn vị theo quan hệ bằng nhau đang dùng không?** Có ngoại lệ với `-0`, `NaN` hoặc giá trị không hợp lệ không?
5. **Hợp đồng là chính xác, gần đúng hay tái lập theo bit?** Đã ghi rõ độ chấp nhận sai lệch và môi trường thực thi chưa?
6. **Có thể chọn thuật toán tổng hợp tốt hơn không?** Cộng số nguyên đơn vị nhỏ nhất, pairwise, compensated, decimal hay tham chiếu độ chính xác cao?
7. **Việc song song hóa có được phép thay cấu trúc cây không?** Nếu có, đã đo sai số và quy định cách giải thích chênh lệch giữa các lần chạy chưa?
8. **Reducer có thuần và dữ liệu có bất biến không?** Điều này bảo vệ việc suy luận về hiệu ứng nhưng không thay thế việc kiểm tra luật đại số.

**Luật kết hợp là một giả thiết có sức mạnh lớn, không phải đặc tính mặc nhiên của mọi toán tử cùng tên.** Trên số thực toán học, phép cộng và phép nhân kết hợp; trên số dấu phẩy động hữu hạn độ chính xác, làm tròn từng bước có thể làm thay đổi kết quả khi đổi nhóm. Hiểu giới hạn đó giúp áp dụng Functional Programming một cách chính xác hơn: dùng fold và scan đúng hợp đồng, gộp song song có kiểm soát, chọn biểu diễn số phù hợp và kiểm thử dựa trên những tính chất mà hệ thống thực sự bảo đảm.
