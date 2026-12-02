# Tập thương và phân hoạch sinh bởi quan hệ tương đương

Khi coi các chuỗi chỉ khác chữ hoa–chữ thường là cùng một dạng chuẩn, ta không còn xử lý từng chuỗi riêng lẻ. Ta xử lý các nhóm chuỗi có cùng dạng chuẩn. Trong toán học, một quan hệ tương đương xác định những nhóm như vậy; tập gồm tất cả các nhóm được gọi là **tập thương**.

Bài học thuộc chương **Quan hệ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là xây dựng lớp tương đương, chứng minh các lớp tạo một phân hoạch, hiểu phần tử của tập thương và kiểm tra việc sử dụng đại diện. Những ý tưởng này giúp mô hình hóa sự đồng nhất dữ liệu, chuẩn hóa và các thao tác trên nhóm đối tượng được coi là tương đương.

## 1. Quan hệ tương đương là điểm xuất phát

Cho quan hệ \(\sim\) trên tập \(A\). Nó là một **quan hệ tương đương** nếu thỏa:

1. Phản xạ:

\[
\forall a\in A,\quad a\sim a.
\]

2. Đối xứng:

\[
a\sim b\to b\sim a.
\]

3. Bắc cầu:

\[
a\sim b\land b\sim c\to a\sim c.
\]

Ý nghĩa là ta có một tiêu chuẩn nhất quán để xem các đối tượng là tương đương trong ngữ cảnh đang xét. “Tương đương” không nhất thiết là bằng nhau như đối tượng ban đầu.

Ví dụ, \(1\) và \(4\) là hai số khác nhau nhưng có cùng số dư khi chia cho \(3\). Nếu bài toán chỉ quan tâm số dư, chúng được coi là tương đương.

Trước khi xây tập thương, phải kiểm tra đủ ba tính chất. Một tiêu chuẩn “gần giống nhau” chưa chắc là quan hệ tương đương.

## 2. Lớp tương đương của một phần tử

Với \(a\in A\), **lớp tương đương** của \(a\) là:

\[
\boxed{[a]=\{x\in A\mid x\sim a\}.}
\]

Nếu có nhiều quan hệ đang xét, có thể viết \([a]_{\sim}\) để tránh nhầm.

Lớp \([a]\) chứa mọi phần tử được xem là tương đương với \(a\). Bản thân \(a\) là một **đại diện** của lớp.

### 2.1. Lớp không rỗng

Tính phản xạ cho \(a\sim a\), nên:

\[
a\in[a].
\]

Do đó, mọi lớp tương đương được xác định bởi một phần tử \(a\in A\) đều không rỗng.

### 2.2. Một lớp có thể có nhiều đại diện

Nếu \(a\sim b\), thì \(a\) và \(b\) đại diện cho cùng một lớp. Đại diện không phải toàn bộ lớp; nó là một phần tử dùng để gọi tên lớp ấy.

Không có yêu cầu đại diện phải nhỏ nhất hoặc dễ biểu diễn nhất, trừ khi ta bổ sung một quy tắc chọn riêng.

## 3. Khi nào hai lớp bằng nhau?

Một tính chất trung tâm là:

\[
\boxed{[a]=[b]\iff a\sim b.}
\]

### 3.1. Nếu a tương đương b thì hai lớp bằng nhau

Giả sử \(a\sim b\). Lấy \(x\in[a]\), tức \(x\sim a\). Kết hợp \(x\sim a\) và \(a\sim b\), tính bắc cầu cho \(x\sim b\), nên \(x\in[b]\). Vậy \([a]\subseteq[b]\).

Tính đối xứng cho \(b\sim a\), nên lập luận tương tự có \([b]\subseteq[a]\). Do đó \([a]=[b]\).

### 3.2. Nếu hai lớp bằng nhau thì a tương đương b

Vì \(a\in[a]\) và \([a]=[b]\), suy ra \(a\in[b]\). Theo định nghĩa lớp, \(a\sim b\).

Kết quả này cho biết tên đại diện khác nhau không nhất thiết tạo phần tử mới trong tập thương.

## 4. Hai lớp hoặc bằng nhau hoặc rời nhau

Với một quan hệ tương đương, không thể có hai lớp giao nhau một phần mà vẫn khác nhau:

\[
[a]\cap[b]\ne\varnothing
\quad\Longrightarrow\quad
[a]=[b].
\]

**Chứng minh:** chọn \(c\in[a]\cap[b]\). Khi đó \(c\sim a\) và \(c\sim b\). Đối xứng cho \(a\sim c\), rồi bắc cầu cho \(a\sim b\). Theo kết quả mục trước, \([a]=[b]\). \(\square\)

Tương đương:

\[
[a]\ne[b]\Longrightarrow[a]\cap[b]=\varnothing.
\]

Tính chất này là điều bảo đảm mỗi phần tử được phân vào một lớp duy nhất.

## 5. Định nghĩa tập thương

**Tập thương** của \(A\) theo quan hệ \(\sim\) là:

\[
\boxed{A/{\sim}=\{[a]\mid a\in A\}.}
\]

Phần tử của tập thương là **các lớp tương đương**, tức các tập con không rỗng của \(A\).

Có thể nhiều \(a\) tạo cùng một lớp, nhưng tập hợp chỉ giữ một bản của lớp đó.

### Ví dụ hữu hạn: cùng tính chẵn lẻ

Cho:

\[
A=\{1,2,3,4,5,6\},
\]

và \(a\sim b\) khi \(a,b\) cùng tính chẵn lẻ. Ta có:

\[
[1]=[3]=[5]=\{1,3,5\},
\]

\[
[2]=[4]=[6]=\{2,4,6\}.
\]

Vậy:

\[
A/{\sim}=\{\{1,3,5\},\{2,4,6\}\}.
\]

Không phải sáu phần tử \([1],\ldots,[6]\) phân biệt, mà chỉ có hai lớp phân biệt.

Trong ví dụ:

\[
|A|=6,
\qquad
|[1]|=3,
\qquad
|A/{\sim}|=2.
\]

Ba số lượng đếm ba loại đối tượng khác nhau: phần tử ban đầu, phần tử trong một lớp và số lớp.

## 6. Chú ý cấp độ phần tử và tập hợp

Với ví dụ trên:

\[
1\in[1],
\]

\[
[1]\subseteq A,
\]

\[
[1]\in A/{\sim}.
\]

Ba phát biểu đều đúng nhưng có vai trò khác nhau.

Trong mô hình \(A\) là tập các số đang xét, ta không viết \(1\in A/{\sim}\): phần tử của tập thương là các tập \(\{1,3,5\}\), \(\{2,4,6\}\), không phải số \(1\) riêng lẻ.

Cũng không được thay \([1]\) bằng \(1\) trong mọi ngữ cảnh. Một ký hiệu đại diện giúp gọi tên lớp, nhưng đối tượng của tập thương vẫn là cả lớp tương đương.

| Ký hiệu | Loại đối tượng |
|---|---|
| \(a\) | Phần tử của tập ban đầu |
| \([a]\) | Tập các phần tử tương đương với \(a\) |
| \(A/{\sim}\) | Tập gồm các lớp tương đương phân biệt |

## 7. Các lớp tạo một phân hoạch của A

Một phân hoạch là họ các tập con không rỗng, rời nhau từng đôi và có hợp bằng tập ban đầu.

Ta kiểm tra ba điều kiện cho \(A/{\sim}\):

1. **Không rỗng ở từng lớp:** \(a\in[a]\), nên mỗi lớp không rỗng.
2. **Rời nhau từng đôi:** hai lớp khác nhau có giao rỗng.
3. **Bao phủ:** mọi \(a\in A\) thuộc \([a]\), nên:

\[
\bigcup_{B\in A/{\sim}}B=A.
\]

Do đó:

\[
\boxed{A/{\sim}\text{ là một phân hoạch của }A.}
\]

Mỗi phần tử thuộc đúng một lớp. Nó có thể được dùng làm đại diện cho lớp đó, nhưng không thuộc một lớp khác phân biệt.

### 7.1. Các lớp không cần có cùng số phần tử

Trên \(\{1,2,3,4,5\}\), phân theo chẵn lẻ cho một lớp có ba phần tử và một lớp có hai phần tử.

Với \(A\) hữu hạn:

\[
|A|=\sum_{B\in A/{\sim}}|B|.
\]

Chỉ khi đã biết mọi lớp có cùng kích thước \(k>0\), mới được viết số lớp là \(|A|/k\).

## 8. Chiều ngược lại: một phân hoạch sinh quan hệ tương đương

Cho một phân hoạch \(\mathcal P\) của \(A\). Định nghĩa:

\[
a\sim_{\mathcal P}b
\iff
\text{có khối }B\in\mathcal P\text{ chứa cả }a,b.
\]

Quan hệ này:

- Phản xạ vì mỗi \(a\) thuộc một khối.
- Đối xứng vì cùng khối không phụ thuộc thứ tự hai phần tử.
- Bắc cầu vì hai khối cùng chứa một phần tử phải là cùng khối.

Nếu \(B\) là khối duy nhất chứa \(a\), thì:

\[
[a]_{\sim_{\mathcal P}}=B.
\]

Vì vậy:

\[
A/{\sim_{\mathcal P}}=\mathcal P.
\]

Một quan hệ tương đương và phân hoạch do nó sinh ra chứa cùng thông tin về cách chia nhóm. Một cách nói “hai phần tử nào cùng nhóm”, cách kia liệt kê “các nhóm là gì”.

## 9. Ví dụ vô hạn: cùng số dư khi chia cho 3

Trên \(\mathbb Z\), định nghĩa:

\[
a\sim b\iff3\mid(a-b).
\]

Quan hệ này là tương đương:

- Phản xạ: \(a-a=0\) chia hết cho \(3\).
- Đối xứng: nếu \(a-b=3k\), thì \(b-a=3(-k)\).
- Bắc cầu: nếu \(a-b=3k\), \(b-c=3\ell\), thì \(a-c=3(k+\ell)\).

Có ba lớp:

\[
[0]=\{3k\mid k\in\mathbb Z\},
\]

\[
[1]=\{3k+1\mid k\in\mathbb Z\},
\]

\[
[2]=\{3k+2\mid k\in\mathbb Z\}.
\]

Mọi số nguyên có đúng một số dư trong \(\{0,1,2\}\), nên:

\[
\mathbb Z/{\sim}=\{[0],[1],[2]\}.
\]

Chẳng hạn:

\[
[4]=[1],
\qquad
[-1]=[2].
\]

Tập ban đầu vô hạn nhưng tập thương chỉ có ba phần tử. Mỗi phần tử của tập thương lại là một lớp vô hạn.

## 10. Ánh xạ chính tắc từ phần tử đến lớp

Có một hàm tự nhiên:

\[
\pi:A\to A/{\sim},
\qquad
\pi(a)=[a].
\]

Nó thường được gọi là ánh xạ chính tắc đưa phần tử đến lớp tương đương của nó.

Hàm này toàn ánh: theo định nghĩa tập thương, mỗi lớp đều có dạng \([a]\) với một \(a\in A\), nên được \(\pi\) nhận làm giá trị.

Ta có:

\[
\pi(a)=\pi(b)
\iff
[a]=[b]
\iff
 a\sim b.
\]

Những đối tượng tương đương được gộp thành cùng một đầu ra. Hàm \(\pi\) chỉ đơn ánh khi mỗi lớp có một phần tử, tức quan hệ tương đương chính là bằng nhau trên \(A\).

Không cần chọn sẵn một đại diện ưu tiên cho mọi lớp để định nghĩa \(\pi\). Giá trị của nó là cả lớp chứa đầu vào.

## 11. Định nghĩa trên tập thương phải độc lập với đại diện

Giả sử muốn định nghĩa một hàm bằng công thức:

\[
\bar g([a])=g(a),
\]

với \(g:A\to B\). Cần bảo đảm rằng nếu đổi sang đại diện khác của cùng lớp, kết quả không đổi:

\[
\boxed{a\sim b\Longrightarrow g(a)=g(b).}
\]

Khi điều kiện này đúng, \(g\) được gọi là không đổi trên mỗi lớp, và công thức định nghĩa \(\bar g\) là **xác định tốt**.

### 11.1. Một định nghĩa không xác định tốt

Trên các lớp số dư modulo \(3\), thử định nghĩa:

\[
\bar g([n])=n.
\]

Nhưng \([0]=[3]\), trong khi đại diện \(0\) cho kết quả \(0\), đại diện \(3\) cho kết quả \(3\). Cùng một đầu vào của tập thương lại nhận hai kết quả khác nhau, nên công thức không định nghĩa một hàm.

Tương tự, lấy “tính chẵn lẻ của đại diện” cũng không xác định tốt trên các lớp modulo \(3\): \(0\) và \(3\) cùng lớp nhưng khác tính chẵn lẻ.

### 11.2. Một định nghĩa xác định tốt

Đặt \(g(n)\) là số dư trong \(\{0,1,2\}\) khi chia \(n\) cho \(3\). Những số tương đương có cùng số dư, nên:

\[
\bar g([n])=g(n)
\]

xác định tốt. Ba lớp được ánh xạ lần lượt đến \(0,1,2\).

### 11.3. Quan hệ giữa hai hàm

Khi xác định tốt:

\[
g=\bar g\circ\pi.
\]

Có thể tính \(g(a)\) bằng cách đưa \(a\) về lớp \([a]\), rồi xử lý lớp bằng \(\bar g\). Điều này diễn đạt chính xác khi nào một thao tác có thể được thực hiện trên dữ liệu đã gộp theo tương đương.

## 12. Một phép toán trên lớp cũng cần kiểm tra đại diện

Vẫn với quan hệ cùng số dư modulo \(3\), thử định nghĩa:

\[
[a]\oplus[b]=[a+b].
\]

Muốn công thức hợp lệ, cần chứng minh thay đại diện không thay lớp kết quả.

Giả sử \(a'\sim a\), \(b'\sim b\). Khi đó có \(k,\ell\in\mathbb Z\) sao cho:

\[
a'-a=3k,
\qquad
b'-b=3\ell.
\]

Suy ra:

\[
(a'+b')-(a+b)=3(k+\ell).
\]

Vậy \(a'+b'\sim a+b\), tức:

\[
[a'+b']=[a+b].
\]

Do đó phép \(\oplus\) xác định tốt.

Đây là nghĩa vụ cần thực hiện khi chuyển một phép toán từ phần tử sang lớp. Không phải mọi phép toán hay thuộc tính của đại diện đều tự đi xuống tập thương.

## 13. Ứng dụng: chuẩn hóa dữ liệu bằng khóa

Cho một hàm chuẩn hóa đã xác định rõ:

\[
N:S\to K.
\]

Định nghĩa:

\[
s\sim t\iff N(s)=N(t).
\]

Vì bằng nhau của khóa có tính phản xạ, đối xứng và bắc cầu, đây là một quan hệ tương đương.

Ví dụ, với những chuỗi minh họa chỉ dùng chữ cái Latin đơn giản, một quy tắc bỏ khoảng trắng ở hai đầu và chuyển thành chữ thường có thể cho:

```text
N("Java")   = "java"
N("JAVA")   = "java"
N(" Java ") = "java"
```

Ba chuỗi thuộc cùng một lớp theo quy tắc đó.

Các lớp tương ứng một–một với những khóa thực sự xuất hiện trong \(N(S)\):

\[
[s]\longmapsto N(s).
\]

Nhiều biểu diễn ban đầu được gộp thành một nhóm nhận diện bởi khóa chuẩn hóa.

### 13.1. Phải xác định thông tin nào được giữ lại

Nếu chuẩn hóa bỏ khoảng trắng, độ dài chuỗi gốc không nhất thiết không đổi trên lớp. `"Java"` và `" Java "` có cùng khóa nhưng độ dài khác nhau.

Vì vậy, “độ dài đại diện” không tự là một thuộc tính xác định tốt của lớp. “Độ dài khóa chuẩn hóa” lại xác định tốt vì cùng lớp có cùng khóa.

Quy tắc tương đương quyết định những khác biệt nào bị bỏ qua. Trước khi xử lý dữ liệu ở mức lớp, cần kiểm tra thao tác dự kiến có tôn trọng quy tắc đó hay không.

## 14. Các trường hợp biên và giới hạn cần nhớ

### 14.1. Quan hệ bằng nhau

Nếu \(a\sim b\iff a=b\), thì:

\[
[a]=\{a\},
\]

và:

\[
A/{\sim}=\{\{a\}\mid a\in A\}.
\]

Mỗi phần tử có một lớp riêng. Tập thương tương ứng tự nhiên với \(A\), nhưng các phần tử của nó là tập một phần tử, không phải các phần tử gốc theo cùng cách viết.

### 14.2. Mọi phần tử tương đương nhau

Nếu \(A\ne\varnothing\) và \(\sim=A\times A\), thì mọi lớp bằng \(A\), nên:

\[
A/{\sim}=\{A\}.
\]

Tập thương có một phần tử.

### 14.3. Tập ban đầu rỗng

Trên \(A=\varnothing\), quan hệ rỗng thỏa ba tính chất tương đương do không có trường hợp vi phạm. Nhưng không có \(a\in A\) để tạo lớp, nên:

\[
A/{\sim}=\varnothing.
\]

Không phải \(\{\varnothing\}\): lớp tương đương không thể là một khối rỗng.

### 14.4. Một quan hệ gần nhau có thể không sinh phân hoạch theo cách này

Trên \(\{0,1,2\}\), đặt \(aRb\) khi \(|a-b|\le1\). Ta có \(0R1\), \(1R2\), nhưng không có \(0R2\), nên quan hệ không bắc cầu.

Nếu vẫn tạo các tập những phần tử liên hệ với mỗi phần tử, sẽ có \(\{0,1\}\), \(\{0,1,2\}\), \(\{1,2\}\): chúng giao nhau nhưng khác nhau. Đây không phải các lớp của một quan hệ tương đương và không tạo phân hoạch.

## 15. Quy trình xây dựng và sử dụng tập thương

1. Xác định tập ban đầu \(A\) và tiêu chuẩn \(a\sim b\).
2. Chứng minh phản xạ, đối xứng và bắc cầu.
3. Mô tả \([a]\) bằng điều kiện \(x\sim a\).
4. Xác định các lớp phân biệt; tránh liệt kê nhiều đại diện như thể là nhiều lớp.
5. Kiểm tra các lớp bao phủ \(A\) và rời nhau từng đôi.
6. Khi định nghĩa hàm hoặc phép toán trên lớp, kiểm tra độc lập với đại diện.
7. Nêu rõ đang đếm phần tử gốc, phần tử trong một lớp hay số lớp.

Với tập hữu hạn, có thể tạo nhóm theo một khóa chuẩn hóa nếu quan hệ đã được biểu diễn bằng bằng nhau của khóa. Với quan hệ cho trực tiếp bằng điều kiện, việc xác định lớp có thể cần một lập luận toán học thay vì chỉ liệt kê vài ví dụ.

## 16. Bài tập có lời giải

### Bài 1: Tìm lớp và tập thương

Cho \(A=\{0,1,2,3,4,5\}\), \(a\sim b\) khi cùng tính chẵn lẻ. Tìm \([0]\), \([3]\), \(A/{\sim}\).

**Lời giải:**

\[
[0]=\{0,2,4\},
\qquad
[3]=\{1,3,5\},
\]

\[
A/{\sim}=\{\{0,2,4\},\{1,3,5\}\}.
\]

### Bài 2: Đại diện khác nhau

Với quan hệ ở bài 1, \([0]\) và \([4]\) có phải hai phần tử khác nhau của tập thương không?

**Lời giải:** không. Vì \(0\sim4\), ta có \([0]=[4]\). Hai ký hiệu dùng hai đại diện nhưng gọi cùng một lớp.

### Bài 3: Hai lớp có giao

Giả sử \([a]\cap[b]\ne\varnothing\). Có thể hai lớp chỉ giao một phần và vẫn khác nhau không?

**Lời giải:** không, nếu quan hệ thực sự là tương đương. Một phần tử chung cho phép dùng đối xứng và bắc cầu để suy ra \(a\sim b\), từ đó \([a]=[b]\).

### Bài 4: Kiểm tra cấp độ đối tượng

Với \(A/{\sim}=\{\{0,2\},\{1,3\}\}\), đánh giá \(0\in[0]\), \([0]\subseteq A\), \([0]\in A/{\sim}\).

**Lời giải:** cả ba đúng, với \(A=\{0,1,2,3\}\) và quan hệ chẵn lẻ. Mỗi ký hiệu biểu diễn một cấp độ khác nhau.

### Bài 5: Hàm có xác định tốt không?

Trên các lớp cùng số dư modulo \(3\), công thức \(h([n])=n^2\), với đầu ra là số nguyên, có xác định tốt không?

**Lời giải:** không. \([0]=[3]\), nhưng \(0^2=0\ne9=3^2\). Nếu đổi đầu ra thành lớp \([n^2]\), cần kiểm tra lại độc lập với đại diện; đây là một định nghĩa khác.

### Bài 6: Phân hoạch sinh quan hệ

Cho \(\mathcal P=\{\{a,b\},\{c\}\}\). Quan hệ “cùng khối” có những lớp nào?

**Lời giải:** \([a]=[b]=\{a,b\}\), \([c]=\{c\}\). Tập thương đúng bằng \(\mathcal P\).

### Bài 7: Tập thương của tập rỗng

Nếu \(A=\varnothing\), tại sao tập thương không là \(\{\varnothing\}\)?

**Lời giải:** không có phần tử nào để tạo lớp, nên tập các lớp rỗng. Tập \(\{\varnothing\}\) chứa một lớp rỗng, trong khi mọi lớp tương đương của một phần tử phải chứa chính phần tử đó và do vậy không rỗng.

### Bài 8: Thuộc tính sau chuẩn hóa

Nếu hai chuỗi tương đương khi có cùng kết quả bỏ khoảng trắng đầu–cuối, độ dài chuỗi gốc có xác định tốt trên lớp không?

**Lời giải:** không nói chung. `"a"` và `" a "` cùng lớp nhưng có độ dài khác nhau. Độ dài của kết quả chuẩn hóa thì không đổi trên mỗi lớp.

## 17. Điều cần giữ khi làm việc với tập thương

Tập thương chứa các lớp tương đương, không chứa riêng các đại diện. Tính phản xạ, đối xứng và bắc cầu bảo đảm các lớp không rỗng, rời nhau từng đôi và bao phủ tập ban đầu. Vì vậy, tập thương chính là phân hoạch sinh bởi quan hệ tương đương.

Khi chuyển một thao tác sang mức lớp, hãy thử thay đại diện bằng một phần tử tương đương. Nếu kết quả thay đổi, công thức chưa xác định tốt. Kiểm tra này là cầu nối giữa mô hình gộp đối tượng bằng quan hệ và việc xử lý dữ liệu một cách nhất quán.