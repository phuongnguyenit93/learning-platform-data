# Phân biệt đạt điểm cố định với mô tả chính xác mọi lần chạy

Một công cụ phân tích tĩnh có thể thông báo rằng việc tính toán trên control-flow graph (CFG) đã **đạt điểm cố định** (*fixed point*): trạng thái phân tích không còn thay đổi sau các vòng lặp của thuật toán. Điều đó cho thấy **quá trình giải phương trình phân tích đã ổn định**, nhưng **không có nghĩa công cụ đã tìm ra mọi lần chạy chính xác của chương trình Java**.

Bài thuộc chương **Điểm cố định** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Đây là mắt xích nối luồng điều khiển, luồng dữ liệu và **diễn giải trừu tượng** với những cảnh báo lỗi và bảo mật mà ta nhìn thấy trong IDE, build và CI. Khi phân tích mã nguồn hoặc bytecode, ta cần hiểu rõ *đạt điểm cố định*, *đúng đắn theo mô hình* (*soundness*) và *độ chính xác* (*precision*) là **ba khái niệm liên quan nhưng khác nhau**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao CFG có vòng lặp dẫn đến một hệ phương trình và cần thuật toán tính điểm cố định.
2. Phân biệt **tập trạng thái có thể đạt tới thực sự**, **kết quả trừu tượng**, **điểm cố định** và **điểm hậu cố định** (*post-fixpoint*).
3. Tính tay các vòng lặp phân tích trên miền khoảng; nhận biết tác động của `join`, `widening` và `narrowing`.
4. Chứng minh bằng ví dụ rằng thuật toán **hội tụ** vẫn có thể cho kết quả **quá rộng** và sinh false positive.
5. Đánh giá các giả định về đường ngoại lệ, alias, thư viện và đồng thời trước khi tin vào một lời khẳng định “đã phân tích xong”.
6. Đọc cảnh báo Java theo điều kiện **may/must** và theo chứng cứ đường đi trong IDE, build hoặc CI.

## 1. Vì sao vòng lặp dẫn tới bài toán điểm cố định?

Một câu lệnh nằm trong vòng lặp có thể chạy nhiều lần, và trạng thái trước khi chạy lần thứ sau phụ thuộc vào trạng thái sau lần trước. Bộ phân tích không nhất thiết thử mọi số lần lặp; nó tính một **tập trạng thái có thể xuất hiện tại các điểm của CFG**.

Ví dụ:

```java
static int countToThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

Ở mỗi lần kiểm tra điều kiện `i < 3`, `i` lần lượt có giá trị `0`, `1`, `2` rồi `3`. Khi `i == 3`, chương trình ra khỏi vòng và trả `3`.

CFG rút gọn:

```text
           [entry: i = 0]
                   |
                   v
             [H: i < 3 ?] <-----+
               /       \       |
             true      false   |
              |          |     |
          [B: i++]  [return i] |
              |                |
              +----------------+
                  back edge
```

Trong sơ đồ, **back edge** đi từ `B` về `H`; nhánh `false` của `H` đi đến `return i`. Các mũi tên biểu diễn **đường điều khiển** chứ không phải các giá trị cụ thể của biến. Để biết giá trị, công cụ cần phân tích luồng dữ liệu trên CFG.

Nếu chưa biết giới hạn vòng lặp hoặc điều kiện phụ thuộc dữ liệu ngoài, việc liệt kê số lần lặp cụ thể có thể không khả thi. **Tính điểm cố định** cho phép tìm một trạng thái ổn định mô tả những gì có thể xảy ra ở đầu mỗi lần lặp.

### 1.1. Bài toán phương trình luồng dữ liệu

Đặt `H` là tập trạng thái ở **đầu vòng lặp**. Một bước suy luận phải xét:

- Trạng thái ban đầu sau phép gán `i = 0`.
- Những trạng thái đi qua nhánh `i < 3`, chạy `i++` rồi quay lại đầu vòng.

Viết dưới dạng toán học với tập trạng thái cụ thể:

\[
F(H)=Init\ \cup\ Post_{\mathrm{back}}(H).
\]

Trong đó `Init` là tập trạng thái vào vòng lần đầu và `Post_back(H)` là những trạng thái quay lại qua cạnh lặp sau khi qua phép kiểm tra và thân vòng. Tập trạng thái có thể đạt tới nhỏ nhất thỏa phương trình là:

\[
H^*=\mu H.\,F(H),
\]

với `μ` ký hiệu **điểm cố định nhỏ nhất** theo quan hệ bao hàm tập hợp.

Ở ví dụ trên, nếu chỉ theo dõi giá trị của `i` tại `H`:

\[
H^*=\{0,1,2,3\}.
\]

Cụ thể, từ `0` sinh `1`; từ `1` sinh `2`; từ `2` sinh `3`; từ `3` không sinh giá trị quay lại vì điều kiện `i < 3` sai. Trạng thái `3` vẫn thuộc tập ở `H` vì cần kiểm tra điều kiện lần cuối để thoát vòng.

**Chú ý:** đây là tập **giá trị ở một điểm CFG**, không phải tập những “đường chạy hoàn chỉnh”. Tập `{0,1,2,3}` không tự ghi lại thứ tự thời gian, số lần một lệnh đã chạy, các hiệu ứng khác hay toàn bộ vết thực thi.

## 2. Hai loại ngữ nghĩa: chính xác và trừu tượng

Với phân tích dựa trên tập trạng thái, có thể phân biệt:

| Đối tượng | Nó biểu diễn gì? | Ví dụ tại đầu vòng `H` |
|---|---|---|
| **Một lần chạy cụ thể** | Một chuỗi bước thực thi với đầu vào và diễn biến cụ thể | `i=0 → 1 → 2 → 3` |
| **Collecting semantics** | Tập trạng thái **thực sự có thể đạt tới** tại từng vị trí theo ngữ nghĩa chương trình và tập đầu vào được xét | `{0,1,2,3}` ở `H` |
| **Trạng thái trừu tượng** | Một biểu diễn gọn của một tập trạng thái; có thể chứa cả trạng thái không đạt tới được | Khoảng `[0,3]` hoặc `[0,+∞]` |
| **Kết quả đã ổn định** | Những giá trị phân tích không còn đổi theo thuật toán đang dùng | Khoảng `[0,+∞]` có thể được giữ ổn định dù còn quá rộng |

Tập trạng thái chính xác ở mọi điểm của CFG vẫn **khác với danh sách mọi vết chạy**: collecting semantics tiêu chuẩn tập hợp các trạng thái tới được và thường bỏ mất thứ tự, tần suất hay quan hệ thời gian giữa những trạng thái thuộc các lần chạy khác nhau.

### 2.1. Miền trừu tượng và hàm cụ thể hóa

Để tránh giữ nhiều giá trị, công cụ có thể dùng **miền khoảng** (*interval domain*):

- `[0,0]`: chỉ có thể bằng `0`.
- `[0,3]`: có thể thuộc mọi giá trị nguyên từ `0` đến `3`.
- `[0,+∞]`: không biết cận trên trong mô hình khoảng số nguyên toán học.
- `⊥`: không có trạng thái khả thi; `⊤`: hoàn toàn không biết.

Hàm cụ thể hóa `γ` liên kết một phần tử trừu tượng với tập giá trị mà nó bao phủ:

\[
\gamma([0,3])=\{0,1,2,3\}.
\]

Nếu kết quả ở đầu vòng là `[0,+∞]`, nó **bao gồm** các giá trị có thể chạy thật, nhưng cũng bao gồm `4`, `100` và những số khác chưa từng xuất hiện tại `H` trong chương trình này.

Đối với kiểu `int` của Java, `+∞` chỉ là ký hiệu của miền phân tích; giá trị thực tế vẫn có giới hạn theo kiểu `int` và quy tắc overflow của Java. Trong ví dụ `countToThree`, các giá trị thực tế đều nhỏ và không có overflow.

### 2.2. Soundness không có nghĩa là mô tả chính xác

Nếu `Reach(P)` là tập trạng thái thật sự có thể đến vị trí `P` và `A(P)` là kết quả trừu tượng, một mục tiêu của phân tích **sound kiểu bao trên** là:

\[
Reach(P)\ \subseteq\ \gamma(A(P)).
\]

Nghĩa là **không bỏ sót trạng thái thật** theo ngữ nghĩa và giả định được mô hình hóa. Điều kiện này cho phép `γ(A(P))` lớn hơn `Reach(P)`.

- Nếu `A(H)=[0,3]`, nó mô tả chính xác **tập giá trị của riêng `i` tại `H`** trong ví dụ.
- Nếu `A(H)=[0,+∞]`, nó vẫn có thể **sound** nhưng **kém chính xác**.
- Nếu `A(H)=[0,2]`, nó **không sound** vì bỏ mất trạng thái `i=3` tại lần kiểm tra cuối.

**Soundness là quan hệ bao phủ với hành vi thật; precision là mức độ sát với hành vi thật.** Không thể suy ra kết quả chính xác chỉ vì thuật toán đã dừng hoặc không báo lỗi.

## 3. Điểm cố định và điểm hậu cố định khác nhau thế nào?

Gọi `F#` là hàm truyền trạng thái trừu tượng qua các cạnh của vòng lặp, bao gồm trạng thái vào vòng lần đầu và trạng thái đi qua cạnh quay lại. Nếu `I#` biểu diễn trạng thái ở đầu vòng thì:

**Điểm cố định (fixed point):**

\[
F^\#(I^\#)=I^\#.
\]

**Điểm hậu cố định (post-fixpoint) trong thứ tự bao hàm:**

\[
F^\#(I^\#)\sqsubseteq I^\#.
\]

Ký hiệu `a# ⊑ b#` nghĩa là `γ(a#)` được bao hàm trong `γ(b#)` theo thứ tự trừu tượng đã chọn. Điểm hậu cố định cho biết một bước suy luận tiếp theo **không đưa ra trạng thái nằm ngoài phần đã bao phủ**. Nó được dùng để tạo **bất biến quy nạp** (*inductive invariant*) cho vòng lặp.

Để chứng minh `I#` là một bất biến an toàn tại đầu vòng, về trực giác cần:

1. **Khởi đầu:** trạng thái ban đầu của vòng nằm trong `I#`.
2. **Được duy trì:** nếu một trạng thái thuộc `I#` đi qua một vòng lặp hợp lệ, trạng thái quay lại cũng thuộc `I#`.

Với các hàm chuyển trừu tượng sound, những điều kiện đó cho phép kết luận mọi trạng thái thực sự đạt tới đầu vòng đều được mô hình bao phủ. Điều này không đòi hỏi `I#` là **bất biến nhỏ nhất** hoặc **mô tả chính xác**.

### 3.1. Một kết quả rộng vẫn là bất biến đúng

Xét lại `countToThree`. Nếu chọn:

\[
I^\#=[0,+\infty],
\]

thì `i=0` thuộc khoảng này. Đối với trạng thái bất kỳ trong khoảng thỏa `i<3`, giá trị sau `i++` nằm trong `[1,3]`. Khi thêm trạng thái khởi đầu `[0,0]`, ta có:

\[
F^\#([0,+\infty])=[0,3]\ \sqsubseteq\ [0,+\infty].
\]

Vậy `[0,+∞]` là **điểm hậu cố định sound** của phép chuyển khoảng này, dù **không phải điểm cố định đẳng thức của `F#`** vì `[0,3] ≠ [0,+∞]`.

Điều này giải thích một điểm thường gây nhầm lẫn: một solver dùng **widening** có thể ổn định ở một **hậu cố định** đủ an toàn; lời báo “converged” không nhất thiết có nghĩa nó đã giải chính xác đẳng thức gốc bằng nghiệm nhỏ nhất.

## 4. Tính tay điểm cố định trên miền khoảng

Đặt `H` là khoảng của `i` ở đầu vòng. Hàm chuyển theo khoảng, giả sử không có overflow, là:

\[
F^\#(H)=[0,0]\ \sqcup\ (\operatorname{assume}^\#(H,i<3)+[1,1]).
\]

Trong đó:

- `assume#(H, i<3)` giữ các giá trị của `H` thỏa `i<3`.
- `+[1,1]` mô tả tác động của `i++` lên các giá trị đi qua thân vòng.
- `⊔` là **join** trên miền khoảng: khoảng nhỏ nhất bao hai khoảng đầu vào.

Bắt đầu từ `H_0=[0,0]`, áp dụng `F#` liên tiếp:

| Vòng suy luận | Khoảng trước tính | Khoảng sau tính `F#` | Giá trị mới xuất hiện |
|---|---|---|---|
| 1 | `[0,0]` | `[0,1]` | `1` |
| 2 | `[0,1]` | `[0,2]` | `2` |
| 3 | `[0,2]` | `[0,3]` | `3` |
| 4 | `[0,3]` | `[0,3]` | Không có; đã ổn định |

Tại vòng 4:

\[
F^\#([0,3])=[0,3].
\]

Trong ví dụ hữu hạn này, kết quả `[0,3]` **vừa là điểm cố định của miền khoảng vừa mô tả chính xác tập giá trị `i` ở đầu vòng**. Sự trùng khớp này là **đặc điểm của ví dụ**, không phải bảo đảm chung cho mọi chương trình.

### 4.1. Trạng thái sau vòng lặp

Để đi tới câu `return i`, phép kiểm tra `i<3` phải là `false`. Từ khoảng `[0,3]` ở đầu vòng, hàm lọc trên cạnh `false` thu hẹp thành:

\[
[0,3]\cap[3,+\infty]=[3,3].
\]

Vậy bộ phân tích có thể chứng minh `return i` trả `3`. Trạng thái sau vòng lặp **không** tự động giống khoảng tại đầu vòng: phải xét **đúng cạnh thoát** của CFG.

## 5. Widening giúp dừng sớm nhưng có thể mất độ chính xác

Trong vòng lặp thực tế, chiều cao của miền trừu tượng có thể lớn hoặc vô hạn. Chỉ áp dụng `join` đôi khi tạo chuỗi tăng quá dài hoặc không kết thúc. **Widening** (`▽`) cố ý nới kết quả để ép quá trình hội tụ.

Ví dụ một widening khoảng đơn giản có thể quan sát cận trên tăng từ `0` sang `1` và mở cận thành `+∞`:

```text
Ban đầu: H0 = [0,0]

Tính F#:
    F#(H0) = [0,1]

Widen:
    H1 = H0 ▽ [0,1] = [0,+∞]

Tính lại hàm chuyển thường:
    F#(H1) = [0,3]

Kiểm tra:
    [0,3] ⊑ [0,+∞]  -> đã bao phủ; có thể dừng ở hậu cố định.
```

Nếu giữ `H=[0,+∞]` rồi lọc theo **cạnh thoát** `i>=3`:

\[
[0,+\infty]\cap[3,+\infty]=[3,+\infty].
\]

Solver có thể kết luận rằng `return i` **có thể lớn hơn 3**, mặc dù trong chương trình thật phương thức chỉ trả `3`. Như vậy:

- Phân tích đã **ổn định**.
- Kết quả vẫn **bao phủ trạng thái thật**.
- Cảnh báo về khả năng `i>3` có thể là **false positive** do widening làm mất cận trên.

### 5.1. Narrowing có thể phục hồi nhưng không bảo đảm hoàn hảo

Sau widening, một bước **narrowing** (*thu hẹp lại trạng thái*) có thể tận dụng hàm chuyển gốc:

\[
F^\#([0,+\infty])=[0,3].
\]

Nếu solver chọn bước thu hẹp an toàn phù hợp, nó có thể nhận lại `[0,3]` và suy ra kết quả trả về là `[3,3]`.

Tuy nhiên, narrowing không phải lúc nào cũng phục hồi được thông tin đã mất. Kết quả phụ thuộc vào miền, thứ tự duyệt CFG, vị trí widening, ngưỡng widening, phương pháp narrowing và quan hệ giữa các biến. Một số công cụ ưu tiên tốc độ nên dừng ở một hậu cố định rộng hơn cần thiết.

| Khái niệm | Mục tiêu | Điều **không được** kết luận |
|---|---|---|
| `join` | Hợp nhất những khả năng từ các nhánh | Không chứng minh từng khả năng đều thật sự đạt tới |
| `widening` | Bảo đảm hoặc tăng tốc hội tụ trong miền cần thiết | Không bảo đảm độ chính xác tốt nhất |
| `narrowing` | Thu hẹp kết quả sau widening khi có bằng chứng | Không đảm bảo tìm lại nghiệm chính xác |
| Điểm cố định | Trạng thái bất biến dưới `F#` | Không bảo đảm bằng collecting semantics |
| Điểm hậu cố định | Trạng thái bao phủ kết quả một bước `F#` | Không đồng nghĩa đẳng thức với `F#` |
| Bất biến sound | Bao phủ mọi trạng thái thật ở vị trí đang xét | Không có nghĩa mỗi trạng thái trong bất biến đều xảy ra |

## 6. Đạt điểm cố định mà vẫn thiếu quan hệ giữa các biến

Sai khác không chỉ xuất hiện vì widening. Ngay cả khi CFG **không có vòng lặp**, một miền trừu tượng quá đơn giản cũng có thể cho kết quả ổn định nhưng không chính xác.

```java
static int equalByConstruction(int input) {
    int x = input;
    int y = x;

    if (x != y) {
        throw new IllegalStateException("Unreachable in this method");
    }

    return x;
}
```

Trên mọi lần thực thi bình thường của đoạn code này, `x` và `y` luôn có cùng giá trị tại `if`. Nhánh ném ngoại lệ vì `x != y` là **không khả thi**.

Giả sử một analyzer chỉ giữ **khoảng độc lập** của mỗi biến và biết `input ∈ [0,10]`:

```text
Sau x = input:
    x ∈ [0,10]

Sau y = x:
    x ∈ [0,10]
    y ∈ [0,10]

Tại if (x != y):
    Miền khoảng độc lập không ghi nhớ x == y.
    Có thể vẫn giữ cạnh true là khả thi.
```

Kết quả có thể đã **ổn định chỉ sau một lần lan truyền** vì không có cạnh lặp. Tuy nhiên, analyzer có thể cảnh báo rằng đường ném ngoại lệ đạt tới được. Đây là **false positive do mất quan hệ** giữa hai biến.

Một miền **quan hệ** (*relational domain*) hoặc phép suy luận equality/SSA có thể ghi nhớ `x == y` và loại nhánh sai. Đó là minh chứng rằng **hội tụ nhanh, không có widening và không có vòng lặp** cũng **không đủ** để chứng minh chính xác.

### 6.1. Tính chính xác luôn gắn với một thuộc tính cụ thể

Ví dụ trên cho thấy hai câu hỏi khác nhau:

- **“Khoảng giá trị của `x` là gì?”** Miền khoảng `[0,10]` có thể chính xác theo giả định đầu vào.
- **“`x == y` có luôn đúng không?”** Hai khoảng `[0,10]` **không chứa thông tin quan hệ cần thiết** để trả lời chắc chắn.

Độ chính xác không phải thuộc tính nhị phân “toàn bộ analyzer đúng hoặc sai”. Có bộ phân tích đủ chính xác cho nullness nhưng không đủ cho tương quan hai biến, hoặc đủ cho khoảng số nhỏ nhưng phải nới rộng với alias/heap và lời gọi thư viện.

## 7. Phân biệt ba lời khẳng định khi đọc kết quả

### 7.1. “Thuật toán đã dừng”

Solver không còn block nào cần xử lý hoặc kết quả thỏa tiêu chí ổn định của nó. Đây là thông tin về **quá trình tính toán**. Nếu có widening, kết quả thường là một hậu cố định; nếu truyền được định nghĩa chuẩn và hội tụ thật, có thể có điểm cố định của hệ phương trình trừu tượng.

Không thể suy ra từ câu này rằng phân tích đã đọc đúng mọi dependency, đã theo dõi mọi alias hoặc đã chứng minh mọi đường chạy đều an toàn.

### 7.2. “Kết quả là sound theo mô hình”

Các hàm chuyển, phép hợp nhất và giả định đầu vào được xây sao cho tập hành vi thực sự trong **mô hình được hỗ trợ** nằm trong tập hành vi trừu tượng. Đó là thông tin về **không bỏ sót hành vi** (khi nói về phân tích bao trên).

Một kết quả sound có thể có **false positive**. Ngược lại, một chương trình phân tích dừng ổn định nhưng **bỏ qua cạnh ngoại lệ quan trọng** mà không có giả định hợp lệ thì vẫn có thể **unsound** dù đã hội tụ.

### 7.3. “Kết quả là chính xác”

Đối với một thuộc tính và vị trí đã xác định, mô hình không có khả năng giả nào khiến câu trả lời khác với chương trình thật. Đây là yêu cầu **mạnh hơn** việc phân tích đã dừng và mạnh hơn việc nó sound.

Ví dụ:

| Tình huống | Đã ổn định? | Sound bao trên? | Chính xác đối với thuộc tính? |
|---|---|---|---|
| Vòng `countToThree` suy ra `return i ∈ [3,3]` | Có | Có, theo mô hình | Có cho giá trị trả về |
| Widening giữ `return i ∈ [3,+∞]` | Có | Có, theo mô hình | Không; chứa giá trị trả về không khả thi |
| Chỉ lưu khoảng độc lập cho `x` và `y`, giữ nhánh `x != y` | Có | Có thể có | Không cho khả đạt của nhánh |
| Bỏ sót một cạnh ngoại lệ và cho rằng handler không thể chạy | Có thể có | **Không bảo đảm** | Không có căn cứ kết luận |

Cần đặt câu hỏi **“chính xác về cái gì?”**: tập giá trị biến, khả đạt của nhánh, tính có thể null, luồng taint, tài nguyên được đóng hay mọi chuỗi sự kiện? Một miền có thể chính xác với một câu hỏi nhưng rất thô với câu hỏi khác.

## 8. May, must và ý nghĩa thực tế của cảnh báo

Tại vị trí `P`, **may** hỏi liệu tồn tại đường thực thi khả thi khiến một tính chất đúng, còn **must** hỏi tính chất có đúng trên **mọi** đường tới `P`.

Trong phân tích bao trên sound:

- `MAY_NULL(x)` có thể được giữ khi trạng thái trừu tượng còn chứa khả năng `x=null`. Điều đó **không chứng minh** chương trình có đường null thật, vì khả năng ấy có thể do xấp xỉ rộng.
- `MUST_NON_NULL(x)` được chứng minh khi mọi giá trị được trạng thái trừu tượng cho phép đều khác null. Khi mô hình sound và giả định được đáp ứng, ta có bằng chứng an toàn cho phép dereference đó.
- `MAY_TAINTED(value)` tại sink là dấu hiệu cần kiểm tra đường truyền dữ liệu chưa tin cậy, không tự chứng minh sink chắc chắn bị khai thác.
- Nếu analyzer không biểu diễn được `x != 0` trong một khoảng đơn `[-5,5]`, nó có thể giữ nguy cơ chia cho 0 sau guard hợp lệ. Phép suy luận đã dừng vẫn có thể cho cảnh báo giả.

**“Có khả năng” không có nghĩa “chắc chắn”**. Và **“không có cảnh báo” không tự động có nghĩa “đã chứng minh an toàn”**: một số rule có phạm vi hẹp, giới hạn thời gian, phụ thuộc cấu hình hoặc mô hình thư viện chưa đầy đủ.

### 8.1. Ví dụ một cảnh báo do vòng lặp bị nới rộng

```java
static int score() {
    int i = 0;
    while (i < 3) {
        i++;
    }

    if (i > 3) {
        throw new IllegalStateException("unexpected");
    }
    return i;
}
```

Với ngữ nghĩa Java của đoạn code và không có ngoại lực thay đổi local `i`, điều kiện `i > 3` là **false trên mọi lần chạy**. Một phân tích khoảng dừng ở `i ∈ [3,+∞]` sau vòng lặp có thể **không loại được nhánh** và báo khả năng `IllegalStateException`. Để đánh giá false positive, cần kiểm tra công cụ có dùng widening, có refine điều kiện thoát, có narrowing hoặc dùng thuộc tính mạnh hơn khoảng hay không.

Không nên giải quyết bằng cách tắt mọi cảnh báo ở vòng lặp: một vòng lặp có đầu vào không ràng buộc và điều kiện kết thúc khác vẫn có thể thật sự đưa biến ra ngoài phạm vi mong muốn.

## 9. Điểm cố định của CFG chưa phải mô hình đầy đủ của Java

CFG từ AST hoặc bytecode cần giữ đúng các loại cạnh và hiệu ứng thực thi. Trong Java, các yếu tố sau dễ làm kết quả có vẻ “ổn định” nhưng thiếu căn cứ:

### 9.1. Cạnh ngoại lệ

```java
static int attempts;

static void process(String raw) {
    try {
        attempts++;
        String normalized = raw.trim();
        use(normalized);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

`use` và `report` là API minh họa. Nếu `raw == null` và phép tăng `attempts` hoàn tất, lệnh `trim()` ném `NullPointerException`; handler nhận **giá trị `attempts` đã tăng**. Một analyzer chỉ dựng các cạnh bình thường có thể đạt điểm cố định trên **CFG thiếu đường đi** và kết luận sai về handler.

Những ngoại lệ khác có thể phát sinh từ truy cập mảng, unboxing, phép chia nguyên, lời gọi thư viện và `try-with-resources`. Cần mô hình hóa cạnh ngoại lệ phù hợp với mục tiêu phân tích; một cách giản lược phải được coi là **giới hạn của chứng minh**.

### 9.2. Heap, alias và lời gọi liên hàm

```java
static final class Box {
    int value;
}

static void reset(Box left, Box right, boolean flag) {
    Box target = flag ? left : right;
    target.value = 0;
}
```

Nếu `left` và `right` có thể là cùng hoặc khác đối tượng, analyzer cần một mô hình **points-to/alias** để suy ra field nào bị thay đổi. Một hệ phương trình ổn định nhưng nhầm rằng chỉ có `left.value` bị ghi sẽ có nguy cơ bỏ sót trạng thái thật.

Với thư viện không có source/bytecode hoặc code tạo động, mô hình tóm tắt (*method summary*) có thể xấp xỉ giá trị trả về, tác dụng phụ và ngoại lệ. Nếu summary giả định sai rằng một getter luôn thuần khiết hoặc sanitizer luôn thành công, thuật toán vẫn có thể dừng nhưng kết luận bảo mật không sound theo hành vi thực tế.

### 9.3. Đồng thời và Java Memory Model

Thứ tự câu lệnh trong một luồng không đủ để mô tả mọi tương tác giữa nhiều luồng. Nếu một field chia sẻ có thể bị sửa ở luồng khác, việc một luồng vừa thấy `field != null` không tự bảo đảm field vẫn khác null ở lần đọc sau khi thiếu đồng bộ thích hợp.

Phân tích chỉ thiết kế cho **ngữ nghĩa đơn luồng** có thể hội tụ chính xác trên mô hình ấy nhưng không là bằng chứng về mọi lần chạy đồng thời. Để suy luận thread-safety cần mô hình phù hợp với Java Memory Model, quan hệ *happens-before* và đồng bộ.

## 10. Hình thức thuật toán: worklist và kiểm tra bất biến

Một solver dữ liệu cho CFG thường duy trì trạng thái trừu tượng `IN[B]` và `OUT[B]` ở mỗi block. Phép chuyển của block cho `OUT[B]`, còn kết quả ở điểm hội tụ lấy `join` từ các tiền nhiệm và áp dụng điều kiện cạnh:

\[
OUT[B]=F_B^\#(IN[B]).
\]

\[
IN[B]=\bigsqcup_{P\in pred(B)}
    \operatorname{edgeAssume}^\#(OUT[P],P\to B).
\]

Đây là dạng **minh họa** cho phân tích tiến. Xử lý trường hợp entry, block unreachable, ngoại lệ và tóm tắt lời gọi tùy mô hình thực tế. Với phân tích ngược, hướng truyền dữ liệu và phương trình thay đổi.

Giả mã worklist:

```text
Khởi tạo trạng thái entry từ giả định đầu vào.
Khởi tạo những block chưa tới bằng ⊥.
Đưa entry vào worklist.

while worklist không rỗng:
    lấy block B
    nextOut = transfer#(B, IN[B])
    for each cạnh B -> S:
        candidate = assume#(nextOut, điều kiện cạnh)
        merged = join#(IN[S], candidate)
        nếu là điểm widening đã chọn:
            merged = widen#(IN[S], merged)
        if merged khác IN[S]:
            IN[S] = merged
            đưa S vào worklist

Kiểm tra trạng thái cuối bảo toàn mọi cạnh theo mô hình.
Có thể chạy narrowing nếu thuật toán hỗ trợ.
```

Với miền có chiều cao hữu hạn, các hàm đơn điệu, khởi tạo và lịch cập nhật phù hợp, phép lặp không widening có thể hội tụ. Với miền có chuỗi tăng vô hạn, widening giúp ép dừng. **Khi kiểm tra kết quả**, bảo đảm quan trọng là **mọi trạng thái ban đầu và mọi bước chuyển hợp lệ của mô hình đều được bao phủ**, chứ không chỉ việc một danh sách công việc đã rỗng.

### 10.1. Kiểm tra một ứng viên bất biến

Khi đã có một khoảng ứng viên `I#` cho đầu vòng, có thể đối chiếu:

1. **Entry:** trạng thái đi vào lần đầu có thuộc `γ(I#)` không?
2. **Back edge:** nếu trạng thái thuộc `γ(I#)` thỏa guard và chạy thân vòng, kết quả có thuộc `γ(I#)` không?
3. **Exit:** trạng thái đi theo cạnh thoát, sau lọc điều kiện, cho phép kết luận gì?
4. **Hiệu ứng chưa mô hình:** có exception, alias, overflow hoặc lời gọi nào khiến một bước chuyển thực tế bị thiếu không?

Ví dụ `I#=[0,+∞]` cho `countToThree` thỏa cả entry và back edge, nên là một bất biến hợp lệ nhưng rộng. `I#=[0,2]` không thỏa back edge vì từ `i=2` có thể tăng thành `3` rồi quay lại đầu vòng, nên **không phải bất biến an toàn**.

## 11. Đọc cảnh báo và so sánh kết quả giữa IDE, build, CI

Các bộ phân tích Java có thể chọn cách biểu diễn và miền khác nhau:

| Tầng phân tích | Thông tin dùng để dựng phương trình | Tác động đến điểm cố định |
|---|---|---|
| **Mã nguồn và AST** | Cấu trúc `if`, `while`, biểu thức, symbol, kiểu và annotation | Xác định đúng guard và phép gán; có thể dựng CFG trực tiếp từ source |
| **JVM bytecode** | Nhảy có điều kiện, local slot, stack, `invoke*`, `getfield`/`putfield`, exception table | Xây CFG từ lệnh đã biên dịch; cần mô hình ngoại lệ ngầm định và dependency |
| **IR/SSA** | Basic block, def–use, `phi`, đọc/ghi bộ nhớ, call graph | Làm phép chuyển và join rõ ràng; vẫn phụ thuộc miền trừu tượng và độ chính xác lời gọi |
| **IDE** | Phân tích theo source hiện thời và cấu hình editor/project | Có thể chạy rule nhanh với giới hạn độ sâu hoặc dữ liệu khác bản build |
| **Build/CI** | Source set, classpath, artifact `.class`/`.jar`, ruleset và ngân sách phân tích | Có thể cho cảnh báo khác khi version, dependency hoặc giới hạn phân tích khác |

Để điều tra một cảnh báo, hãy làm rõ:

1. **Điểm đặt cảnh báo:** giá trị ở đầu vòng, cuối vòng hay sau cạnh thoát? Đừng dùng khoảng ở `H` để mô tả trực tiếp `return` mà quên điều kiện thoát.
2. **Thuộc tính cần chứng minh:** may-null, must-non-null, cận chỉ số, taint, resource hay khả đạt một nhánh?
3. **Trạng thái trừu tượng:** analyzer dùng khoảng đơn, hằng, nullness, alias, path condition hay một miền quan hệ?
4. **Thuật toán hội tụ:** có widening/narrowing không, ở block nào, kết quả là fixed point hay post-fixpoint?
5. **Đường đi được mô hình:** true/false, short-circuit, return, exception, vòng lặp, dynamic dispatch và hiệu ứng thư viện đã đủ chưa?
6. **Giả định môi trường:** JDK, classpath, generated code, Java version, annotations, rule version và cấu hình IDE/build/CI có tương ứng không?
7. **Chứng cứ thực tế:** có input và đường chạy khả thi gây lỗi không? Có chứng minh bất biến mạnh hơn loại được đường đó không?

Khi một cảnh báo xuất hiện do kết quả widen quá rộng, có thể xem xét cách **viết guard rõ hơn, cung cấp hợp đồng bằng annotation, cải thiện mô hình thư viện, điều chỉnh thiết lập analyzer** hoặc suppress có giải thích. Nếu tồn tại đường lỗi khả thi thật, cần sửa logic. Không nên gắn nhãn false positive chỉ vì chương trình “chạy thử không lỗi”.

## 12. Thực hành: cùng một chương trình, nhiều mức kết luận

Dùng đoạn mã nhỏ này để tự kiểm tra tư duy:

```java
static int loopWithResult() {
    int n = 0;
    while (n < 3) {
        n++;
    }
    if (n != 3) {
        throw new AssertionError("Unexpected n");
    }
    return n;
}
```

Có thể phân tích theo ba cách:

- **Mô hình chính xác của `n`:** `n` ở đầu vòng thuộc `{0,1,2,3}`; tại điểm sau vòng, `n=3`; nhánh ném exception không thể xảy ra.
- **Miền khoảng không widening:** qua các lần lặp, đầu vòng đạt `[0,3]`; sau cạnh thoát đạt `[3,3]`; có thể loại nhánh ném exception.
- **Miền khoảng với widening sớm:** đầu vòng có thể giữ `[0,+∞]`; sau cạnh thoát giữ `[3,+∞]`; analyzer không đủ dữ kiện loại `n != 3` và có thể báo cảnh báo.

**Cả hai phép phân tích khoảng có thể đã hội tụ**. Chúng khác nhau ở độ chính xác, không phải số lần Java thực sự chạy. Nếu chạy thử và thấy trả 3, test đó chỉ quan sát một trường hợp; lập luận về **mọi lần chạy** cần bất biến hoặc phương pháp chứng minh phù hợp.

## 13. Bài tập tự kiểm tra

### Bài 1 — Điểm cố định trong vòng lặp nhỏ

```java
static int twice() {
    int k = 0;
    while (k < 2) {
        k++;
    }
    return k;
}
```

Hãy viết tập giá trị của `k` tại đầu vòng, khoảng chính xác nhỏ nhất và khoảng sau cạnh thoát. `[0,+∞]` có phải bất biến sound ở đầu vòng không?

### Bài 2 — Ổn định nhưng thiếu chính xác

Cho ví dụ `countToThree`, analyzer dùng widening và ổn định với `H=[0,+∞]`. Vì sao kết quả ấy không sai về soundness nhưng có thể sinh false positive ở `if (i>3)`?

### Bài 3 — Kiểm tra ứng viên bất biến

Với `countToThree`, lần lượt xét `I1=[0,2]` và `I2=[0,3]`. Khoảng nào bao gồm trạng thái entry? Khoảng nào được bảo toàn sau khi qua cạnh quay lại? Khoảng nào là bất biến quy nạp hợp lệ?

### Bài 4 — Không có vòng lặp vẫn thiếu chính xác

Với `equalByConstruction`, vì sao analyzer chỉ giữ `x∈[0,10]` và `y∈[0,10]` không thể loại ngay nhánh `x!=y`? Loại thông tin nào cần bổ sung?

### Bài 5 — Thuật toán dừng nhưng thiếu đường đi

Một analyzer dừng ổn định trên CFG không có cạnh ngoại lệ từ lời gọi `raw.trim()`. Tại sao không thể lấy việc solver đạt điểm cố định làm bằng chứng rằng `catch (NullPointerException e)` không thể chạy?

### Bài 6 — Phân biệt phát biểu

Đánh giá các câu sau đúng hay sai và giải thích:

1. “Phân tích đạt điểm cố định thì mọi trạng thái được báo đều xảy ra khi chạy Java.”
2. “Một bất biến bao trên sound có thể chứa trạng thái không bao giờ xảy ra.”
3. “Nếu trình phân tích không còn cảnh báo NPE, chương trình chắc chắn không thể ném bất kỳ NPE nào.”
4. “Narrowing có thể cải thiện độ chính xác nhưng không bắt buộc khôi phục được mọi thông tin đã mất.”

### Gợi ý đáp án

- **Bài 1:** Tập tại đầu vòng là `{0,1,2}`, khoảng tương ứng `[0,2]`; sau cạnh thoát `[2,2]`. `[0,+∞]` bao entry và mọi trạng thái quay lại nên có thể là bất biến sound, nhưng rộng.
- **Bài 2:** `[0,+∞]` bao gồm `{0,1,2,3}` ở đầu vòng nên không bỏ sót trạng thái thật. Sau cạnh thoát analyzer có thể giữ `[3,+∞]`, chứa cả giá trị `4` không xảy ra; cảnh báo từ khả năng giả là false positive.
- **Bài 3:** Cả hai chứa entry `0`, nhưng `I1` không được bảo toàn do từ `2` có thể qua thân vòng thành `3` và quay lại. `I2` là bất biến quy nạp hợp lệ và chính xác cho giá trị `i` ở đầu vòng.
- **Bài 4:** Hai khoảng độc lập không lưu quan hệ `x==y`. Có thể dùng miền quan hệ, equality fact, theo dõi SSA/def–use hoặc suy luận đường đi đủ mạnh.
- **Bài 5:** `trim()` có thể ném NPE và chuyển vào handler, mang theo những tác dụng phụ trước lúc ném. CFG thiếu cạnh tạo một **mô hình thiếu hành vi**; ổn định trong mô hình ấy không chứng minh được kết luận cho chương trình thật.
- **Bài 6:** (1) Sai: điểm cố định không đảm bảo mọi khả năng trừu tượng là khả thi. (2) Đúng: xấp xỉ bao trên có thể rộng. (3) Sai: còn tùy rule, classpath, mô hình ngoại lệ, tính sound và phạm vi quét. (4) Đúng: thu hẹp phụ thuộc miền và thuật toán.

## 14. Tổng kết các khái niệm

| Câu hỏi | Khái niệm phù hợp |
|---|---|
| “Solver đã dừng chưa?” | **Hội tụ / điểm cố định / hậu cố định** |
| “Mọi trạng thái thật đã được bao phủ chưa?” | **Soundness**, với giả định và phạm vi mô hình được nêu rõ |
| “Có bao nhiêu khả năng giả bị giữ lại?” | **Precision** |
| “Tính chất đúng trên ít nhất một hay mọi đường?” | **May / must** |
| “Trạng thái trừu tượng có ổn định sau một bước lặp không?” | Kiểm tra `F#(I#) ⊑ I#` hoặc `F#(I#)=I#` |
| “Có thể kết luận mọi lần chạy Java an toàn không?” | Cần **mô hình sound**, thuộc tính chứng minh được và kiểm tra tất cả giả định liên quan |

**Điểm cần ghi nhớ:** *đạt điểm cố định* chỉ nói rằng việc tính toán đã ổn định theo hệ phương trình và thuật toán của bộ phân tích. Một **bất biến sound** có thể chứa trạng thái không thực sự xảy ra; một hệ phương trình **thiếu đường đi thực thi** có thể ổn định mà vẫn cho kết luận sai. Để đánh giá cảnh báo phân tích tĩnh Java, hãy kiểm tra **điểm CFG, miền trừu tượng, phép chuyển, điều kiện cạnh, widening/narrowing và phạm vi mô hình**. Chỉ khi có những bằng chứng đó, ta mới biết cảnh báo là nguy cơ thật, false positive hay đơn giản là điều công cụ chưa thể chứng minh.
