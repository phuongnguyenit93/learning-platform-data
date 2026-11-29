# Bậc đỉnh, bậc vào, bậc ra và bổ đề bắt tay

## 1. Đếm số liên hệ trực tiếp của một đỉnh

Trong một đồ thị, ta thường cần biết một đỉnh tham gia bao nhiêu cạnh:

- Một thiết bị có bao nhiêu kết nối trực tiếp?
- Một tài khoản theo dõi bao nhiêu tài khoản và được bao nhiêu tài khoản theo dõi?
- Một công việc có bao nhiêu điều kiện tiên quyết trực tiếp?

Đại lượng mô tả số liên hệ đó là **bậc của đỉnh**. Với đồ thị có hướng, cần tách thành **bậc vào** và **bậc ra**.

Bài học thuộc chương **Lý thuyết đồ thị**, sử dụng lập luận đếm hai cách để chứng minh bổ đề bắt tay và các hệ quả. Những kết quả này vừa rèn cách lập luận toán học, vừa cung cấp công cụ kiểm tra mô hình và dữ liệu đồ thị trong khoa học máy tính.

Cần xác định loại đồ thị trước khi đếm: đồ thị có khuyên hoặc cạnh song song có thể có bậc khác số láng giềng phân biệt.

## 2. Bậc trong đồ thị vô hướng đơn

Cho đồ thị vô hướng đơn hữu hạn \(G=(V,E)\), không có khuyên và không có cạnh song song. Tập láng giềng của \(v\) là:

\[
N(v)=\{u\in V:\{u,v\}\in E\}.
\]

**Bậc của \(v\)**, ký hiệu \(\deg(v)\), là số cạnh liên thuộc với \(v\). Trong đồ thị đơn:

\[
\boxed{\deg(v)=|N(v)|.}
\]

Một cạnh nối \(u\) với \(v\) đóng góp 1 vào bậc của \(u\) và 1 vào bậc của \(v\).

- Đỉnh có bậc 0 được gọi là đỉnh cô lập.
- Đỉnh có bậc 1 thường được gọi là đỉnh treo.

Với \(n=|V|\ge1\):

\[
\boxed{0\le\deg(v)\le n-1.}
\]

Giới hạn trên xuất phát từ việc \(v\) có thể nối với tối đa \(n-1\) đỉnh còn lại. Giới hạn này dành cho đồ thị đơn; cạnh song song có thể làm bậc lớn hơn \(n-1\).

## 3. Ví dụ tính bậc từng đỉnh

Xét:

\[
V=\{A,B,C,D,E,F\},
\]

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\},\{D,E\}\}.
\]

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    C --- D
    D --- E
    F
```

Ta có:

| Đỉnh | Các cạnh liên thuộc | Bậc |
|---|---|---:|
| \(A\) | \(AB,AC\) | 2 |
| \(B\) | \(AB,BC\) | 2 |
| \(C\) | \(AC,BC,CD\) | 3 |
| \(D\) | \(CD,DE\) | 2 |
| \(E\) | \(DE\) | 1 |
| \(F\) | Không có | 0 |

Tổng bậc là:

\[
2+2+3+2+1+0=10.
\]

Đồ thị có năm cạnh. Tổng bậc bằng hai lần số cạnh vì mỗi cạnh được tính tại cả hai đầu mút.

## 4. Bổ đề bắt tay cho đồ thị vô hướng

Với đồ thị vô hướng hữu hạn:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Khi có khuyên, dùng quy ước mỗi khuyên đóng góp 2 vào bậc. Cạnh song song được tính riêng từng cạnh.

### Chứng minh cho đồ thị không khuyên

Xét tập các cặp đỉnh–cạnh liên thuộc:

\[
\Omega=\{(v,e):v\in V,\ e\in E,\ v\text{ là đầu mút của }e\}.
\]

Đếm theo đỉnh, đỉnh \(v\) xuất hiện trong \(\deg(v)\) cặp, nên:

\[
|\Omega|=\sum_{v\in V}\deg(v).
\]

Đếm theo cạnh, mỗi cạnh có đúng hai đầu mút khác nhau, nên:

\[
|\Omega|=2|E|.
\]

Hai cách đếm cùng một tập cho đẳng thức cần chứng minh.

### Cách nhìn bao quát cả khuyên

Nếu có khuyên, cặp \((v,e)\) đơn thuần không phân biệt hai đầu mút của khuyên tại cùng một đỉnh. Khi đó hãy đếm **các lần xuất hiện của đầu mút cạnh**: mỗi cạnh có hai đầu mút, kể cả khi hai đầu mút nằm ở cùng đỉnh.

Tổng số lần xuất hiện vẫn là \(2|E|\). Đếm các lần xuất hiện theo đỉnh cho đúng định nghĩa bậc trong đó khuyên được tính hai lần. Nhờ đó công thức vẫn giữ nguyên.

Tên “bắt tay” xuất phát từ mô hình mỗi lần hai người bắt tay đóng góp 1 vào số lần bắt tay của từng người, nên tổng số lượt tham gia bằng hai lần số lần bắt tay.

## 5. Hệ quả chẵn lẻ: số đỉnh bậc lẻ luôn chẵn

Từ bổ đề bắt tay, tổng bậc là số chẵn. Tách các đỉnh thành hai nhóm:

\[
V_{\mathrm{chẵn}}=\{v:\deg(v)\text{ chẵn}\},
\]

\[
V_{\mathrm{lẻ}}=\{v:\deg(v)\text{ lẻ}\}.
\]

Tổng bậc của nhóm chẵn là số chẵn. Do đó tổng bậc của nhóm lẻ cũng phải chẵn. Một tổng gồm các số lẻ là chẵn khi và chỉ khi số số hạng là chẵn, nên:

\[
\boxed{|V_{\mathrm{lẻ}}|\text{ là số chẵn}.}
\]

Ở ví dụ trên, hai đỉnh bậc lẻ là \(C\) và \(E\).

Các kết luận hữu ích:

- Không thể có đúng một đỉnh bậc lẻ trong đồ thị vô hướng hữu hạn.
- Không thể có đúng ba đỉnh bậc lẻ.
- Có thể không có đỉnh bậc lẻ nào.
- Nếu mọi đỉnh đều có bậc lẻ thì số đỉnh phải chẵn.

Hệ quả nói về **số đỉnh bậc lẻ**, không khẳng định mọi đỉnh phải có bậc chẵn.

## 6. Khuyên và cạnh song song làm thay đổi cách đọc bậc

### Cạnh song song

Giả sử có ba cạnh khác nhau cùng nối \(u\) với \(v\). Ba cạnh đó đóng góp 3 vào bậc của mỗi đỉnh, dù \(u\) chỉ có một láng giềng phân biệt là \(v\).

Vì vậy trong mô hình có cạnh song song:

\[
\deg(v)\ne |N(v)|
\]

có thể xảy ra.

### Khuyên

Một khuyên tại \(v\) đóng góp 2 vào \(\deg(v)\), vì có hai đầu mút cùng nằm ở \(v\).

Ví dụ, đồ thị có hai đỉnh \(u,v\), hai cạnh song song nối chúng và một khuyên tại \(u\). Khi đó:

\[
\deg(u)=2+2=4,\qquad\deg(v)=2.
\]

Có ba cạnh, và:

\[
4+2=6=2\cdot3.
\]

Nếu chỉ đếm số cạnh khác nhau chạm vào \(u\) mà tính khuyên một lần, ta sẽ được 3 và làm sai công thức tổng bậc. Bậc được định nghĩa theo số đầu mút tại đỉnh, với quy ước khuyên đóng góp hai.

## 7. Bậc vào và bậc ra trong đồ thị có hướng

Cho đồ thị có hướng hữu hạn \(G=(V,E)\), mỗi cạnh \((u,v)\) đi từ \(u\) đến \(v\).

**Bậc ra** của \(v\) là số cạnh có đỉnh đầu là \(v\):

\[
\boxed{\deg^+(v)=\#\{e\in E:e\text{ đi ra từ }v\}.}
\]

**Bậc vào** của \(v\) là số cạnh có đỉnh cuối là \(v\):

\[
\boxed{\deg^-(v)=\#\{e\in E:e\text{ đi vào }v\}.}
\]

Mỗi cạnh \(u\to v\) đóng góp:

- 1 vào \(\deg^+(u)\).
- 1 vào \(\deg^-(v)\).

Nếu có khuyên \(v\to v\), nó đóng góp 1 vào bậc ra và 1 vào bậc vào của chính \(v\). Nếu có các cạnh song song có hướng, tính riêng từng cạnh.

Một đỉnh có bậc vào 0 chưa chắc cô lập vì vẫn có thể có cạnh đi ra. Tương tự, bậc ra 0 không loại trừ các cạnh đi vào. Đỉnh cô lập khi cả hai bậc đều bằng 0.

## 8. Ví dụ có hướng, bao gồm một khuyên

Cho:

\[
V=\{A,B,C,D\},
\]

\[
E=\{(A,B),(A,C),(B,C),(C,A),(C,D),(D,D)\}.
\]

Ở đây mô hình cho phép khuyên \((D,D)\). Các bậc là:

| Đỉnh | Bậc vào \(\deg^-\) | Bậc ra \(\deg^+\) |
|---|---:|---:|
| \(A\) | 1 | 2 |
| \(B\) | 1 | 1 |
| \(C\) | 2 | 2 |
| \(D\) | 2 | 1 |
| Tổng | 6 | 6 |

Đỉnh \(D\) nhận một cạnh từ \(C\) và một khuyên, nên bậc vào bằng 2. Nó chỉ có một cạnh đi ra là chính khuyên đó, nên bậc ra bằng 1.

Hai cạnh \((A,C)\) và \((C,A)\) khác nhau. Chúng đóng góp theo hai chiều tương ứng, không phải một cạnh vô hướng được ghi hai lần.

## 9. Bổ đề bắt tay cho đồ thị có hướng

Mỗi cạnh có đúng một đầu đi ra và một đầu đi vào. Do đó:

\[
\boxed{\sum_{v\in V}\deg^+(v)=|E|,}
\]

\[
\boxed{\sum_{v\in V}\deg^-(v)=|E|.}
\]

Suy ra:

\[
\boxed{\sum_{v\in V}\deg^+(v)=\sum_{v\in V}\deg^-(v).}
\]

Nếu cộng cả bậc vào lẫn bậc ra:

\[
\sum_{v\in V}\bigl(\deg^+(v)+\deg^-(v)\bigr)=2|E|.
\]

### Cân bằng trên toàn đồ thị khác cân bằng tại từng đỉnh

Tổng bậc vào bằng tổng bậc ra không có nghĩa:

\[
\deg^+(v)=\deg^-(v)
\]

với mọi \(v\). Ví dụ, ở phần trên, \(A\) có bậc ra 2 và bậc vào 1, còn \(D\) có bậc vào 2 và bậc ra 1.

Các chênh lệch bù nhau trên toàn đồ thị:

\[
\boxed{\sum_{v\in V}\bigl(\deg^+(v)-\deg^-(v)\bigr)=0.}
\]

Công thức này thường hữu ích khi diễn giải lượng kết nối đi vào và đi ra, nhưng nó chỉ đếm cạnh, chưa phản ánh một đại lượng luồng nếu mỗi cạnh có tải khác nhau.

## 10. Đọc bậc từ ma trận kề

### Đồ thị vô hướng đơn

Gọi \(M\) là ma trận kề, với \(M_{ij}=1\) nếu có cạnh nối \(v_i,v_j\), và bằng 0 nếu không. Khi không có khuyên:

\[
\boxed{\deg(v_i)=\sum_jM_{ij}.}
\]

Ma trận đối xứng, nên tổng cột cũng bằng bậc tương ứng. Tổng mọi phần tử của ma trận là \(2|E|\).

### Đồ thị có hướng

Dùng quy ước hàng là đỉnh đầu, cột là đỉnh cuối:

\[
M_{ij}=\#\{\text{cạnh từ }v_i\text{ đến }v_j\}.
\]

Khi đó:

\[
\boxed{\deg^+(v_i)=\sum_jM_{ij},}
\]

\[
\boxed{\deg^-(v_i)=\sum_jM_{ji}.}
\]

Tổng hàng là bậc ra, tổng cột là bậc vào. Quy ước hướng của ma trận phải được công bố vì một số nguồn có thể dùng cách đặt chỉ số khác.

Một khuyên có hướng được ghi một lần trên đường chéo, nên được tính một lần trong tổng hàng và một lần trong tổng cột. Với ma trận đồ thị vô hướng có khuyên, cách ghi phần tử đường chéo cần được xác định riêng để công thức tính bậc phù hợp với quy ước khuyên đóng góp 2.

## 11. Bậc trung bình và đồ thị đều

Với đồ thị vô hướng có \(n>0\) đỉnh và \(m\) cạnh, bậc trung bình là:

\[
\boxed{\overline d=\frac1n\sum_{v\in V}\deg(v)=\frac{2m}{n}.}
\]

Nếu \(\delta\) là bậc nhỏ nhất và \(\Delta\) là bậc lớn nhất:

\[
\delta\le\overline d\le\Delta.
\]

Bậc trung bình không nhất thiết là số nguyên hoặc bằng bậc của một đỉnh nào.

Một đồ thị là **\(r\)-đều** nếu mọi đỉnh đều có bậc \(r\). Bổ đề bắt tay cho:

\[
\boxed{nr=2m.}
\]

Do đó \(nr\) phải chẵn. Nếu \(r\) lẻ thì \(n\) phải chẵn. Ví dụ, một đồ thị 3-đều không thể có số đỉnh lẻ.

Điều kiện chẵn lẻ là một điều kiện cần. Đối với đồ thị đơn còn phải có \(0\le r\le n-1\), và khi chứng minh một mô hình cụ thể tồn tại vẫn cần một lập luận phù hợp thay vì chỉ kiểm tra tổng bậc.

## 12. Dãy bậc: điều kiện cần chưa đủ

Danh sách bậc của các đỉnh, thường được sắp không tăng, gọi là **dãy bậc**.

Nếu một dãy \(d_1,\ldots,d_n\) là dãy bậc của một đồ thị vô hướng đơn, cần có:

\[
0\le d_i\le n-1,
\]

và:

\[
\sum_i d_i\text{ chẵn}.
\]

Nhưng hai điều kiện đó chưa đủ.

### Ví dụ không thể thực hiện

Xét dãy:

\[
(3,3,1,1).
\]

Các giá trị đều nằm từ 0 đến 3, tổng bằng 8 là số chẵn. Tuy nhiên, nếu có hai đỉnh bậc 3 trong đồ thị đơn bốn đỉnh, mỗi đỉnh đó phải nối với cả ba đỉnh còn lại.

Vì vậy hai đỉnh còn lại đều phải kề với hai đỉnh bậc 3, nên có bậc ít nhất 2. Điều này mâu thuẫn với hai bậc 1 đã cho.

Vậy không có đồ thị vô hướng đơn nào có dãy bậc \((3,3,1,1)\).

Bổ đề bắt tay có thể bác bỏ nhanh những dãy có tổng lẻ, nhưng không tự giải quyết toàn bộ bài toán xác định một dãy có thể là dãy bậc hay không.

## 13. Những gì bậc không cho biết

Dãy bậc là thông tin tóm tắt, không mô tả đầy đủ đồ thị.

Ví dụ, trên sáu đỉnh:

- Một chu trình đi qua cả sáu đỉnh có mọi đỉnh bậc 2.
- Hai tam giác rời nhau cũng có mọi đỉnh bậc 2.

Hai đồ thị có cùng dãy bậc và cùng số cạnh, nhưng đồ thị thứ nhất liên thông còn đồ thị thứ hai không liên thông.

Tương tự, trong mạng xã hội, số kết nối trực tiếp không tự xác định khoảng cách đến người khác, số nhóm tách biệt hoặc vai trò của một đỉnh trong toàn mạng. Một bài toán cần thông tin cấu trúc nào thì phải phân tích thêm thông tin đó.

## 14. Tính bậc từ danh sách cạnh

Với đồ thị vô hướng, mỗi bản ghi cạnh biểu diễn một cạnh riêng:

```text
for each vertex v:
    degree[v] = 0

for each edge with endpoints u, v:
    degree[u] = degree[u] + 1
    degree[v] = degree[v] + 1
```

Nếu \(u=v\), hai lệnh cùng cập nhật một đỉnh, nên khuyên được tính hai lần như yêu cầu.

Với đồ thị có hướng:

```text
for each vertex v:
    inDegree[v] = 0
    outDegree[v] = 0

for each directed edge u -> v:
    outDegree[u] = outDegree[u] + 1
    inDegree[v] = inDegree[v] + 1
```

Khởi tạo trên toàn bộ \(V\) giữ lại các đỉnh cô lập. Nếu chỉ tạo mục khi gặp một đầu mút trong cạnh, các đỉnh cô lập sẽ bị bỏ sót.

Cả hai cách dùng \(O(|V|+|E|)\) bước nếu truy cập ô bậc theo định danh đỉnh có chi phí hằng số, và lưu \(O(|V|)\) giá trị bậc.

### Tránh tính hai lần vì biểu diễn

Một danh sách kề vô hướng thường lưu cạnh \(\{u,v\}\) tại cả danh sách của \(u\) và của \(v\). Nếu chuyển từng mục đó thành một bản ghi cạnh riêng rồi chạy mã trên, có thể tính mỗi cạnh hai lần.

Cần biết dữ liệu đang lưu “mỗi cạnh một lần” hay “mỗi đầu mút một mục”. Đẳng thức toán học đếm cạnh của mô hình, không đếm tùy ý số dòng dữ liệu.

## 15. Dùng các công thức để kiểm tra dữ liệu

Các kiểm tra nhanh gồm:

- Mọi đầu mút cạnh phải thuộc \(V\).
- Với đồ thị vô hướng, tổng bậc phải bằng hai lần số cạnh, theo đúng chính sách về khuyên và cạnh song song.
- Với đồ thị có hướng, tổng bậc vào và tổng bậc ra đều phải bằng số cạnh.
- Với đồ thị vô hướng đơn, mỗi bậc không vượt \(|V|-1\).
- Số đỉnh bậc lẻ của đồ thị vô hướng phải chẵn.

Các điều kiện này cần thiết nhưng không kiểm tra được mọi lỗi. Chẳng hạn, hai danh sách kề thiếu đối xứng có thể vẫn có tổng độ dài chẵn. Muốn xác minh một biểu diễn vô hướng hợp lệ, còn cần kiểm tra sự tương ứng của từng cạnh ở hai phía.

## 16. Bài tập tự kiểm tra

### Bài 1 — Từ bậc suy ra số cạnh

Một đồ thị vô hướng có các bậc \(3,3,2,2,2,0\). Nếu dữ liệu bậc là đúng, đồ thị có bao nhiêu cạnh?

**Lời giải.** Tổng bậc bằng 12, nên số cạnh bằng \(12/2=6\). Kết luận số cạnh giả sử đây là dãy bậc hợp lệ của mô hình đang xét.

### Bài 2 — Bác bỏ bằng chẵn lẻ

Có thể có đồ thị vô hướng hữu hạn với đúng năm đỉnh bậc lẻ không?

**Lời giải.** Không, vì số đỉnh bậc lẻ phải chẵn.

### Bài 3 — Một khuyên có hướng

Một đỉnh \(v\) có hai cạnh đi vào từ các đỉnh khác, ba cạnh đi ra đến các đỉnh khác và một khuyên. Tìm bậc vào và bậc ra.

**Lời giải.** Khuyên đóng góp 1 vào mỗi loại bậc:

\[
\deg^-(v)=2+1=3,\qquad\deg^+(v)=3+1=4.
\]

### Bài 4 — Đồ thị đều

Một đồ thị vô hướng 4-đều có 10 đỉnh. Nó có bao nhiêu cạnh?

**Lời giải.** Tổng bậc là \(10\cdot4=40\), nên có \(40/2=20\) cạnh.

### Bài 5 — Tổng không phải tại từng đỉnh

Trong một đồ thị có hướng, có thể một đỉnh có bậc vào 1 và bậc ra 4 không, dù tổng bậc vào luôn bằng tổng bậc ra?

**Lời giải.** Có thể. Đẳng thức chỉ yêu cầu hai tổng trên toàn bộ các đỉnh bằng nhau. Chênh lệch tại đỉnh đó phải được bù bởi chênh lệch tại các đỉnh khác.

Bậc đỉnh đếm những lần cạnh tham gia tại một đỉnh. Bổ đề bắt tay đếm lại chính những lần tham gia đó theo phía cạnh. Khi giữ rõ loại đồ thị và quy ước về khuyên, các công thức tổng bậc trở thành công cụ đơn giản nhưng hữu ích cho cả chứng minh và kiểm tra dữ liệu.