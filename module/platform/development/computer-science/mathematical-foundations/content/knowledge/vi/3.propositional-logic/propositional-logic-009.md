# Dạng chuẩn hội, dạng chuẩn tuyển và chuyển đổi công thức

Trong chương **Logic mệnh đề**, bài học này trình bày hai cách chuẩn hóa công thức logic thường dùng: dạng chuẩn hội (CNF) và dạng chuẩn tuyển (DNF). Người học sẽ nhận diện cấu trúc của từng dạng, chuyển đổi công thức bằng các luật tương đương, xây dựng dạng chuẩn từ bảng chân trị và hiểu vì sao các dạng này hữu ích trong mô hình hóa cũng như kiểm tra tính đúng đắn của chương trình.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. CNF và DNF giúp biểu diễn một điều kiện logic theo cấu trúc có quy tắc, từ đó thuận tiện cho suy luận, thiết kế mạch số, đặc tả điều kiện và bài toán thỏa mãn logic.

Sau bài học, người học có thể:

- Phân biệt literal, clause, term, CNF và DNF.
- Nhận diện một công thức đã ở dạng chuẩn hội hoặc dạng chuẩn tuyển.
- Dùng các luật tương đương để loại bỏ kéo theo, tương đương, đẩy phủ định vào trong và phân phối phép hội/tuyển.
- Chuyển một công thức sang CNF hoặc DNF mà vẫn giữ nguyên giá trị chân lý.
- Xây dựng dạng chuẩn tắc từ các hàng của bảng chân trị.
- Hiểu sự khác nhau giữa tương đương logic và chỉ tương đương về tính thỏa mãn trong một số phép biến đổi phục vụ SAT.

## 1. Ôn lại các phép nối logic

Một công thức logic mệnh đề được xây dựng từ các biến mệnh đề và các phép nối logic. Trong bài này, ta dùng các ký hiệu:

| Ký hiệu | Tên gọi | Ý nghĩa |
|---|---|---|
| `¬P` | Phủ định | Đúng khi `P` sai |
| `P ∧ Q` | Hội (AND) | Đúng khi cả `P` và `Q` đều đúng |
| `P ∨ Q` | Tuyển (OR) | Đúng khi ít nhất một trong `P`, `Q` đúng |
| `P → Q` | Kéo theo | Sai khi `P` đúng và `Q` sai |
| `P ↔ Q` | Tương đương | Đúng khi `P` và `Q` có cùng giá trị chân lý |

Ký hiệu `⊤` biểu thị chân lý (đúng), còn `⊥` biểu thị mâu thuẫn (sai). Khi không có dấu ngoặc, cần tuân thủ quy ước ưu tiên phép nối; để tránh mơ hồ, nên đặt ngoặc rõ ràng trong các công thức nhiều tầng.

Một **phép gán chân trị** gán mỗi biến mệnh đề một trong hai giá trị `0` (sai) hoặc `1` (đúng). Giá trị của công thức được xác định từ phép gán và ngữ nghĩa của các phép nối. Hai công thức `F` và `G` **tương đương logic**, ký hiệu `F ≡ G`, nếu chúng có cùng giá trị chân lý với mọi phép gán cho các biến xuất hiện trong hai công thức.

## 2. Literal, clause và term

Ba khái niệm này là nền tảng để mô tả CNF và DNF.

- **Literal (hạng tử nguyên tử):** một biến mệnh đề `p` hoặc phủ định của biến đó `¬p`.
- **Clause (mệnh đề tuyển):** phép tuyển của một hoặc nhiều literal, ví dụ `p ∨ ¬q ∨ r`.
- **Term (hạng tử hội):** phép hội của một hoặc nhiều literal, ví dụ `p ∧ ¬q ∧ r`.

Một literal đơn có thể được xem đồng thời là clause một literal và term một literal. Trong ngữ cảnh này, “term” chỉ một thành phần hội trong DNF, không phải một số hạng số học.

Ví dụ với công thức:

\[
(p \lor \neg q) \land (r \lor s \lor \neg t)
\]

ta có hai clause: `(p ∨ ¬q)` và `(r ∨ s ∨ ¬t)`. Hai clause được nối với nhau bằng phép hội.

Với công thức:

\[
(p \land \neg q) \lor (r \land s)
\]

ta có hai term: `(p ∧ ¬q)` và `(r ∧ s)`. Hai term được nối với nhau bằng phép tuyển.

## 3. Dạng chuẩn hội (CNF)

**Dạng chuẩn hội** (*Conjunctive Normal Form*, viết tắt CNF) là một công thức có cấu trúc phép hội của các clause; mỗi clause là phép tuyển của các literal.

Dạng tổng quát:

\[
C_1 \land C_2 \land \cdots \land C_m,
\]

trong đó mỗi clause có dạng:

\[
C_i = (\ell_{i1} \lor \ell_{i2} \lor \cdots \lor \ell_{ik_i}),
\]

và mỗi `ℓ` là một literal. Ví dụ:

\[
(p \lor q \lor \neg r)
\land (\neg p \lor s)
\land (q \lor \neg s).
\]

Một công thức CNF đúng khi mọi clause đều đúng. Mỗi clause chỉ cần ít nhất một literal đúng; do đó toàn bộ công thức là hội của các điều kiện tuyển.

Trong CNF, phủ định chỉ xuất hiện trực tiếp trước biến mệnh đề, không phủ định cả một biểu thức phức tạp. Ví dụ `¬(p ∧ q)` chưa phải CNF theo định nghĩa cấu trúc này; công thức tương đương `¬p ∨ ¬q` là một clause và đã ở CNF.

## 4. Dạng chuẩn tuyển (DNF)

**Dạng chuẩn tuyển** (*Disjunctive Normal Form*, viết tắt DNF) là một công thức có cấu trúc phép tuyển của các term; mỗi term là phép hội của các literal.

Dạng tổng quát:

\[
T_1 \lor T_2 \lor \cdots \lor T_n,
\]

trong đó mỗi term có dạng:

\[
T_i = (\ell_{i1} \land \ell_{i2} \land \cdots \land \ell_{ik_i}).
\]

Ví dụ:

\[
(p \land \neg q)
\lor (r \land s \land \neg t)
\lor (\neg p \land q).
\]

Một công thức DNF đúng khi có ít nhất một term đúng. Mỗi term là hội của các điều kiện, nên tất cả literal trong term đó phải đúng cùng lúc.

Tương tự CNF, phủ định trong DNF chỉ xuất hiện trực tiếp trước biến. Công thức `¬(p ∨ q)` chưa ở DNF, nhưng công thức tương đương `¬p ∧ ¬q` là một term và đã ở DNF.

## 5. So sánh CNF và DNF

| Tiêu chí | CNF | DNF |
|---|---|---|
| Cấu trúc ngoài cùng | Phép hội (`∧`) | Phép tuyển (`∨`) |
| Thành phần bên trong | Clause, mỗi clause là phép tuyển literal | Term, mỗi term là phép hội literal |
| Điều kiện để công thức đúng | Mọi clause đều đúng | Có ít nhất một term đúng |
| Cách nhìn trực giác | Tất cả các ràng buộc đều phải thỏa | Chỉ cần một phương án điều kiện thỏa |
| Ứng dụng thường gặp | SAT solver, ràng buộc và mạch logic | Liệt kê các trường hợp làm công thức đúng, mô tả nhánh điều kiện |

Ví dụ cùng một điều kiện có thể biểu diễn ở cả hai dạng:

\[
(p \land \neg r) \lor (q \land \neg r)
\]

là DNF; theo luật phân phối, công thức tương đương là:

\[
(p \lor q) \land \neg r,
\]

là CNF.

CNF và DNF là hai cấu trúc khác nhau, nhưng một công thức mệnh đề bất kỳ đều có thể được chuyển sang một công thức CNF tương đương và một công thức DNF tương đương. Các công thức tương đương có thể khác nhau đáng kể về số lượng literal và kích thước.

## 6. Các luật tương đương dùng khi chuyển đổi

Chuyển đổi công thức phải bảo toàn giá trị chân lý. Ta dùng các luật tương đương sau.

### 6.1. Khử kéo theo và tương đương

Kéo theo có thể được thay bằng phủ định và tuyển:

\[
P \to Q \equiv \neg P \lor Q.
\]

Tương đương có thể được thay bằng hai chiều kéo theo:

\[
P \leftrightarrow Q
\equiv (P \to Q) \land (Q \to P)
\]

hay:

\[
(\neg P \lor Q) \land (\neg Q \lor P).
\]

Một biểu diễn khác của tương đương là:

\[
(P \land Q) \lor (\neg P \land \neg Q).
\]

Sau bước này, công thức chỉ còn các phép `¬`, `∧`, `∨`.

### 6.2. Luật De Morgan và phủ định kép

Để đưa phủ định vào sát biến, dùng:

\[
\neg(P \land Q) \equiv \neg P \lor \neg Q,
\]

\[
\neg(P \lor Q) \equiv \neg P \land \neg Q,
\]

\[
\neg(\neg P) \equiv P.
\]

Ví dụ:

\[
\neg(p \land (q \lor \neg r))
\equiv \neg p \lor \neg(q \lor \neg r)
\equiv \neg p \lor (\neg q \land r).
\]

Kết quả chỉ còn phủ định trước các biến. Dạng trung gian này gọi là **dạng chuẩn phủ định** (*Negation Normal Form*, NNF).

### 6.3. Luật phân phối

Để chuyển sang CNF, ta cần phân phối phép tuyển qua phép hội:

\[
P \lor (Q \land R)
\equiv (P \lor Q) \land (P \lor R).
\]

Để chuyển sang DNF, ta phân phối phép hội qua phép tuyển:

\[
P \land (Q \lor R)
\equiv (P \land Q) \lor (P \land R).
\]

Các luật phân phối có thể áp dụng lặp lại với các biểu thức con phức tạp, không chỉ với biến đơn.

### 6.4. Các luật rút gọn thường dùng

Sau khi phân phối, công thức có thể chứa phần dư thừa. Các luật sau giúp đơn giản hóa:

| Luật | Phép hội | Phép tuyển |
|---|---|---|
| Lũy đẳng | `P ∧ P ≡ P` | `P ∨ P ≡ P` |
| Phần tử trung hòa | `P ∧ ⊤ ≡ P` | `P ∨ ⊥ ≡ P` |
| Phần tử hấp thụ | `P ∧ ⊥ ≡ ⊥` | `P ∨ ⊤ ≡ ⊤` |
| Bù | `P ∧ ¬P ≡ ⊥` | `P ∨ ¬P ≡ ⊤` |
| Hấp thụ | `P ∧ (P ∨ Q) ≡ P` | `P ∨ (P ∧ Q) ≡ P` |

Tính giao hoán và kết hợp cũng cho phép đổi thứ tự hoặc nhóm lại các thành phần mà không đổi giá trị chân lý. Khi rút gọn, phải áp dụng luật tương đương; không được tự ý bỏ một literal hay clause chỉ vì chúng “có vẻ không cần thiết”.

## 7. Quy trình chuyển công thức sang CNF

Một quy trình tổng quát để đưa công thức về CNF:

1. **Loại bỏ `→` và `↔`:** thay chúng bằng `¬`, `∧`, `∨` theo các luật tương đương.
2. **Đưa về NNF:** dùng De Morgan và phủ định kép để mọi dấu phủ định chỉ đứng trước biến.
3. **Phân phối `∨` qua `∧`:** áp dụng `P ∨ (Q ∧ R) ≡ (P ∨ Q) ∧ (P ∨ R)` cho đến khi biểu thức trở thành hội của các clause.
4. **Rút gọn:** loại literal trùng trong clause, clause trùng và các phần dư thừa nếu có thể chứng minh tương đương.
5. **Kiểm tra cấu trúc:** xác nhận công thức ngoài cùng là `∧` của các biểu thức chỉ gồm `∨` và literal.

### Ví dụ: chuyển một công thức sang CNF

Xét:

\[
F = \neg(p \to q) \lor (r \land s).
\]

**Bước 1 — Khử kéo theo.** Vì `p → q ≡ ¬p ∨ q`, ta có:

\[
F \equiv \neg(\neg p \lor q) \lor (r \land s).
\]

**Bước 2 — Đưa phủ định vào trong.** Theo De Morgan và phủ định kép:

\[
F \equiv (p \land \neg q) \lor (r \land s).
\]

**Bước 3 — Phân phối tuyển qua hội.** Phân phối lần lượt hai thành phần của term thứ nhất:

\[
\begin{aligned}
F &\equiv (p \lor (r \land s))
      \land (\neg q \lor (r \land s)) \\
  &\equiv (p \lor r) \land (p \lor s)
      \land (\neg q \lor r) \land (\neg q \lor s).
\end{aligned}
\]

Kết quả là CNF gồm bốn clause:

\[
\boxed{(p \lor r) \land (p \lor s)
\land (\neg q \lor r) \land (\neg q \lor s)}.
\]

Mỗi clause là một phép tuyển literal và toàn bộ các clause được nối bằng phép hội. Tất cả bước biến đổi đều dùng luật tương đương, nên công thức kết quả tương đương logic với `F` ban đầu.

## 8. Quy trình chuyển công thức sang DNF

Quy trình đưa công thức về DNF tương tự, nhưng dùng luật phân phối theo chiều ngược lại:

1. **Loại bỏ `→` và `↔`.**
2. **Đưa về NNF.**
3. **Phân phối `∧` qua `∨`:** áp dụng `P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R)` cho đến khi biểu thức trở thành tuyển của các term.
4. **Rút gọn:** loại literal trùng, term trùng và phần dư thừa khi có căn cứ tương đương.
5. **Kiểm tra cấu trúc:** xác nhận công thức ngoài cùng là `∨` của các biểu thức chỉ gồm `∧` và literal.

### Ví dụ: chuyển một công thức sang DNF

Xét công thức CNF:

\[
G = (p \lor q) \land \neg r.
\]

Phân phối phép hội `∧` qua phép tuyển `∨`:

\[
\begin{aligned}
G &\equiv (p \land \neg r) \lor (q \land \neg r).
\end{aligned}
\]

Kết quả:

\[
\boxed{(p \land \neg r) \lor (q \land \neg r)}.
\]

Đây là DNF gồm hai term. Công thức đúng khi `r` sai và ít nhất một trong `p`, `q` đúng.

## 9. Dạng chuẩn tắc từ bảng chân trị

Ngoài cách dùng luật tương đương và phân phối, ta có thể xây dựng CNF và DNF trực tiếp từ bảng chân trị. Hai dạng tạo được theo cách này thường được gọi là **dạng chuẩn tắc** (*canonical form*): mỗi term hoặc clause chứa đúng một literal cho mỗi biến đang xét.

### 9.1. Dạng tuyển chuẩn tắc từ các hàng đúng

Với mỗi hàng của bảng chân trị mà công thức nhận giá trị `1`, tạo một **minterm** bằng phép hội tất cả biến:

- Biến có giá trị `1` trong hàng được viết ở dạng không phủ định.
- Biến có giá trị `0` trong hàng được viết ở dạng phủ định.

Minterm chỉ đúng tại đúng hàng đó. Lấy phép tuyển tất cả minterm của các hàng đúng, ta thu được DNF chuẩn tắc.

### 9.2. Dạng hội chuẩn tắc từ các hàng sai

Với mỗi hàng mà công thức nhận giá trị `0`, tạo một **maxterm** bằng phép tuyển tất cả biến:

- Biến có giá trị `1` trong hàng được viết ở dạng phủ định.
- Biến có giá trị `0` trong hàng được viết ở dạng không phủ định.

Maxterm chỉ sai tại đúng hàng đó. Lấy phép hội tất cả maxterm của các hàng sai, ta thu được CNF chuẩn tắc.

### 9.3. Ví dụ: XOR của hai biến

Xét công thức `F = p ⊕ q`, đúng khi hai biến có giá trị khác nhau.

| `p` | `q` | `p ⊕ q` | Minterm nếu đúng | Maxterm nếu sai |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | — | `p ∨ q` |
| 0 | 1 | 1 | `¬p ∧ q` | — |
| 1 | 0 | 1 | `p ∧ ¬q` | — |
| 1 | 1 | 0 | — | `¬p ∨ ¬q` |

Từ hai hàng đúng, DNF chuẩn tắc là:

\[
F \equiv (\neg p \land q) \lor (p \land \neg q).
\]

Từ hai hàng sai, CNF chuẩn tắc là:

\[
F \equiv (p \lor q) \land (\neg p \lor \neg q).
\]

Hai công thức có cấu trúc khác nhau nhưng đều biểu diễn chính xác XOR. Cách xây dựng này có tính hệ thống và hữu ích khi số biến ít, nhưng bảng chân trị có `2^n` hàng với `n` biến nên nhanh chóng trở nên lớn khi số biến tăng.

Nếu công thức luôn đúng, không có hàng sai để tạo maxterm; CNF có thể biểu diễn bằng `⊤` (hội rỗng). Nếu công thức luôn sai, không có hàng đúng để tạo minterm; DNF có thể biểu diễn bằng `⊥` (tuyển rỗng). Đây là quy ước đại số logic cho phép xử lý cả hai trường hợp biên.

## 10. Phân biệt dạng chuẩn và dạng chuẩn tắc

Trong một số tài liệu, “CNF/DNF” được dùng cho dạng chuẩn tổng quát; “canonical CNF/DNF” chỉ dạng chuẩn tắc được xây dựng từ toàn bộ các hàng sai/đúng của bảng chân trị.

- Trong **CNF tổng quát**, một biến có thể không xuất hiện trong một clause; các clause có thể có số literal khác nhau.
- Trong **CNF chuẩn tắc**, mỗi maxterm chứa mỗi biến đúng một lần, ở dạng khẳng định hoặc phủ định.
- Trong **DNF tổng quát**, một term có thể chỉ chứa một phần biến.
- Trong **DNF chuẩn tắc**, mỗi minterm chứa mỗi biến đúng một lần, ở dạng khẳng định hoặc phủ định.

Ví dụ `(p ∨ q) ∧ ¬r` là CNF tổng quát, nhưng chưa phải CNF chuẩn tắc theo tập biến `{p, q, r}` vì clause `¬r` không chứa `p` và `q`. Dạng CNF chuẩn tắc tương ứng có thể thu được từ bảng chân trị bằng cách tạo maxterm cho mọi hàng sai.

Dạng chuẩn tắc là một lựa chọn biểu diễn có quy tắc, nhưng không nhất thiết ngắn nhất. Một CNF hoặc DNF tổng quát có thể gọn hơn rất nhiều mà vẫn tương đương logic.

## 11. Tính tương đương, rút gọn và kiểm chứng kết quả

Một phép chuyển đổi đúng phải bảo toàn giá trị chân lý đối với mọi phép gán. Có một số cách kiểm chứng:

1. **Đối chiếu luật đã dùng:** ghi rõ từng bước áp dụng luật kéo theo, De Morgan, phân phối hoặc rút gọn nào.
2. **Dùng bảng chân trị:** với số biến nhỏ, so sánh cột kết quả của công thức ban đầu và công thức sau chuyển đổi.
3. **Dùng biến đổi hai chiều:** chứng minh công thức ban đầu kéo theo công thức mới và ngược lại.
4. **Thử các phép gán biên:** kiểm tra tất cả biến đều sai, tất cả đều đúng và các tổ hợp đặc biệt. Đây là kiểm tra hữu ích nhưng chỉ trở thành chứng minh đầy đủ nếu đã xét mọi phép gán.

Khi rút gọn CNF/DNF, cần phân biệt các quy tắc:

- **Literal trùng trong một clause/term:** `p ∨ p ≡ p`, `p ∧ p ≡ p`.
- **Clause/term trùng:** `C ∧ C ≡ C`, `T ∨ T ≡ T`.
- **Clause chứa cả `p` và `¬p`:** clause đó luôn đúng; toàn bộ CNF có thể bỏ clause ấy vì `X ∧ ⊤ ≡ X`.
- **Term chứa cả `p` và `¬p`:** term đó luôn sai; toàn bộ DNF có thể bỏ term ấy vì `X ∨ ⊥ ≡ X`.
- **Hấp thụ:** có thể loại phần bao hàm dư thừa, chẳng hạn `(p) ∧ (p ∨ q) ≡ p` trong CNF hoặc `(p) ∨ (p ∧ q) ≡ p` trong DNF.

Một clause luôn đúng và một term luôn sai có tác dụng khác nhau trong hai cấu trúc; cần kiểm tra đúng phép hội hoặc phép tuyển bên ngoài trước khi loại bỏ.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Bài toán thỏa mãn mệnh đề (SAT)

Bài toán SAT hỏi liệu có tồn tại một phép gán giá trị cho các biến để công thức logic trở thành đúng hay không. Nhiều SAT solver nhận công thức ở CNF, thường được biểu diễn như một tập các clause. Bộ giải tìm phép gán làm cho tất cả clause đều đúng hoặc kết luận không tồn tại phép gán như vậy.

Ví dụ:

\[
(p \lor q) \land (\neg p \lor r) \land (\neg q \lor \neg r)
\]

là một công thức CNF có ba clause. Bộ giải cần tìm một phép gán thỏa mãn cả ba clause cùng lúc.

### 12.2. Ràng buộc và kiểm tra cấu hình

Một yêu cầu cấu hình có thể được diễn đạt bằng logic mệnh đề. Chẳng hạn:

- `A`: bật xác thực.
- `B`: cho phép truy cập từ xa.
- `C`: bắt buộc dùng kết nối an toàn.

Điều kiện “nếu cho phép truy cập từ xa thì phải bật xác thực và kết nối an toàn” được viết:

\[
B \to (A \land C).
\]

Đổi sang CNF:

\[
(\neg B \lor A) \land (\neg B \lor C).
\]

Hai clause thể hiện hai ràng buộc cần thỏa mãn: hoặc không bật truy cập từ xa, hoặc bật xác thực; đồng thời hoặc không bật truy cập từ xa, hoặc dùng kết nối an toàn.

### 12.3. Mạch số và biểu thức điều kiện

Các phép AND, OR và NOT tương ứng với các cổng logic cơ bản. Một công thức CNF có thể được triển khai theo cấu trúc các cổng OR ở từng clause rồi nối các đầu ra bằng AND; DNF có thể được triển khai bằng các cổng AND cho từng term rồi nối bằng OR. Biểu diễn nào phù hợp phụ thuộc vào số lượng cổng, độ sâu mạch, khả năng tối ưu và mục tiêu thiết kế.

Trong lập trình, một điều kiện nhiều nhánh có thể được viết lại theo CNF hoặc DNF để làm rõ các ràng buộc. Tuy nhiên, thứ tự đánh giá, short-circuit và tác dụng phụ của biểu thức trong ngôn ngữ lập trình là vấn đề vận hành riêng; phép biến đổi logic chỉ an toàn khi các biểu thức con có ngữ nghĩa thuần hoặc việc đánh giá lại không làm thay đổi hành vi.

### 12.4. Kích thước công thức và phép biến đổi Tseitin

Phân phối trực tiếp có thể làm công thức tăng rất nhanh. Ví dụ, phân phối một phép tuyển trên nhiều nhóm hội có thể tạo ra tích số lượng clause; tương tự, chuyển DNF có thể tạo ra số term rất lớn. Một công thức ban đầu ngắn vì vậy có thể có dạng CNF hoặc DNF tương đương dài theo cấp số mũ.

Trong SAT, một kỹ thuật thường dùng là **biến đổi Tseitin**: đưa các biểu thức con vào biến phụ và thêm các clause mô tả quan hệ giữa biến phụ với biểu thức tương ứng. Cách này tạo CNF có kích thước thường tăng tuyến tính theo kích thước biểu thức ban đầu, đồng thời bảo toàn tính thỏa mãn khi xét các biến phụ. Nó thường không phải là phép thay thế cho công thức tương đương logic trên riêng tập biến ban đầu; tính chất được giữ là tồn tại phép gán mở rộng cho biến phụ tương ứng với khả năng thỏa mãn của công thức gốc.

## 13. Lỗi thường gặp khi chuyển đổi

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Phân phối sai chiều | Công thức mới không tương đương | Ghi nhớ CNF dùng `∨` phân phối qua `∧`; DNF dùng `∧` phân phối qua `∨` |
| Áp dụng De Morgan nhưng quên đổi phép nối | Sai giá trị chân lý | Khi phủ định hội phải thành tuyển; phủ định tuyển phải thành hội |
| Chỉ khử phủ định ngoài cùng | Vẫn còn phủ định trước biểu thức phức tạp | Đưa toàn bộ công thức về NNF trước khi phân phối |
| Nhầm CNF với DNF | Kết quả có cấu trúc ngược yêu cầu | Kiểm tra phép nối ngoài cùng và cấu trúc bên trong |
| Bỏ clause/term mà không có luật | Làm thay đổi tập phép gán thỏa mãn | Chỉ rút gọn bằng luật tương đương đã biết |
| Nhầm tương đương với tương đương thỏa mãn | Có thể dùng sai công thức trong chứng minh | Xác định rõ biến phụ và tính chất được bảo toàn |
| Chỉ kiểm tra một vài phép gán | Có thể bỏ sót trường hợp sai | Dùng bảng chân trị đầy đủ hoặc lập luận tương đương tổng quát |

## 14. Ghi nhớ

- Literal là biến hoặc phủ định của biến; clause là tuyển các literal; term là hội các literal.
- CNF là hội của các clause; DNF là tuyển của các term.
- Muốn chuyển đổi tương đương, trước hết khử kéo theo/tương đương, đưa phủ định về sát biến, sau đó phân phối theo dạng đích.
- CNF dùng phép tuyển phân phối qua phép hội; DNF dùng phép hội phân phối qua phép tuyển.
- Có thể xây dựng DNF chuẩn tắc từ các hàng đúng và CNF chuẩn tắc từ các hàng sai của bảng chân trị.
- Mọi bước biến đổi tương đương phải giữ nguyên giá trị chân lý; rút gọn chỉ khi có luật làm căn cứ.
- CNF hữu ích trong SAT và biểu diễn ràng buộc, nhưng phân phối trực tiếp có thể làm công thức tăng kích thước rất lớn.
