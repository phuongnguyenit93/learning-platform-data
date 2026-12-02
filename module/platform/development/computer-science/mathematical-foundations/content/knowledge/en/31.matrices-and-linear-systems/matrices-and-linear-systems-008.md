# Hạng ma trận và cấu trúc tập nghiệm

Số phương trình chưa cho biết một hệ tuyến tính chứa bao nhiêu điều kiện độc lập. Ba phương trình có thể chỉ lặp lại cùng một ràng buộc. Một hệ có nhiều phương trình hơn số ẩn vẫn có thể vô nghiệm, còn một ma trận suy biến không có nghĩa mọi vế phải đều vô nghiệm.

**Hạng ma trận** đếm số hướng độc lập trong những cột, cũng bằng số điều kiện hàng độc lập. Khi kết hợp hạng của ma trận hệ số với hạng ma trận bổ sung, ta xác định được hệ có nghiệm hay không. Nếu có nghiệm, hạng còn xác định số tham số tự do và cấu trúc hình học của toàn bộ tập nghiệm.

## 1. Thiết lập hệ tuyến tính

Xét:

\[
Ax=b,
\qquad A\in\mathbb R^{m\times n},
\quad x\in\mathbb R^n,
\quad b\in\mathbb R^m.
\]

Có m phương trình và n ẩn. Ma trận bổ sung là \([A\mid b]\), kích thước \(m\times(n+1)\).

Viết các cột của A là \(a_1,\ldots,a_n\). Khi đó:

\[
Ax=x_1a_1+\cdots+x_na_n.
\]

Giải hệ nghĩa là tìm những hệ số biểu diễn b bằng các cột A. Từ cách nhìn này:

- Không gian cột quyết định b nào đạt được.
- Các quan hệ phụ thuộc giữa cột quyết định việc biểu diễn có duy nhất không.
- Khử hàng cho cách tính các đặc trưng đó một cách có tổ chức.

Bài chủ yếu xét trường số thực. Những kết quả hạng và số chiều tương ứng đúng trên một trường khác, nhưng số lượng nghiệm có thể khác, đặc biệt khi trường hữu hạn.

## 2. Định nghĩa hạng ma trận

**Không gian cột** là:

\[
\operatorname{Col}(A)=\operatorname{span}(a_1,\ldots,a_n).
\]

Hạng của A được định nghĩa:

\[
\boxed{r=\operatorname{rank}A=\dim\operatorname{Col}(A).}
\]

Nó là số cột tối đa có thể chọn độc lập tuyến tính. Các cột khác đều biểu diễn được bằng một cơ sở cột đã chọn.

Không gian hàng là không gian sinh bởi các hàng A, được xem là vectơ trong \(\mathbb R^n\). Một định lý cơ bản là:

\[
\boxed{\dim\operatorname{Row}(A)=\dim\operatorname{Col}(A)=r.}
\]

Do đó cũng có thể hiểu r là số phương trình hệ số độc lập.

Các cận:

\[
\boxed{0\le r\le\min(m,n).}
\]

Ma trận toàn số 0 có hạng 0; một ma trận có ít nhất một ô khác 0 có hạng ít nhất 1. Hạng bằng m được gọi là đầy hạng hàng; hạng bằng n là đầy hạng cột, khi kích thước cho phép.

Cụm “đầy hạng” riêng lẻ thường chỉ hạng bằng \(\min(m,n)\). Để kết luận về nghiệm, cần biết đang nói đầy hàng hay đầy cột.

## 3. Vì sao số trụ bằng hạng hàng và hạng cột?

Dùng các phép biến đổi hàng sơ cấp để đưa A về dạng bậc thang R. Các phép này khả nghịch và có dạng:

\[
R=EA
\]

với E khả nghịch.

Các hàng mới là tổ hợp của các hàng cũ; chiều ngược cũng đúng nhờ E khả nghịch. Vì vậy không gian hàng giữ nguyên.

Giả sử R có r hàng khác 0. Chúng độc lập: trong một quan hệ tuyến tính, xét hàng đầu tiên có hệ số khác 0. Tại vị trí trụ của hàng ấy, mọi hàng bên dưới đều có 0 và các hàng trước có hệ số 0, nên không thể triệt tiêu đóng góp trụ. Đó là mâu thuẫn. Vì thế số chiều hàng bằng r.

Về cột, mọi cột R chỉ có thể khác 0 ở r hàng đầu, nên số chiều cột không vượt r. Các cột trụ lại độc lập, vì các vị trí trụ tạo một hệ bậc thang với trụ khác 0. Do đó số chiều cột R bằng r.

E khả nghịch bảo toàn độc lập và phụ thuộc của các cột khi nhân bên trái, nên hạng cột A bằng hạng cột R. Kết hợp các kết luận cho:

\[
\boxed{\text{số trụ}=
\text{số chiều hàng}=
\text{số chiều cột}.}
\]

Đây là cơ sở của việc dùng khử Gauss để tính hạng.

### 3.1. Chọn cơ sở cột phải quay về ma trận gốc

Các **chỉ số** cột trụ cho biết những cột nào của A độc lập và sinh toàn không gian cột A. Nhưng không gian cột của R có thể khác không gian cột A, vì:

\[
\operatorname{Col}(R)=E(\operatorname{Col}(A)).
\]

Do đó, để báo cơ sở cột A, lấy cột của A tại những vị trí trụ, không lấy nguyên các cột đã biến đổi trong R.

## 4. Hạng ma trận bổ sung quyết định tính nhất quán

Hệ có nghiệm khi và chỉ khi b là tổ hợp tuyến tính các cột A:

\[
Ax=b\text{ có nghiệm}\iff b\in\operatorname{Col}(A).
\]

Thêm b làm một cột mới có hai khả năng:

- b đã thuộc không gian cột: không tăng số chiều.
- b nằm ngoài: tăng số chiều đúng 1.

Vì vậy:

\[
\boxed{
Ax=b\text{ có nghiệm}
\iff\operatorname{rank}[A\mid b]=\operatorname{rank}A.
}
\]

Nếu hai hạng khác nhau, hạng ma trận bổ sung bằng \(r+1\) và hệ vô nghiệm.

Trong khử hàng, điều này xuất hiện dưới dạng một hàng:

\[
[\,0\quad\cdots\quad0\mid c\,],
\qquad c\ne0,
\]

tức phương trình mâu thuẫn \(0=c\).

Cột bổ sung không phải một biến mới. Một trụ xuất hiện ở cột đó là dấu hiệu mâu thuẫn, không được đếm như một ẩn đã được giải.

## 5. Hệ thuần nhất luôn có không gian nghiệm

Hệ thuần nhất là:

\[
Ax=0.
\]

Nó luôn có nghiệm x bằng vectơ không. Toàn bộ nghiệm là hạt nhân:

\[
\ker A=\{x:Ax=0\}.
\]

Hạt nhân là không gian con vì tổng và bội vô hướng của các nghiệm vẫn cho ảnh 0.

Định lý hạng–số chiều hạt nhân cho:

\[
\boxed{\dim\ker A=n-r.}
\]

Trong RREF, r cột trụ tương ứng r biến được biểu diễn theo các biến còn lại. Có \(n-r\) biến tự do, và mỗi biến tự do tạo một tham số độc lập của nghiệm thuần nhất.

Nếu \(r=n\), hạt nhân chỉ có 0. Nếu \(r<n\), có những hướng khác 0 không làm thay đổi đầu ra Ax.

Đẳng thức dùng số cột n vì hạt nhân nằm trong không gian đầu vào \(\mathbb R^n\). Số hàng m không thay thế n trong công thức này.

## 6. Hệ không thuần nhất: một nghiệm riêng cộng hạt nhân

Giả sử hệ \(Ax=b\) có một nghiệm \(x_0\). Nếu h thuộc hạt nhân:

\[
A(x_0+h)=Ax_0+Ah=b.
\]

Ngược lại, nếu x cũng là nghiệm:

\[
A(x-x_0)=b-b=0,
\]

nên \(x-x_0\in\ker A\). Do đó:

\[
\boxed{\{x:Ax=b\}=x_0+\ker A.}
\]

Nếu \(h_1,\ldots,h_{n-r}\) là cơ sở hạt nhân:

\[
\boxed{x=x_0+t_1h_1+\cdots+t_{n-r}h_{n-r},
\qquad t_i\in\mathbb R.}
\]

Tập nghiệm là một **tập affine**, tức một không gian con được tịnh tiến. Nếu b khác 0, tập này không chứa vectơ không nên không phải không gian vectơ con theo các phép toán thông thường.

Khi không rỗng, số chiều affine của tập nghiệm là \(n-r\). Nếu hệ vô nghiệm, không được gọi n-r là số tham số của một tập nghiệm chưa tồn tại. N-r vẫn là số chiều hạt nhân, nhưng b không đạt được.

### 6.1. Ba khả năng trên số thực

| Điều kiện | Tập nghiệm |
|---|---|
| \(\operatorname{rank}[A\mid b]>r\) | Rỗng |
| \(\operatorname{rank}[A\mid b]=r=n\) | Một điểm, nghiệm duy nhất |
| \(\operatorname{rank}[A\mid b]=r<n\) | Tập affine \(n-r\) chiều, vô hạn nghiệm |

Số chiều 1 cho một đường affine; số chiều 2 cho một mặt phẳng affine theo nghĩa có thể nằm trong không gian nhiều chiều.

## 7. Ví dụ hoàn chỉnh: hệ 3 phương trình, 4 ẩn

Xét:

\[
A=\begin{pmatrix}
1&1&0&1\\
0&1&1&-1\\
1&2&1&0
\end{pmatrix},
\qquad b=\begin{pmatrix}b_1\\b_2\\b_3\end{pmatrix}.
\]

Hàng 3 của A bằng tổng hai hàng đầu. Trên ma trận bổ sung, thực hiện:

\[
R_3\leftarrow R_3-R_1-R_2.
\]

Đây có thể được thực hiện bằng hai phép cộng hàng sơ cấp liên tiếp. Sau đó lấy \(R_1\leftarrow R_1-R_2\), ta được:

\[
\left[\begin{array}{rrrr|r}
1&0&-1&2&b_1-b_2\\
0&1&1&-1&b_2\\
0&0&0&0&b_3-b_1-b_2
\end{array}\right].
\]

Phần hệ số có hai trụ, nên:

\[
\boxed{\operatorname{rank}A=2.}
\]

### 7.1. Điều kiện có nghiệm

Hàng cuối yêu cầu:

\[
\boxed{b_3=b_1+b_2.}
\]

Nếu không thỏa, hệ vô nghiệm và ma trận bổ sung có hạng 3. Nếu thỏa, ma trận bổ sung có hạng 2 và hệ có hai biến tự do.

### 7.2. Mô tả toàn bộ nghiệm khi nhất quán

Đặt \(x_3=s\), \(x_4=t\). Hai hàng trụ cho:

\[
x_1=b_1-b_2+s-2t,
\qquad x_2=b_2-s+t.
\]

Vậy:

\[
\boxed{
x=(b_1-b_2,b_2,0,0)
+s(1,-1,1,0)+t(-2,1,0,1).
}
\]

Hai hướng tham số độc lập vì tọa độ thứ ba và thứ tư lần lượt chọn riêng s và t. Chúng là cơ sở hạt nhân và cho:

\[
\dim\ker A=2=4-2.
\]

### 7.3. Hai vế phải cho hai tình trạng khác nhau

Với \(b=(4,1,5)\), điều kiện được thỏa. Có thể chọn nghiệm riêng \(x_0=(3,1,0,0)\), rồi cộng mọi tổ hợp của hai hướng hạt nhân.

Với \(b=(4,1,6)\), hàng cuối thành \(0=1\), nên không có nghiệm.

Ma trận hệ số và hạt nhân không đổi giữa hai tình huống. Chỉ đổi b đã làm tập nghiệm chuyển từ một mặt phẳng affine sang rỗng. Đây là lý do không thể phân loại hệ chỉ bằng hạng A mà bỏ qua vế phải.

## 8. Nhìn ví dụ qua không gian cột

Các cột của A là:

\[
a_1=(1,0,1),\quad a_2=(1,1,2),
\]

\[
a_3=(0,1,1)=a_2-a_1,
\]

\[
a_4=(1,-1,0)=2a_1-a_2.
\]

Hai cột đầu độc lập và sinh toàn ảnh. Mọi tổ hợp của chúng có tọa độ thứ ba bằng tổng hai tọa độ đầu, nên:

\[
\boxed{\operatorname{Col}(A)
=\{(u,v,w):w=u+v\}.}
\]

Điều kiện b thuộc mặt phẳng này chính là \(b_3=b_1+b_2\), khớp phép khử.

Hai cách nhìn bổ sung cho nhau:

- Khử hàng cho phương pháp tính và biến tự do.
- Không gian cột cho ý nghĩa hình học của việc có hoặc không có nghiệm.

Nghiệm x là một cách chọn trọng số của các cột để tạo b. Vì có quan hệ giữa các cột, các trọng số có thể thay đổi theo hai hướng hạt nhân mà tổng đầu ra vẫn giữ nguyên.

## 9. Đầy hạng hàng và đầy hạng cột cho những kết luận khác nhau

### 9.1. Đầy hạng cột

Nếu \(r=n\), hạt nhân bằng \(\{0\}\). Vì vậy mỗi b đạt được có đúng một nghiệm. Tuy nhiên, nếu \(m>n\), ảnh có thể nhỏ hơn toàn đối miền, nên không phải mọi b đều có nghiệm.

Ví dụ:

\[
A=\begin{pmatrix}1&0\\0&1\\1&1\end{pmatrix}
\]

có hạng cột 2. Hệ có nghiệm đúng khi \(b_3=b_1+b_2\); khi đó nghiệm duy nhất là \((b_1,b_2)\).

Với \(b=(2,-1,1)\), nghiệm duy nhất là \((2,-1)\). Với \(b=(2,-1,0)\), vô nghiệm. Đầy hạng cột bảo đảm **không có nhiều nghiệm**, không bảo đảm tồn tại cho mọi b.

### 9.2. Đầy hạng hàng

Nếu \(r=m\), không gian cột có chiều m trong \(\mathbb R^m\), nên bằng toàn đối miền. Mọi b đều có nghiệm.

Nhưng nếu \(n>m\), hạt nhân có chiều \(n-m>0\), nên mỗi b có vô hạn nghiệm trên số thực.

Ví dụ:

\[
A=\begin{pmatrix}1&0&1\\0&1&1\end{pmatrix}
\]

có hạng hàng 2. Với mọi \(b=(a,b')\), các nghiệm là:

\[
(a,b',0)+t(-1,-1,1).
\]

Đầy hạng hàng bảo đảm **có nghiệm cho mọi b**, không bảo đảm nghiệm duy nhất.

### 9.3. Ma trận vuông

Với A kích thước \(n\times n\), các tính chất tương đương:

\[
\boxed{
\operatorname{rank}A=n
\iff\ker A=\{0\}
\iff\operatorname{Col}(A)=\mathbb R^n
\iff A\text{ khả nghịch}.
}
\]

Khi đó mọi b có nghiệm duy nhất. Nếu A không đầy hạng, một số b có thể vô nghiệm; những b có nghiệm thì có vô hạn nghiệm. Đặc biệt b bằng 0 luôn có nghiệm, nên “ma trận suy biến làm hệ luôn vô nghiệm” là kết luận sai.

## 10. Những ràng buộc của vế phải qua hạt nhân bên trái

Trong không gian thực, xét y thỏa:

\[
A^{\mathsf T}y=0.
\]

Tương đương \(y^{\mathsf T}A=0\). Nếu \(Ax=b\), nhân bên trái với \(y^{\mathsf T}\) cho:

\[
y^{\mathsf T}b=y^{\mathsf T}Ax=0.
\]

Vì vậy mọi quan hệ tuyến tính giữa các hàng hệ số cũng phải được thỏa bởi các vế phải tương ứng.

Thực tế, một tiêu chuẩn tương đương của tính nhất quán là:

\[
\boxed{
Ax=b\text{ có nghiệm}
\iff y^{\mathsf T}b=0\text{ với mọi }y\in\ker A^{\mathsf T}.
}
\]

Lý do là không gian cột A chính là phần bù trực giao của \(\ker A^{\mathsf T}\). Mỗi cột đều trực giao với mọi y trong hạt nhân chuyển vị, và hai không gian có cùng số chiều r theo định lý hạng–số khuyết.

Trong ví dụ 3 hàng, 4 cột, y bằng \((-1,-1,1)\) cho:

\[
y^{\mathsf T}A=0,
\]

nên vế phải phải có \(-b_1-b_2+b_3=0\). Đây là cùng điều kiện đã tìm qua khử Gauss.

Hạt nhân A mô tả các hướng tự do của **nghiệm**; hạt nhân \(A^{\mathsf T}\) mô tả các ràng buộc tương thích của **vế phải**. Hai đối tượng nằm ở hai không gian khác nhau và không nên bị nhầm.

## 11. Hạng khi hệ số phụ thuộc tham số

Xét:

\[
A_t=\begin{pmatrix}1&1\\1&1+t\end{pmatrix}.
\]

Lấy hàng 2 trừ hàng 1:

\[
\begin{pmatrix}1&1\\0&t\end{pmatrix}.
\]

Do đó:

\[
\operatorname{rank}A_t=
\begin{cases}
2,&t\ne0,\\
1,&t=0.
\end{cases}
\]

Phải tách trường hợp t bằng 0 trước khi chia cho t. Nếu chia ngay, ta có thể làm mất chính trường hợp hạng giảm.

Với hệ:

\[
A_tx=\begin{pmatrix}2\\2+t\end{pmatrix},
\]

khi \(t\ne0\), nghiệm duy nhất là \((1,1)\). Khi t bằng 0, hai phương trình trùng nhau và chỉ còn điều kiện \(x_1+x_2=2\), tạo một đường nghiệm.

Nếu t rất nhỏ nhưng khác 0 trong toán học chính xác, hạng vẫn bằng 2. Trong tính toán dấu phẩy động, ma trận có thể gần thiếu hạng và nhạy với sai số dữ liệu. Việc dùng dung sai để xác định hạng gần đúng là một quyết định số học khác với phân loại hạng đại số theo t bằng hay khác 0.

## 12. Khi cần chọn một nghiệm hoặc tìm xấp xỉ

Hạng mô tả cấu trúc của bài toán đúng \(Ax=b\). Nó không tự quyết định tiêu chí chọn một nghiệm trong nhiều nghiệm.

Nếu hệ nhất quán nhưng thiếu hạng cột, có thể bổ sung một yêu cầu như chọn nghiệm có chuẩn nhỏ nhất. Tập nghiệm vẫn là \(x_0+\ker A\); tiêu chí bổ sung chọn một điểm trong tập đó. Với chuẩn Euclid, nghiệm chuẩn nhỏ nhất là nghiệm trực giao với hạt nhân và duy nhất.

Nếu hệ vô nghiệm, có thể xét bài toán khác:

\[
\min_x\|Ax-b\|^2.
\]

Đó là bình phương tối thiểu, không phải việc tìm một nghiệm chính xác của hệ không nhất quán. Vectơ đầu ra tối ưu là phép chiếu của b lên không gian cột A.

- Nếu A đầy hạng cột, hệ số x tối ưu là duy nhất.
- Nếu A thiếu hạng cột, vectơ đầu ra tối ưu vẫn duy nhất, nhưng có nhiều x tạo ra nó, khác nhau theo hạt nhân.

Phân biệt này rất quan trọng trong khớp mô hình: những hệ số khác nhau có thể cho cùng dự đoán khi biểu diễn có dư thừa. Không nên gọi sự không duy nhất của hệ số là nhiều phép chiếu gần nhất khác nhau.

## 13. Đếm nghiệm trên trường hữu hạn

Nếu thay số thực bằng trường hữu hạn \(\mathbb F_q\), một không gian k chiều có \(q^k\) vectơ. Với hệ nhất quán và hạng r:

\[
\boxed{\#\{x:Ax=b\}=q^{n-r}.}
\]

Vì một nghiệm riêng cộng hạt nhân tạo một tương ứng một-một giữa hạt nhân và tập nghiệm.

Hệ không nhất quán vẫn có 0 nghiệm. Hệ có r bằng n có đúng 1 nghiệm nếu nhất quán. Nếu r nhỏ hơn n, có nhiều nghiệm nhưng số lượng hữu hạn, khác kết luận vô hạn nghiệm trên \(\mathbb R\).

Ví dụ, trên \(\mathbb F_2\), hệ nhất quán có 8 ẩn và hạng 5 có \(2^3=8\) nghiệm. Khái niệm ba tham số tự do vẫn đúng, nhưng mỗi tham số chỉ có hai lựa chọn.

Vì vậy, khi phân loại nghiệm bằng hạng, nên tách phần kết luận đại số về số chiều khỏi phần kết luận số lượng phụ thuộc trường.

## 14. Quy trình phân tích một hệ

1. **Đọc kích thước và trường:** m phương trình, n ẩn, loại số học nào?
2. **Lập ma trận bổ sung** và thực hiện phép biến đổi hàng trên cả hệ số lẫn vế phải.
3. **Tính hạng A:** đếm trụ trong n cột hệ số.
4. **Kiểm tra tính nhất quán:** tìm hàng mâu thuẫn hoặc so sánh hạng bổ sung.
5. **Nếu có nghiệm, chọn biến tự do** và giải các biến trụ theo chúng.
6. **Viết một nghiệm riêng cộng các hướng hạt nhân.**
7. **Kiểm tra kết quả:** \(Ax_0=b\), \(Ah_i=0\), các hướng h độc lập và số lượng bằng n-r.
8. **Diễn giải đúng:** điểm, tập affine nhiều chiều, hoặc rỗng; chỉ thêm tiêu chí tối ưu khi bài toán yêu cầu.

Nếu cần cơ sở ảnh, lấy cột gốc theo chỉ số trụ. Nếu cần cơ sở không gian hàng, các hàng khác 0 của REF là một lựa chọn hợp lệ vì không gian hàng được bảo toàn.

Một kết quả đếm đúng số tham số chưa đủ chứng minh các hướng được viết đúng. Cần kiểm tra chúng nằm trong hạt nhân và sinh được toàn bộ phần tự do. Tương tự, một nghiệm riêng tính được không thay thế việc mô tả mọi nghiệm khi hạt nhân khác 0.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Dùng số phương trình như số điều kiện độc lập | Có thể có hàng dư thừa | Tính hạng hàng hoặc số trụ |
| Chỉ nhìn r để kết luận có nghiệm | b có thể nằm ngoài ảnh | So sánh hạng ma trận bổ sung |
| Coi n-r luôn là chiều của tập nghiệm | Hệ có thể vô nghiệm | Chỉ gán chiều affine sau khi xác nhận nhất quán |
| Coi đầy hạng cột là có nghiệm với mọi b | Bảo đảm duy nhất khi có, chưa bảo đảm đạt mọi đầu ra | Phân biệt đầy hàng và đầy cột |
| Coi đầy hạng hàng là nghiệm duy nhất | Có thể còn n-m biến tự do | Kiểm tra số cột và hạt nhân |
| Coi ma trận suy biến làm hệ luôn vô nghiệm | Hệ thuần nhất luôn có nghiệm | Phân loại theo cả A và b |
| Chọn cột đã biến đổi làm cơ sở cột gốc | Không gian cột có thể thay đổi | Dùng cột gốc tại vị trí trụ |
| Bỏ qua trường hợp tham số làm trụ bằng 0 | Phép chia có thể loại trường hợp hạng giảm | Tách trường hợp trước khi chia |
| Nhầm hạt nhân A với hạt nhân chuyển vị | Một bên mô tả tự do đầu vào, một bên ràng buộc vế phải | Kiểm tra kích thước các vectơ |
| Gọi nghiệm bình phương tối thiểu là nghiệm chính xác | Đã đổi bài toán khi b ngoài ảnh | Báo rõ mục tiêu xấp xỉ |

## 16. Bài tập tự kiểm tra

### Bài 1: Phân loại theo hai hạng

A có 5 cột, hạng 3. Nếu hạng ma trận bổ sung cũng bằng 3, trên số thực tập nghiệm có dạng gì? Nếu hạng bổ sung bằng 4 thì sao?

**Lời giải:** Trường hợp đầu có nghiệm và là tập affine \(5-3=2\) chiều. Trường hợp sau vô nghiệm.

### Bài 2: Đầy hạng cột

A có 7 hàng, 4 cột và hạng 4. Có thể kết luận mọi b trong \(\mathbb R^7\) có nghiệm duy nhất không?

**Lời giải:** Không. Với mỗi b thuộc không gian cột, nghiệm duy nhất. Ảnh chỉ có chiều 4 trong không gian 7 chiều nên có những b không đạt được.

### Bài 3: Đầy hạng hàng

A có 3 hàng, 6 cột và hạng 3. Mọi b có nghiệm không? Mỗi hệ nhất quán có bao nhiêu tham số tự do?

**Lời giải:** Mọi b trong \(\mathbb R^3\) đều có nghiệm vì đầy hạng hàng. Có \(6-3=3\) tham số tự do.

### Bài 4: Dùng công thức nghiệm ví dụ

Với ma trận 3 hàng, 4 cột trong bài và \(b=(4,1,5)\), hãy cho một nghiệm khác \((3,1,0,0)\).

**Lời giải:** Chọn s bằng 1, t bằng 0 cho nghiệm \((4,0,1,0)\). Nhân A cho kết quả \((4,1,5)\).

### Bài 5: Tập nghiệm có là không gian con không?

Nếu b khác 0 và \(Ax=b\) có nghiệm, tập nghiệm có thể là không gian vectơ con theo phép toán thông thường không?

**Lời giải:** Không, vì vectơ không không thỏa \(A0=b\). Tập nghiệm là một tịnh tiến của hạt nhân.

### Bài 6: Số nghiệm trên trường hữu hạn

Một hệ nhất quán trên \(\mathbb F_3\) có 4 ẩn và hạng 2. Có bao nhiêu nghiệm?

**Lời giải:** Có \(3^{4-2}=9\) nghiệm. Hai tham số tự do, mỗi tham số có ba lựa chọn.

## 17. Các điểm cần ghi nhớ

Hạng là số chiều không gian cột, cũng bằng số chiều không gian hàng và số trụ sau khử. Nó đếm những hướng hoặc ràng buộc độc lập, không chỉ số hàng hay số cột được viết ra.

Hệ \(Ax=b\) có nghiệm đúng khi b thuộc ảnh A, tương đương hạng ma trận bổ sung bằng hạng A. Nếu có nghiệm, toàn bộ nghiệm là một nghiệm riêng cộng hạt nhân, với n trừ hạng tham số tự do.

Đầy hạng hàng bảo đảm mọi vế phải đạt được; đầy hạng cột bảo đảm mỗi vế phải đạt được chỉ có một nghiệm. Giữ rõ hai vai trò và kiểm tra tính nhất quán trước khi đếm tham số giúp mô tả đúng cấu trúc của mọi hệ tuyến tính hữu hạn.