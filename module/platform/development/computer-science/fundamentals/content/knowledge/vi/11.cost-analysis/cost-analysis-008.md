# Chi phí khấu hao và sự khác nhau với chi phí trung bình

Một mảng động thường cho phép thêm phần tử vào cuối rất nhanh. Tuy nhiên, khi vùng nhớ đã đầy, nó phải cấp phát vùng lớn hơn và **sao chép toàn bộ phần tử đang có**. Một lần thêm phần tử như vậy có thể tốn thời gian tỉ lệ với kích thước mảng. Vậy tại sao thao tác thêm cuối của mảng động vẫn thường được mô tả là có **chi phí khấu hao `O(1)`**?

Câu trả lời nằm ở việc **phân tích một chuỗi thao tác**, thay vì chỉ nhìn từng thao tác riêng lẻ. Những lần sao chép tốn kém không xảy ra ở mọi lần thêm; nếu dung lượng tăng theo cấp số nhân, tổng số phần tử từng phải sao chép trong nhiều lần thêm vẫn bị chặn tuyến tính theo số thao tác. Kết quả này là một **bảo đảm toán học**, không đòi hỏi giả thiết rằng dữ liệu đầu vào xuất hiện ngẫu nhiên.

Điều đó khác với **phân tích trường hợp trung bình** (*average-case analysis*), vốn cần xác định phân phối xác suất của các đầu vào hoặc trường hợp được xét. Bài học sẽ làm rõ sự khác biệt thông qua mảng động, bộ đếm nhị phân, ngăn xếp, hàng đợi hai ngăn xếp và các ví dụ gần với cấu trúc dữ liệu trong chương trình thực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chi phí một thao tác**, **chi phí tệ nhất của một thao tác**, **tổng chi phí chuỗi thao tác**, **chi phí khấu hao** và **chi phí trung bình theo xác suất**.
2. Giải thích chính xác ý nghĩa của phát biểu «`append` có chi phí khấu hao `O(1)`» mà không hiểu nhầm mọi lần `append` đều nhanh.
3. Áp dụng ba phương pháp khấu hao: **phân tích tổng cộng** (*aggregate method*), **kế toán/tín dụng** (*accounting method*) và **hàm thế năng** (*potential method*).
4. Phân tích mảng động tăng dung lượng gấp đôi, bộ đếm nhị phân, `MULTIPOP` và hàng đợi xây dựng từ hai ngăn xếp.
5. Phát hiện tình huống mà một tuyên bố khấu hao không còn đúng, chẳng hạn thay đổi chính sách tăng/giảm dung lượng.
6. Kết nối kết quả lý thuyết với bộ nhớ, thời gian chạy, kiểm thử hiệu năng và thiết kế API/hệ thống thực.

## 1. Trước tiên phải định nghĩa đang đếm «chi phí» gì

**Phân tích chi phí** chỉ có ý nghĩa khi biết phép toán cơ bản nào được tính và đầu vào có kích thước ra sao.

Ví dụ với mảng động, ta chọn một **mô hình chi phí minh họa**:

- Ghi một phần tử vào ô nhớ được tính **1 đơn vị**.
- Sao chép một phần tử sang vùng nhớ mới được tính **1 đơn vị**.
- Chưa tính chi tiết chi phí xin cấp phát từ hệ điều hành, cache CPU và các hằng số triển khai.

Theo mô hình đó:

| Tình huống | Công việc | Chi phí thực tế của thao tác trong mô hình |
| --- | --- | --- |
| Còn chỗ trong mảng | Ghi một phần tử mới | `1` |
| Mảng đầy, đang có `k` phần tử | Sao chép `k` phần tử rồi ghi phần tử mới | `k+1` |
| Xem kết quả sau `m` lần thêm | Cộng tất cả chi phí của `m` thao tác | `\sum_{i=1}^{m}c_i` |

Ký hiệu `c_i` là **chi phí thực** (*actual cost*) của thao tác thứ `i` trong mô hình. Từ «thực» ở đây đối lập với **chi phí khấu hao do phương pháp chứng minh gán cho thao tác**; nó không nhất thiết là số mili giây đo trên máy thật.

### Các tầng đánh giá khác nhau

```mermaid
flowchart TD
    A["Đặc tả thao tác và trạng thái dữ liệu"] --> B["Chọn mô hình chi phí"]
    B --> C["Đếm chi phí c_i của từng thao tác"]
    C --> D["Xét tổng chi phí của cả chuỗi"]
    D --> E["Chứng minh cận khấu hao"]
    B --> F["Nếu có phân phối xác suất"]
    F --> G["Tính chi phí kỳ vọng / trung bình"]
    E --> H["Đối chiếu với đo hiệu năng thực tế"]
    G --> H
```

Không thể đổi tùy ý giữa **số phép sao chép**, **số lệnh CPU**, **số truy cập đĩa** và **thời gian phản hồi** mà vẫn giữ nguyên kết luận. Một phân tích `O(1)` theo số thao tác trên ô nhớ có thể chưa phản ánh chi phí cấp phát, dịch vụ I/O hoặc nội dung phần tử cần sao chép rất lớn.

## 2. Chi phí khấu hao chính xác là gì?

**Phân tích khấu hao** (*amortized analysis*) tìm cách bảo đảm tổng chi phí của **bất kỳ chuỗi thao tác hợp lệ nào** theo các điều kiện khởi tạo và quy tắc cấu trúc dữ liệu đã nêu.

Một phát biểu điển hình:

> Với mọi số nguyên `m\ge 1` và mọi chuỗi `m` thao tác hợp lệ bắt đầu từ trạng thái được quy định, tổng chi phí không quá `Cm+B`, trong đó `C` và `B` là các hằng số không phụ thuộc `m`.

Viết ngắn gọn:

$$
\forall \sigma=(op_1,\ldots,op_m),\qquad
\sum_{i=1}^{m}c_i(\sigma)\le Cm+B.
$$

Khi đó **chi phí khấu hao trung bình trên mỗi thao tác** được chặn bởi:

$$
\frac{1}{m}\sum_{i=1}^{m}c_i
\le C+\frac{B}{m}.
$$

Ta thường gọi đây là **chi phí khấu hao `O(1)` mỗi thao tác**. Điều đó **không** có nghĩa `c_i=O(1)` với *từng* thao tác độc lập; một thao tác riêng lẻ vẫn có thể rất đắt.

### Vì sao gọi là «khấu hao»?

Ta hình dung các thao tác nhẹ tạo một khoản **dự trữ** để thanh toán cho một lần xử lý nặng xảy ra về sau. Chi phí lớn được **phân bổ** lên nhiều thao tác trong chuỗi.

Đây là phép tương tự trong phân tích thuật toán, **không phải khấu hao tài sản cố định trong kế toán tài chính**. Từ «khấu hao» ở đây nói về cách **phân bổ chi phí tính toán** để chứng minh một cận tổng.

### Giới hạn của bảo đảm

Bảo đảm khấu hao phụ thuộc vào:

- **Tập thao tác được xét:** chỉ thêm phần tử, hay cả xóa và thu nhỏ?
- **Trạng thái ban đầu:** mảng rỗng, ngăn xếp rỗng hay một cấu trúc đã có dữ liệu?
- **Chính sách thực hiện:** tăng dung lượng gấp đôi hay mỗi lần thêm một ô?
- **Mô hình chi phí:** sao chép một phần tử có tính là một đơn vị hay không?

Thay đổi một trong các điều này có thể khiến chứng minh cũ **không còn áp dụng**.

## 3. Khấu hao khác với trường hợp trung bình như thế nào?

Ba cách nói sau tưởng giống nhau nhưng khác về **đối tượng và lượng từ**:

| Cách phân tích | Câu hỏi | Có cần phân phối xác suất? | Loại bảo đảm |
| --- | --- | --- | --- |
| **Tệ nhất cho một thao tác** (*worst-case per operation*) | Một lần thao tác đơn lẻ có thể tốn nhiều nhất bao nhiêu trong trạng thái hợp lệ? | Không | Cận trên của từng lần |
| **Trung bình / kỳ vọng** (*average-case*) | Khi đầu vào hoặc tình huống được lấy theo một phân phối đã nêu, chi phí kỳ vọng là bao nhiêu? | **Có** | Cận cho kỳ vọng theo phân phối |
| **Khấu hao** (*amortized*) | Với **mọi chuỗi** thao tác hợp lệ, tổng chi phí bị chặn ra sao? | **Không** | Cận tổng, phân bổ cho số thao tác |

Đối với mảng động tăng dung lượng gấp đôi, một lần thêm có thể phải sao chép `k` phần tử nên **tệ nhất là `\Theta(k)`** theo kích thước hiện tại. Nhưng **`m` lần thêm liên tiếp từ mảng rỗng** có tổng chi phí `O(m)`; vì thế trung bình khấu hao là `O(1)` cho mỗi lần thêm.

**Không có mâu thuẫn:** một chuỗi có thể chứa vài thao tác đắt và rất nhiều thao tác rẻ. Cận khấu hao chỉ ràng buộc **tổng chi phí**, không bắt buộc chi phí của từng lần luôn nhỏ.

### Khấu hao không phải «lấy trung bình một tập kết quả đo»

Nếu chạy chín lần thêm và thấy tổng 24 đơn vị, ta có thể tính **trung bình quan sát được** là `24/9\approx2,67` đơn vị. Con số ấy mô tả đúng **chuỗi đã chạy**, nhưng tự nó chưa chứng minh được kết quả cho mọi chuỗi có độ dài lớn hơn.

Phân tích khấu hao làm bước mạnh hơn: **chứng minh cận tổng cho mọi chuỗi hợp lệ**. Phân tích trung bình theo xác suất lại làm một bước khác: **giả định phân phối**, rồi lấy kỳ vọng của chi phí. Hai cách có thể cùng đúng nhưng không được đánh đồng.

## 4. Phương pháp tổng cộng (*aggregate method*)

Đây là cách trực tiếp nhất: **đếm tổng chi phí** của một chuỗi `m` thao tác, sau đó chia cho `m`.

### 4.1. Mảng động tăng dung lượng gấp đôi

Giả sử mảng động ban đầu có **dung lượng 1**, đang chứa **0 phần tử**. Mỗi lần thêm cuối:

1. Nếu vẫn còn chỗ, chỉ ghi phần tử mới, chi phí `1`.
2. Nếu đầy, cấp vùng mới **gấp đôi dung lượng cũ**, sao chép mọi phần tử đang có, rồi ghi phần tử mới. Với `k` phần tử cũ, chi phí theo mô hình là `k+1`.

Một ví dụ với 9 lần thêm:

| Lần thêm | Số phần tử trước | Dung lượng trước | Số phần tử sao chép | Chi phí `c_i` | Dung lượng sau |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 2 | 1 | 1 | 1 | 2 | 2 |
| 3 | 2 | 2 | 2 | 3 | 4 |
| 4 | 3 | 4 | 0 | 1 | 4 |
| 5 | 4 | 4 | 4 | 5 | 8 |
| 6 | 5 | 8 | 0 | 1 | 8 |
| 7 | 6 | 8 | 0 | 1 | 8 |
| 8 | 7 | 8 | 0 | 1 | 8 |
| 9 | 8 | 8 | 8 | 9 | 16 |

Tổng số thao tác ghi mới là `9`. Tổng số phần tử bị sao chép khi tăng dung lượng:

```text
1 + 2 + 4 + 8 = 15

Tổng chi phí = 9 + 15 = 24
Trung bình trong chuỗi = 24 / 9 ≈ 2,67
```

Lần thứ 9 tốn **9 đơn vị**, lớn hơn nhiều so với các lần thông thường, nhưng tổng của cả chuỗi vẫn nhỏ hơn `3\times9=27`.

### 4.2. Chứng minh tổng chi phí `O(m)`

Khi đã thêm `m` phần tử, các lần tăng dung lượng chỉ xảy ra khi số phần tử cũ là:

```text
1, 2, 4, 8, 16, ...
```

Gọi `k` là số phần tử phải sao chép ở **lần tăng dung lượng cuối cùng** trước hoặc trong lần thêm thứ `m`. Khi đó `k` là một lũy thừa của 2 và `k<m`.

Tổng số phần tử được sao chép không vượt:

$$
1+2+4+\cdots+k=2k-1<2m.
$$

Mỗi phần tử mới còn được ghi đúng một lần, tổng `m` lần ghi. Vì thế:

$$
\underbrace{\sum_{i=1}^{m}c_i}_{\text{tổng chi phí}}
=m+\underbrace{\text{tổng số bản sao}}_{<2m}
<3m.
$$

Nếu `m=1` thì chưa có lần tăng dung lượng, tổng là `1` và cận trên vẫn đúng. Vì thế **`m` lần `append` từ mảng rỗng tốn `O(m)`**, kéo theo **`O(1)` khấu hao mỗi lần `append`**.

**Điều chưa được chứng minh:** từng lần thêm chạy `O(1)` trong trường hợp tệ nhất. Thực tế một lần thêm khi mảng đầy vẫn có thể mất `\Theta(k)` vì phải sao chép `k` phần tử.

### 4.3. Mô phỏng đếm chi phí bằng Python

Đoạn mã sau mô phỏng **đúng mô hình số phép ghi/sao chép**, không phải đo thời gian cấp phát thực của `list` trong CPython:

```python
def chi_phi_them_mang_dong(m: int) -> list[int]:
    if type(m) is not int or m < 0:
        raise ValueError("m phải là số nguyên không âm")

    size = 0
    capacity = 1
    costs = []

    for _ in range(m):
        copies = 0
        if size == capacity:
            copies = size
            capacity *= 2

        costs.append(copies + 1)  # Sao chép + ghi phần tử mới.
        size += 1

    return costs


costs = chi_phi_them_mang_dong(9)
print(costs)         # [1, 2, 3, 1, 5, 1, 1, 1, 9]
print(sum(costs))    # 24
print(len(costs))    # 9
```

Chạy mô phỏng với `m=9` giúp đối chiếu bảng. **Chứng minh tổng cộng** mới là cơ sở của cận `O(m)` cho các giá trị `m` tùy ý.

## 5. Phương pháp kế toán (*accounting method*): thu trước, trả sau

Phương pháp kế toán gán cho mỗi thao tác một **mức phí khấu hao** `\hat c_i`, có thể lớn hơn hoặc nhỏ hơn chi phí thực `c_i`. Phần thu dư được lưu như **tín dụng** (*credit*) để trả cho các thao tác đắt về sau.

Điều kiện quan trọng: tổng tín dụng chưa sử dụng **không được âm** tại bất kỳ tiền tố nào của chuỗi, nếu ta muốn dùng tổng phí khấu hao để chặn tổng chi phí thực.

Gọi `B_t` là số tín dụng còn lại sau `t` thao tác. Trong mô hình ngân hàng đơn giản:

$$
B_0=0,\qquad
B_t=B_{t-1}+\hat c_t-c_t.
$$

Muốn bảo đảm không «vay» chi phí tương lai không hợp lệ, ta cần:

$$
B_t\ge 0 \qquad\text{với mọi }t.
$$

Khi đó:

$$
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i-B_m
\le\sum_{i=1}^{m}\hat c_i.
$$

### 5.1. Thu 3 đơn vị cho mỗi lần thêm mảng động

Trong mô hình mảng tăng dung lượng gấp đôi:

- **1 đơn vị** trả ngay việc ghi phần tử mới.
- **2 đơn vị** được dự trữ để chi trả cho những lần sao chép khi tăng dung lượng.

Tại một lần tăng từ dung lượng `k` lên `2k`, cần sao chép `k` phần tử. Kể từ lần tăng dung lượng trước (từ `k/2` lên `k`), có `k/2` lần thêm; mỗi lần đã dự trữ **2** đơn vị, đủ tổng `k` để trả cho đợt sao chép kế tiếp. Trường hợp tăng đầu tiên từ 1 lên 2 được chi trả bởi tín dụng của lần thêm đầu tiên. Số tín dụng có thể còn dư.

Với chín lần thêm ở phần trước, nếu thu `3` đơn vị mỗi lần:

| Lần thêm | Chi phí thực `c_i` | Thu `\hat c_i` | Số dư sau thao tác |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 3 | 2 |
| 2 | 2 | 3 | 3 |
| 3 | 3 | 3 | 3 |
| 4 | 1 | 3 | 5 |
| 5 | 5 | 3 | 3 |
| 6 | 1 | 3 | 5 |
| 7 | 1 | 3 | 7 |
| 8 | 1 | 3 | 9 |
| 9 | 9 | 3 | 3 |

Số dư **không âm** ở mọi bước. Tổng phí được thu là `27`, tổng chi phí thực là `24`, tín dụng còn lại là `3`. Do đó mức phí khấu hao **3 đơn vị cho mỗi lần thêm** là đủ trong mô hình này.

### 5.2. Ý nghĩa của tín dụng

Tín dụng là **công cụ chứng minh**, không bắt buộc phải được lưu thành biến trong chương trình đang chạy. Nó không phải chi phí CPU thật hoặc khoản tiền kế toán. Phân tích kế toán giúp trả lời câu hỏi: «Một thao tác rẻ có thể trả trước bao nhiêu để bù cho việc nó tạo ra trong tương lai?»

Mức phí gán ra **không nhất thiết bằng chi phí trung bình quan sát được**. Ta chủ động chọn một mức đủ lớn để **bảo đảm không âm ở mọi tiền tố** của bất kỳ chuỗi hợp lệ nào.

## 6. Phương pháp thế năng (*potential method*)

Thay vì lưu tín dụng rời rạc cho từng phần tử, phương pháp thế năng gán một giá trị `\Phi(D)` cho **trạng thái cấu trúc dữ liệu** `D`.

Gọi:

- `D_{i-1}` là trạng thái trước thao tác thứ `i`.
- `D_i` là trạng thái sau thao tác.
- `c_i` là chi phí thực của thao tác.
- `\Phi(D)` là **hàm thế năng** (*potential function*) do ta chọn.

Chi phí khấu hao được định nghĩa:

$$
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
$$

**Cách đọc:** nếu một thao tác tích lũy thêm thế năng, phí khấu hao cao hơn chi phí thực; nếu thao tác tiêu thụ thế năng, phí khấu hao có thể thấp hơn chi phí thực. Hàm thế năng được xây dựng để lượng tích lũy có thể «chi trả» cho công việc tương lai.

### 6.1. Tổng thu gọn theo chuỗi

Cộng qua `m` thao tác:

$$
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}\bigl(\Phi(D_i)-\Phi(D_{i-1})\bigr)\\
&=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\end{aligned}
$$

Suy ra:

$$
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m).
$$

Nếu chọn `\Phi(D_0)=0` và `\Phi(D_i)\ge0` trong mọi trạng thái đạt được, thì:

$$
\sum_{i=1}^{m}c_i\le\sum_{i=1}^{m}\hat c_i.
$$

Đó là lý do **điều kiện thế năng ban đầu và thế năng không âm** thường xuất hiện trong chứng minh khấu hao. Nếu `\Phi(D_0)` khác 0, cần giữ lại hạng `\Phi(D_0)` trong cận tổng; không được tự ý bỏ nó.

Không phải mọi hàm thế năng tùy tiện đều giúp chứng minh cận tốt. Ta phải chọn `\Phi` phản ánh **công việc có thể tích lũy hoặc giải phóng** trong trạng thái.

## 7. Ví dụ thế năng: bộ đếm nhị phân

Xét bộ đếm nhị phân không âm, ban đầu bằng `0`. Thao tác `INCREMENT` tăng bộ đếm thêm một. **Chi phí thực** được tính bằng **số bit phải lật** trong phép tăng.

Ví dụ:

```text
0000 -> 0001 : lật 1 bit
0001 -> 0010 : lật 2 bit
0011 -> 0100 : lật 3 bit
0111 -> 1000 : lật 4 bit
```

Ta giả định biểu diễn có thể mở rộng đủ bit khi cần, không tràn ở một độ rộng cố định. Một lần tăng sau dãy bit `1` kéo dài có thể đắt, nhưng các lần tăng khác rất rẻ.

### 7.1. Đếm số bit lật

Gọi `t` là số bit `1` liên tiếp ở cuối biểu diễn **trước khi tăng**.

- `t` bit `1` phía cuối sẽ đổi thành `0`.
- Bit `0` kế tiếp sẽ đổi thành `1` (hoặc thêm bit cao mới khi cần).

Vì thế chi phí thực:

$$
c_i=t+1.
$$

### 7.2. Chọn thế năng là số bit 1

Đặt:

$$
\Phi(D)=\text{số lượng bit 1 trong bộ đếm}.
$$

Thế năng ban đầu bằng 0 và luôn không âm. Khi tăng:

- `t` bit 1 bị xóa làm thế năng giảm `t`.
- Một bit 0 trở thành 1 làm thế năng tăng `1`.

Do đó:

$$
\Delta\Phi=1-t.
$$

Chi phí khấu hao của mỗi lần tăng:

$$
\hat c_i=(t+1)+(1-t)=2.
$$

**Kết luận:** mọi lần tăng có **chi phí khấu hao đúng 2 đơn vị** trong mô hình đếm bit lật, dù một lần tăng riêng lẻ có thể lật rất nhiều bit.

| Thay đổi | Bit lật, `c_i` | `\Phi` trước → sau | `\Delta\Phi` | `\hat c_i` |
| --- | ---: | --- | ---: | ---: |
| `0 → 1` | 1 | `0 → 1` | +1 | 2 |
| `1 → 2` | 2 | `1 → 1` | 0 | 2 |
| `3 → 4` | 3 | `2 → 1` | -1 | 2 |
| `7 → 8` | 4 | `3 → 1` | -2 | 2 |

Một chuỗi `m` lần tăng từ 0 có tổng số bit lật **không quá `2m`**, vì `\Phi(D_m)\ge0`.

### 7.3. Bằng chứng khác bằng tổng số lần lật

Trong `m` lần tăng, bit thấp nhất có thể lật ở mọi lần; bit kế tiếp lật tối đa khoảng mỗi hai lần; bit thứ ba tối đa mỗi bốn lần. Do đó:

$$
\text{tổng số bit lật}
\le m+\left\lfloor\frac m2\right\rfloor+
\left\lfloor\frac m4\right\rfloor+\cdots
<2m.
$$

Đây là **phương pháp tổng cộng** cho cùng kết luận khấu hao `O(1)` trên mỗi lần tăng. Hai cách chứng minh khác nhau nhưng cùng giải thích vì sao **những lần lật nhiều bit xuất hiện thưa**.

### 7.4. Mã minh họa đếm bit lật

```python
def chi_phi_tang_nhi_phan(steps: int) -> list[int]:
    if type(steps) is not int or steps < 0:
        raise ValueError("steps phải là số nguyên không âm")

    value = 0
    costs = []
    for _ in range(steps):
        before = value
        value += 1
        # XOR có bit 1 ở đúng những vị trí đã thay đổi.
        flips = (before ^ value).bit_count()
        costs.append(flips)
    return costs


print(chi_phi_tang_nhi_phan(8))
# [1, 2, 1, 3, 1, 2, 1, 4]
```

Mã đếm số bit đổi giá trị để kiểm tra ví dụ; **không đo thời gian CPU** của phép XOR hay `bit_count`, vì chúng cũng có chi phí phụ thuộc biểu diễn số nguyên ở mức hiện thực.

## 8. Thế năng cho chính mảng động tăng gấp đôi

Ta cũng có thể dùng phương pháp thế năng để phân tích mảng động phần 4, thay vì dựa vào tổng hình học hoặc tín dụng.

Gọi:

- `s` là số phần tử đang có.
- `c` là dung lượng hiện tại.
- Mảng bắt đầu với `s=0`, `c=1`, **chỉ thêm** và **chỉ tăng gấp đôi khi đầy**, không thực hiện xóa/thu nhỏ.

Chọn:

$$
\Phi(D)=\max(0,2s-c).
$$

Hàm này luôn không âm và ban đầu `\Phi(D_0)=0`.

### 8.1. Không cần tăng dung lượng

Nếu `s<c`, thêm một phần tử có chi phí thực `1`. Dung lượng `c` không đổi, số phần tử tăng từ `s` lên `s+1`, nên thế năng tăng **không quá 2**:

$$
\Delta\Phi
=\max(0,2(s+1)-c)-\max(0,2s-c)
\le2.
$$

Vì thế `\hat c_i\le1+2=3`.

### 8.2. Phải tăng gấp đôi

Khi mảng đầy, `s=c=k`. Thao tác sao chép `k` phần tử, ghi thêm một phần tử, nên `c_i=k+1`.

Trước khi thêm:

$$
\Phi_{\text{trước}}=\max(0,2k-k)=k.
$$

Sau khi tăng dung lượng `k\to2k` và thêm phần tử, số phần tử mới là `k+1`:

$$
\Phi_{\text{sau}}
=\max(0,2(k+1)-2k)=2.
$$

Do đó:

$$
\hat c_i=(k+1)+(2-k)=3.
$$

**Cả hai trường hợp đều có chi phí khấu hao không quá 3**. Suy ra `m` lần thêm từ trạng thái ban đầu tốn không quá `3m` đơn vị thực trong mô hình, đúng với kết luận từ phương pháp tổng cộng và kế toán.

Hàm thế năng ở ví dụ này được thiết kế **riêng** cho chính sách tăng gấp đôi mà **không xóa phần tử**. Nếu thay chính sách cấp phát hoặc thêm thao tác thu nhỏ, không được giữ nguyên hàm và mặc nhiên tuyên bố cận cũ vẫn đúng.

## 9. Ví dụ ngăn xếp với `MULTIPOP`

Xét một ngăn xếp ban đầu rỗng, hỗ trợ:

- `PUSH(x)`: đẩy một phần tử, chi phí 1 đơn vị.
- `POP()`: lấy phần tử trên cùng khi ngăn xếp không rỗng, chi phí 1 đơn vị.
- `MULTIPOP(k)`: lấy tối đa `k` phần tử từ đỉnh, chi phí bằng **số phần tử thực sự lấy ra**.

Một lời gọi `MULTIPOP(k)` có thể xóa rất nhiều phần tử, nên chi phí tệ nhất của lời gọi đó có thể là `O(n)` với `n` là kích thước ngăn xếp hiện tại.

### 9.1. Tổng cộng trên mọi chuỗi thao tác

Tính từ **ngăn xếp rỗng**, mỗi phần tử chỉ được:

1. Đẩy vào **một lần**.
2. Lấy ra **tối đa một lần** trước khi không còn nằm trong ngăn xếp.

Nếu chuỗi có `m` lời gọi hợp lệ, đặt `p` là số lời gọi `PUSH`. Tổng số lần lấy phần tử ra — qua `POP` và `MULTIPOP` — không thể vượt `p`.

Vậy:

$$
\text{tổng chi phí}\le
\underbrace{p}_{\text{đẩy}}+
\underbrace{p}_{\text{lấy ra}}
\le2m.
$$

Suy ra chi phí khấu hao **`O(1)` cho mỗi lời gọi** trong mô hình này, dù một lời gọi `MULTIPOP` riêng lẻ có thể là `\Theta(n)`.

### 9.2. Chứng minh bằng tín dụng

Có thể thu **2 đơn vị** cho mỗi `PUSH`:

- 1 đơn vị trả thao tác đẩy.
- 1 đơn vị được gắn như tín dụng lên phần tử vừa đẩy.

Khi một phần tử bị `POP` hoặc `MULTIPOP` lấy ra, dùng tín dụng đã gắn với **chính phần tử đó** để trả công việc. Vì mỗi phần tử được lấy ra nhiều nhất một lần, không có khoản nào cần trả hai lần.

**Lưu ý:** phân tích này chưa tính một khoản kiểm tra điều kiện hằng số cho mỗi lời gọi. Nếu mỗi lời gọi tốn thêm `O(1)` phí điều phối, tổng vẫn là `O(m)`; chỉ thay đổi hằng số trong cận.

### 9.3. Vì sao ví dụ này quan trọng?

Nó cho thấy **một thao tác tốn nhiều công việc không nhất thiết phá vỡ bảo đảm khấu hao**, nếu công việc đó chỉ xử lý những đối tượng được tạo ra bởi các thao tác trước và **không thể bị xử lý đắt lặp đi lặp lại vô hạn**.

## 10. Hàng đợi bằng hai ngăn xếp: một lần lấy có thể đắt

Ta có thể tạo hàng đợi **FIFO** (*vào trước, ra trước*) bằng hai ngăn xếp **LIFO** (*vào sau, ra trước*):

- `in_stack` chứa các phần tử mới thêm.
- `out_stack` chứa các phần tử sẵn sàng được lấy ra theo thứ tự FIFO.
- Khi cần `dequeue` mà `out_stack` rỗng, chuyển tất cả phần tử từ `in_stack` sang `out_stack` bằng các thao tác `pop` rồi `push`. Quá trình đảo thứ tự làm phần tử vào sớm nhất nằm trên đỉnh `out_stack`.

```mermaid
flowchart TD
    A["enqueue(x)"] --> B["Đẩy x vào in_stack"]
    C["dequeue()"] --> D{"out_stack có phần tử?"}
    D -- "Có" --> E["Pop từ out_stack"]
    D -- "Không" --> F["Chuyển toàn bộ in_stack sang out_stack"]
    F --> G{"out_stack còn rỗng?"}
    G -- "Không" --> E
    G -- "Có" --> H["Báo hàng đợi rỗng"]
```

### 10.1. Cài đặt Python

```python
class HangDoiHaiStack:
    def __init__(self) -> None:
        self.in_stack: list[int] = []
        self.out_stack: list[int] = []

    def enqueue(self, x: int) -> None:
        self.in_stack.append(x)

    def dequeue(self) -> int:
        if not self.out_stack:
            while self.in_stack:
                self.out_stack.append(self.in_stack.pop())
        if not self.out_stack:
            raise IndexError("Không thể lấy từ hàng đợi rỗng")
        return self.out_stack.pop()


q = HangDoiHaiStack()
q.enqueue(10)
q.enqueue(20)
q.enqueue(30)
print(q.dequeue())  # 10
q.enqueue(40)
print(q.dequeue())  # 20
print(q.dequeue())  # 30
print(q.dequeue())  # 40
```

### 10.2. Phân tích bằng tổng cộng

Mỗi phần tử có vòng đời tối đa:

1. Được đẩy vào `in_stack` **một lần**.
2. Được lấy ra khỏi `in_stack` **một lần**.
3. Được đẩy vào `out_stack` **một lần**.
4. Được lấy ra khỏi `out_stack` **một lần**.

Trong mô hình tính mỗi thao tác stack bằng 1 đơn vị, mỗi phần tử gây tối đa **4 thao tác stack** trên toàn bộ vòng đời. Vì thế một chuỗi `m` thao tác hàng đợi hợp lệ có tổng chi phí `O(m)` (kể cả phí kiểm tra hằng số mỗi lời gọi).

Một `dequeue` phải chuyển `k` phần tử có thể tốn `2k+1` thao tác stack, tức **`O(k)` tệ nhất cho một lời gọi**. Nhưng phần tử đã chuyển sang `out_stack` sẽ **không bị chuyển ngược về `in_stack`**, nên tổng số lần chuyển trong cả chuỗi vẫn bị chặn tuyến tính.

### 10.3. Phân tích bằng hàm thế năng

Đặt:

$$
\Phi(D)=2\cdot|\texttt{in\_stack}|.
$$

Thế năng ban đầu bằng 0 và luôn không âm.

| Thao tác | Chi phí thực | Độ biến thiên thế năng | Chi phí khấu hao |
| --- | --- | --- | --- |
| `enqueue` | 1 lần `push` | `+2` | `3` |
| `dequeue` khi `out_stack` không rỗng | 1 lần `pop` | 0 | `1` |
| `dequeue` khi phải chuyển `k` phần tử | `2k+1` thao tác stack | `-2k` | `1` |

Do đó mọi lời gọi thành công có **chi phí khấu hao không quá một hằng số**. Đây là một ví dụ rất rõ: **phần lớn công việc chuyển phần tử đã được trả trước bằng thế năng tích lũy khi thêm vào hàng đợi**.

Phân tích giả định các thao tác stack cơ bản có chi phí `O(1)` theo mô hình phù hợp. Với `list` trong Python, `append` cũng có thể dùng kỹ thuật cấp phát mảng động; khi muốn phân tích từ cấp độ phần cứng tới chương trình, phải xét thêm chính sách cấp phát của cấu trúc nền tảng thay vì coi kết quả mô hình là thời gian tuyệt đối.

## 11. Phân tích trung bình theo xác suất: ví dụ tìm kiếm tuyến tính

Để thấy rõ **average-case** là một câu hỏi khác, xét thuật toán tìm kiếm tuyến tính trên danh sách `n\ge1` phần tử. Nó so sánh `x` lần lượt với các phần tử từ đầu đến khi thấy khớp hoặc duyệt hết.

Giả sử **chắc chắn tìm thấy**, có đúng một vị trí chứa `x`, và vị trí ấy được chọn **đồng xác suất** từ `0` đến `n-1`.

- Nếu `x` ở chỉ số `0`, cần `1` phép so sánh.
- Nếu ở chỉ số `1`, cần `2` phép so sánh.
- Nếu ở chỉ số `n-1`, cần `n` phép so sánh.

Đặt `C` là số phép so sánh. Chi phí kỳ vọng:

$$
\begin{aligned}
\mathbb{E}[C\mid\text{tìm thấy}]
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac{n+1}{2}.
\end{aligned}
$$

Vậy trong **mô hình xác suất vừa nêu**, số phép so sánh trung bình là `(n+1)/2=\Theta(n)`. Nhưng vẫn tồn tại trường hợp cần **`n` phép so sánh**; nếu `x` không xuất hiện thì cũng phải so sánh cả `n` phần tử.

### 11.1. Nếu có xác suất không tìm thấy

Giả sử thêm:

- Xác suất truy vấn **tìm thấy** là `p`.
- Khi tìm thấy, vị trí khớp duy nhất **phân bố đều** như trên.
- Khi không tìm thấy, thuật toán dùng đúng `n` phép so sánh.

Khi đó:

$$
\mathbb{E}[C]
=p\cdot\frac{n+1}{2}+(1-p)\cdot n.
$$

Thay đổi `p` hoặc phân phối vị trí khớp sẽ thay đổi kỳ vọng. Ví dụ các truy vấn thường tìm phần tử đầu tiên sẽ có chi phí kỳ vọng khác với truy vấn thường tìm phần tử cuối, dù **thuật toán tìm kiếm không hề thay đổi**.

### 11.2. Đặt cạnh nhau hai loại phát biểu

| Mảng động tăng gấp đôi | Tìm kiếm tuyến tính |
| --- | --- |
| «Với **mọi** chuỗi `m` lần thêm từ trạng thái chuẩn, tổng chi phí `O(m)`.» | «Theo **phân phối vị trí khớp đã giả định**, số phép so sánh kỳ vọng là `(n+1)/2`.» |
| Không cần xác suất. | Phải nêu mô hình xác suất. |
| Có thể có một lần thêm rất đắt. | Có thể có một truy vấn tốn `n` phép so sánh. |
| Cận nói về **tổng chi phí qua một chuỗi thao tác**. | Cận nói về **kỳ vọng trên đầu vào/trường hợp**. |

**Cẩn thận:** cả hai nơi đều có từ «trung bình» nhưng **không cùng lượng từ**. Chi phí khấu hao là cách phân bổ cận tổng được chứng minh cho mọi chuỗi; trường hợp trung bình là kỳ vọng phụ thuộc một phân phối xác suất.

## 12. Ba phương pháp khấu hao có cùng mục tiêu

Một bài toán khấu hao có thể được chứng minh bằng nhiều phương pháp:

| Phương pháp | Ý tưởng chứng minh | Khi nào dễ dùng |
| --- | --- | --- |
| **Tổng cộng** (*aggregate*) | Cộng trực tiếp toàn bộ công việc trong một chuỗi `m` thao tác | Khi đếm được số lần tái cấp phát, lật bit, đẩy/lấy phần tử |
| **Kế toán** (*accounting*) | Thu một khoản trên mỗi thao tác, để dành tín dụng cho việc đắt về sau | Khi có thể gắn tín dụng cho phần tử hoặc lần thao tác |
| **Thế năng** (*potential*) | Gán thế năng cho trạng thái; biến thiên thế năng bù chi phí đắt | Khi trạng thái có một đại lượng tổng quát dễ đo |

Với mảng động:

- Tổng cộng: số lần sao chép tạo cấp số nhân, tổng nhỏ hơn `2m`.
- Kế toán: thu 3 đơn vị mỗi `append`, tích lũy phần dư cho lần sao chép.
- Thế năng: `\Phi(D)=\max(0,2s-c)`, mỗi `append` có `\hat c_i\le3`.

Với bộ đếm nhị phân:

- Tổng cộng: bit thứ `j` lật thưa dần theo tần suất cấp số nhân.
- Thế năng: số bit 1 đang có, mỗi lần tăng có `\hat c_i=2`.

Với hàng đợi hai stack:

- Tổng cộng: mỗi phần tử đi qua tối đa bốn thao tác stack.
- Thế năng: `2|in\_stack|` bù cho lần chuyển hàng loạt.

Một chứng minh tốt là chứng minh **dễ kiểm tra, giữ đúng điều kiện ban đầu và không che giấu chi phí**. Không bắt buộc mỗi bài toán phải sử dụng đủ cả ba phương pháp.

## 13. Khi phân tích khấu hao bị phá vỡ bởi chính sách cập nhật

Phân tích khấu hao **không nói rằng bất cứ cấu trúc dữ liệu có thao tác hiếm nhưng đắt nào cũng tự động đạt `O(1)`**. Cần chứng minh các thao tác đắt **không thể xảy ra quá thường xuyên so với công việc rẻ tạo ra chúng**.

### 13.1. Mảng tăng dung lượng mỗi lần đúng một ô

Giả sử mảng bắt đầu dung lượng 1. Khi đầy, thay vì tăng gấp đôi, ta **chỉ tăng dung lượng thêm 1**.

Để thêm lần thứ `i` (với `i\ge2`), mảng có thể phải sao chép `i-1` phần tử. Sau `m` lần thêm:

$$
\text{tổng bản sao}
=1+2+3+\cdots+(m-1)
=\frac{m(m-1)}2.
$$

Tổng chi phí là `\Theta(m^2)`; chi phí khấu hao **`\Theta(m)` mỗi lần thêm** nếu xét bình quân trên chuỗi `m` lần thêm. Không thể chỉ vì dùng tên «mảng động» mà gán kết luận `O(1)` khấu hao cho **mọi chính sách tăng dung lượng**.

### 13.2. Thu nhỏ quá sớm có thể gây *thrashing*

Giả sử chính sách:

- Khi đầy, tăng dung lượng **gấp đôi**.
- Khi xóa khiến số phần tử còn đúng **một nửa dung lượng**, lập tức thu nhỏ dung lượng về **một nửa**.

Nếu đang có `k+1` phần tử trong dung lượng `2k`:

1. Xóa một phần tử còn `k`, lập tức thu nhỏ từ `2k` về `k`, phải sao chép `k` phần tử.
2. Thêm một phần tử khi vùng dung lượng `k` đã đầy, phải tăng từ `k` lên `2k`, lại sao chép `k` phần tử.
3. Lặp lại hai thao tác ấy.

Mỗi cặp xóa–thêm chỉ thay đổi kích thước quanh `k` nhưng có thể buộc sao chép `\Theta(k)` phần tử **mỗi lần**. Đây là hiện tượng cấp phát qua lại (*thrashing*).

Một cách thiết kế thường gặp là **dùng ngưỡng thu nhỏ thấp hơn ngưỡng mở rộng**, chẳng hạn chỉ thu nhỏ khi số phần tử ở mức khoảng **một phần tư dung lượng**, để tạo khoảng đệm giữa hai lần cấp phát. Nhưng muốn khẳng định cận khấu hao cho một chính sách cụ thể, vẫn cần chứng minh với cả **thao tác thêm lẫn xóa**, hàm thế năng hoặc tín dụng phù hợp.

### 13.3. Chi phí bên ngoài cấu trúc

Ngay cả khi số phép sao chép là `O(m)`, thời gian thật có thể chịu thêm:

- Chi phí xin cấp phát và giải phóng vùng nhớ.
- Sự khác biệt giữa sao chép byte và sao chép đối tượng phức tạp.
- Cache CPU, truy cập bộ nhớ không liên tục hoặc lỗi trang.
- Độ trễ tạm dừng do bộ gom rác hoặc các thao tác đồng bộ.
- Khối lượng công việc khác trên máy.

**Kết quả khấu hao là phát biểu trong mô hình chi phí đã định nghĩa**, không phải cam kết rằng không có lần thao tác nào gây trễ cao. Với hệ thống có hạn phản hồi cứng (*hard real-time*), cận tệ nhất **cho từng thao tác** có thể quan trọng hơn cận khấu hao.

## 14. Khấu hao không thay thế đo lường và kiểm thử

Để đánh giá một hiện thực thực tế, cần kết hợp **chứng minh lý thuyết** với **đo thực nghiệm**.

### 14.1. Đo gì?

| Đại lượng | Trả lời điều gì? | Giới hạn |
| --- | --- | --- |
| Tổng số thao tác/copies | Tổng công việc theo mô hình lý thuyết | Không phản ánh trực tiếp mili giây |
| Thời gian toàn chuỗi | Tổng công việc trên thiết bị thật | Có thể che mất lần thao tác chậm bất thường |
| Độ trễ từng thao tác | Lần nào gây dừng lâu? | Bị ảnh hưởng môi trường và nhiễu đo |
| Phân vị độ trễ (p95, p99) | Một phần lớn thao tác phản hồi ở mức nào? | Phụ thuộc tập mẫu và quy tắc đo |
| Bộ nhớ đỉnh và dung lượng dự trữ | Đổi bộ nhớ lấy tốc độ ra sao? | Chính sách cấp phát khác nhau giữa hiện thực |

Một mảng động có `O(1)` khấu hao cho `append` vẫn có những lần thêm buộc di chuyển lượng dữ liệu lớn. Nếu ứng dụng cần mọi thao tác kết thúc dưới một ngưỡng thời gian nghiêm ngặt, chỉ dựa vào chứng minh khấu hao là **không đủ**.

### 14.2. Bài thực hành đo chi phí mô hình

Dùng hàm `chi_phi_them_mang_dong` ở phần 4:

```python
for m in (1, 2, 3, 5, 9, 17, 33):
    costs = chi_phi_them_mang_dong(m)
    total = sum(costs)
    mean_observed = total / m
    print(m, total, mean_observed, max(costs))
```

Hãy quan sát:

- Tổng chi phí tăng theo số lần thêm như thế nào?
- Vì sao `max(costs)` tăng khi chạm lần mở rộng, trong khi `total/m` vẫn bị chặn?
- Những `m` ngay sau khi tăng dung lượng có trung bình quan sát cao hơn hay thấp hơn các `m` gần trước lần tăng dung lượng?

**Lưu ý:** mô phỏng giúp hình dung số lần sao chép; nó không tự chứng minh cận tổng. Không nên lấy kết quả vài thí nghiệm làm cơ sở duy nhất để kết luận `O(1)` khấu hao.

### 14.3. Không suy ra tính đúng từ độ nhanh

Chương trình có thể chạy rất nhanh nhưng **trả sai kết quả**. Phân tích chi phí phải đặt sau hoặc đi cùng:

1. Đặc tả đầu vào/đầu ra và trường hợp biên.
2. Chứng minh hoặc kiểm tra tính đúng đắn.
3. Mô hình chi phí phù hợp.
4. Đánh giá chi phí tệ nhất, khấu hao hoặc kỳ vọng tùy mục tiêu.
5. Đo lường trên môi trường đích.

Với cấu trúc dữ liệu có trạng thái thay đổi, cần kiểm tra cả **chuỗi thao tác** thay vì chỉ từng lời gọi cô lập; một lỗi trong lần thu nhỏ hoặc chuyển stack có thể chỉ lộ ra sau nhiều thao tác đan xen.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Phát biểu đúng hơn |
| --- | --- | --- |
| «`O(1)` khấu hao nghĩa là mọi thao tác đều `O(1)`» | Một lần cấp phát lại có thể sao chép `k` phần tử | Cận `O(1)` áp dụng sau khi phân bổ tổng chi phí trên chuỗi |
| «Khấu hao là trung bình theo xác suất» | Không cần chọn phân phối đầu vào | Phải chứng minh cận cho mọi chuỗi hợp lệ |
| «Chi phí trung bình chỉ là tổng chia số thao tác» | Trung bình thực nghiệm không phải kỳ vọng trên phân phối | Phân biệt *trung bình quan sát* với *average-case* |
| «Một lần thao tác đắt làm hỏng bảo đảm khấu hao» | Vấn đề là tổng số lần và chi phí các thao tác đắt | Xét tổng chi phí của cả chuỗi |
| «Tăng dung lượng thế nào cũng có `O(1)` khấu hao» | Tăng một ô mỗi lần gây `\Theta(m^2)` tổng chi phí | Phụ thuộc chính sách tăng và mô hình sao chép |
| «Cache luôn khiến thuật toán nhanh hơn» | Quản lý cache tốn tài nguyên; có thể ít trạng thái lặp | Phân tích số lần tái sử dụng và chi phí bộ nhớ |
| «Hàm thế năng chỉ cần trông hợp lý» | Phải kiểm tra điều kiện ban đầu, không âm và mọi loại thao tác | Chứng minh biến thiên thế năng cho từng trường hợp |
| «`O(1)` khấu hao bảo đảm không có độ trễ cao» | Thao tác riêng có thể chậm | Với hạn cứng, xem xét cận tệ nhất từng thao tác |
| «Một thử nghiệm nhanh chứng minh cận tiệm cận» | Thử nghiệm chỉ khảo sát các kích thước và môi trường đã đo | Kết hợp phép đếm, chứng minh và đo thực nghiệm |
| «Khấu hao và kế toán tài chính là một» | Đây là thuật ngữ phân tích thuật toán | Hiểu là phân bổ chi phí tính toán qua một chuỗi |

## 16. Bài tập tự luyện có gợi ý

### Bài 1 — Đếm chi phí mảng động

Mảng bắt đầu rỗng với dung lượng 1, tăng gấp đôi khi đầy. Mỗi phần tử sao chép tốn 1 đơn vị, ghi phần tử mới tốn 1 đơn vị. Hãy tính chi phí của **5 lần thêm**.

**Đáp án đối chiếu:** chi phí lần lượt `[1,2,3,1,5]`; tổng `12`. Hai lần mở rộng sao chép 1 và 2 phần tử trước khi mở rộng lần tiếp theo sao chép 4 phần tử ở lần thêm thứ 5; tổng bản sao `1+2+4=7`, cộng 5 lần ghi mới được `12`.

### Bài 2 — Chứng minh tổng cộng

Với `m` lần thêm và dung lượng tăng gấp đôi, vì sao tổng số bản sao nhỏ hơn `2m`? Sử dụng tổng cấp số nhân.

**Gợi ý:** kích thước các lần sao chép là `1,2,4,\ldots,k` với `k<m`. Tổng bằng `2k-1<2m`; thêm `m` lần ghi mới cho tổng chi phí nhỏ hơn `3m`.

### Bài 3 — Tạo bảng tín dụng

Thu `3` đơn vị phí khấu hao cho mỗi lần thêm mảng. Bắt đầu số dư 0. Với dãy chi phí `[1,2,3,1,5,1,1,1,9]`, tính số dư sau từng lần.

**Đáp án:** `[2,3,3,5,3,5,7,9,3]`. Không có tiền tố nào có số dư âm; tổng phí 27, chi phí thực 24, còn 3.

### Bài 4 — Thế năng bộ đếm nhị phân

Một bộ đếm đang có giá trị `15` (nhị phân `1111`), sau đó tăng lên `16`. Chi phí thực theo số bit lật là bao nhiêu? Nếu thế năng là **số bit 1**, hãy tính chi phí khấu hao.

**Đáp án:** phải lật 5 bit (bốn bit `1` thành `0` và một bit cao mới thành `1`), nên `c_i=5`. Thế năng từ 4 xuống 1, `\Delta\Phi=-3`; chi phí khấu hao `5-3=2`.

### Bài 5 — Khấu hao hay average-case?

Phân loại các phát biểu:

1. «Với mọi chuỗi `m` lần thêm mảng, tổng số phép ghi/sao chép nhỏ hơn `3m`».
2. «Giả sử vị trí tìm thấy phân bố đều, tìm kiếm tuyến tính dùng trung bình `(n+1)/2` phép so sánh».
3. «Một lần mở rộng mảng có thể sao chép `n` phần tử».

**Đáp án:** (1) **cận khấu hao/tổng chuỗi**; (2) **trường hợp trung bình theo mô hình xác suất**; (3) **tệ nhất của một thao tác**.

### Bài 6 — Phân tích `MULTIPOP`

Bắt đầu với ngăn xếp rỗng. Sau 100 lời gọi `PUSH`, thực hiện `MULTIPOP(100)`. Lời gọi cuối có chi phí bao nhiêu theo số phần tử lấy ra? Tổng cả chuỗi là bao nhiêu? Chi phí khấu hao bình quân trên 101 lời gọi có bị tăng theo 100 không?

**Đáp án:** `MULTIPOP` lấy 100 phần tử, chi phí 100; tổng chi phí `100+100=200`; bình quân `200/101<2`, phù hợp với cận tổng tuyến tính. Một thao tác cuối vẫn đắt.

### Bài 7 — Hàng đợi hai ngăn xếp

Thực hiện `enqueue(1)`, `enqueue(2)`, `enqueue(3)`, `dequeue()`, `enqueue(4)`, `dequeue()`. Hãy lần vết `in_stack`, `out_stack` và những phần tử trả ra.

**Gợi ý:** lần `dequeue` đầu chuyển ba phần tử sang `out_stack`, rồi trả `1`; lần tiếp theo lấy `2` ngay từ `out_stack`, không chuyển phần tử `4` vẫn nằm trong `in_stack`. Hai lần trả là **1, 2**, đúng FIFO.

### Bài 8 — Hỏng bảo đảm khi tăng một ô

Nếu mỗi lần mảng đầy chỉ tăng dung lượng thêm 1 và phải sao chép tất cả `k` phần tử đang có, hãy tính tổng số bản sao trong `m` lần thêm.

**Đáp án:** `1+2+\cdots+(m-1)=m(m-1)/2=\Theta(m^2)`. Vì thế chi phí khấu hao bình quân trên `m` lần thêm là `\Theta(m)` trong mô hình này, không phải `O(1)`.

### Bài 9 — Thu nhỏ quá sớm

Mảng có dung lượng `2k` và `k+1` phần tử. Chính sách thu nhỏ khi còn đúng một nửa dung lượng. Lần lượt xóa một phần tử rồi thêm một phần tử, lặp lại. Hãy chỉ ra những lần sao chép xảy ra.

**Gợi ý:** xóa còn `k` làm co về dung lượng `k` và sao chép `k` phần tử; thêm vào mảng đầy `k` làm tăng về `2k` và lại sao chép `k` phần tử. Lặp lại có thể khiến cặp thao tác nào cũng đắt; cần thiết kế ngưỡng thu nhỏ khác hoặc chứng minh cận với chính sách mới.

### Bài 10 — Chọn cận cho hệ thống thực

Một dịch vụ phải trả lời **mọi yêu cầu trong dưới một ngưỡng thời gian cứng**, kể cả khi danh sách nội bộ vừa đầy. Cận `O(1)` khấu hao của `append` có đủ để cam kết điều đó không?

**Gợi ý:** không. Khấu hao bảo đảm **tổng chi phí**, không chặn độ trễ của từng lần cấp phát lại. Cần cận tệ nhất cho thao tác, chiến lược cấp phát phù hợp, kiểm soát bộ nhớ và đo/kiểm thử trên thiết bị đích.

## 17. Bảng kiểm khi phân tích chi phí khấu hao

1. **Mô hình chi phí:** đang đếm phần tử sao chép, bit lật, phép toán stack hay thời gian thật?
2. **Trạng thái ban đầu:** cấu trúc rỗng hay đã có dữ liệu; thế năng/tín dụng ban đầu là bao nhiêu?
3. **Tập thao tác:** chứng minh áp dụng cho thêm, xóa, tìm, chuyển trạng thái hay toàn bộ tổ hợp thao tác nào?
4. **Chi phí tệ nhất riêng lẻ:** thao tác nào có thể đắt, và đắt đến mức nào?
5. **Tổng chi phí:** có thể đếm số lần việc đắt xảy ra hoặc số lần mỗi phần tử bị xử lý không?
6. **Phương pháp chứng minh:** tổng cộng, tín dụng hay thế năng phù hợp hơn?
7. **Tính hợp lệ:** nếu dùng tín dụng, số dư có không âm trên mọi tiền tố không; nếu dùng thế năng, có điều kiện đủ để chặn tổng không?
8. **Phân phối xác suất:** nếu nói «trung bình», đã nêu rõ là kỳ vọng trên phân phối hay trung bình quan sát một chuỗi chưa?
9. **Chính sách cập nhật:** việc đổi quy tắc tăng/giảm dung lượng hoặc cho phép thêm loại thao tác có phá vỡ chứng minh không?
10. **Yêu cầu sản phẩm:** hệ thống cần tối ưu tổng thông lượng, chi phí dài hạn hay giới hạn độ trễ tệ nhất của từng lời gọi?

**Ghi nhớ:** **phân tích khấu hao** là chứng minh một **cận tổng chi phí trên mọi chuỗi thao tác hợp lệ**, rồi phân bổ cận ấy cho các thao tác; nó **không cần phân phối xác suất** và **không bảo đảm từng thao tác đều rẻ**. **Phân tích trường hợp trung bình** là kỳ vọng của chi phí theo **một phân phối đã nêu**. Ba phương pháp tổng cộng, kế toán và thế năng giúp giải thích vì sao những thao tác đắt xảy ra thưa hoặc đã được «trả trước» có thể tạo ra chi phí khấu hao thấp, nhưng mọi kết luận đều phải gắn với **mô hình chi phí, trạng thái ban đầu và chính sách thao tác** cụ thể.
