# Bảng chân trị và cách đánh giá công thức

## 1. Bảng chân trị trả lời câu hỏi gì?

Một công thức như:

\[
(P\lor Q)\land\neg R
\]

được tạo từ các mệnh đề thành phần và các phép nối logic. Muốn biết công thức đúng hay sai, ta phải biết giá trị của \(P,Q,R\), rồi kết hợp chúng theo đúng cấu trúc công thức.

**Bảng chân trị** liệt kê tất cả các cách gán đúng hoặc sai cho các biến mệnh đề và kết quả của công thức trong từng cách gán. Nó giúp trả lời:

- Công thức đúng trong những trường hợp nào?
- Có trường hợp nào làm nó sai không?
- Hai công thức có luôn cho cùng kết quả không?
- Một kết luận có được bảo đảm khi các giả thiết đều đúng không?

Trong chương **Logic mệnh đề** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, bảng chân trị là cách kiểm tra có hệ thống các biểu thức điều kiện trước khi dùng chúng trong đặc tả, lập luận hoặc chương trình.

Bài này làm việc với logic mệnh đề cổ điển **hai giá trị**: đúng và sai. Các hệ có giá trị “chưa biết” hoặc các quy tắc khác cần bảng phép toán riêng.

## 2. Biến mệnh đề, phép gán và công thức

### 2.1. Biến mệnh đề biểu diễn một khẳng định

Ví dụ:

- \(P\): người dùng là chủ tài liệu.
- \(Q\): người dùng là quản trị viên.
- \(R\): tài khoản đang bị khóa.

Mỗi biến nhận một trong hai giá trị: đúng hoặc sai. Trong các bảng dưới đây:

- \(T\): đúng, từ “true”.
- \(F\): sai, từ “false”.

Một **phép gán** xác định giá trị cho từng biến. Ví dụ:

\[
v(P)=T,\qquad v(Q)=F,\qquad v(R)=F.
\]

Theo phép gán này:

\[
(P\lor Q)\land\neg R
=(T\lor F)\land\neg F
=T\land T
=T.
\]

### 2.2. Một biến xuất hiện nhiều lần vẫn giữ cùng giá trị

Trong công thức:

\[
P\land(P\lor Q),
\]

hai lần xuất hiện của \(P\) phải nhận cùng giá trị trong một dòng. Không được gán lần đầu đúng, lần sau sai.

Công thức này có hai biến phân biệt, \(P,Q\), nên bảng đầy đủ có \(2^2=4\) dòng; không phải tám dòng theo số lần xuất hiện của ký hiệu.

### 2.3. Phân biệt một phép gán với toàn bộ bảng

Đánh giá dưới một phép gán trả lời: “Với những giá trị đầu vào này, kết quả là gì?”

Lập bảng đầy đủ trả lời: “Với mọi tổ hợp giá trị đầu vào có thể có trong mô hình mệnh đề, kết quả là gì?”

Một dòng đúng không đủ để kết luận công thức luôn đúng. Một dòng sai đã đủ để bác bỏ khẳng định rằng công thức đúng dưới mọi phép gán.

## 3. Các phép nối cơ bản

Các ký hiệu thường dùng:

| Ký hiệu | Cách đọc | Ý nghĩa để tính giá trị |
| --- | --- | --- |
| \(\neg P\) | Không \(P\), phủ định \(P\) | Đảo đúng thành sai và sai thành đúng |
| \(P\land Q\) | \(P\) và \(Q\) | Đúng khi cả hai cùng đúng |
| \(P\lor Q\) | \(P\) hoặc \(Q\) | Đúng khi ít nhất một phía đúng |
| \(P\Rightarrow Q\) | Nếu \(P\) thì \(Q\) | Sai chỉ khi \(P\) đúng và \(Q\) sai |
| \(P\Leftrightarrow Q\) | \(P\) khi và chỉ khi \(Q\) | Đúng khi hai phía cùng giá trị |

Bảng tổng hợp cho hai biến:

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) | \(P\Rightarrow Q\) | \(P\Leftrightarrow Q\) |
| --- | --- | --- | --- | --- | --- | --- |
| T | T | F | T | T | T | T |
| T | F | F | F | T | F | F |
| F | T | T | F | T | T | F |
| F | F | T | F | F | T | T |

### 3.1. “Hoặc” ở đây bao gồm trường hợp cả hai đúng

Theo bảng, \(T\lor T=T\). Đây là phép hoặc bao hàm.

Nếu yêu cầu là “đúng chính xác một trong hai điều kiện”, cần phép hoặc loại trừ, thường ký hiệu \(P\oplus Q\). Nó sai khi cả hai cùng đúng hoặc cùng sai. Không được dùng hai loại “hoặc” thay thế nhau mà không kiểm tra nghĩa của yêu cầu.

### 3.2. Kéo theo không đòi giả thiết phải đúng

Mệnh đề \(P\Rightarrow Q\) không khẳng định \(P\) đang đúng. Nó đặt ra yêu cầu: nếu \(P\) đúng thì \(Q\) phải đúng.

Vì vậy, khi \(P=F\), kéo theo có giá trị đúng bất kể \(Q\). Điều này không có nghĩa \(Q\) đã được chứng minh; nó chỉ có nghĩa dòng đó không vi phạm cam kết của kéo theo.

Có thể tính kéo theo bằng công thức tương đương:

\[
P\Rightarrow Q\equiv\neg P\lor Q.
\]

## 4. Lập các dòng đầu vào không bỏ sót

### 4.1. Có \(2^n\) phép gán cho \(n\) biến phân biệt

Mỗi biến có hai lựa chọn độc lập trong bảng mệnh đề đầy đủ. Với \(n\) biến, số dòng là:

\[
\underbrace{2\cdot2\cdots2}_{n\text{ lần}}=2^n.
\]

| Số biến | Số dòng |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 10 | 1.024 |
| 20 | 1.048.576 |

### 4.2. Dùng một thứ tự có quy luật

Với ba biến \(P,Q,R\), có thể dùng thứ tự:

| Dòng | \(P\) | \(Q\) | \(R\) |
| ---: | --- | --- | --- |
| 1 | T | T | T |
| 2 | T | T | F |
| 3 | T | F | T |
| 4 | T | F | F |
| 5 | F | T | T |
| 6 | F | T | F |
| 7 | F | F | T |
| 8 | F | F | F |

Cách tạo cột:

- \(P\) giữ T bốn dòng, rồi F bốn dòng.
- \(Q\) luân phiên hai dòng T, hai dòng F.
- \(R\) luân phiên một dòng T, một dòng F.

Có thể dùng thứ tự ngược lại hoặc thứ tự khác. Điều bắt buộc là mỗi tổ hợp xuất hiện đúng một lần trong bảng đầy đủ và các cột giữ đúng phép gán của từng dòng.

## 5. Tính theo cấu trúc công thức

### 5.1. Ngoặc xác định những phần phải tính cùng nhau

Xét:

\[
F=(P\lor Q)\land\neg R.
\]

Công thức có hai phần trực tiếp là \(P\lor Q\) và \(\neg R\), nối bằng \(\land\).

Có thể hình dung cấu trúc như sau:

```text
             ∧
           /   \
          ∨     ¬
         / \     \
        P   Q     R
```

Tính các nút con trước nút cha:

1. Tính \(P\lor Q\).
2. Tính \(\neg R\).
3. Lấy kết quả hai phần nối bằng \(\land\).

### 5.2. Đặt cột cho các công thức con

| \(P\) | \(Q\) | \(R\) | \(P\lor Q\) | \(\neg R\) | \((P\lor Q)\land\neg R\) |
| --- | --- | --- | --- | --- | --- |
| T | T | T | T | F | F |
| T | T | F | T | T | T |
| T | F | T | T | F | F |
| T | F | F | T | T | T |
| F | T | T | T | F | F |
| F | T | F | T | T | T |
| F | F | T | F | F | F |
| F | F | F | F | T | F |

Ví dụ dòng cuối:

- \(P\lor Q=F\lor F=F\).
- \(\neg R=\neg F=T\).
- Công thức cuối là \(F\land T=F\).

Dòng 6:

- \(P\lor Q=F\lor T=T\).
- \(\neg R=T\).
- Công thức cuối đúng.

Cột trung gian làm rõ chỗ có thể tính sai. Với một công thức dài, tính nhẩm trực tiếp cột cuối thường khó kiểm tra hơn.

### 5.3. Phạm vi phủ định phải rõ

Hai công thức:

\[
\neg(P\lor Q)
\]

và:

\[
(\neg P)\lor Q
\]

khác nhau. Với \(P=T,Q=T\), công thức đầu sai, công thức sau đúng.

Một quy ước ưu tiên thường dùng là phủ định trước, rồi hội, tuyển, kéo theo, tương đương. Tuy nhiên, quy ước trình bày có thể khác nhau; thêm ngoặc là cách làm rõ cấu trúc khi có nguy cơ hiểu nhầm. Không nên coi một chuỗi kéo theo thiếu ngoặc là đã rõ cách nhóm các vế.

## 6. Quy trình đánh giá một công thức bất kỳ

Có thể áp dụng sáu bước:

1. **Liệt kê các biến phân biệt.** Không đếm số lần xuất hiện.
2. **Đọc cấu trúc công thức.** Xác định phép nối ngoài cùng và phạm vi của từng phủ định.
3. **Tạo đủ \(2^n\) phép gán.** Dùng thứ tự có quy luật.
4. **Tạo các cột trung gian.** Mỗi cột chỉ dùng những cột đã có hoặc các biến đầu vào.
5. **Tính từng dòng theo định nghĩa phép nối.** Đặc biệt kiểm tra dòng kéo theo có tiền đề đúng và kết luận sai.
6. **Đọc cột kết quả theo câu hỏi.** Tìm dòng đúng, dòng sai, so sánh cột hoặc kiểm tra các dòng thỏa giả thiết.

Ví dụ với:

\[
H=((P\Rightarrow Q)\land P)\Rightarrow Q,
\]

chọn cột \(P\Rightarrow Q\), rồi \((P\Rightarrow Q)\land P\), cuối cùng \(H\).

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \((P\Rightarrow Q)\land P\) | \(H\) |
| --- | --- | --- | --- | --- |
| T | T | T | T | T |
| T | F | F | F | T |
| F | T | T | F | T |
| F | F | T | F | T |

Ở dòng 2, \(Q\) sai nhưng tiền đề của phép kéo theo ngoài cùng cũng sai, nên \(H\) đúng. Nếu chỉ nhìn cột \(Q\) rồi chép sang cột cuối, ta sẽ tính sai dòng này.

## 7. Phân loại công thức qua cột kết quả

### 7.1. Hằng đúng

Một công thức là **hằng đúng** nếu đúng dưới mọi phép gán.

Ví dụ:

\[
P\lor\neg P.
\]

Công thức \(H\) ở phần trước cũng hằng đúng vì toàn bộ cột cuối đều T.

Hằng đúng là thuộc tính của cấu trúc logic, không phải chỉ đúng do một biến cụ thể được gán giá trị thuận lợi.

### 7.2. Hằng sai

Một công thức là **hằng sai**, hay mâu thuẫn, nếu sai dưới mọi phép gán.

Ví dụ:

\[
P\land\neg P.
\]

Không có phép gán nào làm công thức này đúng.

### 7.3. Công thức có cả dòng đúng và dòng sai

Công thức:

\[
(P\lor Q)\land\neg R
\]

có cả dòng T và F. Nó không hằng đúng và không hằng sai.

Một công thức được gọi là **thỏa được** nếu có ít nhất một phép gán làm nó đúng. Do đó, cả hằng đúng lẫn công thức có lẫn T, F đều thỏa được; hằng sai thì không.

Các câu hỏi có yêu cầu khác nhau:

- “Có thể đúng không?”: tìm ít nhất một dòng T.
- “Luôn đúng không?”: mọi dòng phải T.
- “Có thể sai không?”: tìm ít nhất một dòng F.
- “Không bao giờ đúng?”: mọi dòng phải F.

## 8. Kiểm tra hai công thức có tương đương không

### 8.1. So sánh trên cùng các phép gán

Hai công thức \(A,B\) tương đương logic nếu chúng có cùng giá trị dưới mọi phép gán của các biến liên quan. Ký hiệu thường dùng:

\[
A\equiv B.
\]

Để kiểm tra bằng bảng, đặt cả hai vào một bảng chung rồi so sánh từng dòng.

Ví dụ:

\[
P\Rightarrow Q\equiv\neg P\lor Q.
\]

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \(\neg P\) | \(\neg P\lor Q\) |
| --- | --- | --- | --- | --- |
| T | T | T | F | T |
| T | F | F | F | F |
| F | T | T | T | T |
| F | F | T | T | T |

Hai cột công thức cần so sánh đều có dãy giá trị T, F, T, T, nên tương đương.

Một cách kiểm tra khác là lập cột \(A\Leftrightarrow B\). Nếu cột đó toàn T, hai công thức tương đương.

### 8.2. Một dòng khác nhau đã đủ bác bỏ tương đương

\(P\Rightarrow Q\) không tương đương với \(Q\Rightarrow P\). Chọn \(P=F,Q=T\):

\[
P\Rightarrow Q=T,
\qquad
Q\Rightarrow P=F.
\]

Không cần kiểm tra thêm để bác bỏ khẳng định tương đương, vì điều kiện “cùng giá trị dưới mọi phép gán” đã bị vi phạm.

### 8.3. Không so hai cột có thứ tự dòng khác nhau

Nếu một bảng liệt kê TT, TF, FT, FF, còn bảng khác liệt kê FF, FT, TF, TT, không thể chỉ nhìn chuỗi T/F rồi so vị trí. Hai giá trị được so phải thuộc cùng một phép gán.

Dùng một bảng chung tránh lỗi này.

## 9. Kiểm tra một suy luận có hợp lệ không

Giả sử các giả thiết là \(A_1,\ldots,A_k\), kết luận là \(B\). Suy luận hợp lệ nếu không có phép gán nào làm mọi giả thiết đúng nhưng kết luận sai.

Quy trình dùng bảng:

1. Lập các cột giả thiết và kết luận.
2. Chỉ giữ các dòng mà tất cả giả thiết đều T.
3. Kiểm tra kết luận ở các dòng đó.
4. Nếu có một dòng kết luận F, dòng ấy là phản mô hình của suy luận.

Ví dụ suy luận hợp lệ:

\[
P\Rightarrow Q,\qquad P
\quad\therefore\quad Q.
\]

Trong bảng ở phần 6, chỉ dòng \(P=T,Q=T\) làm đồng thời \(P\Rightarrow Q\) và \(P\) đúng. Ở dòng đó, \(Q\) đúng.

Ngược lại, suy luận:

\[
P\Rightarrow Q,\qquad Q
\quad\therefore\quad P
\]

không hợp lệ. Phép gán \(P=F,Q=T\) làm cả hai giả thiết đúng nhưng kết luận \(P\) sai.

Cũng có thể gộp suy luận thành một công thức:

\[
(A_1\land\cdots\land A_k)\Rightarrow B.
\]

Suy luận hợp lệ khi và chỉ khi công thức này hằng đúng.

## 10. Dùng bảng để kiểm tra điều kiện trong chương trình

### 10.1. Từ chính sách đến công thức

Xét một chính sách giả định dành cho những người dùng đã đăng nhập:

> Người dùng được sửa tài liệu nếu và chỉ nếu họ là chủ tài liệu hoặc quản trị viên, đồng thời tài khoản không bị khóa.

Với cách đặt biến đầu bài:

\[
Allowed=(P\lor Q)\land\neg R.
\]

Bảng ở phần 5 cho thấy chính xác ba phép gán được cho phép:

\[
(P,Q,R)=(T,T,F),(T,F,F),(F,T,F).
\]

Nếu tài khoản bị khóa, mọi dòng có \(R=T\) đều bị từ chối. Nếu tài khoản không bị khóa nhưng không có vai trò phù hợp, dòng \(P=F,Q=F,R=F\) vẫn bị từ chối.

### 10.2. Liệt kê bằng mã cho ví dụ ba biến

Đoạn Java sau dùng ba bit để liệt kê tám phép gán theo thứ tự từ TTT đến FFF:

```java
for (int mask = 7; mask >= 0; mask--) {
    boolean p = (mask & 4) != 0;
    boolean q = (mask & 2) != 0;
    boolean r = (mask & 1) != 0;

    boolean result = (p || q) && !r;
    System.out.printf("%b %b %b -> %b%n", p, q, r, result);
}
```

Đây là cách sinh bảng cho đúng ba biến của ví dụ. Với công thức tổng quát, cần biểu diễn được cấu trúc công thức và đánh giá các nút theo phép nối tương ứng.

Trong Java, kéo theo giữa hai giá trị `boolean` có thể viết là `!p || q`, còn tương đương có thể viết là `p == q`.

### 10.3. Bảng chân trị và thứ tự chạy có vai trò khác nhau

Bảng chân trị mô tả giá trị logic. Trong chương trình, `&&` và `||` còn có cơ chế đoản mạch: một số biểu thức phía sau có thể không được đánh giá.

Nếu các phần là những giá trị Boolean thuần túy đã được xác định, điều này không thay đổi bảng kết quả. Nhưng nếu biểu thức có thay đổi trạng thái, đọc dữ liệu đang biến động hoặc có thể phát sinh lỗi, việc đổi thứ tự và thay công thức cần xét cả hành vi thực thi.

Ví dụ, một điều kiện kiểm tra khác `null` có thể phải được đánh giá trước thao tác truy cập đối tượng. Một tương đương mệnh đề không tự cho phép sắp xếp lại mã bỏ qua điều kiện an toàn đó.

## 11. Khi các biến có ràng buộc từ miền bài toán

Trong bảng mệnh đề đầy đủ, các ký hiệu nguyên tử được xét qua tất cả các phép gán. Tuy nhiên, khi gắn chúng với các tính chất cụ thể, một số tổ hợp có thể không xảy ra trong miền thực tế.

Ví dụ:

- \(P\): \(x>5\).
- \(Q\): \(x>0\).
- Miền: \(x\in\mathbb{R}\).

Không có số thực nào làm \(P=T,Q=F\). Mối liên hệ giữa hai điều kiện tạo ràng buộc \(P\Rightarrow Q\).

Cần phân biệt:

- **Hằng đúng trong logic mệnh đề:** đúng dưới mọi phép gán cho các ký hiệu.
- **Đúng trong miền có ràng buộc:** đúng dưới các phép gán phù hợp với giả thiết miền.

Không nên âm thầm xóa các dòng vì chúng “có vẻ không thực tế”. Nếu bỏ dòng, phải nêu rõ ràng buộc nào loại dòng đó. Có thể giữ bảng đầy đủ rồi chỉ đánh giá kết luận trên các dòng thỏa ràng buộc.

## 12. Giới hạn của cách liệt kê toàn bộ

Bảng chân trị là phương pháp đầy đủ đối với một công thức mệnh đề hữu hạn: mọi phép gán đều được xét. Nhưng số dòng tăng theo \(2^n\).

Nếu một công thức có \(m\) nút trong cấu trúc biểu thức và đánh giá mỗi nút mất thời gian hằng số, tính trực tiếp công thức trên toàn bộ các phép gán có chi phí \(O(2^n m)\). Lưu tất cả các cột của tất cả các dòng còn làm tăng nhu cầu bộ nhớ; đánh giá lần lượt từng dòng có thể giảm lượng dữ liệu cần giữ đồng thời.

Với nhiều biến, có thể cần biến đổi đại số logic hoặc các phương pháp suy luận khác thay vì viết toàn bộ bảng bằng tay. Tuy vậy, với công thức nhỏ, bảng chân trị cho bằng chứng dễ kiểm tra và chỉ rõ phép gán làm một khẳng định thất bại.

## 13. Những lỗi thường gặp

| Lỗi | Cách phòng tránh |
| --- | --- |
| Có ba biến nhưng chỉ ghi sáu hoặc bảy dòng | Kiểm tra đủ \(2^3=8\) tổ hợp và dùng thứ tự có quy luật |
| Cùng một biến nhận hai giá trị trong một dòng | Coi mỗi dòng là một phép gán cố định |
| Nhầm \(\lor\) với hoặc loại trừ | Ghi rõ rằng \(T\lor T=T\) |
| Tính kéo theo sai khi tiền đề F | Chỉ trường hợp T \(\Rightarrow\) F mới sai |
| Phủ định sai phạm vi | Thêm ngoặc và tạo cột cho công thức bị phủ định |
| Tính theo thứ tự xuất hiện thay vì cấu trúc | Xác định công thức con và phép nối ngoài cùng |
| Một dòng đúng nên kết luận hằng đúng | Hằng đúng đòi tất cả các dòng đều T |
| Hai công thức cùng đúng ở một dòng nên kết luận tương đương | Phải so sánh trên mọi phép gán liên quan |
| Kiểm tra suy luận trên cả dòng có giả thiết sai rồi coi đó là phản ví dụ | Phản mô hình phải làm mọi giả thiết đúng và kết luận sai |

## 14. Tự kiểm tra

### Câu 1

Công thức \((P\land Q)\lor(P\land R)\) có bao nhiêu biến phân biệt và bao nhiêu dòng trong bảng đầy đủ?

**Gợi ý trả lời:** Ba biến \(P,Q,R\); tám dòng. Việc \(P\) xuất hiện hai lần không tạo thêm biến.

### Câu 2

Với \(P=F,Q=T,R=F\), tính \(P\lor(Q\land\neg R)\).

**Gợi ý trả lời:** \(\neg R=T\), \(Q\land\neg R=T\), nên kết quả là T.

### Câu 3

Công thức \(P\land\neg P\) có thỏa được không?

**Gợi ý trả lời:** Không. Với \(P=T\), phủ định sai; với \(P=F\), bản thân \(P\) sai. Cột cuối luôn F.

### Câu 4

Tìm một phép gán chứng minh \(P\lor Q\) không tương đương \(P\land Q\).

**Gợi ý trả lời:** Chọn \(P=T,Q=F\). Phép hoặc đúng, phép và sai.

### Câu 5

Một bảng có cột cuối toàn T trừ một dòng F. Công thức có hằng đúng không? Có thỏa được không?

**Gợi ý trả lời:** Không hằng đúng vì có dòng F. Có thỏa được vì có ít nhất một dòng T.

### Câu 6

Muốn bác bỏ suy luận từ \(P\lor Q\) đến \(P\), chọn phép gán nào?

**Gợi ý trả lời:** \(P=F,Q=T\). Giả thiết \(P\lor Q\) đúng nhưng kết luận \(P\) sai.

### Câu 7

Lập bảng để kiểm tra \(\neg(P\lor Q)\equiv\neg P\land\neg Q\).

**Gợi ý trả lời:** Theo thứ tự TT, TF, FT, FF, cả hai cột cần so sánh đều là F, F, F, T. Vì thế chúng tương đương.

Khi lập bảng, hãy giữ ba việc riêng biệt: liệt kê phép gán, tính theo cấu trúc công thức và đọc kết quả theo đúng câu hỏi. Bảng chỉ trở thành một lập luận khi bạn giải thích các dòng của nó xác nhận hoặc bác bỏ khẳng định nào.