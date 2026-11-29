# Đồ thị phẳng và công thức Euler

## 1. Có thể vẽ đồ thị mà không có cạnh cắt nhau không?

Một đồ thị mô tả quan hệ giữa các đỉnh, còn hình vẽ là một cách đặt cấu trúc ấy lên mặt phẳng. Cùng một đồ thị có thể có hình vẽ nhiều giao cắt và cũng có hình vẽ không giao cắt.

Câu hỏi về **tính phẳng** là:

> Có tồn tại một cách vẽ đồ thị trên mặt phẳng sao cho các cạnh chỉ gặp nhau tại những đầu mút chung hay không?

Trong chương **Lý thuyết đồ thị**, công thức Euler liên kết ba đại lượng của một cách vẽ phẳng: số đỉnh, số cạnh và số miền. Từ đó, ta suy ra những giới hạn giúp chứng minh một số đồ thị không phẳng và hiểu cấu trúc của các đồ thị có thể nhúng trên mặt phẳng.

Bài học sử dụng tập hợp, nguyên lý đếm và lập luận bất biến. Đây là một ví dụ trong nền tảng toán học cho khoa học máy tính về việc điều kiện hình học dẫn đến hệ thức tổ hợp, rồi hỗ trợ phân tích mô hình mạng và cấu trúc dữ liệu.

## 2. Đồ thị phẳng và một phép nhúng phẳng

Một đồ thị là **phẳng** nếu tồn tại cách vẽ thỏa mãn:

- Mỗi đỉnh là một điểm riêng biệt.
- Mỗi cạnh là một đường cong đơn nối hai đầu mút của nó.
- Phần bên trong cạnh không đi qua đỉnh khác.
- Hai cạnh không cắt nhau ở phần bên trong; chúng chỉ có thể gặp tại đầu mút chung.

Cạnh được phép uốn cong. Không bắt buộc mọi cạnh phải là đoạn thẳng trong định nghĩa này.

Cần phân biệt:

- **Đồ thị phẳng:** thuộc tính của cấu trúc trừu tượng; chỉ cần tồn tại ít nhất một cách vẽ phù hợp.
- **Đồ thị được nhúng trên mặt phẳng:** đồ thị đi kèm một cách vẽ không giao cắt cụ thể. Số miền được xét trên phép nhúng này.

Một hình vẽ có giao cắt không đủ chứng minh đồ thị không phẳng. Có thể chỉ cần đổi vị trí đỉnh hoặc uốn cạnh để bỏ các giao cắt.

### Ví dụ: \(K_4\)

Đồ thị đầy đủ bốn đỉnh có sáu cạnh. Nếu đặt bốn đỉnh ở bốn góc hình vuông rồi vẽ cả hai đường chéo, hình có một giao cắt.

Nhưng có thể đặt ba đỉnh ở ba góc tam giác, đặt đỉnh thứ tư bên trong rồi nối nó với ba góc. Ba cạnh ngoài tạo tam giác và ba cạnh trong không cắt nhau. Vì vậy \(K_4\) là đồ thị phẳng.

## 3. Giao cắt không tự trở thành một đỉnh

Giả sử hai cạnh \(AB\) và \(CD\) cắt nhau trên giấy, nhưng không có đỉnh của đồ thị tại điểm cắt. Giao cắt đó không phải một nút kết nối trong mô hình.

Nếu thêm đỉnh \(X\) tại điểm cắt rồi thay hai cạnh bằng:

\[
AX,XB,CX,XD,
\]

ta đã thay đổi đồ thị: số đỉnh tăng 1, số cạnh tăng 2 và xuất hiện khả năng chuyển từ một cạnh sang cạnh kia tại \(X\).

Việc này có thể phù hợp trong một mô hình mạng mới, nhưng không chứng minh đồ thị ban đầu có phép nhúng phẳng. Tính phẳng yêu cầu vẽ chính đồ thị đã cho, không thêm các điểm chuyển tiếp tùy ý tại giao cắt.

## 4. Miền trong một phép nhúng phẳng

Một phép nhúng phẳng chia phần còn lại của mặt phẳng thành các vùng liên thông, gọi là **miền** hoặc **mặt**. Ký hiệu số miền là \(f\).

Phải tính cả **miền ngoài**, là miền không bị chặn.

### Ví dụ

- Một cây được vẽ phẳng không chia mặt phẳng thành các vùng kín: có đúng một miền, là miền ngoài.
- Một chu trình đơn có hai miền: phần trong và phần ngoài.
- Phép nhúng \(K_4\) bằng tam giác ngoài và một đỉnh trong có ba miền tam giác bên trong, cùng miền ngoài, tổng cộng bốn miền.

Miền ngoài là một thành phần bắt buộc của phép đếm, không phải một phần tùy chọn. Quên miền ngoài thường làm công thức Euler sai đúng 1.

### Biên miền không nhất thiết là một chu trình đơn

Nếu có một cạnh cầu nối hai phần của đồ thị, hai phía của cạnh đó có thể cùng thuộc một miền. Khi đi quanh biên miền, cạnh cầu có thể xuất hiện hai lần.

Vì vậy không nên đồng nhất mọi miền với một chu trình không lặp cạnh. Sự phân biệt này quan trọng khi đếm độ dài biên các miền.

## 5. Công thức Euler cho đồ thị liên thông

Cho một đồ thị hữu hạn liên thông được nhúng trên mặt phẳng. Đặt:

\[
n=|V|,\qquad m=|E|,\qquad f=\text{số miền, tính cả miền ngoài}.
\]

Khi đó:

\[
\boxed{n-m+f=2.}
\]

Công thức cũng đúng khi đồ thị có khuyên hoặc cạnh song song, nếu chúng được nhúng đúng và số miền được đếm theo phép nhúng. Những giới hạn cạnh ở các phần sau sẽ cần thêm điều kiện đồ thị đơn.

### Kiểm tra trên một số cấu trúc

| Đồ thị liên thông được nhúng phẳng | \(n\) | \(m\) | \(f\) | \(n-m+f\) |
|---|---:|---:|---:|---:|
| Một đỉnh cô lập | 1 | 0 | 1 | 2 |
| Cây bốn đỉnh | 4 | 3 | 1 | 2 |
| Chu trình bốn đỉnh | 4 | 4 | 2 | 2 |
| \(K_4\) | 4 | 6 | 4 | 2 |
| Hai tam giác nối nhau bằng một cạnh cầu | 6 | 7 | 3 | 2 |

Với đồ thị liên thông đã biết là phẳng, có thể suy ra:

\[
\boxed{f=m-n+2.}
\]

Số miền không phụ thuộc vào vị trí cụ thể của các đỉnh trong những phép nhúng phẳng khác nhau, vì \(n,m\) đã cố định. Hình dạng và biên của từng miền vẫn có thể thay đổi.

## 6. Chứng minh Euler bằng cách xóa cạnh trên chu trình

Xét một phép nhúng phẳng liên thông.

### Trường hợp cơ sở: cây

Nếu đồ thị không chứa chu trình thì nó là cây. Cây có:

\[
m=n-1,
\]

và không bao kín miền nào nên \(f=1\). Vì vậy:

\[
n-m+f=n-(n-1)+1=2.
\]

### Bước biến đổi

Nếu đồ thị còn chu trình, chọn một cạnh nằm trên chu trình và xóa nó.

- Số đỉnh \(n\) không đổi.
- Số cạnh \(m\) giảm 1.
- Đồ thị vẫn liên thông vì hai đầu cạnh còn nối được qua phần còn lại của chu trình.
- Hai miền hai bên cạnh được nhập thành một, nên \(f\) giảm 1.

Do đó giá trị \(n-m+f\) không đổi:

\[
n-(m-1)+(f-1)=n-m+f.
\]

Lặp lại đến khi còn một cây. Vì giá trị cuối cùng bằng 2 và mỗi bước bảo toàn nó, giá trị ban đầu cũng bằng 2.

Không được xóa tùy ý một cạnh cầu rồi vẫn cho rằng số miền giảm 1. Xóa cầu làm tăng số thành phần liên thông và không nhập hai miền khác nhau. Đây là lý do bước chứng minh chọn cạnh thuộc chu trình.

## 7. Phiên bản cho đồ thị không liên thông

Nếu một đồ thị được nhúng phẳng có \(c\) thành phần liên thông, công thức tổng quát là:

\[
\boxed{n-m+f=1+c.}
\]

Khi \(c=1\), ta nhận lại công thức Euler quen thuộc.

### Giải thích bằng cách nối các thành phần

Với ít nhất một đỉnh, có thể thêm \(c-1\) cạnh không giao cắt để nối các thành phần thành một đồ thị liên thông. Mỗi cạnh mới nối hai thành phần nên không chia một miền thành hai; số miền giữ nguyên.

Đồ thị mới có \(m+c-1\) cạnh. Áp dụng Euler:

\[
n-(m+c-1)+f=2,
\]

suy ra \(n-m+f=1+c\).

Ví dụ, hai tam giác rời nhau có \(n=6,m=6,c=2\). Có hai miền trong và một miền ngoài chung, nên \(f=3\):

\[
6-6+3=3=1+2.
\]

Nếu đồ thị không có đỉnh, ta có \(n=m=c=0\) và mặt phẳng còn nguyên một miền, \(f=1\), cũng phù hợp công thức tổng quát.

Không được cộng riêng số miền ngoài của từng thành phần như thể chúng luôn là những miền khác nhau của mặt phẳng chung.

## 8. Tổng độ dài biên các miền

Trong một phép nhúng phẳng, mỗi cạnh có hai phía. Khi cộng số lần cạnh xuất hiện trên biên tất cả các miền, mỗi cạnh được tính đúng hai lần:

\[
\boxed{\sum_{F}\ell(F)=2m.}
\]

Ở đây \(\ell(F)\) là độ dài biên miền \(F\), tính các lần xuất hiện của cạnh. Nếu cùng một cạnh nằm hai lần trên biên một miền, phải tính cả hai lần.

Ví dụ, một cây có một miền duy nhất. Khi đi quanh biên miền đó, mỗi cạnh được gặp từ hai phía, nên tổng độ dài biên bằng \(2m\), dù cây không có chu trình.

Đẳng thức này là một phép đếm hai cách tương tự bổ đề bắt tay: thay vì đếm đầu mút của cạnh, ta đếm các phía cạnh trên biên miền.

## 9. Giới hạn cạnh của đồ thị phẳng đơn

Với đồ thị phẳng đơn có \(n\ge3\):

\[
\boxed{m\le3n-6.}
\]

### Chứng minh khi đồ thị liên thông

Vì không có khuyên hoặc cạnh song song và có ít nhất ba đỉnh, biên mỗi miền có độ dài ít nhất 3. Điều này tính cả các lần lặp cạnh cầu trên biên miền.

Do đó:

\[
3f\le\sum_F\ell(F)=2m.
\]

Kết hợp với \(f=m-n+2\):

\[
3(m-n+2)\le2m,
\]

suy ra:

\[
m\le3n-6.
\]

Nếu đồ thị không liên thông, có thể thêm các cạnh nối các thành phần thành một đồ thị phẳng đơn liên thông trên cùng tập đỉnh. Đồ thị mới thỏa giới hạn, nên đồ thị ban đầu có ít cạnh hơn hoặc bằng cũng thỏa giới hạn.

### Vai trò của các giả thiết

- \(n\ge3\) là cần thiết cho dạng bất đẳng thức này.
- Nếu cho phép cạnh song song, có thể thêm nhiều cạnh giữa cùng hai đỉnh và không còn giới hạn \(3n-6\).
- Khuyên có thể tạo miền biên độ dài 1, làm mất bước \(3f\le2m\).

Công thức Euler có phạm vi rộng hơn bất đẳng thức cạnh. Không được chuyển các giả thiết của kết quả này sang kết quả khác một cách tự động.

## 10. Dùng giới hạn cạnh để chứng minh \(K_5\) không phẳng

Đồ thị đầy đủ \(K_5\) có:

\[
n=5,\qquad m=\binom52=10.
\]

Nếu phẳng, vì là đồ thị đơn và \(n\ge3\), nó phải thỏa:

\[
m\le3n-6=9.
\]

Nhưng \(10>9\), mâu thuẫn. Do đó:

\[
\boxed{K_5\text{ không phẳng}.}
\]

Đây là chứng minh về mọi cách vẽ có thể có. Ta không cần thử từng hình rồi tìm giao cắt; chỉ cần một điều kiện cần mà đồ thị vi phạm.

## 11. Giới hạn mạnh hơn khi không có tam giác

Nếu đồ thị phẳng đơn có \(n\ge3\) và không chứa tam giác, thì:

\[
\boxed{m\le2n-4.}
\]

Trong trường hợp liên thông, biên mỗi miền có độ dài ít nhất 4. Kết hợp:

\[
4f\le2m
\]

với Euler:

\[
4(m-n+2)\le2m,
\]

ta nhận được \(m\le2n-4\). Trường hợp không liên thông được mở rộng bằng cách thêm cạnh nối các thành phần; các cạnh mới là cầu nên không tạo tam giác.

Đồ thị hai phía không có chu trình lẻ, đặc biệt không có tam giác. Vì vậy mọi đồ thị phẳng đơn hai phía với \(n\ge3\) đều thỏa giới hạn này.

### Áp dụng cho \(K_{3,3}\)

Đồ thị hai phía đầy đủ \(K_{3,3}\) có:

\[
n=6,\qquad m=3\cdot3=9.
\]

Nếu phẳng, nó phải thỏa:

\[
m\le2n-4=8.
\]

Vì \(9>8\), suy ra:

\[
\boxed{K_{3,3}\text{ không phẳng}.}
\]

Bất đẳng thức thông thường \(m\le3n-6\) không bác bỏ được đồ thị này, vì \(9\le12\). Việc sử dụng thêm cấu trúc hai phía tạo một điều kiện cần mạnh hơn.

## 12. Điều kiện cần không phải điều kiện đủ

Nếu một đồ thị vi phạm \(m\le3n-6\), nó chắc chắn không phẳng. Nhưng thỏa bất đẳng thức không bảo đảm phẳng.

Chính \(K_{3,3}\) là phản ví dụ:

\[
9\le3\cdot6-6=12,
\]

nhưng nó không phẳng.

Tương tự, lấy biểu thức \(f=m-n+2\) và thu được một số nguyên dương không tạo ra phép nhúng. Ta chỉ có quyền diễn giải số đó là số miền sau khi đã có hoặc đã biết tồn tại phép nhúng phẳng liên thông.

Công thức Euler dùng để tính và suy ra điều kiện từ tính phẳng; nó không tự là một phép kiểm tra đầy đủ tính phẳng cho đồ thị tùy ý.

Để chứng minh một đồ thị phẳng trong bài toán nhỏ, một cách trực tiếp là đưa ra một phép nhúng không giao cắt và kiểm tra nó. Để chứng minh không phẳng, có thể tìm một mâu thuẫn từ những điều kiện cần phù hợp.

## 13. Hệ quả về bậc đỉnh

Cho đồ thị phẳng đơn với \(n\ge3\). Từ bổ đề bắt tay và giới hạn cạnh:

\[
\frac1n\sum_{v\in V}\deg(v)
=\frac{2m}{n}
\le6-\frac{12}{n}<6.
\]

Bậc trung bình nhỏ hơn 6, nên không thể mọi đỉnh đều có bậc ít nhất 6. Vì vậy:

\[
\boxed{\text{Mọi đồ thị phẳng đơn không rỗng đều có một đỉnh bậc không quá 5}.}
\]

Với \(n=1\) hoặc \(n=2\), kết luận cũng đúng trực tiếp.

Tính chất này hữu ích trong chứng minh quy nạp: có thể chọn một đỉnh bậc nhỏ, bỏ nó đi để xử lý đồ thị nhỏ hơn, rồi xét việc thêm lại đỉnh đó.

Nó không có nghĩa mọi đỉnh của đồ thị phẳng đều có bậc không quá 5. Một đồ thị hình sao có thể có đỉnh trung tâm bậc rất lớn nhưng vẫn phẳng.

## 14. Một số phép biến đổi và ảnh hưởng lên Euler

Các phép dưới đây được thực hiện trong một phép nhúng phẳng:

| Phép biến đổi | Thay đổi số đỉnh | Thay đổi số cạnh | Thay đổi số miền |
|---|---:|---:|---:|
| Chèn một đỉnh vào giữa một cạnh | \(+1\) | \(+1\) | 0 |
| Thêm một đỉnh treo bằng một cạnh | \(+1\) | \(+1\) | 0 |
| Thêm cạnh không giao cắt chia một miền thành hai | 0 | \(+1\) | \(+1\) |
| Xóa cạnh trên chu trình | 0 | \(-1\) | \(-1\) |
| Xóa một cạnh cầu | 0 | \(-1\) | 0 |

Dòng cuối làm số thành phần liên thông tăng 1, nên phù hợp công thức tổng quát \(n-m+f=1+c\).

Chèn đỉnh giữa cạnh, gọi là chia nhỏ cạnh, không làm thay đổi khả năng vẽ phẳng: có thể đặt đỉnh mới ngay trên đường cong cạnh; ngược lại có thể nối liền hai đoạn qua đỉnh mới để khôi phục cạnh ban đầu mà không tạo giao cắt.

Bảng giúp kiểm tra lập luận bằng cách theo dõi cả các đại lượng thay đổi, thay vì chỉ ghi nhớ một công thức.

## 15. Ý nghĩa mô hình trong khoa học máy tính

Tính phẳng có thể xuất hiện trong các bài toán bố trí liên kết trên một lớp bề mặt hoặc biểu diễn các vùng kề nhau. Nhưng cần giữ đúng ý nghĩa của điểm giao:

- Nếu các liên kết phải nằm trên một lớp và không được cắt nhau, tính phẳng là điều kiện cấu trúc có liên quan.
- Nếu có thể đi trên nhiều lớp hoặc dùng cầu vượt mà không kết nối tại giao cắt, hình chiếu có giao cắt không nhất thiết biểu diễn một nút chung.
- Nếu vị trí vật lý và độ dài liên kết cũng quan trọng, tính phẳng chỉ là một phần của mô hình; nó không tự tối ưu hóa khoảng cách hoặc chi phí.

Công thức Euler đếm cấu trúc của phép nhúng. Nó không tự nói một bản vẽ cụ thể có phù hợp các ràng buộc hình học bổ sung hay không.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính số miền

Một đồ thị liên thông đã được nhúng phẳng có tám đỉnh và mười hai cạnh. Có bao nhiêu miền?

**Lời giải.**

\[
f=m-n+2=12-8+2=6.
\]

Đã tính miền ngoài.

### Bài 2 — Đồ thị không liên thông

Một phép nhúng phẳng có chín đỉnh, bảy cạnh và ba thành phần liên thông. Tính số miền.

**Lời giải.**

\[
f=1+c-n+m=1+3-9+7=2.
\]

Không dùng công thức liên thông \(n-m+f=2\).

### Bài 3 — Bác bỏ bằng số cạnh

Một đồ thị đơn có bảy đỉnh và mười sáu cạnh. Có thể phẳng không?

**Lời giải.** Nếu phẳng thì phải có \(m\le3n-6=15\). Vì có 16 cạnh, đồ thị không phẳng.

### Bài 4 — Hai phía và phẳng

Một đồ thị đơn hai phía có tám đỉnh và mười ba cạnh. Có thể phẳng không?

**Lời giải.** Nếu phẳng thì \(m\le2n-4=12\). Vì \(13>12\), không thể phẳng.

### Bài 5 — Xóa cầu

Hai tam giác được nối bằng một cạnh cầu, đã được nhúng phẳng. Khi xóa cạnh cầu, số miền thay đổi thế nào?

**Lời giải.** Số miền giữ nguyên, bằng 3. Số cạnh giảm từ 7 xuống 6, số thành phần tăng từ 1 lên 2. Công thức chuyển từ \(6-7+3=2\) sang \(6-6+3=3=1+2\).

Đồ thị phẳng nói về sự tồn tại của một phép nhúng không giao cắt; công thức Euler nói về quan hệ giữa đỉnh, cạnh, miền và thành phần trong phép nhúng đó. Khi sử dụng các cận cạnh, cần giữ đúng điều kiện về tính đơn, số đỉnh và cấu trúc chu trình để kết luận có cơ sở.