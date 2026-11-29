# Xác suất có điều kiện và điều kiện xác định

Một yêu cầu API có thể chậm với xác suất thấp khi xét toàn bộ hệ thống, nhưng có xác suất chậm cao hơn nếu đã biết yêu cầu đến từ một nhóm thiết bị cụ thể. Thông tin bổ sung làm thay đổi tập trường hợp đang được xem xét.

**Xác suất có điều kiện** mô tả sự thay đổi đó. Ta tính xác suất của biến cố \(A\) khi đã biết biến cố \(B\) xảy ra, ký hiệu \(P(A\mid B)\). Định nghĩa cơ bản chỉ áp dụng khi \(P(B)>0\); đây là điều kiện toán học cần kiểm tra trước khi biến đổi công thức.

Trong chương **Xác suất cơ sở**, bài học này kết nối phép giao tập hợp, phân số và lập luận về thông tin. Mục tiêu là mô hình hóa đúng điều đã biết, tính đúng mẫu số và nhận diện khi một biểu thức xác suất chưa được xác định.

## 1. Tại sao thông tin mới làm thay đổi xác suất?

Gieo một xúc xắc cân bằng. Đặt:

\[
A=\{\text{kết quả chẵn}\}=\{2,4,6\}.
\]

Khi chưa có thông tin gì thêm:

\[
P(A)=\frac36=\frac12.
\]

Bây giờ biết kết quả lớn hơn 3. Thông tin đó tương ứng với:

\[
B=\{4,5,6\}.
\]

Trong ba kết quả còn phù hợp với thông tin, có hai kết quả chẵn là 4 và 6. Vì các mặt ban đầu đồng khả năng:

\[
P(A\mid B)=\frac23.
\]

Phép điều kiện hóa thực hiện hai việc:

1. Chỉ giữ những kết quả phù hợp với \(B\).
2. Chuẩn hóa lại xác suất trong phần được giữ để tổng bằng 1.

Thông tin \(B\) không thay đổi mặt xúc xắc đã xuất hiện. Nó thay đổi cách ta đánh giá những khả năng còn phù hợp với điều đã biết.

## 2. Định nghĩa và điều kiện xác định

Xét một không gian xác suất với các biến cố \(A,B\). Nếu:

\[
P(B)>0,
\]

thì xác suất có điều kiện của \(A\) khi biết \(B\) là:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}.}
\]

Ở đây:

- \(B\) là điều kiện đã biết.
- \(A\cap B\) là trường hợp cả điều cần xét và điều đã biết cùng đúng.
- \(P(B)\) là khối xác suất dùng làm mốc so sánh mới.

Vì \(A\cap B\subseteq B\), ta có:

\[
0\le P(A\cap B)\le P(B).
\]

Chia cho số dương \(P(B)\) cho:

\[
0\le P(A\mid B)\le1.
\]

### 2.1. Không cần \(P(A)>0\)

Điều kiện định nghĩa nằm ở biến cố **sau dấu gạch**, tức \(B\). Biến cố \(A\) có thể có xác suất 0.

Nếu \(P(A\cap B)=0\) và \(P(B)>0\), thì:

\[
P(A\mid B)=0.
\]

Đây là một giá trị được xác định đầy đủ. Nó khác với trường hợp mẫu số bằng 0.

### 2.2. Không bắt buộc \(A\subseteq B\)

\(A\) có thể chứa cả những kết quả nằm ngoài \(B\). Khi đã biết \(B\), chỉ phần \(A\cap B\) còn liên quan.

Trong ví dụ xúc xắc, \(A=\{2,4,6\}\) không nằm hoàn toàn trong \(B=\{4,5,6\}\). Kết quả 2 bị loại bởi thông tin đã biết; vì vậy tử số chỉ tính 4 và 6.

## 3. Khi điều kiện có xác suất bằng 0

Nếu \(P(B)=0\), tính đơn điệu cho \(P(A\cap B)=0\). Công thức sẽ đòi hỏi:

\[
\frac00,
\]

là một biểu thức không xác định. Không được gán nó bằng 0 hoặc 1.

Ví dụ, gieo xúc xắc sáu mặt và đặt \(B=\{\text{ra số 7}\}\). Biến cố này không thể xảy ra trong mô hình, nên không có phân bố xác suất sau khi giới hạn vào \(B\) bằng công thức cơ bản.

### 3.1. Không rỗng chưa đủ để có xác suất dương

Trong một mô hình hữu hạn đồng khả năng mà mọi kết quả sơ cấp đều có xác suất dương, một biến cố có xác suất dương khi và chỉ khi nó không rỗng.

Nhưng trong mô hình tổng quát, một tập không rỗng có thể mang xác suất 0. Ví dụ:

\[
\Omega=\{a,b,c\},\qquad
P(\{a\})=\frac12,\quad P(\{b\})=\frac12,\quad P(\{c\})=0.
\]

Tập \(B=\{c\}\) không rỗng nhưng vẫn không thể dùng làm điều kiện trong công thức tỷ số.

### 3.2. Trường hợp biến liên tục cần một khái niệm mở rộng

Với một biến ngẫu nhiên liên tục, một giá trị cụ thể có thể có xác suất 0 dù vẫn thuộc miền giá trị. Các biểu thức dạng “biết \(X=x\)” có thể được xử lý bằng mật độ hoặc những định nghĩa xác suất có điều kiện tổng quát hơn.

Đó là phần mở rộng của lý thuyết. Trong bài này, khi dùng công thức \(P(A\cap B)/P(B)\), luôn yêu cầu \(P(B)>0\). Không lấy công thức cơ bản để chia cho một xác suất bằng 0.

## 4. Công thức đếm trong mô hình hữu hạn đồng khả năng

Nếu \(\Omega\) hữu hạn và mọi kết quả sơ cấp đồng khả năng, thì:

\[
P(A\cap B)=\frac{|A\cap B|}{|\Omega|},
\qquad
P(B)=\frac{|B|}{|\Omega|}.
\]

Với \(B\ne\varnothing\), rút gọn cho:

\[
\boxed{P(A\mid B)=\frac{|A\cap B|}{|B|}.}
\]

Mẫu số là số trường hợp **phù hợp với điều kiện**, không phải số trường hợp của toàn bộ không gian mẫu.

### 4.1. Ví dụ hai xúc xắc

Gieo hai xúc xắc độc lập và cân bằng, ghi cặp có thứ tự \((x,y)\). Đặt:

\[
A=\{x+y=8\},\qquad B=\{x=3\}.
\]

Có sáu cặp trong \(B\):

\[
(3,1),(3,2),(3,3),(3,4),(3,5),(3,6).
\]

Chỉ \((3,5)\) đồng thời thuộc \(A\). Vì thế:

\[
P(A\mid B)=\frac16.
\]

Nếu chưa biết \(B\), tổng 8 có năm cặp nên \(P(A)=5/36\). Điều kiện đã thay đổi không gian tham chiếu từ 36 cặp xuống sáu cặp.

### 4.2. Giới hạn của công thức đếm

Nếu các kết quả sơ cấp không đồng khả năng, không thể chỉ chia số phần tử.

Giả sử:

\[
\Omega=\{a,b,c,d\},
\]

với xác suất lần lượt là \(0{,}4;0{,}3;0{,}2;0{,}1\). Lấy:

\[
B=\{b,c,d\},\qquad A=\{c,d\}.
\]

Ta có:

\[
P(A\mid B)=\frac{0{,}2+0{,}1}{0{,}3+0{,}2+0{,}1}=\frac12.
\]

Tỷ lệ số phần tử \(|A\cap B|/|B|=2/3\) sai trong mô hình này. Sau khi giới hạn vào \(B\), các xác suất mới của \(b,c,d\) là \(1/2,1/3,1/6\), vẫn không đều.

## 5. Ví dụ bảng dữ liệu: cùng một giao, ba câu hỏi khác nhau

Một tập nhật ký gồm 300 yêu cầu được chia như sau. Chọn đều một yêu cầu trong tập nhật ký này:

| Nhóm yêu cầu | Chậm | Nhanh | Tổng |
|---|---:|---:|---:|
| Thiết bị di động | 30 | 70 | 100 |
| Trình duyệt máy tính | 20 | 180 | 200 |
| Tổng | 50 | 250 | 300 |

Đặt:

\[
A=\{\text{yêu cầu chậm}\},
\qquad
B=\{\text{yêu cầu từ thiết bị di động}\}.
\]

### 5.1. Xác suất giao

Câu hỏi: một yêu cầu được chọn có vừa chậm vừa đến từ di động không?

\[
P(A\cap B)=\frac{30}{300}=0{,}1.
\]

### 5.2. Xác suất chậm khi biết là yêu cầu di động

Bây giờ chỉ xét 100 yêu cầu di động:

\[
P(A\mid B)=\frac{30}{100}=0{,}3.
\]

### 5.3. Xác suất đến từ di động khi biết yêu cầu chậm

Bây giờ chỉ xét 50 yêu cầu chậm:

\[
P(B\mid A)=\frac{30}{50}=0{,}6.
\]

Cả ba phép tính đều dùng số 30 ở tử, nhưng mẫu số khác nhau vì điều đã biết khác nhau.

Do đó, nói chung:

\[
P(A\mid B)\ne P(B\mid A),
\qquad
P(A\mid B)\ne P(A\cap B).
\]

Không thể đảo điều kiện chỉ bằng cách đổi thứ tự ký hiệu. Việc chuyển từ \(P(A\mid B)\) sang \(P(B\mid A)\) cần thêm xác suất nền tương ứng.

## 6. Các quy tắc xác suất bên trong một điều kiện cố định

Giữ \(B\) với \(P(B)>0\). Ánh xạ:

\[
A\longmapsto P(A\mid B)
\]

hoạt động như một phân bố xác suất mới trên phần thông tin phù hợp với \(B\).

### 6.1. Biến cố chắc chắn và bất khả thi

\[
P(\Omega\mid B)=1,
\qquad
P(B\mid B)=1,
\qquad
P(\varnothing\mid B)=0.
\]

Biết \(B\) xảy ra thì bản thân \(B\) chắc chắn đúng trong mô hình có điều kiện.

### 6.2. Biến cố bù

Với \(A^c=\Omega\setminus A\):

\[
\boxed{P(A^c\mid B)=1-P(A\mid B).}
\]

Trong bảng nhật ký, xác suất nhanh khi biết yêu cầu di động là:

\[
1-P(\text{chậm}\mid\text{di động})=1-0{,}3=0{,}7.
\]

### 6.3. Quy tắc hợp

\[
P(A\cup C\mid B)
=P(A\mid B)+P(C\mid B)-P(A\cap C\mid B).
\]

Tất cả các hạng đều dùng **cùng điều kiện \(B\)**. Không thể thay một hạng bằng xác suất không điều kiện mà không có lý do bổ sung.

Nếu \(A\cap C=\varnothing\), hạng giao bằng 0 và có thể cộng trực tiếp.

### 6.4. Hệ quả của bao hàm

Nếu \(B\subseteq A\) và \(P(B)>0\), thì \(A\cap B=B\), nên:

\[
P(A\mid B)=1.
\]

Nếu \(A\cap B=\varnothing\) và \(P(B)>0\), thì:

\[
P(A\mid B)=0.
\]

Trong mô hình hữu hạn mà mọi kết quả sơ cấp có xác suất dương, các giá trị 1 và 0 này còn phản ánh trực tiếp bao hàm hoặc rời nhau. Trong mô hình có kết quả xác suất 0, có thể tồn tại ngoại lệ trên một tập xác suất 0, nên không suy ngược máy móc từ xác suất sang quan hệ tập hợp tuyệt đối.

## 7. Quy tắc nhân và sự kiện nhiều bước

Từ định nghĩa, với \(P(B)>0\):

\[
\boxed{P(A\cap B)=P(B)P(A\mid B).}
\]

Nếu \(P(A)>0\), cũng có:

\[
P(A\cap B)=P(A)P(B\mid A).
\]

Hai công thức tính cùng một xác suất giao nhưng mô tả hai thứ tự cập nhật thông tin.

### 7.1. Rút hai thẻ không hoàn lại

Hộp có năm thẻ đỏ, ba thẻ xanh. Rút hai thẻ liên tiếp, mỗi lần chọn đều trong các thẻ còn lại.

Đặt:

\[
R_1=\{\text{lần đầu đỏ}\},\qquad
R_2=\{\text{lần hai đỏ}\}.
\]

Ta có:

\[
P(R_1)=\frac58.
\]

Biết lần đầu đã lấy một thẻ đỏ, hộp còn bốn đỏ và ba xanh:

\[
P(R_2\mid R_1)=\frac47.
\]

Vì thế:

\[
P(R_1\cap R_2)=\frac58\cdot\frac47=\frac5{14}.
\]

Nhân \(5/8\) với \(5/8\) sẽ sai, vì lần rút đầu làm thay đổi thành phần hộp. Quy tắc nhân không yêu cầu hai biến cố độc lập; nó dùng xác suất có điều kiện để phản ánh sự phụ thuộc.

### 7.2. Quy tắc chuỗi

Với ba biến cố, nếu các điều kiện ở mẫu có xác suất dương:

\[
P(A\cap B\cap C)
=P(A)P(B\mid A)P(C\mid A\cap B).
\]

Tổng quát:

\[
P\left(\bigcap_{i=1}^{k}A_i\right)
=P(A_1)\prod_{i=2}^{k}
P\left(A_i\middle|\bigcap_{j=1}^{i-1}A_j\right),
\]

với yêu cầu các giao dùng làm điều kiện đều có xác suất dương.

Nếu một giao tiền tố đã có xác suất 0, giao của toàn bộ dãy cũng có xác suất 0. Khi đó nên kết luận trực tiếp, thay vì tiếp tục viết các xác suất có điều kiện với mẫu số 0.

## 8. Nhiều điều kiện cùng lúc

Ký hiệu:

\[
P(A\mid B,C)
\]

thường được dùng như cách viết ngắn của:

\[
P(A\mid B\cap C).
\]

Theo định nghĩa tỷ số:

\[
P(A\mid B\cap C)
=\frac{P(A\cap B\cap C)}{P(B\cap C)},
\]

và cần:

\[
P(B\cap C)>0.
\]

Chỉ biết \(P(B)>0\) và \(P(C)>0\) chưa đủ. Hai biến cố có thể rời nhau. Ví dụ, trên xúc xắc cân bằng, \(B=\{\text{chẵn}\}\), \(C=\{\text{lẻ}\}\) đều có xác suất \(1/2\), nhưng không thể đồng thời đúng.

### 8.1. Cập nhật tuần tự nhất quán

Nếu \(P(B\cap C)>0\), trước tiên điều kiện theo \(B\), sau đó tiếp tục điều kiện theo \(C\), sẽ cho cùng kết quả với điều kiện trực tiếp theo \(B\cap C\):

\[
\frac{P(A\cap C\mid B)}{P(C\mid B)}
=\frac{P(A\cap B\cap C)}{P(B\cap C)}.
\]

Điều này khác với việc nhân hai xác suất \(P(A\mid B)\) và \(P(A\mid C)\). Không có quy tắc tổng quát nào cho phép lấy tích đó để biểu diễn việc biết đồng thời hai thông tin.

## 9. Quan hệ với độc lập và nguyên nhân

### 9.1. Độc lập nghĩa là điều kiện không làm thay đổi xác suất

Khi \(P(B)>0\), hai biến cố \(A,B\) độc lập khi và chỉ khi:

\[
P(A\mid B)=P(A).
\]

Đẳng thức này tương đương với:

\[
P(A\cap B)=P(A)P(B).
\]

Dạng tích có ý nghĩa cả khi một biến cố có xác suất 0; dạng xác suất có điều kiện vẫn cần kiểm tra mẫu số.

Trong bảng nhật ký:

\[
P(\text{chậm})=\frac{50}{300}=\frac16,
\]

trong khi:

\[
P(\text{chậm}\mid\text{di động})=0{,}3.
\]

Hai giá trị khác nhau, nên hai biến cố không độc lập trong mô hình chọn đều từ tập nhật ký đó.

### 9.2. Có điều kiện không có nghĩa là xảy ra sau

\(P(A\mid B)\) chỉ diễn đạt thông tin \(B\) đã biết. \(B\) có thể là sự kiện xảy ra trước, đồng thời hoặc sau \(A\).

Ví dụ, biết một tác vụ cuối cùng thất bại có thể làm ta đánh giá lại xác suất rằng trước đó nó đã truy cập một máy chủ lỗi. Ta đang suy luận từ thông tin quan sát được, không làm thay đổi quá khứ.

### 9.3. Liên hệ thống kê không tự chứng minh quan hệ nhân quả

Nếu yêu cầu di động có tỷ lệ chậm cao hơn, chưa thể kết luận loại thiết bị tự nó gây chậm. Hai nhóm có thể khác về vị trí mạng, loại tác vụ hoặc thời điểm truy cập.

Xác suất có điều kiện mô tả phân bố trong nhóm được chọn. Muốn kết luận về tác động của một can thiệp, cần mô hình hoặc thiết kế nghiên cứu phù hợp hơn.

## 10. Điều kiện hóa theo nhóm và xác suất toàn bộ

Giả sử các biến cố \(B_1,\ldots,B_k\) tạo thành một phân hoạch của không gian mẫu: đôi một rời nhau và hợp lại thành \(\Omega\). Với mỗi nhóm có xác suất dương:

\[
P(A\cap B_i)=P(B_i)P(A\mid B_i).
\]

Cộng các phần rời nhau cho:

\[
P(A)=\sum_{i:\,P(B_i)>0}P(B_i)P(A\mid B_i).
\]

Các nhóm xác suất 0 đóng góp xác suất giao bằng 0 và được bỏ khỏi tổng tỷ số này, không cần gán giá trị tùy tiện cho xác suất có điều kiện trong nhóm đó.

Trong bảng nhật ký:

\[
\begin{aligned}
P(\text{chậm})
&=P(\text{di động})P(\text{chậm}\mid\text{di động})\\
&\quad+P(\text{máy tính})P(\text{chậm}\mid\text{máy tính})\\
&=\frac13\cdot\frac3{10}+\frac23\cdot\frac1{10}\\
&=\frac16.
\end{aligned}
\]

Đây là trung bình có trọng số theo kích thước nhóm. Trung bình đơn giản \((0{,}3+0{,}1)/2=0{,}2\) sai vì hai nhóm không có cùng xác suất.

## 11. Mô tả thông tin phải chính xác

Xét hai bit được sinh độc lập và cân bằng:

\[
\Omega=\{00,01,10,11\}.
\]

Gọi \(A\) là biến cố bit đầu bằng 1.

### 11.1. Biết có ít nhất một bit 1

Điều kiện là:

\[
B=\{01,10,11\}.
\]

Hai kết quả \(10,11\) làm \(A\) đúng, nên:

\[
P(A\mid B)=\frac23.
\]

### 11.2. Biết bit thứ hai bằng 1

Điều kiện bây giờ là:

\[
C=\{01,11\}.
\]

Chỉ \(11\) làm \(A\) đúng, nên:

\[
P(A\mid C)=\frac12.
\]

Hai thông tin nghe gần nhau nhưng mô tả hai tập khác nhau. Điều kiện cần được dịch thành biến cố cụ thể trước khi tính.

Nếu thông tin do một người hoặc một thuật toán chọn để tiết lộ, cần mô hình hóa cả quy tắc chọn thông tin. “Quan sát ngẫu nhiên một vị trí thấy bit 1” có thể khác với “được bảo rằng tồn tại ít nhất một bit 1”. Cơ chế quan sát quyết định các kết quả phù hợp có còn đồng khả năng hay không.

## 12. Tính từ dữ liệu và xử lý mẫu số bằng 0

Trong một tập dữ liệu hữu hạn, nếu chọn đều một bản ghi:

\[
P(A\mid B)
=\frac{\text{số bản ghi thỏa cả }A\text{ và }B}
{\text{số bản ghi thỏa }B},
\]

miễn là mẫu số dương.

Giả mã sau thể hiện rõ miền xác định:

```text
function conditionalFrequency(records, conditionA, conditionB):
    countB = 0
    countAB = 0

    for each record in records:
        if conditionB(record):
            countB = countB + 1
            if conditionA(record):
                countAB = countAB + 1

    if countB == 0:
        return UNDEFINED

    return countAB / countB  // chia theo số thực hoặc phân số
```

Trả về 0 khi `countB == 0` sẽ trộn hai tình huống khác nhau:

- Có bản ghi thỏa \(B\), nhưng không bản ghi nào đồng thời thỏa \(A\): tỷ lệ bằng 0.
- Không có bản ghi nào thỏa \(B\): tỷ lệ có điều kiện chưa được xác định trong tập dữ liệu.

Nếu dữ liệu là mẫu quan sát của một hệ thống lớn hơn, không thấy bản ghi thuộc \(B\) cũng chưa chứng minh xác suất thực của \(B\) bằng 0. Nó có thể cho thấy dữ liệu chưa đủ để ước lượng tỷ lệ trong nhóm đó.

Một báo cáo nên nêu cả tỷ lệ và số quan sát của nhóm. Tỷ lệ \(1/2\) từ hai bản ghi và tỷ lệ \(500/1000\) bằng nhau về giá trị, nhưng không cung cấp cùng mức thông tin về hệ thống bên ngoài tập mẫu.

## 13. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Dùng \(P(A\mid B)\) khi chưa kiểm tra \(P(B)\) | Xác minh \(P(B)>0\) trước khi chia hoặc rút gọn. |
| Lấy toàn bộ không gian mẫu làm mẫu số sau khi đã biết \(B\) | Mẫu số mới là khối xác suất của \(B\), hoặc \(|B|\) trong mô hình đều. |
| Đồng nhất \(P(A\mid B)\) với \(P(B\mid A)\) | Hai biểu thức đặt điều kiện khác nhau và thường có mẫu số khác nhau. |
| Lấy \(P(A)P(B)\) cho mọi giao | Phải dùng \(P(B)P(A\mid B)\), trừ khi đã biết độc lập. |
| Gán xác suất có điều kiện bằng 0 khi điều kiện bất khả thi | Công thức tỷ số chưa xác định; không có giá trị mặc định bằng 0. |
| Đếm phần tử trong một mô hình không đều | Cộng trọng số xác suất của các kết quả trước khi chuẩn hóa. |
| Cho rằng \(P(B)>0,P(C)>0\) bảo đảm điều kiện đồng thời hợp lệ | Cần kiểm tra \(P(B\cap C)>0\). |
| Suy ra nguyên nhân chỉ từ một tỷ lệ có điều kiện | Cần phân biệt mô tả nhóm quan sát với tác động của một can thiệp. |

## 14. Bài tập tự kiểm tra

### Bài 1: Xúc xắc có điều kiện

Gieo xúc xắc cân bằng. Biết kết quả ít nhất là 4. Tính xác suất kết quả là số nguyên tố.

**Gợi ý đối chiếu:** Điều kiện cho tập \(\{4,5,6\}\); chỉ 5 là số nguyên tố. Xác suất bằng \(1/3\).

### Bài 2: Phân biệt giao và điều kiện

Chọn đều một số từ 1 đến 12. Gọi \(A\) là chia hết cho 2, \(B\) là chia hết cho 3. Tính \(P(A\cap B)\), \(P(A\mid B)\), \(P(B\mid A)\).

**Gợi ý đối chiếu:** Giao gồm \(\{6,12\}\); \(B\) có bốn phần tử và \(A\) có sáu. Các kết quả lần lượt là \(1/6,1/2,1/3\).

### Bài 3: Hai điều kiện không thể đồng thời đúng

Chọn đều một số từ 1 đến 10. Đặt \(B=\{\text{số nhỏ hơn 3}\}\), \(C=\{\text{số lớn hơn 8}\}\). Biểu thức \(P(A\mid B\cap C)\) có xác định theo công thức tỷ số không?

**Gợi ý đối chiếu:** Không. Mỗi điều kiện riêng có xác suất dương, nhưng \(B\cap C=\varnothing\), nên mẫu số bằng 0.

### Bài 4: Rút không hoàn lại

Hộp có ba thẻ đỏ và hai thẻ xanh. Rút hai thẻ không hoàn lại. Tính xác suất lần hai xanh khi biết lần đầu đỏ, rồi tính xác suất lần đầu đỏ và lần hai xanh.

**Gợi ý đối chiếu:** Sau lần đầu đỏ, còn hai xanh trong bốn thẻ, nên xác suất có điều kiện bằng \(1/2\). Xác suất giao bằng \((3/5)(1/2)=3/10\).

### Bài 5: Không có quan sát trong nhóm

Trong một tập nhật ký, không có yêu cầu nào từ khu vực \(B\). Một chương trình báo tỷ lệ lỗi có điều kiện theo khu vực đó bằng 0. Kết luận này có phù hợp với định nghĩa không?

**Gợi ý đối chiếu:** Không. Mẫu số bằng 0 nên tỷ lệ chưa xác định trong tập nhật ký. Cần trả trạng thái thiếu dữ liệu hoặc chưa xác định, thay vì biểu diễn như một nhóm đã quan sát và không có lỗi.

## 15. Những điều cần nắm vững

Xác suất có điều kiện là phép giới hạn vào thông tin đã biết rồi chuẩn hóa lại. Định nghĩa \(P(A\mid B)=P(A\cap B)/P(B)\) chỉ áp dụng khi \(P(B)>0\). Giá trị 0 của một xác suất đã xác định khác hoàn toàn với biểu thức chưa xác định do mẫu số 0.

Khi tính, cần nêu rõ điều kiện, giữ đúng không gian tham chiếu và phân biệt xác suất giao với hai hướng điều kiện. Quy tắc nhân và quy tắc chuỗi giúp phân tích các quá trình nhiều bước mà không cần giả định độc lập.

Cách diễn đạt thông tin, cơ chế quan sát và trọng số của kết quả đều có thể ảnh hưởng đáp án. Kiểm tra các yếu tố này trước phép tính là một phần của lập luận toán học, đồng thời giúp tránh lỗi khi triển khai tỷ lệ có điều kiện trong phần mềm và báo cáo dữ liệu.