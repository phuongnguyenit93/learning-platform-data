# Phản ví dụ bằng phép gán giá trị chân lý

## 1. Một trường hợp sai có thể bác bỏ một khẳng định tổng quát

Giả sử có người khẳng định:

\[
(P\lor Q)\Rightarrow(P\land Q)
\]

luôn đúng. Ta không cần liệt kê mọi phép gán để bác bỏ khẳng định đó. Chỉ cần chọn:

\[
P=T,\qquad Q=F.
\]

Khi ấy \(P\lor Q=T\), còn \(P\land Q=F\). Công thức trở thành \(T\Rightarrow F\), nên sai.

Phép gán này là một **phản ví dụ** cho khẳng định công thức hằng đúng. Trong ngôn ngữ ngữ nghĩa logic, nó cũng được gọi là một **phản mô hình**.

Trong chương **Logic mệnh đề** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, kỹ năng tìm phản ví dụ giúp kiểm tra một bước suy luận, phát hiện điều kiện bị thiếu và phân biệt hai công thức tưởng như tương đương.

Sau bài học, bạn nên có thể tìm đúng loại phép gán cần thiết cho từng câu hỏi và trình bày rõ vì sao phép gán đó thật sự bác bỏ khẳng định đang xét.

## 2. Phép gán và phản ví dụ có nghĩa gì?

### 2.1. Phép gán phải nhất quán

Trong logic mệnh đề hai giá trị, một phép gán \(v\) xác định mỗi biến là đúng hoặc sai. Ví dụ:

\[
v(P)=T,\quad v(Q)=F,\quad v(R)=T.
\]

Giá trị của mọi công thức ghép được tính từ phép gán này theo các phép nối logic.

Nếu \(P\) xuất hiện nhiều lần, tất cả các lần xuất hiện phải dùng cùng giá trị trong phép gán. Không thể làm \(P\) đúng ở giả thiết nhưng sai ở kết luận chỉ để tạo phản ví dụ.

### 2.2. Phản ví dụ luôn nhắm tới một khẳng định cụ thể

Một phép gán không tự mang nhãn “phản ví dụ” nếu chưa biết nó bác bỏ điều gì.

Cần phân biệt ba mục tiêu thường gặp:

| Khẳng định cần kiểm tra | Phép gán bác bỏ phải làm gì? |
| --- | --- |
| Công thức \(F\) hằng đúng | Làm \(F\) sai |
| Các giả thiết \(A_1,\ldots,A_k\) suy ra \(B\) | Làm mọi \(A_i\) đúng và \(B\) sai |
| Hai công thức \(F,G\) tương đương | Làm \(F,G\) khác giá trị |

Tìm một dòng làm kết luận sai chưa chắc đã bác bỏ suy luận: các giả thiết ở dòng đó có thể cũng sai.

Tìm một dòng làm cả hai công thức đúng chưa bác bỏ cũng chưa chứng minh được tương đương: cần so sánh tất cả phép gán để xác nhận tương đương, hoặc tìm một phép gán khác nhau để bác bỏ nó.

## 3. Bác bỏ khẳng định hằng đúng

### 3.1. Điều kiện cần tìm

Một công thức \(F\) là hằng đúng nếu:

\[
\forall v,\quad v(F)=T.
\]

Để bác bỏ, cần:

\[
\exists v:\quad v(F)=F.
\]

Chỉ một phép gán như vậy là đủ vì khẳng định ban đầu yêu cầu đúng dưới mọi phép gán.

### 3.2. Ví dụ: điều kiện của kéo theo bị đảo

Xét:

\[
F=(P\Rightarrow Q)\Rightarrow(Q\Rightarrow P).
\]

Muốn \(F\) sai, phép kéo theo ngoài cùng phải có tiền đề đúng và kết luận sai:

\[
P\Rightarrow Q=T,
\qquad Q\Rightarrow P=F.
\]

Muốn \(Q\Rightarrow P\) sai, bắt buộc:

\[
Q=T,\qquad P=F.
\]

Kiểm tra lại:

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \(Q\Rightarrow P\) | \(F\) |
| --- | --- | --- | --- | --- |
| F | T | T | F | F |

Vậy \(F\) không hằng đúng.

Điều này không nói \(F\) luôn sai. Chẳng hạn \(P=T,Q=T\) làm \(F\) đúng. “Không hằng đúng” và “hằng sai” là hai kết luận khác nhau.

## 4. Bác bỏ tính hợp lệ của một suy luận

### 4.1. Phải giữ mọi giả thiết đúng

Suy luận:

\[
A_1,\ldots,A_k\quad\therefore\quad B
\]

hợp lệ nếu không có phép gán nào làm tất cả giả thiết đúng mà kết luận sai.

Một phản mô hình phải đồng thời thỏa:

\[
v(A_1)=\cdots=v(A_k)=T,
\qquad v(B)=F.
\]

Đây là tiêu chuẩn kiểm tra, không phải tùy chọn trình bày.

### 4.2. Ví dụ: khẳng định hậu kiện

Xét suy luận không hợp lệ:

\[
P\Rightarrow Q,\qquad Q
\quad\therefore\quad P.
\]

Muốn kết luận \(P\) sai, chọn \(P=F\). Muốn giả thiết thứ hai đúng, chọn \(Q=T\). Khi đó giả thiết thứ nhất cũng đúng vì \(F\Rightarrow T=T\).

| \(P\) | \(Q\) | Giả thiết \(P\Rightarrow Q\) | Giả thiết \(Q\) | Kết luận \(P\) |
| --- | --- | --- | --- | --- |
| F | T | T | T | F |

Dòng này là một phản mô hình hoàn chỉnh.

Có thể diễn giải: “Là quản trị viên thì có quyền sửa; người này có quyền sửa; vậy người này là quản trị viên.” Người đó có thể là chủ tài liệu được cấp quyền mà không phải quản trị viên. Muốn dùng cách diễn giải này làm phản ví dụ thực tế, mô hình quyền phải thực sự cho phép trường hợp ấy.

### 4.3. Một dòng không đạt yêu cầu

Chọn \(P=F,Q=F\) cũng làm kết luận \(P\) sai. Nhưng giả thiết \(Q\) lúc này sai, nên dòng đó không bác bỏ suy luận.

Một suy luận hợp lệ chỉ bảo đảm kết luận khi các giả thiết cùng đúng. Nó không cam kết kết luận trên các dòng không thỏa giả thiết.

### 4.4. Gộp việc tìm phản mô hình thành một công thức

Các điều kiện cần tìm có thể viết thành:

\[
A_1\land\cdots\land A_k\land\neg B.
\]

Nếu công thức này thỏa được, một phép gán làm nó đúng chính là phản mô hình. Nếu chứng minh nó không thỏa được, suy luận hợp lệ.

Do đó:

\[
A_1,\ldots,A_k\models B
\]

khi và chỉ khi:

\[
A_1\land\cdots\land A_k\land\neg B
\]

không thỏa được. Ký hiệu \(\models\) ở đây nói về việc kết luận được bảo đảm về ngữ nghĩa bởi các giả thiết.

## 5. Bác bỏ tương đương logic

### 5.1. Hai hướng khác nhau đều có thể tạo phản ví dụ

Hai công thức \(F,G\) tương đương nếu nhận cùng giá trị dưới mọi phép gán.

Để bác bỏ, tìm một trong hai kiểu:

\[
v(F)=T,\quad v(G)=F,
\]

hoặc:

\[
v(F)=F,\quad v(G)=T.
\]

Tương đương với việc tìm phép gán làm công thức sau đúng:

\[
(F\land\neg G)\lor(\neg F\land G).
\]

Đây là điều kiện “hai giá trị khác nhau”.

### 5.2. Ví dụ lỗi dấu ngoặc trong quy tắc quyền

So sánh:

\[
F=(L\land O)\lor A
\]

và:

\[
G=L\land(O\lor A),
\]

trong đó \(L\) là đã đăng nhập, \(O\) là chủ tài liệu và \(A\) là quản trị viên.

Chọn:

\[
L=F,\quad O=F,\quad A=T.
\]

Khi đó:

\[
F=(F\land F)\lor T=T,
\]

\[
G=F\land(F\lor T)=F.
\]

Hai công thức không tương đương. Công thức đầu chấp nhận một quản trị viên chưa đăng nhập; công thức sau không chấp nhận phép gán đó.

Phản ví dụ chỉ ra chính xác hành vi khác nhau, giúp người đọc đánh giá dấu ngoặc nào phù hợp yêu cầu. Nó không tự quyết định yêu cầu nghiệp vụ phải là gì.

## 6. Tìm ngược từ giá trị muốn đạt

Thử ngẫu nhiên có thể tìm được phản ví dụ nhỏ, nhưng với công thức dài sẽ dễ bỏ sót. Một cách có hệ thống là bắt đầu từ giá trị muốn công thức nhận, rồi suy ra các yêu cầu cho công thức con.

### 6.1. Quy tắc ép giá trị

| Công thức | Muốn đúng | Muốn sai |
| --- | --- | --- |
| \(\neg A\) | \(A=F\) | \(A=T\) |
| \(A\land B\) | Cả \(A,B\) đều T | Ít nhất một phía F |
| \(A\lor B\) | Ít nhất một phía T | Cả \(A,B\) đều F |
| \(A\Rightarrow B\) | \(A=F\) hoặc \(B=T\) | \(A=T,B=F\) |
| \(A\Leftrightarrow B\) | Hai phía cùng giá trị | Hai phía khác giá trị |

Một số yêu cầu ép được ngay giá trị của cả hai phía. Một số khác tạo nhiều lựa chọn; khi ấy cần chia nhánh và giữ nhất quán với các điều kiện đã có.

### 6.2. Không gán lại một biến trái với quyết định trước

Nếu một nhánh đòi \(P=T\) nhưng một điều kiện khác đòi \(P=F\), nhánh đó không thể cho phép gán hợp lệ. Cần quay lại lựa chọn trước hoặc kết luận nhánh không khả thi.

Không được giải quyết xung đột bằng cách cho hai lần xuất hiện của \(P\) mang hai giá trị khác nhau.

### 6.3. Ví dụ có giả thiết bị thiếu

Xét suy luận:

\[
P\Rightarrow(Q\lor R),\qquad\neg Q
\quad\therefore\quad R.
\]

Tìm phản mô hình:

1. Muốn kết luận sai, đặt \(R=F\).
2. Muốn \(\neg Q\) đúng, đặt \(Q=F\).
3. Khi đó \(Q\lor R=F\).
4. Muốn \(P\Rightarrow(Q\lor R)\) vẫn đúng với hậu kiện F, đặt \(P=F\).

Thu được:

\[
P=F,\quad Q=F,\quad R=F.
\]

Kiểm tra:

| \(P\) | \(Q\) | \(R\) | \(P\Rightarrow(Q\lor R)\) | \(\neg Q\) | \(R\) |
| --- | --- | --- | --- | --- | --- |
| F | F | F | T | T | F |

Suy luận không hợp lệ. Sai sót là từ một quy tắc có điều kiện, người viết đã dùng hậu kiện như thể tiền đề \(P\) đã được xác nhận.

## 7. Khi không thể tạo phản ví dụ

### 7.1. Thêm đúng giả thiết có thể loại phản mô hình

Thêm \(P\) vào suy luận vừa xét:

\[
P\Rightarrow(Q\lor R),\qquad\neg Q,\qquad P
\quad\therefore\quad R.
\]

Giả sử có phản mô hình. Khi đó:

- Kết luận sai cho \(R=F\).
- Giả thiết \(\neg Q\) đúng cho \(Q=F\).
- Giả thiết \(P\) đúng cho \(P=T\).

Nhưng \(P=T\), \(Q\lor R=F\) làm giả thiết \(P\Rightarrow(Q\lor R)\) sai. Điều này trái với yêu cầu mọi giả thiết cùng đúng.

Các yêu cầu bắt buộc dẫn tới xung đột, nên không có phản mô hình. Suy luận có thêm \(P\) là hợp lệ.

### 7.2. “Tôi chưa tìm ra” khác với “không tồn tại”

Nếu chỉ thử vài phép gán mà chưa thấy phản ví dụ, chưa thể kết luận suy luận hợp lệ.

Có thể xác nhận không tồn tại phản mô hình bằng cách:

- Liệt kê toàn bộ các phép gán liên quan.
- Lập luận cho thấy mọi nhánh khả dĩ đều mâu thuẫn.
- Dùng một phương pháp suy luận đúng và đầy đủ cho bài toán đang xét.

Trong ví dụ trên, mỗi giá trị \(P,Q,R\) đều bị ép bởi điều kiện phản mô hình, nên việc phát hiện xung đột đã bao phủ toàn bộ khả năng.

### 7.3. Không có phản mô hình vì các giả thiết mâu thuẫn

Giả sử các giả thiết là \(P\) và \(\neg P\). Không phép gán nào làm cả hai đúng. Vì thế, không thể có phép gán làm mọi giả thiết đúng và một kết luận \(Q\) sai.

Theo tiêu chuẩn ngữ nghĩa cổ điển, suy luận từ các giả thiết ấy tới \(Q\) hợp lệ. Điều này không chứng minh các giả thiết có thể xảy ra trong thực tế.

Khi kiểm tra đặc tả, cần tách hai câu hỏi:

1. Các giả thiết có đồng thời thỏa được không?
2. Trên các trường hợp thỏa giả thiết, kết luận có được bảo đảm không?

Một đặc tả không có trạng thái hợp lệ có thể vượt qua câu hỏi thứ hai theo cách rỗng, trong khi câu hỏi thứ nhất bộc lộ vấn đề cần sửa.

## 8. Một phép gán trừu tượng có hiện thực được trong miền bài toán không?

Bảng chân trị coi các ký hiệu mệnh đề là các biến Boolean được gán giá trị. Nhưng khi gắn chúng với các tính chất cụ thể, có thể có ràng buộc bổ sung.

Ví dụ trên số thực:

\[
P(x):x>5,
\qquad Q(x):x>0.
\]

Ở mức công thức mệnh đề, phép gán \(P=T,Q=F\) làm \(P\Rightarrow Q\) sai. Nhưng không có số thực \(x\) nào thỏa \(x>5\) và \(x\le0\).

Vì vậy:

- \(P\Rightarrow Q\) không phải hằng đúng chỉ dựa vào cấu trúc mệnh đề.
- Phát biểu cụ thể “với mọi số thực \(x\), \(x>5\Rightarrow x>0\)” vẫn đúng nhờ quan hệ giữa các điều kiện số học.

Muốn bác bỏ một phát biểu trong miền cụ thể, phản ví dụ phải thỏa cả các ràng buộc của miền. Nếu dùng một phép gán không thể hiện thực hóa, ta mới chỉ chỉ ra rằng công thức không hằng đúng trong logic mệnh đề độc lập, chưa bác bỏ phát biểu số học.

Tương tự, khi phân tích trạng thái phần mềm, cần nêu rõ những tổ hợp trạng thái nào bị bất biến hệ thống loại trừ. Không nên âm thầm thêm hoặc bỏ các ràng buộc để làm cho một phản ví dụ có vẻ hợp lệ.

## 9. Liệt kê phản mô hình bằng một đoạn mã nhỏ

Với hai biến, có thể kiểm tra toàn bộ bốn phép gán. Ví dụ tìm phản mô hình cho:

\[
P\Rightarrow Q,\quad Q\quad\therefore\quad P.
\]

```java
for (int mask = 0; mask < 4; mask++) {
    boolean p = (mask & 2) != 0;
    boolean q = (mask & 1) != 0;

    boolean premise1 = !p || q;
    boolean premise2 = q;
    boolean conclusion = p;

    if (premise1 && premise2 && !conclusion) {
        System.out.printf("Counterexample: p=%b, q=%b%n", p, q);
        break;
    }
}
```

Điều kiện trong `if` chính là “mọi giả thiết đúng và kết luận sai”. Mã không chỉ tìm một dòng làm kết luận sai.

Đối với \(n\) biến, có \(2^n\) phép gán, nên việc liệt kê toàn bộ tăng nhanh. Tìm ngược theo cấu trúc giúp giảm thử nghiệm không cần thiết trong các ví dụ nhỏ; với bài toán lớn hơn, cần các phương pháp tổ chức tìm kiếm phù hợp.

Đoạn mã này đánh giá những giá trị Boolean thuần túy. Nếu thay biến bằng các lời gọi hàm có tác dụng phụ hoặc trạng thái thay đổi giữa các lần gọi, phải mô hình hóa lại hành vi thay vì mặc định đó vẫn là cùng một phép gán.

## 10. Trình bày một phản ví dụ để người khác kiểm tra được

Một báo cáo phản ví dụ tốt có bốn phần:

1. **Khẳng định bị bác bỏ.** Ví dụ: “suy luận từ \(P\Rightarrow Q\) và \(Q\) tới \(P\) hợp lệ”.
2. **Phép gán cụ thể.** Ví dụ: \(P=F,Q=T\).
3. **Đánh giá các phần liên quan.** Hai giả thiết T, kết luận F.
4. **Kết luận đúng phạm vi.** Suy luận không hợp lệ; không phải “mọi trường hợp áp dụng suy luận đều cho kết quả sai”.

Có thể trình bày bằng một dòng bảng, một chuỗi tính toán hoặc câu chữ ngắn gọn. Chỉ đưa ra các giá trị T/F mà không giải thích chúng làm gì sẽ khiến người đọc phải tự dựng lại mục tiêu kiểm tra.

### Phép gán từng phần

Đôi khi chỉ cần cố định một vài biến để bảo đảm công thức sai. Ví dụ \(P=F\) đã đủ làm \(P\land Q\) sai, bất kể \(Q\).

Đó là một mô tả gọn của nhiều phản ví dụ. Khi cần một phép gán đầy đủ, có thể chọn thêm \(Q=T\) hoặc \(Q=F\) và ghi rõ lựa chọn. Với suy luận có nhiều giả thiết, những biến chưa gán vẫn phải có khả năng hoàn thiện sao cho mọi giả thiết đúng.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao không đủ hoặc không đúng? |
| --- | --- |
| Chỉ làm kết luận sai | Có thể một giả thiết cũng sai, nên chưa phải phản mô hình của suy luận |
| Làm tất cả giả thiết sai | Suy luận chỉ bảo đảm kết luận khi giả thiết cùng đúng |
| Cho cùng biến hai giá trị ở hai chỗ | Không tồn tại phép gán nhất quán như vậy |
| Một dòng làm công thức sai rồi kết luận công thức hằng sai | Chỉ chứng minh được không hằng đúng; hằng sai đòi mọi dòng đều sai |
| Một dòng làm hai công thức cùng đúng rồi kết luận tương đương | Tương đương đòi cùng giá trị trên mọi phép gán |
| Không tìm thấy sau vài lần thử rồi kết luận hợp lệ | Cần tìm kiếm đầy đủ hoặc chứng minh không tồn tại phản mô hình |
| Dùng phép gán trái ràng buộc miền làm phản ví dụ thực tế | Phản ví dụ cụ thể phải thuộc miền và thỏa các giả thiết liên quan |
| Phản ví dụ bác bỏ bản cũ rồi tự coi bản sửa đã đúng | Khẳng định sau khi sửa vẫn cần kiểm tra hoặc chứng minh riêng |

## 12. Tự kiểm tra

### Câu 1

Tìm phép gán bác bỏ khẳng định \(P\lor Q\) hằng đúng.

**Gợi ý trả lời:** \(P=F,Q=F\), khi đó công thức F.

### Câu 2

Tìm phản mô hình cho suy luận \(P\Rightarrow Q,\neg P\therefore\neg Q\).

**Gợi ý trả lời:** \(P=F,Q=T\). Kéo theo đúng, \(\neg P\) đúng, nhưng \(\neg Q\) sai.

### Câu 3

Phép gán \(P=F,Q=F\) có bác bỏ suy luận \(P\Rightarrow Q,P\therefore Q\) không?

**Gợi ý trả lời:** Không. Giả thiết \(P\) sai. Thực tế suy luận này hợp lệ và không có phản mô hình.

### Câu 4

Tìm một phép gán làm \(P\land Q\) và \(P\lor Q\) khác giá trị.

**Gợi ý trả lời:** \(P=T,Q=F\): phép hội F, phép tuyển T. Đảo hai giá trị cũng được.

### Câu 5

Với suy luận \(P\lor Q,\neg P\therefore Q\), thử ép kết luận sai. Điều gì xảy ra?

**Gợi ý trả lời:** \(Q=F\); giả thiết \(\neg P\) buộc \(P=F\); khi đó \(P\lor Q=F\), trái yêu cầu giả thiết phải đúng. Không có phản mô hình; suy luận hợp lệ.

### Câu 6

Một phép gán làm \((P\Rightarrow Q)\land P\land\neg Q\) đúng sẽ có ý nghĩa gì?

**Gợi ý trả lời:** Nó sẽ là phản mô hình cho suy luận \(P\Rightarrow Q,P\therefore Q\). Nhưng công thức này không thỏa được: \(P\) đúng và \(Q\) sai làm kéo theo sai.

### Câu 7

Đặt \(P(x):x\ge10\), \(Q(x):x\ge0\) trên số nguyên. Phép gán \(P=T,Q=F\) có tạo được phản ví dụ số nguyên cho \(P(x)\Rightarrow Q(x)\) không?

**Gợi ý trả lời:** Không. Không có số nguyên đồng thời ít nhất 10 và nhỏ hơn 0. Phải kiểm tra khả năng hiện thực hóa phép gán trong miền.

Tìm phản ví dụ là tìm một nhân chứng làm khẳng định tổng quát thất bại. Hãy xác định đúng khẳng định, ép đúng các giá trị cần thiết rồi kiểm tra lại toàn bộ điều kiện; khi đó phản ví dụ vừa ngắn gọn vừa đủ sức thuyết phục.