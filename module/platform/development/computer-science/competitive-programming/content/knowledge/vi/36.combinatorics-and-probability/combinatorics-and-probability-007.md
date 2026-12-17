# Phân tích xác suất có điều kiện và biến ngẫu nhiên

Một bài xác suất trong lập trình thi đấu thường có ba lớp: quá trình ngẫu nhiên tạo kết quả, đại lượng số cần quan sát và thông tin đã được biết trước khi hỏi xác suất. Nếu trộn các lớp ấy, công thức có thể đúng hình thức nhưng đang tính một đại lượng khác.

**Xác suất có điều kiện** mô tả cách cập nhật phân phối khi biết một biến cố đã xảy ra. **Biến ngẫu nhiên** ánh xạ mỗi kết quả của quá trình sang một giá trị số, chẳng hạn số lần thành công, tổng điểm hoặc số bước thực hiện. Phân phối của biến ấy là dữ liệu mà nhiều bài quy hoạch động xác suất cần tính.

Bài học tập trung vào không gian mẫu hữu hạn và biến ngẫu nhiên rời rạc, phù hợp các bài đếm cấu hình, rút vật, tung đồng xu và DP theo số lần thành công. Phần cài đặt dùng DP để tính xác suất đạt một ngưỡng sau khi đã biết kết quả một đoạn đầu thỏa điều kiện.

## 1. Mô hình ngẫu nhiên trước, công thức sau

### 1.1. Kết quả sơ cấp và biến cố

Ký hiệu Ω là tập các kết quả sơ cấp của một phép thử. Một biến cố A là tập con của Ω.

Ví dụ tung hai đồng xu công bằng, độc lập, phân biệt lần thứ nhất và lần thứ hai. Viết H là ngửa, T là sấp:

~~~text
Ω={HH,HT,TH,TT}
~~~

Mỗi chuỗi có xác suất 1/4. Biến cố “có đúng một mặt ngửa” là:

~~~text
A={HT,TH}
P(A)=1/2
~~~

HT và TH là hai kết quả khác nhau, dù cùng có một mặt ngửa. Nếu gộp thành các nhãn “0,1,2 mặt ngửa”, ba nhãn ấy không trở thành đồng xác suất.

### 1.2. Khi nào được lấy số thuận lợi chia tổng số?

Với không gian mẫu hữu hạn có mọi kết quả sơ cấp đồng xác suất:

~~~text
P(A)=|A|/|Ω|
~~~

Nếu các kết quả có trọng số khác nhau, phải cộng xác suất:

~~~text
P(A)=Σ P(ω), với ω thuộc A
~~~

Ví dụ hai phép thử độc lập có xác suất thành công lần lượt 0.8 và 0.3:

| Kết quả | Xác suất |
|---|---:|
| HH | 0.8×0.3=0.24 |
| HT | 0.8×0.7=0.56 |
| TH | 0.2×0.3=0.06 |
| TT | 0.2×0.7=0.14 |

Có bốn chuỗi nhưng chúng không đồng xác suất. “Có đúng một thành công” có xác suất 0.56+0.06=0.62, không phải 2/4.

Đếm số cấu hình chỉ thay thế được cộng trọng số khi đã chứng minh các cấu hình đang đếm có cùng xác suất.

### 1.3. Những dữ kiện cần làm rõ

Trước khi giải, xác định:

- Chọn đều giữa các vật, các hộp hay các cấu hình?
- Các lần thử có độc lập không?
- Có hoàn lại sau khi rút không?
- Thông tin đã biết là một biến cố hay kết quả của một quy trình quan sát?
- Cần xác suất một biến cố, cả phân phối hay một đại lượng trung bình?
- Output là số thực, phân số hay một biểu diễn modulo?

“Chọn đều một hộp rồi chọn đều một vật trong hộp” không đồng nghĩa chọn đều một vật trong tất cả các hộp nếu kích thước hộp khác nhau.

“Tung n đồng xu” cũng không tự cho phép thay mọi xác suất bằng 1/2 nếu input cung cấp các p_i khác nhau.

## 2. Xác suất có điều kiện là chuẩn hóa trong tập phù hợp

Với P(B)>0:

~~~text
P(A|B)=P(A∩B)/P(B)
~~~

Đọc là “xác suất A khi biết B”. Ta chỉ giữ các kết quả thuộc B, sau đó chia cho tổng xác suất P(B) để toàn bộ phần còn lại có tổng bằng 1.

Công thức và điều kiện mẫu số dương được trình bày trong [ProbabilityCourse — Conditional Probability](https://www.probabilitycourse.com/chapter1/1_4_0_conditional_probability.php).

### 2.1. Tử số là giao, không phải P(A) tùy ý

Gieo một xúc xắc công bằng:

~~~text
A: kết quả chẵn={2,4,6}
B: kết quả lớn hơn 3={4,5,6}
A∩B={4,6}
~~~

Do đó:

~~~text
P(A|B)=(2/6)/(3/6)=2/3
~~~

Lấy P(A)/P(B)=(3/6)/(3/6)=1 sẽ sai vì kết quả 2 thuộc A nhưng đã bị thông tin B loại.

Nếu A là tập con của B, lúc đó A∩B=A nên có thể rút gọn tử thành P(A). Phải có quan hệ bao hàm cụ thể, không phải một quy tắc chung.

### 2.2. Với các kết quả có trọng số

Dùng bảng hai phép thử ở mục 1.2. Gọi B là “ít nhất một lần thành công”, A là “cả hai lần thành công”:

~~~text
P(B)=0.24+0.56+0.06=0.86
P(A∩B)=P(A)=0.24
P(A|B)=0.24/0.86=12/43
~~~

Trong ba chuỗi còn lại HH,HT,TH, không được coi mỗi chuỗi có xác suất 1/3. Thông tin B loại TT nhưng không làm ba trọng số ban đầu bằng nhau.

Xác suất sau chuẩn hóa:

~~~text
P(HH|B)=12/43
P(HT|B)=28/43
P(TH|B)=3/43
~~~

Tổng bằng 1. Tỷ lệ giữa các trọng số hợp lệ vẫn được giữ.

### 2.3. Mẫu số bằng 0 khác đáp án bằng 0

Nếu P(B)=0, biểu thức cơ bản P(A∩B)/P(B) không được định nghĩa. Không tự gán 0, 1 hoặc một số nhỏ thay mẫu số.

Nếu P(B)>0 nhưng A∩B rỗng, xác suất có điều kiện bằng 0 và hoàn toàn hợp lệ.

Ví dụ:

~~~text
B: xúc xắc ra 7 -> P(B)=0, điều kiện không hợp lệ trong mô hình
B: xúc xắc ra số lẻ
A: xúc xắc ra số chẵn -> P(A|B)=0
~~~

Trong bài thi, đề thường bảo đảm điều kiện có xác suất dương hoặc quy định output riêng khi không thể xảy ra. Cần đọc quy ước đó. Mã mẫu ở phần sau dùng UNDEFINED cho điều kiện xác suất 0.

### 2.4. Một số quan hệ giúp tự kiểm

Với P(B)>0:

~~~text
0<=P(A|B)<=1
P(B|B)=1
P(A không xảy ra | B)=1-P(A|B)
~~~

Nếu B kéo theo A, xác suất P(A|B)=1. Nếu A và B không thể đồng thời xảy ra, xác suất bằng 0.

Các tính chất này kiểm tra nhanh mô hình, nhưng không thay thế tính tử số và mẫu số đúng.

## 3. Cùng lời mô tả ngắn nhưng thông tin khác nhau

Tung hai đồng xu công bằng và độc lập.

**Thông tin thứ nhất:** biết có ít nhất một mặt ngửa.

~~~text
các kết quả còn: HH,HT,TH
P(cả hai ngửa | ít nhất một ngửa)=1/3
~~~

**Thông tin thứ hai:** biết lần thứ nhất là ngửa.

~~~text
các kết quả còn: HH,HT
P(cả hai ngửa | lần thứ nhất ngửa)=1/2
~~~

Hai điều kiện khác nhau nên đáp án khác nhau. Không thay “ít nhất một” bằng “một lần cụ thể” vì chúng cùng nhắc tới một kết quả ngửa.

### 3.1. Quy trình báo thông tin cũng là một phần mô hình

Giả sử sau khi tung, một người chọn đều một trong hai vị trí, nhìn vị trí đó và báo rằng nó là H. Điều kiện quan sát này khác việc chỉ được thông báo “có ít nhất một H”.

Trong mô hình có chọn vị trí:

~~~text
HH: xác suất được báo H là 1
HT: xác suất được báo H là 1/2
TH: xác suất được báo H là 1/2
TT: xác suất được báo H là 0
~~~

Tổng xác suất nhận báo H:

~~~text
(1/4)×1+(1/4)×(1/2)+(1/4)×(1/2)=1/2
~~~

Xác suất vừa HH vừa nhận báo H là 1/4, nên:

~~~text
P(HH | nhận báo H)=1/2
~~~

Nếu câu chuyện của đề có một bước chọn người quan sát, chọn vật để báo hoặc một quy tắc tiết lộ, phải đưa bước ấy vào quá trình ngẫu nhiên. Không chỉ lọc những cấu hình “có thể phù hợp” rồi mặc định chúng vẫn đồng xác suất.

## 4. Xác suất đồng thời, quy tắc nhân và tính độc lập

### 4.1. Nhân xác suất có điều kiện

Từ định nghĩa:

~~~text
P(A∩B)=P(B)P(A|B)
~~~

Khi P(A)>0 cũng có:

~~~text
P(A∩B)=P(A)P(B|A)
~~~

Với nhiều bước, xác suất của một đường đi là tích xác suất nhánh **sau khi đã biết tiền tố**.

Ví dụ hộp có 3 bi đỏ, 2 bi xanh; rút đều hai bi liên tiếp không hoàn lại:

~~~text
P(đỏ lần 1)=3/5
P(đỏ lần 2 | đỏ lần 1)=2/4
P(cả hai đỏ)=(3/5)(2/4)=3/10
~~~

Không dùng (3/5)^2 vì sau lần rút đầu, thành phần hộp đã đổi.

Nếu có hoàn lại và xáo đều theo cùng mô hình, hai lần rút có thể độc lập và xác suất cả hai đỏ là (3/5)^2=9/25. “Có hoàn lại” và “không hoàn lại” tạo hai quá trình khác nhau.

### 4.2. Định nghĩa độc lập

A,B độc lập khi:

~~~text
P(A∩B)=P(A)P(B)
~~~

Nếu P(B)>0, điều này tương đương P(A|B)=P(A). Thông tin B không đổi xác suất A.

Độc lập là một tính chất cần có từ đề hoặc được chứng minh. Không suy ra chỉ vì hai biến cố có tên khác nhau, xảy ra ở thời điểm khác nhau hoặc dùng hai biến trong code.

Hai biến cố rời nhau có xác suất dương **không độc lập**: giao có xác suất 0 nhưng tích hai xác suất dương.

### 4.3. Tính độc lập có thể mất sau khi điều kiện hóa

Hai lần tung công bằng độc lập ban đầu. Đặt:

~~~text
A: lần đầu H
C: lần sau H
B: ít nhất một lần H
~~~

Sau khi biết B:

~~~text
P(A|B)=2/3
P(C|B)=2/3
P(A∩C|B)=1/3
~~~

Nhưng:

~~~text
(2/3)(2/3)=4/9 khác 1/3
~~~

A và C không còn độc lập trong phân phối có điều kiện này. Biết thêm một thông tin chung về hai lần có thể tạo sự phụ thuộc giữa chúng.

Vì vậy, không lấy các xác suất biên sau điều kiện rồi nhân với nhau chỉ vì các phép thử ban đầu độc lập.

### 4.4. Độc lập từng đôi chưa đủ cho cả họ

Với hai bit độc lập công bằng U,V, đặt W=U XOR V. Mỗi cặp trong U,V,W độc lập, nhưng bộ ba không độc lập vì W được xác định hoàn toàn bởi U,V.

Ví dụ P(U=0,V=0,W=0)=1/4, còn tích ba xác suất biên là 1/8.

Khi nhân xác suất của nhiều lần thử, giả định cần là sự độc lập chung của các lần trong mô hình, không chỉ kiểm tra vài cặp riêng lẻ.


## 5. Xác suất toàn phần và Bayes

### 5.1. Chia theo các nhánh rời nhau

Giả sử H_1,...,H_r là một phân hoạch của Ω: các H_i rời nhau và phủ hết mọi kết quả.

~~~text
P(A)=Σ P(A∩H_i)
~~~

Với những nhánh có P(H_i)>0:

~~~text
P(A)=Σ P(A|H_i)P(H_i)
~~~

Nhánh có xác suất 0 đóng góp 0; không cần định nghĩa một tỷ lệ điều kiện trên nhánh đó để cộng xác suất giao.

Đây là [công thức xác suất toàn phần](https://www.probabilitycourse.com/chapter1/1_4_2_total_probability.php). Trong cây xác suất, nhân trọng số trên một đường rồi cộng các đường kết thúc ở biến cố cần hỏi chính là áp dụng quy tắc này.

Không lấy trung bình cộng các P(A|H_i) trừ khi các nhánh H_i có cùng xác suất.

### 5.2. Ví dụ hai hộp

Quá trình được quy định:

~~~text
chọn hộp H1 với xác suất 1/4
chọn hộp H2 với xác suất 3/4
sau đó rút đều một bi trong hộp đã chọn
~~~

Thành phần hộp:

~~~text
H1: 3 đỏ, 1 xanh
H2: 1 đỏ, 3 xanh
~~~

Gọi R là rút được đỏ:

~~~text
P(R|H1)=3/4
P(R|H2)=1/4

P(R)=(1/4)(3/4)+(3/4)(1/4)
    =3/16+3/16
    =3/8
~~~

Lấy trung bình (3/4+1/4)/2=1/2 sẽ sai vì hai hộp không được chọn đều.

### 5.3. Bayes đảo chiều điều kiện

Nếu biết xác suất kết quả A khi ở mỗi nhánh H_i, nhưng sau khi quan sát A lại muốn hỏi đã ở nhánh nào:

~~~text
P(H_j|A)=P(A|H_j)P(H_j)/P(A)
~~~

Mẫu số có thể tính bằng toàn phần:

~~~text
P(H_j|A)
= P(A|H_j)P(H_j)
  / Σ P(A|H_i)P(H_i)
~~~

Cần P(A)>0 và các nhánh có trọng số phù hợp. Đây là [quy tắc Bayes](https://www.probabilitycourse.com/chapter1/1_4_3_bayes_rule.php), suy trực tiếp từ hai cách viết cùng xác suất giao.

Trong ví dụ hộp, sau khi biết bi đỏ:

~~~text
P(H1|R)=(3/16)/(3/8)=1/2
P(H2|R)=(3/16)/(3/8)=1/2
~~~

Ban đầu H1 chỉ có xác suất 1/4; quan sát đỏ làm trọng số của H1 tăng, vì hộp này dễ cho đỏ hơn.

Không đồng nhất P(R|H1)=3/4 với P(H1|R)=1/2. Hai câu hỏi có hướng điều kiện khác nhau.

### 5.4. Cài đặt kiểu “trọng số rồi chuẩn hóa”

Với mỗi nhánh i, tính:

~~~text
weight[i]=prior[i]×likelihood[i]
denominator=Σ weight[i]
posterior[i]=weight[i]/denominator
~~~

Trong đó prior[i]=P(H_i), likelihood[i]=P(A|H_i). Tổng posterior phải bằng 1 khi denominator>0.

Đừng chỉ chuẩn hóa các likelihood rồi bỏ prior. Cũng đừng nhân prior hai lần nếu weight đã là xác suất giao P(H_i∩A).

Nếu có nhiều quan sát, việc nhân các likelihood từng quan sát cần một giả định độc lập có điều kiện theo H_i, hoặc phải dùng xác suất của cả chuỗi quan sát. Độc lập ban đầu của một mô hình khác không tự bảo đảm điều đó.

## 6. Biến ngẫu nhiên rời rạc và phân phối

### 6.1. Biến ngẫu nhiên là hàm của kết quả

Một biến ngẫu nhiên X gán một số cho mỗi kết quả ω:

~~~text
X: Ω -> tập số
~~~

Ví dụ X là số mặt ngửa trong hai lần tung:

~~~text
X(TT)=0
X(HT)=1
X(TH)=1
X(HH)=2
~~~

Hai kết quả khác nhau có thể cùng giá trị X. Khi hỏi P(X=1), phải cộng xác suất tất cả kết quả được X ánh xạ về 1.

Biến ngẫu nhiên không phải một biến trong code tự thay đổi không có quy tắc. Chính quá trình ngẫu nhiên và hàm X xác định phân phối của nó; xem [ProbabilityCourse — Random Variables](https://www.probabilitycourse.com/chapter3/3_1_1_random_variables.php).

### 6.2. Hàm khối xác suất PMF

Với X rời rạc:

~~~text
p_X(x)=P(X=x)
~~~

Một PMF hợp lệ có:

~~~text
p_X(x)>=0
Σ p_X(x)=1
~~~

Muốn tính xác suất X thuộc một tập giá trị S:

~~~text
P(X thuộc S)=Σ p_X(x), với x thuộc S
~~~

Định nghĩa và các tính chất chuẩn hóa được trình bày trong [ProbabilityCourse — Probability Mass Function](https://www.probabilitycourse.com/chapter3/3_1_3_pmf.php).

Với hai đồng xu công bằng, độc lập:

| x | 0 | 1 | 2 |
|---|---:|---:|---:|
| p_X(x) | 1/4 | 1/2 | 1/4 |

Với hai phép thử độc lập có p_1=0.8,p_2=0.3 ở mục 1.2:

| x | 0 | 1 | 2 |
|---|---:|---:|---:|
| p_X(x) | 0.14 | 0.62 | 0.24 |

Cùng tập giá trị {0,1,2}, phân phối khác nhau. Chỉ biết miền giá trị không đủ trả lời xác suất.

### 6.3. Biến cố từ biến ngẫu nhiên

Các câu hỏi thường gặp:

~~~text
đúng k thành công: X=k
ít nhất k thành công: X>=k
nhiều nhất k thành công: X<=k
nhiều thành công hơn thất bại trong n lần: X>n-X
~~~

Ở câu cuối:

~~~text
X>n/2
~~~

Nếu n chẵn, trường hợp X=n/2 là hòa và không được tính. Trong code, ngưỡng nguyên cho số thành công nhiều hơn thất bại là n/2+1 với phép chia nguyên.

“Ít nhất” bao gồm ngưỡng, “nhiều hơn” không bao gồm ngưỡng. Sai một dấu ở đây có thể làm toàn bộ DP đúng nhưng output sai.

### 6.4. Hàm phân phối tích lũy CDF

Đặt:

~~~text
F_X(t)=P(X<=t)
~~~

Nếu X nhận giá trị nguyên:

~~~text
F_X(t)=Σ từ x<=t của p_X(x)
P(X>=k)=1-F_X(k-1)
P(l<=X<=r)=F_X(r)-F_X(l-1)
~~~

CDF là cách gom các xác suất từ trái sang phải; [ProbabilityCourse — Cumulative Distribution Function](https://www.probabilitycourse.com/chapter3/3_2_1_cdf.php) giải thích quan hệ này với PMF.

Với X là số ngửa của hai đồng xu công bằng:

~~~text
F_X(t)=0    khi t<0
F_X(t)=1/4  khi 0<=t<1
F_X(t)=3/4  khi 1<=t<2
F_X(t)=1    khi t>=2
~~~

Trong lập trình, một bảng tổng tiền tố của PMF trả lời nhiều truy vấn khoảng. Nhưng nếu cần xác suất đuôi rất nhỏ, lấy 1 trừ một tổng gần 1 có thể mất độ chính xác; có thể cộng trực tiếp các phần tử của đuôi hoặc xây tổng hậu tố.

## 7. Phân phối đồng thời và phân phối có điều kiện

### 7.1. Biết hai phân phối biên chưa đủ

Với hai biến ngẫu nhiên X,Y:

~~~text
p_(X,Y)(x,y)=P(X=x và Y=y)
~~~

Phân phối biên nhận bằng cộng:

~~~text
P(X=x)=Σ theo y của p_(X,Y)(x,y)
P(Y=y)=Σ theo x của p_(X,Y)(x,y)
~~~

Hai biến độc lập nếu mọi cặp giá trị thỏa:

~~~text
p_(X,Y)(x,y)=p_X(x)p_Y(y)
~~~

Chỉ biết p_X và p_Y không đủ suy ra xác suất giao nếu chưa biết quan hệ phụ thuộc.

Ví dụ X là một bit công bằng. Mô hình Y=X và mô hình Y=1−X đều cho Y công bằng, nhưng:

~~~text
Y=X:   P(X=Y)=1
Y=1-X: P(X=Y)=0
~~~

Các phân phối biên giống nhau mà câu trả lời về quan hệ giữa hai biến khác nhau hoàn toàn.

### 7.2. Điều kiện trên một biến cố

Với P(B)>0:

~~~text
p_(X|B)(x)=P(X=x|B)
         =P(X=x và B)/P(B)
~~~

Tử số là khối lượng xác suất còn lại ở giá trị x sau khi lọc B. Cộng các tử số theo x được P(B); chia cho cùng mẫu số biến chúng thành PMF mới tổng bằng 1.

Với X là số ngửa của hai đồng xu công bằng và B={X>=1}:

~~~text
P(B)=3/4
P(X=0|B)=0
P(X=1|B)=(1/2)/(3/4)=2/3
P(X=2|B)=(1/4)/(3/4)=1/3
~~~

Không chỉ xóa p_X(0) rồi giữ nguyên p_X(1)=1/2,p_X(2)=1/4; tổng lúc đó là 3/4, chưa phải phân phối có điều kiện.

### 7.3. Điều kiện X=x hoặc Y=y

Khi P(Y=y)>0:

~~~text
P(X=x|Y=y)=P(X=x,Y=y)/P(Y=y)
~~~

Đây vẫn là cùng công thức, chỉ thay B bằng biến cố {Y=y}. Không dùng P(Y=y|X=x) trực tiếp làm đáp án nếu chưa đổi chiều bằng xác suất giao hoặc Bayes.

Nếu điều kiện không chỉ phụ thuộc X, không thể luôn lọc một bảng p_X(x) để xử lý. Hai kết quả cùng giá trị X có thể một kết quả thỏa B, một kết quả không thỏa; cần giữ thêm thông tin hoặc tính các trọng số giao.

Ví dụ tổng số thành công X=1 trong ba lần không cho biết thành công nằm ở hai lần đầu hay chỉ ở lần thứ ba. Nếu B liên quan hai lần đầu, bảng tổng số thành công cuối cùng đơn lẻ đã mất thông tin cần thiết.

### 7.4. Một giá trị trung bình không thay cho phân phối

Với biến rời rạc hữu hạn:

~~~text
E[X]=Σ x p_X(x)
~~~

Đây là trung bình có trọng số, không nhất thiết là giá trị X có thể nhận. [ProbabilityCourse — Expectation](https://www.probabilitycourse.com/chapter3/3_2_2_expectation.php) nêu định nghĩa này.

Hai phân phối:

~~~text
X luôn bằng 1
Y bằng 0 hoặc 2, mỗi giá trị xác suất 1/2
~~~

đều có kỳ vọng 1, nhưng P(X>=2)=0, P(Y>=2)=1/2. Không dùng mỗi kỳ vọng để trả lời một xác suất ngưỡng.

Trong điều kiện B, trung bình mới là:

~~~text
E[X|B]=Σ x P(X=x|B)
~~~

Với hai đồng xu công bằng và biết ít nhất một ngửa:

~~~text
E[X|B]=1×(2/3)+2×(1/3)=4/3
~~~

Kỳ vọng hữu ích khi đề yêu cầu giá trị trung bình; bài hỏi cả phân phối hoặc xác suất cụ thể thường cần thêm thông tin.


## 8. DP xác suất theo số lần thành công

Giả sử n phép thử độc lập, phép thứ i thành công với xác suất p_i. Gọi X_i là số thành công trong i phép thử đầu.

Trạng thái:

~~~text
dp_i[j]=P(X_i=j)
~~~

Ban đầu chưa thực hiện phép thử nào:

~~~text
dp_0[0]=1
các giá trị khác bằng 0
~~~

Khi thêm phép thử i+1:

~~~text
dp_(i+1)[j] += dp_i[j]×(1-p_(i+1))
dp_(i+1)[j+1] += dp_i[j]×p_(i+1)
~~~

Mỗi trạng thái cũ tách thành thất bại hoặc thành công. Tính độc lập bảo đảm xác suất của lần tiếp theo vẫn là p_(i+1), không phụ thuộc toàn bộ đường đi đã tạo trạng thái j.

### 8.1. Vì sao được cộng?

Một kết quả có j thành công sau i+1 lần rơi vào một trong hai trường hợp rời nhau:

~~~text
trước đó có j thành công, lần mới thất bại
trước đó có j-1 thành công, lần mới thành công
~~~

Không có một đường kết quả bị thuộc cả hai trường hợp, nên có thể cộng xác suất.

Viết theo dạng nhận vào:

~~~text
dp_(i+1)[j]
=dp_i[j]×(1-p_(i+1))+dp_i[j-1]×p_(i+1)
~~~

Các chỉ số ngoài 0..i được hiểu có xác suất 0.

### 8.2. Ví dụ hai xác suất khác nhau

Với p_1=0.8,p_2=0.3:

~~~text
sau lần 1:
dp[0]=0.2
dp[1]=0.8

sau lần 2:
dp[0]=0.2×0.7=0.14
dp[1]=0.8×0.7+0.2×0.3=0.62
dp[2]=0.8×0.3=0.24
~~~

Kết quả trùng với cộng các chuỗi sơ cấp ở mục 1.2. Tổng ba phần bằng 1.

Không áp trực tiếp công thức nhị thức với một p trung bình khi các p_i khác nhau. Cùng tổng các p_i có thể cho cùng kỳ vọng số thành công, nhưng không cho cùng phân phối.

### 8.3. Trạng thái phải giữ đủ thông tin cho chuyển tiếp

Nếu p của lần tiếp theo phụ thuộc số thành công trước, có thể dùng p(i,j) nếu đề quy định quá trình chỉ phụ thuộc i,j.

Nếu quá trình là rút không hoàn lại, xác suất thành công còn phụ thuộc số vật đã rút thuộc từng loại. Có thể mô tả bằng số thành công và số lần đã rút khi các số đó xác định được thành phần còn lại, nhưng không được giữ nguyên p_i cố định như mô hình độc lập.

Nếu hai tiền tố cùng j dẫn tới xác suất bước sau khác nhau, gộp chúng vào một trạng thái rồi dùng một hệ số chung sẽ sai. Cần thêm thông tin hoặc một cách tổng hợp có chứng minh.

## 9. Bài mẫu kết hợp biến ngẫu nhiên và điều kiện

### 9.1. Đề bài đầy đủ

Có n phép thử độc lập, mỗi phép có kết quả thành công hoặc thất bại. Xác suất thành công của phép i là c_i/100, với c_i là số nguyên.

Input:

~~~text
n m t k
c1 c2 ... cn
~~~

Giới hạn:

~~~text
0<=n<=100
0<=m<=n
0<=t<=m
0<=k<=n+1
0<=ci<=100
~~~

Biết rằng trong **m phép thử đầu** có ít nhất t lần thành công. Tính xác suất tổng số thành công sau n phép thử ít nhất k.

Nếu điều kiện đã biết có xác suất 0, in:

~~~text
UNDEFINED
~~~

Nếu điều kiện có xác suất dương, in xác suất số thực. Ví dụ quy ước chấm chấp nhận sai số tuyệt đối không quá 10^(-9).

n=0 biểu diễn không có phép thử; dòng c_i khi ấy không có giá trị nào. Có đúng một kết quả rỗng với số thành công 0.

### 9.2. Viết biến cố trước

Đặt:

~~~text
X_i: số thành công trong i phép thử đầu
B={X_m>=t}
A={X_n>=k}
~~~

Cần tính:

~~~text
P(A|B)=P(X_n>=k và X_m>=t)/P(X_m>=t)
~~~

Không dùng P(X_n>=k)/P(X_m>=t) nói chung. Một kết quả đạt ngưỡng tổng có thể không đạt điều kiện trên m phép thử đầu.

Ví dụ n=3,m=2,t=1,k=1, chuỗi 001 đạt tổng ít nhất một nhưng không thuộc B. Kết quả này không được tính trong tử số.

### 9.3. Lọc tại thời điểm thông tin được xác định

Quy trình:

1. Tính phân phối X_m bằng DP thông thường trên m phép thử đầu.
2. Đặt dp[j]=0 với j<t, vì các tiền tố ấy không thỏa B.
3. Tiếp tục DP cho n−m phép thử còn lại.
4. Cộng mọi dp[j] để lấy mẫu số, cộng dp[j] với j>=k để lấy tử số.
5. Chia tử cho mẫu.

Sau bước 2, chưa chuẩn hóa. Tổng dp là P(B), không nhất thiết bằng 1.

Sau khi xử lý thêm các phép thử về sau, trạng thái có ý nghĩa:

~~~text
dp[j]=P(X_i=j và B), với i>=m
~~~

Các phép thử sau m độc lập với tiền tố và với biến cố B chỉ liên quan tiền tố, nên vẫn dùng p_i ban đầu cho các chuyển tiếp. Khối lượng P(B) được phân bố lại giữa các j nhưng không đổi.

Đến cuối:

~~~text
denominator=Σ từ j=0 tới n của dp[j]=P(B)
numerator=Σ từ j=k tới n của dp[j]=P(A∩B)
~~~

Đây là cách tính xác suất giao trước, rồi chuẩn hóa một lần. Nó tránh phải giữ đồng thời hai số đếm X_m và X_n trong bảng hai chiều suốt quá trình.

### 9.4. Không lọc bằng ngưỡng tổng ở cuối

Nếu chỉ tính phân phối X_n rồi đặt các j<t bằng 0, ta đang áp điều kiện X_n>=t, khác với X_m>=t.

Thông tin “thành công trong đoạn đầu” phải được xử lý ở đúng đoạn đầu, hoặc phải giữ thêm trạng thái để phân biệt nó khi đến cuối. Việc lọc tại m tận dụng thời điểm đã đủ thông tin để quyết định B.

### 9.5. Ví dụ ba phép thử công bằng

Cho:

~~~text
n=3,m=2,t=1,k=2
ci=50 cho cả ba lần
~~~

Sau hai lần:

~~~text
dp[0]=1/4
dp[1]=1/2
dp[2]=1/4
~~~

Lọc điều kiện ít nhất một thành công trong hai lần đầu:

~~~text
dp[0]=0
dp[1]=1/2
dp[2]=1/4
tổng=3/4
~~~

Sau lần thứ ba:

~~~text
dp[0]=0
dp[1]=1/4
dp[2]=3/8
dp[3]=1/8
~~~

Tử số là 3/8+1/8=1/2, mẫu số là 3/4:

~~~text
đáp án=(1/2)/(3/4)=2/3
~~~

Không coi các số 1/4,3/8,1/8 ở trạng thái cuối là PMF có điều kiện ngay; phải chia chúng cho 3/4. Chúng là các trọng số đồng thời với B.

## 10. C++17: lọc bằng chứng rồi chuẩn hóa

### 10.1. Nhận biết điều kiện không thể xảy ra

Vì các phép thử độc lập, B={X_m>=t} có xác suất dương khi và chỉ khi trong m phép thử đầu có ít nhất t giá trị c_i>0.

Nếu có ít hơn t phép có khả năng thành công, không cách nào đạt B. Nếu có ít nhất t, tồn tại một cấu hình thành công đủ t với tích xác suất dương; B có xác suất dương.

Dùng kiểm tra tổ hợp này để phân biệt điều kiện bất khả thi, thay vì coi mọi mẫu số nhỏ hơn một epsilon tùy ý là 0.

Điều kiện này phụ thuộc giả định độc lập của bài mẫu. Trong một quá trình phụ thuộc khác, từng phép thử có khả năng thành công riêng lẻ không tự bảo đảm chúng có thể đồng thời thành công.

### 10.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, t, k;
    if (!(cin >> n >> m >> t >> k)) {
        return 0;
    }

    vector<int> percent(n);
    for (int& value : percent) {
        cin >> value;
    }

    int possibleSuccesses = 0;
    for (int i = 0; i < m; ++i) {
        if (percent[i] > 0) {
            ++possibleSuccesses;
        }
    }

    if (possibleSuccesses < t) {
        cout << "UNDEFINED\n";
        return 0;
    }

    vector<long double> dp(n + 1, 0.0L);
    vector<long double> next(n + 1, 0.0L);
    dp[0] = 1.0L;

    auto appendTrial = [&](int index) {
        fill(next.begin(), next.end(), 0.0L);

        long double success = percent[index] / 100.0L;
        long double failure = (100 - percent[index]) / 100.0L;

        // Da xu ly index phep thu truoc phep co chi so index.
        for (int j = 0; j <= index; ++j) {
            next[j] += dp[j] * failure;
            next[j + 1] += dp[j] * success;
        }

        dp.swap(next);
    };

    for (int i = 0; i < m; ++i) {
        appendTrial(i);
    }

    // Giu trong so ung voi B={X_m>=t}.
    for (int j = 0; j < t; ++j) {
        dp[j] = 0.0L;
    }

    for (int i = m; i < n; ++i) {
        appendTrial(i);
    }

    long double denominator = 0.0L;
    long double numerator = 0.0L;

    for (int j = 0; j <= n; ++j) {
        denominator += dp[j];
        if (j >= k) {
            numerator += dp[j];
        }
    }

    // Mau duong da duoc chung minh tu du lieu va mien mau.
    long double answer = numerator / denominator;
    cout << fixed << setprecision(12) << answer << '\n';
}
~~~

Input:

~~~text
3 2 1 2
50 50 50
~~~

Output kỳ vọng:

~~~text
0.666666666667
~~~

Input khác:

~~~text
3 2 1 1
50 50 50
~~~

Output kỳ vọng:

~~~text
1.000000000000
~~~

B đã bảo đảm có một thành công ở đoạn đầu, nên tổng không thể dưới 1. Lấy xác suất tổng không điều kiện 7/8 rồi chia cho 3/4 sẽ ra hơn 1; đó là dấu hiệu rõ tử số bị tính sai.

Điều kiện bất khả thi:

~~~text
3 2 1 2
0 0 50
~~~

Output kỳ vọng:

~~~text
UNDEFINED
~~~

Thành công ở phép thử thứ ba không thể cứu một điều kiện yêu cầu thành công trong hai phép đầu.

### 10.3. Chặn số học và độ phức tạp

Bảng có n+1 giá trị, mỗi vòng xử lý các số thành công có thể của tiền tố:

~~~text
thời gian O(n^2)
bộ nhớ phụ O(n)
~~~

Các trọng số không âm; trước lọc, tổng bằng 1 về mặt toán học; sau lọc, tổng bằng P(B). Không có phép trừ giữa hai số gần bằng nhau trong việc tính tử số và mẫu số của mã.

Với n<=100 và xác suất là bội của 1/100, mọi đường kết quả có xác suất dương đều ít nhất:

~~~text
(1/100)^100=10^(-200)
~~~

Mỗi khối lượng dương trong DP là tổng các đường dương, nên cũng không nhỏ hơn chặn ấy trong số học chính xác. Trên môi trường có miền biểu diễn ít nhất như IEEE 754 binary64 thông dụng, chặn này đủ để tránh dương bị hụt miền biểu diễn thành 0. long double có thể có độ rộng khác nhau giữa các trình biên dịch, nên vẫn cần biết môi trường.

Chặn trên không loại bỏ sai số làm tròn. Việc dùng long double, cộng các trọng số không âm và chỉ chia cuối giúp giảm các nguồn sai số thường gặp; không phải một tuyên bố kết quả thực thi hay bảo đảm cho mọi miền input mở rộng.

Nếu tăng n lên hàng nghìn hoặc cho xác suất nhỏ tùy ý, phải xét lại underflow và độ chính xác khi chia cho một điều kiện rất hiếm. Không giữ nguyên kết luận số học của miền mẫu.

### 10.4. Trường hợp biên của mã

- t=0: B luôn đúng; vòng lọc không xóa gì và mẫu số bằng 1 về mặt toán học.
- m=0: t buộc bằng 0; điều kiện không thêm thông tin.
- k=0: A luôn đúng; tử số bằng mẫu số khi B hợp lệ.
- k=n+1: A không thể xảy ra; tử số bằng 0.
- c_i=0 hoặc 100: một nhánh có xác suất 0, nhánh còn lại xác suất 1.
- n=0: dp[0]=1, không thực hiện phép thử; đáp án là 1 nếu k=0 và 0 nếu k=1.

Không có phép chia nguyên khi đổi phần trăm sang xác suất vì mẫu viết 100.0L. Tách success và failure từ hai số nguyên giúp cả hai nhánh dương khi c_i nằm trong 1..99, không phải trừ 1 cho một số gần 1 để tìm nhánh nhỏ.

Mảng next được xóa trước mỗi lần dùng. j+1 không vượt n vì index<=n−1 và j<=index. Đổi dp và next chỉ sau khi đã tính xong bước mới, tránh dùng giá trị vừa cập nhật của cùng phép thử.

Mã và các output trên được cung cấp để người học tự kiểm. Bài không tuyên bố đã biên dịch, thực thi hoặc đo thời gian chương trình.


## 11. Sai số số thực và ý nghĩa của mẫu số

### 11.1. Mẫu số nhỏ có thể là một biến cố hợp lệ

Nếu m=100, t=100 và mọi c_i=1 trong đoạn đầu, điều kiện “cả 100 lần đều thành công” có xác suất:

~~~text
P(B)=(0.01)^100=10^(-200)
~~~

Giá trị này rất nhỏ nhưng không bằng 0. Nếu bài đồng thời hỏi tổng có ít nhất 100 thành công với n=100, xác suất có điều kiện là 1.

Một kiểm tra:

~~~text
nếu denominator<10^(-12) thì báo không thể
~~~

sẽ nhầm biến cố hiếm thành biến cố bất khả thi. Hãy dùng tính khả thi từ cấu trúc như mã mẫu khi có thể, và phân biệt giới hạn số học với ý nghĩa toán học.

Trong miền rộng hơn, một mẫu số dương có thể bị underflow thành 0. Khi ấy kiểm tra trên biến số thực không đủ khôi phục thông tin đã mất; cần thay cách biểu diễn hoặc cách tính.

### 11.2. Tránh phép trừ gây mất chữ số có nghĩa

Nếu P(B)=1−P(không B) và B rất hiếm, P(không B) có thể được làm tròn thành 1. Trừ khỏi 1 khi ấy cho 0 dù xác suất B dương.

Khi có PMF hoặc DP tính trực tiếp B bằng tổng các khối lượng không âm, cộng trực tiếp phần cần dùng có thể ổn định hơn.

Mã bài mẫu cộng các trạng thái hợp lệ để lấy P(B), không tính nó bằng 1 trừ xác suất phần bị loại. Tử số cũng là tổng các trọng số giao, không phải hiệu hai số gần bằng nhau.

### 11.3. Chia hai số gần đúng

Nếu tử số u và mẫu số v có sai số, tỷ lệ u/v có thể nhạy khi v nhỏ. Một sai số tuyệt đối nhỏ ở mẫu số chưa chắc nhỏ so với chính mẫu số.

Do đó cần xét:

~~~text
mô hình có điều kiện hiếm tới mức nào?
trọng số được tính trực tiếp hay qua phép trừ?
kiểu số có đủ miền biểu diễn và độ chính xác không?
đề chấm sai số tuyệt đối hay tương đối?
~~~

long double là một lựa chọn hữu ích nhưng không tự chữa một công thức không ổn định, một mẫu số sai hoặc một mô hình thiếu thông tin.

Không ép một kết quả sai lớn vào [0,1] để che lỗi. Nếu chỉ có sai lệch làm tròn rất nhỏ, việc chuẩn hóa output có thể được cân nhắc sau khi đã kiểm tra bất biến; trước hết phải xác minh tử số thật sự là một phần của mẫu số.

### 11.4. Số thực, phân số và modulo là ba cách biểu diễn khác nhau

Nếu cần phân số chính xác, có thể tính các trọng số nguyên với mẫu số chung hoặc dùng phân số cùng số nguyên nhiều chữ số. Không lấy một kết quả số thực rồi kỳ vọng khôi phục đúng mọi phân số ban đầu.

Với các c_i nguyên phần trăm, một chuỗi n kết quả có trọng số:

~~~text
w=∏ ci tại vị trí thành công
  ×∏ (100-ci) tại vị trí thất bại
~~~

Xác suất chuỗi là w/100^n. Khi tính một tỷ lệ điều kiện bằng tổng trọng số nguyên, mẫu 100^n triệt tiêu giữa tử và mẫu. Nhưng w và tổng có thể vượt rất xa kiểu 64 bit.

Nếu đề yêu cầu xác suất modulo M, phép chia cần nghịch đảo phù hợp theo quy ước của đề. P(B)>0 trong số thực không tự bảo đảm biểu diễn mẫu số có nghịch đảo modulo M.

Ví dụ tỷ lệ cuối là 2/3 thì không thể biểu diễn bằng nhân nghịch đảo của 3 modulo 3. Không dùng một hàm chia modulo chung cho mọi modulus mà bỏ điều kiện khả nghịch.

### 11.5. Biến ngẫu nhiên không bị chặn cần xét phần đuôi

Số lần thử đến thành công đầu tiên có thể lớn tùy ý. Nếu chỉ lưu xác suất cho 1..K, tổng khối lượng có thể nhỏ hơn 1 vì còn xác suất vượt K.

Không chuẩn hóa tùy tiện phần đã giữ thành 1 rồi gọi đó là phân phối gốc. Việc ấy tạo phân phối có điều kiện “số lần không vượt K”.

Đề có một giới hạn số bước, điều kiện dừng hoặc một mức sai số cho phép có thể giúp xử lý phần đuôi. Phải dùng dữ kiện cụ thể đó. Bài mẫu hữu hạn n lần không có phần xác suất bị bỏ ngoài 0..n.

## 12. Thiết kế ca tự kiểm cho DP có điều kiện

### 12.1. Các ca có kết quả biết trước

| n,m,t,k | c_i | Đáp án kỳ vọng | Mục đích |
|---|---|---|---|
| 0,0,0,0 | Không có | 1 | Kết quả rỗng đạt ngưỡng 0 |
| 0,0,0,1 | Không có | 0 | Ngưỡng không thể đạt |
| 1,0,0,1 | 30 | 0.3 | Điều kiện luôn đúng |
| 2,1,1,2 | 80,30 | 0.3 | Biết lần đầu thành công |
| 2,2,1,2 | 80,30 | 12/43 | Trọng số không đều sau lọc |
| 3,2,1,2 | 50,50,50 | 2/3 | Tử số giao và mẫu số |
| 3,2,1,1 | 50,50,50 | 1 | B kéo theo A |
| 3,2,2,3 | 50,50,50 | 1/2 | Đoạn đầu buộc cả hai thành công |
| 3,2,1,2 | 0,0,50 | UNDEFINED | Điều kiện bất khả thi |
| 3,2,1,4 | 100,0,50 | 0 | B có thể, A không thể |
| 3,2,1,1 | 100,0,0 | 1 | Các phép thử tất định |

Ở dòng 2,1,1,2, sau khi biết lần đầu thành công, chỉ cần lần thứ hai thành công. Xác suất là 0.3; xác suất ban đầu của lần đầu 0.8 đã được chuẩn hóa khỏi tỷ lệ.

Ở dòng 2,2,1,2:

~~~text
P(cả hai thành công)=0.8×0.3=0.24
P(ít nhất một)=0.8+0.3-0.24=0.86
tỷ lệ=12/43
~~~

Đây là ca phát hiện việc coi ba chuỗi còn lại là đồng xác suất.

Nên thêm một ca điều kiện hiếm nhưng chắc chắn kéo theo A, như n=m=t=k=100 và mọi c_i=1. Kết quả có điều kiện bằng 1 dù P(B) rất nhỏ.

### 12.2. Vét cạn có trọng số, không chỉ đếm chuỗi

Với n<=15, duyệt mọi mask biểu diễn n kết quả. Mỗi chuỗi có trọng số xác suất:

~~~text
weight=1
với mỗi vị trí i:
    nếu bit i là thành công:
        weight*=ci/100
    ngược lại:
        weight*=(100-ci)/100
~~~

Tính hai số:

~~~text
prefixSuccesses: số thành công trong m vị trí đầu
totalSuccesses: số thành công trong cả n vị trí
~~~

Sau đó:

~~~text
nếu prefixSuccesses>=t:
    denominator+=weight
    nếu totalSuccesses>=k:
        numerator+=weight
~~~

Kết quả đối chiếu là numerator/denominator khi mẫu dương; mẫu 0 biểu diễn điều kiện bất khả thi.

Nếu chỉ đếm số mask trong tử và mẫu mà không dùng weight, bộ đối chiếu chỉ đúng khi các mask đang xét đồng xác suất. Với p_i khác 1/2, chính oracle ấy cũng có thể sai.

Để kiểm phần làm tròn riêng, có thể dùng trọng số nguyên với số nguyên nhiều chữ số cho các bộ nhỏ. Hai cách độc lập về cài đặt giúp phân biệt lỗi mô hình và sai số.

### 12.3. Bất biến theo từng giai đoạn

Trước thời điểm lọc:

~~~text
mọi dp[j]>=0
tổng dp xấp xỉ 1
dp[j]=0 khi j vượt số phép thử đã xử lý
~~~

Ngay sau lọc và trong các bước tiếp theo:

~~~text
tổng dp xấp xỉ P(B), không phải luôn bằng 1
các bước tương lai giữ nguyên tổng khối lượng
numerator<=denominator về mặt toán học
~~~

Sau chuẩn hóa:

~~~text
0<=answer<=1 trong sai số số học cho phép
tổng dp[j]/denominator xấp xỉ 1
~~~

Nếu t=0, đáp án phải trùng một DP không điều kiện. Nếu k<=t, B kéo theo tổng thành công ít nhất k, nên đáp án là 1 khi B hợp lệ.

Đổi thứ tự các phép thử **trong cùng đoạn 1..m** hoặc **trong cùng đoạn m+1..n** không đổi bài toán đếm thành công, vì các phép thử độc lập và B chỉ xét tổng trong đoạn đầu. Đổi một phép thử từ đoạn đầu sang đoạn sau có thể đổi B và đáp án.

### 12.4. Mô phỏng là đối chiếu gần đúng

Có thể sinh nhiều lượt, chỉ giữ lượt thỏa B và đo tỷ lệ thỏa A. Cách này giúp trực giác hoặc phát hiện một lỗi lớn, nhưng có dao động lấy mẫu.

Nếu B hiếm, rất ít lượt được giữ; có thể không có lượt nào dù P(B)>0. Khi đó mô phỏng không xác nhận được điều kiện bất khả thi.

Không dùng mô phỏng thay lời giải chính xác hoặc DP chỉ vì bài mang tính ngẫu nhiên. Đề thường yêu cầu sai số nhỏ có hệ thống mà một số lượt mô phỏng tùy ý không bảo đảm.

### 12.5. Đọc phản hồi hệ thống chấm

Nếu Wrong Answer ở các ca đơn giản, kiểm tra:

~~~text
A và B đã đúng ý đề chưa?
tử số có giữ điều kiện B không?
đổi phần trăm có bị chia nguyên không?
mốc lọc có đúng sau m lần không?
dữ liệu có thật sự độc lập không?
~~~

Nếu lỗi chỉ ở điều kiện hiếm, xem epsilon, underflow hoặc cách tính mẫu bằng phép trừ. Nếu Time Limit Exceeded, phân biệt số đường kết quả 2^n và số trạng thái O(n^2) của DP.

Những kiểm tra trong mục này là hướng tự thực hành. Bài không khẳng định đã chạy bộ vét cạn, mô phỏng hay một vòng QA học thuật.

## 13. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Coi mọi giá trị X đồng xác suất | Nhầm số giá trị với số kết quả sơ cấp | Cộng trọng số các kết quả về cùng giá trị |
| Dùng |A|/|Ω| khi cấu hình không đều | Xác suất sai dù đếm đúng | Xác định trọng số của từng đường |
| Dùng P(A)/P(B) tùy ý | Tử số chứa kết quả không thỏa B | Tính P(A∩B) |
| Đảo A và B trong điều kiện | Trả lời câu hỏi khác | Viết bằng lời cả hai hướng |
| Bỏ prior khi dùng Bayes | Coi các nhánh ban đầu được chọn đều | Nhân likelihood với prior |
| Nhân xác suất biên cho quá trình phụ thuộc | Bỏ ảnh hưởng tiền tố | Dùng xác suất nhánh có điều kiện |
| Giữ độc lập sau mọi điều kiện hóa | Phân phối đồng thời sai | Kiểm tra độc lập trong phân phối mới |
| Gộp các trạng thái không đủ thông tin | Xác suất chuyển không xác định | Thêm thông tin cần cho bước sau |
| Xóa trạng thái sai rồi gọi ngay phần còn lại là PMF | Tổng xác suất chưa bằng 1 | Giữ rõ trọng số giao và bước chuẩn hóa |
| Lọc điều kiện trên tiền tố ở bảng cuối không có thông tin tiền tố | Đổi B thành điều kiện khác | Lọc tại m hoặc giữ trạng thái B |
| Cộng vào mảng DP cũ sai thứ tự | Một phép thử được dùng nhiều lần | Dùng next hoặc thứ tự cập nhật đã chứng minh |
| Coi mọi mẫu <epsilon là 0 | Loại nhầm biến cố hiếm | Dùng kiểm tra khả thi và chặn số học |
| Thay mẫu 0 bằng epsilon để chia | Tạo một đáp án không có nghĩa | Theo quy ước điều kiện bất khả thi |
| Dùng trung bình thay cả phân phối | Không xác định được xác suất ngưỡng | Tính thông tin đủ cho đại lượng hỏi |
| Cắt đuôi rồi chuẩn hóa mà không nói điều kiện mới | Đổi phân phối | Giữ hoặc chặn khối lượng phần đuôi |
| Dùng chia modulo khi mẫu không khả nghịch | Biểu diễn xác suất không hợp lệ | Kiểm tra điều kiện của phép chia |

## 14. Bài tập tự luyện

Các bài độc lập. Hãy định nghĩa biến cố hoặc biến ngẫu nhiên trước khi tính.

### Bài 1 — Giao trong tử số

Gieo một xúc xắc công bằng. A là kết quả chẵn, B là kết quả ít nhất 4. Tính P(A), P(B), P(A∩B), P(A|B) và P(B|A).

Chỉ ra vì sao hai xác suất có điều kiện không nên được mặc định bằng nhau, dù trong một số bài cụ thể chúng có thể tình cờ trùng.

### Bài 2 — Thông tin khác nhau

Tung hai đồng xu công bằng độc lập. So sánh xác suất cả hai ngửa khi:

1. Biết ít nhất một lần ngửa.
2. Biết lần thứ nhất ngửa.
3. Một vị trí được chọn đều để quan sát và vị trí được quan sát là ngửa.

Nêu rõ quá trình ngẫu nhiên của câu thứ ba.

### Bài 3 — Rút không hoàn lại

Hộp có 3 bi đỏ và 2 bi xanh, rút đều hai bi liên tiếp không hoàn lại. Tính:

~~~text
P(lần hai đỏ | lần đầu xanh)
P(lần đầu xanh và lần hai đỏ)
P(lần hai đỏ)
P(lần đầu xanh | lần hai đỏ)
~~~

Dùng toàn phần cho xác suất lần hai đỏ.

### Bài 4 — Bayes có trọng số nhánh

Một quá trình chọn bộ sinh G1 với xác suất 0.6 và G2 với xác suất 0.4. Xác suất sinh ký hiệu R lần lượt là 0.25 và 0.75.

Tính xác suất sinh R. Nếu đã thấy R, tính xác suất đã chọn G2.

### Bài 5 — PMF và điều kiện

X là số ngửa trong ba lần tung công bằng độc lập. Viết PMF của X và phân phối của X khi biết X>=1. Từ phân phối mới, tính P(X>=2|X>=1).

Không coi bốn giá trị 0,1,2,3 đồng xác suất.

### Bài 6 — Cùng kỳ vọng, khác xác suất

X luôn bằng 1. Y bằng 0 hoặc 2, mỗi giá trị xác suất 1/2.

Tính E[X],E[Y],P(X>=2),P(Y>=2). Dùng kết quả để giải thích vì sao không thay một bảng phân phối bằng trung bình khi bài hỏi ngưỡng.

### Bài 7 — Tính độc lập sau điều kiện

Với hai bit công bằng độc lập, A là bit đầu bằng 1, C là bit sau bằng 1, B là có ít nhất một bit 1.

Tính P(A|B),P(C|B),P(A∩C|B) rồi kiểm tra A,C có độc lập trong điều kiện B không.

### Bài 8 — Theo dõi bảng lọc

Trong bài mẫu, dùng:

~~~text
n=3,m=2,t=1,k=2
c=[50,50,50]
~~~

Viết bảng sau hai lần, sau lọc và sau lần cuối. Ghi ý nghĩa của tổng bảng ở mỗi giai đoạn.

Nếu đặt các dp[j] với j<1 bằng 0 ở cuối một DP không lọc tại m, điều kiện được áp có còn là B ban đầu không?

### Bài 9 — Không thể xảy ra và rất hiếm

So sánh:

~~~text
n=m=100,t=100, mọi ci=1
n=m=100,t=100, có một ci=0
~~~

Ở ca thứ nhất, hỏi k=100. Xác suất điều kiện là bao nhiêu? Ở ca thứ hai, vì sao không dùng cùng phép chia?

### Bài 10 — Bộ đối chiếu nhỏ

Với n<=12, hãy thiết kế vét cạn mọi chuỗi có trọng số để so với DP. Thử c_i trong {0,20,50,80,100}, cùng các giá trị m,t,k hợp lệ.

Bộ kiểm phải phân biệt mẫu số 0 và mẫu số dương nhỏ; khi dùng số thực để so, chọn tiêu chuẩn sai số phù hợp và ghi rõ đây là đối chiếu gần đúng.

## 15. Tự đối chiếu

**Bài 1.**

~~~text
P(A)=3/6=1/2
P(B)=3/6=1/2
P(A∩B)=2/6=1/3
P(A|B)=2/3
P(B|A)=2/3
~~~

Hai hướng tình cờ bằng nhau vì P(A)=P(B), không phải vì phép điều kiện có tính đối xứng. Trong ví dụ Bayes hai hộp của bài, hai hướng đã cho các giá trị khác nhau.

**Bài 2.**

~~~text
biết ít nhất một ngửa: 1/3
biết lần đầu ngửa: 1/2
chọn đều vị trí, quan sát thấy ngửa: 1/2
~~~

Ở câu ba, Ω bao gồm cả kết quả hai lần tung và vị trí được chọn. HH có hai vị trí có thể đưa tới báo ngửa, HT và TH mỗi chuỗi chỉ có một. Đây là lý do không dùng cùng ba trọng số bằng nhau như câu một.

**Bài 3.**

~~~text
P(đỏ lần 2 | xanh lần 1)=3/4
P(xanh rồi đỏ)=(2/5)(3/4)=3/10

P(đỏ lần 2)
=(3/5)(2/4)+(2/5)(3/4)
=3/5

P(xanh lần 1 | đỏ lần 2)
=(3/10)/(3/5)=1/2
~~~

Phân hoạch theo màu lần đầu có hai nhánh rời nhau, phủ hết quá trình.

**Bài 4.**

~~~text
P(R)=0.6×0.25+0.4×0.75=0.45
P(G2|R)=(0.4×0.75)/0.45=2/3
~~~

P(R|G2)=0.75 là dữ kiện đầu vào, không phải xác suất G2 sau khi thấy R.

**Bài 5.**

~~~text
P(X=0)=1/8
P(X=1)=3/8
P(X=2)=3/8
P(X=3)=1/8
~~~

Điều kiện có xác suất 7/8. Phân phối mới ở 0,1,2,3 là:

~~~text
0,3/7,3/7,1/7
~~~

Do đó P(X>=2|X>=1)=4/7.

**Bài 6.**

~~~text
E[X]=1
E[Y]=0×(1/2)+2×(1/2)=1
P(X>=2)=0
P(Y>=2)=1/2
~~~

Kỳ vọng giống nhau không xác định toàn bộ phân phối hoặc xác suất vượt ngưỡng.

**Bài 7.**

~~~text
P(A|B)=2/3
P(C|B)=2/3
P(A∩C|B)=1/3 khác 4/9
~~~

Không độc lập sau điều kiện hóa B dù độc lập trong mô hình ban đầu.

**Bài 8.**

~~~text
sau hai lần:       [1/4,1/2,1/4,0], tổng 1
sau lọc:          [0,1/2,1/4,0],   tổng 3/4
sau lần cuối:     [0,1/4,3/8,1/8], tổng 3/4
~~~

Tử số 1/2, mẫu số 3/4, kết quả 2/3. Nếu chỉ lọc tổng cuối dưới 1, ta đang áp điều kiện X_3>=1, khác điều kiện X_2>=1.

**Bài 9.**

Ca thứ nhất có P(B)=10^(-200)>0, và B kéo theo A nên xác suất có điều kiện bằng 1. Ca thứ hai không thể có đủ 100 thành công vì một phép luôn thất bại; P(B)=0, output theo quy ước bài mẫu là UNDEFINED.

**Bài 10.**

Với mỗi chuỗi, nhân đúng xác suất của các bit, kiểm riêng số thành công ở tiền tố và toàn chuỗi, cộng trọng số cho mẫu và tử. Các ca c_i=0,100 kiểm nhánh tất định; m=0,t=0 kiểm điều kiện luôn đúng; k=n+1 kiểm biến cố mục tiêu bất khả thi.

Bộ đối chiếu phải giữ ý nghĩa của trọng số. Đếm số chuỗi đơn thuần sẽ chỉ đúng ở những bộ có trọng số đồng đều.

## 16. Tài liệu và bài luyện tiếp

- [ProbabilityCourse — Conditional Probability](https://www.probabilitycourse.com/chapter1/1_4_0_conditional_probability.php): định nghĩa xác suất có điều kiện, điều kiện mẫu số dương và cách chuẩn hóa sau thông tin.
- [ProbabilityCourse — Law of Total Probability](https://www.probabilitycourse.com/chapter1/1_4_2_total_probability.php), [Bayes' Rule](https://www.probabilitycourse.com/chapter1/1_4_3_bayes_rule.php): chia theo các nhánh và cập nhật trọng số nhánh sau quan sát.
- [ProbabilityCourse — Probability Mass Function](https://www.probabilitycourse.com/chapter3/3_1_3_pmf.php): phân phối của biến rời rạc và việc cộng xác suất trên một tập giá trị.
- [AtCoder Educational DP — I: Coins](https://atcoder.jp/contests/dp/tasks/dp_i?lang=en): luyện DP phân phối số mặt ngửa và cộng xác suất đạt đa số. Bài đó không có điều kiện trên đoạn đầu như ví dụ này; định dạng input và giới hạn cũng khác.

Khi giải một bài mới, viết rõ quá trình tạo kết quả, biến cố mục tiêu A, thông tin B và biến ngẫu nhiên được dùng làm trạng thái. Tính xác suất giao và xác suất điều kiện từ cùng một mô hình, kiểm tra mẫu dương rồi mới chuẩn hóa.

Một bảng xác suất đúng cần giữ cả ý nghĩa của từng ô và tổng khối lượng của bảng. Trước lọc, sau lọc và sau chuẩn hóa là ba giai đoạn khác nhau; hiểu rõ chúng giúp chuyển công thức xác suất có điều kiện thành DP mà vẫn giữ đúng thông tin của đề.
