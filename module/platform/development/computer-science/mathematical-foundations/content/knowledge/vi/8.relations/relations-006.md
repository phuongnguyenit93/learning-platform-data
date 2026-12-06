# Tính bắc cầu và cách kiểm tra

Quan hệ giúp mô tả cách các đối tượng liên kết với nhau: một số chia hết cho số khác, một người là tổ tiên của người khác, một đỉnh có đường đi đến đỉnh khác, hoặc một tập hợp là tập con của tập hợp khác. Trong nhiều bài toán, ta cần biết liệu một quan hệ có giữ được tính chất khi ghép hai liên kết liên tiếp hay không. Tính chất đó được gọi là **tính bắc cầu**.

Tính bắc cầu là một trong những thuộc tính cơ bản của quan hệ. Nó xuất hiện trong quan hệ thứ tự, quan hệ tương đương, quan hệ bao hàm, quan hệ chia hết và quan hệ đạt được trong đồ thị. Biết cách kiểm tra tính bắc cầu giúp ta xác minh một mô hình quan hệ, phát hiện thiếu liên kết và hiểu cấu trúc của dữ liệu.

## 1. Quan hệ trên một tập hợp

Cho tập hợp \(A\). Một **quan hệ hai ngôi trên \(A\)** là một tập con của tích Descartes \(A\times A\):

\[
R\subseteq A\times A.
\]

Nếu \((a,b)\in R\), ta có thể viết \(aRb\), nghĩa là \(a\) có quan hệ \(R\) với \(b\).

Ví dụ, với \(A=\{1,2,3\}\), quan hệ nhỏ hơn có thể viết:

\[
R=\{(1,2),(1,3),(2,3)\}.
\]

Ta có \(1R2\), \(1R3\), \(2R3\), nhưng không có \(3R1\). Mỗi cặp có thứ tự cho biết một liên kết có hướng từ đối tượng thứ nhất đến đối tượng thứ hai.

Tính bắc cầu được xét cho quan hệ trên cùng một tập, vì kết quả của liên kết thứ nhất phải là đầu vào của liên kết thứ hai. Với quan hệ từ \(A\) đến \(B\), tức \(R\subseteq A\times B\), không thể mặc nhiên ghép hai cặp thành một chuỗi nếu chưa xác định thêm cấu trúc cho phép ghép.

## 2. Định nghĩa tính bắc cầu

Quan hệ \(R\) trên \(A\) được gọi là **bắc cầu** (transitive) nếu với mọi \(a,b,c\in A\):

\[
(aRb\land bRc)\rightarrow aRc.
\]

Viết bằng ký hiệu tập hợp:

\[
\forall a,b,c\in A,\quad
((a,b)\in R\land(b,c)\in R)\Rightarrow(a,c)\in R.
\]

Ý nghĩa: nếu \(a\) liên hệ với \(b\), và \(b\) liên hệ với \(c\), thì \(a\) phải liên hệ với \(c\).

Có thể đọc định nghĩa theo ba bước:

1. Chọn bất kỳ ba phần tử \(a,b,c\) trong \(A\).
2. Nếu cả hai cặp \((a,b)\) và \((b,c)\) đều thuộc \(R\),
3. thì cặp \((a,c)\) cũng phải thuộc \(R\).

Điều kiện “nếu ... thì ...” rất quan trọng. Nếu không có hai cặp liên tiếp \((a,b)\) và \((b,c)\), trường hợp đó không vi phạm tính bắc cầu.

## 3. Ví dụ về quan hệ bắc cầu

### 3.1. Quan hệ nhỏ hơn hoặc bằng

Trên tập số nguyên, xét quan hệ \(aRb\) khi \(a\le b\). Nếu:

\[
a\le b\quad\text{và}\quad b\le c,
\]

thì theo tính chất bắc cầu của thứ tự số:

\[
a\le c.
\]

Vì điều này đúng với mọi số nguyên \(a,b,c\), quan hệ \(\le\) là bắc cầu.

### 3.2. Quan hệ chia hết

Trên tập số nguyên dương, định nghĩa \(aRb\) khi \(a\mid b\), nghĩa là tồn tại số nguyên \(k\) sao cho \(b=ak\).

Giả sử \(a\mid b\) và \(b\mid c\). Khi đó tồn tại \(k,l\) sao cho:

\[
b=ak,\qquad c=bl.
\]

Thay biểu thức thứ nhất vào biểu thức thứ hai:

\[
c=(ak)l=a(kl).
\]

Vì \(kl\) là số nguyên, suy ra \(a\mid c\). Do đó quan hệ chia hết trên các số nguyên dương là bắc cầu.

### 3.3. Quan hệ tập con

Trên một họ các tập hợp, xét quan hệ \(XRY\) khi \(X\subseteq Y\). Nếu:

\[
X\subseteq Y\quad\text{và}\quad Y\subseteq Z,
\]

thì mọi phần tử của \(X\) đều thuộc \(Y\), và mọi phần tử của \(Y\) đều thuộc \(Z\). Vì vậy \(X\subseteq Z\), nên quan hệ tập con là bắc cầu.

### 3.4. Quan hệ “là tổ tiên của”

Nếu \(a\) là tổ tiên của \(b\), và \(b\) là tổ tiên của \(c\), thì \(a\) cũng là tổ tiên của \(c\). Vì vậy quan hệ tổ tiên (không tính một người là tổ tiên của chính mình) có tính bắc cầu.

Ví dụ này thường hữu ích khi mô hình hóa cây phân cấp, cây thư mục hoặc cấu trúc phân cấp tổ chức.

## 4. Phản ví dụ: quan hệ không bắc cầu

Để chứng minh một quan hệ không bắc cầu, chỉ cần tìm một bộ ba \(a,b,c\) sao cho:

\[
aRb,\qquad bRc,\qquad \neg(aRc).
\]

Bộ ba như vậy là **phản ví dụ** đối với tính bắc cầu.

Xét:

\[
A=\{1,2,3\},\qquad
R=\{(1,2),(2,3)\}.
\]

Ta có \(1R2\) và \(2R3\), nhưng \((1,3)\notin R\), tức không có \(1R3\). Vì vậy \(R\) không bắc cầu.

Một ví dụ thực tế là quan hệ “đứng ngay trước” trong một hàng người. Nếu A đứng ngay trước B và B đứng ngay trước C, thì A không đứng ngay trước C. Quan hệ này không bắc cầu.

Không cần kiểm tra mọi bộ ba để bác bỏ tính bắc cầu: một phản ví dụ là đủ. Ngược lại, muốn chứng minh một quan hệ bắc cầu, phải chứng minh điều kiện đúng với mọi bộ ba thuộc miền.

## 5. Tính bắc cầu khác với các tính chất quan hệ khác

Không nên nhầm tính bắc cầu với phản xạ hoặc đối xứng.

| Tính chất | Điều kiện | Cách hiểu |
|---|---|---|
| Phản xạ | \(\forall a\in A,\ aRa\) | Mỗi phần tử liên hệ với chính nó |
| Đối xứng | \(aRb\Rightarrow bRa\) | Đổi chỗ hai phần tử vẫn giữ quan hệ |
| Phản đối xứng | \((aRb\land bRa)\Rightarrow a=b\) | Hai chiều cùng đúng chỉ khi hai phần tử bằng nhau |
| Bắc cầu | \((aRb\land bRc)\Rightarrow aRc\) | Ghép hai liên kết liên tiếp vẫn có liên kết trực tiếp |

Một quan hệ có thể bắc cầu mà không phản xạ. Chẳng hạn quan hệ nhỏ hơn nghiêm ngặt \(<\) trên số nguyên là bắc cầu, nhưng không có \(a<a\), nên không phản xạ.

Một quan hệ có thể phản xạ và đối xứng nhưng không bắc cầu. Ví dụ trên \(A=\{1,2,3\}\), lấy:

\[
R=\{(1,1),(2,2),(3,3),(1,2),(2,1),(2,3),(3,2)\}.
\]

Quan hệ này phản xạ và đối xứng, nhưng \(1R2\), \(2R3\) mà không có \(1R3\), nên không bắc cầu.

Ngược lại, một quan hệ bắc cầu không nhất thiết đối xứng. Quan hệ \(\le\) là bắc cầu, nhưng \(2\le3\) không kéo theo \(3\le2\).

## 6. Cách kiểm tra một quan hệ hữu hạn

Giả sử \(A\) hữu hạn và quan hệ \(R\subseteq A\times A\) được cho dưới dạng danh sách các cặp. Có thể kiểm tra tính bắc cầu bằng cách xét mọi bộ ba phần tử.

### 6.1. Thuật toán duyệt bộ ba

Với mỗi cặp \((a,b)\in R\), tìm mọi cặp \((b,c)\in R\). Mỗi khi tìm thấy một cặp liên tiếp, kiểm tra xem \((a,c)\) có thuộc \(R\) hay không. Nếu thiếu, quan hệ không bắc cầu.

~~~text
isTransitive(A, R):
    for each a in A:
        for each b in A:
            if (a, b) is in R:
                for each c in A:
                    if (b, c) is in R and (a, c) is not in R:
                        return false
    return true
~~~

Thuật toán trả về false ngay khi tìm thấy phản ví dụ. Nếu duyệt hết mà không tìm thấy trường hợp vi phạm, quan hệ là bắc cầu.

Nếu \(n=|A|\), thuật toán duyệt tối đa \(n^3\) bộ ba. Khi kiểm tra thành viên của \(R\) có thời gian \(O(1)\) trung bình bằng tập băm, thời gian chạy là \(O(n^3)\). Nếu dùng danh sách tuyến tính để kiểm tra một cặp có thuộc \(R\) hay không, chi phí thành viên sẽ lớn hơn và cần tính thêm vào độ phức tạp.

### 6.2. Kiểm tra bằng các cặp trong quan hệ

Có thể viết thuật toán trực tiếp hơn:

~~~text
isTransitive(R):
    for each (a, b) in R:
        for each (u, c) in R:
            if u == b and (a, c) is not in R:
                return false
    return true
~~~

Thuật toán chỉ xét các cặp thực sự thuộc \(R\). Nếu biểu diễn \(R\) bằng tập băm để kiểm tra \((a,c)\in R\), số phép kiểm tra cặp liên tiếp là tối đa \(|R|^2\). Cách này có thể hữu ích khi quan hệ thưa, tức có ít cặp so với \(|A|^2\).

Điều kiện \(u=b\) đảm bảo cặp thứ hai bắt đầu tại phần tử kết thúc của cặp thứ nhất. Khi đó hai cặp có dạng \((a,b)\) và \((b,c)\).

## 7. Kiểm tra bằng ma trận quan hệ

Với \(A=\{a_1,\ldots,a_n\}\), biểu diễn quan hệ \(R\) bằng ma trận Boolean \(M\):

\[
M_{ij}=
\begin{cases}
1,&(a_i,a_j)\in R,\\
0,&(a_i,a_j)\notin R.
\end{cases}
\]

Ma trận cho biết có hay không một liên kết trực tiếp từ \(a_i\) đến \(a_j\).

Tích Boolean của \(M\) với chính nó được định nghĩa:

\[
(M^2)_{ij}
=\bigvee_{k=1}^{n}(M_{ik}\land M_{kj}).
\]

Phần tử \((M^2)_{ij}=1\) khi tồn tại ít nhất một \(a_k\) sao cho \(a_iRa_k\) và \(a_kRa_j\). Nói cách khác, \(M^2\) biểu diễn khả năng đi từ \(a_i\) đến \(a_j\) qua đúng hai liên kết.

Do đó, quan hệ \(R\) bắc cầu khi và chỉ khi:

\[
M^2\le M
\]

theo từng phần tử, tức mọi vị trí bằng 1 trong \(M^2\) cũng phải bằng 1 trong \(M\). Có thể viết tương đương \(R\circ R\subseteq R\).

### 7.1. Ví dụ ma trận

Với \(A=\{1,2,3\}\) và \(R=\{(1,2),(2,3),(1,3)\}\), ma trận quan hệ là:

\[
M=
\begin{bmatrix}
0&1&1\\
0&0&1\\
0&0&0
\end{bmatrix}.
\]

Liên kết hai bước \(1R2\) và \(2R3\) tạo ra đường đi hai bước từ 1 đến 3. Ma trận Boolean \(M^2\) có giá trị 1 tại vị trí \((1,3)\), và vị trí đó đã là 1 trong \(M\). Không có liên kết hai bước nào khác cần bổ sung, nên \(M^2\le M\) và quan hệ bắc cầu.

Nếu bỏ cặp \((1,3)\), phần tử \((M^2)_{13}\) vẫn bằng 1 nhưng \(M_{13}=0\). Điều kiện \(M^2\le M\) không còn đúng, đúng với phản ví dụ đã nêu.

## 8. Tính bắc cầu và đường đi trong đồ thị

Xem quan hệ \(R\) như tập cạnh có hướng của một đồ thị. Cặp \((a,b)\in R\) là một cạnh từ \(a\) đến \(b\). Khi có hai cạnh liên tiếp:

\[
a\rightarrow b\rightarrow c,
\]

tính bắc cầu yêu cầu phải có cạnh trực tiếp:

\[
a\rightarrow c.
\]

Điều này khác với khả năng đạt được bằng đường đi. Một đồ thị có thể có đường đi từ \(a\) đến \(c\) qua \(b\) mà không có cạnh trực tiếp \((a,c)\). Quan hệ “có đường đi từ \(a\) đến \(c\)” thường là bắc cầu, vì có thể ghép hai đường đi thành một đường đi dài hơn.

Ví dụ, nếu \(Reachable(a,b)\) nghĩa là tồn tại đường đi từ \(a\) đến \(b\), và \(Reachable(b,c)\), ta nối hai đường đi tại \(b\) để có đường đi từ \(a\) đến \(c\). Nếu quy ước đường đi có độ dài 0, quan hệ đạt được còn có tính phản xạ.

Trong khi đó, quan hệ “có cạnh trực tiếp” không nhất thiết bắc cầu. Cạnh \(a\to b\) và \(b\to c\) không bắt buộc kéo theo cạnh \(a\to c\).

## 9. Bao đóng bắc cầu

Nếu một quan hệ chưa bắc cầu, ta có thể thêm các cặp còn thiếu để thu được một quan hệ bắc cầu nhỏ nhất chứa quan hệ ban đầu. Quan hệ đó được gọi là **bao đóng bắc cầu** (transitive closure).

Với quan hệ cạnh của đồ thị, bao đóng bắc cầu biểu diễn quan hệ có đường đi giữa các đỉnh. Nếu \(R\) là quan hệ cạnh trực tiếp, bao đóng bắc cầu chứa \((a,c)\) khi có một đường đi có độ dài ít nhất 1 từ \(a\) đến \(c\).

Một thuật toán phổ biến để tính bao đóng bắc cầu là Warshall. Ý tưởng là lần lượt cho phép các đỉnh trung gian \(k\) được dùng trên đường đi:

~~~text
reach = adjacencyMatrix
for k = 1 to n:
    for i = 1 to n:
        for j = 1 to n:
            reach[i][j] =
                reach[i][j] OR (reach[i][k] AND reach[k][j])
~~~

Sau khi xử lý hết các đỉnh trung gian, reach[i][j] cho biết có đường đi từ \(i\) đến \(j\) theo quy ước khởi tạo. Nếu muốn quan hệ đạt được phản xạ, khởi tạo thêm reach[i][i] = true cho mọi \(i\). Nếu chỉ muốn đường đi có ít nhất một cạnh, cần khởi tạo theo cạnh ban đầu và giữ đúng cách xử lý chu trình.

Thuật toán Warshall có độ phức tạp thời gian \(O(n^3)\) và dùng ma trận \(O(n^2)\). Bao đóng bắc cầu hữu ích khi cần truy vấn lặp lại khả năng đạt được giữa nhiều cặp đỉnh.

## 10. Tính bắc cầu trong các cấu trúc toán học

### 10.1. Quan hệ tương đương

Một quan hệ tương đương phải đồng thời phản xạ, đối xứng và bắc cầu. Tính bắc cầu đảm bảo nếu \(a\) tương đương với \(b\), và \(b\) tương đương với \(c\), thì \(a\) và \(c\) cũng thuộc cùng lớp tương đương.

Ví dụ, quan hệ “có cùng số dư khi chia cho 3” trên số nguyên là quan hệ tương đương. Nếu \(a\) có cùng số dư với \(b\), và \(b\) có cùng số dư với \(c\), thì \(a\) cũng có cùng số dư với \(c\).

### 10.2. Quan hệ thứ tự

Quan hệ thứ tự bộ phận thường phải phản xạ, phản đối xứng và bắc cầu. Quan hệ \(\subseteq\) trên tập hợp là một ví dụ. Nếu \(A\subseteq B\) và \(B\subseteq C\), thì \(A\subseteq C\).

Tính bắc cầu giúp suy ra quan hệ giữa hai phần tử dù ta chỉ biết các liên kết qua một phần tử trung gian.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra một vài bộ ba rồi kết luận quan hệ bắc cầu | Tính bắc cầu yêu cầu đúng với mọi bộ ba | Dùng chứng minh tổng quát hoặc duyệt hết các bộ ba hữu hạn |
| Cho rằng quan hệ có tính bắc cầu vì có đường đi | Đường đi hai bước không đồng nghĩa có cạnh trực tiếp | Phân biệt quan hệ cạnh trực tiếp với quan hệ đạt được |
| Nhầm bắc cầu với phản xạ | Một tính chất xét chuỗi hai liên kết, tính chất kia xét \(aRa\) | Viết riêng công thức định nghĩa |
| Bỏ sót cặp \((a,c)\) khi ghép \((a,b)\) và \((b,c)\) | Không kiểm tra kết luận của định nghĩa | Tìm cặp đầu và cuối tương ứng |
| Kiểm tra thành viên bằng danh sách nhưng tính độ phức tạp như tập băm | Tra cứu tuyến tính không có chi phí \(O(1)\) | Nêu rõ cấu trúc dữ liệu biểu diễn \(R\) |
| Dùng ma trận số học thông thường thay cho tích Boolean | Phép nhân/cộng số học không biểu diễn đúng điều kiện tồn tại trung gian | Dùng AND cho phép nhân và OR cho phép cộng |
| Thêm cặp vào quan hệ mà không kiểm tra mục tiêu | Có thể thêm thừa hoặc chưa tạo bao đóng nhỏ nhất | Chỉ thêm các cặp được suy ra từ các đường đi cần thiết |

## 12. Bài tập tự kiểm tra

**Câu 1.** Phát biểu định nghĩa tính bắc cầu bằng ký hiệu lượng từ và phép kéo theo.

**Câu 2.** Cho \(A=\{1,2,3,4\}\) và \(R=\{(1,2),(2,3),(1,3),(3,4),(2,4)\}\). Quan hệ có bắc cầu không? Hãy kiểm tra các chuỗi liên kết có thể có.

**Câu 3.** Cho \(R=\{(a,b),(b,c)\}\) trên tập \(\{a,b,c\}\). Cần thêm cặp nào để quan hệ bắc cầu? Sau khi thêm, quan hệ đã bắc cầu chưa?

**Câu 4.** Vì sao quan hệ nhỏ hơn nghiêm ngặt \(<\) trên số nguyên là bắc cầu nhưng không phản xạ?

**Câu 5.** Một đồ thị có cạnh \(u\to v\) và \(v\to w\), nhưng không có cạnh \(u\to w\). Quan hệ cạnh trực tiếp có bắc cầu không? Quan hệ có đường đi có bắc cầu không?

**Câu 6.** Với ma trận Boolean \(M\), điều kiện nào tương đương với tính bắc cầu của quan hệ?

### Gợi ý đáp án

1. \(\forall a,b,c\in A,\ ((aRb\land bRc)\rightarrow aRc)\).
2. Kiểm tra tính bắc cầu: \(1R2\) và \(2R3\) cần \(1R3\), đã có; \(2R3\) và \(3R4\) cần \(2R4\), đã có; \(1R3\) và \(3R4\) cần \(1R4\), nhưng chưa có. Vì vậy quan hệ không bắc cầu.
3. Cần thêm \((a,c)\). Khi đó không còn chuỗi hai liên kết nào thiếu cặp nối trực tiếp, nên quan hệ bắc cầu.
4. Nếu \(a<b\) và \(b<c\), thì \(a<c\); nhưng không có số nguyên nào thỏa \(a<a\), nên quan hệ không phản xạ.
5. Quan hệ cạnh trực tiếp không bắc cầu vì thiếu \((u,w)\). Quan hệ có đường đi là bắc cầu vì ghép hai đường đi tại \(v\) tạo đường đi từ \(u\) đến \(w\).
6. \(M^2\le M\) theo từng phần tử, trong đó phép nhân ma trận là phép nhân Boolean.

## Kết luận

Quan hệ \(R\) trên \(A\) bắc cầu khi mọi chuỗi \(aRb\) và \(bRc\) đều kéo theo \(aRc\). Ta có thể chứng minh tính chất này bằng lập luận tổng quát, bác bỏ nó bằng một phản ví dụ, hoặc kiểm tra một quan hệ hữu hạn bằng cách duyệt các bộ ba hay dùng tích Boolean của ma trận quan hệ. Tính bắc cầu là nền tảng của quan hệ tương đương, quan hệ thứ tự và khả năng đạt được trong đồ thị; phân biệt cạnh trực tiếp với đường đi giúp tránh nhiều nhầm lẫn khi mô hình hóa thuật toán.
