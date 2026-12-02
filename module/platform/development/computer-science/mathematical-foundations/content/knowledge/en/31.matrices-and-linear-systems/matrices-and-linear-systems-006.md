# Biến đổi sơ cấp, dạng bậc thang và khử Gauss

Giải một hệ tuyến tính bằng cách thế từng biến có thể nhanh với hai phương trình, nhưng dễ mất kiểm soát khi số biến lớn. Khử Gauss tổ chức phép biến đổi thành một quy trình: dùng những phép biến đổi hàng có thể đảo ngược để tạo các vị trí dẫn đầu, rồi giải hệ từ dưới lên.

Nền tảng của quy trình không chỉ là các thao tác số học. Mỗi bước phải giữ nguyên tập nghiệm; dạng bậc thang phải cho biết rõ biến nào được xác định bởi phương trình và biến nào còn tự do. Bài học xây dựng cả thuật toán lẫn những lập luận bảo đảm tính đúng đắn đó.

## 1. Hệ tuyến tính và ma trận bổ sung

Một hệ m phương trình, n ẩn có dạng:

\[
a_{i1}x_1+\cdots+a_{in}x_n=b_i,
\qquad i=1,\ldots,m.
\]

Viết gọn:

\[
Ax=b,
\]

với A kích thước \(m\times n\). Ma trận bổ sung là:

\[
[A\mid b].
\]

Cột cuối chứa vế phải, không phải một ẩn bổ sung. Mỗi hàng là toàn bộ hệ số và vế phải của một phương trình.

Hai hệ **tương đương** nếu chúng có đúng cùng tập nghiệm. Khử Gauss cần duy trì sự tương đương, không chỉ giữ số phương trình hoặc tạo những phương trình đúng với một vài nghiệm đã biết.

Trong bài, các phép tính chủ yếu trên số thực với số học chính xác. Cùng phương pháp đại số cũng dùng được trên một trường khác nếu thực hiện phép cộng, nhân và chia theo đúng trường đó.

## 2. Ba phép biến đổi hàng sơ cấp

Có ba loại phép biến đổi hàng được dùng.

| Loại | Ký hiệu | Điều kiện |
|---|---|---|
| Đổi chỗ hai hàng | \(R_i\leftrightarrow R_j\) | Hai vị trí hàng |
| Nhân một hàng với vô hướng | \(R_i\leftarrow cR_i\) | \(c\ne0\) |
| Cộng bội một hàng khác vào một hàng | \(R_i\leftarrow R_i+cR_j\) | \(i\ne j\) |

Phép biến đổi áp dụng cho **toàn bộ hàng**, gồm cả vế phải. Nếu chỉ biến đổi hệ số mà giữ nguyên b, ta thường tạo ra một hệ khác.

### 2.1. Vì sao chúng bảo toàn nghiệm?

Đổi thứ tự phương trình không thay đổi những điều kiện phải được thỏa.

Nhân một phương trình với c khác 0 giữ đúng các nghiệm vì có thể chia lại cho c. Nhân với 0 không được phép: nó có thể xóa mất một điều kiện của hệ.

Với phép \(R_i\leftarrow R_i+cR_j\), mọi nghiệm cũ thỏa cả phương trình i và j nên cũng thỏa tổng mới. Ngược lại, từ phương trình mới và phương trình j còn giữ nguyên, trừ c lần phương trình j để khôi phục phương trình i cũ.

Mỗi bước vì vậy có phép đảo:

\[
R_i\leftrightarrow R_j,
\qquad R_i\leftarrow\frac1cR_i,
\qquad R_i\leftarrow R_i-cR_j.
\]

Tính đảo được bảo đảm tập nghiệm giữ nguyên theo cả hai chiều.

### 2.2. Không phải mọi phép gộp phương trình đều hợp lệ

Thay hai phương trình bằng một tổng duy nhất có thể làm mất thông tin. Tương tự, trong phép cộng hàng, hàng nguồn j phải được giữ để có thể đảo bước.

Điều kiện \(i\ne j\) cũng có ý nghĩa: công thức \(R_i\leftarrow R_i-R_i\) sẽ xóa hàng, không phải một phép biến đổi hàng sơ cấp khả nghịch.

Khả năng viết một phương trình mới từ các phương trình cũ chưa đủ; cần giữ được toàn bộ thông tin của hệ thông qua các bước đảo ngược.

## 3. Dạng bậc thang và phần tử trụ

Một ma trận ở **dạng bậc thang hàng**, thường viết REF, nếu:

1. Các hàng bằng 0, nếu có, nằm dưới mọi hàng khác 0.
2. Phần tử khác 0 đầu tiên của mỗi hàng khác 0 nằm bên phải phần tử dẫn đầu của hàng phía trên.
3. Mọi phần tử bên dưới một phần tử dẫn đầu đều bằng 0.

Phần tử dẫn đầu còn gọi là **phần tử trụ**, hay pivot. Cột chứa nó là cột trụ.

Ví dụ:

\[
\begin{pmatrix}
2&1&-3&4\\
0&0&5&1\\
0&0&0&0
\end{pmatrix}
\]

là dạng bậc thang. Trụ đầu ở cột 1, trụ sau ở cột 3. Không bắt buộc trụ phải bằng 1, cũng không bắt buộc mỗi cột đều có trụ.

Dạng bậc thang có thể khác nhau tùy cách chọn hàng và cách nhân hàng. Điều quan trọng của khử Gauss là đạt cấu trúc bậc thang tương đương, không phải một bảng hệ số duy nhất.

### 3.1. Dạng bậc thang rút gọn

Một ma trận ở **dạng bậc thang hàng rút gọn**, thường viết RREF, nếu ngoài các điều kiện trên còn có:

- Mọi phần tử trụ bằng 1.
- Trong mỗi cột trụ, mọi phần tử khác trụ đều bằng 0, kể cả phía trên.

Ví dụ:

\[
\begin{pmatrix}
1&2&0&-1\\
0&0&1&3\\
0&0&0&0
\end{pmatrix}
\]

là dạng rút gọn. Các cột không trụ vẫn có thể chứa nhiều số khác 0.

Trong số học chính xác trên một trường, mỗi ma trận có một RREF duy nhất. Khử Gauss thường dừng ở REF rồi thế ngược; khử Gauss–Jordan tiếp tục khử cả phía trên để đạt RREF.

## 4. Ý tưởng khử Gauss

Quy trình khử tiến đi từ trái sang phải:

1. Trong những hàng chưa xử lý, tìm một phần tử khác 0 ở cột đang xét.
2. Nếu không có, bỏ qua cột này và xét cột sau.
3. Nếu có, đổi hàng để đưa phần tử đó lên vị trí hàng trụ tiếp theo.
4. Dùng hàng trụ để khử các phần tử bên dưới trong cùng cột.
5. Chuyển xuống một hàng và sang các cột tiếp theo.

Nếu trụ là \(a_{rc}\), để khử \(a_{ic}\) dưới nó, dùng:

\[
\boxed{R_i\leftarrow R_i-\frac{a_{ic}}{a_{rc}}R_r.}
\]

Hệ số ở cột c trở thành:

\[
a_{ic}-\frac{a_{ic}}{a_{rc}}a_{rc}=0.
\]

Chỉ chia khi trụ khác 0. Không cần chuẩn hóa trụ thành 1 trong khử tiến nếu mục tiêu là REF; có thể giữ phép chia cho bước thế ngược.

Các cột đã xử lý vẫn giữ các số 0 cần thiết vì những hàng tham gia ở phần dưới đều có 0 trong các cột trụ trước. Đây là cấu trúc bất biến làm cho bậc thang được tạo dần mà không phá các trụ đã hoàn tất.

## 5. Ví dụ có nghiệm duy nhất

Xét hệ:

\[
\begin{cases}
x+y+z=6,\\
2x+3y+z=11,\\
x+2y+3z=14.
\end{cases}
\]

Ma trận bổ sung:

\[
\left[\begin{array}{ccc|c}
1&1&1&6\\
2&3&1&11\\
1&2&3&14
\end{array}\right].
\]

Dùng hàng 1 làm trụ:

\[
R_2\leftarrow R_2-2R_1,
\qquad R_3\leftarrow R_3-R_1.
\]

Ta được:

\[
\left[\begin{array}{ccc|c}
1&1&1&6\\
0&1&-1&-1\\
0&1&2&8
\end{array}\right].
\]

Tiếp tục:

\[
R_3\leftarrow R_3-R_2,
\]

cho dạng bậc thang:

\[
\left[\begin{array}{ccc|c}
1&1&1&6\\
0&1&-1&-1\\
0&0&3&9
\end{array}\right].
\]

### 5.1. Thế ngược

Đọc từ hàng cuối:

\[
3z=9\Longrightarrow z=3.
\]

Hàng 2 cho:

\[
y-z=-1\Longrightarrow y=2.
\]

Hàng 1 cho:

\[
x+y+z=6\Longrightarrow x=1.
\]

Vậy nghiệm duy nhất là:

\[
\boxed{(x,y,z)=(1,2,3).}
\]

Thay vào hệ gốc:

\[
1+2+3=6,\quad2+6+3=11,\quad1+4+9=14,
\]

xác nhận cả ba phương trình.

### 5.2. Tiếp tục tới dạng rút gọn

Từ REF, thực hiện lần lượt:

\[
R_3\leftarrow\frac13R_3,
\qquad R_2\leftarrow R_2+R_3,
\]

\[
R_1\leftarrow R_1-R_3,
\qquad R_1\leftarrow R_1-R_2.
\]

Kết quả:

\[
\left[\begin{array}{ccc|c}
1&0&0&1\\
0&1&0&2\\
0&0&1&3
\end{array}\right].
\]

RREF cho nghiệm trực tiếp, còn REF đã đủ để giải bằng thế ngược. Hai cách chỉ khác điểm dừng của quy trình biến đổi, không khác tập nghiệm.

## 6. Khi phải đổi hàng hoặc bỏ qua cột

### 6.1. Trụ dự kiến bằng 0 không có nghĩa hệ suy biến

Xét:

\[
\left[\begin{array}{cc|c}
0&1&2\\
1&1&3
\end{array}\right].
\]

Phần tử góc trên trái bằng 0, nhưng đổi hai hàng cho:

\[
\left[\begin{array}{cc|c}
1&1&3\\
0&1&2
\end{array}\right].
\]

Hệ có nghiệm duy nhất x bằng 1, y bằng 2. Chỉ nhìn đường chéo ban đầu rồi kết luận không giải được là sai.

### 6.2. Không có trụ ở một cột

Nếu mọi phần tử của cột hiện tại trong những hàng còn lại đều bằng 0, không thể tạo trụ tại đó bằng đổi hàng. Ta giữ nguyên hàng trụ tiếp theo và chuyển sang cột sau.

Cột không trụ thường tương ứng một biến tự do khi hệ nhất quán. Nó không có nghĩa phép khử thất bại. Ma trận chữ nhật hoặc có các cột phụ thuộc cần được xử lý tự nhiên theo cách này.

Khử hàng thông thường không đổi thứ tự ẩn. Nếu có dùng phép đổi cột trong một phương pháp khác, phải theo dõi cách hoán vị các biến; không được xem đó là đổi hàng rồi đọc nghiệm theo thứ tự cũ.

## 7. Biến trụ, biến tự do và hệ có nhiều nghiệm

Xét ma trận bổ sung:

\[
\left[\begin{array}{rrrr|r}
1&2&-1&1&3\\
2&4&-2&2&6\\
0&1&1&-1&1
\end{array}\right].
\]

Lấy \(R_2\leftarrow R_2-2R_1\), rồi đổi hàng 2 và 3:

\[
\left[\begin{array}{rrrr|r}
1&2&-1&1&3\\
0&1&1&-1&1\\
0&0&0&0&0
\end{array}\right].
\]

Khử thêm phía trên trụ hàng 2:

\[
R_1\leftarrow R_1-2R_2,
\]

cho:

\[
\left[\begin{array}{rrrr|r}
1&0&-3&3&1\\
0&1&1&-1&1\\
0&0&0&0&0
\end{array}\right].
\]

Các biến trụ là \(x_1,x_2\); các biến tự do là \(x_3,x_4\). Đặt:

\[
x_3=s,\qquad x_4=t.
\]

Hệ cho:

\[
x_1=1+3s-3t,
\qquad x_2=1-s+t.
\]

Nghiệm tổng quát là:

\[
\boxed{
x=(1,1,0,0)+s(3,-1,1,0)+t(-3,1,0,1),
\quad s,t\in\mathbb R.
}
\]

Hàng 0 cuối cùng biểu diễn đẳng thức \(0=0\), không thêm điều kiện. Nó không có nghĩa một ẩn nào đó bắt buộc bằng 0.

Hai tham số tự do tương ứng số chiều 2 của hạt nhân ma trận hệ số. Trên trường thực, có vô hạn nghiệm. Trên một trường hữu hạn, số nghiệm có thể hữu hạn dù vẫn có các tọa độ tự do theo trường đó.

## 8. Nhận diện hệ vô nghiệm

Nếu một hàng sau khử có dạng:

\[
[\,0\quad0\quad\cdots\quad0\mid c\,],
\qquad c\ne0,
\]

nó biểu diễn phương trình \(0=c\), không thể thỏa. Vì các phép biến đổi bảo toàn nghiệm, hệ ban đầu vô nghiệm.

Trong ví dụ nhiều nghiệm ở trên, nếu thay vế phải hàng 2 ban đầu từ 6 thành 7, bước:

\[
R_2\leftarrow R_2-2R_1
\]

tạo:

\[
[\,0\quad0\quad0\quad0\mid1\,].
\]

Không cần tiếp tục tìm giá trị các ẩn: mâu thuẫn đã được xác định.

Phải phân biệt hàng không trên **phần hệ số** với hàng không trên toàn ma trận bổ sung. Hàng hệ số 0 và vế phải 0 là dư thừa; hàng hệ số 0 và vế phải khác 0 là mâu thuẫn.

### 8.1. Phân loại nghiệm theo hạng

Gọi r là hạng của ma trận hệ số A, n là số ẩn. Sau khử:

| Tình trạng | Kết luận trên trường thực |
|---|---|
| Có hàng mâu thuẫn | Vô nghiệm |
| Không mâu thuẫn, \(r=n\) | Nghiệm duy nhất |
| Không mâu thuẫn, \(r<n\) | Vô hạn nghiệm, có \(n-r\) tham số tự do |

Tương đương, hệ nhất quán khi:

\[
\operatorname{rank}[A\mid b]=\operatorname{rank}A.
\]

Số trụ dùng để đếm biến được xác định nằm trong n cột hệ số. Một trụ ở cột bổ sung của RREF cho thấy mâu thuẫn, không phải thêm một biến để giải.

## 9. Mã giả khử tiến cho ma trận chữ nhật

Gọi M là ma trận bổ sung có m hàng, n cột hệ số và một cột vế phải. Mã giả dùng chỉ số bắt đầu từ 0:

```text
row = 0
pivots = danh sách rỗng

với col từ 0 đến n - 1:
    tìm p từ row đến m - 1 sao cho M[p][col] khác 0

    nếu không có p:
        tiếp tục với cột sau

    đổi toàn bộ hàng p và row

    với i từ row + 1 đến m - 1:
        factor = M[i][col] / M[row][col]
        M[i][col] = 0

        với j từ col + 1 đến n:
            M[i][j] -= factor * M[row][j]

    thêm (row, col) vào pivots
    row += 1

    nếu row = m:
        dừng vòng lặp cột
```

Chỉ số j chạy tới n để cập nhật cả cột vế phải. Các cột bên trái đã được xử lý có giá trị 0 trong những hàng dưới và không cần tính lại trong số học chính xác.

Sau khử, kiểm tra mọi hàng có phần hệ số bằng 0 để tìm mâu thuẫn. Nếu nhất quán, giữ các cột không trụ làm biến tự do.

### 9.1. Thế ngược theo danh sách trụ

Sau khi gán các biến tự do, duyệt pivots từ cuối lên đầu. Với trụ ở hàng r, cột c:

\[
\boxed{
x_c=\frac{M_{r,n}-\sum_{j=c+1}^{n-1}M_{r,j}x_j}{M_{r,c}}.
}
\]

Những biến xuất hiện bên phải đã có giá trị hoặc đã được biểu diễn theo tham số. Vì trụ khác 0, phép chia hợp lệ.

Để tạo toàn bộ nghiệm, các giá trị được giữ dưới dạng biểu thức tuyến tính theo các biến tự do, như ví dụ s, t. Đặt mọi biến tự do bằng 0 chỉ tạo **một nghiệm riêng**, không mô tả toàn bộ tập nghiệm khi có biến tự do.

## 10. Tính đúng đắn và sự kết thúc của thuật toán

Có hai bất biến chính.

### 10.1. Tập nghiệm không đổi

Sau mỗi bước, ma trận bổ sung hiện tại thu được từ ban đầu bằng một dãy phép biến đổi hàng sơ cấp. Mỗi bước khả nghịch, nên toàn dãy khả nghịch. Vì vậy hệ hiện tại tương đương hệ ban đầu.

Có thể viết:

\[
[M\mid d]=E[A\mid b]
\]

với E là tích các ma trận sơ cấp khả nghịch. Khi đó \(Ax=b\) tương đương \(EAx=Eb\).

### 10.2. Phần bậc thang đã tạo không bị phá

Sau mỗi trụ:

- Những trụ mới nằm ở hàng thấp hơn và cột xa hơn bên phải.
- Mọi phần tử bên dưới các trụ đã xử lý bằng 0.
- Các hàng còn lại có 0 tại các cột trụ trước, nên cộng bội giữa chúng để xử lý trụ mới không làm xuất hiện lại những phần tử đã khử.

Khi vòng lặp kết thúc, cấu trúc hệ số có dạng bậc thang cần thiết. Số cột hữu hạn; mỗi trụ tăng chỉ số hàng, nên có nhiều nhất \(\min(m,n)\) trụ. Thuật toán kết thúc sau hữu hạn bước.

Nếu không có mâu thuẫn, thế ngược tạo mọi cách gán thỏa từng phương trình bậc thang. Sự tương đương ở bất biến thứ nhất chuyển kết quả về hệ gốc.

Đây là cách nối cấu trúc vòng lặp với chứng minh: phép biến đổi giữ nghiệm, còn thứ tự trụ bảo đảm cuối cùng nghiệm có thể được đọc ra theo một trình tự có cơ sở.

## 11. Độ phức tạp của khử Gauss cổ điển

Với ma trận vuông n hàng, n ẩn, khử tiến dùng số thao tác số học bậc:

\[
\boxed{O(n^3).}
\]

Ở một trụ còn khoảng k hàng và k cột cần cập nhật, chi phí bậc \(k^2\). Cộng qua các trụ cho tổng bậc \(\sum_{k=1}^{n}k^2=O(n^3)\).

Thế ngược tốn \(O(n^2)\), nên không thay đổi bậc tổng thể. Lưu ma trận bổ sung dày đặc cần \(O(n^2)\) vị trí số.

Với ma trận m hàng, n cột hệ số, một cận thao tác số học quen thuộc của phương pháp dày đặc là:

\[
O(mn\min(m,n)).
\]

Các cận này xem mỗi phép toán trên trường có chi phí đơn vị. Nếu tính phân số chính xác, tử số và mẫu số có thể lớn lên, nên độ phức tạp theo bit cần phân tích thêm. Nếu ma trận thưa, các phép khử có thể tạo phần tử khác 0 mới; cấu trúc lưu trữ và thứ tự xử lý ảnh hưởng chi phí thực tế.

Vì vậy, cận bậc ba mô tả một thuật toán và mô hình tính toán cụ thể, không có nghĩa mọi cách giải hoặc mọi cấu trúc ma trận đều tốn đúng cùng số thao tác.

## 12. Chọn trụ và tính toán số gần đúng

Trong số học chính xác, có thể chọn bất kỳ trụ khác 0 hợp lệ. Với số dấu phẩy động, chia cho một phần tử rất nhỏ có thể làm hệ số khử lớn và khuếch đại sai số làm tròn.

Một chiến lược quen thuộc cho ma trận thực là **chọn trụ từng phần**: trong cột hiện tại, chọn hàng có trị tuyệt đối lớn nhất trong các hàng còn lại rồi đổi lên vị trí trụ. Mục tiêu là cải thiện hành vi số của phép khử.

Điều này khác kiểm tra hạng đại số:

- Trụ đúng bằng 0 trong số học chính xác có ý nghĩa rõ.
- Một số rất nhỏ nhưng khác 0 chưa tự chứng minh phụ thuộc tuyến tính chính xác.
- Quyết định xem nó như 0 trong tính toán gần đúng cần một dung sai và thang đo phù hợp.

Chọn trụ không tự sửa mọi vấn đề của một hệ nhạy. Chẳng hạn, nếu hai phương trình gần phụ thuộc, một nhiễu rất nhỏ của dữ liệu có thể làm nghiệm thay đổi lớn ngay cả khi thuật toán được thực hiện ổn định.

Sau khi tính nghiệm gần đúng \(\widehat x\), có thể xét phần dư:

\[
r=b-A\widehat x.
\]

Phần dư nhỏ cho biết \(\widehat x\) gần thỏa các phương trình theo thước đo đã dùng. Trong một hệ nhạy, nó chưa tự bảo đảm \(\widehat x\) gần nghiệm chính xác theo cùng một tỉ lệ. Sai số thuật toán và độ nhạy của bài toán là hai vấn đề cần phân biệt.

## 13. Điều gì được giữ và điều gì có thể đổi khi biến đổi hàng?

Với A được nhân bên trái bởi E khả nghịch:

\[
\ker(EA)=\ker A,
\qquad\operatorname{rank}(EA)=\operatorname{rank}A.
\]

Các quan hệ tuyến tính giữa cột được bảo toàn, nên các chỉ số cột trụ giúp chọn cột độc lập của ma trận ban đầu.

Nhưng không gian cột có thể đổi theo:

\[
\operatorname{im}(EA)=E(\operatorname{im}A).
\]

Vì vậy, để tìm cơ sở ảnh của A, lấy các cột **gốc** ở vị trí trụ, không lấy các cột đã thay giá trị sau khử rồi coi đó là cùng không gian cột.

Với hệ có nhiều vế phải:

\[
AX=B,
\]

có thể biến đổi đồng thời ma trận \([A\mid B]\). Các phép khử ở phần A được dùng lại cho mọi cột vế phải. Trong những cách hiện thực thích hợp, có thể lưu các phép biến đổi hoặc một phân tích ma trận để giải nhiều vế phải mà không lặp lại toàn bộ phần khử từ đầu.

Khử Gauss là phương pháp giải hệ và tìm cấu trúc hạng. Không cần tính một ma trận nghịch đảo tường minh chỉ để dùng được phép thế ngược trên một hệ đã được khử.

## 14. Quy trình giải và báo kết quả

1. **Viết đúng ma trận bổ sung:** thứ tự cột gắn với thứ tự ẩn.
2. **Ghi các phép biến đổi hàng rõ ràng:** mỗi phép có hàng đích, hàng nguồn và hệ số.
3. **Tạo REF:** không chia cho trụ 0, đổi hàng hoặc bỏ qua cột khi cần.
4. **Kiểm tra mâu thuẫn trước:** phân biệt \(0=0\) với \(0=c\ne0\).
5. **Xác định biến trụ và biến tự do.**
6. **Thế ngược hoặc tiếp tục Gauss–Jordan.**
7. **Viết toàn bộ nghiệm:** nghiệm duy nhất hoặc biểu thức theo tham số.
8. **Kiểm tra trên hệ ban đầu:** thay nghiệm, hoặc kiểm tra nghiệm riêng và các hướng thuần nhất.
9. **Nếu là tính toán gần đúng:** ghi rõ dung sai và đánh giá phần dư theo mô hình phù hợp.

Nếu đầu ra là vô nghiệm, có thể chỉ ra hàng mâu thuẫn. Nếu có nhiều nghiệm, số tham số phải phù hợp \(n-\operatorname{rank}A\) và các hướng tham số phải thật sự thuộc hạt nhân. Chỉ báo một cột số tìm được bằng cách đặt biến tự do bằng 0 có thể làm mất phần quan trọng của câu trả lời.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Biến đổi hệ số nhưng không đổi vế phải | Không còn hệ tương đương | Cập nhật toàn bộ hàng bổ sung |
| Nhân hàng với 0 | Xóa mất điều kiện | Chỉ nhân với vô hướng khác 0 |
| Thấy phần tử đường chéo 0 rồi kết luận vô nghiệm | Có thể đổi hàng hoặc dùng cột trụ khác | Tìm trụ trong phần chưa xử lý |
| Cho rằng pivot luôn phải bằng 1 trong REF | Nhầm với điều kiện RREF | Giữ trụ khác 0 là đủ cho khử tiến |
| Coi hàng 0 cho biết một biến bằng 0 | Hàng đó chỉ là đẳng thức dư thừa | Xác định biến theo cột trụ |
| Bỏ qua hàng \(0=c\ne0\) | Chấp nhận một hệ không nhất quán | Kiểm tra mâu thuẫn trước khi thế |
| Đặt biến tự do bằng 0 rồi gọi là mọi nghiệm | Chỉ tìm một nghiệm riêng | Giữ các tham số tự do |
| Tính hạng A bằng cả pivot ở cột b | Trộn hệ số với ma trận bổ sung | Đếm riêng các cột hệ số |
| Đổi cột mà không đổi thứ tự biến | Đọc sai nghiệm gốc | Theo dõi hoán vị biến nếu dùng |
| Coi số rất nhỏ luôn là 0 chính xác | Nhầm số học gần đúng với đại số | Dùng dung sai có căn cứ và nêu thang đo |

## 16. Bài tập tự kiểm tra

### Bài 1: Phép biến đổi có hợp lệ không?

Có được thay \(R_2\) bằng \(R_2-3R_1\) rồi giữ nguyên \(R_1\) không? Có được nhân \(R_2\) với 0 để làm hàng gọn hơn không?

**Lời giải:** Phép thứ nhất hợp lệ và đảo được bằng cộng lại \(3R_1\). Phép thứ hai không hợp lệ vì có thể xóa một phương trình độc lập.

### Bài 2: Nhận dạng REF và RREF

Ma trận \(\begin{pmatrix}2&1&0\\0&0&3\end{pmatrix}\) có ở dạng bậc thang không? Có ở dạng rút gọn không?

**Lời giải:** Có REF vì các trụ tiến sang phải và phía dưới trụ bằng 0. Không là RREF vì trụ chưa được chuẩn hóa thành 1.

### Bài 3: Hàng mâu thuẫn

Sau khử, hệ có một hàng \([0\ 0\ 0\mid-2]\). Có cần gán các biến tự do để tìm nghiệm không?

**Lời giải:** Không. Hàng biểu diễn \(0=-2\), nên hệ vô nghiệm.

### Bài 4: Số tham số tự do

Một hệ có 6 ẩn, ma trận hệ số hạng 4 và không có mâu thuẫn. Trên số thực, có bao nhiêu tham số tự do và kiểu tập nghiệm nào?

**Lời giải:** Có \(6-4=2\) tham số tự do. Tập nghiệm là một nghiệm riêng cộng hạt nhân hai chiều, nên có vô hạn nghiệm.

### Bài 5: Thế ngược

Hệ bậc thang là \(x+2y-z=1\), \(3y+z=7\), \(2z=2\). Tìm nghiệm.

**Lời giải:** z bằng 1, y bằng 2, rồi \(x+4-1=1\) cho x bằng \(-2\). Nghiệm là \((-2,2,1)\).

### Bài 6: Giải hệ có biến tự do

RREF của một hệ là \(x_1+2x_3=4\), \(x_2-x_3=1\). Viết mọi nghiệm.

**Lời giải:** Đặt \(x_3=t\). Khi đó:

\[
(x_1,x_2,x_3)=(4,1,0)+t(-2,1,1),
\qquad t\in\mathbb R.
\]

## 17. Các điểm cần ghi nhớ

Ba phép biến đổi hàng sơ cấp có thể đảo ngược nên giữ nguyên tập nghiệm khi được áp dụng cho toàn bộ phương trình. Khử Gauss dùng chúng để tạo REF; Gauss–Jordan khử thêm phía trên các trụ để tạo RREF.

Dạng bậc thang cho thấy hàng mâu thuẫn, các biến trụ và các biến tự do. Nếu hệ nhất quán, có n trừ hạng tham số tự do; nghiệm tổng quát là một nghiệm riêng cộng các hướng của hệ thuần nhất.

Chứng minh thuật toán kết hợp hai yếu tố: sự tương đương của hệ qua từng bước và cấu trúc bậc thang được duy trì. Trong hiện thực số, cần thêm việc chọn trụ và xử lý sai số, đồng thời phân biệt một phép biến đổi đại số chính xác với kết quả gần đúng trên máy.