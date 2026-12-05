# Đẳng thức Boolean và biến đổi biểu thức

Đại số Boolean là hệ đại số dùng hai giá trị \(0\) và \(1\) để mô tả trạng thái sai và đúng. Trong khoa học máy tính, nó xuất hiện trong điều kiện chương trình, thiết kế mạch số, truy vấn dữ liệu, bộ lọc và kiểm tra trạng thái. Nhiều biểu thức Boolean khác hình thức nhưng cho cùng kết quả với mọi cách gán biến. Nhận biết và vận dụng các **đẳng thức Boolean** giúp ta chứng minh hai biểu thức tương đương, rút gọn điều kiện và thiết kế mạch dễ hiểu hơn.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Các luật đại số Boolean là ví dụ cụ thể cho việc biến đổi biểu thức dựa trên định nghĩa và chứng minh tính tương đương.

## 1. Giá trị và phép toán Boolean

Một biến Boolean chỉ nhận một trong hai giá trị:

\[
\{0,1\}
\]

Ta quy ước \(0\) là sai (False), \(1\) là đúng (True). Ba phép toán cơ bản là:

- **Phủ định** (NOT): \(\neg x\), đảo giá trị của \(x\).
- **Hội** (AND): \(x\land y\), bằng \(1\) khi cả \(x\) và \(y\) đều bằng \(1\).
- **Tuyển** (OR): \(x\lor y\), bằng \(1\) khi ít nhất một trong hai giá trị bằng \(1\).

Bảng chân trị:

| \(x\) | \(y\) | \(\neg x\) | \(x\land y\) | \(x\lor y\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 0 | 1 |
| 1 | 1 | 0 | 1 | 1 |

Trong một số tài liệu, phép AND được viết bằng phép nhân \(xy\), còn phép OR được viết bằng dấu cộng \(x+y\). Khi dùng ký hiệu này, phép cộng và nhân là phép toán Boolean, không phải phép cộng và nhân số học thông thường:

\[
x+y\equiv x\lor y,\qquad xy\equiv x\land y.
\]

Phủ định đôi khi được viết là \(\bar{x}\) hoặc \(x'\). Bài học dùng \(\neg x\) và thỉnh thoảng dùng \(xy\), \(x+y\) để biểu diễn ngắn gọn.

## 2. Thế nào là một đẳng thức Boolean?

Hai biểu thức Boolean \(F\) và \(G\) được gọi là **tương đương** nếu chúng cho cùng giá trị với mọi cách gán giá trị cho các biến:

\[
F\equiv G
\iff
\forall \text{ phép gán }v,\quad F(v)=G(v).
\]

Ví dụ:

\[
x\land(y\lor z)
\equiv
(x\land y)\lor(x\land z).
\]

Đây là luật phân phối. Đẳng thức đúng với mọi giá trị của \(x,y,z\), không chỉ với một bộ giá trị cụ thể.

Cần phân biệt hai khái niệm:

- \(F=1\) là phát biểu rằng biểu thức \(F\) có giá trị đúng trong một phép gán cụ thể.
- \(F\equiv G\) là phát biểu rằng hai biểu thức luôn có cùng giá trị trong mọi phép gán.

Muốn chứng minh một đẳng thức, ta có thể lập bảng chân trị cho mọi tổ hợp biến hoặc biến đổi một vế bằng các luật đã biết cho đến khi thu được vế còn lại.

## 3. Các luật cơ bản của đại số Boolean

Các luật dưới đây là nền tảng để rút gọn và biến đổi biểu thức.

### Luật đồng nhất

\[
x\land1=x,\qquad x\lor0=x.
\]

Giá trị \(1\) là phần tử đồng nhất của AND; giá trị \(0\) là phần tử đồng nhất của OR.

### Luật thống trị

\[
x\land0=0,\qquad x\lor1=1.
\]

AND với \(0\) luôn cho \(0\); OR với \(1\) luôn cho \(1\).

### Luật lũy đẳng

\[
x\land x=x,\qquad x\lor x=x.
\]

Lặp lại cùng một điều kiện không làm thay đổi kết quả.

### Luật bù

\[
x\land\neg x=0,\qquad x\lor\neg x=1.
\]

Một biến và phủ định của nó không thể đồng thời đúng; ít nhất một trong hai phải đúng.

### Luật phủ định kép

\[
\neg(\neg x)=x.
\]

Phủ định hai lần trả lại giá trị ban đầu.

### Luật giao hoán

\[
x\land y=y\land x,
\qquad
x\lor y=y\lor x.
\]

Đổi thứ tự hai toán hạng không làm thay đổi kết quả.

### Luật kết hợp

\[
(x\land y)\land z=x\land(y\land z),
\]

\[
(x\lor y)\lor z=x\lor(y\lor z).
\]

Có thể thay đổi cách đặt ngoặc của các phép AND liên tiếp hoặc OR liên tiếp.

### Luật phân phối

AND phân phối qua OR:

\[
x\land(y\lor z)
\equiv
(x\land y)\lor(x\land z).
\]

OR cũng phân phối qua AND:

\[
x\lor(y\land z)
\equiv
(x\lor y)\land(x\lor z).
\]

Cả hai luật đều có vai trò quan trọng khi khai triển hoặc thu gọn biểu thức.

### Luật hấp thụ

\[
x\lor(x\land y)=x,
\]

\[
x\land(x\lor y)=x.
\]

Nếu \(x\) đã đúng thì \(x\land y\) không thể làm thay đổi kết quả của phép OR với \(x\). Tương tự, \(x\land(x\lor y)\) luôn bằng \(x\).

## 4. Luật De Morgan

Luật De Morgan mô tả cách phủ định phân phối qua AND và OR:

\[
\boxed{\neg(x\land y)=\neg x\lor\neg y}
\]

\[
\boxed{\neg(x\lor y)=\neg x\land\neg y}
\]

Với nhiều biến:

\[
\neg(x_1\land x_2\land\cdots\land x_n)
=
\neg x_1\lor\neg x_2\lor\cdots\lor\neg x_n,
\]

\[
\neg(x_1\lor x_2\lor\cdots\lor x_n)
=
\neg x_1\land\neg x_2\land\cdots\land\neg x_n.
\]

Ví dụ, phủ định điều kiện “người dùng đã đăng nhập và có quyền quản trị” là “người dùng chưa đăng nhập hoặc không có quyền quản trị”:

\[
\neg(LoggedIn\land Admin)
\equiv
\neg LoggedIn\lor\neg Admin.
\]

Khi phủ định một biểu thức có nhiều phép toán, hãy đổi AND thành OR, OR thành AND và phủ định từng thành phần. Chỉ đặt dấu phủ định trước toàn bộ biểu thức mà không đổi phép toán bên trong sẽ dẫn đến kết quả sai.

## 5. Luật Boolean hữu ích khi rút gọn

Ngoài các luật cơ bản, một số đẳng thức sau giúp rút gọn biểu thức nhanh hơn.

### Hấp thụ có phủ định

\[
x\lor(\neg x\land y)=x\lor y.
\]

Có thể chứng minh bằng phân phối:

\[
\begin{aligned}
x\lor(\neg x\land y)
&=(x\lor\neg x)\land(x\lor y)\\
&=1\land(x\lor y)\\
&=x\lor y.
\end{aligned}
\]

Đẳng thức đối ngẫu là:

\[
x\land(\neg x\lor y)=x\land y.
\]

### Luật đồng thuận (consensus)

\[
xy\lor\neg x\,z\lor yz
\equiv
xy\lor\neg x\,z.
\]

Thành phần \(yz\) là dư thừa vì khi \(y=z=1\), hoặc \(x=1\) và \(xy=1\), hoặc \(x=0\) và \(\neg xz=1\). Do đó hai thành phần đầu đã bao phủ mọi trường hợp làm \(yz\) đúng.

Ví dụ:

\[
AB\lor\neg A\,C\lor BC
\equiv AB\lor\neg A\,C.
\]

Luật này có ích khi loại bỏ một hạng tử dư trong biểu thức tổng các tích.

### Phủ định của hằng số

\[
\neg0=1,\qquad \neg1=0.
\]

Đây là trường hợp trực tiếp của định nghĩa phép phủ định.

## 6. Nguyên lý đối ngẫu

Mỗi đẳng thức Boolean có một đẳng thức **đối ngẫu** thu được bằng cách đồng thời:

- Đổi AND \((\land)\) thành OR \((\lor)\), và OR thành AND.
- Đổi hằng số \(0\) thành \(1\), và \(1\) thành \(0\).
- Giữ nguyên biến và phép phủ định.

Nếu một đẳng thức là đúng trong đại số Boolean, đẳng thức đối ngẫu của nó cũng đúng.

Ví dụ, luật đồng nhất:

\[
x\land1=x
\]

có đối ngẫu:

\[
x\lor0=x.
\]

Luật thống trị:

\[
x\land0=0
\]

có đối ngẫu:

\[
x\lor1=1.
\]

Luật phân phối thứ nhất có đối ngẫu là luật phân phối thứ hai. Nguyên lý đối ngẫu giúp ghi nhớ và suy ra các luật theo cặp, nhưng cần đổi đồng thời cả phép toán và hằng số. Chỉ đổi một phần sẽ không tạo ra đẳng thức đối ngẫu.

## 7. Chứng minh đẳng thức bằng bảng chân trị

Bảng chân trị kiểm tra đẳng thức bằng cách xét mọi tổ hợp giá trị của các biến. Với \(n\) biến Boolean, có \(2^n\) phép gán.

Ví dụ chứng minh:

\[
x\lor(x\land y)\equiv x.
\]

| \(x\) | \(y\) | \(x\land y\) | \(x\lor(x\land y)\) | \(x\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Hai cột cuối giống nhau ở mọi dòng, nên hai biểu thức tương đương.

### Khi nào nên dùng bảng chân trị?

- Khi biểu thức có ít biến và cần kiểm tra nhanh một đẳng thức.
- Khi muốn phát hiện một phép biến đổi sai.
- Khi cần xác định biểu thức đúng trong những tổ hợp đầu vào nào.

Với nhiều biến, bảng chân trị có \(2^n\) dòng và nhanh chóng trở nên lớn. Khi đó, biến đổi đại số thường gọn hơn và cho thấy lý do hai biểu thức tương đương.

## 8. Chứng minh đẳng thức bằng biến đổi đại số

Một cách chứng minh khác là bắt đầu từ một vế, áp dụng từng luật có tên rõ ràng và kết thúc ở vế còn lại. Mỗi dòng phải tương đương với dòng trước.

Ví dụ chứng minh:

\[
x\land(y\lor\neg y)=x.
\]

Ta có:

\[
\begin{aligned}
x\land(y\lor\neg y)
&=x\land1 &&\text{(luật bù)}\\
&=x &&\text{(luật đồng nhất).}
\end{aligned}
\]

Một chứng minh khác cho luật hấp thụ:

\[
\begin{aligned}
x\lor(x\land y)
&=(x\land1)\lor(x\land y)\\
&=x\land(1\lor y) &&\text{(phân phối)}\\
&=x\land1 &&\text{(thống trị)}\\
&=x. &&\text{(đồng nhất)}
\end{aligned}
\]

Việc ghi tên luật giúp người đọc kiểm tra được từng bước và giúp phát hiện chính xác chỗ sai nếu một phép biến đổi không hợp lệ.

## 9. Ví dụ rút gọn biểu thức

### Ví dụ 1: loại bỏ điều kiện lặp

Rút gọn:

\[
F=x\land y\lor x\land\neg y.
\]

Nhóm nhân tử chung \(x\):

\[
\begin{aligned}
F
&=x\land(y\lor\neg y)\\
&=x\land1\\
&=x.
\end{aligned}
\]

Vậy \(F\equiv x\). Biến \(y\) không ảnh hưởng đến kết quả.

### Ví dụ 2: rút gọn tích của hai tổng

Rút gọn:

\[
F=(x\lor y)\land(x\lor\neg y).
\]

Dùng luật phân phối:

\[
\begin{aligned}
F
&=x\lor(y\land\neg y)\\
&=x\lor0\\
&=x.
\end{aligned}
\]

### Ví dụ 3: rút gọn biểu thức có ba hạng tử

Cho:

\[
F=\neg x\land y\lor x\land y\lor x\land\neg y.
\]

Nhóm hai hạng tử đầu:

\[
\begin{aligned}
F
&=y\land(\neg x\lor x)\lor x\land\neg y\\
&=y\land1\lor x\land\neg y\\
&=y\lor(x\land\neg y)\\
&=(y\lor x)\land(y\lor\neg y)\\
&=(x\lor y)\land1\\
&=x\lor y.
\end{aligned}
\]

Vậy biểu thức ban đầu tương đương \(x\lor y\).

### Ví dụ 4: áp dụng luật De Morgan

Rút gọn phủ định:

\[
F=\neg\big((x\land y)\lor z\big).
\]

Áp dụng De Morgan hai lần:

\[
\begin{aligned}
F
&=\neg(x\land y)\land\neg z\\
&=(\neg x\lor\neg y)\land\neg z.
\end{aligned}
\]

Dạng này có thể hữu ích khi chuyển điều kiện phủ định thành các điều kiện thành phần.

## 10. Dạng tổng các tích và tích các tổng

Hai dạng biểu thức thường dùng trong đại số Boolean là:

- **Tổng các tích (SOP – Sum of Products):** OR của các hạng tử AND, ví dụ \(xy\lor\neg xz\).
- **Tích các tổng (POS – Product of Sums):** AND của các hạng tử OR, ví dụ \((x\lor y)\land(\neg x\lor z)\).

Nhờ luật phân phối, một biểu thức có thể được khai triển về SOP hoặc POS. Hai dạng này thường xuất hiện trong thiết kế mạch logic và biểu diễn hàm Boolean.

Với một hàm Boolean có số biến hữu hạn:

- SOP chuẩn có thể được tạo từ các hàng của bảng chân trị mà đầu ra bằng \(1\). Mỗi hàng tạo một minterm, tức phép AND chứa mọi biến đúng hoặc phủ định theo giá trị của hàng.
- POS chuẩn có thể được tạo từ các hàng mà đầu ra bằng \(0\). Mỗi hàng tạo một maxterm, tức phép OR chứa mọi biến hoặc phủ định của chúng để biểu thức bằng \(0\) đúng tại hàng đó.

Các dạng chuẩn giúp biểu diễn hàm một cách có hệ thống. Chúng không nhất thiết là biểu thức ngắn nhất; sau khi có dạng chuẩn, ta có thể tiếp tục rút gọn bằng các luật Boolean.

## 11. Biến đổi biểu thức điều kiện trong chương trình

Xét điều kiện:

~~~java
if (isLoggedIn && (isAdmin || isOwner)) {
    allowAccess();
}
~~~

Điều kiện có dạng:

\[
LoggedIn\land(Admin\lor Owner).
\]

Dùng luật phân phối, biểu thức tương đương:

\[
(LoggedIn\land Admin)\lor(LoggedIn\land Owner).
\]

Hai cách viết có cùng ý nghĩa logic. Dạng ban đầu thường dễ đọc hơn vì thể hiện rõ yêu cầu đăng nhập trước, sau đó chỉ cần một trong hai vai trò. Dạng phân phối có thể hữu ích khi cần phân tích riêng từng nhánh.

Một ví dụ khác, điều kiện phủ định:

~~~java
if (!(isLoggedIn && hasPermission)) {
    denyAccess();
}
~~~

Theo De Morgan, điều kiện tương đương:

~~~java
if (!isLoggedIn || !hasPermission) {
    denyAccess();
}
~~~

Khi biến đổi điều kiện chương trình, cần giữ nguyên ngữ nghĩa của toán tử. Trong Java, && và || là phép AND/OR logic có đánh giá ngắn mạch; & và | cũng có thể hoạt động trên Boolean nhưng không có cùng hành vi đánh giá ngắn mạch. Đẳng thức đại số mô tả giá trị logic, còn việc thay toán tử trong mã có thể ảnh hưởng đến tác dụng phụ hoặc ngoại lệ khi đánh giá biểu thức.

## 12. Quy trình rút gọn một biểu thức Boolean

Khi cần chứng minh hai biểu thức tương đương hoặc tìm biểu thức gọn hơn, hãy làm theo trình tự:

1. Xác định các biến và quy ước \(0/1\), AND, OR, NOT.
2. Đặt ngoặc để thể hiện rõ thứ tự phép toán.
3. Tìm các cặp bù như \(x\land\neg x\) hoặc \(x\lor\neg x\).
4. Tìm nhân tử chung để dùng phân phối, hoặc dùng De Morgan để chuyển phủ định.
5. Kiểm tra luật hấp thụ và luật đồng thuận để loại bỏ phần dư.
6. Nếu cần, đưa biểu thức về SOP hoặc POS.
7. Kiểm tra kết quả bằng bảng chân trị hoặc thay ngược các luật đã dùng.

Không có một thứ tự biến đổi duy nhất cho mọi biểu thức. Có thể thử nhiều luật, nhưng mỗi bước phải giữ tương đương logic. Mục tiêu cũng cần được xác định: biểu thức ngắn nhất về số ký hiệu, biểu thức dễ đọc, hoặc biểu thức phù hợp với cấu trúc mạch có thể là các yêu cầu khác nhau.

## 13. Những lỗi thường gặp

- **Nhầm phép toán Boolean với số học:** \(1+1=1\) trong phép OR Boolean, còn \(1+1=2\) trong số học thông thường.
- **Chỉ đổi một phép toán khi áp dụng De Morgan:** phủ định của AND là OR của các phủ định; phủ định của OR là AND của các phủ định.
- **Bỏ ngoặc không đúng:** biểu thức \(x\lor y\land z\) thường được hiểu là \(x\lor(y\land z)\), nhưng nên dùng ngoặc khi trình bày phép biến đổi.
- **Dùng luật phân phối sai chiều:** cả hai dạng phân phối đều đúng, nhưng phải giữ đủ các hạng tử.
- **Nhầm tương đương với cùng giá trị trong một trường hợp:** đẳng thức Boolean phải đúng với mọi phép gán.
- **Bỏ mất điều kiện khi rút gọn:** hãy kiểm tra lại bằng bảng chân trị hoặc một phép biến đổi ngược.
- **Không phân biệt đại số và cách đánh giá trong mã:** phép biến đổi giá trị logic không tự bảo đảm tác dụng phụ và thứ tự thực thi giống nhau.

## 14. Bài tập tự kiểm tra

**Bài 1.** Dùng luật đồng nhất, thống trị và bù để rút gọn:

\[
F=x\land1\lor y\land0.
\]

**Bài 2.** Chứng minh:

\[
x\lor(x\land y)\equiv x.
\]

**Bài 3.** Áp dụng De Morgan để viết lại:

\[
\neg(x\lor(y\land z)).
\]

**Bài 4.** Rút gọn:

\[
F=x\land y\lor x\land\neg y.
\]

**Bài 5.** Rút gọn:

\[
F=(x\lor y)\land(x\lor\neg y).
\]

**Bài 6.** Dùng luật đồng thuận để rút gọn:

\[
F=xy\lor\neg xz\lor yz.
\]

**Bài 7.** Viết điều kiện “người dùng đã đăng nhập và là quản trị viên hoặc chủ sở hữu” thành biểu thức Boolean. Sau đó phủ định điều kiện bằng luật De Morgan.

### Đáp án gợi ý

1. \(F=x\lor0=x\).
2. Theo luật phân phối: \(x\lor(x\land y)=(x\lor x)\land(x\lor y)=x\land(x\lor y)=x\), dùng lũy đẳng và hấp thụ; hoặc áp dụng trực tiếp luật hấp thụ.
3. \(\neg x\land\neg(y\land z)=\neg x\land(\neg y\lor\neg z)\).
4. \(F=x\land(y\lor\neg y)=x\land1=x\).
5. \(F=x\lor(y\land\neg y)=x\lor0=x\).
6. \(F=xy\lor\neg xz\); hạng tử \(yz\) là hạng tử đồng thuận dư thừa.
7. Đặt \(L\) là đã đăng nhập, \(A\) là quản trị viên, \(O\) là chủ sở hữu. Điều kiện là \(L\land(A\lor O)\). Phủ định là \(\neg L\lor(\neg A\land\neg O)\).

## Kết luận

Đẳng thức Boolean khẳng định hai biểu thức cho cùng kết quả với mọi phép gán biến. Các luật đồng nhất, thống trị, bù, lũy đẳng, giao hoán, kết hợp, phân phối, hấp thụ, De Morgan và đối ngẫu cung cấp cơ sở để chứng minh và rút gọn biểu thức. Có thể xác minh bằng bảng chân trị hoặc biến đổi đại số từng bước. Trong khoa học máy tính, những kỹ thuật này giúp đơn giản hóa điều kiện chương trình, phân tích bộ lọc và thiết kế mạch logic, đồng thời yêu cầu phân biệt giá trị Boolean với chi tiết đánh giá biểu thức trong ngôn ngữ lập trình.
