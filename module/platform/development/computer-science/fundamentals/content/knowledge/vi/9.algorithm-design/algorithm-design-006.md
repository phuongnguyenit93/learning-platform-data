# Ghi nhớ kết quả và lập bảng tính theo thứ tự phụ thuộc

Giả sử cần tính số cách đi từ góc trên bên trái đến góc dưới bên phải của một lưới, mỗi bước chỉ được đi **sang phải** hoặc **xuống dưới**. Ta có thể thử tất cả đường đi rồi đếm, nhưng nhiều nhánh khác nhau sẽ đi tới cùng một ô và lại tính số cách đi tiếp từ ô ấy. Thay vì tính đi tính lại, ta có thể **lưu kết quả của từng bài toán con** và sử dụng kết quả đó ở những nơi cần thiết.

Đây là tư tưởng trung tâm của **quy hoạch động** (*dynamic programming*, DP). Hai cách triển khai quan trọng là **ghi nhớ kết quả** (*memoization*, thường gọi *top-down*) và **lập bảng** (*tabulation*, thường gọi *bottom-up*). Chúng cùng khai thác quan hệ phụ thuộc giữa các bài toán con nhưng khác nhau ở **thời điểm tính**, **thứ tự duyệt** và **các trạng thái được lưu**.

Trong nền tảng khoa học máy tính, chủ đề này kết nối trực tiếp với đệ quy, quy nạp toán học, đồ thị có hướng không chu trình, cấu trúc dữ liệu, độ phức tạp, quản lý bộ nhớ và những bài toán thực tế như lập lịch, định tuyến, tối ưu chi phí hoặc phân tích chuỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra những bài toán con lặp lại và giải thích vì sao lưu kết quả có thể giảm số lần tính toán.
2. Thiết kế **trạng thái**, **quan hệ truy hồi**, **điều kiện cơ sở** và **thứ tự phụ thuộc** cho một bài toán DP.
3. Chuyển cùng một quan hệ truy hồi thành hai bản hiện thực: ghi nhớ kết quả từ trên xuống và lập bảng từ dưới lên.
4. Lập bảng lần vết, vẽ đồ thị phụ thuộc và chứng minh một thứ tự tính là hợp lệ.
5. Phân tích số trạng thái, số chuyển tiếp và bộ nhớ; áp dụng tối ưu bộ nhớ khi không phá vỡ quan hệ phụ thuộc.
6. Phân biệt quy hoạch động với đệ quy thuần, chiến lược tham lam, cache hệ thống và cách duyệt toàn bộ tổ hợp.

## 1. Ý tưởng nền tảng: một kết quả con được dùng nhiều lần

Xét dãy Fibonacci được định nghĩa:

$$
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge 2).
$$

Để tính `F(5)` theo công thức, ta cần `F(4)` và `F(3)`. Nhưng `F(4)` lại cần `F(3)` và `F(2)`. Nếu mỗi lần gọi là một phép tính mới, `F(3)` được tính nhiều lần:

```mermaid
flowchart TD
    F5["F(5)"] --> F4["F(4)"]
    F5 --> F3a["F(3)"]
    F4 --> F3b["F(3) tính lại"]
    F4 --> F2["F(2)"]
    F3a --> F2a["F(2)"]
    F3b --> F2b["F(2) tính lại"]
```

Sơ đồ chỉ minh họa một phần của cây lời gọi; những nhánh cơ sở khác được lược bỏ cho dễ nhìn. Điểm đáng chú ý là **cùng một trạng thái `F(k)` xuất hiện ở nhiều nhánh**.

Thay vì coi từng **lần gọi hàm** là một bài toán mới, ta coi mỗi giá trị `k` là **một bài toán con duy nhất**. Khi đã tính `F(k)`, ta lưu lại để lần sau chỉ cần tra cứu.

### Hai thuộc tính thường giúp nhận ra quy hoạch động

- **Bài toán con chồng lặp (*overlapping subproblems*):** nhiều nhánh cần kết quả của cùng một trạng thái. Lưu kết quả tránh tính lại.
- **Cấu trúc con phù hợp (*optimal substructure* trong bài toán tối ưu):** đáp án tối ưu của trạng thái lớn có thể được dựng từ đáp án tối ưu của những trạng thái nhỏ hơn theo quan hệ truy hồi đúng. Với bài toán đếm hay tính giá trị, khái niệm rộng hơn là **tính được từ các kết quả con đã định nghĩa**.

Hai thuộc tính là dấu hiệu hữu ích, không phải giấy phép áp dụng DP một cách máy móc. Trước hết cần kiểm tra **trạng thái có giữ đủ thông tin** và **quan hệ truy hồi có thực sự đúng**. Nếu hai tình huống bị gộp vào cùng một khóa nhưng có đáp án khác nhau, ghi nhớ kết quả sẽ khiến lỗi lan ra mọi lần sử dụng.

### Đệ quy, ghi nhớ và lập bảng

| Cách làm | Cơ chế | Điều có thể xảy ra |
| --- | --- | --- |
| Đệ quy thuần | Gọi hàm con mỗi khi cần | Cùng trạng thái bị tính lại nhiều lần |
| Đệ quy + ghi nhớ | Trước khi tính, kiểm tra trạng thái đã có kết quả chưa | Mỗi trạng thái cần thiết thường chỉ được giải một lần |
| Lập bảng | Chọn một thứ tự sao cho kết quả con có trước, rồi điền bảng | Không cần tạo cây lời gọi đệ quy; có thể tính cả trạng thái không dùng tới |

**Điểm chung:** cả hai cách DP phải tuân thủ **cùng một mô hình phụ thuộc đúng**. Ghi nhớ kết quả không tự sửa được công thức truy hồi sai.

## 2. Công thức thiết kế quy hoạch động

Một quy trình thiết kế DP có thể theo sáu câu hỏi.

### Bước 1 — Trạng thái đại diện cho điều gì?

**Trạng thái** (*state*) là lượng thông tin vừa đủ để xác định đáp án của một bài toán con.

Ví dụ `dp[i]` có thể là:

- Số cách đạt tổng `i`.
- Chi phí nhỏ nhất để đạt tổng `i`.
- Giá trị Fibonacci ở chỉ số `i`.

Ba cách hiểu **không thể hoán đổi**, dù cùng dùng tên `dp[i]`. Phải viết định nghĩa bằng lời trước khi viết công thức.

Với bài toán có nhiều yếu tố, trạng thái có thể có nhiều chiều: `dp[r][c]` là số đường đi tới ô hàng `r`, cột `c`; `dp[i][w]` là giá trị tối ưu khi xét một số món và giới hạn dung lượng `w`.

### Bước 2 — Kết quả của trạng thái phụ thuộc vào đâu?

Viết quan hệ truy hồi:

$$
dp[s] = \operatorname{Combine}\bigl(dp[p_1],dp[p_2],\ldots,\text{dữ liệu tại }s\bigr).
$$

Các trạng thái `p_1,p_2,\ldots` được gọi là **phụ thuộc** (*dependencies*) của `s`. Từng phụ thuộc phải đại diện cho một bài toán con nhỏ hơn hoặc đã được xác định trước theo một thứ tự hợp lệ.

### Bước 3 — Điều kiện cơ sở là gì?

Điều kiện cơ sở (*base cases*) là những trạng thái có kết quả biết sẵn, không cần giải tiếp bằng công thức chung. Chúng đóng vai trò **điểm bắt đầu cho việc tính bảng** hoặc **điểm dừng cho đệ quy**.

Ví dụ `F(0)=0`, `F(1)=1`. Bỏ một trong hai điều kiện dễ gây tính sai hoặc đệ quy không dừng.

### Bước 4 — Tính theo thứ tự nào?

Muốn tính `dp[s]`, các giá trị được tham chiếu trong công thức phải **đã có**. Trong cách ghi nhớ bằng đệ quy, lời gọi hàm tự lần đến các phụ thuộc trước khi trở lại trạng thái cha. Trong cách lập bảng, **người viết phải chọn thứ tự duyệt** phù hợp.

Đây chính là ý nghĩa của **«lập bảng tính theo thứ tự phụ thuộc»**. Không phải cứ tạo một mảng và chạy vòng lặp từ 0 đến `n` là đúng: thứ tự phải xuất phát từ **quan hệ truy hồi**.

### Bước 5 — Lưu và biểu diễn trạng thái ra sao?

Tùy bài toán có thể dùng:

- **Mảng/list** khi trạng thái là số nguyên liên tiếp trong một miền nhỏ.
- **Bảng hai chiều** khi trạng thái gồm hai chỉ số.
- **Từ điển/map** khi chỉ một phần trạng thái có thể xuất hiện hoặc trạng thái là tuple.
- **Một vài biến** khi mỗi trạng thái chỉ cần một số lượng nhỏ kết quả ngay trước nó.

### Bước 6 — Đọc đáp án và chứng minh như thế nào?

Đáp án có thể là `dp[n]`, `dp[R-1][C-1]`, `max(dp)` hoặc một giá trị kết hợp khác. Cần chỉ ra:

1. Trạng thái đúng là gì.
2. Công thức bao quát mọi trường hợp hợp lệ và không đếm/khai thác sai trạng thái.
3. Điều kiện cơ sở đúng.
4. Thứ tự tính không đọc giá trị chưa có.
5. Kết quả cuối đúng với đề bài.

## 3. Ghi nhớ kết quả (memoization): giải khi cần

**Memoization** thường bắt đầu từ trạng thái mục tiêu rồi giải các trạng thái phụ thuộc bằng đệ quy. Kết quả được lưu theo **khóa xác định trạng thái**.

### 3.1. Từ Fibonacci đệ quy thuần đến có nhớ

Bản đệ quy thuần:

```python
def fib_thuan(n: int) -> int:
    if n <= 1:
        return n
    return fib_thuan(n - 1) + fib_thuan(n - 2)
```

Hàm minh họa trên **giả định** `n` là số nguyên không âm; dùng trực tiếp với đầu vào âm là không đúng hợp đồng. Các nhánh `fib_thuan(n-1)` và `fib_thuan(n-2)` tiếp tục tái tính nhiều trạng thái, nên số lời gọi tăng theo hàm mũ; thường nêu cận trên `O(2^n)` khi dùng mô hình chi phí hằng cho phép cộng.

Bản có ghi nhớ:

```python
from functools import lru_cache


def fib_ghi_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    @lru_cache(maxsize=None)
    def f(k: int) -> int:
        if k <= 1:
            return k
        return f(k - 1) + f(k - 2)

    return f(n)


print(fib_ghi_nho(6))   # 8
print(fib_ghi_nho(10))  # 55
```

`lru_cache(maxsize=None)` lưu kết quả theo đối số `k` của hàm con. Khi `f(3)` đã tính xong, lời gọi `f(3)` tiếp theo lấy kết quả từ cache thay vì mở lại cây đệ quy của nó.

Với mỗi `k` từ 0 tới `n` được tính tối đa một lần, thời gian là **`O(n)`** và cache dùng **`O(n)`** phần tử dưới mô hình phép cộng số nguyên là hằng số. Đệ quy còn tiêu thụ **`O(n)`** độ sâu ngăn xếp trong cách gọi tuần tự này, nên `n` lớn có thể gặp giới hạn đệ quy của Python. Nếu tính đúng chi phí trên số nguyên lớn, các phép cộng không còn tốn một đơn vị cố định; số bit của `F(n)` cũng tăng theo `n`.

### 3.2. Ghi nhớ thủ công bằng từ điển

Không nhất thiết phải dùng decorator. Cơ chế có thể viết tường minh:

```python
def fib_voi_dict(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    cache: dict[int, int] = {0: 0, 1: 1}

    def tinh(k: int) -> int:
        if k in cache:
            return cache[k]

        ket_qua = tinh(k - 1) + tinh(k - 2)
        cache[k] = ket_qua
        return ket_qua

    return tinh(n)
```

Ở đây, `cache` **gắn với một lần gọi** `fib_voi_dict`, nên không lẫn kết quả giữa các bộ dữ liệu thay đổi ngữ cảnh. Trong những bài toán có nhiều tham số, **khóa cache phải chứa mọi yếu tố quyết định kết quả**. Ví dụ, `f(i, so_du)` phải lưu theo cặp `(i, so_du)` nếu cả hai ảnh hưởng đáp án; chỉ lưu `i` có thể tái sử dụng sai.

### 3.3. Quy trình một lời gọi có memoization

```mermaid
flowchart TD
    S["Yêu cầu tính state s"] --> C{"s đã có trong memo?"}
    C -- "Có" --> R["Trả giá trị đã lưu"]
    C -- "Chưa" --> B{"s là trạng thái cơ sở?"}
    B -- "Có" --> V["Tính giá trị cơ sở"]
    B -- "Không" --> D["Tính các phụ thuộc bằng cùng hàm có nhớ"]
    D --> V2["Kết hợp các kết quả con"]
    V --> M["Lưu memo[s]"]
    V2 --> M
    M --> O["Trả memo[s]"]
```

Hình trên giả định phụ thuộc không tạo vòng lặp đệ quy vô hạn và mỗi trạng thái có giá trị tính được từ các trạng thái đơn giản hơn. Khi có vòng phụ thuộc, cần phát hiện và xử lý bằng mô hình khác hoặc thuật toán giải hệ điều kiện tương ứng; **thêm cache đơn thuần không giải quyết được chu trình**.

## 4. Lập bảng (tabulation): tính từ phụ thuộc đến mục tiêu

**Tabulation** chủ động sắp xếp các trạng thái theo một thứ tự hợp lệ, khởi tạo điều kiện cơ sở rồi điền bảng. Với Fibonacci, vì `F(i)` chỉ phụ thuộc `F(i-1)` và `F(i-2)`, thứ tự `0,1,2,\ldots,n` là hợp lệ.

### 4.1. Cài đặt bottom-up

```python
def fib_lap_bang(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n <= 1:
        return n

    dp = [0] * (n + 1)
    dp[0] = 0
    dp[1] = 1

    for i in range(2, n + 1):
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]


print(fib_lap_bang(6))  # 8
```

Ở mỗi bước `i`, hai ô cần đọc đều có chỉ số **nhỏ hơn `i`** và đã được điền. Đó là lý do vòng lặp tiến từ nhỏ đến lớn là đúng.

### 4.2. Bảng lần vết với `n = 6`

| `i` | `dp[i-2]` | `dp[i-1]` | `dp[i]` | Giải thích |
| ---: | ---: | ---: | ---: | --- |
| 0 | — | — | 0 | Cơ sở `F(0)` |
| 1 | — | — | 1 | Cơ sở `F(1)` |
| 2 | 0 | 1 | 1 | `0+1` |
| 3 | 1 | 1 | 2 | `1+1` |
| 4 | 1 | 2 | 3 | `1+2` |
| 5 | 2 | 3 | 5 | `2+3` |
| 6 | 3 | 5 | 8 | `3+5` |

Bảng không phụ thuộc thứ tự mà các lời gọi đệ quy được triển khai trong bộ nhớ thực; nó mô tả một **thứ tự tính chủ động** đã thỏa mọi cạnh phụ thuộc.

### 4.3. Chỉ giữ những giá trị còn cần: `O(1)` ô trạng thái

Với công thức Fibonacci, để tính `F(i)` ta chỉ cần hai giá trị ngay trước đó. Không cần giữ toàn bộ bảng nếu đầu ra chỉ là `F(n)`:

```python
def fib_hai_bien(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    truoc_hai, truoc_mot = 0, 1
    for _ in range(n):
        truoc_hai, truoc_mot = truoc_mot, truoc_hai + truoc_mot
    return truoc_hai


print(fib_hai_bien(0))  # 0
print(fib_hai_bien(1))  # 1
print(fib_hai_bien(6))  # 8
```

Hàm dùng **`O(1)` biến giữ trạng thái** và `O(n)` lần cập nhật. Đây là `O(1)` **số ô/biến** theo mô hình chi phí từ máy cố định; không có nghĩa bộ nhớ tính bằng bit là hằng số với giá trị Fibonacci có độ lớn tăng. Khi giá trị kết quả có rất nhiều chữ số, bộ nhớ để lưu chính các số nguyên cũng tăng.

Nếu bài toán yêu cầu **in ra tất cả giá trị `F(0),\ldots,F(n)`**, không thể chỉ giữ hai biến rồi giả định đã có nguyên cả bảng để truy cập ngẫu nhiên. Tối ưu bộ nhớ phải được kiểm tra theo **đầu ra thực sự cần cung cấp**.

## 5. Đồ thị phụ thuộc: bản chất của thứ tự điền bảng

Mỗi trạng thái DP có thể xem như **một đỉnh** trong đồ thị. Nếu việc tính trạng thái `v` cần kết quả `u`, ta vẽ cạnh **`u → v`**, nghĩa là **`u` phải hoàn thành trước `v`**.

Đối với Fibonacci:

```mermaid
flowchart LR
    F0["F(0)"] --> F2["F(2)"]
    F1["F(1)"] --> F2
    F1 --> F3["F(3)"]
    F2 --> F3
    F2 --> F4["F(4)"]
    F3 --> F4
    F3 --> F5["F(5)"]
    F4 --> F5
```

Sơ đồ thể hiện các cạnh phụ thuộc của các trạng thái trong đoạn 0–5; điều kiện cơ sở `F(0)`, `F(1)` được biết trước. Vì tất cả cạnh đi từ chỉ số nhỏ tới lớn, thứ tự tăng dần chỉ số là hợp lệ.

### 5.1. Thứ tự tô-pô, không nhất thiết là thứ tự số

Trong một **đồ thị có hướng không chu trình** (*directed acyclic graph*, DAG), có thể tìm **thứ tự tô-pô** (*topological order*): với mỗi cạnh `u → v`, đỉnh `u` xuất hiện trước đỉnh `v`.

Ví dụ có các công việc:

```mermaid
flowchart LR
    A["A: 2 giờ"] --> C["C: 4 giờ"]
    B["B: 3 giờ"] --> C
    C --> D["D: 1 giờ"]
```

`A` và `B` có thể hoàn thành độc lập; `C` chỉ bắt đầu sau cả hai; `D` phụ thuộc `C`. Cả `A,B,C,D` và `B,A,C,D` đều là thứ tự tô-pô hợp lệ.

Nếu không có giới hạn tài nguyên và mỗi công việc bắt đầu ngay khi đủ điều kiện, **thời điểm hoàn thành sớm nhất** `t(v)` thỏa:

$$
t(v)=d(v)+\max_{u\in pred(v)}t(u),
$$

với quy ước `max∅ = 0` cho công việc không có tiền nhiệm; `d(v)` là thời lượng và `pred(v)` là các công việc phải xong trước `v`.

| Công việc | Tiền nhiệm | Thời lượng | Hoàn thành sớm nhất |
| --- | --- | ---: | ---: |
| `A` | Không có | 2 giờ | 2 giờ |
| `B` | Không có | 3 giờ | 3 giờ |
| `C` | `A, B` | 4 giờ | `4 + max(2,3) = 7` giờ |
| `D` | `C` | 1 giờ | `1 + 7 = 8` giờ |

Đây là một bài toán DP trên DAG. Nếu chọn tính `C` trước khi biết `t(A)` và `t(B)`, công thức không có đủ dữ liệu. **Thứ tự tô-pô** giải quyết đúng vấn đề ấy.

Nếu có chu trình tiền nhiệm như `A → B → A`, đồ thị không có thứ tự tô-pô. Với quy tắc «công việc phải hoàn thành trước khi công việc phụ thuộc bắt đầu», chu trình như vậy không tạo ra lịch thực hiện hợp lệ. Đối với **bài toán có trạng thái chu trình khác**, có thể cần mô hình hoặc thuật toán riêng thay vì tự giả định có thể lập bảng DP theo DAG.

### 5.2. Không phải mọi bảng đều điền từ trái sang phải

Thứ tự phụ thuộc có thể là:

- Tăng theo **chỉ số**: `dp[i]` phụ thuộc `dp[i-1]`.
- Tăng theo **hàng/cột**: `dp[r][c]` phụ thuộc ô phía trên và bên trái.
- Tăng theo **độ dài đoạn**: `dp[l][r]` phụ thuộc các đoạn ngắn hơn.
- **Tô-pô trên đồ thị**: mỗi đỉnh phụ thuộc những đỉnh tiền nhiệm.
- Theo **thời gian/trạng thái còn lại**: cần xác định hướng của quan hệ truy hồi trước khi chọn thứ tự duyệt.

Quy tắc cốt lõi: **tất cả trạng thái được tham chiếu trong công thức phải sẵn sàng khi một trạng thái được tính**.

## 6. Ví dụ hai chiều: đếm đường đi trên lưới có ô bị chặn

Cho lưới `R` hàng, `C` cột. Ô có giá trị `0` là đi được, `1` là bị chặn. Bắt đầu tại ô `(0,0)`, cần đếm số đường đi đến `(R-1,C-1)`. Mỗi bước chỉ được đi **sang phải** hoặc **xuống dưới**.

Ví dụ:

```text
S   .   .   .
.   #   .   .
.   .   .   T
```

Trong đó `S` là điểm bắt đầu, `T` là đích, `#` là ô bị chặn. Vì không đi ngược lên hay sang trái, mỗi đường đi vào ô `(r,c)` phải đến từ **ô phía trên** `(r-1,c)` hoặc **ô bên trái** `(r,c-1)`.

### 6.1. Thiết kế trạng thái và công thức

Định nghĩa:

> `dp[r][c]` là **số đường đi hợp lệ từ ô bắt đầu đến ô `(r,c)`**.

Quan hệ truy hồi:

$$
dp[r][c]=
\begin{cases}
0,&\text{nếu ô }(r,c)\text{ bị chặn},\\
1,&\text{nếu }(r,c)=(0,0)\text{ và ô bắt đầu đi được},\\
dp[r-1][c]+dp[r][c-1],&\text{các trường hợp đi được còn lại}.
\end{cases}
$$

Các chỉ số ngoài lưới được **quy ước đóng góp 0**. Nếu ô bắt đầu hoặc ô đích bị chặn thì số đường tới đích bằng 0. Chúng ta đếm đường đi bằng số nguyên, không cần dùng biểu diễn tọa độ hình học chi tiết của từng ô.

### 6.2. Thứ tự điền bảng

Mỗi ô phụ thuộc **trên** và **trái**, nên có thể duyệt **hàng từ trên xuống dưới**, trong mỗi hàng duyệt **cột từ trái sang phải**.

| Hàng/cột | Cột 0 | Cột 1 | Cột 2 | Cột 3 |
| --- | ---: | ---: | ---: | ---: |
| Hàng 0 | 1 | 1 | 1 | 1 |
| Hàng 1 | 1 | **0 (chặn)** | 1 | 2 |
| Hàng 2 | 1 | 1 | 2 | **4 (đích)** |

Ví dụ: `dp[1][3] = dp[0][3] + dp[1][2] = 1 + 1 = 2` và `dp[2][3] = dp[1][3] + dp[2][2] = 2 + 2 = 4`.

Vậy số đường đi hợp lệ từ `S` tới `T` là **4**.

### 6.3. Python lập bảng hai chiều

```python
def dem_duong_di(grid: list[list[int]]) -> int:
    if not grid or not grid[0]:
        return 0

    rows, cols = len(grid), len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Lưới phải là ma trận chữ nhật")
    if any(type(cell) is not int or cell not in (0, 1)
           for row in grid for cell in row):
        raise ValueError("Mỗi ô phải là số nguyên 0 hoặc 1")

    dp = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == 1:
                dp[r][c] = 0
            elif r == 0 and c == 0:
                dp[r][c] = 1
            else:
                tren = dp[r - 1][c] if r > 0 else 0
                trai = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = tren + trai

    return dp[rows - 1][cols - 1]


grid = [
    [0, 0, 0, 0],
    [0, 1, 0, 0],
    [0, 0, 0, 0],
]
print(dem_duong_di(grid))  # 4
```

**Độ phức tạp:** có `R×C` trạng thái; mỗi trạng thái dùng số phép toán hằng, nên thời gian `O(RC)`. Bảng `dp` có `RC` ô, nên bộ nhớ phụ `O(RC)`.

### 6.4. Tối ưu xuống một hàng

Vì trạng thái `dp[r][c]` chỉ cần **hàng trên cùng cột** và **hàng hiện tại cột trước**, ta có thể giữ một mảng `ways[c]`. Trước khi cập nhật ô `(r,c)`, `ways[c]` còn là giá trị **từ hàng trước**; `ways[c-1]` đã là giá trị **ở hàng hiện tại**.

```python
def dem_duong_di_mot_hang(grid: list[list[int]]) -> int:
    if not grid or not grid[0]:
        return 0

    cols = len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Lưới phải là ma trận chữ nhật")
    if any(type(cell) is not int or cell not in (0, 1)
           for row in grid for cell in row):
        raise ValueError("Mỗi ô phải là 0 hoặc 1")

    ways = [0] * cols
    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            if cell == 1:
                ways[c] = 0
            elif r == 0 and c == 0:
                ways[c] = 1
            elif c > 0:
                ways[c] += ways[c - 1]
            # Với c == 0, giữ giá trị từ hàng phía trên.

    return ways[-1]


print(dem_duong_di_mot_hang(grid))  # 4
```

Bản tối ưu vẫn tính `O(RC)` thời gian, nhưng chỉ dùng `O(C)` bộ nhớ phụ cho các trạng thái (không tính lưới đầu vào). Duyệt sai hướng có thể làm `ways[c-1]` chưa được cập nhật cho hàng hiện tại, hoặc ghi đè dữ liệu còn cần; bởi vậy **thứ tự cập nhật quyết định tính đúng đắn** khi tối ưu bộ nhớ.

**Giới hạn mô hình:** nếu cho phép đi lên và trái, đồ thị phụ thuộc của số đường đi không còn mặc nhiên là DAG; thậm chí có thể xuất hiện vô số đường đi nếu cho phép lặp vòng. Khi thay đổi quy tắc di chuyển, không thể giữ nguyên quan hệ truy hồi và giả định cũ.

## 7. Ví dụ tối ưu: đổi tiền với số đồng ít nhất

Cho các mệnh giá tiền xu dương, mỗi loại được dùng **không giới hạn**. Cần tạo đúng tổng `T` với **ít đồng nhất**, hoặc báo không thể tạo.

Ví dụ mệnh giá `[1,3,4]`, tổng `T=6`:

- Chọn tham lam đồng lớn nhất có thể: `4 + 1 + 1` dùng **3 đồng**.
- Phương án tốt hơn: `3 + 3` dùng **2 đồng**.

Ví dụ này cho thấy việc cứ chọn lựa tốt nhất tại bước hiện tại **không bảo đảm tối ưu toàn cục** đối với bộ mệnh giá tùy ý.

### 7.1. Trạng thái, cơ sở và truy hồi

Định nghĩa:

> `dp[s]` là **số đồng ít nhất** để tạo chính xác tổng `s`; nếu chưa thể tạo thì xem là vô cực.

Điều kiện cơ sở: `dp[0]=0`, vì cần 0 đồng để tạo tổng 0.

Nếu đồng cuối cùng có mệnh giá `c`, trước đó phải tạo `s-c`. Do đó:

$$
dp[s]=1+\min_{\substack{c\in Coins\\c\le s}}dp[s-c],
\qquad s>0,
$$

với quy ước `1+∞=∞` và `min∅=∞`. Đây là công thức cho phép dùng cùng loại đồng **nhiều lần**, vì trạng thái `dp[s-c]` không ghi nhớ rằng đồng `c` đã được sử dụng.

**Phụ thuộc:** mọi `s-c` nhỏ hơn `s` do `c>0`, nên duyệt tổng từ `1` đến `T` là hợp lệ.

### 7.2. Bảng lần vết với `Coins=[1,3,4]`

| Tổng `s` | Một phương án tốt nhất | `dp[s]` |
| ---: | --- | ---: |
| 0 | Không dùng đồng nào | 0 |
| 1 | `1` | 1 |
| 2 | `1+1` | 2 |
| 3 | `3` | 1 |
| 4 | `4` | 1 |
| 5 | `4+1` | 2 |
| 6 | `3+3` | **2** |

Tại tổng `6`, ta so sánh:

```text
Chọn đồng 1: dp[5] + 1 = 3
Chọn đồng 3: dp[3] + 1 = 2
Chọn đồng 4: dp[2] + 1 = 3
Giá trị nhỏ nhất: 2
```

### 7.3. Python bottom-up có xử lý trường hợp không thể tạo

```python
def it_nhat_dong(coins: list[int], target: int) -> int | None:
    if type(target) is not int or target < 0:
        raise ValueError("Tổng cần tạo phải là số nguyên không âm")
    if any(type(c) is not int or c <= 0 for c in coins):
        raise ValueError("Mệnh giá phải là các số nguyên dương")

    ds_coin = sorted(set(coins))
    inf = target + 1  # Nếu có lời giải, cần không quá target đồng.
    dp = [inf] * (target + 1)
    dp[0] = 0

    for s in range(1, target + 1):
        for c in ds_coin:
            if c > s:
                break
            if dp[s - c] != inf:
                dp[s] = min(dp[s], dp[s - c] + 1)

    return None if dp[target] == inf else dp[target]


print(it_nhat_dong([1, 3, 4], 6))  # 2
print(it_nhat_dong([4, 6], 7))     # None
print(it_nhat_dong([], 0))         # 0
```

`inf = target + 1` là **giá trị canh gác** (*sentinel*) hợp lệ trong mô hình mệnh giá nguyên dương: mỗi đồng đóng góp ít nhất 1, nên một cách tạo tổng `target` (nếu tồn tại) dùng không quá `target` đồng. Nếu bỏ điều kiện mệnh giá dương, lập luận và thứ tự phụ thuộc này sẽ không còn đúng.

Nếu có `k` mệnh giá khác nhau và tổng `T`, số trạng thái là `T+1`; mỗi trạng thái xét tối đa `k` lựa chọn. Thời gian **`O(Tk)`**, bộ nhớ phụ **`O(T)`** (không tính chi phí tạo/sắp xếp tập mệnh giá). Thuật toán có tính **giả đa thức** (*pseudo-polynomial*): `T` là **giá trị số** của đầu vào, trong khi một số nguyên `T` biểu diễn nhị phân chỉ cần khoảng `log₂(T+1)` bit.

### 7.4. Nếu cần biết những đồng nào được chọn?

Mảng `dp` chỉ lưu **chi phí tối ưu**, chưa lưu cách xây dựng phương án. Khi cần trả danh sách các đồng, ta có thể:

- Lưu thêm `choice[s]`: một mệnh giá đã tạo ra giá trị tốt nhất của `dp[s]`.
- Bắt đầu từ `s=T`, lấy `choice[s]` rồi chuyển tới `s-choice[s]` cho đến 0.
- Nếu `dp[T]=∞` thì không có cách xây dựng, không được cố dựng phương án.

Quá trình này gọi là **truy vết nghiệm** (*solution reconstruction*). Cần phân biệt **tính giá trị tối ưu** với **trả cấu hình tối ưu**; yêu cầu đầu ra ảnh hưởng lượng thông tin phải lưu.

## 8. Phụ thuộc quyết định hướng duyệt: bài toán ba lô 0/1

Trong **bài toán ba lô 0/1** (*0/1 knapsack*), mỗi món đồ có trọng lượng `w_i` và giá trị `v_i`, mỗi món chỉ được chọn **0 hoặc 1 lần**, tổng trọng lượng không vượt `W`.

Định nghĩa:

> `dp[i][c]` là tổng giá trị lớn nhất khi chỉ xét **`i` món đầu tiên** và sức chứa tối đa `c`.

Quan hệ truy hồi:

$$
dp[i][c]=
\begin{cases}
dp[i-1][c],&w_i>c,\\
\max\bigl(dp[i-1][c],v_i+dp[i-1][c-w_i]\bigr),&w_i\le c.
\end{cases}
$$

Điều kiện cơ sở `dp[0][c]=0` với mọi `c`, giả định trọng lượng dương và giá trị không âm. Hai nhánh lựa chọn đều dùng **hàng `i-1`**, tức là **chưa xét món thứ `i`**. Đây là yếu tố bảo đảm không dùng một món nhiều lần.

### 8.1. Tối ưu mảng một chiều phải duyệt sức chứa giảm dần

Khi bỏ chiều `i`, ta phải bảo đảm dữ liệu `dp[c-w_i]` được đọc vẫn thuộc **hàng trước**. Nếu xử lý từng món rồi duyệt sức chứa **từ lớn xuống nhỏ**, giá trị ở `c-w_i` chưa bị cập nhật bởi món hiện tại.

```python
def balo_01(weights: list[int], values: list[int], capacity: int) -> int:
    if len(weights) != len(values):
        raise ValueError("Hai danh sách phải cùng số phần tử")
    if type(capacity) is not int or capacity < 0:
        raise ValueError("Sức chứa phải là số nguyên không âm")
    if any(type(w) is not int or w <= 0 for w in weights):
        raise ValueError("Trọng lượng phải là số nguyên dương")
    if any(type(v) is not int or v < 0 for v in values):
        raise ValueError("Giá trị phải là số nguyên không âm")

    dp = [0] * (capacity + 1)
    for w, v in zip(weights, values):
        for c in range(capacity, w - 1, -1):
            dp[c] = max(dp[c], v + dp[c - w])
    return dp[capacity]


print(balo_01([2], [5], 4))  # 5, chỉ có một món
```

Nếu vô tình duyệt `c` từ nhỏ tới lớn với một món trọng lượng 2, giá trị 5 và sức chứa 4:

```text
Ban đầu: dp[0..4] = [0,0,0,0,0]

Duyệt tăng (SAI cho 0/1):
c=2 → dp[2] = 5
c=4 → dp[4] = dp[2]+5 = 10  (dùng cùng món hai lần)

Duyệt giảm (ĐÚNG cho 0/1):
c=4 → dp[4] = dp[2]+5 = 5  (dp[2] vẫn là hàng trước)
c=2 → dp[2] = 5
```

**Bài học:** tối ưu bộ nhớ có thể thay đổi **thời điểm ghi và đọc** cùng một ô mảng, nên không được chọn hướng vòng lặp theo thói quen. Trong bài toán dùng một loại đồng **không giới hạn lần** với một dạng truy hồi khác, việc dùng giá trị vừa cập nhật có thể là chủ ý hợp lệ. Phải bắt đầu từ định nghĩa trạng thái và quan hệ phụ thuộc của **bài toán cụ thể**.

Độ phức tạp bản ba lô một chiều này là `O(nW)` thời gian và `O(W)` bộ nhớ phụ với `n` món, `W` sức chứa nguyên; đây cũng là thuật toán giả đa thức theo giá trị `W`.

## 9. Memoization và tabulation: chọn cách nào?

| Tiêu chí | Top-down với memoization | Bottom-up với tabulation |
| --- | --- | --- |
| Điểm bắt đầu | Gọi trực tiếp trạng thái mục tiêu | Khởi tạo cơ sở rồi duyệt trạng thái theo thứ tự |
| Phụ thuộc | Đệ quy tìm tới trạng thái cần thiết | Phải chủ động xác định thứ tự điền bảng |
| Trạng thái không cần tới | Thường không tính nếu không được gọi | Có thể bị tính nếu duyệt toàn bộ bảng |
| Bộ nhớ | Cache và có thể có ngăn xếp đệ quy | Bảng; thường không cần ngăn xếp đệ quy |
| Kiểm soát thứ tự và tối ưu | Tự nhiên khi công thức đệ quy rõ | Thuận tiện để tối ưu cuộn hàng hoặc chuyển tiếp có cấu trúc |
| Giới hạn triển khai | Độ sâu đệ quy; cache và khóa trạng thái | Khó xác định thứ tự nếu quan hệ phụ thuộc phức tạp |
| Truy vết | Lần theo cây lời gọi và cache hit/miss | Lập bảng lần vết theo thứ tự điền |

**Không có quy tắc «bottom-up luôn nhanh hơn top-down».** Cả hai có thể có cùng bậc thời gian và bộ nhớ. Khác biệt thực tế phụ thuộc số trạng thái đạt được, chi phí gọi hàm, kiểu bảng, cách tổ chức bộ nhớ và môi trường chạy.

Chọn **top-down** khi công thức đệ quy tự nhiên, đồ thị trạng thái thưa hoặc chỉ cần một phần trạng thái; chọn **bottom-up** khi thứ tự phụ thuộc rõ, muốn kiểm soát vòng lặp, tránh đệ quy sâu hoặc tối ưu bộ nhớ theo hàng/cửa sổ.

## 10. Chứng minh tính đúng bằng thứ tự phụ thuộc

### 10.1. Chứng minh bằng quy nạp trên các trạng thái

Khi phụ thuộc của mỗi trạng thái đều nằm **trước** nó trong một thứ tự hợp lệ, có thể dùng quy nạp:

1. **Cơ sở:** giá trị gán cho trạng thái cơ sở đúng theo định nghĩa.
2. **Giả thiết quy nạp:** mọi trạng thái cần dùng trước `s` đã được tính đúng.
3. **Bước quy nạp:** theo công thức truy hồi đã được chứng minh đúng, kết hợp các kết quả con đúng tạo đáp án đúng cho `s`.
4. **Kết luận:** khi đến trạng thái mục tiêu, kết quả đã đúng.

Trong bảng đường đi, chứng minh rằng mọi đường hợp lệ vào ô đang xét đến từ **trên** hoặc **trái**, hai tập đường không trùng nhau, rồi cộng số đường từ hai ô tiền nhiệm. Trong bài đổi tiền, chứng minh rằng bất kỳ phương án có ít nhất một đồng đều có **một đồng cuối** `c`, và phần còn lại phải là cách tối ưu để tạo `s-c`; nếu không, có thể thay bằng cách tốt hơn và mâu thuẫn với tối ưu.

### 10.2. Kết thúc và tránh chu trình

Chỉ viết lời gọi đệ quy không bảo đảm thuật toán dừng. Cần một **thước đo tiến triển** giảm hoặc tăng có giới hạn:

- Fibonacci: chỉ số giảm về 0 hoặc 1 trong đệ quy.
- Đổi tiền: tổng cần tạo giảm vì mệnh giá dương.
- Đường đi lưới: khi tính ô `(r,c)`, các tiền nhiệm có tổng chỉ số `r+c` nhỏ hơn.
- DP trên DAG: mọi cạnh phụ thuộc đi từ đỉnh xuất hiện sớm tới đỉnh xuất hiện muộn trong thứ tự tô-pô.

Nếu tồn tại một chu trình phụ thuộc chưa được xử lý, có thể xảy ra đệ quy vô hạn hoặc đọc bảng chưa có giá trị. Một số bài toán có chu trình có thể giải bằng phương pháp khác (ví dụ thuật toán đường đi ngắn nhất dưới các điều kiện phù hợp), nhưng **không thể mặc nhiên dùng thứ tự bottom-up như với DAG**.

## 11. Phân tích độ phức tạp từ số trạng thái và chuyển tiếp

Thay vì đoán độ phức tạp từ số vòng lặp nhìn thấy, hãy đếm:

1. Có tối đa **bao nhiêu trạng thái khác nhau**?
2. Mỗi trạng thái xét **bao nhiêu lựa chọn/phụ thuộc**?
3. Mỗi lần kết hợp kết quả con tốn **bao nhiêu công việc**?
4. Bảng/cache và phần truy vết cần **bao nhiêu bộ nhớ**?

Trong mô hình thao tác cơ bản có chi phí hằng số, khi mọi trạng thái được tính đúng một lần:

$$
T \approx O(\text{số trạng thái} \times
\text{số chuyển tiếp tối đa/trạng thái}).
$$

Nếu số chuyển tiếp khác nhau, có thể viết chính xác hơn bằng **tổng số chuyển tiếp được xét**, cộng chi phí khởi tạo và xử lý mỗi trạng thái.

| Bài toán | Số trạng thái | Chuyển tiếp/trạng thái | Thời gian | Bộ nhớ phụ thường dùng |
| --- | --- | --- | --- | --- |
| Fibonacci đến `n` | `O(n)` | Tối đa 2 | `O(n)` | Bảng `O(n)`; hai biến `O(1)` ô |
| Lưới `R×C`, sang phải/xuống | `RC` | Tối đa 2 | `O(RC)` | Bảng `O(RC)`; một hàng `O(C)` |
| Đổi tiền tổng `T` với `k` mệnh giá | `T+1` | Tối đa `k` | `O(Tk)` | `O(T)` |
| Ba lô 0/1 với `n` món, sức chứa `W` | `(n+1)(W+1)` | Tối đa 2 | `O(nW)` | Bảng `O(nW)`; một chiều `O(W)` |
| DP trên DAG `V` đỉnh, `E` cạnh | `V` | Theo số cạnh vào | Thường `O(V+E)` | `O(V+E)` gồm đồ thị và giá trị |

Các con số trên dựa trên giả định các phép số học và tra cứu cơ bản được tính với chi phí thích hợp. Với số nguyên cực lớn hoặc phép so sánh cấu trúc phức tạp, chi phí của một chuyển tiếp có thể không còn hằng số.

### 11.1. Cần phân biệt giá trị số và độ dài biểu diễn

Một thuật toán `O(Tk)` theo **giá trị tổng `T`** có thể rất chậm nếu `T` lớn, mặc dù chuỗi nhị phân của `T` khá ngắn. Vì vậy, với bài toán tối ưu hóa dựa trên số tiền/sức chứa, gọi `O(Tk)` là «đa thức theo kích thước đầu vào» mà không nêu cách đo kích thước là không chính xác; thuật ngữ phù hợp thường là **giả đa thức**.

### 11.2. Ghi nhớ chưa chắc luôn tốt hơn

Nếu mỗi trạng thái chỉ được dùng đúng một lần, thêm cache có thể tạo chi phí quản lý mà không giảm số lần tính. Nếu số trạng thái khả dĩ quá lớn, việc lưu toàn bộ có thể vượt bộ nhớ. DP có lợi khi **truy hồi đúng**, **trạng thái đủ gọn** và **sự tái sử dụng kết quả** hoặc thứ tự tính giúp giảm công việc.

## 12. Các lỗi thiết kế và triển khai thường gặp

| Lỗi | Hậu quả | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Định nghĩa trạng thái quá ít thông tin | Hai bài toán con khác nhau dùng chung khóa cache | Liệt kê mọi biến quyết định đáp án |
| Thiếu điều kiện cơ sở | Đệ quy vô hạn, bảng thiếu giá trị khởi tạo | Viết cơ sở trước công thức tổng quát |
| Đọc trạng thái chưa tính | Kết quả phụ thuộc giá trị mặc định thay vì truy hồi | Vẽ cạnh phụ thuộc và chọn thứ tự tô-pô |
| Dùng 0 làm dấu «chưa tính» khi đáp án có thể bằng 0 | Tính lại vô ích hoặc suy luận sai | Dùng `None`, cờ đã tính hoặc kiểm tra khóa trong dict |
| Bỏ qua trường hợp không có lời giải | Gán kết quả giả như 0 thay vì bất khả | Dùng sentinel hoặc kiểu kết quả có trạng thái rõ |
| Đảo hướng duyệt khi tối ưu 1D | Dùng giá trị của hàng hiện tại thay vì hàng trước | Phân tích thứ tự đọc/ghi từng ô |
| Nhầm số cách với chi phí tối ưu | Cộng ở nơi phải lấy `min` hoặc `max` | Viết rõ ý nghĩa `dp[state]` và phép kết hợp |
| Dùng cache với dữ liệu thay đổi nhưng khóa không đổi | Tái sử dụng kết quả cũ sai ngữ cảnh | Gắn phiên bản dữ liệu vào khóa hoặc làm mới cache |
| Đếm đường đi trên đồ thị có chu trình như lưới đơn điệu | Đệ quy vòng hoặc đếm sai/vô hạn | Kiểm tra mô hình chuyển, phát hiện chu trình |
| Chỉ kiểm tra ví dụ thành công | Sai ở trường hợp rỗng, chặn đích, không thể tạo tổng | Lập bảng trường hợp biên và phản ví dụ |
| Dùng đệ quy quá sâu | Lỗi giới hạn ngăn xếp trên môi trường chạy | Chọn bottom-up hoặc thiết kế duyệt khác |

### 12.1. Ghi nhớ kết quả DP khác cache của hệ thống

Trong một hàm DP thuần, khóa trạng thái và kết quả có quan hệ xác định: **cùng trạng thái dưới cùng dữ liệu và quy tắc thì cùng đáp án**. Cache HTTP, cache cơ sở dữ liệu hoặc cache phân tán còn phải quan tâm **thời hạn, thay đổi nguồn dữ liệu, nhất quán, quyền truy cập và xóa dữ liệu cũ**.

Ví dụ một hàm tính học phí có thể ghi nhớ kết quả theo `ma_khoa_hoc` **chỉ khi** các yếu tố khác như thời điểm, phiên bản bảng giá, loại học viên hoặc chính sách ưu đãi không làm thay đổi giá. Nếu chúng có ảnh hưởng mà không được đưa vào khóa/ngữ cảnh, cache trả đáp án **cũ hoặc sai**.

Tư tưởng **tái sử dụng kết quả đã tính** là chung, nhưng điều kiện an toàn khi tái sử dụng phụ thuộc hệ thống cụ thể.

## 13. DP và các chiến lược thuật toán lân cận

| Chiến lược | Câu hỏi hoặc hành động đặc trưng | So với DP |
| --- | --- | --- |
| **Chia để trị** (*divide and conquer*) | Chia thành các bài toán con rồi kết hợp | Các bài toán con thường không chồng lặp đáng kể; DP tập trung tái sử dụng trạng thái lặp |
| **Tham lam** (*greedy*) | Chọn phương án tốt nhất ngay lúc này | Có thể đúng khi có tính chất tham lam được chứng minh; không đúng với mọi bài toán |
| **Quay lui** (*backtracking*) | Thử các lựa chọn, loại nhánh vi phạm ràng buộc | Có thể phối hợp memoization khi nhiều nhánh đạt cùng trạng thái |
| **Đệ quy thuần** | Gọi lại hàm con theo công thức | Chưa chắc tránh tính lại trạng thái |
| **Memoization** | Tính trạng thái khi được yêu cầu rồi cache | DP dạng thường gặp từ trên xuống |
| **Tabulation** | Điền bảng theo một thứ tự phụ thuộc hợp lệ | DP dạng thường gặp từ dưới lên |

**Quy hoạch động không nhất thiết dùng mảng hai chiều**, không nhất thiết là đệ quy, và cũng không tự đảm bảo tối ưu. Trước khi chọn chiến lược, hãy chứng minh rằng việc lấy `min`, `max` hoặc phép cộng từ các trạng thái con thực sự mô tả đúng bài toán.

## 14. Bài tập tự luyện có hướng dẫn

### Bài 1 — Truy hồi và bảng Fibonacci

Viết bảng `F(0)` đến `F(8)`. Nêu các điều kiện cơ sở và lý do duyệt `i` tăng dần là hợp lệ.

**Đáp án đối chiếu:** `0,1,1,2,3,5,8,13,21`. Các phụ thuộc `i-1` và `i-2` đều nhỏ hơn `i`, nên đã có trước khi tính `F(i)`.

### Bài 2 — Đếm đường đi bị chặn

Cho lưới:

```text
S . .
. # .
. . T
```

Chỉ được đi phải hoặc xuống. Hãy lập bảng `dp[r][c]` và tính số đường tới `T`.

**Đáp án:** bảng lần lượt là `[1,1,1]`, `[1,0,1]`, `[1,1,2]`. Có **2** đường hợp lệ. Ô bị chặn phải được đặt bằng 0, không cộng đường từ phía trên/trái vào đó.

### Bài 3 — Khóa cache thiếu thông tin

Một bài toán `f(i, remaining)` cho biết số cách dùng các phần tử từ chỉ số `i` trở đi để tạo đúng tổng `remaining`. Người triển khai chỉ lưu cache theo `i`. Hãy chỉ ra vì sao không đúng và đề xuất khóa phù hợp.

**Gợi ý:** cùng `i` nhưng `remaining` khác nhau có thể cho đáp án khác nhau. Khóa phải phân biệt ít nhất **cặp `(i, remaining)`**, và còn cần bảo đảm tập phần tử cùng quy tắc tính không thay đổi giữa các lần tra cache.

### Bài 4 — Đổi tiền và tham lam

Với mệnh giá `[1,3,4]`, hãy lập bảng `dp[0]` đến `dp[7]` cho bài toán ít đồng nhất. Hãy giải thích vì sao chọn đồng lớn nhất trước không luôn đúng.

**Đáp án:** `dp = [0,1,2,1,1,2,2,2]`; tại tổng `6`, tham lam chọn `4+1+1` (3 đồng) nhưng DP chọn `3+3` (2 đồng).

### Bài 5 — Tối ưu bộ nhớ ba lô

Chỉ có **một** món trọng lượng 2, giá trị 5, sức chứa 4. Hãy mô phỏng cập nhật mảng 1D theo hai hướng `c=2→4` và `c=4→2`. Hướng nào đúng cho ba lô 0/1?

**Gợi ý:** phải duyệt **giảm dần** để không chọn món hai lần. Nếu duyệt tăng, giá trị `dp[2]` vừa được cập nhật sẽ bị sử dụng để cập nhật `dp[4]` và tạo giá trị 10 không hợp lệ.

### Bài 6 — Thứ tự tô-pô

Ba việc `X`, `Y`, `Z` có phụ thuộc `X→Z` và `Y→Z`. Hãy nêu hai thứ tự tính hợp lệ. Nếu thêm phụ thuộc `Z→X` thì điều gì xảy ra?

**Đáp án:** `X,Y,Z` và `Y,X,Z` đều hợp lệ. Thêm `Z→X` tạo chu trình `X→Z→X`; không còn thứ tự tô-pô cho toàn đồ thị.

### Bài 7 — Bảng hay ghi nhớ?

Một bài toán có tối đa một triệu trạng thái lý thuyết, nhưng chỉ khoảng vài nghìn trạng thái có thể đi đến từ đầu vào đang xét. Hãy phân tích ưu/nhược điểm của top-down và bottom-up.

**Gợi ý:** top-down có thể tiết kiệm khi chỉ tính trạng thái được ghé; bottom-up có thể tránh đệ quy sâu và cho cách duyệt tuần tự dễ tối ưu. Cần tính cả chi phí tra cache, bộ nhớ của các miền đầu vào và độ phức tạp phụ thuộc chứ không kết luận chỉ từ hai con số.

### Bài 8 — Chứng minh truy hồi

Với bài toán đếm đường đi trên lưới, hãy chứng minh công thức `dp[r][c]=dp[r-1][c]+dp[r][c-1]` cho ô đi được không phải điểm bắt đầu. Tại sao công thức sai nếu cho phép đi ngược trái/lên trong mọi trường hợp?

**Gợi ý:** mọi đường đến ô hiện tại đều có bước cuối từ **trên** hoặc **trái**, hai nhóm đường tách biệt. Khi cho phép đi ngược và lặp vòng, có thể có chu trình; việc chỉ dựa vào trên/trái không còn mô tả mọi đường, và số cách đi có thể không hữu hạn nếu được phép lặp.

## 15. Bảng kiểm trước khi hiện thực quy hoạch động

1. **Đề bài:** đầu vào, đầu ra, trường hợp không có lời giải và giới hạn dữ liệu đã rõ chưa?
2. **Trạng thái:** `dp[state]` có ý nghĩa chính xác nào; có đủ biến để phân biệt mọi trường hợp không?
3. **Truy hồi:** mỗi lựa chọn/phụ thuộc có hợp lệ, đầy đủ và không đếm lặp sai không?
4. **Cơ sở:** có trạng thái dừng đúng và giá trị khởi tạo phù hợp không?
5. **Phụ thuộc:** có chu trình không; thứ tự điền bảng có bảo đảm đọc các giá trị đã tính chưa?
6. **Lưu trữ:** dùng mảng, bảng, map hay vài biến; giá trị «chưa tính» có phân biệt với đáp án hợp lệ không?
7. **Tối ưu:** nếu cuộn bảng thành một chiều, thứ tự đọc/ghi có giữ nguyên ý nghĩa của từng trạng thái không?
8. **Kết quả:** chỉ trả giá trị hay còn phải truy vết phương án; thông tin để dựng nghiệm có được giữ lại không?
9. **Chi phí:** số trạng thái, số chuyển tiếp, bộ nhớ, độ sâu đệ quy và chi phí số học có phù hợp không?
10. **Kiểm chứng:** có bảng lần vết, chứng minh quy nạp và các trường hợp biên như 0, rỗng, không thể đạt và dữ liệu bị chặn không?

**Ghi nhớ:** **ghi nhớ kết quả** và **lập bảng theo thứ tự phụ thuộc** là hai cách triển khai cùng một tư tưởng: xác định các bài toán con, lập quan hệ truy hồi đúng và **mỗi trạng thái cần thiết chỉ tính một lần**. Top-down đi từ mục tiêu tới phụ thuộc rồi lưu kết quả; bottom-up đi từ cơ sở tới mục tiêu theo một thứ tự hợp lệ. Sức mạnh của quy hoạch động đến từ **định nghĩa trạng thái và quan hệ phụ thuộc chính xác**, chứ không chỉ từ việc thêm cache hoặc tạo một mảng tên `dp`.
