# Nguyên lý thứ tự tốt của số tự nhiên

Khi một bài toán nói rằng “trong tất cả các đối tượng thỏa điều kiện, hãy chọn đối tượng nhỏ nhất”, ta cần một lý do toán học bảo đảm đối tượng nhỏ nhất đó thực sự tồn tại. Với số tự nhiên, lý do này được cung cấp bởi **nguyên lý thứ tự tốt**: mọi tập con không rỗng của tập số tự nhiên đều có phần tử nhỏ nhất.

Nguyên lý thứ tự tốt là nền tảng quan trọng của toán rời rạc. Nó liên hệ chặt chẽ với quy nạp toán học, phương pháp phản chứng bằng phản ví dụ nhỏ nhất và lập luận giảm dần. Trong khoa học máy tính, nguyên lý này giúp chứng minh các thuật toán kết thúc khi mỗi bước làm giảm một đại lượng nguyên không âm, đồng thời hỗ trợ chứng minh sự tồn tại của nghiệm hoặc cấu trúc có kích thước nhỏ nhất.

## 1. Thứ tự trên tập số tự nhiên

### 1.1. Miền số tự nhiên

Trong bài học này, dùng quy ước:

\[
\mathbb{N}=\{0,1,2,3,\ldots\}.
\]

Một số tài liệu dùng \(\mathbb{N}=\{1,2,3,\ldots\}\). Nguyên lý thứ tự tốt vẫn đúng với cả hai quy ước; chỉ cần điều chỉnh phần tử đầu tiên khi trình bày chứng minh quy nạp.

Quan hệ thứ tự thông thường trên \(\mathbb{N}\) cho phép so sánh hai số bất kỳ. Với \(a,b\in\mathbb{N}\), luôn xảy ra đúng một trong ba trường hợp:

\[
a<b,\qquad a=b,\qquad a>b.
\]

Ta viết \(a\leq b\) nếu \(a<b\) hoặc \(a=b\).

### 1.2. Phần tử nhỏ nhất

Cho tập con \(S\subseteq\mathbb{N}\). Một phần tử \(m\in S\) được gọi là **phần tử nhỏ nhất** (least element, minimum) của \(S\) nếu:

\[
\forall x\in S,\quad m\leq x.
\]

Điều kiện này gồm hai ý:

- \(m\) phải thuộc chính tập \(S\).
- Mọi phần tử của \(S\) đều lớn hơn hoặc bằng \(m\).

Nếu một phần tử nhỏ nhất tồn tại thì nó là duy nhất. Thật vậy, nếu \(m_1,m_2\in S\) đều nhỏ nhất, ta có \(m_1\leq m_2\) và \(m_2\leq m_1\), suy ra \(m_1=m_2\).

Ví dụ:

- \(S=\{4,7,10,15\}\) có phần tử nhỏ nhất là 4.
- \(S=\{2,4,6,8,\ldots\}\) có phần tử nhỏ nhất là 2.
- \(S=\{n\in\mathbb{N}\mid n\geq 12\}\) có phần tử nhỏ nhất là 12.
- \(S=\{0,3,6,9,\ldots\}\) có phần tử nhỏ nhất là 0.

Tập không cần hữu hạn mới có phần tử nhỏ nhất. Các ví dụ vô hạn ở trên đều có phần tử nhỏ nhất.

### 1.3. Phân biệt phần tử nhỏ nhất và phần tử tối tiểu

Trong một tập có thứ tự toàn phần như \(\mathbb{N}\), phần tử nhỏ nhất cũng là phần tử tối tiểu. Tuy nhiên, hai khái niệm không giống nhau trong mọi quan hệ thứ tự.

- **Nhỏ nhất:** không có phần tử nào trong tập nhỏ hơn nó; nó phải nhỏ hơn hoặc bằng tất cả phần tử còn lại.
- **Tối tiểu (minimal):** không có phần tử nào khác trong tập đứng trước nó theo quan hệ thứ tự đang xét. Các phần tử khác có thể không so sánh được với nó.

Ví dụ, xét tập các cặp số \(\{(0,1),(1,0)\}\) với thứ tự từng thành phần:

\[
(a,b)\preceq(c,d)
\quad\Longleftrightarrow\quad
a\leq c\land b\leq d.
\]

Hai phần tử \((0,1)\) và \((1,0)\) đều tối tiểu, nhưng không phần tử nào nhỏ hơn hoặc bằng phần tử còn lại. Tập này không có phần tử nhỏ nhất. Vì vậy, không nên đồng nhất “nhỏ nhất” và “tối tiểu” khi làm việc với thứ tự bộ phận.

## 2. Phát biểu nguyên lý thứ tự tốt

### 2.1. Nội dung nguyên lý

**Nguyên lý thứ tự tốt của số tự nhiên (Well-Ordering Principle):**

\[
\boxed{
\text{Mọi tập con không rỗng của }\mathbb{N}
\text{ đều có phần tử nhỏ nhất.}
}
\]

Viết bằng ký hiệu:

\[
\forall S\subseteq\mathbb{N},\quad
S\ne\varnothing
\rightarrow
\exists m\in S,\;\forall x\in S,\;m\leq x.
\]

Nguyên lý khẳng định sự tồn tại của một phần tử nhỏ nhất trong mọi tập con không rỗng, kể cả tập con vô hạn. Đây là tính chất đặc biệt của tập số tự nhiên với thứ tự thông thường.

### 2.2. Vì sao điều kiện không rỗng là cần thiết?

Tập rỗng \(\varnothing\) không có phần tử nào, nên không thể có phần tử nhỏ nhất. Vì vậy, điều kiện \(S\ne\varnothing\) là thiết yếu.

Khi chứng minh một tập có phần tử nhỏ nhất, bước đầu tiên thường là xác nhận tập đó không rỗng. Có thể làm điều này bằng cách đưa ra một phần tử cụ thể thuộc tập.

Ví dụ, với:

\[
S=\{n\in\mathbb{N}\mid n^2\geq 20\},
\]

ta thấy \(5\in S\), nên \(S\ne\varnothing\). Theo nguyên lý thứ tự tốt, \(S\) có một phần tử nhỏ nhất. Trong ví dụ này, phần tử nhỏ nhất là 5: mọi \(n\in\mathbb{N}\) nhỏ hơn 5 đều có \(n^2\leq16<20\).

### 2.3. Tính chất không đúng cho mọi tập có thứ tự

Không phải cứ có thứ tự là tập đó có nguyên lý thứ tự tốt.

- Tập số nguyên \(\mathbb{Z}\) không có tính chất này: tập \(\{\ldots,-3,-2,-1\}\) không có phần tử nhỏ nhất.
- Tập số hữu tỉ dương \(\mathbb{Q}_{>0}\) cũng không có tính chất này: tập \(\{q\in\mathbb{Q}\mid 0<q<1\}\) không có phần tử nhỏ nhất, vì với mỗi \(q\) trong tập, \(q/2\) cũng thuộc tập và nhỏ hơn \(q\).
- Tập số thực \(\mathbb{R}\) với thứ tự thông thường cũng không có tính chất này, vì tập các số thực nằm giữa 0 và 1 không có phần tử nhỏ nhất.

Điểm quyết định là trong \(\mathbb{N}\), không thể tiếp tục đi xuống vô hạn bằng cách luôn chọn một số tự nhiên nhỏ hơn số hiện tại.

## 3. Cách dùng nguyên lý thứ tự tốt

### 3.1. Chứng minh tồn tại phần tử nhỏ nhất

Khi đã có một tập con \(S\subseteq\mathbb{N}\) và biết \(S\ne\varnothing\), có thể kết luận ngay rằng \(S\) có phần tử nhỏ nhất.

Quy trình:

1. Xác định rõ tập \(S\) và miền của các phần tử.
2. Chứng minh \(S\subseteq\mathbb{N}\).
3. Đưa ra một nhân chứng để chứng minh \(S\ne\varnothing\).
4. Áp dụng nguyên lý thứ tự tốt để kết luận tồn tại \(m\in S\) sao cho mọi \(x\in S\) đều thỏa \(m\leq x\).

Ví dụ, xét tập các số tự nhiên lớn hơn 10 và chia hết cho 7:

\[
S=\{n\in\mathbb{N}\mid n>10\land 7\mid n\}.
\]

Ta có \(14\in S\), nên \(S\ne\varnothing\). Mọi phần tử của \(S\) đều là số tự nhiên. Do đó \(S\) có phần tử nhỏ nhất. Ở đây phần tử nhỏ nhất là 14, vì các số tự nhiên lớn hơn 10 nhưng nhỏ hơn 14 không chia hết cho 7; để kết luận sự tồn tại theo nguyên lý thì chưa cần xác định chính xác giá trị đó.

### 3.2. Chọn phản ví dụ nhỏ nhất

Một ứng dụng rất mạnh là chứng minh một mệnh đề bằng cách giả sử nó sai, rồi chọn **phản ví dụ nhỏ nhất**.

Mẫu lập luận:

1. Giả sử mệnh đề cần chứng minh sai.
2. Tạo tập \(C\) gồm tất cả các số tự nhiên là phản ví dụ.
3. Chứng minh \(C\ne\varnothing\).
4. Theo nguyên lý thứ tự tốt, chọn phản ví dụ nhỏ nhất \(m\in C\).
5. Dùng tính nhỏ nhất của \(m\) để chứng minh các trường hợp nhỏ hơn đều không phải phản ví dụ.
6. Từ các trường hợp nhỏ hơn và giả thiết bài toán, suy ra \(m\) cũng không thể là phản ví dụ. Mâu thuẫn.
7. Kết luận không có phản ví dụ, nên mệnh đề đúng.

Kỹ thuật này thường được gọi là **phương pháp phản chứng bằng phản ví dụ nhỏ nhất** (proof by least counterexample). Nó đặc biệt hữu ích khi tính chất tại \(n\) có thể suy ra từ những giá trị nhỏ hơn \(n\).

### 3.3. Ví dụ: biểu diễn số tự nhiên bằng tổng các lũy thừa của 2

Ta chứng minh mọi số nguyên dương \(n\) đều có thể viết thành tổng của một số hữu hạn các lũy thừa **khác nhau** của 2. Chẳng hạn:

\[
13=2^3+2^2+2^0=8+4+1.
\]

Giả sử mệnh đề sai với ít nhất một số nguyên dương. Xét tập:

\[
C=\{n\in\mathbb{N}\mid n\geq1
\text{ và }n\text{ không có biểu diễn như trên}\}.
\]

Theo giả sử, \(C\ne\varnothing\). Chọn phần tử nhỏ nhất \(m\in C\). Vì \(1=2^0\), ta có \(m>1\).

Xét hai trường hợp:

- **Nếu \(m\) chẵn:** viết \(m=2k\). Khi đó \(1\leq k<m\). Vì \(m\) là phản ví dụ nhỏ nhất, \(k\) có biểu diễn thành tổng các lũy thừa 2 khác nhau:

  \[
  k=\sum_{j\in J}2^j.
  \]

  Nhân hai vế với 2:

  \[
  m=\sum_{j\in J}2^{j+1}.
  \]

  Các số mũ \(j+1\) vẫn khác nhau, nên đây là biểu diễn hợp lệ của \(m\).

- **Nếu \(m\) lẻ:** vì \(m>1\), viết \(m=2k+1\) với \(1\leq k<m\). Theo tính nhỏ nhất, \(k\) có biểu diễn:

  \[
  k=\sum_{j\in J}2^j.
  \]

  Do đó:

  \[
  m=1+2k=2^0+\sum_{j\in J}2^{j+1}.
  \]

  Các số mũ trong tổng thứ hai đều ít nhất bằng 1 và khác nhau; chúng cũng khác số mũ 0 của số hạng đầu tiên. Vì vậy, đây cũng là biểu diễn hợp lệ của \(m\).

Trong cả hai trường hợp, \(m\) đều có biểu diễn thành tổng các lũy thừa 2 khác nhau, trái với \(m\in C\). Vậy \(C\) rỗng và mệnh đề đúng.

Lập luận này cũng gợi ý cách xây dựng biểu diễn nhị phân: nếu số chẵn, bỏ bit cuối bằng 0 rồi chia cho 2; nếu số lẻ, tách bit cuối bằng 1 rồi lấy phần còn lại chia cho 2.

## 4. Mối liên hệ với quy nạp toán học

Nguyên lý thứ tự tốt và quy nạp toán học là hai cách diễn đạt tương đương về nền tảng đối với số tự nhiên. Một bên nói về phần tử nhỏ nhất của tập không rỗng; bên kia nói rằng tính chất đúng ở bước đầu và được duy trì qua bước kế tiếp thì đúng ở mọi bước.

### 4.1. Từ nguyên lý thứ tự tốt suy ra quy nạp

Xét mệnh đề \(P(n)\) với mọi \(n\geq n_0\), trong đó \(n_0\in\mathbb{N}\). Giả sử:

1. **Cơ sở:** \(P(n_0)\) đúng.
2. **Bước quy nạp:** với mọi \(k\geq n_0\), nếu \(P(k)\) đúng thì \(P(k+1)\) đúng.

Ta chứng minh \(P(n)\) đúng với mọi \(n\geq n_0\) bằng nguyên lý thứ tự tốt.

**Chứng minh.** Giả sử ngược lại rằng có ít nhất một số \(n\geq n_0\) làm \(P(n)\) sai. Xét tập phản ví dụ:

\[
C=\{n\in\mathbb{N}\mid n\geq n_0\land\neg P(n)\}.
\]

Theo giả sử, \(C\ne\varnothing\). Nguyên lý thứ tự tốt cho phép chọn phần tử nhỏ nhất \(m\in C\).

Do \(P(n_0)\) đúng, \(m\ne n_0\), nên \(m>n_0\) và \(m-1\geq n_0\). Vì \(m\) là phản ví dụ nhỏ nhất, \(m-1\notin C\), tức \(P(m-1)\) đúng. Áp dụng bước quy nạp, ta suy ra \(P(m)\) đúng. Điều này mâu thuẫn với \(m\in C\).

Vậy \(C\) rỗng và \(P(n)\) đúng với mọi \(n\geq n_0\). \(\square\)

### 4.2. Từ quy nạp suy ra nguyên lý thứ tự tốt

Ta cũng có thể chứng minh nguyên lý thứ tự tốt bằng quy nạp.

Giả sử có một tập \(S\subseteq\mathbb{N}\) không rỗng nhưng không có phần tử nhỏ nhất. Xét mệnh đề:

\[
P(n): S\cap\{0,1,\ldots,n\}=\varnothing.
\]

Nói cách khác, \(P(n)\) khẳng định không có phần tử nào của \(S\) nhỏ hơn hoặc bằng \(n\).

**Cơ sở \(n=0\):** Nếu \(0\in S\), thì 0 là phần tử nhỏ nhất của \(S\), trái với giả sử. Do đó \(0\notin S\), và \(P(0)\) đúng.

**Bước quy nạp:** Giả sử \(P(n)\) đúng. Nếu \(n+1\in S\), thì không có phần tử nào của \(S\) nhỏ hơn hoặc bằng \(n\), trong khi \(n+1\in S\). Vì vậy \(n+1\) sẽ là phần tử nhỏ nhất của \(S\), mâu thuẫn với giả sử. Suy ra \(n+1\notin S\), và \(P(n+1)\) đúng.

Theo quy nạp, \(P(n)\) đúng với mọi \(n\in\mathbb{N}\). Nhưng \(S\ne\varnothing\), nên chọn một \(a\in S\). Mệnh đề \(P(a)\) nói rằng không có phần tử nào của \(S\) nhỏ hơn hoặc bằng \(a\), trong khi \(a\in S\). Mâu thuẫn.

Vậy mọi tập con không rỗng của \(\mathbb{N}\) đều có phần tử nhỏ nhất. \(\square\)

Hai hướng chứng minh cho thấy nguyên lý thứ tự tốt và quy nạp toán học có cùng sức mạnh khi mô tả cấu trúc số tự nhiên.

### 4.3. Liên hệ với quy nạp mạnh

Quy nạp mạnh có giả thiết quy nạp rộng hơn: để chứng minh \(P(n)\), ta được phép giả sử \(P(k)\) đúng với mọi \(k<n\) trong miền đang xét.

Nguyên lý thứ tự tốt giải thích trực tiếp cách lập luận này. Nếu có phản ví dụ, chọn phản ví dụ nhỏ nhất \(m\). Mọi trường hợp nhỏ hơn \(m\) đều đúng; vì thế, nếu điều kiện của bài cho phép suy ra \(P(m)\) từ tất cả trường hợp nhỏ hơn, ta có mâu thuẫn.

Do đó, khi một bài toán ở kích thước \(n\) phụ thuộc vào nhiều kích thước nhỏ hơn, quy nạp mạnh hoặc phản ví dụ nhỏ nhất thường là cách tổ chức chứng minh tự nhiên.

## 5. Nguyên lý thứ tự tốt và lập luận giảm dần

### 5.1. Không thể giảm vô hạn trong số tự nhiên

Không tồn tại một dãy vô hạn các số tự nhiên giảm nghiêm ngặt:

\[
n_0>n_1>n_2>\cdots.
\]

Giả sử có dãy như vậy và xét tập:

\[
S=\{n_0,n_1,n_2,\ldots\}.
\]

Tập \(S\) không rỗng, nên theo nguyên lý thứ tự tốt có phần tử nhỏ nhất \(m\). Vì \(m\) xuất hiện ở một vị trí nào đó, giả sử \(m=n_k\), nhưng phần tử kế tiếp \(n_{k+1}<n_k=m\) cũng thuộc \(S\). Điều này mâu thuẫn với tính nhỏ nhất của \(m\).

Vì vậy, một quá trình không thể tiếp tục giảm nghiêm ngặt mãi nếu mỗi giá trị đều thuộc \(\mathbb{N}\).

### 5.2. Chứng minh thuật toán kết thúc bằng đại lượng giảm

Trong khoa học máy tính, ta thường gán cho mỗi trạng thái của thuật toán một đại lượng gọi là **hàm biến thiên** hoặc **variant**:

\[
V:\text{trạng thái}\rightarrow\mathbb{N}.
\]

Để chứng minh vòng lặp kết thúc, có thể chứng minh:

1. Giá trị ban đầu \(V\) thuộc \(\mathbb{N}\).
2. Mỗi lần thực hiện một bước lặp, nếu vòng lặp chưa kết thúc thì \(V\) giảm nghiêm ngặt.
3. Không có giá trị âm hoặc giá trị ngoài miền \(\mathbb{N}\) trong quá trình đó.

Nếu thuật toán không kết thúc, ta sẽ có một dãy vô hạn các giá trị \(V_0>V_1>V_2>\cdots\), trái với nguyên lý thứ tự tốt. Vì vậy, thuật toán phải kết thúc.

Ví dụ, xét một vòng lặp trừ 1 khỏi biến đếm:

    remaining = n
    while remaining > 0:
        remaining -= 1

Với tiền điều kiện \(n\in\mathbb{N}\), chọn:

\[
V=\text{remaining}.
\]

Ở mỗi vòng lặp, remaining là số tự nhiên dương và giảm đúng 1. Khi nó bằng 0, điều kiện vòng lặp sai. Không thể có vô hạn lần giảm trong \(\mathbb{N}\), nên vòng lặp kết thúc sau hữu hạn bước.

Trong chương trình thực tế, cần chứng minh thêm rằng phép cập nhật thật sự làm giảm variant ở mọi trạng thái chưa kết thúc. Chỉ quan sát thấy một số lần chạy đều giảm không đủ để chứng minh cho mọi đầu vào.

### 5.3. Ví dụ: thuật toán Euclid

Thuật toán Euclid tìm ước chung lớn nhất của hai số nguyên không âm bằng phép chia có dư. Với \(a\geq b>0\), ta viết:

\[
a=qb+r,\qquad 0\leq r<b.
\]

Sau đó thay cặp \((a,b)\) bằng \((b,r)\). Nếu \(r=0\), thuật toán dừng; nếu không, tiếp tục với cặp mới.

Để chứng minh thuật toán kết thúc, chọn variant là số thứ hai của cặp hiện tại. Ở mỗi bước chưa kết thúc, số dư \(r\) thỏa:

\[
0<r<b.
\]

Vì \(r\) là số tự nhiên và nhỏ hơn \(b\), variant giảm nghiêm ngặt. Theo nguyên lý thứ tự tốt, không thể có vô hạn bước như vậy. Do đó thuật toán Euclid kết thúc.

Lập luận này chứng minh sự kết thúc. Tính đúng của kết quả \(\gcd(a,b)\) cần thêm một chứng minh riêng về tính bất biến của ước chung khi thay \((a,b)\) bằng \((b,r)\).

## 6. Ứng dụng chứng minh sự tồn tại trong số học

### 6.1. Mọi số nguyên lớn hơn 1 đều có ước nguyên tố

Ta chứng minh rằng với mọi số nguyên \(n>1\), tồn tại một số nguyên tố \(p\) sao cho \(p\mid n\).

**Chứng minh.** Cố định \(n>1\) và xét tập:

\[
S=\{d\in\mathbb{N}\mid d>1\land d\mid n\}.
\]

Tập \(S\) không rỗng vì \(n\mid n\), nên \(n\in S\). Theo nguyên lý thứ tự tốt, chọn phần tử nhỏ nhất \(d\in S\).

Ta chứng minh \(d\) là số nguyên tố. Nếu \(d\) không nguyên tố, do \(d>1\), tồn tại hai số nguyên \(a,b\) sao cho:

\[
d=ab,\qquad 1<a<d,\qquad 1<b<d.
\]

Vì \(d\mid n\), tồn tại \(k\in\mathbb{Z}\) sao cho \(n=dk\). Thay \(d=ab\):

\[
n=abk=a(bk).
\]

Do đó \(a\mid n\), và \(1<a<d\), nên \(a\in S\) nhỏ hơn \(d\). Điều này mâu thuẫn với việc \(d\) là phần tử nhỏ nhất của \(S\).

Vậy \(d\) phải là số nguyên tố và \(d\mid n\). \(\square\)

Chứng minh này là ví dụ điển hình của việc tạo một tập ứng viên, chứng minh tập không rỗng rồi chọn ứng viên nhỏ nhất để loại trừ khả năng nó còn có cấu trúc đơn giản hơn.

### 6.2. Dạng tổng quát của lập luận tối tiểu

Nhiều chứng minh số học có cấu trúc tương tự:

- Tạo tập các đối tượng thỏa điều kiện cần nghiên cứu.
- Dùng nguyên lý thứ tự tốt để chọn đối tượng có kích thước hoặc giá trị nhỏ nhất.
- Giả sử đối tượng đó chưa có tính chất mong muốn.
- Phân rã hoặc biến đổi nó để tạo một đối tượng nhỏ hơn nhưng vẫn thuộc tập.
- Mâu thuẫn với tính nhỏ nhất.

Điều cần kiểm tra cẩn thận là đối tượng mới phải thực sự thuộc tập ban đầu. Nếu bước biến đổi làm mất một điều kiện của tập, mâu thuẫn không hợp lệ.

## 7. Cách trình bày một chứng minh bằng phần tử nhỏ nhất

Một bài chứng minh dùng nguyên lý thứ tự tốt thường có thể trình bày theo mẫu:

    Giả sử mệnh đề cần chứng minh sai.
    Xét C là tập tất cả các số tự nhiên là phản ví dụ.
    Vì có phản ví dụ nên C không rỗng.
    Theo nguyên lý thứ tự tốt, C có phần tử nhỏ nhất m.
    Từ tính nhỏ nhất, mọi số tự nhiên nhỏ hơn m đều không phải phản ví dụ.
    Dùng giả thiết và các trường hợp nhỏ hơn để suy ra m cũng không phải phản ví dụ.
    Mâu thuẫn với m thuộc C.
    Vậy mệnh đề ban đầu đúng.

Trước khi kết luận, hãy kiểm tra:

- Phản ví dụ được giả sử có thuộc \(\mathbb{N}\) không?
- Tập phản ví dụ có thực sự không rỗng theo giả sử không?
- Đã chọn phần tử nhỏ nhất của đúng tập đó chưa?
- Mọi trường hợp nhỏ hơn có nằm trong miền mà giả thiết cho phép sử dụng không?
- Đối tượng được tạo ra cuối cùng có thỏa tất cả điều kiện để thuộc tập phản ví dụ không?

## 8. Những nhầm lẫn thường gặp

- **Quên điều kiện tập không rỗng:** nguyên lý không khẳng định tập rỗng có phần tử nhỏ nhất.
- **Nhầm tập con của \(\mathbb{N}\) với tập con của \(\mathbb{Z}\):** nguyên lý thứ tự tốt không áp dụng trực tiếp cho mọi tập số nguyên.
- **Nhầm phần tử nhỏ nhất với phần tử tối tiểu:** trong thứ tự bộ phận, một tập có thể có nhiều phần tử tối tiểu mà không có phần tử nhỏ nhất.
- **Chọn sai miền:** tập ứng viên phải là tập con của số tự nhiên theo thứ tự thông thường.
- **Không chứng minh tập phản ví dụ không rỗng:** nếu không có phản ví dụ thì không thể chọn phần tử nhỏ nhất theo cách lập luận đó; khi ấy mệnh đề đã đúng.
- **Không tạo được mâu thuẫn:** chỉ chọn phản ví dụ nhỏ nhất chưa đủ; cần dùng giả thiết hoặc cấu trúc bài toán để chứng minh nó không thể là phản ví dụ.
- **Dùng đại lượng giảm không thuộc số tự nhiên:** một đại lượng thực dương có thể giảm vô hạn mà không chạm 0, chẳng hạn dãy \(1,\frac12,\frac14,\ldots\). Muốn dùng nguyên lý thứ tự tốt, variant phải thuộc \(\mathbb{N}\).
- **Chỉ chứng minh kết thúc mà kết luận thuật toán đúng:** kết thúc và tính đúng đắn của kết quả là hai thuộc tính cần lập luận riêng.

## 9. Tự kiểm tra

1. Phát biểu nguyên lý thứ tự tốt của số tự nhiên bằng lời và bằng ký hiệu.
2. Vì sao tập rỗng không có phần tử nhỏ nhất?
3. Tập \(\{5,8,11,14,\ldots\}\) có phần tử nhỏ nhất không? Vì sao?
4. Vì sao tập \(\{q\in\mathbb{Q}\mid 0<q<1\}\) không có phần tử nhỏ nhất?
5. Trong chứng minh bằng phản ví dụ nhỏ nhất, tại sao cần chứng minh tập phản ví dụ không rỗng?
6. Nêu hai giả thiết của quy nạp toán học và giải thích cách suy ra chúng từ nguyên lý thứ tự tốt.
7. Vì sao một variant là số thực dương nhưng giảm nghiêm ngặt chưa đủ để chứng minh vòng lặp kết thúc?
8. Trong chứng minh mọi số nguyên lớn hơn 1 có ước nguyên tố, tại sao ước \(d\) được chọn nhỏ nhất phải là số nguyên tố?

**Gợi ý trả lời:**

1. Mọi tập con không rỗng của \(\mathbb{N}\) đều có một phần tử nhỏ hơn hoặc bằng mọi phần tử khác trong tập.
2. Vì tập rỗng không chứa phần tử nào để chọn làm phần tử nhỏ nhất.
3. Có, phần tử nhỏ nhất là 5.
4. Với mọi \(q\) trong tập, \(q/2\) vẫn thuộc tập và nhỏ hơn \(q\), nên không có phần tử nhỏ nhất.
5. Để có thể áp dụng nguyên lý thứ tự tốt và chọn một phản ví dụ nhỏ nhất.
6. Cơ sở quy nạp và bước quy nạp; nếu có phản ví dụ thì chọn phản ví dụ nhỏ nhất, rồi dùng bước quy nạp để tạo mâu thuẫn.
7. Vì có thể tồn tại dãy thực dương giảm vô hạn nhưng không chạm 0; nguyên lý thứ tự tốt áp dụng cho số tự nhiên.
8. Nếu \(d\) hợp số thì có ước \(a\) với \(1<a<d\), và \(a\) cũng chia hết \(n\), trái với tính nhỏ nhất của \(d\).

## 10. Kết nối với các chủ đề tiếp theo

Nguyên lý thứ tự tốt cung cấp một cách nhìn thống nhất về quy nạp, phản ví dụ nhỏ nhất và lập luận giảm dần. Quy nạp chứng minh một tính chất được duy trì từ trường hợp đầu; nguyên lý thứ tự tốt cho phép chọn trường hợp sai nhỏ nhất để tạo mâu thuẫn; còn lập luận giảm dần chứng minh một quá trình không thể kéo dài vô hạn khi đại lượng đo thuộc số tự nhiên.

Trong khoa học máy tính, các ý tưởng này xuất hiện khi chứng minh thuật toán kết thúc, phân tích thuật toán đệ quy, xác lập sự tồn tại của cấu trúc nhỏ nhất và xây dựng bất biến. Khi áp dụng, hãy xác định đúng tập ứng viên hoặc variant, chứng minh nó thuộc \(\mathbb{N}\), rồi dùng tính chất thứ tự tốt một cách rõ ràng.
