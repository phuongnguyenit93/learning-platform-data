# Khoảng, đoạn, giá trị tuyệt đối và khoảng cách

## 1. Diễn đạt chính xác “nằm trong phạm vi” và “ở gần”

Những yêu cầu như “tuổi từ 18 đến 60”, “xử lý phần tử từ vị trí đầu đến vị trí cuối” hoặc “sai lệch không quá 0,01” đều có một điểm cần làm rõ: các giá trị ở biên có được chấp nhận không?

Khoảng và đoạn mô tả miền giá trị. Giá trị tuyệt đối mô tả độ lớn không phụ thuộc dấu. Khoảng cách dùng những ý tưởng đó để định lượng sự gần nhau giữa các đối tượng.

Trong chương **Ngôn ngữ toán học** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, các khái niệm này giúp viết điều kiện logic, miền của hàm, ràng buộc dữ liệu và các lập luận về thuật toán bằng ký hiệu rõ ràng.

Sau bài học, bạn nên có thể:

1. Chuyển giữa ký hiệu khoảng, bất đẳng thức và điều kiện trong chương trình.
2. Xác định đúng việc bao gồm hoặc loại bỏ các đầu mút.
3. Biến đổi điều kiện chứa giá trị tuyệt đối thành miền nghiệm.
4. Dùng khoảng cách trên trục số và nhận biết một số cách đo khoảng cách trong nhiều chiều.
5. Phân biệt miền liên tục của số thực với tập chỉ số nguyên của một dãy.

## 2. Khoảng và đoạn trên trục số thực

### 2.1. Bốn kiểu đầu mút

Với \(a,b\in\mathbb{R}\) và \(a<b\), ta có:

| Ký hiệu | Điều kiện tương đương | Tên gọi và đầu mút |
| --- | --- | --- |
| \((a,b)\) | \(a<x<b\) | Khoảng mở, loại cả hai đầu mút |
| \([a,b]\) | \(a\le x\le b\) | Đoạn đóng, lấy cả hai đầu mút |
| \([a,b)\) | \(a\le x<b\) | Nửa mở, lấy đầu trái và loại đầu phải |
| \((a,b]\) | \(a<x\le b\) | Nửa mở, loại đầu trái và lấy đầu phải |

Mỗi ký hiệu ở đây chỉ một **tập các số thực**, chẳng hạn:

\[
[2,5)=\{x\in\mathbb{R}:2\le x<5\}.
\]

Quy tắc dễ nhớ là:

- Ngoặc vuông `[` hoặc `]` tại một đầu: lấy đầu mút đó.
- Ngoặc tròn `(` hoặc `)` tại một đầu: loại đầu mút đó.

Ví dụ với \([2,5)\):

- 2 thuộc tập.
- 3,5 thuộc tập.
- 5 không thuộc tập.
- 1,99 không thuộc tập.

Dấu phẩy trong ký hiệu khoảng phân cách hai đầu mút. Khi viết số thập phân trong ký hiệu có thể dùng dạng như \([2;3{,}5)\) theo quy ước dấu chấm phẩy để tránh nhầm; điều quan trọng là công bố và giữ cách viết nhất quán.

### 2.2. Hình dung bằng trục số

Trong sơ đồ chữ dưới đây, `●` là đầu mút được lấy, `○` là đầu mút bị loại:

```text
(a, b)      a ○────────○ b
[a, b]      a ●────────● b
[a, b)      a ●────────○ b
(a, b]      a ○────────● b
```

Hình vẽ hỗ trợ trực giác, còn định nghĩa bằng bất đẳng thức quyết định chính xác tập phần tử.

### 2.3. Đầu mút trùng nhau

Nếu mở rộng các ký hiệu bằng định nghĩa tập hợp ở trên tới trường hợp \(a=b\), ta có:

\[
[a,a]=\{a\},
\]

\[
(a,a)=[a,a)=(a,a]=\varnothing.
\]

Một giá trị không thể đồng thời thỏa \(a\le x<a\). Ngược lại, \(a\le x\le a\) chỉ đúng khi \(x=a\).

Nếu đầu trái lớn hơn đầu phải, các điều kiện dạng \(a\le x\le b\) cũng không có nghiệm. Trong nhiều tài liệu, ký hiệu khoảng chỉ được giới thiệu với điều kiện thứ tự đầu mút; khi đó cần kiểm tra điều kiện trước khi viết hoặc sử dụng ký hiệu.

## 3. Khoảng không bị chặn và ký hiệu vô cực

Các tập sau mô tả những miền chỉ có một biên hữu hạn:

| Ký hiệu | Điều kiện |
| --- | --- |
| \((a,+\infty)\) | \(x>a\) |
| \([a,+\infty)\) | \(x\ge a\) |
| \((-\infty,b)\) | \(x<b\) |
| \((-\infty,b]\) | \(x\le b\) |
| \((-\infty,+\infty)\) | \(x\in\mathbb{R}\) |

Ở đây, \(+\infty\) và \(-\infty\) không phải số thực để đưa vào làm phần tử đầu mút. Vì vậy phía vô cực dùng ngoặc tròn.

Ví dụ:

\[
\{x\in\mathbb{R}:x\ge0\}=[0,+\infty).
\]

Đó là tập số thực không âm. Còn các số nguyên không âm là:

\[
[0,+\infty)\cap\mathbb{Z}.
\]

Thêm điều kiện \(x\in\mathbb{Z}\) làm thay đổi miền từ liên tục thành rời rạc.

## 4. Miền số thực và đoạn chỉ số nguyên

### 4.1. Cùng hai đầu mút nhưng phần tử khác nhau

Đoạn thực \([2,5]\) chứa 2, 2,1, 2,5, \(\pi\), 5 và vô số giá trị khác.

Tập:

\[
[2,5]\cap\mathbb{Z}=\{2,3,4,5\}
\]

chỉ có bốn phần tử. Không thể dùng số đầu mút để suy ra số phần tử nếu chưa xác định miền.

Với \(l,r\in\mathbb{Z}\), \(l\le r\):

\[
\#([l,r]\cap\mathbb{Z})=r-l+1,
\]

\[
\#([l,r)\cap\mathbb{Z})=r-l.
\]

Ký hiệu \(\#S\) là số phần tử của tập hữu hạn \(S\).

### 4.2. Vì sao đoạn chỉ số nửa mở thuận tiện?

Một dãy có độ dài \(n\) và đánh chỉ số từ 0 có tập chỉ số:

\[
[0,n)\cap\mathbb{Z}.
\]

Trong lập trình, người ta thường viết gọn “đoạn `[l, r)`” để chỉ các chỉ số nguyên \(l,l+1,\ldots,r-1\). Khi dùng cách viết gọn này, cần hiểu rằng miền là số nguyên, không phải toàn bộ số thực trong khoảng.

Đoạn nửa mở có các tính chất tiện dụng:

- Số chỉ số là \(r-l\).
- Đoạn rỗng được biểu diễn bằng \([l,l)\).
- Hai đoạn \([l,m)\) và \([m,r)\) ghép thành \([l,r)\) mà không xử lý trùng chỉ số \(m\).

Ví dụ, với mảng độ dài 8, đoạn chỉ số `[2, 5)` gồm 2, 3, 4, có ba phần tử.

```java
for (int i = left; i < right; i++) {
    process(a[i]);
}
```

Để truy cập hợp lệ, cần tiền điều kiện:

\[
0\le left\le right\le a.length.
\]

Nếu `right == a.length`, không được truy cập `a[right]`; nó là biên ngoài của đoạn, không phải phần tử cuối.

## 5. Giao, hợp và tính nhất quán tại biên

### 5.1. Giao là thỏa đồng thời hai điều kiện

Ví dụ:

\[
[1,5)\cap(3,7]=(3,5).
\]

Một số thuộc giao phải vừa thỏa \(1\le x<5\), vừa thỏa \(3<x\le7\). Kết hợp lại được \(3<x<5\).

Nếu hai đoạn chỉ chạm nhau:

\[
[1,3]\cap[3,6)=\{3\},
\]

nhưng:

\[
[1,3)\cap[3,6)=\varnothing.
\]

Giá trị 3 có thuộc cả hai tập hay không quyết định kết quả.

Với hai đoạn đóng \([a,b]\) và \([c,d]\), trong đó \(a\le b\), \(c\le d\), đặt:

\[
L=\max(a,c),\qquad R=\min(b,d).
\]

Nếu \(L\le R\), giao là \([L,R]\); nếu \(L>R\), giao rỗng. Đối với đầu mút mở, ngoài thứ tự còn phải kiểm tra việc lấy hay loại từng biên.

### 5.2. Hợp không nhất thiết là một khoảng duy nhất

Ta có:

\[
[0,1)\cup[1,2]=[0,2].
\]

Điểm 1 được tập thứ hai chứa, nên không có lỗ hổng.

Nhưng:

\[
[0,1)\cup(1,2]
\]

không chứa 1, nên không bằng \([0,2]\) và không thể viết thành một khoảng duy nhất với hai đầu 0 và 2.

Trong các bài toán lịch, vùng giá trị hoặc bộ lọc, cần kiểm tra điều kiện ở điểm nối trước khi gộp hai miền.

## 6. Giá trị tuyệt đối: độ lớn không phụ thuộc dấu

### 6.1. Định nghĩa trên số thực

Với \(x\in\mathbb{R}\):

\[
|x|=
\begin{cases}
x,&x\ge0,\\
-x,&x<0.
\end{cases}
\]

Ví dụ:

\[
|5|=5,\qquad|-5|=5,\qquad|0|=0.
\]

Trên trục số, \(|x|\) là khoảng cách từ \(x\) đến 0.

Không nên nói “giá trị tuyệt đối luôn dương”, vì \(|0|=0\). Phát biểu chính xác là:

\[
|x|\ge0,
\]

và:

\[
|x|=0\iff x=0.
\]

### 6.2. Các tính chất cơ bản

Với \(x,y\in\mathbb{R}\):

\[
|-x|=|x|,
\]

\[
|xy|=|x||y|,
\]

\[
|x|^2=x^2,
\qquad
\sqrt{x^2}=|x|.
\]

Nếu \(y\ne0\):

\[
\left|\frac xy\right|=\frac{|x|}{|y|}.
\]

Đẳng thức \(\sqrt{x^2}=x\) chỉ đúng khi \(x\ge0\). Với \(x=-3\), vế trái là 3 chứ không phải \(-3\).

Giá trị tuyệt đối cũng không phân phối qua phép cộng:

\[
|x+y|\ne|x|+|y|
\]

trong trường hợp tổng quát. Chọn \(x=2,y=-2\): vế trái là 0, vế phải là 4.

## 7. Biến đổi bất đẳng thức chứa giá trị tuyệt đối

### 7.1. Bên trong một vùng đối xứng

Với \(r\ge0\):

\[
|x|\le r\iff-r\le x\le r.
\]

Với \(r>0\):

\[
|x|<r\iff-r<x<r.
\]

Ví dụ:

\[
|x|\le3\iff x\in[-3,3].
\]

Giá trị tuyệt đối đo độ lệch về cả hai phía. Vì vậy điều kiện “không vượt quá 3” tạo ra một đoạn đối xứng quanh 0.

### 7.2. Di chuyển tâm từ 0 đến \(c\)

Với \(c\in\mathbb{R}\), \(r\ge0\):

\[
|x-c|\le r
\iff c-r\le x\le c+r.
\]

Nếu \(r>0\):

\[
|x-c|<r
\iff x\in(c-r,c+r).
\]

Ví dụ “nhiệt độ sai lệch không quá 2 so với mức 20” trở thành:

\[
|x-20|\le2
\iff x\in[18,22].
\]

Ở đây 20 là tâm và 2 là bán kính theo khoảng cách trên trục số.

### 7.3. Bên ngoài một vùng đối xứng

Với \(r\ge0\):

\[
|x-c|\ge r
\iff x\le c-r\ \lor\ x\ge c+r,
\]

\[
|x-c|>r
\iff x<c-r\ \lor\ x>c+r.
\]

Ví dụ:

\[
|x-4|>2
\iff x<2\ \lor\ x>6,
\]

nên tập nghiệm là:

\[
(-\infty,2)\cup(6,+\infty).
\]

Điều kiện bên trong là hai bất đẳng thức cùng đúng; điều kiện bên ngoài là ít nhất một trong hai phía đúng. Nhầm `và` với `hoặc` sẽ làm thay đổi hoàn toàn miền nghiệm.

### 7.4. Trường hợp bán kính bằng 0 hoặc âm

Nếu \(r=0\):

\[
|x-c|\le0\iff x=c,
\]

còn \(|x-c|<0\) không có nghiệm.

Nếu \(r<0\), cả \(|x-c|\le r\) và \(|x-c|<r\) đều không có nghiệm vì vế trái không âm. Không nên áp dụng một công thức có điều kiện \(r>0\) mà bỏ qua điều kiện đó.

### 7.5. Ví dụ biến đổi đầy đủ

Giải bất đẳng thức:

\[
|2x-3|\le5.
\]

Vì 5 không âm:

\[
-5\le2x-3\le5.
\]

Cộng 3 vào cả ba vế:

\[
-2\le2x\le8.
\]

Chia cho 2, một số dương:

\[
-1\le x\le4.
\]

Tập nghiệm thực là \([-1,4]\). Nếu bài toán yêu cầu \(x\in\mathbb{Z}\), tập nghiệm trở thành \(\{-1,0,1,2,3,4\}\).

## 8. Khoảng cách trên trục số

### 8.1. Hiệu có dấu và khoảng cách khác nhau

Với \(a,b\in\mathbb{R}\), khoảng cách giữa chúng là:

\[
d(a,b)=|a-b|.
\]

Chẳng hạn:

\[
d(-2,5)=|-2-5|=7,
\]

\[
d(5,-2)=|5-(-2)|=7.
\]

Hiệu \(b-a\) giữ thông tin hướng từ \(a\) đến \(b\), còn khoảng cách chỉ giữ độ lớn. Đổi thứ tự hai điểm đổi dấu của hiệu, nhưng không đổi khoảng cách.

### 8.2. Ba tính chất quan trọng

Khoảng cách trên trục số có:

1. **Không âm và phân biệt điểm:** \(d(a,b)\ge0\), đồng thời \(d(a,b)=0\iff a=b\).
2. **Đối xứng:** \(d(a,b)=d(b,a)\).
3. **Bất đẳng thức tam giác:** \(d(a,c)\le d(a,b)+d(b,c)\).

Tính chất thứ ba nói rằng đi qua một điểm trung gian không ngắn hơn khoảng cách trực tiếp giữa hai đầu.

Ví dụ:

\[
d(1,7)=6,
\]

\[
d(1,4)+d(4,7)=3+3=6.
\]

Nhưng nếu đi qua 10:

\[
d(1,10)+d(10,7)=9+3=12>6.
\]

Trên trục số, dấu bằng xảy ra khi điểm trung gian nằm trong đoạn đóng giữa hai điểm đầu và cuối.

### 8.3. Vì sao có bất đẳng thức tam giác?

Với mọi số thực \(u\):

\[
-|u|\le u\le|u|.
\]

Cộng các bất đẳng thức cho \(u,v\):

\[
-(|u|+|v|)\le u+v\le|u|+|v|.
\]

Vì \(|u|+|v|\ge0\), suy ra:

\[
|u+v|\le|u|+|v|.
\]

Đặt \(u=a-b\), \(v=b-c\), ta được:

\[
|a-c|\le|a-b|+|b-c|.
\]

Một hệ quả hữu ích là:

\[
\big||a|-|b|\big|\le|a-b|.
\]

Độ chênh giữa khoảng cách của hai điểm đến 0 không vượt quá khoảng cách giữa chính hai điểm đó.

## 9. Khoảng cách đến một đoạn đóng

Cho đoạn \([a,b]\) với \(a\le b\). Khoảng cách từ \(x\) đến đoạn là khoảng cách nhỏ nhất từ \(x\) đến một điểm thuộc đoạn:

\[
d(x,[a,b])=\min_{y\in[a,b]}|x-y|.
\]

Trong trường hợp này:

\[
d(x,[a,b])=
\begin{cases}
a-x,&x<a,\\
0,&a\le x\le b,\\
x-b,&x>b.
\end{cases}
\]

Ví dụ, khoảng cách đến \([3,8]\):

- Từ 1 là 2.
- Từ 5 là 0.
- Từ 8 là 0.
- Từ 11 là 3.

Điểm gần nhất có thể viết bằng phép giới hạn vào đoạn:

\[
p=\min(\max(x,a),b).
\]

Khi đó \(d(x,[a,b])=|x-p|\). Ý tưởng này xuất hiện khi giới hạn một giá trị vào miền hợp lệ hoặc đo mức vi phạm một ràng buộc.

Lập luận ở đây dành cho đoạn đóng. Với miền mở, một khoảng cách nhỏ nhất không nhất thiết đạt được tại một điểm trong miền; không nên tự chuyển nguyên định nghĩa dùng `min` sang mọi tập bất kỳ.

## 10. Nhiều chiều có nhiều cách đo khoảng cách

Cho hai điểm trong mặt phẳng:

\[
p=(p_1,p_2),\qquad q=(q_1,q_2).
\]

Ba cách đo thường gặp là:

| Cách đo | Công thức | Cách hiểu |
| --- | --- | --- |
| Euclid | \(\sqrt{(p_1-q_1)^2+(p_2-q_2)^2}\) | Khoảng cách theo đoạn thẳng trong mặt phẳng |
| Manhattan | \(|p_1-q_1|+|p_2-q_2|\) | Tổng độ lệch theo từng trục |
| Chebyshev | \(\max(|p_1-q_1|,|p_2-q_2|)\) | Độ lệch lớn nhất trên một trục |

Với \(p=(0,0)\), \(q=(3,4)\), ba kết quả lần lượt là 5, 7 và 4.

Không có mâu thuẫn: mỗi công thức định nghĩa một cách đo khác nhau. Chọn cách đo phải dựa vào ý nghĩa của bài toán. Chuyển động chỉ theo các cạnh ô vuông và chuyển động tự do trong mặt phẳng không có cùng mô hình đường đi.

Một hàm khoảng cách thỏa các tính chất ở phần trước được gọi là một **metric**. Khái niệm này cho phép nói về khoảng cách giữa các đối tượng khác, không chỉ giữa các số hoặc điểm tọa độ.

### Bình phương khoảng cách không có mọi tính chất của khoảng cách

Với khoảng cách Euclid không âm, so sánh hai khoảng cách có thể chuyển sang so sánh bình phương của chúng:

\[
d_1<d_2\iff d_1^2<d_2^2.
\]

Tuy nhiên, bình phương khoảng cách Euclid không phải metric. Trên trục số, với ba điểm 0, 1, 2:

\[
d(0,2)^2=4,
\]

nhưng:

\[
d(0,1)^2+d(1,2)^2=1+1=2.
\]

Bất đẳng thức tam giác không còn đúng. Một phép biến đổi bảo toàn thứ tự so sánh không nhất thiết bảo toàn mọi tính chất toán học.

## 11. Chuyển điều kiện sang chương trình

### 11.1. Kiểm tra miền nửa mở

Với các giá trị số nguyên:

```java
boolean inside = lower <= x && x < upper;
```

Đây là điều kiện \(x\in[lower,upper)\cap\mathbb{Z}\). Đổi `< upper` thành `<= upper` tạo ra miền khác.

Với dữ liệu số thực gần đúng, ngoài việc chọn biên mở hay đóng còn cần xét độ chính xác và các giá trị đặc biệt của kiểu biểu diễn. Định nghĩa toán học trên số thực không tự mô tả toàn bộ hành vi dấu phẩy động.

### 11.2. Độ lệch tuyệt đối trên số nguyên máy

Toán học cho \(|a-b|\ge0\), nhưng phép trừ trên kiểu có giới hạn có thể tràn trước khi tính giá trị tuyệt đối.

Với hai biến `int` trong Java, có thể tính hiệu trong `long` trước:

```java
long distance = Math.abs((long) a - b);
```

Mọi hiệu của hai giá trị `int` đều vừa `long`, nên cách tính này tránh tràn cho trường hợp đã nêu.

Ngược lại:

```java
long distance = Math.abs(a - b);
```

vẫn thực hiện phép trừ bằng `int` trước khi gán kết quả. Ngoài ra, trị tuyệt đối của giá trị nhỏ nhất trong một kiểu số nguyên có dấu cố định độ rộng có thể không biểu diễn được trong chính kiểu đó.

### 11.3. So sánh với một ngưỡng

Nếu yêu cầu là khoảng cách không quá \(r\), điều kiện toán học là:

\[
d\le r.
\]

Nếu chuyển sang bình phương khoảng cách Euclid, với \(r\ge0\), cần so sánh:

\[
d^2\le r^2.
\]

So sánh \(d^2\le r\) là thay đổi ngưỡng. Cài đặt còn phải bảo đảm các phép bình phương không tràn hoặc gây sai số vượt yêu cầu.

## 12. Các lỗi thường gặp

| Lỗi | Cách sửa |
| --- | --- |
| Viết “từ 1 đến 5” nhưng không nói có lấy 1 và 5 không | Dùng ký hiệu khoảng hoặc bất đẳng thức rõ đầu mút |
| Đếm phần tử đoạn nguyên nửa mở bằng \(r-l+1\) | Với \([l,r)\cap\mathbb{Z}\), số phần tử là \(r-l\) khi \(l\le r\) |
| Coi \([a,a]\) là rỗng | Đây là tập một phần tử \(\{a\}\) |
| Viết đầu mút vô cực với ngoặc vuông trong khoảng thực | Vô cực không phải phần tử số thực được lấy làm đầu mút |
| Thay \(\sqrt{x^2}\) bằng \(x\) mà không xét dấu | Kết quả tổng quát là \(|x|\) |
| Biến \(|x|>r\) thành \(x>r\) | Còn có nhánh \(x<-r\) khi \(r\ge0\) |
| Coi khoảng cách là hiệu có dấu | Khoảng cách trên trục số là \(|a-b|\) |
| Coi bình phương khoảng cách là metric | Nó không luôn thỏa bất đẳng thức tam giác |
| Cho rằng lấy trị tuyệt đối luôn sửa được phép trừ tràn | Cần chọn kiểu và kiểm tra phép trừ trước khi lấy trị tuyệt đối |

## 13. Tự kiểm tra

### Câu 1

Viết dưới dạng tập số thực: “\(x\) lớn hơn \(-2\) và không vượt quá 4”.

**Gợi ý trả lời:** \(x\in(-2,4]\).

### Câu 2

Đoạn chỉ số nguyên `[3, 8)` chứa những chỉ số nào và có bao nhiêu chỉ số?

**Gợi ý trả lời:** 3, 4, 5, 6, 7; có \(8-3=5\) chỉ số.

### Câu 3

Tính \([0,4]\cap(4,7)\) và \([0,4]\cap[4,7)\).

**Gợi ý trả lời:** Lần lượt là \(\varnothing\) và \(\{4\}\).

### Câu 4

Giải \(|x+1|<3\) trên số thực.

**Gợi ý trả lời:** \(-3<x+1<3\), nên \(-4<x<2\). Tập nghiệm là \((-4,2)\).

### Câu 5

Giải \(|x-2|\ge4\) trên số thực.

**Gợi ý trả lời:** \(x\le-2\) hoặc \(x\ge6\), tức \((-\infty,-2]\cup[6,+\infty)\).

### Câu 6

Khoảng cách từ \(-3\) đến 5 là bao nhiêu? Khoảng cách từ \(-3\) đến đoạn \([1,4]\) là bao nhiêu?

**Gợi ý trả lời:** Lần lượt là 8 và 4.

### Câu 7

Hai điểm \((1,2)\), \((4,6)\) có khoảng cách Euclid và Manhattan bằng bao nhiêu?

**Gợi ý trả lời:** Độ lệch hai tọa độ là 3 và 4, nên khoảng cách Euclid là 5, Manhattan là 7.

### Câu 8

Với \(x=-5\), hai biểu thức \(\sqrt{x^2}\) và \(x\) có bằng nhau không?

**Gợi ý trả lời:** Không. \(\sqrt{x^2}=5=|x|\), trong khi \(x=-5\).

Hãy đọc một miền giá trị bằng ba lớp thông tin: đang xét loại số nào, các đầu mút có được lấy không và phép đo nào được dùng. Ba câu hỏi đó giúp bạn giữ đúng ý nghĩa khi chuyển giữa câu chữ, ký hiệu và điều kiện trong mã.