# Định lý Menger và quan hệ giữa đường đi với lát cắt

Muốn biết hai vị trí trong một mạng có kết nối bền vững hay không, ta có thể đặt hai câu hỏi tưởng như khác nhau:

- Có nhiều nhất bao nhiêu đường đi độc lập nối chúng?
- Cần phá hỏng ít nhất bao nhiêu kết nối hoặc điểm trung gian để chia cắt chúng?

**Định lý Menger** cho biết hai con số này bằng nhau, khi ta chọn đúng cách hiểu về tính độc lập và sự chia cắt. Đây là một kết quả nền tảng của toán rời rạc: một bài toán tìm nhiều đường đi có thể được giải bằng một bài toán tìm lát cắt nhỏ nhất.

Trong chương **Đường đi và mạng**, bài học này trình bày hai phiên bản của định lý, giải thích các điều kiện cần thiết và xây dựng lập luận qua luồng cực đại. Mục tiêu là rèn cách mô hình hóa mạng, chứng minh một phương án là tối ưu và phân biệt các loại dự phòng trong hệ thống máy tính.

## 1. Hai đầu mút và hai loại độc lập

Xét đồ thị hữu hạn \(G=(V,E)\), với hai đỉnh phân biệt \(s,t\). Trước hết, ta xét đồ thị vô hướng đơn: không có khuyên và không có cạnh song song.

Một đường đi \(s-t\) trong bài là **đường đi đơn**, không lặp đỉnh. Hai đầu mút \(s,t\) luôn được phép dùng chung.

### 1.1. Đường đi không chung cạnh

Một họ đường đi là **không chung cạnh** nếu không cạnh nào xuất hiện trên hai đường khác nhau.

Hai đường như vậy vẫn có thể đi qua cùng một đỉnh trung gian. Ví dụ:

\[
P_1=s-a-x-c-t,\qquad P_2=s-b-x-d-t.
\]

Các cạnh của hai đường khác nhau hoàn toàn, nhưng cả hai đều phụ thuộc đỉnh \(x\).

Ký hiệu:

\[
p_E(s,t)=\text{số đường }s-t\text{ không chung cạnh lớn nhất}.
\]

### 1.2. Đường đi không chung đỉnh trong

**Đỉnh trong** của một đường đi là mọi đỉnh trên đường ngoài hai đầu mút.

Một họ đường đi là **không chung đỉnh trong** nếu hai đường bất kỳ không dùng chung đỉnh nào ngoài \(s,t\).

Ví dụ:

\[
Q_1=s-a-c-t,\qquad Q_2=s-b-d-t
\]

không chung đỉnh trong nếu \(a,b,c,d\) là bốn đỉnh phân biệt.

Ký hiệu:

\[
p_V(s,t)=\text{số đường }s-t\text{ không chung đỉnh trong lớn nhất}.
\]

Trong đồ thị đơn, một họ đường không chung đỉnh trong cũng không chung cạnh. Do đó:

\[
p_V(s,t)\le p_E(s,t).
\]

Chiều ngược lại không đúng, như ví dụ hai đường cùng đi qua \(x\).

## 2. Lát cắt cạnh và tập phân cách đỉnh

### 2.1. Cắt bằng cạnh

Một **tập cạnh phân cách** \(s,t\) là tập \(F\subseteq E\) sao cho trong \(G-F\) không còn đường đi từ \(s\) tới \(t\).

Đặt:

\[
\lambda(s,t)=\min\{|F|:G-F\text{ không có đường }s-t\}.
\]

Đây là số cạnh nhỏ nhất cần xóa để chia cắt hai đầu mút. Ta chỉ xét chia cắt \(s,t\), không yêu cầu mọi thành phần khác của mạng cũng bị tách.

Một cách mô tả lát cắt là chia tập đỉnh thành \(S\) và \(V\setminus S\), với \(s\in S\), \(t\notin S\). Đặt:

\[
\delta(S)=\{\{u,v\}\in E:u\in S,\ v\notin S\}.
\]

Mọi đường \(s-t\) phải đi qua ít nhất một cạnh của \(\delta(S)\). Vì vậy, xóa toàn bộ \(\delta(S)\) chắc chắn chia cắt \(s,t\).

Hai cách tối ưu hóa cho cùng giá trị:

\[
\lambda(s,t)=\min_{S:\,s\in S,\,t\notin S}|\delta(S)|.
\]

Để thấy điều này, lấy một tập phân cách cạnh \(F\), rồi gọi \(S\) là tập đỉnh còn tới được từ \(s\) trong \(G-F\). Mọi cạnh giữa \(S\) và phía ngoài đều phải thuộc \(F\); do đó \(\delta(S)\subseteq F\).

### 2.2. Cắt bằng đỉnh trung gian

Một **tập phân cách đỉnh** là tập:

\[
X\subseteq V\setminus\{s,t\}
\]

sao cho \(G-X\) không còn đường \(s-t\). Xóa một đỉnh đồng thời xóa các cạnh kề với nó.

Với \(s,t\) **không kề nhau**, đặt:

\[
\kappa(s,t)=\min\{|X|:X\subseteq V\setminus\{s,t\},\ G-X\text{ không có đường }s-t\}.
\]

Ta cấm xóa \(s,t\), vì nếu được xóa đầu mút thì một phép xóa đã đủ trong mọi mạng có kết nối. Điều đó không còn đo được mức dự phòng của các tuyến trung gian.

Điều kiện không kề nhau cũng có vai trò thiết yếu: khi có cạnh \(s-t\), xóa tất cả đỉnh trung gian vẫn để nguyên cạnh trực tiếp đó. Sẽ không tồn tại tập phân cách đỉnh theo định nghĩa vừa nêu.

## 3. Bất đẳng thức dễ thấy: nhiều đường buộc lát cắt phải lớn

Giả sử có \(k\) đường \(s-t\) không chung cạnh. Một tập cạnh chia cắt \(s,t\) phải chặn tất cả \(k\) đường. Do mỗi cạnh thuộc nhiều nhất một đường trong họ, tập phân cách phải có ít nhất \(k\) cạnh.

Vì vậy:

\[
p_E(s,t)\le\lambda(s,t).
\]

Tương tự, nếu có \(k\) đường không chung đỉnh trong, mỗi đường phải bị chặn tại ít nhất một đỉnh trong. Một đỉnh bị xóa không thể chặn hai đường trong họ, nên:

\[
p_V(s,t)\le\kappa(s,t)
\]

khi \(s,t\) không kề nhau.

Đây là một nguyên lý đối ngẫu cơ bản: **một họ đường cung cấp cận dưới cho kích thước lát cắt; một lát cắt cung cấp cận trên cho số đường độc lập**.

Điều chưa hiển nhiên là liệu ta luôn tìm được số đường đạt đúng cận trên nhỏ nhất hay không. Định lý Menger khẳng định có.

## 4. Phát biểu định lý Menger

### 4.1. Phiên bản cạnh

Với hai đỉnh phân biệt \(s,t\) trong một đồ thị vô hướng hữu hạn:

\[
\boxed{p_E(s,t)=\lambda(s,t).}
\]

Nói bằng lời: số đường \(s-t\) không chung cạnh lớn nhất bằng số cạnh ít nhất cần xóa để chia cắt \(s\) khỏi \(t\).

Phiên bản này cho phép \(s,t\) kề nhau.

### 4.2. Phiên bản đỉnh

Với hai đỉnh phân biệt **không kề nhau** \(s,t\) trong một đồ thị vô hướng hữu hạn:

\[
\boxed{p_V(s,t)=\kappa(s,t).}
\]

Nói bằng lời: số đường \(s-t\) không chung đỉnh trong lớn nhất bằng số đỉnh trung gian ít nhất cần xóa để chia cắt \(s\) khỏi \(t\).

### 4.3. Trường hợp không có kết nối ban đầu

Nếu không có đường \(s-t\), họ đường lớn nhất có kích thước 0. Tập rỗng đã phân cách hai đầu mút, nên giá trị nhỏ nhất của lát cắt cũng bằng 0.

Do đó, hai phiên bản vẫn đúng mà không cần giả thiết toàn bộ đồ thị liên thông.

### 4.4. “Ít nhất” khác “không thể bớt”

Một tập phân cách **tối thiểu theo bao hàm** là tập không thể bỏ đi bất kỳ phần tử nào mà vẫn còn phân cách được \(s,t\).

Một tập phân cách **có kích thước nhỏ nhất** có số phần tử ít nhất trong tất cả các tập phân cách.

Menger nói về kích thước nhỏ nhất. Một tập không thể bớt phần tử vẫn có thể lớn hơn một tập phân cách ở vị trí khác trong mạng.

## 5. Hai ví dụ làm rõ ý nghĩa

### 5.1. Hai nhánh độc lập hoàn toàn

Xét các cạnh:

\[
E=\{sa,at,sb,bt\}.
\]

```mermaid
flowchart LR
    s --- a
    a --- t
    s --- b
    b --- t
```

Có hai đường không chung đỉnh trong là \(s-a-t\) và \(s-b-t\). Không thể có ba đường không chung cạnh vì \(s\) chỉ có hai cạnh kề.

- Xóa \(sa,sb\) chia cắt \(s,t\): lát cắt cạnh có kích thước 2.
- Xóa \(a,b\) chia cắt \(s,t\): tập phân cách đỉnh có kích thước 2.

Ta có đầy đủ chứng cứ:

\[
p_E(s,t)=\lambda(s,t)=2,
\qquad
p_V(s,t)=\kappa(s,t)=2.
\]

Hai đường cho biết phải xóa ít nhất hai đối tượng tương ứng; hai tập phân cách cho biết chỉ cần hai.

### 5.2. Nhiều kết nối nhưng cùng phụ thuộc một thiết bị

Xét:

\[
E=\{sa,sb,ax,bx,xc,xd,ct,dt\}.
\]

```mermaid
flowchart LR
    s --- a
    s --- b
    a --- x
    b --- x
    x --- c
    x --- d
    c --- t
    d --- t
```

Hai đường:

\[
s-a-x-c-t,\qquad s-b-x-d-t
\]

không chung cạnh. Lát cắt \(\{sa,sb\}\) có kích thước 2, nên:

\[
p_E(s,t)=\lambda(s,t)=2.
\]

Nhưng mọi đường \(s-t\) đều đi qua \(x\), nên \(\{x\}\) là một tập phân cách đỉnh. Vì có ít nhất một đường, tập rỗng không phân cách được:

\[
p_V(s,t)=\kappa(s,t)=1.
\]

Mạng chịu được một sự cố cạnh bất kỳ đối với kết nối \(s-t\), nhưng không chịu được sự cố tại thiết bị \(x\).

## 6. Chứng minh phiên bản cạnh bằng luồng nguyên

Một hướng chứng minh có tính thuật toán là chuyển bài toán đường đi thành bài toán luồng. Ta dùng định lý **luồng cực đại – lát cắt cực tiểu**: giá trị luồng lớn nhất bằng dung lượng lát cắt nhỏ nhất trong một mạng có hướng với dung lượng không âm.

Khi dung lượng là số nguyên, có thể chọn một luồng cực đại có giá trị nguyên trên mọi cung. Tính nguyên rất quan trọng: nó cho phép tách luồng thành các đường đi nguyên vẹn.

### 6.1. Xây mạng dung lượng

Với mỗi cạnh vô hướng \(\{u,v\}\), tạo hai cung:

\[
u\to v,\qquad v\to u,
\]

mỗi cung có dung lượng 1. Chọn nguồn \(s\) và đích \(t\).

Với một lát cắt \((S,V\setminus S)\), mỗi cạnh vô hướng băng qua ranh giới đóng góp đúng một cung đi từ \(S\) ra ngoài. Dung lượng lát cắt có hướng bằng:

\[
|\delta(S)|.
\]

Do đó, giá trị luồng cực đại bằng \(\lambda(s,t)\).

### 6.2. Vì sao hai cung ngược chiều không làm sai bài toán?

Mạng biến đổi ban đầu cho phép một đơn vị luồng đi từ \(u\) sang \(v\) đồng thời với một đơn vị đi từ \(v\) sang \(u\). Trong đồ thị gốc, hai lần dùng đó cùng tiêu thụ một cạnh vô hướng.

Ta khắc phục bằng cách triệt tiêu luồng đối nhau: trừ cùng một lượng khỏi hai cung \(u\to v\) và \(v\to u\). Phép triệt tiêu giữ nguyên độ chênh luồng vào–ra ở mọi đỉnh, vì thế giữ nguyên giá trị luồng.

Với luồng nguyên và dung lượng 1, nếu cả hai chiều đều mang 1 thì có thể đưa cả hai về 0. Sau khi xử lý mọi cạnh, không cạnh vô hướng nào được dùng theo cả hai chiều.

### 6.3. Tách luồng thành các đường đi

Một luồng nguyên có thể được phân rã thành:

- Các đường có hướng từ \(s\) tới \(t\), mỗi đường mang một lượng nguyên dương.
- Các chu trình luồng, nếu có; có thể loại bỏ chúng mà không đổi giá trị luồng.

Vì các cung có dung lượng 1, mỗi đường được lấy ra mang một đơn vị. Sau bước triệt tiêu, các đường này không chung cạnh vô hướng.

Vậy một luồng cực đại giá trị \(\lambda(s,t)\) tạo ra \(\lambda(s,t)\) đường không chung cạnh:

\[
p_E(s,t)\ge\lambda(s,t).
\]

Kết hợp với bất đẳng thức ngược đã chứng minh:

\[
p_E(s,t)=\lambda(s,t).
\]

Chứng minh đồng thời chỉ ra cách xây dựng các đường đạt tối ưu.

## 7. Chứng minh phiên bản đỉnh bằng phép tách đỉnh

Muốn cấm hai đường dùng chung một đỉnh trung gian, ta cho mỗi đỉnh đó một “cổng” dung lượng 1.

Giả sử \(s,t\) không kề nhau, \(n=|V|\), và chọn \(M=n+1\).

### 7.1. Xây mạng mới

Với mỗi đỉnh \(v\notin\{s,t\}\):

1. Tạo hai đỉnh \(v_{in}\), \(v_{out}\).
2. Thêm cung \(v_{in}\to v_{out}\) có dung lượng 1.

Giữ \(s,t\) không tách. Với mỗi cạnh vô hướng \(\{u,v\}\), thêm hai cung theo hai chiều, nối đầu ra của một đỉnh tới đầu vào của đỉnh kia, mỗi cung có dung lượng \(M\). Đầu vào và đầu ra của \(s,t\) đều được hiểu là chính đỉnh đó.

Ví dụ, cạnh \(u-v\) giữa hai đỉnh trung gian trở thành:

\[
u_{out}\to v_{in},\qquad v_{out}\to u_{in}.
\]

Mọi đường đi qua \(v\) buộc phải dùng cung \(v_{in}\to v_{out}\). Dung lượng 1 bảo đảm tổng lượng luồng đi qua \(v\) không vượt quá một đơn vị.

### 7.2. Vì sao dùng \(M=n+1\)?

Vì \(s,t\) không kề nhau, xóa toàn bộ \(n-2\) đỉnh trung gian chắc chắn chặn mọi đường \(s-t\). Trong mạng tách đỉnh, xóa các cung cổng tương ứng cũng chặn được mọi đường, nên tồn tại lát cắt dung lượng không quá \(n-2\).

Vì \(M>n-2\), một lát cắt nhỏ nhất không thể chứa bất kỳ cung nào có dung lượng \(M\). Nó chỉ cắt các cung cổng dung lượng 1.

Như vậy, ký hiệu “dung lượng vô hạn” thường dùng trong sơ đồ thực tế có thể được thay bằng một số hữu hạn đủ lớn và đã được chứng minh là đủ.

### 7.3. Lát cắt mới tương ứng với tập phân cách đỉnh

Nếu xóa một tập đỉnh trung gian \(X\) trong đồ thị gốc, xóa các cung cổng tương ứng sẽ chia cắt nguồn và đích trong mạng mới. Vì thế dung lượng lát cắt nhỏ nhất không lớn hơn \(|X|\).

Ngược lại, xét một lát cắt nhỏ nhất trong mạng mới. Nó chỉ chứa các cung cổng. Lấy \(X\) là các đỉnh gốc tương ứng. Nếu đồ thị gốc sau khi xóa \(X\) còn một đường \(s-t\), đường đó sẽ chuyển thành một đường tránh toàn bộ cung đã cắt trong mạng mới, mâu thuẫn.

Do đó:

\[
\text{dung lượng lát cắt nhỏ nhất trong mạng mới}=\kappa(s,t).
\]

### 7.4. Luồng mới tương ứng với các đường không chung đỉnh trong

Tách một luồng nguyên cực đại thành các đường đơn vị. Hai đường khác nhau không thể cùng qua một đỉnh trung gian \(v\), vì cung cổng của \(v\) chỉ có dung lượng 1.

Các đường trong mạng mới vì vậy cho một họ đường không chung đỉnh trong ở đồ thị gốc. Ngược lại, mọi họ đường như vậy tạo được luồng nguyên cùng giá trị.

Áp dụng luồng cực đại – lát cắt cực tiểu:

\[
p_V(s,t)=\kappa(s,t).
\]

## 8. Đường tăng luồng: vì sao chọn đường tham lam có thể sai?

Một ý tưởng tự nhiên là tìm một đường \(s-t\), xóa các cạnh của nó, rồi tiếp tục. Cách này có thể chọn đường đầu tiên làm mất cơ hội tìm họ đường lớn nhất.

Xét đồ thị **có hướng** với các cung:

\[
s\to a,\ s\to b,\ a\to b,\ a\to t,\ b\to t.
\]

Có hai đường không chung cung:

\[
s\to a\to t,\qquad s\to b\to t.
\]

Nhưng nếu chọn trước \(s\to a\to b\to t\) rồi xóa các cung đã dùng, ta không tìm được đường thứ hai.

Thuật toán luồng giữ **mạng dư**, trong đó mỗi lượng luồng đã gửi tạo khả năng hoàn lại luồng qua cung ngược. Sau lựa chọn ban đầu, đường tăng luồng:

\[
s\to b\to a\to t
\]

sử dụng cung dư \(b\to a\) để hủy luồng cũ trên \(a\to b\). Kết quả cuối cùng là hai tuyến \(s\to a\to t\) và \(s\to b\to t\).

Cung dư ngược thể hiện một quyền điều chỉnh lựa chọn trước đó. Nó không nhất thiết là kết nối vật lý đi ngược chiều trong đồ thị gốc.

Ví dụ giải thích tại sao chứng minh Menger bằng luồng cần khả năng sắp xếp lại các đường, thay vì chỉ ghép thêm đường mới vào một lựa chọn cố định.

## 9. Từ kết quả tính toán đến chứng nhận tối ưu

Định lý giúp ta tạo hai chứng cứ kiểm tra độc lập:

1. Một họ \(k\) đường độc lập cho biết giá trị tối ưu **ít nhất** là \(k\).
2. Một tập phân cách kích thước \(k\) cho biết giá trị tối ưu **nhiều nhất** là \(k\).

Khi có cả hai, không cần thử mọi họ đường hay mọi tập phân cách để kết luận tối ưu.

### 9.1. Lấy lát cắt từ mạng dư

Sau khi tìm được luồng cực đại, gọi \(S\) là tập đỉnh tới được từ nguồn bằng các cung còn dung lượng dư dương. Không có đường tăng luồng nữa nên đích không thuộc \(S\).

Các cung gốc đi từ \(S\) ra ngoài tạo thành một lát cắt nhỏ nhất. Trong mạng cạnh dung lượng 1, chúng cho tập cạnh cần xóa. Trong mạng tách đỉnh, các cung cổng băng qua lát cắt cho tập đỉnh phân cách.

### 9.2. Kiểm tra chứng nhận

Với chứng nhận cạnh:

- Kiểm tra từng đường hợp lệ và nối đúng \(s,t\).
- Kiểm tra không có cạnh xuất hiện trong hai đường.
- Xóa tập cạnh được báo cáo và chạy BFS hoặc DFS để xác minh \(t\) không còn tới được từ \(s\).
- So sánh số đường với số cạnh trong tập phân cách.

Với chứng nhận đỉnh, thay điều kiện không chung cạnh bằng không chung đỉnh trong, và xóa đúng các đỉnh trung gian được báo cáo.

Một phần mềm có thể xuất cả phương án dự phòng và điểm nghẽn đạt cùng giá trị. Điều này giúp người dùng kiểm tra kết quả bằng các thao tác đơn giản hơn việc tự chạy lại thuật toán tối ưu.

### 9.3. Kích thước và chi phí tính toán

Mạng cho phiên bản cạnh có \(O(|V|)\) đỉnh và \(O(|E|)\) cung. Mạng tách đỉnh có \(O(|V|)\) đỉnh và \(O(|V|+|E|)\) cung. Phép biến đổi chỉ làm tăng kích thước theo hệ số hằng.

Vì vậy, một thuật toán luồng cực đại thời gian đa thức cũng cho thuật toán thời gian đa thức cho hai bài toán đường đi này. Chẳng hạn, Edmonds–Karp có độ phức tạp \(O(N A^2)\) trên mạng biến đổi có \(N\) đỉnh và \(A\) cung.

Nếu chỉ muốn biết có điểm yếu do **một** cạnh hoặc **một** đỉnh hay không, các thuật toán cầu và điểm khớp bằng DFS có thể hiệu quả hơn. Menger xử lý cả những lát cắt gồm nhiều đối tượng và cung cấp số tuyến độc lập chính xác cho cặp đầu mút.

## 10. Quan hệ với khả năng chịu lỗi

### 10.1. Chịu tối đa \(r\) sự cố cạnh

Để kết nối \(s-t\) còn tồn tại sau **mọi** tập không quá \(r\) cạnh hỏng, điều kiện cần và đủ là:

\[
\lambda(s,t)\ge r+1.
\]

Theo Menger, điều này tương đương với tồn tại ít nhất \(r+1\) đường \(s-t\) không chung cạnh.

Cần phân biệt:

- Nếu \(\lambda(s,t)=k\), mọi tập ít hơn \(k\) cạnh hỏng đều không thể chia cắt cặp này.
- Có ít nhất một tập đúng \(k\) cạnh chia cắt được cặp này.
- Không phải mọi tập \(k\) cạnh đều chia cắt được cặp này.

### 10.2. Chịu sự cố đỉnh trung gian

Với \(s,t\) không kề nhau, để kết nối còn tồn tại sau mọi tập không quá \(r\) đỉnh trung gian hỏng, cần và đủ:

\[
\kappa(s,t)\ge r+1.
\]

Tương đương, phải có ít nhất \(r+1\) đường không chung đỉnh trong. Các đầu mút được giả định vẫn hoạt động; nếu \(s\) hoặc \(t\) hỏng, chính yêu cầu kết nối giữa hai đầu mút đó không còn thực hiện được.

### 10.3. Cục bộ và toàn mạng

Các số \(\lambda(s,t)\), \(\kappa(s,t)\) đo một cặp cụ thể. Một mạng có ba tuyến độc lập giữa hai trung tâm dữ liệu vẫn có thể chứa một nhánh chỉ nối bằng một cạnh cầu ở nơi khác.

Trong đồ thị liên thông có ít nhất hai đỉnh, độ liên thông cạnh toàn cục có thể được viết:

\[
\lambda(G)=\min_{s\ne t}\lambda(s,t).
\]

Vì thế muốn chịu mọi sự cố gồm tối đa \(r\) cạnh trên toàn mạng, ta phải bảo đảm không có cặp đỉnh nào có lát cắt cạnh kích thước nhỏ hơn \(r+1\).

Đối với đỉnh, có cách phát biểu toàn cục thuận tiện: một đồ thị có ít nhất \(k+1\) đỉnh là \(k\)-liên thông đỉnh khi và chỉ khi mọi cặp đỉnh phân biệt có ít nhất \(k\) đường không chung đỉnh trong. Phát biểu này bao gồm cả cặp kề nhau, nhưng không nên suy ra bằng cách gán trực tiếp định nghĩa tập phân cách đỉnh ở trên cho cặp có cạnh nối trực tiếp.

## 11. Các giả thiết dễ bị dùng sai

### 11.1. Cặp đầu mút kề nhau

Cho tam giác \(s-a-t-s\). Có hai đường không chung đỉnh trong:

\[
s-t,\qquad s-a-t.
\]

Nhưng xóa đỉnh trung gian duy nhất \(a\) vẫn còn cạnh \(s-t\). Không tồn tại tập đỉnh khác \(s,t\) phân cách cặp này.

Vì vậy, không viết \(p_V(s,t)=\kappa(s,t)\) theo định nghĩa ở bài này khi \(s,t\) kề nhau. Có thể dùng các quy ước hoặc biến thể khác, nhưng phải phát biểu rõ việc xử lý cạnh trực tiếp.

### 11.2. Đồ thị có hướng

Menger cũng có phiên bản có hướng:

- Số đường có hướng từ \(s\) tới \(t\) không chung cung lớn nhất bằng số cung ít nhất cần xóa để chặn mọi đường có hướng đó.
- Khi không có cung trực tiếp \(s\to t\), phiên bản đỉnh dùng các đường có hướng không chung đỉnh trong và tập đỉnh trung gian chặn mọi đường từ \(s\) tới \(t\).

Chỉ xét hướng \(s\to t\). Một tuyến từ \(t\) về \(s\) không thay thế cho tuyến từ \(s\) tới \(t\).

### 11.3. Số lượng khác chi phí

Nếu mục tiêu là số đường không chung cạnh, dùng dung lượng 1 cho mỗi cạnh. Trọng số biểu diễn độ trễ hoặc chi phí xây dựng không tự động là dung lượng phù hợp.

Nếu mỗi cạnh có khả năng tải nhiều đơn vị, luồng cực đại – lát cắt cực tiểu so sánh lượng tải với **tổng dung lượng** lát cắt. Kết quả khi đó có thể cho phép nhiều đơn vị dùng cùng một cạnh; nó không còn đếm số đường không chung cạnh theo nghĩa của Menger.

### 11.4. Độc lập trên mô hình khác độc lập vật lý

Hai tuyến khác cạnh trên sơ đồ có thể cùng đi trong một ống cáp. Hai tuyến khác thiết bị có thể dùng chung nguồn điện. Hỏng một tài nguyên chung có thể làm cả hai mất tác dụng.

Để kết luận chịu lỗi đúng, mô hình phải biểu diễn loại đối tượng có thể hỏng. Có thể cần bổ sung đỉnh đại diện cho tài nguyên chung hoặc dùng mô hình sự cố theo nhóm.

## 12. Bài tập tự kiểm tra

### Bài 1: Ba nhánh song song

Đồ thị có các cạnh \(sa,at,sb,bt,sc,ct\), với \(a,b,c\) phân biệt.

1. Tìm số đường không chung cạnh lớn nhất.
2. Tìm số đường không chung đỉnh trong lớn nhất.
3. Chỉ ra một lát cắt cạnh và một tập phân cách đỉnh đạt tối ưu.

**Gợi ý đối chiếu:** Cả hai số đều bằng 3. Các đường là \(s-a-t\), \(s-b-t\), \(s-c-t\). Lát cắt cạnh \(\{sa,sb,sc\}\) và tập đỉnh \(\{a,b,c\}\) đều có kích thước 3.

### Bài 2: Một tập tối thiểu chưa chắc nhỏ nhất

Cho hai đường \(s-a-b-t\) và \(s-c-b-t\), không có cạnh nào khác. Xét hai tập đỉnh \(X_1=\{a,c\}\), \(X_2=\{b\}\).

**Gợi ý đối chiếu:** Cả hai đều phân cách \(s,t\), và \(X_1\) không thể bớt phần tử nào mà vẫn phân cách. Tuy nhiên, \(X_2\) chỉ có một phần tử, nên \(X_1\) không có kích thước nhỏ nhất. Mọi đường đi qua \(b\), vì vậy \(p_V(s,t)=1\).

### Bài 3: Chứng nhận còn thiếu

Một chương trình xuất ba đường không chung cạnh từ \(s\) đến \(t\). Có thể kết luận số đường lớn nhất bằng 3 chưa?

**Gợi ý đối chiếu:** Chưa. Ta mới có cận dưới bằng 3. Cần thêm cận trên bằng 3, chẳng hạn một tập ba cạnh phân cách \(s,t\), hoặc kết quả luồng cực đại đã được kiểm chứng.

### Bài 4: Yêu cầu chịu hai sự cố

Một hệ thống phải giữ liên lạc giữa \(s,t\) sau mọi sự cố gồm tối đa hai đường truyền. Cần ít nhất bao nhiêu tuyến không chung cạnh?

**Gợi ý đối chiếu:** Ít nhất ba. Hai tuyến chỉ bảo đảm chịu được một sự cố cạnh tùy ý. Ba tuyến không chung cạnh bảo đảm hai cạnh hỏng không thể chặn hết cả ba tuyến.

### Bài 5: Chọn dung lượng khi tách đỉnh

Trong bài toán tìm đường không chung đỉnh trong, vì sao cung cổng có dung lượng 1 nhưng cung biểu diễn kết nối gốc được cho dung lượng \(M\) lớn?

**Gợi ý đối chiếu:** Tài nguyên cần giới hạn là đỉnh trung gian. Dung lượng lớn làm cho lát cắt nhỏ nhất chọn các cung cổng, để có thể đọc ra một tập phân cách đỉnh. Nếu cho mọi cung dung lượng 1, lát cắt có thể cắt các kết nối và không còn trực tiếp biểu diễn tập đỉnh cần xóa.

## 13. Những điều cần nắm vững

Định lý Menger liên kết một bài toán cực đại và một bài toán cực tiểu: số đường độc lập lớn nhất bằng số đối tượng ít nhất cần xóa để chặn mọi đường. Độc lập theo cạnh đi với lát cắt cạnh; độc lập theo đỉnh trong đi với tập phân cách đỉnh trung gian.

Điều kiện hai đầu mút không kề nhau là thiết yếu trong phiên bản đỉnh được phát biểu bằng phép xóa đỉnh trung gian. Tính nguyên của luồng và phép tách đỉnh giải thích vì sao có thể chuyển bài toán thành thuật toán xây dựng các tuyến và điểm nghẽn cụ thể.

Một lời giải thuyết phục nên đưa ra cả các đường đạt được lẫn một lát cắt có cùng kích thước. Cặp chứng cứ đó vừa chứng minh tính tối ưu, vừa cho biết cần cải thiện vị trí nào nếu muốn mạng có khả năng chịu lỗi cao hơn.