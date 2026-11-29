# Đại lượng vô hướng, vectơ và cách biểu diễn tọa độ

Một thời gian chạy có thể được biểu diễn bằng một số. Một bước di chuyển trên màn hình cần cho biết thay đổi theo cả hai trục. Một bản ghi tài nguyên có thể gồm số lõi xử lý, dung lượng bộ nhớ và dung lượng lưu trữ. Những đối tượng này đều dùng số, nhưng cấu trúc và phép toán có ý nghĩa của chúng khác nhau.

**Đại lượng vô hướng** được mô tả bằng một giá trị số trong mô hình đang xét. **Vectơ** cho phép tổ chức nhiều thành phần và thực hiện các phép toán như cộng hoặc nhân với một số. **Tọa độ** là cách biểu diễn vectơ sau khi đã chọn các hướng hoặc thành phần chuẩn để tham chiếu.

Trong chương **Vectơ và không gian**, bài học này xây dựng trực giác hình học rồi mở rộng sang dữ liệu và chương trình. Trọng tâm là phân biệt đối tượng với cách biểu diễn, giữ đúng thứ tự thành phần, đơn vị và hệ tọa độ trước khi tính toán.

## 1. Đại lượng vô hướng và giá trị số

Trong phạm vi bài, ta dùng các số thực \(\mathbb R\) làm vô hướng. Một vô hướng thường được ký hiệu:

\[
a,\ b,\ \lambda,\ t\in\mathbb R.
\]

Ví dụ:

- Thời gian xử lý 12 ms.
- Khối lượng 2 kg.
- Hệ số phóng đại 1,5.
- Nhiệt độ 25 độ theo một thang đã chọn.

Một giá trị vô hướng không có thành phần hướng như một vectơ dịch chuyển. Tuy nhiên, nó có thể mang dấu và đơn vị. “Vô hướng” không có nghĩa chỉ là số dương hoặc không có ngữ nghĩa.

### 1.1. Một con số trong máy tính chưa chắc là đại lượng để cộng

Mã người dùng 101 và 205 là những nhãn được lưu bằng số. Trung bình hai mã không tự mang ý nghĩa như trung bình thời gian.

Tương tự, một số đo chỉ có nghĩa khi giữ đơn vị và thang đo. Cộng 2 giây với 3 mili giây cần đổi về đơn vị tương thích; không cộng hai giá trị số rồi bỏ qua đơn vị.

Khi dùng một con số làm vô hướng trong một phép toán vectơ, cần nêu vai trò của nó: hệ số nhân không đơn vị, thời gian nhân vận tốc hay một tham số khác của mô hình.

### 1.2. Phạm vi có thể rộng hơn số thực

Trong đại số tuyến tính tổng quát, vô hướng có thể thuộc một trường khác, chẳng hạn số phức. Các quy tắc cộng và nhân phải thuộc cùng hệ số đã chọn.

Bài học giữ số thực để tập trung vào hình học tọa độ và biểu diễn dữ liệu quen thuộc.

## 2. Vectơ hình học: một độ dịch chuyển

Trong mặt phẳng, một vectơ dịch chuyển có thể được vẽ bằng mũi tên:

- Độ dài biểu diễn mức di chuyển.
- Hướng và chiều biểu diễn cách di chuyển.

Nếu một mũi tên được tịnh tiến sang vị trí khác mà giữ cùng độ dài, hướng và chiều, nó biểu diễn cùng một **vectơ tự do** trong mô hình hình học này.

Ví dụ, đi sang phải 3 đơn vị rồi lên 4 đơn vị là cùng một độ dịch chuyển, dù bắt đầu ở góc màn hình hay giữa màn hình.

Ký hiệu vectơ thường là:

\[
\mathbf u,\ \mathbf v,\ \mathbf w.
\]

Không nên hiểu mọi vectơ đều bắt buộc phải có một mũi tên nhìn thấy được trong không gian hai hoặc ba chiều. Mũi tên là mô hình trực quan ban đầu; các cấu trúc vectơ còn áp dụng cho nhiều thành phần, hàm hoặc các đối tượng khác trong đại số tuyến tính.

## 3. Biểu diễn bằng tọa độ trong \(\mathbb R^n\)

Tập \(\mathbb R^n\) gồm các bộ có thứ tự của \(n\) số thực:

\[
\boxed{\mathbf v=(v_1,v_2,\ldots,v_n).}
\]

Số \(v_i\) là thành phần hoặc tọa độ thứ \(i\). Thứ tự có ý nghĩa:

\[
(2,5)\ne(5,2).
\]

Nếu thành phần đầu là số lõi và thành phần sau là số GiB bộ nhớ, đổi thứ tự sẽ đổi ý nghĩa bản ghi.

### 3.1. Hai chiều và ba chiều

Trong hệ trục Descartes chuẩn của mặt phẳng:

\[
\mathbf v=(3,4)
\]

biểu diễn dịch chuyển 3 đơn vị theo chiều dương trục thứ nhất, 4 đơn vị theo chiều dương trục thứ hai.

Trong không gian ba chiều:

\[
\mathbf w=(2,-1,5)
\]

có ba thành phần theo ba trục đã chọn. Tọa độ âm cho biết thành phần theo chiều ngược của trục tương ứng.

Một tọa độ bằng 0 không làm vectơ mất chiều biểu diễn. Vectơ \((2,0,0)\) vẫn thuộc \(\mathbb R^3\), dù chỉ có một thành phần khác 0.

### 3.2. \(\mathbb R^n\) và chiều của không gian

Trong \(\mathbb R^n\), ta dùng \(n\) tọa độ thực. Không gian này có số chiều bằng \(n\).

Nhưng một tập dữ liệu có \(n\) cột chưa chắc có \(n\) bậc tự do thực sự. Nếu mọi bản ghi \((x,y,z)\) thỏa \(z=x+y\), thành phần thứ ba đã được xác định bởi hai thành phần đầu.

Cần phân biệt số thành phần của cách biểu diễn với số hướng độc lập thực sự cần để mô tả một cấu trúc. Các khái niệm cơ sở và số chiều sẽ làm sự khác biệt này chính xác hơn.

## 4. Vectơ hàng và vectơ cột

Cùng một bộ tọa độ có thể được viết theo hàng:

\[
\begin{pmatrix}3&4\end{pmatrix}
\]

hoặc theo cột:

\[
\begin{pmatrix}3\\4\end{pmatrix}.
\]

Trong các phép toán ma trận, hai cách viết có kích thước khác nhau:

- Vectơ hàng hai thành phần: ma trận \(1\times2\).
- Vectơ cột hai thành phần: ma trận \(2\times1\).

Chúng liên hệ bằng phép chuyển vị. Không bỏ qua hình dạng khi nhân ma trận: một tích có thể hợp lệ theo quy ước cột nhưng không hợp lệ nếu giữ nguyên các ma trận và đổi vectơ sang hàng.

Trong bài, ký hiệu bộ \((v_1,\ldots,v_n)\) chủ yếu chỉ tọa độ. Khi viết phép biến đổi bằng ma trận, ta sẽ dùng vectơ cột để giữ quy ước rõ ràng.

Trong chương trình, một mảng một chiều có thể chưa mang thông tin hàng hay cột. Thư viện hoặc mô hình dữ liệu cần xác định vai trò hình dạng khi thực hiện các phép toán nhiều chiều.

## 5. Điểm và vectơ dịch chuyển có quan hệ nhưng khác vai trò

Một điểm \(P\) là vị trí. Một vectơ \(\overrightarrow{PQ}\) mô tả sự thay đổi từ vị trí \(P\) đến vị trí \(Q\).

Chọn một gốc tọa độ và cùng hệ trục. Nếu:

\[
P=(2,1),\qquad Q=(5,5),
\]

thì:

\[
\boxed{\overrightarrow{PQ}=Q-P=(3,4).}
\]

Nếu chuyển gốc tọa độ nhưng giữ hướng và đơn vị của các trục, tọa độ hai điểm đều đổi theo cùng một lượng. Hiệu của chúng vẫn là \((3,4)\).

Ví dụ, lấy gốc mới ở vị trí có tọa độ cũ \((1,1)\). Khi đó:

\[
P'=(1,0),\qquad Q'=(4,4),
\]

và:

\[
Q'-P'=(3,4).
\]

### 5.1. Các phép toán có ý nghĩa hình học

- Điểm cộng vectơ dịch chuyển cho một điểm mới.
- Điểm trừ điểm cho một vectơ dịch chuyển.
- Vectơ cộng vectơ cho một vectơ tổng.

Việc lấy tổng hai bộ tọa độ điểm là một thao tác số học được định nghĩa sau khi chọn gốc, nhưng không tự là một phép cộng vị trí độc lập với gốc. Nếu chương trình dùng cùng một kiểu mảng cho điểm và vectơ, cần giữ sự khác biệt về ý nghĩa bằng thiết kế kiểu hoặc quy ước rõ ràng.

Một vectơ vị trí \(\overrightarrow{OP}\) có thể biểu diễn điểm \(P\) sau khi đã chọn gốc \(O\). Sự gắn kết này không làm gốc trở thành một chi tiết có thể bỏ qua.

## 6. Cộng, trừ và nhân vô hướng trong cùng hệ tọa độ

Với \(\mathbf u,\mathbf v\in\mathbb R^n\), định nghĩa cộng theo từng thành phần:

\[
\boxed{\mathbf u+\mathbf v=(u_1+v_1,\ldots,u_n+v_n).}
\]

Với vô hướng \(a\in\mathbb R\):

\[
\boxed{a\mathbf v=(av_1,\ldots,av_n).}
\]

Phép trừ là cộng với vectơ đối:

\[
\mathbf u-\mathbf v=\mathbf u+(-1)\mathbf v.
\]

Ví dụ:

\[
\mathbf u=(1,2),\qquad \mathbf v=(3,-1),
\]

thì:

\[
\mathbf u+\mathbf v=(4,1),
\]

\[
2\mathbf u=(2,4),
\]

\[
\mathbf u-\mathbf v=(-2,3).
\]

### 6.1. Trực giác nối đầu–đuôi

Thực hiện dịch chuyển \(\mathbf u\), rồi thực hiện \(\mathbf v\) từ vị trí mới. Độ dịch chuyển tổng cộng là \(\mathbf u+\mathbf v\).

Trong mặt phẳng Euclid, quy tắc hình bình hành cho cùng kết quả. Cộng vectơ không có nghĩa cộng hai độ dài rồi giữ nguyên mọi hướng.

Ví dụ, \((1,0)+(0,1)=(1,1)\). Độ dài tổng là \(\sqrt2\), không phải \(1+1=2\).

### 6.2. Tác động của vô hướng

Với vectơ hình học khác 0:

- \(a>0\): giữ hướng và chiều, thay độ dài theo \(a\).
- \(a<0\): đảo chiều, thay độ dài theo \(|a|\).
- \(a=0\): cho vectơ không.

Trong dữ liệu tài nguyên, nhân với \(a\ge0\) có thể biểu diễn tăng hoặc giảm quy mô công việc. Giá trị âm vẫn hợp lệ trong không gian số thực, nhưng có thể không còn là một cấu hình tài nguyên thực thi được. Không phải mọi vectơ toán học trong không gian biểu diễn đều là một trạng thái hợp lệ của ứng dụng.

## 7. Vectơ không và các quy tắc nhất quán

Vectơ không trong \(\mathbb R^n\) là:

\[
\mathbf0=(0,\ldots,0).
\]

Nó có tính chất:

\[
\mathbf v+\mathbf0=\mathbf v,
\qquad
\mathbf v+(-\mathbf v)=\mathbf0.
\]

Các phép toán thỏa:

\[
\mathbf u+\mathbf v=\mathbf v+\mathbf u,
\]

\[
(\mathbf u+\mathbf v)+\mathbf w=\mathbf u+(\mathbf v+\mathbf w),
\]

\[
a(\mathbf u+\mathbf v)=a\mathbf u+a\mathbf v,
\]

\[
(a+b)\mathbf v=a\mathbf v+b\mathbf v,
\]

\[
a(b\mathbf v)=(ab)\mathbf v,
\qquad 1\mathbf v=\mathbf v.
\]

Trong tọa độ thực chính xác, các tính chất này được kiểm tra theo từng thành phần và kế thừa quy tắc số thực. Chúng cho phép rút gọn biểu thức vectơ giống cách rút gọn nhiều biểu thức đại số.

Những quy tắc đó là nền tảng để định nghĩa không gian vectơ một cách trừu tượng. Một danh sách số chỉ đóng vai trò tọa độ của vectơ trong mô hình đã chọn khi những phép toán và ý nghĩa của nó được xác định phù hợp.

Vectơ không có độ dài bằng 0 và không có một hướng hình học xác định. Không chia vectơ không cho độ dài của nó để tạo hướng đơn vị.

## 8. Cơ sở: các vectơ chuẩn để đọc tọa độ

Trong \(\mathbb R^2\), cơ sở chuẩn là:

\[
\mathbf e_1=(1,0),\qquad \mathbf e_2=(0,1).
\]

Mọi vectơ \((x,y)\) có biểu diễn:

\[
\boxed{(x,y)=x\mathbf e_1+y\mathbf e_2.}
\]

Trong \(\mathbb R^n\), \(\mathbf e_i\) có thành phần thứ \(i\) bằng 1, các thành phần còn lại bằng 0. Khi đó:

\[
\mathbf v=v_1\mathbf e_1+\cdots+v_n\mathbf e_n.
\]

Một **cơ sở** là một danh sách vectơ sao cho mọi vectơ trong không gian có thể viết **duy nhất** thành một tổ hợp tuyến tính của danh sách đó. Hai yêu cầu nằm trong cách diễn đạt này:

- Có thể biểu diễn mọi vectơ cần xét.
- Các hệ số biểu diễn không bị nhập nhằng.

Trong bài nhập môn này, có thể hiểu cơ sở như bộ hướng tham chiếu độc lập đủ để mô tả toàn bộ không gian.

### 8.1. Tọa độ là các hệ số theo cơ sở đã chọn

Nếu cơ sở là \(B=(\mathbf b_1,\ldots,\mathbf b_n)\) và:

\[
\mathbf v=c_1\mathbf b_1+\cdots+c_n\mathbf b_n,
\]

thì bộ:

\[
[\mathbf v]_B=(c_1,\ldots,c_n)
\]

là tọa độ của \(\mathbf v\) theo cơ sở \(B\).

Tọa độ không phải những con số gắn tuyệt đối với vectơ bất kể cách tham chiếu. Chúng là các hệ số trả lời câu hỏi “cần bao nhiêu lần mỗi vectơ cơ sở để tạo ra vectơ này?”.

## 9. Cùng vectơ, khác tọa độ

Xét vectơ hình học có tọa độ chuẩn:

\[
\mathbf v=(3,4).
\]

Chọn cơ sở mới:

\[
\mathbf b_1=(1,1),
\qquad
\mathbf b_2=(1,-1),
\]

trong đó các tọa độ của \(\mathbf b_1,\mathbf b_2\) đang được viết theo cơ sở chuẩn.

Tìm \(c_1,c_2\) sao cho:

\[
(3,4)=c_1(1,1)+c_2(1,-1).
\]

So từng thành phần:

\[
\begin{cases}
c_1+c_2=3,\\
c_1-c_2=4.
\end{cases}
\]

Cộng và trừ hai phương trình:

\[
c_1=\frac72,
\qquad
c_2=-\frac12.
\]

Vì vậy:

\[
\boxed{[\mathbf v]_B=(3{,}5;-0{,}5).}
\]

Vectơ không đổi; bộ tọa độ đã đổi vì bộ tham chiếu đổi.

### 9.1. Kiểm tra bằng dựng lại vectơ

\[
3{,}5(1,1)-0{,}5(1,-1)
=(3,4).
\]

Dựng lại từ tọa độ mới là một cách kiểm tra trực tiếp ý nghĩa của phép đổi tọa độ.

### 9.2. Không cộng tọa độ thuộc hai cơ sở khác nhau

Nếu một bộ số mô tả \(\mathbf u\) theo cơ sở chuẩn, bộ còn lại mô tả \(\mathbf v\) theo \(B\), việc cộng từng thành phần của hai bộ không tự cho tọa độ của \(\mathbf u+\mathbf v\).

Cần đưa cả hai về cùng cơ sở, hoặc dùng một công thức chuyển đổi đã nêu rõ. Cùng số thành phần chưa đủ để hai biểu diễn tương thích.

## 10. Độ dài hình học và thang của các trục

Trong hệ tọa độ Euclid **trực chuẩn**, các vectơ cơ sở vuông góc và có độ dài 1. Khi đó:

\[
\boxed{\|\mathbf v\|_2=\sqrt{v_1^2+\cdots+v_n^2}.}
\]

Với \((3,4)\), độ dài bằng 5.

Đối với vectơ khác 0, vectơ đơn vị cùng hướng là:

\[
\frac{\mathbf v}{\|\mathbf v\|_2}.
\]

Với \(\mathbf v=(3,4)\), ta được \((3/5,4/5)\). Công thức không được xác định cho vectơ không.

### 10.1. Không áp công thức độ dài như thể mọi cơ sở đều trực chuẩn

Hai vectơ \(\mathbf b_1=(1,1)\), \(\mathbf b_2=(1,-1)\) trong ví dụ trước vuông góc nhưng có độ dài \(\sqrt2\), không phải 1.

Tọa độ mới là \((3{,}5;-0{,}5)\). Nếu lấy căn tổng bình phương hai tọa độ đó, ta được \(\sqrt{12{,}5}\), khác 5. Nguyên nhân là các đơn vị cơ sở mới có độ dài khác 1.

Vì chúng vuông góc và đều có bình phương độ dài bằng 2, độ dài vật lý đúng là:

\[
\|\mathbf v\|^2=2(3{,}5)^2+2(-0{,}5)^2=25.
\]

Trong cơ sở không vuông góc còn cần xét cả quan hệ giữa các hướng. Tọa độ và cấu trúc đo độ dài phải được giữ tương thích.

### 10.2. Vectơ đặc trưng chưa tự có một hình học duy nhất

Một vectơ đặc trưng có thể gồm thời gian, số yêu cầu và tỷ lệ phần trăm. Căn tổng bình phương các giá trị số là một phép tính có thể thực hiện, nhưng không tự là một độ dài có ý nghĩa nghiệp vụ.

Đổi thời gian từ giây sang mili giây có thể làm thành phần đó chi phối phép đo khoảng cách. Khi dùng khoảng cách hoặc độ dài trên dữ liệu, cần xác định thang đo và trọng số phù hợp mục tiêu.

Khái niệm vectơ cho các phép toán đại số; lựa chọn một phép đo hình học là một phần mô hình bổ sung.

## 11. Ví dụ dữ liệu tài nguyên trong khoa học máy tính

Định nghĩa cấu hình tài nguyên bằng:

\[
\mathbf r=(\text{số lõi},\text{bộ nhớ GiB},\text{lưu trữ GiB}).
\]

Giả sử hai công việc cần:

\[
\mathbf r_A=(2,4,10),
\qquad
\mathbf r_B=(1,2,5).
\]

Nếu các nhu cầu cộng trực tiếp trong mô hình, tổng là:

\[
\mathbf r_A+\mathbf r_B=(3,6,15).
\]

Ba bản sao của công việc B cần:

\[
3\mathbf r_B=(3,6,15).
\]

Mỗi phép cộng thực hiện giữa các thành phần cùng nghĩa và cùng đơn vị. Không có yêu cầu số lõi và số GiB phải cùng đơn vị với nhau, vì ta không cộng trực tiếp hai loại thành phần đó trong phép cộng vectơ.

### 11.1. Tương thích biểu diễn quan trọng hơn độ dài mảng

Nếu một bản ghi dùng thứ tự:

\[
(\text{bộ nhớ GiB},\text{số lõi},\text{lưu trữ GiB}),
\]

thì nó không thể được cộng từng phần với \(\mathbf r_A\) trước khi đổi về cùng thứ tự.

Nếu bộ nhớ của bản ghi khác tính bằng MiB, cần chuyển đơn vị trước khi cộng với phần GiB. Một kiểm tra “cả hai mảng có ba phần tử” không phát hiện được sai khác ngữ nghĩa này.

### 11.2. Vectơ tổng là một mô hình, không tự là lịch chạy tối ưu

Tổng tài nguyên mô tả nhu cầu gộp khi những đại lượng thật sự cộng được. Nó không tự xét chia sẻ bộ nhớ, đỉnh tải không đồng thời, ràng buộc cấp phát hoặc công việc có thể chạy nối tiếp.

Sử dụng vectơ không thay việc xác định cơ chế hệ thống. Nó làm các giả thiết cộng và đổi thang trở nên rõ ràng, dễ kiểm tra hơn.

## 12. Vectơ trong chương trình Java

Một cách biểu diễn đơn giản của tọa độ thực là mảng `double[]`. Ví dụ cộng và nhân vô hướng:

```java
public final class VectorOps {
    private VectorOps() {}

    public static double[] add(double[] u, double[] v) {
        if (u.length != v.length) {
            throw new IllegalArgumentException("Different dimensions");
        }

        double[] result = new double[u.length];
        for (int i = 0; i < u.length; i++) {
            result[i] = u[i] + v[i];
        }
        return result;
    }

    public static double[] scale(double a, double[] v) {
        double[] result = new double[v.length];
        for (int i = 0; i < v.length; i++) {
            result[i] = a * v[i];
        }
        return result;
    }
}
```

Mỗi hàm tạo mảng kết quả mới, nên không sửa tọa độ đầu vào. Với \(n\) thành phần:

- Thời gian thực hiện là \(O(n)\).
- Bộ nhớ dành cho kết quả là \(O(n)\).

Đoạn mã giả sử các mảng đầu vào tồn tại và các phần tử đại diện cho những tọa độ hợp lệ của ứng dụng. Một chương trình thực cần xác định thêm chính sách cho `null`, giá trị không hữu hạn, đơn vị và cơ sở.

### 12.1. Kiểm tra hình dạng chưa kiểm tra ngữ nghĩa

Kiểm tra kích thước trong `add` ngăn cộng một vectơ hai thành phần với một vectơ ba thành phần. Nó không biết hai mảng có cùng thứ tự đặc trưng hoặc cùng đơn vị hay không.

Với một mô hình cố định, một kiểu dữ liệu có tên trường rõ ràng có thể giữ ý nghĩa tốt hơn một mảng không nhãn. Với dữ liệu nhiều chiều, cần một lược đồ hoặc quy ước biểu diễn được dùng nhất quán.

### 12.2. Số thực máy khác số thực toán học

Kiểu `double` có độ chính xác hữu hạn. Một số quy tắc đại số đúng trên \(\mathbb R\), chẳng hạn tính kết hợp của phép cộng, có thể không giữ đúng từng bit trong số thực máy do làm tròn.

Khi kiểm tra kết quả gần bằng nhau, dung sai cần dựa vào thang số, thuật toán và yêu cầu ứng dụng. Không có một hằng số dung sai duy nhất tự phù hợp cho mọi phép tính vectơ.

Đây là vấn đề biểu diễn số, không phải một thay đổi trong định nghĩa phép toán của không gian vectơ thực.

## 13. Bộ tọa độ là một giao ước cần được giữ đầy đủ

Để truyền một vectơ giữa các phần của hệ thống, thường cần nhiều hơn danh sách giá trị:

| Thông tin | Vì sao cần |
|---|---|
| Số thành phần | Xác định hình dạng |
| Thứ tự thành phần | Biết mỗi vị trí có nghĩa gì |
| Đơn vị hoặc cách chuẩn hóa | Tránh cộng và so sánh sai thang |
| Cơ sở hoặc hệ trục khi có | Biết bộ số biểu diễn đối tượng theo cách nào |
| Vai trò điểm hay dịch chuyển | Chọn phép toán hình học đúng nghĩa |
| Quy tắc giá trị hợp lệ | Phân biệt không gian toán học với miền trạng thái ứng dụng |

Ví dụ, tọa độ màn hình có thể dùng trục dọc dương hướng xuống, còn mô hình toán học thường vẽ chiều dương hướng lên. Bộ số \((0,1)\) khi đó có ý nghĩa hướng khác nhau.

Không cần làm mọi mô hình trở nên phức tạp. Chỉ cần ghi rõ những giao ước ảnh hưởng phép toán hoặc việc diễn giải kết quả đang thực hiện.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Một số chỉ có thể biểu diễn vô hướng, nhiều số mới là vectơ | Vai trò phụ thuộc mô hình; vectơ một chiều vẫn là vectơ trong \(\mathbb R\), còn một danh sách mã có thể chưa có phép toán vectơ hữu ích. |
| Tọa độ thuộc về vectơ tuyệt đối, không phụ thuộc cơ sở | Cùng vectơ có thể có các tọa độ khác nhau theo các cơ sở khác nhau. |
| Cùng số phần tử thì cộng trực tiếp được | Cần cùng thứ tự thành phần, hệ tọa độ và đơn vị tương thích. |
| Điểm và vectơ dịch chuyển hoàn toàn là một khái niệm | Tọa độ điểm cần gốc; hiệu hai điểm mô tả một vectơ dịch chuyển. |
| Độ dài tổng bằng tổng độ dài mọi vectơ | Hướng ảnh hưởng độ dài; chỉ có bất đẳng thức tam giác trong hình học Euclid. |
| Vectơ không có một hướng đơn vị | Nó không có hướng xác định và không thể chia cho độ dài 0. |
| Căn tổng bình phương tọa độ luôn là độ dài vật lý | Công thức Euclid trực tiếp cần cơ sở trực chuẩn và thang đo phù hợp. |
| Có ba cột thì mọi dữ liệu có ba hướng độc lập | Ràng buộc giữa các cột có thể giảm số bậc tự do. |
| Mọi vectơ trong không gian số đều là trạng thái hợp lệ của ứng dụng | Các ràng buộc không âm, nguyên hoặc dung lượng có thể tạo một miền con. |
| Quy tắc số thực toán học giữ đúng từng bit với `double` | Làm tròn và giới hạn biểu diễn có thể làm phép tính số khác nhau. |

## 15. Bài tập tự kiểm tra

### Bài 1: Đọc thành phần

Một vectơ tài nguyên dùng thứ tự \((\text{lõi},\text{GiB bộ nhớ})\) có tọa độ \((4,8)\). Bộ \((8,4)\) có biểu diễn cùng cấu hình không?

**Gợi ý đối chiếu:** Không nếu giữ cùng thứ tự. Nó mô tả 8 lõi và 4 GiB, khác cấu hình ban đầu. Có thể là cùng cấu hình chỉ khi đồng thời đổi quy ước thứ tự và nêu rõ sự đổi đó.

### Bài 2: Cộng và nhân

Cho \(\mathbf u=(2,-1,3)\), \(\mathbf v=(-1,4,0)\). Tính \(\mathbf u+\mathbf v\) và \(2\mathbf u-\mathbf v\).

**Gợi ý đối chiếu:** Các kết quả là \((1,3,3)\) và \((5,-6,6)\).

### Bài 3: Điểm và dịch chuyển

Trong cùng hệ trục, \(P=(1,2)\), \(Q=(4,-2)\). Tính \(\overrightarrow{PQ}\) và độ dài trong hệ trực chuẩn.

**Gợi ý đối chiếu:** Vectơ dịch chuyển \((3,-4)\), độ dài 5.

### Bài 4: Cơ sở khác

Với \(\mathbf b_1=(1,1)\), \(\mathbf b_2=(1,-1)\), tìm tọa độ của vectơ chuẩn \((2,0)\) theo cơ sở \(B\).

**Gợi ý đối chiếu:** \((2,0)=1\mathbf b_1+1\mathbf b_2\), nên \([\mathbf v]_B=(1,1)\). Không nhầm bộ tọa độ mới này với vectơ chuẩn \((1,1)\).

### Bài 5: Độ dài trong cơ sở đã đổi

Vectơ ở Bài 4 có tọa độ mới \((1,1)\). Vì sao không lấy \(\sqrt{1^2+1^2}\) làm độ dài Euclid của vectơ gốc?

**Gợi ý đối chiếu:** Các vectơ cơ sở có độ dài \(\sqrt2\), không phải 1. Chúng vuông góc nên bình phương độ dài là \(2\cdot1^2+2\cdot1^2=4\), cho độ dài 2.

### Bài 6: Thiếu thông tin ngữ nghĩa

Hai mảng đều dài ba, một mảng dùng thứ tự \((x,y,z)\), mảng kia dùng \((z,x,y)\). Kiểm tra độ dài bằng nhau có đủ để cộng đúng tọa độ không?

**Gợi ý đối chiếu:** Chưa. Cần sắp lại về cùng thứ tự và kiểm tra các giao ước còn lại.

### Bài 7: Vectơ không

Có thể chuẩn hóa \((0,0)\) bằng cách chia cho độ dài để có vectơ đơn vị không?

**Gợi ý đối chiếu:** Không. Độ dài bằng 0 làm phép chia chưa được xác định, và vectơ không không có hướng hình học duy nhất.

## 16. Những điều cần nắm vững

Vô hướng là giá trị số trong hệ số được chọn; vectơ là một đối tượng có các phép cộng và nhân vô hướng theo quy tắc phù hợp. Mũi tên dịch chuyển là một trực giác quan trọng, còn bộ tọa độ cho phép tính toán trên nhiều thành phần.

Tọa độ là các hệ số theo một cơ sở, nên thay cơ sở có thể đổi bộ số mà vẫn giữ nguyên vectơ. Điểm, vectơ vị trí và vectơ dịch chuyển liên hệ qua việc chọn gốc, nhưng có vai trò hình học khác nhau.

Trong chương trình, giữ đúng hình dạng, thứ tự, đơn vị và hệ tọa độ quan trọng ngang với công thức cộng thành phần. Cách nhìn này làm nền tảng cho cơ sở, tổ hợp tuyến tính, ma trận và các mô hình dữ liệu nhiều chiều được phát triển về sau.