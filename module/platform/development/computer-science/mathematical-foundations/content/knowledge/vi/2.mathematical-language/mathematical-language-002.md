# Các tập số tự nhiên, số nguyên, hữu tỉ, thực và phức

## 1. Vì sao cần phân biệt các tập số?

Một biến được gọi là “số” vẫn chưa cung cấp đủ thông tin để suy luận. Số lượng phần tử của một tập hữu hạn không thể âm; hiệu giữa hai số lượng có thể âm; tỉ lệ giữa hai số nguyên có thể không nguyên; khoảng cách hình học có thể vô tỉ. Nếu mở rộng sang phương trình như \(x^2+1=0\), số thực còn chưa đủ.

Các tập số xác định những giá trị nào được phép xuất hiện và những phép toán nào có thể thực hiện mà vẫn ở trong miền đang xét. Điều này ảnh hưởng trực tiếp đến:

- Miền đầu vào và đầu ra của hàm.
- Tính đúng sai của một phát biểu có lượng từ.
- Khả năng tồn tại nghiệm của phương trình.
- Điều kiện của phép chia, căn bậc hai và phép so sánh.
- Cách lựa chọn biểu diễn trong chương trình.

Trong chương **Ngôn ngữ toán học** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, năm tập số này cung cấp miền nền cho các biểu thức, định nghĩa, chứng minh và phân tích thuật toán.

Quan hệ bao hàm sẽ dùng trong bài là:

\[
\mathbb{N}_0\subsetneq\mathbb{Z}
\subsetneq\mathbb{Q}
\subsetneq\mathbb{R}
\subsetneq\mathbb{C}.
\]

Ký hiệu \(A\subsetneq B\) nghĩa là mọi phần tử của \(A\) đều thuộc \(B\), nhưng \(B\) còn có phần tử không thuộc \(A\).

## 2. Số tự nhiên: đếm và mô tả kích thước hữu hạn

### 2.1. Cần công bố quy ước về số 0

Có hai quy ước thường gặp cho ký hiệu \(\mathbb{N}\): một quy ước bắt đầu từ 0, quy ước khác bắt đầu từ 1. Khi đọc tài liệu, phải kiểm tra quy ước thay vì tự mặc định.

Bài này dùng ký hiệu rõ ràng:

\[
\mathbb{N}_0=\{0,1,2,3,\ldots\},
\]

\[
\mathbb{N}_{>0}=\{1,2,3,\ldots\}.
\]

Như vậy, \(0\in\mathbb{N}_0\) nhưng \(0\notin\mathbb{N}_{>0}\).

### 2.2. Những đại lượng phù hợp với số tự nhiên

Ví dụ trong khoa học máy tính:

- Số phần tử của một tập hữu hạn.
- Độ dài một dãy hữu hạn.
- Số lần một vòng lặp đã chạy.
- Số cạnh của một đồ thị hữu hạn.

Một dãy rỗng có độ dài 0. Vì thế, nếu mô hình cho phép dãy rỗng, miền độ dài tự nhiên là \(\mathbb{N}_0\).

Với dãy độ dài \(n\), tập chỉ số theo quy ước bắt đầu từ 0 là:

\[
\{i\in\mathbb{Z}:0\le i<n\}.
\]

Nếu \(n=0\), tập chỉ số này rỗng. Có độ dài bằng 0 không có nghĩa tồn tại phần tử ở chỉ số 0.

### 2.3. Phép cộng và nhân giữ ta trong số tự nhiên

Nếu \(a,b\in\mathbb{N}_0\), thì:

\[
a+b\in\mathbb{N}_0,
\qquad
ab\in\mathbb{N}_0.
\]

Ta nói \(\mathbb{N}_0\) **đóng** với phép cộng và phép nhân.

Nhưng phép trừ và chia không luôn ở lại miền:

\[
2-5=-3\notin\mathbb{N}_0,
\]

\[
1/2\notin\mathbb{N}_0.
\]

Khi yêu cầu một phép toán phải luôn có kết quả trong miền, sự thiếu đóng là lý do để mở rộng tập số hoặc đặt thêm điều kiện.

## 3. Số nguyên: biểu diễn hai phía của mốc 0

### 3.1. Định nghĩa và ý nghĩa

Tập số nguyên gồm số nguyên âm, số 0 và số nguyên dương:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}.
\]

Mỗi số tự nhiên đều là số nguyên. Số \(-1\) là ví dụ cho thấy số nguyên có thêm phần tử ngoài \(\mathbb{N}_0\).

Số nguyên phù hợp để mô hình hóa:

- Mức thay đổi tồn kho: tăng 5 hoặc giảm 3.
- Độ lệch vị trí so với một mốc.
- Chênh lệch giữa hai số lượng.
- Các giá trị trong quan hệ chia hết và đồng dư.

Một tổng số lượng thực tế có thể bị yêu cầu không âm, trong khi biến động của số lượng đó được phép âm. Hai đại lượng liên quan nhưng có miền khác nhau.

### 3.2. Phép trừ không còn đưa ra ngoài miền

Với mọi \(a,b\in\mathbb{Z}\):

\[
a+b\in\mathbb{Z},
\quad a-b\in\mathbb{Z},
\quad ab\in\mathbb{Z}.
\]

Tuy nhiên:

\[
1/2\notin\mathbb{Z}.
\]

Để nói phép chia “có kết quả nguyên”, phải đặt điều kiện. Nếu \(b\ne0\), phát biểu \(b\mid a\), đọc là “\(b\) chia hết \(a\)”, nghĩa là tồn tại \(k\in\mathbb{Z}\) sao cho:

\[
a=bk.
\]

Ví dụ \(3\mid12\), nhưng \(3\nmid10\).

### 3.3. Phép chia có dư là một phép toán khác

Với \(a\in\mathbb{Z}\), \(b\in\mathbb{N}_{>0}\), tồn tại duy nhất các số nguyên \(q,r\) sao cho:

\[
a=bq+r,\qquad 0\le r<b.
\]

Chẳng hạn:

\[
10=3\cdot3+1.
\]

Đó là thương nguyên và phần dư theo điều kiện đã nêu. Nó không có nghĩa giá trị hữu tỉ \(10/3\) bằng 3.

Trong lập trình, toán tử chia nguyên và phần dư có thể dùng quy tắc riêng với số âm. Khi chuyển mô hình toán học thành mã, cần đối chiếu quy tắc của ngôn ngữ với định nghĩa đang dùng.

## 4. Số hữu tỉ: tỉ số của hai số nguyên

### 4.1. Định nghĩa

Tập số hữu tỉ là:

\[
\mathbb{Q}
=\left\{\frac{a}{b}:a,b\in\mathbb{Z},\ b\ne0\right\}.
\]

Các ví dụ:

\[
\frac12,\quad -\frac73,\quad 0,\quad 5.
\]

Số nguyên cũng là số hữu tỉ vì:

\[
k=\frac{k}{1}\qquad(k\in\mathbb{Z}).
\]

“Hữu tỉ” không có nghĩa là “có phần thập phân”. Số 5 vừa là số tự nhiên, số nguyên, số hữu tỉ, số thực và số phức qua các phép nhúng thông thường.

### 4.2. Giá trị và cách viết phân số là hai việc khác nhau

Ta có:

\[
\frac12=\frac24=\frac{50}{100}.
\]

Ba cách viết biểu diễn cùng một số hữu tỉ. Nói chung, với \(b,d\ne0\):

\[
\frac ab=\frac cd\iff ad=bc.
\]

Nếu cài đặt phân số bằng cặp `(tử, mẫu)`, hai cặp khác nhau có thể biểu diễn cùng giá trị. Một cách tạo dạng chuẩn là dùng mẫu dương và rút gọn tử, mẫu theo ước chung lớn nhất. Khi so sánh bằng tích chéo trong máy tính, còn phải xét giới hạn kiểu số của các tích trung gian.

### 4.3. Phép toán và điều kiện chia

Tập \(\mathbb{Q}\) đóng với cộng, trừ, nhân và chia cho một số hữu tỉ khác 0.

Ví dụ:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd},
\]

với \(b,d\ne0\). Mẫu mới \(bd\ne0\), nên kết quả vẫn hữu tỉ.

Với phép chia:

\[
\frac ab\div\frac cd=\frac{ad}{bc},
\]

ngoài \(b,d\ne0\), cần \(c\ne0\) để số chia khác 0.

Không có số hữu tỉ nào là kết quả hợp lệ của \(1/0\). Việc mở rộng từ số nguyên sang số hữu tỉ không làm phép chia cho 0 trở nên có nghĩa.

### 4.4. Liên hệ với biểu diễn thập phân

Một số hữu tỉ có biểu diễn thập phân hữu hạn hoặc cuối cùng tuần hoàn:

\[
\frac18=0{,}125,
\]

\[
\frac13=0{,}333\ldots,
\]

\[
\frac16=0{,}1666\ldots.
\]

Ngược lại, một số có biểu diễn thập phân hữu hạn hoặc cuối cùng tuần hoàn là số hữu tỉ.

Một chuỗi thập phân đang được hiển thị hữu hạn trên màn hình không chứng minh giá trị gốc là hữu tỉ. Chẳng hạn màn hình có thể chỉ hiển thị một phần gần đúng của \(\sqrt2\).

### 4.5. Không có “số hữu tỉ kế tiếp”

Giữa hai số hữu tỉ khác nhau \(a<b\), số:

\[
m=\frac{a+b}{2}
\]

vẫn hữu tỉ và thỏa \(a<m<b\). Vì thế không có số hữu tỉ nhỏ nhất lớn hơn \(a\).

Điều này khác số nguyên: số nguyên nhỏ nhất lớn hơn \(k\) là \(k+1\). Khi một thuật toán dùng ý tưởng “chuyển sang giá trị kế tiếp”, cần xác định miền là rời rạc như số nguyên hay có tính chất dày đặc như số hữu tỉ.

## 5. Số thực: bao gồm hữu tỉ và vô tỉ

### 5.1. Số hữu tỉ chưa mô tả hết độ dài hình học

Một hình vuông cạnh 1 có đường chéo \(d\) thỏa:

\[
d^2=1^2+1^2=2.
\]

Độ dài dương đó là \(\sqrt2\). Nó không phải số hữu tỉ.

Tập số thực \(\mathbb{R}\) chứa mọi số hữu tỉ và các số vô tỉ, có thể hình dung qua các điểm trên trục số thực. Về cấu trúc toán học, số thực có tính đầy đủ; tính chất này phân biệt nó với số hữu tỉ và cho phép diễn đạt chính xác các quá trình giới hạn. Việc xây dựng hình thức \(\mathbb{R}\) nằm ngoài phạm vi bài mở đầu này.

Một số thực không thuộc \(\mathbb{Q}\) được gọi là **số vô tỉ**:

\[
\mathbb{R}\setminus\mathbb{Q}.
\]

Ví dụ: \(\sqrt2\), \(\pi\). Biểu diễn thập phân của một số vô tỉ không hữu hạn và không cuối cùng tuần hoàn.

### 5.2. Vì sao \(\sqrt2\) không hữu tỉ?

Giả sử ngược lại rằng:

\[
\sqrt2=\frac ab,
\]

với \(a,b\) là các số nguyên dương không có ước chung lớn hơn 1.

Bình phương hai vế:

\[
a^2=2b^2.
\]

Vậy \(a^2\) chẵn, suy ra \(a\) chẵn. Bước suy ra này dựa vào việc bình phương của một số lẻ \(2k+1\) vẫn lẻ.

Viết \(a=2c\), ta có:

\[
4c^2=2b^2\Rightarrow b^2=2c^2.
\]

Do đó \(b\) cũng chẵn. Vậy \(a,b\) có ước chung là 2, mâu thuẫn với cách chọn phân số đã rút gọn.

Suy ra \(\sqrt2\notin\mathbb{Q}\). Đây cũng là một nhân chứng cho bao hàm chặt \(\mathbb{Q}\subsetneq\mathbb{R}\).

### 5.3. Phép toán và thứ tự

Số thực đóng với cộng, trừ, nhân và chia cho số khác 0. Chúng có thứ tự tương thích với các phép toán, chẳng hạn:

\[
a<b\Rightarrow a+c<b+c,
\]

và nếu \(c>0\):

\[
a<b\Rightarrow ac<bc.
\]

Nếu nhân với số âm, chiều bất đẳng thức đổi. Những điều kiện như \(c>0\) là phần của phát biểu, không thể bỏ qua.

Không phải phép lấy căn nào cũng có kết quả thực. Với mọi \(x\in\mathbb{R}\), ta có \(x^2\ge0\), nên phương trình:

\[
x^2=-1
\]

không có nghiệm thực.

### 5.4. Số thực không đồng nhất với `double`

Trong phân tích toán học, một biến \(x\in\mathbb{R}\) có thể là một số thực bất kỳ. Một giá trị `double` chỉ biểu diễn được một tập hữu hạn các giá trị theo quy tắc dấu phẩy động.

Đặc biệt:

- Không phải số hữu tỉ nào cũng được biểu diễn chính xác bằng `double`.
- Một phần thập phân hữu hạn như \(0{,}1\) có thể không hữu hạn trong cơ số hai.
- Kết quả tính toán có thể bị làm tròn.

Vì vậy, một chứng minh trên \(\mathbb{R}\) cần thêm lập luận về sai số và điều kiện biểu diễn khi chuyển sang số dấu phẩy động.

## 6. Số phức: thêm một chiều để mở rộng phép toán

### 6.1. Dạng tổng quát

Số phức có dạng:

\[
z=a+bi,
\qquad a,b\in\mathbb{R},
\qquad i^2=-1.
\]

Tập số phức là:

\[
\mathbb{C}=\{a+bi:a,b\in\mathbb{R}\}.
\]

Trong đó:

- \(a\) là phần thực, ký hiệu \(\operatorname{Re}(z)\).
- \(b\) là phần ảo, ký hiệu \(\operatorname{Im}(z)\).

Phần ảo của \(3+2i\) là số thực 2, còn số hạng ảo là \(2i\).

Mỗi số thực \(a\) được xem là số phức \(a+0i\). Vì thế \(\mathbb{R}\) được nhúng tự nhiên vào \(\mathbb{C}\). Khi viết chuỗi bao hàm giữa các tập số, ta dùng sự đồng nhất thông thường này.

### 6.2. Bình đẳng và các phép toán

Hai số phức bằng nhau khi và chỉ khi phần thực bằng nhau và phần ảo bằng nhau:

\[
a+bi=c+di\iff a=c\land b=d.
\]

Phép cộng:

\[
(a+bi)+(c+di)=(a+c)+(b+d)i.
\]

Phép nhân dùng \(i^2=-1\):

\[
(a+bi)(c+di)=(ac-bd)+(ad+bc)i.
\]

Ví dụ:

\[
(1+2i)(3-i)
=3-i+6i-2i^2
=5+5i.
\]

Số phức liên hợp của \(z=a+bi\) là:

\[
\overline z=a-bi.
\]

Ta có:

\[
z\overline z=a^2+b^2.
\]

Nếu \(z\ne0\), tức \(a,b\) không đồng thời bằng 0, thì:

\[
\frac1z=\frac{a-bi}{a^2+b^2}.
\]

Nhờ đó, phép chia cho một số phức khác 0 vẫn cho một số phức. Phép chia cho 0 vẫn không được định nghĩa.

### 6.3. Mặt phẳng phức và môđun

Có thể biểu diễn \(z=a+bi\) bằng điểm \((a,b)\): trục ngang là phần thực, trục dọc là phần ảo.

```text
          Trục ảo
             ^
             |          • 3 + 2i
           2 |          |
             |          |
-------------+----------+--------> Trục thực
             0          3
```

Môđun của số phức là khoảng cách từ điểm đó đến gốc tọa độ:

\[
|z|=\sqrt{a^2+b^2}.
\]

Ví dụ \(|3+4i|=5\).

Môđun là số thực không âm. Hai số phức khác nhau có thể có cùng môđun, chẳng hạn \(i\) và \(-i\) đều có môđun 1.

### 6.4. Không có thứ tự tương thích như trên số thực

Không thể trang bị cho \(\mathbb{C}\) một thứ tự toàn phần tương thích với phép cộng và phép nhân theo các quy tắc của một trường có thứ tự như \(\mathbb{R}\).

Một lý do là trong một trường có thứ tự, bình phương của một phần tử khác 0 phải dương. Nhưng \(i\ne0\) và:

\[
i^2=-1,
\]

trong khi \(-1<0\) theo thứ tự số thực cần được giữ lại.

Ta vẫn có thể tự đặt một thứ tự phục vụ lưu trữ, như so sánh phần thực trước rồi phần ảo. Đó là quy ước sắp xếp, không phải một thứ tự có đầy đủ các tính chất đại số của thứ tự số thực. So sánh môđun cũng không phân biệt được mọi số phức.

### 6.5. Phương trình cần thêm miền số

Phương trình:

\[
x^2+1=0
\]

không có nghiệm trong \(\mathbb{R}\), nhưng có hai nghiệm trong \(\mathbb{C}\):

\[
x=i\quad\text{hoặc}\quad x=-i.
\]

Tương tự, \(x^2=-4\) có hai nghiệm \(\pm2i\). Khi viết ký hiệu căn bậc hai trong số phức, còn cần quy ước lựa chọn giá trị nếu muốn dùng nó như một hàm đơn trị. Liệt kê nghiệm của phương trình tránh nhầm rằng phương trình chỉ có một nghiệm.

## 7. Quan hệ bao hàm và phân loại giá trị

### 7.1. Vì sao mỗi bao hàm đều chặt?

| Bao hàm | Vì sao có bao hàm? | Phần tử cho thấy hai tập không bằng nhau |
| --- | --- | --- |
| \(\mathbb{N}_0\subsetneq\mathbb{Z}\) | Mỗi số nguyên không âm đều là số nguyên | \(-1\in\mathbb{Z}\setminus\mathbb{N}_0\) |
| \(\mathbb{Z}\subsetneq\mathbb{Q}\) | Viết \(k=k/1\) | \(1/2\in\mathbb{Q}\setminus\mathbb{Z}\) |
| \(\mathbb{Q}\subsetneq\mathbb{R}\) | Số thực bao gồm số hữu tỉ | \(\sqrt2\in\mathbb{R}\setminus\mathbb{Q}\) |
| \(\mathbb{R}\subsetneq\mathbb{C}\) | Viết \(a=a+0i\) | \(i\in\mathbb{C}\setminus\mathbb{R}\) |

Một số có thể thuộc nhiều tập cùng lúc. Các tên “nguyên”, “hữu tỉ”, “thực” không phải những nhãn loại trừ nhau.

### 7.2. Xét giá trị, không chỉ hình thức viết

| Giá trị | Tập nhỏ nhất trong chuỗi đang học | Các tập lớn hơn cũng chứa nó |
| --- | --- | --- |
| \(0\) | \(\mathbb{N}_0\) | \(\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) |
| \(6/3=2\) | \(\mathbb{N}_0\) | \(\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) |
| \(-5\) | \(\mathbb{Z}\) | \(\mathbb{Q},\mathbb{R},\mathbb{C}\) |
| \(0{,}25=1/4\) | \(\mathbb{Q}\) | \(\mathbb{R},\mathbb{C}\) |
| \(\sqrt9=3\) | \(\mathbb{N}_0\) | \(\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) |
| \(\sqrt2\) | \(\mathbb{R}\) | \(\mathbb{C}\) |
| \(2-3i\) | \(\mathbb{C}\) | Không có tập lớn hơn trong chuỗi này |

Viết `3.0` trong một biểu thức toán học vẫn có thể chỉ đúng giá trị 3, nên giá trị đó là số nguyên. Trong mã nguồn, `3.0` có thể được gán một kiểu dấu phẩy động theo quy tắc ngôn ngữ. Phân loại số toán học và phân loại kiểu biểu diễn là hai việc khác nhau.

## 8. Bảng tính đóng của các phép toán cơ bản

Một tập \(S\) đóng với phép toán hai ngôi nếu thực hiện phép toán trên mọi cặp phần tử của \(S\) đều cho kết quả thuộc \(S\).

| Tập số | Cộng | Trừ | Nhân | Chia cho phần tử khác 0 |
| --- | --- | --- | --- | --- |
| \(\mathbb{N}_0\) | Có | Không | Có | Không |
| \(\mathbb{Z}\) | Có | Có | Có | Không |
| \(\mathbb{Q}\) | Có | Có | Có | Có |
| \(\mathbb{R}\) | Có | Có | Có | Có |
| \(\mathbb{C}\) | Có | Có | Có | Có |

“Không đóng” không có nghĩa mọi lần thực hiện đều ra ngoài tập. Ví dụ \(6/3=2\) vẫn là số nguyên; chỉ cần \(1/2\notin\mathbb{Z}\) là đủ để chứng minh số nguyên không đóng với phép chia.

Không nên mở rộng bảng này thành khẳng định rằng mọi biểu thức đều hợp lệ. Cả \(\mathbb{Q}\), \(\mathbb{R}\) và \(\mathbb{C}\) đều không cho phép chia cho 0. Các phép toán khác như logarit và căn còn có điều kiện miền riêng.

## 9. Lựa chọn miền số cho một bài toán máy tính

### 9.1. Số lượng công việc

Nếu một hàng đợi có \(n\) công việc thì \(n\in\mathbb{N}_0\). Một thao tác lấy bớt \(k\) công việc chỉ giữ số lượng hợp lệ khi \(0\le k\le n\).

Chọn miền số giúp thấy ngay cần có điều kiện trước phép trừ; dùng một kiểu số nguyên cho phép giá trị âm không tự làm số lượng âm trở nên có nghĩa.

### 9.2. Trung bình của dữ liệu nguyên

Với \(n>0\) và \(x_1,\ldots,x_n\in\mathbb{Z}\):

\[
\mu=\frac{x_1+\cdots+x_n}{n}\in\mathbb{Q}.
\]

Trung bình không nhất thiết nguyên. Chẳng hạn trung bình của 1 và 2 là \(3/2\). Nếu chương trình trả một số nguyên, hợp đồng phải quy định đang làm tròn, cắt phần lẻ hay yêu cầu kết quả nguyên trong những trường hợp đặc biệt.

Nếu \(n=0\), công thức không xác định. Có thể không cho phép đầu vào rỗng hoặc cần một kiểu kết quả biểu diễn trường hợp không có trung bình.

### 9.3. Khoảng cách và hình học

Với hai điểm có tọa độ nguyên, khoảng cách Euclid vẫn có thể vô tỉ:

\[
\operatorname{dist}((0,0),(1,1))=\sqrt2.
\]

Vì thế “đầu vào nguyên” không có nghĩa “đầu ra nguyên”. Nếu bài toán chỉ cần so sánh khoảng cách, đôi khi có thể so sánh bình phương khoảng cách để giữ phép tính trong số nguyên hoặc hữu tỉ. Cách biến đổi đó cần kiểm tra các đại lượng đều không âm và các phép toán cài đặt không tràn.

### 9.4. Phân tích thuật toán

Kích thước đầu vào \(n\) thường thuộc \(\mathbb{N}_0\), còn một hàm chặn chi phí như \(n\log_2 n\) có thể dùng giá trị thực và chỉ xác định theo công thức này khi \(n>0\).

Số thao tác thực tế là số nguyên, nhưng dùng một hàm thực để mô tả tốc độ tăng trưởng vẫn có ý nghĩa. Miền của tham số, miền của số đo thực tế và miền của hàm chặn cần được phân biệt.

### 9.5. Tín hiệu và số phức

Trong các mô hình về dao động, tín hiệu hoặc biến đổi tần số, một cặp phần thực và phần ảo có thể biểu diễn thông tin thuận tiện hơn một số thực đơn lẻ. Khi cài đặt, mỗi thành phần vẫn cần một kiểu số cụ thể và mô hình sai số tương ứng.

Việc dùng số phức không làm mất các vấn đề về giới hạn bộ nhớ hoặc làm tròn. Nó thay đổi cấu trúc toán học được mô hình hóa.

## 10. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| Số hữu tỉ là số không nguyên | Mọi số nguyên đều hữu tỉ vì \(k=k/1\) |
| Có dấu căn thì chắc chắn vô tỉ | \(\sqrt9=3\), còn \(\sqrt2\) vô tỉ |
| Có dấu phẩy thập phân thì không phải số nguyên | Giá trị \(3{,}0\) bằng 3; cần phân biệt giá trị toán học với kiểu trong mã |
| Số thập phân vô hạn đều vô tỉ | Thập phân cuối cùng tuần hoàn biểu diễn số hữu tỉ |
| Mở rộng lên số phức cho phép chia cho 0 | Phép chia cho 0 vẫn không được định nghĩa |
| Số thực và số phức có cùng cách so sánh lớn nhỏ | Không có thứ tự trường tương thích trên \(\mathbb{C}\) như trên \(\mathbb{R}\) |
| `int` chính là toàn bộ \(\mathbb{Z}\) | `int` chỉ biểu diễn hữu hạn số nguyên |
| `double` chính là toàn bộ \(\mathbb{R}\) | `double` có hữu hạn trạng thái và dùng quy tắc gần đúng |

## 11. Tự kiểm tra

### Câu 1

Phân loại \(-8\), \(12/4\), \(2/7\), \(\sqrt5\), \(4+0i\), \(1+i\) theo tập nhỏ nhất trong chuỗi \(\mathbb{N}_0,\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\).

**Gợi ý trả lời:** Lần lượt là \(\mathbb{Z}\), \(\mathbb{N}_0\), \(\mathbb{Q}\), \(\mathbb{R}\), \(\mathbb{N}_0\), \(\mathbb{C}\). Ở đây dùng sự đồng nhất \(4+0i=4\).

### Câu 2

Cho hai số nguyên \(a,b\) với \(b\ne0\). Có thể luôn kết luận \(a/b\in\mathbb{Z}\) không?

**Gợi ý trả lời:** Không; chọn \(a=1,b=2\). Luôn có \(a/b\in\mathbb{Q}\). Muốn kết quả nguyên cần thêm điều kiện \(b\mid a\).

### Câu 3

Phương trình \(2x=1\) có nghiệm trong những tập nào của bài?

**Gợi ý trả lời:** Không có nghiệm trong \(\mathbb{N}_0\) hoặc \(\mathbb{Z}\). Có nghiệm \(x=1/2\) trong \(\mathbb{Q}\), \(\mathbb{R}\) và \(\mathbb{C}\).

### Câu 4

Phương trình \(x^2=2\) có nghiệm hữu tỉ không? Có nghiệm thực không?

**Gợi ý trả lời:** Không có nghiệm hữu tỉ. Có hai nghiệm thực \(x=\pm\sqrt2\), cũng là hai nghiệm phức.

### Câu 5

Tính \((2+i)+(1-3i)\) và \((2+i)(1-3i)\).

**Gợi ý trả lời:** Tổng là \(3-2i\); tích là \(5-5i\).

### Câu 6

Vì sao số lượng phần tử thuộc \(\mathbb{N}_0\), nhưng hiệu giữa hai số lượng nên được xét trong \(\mathbb{Z}\) nếu chưa biết bên nào lớn hơn?

**Gợi ý trả lời:** Số lượng không âm, còn hiệu có thể âm. Ví dụ 3 phần tử trừ 5 phần tử cho độ chênh lệch \(-2\).

### Câu 7

Một thuật toán nhận tọa độ nguyên rồi trả về khoảng cách. Chỉ vì đầu vào nguyên, có thể dùng phép chia nguyên và căn nguyên cho mọi đầu ra không?

**Gợi ý trả lời:** Không. Khoảng cách có thể vô tỉ. Cần xác định đầu ra là giá trị chính xác trong một biểu diễn phù hợp hay giá trị gần đúng có yêu cầu sai số.

Khi viết một biểu thức hoặc phát biểu mới, hãy ghi rõ miền số trước khi suy luận. Miền xác định những giá trị được phép xét, các tính chất đại số có thể sử dụng và những điều kiện phải giữ khi chuyển lập luận sang chương trình.