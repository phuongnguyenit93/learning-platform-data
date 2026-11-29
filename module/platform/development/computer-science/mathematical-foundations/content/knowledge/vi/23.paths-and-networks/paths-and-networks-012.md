# Phủ đỉnh, ghép cặp và các quan hệ cực tiểu–cực đại

Một hệ thống có thể được nhìn từ hai phía. Nếu mỗi cạnh là một tương tác cần được giám sát, ta muốn chọn ít điểm giám sát nhất sao cho không tương tác nào bị bỏ sót. Nếu mỗi cạnh là một cặp có thể hoạt động đồng thời, ta muốn chọn nhiều cặp nhất sao cho không điểm nào phải tham gia hai cặp cùng lúc.

Hai câu hỏi dẫn đến **phủ đỉnh nhỏ nhất** và **ghép cặp lớn nhất**. Trên đồ thị hai phía, định lý König cho biết hai giá trị tối ưu bằng nhau. Trên đồ thị tổng quát, đẳng thức có thể thất bại, nhưng vẫn còn những bất đẳng thức hữu ích.

Trong chương **Đường đi và mạng**, các khái niệm này nối bài toán đường tăng với lập luận cực tiểu–cực đại. Ta sẽ học cách mô hình hóa, chứng minh tính tối ưu bằng hai chứng cứ đối nhau và nhận biết điều kiện để một định lý được áp dụng đúng.

## 1. Mô hình đồ thị và hai bài toán

Xét đồ thị vô hướng hữu hạn, đơn \(G=(V,E)\). Không có khuyên hoặc cạnh song song. Đặt \(n=|V|\), \(m=|E|\).

### 1.1. Ghép cặp

Một **ghép cặp** là tập cạnh \(M\subseteq E\) sao cho không có hai cạnh nào trong \(M\) chung đầu mút.

- Đỉnh nằm trên một cạnh của \(M\) gọi là đỉnh **đã ghép**.
- Đỉnh không nằm trên cạnh nào của \(M\) gọi là đỉnh **tự do** hoặc chưa ghép.
- Kích thước ghép cặp là số cạnh \(|M|\), không phải số đầu mút.

Ghép cặp lớn nhất là ghép cặp có nhiều cạnh nhất. Ký hiệu:

\[
\nu(G)=\max\{|M|:M\text{ là một ghép cặp của }G\}.
\]

Một ghép cặp có \(k\) cạnh sử dụng đúng \(2k\) đỉnh, nên:

\[
\nu(G)\le\left\lfloor\frac{n}{2}\right\rfloor.
\]

**Ghép cặp hoàn hảo** là ghép cặp phủ mọi đỉnh, do đó có kích thước \(n/2\). Đồ thị có số đỉnh chẵn chưa chắc có ghép cặp hoàn hảo.

### 1.2. Phủ đỉnh

Một **phủ đỉnh** là tập \(C\subseteq V\) sao cho mỗi cạnh của đồ thị có ít nhất một đầu mút thuộc \(C\):

\[
\forall\{u,v\}\in E:\quad u\in C\ \text{hoặc}\ v\in C.
\]

Phủ đỉnh nhỏ nhất là phủ đỉnh có ít đỉnh nhất. Ký hiệu:

\[
\tau(G)=\min\{|C|:C\text{ là một phủ đỉnh của }G\}.
\]

Một đỉnh trong phủ có thể đồng thời phủ nhiều cạnh. Phủ đỉnh không yêu cầu mỗi cạnh có đúng một đầu mút được chọn; có thể chọn cả hai.

### 1.3. Hai mục tiêu khác nhau

| Đặc điểm | Ghép cặp | Phủ đỉnh |
|---|---|---|
| Đối tượng được chọn | Cạnh | Đỉnh |
| Ràng buộc | Mỗi đỉnh thuộc nhiều nhất một cạnh được chọn | Mỗi cạnh có ít nhất một đầu mút được chọn |
| Mục tiêu | Chọn nhiều cạnh nhất | Chọn ít đỉnh nhất |
| Ký hiệu giá trị tối ưu | \(\nu(G)\) | \(\tau(G)\) |

Ví dụ, trong mạng trao đổi tác vụ, ghép cặp biểu diễn các tương tác có thể diễn ra đồng thời nếu mỗi thiết bị chỉ xử lý một tương tác. Phủ đỉnh biểu diễn các thiết bị cần đặt bộ ghi nhận để mỗi tương tác đều được quan sát tại ít nhất một đầu.

## 2. Bất đẳng thức luôn đúng: \(\nu(G)\le\tau(G)\)

Lấy một ghép cặp bất kỳ \(M\) và một phủ đỉnh bất kỳ \(C\).

Mỗi cạnh trong \(M\) phải có ít nhất một đầu mút thuộc \(C\). Vì các cạnh của ghép cặp không chung đầu mút, không một đỉnh trong \(C\) có thể làm nhiệm vụ phủ hai cạnh khác nhau của \(M\).

Vì vậy:

\[
|M|\le|C|.
\]

Lấy ghép cặp lớn nhất và phủ đỉnh nhỏ nhất:

\[
\boxed{\nu(G)\le\tau(G).}
\]

Bất đẳng thức này tạo cơ chế chứng nhận tối ưu rất hữu ích. Nếu ta tìm được một ghép cặp và một phủ đỉnh cùng kích thước \(k\), thì:

\[
k\le\nu(G)\le\tau(G)\le k.
\]

Do đó, cả hai phương án đều tối ưu, và \(\nu(G)=\tau(G)=k\).

Kết luận này đúng trên mọi đồ thị trong phạm vi giả thiết. Điều đặc biệt của đồ thị hai phía là luôn có thể tìm được một cặp phương án đạt cùng kích thước.

## 3. “Cực đại” theo bao hàm khác “lớn nhất” theo kích thước

Một ghép cặp là **cực đại theo bao hàm** nếu không thể thêm một cạnh nào vào nó mà vẫn giữ tính chất ghép cặp.

Một ghép cặp là **lớn nhất** nếu không có ghép cặp nào có nhiều cạnh hơn.

Mọi ghép cặp lớn nhất đều cực đại, nhưng chiều ngược lại sai.

Xét đường đi:

```text
A --- B --- C --- D
```

- \(M_1=\{BC\}\) là cực đại: các cạnh \(AB,CD\) đều chung đầu mút với cạnh đã chọn.
- \(M_2=\{AB,CD\}\) có hai cạnh nên lớn hơn \(M_1\).
- \(M_2\) là ghép cặp lớn nhất, vì đồ thị chỉ có bốn đỉnh.

Tương tự, một phủ đỉnh không thể bỏ bớt đỉnh nào vẫn chưa chắc có kích thước nhỏ nhất. Trên đường đi này, \(\{B,C\}\) là phủ nhỏ nhất kích thước 2; với các đồ thị khác, có thể tồn tại phủ không thể bớt nhưng lớn hơn tối ưu.

Trong bài, “lớn nhất” và “nhỏ nhất” luôn nói về số phần tử. Khi dùng “cực đại theo bao hàm” hoặc “tối thiểu theo bao hàm”, ta sẽ nêu rõ.

## 4. Đường xen kẽ và đường tăng

Một lựa chọn ghép cặp tham lam có thể mắc kẹt dù vẫn còn phương án tốt hơn. Cách sửa là cho phép thay đổi các cạnh đã chọn.

### 4.1. Đường xen kẽ

Với ghép cặp \(M\), một **đường xen kẽ** là đường mà các cạnh lần lượt nằm ngoài \(M\), trong \(M\), ngoài \(M\), trong \(M\), hoặc theo thứ tự ngược lại.

Một **đường tăng** là đường xen kẽ có hai đầu mút tự do. Nó bắt đầu và kết thúc bằng cạnh ngoài \(M\), nên có nhiều hơn đúng một cạnh ngoài \(M\) so với trong \(M\).

### 4.2. Đảo trạng thái cạnh trên đường tăng

Nếu \(P\) là một đường tăng, đặt:

\[
M'=M\triangle E(P),
\]

trong đó \(\triangle\) là phép hiệu đối xứng: bỏ các cạnh đang thuộc \(M\) trên đường và thêm các cạnh trước đó chưa thuộc \(M\).

Sau phép đảo:

- Mỗi đỉnh trong đường vẫn có đúng một cạnh được ghép.
- Hai đầu mút từ tự do chuyển thành đã ghép.
- Các đỉnh ngoài đường không thay đổi.

Vì vậy \(M'\) là ghép cặp và:

\[
|M'|=|M|+1.
\]

Trên đường \(A-B-C-D\) với \(M=\{BC\}\), toàn bộ đường là đường tăng. Đảo trạng thái cho ta \(\{AB,CD\}\).

### 4.3. Định lý Berge

Một ghép cặp là lớn nhất **khi và chỉ khi** không tồn tại đường tăng đối với nó.

Một chiều đã rõ: có đường tăng thì tăng được kích thước, nên chưa tối ưu.

Để thấy chiều ngược lại, giả sử \(M\) chưa lớn nhất và \(M^*\) là một ghép cặp lớn hơn. Xét đồ thị chỉ gồm các cạnh trong \(M\triangle M^*\). Mỗi đỉnh có bậc nhiều nhất hai, nên các thành phần là đường hoặc chu trình có cạnh xen kẽ giữa hai ghép cặp.

Trên chu trình, số cạnh từ hai phía bằng nhau. Vì tổng số cạnh của \(M^*\) lớn hơn, phải có một thành phần đường chứa nhiều hơn một cạnh của \(M^*\) so với \(M\). Hai đầu của đường đó tự do đối với \(M\), nên nó là đường tăng. Mâu thuẫn nếu ta giả sử không có đường tăng. \(\square\)

Định lý đúng cho đồ thị tổng quát. Tuy nhiên, việc tìm đường tăng trên đồ thị có chu trình lẻ cần xử lý tinh tế hơn trường hợp hai phía.

## 5. Đồ thị hai phía và định lý König

Đồ thị là **hai phía** nếu tập đỉnh được chia thành hai tập rời nhau:

\[
V=L\mathbin{\dot\cup}R,
\]

và mỗi cạnh có một đầu ở \(L\), đầu kia ở \(R\). Không có cạnh bên trong cùng một phía.

Mô hình điển hình là người–công việc, tác vụ–máy, sinh viên–đề tài hoặc yêu cầu–tài nguyên. Một cạnh biểu diễn một cặp tương thích.

### Định lý König

Trong mọi đồ thị hai phía hữu hạn:

\[
\boxed{\nu(G)=\tau(G).}
\]

Nói bằng lời: kích thước ghép cặp lớn nhất bằng kích thước phủ đỉnh nhỏ nhất.

Định lý bao gồm cả đồ thị không liên thông và đồ thị có đỉnh cô lập. Nếu không có cạnh, cả hai giá trị đều bằng 0.

Điều kiện hai phía không thể bỏ qua. Trong tam giác \(K_3\):

\[
\nu(K_3)=1,\qquad \tau(K_3)=2.
\]

Ta chỉ chọn được một cạnh không chung đầu mút; muốn phủ cả ba cạnh phải chọn ít nhất hai đỉnh.

## 6. Xây phủ đỉnh nhỏ nhất từ ghép cặp lớn nhất

Đây là một chứng minh có tính xây dựng của định lý König.

Cho một ghép cặp lớn nhất \(M\) của đồ thị hai phía \((L,R,E)\). Ta tìm các đỉnh đạt tới bằng đường xen kẽ bắt đầu từ các đỉnh tự do ở \(L\).

Quy tắc di chuyển:

- Từ \(L\) sang \(R\): chỉ đi qua cạnh **không thuộc** \(M\).
- Từ \(R\) sang \(L\): chỉ đi qua cạnh **thuộc** \(M\).

Gọi \(Z_L\subseteq L\), \(Z_R\subseteq R\) là các đỉnh tới được ở hai phía, bao gồm các đỉnh tự do ban đầu ở \(L\).

Đặt:

\[
\boxed{C=(L\setminus Z_L)\cup Z_R.}
\]

Ta sẽ chứng minh \(C\) là phủ đỉnh và \(|C|=|M|\).

### 6.1. Vì sao \(C\) phủ mọi cạnh?

Một cạnh \(uv\), với \(u\in L\), \(v\in R\), chỉ không được phủ nếu:

\[
u\in Z_L,\qquad v\notin Z_R.
\]

Nhưng trường hợp này không xảy ra:

- Nếu \(uv\notin M\), từ đỉnh đã tới được \(u\) ta có thể đi qua cạnh đó tới \(v\), nên \(v\in Z_R\).
- Nếu \(uv\in M\), đỉnh \(u\) đã ghép nên không là đỉnh xuất phát tự do. Muốn tới \(u\) theo quy tắc, ta phải đi từ đúng đỉnh ghép với nó là \(v\). Vì vậy \(v\) cũng đã tới được.

Suy ra mọi cạnh có ít nhất một đầu trong \(C\).

### 6.2. Vì sao số đỉnh trong \(C\) bằng \(|M|\)?

Không đỉnh nào trong \(Z_R\) có thể tự do. Nếu có, đường xen kẽ từ một đỉnh tự do ở \(L\) tới nó sẽ là đường tăng, trái với tính lớn nhất của \(M\).

Mỗi đỉnh trong \(Z_R\) vì thế có đúng một đỉnh ghép ở \(Z_L\). Ngược lại, mọi đỉnh đã ghép trong \(Z_L\) được tới qua cạnh ghép của nó, nên đỉnh ghép bên phải thuộc \(Z_R\).

Gọi \(U_L\) là tập đỉnh tự do ở \(L\). Ta có sự tương ứng một–một:

\[
Z_R\longleftrightarrow Z_L\setminus U_L.
\]

Do đó:

\[
|Z_L|=|Z_R|+|U_L|.
\]

Suy ra:

\[
\begin{aligned}
|C|
&=|L|-|Z_L|+|Z_R|\\
&=|L|-|U_L|\\
&=|M|.
\end{aligned}
\]

Dòng cuối đúng vì mỗi cạnh ghép dùng đúng một đỉnh đã ghép ở \(L\).

Đã có phủ đỉnh cùng kích thước với ghép cặp lớn nhất. Kết hợp \(\nu(G)\le\tau(G)\), ta được định lý König.

## 7. Ví dụ đầy đủ: tìm ghép cặp và phủ đỉnh

Cho:

\[
L=\{a,b,c,d\},\qquad R=\{1,2,3\},
\]

với danh sách cạnh:

\[
E=\{a1,a2,b2,c2,c3,d3\}.
\]

Ở đây \(a1\) là ký hiệu ngắn cho cạnh \(\{a,1\}\).

### 7.1. Tăng một ghép cặp ban đầu

Giả sử bắt đầu với:

\[
M_0=\{a2,c3\}.
\]

Đường:

\[
b-2-a-1
\]

là đường tăng:

- \(b\) và \(1\) đang tự do.
- \(b2\) nằm ngoài ghép cặp.
- \(2a\) là cạnh đang ghép.
- \(a1\) nằm ngoài ghép cặp.

Đảo trạng thái thu được:

\[
M=\{a1,b2,c3\}.
\]

Có ba cạnh. Vì phía \(R\) chỉ có ba đỉnh nên không ghép cặp nào có hơn ba cạnh. Vậy \(M\) là lớn nhất.

### 7.2. Tìm các đỉnh đạt tới theo đường xen kẽ

Đỉnh tự do duy nhất ở \(L\) là \(d\). Từ đó:

| Bước | Di chuyển | Lý do |
|---|---|---|
| 1 | Bắt đầu tại \(d\) | Đỉnh tự do ở \(L\) |
| 2 | \(d\to3\) | Cạnh \(d3\) chưa ghép |
| 3 | \(3\to c\) | Cạnh \(c3\) đang ghép |
| 4 | \(c\to2\) | Cạnh \(c2\) chưa ghép |
| 5 | \(2\to b\) | Cạnh \(b2\) đang ghép |

Không đi tiếp được tới đỉnh mới. Vì thế:

\[
Z_L=\{b,c,d\},\qquad Z_R=\{2,3\}.
\]

Phủ đỉnh được xây là:

\[
C=(L\setminus Z_L)\cup Z_R=\{a,2,3\}.
\]

Kiểm tra:

- \(a\) phủ các cạnh \(a1,a2\).
- \(2\) phủ \(b2,c2\), đồng thời cũng kề với \(a\).
- \(3\) phủ \(c3,d3\).

Ta có ghép cặp ba cạnh và phủ ba đỉnh, nên:

\[
\nu(G)=\tau(G)=3.
\]

Phủ đỉnh nhỏ nhất không nhất thiết duy nhất. Định lý bảo đảm kích thước tối ưu và một cách xây dựng, không khẳng định chỉ có một lời giải.

## 8. Thuật toán trên đồ thị hai phía

Một thuật toán nền tảng lặp việc tìm đường tăng:

```text
M = tập rỗng

while tìm được đường tăng P đối với M:
    M = M hiệu_đối_xứng tập_cạnh(P)

Z = các đỉnh tới được bằng đường xen kẽ
    xuất phát từ mọi đỉnh tự do trong L

ZL = Z giao L
ZR = Z giao R
C = (L trừ ZL) hợp ZR

trả về M và C
```

Mỗi lần tăng làm \(|M|\) lớn hơn một. Kích thước không vượt \(\min(|L|,|R|)\), nên thuật toán dừng.

Tại thời điểm dừng:

1. Không còn đường tăng, nên \(M\) lớn nhất theo định lý Berge.
2. Công thức đường xen kẽ tạo ra phủ \(C\) cùng kích thước.
3. Cặp \((M,C)\) là chứng nhận tối ưu.

Nếu mỗi lần tìm đường tăng bằng BFS hoặc DFS tốn \(O(n+m)\), cách cơ bản có cận:

\[
O\bigl(\min(|L|,|R|)(n+m)\bigr).
\]

Sau khi có ghép cặp lớn nhất, việc tìm \(Z_L,Z_R\) và tạo phủ chỉ cần thêm \(O(n+m)\). Các thuật toán chuyên biệt như Hopcroft–Karp cải thiện bước tìm ghép cặp bằng cách xử lý nhiều đường tăng ngắn nhất trong một giai đoạn.

Trên đồ thị tổng quát, chu trình lẻ gây trở ngại cho cách tìm kiếm xen kẽ đơn giản. Không nên lấy nguyên thuật toán hai phía rồi giả định nó giải đúng mọi đồ thị.

## 9. Góc nhìn luồng cực đại – lát cắt cực tiểu

Định lý König cũng có thể được hiểu như một hệ quả của đối ngẫu luồng–lát cắt.

Với đồ thị hai phía \((L,R,E)\), tạo nguồn \(s\), đích \(t\):

- Cung \(s\to u\) dung lượng 1 với mỗi \(u\in L\).
- Cung \(u\to v\) dung lượng \(B=n+1\) với mỗi cạnh \(uv\in E\).
- Cung \(v\to t\) dung lượng 1 với mỗi \(v\in R\).

### 9.1. Luồng nguyên tương ứng với ghép cặp

Mỗi đơn vị luồng đi theo một đường \(s\to u\to v\to t\), tức chọn cạnh \(uv\). Cung từ nguồn và cung tới đích có dung lượng 1 nên mỗi đỉnh chỉ tham gia nhiều nhất một cạnh được chọn.

Vì dung lượng nguyên, có luồng cực đại nguyên. Giá trị luồng cực đại do đó bằng \(\nu(G)\). Mặc dù cung giữa hai phía có dung lượng lớn, các giới hạn ở hai đầu vẫn ngăn nó mang hơn một đơn vị trong một luồng khả thi.

### 9.2. Lát cắt nhỏ nhất tương ứng với phủ đỉnh

Có một lát cắt dung lượng \(|L|\), bằng cách cắt toàn bộ các cung rời nguồn. Do \(B>|L|\), một lát cắt nhỏ nhất không cắt bất kỳ cung \(u\to v\) nào có dung lượng \(B\).

Gọi \(S\) là phía chứa nguồn trong một lát cắt nhỏ nhất. Các cung bị cắt chỉ là:

- \(s\to u\) với \(u\in L\setminus S\).
- \(v\to t\) với \(v\in R\cap S\).

Chọn:

\[
C=(L\setminus S)\cup(R\cap S).
\]

Nếu một cạnh gốc \(uv\) không được phủ, ta sẽ có \(u\in S\), \(v\notin S\), khiến cung dung lượng \(B\) băng qua lát cắt. Điều đó không thể xảy ra. Vậy \(C\) là phủ đỉnh, có kích thước bằng dung lượng lát cắt.

Ngược lại, mọi phủ đỉnh \(C\) tạo được lát cắt có phía nguồn:

\[
S=\{s\}\cup(L\setminus C)\cup(R\cap C),
\]

và dung lượng đúng bằng \(|C|\). Không cung giữa hai phía bị cắt vì \(C\) phủ mọi cạnh.

Định lý luồng cực đại – lát cắt cực tiểu vì vậy cho:

\[
\nu(G)=\tau(G).
\]

Hai cách chứng minh phản ánh cùng một cơ chế: đường tăng cải thiện phương án, còn vùng tới được khi không thể tăng nữa xác định một chứng nhận đối ngẫu.

## 10. Những quan hệ cực tiểu–cực đại liên quan

### 10.1. Phủ đỉnh và tập độc lập

Một **tập độc lập** là tập đỉnh không chứa hai đầu của bất kỳ cạnh nào. Đặt \(\alpha(G)\) là kích thước tập độc lập lớn nhất.

Ta có:

\[
C\text{ là phủ đỉnh}
\iff
V\setminus C\text{ là tập độc lập}.
\]

Thật vậy, nếu hai đỉnh ngoài \(C\) nối với nhau thì cạnh giữa chúng không được phủ. Chiều ngược lại cũng trực tiếp từ cùng lập luận.

Do lấy phần bù biến kích thước \(|C|\) thành \(n-|C|\), trên **mọi** đồ thị:

\[
\boxed{\alpha(G)+\tau(G)=n.}
\]

Riêng trên đồ thị hai phía, dùng König:

\[
\boxed{\alpha(G)=n-\nu(G).}
\]

Trong ví dụ bảy đỉnh, \(C=\{a,2,3\}\) có phần bù \(\{b,c,d,1\}\), là tập độc lập lớn nhất kích thước 4.

### 10.2. Ghép cặp và phủ cạnh

**Phủ cạnh** là một tập cạnh sao cho mỗi đỉnh thuộc ít nhất một cạnh được chọn. Nó khác phủ đỉnh cả về đối tượng được chọn lẫn đối tượng cần phủ.

Nếu đồ thị có đỉnh cô lập, không tồn tại phủ cạnh. Khi không có đỉnh cô lập, gọi \(\rho(G)\) là kích thước phủ cạnh nhỏ nhất. Khi đó:

\[
\boxed{\nu(G)+\rho(G)=n.}
\]

Quan hệ này đúng cả trên đồ thị không hai phía.

**Xây cận trên.** Bắt đầu từ ghép cặp lớn nhất \(M\). Với mỗi đỉnh chưa ghép, thêm một cạnh kề nó. Hai đỉnh chưa ghép không thể kề nhau, vì khi đó có thể thêm cạnh giữa chúng để tăng ghép cặp. Vì thế mỗi cạnh bổ sung phủ một đỉnh chưa ghép và nối tới một đỉnh đã ghép.

Có \(n-2|M|\) đỉnh chưa ghép, nên thu được phủ cạnh với:

\[
|M|+(n-2|M|)=n-|M|
\]

cạnh. Suy ra \(\rho(G)\le n-\nu(G)\).

**Xây cận dưới.** Lấy một phủ cạnh \(F\). Đồ thị \((V,F)\) không có đỉnh cô lập. Nếu nó có \(q\) thành phần liên thông, chọn một cạnh từ mỗi thành phần sẽ tạo ghép cặp kích thước \(q\), nên \(\nu(G)\ge q\).

Mỗi thành phần liên thông có ít nhất số đỉnh của nó trừ một cạnh, nên \(|F|\ge n-q\). Suy ra \(q\ge n-|F|\), rồi \(\nu(G)\ge n-|F|\). Vậy mọi phủ cạnh thỏa \(|F|\ge n-\nu(G)\), chứng minh đẳng thức.

### 10.3. Điều kiện Hall cho việc ghép toàn bộ một phía

Trong đồ thị hai phía, gọi \(N(S)\) là tập hàng xóm của \(S\subseteq L\) ở phía \(R\).

**Định lý Hall** nói rằng tồn tại ghép cặp ghép mọi đỉnh của \(L\) khi và chỉ khi:

\[
\forall S\subseteq L:\quad |N(S)|\ge|S|.
\]

Điều kiện cần dễ thấy: các đỉnh trong \(S\) phải được ghép với các hàng xóm phân biệt.

Có thể dùng König để thấy điều kiện đủ. Nếu không ghép được hết \(L\), thì \(\nu(G)<|L|\). Theo König có phủ \(C\) với \(|C|<|L|\). Viết \(C_L=C\cap L\), \(C_R=C\cap R\), rồi đặt \(S=L\setminus C_L\).

Mọi hàng xóm của \(S\) phải thuộc \(C_R\), nếu không cạnh tương ứng không được phủ. Vì vậy:

\[
|N(S)|\le|C_R|<|L|-|C_L|=|S|,
\]

trái điều kiện Hall. Đây là ví dụ một định lý cực tiểu–cực đại tạo ra điều kiện khả thi cho bài toán phân công.

## 11. Trên đồ thị tổng quát: mất đẳng thức nhưng còn cận hữu ích

Ta đã biết tam giác làm thất bại đẳng thức König. Tuy nhiên, với mọi đồ thị đơn hữu hạn:

\[
\boxed{\nu(G)\le\tau(G)\le2\nu(G).}
\]

Cận dưới đã được chứng minh. Với cận trên, lấy một ghép cặp lớn nhất và chọn tất cả đầu mút của nó. Tập này có \(2\nu(G)\) đỉnh và phủ mọi cạnh: nếu tồn tại cạnh có cả hai đầu chưa ghép, có thể thêm nó vào ghép cặp, mâu thuẫn.

Lập luận phủ này thực ra chỉ cần một ghép cặp cực đại theo bao hàm, không cần lớn nhất. Vì vậy có một thuật toán gần đúng đơn giản cho phủ đỉnh nhỏ nhất:

1. Xây một ghép cặp cực đại bằng cách lần lượt chọn cạnh chưa xung đột.
2. Trả về toàn bộ đầu mút của các cạnh đã chọn.

Nếu ghép cặp nhận được là \(M\), phủ trả về có kích thước \(2|M|\). Vì mọi phủ tối ưu có ít nhất \(|M|\) đỉnh:

\[
|C|=2|M|\le2\tau(G).
\]

Đây là bảo đảm hệ số 2, không phải lời khẳng định rằng phương án trả về luôn tối ưu. Trên đồ thị hai phía, định lý König cho phép tìm lời giải chính xác bằng cấu trúc đường xen kẽ thay vì chỉ lấy mọi đầu mút.

## 12. Phạm vi mô hình và các lỗi thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Ghép cặp có ba cạnh thì kích thước bằng sáu.” | Kích thước đếm cạnh; sáu là số đỉnh đã ghép. |
| “Không thêm được cạnh nào nghĩa là đã lớn nhất.” | Đó mới là cực đại theo bao hàm. Có thể cần đảo cạnh trên đường tăng. |
| “Phủ đỉnh phải chọn một đầu của mỗi cạnh, không được chọn cả hai.” | Chỉ yêu cầu ít nhất một đầu; chọn cả hai vẫn hợp lệ. |
| “König áp dụng cho mọi mạng vô hướng.” | Đẳng thức ghép cặp–phủ đỉnh cần giả thiết hai phía. Tam giác là phản ví dụ. |
| “Phủ cạnh và phủ đỉnh là cùng một bài toán.” | Phủ cạnh chọn cạnh để phủ đỉnh; phủ đỉnh chọn đỉnh để phủ cạnh. |
| “Chỉ cần tìm kiếm xen kẽ từ một đỉnh tự do.” | Để xây phủ bằng công thức trên, phải bắt đầu từ mọi đỉnh tự do ở \(L\). |
| “Nếu không có đỉnh tự do ở \(L\), công thức không dùng được.” | Khi đó \(Z_L=Z_R=\varnothing\), nên \(C=L\), cùng kích thước với ghép cặp ghép hết \(L\). |

Nếu đỉnh mang chi phí khác nhau, bài toán trở thành phủ đỉnh trọng số nhỏ nhất. Không thể thay trực tiếp số lượng bằng chi phí trong đẳng thức với ghép cặp có nhiều cạnh nhất. Chỉ một cạnh nối hai đỉnh đều có chi phí 10 đã cho chi phí phủ bằng 10 trong khi kích thước ghép cặp bằng 1.

Trên đồ thị hai phía, phủ đỉnh với chi phí không âm vẫn có thể mô hình hóa bằng lát cắt: thay dung lượng \(s\to u\) bằng chi phí của \(u\), dung lượng \(v\to t\) bằng chi phí của \(v\), và chọn dung lượng các cung giữa hai phía lớn hơn tổng mọi chi phí. Khi đó tối ưu hóa tổng chi phí cần được phân biệt với tối ưu hóa số cạnh ghép.

Nếu mỗi tác vụ có thể nhận nhiều máy hoặc mỗi máy nhận nhiều tác vụ, ghép cặp thông thường có thể chưa đủ. Ta cần mô hình dung lượng hoặc ghép cặp có hạn mức phù hợp với yêu cầu đó.

## 13. Bài tập tự kiểm tra

### Bài 1: Chứng nhận tối ưu trên đường đi

Cho đường \(A-B-C-D-E\).

1. Tìm một ghép cặp lớn nhất.
2. Tìm một phủ đỉnh nhỏ nhất.
3. Tìm một tập độc lập lớn nhất.

**Gợi ý đối chiếu:** Có thể chọn ghép cặp \(\{AB,CD\}\) và phủ \(\{B,D\}\), đều kích thước 2. Tập \(\{A,C,E\}\) độc lập kích thước 3, đúng với \(\alpha+\tau=5\).

### Bài 2: Ngôi sao và ba loại phủ

Cho ngôi sao có tâm \(x\), bốn lá \(a,b,c,d\).

**Gợi ý đối chiếu:** Ghép cặp lớn nhất có một cạnh. Phủ đỉnh nhỏ nhất là \(\{x\}\). Phủ cạnh nhỏ nhất phải chọn cả bốn cạnh vì mỗi lá chỉ kề một cạnh. Vì vậy \(\nu=1\), \(\tau=1\), \(\rho=4\), và \(\nu+\rho=5\).

### Bài 3: Phản ví dụ ngoài hai phía

Tính \(\nu\), \(\tau\), \(\alpha\) trên chu trình năm đỉnh.

**Gợi ý đối chiếu:** \(\nu=2\), \(\tau=3\), \(\alpha=2\). Đẳng thức König không đúng, nhưng \(\nu\le\tau\le2\nu\) và \(\alpha+\tau=5\) vẫn đúng.

### Bài 4: Phát hiện thiếu tài nguyên

Có ba tác vụ \(p,q,r\), nhưng cả ba chỉ chạy được trên hai máy \(u,v\). Mỗi máy nhận tối đa một tác vụ.

**Gợi ý đối chiếu:** Chọn \(S=\{p,q,r\}\), ta có \(|N(S)|=2<3=|S|\). Điều kiện Hall thất bại, nên không thể phân công đủ ba tác vụ. Hai máy cũng tạo phủ đỉnh kích thước 2, xác nhận mọi ghép cặp có nhiều nhất hai cạnh.

### Bài 5: Vì sao phủ cạnh cần điều kiện?

Một đồ thị có một đỉnh cô lập và một tam giác. Có thể áp dụng trực tiếp \(\nu+\rho=n\) không?

**Gợi ý đối chiếu:** Không. Đỉnh cô lập không thuộc cạnh nào, nên không tồn tại phủ cạnh của toàn đồ thị. Phải kiểm tra điều kiện không có đỉnh cô lập trước khi dùng công thức.

## 14. Những điều cần nắm vững

Ghép cặp chọn các cạnh không xung đột để cực đại hóa số cặp; phủ đỉnh chọn các đầu mút để cực tiểu hóa số điểm phủ mọi cạnh. Mọi ghép cặp đều có kích thước không lớn hơn mọi phủ đỉnh. Hai phương án đạt cùng kích thước lập tức chứng minh nhau tối ưu.

Trên đồ thị hai phía, định lý König bảo đảm luôn đạt được sự cân bằng đó. Đường tăng giúp tìm ghép cặp lớn nhất; tìm kiếm xen kẽ từ các đỉnh tự do giúp chuyển nó thành phủ nhỏ nhất. Góc nhìn luồng–lát cắt giải thích cùng quan hệ qua một mô hình tối ưu khác.

Các đẳng thức liên quan phải đi kèm đúng giả thiết: \(\alpha+\tau=n\) đúng cho mọi đồ thị đang xét, \(\nu+\rho=n\) yêu cầu không có đỉnh cô lập, còn \(\nu=\tau\) được bảo đảm khi đồ thị hai phía. Giữ rõ điều kiện và đối tượng được đếm là nền tảng để vận dụng các quan hệ cực tiểu–cực đại một cách chính xác.