# Phủ định, hội, tuyển và tuyển loại trừ

Một điều kiện đơn như “tài khoản đang hoạt động” thường chưa đủ để quyết định hành vi của chương trình. Ta cần ghép nhiều điều kiện: tài khoản hoạt động **và** đã đăng nhập; người dùng là quản trị viên **hoặc** là chủ sở hữu; cấu hình chọn **đúng một** trong hai chế độ.

Logic mệnh đề cung cấp các phép nối để diễn đạt những yêu cầu đó chính xác. Bài học này tập trung vào bốn phép: phủ định, hội, tuyển và tuyển loại trừ. Chúng là nền tảng để đọc biểu thức Boolean, thiết kế điều kiện, xây dựng bảng chân trị và lập luận về tính đúng đắn.

Trong bài, dùng logic cổ điển hai giá trị: mỗi mệnh đề đang xét nhận đúng một giá trị **đúng** hoặc **sai**. Một câu chưa có ngữ cảnh xác định, một phép tính lỗi hoặc một dữ liệu chưa biết cần được làm rõ trước khi coi nó là mệnh đề hai giá trị.

## 1. Mệnh đề thành phần và phép nối

Gọi:

- `P`: người dùng đã đăng nhập.
- `Q`: tài khoản đang hoạt động.

Các mệnh đề ghép gồm:

\[
\neg P,\qquad
P\land Q,\qquad
P\lor Q,\qquad
P\oplus Q.
\]

| Phép | Ký hiệu dùng trong bài | Cách đọc |
|---|---|---|
| Phủ định | `¬P` | Không phải `P` |
| Hội | `P ∧ Q` | `P` và `Q` |
| Tuyển | `P ∨ Q` | `P` hoặc `Q`, cho phép cả hai |
| Tuyển loại trừ | `P ⊕ Q` | Đúng một trong `P`, `Q` |

Phủ định tác động lên một mệnh đề. Ba phép còn lại trong bảng ghép hai mệnh đề.

Một khi đã biết giá trị đúng sai của các mệnh đề thành phần, các phép nối xác định giá trị của mệnh đề ghép. Bản thân bảng chân trị không cần biết vì sao người dùng đã đăng nhập hay tài khoản bị khóa; đó là nội dung của các mệnh đề thành phần.

## 2. Phủ định: đảo giá trị đúng sai

Phủ định của `P`, viết `¬P`, đúng khi `P` sai và sai khi `P` đúng.

| `P` | `¬P` |
|---|---|
| Đúng | Sai |
| Sai | Đúng |

Ví dụ:

- `P`: tác vụ đã hoàn tất.
- `¬P`: tác vụ chưa hoàn tất.

Trong mô hình hai giá trị, phủ định hai lần trở về mệnh đề ban đầu:

\[
\neg\neg P\equiv P.
\]

Ký hiệu `≡` ở bài này dùng để nói hai công thức có cùng giá trị đúng sai với mọi cách gán cho các biến mệnh đề liên quan.

### 2.1. Phủ định không phải thay bằng một ý đối lập bất kỳ

Nếu `P` là “nhiệt độ lớn hơn `30°C`”, với nhiệt độ được mô hình hóa bằng một số thực xác định, phủ định là:

> Nhiệt độ không lớn hơn `30°C`.

Tức là nhiệt độ nhỏ hơn **hoặc bằng** `30°C`. Chỉ viết “nhỏ hơn `30°C`” sẽ bỏ mất trường hợp bằng ngưỡng.

Tương tự:

- Phủ định của “mọi mục đều hợp lệ” là “có ít nhất một mục không hợp lệ”.
- Phủ định của “ít nhất một mục hợp lệ” là “không có mục nào hợp lệ”.
- Phủ định của “hai mã giống nhau” là “hai mã khác nhau”.

Các ví dụ có lượng từ sẽ được học kỹ hơn trong logic vị từ. Ngay ở đây, điều cần giữ là phủ định phải bao phủ chính xác những trường hợp mà phát biểu ban đầu sai.

### 2.2. Phạm vi của dấu phủ định

Hai biểu thức:

\[
(\neg P)\land Q
\]

và:

\[
\neg(P\land Q)
\]

khác nhau.

Biểu thức đầu yêu cầu `P` sai và `Q` đúng. Biểu thức sau chỉ yêu cầu hai mệnh đề không đồng thời đúng.

Với `P` đúng, `Q` sai:

- `(¬P) ∧ Q` sai.
- `¬(P ∧ Q)` đúng.

Dấu ngoặc xác định phần biểu thức mà phủ định tác động lên. Khi đọc hoặc viết điều kiện dài, cần làm rõ phạm vi này trước khi tính.

## 3. Hội: tất cả các điều kiện đều phải đúng

Hội `P ∧ Q` đúng khi và chỉ khi cả `P` và `Q` đều đúng.

| `P` | `Q` | `P ∧ Q` |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Sai |
| Sai | Sai | Sai |

Nếu một vế sai thì cả hội sai.

Ví dụ, gọi:

- `L`: đã đăng nhập.
- `A`: tài khoản hoạt động.

Điều kiện:

\[
L\land A
\]

chỉ cho kết quả đúng khi người dùng đáp ứng cả hai yêu cầu.

### 3.1. Hội của nhiều mệnh đề

Biểu thức:

\[
P\land Q\land R
\]

đúng khi cả ba mệnh đề đều đúng. Nó có thể được hiểu là:

\[
(P\land Q)\land R
\]

hoặc:

\[
P\land(Q\land R),
\]

vì phép hội có tính kết hợp về giá trị chân trị.

Khi một quy tắc yêu cầu tất cả các bước kiểm tra đều đạt, phép hội là cấu trúc tự nhiên.

### 3.2. “Và” trong logic không khẳng định thứ tự thời gian

`P ∧ Q` và `Q ∧ P` có cùng giá trị đúng sai.

Nếu câu nghiệp vụ nói “lưu dữ liệu và sau đó gửi thông báo”, từ “sau đó” chứa yêu cầu về thứ tự mà phép hội đơn thuần chưa diễn đạt. Cần mô hình hóa thêm trình tự thực hiện.

Logic mệnh đề ở đây chỉ ghép các điều kiện đúng sai, không tự mô tả thời điểm hoặc nguyên nhân của các sự kiện.

## 4. Tuyển: ít nhất một điều kiện đúng

Tuyển `P ∨ Q` đúng khi ít nhất một vế đúng. Nếu cả hai đúng, tuyển vẫn đúng.

| `P` | `Q` | `P ∨ Q` |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Đúng |
| Sai | Đúng | Đúng |
| Sai | Sai | Sai |

Đây là **hoặc bao hàm**, cũng gọi là tuyển không loại trừ.

Ví dụ:

- `R`: người dùng là quản trị viên.
- `O`: người dùng là chủ sở hữu tài liệu.

Điều kiện “người dùng là quản trị viên hoặc là chủ sở hữu” thường được mô hình hóa:

\[
R\lor O.
\]

Một người vừa là quản trị viên vừa là chủ sở hữu vẫn thỏa điều kiện. Nếu muốn cấm trường hợp cả hai, cần viết một quy tắc khác.

### 4.1. “Hoặc” trong lời nói có thể mơ hồ

Câu “chọn trà hoặc cà phê” có thể được hiểu là chọn một món, tùy ngữ cảnh. Câu “được hỗ trợ qua email hoặc điện thoại” có thể cho phép cả hai kênh.

Khi chuyển sang công thức, không dựa vào cảm giác từ “hoặc”. Hãy hỏi rõ:

- Ít nhất một được chọn?
- Đúng một được chọn?
- Có được chọn cả hai không?
- Có được không chọn mục nào không?

Bảng chân trị biến những cách hiểu này thành các quy tắc khác nhau.

### 4.2. Tuyển của nhiều mệnh đề

\[
P\lor Q\lor R
\]

đúng nếu có ít nhất một trong ba mệnh đề đúng. Nó chỉ sai khi cả ba đều sai.

Không cần có đúng một vế đúng. Hai hoặc ba vế cùng đúng đều làm tuyển đúng.

## 5. Tuyển loại trừ: đúng một trong hai điều kiện

Tuyển loại trừ, hay XOR, ký hiệu `P ⊕ Q`, đúng khi hai vế có giá trị khác nhau.

| `P` | `Q` | `P ⊕ Q` |
|---|---|---|
| Đúng | Đúng | Sai |
| Đúng | Sai | Đúng |
| Sai | Đúng | Đúng |
| Sai | Sai | Sai |

Nó có hai yêu cầu:

1. Ít nhất một vế đúng.
2. Không có chuyện cả hai cùng đúng.

Do đó:

\[
P\oplus Q
\equiv
(P\lor Q)\land\neg(P\land Q).
\]

Một dạng khác là:

\[
P\oplus Q
\equiv
(P\land\neg Q)\lor(\neg P\land Q).
\]

### 5.1. Ví dụ chọn chế độ cấu hình

Giả sử một tác vụ phải chọn đúng một trong hai chế độ:

- `F`: đọc đầu vào từ tệp.
- `S`: đọc đầu vào từ luồng.

Điều kiện hợp lệ của lựa chọn chế độ là:

\[
F\oplus S.
\]

| Tệp được chọn | Luồng được chọn | Lựa chọn hợp lệ? |
|---|---|---|
| Có | Có | Không |
| Có | Không | Có |
| Không | Có | Có |
| Không | Không | Không |

Điều kiện này chỉ xác định việc chọn chế độ. Nó chưa kiểm tra tệp có tồn tại hay luồng có đọc được hay không. Các điều kiện đó cần được mô hình hóa riêng.

### 5.2. “Không đồng thời” yếu hơn “đúng một”

Nếu chỉ dùng:

\[
\neg(P\land Q),
\]

ta đang yêu cầu **nhiều nhất một** vế đúng. Trường hợp cả hai sai vẫn được chấp nhận.

Nếu dùng:

\[
P\lor Q,
\]

ta đang yêu cầu **ít nhất một** vế đúng. Trường hợp cả hai đúng vẫn được chấp nhận.

Nếu dùng:

\[
P\oplus Q,
\]

ta yêu cầu **đúng một** vế đúng.

| Mục tiêu | Công thức với hai lựa chọn |
|---|---|
| Ít nhất một | `P ∨ Q` |
| Nhiều nhất một | `¬(P ∧ Q)` |
| Đúng một | `P ⊕ Q` |

Các điều kiện này khác nhau ở những trường hợp biên quan trọng: không chọn gì và chọn cả hai.

## 6. Bảng đối chiếu hội, tuyển và tuyển loại trừ

| `P` | `Q` | `P ∧ Q` | `P ∨ Q` | `P ⊕ Q` |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Sai |
| Đúng | Sai | Sai | Đúng | Đúng |
| Sai | Đúng | Sai | Đúng | Đúng |
| Sai | Sai | Sai | Sai | Sai |

Một cách nhớ theo số vế đúng:

- Hội cần **hai** vế đúng.
- Tuyển cần **ít nhất một** vế đúng.
- Tuyển loại trừ cần **đúng một** vế đúng.

OR và XOR chỉ khác nhau ở hàng cả hai vế đúng. Nếu bộ ví dụ không có hàng này, bạn có thể dùng nhầm hai phép mà chưa nhận ra.

## 7. Ghép các phép nối và dùng dấu ngoặc

Với nhiều phép nối, cần xác định cấu trúc trước khi tính.

Xét:

\[
(P\lor Q)\land\neg R.
\]

Cách tính:

1. Tính `P ∨ Q`.
2. Tính `¬R`.
3. Lấy hội của hai kết quả.

Biểu thức đúng khi có ít nhất một trong `P,Q` đúng và `R` sai.

### 7.1. Một cặp dấu ngoặc có thể đổi ý nghĩa

So sánh:

\[
P\lor(Q\land R)
\]

với:

\[
(P\lor Q)\land R.
\]

Chọn `P` đúng, `Q` sai, `R` sai:

- Công thức thứ nhất đúng vì `P` đúng.
- Công thức thứ hai sai vì yêu cầu thêm `R`.

Một trường hợp phản ví dụ đủ cho thấy hai công thức không tương đương.

### 7.2. Quy ước ưu tiên không thay thế sự rõ ràng

Trong nhiều cách viết, phủ định được ưu tiên trước hội, rồi đến tuyển. Tuy nhiên, quy ước với các ký hiệu khác hoặc trong các ngôn ngữ lập trình có thể cần tra riêng.

Trong tài liệu học và đặc tả, nên dùng dấu ngoặc khi trộn nhiều phép, đặc biệt với XOR. Việc nhìn rõ cấu trúc thường hữu ích hơn tiết kiệm một cặp ngoặc.

### 7.3. Bảng chân trị cho công thức ghép

Với:

\[
H=(P\lor Q)\land\neg R,
\]

ta có:

| `P` | `Q` | `R` | `P ∨ Q` | `¬R` | `H` |
|---|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Sai | Sai |
| Đúng | Đúng | Sai | Đúng | Đúng | Đúng |
| Đúng | Sai | Đúng | Đúng | Sai | Sai |
| Đúng | Sai | Sai | Đúng | Đúng | Đúng |
| Sai | Đúng | Đúng | Đúng | Sai | Sai |
| Sai | Đúng | Sai | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Sai | Sai | Sai |
| Sai | Sai | Sai | Sai | Đúng | Sai |

Với ba biến mệnh đề không bị ràng buộc, có `2³=8` cách gán. Việc tạo các cột trung gian giúp tránh nhầm phép tính và kiểm tra đầy đủ từng trường hợp.

## 8. Phủ định mệnh đề ghép bằng De Morgan

Hai quy tắc quan trọng:

\[
\neg(P\land Q)
\equiv
\neg P\lor\neg Q,
\]

và:

\[
\neg(P\lor Q)
\equiv
\neg P\land\neg Q.
\]

Khi đưa phủ định vào trong, phải đổi hội thành tuyển hoặc tuyển thành hội.

### 8.1. Phủ định “cả hai đều đạt”

Gọi:

- `P`: kiểm tra định dạng đạt.
- `Q`: kiểm tra nội dung đạt.

“Không phải cả hai kiểm tra đều đạt” có nghĩa là:

\[
\neg(P\land Q).
\]

Tương đương:

\[
\neg P\lor\neg Q.
\]

Chỉ cần một kiểm tra không đạt là điều kiện phủ định đúng. Không cần cả hai cùng không đạt.

### 8.2. Phủ định “ít nhất một đạt”

“Không có kiểm tra nào trong hai kiểm tra đạt” là:

\[
\neg(P\lor Q)
\equiv
\neg P\land\neg Q.
\]

Lúc này cả hai kiểm tra đều phải không đạt.

### 8.3. Phủ định XOR

XOR đúng khi hai vế khác nhau, nên phủ định XOR đúng khi hai vế giống nhau:

\[
\neg(P\oplus Q)
\equiv
(P\land Q)\lor(\neg P\land\neg Q).
\]

Điều này chấp nhận cả trường hợp hai vế đúng và trường hợp hai vế sai.

## 9. Một số tính chất để kiểm tra và rút gọn

Gọi `⊤` là mệnh đề luôn đúng và `⊥` là mệnh đề luôn sai.

| Tính chất | Công thức |
|---|---|
| Phủ định kép | `¬¬P ≡ P` |
| Phần tử trung hòa của hội | `P ∧ ⊤ ≡ P` |
| Phần tử trung hòa của tuyển | `P ∨ ⊥ ≡ P` |
| Hội với sai | `P ∧ ⊥ ≡ ⊥` |
| Tuyển với đúng | `P ∨ ⊤ ≡ ⊤` |
| Lặp trong hội | `P ∧ P ≡ P` |
| Lặp trong tuyển | `P ∨ P ≡ P` |
| Mâu thuẫn | `P ∧ ¬P ≡ ⊥` |
| Tuyển một mệnh đề với phủ định | `P ∨ ¬P ≡ ⊤` |
| XOR với sai | `P ⊕ ⊥ ≡ P` |
| XOR với đúng | `P ⊕ ⊤ ≡ ¬P` |
| XOR một mệnh đề với chính nó | `P ⊕ P ≡ ⊥` |

Hội, tuyển và XOR đều có tính giao hoán về giá trị chân trị:

\[
P\land Q\equiv Q\land P,
\]

và tương tự cho `∨`, `⊕`.

Các phép này cũng có tính kết hợp. Tuy nhiên, hội và tuyển có tính lặp như bảng, còn XOR thì không: lặp một điều kiện trong XOR có thể làm thay đổi kết quả hoàn toàn.

## 10. XOR với nhiều hơn hai điều kiện: chẵn lẻ khác đúng một

Với hai mệnh đề, XOR tương đương “đúng một”. Nhưng nếu nối ba mệnh đề:

\[
(P\oplus Q)\oplus R,
\]

kết quả đúng khi số mệnh đề đúng là số lẻ: một **hoặc ba**.

Ví dụ:

\[
(\text{Đúng}\oplus\text{Đúng})\oplus\text{Đúng}
=
\text{Sai}\oplus\text{Đúng}
=
\text{Đúng}.
\]

Cả ba mệnh đề đều đúng mà công thức vẫn đúng. Vì vậy, không thể dùng chuỗi XOR ba vế để diễn đạt “chỉ đúng một trong ba”.

### 10.1. Công thức đúng một trong ba

Điều kiện đúng một trong `P,Q,R` là:

\[
(P\land\neg Q\land\neg R)
\lor
(\neg P\land Q\land\neg R)
\lor
(\neg P\land\neg Q\land R).
\]

Một cách khác là yêu cầu ít nhất một đúng và không có cặp nào cùng đúng:

\[
(P\lor Q\lor R)
\land\neg(P\land Q)
\land\neg(P\land R)
\land\neg(Q\land R).
\]

Khi có nhiều lựa chọn, việc đếm số lựa chọn đúng rồi so với `1` có thể dễ đọc hơn trong chương trình. Nhưng về logic, phải giữ đúng yêu cầu “đúng một”, thay vì suy rộng ý nghĩa của XOR hai vế.

### 10.2. XOR dùng cho kiểm tra chẵn lẻ

XOR nhiều bit có ích khi muốn biết số bit `1` là chẵn hay lẻ. Đây là một mục tiêu khác với kiểm tra một lựa chọn duy nhất.

Cùng một phép nối có thể phục vụ nhiều bài toán; cần xác định chính xác thuộc tính mà công thức đang tính.

## 11. Liên hệ với biểu thức Boolean trong chương trình

Trong Java, với các toán hạng Boolean:

| Logic | Biểu thức Java thường dùng |
|---|---|
| `¬P` | `!p` |
| `P ∧ Q` | `p && q` |
| `P ∨ Q` | `p || q` |
| `P ⊕ Q` | `p ^ q` |

Ví dụ:

```java
boolean canEdit =
        isSignedIn
        && isActive
        && (isAdmin || isOwner)
        && !isBlocked;
```

Biểu thức thể hiện bốn yêu cầu:

- Đã đăng nhập.
- Tài khoản hoạt động.
- Là quản trị viên hoặc chủ sở hữu, cho phép cả hai.
- Không bị chặn.

Nếu thay `isAdmin || isOwner` bằng `isAdmin ^ isOwner`, người vừa là quản trị viên vừa là chủ sở hữu sẽ bị loại. Đây là thay đổi chính sách, không chỉ là thay toán tử.

### 11.1. Giá trị logic khác thứ tự đánh giá

Logic mô tả giá trị đúng sai. Chương trình còn có quy tắc đánh giá biểu thức.

Với `&&` trong Java, nếu vế trái sai thì không cần đánh giá vế phải. Với `||`, nếu vế trái đúng thì không cần đánh giá vế phải. Đó là đánh giá ngắn mạch.

Ví dụ:

```java
boolean ready = item != null && item.isReady();
```

Nếu `item` là `null`, lời gọi `item.isReady()` không được thực hiện. Thứ tự này có ý nghĩa với khả năng đánh giá biểu thức.

Toán tử `^` trên Boolean đánh giá cả hai toán hạng; nó không có quy tắc ngắn mạch như `&&` và `||`. Trong ngữ cảnh khác, `^` còn được dùng với các giá trị nguyên để XOR từng bit, nên cần đọc cùng kiểu của toán hạng.

### 11.2. Tương đương chân trị chưa phải tương đương mọi hành vi thực thi

Nếu các biểu thức chỉ biểu thị các giá trị Boolean đã xác định và không có tác dụng phụ, các luật logic là công cụ trực tiếp để rút gọn.

Nếu các vế có lời gọi làm thay đổi dữ liệu, có thể phát sinh lỗi hoặc phụ thuộc thứ tự, việc đổi chỗ hay loại một vế còn có thể thay đổi hành vi chương trình.

Ví dụ, `p && q` và `q && p` có cùng bảng chân trị, nhưng đổi thứ tự hai lời gọi thực tế có thể làm thay đổi việc gọi hàm nào trước hoặc hàm nào được bỏ qua. Cần xem cả ngữ nghĩa thực thi khi áp dụng luật logic vào mã.

## 12. Ví dụ mô hình hóa từ yêu cầu bằng lời

Yêu cầu:

> Cho phép chỉnh sửa khi tài khoản đã đăng nhập, đang hoạt động, không bị chặn và người dùng là quản trị viên hoặc chủ sở hữu tài liệu.

### Bước 1 — Đặt tên cho các mệnh đề

- `L`: đã đăng nhập.
- `A`: đang hoạt động.
- `B`: bị chặn.
- `R`: là quản trị viên.
- `O`: là chủ sở hữu.

### Bước 2 — Làm rõ “hoặc”

Giả sử người dùng được phép đồng thời là quản trị viên và chủ sở hữu. Khi đó, chọn tuyển `R ∨ O`, không dùng XOR.

### Bước 3 — Viết công thức

\[
E=L\land A\land\neg B\land(R\lor O).
\]

### Bước 4 — Kiểm tra các nhóm trường hợp

| Tình huống | Kết quả theo công thức |
|---|---|
| Đã đăng nhập, hoạt động, không bị chặn, chỉ là chủ sở hữu | Cho phép |
| Đã đăng nhập, hoạt động, không bị chặn, vừa quản trị viên vừa chủ sở hữu | Cho phép |
| Đã đăng nhập, hoạt động, không bị chặn, không có cả hai tư cách | Từ chối |
| Chưa đăng nhập dù có tư cách quản trị viên | Từ chối |
| Bị chặn dù các điều kiện khác đều đạt | Từ chối |

Bảng này minh họa những nhóm quan trọng. Bảng chân trị đầy đủ của năm biến không ràng buộc có `2⁵=32` hàng.

### Bước 5 — Viết điều kiện từ chối

Phủ định điều kiện cho phép:

\[
\neg E
\equiv
\neg L\lor\neg A\lor B\lor\neg(R\lor O).
\]

Áp dụng De Morgan:

\[
\neg E
\equiv
\neg L\lor\neg A\lor B\lor(\neg R\land\neg O).
\]

Diễn giải: từ chối nếu chưa đăng nhập, tài khoản không hoạt động, bị chặn, hoặc người dùng không phải quản trị viên và cũng không phải chủ sở hữu.

Cần giữ hội trong nhóm cuối. Nếu viết `¬R ∨ ¬O`, người chỉ có một trong hai tư cách sẽ bị từ chối, trái với yêu cầu ban đầu.

## 13. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách kiểm tra |
|---|---|
| OR nghĩa là chỉ một vế đúng | Xét trường hợp cả hai vế đúng: OR vẫn đúng |
| XOR nghĩa là ít nhất một | Xét trường hợp cả hai đúng: XOR sai |
| “Không cả hai” nghĩa là “cả hai đều không” | Xét một vế đúng, một vế sai |
| Phủ định chỉ đổi dấu của từng vế, giữ nguyên phép nối | Áp dụng De Morgan: phải đổi hội và tuyển |
| Thêm dấu phủ định vào một phần là phủ định cả công thức | Dùng dấu ngoặc để chỉ rõ phạm vi |
| XOR nhiều vế là đúng một | Thử ba vế cùng đúng: XOR nối tiếp cho đúng |
| Bỏ dấu ngoặc không ảnh hưởng | Tìm một cách gán phân biệt hai cách nhóm |
| Đúng bảng chân trị thì mọi cách viết mã đều có cùng hành vi | Kiểm tra ngắn mạch, tác dụng phụ và điều kiện đánh giá |
| Các biến mệnh đề luôn độc lập trong nghiệp vụ | Ghi thêm những ràng buộc thực tế nếu có |

Khi nghiệp vụ có ràng buộc giữa các biến, một số hàng chân trị có thể không xảy ra trong hệ thống. Vẫn cần phân biệt bảng chân trị của phép nối với tập trạng thái mà mô hình nghiệp vụ cho phép.

## 14. Bài tập tự kiểm tra

### Bài 1 — Tính trực tiếp

Cho `P` đúng, `Q` sai. Tính:

1. `¬P`.
2. `P ∧ Q`.
3. `P ∨ Q`.
4. `P ⊕ Q`.

**Gợi ý trả lời:** lần lượt là sai, sai, đúng, đúng.

### Bài 2 — Phân biệt OR và XOR

Một thông báo được gửi nếu người dùng chọn email hoặc SMS; hệ thống cho phép chọn cả hai. Dùng tuyển hay tuyển loại trừ?

**Gợi ý trả lời:** dùng tuyển `E ∨ S`. Nếu chỉ kiểm tra “có kênh nào được chọn”, cả hai được chọn vẫn phải hợp lệ. Việc thực hiện gửi từng kênh là bước khác.

### Bài 3 — Nhiều nhất một

Hai chế độ có thể đều tắt, nhưng không được cùng bật. Công thức nào phù hợp?

**Gợi ý trả lời:** `¬(P ∧ Q)`. XOR sẽ loại thêm trường hợp cả hai tắt, nên mạnh hơn yêu cầu.

### Bài 4 — Phủ định đúng phạm vi

Phủ định của `P ∧ Q` có phải `¬P ∧ ¬Q` không?

**Gợi ý trả lời:** không. Phủ định đúng là `¬P ∨ ¬Q`. Với `P` đúng và `Q` sai, công thức gốc sai nên phủ định phải đúng; `¬P ∧ ¬Q` lại sai.

### Bài 5 — Dấu ngoặc

Tìm một cách gán làm `P ∨ (Q ∧ R)` khác `(P ∨ Q) ∧ R`.

**Gợi ý trả lời:** chọn `P` đúng, `Q` sai, `R` sai. Công thức thứ nhất đúng, công thức thứ hai sai.

### Bài 6 — XOR ba vế

Nếu `P,Q,R` đều đúng, `P ⊕ Q ⊕ R` đúng hay sai? Nó có thể dùng để kiểm tra đúng một trong ba lựa chọn không?

**Gợi ý trả lời:** đúng. Vì vậy, không thể dùng trực tiếp để kiểm tra đúng một. Chuỗi XOR kiểm tra tính lẻ của số vế đúng.

### Bài 7 — Rút gọn

Rút gọn:

\[
(P\land\top)\lor\bot.
\]

**Gợi ý trả lời:** tương đương `P`.

### Bài 8 — Viết lại điều kiện lỗi

Một dữ liệu được chấp nhận khi `formatValid ∧ contentValid`. Viết điều kiện từ chối bằng hai biến đã phủ định.

**Gợi ý trả lời:** `¬formatValid ∨ ¬contentValid`. Chỉ cần một kiểm tra không đạt là dữ liệu bị từ chối theo quy tắc này.

### Bài 9 — Phát hiện thay đổi chính sách

Một điều kiện dùng `isAdmin || isOwner`. Nếu đổi thành `isAdmin ^ isOwner`, nhóm nào thay đổi kết quả?

**Gợi ý trả lời:** người vừa là quản trị viên vừa là chủ sở hữu. OR cho đúng, XOR cho sai. Những trường hợp còn lại có cùng kết quả giữa hai phép.

## 15. Từ phép nối đến lập luận

Phủ định đổi đúng thành sai và sai thành đúng. Hội yêu cầu tất cả, tuyển yêu cầu ít nhất một, tuyển loại trừ hai vế yêu cầu đúng một. Dấu ngoặc và phạm vi phủ định quyết định cấu trúc của điều kiện.

Khi gặp một yêu cầu bằng lời, hãy xác định mệnh đề thành phần, làm rõ “hoặc”, viết công thức rồi kiểm tra các trường hợp cả hai đúng và cả hai sai. Những bước đó tạo nền tảng để học tương đương logic, quy tắc suy luận, chứng minh và đặc tả tính đúng đắn của chương trình.
