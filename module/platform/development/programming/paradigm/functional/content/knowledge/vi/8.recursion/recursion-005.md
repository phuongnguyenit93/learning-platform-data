# Đệ quy đuôi (tail recursion) và điều kiện tối ưu hóa lời gọi đuôi

## Mục tiêu học tập

Đệ quy là cách định nghĩa một phép tính thông qua những trường hợp nhỏ hơn của chính bài toán. Một hàm tính tổng từ `1` đến `n`, duyệt một danh sách liên kết hoặc xử lý cây có thể được viết rất gần với định nghĩa toán học. Nhưng mỗi lần gọi hàm thông thường có thể cần một **khung ngăn xếp (stack frame)** để lưu tham số, biến cục bộ và công việc sẽ thực hiện khi lời gọi con trả về. Khi độ sâu lớn, chương trình có thể gặp **stack overflow**, dù thuật toán đúng về mặt giá trị.

**Đệ quy đuôi (tail recursion)** là một dạng đệ quy trong đó **lời gọi đệ quy nằm ở vị trí đuôi (tail position)**: sau khi lời gọi đó trả về, hàm hiện tại không còn tính toán gì phải tiếp tục. Một compiler/runtime có thể tận dụng cấu trúc này để **loại bỏ hoặc tái sử dụng khung gọi**, gọi là **tail-call optimization (TCO)** hoặc **tail-call elimination (TCE)**. Tuy nhiên, **viết tail-recursive không tự bảo đảm TCO**. Đây là điểm rất quan trọng khi áp dụng lập trình hàm trong Java, TypeScript/JavaScript và những nền tảng khác.

Bài thuộc chương **Đệ quy** của module **FUNCTIONAL_PROGRAMMING**. Những nguyên tắc **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation và suy luận về hiệu ứng** đều ảnh hưởng đến việc chọn cách biểu diễn đệ quy an toàn. Mục tiêu là biết **khi nào nên biến đổi sang đệ quy đuôi, điều kiện nào giúp compiler tối ưu hóa và khi nào phải chuyển sang vòng lặp, trampoline hoặc cấu trúc dữ liệu khác**.

Sau bài này, bạn có thể:

1. Phân biệt **tail call**, **tail recursion**, **TCO/TCE** và **stack safety**.
2. Xác định lời gọi có nằm ở vị trí đuôi trong các biểu thức `return`, nhánh điều kiện, phép cộng, hàm bọc và `try/finally` hay không.
3. Theo dõi các **khung gọi và phép toán còn chờ** của đệ quy thông thường so với đệ quy đuôi.
4. Chuyển bài toán tính tổng/giai thừa từ đệ quy không đuôi sang dạng **accumulator** và chứng minh invariant.
5. Phân biệt **độ phức tạp thời gian** với **dung lượng stack**, bộ nhớ kết quả và các object trung gian.
6. Hiểu tại sao các runtime khác nhau có bảo đảm TCO khác nhau; không suy từ cú pháp sang đặc tính của JVM hoặc V8.
7. Nhận ra các trường hợp khó hoặc không thể tối ưu trực tiếp: công việc sau lời gọi, `finally`, mutual recursion, callback, `await` và continuation.
8. Dùng **trampoline** để biến lời gọi tiếp theo thành dữ liệu và chạy bằng một vòng lặp, thay vì dựa vào TCO.
9. Dùng **explicit worklist/stack** để duyệt cấu trúc phân nhánh sâu.
10. Hiểu cách đảo danh sách với accumulator và sự khác biệt giữa **không sửa input** với **không cấp phát bộ nhớ**.
11. Viết chương trình TypeScript ES2020 độc lập minh họa naive recursion, tail recursion, trampoline, list và cây sâu.
12. Thiết kế các phép kiểm thử trường hợp cơ sở, biên độ sâu, tính đúng, tính thuần và giới hạn hiệu năng.
13. Giải thích các đánh đổi giữa cách viết khai báo dễ hiểu và implementation bảo đảm stack safety.

> **Ngôn ngữ minh họa chính:** TypeScript biên dịch sang JavaScript ES2020. Ví dụ trong bài dùng `bigint` để tránh vấn đề tràn độ chính xác khi tính toán một số tổng/giai thừa; điều này **không** làm biến mất giới hạn stack. Phần đối chiếu có Java 17+, Kotlin, Scala, Python và Haskell ở mức mô hình ngôn ngữ. Những ví dụ “có thể stack overflow” được giải thích, **không chủ động chạy** trường hợp gây sập stack trong chương trình hoàn chỉnh. Những giả thuyết hiệu năng chỉ có thể xác nhận bằng đo thực tế.

## 1. Nhắc lại: đệ quy gồm trường hợp cơ sở và bước thu nhỏ

Một định nghĩa đệ quy cần:

- **Trường hợp cơ sở (base case):** có thể trả lời mà không gọi lại chính mình.
- **Bước đệ quy:** chuyển input sang bài toán nhỏ hơn.
- **Thước đo tiến triển:** bảo đảm tiến gần đến cơ sở, chẳng hạn `n` giảm dần, danh sách ngắn đi hoặc cây chuyển sang con.

Tính tổng các số nguyên từ `1` đến `n` với `n ≥ 0`:

\[
S(0)=0,\qquad S(n)=n+S(n-1)\quad(n>0).
\]

Mã TypeScript tương ứng:

```ts
function sumNonTail(n: number): bigint {
  if (n === 0) return 0n;
  return BigInt(n) + sumNonTail(n - 1);
}
```

Đây là **đệ quy hợp lệ về toán học** trên các số nguyên không âm, nhưng còn hai điều kiện kỹ thuật:

1. Caller phải validate `n` là số nguyên an toàn không âm.
2. Lời gọi `sumNonTail(n - 1)` phải được hoàn tất **trước khi phép cộng diễn ra**.

Điều kiện thứ hai chính là nơi xuất hiện **công việc còn chờ trên call stack**.

### 1.1. Vì sao đúng toán học chưa đủ?

Nếu `n` lớn, độ sâu lời gọi tăng tuyến tính. Ngay cả khi tổng có thể chứa trong `bigint`, ngăn xếp của runtime vẫn hữu hạn. Một thuật toán có thể **đúng trên miền toán học** nhưng không **an toàn cho mọi kích thước input được API cho phép**.

### 1.2. Điều kiện dừng phải được nêu rõ

```ts
sumNonTail(-1);
```

Nếu không validate, `-1, -2, -3, ...` không bao giờ đến `0`. Lỗi ở đây là **không tiến về base case**, khác với vấn đề tail recursion.

```ts
function validateCount(n: number): void {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError(
      "n phải là số nguyên an toàn không âm"
    );
  }
}
```

Trong ví dụ hoàn chỉnh, ta sẽ dùng guard này ở entry point trước khi tính toán.

## 2. Call stack: những phép toán còn chờ là gì?

Tưởng tượng gọi `sumNonTail(4)`:

```text
sumNonTail(4)
  → 4 + sumNonTail(3)
      → 3 + sumNonTail(2)
          → 2 + sumNonTail(1)
              → 1 + sumNonTail(0)
                  → 0
```

Khi đi sâu, ta có những phép cộng đang chờ:

```text
Frame sum(4): chờ cộng 4
Frame sum(3): chờ cộng 3
Frame sum(2): chờ cộng 2
Frame sum(1): chờ cộng 1
Frame sum(0): trả 0
```

Sau khi chạm base case, runtime lần lượt **quay ngược**:

```text
sum(0) = 0
sum(1) = 1 + 0 = 1
sum(2) = 2 + 1 = 3
sum(3) = 3 + 3 = 6
sum(4) = 4 + 6 = 10
```

### 2.1. Khung gọi lưu những gì?

Tùy ngôn ngữ, ABI và compiler, một lời gọi có thể cần:

- Địa chỉ để quay về.
- Tham số và biến cục bộ.
- Giá trị tạm dùng cho phép toán còn chờ.
- Thông tin liên quan exception handling, stack trace, debugging.
- Trạng thái của lời gọi cần tiếp tục sau khi hàm con kết thúc.

Không nên suy ra mỗi lần gọi luôn tốn **chính xác** một lượng byte cố định; JIT, tối ưu hóa, inlining và biểu diễn stack phụ thuộc runtime.

### 2.2. Sơ đồ khái niệm

```mermaid
flowchart TD
    A["sum(4): chờ +4"] --> B["sum(3): chờ +3"]
    B --> C["sum(2): chờ +2"]
    C --> D["sum(1): chờ +1"]
    D --> E["sum(0): trả 0"]
    E -.->|"unwind +1"| D
    D -.->|"unwind +2"| C
    C -.->|"unwind +3"| B
    B -.->|"unwind +4"| A
```

Ý tưởng của tail-call optimization là **không phải giữ các khung chờ kiểu này** khi lời gọi con đã là toàn bộ kết quả còn lại.

## 3. Tail position: vị trí đuôi được xác định thế nào?

Một lời gọi ở **vị trí đuôi** nếu **kết quả của nó được trả trực tiếp làm kết quả của nhánh/hàm hiện tại**, không cần phép tính tiếp theo trong activation hiện tại.

Ví dụ rõ:

```ts
function forward(x: number): number {
  return compute(x); // Tail call nếu không còn việc bắt buộc sau lời gọi.
}
```

`compute` không nhất thiết là `forward`. Đây là một **tail call**, chưa phải **tail recursion**.

Ví dụ tự gọi:

```ts
function countdown(n: number): number {
  if (n === 0) return 0;
  return countdown(n - 1);
}
```

Lời gọi `countdown(n - 1)` nằm ở đuôi. Hàm là **tail-recursive** theo cấu trúc mã.

### 3.1. Không đuôi: còn phép cộng

```ts
function badForTco(n: number): number {
  if (n === 0) return 0;
  return 1 + badForTco(n - 1);
}
```

Dù có chữ `return`, runtime vẫn phải làm phép `+ 1` **sau khi** lời gọi đệ quy trả về.

### 3.2. Không đuôi: nhân, so sánh hoặc bọc kết quả

```ts
return 2 * recurse(n - 1);          // Không tail.
return recurse(n - 1) + 0;          // Không tail, dù +0 không đổi giá trị.
return Number(recurse(n - 1));      // Không tail: phải chuyển kiểu.
return { value: recurse(n - 1) };   // Không tail: phải dựng object.
return Promise.resolve(recurse(n - 1)); // Cần bọc kết quả.
```

Compiler có thể **tối ưu một số biểu thức tương đương** tùy ngữ cảnh, nhưng người viết code không được mặc định `+0` hoặc wrapper luôn được loại bỏ.

### 3.3. Tail call trong các nhánh điều kiện

```ts
function choose(n: number): number {
  if (n === 0) return 0;

  if (n % 2 === 0) {
    return evenCase(n - 1);
  }

  return oddCase(n - 1);
}
```

Cả hai lời gọi ở vị trí đuôi trong nhánh của chúng. Điều kiện và phép trừ `n - 1` được tính **trước lời gọi**, nên không tạo công việc chờ sau khi callee trả về.

### 3.4. Nhánh điều kiện dạng biểu thức

```ts
return n === 0 ? acc : go(n - 1, acc + n);
```

`go(...)` ở đuôi của nhánh điều kiện. Tuy nhiên, cú pháp cụ thể cần được hiểu theo quy tắc đánh giá của **ngôn ngữ đang dùng** khi xét một TCO được chuẩn hóa; ví dụ ở đây giải thích ngữ nghĩa thuật toán.

### 3.5. Tail position không đồng nghĩa “dòng cuối cùng nhìn thấy”

Nếu một lời gọi nằm gần cuối hàm nhưng kết quả được gán rồi xử lý tiếp, nó **không** ở đuôi:

```ts
const result = recurse(n - 1);
audit(result);         // Công việc sau lời gọi.
return result;
```

Ngược lại, một nhánh `return recurse(...)` nằm giữa văn bản của hàm vẫn có thể ở đuôi **trong nhánh đó**.

## 4. Tail call, tail recursion và TCO/TCE là ba khái niệm khác nhau

| Thuật ngữ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tail call** | Có một lời gọi ở vị trí đuôi không? | `return helper(x)` |
| **Tail recursion** | Lời gọi ở vị trí đuôi có quay lại chính phép tính đệ quy không? | `return sumTail(n-1, acc+n)` |
| **Tail-call optimization (TCO)** | Compiler/runtime có tránh tăng stack frame cho tail call không? | Có thể tái sử dụng frame hoặc chuyển sang jump |
| **Tail-call elimination (TCE)** | Lời gọi ở đuôi có được biến đổi để không cần frame gọi mới không? | Có thể dùng vòng lặp nội bộ |
| **Stack safety** | Thuật toán có chịu được độ sâu yêu cầu trên runtime thực tế không? | Vòng lặp, trampoline hoặc TCO được bảo đảm |

### 4.1. Một hàm tail-recursive vẫn có thể tràn stack

```ts
function tailCount(n: number, acc = 0): number {
  if (n === 0) return acc;
  return tailCount(n - 1, acc + 1);
}
```

Đây là **tail recursion rõ ràng**, nhưng trên JavaScript runtime không có bảo đảm TCO, mỗi lời gọi vẫn có thể đẩy frame. Với `n` lớn, `RangeError: Maximum call stack size exceeded` có thể xảy ra.

### 4.2. Một hàm không đệ quy cũng có tail call

```ts
function convert(input: string): number {
  return parseCount(input);
}
```

Nếu compiler hỗ trợ, `parseCount` có thể là ứng viên cho tối ưu hóa lời gọi đuôi. Đây không phải tail recursion vì `convert` không gọi lại chính nó.

### 4.3. TCO không phải phép đổi thuật toán tự động

Một lời gọi **không ở vị trí đuôi** thường vẫn cần làm công việc khi callee trả về. Chỉ khi compiler áp dụng phép biến đổi mạnh hơn (ví dụ biến đổi continuation hoặc giải thuật) mới có thể loại việc giữ pending context. Không nên gọi tất cả những phép biến đổi phức tạp đó là “tự động TCO cho mọi đệ quy”.

## 5. Điều kiện cơ bản để một lời gọi có thể được tối ưu ở đuôi

Ở mức mô hình, những điều kiện cần xét:

1. **Callee là kết quả còn lại**: không có phép tính hậu xử lý bắt buộc.
2. **Các đối số đã được tính trước khi chuyển quyền điều khiển**.
3. **Không có tác vụ dọn dẹp phải thực hiện sau khi callee trả về** (ví dụ `finally` hoặc giải phóng resource).
4. **Chữ ký, calling convention và cơ chế runtime** cho phép thay frame/jump tương ứng.
5. **Ngôn ngữ/compiler/runtime thực sự cung cấp tối ưu hóa hoặc bảo đảm phù hợp**.
6. Đối với **đệ quy qua nhiều hàm**, compiler cần hỗ trợ tail calls vượt qua biên hàm, chứ không chỉ nhận diện self-recursion.
7. Với **đường gọi động, debugging, stack trace, exception semantics**, compiler phải giữ đúng những hành vi quan sát mà ngôn ngữ yêu cầu.

### 5.1. Điều kiện ở mã nguồn chưa đủ

Hai hàm cùng viết:

```ts
return loop(next, acc);
```

nhưng runtime A có thể biến thành jump, runtime B vẫn cấp stack frame. **Tính tail-recursive là thuộc tính của cách viết; độ sâu stack là thuộc tính của cách thực thi.**

### 5.2. Tail call không nhất thiết “miễn phí”

Ngay cả khi loại frame, vẫn có chi phí:

- Tính các đối số mới.
- Thực hiện logic của mỗi vòng.
- Cấp phát accumulator/closure/giá trị bất biến nếu thuật toán cần.
- Kiểm tra nhánh, exception và dữ liệu.

TCO chủ yếu giải quyết **khả năng tái sử dụng ngăn xếp lời gọi**, không tự giảm độ phức tạp thời gian.

## 6. Biến tính tổng sang đệ quy đuôi bằng accumulator

Định nghĩa không đuôi:

```ts
function sumNonTail(n: number): bigint {
  if (n === 0) return 0n;
  return BigInt(n) + sumNonTail(n - 1);
}
```

Ta đưa công việc “cộng `n`” **vào trước lời gọi** thông qua một tham số tích lũy:

```ts
function sumTail(
  n: number,
  acc: bigint = 0n
): bigint {
  if (n === 0) return acc;

  return sumTail(
    n - 1,
    acc + BigInt(n)
  );
}
```

Lời gọi `sumTail` là việc cuối. Nó không phải chờ kết quả từ callee để cộng tiếp.

### 6.1. Vết chạy cụ thể

```text
sumTail(4, 0)
  → sumTail(3, 4)
  → sumTail(2, 7)
  → sumTail(1, 9)
  → sumTail(0, 10)
  → 10
```

Không cần chuỗi phép cộng **sau khi đạt base case**, vì mỗi bước đã cập nhật accumulator.

### 6.2. Invariant giúp chứng minh đúng

Gọi `N` là giá trị ban đầu, còn `n` và `acc` là giá trị tại một bước. Ta muốn:

\[
acc+\sum_{i=1}^{n}i = \sum_{i=1}^{N}i.
\]

Tại đầu: `acc=0`, `n=N` nên hai vế bằng nhau.

Bước đệ quy chuyển:

\[
(n,acc)\rightarrow(n-1,acc+n).
\]

Khi đó:

\[
(acc+n)+\sum_{i=1}^{n-1}i
=acc+\sum_{i=1}^{n}i.
\]

Invariant được giữ. Khi `n=0`, `acc` chính là tổng yêu cầu.

### 6.3. Vì sao cần chứng minh thay vì chỉ so vài test?

Một phép chuyển accumulator dễ bị viết sai:

```ts
return sumTail(n - 1, acc + n - 1); // Sai: bỏ mất n.
```

Các test nhỏ có thể phát hiện, nhưng invariant giải thích **quy tắc tổng quát** giúp review đáng tin hơn. Property test và oracle độc lập vẫn cần để kiểm tra code.

## 7. Giai thừa: phép nhân cũng có thể tích lũy trước lời gọi

Định nghĩa giai thừa:

\[
0!=1,\qquad n!=n\cdot(n-1)!\quad(n>0).
\]

Không đuôi:

```ts
function factorialNonTail(n: number): bigint {
  if (n <= 1) return 1n;
  return BigInt(n) * factorialNonTail(n - 1);
}
```

Phép nhân phải đợi lời gọi con.

Đệ quy đuôi:

```ts
function factorialTail(
  n: number,
  acc: bigint = 1n
): bigint {
  if (n <= 1) return acc;
  return factorialTail(n - 1, acc * BigInt(n));
}
```

### 7.1. Trace `4!`

```text
factorialTail(4,1)
  → factorialTail(3,4)
  → factorialTail(2,12)
  → factorialTail(1,24)
  → 24
```

### 7.2. Invariant của accumulator

\[
acc \times n! = N!.
\]

Ban đầu: `acc=1`, `n=N`. Mỗi bước:

\[
(acc\cdot n)\times(n-1)! = acc\times n!.
\]

Ở `n=1`, trả `acc` đúng với kết quả. Với `n=0`, cũng trả `1` nếu entry accumulator được khởi tạo là `1n`.

### 7.3. Khi accumulator lớn, “O(1) stack” không phải “O(1) memory”

`bigint` chứa ngày càng nhiều chữ số khi `n!` tăng. Dù một runtime tối ưu tail call để dùng stack hằng số, **giá trị kết quả** vẫn có kích thước tăng, các phép nhân cũng tốn chi phí lớn hơn khi số ngày càng dài. Đừng báo tổng bộ nhớ O(1) cho bài toán tạo số nguyên rất lớn chỉ vì phần call stack được tối ưu.

### 7.4. Input `n` cũng cần được validate

Nếu `n` âm, không nguyên hoặc là `NaN`, hàm trên không tự có hợp đồng đúng. Viết entry wrapper kiểm tra `Number.isSafeInteger(n) && n >= 0` rồi mới gọi helper. Đệ quy đuôi không thay thế validation.

## 8. Tại sao đổi sang accumulator không phải lúc nào cũng giống cú pháp?

Phép nhân giai thừa và phép cộng tổng có tính **kết hợp** trên miền số học chính xác tương ứng, nên dễ chuyển công việc từ sau lời gọi sang trước lời gọi.

Với một phép toán không kết hợp, việc đổi vị trí có thể **thay đổi kết quả**.

### 8.1. Trừ không kết hợp

```text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
```

Nếu đệ quy ban đầu có cấu trúc **right fold**, đừng thay bằng left fold chỉ vì muốn tail-recursive mà không chứng minh semantics.

### 8.2. Một ví dụ dễ mắc lỗi

```ts
function subtractRight(
  values: readonly number[],
  index = 0
): number {
  if (index === values.length) return 0;
  return values[index]! - subtractRight(values, index + 1);
}
```

Với `[10,5,2]`, kết quả là `10-(5-(2-0))=7`. Một accumulator cập nhật `acc = acc - values[index]` từ `0` sẽ ra `-17`, **khác hoàn toàn**.

### 8.3. Những cách giữ semantics

Tùy cấu trúc:

- Đổi dữ liệu duyệt từ cuối về đầu rồi áp dụng phép biến đổi phù hợp.
- Dùng continuation/CPS để biểu diễn công việc còn chờ, sau đó dùng trampoline nếu cần stack safety.
- Dùng explicit stack lưu công việc và xử lý khi quay ngược.
- Dùng một thuật toán khác có cùng output đã chứng minh.
- Giữ non-tail recursion nếu độ sâu đã được ràng buộc nhỏ và code dễ hiểu.

**Đích không phải “mọi recursion phải tail”, mà là “implementation phải đúng và an toàn với workload”.**

## 9. Danh sách liên kết: `reverse` bằng accumulator

Một danh sách bất biến dạng:

```text
A → B → C → nil
```

Nếu muốn đảo thành:

```text
C → B → A → nil
```

một cách ngắn là **duyệt từng head và prepend vào accumulator**.

### 9.1. Mô hình dữ liệu bất biến

```ts
type List<T> =
  | Readonly<{ tag: "nil" }>
  | Readonly<{ tag: "cons"; head: T; tail: List<T> }>;
```

### 9.2. Hàm đảo ở đệ quy đuôi

```ts
function reverseTail<T>(
  remaining: List<T>,
  acc: List<T> = { tag: "nil" }
): List<T> {
  if (remaining.tag === "nil") return acc;

  return reverseTail(
    remaining.tail,
    { tag: "cons", head: remaining.head, tail: acc }
  );
}
```

Trace:

```text
remaining = A→B→C, acc = nil
remaining = B→C,   acc = A→nil
remaining = C,     acc = B→A→nil
remaining = nil,   acc = C→B→A→nil
return acc
```

### 9.3. Hai loại bộ nhớ cần phân biệt

- **Các nút kết quả:** cần O(n) nút mới vì phải có danh sách đảo bất biến.
- **Call stack:** O(n) nếu không được tối ưu; có thể O(1) stack nếu runtime thực hiện TCO phù hợp.

Đừng nhìn thấy accumulator rồi kết luận “thuật toán đảo danh sách chỉ dùng O(1) bộ nhớ tổng thể”.

### 9.4. Structural sharing và ownership

`reverseTail` không sửa bất kỳ nút nào của input. Nhưng kết quả mới chủ yếu chứa các nút mới (vì `tail` phải đổi hướng). Nếu phần tử `head` là object mutable, hai list vẫn có thể **chia sẻ reference phần tử**. Muốn bất biến sâu, phần tử cũng cần hợp đồng ownership/value thích hợp.

## 10. Đệ quy đuôi trên cây không tự biến thành một lời gọi đơn

Xét cây nhị phân:

```ts
type Tree<T> =
  | Readonly<{ tag: "empty" }>
  | Readonly<{
      tag: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;
```

Chiều cao:

```ts
function height<T>(root: Tree<T>): number {
  if (root.tag === "empty") return 0;

  return 1 + Math.max(
    height(root.left),
    height(root.right)
  );
}
```

Có **hai lời gọi đệ quy** và còn phép `Math.max`, `+1` sau khi chúng trả về. Đây là **đệ quy không đuôi**.

### 10.1. Vì sao chỉ sửa một `return` là không đủ?

```ts
return height(root.left) + height(root.right);
```

Vẫn không tail-recursive. Không những thế, nó còn tính **tổng kích thước/độ đo khác**, không phải chiều cao.

### 10.2. Cây phân nhánh cần nhớ việc còn lại

Để xử lý cả nhánh trái lẫn phải mà không dùng call stack, có thể dùng **explicit worklist**:

```text
worklist = [(root, depth=0)]

while worklist không rỗng:
  lấy một node
  nếu node rỗng: bỏ qua
  cập nhật maxDepth
  thêm con trái, con phải với depth+1
```

Cách này dùng bộ nhớ tường minh cho **những nhánh chưa xử lý**. Nó không làm mất bản chất cần quản lý công việc của cây phân nhánh, nhưng giúp tránh giới hạn ngăn xếp lời gọi của runtime.

### 10.3. Không đánh đồng stack safety và zero memory

Một DFS lặp với worklist dùng O(h) phần tử công việc trong nhiều mô hình cây nhị phân (với `h` là chiều cao), và có thể cần hơn tùy cách xếp việc/trạng thái. Nó tránh call stack sâu, nhưng vẫn sử dụng bộ nhớ heap cho worklist.

## 11. Khi nào tối ưu hóa lời gọi đuôi thật sự diễn ra?

Một implementation có thể biến:

```ts
function go(n: number, acc: number): number {
  if (n === 0) return acc;
  return go(n - 1, acc + n);
}
```

thành một vòng lặp nội bộ về mặt thuật toán:

```ts
function goLoop(n: number, acc: number): number {
  while (n !== 0) {
    acc = acc + n;
    n = n - 1;
  }
  return acc;
}
```

Đây là **mô hình minh họa** về phép tối ưu self-tail recursion, không khẳng định compiler TypeScript/V8 thực sự sinh code này.

### 11.1. Khung gọi có thể được tái sử dụng

Nếu phép biến đổi được áp dụng, mỗi bước chỉ cập nhật tham số/biến trạng thái rồi quay lại đầu hàm, không đẩy thêm stack frame. Khi đó:

\[
\text{call-stack space} = O(1)
\]

cho một quá trình lặp tuyến tính, với giả định không có nguồn sử dụng stack khác tăng theo số bước.

### 11.2. Công việc tính toán vẫn O(n)

Trong `sumTail`, mỗi bước cần cộng và giảm `n`, nên số bước vẫn O(n). Tail-call optimization **không tự làm O(n) thành O(log n)**.

### 11.3. Đừng đánh đồng với inlining

Inlining thay một lời gọi bằng nội dung callee trong những trường hợp compiler thấy phù hợp. Nó có thể cải thiện hiệu năng, nhưng không có nghĩa **mọi chuỗi tự gọi vô hạn** được biến thành vòng lặp stack-safe. TCO/TCE nhắm trực tiếp vào việc **không giữ frame caller khi đã ở đuôi**.

### 11.4. Debugging và stack traces

Việc bỏ các frame trung gian có thể khiến stack trace/khung debugger khác với recursion thông thường. Compiler và runtime phải cân bằng tối ưu với quy tắc stack traces/observability của ngôn ngữ và môi trường. Một số engine ưu tiên hỗ trợ công cụ gỡ lỗi hoặc không triển khai proper tail calls tổng quát.

## 12. Runtime và bảo đảm ngôn ngữ: phải phân biệt rõ

| Môi trường | Điều nên biết |
| --- | --- |
| **TypeScript → JavaScript** | TypeScript không tự bảo đảm biến mọi tail recursion thành loop; code sinh ra còn chịu giới hạn JS runtime |
| **ECMAScript** | Đã có quy tắc *proper tail calls* trong những điều kiện cú pháp/ngữ nghĩa nhất định, đặc biệt liên quan strict-mode code; triển khai giữa engines không đồng đều |
| **Node.js / V8** | Không dựa vào TCO tổng quát như một bảo đảm portable cho recursion sâu |
| **Java 17+ / JVM** | Không có bảo đảm chung rằng tail-recursive method được loại stack frame; `StackOverflowError` vẫn có thể xảy ra |
| **Kotlin/JVM** | `tailrec` áp dụng cho các trường hợp self-recursion đủ điều kiện và compiler có thể chuyển thành vòng lặp; không mặc định tối ưu mutual recursion |
| **Scala** | `@tailrec` giúp compiler kiểm tra và tối ưu self-recursion phù hợp; nếu không đáp ứng yêu cầu, có chẩn đoán biên dịch |
| **Python / CPython** | Không cung cấp TCO tổng quát; có giới hạn đệ quy, recursion sâu có thể gây `RecursionError` |
| **Haskell** | Cách đánh giá lazy/strict và biểu diễn thunk ảnh hưởng stack/heap; tail shape một mình không bảo đảm không có space leak |
| **C/C++ / Rust** | Compiler có thể tối ưu tail calls trong một số bối cảnh, nhưng không nên mặc định có bảo đảm chung cho mọi lời gọi |

### 12.1. “strict” của TypeScript không phải “strict mode” của ECMAScript

`strict: true` trong `tsconfig` bật một nhóm kiểm tra kiểu. `"use strict"` của JavaScript là chỉ thị ngữ nghĩa runtime liên quan đến nhiều quy tắc JS, trong đó có bối cảnh của proper tail calls. Hai khái niệm **không đồng nhất**.

Dù code JS ở strict mode, khả năng thực hiện proper tail calls còn phụ thuộc engine/phiên bản. Vì vậy **không dựa vào nó để xử lý danh sách sâu trên các môi trường JS hỗn hợp**.

### 12.2. Kotlin `tailrec` có giới hạn

Một hình minh họa:

```kotlin
tailrec fun sumTo(n: Int, acc: Long = 0L): Long =
    if (n == 0) acc
    else sumTo(n - 1, acc + n)
```

Hàm trên chỉ là ví dụ với tiền điều kiện `n ≥ 0`; không kiểm soát overflow `Long`. Compiler có thể chuyển self-tail recursion phù hợp thành vòng lặp. Một lời gọi đệ quy dưới phép nhân hoặc bên trong `try/finally` không đáp ứng trực tiếp điều kiện này.

### 12.3. Scala `@tailrec` kiểm tra được bằng compiler

```scala
import scala.annotation.tailrec

@tailrec
def sumTo(n: Int, acc: BigInt = BigInt(0)): BigInt =
  if (n == 0) acc
  else sumTo(n - 1, acc + BigInt(n))
```

Điểm lợi là **annotation biến mong đợi tối ưu thành một yêu cầu compiler có thể kiểm tra** cho trường hợp thích hợp. Cần vẫn validate input để tránh lặp mãi với `n < 0`.

### 12.4. Java thường cần vòng lặp hoặc trampoline khi độ sâu tùy ý

```java
static long sumTail(int n, long acc) {
    if (n == 0) return acc;
    return sumTail(n - 1, acc + n);
}
```

Dù vị trí đuôi rất rõ, một ứng dụng Java không nên coi phương thức này stack-safe trên độ sâu bất kỳ. Cách chắc chắn hơn:

```java
static long sumLoop(int n) {
    long acc = 0;
    for (int i = n; i > 0; i--) {
        acc = Math.addExact(acc, i);
    }
    return acc;
}
```

Đoạn Java dùng `long` với phép cộng exact, còn ví dụ TypeScript dùng `bigint`; phải thống nhất **miền số học và overflow semantics** nếu muốn so trực tiếp.

## 13. `try/finally`: dọn dẹp sau lời gọi cản trở frame elimination

Xem:

```ts
function recurseWithFinally(n: number): number {
  try {
    if (n === 0) return 0;
    return recurseWithFinally(n - 1);
  } finally {
    releaseResource();
  }
}
```

Dù có `return recurseWithFinally(...)`, khối `finally` **phải được thực hiện khi lời gọi hoàn tất/thoát**. Caller còn trách nhiệm dọn dẹp, vì vậy đây không phải ví dụ có thể mặc định **loại khung gọi** như self-tail recursion thuần.

### 13.1. Đừng “tối ưu” bằng cách bỏ `finally`

Nếu mã đang giữ lock, mở file hay quản lý transaction, bỏ `finally` để đạt tail position có thể gây mất an toàn. Cần **tái thiết kế quản lý resource** sao cho các nghĩa vụ dọn dẹp vẫn được thực hiện đúng, chẳng hạn xử lý theo vòng lặp với `try/finally` bao quanh **toàn bộ** thuật toán trong trường hợp có cùng semantics.

### 13.2. `try/catch` cũng cần xem ngữ nghĩa

Nếu caller bắt exception từ lời gọi con, nó vẫn có công việc khi callee ném lỗi. Khả năng tối ưu cụ thể phụ thuộc ngôn ngữ/compiler và nhánh exception. Một chữ `return` bên trong `try` **không đủ** để kết luận TCO chắc chắn xảy ra.

### 13.3. Resource safety quan trọng hơn tiết kiệm frame

Khi có I/O, transaction hoặc lock, hãy ưu tiên **đúng thứ tự mở/đóng resource, rollback và xử lý cancellation**. TCO chỉ là một khả năng tối ưu hóa sau khi semantics đã đúng.

## 14. Mutual recursion: lời gọi đuôi qua nhiều hàm

Hai hàm có thể gọi nhau:

```ts
function isEven(n: number): boolean {
  if (n === 0) return true;
  return isOdd(n - 1);
}

function isOdd(n: number): boolean {
  if (n === 0) return false;
  return isEven(n - 1);
}
```

Ở cả hai hàm, lời gọi sang hàm kia nằm ở **vị trí đuôi**. Đây là **mutual tail recursion**, không phải direct self-tail recursion.

### 14.1. Vì sao mutual recursion khó hơn?

Biến self-recursion thành vòng lặp trong một hàm thường đơn giản hơn việc tối ưu **các hàm khác nhau** với calling convention, closure environment hoặc cơ chế dispatch riêng.

Một compiler chỉ hỗ trợ self-tail recursion có thể tối ưu:

```text
go → go → go
```

mà không tự tối ưu:

```text
isEven → isOdd → isEven → ...
```

### 14.2. Mô hình thay thế bằng state machine

Ta có thể đưa “đang kiểm tra chẵn hay lẻ” thành trạng thái tường minh:

```ts
function isEvenIterative(n: number): boolean {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError("n phải không âm");
  }

  let remaining = n;
  let parityEven = true;

  while (remaining > 0) {
    parityEven = !parityEven;
    remaining--;
  }

  return parityEven;
}
```

Điều này tránh call stack, nhưng vẫn thực hiện O(n) bước. Dùng `n % 2 === 0` sẽ nhanh hơn nếu bài toán chỉ hỏi chẵn/lẻ; state machine ở đây chỉ để minh họa **chuyển mutual recursion thành một vòng lặp**.

## 15. Những gì TCO không bảo đảm về thuật toán

Trước khi học trampoline, cần nhận diện năm giới hạn:

1. **Không chứng minh termination:** hàm tail-recursive có thể lặp vô hạn nếu không tiến đến base case.
2. **Không sửa lỗi số học:** overflow, NaN hoặc precision vẫn xảy ra nếu số học sai.
3. **Không bảo đảm bộ nhớ heap hằng số:** accumulator, output, closure hay cache có thể tăng kích thước.
4. **Không tự giảm số bước:** thuật toán O(n²) có thể vẫn O(n²) dù mọi lời gọi ở đuôi.
5. **Không làm side effects an toàn:** một callback tail-recursive ghi DB vẫn có tác dụng phụ, retry và transaction vẫn phải thiết kế.

### 15.1. Tail recursion không đồng nghĩa pure function

```ts
let counter = 0;

function impureTail(n: number): number {
  if (n === 0) return counter;
  counter++;
  return impureTail(n - 1);
}
```

Hàm có dạng tail-recursive nhưng thay đổi `counter` toàn cục. Ngược lại, một phép tính pure có thể **không tail-recursive**, chẳng hạn `factorialNonTail` dùng input và trả giá trị xác định.

### 15.2. Dữ liệu bất biến và tail recursion có thể bổ sung nhau

Một accumulator là **giá trị được truyền tiếp**, không nhất thiết là biến mutable shared. Cập nhật từ `acc` sang `nextAcc` bằng đối số mới có thể tạo một state transition thuần. Nhưng trong JavaScript engine không tối ưu TCO, cách viết này vẫn có vấn đề stack khi input sâu.

### 15.3. Khi nào nên chọn vòng lặp?

Nếu chỉ cần biến đổi một chuỗi dài tuyến tính, runtime không bảo đảm TCO và không có yêu cầu bắt buộc về cú pháp đệ quy, một vòng `for/while` với accumulator cục bộ thường là giải pháp **đơn giản, stack-safe và dễ profile**.

**Thực hành:** đừng đánh giá một thiết kế chỉ dựa trên “có dùng recursion không”; hãy xét semantics, proof/invariants, giới hạn input và runtime thực tế.

## 16. Trampoline: biến “lời gọi tiếp theo” thành dữ liệu

Nếu runtime không bảo đảm TCO, ta có thể dùng **trampoline**. Ý tưởng:

1. Mỗi bước **không gọi ngay** bước tiếp theo theo kiểu đệ quy sâu.
2. Thay vào đó, nó trả một **mô tả việc cần làm tiếp** (thường là một thunk: hàm không đối số).
3. Một vòng lặp ở ngoài lần lượt **thực thi các bước** đến khi có kết quả cuối cùng.

Ta biến **control flow đệ quy** thành **dữ liệu mô tả bước** mà một interpreter nhỏ có thể xử lý.

### 16.1. Kiểu dữ liệu của một bước

```ts
type Bounce<T> =
  | Readonly<{ kind: "done"; value: T }>
  | Readonly<{ kind: "more"; next: () => Bounce<T> }>;

function done<T>(value: T): Bounce<T> {
  return { kind: "done", value };
}

function more<T>(next: () => Bounce<T>): Bounce<T> {
  return { kind: "more", next };
}
```

Đây là **sum type** gồm hai biến thể:

- `done(value)`: không còn bước nào.
- `more(thunk)`: còn một bước, nhưng **chưa gọi ngay**.

### 16.2. Interpreter chạy bằng vòng lặp

```ts
function runBounce<T>(initial: Bounce<T>): T {
  let step = initial;

  while (step.kind === "more") {
    step = step.next();
  }

  return step.value;
}
```

Vòng `while` mới là nơi lặp; mỗi lần gọi `step.next()` kết thúc và trả về một `Bounce` **trước** khi vòng sau chạy. Vì vậy không tạo chuỗi call stack sâu tuyến tính.

### 16.3. Viết tổng 1..n dưới dạng trampoline

```ts
function sumWithTrampoline(n: number): bigint {
  validateCount(n);

  function step(
    remaining: number,
    acc: bigint
  ): Bounce<bigint> {
    if (remaining === 0) {
      return done(acc);
    }

    return more(() =>
      step(remaining - 1, acc + BigInt(remaining))
    );
  }

  return runBounce(step(n, 0n));
}
```

Chú ý khác biệt quan trọng:

```ts
// Tạo THUNK, chưa gọi step ở thời điểm tạo:
return more(() => step(remaining - 1, nextAcc));

// Gọi NGAY step: vẫn là đệ quy trong quá trình dựng giá trị.
return step(remaining - 1, nextAcc);
```

### 16.4. Vết chạy

```text
runBounce( more(step(4,0)) )
  → gọi thunk: more(step(3,4))
  → gọi thunk: more(step(2,7))
  → gọi thunk: more(step(1,9))
  → gọi thunk: done(10)
  → return 10
```

Ở mọi thời điểm, interpreter chỉ cần giữ bước hiện tại; không cần giữ các frame `step(4)`, `step(3)`, `step(2)` chờ nhau.

### 16.5. Đánh đổi thực tế

- **Ưu:** stack-safe cho chuỗi tuyến tính ngay cả khi engine không hỗ trợ TCO, với điều kiện mỗi thunk kết thúc hữu hạn và trả bước tiếp.
- **Chi phí:** tạo closure và object `Bounce` qua nhiều bước; có thể tăng allocation/GC.
- **Giới hạn:** nếu thunk tự gọi sâu trước khi trả `Bounce`, nó **vẫn** có thể overflow.
- **Không phải phép màu:** input không kết thúc sẽ khiến `while` chạy không dừng; output/accumulator vẫn có thể dùng heap lớn.
- **Hiệu năng:** một vòng lặp trực tiếp thường ít abstraction và allocation hơn cho thuật toán tuyến tính đơn giản, nhưng phải đo trên workload thực nếu hiệu năng quan trọng.

## 17. Phân biệt trampoline với CPS và continuation

**Continuation** biểu diễn “còn phải làm gì với kết quả” dưới dạng hàm. Một phép tính không đuôi có thể được biến thành **continuation-passing style (CPS)**.

Giai thừa ở dạng CPS có ý tưởng:

```ts
function factorialCps(
  n: number,
  continuation: (value: bigint) => bigint
): bigint {
  if (n <= 1) return continuation(1n);

  return factorialCps(
    n - 1,
    value => continuation(BigInt(n) * value)
  );
}
```

Về mặt cấu trúc, lời gọi `factorialCps` là ở đuôi. Nhưng mỗi bước lại tạo một **continuation mới chứa công việc còn chờ**.

### 17.1. Vì sao CPS trực tiếp chưa chắc stack-safe?

Khi chạm base case:

```text
continuation_k(... continuation_3(continuation_2(...)))
```

Các continuation có thể gọi lồng nhau. Trong runtime không có TCO cho những lời gọi đó, vẫn có nguy cơ stack overflow khi “xả” continuation.

### 17.2. CPS + trampoline

Một hướng triển khai stack-safe là để continuation cũng trả **`Bounce`**, rồi interpreter `runBounce` điều phối việc gọi mà không lồng sâu. Điều này phức tạp hơn accumulator đơn giản, nhưng hữu ích khi có nhiều nhánh điều khiển, parser, interpreter hoặc xử lý thứ tự phép toán.

### 17.3. Chọn mức abstraction hợp lý

- Tổng/giai thừa tuyến tính: accumulator hoặc loop là đủ.
- Pipeline có nhiều tầng continuation: CPS/trampoline có thể giúp chuẩn hóa control flow.
- Cây phân nhánh sâu: explicit worklist/stack thường dễ thấy chi phí hơn.
- Một thư viện FP có `Eval`/trampoline đã được test có thể hữu ích, nhưng cần hiểu contract và hiệu năng.

Không tự dựng một framework CPS chỉ để thay vòng `for` nhỏ, trừ khi có lý do học thuật hoặc yêu cầu kiến trúc rõ.

## 18. Vòng lặp tường minh: stack safety không cần TCO

Đệ quy đuôi tuyến tính thường có thể được viết thành loop mà vẫn giữ một **accumulator cục bộ**.

```ts
function sumIterative(n: number): bigint {
  validateCount(n);

  let remaining = n;
  let acc = 0n;

  while (remaining > 0) {
    acc += BigInt(remaining);
    remaining--;
  }

  return acc;
}
```

### 18.1. Vì sao loop có thể giữ semantics của pure function?

Mặc dù có gán `acc = ...`, biến `acc` chỉ tồn tại trong lời gọi hiện tại; nó không làm thay đổi input, global state hay dữ liệu dùng chung. Với cùng `n` hợp lệ, hàm trả cùng giá trị và không gây hiệu ứng quan sát được qua API.

**Mutation cục bộ không bị đồng nhất với side effect bên ngoài**.

### 18.2. Chứng minh tương đương với accumulator

Mỗi vòng loop chuyển:

\[
(remaining,acc)\rightarrow(remaining-1,acc+remaining).
\]

Đây chính là phép chuyển trạng thái của `sumTail`. Nếu cùng điều kiện dừng và cùng chính sách số học, hai implementation có cùng invariant và cùng kết quả.

### 18.3. Loop thường là lựa chọn sản xuất tốt trên JS/JVM

Khi độ sâu có thể lên tới hàng trăm nghìn hoặc hàng triệu bước, muốn **bảo đảm** không dùng call stack tuyến tính, loop là lựa chọn rõ ràng trong TypeScript và Java. Trampoline có ích nếu muốn giữ giao diện từng bước dưới dạng hàm/dữ liệu, hoặc khi logic phức tạp hơn phép cộng thuần.

### 18.4. Không phải mọi thuật toán đều cần duyệt đủ n bước

Với tổng `1..n`, công thức:

\[
S(n)=\frac{n(n+1)}{2}
\]

cho phép tính nhanh hơn cả loop lẫn đệ quy. Khi dùng `bigint`:

```ts
function sumByFormula(n: number): bigint {
  validateCount(n);
  const bigN = BigInt(n);
  return bigN * (bigN + 1n) / 2n;
}
```

Học tail recursion là học **cấu trúc điều khiển và tối ưu stack**, không phải tìm ra thuật toán tốt nhất cho mọi bài. Luôn xét thuật toán có số bước ít hơn trước khi micro-optimize lời gọi.

## 19. Tail recursion có thể kết hợp với tối ưu thuật toán

Ví dụ lũy thừa `base^exponent`. Cách nhân tuyến tính với accumulator:

```ts
function powerLinearTail(
  base: bigint,
  exponent: number,
  acc: bigint = 1n
): bigint {
  if (exponent === 0) return acc;
  return powerLinearTail(
    base,
    exponent - 1,
    acc * base
  );
}
```

Số bước `O(exponent)`, chưa xét chi phí nhân bigint.

### 19.1. Lũy thừa nhanh bằng bình phương

Với `e ≥ 0`:

\[
b^{2k}=(b^2)^k,\qquad
b^{2k+1}=b\cdot(b^2)^k.
\]

Đệ quy đuôi với trạng thái `(base, exponent, acc)`:

```ts
function powerFastTail(
  base: bigint,
  exponent: number,
  acc: bigint = 1n
): bigint {
  if (exponent === 0) return acc;

  const nextAccumulator =
    exponent % 2 === 1 ? acc * base : acc;

  return powerFastTail(
    base * base,
    Math.floor(exponent / 2),
    nextAccumulator
  );
}
```

Số bước **`O(log exponent)`**, ít hơn tuyến tính. Tuy nhiên, kích thước số `bigint` có thể tăng nhanh, khiến thời gian nhân phụ thuộc độ dài số.

### 19.2. Invariant của lũy thừa nhanh

Giữ:

\[
acc\cdot base^{exponent}
=originalBase^{originalExponent}.
\]

Nếu exponent chẵn, thay `base` bằng `base²` và exponent bằng `e/2`.

Nếu exponent lẻ, nhân `acc` với `base` rồi dùng exponent `floor(e/2)`. Hai trường hợp giữ cùng tích.

### 19.3. Độ sâu nhỏ đôi khi làm recursion trực tiếp chấp nhận được

Với exponent là số nguyên an toàn JavaScript, vòng chia đôi cần số bước rất nhỏ (ít hơn vài chục bước cho miền number an toàn). Khi có **giới hạn chặt** được validate, self-tail recursion có thể thực tế dù không được TCO. Điều này khác với xử lý một danh sách có thể chứa hàng triệu phần tử.

### 19.4. Trường hợp `0^0`

Mẫu trả `1n` khi exponent bằng 0, kể cả base bằng 0. Đây là quy ước thường dùng trong lập trình cho **phần tử đơn vị của phép nhân**. Nếu miền toán của ứng dụng không cho `0^0`, phải validate và trả lỗi phù hợp; không âm thầm coi mọi miền có cùng quy ước.

## 20. Duyệt cấu trúc sâu bằng explicit worklist

Một cây nhị phân có một nhánh dài `100.000` nút có thể làm `height(root)` đệ quy không đuôi tràn stack. Không nên “sửa” bằng cách gọi lại chính hàm trong biểu thức `return` mà vẫn chờ hai kết quả.

### 20.1. Frame dữ liệu cho worklist

```ts
type Tree<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;

type WorkItem<T> = Readonly<{
  tree: Tree<T>;
  depth: number;
}>;
```

### 20.2. Thuật toán DFS bằng stack tường minh

```ts
function heightIterative<T>(root: Tree<T>): number {
  const pending: WorkItem<T>[] = [
    { tree: root, depth: 0 }
  ];

  let maxDepth = 0;

  while (pending.length > 0) {
    const current = pending.pop();

    if (current === undefined
        || current.tree.kind === "empty") {
      continue;
    }

    const nextDepth = current.depth + 1;
    maxDepth = Math.max(maxDepth, nextDepth);

    pending.push({
      tree: current.tree.left,
      depth: nextDepth
    });

    pending.push({
      tree: current.tree.right,
      depth: nextDepth
    });
  }

  return maxDepth;
}
```

### 20.3. Tính đúng

- Root không rỗng có độ sâu 1.
- Con của node ở độ sâu `d` có độ sâu `d+1`.
- Mỗi node thực được duyệt một lần khi cây không chia sẻ nhánh thành đồ thị DAG có lặp.
- `maxDepth` là độ sâu lớn nhất đã gặp.
- Khi worklist rỗng, mọi node có thể tới từ root đã được duyệt.

### 20.4. Khi cấu trúc không phải cây thuần

Nếu input là **đồ thị có chu trình** hoặc DAG chia sẻ node, việc duyệt không kiểm soát có thể xử lý lặp hoặc không dừng. Lúc đó cần:

- Tập `visited` theo identity/ID nếu bài toán chỉ cần duyệt mỗi node một lần.
- Quy tắc riêng khi tính **đường đi dài nhất** trên DAG hoặc đồ thị.
- Phát hiện chu trình nếu đầu vào không bảo đảm là cây.
- Cân nhắc giới hạn bộ nhớ worklist/visited.

Đừng áp dụng thuật toán chiều cao cây nhị phân trực tiếp cho một graph tùy ý rồi coi kết quả đúng.

### 20.5. Đệ quy đuôi trên một nhánh không đủ cho nhiều nhánh

```ts
function visit<T>(tree: Tree<T>): void {
  if (tree.kind === "empty") return;
  visit(tree.left);
  visit(tree.right);
}
```

Lời gọi `visit(tree.left)` **không ở đuôi** vì còn lời gọi right. Lời gọi `visit(tree.right)` ở cuối, nhưng điều đó **không làm cả thuật toán trở thành một chuỗi tail-call có thể loại mọi frame**. Explicit stack mô tả đúng việc quản lý các nhánh chưa xử lý.

## 21. Trường hợp bất đồng bộ và lazy evaluation

Recursion tương tác với thời gian đánh giá, Promise và hiệu ứng cần được xét riêng.

### 21.1. `async/await` không phải bảo đảm TCO

```ts
async function loadPages(page: number): Promise<number> {
  const count = await fetchCount(page);
  if (count === 0) return 0;
  return count + await loadPages(page + 1);
}
```

Phép `+` xảy ra sau `await` nên không là tail call đơn giản. Ngay cả khi viết:

```ts
return await loadPages(page + 1);
```

không nên suy từ cú pháp rằng **toàn bộ Promise/microtask chain và bộ nhớ** sẽ được tối ưu theo TCO. Còn cancellation, retry, concurrency, network timeout và giới hạn số trang.

### 21.2. Một vòng lặp async thường rõ hơn

```ts
async function loadAllPages(
  firstPage: number
): Promise<number> {
  let page = firstPage;
  let total = 0;

  while (true) {
    const count = await fetchCount(page);

    if (count === 0) return total;

    total += count;
    page++;
  }
}
```

Đây chỉ là **khung minh họa**; `fetchCount` thuộc shell và có I/O, không được định nghĩa trong pure core của chương trình thực hành. Production cần kiểm tra số trang tối đa, overflow, cancellation, retry/backoff và idempotency tùy API.

### 21.3. Lazy evaluation có thể tạo thunk lớn

Trong ngôn ngữ lazy như Haskell, một phép cập nhật accumulator có vẻ tail-recursive nhưng nếu tạo chuỗi biểu thức chưa buộc đánh giá, chương trình có thể tích lũy **thunk** trên heap.

Ví dụ thường gặp là dùng `foldl` lười với phép cộng và accumulator chưa được tính chặt. Dùng biến thể **strict fold** như `foldl'` khi phù hợp giúp tránh các thunk tích lũy cho nhiều bài toán strict aggregation.

**Tail position và strictness là hai trục khác nhau**: tránh khung gọi chưa đủ để bảo đảm không giữ heap lớn.

### 21.4. Short-circuit và recursion

Một hàm kiểm tra `exists` trên list có thể dừng ngay khi tìm thấy phần tử thỏa. Nếu callback predicate có side effect, số lần gọi phụ thuộc vị trí match và cách duyệt. Với thiết kế FP, giữ callback thuần sẽ giúp thay recursion bằng loop hay `some` mà không thay đổi hiệu ứng quan sát.

## 22. Độ phức tạp: tổng thời gian, stack và heap

So cùng bài toán tính tổng tuyến tính `1..n`, với phép cộng `bigint` giả định chi phí cơ bản để đơn giản hóa số bước:

| Implementation | Số bước | Call stack | Phân bổ bổ sung | Ghi chú |
| --- | --- | --- | --- | --- |
| Non-tail recursion | O(n) | O(n) nếu không có tối ưu đặc biệt | Frame phụ thuộc runtime | Còn phép cộng khi unwind |
| Tail recursion, không được TCO | O(n) | O(n) | Frame phụ thuộc runtime | Cú pháp tail không đủ |
| Tail recursion, **có TCO bảo đảm** | O(n) | O(1) cho chuỗi gọi | Accumulator và dữ liệu liên quan | Vẫn phải tính từng bước |
| Trampoline | O(n) bước | O(1) stack cho các thunk chỉ trả bước | O(n) allocations tổng cộng trong mẫu | GC và allocation đáng đo |
| Vòng lặp | O(n) | O(1) | Biến cục bộ | Thường đơn giản nhất |
| Công thức toán học | O(1) phép toán bigint cấp cao | O(1) | Kết quả số lớn | Chi phí số học bigint không thực sự O(1) bit operations |

### 22.1. Big-O “O(1) space” phải ghi rõ đang đo gì

Một hàm tổng `bigint` có thể tạo kết quả với số bit tăng theo `n`. Nói **O(1) call stack** chính xác hơn nói “O(1) memory tổng thể”.

Tương tự, đảo danh sách immutable luôn phải lưu danh sách mới O(n) nút; một hàm tail-recursive có TCO vẫn không thể biến **output O(n)** thành 0 byte.

### 22.2. Thời gian phân bổ không giống peak retained heap

Trong trampoline, mẫu có thể tạo O(n) thunk/object qua toàn quá trình, nhưng một interpreter lặp có thể chỉ giữ **một lượng nhỏ** bước còn sống tại một thời điểm nếu các closure cũ không bị giữ bởi nơi khác và GC hoạt động phù hợp.

Không được lấy “O(n) object allocations” suy thành “luôn giữ O(n) objects đồng thời”. Muốn kết luận peak heap cần profiler.

### 22.3. JIT và hằng số ẩn

Một vòng `while` có thể ít allocation hơn trampoline nhưng kết quả trên một engine/CPU cụ thể còn phụ thuộc inlining, object escape, GC và profiling. **Không bịa số `ns/op` hoặc lời hứa speedup**; phải đo.

### 22.4. Khi cần stack safety tuyệt đối theo hợp đồng

“Không tràn call stack khi xử lý sâu đến N=100.000” nên là **test cụ thể** trên runtime mục tiêu, hoặc dùng thuật toán có bảo đảm trực tiếp như loop/worklist. Một implementation tail-recursive không có TCO bảo đảm **không đáp ứng hợp đồng chỉ nhờ code review**.

## 23. Chương trình TypeScript ES2020 hoàn chỉnh

Chương trình `TailRecursionDemo.ts` minh họa:

- `sumNonTail` và `factorialNonTail` còn phép toán sau lời gọi.
- `sumTail` và `factorialTail` đã đưa việc vào accumulator, **nhưng chỉ kiểm tra n nhỏ** vì JS runtime không bảo đảm TCO.
- `sumIterative`, `sumByFormula` và `sumWithTrampoline` dùng được cho n lớn mà không cần stack tăng theo `n`.
- `powerFastTail` giảm số bước bằng bình phương liên tiếp.
- `List<T>` bất biến với `reverseTail` và `reverseIterative`, kiểm tra input không đổi.
- `Tree<T>` với `heightRecursive` cho cây nhỏ và `heightIterative` cho cây rất sâu.
- Bài kiểm tra giá trị dựa trên expected độc lập và property ở nhiều `n`.

Lưu tệp `TailRecursionDemo.ts`, biên dịch bằng TypeScript `strict: true` với `target` và `lib` ES2020 hoặc mới hơn; chạy JavaScript được tạo bằng Node.js hoặc môi trường JS tương thích.

```ts
// TailRecursionDemo.ts — TypeScript ES2020, no dependencies.

function check(condition: unknown, message: string): asserts condition {
  if (!condition) {
    throw new Error(message);
  }
}

function validateCount(n: number): void {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new RangeError(
      "n phải là số nguyên an toàn không âm"
    );
  }
}

// A. Phiên bản không đuôi: còn phép cộng khi unwind.
function sumNonTail(n: number): bigint {
  validateCount(n);

  function go(k: number): bigint {
    if (k === 0) return 0n;
    return BigInt(k) + go(k - 1);
  }

  return go(n);
}

// B. Đệ quy đuôi với accumulator; JS không bảo đảm TCO.
function sumTail(n: number): bigint {
  validateCount(n);

  function go(remaining: number, acc: bigint): bigint {
    if (remaining === 0) return acc;
    return go(remaining - 1, acc + BigInt(remaining));
  }

  return go(n, 0n);
}

// C. Vòng lặp trực tiếp: không dùng call stack tuyến tính.
function sumIterative(n: number): bigint {
  validateCount(n);

  let remaining = n;
  let acc = 0n;

  while (remaining > 0) {
    acc += BigInt(remaining);
    remaining--;
  }

  return acc;
}

// D. Công thức dùng oracle độc lập với vòng duyệt.
function sumByFormula(n: number): bigint {
  validateCount(n);
  const bigN = BigInt(n);
  return bigN * (bigN + 1n) / 2n;
}

function factorialNonTail(n: number): bigint {
  validateCount(n);

  function go(k: number): bigint {
    if (k <= 1) return 1n;
    return BigInt(k) * go(k - 1);
  }

  return go(n);
}

function factorialTail(n: number): bigint {
  validateCount(n);

  function go(k: number, acc: bigint): bigint {
    if (k <= 1) return acc;
    return go(k - 1, acc * BigInt(k));
  }

  return go(n, 1n);
}

function factorialIterative(n: number): bigint {
  validateCount(n);

  let acc = 1n;

  for (let k = 2; k <= n; k++) {
    acc *= BigInt(k);
  }

  return acc;
}

// Dữ liệu cho trampoline là một sum type rõ nhánh.
type Bounce<T> =
  | Readonly<{ kind: "done"; value: T }>
  | Readonly<{ kind: "more"; next: () => Bounce<T> }>;

function done<T>(value: T): Bounce<T> {
  return { kind: "done", value };
}

function more<T>(next: () => Bounce<T>): Bounce<T> {
  return { kind: "more", next };
}

function runBounce<T>(initial: Bounce<T>): T {
  let step = initial;

  while (step.kind === "more") {
    step = step.next();
  }

  return step.value;
}

// Không gọi step đệ quy NGAY khi tạo Bounce.
function sumWithTrampoline(n: number): bigint {
  validateCount(n);

  function step(
    remaining: number,
    acc: bigint
  ): Bounce<bigint> {
    if (remaining === 0) {
      return done(acc);
    }

    return more(() =>
      step(remaining - 1, acc + BigInt(remaining))
    );
  }

  return runBounce(step(n, 0n));
}

// Tối ưu số bước, khác với tối ưu stack.
function powerFastTail(
  base: bigint,
  exponent: number
): bigint {
  validateCount(exponent);

  function go(
    currentBase: bigint,
    e: number,
    acc: bigint
  ): bigint {
    if (e === 0) return acc;

    const nextAcc = e % 2 === 1
      ? acc * currentBase
      : acc;

    return go(
      currentBase * currentBase,
      Math.floor(e / 2),
      nextAcc
    );
  }

  return go(base, exponent, 1n);
}

// Danh sách bất biến theo cấu trúc.
type PList<T> =
  | Readonly<{ kind: "nil" }>
  | Readonly<{
      kind: "cons";
      head: T;
      tail: PList<T>;
    }>;

function fromArray<T>(values: readonly T[]): PList<T> {
  let output: PList<T> = { kind: "nil" };

  // reverse chỉ sửa bản sao tạm, không sửa input.
  for (const value of [...values].reverse()) {
    output = {
      kind: "cons",
      head: value,
      tail: output
    };
  }

  return output;
}

function toArray<T>(list: PList<T>): T[] {
  const result: T[] = [];
  let current: PList<T> = list;

  while (current.kind === "cons") {
    result.push(current.head);
    current = current.tail;
  }

  return result;
}

function reverseTail<T>(
  remaining: PList<T>,
  acc: PList<T> = { kind: "nil" }
): PList<T> {
  if (remaining.kind === "nil") return acc;

  return reverseTail(
    remaining.tail,
    { kind: "cons", head: remaining.head, tail: acc }
  );
}

function reverseIterative<T>(
  input: PList<T>
): PList<T> {
  let current: PList<T> = input;
  let result: PList<T> = { kind: "nil" };

  while (current.kind === "cons") {
    result = {
      kind: "cons",
      head: current.head,
      tail: result
    };

    current = current.tail;
  }

  return result;
}

// Cây phân nhánh, không tail-recursive khi tính chiều cao.
type Tree<T> =
  | Readonly<{ kind: "empty" }>
  | Readonly<{
      kind: "node";
      value: T;
      left: Tree<T>;
      right: Tree<T>;
    }>;

function heightRecursive<T>(root: Tree<T>): number {
  if (root.kind === "empty") return 0;

  return 1 + Math.max(
    heightRecursive(root.left),
    heightRecursive(root.right)
  );
}

type WorkItem<T> = Readonly<{
  tree: Tree<T>;
  depth: number;
}>;

function heightIterative<T>(root: Tree<T>): number {
  const pending: WorkItem<T>[] = [
    { tree: root, depth: 0 }
  ];

  let maxDepth = 0;

  while (pending.length > 0) {
    const current = pending.pop();

    if (current === undefined
        || current.tree.kind === "empty") {
      continue;
    }

    const nextDepth = current.depth + 1;
    maxDepth = Math.max(maxDepth, nextDepth);

    pending.push({
      tree: current.tree.left,
      depth: nextDepth
    });

    pending.push({
      tree: current.tree.right,
      depth: nextDepth
    });
  }

  return maxDepth;
}

function runDemo(): void {
  // Không đưa n rất lớn vào sumNonTail/sumTail ở JS.
  const smallCounts = [0, 1, 2, 3, 4, 10, 50, 100];

  for (const n of smallCounts) {
    const expected = sumByFormula(n);

    check(
      sumNonTail(n) === expected,
      "Non-tail sum sai ở n=" + n
    );

    check(
      sumTail(n) === expected,
      "Tail sum sai ở n=" + n
    );

    check(
      sumIterative(n) === expected,
      "Loop sum sai ở n=" + n
    );

    check(
      sumWithTrampoline(n) === expected,
      "Trampoline sum sai ở n=" + n
    );
  }

  // n lớn nhưng không dùng chuỗi call stack sâu.
  const large = 100_000;
  const expectedLarge = 5_000_050_000n;

  check(
    sumByFormula(large) === expectedLarge,
    "Oracle tổng lớn sai"
  );

  check(
    sumIterative(large) === expectedLarge,
    "Vòng lặp tổng lớn sai"
  );

  check(
    sumWithTrampoline(large) === expectedLarge,
    "Trampoline tổng lớn sai"
  );

  const smallFactorials = [0, 1, 2, 3, 4, 5, 10, 12];

  for (const n of smallFactorials) {
    const expected = factorialIterative(n);

    check(factorialNonTail(n) === expected,
      "Giai thừa non-tail sai ở " + n);

    check(factorialTail(n) === expected,
      "Giai thừa tail sai ở " + n);
  }

  check(factorialTail(12) === 479_001_600n,
    "12! sai theo oracle tính sẵn");

  check(powerFastTail(2n, 20) === 1_048_576n,
    "Lũy thừa nhanh sai");
  check(powerFastTail(7n, 0) === 1n,
    "Mũ 0 phải là đơn vị");

  // Kiểm tra list cũ không đổi khi đảo.
  const original = fromArray([1, 2, 3, 4]);
  const tailReversed = reverseTail(original);
  const loopReversed = reverseIterative(original);

  check(
    toArray(original).join(",") === "1,2,3,4",
    "Input list bị thay đổi"
  );

  check(
    toArray(tailReversed).join(",") === "4,3,2,1",
    "Đảo list bằng tail recursion sai"
  );

  check(
    toArray(loopReversed).join(",") === "4,3,2,1",
    "Đảo list bằng loop sai"
  );

  // List sâu: không gọi reverseTail vì JS không hứa TCO.
  const largeValues = Array.from(
    { length: 100_000 },
    (_, index) => index
  );

  const largeList = fromArray(largeValues);
  const largeReversed = reverseIterative(largeList);

  check(
    largeReversed.kind === "cons"
      && largeReversed.head === 99_999,
    "Đảo list sâu sai"
  );

  check(
    largeList.kind === "cons"
      && largeList.head === 0,
    "List gốc sâu đã bị sửa"
  );

  // Cây nhỏ: so hai cách tính chiều cao.
  const empty: Tree<number> = { kind: "empty" };
  const tiny: Tree<number> = {
    kind: "node",
    value: 1,
    left: {
      kind: "node",
      value: 2,
      left: empty,
      right: empty
    },
    right: empty
  };

  check(heightRecursive(tiny) === 2,
    "Chiều cao đệ quy sai");
  check(heightIterative(tiny) === 2,
    "Chiều cao worklist sai");

  // Cây lệch rất sâu: chỉ dùng thuật toán lặp.
  let deep: Tree<number> = empty;

  for (let i = 0; i < 100_000; i++) {
    deep = {
      kind: "node",
      value: i,
      left: deep,
      right: empty
    };
  }

  check(heightIterative(deep) === 100_000,
    "Worklist không xử lý được cây sâu");

  let rejected = false;

  try {
    sumIterative(-1);
  } catch (error: unknown) {
    rejected = error instanceof RangeError;
  }

  check(rejected, "Phải từ chối input âm");

  console.log(
    "PASS: tail recursion, trampoline, list, tree and invariants"
  );
  console.log(
    "sum(100000): " + sumWithTrampoline(large)
  );
  console.log(
    "factorial(12): " + factorialTail(12)
  );
  console.log(
    "reverse small: " + toArray(tailReversed).join(",")
  );
  console.log(
    "height(deep tree): " + heightIterative(deep)
  );
}

runDemo();
```

### 23.1. Chạy chương trình

Một cách biên dịch:

```bash
tsc --strict --target ES2020 --lib ES2020,DOM TailRecursionDemo.ts
node TailRecursionDemo.js
```

Lệnh giả định bạn đã cài TypeScript compiler (`tsc`) và Node.js có hỗ trợ ES2020/`BigInt`. `DOM` trong `--lib` cho phép TypeScript nhận kiểu của `console` trong môi trường không khai báo `@types/node`; khi dùng project Node chuẩn có `@types/node`, cấu hình `lib` có thể khác.

Đầu ra kỳ vọng:

```text
PASS: tail recursion, trampoline, list, tree and invariants
sum(100000): 5000050000
factorial(12): 479001600
reverse small: 4,3,2,1
height(deep tree): 100000
```

### 23.2. Điều mã minh họa đã kiểm tra

- `sumNonTail` và `sumTail` cho cùng giá trị trên **miền nhỏ** và đúng oracle công thức.
- `sumWithTrampoline` xử lý `n=100.000` **không cần chuỗi lời gọi lồng sâu**.
- `sumIterative` cho cùng kết quả trên `n=100.000`.
- Giai thừa dạng đuôi và không đuôi đồng nhất ở n nhỏ; `12!` đúng `479001600n`.
- Lũy thừa nhanh dùng O(log exponent) bước theo quy tắc chia đôi.
- `reverseTail` và `reverseIterative` giữ input list bất biến.
- `reverseIterative` xử lý list dài mà không cần TCO.
- `heightRecursive` đúng trên cây nhỏ; `heightIterative` xử lý cây lệch sâu.
- Guard từ chối `n` âm trước khi thực hiện một phép lặp không dừng.

### 23.3. Điều mã **không** chứng minh

- Không chứng minh V8/Node đã hoặc chưa tối ưu một tail call cụ thể. Demo **tránh** gọi đệ quy trực tiếp với n lớn.
- Không cho biết giới hạn stack chính xác là 10.000, 100.000 hay một ngưỡng khác; giới hạn phụ thuộc engine và cấu hình.
- Không đo heap/GC/CPU hay tốc độ của trampoline so với loop.
- Không deep-freeze mọi giá trị trong `PList` hay `Tree`; kiểu `Readonly` chỉ giúp static checking.
- Không xử lý graph có chu trình, stack cancellation, resource limits hoặc async I/O.
- Các phép tính `bigint` bảo toàn giá trị số học nguyên nhưng chi phí toán học không phải hằng số theo số bit.
- Chương trình minh họa sự phù hợp của **kiểu kết quả và thuật toán**, chưa phải bằng chứng production stack safety cho mọi cấu trúc ngoài các miền đã kiểm tra.

## 24. Kiểm thử đúng đắn và stack safety có mục tiêu

Một bộ test đệ quy tốt cần hỏi **cả giá trị lẫn tài nguyên**.

### 24.1. Trường hợp cơ sở

| Hàm | Input | Expected |
| --- | --- | --- |
| Tổng | `0` | `0n` |
| Tổng | `1` | `1n` |
| Giai thừa | `0` | `1n` |
| Giai thừa | `1` | `1n` |
| Lũy thừa | exponent = `0` | `1n` theo quy ước bài |
| Đảo list | list rỗng | list rỗng |
| Đảo list | một node | một node cùng giá trị |
| Chiều cao cây | empty | `0` |
| Chiều cao cây | một leaf | `1` |

### 24.2. Bước quy nạp

Kiểm tra `sum(n) = sum(n - 1) + n` khi `n > 0` và input trong miền hợp lệ.

Kiểm tra `factorial(n) = n × factorial(n - 1)` khi `n > 0`.

Kiểm tra `reverse(reverse(xs))` có cùng dãy giá trị với `xs`. Không cần cùng reference identity; chỉ so nội dung.

### 24.3. Differential testing và oracle độc lập

```text
expected = n(n+1)/2
sumNonTail(n) == expected  (n nhỏ)
sumTail(n) == expected     (n nhỏ)
sumIterative(n) == expected
sumTrampoline(n) == expected
```

Nếu chỉ so `sumTail` với `sumNonTail`, hai implementation có thể **cùng chứa bug**. Công thức độc lập tăng khả năng phát hiện sai sót.

### 24.4. Kiểm tra độ sâu

- Với direct recursion, chỉ test `n` trong **ngưỡng an toàn đã xác định**; không làm test suite crash vô ích.
- Với trampoline/loop, test các độ sâu đại diện (ví dụ `n=100.000`), đồng thời theo dõi thời gian và heap.
- Với cây, test cây cân bằng và cây lệch sâu; thuật toán phải xét hình dạng, không chỉ số node.
- Để khẳng định một **compiler có TCO bảo đảm**, cần dựa vào tài liệu/ngữ nghĩa compiler và, nếu có, annotation kiểm tra; không suy từ một lần test không tràn stack.

### 24.5. Ca âm và termination

- `n=-1`, `NaN`, `Infinity`, số thập phân và số vượt `Number.MAX_SAFE_INTEGER` phải bị từ chối nếu entry contract yêu cầu số nguyên an toàn không âm.
- Một danh sách có chu trình nếu implementation cho phép phải được phát hiện hoặc bị từ chối.
- Với async pagination, cần giới hạn số trang, timeout/cancellation và backoff để tránh lặp mãi.

### 24.6. Property không sửa input

Dùng object đã freeze hoặc lưu snapshot, gọi hàm rồi kiểm tra input còn nguyên. Trong một ứng dụng thực, kiểm tra nested mutable values và aliases theo ranh giới sở hữu; `readonly` không đủ làm bằng chứng runtime.

### 24.7. Mutation testing

Các mutation đáng thử:

- `n - 1` thành `n + 1`.
- Base case từ `n === 0` thành `n === 1`.
- `acc + n` thành `acc + n - 1`.
- `more(() => step(...))` thành một lời gọi đệ quy ngay.
- Bỏ một nhánh con khi duyệt cây.
- Đảo thứ tự xây linked list sai trong `reverseTail`.

Test nên phát hiện hành vi sai, không chỉ xác nhận hàm có tên “tail”.

## 25. Những nhầm lẫn thường gặp

1. **“Có chữ `return` trước lời gọi là tail recursion.”** Sai nếu còn phép cộng/nhân/wrapper sau lời gọi.
2. **“Tail recursion chắc chắn dùng O(1) stack trên mọi runtime.”** Sai: cần TCO được thực thi.
3. **“TCO và tail recursion là cùng một thứ.”** Không: một bên thuộc cấu trúc chương trình, một bên là tối ưu runtime/compiler.
4. **“Chỉ tự gọi mới là tail call.”** Không: lời gọi sang hàm khác cũng có thể ở đuôi.
5. **“Mutual recursion sẽ được tối ưu giống self-recursion.”** Không bảo đảm; phụ thuộc compiler.
6. **“TypeScript strict bảo đảm proper tail calls.”** Không: kiểm tra kiểu và JS runtime khác nhau.
7. **“Có strict mode JavaScript thì mọi engine đều có TCO.”** Không thể dựa vào bảo đảm triển khai portable như vậy.
8. **“JVM luôn tối ưu tail recursion.”** Không có bảo đảm chung của Java/JVM.
9. **“`@tailrec` trong Scala chỉ là comment.”** Không: nó là yêu cầu compiler kiểm tra đối với trường hợp phù hợp.
10. **“Kotlin `tailrec` tối ưu mọi call chain.”** Không: các điều kiện self-tail recursion phải đáp ứng.
11. **“Python tự chuyển đệ quy đuôi thành vòng lặp.”** CPython không hỗ trợ TCO chung.
12. **“Tail recursion tự sửa được vòng lặp vô hạn.”** Không: input phải tiến đến base case.
13. **“Tail recursion tự tránh overflow số học.”** Không: policy số học vẫn cần kiểm tra.
14. **“Accumulator luôn giữ đúng semantics.”** Sai khi đổi thứ tự phép toán không kết hợp.
15. **“Giai thừa chuyển sang tail thì kết quả lớn không tốn bộ nhớ.”** Sai: `bigint` có kích thước tăng.
16. **“Tail recursive reverse dùng O(1) bộ nhớ tổng thể.”** Không: output list bất biến cần O(n) node.
17. **“Mutation local trong loop làm hàm impure.”** Không nếu không có hiệu ứng quan sát ngoài.
18. **“Một hàm pure bắt buộc phải tail-recursive.”** Không: purity và tail position độc lập.
19. **“TCO biến O(n) thành O(1) thời gian.”** Không: chủ yếu tiết kiệm call stack.
20. **“Càng nhiều tham số accumulator thì càng nhanh.”** Không: cần xét code, dữ liệu và cost.
21. **“CPS trực tiếp luôn stack-safe.”** Không: continuation có thể tự lồng sâu khi được gọi.
22. **“Trampoline không cần vòng lặp.”** Thường cần một interpreter lặp ở ngoài.
23. **“Thunk trong trampoline có thể gọi đệ quy ngay mà vẫn an toàn.”** Không: phải trì hoãn bước tiếp theo và trả control cho interpreter.
24. **“Trampoline không cấp phát object.”** Mẫu dùng `Bounce`/closure có allocation.
25. **“O(n) allocations nghĩa là O(n) objects luôn sống đồng thời.”** Không nhất thiết; retained heap khác total allocations.
26. **“Trong `try/finally`, `return recurse()` chắc chắn được TCO.”** Không: `finally` còn trách nhiệm sau lời gọi.
27. **“Bỏ cleanup để đạt TCO là tối ưu tốt.”** Có thể gây resource leak hoặc sai semantics.
28. **“`return await recurse()` bảo đảm tail-call elimination.”** Không thể suy ra bảo đảm chung cho Promise chain.
29. **“Lazy language chỉ cần tail syntax là không có space leak.”** Sai: thunk/strictness vẫn ảnh hưởng heap.
30. **“Hai lời gọi trên cây đều ở đuôi vì xuất hiện trong một return.”** Không: còn phép gộp và nhiều nhánh.
31. **“Cây sâu nên tiếp tục đệ quy vì cây có nhiều node.”** Cần xét chiều cao và runtime; cây lệch nguy hiểm.
32. **“Explicit worklist là zero memory.”** Không: nó chuyển công việc sang heap.
33. **“Duyệt cây và duyệt graph có chu trình là một bài toán.”** Không: graph cần xử lý visited/cycle.
34. **“TCO bảo đảm mọi recursion vô hạn không tốn tài nguyên.”** Không: vẫn tốn CPU và có thể heap tăng.
35. **“TCO làm mọi stack trace giữ đủ các frame như cũ.”** Có thể thay đổi cách debugger thấy frame.
36. **“Benchmark vòng đệ quy một lần là đủ.”** Không: warmup/JIT/GC/input rất quan trọng.
37. **“Một test n=1000 pass chứng minh stack-safe với n=10^9.”** Không: còn giới hạn thời gian và tài nguyên.
38. **“Không cần validate n vì TypeScript đã khai `number`.”** Không: `number` có âm, thập phân, NaN, vô cực.
39. **“Một hàm đệ quy đuôi với side effect tự trở thành pure.”** Không: còn global/I/O.
40. **“Dùng nhiều tính năng FP hơn luôn cho thiết kế tốt hơn.”** Không: cần so độ rõ, correctness và workload.

## 26. Bài tập thực hành

**Bài 1 — Nhận diện vị trí đuôi.** Xác định lời gọi nào tail: `return f(x)`, `return f(x)+1`, `return 2*f(x)`, `return f(g(x))`. Giải thích riêng `f` và `g` ở biểu thức cuối.

**Bài 2 — Trace stack.** Viết các phép toán còn chờ khi tính `sumNonTail(4)`. Tại sao phải unwind trước khi có kết quả cuối?

**Bài 3 — Chuyển accumulator.** Từ `sum(n)=n+sum(n-1)`, viết `sumTail(n,acc)`. Tính vết chạy cho `n=4`.

**Bài 4 — Chứng minh.** Dùng invariant `acc + Σ(1..n) = Σ(1..N)` để chứng minh `sumTail` giữ tổng.

**Bài 5 — Giai thừa.** Viết `factorialTail(5,1n)`, liệt kê từng cặp `(n,acc)` và expected cuối.

**Bài 6 — Số học.** Vì sao dùng `bigint` cho giai thừa không giải quyết nguy cơ stack overflow? Vì sao không được gọi memory toàn phần O(1)?

**Bài 7 — Luật phép toán.** Với `[10,5,2]`, tính right fold phép trừ và left fold bắt đầu từ 0. Vì sao đổi sang accumulator theo thứ tự khác có thể sai?

**Bài 8 — List.** Với `A→B→C`, viết vết chạy `reverseTail`, chỉ ra số node mới và lý do input giữ nguyên.

**Bài 9 — Cây.** Giải thích vì sao `return 1+Math.max(height(left),height(right))` không tail-recursive. Đề xuất thuật toán stack-safe cho cây sâu.

**Bài 10 — Tail call vs tail recursion.** Một hàm `format(x) { return stringify(x); }` có tail call không? Có recursion không?

**Bài 11 — Điều kiện TCO.** Nêu bốn yếu tố ngoài dòng `return recurse(...)` ảnh hưởng việc compiler có tối ưu lời gọi đuôi hay không.

**Bài 12 — Runtime.** Nêu một môi trường có annotation/keyword cho self-tail recursion và một môi trường không bảo đảm TCO chung. Điều đó ảnh hưởng quyết định code thế nào?

**Bài 13 — `try/finally`.** Vì sao `return recurse(...)` bên trong `try` với `finally` cleanup không bảo đảm khung gọi được bỏ?

**Bài 14 — Mutual recursion.** Viết `isEven`/`isOdd` gọi nhau ở đuôi. Chuyển thành một vòng lặp với trạng thái tường minh.

**Bài 15 — Trampoline.** Viết union `Bounce<T>` và `runBounce`. Vì sao `more(() => step(...))` khác với gọi `step(...)` ngay?

**Bài 16 — CPS.** Giải thích vì sao chuyển phép nhân còn chờ thành continuation chưa tự động bảo đảm stack safety.

**Bài 17 — Loop equivalence.** Chuyển `sumTail(n,acc)` thành `while`. Nêu invariant và phạm vi của local mutation.

**Bài 18 — Công thức.** Tính tổng `1..100_000` bằng công thức `n(n+1)/2`; so độ phức tạp số bước với loop/trampoline.

**Bài 19 — Lũy thừa nhanh.** Viết state transition của `powerFastTail` cho base 2, exponent 13. Giải thích vì sao số bước giảm theo log.

**Bài 20 — Kiểm thử.** Đề xuất oracle độc lập, base cases, property và ca input âm cho các hàm tổng/giai thừa.

**Bài 21 — Trampoline memory.** Vì sao O(n) thunk allocations không nhất thiết tương đương O(n) peak live objects? Cần đo gì?

**Bài 22 — Async.** Với một hàm gọi API theo trang, đề xuất vòng lặp `async` có termination, cancellation/timeout và giới hạn số trang. Vì sao `return await recurse(...)` chưa đủ để kết luận stack-safe?

**Bài 23 — Lazy evaluation.** Tail-recursive fold trong ngôn ngữ lazy có thể vẫn tích lũy gì? Khi nào cần strict fold?

**Bài 24 — Định nghĩa stack safety.** Viết một yêu cầu kiểm thử cụ thể cho hàm duyệt cây sâu mà không dựa vào bảo đảm TCO trên JavaScript.

**Bài 25 — Bài tổng hợp.** Dịch vụ xử lý một log có 2 triệu sự kiện, mỗi sự kiện biến đổi một trạng thái bất biến. So sánh direct recursion, tail recursion không TCO, trampoline, loop với mutable accumulator cục bộ và persistent reducer. Chọn thiết kế có bằng chứng phù hợp và nêu rủi ro.

### Gợi ý đáp án

- **Bài 1:** `f(x)` ở đuôi; `f(x)+1` và `2*f(x)` không; trong `f(g(x))`, `g(x)` không ở đuôi vì `f` còn chạy, còn `f(...)` có thể là tail call.
- **Bài 2:** Chờ cộng lần lượt `4,3,2,1`; base case trả `0` rồi unwind `1→3→6→10`.
- **Bài 3:** `if(n===0)return acc;return sumTail(n-1,acc+BigInt(n))`; `(4,0)→(3,4)→(2,7)→(1,9)→(0,10)`.
- **Bài 4:** Mỗi bước thay `acc` thành `acc+n` và `n` thành `n-1`, giữ `acc+sum(1..n)`; ở n=0, trả acc bằng tổng gốc.
- **Bài 5:** `(5,1)→(4,5)→(3,20)→(2,60)→(1,120)`, kết quả `120n`.
- **Bài 6:** `bigint` chỉ giữ số nguyên chính xác; call stack vẫn tăng nếu runtime không TCO. Kích thước số giai thừa tăng theo n.
- **Bài 7:** Right fold `10-(5-(2-0))=7`, left fold từ 0 là `((0-10)-5)-2=-17`; phép trừ không kết hợp.
- **Bài 8:** Acc lần lượt là `nil`, `A→nil`, `B→A→nil`, `C→B→A→nil`; có 3 nút mới, các nút gốc không sửa.
- **Bài 9:** Có phép `Math.max` và `+1` sau hai lời gọi; dùng DFS worklist tường minh lưu node/depth để không cần call stack sâu.
- **Bài 10:** Có một tail call sang `stringify` nếu trả trực tiếp; không có recursion vì hàm không gọi lại chính nó.
- **Bài 11:** Ngữ nghĩa `finally`/exception cleanup, calling convention, mutual recursion, stack traces/debugging, compiler/runtime support.
- **Bài 12:** Kotlin `tailrec` hoặc Scala `@tailrec`; Java 17/Node không có bảo đảm TCO tổng quát. Với input sâu, dùng loop/trampoline.
- **Bài 13:** `finally` còn công việc cleanup sau khi callee kết thúc, nên không được giả định frame caller đã có thể bỏ.
- **Bài 14:** `isEven(n)→isOdd(n-1)`, `isOdd(n)→isEven(n-1)`; loop giảm remaining và lật cờ parity.
- **Bài 15:** `Bounce=Done(value)|More(thunk)`; interpreter gọi thunk từng lượt. Nếu gọi đệ quy ngay, stack vẫn tăng trước khi trả bước.
- **Bài 16:** Continuation lồng nhau có thể tạo chuỗi gọi sâu lúc thực thi; cần trampoline/loop hoặc runtime TCO phù hợp.
- **Bài 17:** `while(n>0){acc+=BigInt(n);n--}`; invariant giữ tổng còn lại + acc. Mutation chỉ nằm trong local state.
- **Bài 18:** `100000×100001/2=5.000.050.000`; công thức O(1) phép toán cấp cao, loop/trampoline O(n) bước (chi phí số học bigint còn phụ thuộc số bit).
- **Bài 19:** `(2,13,1)→(4,6,2)→(16,3,2)→(256,1,32)→(65536,0,8192)`; mỗi bước chia exponent khoảng một nửa.
- **Bài 20:** Oracle công thức tổng/giai thừa tính tay cho n nhỏ, base 0/1, invariant/pairwise equivalence và input âm/NaN bị từ chối.
- **Bài 21:** Thunk cũ có thể không còn reachable sau một lượt interpreter; đo allocation rate, live heap/peak heap, GC và CPU.
- **Bài 22:** `while` với `await fetchPage(page)`, điều kiện hết dữ liệu, giới hạn page, timeout/cancellation; promise chain không có bảo đảm TCO.
- **Bài 23:** Có thể tích lũy thunk/biểu thức chưa đánh giá trên heap; strict fold như `foldl'` hữu ích cho phép gộp strict.
- **Bài 24:** Ví dụ: xử lý cây một nhánh 100.000 node trên runtime mục tiêu, đúng chiều cao, không throw stack overflow, trong memory/time budget đã định; dùng worklist.
- **Bài 25:** Direct và tail recursion không TCO có nguy cơ tràn stack; trampoline stack-safe nhưng cấp phát thunk; loop với local accumulator thường đơn giản, có thể dùng persistent reducer nếu cần snapshots/rollback. Test correctness, resource use, failure/retry và đo trên workload thật.

## 27. Hướng dẫn lựa chọn và quyết định thiết kế

Sau khi hiểu kỹ thuật, hãy chọn implementation bằng câu hỏi thực tế:

| Câu hỏi | Hướng chọn |
| --- | --- |
| Độ sâu có giới hạn nhỏ và đã validate? | Recursion trực tiếp có thể dễ đọc và đủ an toàn |
| Một lời gọi tự gọi ở đuôi và compiler có bảo đảm TCO? | Tail recursion phù hợp; dùng annotation nếu ngôn ngữ hỗ trợ |
| JS/JVM xử lý một chuỗi tuyến tính rất sâu? | Ưu tiên loop hoặc trampoline đã test |
| Có nhiều nhánh cây hoặc đồ thị? | Explicit worklist, có cycle handling nếu là graph |
| Cần giữ trạng thái từng bước để undo/replay? | Pure reducer/persistent versions, kèm retention policy |
| Cần CPS/interpreter/parser có control flow phức tạp? | Trampoline hoặc abstraction Eval/continuation có kiểm chứng |
| Có tài nguyên cần cleanup sau lời gọi? | Thiết kế resource safety trước, đừng giả định `finally` được TCO |
| Có Promise/network/cancellation? | Async loop, retry/idempotency policy ở shell |
| Có vấn đề thời gian xử lý? | Tối ưu thuật toán trước, đo stack/heap/CPU sau |

### 27.1. Checklist review trước khi gọi một hàm là stack-safe

- [ ] Base case đầy đủ trên toàn miền input đã công bố.
- [ ] Mỗi nhánh đệ quy giảm thước đo tiến triển.
- [ ] Đã xác định mọi lời gọi ở đuôi hay còn phép toán sau lời gọi.
- [ ] Nếu dựa vào TCO, runtime/compiler có **bảo đảm** cho trường hợp đó.
- [ ] Nếu không dựa vào TCO, đã chọn loop/trampoline/worklist tương ứng.
- [ ] Đã phân biệt call-stack space với output/heap/closures.
- [ ] Đã kiểm tra số học, overflow, giá trị âm/NaN và độ sâu.
- [ ] Đã test ca cơ sở, ranh giới, dữ liệu sâu và không sửa input.
- [ ] Đã xem xét `try/finally`, I/O, async cancellation và semantics lỗi.
- [ ] Nếu ảnh hưởng production, đã đo hiệu năng và tài nguyên trên workload đại diện.

### 27.2. Mẫu ghi nhận quyết định

```text
Bài toán:
Giới hạn kích thước/độ sâu:
Runtime/compiler:
Có bảo đảm TCO hay không:
Chính sách số học và lỗi:
Các phương án đã xét:
Oracle và property tests:
Kết quả test độ sâu:
Đo CPU/GC/heap/latency:
Phương án chọn:
Điều kiện cần đánh giá lại:
```

Giữ bằng chứng cho quyết định có giá trị hơn một tuyên bố chung rằng “đệ quy đuôi luôn là tối ưu”.

## Kết luận

**Đệ quy đuôi là một hình dạng của chương trình; tối ưu hóa lời gọi đuôi là một khả năng của compiler/runtime.** Khi một lời gọi đệ quy ở vị trí đuôi, hàm hiện tại không còn phép toán phải thực hiện sau khi callee trả về. Điều đó **tạo điều kiện** để runtime tái sử dụng hoặc loại bỏ frame, nhưng **không bảo đảm** stack O(1) trên TypeScript/JavaScript, Java hay mọi ngôn ngữ khác.

Biến đổi sang **accumulator** giúp chuyển công việc còn chờ thành trạng thái truyền tiếp. Để giữ tính đúng, cần chứng minh invariant và chú ý thứ tự phép toán, nhất là với các phép không kết hợp. Khi runtime không có TCO chắc chắn, **trampoline** và **vòng lặp/worklist tường minh** cung cấp con đường thực tế để xử lý input sâu; chúng có các đánh đổi về allocation, bộ nhớ và khả năng đọc. Với cây phân nhánh, lazy evaluation, Promise hoặc tài nguyên cần cleanup, cần xem xét thêm worklist, strictness và hiệu ứng hạ tầng.

Trong Functional Programming, mục tiêu không phải ép mọi thuật toán thành đệ quy, mà là **biểu diễn trạng thái và bước chuyển một cách rõ ràng, giữ phần lõi dễ kiểm thử, chọn cách thực thi phù hợp với ngôn ngữ và chứng minh được tính đúng cũng như giới hạn tài nguyên**.
