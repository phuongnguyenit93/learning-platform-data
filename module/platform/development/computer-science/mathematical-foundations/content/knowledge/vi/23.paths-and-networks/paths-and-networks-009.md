# Mạng luồng, sức chứa và điều kiện bảo toàn luồng

Mạng luồng mô tả cách một đại lượng được chuyển từ nguồn đến đích qua các tuyến có giới hạn. Đại lượng đó có thể là nước trong đường ống, dữ liệu qua liên kết mạng, hàng hóa qua hệ thống vận tải hoặc công việc qua các công đoạn. Mỗi cung có một **sức chứa** cho biết lượng tối đa có thể chuyển qua cung; tại các nút trung gian, lượng đi vào phải bằng lượng đi ra.

Ba thành phần tạo nên mô hình luồng là cấu trúc mạng có hướng, giới hạn sức chứa và điều kiện bảo toàn. Khi hiểu đúng ba thành phần này, ta có thể xác định một phương án luồng có hợp lệ hay không, tính tổng lượng chuyển từ nguồn đến đích và suy ra các giới hạn của hệ thống.

Bài học thuộc chương **Đường đi và mạng** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Mô hình hóa một hệ thống chuyển lượng bằng mạng có hướng với nguồn và đích.
- Xác định sức chứa của cung và phân biệt sức chứa với lượng luồng thực tế.
- Phát biểu các ràng buộc không âm và giới hạn sức chứa.
- Viết điều kiện bảo toàn luồng tại nút trung gian.
- Tính giá trị luồng bằng lượng ra ròng tại nguồn hoặc lượng vào ròng tại đích.
- Kiểm tra một phương án luồng có thỏa tất cả ràng buộc hay không.
- Giải thích vai trò của lát cắt và cận trên do sức chứa tạo ra.
- Nhận biết cạnh song song, cung ngược chiều và quy ước khi biểu diễn mạng.
- Áp dụng mô hình vào vận tải, truyền dữ liệu, phân phối và lập lịch.

## 1. Mạng luồng là gì?

Một **mạng luồng** (flow network) là đồ thị có hướng có sức chứa trên mỗi cung, cùng với một đỉnh nguồn và một đỉnh đích được chỉ định.

Ta ký hiệu mạng:

\[
N=(G,c,s,t),
\]

trong đó:

- \(G=(V,E)\) là đồ thị có hướng.
- \(V\) là tập đỉnh.
- \(E\) là tập cung có hướng.
- \(c:E\to\mathbb{R}_{\geq0}\) gán sức chứa cho mỗi cung.
- \(s\in V\) là **nguồn** (source).
- \(t\in V\) là **đích** hoặc **hố thu** (sink), với \(s\ne t\).

Một cung \(e=(u,v)\) đi từ đỉnh \(u\) đến đỉnh \(v\). Hướng của cung cho biết luồng được phép chuyển theo hướng nào trong mô hình ban đầu.

Sức chứa \(c(u,v)\) là lượng tối đa được phép chuyển qua cung từ \(u\) đến \(v\) trong một đơn vị thời gian hoặc trong một khoảng vận hành đã chọn. Đơn vị phải thống nhất trên toàn mạng, chẳng hạn lít mỗi phút, gói dữ liệu mỗi giây hoặc tấn mỗi ngày.

### 1.1. Nguồn và đích

Nguồn \(s\) là nơi đại lượng được đưa vào mạng. Đích \(t\) là nơi đại lượng được thu nhận.

Các đỉnh khác \(s,t\) được gọi là **đỉnh trung gian**. Chúng chuyển tiếp luồng qua mạng.

Ví dụ:

~~~text
       7
  s ------> a
  |          \
5 |           \ 4
  v            v
  b ----------> t
        8
~~~

Trong hình, \(s\) là nguồn, \(t\) là đích, còn \(a,b\) là các đỉnh trung gian. Các số trên cung biểu diễn sức chứa. Hình này chỉ minh họa cấu trúc; một phương án luồng cụ thể còn phải chỉ rõ lượng thực sự đi qua từng cung.

### 1.2. Vì sao mạng phải có hướng?

Luồng mô tả lượng chuyển từ đầu này sang đầu kia. Trong nhiều hệ thống, hướng chuyển có ý nghĩa:

- Nước chảy qua van theo hướng lắp đặt.
- Gói tin được định tuyến từ bộ định tuyến này sang bộ định tuyến khác.
- Hàng hóa được vận chuyển từ kho đến trung tâm phân phối.
- Công việc đi qua các công đoạn theo thứ tự.

Nếu một liên kết vật lý cho phép chuyển theo cả hai hướng, có thể mô hình hóa bằng hai cung ngược chiều. Hai cung này có sức chứa riêng và lượng luồng riêng.

### 1.3. Sức chứa không phải là luồng

Cần phân biệt hai đại lượng:

- **Sức chứa** \(c(e)\): giới hạn tối đa mà cung cho phép.
- **Luồng** \(f(e)\): lượng hiện được chuyển qua cung.

Ví dụ, một cung có sức chứa 10 đơn vị có thể đang chuyển 0, 4 hoặc 10 đơn vị. Điều kiện hợp lệ là luồng không âm và không vượt quá sức chứa.

Sức chứa là thuộc tính của mạng; luồng là phương án vận hành trên mạng.

## 2. Hàm luồng và ràng buộc sức chứa

Một **luồng** là hàm:

\[
f:E\to\mathbb{R}_{\geq0},
\]

gán cho mỗi cung \(e\) một lượng luồng \(f(e)\).

Với mọi cung \(e\in E\), luồng phải thỏa:

\[
\boxed{0\leq f(e)\leq c(e).}
\]

Hai bất đẳng thức có ý nghĩa:

1. \(f(e)\geq0\): luồng không đi ngược hướng cung trong biến luồng gốc.
2. \(f(e)\leq c(e)\): luồng không vượt sức chứa của cung.

Một luồng thỏa tất cả các ràng buộc sức chứa vẫn chưa chắc là luồng hợp lệ toàn mạng. Ta còn phải kiểm tra điều kiện bảo toàn tại các đỉnh trung gian.

### 2.1. Luồng có thể là số thực hay số nguyên

Nếu đại lượng có thể chia nhỏ, chẳng hạn nước hoặc lưu lượng liên tục, \(f(e)\) có thể là số thực không âm.

Nếu đại lượng không thể chia nhỏ, chẳng hạn số gói dữ liệu hoặc số kiện hàng, ta thường yêu cầu luồng nguyên:

\[
f(e)\in\mathbb{Z}_{\geq0}.
\]

Nếu mọi sức chứa đều là số nguyên, định lý luồng nguyên bảo đảm tồn tại một luồng cực đại có giá trị nguyên. Điều đó không có nghĩa mọi luồng khả thi đều nguyên; định nghĩa tổng quát vẫn cho phép giá trị thực không âm và không vượt sức chứa.

### 2.2. Cung có sức chứa bằng 0

Nếu:

\[
c(e)=0,
\]

thì ràng buộc sức chứa buộc:

\[
f(e)=0.
\]

Cung đó có thể được giữ trong mô hình để ghi nhận một kết nối bị đóng hoặc một tuyến hiện không khả dụng.

### 2.3. Cung song song và cung ngược chiều

Nếu có hai tuyến độc lập từ \(u\) đến \(v\), có thể biểu diễn bằng hai cung riêng:

\[
e_1=(u,v),\qquad e_2=(u,v).
\]

Mỗi cung có sức chứa và luồng riêng. Không nên gộp chúng nếu cần giữ thông tin từng tuyến.

Nếu mạng cho phép chuyển theo cả hai hướng, ta có thể có:

\[
e_1=(u,v),\qquad e_2=(v,u).
\]

Hai cung ngược chiều là hai biến luồng khác nhau. Luồng trên \(u\to v\) không tự động là luồng trên \(v\to u\).

Khi cài đặt, mỗi cung nên có định danh riêng để không nhầm cung ngược chiều ban đầu với cung ngược được tạo ra trong mạng dư của thuật toán.

## 3. Điều kiện bảo toàn luồng

Tại một đỉnh trung gian, luồng không tự sinh ra và cũng không tự biến mất. Tổng lượng đi vào phải bằng tổng lượng đi ra.

Với đỉnh \(v\ne s,t\), điều kiện bảo toàn là:

\[
\boxed{
\sum_{(u,v)\in E}f(u,v)
=
\sum_{(v,w)\in E}f(v,w).
}
\]

Vế trái là tổng luồng trên tất cả cung đi vào \(v\). Vế phải là tổng luồng trên tất cả cung đi ra \(v\).

Ta cũng có thể viết dưới dạng luồng ra ròng:

\[
\sum_{(v,w)\in E}f(v,w)
-
\sum_{(u,v)\in E}f(u,v)=0.
\]

### 3.1. Ví dụ tại một nút trung gian

Giả sử đỉnh \(a\) nhận:

- 3 đơn vị từ \(s\).
- 2 đơn vị từ \(b\).

Đỉnh \(a\) chuyển tiếp:

- 4 đơn vị đến \(t\).
- 1 đơn vị đến \(b\).

Tổng vào là:

\[
3+2=5.
\]

Tổng ra là:

\[
4+1=5.
\]

Vì tổng vào bằng tổng ra, điều kiện bảo toàn tại \(a\) được thỏa.

Nếu tổng vào là 5 nhưng tổng ra chỉ là 4, phương án đó làm mất 1 đơn vị tại nút trung gian và không phải luồng hợp lệ.

### 3.2. Bảo toàn tại mọi đỉnh trung gian

Điều kiện phải được kiểm tra riêng cho từng đỉnh trung gian. Một nút có thể cân bằng trong khi nút khác bị mất hoặc thừa luồng.

Ví dụ, mạng có hai nút trung gian \(a,b\). Dù tổng lượng đi vào toàn bộ hai nút bằng tổng lượng đi ra toàn bộ, vẫn có thể xảy ra:

- \(a\) nhận 5, gửi 6.
- \(b\) nhận 6, gửi 5.

Tổng toàn mạng vẫn cân bằng, nhưng cả hai nút đều vi phạm bảo toàn. Vì vậy, không thể chỉ kiểm tra tổng chung; phải kiểm tra từng đỉnh.

### 3.3. Nguồn và đích không áp dụng bảo toàn như nút trung gian

Nguồn là nơi đưa luồng vào mạng, còn đích là nơi nhận luồng. Do đó, tại hai đỉnh này, lượng vào và lượng ra thường không bằng nhau.

- Nguồn thường có lượng ra ròng dương.
- Đích thường có lượng vào ròng dương.

Ta đo giá trị luồng bằng lượng ra ròng tại nguồn, và tương đương bằng lượng vào ròng tại đích.

## 4. Giá trị của một luồng

Với luồng \(f\), **giá trị luồng** (flow value), ký hiệu \(|f|\) hoặc \(\operatorname{val}(f)\), là tổng luồng đi ra khỏi nguồn trừ tổng luồng đi vào nguồn:

\[
\boxed{
|f|=
\sum_{(s,v)\in E}f(s,v)
-
\sum_{(u,s)\in E}f(u,s).
}
\]

Đây là lượng luồng ròng được đưa từ nguồn vào mạng.

Tương đương, giá trị luồng bằng tổng luồng đi vào đích trừ tổng luồng đi ra khỏi đích:

\[
\boxed{
|f|=
\sum_{(u,t)\in E}f(u,t)
-
\sum_{(t,v)\in E}f(t,v).
}
\]

### 4.1. Vì sao hai công thức bằng nhau?

Xét tổng luồng ra ròng trên tất cả đỉnh:

\[
\sum_{v\in V}
\left(
\sum_{(v,w)\in E}f(v,w)
-
\sum_{(u,v)\in E}f(u,v)
\right).
\]

Mỗi cung \(u\to v\) xuất hiện:

- Một lần với dấu cộng trong tổng luồng ra của \(u\).
- Một lần với dấu trừ trong tổng luồng vào của \(v\).

Vì vậy mọi cung triệt tiêu theo từng cặp, tổng trên bằng 0.

Với các đỉnh trung gian, luồng ra ròng bằng 0 theo điều kiện bảo toàn. Chỉ còn nguồn và đích:

\[
\operatorname{net}(s)+\operatorname{net}(t)=0.
\]

Suy ra:

\[
\operatorname{net}(s)=-\operatorname{net}(t),
\]

hay lượng ra ròng tại nguồn bằng lượng vào ròng tại đích.

### 4.2. Ví dụ tính giá trị luồng

Nếu nguồn \(s\) gửi tổng cộng 9 đơn vị ra các cung và không nhận luồng nào, thì:

\[
|f|=9-0=9.
\]

Nếu đích nhận 9 đơn vị và không gửi luồng ra, ta cũng có:

\[
|f|=9-0=9.
\]

Nếu mô hình có cung đi vào nguồn hoặc đi ra khỏi đích, vẫn phải dùng công thức ròng, không chỉ cộng một phía.

### 4.3. Luồng bằng 0

Phương án không chuyển đơn vị nào qua bất kỳ cung nào:

\[
f(e)=0\quad\forall e\in E
\]

luôn thỏa điều kiện không âm, sức chứa và bảo toàn. Đây gọi là **luồng không**.

Luồng không là điểm bắt đầu hợp lệ trong nhiều thuật toán tìm luồng cực đại.

## 5. Ví dụ hoàn chỉnh: kiểm tra một phương án luồng

Xét mạng có các cung và sức chứa sau:

| Cung | Sức chứa |
|---|---:|
| \(s\to a\) | 7 |
| \(s\to b\) | 5 |
| \(a\to b\) | 3 |
| \(a\to t\) | 4 |
| \(b\to t\) | 8 |

Một phương án luồng được đề xuất:

| Cung | Sức chứa \(c\) | Luồng \(f\) | Kiểm tra |
|---|---:|---:|---|
| \(s\to a\) | 7 | 5 | \(0\leq5\leq7\) |
| \(s\to b\) | 5 | 4 | \(0\leq4\leq5\) |
| \(a\to b\) | 3 | 1 | \(0\leq1\leq3\) |
| \(a\to t\) | 4 | 4 | \(0\leq4\leq4\) |
| \(b\to t\) | 8 | 5 | \(0\leq5\leq8\) |

Mọi cung đều thỏa ràng buộc sức chứa.

### 5.1. Kiểm tra đỉnh \(a\)

Luồng đi vào \(a\) là 5 từ \(s\). Luồng đi ra gồm 1 đến \(b\) và 4 đến \(t\):

\[
\operatorname{in}(a)=5,
\qquad
\operatorname{out}(a)=1+4=5.
\]

Điều kiện bảo toàn tại \(a\) được thỏa.

### 5.2. Kiểm tra đỉnh \(b\)

Luồng đi vào \(b\) gồm 4 từ \(s\) và 1 từ \(a\):

\[
\operatorname{in}(b)=4+1=5.
\]

Luồng đi ra \(b\) là 5 đến \(t\):

\[
\operatorname{out}(b)=5.
\]

Điều kiện bảo toàn tại \(b\) cũng được thỏa.

### 5.3. Tính giá trị luồng

Nguồn \(s\) gửi:

\[
5+4=9
\]

đơn vị và không nhận luồng vào. Do đó:

\[
|f|=9.
\]

Đích \(t\) nhận:

\[
4+5=9
\]

đơn vị và không gửi luồng ra. Hai cách tính khớp nhau.

Vậy phương án trên là một **luồng khả thi có giá trị 9**.

Lưu ý: luồng khả thi chưa chắc là luồng có giá trị lớn nhất. Để kết luận cực đại, cần chứng minh không tồn tại phương án hợp lệ có giá trị lớn hơn.

## 6. Kiểm tra một phương án không hợp lệ

Xét cùng mạng ở phần trước nhưng thay luồng trên cung \(a\to b\) từ 1 thành 4.

Sức chứa của cung này là 3, nên:

\[
f(a,b)=4>3=c(a,b).
\]

Phương án vi phạm giới hạn sức chứa. Dù có thể điều chỉnh các cung khác để cân bằng tại \(a,b\), phương án vẫn không hợp lệ.

Một ví dụ khác: giữ tất cả luồng như phương án ban đầu nhưng đổi \(f(b,t)=4\). Khi đó:

\[
\operatorname{in}(b)=5,\qquad
\operatorname{out}(b)=4.
\]

Đỉnh \(b\) mất cân bằng 1 đơn vị. Phương án vi phạm bảo toàn luồng, dù từng cung vẫn nằm trong giới hạn sức chứa.

Hai ví dụ cho thấy cần kiểm tra cả hai nhóm điều kiện:

- Ràng buộc trên từng cung.
- Điều kiện bảo toàn tại từng đỉnh trung gian.

## 7. Lát cắt và cận trên của giá trị luồng

Một **lát cắt** (cut) của mạng là cách chia tập đỉnh thành hai phần rời nhau \(S\) và \(T\), sao cho:

\[
S\cup T=V,\qquad S\cap T=\varnothing,
\]

và:

\[
s\in S,\qquad t\in T.
\]

Dung lượng lát cắt là tổng sức chứa của các cung đi từ phía nguồn \(S\) sang phía đích \(T\):

\[
\boxed{
c(S,T)=
\sum_{\substack{(u,v)\in E\\u\in S,\ v\in T}}c(u,v).
}
\]

Chỉ các cung đi từ \(S\) sang \(T\) được cộng vào dung lượng lát cắt. Các cung đi ngược từ \(T\) về \(S\) không thuộc tổng sức chứa này.

### 7.1. Giá trị luồng không vượt dung lượng lát cắt

Với mọi luồng khả thi \(f\) và mọi lát cắt \((S,T)\):

\[
\boxed{|f|\leq c(S,T).}
\]

Để thấy điều này, cộng luồng ra ròng của tất cả đỉnh trong \(S\). Các cung có cả hai đầu mút trong \(S\) triệt tiêu: một lần được tính là ra, một lần là vào.

Do \(s\in S\), \(t\notin S\), và mọi đỉnh khác trong \(S\) là đỉnh trung gian có luồng ra ròng bằng 0, tổng còn lại bằng \(|f|\). Vì vậy:

\[
|f|=
\sum_{\substack{u\in S\\v\in T}}f(u,v)
-
\sum_{\substack{u\in T\\v\in S}}f(u,v).
\]

Các luồng đều không âm, nên:

\[
|f|
\leq
\sum_{\substack{u\in S\\v\in T}}f(u,v).
\]

Theo ràng buộc sức chứa:

\[
\sum_{\substack{u\in S\\v\in T}}f(u,v)
\leq
\sum_{\substack{u\in S\\v\in T}}c(u,v)
=c(S,T).
\]

Do đó \(|f|\leq c(S,T)\).

### 7.2. Ví dụ dùng lát cắt để giới hạn luồng

Trong mạng ví dụ, chọn:

\[
S=\{s\},\qquad T=\{a,b,t\}.
\]

Các cung đi từ \(S\) sang \(T\) là \(s\to a\) và \(s\to b\), có tổng sức chứa:

\[
c(S,T)=7+5=12.
\]

Vì vậy mọi luồng từ \(s\) đến \(t\) đều có giá trị không vượt 12:

\[
|f|\leq12.
\]

Ta đã tìm được một luồng khả thi có giá trị 9. Điều đó cho biết giá trị lớn nhất nằm trong khoảng từ 9 đến 12, nhưng chưa xác định chính xác giá trị cực đại.

### 7.3. Liên hệ với luồng cực đại và lát cắt nhỏ nhất

Bài toán **luồng cực đại** tìm luồng khả thi có giá trị lớn nhất. Bài toán **lát cắt nhỏ nhất** tìm lát cắt có dung lượng nhỏ nhất.

Định lý luồng cực đại – lát cắt nhỏ nhất phát biểu rằng trong mạng luồng hữu hạn với sức chứa không âm, giá trị luồng cực đại bằng dung lượng lát cắt nhỏ nhất.

Trong bài này, ta mới dùng hệ quả cận trên \(|f|\leq c(S,T)\). Để chứng minh hai giá trị bằng nhau và xây dựng thuật toán tìm luồng cực đại, cần nghiên cứu thêm mạng dư, đường tăng luồng và các thuật toán luồng.

## 8. Mạng dư và khả năng điều chỉnh luồng

Khi một cung chưa dùng hết sức chứa, ta có thể tăng luồng theo hướng cung đó. Khi một cung đang mang luồng dương, ta có thể giảm luồng đã gửi để điều chỉnh phương án.

Với cung \(u\to v\), sức chứa dư theo chiều thuận là:

\[
\boxed{c_f(u,v)=c(u,v)-f(u,v).}
\]

Lượng này cho biết có thể tăng thêm bao nhiêu luồng trên cung mà không vượt sức chứa.

Chiều ngược có thể điều chỉnh tối đa bằng lượng luồng hiện tại:

\[
\boxed{c_f(v,u)=f(u,v).}
\]

Cung dư ngược cho phép hủy hoặc chuyển lại một phần luồng đã gửi qua cung gốc. Nó không có nghĩa là mạng ban đầu có một cung vật lý ngược chiều; đó là công cụ toán học để điều chỉnh phương án.

### 8.1. Ví dụ

Nếu cung \(u\to v\) có sức chứa 10 và đang mang luồng 6, thì:

- Sức chứa dư thuận là \(10-6=4\).
- Sức chứa dư ngược là \(6\).

Có thể tăng luồng gốc thêm tối đa 4 đơn vị hoặc giảm luồng gốc tối đa 6 đơn vị thông qua thao tác điều chỉnh tương ứng.

### 8.2. Đường tăng luồng

Một đường đi từ nguồn đến đích trong mạng dư, trên đó mọi cung dư có sức chứa dương, được gọi là **đường tăng luồng** (augmenting path).

Có thể tăng luồng trên đường này một lượng bằng giá trị nhỏ nhất của sức chứa dư trên các cung của đường:

\[
\Delta=\min_{e\in P}c_f(e).
\]

Giá trị \(\Delta\) là nút thắt cổ chai của đường tăng. Việc điều chỉnh phải tăng trên cung dư thuận và giảm trên cung dư ngược sao cho:

- Luồng vẫn không âm.
- Không vượt sức chứa gốc.
- Bảo toàn luồng tại các đỉnh trung gian.
- Giá trị luồng từ nguồn đến đích tăng thêm \(\Delta\).

Đây là nền tảng của các thuật toán tìm luồng cực đại. Cần lưu ý khi mạng ban đầu có cung song song hoặc cung ngược chiều, các cung dư phải gắn với đúng cung gốc để cập nhật không nhầm lẫn.

## 9. Kiểm tra luồng bằng quy trình có hệ thống

Khi nhận một mạng và một bảng luồng, có thể kiểm tra theo thứ tự sau:

1. **Kiểm tra cấu trúc.** Xác định tập đỉnh, tập cung, nguồn và đích.
2. **Kiểm tra sức chứa.** Với từng cung \(e\), xác nhận \(0\leq f(e)\leq c(e)\).
3. **Tính luồng vào và ra.** Với từng đỉnh, cộng riêng các cung đi vào và đi ra.
4. **Kiểm tra bảo toàn.** Mỗi đỉnh trung gian phải có tổng vào bằng tổng ra.
5. **Tính giá trị luồng.** Lấy lượng ra ròng tại nguồn.
6. **Đối chiếu tại đích.** Lấy lượng vào ròng tại đích; kết quả phải bằng giá trị ở nguồn.
7. **Kiểm tra cận lát cắt nếu có.** Giá trị luồng không được vượt dung lượng của bất kỳ lát cắt nào.
8. **Ghi rõ kết luận.** Phân biệt luồng khả thi, luồng có giá trị cụ thể và luồng cực đại.

### 9.1. Bảng kiểm tra từng đỉnh

Một bảng kiểm tra có thể có dạng:

| Đỉnh | Tổng luồng vào | Tổng luồng ra | Kết luận |
|---|---:|---:|---|
| Nguồn \(s\) | 0 | 9 | Giá trị ròng 9 |
| Trung gian \(a\) | 5 | 5 | Bảo toàn |
| Trung gian \(b\) | 5 | 5 | Bảo toàn |
| Đích \(t\) | 9 | 0 | Giá trị ròng 9 |

Bảng này giúp nhìn thấy ngay nút nào vi phạm bảo toàn và tránh cộng nhầm luồng trên các cung.

### 9.2. Mã giả kiểm tra một luồng

~~~text
validateFlow(vertices, arcs, capacity, flow, source, sink):
    for each arc e:
        if flow[e] < 0 or flow[e] > capacity[e]:
            return INVALID_CAPACITY

    for each vertex v:
        incoming = sum(flow[e] for e entering v)
        outgoing = sum(flow[e] for e leaving v)

        if v != source and v != sink:
            if incoming != outgoing:
                return INVALID_CONSERVATION(v)

    valueAtSource =
        sum(flow[e] for e leaving source)
        - sum(flow[e] for e entering source)

    valueAtSink =
        sum(flow[e] for e entering sink)
        - sum(flow[e] for e leaving sink)

    if valueAtSource != valueAtSink:
        return INVALID_VALUE

    return VALID(valueAtSource)
~~~

Trong cài đặt với số thực, so sánh bằng tuyệt đối có thể không an toàn do sai số dấu phẩy động. Có thể dùng sai số cho phép \(\varepsilon\), kiểm tra:

\[
|\operatorname{in}(v)-\operatorname{out}(v)|\leq\varepsilon.
\]

Nếu sức chứa và luồng là số nguyên, so sánh nguyên chính xác thường phù hợp hơn.

## 10. Mô hình hóa các bài toán thực tế

### 10.1. Phân phối hàng hóa

- Đỉnh: kho, trung tâm trung chuyển và cửa hàng.
- Cung: tuyến vận chuyển có hướng.
- Sức chứa: số kiện tối đa có thể vận chuyển trong một ngày.
- Nguồn: kho xuất hàng.
- Đích: điểm nhận hàng hoặc trung tâm tiêu thụ.

Bảo toàn tại kho trung chuyển có nghĩa tổng số kiện nhận được bằng tổng số kiện gửi đi, nếu không tính tồn kho hoặc thất thoát. Nếu có tồn kho, cần mở rộng mô hình bằng biến thay đổi tồn kho hoặc thêm nguồn/đích phụ.

### 10.2. Truyền dữ liệu

- Đỉnh: máy chủ hoặc bộ định tuyến.
- Cung: liên kết truyền dữ liệu theo hướng.
- Sức chứa: băng thông của liên kết.
- Luồng: tốc độ dữ liệu đang truyền.
- Nguồn và đích: điểm phát và điểm nhận.

Điều kiện bảo toàn mô tả trường hợp không có dữ liệu được tạo hoặc tiêu thụ tại nút trung gian. Nếu bộ định tuyến có lưu đệm, mô hình tĩnh cần giả định trạng thái lưu đệm không đổi trong khoảng đo.

### 10.3. Mạng ống dẫn

- Đỉnh: điểm nối hoặc trạm bơm.
- Cung: đoạn ống có hướng.
- Sức chứa: lưu lượng tối đa.
- Luồng: lưu lượng thực tế.

Nếu không có thất thoát hoặc tích lũy tại điểm nối, tổng lưu lượng vào bằng tổng lưu lượng ra. Với chất lỏng không nén được trong trạng thái ổn định, đây là cách biểu diễn trực tiếp định luật bảo toàn khối lượng.

### 10.4. Phân bổ công việc

Có thể chuyển một bài toán phân công thành mạng luồng:

- Nguồn nối đến các nút đại diện cho nhân sự hoặc máy xử lý.
- Các nút này nối đến công việc đủ điều kiện thực hiện.
- Nút công việc nối đến đích.
- Sức chứa biểu diễn số lượng nhiệm vụ hoặc giới hạn tài nguyên.

Bằng cách điều chỉnh sức chứa, mô hình có thể biểu diễn mỗi nhân sự nhận tối đa một việc, mỗi việc được giao tối đa một người hoặc các giới hạn tổng quát hơn.

### 10.5. Khi bảo toàn không phù hợp

Không phải nút nào cũng phải bảo toàn trong mọi ứng dụng. Một nút có thể:

- Sinh thêm dữ liệu.
- Tiêu thụ hàng hóa.
- Lưu trữ làm tồn kho tăng.
- Làm thất thoát vật chất.
- Chuyển đổi đơn vị hoặc vật liệu.

Khi đó, cần mô hình hóa lượng sinh, tiêu thụ hoặc thay đổi tồn kho một cách tường minh. Không nên ép điều kiện bảo toàn thuần túy vào một hệ thống có nguồn phát hoặc nơi tiêu thụ tại nút trung gian.

## 11. Các giả định cần xác định trước

Mạng luồng cơ bản thường dùng các giả định:

- Mạng hữu hạn.
- Sức chứa không âm.
- Luồng không âm và không vượt sức chứa.
- Luồng được bảo toàn tại mọi đỉnh khác nguồn và đích.
- Nguồn và đích là hai đỉnh khác nhau.
- Đại lượng được đo trong cùng một đơn vị và cùng khoảng thời gian.

Một số bài toán cần mở rộng:

- **Sức chứa dưới:** mỗi cung phải mang ít nhất một lượng tối thiểu.
- **Chi phí trên cung:** mỗi đơn vị luồng phát sinh chi phí.
- **Nhiều nguồn hoặc nhiều đích:** có thể thêm siêu nguồn và siêu đích.
- **Nhiều loại hàng hoặc dữ liệu:** cần nhiều biến luồng hoặc nhiều mạng liên kết.
- **Luồng theo thời gian:** sức chứa và trạng thái thay đổi theo từng thời điểm.
- **Nút có cung cấp hoặc nhu cầu:** điều kiện bảo toàn được thay bằng phương trình cân bằng có nguồn cung/cầu tại nút.

Khi thay đổi giả định, phải viết lại mô hình toán học để thể hiện chính xác điều kiện mới.

## 12. Những lỗi thường gặp

**Nhầm sức chứa với luồng.** Sức chứa là giới hạn, còn luồng là lượng thực tế đang chuyển. Hai đại lượng chỉ bằng nhau khi cung được sử dụng hết.

**Quên hướng cung.** Cung \(u\to v\) không đồng nghĩa với cung \(v\to u\). Nếu cho phép hai hướng, cần biểu diễn và kiểm tra riêng.

**Chỉ kiểm tra sức chứa mà quên bảo toàn.** Mọi cung có thể nằm trong giới hạn nhưng một nút trung gian vẫn có thể thừa hoặc thiếu luồng.

**Chỉ kiểm tra tổng toàn mạng.** Các sai lệch tại nhiều nút có thể triệt tiêu khi cộng chung. Phải kiểm tra từng đỉnh trung gian.

**Bắt nguồn và đích phải bảo toàn như nút trung gian.** Nguồn và đích được phép có luồng ra ròng hoặc vào ròng; đó chính là giá trị luồng.

**Tính giá trị luồng bằng tổng luồng đi ra mà không trừ luồng đi vào nguồn.** Công thức tổng quát là lượng ra ròng. Tương tự, tại đích phải tính lượng vào ròng.

**Đếm cung song song như một cung.** Nếu các tuyến là độc lập, phải giữ từng cung và sức chứa riêng.

**Nhầm cung ngược trong mạng dư với cung vật lý.** Cung dư ngược cho phép điều chỉnh luồng đã gửi; nó không nhất thiết là một tuyến chuyển vật lý trong mạng gốc.

**Kết luận luồng khả thi là luồng cực đại.** Luồng khả thi chỉ thỏa ràng buộc. Muốn kết luận cực đại cần chứng minh không thể tăng thêm, chẳng hạn dùng một lát cắt có dung lượng bằng giá trị luồng.

**Dùng bảo toàn khi có tồn kho hoặc thất thoát.** Nếu nút trung gian lưu trữ, tiêu thụ hoặc tạo thêm đại lượng, phương trình cân bằng phải có thêm biến tương ứng.

**Bỏ qua đơn vị đo.** Không thể cộng lưu lượng tính theo lít mỗi phút với lưu lượng tính theo mét khối mỗi giờ khi chưa quy đổi.

**So sánh số thực bằng dấu bằng tuyệt đối.** Trong chương trình, sai số dấu phẩy động có thể khiến một luồng cân bằng về mặt toán học bị đánh giá sai. Cần dùng số nguyên hoặc dung sai phù hợp.

## 13. Bài tập tự kiểm tra

**Bài 1 — Nhận diện mô hình.** Một hệ thống có kho xuất hàng, hai trạm trung chuyển và một cửa hàng nhận hàng. Hãy chỉ ra nguồn, đích, đỉnh trung gian, cung và ý nghĩa sức chứa.

**Bài 2 — Kiểm tra sức chứa.** Một cung có sức chứa 12. Các giá trị luồng sau có hợp lệ trên cung đó không: 0, 7, 12, 13 và -1?

**Bài 3 — Bảo toàn tại nút.** Một nút nhận 4 đơn vị từ cung thứ nhất và 7 đơn vị từ cung thứ hai. Nút gửi 6 đơn vị qua cung thứ ba. Nếu không có nguồn phát hay tiêu thụ tại nút, cần gửi thêm bao nhiêu đơn vị qua các cung ra để bảo toàn?

**Bài 4 — Tính giá trị luồng.** Nguồn gửi ra 15 đơn vị và nhận vào 3 đơn vị. Tính giá trị luồng.

**Bài 5 — Đối chiếu tại đích.** Đích nhận 14 đơn vị và gửi ra 2 đơn vị. Giá trị luồng tương ứng là bao nhiêu?

**Bài 6 — Kiểm tra phương án.** Một nút trung gian nhận 8 đơn vị qua cung vào có sức chứa 7 và gửi 8 đơn vị qua cung ra có sức chứa 10. Phương án có hợp lệ không? Giải thích.

**Bài 7 — Cân bằng toàn cục chưa đủ.** Hai nút trung gian \(a,b\) có lượng vào/ra lần lượt là \(a:(5,6)\) và \(b:(6,5)\). Vì sao mạng vẫn vi phạm bảo toàn dù tổng lượng vào bằng tổng lượng ra trên hai nút?

**Bài 8 — Lát cắt.** Một lát cắt có các cung đi từ phía nguồn sang phía đích với sức chứa 4, 7 và 2. Giá trị luồng lớn nhất có thể đạt tối đa bao nhiêu theo cận của lát cắt này?

**Bài 9 — Cung song song.** Hai cung độc lập cùng đi từ \(u\) đến \(v\), có sức chứa 3 và 5. Nếu luồng lần lượt là 2 và 4, tổng lượng qua cặp đỉnh là bao nhiêu? Vì sao cần lưu hai cung riêng?

**Bài 10 — Mạng dư.** Một cung có sức chứa 9 và đang mang luồng 6. Tính sức chứa dư thuận và sức chứa dư ngược.

**Bài 11 — Tìm lỗi.** Một phương án có mọi cung thỏa \(0\leq f(e)\leq c(e)\), nhưng một nút trung gian nhận 7 và gửi 5. Phương án có phải luồng khả thi không? Cần thay đổi điều gì?

**Bài 12 — Giả định mô hình.** Một trạm trung chuyển giữ lại 2 đơn vị hàng trong kho trong khoảng thời gian xét. Viết quan hệ giữa lượng vào, lượng ra và mức tăng tồn kho tại trạm.

**Đáp án gợi ý:**

1. Kho xuất là nguồn, cửa hàng là đích, hai trạm là đỉnh trung gian; cung biểu diễn tuyến vận chuyển và sức chứa là số kiện tối đa có thể chuyển trên tuyến trong khoảng thời gian quy định.
2. Các giá trị 0, 7, 12 hợp lệ; 13 vượt sức chứa và -1 vi phạm không âm.
3. Tổng vào là \(4+7=11\). Nếu hiện gửi 6, cần gửi thêm 5 đơn vị để tổng ra đạt 11.
4. Giá trị luồng là \(15-3=12\).
5. Giá trị luồng là \(14-2=12\).
6. Không hợp lệ nếu cung nhận chỉ có sức chứa 7 nhưng luồng trên cung đó là 8. Cần kiểm tra sức chứa từng cung, không chỉ tổng tại nút.
7. Nút \(a\) thừa 1 đơn vị và nút \(b\) thiếu 1 đơn vị. Sai lệch triệt tiêu khi cộng chung nhưng từng nút vẫn vi phạm điều kiện riêng.
8. Cận trên là \(4+7+2=13\).
9. Tổng luồng là \(2+4=6\). Cần lưu riêng để giữ sức chứa, định danh và khả năng điều chỉnh của từng tuyến.
10. Dư thuận \(=9-6=3\); dư ngược \(=6\).
11. Không. Nút trung gian mất 2 đơn vị. Cần tăng tổng luồng ra thêm 2 hoặc điều chỉnh các cung vào/ra khác sao cho tổng vào bằng tổng ra mà vẫn thỏa sức chứa.
12. Nếu tồn kho tăng 2 đơn vị, lượng vào bằng lượng ra cộng 2: \(\operatorname{in}(v)-\operatorname{out}(v)=2\).

## 14. Kết luận học tập

Mạng luồng là đồ thị có hướng có sức chứa trên từng cung, cùng một nguồn và một đích. Một phương án luồng hợp lệ phải thỏa hai nhóm ràng buộc: luồng trên mỗi cung không âm và không vượt sức chứa; tại mọi đỉnh trung gian, tổng luồng vào phải bằng tổng luồng ra.

Giá trị luồng là lượng ra ròng tại nguồn và cũng là lượng vào ròng tại đích. Lát cắt cho một cận trên của giá trị luồng vì mọi đơn vị luồng từ nguồn đến đích đều phải vượt qua biên phân chia. Mạng dư mô tả khả năng tăng hoặc điều chỉnh luồng, là nền tảng để nghiên cứu các thuật toán luồng cực đại.

Khi mô hình hóa một hệ thống, hãy xác định rõ hướng chuyển, đơn vị đo, sức chứa, nguồn, đích và những nút có thể lưu trữ hoặc tạo/tiêu thụ đại lượng. Kiểm tra từng cung và từng nút trung gian giúp phân biệt một phương án chỉ có vẻ hợp lý với một luồng thực sự thỏa các điều kiện toán học.
