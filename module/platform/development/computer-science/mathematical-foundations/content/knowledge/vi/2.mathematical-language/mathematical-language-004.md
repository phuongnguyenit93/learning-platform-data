# Biểu thức, phương trình, bất phương trình và điều kiện xác định

Biểu thức dùng để tạo ra giá trị. Phương trình và bất phương trình dùng để đặt điều kiện lên những giá trị đó. Trước khi tính hoặc giải, ta còn phải biết các phép toán có nghĩa trên những đầu vào nào.

Trong khoa học máy tính, sự phân biệt này xuất hiện ở mọi đặc tả có công thức: tính trung bình, kiểm tra chỉ số mảng, xác định dung lượng còn lại, so sánh chi phí hoặc suy ra số lần lặp được phép. Một phép biến đổi đại số nhìn có vẻ hợp lý vẫn có thể làm mất nghiệm, tạo nghiệm ngoại lai hoặc đưa chương trình ra ngoài miền hợp lệ.

Bài học thuộc chương **Ngôn ngữ toán học**, giúp đọc các công thức theo đúng vai trò, tìm điều kiện xác định và thực hiện những phép biến đổi có kiểm soát. Những kỹ năng này là cơ sở để viết điều kiện logic và lập luận về tính đúng đắn của thuật toán.

## 1. Phân biệt giá trị với điều kiện đúng/sai

Xét ba cách viết:

```text
2x + 1
2x + 1 = 7
2x + 1 ≤ 7
```

Chúng có vai trò khác nhau:

| Cách viết | Loại | Câu hỏi tương ứng |
|---|---|---|
| `2x + 1` | Biểu thức | Khi x đã cho, giá trị bằng bao nhiêu? |
| `2x + 1 = 7` | Phương trình | Giá trị nào của x làm hai vế bằng nhau? |
| `2x + 1 ≤ 7` | Bất phương trình | Giá trị nào của x làm vế trái không lớn hơn vế phải? |

Nếu `x = 3`, biểu thức thứ nhất có giá trị 7, phương trình đúng và bất phương trình cũng đúng. Nếu `x = 4`, biểu thức có giá trị 9, còn hai điều kiện phía dưới đều sai.

Một điều kiện còn chứa biến chưa được gán giá trị thường chưa có một giá trị đúng/sai cố định. Ta có thể:

- Gán giá trị cho biến rồi kiểm tra điều kiện.
- Tìm tất cả giá trị làm điều kiện đúng.
- Dùng lượng từ để tạo phát biểu tổng quát, chẳng hạn “với mọi x thuộc D”.

Đó là ba công việc khác nhau. Việc giải phương trình không đồng nghĩa với việc tính giá trị của một biểu thức hay chứng minh phương trình đúng với mọi đầu vào.

## 2. Biểu thức: kết hợp đối tượng và phép toán

### 2.1. Thành phần và cấu trúc của biểu thức

Biểu thức có thể được tạo từ hằng, biến, phép toán và lời gọi hàm:

```text
5
x
3x + 2
(a + b) / 2
sqrt(t)
length(s)
```

Không phải biểu thức nào cũng tạo ra số. Ví dụ, hợp hai tập tạo một tập, ghép hai chuỗi tạo một chuỗi, còn một lời gọi hàm có thể trả về một cấu trúc dữ liệu.

Các phép toán phải phù hợp với loại đối tượng. Trong mô hình số học thông thường, `x + 1` yêu cầu x là đối tượng có phép cộng tương ứng. Nếu x là một đồ thị, ta không thể mặc nhiên dùng phép cộng đó mà chưa định nghĩa.

Cần đọc cấu trúc bằng quy tắc ưu tiên hoặc dấu ngoặc:

```text
2 + 3 × 4 = 14
(2 + 3) × 4 = 20
```

Nếu mục tiêu là truyền đạt rõ, thêm dấu ngoặc ở chỗ dễ nhầm thường tốt hơn việc bắt người đọc đoán ý định.

### 2.2. Tính giá trị và rút gọn là hai thao tác khác nhau

**Tính giá trị** thường là thay các biến bằng giá trị cụ thể:

```text
E(x) = x² + 2x
E(3) = 3² + 2 × 3 = 15
```

**Rút gọn** là viết lại theo dạng khác nhưng giữ giá trị trên miền được phép:

```text
x² + 2x = x(x + 2)
```

Rút gọn không nhất thiết làm biểu thức ngắn hơn. Dạng thích hợp phụ thuộc mục tiêu: dạng tích giúp tìm nghiệm, dạng tổng có thể giúp đọc hệ số, còn dạng bình phương có thể giúp chứng minh không âm.

Khi rút gọn một biểu thức có phép chia, căn hoặc hàm có miền riêng, phải giữ các điều kiện đi kèm. Hai công thức trông giống nhau sau rút gọn chưa chắc định nghĩa hai hàm có cùng miền.

## 3. Điều kiện xác định: trước tiên công thức phải có nghĩa

### 3.1. Miền ban đầu và miền mà phép toán cho phép

Ta cần phân biệt:

- **Miền ban đầu của biến:** số nguyên, số thực, chỉ số mảng hoặc loại đối tượng đang xét.
- **Điều kiện xác định của biểu thức:** điều kiện để mọi phép toán trong biểu thức có nghĩa.
- **Điều kiện cần giải:** phương trình hoặc bất phương trình muốn làm đúng.

Ví dụ, nếu x là số thực và cần giải:

```text
1 / (x − 2) > 0
```

thì `x ≠ 2` là điều kiện xác định. Nó chưa phải toàn bộ đáp án. Trong miền hợp lệ đó, phân số dương chỉ khi `x > 2`.

Giá trị `x = 1` thỏa điều kiện xác định nhưng không thỏa bất phương trình. Giá trị `x = 2` không phải một trường hợp “tính ra âm hay dương”: tại đó biểu thức không được xác định trong số thực.

### 3.2. Các điều kiện thường gặp trong số thực

| Phép toán hoặc biểu thức | Điều kiện |
|---|---|
| `A / B` | `B ≠ 0` |
| `sqrt(A)` với căn bậc hai thực | `A ≥ 0` |
| `1 / sqrt(A)` | `A > 0` |
| `log_b(A)` với logarit thực | `A > 0`, `b > 0`, `b ≠ 1` |
| Truy cập `a[i]` với dãy độ dài n, chỉ số từ 0 | i nguyên và `0 ≤ i < n` |

Trong bảng, A và B có thể là những biểu thức khác. Điều kiện của chúng phải được kết hợp với điều kiện để chính A và B có nghĩa.

Chẳng hạn:

```text
E(x) = sqrt(x + 1) / (x − 2)
```

cần đồng thời:

```text
x + 1 ≥ 0
x − 2 ≠ 0
```

Do đó, miền xác định lớn nhất trong số thực là:

```text
D = {x ∈ ℝ | x ≥ −1 và x ≠ 2}
```

Nếu bài toán còn giới hạn x là số nguyên, ta chỉ giữ những số nguyên trong miền này. Nếu bài toán giới hạn x là thời gian không âm, phải bổ sung `x ≥ 0`.

### 3.3. Điều kiện phải được xét trên biểu thức gốc

Xét:

```text
E(x) = (x² − 1) / (x − 1)
```

Ta phân tích tử số:

```text
x² − 1 = (x − 1)(x + 1)
```

Với `x ≠ 1`, có thể rút gọn:

```text
E(x) = x + 1
```

Nhưng E vẫn không có giá trị tại `x = 1`. Công thức mới `x + 1`, nếu được xét riêng trên toàn bộ số thực, có miền lớn hơn biểu thức gốc.

Vì vậy, cách viết đầy đủ là:

```text
(x² − 1) / (x − 1) = x + 1, với x ≠ 1
```

Rút gọn không tự xóa điều kiện của biểu thức ban đầu.

## 4. Phương trình: tìm đầu vào làm hai vế bằng nhau

### 4.1. Nghiệm và tập nghiệm

Phương trình có dạng:

```text
A(x) = B(x)
```

Một giá trị là **nghiệm** nếu thuộc miền đang xét, làm cả hai vế có nghĩa và làm chúng bằng nhau. Tập các nghiệm được gọi là **tập nghiệm**.

Ví dụ trên số thực:

| Phương trình | Tập nghiệm |
|---|---|
| `2x + 1 = 7` | `{3}` |
| `x² = 1` | `{−1, 1}` |
| `x + 1 = x` | Tập rỗng |
| `2(x + 1) = 2x + 2` | Toàn bộ số thực |

Nếu miền là số nguyên không âm, `x² = 1` chỉ có nghiệm 1. Tập nghiệm luôn được hiểu tương đối với miền đã khai báo.

### 4.2. Phương trình và đồng nhất thức

Một phương trình yêu cầu tìm những giá trị làm đẳng thức đúng. Một **đồng nhất thức** là đẳng thức đúng với mọi giá trị thuộc miền đã nói rõ.

Ví dụ:

```text
(x + 1)² = x² + 2x + 1
```

là đồng nhất thức trên số thực. Còn `x² = 1` chỉ đúng với một số giá trị.

Khi dùng một đẳng thức trong chứng minh, cần biết nó là một quy tắc đúng trên toàn miền hay một giả thiết chỉ áp dụng cho những đối tượng đang thỏa phương trình.

### 4.3. Dấu bằng không phải phép gán

Trong ngữ cảnh toán học, `x = x + 1` là một phương trình không có nghiệm trên số nguyên hay số thực. Nó không có nghĩa “tăng x”.

Để mô tả cập nhật trong mã giả có thể dùng:

```text
x := x + 1
```

Hoặc phân biệt giá trị trước và sau:

```text
x' = x + 1
```

Ký hiệu x' ở đây là trạng thái sau thao tác. Ý nghĩa ký hiệu phải được xác định theo ngữ cảnh, thay vì suy từ cách dùng dấu bằng trong một ngôn ngữ lập trình cụ thể.

## 5. Biến đổi tương đương và biến đổi một chiều

### 5.1. Giữ nguyên tập nghiệm là yêu cầu cốt lõi

Hai điều kiện tương đương trên miền D nếu với mọi giá trị thuộc D, chúng cùng đúng hoặc cùng sai. Ta dùng `⇔` để biểu thị tương đương và `⇒` để biểu thị suy ra một chiều.

Ví dụ:

```text
2x + 1 = 7
⇔ 2x = 6
⇔ x = 3
```

Mỗi bước ở đây giữ nguyên tập nghiệm trên số thực.

Nhưng:

```text
x = 2 ⇒ x² = 4
```

chiều ngược lại không đúng với mọi số thực, vì `x = −2` cũng có bình phương bằng 4. Viết `⇔` ở bước đó sẽ khẳng định quá mức.

### 5.2. Những phép biến đổi an toàn và điều kiện kèm theo

| Thao tác | Điều cần lưu ý |
|---|---|
| Cộng hoặc trừ cùng một biểu thức ở hai vế | Biểu thức được thêm phải có nghĩa trên miền đang dùng |
| Nhân hai vế phương trình với một hằng khác 0 | Giữ tương đương |
| Chia hai vế phương trình cho một biểu thức | Phải biết biểu thức đó khác 0 |
| Nhân phương trình với một biểu thức có thể bằng 0 | Có thể tạo nghiệm mới nếu không giữ điều kiện |
| Bình phương hai vế | Thường chỉ suy ra một chiều nếu chưa kiểm soát dấu |
| Lấy căn bậc hai | Cần điều kiện và phải nhớ `sqrt(x²) = |x|` trên số thực |

Không nên học một khẩu quyết như “chuyển sang vế kia thì đổi dấu” mà bỏ quên phép toán thực hiện ở cả hai vế. Việc hiểu phép toán giúp thấy rõ tại sao một bước hợp lệ và điều kiện nào đang được dùng.

### 5.3. Chia cho biến có thể làm mất nghiệm

Xét:

```text
x² = x
```

Nếu chia ngay hai vế cho x, ta chỉ còn `x = 1` và mất nghiệm 0. Phép chia đó chỉ hợp lệ trên nhánh `x ≠ 0`.

Cách giải không bỏ nhánh:

```text
x² = x
⇔ x² − x = 0
⇔ x(x − 1) = 0
⇔ x = 0 hoặc x = 1
```

Hoặc có thể tách hai trường hợp `x = 0` và `x ≠ 0`, rồi chỉ chia ở trường hợp thứ hai.

### 5.4. Khử mẫu không cho phép nhận lại giá trị bị loại

Giải trên số thực:

```text
(x² − 1) / (x − 1) = 2
```

Điều kiện là `x ≠ 1`. Trên miền đó, rút gọn cho:

```text
x + 1 = 2
```

Ứng viên duy nhất là `x = 1`, nhưng nó nằm ngoài miền. Vì thế phương trình gốc không có nghiệm.

Kết luận “x bằng 1” mới chỉ giải phương trình sau biến đổi nếu đã quên điều kiện. Tập nghiệm cuối cùng phải thỏa cả phương trình và điều kiện ban đầu.

## 6. Một ví dụ bình phương tạo nghiệm ngoại lai

Giải phương trình thực:

```text
sqrt(x + 1) = x − 1
```

### 6.1. Phân biệt điều kiện xác định và điều kiện từ đẳng thức

Biểu thức căn có nghĩa khi:

```text
x ≥ −1
```

Đó là điều kiện xác định. Ngoài ra, vì căn bậc hai chính không âm, muốn hai vế bằng nhau thì phải có:

```text
x − 1 ≥ 0, tức x ≥ 1
```

Điều kiện thứ hai là điều kiện cần để phương trình đúng, không phải yêu cầu để riêng biểu thức `x − 1` có nghĩa. Biểu thức đó vẫn có nghĩa tại `x = 0`, nhưng giá trị −1 không thể bằng căn bậc hai không âm.

### 6.2. Bình phương rồi kiểm tra

Từ phương trình ban đầu, bình phương cho:

```text
x + 1 = (x − 1)²
⇔ x² − 3x = 0
⇔ x(x − 3) = 0
```

Ta nhận hai ứng viên là 0 và 3.

| Ứng viên | Vế trái gốc | Vế phải gốc | Kết luận |
|---|---:|---:|---|
| 0 | 1 | −1 | Không bằng nhau, loại |
| 3 | 2 | 2 | Nghiệm |

Tập nghiệm là `{3}`. Nếu đã giữ điều kiện `x ≥ 1` khi bình phương, ứng viên 0 bị loại ngay bởi điều kiện đó.

Tại 0, phương trình bình phương đúng vì hai vế gốc có cùng bình phương nhưng trái dấu. Đây là cơ chế tạo **nghiệm ngoại lai**: giá trị giải được điều kiện đã biến đổi nhưng không giải được điều kiện ban đầu.

## 7. Bất phương trình: tìm miền thỏa quan hệ thứ tự

### 7.1. Bốn dấu so sánh cơ bản

| Ký hiệu | Ý nghĩa |
|---|---|
| `A < B` | A nhỏ hơn B |
| `A ≤ B` | A nhỏ hơn hoặc bằng B |
| `A > B` | A lớn hơn B |
| `A ≥ B` | A lớn hơn hoặc bằng B |

Trên số thực, nghiệm của bất phương trình thường được biểu diễn bằng khoảng hoặc hợp các khoảng. Chẳng hạn:

```text
2x + 1 ≤ 7
⇔ 2x ≤ 6
⇔ x ≤ 3
```

Miền nghiệm là mọi số thực không lớn hơn 3. Nếu x là số nguyên, chỉ lấy các số nguyên trong miền đó.

Chuỗi:

```text
0 ≤ i < n
```

có nghĩa hai điều kiện `0 ≤ i` và `i < n` cùng đúng. Khi chuyển sang mã, cần dùng cú pháp so sánh và kết hợp điều kiện đúng với ngôn ngữ đang dùng; không mặc nhiên giả định mọi ngôn ngữ đều hiểu chuỗi so sánh như ký hiệu toán học.

### 7.2. Nhân hoặc chia phải xét dấu

Với c là một số thực cố định:

```text
c > 0: A ≤ B ⇔ cA ≤ cB
c < 0: A ≤ B ⇔ cA ≥ cB
```

Nhân hoặc chia với số âm làm đảo chiều bất đẳng thức. Nếu c bằng 0, hai vế sau khi nhân đều bằng 0, nên không thể dùng chiều ngược để khôi phục thông tin ban đầu.

Ví dụ:

```text
−2x ≤ 6
⇔ x ≥ −3
```

Khi hệ số là biểu thức chứa biến, ta không được chọn chiều trước khi biết dấu của nó. Có thể phải tách trường hợp hoặc dùng bảng xét dấu.

Bình phương hai vế cũng cần kiểm soát dấu. Từ `−3 < 2` không thể suy ra `9 < 4`. Nếu hai vế đều không âm, phép bình phương mới bảo toàn quan hệ thứ tự tương ứng.

### 7.3. Ví dụ một bất phương trình phân thức

Giải trên số thực:

```text
(x − 1) / (x + 2) ≥ 0
```

Điều kiện xác định là `x ≠ −2`. Hai mốc làm thay đổi dấu là −2 và 1:

| Miền của x | Dấu x − 1 | Dấu x + 2 | Dấu phân thức |
|---|---|---|---|
| x < −2 | Âm | Âm | Dương |
| −2 < x < 1 | Âm | Dương | Âm |
| x > 1 | Dương | Dương | Dương |

Tại `x = 1`, phân thức bằng 0 nên được nhận. Tại `x = −2`, biểu thức không xác định nên luôn bị loại.

Tập nghiệm là:

```text
{x ∈ ℝ | x < −2 hoặc x ≥ 1}
```

Nếu dùng ký hiệu khoảng, ta viết `(-∞, −2) ∪ [1, +∞)`: ngoặc tròn ở −2 biểu thị không lấy −2, ngoặc vuông ở 1 biểu thị có lấy 1. Ký hiệu vô cực không phải một số thực để nhận vào tập nghiệm.

Không nên nhân ngay hai vế với `x + 2` rồi giữ dấu `≥`, vì biểu thức này âm ở một phần của miền và dương ở phần còn lại.

## 8. Một quy trình giải có thể kiểm tra được

Với phương trình hoặc bất phương trình, có thể dùng quy trình sau:

1. **Khai báo miền của biến.** Đang xét số nguyên, số thực hay các giá trị có giới hạn khác?
2. **Tìm điều kiện xác định từ biểu thức gốc.** Ghi rõ các giá trị không được phép.
3. **Nhận diện điều kiện bổ sung từ quan hệ.** Ví dụ, một vế bằng căn bậc hai thì vế còn lại phải không âm.
4. **Biến đổi và ghi điều kiện của từng bước.** Phân biệt bước tương đương với bước chỉ tạo điều kiện cần.
5. **Tìm các ứng viên hoặc miền ứng viên.** Có thể dùng phân tích nhân tử, tách trường hợp hay xét dấu.
6. **Đối chiếu miền và biểu thức gốc.** Loại nghiệm ngoại lai và những giá trị bị cấm.
7. **Kết luận bằng một tập hoặc điều kiện rõ ràng.** Nêu cả trường hợp không có nghiệm nếu có.

Kiểm tra lại các ứng viên không bù được cho việc đã làm mất nghiệm ở một bước chia sai. Nếu bỏ mất nghiệm 0 khi chia `x² = x` cho x, kiểm tra nghiệm 1 vẫn sẽ đúng nhưng tập nghiệm chưa đầy đủ. Cần kiểm soát cả hai loại lỗi: thêm nghiệm và mất nghiệm.

## 9. Liên hệ với đặc tả và điều kiện trong chương trình

### 9.1. Trung bình và dấu của mẫu số

Giả sử a là dãy không rỗng các số thực, n là độ dài và s là tổng các phần tử. Khi đó `n > 0` và trung bình bằng `s/n`.

Muốn kiểm tra trung bình ít nhất bằng ngưỡng T:

```text
s / n ≥ T ⇔ s ≥ nT
```

Phép nhân giữ chiều vì n dương. Điều kiện “dãy không rỗng” vừa làm phép chia có nghĩa, vừa bảo đảm dấu của n để biến đổi bất phương trình.

Nếu n bằng 0, điều kiện phía trái không xác định, còn phía phải vẫn có thể nhận một giá trị đúng/sai. Vì vậy hai cách viết không tương đương nếu tùy tiện mở rộng miền cho cả n bằng 0.

### 9.2. Dung lượng còn lại là một bất phương trình

Một bộ đệm có sức chứa K, hiện chứa n phần tử, muốn thêm k phần tử. Giả sử:

```text
K, n, k là số nguyên không âm
n ≤ K
```

Thao tác không vượt sức chứa khi:

```text
n + k ≤ K
⇔ k ≤ K − n
```

Kết hợp với `k ≥ 0`, miền k được phép là:

```text
0 ≤ k ≤ K − n
```

Nếu `K = 10` và `n = 7`, có thể thêm từ 0 đến 3 phần tử. Điều kiện nguyên không âm đến từ ý nghĩa số lượng; bất phương trình sức chứa bổ sung một giới hạn nữa.

Các công thức này đang được hiểu trên số nguyên toán học. Khi chuyển sang kiểu số nguyên hữu hạn, còn phải kiểm tra các phép tính liên quan có được biểu diễn đúng trong kiểu đang dùng hay không.

### 9.3. Truy cập mảng cũng có điều kiện xác định

Với dãy a có độ dài n và đánh chỉ số từ 0, biểu thức `a[i]` chỉ có nghĩa khi i nguyên và `0 ≤ i < n`.

Một thủ tục kiểm tra có thể được mô tả bằng mã giả:

```text
function matches(a, i, target):
    n = length(a)
    if i < 0 or i >= n:
        return false
    return a[i] == target
```

Giả sử i có kiểu số nguyên, việc kiểm tra trước bảo đảm truy cập chỉ xảy ra ở miền hợp lệ. Nếu viết một biểu thức logic kết hợp cả kiểm tra chỉ số và truy cập, cách đánh giá phải bảo đảm phần truy cập không được thực hiện khi chỉ số sai; điều đó phụ thuộc quy tắc của ngôn ngữ và cách viết.

Đây là một dạng thực hành của nguyên tắc toán học: không đánh giá một biểu thức ngoài miền xác định rồi mới cố kiểm tra kết quả của nó.

## 10. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Giải mà không nêu miền | Có thể nhận giá trị không thuộc loại đầu vào | Khai báo miền trước |
| Bỏ mẫu số sau rút gọn rồi quên điểm bị loại | Mở rộng sai miền của biểu thức gốc | Giữ điều kiện xác định xuyên suốt |
| Chia hai vế cho một biến chưa biết khác 0 | Có thể mất nghiệm | Tách trường hợp hoặc phân tích nhân tử |
| Bình phương rồi nhận mọi nghiệm | Có thể thêm nghiệm trái dấu | Kiểm soát dấu và thế lại biểu thức gốc |
| Nhân bất phương trình với biểu thức chưa biết dấu | Có thể giữ sai chiều | Tách dấu hoặc xét dấu phân thức |
| Dùng đạo lý “chuyển vế” mà không hiểu phép toán | Khó nhận ra điều kiện của bước biến đổi | Ghi phép cộng, trừ, nhân, chia ở cả hai vế |
| Coi biểu thức không xác định là một giá trị thông thường | Ví dụ tự gán 0 cho phép chia cho 0 | Xử lý bằng hợp đồng và loại kết quả phù hợp |
| Chỉ kiểm tra các nghiệm còn lại sau bước sai | Không phát hiện nghiệm đã bị mất | Kiểm tra tính tương đương của cả quá trình |

Đẳng thức hoặc bất đẳng thức đúng trong miền này có thể không đúng trong miền khác. Ví dụ, `x² ≥ x` đúng với mọi số nguyên x nhưng sai với số thực `x = 1/2`. Một kết luận đầy đủ phải giữ cả quan hệ lẫn miền áp dụng của nó.

## 11. Bài tập tự kiểm tra

### Bài 1: Phân loại cách viết

Phân loại những cách viết sau thành biểu thức, phương trình hoặc bất phương trình:

```text
A. (n + 1) / 2
B. n + 1 = 5
C. 0 ≤ i < n
D. sqrt(x + 3)
```

Với A và D, nêu điều kiện xác định nếu n và x được xét trong số thực.

### Bài 2: Rút gọn nhưng giữ miền

Giải trên số thực:

```text
(x² − 4) / (x − 2) = 4
```

Vì sao không thể kết luận ngay x bằng 2 từ biểu thức đã rút gọn?

### Bài 3: Tránh mất nghiệm

Giải trên số thực phương trình `x² = 3x`. Nếu chia hai vế cho x ngay từ đầu, nghiệm nào bị mất và vì sao?

### Bài 4: Bất phương trình và dấu âm

Giải `−3x + 2 ≥ 8` trên số thực. Chỉ rõ bước nào cần đảo chiều.

### Bài 5: Miền biểu thức và nghiệm ngoại lai

Giải trên số thực:

```text
sqrt(x + 2) = x
```

Ghi riêng điều kiện xác định, điều kiện cần về dấu và bước kiểm tra các ứng viên.

### Bài 6: Sức chứa

Một bộ đệm có `K = 12`, hiện chứa `n = 9`. k là số nguyên không âm cần thêm. Viết bất phương trình không vượt sức chứa và tìm mọi giá trị k được phép.

## 12. Gợi ý lời giải

**Bài 1.** A và D là biểu thức; B là phương trình; C là chuỗi bất phương trình biểu thị đồng thời `0 ≤ i` và `i < n`. A có nghĩa với mọi số thực n vì mẫu là 2 khác 0. D cần `x ≥ −3`.

**Bài 2.** Điều kiện `x ≠ 2`. Trên miền đó, phương trình tương đương `x + 2 = 4`. Ứng viên x bằng 2 bị điều kiện loại, nên tập nghiệm rỗng. Rút gọn không làm biểu thức gốc trở nên xác định tại 2.

**Bài 3.** `x² = 3x ⇔ x(x − 3) = 0`, nên nghiệm là 0 và 3. Chia cho x chỉ hợp lệ khi `x ≠ 0`, vì vậy sẽ mất nhánh x bằng 0 nếu không xét riêng.

**Bài 4.** Trừ 2 hai vế được `−3x ≥ 6`. Chia cho −3 phải đảo chiều, nhận `x ≤ −2`. Nghiệm là mọi số thực không lớn hơn −2.

**Bài 5.** Điều kiện xác định là `x ≥ −2`. Vì căn bậc hai không âm, phương trình còn đòi hỏi `x ≥ 0`. Bình phương cho `x + 2 = x²`, tức `(x − 2)(x + 1) = 0`. Hai ứng viên là 2 và −1. Giá trị 2 thỏa phương trình gốc; −1 cho vế trái bằng 1 nhưng vế phải bằng −1, nên bị loại. Tập nghiệm là `{2}`.

**Bài 6.** `9 + k ≤ 12`, cùng với k nguyên không âm. Suy ra `0 ≤ k ≤ 3`, nên các giá trị được phép là `{0, 1, 2, 3}`.

Đọc đúng loại công thức cho biết ta đang tính một giá trị hay tìm những giá trị làm điều kiện đúng. Giữ miền và điều kiện qua từng phép biến đổi giúp kết luận không bỏ sót trường hợp, không nhận đầu vào bất hợp lệ và có thể dùng được trong đặc tả cũng như chứng minh về chương trình.
