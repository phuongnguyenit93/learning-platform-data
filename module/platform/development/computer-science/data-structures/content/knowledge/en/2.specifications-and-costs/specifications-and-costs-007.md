# Trường hợp tốt nhất, xấu nhất, trung bình và chi phí kỳ vọng

Một thuật toán có thể rất nhanh ở đầu vào này nhưng chậm ở đầu vào khác. Ngay cả với **cùng một đầu vào**, thuật toán có sử dụng yếu tố ngẫu nhiên cũng có thể thực hiện số bước khác nhau giữa các lần chạy. Vì thế, phát biểu “thuật toán có độ phức tạp `O(n)`” chỉ thực sự hữu ích khi ta biết **đang đo tài nguyên nào, trong điều kiện nào và với loại bảo đảm nào**.

Bài học thuộc chương **Đặc tả và chi phí** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; học cách xác định **bất biến**, phân tích **thời gian và bộ nhớ**, rồi chọn cấu trúc dữ liệu phù hợp với bài toán. Ở đây, ta tập trung vào bốn cách nhìn chi phí: **trường hợp tốt nhất**, **trường hợp xấu nhất**, **trường hợp trung bình** và **chi phí kỳ vọng**; đồng thời phân biệt chúng với **chi phí khấu hao**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định rõ kích thước đầu vào, phép toán cơ sở và tài nguyên đang phân tích.
2. Phát biểu chính xác chi phí tốt nhất, xấu nhất, trung bình và kỳ vọng bằng lời và bằng ký hiệu.
3. Giải thích vì sao **trường hợp trung bình phải có giả định về phân phối đầu vào**.
4. Phân biệt ngẫu nhiên do **đầu vào** và ngẫu nhiên do **thuật toán**.
5. Không nhầm lẫn **trung bình/kỳ vọng** với **khấu hao** khi phân tích bảng băm, heap hoặc mảng động.
6. Chọn loại bảo đảm phù hợp với yêu cầu về thời gian phản hồi và bộ nhớ của hệ thống.

## 2. Trước khi xét “trường hợp”, phải đặc tả cách đo

Thông thường, ký hiệu `n` biểu thị kích thước đầu vào: số phần tử mảng, số khóa trong bảng băm, số nút trong cây, v.v. Với đồ thị, chỉ một tham số có thể không đủ, nên thường dùng **`V` là số đỉnh** và **`E` là số cạnh**.

Ta cũng phải chọn **mô hình chi phí**. Có thể đếm số phép so sánh, số lần truy cập phần tử, số thao tác thêm/xóa, số phép băm, hoặc số bước cơ bản trên máy tính. Ví dụ, tìm tuyến tính trong mảng thường được phân tích bằng số phép so sánh khóa; BFS trên đồ thị thường được phân tích bằng số đỉnh và cạnh được xử lý.

Khi nói một thao tác có chi phí hằng số, ta đang dùng một giả định nhất định. Nếu khóa là một chuỗi rất dài, tính mã băm và so sánh hai khóa có thể tốn thời gian theo **độ dài khóa**, chứ không mặc nhiên là `O(1)`. Nếu dữ liệu nằm trên đĩa hoặc truyền qua mạng, chi phí truy cập cũng khác mô hình bộ nhớ trong RAM.

Đối với thời gian, ký hiệu `T(x)` là số đơn vị công việc cần để xử lý đầu vào cụ thể `x`. Khi thuật toán có ngẫu nhiên nội bộ, có thể viết `T(x, r)`, trong đó `r` biểu thị các quyết định ngẫu nhiên được chọn trong lần chạy đó.

| Nội dung phải làm rõ | Ví dụ |
|---|---|
| Kích thước `n` được hiểu là gì? | Số phần tử trong mảng cần tìm |
| Đầu vào hợp lệ có điều kiện gì? | Mảng đã sắp xếp hay chưa; có cho phép khóa trùng? |
| Đơn vị chi phí là gì? | Số lần so sánh khóa với giá trị cần tìm |
| Nguồn ngẫu nhiên nào được xét? | Phân phối của truy vấn; hoặc lựa chọn pivot ngẫu nhiên |
| Đang bảo đảm điều gì? | Tối đa bao nhiêu bước; trung bình bao nhiêu bước; số bộ nhớ phụ tối đa |

**Big-O không đồng nghĩa với trường hợp xấu nhất.** Ký hiệu `O(f(n))` nêu **giới hạn trên tiệm cận** của một hàm chi phí: từ một `n` đủ lớn, hàm không vượt quá hằng số nhân với `f(n)`. Ký hiệu `Θ(f(n))` nêu giới hạn **chặt** (cả trên lẫn dưới cùng bậc); `Ω(f(n))` nêu giới hạn dưới tiệm cận. Ta có thể nói “**trường hợp tốt nhất** là `Θ(1)`” hay “**chi phí kỳ vọng** là `O(n)`”; ký hiệu tiệm cận và loại trường hợp là **hai trục mô tả độc lập**.

## 3. Bốn cách nhìn chi phí

### 3.1. Trường hợp tốt nhất — best case

Đây là chi phí **nhỏ nhất** trong tập đầu vào hợp lệ có cùng kích thước. Với thuật toán xác định, đặt `Iₙ` là tập các đầu vào kích thước `n`:

\[
B(n)=\min_{x\in I_n} T(x).
\]

Ví dụ, tìm tuyến tính gặp phần tử cần tìm ngay tại vị trí đầu tiên chỉ mất **một phép so sánh**: best case `Θ(1)`. Đó là một khả năng, **không phải lời hứa** rằng mọi truy vấn đều nhanh. Một đầu vào “may mắn” cũng có thể hiếm gặp trong thực tế.

### 3.2. Trường hợp xấu nhất — worst case

Đây là chi phí **lớn nhất** trong những đầu vào hợp lệ có cùng kích thước:

\[
W(n)=\max_{x\in I_n} T(x).
\]

Với tìm tuyến tính, nếu giá trị nằm cuối mảng hoặc không tồn tại, ta có thể phải so sánh cả `n` phần tử: worst case `Θ(n)`. Đây là loại bảo đảm hữu ích khi cần đặt **giới hạn trên** cho khối lượng công việc.

Tuy nhiên, worst case không cho biết đầu vào xấu xuất hiện thường xuyên đến đâu. Hai thuật toán cùng worst case `O(n²)` có thể có hành vi rất khác ở dữ liệu thông thường.

### 3.3. Trường hợp trung bình — average case

Đây là **trung bình chi phí theo một phân phối xác suất của đầu vào**. Nếu `Dₙ` là phân phối trên tập đầu vào kích thước `n`:

\[
A_{D_n}(n)=\mathbb{E}_{x\sim D_n}[T(x)]
=\sum_{x\in I_n}\Pr_{D_n}(x)\,T(x).
\]

Phải nói rõ `Dₙ`: truy vấn thành công bao nhiêu phần trăm, khóa có phân bố đều không, dữ liệu có thứ tự không, các giá trị nào xuất hiện thường xuyên? Nếu không nêu phân phối, câu “trung bình là `O(1)`” thường thiếu cơ sở.

**Trung bình không nhất thiết là lấy `(best + worst) / 2`.** Ta phải tính trung bình **có trọng số xác suất** của tất cả tình huống, không chỉ hai tình huống cực trị. Giả định “mọi đầu vào đều có xác suất bằng nhau” đôi khi thuận tiện để phân tích, nhưng không tự động phản ánh dữ liệu thực tế.

### 3.4. Chi phí kỳ vọng — expected cost

**Kỳ vọng** là một khái niệm xác suất tổng quát: trung bình có trọng số của một đại lượng ngẫu nhiên. Trong phân tích thuật toán, cụm **expected time/expected cost** thường được dùng khi thuật toán có **ngẫu nhiên nội bộ**. Với đầu vào `x` đã cố định và các lựa chọn ngẫu nhiên `R`:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Một bảo đảm mạnh, thường gặp ở thuật toán ngẫu nhiên, là **chi phí kỳ vọng trong trường hợp đầu vào xấu nhất**:

\[
W_{\mathrm{exp}}(n)=\max_{x\in I_n}\mathbb{E}_R[T(x,R)].
\]

Nghĩa là **với mọi đầu vào** kích thước `n`, nếu chỉ lấy trung bình theo những lựa chọn ngẫu nhiên của thuật toán thì chi phí đều nằm trong giới hạn đã công bố. Đây **không giống** việc lấy trung bình theo một phân phối đầu vào thuận lợi.

Khi **cả đầu vào lẫn thuật toán** đều ngẫu nhiên, có thể xét:

\[
\mathbb{E}_{x\sim D_n,\,R}[T(x,R)].
\]

Lưu ý về thuật ngữ: về mặt toán học, *average-case* cũng là một **kỳ vọng** — kỳ vọng theo phân phối đầu vào. Vì thế, không nên phân biệt hai từ bằng quy tắc tuyệt đối “average là xác suất, expected là ngẫu nhiên”. Điều quan trọng là **phải nêu chính xác kỳ vọng đang lấy theo nguồn ngẫu nhiên nào**.

### Bảng đối chiếu nhanh

| Cách phân tích | Đại lượng được xem xét | Cần biết điều gì? | Trả lời câu hỏi |
|---|---|---|---|
| Tốt nhất | Giá trị nhỏ nhất theo đầu vào | Tập đầu vào hợp lệ và mô hình chi phí | Có tình huống thuận lợi đến mức nào? |
| Xấu nhất | Giá trị lớn nhất theo đầu vào | Tập đầu vào hợp lệ và mô hình chi phí | Công việc có thể tốn nhiều nhất bao nhiêu? |
| Trung bình | Kỳ vọng theo **phân phối đầu vào** | Xác suất của các loại đầu vào | Với tải đầu vào đã giả định, chi phí trung bình là bao nhiêu? |
| Kỳ vọng của thuật toán ngẫu nhiên | Kỳ vọng theo **quyết định ngẫu nhiên** | Quy tắc chọn ngẫu nhiên, đầu vào đang xét | Nếu chạy lặp lại với cùng đầu vào, số bước trung bình là bao nhiêu? |

Với thuật toán **xác định** và cùng tập đầu vào, ta luôn có `B(n) ≤ A_D(n) ≤ W(n)` cho mọi phân phối `Dₙ`. Điều đó không có nghĩa mọi biểu thức đều khác bậc: cả ba có thể cùng `Θ(n)`, hoặc best case có thể là `Θ(1)` trong khi average và worst là `Θ(n)`.

## 4. Ví dụ tính đầy đủ: tìm tuyến tính trong mảng

Xét bài toán tìm chỉ số đầu tiên của `target` trong một mảng `n` phần tử. Thuật toán lần lượt so sánh phần tử với mục tiêu, dừng ngay khi thấy giá trị phù hợp.

```python
def linear_search(values, target):
    for index, value in enumerate(values):
        if value == target:
            return index
    return -1


print(linear_search([7, 12, 4, 20, 9], 4))   # 2
print(linear_search([7, 12, 4, 20, 9], 99))  # -1
```

Để phân tích, giả sử mỗi lần so sánh hai khóa có giá `1` đơn vị. Ta có bảng:

| Tình huống | Số phép so sánh |
|---|---:|
| Phần tử cần tìm nằm ở đầu mảng | `1` |
| Phần tử cần tìm nằm ở vị trí thứ `k` (đếm từ `1`) | `k` |
| Phần tử cần tìm nằm ở cuối mảng | `n` |
| Không tìm thấy phần tử | `n` |

Vậy **best case `Θ(1)`** và **worst case `Θ(n)`**. Để tính average case, ta phải bổ sung mô hình xác suất.

### Truy vấn luôn thành công, vị trí được phân bố đều

Giả sử phần tử cần tìm chắc chắn tồn tại, chỉ xuất hiện một lần, và mỗi vị trí từ `1` đến `n` có xác suất `1/n`. Số phép so sánh kỳ vọng là:

\[
\mathbb{E}[C]\;=\;\frac{1+2+\cdots+n}{n}
=\frac{n(n+1)}{2n}=\frac{n+1}{2}.
\]

Với `n = 6`, các trường hợp thành công cần lần lượt `1, 2, 3, 4, 5, 6` phép so sánh, nên trung bình là `3,5`. Khi `n` tăng, average case theo giả định này là **`Θ(n)`**, dù hệ số nhỏ hơn trường hợp xấu nhất.

### Có cả truy vấn thất bại

Gọi `p` là xác suất truy vấn thành công; **nếu thành công** thì vị trí được phân bố đều. Xác suất thất bại là `1-p` và khi thất bại phải so sánh `n` lần. Do đó:

\[
\mathbb{E}[C]
=p\,\frac{n+1}{2}+(1-p)n.
\]

Ví dụ, `n = 100`, `p = 0,8` thì chi phí trung bình là `0,8 × 50,5 + 0,2 × 100 = 60,4` phép so sánh. Thay đổi tỷ lệ truy vấn thành công làm thay đổi **giá trị kỳ vọng**, kể cả khi thuật toán và kích thước mảng không đổi.

Nếu 90% truy vấn thành công ngay ở đầu mảng và 10% phải duyệt đến cuối, kỳ vọng là `0,9 × 1 + 0,1 × n`, vẫn thuộc **`Θ(n)`** khi `n` đủ lớn, nhưng khác hẳn `(n+1)/2` ở các kích thước cụ thể. Vì thế, số đo “trung bình” chỉ có ý nghĩa cùng với **mô hình tải thực tế**.

## 5. Khi chính thuật toán có ngẫu nhiên: randomized quicksort

Tìm tuyến tính ở trên là thuật toán **xác định**: với cùng đầu vào, nó thực hiện cùng số phép so sánh. Ngược lại, **quicksort chọn pivot ngẫu nhiên** có thể tạo ra các cách chia mảng khác nhau mỗi lần chạy, ngay cả khi đầu vào không đổi.

Ý tưởng: chọn một phần tử ngẫu nhiên làm `pivot`, chia dữ liệu thành các phần tử nhỏ hơn, bằng và lớn hơn `pivot`, rồi sắp xếp đệ quy hai nhóm nhỏ hơn và lớn hơn.

```python
from random import choice

def randomized_quicksort(values):
    if len(values) <= 1:
        return values[:]

    pivot = choice(values)
    smaller = [x for x in values if x < pivot]
    equal = [x for x in values if x == pivot]
    greater = [x for x in values if x > pivot]

    return (randomized_quicksort(smaller)
            + equal
            + randomized_quicksort(greater))


print(randomized_quicksort([8, 1, 6, 3, 4]))  # [1, 3, 4, 6, 8]
```

Ví dụ này ưu tiên làm rõ ý tưởng: nó tạo các danh sách mới ở mỗi bước nên **chi phí bộ nhớ phụ khác** phiên bản quicksort chia mảng tại chỗ. Ta giả sử phép so sánh phần tử có chi phí `O(1)` và mỗi pivot được lấy **đều ngẫu nhiên** từ nhóm hiện tại.

- Nếu lần nào pivot cũng chia thành hai nhóm tương đối cân bằng, ta có khoảng `O(log n)` mức đệ quy, tổng thời gian `O(n log n)`.
- Nếu liên tục chọn phần tử nhỏ nhất hoặc lớn nhất trong nhóm có các khóa phân biệt, một nhánh giảm từng phần tử, dẫn đến trường hợp xấu `Θ(n²)`.
- Với pivot ngẫu nhiên đều, thời gian **kỳ vọng** là `Θ(n log n)` cho mọi đầu vào cố định có `n` khóa phân biệt theo mô hình so sánh thông dụng. Không cần giả định người dùng cung cấp mảng được xáo trộn ngẫu nhiên.

Điều này minh họa sự khác nhau: **worst case của một chuỗi quyết định ngẫu nhiên** vẫn có thể là `Θ(n²)`; **kỳ vọng theo các quyết định đó** lại là `Θ(n log n)`. Khi nói “randomized quicksort có expected `O(n log n)`”, phải chỉ rõ đây là kỳ vọng theo cách chọn pivot.

Một thuật toán xác định khác, như quicksort luôn chọn phần tử đầu làm pivot, cũng có thể được nghiên cứu dưới giả định **đầu vào là hoán vị ngẫu nhiên**. Khi ấy độ phức tạp trung bình có thể là `Θ(n log n)`, nhưng **nguồn xác suất là dữ liệu đầu vào**, không phải thuật toán. Hai kết quả có hình thức giống nhau nhưng mức độ bảo đảm đối với đầu vào cố định không giống nhau.

## 6. Áp dụng vào những cấu trúc dữ liệu quan trọng

### 6.1. Bảng băm: nhanh theo kỳ vọng nhưng có thể va chạm

Bảng băm (*hash table*) tính vị trí lưu hoặc tìm một khóa bằng hàm băm. Nếu các khóa phân bố hợp lý, bảng duy trì **hệ số tải** phù hợp và xử lý va chạm hiệu quả, các thao tác tìm, thêm, xóa theo khóa thường có **chi phí kỳ vọng/trung bình `O(1)`**.

Tuy nhiên, nếu nhiều khóa rơi vào cùng vùng lưu và cấu trúc phải kiểm tra lần lượt các khóa va chạm, một thao tác riêng lẻ có thể mất **`O(n)`** trong trường hợp xấu. Ta không được biến câu “lookup thường `O(1)`” thành câu “lookup luôn `O(1)`”.

Một cách diễn đạt chính xác là:

> Với mô hình băm và kiểm soát hệ số tải đã giả định, tra cứu theo khóa có chi phí kỳ vọng `O(1)`; việc xử lý va chạm có thể khiến trường hợp xấu lên đến `O(n)`.

Nếu hệ thống chứa `n` mã sản phẩm và nhận `q` truy vấn tồn tại theo mã, dùng một bảng băm có thể cần **kỳ vọng `O(n)`** để tạo bảng và **kỳ vọng `O(q)`** để xử lý truy vấn, tổng **kỳ vọng `O(n+q)`**, đổi lại **`O(n)` bộ nhớ** bổ sung. Duyệt mảng trực tiếp có thể tốn đến `O(nq)` nếu các truy vấn liên tục gặp trường hợp xấu. Tuy vậy, lựa chọn thực tế còn tùy dữ liệu thay đổi bao nhiêu, yêu cầu thứ tự và điều kiện đối với hàm băm.

### 6.2. Mảng đã sắp xếp và tìm kiếm nhị phân

Tìm kiếm nhị phân có:

- **Best case `Θ(1)`**: phần tử đầu tiên được kiểm tra chính là mục tiêu.
- **Worst case `Θ(log n)`**: mỗi phép so sánh loại bỏ khoảng một nửa phạm vi tìm kiếm, đến khi tìm thấy hoặc hết khoảng.
- **Average case `Θ(log n)`** khi giả sử truy vấn thành công được phân bố đều trên các vị trí của một mảng có `n` khóa phân biệt.

Để kết luận trên có hiệu lực, mảng phải **được sắp xếp** và cho phép truy cập phần tử theo chỉ số trong `O(1)`. Nếu dữ liệu chưa sắp xếp và chỉ tìm một lần, phải cộng chi phí sắp xếp ban đầu (thường `O(n log n)` với sắp xếp dựa trên so sánh). Chuyển mảng thành danh sách liên kết khiến thao tác đi đến “phần tử giữa” không còn là `O(1)`, nên không thể sao chép nguyên phân tích thời gian của tìm kiếm nhị phân trên mảng.

### 6.3. Heap: best case và worst case của một lần thêm

Với **min-heap nhị phân**, thao tác thêm một phần tử thường đặt nó vào vị trí cuối rồi đẩy lên cho đến khi bất biến **khóa cha không lớn hơn khóa con** được phục hồi.

- **Best case `Θ(1)`**: khóa vừa thêm không nhỏ hơn khóa cha, không cần đổi chỗ.
- **Worst case `Θ(log n)`**: phần tử mới có thể phải đi từ lá lên gần gốc qua chiều cao của heap.
- **Average/expected cost**: chưa thể xác định chỉ từ hai con số trên; cần mô hình cho giá trị được chèn, trạng thái heap và/hoặc các lựa chọn ngẫu nhiên của thuật toán.

Nhận xét “heap insert là `O(log n)`” thường là **bảo đảm giới hạn trên trong trường hợp xấu**. Điều đó không loại trừ khả năng nhiều lần thêm thực tế chỉ tốn hằng số bước. Cũng không cho phép tự suy ra rằng average case chắc chắn là `O(1)`.

### 6.4. Cây tìm kiếm và tầm quan trọng của bất biến

Trong cây tìm kiếm nhị phân không cân bằng, một chuỗi chèn khóa theo thứ tự tăng có thể tạo thành cây gần như danh sách liên kết, khiến tìm kiếm tệ nhất mất `Θ(n)` bước. Với **cây tìm kiếm tự cân bằng** phù hợp, bất biến về chiều cao bảo đảm tìm, chèn, xóa thường có **worst-case `O(log n)`**. Đây là ví dụ điển hình cho việc **trả thêm chi phí duy trì bất biến** nhằm có bảo đảm tốt hơn trên mọi đầu vào.

### Bảng tổng hợp theo giả định thông dụng

| Cấu trúc / thao tác | Tốt nhất | Xấu nhất | Trung bình hoặc kỳ vọng | Điều kiện quan trọng |
|---|---|---|---|---|
| Tìm tuyến tính trong mảng | `Θ(1)` | `Θ(n)` | `Θ(n)` nếu vị trí trúng phân bố đều | Mỗi phép so sánh `O(1)` |
| Tìm nhị phân trong mảng | `Θ(1)` | `Θ(log n)` | `Θ(log n)` với vị trí trúng phân bố đều | Mảng đã sắp xếp, truy cập chỉ số `O(1)` |
| Tra cứu bảng băm | `Θ(1)` | Có thể `Θ(n)` | Kỳ vọng `O(1)` dưới giả định băm và hệ số tải phù hợp | Chi phí tính băm/so sánh khóa được tính riêng nếu không hằng số |
| Thêm vào min-heap nhị phân | `Θ(1)` | `Θ(log n)` | Phụ thuộc phân phối khóa và trạng thái heap | Bất biến heap luôn được phục hồi |
| Tìm trong cây tìm kiếm cân bằng | `Θ(1)` | `O(log n)` | Phụ thuộc phân phối truy vấn | Giữ bất biến thứ tự và cân bằng |
| Thêm cuối mảng động | `Θ(1)` | `Θ(n)` khi mở rộng vùng lưu | **Khấu hao `O(1)`** trên chuỗi thao tác | Thường dùng chính sách tăng sức chứa theo cấp số nhân |

Không nên điền `O(1)` vào cột trung bình chỉ vì cột tốt nhất là `O(1)`. Đồng thời, những giá trị dùng `O(...)` trong bảng là **giới hạn trên**, không mặc nhiên khẳng định giới hạn chặt.

## 7. Phân biệt chi phí kỳ vọng và chi phí khấu hao

Đây là một nhầm lẫn phổ biến khi học mảng động và các cấu trúc dữ liệu có lúc cần tái tổ chức dữ liệu.

**Phân tích kỳ vọng (expected analysis)** dùng **xác suất**. Nó trả lời, chẳng hạn: “Nếu chọn ngẫu nhiên hàm băm theo một mô hình xác định, trung bình một phép tra cứu mất bao nhiêu bước?”

**Phân tích khấu hao (amortized analysis)** chia tổng chi phí của một **chuỗi thao tác** cho số thao tác. Trong chứng minh khấu hao thông dụng, ta **không cần giả định dữ liệu hay thao tác được chọn ngẫu nhiên**.

### Ví dụ: thêm cuối mảng động

Giả sử mảng động có **sức chứa** `capacity` và **số phần tử hiện có** `size`. Khi còn ô trống, `append` chỉ ghi một phần tử nên mất `Θ(1)`. Khi `size == capacity`, mảng cấp phát vùng mới có sức chứa **gấp đôi**, sao chép toàn bộ `size` phần tử rồi mới thêm, khiến riêng lần `append` đó mất **`Θ(size)`**.

Nếu bắt đầu với sức chứa `1` và thêm tổng cộng `n` phần tử, số phần tử phải sao chép qua các lần mở rộng là:

\[
1+2+4+8+\cdots < 2n.
\]

Cộng thêm `n` lần ghi phần tử mới, **tổng thời gian của `n` lần thêm là `O(n)`**. Do đó chi phí **khấu hao** trên mỗi `append` là `O(1)`, dù vẫn có những lần `append` đơn lẻ mất `Θ(n)`.

Phân tích này dựa vào **quy tắc tăng sức chứa**, không dựa vào may rủi. Trong một chuỗi dài, các lần sao chép tốn kém diễn ra đủ thưa để tổng chi phí được chặn tuyến tính. Đó là lý do không nên viết “mảng động append có expected `O(1)`” nếu ý ta muốn nói chính xác là **amortized `O(1)`**.

| Tiêu chí | Kỳ vọng | Khấu hao |
|---|---|---|
| Lấy trung bình trên gì? | Các khả năng và xác suất của biến ngẫu nhiên | Các chi phí trong một chuỗi thao tác |
| Có cần xác suất không? | Có | Không nhất thiết |
| Ví dụ | Chi phí tra cứu bảng băm dưới giả định băm ngẫu nhiên | `n` lần thêm vào mảng động tăng sức chứa gấp đôi |
| Điều **không** được suy ra | Mỗi lần thao tác đều nhanh | Mỗi lần thao tác đều nhanh |

Trong một bài toán có cả thao tác ngẫu nhiên lẫn tái cấu trúc, **hai kỹ thuật có thể được dùng cùng nhau**. Khi đó phải ghi rõ phần nào đang được tính theo kỳ vọng và phần nào được tính khấu hao.

## 8. Chi phí kỳ vọng không phải bảo đảm độ trễ tối đa

Biết một thao tác có expected `O(1)` **không đủ** để khẳng định nó hoàn thành trong thời gian hằng số ở mọi lần gọi. Hãy xét một mô hình giả định:

- Với xác suất `1 - 1/n`, thao tác mất `1` bước.
- Với xác suất `1/n`, thao tác mất `n` bước.

Khi ấy:

\[
\mathbb{E}[T]=(1-1/n)\cdot1+(1/n)\cdot n
=2-1/n=\Theta(1),
\]

nhưng **worst case vẫn là `Θ(n)`**. Nếu hệ thống yêu cầu thời gian đáp ứng tối đa rất nghiêm ngặt, ví dụ xử lý ngắt thời gian thực, con số kỳ vọng hằng số chưa đủ để chứng minh tuân thủ hạn chót.

Ngoài kỳ vọng, đôi khi cần quan tâm **đuôi phân phối**: xác suất thao tác vượt quá một ngưỡng. Mức trễ p95/p99 đo thực nghiệm cũng hữu ích nhưng chỉ phản ánh **tải và môi trường đo được**, không thay thế chứng minh trường hợp xấu nhất. Với ứng dụng cần đáp ứng đều đặn, một cấu trúc có worst-case `O(log n)` có thể thích hợp hơn cấu trúc có expected `O(1)` nhưng đuôi phân phối khó kiểm soát.

## 9. Không quên bộ nhớ và chi phí của toàn bộ quy trình

Các loại trường hợp cũng có thể áp dụng cho **bộ nhớ phụ** chứ không chỉ thời gian. Khi đánh giá thuật toán, nên phân biệt:

- **Bộ nhớ dữ liệu đầu vào:** cần để chứa chính `n` phần tử hoặc `V` đỉnh, `E` cạnh.
- **Bộ nhớ phụ:** bộ nhớ bổ sung do thuật toán dùng (stack lời gọi, queue, tập đánh dấu, bảng tra cứu tạm thời…).
- **Bộ nhớ cực đại tại một thời điểm:** lượng bộ nhớ cao nhất đang được giữ trong suốt quá trình chạy, khác tổng số byte từng được cấp phát qua nhiều thời điểm.

Chẳng hạn, BFS dùng **danh sách kề** có thời gian duyệt toàn bộ đồ thị `O(V+E)`, queue và tập đánh dấu cần bộ nhớ phụ `O(V)`; nếu dùng **ma trận kề**, chính biểu diễn đồ thị đã cần `O(V²)` bộ nhớ. Việc chọn cấu trúc dữ liệu có thể thay đổi cả **thời gian duyệt** lẫn **chi phí lưu trữ**.

Khi đánh giá một bài toán nhiều truy vấn, cũng phải cộng **chi phí dựng dữ liệu** và **chi phí cập nhật**. Ví dụ với `n` khóa và `q` lần tìm kiếm:

| Phương án | Chuẩn bị | Mỗi truy vấn | Tổng chi phí theo giả định |
|---|---|---|---|
| Duyệt trực tiếp mảng chưa sắp xếp | `O(1)` | `O(n)` worst case | `O(nq)` worst case |
| Sắp xếp một lần, sau đó tìm nhị phân | `O(n log n)` | `O(log n)` | `O(n log n + q log n)` |
| Dựng tập hợp băm rồi tra khóa | Kỳ vọng `O(n)` | Kỳ vọng `O(1)` | Kỳ vọng `O(n+q)`, thêm `O(n)` bộ nhớ |

Các kết luận giả định dữ liệu **không bị cập nhật giữa các truy vấn**, phép so sánh/băm có chi phí phù hợp, và tập băm được quản lý tải hiệu quả. Nếu dữ liệu thay đổi liên tục, chi phí thêm, xóa và duy trì thứ tự phải được đưa vào phép tính.

## 10. Quy trình phân tích và lựa chọn bảo đảm chi phí

Khi gặp một thuật toán hoặc một thao tác trên cấu trúc dữ liệu mới, hãy đi theo quy trình:

1. **Phát biểu tiền điều kiện và bất biến:** đầu vào có phải sắp xếp không, heap có phải luôn thỏa thứ tự cha–con không, bảng băm có giữ tải trong giới hạn không?
2. **Định nghĩa kích thước và đơn vị đo:** `n`, `V`, `E`, độ dài khóa; số phép so sánh, truy cập, cấp phát, hoặc lượng bộ nhớ phụ.
3. **Tìm trường hợp tốt nhất và xấu nhất:** dựng một tình huống đạt cực trị và giải thích vì sao không vượt quá giới hạn đã nêu.
4. **Nếu phân tích trung bình, nêu phân phối:** mỗi loại đầu vào/truy vấn xuất hiện với xác suất nào? Có thể kiểm chứng mô hình từ số liệu sử dụng không?
5. **Nếu thuật toán ngẫu nhiên, nêu phép lấy kỳ vọng:** cố định đầu vào rồi lấy trung bình theo lựa chọn ngẫu nhiên, hay đồng thời lấy trung bình theo dữ liệu?
6. **Nếu xét nhiều thao tác, cân nhắc khấu hao:** có những thao tác đắt nhưng hiếm do bất biến của cấu trúc, ví dụ mở rộng mảng không?
7. **Tính chi phí trọn vòng đời và bộ nhớ:** dựng, truy vấn, cập nhật, xóa, bộ nhớ cực đại; đối chiếu với hạn mức thực tế.

Một phát biểu tốt thường có dạng: “**Với mảng đã sắp xếp và truy cập chỉ số `O(1)`, tìm kiếm nhị phân có trường hợp xấu nhất `O(log n)`, trường hợp tốt nhất `Θ(1)`; nếu truy vấn thành công phân bố đều theo vị trí thì chi phí trung bình `Θ(log n)`**”. Câu này cho biết **thuật toán nào, trên cấu trúc nào, giả định gì và loại bảo đảm gì**.

### Những ngộ nhận cần tránh

1. **“`O(n²)` luôn có nghĩa worst case.”** Không; cần nói rõ đang lấy giới hạn của hàm chi phí nào.
2. **“Average case bằng `(best + worst)/2`.”** Không; phải cân theo phân phối của tất cả khả năng.
3. **“Expected `O(1)` nghĩa là mọi lần chạy đều `O(1)`.”** Không; kỳ vọng cho phép những lần hiếm nhưng rất chậm.
4. **“Amortized `O(1)` nghĩa là xác suất thao tác chậm rất nhỏ.”** Không; khấu hao có thể được chứng minh mà không dùng xác suất.
5. **“Cấu trúc có expected time nhỏ nhất luôn tốt nhất.”** Còn phụ thuộc bộ nhớ, chi phí tạo lập, truy vấn theo thứ tự, việc cập nhật và yêu cầu độ trễ tối đa.
6. **“Tính trung bình trên dữ liệu bất kỳ vẫn đáng tin.”** Phải kiểm tra dữ liệu mẫu có đại diện cho tải sẽ gặp khi triển khai hay không.

## 11. Tự luyện tập

**Bài 1.** Tìm tuyến tính trong mảng 10 phần tử. Nếu truy vấn chắc chắn thành công và vị trí trúng phân bố đều, kỳ vọng số phép so sánh là bao nhiêu? Nếu có 30% truy vấn thất bại, còn các truy vấn thành công vẫn phân bố đều, kỳ vọng mới là bao nhiêu?

**Gợi ý đáp án:** Với toàn bộ truy vấn thành công: `(10+1)/2 = 5,5`. Với xác suất thành công `0,7`: `0,7 × 5,5 + 0,3 × 10 = 6,85` phép so sánh.

**Bài 2.** Một hàm chọn ngẫu nhiên một trong hai chiến lược cho **cùng đầu vào**: chiến lược A mất 10 bước với xác suất `0,75`; chiến lược B mất 50 bước với xác suất `0,25`. Hãy tính chi phí kỳ vọng và chi phí xấu nhất trong hai kết quả này.

**Gợi ý đáp án:** Expected `0,75 × 10 + 0,25 × 50 = 20` bước; worst case theo hai lựa chọn là `50` bước. Đây là kỳ vọng theo **ngẫu nhiên nội bộ**, không phải theo phân phối đầu vào.

**Bài 3.** Một mảng động có các lần thêm đơn lẻ phải sao chép toàn bộ phần tử khi đầy. Có mâu thuẫn nào giữa “worst-case append `Θ(n)`” và “amortized append `O(1)`” không?

**Gợi ý đáp án:** Không. Một lần mở rộng có thể tốn tuyến tính, nhưng tổng chi phí qua `n` lần thêm với chính sách tăng sức chứa gấp đôi là `O(n)`, nên chia cho `n` được `O(1)` khấu hao.

**Bài 4.** Bạn phải lựa chọn giữa cấu trúc A có lookup **kỳ vọng `O(1)`, worst-case `O(n)`** và cấu trúc B có lookup **worst-case `O(log n)`**. Nếu thời gian phản hồi tối đa quan trọng hơn tốc độ trung bình, bạn nên xem xét yếu tố nào?

**Gợi ý đáp án:** Cần cân nhắc giới hạn thời gian xấu nhất, xác suất đuôi độ trễ, cách kiểm soát va chạm, bộ nhớ, tần suất cập nhật và chi phí khác. Không chọn chỉ từ biểu thức expected `O(1)`.

**Bài 5.** Một hệ thống có `n` sản phẩm và `q` lần hỏi “mã X có tồn tại không?”. Vì sao không thể kết luận ngay rằng dùng bảng băm luôn tối ưu hơn tìm nhị phân?

**Gợi ý đáp án:** Vì cần biết dữ liệu đã sắp xếp hay chưa, `q` lớn đến đâu, hệ thống có cần liệt kê theo thứ tự không, mã có thể băm hiệu quả không, bộ nhớ bổ sung và chi phí cập nhật là bao nhiêu. Bảng băm có expected lookup nhanh, trong khi mảng sắp xếp hỗ trợ truy vấn có thứ tự và tìm nhị phân với worst-case `O(log n)`.

## 12. Kết luận

“Nhanh” chỉ là một nhận xét có ích khi đi kèm **đầu vào, xác suất, thao tác và loại giới hạn chi phí**. Best case mô tả tình huống thuận lợi; worst case đặt giới hạn trên cho tình huống bất lợi; average case đòi hỏi phân phối đầu vào; expected cost cần nêu nguồn ngẫu nhiên đang được lấy kỳ vọng. **Amortized cost** lại phân bổ chi phí của một chuỗi thao tác, có thể hoàn toàn không dùng xác suất.

Khi học hoặc lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, hãy luôn hỏi: **bất biến nào được duy trì, thao tác nào chiếm phần lớn tải, dữ liệu có phân phối gì, giới hạn độ trễ nào phải được bảo đảm và bộ nhớ có đủ không?** Câu trả lời giúp chuyển những nhãn `O(...)` thành quyết định thiết kế có căn cứ.
