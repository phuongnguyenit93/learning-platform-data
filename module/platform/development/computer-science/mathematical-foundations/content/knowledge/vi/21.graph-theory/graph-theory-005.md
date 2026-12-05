# Đồ thị con, đồ thị cảm sinh và đồ thị bù

Khi phân tích một mạng lưới lớn, ta thường chỉ quan tâm đến một nhóm đỉnh hoặc một nhóm cạnh. Chẳng hạn, trong mạng xã hội, ta có thể xem riêng các tài khoản thuộc một cộng đồng; trong mạng máy tính, ta có thể giữ lại các máy chủ và những kết nối giữa chúng; trong bài toán lập lịch, ta có thể xét một tập công việc cùng các quan hệ xung đột. **Đồ thị con** mô tả việc lấy một phần của đồ thị ban đầu. **Đồ thị con cảm sinh** giữ lại toàn bộ cạnh vốn có giữa các đỉnh được chọn. **Đồ thị bù** mô tả các cặp đỉnh chưa được nối cạnh trong đồ thị ban đầu.

Ba khái niệm này giúp chia nhỏ cấu trúc, so sánh quan hệ kết nối và chuyển đổi giữa bài toán về cạnh tồn tại với bài toán về cạnh không tồn tại. Chúng thường xuất hiện trong tìm kiếm đồ thị, phân tích cụm, bài toán clique, tập độc lập và mô hình hóa mạng.

## 1. Đồ thị và ký hiệu

Trong bài học này, nếu không nói khác, ta xét **đồ thị đơn vô hướng**:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh.
- \(E\) là tập cạnh; mỗi cạnh là một cặp không thứ tự gồm hai đỉnh phân biệt.
- Không có khuyên (cạnh nối một đỉnh với chính nó) và không có nhiều cạnh song song giữa cùng một cặp đỉnh.

Ta viết cạnh nối \(u\) và \(v\) là \(uv\) hoặc \(\{u,v\}\). Vì đồ thị vô hướng nên \(uv=vu\).

Ví dụ:

\[
V=\{a,b,c,d\},\qquad
E=\{\{a,b\},\{a,c\},\{b,c\},\{c,d\}\}.
\]

Đồ thị này có bốn đỉnh và bốn cạnh. Các đỉnh \(a,b,c\) tạo thành một tam giác; đỉnh \(d\) chỉ nối với \(c\).

Ký hiệu:

- \(V(G)\): tập đỉnh của \(G\).
- \(E(G)\): tập cạnh của \(G\).
- \(|V(G)|=n\): số đỉnh.
- \(|E(G)|=m\): số cạnh.
- \(\deg_G(v)\): bậc của đỉnh \(v\), tức số cạnh kề với \(v\).

## 2. Đồ thị con

Cho đồ thị \(G=(V,E)\). Đồ thị \(H=(V_H,E_H)\) được gọi là **đồ thị con** của \(G\), ký hiệu:

\[
H\subseteq G,
\]

nếu:

\[
V_H\subseteq V
\]

và:

\[
E_H\subseteq E,
\]

đồng thời mỗi cạnh trong \(E_H\) có cả hai đầu mút thuộc \(V_H\).

Nói cách khác, ta chọn một số đỉnh của \(G\), rồi chọn một số cạnh của \(G\) mà hai đầu mút đều nằm trong tập đỉnh đã chọn.

### 2.1. Ví dụ

Với đồ thị:

\[
V=\{a,b,c,d\},\quad
E=\{ab,ac,bc,cd\},
\]

chọn:

\[
V_H=\{a,b,c\},\qquad E_H=\{ab,ac\}.
\]

Khi đó:

\[
H=(\{a,b,c\},\{ab,ac\})
\]

là một đồ thị con của \(G\). Cạnh \(bc\) vốn có trong \(G\) nhưng không được chọn vào \(H\), điều này hoàn toàn hợp lệ đối với một đồ thị con thông thường.

Ta cũng có thể chọn:

\[
V_K=\{a,d\},\qquad E_K=\varnothing.
\]

Đồ thị \(K\) gồm hai đỉnh cô lập và vẫn là đồ thị con của \(G\).

### 2.2. Đồ thị con khung

Nếu đồ thị con giữ nguyên toàn bộ tập đỉnh:

\[
V_H=V(G),
\]

thì \(H\) được gọi là **đồ thị con khung** (spanning subgraph) của \(G\). Khi đó chỉ có thể loại bớt cạnh:

\[
E_H\subseteq E(G).
\]

Ví dụ, bỏ cạnh \(ac\) khỏi đồ thị \(G\) nhưng giữ lại cả bốn đỉnh sẽ tạo ra một đồ thị con khung.

Đồ thị con khung thường được dùng khi tìm cây khung, cây khung nhỏ nhất hoặc một mạng kết nối đủ để giữ tính liên thông.

## 3. Đồ thị con cảm sinh theo tập đỉnh

Cho \(S\subseteq V(G)\). **Đồ thị con cảm sinh bởi \(S\)**, ký hiệu \(G[S]\), là đồ thị có:

\[
V(G[S])=S
\]

và tập cạnh:

\[
\boxed{
E(G[S])=\{uv\in E(G)\mid u\in S,\ v\in S\}.
}
\]

Nghĩa là sau khi chọn tập đỉnh \(S\), ta giữ lại **tất cả** các cạnh của \(G\) có cả hai đầu mút nằm trong \(S\).

Đây là điểm khác biệt quan trọng so với đồ thị con thông thường: với cùng một tập đỉnh \(S\), đồ thị con cảm sinh được xác định duy nhất; ta không được tùy ý bỏ một cạnh vốn có giữa hai đỉnh trong \(S\).

### 3.1. Ví dụ

Xét lại:

\[
V=\{a,b,c,d\},\quad E=\{ab,ac,bc,cd\}.
\]

Chọn:

\[
S=\{a,b,c\}.
\]

Các cạnh có cả hai đầu mút thuộc \(S\) là \(ab,ac,bc\), vì vậy:

\[
G[S]=(\{a,b,c\},\{ab,ac,bc\}).
\]

Đồ thị cảm sinh là tam giác. Đồ thị con \(H\) ở phần trước chỉ có cạnh \(ab,ac\), nên \(H\) là đồ thị con của \(G\) nhưng không phải đồ thị con cảm sinh bởi \(\{a,b,c\}\).

### 3.2. Ví dụ chọn tập đỉnh khác

Nếu:

\[
T=\{a,c,d\},
\]

thì các cạnh có cả hai đầu mút trong \(T\) là \(ac\) và \(cd\). Do đó:

\[
G[T]=(\{a,c,d\},\{ac,cd\}),
\]

là một đường đi gồm ba đỉnh theo thứ tự \(a-c-d\).

## 4. Đồ thị con cảm sinh theo tập cạnh

Ngoài cách chọn đỉnh, ta có thể bắt đầu từ một tập cạnh \(F\subseteq E(G)\). Đồ thị con cảm sinh bởi \(F\) theo cạnh (edge-induced subgraph) thường được định nghĩa là:

\[
G[F]=(V_F,F),
\]

trong đó \(V_F\) là tập tất cả đầu mút của các cạnh thuộc \(F\).

Ví dụ, nếu:

\[
F=\{ab,cd\},
\]

thì đồ thị con cảm sinh theo cạnh gồm hai cạnh rời nhau \(ab\) và \(cd\), với tập đỉnh:

\[
V_F=\{a,b,c,d\}.
\]

Một số tài liệu cho phép bổ sung các đỉnh cô lập vào đồ thị con cảm sinh theo cạnh; vì quy ước có thể khác nhau, khi sử dụng cần nêu rõ định nghĩa. Trong bài học này, \(V_F\) chỉ gồm các đầu mút của các cạnh trong \(F\).

## 5. So sánh đồ thị con và đồ thị con cảm sinh

| Đặc điểm | Đồ thị con thông thường | Đồ thị con cảm sinh theo đỉnh |
|---|---|---|
| Tập đỉnh | Chọn một tập con của \(V(G)\) | Chọn một tập con \(S\) của \(V(G)\) |
| Tập cạnh | Chọn tùy ý các cạnh có sẵn giữa các đỉnh đã chọn | Giữ tất cả cạnh có cả hai đầu mút trong \(S\) |
| Có thể bỏ một cạnh giữa hai đỉnh đã chọn? | Có | Không |
| Xác định duy nhất từ tập đỉnh? | Không | Có |
| Ký hiệu thường dùng | \(H\subseteq G\) | \(G[S]\) |

Mọi đồ thị con cảm sinh theo tập đỉnh đều là đồ thị con thông thường. Chiều ngược lại không đúng.

Ví dụ, với \(S=\{a,b,c\}\), đồ thị có cạnh \(ab,ac\) là đồ thị con thông thường của \(G\), nhưng không phải \(G[S]\) vì đã bỏ cạnh \(bc\) vốn tồn tại.

## 6. Đồ thị bù

Cho đồ thị đơn vô hướng \(G=(V,E)\). **Đồ thị bù** của \(G\), ký hiệu \(\overline G\) hoặc \(G^c\), là đồ thị có cùng tập đỉnh:

\[
V(\overline G)=V(G)=V,
\]

và hai đỉnh phân biệt được nối cạnh trong \(\overline G\) khi và chỉ khi chúng không được nối cạnh trong \(G\).

Tập cạnh của đồ thị bù là:

\[
\boxed{
E(\overline G)=
\{\{u,v\}\mid u,v\in V,\ u\ne v,\ \{u,v\}\notin E(G)\}.
}
\]

Nếu ký hiệu \(\binom V2\) là tập tất cả các cặp đỉnh phân biệt không thứ tự, ta có:

\[
\boxed{E(\overline G)=\binom V2\setminus E(G)}.
\]

Đồ thị bù giữ nguyên các đỉnh và đảo trạng thái tồn tại/không tồn tại của mọi cạnh có thể có.

### 6.1. Ví dụ

Với:

\[
V=\{a,b,c,d\},
\]

tập tất cả các cạnh có thể có là:

\[
\binom V2=\{ab,ac,ad,bc,bd,cd\}.
\]

Đồ thị ban đầu có:

\[
E(G)=\{ab,ac,bc,cd\}.
\]

Vì vậy:

\[
E(\overline G)=\{ad,bd\}.
\]

Đồ thị bù có cùng bốn đỉnh, chỉ gồm hai cạnh \(ad\) và \(bd\). Đỉnh \(c\) trở thành đỉnh cô lập trong đồ thị bù.

### 6.2. Đồ thị rỗng và đồ thị đầy đủ

- Đồ thị rỗng \(N_n\) có \(n\) đỉnh và không có cạnh.
- Đồ thị đầy đủ \(K_n\) có một cạnh giữa mọi cặp đỉnh phân biệt.

Hai loại đồ thị này là bù của nhau:

\[
\overline{N_n}=K_n,\qquad
\overline{K_n}=N_n.
\]

Đồ thị đầy đủ có:

\[
|E(K_n)|=\binom n2=\frac{n(n-1)}2.
\]

## 7. Các tính chất của đồ thị bù

### 7.1. Bù hai lần trở về đồ thị ban đầu

Vì đồ thị bù đảo trạng thái của từng cặp đỉnh, lấy bù lần thứ hai sẽ khôi phục chính xác tập cạnh ban đầu:

\[
\boxed{\overline{\overline G}=G}.
\]

Tập đỉnh không thay đổi ở cả hai lần.

### 7.2. Công thức số cạnh

Với đồ thị đơn vô hướng có \(n\) đỉnh, có tất cả \(\binom n2\) cặp đỉnh phân biệt. Mỗi cặp thuộc đúng một trong hai tập cạnh \(E(G)\) hoặc \(E(\overline G)\). Vì vậy:

\[
|E(G)|+|E(\overline G)|=\binom n2.
\]

Suy ra:

\[
\boxed{
|E(\overline G)|=\frac{n(n-1)}2-|E(G)|.
}
\]

### 7.3. Quan hệ giữa bậc đỉnh và đồ thị bù

Với mỗi đỉnh \(v\), trong \(n-1\) đỉnh còn lại, mỗi đỉnh khác \(v\) hoặc kề với \(v\) trong \(G\), hoặc kề với \(v\) trong \(\overline G\), nhưng không thể thuộc cả hai. Do đó:

\[
\boxed{\deg_G(v)+\deg_{\overline G}(v)=n-1}.
\]

Hay:

\[
\deg_{\overline G}(v)=n-1-\deg_G(v).
\]

Ví dụ, nếu \(G\) có 6 đỉnh và \(\deg_G(v)=4\), thì \(\deg_{\overline G}(v)=1\).

### 7.4. Liên hệ với đồ thị cảm sinh

Với \(S\subseteq V(G)\), đồ thị bù của đồ thị cảm sinh trên \(S\) bằng đồ thị cảm sinh trên \(S\) của đồ thị bù:

\[
\boxed{\overline{G[S]}=\overline G[S]}.
\]

Hai vế đều có tập đỉnh \(S\). Một cặp đỉnh thuộc \(S\) là cạnh ở một vế khi và chỉ khi nó không phải cạnh của \(G\), nên cũng là cạnh ở vế còn lại.

## 8. Đồ thị con cảm sinh và đồ thị bù qua ví dụ chung

Với đồ thị:

\[
G=(\{a,b,c,d\},\{ab,ac,bc,cd\}),
\]

ta có:

- Đồ thị cảm sinh trên \(\{a,b,c\}\) là tam giác \(K_3\).
- Đồ thị cảm sinh trên \(\{a,c,d\}\) là đường đi \(a-c-d\).
- Đồ thị bù có các cạnh \(ad,bd\).
- Đồ thị cảm sinh của đồ thị bù trên \(\{a,b,d\}\) có các cạnh \(ad,bd\), cũng là đường đi \(a-d-b\).

Ví dụ này minh họa hai thao tác khác nhau:

1. Chọn đỉnh để giới hạn miền đang xét, sau đó giữ lại mọi cạnh có sẵn giữa chúng.
2. Giữ nguyên toàn bộ đỉnh và thay tập cạnh bằng các cặp trước đó chưa có cạnh.

## 9. Clique và tập độc lập

Một **clique** là tập đỉnh mà mọi cặp đỉnh phân biệt đều kề nhau. Một **tập độc lập** là tập đỉnh mà không có hai đỉnh nào trong tập được nối bởi cạnh.

Đồ thị bù biến hai khái niệm này thành nhau:

\[
\boxed{
S\text{ là clique trong }G
\iff
S\text{ là tập độc lập trong }\overline G.
}
\]

Tương tự:

\[
S\text{ là tập độc lập trong }G
\iff
S\text{ là clique trong }\overline G.
\]

Lý do là mọi cặp đỉnh có cạnh trong \(G\) chính là các cặp không có cạnh trong \(\overline G\).

Đây là một phép chuyển đổi hữu ích trong thuật toán: một thuật toán tìm clique có thể được áp dụng để tìm tập độc lập trên đồ thị bù, hoặc ngược lại.

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Phân tích một nhóm đỉnh

Trong mạng xã hội, chọn một nhóm tài khoản \(S\) và xét đồ thị cảm sinh \(G[S]\) giúp ta biết đầy đủ quan hệ kết nối bên trong nhóm. Các cạnh nối từ nhóm ra ngoài bị loại bỏ vì một đầu mút không thuộc \(S\).

Điều này hữu ích khi đo mật độ kết nối, tìm cộng đồng hoặc kiểm tra liệu nhóm có tạo thành clique hay không.

### 10.2. Phân tích quan hệ chưa tồn tại

Đồ thị bù mô tả các cặp đỉnh chưa có kết nối trong mạng ban đầu. Ví dụ:

- Trong mạng tương thích, cạnh của đồ thị gốc biểu thị hai thành phần tương thích; cạnh của đồ thị bù biểu thị cặp không tương thích.
- Trong bài toán xung đột, cạnh của đồ thị gốc biểu thị hai công việc không thể thực hiện đồng thời; đồ thị bù biểu thị các cặp không có xung đột trực tiếp.
- Trong bài toán clique/tập độc lập, đồ thị bù giúp đổi một dạng ràng buộc thành dạng còn lại.

Khi diễn giải đồ thị bù, cần nói rõ ý nghĩa của cạnh trong mô hình. “Không có cạnh” chỉ biểu thị không có quan hệ được mô hình hóa, không tự động có nghĩa là quan hệ ngược lại đã được xác nhận trong thế giới thực.

### 10.3. Tiền xử lý dữ liệu đồ thị

Nếu cần xét nhiều nhóm đỉnh, có thể xây dựng đồ thị con cảm sinh tương ứng thay vì xử lý toàn bộ đồ thị. Với biểu diễn ma trận kề, đồ thị con cảm sinh trên \(S\) được lấy bằng cách giữ các hàng và cột ứng với đỉnh trong \(S\).

Với đồ thị bù, nếu dùng ma trận kề của đồ thị đơn vô hướng, các phần tử ngoài đường chéo được đảo 0 thành 1 và 1 thành 0; đường chéo vẫn bằng 0 vì không có khuyên.

### 10.4. Độ phức tạp biểu diễn

Với \(n\) đỉnh, đồ thị bù có thể có tới \(\Theta(n^2)\) cạnh, ngay cả khi đồ thị ban đầu thưa. Vì vậy, tạo danh sách kề tường minh cho đồ thị bù có thể tốn bộ nhớ lớn. Trong một số thuật toán, ta có thể thao tác trên các tập đỉnh chưa kề hoặc dùng cấu trúc dữ liệu phù hợp mà không cần lưu toàn bộ cạnh bù.

## 11. Cách kiểm tra một đồ thị có phải đồ thị con cảm sinh

Cho \(G=(V,E)\), một đồ thị \(H=(S,F)\) với \(S\subseteq V\). Để kiểm tra \(H=G[S]\):

1. Xác nhận tập đỉnh của \(H\) đúng bằng \(S\).
2. Tìm tất cả cạnh của \(G\) có cả hai đầu mút trong \(S\).
3. So sánh tập cạnh tìm được với \(F\).
4. Nếu có cạnh bị thiếu hoặc có cạnh không tồn tại trong \(G\), \(H\) không phải đồ thị con cảm sinh trên \(S\).

Ví dụ, nếu \(S=\{a,b,c\}\) và \(G\) có \(ab,ac,bc\), đồ thị \(H\) chỉ có \(ab,ac\) không phải \(G[S]\), vì thiếu cạnh \(bc\).

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nghĩ mọi đồ thị con trên \(S\) đều là đồ thị cảm sinh | Đồ thị con thường có thể bỏ bớt cạnh giữa các đỉnh đã chọn | Kiểm tra đã giữ tất cả cạnh nội bộ chưa |
| Bỏ một cạnh có cả hai đầu mút trong \(S\) khi lập \(G[S]\) | Vi phạm định nghĩa đồ thị con cảm sinh | Giữ mọi cạnh gốc có hai đầu mút thuộc \(S\) |
| Cho rằng đồ thị bù có tập đỉnh khác đồ thị gốc | Đồ thị bù chỉ đảo tập cạnh | Giữ nguyên tập đỉnh |
| Thêm khuyên vào đồ thị bù | Đang xét đồ thị đơn, chỉ xét cặp đỉnh phân biệt | Giữ đường chéo ma trận kề bằng 0 |
| Tính số cạnh bù bằng \(n^2-m\) | Đã đếm cả cặp có thứ tự và khuyên | Dùng \(\binom n2-m\) |
| Quên quan hệ bậc đỉnh | Có thể bỏ sót một số cạnh bù | Dùng \(\deg_{\overline G}(v)=n-1-\deg_G(v)\) |
| Coi hai khối hoặc tập đỉnh có thứ tự | Tập đỉnh không có thứ tự | Dùng tập hợp và cặp không thứ tự |
| Tạo toàn bộ đồ thị bù dù không cần | Đồ thị bù có thể dày và tốn \(O(n^2)\) bộ nhớ | Cân nhắc biểu diễn hoặc thao tác ngầm |
| Áp dụng định nghĩa bù của đồ thị đơn cho đồ thị có hướng mà không nêu quy ước | Miền cặp có thể là cặp có thứ tự và cách xử lý khuyên khác nhau | Nêu rõ vũ trụ cung có thể có trước khi lấy bù |

## 13. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa đồ thị con \(H\) của \(G\). Điều kiện nào phải đúng với các đầu mút của cạnh trong \(H\)?

**Câu 2.** Cho \(G\) có \(V=\{a,b,c,d\}\), \(E=\{ab,ac,bc,cd\}\). Tìm \(G[\{a,b,c\}]\).

**Câu 3.** Với cùng đồ thị ở câu 2, hãy cho biết đồ thị có tập đỉnh \(\{a,b,c\}\) và tập cạnh \(\{ab,ac\}\) có phải đồ thị con cảm sinh trên tập đỉnh đó không.

**Câu 4.** Tìm tập cạnh của đồ thị bù của \(G\) ở câu 2.

**Câu 5.** Một đồ thị đơn vô hướng có 7 đỉnh và 9 cạnh. Đồ thị bù có bao nhiêu cạnh?

**Câu 6.** Nếu một đỉnh có bậc 5 trong đồ thị đơn có 8 đỉnh, bậc của nó trong đồ thị bù là bao nhiêu?

**Câu 7.** Chứng minh một tập đỉnh là clique trong \(G\) khi và chỉ khi nó là tập độc lập trong \(\overline G\).

**Câu 8.** Nêu khác biệt giữa đồ thị con khung và đồ thị con cảm sinh theo tập đỉnh.

### Gợi ý đáp án

1. \(V(H)\subseteq V(G)\), \(E(H)\subseteq E(G)\), và mỗi cạnh của \(H\) phải có cả hai đầu mút thuộc \(V(H)\).
2. \(G[\{a,b,c\}]\) có ba cạnh \(ab,ac,bc\), là tam giác.
3. Không. Cạnh \(bc\) bị thiếu dù nó tồn tại trong \(G\) và cả hai đầu mút thuộc tập đỉnh đã chọn.
4. Các cạnh có thể có là \(ab,ac,ad,bc,bd,cd\); loại các cạnh \(ab,ac,bc,cd\), còn \(ad,bd\).
5. \(\binom72-9=21-9=12\) cạnh.
6. \(8-1-5=2\).
7. Mọi cặp đỉnh trong tập có cạnh ở \(G\) khi và chỉ khi không cặp nào trong số đó có cạnh ở \(\overline G\); đó chính là điều kiện tập độc lập trong đồ thị bù.
8. Đồ thị con khung giữ toàn bộ đỉnh và chọn một tập cạnh; đồ thị con cảm sinh theo tập đỉnh chọn một tập đỉnh và bắt buộc giữ mọi cạnh gốc nằm hoàn toàn trong tập đó.

## Kết luận

Đồ thị con được tạo bằng cách chọn một tập đỉnh và một tập cạnh hợp lệ của đồ thị gốc. Đồ thị con cảm sinh theo tập đỉnh \(G[S]\) giữ tất cả cạnh có hai đầu mút trong \(S\), nên được xác định duy nhất bởi \(S\). Đồ thị bù \(\overline G\) giữ nguyên tập đỉnh và nối đúng những cặp đỉnh chưa có cạnh trong \(G\). Các công thức về số cạnh và bậc đỉnh, cùng quan hệ giữa clique và tập độc lập, giúp chuyển đổi và phân tích nhiều bài toán đồ thị trong khoa học máy tính.
