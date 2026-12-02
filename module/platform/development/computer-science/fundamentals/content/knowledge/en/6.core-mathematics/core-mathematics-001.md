# Tập hợp, phần tử, tập con và các phép toán trên tập

Một nền tảng học tập quản lý danh sách bài bắt buộc, bài đã hoàn thành và bài còn thiếu. Muốn trả lời “Học viên đã học đủ bài để thi chưa?”, ta có thể duyệt từng bài, nhưng một cách diễn đạt súc tích và chính xác hơn là: **tập các bài bắt buộc có phải tập con của tập các bài đã hoàn thành không?** Cùng ý tưởng đó xuất hiện khi tìm người dùng có quyền truy cập, phát hiện mã sự kiện trùng, kết hợp kết quả tìm kiếm hoặc so sánh hai bộ dữ liệu.

**Tập hợp** (*set*) là một trong những khái niệm toán học nền tảng của khoa học máy tính. Nắm chắc phần tử, quan hệ tập con và các phép toán trên tập giúp chuyển yêu cầu bằng ngôn ngữ tự nhiên thành điều kiện logic rõ ràng, chọn cấu trúc dữ liệu phù hợp, phân tích thuật toán và hiểu truy vấn cơ sở dữ liệu.

Bài thuộc chương **Toán học cốt lõi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, chương trình xây dựng nền tảng qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời kết nối các khái niệm với chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả tập hợp, phần tử, tập rỗng, tập hữu hạn/vô hạn và hai cách viết tập hợp.
2. Phân biệt rõ **thuộc tập** (`∈`), **không thuộc tập** (`∉`), **tập con** (`⊆`) và **tập con thực sự** (`⊊`).
3. Tính **hợp, giao, hiệu, phần bù, hiệu đối xứng** và đọc các biểu thức tổ hợp phép toán trên tập.
4. Sử dụng các đẳng thức tập hợp, đặc biệt **luật De Morgan**, để biến đổi và kiểm tra biểu thức.
5. Tính số phần tử của hợp các tập bằng nguyên lý cộng trừ (*inclusion–exclusion*); nhận biết tập lũy thừa và tích Descartes.
6. Diễn đạt các bài toán kiểm tra điều kiện, lọc dữ liệu và cấp quyền bằng tập hợp; triển khai minh họa bằng `set` trong Python và hiểu giới hạn của cấu trúc dữ liệu thực tế.

## 2. Tập hợp là gì?

Một **tập hợp** là một bộ sưu tập các đối tượng được xác định rõ ràng. Những đối tượng thuộc tập gọi là **phần tử** (*element/member*). Ở mức nhập môn, ta chỉ xét những tập hợp và miền đối tượng được mô tả đủ rõ để quyết định một đối tượng có thuộc tập hay không.

Ví dụ:

- `A = {1, 2, 3, 4}`: tập các số nguyên từ 1 đến 4.
- `B = {2, 4, 6, 8, ...}`: tập số nguyên dương chẵn.
- `C = {"cs-01", "db-01", "net-01"}`: tập mã bài học.
- `D = {x ∈ ℤ | x² = 4} = {-2, 2}`: tập số nguyên thỏa một tính chất.

Ký hiệu `ℤ` chỉ tập số nguyên; `ℕ` thường chỉ tập số tự nhiên, nhưng một số tài liệu tính cả 0 và một số không. Khi một bài toán phụ thuộc vào 0, phải **định nghĩa rõ** miền `ℕ` được dùng.

### 2.1. Hai cách mô tả tập hợp

**Liệt kê phần tử** (*roster form*):

```text
A = {1, 2, 3, 4}
L = {"cs-01", "db-01", "net-01"}
```

**Nêu điều kiện đặc trưng** (*set-builder notation*):

```text
A = {x ∈ ℤ | 1 ≤ x ≤ 4}
B = {x ∈ ℤ | x > 0 và x chia hết cho 2}
```

Dấu `|` trong ký hiệu tập hợp đọc là “sao cho”. Cách nêu điều kiện giúp mô tả những tập rất lớn hoặc vô hạn mà không thể liệt kê hết.

### 2.2. Ba tính chất quan trọng

1. **Không xét thứ tự.** `{1, 2, 3} = {3, 1, 2}`. Đổi thứ tự liệt kê không đổi tập.
2. **Không có phần tử lặp.** `{1, 1, 2, 2, 3} = {1, 2, 3}`. Một phần tử hoặc thuộc tập, hoặc không thuộc tập.
3. **Bằng nhau khi có cùng phần tử.** Hai tập `A` và `B` bằng nhau nếu mọi phần tử của A đều thuộc B và mọi phần tử của B đều thuộc A.

Với dữ liệu cần lưu **thứ tự** hoặc **số lần xuất hiện**, một tập hợp đơn thuần không đủ thông tin. Danh sách và đa tập (*multiset*) có ngữ nghĩa khác. Chẳng hạn, `[A, A, B]` chứa ba lần ghi nhận trong danh sách, còn tập `{A, B}` chỉ chứa hai giá trị phân biệt.

### 2.3. Tập hữu hạn, tập vô hạn và lực lượng

Nếu có thể đếm được một số lượng hữu hạn phần tử, tập đó là **tập hữu hạn**. Ví dụ `A = {4, 5, 6}` có ba phần tử, ký hiệu `|A| = 3`. Ký hiệu `|A|` gọi là **lực lượng** (*cardinality*) của A.

Tập số nguyên `ℤ` là một ví dụ về tập vô hạn. Đối với một hệ thống có số lượng học viên, bài học hoặc giao dịch hữu hạn, phép đếm `|A|` có nghĩa là số **phần tử phân biệt**, không phải số bản ghi có thể bị lặp.

## 3. Phần tử và quan hệ thuộc tập: `∈`, `∉`

Ký hiệu `x ∈ A` có nghĩa “x là một phần tử của tập A”; `x ∉ A` nghĩa “x không là phần tử của A”.

Với `A = {2, 4, 6}`:

```text
2 ∈ A        đúng
3 ∈ A        sai
3 ∉ A        đúng
{2} ∈ A      sai
```

Ở dòng cuối, `2` và `{2}` là hai đối tượng khác nhau: `2` là **một số**, còn `{2}` là **một tập chứa số 2**. Khi A chỉ chứa các số 2, 4 và 6, tập `{2}` không phải một phần tử của A.

### 3.1. Không nhầm “một phần tử” với “một tập con”

Xét `A = {2, 4, 6}`:

- `2 ∈ A`: đúng vì số 2 là một phần tử của A.
- `{2} ⊆ A`: đúng vì mọi phần tử của `{2}` đều nằm trong A.
- `{2} ∈ A`: sai vì tập `{2}` không nằm trong danh sách phần tử của A.

Có những tập **chứa các tập làm phần tử**. Ví dụ:

```text
X = {1, 2}
Y = {{1, 2}, {3}}

X ∈ Y   đúng: X là một trong hai phần tử của Y.
X ⊆ Y   sai: các số 1, 2 không phải phần tử của Y.
```

Quan hệ `∈` hỏi “đối tượng này có nằm **trong** tập không?”. Quan hệ `⊆` hỏi “**mọi phần tử** của tập thứ nhất có nằm trong tập thứ hai không?”. Chúng không thể thay thế lẫn nhau.

## 4. Tập rỗng, tập vũ trụ và tập đơn

**Tập rỗng** (*empty set*) không chứa phần tử nào, ký hiệu `∅` hoặc `{}`:

```text
∅ = {}
|∅| = 0
```

Tập `{∅}` **không** rỗng: nó có đúng **một phần tử**, và phần tử đó là tập rỗng.

```text
|∅| = 0
|{∅}| = 1
∅ ∈ {∅}     đúng
∅ = {∅}     sai
```

Tập chứa đúng một phần tử được gọi là **tập đơn** (*singleton*), ví dụ `{42}`.

Khi bàn về **phần bù**, ta cần xác định **tập vũ trụ** `U` (*universe of discourse*), là miền đối tượng đang được xét. Nếu U là tập các bài học trong một khóa học thì “bài chưa hoàn thành” chỉ nên được hiểu trong U, không phải toàn bộ bài học trên thế giới.

Ví dụ:

```text
U = {"cs-01", "cs-02", "db-01", "net-01"}
D = {"cs-01", "db-01"}

Những bài thuộc U nhưng không thuộc D:
{"cs-02", "net-01"}
```

Thiếu định nghĩa U có thể khiến phép “lấy tất cả phần tử không thuộc D” trở nên mơ hồ hoặc vô hạn.

## 5. Tập con và tập con thực sự

**A là tập con của B** nếu **mọi phần tử** của A đều nằm trong B. Ký hiệu:

```text
A ⊆ B  ⇔  với mọi x: (x ∈ A → x ∈ B)
```

Ví dụ:

```text
A = {1, 3}
B = {1, 2, 3}
C = {1, 4}

A ⊆ B   đúng
B ⊆ A   sai
C ⊆ B   sai, vì 4 ∈ C nhưng 4 ∉ B
```

Quan hệ tập con **cho phép bằng nhau**: `A ⊆ A` luôn đúng. Muốn nói A nhỏ hơn B về quan hệ bao hàm, dùng **tập con thực sự**:

```text
A ⊊ B  ⇔  (A ⊆ B) và (A ≠ B)
```

Một số tài liệu dùng ký hiệu `⊂` cho tập con thực sự, trong khi tài liệu khác dùng nó cho tập con nói chung. Để tránh mơ hồ, bài này dùng **`⊆` cho tập con có thể bằng**, **`⊊` cho tập con thực sự**.

### 5.1. Tập rỗng là tập con của mọi tập

Với mọi tập B, `∅ ⊆ B` là **đúng**, kể cả khi B cũng rỗng. Theo định nghĩa, cần xét “mọi phần tử x của `∅` đều thuộc B”; không có phần tử nào trong `∅` làm phản ví dụ. Đây là tính đúng **một cách rỗng** (*vacuous truth*).

Nhưng `∅ ∈ B` **không** luôn đúng. Điều đó chỉ đúng nếu B thực sự chứa tập rỗng như một phần tử.

### 5.2. Hai tập bằng nhau khi bao hàm hai chiều

```text
A = B  ⇔  (A ⊆ B) và (B ⊆ A)
```

Đây là phương pháp chứng minh tính bằng nhau của tập hợp: thay vì phụ thuộc vào thứ tự liệt kê, ta chứng minh cả hai chiều bao hàm.

### 5.3. Tính bắc cầu

Nếu `A ⊆ B` và `B ⊆ C`, thì `A ⊆ C`. Ví dụ:

```text
A = tập bài "đã hoàn thành xuất sắc"
B = tập bài "đã hoàn thành"
C = tập bài "đã từng học"

A ⊆ B và B ⊆ C  ⇒  A ⊆ C
```

Quan hệ này hữu ích cho suy luận về nhóm dữ liệu hoặc quyền truy cập, nhưng chỉ đúng nếu các định nghĩa tập và quy tắc bao hàm được bảo đảm trong hệ thống.

## 6. Năm phép toán cơ bản trên tập hợp

Xét các tập trong cùng một vũ trụ `U`:

```text
U = {1, 2, 3, 4, 5, 6, 7}
A = {1, 2, 3, 5}
B = {3, 4, 5, 6}
```

### 6.1. Hợp — union: `A ∪ B`

Tập hợp chứa các phần tử thuộc **A hoặc B hoặc cả hai**:

```text
A ∪ B = {x | x ∈ A hoặc x ∈ B}
A ∪ B = {1, 2, 3, 4, 5, 6}
```

**Hợp không cộng dồn bản sao** của phần tử chung: 3 và 5 chỉ xuất hiện một lần. Trong ứng dụng, phép hợp có thể ghép hai danh sách ID và loại giá trị trùng theo quy tắc bằng nhau của ID.

### 6.2. Giao — intersection: `A ∩ B`

Tập hợp chứa những phần tử thuộc **cả A và B**:

```text
A ∩ B = {x | x ∈ A và x ∈ B}
A ∩ B = {3, 5}
```

Ví dụ, giao của “học viên đã đăng ký” và “học viên đã thanh toán” cho biết những người thỏa **đồng thời** hai điều kiện.

### 6.3. Hiệu — difference: `A \ B`

Tập chứa những phần tử thuộc A nhưng **không thuộc B**:

```text
A \ B = {x | x ∈ A và x ∉ B}
A \ B = {1, 2}
B \ A = {4, 6}
```

Hiệu **không có tính giao hoán**: thông thường `A \ B ≠ B \ A`. Nếu A là tập bài bắt buộc và B là tập bài đã hoàn thành, `A \ B` chính là tập **bài bắt buộc còn thiếu**.

### 6.4. Phần bù — complement: `Aᶜ`

Khi đã xác định tập vũ trụ U:

```text
Aᶜ = U \ A = {x ∈ U | x ∉ A}
Aᶜ = {4, 6, 7}
```

Phần bù **phụ thuộc vào U**. Ví dụ, nếu U chỉ gồm các bài trong một khóa học, phần bù của “bài đã hoàn thành” là “bài chưa hoàn thành trong khóa học đó”; nếu U là mọi bài trong toàn nền tảng, kết quả khác.

### 6.5. Hiệu đối xứng — symmetric difference: `A △ B`

Tập các phần tử nằm trong **đúng một** trong hai tập:

```text
A △ B = (A \ B) ∪ (B \ A)
      = (A ∪ B) \ (A ∩ B)
      = {1, 2, 4, 6}
```

Phép này hữu ích khi tìm những ID khác nhau giữa hai bản chụp dữ liệu: phần tử chỉ có ở phiên bản trước hoặc chỉ có ở phiên bản sau. Nếu muốn biết **phần nào vừa thêm** và **phần nào vừa xóa** riêng biệt, phải giữ cả hai hiệu có hướng.

### 6.6. Bảng đối chiếu

| Phép | Ký hiệu | Điều kiện để x thuộc kết quả | Kết quả với A, B phía trên |
| --- | --- | --- | --- |
| Hợp | `A ∪ B` | `x ∈ A ∨ x ∈ B` | `{1,2,3,4,5,6}` |
| Giao | `A ∩ B` | `x ∈ A ∧ x ∈ B` | `{3,5}` |
| Hiệu A trừ B | `A \ B` | `x ∈ A ∧ x ∉ B` | `{1,2}` |
| Hiệu B trừ A | `B \ A` | `x ∈ B ∧ x ∉ A` | `{4,6}` |
| Phần bù A theo U | `Aᶜ` | `x ∈ U ∧ x ∉ A` | `{4,6,7}` |
| Hiệu đối xứng | `A △ B` | x thuộc đúng một trong hai tập | `{1,2,4,6}` |

**Mẹo đọc phép toán:** “hoặc” gợi `∪`, “đồng thời” gợi `∩`, “có ở A nhưng không ở B” gợi `A \ B`. Tuy vậy, phải kiểm tra nghĩa của “hoặc”: **hoặc loại trừ** tương ứng với `△`, không phải `∪`.

## 7. Nhìn theo vùng tập hợp và sơ đồ dữ liệu

Với hai tập A và B, có thể chia tập vũ trụ U thành bốn vùng **không chồng lấp**:

| Vùng | Mô tả | Điều kiện |
| --- | --- | --- |
| Chỉ A | Thuộc A, không thuộc B | `A \ B` |
| Phần chung | Thuộc cả A và B | `A ∩ B` |
| Chỉ B | Thuộc B, không thuộc A | `B \ A` |
| Ngoài cả hai | Không thuộc A và B | `U \ (A ∪ B)` |

Hợp là ba vùng đầu tiên. Giao chỉ là vùng chung. Hiệu đối xứng gồm “chỉ A” và “chỉ B”. Phần bù của hợp chính là vùng ngoài cả hai.

Một hình dung qua luồng dữ liệu:

```mermaid
flowchart LR
    A["Tập A"] --> U["Hợp A ∪ B"]
    B["Tập B"] --> U
    A --> I["Giao A ∩ B"]
    B --> I
    A --> D["Hiệu A trừ B"]
    B --> D
    A --> X["Hiệu đối xứng A △ B"]
    B --> X
```

Sơ đồ thể hiện những tập đầu vào tạo ra kết quả nào; **nó không biểu diễn chính xác diện tích các vùng như một biểu đồ Venn**. Khi làm bài tập Venn, nên vẽ hai vòng tròn giao nhau trong khung U và tô vùng tương ứng.

## 8. Các luật đại số tập hợp

Những luật này đúng cho các tập phù hợp và giúp biến đổi biểu thức mà **không đổi phần tử của kết quả**.

| Luật | Công thức |
| --- | --- |
| Giao hoán | `A ∪ B = B ∪ A`; `A ∩ B = B ∩ A` |
| Kết hợp | `(A ∪ B) ∪ C = A ∪ (B ∪ C)`; tương tự với `∩` |
| Lũy đẳng | `A ∪ A = A`; `A ∩ A = A` |
| Phân phối | `A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C)` |
| Phân phối đối ngẫu | `A ∪ (B ∩ C) = (A ∪ B) ∩ (A ∪ C)` |
| Phần tử trung hòa | `A ∪ ∅ = A`; `A ∩ U = A` |
| Phần tử hấp thụ | `A ∪ U = U`; `A ∩ ∅ = ∅` |
| Hấp thụ | `A ∪ (A ∩ B) = A`; `A ∩ (A ∪ B) = A` |
| Bù | `A ∪ Aᶜ = U`; `A ∩ Aᶜ = ∅`; `(Aᶜ)ᶜ = A` |
| Đổi hiệu thành giao | `A \ B = A ∩ Bᶜ` |

Với phần bù, giả định A, B đều là tập con của **cùng một tập vũ trụ U**. Đẳng thức sử dụng `U` chỉ có nghĩa khi U được xác định.

### 8.1. Luật De Morgan

Hai đẳng thức rất quan trọng:

```text
(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ
(A ∩ B)ᶜ = Aᶜ ∪ Bᶜ
```

Diễn giải:

- “Không thuộc A **hoặc** B” nghĩa là “không thuộc A **và** không thuộc B”.
- “Không thuộc cả A **và** B” nghĩa là “không thuộc A **hoặc** không thuộc B”.

Ví dụ, nếu A là tập học viên đã nộp bài và B là tập học viên đã làm bài kiểm tra, những người **chưa thực hiện hoạt động nào** thuộc `(A ∪ B)ᶜ`. Đây cũng là tập giao của “chưa nộp bài” và “chưa làm bài kiểm tra”.

**Chứng minh bằng phần tử** cho luật thứ nhất:

```text
x ∈ (A ∪ B)ᶜ
⇔ x ∉ (A ∪ B)
⇔ (x ∉ A) và (x ∉ B)
⇔ x ∈ Aᶜ và x ∈ Bᶜ
⇔ x ∈ (Aᶜ ∩ Bᶜ)
```

Vì chuỗi tương đương đúng với mọi `x ∈ U`, hai tập bằng nhau. Cách chứng minh này kết nối trực tiếp **logic mệnh đề** với **đại số tập hợp**.

### 8.2. Rút gọn và kiểm tra tính bằng nhau

Các đẳng thức sau đặc biệt hữu ích:

```text
A ⊆ B  ⇔  A ∩ B = A
A ⊆ B  ⇔  A ∪ B = B
A ∩ B = ∅  ⇔  A và B không có phần tử chung
```

Ví dụ, nếu mọi học viên có vai trò “quản trị viên” đều là “nhân viên” thì:

```text
Administrators ⊆ Employees
Administrators ∩ Employees = Administrators
```

Tuy nhiên, các đẳng thức tập hợp chỉ suy ra quyền hạn nếu các tập phản ánh **đúng chính sách**. Một tập ID bị đồng bộ chậm có thể khiến kết quả tính toán đúng về mặt tập hợp nhưng dựa trên trạng thái lỗi thời.

## 9. Đếm phần tử: nguyên lý cộng trừ

Nếu A và B đều hữu hạn, số phần tử của hợp được tính bởi:

**`|A ∪ B| = |A| + |B| - |A ∩ B|`.**

Lý do: khi cộng `|A| + |B|`, các phần tử trong giao bị đếm **hai lần**; trừ đi `|A ∩ B|` để mỗi phần tử chỉ được đếm một lần.

### 9.1. Ví dụ khảo sát học viên

Trong một nhóm 80 học viên:

- 42 người học chủ đề thuật toán, tập A.
- 36 người học chủ đề cơ sở dữ liệu, tập B.
- 15 người học cả hai, tập `A ∩ B`.

Khi đó:

```text
|A ∪ B| = 42 + 36 - 15 = 63
Chỉ A  = 42 - 15 = 27
Chỉ B  = 36 - 15 = 21
Cả hai = 15
Không học chủ đề nào = 80 - 63 = 17
```

Kiểm tra: `27 + 21 + 15 + 17 = 80`, tương ứng bốn vùng chia tập vũ trụ.

### 9.2. Hai tập rời nhau

Hai tập gọi là **rời nhau** (*disjoint*) nếu `A ∩ B = ∅`. Khi đó:

```text
|A ∪ B| = |A| + |B|
```

Ví dụ, các bản ghi được chia thành hai nhóm **thành công** và **thất bại** với quy tắc mỗi bản ghi thuộc đúng một nhóm. Khi nhóm này thực sự rời nhau, số bản ghi toàn bộ bằng tổng số ở hai nhóm. Nếu một bản ghi bị phân loại vào cả hai, phép cộng đơn giản sẽ đếm trùng.

### 9.3. Ba tập hữu hạn

Với A, B, C:

```text
|A ∪ B ∪ C|
= |A| + |B| + |C|
  - |A ∩ B| - |A ∩ C| - |B ∩ C|
  + |A ∩ B ∩ C|
```

Vùng thuộc cả ba tập bị cộng ba lần ở tổng ban đầu, rồi bị trừ ba lần ở các giao đôi, nên phải **cộng lại một lần**.

Không nên dùng công thức này trực tiếp cho tập vô hạn như thể tất cả lực lượng đều là số nguyên hữu hạn: phép toán và tính chất lực lượng vô hạn cần một lý thuyết riêng.

## 10. Tập lũy thừa và tích Descartes

Hai khái niệm này kết nối tập hợp với các cấu trúc khác trong khoa học máy tính.

### 10.1. Tập lũy thừa — power set

**Tập lũy thừa** `𝒫(A)` là **tập gồm mọi tập con** của A:

```text
A = {a, b}
𝒫(A) = {∅, {a}, {b}, {a, b}}
|𝒫(A)| = 4
```

Nếu A có `n` phần tử phân biệt, thì có **`2^n` tập con**. Lý do: với mỗi phần tử ta có hai lựa chọn độc lập — lấy hoặc không lấy.

| Tập A | Số phần tử của A | Số tập con của A |
| --- | --- | --- |
| `∅` | 0 | 1 |
| `{a}` | 1 | 2 |
| `{a,b}` | 2 | 4 |
| `{a,b,c}` | 3 | 8 |

`𝒫(∅) = {∅}`, vì tập rỗng có **đúng một tập con**, là chính nó.

Tập lũy thừa xuất hiện khi duyệt mọi cách chọn đặc trưng, thử tất cả các tập quyền hoặc giải bài toán liệt kê tập con. Số lượng `2^n` tăng rất nhanh; liệt kê tất cả tập con của một tập có 30 phần tử đã có `2³⁰ = 1.073.741.824` trường hợp, nên cần cân nhắc thuật toán trước khi thử mọi khả năng.

### 10.2. Tích Descartes — Cartesian product

Tích Descartes của A và B là tập **các cặp có thứ tự**:

```text
A × B = {(a, b) | a ∈ A và b ∈ B}

A = {1, 2}
B = {x, y}
A × B = {(1,x), (1,y), (2,x), (2,y)}
```

**Cặp có thứ tự** `(1,x)` khác `(x,1)` khi các thành phần khác nhau. Tập hợp bản thân nó không có thứ tự, nhưng từng **phần tử là cặp** có thứ tự.

Với tập hữu hạn:

```text
|A × B| = |A| × |B|
```

Tích Descartes giúp mô tả mọi cặp `(student_id, lesson_id)` có thể có. Một bảng “học viên đã hoàn thành bài nào” thực tế chỉ chứa **một tập con** của tích Descartes đó: các cặp có quan hệ hoàn thành. Đây là bước nối tự nhiên từ tập hợp tới **quan hệ** và **cơ sở dữ liệu quan hệ**.

## 11. Kết nối tập hợp với logic và đặc tả bài toán

Một tập hợp có thể được biểu diễn bằng **vị từ** — điều kiện đúng/sai cho từng đối tượng trong miền xét:

```text
A = {x ∈ U | P(x)}
B = {x ∈ U | Q(x)}

x ∈ A ∩ B  ⇔  P(x) ∧ Q(x)
x ∈ A ∪ B  ⇔  P(x) ∨ Q(x)
x ∈ Aᶜ     ⇔  ¬P(x)
A ⊆ B      ⇔  ∀x ∈ U: P(x) → Q(x)
```

Điều này giải thích vì sao luật De Morgan cho tập hợp có cùng cấu trúc với luật De Morgan trong logic. Tập hợp là cách nhìn **các đối tượng thỏa điều kiện**; logic là cách nhìn **điều kiện nào đúng đối với từng đối tượng**.

### 11.1. “Tất cả” và “tồn tại ít nhất một”

Nếu R là tập mã bài bắt buộc, D là tập mã bài đã hoàn thành:

- “Đã hoàn thành **tất cả** bài bắt buộc” tương đương `R ⊆ D`.
- “Đã hoàn thành **ít nhất một** bài bắt buộc” tương đương `R ∩ D ≠ ∅`.
- “Chưa hoàn thành **bài bắt buộc nào**” tương đương `R ∩ D = ∅`.
- “Có bài bắt buộc **chưa hoàn thành**” tương đương `R \ D ≠ ∅`.

**Trường hợp biên:** nếu `R = ∅`, mệnh đề `R ⊆ D` vẫn đúng theo định nghĩa. Nếu chính sách sản phẩm yêu cầu phải có ít nhất một bài bắt buộc để được chứng nhận, cần thêm ràng buộc `R ≠ ∅`. Đây là ví dụ tại sao đúng về mặt toán học **chưa đủ** để kết luận đúng theo nghiệp vụ.

### 11.2. Miền và phép phủ định

Xét điều kiện “học viên chưa hoàn thành bài nào trong khóa học”. Đặt U là tập bài hiện thuộc khóa học và D là tập bài đã hoàn thành **thuộc U**. Khi đó:

```text
Chưa học bài nào trong U  ⇔  D = ∅
Bài chưa học trong U      =  U \ D
```

Nếu D chứa cả bài thuộc những khóa học khác, cần giới hạn `D ∩ U` trước khi đánh giá. Phép toán tập hợp không tự biết ranh giới nghiệp vụ; **miền phải được xác định rõ** trong đặc tả.

## 12. Ví dụ xuyên suốt: theo dõi tiến độ học tập

Giả sử một khóa học có các tập:

```text
U = {"cs-01", "cs-02", "db-01", "net-01", "logic-01"}
R = {"cs-01", "cs-02", "logic-01"}          (bắt buộc)
D = {"cs-01", "db-01", "logic-01"}          (đã hoàn thành)
```

Các câu hỏi:

| Câu hỏi | Phép toán | Kết quả |
| --- | --- | --- |
| Bài bắt buộc nào còn thiếu? | `R \ D` | `{"cs-02"}` |
| Bài bắt buộc nào đã hoàn thành? | `R ∩ D` | `{"cs-01","logic-01"}` |
| Bài đã hoàn thành nhưng không bắt buộc? | `D \ R` | `{"db-01"}` |
| Bài nào trong khóa học chưa hoàn thành? | `U \ D` | `{"cs-02","net-01"}` |
| Đã hoàn thành tất cả bài bắt buộc? | `R ⊆ D` | **Sai** |
| Có hoàn thành ít nhất một bài bắt buộc? | `R ∩ D ≠ ∅` | **Đúng** |

Nếu D được cập nhật thành `D' = D ∪ {"cs-02"}`, khi đó `R ⊆ D'` sẽ đúng. Sự thay đổi trạng thái có thể được kiểm tra bằng **một quan hệ tập con**, không cần tạo ba biến Boolean riêng cho từng bài bắt buộc.

### 12.1. Tách dữ liệu, quy tắc và kết quả

Để đáp ứng đúng yêu cầu nghiệp vụ, cần làm rõ:

1. **U** có chứa những bài đã bị ẩn hoặc ngừng xuất bản không?
2. **R** là tập bài bắt buộc tại thời điểm nào? Có phiên bản chương trình học không?
3. **D** được ghi nhận theo tiêu chí nào: chỉ mở bài, đã xem hết, hay đã vượt bài kiểm tra?
4. Nếu một bài được xóa khỏi U, trạng thái đã hoàn thành trong D có bị xóa theo không?
5. Khi nhiều thiết bị cập nhật cùng lúc, phép hợp dữ liệu có thực sự giữ đúng các quy tắc hoàn thành không?

**Toán học giải quyết phép tính một khi tập đã xác định; đặc tả giải quyết ý nghĩa và chất lượng của các tập đầu vào.**

## 13. Triển khai bằng `set` và `frozenset` trong Python

Python hỗ trợ kiểu `set` cho tập có thể thay đổi và `frozenset` cho tập bất biến. Đoạn dưới đây minh họa cách chuyển trực tiếp các ký hiệu toán học sang mã nguồn:

```python
universe = {"cs-01", "cs-02", "db-01", "net-01", "logic-01"}
required = {"cs-01", "cs-02", "logic-01"}
completed = {"cs-01", "db-01", "logic-01"}

assert required - completed == {"cs-02"}        # Hiệu
assert required & completed == {"cs-01", "logic-01"}  # Giao
assert required | completed == {
    "cs-01", "cs-02", "logic-01", "db-01"
}  # Hợp
assert required ^ completed == {"cs-02", "db-01"}  # Hiệu đối xứng
assert (required <= completed) is False           # Chưa đủ bài bắt buộc
assert required.issubset(completed) is False
assert "cs-01" in completed

not_completed = universe - completed
assert not_completed == {"cs-02", "net-01"}
```

**Lưu ý cách viết `<=` trong Python:** `required <= completed` thực hiện kiểm tra tập con khi cả hai là tập. Khi kết hợp với `is False`, cần **đặt ngoặc** quanh biểu thức tập con để tránh cú pháp so sánh nối chuỗi của Python; có thể dùng `not (required <= completed)`. Các phép kiểm tra rõ ràng là:

```python
assert (required <= completed) is False
assert (required < universe) is True  # Tập con thực sự
assert required.isdisjoint({"optional-01"}) is True
```

Các phép tương ứng:

| Toán học | Python | Ý nghĩa |
| --- | --- | --- |
| `x ∈ A` | `x in a` | Kiểm tra phần tử. |
| `A ⊆ B` | `a <= b` hoặc `a.issubset(b)` | Tập con. |
| `A ⊊ B` | `a < b` | Tập con thực sự. |
| `A ∪ B` | `a.union(b)` | Hợp. |
| `A ∩ B` | `a & b` | Giao. |
| `A \ B` | `a - b` | Hiệu. |
| `A △ B` | `a ^ b` | Hiệu đối xứng. |
| `A ∩ B = ∅` | `a.isdisjoint(b)` | Không có phần tử chung. |

Trong Python, có thể dùng toán tử **`|`** thay cho phương thức `union` như ví dụ đầu mục. Toán tử này không liên quan đến dấu `|A|` chỉ số phần tử trong ký hiệu toán học.

### 13.1. Một hàm tạo báo cáo tiến độ có hợp đồng rõ

```python
def progress_report(
    catalog: frozenset[str],
    required: frozenset[str],
    completed: frozenset[str],
) -> dict[str, object]:
    """Tóm tắt tiến độ trong một khóa học."""
    for name, values in (
        ("catalog", catalog),
        ("required", required),
        ("completed", completed),
    ):
        if not isinstance(values, frozenset):
            raise TypeError(f"{name} phải là frozenset")
        if any(
            not isinstance(item, str)
            or not item
            or item != item.strip()
            for item in values
        ):
            raise ValueError(f"{name} chứa mã không hợp lệ")

    if not required <= catalog:
        raise ValueError("required phải là tập con của catalog")
    if not completed <= catalog:
        raise ValueError("completed phải là tập con của catalog")

    missing = required - completed
    return {
        "missing_required": missing,
        "completed_required": required & completed,
        "optional_completed": completed - required,
        "unfinished": catalog - completed,
        # Chính sách minh họa: bắt buộc có ít nhất một bài yêu cầu.
        "finished_required": bool(required) and not missing,
    }


catalog = frozenset({
    "cs-01", "cs-02", "db-01", "net-01", "logic-01"
})
required = frozenset({"cs-01", "cs-02", "logic-01"})
completed = frozenset({"cs-01", "db-01", "logic-01"})

report = progress_report(catalog, required, completed)
assert report["missing_required"] == {"cs-02"}
assert report["optional_completed"] == {"db-01"}
assert report["finished_required"] is False

done = completed | {"cs-02"}
assert progress_report(catalog, required, frozenset(done))[
    "finished_required"
] is True
```

Ở đây, `frozenset` giúp hàm không thay đổi trực tiếp các tập đầu vào. Dù bất biến, chúng vẫn hỗ trợ các phép toán tạo tập mới; ví dụ phép trừ hai `frozenset` trả về một `frozenset`. So sánh với tập `set` thường vẫn hoạt động theo **nội dung phần tử**, không theo thứ tự.

**Trường hợp cần phân biệt:** `set()` là tập rỗng trong Python; biểu thức `{}` lại tạo một **từ điển rỗng** (`dict`). Viết:

```python
empty_set = set()
empty_dict = {}
assert isinstance(empty_set, set)
assert isinstance(empty_dict, dict)
```

### 13.2. Điều kiện về phần tử và mã định danh

Các phần tử của `set` trong Python phải **hashable** — có giá trị băm ổn định phù hợp với quy tắc bằng nhau khi nằm trong tập. Chuỗi, số nguyên, tuple gồm các phần tử hashable và `frozenset` có thể dùng làm phần tử. Một `list` hoặc `set` có thể thay đổi không thể đặt trực tiếp vào `set`:

```python
ids = {"sv-01", "sv-02"}
ids.add("sv-03")            # Thêm phần tử.
ids.discard("sv-00")        # Không có cũng không phát sinh KeyError.

pairs = {("sv-01", "cs-01"), ("sv-02", "cs-01")}
groups = {frozenset({"sv-01", "sv-02"})}
```

Trong các hệ thống, ID `"SV-01"` và `"sv-01"` là hai chuỗi khác nhau nếu không có quy tắc chuẩn hóa. Khi dùng tập để khử trùng, **quy tắc bằng nhau của phần tử chính là quy tắc nhận diện “trùng”**; cần thống nhất chữ hoa/thường, khoảng trắng và định dạng ID trước khi đếm hay so sánh.

### 13.3. Tập không giữ thứ tự có ý nghĩa nghiệp vụ

Không nên dựa vào thứ tự duyệt `set` để quyết định ai “đến trước” hoặc bài nào “nên học trước”. Trong Python, thứ tự của `set` không được bảo đảm như một hợp đồng API; kết quả có thể khác theo dữ liệu hoặc phiên chạy.

Nếu cần xuất kết quả ổn định:

```python
missing = {"cs-02", "logic-01", "net-01"}
ordered = sorted(missing)
assert ordered == ["cs-02", "logic-01", "net-01"]
```

Nếu cần lưu cả **thứ tự lẫn tính duy nhất**, hãy chọn cấu trúc dữ liệu và thuật toán phù hợp; không suy luận rằng tập hợp toán học tự mang thông tin thứ tự.

## 14. Độ phức tạp và lựa chọn cấu trúc dữ liệu

Toán học tập hợp mô tả **kết quả**, còn độ phức tạp thuật toán phụ thuộc **cách biểu diễn và hiện thực hóa**. Python `set` thường dùng bảng băm. Đặt `a = |A|`, `b = |B|`. Với giả định phép băm, so sánh khóa có chi phí trung bình hằng số và bảng băm hoạt động bình thường:

| Thao tác trên Python `set` | Thời gian trung bình ước lượng |
| --- | --- |
| `x in A` | `O(1)` |
| `A.add(x)`, `A.discard(x)` | `O(1)` |
| `A.union(B)` | `O(a + b)` |
| `A & B` | `O(min(a, b))` trung bình, nếu tối ưu duyệt tập nhỏ |
| `A - B` | Thường `O(a)` với tra cứu nhanh trong B; có thể phụ thuộc cách cài đặt và kích thước |
| `A <= B` | `O(a)` trung bình, có thể dừng sớm |
| `sorted(A)` | `O(a log a)` với phép so sánh có chi phí phù hợp |

Đây là **ước lượng thuật toán trung bình**, không phải cam kết thời gian chạy của mọi hệ thống. Trường hợp va chạm băm bất lợi, khóa có độ dài lớn, giới hạn bộ nhớ hoặc triển khai khác có thể làm thời gian thay đổi. Ngoài ra, các phép tạo tập mới thường cần **bộ nhớ để lưu kết quả**, chứ không chỉ thời gian tính.

### 14.1. Tại sao tập thích hợp để kiểm tra thuộc?

Giả sử cần kiểm tra một ID có nằm trong một triệu ID phân biệt hay không:

- Một danh sách chưa sắp xếp có thể phải duyệt nhiều phần tử, tối đa `O(n)`.
- Tập dựa trên bảng băm có thể kiểm tra trung bình gần `O(1)` sau khi tập được xây dựng.

Đổi lại, tạo tập cần thời gian `O(n)` trung bình và tốn thêm bộ nhớ. Nếu chỉ kiểm tra **một lần** trên danh sách rất nhỏ, chuyển sang tập có thể không đem lại lợi ích. Nếu kiểm tra lặp đi lặp lại nhiều lần, chi phí xây dựng thường có thể được bù lại.

### 14.2. Không nhầm độ phức tạp với số phép toán viết trong mã

Biểu thức `A & B` trông như một toán tử đơn, nhưng hệ thống phải duyệt và tra cứu các phần tử. Tương tự, viết `R <= D` chỉ là một dòng code nhưng không có nghĩa kiểm tra tập con được thực hiện bằng đúng một bước máy.

Khi đánh giá hiệu năng, cần xác định số phần tử, kích thước khóa, số lần truy vấn, bộ nhớ và nơi lưu dữ liệu. Một phép toán tập hợp trong RAM có hành vi rất khác phép truy vấn cùng ý tưởng trên dữ liệu phân tán.

## 15. Tập hợp trong cơ sở dữ liệu và hệ thống thực

### 15.1. Phép toán tập và dữ liệu quan hệ

Một quan hệ có thể được nhìn như **tập các bộ giá trị**. Ví dụ bảng ghi các cặp `(student_id, lesson_id)` đã hoàn thành là một tập con của:

```text
Students × Lessons
```

Ta có thể xem **tập học viên đã hoàn thành bài cs-01** bằng cách lọc những hàng có `lesson_id = "cs-01"`. Muốn tìm học viên đã hoàn thành **cả hai** bài cs-01 và db-01, về ý tưởng là lấy **giao** của hai tập ID.

Các hệ quản trị SQL có các phép gần với đại số tập hợp, nhưng cần cẩn trọng với **ngữ nghĩa đa tập**: câu lệnh SQL thông thường có thể trả về các hàng **trùng lặp**, trừ khi có ràng buộc duy nhất hoặc dùng `DISTINCT`/toán tử có quy tắc loại trùng rõ ràng.

Ví dụ ý tưởng tìm ID học viên duy nhất hoàn thành một trong hai bài:

```sql
SELECT DISTINCT student_id
FROM completions
WHERE lesson_id IN ('cs-01', 'db-01');
```

Kết quả biểu diễn tập hợp ID, nhưng hiệu quả và tính chính xác còn phụ thuộc vào dữ liệu nguồn, ràng buộc khóa, tính đồng bộ và cách so sánh chuỗi của hệ quản trị.

### 15.2. SQL `NULL` và logic ba giá trị

Đại số tập hợp cơ bản giả định một phần tử có thể được xác định là thuộc hoặc không thuộc tập. Trong SQL, giá trị `NULL` biểu diễn dữ liệu thiếu hoặc không xác định, và phép so sánh với `NULL` có thể cho kết quả **UNKNOWN**. Vì vậy, một số biểu thức SQL với `NOT IN` có thể cho kết quả khác mong đợi nếu tập con chứa `NULL`.

Khi dịch `A \ B` thành truy vấn, cần đặc tả cách xử lý ID thiếu hoặc `NULL` và chọn cách truy vấn tương ứng (chẳng hạn `NOT EXISTS` với điều kiện nối được xác định rõ). Không nên coi các toán tử SQL là bản sao hoàn toàn của tập hợp toán học trong mọi tình huống.

### 15.3. Mạng và dữ liệu đồng thời

Khi hai tiến trình cùng thêm một học viên vào danh sách, kết quả “mỗi ID xuất hiện một lần” cần được bảo đảm ở **nguồn dữ liệu chung**. Dùng một `set` trong một tiến trình không ngăn tiến trình khác ghi trùng vào cơ sở dữ liệu.

Tương tự, nếu tập `Required` được đọc từ phiên bản chương trình học cũ, còn tập `Completed` được đọc từ phiên bản mới, biểu thức `Required ⊆ Completed` có thể tính **đúng về mặt toán học** nhưng dẫn tới quyết định nghiệp vụ sai. Cần xác định phiên bản, thời điểm quan sát và quy tắc nhất quán khi dùng dữ liệu thực.

**Phép tập hợp là công cụ mô tả quy tắc; lưu trữ, giao tiếp và đồng bộ là điều kiện để dữ liệu đầu vào phản ánh đúng thực tế.**

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Vì sao sai | Sửa cách hiểu |
| --- | --- | --- |
| `x ∈ A` giống `{x} ⊆ A` về đối tượng | Hai vế là hai quan hệ khác nhau, dù có thể cùng đúng. | `∈` xét một phần tử; `⊆` xét hai tập. |
| `A ⊆ B` nghĩa là A nhỏ hơn B | Tập con cho phép bằng nhau. | Dùng `A ⊊ B` nếu muốn tập con thực sự. |
| `∅` và `{∅}` là một | Tập thứ hai chứa một phần tử là tập rỗng. | Số phần tử: `card(∅)=0`; `card({∅})=1`. |
| Phần bù có nghĩa khi không xác định vũ trụ | Phần tử “không thuộc A” còn phụ thuộc miền đang xét. | Chọn U rồi dùng `U \ A`. |
| `A \ B = B \ A` | Hiệu là phép có hướng. | Tính rõ từng bên hoặc dùng hiệu đối xứng nếu muốn cả hai hướng. |
| `card(A ∪ B) = card(A) + card(B)` luôn đúng | Phần chung bị đếm hai lần. | Trừ `card(A ∩ B)`. |
| “Hoặc” luôn nghĩa là đúng một phía | Trong logic/tập hợp, hợp dùng hoặc bao hàm. | Muốn đúng một phía, dùng `A △ B`. |
| Lấy tập sẽ giữ nguyên số lần lặp và thứ tự | Tập bỏ bản sao và không có thứ tự logic. | Dùng danh sách/đa tập nếu cần đếm lặp hoặc thứ tự. |
| `R = ∅` thì `R ⊆ D` sai | Tập rỗng là tập con của mọi tập. | Thêm `R ≠ ∅` nếu nghiệp vụ yêu cầu. |
| Toán tử tập hợp Python chạy `O(1)` vì chỉ viết một ký tự | Toán tử phải duyệt và tra cứu các phần tử. | Phân tích theo `card(A)` và `card(B)`. |
| SQL luôn loại trùng như tập toán học | Kết quả SQL có thể là đa tập. | Dùng khóa duy nhất/`DISTINCT` khi cần và xét `NULL`. |

## 17. Bài tập có đáp án tham khảo

### Bài 1 — Tập con và tập rỗng

**Đề:** Cho `A = {1, 2}`, `B = {1, 2, 3}`. Xác định đúng/sai: `A ∈ B`, `A ⊆ B`, `A ⊊ B`, `∅ ⊆ A`, `∅ ∈ A`.

**Đáp án:**

| Phát biểu | Đúng/sai | Giải thích |
| --- | --- | --- |
| `A ∈ B` | Sai | Phần tử của B là các số 1, 2, 3; không chứa tập A. |
| `A ⊆ B` | Đúng | Cả 1 và 2 đều thuộc B. |
| `A ⊊ B` | Đúng | A là tập con và A khác B. |
| `∅ ⊆ A` | Đúng | Tập rỗng là tập con của mọi tập. |
| `∅ ∈ A` | Sai | A không chứa tập rỗng làm phần tử. |

### Bài 2 — Thực hiện các phép toán

**Đề:** Với `U = {1, 2, 3, 4, 5, 6}`, `A = {1, 3, 5}`, `B = {3, 4, 5}`, hãy tính `A ∪ B`, `A ∩ B`, `A \ B`, `B \ A`, `Aᶜ` và `A △ B`.

**Đáp án:**

```text
A ∪ B = {1, 3, 4, 5}
A ∩ B = {3, 5}
A \ B = {1}
B \ A = {4}
Aᶜ    = {2, 4, 6}   (theo U đã cho)
A △ B = {1, 4}
```

### Bài 3 — Kiểm tra luật De Morgan

**Đề:** Với `U={a,b,c,d}`, `A={a,c}` và `B={b,c}`, xác minh `(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ`.

**Đáp án:** `A ∪ B = {a,b,c}` nên phần bù là `{d}`. Trong khi `Aᶜ = {b,d}`, `Bᶜ = {a,d}`, giao hai phần bù cũng là `{d}`.

### Bài 4 — Khảo sát hai nhóm

**Đề:** Có 120 học viên. 68 người tham gia nhóm Python, 55 người tham gia nhóm cơ sở dữ liệu, 27 người tham gia cả hai. Hỏi có bao nhiêu người tham gia ít nhất một nhóm, chỉ tham gia Python, chỉ tham gia cơ sở dữ liệu và không tham gia nhóm nào?

**Đáp án:**

```text
Ít nhất một nhóm: 68 + 55 - 27 = 96
Chỉ Python:       68 - 27 = 41
Chỉ cơ sở dữ liệu:55 - 27 = 28
Không nhóm nào:   120 - 96 = 24
```

Kiểm tra: `41 + 27 + 28 + 24 = 120`.

### Bài 5 — Tập lũy thừa và tích Descartes

**Đề:** Cho `A = {x, y, z}` và `B = {1, 2}`. Có bao nhiêu tập con của A? Có bao nhiêu cặp trong `A × B`? Liệt kê tất cả cặp của tích Descartes.

**Đáp án:** `|𝒫(A)| = 2³ = 8`; `|A × B| = 3 × 2 = 6`. Sáu cặp là `(x,1)`, `(x,2)`, `(y,1)`, `(y,2)`, `(z,1)` và `(z,2)`.

### Bài 6 — Đặc tả điều kiện hoàn thành

**Đề:** Chính sách của một khóa học: “Học viên chỉ đủ điều kiện thi khi có ít nhất một bài bắt buộc và đã hoàn thành **tất cả** bài bắt buộc”. Dùng tập R (bắt buộc) và D (đã hoàn thành) để viết công thức. Nêu kết quả nếu `R = ∅` hoặc `R = {a,b}`, `D = {a,c}`.

**Đáp án:**

```text
Eligible ⇔ (R ≠ ∅) ∧ (R ⊆ D)
```

Với `R=∅`, vế `R≠∅` sai nên không đủ điều kiện. Với `R={a,b}` và `D={a,c}`, `b∉D` nên `R⊈D`, không đủ điều kiện; bài bắt buộc còn thiếu là `R\D={b}`.

### Bài 7 — So sánh hai bản dữ liệu

**Đề:** Bản dữ liệu cũ có tập ID `Old={a,b,c,d}`; bản mới có `New={b,c,e}`. Hãy tìm ID mới, ID bị xóa, ID giữ nguyên và ID thay đổi trạng thái có mặt/vắng mặt giữa hai bản.

**Đáp án:**

```text
Mới:      New \ Old = {e}
Đã xóa:   Old \ New = {a,d}
Giữ lại:  Old ∩ New = {b,c}
Thay đổi: Old △ New = {a,d,e}
```

Đây chỉ so sánh **sự có mặt của ID**, chưa phát hiện được một bản ghi giữ nguyên ID nhưng thay đổi trường dữ liệu bên trong. Khi cần so sánh nội dung, phải định nghĩa rõ đối tượng phần tử hoặc dùng cách so sánh bản ghi phù hợp.

### Bài 8 — Suy luận tập con

**Đề:** Cho `A ⊆ B` và `B ∩ C = ∅`. Có thể suy ra `A ∩ C = ∅` không?

**Đáp án:** **Có.** Nếu tồn tại `x ∈ A ∩ C` thì `x∈A`, suy ra `x∈B` vì `A⊆B`. Đồng thời `x∈C`, vậy `x∈B∩C`, trái với `B∩C=∅`. Do đó không tồn tại phần tử chung của A và C.

## 18. Cách tự kiểm khi gặp một bài toán về tập hợp

Khi cần phân tích bài toán dùng tập hợp, hãy tự hỏi:

1. **Phần tử là đối tượng gì?** Mã bài, học viên, sự kiện hay cặp có thứ tự? Hai đối tượng được coi là bằng nhau khi nào?
2. **Miền xét U là gì?** Phần bù, “tất cả” và “chưa có” đang giới hạn ở đâu?
3. **Dữ liệu có lặp hay có thứ tự không?** Nếu có, việc chuyển sang tập có làm mất thông tin quan trọng?
4. **Câu hỏi cần toán tử nào?** Hoặc → hợp; đồng thời → giao; chỉ trong A → hiệu; đúng một bên → hiệu đối xứng.
5. **Bài toán hỏi về phần tử hay tập con?** `x ∈ A` khác `A ⊆ B`.
6. **Có trường hợp biên rỗng không?** Đặc biệt với kiểm tra “mọi phần tử” và điều kiện hoàn thành.
7. **Có đang đếm trùng không?** Dùng nguyên lý cộng trừ khi các nhóm chồng lấp.
8. **Có cần thứ tự, hiệu năng, đồng bộ dữ liệu không?** Toán tử tập hợp nêu kết quả logic; cách triển khai phải đáp ứng giới hạn hệ thống.

### Bảng công thức nhanh

Trong bảng sau, `card(A)` là cách viết thay thế cho lực lượng `|A|` để công thức trong ô bảng dễ đọc.

| Khái niệm | Ký hiệu |
| --- | --- |
| Phần tử | `x ∈ A` |
| Tập con | `A ⊆ B` |
| Tập con thực sự | `A ⊊ B` |
| Bằng nhau | `A ⊆ B` và `B ⊆ A` |
| Hợp | `A ∪ B` |
| Giao | `A ∩ B` |
| Hiệu | `A \ B` |
| Phần bù trong U | `Aᶜ = U \ A` |
| Hiệu đối xứng | `A △ B = (A \ B) ∪ (B \ A)` |
| Hai tập rời nhau | `A ∩ B = ∅` |
| Đếm hợp hai tập hữu hạn | `card(A ∪ B) = card(A) + card(B) - card(A ∩ B)` |
| Số tập con của A hữu hạn | `card(𝒫(A)) = 2^card(A)` |
| Số cặp của tích Descartes hữu hạn | `card(A × B) = card(A) × card(B)` |

## 19. Kết luận

Tập hợp giúp suy nghĩ về dữ liệu theo **tính thuộc**, **quan hệ bao hàm** và **các phép biến đổi có định nghĩa chính xác**. Quan hệ `∈` trả lời một đối tượng có thuộc tập hay không; `⊆` trả lời tất cả phần tử của một tập có nằm trong tập khác hay không. Hợp, giao, hiệu, phần bù và hiệu đối xứng biến những yêu cầu như “kết hợp”, “chung”, “còn thiếu”, “chưa có” và “khác nhau” thành công thức dễ kiểm tra.

Những luật như De Morgan, đẳng thức tập con và nguyên lý cộng trừ giúp chứng minh tính đúng và đếm kết quả mà không dựa vào suy đoán. Khi hiện thực trong chương trình, hãy phân biệt **tập hợp toán học** với **cấu trúc dữ liệu cụ thể**: quy tắc về trùng lặp, thứ tự, độ phức tạp, định danh và sự nhất quán khi truy cập mạng/cơ sở dữ liệu quyết định cách kết quả được sử dụng an toàn trong thực tế.
