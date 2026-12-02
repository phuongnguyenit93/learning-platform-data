# Các luật tương đương logic và luật De Morgan

Một điều kiện có thể được viết theo nhiều cách nhưng vẫn đúng và sai trong cùng những trường hợp. Các luật tương đương logic cho phép chuyển đổi giữa những cách viết đó mà giữ nguyên ý nghĩa.

Trong khoa học máy tính, các phép biến đổi này giúp đọc điều kiện phủ định, rút gọn biểu thức Boolean, kiểm tra đặc tả và giải thích vì sao hai cách kiểm tra cho cùng kết quả. Muốn dùng chúng đúng, cần biết mỗi luật cho phép thay phần nào của biểu thức và trong những giả định nào.

Bài học thuộc chương **Logic mệnh đề** này trình bày các luật cơ bản, hai luật De Morgan và cách lập một chuỗi biến đổi có căn cứ.

## 1. Tương đương logic là giữ nguyên mọi giá trị chân trị

Hai công thức `F` và `G` tương đương logic, viết:

\[
F\equiv G,
\]

khi chúng có cùng giá trị đúng sai với mọi phép gán cho các biến mệnh đề liên quan.

Ví dụ:

\[
P\land Q\equiv Q\land P.
\]

Hai công thức đều đúng khi cả `P,Q` đúng và đều sai trong các trường hợp còn lại.

Trong bài:

- `⊤` là hằng đúng.
- `⊥` là hằng sai.
- `¬` là phủ định.
- `∧` là hội.
- `∨` là tuyển bao hàm.

Ta dùng logic cổ điển hai giá trị. Các luật nói về giá trị chân trị, không tự mô tả thứ tự thực thi, tác dụng phụ hay lỗi đánh giá của một đoạn chương trình.

### 1.1. Tương đương mạnh hơn kéo theo một chiều

Từ:

\[
P\land Q\Rightarrow P,
\]

không thể thay `P ∧ Q` bằng `P` trong mọi ngữ cảnh và cho rằng ý nghĩa được giữ nguyên. Khi `P` đúng, `Q` sai, hai công thức khác giá trị.

Một luật tương đương phải bảo đảm cả hai chiều. Điều này cho phép thay thế công thức mà không mở rộng hoặc thu hẹp những trường hợp được chấp nhận.

### 1.2. Luật đúng với cả công thức ghép

Trong luật:

\[
P\lor Q\equiv Q\lor P,
\]

`P,Q` không bắt buộc là những mệnh đề đơn. Chúng có thể là công thức ghép.

Chẳng hạn, thay `P` bằng `A ∧ B`, thay `Q` bằng `¬C`, ta được:

\[
(A\land B)\lor\neg C
\equiv
\neg C\lor(A\land B).
\]

Cấu trúc của luật được giữ nguyên. Dấu ngoặc giúp nhìn rõ những khối công thức đang đóng vai trò `P,Q`.

## 2. Các luật về hằng đúng, hằng sai và sự lặp

| Nhóm luật | Với hội | Với tuyển |
|---|---|---|
| Phần tử trung hòa | `P ∧ ⊤ ≡ P` | `P ∨ ⊥ ≡ P` |
| Chi phối | `P ∧ ⊥ ≡ ⊥` | `P ∨ ⊤ ≡ ⊤` |
| Lũy đẳng | `P ∧ P ≡ P` | `P ∨ P ≡ P` |
| Mệnh đề và phủ định | `P ∧ ¬P ≡ ⊥` | `P ∨ ¬P ≡ ⊤` |

Thêm hai luật phủ định:

\[
\neg\neg P\equiv P,
\]

\[
\neg\top\equiv\bot,
\qquad
\neg\bot\equiv\top.
\]

### 2.1. Hiểu bằng ý nghĩa thay vì chỉ học tên

- Yêu cầu `P` và một điều luôn đúng không thêm ràng buộc, nên vẫn là `P`.
- Chấp nhận `P` hoặc một điều luôn đúng thì luôn chấp nhận.
- Yêu cầu cùng một điều hai lần không thay đổi điều kiện.
- Một mệnh đề không thể vừa đúng vừa sai trong logic hai giá trị.
- Một mệnh đề hoặc phủ định của nó luôn có một vế đúng.

Tên luật giúp ghi căn cứ, còn ý nghĩa giúp nhận ra vị trí có thể áp dụng.

### 2.2. Ví dụ rút gọn

\[
(P\land\top)\lor\bot
\equiv
P\lor\bot
\equiv
P.
\]

Bước đầu dùng phần tử trung hòa của hội. Bước sau dùng phần tử trung hòa của tuyển.

Không phải mọi biểu thức có nhiều ký hiệu đều phức tạp về ý nghĩa; có những phần không tạo thêm điều kiện.

## 3. Giao hoán và kết hợp

### 3.1. Luật giao hoán

\[
P\land Q\equiv Q\land P,
\]

\[
P\lor Q\equiv Q\lor P.
\]

Đổi thứ tự hai vế không làm thay đổi giá trị chân trị.

Ví dụ, “đã đăng nhập và đang hoạt động” có cùng điều kiện đúng sai với “đang hoạt động và đã đăng nhập”.

### 3.2. Luật kết hợp

\[
(P\land Q)\land R
\equiv
P\land(Q\land R),
\]

\[
(P\lor Q)\lor R
\equiv
P\lor(Q\lor R).
\]

Nếu chỉ có hội, có thể nhóm lại mà không đổi nghĩa. Điều tương tự đúng khi chỉ có tuyển.

Do đó, thường viết:

\[
P\land Q\land R
\quad\text{hoặc}\quad
P\lor Q\lor R.
\]

### 3.3. Không dùng kết hợp để đổi nhóm tùy ý khi trộn phép nối

Nói chung:

\[
P\lor(Q\land R)
\not\equiv
(P\lor Q)\land R.
\]

Chọn `P` đúng, `Q` sai, `R` sai: vế trái đúng, vế phải sai.

Luật kết hợp ở trên chỉ cho phép đổi cách nhóm của cùng phép hội hoặc cùng phép tuyển. Khi trộn hai phép, cần một luật khác như phân phối.

## 4. Hai luật phân phối

Cả hội lẫn tuyển đều có luật phân phối đối với phép còn lại:

\[
P\land(Q\lor R)
\equiv
(P\land Q)\lor(P\land R),
\]

\[
P\lor(Q\land R)
\equiv
(P\lor Q)\land(P\lor R).
\]

Chiều từ trái sang phải thường được gọi là khai triển. Chiều ngược lại thường là đặt nhân tử chung hoặc gom điều kiện.

### 4.1. Ví dụ yêu cầu chung

Giả sử:

- `L`: đã đăng nhập.
- `A`: là quản trị viên.
- `O`: là chủ sở hữu.

Điều kiện:

\[
(L\land A)\lor(L\land O)
\]

tương đương:

\[
L\land(A\lor O).
\]

Cách viết sau cho thấy rõ điều kiện chung `L`: phải đăng nhập, rồi có ít nhất một trong hai tư cách.

### 4.2. Phân phối của tuyển cũng hợp lệ

\[
P\lor(Q\land R)
\equiv
(P\lor Q)\land(P\lor R).
\]

Có thể kiểm tra bằng hai nhóm:

- Nếu `P` đúng, cả hai vế đều đúng.
- Nếu `P` sai, cả hai vế đều trở thành `Q ∧ R`.

Không nên bỏ luật thứ hai chỉ vì nó trông khác phép nhân phân phối trong số học. Hội và tuyển là các phép logic với hệ luật riêng.

### 4.3. Không khai triển nếu không có mục tiêu

Một dạng khai triển có thể dài hơn dạng ban đầu. Nếu mục tiêu là làm điều kiện dễ đọc, việc gom phần chung thường phù hợp hơn. Nếu mục tiêu là đưa về một cấu trúc nhất định để phân tích, có thể cần khai triển.

Tương đương bảo đảm giữ ý nghĩa; nó không nói mọi cách viết đều dễ hiểu hoặc có cùng chi phí thực thi trong chương trình.

## 5. Hai luật hấp thụ

\[
P\lor(P\land Q)\equiv P,
\]

\[
P\land(P\lor Q)\equiv P.
\]

Trong công thức thứ nhất, phần `P ∧ Q` không tạo thêm trường hợp đúng ngoài những trường hợp `P` đã đúng.

Trong công thức thứ hai, nếu đã yêu cầu `P` đúng thì điều kiện `P ∨ Q` tự động đúng.

### 5.1. Chứng minh một luật hấp thụ bằng biến đổi

\[
\begin{aligned}
P\lor(P\land Q)
&\equiv(P\land\top)\lor(P\land Q)\\
&\equiv P\land(\top\lor Q)\\
&\equiv P\land\top\\
&\equiv P.
\end{aligned}
\]

Các căn cứ lần lượt là:

1. Phần tử trung hòa của hội.
2. Phân phối theo chiều gom phần chung.
3. Tuyển với hằng đúng.
4. Phần tử trung hòa của hội.

Đây là một chuỗi biến đổi có thể kiểm tra từng bước, thay vì chỉ nói “rút gọn dễ thấy”.

### 5.2. Không nhầm hấp thụ với một quy tắc xóa điều kiện tùy ý

\[
P\lor(P\land Q)\equiv P
\]

không cho phép suy ra:

\[
P\lor(Q\land R)\equiv P.
\]

Luật chỉ áp dụng khi có đúng cấu trúc lồng chứa `P`. Nếu không nhận ra cấu trúc, hãy thử thay các khối bằng những chữ tạm trước khi áp dụng.

## 6. Hai luật De Morgan

Các luật De Morgan mô tả cách phủ định một hội hoặc một tuyển:

\[
\boxed{\neg(P\land Q)\equiv\neg P\lor\neg Q}
\]

và:

\[
\boxed{\neg(P\lor Q)\equiv\neg P\land\neg Q}.
\]

Khi đưa phủ định qua một phép nối:

- Phủ định từng vế.
- Đổi hội thành tuyển, hoặc tuyển thành hội.

Chỉ phủ định từng vế mà giữ nguyên phép nối là một lỗi phổ biến.

### 6.1. Không phải cả hai đúng: ít nhất một sai

\[
\neg(P\land Q)
\equiv
\neg P\lor\neg Q.
\]

Ví dụ, “không phải định dạng và nội dung đều hợp lệ” nghĩa là định dạng không hợp lệ **hoặc** nội dung không hợp lệ, cho phép cả hai cùng không hợp lệ.

Không cần cả hai đều sai để làm hội sai.

### 6.2. Không có vế nào đúng: cả hai sai

\[
\neg(P\lor Q)
\equiv
\neg P\land\neg Q.
\]

Ví dụ, “không có quyền quản trị và cũng không có quyền sở hữu” là phủ định của “có quyền quản trị hoặc có quyền sở hữu”.

Ở đây, cả hai vế đều phải sai để tuyển sai.

### 6.3. Chứng minh bằng bảng chân trị

| `P` | `Q` | `¬(P ∧ Q)` | `¬P ∨ ¬Q` | `¬(P ∨ Q)` | `¬P ∧ ¬Q` |
|---|---|---|---|---|---|---|
| Đúng | Đúng | Sai | Sai | Sai | Sai |
| Đúng | Sai | Đúng | Đúng | Sai | Sai |
| Sai | Đúng | Đúng | Đúng | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Đúng | Đúng |

Hai cột của mỗi luật giống nhau ở cả bốn hàng. Vì vậy, mỗi cặp công thức tương đương logic.

Đặc biệt, hai hàng một đúng một sai cho thấy vì sao không thể đổi `¬(P ∧ Q)` thành `¬P ∧ ¬Q`.

## 7. De Morgan với nhiều vế và biểu thức lồng nhau

Với một số hữu hạn mệnh đề, có thể áp dụng De Morgan lặp lại:

\[
\neg(P\land Q\land R)
\equiv
\neg P\lor\neg Q\lor\neg R,
\]

\[
\neg(P\lor Q\lor R)
\equiv
\neg P\land\neg Q\land\neg R.
\]

Muốn phủ định “tất cả đạt”, chỉ cần “ít nhất một không đạt”. Muốn phủ định “ít nhất một đạt”, phải có “tất cả không đạt”.

### 7.1. Đẩy phủ định từng tầng

Xét:

\[
F=\neg\bigl(P\lor(Q\land\neg R)\bigr).
\]

Biến đổi:

\[
\begin{aligned}
F
&\equiv\neg P\land\neg(Q\land\neg R)\\
&\equiv\neg P\land(\neg Q\lor\neg\neg R)\\
&\equiv\neg P\land(\neg Q\lor R).
\end{aligned}
\]

- Bước đầu phủ định tuyển bên ngoài.
- Bước tiếp theo phủ định hội bên trong.
- Bước cuối bỏ phủ định kép.

Không nên cố “đổi mọi dấu trong một lần” nếu điều đó khiến mất dấu ngoặc hoặc bỏ sót một phủ định.

### 7.2. Dạng mà phủ định chỉ còn trước biến

Một mục tiêu thường gặp là biến đổi công thức sao cho phủ định chỉ đứng ngay trước những biến mệnh đề, còn các phép ghép là hội và tuyển.

Ví dụ vừa rồi đã đưa phủ định từ ngoài toàn bộ công thức vào các mệnh đề thành phần. Dạng này giúp nhìn rõ điều kiện nào phải đúng, điều kiện nào phải sai.

Muốn làm tương tự với công thức chứa kéo theo hoặc song điều kiện, trước hết có thể thay các phép đó bằng hội, tuyển và phủ định.

## 8. Loại phép kéo theo và song điều kiện

### 8.1. Phép kéo theo

\[
P\Rightarrow Q
\equiv
\neg P\lor Q.
\]

Do đó:

\[
\begin{aligned}
\neg(P\Rightarrow Q)
&\equiv\neg(\neg P\lor Q)\\
&\equiv\neg\neg P\land\neg Q\\
&\equiv P\land\neg Q.
\end{aligned}
\]

Một phép kéo theo sai đúng trong trường hợp tiền đề đúng và kết luận sai.

Đây là công thức hữu ích để tìm phản ví dụ cho một quy tắc “nếu… thì…”.

### 8.2. Phép song điều kiện

\[
P\Leftrightarrow Q
\equiv
(P\Rightarrow Q)\land(Q\Rightarrow P),
\]

nên:

\[
P\Leftrightarrow Q
\equiv
(\neg P\lor Q)\land(\neg Q\lor P).
\]

Cũng có dạng:

\[
P\Leftrightarrow Q
\equiv
(P\land Q)\lor(\neg P\land\neg Q).
\]

Một dạng nhấn mạnh hai chiều kéo theo, dạng còn lại nhấn mạnh hai vế cùng đúng hoặc cùng sai.

### 8.3. Không thay bằng chiều đảo

\[
P\Rightarrow Q
\]

không tương đương nói chung với:

\[
Q\Rightarrow P.
\]

Nhưng nó tương đương với phản đảo:

\[
\neg Q\Rightarrow\neg P.
\]

Có thể kiểm tra bằng cách loại kéo theo:

\[
\neg Q\Rightarrow\neg P
\equiv
\neg\neg Q\lor\neg P
\equiv
Q\lor\neg P
\equiv
\neg P\lor Q.
\]

Đó chính là dạng tương đương của `P ⇒ Q`.

## 9. Nguyên lý thay thế trong công thức lớn

Nếu:

\[
A\equiv B,
\]

thì có thể thay một lần xuất hiện của công thức `A` bằng `B` trong công thức lớn hơn mà giữ nguyên giá trị chân trị.

Ví dụ, từ:

\[
Q\lor\bot\equiv Q,
\]

suy ra:

\[
P\land(Q\lor\bot)
\equiv
P\land Q.
\]

Nguyên lý này là lý do ta có thể biến đổi cục bộ từng phần.

### 9.1. Giữ nguyên phần không được biến đổi

Xét:

\[
(P\land Q)\lor(P\land\neg Q).
\]

Ta có:

\[
\begin{aligned}
(P\land Q)\lor(P\land\neg Q)
&\equiv P\land(Q\lor\neg Q)\\
&\equiv P\land\top\\
&\equiv P.
\end{aligned}
\]

Mỗi bước chỉ thay một cấu trúc bằng cấu trúc tương đương, các phần còn lại giữ nguyên.

### 9.2. Một ví dụ đối ngẫu

\[
\begin{aligned}
(P\lor Q)\land(\neg P\lor Q)
&\equiv(Q\lor P)\land(Q\lor\neg P)\\
&\equiv Q\lor(P\land\neg P)\\
&\equiv Q\lor\bot\\
&\equiv Q.
\end{aligned}
\]

Bước đầu đổi thứ tự để thấy phần chung `Q`. Bước sau dùng phân phối theo chiều gom.

Việc chuẩn hóa thứ tự và dấu ngoặc thường giúp nhận ra một luật vốn đã áp dụng được.

## 10. Tính đối ngẫu của một số luật

Trong các luật chỉ dùng hội, tuyển, phủ định và hai hằng, ta thường thấy các cặp:

- Đổi `∧` với `∨`.
- Đổi `⊤` với `⊥`.
- Giữ nguyên các biến và phủ định.

Ví dụ:

\[
P\land\top\equiv P
\]

đi đôi với:

\[
P\lor\bot\equiv P.
\]

Luật:

\[
P\land(Q\lor R)
\equiv
(P\land Q)\lor(P\land R)
\]

đi đôi với:

\[
P\lor(Q\land R)
\equiv
(P\lor Q)\land(P\lor R).
\]

Đây là một cách ghi nhớ cấu trúc hệ luật. Nó không nói rằng một công thức bất kỳ tương đương với công thức đối ngẫu của chính nó.

Chẳng hạn, `P ∧ Q` không tương đương nói chung với `P ∨ Q`.

## 11. Ví dụ đầy đủ: điều kiện chấp nhận và từ chối dữ liệu

Giả sử:

- `H`: dữ liệu có đủ các trường bắt buộc.
- `S`: chữ ký được kiểm tra hợp lệ.
- `M`: có phê duyệt ngoại lệ thủ công.

Quy tắc chấp nhận là:

> Dữ liệu được chấp nhận khi đủ trường và chữ ký hợp lệ, hoặc khi có phê duyệt ngoại lệ thủ công.

Công thức:

\[
A=(H\land S)\lor M.
\]

Ta muốn viết điều kiện từ chối:

\[
R=\neg A.
\]

### Bước 1 — Phủ định toàn bộ điều kiện

\[
R=\neg\bigl((H\land S)\lor M\bigr).
\]

Dấu ngoặc giữ rõ rằng phủ định áp dụng lên cả hai cách chấp nhận.

### Bước 2 — Áp dụng De Morgan ở tầng ngoài

\[
R\equiv\neg(H\land S)\land\neg M.
\]

Muốn bị từ chối, cả cách chấp nhận thông thường lẫn phê duyệt ngoại lệ đều phải không đạt.

### Bước 3 — Áp dụng De Morgan ở tầng trong

\[
R\equiv(\neg H\lor\neg S)\land\neg M.
\]

Diễn giải:

> Không có phê duyệt ngoại lệ, đồng thời thiếu trường bắt buộc hoặc chữ ký không hợp lệ.

### Bước 4 — Kiểm tra trường hợp dễ nhầm

Giả sử `H` sai, `S` đúng và `M` đúng.

- Điều kiện chấp nhận đúng vì có phê duyệt ngoại lệ.
- Điều kiện từ chối đúng phải cho sai.

Công thức vừa tìm:

\[
(\neg H\lor\neg S)\land\neg M
\]

cho `(Đúng ∨ Sai) ∧ Sai = Sai`, phù hợp.

Nếu viết nhầm thành:

\[
\neg H\lor\neg S\lor\neg M,
\]

kết quả lại đúng vì `¬H` đúng. Sai lầm này xảy ra do đổi tuyển bên ngoài thành tuyển thay vì thành hội.

### Bước 5 — Nêu phạm vi của mô hình

Các biến được coi là những giá trị Boolean đã xác định. Công thức không tự quyết định quy trình phê duyệt ngoại lệ có nên tồn tại hay chữ ký được kiểm tra bằng cơ chế nào; đó là nội dung của đặc tả hệ thống.

Logic giúp giữ đúng sự kết hợp giữa các quy tắc đã chọn.

## 12. Từ luật logic đến điều kiện trong chương trình

Với các biến Boolean đã có giá trị, hai cách viết sau thể hiện cùng điều kiện:

```java
boolean rejected = !((hasFields && signatureValid) || manualApproval);
```

và:

```java
boolean rejected =
        (!hasFields || !signatureValid)
        && !manualApproval;
```

Cách đầu bám sát “phủ định điều kiện chấp nhận”. Cách sau cho thấy trực tiếp các nguyên nhân từ chối. Việc chọn cách viết nào phụ thuộc mục tiêu diễn đạt.

### 12.1. Giá trị chân trị khác quá trình đánh giá

Trong một chương trình, thay tên biến bằng lời gọi hàm có thể khiến thứ tự đánh giá trở nên quan trọng. Luật giao hoán nói hai phép hội có cùng bảng chân trị, nhưng đổi thứ tự hai lời gọi có thể làm thay đổi tác dụng phụ hoặc việc lời gọi nào được bỏ qua do ngắn mạch.

Ví dụ, một điều kiện kiểm tra đối tượng tồn tại trước khi truy cập thuộc tính có thể cần giữ thứ tự phù hợp. Không nên dùng giao hoán của logic để bỏ qua điều kiện đánh giá an toàn của mã.

Khi các vế chỉ là các giá trị Boolean thuần túy, việc áp dụng hệ luật trực tiếp hơn. Khi các vế còn thực hiện thao tác, phải xét thêm ngữ nghĩa của ngôn ngữ và chương trình.

### 12.2. Kiểm tra biểu thức số cần miền rõ ràng

Với `x,lo,hi` là các số thực xác định và `lo≤hi`:

\[
\neg(lo\le x\land x\le hi)
\equiv
(x<lo)\lor(x>hi).
\]

Đây là De Morgan kết hợp với phủ định của các bất đẳng thức trong miền số thực.

Khi triển khai bằng một kiểu số cụ thể, cần bảo đảm các giá trị và phép so sánh phù hợp với giả định. Công thức toán không tự xử lý giá trị thiếu hoặc trường hợp phép toán không xác định.

## 13. Quy trình biến đổi có thể kiểm tra

### Bước 1 — Xác định mục tiêu

Bạn muốn phủ định điều kiện, bỏ phép kéo theo, giảm số điều kiện lặp hay đưa về một cấu trúc nhất định?

Không có mục tiêu, ta dễ khai triển rồi lại gom về chỗ cũ.

### Bước 2 — Nhận dạng cấu trúc ngoài cùng

Công thức là hội, tuyển, phủ định hay kéo theo của những khối nào? Thay tạm các khối phức tạp bằng tên ngắn nếu cần.

### Bước 3 — Áp dụng một luật mỗi bước

Ghi luật ở những bước có thể gây nhầm. Giữ nguyên các phần chưa biến đổi.

### Bước 4 — Kiểm tra dấu ngoặc và phủ định

Đặc biệt khi dùng De Morgan, kiểm tra cả hai việc: đổi phép nối và phủ định từng vế.

### Bước 5 — Kiểm tra độc lập

Với ít biến, lập bảng chân trị đầy đủ. Nếu chỉ muốn tìm lỗi, thử những hàng dễ phân biệt như một vế đúng một vế sai, hoặc tất cả vế cùng sai.

Một phản ví dụ bác bỏ tương đương. Một vài ví dụ trùng khớp chưa thay thế được chứng minh tổng quát.

### Bước 6 — Đối chiếu lại ý nghĩa bằng lời

Công thức cuối còn mô tả đúng điều kiện ban đầu không? Có vô tình đổi “ít nhất một” thành “tất cả”, bỏ một ngoại lệ hoặc đổi hướng kéo theo không?

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách phát hiện |
|---|---|---|
| `¬(P ∧ Q) ≡ ¬P ∧ ¬Q` | Phủ định hội phải đổi thành tuyển | Thử `P` đúng, `Q` sai |
| `¬(P ∨ Q) ≡ ¬P ∨ ¬Q` | Phủ định tuyển phải đổi thành hội | Thử `P` đúng, `Q` sai |
| Đổi nhóm tùy ý giữa hội và tuyển | Kết hợp chỉ áp dụng với cùng phép nối | Dùng một phép gán phân biệt |
| Xóa một điều kiện vì “đã có điều kiện khác” | Chưa nhận diện đúng luật hấp thụ | Viết khớp mẫu `P ∨ (P ∧ Q)` |
| Đảo kéo theo | Chiều đảo không tương đương nói chung | Thử tiền đề sai, kết luận đúng |
| Đổi một công thức thành công thức nó kéo theo | Chỉ giữ một chiều, có thể thêm trường hợp đúng | Kiểm tra chiều ngược |
| Bỏ dấu ngoặc khi đưa phủ định vào trong | Thay đổi phạm vi phủ định | Xác định cây cấu trúc của biểu thức |
| Dùng vài hàng trùng nhau làm chứng minh | Chưa bao phủ mọi phép gán | Lập đủ bảng hoặc dùng hệ luật |
| Coi luật logic là quy tắc đổi thứ tự lời gọi tùy ý | Bỏ qua ngữ nghĩa thực thi | Kiểm tra tác dụng phụ và ngắn mạch |

## 15. Bài tập tự kiểm tra

### Bài 1 — Phủ định một tuyển

Rút gọn:

\[
\neg(P\lor\neg Q).
\]

**Gợi ý trả lời:** `¬P ∧ Q`, dùng De Morgan rồi phủ định kép.

### Bài 2 — Phủ định một hội

Viết `¬(P ∧ Q ∧ R)` mà không để phủ định trước toàn bộ công thức.

**Gợi ý trả lời:** `¬P ∨ ¬Q ∨ ¬R`.

### Bài 3 — Gom phần chung

Rút gọn:

\[
(A\land B)\lor(A\land\neg B).
\]

**Gợi ý trả lời:** `A ∧ (B ∨ ¬B) ≡ A ∧ ⊤ ≡ A`.

### Bài 4 — Hấp thụ

Rút gọn:

\[
P\land(P\lor Q).
\]

**Gợi ý trả lời:** `P`. Nếu `P` sai thì cả công thức sai; nếu `P` đúng thì tuyển bên trong tự đúng.

### Bài 5 — Phủ định kéo theo

Viết phủ định của `P ⇒ Q` chỉ bằng hội và phủ định.

**Gợi ý trả lời:** `P ∧ ¬Q`. Đây là trường hợp tiền đề đúng nhưng kết luận sai.

### Bài 6 — Nhận diện phân phối

Hai công thức sau có tương đương không?

\[
P\lor(Q\land R),
\qquad
(P\lor Q)\land(P\lor R).
\]

**Gợi ý trả lời:** có, theo luật phân phối của tuyển đối với hội.

### Bài 7 — Tìm phản ví dụ

Một người viết `P ∨ (Q ∧ R) ≡ (P ∨ Q) ∧ R`. Hãy tìm một phép gán bác bỏ.

**Gợi ý trả lời:** `P` đúng, `Q` sai, `R` sai. Vế trái đúng, vế phải sai.

### Bài 8 — Điều kiện từ chối

Dữ liệu được chấp nhận khi `(A ∧ B) ∨ C`. Viết điều kiện từ chối bằng phủ định của từng biến.

**Gợi ý trả lời:** `(¬A ∨ ¬B) ∧ ¬C`.

### Bài 9 — Đối ngẫu không phải tương đương trực tiếp

Từ việc hội và tuyển có những luật đối ngẫu, có thể suy ra `P ∧ Q ≡ P ∨ Q` không?

**Gợi ý trả lời:** không. Các hệ luật có cấu trúc đối ngẫu, nhưng hai công thức đó khác giá trị khi chỉ một trong `P,Q` đúng.

## 16. Dùng luật để giữ ý nghĩa trong suy luận

Một chuỗi biến đổi tốt cho thấy công thức thay đổi ở đâu và ý nghĩa được giữ nhờ luật nào. De Morgan đặc biệt hữu ích khi chuyển từ điều kiện thành công sang điều kiện thất bại, còn phân phối và hấp thụ giúp nhận ra phần chung hoặc phần dư thừa.

Khi học chứng minh, hãy xem mỗi luật là một bước có căn cứ. Khi mô hình hóa phần mềm, hãy dùng chúng để kiểm tra điều kiện mà giữ nguyên miền, giả định và quy tắc nghiệp vụ. Sau đó mới đối chiếu với cách các biểu thức thực sự được đánh giá trong chương trình.
