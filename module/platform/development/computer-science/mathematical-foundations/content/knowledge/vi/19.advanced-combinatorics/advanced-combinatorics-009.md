# Phép đếm theo quỹ đạo và vai trò của đối xứng

Trong **Computer Science Mathematical Foundations**, nhiều bài toán đếm có những kết quả chỉ khác nhau vì cách đặt tên vị trí hoặc cách xoay, lật một cấu hình. Nếu các thay đổi đó không làm thay đổi bản chất đối tượng, ta cần xem chúng là cùng một kết quả. Ví dụ, hai vòng cổ có cùng chuỗi hạt nhưng bắt đầu đọc từ hai vị trí khác nhau thường được xem là một vòng cổ; một chiếc vòng tay còn có thể được lật mặt mà vẫn là cùng một cách sắp xếp.

Để đếm các cấu hình như vậy, ta mô hình hóa những phép biến đổi bảo toàn cấu trúc bằng một **nhóm đối xứng**. Các cấu hình liên hệ với nhau qua những phép biến đổi này tạo thành một **quỹ đạo**. Thay vì đếm từng cấu hình có gắn nhãn, ta đếm số quỹ đạo. **Bổ đề Burnside** cho biết số quỹ đạo bằng trung bình số cấu hình được giữ nguyên bởi mỗi phép đối xứng trong nhóm.

Bài học xây dựng khái niệm nhóm tác động, quỹ đạo và nhóm ổn định; chứng minh định lý quỹ đạo–ổn định và bổ đề Burnside; sau đó áp dụng vào vòng cổ, vòng tay và bài toán tô màu. Các khái niệm này giúp loại bỏ đếm trùng một cách có hệ thống trong tổ hợp, đồ thị, lịch trình và mô hình trạng thái.

## 1. Vì sao phải tính đến đối xứng?

Giả sử có bốn vị trí xếp quanh một vòng tròn và mỗi vị trí được tô một trong ba màu. Nếu ta đánh số vị trí từ 0 đến 3, một cấu hình có thể viết thành bộ:

\[
x=(A,B,C,A).
\]

Có tất cả:

\[
3^4=81
\]

bộ màu nếu các vị trí được đánh số và phân biệt.

Nhưng nếu đối tượng là một vòng cổ, việc xoay vòng cổ không tạo ra một thiết kế mới. Chẳng hạn:

\[
(A,B,C,A),\quad (B,C,A,A),\quad
(C,A,A,B),\quad (A,A,B,C)
\]

chỉ là bốn cách chọn điểm bắt đầu để đọc cùng một vòng cổ.

Nếu ta đếm cả 81 bộ mà không gộp các cấu hình tương đương dưới phép xoay, ta đang đếm các cách gắn nhãn vị trí thay vì các vòng cổ thực sự khác nhau.

Đối xứng xuất hiện khi một số phép biến đổi không làm thay đổi đối tượng theo tiêu chí của bài toán. Các phép biến đổi có thể là:

- Xoay một đa giác hoặc vòng cổ.
- Lật một hình hoặc vòng tay.
- Đổi tên các đỉnh của đồ thị mà vẫn giữ quan hệ kề.
- Hoán vị các vị trí có vai trò tương đương.
- Đổi nhãn trạng thái trong một mô hình mà nhãn không mang ý nghĩa vật lý.

Muốn đếm đúng, ta phải xác định chính xác những phép biến đổi nào được xem là bảo toàn đối tượng.

## 2. Nhóm đối xứng

Một **nhóm** \(G\) là tập hợp các phép biến đổi cùng phép hợp thành, thỏa bốn tính chất:

1. Có phép biến đổi đồng nhất \(e\), không làm thay đổi đối tượng.
2. Hợp thành hai phép biến đổi trong nhóm vẫn thuộc nhóm.
3. Mỗi phép biến đổi có phép nghịch đảo trong nhóm.
4. Phép hợp thành có tính kết hợp.

Trong bài toán đếm hữu hạn, ta thường xét nhóm hữu hạn. Số phần tử của nhóm được ký hiệu \(|G|\).

### Nhóm quay của vòng tròn

Với vòng có \(n\) vị trí, nhóm quay \(C_n\) gồm \(n\) phép:

\[
e,r,r^2,\ldots,r^{n-1},
\]

trong đó \(r\) là phép quay một bước. Ta có:

\[
r^n=e.
\]

Ví dụ, \(C_4\) gồm phép không quay, quay 90°, 180° và 270° quanh tâm hình vuông.

### Nhóm nhị diện

Nếu cho phép cả quay và lật, ta dùng **nhóm nhị diện**. Ký hiệu \(D_n\) trong bài học này chỉ nhóm đối xứng của đa giác đều \(n\) cạnh, có:

\[
|D_n|=2n.
\]

Nhóm gồm \(n\) phép quay và \(n\) phép phản xạ qua các trục đối xứng.

Với vòng cổ, thường chỉ xem các phép quay là tương đương. Với vòng tay, có thể xem cả phép lật là tương đương. Vì thế hai bài toán có nhóm đối xứng khác nhau.

## 3. Nhóm tác động lên tập cấu hình

Một nhóm \(G\) **tác động** lên tập \(X\) nếu mỗi phép biến đổi \(g\in G\) và mỗi cấu hình \(x\in X\) xác định một cấu hình mới \(g\cdot x\in X\), đồng thời thỏa:

\[
e\cdot x=x
\]

và:

\[
(g h)\cdot x=g\cdot(h\cdot x).
\]

Ở đây \(gh\) là phép hợp thành \(g\) sau \(h\), theo cùng quy ước với phép tác động.

Điều kiện quan trọng là phép biến đổi phải đưa cấu hình hợp lệ thành một cấu hình vẫn hợp lệ. Nếu một phép lật làm vi phạm điều kiện của bài toán, ta không được đưa phép lật đó vào nhóm tác động đang xét.

### Ví dụ: tác động lên chuỗi màu

Xét chuỗi màu có bốn vị trí:

\[
x=(A,B,C,A).
\]

Một phép quay một vị trí tạo ra:

\[
r\cdot x=(A,A,B,C)
\]

nếu ta dịch vòng các vị trí theo quy ước đã chọn. Các phép quay tiếp theo tạo ra những cách đọc khác của cùng vòng cổ.

Tập \(X\) có thể gồm tất cả chuỗi màu có độ dài bốn. Nhóm \(C_4\) tác động lên \(X\) bằng cách hoán vị các vị trí.

## 4. Quỹ đạo: những cấu hình được xem là tương đương

Với một cấu hình \(x\in X\), **quỹ đạo** của \(x\) dưới tác động của \(G\) là:

\[
\boxed{\operatorname{Orb}(x)=
\{g\cdot x\mid g\in G\}}.
\]

Quỹ đạo gồm tất cả cấu hình có thể nhận được từ \(x\) bằng một phép đối xứng được phép.

Hai cấu hình \(x,y\) được xem là tương đương nếu tồn tại \(g\in G\) sao cho:

\[
y=g\cdot x.
\]

Quan hệ này là một quan hệ tương đương:

- Phản xạ: \(e\cdot x=x\).
- Đối xứng: nếu \(y=g\cdot x\), thì \(x=g^{-1}\cdot y\).
- Bắc cầu: nếu \(y=g\cdot x\) và \(z=h\cdot y\), thì \(z=(hg)\cdot x\).

Do đó, các quỹ đạo phân hoạch tập \(X\): mỗi cấu hình nằm trong đúng một quỹ đạo. Số đối tượng khác nhau khi bỏ qua đối xứng chính là số quỹ đạo.

Ký hiệu số quỹ đạo là:

\[
|X/G|.
\]

Ký hiệu này có nghĩa là số lớp tương đương của \(X\) dưới tác động của \(G\), không phải phép chia thông thường giữa hai số.

## 5. Nhóm ổn định và cấu hình có đối xứng riêng

Không phải mọi cấu hình đều tạo ra quỹ đạo có cùng số phần tử. Một cấu hình có thể được giữ nguyên bởi một số phép đối xứng khác phép đồng nhất.

**Nhóm ổn định** (stabilizer) của \(x\) là:

\[
\boxed{\operatorname{Stab}(x)=
\{g\in G\mid g\cdot x=x\}}.
\]

Những phép biến đổi trong nhóm ổn định là các đối xứng riêng của cấu hình \(x\).

Ví dụ, chuỗi màu `ABAB` có bốn vị trí và xét nhóm quay \(C_4\):

- Quay 0 vị trí: giữ nguyên chuỗi.
- Quay 1 vị trí: thành `BABA`.
- Quay 2 vị trí: trở lại `ABAB`.
- Quay 3 vị trí: thành `BABA`.

Vì vậy nhóm ổn định gồm phép quay 0 và quay 2 vị trí, có hai phần tử. Quỹ đạo chỉ gồm hai chuỗi `ABAB` và `BABA`.

Ngược lại, chuỗi `AABC` có bốn cách quay khác nhau, nên nhóm ổn định chỉ có phép đồng nhất.

Cấu hình càng có nhiều đối xứng riêng thì quỹ đạo thường càng nhỏ.

## 6. Định lý quỹ đạo–ổn định

Với nhóm hữu hạn \(G\) tác động lên \(X\), ta có:

\[
\boxed{
|\operatorname{Orb}(x)|
=\frac{|G|}{|\operatorname{Stab}(x)|}
}.
\]

Đây là **định lý quỹ đạo–ổn định** (orbit–stabilizer theorem).

### Ý nghĩa

Nếu không có phép đối xứng nào ngoài phép đồng nhất giữ nguyên \(x\), thì:

\[
|\operatorname{Stab}(x)|=1
\]

và quỹ đạo có đủ \(|G|\) cấu hình.

Nếu có nhiều phép đối xứng riêng, nhóm ổn định lớn hơn và quỹ đạo nhỏ hơn.

### Chứng minh ý tưởng

Xét hai phép \(g,h\in G\). Chúng tạo cùng một cấu hình khi tác động lên \(x\) nếu:

\[
g\cdot x=h\cdot x.
\]

Điều này tương đương:

\[
h^{-1}g\cdot x=x,
\]

tức \(h^{-1}g\in\operatorname{Stab}(x)\).

Vì vậy, các phép biến đổi đưa \(x\) đến cùng một phần tử của quỹ đạo tạo thành một lớp kề của nhóm ổn định. Mỗi lớp kề có đúng \(|\operatorname{Stab}(x)|\) phần tử. Các lớp kề phân hoạch \(G\), nên:

\[
|G|=|\operatorname{Orb}(x)|\,
|\operatorname{Stab}(x)|.
\]

Chia hai vế cho kích thước nhóm ổn định thu được công thức.

### Ví dụ

Với chuỗi `ABAB` dưới nhóm \(C_4\):

\[
|G|=4,\qquad
|\operatorname{Stab}(x)|=2.
\]

Do đó:

\[
|\operatorname{Orb}(x)|=\frac42=2.
\]

## 7. Vì sao không thể luôn chia tổng số cấu hình cho số phép đối xứng?

Một cách nghĩ dễ mắc phải là lấy tổng số cấu hình rồi chia cho \(|G|\). Cách này chỉ đúng khi mọi quỹ đạo đều có đủ \(|G|\) phần tử, tức tác động là **tự do** (free action): không có phần tử nào được giữ nguyên bởi phép biến đổi khác đồng nhất.

Trong ví dụ chuỗi màu độ dài bốn, chuỗi `ABAB` có quỹ đạo chỉ gồm hai phần tử dưới \(C_4\), vì quay 180° giữ nguyên nó. Các chuỗi không có đối xứng riêng có thể có quỹ đạo bốn phần tử.

Do kích thước quỹ đạo có thể khác nhau, phép chia:

\[
\frac{|X|}{|G|}
\]

không phải lúc nào cũng là số nguyên và không nhất thiết bằng số quỹ đạo.

Định lý quỹ đạo–ổn định giải thích sự khác nhau giữa các quỹ đạo; bổ đề Burnside cho một công thức đếm tổng quát mà không cần liệt kê từng quỹ đạo.

## 8. Điểm bất động của một phép đối xứng

Với \(g\in G\), tập các cấu hình được giữ nguyên bởi \(g\) gọi là **tập điểm bất động**:

\[
\operatorname{Fix}(g)=
\{x\in X\mid g\cdot x=x\}.
\]

Số cấu hình được giữ nguyên là:

\[
|\operatorname{Fix}(g)|.
\]

Ví dụ, khi quay một vòng cổ, cấu hình chỉ được giữ nguyên nếu các màu lặp lại theo chu kỳ phù hợp với góc quay.

Phép đồng nhất giữ nguyên mọi cấu hình, nên:

\[
|\operatorname{Fix}(e)|=|X|.
\]

Một phép đối xứng không đồng nhất thường chỉ giữ nguyên một phần cấu hình. Tuy nhiên, số cấu hình được giữ nguyên phụ thuộc vào loại phép đối xứng và điều kiện của bài toán.

## 9. Bổ đề Burnside

**Bổ đề Burnside** (Burnside's lemma) cho biết số quỹ đạo của một nhóm hữu hạn \(G\) tác động lên tập hữu hạn \(X\) là trung bình số điểm bất động của các phép biến đổi trong nhóm:

\[
\boxed{
|X/G|=
\frac{1}{|G|}
\sum_{g\in G}|\operatorname{Fix}(g)|
}.
\]

Đây là công thức cốt lõi để đếm cấu hình khi bỏ qua đối xứng.

### Cách hiểu

1. Liệt kê tất cả phép đối xứng \(g\in G\).
2. Với mỗi phép, đếm số cấu hình không thay đổi dưới phép đó.
3. Cộng các số lượng điểm bất động.
4. Chia tổng cho số phép đối xứng trong nhóm.

Ta không cần tìm từng quỹ đạo riêng lẻ. Chỉ cần tính số cấu hình cố định bởi mỗi phép biến đổi.

### Vì sao lấy trung bình lại cho số quỹ đạo?

Có thể chứng minh bằng cách đếm các cặp:

\[
(g,x)\quad\text{thỏa }g\cdot x=x.
\]

Đếm theo phép biến đổi \(g\), số cặp là:

\[
\sum_{g\in G}|\operatorname{Fix}(g)|.
\]

Đếm theo cấu hình \(x\), số phép giữ nguyên \(x\) là \(|\operatorname{Stab}(x)|\), nên tổng số cặp là:

\[
\sum_{x\in X}|\operatorname{Stab}(x)|.
\]

Xét riêng một quỹ đạo \(O\). Mọi phần tử trong quỹ đạo có nhóm ổn định cùng kích thước, và theo định lý quỹ đạo–ổn định:

\[
|O|\cdot|\operatorname{Stab}(x)|=|G|.
\]

Vì thế, mỗi quỹ đạo đóng góp đúng \(|G|\) cặp. Nếu có \(r\) quỹ đạo, tổng số cặp là \(r|G|\). Suy ra:

\[
\sum_{g\in G}|\operatorname{Fix}(g)|=r|G|.
\]

Chia cho \(|G|\) chính là công thức Burnside.

## 10. Ví dụ: đếm vòng cổ bốn hạt với ba màu

Có bốn vị trí quanh một vòng cổ. Mỗi vị trí được tô một trong ba màu phân biệt. Hai cấu hình được xem là giống nhau nếu chỉ khác nhau bởi phép quay.

Ta cần đếm số vòng cổ khác nhau, tức số quỹ đạo của nhóm quay \(C_4\).

Tổng số cấu hình có đánh số vị trí là:

\[
|X|=3^4=81.
\]

Nhóm \(C_4\) có bốn phép quay.

### Phép đồng nhất

Không quay giữ nguyên mọi cấu hình:

\[
|\operatorname{Fix}(e)|=3^4=81.
\]

### Quay 90° và 270°

Để cấu hình không đổi sau một phần tư vòng, cả bốn vị trí phải cùng màu. Có ba lựa chọn:

\[
|\operatorname{Fix}(r)|=3,
\qquad
|\operatorname{Fix}(r^3)|=3.
\]

### Quay 180°

Sau nửa vòng, vị trí 0 đổi với 2 và vị trí 1 đổi với 3. Cấu hình được giữ nguyên khi:

\[
x_0=x_2,\qquad x_1=x_3.
\]

Có ba lựa chọn cho cặp vị trí 0 và 2, và ba lựa chọn cho cặp 1 và 3:

\[
|\operatorname{Fix}(r^2)|=3^2=9.
\]

### Áp dụng Burnside

Số vòng cổ khác nhau:

\[
\begin{aligned}
|X/C_4|
&=\frac{81+3+9+3}{4}\\
&=\frac{96}{4}\\
&=\boxed{24}.
\end{aligned}
\]

Vậy có 24 vòng cổ bốn hạt với ba màu nếu chỉ xem các phép quay là tương đương.

## 11. Vòng cổ và vòng tay: khi nào tính cả phép lật?

Vòng cổ và vòng tay có thể trông giống nhau nhưng tiêu chí tương đương khác nhau:

- **Vòng cổ:** hai cách tô được xem là giống nhau nếu một cách nhận được từ cách kia bằng phép quay.
- **Vòng tay:** ngoài phép quay, còn xem phép lật là tương đương.

Vì thế:

- Vòng cổ dùng nhóm quay \(C_n\), có \(n\) phần tử.
- Vòng tay dùng nhóm nhị diện \(D_n\), có \(2n\) phần tử.

Không nên tự động đưa phép phản xạ vào nhóm nếu đối tượng có định hướng hoặc mặt trước/mặt sau mang ý nghĩa. Nhóm đối xứng phải phản ánh đúng điều kiện tương đương của bài toán.

## 12. Ví dụ: đếm vòng tay bốn hạt với ba màu

Vẫn có bốn vị trí và ba màu. Lần này, hai cấu hình được xem là giống nhau nếu khác nhau bởi phép quay hoặc phép lật. Ta dùng nhóm nhị diện \(D_4\), gồm tám phép đối xứng.

Bốn phép quay đã được tính ở phần trước, với tổng số điểm bất động:

\[
81+3+9+3=96.
\]

Còn bốn phép phản xạ, chia thành hai loại.

### Hai phản xạ qua hai cặp đỉnh đối diện

Mỗi trục đi qua hai vị trí đối diện. Hai vị trí nằm trên trục được giữ nguyên riêng; hai vị trí còn lại đổi chỗ cho nhau.

Một cấu hình cố định có:

- Ba lựa chọn cho vị trí cố định thứ nhất.
- Ba lựa chọn cho vị trí cố định thứ hai.
- Ba lựa chọn chung cho cặp vị trí bị đổi chỗ.

Do đó, mỗi phép phản xạ loại này giữ:

\[
3^3=27
\]

cấu hình. Có hai phép như vậy.

### Hai phản xạ qua hai cặp cạnh đối diện

Mỗi trục đi qua trung điểm hai cạnh đối diện, không đi qua vị trí hạt nào. Bốn vị trí tạo thành hai cặp đổi chỗ. Mỗi cặp phải cùng màu, nên số cấu hình cố định là:

\[
3^2=9.
\]

Có hai phép phản xạ loại này.

### Áp dụng Burnside

Tổng số điểm bất động của tám phép đối xứng:

\[
96+27+9+27+9=168.
\]

Số vòng tay khác nhau:

\[
\boxed{|X/D_4|=\frac{168}{8}=21}.
\]

Như vậy:

- Có 24 vòng cổ nếu chỉ bỏ qua phép quay.
- Có 21 vòng tay nếu bỏ qua cả phép quay và phép lật.

Số lượng giảm vì một số vòng cổ trở thành tương đương khi cho phép lật.

## 13. Đếm tô màu bằng số chu trình của hoán vị

Trong các ví dụ tô màu vị trí, một phép đối xứng hoán vị các vị trí. Mỗi hoán vị có thể được phân tích thành các **chu trình rời nhau**.

Một cấu hình được giữ nguyên bởi hoán vị khi mọi vị trí trong cùng một chu trình có cùng màu. Nếu hoán vị có \(c(g)\) chu trình rời nhau và có \(q\) màu, thì:

\[
\boxed{|\operatorname{Fix}(g)|=q^{c(g)}}.
\]

### Ví dụ

Xét hoán vị:

\[
(0\ 2)(1\ 3).
\]

Hoán vị này có hai chu trình: vị trí 0 đổi với 2, và vị trí 1 đổi với 3. Với ba màu, mỗi cặp có thể chọn một màu độc lập:

\[
|\operatorname{Fix}(g)|=3^2=9.
\]

Đó chính là số cấu hình được giữ nguyên bởi phép quay 180° của hình vuông.

Công thức theo chu trình giúp tính điểm bất động nhanh mà không phải thử từng cách tô màu.

## 14. Công thức tổng quát cho vòng cổ

Với \(n\) vị trí quanh vòng tròn và \(q\) màu, số vòng cổ khác nhau dưới phép quay là:

\[
\boxed{
N(n,q)=\frac1n
\sum_{d\mid n}\varphi(d)\,q^{n/d}
}.
\]

Trong đó:

- \(d\mid n\) nghĩa là \(d\) là ước dương của \(n\).
- \(\varphi(d)\) là hàm phi Euler, đếm số số nguyên từ 1 đến \(d\) nguyên tố cùng nhau với \(d\).
- \(q\) là số màu được phép dùng.

Công thức này là kết quả của việc nhóm các phép quay theo cấu trúc chu trình. Các phép quay có cùng số chu trình có cùng số cấu hình cố định.

Với \(n=4,q=3\), các ước của 4 là 1, 2, 4:

\[
\begin{aligned}
N(4,3)
&=\frac14\left(
\varphi(1)3^4+
\varphi(2)3^2+
\varphi(4)3^1
\right)\\
&=\frac14(81+9+6)\\
&=24.
\end{aligned}
\]

Kết quả khớp với cách áp dụng Burnside trực tiếp.

## 15. Công thức tổng quát cho vòng tay

Với \(n\) vị trí và \(q\) màu, số vòng tay khác nhau dưới phép quay và phản xạ là:

\[
B(n,q)=\frac{1}{2n}
\left(
\sum_{d\mid n}\varphi(d)q^{n/d}+R(n,q)
\right),
\]

trong đó phần đóng góp của các phép phản xạ là:

\[
R(n,q)=
\begin{cases}
nq^{(n+1)/2},&n\text{ lẻ},\\[4pt]
\frac n2q^{n/2+1}+\frac n2q^{n/2},
&n\text{ chẵn}.
\end{cases}
\]

Khi \(n\) lẻ, mỗi trục phản xạ đi qua một vị trí và khoảng giữa hai vị trí đối diện; có \((n+1)/2\) chu trình vị trí. Khi \(n\) chẵn, có hai loại trục:

- \(n/2\) trục đi qua hai vị trí đối diện, tạo \(n/2+1\) chu trình.
- \(n/2\) trục đi qua hai khoảng đối diện, tạo \(n/2\) chu trình.

Với \(n=4,q=3\):

\[
R(4,3)=2\cdot3^3+2\cdot3^2=72.
\]

Do đó:

\[
B(4,3)=\frac{96+72}{8}=21.
\]

Công thức này giúp đếm vòng tay với số vị trí lớn mà không cần liệt kê từng phép phản xạ.

## 16. Mở rộng: đa thức chu trình và định lý Pólya

Bổ đề Burnside chỉ cần biết tổng số chu trình của từng phép hoán vị nếu mọi màu đều được phép xuất hiện tự do. Khi muốn theo dõi số lần mỗi màu xuất hiện hoặc áp đặt trọng số cho màu, ta cần giữ thông tin về độ dài từng chu trình.

Với \(g\in G\), gọi \(c_j(g)\) là số chu trình độ dài \(j\) trong hoán vị vị trí do \(g\) tạo ra. **Đa thức chu trình** (cycle index polynomial) của nhóm là:

\[
\boxed{
Z_G(x_1,\ldots,x_n)
=\frac1{|G|}
\sum_{g\in G}
x_1^{c_1(g)}x_2^{c_2(g)}
\cdots x_n^{c_n(g)}
}.
\]

Nếu có \(q\) màu không phân biệt trọng số và mỗi chu trình có thể chọn một trong \(q\) màu, thay:

\[
x_j=q
\]

cho mọi \(j\), ta thu được số quỹ đạo tô màu:

\[
Z_G(q,q,\ldots,q).
\]

Định lý Pólya mở rộng cách làm này bằng phép thế các biến theo hàm sinh của tập màu, cho phép đếm số cấu hình theo số lượng từng màu. Đây là công cụ mạnh khi cần đếm tô màu đồ thị, vòng cổ có giới hạn số hạt mỗi màu hoặc cách gán nhãn có trọng số.

## 17. Cài đặt Burnside bằng Python

Với một nhóm tác động lên các vị trí, ta có thể biểu diễn mỗi phép đối xứng bằng một hoán vị. Hàm dưới đây đếm số chu trình của hoán vị, sau đó dùng công thức \(q^{c(g)}\) để tính số cấu hình cố định.

```python
def cycle_count(permutation):
    """Count disjoint cycles in a permutation of 0..n-1."""
    n = len(permutation)
    visited = [False] * n
    cycles = 0

    for start in range(n):
        if not visited[start]:
            cycles += 1
            current = start

            while not visited[current]:
                visited[current] = True
                current = permutation[current]

    return cycles


def count_orbits(n, colors, include_reflections=False):
    """Count colorings up to rotations, optionally including reflections."""
    transformations = []

    # Rotations: i -> i + shift (mod n)
    for shift in range(n):
        transformations.append(
            tuple((i + shift) % n for i in range(n))
        )

    # Reflections: i -> axis - i (mod n)
    if include_reflections:
        for axis in range(n):
            transformations.append(
                tuple((axis - i) % n for i in range(n))
            )

    fixed_total = sum(
        colors ** cycle_count(permutation)
        for permutation in transformations
    )

    return fixed_total // len(transformations)


print(count_orbits(4, 3))        # 24 necklaces
print(count_orbits(4, 3, True))  # 21 bracelets
```

Hàm giả định có ít nhất một vị trí và số màu là số nguyên dương. Các phép biến đổi được xây dựng là toàn bộ nhóm quay hoặc nhóm nhị diện trên \(n\) vị trí. Phép chia cuối cùng là chia hết theo bổ đề Burnside.

## 18. Ứng dụng ngoài vòng cổ và tô màu

### Đếm đồ thị không gắn nhãn

Hai đồ thị có cùng cấu trúc nhưng tên đỉnh khác nhau được xem là đẳng cấu. Khi đếm đồ thị không gắn nhãn, ta cần gộp các đồ thị chỉ khác nhau bởi hoán vị tên đỉnh.

Nhóm hoán vị các đỉnh tác động lên tập đồ thị có nhãn. Quỹ đạo tương ứng với một lớp đồ thị đẳng cấu. Burnside có thể dùng để đếm các lớp này, dù số phép hoán vị và cách tính đồ thị cố định có thể phức tạp.

### Lịch và phân công có vai trò tương đương

Nếu một số ngày hoặc vị trí trong lịch có vai trò hoàn toàn giống nhau, hoán vị các vị trí đó có thể không tạo ra lịch mới. Nhóm đối xứng giúp mô tả chính xác những phép đổi chỗ được phép.

Tuy nhiên, nếu ngày trong tuần có ý nghĩa hoặc hai vai trò có quyền hạn khác nhau, không được gộp chúng chỉ vì cách viết tương tự.

### Trạng thái của hệ thống

Trong mô hình trạng thái, nhiều cấu hình có thể tương đương sau khi đổi tên các thành phần giống nhau. Gộp theo quỹ đạo có thể giảm số trạng thái cần xét trong tìm kiếm, kiểm chứng hoặc mô phỏng.

Việc giảm trạng thái chỉ hợp lệ nếu phép đối xứng bảo toàn mọi điều kiện và hành vi mà bài toán quan tâm.

## 19. Quy trình giải bài toán đếm theo quỹ đạo

Có thể áp dụng quy trình sau:

1. **Xác định cấu hình có nhãn:** mô tả tập hữu hạn \(X\) gồm mọi cấu hình hợp lệ trước khi gộp đối xứng.
2. **Xác định phép đối xứng được phép:** quyết định có cho phép quay, phản xạ, hoán vị nhãn hoặc biến đổi nào khác.
3. **Lập nhóm \(G\):** kiểm tra phép đồng nhất, hợp thành, nghịch đảo và tính đóng.
4. **Kiểm tra tác động:** mỗi phép biến đổi phải đưa cấu hình hợp lệ thành cấu hình hợp lệ.
5. **Xác định quỹ đạo:** hai cấu hình thuộc cùng quỹ đạo khi một phép trong \(G\) biến cấu hình này thành cấu hình kia.
6. **Chọn công cụ đếm:** dùng định lý quỹ đạo–ổn định khi phân tích một cấu hình; dùng Burnside khi cần tổng số quỹ đạo.
7. **Tính điểm bất động:** phân loại phép biến đổi theo chu trình hoặc cấu trúc đối xứng để đếm nhanh.
8. **Lấy trung bình:** cộng số điểm bất động rồi chia cho \(|G|\).
9. **Kiểm tra trường hợp nhỏ:** liệt kê thủ công quỹ đạo để xác nhận công thức và quy ước đối xứng.

## 20. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Gộp cả phép lật dù bài toán chỉ cho phép quay | Chọn nhóm đối xứng đúng với định nghĩa đối tượng. |
| Chia tổng số cấu hình cho số phép đối xứng | Chỉ đúng khi mọi quỹ đạo có kích thước bằng \(|G|\); nói chung dùng Burnside. |
| Cho rằng mọi quỹ đạo có cùng kích thước | Cấu hình có nhiều đối xứng riêng có quỹ đạo nhỏ hơn. |
| Nhầm quỹ đạo với nhóm ổn định | Quỹ đạo là các cấu hình đạt được; nhóm ổn định là các phép giữ nguyên cấu hình. |
| Đếm điểm bất động bằng cách chỉ xét cấu hình đồng nhất | Mỗi phép có điều kiện cố định riêng, có thể gồm nhiều chu trình. |
| Dùng một phép biến đổi không bảo toàn tập cấu hình | Nhóm phải tác động hợp lệ lên chính tập \(X\) đang đếm. |
| Quên phép đồng nhất trong tổng Burnside | Phép đồng nhất giữ nguyên toàn bộ \(X\), đóng góp \(|X|\). |
| Nhầm vòng cổ với vòng tay | Vòng cổ thường xét quay; vòng tay xét cả quay và phản xạ. |
| Dùng công thức chu trình mà không xác định chu trình của hoán vị vị trí | Phân tích từng phép đối xứng thành các chu trình rời nhau trước. |
| Kết luận hai cấu hình khác nhau chỉ vì cách viết khác | Kiểm tra xem có phép đối xứng trong nhóm biến cấu hình này thành cấu hình kia không. |

## 21. Tự kiểm tra

**Câu 1.** Quỹ đạo của cấu hình \(x\) dưới nhóm \(G\) là gì?

**Gợi ý:** Là tập \(\{g\cdot x\mid g\in G\}\), gồm mọi cấu hình đạt được từ \(x\) bằng các phép trong nhóm.

**Câu 2.** Nhóm ổn định của \(x\) gồm những phép nào?

**Gợi ý:** Những phép \(g\in G\) thỏa \(g\cdot x=x\).

**Câu 3.** Nếu \(|G|=12\) và nhóm ổn định của \(x\) có 3 phần tử, kích thước quỹ đạo là bao nhiêu?

**Gợi ý:** Theo định lý quỹ đạo–ổn định, kích thước là \(12/3=4\).

**Câu 4.** Phát biểu bổ đề Burnside.

**Gợi ý:** Số quỹ đạo bằng trung bình số cấu hình được giữ nguyên bởi mỗi phép biến đổi trong nhóm.

**Câu 5.** Vì sao không thể luôn lấy tổng số chuỗi màu chia cho \(n\) để đếm vòng cổ \(n\) hạt?

**Gợi ý:** Một số chuỗi có chu kỳ nhỏ nên được giữ nguyên bởi phép quay khác đồng nhất; các quỹ đạo có kích thước khác nhau.

**Câu 6.** Với bốn vị trí và ba màu, có bao nhiêu vòng cổ nếu chỉ xét phép quay?

**Gợi ý:** Burnside cho \((81+3+9+3)/4=24\).

**Câu 7.** Với cùng bốn vị trí và ba màu, có bao nhiêu vòng tay nếu xét cả phản xạ?

**Gợi ý:** Có thêm bốn phản xạ với số điểm bất động lần lượt 27, 9, 27, 9; kết quả là \(168/8=21\).

**Câu 8.** Nếu một phép đối xứng không đưa cấu hình hợp lệ về cấu hình hợp lệ, có thể đưa phép đó vào nhóm tác động không?

**Gợi ý:** Không. Tác động phải được xác định trên cùng tập cấu hình \(X\).

## 22. Kết nối với các chủ đề tiếp theo

Đếm theo quỹ đạo thay thế việc đếm từng cấu hình có nhãn bằng việc đếm các lớp tương đương dưới một nhóm đối xứng. Định lý quỹ đạo–ổn định mô tả kích thước quỹ đạo của một cấu hình; bổ đề Burnside tính tổng số quỹ đạo thông qua số điểm bất động; đa thức chu trình và định lý Pólya mở rộng kỹ thuật này cho các bài toán tô màu có trọng số.

Trong khoa học máy tính, tư duy đối xứng giúp loại bỏ trạng thái tương đương trong tìm kiếm, đếm cấu trúc không gắn nhãn và phân tích các cấu hình có thể hoán đổi thành phần. Trước khi áp dụng công thức, hãy xác định đúng tập cấu hình, nhóm phép biến đổi và điều kiện bảo toàn. Khi ba thành phần đó rõ ràng, việc đếm quỹ đạo có thể được thực hiện bằng những phép tính hữu hạn và kiểm chứng được.