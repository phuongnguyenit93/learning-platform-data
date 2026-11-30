# Mã giả, sơ đồ luồng và bảng lần vết thực hiện

Khi nghe yêu cầu «tìm vị trí đầu tiên của một phần tử trong danh sách», người học có thể lập tức viết mã. Tuy nhiên, trước khi chọn ngôn ngữ lập trình, cần làm rõ **bắt đầu từ đâu, kiểm tra điều kiện nào, cập nhật biến nào, lặp đến khi nào và trả kết quả gì**. Ba công cụ nền tảng giúp trả lời các câu hỏi đó là **mã giả** (*pseudocode*), **sơ đồ luồng** (*flowchart*) và **bảng lần vết thực hiện** (*trace table*).

Ba công cụ mô tả cùng một thuật toán dưới những góc nhìn bổ sung cho nhau: mã giả nhấn mạnh **các bước xử lý**, sơ đồ luồng nhấn mạnh **đường đi của điều khiển**, còn bảng lần vết nhấn mạnh **giá trị trạng thái tại từng bước trên một đầu vào cụ thể**. Chúng là cầu nối giữa tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu và việc viết chương trình hoạt động trên máy tính thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết đặc tả bài toán rõ **đầu vào, đầu ra, điều kiện hợp lệ và quy ước chỉ số** trước khi mô tả thuật toán.
2. Viết mã giả có thể đọc và kiểm tra được, phân biệt **gán**, **so sánh**, **rẽ nhánh**, **lặp** và **trả kết quả**.
3. Vẽ sơ đồ luồng có đường bắt đầu, nhánh Có/Không, vòng lặp và điểm kết thúc khớp với mã giả.
4. Lập bảng lần vết thể hiện giá trị biến, kết quả điều kiện, nhánh được chọn và giá trị trả về.
5. Dùng bất biến vòng lặp, trường hợp biên và lập luận kết thúc để kiểm tra tính đúng đắn.
6. Chuyển một thuật toán giữa mã giả, sơ đồ và Python, đồng thời hiểu giới hạn của việc chạy thử một vài trường hợp.

## 1. Ba cách biểu diễn bổ sung cho nhau

Giả sử một ứng dụng học tập lưu danh sách mã bài học. Khi người dùng chọn mã `"BH07"`, chương trình cần tìm **vị trí xuất hiện đầu tiên** của mã đó trong danh sách.

| Biểu diễn | Câu hỏi nó giúp trả lời | Sản phẩm thường thấy |
| --- | --- | --- |
| **Mã giả** | Thuật toán cần làm những thao tác gì, theo thứ tự nào? | Các câu lệnh có cấu trúc, độc lập tương đối với ngôn ngữ |
| **Sơ đồ luồng** | Từ một bước, chương trình chuyển sang bước nào? Điều kiện tạo nhánh ra sao? | Hộp thao tác, hình quyết định, mũi tên |
| **Bảng lần vết** | Với một đầu vào cụ thể, biến và điều kiện thay đổi như thế nào? | Bảng các bước, trạng thái và đầu ra quan sát |

Cùng một thuật toán có thể được đọc theo ba chiều:

```mermaid
flowchart TD
    A["Đặc tả bài toán: Input, Output, điều kiện"] --> B["Mã giả: thứ tự các phép xử lý"]
    A --> C["Sơ đồ luồng: nhánh và vòng lặp"]
    B --> D["Bảng lần vết với đầu vào cụ thể"]
    C --> D
    D --> E["Kiểm tra kết quả và tìm lỗi"]
    E -. "Điều chỉnh nếu sai" .-> A
```

**Không có một biểu diễn nào thay thế hoàn toàn hai biểu diễn kia.** Một sơ đồ được vẽ đẹp vẫn có thể chứa điều kiện sai; một bảng lần vết đúng trên một bộ dữ liệu chưa chứng minh thuật toán đúng trên mọi đầu vào.

### Phân biệt thuật toán với bản hiện thực

- **Thuật toán** là phương pháp giải gồm các bước xác định đủ rõ để thực hiện.
- **Mã giả** là cách mô tả thuật toán bằng ký hiệu và ngôn ngữ gần với người đọc.
- **Chương trình** là hiện thực trong một ngôn ngữ và môi trường xác định, phải tuân theo cú pháp, kiểu dữ liệu và cơ chế chạy thực tế.
- **Bảng lần vết** mô phỏng **một lần thực hiện** trên dữ liệu đầu vào đã chọn.

Ta có thể thay Python bằng JavaScript hay Java mà vẫn giữ thuật toán cốt lõi. Nhưng khi hiện thực, phải kiểm tra lại những quy ước như chỉ số bắt đầu từ 0, phép so sánh, giới hạn kiểu số và cách báo lỗi.

## 2. Đặc tả trước khi vẽ hay viết

Đề bài cần được mô tả đủ chính xác để ba biểu diễn trả lời **cùng một câu hỏi**.

**Ví dụ xuyên suốt:** tìm vị trí đầu tiên có giá trị bằng `x` trong danh sách `A`.

| Thành phần | Đặc tả |
| --- | --- |
| **Đầu vào** | Danh sách `A` gồm `n` phần tử có thể so sánh bằng với `x`, và giá trị cần tìm `x` |
| **Đầu ra** | Chỉ số nhỏ nhất `i` sao cho `A[i] = x`; nếu không có thì trả `-1` |
| **Quy ước chỉ số** | Bắt đầu từ `0`; vị trí hợp lệ là `0, 1, …, n-1` |
| **Điều kiện đặc biệt** | Danh sách rỗng trả `-1`; các giá trị trùng nhau thì lấy vị trí đầu tiên |
| **Đầu vào hợp lệ** | Danh sách và `x` đã có biểu diễn cho phép dùng phép so sánh bằng |
| **Phạm vi** | Không sửa danh sách trong lúc duyệt; không giả định danh sách đã sắp xếp |

Ví dụ:

```text
A = [4, 9, 2, 9]
x = 9

Kết quả: 1
```

Tuy `9` xuất hiện ở chỉ số `1` và `3`, yêu cầu là **đầu tiên** nên trả `1`. Nếu `x = 7`, kết quả là `-1`. Nếu `A = []`, kết quả cũng là `-1`.

Đặc tả giúp tránh những câu hỏi bị bỏ ngỏ như «vị trí đầu tiên hay vị trí bất kỳ?», «đếm từ 0 hay từ 1?» và «không tìm thấy thì trả gì?».

## 3. Mã giả: mô tả thao tác mà không phụ thuộc cú pháp cụ thể

**Mã giả** dùng các cấu trúc dễ đọc như `IF`, `WHILE`, `FOR` và `RETURN` để nói rõ thuật toán hoạt động. Nó **không phải ngôn ngữ lập trình có một tiêu chuẩn cú pháp duy nhất**; các tài liệu có thể dùng ký hiệu khác nhau. Điều quan trọng là **nhất quán và không mơ hồ**.

### 3.1. Quy ước dùng trong bài

| Ký hiệu trong mã giả | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `a ← 5` | Gán giá trị 5 cho biến `a` | Không phải mệnh đề toán học `a = 5` |
| `a = b` | So sánh `a` và `b` có bằng nhau không | Trong nhiều ngôn ngữ lập trình, phép so sánh viết `==` |
| `a < b`, `a ≥ b` | So sánh quan hệ | Phải xác định rõ giới hạn bằng/không bằng |
| `IF ... THEN ... ELSE` | Chọn một nhánh | Chỉ nhánh có điều kiện phù hợp được thực hiện |
| `WHILE điều_kiện DO` | Lặp khi điều kiện còn đúng | Điều kiện được kiểm tra trước mỗi vòng |
| `FOR mỗi ...` | Lặp qua các phần tử/chỉ số | Cần làm rõ điểm bắt đầu, kết thúc và bước tăng |
| `RETURN giá_trị` | Kết thúc thao tác hiện tại và trả giá trị | Không thực hiện những bước sau `RETURN` trong cùng lần gọi |
| `length(A)` | Số phần tử danh sách | Có thể bằng 0 |

Nên chọn tên biến có ý nghĩa như `vi_tri`, `tong`, `da_tim` thay vì dùng một chữ cái tùy ý, ngoại trừ khi ký hiệu ngắn giúp diễn giải một phép toán đã có chú thích.

### 3.2. Mã giả tìm kiếm tuyến tính

```text
THUẬT_TOÁN TimViTriDauTien(A, x)
    n ← length(A)
    i ← 0

    WHILE i < n DO
        IF A[i] = x THEN
            RETURN i
        END IF

        i ← i + 1
    END WHILE

    RETURN -1
KẾT_THÚC
```

Thuật toán này được gọi là **tìm kiếm tuyến tính** (*linear search*): duyệt lần lượt từ đầu danh sách, trả ngay khi gặp giá trị cần tìm.

Những điểm quan trọng:

1. `i ← 0` khởi đầu tại vị trí đầu tiên.
2. `i < n` bảo đảm chỉ truy cập các chỉ số `0` đến `n-1`.
3. `RETURN i` ngay khi thấy giá trị bằng `x` làm cho kết quả là **vị trí xuất hiện đầu tiên**.
4. `i ← i + 1` bảo đảm chương trình tiến sang vị trí kế tiếp khi chưa tìm thấy.
5. `RETURN -1` chỉ được thực hiện nếu đã duyệt hết danh sách mà chưa có phần tử khớp.

Không cần sắp xếp `A` hay đọc tệp. Các vấn đề nhận dữ liệu từ giao diện, HTTP hoặc cơ sở dữ liệu là các lớp khác của chương trình.

### 3.3. Mã giả thiếu rõ ràng sẽ nguy hiểm

Ví dụ mô tả «duyệt các phần tử và trả vị trí nếu giống `x`» chưa nói rõ cách xử lý danh sách rỗng, kết quả khi không tìm thấy hoặc việc dừng ngay lần khớp đầu tiên.

Một ví dụ lỗi thường gặp:

```text
i ← 0
WHILE i ≤ n DO
    IF A[i] = x THEN RETURN i
    i ← i + 1
END WHILE
```

Nếu danh sách có `n` phần tử được đánh chỉ số từ 0, chỉ số `n` **vượt phạm vi**. Điều kiện đúng phải là `i < n`. Đây là lỗi *off-by-one* — sai một đơn vị ở biên — có thể dẫn đến truy cập bộ nhớ sai hoặc lỗi chỉ số.

## 4. Sơ đồ luồng: biến câu lệnh thành đường đi của điều khiển

**Sơ đồ luồng** biểu diễn các bước và đường chuyển giữa chúng. Nó đặc biệt hữu ích khi có nhiều quyết định, nhánh lỗi hoặc vòng lặp mà ta muốn nhìn trực quan.

### 4.1. Một số ký hiệu quy ước

| Hình thức | Vai trò thường gặp | Ví dụ |
| --- | --- | --- |
| Hình bầu dục/bo tròn | Bắt đầu hoặc kết thúc | «Bắt đầu», «Kết thúc» |
| Hình chữ nhật | Thao tác xử lý | `i ← i + 1` |
| Hình thoi | Quyết định theo điều kiện | `i < n?` |
| Hình bình hành | Nhập hoặc xuất dữ liệu | Nhập `A, x`; xuất kết quả |
| Mũi tên | Thứ tự chuyển bước | Từ «Kiểm tra điều kiện» sang «Cập nhật» |
| Nhãn «Có/Không» | Kết quả của điều kiện Boolean | «Có» khi `A[i] = x` |

Khi dùng Mermaid hoặc công cụ sơ đồ, kiểu hình có thể khác một chút. Ý nghĩa quan trọng nhất là **mỗi nhánh có điều kiện rõ ràng và dẫn tới thao tác đúng**.

### 4.2. Sơ đồ cho tìm kiếm tuyến tính

```mermaid
flowchart TD
    S([Bắt đầu]) --> I["Nhận A, x; n ← length(A); i ← 0"]
    I --> W{"i < n?"}
    W -- "Có" --> C{"A[i] = x?"}
    C -- "Có" --> R["Trả về i"]
    C -- "Không" --> U["i ← i + 1"]
    U --> W
    W -- "Không" --> N["Trả về -1"]
    R --> E([Kết thúc])
    N --> E
```

Các đường đi được xác định:

- Khi `i < n` đúng, phần tử `A[i]` tồn tại theo giả định danh sách không bị thay đổi kích thước trong lúc duyệt.
- Nếu `A[i] = x` đúng, trả `i` và **không tiếp tục lặp**.
- Nếu khác `x`, tăng `i` rồi quay lại **kiểm tra điều kiện vòng lặp**.
- Nếu `i < n` sai, mọi vị trí đã được xét mà chưa có kết quả nên trả `-1`.

### 4.3. Kiểm tra sơ đồ trước khi dùng

Hãy theo từng đường đi:

1. **Nhánh thành công:** có tới được một bước `RETURN` hợp lệ không?
2. **Nhánh thất bại:** sau khi duyệt hết có bước trả kết quả không?
3. **Nhánh vòng lặp:** có cập nhật biến làm điều kiện thay đổi không?
4. **Trường hợp rỗng:** `n = 0` có đi trực tiếp đến `RETURN -1` không?
5. **An toàn chỉ số:** có đường nào truy cập `A[i]` khi `i ≥ n` không?

Một sơ đồ với hàng chục nhánh có thể khó đọc. Khi đó, nên tách các thao tác con thành những khối có tên rõ ràng, mỗi khối có hợp đồng đầu vào/đầu ra, thay vì cố vẽ mọi lệnh của toàn hệ thống lên một trang.

## 5. Bảng lần vết: nhìn thấy trạng thái của một lần chạy

**Lần vết thực hiện** (*tracing* hoặc *dry run* khi tự mô phỏng) là việc đi từng bước theo thuật toán với dữ liệu đã biết, ghi lại các **giá trị biến, điều kiện và hành động**.

Bảng lần vết không chỉ ghi đáp án cuối. Nó cho thấy **tại sao** chương trình đến đáp án đó, giúp phát hiện lỗi cập nhật biến, rẽ nhánh và điều kiện dừng.

### 5.1. Lần vết trường hợp tìm thấy

Cho:

```text
A = [4, 9, 2, 9]
x = 9
n = 4
```

Ghi một hàng cho **mỗi lần xét phần tử**, và thêm hàng sau vòng lặp nếu cần:

| Lần xét | `i` trước khi xét | `i < n` | `A[i]` | `A[i] = 9` | Thao tác |
| ---: | ---: | --- | ---: | --- | --- |
| 1 | 0 | Đúng | 4 | Sai | `i ← 1` |
| 2 | 1 | Đúng | 9 | Đúng | `RETURN 1` |

Kết quả là **`1`**. Phần tử ở vị trí `3` **không được đọc** trong lần chạy này: chương trình đã kết thúc ở vị trí đầu tiên khớp. Nếu bảng ghi thêm lần xét ở vị trí 3 thì nó không phản ánh đúng mã giả.

Một bảng chi tiết theo từng câu lệnh có thể viết:

| Bước | Lệnh/điều kiện | Giá trị quan sát sau bước |
| ---: | --- | --- |
| 0 | `n ← length(A); i ← 0` | `n = 4, i = 0` |
| 1 | Kiểm tra `i < n` | `0 < 4` → Đúng |
| 2 | Kiểm tra `A[i] = x` | `4 = 9` → Sai |
| 3 | `i ← i + 1` | `i = 1` |
| 4 | Kiểm tra `i < n` | `1 < 4` → Đúng |
| 5 | Kiểm tra `A[i] = x` | `9 = 9` → Đúng |
| 6 | `RETURN i` | Trả `1`; dừng |

Hai kiểu bảng đều hợp lệ. Bảng theo vòng lặp **gọn hơn**, còn bảng theo lệnh **chi tiết hơn** khi cần tìm chính xác một sai sót.

### 5.2. Lần vết trường hợp không tìm thấy

Giữ `A = [4, 9, 2, 9]`, đổi thành `x = 7`:

| Lần xét | `i` trước khi xét | `i < 4` | `A[i]` | `A[i] = 7` | Thao tác |
| ---: | ---: | --- | ---: | --- | --- |
| 1 | 0 | Đúng | 4 | Sai | `i ← 1` |
| 2 | 1 | Đúng | 9 | Sai | `i ← 2` |
| 3 | 2 | Đúng | 2 | Sai | `i ← 3` |
| 4 | 3 | Đúng | 9 | Sai | `i ← 4` |
| Sau vòng lặp | 4 | Sai (`4 < 4`) | Không đọc | Không kiểm tra | `RETURN -1` |

Khi `i = 4`, thuật toán **kiểm tra điều kiện vòng lặp rồi thoát**; nó không đọc `A[4]`. Ghi chính xác điều này giúp tránh một lỗi rất phổ biến khi mô phỏng bằng tay.

### 5.3. Trường hợp biên: danh sách rỗng

```text
A = []
x = 9
n = 0
i = 0

Kiểm tra i < n: 0 < 0 → Sai.
Không truy cập A[0].
Trả về -1.
```

Một bảng có thể kết thúc chỉ sau bước khởi tạo và một lần xét điều kiện. Không cần «tạo» một phần tử giả để điền thêm hàng.

### 5.4. Nguyên tắc lập bảng lần vết chính xác

- Ghi rõ **đầu vào ban đầu** và giá trị khởi tạo.
- Quy định mỗi hàng tương ứng **một lệnh**, **một lần lặp** hay **một lần gọi hàm**; không đổi quy ước giữa chừng.
- Phân biệt **giá trị trước** và **giá trị sau** khi cập nhật, đặc biệt với `i ← i + 1`.
- Viết kết quả điều kiện là **Đúng/Sai**, rồi chỉ ghi bước mà thuật toán thực sự thực hiện.
- Ghi lại thời điểm **RETURN/BREAK**, không diễn tiếp như thể hàm còn chạy.
- Với vòng lặp, luôn xét cả lần điều kiện trở thành **Sai**.
- Với biến chưa được gán, ghi «chưa khởi tạo» thay vì tự điền 0.

## 6. Từ mã giả sang Python và đối chiếu ba biểu diễn

Một hiện thực tương ứng:

```python
def tim_vi_tri_dau_tien(a: list[int], x: int) -> int:
    """Trả vị trí xuất hiện đầu tiên của x, hoặc -1 nếu không có."""
    n = len(a)
    i = 0

    while i < n:
        if a[i] == x:
            return i
        i += 1

    return -1


print(tim_vi_tri_dau_tien([4, 9, 2, 9], 9))  # 1
print(tim_vi_tri_dau_tien([4, 9, 2, 9], 7))  # -1
print(tim_vi_tri_dau_tien([], 9))            # -1
```

| Mã giả | Python | Ý nghĩa |
| --- | --- | --- |
| `n ← length(A)` | `n = len(a)` | Ghi số phần tử |
| `i ← 0` | `i = 0` | Khởi tạo chỉ số |
| `WHILE i < n DO` | `while i < n:` | Kiểm tra điều kiện trước mỗi vòng |
| `IF A[i] = x THEN` | `if a[i] == x:` | So sánh bằng |
| `RETURN i` | `return i` | Trả vị trí và kết thúc hàm |
| `i ← i + 1` | `i += 1` | Tăng chỉ số |
| `RETURN -1` | `return -1` | Biểu thị không tìm thấy |

Type hint `list[int]` và `int` giúp người đọc hiểu dự định sử dụng, nhưng **Python không tự cưỡng chế kiểu trong lúc chạy chỉ vì có type hint**. Nếu đầu vào đến từ JSON, tệp hoặc API, lớp giao tiếp vẫn cần kiểm tra định dạng, kiểu và kích thước trước khi gọi thuật toán theo hợp đồng của ứng dụng.

### Một hiện thực khác có thể cho cùng kết quả

```python
def tim_dau_tien_bang_for(a: list[int], x: int) -> int:
    for i, gia_tri in enumerate(a):
        if gia_tri == x:
            return i
    return -1
```

Mã này dùng `for` và `enumerate` thay vì tự quản lý `i` bằng `while`. Hai bản hiện thực cho cùng kết quả đối với danh sách có thể so sánh theo yêu cầu. Khi phân tích bảng lần vết, cần theo **câu lệnh thực sự của từng bản**, vì các biến trung gian và thời điểm cập nhật không hoàn toàn giống nhau.

## 7. Dùng bất biến vòng lặp để vượt qua việc «thử thấy đúng»

Bảng lần vết trên vài đầu vào giúp phát hiện lỗi, nhưng không chứng minh rằng thuật toán đúng trên **mọi danh sách hợp lệ**. Muốn lập luận tổng quát, ta tìm một **bất biến vòng lặp** (*loop invariant*): mệnh đề phải đúng tại một thời điểm quy ước trong mỗi vòng.

Đối với thuật toán tìm kiếm tuyến tính, trước mỗi lần đánh giá `i < n`, bất biến là:

> **Mọi vị trí từ `0` đến `i-1` đều đã được kiểm tra và không chứa `x`.**

### 7.1. Chứng minh ba bước

**Khởi tạo:** `i = 0` nên đoạn chỉ số `[0, i)` là rỗng. Mệnh đề «mọi phần tử trong đoạn ấy đều khác `x`» đúng một cách hiển nhiên.

**Duy trì:** nếu vòng lặp tiếp tục, `i < n`. Nếu `A[i] = x` thì hàm trả ngay chỉ số `i`; do bất biến, không có vị trí nào nhỏ hơn `i` chứa `x`, nên đó là kết quả đầu tiên. Nếu `A[i] ≠ x`, vị trí hiện tại cũng đã được loại trừ; khi tăng `i` lên 1, mọi vị trí trước chỉ số mới vẫn khác `x`. Bất biến được giữ.

**Kết thúc:** nếu vòng lặp thoát do `i ≥ n`, trong thuật toán này `i` bắt đầu từ 0 và tăng từng 1 khi chưa trả nên `i = n`. Bất biến cho biết mọi vị trí `0` đến `n-1` đều khác `x`; vì thế trả `-1` là đúng.

### 7.2. Vì sao vòng lặp chắc chắn kết thúc?

Mỗi lần không tìm thấy, `i` tăng đúng 1, trong khi `n` hữu hạn và không đổi. Số lượng vị trí chưa xét, `n - i`, là số nguyên không âm ở đầu mỗi vòng đang thực hiện và **giảm 1** khi tiếp tục mà chưa trả kết quả. Do đó vòng lặp không thể tiếp diễn vô hạn.

Kết hợp **bất biến + lập luận kết thúc** cho thấy thuật toán trả đúng đáp án và kết thúc trên mọi đầu vào thuộc phạm vi đã định.

### 7.3. Độ phức tạp

Với danh sách dài `n`:

- **Tốt nhất:** `O(1)` thời gian khi phần tử đầu tiên khớp; chỉ cần một phép so sánh chính.
- **Xấu nhất:** `O(n)` thời gian khi không có phần tử khớp hoặc chỉ khớp ở cuối.
- **Bộ nhớ phụ:** `O(1)` vì chỉ cần `n` và `i`, không tạo một danh sách phụ tỉ lệ với `n`.

Những phát biểu trên dùng mô hình xem phép truy cập một phần tử và phép so sánh là chi phí hằng số. Nếu từng phần tử là đối tượng rất lớn hoặc phép so sánh tốn nhiều thời gian, phải tính thêm chi phí đó. Nếu ta **lưu mọi hàng của bảng lần vết** vào bộ nhớ để gỡ lỗi, chi phí ghi log có thể là `O(n)`, nhưng đó là chi phí của công cụ quan sát chứ không phải bộ nhớ phụ của phiên bản thuật toán không ghi log.

## 8. Ví dụ thứ hai: thuật toán Euclid tìm ước chung lớn nhất

Để thấy ba cách biểu diễn hữu ích với vòng lặp **biến đổi nhiều biến**, ta xét thuật toán Euclid tính **ước chung lớn nhất** (*greatest common divisor – GCD*).

**Đặc tả:** nhận hai số nguyên không âm `a` và `b`, không được đồng thời bằng 0. Trả về `gcd(a,b)`, tức số nguyên dương lớn nhất chia hết cả hai. Quy ước `gcd(a,0) = a` khi `a > 0`.

### 8.1. Mã giả

```text
THUẬT_TOÁN UCLN(a, b)
    YÊU_CẦU: a, b là số nguyên không âm và a + b > 0

    WHILE b ≠ 0 DO
        r ← a MOD b
        a ← b
        b ← r
    END WHILE

    RETURN a
KẾT_THÚC
```

`a MOD b` là số dư khi chia `a` cho `b`; lệnh chỉ được dùng khi `b > 0`, điều này đúng trong thân vòng lặp bởi đầu vào không âm và điều kiện `b ≠ 0`.

**Thứ tự gán rất quan trọng.** Phải tính `r` trước khi thay giá trị `a`. Nếu gán `a ← b` rồi mới tính `a MOD b`, ta đang chia `b` cho chính nó, làm sai thuật toán.

### 8.2. Sơ đồ luồng

```mermaid
flowchart TD
    S([Bắt đầu]) --> V["Nhận a, b hợp lệ"]
    V --> D{"b ≠ 0?"}
    D -- "Có" --> R["r ← a MOD b"]
    R --> A["a ← b"]
    A --> B["b ← r"]
    B --> D
    D -- "Không" --> O["Trả về a"]
    O --> E([Kết thúc])
```

Lưu ý sơ đồ **giả định đã xác thực đầu vào** theo đặc tả. Nếu thiết kế một ứng dụng nhận chuỗi do người dùng nhập, sơ đồ tổng thể phải có nhánh xử lý lỗi kiểu và miền giá trị trước bước tính.

### 8.3. Bảng lần vết với `a = 48, b = 18`

| Vòng | `a` trước vòng | `b` trước vòng | `b ≠ 0` | `r = a MOD b` | `a, b` sau cập nhật |
| ---: | ---: | ---: | --- | ---: | --- |
| 1 | 48 | 18 | Đúng | 12 | `(18, 12)` |
| 2 | 18 | 12 | Đúng | 6 | `(12, 6)` |
| 3 | 12 | 6 | Đúng | 0 | `(6, 0)` |
| Kết thúc | 6 | 0 | Sai | Không tính | `RETURN 6` |

Ta được `gcd(48,18) = 6`. Bảng phản ánh rằng biến `a` **không giữ nguyên giá trị 48** mà thay đổi ở từng vòng; lần cuối `b = 0` thì **không thực hiện phép chia lấy dư**.

### 8.4. Cài đặt Python và lập luận đúng đắn

```python
def ucln(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("a và b phải là số nguyên")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Cần a, b không âm và không đồng thời bằng 0")

    while b != 0:
        r = a % b
        a = b
        b = r
    return a


print(ucln(48, 18))  # 6
print(ucln(12, 0))   # 12
print(ucln(0, 7))    # 7
```

**Bất biến:** giá trị `gcd(a,b)` không đổi qua các vòng, vì với `b > 0` và `r = a MOD b`:

$$
\gcd(a,b)=\gcd(b,r).
$$

Sau mỗi vòng, `b` trở thành phần dư `r` thỏa `0 ≤ r < b`, nên `b` giảm nghiêm ngặt khi còn dương. Do đó vòng lặp kết thúc; khi `b = 0` thì `gcd(a,0)=a` (với `a>0`), là đáp án.

Điểm đáng học ở ví dụ này là **bảng lần vết** giúp kiểm tra thứ tự cập nhật và **bất biến** giúp giải thích tại sao việc biến đổi `(a,b)` vẫn giữ được đại lượng cần tính.

## 9. Ví dụ thứ ba: biến tích lũy và nhánh điều kiện trong vòng lặp

Xét bài toán tính tổng **các số dương** trong danh sách số nguyên. Một số có giá trị bằng 0 hoặc âm **không được cộng**.

### 9.1. Mã giả

```text
THUẬT_TOÁN TongSoDuong(A)
    tong ← 0
    FOR mỗi gia_tri trong A DO
        IF gia_tri > 0 THEN
            tong ← tong + gia_tri
        END IF
    END FOR
    RETURN tong
KẾT_THÚC
```

### 9.2. Sơ đồ luồng

```mermaid
flowchart TD
    S([Bắt đầu]) --> I["tong ← 0; i ← 0; n ← length(A)"]
    I --> W{"i < n?"}
    W -- "Có" --> C{"A[i] > 0?"}
    C -- "Có" --> P["tong ← tong + A[i]"]
    C -- "Không" --> U["i ← i + 1"]
    P --> U
    U --> W
    W -- "Không" --> R["Trả về tong"]
    R --> E([Kết thúc])
```

Sơ đồ dùng một biến `i` để thể hiện vòng `FOR mỗi giá trị` dưới dạng lặp chỉ số. Điều này không thay đổi tập phần tử được xử lý nếu danh sách ổn định và được duyệt theo đúng thứ tự.

### 9.3. Bảng lần vết cho `A = [3, -2, 0, 5]`

| Vòng | `i` | `A[i]` | `A[i] > 0` | `tong` trước | `tong` sau |
| ---: | ---: | ---: | --- | ---: | ---: |
| Khởi tạo | 0 | — | — | — | 0 |
| 1 | 0 | 3 | Đúng | 0 | 3 |
| 2 | 1 | -2 | Sai | 3 | 3 |
| 3 | 2 | 0 | Sai | 3 | 3 |
| 4 | 3 | 5 | Đúng | 3 | 8 |
| Kết thúc | 4 | Không đọc | `i < 4` sai | 8 | `RETURN 8` |

Lần vết làm rõ rằng `tong` **không thay đổi** khi gặp số âm hoặc 0. Nếu người học nhầm `tong ← gia_tri` với `tong ← tong + gia_tri`, bảng sẽ cho thấy tổng bị ghi đè ở mỗi vòng.

**Bất biến gợi ý:** trước vòng với chỉ số `i`, `tong` bằng tổng của **các giá trị dương trong tiền tố `A[0:i]`**. Khi một phần tử dương được cộng, bất biến duy trì; khi phần tử không dương bị bỏ qua, bất biến cũng duy trì. Sau khi duyệt hết, `tong` chính là đáp án.

## 10. Chọn độ chi tiết của bảng lần vết

Không phải mọi thuật toán đều cần bảng với một hàng cho từng lệnh máy. Cần chọn **điểm quan sát** phù hợp với điều đang muốn kiểm tra.

| Loại thuật toán | Nên theo dõi | Lỗi thường được phát hiện |
| --- | --- | --- |
| Tìm kiếm tuyến tính | Chỉ số, phần tử xét, kết quả so sánh | Bỏ qua vị trí đầu/cuối, tiếp tục sau `return` |
| Thuật toán Euclid | Hai biến `a,b`, số dư `r` | Gán sai thứ tự, chia cho 0 |
| Thuật toán tính tổng | Tổng trước/sau, điều kiện chọn phần tử | Ghi đè biến tích lũy, cộng nhầm giá trị |
| Tìm kiếm nhị phân | `left`, `right`, `mid`, nhánh được chọn | Dịch biên sai, vòng lặp không tiến triển |
| Thuật toán sắp xếp | Chỉ số vòng ngoài/vòng trong, phần tử đổi chỗ | Đổi sai vị trí, vượt giới hạn |
| Hàm đệ quy | Tham số mỗi lời gọi, điểm dừng, giá trị trả về | Thiếu điều kiện dừng, nhầm thứ tự trả kết quả |

### 10.1. Một ví dụ theo dõi đệ quy

Hàm tính giai thừa của số nguyên không âm:

```python
def giai_thua(n: int) -> int:
    if n == 0:
        return 1
    return n * giai_thua(n - 1)
```

Với `giai_thua(3)`, lời gọi đi sâu rồi trả ngược:

```text
Gọi giai_thua(3)
  Gọi giai_thua(2)
    Gọi giai_thua(1)
      Gọi giai_thua(0) → 1
    Trả 1 × 1 = 1
  Trả 2 × 1 = 2
Trả 3 × 2 = 6
```

Bảng cho đệ quy có thể thêm các cột **độ sâu ngăn xếp**, **tham số n** và **giá trị đang chờ trả về**. Đừng ghi một giá trị trả về khi lời gọi con **chưa hoàn thành**. Trong hệ thống thật, cần kiểm tra miền đầu vào và giới hạn độ sâu ngăn xếp; ví dụ ở trên giả định `n` là số nguyên không âm.

### 10.2. Lần vết không giống đo hiệu năng

Một bảng có `n` hàng không trực tiếp cho biết chương trình mất bao nhiêu mili giây. Bảng mô tả **các bước logic**. Để đo thời gian thật, còn phải xét CPU, trình biên dịch/interpreter, cấu trúc dữ liệu, cache, hệ điều hành và I/O. Việc thêm lệnh ghi log ở mỗi bước còn có thể làm chương trình chậm đi.

**Phân tích độ phức tạp** dùng số phép toán theo kích thước đầu vào và mô hình chi phí, còn **lần vết** mô tả một trường hợp cụ thể. Hai cách kiểm tra bổ sung cho nhau.

## 11. Những lỗi thường gặp khi viết, vẽ và lần vết

| Lỗi | Dấu hiệu | Cách sửa |
| --- | --- | --- |
| Nhầm phép gán và so sánh | Dùng `i = i + 1` mà không nói rõ ý là gán | Dùng `i ← i + 1` trong mã giả |
| Sai ranh giới vòng lặp | Đọc `A[n]` hoặc bỏ sót `A[n-1]` | Với chỉ số từ 0, dùng `0 ≤ i < n` |
| Không cập nhật biến vòng lặp | Điều kiện luôn đúng, chương trình lặp mãi | Xác định biến làm vòng lặp tiến triển |
| Quên trường hợp rỗng | Truy cập phần tử đầu khi danh sách không có phần tử | Xét `n = 0` trước khi đọc `A[0]` |
| Nhánh sơ đồ không gắn nhãn | Không biết «Có/Không» đi đâu | Gắn nhãn cho mọi nhánh quyết định |
| Vẽ nhánh sau `RETURN` vẫn tiếp tục | Bảng ghi bước không thể xảy ra | Dừng lần vết tại `RETURN` |
| Ghi biến sau cập nhật ở cột «trước» | Bảng cho kết quả sai dù mã giả đúng | Định nghĩa thời điểm quan sát cho từng cột |
| Nhầm `BREAK` với `RETURN` | Thoát vòng lặp bị hiểu là thoát hàm | Mô tả rõ phạm vi mỗi lệnh |
| Bỏ qua đầu vào không hợp lệ | Xem lỗi dữ liệu như kết quả «không tìm thấy» | Xác định hợp đồng đầu vào và lỗi riêng |
| Xem vài lần chạy đúng là chứng minh | Thuật toán có thể sai ở biên hoặc quy mô khác | Dùng bất biến, lập luận kết thúc và kiểm thử |

### Phân biệt `RETURN`, `BREAK` và `CONTINUE`

- `RETURN` kết thúc **lần gọi hàm hiện tại** và trả về một giá trị (hoặc không, tùy ngôn ngữ).
- `BREAK` thường thoát khỏi **vòng lặp gần nhất**, sau đó tiếp tục lệnh phía sau vòng lặp.
- `CONTINUE` bỏ qua phần còn lại của **vòng lặp hiện tại** và chuyển tới lần lặp kế tiếp theo quy tắc ngôn ngữ.

Khi chuyển mã giả sang sơ đồ, ba thao tác tạo **ba đường đi khác nhau**. Ví dụ tìm kiếm tuyến tính dùng `RETURN i`, vì mục tiêu là kết thúc cả phép tìm kiếm ngay khi gặp vị trí đầu tiên phù hợp.

## 12. Cách tự kiểm tra tính nhất quán giữa ba biểu diễn

Một phương pháp đối chiếu hiệu quả:

**Bước 1 — Kiểm tra hợp đồng.** Mã giả, sơ đồ và bảng dùng cùng danh sách, giá trị tìm, chỉ số gốc, điều kiện đầu ra và cách báo lỗi.

**Bước 2 — Ánh xạ từng khối.** Mỗi phép gán, điều kiện và bước trả kết quả trong mã giả có đường tương ứng trên sơ đồ. Không tự thêm nhánh hoặc bỏ điều kiện.

**Bước 3 — Dò từng trạng thái.** Bắt đầu từ giá trị khởi tạo, đi theo sơ đồ. Ở mỗi nhánh, dùng **giá trị của biến tại thời điểm đó** để quyết định Có/Không. Ghi dữ liệu vào bảng.

**Bước 4 — Thử các trường hợp biên.** Ít nhất gồm đầu vào rỗng, phần tử ở đầu, phần tử ở cuối, có nhiều phần tử giống nhau và không tìm thấy.

**Bước 5 — Kiểm tra kết thúc.** Mọi đường thực thi hợp lệ có kết thúc không? Có biến đo độ tiến triển hoặc điều kiện khác bảo đảm không lặp vô hạn không?

**Bước 6 — Lập luận đúng đắn.** Xác định bất biến, chứng minh khởi tạo–duy trì–kết thúc; đối chiếu với yêu cầu tìm vị trí đầu tiên.

### Gợi ý bộ tình huống để tự kiểm tra

| Đầu vào `A` | `x` | Kết quả đúng | Trường hợp được kiểm tra |
| --- | ---: | ---: | --- |
| `[]` | 7 | -1 | Danh sách rỗng |
| `[7]` | 7 | 0 | Một phần tử trùng |
| `[5]` | 7 | -1 | Một phần tử không trùng |
| `[7, 1, 2]` | 7 | 0 | Tìm ở đầu |
| `[4, 6, 7]` | 7 | 2 | Tìm ở cuối |
| `[4, 7, 2, 7]` | 7 | 1 | Nhiều phần tử trùng, lấy vị trí đầu |
| `[4, 9, 2, 9]` | 7 | -1 | Không tìm thấy trong danh sách dài |

Các trường hợp này **làm tăng độ tin cậy** cho mã giả và bản hiện thực, nhưng không thay thế lập luận tổng quát cho mọi đầu vào.

## 13. Ứng dụng trong chương trình và hệ thống thực tế

### 13.1. API và quy tắc nghiệp vụ

Giả sử một dịch vụ xét học viên có đủ điều kiện đăng ký một học phần. Mã giả có thể tách:

```text
Nhận yêu cầu đăng ký
Kiểm tra mã học viên và mã lớp hợp lệ
Đọc trạng thái cần thiết từ cơ sở dữ liệu
IF học viên đã đăng ký THEN trả kết quả "trùng đăng ký"
IF chưa đạt tiên quyết THEN trả "thiếu điều kiện"
IF lớp không còn chỗ THEN trả "hết chỗ"
Tạo đăng ký theo cơ chế giao dịch phù hợp
Trả kết quả thành công
```

Sơ đồ luồng giúp kiểm tra **thứ tự các nhánh lỗi** và xem tất cả đường đi có phản hồi hay không. Bảng lần vết giúp tái hiện một yêu cầu cụ thể với dữ liệu trạng thái đã biết.

Tuy nhiên, khi **nhiều yêu cầu chạy đồng thời**, bảng lần vết của một yêu cầu không đủ để phát hiện mọi lỗi cạnh tranh. Ta còn phải mô hình hóa **sự xen kẽ thao tác**, trạng thái chia sẻ và cơ chế giao dịch/nguyên tử để không đăng ký vượt số chỗ. Đây là nơi tư duy thuật toán kết nối với cơ sở dữ liệu, hệ điều hành và mạng.

### 13.2. Gỡ lỗi chương trình

Khi kết quả không đúng, ta có thể đặt **điểm dừng** (*breakpoint*) hoặc ghi log những biến chính, rồi đối chiếu với bảng lần vết dự kiến. Ví dụ ở tìm kiếm tuyến tính:

- Giá trị `i` có nằm trong phạm vi hợp lệ không?
- Điều kiện so sánh có dùng đúng giá trị `x` không?
- Có tăng `i` khi so sánh sai không?
- Chương trình có dừng ngay khi tìm thấy vị trí đầu tiên không?

Khi xử lý dữ liệu nhạy cảm, việc ghi log phải tuân theo quy tắc bảo vệ thông tin; không cần ghi toàn bộ danh sách hay thông tin cá nhân nếu chỉ cần chỉ số và kết quả điều kiện để tái hiện lỗi.

### 13.3. Từ sơ đồ đến tự động hóa

Sơ đồ luồng còn hữu ích cho quy trình nhiều bước: xử lý đơn hàng, bộ lọc dữ liệu, trình cài đặt hoặc kịch bản kiểm thử. Nhưng một sơ đồ **quy trình nghiệp vụ** có thể mô tả sự phối hợp giữa người, dịch vụ và kho dữ liệu, còn **sơ đồ luồng thuật toán** thường mô tả logic xử lý của một phép tính cụ thể. Cần nêu đúng phạm vi trước khi dùng chung ký hiệu.

## 14. Bài tập tự luyện

### Bài 1 — Viết mã giả từ yêu cầu

Cho danh sách `A` gồm các số nguyên. Hãy viết mã giả trả về **số lượng phần tử chẵn** trong danh sách. Với `A = [2, 5, 8, 8, 3]`, hãy lập bảng lần vết gồm chỉ số, giá trị xét và biến đếm sau vòng.

**Gợi ý:** bắt đầu `dem ← 0`; duyệt mỗi phần tử; nếu `A[i] MOD 2 = 0` thì tăng `dem`. Các giá trị sau từng vòng là `1, 1, 2, 3, 3`; kết quả cuối là **3**. Danh sách rỗng trả 0.

### Bài 2 — Tìm lỗi sơ đồ

Một sơ đồ tìm kiếm tuyến tính khởi tạo `i = 0` và kiểm tra `i ≤ length(A)` trước khi đọc `A[i]`. Hãy chỉ ra lỗi, vẽ lại điều kiện đúng và lần vết với danh sách rỗng.

**Đáp án đối chiếu:** phải kiểm tra `i < length(A)`. Với danh sách rỗng, `0 < 0` sai nên đi thẳng đến `RETURN -1`, không được truy cập `A[0]`.

### Bài 3 — Bảng lần vết thuật toán Euclid

Áp dụng thuật toán Euclid để tính `gcd(84,30)`. Ghi từng vòng với cột `a`, `b`, `r` và cặp sau cập nhật.

**Đáp án đối chiếu:**

```text
(84,30): r = 24  → (30,24)
(30,24): r = 6   → (24,6)
(24,6):  r = 0   → (6,0)
Trả về 6.
```

### Bài 4 — Nhánh Có/Không

Viết mã giả xét một điểm nguyên từ 0 đến 100: nếu `diem ≥ 50` thì trả `"Đạt"`, ngược lại trả `"Chưa đạt"`. Vẽ sơ đồ có một hình quyết định; lập bảng cho các điểm `49`, `50` và `51`.

**Gợi ý:** chỉ có một phép so sánh chính. `49` vào nhánh Không; `50` và `51` vào nhánh Có. Tại ngưỡng, dấu `≥` khác `>`.

### Bài 5 — Chứng minh bằng bất biến

Với thuật toán tính tổng các số dương ở phần 9, hãy phát biểu bất biến vòng lặp và chứng minh khởi tạo, duy trì, kết thúc. Điều gì xảy ra với danh sách `[-2, 0, -4]`?

**Gợi ý:** biến `tong` luôn bằng tổng các số dương đã xét. Vì không có số dương, `tong` giữ bằng 0 và hàm trả **0**.

### Bài 6 — So sánh hai hiện thực

Viết lại thuật toán tìm kiếm tuyến tính bằng `FOR`, không dùng `WHILE`. Hai bản có cùng kết quả không nếu `A = [4, 9, 2, 9]` và `x = 9`? Hãy chỉ ra điểm tương ứng giữa biến chỉ số của hai bản.

**Gợi ý:** cả hai phải trả `1`; `FOR` tự quản lý thứ tự duyệt, còn `WHILE` cập nhật `i` tường minh. Nếu bản `FOR` tiếp tục chạy và ghi đè kết quả khi gặp `9` ở vị trí 3, nó đã **đổi đặc tả** từ «đầu tiên» thành «cuối cùng».

### Bài 7 — Lần vết hàm đệ quy

Vẽ sơ đồ gọi/trả về cho `giai_thua(4)` và tính số lần gọi hàm, bao gồm lời gọi cơ sở `giai_thua(0)`.

**Đáp án:** có **5** lần gọi với `n = 4,3,2,1,0`; kết quả là `4! = 24`. Nếu chỉ ghi bốn phép nhân mà quên lời gọi cơ sở, bảng chưa mô tả toàn bộ tiến trình tính.

## 15. Bảng kiểm trước khi hoàn thiện một thuật toán

1. **Đặc tả:** đầu vào, đầu ra, trường hợp lỗi, chỉ số và tiêu chí đúng đã rõ chưa?
2. **Mã giả:** câu lệnh gán, so sánh, điều kiện, lặp và trả về có thống nhất ký hiệu không?
3. **Sơ đồ luồng:** mọi nhánh quyết định có nhãn, mọi vòng quay về đúng điểm kiểm tra và mọi đường hợp lệ đều kết thúc không?
4. **Bảng lần vết:** đã chọn đầu vào, quy tắc mỗi hàng, thời điểm cập nhật và ghi đúng nhánh thực sự chạy chưa?
5. **Trường hợp biên:** đã thử rỗng, một phần tử, đầu/cuối, trùng lặp và không tìm thấy chưa?
6. **Tính đúng đắn:** có bất biến phù hợp và lập luận khi vòng lặp kết thúc không?
7. **Độ phức tạp:** đã tách chi phí thuật toán khỏi chi phí ghi log, I/O và môi trường thực thi chưa?
8. **Chuyển thành chương trình:** phép so sánh, kiểu dữ liệu, giới hạn và các lỗi đã được cài đúng theo hợp đồng chưa?

**Ghi nhớ:** **mã giả** diễn đạt *thuật toán làm gì theo thứ tự nào*; **sơ đồ luồng** diễn đạt *đường điều khiển qua các nhánh và vòng lặp*; **bảng lần vết** diễn đạt *các giá trị thực sự thay đổi ra sao trên một đầu vào*. Kết hợp chúng với đặc tả, kiểm thử trường hợp biên và bất biến vòng lặp giúp chuyển một ý tưởng giải quyết vấn đề thành chương trình có thể kiểm tra và giải thích.
