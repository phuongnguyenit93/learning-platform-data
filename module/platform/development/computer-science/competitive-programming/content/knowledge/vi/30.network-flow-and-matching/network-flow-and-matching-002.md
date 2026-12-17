# Hiểu cạnh dư, luồng tăng và lát cắt

## 1. Vì sao gửi luồng theo một đường chưa đủ?

Cho một mạng có hướng, mỗi cạnh có một sức chứa không âm. Ta muốn gửi nhiều luồng nhất từ nguồn \(s\) tới đích \(t\), không vượt sức chứa cạnh và bảo toàn luồng tại các đỉnh trung gian.

Một cách nghĩ tự nhiên là:

1. Tìm một đường từ \(s\) tới \(t\).
2. Gửi thêm luồng theo đường đó.
3. Lặp tới khi không gửi thêm được.

Nhưng “không gửi thêm được” phải được kiểm tra trên **mạng dư**, không chỉ trên các cạnh gốc còn chỗ trống.

Một lựa chọn trước có thể dùng năng lực ở vị trí không thuận lợi. Muốn đạt tối ưu, thuật toán phải có cách điều chỉnh hoặc hủy một phần luồng cũ rồi phân phối lại.

**Cạnh dư ngược** biểu diễn quyền điều chỉnh đó. Nó không có nghĩa đầu vào tự nhiên có thêm một tuyến vận chuyển ngược chiều. Nó là một phép toán trên nghiệm luồng hiện tại.

Bài học kết nối ba khái niệm:

- **Cạnh dư:** còn có thể thay đổi luồng theo một hướng bao nhiêu.
- **Đường tăng luồng:** một đường từ nguồn tới đích trong mạng dư.
- **Lát cắt:** một cách chia các đỉnh để chặn mọi đường từ nguồn tới đích.

Từ đó, ta hiểu được vì sao không còn đường tăng thì luồng hiện tại đã lớn nhất, cách kiểm tra lời giải và cách cài đặt cạnh đảo mà không nhầm cạnh song song hoặc cạnh gốc ngược chiều.

## 2. Mạng luồng và các điều kiện hợp lệ

### 2.1. Dữ kiện đầu vào

Mạng gồm:

- Tập đỉnh \(V\), có \(n\) đỉnh.
- Tập cạnh có hướng \(E\).
- Nguồn \(s\), đích \(t\), với \(s\ne t\).
- Sức chứa \(c_e\ge0\) cho mỗi cạnh gốc \(e\).

Các đỉnh được đánh số từ \(0\) tới \(n-1\). Mỗi cạnh gốc có danh tính riêng, dù nhiều cạnh có thể cùng hai đầu mút.

Sức chứa là giới hạn, không phải chi phí. Bài luồng cực đại trong bài học tối đa hóa lượng gửi được, chưa tối thiểu hóa tiền hay quãng đường.

### 2.2. Giới hạn sức chứa

Với mỗi cạnh gốc \(e=(u,v)\), chọn lượng luồng \(f_e\) thỏa:

\[
0\le f_e\le c_e.
\]

Một cạnh sức chứa \(0\) vẫn có thể xuất hiện trong đầu vào, nhưng ban đầu không cho gửi thêm luồng theo chiều của nó.

Luồng trong bài học không có cận dưới dương. Nếu đề yêu cầu mỗi cạnh phải gửi ít nhất một lượng nào đó, cần một phép biến đổi hoặc thuật toán bổ sung.

### 2.3. Bảo toàn tại đỉnh trung gian

Với mọi \(v\notin\{s,t\}\):

\[
\sum_{e:\,e\text{ đi vào }v}f_e
=
\sum_{e:\,e\text{ đi ra }v}f_e.
\]

Lượng đi vào một đỉnh trung gian phải bằng lượng đi ra. Đỉnh không tự tạo hoặc tiêu thụ luồng.

Điều kiện tại nguồn và đích khác: nguồn phát luồng ròng, đích nhận luồng ròng.

### 2.4. Giá trị luồng là lượng ròng từ nguồn

Định nghĩa:

\[
|f|=
\sum_{e:\,e\text{ đi ra }s}f_e
-
\sum_{e:\,e\text{ đi vào }s}f_e.
\]

Nhờ bảo toàn, đây cũng là lượng ròng đi vào đích:

\[
|f|=
\sum_{e:\,e\text{ đi vào }t}f_e
-
\sum_{e:\,e\text{ đi ra }t}f_e.
\]

Không luôn đồng nhất giá trị luồng với tổng luồng đi ra nguồn nếu mô hình cho phép cả cạnh đi vào nguồn.

Một vòng luồng tuần hoàn có thể tồn tại mà không tăng lượng ròng từ \(s\) tới \(t\). Bài toán chỉ tối đa hóa giá trị \(|f|\).

### 2.5. Nghiệm khởi đầu

Khi sức chứa không âm và không có cận dưới, đặt:

\[
f_e=0
\]

cho mọi cạnh là một luồng hợp lệ, giá trị \(0\).

Thuật toán tăng luồng bắt đầu từ đây rồi giữ các điều kiện hợp lệ sau mỗi lần thay đổi.

## 3. Mỗi cạnh gốc tạo hai hướng thay đổi

Xét cạnh gốc \(e=(u,v)\), sức chứa \(c_e\), luồng hiện tại \(f_e\).

### 3.1. Hướng xuôi: tăng luồng trên cạnh

Còn có thể tăng tối đa:

\[
r_e^+=c_e-f_e.
\]

Mạng dư có một cung từ \(u\) tới \(v\) với sức chứa dư này.

Nếu \(f_e=c_e\), cạnh đã đầy, sức chứa dư xuôi bằng \(0\). Không thể tăng tiếp theo chiều đó nếu chưa thay đổi nghiệm.

### 3.2. Hướng ngược: giảm luồng đã gửi

Có thể giảm tối đa \(f_e\) đơn vị luồng trên cạnh gốc. Mạng dư có cung:

\[
v\to u
\]

với sức chứa:

\[
r_e^-=f_e.
\]

Đi trên cung dư ngược một lượng \(\Delta\) nghĩa là:

\[
f_e\leftarrow f_e-\Delta.
\]

Nó hủy một phần luồng trước trên \(u\to v\), không tạo một luồng gốc âm và không khẳng định mạng đầu vào cho vận chuyển ngược.

### 3.3. Bảng minh họa

Cạnh \(u\to v\) có sức chứa \(7\):

| Luồng gốc \(f_e\) | Dư xuôi \(u\to v\) | Dư ngược \(v\to u\) |
|---:|---:|---:|
| \(0\) | \(7\) | \(0\) |
| \(3\) | \(4\) | \(3\) |
| \(7\) | \(0\) | \(7\) |

Với \(f_e=3\):

- Đi dư xuôi thêm \(2\): luồng gốc thành \(5\), dư xuôi còn \(2\), dư ngược thành \(5\).
- Đi dư ngược \(1\): luồng gốc thành \(2\), dư xuôi thành \(5\), dư ngược còn \(2\).

Hai sức chứa dư của **cùng một cặp đại diện cạnh gốc** luôn có tổng:

\[
r_e^++r_e^-=c_e.
\]

### 3.4. Vì sao sức chứa dư phải dương mới được đi?

Một cung dư bằng \(0\) không cho thay đổi thêm theo hướng đó.

Khi BFS hoặc DFS tìm đường tăng, chỉ xét cung:

~~~cpp
remaining > 0
~~~

Không coi một cung tồn tại trong danh sách kề nhưng đã hết dư là một bước hợp lệ.

Mạng dư giữ cả các cung bằng \(0\) trong bộ nhớ để có thể được tăng lại sau một lần hoàn luồng. Việc lưu một bản ghi không đồng nghĩa bản ghi đó đang đi được.

## 4. Cạnh dư ngược khác cạnh gốc ngược chiều

### 4.1. Hai cạnh gốc độc lập

Giả sử đầu vào có:

~~~text
Cạnh e: u -> v, sức chứa 5
Cạnh g: v -> u, sức chứa 2
~~~

Đây là hai cạnh gốc riêng. Mỗi cạnh cần một cặp dư riêng:

- Cạnh \(e\): cung xuôi \(u\to v\), cung hủy \(v\to u\).
- Cạnh \(g\): cung xuôi \(v\to u\), cung hủy \(u\to v\).

Mạng lưu bốn bản ghi dư.

Nếu đã gửi \(3\) đơn vị trên \(e\), từ \(v\) tới \(u\) có thể có:

- Quyền hủy \(3\) đơn vị trên cạnh \(e\).
- Quyền gửi mới tối đa \(2\) đơn vị trên cạnh \(g\), nếu chưa dùng nó.

Hai quyền có cùng hướng nhưng tác động lên hai biến luồng khác nhau.

### 4.2. Không lấy cạnh gốc ngược làm reverse của nhau

Khi thêm cạnh \(u\to v\), phải tạo một cung hủy mới có sức chứa ban đầu bằng \(0\).

Không tìm một cạnh đầu vào \(v\to u\) rồi tự gán nó là cung reverse của cạnh vừa thêm. Làm vậy trộn hai sức chứa gốc và không còn truy lại được luồng của từng cạnh đúng theo định nghĩa.

Nếu chỉ cần giá trị cực đại, có một số cách gộp hoặc biểu diễn luồng ròng khác có thể hợp lệ. Nhưng chúng cần quy ước riêng. Cài đặt trong bài giữ từng cạnh gốc độc lập để cả giá trị lẫn luồng theo mã cạnh đều rõ.

### 4.3. Cạnh song song

Hai cạnh gốc \(u\to v\) có sức chứa \(2\) và \(4\) cũng tạo hai cặp dư, tổng bốn bản ghi.

Có thể gộp sức chứa thành \(6\) khi chỉ quan tâm tổng luồng và không có dữ liệu riêng cho từng cạnh. Nếu cần in luồng, mã cạnh hoặc xử lý thuộc tính khác, giữ từng cạnh riêng thường dễ kiểm tra hơn.

Không ghi đè sức chứa cạnh trước bằng cạnh sau trong một ma trận mà quên cộng hoặc giữ đúng danh tính.

### 4.4. Khuyên

Khuyên \(u\to u\) không giúp tăng lượng ròng từ nguồn tới đích. Thuật toán có thể bỏ qua nó hoặc giữ một cặp dư an toàn.

Nếu cấu trúc reverse dùng chỉ số trong hai danh sách kề, trường hợp hai đầu bằng nhau cần được xử lý cẩn thận. Cách dùng mảng cung phẳng với hai cung liền nhau trong chương trình sau giữ được phép ghép cặp kể cả khuyên.

Khuyên không làm một đường tăng đơn có thêm giá trị, vì đi qua nó chỉ quay lại cùng một đỉnh.

## 5. Đường tăng luồng và nút thắt

### 5.1. Định nghĩa đường tăng

Một đường tăng là đường từ \(s\) tới \(t\) trong mạng dư, mọi cung trên đường có sức chứa dư dương.

Đường có thể gồm:

- Cung xuôi của các cạnh gốc.
- Cung ngược để giảm một phần luồng cũ.
- Cả hai loại xen kẽ.

Không cần cung trên đường đều tồn tại theo cùng hướng trong đầu vào gốc.

### 5.2. Lượng tăng là sức chứa dư nhỏ nhất

Với đường dư \(P\), đặt:

\[
\Delta=\min_{a\in P}r(a).
\]

Đây là nút thắt. Ta có thể thay đổi luồng theo toàn đường một lượng \(\Delta\), nhưng không lớn hơn mà vẫn giữ mọi cung dư không âm.

Với từng cung dư \(a\) trên đường:

\[
r(a)\leftarrow r(a)-\Delta,
\]

\[
r(\overline a)\leftarrow r(\overline a)+\Delta.
\]

\(\overline a\) là đúng cung ghép cặp của \(a\), không phải một cung tùy ý có hai đầu đảo nhau.

### 5.3. Tại sao bảo toàn luồng vẫn đúng?

Tại một đỉnh trung gian của đường tăng:

- Có một bước đi vào theo nghĩa thay đổi ròng.
- Có một bước đi ra với cùng lượng \(\Delta\).

Dù một bước là tăng cạnh gốc hay hủy luồng cũ, thay đổi về cân bằng vào-ra tại đỉnh vẫn bù nhau.

Nguồn tăng lượng phát ròng \(\Delta\), đích tăng lượng nhận ròng \(\Delta\). Vì vậy:

\[
|f_{\text{mới}}|=|f_{\text{cũ}}|+\Delta.
\]

Các giới hạn cạnh vẫn được giữ vì lượng thay đổi không vượt sức chứa dư.

### 5.4. Ít nhất một cung hết dư, nhưng có thể được mở lại

Sau khi tăng đúng nút thắt, ít nhất một cung trên đường có dư bằng \(0\).

Không suy ra cung đó sẽ bị loại vĩnh viễn. Một đường tăng sau có thể đi qua cung ghép ngược, hoàn lại luồng và làm dư của nó dương trở lại.

Mạng dư là dữ liệu động của nghiệm đang xây, không phải đồ thị chỉ xóa cạnh dần mà không bao giờ thêm lại khả năng đi.

## 6. Ví dụ phải hoàn lại một lựa chọn trước

### 6.1. Mạng có hai đơn vị luồng tối ưu

Các đỉnh:

~~~text
s = 0
a = 1
b = 2
c = 3
d = 4
t = 5
~~~

Mọi cạnh có sức chứa \(1\):

~~~text
s -> a
s -> b
a -> c
a -> d
b -> c
c -> t
d -> t
~~~

Có thể gửi hai đơn vị qua:

~~~text
s -> a -> d -> t
s -> b -> c -> t
~~~

### 6.2. Đường tăng đầu chưa thuận lợi

Giả sử trước tiên chọn:

~~~text
s -> a -> c -> t
~~~

Gửi một đơn vị. Các cạnh \(s\to a\), \(a\to c\), \(c\to t\) đã đầy.

Nếu chỉ nhìn các cạnh gốc còn dư xuôi:

- Từ \(s\) còn đi được tới \(b\).
- Từ \(b\) đi được tới \(c\).
- Từ \(c\), cạnh tới \(t\) đã đầy.
- Chưa có đường gốc còn trống tới đích.

Một thuật toán bỏ cung dư ngược sẽ dừng ở giá trị \(1\), sai đáp án.

### 6.3. Đường dư thứ hai

Do đã gửi một đơn vị trên \(a\to c\), mạng dư có cung \(c\to a\) sức chứa \(1\).

Ta có đường dư:

~~~text
s -> b -> c -> a -> d -> t
~~~

Tăng một đơn vị theo đường này:

- Tăng trên \(s\to b\), \(b\to c\), \(a\to d\), \(d\to t\).
- Giảm luồng trên cạnh gốc \(a\to c\) từ \(1\) về \(0\).
- Giữ luồng cũ trên \(s\to a\) và \(c\to t\).

Luồng cuối:

~~~text
s -> a: 1
s -> b: 1
a -> c: 0
a -> d: 1
b -> c: 1
c -> t: 1
d -> t: 1
~~~

Bây giờ hai đường cuối đúng như phương án tối ưu.

Không có lượng hàng vật lý nào bắt buộc phải chạy trên một cạnh đầu vào \(c\to a\). Cung dư đó chỉ điều chỉnh cách luồng đã được phân phối.

### 6.4. Liên hệ với ghép cặp

Nếu \(a,b\) là hai đỉnh phía trái, \(c,d\) là hai đỉnh phía phải:

- Ban đầu ghép \(a\) với \(c\).
- Để ghép thêm \(b\), chuyển ghép của \(a\) sang \(d\), rồi ghép \(b\) với \(c\).

Đường tăng luồng chính là cách thay nhiều quyết định cũ trong một lần điều chỉnh có kiểm soát.

Vì vậy, mạng dư không chỉ cho biết tài nguyên chưa dùng; nó còn giữ những thay đổi ngược cần thiết để vượt qua các lựa chọn tạm thời chưa tối ưu.

## 7. Lát cắt và một cận trên cho mọi luồng

### 7.1. Chia các đỉnh thành hai phía

Một lát cắt nguồn-đích là một phân hoạch:

\[
V=S\cup T,\qquad S\cap T=\varnothing,
\]

với:

\[
s\in S,\qquad t\in T.
\]

Ở đây \(T\) là tên phía đích của lát cắt, không phải ký hiệu một cây.

Mọi đường từ nguồn tới đích phải có ít nhất một lần đi từ \(S\) sang \(T\).

### 7.2. Sức chứa lát cắt chỉ tính cạnh gốc đi ra

Định nghĩa:

\[
c(S,T)=
\sum_{\substack{e=(u,v)\in E\\u\in S,\ v\in T}}c_e.
\]

Chỉ cộng các cạnh gốc từ \(S\) tới \(T\).

Không cộng:

- Cạnh từ \(T\) về \(S\).
- Cạnh có cả hai đầu cùng phía.
- Các cung ngược nhân tạo của mạng dư.

Trong đa đồ thị, mọi cạnh gốc qua lát cắt được tính riêng. Khuyên không cắt qua hai phía.

### 7.3. Luồng ròng qua lát cắt bằng giá trị luồng

Cộng bảo toàn luồng trên mọi đỉnh ở \(S\), trừ nguồn:

- Luồng trên cạnh nội bộ \(S\) xuất hiện một lần vào và một lần ra nên triệt tiêu.
- Chỉ còn các cạnh qua ranh giới.
- Nguồn đóng góp lượng phát ròng \(|f|\).

Vì vậy:

\[
|f|=
\sum_{S\to T}f_e
-
\sum_{T\to S}f_e.
\]

Mỗi \(f_e\ge0\), đồng thời cạnh đi ra có \(f_e\le c_e\). Suy ra:

\[
|f|
\le
\sum_{S\to T}c_e
=
c(S,T).
\]

**Mọi lát cắt đều là một cận trên cho giá trị mọi luồng hợp lệ.**

### 7.4. Một lát cắt có cạnh đầy chưa chắc nhỏ nhất

Tìm thấy một cạnh đầy chỉ cho biết không đi thêm theo cạnh đó lúc này. Có thể còn đường khác qua phần mạng khác.

Tương tự, một tập cạnh “nhìn như chặn đường” chưa đủ nếu chưa xác định nó là các cạnh ra của một phân hoạch có nguồn và đích ở hai phía.

Muốn chứng minh luồng cực đại bằng lát cắt, cần một lát cắt có sức chứa đúng bằng giá trị luồng hiện tại.

## 8. Không còn đường tăng thì có chứng chỉ tối ưu

### 8.1. Tập tới được trong mạng dư cuối

Giả sử không có đường dư từ \(s\) tới \(t\).

Chạy BFS hoặc DFS từ \(s\), chỉ đi các cung dư dương. Gọi \(S\) là tập đỉnh tới được. Đặt:

\[
T=V\setminus S.
\]

Nguồn ở \(S\), đích ở \(T\), nên đây là một lát cắt hợp lệ.

Không dùng tập thăm của một BFS cũ còn tìm được đường tăng rồi giữ nguyên sau các cập nhật. Cần khả năng tới theo mạng dư cuối cùng.

### 8.2. Cạnh gốc từ \(S\) tới \(T\) đã đầy

Nếu cạnh gốc \(u\to v\), \(u\in S,v\in T\), còn dư xuôi dương, BFS dư từ \(s\) có thể đi tới \(u\) rồi tới \(v\).

Điều này trái với \(v\notin S\). Do đó:

\[
c_e-f_e=0
\quad\Longrightarrow\quad
f_e=c_e.
\]

Mọi cạnh gốc đi ra lát cắt đều bão hòa.

### 8.3. Cạnh gốc từ \(T\) về \(S\) có luồng bằng \(0\)

Nếu một cạnh gốc \(u\to v\) với \(u\in T,v\in S\) mang \(f_e>0\), cung dư hủy của nó đi từ \(v\in S\) sang \(u\in T\) và có sức chứa dương.

BFS lại đi sang phía \(T\), mâu thuẫn.

Vì vậy:

\[
f_e=0
\]

trên mọi cạnh gốc đi ngược qua ranh giới.

Đây là chỗ vai trò cung dư ngược xuất hiện trực tiếp trong chứng minh tối ưu. Chỉ kiểm tra cạnh xuôi đầy mà quên luồng đi ngược chưa đủ để suy ra đẳng thức.

### 8.4. Giá trị luồng bằng sức chứa cắt

Thay hai kết quả vào công thức luồng ròng:

\[
|f|
=
\sum_{S\to T}c_e-0
=
c(S,T).
\]

Mọi luồng khác không vượt sức chứa này, nên luồng hiện tại là cực đại.

Đồng thời, mọi lát cắt đều có sức chứa ít nhất \(|f|\), nên lát cắt đang dựng có sức chứa nhỏ nhất.

Ta có định lý **luồng cực đại bằng lát cắt nhỏ nhất**:

\[
\max_f|f|
=
\min_{(S,T)}c(S,T).
\]

### 8.5. Ba mệnh đề tương đương

Với một luồng hợp lệ:

1. Luồng đó là cực đại.
2. Không còn đường tăng trong mạng dư.
3. Tồn tại lát cắt có sức chứa bằng giá trị luồng.

- Còn đường tăng thì tăng được giá trị, chưa cực đại.
- Không còn đường tăng thì dựng được lát cắt bằng giá trị.
- Có lát cắt bằng giá trị thì đã đạt cận trên.

Đây là một tiêu chuẩn kiểm tra có cả nghiệm và chứng chỉ. Một con số luồng tối đa không tự có lời giải thích, còn một luồng hợp lệ đi kèm lát cắt cùng giá trị chứng minh được tối ưu.

### 8.6. Cắt nhỏ nhất có thể không duy nhất

Tập tới được trong mạng dư cuối tạo ra **một** lát cắt nhỏ nhất.

Có thể còn các lát cắt khác cùng sức chứa. Một cài đặt khác có thể trả một phân hoạch khác, nhưng cùng giá trị tối ưu.

Không yêu cầu mọi đỉnh trong mọi lời giải có cùng phía nếu đề chỉ hỏi một lát cắt bất kỳ.

Không suy ra một cạnh nằm trong lát cắt vừa tìm thì nó xuất hiện trong mọi lát cắt nhỏ nhất. Đó là một câu hỏi cấu trúc mạnh hơn.

## 9. Chọn đường tăng: Ford–Fulkerson và Edmonds–Karp

### 9.1. Khung tăng luồng

Khung chung:

~~~text
luồng ban đầu bằng 0
trong khi tồn tại đường dư s -> t:
    tìm nút thắt Delta
    giảm dư trên đường
    tăng dư trên các cung ghép ngược
    cộng Delta vào giá trị luồng
~~~

Chọn đường khác nhau có thể tạo số lần tăng rất khác nhau.

Với sức chứa nguyên, mọi nút thắt nguyên dương, nên mỗi lần giá trị tăng ít nhất \(1\). Nếu giá trị cực đại là \(F\), số lần tăng của cách chọn đường bất kỳ không vượt \(F\).

Cận theo \(F\) là cận phụ thuộc giá trị số, không chỉ kích thước đồ thị. Với sức chứa rất lớn, nó có thể không phù hợp.

Với sức chứa không nguyên tổng quát và cách chọn đường tùy ý, tính kết thúc cần được phân tích khác; không lấy lập luận “tăng ít nhất một” sang số thực.

### 9.2. BFS tìm đường ít cung nhất trong mạng dư

Edmonds–Karp luôn dùng BFS để tìm đường tăng có số cung ít nhất.

BFS không tối đa hóa nút thắt của một đường và không quan tâm trọng số chi phí. Nó tối thiểu hóa số cung dư trên đường tăng hiện tại.

Cách chọn này cho cận:

\[
O(VE^2)
\]

thời gian trong mô hình chuẩn, không phụ thuộc tuyến tính vào giá trị \(F\). Với đa đồ thị, có thể hiểu \(E\) theo số cạnh được lưu và xem mỗi cặp dư là một hằng số bản ghi.

Mỗi lần BFS và cập nhật đường tốn \(O(V+E)\) theo cách viết trực tiếp. Phân tích số lần tăng dựa trên việc khoảng cách BFS từ nguồn không giảm và một cung chỉ trở thành nút thắt giới hạn số lần.

### 9.3. Ý nghĩa của cận số học

Sức chứa lớn không làm BFS quét một cạnh nhiều lần hơn trong chính một lượt. Thuật toán tăng cả nút thắt \(\Delta\), không chỉ một đơn vị.

Nhưng số học vẫn phải đủ rộng cho:

- Sức chứa dư.
- Nút thắt.
- Tổng luồng.
- Tổng sức chứa lát cắt.
- Tổng cân bằng ở từng đỉnh khi kiểm tra.

Vì vậy, cận không phụ thuộc \(F\) về số lượt không đồng nghĩa có thể dùng kiểu số nhỏ tùy ý.

### 9.4. Khi mạng lớn

Edmonds–Karp thuận tiện để học cơ chế dư và xây một bộ giải tham chiếu trên mạng vừa hoặc nhỏ.

Với giới hạn lớn, có thể cần Dinic hoặc thuật toán khác phù hợp hơn. Các thuật toán đó vẫn dùng cùng ý nghĩa:

- Cung dư ghép đôi.
- Cập nhật hai chiều.
- Đường hoặc cấu trúc tăng luồng.
- Lát cắt từ mạng dư cuối.

Nắm đúng nền tảng dư giúp thay thuật toán tìm và gửi luồng mà không thay sai mô hình.

## 10. Cài đặt cung dư ghép đôi bằng mã

### 10.1. Mảng cung phẳng

Lưu mọi cung dư trong một vector:

~~~cpp
struct Arc {
    int to;
    long long remaining;
};

vector<Arc> arcs;
vector<vector<int>> adj;
~~~

`adj[u]` chứa **mã cung** đi ra từ \(u\), không chứa trực tiếp đỉnh kề.

Mỗi lần thêm cạnh gốc \(u\to v\) sức chứa \(c\), nối hai bản ghi liên tiếp:

~~~text
id:     u -> v, dư ban đầu c
id + 1: v -> u, dư ban đầu 0
~~~

Nếu trước mỗi lần thêm vector có số phần tử chẵn, mã đầu là chẵn và cung ghép của mọi mã `id` là:

~~~cpp
id ^ 1
~~~

Không xóa hoặc sắp xếp lại vector arcs sau khi đã cấp mã, vì điều đó làm hỏng liên kết bằng chỉ số.

### 10.2. Cập nhật không phân biệt xuôi hay ngược bằng nhánh riêng

Khi đường tăng đi qua cung `id`:

~~~cpp
arcs[id].remaining -= delta;
arcs[id ^ 1].remaining += delta;
~~~

Nếu id là cung xuôi gốc, đây là tăng luồng gốc.

Nếu id là cung hủy, đây là giảm luồng gốc và mở lại dư xuôi. Cùng hai phép cập nhật đã biểu diễn đúng cả hai loại.

Đừng chỉ cập nhật các id chẵn: đường tăng có thể cần id lẻ.

### 10.3. Lưu mã cung trước của từng đỉnh

BFS giữ:

~~~cpp
parentArc[v] = id;
~~~

nghĩa là đã tới \(v\) qua cung id.

Khi truy ngược từ \(v\), đỉnh trước là:

~~~cpp
arcs[id ^ 1].to
~~~

vì cung ghép có đỉnh cuối là đầu nguồn của cung đang xét.

Lưu mỗi đỉnh cha mà không lưu mã cung chưa đủ nếu có nhiều cung song song với sức chứa dư khác nhau. Cần cập nhật đúng bản ghi đã dùng trên đường.

### 10.4. Khôi phục luồng cạnh gốc

Với cạnh gốc \(e\) có mã cung xuôi \(a_e\):

\[
f_e=c_e-\operatorname{remaining}[a_e].
\]

Theo bất biến cặp dư, cũng bằng sức chứa dư ở cung hủy `a_e ^ 1`.

Hai đẳng thức áp dụng cho cặp riêng của cạnh gốc đó. Không cộng mọi cung cùng hướng rồi dùng kết quả như luồng của một mã cạnh.

## 11. Chương trình C++17: luồng, cạnh gốc và lát cắt

### 11.1. Đầu vào

~~~text
n m s t
u1 v1 capacity1
...
um vm capacitym
~~~

Ràng buộc minh họa:

- \(2\le n\le100\).
- \(0\le m\le500\).
- \(s,t\) khác nhau, chỉ số hợp lệ.
- \(0\le c_e\le10^{12}\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đồ thị có hướng.
- Có thể có cạnh song song, hai cạnh gốc ngược chiều và khuyên.
- Đầu vào hợp lệ.

Chương trình in:

- Giá trị luồng cực đại.
- Luồng của từng cạnh gốc theo thứ tự đọc.
- Các đỉnh phía nguồn của một lát cắt nhỏ nhất.
- Sức chứa và mã cạnh gốc đi ra lát cắt đó.

Đây là định dạng học tập giúp quan sát các bất biến. Khi nộp bài, chỉ in phần mà đề yêu cầu.

### 11.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <queue>
#include <vector>
using namespace std;

class EdmondsKarp {
private:
    struct Arc {
        int to;
        long long remaining;
    };

    vector<Arc> arcs;
    vector<vector<int>> adj;

    bool bfs(int source, int sink, vector<int>& parentArc) const {
        fill(parentArc.begin(), parentArc.end(), -1);
        queue<int> q;

        // Đánh dấu nguồn đã thăm; không là một mã cung thật.
        parentArc[source] = -2;
        q.push(source);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int id : adj[u]) {
                const Arc& e = arcs[id];

                if (e.remaining <= 0 || parentArc[e.to] != -1) {
                    continue;
                }

                parentArc[e.to] = id;

                if (e.to == sink) {
                    return true;
                }

                q.push(e.to);
            }
        }

        return false;
    }

public:
    explicit EdmondsKarp(int n) : adj(n) {}

    // Trả mã cung xuôi để truy lại luồng cạnh gốc.
    int add_edge(int u, int v, long long capacity) {
        int id = static_cast<int>(arcs.size());

        arcs.push_back({v, capacity});
        arcs.push_back({u, 0});

        adj[u].push_back(id);
        adj[v].push_back(id ^ 1);
        return id;
    }

    long long max_flow(int source, int sink) {
        vector<int> parentArc(adj.size(), -1);
        long long total = 0;

        while (bfs(source, sink, parentArc)) {
            long long delta = numeric_limits<long long>::max();

            for (int v = sink; v != source; ) {
                int id = parentArc[v];
                delta = min(delta, arcs[id].remaining);
                v = arcs[id ^ 1].to;
            }

            for (int v = sink; v != source; ) {
                int id = parentArc[v];
                arcs[id].remaining -= delta;
                arcs[id ^ 1].remaining += delta;
                v = arcs[id ^ 1].to;
            }

            total += delta;
        }

        return total;
    }

    long long remaining_capacity(int forward_id) const {
        return arcs[forward_id].remaining;
    }

    vector<char> source_side(int source) const {
        vector<char> reachable(adj.size(), false);
        queue<int> q;

        reachable[source] = true;
        q.push(source);

        while (!q.empty()) {
            int u = q.front();
            q.pop();

            for (int id : adj[u]) {
                const Arc& e = arcs[id];

                if (e.remaining > 0 && !reachable[e.to]) {
                    reachable[e.to] = true;
                    q.push(e.to);
                }
            }
        }

        return reachable;
    }
};

struct OriginalEdge {
    int from;
    int to;
    long long capacity;
    int forward_id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, source, sink;
    cin >> n >> m >> source >> sink;

    EdmondsKarp network(n);
    vector<OriginalEdge> original;
    original.reserve(m);

    for (int i = 0; i < m; ++i) {
        int u, v;
        long long capacity;
        cin >> u >> v >> capacity;

        int id = network.add_edge(u, v, capacity);
        original.push_back({u, v, capacity, id});
    }

    long long value = network.max_flow(source, sink);
    vector<char> inSource = network.source_side(source);

    long long cutCapacity = 0;
    vector<int> cutEdges;
    vector<int> sourceVertices;

    for (int v = 0; v < n; ++v) {
        if (inSource[v]) {
            sourceVertices.push_back(v);
        }
    }

    for (int id = 0; id < m; ++id) {
        const OriginalEdge& e = original[id];

        if (inSource[e.from] && !inSource[e.to]) {
            cutCapacity += e.capacity;
            cutEdges.push_back(id);
        }
    }

    cout << "MAX_FLOW " << value << '\n';

    cout << "EDGE_FLOWS";
    for (const OriginalEdge& e : original) {
        long long flow =
            e.capacity - network.remaining_capacity(e.forward_id);
        cout << ' ' << flow;
    }
    cout << '\n';

    cout << "SOURCE_SIDE " << sourceVertices.size() << '\n';
    for (size_t i = 0; i < sourceVertices.size(); ++i) {
        if (i != 0) {
            cout << ' ';
        }
        cout << sourceVertices[i];
    }
    cout << '\n';

    cout << "CUT_CAPACITY " << cutCapacity << '\n';
    cout << "CUT_EDGES " << cutEdges.size() << '\n';
    for (size_t i = 0; i < cutEdges.size(); ++i) {
        if (i != 0) {
            cout << ' ';
        }
        cout << cutEdges[i];
    }
    cout << '\n';

    return 0;
}
~~~

### 11.3. Nguồn và đích phải khác nhau

Với `source == sink`, định nghĩa bài nguồn-đích cần được làm rõ. Vòng truy đường và nút thắt trong chương trình không được thiết kế cho đường rỗng từ nguồn tới chính nó.

Đầu vào mẫu bảo đảm hai đỉnh khác nhau. Không dùng một số rất lớn làm đáp án cho trường hợp này chỉ vì delta khởi tạo bằng giá trị lớn nhất của kiểu số.

### 11.4. Hàm max_flow trả lượng tăng trong lần gọi

Cấu trúc được tạo với luồng \(0\), `main` gọi max_flow đúng một lần, nên total là giá trị luồng cuối.

Nếu gọi lại cùng nguồn-đích sau khi đã cực đại mà không đổi mạng, hàm trả \(0\), vì không tăng thêm được gì. Nó không tự cộng lại lượng đã gửi từ lần gọi trước.

Nếu cần API trả tổng tích lũy qua nhiều lần gọi, phải lưu giá trị đó riêng và nêu rõ hợp đồng, đặc biệt khi còn thay nguồn hoặc đích.

### 11.5. Không đẩy số lớn giả qua cạnh nguồn

Delta bắt đầu ở giá trị lớn nhất `long long`, nhưng trước khi sử dụng, nó được lấy min với mọi cung của một đường không rỗng.

Do nguồn khác đích, đường tìm được có ít nhất một cung. Delta cuối không vượt sức chứa dư của cạnh thật.

Chương trình không thêm một cạnh vô cùng từ nguồn giả. Nếu một mô hình khác cần cạnh có năng lực “đủ lớn”, hãy chứng minh một cận đủ lớn theo bài, không chọn tùy ý rồi để tổng tràn.

### 11.6. Số học an toàn theo giới hạn minh họa

Giá trị luồng không vượt tổng sức chứa các cạnh đi ra nguồn, nên có cận thô:

\[
F\le m\cdot10^{12}\le5\cdot10^{14}.
\]

Sức chứa một lát cắt cũng không vượt tổng mọi sức chứa cạnh, cùng cận trên.

Với từng cặp dư, hai giá trị không âm có tổng bằng sức chứa cạnh gốc, nên không vượt \(10^{12}\).

Các phép cộng luồng và sức chứa cắt nằm trong miền `long long` 64 bit. Không chỉ dùng `long long` cho cạnh rồi để biến total hoặc cutCapacity là `int`.

### 11.7. Đầu vào cần cung ngược dư để đạt tối ưu

~~~text
6 7 0 5
0 1 1
0 2 1
1 3 1
1 4 1
2 3 1
3 5 1
4 5 1
~~~

Với thứ tự danh sách kề do đầu vào trên tạo ra, BFS đầu tìm \(0\to1\to3\to5\). BFS sau dùng cung dư \(3\to1\) để đổi luồng.

Đầu ra:

~~~text
MAX_FLOW 2
EDGE_FLOWS 1 1 0 1 1 1 1
SOURCE_SIDE 1
0
CUT_CAPACITY 2
CUT_EDGES 2
0 1
~~~

Cạnh gốc mã \(2\), tức \(1\to3\), cuối cùng không mang luồng dù đã được dùng trong lần tăng đầu.

Lát cắt \(S=\{0\}\) có hai cạnh sức chứa \(1\), đạt cận \(2\). Luồng giá trị \(2\) và lát cắt sức chứa \(2\) xác nhận tối ưu.

### 11.8. Mạng không có đường từ nguồn tới đích

Khi BFS đầu tiên đã thất bại:

- max_flow trả \(0\).
- Luồng mọi cạnh gốc vẫn bằng \(0\).
- source_side tìm phần đi tới được từ nguồn qua cạnh có dư ban đầu dương.
- Mọi cạnh gốc đi ra tập đó có sức chứa \(0\), nên cắt thu được có sức chứa \(0\).

Không cần đồ thị phải liên thông theo nghĩa bỏ hướng. Một mạng có cạnh nhưng không có đường có hướng từ \(s\) tới \(t\) vẫn có luồng cực đại bằng \(0\).

## 12. Chi phí của cách biểu diễn và thuật toán

### 12.1. Số bản ghi

Với \(m\) cạnh gốc:

- Có \(2m\) bản ghi cung dư.
- Mỗi bản ghi xuất hiện trong danh sách kề của đỉnh đầu nó.
- Danh sách cạnh gốc có \(m\) phần tử để đọc lại sức chứa, mã cung xuôi và phân hoạch cắt.
- Mảng BFS và hàng đợi cần \(O(n)\).

Tổng bộ nhớ:

\[
O(n+m).
\]

Cạnh song song và cạnh gốc hai chiều không làm công thức đổi bậc; chúng vẫn tạo số cặp tương ứng từng dòng đầu vào.

### 12.2. Không lưu cả đường cho mọi đỉnh BFS

Mảng parentArc chỉ giữ một mã cung trên mỗi đỉnh. Tìm thấy đích thì truy ngược hai lượt:

- Lượt lấy nút thắt.
- Lượt cập nhật cặp dư.

Đường BFS đơn có tối đa \(n-1\) cung, nên hai lượt này là \(O(n)\).

Nếu mỗi phần tử hàng đợi giữ một vector toàn bộ đường đã đi và sao chép mỗi khi mở rộng, thời gian và bộ nhớ có thể tăng không cần thiết.

### 12.3. Cận tổng

Với sức chứa nguyên, có thể dùng cận số lần tăng không quá \(F\), nhưng nó có thể rất lớn theo giá trị số.

Với lựa chọn BFS, cận chuẩn Edmonds–Karp là \(O(nm^2)\) cho phần chính trên mạng liên quan; nếu muốn tính đầy đủ khởi tạo và các đỉnh cô lập trong biểu thức với trường hợp biên, có thể viết:

\[
O\bigl((nm+1)(n+m)\bigr)
\]

như một cận tổng dư an toàn theo số lần BFS và chi phí \(O(n+m)\) mỗi lượt, ngoài đầu ra. Cách viết \(O(VE^2)\) quen thuộc nhấn mạnh cận thuật toán trên đồ thị không giữ những đỉnh cô lập không cần thiết.

Không coi giới hạn minh họa là một cam kết thời gian bao nhiêu giây trên mọi máy. Khi chọn lời giải cho đề thật, so kích thước mạng và cận với yêu cầu chấm.

Nếu mạng rất lớn, việc đổi sang Dinic không làm thay đổi cách ghép cung hoặc tính lát cắt; phần cần đổi là cơ chế tìm và gửi luồng hiệu quả hơn.

## 13. Diễn giải kết quả theo bài toán gốc

### 13.1. Sức chứa có thể biểu diễn nhiều loại giới hạn

Một cạnh sức chứa \(c\) có thể có nghĩa:

- Tối đa \(c\) đơn vị hàng qua một tuyến.
- Tối đa \(c\) người được phân qua một lựa chọn.
- Một nguồn tài nguyên chỉ dùng được \(c\) lần.

Nhưng số lượng thật sự cần tối ưu phải tương ứng với giá trị luồng từ nguồn tới đích. Không chỉ vẽ một đồ thị có sức chứa rồi mặc nhiên coi mọi đại lượng của đề đã được mô hình hóa.

Nếu một đỉnh cũng có giới hạn xử lý, chỉ đặt sức chứa lên các cạnh kề chưa chắc thể hiện đúng tổng qua đỉnh. Một mô hình thường dùng là tách đỉnh thành đầu vào và đầu ra, nối chúng bằng cạnh có sức chứa giới hạn của đỉnh, rồi nối các cạnh gốc phù hợp.

Bất kỳ phép biến đổi nào cũng cần chứng minh hai chiều: cấu hình hợp lệ của đề tạo luồng hợp lệ, và luồng thu được giải mã thành cấu hình hợp lệ.

### 13.2. Sức chứa nguyên cho nghiệm nguyên

Nếu mọi sức chứa nguyên:

- Luồng ban đầu bằng \(0\) là nguyên.
- Nút thắt là min của các sức chứa dư nguyên.
- Mọi lần cập nhật giữ luồng nguyên.

Khi thuật toán tìm được cực đại, ta có một nghiệm cực đại nguyên. Không cần cố chia lẻ một đơn vị người, công việc hay lựa chọn nếu mô hình dùng sức chứa nguyên.

Tính nguyên giúp nhiều bài phân công hoặc ghép cặp giải mã được từ luồng. Nó không tự chứng minh rằng mô hình đã thỏa mọi điều kiện riêng của đề.

### 13.3. Mô hình ghép cặp hai phía

Với hai tập đỉnh \(L,R\), mỗi đỉnh chỉ được ghép tối đa một lần:

- Nguồn \(s\) nối tới mỗi đỉnh trái bằng sức chứa \(1\).
- Mỗi cặp được phép nối từ trái sang phải bằng sức chứa \(1\).
- Mỗi đỉnh phải nối tới đích \(t\) bằng sức chứa \(1\).

Một đơn vị luồng tương ứng một cặp được chọn. Sức chứa ở hai đầu ngăn ghép lặp một đỉnh.

Cung dư ngược của một cặp đã chọn cho phép bỏ cặp đó khi đổi sang một cách ghép có nhiều cặp hơn. Ví dụ ở mục 6 chính là một cấu trúc như vậy.

Khi giải mã, chỉ lấy các **cạnh gốc trái-phải** mang luồng \(1\), không lấy mọi cung dư dương. Cung dư dương có thể là năng lực chưa dùng hoặc khả năng hủy luồng, không phải một cặp đang được chọn.

### 13.4. Lát cắt tối thiểu theo tổng sức chứa, không luôn theo số cạnh

Nếu mọi cạnh gốc có sức chứa \(1\), sức chứa lát cắt bằng số cạnh đi từ phía nguồn sang phía đích.

Nếu sức chứa khác nhau, cắt một cạnh sức chứa \(100\) có giá trị khác cắt ba cạnh sức chứa \(1\). Lát cắt nhỏ nhất tối thiểu hóa tổng sức chứa, không phải luôn số lượng cạnh.

Muốn dùng nó cho “chi phí loại cạnh để chặn đường”, sức chứa phải phản ánh đúng chi phí loại của cạnh trong mô hình. Nếu đề hỏi số cạnh, thường dùng sức chứa đơn vị ở các cạnh cần đếm, chứ không giữ một trọng số khác rồi xem như cùng mục tiêu.

### 13.5. Cạnh rất lớn để cấm lựa chọn cắt

Một số mô hình thêm cạnh năng lực lớn để biểu diễn một ràng buộc không muốn cắt.

Cần tìm một cận \(B\) cho một phương án cắt hợp lệ hữu hạn, rồi chọn năng lực lớn hơn \(B\) nếu muốn bảo đảm một lát cắt tối ưu không chọn cạnh đó.

Không nhất thiết cần giá trị cực đại của kiểu số. Một giá trị lớn tùy ý có thể:

- Quá nhỏ, cho phép cắt sai ràng buộc.
- Quá lớn, làm tổng hoặc phép cộng tràn.
- Trùng một giá trị thật cần phân biệt.

Chọn “vô cùng” là một phần của chứng minh số học và mô hình.

### 13.6. Luồng cực đại chưa tối thiểu hóa chi phí

Hai luồng có cùng giá trị cực đại có thể đi theo các tuyến có chi phí rất khác nhau.

Edmonds–Karp chọn đường theo số cung dư, không theo tổng chi phí vận chuyển. Không đưa chi phí vào trường capacity để thay cho giới hạn rồi xem thuật toán đã giải luồng chi phí nhỏ nhất.

Bài min-cost flow có dữ liệu chi phí và cách xử lý dư tương ứng riêng. Phần nền tảng về khả năng hủy luồng vẫn quan trọng, nhưng hàm mục tiêu khác.

## 14. Những lỗi thường gặp

### 14.1. Không thêm cung dư ngược

Thuật toán có thể đạt một luồng hợp lệ nhưng chưa cực đại, rồi dừng vì không còn đường xuôi trống.

Ví dụ ở mục 6 là ca phản chứng. Mỗi cạnh gốc cần quyền hủy bằng cung ghép có sức chứa ban đầu \(0\).

### 14.2. Có cung ngược nhưng không tăng dư của nó

Nếu chỉ giảm dư xuôi sau khi gửi, quyền hoàn lại luồng chưa xuất hiện trong dữ liệu. Kết quả thực tế vẫn gần như không có mạng dư đầy đủ.

Cập nhật hai cung ghép trong cùng một thao tác.

### 14.3. Tăng dư của mọi cung có hai đầu ngược nhau

Trong đa đồ thị, có thể có nhiều cung cùng hai đầu. Chỉ đúng một cung là ghép cặp với cung đang dùng.

Dùng mã `id ^ 1` hoặc trường reverse rõ ràng. Không tìm theo hai đỉnh rồi tăng một cung tùy ý.

### 14.4. Khởi tạo cung hủy bằng sức chứa cạnh gốc

Nếu cạnh đầu vào chỉ cho \(u\to v\), cung hủy ban đầu phải bằng \(0\), vì chưa có luồng nào để hủy.

Cho cả hai hướng cùng sức chứa \(c\) là một mô hình khác. Nó có thể thích hợp cho một cách biểu diễn cạnh vô hướng được thiết kế riêng, nhưng không là cách thêm một cạnh có hướng độc lập trong chương trình này.

### 14.5. Coi cạnh gốc ngược chiều là cùng một cặp

Hai cạnh gốc \(u\to v\) và \(v\to u\) đều có giới hạn riêng. Mỗi cạnh tạo cặp riêng.

Dùng chung một cặp rồi đọc luồng bằng capacity trừ remaining có thể cho luồng âm hoặc vượt sức chứa theo mã gốc, vì biểu diễn đã không còn giữ từng biến như trước.

### 14.6. Lưu cha BFS mà không lưu cung

Với nhiều cung \(u\to v\), một bản ghi có thể hết dư, bản khác còn. Nếu chỉ biết đã tới \(v\) từ \(u\), bước cập nhật có thể sửa nhầm bản ghi.

Lưu chính mã cung đã phát hiện đỉnh.

### 14.7. Tìm đường trên sức chứa ban đầu

Sau các lần tăng, khả năng đi được quyết định bởi remaining, không phải capacity gốc.

Một cạnh capacity dương có thể đã đầy. Một cung hủy có capacity khởi đầu \(0\) có thể đang có dư dương.

Duyệt đồ thị ban đầu thay vì mạng dư sẽ vừa đi qua chỗ đã hết năng lực vừa bỏ qua quyền hoàn luồng.

### 14.8. Chỉ tìm đường dư xuôi khi lấy lát cắt

Sau cực đại, source_side phải duyệt mọi cung dư dương, kể cả cung hủy.

Nếu bỏ cung hủy, tập thu được có thể không thỏa các điều kiện bão hòa và luồng ngược bằng \(0\) của chứng minh. Sức chứa cắt có thể không bằng giá trị luồng.

### 14.9. Cộng sức chứa dư để tính cắt

Lát cắt của mạng gốc có sức chứa là tổng **capacity gốc** của các cạnh từ \(S\) ra ngoài.

Trong lát cắt lấy từ mạng dư cuối, những cạnh đó thường có remaining bằng \(0\). Cộng remaining sẽ cho \(0\), không phải giá trị cắt thật, trừ trường hợp luồng tối ưu cũng bằng \(0\).

Không cộng các cung hủy nhân tạo vào sức chứa lát cắt của đầu vào.

### 14.10. Coi mọi cạnh đầy là cạnh của một lát cắt

Một cạnh đầy có thể nằm hoàn toàn bên trong phía nguồn hoặc phía đích. Nó không nhất thiết thuộc ranh giới lát cắt.

Muốn xuất cạnh cắt, kiểm tra:

~~~text
from thuộc S và to không thuộc S
~~~

trên từng cạnh gốc. Bão hòa là tính chất của cạnh qua cắt cuối, không phải một cách tự xác định toàn bộ cắt chỉ bằng từng cạnh riêng.

### 14.11. Không đặt lại parentArc giữa các BFS

Tìm kiếm sau phải dựa vào khả năng đi trong mạng dư mới. Dấu thăm cũ có thể chặn những đỉnh nay cần được tới bằng một đường khác.

Đặt lại mảng trước mỗi lượt, rồi đánh dấu nguồn đã thăm. Nếu nguồn không được đánh dấu, một cung dư quay về nguồn có thể tạo quan hệ cha không phù hợp với cách truy đường.

### 14.12. Tăng một đơn vị dù nút thắt rất lớn

Với cạnh sức chứa \(10^{12}\), một lần tăng có thể gửi cả lượng đó nếu nó là nút thắt.

Tăng thủ công đúng \(1\) mỗi lượt có thể tạo số vòng lặp khổng lồ không cần thiết. Tính min remaining trên đường và cập nhật bằng \(\Delta\).

Tuy vậy, chỉ dùng nút thắt không tự bảo đảm cách chọn đường bất kỳ có cận tốt; đó là lý do Edmonds–Karp dùng BFS.

### 14.13. Dùng int cho tổng luồng

Một cạnh có thể vừa kiểu 32 bit nhưng tổng nhiều tuyến vượt kiểu đó.

Ngược lại, nếu capacity riêng đã lên \(10^{12}\), cả sức chứa, dư và nút thắt đều phải đủ rộng.

Kiểm tra toàn bộ luồng dữ liệu số: đọc, lưu cung, delta, total, luồng từng cạnh, cân bằng đỉnh và tổng cắt.

### 14.14. Thêm cạnh làm đổi chỗ các mã đã dùng

Cấu trúc phẳng có thể cấp phát lại vector mà mã số vẫn ổn định. Nhưng con trỏ hoặc tham chiếu tới phần tử cũ có thể không còn hợp lệ sau push.

Lưu mã số, không giữ một tham chiếu vào arcs qua một lần thêm có thể cấp phát lại.

Không erase hoặc sort arcs sau khi dựa vào cặp liền nhau. Sắp danh sách mã kề nếu có lý do riêng không phá cặp, nhưng sắp các bản ghi trong mảng arcs thì có.

## 15. Bộ kiểm thử có chủ đích

### 15.1. Một cạnh trực tiếp

~~~text
2 1 0 1
0 1 7
~~~

Giá trị cực đại \(7\), cạnh gốc mang \(7\). Phía nguồn cuối chỉ có \(0\), sức chứa cắt \(7\).

Ca này kiểm tra một đường, nút thắt bằng sức chứa và việc không cần gửi từng đơn vị.

### 15.2. Nguồn và đích không nối được theo chiều

~~~text
3 2 0 2
1 0 5
1 2 5
~~~

Đồ thị bỏ hướng liên thông, nhưng nguồn \(0\) không có đường có hướng tới \(2\). Giá trị cực đại bằng \(0\).

Không tự thêm cạnh gốc ngược chiều chỉ vì hai đầu xuất hiện trong cùng một cạnh đầu vào.

### 15.3. Nhiều đường có nút thắt khác nhau

~~~text
4 4 0 3
0 1 10
1 3 2
0 2 3
2 3 8
~~~

Tuyến qua \(1\) gửi tối đa \(2\), tuyến qua \(2\) gửi tối đa \(3\), tổng \(5\).

Một lát cắt nhỏ nhất có \(S=\{0,1\}\): cạnh \(1\to3\) sức chứa \(2\), cạnh \(0\to2\) sức chứa \(3\).

Lát cắt nhỏ nhất không nhất thiết chỉ là các cạnh đi ra trực tiếp từ nguồn.

### 15.4. Cạnh song song

~~~text
2 2 0 1
0 1 2
0 1 4
~~~

Cực đại \(6\), hai cạnh gốc mang \(2\) và \(4\). Cắt tính cả hai cạnh.

Nếu kết quả chỉ là \(2\) hoặc \(4\), có thể sức chứa cạnh song song đã bị ghi đè.

### 15.5. Hai cạnh gốc ngược chiều

~~~text
2 2 0 1
0 1 5
1 0 9
~~~

Cực đại vẫn là \(5\). Cạnh sức chứa \(9\) đi vào nguồn không tạo thêm năng lực gửi từ nguồn tới đích.

Cách chạy mẫu cho luồng gốc \(5\) trên cạnh đầu và \(0\) trên cạnh thứ hai. Mỗi cạnh giữ cặp dư riêng, không có giá trị âm giả khi đọc lại flow.

### 15.6. Khuyên và cạnh sức chứa \(0\)

~~~text
3 4 0 2
0 0 100
0 1 0
0 1 3
1 2 2
~~~

Cực đại \(2\). Khuyên không đóng góp, cạnh sức chứa \(0\) không cho đi, tuyến hữu ích có nút thắt \(2\).

Ca này kiểm tra thêm cặp dư cho hai đầu bằng nhau và phép xét remaining dương.

### 15.7. Phải dùng quyền hoàn luồng

Dùng mạng sáu đỉnh ở mục 6 và mục 11. Cực đại phải là \(2\), không phải \(1\).

Cạnh \(a\to c\) đã dùng trong lần đầu có thể trở về luồng \(0\). Nếu chương trình coi luồng trên mỗi cạnh chỉ tăng mãi, ca này sẽ sai.

### 15.8. Sức chứa lớn

~~~text
4 4 0 3
0 1 1000000000000
1 3 1000000000000
0 2 1000000000000
2 3 1000000000000
~~~

Cực đại:

\[
2\,000\,000\,000\,000.
\]

Ca này kiểm tra kiểu 64 bit của mọi phép tính và việc gửi theo nút thắt.

Không cần một số đường tăng bằng con số đó: mỗi tuyến có thể nhận một lượng lớn trong một lần.

### 15.9. Không có cạnh

Với \(n\ge2,m=0,s\ne t\):

- Cực đại \(0\).
- Không có flow theo cạnh để in.
- Phía nguồn là \(\{s\}\).
- Cắt sức chứa \(0\), không có mã cạnh.

Dòng danh sách rỗng phải được in đúng định dạng nếu chương trình chọn giao diện có các dòng đó.

### 15.10. Đồ thị có chu trình

Thêm các cạnh tạo chu trình, kể cả một số cạnh quay về nguồn hoặc đi ra từ đích.

BFS không được lặp vô hạn vì mỗi đỉnh chỉ được phát hiện một lần trong một lượt. Luồng đọc lại phải giữ bảo toàn ở các đỉnh trung gian.

Việc có chu trình trong đồ thị không đồng nghĩa luồng cực đại không hữu hạn. Sức chứa hữu hạn vẫn chặn lượng phát ròng.

### 15.11. Nhiều lát cắt cùng tối ưu

Chuỗi:

~~~text
0 -> 1 -> 2
~~~

hai cạnh cùng sức chứa \(5\), nguồn \(0\), đích \(2\).

Cắt \(S=\{0\}\) và cắt \(S=\{0,1\}\) đều có sức chứa \(5\). Không yêu cầu mọi bộ giải in cùng phân hoạch.

Bộ kiểm tra phải xác nhận nguồn và đích khác phía, sức chứa cắt bằng giá trị cực đại, thay vì so cứng danh sách đỉnh.

### 15.12. Đổi thứ tự cạnh

Trộn các dòng cạnh và chạy lại:

- Giá trị cực đại phải giữ nguyên.
- Luồng trên từng cạnh có thể khác nếu có nhiều nghiệm.
- Một cách chọn lát cắt tối ưu khác có thể trả phân hoạch khác; chương trình này luôn dùng tập tới được trong mạng dư cuối.
- Chứng chỉ cuối vẫn phải hợp lệ và có cùng sức chứa tối ưu.

Khi so luồng theo mã, mã gắn với thứ tự dòng đã đổi. Theo dõi đúng phép đổi mã hoặc kiểm tra từng nghiệm độc lập.

## 16. Kiểm tra một luồng và một lát cắt

### 16.1. Giới hạn từng cạnh gốc

Với mỗi mã cạnh:

\[
0\le f_e\le c_e.
\]

Đọc flow từ đúng cung xuôi của mã đó. Cạnh gốc hai chiều hoặc song song vẫn kiểm tra riêng từng biến.

Nếu có một flow âm, đừng tự lấy trị tuyệt đối để làm hợp lệ. Hãy kiểm tra cặp reverse, dữ liệu capacity và cách truy lại luồng.

### 16.2. Bảo toàn ở đỉnh trung gian

Khởi tạo:

\[
balance[v]=0.
\]

Với mỗi cạnh gốc \(u\to v\), cập nhật:

\[
balance[u]\mathrel{+}=f_e,\qquad
balance[v]\mathrel{-}=f_e.
\]

Theo quy ước này:

- \(balance[s]=F\).
- \(balance[t]=-F\).
- Mọi đỉnh khác bằng \(0\).

Khuyên cộng và trừ tại cùng một đỉnh, tự triệt tiêu.

Dùng kiểu đủ rộng cho balance. Một đỉnh có thể nhận nhiều cạnh, nên độ lớn tổng vào hoặc ra không bị chặn chỉ bởi sức chứa một cạnh.

### 16.3. Cặp dư phải khớp luồng

Với mỗi cạnh gốc:

\[
r^+_e=c_e-f_e,\qquad r^-_e=f_e.
\]

Tương đương:

\[
r^+_e\ge0,\qquad r^-_e\ge0,\qquad
r^+_e+r^-_e=c_e.
\]

Các điều kiện này giúp phát hiện cập nhật nhầm cung ghép hoặc quên tăng dư ngược.

Chỉ có bất biến cặp chưa đủ xác nhận bảo toàn toàn mạng: có thể sửa hai cung đúng cặp nhưng chỉ sửa một phần của đường. Vì vậy, kiểm tra cả balance.

### 16.4. Không còn đường dư từ nguồn tới đích

Sau khi thuật toán báo cực đại, chạy một phép duyệt độc lập theo dư dương.

Đích phải không tới được. Nếu còn tới được, luồng chưa cực đại dù mọi giới hạn và bảo toàn hiện tại đều đúng.

Một luồng hợp lệ chỉ chứng minh một cận dưới cho tối ưu: ít nhất đã gửi được F. Không còn đường dư là điều kiện bổ sung để chốt cực đại.

### 16.5. Kiểm tra chứng chỉ lát cắt

Với tập \(S\) được trả:

1. Nguồn thuộc \(S\).
2. Đích không thuộc \(S\).
3. Cộng sức chứa các cạnh gốc từ \(S\) ra ngoài.
4. Tổng bằng F.

Nếu đã có một luồng hợp lệ giá trị F và một lát cắt hợp lệ sức chứa F, đây là chứng chỉ tối ưu độc lập với cách thuật toán tìm chúng.

Không cần bộ kiểm tra chạy lại đúng mọi bước tăng của chương trình chính. Chứng chỉ cho phép kiểm tra kết quả bằng các điều kiện toán học cuối.

### 16.6. Kiểm tra tính bão hòa ở ranh giới

Với \(S\) là tập tới được trong mạng dư cuối:

- Cạnh gốc từ \(S\) ra ngoài có flow bằng capacity.
- Cạnh gốc từ ngoài vào \(S\) có flow bằng \(0\).

Hai điều kiện cũng dẫn tới tổng luồng bằng sức chứa cắt qua công thức luồng ròng.

Chỉ kiểm tra những cạnh đi ra bão hòa mà bỏ điều kiện luồng đi vào có thể không đủ để chứng minh đẳng thức.

## 17. Đối chiếu bằng liệt kê lát cắt trên mạng nhỏ

### 17.1. Có bao nhiêu phân hoạch cần xét?

Nguồn bắt buộc thuộc \(S\), đích bắt buộc ngoài \(S\). Mỗi trong \(n-2\) đỉnh còn lại có hai lựa chọn.

Số lát cắt nguồn-đích:

\[
2^{n-2}.
\]

Với \(n\) rất nhỏ, có thể liệt kê mọi lựa chọn và tính:

\[
\min_S
\sum_{\substack{e=(u,v)\\u\in S,\ v\notin S}}c_e.
\]

Theo định lý luồng-cắt, giá trị đó phải bằng luồng cực đại.

Chi phí trực tiếp:

\[
O(2^{n-2}(n+m))
\]

nếu dựng rõ mỗi tập rồi quét các cạnh. Chỉ dùng làm đối chiếu nhỏ, không áp cho giới hạn \(n=100\) của chương trình mẫu.

### 17.2. Viết bộ đối chiếu độc lập

Một bộ kiểm tra nhỏ nên:

- Giữ nguyên danh sách cạnh gốc.
- Không dùng mạng dư của lời giải chính để tính capacity của cắt.
- Tính từng cạnh đúng chiều.
- Giữ cạnh song song riêng.
- Cho khuyên tự bị bỏ vì hai đầu luôn cùng phía.
- Dùng tổng 64 bit theo cận capacity.

Nếu bộ đối chiếu cùng gộp nhầm cạnh gốc ngược chiều với cung hủy, hai chương trình có thể cùng sai. Liệt kê cắt trực tiếp từ đầu vào giúp tránh dùng lại phần biểu diễn đang cần kiểm tra.

### 17.3. So giá trị, rồi kiểm tra nghiệm

Các bước:

1. Lấy F từ lời giải chính.
2. Liệt kê cắt để có giá trị tối ưu độc lập.
3. So hai giá trị.
4. Kiểm tra luồng từng cạnh và balance.
5. Kiểm tra cắt được xuất có capacity bằng F.

Hai bộ giải có thể trả luồng khác nhau. Không so cứng từng flow nếu đề cho bất kỳ nghiệm nào.

Nếu giá trị đúng nhưng flow vi phạm bảo toàn, kết quả vẫn sai đối với một chương trình yêu cầu xuất nghiệm. Một con số tình cờ đúng không làm dữ liệu chứng minh trở nên hợp lệ.

### 17.4. Sinh mạng nhỏ có chủ đích

Nên có:

- Không có đường nguồn-đích.
- Nhiều đường có chung một cạnh nút thắt.
- Nhiều tuyến độc lập.
- Chu trình.
- Cạnh sức chứa \(0\).
- Cạnh song song.
- Cạnh gốc hai chiều.
- Khuyên.
- Nguồn hoặc đích có mã khác \(0,n-1\).
- Mạng cần đổi lựa chọn qua cung hủy.

Giữ sức chứa nhỏ cho một số bộ ngẫu nhiên giúp đọc ca sai bằng tay. Có thể có một nhóm riêng dùng sức chứa lớn để kiểm tra kiểu số.

Không chỉ sinh DAG một chiều theo mã tăng, vì nó có thể che các giả định sai về cạnh gốc ngược chiều và thứ tự đỉnh.

### 17.5. Các tính chất biến đổi

Với sức chứa không âm:

- Thêm một cạnh mới không thể làm giá trị cực đại giảm.
- Tăng sức chứa một cạnh không thể làm giá trị cực đại giảm.
- Giảm sức chứa một cạnh không thể làm giá trị cực đại tăng.
- Thêm cạnh sức chứa \(0\) không đổi tối ưu.
- Thêm khuyên không đổi tối ưu.
- Hoán vị nhãn đỉnh nhất quán, kể cả nguồn và đích, không đổi giá trị.

Nhân mọi sức chứa với một số nguyên dương \(k\) làm tối ưu nhân cùng \(k\): luồng khả thi và sức chứa cắt đều nhân theo đó.

Chỉ dùng phép biến đổi khi giá trị mới và tổng vẫn nằm trong miền hợp lệ. Một dữ liệu gây tràn ngoài miền đề không là bằng chứng lời giải sai trong miền đã chứng minh.

### 17.6. Giữ ca sai để tái hiện

Nếu luồng nhỏ hơn min-cut đối chiếu:

- Kiểm tra có đường dư bị bỏ sót không.
- Xem parentArc và các cung ghép trên đường cuối.
- Dùng ví dụ hoàn luồng để kiểm tra cập nhật ngược.

Nếu luồng lớn hơn min-cut:

- Có thể đã vượt capacity, phá bảo toàn hoặc cộng total sai.
- Kiểm tra từng cạnh gốc và cân bằng, không chỉ nhìn total.

Giữ đầu vào, output và một lát cắt chứng minh cận trên. Một cắt capacity nhỏ hơn F là chứng cứ trực tiếp có vấn đề trong luồng được báo.

## 18. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Chỉ gửi được một phần dù còn phương án | Có thiếu cung hủy hoặc không cập nhật dư ngược không? |
| Flow cạnh âm hoặc vượt capacity | Cặp cung có đúng mã và capacity gốc có còn nguyên không? |
| Cạnh song song bị mất năng lực | Có ghi đè cạnh thay vì giữ riêng hoặc gộp đúng không? |
| Cạnh gốc hai chiều cho flow lạ | Có lấy hai cạnh gốc làm reverse của nhau không? |
| Tổng đúng nhưng bảo toàn sai | Có cập nhật thiếu một cung trên đường hoặc đọc sai flow gốc không? |
| Cắt capacity bằng \(0\) dù F dương | Có cộng remaining thay capacity gốc không? |
| Đích vẫn tới được sau khi báo xong | BFS có dùng mọi cung dư dương và làm mới dấu thăm không? |
| Số lần tăng rất lớn với capacity lớn | Có chỉ gửi \(1\) thay vì cả nút thắt không? |
| Sai khi không có đường | Có dùng delta khởi tạo dù BFS thất bại không? |
| Lặp sai khi nguồn bằng đích | Tiền điều kiện có yêu cầu \(s\ne t\) không? |
| Runtime Error với khuyên | Liên kết reverse có xử lý đúng hai cung trong cùng danh sách không? |
| Sai khi tổng vượt 32 bit | Capacity, remaining, delta, total và tổng cắt có đủ rộng không? |
| Time Limit Exceeded trên mạng lớn | Edmonds–Karp có phù hợp cận \(V,E\), hay cần thuật toán khác không? |
| Khác phân phối flow với đáp án mẫu | Đề cho phép luồng cực đại bất kỳ hay có mục tiêu phụ không? |

Kiểm tra theo tầng:

1. Mô hình mạng gốc.
2. Ghép cung và sức chứa ban đầu.
3. Tìm đường dư.
4. Nút thắt và cập nhật hai chiều.
5. Luồng từng cạnh và bảo toàn.
6. Lát cắt cùng giá trị.

Một lát cắt hợp lệ cho cận trên, một luồng hợp lệ cho cận dưới. Dùng cả hai giúp xác định lỗi nằm ở con số, ở nghiệm hay ở cách xuất chứng chỉ.

## 19. Bài tập tự luyện

### Bài 1 — Một cặp dư

Cạnh gốc \(u\to v\) sức chứa \(9\), hiện mang luồng \(4\).

1. Dư xuôi và ngược bằng bao nhiêu?
2. Đi dư xuôi thêm \(3\) thì các giá trị thay đổi thế nào?
3. Từ trạng thái ban đầu, đi dư ngược \(2\) thì sao?
4. Flow gốc có trở thành âm không?

### Bài 2 — Nút thắt

Một đường dư có sức chứa lần lượt:

~~~text
8, 3, 5, 6
~~~

1. Lượng tăng lớn nhất?
2. Dư của bốn cung sau tăng?
3. Các cung ghép thay đổi bao nhiêu?
4. Giá trị luồng toàn mạng tăng bao nhiêu?

### Bài 3 — Quyền hoàn luồng

Dùng mạng ở mục 6, mọi sức chứa \(1\). Đầu tiên gửi theo \(s\to a\to c\to t\).

1. Vì sao không còn đường chỉ dùng cạnh gốc còn trống?
2. Cung hủy nào cần dùng?
3. Viết đường dư tăng thêm một đơn vị.
4. Flow cuối trên cạnh \(a\to c\) là bao nhiêu?

### Bài 4 — Sức chứa cắt có hướng

Nguồn ở \(S=\{s,a\}\), phía còn lại \(T=\{b,t\}\). Các cạnh:

~~~text
s -> a, capacity 9
s -> b, capacity 4
a -> t, capacity 3
b -> a, capacity 100
b -> t, capacity 7
~~~

1. Sức chứa cắt?
2. Vì sao không cộng cạnh \(b\to a\)?
3. Cạnh \(s\to a\) có được tính không?
4. Mọi luồng có bị chặn bởi giá trị cắt này không?

### Bài 5 — Chứng chỉ tối ưu

Một luồng hợp lệ giá trị \(12\), một lát cắt hợp lệ sức chứa \(12\).

1. Có cần thử mọi luồng còn lại để chứng minh tối ưu không?
2. Một cắt khác sức chứa \(15\) có mâu thuẫn không?
3. Nếu tìm thấy cắt sức chứa \(10\), điều gì sai?
4. Chỉ báo F bằng \(12\) mà chưa kiểm tra tính hợp lệ đã đủ chưa?

### Bài 6 — Cạnh song song và ngược chiều

Ba cạnh gốc:

~~~text
e0: u -> v, capacity 2
e1: u -> v, capacity 5
e2: v -> u, capacity 7
~~~

1. Biểu diễn riêng tạo bao nhiêu cung dư?
2. Cung hủy e0 có phải e2 không?
3. Nếu e0 mang flow \(1\), dư ngược riêng của nó bao nhiêu?
4. Nếu nguồn \(u\), đích \(v\), chỉ có hai đỉnh này, cực đại bao nhiêu?

### Bài 7 — Đọc và kiểm tra đầu ra

Cạnh gốc capacity \(6\), cung xuôi còn dư \(2\).

1. Flow gốc?
2. Cung hủy cùng cặp còn dư bao nhiêu?
3. Vì sao tính cắt bằng remaining có thể sai?
4. Tại một đỉnh trung gian cần kiểm tra hai tổng nào?

### Bài 8 — Cận và thuật toán

1. Với capacity nguyên, vì sao tăng đường bất kỳ có cận số lượt theo F?
2. Nếu F rất lớn, cận đó có luôn phù hợp không?
3. Edmonds–Karp chọn đường theo tiêu chí nào?
4. Nó có tối thiểu hóa chi phí vận chuyển không?
5. \(m=500\), mỗi capacity không quá \(10^{12}\): tổng thô tới mức nào và cần kiểu gì?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Ban đầu:

\[
r^+=9-4=5,\qquad r^-=4.
\]

Đi xuôi thêm \(3\):

\[
f=7,\quad r^+=2,\quad r^-=7.
\]

Từ ban đầu đi ngược \(2\):

\[
f=2,\quad r^+=7,\quad r^-=2.
\]

Flow gốc vẫn không âm. Cung ngược chỉ hủy lượng đã gửi, không vượt flow đang có.

### Bài 2

Nút thắt \(3\). Dư trên đường còn:

~~~text
5, 0, 2, 3
~~~

Mỗi cung ghép tăng \(3\). Giá trị luồng tăng đúng \(3\), không phải tổng \(12\) của bốn phép cập nhật.

### Bài 3

Từ nguồn chỉ còn đường tới \(b\), rồi \(c\), nhưng \(c\to t\) đã đầy.

Cung \(c\to a\) hủy một đơn vị trên \(a\to c\). Đường tăng:

~~~text
s -> b -> c -> a -> d -> t
~~~

Flow \(a\to c\) về \(0\), tổng luồng từ \(1\) lên \(2\).

### Bài 4

Các cạnh ra cắt là \(s\to b\), \(a\to t\):

\[
c(S,T)=4+3=7.
\]

\(b\to a\) đi ngược vào \(S\), không tính. \(s\to a\) ở nội bộ \(S\), cũng không tính.

Mọi luồng hợp lệ có giá trị không vượt \(7\).

### Bài 5

Luồng và cắt cùng \(12\) chứng minh tối ưu, không cần liệt kê luồng khác.

Cắt \(15\) chỉ cho cận trên yếu hơn. Nếu cắt \(10\) hợp lệ và được tính đúng thì không thể có luồng hợp lệ giá trị \(12\). Phải có lỗi ở luồng, giá trị hoặc cắt.

Một con số F chưa chứng minh có một nghiệm hợp lệ đạt F.

### Bài 6

Ba cạnh tạo sáu cung dư.

Cung hủy e0 là bản ghi mới ghép riêng, không phải cạnh gốc e2. Khi e0 mang \(1\), dư hủy riêng bằng \(1\).

Từ \(u\) tới \(v\), năng lực hữu ích đi ra là \(2+5=7\). Cạnh gốc ngược không tăng lượng phát ròng, nên cực đại \(7\).

### Bài 7

Flow:

\[
6-2=4.
\]

Cung hủy cùng cặp có dư \(4\).

Capacity cắt là giới hạn gốc, không phải phần chưa dùng. Cạnh qua cắt cuối thường có remaining \(0\) nhưng capacity dương.

Tại đỉnh trung gian, tổng flow gốc vào bằng tổng flow gốc ra.

### Bài 8

Nút thắt nguyên dương ít nhất \(1\), nên mỗi lượt tăng giá trị ít nhất \(1\). Số lượt không vượt F, nhưng F có thể quá lớn theo giá trị số.

Edmonds–Karp dùng BFS chọn đường ít cung dư nhất. Nó không tối ưu tiền vận chuyển.

Tổng thô:

\[
500\cdot10^{12}=5\cdot10^{14},
\]

vượt 32 bit, vừa `long long` 64 bit. Dùng kiểu đủ rộng cho capacity, dư, delta và các tổng.

## 21. Quy trình áp dụng mạng dư, đường tăng và lát cắt

1. **Xác định mô hình gốc:** nguồn, đích khác nhau, hướng cạnh, sức chứa và mục tiêu.
2. **Giữ danh tính cạnh nếu xuất nghiệm:** đặc biệt với cạnh song song hoặc ngược chiều.
3. **Tạo cặp dư riêng:** xuôi bằng capacity, cung hủy bằng \(0\).
4. **Tìm đường trên mọi cung dư dương:** không chỉ cạnh gốc xuôi.
5. **Lưu mã cung trước:** để truy đường và sửa đúng bản ghi.
6. **Lấy nút thắt toàn đường:** gửi cả lượng đó.
7. **Cập nhật hai cung:** giảm cung đi, tăng đúng cung ghép.
8. **Giữ giới hạn và bảo toàn:** mọi lần thay đổi phải tạo luồng hợp lệ.
9. **Dừng khi không còn đường dư nguồn-đích.**
10. **Lấy phía nguồn trên mạng dư cuối:** duyệt cả cung hủy.
11. **Tính cắt bằng capacity cạnh gốc đi ra:** không cộng remaining hoặc cung nhân tạo.
12. **Đối chiếu luồng với cắt:** nghiệm và cận trên bằng nhau xác nhận tối ưu.
13. **Tính kiểu số và độ phức tạp theo giới hạn.**
14. **Thử hoàn luồng, cạnh trùng, hai chiều, khuyên, capacity \(0\) và tổng lớn.**
15. **Tách mục tiêu khác:** min-cost, giới hạn đỉnh hay điều kiện riêng cần mô hình phù hợp.

Cạnh dư biểu diễn khả năng sửa nghiệm hiện tại. Đường tăng dùng các khả năng đó để tăng giá trị mà vẫn hợp lệ; khi không còn đường tăng, tập tới được từ nguồn tạo một lát cắt có sức chứa bằng luồng, biến điều kiện dừng thành một chứng minh tối ưu.
