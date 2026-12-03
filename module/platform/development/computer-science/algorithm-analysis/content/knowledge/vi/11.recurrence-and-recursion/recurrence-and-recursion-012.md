# Kiểm tra tiến triển và tính dừng trước khi phân tích thời gian

Một thuật toán đệ quy có thể được viết thành một hệ thức như `T(n) = T(n-1) + Θ(1)`, còn một vòng lặp có thể trông như đang tiến gần đến điều kiện dừng. Nhưng trước khi giải truy hồi hoặc đếm số lượt lặp, ta cần xác nhận chương trình thực sự kết thúc với mọi đầu vào hợp lệ. Nếu một nhánh có thể gọi lại chính nó mãi mãi hoặc một vòng lặp có thể chạy vô hạn, thời gian chạy không phải là một hàm hữu hạn như mô hình ta định phân tích.

Để chứng minh tính dừng, ta thường tìm một đại lượng đo trạng thái chương trình, gọi là **hàm đo** hoặc **biến thể** (ranking function/loop variant). Đại lượng này phải nằm trong một tập có thứ tự tốt và giảm nghiêm ngặt sau mỗi bước lặp hoặc mỗi lời gọi đệ quy. Cách lập luận đó biến trực giác “thuật toán đang tiến triển” thành chứng minh rằng không thể có một chuỗi thực thi vô hạn.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi mô tả tổng công việc của lời gọi đệ quy, còn chứng minh tính dừng xác nhận rằng các lời gọi cuối cùng đi đến trường hợp cơ sở. Bài này trình bày cách kiểm tra tiến triển, xây dựng biến thể, xử lý trạng thái nhiều thành phần, và xác định khi nào có thể chuyển sang phân tích thời gian.

## 1. Tiến triển không tự động có nghĩa là kết thúc

Một vòng lặp có thể thay đổi trạng thái ở mỗi lượt nhưng vẫn không bao giờ dừng. Ví dụ:

```python
n = 1
while n > 0:
    n += 1
```

Biến `n` thay đổi sau mỗi lượt, nhưng nó tăng mãi và điều kiện `n > 0` luôn đúng. Vì vậy, chỉ nói “mỗi lượt có tiến triển” là chưa đủ. Ta cần chỉ ra một đại lượng liên hệ trực tiếp với khả năng tiếp tục chạy và chứng minh đại lượng đó tiến về một trạng thái kết thúc.

Một ví dụ khác cho thấy giảm số học cũng chưa đủ nếu miền giá trị không được kiểm soát:

```python
n = 1
while n != 0:
    n -= 2
```

Giá trị lần lượt là `1, -1, -3, -5, ...`; nó giảm mãi nhưng không đạt 0. Nếu dùng điều kiện `n != 0`, thuật toán không kết thúc. Một chứng minh dừng cần đồng thời xác định miền của biến đo và điều kiện dừng.

## 2. Hàm đo và tập có thứ tự tốt

Một hàm đo ánh xạ mỗi trạng thái đang thực thi sang một đại lượng trong một tập có quan hệ thứ tự. Ta thường dùng số nguyên không âm:

\[
V : \text{State} \rightarrow \mathbb{N}.
\]

Để chứng minh một vòng lặp kết thúc, ta cần ba điều:

1. **Không âm:** tại mọi đầu vòng lặp còn tiếp tục, `V(state) ≥ 0`.
2. **Giảm nghiêm ngặt:** nếu vòng lặp thực hiện thêm một lượt, giá trị mới thỏa `V' < V`.
3. **Miền có thứ tự tốt:** không tồn tại chuỗi vô hạn các số nguyên không âm giảm nghiêm ngặt.

Vì mỗi số nguyên không âm chỉ có hữu hạn số nguyên nhỏ hơn nó, một chuỗi bắt đầu từ `V₀` và giảm ít nhất 1 sau mỗi lượt có tối đa `V₀` lượt. Do đó vòng lặp phải dừng.

Điều kiện thứ ba rất quan trọng. Một đại lượng thực dương có thể giảm nghiêm ngặt mãi mà không chạm 0, ví dụ `1, 1/2, 1/4, 1/8, ...`. Vì vậy, “bị chặn dưới” trong tập số thực không đủ để chứng minh kết thúc. Ta cần một miền có thứ tự tốt, chẳng hạn `ℕ`, hoặc một quan hệ thứ tự tốt khác.

## 3. Chứng minh dừng cho vòng lặp giảm một biến

Xét thuật toán chia đôi một số nguyên dương cho đến khi nó không còn lớn hơn 1:

```python
def reduce_by_half(n):
    while n > 1:
        n //= 2
    return n
```

Chọn hàm đo `V(n) = n`. Khi vào thân vòng lặp, điều kiện cho biết `n > 1`, do đó `V` là số nguyên dương. Sau một lượt:

\[
V' = \left\lfloor\frac{n}{2}\right\rfloor < n = V.
\]

Giá trị mới vẫn là số nguyên không âm. Vì `V` giảm nghiêm ngặt trong tập số nguyên không âm, vòng lặp phải dừng. Khi dừng, `n ≤ 1`.

Ta còn có thể suy ra số lượt lặp. Sau `j` lượt:

\[
n_j = \left\lfloor\frac{n_0}{2^j}\right\rfloor.
\]

Vòng lặp dừng khi `n_j ≤ 1`, nên số lượt là `Θ(log n₀)` với `n₀` là giá trị ban đầu. Ở đây, cùng một hàm đo vừa chứng minh dừng vừa cho một cận trên về số lượt. Tuy nhiên, trong các thuật toán phức tạp hơn, hàm đo chỉ có thể cho cận độ sâu hoặc số lượt, còn tổng thời gian vẫn cần phân tích riêng.

## 4. Chứng minh dừng cho tìm kiếm nhị phân

Tìm kiếm nhị phân lặp duy trì một đoạn ứng viên `[left, right]`. Mỗi lần so sánh với phần tử giữa, thuật toán loại bỏ ít nhất một nửa đoạn.

```python
def binary_search(values, target):
    left, right = 0, len(values) - 1

    while left <= right:
        mid = (left + right) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1
```

Chọn hàm đo là độ dài đoạn còn có thể tìm:

\[
V = right - left + 1.
\]

Ở đầu mỗi lượt, điều kiện `left ≤ right` bảo đảm `V ≥ 1`. Nếu `values[mid] < target`, cập nhật `left = mid + 1`; đoạn mới bỏ đi ít nhất vị trí `mid`, nên độ dài giảm. Nếu `values[mid] > target`, cập nhật `right = mid - 1`; đoạn mới cũng bỏ đi ít nhất vị trí `mid`, nên độ dài giảm. Nếu hai giá trị bằng nhau, hàm trả về ngay.

Vì `V` là số nguyên không âm khi vòng lặp tiếp tục và giảm nghiêm ngặt sau mỗi lượt không trả về, vòng lặp kết thúc. Khi điều kiện sai, `left > right`, tức đoạn ứng viên rỗng. Số lượt lặp là `O(log n)` vì độ dài đoạn bị giảm ít nhất theo tỷ lệ một nửa ở mỗi lượt.

Chứng minh này giả định mảng đã được sắp xếp để việc loại bỏ một nửa vẫn giữ được đáp án nếu nó tồn tại. Tính dừng và tính đúng đắn là hai nghĩa vụ khác nhau: hàm đo chứng minh vòng lặp kết thúc; lập luận về thứ tự mảng chứng minh kết quả trả về đúng.

## 5. Chứng minh dừng cho đệ quy bằng kích thước bài toán

Với đệ quy, ta áp dụng ý tưởng tương tự cho mỗi cạnh trong cây lời gọi. Nếu mỗi lời gọi không ở trường hợp cơ sở chỉ tạo ra các lời gọi con có hàm đo nhỏ hơn nghiêm ngặt, thì không thể có một đường lời gọi vô hạn.

Ví dụ thuật toán tính ước chung lớn nhất:

```python
def gcd(a, b):
    if b == 0:
        return a
    return gcd(b, a % b)
```

Giả sử `a ≥ 0`, `b ≥ 0`. Nếu `b = 0`, hàm dừng. Nếu `b > 0`, phép chia lấy dư bảo đảm:

\[
0 \le a \bmod b < b.
\]

Lời gọi tiếp theo là `gcd(b, a % b)`. Chọn hàm đo là đối số thứ hai `V(a,b)=b`. Ở mọi lời gọi chưa phải trường hợp cơ sở, `b` là số nguyên dương và đối số thứ hai mới nhỏ hơn nghiêm ngặt. Vì vậy, sau hữu hạn lời gọi, đối số thứ hai phải bằng 0 và thuật toán kết thúc.

Ta có thể phân tích số bước của thuật toán Euclid sau khi đã chứng minh dừng. Mỗi hai bước, số dư giảm ít nhất theo một tỷ lệ cố định (có thể lập luận qua các số Fibonacci liên tiếp), từ đó suy ra số bước là `O(log(min(a,b)+1))` với `a,b` không âm và không đồng thời bằng 0. Điều quan trọng ở đây là chứng minh giảm của số dư trước; sau đó mới dùng quy luật giảm để có cận thời gian.

## 6. Khi một biến không đủ: thứ tự từ điển

Một số thuật toán có nhiều biến trạng thái và một biến có thể tăng khi biến khác giảm. Khi đó, ta có thể dùng một bộ giá trị theo thứ tự từ điển (lexicographic order).

Xét vòng lặp với hai biến nguyên không âm `i` và `j`, cùng một hằng số `M ≥ 0`:

```text
while i > 0 or j > 0:
    if j > 0:
        j = j - 1
    else:
        i = i - 1
        j = M
```

Trong nhánh đầu, `i` không đổi và `j` giảm 1. Trong nhánh thứ hai, `j` được đặt lại thành `M`, có thể tăng; nhưng `i` giảm 1. Ta chọn hàm đo là cặp `(i,j)` và so sánh từ điển:

\[
(i_1,j_1) >_{lex} (i_2,j_2)
\]

nếu `i₁ > i₂`, hoặc `i₁ = i₂` và `j₁ > j₂`.

Ở nhánh đầu, cặp `(i,j-1)` nhỏ hơn `(i,j)`. Ở nhánh thứ hai, cặp mới `(i-1,M)` cũng nhỏ hơn `(i,0)` vì thành phần thứ nhất đã giảm. Tập `ℕ × ℕ` với thứ tự từ điển là có thứ tự tốt, nên không tồn tại chuỗi vô hạn giảm theo quan hệ này. Vòng lặp kết thúc khi `i = 0` và `j = 0`.

Kỹ thuật này hữu ích cho thuật toán có nhiều giai đoạn, vòng lặp lồng nhau, hoặc truy hồi mà một tham số được đặt lại khi tham số khác giảm. Có thể mở rộng sang bộ hữu hạn `(x₁,x₂,...,x_k)` trên các số nguyên không âm.

## 7. Tiến triển trong cây đệ quy

Với một thủ tục đệ quy, ta thường chọn hàm đo là kích thước bài toán hoặc một đại lượng cấu trúc khác. Ví dụ:

| Thuật toán | Hàm đo phù hợp | Vì sao giảm? |
|---|---|---|
| Tính tổng đệ quy `sum(n-1)` | `n` | Mỗi lời gọi giảm kích thước 1 |
| Tìm kiếm nhị phân đệ quy | Độ dài đoạn tìm kiếm | Mỗi lời gọi chỉ nhận một nửa đoạn |
| Euclid | Đối số thứ hai `b` | Số dư nhỏ hơn số chia |
| Duyệt cây con | Số nút trong cây con chưa xử lý | Lời gọi con nhận cây con nhỏ hơn |
| Đệ quy trên nhiều tham số | Bộ tham số theo thứ tự từ điển hoặc một hàm đo tổng hợp | Ít nhất một thành phần ưu tiên giảm và các thành phần trước nó không tăng |

Nếu mỗi lời gọi không ở cơ sở có số lượng lời gọi con hữu hạn và mọi lời gọi con đều có hàm đo nhỏ hơn, độ sâu của cây lời gọi bị chặn khi hàm đo thuộc `ℕ`. Vì mỗi nút chỉ sinh hữu hạn nút con, cây lời gọi có tổng số nút hữu hạn. Khi đó thuật toán kết thúc.

Lưu ý: nếu một lời gọi có thể sinh vô hạn lời gọi con ngay trong một bước, chỉ chứng minh không có đường đi vô hạn chưa đủ để kết luận tổng số nút hữu hạn. Các chương trình đệ quy thông thường tạo hữu hạn lời gọi con mỗi lần, nhưng giả định này nên được nêu khi lập luận tổng quát.

## 8. Tính dừng, tính đúng đắn và thời gian chạy

Ba câu hỏi sau liên quan nhưng khác nhau:

| Câu hỏi | Điều cần chứng minh |
|---|---|
| Tính dừng (termination) | Mọi lần thực thi hợp lệ kết thúc sau hữu hạn bước |
| Tính đúng đắn từng phần (partial correctness) | Nếu chương trình kết thúc, kết quả thỏa đặc tả |
| Tính đúng đắn toàn phần (total correctness) | Chương trình kết thúc và kết quả thỏa đặc tả |

Một chương trình có thể dừng nhưng trả kết quả sai. Nó cũng có thể có một lập luận đúng về kết quả nếu kết thúc, nhưng một số lần thực thi không bao giờ kết thúc. Chứng minh toàn phần cần cả tính đúng đắn và tính dừng.

Hệ thức truy hồi như:

\[
T(n) = 2T(n/2) + \Theta(n)
\]

mô tả chi phí nếu các lời gọi con thực sự kết thúc và chi phí cục bộ hữu hạn. Trước khi giải truy hồi, cần xác định trường hợp cơ sở và chứng minh kích thước lời gọi giảm đến cơ sở. Nếu không, phương trình có thể chỉ là một mô tả hình thức mà chưa đại diện cho thời gian chạy hữu hạn của chương trình.

## 9. Hàm đo giúp gì cho cận thời gian?

Nếu hàm đo là số nguyên không âm và giảm ít nhất 1 mỗi lượt, giá trị ban đầu `V₀` cho cận trên số lượt:

\[
\text{Số lượt} \le V_0.
\]

Nếu mỗi lượt tốn không quá `c` thao tác, thời gian vòng lặp là `O(cV₀)`, hay `O(V₀)` khi `c` là hằng số. Nếu chi phí mỗi lượt thay đổi theo trạng thái, ta cần cộng chi phí của từng lượt thay vì chỉ nhân với số lượt.

Đối với đệ quy, hàm đo có thể chặn độ sâu tối đa của cây lời gọi. Nhưng độ sâu không đồng nghĩa tổng số lời gọi. Ví dụ, cây nhị phân có độ sâu `d` có thể có tới `2^{d+1}-1` nút. Vì vậy:

- Hàm đo giảm theo mỗi cạnh cho biết đường đi đệ quy dài nhất có hữu hạn hay không.
- Số lời gọi con trên mỗi nút và chi phí cục bộ quyết định tổng công việc.
- Hệ thức truy hồi hoặc cây đệ quy được dùng để tính tổng thời gian sau khi đã xác nhận dừng.

## 10. Trường hợp thuật toán ngẫu nhiên

Với thuật toán tất định, hàm đo thường phải giảm trong mọi bước thực thi. Với thuật toán ngẫu nhiên, một bước có thể làm hàm đo tăng, dù kỳ vọng giảm. Khi đó, chứng minh dừng cần công cụ xác suất và phải nói rõ mục tiêu:

- **Dừng gần chắc chắn (almost sure):** xác suất thuật toán không bao giờ kết thúc bằng 0.
- **Thời gian dừng kỳ vọng hữu hạn:** kỳ vọng số bước trước khi dừng là hữu hạn.

Hai phát biểu này không đồng nghĩa. Một thuật toán có thể dừng với xác suất 1 nhưng vẫn có thời gian dừng kỳ vọng vô hạn. Không nên dùng một hàm đo tất định giảm nghiêm ngặt nếu một số bước ngẫu nhiên có thể làm nó tăng; khi đó cần lập luận xác suất phù hợp.

## 11. Những lỗi thường gặp khi chứng minh tính dừng

**Chỉ nói biến thay đổi.** Biến thay đổi có thể tăng, dao động hoặc đi xa điều kiện dừng. Cần chỉ ra một hàm đo giảm theo thứ tự có thứ tự tốt.

**Chỉ nói hàm đo bị chặn dưới.** Dãy số thực dương có thể giảm vô hạn mà không đạt cận dưới. Cần dùng miền rời rạc có thứ tự tốt như số nguyên không âm hoặc một quan hệ thứ tự tốt khác.

**Không chứng minh hàm đo không âm.** Nếu giá trị có thể đi xuống dưới 0, lập luận “giảm nghiêm ngặt nên phải dừng” không còn đúng.

**Hàm đo chỉ giảm sau vài lượt.** Nếu có những bước không giảm, cần chứng minh một khối hữu hạn bước luôn tạo ra mức giảm, hoặc dùng một biến thể phù hợp hơn. Không thể mặc định điều đó từ một số ví dụ.

**Chỉ kiểm tra một nhánh đệ quy.** Nếu lời gọi tạo nhiều nhánh, phải bảo đảm mọi lời gọi con đều giảm theo hàm đo hoặc mọi nhánh đều đi đến cơ sở.

**Nhầm độ sâu với tổng số lời gọi.** Cận độ sâu chứng minh không có đường đệ quy vô hạn, nhưng chưa đủ để kết luận tổng thời gian là tuyến tính.

**Bỏ qua đầu vào không hợp lệ.** Hàm đo có thể giảm với đầu vào dương nhưng không giảm hoặc không xác định với đầu vào âm, rỗng hay sai định dạng. Miền đầu vào phải được nêu rõ.

## 12. Quy trình kiểm tra trước khi phân tích thời gian

Khi xem xét một vòng lặp hoặc thuật toán đệ quy, hãy thực hiện các bước:

1. **Xác định miền đầu vào:** ghi rõ các biến kích thước là số nguyên không âm, số thực, tập hữu hạn hay cấu trúc nào.
2. **Xác định điều kiện dừng:** chỉ ra trạng thái mà vòng lặp kết thúc hoặc hàm trả về không gọi đệ quy nữa.
3. **Chọn hàm đo:** dùng kích thước còn lại, độ dài đoạn, số phần tử chưa xử lý, số dư hoặc bộ tham số có thứ tự.
4. **Chứng minh miền giá trị:** xác nhận hàm đo thuộc tập có thứ tự tốt và nằm trong miền hợp lệ ở mọi trạng thái đang chạy.
5. **Chứng minh giảm:** kiểm tra từng nhánh điều khiển hoặc từng loại lời gọi con; không bỏ qua nhánh biên.
6. **Kết luận tính dừng:** dùng tính chất không có chuỗi giảm vô hạn để kết luận mọi thực thi hợp lệ kết thúc.
7. **Kiểm tra tính đúng đắn:** kết hợp bất biến hoặc lập luận về kết quả để chứng minh đầu ra đúng.
8. **Lập mô hình thời gian:** sau khi xác nhận thuật toán kết thúc, đếm chi phí cục bộ, số lời gọi và kích thước bài toán con; sau đó giải truy hồi.

Chứng minh tiến triển và tính dừng là bước nền tảng trước khi phân tích thời gian. Một hàm đo phù hợp cho biết thuật toán không thể tiếp tục mãi; cách nó giảm còn có thể cung cấp cận số lượt hoặc độ sâu. Sau đó, ta mới dùng hệ thức truy hồi để tính tổng công việc và đánh giá độ phức tạp của thuật toán.
