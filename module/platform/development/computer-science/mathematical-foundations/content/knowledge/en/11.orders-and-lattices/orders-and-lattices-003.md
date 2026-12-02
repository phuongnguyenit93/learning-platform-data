# Tập có thứ tự và sơ đồ Hasse

Quan hệ bao hàm giữa các tập hoặc quan hệ chia hết giữa các số có thể chứa nhiều cặp suy ra từ nhau. Nếu vẽ tất cả các cặp, hình nhanh chóng rối vì có cả vòng tự nối và những cạnh bắc cầu dư. Sơ đồ Hasse giữ lại các liên hệ trực tiếp cần thiết để đọc một thứ tự hữu hạn.

Bài học thuộc chương **Thứ tự và dàn**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là hiểu tập có thứ tự bộ phận, định nghĩa quan hệ phủ, dựng và đọc sơ đồ Hasse. Các ví dụ về tập con, ước số và phụ thuộc tác vụ cho thấy cách phân biệt một cạnh được vẽ với toàn bộ quan hệ thứ tự mà các đường đi biểu diễn.

## 1. Tập có thứ tự bộ phận

Một **tập có thứ tự bộ phận**, hay *poset*, là một cặp:

\[
(P,\preceq),
\]

trong đó \(\preceq\) là quan hệ trên \(P\) thỏa:

1. Phản xạ: \(x\preceq x\).
2. Phản đối xứng: \(x\preceq y\land y\preceq x\Rightarrow x=y\).
3. Bắc cầu: \(x\preceq y\land y\preceq z\Rightarrow x\preceq z\).

Các phần tử \(x,y\) **so sánh được** nếu \(x\preceq y\) hoặc \(y\preceq x\). Nếu không có cả hai chiều, chúng không so sánh được.

Thứ tự toàn phần yêu cầu mọi cặp đều so sánh được. Thứ tự bộ phận cho phép những cặp độc lập theo quan hệ đang xét.

Phần chặt của thứ tự là:

\[
x\prec y\iff x\preceq y\land x\ne y.
\]

### Ví dụ

Trên \(\mathcal P(\{a,b\})\), quan hệ \(\subseteq\) là thứ tự bộ phận. Hai tập \(\{a\}\), \(\{b\}\) không so sánh được, dù cả hai đều nằm trong \(\{a,b\}\).

Trên các số nguyên dương, quan hệ chia hết cũng là một thứ tự bộ phận. Số \(2\) và \(3\) không chia hết lẫn nhau.

## 2. Vì sao không vẽ mọi cặp của quan hệ?

Trên \(P=\{1,2,3\}\) với thứ tự số học, các cặp thuộc \(\le\) là:

\[
(1,1),(2,2),(3,3),(1,2),(2,3),(1,3).
\]

Nếu vẽ toàn bộ, ta có ba vòng tự nối và ba mũi tên giữa các đỉnh. Nhưng:

- Các vòng tự nối đã được bảo đảm bởi tính phản xạ.
- Liên hệ \(1\le3\) đã suy ra từ \(1\le2\le3\).

Sơ đồ Hasse không vẽ các phần thông tin có thể suy ra ấy. Nó chỉ giữ cạnh giữa các phần tử không có phần tử trung gian theo thứ tự.

Không được hiểu việc bỏ cạnh trực tiếp \(1\to3\) là xóa \((1,3)\) khỏi quan hệ. Cặp vẫn thuộc thứ tự, chỉ không cần được vẽ riêng.

## 3. Quan hệ phủ

Nói \(y\) **phủ** \(x\), ký hiệu trong bài:

\[
x\mathrel{\lessdot}y,
\]

khi:

\[
x\prec y
\]

và không có \(z\in P\) thỏa:

\[
x\prec z\prec y.
\]

Công thức đầy đủ:

\[
\boxed{
x\lessdot y
\iff
x\prec y\land
\neg\exists z\in P,\quad x\prec z\land z\prec y.
}
\]

Đây là liên hệ trực tiếp của thứ tự trên chính tập \(P\) đang xét.

### 3.1. Phủ không đồng nghĩa nhỏ hơn

Trên \(\{1,2,3\}\) theo thứ tự số:

\[
1\lessdot2,
\qquad2\lessdot3,
\]

nhưng không có \(1\lessdot3\), vì \(2\) nằm giữa. Dù vậy, \(1\prec3\) vẫn đúng.

### 3.2. Phủ phụ thuộc tập đang xét

Trên tập \(P=\{1,3\}\) với thứ tự số học, \(3\) phủ \(1\), vì không có phần tử nào của \(P\) nằm giữa.

Việc số \(2\) tồn tại ở bên ngoài \(P\) không cản quan hệ phủ trên \(P\). Khi xác định phần tử trung gian, phải giữ đúng miền của poset.

## 4. Quy ước của sơ đồ Hasse hữu hạn

Với một poset hữu hạn, sơ đồ Hasse được dựng như sau:

1. Mỗi phần tử của \(P\) là một đỉnh có nhãn.
2. Nối \(x\) với \(y\) nếu \(y\) phủ \(x\).
3. Đặt phần tử nhỏ hơn ở phía dưới, phần tử lớn hơn ở phía trên.
4. Không vẽ vòng tự nối.
5. Không vẽ cạnh chỉ thể hiện một liên hệ bắc cầu đã có đường qua các đỉnh khác.

Thông thường không cần mũi tên vì chiều đi lên đã chỉ chiều của thứ tự.

Một sơ đồ có thể có nhiều cách bố trí hình học. Khoảng cách, góc cạnh và độ dài nét vẽ không phải giá trị toán học của thứ tự, trừ khi bài toán bổ sung ý nghĩa khác.

### 4.1. Giữ cả những đỉnh không có cạnh

Một phần tử không so sánh được với phần tử khác vẫn phải xuất hiện như một đỉnh riêng. Sơ đồ không chỉ là tập cạnh; nó còn phải thể hiện toàn bộ tập đỉnh \(P\).

## 5. Ví dụ 1: các tập con của một tập hai phần tử

Cho:

\[
P=\mathcal P(\{a,b\})
=\{\varnothing,\{a\},\{b\},\{a,b\}\},
\]

với thứ tự \(\subseteq\).

Các cặp phủ là:

\[
\varnothing\lessdot\{a\},
\quad
\varnothing\lessdot\{b\},
\]

\[
\{a\}\lessdot\{a,b\},
\quad
\{b\}\lessdot\{a,b\}.
\]

Sơ đồ:

```mermaid
flowchart BT
    e["∅"] --- a["{a}"]
    e --- b["{b}"]
    a --- ab["{a,b}"]
    b --- ab
```

Đọc được:

- \(\varnothing\subseteq\{a\}\subseteq\{a,b\}\).
- \(\varnothing\subseteq\{b\}\subseteq\{a,b\}\).
- \(\{a\}\), \(\{b\}\) không so sánh được.
- \(\varnothing\subseteq\{a,b\}\) dù không có một cạnh trực tiếp nối hai đỉnh này.

Có bốn cạnh phủ. Quan hệ không chặt đầy đủ có chín cặp: bốn cặp tự nối và năm cặp chặt. Hai đường khác nhau từ \(\varnothing\) lên \(\{a,b\}\) vẫn chỉ biểu diễn một cặp thứ tự đầu–cuối.

## 6. Cách đọc quan hệ từ đường đi lên

Trong sơ đồ Hasse của một poset hữu hạn:

\[
\boxed{
x\preceq y
\iff
x=y\text{ hoặc có đường đi lên từ }x\text{ đến }y.
}
\]

Nếu đường có ít nhất một cạnh, ta có \(x\prec y\).

### 6.1. Từ đường đi đến thứ tự

Mỗi cạnh đi lên là một cặp phủ, nên là một cặp chặt. Ghép các cạnh và dùng bắc cầu, ta suy ra phần tử đầu nhỏ hơn phần tử cuối.

### 6.2. Từ thứ tự đến đường phủ

Giả sử \(x\prec y\). Nếu \(y\) phủ \(x\), đã có một cạnh.

Nếu không, có một phần tử nằm giữa. Tiếp tục chèn phần tử trung gian vào chuỗi từ \(x\) đến \(y\) khi còn có thể. Vì \(P\) hữu hạn, quá trình không thể chèn vô hạn phần tử phân biệt.

Khi dừng, mỗi cặp liên tiếp không có phần tử trung gian, nên là một cặp phủ. Chuỗi ấy tạo đường đi lên từ \(x\) đến \(y\).

Tính hữu hạn là cơ sở để phép dựng này hoàn tất.

## 7. Ví dụ 2: các ước dương của 12

Xét:

\[
P=\{1,2,3,4,6,12\},
\]

với:

\[
a\preceq b\iff a\mid b.
\]

Các cặp phủ:

\[
1\lessdot2,\quad1\lessdot3,
\]

\[
2\lessdot4,\quad2\lessdot6,\quad3\lessdot6,
\]

\[
4\lessdot12,\quad6\lessdot12.
\]

Sơ đồ:

```mermaid
flowchart BT
    d1["1"] --- d2["2"]
    d1 --- d3["3"]
    d2 --- d4["4"]
    d2 --- d6["6"]
    d3 --- d6
    d4 --- d12["12"]
    d6 --- d12
```

Một số kết luận:

- \(2\preceq12\) vì có đường \(2\to4\to12\), hoặc \(2\to6\to12\).
- \(3\preceq12\) qua \(6\).
- \(3\) và \(4\) không so sánh được theo chia hết.
- \(4\) và \(6\) không so sánh được, dù cùng nằm dưới \(12\).

Không vẽ cạnh \(1\) đến \(12\), vì có nhiều phần tử trung gian. Nhưng \(1\mid12\) vẫn thuộc thứ tự.

Giá trị số lớn hơn không tự tạo một cạnh hoặc quan hệ chia hết. Sơ đồ đang biểu diễn thứ tự theo chia hết, không phải thứ tự số học thông thường.

## 8. Dựng sơ đồ từ tập cặp

Giả sử đã có một quan hệ thứ tự không chặt \(R\) trên tập hữu hạn \(P\).

Một quy trình:

1. Kiểm tra \(R\) thật sự phản xạ, phản đối xứng và bắc cầu.
2. Bỏ các cặp đường chéo \((x,x)\) khỏi danh sách cần vẽ.
3. Với mỗi \(x\prec y\), tìm xem có \(z\) thỏa \(x\prec z\prec y\) không.
4. Chỉ giữ cặp không có phần tử trung gian.
5. Bố trí các đỉnh sao cho cạnh đi từ nhỏ lên lớn.

Mã giả tìm các cặp phủ:

```text
function covers(P, leq):
    edges = empty set

    for each x in P:
        for each y in P:
            if x == y or not leq(x, y):
                continue

            has_middle = false
            for each z in P:
                if z != x and z != y and leq(x, z) and leq(z, y):
                    has_middle = true
                    break

            if not has_middle:
                add (x, y) to edges

    return edges
```

Các kiểm tra `leq` dùng quan hệ thứ tự ban đầu, không chỉ các cạnh đã vẽ. Với \(n\) phần tử và phép kiểm tra quan hệ có chi phí hằng số, cách duyệt có chặn trên \(O(n^3)\).

### 8.1. Không xóa một liên hệ chỉ vì có chung đỉnh

Muốn bỏ cạnh \(x\) đến \(y\), phải có một đường thay thế **theo chiều đi lên**. Việc hai đỉnh cùng nối tới một đỉnh thứ ba không đủ.

Ví dụ, trong hình kim cương, \(\{a\}\) và \(\{b\}\) cùng nối lên \(\{a,b\}\), nhưng điều đó không làm chúng so sánh được với nhau.

## 9. Khôi phục thứ tự từ sơ đồ

Với tập đỉnh \(P\) và các cạnh phủ đã hướng ngầm từ dưới lên, quan hệ thứ tự được khôi phục bằng:

- Thêm mọi cặp \((x,x)\).
- Thêm mọi cặp \((x,y)\) có đường đi lên từ \(x\) đến \(y\).

Có thể diễn đạt là lấy quan hệ đường đi rồi bổ sung đường chéo.

Các đường không được đi xuống rồi đi lên tùy ý. Trong hình kim cương, đường hình học từ \(\{a\}\) xuống \(\varnothing\) rồi lên \(\{b\}\) không chứng minh \(\{a\}\subseteq\{b\}\), vì nó không đi lên toàn bộ.

### 9.1. Một hình có chu trình không hướng vẫn có thể hợp lệ

Hình kim cương tạo một vòng nếu bỏ qua chiều cao. Điều đó không vi phạm thứ tự. Vấn đề bị cấm là chu trình theo chiều đi lên, vì nó sẽ làm một phần tử nhỏ hơn chặt chính nó.

Sơ đồ Hasse không bắt buộc là một cây. Một đỉnh có thể phủ nhiều đỉnh dưới và được nhiều đỉnh trên phủ.

## 10. Chuỗi và phản chuỗi trên sơ đồ

Một **chuỗi** là tập con mà mọi cặp phần tử đều so sánh được.

Trong ví dụ các ước của \(12\):

\[
\{1,2,4,12\}
\]

là một chuỗi vì:

\[
1\mid2\mid4\mid12.
\]

Một **phản chuỗi** là tập con mà mọi cặp phần tử phân biệt đều không so sánh được. Ví dụ:

\[
\{4,6\}
\]

là phản chuỗi trong thứ tự chia hết đang xét.

Khi đọc hình, phải kiểm tra đường đi chứ không chỉ vị trí tương đối. Một đỉnh được vẽ cao hơn đỉnh khác chưa đủ suy ra quan hệ giữa chúng; cần có đường đi lên nối hai đỉnh.

Các phần tử không so sánh được không nhất thiết phải được đặt cùng độ cao. Cách bố trí có thể được thay đổi để hình dễ đọc mà không đổi quan hệ.

## 11. Đọc các phần tử ở biên của thứ tự

Một phần tử \(m\) là **tối tiểu** nếu không có \(x\prec m\). Trong sơ đồ hữu hạn, đó là đỉnh không có cạnh đi xuống từ nó.

Một phần tử \(M\) là **tối đại** nếu không có \(M\prec x\). Đó là đỉnh không có cạnh đi lên từ nó.

Điều này khác với:

- **Nhỏ nhất:** \(m\preceq x\) với mọi \(x\in P\).
- **Lớn nhất:** \(x\preceq M\) với mọi \(x\in P\).

Ví dụ, nếu \(P=\{a,b,c\}\) và chỉ có các so sánh chặt \(a\prec c\), \(b\prec c\), thì:

- \(a,b\) đều tối tiểu.
- Không có phần tử nhỏ nhất, vì \(a,b\) không so sánh được.
- \(c\) là phần tử lớn nhất.

Vị trí thấp nhất trong cách vẽ chưa thay thế định nghĩa “nhỏ hơn mọi phần tử”. Để kết luận nhỏ nhất, phải có đường lên từ phần tử đó tới mọi đỉnh khác.

## 12. Khi dữ liệu ban đầu là một đồ thị phụ thuộc

Giả sử tác vụ có các cạnh phụ thuộc trực tiếp:

```text
A → B → C
A → C
```

Nếu ý nghĩa thứ tự là “có một đường phụ thuộc từ tác vụ trước đến tác vụ sau”, thì cạnh trực tiếp \(A\to C\) dư về mặt mô tả khả năng đi đến. Sơ đồ Hasse của thứ tự này chỉ cần \(A\to B\), \(B\to C\).

Tuy nhiên, cần xác định đúng ngữ nghĩa:

- Nếu một cạnh chỉ ghi có quan hệ trước–sau, đường bắc cầu có thể làm cạnh trực tiếp dư.
- Nếu cạnh còn mang dữ liệu riêng như nhãn hoặc một yêu cầu độc lập, xóa cạnh khỏi mô hình thực thi có thể làm mất thông tin ngoài thứ tự.

Sơ đồ Hasse rút gọn **thông tin thứ tự**, không tự bảo đảm giữ mọi thuộc tính phụ của một đồ thị ứng dụng.

Đồ thị có chu trình phụ thuộc giữa hai tác vụ khác nhau không trực tiếp cho một thứ tự bộ phận qua khả năng đi đến: có thể có hai chiều mà hai tác vụ vẫn khác nhau, vi phạm phản đối xứng. Cần xử lý hoặc mô hình hóa cấu trúc ấy riêng trước khi gọi nó là poset.

## 13. Các quy ước hình học cần đọc đúng

### 13.1. Nét giao nhau không tự tạo đỉnh

Nếu hai cạnh cắt nhau trên hình nhưng không có đỉnh hoặc nhãn tại điểm cắt, điểm đó không phải phần tử của poset. Không được đổi hướng đi sang cạnh khác tại một giao điểm không phải đỉnh.

### 13.2. Không có cạnh trực tiếp chưa đủ kết luận không so sánh được

Có thể tồn tại đường đi qua nhiều đỉnh. Cần kiểm tra cả hai chiều đường đi lên.

### 13.3. Cao hơn không tự có nghĩa lớn hơn

Tọa độ hình học chỉ phục vụ cách vẽ. Quan hệ được đọc từ cạnh và đường đi, không từ khoảng cách hoặc việc một nhãn nằm cao hơn nhãn khác.

### 13.4. Không phải mọi cạnh chặt đều là cạnh phủ

Nếu có \(x\prec z\prec y\), liên hệ \(x\prec y\) không được vẽ thành cạnh phủ. Vẽ thêm nó có thể tạo một đồ thị biểu diễn thứ tự, nhưng chưa là sơ đồ Hasse tối giản theo định nghĩa.

## 14. Giới hạn khi chuyển sang poset vô hạn

Bài học tập trung vào poset hữu hạn, nơi mọi so sánh chặt đều có thể đi qua hữu hạn cạnh phủ.

Với poset vô hạn, các cạnh phủ không luôn đủ khôi phục toàn bộ thứ tự. Trên \(\mathbb Q\) với thứ tự \(\le\), giữa mọi \(x<y\) có số hữu tỉ \((x+y)/2\). Vì vậy không cặp nào là cặp phủ, dù có rất nhiều cặp so sánh chặt.

Ngược lại, trên \(\mathbb N\), các cạnh \(n\lessdot n+1\) vẫn cho đường hữu hạn từ mỗi \(n\) đến mỗi số tự nhiên lớn hơn nó.

Do đó, không nên áp dụng cách đọc “có đường phủ khi và chỉ khi có thứ tự” cho mọi poset vô hạn mà không kiểm tra thêm điều kiện. Tính hữu hạn là một bảo đảm đủ trong các ví dụ và thuật toán của bài.

## 15. Quy trình đọc hoặc kiểm tra một sơ đồ Hasse

1. Xác định tập đỉnh và ý nghĩa quan hệ thứ tự.
2. Đọc chiều tăng: thông thường từ dưới lên.
3. Ghi nhớ mọi phần tử so sánh được với chính nó dù không có vòng vẽ.
4. Dùng đường đi lên để suy các so sánh bắc cầu.
5. Chỉ kết luận không so sánh được khi không có đường đi lên theo cả hai chiều.
6. Kiểm tra cạnh vẽ có thật là phủ, không có phần tử trung gian.
7. Giữ các đỉnh cô lập và phân biệt giao điểm nét với đỉnh.
8. Với sơ đồ dựng từ dữ liệu, xác nhận quan hệ thật sự là thứ tự bộ phận trước khi rút gọn.

Các bước này giúp tách cấu trúc toán học khỏi những lựa chọn trình bày trên hình.

## 16. Bài tập có lời giải

### Bài 1: Chuỗi ba phần tử

Với \(P=\{1,2,3\}\) theo \(\le\), cần những cạnh phủ nào? Có vẽ cạnh \(1\) đến \(3\) không?

**Lời giải:** các cạnh phủ là \(1\lessdot2\), \(2\lessdot3\). Không vẽ cạnh \(1\) đến \(3\) vì có \(2\) nằm giữa, nhưng vẫn đọc được \(1\le3\) qua đường đi.

### Bài 2: Phủ phụ thuộc miền

Trên \(P=\{1,3\}\) theo thứ tự số học, \(3\) có phủ \(1\) không?

**Lời giải:** có. Không phần tử nào của \(P\) nằm giữa hai số. Số \(2\) không thuộc miền nên không ngăn quan hệ phủ trên \(P\).

### Bài 3: Hình kim cương

Trong sơ đồ \(\mathcal P(\{a,b\})\), vì sao có hai đường từ \(\varnothing\) đến \(\{a,b\}\) mà chỉ có một cặp thứ tự đầu–cuối?

**Lời giải:** quan hệ là tập các cặp, không phải tập các đường có đếm lặp. Hai đường cùng chứng minh cặp \((\varnothing,\{a,b\})\) thuộc quan hệ.

### Bài 4: Không có cạnh

Nếu hai đỉnh không có cạnh trực tiếp, có thể kết luận chúng không so sánh được không?

**Lời giải:** chưa. Có thể tồn tại đường đi lên nhiều cạnh. Chỉ khi không có đường đi lên theo cả hai chiều mới không so sánh được trong sơ đồ hữu hạn.

### Bài 5: Các ước của 6

Dựng các cặp phủ trên \(\{1,2,3,6\}\) theo chia hết.

**Lời giải:** \(1\lessdot2\), \(1\lessdot3\), \(2\lessdot6\), \(3\lessdot6\). Cặp \(1\mid6\) không là phủ vì có \(2\) hoặc \(3\) ở giữa. Sơ đồ có dạng kim cương.

### Bài 6: Tối tiểu và nhỏ nhất

Cho các so sánh chặt \(a\prec c\), \(b\prec c\), với \(a,b\) không so sánh được. Những phần tử tối tiểu là gì? Có phần tử nhỏ nhất không?

**Lời giải:** \(a,b\) đều tối tiểu. Không có phần tử nhỏ nhất vì không phần tử nào trong hai phần tử này nhỏ hơn phần tử còn lại.

### Bài 7: Một đỉnh cô lập

Một poset có phần tử \(z\) không so sánh được với mọi phần tử khác. Có được bỏ \(z\) vì nó không tạo cạnh phủ nào không?

**Lời giải:** không. \(z\) vẫn là phần tử của poset và phải được vẽ như một đỉnh riêng. Các cặp phản xạ cũng được hiểu có mặt.

### Bài 8: Poset vô hạn dày đặc

Tại sao cạnh phủ không khôi phục được thứ tự trên \(\mathbb Q\) theo \(\le\)?

**Lời giải:** giữa mọi \(x<y\) có số hữu tỉ trung gian, nên không cặp nào là phủ. Dù vậy, các cặp \(x<y\) vẫn tồn tại. Giả thiết hữu hạn đã được dùng để bảo đảm phân rã so sánh thành các cạnh phủ.

## 17. Điều cần giữ khi dùng sơ đồ Hasse

Sơ đồ Hasse hữu hạn biểu diễn tập có thứ tự bằng các cạnh phủ, bỏ vòng tự nối và cạnh bắc cầu dư. Quan hệ đầy đủ được đọc bằng bằng nhau hoặc đường đi lên, không chỉ bằng các cạnh trực tiếp.

Hãy giữ rõ miền, chiều thứ tự và định nghĩa phủ. Khi đọc hình, dùng các đỉnh và đường đi thay cho trực giác về khoảng cách, độ cao hoặc giao điểm nét. Những nguyên tắc này giúp sơ đồ trở thành một công cụ lập luận chính xác về bao hàm, chia hết và phụ thuộc giữa các đối tượng.