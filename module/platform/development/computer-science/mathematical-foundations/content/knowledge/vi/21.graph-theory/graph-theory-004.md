# Bậc đỉnh, bậc vào, bậc ra và bổ đề bắt tay

Trong một mạng lưới, mỗi nút kết nối với bao nhiêu nút khác? Trong đồ thị mạng xã hội, một người có bao nhiêu quan hệ trực tiếp? Trong đồ thị có hướng mô tả luồng công việc, một tác vụ có bao nhiêu tác vụ đi vào và bao nhiêu tác vụ đi ra? Những câu hỏi này được mô tả bằng **bậc của đỉnh**.

Bậc đỉnh không chỉ là một con số để mô tả mức kết nối. Khi cộng bậc của tất cả các đỉnh trong một đồ thị vô hướng, mỗi cạnh được tính đúng hai lần, một lần ở mỗi đầu mút. Kết quả là **bổ đề bắt tay**: tổng bậc bằng hai lần số cạnh. Từ một đẳng thức ngắn, ta suy ra số đỉnh bậc lẻ luôn là số chẵn và có thể kiểm tra tính hợp lệ của một mô tả đồ thị.

Bài học thuộc chương **Lý thuyết đồ thị** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Nội dung tập trung vào bậc của đồ thị vô hướng, bậc vào và bậc ra của đồ thị có hướng, cách xử lý khuyên và cạnh song song, chứng minh bổ đề bắt tay, cùng các hệ quả và ứng dụng trong phân tích mạng lưới, luồng phụ thuộc và thuật toán.

Sau bài học, bạn có thể:

- Xác định bậc của một đỉnh trong đồ thị vô hướng.
- Tính bậc vào và bậc ra trong đồ thị có hướng.
- Giải thích cách đếm khuyên và cạnh song song.
- Phát biểu và chứng minh bổ đề bắt tay bằng cách đếm đầu mút cạnh.
- Chứng minh số đỉnh bậc lẻ của một đồ thị hữu hạn luôn chẵn.
- Dùng tổng bậc để kiểm tra số cạnh, bậc trung bình và giới hạn của đồ thị đơn.
- Phân biệt các công thức tổng bậc trong đồ thị vô hướng và đồ thị có hướng.

## 1. Đồ thị và bậc của một đỉnh

Một đồ thị vô hướng hữu hạn được ký hiệu:

\[
G=(V,E),
\]

trong đó V là tập đỉnh và E là tập cạnh. Mỗi cạnh nối hai đầu mút; trong đồ thị đơn, hai đầu mút là hai đỉnh phân biệt và không có hai cạnh trùng nhau.

**Bậc** của một đỉnh v, ký hiệu `deg(v)` hoặc `d(v)`, là số đầu mút cạnh gắn với v. Trong đồ thị đơn, điều này cũng chính là số đỉnh kề với v.

Ví dụ, nếu v được nối với ba đỉnh u, w và z thì:

\[
\deg(v)=3.
\]

Hai đỉnh được gọi là kề nhau nếu có cạnh nối chúng. Một cạnh được gọi là liên thuộc với mỗi đầu mút của nó.

### Đỉnh cô lập và đỉnh lá

- **Đỉnh cô lập** là đỉnh có bậc 0, không kề với đỉnh nào.
- **Đỉnh lá** (hay đỉnh treo) là đỉnh có bậc 1, chỉ kề với đúng một đỉnh khác.

Các khái niệm này thường xuất hiện trong cây, mạng kết nối và phân tích cấu trúc đồ thị.

## 2. Tính bậc trong đồ thị vô hướng

Để tính bậc của một đỉnh trong đồ thị đơn, ta đếm số cạnh có đầu mút tại đỉnh đó. Ví dụ, xét:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\{AB,AC,AD,BC,CE\}.
\]

Các cạnh cho biết:

- A kề với B, C, D nên `deg(A)=3`.
- B kề với A, C nên `deg(B)=2`.
- C kề với A, B, E nên `deg(C)=3`.
- D chỉ kề với A nên `deg(D)=1`.
- E chỉ kề với C nên `deg(E)=1`.

| Đỉnh | Các đỉnh kề | Bậc |
|---|---|---:|
| A | B, C, D | 3 |
| B | A, C | 2 |
| C | A, B, E | 3 |
| D | A | 1 |
| E | C | 1 |

Đồ thị có 5 cạnh. Tổng bậc của các đỉnh là:

\[
3+2+3+1+1=10=2\cdot5.
\]

Đẳng thức này là một ví dụ của bổ đề bắt tay sẽ được chứng minh ở phần sau.

### Khuyên và cạnh song song

Trong đồ thị tổng quát, có thể cho phép **khuyên** (loop), tức cạnh nối một đỉnh với chính nó, và nhiều cạnh song song cùng nối một cặp đỉnh.

Quy ước quan trọng:

- Mỗi cạnh thông thường đóng góp 1 vào bậc của mỗi đầu mút.
- Mỗi khuyên tại v đóng góp 2 vào `deg(v)`, vì cả hai đầu mút của cạnh đều nằm tại v.
- Mỗi cạnh song song được tính riêng; nếu có ba cạnh nối u và v thì chúng đóng góp 3 vào bậc của u và 3 vào bậc của v.

Ví dụ, nếu v có hai cạnh thông thường nối đến u và w, cùng một khuyên tại v, thì:

\[
\deg(v)=1+1+2=4.
\]

Quy tắc tính khuyên hai lần là cần thiết để bổ đề bắt tay vẫn đúng cho đa đồ thị vô hướng.

## 3. Bậc vào và bậc ra trong đồ thị có hướng

Đồ thị có hướng gồm các đỉnh và các cung (arcs). Mỗi cung có một hướng từ đỉnh nguồn đến đỉnh đích. Một cung từ u đến v được viết `u→v`.

Với một đỉnh v:

- **Bậc ra** `deg⁺(v)` là số cung đi ra từ v.
- **Bậc vào** `deg⁻(v)` là số cung đi vào v.

Nếu có hai cung `v→u` và `v→w`, thì chúng đóng góp 2 vào bậc ra của v. Nếu có các cung `u→v`, `w→v` thì chúng đóng góp 2 vào bậc vào của v.

### Ví dụ

Xét đồ thị có hướng với tập cung:

\[
A\to B,\quad A\to C,\quad C\to A,\quad
C\to B,\quad B\to C.
\]

Ta đếm được:

| Đỉnh | Cung đi vào | Bậc vào | Cung đi ra | Bậc ra |
|---|---|---:|---|---:|
| A | C→A | 1 | A→B, A→C | 2 |
| B | A→B, C→B | 2 | B→C | 1 |
| C | A→C, B→C | 2 | C→A, C→B | 2 |

Tổng bậc vào là:

\[
1+2+2=5.
\]

Tổng bậc ra cũng là:

\[
2+1+2=5.
\]

Đây chính là số cung của đồ thị. Mỗi cung có đúng một đỉnh nguồn và một đỉnh đích, nên đóng góp một lần vào tổng bậc ra và một lần vào tổng bậc vào.

### Khuyên trong đồ thị có hướng

Một khuyên có hướng tại v là cung `v→v`. Nó đóng góp:

\[
1\text{ vào }\deg^-(v),\qquad
1\text{ vào }\deg^+(v).
\]

Nếu định nghĩa bậc tổng của đỉnh có hướng là:

\[
\deg(v)=\deg^-(v)+\deg^+(v),
\]

thì một khuyên đóng góp 2 vào bậc tổng. Cần ghi rõ đang dùng bậc vào, bậc ra hay bậc tổng để tránh đếm sai.

## 4. Bổ đề bắt tay

**Bổ đề bắt tay** (Handshaking Lemma) phát biểu:

Với đồ thị vô hướng hữu hạn `G=(V,E)`:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Nói cách khác, tổng bậc của tất cả các đỉnh bằng hai lần số cạnh.

### Chứng minh bằng cách đếm hai lần

Xét tập các cặp `(v,e)` sao cho đỉnh v là một đầu mút của cạnh e. Ta gọi mỗi cặp như vậy là một **liên thuộc đỉnh-cạnh** hay một lần xuất hiện của đầu mút cạnh.

Đếm số cặp theo đỉnh:

- Với một đỉnh v, số cạnh liên thuộc với v, tính theo số đầu mút, chính là `deg(v)`.
- Cộng trên mọi đỉnh, ta được `Σᵥ deg(v)`.

Đếm cùng tập cặp theo cạnh:

- Mỗi cạnh có đúng hai đầu mút.
- Vì vậy mỗi cạnh đóng góp đúng hai lần xuất hiện đầu mút.
- Có `|E|` cạnh nên tổng là `2|E|`.

Hai cách đếm cùng một tập đối tượng, do đó:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

Nếu có khuyên, hai đầu mút của khuyên trùng tên đỉnh nhưng vẫn là hai đầu mút của cạnh; vì vậy khuyên được tính hai lần trong bậc và chứng minh vẫn đúng.

## 5. Hệ quả: số đỉnh bậc lẻ luôn chẵn

Từ bổ đề bắt tay:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

Vế phải là số chẵn, nên tổng bậc của mọi đỉnh là số chẵn.

Chia các đỉnh thành hai nhóm:

- Đỉnh có bậc chẵn.
- Đỉnh có bậc lẻ.

Tổng bậc của nhóm đỉnh chẵn là số chẵn. Vì tổng bậc của toàn bộ đồ thị là chẵn, tổng bậc của nhóm đỉnh lẻ cũng phải chẵn.

Mỗi số lẻ có phần dư 1 khi chia cho 2. Tổng của một số lượng số lẻ là chẵn khi và chỉ khi số lượng số lẻ là chẵn. Do đó:

\[
\boxed{\text{Số đỉnh có bậc lẻ trong đồ thị vô hướng luôn chẵn.}}
\]

### Các kết luận nhanh

- Một đồ thị hữu hạn không thể có đúng một đỉnh bậc lẻ.
- Đồ thị có thể không có đỉnh bậc lẻ, hoặc có 2, 4, 6, ... đỉnh bậc lẻ.
- Số đỉnh bậc lẻ không nhất thiết bằng 0; chỉ cần số lượng của chúng là chẵn.
- Kết quả đúng với đồ thị vô hướng hữu hạn, kể cả đa đồ thị nếu khuyên được tính hai lần.

Ví dụ ở phần 2 có các bậc `3,2,3,1,1`. Bốn đỉnh A, C, D, E có bậc lẻ, đúng là một số chẵn.

## 6. Tổng bậc và bậc trung bình

Nếu đồ thị vô hướng có n đỉnh và m cạnh, bổ đề bắt tay cho:

\[
\sum_{v\in V}\deg(v)=2m.
\]

Khi `n>0`, **bậc trung bình** là:

\[
\boxed{\overline d=\frac1n\sum_{v\in V}\deg(v)=\frac{2m}{n}.}
\]

Đẳng thức này giúp ước lượng mức kết nối trung bình của mạng. Ví dụ, một đồ thị có 12 đỉnh và 18 cạnh có bậc trung bình:

\[
\overline d=\frac{2\cdot18}{12}=3.
\]

Điều đó không có nghĩa mọi đỉnh đều có bậc 3. Một số đỉnh có thể có bậc cao, một số đỉnh có bậc thấp; chỉ có trung bình bằng 3.

### Giới hạn trong đồ thị đơn

Trong đồ thị đơn vô hướng có n đỉnh:

\[
0\le\deg(v)\le n-1.
\]

Một đỉnh không thể kề với chính nó và chỉ có thể kề với tối đa `n−1` đỉnh còn lại. Cộng các bậc:

\[
2m=\sum_{v\in V}\deg(v)\le n(n-1).
\]

Suy ra:

\[
\boxed{m\le\frac{n(n-1)}2.}
\]

Đây là số cạnh tối đa của đồ thị đơn, đạt được khi mọi cặp đỉnh phân biệt đều được nối với nhau, tức đồ thị đầy đủ `Kₙ`.

## 7. Tổng bậc trong đồ thị có hướng

Cho đồ thị có hướng hữu hạn có n đỉnh và m cung. Mỗi cung có:

- Một đỉnh nguồn, đóng góp 1 vào bậc ra của đỉnh đó.
- Một đỉnh đích, đóng góp 1 vào bậc vào của đỉnh đó.

Do đó:

\[
\boxed{\sum_{v\in V}\deg^+(v)=m,}
\]

và:

\[
\boxed{\sum_{v\in V}\deg^-(v)=m.}
\]

Suy ra:

\[
\boxed{
\sum_{v\in V}\left(\deg^+(v)+\deg^-(v)\right)=2m.
}
\]

Nếu có khuyên, cung đó vẫn có một đầu nguồn và một đầu đích cùng là v; vì thế nó đóng góp một vào bậc ra và một vào bậc vào, các công thức vẫn đúng.

### Ví dụ kiểm tra số cung

Nếu một đồ thị có hướng có các bậc ra lần lượt là `2,1,2`, thì số cung phải là:

\[
m=2+1+2=5.
\]

Tổng bậc vào của đồ thị cũng phải bằng 5. Nếu một bảng mô tả cho tổng bậc vào bằng 4, bảng đó thiếu ít nhất một lần đếm hoặc có cung được ghi không nhất quán.

### Khác biệt giữa đồ thị vô hướng và có hướng

| Đại lượng | Đồ thị vô hướng | Đồ thị có hướng |
|---|---|---|
| Bậc đỉnh | Số đầu mút cạnh liên thuộc | Có bậc vào và bậc ra |
| Tổng bậc | `2m` | Tổng bậc vào `m`, tổng bậc ra `m` |
| Một cạnh/cung đóng góp | 1 cho mỗi đầu mút | 1 cho nguồn và 1 cho đích |
| Khuyên | Đóng góp 2 vào bậc đỉnh | Đóng góp 1 vào bậc vào và 1 vào bậc ra |
| Hệ quả bậc lẻ | Số đỉnh bậc lẻ chẵn | Không có kết luận tương tự trực tiếp cho riêng bậc vào hoặc bậc ra |

## 8. Một số hệ quả và cách kiểm tra tính hợp lệ

### Tổng bậc phải là số chẵn

Nếu được cho một danh sách bậc của đồ thị vô hướng hữu hạn, tổng các số trong danh sách phải chẵn. Nếu tổng là số lẻ, danh sách chắc chắn không thể là dãy bậc của một đồ thị vô hướng.

Ví dụ, danh sách `3,2,2,1` có tổng 8, không vi phạm điều kiện chẵn. Danh sách `3,2,2,2` có tổng 9 nên không thể là dãy bậc của một đồ thị vô hướng.

Điều kiện tổng chẵn là điều kiện cần, không phải điều kiện đủ. Một danh sách có tổng chẵn vẫn có thể không tạo được đồ thị đơn vì có thể vi phạm giới hạn bậc hoặc các ràng buộc cấu trúc khác.

### Bậc lớn nhất và số đỉnh

Trong đồ thị đơn có n đỉnh, mọi bậc phải nằm trong khoảng từ 0 đến `n−1`. Nếu một danh sách có bậc lớn hơn `n−1`, danh sách đó không thể thuộc đồ thị đơn trên n đỉnh.

Nếu đồ thị đơn có ít nhất hai đỉnh, không thể đồng thời có một đỉnh bậc 0 và một đỉnh bậc `n−1`: đỉnh bậc `n−1` phải kề với mọi đỉnh còn lại, trong đó có đỉnh bậc 0, mâu thuẫn.

### Đỉnh bậc lẻ và đường đi

Khi đi qua một cạnh của đồ thị vô hướng, ta đến một đầu mút khác. Trong một đường đi khép kín, mỗi lần đi vào một đỉnh phải được ghép với một lần đi ra; vì thế các đỉnh xuất hiện trong cấu trúc chu trình có số lần liên thuộc theo từng lần đi qua được ghép thành cặp. Ý tưởng chẵn-lẻ này là cơ sở cho các kết quả về đường đi Euler, nơi số đỉnh bậc lẻ quyết định khả năng đi qua mọi cạnh đúng một lần.

Ở mức nhập môn, có thể ghi nhớ hai điều kiện quan trọng:

- Nếu một đồ thị liên thông có đường đi Euler khép kín (chu trình Euler), mọi đỉnh đều có bậc chẵn.
- Nếu một đồ thị liên thông có đúng hai đỉnh bậc lẻ, nó có đường đi Euler mở bắt đầu ở một đỉnh lẻ và kết thúc ở đỉnh lẻ còn lại.

Các điều kiện đầy đủ cho đồ thị không liên thông cần xét riêng các đỉnh có bậc dương; không nên chỉ kiểm tra số đỉnh lẻ mà bỏ qua tính liên thông của phần đồ thị chứa cạnh.

## 9. Ứng dụng trong khoa học máy tính

### Phân tích mạng xã hội

Trong mạng xã hội vô hướng, đỉnh biểu diễn người dùng và cạnh biểu diễn quan hệ hai chiều. Bậc của một đỉnh là số người dùng có quan hệ trực tiếp với người đó.

- Bậc cao có thể chỉ ra một nút có nhiều liên kết.
- Bậc thấp có thể cho thấy một nút ít liên hệ.
- Bậc trung bình mô tả mức kết nối chung của mạng.

Bậc cao không tự động đồng nghĩa với ảnh hưởng cao hoặc vị trí trung tâm theo mọi tiêu chí; các thước đo khác như centrality có thể cần thiết.

### Đồ thị phụ thuộc công việc

Trong đồ thị có hướng mô tả phụ thuộc, cung `u→v` có thể biểu diễn rằng công việc v phụ thuộc vào u. Khi đó:

- Bậc vào của v là số công việc tiền nhiệm trực tiếp.
- Bậc ra của u là số công việc kế tiếp trực tiếp.

Một công việc có bậc vào 0 có thể là công việc bắt đầu; công việc có bậc ra 0 có thể là công việc kết thúc. Điều này chỉ đúng theo mô hình phụ thuộc đã chọn, không có nghĩa mọi đồ thị có hướng đều là đồ thị không chu trình.

### Phân tích tải trong mạng

Trong mạng truyền thông, bậc có thể mô tả số liên kết trực tiếp của một thiết bị. Bậc vào và bậc ra trong đồ thị có hướng có thể mô tả số kênh nhận và gửi kết nối với một nút. Các đại lượng này hỗ trợ kiểm tra cấu trúc mạng, phát hiện nút có mức kết nối bất thường và ước lượng số liên kết.

### Kiểm tra dữ liệu đồ thị

Nếu một chương trình lưu danh sách cạnh và danh sách bậc riêng, bổ đề bắt tay cung cấp một kiểm tra nhất quán:

- Với đồ thị vô hướng, tổng bậc phải bằng hai lần số cạnh.
- Với đồ thị có hướng, tổng bậc vào và tổng bậc ra đều phải bằng số cung.
- Với đồ thị vô hướng, số đỉnh có bậc lẻ phải chẵn.

Những kiểm tra này không chứng minh toàn bộ cấu trúc dữ liệu đúng, nhưng có thể phát hiện lỗi đếm cạnh, lỗi cập nhật bậc hoặc dữ liệu thiếu.

## 10. Ví dụ tổng hợp

Một đồ thị vô hướng đơn có 6 đỉnh và các bậc lần lượt là:

\[
1,2,2,3,3,3.
\]

Tổng bậc:

\[
1+2+2+3+3+3=14.
\]

Theo bổ đề bắt tay, số cạnh là:

\[
m=\frac{14}{2}=7.
\]

Số đỉnh bậc lẻ là bốn đỉnh có bậc 1 hoặc 3, cụ thể là `1,3,3,3`; số lượng là 4, phù hợp với hệ quả số đỉnh bậc lẻ phải chẵn.

Bậc trung bình:

\[
\overline d=\frac{14}{6}=\frac73.
\]

Vì đồ thị đơn có 6 đỉnh nên bậc mỗi đỉnh không vượt quá 5 và số cạnh không vượt quá:

\[
\frac{6\cdot5}{2}=15.
\]

Số cạnh 7 thỏa giới hạn trên. Các kiểm tra này cho thấy dãy bậc không vi phạm những điều kiện cần vừa xét; chúng chưa tự chứng minh rằng tồn tại một đồ thị đơn có đúng dãy bậc đó.

## 11. Quy trình tính bậc và dùng bổ đề bắt tay

Khi nhận một đồ thị hoặc một danh sách cạnh, hãy làm theo các bước:

1. **Xác định loại đồ thị:** vô hướng hay có hướng; đơn hay có khuyên/cạnh song song.
2. **Ghi danh sách đỉnh và cạnh/cung:** bảo đảm mỗi cạnh hoặc cung được đếm đúng một lần trong danh sách.
3. **Tính bậc từng đỉnh:** đồ thị vô hướng đếm đầu mút; đồ thị có hướng tách bậc vào và bậc ra.
4. **Xử lý khuyên:** đồ thị vô hướng tính hai lần vào bậc; đồ thị có hướng tính một lần vào và một lần ra.
5. **Cộng các bậc:** so sánh với `2m` trong đồ thị vô hướng hoặc m cho mỗi tổng vào/ra trong đồ thị có hướng.
6. **Kiểm tra chẵn-lẻ:** số đỉnh bậc lẻ của đồ thị vô hướng phải chẵn.
7. **Tính đại lượng suy ra:** số cạnh, bậc trung bình hoặc giới hạn số cạnh nếu có đủ giả thiết.
8. **Phân biệt điều kiện cần và đủ:** vượt qua kiểm tra tổng bậc chưa đảm bảo dãy bậc có thể được hiện thực hóa thành đồ thị thuộc loại yêu cầu.

| Kiểm tra | Đồ thị vô hướng | Đồ thị có hướng |
|---|---|---|
| Tổng bậc | `2m` | Tổng vào `m`, tổng ra `m` |
| Số đỉnh bậc lẻ | Chẵn | Không suy ra tương tự cho riêng bậc vào/ra |
| Bậc tối đa trong đồ thị đơn | `n−1` | Bậc vào và bậc ra tối đa `n−1` nếu không có khuyên/cung song song |
| Số cạnh/cung | `m=Σdeg/2` | `m=Σdeg⁺=Σdeg⁻` |

## 12. Những lỗi thường gặp

- **Đếm mỗi cạnh một lần trong tổng bậc:** cạnh vô hướng có hai đầu mút nên đóng góp hai vào tổng.
- **Đếm khuyên một lần trong bậc vô hướng:** khuyên đóng góp hai vì có hai đầu mút trùng tại cùng một đỉnh.
- **Nhầm bậc vào với bậc ra:** cung `u→v` đóng góp vào bậc ra của u và bậc vào của v.
- **Cho rằng tổng bậc vào bằng tổng bậc ra là số cạnh nhân hai:** mỗi tổng riêng bằng m; cộng hai tổng mới bằng 2m.
- **Cho rằng mọi đỉnh có bậc bằng nhau:** bổ đề chỉ ràng buộc tổng bậc, không buộc các bậc riêng lẻ bằng nhau.
- **Kết luận dãy bậc hợp lệ chỉ từ tổng chẵn:** tổng chẵn là điều kiện cần, chưa đủ.
- **Quên điều kiện đồ thị đơn:** giới hạn `deg(v)≤n−1` không áp dụng cho đa đồ thị có cạnh song song hoặc khuyên.
- **Áp dụng hệ quả bậc lẻ cho riêng bậc vào của đồ thị có hướng:** định lý chẵn-lẻ phát biểu cho bậc của đồ thị vô hướng.
- **Dùng bậc trung bình như thể mọi đỉnh có bậc đó:** trung bình không mô tả phân bố bậc.
- **Bỏ qua tính liên thông khi nói về đường đi Euler:** số đỉnh bậc lẻ không phải điều kiện duy nhất.

## 13. Bài tập tự kiểm tra

**Bài 1 – Tính bậc.** Một đồ thị vô hướng có các cạnh `AB, AC, AD, BC, CD, DE`. Tính bậc của từng đỉnh và xác định các đỉnh cô lập hoặc đỉnh lá nếu có.

**Bài 2 – Bổ đề bắt tay.** Một đồ thị vô hướng có 9 cạnh. Tổng bậc các đỉnh bằng bao nhiêu? Nếu đồ thị có 6 đỉnh, bậc trung bình là bao nhiêu?

**Bài 3 – Chẵn lẻ.** Có thể tồn tại đồ thị vô hướng hữu hạn có đúng 3 đỉnh bậc lẻ không? Chứng minh câu trả lời bằng bổ đề bắt tay.

**Bài 4 – Kiểm tra dãy bậc.** Dãy `3,2,2,1` có vượt qua điều kiện tổng bậc chẵn không? Dãy `3,2,2,2` có thể là dãy bậc của đồ thị vô hướng không? Giải thích điều kiện cần được dùng.

**Bài 5 – Khuyên.** Một đỉnh có hai cạnh thông thường liên thuộc và một khuyên. Tính bậc của đỉnh. Giải thích vì sao khuyên đóng góp hai.

**Bài 6 – Đồ thị có hướng.** Cho các cung `A→B, A→C, B→C, C→A, C→D, D→B`. Tính bậc vào và bậc ra của từng đỉnh; kiểm tra tổng bậc vào và tổng bậc ra.

**Bài 7 – Giới hạn số cạnh.** Một đồ thị đơn có 8 đỉnh. Số cạnh tối đa là bao nhiêu? Nếu tổng bậc bằng 30 thì đồ thị có bao nhiêu cạnh và bậc trung bình bằng bao nhiêu?

**Bài 8 – Ứng dụng phụ thuộc.** Trong đồ thị có hướng biểu diễn công việc tiền nhiệm, một công việc có bậc vào 0 và bậc ra 4 có ý nghĩa gì? Nêu một công việc có bậc ra 0 có thể đại diện cho điều gì.

**Bài tập tổng hợp:** Một mạng vô hướng đơn có 7 đỉnh. Danh sách bậc được ghi là `4,3,3,2,2,1,1`. Hãy tính tổng bậc và suy ra số cạnh; kiểm tra số đỉnh bậc lẻ; tính bậc trung bình; xác nhận bậc lớn nhất không vượt quá `n−1`; rồi giải thích vì sao các kiểm tra này là điều kiện cần chứ chưa phải chứng minh đầy đủ rằng danh sách bậc được hiện thực hóa bởi một đồ thị đơn.

Bậc đỉnh đo số đầu mút cạnh gắn với một đỉnh; trong đồ thị có hướng, cần tách rõ số cung đi vào và đi ra. Bổ đề bắt tay xuất phát từ việc mỗi cạnh vô hướng có hai đầu mút, nên tổng bậc bằng hai lần số cạnh và số đỉnh bậc lẻ luôn chẵn. Hãy xác định đúng loại đồ thị và quy ước về khuyên trước khi áp dụng các công thức này.
