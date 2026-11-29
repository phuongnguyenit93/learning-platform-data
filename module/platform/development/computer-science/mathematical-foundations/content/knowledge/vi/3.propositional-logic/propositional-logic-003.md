# Phép kéo theo và sự khác biệt với quan hệ nhân quả

Câu “nếu p thì q” xuất hiện trong định lý, điều kiện chương trình và đặc tả hệ thống. Trong logic mệnh đề cổ điển, nó được mô hình hóa bằng **phép kéo theo**. Phép này xác định một quan hệ về giá trị đúng/sai: không được xảy ra trường hợp p đúng mà q sai.

Ngôn ngữ tự nhiên thường dùng “nếu... thì...” để nói thêm về nguyên nhân, thời gian, dự đoán hoặc hành động. Những ý nghĩa đó không tự nằm trong bảng chân lý của phép kéo theo. Nếu không phân biệt, ta dễ biến một bảo đảm logic thành một khẳng định nhân quả hoặc đảo chiều một điều kiện mà không có căn cứ.

Bài học thuộc chương **Logic mệnh đề**, tập trung vào cách đọc phép kéo theo, các trường hợp chân lý, điều kiện cần và đủ, cùng giới hạn của nó khi diễn giải hành vi phần mềm.

## 1. Cấu trúc của một mệnh đề kéo theo

Với hai mệnh đề p và q, ta viết:

```text
p ⇒ q
```

và đọc là “nếu p thì q” hoặc “p kéo theo q”. Một số tài liệu dùng mũi tên `→`; ở đây ta dùng `⇒` cho phép kéo theo trong công thức.

- p là **tiền đề** hay vế điều kiện.
- q là **hệ quả** hay vế kết luận.

Ví dụ:

```text
p: Số nguyên n chia hết cho 4.
q: Số nguyên n là số chẵn.

p ⇒ q: Nếu n chia hết cho 4 thì n là số chẵn.
```

Phát biểu không nói n thực sự chia hết cho 4. Nó cũng không nói mọi số chẵn đều chia hết cho 4. Nó đặt ra một bảo đảm theo hướng từ p đến q.

Khi n còn thay đổi, ta đang xét điều kiện theo n. Phát biểu định lý đầy đủ có thể viết:

```text
Với mọi n ∈ ℤ:
    nếu n chia hết cho 4 thì n là số chẵn.
```

Miền và lượng từ xác định những trường hợp mà bảo đảm phải áp dụng.

## 2. Bảng chân lý của phép kéo theo

### 2.1. Chỉ một loại trường hợp làm kéo theo sai

Trong logic cổ điển:

| p | q | p ⇒ q |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Phép kéo theo sai đúng trong trường hợp p đúng nhưng q sai. Ba trường hợp còn lại đều cho giá trị đúng.

Có thể đọc `p ⇒ q` như yêu cầu:

> Không có vi phạm dạng “điều kiện p đã được đáp ứng nhưng kết luận q lại không đúng”.

Trong một trường hợp đang xét, nếu p sai thì không có vi phạm theo dạng đó. Điều này giải thích vì sao hai hàng cuối có giá trị đúng.

### 2.2. Khi tiền đề sai, không được kết luận q đúng

Từ bảng trên, khi p sai thì q có thể đúng hoặc sai mà `p ⇒ q` vẫn đúng. Vì vậy, ba câu sau phải được phân biệt:

```text
p ⇒ q là đúng.
p là sai.
q là đúng.
```

Hai câu đầu không đủ để suy ra câu thứ ba.

Ví dụ, cố định n bằng 2:

```text
p: n chia hết cho 4, sai.
q: n chẵn, đúng.
```

Cố định n bằng 3:

```text
p: n chia hết cho 4, sai.
q: n chẵn, sai.
```

Trong cả hai trường hợp, kéo theo vẫn đúng. Tiền đề sai không quyết định riêng giá trị của hệ quả.

### 2.3. Đúng khi tiền đề sai không phải bằng chứng cho một quy luật nhân quả

Xét:

```text
Nếu 2 + 2 = 5 thì 7 là số chẵn.
```

Hai mệnh đề thành phần đều sai trong số học thông thường, nên mệnh đề kéo theo có giá trị đúng theo hàng cuối của bảng. Nó không tạo ra một giải thích có ý nghĩa rằng phép tính sai làm số 7 trở nên chẵn.

Đây là tính chất của phép **kéo theo vật chất**, tức phép kéo theo được định nghĩa thuần bằng giá trị chân lý. Khi diễn giải các câu đời thường, cần xác định có thật sự đang dùng phép này hay đang muốn diễn đạt một quan hệ mạnh hơn.

## 3. Viết kéo theo bằng các phép logic khác

### 3.1. Tương đương với “không p hoặc q”

Ta có:

```text
p ⇒ q ≡ ¬p ∨ q
```

Trong đó `¬` là phủ định, `∨` là “hoặc” theo nghĩa ít nhất một vế đúng, và `≡` chỉ hai công thức có cùng giá trị chân lý trong mọi phép gán cho các mệnh đề thành phần.

Kiểm tra bảng:

| p | q | ¬p | ¬p ∨ q | p ⇒ q |
|---|---|---|---|---|
| Đúng | Đúng | Sai | Đúng | Đúng |
| Đúng | Sai | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng | Đúng |

Hai cột cuối trùng nhau ở mọi hàng.

Sự tương đương này cho thấy phép kéo theo có thể được phân tích mà không cần một khái niệm nguyên nhân hay thứ tự thời gian. Nó chỉ phụ thuộc giá trị của p và q.

### 3.2. Phủ định một mệnh đề kéo theo

Kéo theo chỉ sai khi tiền đề đúng và hệ quả sai, nên:

```text
¬(p ⇒ q) ≡ p ∧ ¬q
```

Trong đó `∧` là “và”.

Ví dụ, phủ định câu:

> Nếu một lần tìm kiếm báo tìm thấy thì giá trị cần tìm thật sự có trong dãy.

là:

> Có một trường hợp đang xét mà tìm kiếm báo tìm thấy nhưng giá trị cần tìm không có trong dãy.

Nếu câu gốc là một bảo đảm phổ quát trên mọi đầu vào hợp lệ, muốn bác bỏ nó cần chỉ ra ít nhất một đầu vào hợp lệ có dạng vi phạm đó.

Phủ định không phải “nếu không báo tìm thấy thì giá trị không có”. Câu sau là một kéo theo khác và có hướng thông tin khác.

## 4. Điều kiện đủ và điều kiện cần

Với `p ⇒ q`:

- p là **điều kiện đủ** để suy ra q.
- q là **điều kiện cần** để p có thể đúng.

Trong ví dụ chia hết:

```text
Chia hết cho 4 ⇒ chẵn
```

Chia hết cho 4 đủ để bảo đảm chẵn. Chẵn là cần đối với việc chia hết cho 4. Nhưng chẵn chưa đủ: số 2 chẵn mà không chia hết cho 4.

### 4.1. Các cách nói cần đọc đúng hướng

| Cách nói | Công thức |
|---|---|
| Nếu p thì q | p ⇒ q |
| p đủ để có q | p ⇒ q |
| q là cần cho p | p ⇒ q |
| p chỉ nếu q | p ⇒ q |
| p nếu q | q ⇒ p |

Chữ “chỉ” trong “chỉ nếu” thay đổi hướng cần đọc. Viết lại bằng mũi tên thường giúp phát hiện nhầm lẫn trước khi lập luận tiếp.

### 4.2. Cần và đủ là hai chiều

Nếu có cả:

```text
p ⇒ q
q ⇒ p
```

thì p và q là điều kiện cần và đủ của nhau, viết `p ⇔ q`.

Ví dụ, trong số nguyên:

```text
n chẵn ⇔ tồn tại số nguyên k sao cho n = 2k
```

Hai chiều cần được thiết lập. Không thể dùng một chiều đã biết rồi tự thêm chiều còn lại vì hai nội dung có vẻ liên quan.

## 5. Mệnh đề đảo, mệnh đề phản và phản đảo

Từ `p ⇒ q`, có thể tạo những công thức khác:

| Dạng | Công thức | Có luôn tương đương với công thức gốc không? |
|---|---|---|
| Gốc | p ⇒ q | Có |
| Đảo | q ⇒ p | Không |
| Phản | ¬p ⇒ ¬q | Không |
| Phản đảo | ¬q ⇒ ¬p | Có |

Một số tài liệu dùng cách gọi khác nhau cho các dạng biến đổi; công thức cụ thể là điều cần theo dõi.

### 5.1. Vì sao phản đảo tương đương?

Ta có:

```text
p ⇒ q ≡ ¬p ∨ q
¬q ⇒ ¬p ≡ q ∨ ¬p
```

Hai biểu thức cuối chỉ đổi thứ tự của phép “hoặc”, nên có cùng giá trị chân lý.

Với ví dụ chia hết cho 4, phản đảo là:

```text
Nếu n không chẵn thì n không chia hết cho 4.
```

Đây là một cách diễn đạt tương đương của cùng quy tắc.

### 5.2. Vì sao đảo và phản không được bảo đảm?

Chọn n bằng 2:

```text
p: n chia hết cho 4, sai.
q: n chẵn, đúng.
```

Khi đó mệnh đề gốc đúng nhưng:

- `q ⇒ p` sai vì q đúng, p sai.
- `¬p ⇒ ¬q` sai vì ¬p đúng, ¬q sai.

Một phản ví dụ thuộc đúng miền đủ để cho thấy không có tính tương đương chung.

## 6. Kéo theo không tự diễn đạt nguyên nhân, thời gian hay hành động

### 6.1. Quan hệ nhân quả hỏi một câu hỏi khác

Mệnh đề `p ⇒ q` hỏi về các giá trị chân lý được cho phép trong một cách diễn giải. Khẳng định “p là nguyên nhân của q” còn cần một mô hình về cơ chế hoặc cách thay đổi p có ảnh hưởng đến q trong những điều kiện liên quan.

Logic mệnh đề cơ bản không chứa sẵn thông tin đó. Nó không mô tả:

- p có xảy ra trước q không.
- p và q có cùng một nguyên nhân khác không.
- Chủ động thay đổi p có làm q thay đổi không.
- Cơ chế nào truyền ảnh hưởng từ p đến q.

Kéo theo có thể đúng trong một mô hình có quan hệ nhân quả, nhưng chỉ riêng giá trị của kéo theo không đủ để kết luận về quan hệ ấy.

### 6.2. Ví dụ hai giá trị có chung nguồn

Xét mã giả gán hai biến logic độc lập từ cùng một giá trị mode:

```text
p = mode
q = mode
```

Ngay sau hai phép gán, có hai loại trạng thái:

| mode | p | q |
|---|---|---|
| Sai | Sai | Sai |
| Đúng | Đúng | Đúng |

Trên các trạng thái được tạo theo quy tắc đó, `p ⇒ q` luôn đúng. Nhưng phép gán q lấy giá trị từ mode, không lấy từ p. Cả p và q cùng có một nguồn.

Nếu sau đó ta thay riêng p mà giữ q, quan hệ giữa chúng có thể thay đổi. Đây là một hành động ngoài phạm vi những trạng thái vừa tạo theo hai dòng ban đầu. Muốn nói điều gì xảy ra sau hành động đó, phải mô tả phép chuyển trạng thái; bảng chân lý của `p ⇒ q` không tự cung cấp câu trả lời.

Ví dụ cho thấy một bảo đảm cùng đúng/sai có thể đến từ cấu trúc chung của dữ liệu. Nó chưa xác định rằng biến này gây ra biến kia.

### 6.3. Phép kéo theo không có đồng hồ bên trong

Câu:

```text
p ⇒ q
```

không tự nói q xảy ra sau p. Nếu muốn mô tả thời gian, phải đưa thời điểm hoặc trạng thái vào ý nghĩa của p và q.

Ví dụ:

```text
p: Yêu cầu R được gửi ở thời điểm t₀.
q: Yêu cầu R hoàn tất trước t₀ + 5 giây.
```

Khi ấy thời gian nằm trong nội dung đã định nghĩa của các mệnh đề, không nằm trong riêng mũi tên kéo theo. Để bảo đảm `p ⇒ q` trên một hệ thống, còn cần những giả thiết làm phát biểu đúng; chỉ viết mũi tên không tạo được bảo đảm hoàn tất.

### 6.4. Phép kéo theo không thực thi thao tác

Phát biểu “nếu điều kiện đúng thì kết quả đúng” khác với câu lệnh:

```text
if condition:
    perform_action()
```

Câu lệnh chỉ định hành vi khi chạy. Mệnh đề logic mô tả một khẳng định có thể đúng hoặc sai về điều kiện và kết quả. Muốn chứng minh câu lệnh tạo kết quả mong muốn, phải phân tích phần hành động, trạng thái đầu vào và các điều kiện thực thi.

Không nên coi `p ⇒ q` là một lệnh “nếu p đúng thì hãy làm cho q đúng”. Nó không có tác dụng thay đổi chân lý của q.

## 7. Một trường hợp đúng khác với một bảo đảm đúng trên mọi trường hợp

### 7.1. Đánh giá tại một trạng thái

Ở một trạng thái cụ thể, nếu p sai thì `p ⇒ q` đúng. Nhưng điều đó chưa chứng minh một quy tắc sẽ đúng ở những trạng thái khác, đặc biệt những trạng thái p đúng.

Ví dụ, một lần kiểm tra đầu vào không thỏa tiền điều kiện của thuật toán không cho biết thuật toán có đáp ứng hậu điều kiện trên mọi đầu vào thỏa tiền điều kiện hay không.

### 7.2. Phát biểu phổ quát cần loại hết phản ví dụ hợp lệ

Một bảo đảm thường có dạng:

```text
Với mọi x thuộc miền D:
    H(x) ⇒ C(x)
```

Muốn bác bỏ, cần tìm x thuộc D sao cho H(x) đúng và C(x) sai. Muốn chứng minh, cần lập luận rằng không có trường hợp như vậy trong miền.

Thử nhiều x với H(x) sai không kiểm tra được nhánh có nghĩa vụ bảo đảm C. Thử một vài x có H(x) đúng và C(x) đúng cũng chưa tự chứng minh toàn bộ phát biểu nếu miền còn những trường hợp khác.

### 7.3. Tránh bảo đảm rỗng do giả thiết không thể xảy ra

Nếu H(x) không bao giờ đúng trong D, mệnh đề phổ quát trên đúng theo quy tắc kéo theo. Nhưng nó không cung cấp một trường hợp thực tế nào mà C được bảo đảm nhờ đáp ứng H.

Ví dụ:

```text
Với mọi số nguyên n:
    nếu n ≥ 0 và n < 0 thì n = 100.
```

Không số nguyên nào thỏa cả hai điều kiện ở tiền đề. Điều này không phải một phương pháp suy ra các số hợp lệ đều bằng 100. Khi viết đặc tả, cần kiểm tra lớp đầu vào thỏa giả thiết có đúng là lớp mình muốn hỗ trợ hay không.

## 8. Những cách suy luận hợp lệ và không hợp lệ

Giả sử đã biết `p ⇒ q` đúng.

| Thông tin bổ sung | Kết luận | Đánh giá |
|---|---|---|
| p đúng | q đúng | Hợp lệ: khẳng định tiền đề |
| q sai | p sai | Hợp lệ: phủ định hệ quả |
| q đúng | p đúng | Không được bảo đảm |
| p sai | q sai | Không được bảo đảm |

Hai dạng hợp lệ thường được gọi là **modus ponens** và **modus tollens**.

Ví dụ với chia hết cho 4 và tính chẵn:

- Biết n chia hết cho 4, suy ra n chẵn.
- Biết n không chẵn, suy ra n không chia hết cho 4.
- Biết n chẵn, chưa đủ để kết luận chia hết cho 4.
- Biết n không chia hết cho 4, chưa đủ để kết luận không chẵn.

Hai sai lầm ở cuối thường xuất phát từ việc lén thay mệnh đề gốc bằng mệnh đề đảo hoặc mệnh đề phản.

## 9. Ví dụ đọc một hợp đồng tìm kiếm

Giả sử một thao tác tìm kiếm luôn kết thúc trên các đầu vào đang xét. Đặt:

```text
E: Giá trị q có xuất hiện trong dãy a.
F: Thao tác báo tìm thấy và trả một chỉ số hợp lệ chứa q.
```

Hai bảo đảm khác nhau là:

```text
F ⇒ E
E ⇒ F
```

Dòng đầu nói rằng một kết quả báo tìm thấy đúng kiểu F không được khẳng định sự hiện diện sai. Dòng sau nói rằng khi giá trị thật sự có mặt, thao tác phải tìm thấy nó.

Nếu một hợp đồng chỉ bảo đảm “khi báo tìm thấy thì chỉ số trả về thật sự chứa q”, nó còn thiếu bảo đảm không bỏ sót. Một chương trình luôn báo không tìm thấy không vi phạm riêng điều kiện một chiều đó.

Ngược lại, nếu muốn một chức năng tìm kiếm đầy đủ, cần mô tả cả trường hợp có mặt, không có mặt, miền chỉ số và giá trị báo không tìm thấy. Nếu cần lần xuất hiện đầu tiên, phải thêm điều kiện riêng; sự hiện diện không tự quyết định vị trí nào trong các vị trí trùng nhau được trả về.

Đây là cách dùng kéo theo để phân tích nghĩa vụ của đặc tả. Nó không nói sự hiện diện của q là một “nguyên nhân vật lý” tự làm thuật toán tìm đúng; việc tìm đúng còn là tính chất cần được cài đặt và chứng minh.

## 10. Cách đọc một câu “nếu... thì...” cho chính xác

1. **Xác định p và q.** Mỗi vế phải có ý nghĩa rõ, đủ ngữ cảnh và không chứa phép toán ngoài miền.
2. **Xác định phạm vi.** Đang đánh giá một trường hợp hay khẳng định trên mọi đối tượng trong miền?
3. **Tìm trường hợp vi phạm.** p đúng, q sai có thể xảy ra không?
4. **Kiểm tra hướng.** Câu gốc có thật sự cho phép suy ngược từ q về p không?
5. **Phân biệt điều được thêm bằng ngôn ngữ.** Có đang muốn nói về nguyên nhân, thời gian hay một hành động không?
6. **Kiểm tra giả thiết có thể đáp ứng.** Một bảo đảm chỉ có tiền đề bất khả thi có thể không phục vụ mục tiêu thực tế.

Với câu có tính nhân quả hoặc thời gian, đừng ép mọi thông tin vào một mũi tên. Có thể dùng mệnh đề kéo theo cho một phần của đặc tả, nhưng phần cơ chế, thứ tự và điều kiện thực thi phải được mô hình hóa thêm.

## 11. Bài tập tự kiểm tra

### Bài 1: Bảng chân lý

Tính giá trị `p ⇒ q` trong các trường hợp:

```text
A. p đúng, q sai.
B. p sai, q đúng.
C. p sai, q sai.
D. p đúng, q đúng.
```

### Bài 2: Điều kiện cần và đủ

Với số nguyên n, đặt p là “n chia hết cho 6”, q là “n chia hết cho 3”. Giả sử dùng quy tắc `p ⇒ q`. Điều nào là điều kiện đủ, điều nào là điều kiện cần? Lấy một ví dụ cho thấy chiều đảo không luôn đúng.

### Bài 3: Phủ định và phản đảo

Viết phủ định và phản đảo của:

> Nếu một đầu vào được chấp nhận thì đầu vào đó thỏa điều kiện V.

Hai kết quả có phải cùng một công thức không?

### Bài 4: Suy luận từ hệ quả

Biết `p ⇒ q` đúng và q đúng. Có thể kết luận p đúng không? Dùng một hàng của bảng chân lý để giải thích.

### Bài 5: Kéo theo và nguyên nhân

Hai biến logic p và q cùng được gán bằng một biến mode, như phần 6. Ngay sau phép gán, `p ⇒ q` có đúng trên cả hai lựa chọn của mode không? Điều đó có đủ để nói phép gán p là cơ chế tạo ra giá trị q không?

### Bài 6: Phản ví dụ cho một bảo đảm

Muốn bác bỏ:

```text
Với mọi đầu vào x trong D, H(x) ⇒ C(x)
```

cần một trường hợp có những giá trị nào của H và C? Một ví dụ H sai và C sai có đủ không?

## 12. Gợi ý lời giải

**Bài 1.** A sai; B, C và D đúng. Chỉ hàng tiền đề đúng và hệ quả sai làm kéo theo sai.

**Bài 2.** Chia hết cho 6 là điều kiện đủ để chia hết cho 3. Chia hết cho 3 là điều kiện cần để chia hết cho 6. Số 3 chia hết cho 3 nhưng không chia hết cho 6, nên chiều đảo không đúng nói chung.

**Bài 3.** Đặt A là “đầu vào được chấp nhận”, V là điều kiện đã nêu. Phủ định của `A ⇒ V` là `A ∧ ¬V`: đầu vào được chấp nhận nhưng không thỏa V. Phản đảo là `¬V ⇒ ¬A`: nếu không thỏa V thì không được chấp nhận. Phản đảo tương đương công thức gốc; phủ định không tương đương công thức gốc.

**Bài 4.** Không. Hàng p sai, q đúng vẫn làm `p ⇒ q` đúng. Thông tin đã cho không loại được hàng đó.

**Bài 5.** Có, hai trường hợp là cùng đúng hoặc cùng sai nên kéo theo đúng. Nhưng q được gán từ mode; riêng quan hệ chân lý không chứng minh p gây ra q. Cần đọc cơ chế gán và phạm vi trạng thái thay vì suy nhân quả từ mũi tên.

**Bài 6.** Cần x thuộc D với H(x) đúng và C(x) sai. Khi H sai và C sai, kéo theo vẫn đúng nên không phải phản ví dụ cho bảo đảm đã viết.

Phép kéo theo là công cụ chính xác để diễn đạt bảo đảm có điều kiện: tiền đề đúng thì hệ quả không được sai. Khi giữ rõ hướng logic, miền áp dụng và ý nghĩa của từng vế, ta có thể dùng nó để đọc định lý, kiểm tra hợp đồng và xây dựng lập luận mà không nhầm với một khẳng định về nguyên nhân hay một lệnh thực thi hành động.
