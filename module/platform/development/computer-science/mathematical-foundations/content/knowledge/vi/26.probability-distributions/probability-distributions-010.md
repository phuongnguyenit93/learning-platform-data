# Phân phối đa thức và nhiều loại kết quả

Một yêu cầu có thể kết thúc thành công, thất bại hoặc hết thời gian chờ. Khi quan sát một số lượng yêu cầu cố định, ta có thể muốn biết cả ba số đếm, thay vì chỉ gom mọi kết quả thành hai nhóm thành công–thất bại.

**Phân phối đa thức** mở rộng phân phối nhị thức từ hai loại kết quả sang nhiều loại. Nó mô tả một vector số đếm được tạo bởi các phép thử độc lập, có cùng bộ xác suất phân loại. Tổng các số đếm luôn bằng số phép thử, nên các thành phần trong vector thường phụ thuộc nhau.

Trong chương **Phân phối xác suất**, bài học này xây dựng công thức từ quy tắc nhân và phép đếm, giải thích phân bố biên, gộp nhóm và điều kiện hóa, rồi liên hệ với việc đo tỷ lệ kết quả của chương trình. Trọng tâm là phân biệt rõ một dãy kết quả cụ thể với một vector chỉ ghi số lần mỗi loại xuất hiện.

## 1. Từ phép thử phân loại đến vector số đếm

Giả sử một phép thử có đúng \(k\) loại kết quả:

\[
C_1,C_2,\ldots,C_k.
\]

Các loại phải:

- **Loại trừ nhau:** một lần thử không đồng thời thuộc hai loại.
- **Đầy đủ:** mỗi lần thử thuộc đúng một loại.

Đặt:

\[
P(C_i)=p_i,\qquad p_i\ge0,
\qquad \sum_{i=1}^{k}p_i=1.
\]

Thực hiện \(n\) lần thử, với các giả thiết:

1. \(n\) là số nguyên không âm, được cố định trong mô hình.
2. Các lần thử độc lập tương hỗ.
3. Mỗi lần dùng cùng bộ xác suất \((p_1,\ldots,p_k)\).

Gọi \(X_i\) là số lần loại \(C_i\) xuất hiện. Khi đó:

\[
\mathbf X=(X_1,\ldots,X_k)
\sim\operatorname{Multinomial}(n;p_1,\ldots,p_k).
\]

Ta đọc là vector \(\mathbf X\) có phân phối đa thức với số phép thử \(n\) và bộ xác suất đã cho.

### 1.1. Ràng buộc trên các số đếm

Vì mỗi lần thử thuộc đúng một loại:

\[
\boxed{X_1+X_2+\cdots+X_k=n.}
\]

Mỗi \(X_i\) là số nguyên không âm. Những vector vi phạm một trong hai điều kiện này có xác suất bằng 0.

Ví dụ, với \(n=5,k=3\):

- \((2,2,1)\) là một vector hợp lệ.
- \((5,0,0)\) là một vector hợp lệ.
- \((2,2,2)\) không hợp lệ vì tổng bằng 6.
- \((1{,}5,2,1{,}5)\) không hợp lệ vì số lần xuất hiện phải nguyên.

Nếu tất cả \(p_i>0\), mọi vector nguyên không âm có tổng \(n\) đều có xác suất dương. Nếu một loại có \(p_i=0\), số đếm của nó bắt buộc bằng 0 với xác suất 1.

### 1.2. Một lần thử và một nhóm lần thử

Khi \(n=1\), vector có đúng một thành phần bằng 1, các thành phần khác bằng 0. Nó mã hóa một kết quả phân loại duy nhất.

Khi \(k=2\), biết \(X_1\) là biết \(X_2=n-X_1\). Ta thu lại mô hình nhị thức:

\[
X_1\sim\operatorname{Bin}(n,p_1).
\]

Vì vậy, nhị thức là trường hợp đặc biệt của đa thức, còn đa thức giữ lại nhiều loại kết quả thay vì gộp chúng vào một nhóm bù.

## 2. Dãy kết quả và vector số đếm là hai đối tượng khác nhau

Giả sử năm lần thử cho dãy:

```text
C1, C2, C1, C3, C2
```

Vector số đếm là:

\[
\mathbf X=(2,2,1).
\]

Dãy khác:

```text
C3, C1, C2, C2, C1
```

cũng cho cùng vector đó. Khi chuyển từ dãy sang số đếm, ta bỏ thông tin về thứ tự.

Theo giả thiết độc lập và bộ xác suất không đổi, mọi dãy có cùng số đếm \((x_1,\ldots,x_k)\) đều có xác suất:

\[
p_1^{x_1}p_2^{x_2}\cdots p_k^{x_k}.
\]

Các dãy có những vector số đếm khác nhau thường không có cùng xác suất. Ngay cả khi các loại đồng khả năng, các **vector số đếm** cũng thường không đồng khả năng, vì mỗi vector có số dãy tạo ra khác nhau.

Để có xác suất của một vector, cần đếm tất cả các dãy dẫn tới nó.

## 3. Suy ra hàm khối xác suất bằng phép đếm

Xét vector số nguyên không âm \((x_1,\ldots,x_k)\) có tổng \(n\).

### 3.1. Chọn vị trí của từng loại

Có thể đếm theo từng bước:

1. Chọn \(x_1\) trong \(n\) vị trí để đặt loại \(C_1\).
2. Chọn \(x_2\) trong \(n-x_1\) vị trí còn lại cho loại \(C_2\).
3. Tiếp tục đến loại cuối cùng.

Số dãy là:

\[
\binom n{x_1}
\binom{n-x_1}{x_2}
\cdots
\binom{x_{k-1}+x_k}{x_{k-1}}
=\frac{n!}{x_1!x_2!\cdots x_k!}.
\]

Biểu thức bên phải gọi là **hệ số đa thức**:

\[
\binom{n}{x_1,\ldots,x_k}
=\frac{n!}{\prod_{i=1}^{k}x_i!}.
\]

Quy ước \(0!=1\) làm công thức dùng được khi một số loại không xuất hiện.

### 3.2. Nhân số dãy với xác suất mỗi dãy

Các dãy khác nhau là các kết quả rời nhau. Vì thế:

\[
\boxed{
P(X_1=x_1,\ldots,X_k=x_k)
=\frac{n!}{x_1!\cdots x_k!}
\prod_{i=1}^{k}p_i^{x_i},
}
\]

với \(x_i\in\{0,1,2,\ldots\}\) và \(\sum_i x_i=n\).

Không có hệ số đa thức, tích \(\prod_i p_i^{x_i}\) chỉ là xác suất của **một thứ tự cụ thể**, không phải của toàn bộ biến cố có các số đếm đã cho.

### 3.3. Tổng xác suất bằng 1

Khai triển đa thức cho:

\[
(p_1+\cdots+p_k)^n
=\sum_{x_1+\cdots+x_k=n}
\frac{n!}{x_1!\cdots x_k!}\prod_i p_i^{x_i}.
\]

Vì \(\sum_i p_i=1\), tổng bên phải bằng 1. Điều này cũng phản ánh việc mỗi dãy kết quả thuộc đúng một vector số đếm.

### 3.4. Xử lý xác suất loại bằng 0

Nếu \(p_i=0\) và \(x_i>0\), vector có xác suất 0. Nếu \(p_i=0\) và \(x_i=0\), loại đó không đóng góp gì vào tích, có thể bỏ hẳn nó ra khỏi công thức.

Cách xử lý trực tiếp này tránh nhầm lẫn với ký hiệu \(0^0\). Một số cách viết gọn dùng quy ước \(0^0=1\) trong công thức khối, nhưng ý nghĩa xác suất vẫn là bỏ các loại không thể xuất hiện và có số đếm bằng 0.

Nếu \(n=0\), vector duy nhất là \((0,\ldots,0)\), với xác suất 1.

## 4. Ví dụ đầy đủ: ba loại kết quả của yêu cầu

Xét mô hình giả định, trong đó mỗi yêu cầu có đúng một kết quả:

| Loại | Ý nghĩa | Xác suất |
|---|---|---:|
| \(C_1\) | Hoàn thành bình thường | \(0{,}5\) |
| \(C_2\) | Trả lỗi trước thời hạn | \(0{,}3\) |
| \(C_3\) | Hết thời gian chờ | \(0{,}2\) |

Quan sát năm yêu cầu độc lập, với cùng bộ xác suất. Gọi số đếm tương ứng là \(X_1,X_2,X_3\).

### 4.1. Hai bình thường, hai lỗi và một hết hạn

Cần tính:

\[
P(X_1=2,X_2=2,X_3=1).
\]

Số thứ tự kết quả là:

\[
\frac{5!}{2!2!1!}=30.
\]

Mỗi thứ tự có xác suất:

\[
(0{,}5)^2(0{,}3)^2(0{,}2)=0{,}0045.
\]

Do đó:

\[
\boxed{P(X_1=2,X_2=2,X_3=1)=30\cdot0{,}0045=0{,}135.}
\]

Nếu yêu cầu chính xác thứ tự “bình thường, lỗi, bình thường, hết hạn, lỗi”, xác suất chỉ là 0,0045. Hai câu hỏi khác nhau ở việc có giữ thứ tự hay không.

### 4.2. Không có yêu cầu hết hạn

Mỗi yêu cầu không hết hạn với xác suất \(0{,}8\). Do độc lập:

\[
P(X_3=0)=(0{,}8)^5=0{,}32768.
\]

Không cần cộng từng vector \((x_1,x_2,0)\) có \(x_1+x_2=5\). Việc gộp hai loại đầu thành một nhóm cho một bài toán hai loại đơn giản hơn.

### 4.3. Có ít nhất một yêu cầu hết hạn

Dùng biến cố bù:

\[
P(X_3\ge1)=1-(0{,}8)^5=0{,}67232.
\]

Đây là xác suất có ít nhất một lần hết hạn, không phải số yêu cầu hết hạn kỳ vọng.

## 5. Phân bố biên của từng số đếm

Để nghiên cứu riêng loại \(C_i\), coi mỗi lần thử là:

- Thuộc \(C_i\), xác suất \(p_i\).
- Không thuộc \(C_i\), xác suất \(1-p_i\).

Do đó:

\[
\boxed{X_i\sim\operatorname{Bin}(n,p_i).}
\]

Vì vậy:

\[
\boxed{\mathbb E[X_i]=np_i,}
\]

\[
\boxed{\operatorname{Var}(X_i)=np_i(1-p_i).}
\]

Trong ví dụ năm yêu cầu:

| Số đếm | Kỳ vọng | Phương sai |
|---|---:|---:|
| \(X_1\) | \(2{,}5\) | \(1{,}25\) |
| \(X_2\) | \(1{,}5\) | \(1{,}05\) |
| \(X_3\) | 1 | \(0{,}8\) |

Tổng các kỳ vọng bằng 5, phù hợp với tổng số đếm luôn bằng 5. Tuy nhiên, không thể cộng riêng ba phương sai để tìm phương sai của tổng mà bỏ qua sự phụ thuộc.

## 6. Độc lập giữa các lần thử khác với độc lập giữa các số đếm

Giả thiết đa thức yêu cầu **các phép thử độc lập**. Nó không nói \(X_1,\ldots,X_k\) độc lập.

Nếu một loại chiếm nhiều vị trí hơn trong \(n\) vị trí cố định, tổng vị trí còn cho những loại khác giảm đi. Ràng buộc tổng tạo ra sự phụ thuộc.

### 6.1. Suy ra hiệp phương sai bằng chỉ báo

Đặt:

\[
I_{t,i}=\mathbf1_{\{\text{phép thử }t\text{ thuộc }C_i\}},
\qquad
X_i=\sum_{t=1}^{n}I_{t,i}.
\]

Với hai loại khác nhau \(i\ne j\), trong cùng một lần thử:

\[
I_{t,i}I_{t,j}=0,
\]

vì một kết quả không thể thuộc hai loại. Do đó:

\[
\operatorname{Cov}(I_{t,i},I_{t,j})
=0-p_ip_j=-p_ip_j.
\]

Với hai lần thử khác nhau, các chỉ báo độc lập theo giả thiết, nên hiệp phương sai bằng 0. Cộng lại:

\[
\boxed{\operatorname{Cov}(X_i,X_j)=-np_ip_j,\qquad i\ne j.}
\]

Nếu \(n>0\) và \(p_i,p_j>0\), hiệp phương sai âm, nên hai số đếm không độc lập.

Trong ví dụ:

\[
\operatorname{Cov}(X_1,X_2)=-5\cdot0{,}5\cdot0{,}3=-0{,}75,
\]

\[
\operatorname{Cov}(X_1,X_3)=-0{,}5,
\qquad
\operatorname{Cov}(X_2,X_3)=-0{,}3.
\]

### 6.2. Đối chiếu bằng phương sai của tổng

Tổng số đếm luôn bằng \(n\), nên:

\[
\operatorname{Var}(X_1+\cdots+X_k)=0.
\]

Mặt khác:

\[
\operatorname{Var}\left(\sum_iX_i\right)
=\sum_i\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j).
\]

Trong ví dụ:

\[
1{,}25+1{,}05+0{,}8
+2(-0{,}75-0{,}5-0{,}3)=0.
\]

Các hiệp phương sai âm bù đúng độ dao động của từng thành phần. Nếu xem các số đếm là độc lập rồi bỏ chúng, ta sẽ mâu thuẫn với một tổng cố định.

### 6.3. Ma trận hiệp phương sai

Viết \(\mathbf p=(p_1,\ldots,p_k)^T\), toàn bộ các công thức có thể gom thành:

\[
\boxed{\Sigma=n\bigl(\operatorname{diag}(\mathbf p)-\mathbf p\mathbf p^T\bigr).}
\]

Ma trận này suy biến vì vector số đếm nằm trên mặt phẳng tổng bằng \(n\), không dao động tự do theo cả \(k\) hướng. Khi mọi xác suất dương và \(n>0\), có thể dùng \(k-1\) số đếm để xác định số còn lại.

Không cần dùng ký hiệu ma trận để giải các bài cơ bản, nhưng nó cho thấy các phương sai và hiệp phương sai là một cấu trúc thống nhất.

## 7. Gộp nhóm vẫn cho phân phối đa thức

Chia các loại thành những nhóm rời nhau \(G_1,\ldots,G_m\), phủ toàn bộ \(k\) loại. Đặt:

\[
Y_j=\sum_{i\in G_j}X_i,
\qquad
q_j=\sum_{i\in G_j}p_i.
\]

Mỗi phép thử vẫn thuộc đúng một nhóm mới, các phép thử vẫn độc lập, nên:

\[
\boxed{(Y_1,\ldots,Y_m)\sim\operatorname{Multinomial}(n;q_1,\ldots,q_m).}
\]

Đặc biệt, tổng của một số loại có phân phối nhị thức:

\[
\boxed{\sum_{i\in G}X_i\sim\operatorname{Bin}\left(n,\sum_{i\in G}p_i\right).}
\]

Trong ví dụ, gộp lỗi và hết hạn thành “không hoàn thành bình thường”:

\[
Y=X_2+X_3\sim\operatorname{Bin}(5,0{,}5).
\]

Do đó:

\[
P(Y=3)=\binom53(0{,}5)^5=\frac{10}{32}=0{,}3125.
\]

Nếu vẫn dùng công thức đa thức, ta phải cộng các vector:

\[
(2,0,3),(2,1,2),(2,2,1),(2,3,0).
\]

Gộp nhóm cho cùng kết quả bằng một phép tính ngắn hơn. Đây là một cách chọn mức chi tiết phù hợp với câu hỏi.

## 8. Điều kiện hóa và chuẩn hóa lại xác suất loại

### 8.1. Biết số đếm của một loại

Giả sử \(p_1<1\) và điều kiện \(X_1=a\) có xác suất dương. Trong \(n-a\) kết quả còn lại, xác suất tương đối của các loại khác là:

\[
\frac{p_2}{1-p_1},\ldots,\frac{p_k}{1-p_1}.
\]

Phân bố có điều kiện là:

\[
\boxed{
(X_2,\ldots,X_k)\mid(X_1=a)
\sim\operatorname{Multinomial}
\left(n-a;\frac{p_2}{1-p_1},\ldots,\frac{p_k}{1-p_1}\right).
}
\]

Có thể suy ra bằng cách chia khối xác suất chung cho khối nhị thức của \(X_1=a\). Sau khi rút gọn, ta còn hệ số đa thức cho \(n-a\) vị trí và các xác suất đã chuẩn hóa.

Trong ví dụ, biết có đúng hai yêu cầu bình thường thì ba yêu cầu còn lại chia giữa lỗi và hết hạn theo tỷ lệ:

\[
\frac{0{,}3}{0{,}5}=0{,}6,
\qquad
\frac{0{,}2}{0{,}5}=0{,}4.
\]

Vì vậy:

\[
P(X_2=2,X_3=1\mid X_1=2)
=\binom32(0{,}6)^2(0{,}4)=0{,}432.
\]

Kiểm tra bằng công thức điều kiện:

\[
P(X_1=2)=\binom52(0{,}5)^5=0{,}3125,
\]

và \(0{,}135/0{,}3125=0{,}432\), đúng với phép chuẩn hóa trên.

### 8.2. Biết tổng của hai loại

Nếu \(p_i+p_j>0\), và điều kiện \(X_i+X_j=m\) có xác suất dương, thì:

\[
\boxed{
X_i\mid(X_i+X_j=m)
\sim\operatorname{Bin}\left(m,\frac{p_i}{p_i+p_j}\right).
}
\]

Ta chỉ xét những kết quả thuộc hai loại đó rồi chuẩn hóa xác suất tương đối. Không dùng nguyên \(p_i\), vì mẫu tham chiếu mới chỉ gồm hai loại, không phải toàn bộ các phép thử.

Nếu sự kiện dùng làm điều kiện có xác suất 0, công thức xác suất có điều kiện dạng tỷ số chưa được xác định. Cần kiểm tra điều này trước khi rút gọn.

## 9. Cộng các nhóm phép thử độc lập

Giả sử hai nhóm độc lập có cùng bộ xác suất loại:

\[
\mathbf X\sim\operatorname{Multinomial}(n;\mathbf p),
\qquad
\mathbf Y\sim\operatorname{Multinomial}(m;\mathbf p).
\]

Cộng số đếm theo từng thành phần:

\[
\boxed{\mathbf X+\mathbf Y\sim\operatorname{Multinomial}(n+m;\mathbf p).}
\]

Ta chỉ đang ghép hai dãy phép thử độc lập cùng cơ chế thành một dãy lớn hơn.

Nếu hai nhóm có bộ xác suất khác nhau, tổng số đếm không nói chung là đa thức với bộ xác suất bằng trung bình. Một phép lấy trung bình có thể giữ đúng kỳ vọng nhưng làm sai những xác suất chung và phương sai.

Điều kiện độc lập giữa các nhóm cũng quan trọng. Hai báo cáo sao chép cùng một nhóm yêu cầu không trở thành một mẫu lớn gấp đôi chỉ vì số đếm được cộng hai lần.

## 10. Tỷ lệ quan sát và ước lượng xác suất loại

Với \(n>0\), đặt:

\[
\widehat p_i=\frac{X_i}{n}.
\]

Đây là tỷ lệ quan sát của loại \(i\). Chúng thỏa:

\[
\widehat p_i\ge0,
\qquad
\sum_i\widehat p_i=1.
\]

Trong mô hình đa thức:

\[
\boxed{\mathbb E[\widehat p_i]=p_i,}
\]

\[
\boxed{\operatorname{Var}(\widehat p_i)=\frac{p_i(1-p_i)}n,}
\]

\[
\boxed{\operatorname{Cov}(\widehat p_i,\widehat p_j)=-\frac{p_ip_j}{n}\quad(i\ne j).}
\]

Tỷ lệ từng nhóm dao động quanh tham số thật, và các tỷ lệ cùng bị ràng buộc bởi tổng bằng 1. Một nhóm chiếm tỷ lệ cao hơn khiến tổng tỷ lệ các nhóm khác giảm.

### 10.1. Không quan sát thấy chưa chứng minh xác suất bằng 0

Nếu \(X_i=0\), tỷ lệ thực hiện \(\widehat p_i=0\). Điều đó không chứng minh tham số \(p_i=0\).

Với \(p_i>0\), xác suất không thấy loại đó trong \(n\) phép thử là:

\[
P(X_i=0)=(1-p_i)^n.
\]

Một loại hiếm có thể vắng mặt trong một mẫu hữu hạn. Cần phân biệt một số đếm quan sát với một khẳng định chắc chắn về cơ chế sinh.

### 10.2. Ước lượng và điều kiện lấy mẫu

Các công thức độ dao động trên dựa vào mô hình độc lập, cùng xác suất và số quan sát cố định. Nếu một nhật ký bị lấy mẫu thiên lệch, bỏ sót loại nào đó hoặc trộn nhiều chế độ khác nhau, tỷ lệ ghi nhận có thể không đại diện trực tiếp cho tỷ lệ của toàn hệ thống.

Tăng số quan sát không tự sửa được cách chọn mẫu sai mô hình.

## 11. Sinh một mẫu đa thức

Một cách trực tiếp là sinh \(n\) kết quả phân loại độc lập rồi đếm. Đặt các xác suất tích lũy:

\[
s_0=0,
\qquad
s_j=\sum_{i=1}^{j}p_i,
\qquad s_k=1.
\]

Với mỗi biến lý tưởng \(U\) đều trên \([0,1)\), chọn loại \(j\) khi:

\[
s_{j-1}\le U<s_j.
\]

Khoảng đó dài \(p_j\), nên loại \(j\) có đúng xác suất cần thiết.

```text
function multinomialSample(n, probabilities):
    // n là số nguyên không âm
    // probabilities không âm, tổng bằng 1
    counts = vector số 0
    cumulative = tổng tích lũy của probabilities

    repeat n times:
        U = một mẫu mới, độc lập, đều trên [0, 1)
        j = chỉ số đầu tiên có U < cumulative[j]
        counts[j] = counts[j] + 1

    return counts
```

Cách tìm chỉ số đầu tiên với tổng tích lũy **lớn hơn nghiêm ngặt** \(U\) làm các loại có xác suất 0 không được chọn bởi một khoảng rỗng.

Trong chương trình dùng số thực hữu hạn, cần xác thực tổng xác suất và xử lý sai số tích lũy để mọi mẫu hợp lệ đều được gán đúng một loại. Cơ chế ngẫu nhiên trên máy cũng cần đáp ứng yêu cầu của ứng dụng; giả mã mô tả mô hình toán học lý tưởng.

Tìm tuyến tính qua \(k\) tổng tích lũy cho chi phí \(O(nk)\). Sau khi chuẩn bị mảng tổng tích lũy trong \(O(k)\), tìm kiếm nhị phân cho mỗi mẫu có thể cho \(O(k+n\log k)\).

### Không sinh độc lập từng số đếm biên

Mỗi \(X_i\) riêng lẻ là nhị thức, nhưng không được sinh độc lập \(k\) biến \(\operatorname{Bin}(n,p_i)\) rồi coi đó là một mẫu đa thức. Tổng của chúng có thể khác \(n\), và sự phụ thuộc âm bị mất.

Có thể xây thuật toán sinh tuần tự bằng các phân bố nhị thức có điều kiện và số vị trí còn lại, nhưng phải dùng các xác suất đã chuẩn hóa đúng, thay vì giữ nguyên toàn bộ các biên độc lập.

## 12. Khi nào cần một mô hình khác?

### 12.1. Một lần có nhiều nhãn đồng thời

Một yêu cầu có thể vừa “từ di động” vừa “bị chậm”. Hai nhãn này không loại trừ nhau, nên không thể dùng trực tiếp như hai loại của cùng một phép thử đa thức.

Có thể chia thành bốn tổ hợp loại trừ:

- Di động và chậm.
- Di động và không chậm.
- Không di động và chậm.
- Không di động và không chậm.

Nếu các giả thiết khác phù hợp, số đếm của bốn tổ hợp có thể được mô hình hóa bằng đa thức. Hai số đếm nhãn ban đầu sau đó là các tổng của những ô tương ứng.

### 12.2. Xác suất loại đổi theo từng lần

Nếu yêu cầu thứ \(t\) có bộ xác suất \((p_{t,1},\ldots,p_{t,k})\), độc lập giữa các lần vẫn chưa đủ để có đa thức với một bộ xác suất chung. Phân bố tổng có thể cần một mô hình cho các phép thử phân loại không cùng phân bố.

Ví dụ, hai phép thử đều độc lập, nhưng loại \(C_1\) có xác suất 0,1 ở lần đầu và 0,9 ở lần sau. Xác suất cả hai thuộc \(C_1\) bằng 0,09. Dùng sai bộ xác suất trung bình 0,5 sẽ cho 0,25.

### 12.3. Lấy mẫu không hoàn lại

Lấy thẻ từ một hộp nhiều màu mà không hoàn lại làm số thẻ mỗi màu thay đổi sau mỗi lần rút. Các lần thử phụ thuộc và xác suất không giữ nguyên. Mô hình số đếm phù hợp thường là phân phối siêu bội nhiều loại, thay vì đa thức.

### 12.4. Một trạng thái chung cho cả nhóm

Nếu cả nhóm yêu cầu cùng chịu một chế độ tải ngẫu nhiên, các kết quả có thể độc lập khi biết chế độ nhưng phụ thuộc khi gộp các chế độ. Phân bố tổng thể có thể là hỗn hợp các phân bố đa thức, không còn một đa thức đơn với xác suất cố định.

### 12.5. Số phép thử ngẫu nhiên hoặc quy tắc dừng khác

Phân phối đa thức trong bài điều kiện theo \(n\) cố định. Nếu số yêu cầu quan sát là ngẫu nhiên, có thể vẫn dùng đa thức khi biết tổng \(N=n\), tùy cơ chế, nhưng phân bố không điều kiện của các số đếm sẽ là một bài toán khác.

Nếu dừng khi một loại đạt một số lần xuất hiện nhất định, tổng số phép thử không còn cố định. Không áp trực tiếp công thức cho một vector có tổng bằng \(n\) đã cho trước.

## 13. Tính toán và kiểm tra một khối xác suất

Công thức giai thừa có thể gây tràn số dù xác suất cuối cùng nhỏ hơn 1. Với tham số lớn và mọi thành phần được dùng có \(p_i>0\), có thể tính logarit:

\[
\log P
=\log(n!)-\sum_i\log(x_i!)+\sum_{i:x_i>0}x_i\log p_i.
\]

Các số đếm bằng 0 không đóng góp vào tổng cuối. Trước khi tính, xử lý riêng loại có \(p_i=0\): nếu \(x_i>0\) thì xác suất bằng 0.

Một lời giải hoặc chương trình nên kiểm tra:

1. \(n\) và mọi \(x_i\) là số nguyên không âm.
2. \(\sum_i x_i=n\).
3. \(p_i\ge0\) và \(\sum_i p_i=1\).
4. Các trường hợp xác suất bằng 0 được xử lý rõ.
5. Phân biệt khối xác suất của một vector với xác suất của một tập nhiều vector.

Nếu cần xác suất của một biến cố như \(X_1\ge a\) hoặc \(X_2+X_3=b\), trước tiên tìm cách dùng biên hoặc gộp nhóm. Chỉ cộng các khối đa thức khi biến cố thực sự cần thông tin chung nhiều chiều.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Chỉ nhân \(p_1^{x_1}\cdots p_k^{x_k}\) cho một vector số đếm | Phải nhân hệ số đa thức để tính mọi thứ tự phù hợp. |
| Dùng công thức cho vector có tổng khác \(n\) | Xác suất bằng 0 vì mỗi lần thử chỉ đóng góp đúng một số đếm. |
| Coi các số đếm là độc lập vì các phép thử độc lập | Các số đếm chia sẻ tổng cố định và thường có hiệp phương sai âm. |
| Sinh độc lập các biến nhị thức biên | Cách đó không bảo toàn tổng và không tạo đúng phân bố chung. |
| Các nhãn chồng nhau vẫn coi là các loại | Cần chia thành những loại loại trừ và đầy đủ hoặc chọn mô hình khác. |
| Thay xác suất thay đổi theo lần bằng trung bình rồi dùng đa thức | Có thể giữ kỳ vọng nhưng làm sai phân bố và phương sai. |
| Mọi loại đều có xác suất bằng nhau nên mọi vector số đếm đều như nhau | Số thứ tự tạo ra từng vector khác nhau. |
| Không thấy một loại trong mẫu nghĩa là loại đó bất khả thi | Một số đếm bằng 0 có thể xảy ra khi xác suất thật vẫn dương. |
| Cộng phương sai của các số đếm mà bỏ hiệp phương sai | Tổng số đếm là hằng; các hạng phụ thuộc phải được giữ. |

## 15. Bài tập tự kiểm tra

### Bài 1: Tung xúc xắc và gộp mặt

Gieo xúc xắc cân bằng bốn lần độc lập. Chia kết quả thành ba loại: ra 1, ra số chẵn, ra số lẻ khác 1. Viết bộ xác suất và tính xác suất số đếm bằng \((1,2,1)\).

**Gợi ý đối chiếu:** Bộ xác suất là \((1/6,1/2,1/3)\). Xác suất cần tìm:

\[
\frac{4!}{1!2!1!}\cdot\frac16\cdot\left(\frac12\right)^2\cdot\frac13
=\frac16.
\]

### Bài 2: Gộp nhóm

Có \(n=10\), bộ xác suất \((0{,}2,0{,}3,0{,}5)\). Xác định phân bố của \(X_1+X_2\), kỳ vọng và phương sai của tổng đó.

**Gợi ý đối chiếu:** Tổng có phân bố \(\operatorname{Bin}(10,0{,}5)\), kỳ vọng 5, phương sai 2,5. Không cộng riêng hai phương sai mà bỏ hiệp phương sai.

### Bài 3: Sự phụ thuộc âm

Với mô hình ở Bài 2, tính \(\operatorname{Cov}(X_1,X_2)\).

**Gợi ý đối chiếu:** Giá trị bằng \(-10\cdot0{,}2\cdot0{,}3=-0{,}6\).

### Bài 4: Điều kiện hóa

Vẫn với mô hình ở Bài 2, biết \(X_3=6\). Xác định phân bố của \(X_1\) dưới điều kiện đó.

**Gợi ý đối chiếu:** Còn bốn kết quả thuộc hai loại đầu. Xác suất tương đối loại 1 là \(0{,}2/(0{,}2+0{,}3)=0{,}4\), nên phân bố có điều kiện là \(\operatorname{Bin}(4,0{,}4)\).

### Bài 5: Vector không đồng khả năng

Thực hiện hai phép thử độc lập, mỗi lần chọn đều một trong ba loại. So sánh xác suất của hai vector \((2,0,0)\) và \((1,1,0)\).

**Gợi ý đối chiếu:** Vector đầu có một thứ tự, xác suất \(1/9\). Vector sau có hai thứ tự, xác suất \(2/9\). Các loại đều không làm mọi vector đều.

### Bài 6: Kiểm tra cách chia loại

Một bảng đếm có ba nhãn “đến từ di động”, “chậm”, “bị lỗi”. Có thể mặc nhiên coi ba số đếm có phân phối đa thức với tổng bằng số yêu cầu không?

**Gợi ý đối chiếu:** Không. Một yêu cầu có thể mang nhiều nhãn hoặc không mang nhãn nào. Cần định nghĩa các loại tổ hợp loại trừ và đầy đủ, hoặc dùng một mô hình nhiều nhãn khác.

## 16. Những điều cần nắm vững

Phân phối đa thức mô tả vector số lần xuất hiện của các loại loại trừ và đầy đủ trong \(n\) phép thử độc lập, cùng bộ xác suất. Khối xác suất bằng xác suất của một thứ tự cụ thể nhân số thứ tự tạo ra cùng vector.

Mỗi thành phần riêng lẻ có phân phối nhị thức, nhưng các thành phần không độc lập vì tổng của chúng được cố định. Hiệp phương sai giữa hai số đếm khác loại bằng \(-np_ip_j\), phản ánh việc chúng cùng chia một số vị trí hữu hạn.

Gộp nhóm và điều kiện hóa giúp giảm bài toán nhiều loại về một phân bố nhỏ hơn với xác suất được cộng hoặc chuẩn hóa đúng. Khi các loại chồng nhau, xác suất thay đổi, có phụ thuộc chung hoặc quy tắc dừng khác, cần điều chỉnh mô hình trước khi dùng công thức. Việc xác định đúng đối tượng và giả thiết quan trọng không kém phép tính tổ hợp.