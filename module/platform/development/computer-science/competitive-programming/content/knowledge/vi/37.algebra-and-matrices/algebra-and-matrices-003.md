# Tối ưu phép nhân theo kích thước và cấu trúc ma trận

Trong lập trình thi đấu, hai lời giải cùng dùng “nhân ma trận” có thể chênh nhau rất nhiều về thời gian và bộ nhớ. Điểm quyết định thường không phải một công thức nhân mới, mà là **nhân đúng đối tượng, theo đúng thứ tự, và chỉ tính phần kết quả cần thiết**.

Bài này thuộc chương **Đại số và ma trận** của nội dung luyện giải đề lập trình trong giới hạn thời gian và bộ nhớ. Mục tiêu là đi từ ràng buộc đề bài đến cách nhân phù hợp, cài đặt an toàn, tự tạo ca kiểm thử và phân biệt lỗi thuật toán với lỗi triển khai khi đọc kết quả chấm.

## 1. Mục tiêu và kiến thức nền

Sau bài học, bạn cần làm được các việc sau:

- Tính chi phí theo ba kích thước thực tế của một phép nhân, không mặc định mọi ma trận đều vuông.
- Dùng tính kết hợp để đổi cách đặt ngoặc nhưng không đổi thứ tự các thừa số.
- Tận dụng ma trận chéo, hoán vị, tam giác, dải, khối chéo và ma trận thưa.
- Nhận ra khi nào chỉ cần nhân ma trận với vector hoặc tính một hàng, một cột.
- Viết phép nhân modulo có bố trí truy cập bộ nhớ hợp lý và không tràn số.
- Ước lượng cả số phép tính lẫn bộ nhớ trung gian trước khi nộp bài.

Kiến thức nên có: mảng hai chiều, độ phức tạp, số học modulo và định nghĩa phép nhân ma trận. Phần liên quan đến lũy thừa nhắc lại những tính chất cần dùng nên không đòi hỏi đã học một bài khác.

## 2. Bắt đầu từ kích thước, không bắt đầu từ ba vòng lặp

Cho:

\[
A\in R^{n\times p},\qquad B\in R^{p\times m}.
\]

Tích tồn tại vì số cột của \(A\) bằng số hàng của \(B\). Kết quả có kích thước \(n\times m\):

\[
C_{ij}=\sum_{k=0}^{p-1} A_{ik}B_{kj}.
\]

Cách nhân thông thường thực hiện \(npm\) phép nhân vô hướng và một lượng phép cộng cùng bậc. Vì vậy:

- Thời gian: \(O(npm)\).
- Bộ nhớ kết quả: \(O(nm)\).
- Nếu giữ cả hai đầu vào và kết quả: \(O(np+pm+nm)\).

Đây là số phép tính ở mức mô hình, không phải cam kết thời gian chạy theo giây. Phép chia lấy dư, kiểu số, bộ nhớ đệm và giới hạn của hệ thống chấm đều ảnh hưởng đến tốc độ thực tế.

### Ví dụ: hình chữ nhật khác xa hình vuông

Với \(A\) kích thước \(2000\times 8\), \(B\) kích thước \(8\times 2000\), chi phí nhân là:

\[
2000\cdot 8\cdot 2000=32\,000\,000
\]

phép nhân, nhưng kết quả có tới \(4\,000\,000\) ô. Mỗi ô dùng 8 byte thì riêng kết quả đã tốn khoảng 32 MB, chưa tính hai đầu vào, vùng nhớ tạm và chi phí cấp phát.

Đổi thứ tự thành \(BA\) chỉ tạo ma trận \(8\times8\), nhưng **không phải cùng bài toán**. Chỉ được dùng \(BA\) khi đã chứng minh có thể suy ra đại lượng đề yêu cầu từ nó.

### Một phiếu ước lượng trước khi code

Ghi ra bốn dòng:

1. Kích thước mọi đầu vào và đầu ra.
2. Tích ba kích thước của từng phép nhân.
3. Số lần phép nhân được gọi, kể cả trong lũy thừa.
4. Kích thước lớn nhất của các ma trận cùng tồn tại.

Cách này giúp phát hiện lời giải quá chậm hoặc vượt bộ nhớ trước khi viết chi tiết.

## 3. Tính kết hợp: đổi ngoặc, không đổi thứ tự

Nhân ma trận có tính kết hợp:

\[
(AB)C=A(BC),
\]

khi các kích thước tương thích. Tuy nhiên, nói chung \(AB\ne BA\). Tối ưu bằng đổi ngoặc phải giữ nguyên thứ tự \(A,B,C\).

Cho:

- \(A:10\times100\).
- \(B:100\times5\).
- \(C:5\times50\).

Nếu tính \((AB)C\):

- \(AB\): \(10\cdot100\cdot5=5000\) phép nhân, ma trận tạm \(10\times5\).
- Nhân tiếp với \(C\): \(10\cdot5\cdot50=2500\).
- Tổng: **7500**.

Nếu tính \(A(BC)\):

- \(BC\): \(100\cdot5\cdot50=25000\), ma trận tạm \(100\times50\).
- Nhân tiếp với \(A\): \(10\cdot100\cdot50=50000\).
- Tổng: **75000**.

Hai cách cho cùng kết quả toán học, nhưng một cách cần số phép nhân gấp 10 lần và ma trận tạm lớn hơn nhiều.

Với số thực dấu phẩy động, đổi ngoặc có thể làm thay đổi sai số làm tròn. Với số nguyên modulo được cài đặt đúng, kết quả không gặp vấn đề làm tròn này.

### Chuỗi dài: quy hoạch động thứ tự nhân

Có \(r\) ma trận \(M_1,\ldots,M_r\), trong đó \(M_i\) có kích thước \(d_{i-1}\times d_i\).

Đặt \(dp[i][j]\) là số phép nhân vô hướng ít nhất để tính tích \(M_i\cdots M_j\):

\[
dp[i][i]=0,
\]

\[
dp[i][j]=\min_{i\le k<j}
\left(dp[i][k]+dp[k+1][j]+d_{i-1}d_kd_j\right).
\]

Duyệt đoạn theo độ dài tăng dần. Nếu muốn dựng cách đặt ngoặc, lưu thêm điểm chia \(k\) tốt nhất.

- Thời gian: \(O(r^3)\).
- Bộ nhớ: \(O(r^2)\).
- Khi tính chi phí, ép kiểu trước phép nhân và bảo đảm tổng chi phí còn nằm trong kiểu số được chọn.

Không có quy tắc tham lam tổng quát kiểu “luôn nhân cặp tạo ma trận nhỏ nhất”. Quy hoạch động xét đủ các điểm chia nên mới bảo đảm tối ưu theo mô hình chi phí này.

**Giới hạn của mô hình:** công thức trên tối ưu số phép nhân của cách nhân thông thường. Nếu mỗi ma trận có cấu trúc đặc biệt hoặc bộ nhớ là ràng buộc chính, phải xét thêm chi phí thực và cách giải phóng ma trận tạm. Cây ít phép nhân nhất chưa chắc có đỉnh sử dụng bộ nhớ thấp nhất.

## 4. Chỉ tính đầu ra mà đề thật sự hỏi

Trước khi tối ưu toàn bộ tích, hãy hỏi: “Có thật sự cần toàn bộ ma trận kết quả không?”

### 4.1. Ma trận nhân vector

Với vector cột \(x\in R^m\):

\[
y=Bx\in R^p,\qquad z=Ay\in R^n.
\]

Tính \(A(Bx)\) cần:

\[
O(pm+np),
\]

trong khi tạo \(AB\) rồi nhân với \(x\) cần:

\[
O(npm+nm).
\]

Ví dụ \(A:1000\times1000\), \(B:1000\times1000\): tính \(A(Bx)\) cần khoảng 2 triệu phép nhân, còn tạo \(AB\) đã cần khoảng 1 tỷ.

Nếu đề chỉ cần trạng thái cuối cùng của một hệ chuyển trạng thái, vector thường chính là đối tượng cần giữ, thay vì toàn bộ ma trận biến đổi tổng hợp.

### 4.2. Một hàng, một cột hoặc một ô

- Một ô \(C_{ij}\): tích vô hướng của hàng \(i\) của \(A\) và cột \(j\) của \(B\), chi phí \(O(p)\).
- Một hàng của \(C\): hàng tương ứng của \(A\) nhân \(B\), chi phí \(O(pm)\).
- Một cột của \(C\): \(A\) nhân cột tương ứng của \(B\), chi phí \(O(np)\).

Nếu cần nhiều ô khác nhau, tính độc lập chưa chắc tốt hơn tính cả tích. Phải so tổng số truy vấn, khả năng dùng lại kết quả và bộ nhớ.

### 4.3. Lũy thừa tác động lên một vector

Để tính \(A^t x\), lũy thừa nhị phân có thể giữ:

- Ma trận cơ sở \(P\), ban đầu là \(A\).
- Vector kết quả \(v\), ban đầu là \(x\).
- Khi bit hiện tại của \(t\) bằng 1, cập nhật \(v\leftarrow Pv\).
- Bình phương \(P\leftarrow P^2\) để chuyển sang bit tiếp theo.

Điều này thay các phép nhân “ma trận tích lũy với ma trận” bằng “ma trận với vector”. Tuy nhiên, **vẫn còn các lần bình phương ma trận**.

Với ma trận đặc \(n\times n\), tổng thời gian vẫn có thành phần \(O(n^3\log t)\), cộng với \(O(n^2\operatorname{popcount}(t))\) cho các cập nhật vector. Không được kết luận toàn bộ thuật toán chỉ còn \(O(n^2\log t)\).

Trường hợp \(t=0\) trả về \(x\). Nếu có nhiều vector truy vấn cùng số mũ, có thể đáng tính và lưu \(A^t\) một lần rồi áp dụng cho từng vector.

## 5. Nhận diện cấu trúc trước khi nhân

Bảng sau giả sử kích thước tương thích; các trường hợp ma trận vuông dùng bậc \(n\).

| Cấu trúc | Cách xử lý | Điều cần kiểm tra |
|---|---|---|
| Ma trận không | Kết quả toàn 0 | Vẫn cần chi phí ghi nếu phải xuất đủ các ô |
| Ma trận đơn vị | Giữ nguyên đối tượng còn lại | Sao chép vật lý vẫn tốn thời gian theo số ô |
| Ma trận chéo | Co giãn hàng hoặc cột | Đường chéo ở bên trái hay bên phải |
| Ma trận hoán vị | Sắp xếp lại hàng hoặc cột | Hướng ánh xạ hoán vị |
| Ma trận tam giác | Bỏ miền chắc chắn bằng 0 | Cấu trúc có được giữ sau phép nhân không |
| Ma trận dải | Chỉ duyệt vùng gần đường chéo | Độ rộng dải có tăng qua mỗi lần nhân |
| Ma trận khối chéo | Nhân độc lập từng khối | Hai bên phải dùng phân hoạch tương thích |
| Ma trận thưa | Chỉ duyệt phần tử khác 0 | Tích có thể trở thành đặc |
| Tích dạng \(UV\), chiều trong nhỏ | Giữ biểu diễn phân tích | Có thật sự cần dựng đủ ma trận lớn không |

### 5.1. Ma trận chéo

Với \(D=\operatorname{diag}(d_0,\ldots,d_{n-1})\):

\[
(DA)_{ij}=d_iA_{ij},\qquad (AD)_{ij}=A_{ij}d_j,
\]

với kích thước \(D\) phù hợp ở từng phía.

- Nhân bên trái: nhân từng hàng với một hệ số.
- Nhân bên phải: nhân từng cột với một hệ số.
- Với \(A\) có \(n\times m\) ô, chỉ cần \(O(nm)\).

Nếu cả hai ma trận đều chéo, chỉ lưu và nhân hai mảng đường chéo, chi phí \(O(n)\), bộ nhớ \(O(n)\).

Lũy thừa của một ma trận chéo cũng là ma trận chéo. Đây là cấu trúc có lợi xuyên suốt lũy thừa, không chỉ ở phép nhân đầu tiên.

### 5.2. Ma trận hoán vị

Giả sử \(P_{i,p_i}=1\), các vị trí khác bằng 0, và \(p\) là một hoán vị. Khi đó:

\[
(PA)_{ij}=A_{p_i,j}.
\]

Không cần nhân số học, chỉ lấy hàng theo ánh xạ. Tương tự, nhân bên phải tương ứng với hoán vị cột, nhưng cần suy ra đúng chiều ánh xạ thay vì dùng máy móc cùng công thức.

Trong nhiều bài, chỉ cần lưu hoán vị bằng mảng. Hợp thành hai hoán vị mất \(O(n)\), không cần lưu ma trận \(n^2\) ô.

### 5.3. Ma trận tam giác trên

Nếu \(A\) và \(B\) cùng tam giác trên:

- \(C_{ij}=0\) khi \(i>j\).
- Khi \(i\le j\), chỉ các chỉ số \(i\le k\le j\) có thể đóng góp.

Do đó:

\[
C_{ij}=\sum_{k=i}^{j}A_{ik}B_{kj}.
\]

Tổng số bộ \((i,k,j)\) cần xét là:

\[
\frac{n(n+1)(n+2)}{6}.
\]

Đây là cải thiện hệ số so với \(n^3\), nhưng độ phức tạp vẫn là \(O(n^3)\). Không nên mô tả thành thuật toán bậc hai.

Cấu trúc tam giác trên được giữ khi nhân hai ma trận tam giác trên. Trái lại, một ma trận tam giác nhân một ma trận tùy ý không nhất thiết cho kết quả tam giác.

### 5.4. Ma trận dải

Gọi \(w_A\) là nửa độ rộng dải của \(A\): phần tử chỉ có thể khác 0 khi \(|i-k|\le w_A\). Tương tự, \(B_{kj}\) chỉ có thể khác 0 khi \(|k-j|\le w_B\).

Nếu tích có đóng góp khác 0 thì:

\[
|i-j|\le |i-k|+|k-j|\le w_A+w_B.
\]

Vì thế tích nằm trong dải có nửa độ rộng không quá \(w_A+w_B\), bị chặn bởi kích thước ma trận.

Duyệt mỗi \(i\), các \(k\) trong dải của \(A\), rồi các \(j\) trong dải của hàng \(k\) của \(B\), có chi phí:

\[
O\left(n(2w_A+1)(2w_B+1)\right).
\]

Đây là chặn trên; tại biên ma trận có ít phần tử hơn.

**Bẫy lũy thừa:** ma trận ban đầu chỉ có ba đường chéo không có nghĩa mọi bình phương của nó cũng chỉ có ba đường chéo. Dải có thể rộng dần và cuối cùng gần như đặc.

### 5.5. Ma trận khối chéo

Nếu:

\[
A=\operatorname{diag}(A_1,\ldots,A_q),\qquad
B=\operatorname{diag}(B_1,\ldots,B_q),
\]

với cùng cách chia chỉ số thành các khối, thì:

\[
AB=\operatorname{diag}(A_1B_1,\ldots,A_qB_q).
\]

Nếu khối thứ \(i\) có kích thước \(s_i\times s_i\), tổng thời gian nhân đặc là:

\[
O\left(\sum_{i=1}^{q}s_i^3\right)
\]

thay vì \(O((\sum_i s_i)^3)\). Bộ nhớ lưu các khối là \(O(\sum_i s_i^2)\).

Ví dụ 10 khối \(100\times100\): tổng là 10 triệu phép nhân vô hướng, thay vì 1 tỷ khi xử lý như ma trận đặc \(1000\times1000\).

Cần chứng minh các khối thật sự độc lập. Chỉ thấy “nhiều số 0” trong dữ liệu mẫu chưa đủ kết luận có cấu trúc khối chéo.

## 6. Ma trận thưa: tính theo số đóng góp, không chỉ số phần tử khác 0

Một ma trận thưa có ít phần tử khác 0. Để tận dụng, thường lưu danh sách các cặp \((cột,giá\ trị)\) trên mỗi hàng thay vì mảng đầy đủ.

Cách nhân theo hàng:

~~~text
với mỗi hàng i của A:
    tạo bộ tích lũy cho hàng i của C
    với mỗi (k, a) khác 0 trong hàng i của A:
        với mỗi (j, b) khác 0 trong hàng k của B:
            C[i][j] += a * b
    gom các kết quả theo cột j
    bỏ các phần tử có giá trị cuối cùng bằng 0 nếu lưu dạng thưa
~~~

Hai tích khác nhau có thể cùng đóng góp vào một ô, nên cần bộ tích lũy để cộng dồn, không được ghi đè.

Số đóng góp số học được duyệt là:

\[
F=\sum_k
\operatorname{nnz}(A_{*,k})\,
\operatorname{nnz}(B_{k,*}),
\]

trong đó \(\operatorname{nnz}\) là số phần tử khác 0.

Chi phí thực tế còn có:

- Duyệt cấu trúc lưu trữ.
- Tìm hoặc tạo ô tích lũy.
- Gộp các đóng góp cùng cột.
- Sắp xếp cột nếu biểu diễn đầu ra yêu cầu.
- Ghi kết quả.

Nếu dùng bảng băm, chi phí tìm kiếm thường được phân tích theo kỳ vọng, không phải một bảo đảm hằng số cho mọi dữ liệu. Nếu dùng mảng tích lũy kích thước \(m\), có thể dùng danh sách các cột đã chạm để tránh xóa cả \(m\) ô cho mọi hàng.

### Vì sao thưa nhân thưa vẫn có thể thành đặc?

Cho \(A\) là cột \(n\times1\) toàn 1 và \(B\) là hàng \(1\times n\) toàn 1.

- Hai đầu vào chỉ có tổng cộng \(2n\) phần tử.
- Kết quả \(AB\) có \(n^2\) phần tử, tất cả bằng 1.

Vì vậy, không thể đánh giá phép nhân chỉ bằng tổng số phần tử khác 0 của đầu vào. Nếu đề yêu cầu xuất ma trận đặc, riêng đầu ra đã có chi phí \(\Omega(nm)\).

### Khi nào không nên dùng lưu thưa?

- Các phép bình phương nhanh làm mật độ khác 0 tăng mạnh.
- Ma trận khá nhỏ và gần đặc.
- Chi phí quản lý chỉ số, bảng băm hoặc cấp phát lớn hơn số phép toán tiết kiệm được.

Không có một ngưỡng mật độ đúng cho mọi bài. Quyết định dựa trên kích thước, số phép nhân, kiểu số và phép đo trong môi trường tương tự hệ thống chấm.

## 7. Giảm kích thước bằng biểu diễn \(UV\)

Giả sử đề cho trực tiếp hoặc cho phép xây dựng:

\[
A=UV,\qquad U\in R^{n\times r},\quad V\in R^{r\times n},
\]

với \(r\ll n\). Đừng vội dựng \(A\) kích thước \(n\times n\).

Với \(t\ge1\):

\[
(UV)^t=U(VU)^{t-1}V.
\]

Chứng minh bằng tính kết hợp:

- \(t=1\): \(U I_r V=UV\).
- Nếu đúng tại \(t\), nhân thêm \(UV\) bên phải:
  \[
  U(VU)^{t-1}VUV=U(VU)^tV.
  \]

Ma trận \(VU\) chỉ có kích thước \(r\times r\). Đây là trường hợp có thể sử dụng tích đảo thứ tự, nhưng phải thông qua **đẳng thức đã chứng minh**, không phải coi \(UV=VU\).

### Chỉ cần \(A^t x\)

Tính theo thứ tự:

1. \(y=Vx\), chi phí \(O(nr)\).
2. \(T=VU\), chi phí \(O(nr^2)\).
3. \(z=T^{t-1}y\), dùng lũy thừa nhị phân trên kích thước \(r\).
4. Kết quả \(Uz\), chi phí \(O(nr)\).

Một chặn trên quen thuộc cho bước lũy thừa là \(O(r^3\log t+r^2\log t)\) khi \(t\ge2\). Với \(t=1\), bỏ bước dựng và lũy thừa \(T\), chỉ cần \(U(Vx)\). Với \(t=0\), trả về \(x\).

Nếu phải dựng đủ \(A^t\), vẫn phải trả chi phí tạo đầu ra lớn. Nhân \(U T^{t-1}\) rồi nhân với \(V\) có thể cần thêm \(O(nr^2+n^2r)\) phép tính và \(O(n^2)\) ô đầu ra.

Kỹ thuật này hữu ích khi dữ liệu đã có dạng phân tích với chiều trong nhỏ. Không mặc định việc tìm phân tích như vậy từ một ma trận bất kỳ là miễn phí hoặc luôn khả thi trong ràng buộc.

## 8. Nhân đặc hiệu quả: thứ tự vòng lặp và bộ nhớ

Khi không khai thác được cấu trúc, phép nhân ba vòng lặp vẫn là nền tảng đáng tin cậy.

### 8.1. Vì sao thứ tự i-k-j thường thuận lợi?

Với lưu trữ theo hàng, các phần tử \(B[k][0], B[k][1],\ldots\) nằm liên tiếp.

Vòng lặp:

~~~text
for i
    for k
        a = A[i][k]
        for j
            C[i][j] += a * B[k][j]
~~~

có các ưu điểm:

- Dùng lại một giá trị \(A[i][k]\) cho cả hàng.
- Duyệt liên tiếp hàng của \(B\).
- Duyệt liên tiếp hàng của \(C\).
- Có thể bỏ cả vòng \(j\) nếu \(A[i][k]=0\).

Độ phức tạp xấu nhất vẫn là \(O(npm)\). Câu lệnh bỏ qua số 0 chỉ giúp khi số phép tính tránh được đủ lớn so với chi phí kiểm tra.

Vòng \(i-j-k\) có thể thuận lợi nếu chuyển vị \(B\) trước, để tích vô hướng đọc hai hàng liên tiếp. Tuy nhiên, phải trả thêm thời gian chuyển vị, bộ nhớ tạm, và chọn cách tích lũy không tràn số. Không có một thứ tự luôn nhanh nhất cho mọi kích thước.

### 8.2. Chia khối bộ nhớ

Chia ma trận thành các khối nhỏ rồi nhân theo khối giúp dùng lại dữ liệu trong bộ nhớ đệm. Kỹ thuật này:

- Không đổi độ phức tạp tiệm cận.
- Có thể cải thiện tốc độ cho ma trận lớn.
- Cần xử lý khối cuối không đủ kích thước.
- Cần đo thử; kích thước khối phù hợp phụ thuộc kiểu dữ liệu và máy.

Phân biệt **chia khối để truy cập bộ nhớ** với **ma trận khối chéo**: chia khối bộ nhớ không khẳng định các khối ngoài đường chéo bằng 0.

Trong bài thi, nên có bản nhân đúng và dễ kiểm tra trước. Chỉ tối ưu vòng lặp sâu hơn khi mô hình độ phức tạp đã phù hợp nhưng thời gian chạy còn sát giới hạn.

## 9. Cài đặt C++17: ma trận chữ nhật, modulo an toàn

Đoạn mã sau nhân ma trận đặc, lưu bằng mảng phẳng theo hàng. Quy ước:

- Kích thước đều dương.
- \(1\le MOD\le 10^9+7\).
- Mọi ô đầu vào đã được chuẩn hóa về \([0,MOD)\).
- Không cập nhật kết quả đè lên một đầu vào.
- Tổng số ô cấp phát phải vừa bộ nhớ của đề.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

struct Matrix {
    int rows, cols;
    vector<int> data;

    Matrix(int r, int c)
        : rows(r), cols(c), data(size_t(r) * size_t(c), 0) {}

    int& at(int i, int j) {
        return data[size_t(i) * cols + j];
    }

    int at(int i, int j) const {
        return data[size_t(i) * cols + j];
    }
};

int normalize(long long x, int mod) {
    x %= mod;
    if (x < 0) x += mod;
    return int(x);
}

Matrix multiply(const Matrix& A, const Matrix& B, int mod) {
    assert(A.cols == B.rows);
    assert(1 <= mod && mod <= 1000000007);

    Matrix C(A.rows, B.cols);

    for (int i = 0; i < A.rows; ++i) {
        int* cRow = C.data.data() + size_t(i) * C.cols;

        for (int k = 0; k < A.cols; ++k) {
            int a = A.at(i, k);
            if (a == 0) continue;

            const int* bRow =
                B.data.data() + size_t(k) * B.cols;

            for (int j = 0; j < B.cols; ++j) {
                long long value =
                    cRow[j] + 1LL * a * bRow[j];
                cRow[j] = int(value % mod);
            }
        }
    }

    return C;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, p, m, mod;
    cin >> n >> p >> m >> mod;

    // De bai phai bao dam kich thuoc duong va bo nho phu hop.
    assert(n > 0 && p > 0 && m > 0);
    assert(1 <= mod && mod <= 1000000007);

    Matrix A(n, p), B(p, m);

    for (int i = 0; i < n; ++i) {
        for (int k = 0; k < p; ++k) {
            long long x;
            cin >> x;
            A.at(i, k) = normalize(x, mod);
        }
    }

    for (int k = 0; k < p; ++k) {
        for (int j = 0; j < m; ++j) {
            long long x;
            cin >> x;
            B.at(k, j) = normalize(x, mod);
        }
    }

    Matrix C = multiply(A, B, mod);

    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < m; ++j) {
            if (j) cout << ' ';
            cout << C.at(i, j);
        }
        cout << '\n';
    }
}
~~~

### Vì sao phép tính trung gian không tràn long long?

Tại mỗi lần cập nhật:

\[
0\le a,b,c<MOD,
\]

nên:

\[
c+ab\le (MOD-1)+(MOD-1)^2=MOD(MOD-1).
\]

Với \(MOD\le10^9+7\), giá trị này nhỏ hơn giới hạn số nguyên có dấu 64 bit. Phép nhân có `1LL` để thực hiện ở 64 bit trước khi cộng.

Không được sửa thành “cộng tất cả tích rồi mới lấy dư” mà giữ nguyên kiểu số: tổng của nhiều tích có thể tràn dù từng tích riêng lẻ vẫn an toàn.

Nếu modulo lớn hơn quy ước của đoạn mã, cần chọn phép nhân modulo và kiểu trung gian phù hợp với trình biên dịch, hoặc một thuật toán nhân modulo chống tràn. Đoạn mã trên không tuyên bố hỗ trợ mọi modulo 64 bit.

### Ví dụ đầu vào và đầu ra

Đầu vào:

~~~text
2 3 2 1000
1 2 3
4 5 6
7 8
9 10
11 12
~~~

Đầu ra:

~~~text
58 64
139 154
~~~

Chẳng hạn:

\[
C_{0,0}=1\cdot7+2\cdot9+3\cdot11=58.
\]

### Bộ nhớ của cài đặt

Với ô kiểu `int`, phần dữ liệu của ba ma trận cần xấp xỉ:

\[
4(np+pm+nm)\text{ byte}.
\]

Còn có chi phí nhỏ của đối tượng, bộ cấp phát và phần còn lại của chương trình. Nếu gọi nhân nhiều lần, lưu ý thời điểm ma trận tạm được tạo và giải phóng. Không chỉ cộng kích thước của những biến còn nhìn thấy ở cuối thuật toán.

## 10. Chọn phép cộng và phép nhân đúng bài toán

Một số bài dùng “nhân ma trận” nhưng không dùng cộng và nhân số học thông thường.

### Ma trận Boolean

\[
C_{ij}=\bigvee_k(A_{ik}\land B_{kj}).
\]

Nó biểu diễn sự tồn tại đường đi hoặc quan hệ. Có thể dùng bitset để gộp nhiều phép logic, nhưng không được thay trực tiếp phép nhân modulo bằng phép AND/OR nếu đề yêu cầu đếm số cách.

### Ma trận min-plus

\[
C_{ij}=\min_k(A_{ik}+B_{kj}).
\]

Nó thường xuất hiện khi tối ưu chi phí qua một số bước. Giá trị “không có kết nối” là \(INF\), không phải 0.

- Bỏ qua đóng góp nếu một vế là \(INF\).
- Chọn \(INF\) và kiểu số theo chặn trên của chi phí hữu hạn.
- Không cộng hai giá trị tùy ý rồi mới kiểm tra tràn.

Các kỹ thuật về kích thước và tính kết hợp vẫn có thể áp dụng khi phép toán tương ứng thỏa các tính chất cần thiết. Nhưng “phần tử không” dùng để bỏ qua phải là phần tử triệt tiêu đúng của hệ phép toán: 0 trong số học thông thường, false trong Boolean, \(INF\) trong min-plus.

Cài đặt ở mục 9 chỉ dành cho số học modulo, không phải khuôn có thể dùng nguyên xi cho cả ba loại.

## 11. Quy trình đưa tối ưu vào lời giải thi đấu

### Bước 1: Mô hình hóa phép biến đổi

Viết rõ vector hàng hay vector cột, chiều tác động và ý nghĩa từng chỉ số. Nếu dùng vector cột với \(x' = Ax\), thực hiện \(B\) rồi \(A\) cho kết quả \(ABx\), không phải \(BAx\).

### Bước 2: Đọc đầu ra cần tính

Cần cả ma trận, một vector, một ô, hay chỉ một tổng? Dùng tính kết hợp để tránh tạo đối tượng lớn nếu có thể.

Ví dụ tổng toàn bộ các ô của \(AB\) có thể viết:

\[
\mathbf{1}_n^T A B\mathbf{1}_m,
\]

trong đó \(\mathbf{1}_d\) là vector \(d\) số 1. Có thể tính các vector trung gian thay vì dựng đủ \(AB\).

### Bước 3: Liệt kê cấu trúc và kiểm tra sự bảo toàn

Chỉ ra cấu trúc nào do đề bảo đảm, cấu trúc nào tình cờ xuất hiện ở mẫu. Nếu có lũy thừa, hỏi cấu trúc còn đúng sau bình phương hay không.

### Bước 4: Chọn thứ tự và biểu diễn

So sánh:

- Nhân theo cách đặt ngoặc nào?
- Mảng đặc, danh sách phần tử khác 0 hay chỉ lưu đường chéo?
- Có cần ma trận tạm kích thước lớn không?
- Có biểu diễn chiều thấp như \(UV\) không?

### Bước 5: Chứng minh và ước lượng

Giải thích vì sao chỉ số bị bỏ qua chắc chắn không đóng góp. Tính chi phí theo kích thước và số lần nhân. Không dùng “chắc chạy được” thay cho phân tích.

### Bước 6: Cài đặt, đối chiếu và đọc kết quả chấm

Có thể giữ một bản nhân ba vòng lặp đơn giản cho kích thước nhỏ làm chuẩn đối chiếu bản tối ưu. Sau đó mới đánh giá tốc độ trên dữ liệu lớn sát ràng buộc.

## 12. Tự tạo ca kiểm thử có chủ đích

| Nhóm kiểm thử | Dữ liệu gợi ý | Lỗi dễ phát hiện |
|---|---|---|
| Không vuông | \(2\times3\) nhân \(3\times4\) | Dùng nhầm một biến kích thước cho mọi vòng |
| Chiều bằng 1 | \(n\times1\) nhân \(1\times m\) | Nhầm tích vô hướng với tích ngoài |
| Không và đơn vị | Nhân với ma trận 0 hoặc \(I\) | Kết quả không được khởi tạo, lệch chỉ số |
| Hoán vị | Đổi chỗ hai hàng rõ ràng | Nhầm trái/phải, nhầm ánh xạ |
| Modulo biên | Giá trị \(MOD-1\), \(-1\), \(MOD=1\) | Tràn kiểu nhỏ, chuẩn hóa âm, sai giá trị đơn vị |
| Thưa thành đặc | Cột toàn 1 nhân hàng toàn 1 | Giả định đầu ra vẫn thưa |
| Dải mở rộng | Ma trận ba đường chéo nhân với chính nó | Chỉ tính dải ban đầu |
| Tam giác | Đầu vào tam giác trên với số khác 0 dễ kiểm tra | Bỏ sai miền \(k\), ghi vào nửa dưới |
| Lũy thừa | Số mũ 0, 1, 2 và số mũ có nhiều bit 1 | Sai khởi tạo hoặc thiếu cập nhật |
| Gần trần bộ nhớ | Ma trận có đầu ra lớn nhất | Chỉ tính bộ nhớ đầu vào |

Với dữ liệu ngẫu nhiên nhỏ, đối chiếu từng ô giữa bản chuẩn và bản tối ưu. Đối với số thực, so với ngưỡng sai số phù hợp thay vì đòi bằng tuyệt đối.

Một số tính chất hỗ trợ kiểm tra trong số học modulo:

- \(AI=A\), với đường chéo của \(I\) là \(1\bmod MOD\).
- \(A0=0\).
- \((AB)C=A(BC)\) khi kích thước tương thích.
- \((AB)^T=B^TA^T\).

Các tính chất này bổ sung chứ không thay thế đối chiếu với kết quả biết trước.

### Đọc phản hồi từ hệ thống chấm

- **Wrong Answer:** kiểm tra chiều nhân, thứ tự biến đổi, miền chỉ số bị bỏ và chuẩn hóa modulo trước.
- **Time Limit Exceeded:** kiểm tra số lần nhân, kích thước trung gian và hiện tượng thưa thành đặc; đừng chỉ thay kiểu vòng lặp.
- **Memory Limit Exceeded:** kiểm tra ma trận kết quả, bản sao, ma trận chuyển vị và các lũy thừa đang giữ.
- **Runtime Error:** kiểm tra kích thước không tương thích, chỉ số vượt giới hạn, cấp phát quá lớn và phép tính chỉ số.

Thông báo chấm cho biết triệu chứng, không tự chỉ ra nguyên nhân. Dùng ca kiểm thử tập trung để xác nhận giả thuyết trước khi sửa.

## 13. Bài tập tự luyện

### Bài 1: Chọn ngoặc

Cho \(A:40\times5\), \(B:5\times100\), \(C:100\times2\).

1. Tính chi phí của hai cách đặt ngoặc.
2. Nêu kích thước ma trận trung gian.
3. Chọn cách ít phép nhân hơn.

### Bài 2: Chỉ cần một vector

Cho \(A:500\times20\), \(B:20\times500\), \(x:500\times1\).

So sánh số phép nhân vô hướng giữa \((AB)x\) và \(A(Bx)\). Cách nào tránh tạo ma trận \(500\times500\)?

### Bài 3: Dải sau bình phương

Ma trận vuông có nửa độ rộng dải là 2. Sau một lần bình phương, nửa độ rộng dải có thể lớn nhất bao nhiêu, nếu kích thước đủ lớn? Sau lần bình phương tiếp theo thì sao?

### Bài 4: Phân tích chiều thấp

Cho \(U:1000\times4\), \(V:4\times1000\), \(A=UV\). Đề cần \(A^{1000000}x\).

Nêu các kích thước trung gian trong phương pháp không dựng \(A\), và giải thích vì sao nó có lợi.

### Tự đối chiếu

1. \((AB)C\): \(40\cdot5\cdot100+40\cdot100\cdot2=28000\), ma trận tạm \(40\times100\). \(A(BC)\): \(5\cdot100\cdot2+40\cdot5\cdot2=1400\), ma trận tạm \(5\times2\). Chọn \(A(BC)\).
2. \((AB)x\): \(500\cdot20\cdot500+500\cdot500=5250000\). \(A(Bx)\): \(20\cdot500+500\cdot20=20000\), chỉ cần vector tạm dài 20 và vector kết quả dài 500.
3. Các chặn trên lần lượt là 4 và 8, đồng thời không vượt quá \(n-1\). Đây là chặn trên, không bảo đảm mọi vị trí trong dải đều khác 0.
4. \(Vx\) dài 4, \(VU\) là \(4\times4\), lũy thừa và vector trung gian đều ở chiều 4, cuối cùng \(U\) đưa kết quả về vector dài 1000. Không cấp phát ma trận \(1000\times1000\).

## 14. Ghi nhớ

Tối ưu phép nhân ma trận nên đi theo thứ tự:

1. **Giảm thứ cần tính:** ô, hàng, cột hoặc vector thay cho cả ma trận.
2. **Giảm kích thước trung gian:** đổi ngoặc hợp lệ, khai thác biểu diễn chiều thấp.
3. **Giảm miền phải duyệt:** cấu trúc chéo, hoán vị, tam giác, dải, khối hoặc phần tử khác 0.
4. **Giảm chi phí triển khai:** bố trí bộ nhớ, thứ tự vòng lặp, chia khối và quản lý vùng nhớ tạm.
5. **Giữ tính đúng:** chiều nhân, tính bảo toàn cấu trúc, kiểu số và ca biên.

Một tối ưu tốt phải có hai phần: chứng minh rằng kết quả không đổi và chỉ ra cụ thể tài nguyên nào đã giảm.
