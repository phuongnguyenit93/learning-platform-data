# Logarit lặp và hàm nghịch đảo Ackermann ở mức định hướng

Trong phân tích thuật toán, ta thường gặp các tốc độ tăng trưởng như hằng số, logarit, tuyến tính và \(n\log n\). Tuy nhiên, một số thuật toán có chi phí tăng chậm hơn cả logarit: logarit lặp \(\log^* n\) và hàm nghịch đảo Ackermann \(\alpha(n)\). Hai hàm này xuất hiện trong những phân tích nâng cao, đặc biệt khi số lần biến đổi dữ liệu hoặc chi phí khấu hao phụ thuộc vào một cấu trúc phân cấp rất sâu. Chúng tăng chậm đến mức thường chỉ nhận các giá trị nhỏ trong quy mô dữ liệu thực tế, nhưng về mặt toán học chúng vẫn tăng không bị chặn khi đầu vào tiến đến vô hạn.

Bài học này thuộc chương **Tốc độ tăng trưởng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Mục tiêu của bài là nhận diện hai tốc độ tăng trưởng rất chậm, hiểu cách định nghĩa chúng, biết vì sao chúng xuất hiện trong phân tích và diễn giải đúng các kết quả có chứa \(\log^* n\) hoặc \(\alpha(n)\).

## 1. Vì sao cần những hàm tăng trưởng rất chậm?

Nhiều thuật toán có thể được phân tích bằng một số lớp quen thuộc:

\[
1,\quad \log n,\quad n,\quad n\log n,\quad n^2.
\]

Nhưng không phải mọi thuật toán đều có chi phí thuộc các lớp này. Một số thuật toán lặp lại phép biến đổi làm kích thước giảm nhanh hơn phép chia đôi; số bước có thể chỉ là số lần lấy logarit liên tiếp cho đến khi giá trị đủ nhỏ. Một số cấu trúc dữ liệu có chi phí khấu hao được chứng minh bằng một phân cấp hàm tăng cực nhanh; khi đảo phân cấp đó, ta nhận được hàm nghịch đảo Ackermann, tăng còn chậm hơn logarit lặp.

Hai hàm này hữu ích vì chúng mô tả phần chi phí phụ rất nhỏ trong một số thuật toán:

- \(\log^* n\) đếm số lần lấy logarit liên tiếp cần thiết để đưa \(n\) xuống một ngưỡng cố định.
- \(\alpha(n)\) là một dạng hàm nghịch đảo của phân cấp Ackermann; nó đếm mức phân cấp cần đạt để vượt qua kích thước \(n\).

Khi một thuật toán có thời gian \(O(n\alpha(n))\), ta không nên thay \(\alpha(n)\) bằng 0 hoặc xem nó là hằng số theo nghĩa toán học. Ta có thể nói hàm này rất nhỏ trong các kích thước thực tế, nhưng vẫn phải giữ nó trong biểu thức tiệm cận nếu phân tích cho mọi \(n\).

## 2. Định nghĩa logarit lặp \(\log^* n\)

Logarit lặp, ký hiệu \(\log^* n\) (đọc là “log-star của \(n\)”), là số lần cần lấy logarit cơ số 2 liên tiếp để kết quả không lớn hơn 1.

Để định nghĩa rõ ràng, đặt:

\[
\log^{(0)} n=n,
\qquad
\log^{(k+1)}n=\log_2\left(\log^{(k)}n\right)
\]

trong khi giá trị hiện tại vẫn lớn hơn 1. Với \(n>1\):

\[
\boxed{\log^* n
=\min\{k\geq0:\log^{(k)}n\leq1\}.}
\]

Theo quy ước này, \(\log^* n=0\) khi \(0<n\leq1\). Trong phân tích thuật toán, đầu vào thường là số nguyên dương và ta quan tâm chủ yếu đến \(n>1\).

Điểm quan trọng: \(\log^* n\) đếm số lần lấy logarit, chứ không phải giá trị của một logarit duy nhất, cũng không phải \(\log(\log n)\) với đúng hai lần lấy logarit.

### 2.1. Ví dụ tính từng bước

Với \(n=16\):

\[
16
\xrightarrow{\log_2}4
\xrightarrow{\log_2}2
\xrightarrow{\log_2}1.
\]

Cần 3 lần lấy logarit, do đó:

\[
\log^*16=3.
\]

Với \(n=65536=2^{16}\):

\[
65536
\to16
\to4
\to2
\to1,
\]

nên:

\[
\log^*65536=4.
\]

Với \(n=2^{65536}\), lần lấy logarit đầu tiên đưa giá trị về 65536; sau đó cần thêm 4 lần như ví dụ trên. Vì vậy \(\log^*(2^{65536})=5\).

### 2.2. Các ngưỡng tăng theo tháp lũy thừa

Ta có thể hiểu logarit lặp thông qua một dãy ngưỡng:

\[
L_0=1,\qquad L_{k+1}=2^{L_k}.
\]

Các giá trị đầu tiên:

| \(k\) | \(L_k\) |
|---:|---:|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 16 |
| 4 | 65.536 |
| 5 | \(2^{65.536}\) |

Theo định nghĩa:

\[
\log^*n=\min\{k:n\leq L_k\}.
\]

Nói cách khác, \(\log^*n\) là chiều cao nhỏ nhất của tháp lũy thừa cơ số 2 trong dãy ngưỡng trên đủ lớn để bao phủ \(n\). Các ngưỡng tăng cực nhanh, vì vậy số lần lấy logarit tăng rất chậm.

### 2.3. Cơ số logarit

Trong định nghĩa, ta chọn cơ số 2 để cụ thể hóa cách tính. Những tài liệu khác có thể chọn một cơ số cố định khác lớn hơn 1 hoặc chọn ngưỡng dừng khác. Các quy ước này có thể làm thay đổi một lượng hằng số nhỏ trong giá trị hàm, nhưng không thay đổi bản chất tăng trưởng cực chậm của logarit lặp. Khi cần tính giá trị chính xác, phải dùng đúng quy ước được đề bài hoặc tài liệu chỉ định.

## 3. So sánh \(\log^* n\) với logarit thông thường

Logarit thông thường trả về một giá trị số:

\[
\log_2 n.
\]

Logarit lặp trả về số lần lấy logarit:

\[
\log^*n.
\]

Chẳng hạn, với \(n=65536\), ta có \(\log_2n=16\), nhưng \(\log^*n=4\). Hai biểu thức đo hai đại lượng khác nhau.

Với \(n\) đủ lớn, logarit lặp tăng chậm hơn logarit thông thường:

\[
\log^*n=o(\log n).
\]

Điều này có thể hình dung từ định nghĩa: để \(\log^*n\) tăng thêm một đơn vị, \(n\) phải vượt qua một ngưỡng được tạo bằng cách nâng 2 lên lũy thừa của ngưỡng trước đó. Trong khi đó, \(\log n\) chỉ cần tăng theo giá trị của logarit thông thường.

Một so sánh định hướng:

\[
1 \prec \log^*n \prec \log n \prec n,
\]

trong đó \(\prec\) biểu thị hàm bên trái tăng chậm hơn hàm bên phải khi \(n\) tiến đến vô hạn. Dấu này mô tả tốc độ tăng trưởng, không phải thứ tự thời gian chạy của mọi chương trình có hệ số hằng khác nhau trên đầu vào hữu hạn.

### 3.1. Một vòng lặp có \(\log^* n\) lần lặp

Xét thuật toán giả:

~~~text
x = n
dem = 0
while x > 1:
    x = log2(x)
    dem = dem + 1
return dem
~~~

Mỗi vòng thay \(x\) bằng \(\log_2x\). Theo định nghĩa, số vòng lặp chính là \(\log^*n\). Nếu mỗi vòng thực hiện một số thao tác hằng số và phép tính logarit được xem là thao tác hằng số trong mô hình đang dùng, thời gian là:

\[
T(n)=\Theta(\log^*n).
\]

Trong mô hình số học trên số có độ chính xác tùy ý, bản thân việc tính logarit có thể không phải \(O(1)\). Khi đó phải tính riêng chi phí của phép tính logarit. Ví dụ trên nhằm minh họa số vòng lặp, không khẳng định mọi cách biểu diễn số đều có phép logarit hằng số.

### 3.2. Phân biệt với vòng lặp chia đôi

Vòng lặp:

~~~text
x = n
while x > 1:
    x = x / 2
~~~

có khoảng \(\log_2n\) lần lặp, không phải \(\log^*n\). Mỗi bước chia đôi làm giảm giá trị theo một tỉ lệ cố định; logarit lặp lại lấy logarit của giá trị hiện tại. Hai phép biến đổi có tốc độ giảm rất khác nhau.

## 4. Khi nào \(\log^* n\) xuất hiện?

Logarit lặp có thể xuất hiện khi:

- Một thuật toán áp dụng liên tiếp phép logarit cho kích thước hoặc một đại lượng trung gian.
- Một cấu trúc dữ liệu chia các mức theo ngưỡng dạng tháp lũy thừa.
- Một chứng minh phân tích số tầng của một quá trình mà ngưỡng giữa các tầng tăng theo lũy thừa.
- Một thuật toán có một số vòng lặp phụ thuộc vào số lần biến đổi lặp đưa đại lượng về ngưỡng cố định.

Không nên gắn \(\log^*n\) vào mọi thuật toán có chia để trị. Chia đôi thông thường tạo ra \(\Theta(\log n)\) mức; chỉ khi quá trình lặp hoặc phân cấp có cấu trúc tương ứng mới xuất hiện \(\log^*n\).

Một số phân tích cấu trúc dữ liệu nâng cao dùng \(\log^*n\) để mô tả số tầng hoặc số lần một đại lượng có thể chuyển qua các cấp. Trong những trường hợp đó, việc chứng minh thường phụ thuộc vào cách định nghĩa ngưỡng và bất biến của cấu trúc; chỉ nhìn mã nguồn có phép chia hoặc phép logarit chưa đủ để kết luận.

## 5. Phân cấp Ackermann: ý tưởng trực quan

Hàm Ackermann là một hàm số nguyên nổi tiếng tăng rất nhanh. Điểm quan trọng đối với phân tích thuật toán không phải là tính một giá trị khổng lồ của nó, mà là hiểu rằng nó tạo ra một phân cấp tăng trưởng vượt xa các hàm sơ cấp quen thuộc.

Ta có thể hình dung các cấp:

- Cấp thấp tạo ra các hàm gần tuyến tính.
- Cấp tiếp theo tạo ra hàm tăng nhanh như hàm mũ.
- Các cấp cao hơn lặp lại phép tăng trưởng của cấp trước nhiều lần.
- Khi chỉ số cấp tăng, giá trị hàm vượt qua các tháp lũy thừa có chiều cao tăng.

Hàm nghịch đảo Ackermann đảo chiều phân cấp này. Vì hàm Ackermann tăng cực nhanh, hàm nghịch đảo của nó tăng cực chậm.

## 6. Một định nghĩa Ackermann dùng để định hướng

Có nhiều cách định nghĩa và đánh chỉ số hàm Ackermann. Để có một ví dụ nhất quán, ta dùng phiên bản hai tham số sau với \(i,j\) là các số nguyên không âm:

\[
A(0,j)=j+1,
\]

\[
A(i+1,0)=A(i,1),
\]

\[
A(i+1,j+1)=A(i,A(i+1,j)).
\]

Ở mỗi cấp \(i+1\), hàm được xây dựng bằng cách lặp hàm ở cấp \(i\). Khi cấp tăng, tốc độ tăng trưởng tăng rất nhanh.

Một vài cấp đầu có dạng:

| Cấp \(i\) | Dạng hàm \(A(i,j)\) |
|---:|---|
| 0 | \(j+1\) |
| 1 | \(j+2\) |
| 2 | \(2j+3\) |
| 3 | \(2^{j+3}-3\) |
| 4 | Tăng theo một tháp lũy thừa lặp |

Có thể kiểm tra cấp 2:

\[
A(2,0)=A(1,1)=3,
\]

và:

\[
A(2,j+1)=A(1,A(2,j))=A(2,j)+2,
\]

nên \(A(2,j)=2j+3\). Ở cấp 3, mỗi bước áp dụng hàm cấp 2 lên kết quả trước, dẫn đến:

\[
A(3,j)=2^{j+3}-3.
\]

Đến cấp 4, mỗi bước áp dụng một hàm mũ lên kết quả trước. Các cấp tiếp theo tăng nhanh hơn rất nhiều.

Mục đích của định nghĩa này là làm rõ cấu trúc phân cấp. Trong thực tế, các tài liệu thuật toán có thể dùng biến thể Ackermann khác, đánh chỉ số khác hoặc định nghĩa qua một dãy hàm một tham số. Khi so sánh công thức chính xác, cần kiểm tra quy ước của tài liệu.

## 7. Hàm nghịch đảo Ackermann \(\alpha(n)\)

Một định nghĩa định hướng thường dùng là lấy đường chéo của phân cấp Ackermann rồi đảo nó:

\[
\boxed{\alpha(n)=
\min\{i\geq1:A(i,i)\geq n\}.}
\]

Nghĩa là \(\alpha(n)\) cho biết chỉ số cấp nhỏ nhất mà giá trị Ackermann trên đường chéo đã đạt hoặc vượt \(n\).

Vì \(A(i,i)\) tăng cực nhanh theo \(i\), chỉ số nhỏ cũng đủ để vượt qua những giá trị \(n\) rất lớn. Do đó \(\alpha(n)\) tăng cực chậm.

Với định nghĩa ở trên:

\[
A(1,1)=3,\qquad A(2,2)=7,\qquad A(3,3)=61.
\]

Ta có thể minh họa:

| Miền của \(n\) | Giá trị \(\alpha(n)\) theo quy ước này |
|---|---:|
| \(1\leq n\leq3\) | 1 |
| \(4\leq n\leq7\) | 2 |
| \(8\leq n\leq61\) | 3 |
| \(62\leq n\leq A(4,4)\) | 4 |

Các ngưỡng sau đó lớn đến mức không cần khai triển thành số thập phân để hiểu ý nghĩa của hàm.

### 7.1. Vì sao phải nói rõ biến thể?

Trong sách và bài báo, ký hiệu \(\alpha(n)\) không phải lúc nào cũng dùng đúng một định nghĩa duy nhất. Có tài liệu dùng hàm Ackermann một tham số, có tài liệu dùng hai tham số, có tài liệu lấy nghịch đảo theo đường chéo hoặc theo một dãy ngưỡng khác. Các biến thể chuẩn thường có hành vi tăng trưởng tương đương ở mức tiệm cận cần dùng, nhưng giá trị cụ thể tại một \(n\) hữu hạn có thể lệch nhau một vài đơn vị.

Vì vậy:

- Khi học khái niệm, có thể hiểu \(\alpha(n)\) là một hàm nghịch đảo Ackermann tăng cực chậm.
- Khi phát biểu một định lý chính xác, phải dùng định nghĩa mà định lý đó chọn.
- Không nên so sánh hai con số \(\alpha(n)\) lấy từ hai tài liệu khác quy ước mà không kiểm tra cách đánh chỉ số.

### 7.2. Hàm nghịch đảo không phải phép chia đơn giản

Tên “nghịch đảo” không có nghĩa \(\alpha(n)=1/A(n)\). Nó chỉ quan hệ đảo về mức tăng: nếu hàm Ackermann cần tăng đến một cấp rất nhỏ để vượt qua \(n\), hàm nghịch đảo trả về cấp đó.

Tương tự, \(\log^*n\) cũng là số bước đảo một quá trình lặp lũy thừa. Cả hai đều là hàm đếm mức hoặc số lần biến đổi, không phải nghịch đảo số học theo phép chia.

## 8. So sánh định hướng giữa \(\log^* n\) và \(\alpha(n)\)

Cả hai hàm đều tăng cực chậm, nhưng được xây dựng từ các quá trình khác nhau:

- \(\log^*n\) đảo quá trình lặp lấy logarit, tương ứng với các ngưỡng tháp lũy thừa cơ số cố định.
- \(\alpha(n)\) đảo một phân cấp Ackermann, trong đó mỗi cấp có thể tăng nhanh hơn các cấp lũy thừa lặp cố định.

Với các định nghĩa chuẩn thường dùng trong phân tích thuật toán, hàm nghịch đảo Ackermann tăng chậm hơn logarit lặp. Một cách ghi nhớ ở mức định hướng là:

\[
1\ \preceq\ \alpha(n)\ \preceq\ \log^*n
\ \prec\ \log n\ \prec\ n,
\]

trong đó quan hệ giữa các hàm nghịch đảo có thể thay đổi theo quy ước chính xác, còn thứ tự tăng trưởng rất chậm so với logarit và tuyến tính là điểm quan trọng. Không dùng biểu thức định hướng này để suy ra các ngưỡng số học chính xác nếu chưa cố định định nghĩa \(\alpha\).

Hai hàm đều không bị chặn về mặt toán học. Việc chúng giữ giá trị nhỏ với mọi kích thước dữ liệu có thể xử lý trong ứng dụng không làm chúng trở thành hàm hằng trong định nghĩa tiệm cận.

## 9. Ứng dụng tiêu biểu: cấu trúc tập hợp rời nhau

Một ứng dụng nổi tiếng của hàm nghịch đảo Ackermann là cấu trúc dữ liệu tập hợp rời nhau, thường gọi là Disjoint Set Union (DSU) hoặc Union-Find.

DSU quản lý một tập các phần tử được chia thành những nhóm đôi một rời nhau. Nó hỗ trợ ba thao tác cơ bản:

- make_set(x): tạo một tập chỉ chứa phần tử \(x\).
- find(x): tìm đại diện của tập chứa \(x\).
- union(x, y): hợp nhất hai tập chứa \(x\) và \(y\).

DSU hữu ích khi cần theo dõi thành phần liên thông trong đồ thị, kiểm tra hai đỉnh có thuộc cùng thành phần hay không, hoặc hợp nhất các nhóm khi xử lý cạnh.

### 9.1. Biểu diễn bằng rừng cây

Mỗi tập được biểu diễn bởi một cây có gốc. Gốc là đại diện của tập; mỗi nút lưu liên kết đến cha. Nếu nút là gốc, cha của nó trỏ đến chính nó.

Thao tác find(x) đi theo các liên kết cha cho đến gốc. Thao tác union(x,y) tìm hai gốc rồi nối một cây vào cây kia nếu chúng khác nhau.

Nếu không kiểm soát chiều cao cây, một chuỗi hợp nhất có thể tạo cây rất lệch. Khi đó một thao tác find có thể phải đi qua nhiều nút, dẫn đến thời gian tuyến tính theo số phần tử trong trường hợp xấu.

### 9.2. Hợp nhất theo kích thước hoặc hạng

Một cải tiến là luôn nối cây nhỏ hơn vào cây lớn hơn. Có thể dùng kích thước cây hoặc một đại lượng gọi là rank để quyết định gốc nào trở thành con.

Với hợp nhất theo kích thước, mỗi khi độ sâu của một nút tăng, kích thước cây chứa nút đó ít nhất tăng gấp đôi. Vì kích thước không vượt quá \(n\), độ sâu cây bị chặn bởi \(O(\log n)\).

Hợp nhất theo rank có lập luận tương tự: rank chỉ tăng khi hai cây có cùng rank được hợp nhất; số nút tối thiểu trong cây có rank \(r\) tăng ít nhất theo hàm mũ của \(r\). Vì vậy rank tối đa là \(O(\log n)\).

Chỉ dùng hợp nhất theo kích thước hoặc rank đã giới hạn độ cao cây và cho thời gian \(O(\log n)\) trong trường hợp xấu nhất cho find.

### 9.3. Nén đường đi

Một cải tiến nữa là nén đường đi (path compression). Khi gọi find(x), sau khi tìm được gốc, ta cập nhật cha của các nút đã đi qua để chúng trỏ trực tiếp đến gốc.

Mã giả:

~~~text
find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Sau một lần tìm, các nút trên đường đi có liên kết ngắn hơn trong những lần tìm tiếp theo. Kết hợp nén đường đi với hợp nhất theo rank hoặc kích thước tạo ra hiệu năng khấu hao rất tốt.

### 9.4. Cận khấu hao chứa hàm nghịch đảo Ackermann

Với \(n\) phần tử và một chuỗi \(m\) thao tác make_set, find, union, cách cài đặt dùng hợp nhất theo rank hoặc kích thước kết hợp nén đường đi có tổng chi phí khấu hao thường được mô tả ở dạng:

\[
O\bigl(n+m\alpha(n)\bigr)
\]

theo một quy ước một tham số thông dụng. Một số phân tích chặt hơn dùng hàm nghịch đảo Ackermann hai tham số \(\alpha(m,n)\), nên công thức cụ thể có thể khác theo định nghĩa và mô hình thao tác.

Ý nghĩa của kết quả không phải mỗi thao tác riêng lẻ luôn chạy trong đúng \(\alpha(n)\) bước. Đây là cận khấu hao cho cả chuỗi thao tác: một số thao tác riêng lẻ có thể tốn nhiều hơn, nhưng tổng công việc bị chặn bởi biểu thức trên.

### 9.5. Vì sao đây là kết quả đáng chú ý?

Nếu bỏ qua các hằng số và phần khởi tạo, hệ số phụ \(\alpha(n)\) tăng chậm đến mức gần như không đổi trong mọi quy mô dữ liệu thực tế. Điều đó khiến DSU kết hợp nén đường đi và hợp nhất theo rank/kích thước rất hiệu quả trong các thuật toán đồ thị, chẳng hạn Kruskal để tìm cây khung nhỏ nhất.

Tuy nhiên, phân tích vẫn giữ \(\alpha(n)\), vì hàm này không phải hằng số toán học. Viết \(O(m)\) có thể là một mô tả thực dụng trong một ngữ cảnh giới hạn kích thước, nhưng không thay thế định lý tiệm cận \(O(n+m\alpha(n))\) khi phân tích tổng quát.

## 10. Phân tích khấu hao và ý nghĩa của \(\alpha(n)\)

Phân tích khấu hao đánh giá tổng chi phí của một chuỗi thao tác rồi phân bổ chi phí đó cho các thao tác trong chuỗi. Nó không đồng nghĩa với thời gian trung bình theo xác suất.

Trong DSU, một lần find có thể đi qua nhiều nút. Nhưng sau khi nén đường đi, cấu trúc được cải thiện; những lần tìm sau có thể đi qua ít nút hơn. Việc đánh giá từng thao tác độc lập sẽ bỏ qua lợi ích tích lũy từ các thao tác trước.

Chứng minh cận nghịch đảo Ackermann sử dụng một phân cấp các mức và phân tích cách các nút có thể thay đổi cha hoặc rank qua chuỗi thao tác. Các cấp cao hơn của phân cấp Ackermann tăng rất nhanh; số mức mà một phần tử có thể đi qua được chặn bởi hàm nghịch đảo tương ứng. Vì thế \(\alpha(n)\) xuất hiện như một hệ số rất nhỏ trong tổng chi phí.

Ở mức định hướng, cần nhớ ba điểm:

1. Cận là cho cả chuỗi thao tác và mang tính khấu hao.
2. Hai cải tiến — nén đường đi và hợp nhất theo rank/kích thước — được dùng kết hợp để đạt cận rất nhỏ.
3. Hàm \(\alpha(n)\) xuất hiện do cấu trúc phân cấp trong chứng minh, không phải vì mã DSU trực tiếp tính hàm Ackermann.

Không cần tính các giá trị Ackermann khổng lồ để sử dụng DSU. Trong cài đặt, ta chỉ lưu mảng cha và rank hoặc kích thước; hàm nghịch đảo Ackermann thuộc về phân tích lý thuyết.

## 11. Cách diễn giải các biểu thức chứa \(\log^* n\) và \(\alpha(n)\)

Giả sử ta có ba thuật toán với thời gian:

\[
T_1(n)=\Theta(n),
\]

\[
T_2(n)=\Theta(n\log^*n),
\]

\[
T_3(n)=\Theta(n\log n).
\]

Vì \(\log^*n\) tăng chậm hơn \(\log n\), với \(n\) đủ lớn:

\[
n\ \preceq\ n\log^*n\ \preceq\ n\log n.
\]

Nếu thay hệ số \(\log^*n\) bằng \(\alpha(n)\) trong một phân tích có cơ sở:

\[
T_4(n)=\Theta(n\alpha(n)),
\]

thì đây vẫn là hàm tăng nhanh hơn tuyến tính theo nghĩa tiệm cận nếu \(\alpha(n)\) không bị chặn, nhưng phần tăng thêm rất nhỏ. Không nên kết luận \(n\alpha(n)=\Theta(n)\), vì điều đó đòi hỏi \(\alpha(n)=O(1)\), trong khi \(\alpha(n)\) không bị chặn khi \(n\) tiến đến vô hạn.

Một cách kiểm tra hữu ích là chia biểu thức cho \(n\):

\[
\frac{n\alpha(n)}{n}=\alpha(n).
\]

Nếu \(\alpha(n)\) tăng không bị chặn, tỉ số không bị chặn; do đó \(n\alpha(n)\) không thuộc \(\Theta(n)\). Dù tốc độ tăng rất chậm, khác biệt tiệm cận vẫn tồn tại.

## 12. Cách đọc một định lý có hàm nghịch đảo Ackermann

Khi gặp phát biểu như “một chuỗi \(m\) thao tác có thời gian \(O(n+m\alpha(n))\)”, hãy kiểm tra:

- \(n\) là số phần tử ban đầu hay kích thước đầu vào khác?
- \(m\) là tổng số thao tác nào? Có tính make_set không?
- Cận là tổng thời gian hay cận cho một thao tác riêng?
- Đây là cận xấu nhất, kỳ vọng hay khấu hao?
- DSU có dùng cả nén đường đi và hợp nhất theo rank/kích thước không?
- Tác giả định nghĩa \(\alpha(n)\) theo biến thể nào?

Các câu hỏi này giúp tránh áp dụng kết quả đúng cho một cấu trúc dữ liệu sang một cài đặt khác thiếu điều kiện. Chẳng hạn, chỉ dùng nén đường đi mà không dùng quy tắc hợp nhất thích hợp không tự động cho cùng cận như định lý kết hợp cả hai kỹ thuật.

## 13. Những nhầm lẫn thường gặp

- **Nhầm \(\log^*n\) với \(\log\log n\):** \(\log^*n\) tiếp tục lấy logarit cho đến khi đạt ngưỡng, nên số lần lấy logarit không cố định.
- **Nhầm log-star với số lần chia đôi:** chia đôi lặp lại tạo \(\Theta(\log n)\) bước; lấy logarit lặp tạo \(\log^*n\) bước.
- **Coi \(\log^*n\) là hằng số:** nó rất nhỏ trong thực tế nhưng vẫn tăng không bị chặn về mặt toán học.
- **Coi hàm Ackermann là một hàm mũ thông thường:** các cấp cao hơn được xây dựng bằng cách lặp các cấp trước và tăng nhanh hơn rất nhiều.
- **Hiểu \(\alpha(n)\) là \(1/A(n)\):** đây là hàm nghịch đảo theo mức của một phân cấp, không phải nghịch đảo số học đơn giản.
- **Giả định mọi tài liệu dùng cùng một \(\alpha\):** định nghĩa và cách đánh chỉ số có thể khác; cần đọc quy ước của định lý.
- **Nói chi phí mỗi thao tác DSU luôn là \(\alpha(n)\):** cận nổi tiếng là cận khấu hao cho chuỗi thao tác, không phải khẳng định cận chặt cho từng lần gọi.
- **Bỏ điều kiện của DSU:** kết quả thường cần kết hợp nén đường đi với hợp nhất theo rank hoặc kích thước.
- **Thay \(n\alpha(n)\) bằng \(n\) trong phân tích tiệm cận:** điều này làm mất một hệ số không bị chặn, dù hệ số tăng rất chậm.
- **Cho rằng phải tính Ackermann trong chương trình:** hàm này thường chỉ xuất hiện trong chứng minh độ phức tạp, không cần được tính khi chạy thuật toán.

## 14. Quy trình nhận diện và sử dụng hai hàm

Khi phân tích một thuật toán có biểu thức tăng trưởng lạ, hãy làm theo các bước:

1. **Xác định đại lượng đang được đếm:** số lần lặp, số mức, số thao tác, thời gian hay bộ nhớ.
2. **Kiểm tra phép biến đổi:** nếu mỗi bước lấy logarit của giá trị hiện tại và dừng ở ngưỡng, xem số bước có phải \(\log^*n\) không.
3. **Phân biệt phép chia với phép logarit:** giảm theo tỉ lệ cố định thường tạo \(\log n\); lấy logarit lặp tạo \(\log^*n\).
4. **Nhận diện phân cấp:** nếu chứng minh dùng một dãy hàm tăng rất nhanh hoặc nhiều cấp lặp, kiểm tra xem hàm nghịch đảo Ackermann có được định nghĩa hay không.
5. **Đọc quy ước:** ghi lại cơ số, ngưỡng dừng, cách đánh chỉ số và biến thể hàm nghịch đảo.
6. **Xác định phạm vi cận:** phân biệt từng thao tác với tổng chuỗi thao tác; kiểm tra có phải phân tích khấu hao không.
7. **Kết hợp với phần chi phí còn lại:** nếu thuật toán xử lý \(n\) phần tử và mỗi phần tử có chi phí phụ \(\alpha(n)\), tổng có thể là \(O(n\alpha(n))\).
8. **Giữ ký pháp khi kết luận:** không thay một hàm tăng không bị chặn bằng hằng số chỉ vì giá trị thực tế nhỏ.

## 15. Tự kiểm tra

**Câu 1.** \(\log^*n\) đo đại lượng gì?

**Đáp án:** Số lần lấy logarit cơ số cố định liên tiếp cần thiết để đưa giá trị ban đầu xuống không lớn hơn ngưỡng quy định, ở đây là 1.

**Câu 2.** Theo định nghĩa cơ số 2 trong bài, \(\log^*16\) bằng bao nhiêu?

**Đáp án:** Bằng 3, vì \(16\to4\to2\to1\) cần ba lần lấy logarit.

**Câu 3.** Vòng lặp liên tục chia \(x\) cho 2 cho đến khi \(x\leq1\) có số lần lặp \(\log^*n\) không?

**Đáp án:** Không. Nó có khoảng \(\log_2n\) lần lặp. \(\log^*n\) đếm số lần lấy logarit của giá trị hiện tại.

**Câu 4.** Vì sao logarit lặp tăng rất chậm?

**Đáp án:** Vì để số lần lấy logarit tăng thêm một đơn vị, đầu vào phải vượt qua một ngưỡng được tạo bằng cách nâng 2 lên lũy thừa của ngưỡng trước đó; các ngưỡng này tăng theo tháp lũy thừa.

**Câu 5.** Hàm nghịch đảo Ackermann \(\alpha(n)\) biểu diễn điều gì ở mức định hướng?

**Đáp án:** Nó biểu diễn cấp nhỏ nhất trong một phân cấp Ackermann tăng cực nhanh mà giá trị trên cấp đó đã đạt hoặc vượt \(n\). Vì phân cấp gốc tăng rất nhanh, hàm nghịch đảo tăng cực chậm.

**Câu 6.** Vì sao các tài liệu có thể đưa ra giá trị số khác nhau cho \(\alpha(n)\)?

**Đáp án:** Vì có nhiều biến thể hàm Ackermann, cách đánh chỉ số và cách lấy nghịch đảo. Khi cần giá trị chính xác, phải dùng định nghĩa của tài liệu đang đọc.

**Câu 7.** Cận \(O(n\alpha(n))\) của DSU thường áp dụng cho điều gì?

**Đáp án:** Nó mô tả tổng chi phí khấu hao của một chuỗi thao tác với hợp nhất theo rank hoặc kích thước kết hợp nén đường đi, theo một quy ước inverse-Ackermann đã chọn.

**Câu 8.** Có thể xem \(n\alpha(n)\) là \(\Theta(n)\) vì \(\alpha(n)\) thường rất nhỏ không?

**Đáp án:** Không trong phân tích tiệm cận tổng quát. \(\alpha(n)\) vẫn tăng không bị chặn khi \(n\) tiến đến vô hạn; giá trị nhỏ trong thực tế không biến nó thành hằng số toán học.

## Kết luận

\(\log^*n\) đếm số lần lấy logarit liên tiếp để đưa một giá trị xuống ngưỡng cố định; \(\alpha(n)\) là một dạng nghịch đảo của phân cấp Ackermann và tăng còn chậm hơn nữa theo các quy ước chuẩn. Cả hai xuất hiện trong những phân tích nâng cao, trong đó số mức hoặc chi phí khấu hao phụ thuộc vào các phân cấp tăng rất nhanh. Khi đọc kết quả, cần phân biệt logarit lặp với chia đôi, giữ rõ quy ước của hàm nghịch đảo, và xác định cận đang áp dụng cho từng thao tác hay cho cả chuỗi thao tác. Dù các hàm này rất nhỏ trong ứng dụng, chúng không phải hằng số về mặt tiệm cận và cần được giữ đúng trong biểu thức độ phức tạp.
