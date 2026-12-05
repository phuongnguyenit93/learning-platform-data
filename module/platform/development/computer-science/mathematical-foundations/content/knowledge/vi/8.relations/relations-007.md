# Quan hệ tương đương và các lớp tương đương

Trong toán học và khoa học máy tính, nhiều đối tượng khác nhau có thể được xem là giống nhau theo một tiêu chí nhất định. Hai số nguyên có thể được xem là tương đương nếu chúng có cùng số dư khi chia cho 5. Hai chuỗi có thể được xem là tương đương nếu chúng có cùng độ dài. Hai đỉnh của một đồ thị vô hướng có thể được xem là tương đương nếu tồn tại đường đi nối chúng.

Những tiêu chí “giống nhau theo một cách xác định” thường được mô hình hóa bằng **quan hệ tương đương** (equivalence relation). Quan hệ này gom các đối tượng thành những nhóm, trong đó mọi phần tử cùng nhóm tương đương với nhau. Mỗi nhóm như vậy được gọi là **lớp tương đương** (equivalence class).

Quan hệ tương đương giúp ta thay một tập hợp nhiều đối tượng bằng tập hợp các nhóm đối tượng khi những khác biệt bên trong mỗi nhóm không ảnh hưởng đến bài toán. Ý tưởng này xuất hiện trong số học modulo, phân loại dữ liệu, thành phần liên thông của đồ thị, chuẩn hóa biểu diễn và xây dựng các cấu trúc thương.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, hướng đến việc dùng cấu trúc toán học để mô hình hóa dữ liệu, quan hệ và các vấn đề trong khoa học máy tính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phát biểu định nghĩa quan hệ tương đương trên một tập hợp.
- Kiểm tra ba tính chất phản xạ, đối xứng và bắc cầu.
- Phân biệt quan hệ tương đương với những quan hệ chỉ thỏa một hoặc hai trong ba tính chất.
- Xác định lớp tương đương của một phần tử và giải thích ý nghĩa của nó.
- Chứng minh hai phần tử tương đương khi và chỉ khi chúng có cùng lớp tương đương.
- Giải thích vì sao các lớp tương đương tạo thành một phân hoạch của tập ban đầu.
- Xây dựng tập thương và hiểu cách nó gom các phần tử theo một tiêu chí.
- Áp dụng quan hệ tương đương vào đồng dư modulo, chuỗi và đồ thị.

## 1. Quan hệ trên một tập hợp

Cho tập hợp A. Một **quan hệ hai ngôi** R trên A là một tập con của tích Descartes \(A\times A\). Nếu cặp có thứ tự \((a,b)\) thuộc R, ta viết \(aRb\), nghĩa là a có quan hệ R với b.

Ví dụ, trên tập số nguyên:

- Quan hệ “nhỏ hơn” có các cặp \((a,b)\) sao cho \(a<b\).
- Quan hệ “chia hết” có thể được viết \(a\mid b\), nghĩa là tồn tại số nguyên k sao cho \(b=ak\).
- Quan hệ “có cùng số dư khi chia cho 3” có thể được viết \(a\sim b\) nếu \(3\mid(a-b)\).

Một quan hệ cần được xét trên một tập xác định cụ thể. Cùng một quy tắc có thể có tính chất khác nhau tùy miền. Chẳng hạn, quan hệ chia hết trên số nguyên dương có cách diễn giải khác với khi mở rộng sang toàn bộ số nguyên.

Để nhận diện quan hệ tương đương, ta kiểm tra ba tính chất: phản xạ, đối xứng và bắc cầu.

## 2. Ba tính chất của quan hệ tương đương

Một quan hệ R trên tập A là quan hệ tương đương nếu đồng thời thỏa ba điều kiện sau.

### 2.1. Tính phản xạ

R có tính **phản xạ** (reflexive) nếu mọi phần tử đều có quan hệ với chính nó:

\[
\forall a\in A,\quad aRa
\]

Ví dụ, quan hệ “có cùng độ dài” trên tập các chuỗi là phản xạ vì mỗi chuỗi có cùng độ dài với chính nó.

Tính phản xạ diễn đạt rằng mỗi đối tượng phải thuộc cùng nhóm với chính nó. Nếu có một phần tử không thỏa quan hệ với chính nó, quan hệ đó không thể là quan hệ tương đương theo định nghĩa đang xét.

### 2.2. Tính đối xứng

R có tính **đối xứng** (symmetric) nếu quan hệ theo chiều này kéo theo quan hệ theo chiều ngược lại:

\[
\forall a,b\in A,\quad aRb\rightarrow bRa
\]

Ví dụ, nếu a có cùng số dư với b khi chia cho 5 thì b cũng có cùng số dư với a.

Đối xứng không có nghĩa hai đối tượng bằng nhau. Nó chỉ nói rằng tiêu chí tương đương không ưu tiên hướng từ đối tượng thứ nhất sang đối tượng thứ hai.

### 2.3. Tính bắc cầu

R có tính **bắc cầu** (transitive) nếu quan hệ giữa a và b, cùng quan hệ giữa b và c, kéo theo quan hệ giữa a và c:

\[
\forall a,b,c\in A,\quad
(aRb\land bRc)\rightarrow aRc
\]

Ví dụ, nếu a có cùng độ dài với b và b có cùng độ dài với c thì a có cùng độ dài với c.

Tính bắc cầu cho phép kết hợp các quan hệ từng cặp để suy ra quan hệ giữa hai đầu mút. Đây là tính chất quan trọng khi gom nhiều đối tượng thành một nhóm nhất quán.

### 2.4. Định nghĩa đầy đủ

Quan hệ R trên A là quan hệ tương đương khi và chỉ khi:

\[
\begin{aligned}
&\text{Phản xạ: } &&\forall a\in A,\ aRa\\
&\text{Đối xứng: } &&\forall a,b\in A,\ aRb\rightarrow bRa\\
&\text{Bắc cầu: } &&\forall a,b,c\in A,\\
&&&(aRb\land bRc)\rightarrow aRc
\end{aligned}
\]

Ta thường dùng ký hiệu \(\sim\) thay cho R để nhấn mạnh đây là quan hệ tương đương. Khi đó, \(a\sim b\) được đọc là “a tương đương với b”.

## 3. Kiểm tra một quan hệ có phải quan hệ tương đương không

Khi cần kiểm tra một quan hệ, hãy tách ba điều kiện thành ba câu hỏi độc lập:

1. Mọi phần tử có quan hệ với chính nó không?
2. Nếu a có quan hệ với b thì b có quan hệ với a không?
3. Nếu a có quan hệ với b và b có quan hệ với c thì a có quan hệ với c không?

Chỉ cần một điều kiện thất bại là quan hệ không phải quan hệ tương đương.

### 3.1. Ví dụ: quan hệ bằng nhau

Trên tập số thực, xét quan hệ \(a\sim b\) khi và chỉ khi \(a=b\).

- Phản xạ: \(a=a\) với mọi a.
- Đối xứng: nếu \(a=b\) thì \(b=a\).
- Bắc cầu: nếu \(a=b\) và \(b=c\) thì \(a=c\).

Vì thỏa cả ba điều kiện, quan hệ bằng nhau là quan hệ tương đương. Đây là ví dụ đơn giản nhất: mỗi lớp tương đương chỉ chứa đúng một phần tử.

### 3.2. Ví dụ: quan hệ nhỏ hơn hoặc bằng

Trên tập số nguyên, xét \(aRb\) khi \(a\leq b\).

- Phản xạ: \(a\leq a\), nên quan hệ phản xạ.
- Bắc cầu: nếu \(a\leq b\) và \(b\leq c\), thì \(a\leq c\), nên quan hệ bắc cầu.
- Đối xứng: không đúng. Chẳng hạn \(2\leq5\), nhưng \(5\leq2\) sai.

Quan hệ này không phải quan hệ tương đương vì thiếu tính đối xứng. Ví dụ cho thấy chỉ có phản xạ và bắc cầu vẫn chưa đủ.

### 3.3. Ví dụ: có ít nhất một phần tử chung

Trên tập các tập con của \(\{1,2,3\}\), xét A R B nếu \(A\cap B\ne\varnothing\).

Quan hệ này đối xứng vì \(A\cap B=B\cap A\), nhưng không phản xạ với tập rỗng. Nó cũng không bắc cầu nói chung. Chẳng hạn:

\[
A=\{1\},\quad B=\{1,2\},\quad C=\{2\}
\]

Ta có A R B và B R C, nhưng A không R C vì \(A\cap C=\varnothing\).

Đây là ví dụ hữu ích để tránh suy luận rằng một quan hệ có vẻ “liên quan” hoặc “gần giống” thì tự động tạo thành các nhóm tương đương.

## 4. Lớp tương đương

Cho quan hệ tương đương \(\sim\) trên tập A. Với mỗi phần tử \(a\in A\), **lớp tương đương của a** là tập tất cả phần tử trong A tương đương với a:

\[
[a]=\{x\in A\mid x\sim a\}
\]

Ký hiệu có thể được viết rõ hơn là \([a]_{\sim}\) khi có nhiều quan hệ khác nhau trong cùng bài toán.

Vì quan hệ có tính phản xạ, \(a\sim a\), nên:

\[
a\in[a]
\]

Do đó, lớp tương đương của một phần tử luôn không rỗng.

### 4.1. Ví dụ lớp tương đương theo số dư modulo 3

Trên tập số nguyên \(\mathbb Z\), định nghĩa:

\[
a\sim b\quad\Longleftrightarrow\quad 3\mid(a-b)
\]

Nghĩa là a và b tương đương nếu hiệu của chúng chia hết cho 3, hay nói cách khác chúng có cùng số dư khi chia cho 3.

Lớp của 0:

\[
[0]=\{\ldots,-6,-3,0,3,6,9,\ldots\}
\]

Lớp của 1:

\[
[1]=\{\ldots,-5,-2,1,4,7,10,\ldots\}
\]

Lớp của 2:

\[
[2]=\{\ldots,-4,-1,2,5,8,11,\ldots\}
\]

Mọi số nguyên thuộc đúng một trong ba lớp này. Chẳng hạn:

\[
[7]=[1],\qquad [-4]=[2],\qquad [12]=[0]
\]

Vì 7 và 1 có cùng số dư khi chia cho 3, chúng đại diện cho cùng một lớp tương đương. Trong trường hợp này, lớp tương đương gom vô hạn số nguyên thành ba nhóm theo phần dư.

### 4.2. Ví dụ lớp tương đương theo độ dài chuỗi

Gọi \(\Sigma^*\) là tập tất cả chuỗi hữu hạn trên bảng chữ cái \(\Sigma\). Định nghĩa:

\[
x\sim y\quad\Longleftrightarrow\quad |x|=|y|
\]

Trong đó \(|x|\) là độ dài chuỗi x.

Lớp của chuỗi rỗng \(\varepsilon\) gồm duy nhất chuỗi rỗng. Lớp của chuỗi bất kỳ có độ dài 2 gồm tất cả chuỗi dài 2 trên bảng chữ cái đã chọn. Ví dụ, nếu \(\Sigma=\{a,b\}\), lớp độ dài 2 là:

\[
\{aa,ab,ba,bb\}
\]

Tiêu chí này bỏ qua nội dung ký tự và chỉ giữ lại thông tin độ dài. Nó phù hợp nếu bài toán chỉ quan tâm số ký tự, nhưng không phù hợp nếu nội dung chuỗi cần được phân biệt.

## 5. Các lớp tương đương có tính chất gì?

Lớp tương đương không phải là một tập con tùy ý. Ba tính chất của quan hệ tương đương bảo đảm các lớp có cấu trúc rất chặt chẽ.

### 5.1. Mọi phần tử thuộc lớp của chính nó

Với mọi \(a\in A\), tính phản xạ cho \(a\sim a\). Theo định nghĩa lớp tương đương:

\[
a\in[a]
\]

Vì vậy, hợp của tất cả các lớp tương đương phủ toàn bộ A.

### 5.2. Hai phần tử tương đương có cùng lớp

Nếu \(a\sim b\), thì:

\[
[a]=[b]
\]

**Chứng minh.** Lấy một phần tử tùy ý \(x\in[a]\). Theo định nghĩa, \(x\sim a\). Vì \(a\sim b\) và quan hệ có tính bắc cầu, suy ra \(x\sim b\). Do đó \(x\in[b]\), nên \([a]\subseteq[b]\).

Theo tính đối xứng, từ \(a\sim b\) suy ra \(b\sim a\). Lập luận tương tự cho \([b]\subseteq[a]\). Hai tập con bao hàm lẫn nhau nên \([a]=[b]\). \(\square\)

Chiều ngược lại cũng đúng. Nếu \([a]=[b]\), tính phản xạ cho biết \(a\in[a]\). Do hai lớp bằng nhau, \(a\in[b]\). Theo định nghĩa của lớp [b], suy ra \(a\sim b\). Vì vậy:

\[
a\sim b\quad\Longleftrightarrow\quad[a]=[b]
\]

### 5.3. Hai lớp tương đương hoặc bằng nhau hoặc rời nhau

Với mọi \(a,b\in A\), ta có:

\[
[a]=[b]\quad\text{hoặc}\quad[a]\cap[b]=\varnothing
\]

**Chứng minh.** Giả sử hai lớp có phần tử chung x. Khi đó:

\[
x\in[a]\quad\text{và}\quad x\in[b]
\]

Theo định nghĩa:

\[
x\sim a\quad\text{và}\quad x\sim b
\]

Từ tính đối xứng, \(a\sim x\). Kết hợp với \(x\sim b\) và tính bắc cầu, ta được \(a\sim b\). Theo tính chất ở mục trước, \([a]=[b]\).

Vậy nếu hai lớp không bằng nhau thì chúng không thể có phần tử chung; chúng phải rời nhau. \(\square\)

Tính chất này giải thích vì sao một đối tượng không thể thuộc hai lớp tương đương khác nhau. Nếu một phần tử xuất hiện trong hai lớp, hai lớp đó thực ra là cùng một tập.

## 6. Phân hoạch và tập thương

### 6.1. Phân hoạch của một tập hợp

Một **phân hoạch** (partition) của tập A là một họ các tập con không rỗng thỏa hai điều kiện:

1. Các tập con đôi một rời nhau.
2. Hợp của tất cả tập con bằng A.

Các tập con trong phân hoạch được gọi là các khối (blocks) của phân hoạch.

Với quan hệ tương đương trên A, họ tất cả các lớp tương đương:

\[
A/{\sim}=\{[a]\mid a\in A\}
\]

tạo thành một phân hoạch của A. Ở đây, ký hiệu \(A/{\sim}\) là **tập thương** (quotient set).

Ta đã có đủ lý do:

- Mỗi lớp không rỗng vì \(a\in[a]\).
- Mọi phần tử thuộc lớp của chính nó, nên hợp các lớp bằng A.
- Hai lớp hoặc bằng nhau hoặc rời nhau, nên các lớp phân biệt đôi một rời nhau.

Do đó, các lớp tương đương chia A thành những nhóm không chồng lấn và không bỏ sót phần tử nào.

### 6.2. Tập thương là gì?

Tập thương \(A/{\sim}\) không chứa trực tiếp từng đối tượng riêng lẻ như A. Các phần tử của nó là những lớp tương đương. Mỗi lớp được xem như một đối tượng đại diện cho toàn bộ nhóm.

Ví dụ, quan hệ đồng dư modulo 3 trên \(\mathbb Z\) tạo ra tập thương:

\[
\mathbb Z/{\sim}=\{[0],[1],[2]\}
\]

Tập số nguyên là vô hạn, nhưng tập thương chỉ có ba phần tử. Khi làm việc modulo 3, ta quan tâm số dư chứ không cần phân biệt tất cả số nguyên có cùng số dư.

### 6.3. Phần tử đại diện của một lớp

Một phần tử a được gọi là đại diện của lớp [a]. Mọi phần tử trong cùng lớp đều có thể làm đại diện cho lớp đó.

Trong ví dụ modulo 3:

\[
[1]=[4]=[7]=[-2]
\]

Các số 1, 4, 7 và -2 khác nhau, nhưng đều đại diện cho cùng một lớp. Việc chọn một đại diện thuận tiện có thể giúp tính toán hoặc lưu trữ đơn giản hơn.

Tuy nhiên, cần phân biệt lớp tương đương với phần tử đại diện. Lớp [1] là một tập vô hạn các số nguyên, còn 1 chỉ là một phần tử thuộc tập đó.

### 6.4. Tương ứng giữa quan hệ tương đương và phân hoạch

Không chỉ quan hệ tương đương tạo ra phân hoạch. Chiều ngược lại cũng đúng: từ một phân hoạch của A, ta có thể định nghĩa quan hệ “nằm trong cùng một khối”.

Giả sử \(\mathcal P\) là một phân hoạch của A. Định nghĩa:

\[
a\sim b
\quad\Longleftrightarrow\quad
\text{a và b nằm trong cùng một khối của }\mathcal P
\]

Khi đó:

- Phản xạ: mỗi phần tử nằm trong cùng khối với chính nó.
- Đối xứng: nếu a và b nằm trong cùng khối thì b và a cũng nằm trong cùng khối.
- Bắc cầu: nếu a, b cùng khối và b, c cùng khối, do các khối trong phân hoạch rời nhau nên hai khối đó phải là một; vì vậy a, c cùng khối.

Quan hệ được định nghĩa là quan hệ tương đương. Các lớp tương đương chính là các khối của phân hoạch ban đầu.

Vì vậy, có một tương ứng hai chiều:

\[
\boxed{\text{Quan hệ tương đương}\ \longleftrightarrow\ \text{Phân hoạch}}
\]

Mỗi quan hệ tương đương xác định duy nhất một phân hoạch; mỗi phân hoạch xác định duy nhất một quan hệ tương đương theo tiêu chí cùng khối. Đây là cách nhìn quan trọng trong toán rời rạc: mô tả nhóm bằng một quan hệ hoặc mô tả nhóm trực tiếp bằng các khối đều có thể biểu diễn cùng một cấu trúc.

## 7. Chứng minh quan hệ đồng dư modulo là quan hệ tương đương

Cho số nguyên dương m. Trên tập số nguyên, định nghĩa:

\[
a\sim_m b
\quad\Longleftrightarrow\quad
m\mid(a-b)
\]

Ta sẽ chứng minh \(\sim_m\) là quan hệ tương đương.

**Phản xạ.** Với mọi số nguyên a:

\[
a-a=0=m\cdot0
\]

Do đó \(m\mid(a-a)\), suy ra \(a\sim_m a\).

**Đối xứng.** Giả sử \(a\sim_m b\). Khi đó tồn tại \(k\in\mathbb Z\) sao cho:

\[
a-b=mk
\]

Suy ra:

\[
b-a=m(-k)
\]

Vì \(-k\) vẫn là số nguyên, \(m\mid(b-a)\), nên \(b\sim_m a\).

**Bắc cầu.** Giả sử \(a\sim_m b\) và \(b\sim_m c\). Khi đó tồn tại \(k,l\in\mathbb Z\) sao cho:

\[
a-b=mk,\qquad b-c=ml
\]

Cộng hai đẳng thức:

\[
a-c=m(k+l)
\]

Vì \(k+l\) là số nguyên, \(m\mid(a-c)\), nên \(a\sim_m c\).

Quan hệ thỏa cả ba tính chất, do đó là quan hệ tương đương.

Theo định lý chia Euclid, mỗi số nguyên có đúng một số dư trong \(\{0,1,\ldots,m-1\}\) khi chia cho m. Vì vậy, các lớp tương đương chính là các nhóm số nguyên có cùng số dư và tập thương có đúng m lớp:

\[
\mathbb Z/{\sim_m}
=\{[0],[1],\ldots,[m-1]\}
\]

Kết quả này là nền tảng của số học modulo, được dùng trong số học máy tính, cấu trúc dữ liệu vòng, đồng hồ, mã hóa và nhiều thuật toán.

## 8. Ứng dụng trong khoa học máy tính

Quan hệ tương đương hữu ích khi hệ thống cần xem nhiều biểu diễn khác nhau là cùng một đối tượng theo một tiêu chí được xác định rõ.

### 8.1. Thành phần liên thông trong đồ thị vô hướng

Cho đồ thị vô hướng \(G=(V,E)\). Định nghĩa \(u\sim v\) nếu tồn tại một đường đi nối u với v. Đây là quan hệ tương đương trên tập đỉnh V:

- Phản xạ: mỗi đỉnh có đường đi độ dài 0 đến chính nó.
- Đối xứng: nếu có đường đi từ u đến v thì đảo ngược đường đi sẽ có đường từ v đến u vì đồ thị vô hướng.
- Bắc cầu: nếu có đường từ u đến v và từ v đến w, ghép hai đường đi sẽ tạo đường từ u đến w.

Các lớp tương đương chính là **thành phần liên thông** của đồ thị. Mỗi đỉnh thuộc đúng một thành phần. Thuật toán DFS, BFS hoặc cấu trúc Disjoint Set Union (Union-Find) có thể được dùng để xác định hoặc quản lý các nhóm này.

Trong đồ thị có hướng, quan hệ “có đường đi từ u đến v” nói chung không đối xứng, nên không phải quan hệ tương đương. Nếu muốn phân nhóm đỉnh trong đồ thị có hướng, cần chọn tiêu chí phù hợp, chẳng hạn quan hệ thuộc cùng một thành phần liên thông mạnh.

### 8.2. Gom chuỗi theo độ dài

Nếu ứng dụng chỉ cần phân loại chuỗi theo độ dài, ta có thể dùng quan hệ:

\[
x\sim y\Longleftrightarrow |x|=|y|
\]

Mỗi lớp là tập tất cả chuỗi có cùng độ dài. Khi lưu nhóm hoặc thống kê, có thể dùng độ dài làm khóa đại diện cho lớp.

Điều này chỉ hợp lệ khi mọi thao tác sau đó thực sự không cần nội dung ký tự. Nếu hai chuỗi cùng độ dài nhưng mang ý nghĩa khác nhau trong nghiệp vụ, gom chúng thành một lớp có thể làm mất thông tin cần thiết.

### 8.3. Chuẩn hóa và so sánh dữ liệu

Một số hệ thống muốn xem các biểu diễn khác nhau là tương đương sau khi chuẩn hóa. Ví dụ, nếu quy tắc nghiệp vụ bỏ qua khoảng trắng ở hai đầu chuỗi, ta có thể so sánh kết quả sau khi loại bỏ khoảng trắng đầu và cuối.

Để tạo quan hệ tương đương rõ ràng, hãy xác định một hàm chuẩn hóa \(N\) và định nghĩa:

\[
x\sim y\quad\Longleftrightarrow\quad N(x)=N(y)
\]

Quan hệ này luôn phản xạ, đối xứng và bắc cầu nếu N là một hàm xác định trên miền đang xét:

- \(N(x)=N(x)\).
- Nếu \(N(x)=N(y)\) thì \(N(y)=N(x)\).
- Nếu \(N(x)=N(y)\) và \(N(y)=N(z)\) thì \(N(x)=N(z)\).

Các lớp tương đương gồm những đầu vào có cùng dạng chuẩn hóa. Hệ thống có thể lưu hoặc so sánh giá trị chuẩn hóa thay vì mọi biến thể đầu vào.

Phải chọn quy tắc chuẩn hóa theo yêu cầu thực tế. Chẳng hạn, việc bỏ dấu tiếng Việt, chuyển chữ thường hoặc loại bỏ ký tự có thể làm hai chuỗi khác nghĩa trở thành cùng một lớp nếu nghiệp vụ không cho phép điều đó.

### 8.4. Union-Find và các lớp tương đương động

Disjoint Set Union (DSU), còn gọi là Union-Find, quản lý một phân hoạch của tập phần tử:

- MakeSet(x): tạo một tập ban đầu chỉ chứa x.
- Find(x): tìm đại diện của lớp chứa x.
- Union(x,y): hợp nhất hai lớp chứa x và y.

DSU thường được dùng trong thuật toán Kruskal để kiểm tra hai đỉnh đã thuộc cùng thành phần liên thông hay chưa. Nếu hai đỉnh đã cùng lớp, thêm cạnh giữa chúng sẽ tạo chu trình trong rừng đang xây dựng; nếu khác lớp, ta có thể hợp nhất hai thành phần.

Các thao tác Union thay đổi phân hoạch theo thời gian. Ở mỗi thời điểm, quan hệ “cùng thuộc một tập DSU” là quan hệ tương đương trên các phần tử đang được quản lý.

Khi cài đặt, đại diện do Find trả về chỉ là một cách nhận diện lớp. Hai đại diện khác nhau có thể thay đổi sau phép Union; điều quan trọng là quan hệ cùng lớp, không phải giá trị cụ thể của đại diện.

### 8.5. Tương đương giữa trạng thái

Trong mô hình hệ thống, hai trạng thái có thể được xem là tương đương nếu chúng không thể phân biệt theo một tập quan sát hoặc hành vi đang quan tâm. Chẳng hạn, hai trạng thái có thể có dữ liệu nội bộ khác nhau nhưng cho cùng kết quả đối với mọi truy vấn được phép.

Nếu tiêu chí “không thể phân biệt” được định nghĩa sao cho phản xạ, đối xứng và bắc cầu, ta có thể tạo các lớp trạng thái tương đương. Mô hình rút gọn chỉ cần giữ một đại diện cho mỗi lớp, giúp giảm số trạng thái cần xem xét.

Trong lý thuyết ôtômát, các trạng thái tương đương theo hành vi đối với mọi chuỗi đầu vào có thể được gộp khi xây dựng ôtômát tối thiểu. Việc gộp chỉ hợp lệ khi quan hệ tương đương được định nghĩa và chứng minh đúng theo ngữ nghĩa chấp nhận của ôtômát.

## 9. Phân biệt quan hệ tương đương với các quan hệ gần giống

Tên gọi và trực giác có thể khiến ta nhầm một quan hệ phân nhóm với quan hệ tương đương. Hãy kiểm tra từng tính chất thay vì dựa vào cách gọi.

| Quan hệ | Phản xạ | Đối xứng | Bắc cầu | Tương đương? |
|---|---|---|---|---|
| Bằng nhau | Có | Có | Có | Có |
| Cùng số dư modulo m | Có | Có | Có | Có |
| Nhỏ hơn hoặc bằng | Có | Không | Có | Không |
| Nhỏ hơn | Không | Không | Có | Không |
| Cùng độ dài chuỗi | Có | Có | Có | Có |
| Có ít nhất một phần tử chung | Không luôn đúng | Có | Không luôn đúng | Không |

Một số khái niệm khác có hai trong ba tính chất hoặc có các điều kiện gần giống quan hệ tương đương:

- **Quan hệ thứ tự bộ phận** thường có tính phản xạ, phản đối xứng và bắc cầu.
- **Quan hệ thứ tự nghiêm ngặt** thường có tính bất phản xạ và bắc cầu.
- **Quan hệ tương đương** có phản xạ, đối xứng và bắc cầu.

Không nên nhầm tính đối xứng với tính phản đối xứng. Đối xứng nói rằng \(aRb\) kéo theo \(bRa\). Phản đối xứng nói rằng nếu cả \(aRb\) và \(bRa\) đúng thì a phải bằng b. Đây là hai điều kiện khác nhau.

## 10. Quy trình xây dựng và sử dụng lớp tương đương

Khi cần gom các đối tượng theo một tiêu chí, hãy thực hiện:

1. **Xác định tập nền A.** Ghi rõ những đối tượng nào được xét.
2. **Định nghĩa tiêu chí tương đương.** Viết rõ điều kiện \(a\sim b\), tránh chỉ dùng mô tả mơ hồ như “giống nhau”.
3. **Kiểm tra phản xạ, đối xứng và bắc cầu.** Nếu thiếu một tính chất, tiêu chí chưa tạo ra quan hệ tương đương.
4. **Tìm lớp của một phần tử.** Dùng định nghĩa \([a]=\{x\in A\mid x\sim a\}\).
5. **Xác định các lớp khác nhau.** Chứng minh hai lớp bằng nhau hoặc rời nhau.
6. **Lập tập thương.** Thu thập tất cả các lớp tương đương phân biệt.
7. **Kiểm tra thông tin bị gom.** Xác định những khác biệt nào được bỏ qua và liệu chúng có ảnh hưởng đến mục tiêu ứng dụng không.

Ví dụ, khi gom số nguyên theo số dư modulo m, tập nền là \(\mathbb Z\), tiêu chí là m chia hết hiệu hai số, và tập thương có m lớp. Khi gom chuỗi theo độ dài, tập nền là \(\Sigma^*\), tiêu chí là hai độ dài bằng nhau, và mỗi lớp ứng với một độ dài có thể có.

## 11. Những lỗi thường gặp

**Chỉ kiểm tra hai tính chất.** Quan hệ phải thỏa cả phản xạ, đối xứng và bắc cầu. Thiếu bất kỳ tính chất nào cũng không phải quan hệ tương đương.

**Quên miền xác định.** Một quan hệ cần được xét trên tập A cụ thể. Không thể kết luận đầy đủ nếu chưa biết các biến lấy giá trị từ đâu.

**Nhầm lớp tương đương với phần tử đại diện.** [a] là tập tất cả phần tử tương đương với a; a chỉ là một phần tử trong lớp.

**Cho rằng hai lớp có thể giao nhau một phần.** Với quan hệ tương đương, hai lớp hoặc bằng nhau hoàn toàn hoặc rời nhau. Nếu có phần tử chung, hai lớp phải trùng nhau.

**Liệt kê vài phần tử rồi cho rằng đã xác định cả lớp.** Ví dụ lớp modulo 3 là vô hạn. Cần mô tả bằng điều kiện tổng quát như \(3\mid(x-a)\), không chỉ ghi vài số đầu.

**Nhầm tập thương với tập nền.** A chứa các đối tượng ban đầu; \(A/{\sim}\) chứa các lớp tương đương. Các phần tử của tập thương là tập con của A.

**Gộp dữ liệu theo tiêu chí không phù hợp.** Hai chuỗi cùng độ dài không nhất thiết có cùng nội dung hoặc ý nghĩa. Một lớp chỉ giữ lại thông tin mà tiêu chí tương đương đã chọn.

**Nhầm đối xứng với phản đối xứng.** Đây là hai tính chất khác nhau và thường xuất hiện trong hai loại quan hệ khác nhau.

## 12. Bài tập tự kiểm tra

### Bài 1: Kiểm tra ba tính chất

Trên tập số nguyên, định nghĩa \(a\sim b\) khi \(a-b\) là số chẵn. Đây có phải quan hệ tương đương không?

**Đáp án:** Có. \(a-a=0\) là số chẵn nên phản xạ. Nếu a-b chẵn thì b-a là số đối của một số chẵn, cũng chẵn, nên đối xứng. Nếu a-b và b-c đều chẵn thì \(a-c=(a-b)+(b-c)\) chẵn, nên bắc cầu.

### Bài 2: Tìm lớp tương đương

Với quan hệ đồng dư modulo 4 trên số nguyên, hãy mô tả lớp [2].

**Đáp án:** \([2]=\{x\in\mathbb Z\mid 4\mid(x-2)\}\), tức là tất cả số nguyên có dạng \(4k+2\), với \(k\in\mathbb Z\): ..., -6, -2, 2, 6, 10, ...

### Bài 3: So sánh hai lớp

Với quan hệ đồng dư modulo 5, hãy xác định [1] và [6] bằng nhau hay rời nhau.

**Đáp án:** Chúng bằng nhau vì \(6-1=5\) chia hết cho 5, nên \(1\sim_5 6\). Theo tính chất hai phần tử tương đương có cùng lớp tương đương, suy ra \([1]=[6]\).

### Bài 4: Tìm lỗi trong một quan hệ

Trên số nguyên, xét quan hệ \(aRb\) khi \(a\leq b\). Vì sao R không tạo ra các lớp tương đương?

**Đáp án:** R phản xạ và bắc cầu nhưng không đối xứng. Chẳng hạn \(2R5\) đúng nhưng \(5R2\) sai. Vì thiếu tính đối xứng, R không phải quan hệ tương đương.

### Bài 5: Ứng dụng đồ thị

Trong một đồ thị vô hướng, quan hệ “hai đỉnh có đường đi nối chúng” tạo ra cấu trúc gì?

**Đáp án:** Đây là quan hệ tương đương trên tập đỉnh. Các lớp tương đương chính là các thành phần liên thông.

### Bài 6: Từ phân hoạch tạo quan hệ

Cho phân hoạch \(A=\{1,2,3,4,5,6\}\) với các khối \(\{1,2\}\), \(\{3,4,5\}\) và \(\{6\}\). Hãy mô tả quan hệ tương đương tương ứng.

**Đáp án:** \(a\sim b\) khi a và b nằm trong cùng một khối. Các cặp thuộc quan hệ gồm mọi cặp có thứ tự trong từng khối: \(\{1,2\}\times\{1,2\}\), \(\{3,4,5\}\times\{3,4,5\}\) và \(\{6\}\times\{6\}\).

## Kết luận

Quan hệ tương đương là quan hệ phản xạ, đối xứng và bắc cầu. Nó chia tập nền thành các lớp tương đương không rỗng, phủ toàn bộ tập và đôi một rời nhau nếu xem các lớp phân biệt. Tập hợp các lớp tạo thành tập thương, trong đó mỗi lớp đại diện cho một nhóm đối tượng có cùng đặc tính theo tiêu chí đã chọn. Tư duy này cho phép mô hình hóa số học modulo, thành phần liên thông, nhóm chuỗi và các trạng thái có thể gộp trong khoa học máy tính. Khi sử dụng, cần xác định rõ miền và tiêu chí tương đương để bảo đảm việc gom nhóm giữ đúng thông tin mà bài toán cần.
