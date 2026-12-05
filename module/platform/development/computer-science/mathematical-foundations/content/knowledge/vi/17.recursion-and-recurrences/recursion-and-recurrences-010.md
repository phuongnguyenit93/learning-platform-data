# Truy hồi chia để trị và ý nghĩa của các số hạng

Trong module **Computer Science Mathematical Foundations**, truy hồi là công cụ mô hình hóa một đại lượng dựa trên các trường hợp nhỏ hơn. Với thuật toán chia để trị, ta chia đầu vào thành các bài toán con, giải chúng đệ quy rồi kết hợp kết quả. Một dạng thường gặp là `T(n) = aT(n/b) + f(n)`. Muốn lập và giải đúng truy hồi, cần hiểu mỗi thành phần biểu diễn điều gì, xác định điều kiện dừng, rồi cộng chi phí ở mọi mức của cây đệ quy.

## 1. Vì sao thuật toán chia để trị tạo ra truy hồi?

Chiến lược chia để trị thường có ba bước:

1. **Chia:** tách bài toán kích thước `n` thành một hoặc nhiều bài toán con nhỏ hơn.
2. **Trị:** giải từng bài toán con, thường bằng cách gọi đệ quy cùng thuật toán.
3. **Kết hợp:** dùng kết quả của các bài toán con để tạo kết quả cho bài toán ban đầu.

Chi phí của bước chia và kết hợp, cộng với chi phí của mọi lời gọi đệ quy, tạo nên tổng thời gian chạy. Nếu gọi `T(n)` là thời gian chạy trên đầu vào kích thước `n`, ta có thể biểu diễn tổng chi phí bằng một phương trình truy hồi.

Ví dụ, Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa đã sắp xếp. Nếu mảng có `n` phần tử:

```text
T(n) = 2T(n/2) + Θ(n),  n > 1
T(1) = Θ(1)
```

Hai lời gọi đệ quy xử lý hai nửa, còn công việc trộn cần thời gian tuyến tính theo tổng số phần tử.

## 2. Dạng truy hồi chia để trị cân bằng

Một dạng chuẩn thường dùng là:

```text
T(n) = aT(n/b) + f(n),  n > n₀
T(n) = Θ(1),            n ≤ n₀
```

Trong đó:

- `T(n)` là tổng chi phí để giải bài toán kích thước `n`.
- `a` là số bài toán con được giải đệ quy ở mỗi lời gọi.
- `n/b` là kích thước của mỗi bài toán con; `b > 1` là hệ số thu nhỏ kích thước.
- `f(n)` là chi phí tại lời gọi hiện tại ngoài thời gian dành cho các lời gọi đệ quy, chẳng hạn chia dữ liệu, chọn điểm chia, kết hợp kết quả hoặc sao chép phần tử.
- `n₀` là ngưỡng kích thước đủ nhỏ để thuật toán dừng đệ quy và xử lý trực tiếp.

Thông thường `a` là số nguyên dương, `b` là hằng số lớn hơn `1`, và `f(n)` không âm. Dạng này giả sử các bài toán con có kích thước gần bằng nhau. Khi `n` không chia hết cho `b`, kích thước thực tế có thể là `⌊n/b⌋` hoặc `⌈n/b⌉`; cách làm tròn thường không đổi cấp tiệm cận nếu các bài toán con vẫn cân bằng.

### 2.1. Ý nghĩa riêng của từng thành phần

**`T(n)` — tổng chi phí:** đây là đại lượng cần tìm. Nếu phân tích thời gian chạy, nó có thể là số phép toán hoặc thời gian theo một mô hình chi phí. Nếu phân tích bộ nhớ, cần lập mô hình riêng cho lượng bộ nhớ đang đo.

**`a` — số lời gọi con:** mỗi lời gọi ở một nút tạo ra `a` lời gọi con. Sau hai mức, số nút là `a²`; sau `i` mức, số nút là `aⁱ` nếu cây đầy đủ và không bị dừng sớm.

**`b` — mức thu nhỏ:** kích thước mỗi bài toán con giảm từ `n` xuống `n/b`. Sau `i` mức, kích thước mỗi bài toán con xấp xỉ `n/bⁱ`.

**`f(n)` — công việc tại nút:** đây là phần chi phí không nằm trong các lời gọi đệ quy. Không được nhầm `f(n)` với tổng chi phí của cả thuật toán. Ví dụ trong Merge Sort, `f(n)=Θ(n)` là chi phí trộn tại một lời gọi; tổng thời gian còn phải tính chi phí sắp xếp hai nửa.

**Điều kiện dừng:** truy hồi chỉ có ý nghĩa khi có trường hợp cơ sở. Nếu không có điều kiện dừng, ta chưa mô tả được một thuật toán đệ quy hoàn chỉnh.

## 3. Xây dựng truy hồi từ thuật toán

Để lập truy hồi, hãy xác định đúng phần công việc tại một lời gọi:

1. Chọn đại lượng cần phân tích, thường là thời gian chạy `T(n)`.
2. Đếm số lời gọi đệ quy và ghi kích thước từng bài toán con.
3. Ước lượng công việc còn lại tại lời gọi hiện tại sau khi loại chi phí của các lời gọi con.
4. Cộng các thành phần thành truy hồi.
5. Ghi rõ điều kiện cơ sở và miền giá trị của `n`.

Ví dụ giả sử một thuật toán chia đầu vào thành ba phần bằng nhau, giải cả ba phần và cần `Θ(n)` thao tác để chia, kết hợp:

```text
T(n) = 3T(n/3) + Θ(n)
T(1) = Θ(1)
```

Ở đây `a=3`, `b=3`, `f(n)=Θ(n)`. Nếu thuật toán chỉ giải một trong hai nửa và dùng thời gian hằng số cho phần còn lại, truy hồi có thể là `T(n)=T(n/2)+Θ(1)`, không phải `2T(n/2)+Θ(1)`.

## 4. Cây đệ quy: nhìn truy hồi theo từng mức

Cây đệ quy biểu diễn mỗi lời gọi như một nút:

- Nút gốc là bài toán kích thước `n`.
- Mỗi nút không phải lá sinh ra `a` nút con.
- Nút ở mức `i` xử lý bài toán có kích thước xấp xỉ `n/bⁱ`.
- Chi phí tại mỗi nút ở mức `i` là `f(n/bⁱ)`.

Với cây cân bằng đầy đủ, số nút ở mức `i` là `aⁱ`. Vì vậy tổng chi phí tại mức `i` là:

```text
Cᵢ = aⁱ · f(n/bⁱ)
```

Cây dừng khi kích thước bài toán con giảm đến ngưỡng cơ sở:

```text
n/bᴸ ≈ 1
L ≈ log_b n
```

Do đó chiều cao cây có cấp `Θ(log_b n)`. Nếu mỗi lá có chi phí `Θ(1)` và cây có `aᴸ` lá, chi phí ở các lá là:

```text
aᴸ = a^(log_b n) = n^(log_b a)
```

Tổng thời gian có thể được nhìn như tổng chi phí của các nút trong:

```text
T(n) = Σ (chi phí tại mọi nút ở mọi mức)
```

Chính xác hơn, trong mô hình cân bằng:

```text
T(n) ≈ Σ_{i=0}^{L-1} aⁱ f(n/bⁱ) + Θ(aᴸ)
```

Biểu thức này giải thích vì sao cần xét cả công việc ở mỗi mức lẫn chi phí của các lá.

## 5. Ví dụ 1: tìm kiếm nhị phân

Giả sử mảng đã được sắp xếp. Mỗi bước tìm kiếm nhị phân so sánh với phần tử giữa và chỉ tiếp tục ở một nửa mảng. Số phép so sánh tại bước hiện tại là hằng số:

```text
T(n) = T(n/2) + Θ(1)
T(1) = Θ(1)
```

Ta có `a=1`, `b=2`, `f(n)=Θ(1)`. Ở mỗi mức chỉ có một nút, nên chi phí mỗi mức là `Θ(1)`. Chiều cao cây là `Θ(log n)`, do đó:

```text
T(n) = Θ(log n)
```

Điều này phản ánh việc mỗi phép so sánh loại bỏ khoảng một nửa các phần tử còn có thể chứa giá trị cần tìm.

## 6. Ví dụ 2: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp mỗi nửa và trộn hai kết quả. Truy hồi:

```text
T(n) = 2T(n/2) + Θ(n)
T(1) = Θ(1)
```

Ở mức `i`:

- Có `2ⁱ` bài toán con.
- Mỗi bài toán có kích thước `n/2ⁱ`.
- Công việc trộn tại mỗi bài toán là `Θ(n/2ⁱ)`.

Tổng công việc ở mức đó:

```text
Cᵢ = 2ⁱ · Θ(n/2ⁱ) = Θ(n)
```

Mỗi mức tốn `Θ(n)` và có `Θ(log n)` mức trước khi đến các lá. Các lá có tổng chi phí `Θ(n)`, nên:

```text
T(n) = Θ(n log n)
```

Ở đây chi phí `Θ(n)` không phải chi phí của toàn bộ Merge Sort; đó là chi phí trộn ở một nút có kích thước `n`. Tổng thời gian còn bao gồm mọi mức đệ quy.

## 7. Ví dụ 3: chia để trị với công việc tuyến tính nhỏ hơn

Xét truy hồi:

```text
T(n) = 3T(n/2) + Θ(n)
T(1) = Θ(1)
```

Ta có `a=3`, `b=2`. Số nút ở mức `i` là `3ⁱ`, kích thước mỗi bài toán là `n/2ⁱ`, nên chi phí mức đó:

```text
Cᵢ = 3ⁱ · Θ(n/2ⁱ)
   = Θ(n(3/2)ⁱ)
```

Chi phí mỗi mức tăng theo cấp số nhân vì `3/2 > 1`; các mức sâu hơn chiếm phần lớn tổng chi phí. Số lá có cấp:

```text
n^(log₂ 3)
```

Vì `log₂ 3 > 1`, tổng chi phí có cấp:

```text
T(n) = Θ(n^(log₂ 3))
```

Đây là ví dụ mà số bài toán con tăng nhanh hơn mức giảm kích thước của từng bài toán con.

## 8. Ví dụ 4: công việc tại nút lớn hơn tổng chi phí lá

Xét:

```text
T(n) = 2T(n/2) + Θ(n²)
T(1) = Θ(1)
```

Ở mức `i`, chi phí tổng là:

```text
Cᵢ = 2ⁱ · Θ((n/2ⁱ)²)
   = Θ(n²/2ⁱ)
```

Chi phí mức gốc là `Θ(n²)`, các mức sau giảm một nửa mỗi lần. Tổng của chuỗi hình học này là `Θ(n²)`. Chi phí lá là `Θ(n)`, nhỏ hơn chi phí tại các mức trên. Do đó:

```text
T(n) = Θ(n²)
```

Ví dụ này cho thấy không phải lúc nào lá cũng quyết định tổng chi phí; đôi khi công việc tại gốc hoặc các mức trên chiếm ưu thế.

## 9. Ba đại lượng thường so sánh

Với truy hồi chuẩn `T(n)=aT(n/b)+f(n)`, một đại lượng quan trọng là:

```text
n^(log_b a)
```

Nó biểu diễn cấp tăng trưởng của số lá trong cây đệ quy. Ta thường so sánh `f(n)` với đại lượng này:

| Quan hệ | Trực giác về cây đệ quy | Kết quả thường gặp |
|---|---|---|
| `f(n)` nhỏ hơn `n^(log_b a)` theo một lũy thừa đa thức | Các mức gần lá có tổng chi phí lớn hơn | `T(n)` thường cùng cấp số lá |
| `f(n)` cùng cấp `n^(log_b a)` | Mỗi mức có tổng chi phí gần tương đương | Có thêm hệ số `log n` |
| `f(n)` lớn hơn `n^(log_b a)` theo một lũy thừa đa thức | Các mức trên, đặc biệt gần gốc, chiếm ưu thế | `T(n)` thường cùng cấp `f(n)` nếu điều kiện đều đặn phù hợp |

Đây là trực giác dẫn đến định lý Master. Không nên áp dụng bảng chỉ bằng cách nhìn số mũ; cần kiểm tra điều kiện của định lý, đặc biệt trong trường hợp `f(n)` lớn hơn.

## 10. Định lý Master và cách dùng đúng

Với truy hồi chuẩn:

```text
T(n) = aT(n/b) + f(n)
```

trong đó `a ≥ 1`, `b > 1`, ta so sánh `f(n)` với `n^(log_b a)`. Một phiên bản phổ biến của định lý Master có ba trường hợp:

**Trường hợp 1 — công việc tại nút nhỏ hơn:** nếu tồn tại `ε > 0` sao cho:

```text
f(n) = O(n^(log_b a - ε))
```

thì:

```text
T(n) = Θ(n^(log_b a))
```

**Trường hợp 2 — cùng cấp:** nếu:

```text
f(n) = Θ(n^(log_b a) log^k n), với k ≥ 0
```

thì:

```text
T(n) = Θ(n^(log_b a) log^(k+1) n)
```

**Trường hợp 3 — công việc tại nút lớn hơn:** nếu tồn tại `ε > 0` sao cho:

```text
f(n) = Ω(n^(log_b a + ε))
```

và điều kiện đều đặn `a f(n/b) ≤ c f(n)` đúng với một hằng số `c < 1` và `n` đủ lớn, thì:

```text
T(n) = Θ(f(n))
```

Đây là dạng định lý Master thường dùng trong các bài toán cơ bản. Các phiên bản tổng quát hơn xử lý thêm hàm `f`, kích thước bài toán con hoặc trường hợp biên phức tạp.

Ví dụ với Merge Sort, `a=2`, `b=2`, nên `n^(log₂2)=n`; `f(n)=Θ(n)`. Ta ở trường hợp 2 với `k=0`, suy ra `T(n)=Θ(n log n)`.

## 11. Khi các bài toán con không bằng nhau

Không phải thuật toán chia để trị nào cũng tạo ra `a` bài toán con cùng kích thước `n/b`. Một dạng tổng quát hơn là:

```text
T(n) = T(n₁) + T(n₂) + ... + T(nₐ) + f(n)
```

trong đó `n₁ + ... + nₐ` có thể xấp xỉ `n`, nhưng kích thước từng bài toán con không nhất thiết bằng nhau.

Ví dụ Quick Sort:

```text
T(n) = T(k) + T(n-k-1) + Θ(n)
```

`k` là số phần tử nhỏ hơn pivot trong phân hoạch. Nếu pivot chia gần giữa, cây thường cân bằng; nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một nhánh có kích thước gần `n` và nhánh kia gần `0`. Vì vậy thời gian chạy phụ thuộc vào cách chọn pivot và dạng đầu vào:

- Trường hợp phân hoạch cân bằng lặp lại: `Θ(n log n)`.
- Trường hợp phân hoạch lệch cực đại ở mọi bước: `Θ(n²)`.

Không thể thay truy hồi này bằng `2T(n/2)+Θ(n)` trong mọi trường hợp. Phải mô tả kích thước các bài toán con đúng với thuật toán.

## 12. Làm tròn kích thước và trường hợp cơ sở

Trong cài đặt, `n/b` có thể không phải số nguyên. Ví dụ chia mảng thành hai phần có kích thước `⌊n/2⌋` và `⌈n/2⌉`. Khi đó truy hồi sát thực tế hơn là:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + f(n)
```

Đối với nhiều phân tích tiệm cận, chênh lệch tối đa một phần tử không làm thay đổi cấp tăng trưởng. Tuy vậy, điều kiện cơ sở vẫn phải đủ rõ để truy hồi xác định được giá trị cho mọi kích thước đầu vào hợp lệ.

Nếu thuật toán dừng khi `n ≤ n₀` thay vì chỉ khi `n=1`, số mức cây là xấp xỉ `log_b(n/n₀)`. Vì `n₀` là hằng số, chiều cao vẫn có cấp `Θ(log n)`.

## 13. Phân biệt thời gian chạy và bộ nhớ

Một truy hồi có thể mô tả nhiều loại chi phí, nhưng không được dùng lẫn chúng.

**Thời gian chạy:** `T(n)` thường cộng chi phí của mọi lời gọi con và công việc tại nút hiện tại.

**Bộ nhớ phụ trợ:** nếu các lời gọi con chạy tuần tự và giải phóng bộ nhớ sau khi trả về, bộ nhớ đỉnh có thể là chi phí của một nhánh cộng với vùng nhớ hiện tại, thay vì tổng bộ nhớ của mọi nhánh. Nếu các lời gọi chạy song song, nhu cầu bộ nhớ đồng thời có thể khác.

Ví dụ Merge Sort cần `Θ(n)` bộ nhớ phụ trợ để lưu dữ liệu khi trộn, dù độ sâu ngăn xếp đệ quy là `Θ(log n)`. Chỉ nói “cây có `n` lá” không đủ để kết luận bộ nhớ phụ trợ là `Θ(n)` hay `Θ(log n)`; cần xét cách cài đặt và thời điểm giải phóng bộ nhớ.

## 14. Từ cây đệ quy đến tổng chi phí

Có thể giải một truy hồi bằng cách viết tổng chi phí từng mức:

```text
T(n) = chi phí mức 0
     + chi phí mức 1
     + ...
     + chi phí mức cuối
     + chi phí các lá
```

Với dạng chuẩn cân bằng, tổng mức là:

```text
Σ_{i=0}^{L-1} aⁱ f(n/bⁱ)
```

và số lá có cấp `aᴸ = Θ(n^(log_b a))` khi kích thước cơ sở là hằng số.

Để đánh giá tổng, hãy nhận diện xem chi phí mỗi mức:

- Không đổi hoặc gần không đổi, khiến số mức tạo ra hệ số `log n`.
- Tăng theo cấp số nhân, khiến các mức sâu hơn chiếm ưu thế.
- Giảm theo cấp số nhân, khiến các mức đầu chiếm ưu thế.

Đây là cách giải thích định lý Master từ cây đệ quy và thường giúp kiểm tra kết quả thay vì chỉ ghi nhớ công thức.

## 15. Những lỗi thường gặp

1. **Nhầm `a` với `b`:** `a` là số bài toán con; `b` là hệ số thu nhỏ kích thước.
2. **Coi `f(n)` là tổng thời gian:** `f(n)` chỉ là công việc tại lời gọi hiện tại ngoài các lời gọi con.
3. **Bỏ qua điều kiện cơ sở:** không có trường hợp dừng thì truy hồi chưa mô tả đầy đủ quá trình.
4. **Đếm sai số bài toán con:** nếu thuật toán chỉ gọi đệ quy trên một nửa, không được ghi `2T(n/2)`.
5. **Giả định mọi bài toán con bằng nhau:** Quick Sort có thể tạo hai phần rất lệch.
6. **Cộng chi phí lá sai:** số lá phụ thuộc số nhánh và chiều cao cây; trong dạng chuẩn là `a^(log_b n)`.
7. **Dùng định lý Master ngoài điều kiện:** truy hồi có kích thước không đều hoặc hệ số phụ thuộc `n` không nhất thiết thuộc dạng chuẩn.
8. **Nhầm thời gian với bộ nhớ:** tổng công việc của mọi lời gọi không đồng nghĩa với lượng bộ nhớ cần cùng lúc.
9. **Bỏ qua làm tròn:** kích thước mảng thường dùng `floor` và `ceiling`; cần xác định đúng miền đầu vào.
10. **Kết luận chỉ từ một mức:** phải cộng chi phí mọi mức và lá, không chỉ xem chi phí tại gốc.

## 16. Quy trình phân tích một truy hồi chia để trị

1. Xác định đại lượng cần phân tích: thời gian, số phép so sánh hay bộ nhớ.
2. Xác định kích thước đầu vào `n` và trường hợp cơ sở.
3. Đếm số lời gọi con `a` và kích thước của từng lời gọi.
4. Tách chi phí tại nút hiện tại thành `f(n)`.
5. Viết truy hồi cùng miền `n` mà nó áp dụng.
6. Nếu bài toán con cân bằng, xây cây đệ quy và xác định chiều cao.
7. Tính số nút và chi phí ở từng mức.
8. Cộng chi phí các mức và lá; hoặc dùng định lý Master sau khi kiểm tra điều kiện.
9. Nếu bài toán con không bằng nhau, phân tích các kích thước riêng hoặc các trường hợp tốt/xấu/trung bình.
10. Kiểm tra kết quả có phù hợp với cấu trúc thuật toán và mô hình chi phí ban đầu không.

## 17. Tự kiểm tra

1. Trong `T(n)=aT(n/b)+f(n)`, `a` biểu diễn điều gì? Đáp án: số bài toán con được gọi đệ quy ở mỗi nút.
2. `b` biểu diễn điều gì? Đáp án: hệ số thu nhỏ kích thước; mỗi bài toán con có kích thước khoảng `n/b`.
3. `f(n)` gồm những chi phí nào? Đáp án: công việc tại lời gọi hiện tại ngoài thời gian giải các bài toán con.
4. Vì sao cần điều kiện cơ sở? Để quá trình đệ quy dừng và xác định giá trị truy hồi ở kích thước nhỏ.
5. Truy hồi của tìm kiếm nhị phân là gì? Đáp án: `T(n)=T(n/2)+Θ(1)` với trường hợp cơ sở hằng.
6. Truy hồi Merge Sort là gì? Đáp án: `T(n)=2T(n/2)+Θ(n)`.
7. Trong Merge Sort, vì sao mỗi mức tốn `Θ(n)`? Vì có `2ⁱ` bài toán kích thước `n/2ⁱ`, mỗi bài toán tốn `Θ(n/2ⁱ)` để trộn.
8. Số lá trong cây chuẩn có cấp nào? Đáp án: `n^(log_b a)` khi kích thước lá là hằng số.
9. Vì sao không luôn dùng `2T(n/2)` cho Quick Sort? Vì hai phần sau phân hoạch có thể có kích thước rất khác nhau.
10. Thời gian chạy `Θ(n log n)` có đồng nghĩa bộ nhớ phụ trợ `Θ(n log n)` không? Không; thời gian và bộ nhớ là hai đại lượng khác nhau, cần phân tích riêng.

Truy hồi chia để trị ghi lại cấu trúc của thuật toán: `a` cho biết có bao nhiêu lời gọi con, `b` cho biết mỗi bài toán nhỏ đi bao nhiêu, `f(n)` là công việc tại nút và điều kiện cơ sở cho biết quá trình dừng ở đâu. Khi hiểu đúng ý nghĩa từng số hạng, ta có thể dựng cây đệ quy, cộng chi phí theo mức và chọn phương pháp giải phù hợp.
