# Trình bày lập luận cùng giới hạn áp dụng của kết luận

Trong module **Computer Science Mathematical Foundations**, một kết luận toán học chỉ có ý nghĩa khi người đọc biết nó được suy ra từ những giả thiết nào, áp dụng cho đối tượng nào và dừng hiệu lực ở đâu. Lập luận tốt phải làm rõ mệnh đề cần chứng minh, định nghĩa đang dùng, miền xét, các bước suy luận và điều kiện biên. Phần trình bày cũng cần nêu những gì kết luận **không** bảo đảm. Bài học này rèn cách xây dựng một chứng minh có thể kiểm tra, phát hiện bước suy luận thiếu căn cứ và giới hạn việc áp dụng kết quả vào mô hình hoặc chương trình thực tế.

## 1. Một lập luận toán học gồm những gì?

Một lập luận toán học thường có bốn thành phần:

1. **Mệnh đề cần xét:** phát biểu chính xác điều muốn chứng minh hoặc bác bỏ.
2. **Giả thiết:** điều kiện được phép sử dụng, gồm định nghĩa, dữ kiện và các kết quả đã được chứng minh trước đó.
3. **Quy tắc suy luận:** các bước nối giả thiết với kết luận.
4. **Kết luận:** điều được chứng minh trong đúng phạm vi đã nêu.

Có thể biểu diễn cấu trúc tổng quát:

```text
Giả thiết A₁, A₂, ..., Aₖ
             │
             ▼
      Quy tắc suy luận hợp lệ
             │
             ▼
       Kết luận C
```

Một chứng minh không chỉ là một chuỗi phép biến đổi ký hiệu. Mỗi bước phải được biện minh bằng định nghĩa, tiên đề, giả thiết hoặc một định lý đã biết. Nếu một bước cần thêm điều kiện, điều kiện đó phải được nêu rõ.

Ví dụ, từ `n` chia hết cho `4`, ta có thể kết luận `n` chẵn. Nhưng từ `n` chẵn không thể kết luận `n` chia hết cho `4`. Một chiều suy luận đúng không tự động làm cho chiều ngược lại đúng.

## 2. Phát biểu mệnh đề với miền xác định rõ ràng

Miền xác định cho biết biến được phép nhận những giá trị nào. Cùng một biểu thức có thể đúng trên miền này nhưng sai trên miền khác.

Xét phát biểu:

```text
x² ≥ x
```

Phát biểu này không đúng với mọi số thực. Chẳng hạn `x=1/2` cho `1/4 < 1/2`. Nhưng nó đúng với mọi số nguyên `n`, vì:

```text
n² - n = n(n-1) ≥ 0
```

Với số nguyên, hai số liên tiếp `n` và `n−1` hoặc cùng không âm, hoặc cùng không dương; tích của chúng không âm. Vì vậy:

```text
n² ≥ n với mọi n ∈ ℤ
```

Ví dụ này cho thấy cụm từ “với mọi số” là chưa đủ nếu không nói rõ số thuộc tập nào. Trong bài viết và trong mã, cần xác định kiểu dữ liệu và miền hợp lệ: số nguyên, số thực, số tự nhiên, tập hữu hạn, chuỗi hay đồ thị.

### 2.1. Lượng từ phổ quát và tồn tại

Hai lượng từ thường gặp:

- `∀x∈D, P(x)`: với mọi `x` thuộc miền `D`, tính chất `P(x)` đúng.
- `∃x∈D: P(x)`: tồn tại ít nhất một `x` thuộc `D` sao cho `P(x)` đúng.

Phủ định của hai phát biểu này là:

```text
¬(∀x∈D, P(x))  ⇔  ∃x∈D: ¬P(x)
¬(∃x∈D, P(x))  ⇔  ∀x∈D: ¬P(x)
```

Muốn bác bỏ một mệnh đề phổ quát, chỉ cần đưa ra một phản ví dụ thuộc đúng miền. Muốn bác bỏ một mệnh đề tồn tại, phải chứng minh rằng mọi phần tử trong miền đều không thỏa tính chất.

### 2.2. Thứ tự lượng từ làm thay đổi ý nghĩa

Xét hai phát biểu:

```text
∀x∈A, ∃y∈B: R(x,y)
∃y∈B, ∀x∈A: R(x,y)
```

Phát biểu thứ nhất cho phép mỗi `x` có một `y` khác nhau. Phát biểu thứ hai yêu cầu một `y` duy nhất được chọn để có quan hệ với mọi `x`. Hai phát biểu không tương đương.

Ví dụ, với `A=B=ℝ` và `R(x,y)` nghĩa là `y>x`: với mỗi `x` đều có thể chọn `y=x+1`, nên phát biểu thứ nhất đúng. Nhưng không tồn tại một số thực `y` lớn hơn mọi số thực `x`, nên phát biểu thứ hai sai.

Khi trình bày kết luận, hãy giữ đúng thứ tự lượng từ và nêu rõ phần tử được chọn có phụ thuộc vào biến nào.

## 3. Mệnh đề kéo theo, đảo và phản đảo

Mệnh đề kéo theo có dạng:

```text
P ⇒ Q
```

Đọc là “nếu `P` đúng thì `Q` đúng”. `P` là điều kiện đủ để có `Q`; `Q` là điều kiện cần của `P`.

Ba phát biểu liên quan cần phân biệt:

| Dạng | Ký hiệu | Ý nghĩa |
|---|---|---|
| Mệnh đề gốc | `P⇒Q` | Nếu `P` thì `Q` |
| Mệnh đề đảo | `Q⇒P` | Nếu `Q` thì `P` |
| Phản đảo | `¬Q⇒¬P` | Nếu không `Q` thì không `P` |

Mệnh đề gốc tương đương logic với phản đảo, nhưng không nhất thiết tương đương với mệnh đề đảo.

### 3.1. Ví dụ điều kiện đủ và điều kiện cần

Với số nguyên `n`:

```text
4 | n  ⇒  2 | n
```

Nếu `n` chia hết cho `4`, thì tồn tại số nguyên `k` sao cho `n=4k=2(2k)`, nên `n` chia hết cho `2`.

Chiều đảo sai: `n=2` chia hết cho `2` nhưng không chia hết cho `4`. Do đó chia hết cho `4` là điều kiện đủ để chẵn; chia hết cho `2` là điều kiện cần của việc chia hết cho `4`.

### 3.2. Khi nào được dùng tương đương?

Muốn viết `P⇔Q`, cần chứng minh cả hai chiều:

```text
P ⇒ Q
Q ⇒ P
```

Ví dụ, với số nguyên `n`, `n` chẵn khi và chỉ khi tồn tại `k∈ℤ` sao cho `n=2k`. Đây là một định nghĩa tương đương, không phải chỉ một chiều kéo theo.

Không dùng các cụm “khi”, “chỉ khi” và “khi và chỉ khi” thay thế tùy ý:

- “`P` nếu `Q`” thường diễn đạt `Q⇒P`.
- “`P` chỉ khi `Q`” diễn đạt `P⇒Q`.
- “`P` khi và chỉ khi `Q`” diễn đạt hai chiều.

## 4. Chọn phương pháp chứng minh phù hợp

Không có một phương pháp chứng minh duy nhất cho mọi mệnh đề. Hình thức của kết luận thường gợi ý cách triển khai.

### 4.1. Chứng minh trực tiếp

Để chứng minh `P⇒Q`, giả sử `P` đúng rồi suy ra `Q` bằng các định nghĩa và quy tắc hợp lệ.

**Ví dụ:** Nếu `a` và `b` là số chẵn, thì `a+b` chẵn.

Vì `a=2m`, `b=2n` với `m,n∈ℤ`, ta có:

```text
a+b = 2m+2n = 2(m+n)
```

Do `m+n∈ℤ`, tổng `a+b` chia hết cho `2`, nên là số chẵn.

### 4.2. Chứng minh phản đảo

Thay vì chứng minh trực tiếp `P⇒Q`, có thể chứng minh mệnh đề tương đương:

```text
¬Q ⇒ ¬P
```

**Ví dụ:** Nếu `n²` lẻ thì `n` lẻ, với `n∈ℤ`.

Chứng minh phản đảo: giả sử `n` chẵn, viết `n=2k`. Khi đó `n²=4k²=2(2k²)` là số chẵn. Vậy `n²` không lẻ. Suy ra mệnh đề ban đầu đúng.

### 4.3. Chứng minh phản chứng

Để chứng minh `P`, giả sử `¬P` đúng và suy ra mâu thuẫn với giả thiết hoặc một kết quả đã biết.

**Ví dụ:** Chứng minh không có số nguyên lớn nhất.

Giả sử tồn tại số nguyên lớn nhất `N`. Nhưng `N+1` cũng là số nguyên và `N+1>N`, mâu thuẫn với giả thiết `N` lớn nhất. Vì vậy không tồn tại số nguyên lớn nhất.

Trong phản chứng, cần chỉ ra mâu thuẫn cụ thể. Chỉ nói “giả sử ngược lại, ta thấy vô lý” mà không trình bày điểm mâu thuẫn thì chưa phải một chứng minh hoàn chỉnh.

### 4.4. Chứng minh theo trường hợp

Khi miền có thể chia thành một số trường hợp bao phủ tất cả khả năng, ta chứng minh kết luận trong từng trường hợp.

**Ví dụ:** Với mọi số nguyên `n`, tích `n(n+1)` là số chẵn.

- Nếu `n` chẵn, tích có thừa số `n` chẵn.
- Nếu `n` lẻ, `n+1` chẵn.

Trong cả hai trường hợp, tích đều chẵn. Hai trường hợp loại trừ nhau và bao phủ mọi số nguyên.

### 4.5. Chứng minh tồn tại bằng cách xây dựng

Để chứng minh `∃x∈D: P(x)`, có thể chỉ ra một phần tử cụ thể `x₀` và kiểm tra `P(x₀)`.

**Ví dụ:** Tồn tại số nguyên dương là bội của cả `6` và `8`. Chọn `x₀=24`; ta có `24=6·4=8·3`.

Đây là chứng minh xây dựng vì đối tượng cần tìm được nêu tường minh.

### 4.6. Chứng minh tính duy nhất

Để chứng minh một đối tượng thỏa tính chất là duy nhất, thường thực hiện:

1. Giả sử `x` và `y` đều thỏa tính chất.
2. Dùng các điều kiện để chứng minh `x=y`.
3. Kết hợp với chứng minh tồn tại nếu cần kết luận “tồn tại duy nhất”.

Ký hiệu `∃!x P(x)` nghĩa là tồn tại đúng một `x` thỏa `P(x)`. Nó gồm hai phần: tồn tại ít nhất một và có nhiều nhất một.

## 5. Phản ví dụ và cách bác bỏ kết luận

Một phản ví dụ là một đối tượng thuộc miền xét nhưng không thỏa kết luận của mệnh đề phổ quát.

**Mệnh đề sai:** Mọi số nguyên tố đều là số lẻ.

**Phản ví dụ:** `2` là số nguyên tố nhưng không lẻ.

Chỉ một phản ví dụ hợp lệ đã đủ bác bỏ phát biểu “mọi”. Không cần liệt kê tất cả trường hợp sai.

Đôi khi có thể sửa mệnh đề bằng cách bổ sung giả thiết:

```text
Mọi số nguyên tố lớn hơn 2 đều là số lẻ.
```

Phát biểu mới đúng: số nguyên tố lớn hơn `2` không thể là số chẵn, vì số chẵn lớn hơn `2` chia hết cho `2` và do đó không nguyên tố.

### 5.1. Phản ví dụ phải thuộc đúng miền

Nếu một mệnh đề chỉ nói về số nguyên, một số thực không nguyên không thể làm phản ví dụ. Nếu một thuật toán chỉ nhận mảng đã sắp xếp, mảng chưa sắp xếp không phải đầu vào hợp lệ để bác bỏ tính đúng đắn của nó.

Trước khi đưa phản ví dụ, hãy kiểm tra:

- Đối tượng có thuộc miền đã nêu không?
- Các giả thiết có được thỏa mãn không?
- Đối tượng có thực sự làm kết luận sai không?

### 5.2. Không tìm thấy phản ví dụ không phải chứng minh

Thử hàng nghìn đầu vào có thể giúp phát hiện lỗi, nhưng không chứng minh một mệnh đề đúng với mọi đầu vào nếu miền là vô hạn. Kiểm thử là bằng chứng thực nghiệm hữu ích; chứng minh toán học cần lập luận bao phủ toàn bộ miền theo giả thiết.

## 6. Trình bày giả thiết và kết luận có điều kiện

Một định lý thường có dạng:

```text
Nếu A₁ và A₂ và ... và Aₖ đúng, thì C đúng.
```

Có thể viết gọn:

```text
(A₁ ∧ A₂ ∧ ... ∧ Aₖ) ⇒ C
```

Không được bỏ một giả thiết quan trọng khi diễn giải kết luận. Nếu kết luận chỉ đúng khi hàm liên tục, ma trận khả nghịch hoặc tập hữu hạn, cần giữ nguyên điều kiện đó.

### 6.1. Ví dụ về giả thiết khả nghịch

Với ma trận vuông `A`, nếu `A` khả nghịch thì hệ `Ax=b` có nghiệm duy nhất với mọi `b` cùng kích thước.

Không thể bỏ giả thiết khả nghịch. Nếu:

```text
A = [1  1]
    [2  2]
```

thì hai hàng phụ thuộc tuyến tính. Với `b=(1,2)ᵀ`, hệ có vô số nghiệm; với `b=(1,3)ᵀ`, hệ vô nghiệm. Vì vậy câu “mọi hệ vuông đều có nghiệm duy nhất” là sai.

### 6.2. Ví dụ về giả thiết liên tục

Một định lý về hàm liên tục trên đoạn đóng `[a,b]` có thể bảo đảm hàm đạt giá trị lớn nhất và nhỏ nhất. Không thể tự động áp dụng kết luận đó cho hàm gián đoạn hoặc miền mở.

Ví dụ `f(x)=x` trên `(0,1)` có cận dưới đúng bằng `0`, nhưng không đạt giá trị `0` vì `0` không thuộc miền. Việc bỏ điều kiện miền đóng làm mất bảo đảm nghiệm đạt cận dưới.

## 7. Điều kiện cần, điều kiện đủ và điều kiện tương đương

Phân biệt ba kiểu điều kiện giúp tránh suy luận ngược sai:

- `P` là **điều kiện đủ** của `Q` nếu `P⇒Q`.
- `P` là **điều kiện cần** của `Q` nếu `Q⇒P`.
- `P` là **điều kiện cần và đủ** của `Q` nếu cả `P⇒Q` và `Q⇒P` đều đúng.

Ví dụ: để một số nguyên chia hết cho `4`, nó phải chẵn; chẵn là điều kiện cần. Chia hết cho `4` là điều kiện đủ để chẵn. Nhưng chẵn không đủ để chia hết cho `4`.

Trong lập luận về chương trình:

- “Nếu mảng đã sắp xếp tăng dần, tìm kiếm nhị phân trả về vị trí của khóa nếu khóa có mặt” là một kết luận có giả thiết.
- Việc thuật toán trả về một vị trí không chứng minh mảng đầu vào đã được sắp xếp.

Đừng biến một điều kiện đủ thành điều kiện cần, hoặc ngược lại, nếu chưa chứng minh chiều tương ứng.

## 8. Giới hạn của kết luận: phạm vi, giả thiết và ngoại lệ

Mỗi kết luận có một **phạm vi áp dụng**. Phạm vi đó được quyết định bởi:

1. Miền của các biến.
2. Các giả thiết ban đầu.
3. Định nghĩa và quy ước được sử dụng.
4. Loại đối tượng hoặc cấu trúc đang xét.
5. Điều kiện biên và các trường hợp suy biến.

Một định lý về đồ thị hữu hạn không tự động áp dụng cho đồ thị vô hạn. Một kết luận về ma trận vuông không tự động áp dụng cho ma trận chữ nhật. Một thuật toán đúng với số nguyên có độ lớn giới hạn có thể tràn số khi triển khai bằng kiểu số cố định.

### 8.1. Trường hợp biên

Trường hợp biên thường làm lộ ra giả thiết bị bỏ quên:

- Tập rỗng hoặc tập chỉ có một phần tử.
- Số `0`, số âm hoặc giá trị lớn nhất của kiểu dữ liệu.
- Mảng rỗng, mảng có một phần tử, phần tử trùng nhau.
- Đồ thị không có cạnh, có đỉnh cô lập hoặc có chu trình.
- Ma trận suy biến hoặc gần suy biến.
- Đầu vào nằm đúng tại biên của miền ràng buộc.

Khi chứng minh, hãy kiểm tra xem trường hợp biên có được bao phủ trong lập luận hay không. Khi cài đặt, hãy kiểm thử chúng riêng.

### 8.2. Kết luận mạnh hơn dữ kiện

Một lỗi phổ biến là kết luận nhiều hơn những gì giả thiết cho phép.

Ví dụ, từ “quan hệ `R` có tính đối xứng” không thể suy ra “`R` là quan hệ tương đương”. Quan hệ tương đương còn cần phản xạ và bắc cầu.

Tương tự, từ “hàm có đạo hàm bằng `0` tại một điểm” không thể suy ra điểm đó là cực tiểu. Hàm `f(x)=−x²` có đạo hàm bằng `0` tại `0`, nhưng điểm đó là cực đại.

## 9. Phân biệt chứng minh toán học, kiểm thử và quan sát

Ba loại bằng chứng có vai trò khác nhau:

| Cách kiểm tra | Điều nó hỗ trợ | Giới hạn |
|---|---|---|
| Chứng minh toán học | Kết luận cho mọi đối tượng thỏa giả thiết | Phụ thuộc định nghĩa và suy luận có đúng hay không |
| Kiểm thử hữu hạn | Phát hiện lỗi trên các trường hợp đã chạy | Không bao phủ mọi đầu vào vô hạn |
| Quan sát/thực nghiệm | Đánh giá hành vi trong điều kiện đo cụ thể | Có thể phụ thuộc dữ liệu, môi trường và sai số đo |

Trong khoa học máy tính, kiểm thử vẫn rất quan trọng. Chứng minh tính đúng đắn và kiểm thử bổ trợ cho nhau: chứng minh giải thích vì sao thuật toán đúng theo mô hình; kiểm thử giúp phát hiện lỗi triển khai, giả định môi trường sai hoặc sai lệch giữa mã và đặc tả.

Không nên tuyên bố “đã chứng minh chương trình không có lỗi” chỉ vì một bộ kiểm thử đều qua. Một chứng minh thường chỉ bao phủ thuộc tính đã đặc tả, dưới các giả định đã nêu.

## 10. Trình bày giới hạn của mô hình

Một mô hình toán học là sự trừu tượng hóa. Nó giữ lại các đặc điểm cần cho câu hỏi và bỏ qua một số chi tiết. Kết luận đúng trong mô hình chưa chắc mô tả đầy đủ thế giới thực.

Ví dụ:

- Đồ thị đơn không biểu diễn nhiều cạnh song song giữa cùng một cặp đỉnh; nếu hệ thống mạng có nhiều liên kết vật lý song song, cần mô hình đa đồ thị hoặc thêm định danh cạnh.
- Hàm `user→role` chỉ phù hợp nếu mỗi người dùng có đúng một vai trò; hệ thống nhiều vai trò cần quan hệ hoặc hàm trả về tập vai trò.
- Mô hình đường đi với trọng số cố định bỏ qua độ trễ thay đổi theo thời gian; nếu thời gian ảnh hưởng kết quả, cần mô hình trọng số phụ thuộc thời gian.
- Mô hình số thực lý tưởng không tự phản ánh giới hạn biểu diễn và làm tròn của số dấu phẩy động.

Khi kết luận từ mô hình, hãy nói rõ những yếu tố được giả định cố định, bỏ qua hoặc biểu diễn gần đúng.

### 10.1. Ví dụ: kết luận từ mô hình đồ thị

Giả sử mạng được mô hình hóa bằng đồ thị vô hướng `G=(V,E)`. Nếu hai đỉnh nằm trong cùng thành phần liên thông, tồn tại một đường đi giữa chúng trong mô hình.

Kết luận này không tự bảo đảm rằng hai máy tính ngoài đời có thể trao đổi dữ liệu thành công. Mô hình có thể chưa xét:

- Thiết bị đang tắt hoặc bị lỗi.
- Quyền truy cập và tường lửa.
- Băng thông hoặc tắc nghẽn.
- Độ trễ, mất gói và thay đổi tuyến.

Muốn chuyển kết luận toán học thành kết luận vận hành, cần kiểm tra các giả thiết nối mô hình với hệ thống thật.

## 11. Lập luận về thuật toán: đặc tả, bất biến và kết thúc

Để trình bày tính đúng đắn của thuật toán, cần nêu:

- **Đặc tả đầu vào:** thuật toán nhận dữ liệu nào và các điều kiện tiền đề là gì?
- **Đặc tả đầu ra:** kết quả phải thỏa tính chất nào?
- **Bất biến vòng lặp:** tính chất nào phải đúng trước và sau mỗi vòng?
- **Điều kiện kết thúc:** vì sao thuật toán dừng?

Một chứng minh tính đúng đắn thường gồm ba phần:

1. **Khởi tạo:** bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** nếu bất biến đúng trước một vòng và vòng đó thực hiện hợp lệ, bất biến vẫn đúng sau vòng.
3. **Kết thúc:** khi vòng lặp dừng, bất biến kết hợp điều kiện dừng đủ để suy ra hậu điều kiện.

### 11.1. Ví dụ: tìm phần tử lớn nhất

Cho mảng số nguyên không rỗng `A[0..n−1]`. Thuật toán:

```text
max_value = A[0]
for i = 1 .. n-1:
    if A[i] > max_value:
        max_value = A[i]
return max_value
```

**Đặc tả:** đầu vào là mảng có ít nhất một phần tử; đầu ra phải bằng giá trị lớn nhất trong mảng.

**Bất biến:** sau khi xử lý chỉ số `0` đến `i`, biến `max_value` bằng giá trị lớn nhất trong đoạn đã xử lý.

- Khởi tạo: trước vòng lặp, đoạn đã xử lý chỉ gồm `A[0]`; `max_value=A[0]`, nên bất biến đúng.
- Duy trì: khi xét `A[i]`, nếu nó lớn hơn giá trị hiện tại thì cập nhật; nếu không, giá trị hiện tại vẫn là lớn nhất. Bất biến tiếp tục đúng cho đoạn mở rộng đến `i`.
- Kết thúc: khi đã xử lý `n−1`, bất biến nói `max_value` là giá trị lớn nhất của toàn mảng. Thuật toán trả về đúng giá trị cần tìm.

**Giới hạn áp dụng:** chứng minh giả sử mảng không rỗng và phép so sánh trên phần tử có thứ tự phù hợp. Nếu mảng rỗng, `A[0]` không tồn tại; nếu phần tử là kiểu dữ liệu không có quan hệ thứ tự nhất quán, kết luận “lớn nhất” cần được định nghĩa lại.

## 12. Tách tính đúng đắn khỏi độ phức tạp

Một thuật toán có thể đúng nhưng chậm, hoặc nhanh nhưng sai. Hai kết luận cần hai lập luận khác nhau.

- **Tính đúng đắn:** đầu ra thỏa đặc tả với mọi đầu vào hợp lệ.
- **Độ phức tạp:** số phép toán hoặc tài nguyên tăng theo kích thước đầu vào, dưới một mô hình tính toán đã chọn.

Ví dụ, thuật toán tìm phần tử lớn nhất ở phần trước đúng với mảng không rỗng. Nó thực hiện `n−1` phép so sánh, nên thời gian là `Θ(n)` trong mô hình mỗi phép so sánh có chi phí hằng số.

Nếu phép so sánh giữa hai đối tượng có chi phí thay đổi theo kích thước đối tượng, mô hình chi phí hằng số không còn phản ánh đầy đủ tổng thời gian. Cần nêu rõ đơn vị phép toán được đếm.

### 12.1. Giới hạn của kết luận độ phức tạp

Khi nói thuật toán chạy trong `O(n log n)`, cần xác định:

- `n` là kích thước nào của đầu vào.
- Đang xét trường hợp tốt nhất, trung bình hay xấu nhất.
- Mô hình tính toán nào được giả định.
- Bộ nhớ phụ có được tính hay không.
- Các phép toán cơ bản có chi phí như thế nào.

Không nên áp dụng một cận độ phức tạp ngoài giả thiết của nó. Ví dụ, cận dưới `Ω(n log n)` cho sắp xếp dựa trên so sánh áp dụng trong mô hình cây quyết định so sánh; nó không bác bỏ thuật toán đếm tuyến tính khi khóa là số nguyên trong miền nhỏ và thuật toán được phép khai thác giá trị khóa.

## 13. Ví dụ: một kết luận đúng nhưng chỉ trong mô hình đã chọn

Trong mô hình sắp xếp bằng so sánh, mỗi phép so sánh chỉ trả lời một trong hai kết quả thứ tự giữa hai khóa phân biệt. Cây quyết định của thuật toán phải phân biệt ít nhất `n!` thứ tự đầu vào, nên chiều cao cây trong trường hợp xấu nhất ít nhất là:

```text
⌈log₂(n!)⌉ = Ω(n log n)
```

Kết luận: mọi thuật toán sắp xếp dựa hoàn toàn trên so sánh cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất.

**Giới hạn:** kết luận không nói rằng mọi thuật toán sắp xếp trong mọi mô hình đều cần `Ω(n log n)` thời gian. Counting sort có thể chạy trong `O(n+k)` khi khóa là số nguyên thuộc miền giá trị giới hạn kích thước `k` và chi phí truy cập mảng được xem là hằng số.

Đây là ví dụ điển hình về cách nêu một định lý kèm mô hình tính toán và giới hạn áp dụng.

## 14. Kiểm tra các bước suy luận

Khi đọc hoặc viết chứng minh, có thể tự hỏi ở mỗi dòng:

1. Bước này xuất phát từ giả thiết nào?
2. Định nghĩa nào đang được sử dụng?
3. Quy tắc suy luận nào cho phép chuyển từ dòng trước sang dòng này?
4. Có phép chia cho biểu thức có thể bằng `0` không?
5. Có lấy căn, bình phương hoặc nhân bất đẳng thức với số chưa biết dấu không?
6. Có đổi thứ tự lượng từ hoặc biến một chiều kéo theo thành hai chiều không?
7. Có bỏ qua trường hợp biên hoặc phần tử không thuộc miền không?
8. Kết luận có mạnh hơn điều đã chứng minh không?

### 14.1. Ví dụ lỗi khi chia cho biểu thức có thể bằng không

Ta biết `x²=x`. Có thể biến đổi:

```text
x² = x
x(x-1)=0
```

Do tính chất tích bằng `0`, ta kết luận `x=0` hoặc `x=1`.

Nếu chia hai vế cho `x`, ta sẽ nhận `x=1` và làm mất nghiệm `x=0`. Bước chia chỉ hợp lệ khi đã biết `x≠0`. Đây là ví dụ về một phép biến đổi đại số có điều kiện.

### 14.2. Ví dụ lỗi khi bình phương

Từ `a=b` suy ra `a²=b²` là hợp lệ. Nhưng từ `a²=b²` chỉ suy ra `a=b` nếu có thêm điều kiện như `a,b≥0`. Trên số thực, `a=1`, `b=−1` cho bình phương bằng nhau nhưng hai số khác nhau.

Phép biến đổi có thể bảo toàn một chiều nhưng không bảo toàn chiều ngược lại. Khi giải phương trình, cần thay nghiệm vào phương trình gốc để loại nghiệm ngoại lai.

## 15. Trình bày kết quả có thể kiểm tra được

Một lời giải dễ kiểm tra nên có cấu trúc:

1. **Phát biểu:** viết chính xác điều cần chứng minh.
2. **Phạm vi:** nêu miền, kiểu đối tượng và các ký hiệu.
3. **Giả thiết:** liệt kê điều kiện được phép dùng.
4. **Chiến lược:** nói ngắn gọn sẽ chứng minh trực tiếp, phản đảo, phản chứng hay theo trường hợp.
5. **Các bước:** mỗi bước có căn cứ và không bỏ qua điều kiện.
6. **Kết luận:** nối rõ kết quả với mệnh đề ban đầu.
7. **Giới hạn:** nêu những trường hợp chưa được bao phủ hoặc giả thiết cần thiết khi áp dụng.

Tránh dùng cụm “hiển nhiên” cho bước then chốt. Nếu bước đó quan trọng, hãy giải thích vì sao nó đúng hoặc chỉ ra định lý được áp dụng.

## 16. Một ví dụ trình bày đầy đủ từ đầu đến cuối

**Mệnh đề:** Với mọi số nguyên `n`, nếu `n` lẻ thì `n²` lẻ.

**Phạm vi:** `n∈ℤ`.

**Giả thiết:** `n` là số lẻ.

**Chứng minh trực tiếp:** Vì `n` lẻ, tồn tại `k∈ℤ` sao cho `n=2k+1`. Khi đó:

```text
n² = (2k+1)²
   = 4k²+4k+1
   = 2(2k²+2k)+1
```

Vì `2k²+2k∈ℤ`, biểu thức cuối có dạng `2m+1` với `m∈ℤ`. Do đó `n²` lẻ. Mệnh đề được chứng minh.

**Giới hạn:** kết luận đã chứng minh cho số nguyên. Không dùng định nghĩa chẵn/lẻ này cho số thực tùy ý. Chứng minh cũng chỉ khẳng định tính lẻ của bình phương; nó không đưa ra cận về độ lớn của `n²` hay hiệu năng của một thuật toán tính bình phương.

## 17. Từ kết luận toán học đến quyết định thực tế

Khi dùng một định lý để đưa ra quyết định kỹ thuật, cần tách ba tầng:

- **Tầng toán học:** điều gì được chứng minh dưới các giả thiết chính xác?
- **Tầng mô hình:** hệ thống thực tế được ánh xạ vào các đối tượng toán học bằng những giả định nào?
- **Tầng triển khai:** chương trình, phần cứng và dữ liệu thực có thỏa các giả định của mô hình không?

Ví dụ, một chứng minh về thuật toán tìm kiếm nhị phân giả sử mảng đã được sắp xếp và phép so sánh có thứ tự nhất quán. Nếu dữ liệu thực tế chưa được sắp xếp, hoặc comparator không nhất quán, chứng minh đó không bảo đảm kết quả chương trình.

Để áp dụng kết luận, cần xác minh tiền điều kiện tại nơi gọi hàm, duy trì bất biến khi dữ liệu thay đổi và kiểm tra các giới hạn kiểu dữ liệu.

## 18. Quy trình viết lập luận và nêu giới hạn

1. Viết kết luận thành một mệnh đề có thể đúng hoặc sai.
2. Xác định miền của mọi biến và đối tượng.
3. Ghi các giả thiết rõ ràng, gồm điều kiện không rỗng, hữu hạn, khả vi, khả nghịch hoặc sắp xếp nếu cần.
4. Kiểm tra lượng từ và thứ tự lượng từ.
5. Phân biệt mệnh đề gốc, mệnh đề đảo và phản đảo.
6. Chọn phương pháp chứng minh phù hợp với cấu trúc kết luận.
7. Biện minh từng phép biến đổi và quy tắc suy luận.
8. Kiểm tra phép chia, căn, bình phương, bất đẳng thức và các trường hợp suy biến.
9. Nếu mệnh đề phổ quát sai, tìm một phản ví dụ thuộc đúng miền.
10. Nếu mệnh đề đúng, đảm bảo chứng minh bao phủ mọi trường hợp trong miền.
11. Tách kết luận về tính đúng đắn khỏi kết luận về hiệu năng hoặc độ chính xác.
12. Nêu rõ mô hình, giả thiết và trường hợp chưa được chứng minh.
13. Kiểm tra xem người đọc có thể tái tạo từng bước mà không phải đoán ý hay không.

## 19. Những lỗi thường gặp

1. **Không nêu miền xác định:** cùng mệnh đề có thể đúng trên số nguyên nhưng sai trên số thực.
2. **Đảo chiều kéo theo:** từ `P⇒Q` tự suy ra `Q⇒P`.
3. **Nhầm điều kiện cần với điều kiện đủ:** một điều kiện có thể cần nhưng chưa đủ để kết luận.
4. **Bỏ giả thiết:** áp dụng định lý khi thiếu tính liên tục, khả nghịch, hữu hạn hoặc điều kiện khác.
5. **Đổi thứ tự lượng từ:** `∀x∃y` không tương đương `∃y∀x`.
6. **Dùng phản ví dụ ngoài miền:** đối tượng không thỏa giả thiết không bác bỏ định lý có điều kiện.
7. **Xem kiểm thử hữu hạn là chứng minh phổ quát:** các ca đã chạy không bao phủ mọi đầu vào vô hạn.
8. **Chia cho biểu thức có thể bằng `0`:** có thể làm mất nghiệm hoặc tạo suy luận không tương đương.
9. **Bình phương không kiểm tra chiều ngược:** có thể sinh nghiệm ngoại lai.
10. **Bỏ qua biên và trường hợp suy biến:** tập rỗng, mảng rỗng, ma trận suy biến hoặc giá trị cực hạn có thể phá giả định.
11. **Kết luận quá mức:** chứng minh một tính chất nhưng diễn giải thành một tính chất mạnh hơn.
12. **Nhầm tính đúng đắn với hiệu năng:** thuật toán đúng chưa chắc nhanh; cận thời gian không chứng minh đầu ra đúng.
13. **Không nêu mô hình tính toán:** cận độ phức tạp chỉ có ý nghĩa dưới mô hình và cách đếm phép toán xác định.
14. **Không nêu giới hạn mô hình:** kết quả trong mô hình lý tưởng không tự động phản ánh mọi yếu tố của hệ thống thực.

## 20. Tự kiểm tra

1. Một lập luận toán học cần nêu những thành phần nào? Mệnh đề, giả thiết, quy tắc suy luận và kết luận.
2. Phủ định của `∀x∈D, P(x)` là gì? `∃x∈D:¬P(x)`.
3. Phủ định của `∃x∈D:P(x)` là gì? `∀x∈D:¬P(x)`.
4. `P⇒Q` có tương đương với `Q⇒P` không? Không; nó tương đương với phản đảo `¬Q⇒¬P`.
5. Muốn chứng minh `P⇔Q` cần làm gì? Chứng minh cả `P⇒Q` và `Q⇒P`.
6. Một phản ví dụ bác bỏ dạng mệnh đề nào? Mệnh đề phổ quát `∀x P(x)`.
7. Muốn chứng minh mệnh đề tồn tại, cách trực tiếp là gì? Xây dựng một đối tượng thỏa tính chất và kiểm tra nó.
8. `∃!x P(x)` có nghĩa gì? Tồn tại đúng một đối tượng thỏa `P`.
9. Điều kiện `∇f(x*)=0` có tự chứng minh `x*` là cực tiểu không? Không; điểm đó có thể là cực đại hoặc điểm yên ngựa.
10. Vì sao không được chia cho `x` trong phương trình `x(x−1)=0` nếu chưa biết `x≠0`? Vì có thể làm mất nghiệm `x=0`.
11. Kiểm thử nhiều đầu vào có chứng minh thuật toán đúng với mọi đầu vào không? Không, trừ khi miền hữu hạn và đã kiểm tra đầy đủ theo cách hợp lệ.
12. Cận dưới `Ω(n log n)` của sắp xếp dựa trên so sánh áp dụng trong mô hình nào? Mô hình thuật toán chỉ khai thác kết quả so sánh giữa các khóa.
13. Chứng minh tính đúng đắn của thuật toán tìm phần tử lớn nhất cần giả thiết đầu vào nào? Mảng không rỗng và phần tử có quan hệ thứ tự phù hợp.
14. Khi chuyển kết luận từ mô hình sang hệ thống thực, cần kiểm tra điều gì? Các giả định nối dữ liệu, môi trường và triển khai với mô hình toán học.

## 21. Bảng kiểm trước khi công bố một kết luận

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Mệnh đề đã chính xác chưa? | Có thể xác định rõ điều kiện đúng/sai |
| Miền đã nêu chưa? | Kiểu đối tượng và phạm vi biến được chỉ rõ |
| Giả thiết có đầy đủ không? | Không bỏ điều kiện của định lý |
| Lượng từ có đúng thứ tự không? | Không tráo đổi `∀` và `∃` |
| Chiều suy luận có hợp lệ không? | Không tự dùng mệnh đề đảo |
| Các phép biến đổi có điều kiện không? | Chia, căn, bình phương và bất đẳng thức đều hợp lệ |
| Trường hợp biên đã xét chưa? | Bao phủ các trường hợp thuộc miền |
| Bằng chứng đúng loại chưa? | Phân biệt chứng minh, kiểm thử và quan sát |
| Kết luận có vượt quá chứng minh không? | Phát biểu đúng mức được bảo đảm |
| Giới hạn đã nêu chưa? | Nêu mô hình, giả thiết và ngoại lệ |

Trình bày lập luận tốt không chỉ giúp người đọc thấy kết luận đúng, mà còn giúp họ biết khi nào có thể sử dụng kết luận đó. Hãy nêu rõ miền và giả thiết, giữ đúng chiều suy luận, biện minh từng bước, kiểm tra phản ví dụ và trường hợp biên, rồi phát biểu giới hạn áp dụng. Khi chuyển từ toán học sang thuật toán hoặc hệ thống thực, cần xác minh rằng các điều kiện của chứng minh vẫn được thỏa mãn.
