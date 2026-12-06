# Biến đổi sơ cấp, dạng bậc thang và khử Gauss

Trong chương **Ma trận và hệ tuyến tính**, bài học này trình bày cách biến đổi một hệ phương trình tuyến tính thành dạng dễ giải hơn bằng các phép biến đổi sơ cấp trên hàng. Ba phép biến đổi được phép là đổi chỗ hai hàng, nhân một hàng với số khác 0 và cộng vào một hàng bội của hàng khác. Chúng bảo toàn tập nghiệm của hệ khi được áp dụng đồng thời lên ma trận mở rộng. Lặp lại các phép biến đổi này đưa ma trận về dạng bậc thang, từ đó ta dùng thế ngược để tìm nghiệm, xác định hạng và phân loại hệ vô nghiệm, có nghiệm duy nhất hoặc có vô số nghiệm.

Bài học thuộc mô-đun **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Khử Gauss là nền tảng của giải hệ tuyến tính trong mô phỏng, đồ họa, tối ưu hóa, xử lý tín hiệu, phân tích dữ liệu và nhiều thuật toán khoa học máy tính.

Sau bài học, người học có thể:

- Viết hệ phương trình tuyến tính dưới dạng ma trận mở rộng.
- Nêu và áp dụng đúng ba phép biến đổi sơ cấp trên hàng.
- Giải thích vì sao các phép biến đổi hàng bảo toàn tập nghiệm.
- Nhận diện dạng bậc thang và dạng bậc thang rút gọn.
- Xác định pivot, biến cơ sở và biến tự do.
- Thực hiện khử Gauss và thế ngược để giải hệ.
- Dùng khử Gauss–Jordan để đưa ma trận về dạng bậc thang rút gọn.
- Phân loại hệ bằng hạng ma trận hệ số và ma trận mở rộng.
- Tìm cơ sở của không gian nghiệm của hệ thuần nhất.
- Hiểu vai trò của đổi hàng, chọn pivot và sai số số học trong tính toán.

## 1. Hệ phương trình tuyến tính và ma trận mở rộng

Một hệ gồm m phương trình tuyến tính với n ẩn có dạng:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1,\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2,\\
\qquad\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

Ta viết gọn hệ dưới dạng:

\[
\boxed{Ax=b,}
\]

trong đó:

- A là ma trận hệ số kích thước m×n.
- x là vectơ cột gồm n ẩn.
- b là vectơ cột gồm m hằng số ở vế phải.

**Ma trận mở rộng** (*augmented matrix*) ghi đồng thời hệ số và vế phải:

\[
[A\mid b].
\]

Ví dụ, hệ:

\[
\begin{cases}
x+2y-z=3,\\
2x-y+z=1,\\
3x+y=4
\end{cases}
\]

có ma trận mở rộng:

\[
\left[
\begin{array}{rrr|r}
1&2&-1&3\\
2&-1&1&1\\
3&1&0&4
\end{array}
\right].
\]

Khi khử Gauss, ta thực hiện phép biến đổi trên toàn bộ hàng của ma trận mở rộng, bao gồm cả cột vế phải. Nếu chỉ biến đổi ma trận hệ số mà không biến đổi vế phải tương ứng, hệ phương trình sẽ bị thay đổi.

## 2. Ba phép biến đổi sơ cấp trên hàng

Ba phép biến đổi sơ cấp (*elementary row operations*) là:

1. **Đổi chỗ hai hàng:** thay hàng i bằng hàng j, ký hiệu Rᵢ↔Rⱼ.
2. **Nhân một hàng với số khác 0:** thay Rᵢ bằng cRᵢ, với c≠0.
3. **Cộng bội của một hàng vào hàng khác:** thay Rᵢ bằng Rᵢ+cRⱼ, với i≠j.

Ví dụ:

\[
\begin{bmatrix}
1&2\\
3&4
\end{bmatrix}
\xrightarrow{R_2\leftarrow R_2-3R_1}
\begin{bmatrix}
1&2\\
0&-2
\end{bmatrix}.
\]

Phép biến đổi thứ ba đã khử phần tử 3 ở vị trí hàng 2, cột 1.

### Vì sao các phép biến đổi bảo toàn nghiệm?

Mỗi hàng của ma trận mở rộng biểu diễn một phương trình. Ba phép biến đổi tương ứng với các thao tác tương đương trên hệ phương trình:

- Đổi thứ tự hai phương trình không thay đổi điều kiện nghiệm.
- Nhân cả hai vế của một phương trình với số khác 0 không làm thay đổi tập nghiệm.
- Cộng vào một phương trình bội của phương trình khác không làm thay đổi tập nghiệm, vì có thể đảo thao tác bằng cách trừ lại bội đó.

Mỗi phép biến đổi đều có phép biến đổi ngược cùng loại. Do đó hai hệ trước và sau biến đổi có cùng tập nghiệm. Ta nói chúng **tương đương theo hàng** (*row equivalent*).

Điều kiện c≠0 trong phép nhân hàng là bắt buộc. Nếu nhân một phương trình với 0, ta có thể xóa mất thông tin và tạo ra một hệ không tương đương.

## 3. Dạng bậc thang

Ma trận ở **dạng bậc thang** (*row echelon form*, REF) nếu thỏa:

1. Mọi hàng toàn số 0 nằm dưới các hàng có phần tử khác 0.
2. Phần tử khác 0 đầu tiên của mỗi hàng khác 0, gọi là **pivot** hoặc phần tử dẫn đầu, nằm về bên phải pivot của hàng phía trên.
3. Mọi phần tử bên dưới mỗi pivot đều bằng 0.

Ví dụ, ma trận sau ở dạng bậc thang:

\[
\begin{bmatrix}
1&2&-1&4\\
0&3&5&2\\
0&0&2&7\\
0&0&0&0
\end{bmatrix}.
\]

Pivot lần lượt nằm ở cột 1, cột 2 và cột 3. Các pivot dịch sang phải khi đi xuống dưới, tạo hình dạng bậc thang.

Pivot không bắt buộc bằng 1. Ma trận sau cũng ở dạng bậc thang:

\[
\begin{bmatrix}
2&1&0\\
0&-5&3\\
0&0&4
\end{bmatrix}.
\]

Dạng bậc thang không duy nhất: cùng một ma trận có thể được biến đổi thành nhiều ma trận REF khác nhau bằng các chuỗi phép biến đổi hàng.

## 4. Dạng bậc thang rút gọn

Ma trận ở **dạng bậc thang rút gọn** (*reduced row echelon form*, RREF) nếu thỏa các điều kiện của REF và thêm:

1. Mọi pivot đều bằng 1.
2. Trong cột chứa pivot, mọi phần tử khác pivot đều bằng 0, kể cả các phần tử phía trên pivot.

Ví dụ:

\[
\begin{bmatrix}
1&0&2&0&5\\
0&1&-3&0&1\\
0&0&0&1&4\\
0&0&0&0&0
\end{bmatrix}
\]

là dạng bậc thang rút gọn. Các cột 1, 2 và 4 là cột pivot.

Mỗi ma trận có một dạng bậc thang rút gọn duy nhất. Vì thế RREF hữu ích để đọc hạng, biến cơ sở, biến tự do và nghiệm tổng quát mà không phụ thuộc các lựa chọn khử ở giữa.

## 5. Pivot và biến tự do

Khi đưa ma trận mở rộng về REF hoặc RREF:

- **Cột pivot** là cột chứa pivot của ma trận hệ số.
- **Biến pivot** (*basic variable*) là biến ứng với cột pivot.
- **Biến tự do** (*free variable*) là biến ứng với cột không có pivot.

Nếu có n biến và hạng ma trận hệ số bằng r, thì có r biến pivot và n−r biến tự do.

Ví dụ, ma trận hệ số ở RREF:

\[
\begin{bmatrix}
1&0&2&0\\
0&1&-3&0\\
0&0&0&1
\end{bmatrix}
\]

có pivot ở cột 1, 2 và 4. Nếu các cột tương ứng với x₁,x₂,x₃,x₄, thì x₁,x₂,x₄ là biến pivot và x₃ là biến tự do.

Lưu ý: khi xét hệ Ax=b, cột cuối cùng của ma trận mở rộng là cột vế phải, không phải cột biến. Không tính cột đó như một biến khi xác định số biến tự do.

## 6. Khử Gauss

**Khử Gauss** (*Gaussian elimination*) là quy trình dùng các phép biến đổi sơ cấp trên hàng để đưa ma trận mở rộng về dạng bậc thang. Sau đó ta giải từ hàng cuối lên bằng thế ngược.

Quy trình tổng quát:

1. Tìm một cột có phần tử khác 0 làm pivot ở phần ma trận chưa khử.
2. Nếu cần, đổi hàng để đưa phần tử pivot lên hàng hiện tại.
3. Dùng phép cộng bội hàng để đưa các phần tử bên dưới pivot về 0.
4. Chuyển sang hàng tiếp theo và cột bên phải pivot vừa chọn.
5. Tiếp tục đến khi không còn pivot hoặc đã xét hết hàng.
6. Kiểm tra hàng mâu thuẫn, sau đó thế ngược nếu hệ có nghiệm.

Các cột không có pivot có thể tương ứng với biến tự do. Nếu một cột đang xét chỉ có các phần tử 0 trong phần còn lại, ta bỏ qua cột đó và tiếp tục sang cột kế tiếp.

## 7. Ví dụ đầy đủ: giải hệ bằng khử Gauss

Xét hệ:

\[
\begin{cases}
x+y+z=6,\\
2x+3y+z=11,\\
x-y+2z=5.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
2&3&1&11\\
1&-1&2&5
\end{array}
\right].
\]

**Bước 1:** dùng hàng 1 khử các phần tử bên dưới pivot đầu tiên:

\[
R_2\leftarrow R_2-2R_1,\qquad
R_3\leftarrow R_3-R_1.
\]

Ta được:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&-2&1&-1
\end{array}
\right].
\]

**Bước 2:** dùng pivot ở hàng 2, cột 2 để khử phần tử bên dưới:

\[
R_3\leftarrow R_3+2R_2.
\]

Kết quả:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&0&-1&-3
\end{array}
\right].
\]

Ma trận đã ở dạng bậc thang. Hệ tương đương là:

\[
\begin{cases}
x+y+z=6,\\
y-z=-1,\\
-z=-3.
\end{cases}
\]

**Bước 3:** thế ngược:

\[
z=3,
\]

\[
y-z=-1\Longrightarrow y=2,
\]

\[
x+y+z=6\Longrightarrow x=1.
\]

Vậy nghiệm duy nhất:

\[
\boxed{(x,y,z)=(1,2,3).}
\]

Kiểm tra trong hệ ban đầu:

\[
1+2+3=6,\quad
2+3(2)+3=11,\quad
1-2+2(3)=5.
\]

Cả ba phương trình đều đúng.

## 8. Khử Gauss–Jordan

**Khử Gauss–Jordan** (*Gauss–Jordan elimination*) tiếp tục biến đổi ma trận REF thành RREF bằng cách:

- Chia mỗi hàng pivot cho giá trị pivot để pivot bằng 1.
- Khử các phần tử phía trên pivot để mỗi cột pivot chỉ còn một số 1.

Ví dụ, từ ma trận bậc thang:

\[
\left[
\begin{array}{rrr|r}
1&1&1&6\\
0&1&-1&-1\\
0&0&-1&-3
\end{array}
\right]
\]

ta chuẩn hóa hàng cuối, rồi khử các phần tử phía trên pivot cột 3, sau đó khử phần tử phía trên pivot cột 2. RREF thu được là:

\[
\left[
\begin{array}{rrr|r}
1&0&0&1\\
0&1&0&2\\
0&0&1&3
\end{array}
\right].
\]

Đọc trực tiếp ta có x=1, y=2, z=3.

Khử Gauss thường dừng ở REF và dùng thế ngược; Gauss–Jordan tiếp tục đến RREF. Cả hai đều bảo toàn nghiệm. Gauss–Jordan thường thực hiện nhiều phép tính hơn, nhưng RREF thuận tiện khi cần biểu diễn nghiệm tổng quát hoặc xác định ma trận nghịch đảo.

## 9. Phân loại hệ phương trình tuyến tính

Cho hệ Ax=b, trong đó A có n cột. Gọi:

\[
r=\operatorname{rank}(A),\qquad
r' =\operatorname{rank}([A\mid b]).
\]

Định lý Rouché–Capelli cho biết hệ có nghiệm khi và chỉ khi:

\[
\boxed{\operatorname{rank}(A)
=\operatorname{rank}([A\mid b]).}
\]

Nếu hệ có nghiệm:

- Có nghiệm duy nhất khi r=n.
- Có vô số nghiệm khi r<n; số biến tự do là n−r.

Nếu r<r', hệ vô nghiệm.

### Dấu hiệu trực tiếp trong ma trận bậc thang

Một hàng có dạng:

\[
[0\quad0\quad\cdots\quad0\mid c],
\qquad c\ne0,
\]

tương ứng với phương trình 0=c, vô lý. Vì vậy hệ vô nghiệm.

Nếu không có hàng mâu thuẫn, hệ có nghiệm. Khi mọi biến đều là biến pivot, nghiệm là duy nhất; nếu còn biến tự do, hệ có vô số nghiệm.

## 10. Ví dụ hệ vô nghiệm

Xét:

\[
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{rr|r}
1&1&2\\
2&2&5
\end{array}
\right].
\]

Thực hiện:

\[
R_2\leftarrow R_2-2R_1
\]

ta được:

\[
\left[
\begin{array}{rr|r}
1&1&2\\
0&0&1
\end{array}
\right].
\]

Hàng cuối biểu diễn 0=1, nên hệ vô nghiệm. Hạng ma trận hệ số bằng 1, trong khi hạng ma trận mở rộng bằng 2.

## 11. Ví dụ hệ có vô số nghiệm

Xét:

\[
\begin{cases}
x+2y-z=1,\\
2x+4y-2z=2,\\
3x+6y-3z=3.
\end{cases}
\]

Sau các phép biến đổi hàng, ta được:

\[
\left[
\begin{array}{rrr|r}
1&2&-1&1\\
0&0&0&0\\
0&0&0&0
\end{array}
\right].
\]

Hệ chỉ còn phương trình:

\[
x+2y-z=1.
\]

Chọn y=s, z=t là hai biến tự do. Khi đó:

\[
x=1-2s+t.
\]

Nghiệm tổng quát:

\[
\boxed{
(x,y,z)=(1-2s+t,\ s,\ t),\quad s,t\in\mathbb R.
}
\]

Hệ có hạng 1, số biến là 3 nên có 3−1=2 biến tự do.

## 12. Hệ thuần nhất

Hệ:

\[
Ax=0
\]

được gọi là **hệ thuần nhất** (*homogeneous system*). Hệ này luôn có nghiệm tầm thường x=0.

Các nghiệm của hệ thuần nhất tạo thành không gian-kernel của A:

\[
\ker(A)=\{x:Ax=0\}.
\]

Theo định lý hạng–không gian-kernel:

\[
\boxed{\operatorname{rank}(A)+\dim\ker(A)=n,}
\]

với n là số cột của A. Do đó:

- Nếu rank(A)=n, nghiệm duy nhất là nghiệm tầm thường.
- Nếu rank(A)<n, hệ có nghiệm không tầm thường và không gian nghiệm có số chiều n−rank(A).

### Ví dụ

Xét:

\[
\begin{cases}
x+2y-z=0,\\
2x+4y-2z=0.
\end{cases}
\]

Hai phương trình phụ thuộc nhau. Phương trình độc lập còn lại là:

\[
x=-2y+z.
\]

Đặt y=s, z=t, ta có:

\[
\begin{bmatrix}x\\y\\z\end{bmatrix}
=s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

Hai vectơ trong biểu diễn tạo thành một cơ sở của không gian nghiệm.

## 13. Hạng ma trận và ý nghĩa của pivot

**Hạng** (*rank*) của ma trận là số pivot trong dạng bậc thang của nó. Hạng không thay đổi dưới các phép biến đổi sơ cấp trên hàng.

Các cách hiểu tương đương của hạng A:

- Số hàng độc lập tuyến tính tối đa.
- Số cột độc lập tuyến tính tối đa.
- Số pivot trong REF hoặc RREF.
- Số chiều của không gian hàng và không gian cột.

Khi đưa A về RREF:

- Các vị trí pivot xác định các cột pivot.
- Các cột pivot của **ma trận ban đầu** tạo thành một cơ sở của không gian cột của A.
- Các hàng khác 0 của RREF tạo thành một cơ sở của không gian hàng của A.

Không được kết luận các cột pivot của RREF là một cơ sở của không gian cột ban đầu: phép biến đổi hàng có thể thay đổi chính các cột như vectơ trong không gian đích, dù vẫn bảo toàn hạng.

## 14. Giải hệ bằng RREF và tham số hóa nghiệm

Khi ma trận mở rộng đã ở RREF, mỗi hàng pivot thường cho một biến pivot dưới dạng tổ hợp của các biến tự do và hằng số.

Quy trình biểu diễn nghiệm:

1. Xác định các cột pivot trong phần ma trận hệ số.
2. Các biến ứng với cột không pivot được chọn làm tham số tự do.
3. Đọc mỗi phương trình để biểu diễn biến pivot theo các tham số.
4. Viết nghiệm dưới dạng vectơ hoặc dạng tham số.
5. Thay lại hệ ban đầu để kiểm tra.

Ví dụ, nếu RREF của ma trận mở rộng là:

\[
\left[
\begin{array}{rrrr|r}
1&0&2&-1&3\\
0&1&-3&4&2\\
0&0&0&0&0
\end{array}
\right],
\]

thì:

\[
\begin{cases}
x_1+2x_3-x_4=3,\\
x_2-3x_3+4x_4=2.
\end{cases}
\]

Đặt x₃=s, x₄=t, ta được:

\[
\begin{aligned}
x_1&=3-2s+t,\\
x_2&=2+3s-4t,\\
x_3&=s,\\
x_4&=t.
\end{aligned}
\]

Hai tham số tự do cho thấy tập nghiệm là một mặt phẳng affine trong R⁴.

## 15. Ma trận khả nghịch và tìm ma trận nghịch đảo

Khử Gauss cũng cho phép kiểm tra tính khả nghịch và tìm nghịch đảo của ma trận vuông A.

Ghép A với ma trận đơn vị cùng kích thước:

\[
[A\mid I].
\]

Nếu có thể dùng phép biến đổi hàng đưa phần bên trái về I, ta thu được:

\[
[I\mid A^{-1}].
\]

Điều này xảy ra khi và chỉ khi A khả nghịch. Nếu phần bên trái không thể đạt hạng đầy đủ, A không khả nghịch.

Ví dụ:

\[
A=\begin{bmatrix}1&2\\3&4\end{bmatrix},
\qquad
[A\mid I]=
\left[
\begin{array}{rr|rr}
1&2&1&0\\
3&4&0&1
\end{array}
\right].
\]

Khử Gauss–Jordan cho kết quả:

\[
\left[
\begin{array}{rr|rr}
1&0&-2&1\\
0&1&\frac32&-\frac12
\end{array}
\right].
\]

Vì vậy:

\[
\boxed{
A^{-1}=
\begin{bmatrix}
-2&1\\
\frac32&-\frac12
\end{bmatrix}.
}
\]

Có thể kiểm tra bằng cách nhân AA⁻¹=I.

Trong tính toán số, không nên mặc định tính nghịch đảo tường minh để giải Ax=b; giải hệ bằng phân rã hoặc khử thường hiệu quả và ổn định hơn.

## 16. Ảnh hưởng của phép biến đổi hàng đến định thức

Với ma trận vuông, ba phép biến đổi sơ cấp tác động lên định thức như sau:

| Phép biến đổi | Ảnh hưởng đến định thức |
|---|---|
| Đổi chỗ hai hàng | Đổi dấu định thức |
| Nhân một hàng với c | Định thức được nhân với c |
| Cộng c lần hàng khác vào một hàng | Định thức không đổi |

Vì vậy, khử Gauss có thể dùng để tính định thức: đưa ma trận về tam giác trên, theo dõi các lần đổi hàng và nhân hàng. Định thức của ma trận tam giác bằng tích các phần tử trên đường chéo chính.

Nếu xuất hiện một hàng toàn 0 trong ma trận vuông, định thức bằng 0 và ma trận không khả nghịch.

## 17. Chọn pivot và đổi hàng

Trong quá trình khử, pivot là phần tử dùng để loại bỏ các phần tử khác trong cột. Nếu phần tử tại vị trí dự định làm pivot bằng 0 nhưng bên dưới còn phần tử khác 0, ta cần đổi hàng để đưa phần tử khác 0 lên vị trí pivot.

Ví dụ:

\[
\begin{bmatrix}
0&2\\
1&3
\end{bmatrix}
\xrightarrow{R_1\leftrightarrow R_2}
\begin{bmatrix}
1&3\\
0&2
\end{bmatrix}.
\]

Nếu toàn bộ phần còn lại của cột đang xét đều bằng 0, cột đó không có pivot ở bước hiện tại; ta chuyển sang cột tiếp theo.

### Chọn pivot trong số học dấu phẩy động

Trong số học chính xác, một pivot khác 0 có thể dùng để khử. Trong số học dấu phẩy động, pivot rất nhỏ có thể làm các hệ số nhân lớn và khuếch đại sai số làm tròn.

**Chọn pivot từng phần** (*partial pivoting*) thường chọn phần tử có trị tuyệt đối lớn nhất trong cột hiện tại, từ hàng hiện tại trở xuống, rồi đổi hàng để đưa nó lên vị trí pivot. Kỹ thuật này cải thiện độ ổn định số trong nhiều bài toán thực tế.

Nếu ma trận gần suy biến hoặc có điều kiện số kém, kết quả vẫn có thể nhạy với sai số. Khi đó cần xem xét số điều kiện, độ chính xác số học và phương pháp phân rã phù hợp.

## 18. Thuật toán khử Gauss dạng mã giả

Với ma trận mở rộng M có m hàng và n cột biến, mã giả khử Gauss có thể mô tả:

~~~text
gaussian_elimination(M, m, n):
    pivot_row = 0
    pivot_columns = []

    for col from 0 to n - 1:
        find a row r >= pivot_row with M[r, col] != 0

        if no such row exists:
            continue

        swap M[pivot_row] with M[r]

        for i from pivot_row + 1 to m - 1:
            factor = M[i, col] / M[pivot_row, col]
            M[i] = M[i] - factor * M[pivot_row]

        append col to pivot_columns
        pivot_row = pivot_row + 1

        if pivot_row == m:
            break

    return M, pivot_columns
~~~

Mã giả trên tạo dạng bậc thang, giả sử phép so sánh bằng 0 có ý nghĩa chính xác. Với số thực dấu phẩy động, cần ngưỡng dung sai và chiến lược chọn pivot; không nên kiểm tra một số gần 0 bằng phép so sánh tuyệt đối một cách máy móc.

Sau khi có REF:

- Kiểm tra hàng có hệ số bằng 0 nhưng vế phải khác 0 để phát hiện vô nghiệm.
- Nếu hệ nhất quán, dùng thế ngược để tìm nghiệm.
- Dùng các cột không pivot để xác định biến tự do.

## 19. Độ phức tạp tính toán

Với ma trận vuông dày kích thước n×n, khử Gauss tiêu chuẩn cần số phép toán tỷ lệ với:

\[
O(n^3).
\]

Đây là độ phức tạp số học bậc ba thường dùng để mô tả giải hệ bằng khử trực tiếp. Bộ nhớ lưu ma trận là O(n²) nếu cập nhật tại chỗ.

Với ma trận chữ nhật m×n, số phép toán phụ thuộc cả số hàng, số cột và cấu trúc pivot; một cận khái quát cho khử dày là cùng bậc với số thao tác trên các khối còn lại, thường được mô tả bằng O(mn min(m,n)).

Ma trận thưa có nhiều phần tử 0. Khử trực tiếp có thể tạo ra các phần tử khác 0 mới, hiện tượng này gọi là **fill-in**. Thứ tự pivot và hoán vị hàng/cột có thể ảnh hưởng đáng kể đến thời gian và bộ nhớ.

Với hệ lớn và thưa, các phương pháp lặp như Jacobi, Gauss–Seidel hoặc gradient liên hợp có thể phù hợp hơn tùy tính chất ma trận và yêu cầu độ chính xác. Các phương pháp này không thay thế khử Gauss trong mọi trường hợp; lựa chọn phụ thuộc kích thước, độ thưa, cấu trúc và điều kiện số.

## 20. Ứng dụng trong khoa học máy tính

### Giải hệ ràng buộc

Các điều kiện tuyến tính trong mô hình tài nguyên, cân bằng luồng, mạch điện hoặc bài toán hình học có thể được biểu diễn thành Ax=b. Khử Gauss giúp kiểm tra tính nhất quán và tìm nghiệm.

### Đồ họa máy tính

Tính giao điểm, khôi phục tọa độ, giải các ràng buộc hình học hoặc tìm tham số của phép biến đổi thường dẫn đến hệ tuyến tính. Hệ số ma trận thể hiện các ràng buộc, còn nghiệm là tọa độ hoặc tham số cần tìm.

### Học máy và hồi quy

Một số công thức tối ưu bình phương tối thiểu dẫn đến hệ phương trình chuẩn. Việc giải hệ cần chú ý hạng, tính điều kiện và ổn định số; với ma trận thiết kế kém điều kiện, QR hoặc SVD thường được ưu tiên hơn việc lập nghịch đảo tường minh.

### Mã hóa và xử lý tín hiệu

Các phép biến đổi tuyến tính, khôi phục tín hiệu hoặc giải mã một số hệ mã có thể được mô hình hóa bằng hệ tuyến tính trên trường thực hoặc trường hữu hạn. Khử Gauss cũng áp dụng trên trường hữu hạn, miễn là phép chia chỉ thực hiện cho phần tử khác 0.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Chỉ biến đổi ma trận hệ số, bỏ qua vế phải | Hệ phương trình mới không còn tương đương | Thực hiện phép biến đổi trên toàn bộ hàng ma trận mở rộng |
| Nhân một hàng với 0 | Có thể làm mất phương trình | Chỉ nhân với hằng số khác 0 |
| Cộng bội hàng nhưng nhầm dấu | Phần tử cần khử có thể tăng thay vì thành 0 | Tính hệ số nhân và kiểm tra từng cột |
| Cho rằng pivot luôn phải nằm trên đường chéo chính | Ma trận chữ nhật hoặc có cột tự do không có pivot ở mọi vị trí chéo | Tìm pivot theo thứ tự cột và hàng hiện tại |
| Dừng ở REF rồi đọc nghiệm như RREF | Các biến pivot có thể còn phụ thuộc vào biến ở hàng trên hoặc biến tự do | Dùng thế ngược hoặc tiếp tục Gauss–Jordan |
| Nhầm cột vế phải với biến | Làm sai số biến tự do và hạng ma trận hệ số | Chỉ xét n cột hệ số khi đếm biến |
| Kết luận vô nghiệm chỉ vì có biến tự do | Biến tự do thường tạo vô số nghiệm nếu hệ nhất quán | Tìm hàng mâu thuẫn trước |
| Cho rằng hệ thuần nhất có thể vô nghiệm | x=0 luôn là nghiệm | Phân biệt nghiệm tầm thường và nghiệm không tầm thường |
| Dùng định thức cho ma trận chữ nhật | Định thức chỉ xác định cho ma trận vuông | Dùng hạng và pivot |
| Bỏ qua sai số dấu phẩy động | Pivot nhỏ có thể khuếch đại sai số | Dùng chọn pivot, dung sai và phương pháp số ổn định |
| Tính nghịch đảo để giải mọi hệ | Tốn công và thường kém ổn định hơn giải trực tiếp | Giải Ax=b bằng phân rã hoặc khử |

## 22. Quy trình giải hệ bằng khử Gauss

Khi nhận một hệ phương trình tuyến tính, hãy làm theo:

1. **Xác định số ẩn và số phương trình:** lập ma trận hệ số A và vectơ vế phải b.
2. **Lập ma trận mở rộng:** viết [A|b] và giữ đúng thứ tự cột biến.
3. **Chọn pivot:** tìm phần tử khác 0 ở cột đang xét; đổi hàng nếu cần.
4. **Khử bên dưới:** dùng phép cộng bội hàng để đưa các phần tử dưới pivot về 0.
5. **Lặp lại:** chuyển sang hàng tiếp theo và cột bên phải.
6. **Kiểm tra mâu thuẫn:** tìm hàng có toàn bộ hệ số bằng 0 nhưng vế phải khác 0.
7. **Thế ngược:** nếu hệ có nghiệm và ma trận ở REF, giải từ hàng cuối lên.
8. **Tham số hóa:** gán tham số cho các biến tự do và biểu diễn biến pivot theo chúng.
9. **Phân loại:** dùng hạng hoặc số pivot để kết luận nghiệm duy nhất hay vô số nghiệm.
10. **Kiểm tra:** thay nghiệm vào hệ ban đầu hoặc tính phần dư Ax−b.

Trước khi kết luận, hãy tự hỏi:

- Các phép biến đổi có được áp dụng trên toàn bộ hàng mở rộng không?
- Mỗi phép nhân hàng có hệ số khác 0 không?
- Pivot có thực sự khác 0 và các phần tử cần khử đã thành 0 chưa?
- Có hàng mâu thuẫn nào không?
- Số biến tự do có bằng số biến trừ hạng ma trận hệ số không?
- Nghiệm tìm được có thỏa hệ ban đầu không?
- Nếu tính bằng số thực, kết quả có nhạy với sai số hoặc pivot nhỏ không?

## 23. Ghi nhớ

- Ba phép biến đổi sơ cấp là đổi hàng, nhân hàng với số khác 0 và cộng bội một hàng vào hàng khác.
- Thực hiện phép biến đổi trên toàn bộ hàng của ma trận mở rộng sẽ bảo toàn tập nghiệm.
- REF có pivot dịch sang phải khi đi xuống dưới và các phần tử dưới pivot bằng 0.
- RREF có pivot bằng 1 và là phần tử khác 0 duy nhất trong cột pivot.
- Khử Gauss đưa ma trận về REF rồi dùng thế ngược; Gauss–Jordan tiếp tục đến RREF.
- Số pivot bằng hạng ma trận; cột không pivot của ma trận hệ số tương ứng với biến tự do.
- Hệ Ax=b có nghiệm khi rank(A)=rank([A|b]); nghiệm duy nhất khi hạng bằng số biến; nếu hạng nhỏ hơn số biến thì có vô số nghiệm.
- Hệ thuần nhất luôn có nghiệm 0; có nghiệm không tầm thường khi hạng nhỏ hơn số biến.
- Khử Gauss dùng được để tìm hạng, cơ sở không gian nghiệm và ma trận nghịch đảo.
- Trong tính toán dấu phẩy động, chọn pivot và điều kiện số ảnh hưởng độ ổn định.
