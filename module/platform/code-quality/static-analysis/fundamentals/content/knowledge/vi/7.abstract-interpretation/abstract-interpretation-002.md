# Miền cụ thể, miền trừu tượng và quan hệ giữa chúng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **miền cụ thể** (*concrete domain*) chứa các trạng thái/giá trị có thể xuất hiện khi chạy với **miền trừu tượng** (*abstract domain*) mô tả các trạng thái ấy bằng thông tin hữu hạn hoặc dễ tính toán hơn.
- Giải thích hai ánh xạ **trừu tượng hóa** `α` (*abstraction*) và **cụ thể hóa** `γ` (*concretization*), và phát biểu điều kiện **soundness**: mô hình trừu tượng không bỏ sót hành vi cụ thể nằm trong phạm vi phân tích đã cam kết.
- Dùng miền dấu (*sign domain*) và miền khoảng (*interval domain*) để tính xấp xỉ tập giá trị, thứ tự thông tin, phép hợp tại nhánh và phép chuyển trạng thái.
- Phân biệt **tính đúng đắn bảo thủ** (*soundness*) với **độ chính xác** (*precision*), nhận biết vì sao một cảnh báo có thể là *false positive* dù công cụ phân tích đúng theo mô hình.
- Liên hệ diễn giải trừu tượng với **CFG**, phân tích luồng dữ liệu, vòng lặp, cảnh báo nullness/overflow, bảo mật và công cụ Java trong IDE, build, CI.

Bài thuộc chương **Diễn giải trừu tượng** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun nghiên cứu phân tích tĩnh mã nguồn và bytecode Java: từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi, nguy cơ bảo mật, nhận diện cảnh báo sai và tích hợp công cụ vào quy trình phát triển. Hiểu đúng mối quan hệ giữa miền cụ thể và miền trừu tượng giúp trả lời hai câu hỏi quan trọng: **“Công cụ biết chắc điều gì?”** và **“Điều gì chỉ là khả năng do xấp xỉ?”**

## 1. Vì sao cần thay tập trạng thái thực bằng mô tả trừu tượng?

Xét phương thức Java:

```java
static int adjust(int input, boolean enabled) {
    int value = input;
    if (enabled) {
        value = value + 1;
    }
    return value;
}
```

Ngay đầu phương thức, `input` có thể nhận rất nhiều giá trị kiểu `int`; `enabled` có hai giá trị. Với chương trình có nhiều biến, vòng lặp, đối tượng heap, lời gọi thư viện và nhiều luồng, số trạng thái và đường đi có thể rất lớn. Việc liệt kê từng trường hợp chạy để suy ra mọi tính chất thường không khả thi.

Thay vì ghi nhớ chính xác mỗi giá trị, một công cụ có thể ghi:

- `input` **có thể âm, bằng 0 hoặc dương**;
- sau điều kiện `input > 0`, giá trị trên nhánh đúng **chắc chắn dương**;
- sau `value = 0`, giá trị `value` **chắc chắn bằng 0**;
- sau phép hợp hai nhánh, giá trị **thuộc một tập khả năng chung**.

Đó là tư tưởng của **abstract interpretation – diễn giải trừu tượng**: thay một miền trạng thái rất lớn bằng miền mô tả nhỏ hơn, rồi thực hiện phép tính trên các mô tả đó. Công cụ chấp nhận mất một phần chi tiết để có thể phân tích toàn chương trình hoặc phần lớn chương trình trong chi phí hợp lý.

> **Nguyên tắc:** Trừu tượng hóa là xấp xỉ có cấu trúc và có quan hệ với ngữ nghĩa chương trình. Nó không chỉ là đoán theo tên biến hoặc so khớp mẫu văn bản.

## 2. Miền cụ thể là gì?

**Miền cụ thể (*concrete domain*)** biểu diễn các trạng thái hoặc giá trị theo ngữ nghĩa thực của chương trình. Trong một mô hình đơn giản chỉ theo dõi số nguyên của biến `x`, ta có thể chọn:

\[
\mathbb Z=\{\ldots,-2,-1,0,1,2,\ldots\}.
\]

Nếu muốn mô tả **mọi giá trị có thể** của `x` ở một điểm chương trình, đối tượng phân tích không phải một số duy nhất mà là **một tập số**:

\[
C=\mathcal P(\mathbb Z),
\]

trong đó `\mathcal P` là *tập lũy thừa* (tập tất cả các tập con).

Ví dụ:

- `\{-2,0\}`: tại điểm đó chỉ có hai giá trị khả dĩ trong mô hình.
- `\{1,2,3\}`: một trong ba giá trị.
- `\mathbb Z`: mọi số nguyên đều có thể.
- `\varnothing`: không có giá trị/trạng thái nào đến được điểm đó.

Với chương trình có nhiều biến, mô hình cụ thể thường theo dõi cả **trạng thái**:

\[
\sigma:\mathrm{Var}\to\mathrm{Value},\qquad
\Sigma=\{\text{các trạng thái cụ thể phù hợp mô hình}\}.
\]

Khi đó miền cụ thể thường là `\mathcal P(\Sigma)`, chứ không chỉ `\mathcal P(\mathbb Z)`. Một trạng thái có thể ghi `x=2`, `y=5`, các đối tượng trên heap, trạng thái ngoại lệ, v.v. Tập trạng thái biểu diễn các lần chạy khác nhau có thể tới một vị trí.

### Miền cụ thể trong Java cần lưu ý gì?

Để dễ học, nhiều ví dụ trong bài dùng số nguyên toán học `\mathbb Z`. Nhưng Java `int` có giá trị trong khoảng từ `-2^{31}` đến `2^{31}-1` và phép toán số nguyên có quy tắc **tràn số**. Ngoài số nguyên còn có `null`, tham chiếu đối tượng, ngoại lệ, mảng, heap và hành vi thư viện.

Vì vậy, một mô hình thực tế phải nói rõ nó đang xấp xỉ **ngữ nghĩa nào**. Nếu dùng miền trên `\mathbb Z` để phân tích phép cộng Java `int` mà bỏ qua overflow, kết luận về dấu của kết quả có thể sai. Những ví dụ đại số dưới đây dùng `\mathbb Z` khi được chỉ rõ; những ví dụ Java chỉ khẳng định an toàn khi thao tác cụ thể phù hợp ngữ nghĩa Java.

## 3. Miền trừu tượng: thay giá trị bằng tính chất

**Miền trừu tượng (*abstract domain*)** là tập các mô tả đại diện cho những tập giá trị/trạng thái cụ thể. Mỗi phần tử trừu tượng trả lời một loại câu hỏi nhất định.

Chẳng hạn nếu ta chỉ quan tâm **dấu của số nguyên**, không cần biết `x=27` hay `x=140`: cả hai đều **dương**. Một miền dấu đơn giản nhưng đủ biểu diễn các tổ hợp dấu là:

\[
\mathrm{Signs}=\{-,0,+\},\qquad
A=\mathcal P(\mathrm{Signs}).
\]

Vì `Signs` có ba phần tử, miền trừu tượng này chỉ có `2^3=8` phần tử. Có thể đặt tên:

| Phần tử trừu tượng | Tập dấu | Ý nghĩa của giá trị cụ thể |
|---|---|---|
| `\bot` (*bottom*) | `\varnothing` | Không có giá trị khả dĩ |
| **NEG** | `\{-\}` | Chỉ số âm |
| **ZERO** | `\{0\}` | Chỉ số 0 |
| **POS** | `\{+\}` | Chỉ số dương |
| **NON_POS** | `\{-,0\}` | Số không dương (`x\le 0`) |
| **NON_NEG** | `\{0,+\}` | Số không âm (`x\ge 0`) |
| **NON_ZERO** | `\{-,+\}` | Số khác 0 |
| `\top` (*top*) | `\{-,0,+\}` | Chưa loại trừ dấu nào |

Trong bảng này, `\bot` và `\top` **không phải giá trị Java**. Chúng là ký hiệu của miền phân tích: `\bot` nghĩa là không có trạng thái được biểu diễn; `\top` nghĩa là mô hình chưa biết dấu nào bị loại trừ.

Ví dụ, ta có thể viết `x^\#=\mathrm{NON\_NEG}` để nói rằng **mô tả trừu tượng** của `x` là không âm. Ký hiệu `\#` thường dùng để phân biệt đối tượng trừu tượng với đối tượng cụ thể.

### Đừng nhầm “không biết” với “không có”

- `\top`: giá trị **có thể là bất kỳ số âm, số 0 hay số dương nào** trong miền này; không đồng nghĩa biến chưa khởi tạo.
- `\bot`: **không có trạng thái nào** trong tập đang mô tả; thường biểu thị vị trí không tới được hoặc nhánh đã bị điều kiện loại bỏ.
- `\mathrm{NON\_ZERO}`: có thể âm **hoặc** dương; không cam kết một giá trị cụ thể.

Để phát hiện biến chưa khởi tạo, công cụ có thể cần một miền riêng mô tả trạng thái khởi tạo; chỉ dùng miền dấu là chưa đủ.

## 4. Quan hệ giữa hai miền: hàm `α` và `γ`

Có hai phép ánh xạ cơ bản:

\[
\alpha:C\to A\qquad\text{(trừu tượng hóa)},
\]

\[
\gamma:A\to C\qquad\text{(cụ thể hóa)}.
\]

Với miền dấu trên `\mathbb Z`:

- **`\alpha(X)`** lấy **tập các dấu có mặt** trong tập số cụ thể `X`.
- **`\gamma(a)`** lấy **tất cả số nguyên có dấu nằm trong mô tả** `a`.

Ta định nghĩa:

\[
\mathrm{sgn}(n)=
\begin{cases}
- & n<0,\\
0 & n=0,\\
+ & n>0;
\end{cases}
\]

\[
\alpha(X)=\{\mathrm{sgn}(n)\mid n\in X\},
\qquad
\gamma(a)=\{n\in\mathbb Z\mid \mathrm{sgn}(n)\in a\}.
\]

Ví dụ:

| Tập giá trị cụ thể `X` | `\alpha(X)` | `\gamma(\alpha(X))` |
|---|---|---|
| `\{7\}` | POS | Tất cả số nguyên dương |
| `\{-2,0\}` | NON_POS | Tất cả số nguyên không dương |
| `\{-2,3\}` | NON_ZERO | Tất cả số nguyên khác 0 |
| `\{-5,0,8\}` | `\top` | Toàn bộ `\mathbb Z` |
| `\varnothing` | `\bot` | `\varnothing` |

Đáng chú ý: `\{-2,0\}` được trừu tượng thành NON_POS, nhưng khi cụ thể hóa lại ta nhận được **cả -1, -3, -100...**. Đây là các giá trị bổ sung do mô hình chỉ còn biết dấu, không còn nhớ chính xác hai giá trị ban đầu.

### Tính chất bao phủ (sound over-approximation)

Một mô hình trừu tượng **an toàn về bao phủ** khi mọi giá trị/trạng thái cụ thể cần phân tích nằm trong tập mà phần tử trừu tượng đại diện:

\[
X\subseteq\gamma(a).
\]

Đặc biệt, với hàm trừu tượng hóa của miền dấu:

\[
X\subseteq\gamma(\alpha(X)).
\]

Khi dùng lại thông tin trừu tượng, ta có thể nhận **thêm các giá trị chưa chắc đạt được**, nhưng không được làm rơi những giá trị thật thuộc mô hình đã cam kết. Đây là cơ sở để công cụ đưa ra các kết luận kiểu “chắc chắn không thể bằng 0”.

Ví dụ `a=\mathrm{NON\_ZERO}` nghĩa là mọi trạng thái tương ứng trong `\gamma(a)` có `x\ne 0`. Nếu biểu diễn trừu tượng là sound tại điểm chia, công cụ có thể loại trừ ngoại lệ chia cho 0 do riêng toán hạng ấy. Ngược lại, `a=\top` chỉ nói chưa loại trừ được số 0; **không chứng minh chương trình sẽ thực sự chia cho 0**.

## 5. Thứ tự độ chính xác, lattice, join và meet

Miền trừu tượng thường được trang bị **thứ tự bán phần** `\sqsubseteq`, ở đây biểu diễn quan hệ **mô tả chặt hơn hoặc bằng**:

\[
a\sqsubseteq b \iff a\subseteq b
\quad\text{(xem các phần tử như tập dấu).}
\]

Ví dụ:

\[
\bot\sqsubseteq\mathrm{NEG}\sqsubseteq\mathrm{NON\_POS}\sqsubseteq\top.
\]

`NEG` chính xác hơn `NON_POS` vì chỉ gồm một dấu; `NON_POS` chính xác hơn `\top` vì đã loại trừ dấu dương. Trong thứ tự này:

- `\bot` là phần tử nhỏ nhất.
- `\top` là phần tử lớn nhất.
- **Join** `a\sqcup b` là mô tả nhỏ nhất đủ bao phủ cả `a` và `b`.
- **Meet** `a\sqcap b` là phần thông tin chung khi giao hai ràng buộc.

Vì ta chọn miền dấu đúng bằng tập lũy thừa của ba dấu:

\[
a\sqcup b = a\cup b,\qquad
a\sqcap b = a\cap b.
\]

Ví dụ:

| Phép toán | Kết quả | Cách hiểu |
|---|---|---|
| `POS\sqcup ZERO` | NON_NEG | Kết quả có thể dương hoặc bằng 0 |
| `NEG\sqcup POS` | NON_ZERO | Có thể âm hoặc dương, loại trừ 0 |
| `NON_POS\sqcup POS` | `\top` | Cả ba dấu đều có thể xuất hiện |
| `NON_NEG\sqcap NON_POS` | ZERO | Ràng buộc vừa không âm vừa không dương |
| `NEG\sqcap POS` | `\bot` | Không số nguyên nào vừa âm vừa dương |

Sơ đồ Hasse của miền dấu, với mũi tên hướng từ phần tử ít chính xác hơn xuống phần tử chính xác hơn ngay bên dưới:

```mermaid
flowchart TB
    TOP["TOP {- , 0, +}"]
    NP["NON_POS {- , 0}"]
    NZ["NON_ZERO {- , +}"]
    NN["NON_NEG {0, +}"]
    NEG["NEG {-}"]
    ZERO["ZERO {0}"]
    POS["POS {+}"]
    BOT["BOTTOM {}"]

    TOP --> NP
    TOP --> NZ
    TOP --> NN
    NP --> NEG
    NP --> ZERO
    NZ --> NEG
    NZ --> POS
    NN --> ZERO
    NN --> POS
    NEG --> BOT
    ZERO --> BOT
    POS --> BOT
```

Mỗi cạnh biểu thị một quan hệ bao hàm tập dấu trực tiếp; tính chất `a\sqsubseteq b` là quan hệ đi **từ phần tử nhỏ lên phần tử lớn** theo thứ tự bán phần, dù mũi tên trong sơ đồ được vẽ từ TOP xuống BOTTOM để dễ quan sát.

### Điều gì xảy ra tại nơi hai nhánh hợp lại?

```java
static int select(boolean selected) {
    int value;
    if (selected) {
        value = -3;
    } else {
        value = 0;
    }
    return value;
}
```

Tại nhánh đúng, giá trị trừu tượng của `value` là NEG; tại nhánh sai là ZERO. Ở **điểm hợp lưu** (*join point*), công cụ phải bao phủ cả hai:

\[
\mathrm{NEG}\sqcup\mathrm{ZERO}=\mathrm{NON\_POS}.
\]

Sơ đồ luồng:

```text
                [selected ?]
               /            \
          true /              \ false
             v                v
       [value=-3]         [value=0]
          NEG                ZERO
             \                /
              \              /
               v            v
          [join: value=NON_POS]
                       |
                 [return value]
```

Sau join, công cụ **không còn nhớ `value` chỉ là -3 hoặc 0** nếu chỉ giữ phần tử NON_POS. Những số âm khác được xem là khả năng trừu tượng dù thực tế không thể xuất hiện ở ví dụ này.

## 6. Quan hệ Galois: mô tả chính xác ý nghĩa của `α` và `γ`

Trong nhiều thiết kế diễn giải trừu tượng, `\alpha` và `\gamma` lập thành một **kết nối Galois** (*Galois connection*). Với thứ tự `\subseteq` trên miền cụ thể và `\sqsubseteq` trên miền trừu tượng:

\[
\alpha(X)\sqsubseteq a
\quad\Longleftrightarrow\quad
X\subseteq\gamma(a).
\]

Diễn giải bằng lời:

- `\alpha(X)\sqsubseteq a`: phần tử `a` đủ rộng để bao gồm mô tả trừu tượng tốt nhất của `X`.
- `X\subseteq\gamma(a)`: toàn bộ giá trị cụ thể trong `X` được phần tử `a` bao phủ.

Trong miền dấu đã định nghĩa, mệnh đề hai chiều này **đúng**, không chỉ là cách ghi nhớ. Nó bảo đảm `\alpha(X)` là phần tử trừu tượng **nhỏ nhất theo thứ tự thông tin** vẫn biểu diễn được tất cả phần tử của `X`.

Từ đây suy ra tính chất:

\[
X\subseteq\gamma(\alpha(X)),
\qquad
\alpha(\gamma(a))\sqsubseteq a.
\]

Với **chính miền dấu tám phần tử** ở bài này, còn có `\alpha(\gamma(a))=a` cho mọi `a`; tuy nhiên không nên mặc định mọi thiết kế miền trừu tượng đều có đẳng thức đó. Có những cách biểu diễn dư thừa hoặc miền khác dùng quan hệ Galois mà điều kiện tổng quát chỉ là `\sqsubseteq`.

> Không phải mọi công cụ đều viết hoặc tính `\alpha` và `\gamma` như hai hàm hiển thị trong mã. Đây là **mô hình toán học** để giải thích và kiểm tra tính đúng đắn của việc xấp xỉ.

## 7. Không chỉ trừu tượng hóa dữ liệu: còn phải trừu tượng hóa phép toán

Để phân tích chương trình, công cụ cần biết **lệnh có thể thay đổi trạng thái trừu tượng như thế nào**. Với một phép biến đổi cụ thể `f` và phiên bản trừu tượng `f^\#`, yêu cầu soundness có thể viết:

\[
\{f(x)\mid x\in\gamma(a)\}
\subseteq
\gamma(f^\#(a)).
\]

Ở đây giả sử `f` là phép toán **không ném ngoại lệ** trên các giá trị đang xét. Với những lệnh có thể thất bại hoặc tạo nhiều trạng thái, công thức được mở rộng để bao gồm kết quả bình thường, kết quả ngoại lệ và cấu trúc trạng thái tương ứng.

Một phép chuyển trừu tượng có thể **bao phủ dư**, miễn không làm rơi kết quả cụ thể. Nếu ta có `\alpha` và `\gamma`, phép chuyển trừu tượng chính xác nhất trên miền đã chọn có dạng:

\[
f^\#_{\mathrm{best}}(a)=
\alpha(\{f(x)\mid x\in\gamma(a)\}).
\]

Trong thực tế, công cụ có thể dùng một phép chuyển xấp xỉ khác vì phép chuyển tốt nhất quá đắt để tính.

### Ví dụ: gán hằng số và cộng số nguyên

Với miền dấu:

- Lệnh `x = -5` đưa `x^\#=\mathrm{NEG}`.
- Lệnh `x = 0` đưa `x^\#=\mathrm{ZERO}`.
- Lệnh `x = 7` đưa `x^\#=\mathrm{POS}`.
- Nếu `x^\#=\mathrm{POS}`, phép `x+1` trên **số nguyên toán học** luôn dương, nên có thể cho `POS`.
- Nếu `x^\#=\mathrm{NON\_POS}`, phép `x+1` có thể âm, bằng 0 hoặc dương: cần kết quả `\top`.

Vì sao trường hợp cuối cần `\top`?

| Giá trị cụ thể `x` | Dấu của `x` | `x+1` | Dấu kết quả |
|---:|---|---:|---|
| -3 | NEG | -2 | NEG |
| -1 | NEG | 0 | ZERO |
| 0 | ZERO | 1 | POS |

Miền NON_POS cho phép cả ba đầu vào trên, nên phép chuyển đúng phải bao phủ cả ba dấu đầu ra.

**Lưu ý Java:** `int` có overflow. Kết luận “POS cộng 1 luôn POS” không đúng với `Integer.MAX_VALUE + 1` vì kết quả Java là `Integer.MIN_VALUE`. Công cụ Java cần mô hình hóa modulo/tràn số hoặc ràng buộc miền giá trị sao cho phép cộng an toàn; không thể dùng trực tiếp quy tắc số nguyên toán học cho mọi biểu thức `int`.

## 8. Một ví dụ mất độ chính xác tạo false positive

Xem phương thức Java hoàn chỉnh:

```java
static int compute(boolean flag) {
    int x;
    if (flag) {
        x = -2;
    } else {
        x = 0;
    }

    int y = x + 1;
    if (y == 0) {
        throw new IllegalStateException("Unexpected zero");
    }
    return y;
}
```

**Hành vi thực tế** chỉ có hai trường hợp:

| `flag` | `x` | `y=x+1` | Có vào nhánh `y==0`? |
|---|---:|---:|---|
| `true` | -2 | -1 | Không |
| `false` | 0 | 1 | Không |

Vậy cảnh báo “có thể tới nhánh `throw`” sẽ là **false positive** đối với chương trình này.

Nhưng nếu công cụ **hợp hai nhánh bằng miền dấu trước khi phân tích phép cộng**:

```text
   [flag ?]
    /    \
   v      v
 x=-2    x=0
  NEG    ZERO
    \    /
     \  /
      v
  x = NON_POS
       |
   y = x + 1
       |
    y = TOP
       |
    [y == 0 ?]
      /     \
   maybe  maybe
```

Giải thích:

1. Tại điểm hợp lưu, `x^\#=\mathrm{NEG}\sqcup\mathrm{ZERO}=\mathrm{NON\_POS}`.
2. `\gamma(\mathrm{NON\_POS})` bao gồm **-1** dù `x` thực tế chỉ có thể bằng -2 hoặc 0.
3. Nếu `x=-1`, thì `x+1=0`; vì thế phép chuyển trừu tượng cho `y^\#=\top`.
4. `\top` bao gồm ZERO nên bộ phân tích **không chứng minh được nhánh `y==0` là bất khả thi**.

Đây là một điểm cốt lõi: **mô hình có thể sound nhưng chưa precise**. Cảnh báo sai không có nghĩa quan hệ bao phủ `\alpha/\gamma` bị vi phạm; nó có thể là hệ quả của việc thêm trạng thái không thể xảy ra.

### Làm gì để tăng độ chính xác?

- **Giữ riêng các đường đi** lâu hơn (*path sensitivity*): tính `-2+1=-1` trên nhánh đúng và `0+1=1` trên nhánh sai, rồi hợp kết quả thành NON_ZERO.
- **Dùng miền tập hằng hữu hạn**: có thể giữ `x\in\{-2,0\}` (khi số giá trị chưa vượt ngưỡng).
- **Kết hợp miền** hoặc dùng phân tích có quan hệ khi cần: giữ ràng buộc giữa các biến hoặc giữa điều kiện nhánh và giá trị.
- **Dùng kiểm thử/review để xác minh** đường đi trước khi coi một cảnh báo mức nghiêm trọng cao là lỗi thật.

Mỗi cách đánh đổi giữa chi phí thời gian, bộ nhớ và độ chính xác; không nhất thiết công cụ nên chạy phân tích đường đi đầy đủ cho mọi phương thức trong cả dự án.

## 9. Miền khoảng: một dạng xấp xỉ khác

**Miền khoảng (*interval domain*)** mô tả một biến số bằng một khoảng:

\[
[l,u]=\{n\in\mathbb Z\mid l\le n\le u\}.
\]

Miền này thường bổ sung `-\infty`, `+\infty` và `\bot` để diễn tả mọi khả năng hoặc không có khả năng:

\[
\gamma_I([l,u])=
\{n\in\mathbb Z\mid l\le n\le u\},
\qquad
\gamma_I(\bot)=\varnothing.
\]

Một phép trừu tượng hóa tốt nhất cho tập `X` không rỗng là khoảng nhỏ nhất bao phủ `X`; với `X=\{-2,0\}` ta được `[-2,0]`:

\[
\alpha_I(\{-2,0\})=[-2,0].
\]

Nhưng khoảng `[-2,0]` cũng bao gồm **-1**, dù dữ liệu cụ thể không có -1.

### Ví dụ miền khoảng khi cộng

Giả sử toán hạng được bảo đảm là các số nguyên không gây overflow trong phép tính đang xét:

\[
x\in[2,4],\qquad y\in[10,15].
\]

Khi đó:

\[
x+y\in[2+10,4+15]=[12,19].
\]

Kết quả bao phủ tất cả tổng cụ thể. Nếu biết thêm `x=2` và `y=10` tại một đường đi cụ thể, miền trừu tượng có thể được tinh chỉnh xuống `[12,12]` tại đường ấy.

### So sánh độ chính xác theo tính chất cần chứng minh

Xét tập cụ thể `X=\{-2,2\}`:

| Miền | Kết quả | Thông tin giữ được | Thông tin mất |
|---|---|---|---|
| Miền dấu | NON_ZERO | Chắc chắn khác 0 | Không biết độ lớn |
| Miền khoảng | `[-2,2]` | Giá trị luôn trong [-2,2] | Không loại trừ 0 |

Nếu kiểm tra **chia cho 0**, miền dấu tốt hơn trong trường hợp này. Nếu kiểm tra **chỉ số mảng nằm trong [0,9]**, miền khoảng thường hữu ích hơn. Không có một miền nào luôn “tốt hơn” cho mọi thuộc tính.

Ngoài ra, với `int` Java, miền khoảng cần xử lý overflow; phép cộng khoảng trên số nguyên toán học có thể không bao phủ kết quả thực của Java nếu bỏ qua tràn. Có thể chọn miền khoảng có ngữ nghĩa modulo, bổ sung kiểm tra overflow hoặc đưa kết quả về khoảng rộng an toàn.

## 10. Miền theo từng biến và miền có quan hệ

Nhiều miền phân tích thường gặp là **không quan hệ** (*non-relational*): mô tả riêng từng biến, ví dụ:

```text
x in [0, 10]
y in [0, 10]
```

Mô tả này không ghi được ràng buộc `x=y`. Nó bao gồm cả trạng thái giả như `x=0, y=10`.

Xét chương trình:

```java
static void sameValue(int x) {
    int y = x;
    if (x != y) {
        throw new AssertionError("Impossible without intervening writes");
    }
}
```

Theo ngữ nghĩa Java, ngay sau `y=x` không có lần gán thay đổi `x` hay `y` nên `x!=y` **luôn sai**. Nếu bộ phân tích chỉ giữ hai khoảng độc lập cho `x` và `y`, nó có thể bỏ lỡ quan hệ bằng nhau và không chứng minh được nhánh `throw` bất khả thi.

**Miền có quan hệ (*relational domain*)** lưu các ràng buộc giữa các biến, ví dụ `x-y=0` hoặc các bất đẳng thức dạng `x-y\le c`. Một số họ miền liên quan là *difference-bound matrices*, *octagons*, *polyhedra*. Chúng thường chính xác hơn cho quan hệ giữa biến nhưng đắt hơn trong tính toán và lưu trữ.

Điểm cần nhớ: cả miền dấu, khoảng và miền quan hệ đều là **cách lựa chọn mô tả**, không phải những phiên bản khác nhau của dữ liệu runtime. Người thiết kế chọn miền theo lỗi cần phát hiện và chi phí chấp nhận được.

## 11. Tinh chỉnh theo điều kiện và luồng điều khiển

Diễn giải trừu tượng thường chạy trên **CFG** (đồ thị luồng điều khiển):

1. Mỗi nút/block giữ trạng thái trừu tượng tại đầu và cuối.
2. Lệnh gán dùng *transfer function* để cập nhật trạng thái.
3. Điều kiện `if` lọc thông tin theo nhánh đúng và nhánh sai.
4. Nơi nhiều nhánh gặp nhau dùng `\sqcup` để hợp các trạng thái.
5. Vòng lặp tính lặp đến một điểm bất động (hoặc dùng kỹ thuật tăng tốc).

Ví dụ Java:

```java
static int divideWhenPositive(int divisor) {
    if (divisor > 0) {
        return 100 / divisor;
    }
    return 0;
}
```

Ở đầu hàm, nếu chưa có tiền điều kiện, `divisor` có thể âm, 0 hoặc dương: `\top`. Trên nhánh `divisor > 0`, miền dấu được tinh chỉnh thành POS. Trên nhánh còn lại, nó thành NON_POS. Do POS **loại trừ 0**, trong nhánh đúng phép chia trên số nguyên `100 / divisor` không gây `ArithmeticException` vì chia cho 0.

Sơ đồ:

```text
       [divisor: TOP]
              |
       [divisor > 0 ?]
         /          \
      true           false
       |               |
 [divisor: POS]   [divisor: NON_POS]
       |               |
 [100 / divisor]    [return 0]
       |
 [return result]
```

Điều kiện lọc được diễn giải bằng **meet** hoặc thao tác *assume/guard* chuyên biệt. Với miền dấu đã thiết kế, nhánh đúng là `\top\sqcap\mathrm{POS}=\mathrm{POS}`. Công cụ cần mô hình chính xác nghĩa `>0` của Java để việc lọc sound.

Một phép kiểm tra `if (x != 0)` cho phép biến `x` mang mô tả NON_ZERO trên nhánh đúng. Nếu công cụ không theo dõi điều kiện này nhưng vẫn giữ `\top`, nó có thể phát cảnh báo chia cho 0 **dù đường đi đến phép chia đã kiểm tra loại trừ 0**.

### Miền nullness dùng cùng nguyên tắc

Không phải mọi miền đều theo dõi số nguyên. Với tham chiếu Java, có thể chọn:

```text
Nullness = {NULL, NON_NULL}
A_null = P(Nullness)
TOP = {NULL, NON_NULL}
BOTTOM = {}
```

Ví dụ:

```java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

Trên đường tới `name.length()`, giá trị trừu tượng của `name` được tinh chỉnh thành NON_NULL, nên cảnh báo `NullPointerException` do `name` bằng `null` tại vị trí này là không có cơ sở nếu mô hình đường đi chính xác. Đây là cùng một tư tưởng `\alpha/\gamma`, nhưng miền theo dõi **khả năng null** thay vì dấu của số nguyên.

Trong phân tích bảo mật, một miền khác có thể theo dõi trạng thái dữ liệu **tainted/untainted**, kết hợp các *source*, *sanitizer*, *sink*. Tính soundness phải được định nghĩa theo **đúng chính sách dữ liệu và ngữ nghĩa sanitizer**; không thể lấy quy tắc miền dấu để suy ra an toàn SQL.

## 12. Vòng lặp, điểm bất động và widening

Vòng lặp tạo cạnh quay lại trong CFG. Phân tích phải tìm mô tả trừu tượng bao phủ trạng thái qua nhiều lần lặp:

```java
static int count() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

Với phân tích khoảng đủ chính xác, trạng thái ở đầu vòng lặp có thể bao phủ `i\in[0,100]`; khi ra khỏi vòng lặp, `i=100`. Tuy nhiên, nếu cập nhật ngây thơ bằng:

```text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ... -> [0,100]
```

thì cần nhiều vòng tính. Với những khoảng không bị chặn trước hoặc miền có chiều cao vô hạn, phép lặp có thể không dừng nhanh hoặc không dừng nếu không có cơ chế gia tốc.

**Widening** (`\nabla`) mở rộng mô tả một cách có kiểm soát để thúc đẩy hội tụ. Ví dụ, một widening khoảng có thể mở cận trên đang tăng thành `+\infty`, thay cho việc tăng lần lượt mỗi đơn vị. Sau đó **narrowing** hoặc tinh chỉnh bằng điều kiện có thể khôi phục phần nào độ chính xác, tùy thuật toán.

| Khái niệm | Mục đích | Hệ quả |
|---|---|---|
| **Fixed point** | Tìm trạng thái ổn định dưới các phép chuyển luồng dữ liệu | Biểu diễn bao phủ các lần lặp phù hợp |
| **Widening** | Bảo đảm hoặc tăng tốc hội tụ trong miền có chuỗi tăng dài/vô hạn | Có thể mở rộng trạng thái, tăng false positive |
| **Narrowing** | Thu hẹp kết quả bảo thủ sau widening khi có cơ sở | Có thể tăng precision; không bảo đảm chính xác tuyệt đối |

Với miền dấu tám phần tử **hữu hạn**, phép lặp đơn điệu trên CFG hữu hạn sẽ đạt điểm bất động mà không cần widening để bảo đảm kết thúc. Widening đặc biệt quan trọng khi miền cho phép các chuỗi tăng không bị chặn, như miền khoảng trên `\mathbb Z` mở rộng.

Trong Java, dù `int` là hữu hạn, việc dùng miền khoảng toán học với `\pm\infty` vẫn là thiết kế phổ biến và phải xử lý overflow đúng ngữ nghĩa. Không dùng ví dụ vòng lặp như bằng chứng rằng mọi công cụ suy ra chính xác `i=100` ở điểm ra: kết quả còn phụ thuộc miền, widening, tinh chỉnh guard và các giới hạn phân tích.

## 13. Soundness, precision và ba loại kết luận

Giả sử tập trạng thái cụ thể thực sự có thể tới vị trí `p` là `R_p`, và kết quả trừu tượng là `a_p`.

**Soundness tại vị trí đó** yêu cầu:

\[
R_p\subseteq\gamma(a_p).
\]

Trong phạm vi mô hình đã định nghĩa, công cụ **không được loại bỏ một trạng thái thực** khỏi kết quả xấp xỉ. Nhưng `\gamma(a_p)` có thể còn chứa những trạng thái **không thể tới thật**.

Để kết luận một tính chất an toàn `P` đúng trên mọi trạng thái cụ thể, một cách đủ mạnh là chứng minh:

\[
\gamma(a_p)\subseteq\{s\mid P(s)\}.
\]

Nếu tập trừu tượng vẫn giao với các trạng thái vi phạm `P`, ta chỉ biết **chưa chứng minh được an toàn**. Không thể từ đó kết luận chắc chắn có trạng thái vi phạm thật.

| Kết quả phân tích | Ý nghĩa đúng | Điều không được suy ra |
|---|---|---|
| Trừu tượng chứng minh **không thể bằng 0** | Nếu mô hình/transfer sound, không có chia cho 0 do giá trị này ở đường đã xét | Không có mọi loại lỗi ở mọi nơi |
| Trừu tượng cho biết **có thể bằng 0** | Còn trạng thái nguy hiểm trong phần xấp xỉ | Chắc chắn có một lần chạy chia cho 0 |
| Cảnh báo sau khi đã chứng minh đường đi cụ thể khả thi | Có bằng chứng mạnh hơn về lỗi thực tế | Mọi môi trường và đầu vào đều gặp lỗi |
| Không có cảnh báo từ bộ rule hiện tại | Không tìm thấy vấn đề theo tập kiểm tra và các giới hạn công cụ | Chương trình tuyệt đối đúng hoặc an toàn |

**Precision** là mức độ chặt của xấp xỉ. Một phần tử càng lớn theo `\sqsubseteq` thì càng có thể bao phủ nhiều trạng thái không cần thiết, khiến bộ phân tích khó chứng minh tính chất. **Soundness** và **precision** không phải hai nhãn thay thế nhau: một bộ phân tích có thể sound nhưng kém precise.

### False positive và false negative từ đâu?

- **False positive** có thể xuất hiện khi mô hình sound nhưng bao phủ dư các đường đi/giá trị, như ví dụ `x=-2` hoặc `x=0` rồi `y=x+1`.
- **False negative** có thể xuất hiện khi một công cụ phân tích thực tế dùng quy tắc heuristic hoặc mô hình không đầy đủ/không sound cho một tính chất; cũng có thể khi quy tắc không nằm trong phạm vi nó kiểm tra.
- Một kết quả sound chỉ có ý nghĩa **đối với các giả định và phạm vi đã cam kết**. Ví dụ nếu bỏ qua reflection, native code, lời gọi thư viện, tính đồng thời hoặc ngoại lệ mà không đưa ra xấp xỉ phù hợp, không thể bảo đảm mọi hành vi Java thực đều được bao phủ.

Vì thế khi đọc cảnh báo, phải xác định **rule đang phát biểu điều gì**, mô hình nào được dùng, có đường đi phản ví dụ cụ thể hay không và điều kiện thực tế có phù hợp giả định của công cụ không.

## 14. Liên hệ với phân tích mã nguồn, bytecode và công cụ Java

Khái niệm miền cụ thể/trừu tượng **không phụ thuộc** công cụ đọc mã nguồn hay bytecode. Tuy nhiên, thông tin đầu vào của các công cụ khác nhau:

| Ngữ cảnh | Biểu diễn đầu vào | Điều cần xem khi thiết kế hoặc đọc kết quả |
|---|---|---|
| **Phân tích mã nguồn** | AST, kiểu, ký hiệu, CFG từ source | Điều kiện nhánh, cấu trúc lệnh và vị trí dòng gốc |
| **Phân tích bytecode** | Lệnh JVM, operand stack, local slots, CFG từ `.class` | Chuyển đổi compiler đã thực hiện, nhảy bytecode, kiểu và metadata còn giữ |
| **Phân tích liên thủ tục** | Lời gọi, tham số, giá trị trả về và tóm tắt phương thức | Có mô hình thư viện, dynamic dispatch, alias, trường và heap không? |
| **IDE** | Mã nguồn có thể đang gõ dở | Parser phục hồi, mô hình chưa đầy đủ, cảnh báo tức thời |
| **Build/CI** | Mã và artifact của một phiên bản dự án xác định | Cấu hình Java, rule, baseline, nguồn/bytecode tương ứng |

Ví dụ, một công cụ phân tích bytecode có thể theo dõi các thao tác `iload`/`istore`, lệnh nhảy, `invokevirtual`, truy cập mảng và các cạnh ngoại lệ. Nó vẫn cần một miền trừu tượng để diễn tả các giá trị khả dĩ, không thể chỉ nhìn riêng một chỉ thị bytecode rồi kết luận mọi hành vi runtime.

Phân tích mã nguồn thuận lợi khi ánh xạ cảnh báo vào đoạn Java và hiểu điều kiện; phân tích bytecode có thể kiểm tra thư viện đã biên dịch. Hai hướng đều có thể dùng những miền khác nhau như **constant propagation**, **sign**, **interval**, **nullness**, **taint** hoặc miền có quan hệ.

Với công cụ Java, ưu tiên đọc **bằng chứng của quy tắc**: ví dụ điều kiện nào khiến đối tượng có thể `null`, toán hạng nào có thể bằng 0, dữ liệu người dùng từ nguồn nào tới sink SQL, hoặc đường đi nào khiến giá trị vượt giới hạn. Khi một cảnh báo có vẻ không khớp thực tế, kiểm tra **độ chính xác mô hình** trước khi gọi đó là bug của công cụ.

## 15. Bài tập tự kiểm tra

Trong các bài về miền dấu, dùng đúng miền tám phần tử đã định nghĩa: `A=\mathcal P(\{-,0,+\})`, thứ tự `\subseteq`, và các phép toán trên **số nguyên toán học** nếu không ghi rõ Java.

### Câu 1 — Trừu tượng hóa tập giá trị

Cho `X=\{-8,0,5\}`. Tính `\alpha(X)` và giải thích `\gamma(\alpha(X))` có chỉ bao gồm ba số ấy hay không.

### Câu 2 — Join và meet

Tính:

1. `\mathrm{NEG}\sqcup\mathrm{ZERO}`.
2. `\mathrm{NON\_NEG}\sqcap\mathrm{NON\_POS}`.
3. `\mathrm{NON\_ZERO}\sqcup\mathrm{ZERO}`.

### Câu 3 — Âm không đồng nghĩa -2

Biết `x^\#=\mathrm{NEG}`, cần tính mô tả cho `y=x+1` trên số nguyên toán học. Có thể kết luận `y^\#=\mathrm{NEG}` không? Vì sao?

### Câu 4 — Miền khoảng và tính chất “khác 0”

Giá trị thực của `x` chỉ có thể là `-2` hoặc `2`. Miền dấu và miền khoảng biểu diễn `x` ra sao? Miền nào chứng minh được `x\ne 0` trong tình huống này?

### Câu 5 — Lọc theo nhánh

```java
static int divide(int divisor) {
    if (divisor != 0) {
        return 50 / divisor;
    }
    return 0;
}
```

Đầu hàm `divisor^\#=\top`. Giá trị trừu tượng của `divisor` trên nhánh đúng là gì? Có nguy cơ chia cho 0 trên đường bình thường vào phép chia không?

### Câu 6 — Đánh giá cảnh báo từ ví dụ hợp nhánh

```java
static int sample(boolean flag) {
    int x = flag ? -2 : 0;
    int y = x + 1;
    return y == 0 ? 1 : 2;
}
```

Kết quả thực của `sample` có thể bằng 1 không? Vì sao một bộ phân tích dùng miền dấu và hợp nhánh sớm vẫn có thể cho biết `y==0` “có thể đúng”?

### Câu 7 — Miền và độ chính xác

Một công cụ đang xác minh rằng **chỉ số mảng luôn nằm trong [0,9]**. Nên ưu tiên miền dấu hay miền khoảng? Một công cụ dùng miền khoảng có đủ để chứng minh mọi tính chất bảo mật hay không?

### Câu 8 — Soundness hay bug chắc chắn?

Một công cụ sound cho ra `x^\#=\top` tại vị trí `100/x`. Từ kết quả ấy có thể nói “đã phát hiện lỗi chia cho 0 chắc chắn” không? Muốn kết luận mạnh hơn cần gì?

### Đáp án và giải thích

| Câu | Đáp án |
|---|---|
| **1** | `\alpha(X)=\top` vì có cả ba dấu. `\gamma(\top)=\mathbb Z` chứa vô số số khác; trừu tượng hóa đã mất giá trị cụ thể. |
| **2** | Lần lượt là **NON_POS**, **ZERO**, `\top`. Join dùng hợp tập dấu, meet dùng giao. |
| **3** | **Không**. Nếu `x=-1` thì `x+1=0`; nếu `x` là số âm đủ xa 0 thì kết quả âm. Do đó mô tả tốt nhất là **NON_POS** cho `NEG+1` trên `\mathbb Z`, không phải NEG. |
| **4** | Miền dấu: **NON_ZERO**. Miền khoảng: `[-2,2]`, có bao gồm 0 trong xấp xỉ. Miền dấu chứng minh được khác 0. |
| **5** | Trên nhánh đúng: **NON_ZERO**. Với riêng phép chia nguyên cho `divisor` ở đường này, không thể chia cho 0 vì guard đã loại trừ 0. |
| **6** | **Không**; `y` chỉ có thể -1 hoặc 1 nên luôn trả 2. Hợp `x` thành NON_POS làm quên `x` chỉ có -2 hoặc 0; mô tả NON_POS có cả -1 nên `y=x+1` có thể bị xấp xỉ thành `\top`. |
| **7** | **Miền khoảng** phù hợp hơn để kiểm tra cận chỉ số. Nhưng một miền khoảng đơn lẻ không biểu diễn được mọi quan hệ dữ liệu, alias, luồng taint hay chính sách bảo mật. |
| **8** | **Không**; `\top` chỉ cho biết phân tích chưa loại trừ 0. Cần phân tích tinh hơn hoặc chứng minh một đường đi và đầu vào khả thi thực sự đưa `x=0` tới phép chia. |

> **Chú ý câu 3:** Với miền dấu tám phần tử, `NEG+1` trên `\mathbb Z` cho kết quả **NON_POS** vì `x` âm không thể cho kết quả dương khi cộng 1, nhưng có thể cho âm hoặc 0. Đừng nhầm với `NON_POS+1=\top` ở phần 7, nơi `x=0` cho kết quả dương. Sự khác nhau minh họa việc chọn phần tử trừu tượng chính xác có ảnh hưởng trực tiếp đến kết luận.

## 16. Checklist khi đọc một kết quả diễn giải trừu tượng

1. **Miền cụ thể là gì?** Biến nguyên toán học, `int` Java có overflow, tham chiếu `null`, đối tượng heap hay trạng thái bao gồm ngoại lệ?
2. **Miền trừu tượng theo dõi tính chất nào?** Dấu, khoảng giá trị, hằng số, khả năng null, taint hay quan hệ giữa biến?
3. **Mỗi phần tử trừu tượng có nghĩa cụ thể gì?** `\top` đại diện cho những khả năng nào, `\bot` có biểu thị không tới được không?
4. **Phép `\alpha` và `\gamma` có bao phủ đúng không?** Mọi trạng thái thực nằm trong mô tả trừu tượng?
5. **Phép chuyển có sound với ngữ nghĩa Java không?** Xem overflow, unboxing, ngoại lệ, lời gọi thư viện và hành vi mà công cụ đã giả định.
6. **Điều kiện nhánh có tinh chỉnh giá trị không?** Xem CFG, guard, điểm hợp lưu và vòng lặp.
7. **Có thể đang mất precision ở đâu?** Join sớm, miền không quan hệ, widening, bỏ sót mô hình thư viện hoặc lời gọi động.
8. **Cảnh báo nói “có thể” hay “đã chứng minh được”?** Đừng coi khả năng trong xấp xỉ là lỗi runtime đã xảy ra.
9. **Cách kiểm chứng phù hợp là gì?** Dựng đầu vào phản ví dụ, kiểm thử đường đi, kiểm tra hợp đồng hoặc thay miền/phân tích nhạy theo đường đi nếu cần.

**Ghi nhớ:** **miền cụ thể** mô tả các trạng thái/giá trị thật theo ngữ nghĩa chương trình, **miền trừu tượng** gom chúng thành những tính chất dễ tính hơn, còn `\alpha` và `\gamma` quy định cách hai thế giới liên hệ. **Soundness** đòi không bỏ sót hành vi cụ thể thuộc phạm vi mô hình; **precision** cho biết mô hình có đưa thêm nhiều trường hợp không thể xảy ra hay không. Diễn giải trừu tượng trở nên hữu ích khi các phép chuyển, nhánh CFG và vòng lặp bảo toàn quan hệ đó, giúp phát hiện nguy cơ Java và đánh giá false positive bằng bằng chứng.
