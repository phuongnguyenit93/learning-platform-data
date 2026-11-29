# Quy tắc suy diễn và tính hợp lệ của lập luận

Một lập luận đi từ những điều được giả định hoặc đã biết đến một kết luận. Vấn đề không chỉ là kết luận nghe hợp lý hay tình cờ đúng. Ta cần biết kết luận có thực sự bị các tiền đề bắt buộc hay không.

Logic mệnh đề cung cấp hai công cụ bổ sung cho nhau:

- **Tính hợp lệ** cho biết một kết luận có theo sau các tiền đề trong mọi trường hợp phù hợp hay không.
- **Quy tắc suy diễn** cho phép xây dựng lập luận từng bước, với căn cứ rõ ràng.

Trong khoa học máy tính, các công cụ này giúp đọc đặc tả, chứng minh tính chất chương trình, suy ra hệ quả của những điều kiện cấu hình và phát hiện các bước suy luận sai.

## 1. Tiền đề, kết luận và dạng lập luận

Một lập luận có dạng:

\[
P_1,P_2,\ldots,P_k
\quad\therefore\quad
C.
\]

- `P₁,...,Pₖ` là các tiền đề.
- `C` là kết luận.
- `∴` được đọc là “do đó”.

Ví dụ:

1. Nếu dữ liệu hợp lệ thì hệ thống cho phép xử lý.
2. Dữ liệu hợp lệ.
3. Do đó, hệ thống cho phép xử lý.

Gọi:

- `V`: dữ liệu hợp lệ.
- `R`: hệ thống cho phép xử lý.

Dạng logic là:

\[
V\Rightarrow R,\qquad V
\quad\therefore\quad R.
\]

Cấu trúc này không phụ thuộc nội dung cụ thể của dữ liệu hay hệ thống. Ta có thể kiểm tra tính hợp lệ của nó bằng giá trị chân trị.

Trong bài, dùng logic cổ điển hai giá trị. Mỗi biến mệnh đề được gán đúng hoặc sai, và các phép nối được hiểu theo bảng chân trị thông thường.

## 2. Khi nào một lập luận hợp lệ?

Một lập luận **hợp lệ** nếu không có phép gán nào làm tất cả tiền đề đúng nhưng kết luận sai.

Viết:

\[
P_1,\ldots,P_k\models C.
\]

Ký hiệu `⊨` ở đây diễn đạt hệ quả logic theo giá trị chân trị.

Điểm cần nhớ:

> Muốn bác bỏ tính hợp lệ, phải tìm một trường hợp mà mọi tiền đề cùng đúng và kết luận sai.

Một trường hợp có tiền đề sai không đáp ứng yêu cầu phản ví dụ đó.

### 2.1. Chuyển thành một công thức hằng đúng

Với số tiền đề hữu hạn, tính hợp lệ tương đương với việc công thức:

\[
(P_1\land\cdots\land P_k)\Rightarrow C
\]

luôn đúng với mọi phép gán.

Lý do: phép kéo theo chỉ sai khi vế trước đúng và vế sau sai. Đó chính là trường hợp bị cấm trong một lập luận hợp lệ.

### 2.2. Ví dụ kiểm tra bằng bảng chân trị

Xét:

\[
P\Rightarrow Q,\quad P
\quad\therefore\quad Q.
\]

| `P` | `Q` | `P ⇒ Q` | Hai tiền đề cùng đúng? | Kết luận `Q` |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Có | Đúng |
| Đúng | Sai | Sai | Không | Sai |
| Sai | Đúng | Đúng | Không | Đúng |
| Sai | Sai | Đúng | Không | Sai |

Chỉ hàng đầu có cả hai tiền đề đúng, và ở hàng đó kết luận đúng. Không có hàng phản ví dụ, nên lập luận hợp lệ.

Các hàng mà kết luận sai nhưng một tiền đề cũng sai không làm lập luận mất tính hợp lệ.

## 3. Hợp lệ về cấu trúc khác với đúng đắn về nội dung

Một lập luận hợp lệ có thể dùng tiền đề không đúng với thế giới hoặc hệ thống thật.

Ví dụ:

1. Nếu một số nguyên chẵn thì số đó chia hết cho `4`.
2. Số `6` chẵn.
3. Do đó, `6` chia hết cho `4`.

Dạng suy luận “nếu `P` thì `Q`; có `P`; do đó `Q`” là hợp lệ. Nhưng tiền đề đầu sai trên số nguyên, nên kết luận không được bảo đảm là một sự thật về số học.

Trong bài, gọi một lập luận là **đúng đắn về nội dung** khi:

- Dạng suy luận hợp lệ.
- Tất cả tiền đề thực sự đúng trong ngữ cảnh đang xét.

Hai yêu cầu này cần được kiểm tra riêng.

### 3.1. Kết luận đúng chưa chứng minh lập luận hợp lệ

Một kết luận có thể đúng vì một lý do khác, dù các bước dẫn tới nó không hợp lệ.

Chẳng hạn:

1. Nếu một số chia hết cho `4` thì nó chẵn.
2. Số `8` chẵn.
3. Do đó, `8` chia hết cho `4`.

Kết luận đúng với `8`, nhưng dạng “`P ⇒ Q`; `Q`; do đó `P`” không hợp lệ. Thay bằng số `2` sẽ bộc lộ lỗi.

Tính hợp lệ kiểm tra mối quan hệ bắt buộc giữa tiền đề và kết luận, không chỉ kiểm tra kết luận của một ví dụ.

### 3.2. Đặc tả là tiền đề cần được xác nhận

Trong phần mềm, một chứng minh có thể nói:

> Nếu hàm kiểm tra định dạng chính xác và mọi đầu vào đều đi qua hàm này, dữ liệu lưu sẽ thỏa điều kiện định dạng.

Ngay cả khi suy luận đúng, vẫn phải xác nhận các giả định: hàm có thật sự chính xác không, có đường nhập nào bỏ qua kiểm tra không, và dữ liệu có thể bị thay đổi sau đó không?

Logic bảo đảm kết luận theo các tiền đề. Nó không tự xác nhận tiền đề phản ánh đầy đủ hệ thống.

## 4. Quy tắc suy diễn là mẫu bước đi hợp lệ

Một quy tắc suy diễn cho biết từ những dạng tiền đề nào được phép suy ra một kết luận.

Có thể viết:

\[
\frac{\text{các tiền đề}}{\text{kết luận}}.
\]

Các chữ `P,Q,R` trong quy tắc có thể đại diện cho công thức ghép, không chỉ mệnh đề đơn. Việc thay thế phải nhất quán trong toàn bộ quy tắc.

Nếu mỗi bước sử dụng một quy tắc hợp lệ, ta có thể theo dõi vì sao kết luận cuối cùng được bảo đảm từ các tiền đề ban đầu.

## 5. Modus ponens: dùng một điều kiện đã được thỏa

\[
\frac{P\Rightarrow Q\qquad P}{Q}.
\]

Đọc:

- Nếu `P` thì `Q`.
- Có `P`.
- Suy ra `Q`.

Ví dụ:

1. Nếu tác vụ sẵn sàng thì có thể đưa vào hàng chạy.
2. Tác vụ sẵn sàng.
3. Do đó, có thể đưa tác vụ vào hàng chạy.

Quy tắc này còn được gọi là khẳng định tiền đề.

### 5.1. Không cần mệnh đề thành phần là đơn

Từ:

\[
(A\land B)\Rightarrow C
\]

và:

\[
A\land B,
\]

suy ra `C`.

Ở đây, toàn bộ `A ∧ B` đóng vai trò `P`. Nếu mới có riêng `A`, chưa đủ áp dụng modus ponens cho tiền đề trên.

## 6. Modus tollens: dùng việc kết luận điều kiện không xảy ra

\[
\frac{P\Rightarrow Q\qquad\neg Q}{\neg P}.
\]

Đọc:

- Nếu `P` thì `Q`.
- `Q` không đúng.
- Do đó, `P` không đúng.

Ví dụ:

1. Nếu một bản ghi đã được xác nhận theo quy tắc này thì nó có mã xác nhận.
2. Bản ghi không có mã xác nhận.
3. Do đó, bản ghi chưa được xác nhận theo quy tắc này.

Tính hợp lệ đến từ việc không thể đồng thời có `P`, `P ⇒ Q` và `¬Q`.

### 6.1. Phải phủ định đúng kết luận

Nếu tiền đề là:

\[
P\Rightarrow(Q\land R),
\]

thì để dùng trực tiếp modus tollens, ta cần:

\[
\neg(Q\land R).
\]

Theo De Morgan, điều này tương đương `¬Q ∨ ¬R`: chỉ cần một phần của kết luận bắt buộc không đạt.

Không được chỉ nhìn hình thức một dấu phủ định mà bỏ qua công thức cụ thể đang bị phủ định.

## 7. Suy diễn theo chuỗi điều kiện

\[
\frac{P\Rightarrow Q\qquad Q\Rightarrow R}{P\Rightarrow R}.
\]

Quy tắc thường được gọi là tam đoạn luận giả định hoặc nối chuỗi kéo theo.

Ví dụ:

- Nếu tác vụ hoàn tất thì đầu ra được tạo.
- Nếu đầu ra được tạo thì có mục trong danh mục kết quả.
- Do đó, nếu tác vụ hoàn tất thì có mục trong danh mục kết quả.

Quy tắc kết luận một **phép kéo theo mới**. Nó chưa khẳng định tác vụ thật sự đã hoàn tất hay danh mục đã có mục.

Muốn suy ra riêng `R`, còn cần điều kiện đủ thích hợp, chẳng hạn có thêm `P` rồi áp dụng modus ponens.

## 8. Các quy tắc với hội và tuyển

### 8.1. Tách hội

\[
\frac{P\land Q}{P},
\qquad
\frac{P\land Q}{Q}.
\]

Nếu cả hai điều đúng, từng điều riêng lẻ đúng.

Ví dụ, từ “đã đăng nhập và có quyền đọc”, suy ra “có quyền đọc”.

### 8.2. Ghép hội

\[
\frac{P\qquad Q}{P\land Q}.
\]

Nếu đã chứng minh riêng `P` và `Q`, có thể kết hợp chúng.

Không được ghép một điều đã biết với một điều chưa được chứng minh rồi coi toàn bộ hội là đúng.

### 8.3. Thêm tuyển

\[
\frac{P}{P\lor Q}.
\]

Nếu `P` đúng, tuyển bao hàm `P ∨ Q` đúng bất kể giá trị `Q`.

Quy tắc này không cho phép kết luận `Q`. Nó chỉ tạo ra một phát biểu yếu hơn: có ít nhất một trong hai điều đúng.

Ví dụ, biết “dữ liệu đã lưu cục bộ” thì biết “dữ liệu đã lưu cục bộ hoặc đã lưu từ xa”. Điều đó chưa chứng minh dữ liệu đã lưu từ xa.

### 8.4. Loại một vế của tuyển

\[
\frac{P\lor Q\qquad\neg P}{Q}.
\]

Hoặc đối xứng:

\[
\frac{P\lor Q\qquad\neg Q}{P}.
\]

Quy tắc được gọi là tam đoạn luận tuyển.

Vì ít nhất một vế đúng và đã loại một vế, vế còn lại phải đúng.

Với tuyển bao hàm, từ `P ∨ Q` và `P` không thể suy ra `¬Q`; cả hai vế có thể cùng đúng.

## 9. Chứng minh theo các trường hợp

\[
\frac{P\lor Q\qquad P\Rightarrow R\qquad Q\Rightarrow R}{R}.
\]

Nếu ít nhất một trong `P,Q` đúng và mỗi trường hợp đều dẫn đến `R`, thì `R` đúng.

Ví dụ:

1. Tệp đầu vào thuộc định dạng `A` hoặc định dạng `B`.
2. Nếu thuộc định dạng `A`, bộ đọc có thể xử lý.
3. Nếu thuộc định dạng `B`, bộ đọc có thể xử lý.
4. Do đó, bộ đọc có thể xử lý tệp.

Điều quan trọng là các trường hợp phải bao phủ toàn bộ khả năng mà tiền đề cho phép.

Nếu còn một định dạng `C` có thể xảy ra nhưng chưa được xét, lập luận chưa chứng minh được kết luận cho mọi đầu vào.

### 9.1. Các trường hợp có thể chồng nhau

Quy tắc không yêu cầu `P,Q` loại trừ nhau. Nếu cả hai cùng đúng, mỗi nhánh vẫn dẫn tới `R`.

Để suy ra cùng một kết luận từ các trường hợp, điều cốt yếu là bao phủ và xử lý được mỗi trường hợp, không phải luôn tách chúng thành những nhóm không giao nhau.

## 10. Quy tắc hợp giải

Một dạng hợp giải là:

\[
\frac{P\lor Q\qquad\neg P\lor R}{Q\lor R}.
\]

Tại sao hợp lệ?

- Nếu `P` sai, từ `P ∨ Q` suy ra `Q` đúng.
- Nếu `P` đúng, `¬P` sai, nên từ `¬P ∨ R` suy ra `R` đúng.

Trong cả hai trường hợp, `Q ∨ R` đúng.

Hợp giải là công cụ quan trọng trong các phương pháp suy luận tự động. Ở mức nền tảng, nên hiểu đây là một phép loại biến dựa trên hai mệnh đề tuyển có chứa một cặp đối nhau.

Không được chỉ xóa tùy ý hai vế giống hoặc trái dấu mà không khớp đúng cấu trúc của quy tắc.

## 11. Những dạng suy luận sai dễ nhầm

### 11.1. Khẳng định hậu đề

Dạng sai:

\[
P\Rightarrow Q,\qquad Q
\quad\therefore\quad P.
\]

Phản ví dụ chân trị:

\[
P=\text{Sai},\qquad Q=\text{Đúng}.
\]

Hai tiền đề `P ⇒ Q` và `Q` đều đúng, nhưng kết luận `P` sai.

Ví dụ, “nếu chia hết cho `4` thì chẵn; số này chẵn; do đó chia hết cho `4`” bị bác bỏ bởi số `2`.

### 11.2. Phủ định tiền đề

Dạng sai:

\[
P\Rightarrow Q,\qquad\neg P
\quad\therefore\quad\neg Q.
\]

Cũng chọn `P` sai, `Q` đúng: cả hai tiền đề đúng, còn `¬Q` sai.

Không thỏa một điều kiện đủ không có nghĩa kết luận không thể xảy ra bằng cách khác.

Ví dụ, nếu “có quyền quản trị thì được đọc”, việc không có quyền quản trị chưa cho biết không được đọc; người dùng có thể được cấp quyền theo một vai trò khác.

### 11.3. Xem tuyển bao hàm như tuyển loại trừ

Dạng sai:

\[
P\lor Q,\qquad P
\quad\therefore\quad\neg Q.
\]

Chọn `P,Q` đều đúng. Hai tiền đề đúng, kết luận sai.

Muốn dùng việc một lựa chọn đúng để loại lựa chọn kia, phải có thêm yêu cầu loại trừ, không chỉ có phép tuyển bao hàm.

### 11.4. Dùng thiếu một phần tiền đề

Từ:

\[
(P\land Q)\Rightarrow R
\]

và `P`, chưa thể suy ra `R`.

Chọn `P` đúng, `Q` sai, `R` sai. Tiền đề kéo theo vẫn đúng vì hội `P ∧ Q` sai; `P` đúng, nhưng kết luận `R` sai.

Khi áp dụng modus ponens, cần thỏa toàn bộ tiền đề của phép kéo theo.

## 12. Ví dụ đầy đủ: lập luận có đánh số từng bước

Giả sử mô hình có các mệnh đề:

- `A`: tác vụ được bật.
- `V`: cấu hình tác vụ hợp lệ.
- `R`: tác vụ đủ điều kiện chạy.
- `L`: chế độ chạy cục bộ sẵn sàng.
- `M`: chế độ chạy từ xa sẵn sàng.

Các tiền đề:

\[
A,
\qquad
V,
\qquad
(A\land V)\Rightarrow R,
\qquad
R\Rightarrow(L\lor M),
\qquad
\neg M.
\]

Cần suy ra `L`.

| Dòng | Phát biểu | Căn cứ |
|---:|---|---|
| 1 | `A` | Tiền đề |
| 2 | `V` | Tiền đề |
| 3 | `(A ∧ V) ⇒ R` | Tiền đề |
| 4 | `R ⇒ (L ∨ M)` | Tiền đề |
| 5 | `¬M` | Tiền đề |
| 6 | `A ∧ V` | Ghép hội từ 1, 2 |
| 7 | `R` | Modus ponens từ 3, 6 |
| 8 | `L ∨ M` | Modus ponens từ 4, 7 |
| 9 | `L` | Loại một vế tuyển từ 8, 5 |

Mỗi dòng mới có căn cứ từ những dòng đã có. Không cần dựa vào cảm giác “hệ thống chắc sẽ chọn cục bộ”.

### 12.1. Kết luận phụ thuộc tiền đề nào?

Nếu bỏ `¬M`, ta vẫn suy ra `L ∨ M`, nhưng chưa thể suy ra riêng `L`. Có thể có trường hợp `M` đúng và `L` sai mà các tiền đề còn lại đều đúng.

Nếu bỏ `V`, ta chưa có `A ∧ V`, nên không thể áp dụng bước 7 theo lập luận trên.

Việc theo dõi căn cứ giúp xác định một kết luận phụ thuộc những giả định nào và sẽ mất bảo đảm khi giả định nào thay đổi.

## 13. Giả định tạm thời và phạm vi của nó

Khi chứng minh một phép kéo theo, ta có thể giả sử tạm tiền đề để suy ra kết luận.

Ví dụ, từ:

\[
P\Rightarrow Q,
\qquad
Q\Rightarrow R,
\]

muốn chứng minh `P ⇒ R`:

1. Giả sử tạm `P`.
2. Từ `P ⇒ Q` và `P`, suy ra `Q`.
3. Từ `Q ⇒ R` và `Q`, suy ra `R`.
4. Kết luận nếu `P` thì `R`.

Giả định tạm `P` được dùng để xây dựng phép kéo theo. Nó không trở thành một sự thật độc lập sau khi kết thúc phần chứng minh.

Không được bỏ bước “giả sử” rồi kết luận riêng `R` từ hai tiền đề kéo theo ban đầu.

### 13.1. Phân biệt tiền đề của bài toán với giả định trong một nhánh

Một chứng minh có thể có nhiều nhánh giả định. Các kết quả trong nhánh phụ thuộc giả định của nhánh đó.

Khi kết hợp các nhánh hoặc kết thúc chứng minh, phải nêu rõ kết luận nào không còn phụ thuộc giả định tạm. Đây là điểm quan trọng để tránh lập luận vòng hoặc sử dụng một điều chưa được chứng minh.

## 14. Khi các tiền đề mâu thuẫn

Xét tập tiền đề:

\[
P,\qquad\neg P.
\]

Không có phép gán nào làm cả hai cùng đúng. Theo định nghĩa hệ quả logic cổ điển, từ tập tiền đề này, bất kỳ kết luận `Q` nào cũng là hệ quả: không tồn tại hàng có mọi tiền đề đúng và kết luận sai.

Có thể thấy bằng các quy tắc đã học:

1. Từ `P`, suy ra `P ∨ Q`.
2. Từ `P ∨ Q` và `¬P`, suy ra `Q`.

Hiện tượng này không có nghĩa dữ liệu mâu thuẫn trong một hệ thống thực tế trở thành bằng chứng đáng tin cho mọi kết luận. Nó cho thấy cần kiểm tra tính nhất quán của tiền đề trước khi diễn giải kết quả.

### 14.1. Hai câu hỏi nên kiểm tra riêng

- Có phép gán nào làm các tiền đề cùng đúng không?
- Nếu các tiền đề cùng đúng, kết luận có bắt buộc đúng không?

Câu đầu kiểm tra tính thỏa được của tập tiền đề. Câu sau kiểm tra hệ quả logic.

Một lập luận có thể hợp lệ do tiền đề không thể đồng thời đúng, nhưng không tạo ra một lập luận đúng đắn về nội dung theo nghĩa tất cả tiền đề thực sự đúng.

## 15. Quy trình kiểm tra một lập luận

### Bước 1 — Đặt tên mệnh đề

Chọn các mệnh đề đủ rõ, tránh để một tên gộp hai ý khác nhau trong các bước khác nhau.

### Bước 2 — Ghi đầy đủ tiền đề và kết luận

Không thêm một giả định chỉ vì nó có vẻ thường xảy ra. Nếu cần, nêu nó thành tiền đề bổ sung để người đọc đánh giá.

### Bước 3 — Tìm quy tắc phù hợp

Đối chiếu cấu trúc chính xác: có đủ cả phép kéo theo và tiền đề của nó chưa? Đã phủ định đúng vế chưa? Tuyển là bao hàm hay loại trừ?

### Bước 4 — Thử tìm phản ví dụ

Cố gắng làm kết luận sai, đồng thời giữ tất cả tiền đề đúng.

Nếu thành công, lập luận không hợp lệ. Nếu chỉ thử vài phép gán mà chưa tìm được, chưa thể kết luận hợp lệ.

### Bước 5 — Chứng minh hoặc xét đầy đủ

Với ít biến, lập bảng chân trị đầy đủ. Với lập luận nhiều bước, ghi từng dòng và quy tắc đã dùng.

### Bước 6 — Đánh giá tiền đề trong ngữ cảnh thật

Sau khi xác nhận cấu trúc hợp lệ, kiểm tra các giả định có đúng và đầy đủ cho hệ thống đang xét không.

Một kiểm tra tốt cần cả cấu trúc suy luận lẫn nội dung mô hình.

## 16. Bảng tóm tắt các mẫu quan trọng

| Mẫu tiền đề | Kết luận hợp lệ |
|---|---|
| `P ⇒ Q`, `P` | `Q` |
| `P ⇒ Q`, `¬Q` | `¬P` |
| `P ⇒ Q`, `Q ⇒ R` | `P ⇒ R` |
| `P ∧ Q` | `P`, hoặc `Q` |
| `P`, `Q` | `P ∧ Q` |
| `P` | `P ∨ Q` |
| `P ∨ Q`, `¬P` | `Q` |
| `P ∨ Q`, `P ⇒ R`, `Q ⇒ R` | `R` |
| `P ∨ Q`, `¬P ∨ R` | `Q ∨ R` |

Bảng là công cụ nhận dạng cấu trúc. Muốn sử dụng đúng, vẫn cần thay thế các công thức nhất quán và giữ rõ phạm vi giả định.

## 17. Bài tập tự kiểm tra

### Bài 1 — Modus ponens hay lỗi đảo chiều?

Từ `P ⇒ Q` và `Q`, một người suy ra `P`. Lập luận có hợp lệ không?

**Gợi ý trả lời:** không. Chọn `P` sai, `Q` đúng: hai tiền đề đúng, kết luận sai. Đây là lỗi khẳng định hậu đề.

### Bài 2 — Modus tollens

Từ `A ⇒ (B ∧ C)` và `¬C`, có thể suy ra `¬A` không?

**Gợi ý trả lời:** có. Từ `¬C`, biết `B ∧ C` không thể đúng. Dùng modus tollens với toàn bộ kết luận `B ∧ C`.

### Bài 3 — Thêm tuyển

Từ `P`, suy ra `P ∨ Q` có hợp lệ không? Có suy ra `Q` không?

**Gợi ý trả lời:** bước thêm tuyển hợp lệ, nhưng không suy ra riêng `Q`.

### Bài 4 — Tách và nối chuỗi

Cho `P ∧ Q`, `Q ⇒ R`, `R ⇒ S`. Hãy suy ra `S`.

**Gợi ý trả lời:** tách hội để có `Q`; dùng modus ponens suy ra `R`; dùng tiếp modus ponens suy ra `S`.

### Bài 5 — Tuyển bao hàm

Cho `P ∨ Q` và `P`. Có suy ra `¬Q` không?

**Gợi ý trả lời:** không. `P,Q` có thể đều đúng. Cần thêm điều kiện loại trừ để loại trường hợp ấy.

### Bài 6 — Hợp giải

Từ `A ∨ B` và `¬A ∨ C`, suy ra `B ∨ C` bằng quy tắc nào?

**Gợi ý trả lời:** hợp giải theo cặp `A` và `¬A`.

### Bài 7 — Cấu trúc và nội dung

Một lập luận dùng modus ponens đúng mẫu nhưng có một tiền đề sai trong hệ thống thực tế. Điều nào được bảo đảm?

**Gợi ý trả lời:** mẫu suy luận hợp lệ về logic, nhưng kết luận không được bảo đảm là sự thật của hệ thống từ những tiền đề sai ấy. Cần xác nhận nội dung tiền đề.

### Bài 8 — Phản ví dụ cần thỏa gì?

Một phép gán làm kết luận sai nhưng cũng làm một tiền đề sai có đủ bác bỏ tính hợp lệ không?

**Gợi ý trả lời:** không. Phải làm tất cả tiền đề đúng và kết luận sai.

### Bài 9 — Giả định tạm

Từ `P ⇒ Q` và `Q ⇒ R`, sau khi giả sử `P` rồi suy ra `R`, kết luận độc lập phù hợp là gì?

**Gợi ý trả lời:** `P ⇒ R`. Chưa có căn cứ kết luận riêng `P` hoặc riêng `R`.

## 18. Giữ dấu vết của từng kết luận

Một lập luận đáng tin cần cho thấy mỗi kết luận đến từ tiền đề và quy tắc nào. Tính hợp lệ loại bỏ khả năng mọi tiền đề đúng mà kết luận sai; tính đúng đắn về nội dung còn yêu cầu các tiền đề phản ánh đúng ngữ cảnh.

Khi học chứng minh và phân tích thuật toán, hãy duy trì cùng thói quen: nêu giả định, dùng quy tắc đúng cấu trúc, giữ rõ phạm vi và thử tìm phản ví dụ. Những bước này biến một lời giải có vẻ hợp lý thành một lập luận có thể kiểm tra.
