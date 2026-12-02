# Thuật toán xác định và thuật toán có sử dụng ngẫu nhiên

Một thuật toán sắp xếp có thể chọn phần tử đầu tiên làm chốt (*pivot*) mỗi lần phân hoạch; một thuật toán khác chọn ngẫu nhiên một chốt trong các phần tử hiện có. Cả hai đều hướng tới cùng kết quả: một dãy đã sắp xếp. Nhưng **quyết định trong quá trình xử lý** của chúng khác nhau, và sự khác biệt đó ảnh hưởng đến thời gian chạy cũng như cách phân tích thuật toán.

Đây là điểm xuất phát để hiểu **thuật toán xác định** (*deterministic algorithm*) và **thuật toán có sử dụng ngẫu nhiên** (*randomized algorithm*). Điều quan trọng không phải thuật toán nào “may mắn” hơn, mà là xác định chính xác **nguồn ngẫu nhiên đến từ đâu, kết quả có được bảo đảm không, xác suất sai là bao nhiêu và chi phí được đo trên trường hợp nào**.

Bài thuộc chương **Nền tảng thuật toán** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Các khái niệm ở đây kết nối tư duy tính toán với logic, biểu diễn thông tin, cấu trúc dữ liệu, phân tích độ phức tạp, đồng thời giúp hiểu những lựa chọn thuật toán trong phần mềm, mạng, cơ sở dữ liệu và hệ thống thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Nêu được thế nào là thuật toán xác định và thuật toán sử dụng lựa chọn ngẫu nhiên **bên trong quá trình chạy**.
2. Phân biệt **ngẫu nhiên trong đầu vào**, **ngẫu nhiên do thuật toán tạo ra** và **sự không xác định do thực thi đồng thời**.
3. Giải thích hai nhóm thường gặp: **Las Vegas** (kết quả đúng, thời gian chạy phụ thuộc ngẫu nhiên) và **Monte Carlo** (giới hạn thời gian/công việc nhưng có thể có xác suất sai).
4. So sánh đúng đắn, thời gian **trường hợp xấu nhất**, **trung bình theo phân bố đầu vào** và **kỳ vọng theo lựa chọn ngẫu nhiên**.
5. Phân tích quy tắc chọn pivot ngẫu nhiên của quicksort; hiểu tại sao thời gian kỳ vọng tốt không loại bỏ trường hợp xấu nhất.
6. Lập mô hình một thuật toán kiểm tra bằng lấy mẫu, tính xác suất bỏ sót và thiết kế cách kiểm thử có thể tái lập bằng hạt giống ngẫu nhiên.
7. Xác định khi nào cần kết quả được bảo đảm, khi nào có thể chấp nhận ước lượng và khi nào không được dùng bộ sinh số giả ngẫu nhiên thông thường cho mục đích bảo mật.

## 2. Thuật toán xác định là gì?

**Thuật toán xác định** là thuật toán mà, với **cùng đầu vào và cùng trạng thái ban đầu được quy định**, mỗi bước xử lý tiếp theo được xác định duy nhất theo các quy tắc của thuật toán.

Ví dụ:

```text
Tìm số lớn nhất của dãy:
1. Đặt best = phần tử đầu tiên.
2. Duyệt các phần tử còn lại theo thứ tự.
3. Nếu phần tử hiện tại lớn hơn best, cập nhật best.
4. Trả best.
```

Với dãy `[7, 2, 9, 4]`, các bước so sánh và giá trị cuối cùng `9` là cố định. Thuật toán không tự tung đồng xu hoặc chọn vị trí ngẫu nhiên.

### 2.1. Xác định không đồng nghĩa với “luôn có kết quả”

Một thuật toán có thể **xác định nhưng không kết thúc** trên một số đầu vào, chẳng hạn vòng lặp vô hạn. Tính xác định nói về **cách chọn bước tiếp theo**, còn tính dừng (*termination*) và tính đúng (*correctness*) là những tính chất khác cần chứng minh hoặc kiểm tra.

Tương tự, thuật toán có thể xác định nhưng **sai** nếu quy tắc xử lý không phù hợp với bài toán. Ví dụ, một hàm luôn trả `0` cho mọi danh sách là xác định, nhưng không phải thuật toán tìm số lớn nhất đúng cho mọi danh sách.

### 2.2. Cùng chương trình có thể cho kết quả khác vì sao?

Nếu chương trình đọc đồng hồ hệ thống, dữ liệu từ mạng hoặc cơ sở dữ liệu đang thay đổi, hai lần chạy có thể nhận **trạng thái đầu vào thực tế khác nhau** dù người dùng gửi cùng một yêu cầu. Điều đó không đủ để gọi thuật toán lõi là randomized.

Đối với các hệ thống có nhiều luồng, thứ tự xen kẽ lệnh có thể không dự đoán trước. Đây là **nondeterminism do lịch thực thi** (*scheduling nondeterminism*), không nhất thiết là thuật toán **chủ động dùng ngẫu nhiên** để đưa ra lựa chọn. Cần tách mô hình thuật toán khỏi môi trường thực thi.

## 3. Thuật toán có sử dụng ngẫu nhiên là gì?

**Thuật toán randomized** nhận đầu vào và thực hiện ít nhất một quyết định phụ thuộc vào các giá trị ngẫu nhiên được lấy trong quá trình chạy. Có thể hình dung:

```text
Đầu vào x ──> Thuật toán ──> Kết quả
                 ^
                 |
           Các lựa chọn ngẫu nhiên r
```

Thay vì chỉ viết `A(x)`, có thể mô tả kết quả/thời gian chạy là `A(x; r)`, trong đó `r` là chuỗi các lựa chọn ngẫu nhiên. Khi **cố định cả x và r**, những bước của một cài đặt thông thường thường có thể tái hiện; khi chỉ cố định x, các lần chạy có thể khác nhau.

Ví dụ chọn ngẫu nhiên một vị trí trong mảng:

```text
pivot_index = một số nguyên lấy đều từ 0 đến n-1
pivot = a[pivot_index]
```

Thuật toán không nhất thiết trả một đáp án khác sau mỗi lần chạy. Quicksort với pivot ngẫu nhiên vẫn trả **cùng dãy sắp xếp đúng**, nếu cài đặt không có lỗi; điều thay đổi là **cây phân hoạch** và chi phí thực hiện.

### 3.1. Phân biệt ba nguồn không dự đoán trước

| Hiện tượng | Nguồn biến thiên | Có phải randomized algorithm? |
| --- | --- | --- |
| Cùng quicksort, mỗi lần chọn pivot ngẫu nhiên | Lựa chọn bên trong thuật toán | **Có**. |
| Thuật toán xác định được chạy trên một bộ dữ liệu lấy ngẫu nhiên | Phân bố **đầu vào** | **Không nhất thiết**. |
| Hai luồng cập nhật bộ nhớ với thứ tự xen kẽ khác nhau | Lịch chạy/hệ điều hành | **Không nhất thiết**. |
| Bộ lập lịch chủ động bốc thăm một luồng để xử lý tiếp | Chính sách chọn dùng ngẫu nhiên | **Có yếu tố ngẫu nhiên**, nhưng cần xác định thuật toán đang xét. |
| Cùng chương trình, nhưng dữ liệu API thay đổi trong ngày | Thế giới bên ngoài | Chưa đủ để kết luận thuật toán randomized. |

Định nghĩa rõ nguồn ngẫu nhiên giúp tránh các phát biểu mơ hồ kiểu “hệ thống lúc nhanh lúc chậm nên đang chạy thuật toán ngẫu nhiên”.

## 4. Hai nhóm quan trọng: Las Vegas và Monte Carlo

Đây là hai cách phân loại **thường dùng cho bài toán có đáp án đúng được xác định**. Chúng nhấn mạnh sự đánh đổi giữa độ tin cậy kết quả và thời gian chạy.

### 4.1. Las Vegas: đúng khi trả lời, chi phí có thể ngẫu nhiên

Thuật toán **Las Vegas** không trả một đáp án sai cho bài toán đã định nghĩa. Những lựa chọn ngẫu nhiên có thể làm số bước thực hiện khác nhau.

Ví dụ tiêu biểu: **quicksort chọn pivot ngẫu nhiên**. Một lần chạy chọn chốt khá cân bằng, lần khác có thể chọn chốt lệch và tốn nhiều bước hơn, nhưng nếu thuật toán phân hoạch/sắp xếp đúng thì đầu ra vẫn được sắp xếp chính xác.

Lưu ý rằng “luôn đúng” không có nghĩa chương trình không thể gặp lỗi phần cứng, lỗi lập trình hoặc thiếu bộ nhớ; đây là **bảo đảm toán học của thuật toán theo các giả định đã nêu**. Với một số thuật toán Las Vegas khác, có thể phải phân tích cả khả năng dừng và thời gian kỳ vọng; quicksort hữu hạn được mô tả trong bài sẽ luôn kết thúc trên đầu vào hữu hạn.

### 4.2. Monte Carlo: chi phí được chặn, có thể có xác suất sai

Thuật toán **Monte Carlo** dùng ngẫu nhiên và có thể kết luận sai với xác suất được kiểm soát, đổi lại thường giới hạn số bước hoặc tài nguyên theo tham số đã chọn.

Ví dụ: chọn ngẫu nhiên `k` bản ghi từ một tập dữ liệu, kiểm tra xem chúng hợp lệ hay không. Nếu bắt gặp bản ghi sai, ta có **bằng chứng sai**. Nếu không tìm thấy bản ghi sai, ta mới chỉ biết **không phát hiện vi phạm trong mẫu**, chứ không chứng minh mọi bản ghi đều hợp lệ.

Một ví dụ toán học nổi tiếng là **Miller–Rabin**, phép kiểm tra số nguyên tố có xác suất sai theo lựa chọn cơ sở thử: nếu tìm được chứng cứ hợp số thì kết luận chắc chắn là hợp số; nếu vượt qua các lần thử, số được coi là **có khả năng nguyên tố** theo mô hình xác suất, chưa tự động có chứng nhận nguyên tố tuyệt đối. Các biến thể với cơ sở được chọn cố định cho miền hữu hạn có thể mang bảo đảm khác, vì vậy phải nói rõ phiên bản thuật toán.

### 4.3. Bảng so sánh

| Tiêu chí | Xác định | Randomized Las Vegas | Randomized Monte Carlo |
| --- | --- | --- | --- |
| Quyết định có dùng ngẫu nhiên nội bộ? | Không | Có | Có |
| Cùng đầu vào, dãy bước có thể khác? | Không, nếu môi trường/ trạng thái được giữ cố định | Có | Có |
| Đáp án được bảo đảm đúng theo hợp đồng? | **Phụ thuộc thuật toán và chứng minh** | **Có**, nếu trả đáp án | Không nhất thiết; có xác suất sai |
| Chi phí chạy có thể biến thiên theo lựa chọn ngẫu nhiên? | Không phải do ngẫu nhiên nội bộ | Có | Có thể có, nhưng thường có chặn công việc theo tham số |
| Ví dụ | Merge sort | Randomized quicksort | Kiểm tra bằng mẫu ngẫu nhiên |

**Không được hiểu rằng mọi thuật toán xác định đều đúng.** Xác định và ngẫu nhiên là đặc điểm của **quy trình chọn bước**; tính đúng, tính dừng và độ phức tạp phải đánh giá riêng.

### 4.4. Bài toán vốn yêu cầu một kết quả ngẫu nhiên

Nếu mục tiêu là “chọn ngẫu nhiên một học viên với xác suất bằng nhau”, kết quả mong muốn **chính là một phân bố**, không phải một đáp án cố định. Khi đó tiêu chí đúng là **phân bố đầu ra có đúng hay không**, chứ không nên máy móc gắn nhãn Las Vegas/Monte Carlo theo cách của bài toán quyết định.

Ví dụ, **reservoir sampling** có thể chọn đều một phần tử từ luồng dữ liệu mà không cần lưu toàn bộ luồng. Chất lượng của thuật toán đo bằng xác suất chọn từng phần tử, không phải việc lần nào cũng trả cùng một ID.

## 5. Ba kiểu phân tích chi phí thường bị nhầm

Giả sử thuật toán chạy trên dữ liệu có kích thước `n`. Ta cần phân biệt:

1. **Trường hợp xấu nhất** (*worst-case*): tối đa số bước trên các đầu vào hoặc lựa chọn được xét, theo định nghĩa bài toán.
2. **Trung bình theo phân bố đầu vào** (*average-case over inputs*): đầu vào được lấy từ **một phân bố xác định**; chi phí trung bình dựa trên phân bố đó.
3. **Kỳ vọng theo ngẫu nhiên nội bộ** (*expected time over random choices*): giữ **một đầu vào x cố định**, rồi lấy kỳ vọng trên các lựa chọn ngẫu nhiên `r` của thuật toán.

Ký hiệu minh họa:

```text
T(x, r) : số bước của thuật toán trên đầu vào x và lựa chọn r

E_r[T(x, r)] : kỳ vọng thời gian với x cố định
max_r T(x, r): trường hợp xấu nhất theo lựa chọn ngẫu nhiên
```

Nếu một thuật toán randomized có `E_r[T(x,r)] = O(n log n)` **cho mọi x có kích thước n**, đây là bảo đảm mạnh hơn việc chỉ có trung bình tốt trên các đầu vào “ngẫu nhiên đẹp”. Nhưng nó vẫn **không** nói rằng **mọi lần chạy** đều mất `O(n log n)`.

### 5.1. Kỳ vọng không phải lời hứa cho từng lượt

Một thuật toán có thể có thời gian kỳ vọng `O(n log n)` mà vẫn có một số chuỗi lựa chọn hiếm khiến nó chạy `O(n²)`. Để đưa ra cam kết thời hạn, ngoài kỳ vọng còn cần xét **xác suất phần đuôi** (*tail probability*) hoặc cơ chế giới hạn thời gian.

Trong thực tế, chi phí còn phụ thuộc tốc độ CPU, bộ nhớ, truy xuất đĩa, mạng, cạnh tranh tài nguyên và dữ liệu bị cache. Phân tích độ phức tạp đo cách chi phí tăng theo kích thước bài toán trong **mô hình**, không phải thời gian mili giây cố định của một hệ thống.

## 6. Ví dụ nền: tìm phần tử trong danh sách

Đặt bài toán: “Cho danh sách `a` gồm `n` phần tử và giá trị `target`, hãy trả lời có tồn tại phần tử bằng target không.”

Một thuật toán xác định đơn giản:

```python
from collections.abc import Sequence

def contains_deterministic(a: Sequence[int], target: int) -> bool:
    for value in a:
        if value == target:
            return True
    return False


assert contains_deterministic([9, 4, 7, 4], 7) is True
assert contains_deterministic([9, 4, 7, 4], 5) is False
assert contains_deterministic([], 5) is False
```

Thuật toán luôn đúng với dữ liệu hợp lệ theo phép so sánh bằng; thời gian xấu nhất `O(n)`, bộ nhớ phụ `O(1)`. Nếu phần tử nằm đầu danh sách, nó dừng sớm.

Một ý tưởng ngẫu nhiên là chọn `k` vị trí để kiểm tra rồi trả “không có” nếu chưa thấy target. Nhưng đó **không còn là lời giải đúng chắc chắn** cho bài toán gốc: target có thể tồn tại ở một vị trí không được chọn.

Điều này minh họa quy tắc cốt lõi: **đưa ngẫu nhiên vào không tự động tạo thuật toán tốt hơn**. Ta phải quyết định có cho phép **kết quả chưa chắc chắn** không, và nếu có thì sai trong những trường hợp nào.

### 6.1. Sắp xếp dữ liệu có thay đổi lựa chọn thuật toán không?

Nếu danh sách được **sắp xếp** và phép so sánh có thứ tự rõ ràng, **tìm kiếm nhị phân xác định** có thể tìm phần tử trong `O(log n)` lần so sánh. Tuy nhiên, điều kiện “đã sắp xếp” là một **tiền điều kiện quan trọng**. Nếu dữ liệu chưa sắp xếp, dùng binary search có thể trả lời sai.

Vì thế, nên so sánh các thuật toán **dưới cùng yêu cầu và cùng điều kiện đầu vào**, không chỉ dựa vào ký hiệu Big-O một cách tách rời.

## 7. Quicksort: xác định pivot và chọn pivot ngẫu nhiên

**Quicksort** (*sắp xếp nhanh*) giải bài toán bằng chiến lược chia để trị:

1. Chọn một **pivot** trong các phần tử.
2. Phân hoạch thành các phần tử **nhỏ hơn**, **bằng**, **lớn hơn** pivot.
3. Đệ quy sắp xếp hai nhóm nhỏ hơn và lớn hơn.
4. Ghép lại theo thứ tự nhóm nhỏ, nhóm bằng, nhóm lớn.

Điểm khác nhau giữa hai phiên bản có thể chỉ nằm ở **cách chọn pivot**:

- Phiên bản xác định: luôn chọn phần tử **đầu** hoặc **cuối**.
- Phiên bản randomized: chọn **ngẫu nhiên đều** một vị trí hiện có làm pivot ở mỗi lượt đệ quy.

### 7.1. Vì sao chọn pivot ảnh hưởng thời gian?

Với `[1,2,3,4,5,6,7,8]`, nếu luôn chọn phần tử cuối làm pivot thì ta liên tục tách:

```text
[1,2,3,4,5,6,7,8]
   ↓ pivot 8
[1,2,3,4,5,6,7] | [8] | []
   ↓ pivot 7
[1,2,3,4,5,6]   | [7] | []
   ...
```

Một nhánh có kích thước `n−1`, nhánh kia rỗng. Số phần tử phải xét ở các tầng xấp xỉ `n+(n−1)+...+1`, vì thế chi phí tăng theo `O(n²)`.

Nếu pivot cân bằng, ta thu được hai phần nhỏ có kích thước gần `n/2`:

```text
T(n) ≈ 2T(n/2) + O(n)
     = O(n log n)
```

Quicksort randomized không bảo đảm chọn pivot cân bằng **ở từng lần**, nhưng lựa chọn đều và độc lập giúp giảm phụ thuộc vào **thứ tự đầu vào cố định**. Với những giả định quen thuộc, kỳ vọng số so sánh là `O(n log n)` cho mọi đầu vào cố định gồm các khóa phân biệt.

### 7.2. Cài đặt Python minh họa

Đoạn mã sau dùng **phân hoạch ba nhóm** để xử lý hiệu quả các phần tử trùng, và truyền bộ sinh ngẫu nhiên vào hàm để dễ kiểm thử:

```python
import random
from collections.abc import Sequence


def randomized_quicksort(
    values: Sequence[int], rng: random.Random
) -> list[int]:
    """Sắp xếp tăng dần; pivot chọn đều từ các phần tử hiện tại."""
    if len(values) <= 1:
        return list(values)

    pivot = values[rng.randrange(len(values))]
    smaller = [x for x in values if x < pivot]
    equal = [x for x in values if x == pivot]
    larger = [x for x in values if x > pivot]

    return (
        randomized_quicksort(smaller, rng)
        + equal
        + randomized_quicksort(larger, rng)
    )


data = [7, 2, 9, 2, 5, 1, 7]
assert randomized_quicksort(data, random.Random(2026)) == sorted(data)
assert randomized_quicksort([], random.Random(2026)) == []
assert randomized_quicksort([4, 4, 4], random.Random(2026)) == [4, 4, 4]

# Những chuỗi lựa chọn pivot khác nhau vẫn phải cho đáp án đúng.
for seed in range(10):
    actual = randomized_quicksort(data, random.Random(seed))
    assert actual == [1, 2, 2, 5, 7, 7, 9]

# Hàm không thay đổi dãy đầu vào.
assert data == [7, 2, 9, 2, 5, 1, 7]
```

**Giới hạn của ví dụ:** đây là phiên bản **tạo danh sách mới**, không phải quicksort tại chỗ. Nó rõ ràng cho mục đích học tập, nhưng phát sinh chi phí cấp phát và sao chép, đặc biệt khi đệ quy sâu. Trong ứng dụng sản xuất, cần cân nhắc thư viện sắp xếp chuẩn, mức sử dụng bộ nhớ, cách xử lý dữ liệu lớn và giới hạn đệ quy.

### 7.3. Vì sao kết quả luôn đúng dù pivot chọn ngẫu nhiên?

Có thể chứng minh bằng **quy nạp theo kích thước dãy**:

1. Nếu có 0 hoặc 1 phần tử, danh sách đã sắp xếp đúng.
2. Với dãy có ít nhất 2 phần tử, pivot là **một phần tử đang có trong dãy**.
3. Mỗi phần tử được đưa đúng vào một trong ba nhóm: nhỏ hơn, bằng, lớn hơn pivot. Không làm mất hay thêm phần tử.
4. Nhóm **bằng** chứa ít nhất pivot nên hai nhóm cần đệ quy đều **nhỏ hơn dãy ban đầu**; thuật toán kết thúc.
5. Theo giả thiết quy nạp, hai nhóm nhỏ/lớn được sắp xếp đúng. Ghép ba nhóm cho dãy sắp xếp tăng dần, giữ nguyên mọi phần tử và số lần xuất hiện.

Lập luận này **không phụ thuộc** pivot nào được chọn. Ngẫu nhiên chỉ ảnh hưởng cấu trúc phân hoạch và thời gian, chứ không ảnh hưởng tính đúng.

### 7.4. Độ phức tạp của randomized quicksort

Với pivot được chọn **đều trong mỗi lời gọi** và nguồn lựa chọn đủ tốt:

| Kịch bản | Thời gian | Ghi chú |
| --- | --- | --- |
| Phân hoạch gần cân bằng | `O(n log n)` | Cây đệ quy có độ sâu xấp xỉ `log n`. |
| Kỳ vọng theo lựa chọn pivot | `O(n log n)` | Với các khóa phân biệt; phân hoạch ba nhóm cũng tránh suy giảm vì quá nhiều khóa trùng. |
| Trường hợp xấu nhất | `O(n²)` | Có thể liên tục chọn pivot lệch. |
| Bộ nhớ | Phụ thuộc cài đặt | Phiên bản ở đây tạo nhiều danh sách mới; không áp dụng bộ nhớ `O(log n)` của một số quicksort tại chỗ. |

**Randomized không có nghĩa worst-case đã trở thành `O(n log n)`.** Nó giúp biến đầu vào đối nghịch cố định thành các trường hợp có **phân bố chi phí** tốt hơn, dưới các giả định về nguồn lựa chọn.

### 7.5. Đối chiếu với merge sort xác định

Một thuật toán khác là **merge sort**:

1. Chia dãy thành hai nửa theo vị trí, không chọn pivot ngẫu nhiên.
2. Sắp xếp đệ quy từng nửa.
3. Trộn hai nửa đã sắp xếp.

Với mô hình so sánh thông thường, merge sort có **trường hợp xấu nhất `O(n log n)`**, nhưng bản cài đặt bằng mảng thường cần thêm bộ nhớ `O(n)`. Khi hệ thống ưu tiên một bảo đảm worst-case rõ ràng, đây có thể là lựa chọn thích hợp hơn quicksort randomized. Tuy nhiên, hiệu năng thực tế còn liên quan đến bộ nhớ đệm, dữ liệu ban đầu, tính ổn định, loại khóa và thư viện được dùng.

## 8. Monte Carlo qua bài toán kiểm tra mẫu dữ liệu

Giả sử một dịch vụ nhận một danh sách sự kiện. Mỗi bản ghi đúng định dạng bắt đầu bằng chuỗi `"OK:"` và có ít nhất một ký tự mã phía sau. Cần kiểm tra danh sách có **bản ghi không hợp lệ** hay không.

Ta xét hai yêu cầu khác nhau:

**Yêu cầu A — xác minh hoàn toàn:** kết luận chính xác “toàn bộ bản ghi đều hợp lệ” bằng cách kiểm tra tất cả bản ghi.

**Yêu cầu B — rà soát nhanh theo mẫu:** kiểm tra `k` vị trí được chọn ngẫu nhiên và báo nếu gặp lỗi; nếu chưa gặp lỗi thì chỉ trả “không phát hiện lỗi trong mẫu”. Đây là báo cáo **xác suất**, không phải bằng chứng rằng cả tập đều đúng.

### 8.1. Phiên bản xác định: kiểm tra toàn bộ

```python
from collections.abc import Sequence


def record_valid(record: str) -> bool:
    return (
        isinstance(record, str)
        and record.startswith("OK:")
        and len(record) > 3
    )


def audit_all(records: Sequence[str]) -> bool:
    """True khi và chỉ khi mọi bản ghi đều đúng định dạng."""
    return all(record_valid(record) for record in records)


assert audit_all(["OK:e1", "OK:e2"]) is True
assert audit_all(["OK:e1", "BAD:e2"]) is False
assert audit_all([]) is True  # Mọi phần tử của tập rỗng đều thỏa.
```

Chạy một lượt với `n` bản ghi: thời gian xấu nhất `O(n)`, bộ nhớ phụ `O(1)` nếu dữ liệu đã có sẵn dưới dạng truy cập tuần tự. Hàm `all` có thể dừng sớm ngay khi phát hiện bản ghi sai.

### 8.2. Phiên bản ngẫu nhiên: lấy mẫu có hoàn lại

Trong mỗi lượt, chọn ngẫu nhiên đều một vị trí trong `0..n−1`. Mỗi lần chọn **độc lập**, một vị trí có thể được chọn lại nhiều lần: đó là **lấy mẫu có hoàn lại** (*sampling with replacement*).

```python
import random
from collections.abc import Sequence


def audit_sample(
    records: Sequence[str], sample_count: int, rng: random.Random
) -> str:
    """Kiểm tra nhanh; không cam kết mọi bản ghi đều hợp lệ."""
    if (
        isinstance(sample_count, bool)
        or not isinstance(sample_count, int)
        or sample_count < 0
    ):
        raise ValueError("sample_count phải là số nguyên không âm")

    n = len(records)
    if n == 0:
        return "EMPTY"
    if sample_count == 0:
        return "NO_SAMPLE"

    for _ in range(sample_count):
        index = rng.randrange(n)
        if not record_valid(records[index]):
            return "VIOLATION_FOUND"

    return "NONE_FOUND_IN_SAMPLE"


records = ["OK:e1", "OK:e2", "BAD:e3", "OK:e4"]

assert audit_all(records) is False
assert audit_sample([], 5, random.Random(12)) == "EMPTY"
assert audit_sample(records, 0, random.Random(12)) == "NO_SAMPLE"
assert (
    audit_sample(["OK:e1"], 4, random.Random(12))
    == "NONE_FOUND_IN_SAMPLE"
)
```

Hàm được thiết kế để **không bao giờ** trả `"ALL_VALID"` chỉ vì các mẫu đều hợp lệ. Nếu nhận `"VIOLATION_FOUND"` thì có bằng chứng chắc chắn có ít nhất một lỗi, **giả sử hàm `record_valid` đúng**. Nếu trả `"NONE_FOUND_IN_SAMPLE"` thì vẫn có khả năng các vị trí chưa chọn chứa lỗi.

**Độ phức tạp:** sau khi biết `n` và với phép truy cập vị trí `O(1)`, chi phí kiểm tra nhiều nhất `O(k)` lần chọn/đối chiếu, bộ nhớ phụ `O(1)`. Khi số mẫu `k` nhỏ hơn rất nhiều `n`, cách lấy mẫu có thể tiết kiệm công việc, **nhưng đổi lại không bảo đảm kiểm tra hết dữ liệu**.

## 9. Tính xác suất bỏ sót: định lượng thay vì đoán

Giả sử danh sách có `n` bản ghi và đúng `b` bản ghi không hợp lệ, với `0 ≤ b ≤ n`. Gọi:

```text
p = b/n
```

`p` là **tỷ lệ bản ghi lỗi** trong danh sách cố định.

Nếu một lượt lấy mẫu chọn đều một vị trí, xác suất **không** gặp lỗi là `1−p`. Với `k` lượt chọn **độc lập có hoàn lại**:

**Xác suất bỏ sót hoàn toàn lỗi sau `k` mẫu là `(1−p)^k`.**

| Tỷ lệ lỗi p | Số lượt lấy mẫu k | Xác suất chưa thấy lỗi |
| --- | --- | --- |
| 20% | 1 | `0,8 = 80%` |
| 20% | 5 | `0,8⁵ ≈ 32,768%` |
| 20% | 10 | `0,8¹⁰ ≈ 10,74%` |
| 10% | 10 | `0,9¹⁰ ≈ 34,87%` |
| 10% | 44 | `0,9⁴⁴ ≈ 0,97%` |

Phần trăm thể hiện **khả năng bỏ sót nếu tỷ lệ lỗi đúng như giả định**, không phải tỷ lệ phần mềm “chắc chắn đúng”. Nếu lỗi hiếm hơn, xác suất bỏ sót sẽ lớn hơn cho cùng số mẫu.

### 9.1. Chọn số mẫu theo mục tiêu xác suất

Nếu chỉ cần phát hiện khi tỷ lệ lỗi **ít nhất `p₀ > 0`**, và muốn xác suất bỏ sót không vượt `δ`, hãy chọn `k` sao cho:

```text
(1 - p₀)^k ≤ δ

Suy ra:
k ≥ ln(δ) / ln(1 - p₀)
```

Trong đó `0 < p₀ < 1` và `0 < δ < 1`; lấy **làm tròn lên** để có số mẫu nguyên.

Ví dụ, muốn xác suất bỏ sót dưới 1% nếu có **ít nhất 10%** bản ghi lỗi:

```text
p₀ = 0,10
δ  = 0,01
k ≥ ln(0,01) / ln(0,90) ≈ 43,71

Chọn k = 44 mẫu.
```

Nếu chỉ có **một** lỗi trong một triệu bản ghi, tỷ lệ `p` rất nhỏ; 44 mẫu không thể bảo đảm cơ hội phát hiện cao. Vì vậy, **phải gắn xác suất với giả định về dữ liệu**, thay vì nói mơ hồ “thử 44 lần là đủ an toàn”.

### 9.2. Có hoàn lại và không hoàn lại không giống nhau

Khi lấy mẫu **không hoàn lại**, không chọn lại vị trí đã kiểm tra. Nếu `k ≤ n−b`, xác suất không chọn phải bản ghi lỗi là:

```text
C(n-b, k) / C(n, k)
```

với `C(n,k)` là số cách chọn k vị trí từ n vị trí. Nếu `k > n−b` và `b > 0`, chắc chắn phải gặp ít nhất một bản ghi lỗi, nên xác suất bỏ sót bằng 0.

Không nên dùng công thức `(1−p)^k` của **lấy mẫu độc lập có hoàn lại** cho một thuật toán **không hoàn lại** mà không nêu rõ đang dùng phép xấp xỉ hoặc một chặn phù hợp.

### 9.3. Kết quả sai theo một phía

Đối với hàm `audit_sample`:

- Khi báo **có lỗi**, đó là kết luận đúng nếu hàm kiểm tra bản ghi đúng.
- Khi báo **không tìm thấy lỗi trong mẫu**, danh sách thực tế vẫn có thể chứa lỗi.

Đây là **sai số một phía** (*one-sided error*): thuật toán chỉ có thể bỏ sót lỗi, không tự bịa ra một lỗi từ một bản ghi hợp lệ. Các thuật toán Monte Carlo khác có thể có sai số **hai phía** tùy bài toán.

## 10. Khuếch đại xác suất thành công

Một chiến lược hay gặp là **chạy thêm nhiều lần thử độc lập** để giảm xác suất sai:

```text
Một lần bỏ sót với xác suất q.
k lần thử độc lập đều bỏ sót với xác suất q^k.
```

Tuy nhiên, cần hiểu chính xác chữ **độc lập**:

- Nếu mọi lần dùng **cùng một mẫu cố định**, lặp lại kiểm tra không giúp khám phá vị trí mới; xác suất bỏ sót **không** tự giảm theo công thức `q^k`.
- Nếu các lần chọn được thực hiện ngẫu nhiên độc lập với phân bố đã nêu, có thể nhân các xác suất phù hợp.
- Nếu dữ liệu thay đổi trong lúc lấy mẫu, phép tính dựa trên một tập dữ liệu cố định có thể không còn áp dụng.

Với phép thử có thể **sai cả hai phía**, cách gộp kết quả (đa số phiếu, lấy trung vị, kiểm chứng lại) phụ thuộc loại sai và các giả định xác suất. Không thể nói “chạy nhiều lần rồi lấy kết quả thường gặp nhất sẽ luôn đúng”.

### 10.1. Phân biệt tự kiểm chứng và chọn theo đa số

Một số thuật toán có thể **kiểm tra nhanh** rằng đáp án ứng viên là hợp lệ, dù tìm đáp án bằng ngẫu nhiên. Khi đó có thể lặp lại cho đến khi tìm ứng viên đạt kiểm tra, nhưng còn phải chứng minh việc kiểm tra **đủ mạnh để đảm bảo đúng** và xác suất dừng. Đó là kiểu thiết kế có thể mang tính **Las Vegas**.

Ngược lại, nếu chỉ chọn đáp án được nhiều lần ngẫu nhiên đồng ý mà **không thể chứng minh đáp án ấy đúng**, ta đang quản lý **rủi ro xác suất**, không biến một thuật toán Monte Carlo thành thuật toán chắc chắn đúng bằng cách đổi tên.

## 11. Bộ sinh số giả ngẫu nhiên, seed và khả năng tái hiện

Máy tính thông thường tạo các lựa chọn ngẫu nhiên thông qua **bộ sinh số giả ngẫu nhiên** (*pseudorandom number generator — PRNG*). PRNG sinh chuỗi có tính chất thống kê thích hợp từ **trạng thái nội bộ**, thường được khởi tạo bằng một **seed**.

Ví dụ Python:

```python
import random

rng_a = random.Random(2026)
rng_b = random.Random(2026)

draws_a = [rng_a.randrange(100) for _ in range(5)]
draws_b = [rng_b.randrange(100) for _ in range(5)]

assert draws_a == draws_b  # Cùng seed, cùng cách gọi, tái hiện lựa chọn.
```

**Ý nghĩa của seed:** nếu muốn tái hiện lỗi do chuỗi lựa chọn pivot hiếm gặp, có thể lưu seed, phiên bản môi trường và đầu vào thử nghiệm. Khi chạy lại **cùng trình sinh với cùng seed và cùng thứ tự gọi**, ta thường nhận cùng chuỗi lựa chọn.

Một PRNG là **xác định khi biết trạng thái/seed**, nhưng thuật toán sử dụng các lựa chọn từ PRNG vẫn được nghiên cứu trong mô hình randomized khi seed được coi là được lấy theo một phân bố phù hợp. Hai cách nhìn không mâu thuẫn: **mức mô hình hóa khác nhau**.

### 11.1. Điều seed không bảo đảm

- Seed cố định **không bảo đảm** các lựa chọn “đủ ngẫu nhiên” cho mọi mục tiêu.
- Seed cố định **không có nghĩa** đã thử đủ các kịch bản; một seed chỉ tạo **một chuỗi lựa chọn**.
- Cùng seed nhưng **thay đổi thuật toán, thứ tự gọi PRNG hoặc môi trường** có thể làm chuỗi sự kiện xử lý khác.
- PRNG thống kê thông thường **không thích hợp** để sinh khóa, token đăng nhập, mật khẩu dùng một lần hoặc giá trị phải chống dự đoán.

Với yêu cầu bảo mật, cần nguồn ngẫu nhiên **dành cho mật mã** (*cryptographically secure RNG*, CSPRNG) theo API và tiêu chuẩn hệ thống; trong Python thường cân nhắc `secrets` hoặc các API mật mã tương ứng, thay vì `random.Random`. **Tính đúng của một thuật toán randomized trong mô hình toán học không tự bảo đảm an toàn trước kẻ tấn công biết hoặc đoán được seed.**

## 12. Đầu vào đối nghịch và cách dùng ngẫu nhiên

Một thuật toán xác định có thể gặp đầu vào được sắp đặt để kích hoạt worst-case. Ví dụ, quicksort chọn phần tử cuối trên danh sách đã sắp xếp có thể rơi vào chuỗi phân hoạch rất lệch.

Với randomized quicksort, nếu **đầu vào được cố định trước khi lựa chọn pivot** và pivot được lấy ngẫu nhiên đủ tốt, thời gian kỳ vọng thường là `O(n log n)` ngay cả khi đầu vào do đối phương lựa chọn.

Tuy nhiên, nếu kẻ tấn công có thể **biết seed, dự đoán các lần chọn hoặc thích ứng với từng quyết định**, những giả định của phân tích có thể không còn đúng. Khi có rủi ro bị tấn công từ bên ngoài, phải quan tâm đến mô hình đối thủ (*threat model*), không chỉ so sánh trung bình và worst-case trên dữ liệu thử thông thường.

### 12.1. Randomization không thay thế kiểm tra điều kiện

Dùng ngẫu nhiên để chọn mẫu dữ liệu đầu vào **không phù hợp** nếu yêu cầu bảo mật là “không chấp nhận bất kỳ bản ghi sai nào”. Trong ví dụ kiểm tra sự kiện, kiểm tra mẫu chỉ phù hợp cho **quan sát chất lượng thống kê**, không được dùng thay kiểm tra dữ liệu bắt buộc trước khi ghi giao dịch.

Với các tác vụ như thanh toán, phân quyền, đối chiếu số dư hoặc xác minh chữ ký, hãy tách:

- Các **điều kiện đúng bắt buộc** phải kiểm chứng chắc chắn theo giao thức.
- Các phép **ước lượng, giám sát hoặc chọn lịch xử lý** có thể sử dụng ngẫu nhiên nếu rủi ro được đặc tả rõ.

Đây là một quyết định ở **cấp yêu cầu**, không chỉ là lựa chọn thuật toán nhanh hay chậm.

## 13. Kiểm thử thuật toán xác định và randomized

### 13.1. Kiểm thử đầu ra của thuật toán xác định

Với một hàm tìm phần tử:

1. Trường hợp rỗng.
2. Phần tử ở đầu, giữa, cuối.
3. Phần tử vắng mặt.
4. Dữ liệu trùng.
5. Dữ liệu dài và các biên của kiểu.

Nếu môi trường và đầu vào được giữ cố định, kết quả không phụ thuộc seed. Phép kiểm thử kiểm chứng các **thuộc tính mong đợi**, không chỉ một đầu ra mẫu.

### 13.2. Kiểm thử randomized Las Vegas

Với randomized quicksort, ta có thể kiểm tra **bất biến kết quả** qua nhiều seed:

```python
import random

test_cases = [
    [],
    [5],
    [3, 1, 2],
    [1, 1, 1, 1],
    [9, -1, 0, 2, 2, 8],
    list(range(20)),
    list(range(19, -1, -1)),
]

for case in test_cases:
    expected = sorted(case)
    for seed in range(20):
        got = randomized_quicksort(case, random.Random(seed))
        assert got == expected
```

Các ca kiểm thử với nhiều seed giúp phát hiện lỗi phân hoạch chỉ xuất hiện ở một số lựa chọn pivot. Nhưng **20 seed không phải chứng minh toán học** cho mọi chuỗi ngẫu nhiên; chứng minh tính đúng cần dựa vào lập luận quy nạp ở mục 7.3.

Khi đo hiệu năng, không chỉ báo số trung bình: nên ghi **kích thước dữ liệu, cách sinh dữ liệu, số lần chạy, nguồn ngẫu nhiên và độ phân tán**. Số lần chạy ít hoặc một dữ liệu “đẹp” có thể gây kết luận sai.

### 13.3. Kiểm thử randomized Monte Carlo

Cần kiểm tra:

- **Đúng một phía:** nếu `audit_sample` phát hiện vi phạm thì thật sự có bản ghi sai.
- **Kịch bản không có lỗi:** mọi mẫu kiểm tra đều hợp lệ, không có phát hiện sai.
- **Độ nhạy thống kê:** với nhiều lần thử độc lập trên một dữ liệu có tỷ lệ lỗi đã biết, tần suất bỏ sót có hợp lý so với `(1−p)^k` không?
- **Các biên:** danh sách rỗng, `k=0`, `k>n` với lấy mẫu có hoàn lại, `k` âm, dữ liệu thiếu/sai kiểu.

Ví dụ phép thử thống kê minh họa (không phải bằng chứng hình thức):

```python
import random

sample_data = ["BAD:0"] + [f"OK:{i}" for i in range(1, 10)]
# Có 1 lỗi / 10 bản ghi; mỗi mẫu có xác suất gặp lỗi là 0,1.

failures_to_detect = 0
trials = 1000
samples_per_trial = 5
rng = random.Random(2026)

for _ in range(trials):
    result = audit_sample(sample_data, samples_per_trial, rng)
    if result == "NONE_FOUND_IN_SAMPLE":
        failures_to_detect += 1

observed_rate = failures_to_detect / trials
theoretical_rate = 0.9 ** samples_per_trial
print("Tỷ lệ bỏ sót quan sát:", observed_rate)
print("Xác suất bỏ sót lý thuyết:", theoretical_rate)
```

Tần suất quan sát **không nhất thiết trùng** xác suất lý thuyết, nhất là với số lần thử ít. Không nên viết một kiểm thử cứng kiểu `assert observed_rate == theoretical_rate` vì hai đại lượng có bản chất khác nhau. Khi cần một kiểm thử thống kê tự động, phải thiết kế ngưỡng sai khác và kiểm soát rủi ro kiểm thử thất bại ngẫu nhiên.

## 14. Cách mô tả xác suất trong đặc tả

Một đặc tả mơ hồ:

> “Kiểm tra ngẫu nhiên dữ liệu để đảm bảo không có lỗi.”

Phát biểu này sai về mức bảo đảm: **kiểm tra một phần không chứng minh toàn bộ dữ liệu không có lỗi**.

Một đặc tả có thể kiểm thử:

> “Hệ thống lấy `k=44` mẫu độc lập, đồng đều, có hoàn lại từ danh sách sự kiện cố định. Nếu phát hiện bất kỳ sự kiện sai định dạng nào, trả `VIOLATION_FOUND`. Nếu không phát hiện, trả `NONE_FOUND_IN_SAMPLE`. Khi tỷ lệ sự kiện lỗi ít nhất 10%, xác suất không phát hiện sau 44 lần thử không vượt khoảng 1%, theo mô hình chọn mẫu đã mô tả.”

Phải bổ sung quy tắc xử lý danh sách rỗng, dữ liệu thay đổi trong khi kiểm tra, định danh sự kiện và nguồn ngẫu nhiên. Nếu là yêu cầu kiểm toán pháp lý hoặc bảo mật đòi hỏi 100% trường hợp sai phải bị chặn, cách kiểm tra lấy mẫu **không đáp ứng** yêu cầu đó.

### 14.1. Các thông số cần có

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Đối tượng kiểm tra | Mỗi phần tử của tập là bản ghi, giao dịch, sự kiện hay người dùng? |
| Phân bố chọn | Đều hay có trọng số? Có hoàn lại không? |
| Số lần thử | Cố định k hay dừng sau một điều kiện? |
| Định nghĩa sai | Thế nào là vi phạm? Có thể kiểm tra chắc chắn ở một mẫu không? |
| Sai số | Sai một phía hay hai phía? |
| Bảo đảm | Xác suất được chặn theo giả định nào và với mức `δ` nào? |
| Dữ liệu | Có cố định trong lúc kiểm tra, hay thay đổi theo thời gian? |
| Khả năng tái hiện | Cần lưu seed, phiên bản dữ liệu, tham số và kết quả gì? |

Một thuật toán randomized được sử dụng có trách nhiệm phải có **hợp đồng xác suất**, tương tự một hàm xác định có tiền điều kiện và hậu điều kiện.

## 15. Ứng dụng trong cấu trúc dữ liệu, mạng và hệ thống

### 15.1. Thuật toán và cấu trúc dữ liệu

- **Randomized quicksort:** chọn pivot ngẫu nhiên để giảm phụ thuộc vào thứ tự dữ liệu đã biết.
- **Randomized quickselect:** chọn pivot ngẫu nhiên để tìm phần tử thứ `k` theo thứ tự; có thời gian kỳ vọng tuyến tính trong mô hình phổ biến, nhưng vẫn có worst-case bậc hai.
- **Randomized hashing:** dùng một họ hàm băm và chọn ngẫu nhiên một hàm để kiểm soát phân bố va chạm theo giả định nhất định; khác với việc dùng một hàm băm cố định và tuyên bố va chạm không thể xảy ra.
- **Reservoir sampling:** chọn mẫu đều từ một luồng dữ liệu khi không biết trước hoặc không thể lưu toàn bộ dữ liệu; kết quả đúng là một **phân bố mẫu**.

Với các thuật toán trên, cần xét **mục tiêu cụ thể**: sắp xếp đúng, tìm phần tử thứ k đúng, giữ xác suất va chạm thấp, hay lấy mẫu không thiên lệch.

### 15.2. Mạng và các hệ thống phân tán

Ngẫu nhiên đôi khi được dùng để **rải thời điểm thử lại** (*randomized backoff/jitter*) khi nhiều máy cùng gửi yêu cầu. Nếu mọi máy thử lại cùng một khoảng thời gian cố định sau lỗi, chúng có thể tiếp tục xung đột hoặc tạo đỉnh tải lặp lại. Thêm độ lệch ngẫu nhiên có thể giảm khả năng đồng bộ bất lợi.

Tuy vậy, randomized backoff **không** bảo đảm mạng sẽ hồi phục hay mọi yêu cầu sẽ thành công. Cần thêm giới hạn số lần thử, timeout, xử lý idempotency và giám sát. Đây là ví dụ ngẫu nhiên hỗ trợ vận hành, không thay thế các bảo đảm nhất quán.

### 15.3. Cơ sở dữ liệu và xử lý dữ liệu

Các hệ thống phân tích có thể dùng **lấy mẫu ngẫu nhiên** để ước lượng tỷ lệ lỗi hoặc phân phối giá trị trên dữ liệu rất lớn. Khi đó, tính đại diện của mẫu và khả năng suy rộng còn phụ thuộc vào **cách chọn mẫu, phân tầng dữ liệu, dữ liệu thiếu và sai lệch nguồn**.

Đối với các thao tác bắt buộc chính xác như đối chiếu khóa ngoại, chống ghi trùng hoặc kiểm tra giới hạn số dư, **lấy mẫu Monte Carlo không phải thay thế hợp lệ**. Quy tắc đúng cần được thực thi tại nơi có thể bảo đảm tính nguyên tử và toàn vẹn dữ liệu.

## 16. Những hiểu nhầm cần tránh

| Nhận định sai hoặc thiếu | Điều cần phân biệt |
| --- | --- |
| “Randomized nghĩa là kết quả lần nào cũng khác.” | Quicksort randomized có thể chọn pivot khác nhưng luôn trả cùng dãy đã sắp xếp. |
| “Thuật toán xác định luôn đúng.” | Xác định chỉ nói về quy trình chọn bước, không tự chứng minh tính đúng. |
| “Đầu vào ngẫu nhiên biến mọi thuật toán thành randomized.” | Ngẫu nhiên trong đầu vào khác ngẫu nhiên nội bộ thuật toán. |
| “Thời gian kỳ vọng tốt nghĩa là không bao giờ chậm.” | Kỳ vọng `O(n log n)` vẫn có thể đi kèm worst-case `O(n²)`. |
| “Chạy 100 seed thì đã chứng minh randomized quicksort đúng.” | Kiểm thử tăng độ tin cậy, nhưng không thay chứng minh cho mọi lựa chọn. |
| “Không tìm thấy lỗi trong mẫu là mọi bản ghi đều đúng.” | Đây là kết luận không được phép; phải báo “không phát hiện trong mẫu”. |
| “Chạy lại cùng seed nhiều lần là nhiều thử nghiệm độc lập.” | Cùng seed và chuỗi gọi tái hiện cùng các lựa chọn. |
| “Lấy thêm mẫu luôn giảm xác suất bỏ sót theo `q^k`.” | Cần giả định các lần thử độc lập và mô hình xác suất đúng. |
| “Dùng `random.Random` để tạo token bảo mật là đủ.” | PRNG thông thường không thay thế CSPRNG. |
| “Một thuật toán randomized có sai số 1% trên mọi dữ liệu.” | Phải nêu rõ mô hình, tham số và giả định; ví dụ kiểm tra mẫu phụ thuộc tỷ lệ lỗi. |
| “BFS/DFS dùng dữ liệu ngẫu nhiên sẽ tìm đường ngắn nhất có trọng số.” | Tính chất thuật toán phụ thuộc cấu trúc bài toán; ngẫu nhiên không tự sửa điều kiện áp dụng. |

## 17. Bài tập có đáp án và hướng dẫn

### Bài 1 — Phân loại thuật toán

**Đề:** Phân loại ba quy trình:

1. Duyệt mảng từ trái sang phải để tìm giá trị lớn nhất.
2. Sắp xếp bằng quicksort, mỗi lần chọn đều một pivot ngẫu nhiên rồi phân hoạch đúng.
3. Chọn 10 bản ghi ngẫu nhiên có hoàn lại và kết luận “không phát hiện lỗi” nếu không gặp bản ghi sai.

**Đáp án:** (1) xác định; (2) randomized **Las Vegas** trong mô hình này vì trả sắp xếp đúng, thời gian thay đổi theo pivot; (3) randomized **Monte Carlo** nếu dùng kết quả mẫu để suy đoán tính hợp lệ toàn bộ, với rủi ro bỏ sót lỗi.

### Bài 2 — Phân biệt kỳ vọng và worst-case

**Đề:** Randomized quicksort có thời gian kỳ vọng `O(n log n)` với một đầu vào cố định. Có thể kết luận mọi lần chạy đều `O(n log n)` không?

**Đáp án:** **Không.** Một chuỗi lựa chọn pivot rất lệch vẫn có thể tạo thời gian `O(n²)`. Kỳ vọng là trung bình theo phân bố lựa chọn, không phải chặn trên cho từng lượt.

### Bài 3 — Tính xác suất bỏ sót

**Đề:** Có 100 bản ghi, 20 bản ghi lỗi. Lấy ngẫu nhiên có hoàn lại 3 mẫu độc lập. Xác suất không thấy lỗi là bao nhiêu?

**Đáp án:**

```text
p = 20/100 = 0,2
Pr(bỏ sót) = (1-0,2)^3 = 0,8^3 = 0,512 = 51,2%
```

Mặc dù kiểm tra ba lần, khả năng bỏ sót vẫn còn lớn. Với yêu cầu **phát hiện chắc chắn** mọi lỗi, lấy mẫu không phù hợp.

### Bài 4 — Lấy mẫu không hoàn lại

**Đề:** Có 5 bản ghi, trong đó 1 bản lỗi. Chọn đều 2 bản **khác nhau** để kiểm tra. Xác suất bỏ sót là bao nhiêu?

**Đáp án:** Có 4 bản tốt. Số cách chọn hai bản bất kỳ là `C(5,2)=10`; số cách chọn hai bản tốt là `C(4,2)=6`. Xác suất bỏ sót = `6/10 = 60%`. Nếu lấy mẫu **có hoàn lại** hai lần, xác suất bỏ sót sẽ là `(4/5)² = 64%`. Hai mô hình khác nhau.

### Bài 5 — Tính số mẫu

**Đề:** Nếu tỷ lệ lỗi ít nhất 10%, cần bao nhiêu lượt mẫu **độc lập có hoàn lại** để xác suất bỏ sót không quá 1%?

**Đáp án:** Cần `k ≥ ln(0,01)/ln(0,9) ≈ 43,71`, nên lấy **44** mẫu. Phải nêu rõ giả định tỷ lệ lỗi tối thiểu; nếu tỷ lệ lỗi thấp hơn, bảo đảm này không còn đúng.

### Bài 6 — Phát hiện lỗi đặc tả

**Đề:** Một nhóm viết: “Hệ thống chỉ kiểm tra 30 bản ghi ngẫu nhiên, nếu đều hợp lệ thì cho phép nhập toàn bộ danh sách vào cơ sở dữ liệu mà không kiểm tra gì thêm.” Có thể chứng minh tất cả bản ghi hợp lệ không?

**Đáp án:** Không. Lấy mẫu chỉ ước lượng khả năng phát hiện lỗi theo phân bố và tỷ lệ lỗi. Nếu yêu cầu không cho phép bản ghi sai, phải áp dụng kiểm tra đầu vào bắt buộc cho **mọi bản ghi** hoặc thực thi ràng buộc tương đương tại nơi lưu dữ liệu.

### Bài 7 — Seed và tái hiện lỗi

**Đề:** Hai lần chạy randomized quicksort dùng cùng dữ liệu và cùng seed. Có bảo đảm nhận cùng kết quả không? Có bảo đảm mọi bước giống nhau không?

**Đáp án:** Nếu thuật toán đúng, kết quả sắp xếp giống nhau **ngay cả khi seed khác**. Với cùng triển khai PRNG, seed và thứ tự gọi như nhau, có thể tái hiện cùng chuỗi pivot; nhưng thay thuật toán, thứ tự gọi hoặc môi trường có thể làm quá trình khác. Seed không thay thế chứng minh tính đúng.

### Bài 8 — Chọn chiến lược theo yêu cầu

**Đề:** Hãy chọn giải pháp phù hợp cho ba tình huống:

1. Sắp xếp một danh sách lớn, chấp nhận thay đổi thời gian xử lý nhưng yêu cầu kết quả chính xác.
2. Rà soát nhanh tỷ lệ dữ liệu lỗi trên hàng triệu bản ghi, có ngân sách kiểm tra giới hạn.
3. Kiểm tra một lệnh chuyển tiền có hợp lệ trước khi ghi sổ.

**Đáp án tham khảo:** (1) có thể chọn randomized quicksort Las Vegas hoặc thuật toán sắp xếp xác định phù hợp; (2) có thể dùng Monte Carlo/lấy mẫu **nếu** đặc tả rõ xác suất và mục tiêu thống kê; (3) phải xác minh các điều kiện toàn vẹn **đúng chắc chắn**, không thay bằng kiểm tra lấy mẫu. Việc chọn cấu trúc dữ liệu, transaction và loại bộ sinh ngẫu nhiên vẫn cần đánh giá riêng.

## 18. Quy trình lựa chọn một thuật toán randomized

Trước khi dùng ngẫu nhiên, hãy thực hiện lần lượt:

1. **Phát biểu đầu ra cần đúng theo nghĩa nào.** Là một đáp án duy nhất, một trong nhiều đáp án hợp lệ hay một mẫu phải theo phân bố?
2. **Xác định rủi ro cho phép.** Có được trả đáp án sai không? Nếu có, sai một phía hay hai phía, với xác suất tối đa bao nhiêu?
3. **Xác định nguồn ngẫu nhiên.** Lựa chọn nào lấy đều, lấy có trọng số hay phụ thuộc trạng thái? Có độc lập giữa các lần không?
4. **Ghi rõ miền đầu vào.** Dữ liệu có thể bị đối thủ chọn, bị trùng, bị thay đổi trong khi chạy hay có giới hạn kích thước nào?
5. **Phân tích tính đúng hoặc xác suất sai.** Với Las Vegas, chứng minh mọi lựa chọn đều cho kết quả đúng; với Monte Carlo, chứng minh hoặc ước lượng chặn sai số theo giả định.
6. **Phân tích chi phí.** Worst-case, kỳ vọng, bộ nhớ, xác suất chạy lâu và chi phí tạo lựa chọn ngẫu nhiên.
7. **Thiết kế kiểm thử.** Ca biên, nhiều seed, bất biến, kiểm thử thống kê và khả năng ghi lại dữ liệu/seed để tái hiện.
8. **Xem xét triển khai và bảo mật.** PRNG/CSPRNG, giới hạn thời gian, xử lý lỗi, môi trường cạnh tranh tài nguyên và dữ liệu đồng thời.

### Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Xác định | Đầu vào và trạng thái cố định → bước tiếp theo được xác định. |
| Randomized | Thuật toán chủ động sử dụng lựa chọn ngẫu nhiên nội bộ. |
| Las Vegas | Không trả đáp án sai theo hợp đồng; chi phí có thể ngẫu nhiên. |
| Monte Carlo | Có thể có xác suất sai theo mô hình và tham số đã nêu. |
| Worst-case | Chặn chi phí trong tình huống tệ nhất của phạm vi xét. |
| Expected time | Kỳ vọng theo phân bố ngẫu nhiên **được chỉ định**. |
| Seed | Khởi tạo PRNG, hữu ích để tái hiện một chuỗi lựa chọn. |
| Xác suất bỏ sót mẫu | Với lỗi chiếm tỷ lệ p, k lượt độc lập có hoàn lại: `(1−p)^k`. |
| Khuếch đại | Thử thêm có thể giảm rủi ro nếu các giả định độc lập phù hợp. |
| CSPRNG | Nguồn ngẫu nhiên cho yêu cầu an toàn mật mã; khác PRNG thông thường. |

## 19. Kết luận

**Thuật toán xác định** chọn mỗi bước dựa trên đầu vào và trạng thái đã được quy định. **Thuật toán randomized** thêm những quyết định dựa trên ngẫu nhiên, có thể thay đổi cách thực hiện mà không thay đổi kết quả đúng, hoặc tạo ra một sự đánh đổi giữa chi phí và xác suất sai.

Quicksort chọn pivot ngẫu nhiên minh họa **Las Vegas**: kết quả sắp xếp luôn đúng theo mô hình, thời gian kỳ vọng tốt nhưng vẫn có worst-case bậc hai. Kiểm tra dữ liệu bằng mẫu minh họa **Monte Carlo**: số lượt kiểm tra có thể nhỏ hơn kích thước dữ liệu, nhưng “không phát hiện lỗi” không chứng minh “không có lỗi”. Tính xác suất chính xác yêu cầu nêu rõ **phân bố mẫu, tính độc lập và tỷ lệ lỗi giả định**.

Khi áp dụng vào hệ thống thực, câu hỏi cần đặt trước hết không phải “có dùng random để nhanh hơn được không?”, mà là: **cần bảo đảm điều gì, rủi ro nào được chấp nhận, thời gian/bộ nhớ được đo thế nào và nguồn ngẫu nhiên có phù hợp với mục đích không?** Đó là nền tảng để chọn thuật toán có cơ sở toán học, triển khai có thể kiểm thử và bảo vệ được các yêu cầu nghiệp vụ.
