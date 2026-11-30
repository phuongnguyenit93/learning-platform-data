# Kéo theo, tương đương, điều kiện cần và điều kiện đủ

“Nếu học viên hoàn thành tất cả bài bắt buộc thì học viên đủ điều kiện nhận chứng nhận.” Câu nói này có đủ để kết luận một người đã nhận chứng nhận **chắc chắn** hoàn thành mọi bài bắt buộc không? “Đã hoàn thành bài” là điều kiện **cần**, **đủ**, hay cả hai? Nếu chỉ kiểm tra điểm thi mà bỏ qua các điều kiện khác thì thuật toán còn đúng không?

Những câu hỏi như vậy xuất hiện trong đặc tả phần mềm, thiết kế điều kiện `if`, kiểm thử chương trình, truy vấn dữ liệu và chứng minh thuật toán. **Logic mệnh đề** cung cấp ký hiệu và quy tắc để tách những cách hiểu dễ lẫn trong ngôn ngữ tự nhiên.

Bài thuộc chương **Logic và suy luận** của **COMPUTER_SCIENCE_FUNDAMENTALS**, chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời liên hệ những khái niệm này với hoạt động của chương trình trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Xác định được **giả thiết** và **kết luận** trong mệnh đề kéo theo `P → Q`; lập và đọc bảng chân trị của phép kéo theo.
2. Phân biệt **mệnh đề đảo**, **mệnh đề phản**, **mệnh đề phản đảo** và nhận ra cặp tương đương logic.
3. Diễn đạt chính xác **điều kiện cần**, **điều kiện đủ**, **điều kiện cần và đủ** bằng các ký hiệu `→` và `↔`.
4. Chuyển các câu “nếu”, “chỉ khi”, “khi và chỉ khi” thành điều kiện logic để viết và kiểm thử chương trình.
5. Phát hiện suy luận sai như **khẳng định hệ quả** và **phủ định tiền đề**, sử dụng phản ví dụ để bác bỏ khẳng định không đúng.
6. Hiểu giới hạn của logic hai giá trị khi đưa vào hệ thống có dữ liệu thiếu, trạng thái thay đổi và xử lý đồng thời.

## 2. Bắt đầu từ mệnh đề và giá trị chân trị

Một **mệnh đề** (*proposition*) là một phát biểu có thể được đánh giá là **đúng** (ký hiệu `T`) hoặc **sai** (ký hiệu `F`) trong bối cảnh đã xác định.

Ví dụ:

- “Số 8 chia hết cho 4” là mệnh đề **đúng**.
- “Số 7 là số chẵn” là mệnh đề **sai**.
- “Đăng ký này hợp lệ” chỉ có thể xác định đúng/sai sau khi đã định nghĩa thế nào là “hợp lệ” và biết trạng thái đăng ký.
- “Hãy lưu dữ liệu!” là một **mệnh lệnh**, không phải mệnh đề logic hai giá trị.

Ta thường dùng các chữ cái `P`, `Q`, `R` để biểu diễn mệnh đề. Những phép toán cơ bản gồm:

| Ký hiệu | Tên | Đọc là | Ý nghĩa |
| --- | --- | --- | --- |
| `¬P` | Phủ định (*NOT*) | Không P | Đảo giá trị đúng/sai của P. |
| `P ∧ Q` | Hội (*AND*) | P và Q | Đúng khi **cả P lẫn Q** đúng. |
| `P ∨ Q` | Tuyển bao hàm (*OR*) | P hoặc Q | Đúng khi **ít nhất một** trong P và Q đúng. |
| `P → Q` | Kéo theo (*implication*) | Nếu P thì Q | Chỉ sai khi P đúng và Q sai. |
| `P ↔ Q` | Tương đương (*biconditional*) | P khi và chỉ khi Q | Đúng khi P và Q có cùng giá trị chân trị. |

Trong logic mệnh đề thông dụng, `∨` là **hoặc bao hàm**, tức trường hợp cả hai đúng vẫn cho kết quả đúng. “Hoặc cái này hoặc cái kia nhưng không đồng thời” là **hoặc loại trừ** (XOR), một phép khác.

Đối với công thức chứa nhiều phép, nên dùng dấu ngoặc để tránh nhầm thứ tự ưu tiên: `(P ∧ Q) → R` có ý nghĩa khác với `P ∧ (Q → R)`.

## 3. Kéo theo `P → Q`: nếu P thì Q

Một mệnh đề kéo theo gồm hai vế:

- `P`: **tiền đề/giả thiết** (*antecedent*).
- `Q`: **hệ quả/kết luận được cam kết khi P đúng** (*consequent*).

Phát biểu `P → Q` nói rằng **không tồn tại tình huống P đúng nhưng Q sai**, trong phạm vi đang xét. Nó không khẳng định P thực sự xảy ra và không khẳng định Q chỉ có thể xảy ra nhờ P.

### 3.1. Bảng chân trị

| P | Q | `P → Q` | Giải thích |
| --- | --- | --- | --- |
| Đúng | Đúng | **Đúng** | Tiền đề xảy ra, hệ quả cũng xảy ra. |
| Đúng | Sai | **Sai** | Tiền đề xảy ra nhưng điều đã cam kết bị vi phạm. |
| Sai | Đúng | **Đúng** | Tiền đề không xảy ra; không có vi phạm kéo theo. |
| Sai | Sai | **Đúng** | Tiền đề không xảy ra; không có vi phạm kéo theo. |

Có thể viết tương đương:

```text
P → Q  ≡  ¬P ∨ Q
¬(P → Q)  ≡  P ∧ ¬Q
```

Từ công thức thứ hai, một **phản ví dụ** làm sai `P → Q` phải thỏa đồng thời `P` và `¬Q`.

### 3.2. Vì sao P sai mà kéo theo vẫn đúng?

Giả sử quy định: “Nếu một số nguyên chia hết cho 4 thì số đó chẵn”.

Đặt `P(n)` là “`n` chia hết cho 4”, `Q(n)` là “`n` chẵn”.

- `n = 8`: P đúng và Q đúng → kéo theo đúng.
- `n = 6`: P sai, Q đúng → kéo theo vẫn đúng.
- `n = 7`: P sai, Q sai → kéo theo vẫn đúng.
- Không có số nguyên nào vừa chia hết cho 4 vừa lẻ, nên kéo theo đúng với **mọi** số nguyên.

Khi P sai, logic mệnh đề **không cung cấp thông tin rằng Q đúng hay sai**; cả hai trường hợp đều phù hợp với phát biểu “nếu P thì Q”. Đây gọi là tính đúng khi tiền đề sai (*vacuous truth*).

Trong giao tiếp đời thường, “nếu” có thể mang thêm ý nghĩa thời gian, nguyên nhân, lời hứa hoặc trách nhiệm. Ký hiệu `→` ở đây chỉ biểu diễn **điều kiện chân trị**, không tự nói rằng P gây ra Q hay sự kiện P xảy ra trước Q.

### 3.3. Một trường hợp thực tế

“Nếu giao dịch đã được xác nhận thành công, hệ thống phải có bản ghi hợp lệ của giao dịch đó.”

Đặt `S` = “giao dịch được xác nhận thành công”, `R` = “bản ghi hợp lệ đã tồn tại”.

Quy tắc bảo đảm là `S → R`. Một giao dịch thất bại không làm quy tắc sai; điều nguy hiểm là **hệ thống báo thành công nhưng không có bản ghi** (`S ∧ ¬R`).

Quy tắc này là một phần của đặc tả trạng thái. Để bảo đảm nó khi có lỗi mạng, dừng tiến trình hay giao dịch đồng thời, chương trình còn cần thiết kế lưu trữ và giao thức xác nhận phù hợp.

## 4. Đảo, phản, phản đảo: không được đổi chiều tùy ý

Từ mệnh đề gốc `P → Q`, ta có bốn phát biểu thường gặp:

| Tên | Ký hiệu | Cách đọc |
| --- | --- | --- |
| Mệnh đề gốc | `P → Q` | Nếu P thì Q. |
| **Đảo** (*converse*) | `Q → P` | Nếu Q thì P. |
| **Phản** (*inverse*) | `¬P → ¬Q` | Nếu không P thì không Q. |
| **Phản đảo** (*contrapositive*) | `¬Q → ¬P` | Nếu không Q thì không P. |

**Quy tắc quan trọng:**

```text
P → Q  ≡  ¬Q → ¬P        (gốc tương đương phản đảo)
Q → P  ≡  ¬P → ¬Q        (đảo tương đương phản)
```

Ký hiệu `≡` nghĩa là **hai công thức luôn có cùng giá trị chân trị** với mọi cách gán giá trị cho P và Q.

### 4.1. Một ví dụ bác bỏ mệnh đề đảo

Lấy miền là tập số nguyên, với:

- `P(n)`: “`n` chia hết cho 4”.
- `Q(n)`: “`n` là số chẵn”.

Khi đó:

| Phát biểu | Nội dung | Đúng với mọi số nguyên? |
| --- | --- | --- |
| `P → Q` | Chia hết cho 4 thì chẵn. | **Có**. |
| `Q → P` | Chẵn thì chia hết cho 4. | **Không**; `n = 2` là phản ví dụ. |
| `¬P → ¬Q` | Không chia hết cho 4 thì lẻ. | **Không**; `n = 2` là phản ví dụ. |
| `¬Q → ¬P` | Lẻ thì không chia hết cho 4. | **Có**. |

Từ `P → Q` **không thể** kết luận `Q → P`. Việc người học vừa đọc thấy Q đúng không chứng minh rằng P đã xảy ra: có thể Q đúng vì một lý do khác.

### 4.2. Bảng chân trị đối chiếu

| P | Q | `P → Q` | `Q → P` | `¬P → ¬Q` | `¬Q → ¬P` |
| --- | --- | --- | --- | --- | --- |
| Đ | Đ | Đ | Đ | Đ | Đ |
| Đ | S | S | Đ | Đ | S |
| S | Đ | Đ | S | S | Đ |
| S | S | Đ | Đ | Đ | Đ |

Hai cột của mệnh đề gốc và phản đảo luôn giống nhau; hai cột của mệnh đề đảo và phản cũng luôn giống nhau. Đây là một chứng minh trực tiếp bằng bảng chân trị cho tính tương đương.

## 5. Điều kiện **đủ**: điều gì bảo đảm điều gì?

**P là điều kiện đủ cho Q** nghĩa là: **mỗi khi P đúng, Q bắt buộc đúng**. Ký hiệu:

```text
P đủ cho Q  ⇔  P → Q
```

Ví dụ, với một số nguyên `n`:

- “`n` chia hết cho 4” là **điều kiện đủ** để “`n` chẵn”.
- “`n` chẵn” **không đủ** để kết luận “`n` chia hết cho 4”, vì `n = 2` là số chẵn nhưng không chia hết cho 4.

Điều kiện đủ không nhất thiết là điều kiện duy nhất dẫn tới kết quả. Có nhiều cách để Q đúng; P chỉ là một cách đủ để **bảo đảm** Q.

Trong hệ thống, câu “có đủ điều kiện để được duyệt” cần được làm rõ: **một điều kiện đủ** hay **toàn bộ tập điều kiện đủ**? Nếu quy tắc thực tế yêu cầu cả ba kiểm tra, việc thông qua một kiểm tra riêng lẻ không phải điều kiện đủ.

## 6. Điều kiện **cần**: điều gì không thể thiếu?

**Q là điều kiện cần cho P** nghĩa là: **P không thể đúng khi Q sai**. Ký hiệu cũng là:

```text
Q cần cho P  ⇔  P → Q
```

Ta có thể hiểu qua phản đảo: `¬Q → ¬P`. **Thiếu Q thì P không thể xảy ra**.

Với số nguyên:

- “`n` chẵn” là **điều kiện cần** để “`n` chia hết cho 4”.
- Chỉ biết `n` chẵn vẫn **không đủ** kết luận nó chia hết cho 4.

Trong cùng mệnh đề `P → Q`:

- P **đủ** cho Q.
- Q **cần** cho P.

Đây là hai cách diễn đạt **cùng một quan hệ**, nhìn từ hai phía khác nhau. Người học rất dễ đảo nhầm chiều vì chữ “cần” thường gợi cảm giác “quan trọng hơn”, trong khi logic chỉ xét quan hệ đúng/sai giữa hai điều kiện.

### 6.1. Bảng quy đổi nhanh

| Phát biểu bằng lời | Ký hiệu |
| --- | --- |
| P là điều kiện **đủ** cho Q. | `P → Q` |
| P là điều kiện **cần** cho Q. | `Q → P` |
| Q là điều kiện **cần** cho P. | `P → Q` |
| Q là điều kiện **đủ** cho P. | `Q → P` |
| P là điều kiện cần và đủ cho Q. | `P ↔ Q` |

Mẹo tự kiểm: khi viết “A là điều kiện **cần** của B”, hãy hỏi “Nếu **không có A** thì B có thể xảy ra không?”. Nếu câu trả lời là “không”, ta có `B → A`.

## 7. Điều kiện **cần và đủ**: tương đương `P ↔ Q`

`P ↔ Q` đọc là “P **khi và chỉ khi** Q” (*P if and only if Q*, thường viết tắt **iff**). Công thức này đúng khi P và Q có cùng giá trị chân trị:

| P | Q | `P ↔ Q` |
| --- | --- | --- |
| Đúng | Đúng | **Đúng** |
| Đúng | Sai | **Sai** |
| Sai | Đúng | **Sai** |
| Sai | Sai | **Đúng** |

Tương đương có thể tách thành **hai chiều kéo theo**:

```text
P ↔ Q  ≡  (P → Q) ∧ (Q → P)

P ↔ Q  ≡  (P ∧ Q) ∨ (¬P ∧ ¬Q)
```

Do đó, để chứng minh `P ↔ Q`, phải chứng minh **cả P → Q và Q → P**. Chỉ chứng minh một chiều mới có **điều kiện cần** hoặc **điều kiện đủ**, chưa thể kết luận là cần và đủ.

### 7.1. Ví dụ đúng cho cả hai chiều

Với mọi số nguyên `n`, đặt:

- `P(n)`: “`n` chẵn”.
- `Q(n)`: “tồn tại số nguyên `k` sao cho `n = 2k`”.

Đây chính là hai cách đặc tả tính chẵn. Ta có:

```text
n chẵn  ↔  tồn tại k nguyên để n = 2k
```

- Chiều `P → Q`: từ định nghĩa số chẵn, tồn tại `k` như trên.
- Chiều `Q → P`: nếu `n = 2k` với `k` nguyên, `n` chia hết cho 2 nên chẵn.

Một ví dụ khác có tính thuật toán: với mọi số nguyên `n`, `n` chẵn **khi và chỉ khi** `n mod 2 = 0`, khi phép chia lấy dư được hiểu theo quy tắc thông thường. Quan hệ này giúp ta triển khai phép kiểm tra tính chẵn bằng toán tử `%` trong nhiều ngôn ngữ.

### 7.2. “Chỉ khi” không phải “khi và chỉ khi”

“Một tài khoản **được cấp quyền chỉ khi đã xác thực**” chỉ nói:

```text
Được cấp quyền  →  Đã xác thực
```

Nó **không** nói rằng mọi tài khoản đã xác thực đều được cấp quyền. Có thể còn cần vai trò, chính sách và tình trạng tài nguyên. Muốn tuyên bố hai chiều tương đương, phải xác định đủ toàn bộ các điều kiện và chứng minh chiều ngược lại.

## 8. Dịch chính xác ngôn ngữ tự nhiên sang logic

Những cấu trúc tiếng Việt có thể tạo ra sự nhầm lẫn giữa các chiều:

| Câu | Công thức | Đọc kiểm tra |
| --- | --- | --- |
| “**Nếu** P **thì** Q.” | `P → Q` | P đủ để Q xảy ra. |
| “Q **nếu** P.” | `P → Q` | Tương tự “nếu P thì Q”. |
| “P **chỉ khi** Q.” | `P → Q` | Q là điều kiện cần của P. |
| “P **nếu** Q.” | `Q → P` | Q là điều kiện đủ cho P. |
| “P **khi và chỉ khi** Q.” | `P ↔ Q` | Cả hai chiều phải đúng. |
| “P là điều kiện **cần** của Q.” | `Q → P` | Q không thể đúng khi thiếu P. |
| “P là điều kiện **đủ** của Q.” | `P → Q` | P đúng thì Q phải đúng. |

**Ví dụ:** “Để được cấp chứng nhận, học viên **phải** đạt điểm ít nhất 70.” Đặt `C` = “được cấp chứng nhận”, `S` = “điểm ≥ 70”. Khi đó `C → S`; đạt 70 là **cần**, chưa chắc **đủ**. Nếu đề bài còn yêu cầu hoàn thành bài bắt buộc, chỉ đạt điểm chưa bảo đảm `C`.

### 8.1. Khi câu yêu cầu chưa đủ rõ

Một phát biểu như “Khi điểm đạt 70 thì cấp chứng nhận” có thể được hiểu là điểm 70 **đủ**, nhưng người ra yêu cầu có thể vẫn ngầm đòi hoàn thành bài bắt buộc. Không nên âm thầm nâng `S → C` thành `C ↔ S`. Hãy làm rõ:

- Điểm 70 là **một trong những điều kiện cần** hay là **điều kiện đủ để cấp**?
- Nếu học viên đạt 70 nhưng chưa hoàn thành bài bắt buộc, hệ thống phải trả gì?
- Nếu học viên hoàn thành bài nhưng được 69,99, kết quả là gì?
- Có điều kiện nào khác, chẳng hạn xác minh danh tính hoặc thanh toán, nằm ngoài câu ban đầu không?

Chuyển câu văn sang logic thường làm **lộ ra lỗ hổng đặc tả**, chứ không chỉ làm câu ngắn hơn.

## 9. Quy tắc suy luận đúng và hai ngụy biện phổ biến

Từ mệnh đề kéo theo, ta có hai dạng suy luận hợp lệ:

### 9.1. Khẳng định tiền đề (*modus ponens*)

```text
P → Q
P
------
Q
```

Ví dụ: “Nếu `n` chia hết cho 4 thì `n` chẵn”; “`n = 12` chia hết cho 4”; suy ra “12 chẵn”.

### 9.2. Phủ định hệ quả (*modus tollens*)

```text
P → Q
¬Q
------
¬P
```

Ví dụ: “Nếu số nguyên `n` chia hết cho 4 thì `n` chẵn”; “`n` lẻ”; suy ra “`n` không chia hết cho 4”. Đây là ứng dụng trực tiếp của mệnh đề phản đảo.

### 9.3. Ngụy biện khẳng định hệ quả (*affirming the consequent*)

```text
P → Q
Q
------
P    (KHÔNG hợp lệ)
```

Ví dụ: “Nếu có quyền quản trị thì được truy cập trang A”; “tài khoản truy cập được trang A”; suy ra “tài khoản là quản trị viên”. Điều này sai vì trang A có thể cho phép nhiều vai trò truy cập.

### 9.4. Ngụy biện phủ định tiền đề (*denying the antecedent*)

```text
P → Q
¬P
------
¬Q   (KHÔNG hợp lệ)
```

Ví dụ: “Nếu `n` chia hết cho 4 thì `n` chẵn”; “`n = 6` không chia hết cho 4”; không thể suy ra “6 lẻ”.

Hai suy luận không hợp lệ nói trên thường bắt nguồn từ việc lẫn **một chiều kéo theo** với **hai chiều tương đương**.

### 9.5. Kết hợp nhiều quy tắc

Nếu `P → Q` và `Q → R`, thì `P → R`. Đây là tính **bắc cầu của kéo theo**:

```text
P → Q
Q → R
------
P → R
```

Ví dụ: “được cấp chứng nhận → hoàn thành khóa học”, “hoàn thành khóa học → đã nộp đủ bài bắt buộc”. Suy ra “được cấp chứng nhận → đã nộp đủ bài bắt buộc”, **nếu cả hai quy tắc đều là các bảo đảm đã được xác nhận**. Một phát biểu thiếu chính xác ở bất kỳ mắt xích nào sẽ làm suy luận dựa trên nó không còn đáng tin.

## 10. Cách chứng minh kéo theo và tương đương

Với mệnh đề chứa biến, điều quan trọng là **xác định miền giá trị** và hướng chứng minh.

### 10.1. Chứng minh trực tiếp

Mệnh đề: “Với mọi số nguyên `n`, nếu `n` chia hết cho 4 thì `n` chẵn.”

Giả sử `n` chia hết cho 4. Khi đó tồn tại số nguyên `k` sao cho `n = 4k = 2(2k)`. Vì `2k` là số nguyên, `n` chia hết cho 2, tức `n` chẵn. Ta đã chứng minh `P(n) → Q(n)` với một `n` bất kỳ thuộc tập số nguyên.

### 10.2. Chứng minh bằng phản đảo

Thay vì chứng minh `P → Q`, chứng minh `¬Q → ¬P`. Với ví dụ trên:

Nếu `n` lẻ thì `n` không thể là bội của 4, vì mọi bội của 4 đều chia hết cho 2. Do đó `¬Q → ¬P`, tương đương với `P → Q`.

Phương pháp phản đảo đặc biệt hữu ích khi **phủ định hệ quả** dễ khai thác hơn **giả thiết ban đầu**.

### 10.3. Chứng minh tương đương theo hai chiều

Để chứng minh mệnh đề:

```text
Với n nguyên:
n chia hết cho 6  ↔  n chia hết cho 2 và n chia hết cho 3
```

Ta làm hai phần:

1. **Chiều thuận:** nếu `n = 6k` với `k` nguyên thì `n = 2(3k)` và `n = 3(2k)`; do đó chia hết cho cả 2 lẫn 3.
2. **Chiều đảo:** nếu `n` chia hết cho 3, viết `n = 3k`. Vì `n` chẵn và 3 lẻ nên `k` phải chẵn; tồn tại `t` nguyên sao cho `k = 2t`. Suy ra `n = 3(2t) = 6t`, nên `n` chia hết cho 6.

Cả hai chiều đã được chứng minh. Lưu ý ví dụ này dùng **đồng thời hai điều kiện** ở vế phải. Từ “chia hết cho 2” riêng lẻ không thể suy ra “chia hết cho 6”.

### 10.4. Bác bỏ bằng phản ví dụ

Để bác bỏ một phát biểu “với mọi `n`, `P(n) → Q(n)`”, chỉ cần tìm **một** `n` trong miền xác định sao cho `P(n)` đúng và `Q(n)` sai.

Ví dụ, câu “Mọi số chẵn đều chia hết cho 4” sai bởi `n = 2`. Không cần liệt kê hàng trăm số chẵn. Ngược lại, thử một số hữu hạn trường hợp đều đúng **không đủ** chứng minh một khẳng định với miền vô hạn.

## 11. Logic với biến và lượng từ: phạm vi quyết định ý nghĩa

Trong toán học và lập trình, các điều kiện thường phụ thuộc vào đầu vào. `P(x)` là một **vị từ** (*predicate*): khi cho `x` cụ thể trong miền xác định, ta nhận được một mệnh đề đúng hoặc sai.

- `∀x ∈ D: P(x)` — **mọi** phần tử `x` trong miền `D` đều thỏa P.
- `∃x ∈ D: P(x)` — **tồn tại ít nhất một** phần tử `x` trong `D` thỏa P.

Ví dụ:

```text
∀n ∈ Z: (n chia hết cho 4) → (n chẵn)
```

Phủ định của khẳng định trên là:

```text
∃n ∈ Z: (n chia hết cho 4) ∧ (n lẻ)
```

Việc xác định `D` rất quan trọng. “Nếu `x² ≥ 0`” đúng với số thực `x`, nhưng một biểu thức tương tự với kiểu số nguyên giới hạn có thể cần xét **tràn khi bình phương**. Còn nếu chuyển sang số phức, khái niệm thứ tự “≥” không có định nghĩa mặc định như trên tập số thực.

### 11.1. Tập rỗng và lượng từ

Nếu `D` rỗng, `∀x ∈ D: P(x)` đúng theo logic hình thức vì không có phản ví dụ, còn `∃x ∈ D: P(x)` sai vì không có phần tử nào.

Ví dụ nghiệp vụ “học viên đã hoàn thành **tất cả** bài bắt buộc” có thể đúng về mặt kiểm tra tập hợp khi danh sách bài bắt buộc rỗng. Nhưng chính sách cấp chứng nhận có thể yêu cầu **ít nhất một bài bắt buộc**. Khi đó phải thêm `|D| > 0` vào đặc tả thay vì dựa vào trực giác về chữ “tất cả”.

## 12. Tình huống xuyên suốt: xác định đủ điều kiện nhận chứng nhận

Giả sử một khóa học có ba yêu cầu đã được xác nhận:

1. Học viên đã hoàn thành **toàn bộ bài bắt buộc**.
2. Điểm bài kiểm tra cuối khóa **ít nhất 70** trên thang 0–100.
3. Học viên đã hoàn tất **xác minh danh tính**.

Chương trình cần trả lời một câu hỏi nhị phân: học viên **đủ điều kiện nhận chứng nhận** hay chưa. Ta đặt:

- `C`: đã hoàn thành toàn bộ bài bắt buộc.
- `S`: điểm cuối khóa ≥ 70.
- `V`: đã xác minh danh tính.
- `E`: đủ điều kiện.

Theo chính sách **cụ thể của ví dụ này**:

```text
E ↔ (C ∧ S ∧ V)
```

Đây là điều kiện **cần và đủ**: khi ba điều kiện đều đúng, học viên được đánh giá đủ điều kiện; nếu một trong ba điều kiện sai, học viên không đủ điều kiện.

### 12.1. Tách các chiều để tránh khẳng định quá mức

Từ công thức trên, ta suy ra:

- `E → C`: hoàn thành bài bắt buộc là **điều kiện cần** của E.
- `E → S`: điểm ≥ 70 là **điều kiện cần** của E.
- `E → V`: xác minh danh tính là **điều kiện cần** của E.
- `(C ∧ S ∧ V) → E`: **cả ba điều kiện cùng đúng** là điều kiện đủ của E.

Không được thay bằng `S → E`. Chỉ biết điểm cao không cho phép kết luận đã hoàn thành các bài hoặc được xác minh danh tính.

Một phản ví dụ rõ ràng: học viên đạt 95 điểm (`S` đúng), chưa hoàn thành bài bắt buộc (`C` sai) và đã xác minh danh tính (`V` đúng). Theo chính sách đã nêu, `E` vẫn sai.

### 12.2. Bảng quyết định

| C | S | V | `E = C ∧ S ∧ V` |
| --- | --- | --- | --- |
| Sai | Sai | Sai | **Sai** |
| Sai | Sai | Đúng | **Sai** |
| Sai | Đúng | Sai | **Sai** |
| Sai | Đúng | Đúng | **Sai** |
| Đúng | Sai | Sai | **Sai** |
| Đúng | Sai | Đúng | **Sai** |
| Đúng | Đúng | Sai | **Sai** |
| Đúng | Đúng | Đúng | **Đúng** |

Số tổ hợp của ba điều kiện Boolean là `2³ = 8`. Bảng giúp phát hiện một lỗi phổ biến: dùng `OR` thay `AND`, khiến một điều kiện riêng lẻ đủ để cấp chứng nhận.

### 12.3. Cài đặt Python theo đặc tả

Hàm sau chỉ tính **giá trị điều kiện đủ tiêu chuẩn**, không thực hiện thao tác cấp chứng nhận hoặc thay đổi cơ sở dữ liệu:

```python
def is_eligible(
    completed_required: bool,
    score: int,
    identity_verified: bool,
) -> bool:
    if not isinstance(completed_required, bool):
        raise TypeError("completed_required phải là bool")
    if not isinstance(identity_verified, bool):
        raise TypeError("identity_verified phải là bool")
    if isinstance(score, bool) or not isinstance(score, int):
        raise TypeError("score phải là số nguyên")
    if not 0 <= score <= 100:
        raise ValueError("score phải nằm trong [0, 100]")

    return (
        completed_required
        and score >= 70
        and identity_verified
    )


assert is_eligible(True, 70, True) is True
assert is_eligible(True, 69, True) is False
assert is_eligible(False, 95, True) is False
assert is_eligible(True, 100, False) is False
```

Trong một sản phẩm có điểm thập phân, cần xác định kiểu biểu diễn điểm, độ chính xác và quy tắc làm tròn trước khi viết hàm. Ví dụ này cố ý chọn điểm **số nguyên** để tiền điều kiện rõ ràng.

### 12.4. Dùng bảng chân trị để kiểm thử logic

Không cần thao tác cơ sở dữ liệu để kiểm tra công thức:

```python
from itertools import product

for completed, enough_score, verified in product(
    (False, True), repeat=3
):
    score = 70 if enough_score else 69
    expected = completed and enough_score and verified
    actual = is_eligible(completed, score, verified)
    assert actual is expected
```

Thử đủ 8 tổ hợp của ba điều kiện giúp kiểm tra cấu trúc Boolean. Tuy nhiên, đây **chưa phải kiểm thử đầy đủ**: còn cần kiểm tra ranh giới điểm số, kiểu dữ liệu sai, trường hợp dữ liệu thiếu và việc cập nhật trạng thái thật trong hệ thống.

### 12.5. Phân biệt điều kiện logic với hành động

`E` là mệnh đề “đủ điều kiện”, còn “**cấp chứng nhận**” là hành động gây thay đổi trạng thái. Câu “nếu E thì cấp chứng nhận” không tự tạo một chứng nhận trong cơ sở dữ liệu.

Một hệ thống thực tế có thể cần:

- Đọc dữ liệu thành tích **nhất quán** tại thời điểm đánh giá.
- Kiểm tra người học và khóa học đúng định danh.
- Ghi chứng nhận và bảo đảm không tạo bản ghi trùng nếu yêu cầu mạng được gửi lại.
- Phân biệt “**đủ điều kiện**” với “**đã cấp thành công**” khi xảy ra lỗi lưu trữ.

Như vậy, mệnh đề `E ↔ (C ∧ S ∧ V)` là một **hợp đồng nghiệp vụ** cho quyết định, còn việc bảo đảm ghi nhận đúng cần các quy tắc hệ thống và cơ chế thực thi bổ sung.

## 13. Dùng kéo theo và tương đương để viết đặc tả, kiểm thử

Trong đặc tả, một công thức có thể biểu diễn **bảo đảm một chiều**, **định nghĩa hai chiều** hoặc **bất biến hệ thống**. Cần phân biệt chúng.

| Yêu cầu bằng lời | Công thức | Ý nghĩa khi kiểm thử |
| --- | --- | --- |
| “Nếu xử lý thành công thì dữ liệu đã được lưu.” | `S → L` | Tìm phản ví dụ `S ∧ ¬L`. |
| “Chỉ tài khoản đã xác thực mới được xem tài nguyên.” | `View → Auth` | Không thể có `View = T` và `Auth = F`. |
| “Yêu cầu hợp lệ khi và chỉ khi có đủ hai trường X và Y.” | `Valid ↔ (X ∧ Y)` | Kiểm tra cả khi đủ và khi thiếu từng trường. |
| “Một mã duy nhất chỉ được cấp một lần.” | `Confirmed → Unique` | Mọi bản ghi đã xác nhận phải tuân thủ tính duy nhất. |
| “Bộ đếm bằng tổng số sự kiện hợp lệ đã ghi.” | `Count = NumberOfValidEvents` | So sánh trạng thái được công bố với dữ liệu nguồn. |

**Không nên tự viết `↔` khi mới có chứng cứ cho `→`.** Ví dụ `Success → Saved` không có nghĩa `Saved → Success`: bản ghi có thể tồn tại trước hoặc thuộc một thao tác chưa hoàn thành.

### 13.1. Tiền điều kiện và hậu điều kiện

Một hàm có thể được mô tả theo kiểu Hoare:

```text
{ P }  chương_trình  { Q }
```

Ý tưởng: nếu **tiền điều kiện P** đúng trước khi chạy và chương trình kết thúc bình thường theo ngữ nghĩa đã quy định, thì **hậu điều kiện Q** phải đúng. Đây là một khẳng định có điều kiện về tính đúng của chương trình, không đồng nghĩa với phép kéo theo giản đơn giữa hai biến trạng thái tại cùng một thời điểm.

Ví dụ với hàm cộng hai số nguyên không âm trong phạm vi không tràn:

```text
P: a >= 0, b >= 0 và a + b nằm trong miền biểu diễn
Q: result = a + b và result >= a
```

Nếu bỏ điều kiện không tràn khi chương trình dùng kiểu số nguyên cố định, `Q` có thể sai với phép tính vượt miền. Logic giúp chỉ ra **giả định nào cần thiết** để chứng minh thuật toán đúng.

### 13.2. Kết hợp quy tắc có điều kiện

Giả sử:

```text
(Valid ∧ Authenticated) → Accepted
Accepted → Logged
```

Ta suy ra `(Valid ∧ Authenticated) → Logged` bằng tính bắc cầu. Nhưng không được suy ra `Logged → Accepted`: hệ thống có thể ghi nhật ký cả những yêu cầu thất bại. Phân biệt hướng kéo theo giúp tránh nhầm khi xây dựng giám sát và báo cáo.

## 14. Giới hạn khi đưa logic hai giá trị vào hệ thống thực

Logic mệnh đề ở các phần trên giả định mỗi mệnh đề đều có giá trị **đúng hoặc sai**. Dữ liệu thực tế đôi khi chứa trạng thái chưa biết, đang xử lý hoặc chưa được đồng bộ.

### 14.1. Giá trị thiếu trong cơ sở dữ liệu

Trong SQL, `NULL` thường biểu thị giá trị chưa biết hoặc không có, và các biểu thức so sánh với `NULL` dùng logic **ba giá trị** (`TRUE`, `FALSE`, `UNKNOWN`). Ví dụ:

```sql
SELECT id
FROM learners
WHERE final_score >= 70;
```

Nếu `final_score` là `NULL`, điều kiện `final_score >= 70` cho `UNKNOWN` thay vì `TRUE` hoặc `FALSE`; bộ lọc `WHERE` chỉ giữ những hàng có kết quả `TRUE`. Không nên tự coi `UNKNOWN` hoàn toàn giống `FALSE` trong mọi biểu thức, vì quy tắc kết hợp `NOT`, `AND` và `OR` có thể tạo kết quả khác.

Để đặc tả “đủ điều kiện”, hãy xác định điểm thiếu nghĩa là **chưa đủ dữ liệu**, **không đạt**, hay **lỗi dữ liệu**. Quyết định này thuộc về bài toán, không nên để mặc một phép so sánh SQL ngầm quyết định chính sách.

### 14.2. Thời điểm và trạng thái đồng thời

Giả sử tại thời điểm `t₁`, học viên đủ ba điều kiện nên `E(t₁)` đúng. Sau đó ở `t₂`, kết quả xác minh bị thu hồi. `E(t₂)` có thể sai. Bởi vậy, các mệnh đề về trạng thái cần **gắn với thời điểm đánh giá**.

Một hệ thống có nhiều tiến trình có thể đọc từng trường ở những thời điểm khác nhau; các giá trị ghép lại chưa chắc phản ánh một trạng thái nhất quán. Để yêu cầu “đã cấp chứng nhận thì tại thời điểm cấp đủ điều kiện” được bảo đảm, cần thiết kế giao dịch, đồng bộ và lưu dấu thời điểm/quyết định phù hợp.

### 14.3. Điều kiện trong mã lệnh không đồng nghĩa hoàn toàn với ký hiệu `→`

Trong Python, câu lệnh:

```python
if authenticated:
    allow_access()
```

diễn tả **luồng thực thi**: nếu điều kiện đánh giá là đúng, chương trình gọi một hàm. Nó không tự chứng minh rằng mọi lời gọi `allow_access()` chỉ xảy ra khi đã xác thực; có thể còn những đoạn mã khác gọi hàm này. Để chứng minh bảo đảm “được phép truy cập → đã xác thực”, cần xét **tất cả** đường thực thi có thể cấp quyền.

Ngoài ra, các toán tử Boolean trong ngôn ngữ lập trình có quy tắc về thứ tự đánh giá và **short-circuit**. Trong Python, `and` và `or` có thể trả về toán hạng (không nhất thiết là `bool`) nếu dùng trên các giá trị khác Boolean. Khi chuyển công thức logic sang chương trình, cần bảo đảm đầu vào là kiểu giá trị mong muốn và không vô tình đưa tác động phụ vào phép kiểm tra.

## 15. Lỗi thường gặp và cách sửa

| Sai lầm | Ví dụ sai | Cách sửa |
| --- | --- | --- |
| Xem điều kiện cần như điều kiện đủ. | “Đã xác thực nên chắc chắn được cấp quyền.” | Đã xác thực có thể **cần**, nhưng còn cần chính sách quyền. |
| Đảo chiều kéo theo. | Từ “chia hết cho 4 → chẵn” suy ra “chẵn → chia hết cho 4”. | Dùng phản ví dụ `n = 2`; chỉ mệnh đề **phản đảo** luôn tương đương mệnh đề gốc. |
| Xem “chỉ khi” như “khi và chỉ khi”. | “Được duyệt chỉ khi xác minh” thành “được duyệt ↔ xác minh”. | `Duyệt → XácMinh` mới là điều được phát biểu. |
| Hiểu P sai khiến `P → Q` sai. | “Không chia hết cho 4” nên luật về bội của 4 sai. | Kéo theo chỉ sai ở trường hợp `P` đúng, `Q` sai. |
| Coi `P → Q` là khẳng định P gây ra Q. | “Nếu trời mưa thì đường ướt” bị hiểu là đường ướt chỉ có một nguyên nhân. | Phép kéo theo logic không tự mô tả quan hệ nhân quả hoặc duy nhất. |
| Chứng minh một chiều rồi kết luận tương đương. | Chứng minh `P → Q`, tuyên bố `P ↔ Q`. | Phải chứng minh thêm `Q → P`. |
| Bỏ qua miền xác định. | Dùng một ví dụ nguyên để kết luận công thức cho mọi số thực. | Xác định miền `D` trước khi dùng `∀` hoặc `∃`. |
| Đồng nhất thiếu dữ liệu với sai. | Điểm `NULL` được hiểu là điểm 0 mà không có quy tắc. | Đặc tả rõ ý nghĩa của dữ liệu không xác định. |
| Chỉ kiểm tra nhánh thành công. | Test đủ cả ba điều kiện, không test thiếu từng điều kiện. | Dùng bảng chân trị và các ca phản ví dụ. |

## 16. Bài tập vận dụng có hướng dẫn đáp án

### Bài 1 — Xác định cần và đủ

Cho `P`: “số nguyên `n` chia hết cho 10”, `Q`: “`n` chia hết cho 5”.

Hãy xác định P có đủ cho Q không; Q có đủ cho P không; viết mệnh đề phản đảo của `P → Q`.

**Đáp án:** P đủ cho Q vì mọi bội của 10 là bội của 5. Q cần cho P. Q không đủ cho P vì `n = 5` chia hết cho 5 nhưng không chia hết cho 10. Phản đảo: “Nếu `n` không chia hết cho 5 thì `n` không chia hết cho 10”, tương đương mệnh đề gốc.

### Bài 2 — Dịch “nếu” và “chỉ khi”

Đặt `A`: “người dùng có quyền chỉnh sửa”, `V`: “người dùng đã xác thực”.

a. “Người dùng có quyền chỉnh sửa **chỉ khi** đã xác thực.”

b. “Nếu người dùng đã xác thực thì có quyền chỉnh sửa.”

c. “Người dùng có quyền chỉnh sửa **khi và chỉ khi** đã xác thực.”

**Đáp án:** (a) `A → V`; (b) `V → A`; (c) `A ↔ V`. Câu (b) có thể là một **chính sách không an toàn** nếu việc xác thực không đủ để được chỉnh sửa, nhưng phép dịch logic vẫn phải bám đúng nội dung câu. Đánh giá hợp lý hay không là bước kiểm tra yêu cầu tiếp theo.

### Bài 3 — Tìm suy luận không hợp lệ

Cho hai dữ kiện: “Nếu khóa học đã hoàn tất thì tất cả bài bắt buộc đã được nộp”, “tất cả bài bắt buộc đã được nộp”. Có suy ra “khóa học đã hoàn tất” không?

**Đáp án:** Không. Đây là lỗi **khẳng định hệ quả**. Học viên có thể đã nộp hết bài nhưng chưa đạt điểm thi cuối khóa; điều kiện nộp bài chỉ là điều kiện **cần** theo dữ kiện đã cho.

### Bài 4 — Điều kiện tương đương

Cho `P(n)`: “`n` là số nguyên chia hết cho 6”, `Q(n)`: “`n` chia hết cho 2 và chia hết cho 3”. Hãy chứng minh `P ↔ Q`.

**Gợi ý và kết quả:** Chứng minh `P → Q` bằng `n = 6k`. Chứng minh `Q → P` bằng `n = 3k` và tính chẵn của `n` buộc `k` chẵn, từ đó `n = 6t`. Kết quả đúng với mọi số nguyên.

### Bài 5 — Kiểm thử logic nghiệp vụ

Một yêu cầu mở tài nguyên được chấp nhận khi và chỉ khi **mã yêu cầu hợp lệ (V)**, **người dùng đã xác thực (A)** và **có quyền truy cập (P)**.

1. Viết công thức cho `Accepted`.
2. Xác định `A` là điều kiện cần, đủ hay cả hai cho `Accepted`.
3. Viết ba trường hợp kiểm thử từ chối, mỗi trường hợp chỉ thiếu một điều kiện.
4. Nếu bỏ kiểm tra `P` trong mã nguồn, phản ví dụ nào cho thấy chương trình vi phạm đặc tả?

**Đáp án tham khảo:**

```text
Accepted ↔ (V ∧ A ∧ P)

V=T, A=F, P=T -> Accepted=F
V=F, A=T, P=T -> Accepted=F
V=T, A=T, P=F -> Accepted=F
V=T, A=T, P=T -> Accepted=T
```

`A` là điều kiện **cần**, chưa **đủ**. Một triển khai bỏ `P` sẽ chấp nhận trường hợp `V=T, A=T, P=F`, trong khi đặc tả yêu cầu từ chối.

### Bài 6 — Phản ví dụ với mệnh đề tổng quát

Xét phát biểu “Với mọi số nguyên `n`, nếu `n²` chẵn thì `n` chia hết cho 4”. Hãy xác định đúng/sai.

**Đáp án:** Sai. `n = 2` cho `n² = 4` là số chẵn, nhưng 2 không chia hết cho 4. Phản ví dụ thỏa tiền đề và phủ định hệ quả. Một phát biểu đúng khác là “Nếu `n²` chẵn thì `n` chẵn”, nhưng **không** thể tự nâng “chẵn” thành “chia hết cho 4”.

## 17. Quy trình kiểm tra một phát biểu điều kiện

Khi gặp một câu yêu cầu, một định lý hoặc một điều kiện trong mã, có thể làm theo trình tự:

1. **Định nghĩa P và Q.** Mỗi vế phải là một mệnh đề có thể xác định đúng/sai trong ngữ cảnh rõ ràng.
2. **Xác định phạm vi.** Đang nói về một đối tượng cụ thể hay mọi phần tử trong một miền? Có thời điểm và trạng thái nào được giả định?
3. **Xác định hướng.** “Nếu P thì Q” là `P → Q`; “P chỉ khi Q” cũng là `P → Q`; “P nếu Q” là `Q → P`.
4. **Phân loại quan hệ.** Trong `P → Q`, P đủ cho Q và Q cần cho P. Muốn cần **và** đủ, phải có chiều đảo.
5. **Tìm phản ví dụ.** Đối với `P → Q`, kiểm tra trường hợp `P ∧ ¬Q`; đối với `P ↔ Q`, kiểm tra cả `P ∧ ¬Q` và `¬P ∧ Q`.
6. **Liên hệ kiểm thử.** Với một công thức Boolean, lập bảng chân trị hoặc thiết kế ít nhất một ca thử cho từng nhánh quan trọng.
7. **Kiểm tra khả năng hiện thực hóa.** Xác định dữ liệu thiếu, tác động phụ, tràn số, thời điểm và trạng thái đồng thời có ảnh hưởng đến bảo đảm không.

### Bảng ghi nhớ

| Nội dung | Công thức / quy tắc |
| --- | --- |
| Nếu P thì Q | `P → Q` |
| P đủ cho Q | `P → Q` |
| Q cần cho P | `P → Q` |
| P chỉ khi Q | `P → Q` |
| P nếu Q | `Q → P` |
| P cần và đủ cho Q | `P ↔ Q` |
| Hai chiều của tương đương | `(P → Q) ∧ (Q → P)` |
| Phản đảo tương đương | `P → Q ≡ ¬Q → ¬P` |
| Kéo theo sai khi | `P ∧ ¬Q` |
| Tương đương sai khi | `(P ∧ ¬Q) ∨ (¬P ∧ Q)` |
| Suy luận hợp lệ | `P → Q` và `P` suy ra `Q`; `P → Q` và `¬Q` suy ra `¬P` |
| Suy luận không hợp lệ | `P → Q` và `Q` suy ra `P`; `P → Q` và `¬P` suy ra `¬Q` |

## 18. Tổng kết

Một mệnh đề kéo theo `P → Q` khẳng định rằng **không có trường hợp P đúng nhưng Q sai**. Từ đó, P là **điều kiện đủ** cho Q và Q là **điều kiện cần** cho P. Mệnh đề phản đảo `¬Q → ¬P` luôn tương đương với mệnh đề gốc, trong khi đảo `Q → P` không được tự động suy ra. **Điều kiện cần và đủ** được viết bằng `P ↔ Q` và đòi hỏi **cả hai chiều kéo theo**.

Trong khoa học máy tính, các quan hệ này giúp chuyển câu văn thành đặc tả có thể kiểm thử, lựa chọn điều kiện nhánh, viết tiền điều kiện và hậu điều kiện, phát hiện lỗi suy luận và chứng minh thuật toán. Khi áp dụng vào chương trình thật, cần nói rõ **miền dữ liệu, quy tắc cho giá trị thiếu, thời điểm quan sát và các bảo đảm về lưu trữ/đồng thời**. Logic cung cấp một ngôn ngữ chính xác để phát biểu điều phải đúng; việc tổ chức chương trình và hạ tầng phải bảo đảm điều đó đúng trong thực tế.
