# Phân biệt mô hình toán học với cách biểu diễn trên máy tính

## 1. Một công thức đúng chưa bảo đảm một biểu thức chương trình đúng

Trong toán học, nếu cạnh một hình vuông là \(50.000\), diện tích bằng:

\[
50.000^2=2.500.000.000.
\]

Nhưng đoạn Java sau không lưu được kết quả đó vào `area` như mong đợi:

```java
int side = 50_000;
long area = side * side;
```

Hai toán hạng của phép nhân đều có kiểu `int`, nên phép nhân được thực hiện trong kiểu `int`. Kết quả toán học vượt miền biểu diễn của kiểu đó. Việc gán sang `long` xảy ra sau phép nhân, khi giá trị đã tràn.

Muốn thực hiện phép nhân trong kiểu `long`, cần chuyển kiểu trước phép toán:

```java
int side = 50_000;
long area = (long) side * side;
// area = 2_500_000_000L
```

Ví dụ này phân biệt hai lớp:

- **Mô hình toán học:** các đối tượng, phép toán và tính chất dùng để diễn đạt bài toán.
- **Biểu diễn trên máy tính:** các giá trị, kiểu dữ liệu và thao tác cụ thể dùng để thực hiện mô hình.

Trong chương **Bản đồ nền tảng toán** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, phân biệt hai lớp này giúp nối các lập luận về logic, tập hợp, hàm và tính đúng đắn với chương trình thật. Bạn cần biết một chứng minh đang nói về số nguyên toán học, số thực hay những giá trị hữu hạn mà máy đang lưu.

Sau bài học, bạn nên có thể xác định miền giá trị của một mô hình, phát hiện khác biệt với kiểu dữ liệu được chọn và giải thích vì sao mỗi phép toán cài đặt có hoặc không bảo toàn ý nghĩa toán học.

## 2. Mô hình, biểu diễn và phép diễn giải

### 2.1. Mô hình giữ lại những yếu tố cần cho câu hỏi

Giả sử ta cần tính tổng số vé đã bán. Một mô hình đơn giản dùng:

- Số lượng vé là số nguyên không âm.
- Ghép hai nhóm vé tương ứng với phép cộng.
- Kết quả tổng phải bằng tổng số vé của các nhóm.

Mô hình không cần mô tả vị trí byte trong bộ nhớ hoặc cách màn hình hiển thị kết quả. Những chi tiết ấy chỉ cần đưa vào nếu chúng ảnh hưởng đến câu hỏi đang giải.

Nếu chuyển sang tính chi phí vé, mô hình còn cần quy định đơn vị tiền, số chữ số thập phân, thuế và quy tắc làm tròn. Thay đổi câu hỏi có thể làm thay đổi mô hình cần dùng.

### 2.2. Một giá trị lưu trữ cần có cách hiểu

Một dãy bit tự nó chưa nói rõ đang biểu diễn gì. Cùng một mẫu bit có thể được diễn giải theo một kiểu số nguyên, một phần của số dấu phẩy động hoặc dữ liệu được mã hóa theo quy ước khác.

Có thể mô tả mối liên hệ bằng hàm diễn giải:

\[
\alpha:R_{\text{hợp lệ}}\to M,
\]

trong đó:

- \(R_{\text{hợp lệ}}\) là các trạng thái biểu diễn hợp lệ.
- \(M\) là các giá trị trong mô hình toán học.
- \(\alpha(r)\) là ý nghĩa toán học của biểu diễn \(r\).

Ví dụ, nếu một số nguyên `cents` biểu diễn số tiền theo đơn vị một phần trăm của đơn vị tiền chính, thì:

\[
\alpha(cents)=\frac{cents}{100}.
\]

Con số `1250` khi đó có nghĩa là 12,50 đơn vị tiền. Đổi đơn vị mà không đổi cách diễn giải sẽ tạo ra lỗi dù phép cộng số nguyên vẫn thực hiện đúng.

### 2.3. Biểu diễn đúng cần cả giá trị lẫn phép toán đúng

Giả sử phép toán toán học là \(f\), còn thao tác cài đặt là \(f_R\). Khi cần kết quả chính xác, ta mong muốn:

\[
\alpha(f_R(r_1,r_2))
=
f(\alpha(r_1),\alpha(r_2))
\]

với các đầu vào hợp lệ và thỏa điều kiện của phép toán.

Có thể đọc công thức là: tính trên biểu diễn rồi diễn giải phải cho cùng kết quả với diễn giải trước rồi tính trong mô hình.

Nếu dùng số gần đúng, dấu bằng thường được thay bằng một điều kiện sai số đã quy định. Nếu phép toán có thể thất bại, mô hình kết quả còn phải biểu diễn được trường hợp lỗi.

## 3. Vô hạn trong toán học, hữu hạn trong bộ nhớ

### 3.1. Số nguyên toán học không có giá trị lớn nhất

Tập số nguyên:

\[
\mathbb{Z}=\{\ldots,-2,-1,0,1,2,\ldots\}
\]

không có phần tử lớn nhất hoặc nhỏ nhất. Cộng hai số nguyên bất kỳ vẫn thu được một số nguyên.

Kiểu `int` của Java có 32 bit và miền giá trị:

\[
-2^{31}\le x\le 2^{31}-1.
\]

Kiểu `long` có 64 bit và miền:

\[
-2^{63}\le x\le 2^{63}-1.
\]

Mỗi kiểu chỉ biểu diễn được hữu hạn số nguyên. Vì thế, kiểu cố định độ rộng không thể bảo toàn mọi phép cộng và phép nhân trên toàn bộ \(\mathbb{Z}\).

### 3.2. Đổi sang kiểu lớn hơn chỉ mở rộng miền

Dùng `long` thay cho `int` có thể giải quyết một bài toán có giới hạn đầu vào cụ thể. Nó không tạo ra số nguyên không giới hạn.

`BigInteger` cung cấp số nguyên có độ chính xác tùy ý theo nghĩa không bị cố định ở 32 hoặc 64 bit. Tuy nhiên, các giá trị thực tế vẫn chịu giới hạn tài nguyên và các giới hạn của cài đặt. Khi số bit tăng, chi phí phép toán cũng tăng; không thể mặc định mọi phép cộng hoặc nhân đều có chi phí hằng số.

Điều cần chọn là kiểu đủ cho miền đầu vào và kết quả trung gian của bài toán, cùng một mô hình chi phí phù hợp.

### 3.3. Số thực cũng không được lưu đầy đủ bằng một kiểu hữu hạn

Tập số thực chứa vô hạn giá trị, trong đó có những số không thể viết bằng biểu diễn thập phân hữu hạn, chẳng hạn \(1/3\), và những số vô tỉ như \(\sqrt{2}\).

Một kiểu có số bit hữu hạn chỉ có hữu hạn trạng thái, nên không thể biểu diễn chính xác mọi số thực. Kiểu `double` biểu diễn một tập hữu hạn các số hữu hạn theo cơ số hai, cùng các giá trị đặc biệt.

Do đó, phép toán dấu phẩy động cần được hiểu là tính toán trên một hệ biểu diễn hữu hạn có quy tắc làm tròn, thay vì mặc nhiên đồng nhất với phép toán chính xác trên \(\mathbb{R}\).

## 4. Tràn số làm thay đổi ý nghĩa phép toán

### 4.1. Phép cộng số nguyên máy có thể không tăng giá trị

Trong Java:

```java
int x = Integer.MAX_VALUE;
int y = x + 1;
// y = Integer.MIN_VALUE
```

Trên số nguyên toán học, \(x+1>x\). Với `int`, phép cộng trong ví dụ tràn và quay về giá trị âm nhỏ nhất. Một lập luận sử dụng “sau mỗi bước, biến đếm lớn hơn trước” cần chứng minh rằng biến không tràn trong toàn bộ quá trình.

Tương tự, điều kiện:

```java
x + 1 > x
```

không đúng với mọi giá trị `int` của `x`.

### 4.2. Kết quả cuối vừa kiểu chưa đủ

Một biểu thức có thể có kết quả toán học nằm trong miền nhưng một phép tính trung gian lại vượt miền.

Ví dụ công thức:

\[
S(n)=\frac{n(n+1)}{2}
\]

có phép nhân trước phép chia trong cách viết trực tiếp. Cần kiểm tra miền cho cả \(n+1\) và \(n(n+1)\), không chỉ cho \(S(n)\).

Các cách xử lý có thể gồm:

- Chọn kiểu đủ lớn trước khi tính.
- Biến đổi công thức sao cho các giá trị trung gian nhỏ hơn, đồng thời giữ đúng ngữ nghĩa của phép chia.
- Dùng số nguyên có độ chính xác tùy ý.
- Dùng phép toán có kiểm tra và trả lỗi nếu vượt miền.

Chẳng hạn `Math.addExact` và `Math.multiplyExact` trong Java phát hiện tràn đối với các phép toán tương ứng thay vì âm thầm nhận kết quả đã tràn. Chương trình vẫn cần xác định cách xử lý lỗi đó theo yêu cầu.

### 4.3. So sánh bằng hiệu cũng là một phép toán cần kiểm tra

Đoạn mã sau không phải cách so sánh đúng cho mọi cặp `int`:

```java
int comparison = a - b;
```

Nếu hiệu tràn, dấu của `comparison` có thể không phản ánh quan hệ thứ tự giữa `a` và `b`. Khi cần giá trị so sánh trong Java, có thể dùng:

```java
int comparison = Integer.compare(a, b);
```

Bài học ở đây là một phép biến đổi hợp lệ trên số nguyên toán học không nhất thiết là cách cài đặt hợp lệ trên số nguyên có giới hạn.

## 5. Cùng ký hiệu chia nhưng khác phép toán

### 5.1. Phép chia nguyên không phải phép chia số thực

Trên số hữu tỉ:

\[
7/2=3{,}5.
\]

Trong Java, khi cả hai toán hạng là số nguyên:

```java
int a = 7 / 2;        // 3
int b = -7 / 2;       // -3

double c = 7 / 2;     // 3.0
double d = 7.0 / 2;   // 3.5
```

Phép chia nguyên Java cắt phần thập phân theo hướng về 0. Trong dòng gán cho `c`, phép chia nguyên đã cho ra 3 trước khi giá trị được chuyển sang `double`.

Vì thế, kiểu của nơi nhận kết quả không đủ để xác định ý nghĩa của toàn bộ biểu thức. Cần xem kiểu của các toán hạng tại lúc thực hiện phép toán.

### 5.2. Phần dư và modulo cần có quy ước rõ ràng

Với số chia dương \(m\), trong nhiều bài toán toán học ta chọn phần dư \(r\) thỏa:

\[
a=qm+r,\qquad 0\le r<m.
\]

Ví dụ:

\[
-7=(-3)\cdot3+2,
\]

nên phần dư theo quy ước này là 2.

Trong Java:

```java
int r1 = -7 % 3;               // -1
int r2 = Math.floorMod(-7, 3); // 2
```

Toán tử `%` gắn với quy tắc chia nguyên cắt về 0. `Math.floorMod` với số chia dương phù hợp với miền phần dư không âm nói trên.

Sự khác biệt ảnh hưởng đến vòng tròn chỉ số, thời gian tuần hoàn và ánh xạ một số về các vị trí từ 0 đến \(m-1\). Trước khi dùng `%`, hãy xác định giá trị đầu vào có thể âm không và mô hình yêu cầu quy ước nào.

### 5.3. Miền xác định vẫn cần được bảo vệ

Phép chia số nguyên cho 0 không có kết quả số nguyên hợp lệ. Trong Java, phép chia nguyên cho 0 phát sinh `ArithmeticException`.

Nếu mô hình toán học chỉ định nghĩa \(f(a,b)=a/b\) khi \(b\ne0\), chương trình cần kiểm tra tiền điều kiện hoặc có cách biểu diễn thất bại. Một API nhận mọi cặp số nhưng không nêu hành vi tại \(b=0\) chưa có hợp đồng đầy đủ.

## 6. Số gần đúng thay đổi những đẳng thức quen thuộc

### 6.1. Một số thập phân hữu hạn có thể không hữu hạn trong cơ số hai

Số \(0{,}1\) có biểu diễn thập phân hữu hạn, nhưng không có biểu diễn nhị phân hữu hạn. Kiểu `double` lưu một giá trị nhị phân gần nó.

Ví dụ Java:

```java
boolean equal = (0.1 + 0.2 == 0.3);
// false
```

Điều này không bác bỏ đẳng thức \(1/10+2/10=3/10\) trên số hữu tỉ. Các toán hạng và phép cộng trong chương trình đã trải qua biểu diễn và làm tròn theo dấu phẩy động.

### 6.2. Phép cộng dấu phẩy động không bảo toàn tính kết hợp

Trên số thực:

\[
(a+b)+c=a+(b+c).
\]

Với dấu phẩy động, kết quả trung gian có thể bị làm tròn khác nhau, nên hai vế không luôn bằng nhau.

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

Trong vế phải, cộng 1 vào một số có độ lớn rất lớn không tạo được thay đổi tương ứng ở độ phân giải của biểu diễn đó. Vì vậy, thay đổi thứ tự cộng hoặc chia công việc tổng hợp cho nhiều luồng có thể làm kết quả gần đúng thay đổi.

### 6.3. Sai số cần được gắn với đại lượng cụ thể

Nếu giá trị thật là \(x\), giá trị tính được là \(\hat{x}\), sai số tuyệt đối là:

\[
|\hat{x}-x|.
\]

Với \(x\ne0\), sai số tương đối là:

\[
\frac{|\hat{x}-x|}{|x|}.
\]

Một bài toán đo khoảng cách có thể chấp nhận sai số tuyệt đối nhỏ theo đơn vị đo; bài toán khác cần xét sai số tương đối theo độ lớn dữ liệu. Gần 0, sai số tương đối đòi hỏi cách xử lý riêng.

Nếu dùng điều kiện so sánh gần đúng như:

\[
|a-b|\le\max(\varepsilon_{abs},\varepsilon_{rel}\max(|a|,|b|)),
\]

thì các ngưỡng phải xuất phát từ độ chính xác đầu vào và yêu cầu đầu ra. Một hằng số nhỏ tùy ý không tự tạo ra bảo đảm đúng cho mọi bài toán. Công thức này cũng không tự xử lý các giá trị không hữu hạn.

Quan hệ “gần bằng trong một ngưỡng” thường không có tính bắc cầu. Có thể có \(a\) gần \(b\), \(b\) gần \(c\), nhưng \(a\) không gần \(c\). Vì vậy không nên mặc nhiên thay nó cho quan hệ bằng nhau khi phân nhóm hoặc xây khóa tập hợp.

### 6.4. Giá trị đặc biệt không phải số thực thông thường

`double` còn có các giá trị như vô cực và `NaN`.

```java
double invalid = Double.NaN;
boolean same = (invalid == invalid); // false
```

Với số thực toán học, \(x=x\) luôn đúng. Giá trị `NaN` không tuân theo quy tắc so sánh số thực đó. Java có `Double.isNaN` để kiểm tra trường hợp này.

Nếu một chứng minh giả sử mọi biến là số thực hữu hạn, cài đặt cần bảo đảm dữ liệu và các phép toán không đưa trạng thái ra ngoài miền đó, hoặc mô hình cần được mở rộng để nói rõ hành vi với giá trị đặc biệt.

## 7. Số thập phân chính xác vẫn cần mô hình rõ

`BigDecimal` có thể biểu diễn chính xác các số thập phân hữu hạn trong phạm vi tài nguyên và quy mô của nó. Tuy nhiên, nó không biểu diễn chính xác mọi số thực hoặc mọi kết quả chia.

Ví dụ \(1/3\) không có biểu diễn thập phân hữu hạn. Nếu yêu cầu kết quả hữu hạn, cần quy định độ chính xác và cách làm tròn.

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");
BigDecimal result = one.divide(three, 2, RoundingMode.HALF_UP);
// result biểu diễn 0.33
```

Cũng cần xem nguồn tạo giá trị:

```java
BigDecimal exactDecimal = new BigDecimal("0.1");
BigDecimal fromBinary = new BigDecimal(0.1);
```

Câu lệnh đầu dùng chuỗi thập phân. Câu lệnh sau nhận giá trị `double` đã được biểu diễn gần đúng rồi chuyển giá trị đó thành `BigDecimal`; việc chuyển kiểu không khôi phục số thập phân dự định ban đầu.

Đối với tiền, một mô hình có thể dùng số nguyên theo đơn vị nhỏ nhất đã quy định, hoặc số thập phân cùng quy tắc làm tròn. Cả hai đều cần nêu rõ đơn vị, miền giá trị, vị trí làm tròn và cách xử lý vượt giới hạn. Kiểu dữ liệu không thay thế các quyết định nghiệp vụ đó.

## 8. Tập hợp toán học và cấu trúc dữ liệu không đồng nhất

### 8.1. Tập hợp không có số lần xuất hiện hoặc thứ tự nội tại

Trong toán học:

\[
\{2,2,5\}=\{2,5\}.
\]

Một danh sách `[2, 2, 5]` vẫn có ba phần tử, với hai lần xuất hiện của giá trị 2. Nếu mô hình cần giữ số lần xuất hiện, biểu diễn bằng một tập hợp có thể làm mất thông tin.

Ngược lại, nếu mô hình chỉ quan tâm tập giá trị duy nhất, danh sách có thể được dùng làm biểu diễn nhưng thuật toán cần chủ động xử lý trùng. Cấu trúc lưu trữ không tự quyết định ý nghĩa toán học của dữ liệu.

### 8.2. Chi phí thao tác thuộc về cách biểu diễn

Ký hiệu \(x\in S\) nói rằng \(x\) thuộc tập \(S\). Ký hiệu này không quy định mất bao nhiêu bước để kiểm tra.

Nếu lưu tập bằng một danh sách chưa sắp xếp, có thể cần duyệt nhiều phần tử. Nếu dùng cấu trúc băm hoặc cây tìm kiếm, chi phí và các điều kiện để có chi phí đó sẽ khác.

Vì vậy, khi phân tích tăng trưởng thuật toán, cần phân biệt thao tác ở mức mô hình với thao tác ở mức cài đặt. Viết một phép kiểm tra thuộc tập không tự làm cho nó có thời gian hằng số.

### 8.3. Bình đẳng của đối tượng phải phù hợp với mô hình

Nếu mô hình xem hai người dùng có cùng mã định danh là một đối tượng, biểu diễn cần có quy tắc so sánh nhất quán với điều đó. So sánh vị trí tham chiếu của hai đối tượng trong bộ nhớ không nhất thiết trả lời câu hỏi “có cùng người dùng không?”.

Trong Java, `==` trên tham chiếu và phương thức `equals` có vai trò khác nhau. Khi dùng cấu trúc băm, hợp đồng của `equals` và `hashCode` cũng cần phù hợp. Nếu ý nghĩa bằng nhau thay đổi trong khi đối tượng đang được dùng làm khóa, cấu trúc có thể không còn được sử dụng theo giả thiết thiết kế ban đầu.

Một tập hợp toán học đã có quan hệ bằng nhau của phần tử. Một cấu trúc dữ liệu phải được cung cấp cách thực hiện quan hệ đó.

## 9. Chuỗi ký tự cũng có nhiều tầng biểu diễn

### 9.1. “Độ dài” cần xác định đang đếm đơn vị nào

Trong Java, `String.length()` đếm đơn vị mã UTF-16. Một ký tự Unicode ngoài vùng biểu diễn bằng một đơn vị mã cần hai đơn vị mã.

```java
String text = "\uD83D\uDE00"; // 😀
int codeUnits = text.length();                    // 2
int codePoints = text.codePointCount(0, text.length()); // 1
```

Hai con số đều đúng cho đại lượng chúng đếm. Chúng không phải hai đáp án cạnh tranh cho cùng một định nghĩa độ dài.

Mặt khác, một ký tự mà người dùng cảm nhận còn có thể gồm nhiều điểm mã, chẳng hạn chữ cái đi cùng dấu kết hợp. Đếm điểm mã cũng chưa luôn bằng đếm ký tự hiển thị.

Nếu yêu cầu “tên người dùng tối đa 20 ký tự”, cần làm rõ đó là số byte, đơn vị mã, điểm mã hay đơn vị ký tự theo giao diện.

### 9.2. Mã hóa là ánh xạ có quy ước

Một chuỗi ký tự khi lưu thành byte cần có bảng mã, chẳng hạn UTF-8. Khi đọc lại, phải dùng cách giải mã tương ứng. Cùng dãy byte được giải mã theo quy ước khác có thể cho nội dung khác hoặc lỗi.

Đây vẫn là vấn đề của hàm diễn giải: dữ liệu chỉ có ý nghĩa khi quy ước biểu diễn được giữ nhất quán giữa nơi ghi và nơi đọc.

## 10. Giá trị thiếu và lỗi cần có chỗ trong mô hình

Một mô hình có thể định nghĩa hàm:

\[
f:\text{Mã người dùng hợp lệ}\to\text{Người dùng}.
\]

Nhưng một thao tác tra cứu thực tế có thể nhận mã không tồn tại hoặc thất bại do kết nối. Nếu kiểu trả về chỉ nói “Người dùng”, mô hình chưa thể hiện đầy đủ các khả năng ấy.

Có thể mô hình hóa rõ kết quả dưới dạng:

\[
\text{Kết quả}=\text{Tìm thấy}(u)\;\mid\;\text{Không tìm thấy}\;\mid\;\text{Lỗi}(e).
\]

Ký hiệu trên liệt kê các trường hợp kết quả, không phải phép cộng số học. Cài đặt có thể dùng kiểu kết quả riêng, ngoại lệ hoặc một cơ chế khác tùy hợp đồng.

Nếu chọn dùng `null`, cần biết nó có nghĩa là không tìm thấy, chưa tính hay thất bại. Gộp nhiều ý nghĩa vào cùng một biểu diễn dễ khiến chương trình suy luận từ dữ liệu thiếu như thể đó là một giá trị hợp lệ.

## 11. Ví dụ tổng hợp: tính trung bình một dãy số đo

Giả sử yêu cầu đã được làm rõ:

- Có từ 1 đến \(10^6\) số đo.
- Mỗi số đo là số nguyên từ 0 đến \(10^9\).
- Tổng phải chính xác.
- Trung bình được trả về bằng `double`, với ý nghĩa giá trị gần đúng.

### 11.1. Mô hình toán học

Với \(n\) số đo \(x_0,\ldots,x_{n-1}\):

\[
S=\sum_{i=0}^{n-1}x_i,
\qquad
\mu=\frac{S}{n}.
\]

Vì \(n\ge1\), phép chia được xác định. Từ giới hạn đầu vào:

\[
0\le S\le10^6\cdot10^9=10^{15}.
\]

### 11.2. Chọn biểu diễn và kiểm tra từng phép toán

Các số đo riêng lẻ vừa kiểu `int`. Tổng tối đa \(10^{15}\) không vừa `int` nhưng vừa `long`.

Vì các số đo không âm, mọi tổng tiền tố cũng không vượt tổng giới hạn trên. Điều này bảo đảm cả các kết quả trung gian của vòng lặp đều vừa `long`.

```java
static double average(int[] values) {
    if (values == null || values.length == 0
            || values.length > 1_000_000) {
        throw new IllegalArgumentException("Invalid sample count");
    }

    long sum = 0L;
    for (int value : values) {
        if (value < 0 || value > 1_000_000_000) {
            throw new IllegalArgumentException("Invalid sample value");
        }
        sum += value;
    }

    return (double) sum / values.length;
}
```

Chuyển sang `double` trước phép chia bảo đảm không thực hiện phép chia nguyên. Kết quả có thể gần đúng vì không phải mọi trung bình hữu tỉ đều biểu diễn chính xác bằng `double`.

### 11.3. Phạm vi bảo đảm

Lập luận trên cho phép khẳng định tổng được tính chính xác với đầu vào đã quy định. Nó không biến kết quả trung bình thành số thực chính xác tuyệt đối.

Nếu yêu cầu đổi sang “kết quả phải làm tròn đến hai chữ số thập phân theo một quy tắc xác định”, cần thay đổi hợp đồng đầu ra và cách tính tương ứng. Nếu cho phép số đo âm hoặc tăng số lượng phần tử, cần kiểm tra lại chặn của các tổng trung gian.

Đây là cách nối một chứng minh trên mô hình với các giới hạn cụ thể của chương trình.

## 12. Cách kiểm tra cầu nối giữa mô hình và chương trình

Khi chuyển một công thức hoặc thuật toán sang mã, hãy đi qua các câu hỏi sau:

| Câu hỏi | Ví dụ điều cần xác định |
| --- | --- |
| Đối tượng toán học là gì? | Số nguyên, số hữu tỉ, số thực, tập hợp, dãy hay chuỗi |
| Miền đầu vào đến đâu? | Có âm không, có rỗng không, tối đa bao nhiêu phần tử |
| Mỗi giá trị lưu có nghĩa gì? | Đồng hay xu, mét hay milimét, byte hay điểm mã |
| Kiểu dữ liệu biểu diễn được miền nào? | Giới hạn số, khả năng biểu diễn chính xác, giá trị đặc biệt |
| Phép toán trung gian có an toàn không? | Tràn số, chia cho 0, mất thông tin khi chuyển kiểu |
| Quan hệ bằng nhau có đúng ý nghĩa không? | Cùng giá trị, cùng mã định danh hay cùng tham chiếu |
| Chi phí cài đặt là gì? | Phép thuộc tập cần duyệt, băm hay so sánh trên cây |
| Đầu ra cần chính xác đến đâu? | Giá trị nguyên chính xác hoặc sai số được quy định |
| Khi không có kết quả hợp lệ thì sao? | Trả trạng thái lỗi, giá trị tùy chọn hoặc ngoại lệ |

Các câu hỏi này giúp bạn xác định điều phải chứng minh. Chúng cũng gợi ra các ca kiểm thử như giá trị gần giới hạn kiểu, đầu vào rỗng, số âm, dữ liệu trùng và số gần 0.

## 13. Tự kiểm tra

### Câu 1

Vì sao `long result = a * b;` vẫn có thể sai nếu `a` và `b` là `int`?

**Gợi ý trả lời:** Phép nhân được thực hiện với các toán hạng `int` trước khi chuyển kết quả sang `long`. Cần chuyển một toán hạng sang `long` trước phép nhân, đồng thời kiểm tra kết quả có vừa `long` không.

### Câu 2

`double average = total / count;` có bảo đảm phép chia số thực không?

**Gợi ý trả lời:** Không. Nếu `total` và `count` đều là kiểu số nguyên, phép chia nguyên xảy ra trước khi gán. Cần chuyển kiểu trước phép chia và xác định `count` khác 0.

### Câu 3

Từ \((a+b)+c=a+(b+c)\) trên số thực, có thể tự do đổi thứ tự cộng `double` mà vẫn bảo đảm cùng kết quả bit không?

**Gợi ý trả lời:** Không. Làm tròn ở các bước trung gian có thể khác nhau.

### Câu 4

Dùng `BigDecimal` có tự làm cho \(1/3\) trở thành một số thập phân hữu hạn chính xác không?

**Gợi ý trả lời:** Không. Cần một biểu diễn khác như phân số nếu muốn giữ chính xác giá trị đó, hoặc phải quy định độ chính xác và cách làm tròn khi dùng biểu diễn thập phân hữu hạn.

### Câu 5

Nếu \(x\in S\) chỉ là một ký hiệu toán học, vì sao chưa thể kết luận thao tác đó có chi phí \(O(1)\)?

**Gợi ý trả lời:** Ký hiệu xác định ý nghĩa, không xác định cách lưu hoặc tìm kiếm. Chi phí phụ thuộc cấu trúc dữ liệu, cài đặt và các giả thiết liên quan.

### Câu 6

Một chuỗi Java có `length()` bằng 2 có chắc chứa hai ký tự mà người dùng nhìn thấy không?

**Gợi ý trả lời:** Không. `length()` đếm đơn vị mã UTF-16. Một ký tự như emoji trong ví dụ có thể cần hai đơn vị mã, và một đơn vị ký tự hiển thị còn có thể gồm nhiều điểm mã.

Khi dùng toán học để lý giải chương trình, hãy nói rõ đối tượng và phép toán ở mỗi lớp. Công thức cung cấp quan hệ cần giữ; biểu diễn và các điều kiện của cài đặt quyết định liệu chương trình có giữ được quan hệ đó hay không.