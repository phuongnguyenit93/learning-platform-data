# Bản đồ Karnaugh và ý tưởng tối giản hàm

Bảng chân trị mô tả đầy đủ một hàm Boolean nhưng không trực tiếp cho thấy những hàng nào có thể gộp để loại bớt biến. Bản đồ Karnaugh sắp các hàng theo một thứ tự đặc biệt: hai ô kề nhau chỉ khác một biến. Nhờ vậy, các nhóm ô biểu diễn trực quan những bước rút gọn như \(a\land b\lor a\land\neg b=a\).

Phương pháp này đặc biệt thuận tiện với một số ít biến. Mục tiêu của bài học là hiểu vì sao các nhóm hợp lệ giúp loại literal, cách đọc biểu thức SOP hoặc POS từ nhóm, và vì sao một lựa chọn nhóm có vẻ hợp lý chưa tự chứng minh biểu thức đã tối giản theo mọi tiêu chí.

## 1. Đầu vào và mục tiêu của việc tối giản

Cho hàm Boolean:

\[
f:\{0,1\}^n\to\{0,1\}.
\]

Ta cần biết rõ danh sách biến và thứ tự dùng để đánh chỉ số. Ví dụ với \((a,b,c)\):

\[
i=4a+2b+c.
\]

Một hàm có thể được cho bằng bảng chân trị hoặc danh sách minh hạng:

\[
f=\Sigma m(S),
\]

trong đó \(S\) là tập chỉ số hàng có kết quả 1.

Các mục tiêu tối giản thường gặp:

- Giảm số tích trong dạng SOP, tức tuyển của các tích literal.
- Giảm số literal sau khi đã chọn số tích phù hợp.
- Hoặc giảm số mệnh đề tuyển trong dạng POS, tức hội của các tuyển literal.

Một biểu thức có ít tích hơn chưa chắc có ít literal hơn. Một biểu thức hai tầng gọn hơn cũng chưa tự bảo đảm mọi cách thực hiện mạch hoặc mã đều có cùng chi phí. Cần công bố tiêu chí đang xét.

## 2. Vì sao phải dùng thứ tự Gray?

Nếu xếp hai bit theo thứ tự nhị phân thông thường:

```text
00, 01, 10, 11
```

thì từ 01 sang 10 đổi cả hai bit. Hai ô nằm cạnh nhau theo cách vẽ đó không còn tương ứng với việc chỉ đổi một biến.

Bản đồ Karnaugh dùng thứ tự Gray:

\[
\boxed{00,01,11,10}.
\]

Mỗi hai mã liên tiếp khác đúng một bit. Mã cuối 10 cũng khác mã đầu 00 đúng một bit, nên hai đầu được xem là kề nhau qua mép bản đồ.

Sự kề nhau trong Karnaugh không phải khoảng cách số học giữa các chỉ số. Nó là quan hệ “khác đúng một giá trị biến” được bố trí thành hình học thuận tiện.

## 3. Bản đồ ba biến và bốn biến

### 3.1. Ba biến

Đặt \(a\) theo hàng và \((b,c)\) theo cột Gray:

| \(a\backslash bc\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 1 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |

Bản đồ có \(2^3=8\) ô, mỗi ô tương ứng đúng một hàng bảng chân trị. Điền giá trị \(f\) của hàng đó vào ô.

### 3.2. Bốn biến

Với thứ tự \((a,b,c,d)\), đặt \((a,b)\) theo hàng và \((c,d)\) theo cột, đều dùng Gray:

| \(ab\backslash cd\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | \(m_0\) | \(m_1\) | \(m_3\) | \(m_2\) |
| 01 | \(m_4\) | \(m_5\) | \(m_7\) | \(m_6\) |
| 11 | \(m_{12}\) | \(m_{13}\) | \(m_{15}\) | \(m_{14}\) |
| 10 | \(m_8\) | \(m_9\) | \(m_{11}\) | \(m_{10}\) |

Không điền các chỉ số 0,1,2,3 lần lượt trên một hàng rồi áp dụng quy tắc nhóm của Karnaugh; cách đó phá thứ tự Gray.

## 4. Quy tắc nhóm ô cho dạng SOP

Để lập SOP, nhóm các ô bằng 1. Mỗi nhóm tạo một tích literal.

Một nhóm hợp lệ trên các bản đồ hai chiều đang xét cần:

1. Có số ô là lũy thừa của 2: \(1,2,4,8,16\), trong giới hạn kích thước bản đồ.
2. Có dạng hình chữ nhật khi tính cả khả năng nối qua mép; độ dài mỗi chiều là lũy thừa của 2.
3. Chỉ chứa ô 1, hoặc ô không quan tâm nếu đặc tả cho phép dùng chúng.
4. Góp phần phủ các ô 1 cần được biểu diễn.

Các nhóm được phép chồng lấn. Một ô 1 có thể thuộc nhiều nhóm; điều đó không làm sai hàm vì tuyển Boolean có tính lũy đẳng.

Một ô không tìm được nhóm lớn hơn vẫn có thể tạo nhóm một ô. Nhóm càng lớn thường loại được càng nhiều biến, nhưng lựa chọn toàn bộ các nhóm còn phải bảo đảm phủ mọi ô 1.

### Những dạng không hợp lệ

- Nhóm 3 hoặc 6 ô.
- Nhóm hình chữ L.
- Ghép hai ô chỉ chạm góc.
- Kéo nhóm qua một ô 0 để đạt kích thước lớn hơn.

Chỉ đếm đủ 4 ô chưa bảo đảm nhóm hợp lệ; hình dạng và cấu trúc các bit cũng phải đúng.

## 5. Quấn mép và bốn góc

Bản đồ được hiểu có khả năng nối mép:

- Cột đầu kề cột cuối.
- Hàng đầu kề hàng cuối.
- Có thể sử dụng cả hai chiều cùng lúc.

Ví dụ trên bản đồ ba biến, hai ô \(m_0\) và \(m_2\) ở hai đầu của hàng \(a=0\) vẫn kề nhau:

\[
000\quad\text{và}\quad010
\]

chỉ khác biến \(b\).

Trên bản đồ bốn biến, bốn góc:

\[
m_0,m_2,m_8,m_{10}
\]

tạo thành một nhóm bốn ô hợp lệ. Chúng giữ \(b=0,d=0\), trong khi \(a,c\) thay đổi đủ bốn khả năng.

Hai góc chéo riêng lẻ không trở thành một cặp kề nhau. Nhóm cả bốn góc hợp lệ vì nó tạo một hình chữ nhật quấn qua cả hai mép, có đủ các tổ hợp của hai biến thay đổi.

## 6. Đọc tích literal từ một nhóm 1

Trong mỗi nhóm:

- Biến giữ nguyên bằng 1 được giữ ở dạng khẳng định.
- Biến giữ nguyên bằng 0 được giữ ở dạng phủ định.
- Biến thay đổi giữa 0 và 1 bị loại.

Ví dụ nhóm \(\{m_2,m_3\}\) trên ba biến là:

\[
010,011.
\]

Ở đây \(a=0,b=1\) giữ nguyên, \(c\) thay đổi. Tích thu được:

\[
\neg a\land b.
\]

Nhóm \(\{m_2,m_3,m_6,m_7\}\) giữ duy nhất \(b=1\), nên biểu diễn bằng literal \(b\).

Tổng quát, nhóm \(2^k\) ô trên \(n\) biến, có đúng \(k\) biến tự do, tạo một tích gồm \(n-k\) literal.

### Vì sao được loại biến thay đổi?

Một cặp cơ bản có dạng:

\[
(T\land x)\lor(T\land\neg x)
=T\land(x\lor\neg x)=T.
\]

Với một nhóm lớn hơn, mỗi biến tự do xuất hiện đủ cả hai giá trị. Phép tuyển trên các khả năng tạo các thừa số \(x\lor\neg x=1\), để lại đúng các literal của biến cố định.

Nhóm ô chính là một cách tổ chức trực quan phép phân phối và luật phần bù.

## 7. Ví dụ SOP đầy đủ với nhóm chồng lấn

Xét:

\[
f(a,b,c)=\Sigma m(0,2,3,6,7).
\]

Bản đồ:

| \(a\backslash bc\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |

### Nhóm thứ nhất: bốn ô ở hai cột bên phải

\[
G_1=\{m_2,m_3,m_6,m_7\}.
\]

Biến \(b=1\) cố định; \(a,c\) thay đổi. Tích là:

\[
b.
\]

### Nhóm thứ hai: cặp quấn mép ở hàng trên

\[
G_2=\{m_0,m_2\}.
\]

Biến \(a=0,c=0\) cố định; \(b\) thay đổi. Tích là:

\[
\neg a\land\neg c.
\]

Hai nhóm cùng chứa \(m_2\), hoàn toàn hợp lệ. Mỗi ô 1 đã được phủ và không có ô 0 nào bị nhóm bao gồm.

Kết quả:

\[
\boxed{f=b\lor(\neg a\land\neg c)}.
\]

Kiểm tra tập hàng tạo kết quả 1:

- \(b=1\) phủ các chỉ số \(2,3,6,7\).
- \(\neg a\land\neg c\) phủ các chỉ số \(0,2\).
- Hợp hai tập là đúng \(\{0,2,3,6,7\}\).

Việc phủ trùng chỉ số 2 không tạo thêm đầu vào mới.

## 8. Nhóm tối đại, implicant nguyên tố và nhóm thiết yếu

Một tích \(P\) là một **implicant** của hàm nếu:

\[
P=1\quad\Longrightarrow\quad f=1.
\]

Trên bản đồ không có ô không quan tâm, mỗi nhóm 1 hợp lệ tạo một implicant.

Một **prime implicant**, hay implicant nguyên tố, tương ứng với một nhóm không thể mở rộng thêm thành nhóm hợp lệ lớn hơn. Nói cách khác, không thể loại thêm một literal mà vẫn chỉ phủ những hàng được phép bằng 1.

Cần phân biệt:

- **Tối đại:** nhóm cụ thể không mở rộng thêm được.
- **Lớn nhất:** nhóm có kích thước lớn nhất trong tất cả các nhóm.

Một implicant nguyên tố không nhất thiết có cùng kích thước với các implicant nguyên tố khác.

Một prime implicant là **thiết yếu** nếu có ít nhất một ô 1 chỉ được phủ bởi nó trong toàn bộ các prime implicant. Nhóm đó bắt buộc xuất hiện trong một phủ bằng các prime implicant.

Với ví dụ trước, hai nhóm tối đại là:

| Nhóm | Tích | 0 | 2 | 3 | 6 | 7 |
|---|---|---:|---:|---:|---:|---:|
| \(G_1\) | \(b\) |  | Có | Có | Có | Có |
| \(G_2\) | \(\neg a\land\neg c\) | Có | Có |  |  |  |

Ô 0 chỉ được phủ bởi \(G_2\), còn các ô 3,6,7 chỉ được phủ bởi \(G_1\). Cả hai thiết yếu; kết quả cần hai tích như đã tìm.

### Vì sao “chọn nhóm lớn nhất trước” chưa phải một chứng minh tối ưu?

Ở các bản đồ khác, sau khi chọn các nhóm thiết yếu, có thể còn nhiều cách phủ các ô 1 chưa được phủ. Một nhóm lớn có thể chồng lấn nhiều ô đã được phủ, trong khi một tổ hợp nhóm khác cho tổng số hạng hoặc literal nhỏ hơn.

Để khẳng định tối giản theo một tiêu chí, cần xét các lựa chọn phủ còn lại. Chọn nhóm lớn là một chỉ dẫn hữu ích; sự tối ưu toàn bộ là một bài toán chọn tập nhóm bao phủ đủ các ô bắt buộc.

## 9. Ví dụ bốn biến với nhóm bốn góc

Cho:

\[
g(a,b,c,d)=\Sigma m(0,2,8,10).
\]

Bản đồ:

| \(ab\backslash cd\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 00 | 1 | 0 | 0 | 1 |
| 01 | 0 | 0 | 0 | 0 |
| 11 | 0 | 0 | 0 | 0 |
| 10 | 1 | 0 | 0 | 1 |

Bốn góc là một nhóm duy nhất kích thước 4. Trong nhóm, \(a,c\) thay đổi, còn \(b=0,d=0\) cố định.

Do đó:

\[
\boxed{g=\neg b\land\neg d}.
\]

Nếu không nhận ra hai mép được nối, ta có thể tạo nhiều nhóm nhỏ hơn và giữ những literal không cần thiết.

## 10. Nhóm các ô 0 để tìm POS

Để tạo dạng POS, nhóm các ô 0. Mỗi nhóm tạo một mệnh đề tuyển; hội các mệnh đề lại để được hàm.

Quy tắc đọc literal **ngược với nhóm 1**:

- Biến cố định bằng 0: giữ biến ở dạng khẳng định.
- Biến cố định bằng 1: giữ biến ở dạng phủ định.
- Biến thay đổi: loại.

Lý do là mệnh đề tuyển phải bằng 0 trên nhóm ô 0, nên từng literal của nó phải bằng 0 tại đó.

Một cách suy luận tương đương: coi các ô 0 của \(f\) là các ô 1 của \(\neg f\), tìm SOP của \(\neg f\), rồi phủ định bằng De Morgan.

### Áp dụng cho ví dụ ba biến

Với \(f=\Sigma m(0,2,3,6,7)\), các ô 0 là:

\[
\{m_1,m_4,m_5\}.
\]

Chọn hai nhóm:

1. \(\{m_1,m_5\}\): \(b=0,c=1\) cố định, tạo mệnh đề \(b\lor\neg c\).
2. \(\{m_4,m_5\}\): \(a=1,b=0\) cố định, tạo mệnh đề \(\neg a\lor b\).

Kết quả:

\[
\boxed{f=(b\lor\neg c)\land(\neg a\lor b)}.
\]

Kiểm tra bằng phân phối:

\[
(b\lor\neg c)\land(b\lor\neg a)
=b\lor(\neg c\land\neg a),
\]

trùng với SOP đã tìm.

Trong ví dụ này, SOP có hai tích và tổng cộng ba literal; POS có hai mệnh đề tuyển và bốn literal. Cùng một hàm có thể có chi phí biểu diễn khác nhau theo dạng được chọn.

## 11. Ô không quan tâm: dùng khi giúp nhóm tốt hơn

Một đặc tả có thể chia đầu vào thành:

- Các hàng bắt buộc bằng 1.
- Các hàng bắt buộc bằng 0.
- Các hàng không quan tâm, ký hiệu \(X\), chưa quy định đầu ra.

\(X\) không phải giá trị Boolean thứ ba. Nó cho phép người thiết kế chọn 0 hoặc 1 cho đầu vào đó trong một hàm hoàn thiện.

Khi tìm SOP, có thể coi một số ô \(X\) là 1 nếu giúp tạo nhóm tốt hơn. Không bắt buộc phủ mọi ô \(X\), và không cần chọn một nhóm chỉ chứa \(X\) nếu nó không giúp phủ ô 1 nào.

### Ví dụ

Ba biến \((a,b,c)\), các hàng 1 là \(\{1,3\}\), các hàng không quan tâm là \(\{5,7\}\), những hàng còn lại bằng 0:

| \(a\backslash bc\) | 00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 0 |
| 1 | 0 | \(X\) | \(X\) | 0 |

Không dùng \(X\), cặp ô 1 cho tích \(\neg a\land c\). Dùng cả hai ô \(X\), có nhóm bốn ô với \(c=1\) cố định, nên có thể chọn:

\[
\boxed{f=c}.
\]

Hàm này bằng 1 ở hai hàng bắt buộc, bằng 0 ở mọi hàng bắt buộc bằng 0, và chọn giá trị 1 cho hai hàng chưa quy định.

Khi tìm POS, cũng có thể dùng \(X\) như ô 0 nếu có lợi. Hai quá trình có thể chọn các phép hoàn thiện khác nhau, nên không tự kết luận hai biểu thức phải giống nhau trên các hàng \(X\); chúng cần cùng đáp ứng phần đặc tả bắt buộc.

## 12. Quy trình làm bài có thể kiểm tra

Một quy trình SOP rõ ràng:

1. Cố định thứ tự biến và viết nhãn hàng, cột theo Gray.
2. Điền đúng mọi ô 0,1 và \(X\), nếu có.
3. Xác định các nhóm hợp lệ có thể mở rộng đến tối đại.
4. Tìm nhóm thiết yếu từ những ô 1 chỉ có một cách phủ bằng nhóm tối đại.
5. Chọn thêm nhóm để phủ hết các ô 1 còn lại theo tiêu chí chi phí.
6. Đọc mỗi tích bằng các biến giữ nguyên trong nhóm.
7. Tuyển các tích, rồi kiểm tra lại hàm.

Với POS, đổi vai trò ô 1 và ô 0, đồng thời dùng quy tắc dấu tương ứng cho mệnh đề tuyển.

Không cần mỗi ô 1 được phủ đúng một lần; chỉ cần ít nhất một lần. Một nhóm nhỏ không giúp phủ ô mới có thể là dư thừa nếu đã có một nhóm lớn hơn chứa nó.

### Kiểm tra sau khi rút gọn

Với số biến nhỏ, có thể duyệt mọi đầu vào:

```text
for each assignment of the n variables:
    if specification[assignment] is not X:
        if evaluate(candidate, assignment) != specification[assignment]:
            report a counterexample
            stop
report that the candidate matches all required rows
```

Với bảng đầy đủ, cần khớp tất cả \(2^n\) hàng. Với ô không quan tâm, chỉ các hàng bắt buộc cần khớp giá trị đã cho.

Kiểm tra này xác nhận **tương đương hoặc đáp ứng đặc tả**. Nó chưa chứng minh biểu thức có chi phí nhỏ nhất; muốn chứng minh tối giản cần thêm lập luận về các phương án phủ.

## 13. Các trường hợp biên

### 13.1. Hàm luôn bằng 0

SOP không có ô 1 để phủ, nên kết quả là 0. Có thể hiểu đây là tuyển rỗng.

Nếu nhóm ô 0 theo POS, toàn bản đồ là một nhóm; không còn literal nào trong mệnh đề tuyển và kết quả là 0.

### 13.2. Hàm luôn bằng 1

Toàn bộ các ô tạo một nhóm 1. Mọi biến thay đổi, nên không còn literal nào trong tích và tích rỗng bằng 1.

Theo POS, không có ô 0 để phủ; hội rỗng cũng bằng 1.

### 13.3. Một ô 1 đơn lẻ

Nếu không có ô 1 hoặc \(X\) thích hợp kề nó để mở rộng, nhóm chỉ chứa một ô. Tích giữ đủ \(n\) literal, tức đúng minh hạng của ô đó.

### 13.4. Một biến không ảnh hưởng kết quả

Nếu hai phần bản đồ khác nhau chỉ ở một biến có mẫu giá trị giống nhau, thường có thể nhóm qua chiều biến đó để loại nó. Việc loại phải được xác nhận bằng các nhóm hợp lệ, không chỉ từ một vài ô trùng nhau.

## 14. Cơ sở đúng đắn của một phủ bằng nhóm

Giả sử bảng đầy đủ và các nhóm 1 tạo các tích \(P_1,\ldots,P_k\). Đặt:

\[
h=P_1\lor\cdots\lor P_k.
\]

Để chứng minh \(h=f\), cần hai chiều:

1. Nếu \(h=1\), có một \(P_i=1\), nên đầu vào thuộc nhóm \(i\). Vì nhóm không chứa ô 0, ta có \(f=1\).
2. Nếu \(f=1\), ô tương ứng phải được ít nhất một nhóm phủ. Tích của nhóm đó bằng 1, nên \(h=1\).

Không chứa ô 0 bảo đảm không tạo kết quả đúng thừa; phủ hết ô 1 bảo đảm không bỏ sót kết quả đúng cần có.

Với ô không quan tâm, cùng lập luận áp dụng ở những hàng bắt buộc: không nhóm nào được chứa ô bắt buộc 0, và mọi ô bắt buộc 1 phải được phủ.

Đây là phần chứng minh tách biệt với việc nhóm có tối ưu hay không. Một phủ nhiều nhóm hơn cần thiết vẫn có thể đúng về hàm.

## 15. Giới hạn của phương pháp trực quan

Với ba hoặc bốn biến, bản đồ Karnaugh giúp nhận diện nhanh những tổ hợp chỉ khác một vài biến. Khi số biến tăng, số ô tăng theo \(2^n\); cách vẽ nhiều lớp và việc theo dõi các quan hệ kề trở nên khó hơn.

Dù dùng hình vẽ hay thuật toán, ý tưởng vẫn là tìm các khối đầu vào mà một số biến có thể tự do thay đổi, rồi chọn các khối bao phủ đúng tập cần biểu diễn.

Tối giản SOP hoặc POS hai tầng là một mục tiêu cụ thể. Các mục tiêu như dùng chung các biểu thức con, chọn loại cổng, giảm tầng thực hiện hay giữ ngữ nghĩa đoản mạch trong mã còn cần mô hình chi phí và điều kiện riêng.

Khi chuyển biểu thức Boolean sang chương trình có gọi hàm, ngoại lệ hoặc tác dụng phụ, cùng một hàm chân trị chưa tự bảo đảm cùng mọi hành vi đánh giá. Phần đại số bảo đảm kết quả logic dưới mô hình các đầu vào đã xác định.

## 16. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Ghi cột 00,01,10,11 | Dùng Gray 00,01,11,10. |
| Quên nối cột đầu với cột cuối | Kiểm tra các nhóm quấn mép trước khi chốt nhóm nhỏ. |
| Ghép hai ô chéo thành một cặp | Kề hợp lệ phải chỉ khác một biến. |
| Nhóm đủ 4 ô nhưng theo hình chữ L | Cần hình chữ nhật hợp lệ, tính cả nối qua mép. |
| Nhóm đi qua ô 0 khi tìm SOP | Chỉ dùng ô 1 và những ô \(X\) được phép. |
| Mỗi ô chỉ được dùng một lần | Chồng lấn được phép và thường cần để có nhóm lớn. |
| Giữ biến đang thay đổi trong nhóm | Chỉ các biến cố định tạo literal của nhóm. |
| Đọc dấu nhóm 0 giống nhóm 1 | Với nhóm 0, bit 0 tạo biến khẳng định, bit 1 tạo biến phủ định. |
| Phủ mọi \(X\) như một yêu cầu | Chỉ phải phủ ô 1 bắt buộc trong SOP; \(X\) là lựa chọn. |
| Chọn nhóm lớn trước rồi khẳng định đã tối ưu | Xét nhóm thiết yếu và các lựa chọn phủ còn lại theo chi phí. |
| Bảng khớp nên kết luận số literal tối thiểu | Tương đương và tối ưu là hai yêu cầu riêng. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Đọc nhóm cả hàng

Với thứ tự \((a,b,c)\), tối giản \(f=\Sigma m(0,1,2,3)\).

**Hướng dẫn:** Cả hàng \(a=0\) là nhóm bốn ô. \(b,c\) thay đổi, nên \(f=\neg a\).

### Bài 2: Loại hai biến

Tối giản \(f=\Sigma m(0,2,4,6)\) trên ba biến.

**Hướng dẫn:** Tất cả các ô có \(c=0\) tạo một nhóm bốn ô quấn mép qua hai cột 00 và 10. Kết quả \(f=\neg c\).

### Bài 3: Kiểm tra kề nhau

Trên bản đồ ba biến, \(m_0\) và \(m_3\) có thể tạo nhóm hai ô không?

**Hướng dẫn:** Không. Các bit 000 và 011 khác hai biến. Trong khi đó \(m_0\) và \(m_2\), tương ứng 000 và 010, có thể tạo một cặp quấn mép.

### Bài 4: Bốn góc

Trên bốn biến \((a,b,c,d)\), rút gọn \(\Sigma m(0,2,8,10)\).

**Hướng dẫn:** Nhóm bốn góc giữ \(b=0,d=0\), nên kết quả \(\neg b\land\neg d\).

### Bài 5: Nhóm 0

Một hàm ba biến bằng 0 tại các chỉ số 0,1,2,3 và bằng 1 ở những hàng còn lại. Hãy đọc POS trực tiếp từ nhóm 0.

**Hướng dẫn:** Các ô 0 là cả hàng \(a=0\). Biến cố định 0 được giữ ở dạng khẳng định trong mệnh đề tuyển, nên \(f=a\).

### Bài 6: Ô không quan tâm

Các ô 1 là \(\{2,3\}\), các ô \(X\) là \(\{6,7\}\), còn lại bằng 0. Tìm một biểu thức SOP gọn.

**Hướng dẫn:** Dùng cả hai ô \(X\) để tạo nhóm bốn ô với \(b=1\), chọn \(f=b\). Đây là một phép hoàn thiện hợp lệ của đặc tả.

### Bài 7: Phủ trùng có sai không?

Trong ví dụ \(\Sigma m(0,2,3,6,7)\), vì sao ô 2 có thể nằm trong cả nhóm \(b\) và nhóm \(\neg a\land\neg c\)?

**Hướng dẫn:** Kết quả được tuyển bằng OR; một đầu vào được hai tích cùng nhận diện vẫn chỉ tạo giá trị 1. Tính lũy đẳng bảo đảm không có hiệu ứng “đếm hai lần”.

### Bài 8: Đúng và tối giản

Một biểu thức tạo từ các nhóm nhỏ khớp mọi hàng bảng chân trị. Có đủ kết luận nó tối giản không?

**Hướng dẫn:** Không. Việc khớp chứng minh đúng hàm. Có thể còn nhóm lớn hơn hoặc một cách phủ khác với ít tích hay literal hơn.

### Bài 9: Kích thước nhóm và literal

Trên bản đồ bốn biến, một nhóm hợp lệ tám ô tạo tích có bao nhiêu literal?

**Hướng dẫn:** \(8=2^3\), nên ba biến tự do bị loại; còn \(4-3=1\) literal.

Bản đồ Karnaugh làm hiện rõ phép loại biến bằng nhóm các đầu vào tương tự nhau. Một lời giải tốt vừa chỉ ra các nhóm hợp lệ và cách đọc literal, vừa kiểm tra chúng phủ đủ các trường hợp bắt buộc, rồi phân biệt kết luận đúng hàm với kết luận tối ưu theo tiêu chí đã chọn.