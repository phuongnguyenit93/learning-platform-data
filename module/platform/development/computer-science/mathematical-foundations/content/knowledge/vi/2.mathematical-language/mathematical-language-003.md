# Ký hiệu thuộc, bao hàm, bằng nhau và tương đương

Trong module **Computer Science Mathematical Foundations**, ta dùng logic, tập hợp, quan hệ và chứng minh để mô hình hóa dữ liệu cũng như lập luận về tính đúng đắn của thuật toán. Bốn ý niệm thuộc, bao hàm, bằng nhau và tương đương là nền tảng của ngôn ngữ đó. Chúng giúp diễn đạt chính xác một phần tử có nằm trong một tập hợp hay không, một tập hợp có nằm trong tập hợp khác hay không, hai đối tượng có giống hệt nhau hay chỉ tương đương theo một tiêu chí.

## 1. Ký hiệu thuộc và không thuộc

**Tập hợp** là một nhóm đối tượng được xác định rõ. Ta thường đặt tên tập hợp bằng chữ in hoa và viết các phần tử bên trong dấu ngoặc nhọn.

```text
A = {1, 2, 3}
```

Ký hiệu **∈** đọc là “thuộc”. Biểu thức `x ∈ A` khẳng định `x` là một phần tử của tập hợp `A`. Ký hiệu **∉** đọc là “không thuộc”; `x ∉ A` khẳng định `x` không phải phần tử của `A`.

```text
2 ∈ A
5 ∉ A
```

Quan hệ thuộc xét giữa **một đối tượng** và **một tập hợp**. Đối tượng đó có thể là số, chuỗi, điểm, hàm hoặc thậm chí một tập hợp khác. Ví dụ, nếu `S = {đỏ, xanh, vàng}` là tập màu được ứng dụng hỗ trợ thì `xanh ∈ S` cho biết màu xanh nằm trong tập màu hợp lệ.

Ta cũng có thể mô tả tập hợp bằng điều kiện:

```text
E = {n ∈ ℤ | n chia hết cho 2}
```

Ở đây, `ℤ` là tập số nguyên; dấu `|` có nghĩa là “sao cho”. Vì vậy `E` là tập các số nguyên chẵn. Ta có `4 ∈ E` và `5 ∉ E`.

Thứ tự liệt kê và số lần lặp không tạo ra phần tử mới trong một tập hợp. Chẳng hạn `{1, 2, 2, 3}` và `{3, 2, 1}` có cùng các phần tử. Tập rỗng, ký hiệu **∅**, là tập không chứa phần tử nào.

## 2. Ký hiệu bao hàm và tập con

Ký hiệu **⊆** đọc là “là tập con của” hoặc “được bao hàm trong”. `A ⊆ B` có nghĩa mọi phần tử của `A` đều là phần tử của `B`:

```text
A ⊆ B  ⇔  ∀x (x ∈ A ⇒ x ∈ B)
```

`∀x` nghĩa là “với mọi x”; `⇒` là phép kéo theo. Điều kiện trên cho thấy để chứng minh `A ⊆ B`, ta lấy một phần tử bất kỳ của `A` và chứng minh phần tử đó cũng thuộc `B`.

Ví dụ:

```text
A = {1, 2}
B = {1, 2, 3}

A ⊆ B
B ⊄ A
```

`B ⊄ A` nghĩa là `B` không phải tập con của `A`. Chỉ cần tìm một phản ví dụ, chẳng hạn `3 ∈ B` nhưng `3 ∉ A`, là đủ bác bỏ quan hệ bao hàm.

**Tập con thực sự** là tập con nhỏ hơn, tức có ít nhất một phần tử của tập lớn không thuộc tập nhỏ. Ký hiệu **⊊** biểu thị quan hệ này:

```text
A ⊊ B  ⇔  A ⊆ B và A ≠ B
```

Một số tài liệu dùng `⊂` cho tập con thực sự, một số tài liệu lại dùng nó theo nghĩa tập con nói chung. Để tránh nhập nhằng, bài học này dùng `⊆` cho tập con có thể bằng tập lớn và `⊊` cho tập con thực sự.

Ký hiệu **⊇** là chiều bao hàm ngược: `B ⊇ A` tương đương `A ⊆ B`. Có hai tính chất luôn đúng với mọi tập hợp `A`:

- `A ⊆ A`: mọi tập hợp đều là tập con của chính nó.
- `∅ ⊆ A`: tập rỗng là tập con của mọi tập hợp, vì không tồn tại phần tử nào của tập rỗng có thể vi phạm điều kiện bao hàm.

### Phân biệt phần tử và tập con

Đây là một trong những nhầm lẫn phổ biến nhất:

- `2 ∈ A` nói rằng số `2` là một phần tử của `A`.
- `{2} ⊆ A` nói rằng tập chỉ chứa số `2` là tập con của `A`.

Nếu `A = {1, 2, 3}` thì cả hai biểu thức trên đều đúng. Tuy nhiên, `{2} ∈ A` là sai trong ví dụ này, vì các phần tử của `A` là các số, không phải tập hợp `{2}`. Nếu một tập hợp có chứa một tập hợp khác làm phần tử thì quan hệ thuộc đó phải được ghi rõ trong định nghĩa.

## 3. Ký hiệu bằng nhau và không bằng nhau

Ký hiệu **=** đọc là “bằng”. Với các giá trị số, `a = b` khẳng định hai biểu thức biểu diễn cùng một giá trị. Ký hiệu **≠** đọc là “không bằng”.

```text
3 + 4 = 7
3 + 4 ≠ 8
```

Đối với tập hợp, hai tập bằng nhau khi và chỉ khi chúng có chính xác cùng các phần tử. Theo nguyên lý ngoại diên:

```text
A = B  ⇔  ∀x (x ∈ A ⇔ x ∈ B)
```

Do đó, thứ tự liệt kê không ảnh hưởng đến bằng nhau của tập hợp và phần tử lặp cũng không tạo khác biệt:

```text
{1, 2, 3} = {3, 2, 1}
{1, 2, 2} = {1, 2}
{1, 2} ≠ {1, 2, 3}
```

Một cách thường dùng để chứng minh hai tập hợp bằng nhau là chứng minh **bao hàm hai chiều**:

1. Chứng minh `A ⊆ B`.
2. Chứng minh `B ⊆ A`.

Khi cả hai chiều đều đúng, mỗi tập chứa tất cả phần tử của tập kia, nên `A = B`. Ngược lại, để chứng minh hai tập không bằng nhau, chỉ cần tìm một phần tử thuộc tập này nhưng không thuộc tập kia.

Trong lập trình, dấu `=` có thể được ngôn ngữ dùng cho phép gán hoặc phép so sánh tùy cú pháp. Khi đọc mã, cần phân biệt quy ước của ngôn ngữ với ý nghĩa toán học của dấu bằng. Trong mô hình toán học, `A = B` là một mệnh đề khẳng định hai đối tượng bằng nhau.

## 4. Tương đương: cùng kết quả theo một tiêu chí

Hai đối tượng **tương đương** khi chúng có cùng một đặc tính được quan tâm, theo một tiêu chí đã xác định. Tương đương không nhất thiết có nghĩa là hai đối tượng bằng nhau.

### 4.1. Tương đương logic

Với hai mệnh đề `P` và `Q`, ký hiệu **P ⇔ Q** đọc là “P khi và chỉ khi Q”. Mệnh đề này đúng khi `P` và `Q` có cùng giá trị chân lý: cả hai cùng đúng hoặc cùng sai.

Ví dụ, theo luật De Morgan:

```text
¬(P ∧ Q) ⇔ (¬P ∨ ¬Q)
```

Hai vế tương đương logic vì chúng có cùng giá trị chân lý trong mọi cách gán giá trị cho `P` và `Q`. Ký hiệu `⇒` chỉ biểu thị chiều kéo theo; nó không tự khẳng định chiều ngược lại. Vì vậy `P ⇒ Q` không đồng nghĩa với `P ⇔ Q`.

Một số tài liệu dùng **≡** để biểu thị tương đương logic hoặc đồng nhất thức đúng trong mọi trường hợp. Quy ước cụ thể phụ thuộc ngữ cảnh và tài liệu. Khi cần rõ nghĩa, hãy nêu rõ đang nói về tương đương logic hay một quan hệ tương đương trên tập hợp.

### 4.2. Quan hệ tương đương trên một tập hợp

Trong lý thuyết tập hợp, một quan hệ `~` trên tập `S` là **quan hệ tương đương** nếu thỏa mãn đồng thời ba tính chất:

- **Phản xạ:** với mọi `x ∈ S`, `x ~ x`.
- **Đối xứng:** với mọi `x, y ∈ S`, nếu `x ~ y` thì `y ~ x`.
- **Bắc cầu:** với mọi `x, y, z ∈ S`, nếu `x ~ y` và `y ~ z` thì `x ~ z`.

Ba tính chất này bảo đảm các đối tượng được gom nhóm nhất quán theo tiêu chí tương đương. Một ví dụ quen thuộc là đồng dư modulo `n` trên tập số nguyên, với `n` là số nguyên dương:

```text
a ≡ b (mod n)  ⇔  n chia hết (a - b)
```

Chẳng hạn `12 ≡ 2 (mod 5)` vì `12 - 2 = 10` chia hết cho `5`. Nhưng `12 ≠ 2`: hai số không bằng nhau, chúng chỉ có cùng số dư khi chia cho `5`.

Các số nguyên đồng dư modulo `5` với `2` tạo thành một lớp tương đương:

```text
[2] = {..., -8, -3, 2, 7, 12, 17, ...}
```

Mỗi lớp tương đương gồm các phần tử tương đương với nhau theo quan hệ đã chọn. Các lớp tương đương của một quan hệ tương đương phân hoạch tập ban đầu thành những nhóm không giao nhau; mỗi phần tử thuộc đúng một lớp.

Trong khoa học máy tính, ý tưởng này hữu ích khi gom các trạng thái có cùng hành vi quan sát được, chuẩn hóa biểu diễn dữ liệu hoặc nhóm các giá trị có cùng khóa logic. Ví dụ, nếu tiêu chí là “hai chuỗi có cùng nội dung sau khi bỏ khoảng trắng ở đầu và cuối”, hai chuỗi khác cách viết ban đầu có thể tương đương theo tiêu chí đó. Tiêu chí phải được định nghĩa rõ; nếu muốn nó tạo thành quan hệ tương đương, cần kiểm tra đủ tính phản xạ, đối xứng và bắc cầu.

## 5. So sánh nhanh các ký hiệu

| Ký hiệu | Cách đọc | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `∈` | thuộc | Một đối tượng là phần tử của tập hợp | `3 ∈ {1, 2, 3}` |
| `∉` | không thuộc | Một đối tượng không là phần tử của tập hợp | `4 ∉ {1, 2, 3}` |
| `⊆` | là tập con của | Mọi phần tử tập thứ nhất đều thuộc tập thứ hai | `{1, 2} ⊆ {1, 2, 3}` |
| `⊊` | là tập con thực sự của | Là tập con và hai tập không bằng nhau | `{1, 2} ⊊ {1, 2, 3}` |
| `⊇` | chứa hoặc bao hàm | Quan hệ bao hàm theo chiều ngược lại | `{1, 2, 3} ⊇ {1, 2}` |
| `=` | bằng | Hai giá trị hoặc đối tượng bằng nhau | `{1, 2} = {2, 1}` |
| `≠` | không bằng | Hai giá trị hoặc đối tượng không bằng nhau | `2 ≠ 3` |
| `⇔` | khi và chỉ khi | Hai mệnh đề có cùng giá trị chân lý | `P ⇔ Q` |
| `≡` | đồng nhất / đồng dư / tương đương | Ý nghĩa tùy ngữ cảnh, cần đọc phần định nghĩa | `12 ≡ 2 (mod 5)` |
| `~` | tương đương theo quan hệ | Hai phần tử liên hệ bởi quan hệ tương đương đã định nghĩa | `x ~ y` |

## 6. Ứng dụng trong khoa học máy tính

**Kiểm tra miền giá trị.** Giả sử `ValidStatus` là tập các trạng thái mà một dịch vụ chấp nhận. Điều kiện `status ∈ ValidStatus` diễn đạt rằng giá trị đầu vào hợp lệ. Điều kiện `status ∉ ValidStatus` xác định trường hợp cần từ chối hoặc xử lý lỗi.

**Đặc tả và chứng minh thuật toán.** Nếu thuật toán chỉ nhận đầu vào từ miền `D`, ta có thể viết `input ∈ D`. Nếu tập kết quả mà thuật toán tạo ra là `R` và yêu cầu mọi kết quả phải nằm trong miền cho phép `Allowed`, ta cần chứng minh `R ⊆ Allowed`. Cách viết này biến yêu cầu chung thành một mệnh đề có thể kiểm tra bằng chứng minh.

**So sánh các tập dữ liệu.** Khi hai tập biểu diễn cùng một nhóm người dùng, quyền hoặc trạng thái, ta chứng minh chúng bằng nhau bằng hai chiều bao hàm. Cách này hữu ích khi kiểm tra kết quả của hai thuật toán xây dựng tập hoặc khi chứng minh một phép biến đổi không làm thay đổi nội dung dữ liệu.

**Gom nhóm theo tương đương.** Trong một số bài toán, hai giá trị khác nhau vẫn được xem như một khi xét theo tiêu chí cụ thể. Ví dụ, các số có cùng số dư modulo `n` được gom vào cùng lớp. Trong thiết kế cấu trúc dữ liệu, tiêu chí tương đương cũng cần nhất quán với cách so sánh và cách tạo mã băm; nếu hai đối tượng được xem là tương đương thì việc xử lý chúng phải tuân theo cùng quy tắc.

## 7. Cách lập luận và những lỗi thường gặp

Để chọn đúng ký hiệu, hãy xác định hai vế đang nói về loại đối tượng nào:

- Nếu vế trái là một phần tử và vế phải là một tập hợp, cân nhắc `∈` hoặc `∉`.
- Nếu cả hai vế là tập hợp và đang so sánh phạm vi phần tử, cân nhắc `⊆`, `⊊` hoặc `⊇`.
- Nếu cần khẳng định hai đối tượng có cùng giá trị hoặc cùng phần tử, dùng `=`; nếu phủ định điều đó, dùng `≠`.
- Nếu hai mệnh đề có cùng giá trị chân lý, dùng `⇔`; nếu hai phần tử được so sánh theo một tiêu chí quan hệ, phải định nghĩa quan hệ đó trước khi dùng `~` hoặc `≡`.

Ba mẫu chứng minh cơ bản:

**Chứng minh thuộc:** thay điều kiện định nghĩa của tập hợp vào đối tượng cần xét. Ví dụ, để chứng minh `8 ∈ E` với `E` là tập số nguyên chẵn, chỉ ra `8` là số nguyên và chia hết cho `2`.

**Chứng minh bao hàm:** lấy `x` tùy ý sao cho `x ∈ A`, sau đó suy ra `x ∈ B`. Vì `x` được chọn tùy ý, kết luận `A ⊆ B`.

**Chứng minh bằng nhau của hai tập:** chứng minh `A ⊆ B` và `B ⊆ A`. Nếu chỉ chứng minh được một chiều, ta mới có quan hệ bao hàm, chưa đủ kết luận hai tập bằng nhau.

**Bác bỏ bao hàm hoặc bằng nhau:** tìm một phần tử làm phản ví dụ. Nếu có `x ∈ A` nhưng `x ∉ B`, thì `A ⊄ B` và `A ≠ B`.

Những lỗi cần tránh:

1. Viết `x ⊆ A` khi muốn nói `x` là phần tử; quan hệ phần tử phải dùng `x ∈ A`.
2. Kết luận `A = B` chỉ từ `A ⊆ B`; cần chứng minh thêm `B ⊆ A`.
3. Coi `A ⊆ B` luôn có nghĩa `A` nhỏ hơn `B`; hai tập bằng nhau vẫn thỏa `A ⊆ B`.
4. Coi tương đương là bằng nhau; hai số đồng dư modulo `n` có thể khác giá trị.
5. Dùng `≡` mà không xét ngữ cảnh; ký hiệu này có thể chỉ đồng dư modulo, tương đương logic hoặc một dạng đồng nhất thức theo quy ước của tài liệu.

## 8. Ví dụ tổng hợp

Cho các tập hợp:

```text
A = {1, 2}
B = {2, 1, 1}
C = {1, 2, 3}
D = {1, 3}
```

Ta có:

- `1 ∈ A` và `3 ∉ A`.
- `A = B`, vì hai tập có cùng phần tử; thứ tự và phần tử lặp không ảnh hưởng.
- `A ⊊ C`, vì mọi phần tử của `A` thuộc `C`, đồng thời `3 ∈ C` nhưng `3 ∉ A`.
- `D ⊄ A`, vì `3 ∈ D` nhưng `3 ∉ A`.
- `{2} ⊆ A`, nhưng `{2} ∉ A` vì `A` chứa các số `1` và `2`, không chứa tập `{2}` như một phần tử.

Xét thêm hai mệnh đề `P: n` chia hết cho `4` và `Q: n` chia hết cho `2` với `n` là số nguyên. Ta có `P ⇒ Q`, nhưng không có `Q ⇒ P` trong mọi trường hợp; chẳng hạn `n = 6` làm `Q` đúng và `P` sai. Vì vậy không thể kết luận `P ⇔ Q`.

## 9. Tự kiểm tra

1. Cho `X = {a, b}`. Biểu thức nào khẳng định `b` là phần tử của `X`: `b ∈ X` hay `{b} ⊆ X`? Cả hai đều đúng nhưng diễn đạt hai quan hệ khác nhau.
2. Cho `M = {1, 2}` và `N = {1, 2, 3}`. Quan hệ nào đúng: `M = N`, `M ⊆ N` hay `M ⊊ N`? Hai quan hệ sau đều đúng; quan hệ bằng nhau sai.
3. Vì sao `15 ≡ 3 (mod 4)` không có nghĩa `15 = 3`? Vì hai số có cùng số dư khi chia cho `4`, nhưng có giá trị khác nhau.
4. Muốn chứng minh `A = B` với hai tập hợp bất kỳ, cần chứng minh điều gì? Cần chứng minh cả `A ⊆ B` và `B ⊆ A`.

Bạn nên tự giải thích được sự khác nhau giữa phần tử và tập con, giữa tập con và tập con thực sự, cũng như giữa bằng nhau và tương đương theo một tiêu chí. Khi các phân biệt này rõ ràng, việc đọc định nghĩa, viết đặc tả và xây dựng chứng minh trong toán rời rạc sẽ chính xác hơn.
