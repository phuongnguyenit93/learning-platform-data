# Bác bỏ phát biểu bằng phản ví dụ

Một phát biểu nói “mọi đầu vào hợp lệ đều được xử lý đúng” chỉ cần một đầu vào hợp lệ cho kết quả sai để bị bác bỏ. Tương tự, một mệnh đề toán học dạng “mọi số nguyên đều có tính chất này” sẽ sai nếu tìm được một số nguyên không có tính chất đó.

Trong chương **Phương pháp chứng minh** của nền tảng toán học cho khoa học máy tính, phản ví dụ là công cụ để kiểm tra ranh giới của giả thuyết, phát hiện điều kiện còn thiếu và bác bỏ một lập luận tổng quát. Bài học tập trung vào việc chọn đúng đối tượng, xác minh đầy đủ các điều kiện và trình bày rõ vì sao ví dụ ấy làm phát biểu sai.

## 1. Phản ví dụ là gì?

Đối với một phát biểu phổ dụng:

\[
\forall x\in D\;P(x),
\]

một **phản ví dụ** là phần tử \(a\in D\) sao cho \(P(a)\) sai:

\[
a\in D
\qquad\text{và}\qquad
\neg P(a).
\]

Cơ sở logic là:

\[
\neg\bigl(\forall x\in D\;P(x)\bigr)
\iff
\exists x\in D\;\neg P(x).
\]

Do đó, một phản ví dụ hợp lệ chính là một nhân chứng cho phủ định của phát biểu phổ dụng.

Ví dụ, phát biểu:

> Mọi số nguyên đều là số chẵn.

bị bác bỏ bởi \(3\), vì \(3\in\mathbb Z\) nhưng \(3\) không chẵn.

Không cần liệt kê mọi số lẻ. Một trường hợp vi phạm đã đủ làm lượng từ “mọi” sai.

### 1.1. Ví dụ xác nhận và phản ví dụ có vai trò khác nhau

Kiểm tra \(2,4,6\) đều chẵn không chứng minh mọi số nguyên chẵn. Ba ví dụ xác nhận chỉ cho biết ba trường hợp đúng.

Ngược lại, kiểm tra \(3\) không chẵn đủ để bác bỏ phát biểu phổ dụng. Sự khác biệt xuất phát từ cấu trúc lượng từ, không phụ thuộc vào việc ví dụ lớn hay nhỏ.

## 2. Với mệnh đề kéo theo, phải thỏa giả thiết và làm sai kết luận

Rất nhiều định lý có dạng:

\[
\forall x\in D\;(P(x)\to Q(x)).
\]

Một phản ví dụ cần đồng thời đáp ứng:

\[
a\in D,
\qquad
P(a)\text{ đúng},
\qquad
Q(a)\text{ sai}.
\]

Vì:

\[
\neg(P(a)\to Q(a))
\iff
P(a)\land\neg Q(a).
\]

| Giả thiết \(P(a)\) | Kết luận \(Q(a)\) | Có bác bỏ \(P\to Q\) không? |
|---|---|---|
| Đúng | Đúng | Không |
| Đúng | Sai | Có |
| Sai | Đúng | Không |
| Sai | Sai | Không |

Một trường hợp không thỏa giả thiết nằm ngoài những tình huống mà phát biểu hứa bảo đảm kết luận.

### Ví dụ: không được bỏ qua điều kiện khác \(0\)

Xét phát biểu:

\[
\forall x\in\mathbb R,\quad x\ne0\to x^2>0.
\]

Chọn \(x=0\) không tạo phản ví dụ. Đúng là \(0^2>0\) sai, nhưng giả thiết \(x\ne0\) cũng sai.

Nếu phát biểu bị đổi thành “với mọi số thực \(x\), \(x^2>0\)” thì \(x=0\) lại là phản ví dụ hợp lệ, vì phiên bản đó không có điều kiện loại \(0\).

## 3. Một quy trình tìm và trình bày phản ví dụ

Có thể tiến hành theo năm bước:

1. **Viết rõ phát biểu.** Xác định miền, giả thiết, kết luận và thứ tự lượng từ.
2. **Viết phủ định cần chứng minh.** Điều này cho biết một ứng viên phải thỏa những gì.
3. **Tìm ứng viên.** Thử trường hợp biên, đối tượng nhỏ, cấu trúc bất đối xứng hoặc tình huống làm kết luận khó đúng.
4. **Kiểm tra từng điều kiện.** Ứng viên thuộc đúng miền và thỏa toàn bộ giả thiết chưa?
5. **Chỉ ra chỗ thất bại.** Tính toán hoặc lập luận rõ kết luận sai, rồi kết luận phát biểu ban đầu sai.

Một mẫu trình bày ngắn:

```text
Phát biểu là sai.
Chọn ...
Đối tượng này thuộc miền ... và thỏa các giả thiết vì ...
Nhưng kết luận không đúng vì ...
Vậy đây là một phản ví dụ.
```

Không cần giải thích cách đã nghĩ ra phản ví dụ nếu điều đó không giúp người đọc. Điều cần có là kiểm chứng để họ tự xác nhận được.

## 4. Ví dụ số học: bình phương không bảo toàn thứ tự trên toàn bộ số thực

Xét phát biểu:

\[
\forall a,b\in\mathbb R,\quad a<b\to a^2<b^2.
\]

Chọn:

\[
a=-2,\qquad b=-1.
\]

Ta có:

\[
-2<-1,
\]

nên giả thiết đúng. Nhưng:

\[
a^2=4,
\qquad
b^2=1,
\]

và \(4<1\) sai. Vì vậy, cặp \((-2,-1)\) là phản ví dụ.

### 4.1. Phản ví dụ gợi ý điều kiện cần xem xét

Một phiên bản có thể chứng minh được là:

\[
0\le a<b\to a^2<b^2.
\]

Thật vậy, từ \(0\le a<b\), suy ra \(b-a>0\) và \(b+a>0\). Do đó:

\[
b^2-a^2=(b-a)(b+a)>0.
\]

Vậy \(a^2<b^2\).

Việc tìm ra phản ví dụ không tự chứng minh phiên bản đã sửa. Sau khi thêm điều kiện, vẫn phải đưa ra lập luận cho phát biểu mới.

## 5. Trường hợp biên thường làm lộ phát biểu quá mạnh

Xét:

\[
\forall n\in\mathbb N\;(n^2>n),
\]

với \(\mathbb N=\{0,1,2,\ldots\}\).

Chọn \(n=0\): \(0^2=0\), nên \(0^2>0\) sai. Chọn \(n=1\) cũng cho một phản ví dụ vì \(1^2=1\).

Một phiên bản đúng là:

\[
\forall n\in\mathbb N,\quad n\ge2\to n^2>n.
\]

Với \(n\ge2\), ta có \(n>0\) và \(n-1>0\), nên:

\[
n^2-n=n(n-1)>0.
\]

Khi tìm phản ví dụ, những ứng viên hữu ích thường là:

- \(0\), \(1\), số âm hoặc giá trị sát một ngưỡng.
- Tập rỗng, tập một phần tử hoặc tập có hai phần tử.
- Danh sách rỗng, phần tử lặp, phần tử bằng nhau.
- Trường hợp hai đối tượng trùng nhau khi phát biểu không yêu cầu chúng phân biệt.
- Trường hợp đạt dấu bằng trong một kết luận có dấu bất đẳng thức nghiêm ngặt.

Đây là các hướng tìm kiếm, không phải bảo đảm rằng mọi phát biểu sai đều có phản ví dụ ở một trong những dạng đơn giản ấy.

## 6. Ví dụ tập hợp: một chiều bao hàm không cho đẳng thức

Xét phát biểu:

\[
\forall A,B,\quad A\subseteq B\to A=B.
\]

Chọn:

\[
A=\{1\},
\qquad
B=\{1,2\}.
\]

Mọi phần tử của \(A\) đều thuộc \(B\), nên \(A\subseteq B\) đúng. Tuy nhiên, \(2\in B\) và \(2\notin A\), nên \(A\ne B\).

Đây là phản ví dụ với hai đối tượng: một cặp tập hợp. Không phải phản ví dụ lúc nào cũng là một con số.

Để bác bỏ đẳng thức \(A=B\), chỉ cần tìm một phần tử thuộc một tập mà không thuộc tập kia. Để bác bỏ bao hàm \(A\subseteq B\), hướng của nhân chứng phải là:

\[
\exists x\;(x\in A\land x\notin B).
\]

Một phần tử thuộc \(B\) nhưng không thuộc \(A\) không bác bỏ \(A\subseteq B\); nó bác bỏ chiều bao hàm ngược hoặc đẳng thức.

## 7. Ví dụ quan hệ: chia sẻ kỹ năng không có tính bắc cầu

Gọi \(R(x,y)\) là “người \(x\) và người \(y\) có ít nhất một kỹ năng chung”. Một người đề xuất:

> Nếu \(x\) có kỹ năng chung với \(y\), và \(y\) có kỹ năng chung với \(z\), thì \(x\) có kỹ năng chung với \(z\).

Đây là yêu cầu bắc cầu:

\[
\forall x,y,z,\quad
(R(x,y)\land R(y,z))\to R(x,z).
\]

Xét:

| Người | Kỹ năng |
|---|---|
| An | Java |
| Bình | Java, Python |
| Chi | Python |

Ta có:

- \(R(\text{An},\text{Bình})\) đúng vì cùng biết Java.
- \(R(\text{Bình},\text{Chi})\) đúng vì cùng biết Python.
- \(R(\text{An},\text{Chi})\) sai vì không có kỹ năng chung.

Vậy bộ ba \((\text{An},\text{Bình},\text{Chi})\) bác bỏ tính bắc cầu của quan hệ này.

Để bác bỏ một tính chất của quan hệ, phải kiểm tra đúng toàn bộ mẫu của tính chất đó. Chỉ tìm hai người không có kỹ năng chung không đủ bác bỏ bắc cầu, vì chưa có hai quan hệ tiền đề qua một người trung gian.

## 8. Phản ví dụ cho tính chất của hàm

### 8.1. Bác bỏ tính đơn ánh

Hàm \(f:A\to B\) đơn ánh khi:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\to x_1=x_2.
\]

Muốn bác bỏ, cần hai đầu vào **khác nhau** có cùng đầu ra:

\[
x_1,x_2\in A,
\qquad x_1\ne x_2,
\qquad f(x_1)=f(x_2).
\]

Ví dụ, với \(f:\mathbb Z\to\mathbb Z\), \(f(n)=n^2\):

\[
1\ne-1,
\qquad
f(1)=f(-1)=1.
\]

Do đó \(f\) không đơn ánh.

Chọn cùng một đầu vào hai lần không có tác dụng: \(f(a)=f(a)\) phù hợp hoàn toàn với tính đơn ánh.

### 8.2. Bác bỏ tính toàn ánh

Hàm \(g:A\to B\) toàn ánh khi:

\[
\forall y\in B\;\exists x\in A\;(g(x)=y).
\]

Muốn bác bỏ, cần tìm một \(y\in B\) không có bất kỳ tiền ảnh nào:

\[
\exists y\in B\;\forall x\in A\;(g(x)\ne y).
\]

Ví dụ, với \(g:\mathbb Z\to\mathbb Z\), \(g(n)=2n\), chọn \(y=1\). Không có số nguyên \(n\) nào thỏa \(2n=1\), vì điều đó đòi \(n=1/2\), không thuộc \(\mathbb Z\).

Chỉ cho thấy \(g(0)\ne1\) là chưa đủ. Có thể một đầu vào khác vẫn cho ra \(1\); cần loại trừ tất cả đầu vào trong miền.

## 9. Lượng từ quyết định phản ví dụ phải chứa bao nhiêu thông tin

Không phải mọi phát biểu có lượng từ đều bị bác bỏ bằng một cặp giá trị làm vị từ sai.

| Phát biểu | Điều cần chứng minh để bác bỏ |
|---|---|
| \(\forall x\in X\;P(x)\) | Có một \(a\in X\) với \(\neg P(a)\) |
| \(\forall x\in X\forall y\in Y\;R(x,y)\) | Có một cặp \((a,b)\in X\times Y\) với \(\neg R(a,b)\) |
| \(\forall x\in X\exists y\in Y\;R(x,y)\) | Có một \(a\in X\) khiến mọi \(y\in Y\) đều thất bại |
| \(\exists x\in X\forall y\in Y\;R(x,y)\) | Với mỗi \(x\in X\), có một \(y\in Y\) làm thất bại |
| \(\exists x\in X\;P(x)\) | Mọi \(x\in X\) đều không thỏa \(P\) |

### 9.1. “Mỗi tác vụ có máy phù hợp”

Công thức:

\[
\forall t\in Tasks\;\exists m\in Machines\;Runs(m,t)
\]

không bị bác bỏ chỉ vì có một máy không chạy được một tác vụ. Một máy khác có thể chạy được tác vụ ấy.

Phản ví dụ đúng cần một tác vụ \(t_0\) mà **không máy nào** chạy được:

\[
t_0\in Tasks,
\qquad
\forall m\in Machines\;\neg Runs(m,t_0).
\]

### 9.2. “Có một máy chạy mọi tác vụ”

Để bác bỏ:

\[
\exists m\in Machines\;\forall t\in Tasks\;Runs(m,t),
\]

cần cho thấy mỗi máy đều có ít nhất một tác vụ không chạy được. Tác vụ thất bại có thể khác nhau tùy máy.

Đây không nhất thiết là một tác vụ chung làm mọi máy thất bại. Hai kiểu phủ định tương ứng với hai thứ tự lượng từ khác nhau.

## 10. Phản ví dụ thuật toán: chỉ kiểm tra đầu và cuối không đủ

Giả sử cần kiểm tra một dãy số nguyên có không giảm hay không. Đặc tả là:

\[
Sorted(a)
\iff
\forall i\in\{0,\ldots,n-2\}\;(a_i\le a_{i+1}),
\]

với \(n\) là độ dài dãy. Với \(n=0\) hoặc \(n=1\), tập chỉ số cần kiểm tra rỗng và điều kiện được coi là đúng.

Một thuật toán được đề xuất:

```text
function is_sorted(a):
    if length(a) <= 1:
        return true
    return a[0] <= a[length(a) - 1]
```

Phát biểu cần kiểm tra là:

> Với mọi dãy số nguyên hữu hạn, thuật toán trả về đúng giá trị của `Sorted(a)`.

Chọn:

```text
a = [0, 1, 0]
```

Kiểm tra:

1. Đây là dãy số nguyên hữu hạn, nên thuộc miền đầu vào.
2. Độ dài bằng \(3\), nên thuật toán so sánh phần tử đầu và cuối.
3. So sánh \(0\le0\) đúng, vì vậy thuật toán trả `true`.
4. Nhưng cặp kề nhau ở vị trí \(1,2\) có \(1>0\), nên dãy không không giảm.

Đầu ra của thuật toán khác đặc tả. Dãy `[0, 1, 0]` là phản ví dụ đủ để bác bỏ tính đúng đắn được tuyên bố.

### 10.1. Vì sao đây là phản ví dụ ngắn nhất theo độ dài?

- Dãy độ dài \(0\) hoặc \(1\): thuật toán và đặc tả đều trả Đúng.
- Dãy độ dài \(2\): chỉ có một cặp kề nhau, chính là cặp đầu–cuối. Thuật toán kiểm tra đúng điều kiện cần.
- Dãy độ dài \(3\): có thể xuất hiện một chỗ giảm bên trong mà hai đầu vẫn thỏa thứ tự.

Lập luận này cho thấy độ dài \(3\) là nhỏ nhất có thể gây lỗi cho thuật toán cụ thể trên. Việc tối giản phản ví dụ không cần thiết để bác bỏ, nhưng giúp nhìn rõ thông tin bị bỏ qua.

### 10.2. Phải giữ đúng tiền điều kiện

Nếu một thuật toán tìm kiếm chỉ được cam kết đúng trên dãy đã sắp xếp, dùng dãy chưa sắp xếp không bác bỏ được cam kết đó. Muốn phản bác tính đúng đắn dưới tiền điều kiện, đầu vào phản ví dụ phải thỏa tiền điều kiện.

Nếu cần chứng minh tiền điều kiện quá hạn chế so với nhu cầu sản phẩm, đó là một vấn đề khác với việc bác bỏ một thuật toán trong phạm vi đã đặc tả.

## 11. Tìm kiếm bằng máy có thể hỗ trợ, nhưng phải đọc đúng kết quả

Với các đối tượng hữu hạn nhỏ, có thể dùng mã giả để tìm ứng viên:

```text
for n from 0 to 3:
    for a in every sequence of length n over values {0, 1}:
        expected = check_every_adjacent_pair(a)
        actual = proposed_algorithm(a)
        if actual != expected:
            report a, expected, actual
            stop
```

Khi tìm được một ứng viên, vẫn cần kiểm tra:

- Đối tượng thuộc miền và thỏa tiền điều kiện.
- Phép tính kết quả mong đợi đúng định nghĩa.
- Kết quả quan sát phản ánh đúng thuật toán đang được xét.

Nếu không tìm thấy phản ví dụ trong phạm vi đã duyệt, chỉ có thể kết luận chưa có phản ví dụ trong phạm vi ấy. Không được suy ra đúng trên mọi kích thước hoặc mọi giá trị khi chưa có lập luận bổ sung.

Một kết quả đối chiếu cũng phụ thuộc vào tính đúng của cách tính `expected`. Nếu cả thuật toán và hàm đối chiếu cùng sai theo một cách, việc chúng cho cùng kết quả không chứng minh đặc tả được đáp ứng.

## 12. Với phát biểu tiệm cận, một giá trị lớn chưa chắc đã đủ

Xét định nghĩa:

\[
f\in O(n)
\iff
\exists c>0\;\exists n_0\ge1\;\forall n\ge n_0,
\quad 0\le f(n)\le cn.
\]

Muốn bác bỏ \(f\in O(n)\), cần phủ định đúng chuỗi lượng từ. Với hàm không âm:

\[
\forall c>0\;\forall n_0\ge1\;\exists n\ge n_0,
\quad f(n)>cn.
\]

Vì vậy, chỉ tìm một \(n\) khiến \(f(n)>10n\) chưa đủ. Có thể một hằng số \(c\) lớn hơn hoặc ngưỡng \(n_0\) khác vẫn làm định nghĩa đúng.

Ví dụ, để chứng minh \(n^2\notin O(n)\), lấy \(c>0\) và ngưỡng nguyên \(n_0\ge1\) tùy ý. Chọn một số nguyên \(n\ge n_0\) đồng thời \(n>c\). Khi đó:

\[
n^2>cn.
\]

Mọi lựa chọn hằng số và ngưỡng đều bị một \(n\) thích hợp làm thất bại. Đây là một lập luận tạo phản ví dụ theo từng lựa chọn, phù hợp với phủ định của định nghĩa.

Ví dụ này nhấn mạnh rằng phải viết phủ định trước khi quyết định “một phản ví dụ” cần mang dạng gì.

## 13. Phản ví dụ cho một suy luận cần làm đúng tiền đề và sai kết luận

Đôi khi điều cần bác bỏ là một mẫu suy luận:

\[
P_1,P_2,\ldots,P_k\;\therefore\;C.
\]

Muốn chứng minh suy luận không hợp lệ, cần một cách diễn giải làm **tất cả tiền đề đúng** và **kết luận sai**. Cách diễn giải ấy thường được gọi là một phản mô hình.

Ví dụ, mẫu suy luận:

\[
\exists x\;P(x),
\qquad
\exists x\;Q(x)
\quad\therefore\quad
\exists x\;(P(x)\land Q(x))
\]

không hợp lệ.

Lấy miền \(D=\{1,2\}\), đặt \(P(x)\) là “\(x=1\)” và \(Q(x)\) là “\(x=2\)”. Khi đó:

- \(\exists xP(x)\) đúng, với nhân chứng \(1\).
- \(\exists xQ(x)\) đúng, với nhân chứng \(2\).
- \(\exists x(P(x)\land Q(x))\) sai, vì không phần tử nào đồng thời bằng \(1\) và \(2\).

Phản mô hình cho thấy lỗi nằm ở việc ép hai nhân chứng tồn tại độc lập thành cùng một đối tượng.

## 14. Sau khi tìm được phản ví dụ, có thể kết luận đến đâu?

Phản ví dụ cho biết phát biểu ban đầu sai. Nó không tự cho biết:

- Mọi trường hợp khác đều sai hay đều đúng.
- Điều kiện sửa lại nào là cần và đủ.
- Thuật toán sai trên bao nhiêu phần trăm đầu vào.
- Một phiên bản thay thế chắc chắn đúng.

Sau khi có phản ví dụ, những bước tiếp theo có thể là thu hẹp miền, thêm giả thiết, làm yếu kết luận hoặc sửa thuật toán. Mỗi phiên bản mới vẫn cần được kiểm tra và chứng minh trong phạm vi của nó.

Một phản ví dụ nhỏ thường có giá trị giải thích cao vì loại bỏ chi tiết không liên quan. Có thể thử giảm độ dài dữ liệu, bỏ phần tử hoặc thay giá trị bằng số đơn giản hơn, nhưng phải duy trì cả tính hợp lệ của đầu vào lẫn sự thất bại của kết luận.

## 15. Bài tập có lời giải

### Bài 1: Kiểm tra đúng giả thiết

Phát biểu: “Với mọi \(x\in\mathbb R\), nếu \(x>1\) thì \(x^2>x\).” Chọn \(x=0\) có phải phản ví dụ không?

**Lời giải:** không, vì \(x>1\) sai. Thực tế, phát biểu đúng: khi \(x>1\), cả \(x\) và \(x-1\) đều dương, nên \(x^2-x=x(x-1)>0\).

### Bài 2: Phản ví dụ bằng một cặp số

Bác bỏ: “Với mọi \(a,b\in\mathbb Z\), nếu \(a+b\) chẵn thì \(a\) và \(b\) đều chẵn.”

**Lời giải:** chọn \(a=b=1\). Tổng bằng \(2\), chẵn, nhưng cả hai số đều lẻ. Giả thiết đúng và kết luận sai.

### Bài 3: Bao hàm sai chiều

Cho \(A=\{1\}\), \(B=\{1,2\}\). Phần tử \(2\) có bác bỏ \(A\subseteq B\) không?

**Lời giải:** không. Phần tử \(2\in B\setminus A\) bác bỏ \(B\subseteq A\) và đẳng thức \(A=B\), còn \(A\subseteq B\) vẫn đúng.

### Bài 4: Lượng từ tồn tại bên trong

Muốn bác bỏ \(\forall x\in X\exists y\in YR(x,y)\), tìm được một cặp \((a,b)\) sao cho \(R(a,b)\) sai đã đủ chưa?

**Lời giải:** chưa. Phải tìm một \(a\in X\) mà mọi \(y\in Y\) đều làm \(R(a,y)\) sai. Một giá trị \(b\) thất bại không loại trừ các giá trị khác có thể thành công.

### Bài 5: Tính đơn ánh phụ thuộc miền

Với \(f(x)=x^2\), cặp \((1,-1)\) có bác bỏ tính đơn ánh của \(f:\mathbb N\to\mathbb N\) không, khi \(\mathbb N=\{0,1,2,\ldots\}\)?

**Lời giải:** không, vì \(-1\notin\mathbb N\). Cặp đó hợp lệ để bác bỏ tính đơn ánh trên \(\mathbb Z\), nhưng không thuộc miền của hàm đang xét trên \(\mathbb N\).

### Bài 6: Phản ví dụ của thuật toán

Một hàm trả `true` để kết luận mọi phần tử của danh sách đều dương nếu phần tử đầu tiên dương. Tìm phản ví dụ không rỗng.

**Lời giải:** `[1, 0]`. Phần tử đầu dương, nên hàm trả `true`, nhưng phần tử thứ hai không dương. Danh sách thỏa điều kiện không rỗng và vi phạm kết luận “mọi phần tử đều dương”.

### Bài 7: Tập rỗng

Bác bỏ suy luận: “Mọi phần tử của \(D\) thỏa \(P\), do đó có phần tử của \(D\) thỏa \(P\)” khi không biết \(D\) có phần tử hay không.

**Lời giải:** lấy \(D=\varnothing\). Tiền đề phổ dụng đúng do chân lý rỗng, còn kết luận tồn tại sai. Suy luận cần thêm giả thiết \(D\ne\varnothing\).

### Bài 8: Sửa phát biểu sau phản ví dụ

Phát biểu “\(a<b\) kéo theo \(a^2<b^2\) với mọi số thực” sai. Sau khi tìm phản ví dụ âm, có được khẳng định ngay phiên bản “với \(0\le a<b\), ta có \(a^2<b^2\)” đã đúng không?

**Lời giải:** phản ví dụ chỉ bác bỏ bản cũ. Bản mới cần chứng minh riêng; có thể dùng \(b^2-a^2=(b-a)(b+a)>0\) dưới giả thiết \(0\le a<b\).

## 16. Điểm cần giữ khi sử dụng phản ví dụ

Phản ví dụ phải đánh trúng phát biểu đang xét: đúng miền, đúng toàn bộ giả thiết và sai kết luận. Với mệnh đề có nhiều lượng từ, hãy phủ định công thức trước để biết cần một đối tượng, một bộ đối tượng hay một lập luận cho mọi ứng viên.

Trong khoa học máy tính, một đầu vào hợp lệ cho kết quả trái đặc tả đủ để bác bỏ cam kết đúng trên mọi đầu vào. Khi đã có ví dụ ấy, hãy trình bày rõ dữ liệu, kết quả dự kiến, kết quả thực tế và điều kiện bị vi phạm. Một phản ví dụ được kiểm chứng kỹ vừa bác bỏ một khẳng định sai, vừa chỉ ra nơi cần điều chỉnh mô hình hoặc thuật toán.