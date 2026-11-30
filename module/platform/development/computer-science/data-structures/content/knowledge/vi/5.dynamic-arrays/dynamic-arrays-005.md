# Hệ số tăng trưởng và đánh đổi giữa sao chép với bộ nhớ dư

Một **mảng động (dynamic array)** cho phép thêm phần tử vào cuối ngay cả khi ban đầu ta chưa biết tổng số phần tử. Để làm được điều đó, nó thường cấp phát vùng lưu trữ có **sức chứa lớn hơn số phần tử hiện tại**. Khi vùng lưu trữ đầy, mảng phải tăng sức chứa, và việc tăng có thể cần cấp phát một bộ đệm mới rồi **di chuyển hoặc sao chép toàn bộ phần tử đang có**.

Vậy nên tăng sức chứa thêm bao nhiêu mỗi lần? Nếu tăng quá ít, chương trình liên tục cấp phát và sao chép. Nếu tăng quá nhiều, chương trình dành ra nhiều ô bộ nhớ chưa sử dụng. **Hệ số tăng trưởng (growth factor)** chính là tham số giúp cân bằng hai loại chi phí này.

Bài thuộc chương **Mảng động** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp. Ở đây, ta dùng mảng động để thấy rõ rằng một thao tác có thể **rất đắt ở trường hợp xấu nhất**, nhưng **rẻ khi phân tích khấu hao**, và cái giá phải trả cho tốc độ có thể là bộ nhớ dự phòng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `size`, `capacity` và lượng bộ nhớ dự phòng trong một mảng động.
2. Giải thích quy tắc tăng dung lượng bằng hệ số `g > 1` và so sánh với tăng bằng lượng cố định.
3. Tính số lần cấp phát lại, số phần tử phải sao chép và số ô trống sau một chuỗi thao tác `append`.
4. Chứng minh vì sao tăng dung lượng theo cấp số nhân cho `append` **thời gian khấu hao `O(1)`**.
5. Ước lượng mức bộ nhớ dư ngay sau khi tăng và mức bộ nhớ đỉnh trong quá trình chuyển vùng lưu trữ.
6. Lựa chọn chiến lược `reserve`, tăng/giảm dung lượng và ngưỡng thu hẹp phù hợp tải thực tế.

## 2. Ba đại lượng quan trọng: size, capacity và slack

Trong mảng động, cần tách bạch:

| Đại lượng | Ý nghĩa | Điều kiện |
|---|---|---|
| **`size`** | Số phần tử đang có hiệu lực trong mảng | `0 ≤ size ≤ capacity` |
| **`capacity`** | Số vị trí có thể chứa trước khi cần tăng sức chứa | `capacity ≥ size` |
| **`slack = capacity - size`** | Số vị trí hiện được dành sẵn nhưng chưa chứa phần tử | `slack ≥ 0` |

Ví dụ một mảng có bốn giá trị và tám vị trí:

```text
index:      0    1    2    3    4    5    6    7
          ┌────┬────┬────┬────┬────┬────┬────┬────┐
storage:  │ 12 │  7 │ 30 │  9 │    │    │    │    │
          └────┴────┴────┴────┴────┴────┴────┴────┘
            └── 4 phần tử ──┘ └── 4 ô dự phòng ──┘

size = 4, capacity = 8, slack = 4
```

Các **bất biến** quan trọng là `0 ≤ size ≤ capacity` và mọi phần tử tại vị trí `0, 1, …, size - 1` đều hợp lệ theo hợp đồng của cấu trúc. Vùng từ `size` đến `capacity - 1` được dành cho việc mở rộng về sau; trong C++ chẳng hạn, những vị trí đó **chưa nhất thiết chứa đối tượng đã được khởi tạo**. Vì thế không được truy cập chúng như các phần tử đang có.

Khi thêm cuối:

- Nếu `size < capacity`, ghi phần tử mới tại vị trí `size` rồi tăng `size`. Không cần cấp phát lại vùng chứa.
- Nếu `size == capacity`, phải bảo đảm có thêm chỗ. Với một bộ đệm liên tiếp, quá trình này **có thể** gồm cấp phát vùng lớn hơn, di chuyển/sao chép `size` phần tử, giải phóng vùng cũ rồi thêm phần tử mới.

**Lưu ý về từ “sao chép”:** bài dùng “sao chép/di chuyển” để chỉ công việc chuyển dữ liệu sang vùng chứa mới. Cài đặt có thể **move** đối tượng thay vì tạo bản sao sâu; chi phí và ngữ nghĩa phụ thuộc kiểu phần tử, ngôn ngữ và thư viện.

## 3. Quy tắc tăng sức chứa bằng hệ số g

Một chiến lược thông dụng là chọn hệ số `g > 1`, khi mảng đầy sẽ tăng sức chứa theo:

\[
\boxed{C_{\mathrm{new}}=\max(C_{\mathrm{old}}+1,\lceil gC_{\mathrm{old}}\rceil)}.
\]

Trong đó `C` là `capacity`, `\lceil x\rceil` là làm tròn lên. Công thức giả sử `C_{\mathrm{old}} > 0`; khi `capacity = 0`, cần quy định sức chứa ban đầu (ví dụ `1`) để không bị kẹt ở `0`.

| Hệ số `g` | Khi `capacity = 8`, sức chứa mới | Đặc điểm trực quan |
|---|---:|---|
| `1.25` | `10` | Ít ô mới, có thể phải mở rộng sớm hơn |
| `1.5` | `12` | Mức dự phòng trung gian |
| `2` | `16` | Dư nhiều hơn ngay sau khi mở rộng, thường ít lần mở rộng hơn |

Với quy tắc nhân hệ số, sức chứa tăng gần theo **cấp số nhân**: `C_0, gC_0, g^2C_0, …`, có làm tròn trong triển khai. Chọn hệ số là một **quyết định thiết kế**, không phải thuộc tính bất biến của kiểu “mảng động”: các thư viện khác nhau, thậm chí các phiên bản khác nhau của cùng một thư viện, có thể sử dụng chính sách khác.

### Tăng theo lượng cố định khác gì?

Giả sử luôn tăng thêm `k` ô thay vì nhân hệ số:

\[
C_{\mathrm{new}}=C_{\mathrm{old}}+k.
\]

Nếu khởi đầu với sức chứa `k`, để thêm `n` phần tử cần khoảng `n/k` lần mở rộng. Mỗi lần mở rộng phải sao chép một mảng ngày càng dài, khiến tổng số phần tử được sao chép xấp xỉ:

\[
k+2k+3k+\cdots+\left(\frac nk-1\right)k
=\Theta\!\left(\frac{n^2}{k}\right)
\]

khi `k` là một hằng số cố định và `n` lớn hơn `k`. Do đó, tổng thời gian cho `n` lần `append` có thể là `\Theta(n^2)`, tức chi phí khấu hao **`\Theta(n)` mỗi lần** khi `k` cố định.

Tăng bằng lượng cố định giúp giới hạn số ô dư ở mỗi thời điểm nhưng có thể đánh đổi bằng quá nhiều lần di chuyển dữ liệu. Muốn duy trì `append` khấu hao `O(1)` trong mô hình thông thường, tăng dung lượng **theo một tỷ lệ cố định lớn hơn 1** là cách phổ biến.

## 4. Quan sát qua mười lần thêm

Giả sử ban đầu mảng rỗng nhưng có `capacity = 1`, mỗi `append` thêm một phần tử và chỉ mở rộng khi đã đầy. Dùng đúng quy tắc `ceil(g × capacity)`:

| Hệ số | Các sức chứa sau mỗi lần mở rộng | Số lần mở rộng | Tổng phần tử cũ được sao chép/di chuyển | Capacity sau 10 lần thêm | Ô dư |
|---|---|---:|---:|---:|---:|
| `g = 1.25` | `1 → 2 → 3 → 4 → 5 → 7 → 9 → 12` | `7` | `31` | `12` | `2` |
| `g = 1.5` | `1 → 2 → 3 → 5 → 8 → 12` | `5` | `19` | `12` | `2` |
| `g = 2` | `1 → 2 → 4 → 8 → 16` | `4` | `15` | `16` | `6` |

Đối với `g = 2`, các lần mở rộng lần lượt xảy ra trước khi thêm phần tử thứ `2`, `3`, `5` và `9`. Số phần tử cũ phải chuyển là `1 + 2 + 4 + 8 = 15`. Có thêm **10 lần ghi phần tử mới**, nên nếu chỉ đếm các phép ghi/di chuyển một phần tử, tổng là `10 + 15 = 25` lần.

Đối với `g = 1.5`, số phần tử phải chuyển là `1 + 2 + 3 + 5 + 8 = 19`. Sau 10 lần thêm, mảng có 2 ô dư, ít hơn 6 ô dư của lựa chọn `g = 2`.

**Không nên suy luận rằng `g = 2` luôn sử dụng nhiều bộ nhớ hơn ở mọi thời điểm.** Trong ví dụ này, nếu dừng đúng sau 8 lần thêm thì `g = 2` có `capacity = 8`, còn `g = 1.5` cũng có `capacity = 8`. Ở một số kích thước khác, mảng có hệ số nhỏ hơn vẫn có thể vừa bước sang lần mở rộng mới và có sức chứa cao hơn mảng dùng hệ số lớn. Điều có thể phân tích là **xu hướng, giới hạn và phân phối chi phí**, không chỉ một ảnh chụp ở một giá trị `n`.

## 5. Vì sao tăng theo cấp số nhân có chi phí khấu hao O(1)?

Một lần `append` khi mảng còn chỗ trống tốn `\Theta(1)` theo mô hình sao chép/ghi một phần tử có giá hằng số. Nhưng một lần `append` gây mở rộng vùng chứa có thể phải chuyển `n` phần tử và tốn `\Theta(n)`.

Nghe có vẻ mâu thuẫn khi nói **`append` khấu hao `O(1)`**. Sự khác nhau nằm ở việc:

- **Worst case của một thao tác:** có thể là `\Theta(n)`.
- **Amortized cost:** phân bổ tổng chi phí của **một chuỗi nhiều thao tác** cho từng thao tác trong chuỗi.

### Tổng chi phí chuyển phần tử tạo thành cấp số nhân

Trước hết giả sử không làm tròn, sức chứa tăng chính xác từ `C` lên `gC`. Nếu trải qua `r` lần mở rộng, các lần chuyển dữ liệu có kích thước:

\[
C_0,\; gC_0,\; g^2C_0,\;\ldots,\;g^{r-1}C_0.
\]

Gọi `C_r = g^rC_0` là sức chứa cuối. Tổng phần tử phải chuyển:

\[
\begin{aligned}
M_r
&=C_0+gC_0+\cdots+g^{r-1}C_0\\
&=C_0\frac{g^r-1}{g-1}\\
&=\frac{C_r-C_0}{g-1}.
\end{aligned}
\]

Nếu có `n` phần tử sau lần tăng cuối cùng, lần tăng này chỉ xảy ra khi gần chạm sức chứa trước đó. Vì vậy `C_r` cùng bậc với `n` (cụ thể `C_r < gn` trong mô hình khởi đầu với sức chứa dương và chỉ tăng khi đầy). Với `g > 1` **cố định**:

\[
\boxed{M(n)=O\!\left(\frac{g}{g-1}n\right)=O(n)}.
\]

Việc làm tròn lên có thể làm các mức tăng không hoàn toàn bằng `g`, nhưng với quy tắc ở mục 3, các mức sức chứa vẫn tăng ít nhất theo tỷ lệ `g`. Bằng cách chặn ngược từ sức chứa cuối, tổng sao chép vẫn bị chặn bởi một cấp số nhân, nên kết quả `O(n)` không đổi.

Ta còn phải ghi `n` phần tử mới, chi phí `O(n)`. Vì thế:

\[
\underbrace{O(n)}_{\text{ghi phần tử mới}}
+\underbrace{O(n)}_{\text{chuyển phần tử cũ}}
=O(n)
\quad\Longrightarrow\quad
\boxed{\text{append khấu hao }O(1)}.
\]

Trong phân tích trên, `g` được xem là **hằng số độc lập với `n`**. Nếu chọn `g` thay đổi theo `n` và tiến rất sát `1`, các hệ số và thậm chí bậc chi phí có thể thay đổi. Kết quả cũng giả sử thao tác ghi/chuyển một phần tử có chi phí hằng số; với phần tử có bản sao sâu đắt đỏ cần tính thêm chi phí đó.

### Ý nghĩa thực tế của giới hạn

Hệ số `\frac{g}{g-1}` trong cận trên cho tổng lần chuyển tăng mạnh khi `g` sát `1`:

| `g` | Hệ số trong cận trên xấp xỉ `g/(g-1)` |
|---|---:|
| `1.125` | `9` |
| `1.25` | `5` |
| `1.5` | `3` |
| `2` | `2` |

Đây là **hệ số của một cận trên**, không phải số lần sao chép thực tế được bảo đảm cho mọi `n`. Ví dụ `g = 2` và `n = 10` có `15` lần chuyển, chứ không phải đúng `2n = 20`. Tuy nhiên, bảng cho thấy vì sao hệ số gần `1` dễ khiến chi phí sao chép trở nên đáng kể dù `Big-O` vẫn là `O(n)` cho cả chuỗi.

## 6. Chứng minh khấu hao bằng cách “để dành chi phí”

Có thể hiểu kết quả bằng phương pháp **hạch toán (accounting method)**: mỗi lần `append` được “tính” một mức phí cố định cao hơn công việc thực tế của lần đó. Phần dư được giữ lại để thanh toán các lần mở rộng hiếm gặp.

Ví dụ với `g = 2`:

1. Sau khi sức chứa tăng từ `C` lên `2C`, mảng có khoảng `C` ô trống để tiếp tục thêm.
2. Phải có khoảng `C` lần thêm mới để điền đầy vùng dự phòng trước lần mở rộng kế tiếp.
3. Lần mở rộng kế tiếp chuyển khoảng `2C` phần tử cũ. Chia chi phí ấy cho khoảng `C` lần thêm trước đó, mỗi lần chỉ cần đóng góp một **hằng số** đơn vị chi phí.

Đó là trực giác của `amortized O(1)`. Nó **không** có nghĩa hệ thống thực sự thu tiền hay mỗi lần thêm đều có thời gian như nhau. Lần phải cấp phát lại vẫn có thể gây **đỉnh độ trễ**.

Ngoài ra, khấu hao **không phải kỳ vọng**: kết quả ở đây không cần giả định đầu vào ngẫu nhiên hay thời điểm thêm phần tử tuân theo phân phối xác suất nào. Nó dựa trên quy tắc dung lượng và tổng công việc thực hiện.

## 7. Bộ nhớ dư: đổi thêm lần sao chép lấy dung lượng dự phòng

Ngay sau khi mảng đầy ở sức chứa `C` và ta thêm một phần tử, sức chứa mới xấp xỉ `gC`, còn số phần tử mới là `C+1`. Số ô dư:

\[
\mathrm{slack}\approx gC-(C+1)=(g-1)C-1.
\]

Với `C` lớn, bỏ qua ảnh hưởng làm tròn và một phần tử vừa thêm, tỷ lệ bộ nhớ dư **so với sức chứa** ngay sau mở rộng gần bằng:

\[
\boxed{\frac{\mathrm{slack}}{\mathrm{capacity}}
\approx \frac{gC-C}{gC}=1-\frac1g}.
\]

Nếu tính ô dư **so với số phần tử đang có**, tỷ lệ gần bằng:

\[
\boxed{\frac{\mathrm{slack}}{\mathrm{size}}\approx g-1}.
\]

Hai tỷ lệ này dùng **mẫu số khác nhau**, nên phải ghi rõ khi thảo luận bộ nhớ.

| Hệ số `g` | Tỷ lệ ô dư / sức chứa ngay sau khi tăng, xấp xỉ | Tỷ lệ ô dư / số phần tử ngay sau khi tăng, xấp xỉ |
|---|---:|---:|
| `1.125` | `11.1%` | `12.5%` |
| `1.25` | `20%` | `25%` |
| `1.5` | `33.3%` | `50%` |
| `2` | `50%` | `100%` |

Những tỷ lệ này là **giới hạn gần đúng ở thời điểm ngay sau mở rộng** với `C` đủ lớn, không phải lượng lãng phí cố định trong toàn bộ thời gian chạy. Khi các lần `append` tiếp theo sử dụng ô trống, `slack` giảm dần cho đến 0. Với hệ số tăng trưởng cố định, sức chứa vẫn cùng bậc `O(n)` theo số phần tử đang có, nếu không có việc chủ động giữ một sức chứa lớn quá mức.

**Ước lượng theo byte:** với bộ đệm lưu trực tiếp các phần tử có kích thước cố định `s` byte, vùng chứa cần xấp xỉ `capacity × s` byte (chưa tính metadata, căn chỉnh hay bộ cấp phát). Bộ nhớ dành riêng nhưng chưa chứa phần tử là `(capacity-size) × s` byte. Trong các ngôn ngữ mà mảng động lưu **con trỏ/tham chiếu tới đối tượng**, như một `list` Python thông dụng, phần dự phòng chủ yếu là ô tham chiếu chứ không phải vùng chứa bản thân toàn bộ đối tượng.

## 8. Bộ nhớ đỉnh khi phải cấp phát lại

Một chi phí khác dễ bị bỏ qua là **peak memory** trong lúc mở rộng. Giả sử bộ cấp phát không thể mở rộng vùng nhớ cũ tại chỗ và phải:

1. Giữ nguyên bộ đệm cũ có `C` ô để đọc dữ liệu.
2. Cấp phát bộ đệm mới có khoảng `gC` ô.
3. Chuyển `C` phần tử sang vùng mới, rồi giải phóng vùng cũ.

Trong thời gian hai bộ đệm cùng tồn tại, tổng số ô lưu trữ đã cấp phát có thể xấp xỉ:

\[
\boxed{C+gC=(1+g)C}.
\]

Nếu chỉ xét byte lưu trực tiếp các phần tử cố định kích thước `s`, bộ nhớ đỉnh do **hai bộ đệm** có thể gần bằng `(1+g)Cs`, cộng thêm metadata hoặc bộ nhớ tạm của phép sao chép. Đây là **mô hình cho trường hợp phải chuyển vùng chứa**; một bộ cấp phát có thể mở rộng tại chỗ và không phát sinh cùng mức bộ nhớ đỉnh ấy.

Ví dụ, với `C = 1{,}000{,}000` vị trí, mỗi vị trí 8 byte:

- Nếu `g = 1.5`, bộ đệm cũ khoảng 8 MB, bộ đệm mới khoảng 12 MB; tổng bộ đệm đang tồn tại có thể khoảng **20 MB**.
- Nếu `g = 2`, bộ đệm cũ khoảng 8 MB, bộ đệm mới khoảng 16 MB; tổng có thể khoảng **24 MB**.

Các con số MB ở đây dùng cách tính thập phân `1 MB = 10^6` byte và bỏ qua chi phí phụ. Một chương trình có giới hạn bộ nhớ chặt có thể thất bại khi cấp phát lại **ngay cả khi bộ đệm cuối cùng vẫn vừa ngân sách**, vì tạm thời phải giữ cả vùng cũ và vùng mới.

### Địa chỉ phần tử cũng có thể thay đổi

Nếu mảng được chuyển sang vùng nhớ mới, các **con trỏ, tham chiếu hoặc iterator trỏ trực tiếp vào vùng cũ** có thể mất hiệu lực. Đây là hậu quả về **tính đúng đắn**, không chỉ hiệu năng. Với `std::vector` trong C++, reallocation làm mất hiệu lực iterator, pointer và reference tới các phần tử. Sau một lần tăng sức chứa có khả năng reallocation, không tiếp tục dùng địa chỉ cũ.

Trong Rust, hệ thống ownership/borrowing giúp ngăn nhiều kiểu dùng tham chiếu vượt qua thời điểm mảng có thể dời vùng nhớ. Với Python, mã làm việc với `list` theo chỉ số và tham chiếu đối tượng có ngữ nghĩa khác việc giữ một con trỏ thô tới ô trong bộ đệm của danh sách.

## 9. Mô phỏng để đo tác động của hệ số

Ví dụ Python sau mô phỏng **chính sách sức chứa**, không cấp phát và sao chép một mảng thực. Nó đếm số phần tử cũ cần chuyển mỗi lần mở rộng.

```python
from math import ceil


def simulate_appends(count, growth_factor):
    if count < 0 or growth_factor <= 1:
        raise ValueError("count phải >= 0 và growth_factor phải > 1")

    size = 0
    capacity = 1
    moved_elements = 0
    events = []

    for _ in range(count):
        if size == capacity:
            old_capacity = capacity
            capacity = max(size + 1, ceil(capacity * growth_factor))
            moved_elements += size
            events.append((size, old_capacity, capacity))

        size += 1

    return {
        "size": size,
        "capacity": capacity,
        "slack": capacity - size,
        "expansions": len(events),
        "moved_elements": moved_elements,
        "events": events,
    }


for g in (1.25, 1.5, 2.0):
    result = simulate_appends(10, g)
    print(g, result["capacity"], result["slack"],
          result["expansions"], result["moved_elements"])

# 1.25 12 2 7 31
# 1.5  12 2 5 19
# 2.0  16 6 4 15
```

Trong mô phỏng, mỗi sự kiện `(size, old_capacity, new_capacity)` chỉ xảy ra khi `size == old_capacity`. Vì vậy số phần tử phải chuyển ở sự kiện đó là đúng `size`. Quy tắc này đơn giản để kiểm tra bằng tay và nhất quán với bảng ở mục 4.

Đoạn minh họa sử dụng phép nhân số thực rồi `ceil`. Khi cài đặt cấp phát cho dữ liệu rất lớn hoặc có dữ liệu không đáng tin cậy, nên thực hiện **kiểm tra tràn số và giới hạn kích thước** trước khi tính sức chứa/byte cần cấp phát; số thực có thể làm mất chính xác ở kích thước quá lớn.

### Nên đo những đại lượng nào?

| Đại lượng | Cách xác định trong mô phỏng | Ý nghĩa |
|---|---|---|
| `expansions` | Số sự kiện mảng đầy và tăng sức chứa | Gợi ý số lần cấp phát lại |
| `moved_elements` | Tổng `size` trước các lần tăng | Khối lượng chuyển phần tử |
| `slack` | `capacity - size` tại thời điểm quan sát | Bộ nhớ dự phòng |
| `capacity / size` | Tỷ lệ khi `size > 0` | Mức dự phòng so với dữ liệu hữu ích |
| `peak allocated slots` | Cần mô hình đồng tồn tại vùng cũ/mới | Nguy cơ vượt giới hạn bộ nhớ tạm thời |

Mô phỏng trên **chưa đo** thời gian cấp phát, độ trễ cache, chi phí move/copy của một đối tượng hay mức phân mảnh. Những phần đó cần phép đo thực tế trên ngôn ngữ, thư viện và dữ liệu ứng dụng.

## 10. Chọn hệ số nhỏ hay lớn?

| Tiêu chí | `g` gần `1` | `g` lớn hơn |
|---|---|---|
| Số ô được dự phòng ngay sau mở rộng | Thường ít hơn | Thường nhiều hơn |
| Tần suất mở rộng khi tăng lâu dài | Cao hơn | Thấp hơn |
| Tổng công việc chuyển phần tử trong chuỗi thêm | Có xu hướng lớn hơn | Có xu hướng nhỏ hơn |
| Dung lượng bộ đệm đỉnh mỗi lần mở rộng | Mức đích thường nhỏ hơn | Mức đích thường lớn hơn |
| Chi phí một lần mở rộng | Phụ thuộc `size` và chi phí di chuyển | Vẫn phụ thuộc `size`; `g` không tự khiến lần sao chép `n` phần tử rẻ đi |

Hãy phân biệt **số lần mở rộng** và **chi phí mỗi lần mở rộng**: một hệ số lớn thường làm khoảng cách giữa các lần mở rộng dài hơn, nhưng khi một lần mở rộng xảy ra, vẫn có thể phải di chuyển toàn bộ số phần tử hiện có. Ngược lại, hệ số nhỏ hơn không bảo đảm tiết kiệm bộ nhớ trong mọi khoảnh khắc cụ thể.

### Khi ưu tiên hệ số lớn hơn

Một chương trình thường xuyên `append` hàng triệu phần tử, các phần tử có chi phí di chuyển lớn, và có đủ bộ nhớ dự phòng có thể đánh giá một hệ số lớn hơn để giảm số lần cấp phát lại. Tuy nhiên, cần kiểm tra **độ trễ của riêng lần mở rộng** và tác động đến bộ nhớ đỉnh; amortized `O(1)` không bảo đảm thao tác đơn lẻ luôn kết thúc nhanh.

### Khi ưu tiên hệ số nhỏ hơn

Nếu số phần tử thường dừng gần ngay sau thời điểm mở rộng, ngân sách bộ nhớ chặt, hoặc rất nhiều mảng nhỏ tồn tại đồng thời, giảm tỷ lệ ô trống có thể đáng giá. Đổi lại, chương trình có thể trả thêm chi phí cấp phát và chuyển phần tử, nhất là khi những mảng đó tiếp tục lớn lên.

**Không có hệ số tốt nhất chung cho mọi hệ thống.** Một thư viện phổ thông phải cân bằng nhiều loại chương trình, nên chính sách mặc định thường là kết quả của tối ưu tổng thể. Không nên xem các giá trị như `1.5` hay `2` là cam kết cố định của mọi thư viện.

## 11. Biết trước số phần tử: reserve để tránh tăng nhiều lần

Nếu đã biết mảng sẽ cần chứa khoảng `N` phần tử, **dành trước sức chứa** là cách trực tiếp để giảm số lần mở rộng:

```cpp
#include <vector>
#include <cstddef>

void collect(std::size_t count) {
    std::vector<int> values;
    values.reserve(count);  // Cấp đủ chỗ cho ít nhất count phần tử.

    for (std::size_t i = 0; i < count; ++i) {
        values.push_back(static_cast<int>(i));
    }
}
```

Trong ví dụ C++, `reserve(count)` bảo đảm `capacity() >= count` nếu thành công. Sau đó, các lệnh `push_back` tới tối đa `count` phần tử **không cần reallocation vì thiếu sức chứa**. `reserve` **không thay đổi `size()`** và không tự tạo ra `count` phần tử đã khởi tạo.

Đây là điểm khác biệt quan trọng:

- **`reserve(N)`:** yêu cầu đủ bộ nhớ dự phòng cho ít nhất `N` phần tử, nhưng giữ nguyên số phần tử đang có.
- **`resize(N)`:** thay đổi số phần tử logic thành `N`; có thể tạo thêm hoặc hủy bớt phần tử và cũng có thể kích hoạt cấp phát lại.

Nếu gọi `reserve` trên một vector **đã có phần tử** và cần tăng sức chứa, bản thân `reserve` có thể phải chuyển các phần tử hiện có, tốn `O(n)`. Vì vậy, tốt nhất là dành trước ở thời điểm biết nhu cầu và trước nhiều lần thêm.

Một số hệ sinh thái có cơ chế tương tự như `Vec::with_capacity`/`reserve` của Rust hoặc `ArrayList.ensureCapacity` của Java. Chính sách cấp phát chính xác phụ thuộc thư viện. Python `list` phổ thông không cung cấp một phương thức `reserve` công khai tương đương; không nên dựa vào hệ số tăng nội bộ của một phiên bản trình thông dịch.

### Reserve cũng có thể lãng phí

Nếu ước lượng `N` quá cao và dữ liệu thực tế chỉ có `n \ll N`, bộ đệm dành trước vẫn có thể chiếm đáng kể bộ nhớ trong khi ít phần tử được dùng. Đặt `reserve` theo **ước lượng thực tế đáng tin cậy**, kết hợp theo dõi mức sử dụng, thay vì mặc định đặt sức chứa cực đại “cho chắc”.

## 12. Khi xóa phần tử: thu hẹp dung lượng và dao động tăng–giảm

Sau nhiều lần xóa, `size` có thể nhỏ hơn `capacity` rất nhiều. Có nên thu nhỏ ngay? Nếu mỗi lần xóa đều trả về số ô vừa dư, rồi thao tác kế tiếp lại thêm, mảng có thể liên tục cấp phát/di chuyển. Hiện tượng tăng–giảm sát ngưỡng được gọi là **thrashing**.

Một chiến lược thường được giảng dạy khi dùng hệ số tăng `2` là:

1. **Tăng gấp đôi** khi đầy: `size == capacity` và cần thêm.
2. **Giảm một nửa** khi `size ≤ capacity/4` (và vẫn giữ mức sức chứa tối thiểu nếu thiết kế yêu cầu).

Ngưỡng thu nhỏ `1/4` nằm cách xa ngưỡng tăng ở trạng thái đầy. Sau khi thu nhỏ từ `C` xuống `C/2`, mảng mới chỉ có tối đa `C/4` phần tử: cần thêm một số lượng đáng kể trước khi đầy trở lại. Nhờ **khoảng đệm giữa hai ngưỡng**, không dễ xảy ra cảnh vừa thêm một phần tử lại tăng ngay, rồi xóa một phần tử lại thu nhỏ ngay.

Ví dụ:

```text
capacity = 16, size = 4
    ↓ chính sách shrink khi size <= capacity/4
capacity = 8,  size = 4
    ↓ thêm một phần tử
capacity = 8,  size = 5   (chưa phải tăng)
```

Với chính sách tăng/giảm có ngưỡng hợp lý, có thể phân tích khấu hao cho cả chuỗi `append` và `pop`. Tuy nhiên, **ngưỡng cụ thể là chính sách thiết kế**, không phải quy tắc bắt buộc cho mọi mảng động.

Trong C++, `std::vector::clear()` hủy các phần tử nhưng **không làm giảm `capacity()`**. `shrink_to_fit()` chỉ là yêu cầu thu bớt phần lưu trữ, không bảo đảm phải giảm sức chứa. Trong hệ thống thực tế, trả bớt bộ nhớ và giữ bộ nhớ cho lần dùng sau đều có chi phí; chọn cách nào còn tùy tần suất dữ liệu tăng trở lại.

## 13. Hiệu năng thực tế còn phụ thuộc loại phần tử và bộ cấp phát

Các phép chứng minh `O(1)` khấu hao thường dựa trên giả định **chi phí chuyển một phần tử là hằng số**. Đây là giả định có ích nhưng cần đối chiếu kiểu phần tử:

- Mảng số nguyên cố định kích thước: sao chép/move một giá trị có thể rất rẻ.
- Mảng đối tượng chứa chuỗi hoặc bộ đệm: **copy sâu** có thể tỷ lệ với kích thước dữ liệu bên trong từng đối tượng.
- Mảng con trỏ/smart pointer: di chuyển **handle** thường khác nhiều so với sao chép toàn bộ đối tượng đích.
- Kiểu không hỗ trợ di chuyển hoặc có quy tắc exception đặc biệt: thư viện có thể chọn cách sao chép thích hợp để giữ bảo đảm an toàn ngoại lệ.

**Bộ cấp phát (allocator)** cũng ảnh hưởng: đôi khi nó có thể mở rộng vùng nhớ tại chỗ, khiến không cần chuyển phần tử; khi không thể, phải cấp phát một khối khác. Tính cục bộ cache, phân mảnh, kích thước các lớp cấp phát, quản lý bộ nhớ ảo và đa luồng đều tác động đến kết quả đo thực tế.

Đặc biệt, **một lần thêm gây reallocation có thể làm mất hiệu lực địa chỉ phần tử**, nên lựa chọn cấu trúc không chỉ là đánh đổi thời gian và byte. Nếu thuật toán cần tham chiếu ổn định tới từng đối tượng khi thêm mới, hãy cân nhắc lưu đối tượng ở vùng riêng và giữ handle trong mảng, hoặc dùng một cấu trúc có quy tắc ổn định tham chiếu phù hợp. Danh sách liên kết có thể tránh di chuyển các nút khi thêm, nhưng lại có chi phí cấp phát riêng từng nút và khả năng truy cập theo chỉ số thường `O(n)`.

## 14. So sánh với các cấu trúc dữ liệu khác

Mảng động chỉ là một lựa chọn trong học phần cấu trúc dữ liệu. Hãy đặt nó cạnh các cấu trúc có nhu cầu thao tác khác nhau:

| Nhu cầu | Mảng động | Lựa chọn đáng cân nhắc |
|---|---|---|
| Đọc phần tử thứ `i` thường xuyên | `O(1)` nhờ truy cập theo chỉ số | Mảng cố định cũng `O(1)` nếu biết trước kích thước |
| Thêm nhiều phần tử ở cuối | `O(1)` khấu hao với tăng theo tỷ lệ | Queue/deque tùy ngữ nghĩa đầu/cuối |
| Chèn/xóa ở đầu hoặc giữa | Thường `O(n)` do dời các phần tử | Danh sách liên kết nếu đã biết vị trí nút; cần tính chi phí tìm |
| Lưu các phần tử liên tiếp để tận dụng cache | Thường thuận lợi | Mảng cố định hoặc các cấu trúc lưu liên tiếp khác |
| Đòi hỏi địa chỉ nút không đổi khi thêm | Reallocation có thể làm mất hiệu lực tham chiếu | Cấu trúc nút hoặc handle tới đối tượng cấp phát riêng |
| Cần lấy phần tử ưu tiên nhất | Mảng động là bộ lưu trữ nền, không tự cung cấp thứ tự ưu tiên | Heap nhị phân thường được cài trên một mảng động |
| Truy vấn theo khóa | Quét tuyến tính nếu chưa tổ chức thêm | Bảng băm/cây tìm kiếm, tùy thứ tự và bảo đảm cần thiết |

Mảng động thường **làm lớp lưu trữ nền** của stack, heap nhị phân hoặc một số hàng đợi cài bằng mảng vòng. Hệ số tăng trưởng của bộ đệm bên dưới có thể ảnh hưởng độ trễ và bộ nhớ của cấu trúc trừu tượng phía trên, dù các thao tác logic của chúng vẫn giữ nguyên.

## 15. Quy trình chọn chiến lược cho ứng dụng

Giả sử bạn thiết kế một bộ đệm chứa sự kiện của hệ thống. Số sự kiện thay đổi theo tải, có lúc tăng đột biến rồi giảm. Có thể lần lượt đặt các câu hỏi:

**Bước 1 — Xác định đặc điểm tải.** Số phần tử thường gặp và cực đại là bao nhiêu? Tải tăng đều hay đột biến? Thời gian giữ bộ đệm ở kích thước cao kéo dài bao lâu?

**Bước 2 — Định giá ba loại chi phí.** Một phần tử chiếm bao nhiêu byte? Move/copy có rẻ không? Có yêu cầu độ trễ tối đa cho từng lần thêm hay chỉ cần thông lượng tốt?

**Bước 3 — Xác định ràng buộc vòng đời.** Có thành phần khác đang giữ con trỏ vào phần tử không? Việc reallocation có thể làm tham chiếu mất hiệu lực không? Có thể dùng chỉ số hoặc handle thay cho con trỏ thô không?

**Bước 4 — Chọn chính sách sơ bộ.** Dùng hệ số `g > 1` hợp lý nếu kích thước chưa biết; dành trước bằng `reserve` nếu có ước lượng đáng tin; chọn ngưỡng thu nhỏ thấp hơn rõ rệt ngưỡng tăng.

**Bước 5 — Mô phỏng và đo.** Với các chuỗi thao tác đại diện, đo số lần mở rộng, tổng byte chuyển, dung lượng dự phòng theo thời gian và bộ nhớ đỉnh. Trên chương trình thật, đo cả phân phối độ trễ `append`, không chỉ thời gian trung bình.

**Bước 6 — Kiểm tra trường hợp biên.** Thử `size = 0`, sức chứa đầy, kích thước cực lớn, cấp phát thất bại, thêm/xóa xen kẽ, kiểu phần tử có destructor hoặc move tốn kém, và khả năng tràn số khi tính `new_capacity × element_size`.

### Ví dụ lựa chọn theo bối cảnh

**Tình huống A: tải lớn, không biết trước n, có dư bộ nhớ.** Tăng theo tỷ lệ là hợp lý vì giữ tổng chi phí chuyển phần tử tuyến tính. Có thể thử các hệ số khác nhau trên dữ liệu thật để đánh giá số lần cấp phát và bộ nhớ đỉnh.

**Tình huống B: tải theo lô, biết chính xác 100.000 phần tử.** `reserve(100000)` trước khi thêm giúp tránh việc nở dung lượng qua nhiều mốc; cần cân nhắc liệu dữ liệu có thực sự đạt kích thước đó không.

**Tình huống C: hàng nghìn mảng nhỏ cùng tồn tại.** Ô dự phòng trên từng mảng có thể cộng thành lượng bộ nhớ đáng kể. Khi đó overhead đối tượng, metadata và các lớp cấp phát cũng đáng đo, không chỉ `capacity - size`.

**Tình huống D: hạn chót cứng cho từng thao tác.** Mảng động có `append` khấu hao `O(1)` vẫn có lần phải chuyển `\Theta(n)` phần tử. Nếu không thể chấp nhận đỉnh độ trễ, có thể cấp sẵn vùng đủ lớn hoặc dùng cấu trúc/bộ nhớ có chiến lược cấp phát khác và bảo đảm phù hợp.

## 16. Những ngộ nhận phổ biến

1. **“Append là `O(1)` nên mọi lần thêm đều nhanh như nhau.”** Không. `O(1)` của `append` trên mảng động thông dụng là **khấu hao**, còn một lần gây reallocation có thể mất `\Theta(n)`.
2. **“Tăng dung lượng thêm 10 ô mỗi lần vẫn khấu hao `O(1)`.”** Không, với lượng tăng cố định và `n` lớn, tổng sao chép có thể là `\Theta(n^2)`.
3. **“Hệ số `g = 2` luôn tốn gấp đôi bộ nhớ cần thiết.”** Không. Sức chứa chỉ nhảy theo từng đợt; khi gần đầy, phần bộ nhớ dư gần 0. Ngay sau khi tăng, tỷ lệ ô dư mới gần 50% **so với capacity** ở giới hạn lớn.
4. **“Hệ số nhỏ hơn chắc chắn tiết kiệm bộ nhớ ở mọi `n`.”** Không. Hai dãy mốc mở rộng khác nhau nên tại một kích thước cụ thể có thể xảy ra điều ngược lại.
5. **“Chi phí khấu hao là chi phí kỳ vọng.”** Không. Phân tích khấu hao này không cần xác suất.
6. **“`reserve(N)` khiến mảng có sẵn N phần tử.”** Không. `reserve` tăng mức sức chứa tối thiểu; `size` không đổi.
7. **“Xóa hết phần tử thì bộ nhớ lập tức trả về hệ điều hành.”** Không nhất thiết. Cấu trúc, bộ cấp phát hoặc runtime có thể giữ sức chứa để tái sử dụng.
8. **“Chuyển vùng nhớ chỉ ảnh hưởng tốc độ.”** Không. Nó có thể vô hiệu hóa tham chiếu/iterator, gây đỉnh bộ nhớ và ảnh hưởng an toàn ngoại lệ.

## 17. Bài tập vận dụng

**Bài 1 — Đếm số lần chuyển.** Mảng rỗng ban đầu có `capacity = 1`, dùng `g = 2`. Thêm 9 phần tử. Hãy tính mốc sức chứa, số lần mở rộng, tổng số phần tử cũ cần chuyển và số ô trống cuối cùng.

**Gợi ý:** Mốc `1 → 2 → 4 → 8 → 16`, 4 lần mở rộng, tổng chuyển `1 + 2 + 4 + 8 = 15` phần tử; cuối cùng `size = 9`, `capacity = 16`, dư 7 ô.

**Bài 2 — Tỷ lệ ô trống.** Mảng từ `capacity = 1000` tăng lên `1500` khi thêm phần tử thứ 1001. Có bao nhiêu ô trống? Tỷ lệ trống so với `capacity` và so với `size` là bao nhiêu?

**Gợi ý:** Dư `1500 - 1001 = 499` ô; tỷ lệ `499/1500 \approx 33.27\%` so với sức chứa và `499/1001 \approx 49.85\%` so với số phần tử.

**Bài 3 — Giải thích khấu hao.** Vì sao một lần thêm có thể tốn `\Theta(n)`, nhưng một chuỗi `n` lần thêm với `g = 2` vẫn chỉ tốn `O(n)` công việc sao chép và ghi?

**Gợi ý:** Các lần mở rộng chuyển lần lượt khoảng `1, 2, 4, 8, …` phần tử; tổng cấp số nhân nhỏ hơn một hằng số nhân `n`. Cộng thêm `n` lần ghi phần tử mới vẫn là `O(n)`.

**Bài 4 — Bộ nhớ đỉnh.** Mảng đang đầy với `C = 5000` vị trí, mỗi vị trí 16 byte. Nó tăng theo `g = 2` và phải cấp phát vùng mới trước khi bỏ vùng cũ. Ước lượng tổng byte do hai bộ đệm đồng thời chiếm tại thời điểm chuyển?

**Gợi ý:** `(5000 + 10000) × 16 = 240000` byte, chưa tính metadata và bản sao tạm khác.

**Bài 5 — Chính sách shrink.** Vì sao thu nhỏ ngay khi `size < capacity` có thể gây thrashing, còn giảm một nửa khi `size ≤ capacity/4` thì ít bị dao động hơn?

**Gợi ý:** Thu nhỏ ngay gần ngưỡng đầy có thể khiến một lần thêm kế tiếp phải tăng ngay. Ngưỡng 1/4 tạo khoảng đệm đáng kể giữa trạng thái sau khi thu nhỏ và trạng thái đầy.

**Bài 6 — Chọn giữa hai chiến lược.** Hệ thống xử lý 50.000 đối tượng có chi phí move cao nhưng hạn mức RAM vừa phải. Dùng `g = 1.25` hay `g = 2`? Trình bày các thông tin cần đo trước khi kết luận.

**Gợi ý:** So sánh số lần mở rộng và tổng byte chuyển, ô dự phòng theo thời gian, bộ nhớ đỉnh, đỉnh độ trễ, chi phí move/copy, tỷ lệ tăng trưởng thực tế và khả năng `reserve`. Không đủ thông tin để chọn chỉ từ `g`.

## 18. Tổng kết

Mảng động đạt được sự linh hoạt bằng cách duy trì **`capacity ≥ size`**. Mỗi lần mở rộng phải cân bằng hai mục tiêu:

- **Tăng nhiều:** thường ít lần cấp phát/di chuyển hơn trong một chuỗi `append`, nhưng có thể tạo nhiều bộ nhớ dự phòng và tăng bộ nhớ đỉnh.
- **Tăng ít:** thường giảm ô dự phòng ngay sau mở rộng, nhưng có thể tạo thêm nhiều lần cấp phát và chuyển dữ liệu.

Với **hệ số cố định `g > 1`**, tổng công việc chuyển phần tử trong `n` lần thêm là `O(n)` trong mô hình chi phí phù hợp, nên `append` có chi phí **khấu hao `O(1)`**. Cận trên về số lần chuyển chứa hệ số phụ thuộc `g/(g-1)`; còn tỷ lệ ô dư ngay sau mở rộng xấp xỉ `1 - 1/g` so với sức chứa. Đó là lõi toán học của sự đánh đổi.

Trong thiết kế thực tế, hãy xem xét đồng thời **thời gian thao tác, số lần cấp phát, chi phí sao chép/di chuyển, bộ nhớ dư, bộ nhớ đỉnh và tính hợp lệ của tham chiếu**. Từ đó mới chọn growth factor, dự phòng bằng `reserve` hoặc chiến lược thu hẹp phù hợp thay vì chỉ dựa vào một nhãn Big-O.
