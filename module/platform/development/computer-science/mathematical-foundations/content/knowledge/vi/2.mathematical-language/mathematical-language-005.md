# Khoảng, đoạn, giá trị tuyệt đối và khoảng cách

Trong toán học cho khoa học máy tính, ta thường cần mô tả một giá trị nằm trong miền nào, đo độ lệch giữa hai giá trị, hoặc xác định một kết quả có đủ gần với mục tiêu hay không. Khoảng và đoạn biểu diễn miền giá trị; giá trị tuyệt đối biểu diễn độ lớn của một số có dấu; khoảng cách đo mức tách biệt giữa hai điểm. Đây là những công cụ cơ bản khi mô hình hóa dữ liệu số, kiểm tra điều kiện, phân tích sai số và thiết kế thuật toán.

Bài học thuộc module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, nơi người học xây dựng ngôn ngữ toán học để mô hình hóa vấn đề, lập luận về tính đúng đắn và phân tích thuật toán. Ta tập trung vào các số thực trên trục số, sau đó liên hệ với miền dữ liệu và chương trình.

## 1. Trục số và miền giá trị

Tập số thực được ký hiệu là \(\mathbb{R}\). Mỗi số thực tương ứng với một điểm trên trục số. Với hai số thực \(a\) và \(b\), nếu \(a < b\), điểm biểu diễn \(a\) nằm bên trái điểm biểu diễn \(b\).

Một miền giá trị là tập hợp các số thỏa mãn một hoặc nhiều điều kiện. Chẳng hạn:

- \(x \ge 0\) mô tả mọi số thực không âm.
- \(2 < x < 5\) mô tả các số thực nằm giữa 2 và 5, không lấy hai đầu mút.
- \(2 \le x \le 5\) mô tả các số thực từ 2 đến 5, có lấy cả hai đầu mút.

Khoảng và đoạn là cách viết ngắn gọn, trực quan cho các miền như vậy. Chúng đặc biệt hữu ích khi mô tả giới hạn đầu vào, miền tìm kiếm, ngưỡng chấp nhận và phạm vi kết quả.

## 2. Khoảng, đoạn và cách viết đầu mút

Trong bài học này, ta dùng **khoảng mở** cho miền không chứa hai đầu mút và **đoạn** cho miền chứa cả hai đầu mút. Ngoặc tròn biểu thị đầu mút không được lấy; ngoặc vuông biểu thị đầu mút được lấy.

| Ký hiệu | Điều kiện tương đương | Ý nghĩa |
|---|---|---|
| \((a,b)\) | \(a < x < b\) | Khoảng mở, không chứa \(a\) và \(b\) |
| \([a,b]\) | \(a \le x \le b\) | Đoạn đóng, chứa cả \(a\) và \(b\) |
| \([a,b)\) | \(a \le x < b\) | Nửa khoảng, lấy \(a\), bỏ \(b\) |
| \((a,b]\) | \(a < x \le b\) | Nửa khoảng, bỏ \(a\), lấy \(b\) |

Ví dụ, với \(a=2\), \(b=5\):

- \(x \in (2,5)\) nghĩa là \(2 < x < 5\). Hai giá trị 2 và 5 không thuộc miền.
- \(x \in [2,5]\) nghĩa là \(2 \le x \le 5\). Cả 2 và 5 đều thuộc miền.
- \(x \in [2,5)\) nghĩa là 2 được chấp nhận, còn 5 bị loại.

Có thể hình dung hai kiểu đầu mút như sau:

~~~text
Khoảng mở (a, b):
       o----------------o
       a                b

Đoạn đóng [a, b]:
       ●----------------●
       a                b

Nửa khoảng [a, b):
       ●----------------o
       a                b
~~~

Trong hình, vòng tròn rỗng biểu thị đầu mút không thuộc miền; chấm đặc biểu thị đầu mút thuộc miền.

### 2.1. Khoảng không bị chặn

Một miền có thể kéo dài vô hạn về một phía hoặc cả hai phía:

| Ký hiệu | Điều kiện | Mô tả |
|---|---|---|
| \((-\infty,a)\) | \(x < a\) | Mọi số nhỏ hơn \(a\) |
| \((-\infty,a]\) | \(x \le a\) | Mọi số không lớn hơn \(a\) |
| \((a,+\infty)\) | \(x > a\) | Mọi số lớn hơn \(a\) |
| \([a,+\infty)\) | \(x \ge a\) | Mọi số không nhỏ hơn \(a\) |
| \((-\infty,+\infty)\) | \(x \in \mathbb{R}\) | Toàn bộ trục số thực |

Vô cực không phải là một số thực nên không thể là phần tử đầu mút được lấy. Vì vậy, ký hiệu với \(-\infty\) hoặc \(+\infty\) luôn dùng ngoặc tròn ở phía vô cực, chẳng hạn \([a,+\infty)\).

### 2.2. Trường hợp đặc biệt

Nếu hai đầu mút bằng nhau:

- \([a,a]\) chỉ chứa một phần tử là \(a\), tức \(\{a\}\).
- \((a,a)\), \([a,a)\) và \((a,a]\) đều là tập rỗng.
- Nếu cận dưới lớn hơn cận trên, chẳng hạn \([5,2]\), miền cũng là tập rỗng theo cách hiểu thông thường.

Những trường hợp này quan trọng khi xử lý dữ liệu biên. Một thuật toán có thể thu hẹp miền tìm kiếm đến một điểm duy nhất hoặc làm miền trở thành rỗng; hai trạng thái đó mang ý nghĩa khác nhau.

## 3. Biểu diễn miền bằng bất đẳng thức và tập hợp

Ký hiệu khoảng có thể chuyển đổi qua lại với bất đẳng thức. Ví dụ:

\[
x \in [3,8) \iff 3 \le x < 8
\]

Cũng có thể viết miền dưới dạng mô tả tập hợp:

\[
[3,8) = \{x \in \mathbb{R} \mid 3 \le x < 8\}
\]

Cách viết này làm rõ hai thành phần: miền nền là \(\mathbb{R}\), còn điều kiện lọc là \(3 \le x < 8\).

Khi kết hợp nhiều điều kiện, ta thường dùng phép giao và phép hợp:

- **Giao** \(A \cap B\): các phần tử đồng thời thuộc cả \(A\) và \(B\).
- **Hợp** \(A \cup B\): các phần tử thuộc \(A\), thuộc \(B\), hoặc thuộc cả hai.

Ví dụ, cho \(A=[1,6]\) và \(B=(4,9)\):

\[
A \cap B = (4,6]
\]

vì các giá trị chung phải lớn hơn 4 và không vượt quá 6. Trong khi đó:

\[
A \cup B = [1,9)
\]

vì hai miền chồng lên nhau và hợp của chúng kéo dài từ 1 đến trước 9.

Nếu một điều kiện cho phép hai miền rời nhau, kết quả có thể là hợp của hai khoảng. Chẳng hạn:

\[
x \le -2 \quad \text{hoặc} \quad x \ge 3
\]

được biểu diễn bởi:

\[
(-\infty,-2] \cup [3,+\infty)
\]

Cách biểu diễn bằng tập hợp giúp tránh nhầm lẫn giữa “và” với “hoặc”, nhất là khi điều kiện có nhiều nhánh.

## 4. Giá trị tuyệt đối: độ lớn không phụ thuộc dấu

Với số thực \(x\), giá trị tuyệt đối của \(x\), ký hiệu \(|x|\), là khoảng cách từ \(x\) đến 0 trên trục số:

\[
|x| =
\begin{cases}
x, & x \ge 0,\\
-x, & x < 0.
\end{cases}
\]

Do đó:

- \(|7|=7\).
- \(|-7|=7\).
- \(|0|=0\).

Giá trị tuyệt đối luôn không âm. Nó giữ lại độ lớn và bỏ qua dấu của số. Ví dụ, số dư \(-4\) và \(4\) có giá trị tuyệt đối bằng nhau vì chúng cách 0 cùng một khoảng.

### 4.1. Các tính chất cơ bản

Với \(x,y \in \mathbb{R}\), ta có:

1. **Không âm:** \(|x| \ge 0\).
2. **Bằng 0 khi và chỉ khi:** \(|x|=0 \iff x=0\).
3. **Đối xứng:** \(|-x|=|x|\).
4. **Tích:** \(|xy|=|x||y|\).
5. **Thương:** nếu \(y \ne 0\), \(\left|\frac{x}{y}\right|=\frac{|x|}{|y|}\).
6. **Bất đẳng thức tam giác:** \(|x+y| \le |x|+|y|\).

Bất đẳng thức tam giác nói rằng độ lớn của tổng không vượt quá tổng độ lớn của từng số. Ví dụ, \(|5+(-8)|=3\), còn \(|5|+|-8|=13\), nên \(3 \le 13\).

Một lưu ý về ký hiệu: \(|x|\) thường là giá trị tuyệt đối khi \(x\) là số; \(|A|\) đôi khi biểu thị số phần tử của tập hữu hạn \(A\). Cần dựa vào kiểu đối tượng và ngữ cảnh để đọc đúng ký hiệu.

### 4.2. Giải bất đẳng thức có giá trị tuyệt đối

Giả sử \(r \ge 0\). Từ định nghĩa hình học của giá trị tuyệt đối, ta có:

\[
|x| < r \iff -r < x < r
\]

\[
|x| \le r \iff -r \le x \le r
\]

\[
|x| > r \iff x < -r \text{ hoặc } x > r
\]

\[
|x| \ge r \iff x \le -r \text{ hoặc } x \ge r
\]

Ví dụ:

\[
|x-4| \le 2
\]

tương đương:

\[
-2 \le x-4 \le 2
\]

Cộng 4 vào cả ba vế:

\[
2 \le x \le 6
\]

Vậy nghiệm là \(x \in [2,6]\).

Nếu đổi dấu thành \(|x-4|<2\), hai đầu mút không được lấy và nghiệm là \(x \in (2,6)\).

Điều kiện \(r \ge 0\) cần được chú ý. Nếu \(r<0\), bất đẳng thức \(|x|<r\) và \(|x|\le r\) không có nghiệm vì giá trị tuyệt đối không âm. Với \(|x|>r\) và \(r<0\), mọi số thực đều thỏa mãn.

## 5. Khoảng cách trên trục số

Khoảng cách giữa hai điểm \(a\) và \(b\) trên trục số là:

\[
d(a,b)=|a-b|=|b-a|
\]

Khoảng cách luôn không âm và không phụ thuộc thứ tự lấy hiệu. Ví dụ, khoảng cách giữa \(-3\) và \(5\) là:

\[
d(-3,5)=|-3-5|=|-8|=8
\]

Ta cũng có thể tính bằng \(d(-3,5)=|5-(-3)|=8\). Hiệu có dấu cho biết hướng di chuyển; giá trị tuyệt đối cho biết độ dài quãng đường.

### 5.1. Khoảng cách đến một điểm cố định

Điều kiện “\(x\) cách \(a\) không quá \(r\)” được viết:

\[
|x-a| \le r
\]

với \(r \ge 0\). Chuyển đổi thành khoảng:

\[
a-r \le x \le a+r
\]

hay:

\[
x \in [a-r,a+r]
\]

Nếu yêu cầu “cách \(a\) ít hơn \(r\)” thì:

\[
|x-a|<r \iff x \in (a-r,a+r)
\]

Ví dụ, một cảm biến có giá trị mục tiêu là 100 và sai lệch cho phép không quá 3 đơn vị. Giá trị đo \(x\) được chấp nhận khi:

\[
|x-100|\le 3
\]

tức là:

\[
x \in [97,103]
\]

Cách viết bằng khoảng cho thấy trực tiếp toàn bộ miền giá trị hợp lệ.

### 5.2. Các tính chất của khoảng cách

Khoảng cách trên trục số thỏa mãn các tính chất:

- **Không âm:** \(d(a,b)\ge 0\).
- **Đồng nhất:** \(d(a,b)=0\) khi và chỉ khi \(a=b\).
- **Đối xứng:** \(d(a,b)=d(b,a)\).
- **Bất đẳng thức tam giác:** \(d(a,c)\le d(a,b)+d(b,c)\).

Bất đẳng thức tam giác có thể hiểu bằng việc đi từ \(a\) đến \(c\) trực tiếp không dài hơn việc đi từ \(a\) đến \(b\), rồi từ \(b\) đến \(c\). Trên trục số, nó tương ứng với:

\[
|a-c| \le |a-b|+|b-c|
\]

Tính chất này hữu ích khi chứng minh giới hạn sai số, chặn độ lệch và phân tích thuật toán dựa trên khoảng cách.

## 6. Khoảng cách trong không gian nhiều chiều

Trong khoa học máy tính, dữ liệu có thể là một số, một cặp tọa độ hoặc một vector nhiều chiều. Giá trị tuyệt đối đo khoảng cách trong một chiều; với vector, ta có thể dùng các cách đo khác nhau.

Cho hai điểm \(p=(x_1,y_1)\) và \(q=(x_2,y_2)\) trên mặt phẳng:

- **Khoảng cách Euclid** là độ dài đoạn thẳng nối hai điểm:

\[
d_2(p,q)=\sqrt{(x_1-x_2)^2+(y_1-y_2)^2}
\]

- **Khoảng cách Manhattan** là tổng độ lớn chênh lệch theo từng trục:

\[
d_1(p,q)=|x_1-x_2|+|y_1-y_2|
\]

Ví dụ, từ \(p=(1,2)\) đến \(q=(4,6)\):

\[
d_2(p,q)=\sqrt{3^2+4^2}=5
\]

\[
d_1(p,q)=|3|+|4|=7
\]

Hai kết quả khác nhau vì chúng đo theo hai cách khác nhau. Khoảng cách Euclid tương ứng với đường thẳng nối hai điểm; Manhattan tương ứng với tổng quãng đường di chuyển song song theo các trục. Chọn loại khoảng cách phải dựa trên ý nghĩa của dữ liệu và bài toán.

## 7. Ứng dụng trong khoa học máy tính

### 7.1. Kiểm tra ngưỡng và miền đầu vào

Một hệ thống có thể quy định nhiệt độ hợp lệ trong đoạn \([18,30]\), điểm số trong \([0,10]\), hoặc thời gian chờ trong \([0,500]\) mili giây. Điều kiện dạng khoảng giúp kiểm tra dữ liệu trước khi xử lý:

~~~text
if lower <= value and value <= upper:
    accept(value)
else:
    reject(value)
~~~

Cần xác định rõ hai đầu mút có được chấp nhận hay không. Dùng nhầm đoạn đóng với khoảng mở có thể làm chương trình xử lý sai đúng tại giá trị biên.

### 7.2. Miền tìm kiếm và chỉ số

Trong một số thuật toán, miền ứng viên được biểu diễn bằng hai cận. Ví dụ, tìm kiếm nhị phân có thể duy trì đoạn chỉ số đang xét. Sau mỗi bước, thuật toán loại bỏ một phần miền và giữ lại phần có thể chứa đáp án.

Khi cài đặt, nhiều API dùng đoạn nửa mở \([l,r)\): chỉ số \(l\) được lấy, còn \(r\) là cận loại trừ. Khi đó số phần tử trong miền là \(r-l\), và miền rỗng khi \(l=r\). Cách biểu diễn này giúp tính độ dài và chia miền thuận tiện, nhưng quy ước cụ thể phụ thuộc vào thuật toán hoặc API. Không được mặc định rằng mọi ngôn ngữ hay mọi hàm đều dùng cùng quy ước.

### 7.3. Dung sai và sai số số học

Trong tính toán số, một kết quả có thể lệch khỏi giá trị lý thuyết do làm tròn hoặc biểu diễn số hữu hạn. Thay vì luôn kiểm tra hai số thực có bằng nhau tuyệt đối hay không, chương trình có thể kiểm tra độ lệch:

\[
|x-y|\le \varepsilon
\]

Trong đó \(\varepsilon \ge 0\) là dung sai tuyệt đối đã chọn theo yêu cầu của bài toán. Ví dụ, nếu \(\varepsilon=0.001\), hai kết quả được xem là đủ gần khi chênh lệch không vượt quá một phần nghìn.

Với dữ liệu có quy mô rất khác nhau, dung sai tuyệt đối có thể chưa phù hợp. Sai số tương đối thường được định nghĩa, khi giá trị tham chiếu \(y\ne 0\), là:

\[
\frac{|x-y|}{|y|}
\]

Một quy tắc kết hợp thường gặp là:

\[
|x-y|\le \varepsilon_{\text{abs}}+
\varepsilon_{\text{rel}}|y|
\]

Trong đó \(\varepsilon_{\text{abs}}\) kiểm soát sai lệch ở vùng gần 0, còn \(\varepsilon_{\text{rel}}\) kiểm soát sai lệch theo quy mô của giá trị tham chiếu. Hai ngưỡng phải được chọn dựa trên độ chính xác cần thiết và đơn vị đo; không có một dung sai đúng cho mọi bài toán.

### 7.4. Mô tả sai số và giới hạn kết quả

Nếu một phép đo được báo cáo là \(m\) với sai số tối đa \(e\), giá trị thực được giả định nằm trong:

\[
[m-e,m+e]
\]

Chẳng hạn, đo được 12.4 giây với sai số tối đa 0.2 giây thì giá trị nằm trong đoạn \([12.2,12.6]\) giây theo mô hình sai số đã cho. Khoảng này biểu diễn thông tin ta biết về kết quả; nó không khẳng định mọi giá trị bên trong đều có khả năng như nhau.

Khoảng cũng có thể giúp truyền giới hạn qua phép tính. Nếu \(x \in [1.9,2.1]\) và \(y \in [3.9,4.1]\), thì:

\[
x+y \in [1.9+3.9,2.1+4.1]=[5.8,6.2]
\]

Đây là một cách tính cận an toàn cho tổng khi chỉ biết miền của hai đầu vào. Với phép nhân hoặc biểu thức phức tạp, cần xét dấu và các đầu mút thích hợp; không thể luôn nhân riêng cận dưới với cận dưới rồi cận trên với cận trên nếu các khoảng có thể chứa số âm.

## 8. Những nhầm lẫn thường gặp

1. **Nhầm đầu mút mở và đóng:** \((a,b)\) không chứa \(a,b\), còn \([a,b]\) chứa cả hai. Hãy chuyển ký hiệu thành bất đẳng thức để kiểm tra.
2. **Dùng ngoặc vuông với vô cực:** vô cực không phải số thực nên không được lấy làm đầu mút.
3. **Quên điều kiện bán kính không âm:** các quy tắc đổi \(|x-a|\le r\) thành một đoạn giả định \(r\ge0\).
4. **Nhầm hiệu có dấu với khoảng cách:** \(a-b\) có thể âm; \(|a-b|\) luôn không âm.
5. **Cho rằng mọi khoảng đều chứa vô hạn số thực trong lập trình:** một miền thực như \([1,2]\) có vô hạn số thực, trong khi miền chỉ số nguyên từ 1 đến 2 chỉ có hai phần tử. Cần nói rõ miền đang xét là số thực hay số nguyên.
6. **Giả định mọi API dùng cùng quy ước cận:** có API lấy cả hai đầu, có API lấy đầu trái và loại đầu phải. Cần đọc hợp đồng của thao tác đang dùng.
7. **Chọn dung sai tùy tiện:** ngưỡng so sánh phải phù hợp đơn vị, quy mô và độ chính xác mà ứng dụng yêu cầu.

## 9. Quy trình giải bài toán với khoảng và khoảng cách

Khi một yêu cầu có giới hạn hoặc độ lệch, có thể thực hiện theo trình tự:

1. Xác định miền nền: số thực, số nguyên, chỉ số mảng hay tọa độ.
2. Xác định cận dưới, cận trên và việc có lấy từng đầu mút hay không.
3. Viết điều kiện bằng bất đẳng thức trước khi chuyển sang ký hiệu khoảng.
4. Nếu yêu cầu nói về độ lệch quanh một giá trị mục tiêu, biểu diễn bằng giá trị tuyệt đối.
5. Chuyển bất đẳng thức giá trị tuyệt đối thành khoảng hoặc hợp các khoảng.
6. Kiểm tra các trường hợp biên, miền rỗng và miền chỉ có một phần tử.
7. Khi áp dụng trong chương trình, xác nhận quy ước chỉ số, đơn vị và dung sai.

Ví dụ tổng hợp: một dịch vụ chỉ chấp nhận thời gian phản hồi \(t\) từ 80 đến 200 mili giây, kể cả hai cận. Miền hợp lệ là:

\[
t \in [80,200]
\]

Nếu dịch vụ muốn thời gian phản hồi cách mục tiêu 140 mili giây không quá 30 mili giây, điều kiện là:

\[
|t-140|\le30
\]

Giải ra:

\[
110\le t\le170
\]

Nếu cả hai điều kiện cùng phải đúng, miền cuối cùng là giao:

\[
[80,200]\cap[110,170]=[110,170]
\]

Việc viết từng điều kiện riêng rồi lấy giao làm cho yêu cầu rõ ràng và dễ kiểm tra.

## Kết luận

Khoảng và đoạn mô tả miền giá trị cùng quy tắc lấy đầu mút. Giá trị tuyệt đối đo độ lớn của một số không phụ thuộc dấu, còn khoảng cách đo độ tách biệt giữa hai điểm. Các khái niệm này liên kết trực tiếp với bất đẳng thức, tập hợp và hình học trên trục số.

Trong khoa học máy tính, chúng được dùng để xác định miền đầu vào, quản lý cận của thuật toán, đo độ lệch, kiểm tra dung sai và mô tả sai số. Đọc đúng ký hiệu, xác định rõ miền nền và xử lý chính xác các đầu mút là điều kiện để chuyển một yêu cầu số học thành chương trình đáng tin cậy.

