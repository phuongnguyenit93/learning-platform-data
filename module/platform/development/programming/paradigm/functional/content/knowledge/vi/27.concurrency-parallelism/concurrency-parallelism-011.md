# Chứng minh tính tương đương giữa kết quả tuần tự và song song

Một phép tính cho kết quả đúng khi chạy tuần tự **không tự động** cho kết quả tương đương khi chạy song song. Có chương trình nhận đúng tổng ở lần thử đầu tiên nhưng sai khi thay số tác vụ; có chương trình giữ đúng giá trị trả về nhưng gửi email hai lần; cũng có phép cộng trên `double` cho kết quả khác vài chữ số khi dữ liệu được ghép theo cách khác. Muốn kết luận “chạy song song không làm đổi ý nghĩa”, ta cần nhiều hơn một lần so sánh hai kết quả.

Trong **Functional Programming**, ta có một công cụ rất mạnh: **chứng minh bằng luật đại số**. Nếu dữ liệu được chia đúng, mỗi phần được xử lý bằng hàm có hợp đồng ổn định, và các kết quả từng phần được ghép bằng phép toán **có tính kết hợp** (*associative*) với **phần tử đơn vị** (*identity*) phù hợp, việc thay đổi cách nhóm không làm đổi kết quả theo **quan hệ tương đương đã chọn**. Đây là nền tảng của `fold`, `reduce`, một số `Collector` và nhiều thuật toán dạng *map-reduce*.

Bài học thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là **chứng minh tính tương đương giữa kết quả tuần tự và song song**, chứ không chỉ biết gọi `parallelStream()`. Ta sẽ phát biểu mệnh đề chính xác, chứng minh với dữ liệu có thứ tự, mở rộng sang accumulator khác kiểu phần tử, xét tính tương đương của kết quả quan sát được, xem phản ví dụ và xây bộ kiểm thử giúp phát hiện giả thiết bị vi phạm.

Các ví dụ sử dụng **Java 8 trở lên**, trừ nơi ghi rõ phiên bản khác. Chương trình Java hoàn chỉnh ở phần 11 có thể biên dịch độc lập. Đoạn mã được đánh dấu **phản ví dụ** chỉ nhằm giải thích lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu rõ **hai chương trình tương đương theo tiêu chí nào**: giá trị, thứ tự, ngoại lệ, trạng thái ngoài hay tài nguyên.
2. Chứng minh công thức **`fold(P ++ Q) = combine(fold(P), fold(Q))`** bằng tính kết hợp và phần tử đơn vị.
3. Suy ra tính tương đương cho nhiều phân vùng bằng quy nạp, kể cả phân vùng rỗng.
4. Chứng minh điều kiện cho `reduce(identity, accumulator, combiner)` khi kiểu phần tử `T` khác kiểu kết quả `U`.
5. Xác định các nghĩa vụ chứng minh về **phân hoạch dữ liệu, thứ tự, tính thuần khiết, nguồn ổn định và luật gộp**.
6. Phân biệt phép gộp **kết hợp** với phép gộp **giao hoán**, cũng như xử lý có encounter order với unordered.
7. Nhận diện khi nào kết quả tuần tự và song song **không thể cam kết bằng nhau**, đặc biệt đối với `double`, làm tròn, lỗi tràn hoặc trạng thái mutable.
8. Viết chương trình Java và kiểm thử có hệ thống cho kết quả tuần tự/song song, mọi điểm cắt và các luật đại số.
9. Đánh giá giới hạn của chứng minh: **đúng về giá trị không đồng nghĩa an toàn I/O, rollback, nhanh hơn hay tương đương về thứ tự thực thi**.

## 1. Đầu tiên, “tương đương” nghĩa là gì?

Ta có hai cách xử lý cùng dữ liệu đầu vào `D`:

```text
                    D
                  /   \
                 /     \
       Sequential       Parallel
          fold          split + fold + combine
            |                     |
            v                     v
         resultS               resultP
                  \           /
                   compare
```

Một phát biểu thường được mong muốn là:

\[
\operatorname{resultS}(D)=\operatorname{resultP}(D).
\]

Nhưng dấu bằng phải có **nghĩa**. Ví dụ:

- **Bằng nhau về giá trị:** cả hai trả số 17.
- **Bằng nhau về cấu trúc:** cả hai trả danh sách `["A","B","C"]` cùng thứ tự.
- **Bằng nhau về tập phần tử:** thứ tự không quan trọng, nhưng không mất hoặc thêm phần tử.
- **Bằng nhau về kết quả nghiệp vụ:** hai báo cáo có cùng số lượng, tổng và nhóm; không yêu cầu cùng implementation class.
- **Bằng nhau về hành vi quan sát được:** ngoài giá trị trả về, còn phải xét I/O, log, ngoại lệ, trạng thái ngoài và các tác vụ đã thực hiện.

Đối với những phép tính **thuần khiết**, dữ liệu đầu vào bất biến và không có tác dụng phụ, ta có thể tập trung vào **giá trị kết quả**. Với chương trình có I/O hoặc mutation, phép chứng minh chỉ cho giá trị có thể **không đủ**.

### 1.1. Đừng nhầm kết quả với trình tự thực thi

Ví dụ Stream có thứ tự:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int a = numbers.stream().reduce(0, Integer::sum);
int b = numbers.parallelStream().reduce(0, Integer::sum);

System.out.println(a); // 17
System.out.println(b); // 17
```

Giá trị giống nhau **không có nghĩa** các lambda được gọi theo cùng thứ tự hoặc trên cùng luồng. Java được phép chia dữ liệu và gộp kết quả theo những cách khác nhau, miễn đáp ứng hợp đồng của phép rút gọn.

### 1.2. Quan hệ tương đương phải được chọn trước

Nếu hai Map chứa cùng các ánh xạ nhưng được duyệt theo thứ tự khác nhau, chúng có thể bằng nhau theo `Map.equals` nhưng **không tương đương** với yêu cầu xuất báo cáo theo thứ tự xuất hiện.

Tương tự, nếu hai phép tính `double` chênh nhau một sai số rất nhỏ, chúng **không bằng nhau từng bit**; việc xem chúng tương đương theo dung sai hay không là một **quyết định toán học/nghiệp vụ**, không được thay đổi ngầm chỉ để bài kiểm thử “qua”.

Trong bài, ta sẽ chứng minh bằng nhau về **giá trị toán học theo một phép gộp xác định**, rồi chỉ rõ điều kiện cần thêm khi chuyển kết luận sang chương trình Java thực.

## 2. Mô hình hóa dữ liệu và phép rút gọn

Giả sử `M` là một tập các giá trị, `⊕ : M × M → M` là phép kết hợp hai giá trị và `e ∈ M` là giá trị ban đầu. Với dãy:

\[
D=[d_1,d_2,\ldots,d_n],
\]

định nghĩa phép `fold` theo chiều từ trái sang phải:

\[
\begin{aligned}
\operatorname{fold}([])&=e,\\
\operatorname{fold}(D\mathbin{+\!\!+}[x])
&=\operatorname{fold}(D)\oplus x,
\end{aligned}
\]

trong đó `++` biểu diễn phép **nối dãy giữ thứ tự**.

Ví dụ `M` là tập số nguyên toán học, `⊕` là cộng và `e=0`:

```text
fold([2,3,5,7])
 = (((0 + 2) + 3) + 5) + 7
 = 17
```

Để chia một dãy thành nhiều phần và gộp kết quả, ta cần các luật ở phần tiếp theo.

### 2.1. Luật kết hợp

\[
\forall a,b,c\in M:\quad
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Đây là **associativity**: đổi vị trí **ngoặc**, không đổi kết quả.

Ví dụ:

```text
(2 + 3) + (5 + 7) = 17
2 + (3 + (5 + 7)) = 17
```

### 2.2. Luật phần tử đơn vị

\[
\forall a\in M:\quad
e\oplus a=a,\qquad a\oplus e=a.
\]

Đây là **identity hai phía**. Trong phép cộng, `0` là đơn vị; phép nhân có đơn vị `1`; nối chuỗi có đơn vị `""`.

### 2.3. Tập đóng và Monoid

Phép gộp phải **đóng trên miền kết quả**: nếu `a,b∈M` thì `a⊕b∈M`, hoặc phải xác định rõ chính sách lỗi khi ra ngoài miền.

Một tập `M` cùng `⊕` kết hợp và `e` đơn vị được gọi là **Monoid**. Khái niệm này hữu ích vì nhiều phép tổng hợp có thể chia/gộp thực chất đang sử dụng cấu trúc Monoid:

| Miền kết quả | Phép gộp | Identity |
|---|---|---|
| Số nguyên toán học | Cộng | 0 |
| Chuỗi | Nối chuỗi | Chuỗi rỗng |
| Danh sách theo thứ tự | Nối danh sách | Danh sách rỗng |
| Boolean | AND | `true` |
| Boolean | OR | `false` |
| Tập hợp | Hợp tập | Tập rỗng |
| Thống kê `(sum,count)` | Cộng theo từng thành phần | `(0,0)` |

**Quan trọng:** luật trên miền toán học phải được kiểm tra lại nếu biểu diễn Java có `null`, số dấu phẩy động, tràn số, đối tượng mutable hoặc ngoại lệ.

## 3. Định lý phân đôi: `fold(P ++ Q) = fold(P) ⊕ fold(Q)`

Đây là mệnh đề trung tâm cho tính tương đương của phép rút gọn tuần tự và song song.

**Giả thiết:**

1. `⊕` kết hợp trên `M`.
2. `e` là phần tử đơn vị hai phía của `⊕`.
3. `P` và `Q` là hai dãy hữu hạn có phần tử thuộc `M`.
4. Phép `fold` sử dụng đúng `e` và `⊕`, không có tác dụng phụ làm thay đổi kết quả.

**Kết luận:**

\[
\boxed{
\operatorname{fold}(P\mathbin{+\!\!+}Q)
=\operatorname{fold}(P)\oplus\operatorname{fold}(Q)
}
\]

Ta chứng minh bằng **quy nạp theo độ dài của `Q`**.

### 3.1. Bước cơ sở: `Q=[]`

Vế trái:

\[
\operatorname{fold}(P\mathbin{+\!\!+}[])
=\operatorname{fold}(P).
\]

Vế phải:

\[
\operatorname{fold}(P)\oplus\operatorname{fold}([])
=\operatorname{fold}(P)\oplus e
=\operatorname{fold}(P).
\]

Hai vế bằng nhau nhờ luật **identity phải**.

### 3.2. Giả thiết quy nạp

Giả sử mệnh đề đúng với dãy `Q` bất kỳ:

\[
\operatorname{fold}(P\mathbin{+\!\!+}Q)
=\operatorname{fold}(P)\oplus\operatorname{fold}(Q).
\]

### 3.3. Bước quy nạp: thêm phần tử `x`

Xét dãy `Q ++ [x]`. Theo định nghĩa `fold`:

\[
\begin{aligned}
&\operatorname{fold}\bigl(P\mathbin{+\!\!+}
(Q\mathbin{+\!\!+}[x])\bigr)\\
&=\operatorname{fold}\bigl((P\mathbin{+\!\!+}Q)
\mathbin{+\!\!+}[x]\bigr)\\
&=\operatorname{fold}(P\mathbin{+\!\!+}Q)\oplus x.
\end{aligned}
\]

Áp dụng giả thiết quy nạp:

\[
=\bigl(\operatorname{fold}(P)\oplus
\operatorname{fold}(Q)\bigr)\oplus x.
\]

Áp dụng luật **associativity**:

\[
=\operatorname{fold}(P)\oplus
\bigl(\operatorname{fold}(Q)\oplus x\bigr).
\]

Theo định nghĩa `fold`:

\[
=\operatorname{fold}(P)\oplus
\operatorname{fold}(Q\mathbin{+\!\!+}[x]).
\]

Vậy mệnh đề đúng với `Q++[x]`. Theo nguyên lý quy nạp, định lý đúng với mọi dãy hữu hạn `Q`.

### 3.4. Định lý đã chứng minh điều gì?

Ta **không** cần biết cách chọn điểm cắt. Miễn `P++Q` đúng bằng dãy đầu vào và phép gộp có luật, **tính riêng hai phần rồi gộp** bằng `⊕` tương đương với **fold toàn bộ dãy**.

Nhưng đây là chứng minh về **giá trị** trên một cấu trúc đại số. Nó **chưa** chứng minh nguồn Java không bị sửa đồng thời, spliterator không làm mất phần tử, callback không gửi I/O, hay `double` cộng chính xác.

## 4. Tổng quát hóa: bao nhiêu phân vùng cũng được

Nếu dữ liệu được phân chia thành `k` phần liên tiếp theo encounter order:

\[
D=P_1\mathbin{+\!\!+}P_2
\mathbin{+\!\!+}\cdots
\mathbin{+\!\!+}P_k,
\]

thì bằng cách áp dụng định lý phân đôi nhiều lần:

\[
\boxed{
\operatorname{fold}(D)=
\operatorname{fold}(P_1)\oplus
\operatorname{fold}(P_2)\oplus\cdots\oplus
\operatorname{fold}(P_k).
}
\]

Vì `⊕` kết hợp, một triển khai có thể thay đổi **cây ghép**:

```text
D = [a, b, c, d, e, f]

                  D
            /           \
         [a,b,c]       [d,e,f]
          /  \           /   \
       [a]  [b,c]     [d,e]  [f]
        |     |         |     |
       Ra    Rbc       Rde    Rf
          \   /          \   /
           Rabc          Rdef
                \       /
                 Rfinal
```

Số phân vùng, mức cân bằng và vị trí ghép có thể thay đổi mà **không làm đổi giá trị**, miễn những giả thiết đã nêu vẫn đúng.

### 4.1. Phân vùng rỗng không được phá kết quả

Nếu một worker được giao phần rỗng:

\[
\operatorname{fold}([])=e.
\]

Khi ghép:

\[
r\oplus e=r,\qquad e\oplus r=r.
\]

Đó là lý do không thể thay identity bằng một “giá trị khởi tạo tiện tay” khác.

### 4.2. Sự khác biệt giữa phân vùng liên tiếp và phân vùng tùy ý

Nếu `⊕` **không giao hoán**, ta cần quan tâm **thứ tự gộp**. Phân vùng có thể được xử lý trên các thread bất kỳ, nhưng việc ghép phải khôi phục đúng thứ tự logic nếu kết quả yêu cầu encounter order.

Nếu `⊕` còn **giao hoán**, ta có thể hoán đổi thứ tự các phần tử/nhóm mà vẫn giữ giá trị:

\[
a\oplus b=b\oplus a.
\]

**Tính giao hoán là điều kiện bổ sung khi muốn kết quả không phụ thuộc thứ tự**, không phải điều kiện bắt buộc cho mọi phép giảm song song.

## 5. Một bảng phân biệt các giả thiết

Không nên gộp mọi nguyên nhân sai thành “reduce chưa đúng”. Hãy tách:

| Giả thiết | Câu hỏi kiểm tra | Nếu sai |
|---|---|---|
| Đúng nguồn | Mọi dữ liệu được dùng có thuộc tập đầu vào? | Kết quả chứa phần tử lạ |
| Đủ dữ liệu | Có phần tử nào bị bỏ sót? | Thiếu tổng/thiếu kết quả |
| Không trùng ngoài ý định | Có phần tử nào bị đếm nhiều lần? | Tổng, count bị tăng |
| Thứ tự hợp lệ | Phép toán có nhạy thứ tự không? | Chuỗi, danh sách sai thứ tự |
| Tính kết hợp | Đổi ngoặc có giữ giá trị? | Kết quả đổi theo cây ghép |
| Identity | Phần rỗng có trung hòa? | Giá trị bị cộng thêm theo số nhóm |
| Purity/không can thiệp | Callback có sửa nguồn/trạng thái chung? | Race hoặc tác dụng phụ khác |
| Miền giá trị | Có tràn, null, NaN, ngoại lệ? | Luật toán học không áp dụng trực tiếp |
| Công bố kết quả | Có quan sát snapshot đúng phiên bản? | Đọc trạng thái không nhất quán |

**Tính kết hợp là điều kiện cần cho cách chứng minh chuẩn, không phải điều kiện duy nhất của cả hệ thống song song.**

## 6. Ba lỗi về phân hoạch mà phép gộp đúng không sửa được

### 6.1. Bỏ sót

```text
Nguồn:    [2,3,5,7]
P1:       [2,3]
P2:       [7]
Tổng:     5+7=12    // Quên 5.
```

Tính kết hợp của phép cộng không thể tự bổ sung phần tử bị mất.

### 6.2. Đếm đôi

```text
Nguồn:    [2,3,5,7]
P1:       [2,3,5]
P2:       [5,7]
Tổng:     10+12=22  // 5 bị tính hai lần.
```

Nếu có vùng overlap/halo để tính cửa sổ trượt, phải xác định phần nào **chỉ dùng để đọc ngữ cảnh**, phần nào được quyền **xuất kết quả/đóng góp vào tổng**.

### 6.3. Đổi thứ tự một phép gộp nhạy thứ tự

```text
Nguồn:        ["A","B","C","D"]
P1:           ["A","B"] -> "AB"
P2:           ["C","D"] -> "CD"

Đúng:         "AB" + "CD" = "ABCD"
Đảo thứ tự:   "CD" + "AB" = "CDAB"
```

Nối chuỗi **có tính kết hợp** nhưng **không giao hoán**. Do đó, muốn kết quả `"ABCD"`, không chỉ cần đầy đủ hai phần mà còn cần **đúng thứ tự ghép**.

## 7. Từ mô hình toán học sang `Stream.reduce` của Java

`Stream<T>` cung cấp hai overload có cùng kiểu tích lũy và phần tử:

```java
T reduce(T identity, BinaryOperator<T> accumulator);

Optional<T> reduce(BinaryOperator<T> accumulator);
```

Với dạng `reduce(identity, accumulator)`, Java yêu cầu một identity phù hợp và một accumulator kết hợp, **stateless** và **non-interfering**.

Ví dụ:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int sequential = numbers.stream()
        .reduce(0, Integer::sum);

int parallel = numbers.parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sequential == parallel); // true
```

Giải thích bằng định lý:

1. Nguồn `List` có các phần tử theo encounter order.
2. Phép cộng `int` Java kết hợp trên ngữ nghĩa kiểu `int` modulo \(2^{32}\).
3. `0` là identity của phép cộng.
4. `Integer::sum` không phụ thuộc trạng thái mutable ngoài.
5. Tách nguồn thành các phần hợp lệ và ghép tổng bằng cùng phép cộng giữ kết quả như tuần tự.

**Giới hạn:** kết quả `int` có thể tràn và không còn là **tổng số học nghiệp vụ**. Đúng theo ngữ nghĩa phép cộng kiểu máy không đồng nghĩa đáp ứng yêu cầu “tổng chính xác không giới hạn”.

### 7.1. Dạng không identity và nguồn rỗng

```java
import java.util.Optional;

Optional<Integer> maximum = numbers.parallelStream()
        .reduce(Integer::max);

Optional<Integer> empty = java.util.stream.Stream
        .<Integer>empty()
        .reduce(Integer::max);

System.out.println(maximum); // Optional[7]
System.out.println(empty);   // Optional.empty
```

Không có identity được cung cấp, nên nguồn rỗng cho **`Optional.empty()`**. Phép gộp vẫn phải kết hợp nếu muốn đổi cách nhóm.

### 7.2. `map` trước rồi `reduce`

```java
int squaredSum = numbers.parallelStream()
        .map(x -> x * x)
        .reduce(0, Integer::sum);

System.out.println(squaredSum); // 87
```

Ta có một hàm biến đổi `f(x)=x²` rồi một phép gộp `⊕=+`. Nếu `f` là **hàm thuần khiết** theo từng phần tử, việc map các phần khác nhau có thể cho cùng bộ giá trị biến đổi; phép gộp quyết định khả năng chia/gộp.

### 7.3. Java không bắt buộc số lượng luồng hay điểm cắt cụ thể

`parallel()` là một yêu cầu cho pipeline có thể thực thi song song, **không phải cam kết** cố định thread nào xử lý phần tử nào. Một phép tính đúng theo luật không được phụ thuộc vào:

- Có đúng bốn worker hay không.
- `combiner` được gọi chính xác bao nhiêu lần.
- Callback cho phần tử đầu tiên có chạy trước callback cho phần tử cuối không.
- Tên thread hoặc một kích thước phân vùng cố định.

Đó là lý do chứng minh dựa vào **đại số và hợp đồng API**, thay vì đọc log của một lần chạy để đoán lịch.

## 8. Tổng quát hơn: `reduce` có accumulator khác kiểu phần tử

Trong Java, dạng ba tham số:

```java
<U> U reduce(
        U identity,
        BiFunction<U, ? super T, U> accumulator,
        BinaryOperator<U> combiner
);
```

cho phép:

- Phần tử của Stream có kiểu `T`.
- Kết quả tóm tắt của mỗi phần có kiểu `U`.
- `accumulator: (U,T) → U` thêm một phần tử vào tóm tắt.
- `combiner: (U,U) → U` gộp hai tóm tắt.

Định nghĩa `A(u,D)` là phép fold bắt đầu từ `u∈U`, lần lượt thêm các phần tử `D` qua `accumulator`. Gọi `C(u,v)` là `combiner` và `e` là identity.

Để chứng minh tính tương đương, cần:

**Luật 1 — Identity của combiner:**

\[
C(e,u)=u,\quad C(u,e)=u.
\]

**Luật 2 — Associativity của combiner:**

\[
C(C(x,y),z)=C(x,C(y,z)).
\]

**Luật 3 — Compatibility:**

\[
\boxed{C\bigl(u,A(e,[t])\bigr)=A(u,[t])}
\]

hay dạng gần chữ ký Java:

\[
\boxed{
\operatorname{combiner}
(u,\operatorname{accumulator}(e,t))
=\operatorname{accumulator}(u,t)
}
\]

với những giá trị thuộc miền hợp đồng. Các callback cũng phải **stateless/non-interfering** theo yêu cầu Stream.

### 8.1. Định lý mở rộng

Từ ba luật trên, ta muốn chứng minh:

\[
\boxed{
A(e,P\mathbin{+\!\!+}Q)
=C(A(e,P),A(e,Q)).
}
\]

Khác phần 3, `T` có thể là `String` nhưng `U` là `Long`, hoặc `T` là một đơn hàng nhưng `U` là một bản tóm tắt thống kê.

### 8.2. Bổ đề: bắt đầu từ `u` tương đương ghép với tóm tắt từ `e`

Ta chứng minh trước:

\[
\forall u,D:\quad
A(u,D)=C(u,A(e,D)).
\]

**Cơ sở `D=[]`:**

\[
A(u,[])=u=C(u,e)=C(u,A(e,[])).
\]

**Bước quy nạp:** giả sử đúng với `D`. Với `D++[t]`:

\[
\begin{aligned}
A(u,D\mathbin{+\!\!+}[t])
&=\operatorname{accumulator}(A(u,D),t)\\
&=\operatorname{accumulator}(C(u,A(e,D)),t)\\
&=C(C(u,A(e,D)),\operatorname{accumulator}(e,t))\\
&=C(u,C(A(e,D),\operatorname{accumulator}(e,t)))\\
&=C(u,\operatorname{accumulator}(A(e,D),t))\\
&=C(u,A(e,D\mathbin{+\!\!+}[t])).
\end{aligned}
\]

Hai phép chuyển ở dòng ba và năm dùng **compatibility**; dòng bốn dùng **associativity**. Vậy bổ đề đúng với mọi dãy hữu hạn.

### 8.3. Kết luận cho hai phần

Từ tính chất fold tuần tự:

\[
A(e,P\mathbin{+\!\!+}Q)=A(A(e,P),Q).
\]

Áp dụng bổ đề với `u=A(e,P)`:

\[
A(A(e,P),Q)=C(A(e,P),A(e,Q)).
\]

Định lý mở rộng được chứng minh. Đây là lý do `reduce` ba tham số **không thể** nhận một `combiner` tùy ý: nó phải tương thích với cách accumulator xây kết quả từng phần.

## 9. Ví dụ mở rộng: tổng độ dài chuỗi

Nguồn chứa `String`, nhưng kết quả là `long`:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("Lan", "An", "Binh");

long sequential = words.stream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        Long::sum
);

long parallel = words.parallelStream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        Long::sum
);

System.out.println(sequential); // 9
System.out.println(parallel);   // 9
```

Chọn:

\[
\begin{aligned}
e &= 0,\\
A(u,[t]) &= u+\operatorname{length}(t),\\
C(u,v) &= u+v.
\end{aligned}
\]

Kiểm tra compatibility:

\[
\begin{aligned}
C(u,A(0,[t]))
&=u+(0+\operatorname{length}(t))\\
&=u+\operatorname{length}(t)\\
&=A(u,[t]).
\end{aligned}
\]

Phép gộp có identity 0, kết hợp theo miền số đã chọn. Mỗi phần có thể tính tổng độ dài độc lập rồi gộp.

### 9.1. Một combiner sai

```java
// PHẢN VÍ DỤ: không dùng trong chương trình thật.
long wrong = words.parallelStream().reduce(
        0L,
        (sum, word) -> sum + word.length(),
        (left, right) -> left
);
```

Với `C(u,v)=u`, ta có:

\[
C(u,A(0,[t]))=u,
\]

trong khi:

\[
A(u,[t])=u+\operatorname{length}(t).
\]

Hai giá trị nói chung khác nhau, nên **compatibility sai**. Khi chạy tuần tự, combiner có thể không được dùng theo cách khiến lỗi lộ ra; khi parallel, kết quả các phần phía phải có thể bị bỏ.

### 9.2. Identity sai

```java
// PHẢN VÍ DỤ nếu mục tiêu là tổng độ dài.
long wrongIdentity = words.parallelStream().reduce(
        10L,
        (sum, word) -> sum + word.length(),
        Long::sum
);
```

`10` không trung hòa phép cộng. Nếu mỗi phần bắt đầu từ 10, giá trị phụ thêm có thể được tính nhiều lần. Muốn thêm phí 10, hãy tính tổng với identity 0 **trước**, rồi cộng 10 **một lần sau đó**.

## 10. Từ giá trị cục bộ sang kết quả nghiệp vụ: hàm hoàn thiện

Không phải bản tóm tắt từng phần đã là kết quả cuối cùng.

Ví dụ tính **trung bình**. Với các nhóm:

```text
D = [10, 20, 100]
P1 = [10,20]  -> average = 15
P2 = [100]    -> average = 100
```

Lấy trung bình của hai trung bình:

\[
\frac{15+100}{2}=57{,}5,
\]

trong khi trung bình thật:

\[
\frac{10+20+100}{3}=43{,}333\ldots
\]

Không thể gộp hai số trung bình đơn lẻ bằng phép “trung bình hai giá trị” nếu các nhóm có kích thước khác nhau.

### 10.1. Chọn bản tóm tắt đủ thông tin

Đặt:

\[
S=(\text{sum},\text{count}).
\]

Phép gộp:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Identity:

\[
e=(0,0).
\]

Bản tóm tắt của hai phần:

```text
P1 -> (30, 2)
P2 -> (100, 1)
               combine
      (130, 3)
               finish: average = 130 / 3
```

Lúc này phép gộp **kết hợp theo từng thành phần**, còn phép chia được đưa sang **bước hoàn thiện** (*finisher*):

\[
\operatorname{average}(D)
=\operatorname{finish}
\bigl(\operatorname{foldSummary}(D)\bigr).
\]

### 10.2. Chứng minh tương đương qua hàm hoàn thiện

Nếu:

\[
\operatorname{summarySeq}(D)
=\operatorname{summaryPar}(D),
\]

và `finish` là một **hàm xác định** của summary, thì:

\[
\operatorname{finish}(\operatorname{summarySeq}(D))
=\operatorname{finish}(\operatorname{summaryPar}(D)).
\]

Đây là nguyên lý quan trọng khi xây báo cáo: **chứng minh bản tóm tắt đủ thông tin được gộp đúng**, sau đó áp dụng cùng một hàm hoàn thiện thuần khiết. Không làm tròn hoặc đưa ra kết luận quá sớm ở mỗi phân vùng.

## 11. Chương trình Java 8 hoàn chỉnh: kiểm chứng thống kê song song

Ví dụ sau triển khai tóm tắt bất biến với **`BigInteger` cho tổng và số lượng**. Nhờ vậy, ví dụ không bị giới hạn bởi tràn `long` khi gộp các thành phần thống kê; số trung bình được làm tròn **chỉ ở bước cuối**. Toàn bộ mã đặt trong **`EquivalenceDemo.java`**, biên dịch và chạy với Java 8 trở lên.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class EquivalenceDemo {
    private EquivalenceDemo() {}

    static final class Summary {
        private final BigInteger sum;
        private final BigInteger count;

        Summary(BigInteger sum, BigInteger count) {
            this.sum = Objects.requireNonNull(sum, "sum");
            this.count = Objects.requireNonNull(count, "count");
            if (count.signum() < 0) {
                throw new IllegalArgumentException("count < 0");
            }
        }

        static Summary zero() {
            return new Summary(BigInteger.ZERO, BigInteger.ZERO);
        }

        Summary add(Long number) {
            Objects.requireNonNull(number, "number");
            return new Summary(
                    sum.add(BigInteger.valueOf(number)),
                    count.add(BigInteger.ONE)
            );
        }

        Summary combine(Summary other) {
            Objects.requireNonNull(other, "other");
            return new Summary(
                    sum.add(other.sum),
                    count.add(other.count)
            );
        }

        BigDecimal average(MathContext precision) {
            if (count.signum() == 0) {
                throw new IllegalStateException("No values");
            }
            return new BigDecimal(sum).divide(
                    new BigDecimal(count),
                    precision
            );
        }

        BigInteger sum() { return sum; }
        BigInteger count() { return count; }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) return true;
            if (!(obj instanceof Summary)) return false;
            Summary other = (Summary) obj;
            return sum.equals(other.sum)
                    && count.equals(other.count);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sum, count);
        }

        @Override
        public String toString() {
            return "Summary(sum=" + sum
                    + ", count=" + count + ")";
        }
    }

    static Summary summarize(Stream<Long> stream) {
        return stream.reduce(
                Summary.zero(),
                (summary, value) -> summary.add(value),
                Summary::combine
        );
    }

    static void verifyEveryCut(List<Long> input) {
        Summary expected = summarize(input.stream());

        for (int cut = 0; cut <= input.size(); cut++) {
            List<Long> left = input.subList(0, cut);
            List<Long> right = input.subList(cut, input.size());

            Summary combined = summarize(left.stream())
                    .combine(summarize(right.stream()));

            if (!expected.equals(combined)) {
                throw new AssertionError(
                        "Wrong cut " + cut + ": " + combined
                );
            }
        }
    }

    public static void main(String[] args) {
        List<Long> values = Arrays.asList(
                Long.MAX_VALUE, 1L, -2L, 10L
        );

        Summary sequential = summarize(values.stream());
        Summary parallel = summarize(values.parallelStream());

        System.out.println(sequential);
        // Summary(sum=9223372036854775816, count=4)

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                    "Sequential and parallel differ"
            );
        }

        verifyEveryCut(values);
        verifyEveryCut(new ArrayList<Long>());
        verifyEveryCut(Arrays.asList(42L));

        System.out.println(
                parallel.average(MathContext.DECIMAL64)
        );
        System.out.println("All checks passed");
    }
}
```

### 11.1. Vì sao mã trên phù hợp với chứng minh?

**Về dữ liệu:**

- `values` không bị sửa trong thời gian chạy ví dụ.
- Mỗi phần tử là `Long`, một giá trị bất biến.
- `subList` trong `verifyEveryCut` chỉ là **view**, nhưng nguồn không bị sửa nên ta kiểm tra các dãy ổn định.

**Về hàm:**

- `Summary.add` trả **Summary mới**, không sửa receiver.
- `Summary.combine` trả **Summary mới**, không sửa hai toán hạng.
- Không có callback đọc đồng hồ, random, thread-local hoặc sửa danh sách chung.

**Về luật:**

- `Summary.zero()` là đơn vị cho `combine`.
- Cộng `BigInteger` theo hai thành phần là phép kết hợp.
- Thêm một `Long` tương thích với cách gộp Summary.
- `average` chỉ chạy **sau khi** có Summary hoàn chỉnh.

### 11.2. Mục đích của `verifyEveryCut`

Với `n` phần tử, có `n+1` vị trí cắt hai đoạn liên tiếp, kể cả đoạn rỗng đầu/cuối:

```text
[] | [a,b,c]
[a] | [b,c]
[a,b] | [c]
[a,b,c] | []
```

Kiểm thử thử tất cả các vị trí cắt cho **một bộ dữ liệu hữu hạn**. Nó cho chứng cứ thực nghiệm hữu ích về **định lý phân đôi**, nhưng không thay thế lập luận tổng quát hoặc kiểm thử trên nhiều bộ dữ liệu.

### 11.3. Không dựa vào việc hai Summary là cùng đối tượng

`Summary.equals` so sánh **giá trị `sum` và `count`**. Chương trình không dùng `==` để kiểm tra cùng tham chiếu; quá trình reduce song song hoàn toàn có quyền tạo nhiều đối tượng trung gian khác nhau.

## 12. Một chứng minh dành cho `Collector`

`reduce` ghép **giá trị**. `collect` lại thường xây kết quả bằng **container mutable** như `ArrayList`, `HashMap` hoặc đối tượng thống kê nội bộ. Sự khác nhau về implementation khiến nghĩa vụ chứng minh có thêm yêu cầu **sở hữu container**.

Một collector có:

- **Supplier:** tạo container tích lũy mới.
- **Accumulator:** thêm từng phần tử vào container của một phần.
- **Combiner:** ghép hai container từng phần.
- **Finisher:** chuyển container tích lũy thành kết quả công khai.
- **Characteristics:** mô tả những tính chất như `UNORDERED`, `CONCURRENT`, `IDENTITY_FINISH`.

Định lý giá trị vẫn có thể áp dụng ở mức **kết quả quan sát**, nhưng không nên dựa vào một phương trình sử dụng **danh tính tham chiếu** của các container mutable.

### 12.1. Ví dụ `collect` giữ thứ tự từ nguồn có thứ tự

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> words = Arrays.asList("A", "B", "C");

List<String> sequential = words.stream()
        .collect(Collectors.toList());

List<String> parallel = words.parallelStream()
        .collect(Collectors.toList());

System.out.println(sequential.equals(parallel)); // true
```

Ở đây điều ta so sánh là **các phần tử trong danh sách theo thứ tự**. `Collectors.toList()` không hứa danh sách thuộc class nào, có thể sửa hay serializable; kết luận chỉ dựa trên **hợp đồng giá trị và thứ tự** của collector đối với nguồn có encounter order.

### 12.2. Vì sao `collect` chấp nhận mutation nội bộ?

`Collectors.toList()` có thể dùng những `ArrayList` mutable **độc lập cho từng phần**, rồi gộp chúng. Mutation nội bộ được **đóng gói trong collector** theo hợp đồng reduction và không rò một accumulator chung ra nhiều worker ngoài ý muốn.

Ví dụ một collector ba hàm:

```java
List<String> result = words.parallelStream().collect(
        java.util.ArrayList::new,
        java.util.List::add,
        java.util.List::addAll
);
```

Supplier tạo **mỗi lần một ArrayList mới**. Accumulator thêm vào container được cấp cho nó; combiner hợp nhất các container theo ngữ nghĩa ghép danh sách.

### 12.3. Collector sai do supplier trả cùng một danh sách

```java
// PHẢN VÍ DỤ: supplier dùng chung object.
List<String> shared = new java.util.ArrayList<>();

// List<String> wrong = words.parallelStream().collect(
//     () -> shared,
//     java.util.List::add,
//     java.util.List::addAll
// );
```

Nếu supplier nhiều lần trả **cùng một instance**, các container không còn độc lập. Việc gộp có thể tự gộp dữ liệu với chính nó hoặc gây race. Một phép toán đúng trên **dãy danh sách toán học** không chứng minh đúng trên **cùng một đối tượng mutable bị alias**.

### 12.4. Collector không có thứ tự

`Collectors.toSet()` là ví dụ thu gom kết quả không đòi hỏi thứ tự như danh sách. Nếu thứ tự không thuộc hợp đồng, nên so sánh **quan hệ tập hợp** thay vì chuỗi in ra hoặc thứ tự iterator tình cờ.

`Collectors.toConcurrentMap` là collector **concurrent, unordered**: với phép merge không giao hoán và quy tắc “giữ bản ghi xuất hiện trước”, kết quả có thể không có ý nghĩa xác định theo encounter order. Hãy chọn phép gộp **không nhạy thứ tự** hoặc cấu trúc thuật toán khác.

## 13. Phản ví dụ: dùng mutable accumulator trong `reduce`

Một lỗi rất thường gặp:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = java.util.Arrays.asList("A","B","C");

// PHẢN VÍ DỤ — không dùng khi xử lý song song.
List<String> wrong = words.parallelStream().reduce(
        new ArrayList<String>(),
        (list, word) -> {
            list.add(word);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
);
```

Giải thích lỗi:

1. `identity` là **một đối tượng mutable**, không phải supplier tạo container mới.
2. `accumulator` sửa trực tiếp danh sách nhận vào.
3. `combiner` cũng sửa danh sách, có thể nhận những tham chiếu alias tới cùng một object.
4. Phép toán không còn là phép gộp **giá trị không bị thay đổi**, nên chứng minh Monoid đơn giản không áp dụng.
5. Chạy tuần tự cho đúng danh sách một lần **không chứng minh** chương trình có thể chạy song song đúng.

Thay bằng:

```java
List<String> correct = words.parallelStream()
        .collect(java.util.stream.Collectors.toList());
```

Hoặc nếu cần chắc chắn nhận `ArrayList` mutable:

```java
List<String> mutableCopy = words.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                ArrayList::new
        ));
```

**Không nên sửa lỗi bằng cách chỉ bọc `synchronizedList`**. Khóa làm một số thao tác thread-safe, nhưng không giải quyết tự động việc **identity dùng chung**, tương thích accumulator/combiner hoặc aliasing.

## 14. Phản ví dụ: phép trừ và giá trị đầu khác đơn vị

### 14.1. Phép trừ không kết hợp

```java
int left = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8
```

Vì `left != right`, không thể dùng phép trừ để chứng minh kết quả độc lập cây ghép.

### 14.2. `0` không phải identity của phép trừ

\[
0-a=-a\ne a,\qquad a-0=a.
\]

Identity hai phía không tồn tại như cách lựa chọn `0` cho phép trừ thông thường.

### 14.3. `reduce(10, Integer::sum)` không có identity đúng

```java
// PHẢN VÍ DỤ nếu mục đích là tổng cộng thêm 10 đúng một lần.
int total = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(10, Integer::sum);
```

`10` không trung hòa phép cộng; các phần trung gian có thể đều bắt đầu từ 10. Cách đúng:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(0, Integer::sum);

int totalWithBase = 10 + sum;
```

Mấu chốt: **identity là thành phần của chứng minh**, không chỉ là biến khởi tạo được chọn theo cảm giác.

## 15. Số dấu phẩy động: kết quả “cùng ý nghĩa” nhưng khác bit

Với số thực toán học, phép cộng kết hợp. Với kiểu `double` trên máy tính, việc **làm tròn sau từng phép cộng** có thể khiến:

\[
(a+b)+c\ne a+(b+c).
\]

Ví dụ:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c); // 0.0

System.out.println(left == right); // false
```

Một phép giảm song song có thể chọn cách nhóm khác tuần tự. Do đó **không được suy ra kết quả `double` luôn giống hệt từng bit** chỉ vì trong toán học phép cộng kết hợp.

### 15.1. Những loại tương đương thường dùng

| Mục tiêu | Cách phát biểu phù hợp |
|---|---|
| Đúng từng bit | Kết quả có cùng bit representation theo một thuật toán/quy tắc cố định |
| Sai số tuyệt đối | `abs(actual-expected) <= epsilon`, khi miền giá trị cho phép |
| Sai số tương đối | `abs(a-b) <= eps * scale`, có xử lý trường hợp gần 0 |
| Đúng giá trị thập phân tiền tệ | Dùng biểu diễn/chính sách làm tròn được định nghĩa |
| Tổng số nguyên chính xác | Dùng miền số đủ rộng hoặc `BigInteger` |

Các dấu so sánh ở bảng là mô tả thuật toán, không phải API Java có sẵn. Cần xử lý riêng **NaN, vô cực và signed zero** nếu chúng có thể xuất hiện; một phép kiểm tra sai số thông thường chưa đủ cho mọi `double`.

### 15.2. Đừng cố sửa bằng tăng `epsilon` đến khi test qua

Dung sai phải xuất phát từ **độ chính xác dữ liệu, thuật toán và yêu cầu nghiệp vụ**. Nếu cần số tiền chính xác đến đơn vị nhỏ nhất, chấp nhận sai số cộng dồn tùy ý trong parallel reduction là quyết định không phù hợp.

### 15.3. `Math.addExact` và ngoại lệ phụ thuộc cách nhóm

`Math.addExact` ném `ArithmeticException` khi một phép cộng trung gian tràn. Kết quả cuối có thể vẫn nằm trong `long` dù một cách nhóm khác đi qua trung gian quá lớn:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long c = -1L;

// Math.addExact(Math.addExact(a,b),c) ném lỗi ở a+b.
// Math.addExact(a,Math.addExact(b,c)) trả Long.MAX_VALUE.
```

Điều này cho thấy một phép toán **có thể ném ngoại lệ tùy trung gian** không tự là phép gộp toàn phần và kết hợp trên miền giá trị đang xét, nếu tính tương đương phải bao gồm cả thành công/thất bại. Dùng `BigInteger` làm summary rồi kiểm tra giới hạn **sau khi gộp** có thể phù hợp hơn khi cần tổng chính xác bất kể cách chia.

### 15.4. `BigDecimal` cũng có điều kiện

`BigDecimal.add` không có `MathContext` tính tổng thập phân chính xác trên biểu diễn decimal của các toán hạng. Nhưng **làm tròn trong mỗi bước gộp** có thể khiến kết quả phụ thuộc cây ghép. Nếu cần quy tắc làm tròn, hãy xác định **thời điểm làm tròn**, thường là bước hoàn thiện khi đã có tổng đầy đủ.

## 16. Chứng minh về thứ tự: ordered và unordered

Với phép nối chuỗi:

```java
import java.util.Arrays;

String sequential = Arrays.asList("A", "B", "C")
        .stream()
        .reduce("", String::concat);

String parallel = Arrays.asList("A", "B", "C")
        .parallelStream()
        .reduce("", String::concat);

System.out.println(sequential); // ABC
System.out.println(parallel);   // ABC
```

Nối chuỗi:

- Có tính **kết hợp**.
- Có identity `""`.
- **Không giao hoán**.

Khi nguồn là `List` có encounter order, việc gộp các đoạn theo đúng thứ tự logic cho cùng chuỗi kết quả, dù **thứ tự thực thi** của các worker khác nhau.

### 16.1. Encounter order khác execution order

```text
Encounter order: A -> B -> C
Execution order: task(C), task(A), task(B)  // có thể
Result order:    A -> B -> C               // được bảo toàn theo hợp đồng
```

Không được suy ra rằng callback cho `A` luôn chạy trước `B` chỉ vì kết quả vẫn là `"ABC"`.

### 16.2. Nếu nguồn là `HashSet`?

`HashSet` không hứa encounter order theo nghĩa của `List`. Phép nối chuỗi vẫn kết hợp, nhưng ứng dụng không nên cam kết một chuỗi có thứ tự cụ thể nếu **thứ tự đầu vào không được định nghĩa**.

Nếu mục tiêu là kết quả bất biến với mọi hoán vị:

- Chọn phép gộp **giao hoán**, ví dụ cộng, max hoặc hợp tập, khi phù hợp.
- Hoặc thiết lập một thứ tự **tường minh** trước khi rút gọn.

### 16.3. `unordered()` là một thay đổi hợp đồng

Thêm `unordered()` cho phép pipeline bỏ ràng buộc encounter order khi có thể. Nếu kết quả mang ý nghĩa “bản ghi đến trước”, “top đầu tiên” hoặc “nối đúng thứ tự”, đừng bỏ ràng buộc thứ tự chỉ để hy vọng parallel nhanh hơn.

## 17. Khi các phân vùng không độc lập về dữ liệu

Định lý phân đôi áp dụng trực tiếp nếu tóm tắt của phần có thể tính từ **chính dữ liệu phần ấy** và được gộp bằng một toán tử đúng luật. Một số bài toán cần thêm thông tin ngoài phần hoặc cần nhiều giai đoạn.

### 17.1. Prefix sum

```text
Input: [2,3,5,7]
Prefix: [2,5,10,17]
```

Nếu cắt thành `[2,3]` và `[5,7]`, phần thứ hai có prefix cục bộ `[5,12]`. Muốn prefix toàn cục `[10,17]`, phải cộng **tổng của phần trước** là 5. Đây là bài toán **scan**, không chỉ là một phép reduce trả một giá trị.

Java 8 có `Arrays.parallelPrefix` cho các phép toán phù hợp:

```java
int[] values = { 2, 3, 5, 7 };
java.util.Arrays.parallelPrefix(values, Integer::sum);

System.out.println(java.util.Arrays.toString(values));
// [2, 5, 10, 17]
```

### 17.2. Cửa sổ trượt

```text
Input: [1,2,3,4,5,6]
Sum3:  [6,9,12,15]
```

Nếu cắt tại `[1,2,3] | [4,5,6]`, các cửa sổ `[2,3,4]` và `[3,4,5]` vượt qua ranh giới. Cần **overlap/halo** để đọc dữ liệu sát biên hoặc một summary prefix/suffix đủ thông tin. Đồng thời phải xác định **một nơi sở hữu mỗi kết quả cửa sổ**, tránh đếm trùng.

### 17.3. Top-k và xếp hạng

Một bản tóm tắt top-k cục bộ có thể gộp thành top-k toàn cục nếu:

- Mỗi phần giữ đủ ứng viên.
- Comparator và chính sách phá hòa được định nghĩa rõ.
- Phép gộp summary được chứng minh tương thích với việc xử lý toàn bộ.

Không được lấy thứ tự worker hoàn thành làm một thứ tự xếp hạng nghiệp vụ.

### 17.4. Bài học tổng quát

Khi dữ liệu có quan hệ liên phần, cách sửa **không nhất thiết là từ bỏ song song** mà là **định nghĩa summary hoặc thuật toán nhiều giai đoạn có thể chứng minh**. Một `map` cục bộ không thấy hàng xóm không thể tự tính chính xác mọi cửa sổ vượt ranh giới.

## 18. Nguồn mutable và tính nhất quán của snapshot

Giả sử một thread sửa `ArrayList` trong khi các worker khác đang xử lý `parallelStream` trên nó:

```java
java.util.List<String> source =
        new java.util.ArrayList<>();

// Thread A: source.parallelStream().map(...).collect(...)
// Thread B: source.add(...) / source.remove(...) cùng lúc.
```

Đây không phải cách dùng an toàn theo hợp đồng nguồn/Stream. Kết quả có thể không nhất quán, thiếu phần tử hoặc có ngoại lệ. `ConcurrentModificationException`, nếu xuất hiện, chỉ là cơ chế phát hiện **best effort**, không bảo đảm mọi race đều được bắt.

### 18.1. Chụp nguồn trước khi chạy

Nếu nguồn đã ổn định trong lúc chụp và các phần tử là dữ liệu bất biến như `String`:

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

int total = snapshot.parallelStream()
        .mapToInt(String::length)
        .sum();
```

Kết quả phụ thuộc một **snapshot cấu trúc** không tiếp tục đổi theo `source` sau khi sao chép.

### 18.2. Sao chép không giải quyết race xảy ra trong lúc sao chép

Nếu thread khác sửa `source` **ngay trong constructor `new ArrayList<>(source)`**, quá trình chụp chưa chắc phản ánh một phiên bản nhất quán. Cần một **giao thức đồng bộ**, snapshot API của nguồn hoặc cơ chế quản lý phiên bản.

### 18.3. Snapshot nông khác snapshot sâu

Một `List<Product>` không cho sửa vẫn có thể chứa các `Product` mutable. Nếu thread khác thay đổi trạng thái phần tử trong lúc tính, phép tính có thể thấy nhiều phiên bản khác nhau. Khi cần chứng minh kết quả lặp lại, hãy truyền các **value object bất biến** hoặc chụp phần tử ở độ sâu phù hợp.

## 19. Tương đương về kết quả không bao gồm I/O nếu không thêm giả thiết

Một mapper được phép biên dịch nhưng làm điều này:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

int total = java.util.stream.IntStream.range(0, 100)
        .parallel()
        .map(x -> {
            counter.incrementAndGet(); // Tác dụng phụ.
            return x;
        })
        .sum();
```

Tổng có thể vẫn đúng theo phép cộng, nhưng **trạng thái ngoài** đã thay đổi. `AtomicInteger` bảo đảm tính nguyên tử của phép tăng, không biến callback thành pure function. Số lần gọi callback trung gian và lịch chạy không phải một thứ nên dùng làm hợp đồng nghiệp vụ cho mọi pipeline hoặc tối ưu hóa Stream.

### 19.1. Phản ví dụ nguy hiểm hơn: thanh toán song song

```java
// Minh họa nguy cơ, không phải chương trình có thể chạy độc lập:
// orders.parallelStream()
//       .forEach(order -> gateway.charge(order));
```

Nếu một tác vụ thất bại, những tác vụ khác có thể **đã gửi yêu cầu thanh toán**. `parallelStream` không tạo transaction hay rollback chung. Chứng minh một phép reduce thuần khiết là đúng **không chứng minh** retry I/O là an toàn.

### 19.2. Functional core và imperative shell

Một phương án tổ chức phù hợp:

1. **Imperative shell:** đọc nguồn, kiểm soát phiên bản/snapshot, lấy cấu hình và quản lý lỗi I/O.
2. **Functional core:** xử lý dữ liệu bất biến thành những quyết định hoặc summary thuần khiết, có thể chứng minh khi chia/gộp.
3. **Imperative shell:** ghi kết quả, điều phối transaction, retry, idempotency và xử lý hủy.

Điều này không cấm I/O song song, nhưng giúp phân biệt rõ **tính tương đương của phép tính** với **an toàn của giao thức có tác dụng phụ**.

## 20. Khi ngoại lệ cũng thuộc kết quả quan sát

Nếu mục tiêu chỉ là kết quả khi **mọi phép tính đều thành công**, chứng minh đại số có thể đủ cho một miền dữ liệu xác định. Nhưng nếu mục tiêu còn yêu cầu **cùng loại ngoại lệ, cùng thời điểm lỗi hoặc không có tác dụng phụ sau lỗi**, phải phân tích thêm.

### 20.1. Phép toán partial và ngoại lệ

Ví dụ `Math.addExact` ở phần 15: một cách nhóm ném tràn, cách nhóm khác không ném. Không thể áp dụng luật kết hợp thông thường trên một phép toán **không xác định cho mọi cặp giá trị trong miền** và đòi tương đương về cả thành công/thất bại.

### 20.2. Callback ném ngoại lệ

```java
java.util.stream.Stream.of("1", "bad", "3")
        .parallel()
        .map(Integer::parseInt)
        .reduce(0, Integer::sum);
```

Pipeline có thể ném `NumberFormatException`. Không được suy luận rằng mọi callback khác **chưa chạy** trước khi lỗi được báo. Nếu các callback thuần khiết, điều đó thường chỉ ảnh hưởng chi phí công việc; nếu chúng gọi I/O, tác dụng phụ có thể đã xảy ra.

### 20.3. Chọn hợp đồng lỗi có cấu trúc khi cần

Nếu lỗi parse là một nhánh **dự kiến** của nghiệp vụ, có thể chuyển phần tử thành kiểu kết quả như `Result<Integer, ParseError>` rồi định nghĩa rõ:

- Tích lũy **tất cả lỗi** hay **dừng ở lỗi đầu**?
- Lỗi có cần giữ thứ tự nguồn?
- Có được ghép nhiều lỗi từ nhiều phần không?
- Combiner cho kết quả lỗi có kết hợp không?

Không nên chỉ thêm `try/catch` trong lambda rồi trả 0 nếu điều đó khiến dữ liệu sai bị hiểu thành số hợp lệ.

## 21. Một quy trình kiểm thử bám theo chứng minh

Chứng minh đưa ra **danh sách nghĩa vụ**. Kiểm thử nên phản ánh từng nghĩa vụ, thay vì chỉ chạy song song một lần:

1. **Identity trái/phải:** `combine(e,x)==x` và `combine(x,e)==x`.
2. **Associativity:** `combine(combine(a,b),c)==combine(a,combine(b,c))`.
3. **Compatibility:** `combine(u,accumulate(e,t))==accumulate(u,t)`.
4. **Phân hoạch:** mọi điểm cắt trên nguồn mẫu nhỏ cho cùng summary.
5. **Nguồn rỗng/một phần tử:** xử lý đúng với các phân vùng biên.
6. **Thứ tự:** nếu phép gộp không giao hoán, kết quả được ghép đúng encounter order.
7. **Không phụ thuộc trạng thái:** callback không đổi kết quả theo thread, đồng hồ hoặc dữ liệu mutable ngoài dự kiến.
8. **Số học và lỗi:** kiểm tra overflow, rounding, null và ngoại lệ.
9. **So sánh sequential/parallel:** kiểm tra kết quả theo **quan hệ tương đương nghiệp vụ đã xác định**.

### 21.1. Kiểm tra luật đơn vị và kết hợp

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<BigInteger> samples = Arrays.asList(
        BigInteger.valueOf(-3),
        BigInteger.ZERO,
        BigInteger.valueOf(7)
);

for (BigInteger a : samples) {
    if (!a.add(BigInteger.ZERO).equals(a)
            || !BigInteger.ZERO.add(a).equals(a)) {
        throw new AssertionError("Identity failed");
    }

    for (BigInteger b : samples) {
        for (BigInteger c : samples) {
            BigInteger left = a.add(b).add(c);
            BigInteger right = a.add(b.add(c));

            if (!left.equals(right)) {
                throw new AssertionError("Associativity failed");
            }
        }
    }
}
```

Các mẫu này giúp phát hiện lỗi triển khai, **không thay thế chứng minh trên mọi giá trị** của miền.

### 21.2. Kiểm tra compatibility

```java
java.util.function.BiFunction<BigInteger, Long, BigInteger>
        accumulate =
                (sum, value) -> sum.add(
                        BigInteger.valueOf(value)
                );

java.util.function.BinaryOperator<BigInteger> combine =
        BigInteger::add;

for (long t : new long[] { -2L, 0L, 5L }) {
    for (BigInteger u : samples) {
        BigInteger lhs = combine.apply(
                u, accumulate.apply(BigInteger.ZERO, t)
        );
        BigInteger rhs = accumulate.apply(u, t);

        if (!lhs.equals(rhs)) {
            throw new AssertionError("Compatibility failed");
        }
    }
}
```

### 21.3. Kiểm tra nhiều điểm cắt và nhiều bộ dữ liệu

Chương trình ở phần 11 đã kiểm tra mọi điểm cắt cho một danh sách. Có thể mở rộng bằng **property-based testing**: sinh nhiều dãy nhỏ, nhiều điểm cắt, phân vùng ba hoặc bốn phần, nhiều giá trị biên.

Một bộ kiểm thử tốt bao gồm:

- `[]`, `[x]`, `[x,y]`.
- Dãy dài lẻ/chẵn, phần rỗng, phần chỉ một phần tử.
- Giá trị âm, 0, cực đại/cực tiểu.
- Dãy có trùng phần tử, trùng khóa khi gom Map.
- Nguồn ordered/unordered tùy nghiệp vụ.
- Các dữ liệu dễ gây sai số dấu phẩy động.
- Những tình huống I/O hoặc mutation bị cấm.

### 21.4. Vì sao “chạy 1.000 lần đều đúng” vẫn chưa là chứng minh?

Một triển khai có combiner sai **có thể tình cờ không sử dụng combiner** trong các lần chạy bạn quan sát, hoặc không rơi vào cách chia bộc lộ lỗi. Kiểm thử chứng minh **một số trường hợp cụ thể không thất bại**; lập luận đại số giải thích **vì sao mọi cách nhóm hợp lệ giữ kết quả**.

Phương pháp tốt là kết hợp **chứng minh/kiểm tra luật** với **kiểm thử hồi quy trên dữ liệu thực** và benchmark riêng về hiệu năng.

## 22. Khi nào không thể hoặc không nên tuyên bố tương đương tuyệt đối?

| Tình huống | Phát biểu an toàn hơn |
|---|---|
| Cộng `double` theo cây ghép khác nhau | Tương đương theo chính sách sai số, không mặc định bằng bit |
| `Math.addExact` có thể lỗi ở trung gian | Xác định miền không tràn hoặc tổng hợp bằng kiểu đủ rộng |
| Nguồn bị sửa đồng thời | Chưa chứng minh; cần snapshot/giao thức đồng bộ |
| Hành vi phụ thuộc thời gian, random hoặc thread | Chưa thuần khiết theo đầu vào đã nêu |
| `collect` trả Map không có thứ tự | So sánh nội dung ánh xạ, không dựa vào thứ tự duyệt |
| Thao tác ghép không giao hoán trên nguồn unordered | Cần thứ tự xác định hoặc phép gộp không nhạy thứ tự |
| Lỗi I/O ở một worker | Kết quả lỗi không hàm ý rollback hoặc hủy mọi tác vụ khác |
| Muốn tốc độ nhanh hơn | Cần benchmark; tính đúng đắn không chứng minh hiệu năng |

### 22.1. Tương đương theo đặc tả, không phải luôn theo implementation

Hai chương trình có thể trả cùng giá trị nghiệp vụ nhưng dùng:

- Số lượng task khác nhau.
- Container trung gian thuộc class khác nhau.
- Thứ tự cấp phát khác nhau.
- Đường đi qua compiler/JIT khác nhau.

Những khác biệt này **không nhất thiết** thuộc quan hệ tương đương mà API cần bảo đảm. Ngược lại, nếu ứng dụng đo/ghi chúng thành tác dụng phụ quan sát được, không thể bỏ qua chúng mà không nêu rõ.

## 23. Checklist chứng minh trước khi dùng `parallel()`

Để review một phép xử lý có thể chia/gộp, hãy trả lời theo thứ tự:

1. **Kết quả đúng nghĩa là gì?** Bằng giá trị, bằng thứ tự, bằng Map, bằng tập hay còn xét ngoại lệ/I/O?
2. **Đầu vào là phiên bản nào?** Nguồn có ổn định và được công bố an toàn không?
3. **Phân vùng có đủ và không trùng không?** Có dữ liệu overlap cần tách phần chỉ đọc không?
4. **Tóm tắt của mỗi phần là gì?** Có đủ thông tin để tính kết quả cuối không?
5. **Combiner có đóng trên miền kết quả không?**
6. **Combiner có kết hợp không?** Có phản ví dụ đổi cách nhóm không?
7. **Identity có trung hòa ở cả hai phía không?** Đặc biệt với phần rỗng.
8. **Accumulator có tương thích combiner không?** Với overload ba tham số.
9. **Thứ tự có quan trọng không?** Nếu không giao hoán, ghép có đúng encounter order không?
10. **Callback có thuần khiết/stateless/non-interfering không?** Có alias mutable, I/O, đồng hồ hoặc global state không?
11. **Biểu diễn số có giữ luật cần thiết không?** Overflow, làm tròn, `NaN`, kiểm tra lỗi.
12. **Có bước hoàn thiện đúng một lần không?** Ví dụ chia tổng cho count sau khi gộp.
13. **API Java có phù hợp không?** `reduce` cho giá trị, `collect` cho container, scan hoặc thuật toán nhiều giai đoạn cho phụ thuộc liên phần.
14. **Đã kiểm thử các luật và ca biên chưa?** So sánh tuần tự/song song chỉ là một lớp kiểm thử.
15. **Có thực sự cần song song không?** Benchmark chi phí chia, tính, gộp, bộ nhớ và tranh chấp sau khi bảo đảm đúng.

Chỉ khi các điều kiện liên quan được làm rõ, nhóm phát triển mới có cơ sở **phát biểu và bảo vệ tuyên bố tương đương** trước những thay đổi về số core, lịch chạy hoặc kích thước dữ liệu.

## 24. Bài tập tự kiểm tra

**Câu 1.** Hai chương trình tuần tự và song song đều trả `Map<String,Integer>` chứa cùng các ánh xạ, nhưng thứ tự duyệt khác. Khi nào chúng tương đương và khi nào không?

**Câu 2.** Phát biểu ba giả thiết đại số của một Monoid và giải thích vai trò của chúng trong phép rút gọn song song.

**Câu 3.** Chứng minh trường hợp cơ sở của `fold(P++Q)=fold(P)⊕fold(Q)` khi `Q=[]`.

**Câu 4.** Trong bước quy nạp, vì sao có thể đổi `(fold(P)⊕fold(Q))⊕x` thành `fold(P)⊕(fold(Q)⊕x)`?

**Câu 5.** Nếu có năm phần liên tiếp `P1...P5`, vì sao định lý hai phần có thể được áp dụng cho cả năm phần?

**Câu 6.** Một tổng cộng dùng `reduce(10,Integer::sum)`. Vì sao không thể chứng minh số 10 được cộng đúng một lần khi chạy song song?

**Câu 7.** Viết luật tương thích giữa accumulator, combiner và identity cho `Stream.reduce` ba tham số; giải thích ý nghĩa.

**Câu 8.** Cho `accumulator(u,t)=u+t.length()`, `identity=0`, `combiner(u,v)=u+v`. Hãy chứng minh compatibility bằng phép biến đổi.

**Câu 9.** Tại sao `(left,right)->left` không thể là combiner đúng khi accumulator đang cộng độ dài chuỗi?

**Câu 10.** Vì sao phép nối chuỗi có thể dùng với ordered parallel reduction dù không giao hoán? Điều gì thay đổi nếu nguồn không có encounter order?

**Câu 11.** Một chương trình chia nguồn thành `[1,2,3]` và `[3,4]` để tính tổng. Sai ở điều kiện nào dù dùng `Integer::sum`?

**Câu 12.** Vì sao “trung bình của trung bình nhóm” có thể sai? Nêu summary và finisher phù hợp.

**Câu 13.** Chọn một bộ ba `double` phản ví dụ tính kết hợp. Điều đó ảnh hưởng cách so sánh kết quả tuần tự/song song ra sao?

**Câu 14.** Với `Math.addExact`, làm sao một cách nhóm có thể ném lỗi còn cách khác không, dù tổng cuối hợp lệ?

**Câu 15.** Vì sao dùng một `ArrayList` mutable làm identity của `reduce` có thể sai? API thay thế phù hợp hơn là gì?

**Câu 16.** Một nguồn `ArrayList` bị sửa đồng thời khi gọi `parallelStream()`. Chứng minh về phép cộng có đủ kết luận kết quả đúng không? Vì sao?

**Câu 17.** Vì sao `Summary(sum,count)` với các trường bất biến có thể dễ chứng minh hơn việc gom vào một object mutable được chia sẻ?

**Câu 18.** Hãy kể ít nhất sáu loại kiểm thử bổ sung ngoài việc so sánh một lần kết quả tuần tự và song song.

**Câu 19.** Nếu một task song song ném ngoại lệ sau khi task khác đã gửi email, tính bằng nhau của hai giá trị reduce có nói gì về email đã gửi không?

**Câu 20.** Khi nào một phép tính đúng về đại số vẫn không nên bật `parallel()`? Nêu ít nhất ba yếu tố chi phí.

<details>
<summary>Đáp án gợi ý</summary>

1. Tương đương nếu hợp đồng chỉ yêu cầu tập ánh xạ và dùng quan hệ như `Map.equals`; không tương đương nếu nghiệp vụ yêu cầu thứ tự hiển thị xác định.
2. Phép gộp đóng, có tính kết hợp và có identity hai phía. Đóng giữ kết quả trong miền, kết hợp cho đổi cách nhóm, identity giữ phần rỗng không làm sai tổng hợp.
3. `fold(P++[])=fold(P)` và `fold(P)⊕fold([])=fold(P)⊕e=fold(P)`.
4. Vì `⊕` có tính kết hợp; đó chính là giả thiết cho phép thay dấu ngoặc.
5. Áp dụng định lý cho hai phần đầu, sau đó ghép với phần thứ ba, thứ tư, thứ năm; tính kết hợp cho phép thay cây ghép.
6. `10` không là đơn vị của cộng; mỗi phần có thể khởi tạo bằng 10, khiến phí thêm lặp lại. Dùng identity 0 rồi cộng 10 sau tổng hợp.
7. `combiner(u,accumulator(identity,t))=accumulator(u,t)`. Gộp một summary chỉ chứa t với u phải bằng thêm t trực tiếp vào u.
8. `u+(0+length(t))=u+length(t)`, bằng accumulator trực tiếp.
9. Nó vứt toàn bộ summary phía phải và vi phạm compatibility, nên có thể mất phần dữ liệu khi gộp parallel.
10. Nối chuỗi kết hợp và có identity rỗng; encounter order cho biết thứ tự ghép. Nguồn unordered không bảo đảm một chuỗi theo thứ tự nghiệp vụ trừ khi sắp xếp hoặc đặt lại hợp đồng.
11. Phần tử 3 bị tính hai lần: vi phạm tính không trùng của phân hoạch.
12. Nhóm có kích thước khác nhau; gộp `(sum,count)`, sau đó `sum/count` một lần ở finisher.
13. Ví dụ `(1e16,-1e16,1.0)`: `(a+b)+c=1`, `a+(b+c)=0`. Không mặc định so sánh bằng bit; phải chọn chính sách sai số hoặc thuật toán tính chính xác hơn.
14. Với `a=Long.MAX_VALUE,b=1,c=-1`, `addExact(a,b)` ném lỗi nhưng `addExact(b,c)=0` rồi cộng vào a vẫn hợp lệ. Phép cộng có kiểm tra lỗi không toàn phần trên mọi cặp `long`.
15. Identity là object dùng chung và accumulator sửa nó; aliasing/race phá mô hình gộp giá trị. Dùng `collect` với supplier tạo container riêng.
16. Không. Nguồn có thể bị sửa khi duyệt, vi phạm giả thiết về dữ liệu ổn định/nguồn; associativity không sửa được race của dữ liệu.
17. Summary bất biến được ghép thành giá trị mới; không có alias mutable để worker vô tình sửa cùng một object. Việc chứng minh dựa trên cộng từng thành phần và identity rõ ràng.
18. Ví dụ identity hai phía, associativity, compatibility, mọi điểm cắt, nguồn rỗng, một phần tử, giá trị biên, thứ tự, tràn số/NaN, nguồn mutable, tác dụng phụ, lỗi.
19. Không. Email đã gửi là tác dụng phụ bên ngoài; parallel stream không rollback hay hủy mọi tác vụ khi một tác vụ khác ném lỗi.
20. Ví dụ dữ liệu nhỏ, mỗi tác vụ quá nhẹ, chia nguồn đắt, combiner lớn, tạo quá nhiều object, tranh chấp bộ nhớ, pipeline stateful/ordered gây chi phí cao.

</details>

## Ghi nhớ

- **Tương đương phải có định nghĩa**: cùng giá trị, cùng thứ tự, cùng trạng thái ngoài hay cùng lỗi là những yêu cầu khác nhau.
- **Định lý cốt lõi:** nếu phép gộp có tính kết hợp, identity đúng và dữ liệu được chia/ghép đúng, thì `fold(P++Q)=fold(P)⊕fold(Q)`. Chứng minh bằng quy nạp mở rộng cho mọi số phân vùng hữu hạn.
- **`reduce` ba tham số** còn cần luật tương thích giữa accumulator và combiner; có thể chứng minh bằng một bổ đề trên phép fold bắt đầu từ tóm tắt bất kỳ.
- **Chọn summary đủ thông tin và finisher đúng:** trung bình dùng `(sum,count)` rồi mới chia; đừng gộp trung bình của các nhóm không cùng kích thước.
- **Tính đúng đắn đại số chưa đủ:** cần nguồn nhất quán, không bỏ sót/đếm đôi, thứ tự phù hợp, callback thuần khiết và hợp đồng số học/ngoại lệ rõ ràng.
- **Song song không tự cho kết quả giống bit với `double`**, không tự sửa shared mutable state và không rollback I/O khi có lỗi.
- **Kiểm thử theo nghĩa vụ chứng minh** — identity, associativity, compatibility, mọi điểm cắt, dữ liệu biên — rồi mới benchmark để quyết định có cần `parallel()` hay không.
