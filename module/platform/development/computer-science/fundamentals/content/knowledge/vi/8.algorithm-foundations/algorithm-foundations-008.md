# Duyệt tuần tự, tìm kiếm và tích lũy kết quả

Khi một hệ thống nhận danh sách đơn hàng, sự kiện mạng hoặc điểm bài kiểm tra, câu hỏi thường rất cụ thể: “Có đơn hàng nào cần xử lý?”, “Đơn hàng đầu tiên đạt ngưỡng nằm ở đâu?”, “Có bao nhiêu đơn đã thanh toán?”, “Tổng doanh thu là bao nhiêu?”. Trước khi dùng cấu trúc dữ liệu phức tạp, ta có thể giải rất nhiều câu hỏi bằng một kỹ thuật nền tảng: **duyệt từng phần tử theo thứ tự, kiểm tra điều kiện và cập nhật kết quả**.

Ba thao tác cốt lõi của bài này là **duyệt tuần tự** (*sequential traversal*), **tìm kiếm tuyến tính** (*linear search*) và **tích lũy** (*accumulation*). Hiểu chúng giúp xây dựng thuật toán rõ ràng, chứng minh tính đúng, ước lượng độ phức tạp, đồng thời nhận diện những trường hợp mà truy vấn cơ sở dữ liệu, lập chỉ mục hoặc xử lý theo luồng hiệu quả hơn việc tải toàn bộ dữ liệu vào bộ nhớ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả một vòng duyệt tuần tự bằng giả mã, sơ đồ và chương trình; phân biệt phần tử, chỉ số và thứ tự duyệt.
2. Thiết kế tìm kiếm phần tử đầu tiên, kiểm tra có tồn tại và tìm toàn bộ phần tử thỏa điều kiện.
3. Tích lũy các đại lượng như số lượng, tổng, giá trị nhỏ nhất/lớn nhất và danh sách kết quả.
4. Chọn giá trị khởi tạo và cách cập nhật **biến tích lũy** phù hợp, nhất là khi danh sách rỗng.
5. Chứng minh tính đúng bằng **bất biến vòng lặp**, điều kiện dừng và lập luận trên tiền tố đã xử lý.
6. Phân tích thời gian **O(n)**, bộ nhớ **O(1)** hoặc **O(k)**, phân biệt tìm kiếm có dừng sớm với phép tổng hợp phải xem toàn bộ đầu vào.
7. Nhận biết những lỗi thường gặp khi dữ liệu thiếu, trùng, không đúng thứ tự hoặc đến từ cơ sở dữ liệu và API.

## 1. Bài toán xuyên suốt: tổng hợp đơn hàng

Một cửa hàng có danh sách sáu đơn hàng theo **thứ tự mà hệ thống cần xử lý**. Mỗi đơn có mã, trạng thái và số tiền tính bằng đồng Việt Nam (VND).

| Vị trí (từ 0) | Mã đơn | Trạng thái | Số tiền (VND) |
| ---: | --- | --- | ---: |
| 0 | DH001 | PAID | 250.000 |
| 1 | DH002 | PENDING | 950.000 |
| 2 | DH003 | PAID | 700.000 |
| 3 | DH004 | PAID | 500.000 |
| 4 | DH005 | CANCELLED | 300.000 |
| 5 | DH006 | PAID | 125.000 |

Trong bài, quy ước:

- **PAID:** đã thanh toán; **PENDING:** chờ thanh toán; **CANCELLED:** đã hủy.
- Chỉ đơn **PAID** được tính vào **tổng tiền đã thanh toán**.
- Đơn “giá trị cao” là đơn **PAID** có số tiền **từ 500.000 VND trở lên**.
- Mỗi hàng thể hiện một đơn riêng; mã đơn là duy nhất trong dữ liệu mẫu.
- Thứ tự danh sách đã được xác lập trước. “Đầu tiên” nghĩa là **xuất hiện sớm nhất trong thứ tự duyệt**, không tự động có nghĩa thời điểm thanh toán sớm nhất.
- Số tiền là **số nguyên không âm**; bài toán này chưa tính hoàn tiền, chiết khấu, thuế hay thay đổi trạng thái sau khi lấy dữ liệu.

Ta muốn thu được:

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Có đơn PAID giá trị từ 500.000 không? | Có |
| Đơn PAID đầu tiên đạt ngưỡng? | DH003 |
| Số đơn PAID? | 4 |
| Tổng tiền của các đơn PAID? | 1.575.000 VND |
| Danh sách mã đơn PAID đạt ngưỡng, giữ thứ tự? | [DH003, DH004] |
| Đơn PAID có số tiền lớn nhất? | DH003, 700.000 VND |
| Trung bình số tiền mỗi đơn PAID? | 393.750 VND |

Những kết quả này là **đáp án tính bằng tay** để đối chiếu với thuật toán. Việc xác định rõ đầu vào, điều kiện và kiểu đầu ra là bước bắt buộc trước khi viết mã.

## 2. Duyệt tuần tự là gì?

**Duyệt tuần tự** nghĩa là xét các phần tử của một tập dữ liệu theo một thứ tự xác định, thường từ đầu đến cuối. Trên một danh sách có n phần tử:

~~~text
VỚI MỖI phần_tử TRONG danh_sách:
    XỬ_LÝ(phần_tử)
~~~

Mỗi lượt lặp xử lý **một phần tử hiện tại** và có thể đọc hoặc cập nhật một **trạng thái tích lũy**. Thuật toán kết thúc sau khi đi qua phần tử cuối, trừ khi có nhánh **dừng sớm**.

### 2.1. Duyệt theo phần tử hay theo chỉ số?

Hai cách viết trong Python:

~~~python
numbers = [7, 4, 9]

# Duyệt trực tiếp giá trị.
for number in numbers:
    print(number)

# Duyệt khi cần cả vị trí.
for index, number in enumerate(numbers):
    print(index, number)
~~~

Kết quả duyệt theo phần tử lần lượt là 7, 4, 9; duyệt bằng `enumerate` trả các cặp (0, 7), (1, 4), (2, 9).

- **Giá trị hiện tại** đủ cho các bài toán tính tổng, đếm theo điều kiện hoặc lọc.
- **Chỉ số** cần khi yêu cầu vị trí, truy cập phần tử bên cạnh hoặc thay thế giá trị tại chỗ.
- Với danh sách Python, chỉ số hợp lệ là từ **0 đến n − 1**, nếu n > 0. Duyệt `range(n)` không truy cập chỉ số n.

Trong các ngôn ngữ khác, cách truy cập theo chỉ số có thể phụ thuộc cấu trúc dữ liệu. Duyệt danh sách liên kết bằng cách lần theo nút khác với truy cập phần tử theo chỉ số của mảng, dù ý tưởng “xét từng phần tử” giống nhau.

### 2.2. Vòng `for`, `while` và điều kiện dừng

~~~python
numbers = [7, 4, 9]

index = 0
while index < len(numbers):
    print(numbers[index])
    index += 1
~~~

Trong ví dụ này, `index` tăng từ 0 tới 3. Trước khi truy cập mỗi phần tử, điều kiện `index < len(numbers)` bảo đảm chỉ số vẫn hợp lệ. Nếu quên `index += 1`, vòng lặp có thể không dừng; nếu dùng `<=`, có thể truy cập vượt giới hạn danh sách.

Với danh sách hữu hạn và không bị thay đổi kích thước trong lúc duyệt, số phần tử **chưa xử lý** giảm một đơn vị sau mỗi lượt; đó là một **biến giảm** giúp lập luận vòng lặp kết thúc.

### 2.3. Luồng xử lý chung

~~~mermaid
flowchart TD
    A["Khởi tạo chỉ số và kết quả"] --> B{"Còn phần tử?"}
    B -- "Không" --> Z["Trả kết quả"]
    B -- "Có" --> C["Đọc phần tử hiện tại"]
    C --> D["Kiểm tra điều kiện"]
    D --> E["Cập nhật kết quả nếu cần"]
    E --> F["Chuyển sang phần tử tiếp"]
    F --> B
~~~

Sơ đồ có thể dùng cho tìm kiếm, đếm, lọc và tính tổng. Những thao tác khác nhau chủ yếu nằm ở **điều kiện** và **quy tắc cập nhật trạng thái**.

## 3. Tìm kiếm tuyến tính: tìm một phần tử thỏa điều kiện

**Tìm kiếm tuyến tính** (*linear search*) kiểm tra các phần tử lần lượt cho đến khi tìm thấy phần tử thỏa **vị từ** (*predicate*), hoặc duyệt hết mà không tìm thấy.

Với đơn hàng, vị từ:

\[
\operatorname{match}(o) =
(o.\text{status}=\text{PAID})
\land(o.\text{amount}\ge 500000).
\]

### 3.1. Tìm phần tử đầu tiên

~~~text
TÌM_ĐẦU_TIÊN(danh_sách, điều_kiện):
    VỚI MỖI phần_tử TRONG danh_sách:
        NẾU điều_kiện(phần_tử):
            TRẢ VỀ phần_tử
    TRẢ VỀ KHÔNG_TÌM_THẤY
~~~

Trong ví dụ: DH001 không đủ ngưỡng; DH002 có số tiền cao nhưng **chưa thanh toán**; DH003 thỏa cả hai điều kiện nên được trả về. Việc duyệt có thể **dừng ngay tại DH003** nếu chỉ cần phần tử đầu tiên.

### 3.2. Tìm có tồn tại hay không

Nếu chỉ hỏi “Có đơn phù hợp không?”, đầu ra là Boolean:

~~~python
def any_paid_high_value(orders, threshold_vnd):
    for order in orders:
        if order.status == "PAID" and order.amount_vnd >= threshold_vnd:
            return True
    return False
~~~

Một nghiệm hợp lệ đã đủ chứng minh câu trả lời **Có**. Ngược lại, muốn trả lời **Không** bằng cách duyệt tuần tự, ta phải xét **tất cả** phần tử có thể thỏa điều kiện.

### 3.3. Tìm một phần tử không giống tìm tất cả

| Yêu cầu | Kết quả | Có được dừng ở phần tử thỏa đầu tiên không? |
| --- | --- | :---: |
| Có tồn tại đơn phù hợp không? | True/False | Có, khi đã tìm thấy |
| Đơn phù hợp đầu tiên là gì? | Một đơn hoặc không có | Có |
| Có bao nhiêu đơn phù hợp? | Số nguyên | Không, nếu cần đếm chính xác |
| Liệt kê mọi đơn phù hợp | Danh sách | Không |
| Đơn phù hợp có số tiền lớn nhất | Một đơn tối ưu | Không, trừ khi có chứng minh/cận cho phép dừng |

Điểm khác biệt này xuất hiện rất thường xuyên khi chuyển **đề bài tự nhiên** thành một thuật toán: “Tìm một” và “tìm tất cả” cần cơ chế dừng khác nhau.

### 3.4. Trường hợp không có kết quả

Nếu không có phần tử thỏa điều kiện, thuật toán nên trả về **một giá trị báo không tìm thấy** rõ ràng, chẳng hạn `None` trong Python. Tránh chọn đại một giá trị như 0 hoặc chuỗi rỗng nếu các giá trị ấy cũng có thể là kết quả hợp lệ.

Nếu kết quả phải có **mã đơn** chứ không phải đối tượng đơn, nên quy định rõ cách báo không tìm thấy và cách xử lý mã rỗng. Với một API, có thể dùng kiểu kết quả tùy chọn (*optional*) hoặc phản hồi có trạng thái riêng, thay vì dựa vào mã giả.

## 4. Tích lũy kết quả: đếm và tính tổng

**Biến tích lũy** (*accumulator*) giữ tóm tắt các phần tử đã xử lý. Trong mỗi lượt duyệt, ta cập nhật nó theo một quy tắc nhất quán.

### 4.1. Đếm theo điều kiện

Khởi tạo `count = 0`; với mỗi đơn PAID, tăng `count` lên 1:

~~~text
count ← 0
VỚI MỖI đơn TRONG danh_sách:
    NẾU đơn.status = PAID:
        count ← count + 1
TRẢ VỀ count
~~~

Với bảng ví dụ, `count` lần lượt tăng ở DH001, DH003, DH004 và DH006, nên cuối cùng bằng **4**.

**Vì sao bắt đầu bằng 0?** Trước khi duyệt, ta chưa gặp phần tử phù hợp nào. Sau khi xử lý tiền tố gồm i phần tử, `count` phải bằng **số phần tử PAID trong i phần tử đầu tiên**. Đây là một **bất biến vòng lặp**.

### 4.2. Tính tổng theo điều kiện

Khởi tạo `total = 0`; với mỗi đơn PAID, cộng số tiền:

~~~text
total ← 0
VỚI MỖI đơn TRONG danh_sách:
    NẾU đơn.status = PAID:
        total ← total + đơn.amount
TRẢ VỀ total
~~~

Kết quả là \(250000+700000+500000+125000=1575000\) VND.

Biến `total` thỏa bất biến: sau khi xử lý i phần tử, nó bằng **tổng số tiền của mọi đơn PAID trong i phần tử ấy**. Ban đầu tiền tố rỗng có tổng bằng 0, nên khởi tạo là đúng.

### 4.3. Tính trung bình: cần cả tổng lẫn số lượng

Trung bình của các đơn PAID được tính từ hai biến tích lũy:

\[
\operatorname{avg}=
\frac{\operatorname{total}}{\operatorname{count}}
\quad\text{khi }\operatorname{count}>0.
\]

Với dữ liệu mẫu:

\[
\operatorname{avg}=\frac{1575000}{4}=393750\text{ VND}.
\]

Nếu `count = 0`, phép chia **không xác định**. Đặc tả cần chỉ rõ có trả `None`, trả thông báo “không có đơn đã thanh toán”, hay chọn quy tắc nghiệp vụ khác. **Không nên âm thầm trả 0 như thể đó là giá trị trung bình thực sự.**

## 5. Lọc phần tử và tích lũy vào danh sách

**Lọc** (*filter*) giữ những phần tử thỏa một điều kiện. Trong ví dụ, ta cần danh sách mã các đơn PAID có số tiền từ 500.000 VND trở lên:

~~~text
high_value_ids ← danh sách rỗng
VỚI MỖI đơn THEO thứ tự đầu vào:
    NẾU đơn.status = PAID VÀ đơn.amount ≥ 500000:
        THÊM đơn.id vào cuối high_value_ids
TRẢ VỀ high_value_ids
~~~

Kết quả: `["DH003", "DH004"]`.

### 5.1. Vì sao danh sách kết quả giữ đúng thứ tự?

Ta **duyệt đầu vào theo thứ tự** và **nối thêm** phần tử đạt điều kiện vào cuối danh sách kết quả. Vì thế thứ tự tương đối của các phần tử được giữ nguyên. Đây là tính chất **lọc ổn định** (*stable filtering*).

Nếu đầu ra chỉ là **số lượng** hoặc **tổng**, thứ tự duyệt không ảnh hưởng đến kết quả toán học trong điều kiện số học chính xác và không có dữ liệu đặc biệt. Nhưng với **danh sách lọc**, **phần tử đầu tiên**, hoặc **ghép chuỗi**, thứ tự là một phần của đặc tả.

### 5.2. Bộ nhớ cần để lưu kết quả

Nếu có **k** phần tử được giữ lại trong danh sách kết quả, danh sách ấy cần **O(k)** vị trí lưu trữ, với \(0\le k\le n\). Nếu chỉ đếm số phần tử đạt điều kiện mà không lưu chúng, có thể dùng **O(1)** bộ nhớ phụ cho biến đếm.

Khi xử lý dữ liệu lớn, không nhất thiết phải lưu toàn bộ kết quả trong bộ nhớ: có thể **phát từng phần tử ra một luồng** hoặc ghi theo lô, miễn là hệ thống nhận dữ liệu xử lý được.

## 6. Tích lũy giá trị lớn nhất, nhỏ nhất và vị trí tốt nhất

Tìm phần tử có giá trị **lớn nhất** (*maximum*) hoặc **nhỏ nhất** (*minimum*) cũng là một lượt duyệt. Khác với tính tổng, giá trị khởi tạo cần cân nhắc vì không phải lúc nào 0 cũng đúng.

### 6.1. Tìm đơn PAID lớn nhất

~~~text
best ← KHÔNG_CÓ
VỚI MỖI đơn TRONG danh_sách:
    NẾU đơn.status ≠ PAID:
        BỎ QUA đơn
    NẾU best chưa có HOẶC đơn.amount > best.amount:
        best ← đơn
TRẢ VỀ best
~~~

Đầu ra là **DH003, 700.000 VND**.

Sử dụng `best = None` lúc khởi tạo giúp xử lý trường hợp **không có đơn PAID**. Nếu khởi tạo `best_amount = 0` và chỉ cập nhật khi giá trị lớn hơn 0, thuật toán có thể bỏ sót đơn hợp lệ có số tiền 0; nếu bài toán cho phép số âm, cách khởi tạo bằng 0 càng sai rõ hơn.

### 6.2. Phân biệt giá trị lớn nhất và đối tượng đạt cực trị

- **Maximum value:** trả số tiền lớn nhất.
- **Argmax:** trả **đơn hàng** đạt số tiền lớn nhất.

Trong ví dụ, maximum value là 700.000 VND, còn argmax là DH003. Nếu có hai đơn cùng mức cao nhất, phải nói rõ trả **đơn xuất hiện đầu tiên**, **đơn xuất hiện cuối cùng**, hay **toàn bộ đơn đồng hạng**.

Giả mã trên dùng dấu `>`, không dùng `>=`, nên giữ **đơn đạt cực đại đầu tiên trong thứ tự duyệt**. Đó là một lựa chọn có chủ đích, không phải một quy tắc đúng cho mọi hệ thống.

### 6.3. Vì sao phải duyệt hết khi tìm cực đại?

Nếu danh sách không có ràng buộc bổ sung, phần tử sau cùng có thể là phần tử lớn nhất. Thấy 700.000 ở DH003 chưa chứng minh không có đơn 900.000 ở cuối danh sách. Vì vậy thuật toán tìm cực đại bằng duyệt tuyến tính cần xem **mọi phần tử hợp lệ** trước khi kết luận.

## 7. Một lượt duyệt có thể tính nhiều kết quả cùng lúc

Ta có thể duyệt sáu đơn **một lần**, đồng thời thực hiện:

- Đếm số đơn PAID.
- Tính tổng tiền PAID.
- Tìm đơn PAID đầu tiên đạt ngưỡng.
- Lọc toàn bộ mã đơn PAID đạt ngưỡng.
- Tìm đơn PAID có tiền lớn nhất.

### 7.1. Giả mã kết hợp

~~~text
ĐẦU VÀO: danh_sách_đơn, ngưỡng T
YÊU CẦU: mọi đơn hợp lệ; T là số nguyên không âm

paid_count  ← 0
paid_total  ← 0
first_high  ← KHÔNG_CÓ
high_ids    ← []
max_paid    ← KHÔNG_CÓ

VỚI MỖI đơn TRONG danh_sách_đơn:
    NẾU đơn.status ≠ PAID:
        CHUYỂN sang đơn tiếp theo

    paid_count ← paid_count + 1
    paid_total ← paid_total + đơn.amount

    NẾU đơn.amount ≥ T:
        THÊM đơn.id vào high_ids
        NẾU first_high chưa có:
            first_high ← đơn

    NẾU max_paid chưa có HOẶC đơn.amount > max_paid.amount:
        max_paid ← đơn

NẾU paid_count > 0:
    average ← paid_total / paid_count
NGƯỢC_LẠI:
    average ← KHÔNG_CÓ

TRẢ VỀ các kết quả tích lũy và average
~~~

**Lưu ý:** `first_high` chỉ được gán ở lần đầu tiên thỏa điều kiện. Nếu không có kiểm tra “chưa có”, mỗi lượt sau có thể ghi đè làm mất ý nghĩa “đầu tiên”.

### 7.2. Sơ đồ luồng của một lượt

~~~mermaid
flowchart TD
    A["Lấy đơn tiếp theo"] --> B{"Đơn PAID?"}
    B -- "Không" --> Z["Qua đơn tiếp theo"]
    B -- "Có" --> C["Tăng count; cộng total"]
    C --> D{"Số tiền đạt ngưỡng?"}
    D -- "Có" --> E["Nối mã vào high_ids;<br/>lưu first_high nếu chưa có"]
    D -- "Không" --> F["Giữ các kết quả theo ngưỡng"]
    E --> G{"Có best chưa?<br/>Đơn mới lớn hơn best?"}
    F --> G
    G -- "Có" --> H["Cập nhật max_paid"]
    G -- "Không" --> I["Giữ max_paid"]
    H --> Z
    I --> Z
~~~

Việc kết hợp tiết kiệm số lượt quét toàn bộ danh sách khi cần nhiều chỉ số cùng lúc. Tuy nhiên, nếu chỉ cần **tìm đơn đầu tiên**, một hàm tìm kiếm độc lập có thể **dừng sớm**, trong khi thuật toán tổng hợp chung phải duyệt hết để hoàn tất tổng, danh sách lọc và cực đại.

## 8. Chương trình Python hoàn chỉnh

Đoạn mã dưới đây dùng `dataclass` để biểu diễn đơn hàng rõ ràng, kiểu `int` cho tiền VND, và `None` để biểu thị “chưa tìm thấy” hoặc “không xác định”. Đây là **một hiện thực** của giả mã, không phải định nghĩa duy nhất của thuật toán.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    status: str
    amount_vnd: int


@dataclass(frozen=True)
class Summary:
    paid_count: int
    paid_total_vnd: int
    first_high_value: Order | None
    high_value_ids: list[str]
    max_paid: Order | None
    average_paid_vnd: float | None


def summarize_orders(orders: list[Order], threshold_vnd: int) -> Summary:
    if type(threshold_vnd) is not int or threshold_vnd < 0:
        raise ValueError("Ngưỡng phải là số nguyên không âm")

    paid_count = 0
    paid_total = 0
    first_high = None
    high_ids = []
    max_paid = None

    for order in orders:
        # Trong ứng dụng thật, kiểm tra cả đầu vào nhận từ bên ngoài.
        if (
            not isinstance(order.order_id, str)
            or not order.order_id.strip()
            or order.status not in {"PAID", "PENDING", "CANCELLED"}
            or type(order.amount_vnd) is not int
            or order.amount_vnd < 0
        ):
            raise ValueError("Dữ liệu đơn hàng không hợp lệ")

        if order.status != "PAID":
            continue

        paid_count += 1
        paid_total += order.amount_vnd

        if order.amount_vnd >= threshold_vnd:
            high_ids.append(order.order_id)
            if first_high is None:
                first_high = order

        if max_paid is None or order.amount_vnd > max_paid.amount_vnd:
            max_paid = order

    average = paid_total / paid_count if paid_count else None

    return Summary(
        paid_count=paid_count,
        paid_total_vnd=paid_total,
        first_high_value=first_high,
        high_value_ids=high_ids,
        max_paid=max_paid,
        average_paid_vnd=average,
    )


orders = [
    Order("DH001", "PAID",      250_000),
    Order("DH002", "PENDING",   950_000),
    Order("DH003", "PAID",      700_000),
    Order("DH004", "PAID",      500_000),
    Order("DH005", "CANCELLED", 300_000),
    Order("DH006", "PAID",      125_000),
]

summary = summarize_orders(orders, threshold_vnd=500_000)

print(summary.paid_count)                   # 4
print(summary.paid_total_vnd)               # 1575000
print(summary.first_high_value.order_id)    # DH003
print(summary.high_value_ids)               # ['DH003', 'DH004']
print(summary.max_paid.order_id)            # DH003
print(summary.average_paid_vnd)             # 393750.0
~~~

Hàm trên kiểm tra **định dạng cơ bản** của mỗi đơn và ngưỡng, nhưng giả định các phần tử trong danh sách thực sự có cấu trúc `Order` và mã đơn không bị trùng theo quy tắc nghiệp vụ. Nếu hệ thống cần bảo đảm **mỗi đơn chỉ được tính một lần**, hãy kiểm tra tính duy nhất của mã, hoặc dùng nguồn dữ liệu đã có ràng buộc duy nhất; không được tự động xem nhiều dòng cùng mã là những đơn khác nhau.

Đối với ví dụ, số tiền là số nguyên; phép tính tổng dùng số nguyên chính xác. Hàm `average` trả `float` để minh họa tỷ lệ trung bình. Nếu ứng dụng tài chính yêu cầu quy tắc làm tròn cụ thể, nên tính bằng số nguyên theo quy tắc nghiệp vụ hoặc kiểu số thập phân phù hợp, thay vì tự động chấp nhận độ chính xác của `float`.

### 8.1. Hàm tìm phần tử đầu tiên có thể dừng sớm

Nếu hệ thống chỉ cần **một đơn đầu tiên**, không cần tổng hợp các giá trị khác:

~~~python
def find_first_paid_at_least(
    orders: list[Order], threshold_vnd: int
) -> Order | None:
    if type(threshold_vnd) is not int or threshold_vnd < 0:
        raise ValueError("Ngưỡng phải là số nguyên không âm")

    for order in orders:
        if order.status == "PAID" and order.amount_vnd >= threshold_vnd:
            return order
    return None


first = find_first_paid_at_least(orders, 500_000)
assert first is not None and first.order_id == "DH003"
~~~

Trong bài học, hàm tìm kiếm riêng giả định các bản ghi đã được kiểm tra kiểu và trạng thái ở bước nhận dữ liệu. Nó cho thấy **`return` trong vòng lặp** làm kết thúc hàm ngay sau khi tìm được kết quả đầu tiên.

## 9. Mô phỏng bằng tay: trạng thái thay đổi ra sao?

Bằng cách ghi trạng thái sau từng lượt, ta có thể phát hiện lỗi đếm, lọc và cập nhật kết quả trước khi triển khai.

| Sau khi xử lý | paid_count | paid_total (VND) | first_high | high_ids | max_paid |
| --- | ---: | ---: | --- | --- | --- |
| Chưa có đơn nào | 0 | 0 | Không có | [] | Không có |
| DH001, PAID 250.000 | 1 | 250.000 | Không có | [] | DH001 |
| DH002, PENDING 950.000 | 1 | 250.000 | Không có | [] | DH001 |
| DH003, PAID 700.000 | 2 | 950.000 | DH003 | [DH003] | DH003 |
| DH004, PAID 500.000 | 3 | 1.450.000 | DH003 | [DH003, DH004] | DH003 |
| DH005, CANCELLED 300.000 | 3 | 1.450.000 | DH003 | [DH003, DH004] | DH003 |
| DH006, PAID 125.000 | 4 | 1.575.000 | DH003 | [DH003, DH004] | DH003 |

Có ba điểm cần chú ý:

1. **DH002 có số tiền 950.000 nhưng không được chọn**, vì vị từ yêu cầu đồng thời `status == "PAID"` và `amount >= 500_000`.
2. Sau DH004, `first_high` **không bị ghi đè**; nó vẫn là DH003, phần tử đủ điều kiện đầu tiên.
3. Danh sách `high_ids` giữ thứ tự DH003 rồi DH004, đúng với thứ tự duyệt.

Mô phỏng bằng tay hữu ích đặc biệt với các lỗi **off-by-one** (lệch một vị trí), khởi tạo sai, cộng nhầm phần tử không hợp lệ hoặc cập nhật sai thứ tự.

## 10. Chứng minh tính đúng bằng bất biến vòng lặp

Một thuật toán có thể cho đáp án đúng trên vài ví dụ nhưng vẫn sai trên dữ liệu khác. Để lập luận chặt chẽ hơn, ta đặt **bất biến** cho từng bước.

Gọi \(n\) là số đơn đầu vào và \(i\) là số đơn đã xử lý. Sau mỗi lượt, xét **tiền tố** gồm đúng i đơn đầu tiên.

Các bất biến mong muốn:

1. `paid_count` bằng **số đơn PAID trong tiền tố**.
2. `paid_total` bằng **tổng số tiền của các đơn PAID trong tiền tố**.
3. `high_ids` bằng **danh sách mã mọi đơn PAID đạt ngưỡng trong tiền tố**, giữ đúng thứ tự xuất hiện.
4. `first_high` là **đơn PAID đạt ngưỡng đầu tiên trong tiền tố**, hoặc `None` nếu chưa có.
5. `max_paid` là **đơn PAID có số tiền lớn nhất trong tiền tố**, ưu tiên đơn xuất hiện đầu tiên nếu có hòa; hoặc `None` nếu chưa gặp đơn PAID.

### 10.1. Khởi tạo

Trước lượt đầu, \(i=0\), tiền tố rỗng:

- Số lượng đơn PAID = 0.
- Tổng tiền PAID = 0.
- Danh sách lọc rỗng.
- Chưa tồn tại phần tử đầu tiên hoặc cực đại.

Vì vậy các giá trị khởi tạo `0`, `[]` và `None` làm tất cả bất biến đúng.

### 10.2. Duy trì

Giả sử bất biến đúng sau i phần tử:

- **Đơn không PAID:** bỏ qua mọi phép cập nhật; tiền tố mới có thêm một đơn không thuộc các tập cần đếm, nên các bất biến vẫn đúng.
- **Đơn PAID:** tăng biến đếm và cộng đúng số tiền của đơn mới; vì vậy số lượng và tổng theo tiền tố được cập nhật chính xác.
- Nếu đơn PAID **đạt ngưỡng**, nối mã vào cuối danh sách lọc. Chỉ khi `first_high` chưa có, ta đặt nó bằng đơn hiện tại, bảo toàn ý nghĩa “đầu tiên”.
- Nếu đơn PAID có số tiền **lớn hơn** cực đại trước, cập nhật `max_paid`; nếu bằng hoặc nhỏ hơn, giữ kết quả cũ. Như vậy cực đại luôn đúng và giữ quy tắc ưu tiên phần tử đầu tiên khi hòa.

Do đó bất biến đúng sau \(i+1\) lượt.

### 10.3. Kết thúc và kết luận

Vòng `for` duyệt một danh sách hữu hạn, mỗi lượt chuyển sang phần tử tiếp theo; sau n lượt không còn phần tử chưa xử lý. Bất biến với \(i=n\) khẳng định các kết quả đúng với **toàn bộ danh sách**.

Biến `average` được tính từ `paid_total` và `paid_count` **sau khi vòng lặp kết thúc**, với kiểm tra mẫu số khác 0. Như vậy kết quả trung bình cũng tuân thủ đặc tả.

Lập luận này chứng minh **độ đúng của thuật toán** theo tiền điều kiện (danh sách hữu hạn, dữ liệu hợp lệ và không thay đổi trong khi đang duyệt). Nó không chứng minh dữ liệu nguồn phản ánh thế giới thực chính xác hoặc rằng hệ thống đã xử lý trùng mã đúng nếu đặc tả không đề cập.

## 11. Độ phức tạp thời gian và bộ nhớ

Cho \(n\) là số phần tử đầu vào, \(k\) là số đơn PAID đạt ngưỡng và \(p\) là vị trí phần tử đầu tiên thỏa điều kiện (đếm từ 1), nếu có.

| Bài toán | Thời gian trường hợp xấu nhất | Bộ nhớ phụ | Có thể dừng sớm? |
| --- | --- | --- | :---: |
| Tìm có tồn tại | O(n) | O(1) | Có |
| Tìm phần tử đầu tiên | O(n) | O(1) | Có |
| Đếm số phần tử thỏa điều kiện | O(n) | O(1) | Không, nếu cần đếm chính xác |
| Tính tổng | O(n) | O(1) | Không |
| Tìm cực đại | O(n) | O(1) | Thường không |
| Lọc và lưu k kết quả | O(n) | O(k) | Không, nếu cần toàn bộ |
| Một lượt tính nhiều kết quả như phần 8 | O(n) | O(k) | Không, vì phải hoàn tất tổng hợp |

Các chi phí trên giả định việc đọc một phần tử, kiểm tra trạng thái, so sánh số tiền và cập nhật biến đếm/tổng là thao tác chi phí hằng số trong mô hình phân tích, còn việc nối vào cuối danh sách động được tính theo **chi phí khấu hao** thường gặp. Nếu mỗi phần tử có chuỗi rất dài hoặc việc kiểm tra cần truy vấn mạng, phải đưa thêm chi phí tương ứng vào mô hình.

### 11.1. Trường hợp tốt nhất và xấu nhất của tìm kiếm

- Nếu phần tử đầu tiên thỏa điều kiện, tìm kiếm có thể dừng sau **1 phép kiểm tra**: O(1) trong trường hợp tốt nhất.
- Nếu phần tử thỏa cuối cùng hoặc không có phần tử thỏa, thuật toán kiểm tra **n phần tử**: O(n) trường hợp xấu nhất.
- Nếu phần tử đầu tiên nằm ở vị trí p, số phần tử được kiểm tra đúng bằng p.

**O(n)** nói về tốc độ tăng của số thao tác khi n tăng, không phải thời gian tuyệt đối bằng bao nhiêu mili giây. Nó cũng không có nghĩa mọi thuật toán O(n) đều chạy cùng tốc độ thực tế.

### 11.2. Tính một lượt hay nhiều lượt?

Nếu tính tổng và số lượng trong **hai lượt riêng**, tổng số phép xét có thể khoảng \(2n\), vẫn là **O(n)**. Tính cùng trong một lượt có thể giảm hằng số, nhưng cũng có thể khiến mã phức tạp hơn.

Nên ưu tiên tính rõ ràng; chỉ tối ưu số lượt khi dữ liệu đủ lớn hoặc chi phí đọc dữ liệu đáng kể. Nếu chỉ cần `first_high`, đừng mặc định dùng hàm tổng hợp đầy đủ làm mất lợi ích dừng sớm.

### 11.3. Khi nào tìm kiếm nhị phân phù hợp hơn?

**Tìm kiếm nhị phân** cần dữ liệu được tổ chức theo **thứ tự phù hợp với khóa tìm kiếm** và khả năng truy cập hiệu quả vào vị trí giữa. Danh sách đơn hàng trong ví dụ được lưu theo thứ tự xử lý, không phải sắp theo số tiền hoặc trạng thái, nên không thể dùng tìm kiếm nhị phân một cách tùy tiện để tìm “đơn PAID đầu tiên đạt ngưỡng”.

Nếu có một danh sách **đã sắp xếp theo khóa thích hợp** và cần thực hiện nhiều truy vấn, tìm kiếm nhị phân có thể chỉ cần O(log n) phép so sánh mỗi lần. Tuy nhiên, việc sắp xếp lại ban đầu có thể tốn O(n log n), làm mất thứ tự nghiệp vụ và chưa chắc kinh tế nếu chỉ tìm một lần.

## 12. Những trường hợp biên cần xử lý

| Tình huống | Cách xử lý phù hợp |
| --- | --- |
| Danh sách rỗng | `count=0`, `total=0`, danh sách lọc rỗng; `first`, `max`, `average` là `None` |
| Không có đơn PAID | Không có đơn đầu tiên/cực đại; trung bình không xác định |
| Tất cả đơn PAID dưới ngưỡng | Danh sách lọc rỗng, `first_high=None` nhưng tổng và số lượng vẫn có giá trị |
| Ngưỡng bằng 0 | Mọi đơn PAID có số tiền không âm đều đạt ngưỡng |
| Ngưỡng âm hoặc sai kiểu | Báo lỗi trước khi duyệt |
| Đơn tiền 0 | Vẫn là đơn PAID hợp lệ theo giả định, có thể là cực đại nếu nó là đơn PAID duy nhất |
| Hai đơn cùng tiền lớn nhất | Trả đơn xuất hiện sớm nhất nếu dùng `>`; quy tắc phải được công bố |
| Mã đơn lặp | Nếu nghiệp vụ yêu cầu mã duy nhất, cần kiểm tra hoặc ràng buộc nguồn; không tự coi là hai đơn hợp lệ |
| Đơn bị hủy nhưng số tiền cao | Không được đưa vào tổng hoặc tập PAID |
| Trạng thái không nhận biết, số tiền âm | Từ chối dữ liệu hoặc xử lý theo chính sách đã định; không tự thêm vào tổng |
| Danh sách thay đổi khi duyệt | Cần xác định dữ liệu theo thời điểm hoặc snapshot để kết quả có nghĩa |

### Phân biệt đơn vị đếm

“Đếm số dòng PAID” khác “đếm số **mã đơn PAID duy nhất**”. Nếu nguồn dữ liệu lặp mã đơn do đồng bộ hoặc phép JOIN, hai đại lượng có thể khác nhau. Muốn đếm duy nhất, có thể cần một `set` mã đã thấy, tăng bộ nhớ lên O(u) với u mã phân biệt, hoặc xử lý tính duy nhất trong cơ sở dữ liệu.

## 13. Thiết kế kiểm thử theo đặc tả

Một vài kết quả đúng trên dữ liệu mẫu không đủ chứng minh thuật toán luôn đúng. Bộ kiểm thử nên bao gồm ví dụ bình thường, dữ liệu rỗng, trường hợp biên và những tình huống phân biệt các cách hiểu.

### 13.1. Bảng kiểm thử thủ công

| Ca thử | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Bộ dữ liệu mẫu | 6 đơn, ngưỡng 500.000 | Count 4, total 1.575.000, first DH003, high [DH003, DH004], max DH003 |
| Không có đơn | Danh sách rỗng | Count 0, total 0, first/max/average `None`, high [] |
| Không có PAID | Chỉ PENDING, CANCELLED | Count 0, total 0, không có cực đại |
| Một đơn PAID 0 VND | Ngưỡng 0 | Count 1, total 0, first/max chính là đơn đó |
| Hai đơn PAID bằng tiền tối đa | Cùng tiền 700.000, thứ tự xác định | Max là đơn xuất hiện trước |
| Đơn PENDING lớn hơn mọi đơn PAID | PENDING 2.000.000, PAID 50.000 | Cực đại chỉ xét PAID 50.000 |
| Ngưỡng sai | -1 hoặc 2,5 | Báo lỗi |
| Bản ghi không hợp lệ | Mã rỗng, status lạ, tiền âm | Báo lỗi dữ liệu |

### 13.2. Kiểm thử Python

Đoạn dưới đây có thể đặt **sau phần mã hoàn chỉnh** để đối chiếu:

~~~python
assert summary.paid_count == 4
assert summary.paid_total_vnd == 1_575_000
assert summary.high_value_ids == ["DH003", "DH004"]
assert summary.first_high_value is not None
assert summary.first_high_value.order_id == "DH003"
assert summary.max_paid is not None
assert summary.max_paid.order_id == "DH003"
assert summary.average_paid_vnd == 393_750.0

empty = summarize_orders([], threshold_vnd=500_000)
assert empty.paid_count == 0
assert empty.paid_total_vnd == 0
assert empty.high_value_ids == []
assert empty.first_high_value is None
assert empty.max_paid is None
assert empty.average_paid_vnd is None

zero = summarize_orders(
    [Order("Z", "PAID", 0)],
    threshold_vnd=0,
)
assert zero.first_high_value is not None
assert zero.first_high_value.order_id == "Z"
assert zero.max_paid is not None
assert zero.max_paid.amount_vnd == 0
assert zero.average_paid_vnd == 0.0

tie = summarize_orders(
    [Order("A", "PAID", 700_000),
     Order("B", "PAID", 700_000)],
    threshold_vnd=500_000,
)
assert tie.max_paid is not None and tie.max_paid.order_id == "A"

try:
    summarize_orders(orders, threshold_vnd=-1)
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối ngưỡng âm")
~~~

Các phép kiểm tra trên là **mã để người học thực hành**, không đồng nghĩa đã chạy trong môi trường dự án. Bên cạnh kiểm thử ví dụ, có thể bổ sung **kiểm thử theo tính chất**:

- `0 <= paid_count <= len(orders)`.
- `len(high_value_ids) <= paid_count`.
- `first_high_value is None` khi và chỉ khi danh sách `high_value_ids` rỗng, với đầu vào hợp lệ.
- Nếu `max_paid` tồn tại, nó có số tiền không nhỏ hơn bất kỳ đơn PAID nào trong đầu vào.
- Khi thêm một đơn PENDING hợp lệ vào cuối danh sách, số lượng, tổng, danh sách lọc và cực đại PAID không đổi.

Các bất biến và tính chất này giúp phát hiện lỗi ngay cả khi chưa biết trước mọi đáp án cụ thể.

## 14. Từ vòng lặp sang `map`, `filter`, `reduce`

Nhiều hệ thống diễn đạt xử lý tập hợp dữ liệu bằng ba ý tưởng:

1. **Map:** biến đổi từng phần tử thành một giá trị khác.
2. **Filter:** giữ phần tử thỏa một vị từ.
3. **Reduce/Fold:** tích lũy một kết quả từ nhiều phần tử theo quy tắc cập nhật.

Ví dụ, với danh sách `orders` đã tạo:

~~~python
# Lọc các đơn đã thanh toán, rồi lấy số tiền từng đơn.
paid_amounts = [
    order.amount_vnd
    for order in orders
    if order.status == "PAID"
]
assert paid_amounts == [250_000, 700_000, 500_000, 125_000]

# Tổng có thể tính qua biểu thức sinh, không cần tạo list trung gian.
total_paid = sum(
    order.amount_vnd
    for order in orders
    if order.status == "PAID"
)
assert total_paid == 1_575_000

# any() có thể dừng khi đã có phần tử đầu tiên thỏa điều kiện.
has_high_value = any(
    order.status == "PAID" and order.amount_vnd >= 500_000
    for order in orders
)
assert has_high_value is True
~~~

**Tư duy tích lũy vẫn hiện diện** trong những hàm này, dù người lập trình không tự viết `for` bên ngoài. `sum` cập nhật tổng; `any` tích lũy kết quả tồn tại và có thể dừng sớm; list comprehension thực hiện duyệt và lọc.

### 14.1. Phần tử đơn vị và tính kết hợp

Một phép tích lũy thường có **giá trị đơn vị** (*identity element*) hợp lý:

| Phép tích lũy | Giá trị khởi tạo thường dùng | Vì sao? |
| --- | --- | --- |
| Tổng số học | 0 | \(0+x=x\) |
| Tích số học | 1 | \(1\times x=x\) |
| Đếm | 0 | Chưa gặp phần tử nào |
| Kiểm tra “có ít nhất một” | False | Chưa có bằng chứng tồn tại |
| Kiểm tra “mọi phần tử đều đạt” | True | Tiền tố rỗng chưa có phản ví dụ |
| Nối danh sách | [] | Danh sách rỗng không thêm phần tử |
| Min/max trên tập có thể rỗng | `None` hoặc phần tử đầu hợp lệ | Không mặc định số 0 là cực trị |

Trong xử lý song song, một phép giảm có **tính kết hợp** có thể được tính từng phần rồi gộp lại. Phép cộng số nguyên có tính kết hợp trong mô hình số học chính xác; phép ghép chuỗi cần giữ **đúng thứ tự** dù có tính kết hợp; phép trừ không có tính kết hợp và không thể tùy tiện chia nhóm để gộp.

Với số thực dấu chấm động, thứ tự cộng có thể ảnh hưởng kết quả vì làm tròn, dù cộng số thực trong toán học có tính kết hợp. Đây là lý do dữ liệu tài chính và tính toán khoa học cần chọn kiểu số, thứ tự xử lý và sai số cho phù hợp.

## 15. Khi dữ liệu đến từ tệp, mạng hoặc cơ sở dữ liệu

Trong ví dụ, toàn bộ đơn hàng đã nằm trong một `list`. Hệ thống thực tế có thể đọc dữ liệu từ:

- **Tệp:** đọc từng dòng hoặc từng bản ghi thay vì tải tất cả vào RAM.
- **Mạng/API:** nhận dữ liệu theo trang hoặc theo luồng, có khả năng trễ, thất bại hoặc gửi trùng.
- **Cơ sở dữ liệu:** lọc, tìm kiếm, đếm và tổng hợp ngay trong hệ quản trị dữ liệu, tận dụng chỉ mục và kế hoạch truy vấn.

~~~mermaid
flowchart LR
    A["Tệp / API / Cơ sở dữ liệu"] --> B["Đọc từng bản ghi"]
    B --> C["Kiểm tra dữ liệu<br/>và điều kiện PAID"]
    C --> D["Cập nhật count, total, max"]
    C --> E["Phát hoặc lưu danh sách đơn đạt ngưỡng"]
    D --> F["Bản tóm tắt"]
    E --> G["Danh sách kết quả"]
~~~

### 15.1. Duyệt theo luồng

Nếu dữ liệu được **đọc lần lượt** và mỗi phần tử chỉ cần xử lý một lần, bộ đếm, tổng và cực đại có thể cập nhật **trực tuyến** (*streaming*) bằng một lượng bộ nhớ phụ cố định. Việc lưu lại tất cả mã phù hợp vẫn cần bộ nhớ tỷ lệ với số phần tử được giữ, trừ khi phát chúng ra hệ thống nhận kết quả.

Đối với **luồng vô hạn**, không có “kết thúc toàn bộ danh sách”. Cần đổi bài toán thành tổng hợp theo **cửa sổ thời gian**, **số lượng bản ghi**, hoặc mốc chốt dữ liệu cụ thể.

### 15.2. Ví dụ truy vấn SQL

Giả sử có bảng `orders` với các cột `order_id`, `status`, `amount_vnd` và một cột `created_at` nếu cần thứ tự thời gian:

~~~sql
-- Đếm và tổng hợp các đơn đã thanh toán.
SELECT COUNT(*) AS paid_count,
       COALESCE(SUM(amount_vnd), 0) AS paid_total_vnd,
       MAX(amount_vnd) AS max_paid_amount
FROM orders
WHERE status = 'PAID';

-- Tìm một đơn PAID đạt ngưỡng; thứ tự phải có quy tắc.
SELECT order_id, amount_vnd
FROM orders
WHERE status = 'PAID' AND amount_vnd >= 500000
ORDER BY created_at ASC, order_id ASC
LIMIT 1;

-- Danh sách mã PAID đạt ngưỡng theo thứ tự xác định.
SELECT order_id
FROM orders
WHERE status = 'PAID' AND amount_vnd >= 500000
ORDER BY created_at ASC, order_id ASC;
~~~

Điểm cần lưu ý:

- Truy vấn `SELECT` **không có `ORDER BY`** không bảo đảm thứ tự hàng. Nếu “đơn đầu tiên” có ý nghĩa nghiệp vụ, phải quy định và truy vấn theo một khóa có thứ tự xác định.
- `COUNT(*)` có thể trả 0 với tập rỗng; `SUM` và `MAX` thường trả `NULL` nếu không có hàng, nên ví dụ dùng `COALESCE` cho tổng. Cần quy định rõ quy tắc dữ liệu rỗng.
- Khả năng dùng chỉ mục có thể giúp lọc và truy vấn hiệu quả, nhưng không được kết luận cứ có SQL là luôn nhanh hơn vòng lặp trong mọi tình huống.
- Các câu SQL minh họa cú pháp phổ biến với `LIMIT`; cú pháp tương đương, kiểu số và quy tắc `NULL` cần được kiểm tra trong hệ quản trị cụ thể.

### 15.3. Dữ liệu nhất quán và chống đếm trùng

Nếu một API trả cùng đơn ở hai trang, phép cộng đơn giản sẽ **đếm hai lần**. Nếu đơn đổi từ PENDING sang PAID giữa các lần tải trang, tổng hợp có thể trộn dữ liệu từ các thời điểm khác nhau.

Một quy trình thật cần xác định:

1. **Đơn vị xử lý**: bản ghi, đơn hàng duy nhất hay sự kiện trạng thái?
2. **Thời điểm dữ liệu**: toàn bộ danh sách thuộc cùng một snapshot hay dữ liệu đang thay đổi?
3. **Định danh**: mã đơn có duy nhất và ổn định không?
4. **Xử lý trùng**: bỏ trùng theo mã, theo sự kiện hay không bỏ trùng?
5. **Tính lặp an toàn**: thử lại trang hoặc thông điệp có làm tăng tổng hai lần không?

Hệ điều hành cung cấp tiến trình, bộ nhớ và I/O; mạng truyền dữ liệu với độ trễ và lỗi; cơ sở dữ liệu có thể bảo đảm một phần tính nhất quán bằng giao dịch và ràng buộc. **Thuật toán duyệt đúng** vẫn cần **đầu vào được xác định đúng** để tạo ra kết quả hữu ích.

## 16. Lỗi thường gặp khi duyệt và tích lũy

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Khởi tạo biến đếm bằng 1 | Đếm thừa kể cả khi danh sách rỗng | Khởi tạo 0, kiểm tra tiền tố rỗng |
| Quên tăng chỉ số trong vòng `while` | Có thể lặp vô hạn | Chứng minh biến giảm và điều kiện dừng |
| Dùng `index <= n` thay vì `index < n` | Truy cập vượt giới hạn | Kiểm thử danh sách rỗng và phần tử cuối |
| Chỉ kiểm tra số tiền, bỏ qua trạng thái PAID | Tính nhầm PENDING/CANCELLED | Xác định vị từ gồm đủ điều kiện |
| Ghi đè kết quả `first` mỗi lần thỏa | Trả phần tử cuối thay vì đầu | Chỉ gán khi chưa có kết quả |
| Dùng `>=` cho cực đại khi muốn giữ phần tử đầu tiên | Hòa điểm sẽ chọn phần tử xuất hiện sau | Quy định rõ cách phá hòa |
| Tính trung bình khi count bằng 0 | Chia cho 0 hoặc trả giá trị gây hiểu lầm | Kiểm tra điều kiện trước khi chia |
| Khởi tạo max bằng 0 cho mọi miền dữ liệu | Sai với giá trị âm hoặc trường hợp rỗng | Dùng `None` hoặc phần tử hợp lệ đầu |
| Dừng ở kết quả đầu tiên dù cần đếm/tổng hợp | Thiếu các phần tử phía sau | Phân biệt tìm một và tìm tất cả |
| Cho rằng đầu vào luôn có thứ tự thời gian | “Đầu tiên” bị hiểu sai | Đặc tả và cố định thứ tự xử lý |
| Đếm dòng trùng như các đơn riêng | Đếm và tổng thừa | Làm rõ định danh và xử lý trùng |
| Tải tất cả dữ liệu lớn dù chỉ cần số đếm | Tăng RAM, thời gian truyền dữ liệu | Dùng tổng hợp ở nguồn hoặc xử lý luồng |

## 17. Bài tập tự luyện

### Bài 1 — Duyệt và mô phỏng

Với sáu đơn hàng ở phần 1, hãy lập bảng `paid_count` và `paid_total` sau mỗi lượt duyệt, không nhìn lại bảng ở phần 9. Tại sao DH002 và DH005 không được tính vào tổng dù có số tiền khác 0?

### Bài 2 — Thay đổi ngưỡng

Nếu ngưỡng đơn PAID giá trị cao thay từ 500.000 thành **200.000 VND**, hãy cho biết:

1. Đơn PAID đầu tiên đạt ngưỡng.
2. Danh sách **tất cả** mã đơn đạt ngưỡng.
3. Số lượng đơn PAID, tổng tiền và cực đại có thay đổi không?

*Đáp án đối chiếu:* đầu tiên DH001; danh sách [DH001, DH003, DH004]; số đơn PAID 4, tổng 1.575.000 VND và cực đại DH003 không đổi vì không phụ thuộc ngưỡng lọc.

### Bài 3 — Không có dữ liệu

Hãy viết một hàm nhận danh sách số nguyên và trả về **số lớn nhất**, hoặc `None` nếu danh sách rỗng. Giải thích vì sao không nên mặc định trả 0.

### Bài 4 — Kiểm tra tính đúng

Viết bất biến vòng lặp cho thuật toán đếm số chẵn trong một danh sách. Chứng minh ba bước: khởi tạo, duy trì sau mỗi phần tử, và kết luận khi duyệt xong.

### Bài 5 — Phát hiện lỗi tìm kiếm

Một lập trình viên viết:

~~~python
def bad_first(numbers, target):
    found = None
    for value in numbers:
        if value == target:
            found = value
    return found
~~~

Đoạn mã có trả được **giá trị target** khi tìm thấy không? Nó có giúp xác định **vị trí đầu tiên** của target không? Hãy sửa hàm để trả **chỉ số xuất hiện đầu tiên**, hoặc `None` nếu không có, đồng thời dừng sớm.

### Bài 6 — So sánh hai thuật toán

Cách A duyệt một lần để đếm và tính tổng. Cách B duyệt hai lần, một lần đếm và một lần cộng. Cả hai có độ phức tạp Big-O là gì? Trong hoàn cảnh nào cách A có lợi ích thực tế rõ hơn?

### Bài 7 — Cực đại và trường hợp hòa

Cho danh sách các điểm `[6, 9, 4, 9]`. Viết thuật toán trả **chỉ số của phần tử lớn nhất đầu tiên**, dự đoán kết quả và giải thích vì sao phép so sánh `>` khác `>=` ở bước cập nhật.

### Bài 8 — Duyệt dữ liệu theo trang

Một API trả 100 đơn hàng mỗi trang, nhưng không bảo đảm thứ tự giữa các trang khi có đơn mới. Bạn cần biết thêm điều gì để xác định “đơn PAID đầu tiên theo thời điểm tạo” và để tính tổng không đếm trùng?

### Bài 9 — Tính tổng không giữ toàn bộ dữ liệu

Giả sử đọc một tệp rất lớn, mỗi dòng là một số nguyên. Hãy mô tả thuật toán một lượt để tính tổng và đếm số dương. Cần bao nhiêu bộ nhớ phụ nếu không giữ lại các dòng? Điều gì thay đổi nếu cần trả toàn bộ những số dương?

### Bài 10 — Lựa chọn cấu trúc dữ liệu

Vì sao việc tìm kiếm theo thứ tự nhập có thể dùng danh sách, trong khi tìm kiếm lặp đi lặp lại theo mã đơn duy nhất có thể hưởng lợi từ **bảng băm/dictionary**? So sánh chi phí xây dựng cấu trúc tra cứu với lợi ích khi có nhiều truy vấn, và nêu cách xử lý mã đơn trùng.

## 18. Checklist thiết kế một lượt duyệt

1. **Dữ liệu nào được duyệt?** Danh sách đã cố định, tập dòng trong cơ sở dữ liệu hay một luồng sự kiện?
2. **“Mỗi phần tử” nghĩa là gì?** Dòng, bản ghi, đối tượng duy nhất hay sự kiện trạng thái?
3. **Thứ tự duyệt có ý nghĩa không?** Nếu cần “đầu tiên”, thứ tự được xác định bằng đâu?
4. **Vị từ kiểm tra đủ điều kiện chưa?** Có cần đồng thời nhiều điều kiện Boolean?
5. **Kết quả cần kiểu gì?** Boolean, một phần tử, vị trí, số đếm, tổng, cực đại hay danh sách?
6. **Biến tích lũy khởi tạo thế nào?** Có đúng với tiền tố rỗng và dữ liệu đặc biệt không?
7. **Khi nào được dừng sớm?** Có bỏ sót kết quả mà đặc tả cần không?
8. **Bất biến là gì?** Sau i phần tử, mỗi biến đại diện chính xác cho đại lượng nào?
9. **Danh sách rỗng và không có phần tử phù hợp được xử lý ra sao?**
10. **Chi phí O(n), O(k) có phù hợp quy mô dữ liệu không?** Có cần chỉ mục, xử lý theo luồng hoặc tổng hợp tại nguồn?
11. **Dữ liệu có nhất quán, hợp lệ và không trùng theo nghiệp vụ không?** Rủi ro do mạng, I/O, DB hay thử lại có được xét?
12. **Kiểm thử đã bao phủ trường hợp bình thường, ranh giới, hòa, dữ liệu sai và thiếu chưa?**

## Ghi nhớ

- **Duyệt tuần tự** xét các phần tử theo một thứ tự; **tìm kiếm tuyến tính** dùng điều kiện để tìm phần tử; **tích lũy** dùng biến trạng thái để cập nhật tóm tắt đã xử lý.
- **Tìm phần tử đầu tiên** và **kiểm tra có tồn tại** thường cho phép dừng sớm. **Đếm chính xác, tính tổng, lọc tất cả và tìm cực đại** thường phải xem toàn bộ đầu vào.
- Khởi tạo đúng rất quan trọng: **đếm/tổng bắt đầu bằng 0**, danh sách lọc bắt đầu rỗng; **min/max với dữ liệu có thể rỗng** nên biểu diễn “chưa có” rõ ràng.
- **Bất biến vòng lặp** mô tả ý nghĩa đúng của các biến sau khi xử lý từng tiền tố, giúp chứng minh độ đúng và phát hiện lỗi.
- Một lượt duyệt dữ liệu n phần tử thường tốn **O(n)** thời gian. Bộ nhớ phụ **O(1)** cho các biến tóm tắt, nhưng **O(k)** nếu cần giữ k phần tử phù hợp.
- Kết quả từ một thuật toán đúng vẫn phụ thuộc vào dữ liệu đầu vào, thứ tự, tính duy nhất và nhất quán. Trong hệ thống thật, cần kết nối kiến thức thuật toán với cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu.

**Câu hỏi tự kiểm tra:** Nếu một API trả về hàng triệu bản ghi đơn hàng, bạn chỉ cần biết **có đơn PAID nào từ 500.000 VND trở lên không** và **tổng tiền PAID**, bạn có thể dừng việc đọc dữ liệu ở thời điểm nào, và vì sao hai câu hỏi này có yêu cầu duyệt khác nhau?
