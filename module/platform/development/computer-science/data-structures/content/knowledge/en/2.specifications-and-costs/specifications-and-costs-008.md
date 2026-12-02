# Phân tích khấu hao và sự khác biệt với lấy trung bình trên dữ liệu ngẫu nhiên

Một thao tác có lúc mất rất ít thời gian, có lúc lại phải làm nhiều việc. Ví dụ, thêm phần tử vào cuối **mảng động** thường chỉ cần một lần ghi, nhưng khi mảng đầy, chương trình phải cấp phát vùng nhớ lớn hơn và sao chép toàn bộ phần tử cũ. Vậy thao tác thêm cuối có độ phức tạp `O(1)` hay `O(n)`? Cả hai phát biểu có thể đúng, **nếu nói rõ đang phân tích một thao tác đơn lẻ hay cả chuỗi thao tác**.

Bài học thuộc chương **Đặc tả và chi phí** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Khi học về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, ngoài bất biến và chi phí bộ nhớ, ta cần nhận diện đúng **chi phí khấu hao** (*amortized cost*) và phân biệt nó với **chi phí trung bình trên dữ liệu ngẫu nhiên** (*average-case/expected cost*). Hai kiểu phân tích có thể cùng cho kết quả `O(1)` nhưng dựa trên những bảo đảm hoàn toàn khác nhau.

## 1. Ba câu hỏi khác nhau về chi phí

Giả sử có cấu trúc dữ liệu với trạng thái thay đổi sau mỗi thao tác. Gọi `c_i` là **chi phí thực tế** của thao tác thứ `i` theo một mô hình chi phí đã chọn, ví dụ số phép gán, số phần tử được sao chép hoặc số bước xử lý cơ bản.

| Cách nhìn | Câu hỏi cần trả lời | Giả định quan trọng |
| --- | --- | --- |
| **Trường hợp xấu nhất của một thao tác** (*worst-case per operation*) | Một thao tác có thể đắt đến đâu tại trạng thái hiện tại? | Xét trạng thái/đầu vào bất lợi nhất được phép |
| **Phân tích khấu hao** (*amortized analysis*) | Tổng chi phí của **mọi chuỗi hợp lệ** gồm `m` thao tác được chặn bởi bao nhiêu? | Không cần giả định dữ liệu đầu vào ngẫu nhiên; có thể có thao tác riêng lẻ rất đắt |
| **Phân tích trung bình/kỳ vọng** (*average-case/expected analysis*) | Chi phí kỳ vọng là bao nhiêu khi đầu vào hoặc lựa chọn thuật toán tuân theo một phân phối xác suất? | Phải chỉ rõ nguồn ngẫu nhiên và phân phối xác suất |

Ví dụ với mảng động tăng gấp đôi dung lượng khi đầy:

- **Một lần `append` đắt nhất:** nếu mảng đang chứa `n` phần tử và vừa đầy, sao chép `n` phần tử rồi thêm một phần tử mới tốn `O(n)`.
- **Một chuỗi chỉ gồm `m` lần `append`, bắt đầu từ mảng rỗng:** tổng công việc là `O(m)`; do đó chi phí khấu hao mỗi lần thêm là `O(1)`.
- **Không cần tung đồng xu hay chọn dữ liệu ngẫu nhiên** để có bảo đảm khấu hao trên. Cho dù người dùng luôn thêm cùng một giá trị, tổng số lần sao chép vẫn bị chặn bởi tốc độ tăng dung lượng.

Điểm mấu chốt: **khấu hao là bảo đảm về tổng chi phí của chuỗi thao tác**, còn **trung bình là kỳ vọng trên một mô hình xác suất**. Từ “trung bình” trong tiếng Việt đôi khi được dùng cho cả hai, nhưng trong phân tích thuật toán cần tách rõ.

## 2. Định nghĩa và mô hình toán học của chi phí khấu hao

Xét một cấu trúc dữ liệu bắt đầu từ trạng thái được quy định, chịu một chuỗi `m` thao tác hợp lệ:

```text
Trạng thái S₀ --op₁--> S₁ --op₂--> S₂ -- ... --opₘ--> Sₘ
                  c₁           c₂                 cₘ
```

Tổng chi phí thực tế là

\[
C(m) = \sum_{i=1}^{m} c_i.
\]

Nếu chứng minh được **với mọi chuỗi hợp lệ** có `m` thao tác rằng `C(m) \leq K m + B`, với các hằng số `K, B` độc lập với `m` (và trạng thái khởi đầu cố định), thì tổng chi phí là `O(m)` và chi phí khấu hao trên một thao tác là `O(1)`.

Nói chung, nếu `C(m) = O(m f(m))`, có thể nói chi phí khấu hao trung bình của chuỗi là `O(f(m))`. Trong các chứng minh tinh hơn, từng **loại thao tác** có thể được gán chi phí khấu hao khác nhau, và điều cần chứng minh là tổng các chi phí khấu hao **chặn trên** tổng chi phí thực tế.

**Điều không được suy ra:** `O(1)` khấu hao **không có nghĩa** mọi `c_i` đều là `O(1)`. Một thao tác cụ thể vẫn có thể mất `O(n)`, miễn các thao tác đắt không xảy ra quá thường xuyên trong cùng chuỗi.

### 2.1. Vì sao có thể “dàn đều” chi phí?

Một số thao tác làm nhiều việc để **chuẩn bị cho các thao tác tương lai**: tăng dung lượng mảng, tái phân bố bảng băm (*rehash*), tái tổ chức cấu trúc. Phân tích khấu hao xem xét khoản chi lớn đó cùng với các thao tác rẻ trước hoặc sau nó, thay vì áp mức chi lớn nhất cho tất cả thao tác.

Chẳng hạn một mảng có dung lượng `8` phải sao chép `8` phần tử khi tăng lên `16`. Nhưng để lại đầy từ `8` đến `16`, cần thêm nhiều phần tử nữa. Ta có thể dùng các thao tác thêm xen giữa để “trả trước” cho lần sao chép tiếp theo.

## 3. Ví dụ chuẩn: mảng động tăng gấp đôi dung lượng

Để phân tích minh bạch, thống nhất mô hình sau:

1. Ban đầu mảng rỗng, dung lượng `capacity = 1`.
2. Mỗi `append(x)` ghi `x` vào cuối và tăng `size`.
3. Nếu `size == capacity` trước khi thêm, cấp phát vùng mới có dung lượng gấp đôi và sao chép `size` phần tử cũ.
4. Chi phí **ghi phần tử mới** tính `1`; chi phí **sao chép mỗi phần tử cũ** tính `1`. Bỏ qua các khoản hằng số của quản lý bộ nhớ để tập trung vào tăng trưởng chi phí.

Giả mã:

```text
append(x):
    if size == capacity:
        new_storage = allocate(2 * capacity)
        for i = 0 ... size - 1:
            new_storage[i] = storage[i]
        storage = new_storage
        capacity = 2 * capacity

    storage[size] = x
    size = size + 1
```

**Bất biến:** sau mỗi thao tác, `0 <= size <= capacity`; các phần tử ở vị trí `0 ... size-1` vẫn giữ nguyên thứ tự. Chi phí của một `append` phụ thuộc mảng có đầy hay không:

\[
c_i = \begin{cases}
1, & \text{nếu không mở rộng;}\\
n+1, & \text{nếu phải sao chép }n\text{ phần tử.}
\end{cases}
\]

### 3.1. Quan sát năm lần thêm liên tiếp

| Lần thêm | `size` sau thêm | `capacity` sau thêm | Sao chép cũ | Chi phí thực tế `c_i` |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 0 | 1 |
| 2 | 2 | 2 | 1 | 2 |
| 3 | 3 | 4 | 2 | 3 |
| 4 | 4 | 4 | 0 | 1 |
| 5 | 5 | 8 | 4 | 5 |
| **Tổng** | | | **7** | **12** |

Các lần mở rộng có chi phí cao dần, nhưng giữa chúng có những lần thêm chỉ tốn `1`. Mở rộng lên `8` vị trí giúp những lần thêm tiếp theo không phải sao chép ngay.

### 3.2. Phương pháp 1: tổng hợp (*aggregate method*)

Với `m` lần thêm từ trạng thái rỗng:

- Có đúng `m` lần ghi phần tử mới.
- Việc sao chép chỉ xảy ra khi dung lượng cũ là `1, 2, 4, 8, ...`.
- Tổng số phần tử được sao chép qua **tất cả** lần mở rộng là tổng các lũy thừa của `2` nhỏ hơn `m`:

\[
1 + 2 + 4 + \cdots + 2^k < 2m.
\]

Do đó:

\[
C(m) = m + \underbrace{(1+2+4+\cdots+2^k)}_{\text{tổng số lần sao chép}} < 3m.
\]

Chi phí khấu hao trên mỗi lần thêm là `C(m)/m < 3 = O(1)`. Đây là kết luận **cho mọi dãy giá trị được thêm**, không phải một kỳ vọng xác suất.

> Lưu ý về phạm vi: chứng minh này áp dụng cho **chuỗi chỉ gồm các lần thêm cuối** với chính sách tăng gấp đôi như giả định. Nếu thay chính sách thành “mỗi lần đầy chỉ tăng dung lượng thêm `1`”, tổng sao chép có thể là `1 + 2 + ... + (m-1) = \Theta(m^2)`, khiến chi phí khấu hao mỗi lần thêm thành `\Theta(m)`.

### 3.3. Phương pháp 2: tính phí và tích lũy tín dụng (*accounting method*)

Ta **thu phí khấu hao giả định** `3` đơn vị cho mỗi `append`:

- Dùng `1` đơn vị để trả cho lần ghi phần tử mới.
- Giữ lại `2` đơn vị làm **tín dụng** chi trả cho lần mở rộng sau.

Trong giai đoạn từ lần thêm **kích hoạt mở rộng** dung lượng `C/2` lên `C` cho đến khi mảng đầy ở dung lượng `C` (tính cả lần thêm kích hoạt), có đúng `C/2` lần thêm. Các lần thêm này tích lũy `2 × (C/2) = C` đơn vị tín dụng, đủ sao chép `C` phần tử ở lần tăng lên `2C` tiếp theo. Lần mở rộng đầu tiên từ `1` lên `2` cũng được chi trả bằng tín dụng của lần thêm đầu.

Vì kho tín dụng không âm và tổng phí đã thu là `3m`, tổng chi phí thực tế của `m` lần thêm không vượt quá `3m` theo mô hình này. **Tín dụng là công cụ lập luận**, không phải vùng nhớ hoặc biến bắt buộc phải triển khai trong chương trình.

Phương pháp tính phí hữu ích khi có thể xác định thao tác nào tạo ra “khoản dự trữ” và thao tác nào được khoản dự trữ đó chi trả.

### 3.4. Phương pháp 3: hàm thế năng (*potential method*)

Hãy gán cho trạng thái sau thao tác thứ `i` một giá trị **thế năng** `\Phi_i \geq 0`, phản ánh lượng công việc đã trả trước hoặc còn dự trữ trong cấu trúc.

Định nghĩa chi phí khấu hao của thao tác `i`:

\[
\hat c_i = c_i + \Phi_i - \Phi_{i-1}.
\]

Cộng cho `m` thao tác, các số hạng thế năng triệt tiêu liên tiếp:

\[
\sum_{i=1}^{m}\hat c_i
= \sum_{i=1}^{m}c_i + \Phi_m - \Phi_0.
\]

Do đó nếu `\Phi_m \geq \Phi_0` thì:

\[
\sum_{i=1}^{m}c_i \leq \sum_{i=1}^{m}\hat c_i.
\]

**Đây là bất biến cần kiểm tra trong chứng minh:** hàm thế năng được chọn phải khiến tổng chi phí khấu hao chặn trên tổng chi phí thực tế của mọi chuỗi hợp lệ, đồng thời phải tính được dễ dàng mỗi khi cấu trúc thay đổi.

Với mảng động **chỉ thêm cuối**, ký hiệu `n` là số phần tử và `C` là dung lượng, chọn:

\[
\Phi(n,C) = \max(0,2n-C).
\]

Ban đầu `n=0, C=1` nên `\Phi_0=0`. Với cấu trúc có ít nhất một phần tử sau mỗi lần tăng gấp đôi, thế năng tăng khi mảng dần đầy và giảm khi mở rộng:

- **Không mở rộng:** chi phí thực tế `c_i=1`, thế năng tăng **không quá `2`**, nên `\hat c_i \leq 3`.
- **Phải mở rộng:** trước khi thêm `n=C`, thế năng bằng `C`. Sau khi sao chép và thêm, `n'=C+1`, `C'=2C`, thế năng bằng `2`. Chi phí thực tế `c_i=C+1`, vì vậy

\[
\hat c_i=(C+1)+(2-C)=3.
\]

Kiểm tra lại đúng năm lần thêm ở bảng trên:

| Lần thêm | `c_i` thực tế | `\Phi_i` sau thêm | `\hat c_i = c_i + \Phi_i - \Phi_{i-1}` |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 2 |
| 2 | 2 | 2 | 3 |
| 3 | 3 | 2 | 3 |
| 4 | 1 | 4 | 3 |
| 5 | 5 | 2 | 3 |
| **Tổng** | **12** | | **14** |

Vì `\Phi_5 - \Phi_0 = 2`, ta có `14 = 12 + 2`, phù hợp với đẳng thức tổng thế năng. Mỗi lần thêm có chi phí khấu hao **không quá `3`**, dù riêng lần thứ `5` mất `5` đơn vị thực tế.

Ba phương pháp **tổng hợp, tính phí, thế năng** đều phân tích cùng một chi phí tổng; chúng khác nhau ở cách tổ chức lời chứng minh, không tạo ra ba khái niệm độ phức tạp khác nhau.

## 4. Ví dụ thứ hai: bộ đếm nhị phân

Giả sử bộ đếm bắt đầu từ `0` và chỉ có thao tác `increment()`. Chi phí là số bit bị đổi trong một lần tăng.

```text
0000 → 0001     đổi 1 bit
0001 → 0010     đổi 2 bit
0010 → 0011     đổi 1 bit
0011 → 0100     đổi 3 bit
...
0111 → 1000     đổi 4 bit
```

Một lần tăng có thể đổi rất nhiều bit. Nhưng trong `m` lần tăng từ `0`:

- Bit thấp nhất đổi `m` lần.
- Bit tiếp theo đổi tối đa `\lfloor m/2 \rfloor` lần.
- Bit thứ `k` đổi tối đa `\lfloor m/2^k \rfloor` lần.

Tổng số bit đổi ít hơn:

\[
m + \frac m2 + \frac m4 + \cdots < 2m.
\]

Vậy mỗi lần tăng có chi phí khấu hao `O(1)`, dù một lần tăng cá biệt có thể phải đổi `O(\log m)` bit với một bộ đếm đủ chỗ.

Ta cũng có chứng minh thế năng ngắn: đặt `\Phi` bằng **số bit đang bằng `1`**. Khi tăng một bộ đếm với `t` bit `1` liên tiếp ở cuối, thao tác đổi `t+1` bit; `t` bit `1` chuyển thành `0`, một bit `0` chuyển thành `1`. Vì thế `\Delta\Phi = 1-t` và

\[
\hat c = (t+1) + (1-t) = 2.
\]

Thế năng không âm, ban đầu bằng `0`: tổng chi phí của `m` lần tăng không quá `2m`. Ví dụ này cho thấy sự rẻ đi trong phân tích khấu hao **xuất phát từ ràng buộc trạng thái**, không liên quan đến việc dữ liệu nhập vào có ngẫu nhiên hay không.

## 5. Ví dụ thứ ba: stack có thao tác xóa nhiều phần tử

Xét stack hỗ trợ:

- `push(x)`: thêm một phần tử, chi phí `O(1)`;
- `pop()`: lấy phần tử đỉnh nếu có, chi phí `O(1)`;
- `multiPop(k)`: lấy tối đa `k` phần tử ở đỉnh, chi phí tỷ lệ số phần tử thực sự được lấy.

Nếu stack có `n` phần tử, **một lần `multiPop(n)` mất `O(n)`**. Thế nhưng trong chuỗi `m` thao tác bắt đầu từ stack rỗng, mỗi phần tử phải được **push trước** và chỉ có thể bị lấy ra **một lần**. Tổng số phần tử lấy ra bởi mọi `pop` và `multiPop` không vượt quá tổng số phần tử được `push`, tức không vượt quá `m`.

Do đó tổng số lần thêm/lấy phần tử trong toàn bộ chuỗi là `O(m)`; chi phí khấu hao cho mỗi thao tác là `O(1)` nếu bỏ qua chi phí kiểm tra và quản lý hằng số của từng lời gọi. Đây là một ví dụ mà một thao tác có thể lớn ngay lúc chạy, nhưng **không thể lặp lại liên tục mà không có nhiều thao tác tạo dữ liệu trước đó**.

Nếu stack đặt trên mảng động, cần cộng thêm chi phí thay đổi dung lượng của mảng. Với chính sách cấp phát phù hợp, phần chi phí này cũng có thể được phân tích khấu hao.

## 6. Phân tích trung bình trên dữ liệu ngẫu nhiên là một bài toán khác

Trong **average-case analysis**, ta cần xác định tập đầu vào có thể xảy ra và xác suất của chúng. Gọi `X` là đầu vào ngẫu nhiên lấy từ phân phối `D_n` trên các đầu vào kích thước `n`, và `T(x)` là chi phí thuật toán khi xử lý đầu vào `x`. Khi đó:

\[
\mathbb{E}_{X\sim D_n}[T(X)] = \sum_x \Pr[X=x]T(x).
\]

Đây là **trung bình có trọng số xác suất**. Không thể tuyên bố `O(1)` trung bình hay `O(n\log n)` trung bình một cách đầy đủ nếu không biết “trung bình trên những đầu vào nào”.

### 6.1. Cùng thuật toán, phân phối đầu vào khác nhau

Ví dụ **quicksort chọn phần tử cuối làm chốt** trên `n` khóa phân biệt:

- Trên đầu vào đã tăng dần, mỗi lần chia có thể lệch hẳn một bên. Thời gian trở thành `\Theta(n^2)`.
- Nếu đầu vào là một **hoán vị đều ngẫu nhiên** của `n` khóa phân biệt, thứ tự chốt theo vị trí cuối có phân bố thuận lợi để đạt chi phí kỳ vọng `O(n\log n)`.

Phân phối ở đây là giả định về **đầu vào**. Khi dữ liệu thực tế luôn gần như đã sắp xếp, không thể lấy kết quả trung bình trên hoán vị đều ngẫu nhiên để khẳng định hiệu năng sẽ tương tự.

### 6.2. Thuật toán tự dùng ngẫu nhiên

Một dạng kỳ vọng khác xuất hiện khi thuật toán **tự chọn ngẫu nhiên**, ví dụ quicksort chọn chốt ngẫu nhiên. Với đầu vào `x` đã cố định và các quyết định ngẫu nhiên `R` của thuật toán, ta xét:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Với khóa phân biệt và lựa chọn chốt ngẫu nhiên độc lập đúng cách, quicksort có thời gian kỳ vọng `O(n\log n)` **cho từng đầu vào cố định**, mặc dù một lần chạy cá biệt vẫn có thể rơi vào `O(n^2)`.

Phân biệt chính xác ba phát biểu:

| Phát biểu | Lượng được phân tích | Có cần xác suất? | Có bảo đảm cho từng lần thực hiện? |
| --- | --- | --- | --- |
| `append` của mảng động tăng gấp đôi: **`O(1)` khấu hao** | Tổng phí của mọi chuỗi thêm, chia cho số thao tác | **Không** | Bảo đảm **tổng chuỗi**; từng lần thêm có thể `O(n)` |
| Quicksort chốt cuối: **`O(n log n)` trung bình** trên hoán vị đều | Kỳ vọng chi phí theo phân phối của đầu vào | **Có**, trên đầu vào | **Không**; dãy có thứ tự vẫn có thể `\Theta(n^2)` |
| Quicksort chốt ngẫu nhiên: **`O(n log n)` kỳ vọng** | Kỳ vọng chi phí theo lựa chọn ngẫu nhiên của thuật toán | **Có**, trong thuật toán | **Không**; còn có xác suất rơi vào đường chạy đắt |

**Kỳ vọng không đồng nghĩa với một giới hạn chắc chắn cho mọi mẫu ngẫu nhiên.** Muốn nói xác suất chạy vượt một ngưỡng là nhỏ, cần thêm một **giới hạn xác suất** (*high-probability bound*) và các giả định tương ứng. Phân tích khấu hao cũng không thay thế giới hạn cho từng thao tác khi hệ thống yêu cầu thời gian phản hồi tối đa nghiêm ngặt.

### 6.3. Có thể kết hợp khấu hao với kỳ vọng không?

**Có**, nhưng phải tách rõ hai lớp bảo đảm. Ví dụ với bảng băm (*hash table*) có cơ chế mở rộng và tái băm khi hệ số tải vượt ngưỡng:

1. **Lớp khấu hao do thay đổi dung lượng:** mỗi lần mở rộng phải chuyển nhiều mục sang bảng mới, nhưng nếu dung lượng tăng theo cấp số nhân thì tổng số mục được chuyển qua các lần mở rộng của `m` lần chèn, bắt đầu rỗng, là `O(m)` theo mô hình mỗi lần chuyển mục tốn hằng số.
2. **Lớp kỳ vọng do xung đột băm:** tra cứu/chèn trong các bucket có chi phí kỳ vọng `O(1)` **nếu** dùng mô hình hàm băm và kiểm soát hệ số tải thích hợp, cùng giả định tính hash cho mỗi khóa có chi phí hằng số.

Vì thế, phát biểu “chèn vào hash map có chi phí `O(1)` kỳ vọng khấu hao” có thể hợp lý **khi nêu đủ giả định**, nhưng không thể suy ra chi phí `O(1)` tồi nhất cho mọi khóa hoặc mọi thao tác. Nếu mọi khóa va chạm vào cùng một bucket dạng danh sách, chi phí có thể lớn hơn đáng kể.

## 7. Khi thay đổi thao tác, chứng minh khấu hao có thể không còn đúng

Phân tích khấu hao phụ thuộc **chính sách cập nhật** và **tập thao tác được phép**. Điều đã chứng minh cho chuỗi chỉ thêm vào mảng động chưa tự động đúng khi có thao tác xóa và thu nhỏ mảng.

### 7.1. Ví dụ “giằng co dung lượng” (*thrashing*)

Giả sử mảng:

- Tăng gấp đôi khi đầy.
- **Giảm một nửa ngay khi số phần tử không vượt quá một nửa dung lượng**.

Xét trạng thái mảng đang đầy với `n=C`:

```text
size=C, capacity=C
    append(x) → sao chép C mục; size=C+1, capacity=2C
    pop()     → size=C, đạt ngưỡng 1/2; sao chép C mục khi thu về C
    append(x) → sao chép C mục
    pop()     → sao chép C mục
    ...
```

Chỉ **hai thao tác lặp lại** có thể buộc sao chép `\Theta(C)` phần tử mỗi lần. Vì thế không thể gọi thao tác thêm/xóa trong chính sách này là `O(1)` khấu hao với mọi chuỗi.

Một cách thường dùng để tránh giằng co là tạo **khoảng cách giữa hai ngưỡng** (*hysteresis*): tăng gấp đôi khi đầy, nhưng chỉ giảm một nửa khi mức sử dụng giảm tới khoảng `1/4` dung lượng (và giữ dung lượng tối thiểu). Khi đó, sau một lần đổi dung lượng, cần đủ nhiều thao tác thêm/xóa mới tới ngưỡng đổi tiếp theo, cho phép chứng minh `O(1)` khấu hao với một thế năng phù hợp.

Đây cũng là lý do phải kiểm tra **bất biến trạng thái** và **tập thao tác được hỗ trợ** trước khi áp dụng một kết quả độ phức tạp từ sách hoặc thư viện.

### 7.2. Khấu hao chưa phải giới hạn độ trễ

Xét hệ thống nhận yêu cầu thời gian thực: phần lớn yêu cầu chỉ mất `1` đơn vị nhưng có lần tái cấp phát mất `10^6` đơn vị. Tổng chi phí có thể vẫn là `O(m)`, tuy nhiên một yêu cầu riêng lẻ vẫn có thể vượt hạn mức phản hồi.

Nếu bài toán cần bảo đảm độ trễ từng yêu cầu, hãy tìm giới hạn **worst-case per operation**, dùng cấp phát trước khi cần, hoặc thiết kế chuyển dữ liệu tăng dần (*incremental resizing/deamortization*) với bất biến và chi phí cụ thể. Chọn cấu trúc dữ liệu không chỉ theo Big-O khấu hao, mà còn theo yêu cầu bộ nhớ, thời gian cực đại và mô hình tải.

## 8. Cách đọc các phát biểu độ phức tạp trong thực tế

Khi gặp câu “thao tác `X` có độ phức tạp `O(1)`”, hãy hỏi:

1. **Đang nói về trường hợp xấu nhất, khấu hao hay kỳ vọng?** Ghi rõ hậu tố, ví dụ “`O(1)` khấu hao” thay vì chỉ “`O(1)`”.
2. **Xét thao tác đơn lẻ hay chuỗi thao tác?** Có cần bắt đầu từ trạng thái rỗng không? Có thao tác xóa, giảm dung lượng hoặc thay đổi khóa không?
3. **Nếu là kỳ vọng, ngẫu nhiên nằm ở đâu?** Phân phối dữ liệu thực tế hay các lựa chọn của thuật toán? Có giả định khóa, hash, phân phối hay tính độc lập không?
4. **Mô hình chi phí là gì?** Copy một phần tử `O(1)` có còn đúng khi phần tử là đối tượng lớn, khóa là chuỗi dài hoặc thao tác cần truy cập đĩa không?
5. **Bất biến nào bảo đảm chứng minh?** Ví dụ: dung lượng tăng theo cấp số nhân, mỗi phần tử chỉ bị `pop` một lần sau `push`, hoặc thế năng luôn không âm.
6. **Chi phí bộ nhớ có chấp nhận được không?** Mảng động tăng gấp đôi chỉ dùng `O(n)` bộ nhớ theo số phần tử, nhưng có thể giữ dung lượng dự phòng lớn hơn `n`; mở rộng còn có thể cần tạm thời vùng nhớ cũ và mới cùng tồn tại.

### 8.1. Bảng áp dụng nhanh theo cấu trúc dữ liệu

| Cấu trúc hoặc thao tác | Điều thường được phân tích | Cần chú ý khi dùng kết quả |
| --- | --- | --- |
| **Mảng động: `append`** | `O(1)` khấu hao với chính sách tăng dung lượng theo cấp số nhân | Một lần mở rộng vẫn tốn `O(n)`; thêm ở giữa phải dời phần tử, thường `O(n)` |
| **Stack: `push/pop/multiPop`** | Chuỗi thao tác bắt đầu rỗng có tổng chi phí `O(m)` trong mô hình nút/ô cố định | `multiPop` riêng lẻ có thể lấy nhiều phần tử |
| **Queue dựa trên bộ đệm vòng** | Thêm cuối/lấy đầu `O(1)` nếu không phải mở rộng; bản tăng dung lượng có thể `O(1)` khấu hao | Queue cài bằng mảng phải dời phần tử mỗi lần xóa đầu có thể `O(n)` |
| **Hash table: chèn/tra cứu** | Kỳ vọng `O(1)` cho bucket dưới giả định băm; chi phí tái cấp phát có thể được khấu hao | Va chạm, độ dài khóa và ngưỡng tải ảnh hưởng mạnh đến bảo đảm |
| **BST cân bằng, heap nhị phân** | Các giới hạn `O(log n)` nhờ chiều cao cây | Đây thường là giới hạn theo chiều cao, không nhất thiết là kết quả khấu hao |
| **Đồ thị: BFS/DFS** | `O(V+E)` cho một lần duyệt dùng danh sách kề | Phân tích một phép duyệt toàn bộ, không tự gọi là “khấu hao” |

**Mỗi loại bảo đảm trả lời một câu hỏi khác nhau.** Chẳng hạn một heap nhị phân có thể bảo đảm `O(log n)` cho mỗi lần thêm/lấy đỉnh; đó là giới hạn trường hợp xấu nhất, thường đủ dùng mà không cần lý luận khấu hao. Ngược lại, mảng động cần phân tích khấu hao vì thỉnh thoảng xảy ra sao chép tốn kém.

## 9. Những nhầm lẫn thường gặp

**Nhầm lẫn 1 — “`O(1)` khấu hao nghĩa là thao tác nào cũng chạy nhanh.”** Không đúng. Nó chặn **tổng chi phí** của chuỗi, không chặn chi phí lớn nhất của một thao tác.

**Nhầm lẫn 2 — “Khấu hao là trung bình của các dữ liệu ngẫu nhiên.”** Không đúng. Chứng minh khấu hao có thể áp dụng cho **mọi chuỗi hợp lệ**, kể cả chuỗi do đối thủ cố tình chọn để gây tốn kém, miễn chuỗi tuân theo giả định và mô hình đã chứng minh.

**Nhầm lẫn 3 — “Kỳ vọng `O(1)` chắc chắn không bao giờ mất hơn hằng số bước.”** Không đúng. Kỳ vọng được lấy qua nhiều khả năng có xác suất; các khả năng hiếm nhưng tốn kém vẫn có thể xảy ra.

**Nhầm lẫn 4 — “Thấy thao tác đắt xuất hiện thưa thớt là đủ kết luận khấu hao.”** Chưa đủ. Phải **chứng minh** bằng một chặn tổng, hệ thống tín dụng không âm hoặc hàm thế năng phù hợp.

**Nhầm lẫn 5 — “Có thêm thao tác mới thì kết quả khấu hao vẫn giữ nguyên.”** Không chắc. Việc thêm `delete`, `shrink`, `clear` hay cập nhật ưu tiên có thể phá vỡ cơ chế đã dùng để trả trước cho thao tác đắt.

**Nhầm lẫn 6 — “Bỏ qua bộ nhớ khi nói khấu hao.”** Dễ dẫn tới quyết định tồi. Tăng gấp đôi dung lượng giảm tổng chi phí sao chép nhưng đổi lại phải dự trữ thêm không gian, có thể ảnh hưởng giới hạn RAM và đỉnh bộ nhớ lúc tái cấp phát.

## 10. Bài tập tự luyện có lời giải gợi ý

**Bài 1.** Một mảng động bắt đầu với dung lượng `1`, khi đầy **chỉ tăng dung lượng thêm `1`**. Sau `m` lần thêm cuối, tổng số phần tử phải sao chép là bao nhiêu?

*Gợi ý:* các lần tăng lần lượt sao chép `1, 2, ..., m-1` phần tử. Tổng sao chép là `m(m-1)/2 = \Theta(m^2)`, nên chi phí khấu hao một lần thêm là `\Theta(m)` (khi `m` đủ lớn).

**Bài 2.** Một stack ban đầu rỗng thực hiện `m` thao tác gồm `push` và `multiPop(k)`, với `k` tùy ý. Tại sao tổng số phần tử bị lấy ra không vượt số lần `push`?

*Gợi ý:* ghép mỗi lần lấy ra với **chính lần `push` đã tạo phần tử ấy**. Không lần `push` nào được ghép với hơn một lần lấy ra, vì phần tử đã bị lấy khỏi stack thì không thể bị lấy lần nữa.

**Bài 3.** Một thuật toán nhận đầu vào từ phân phối sao cho `90%` trường hợp mất `1` bước và `10%` trường hợp mất `101` bước. Chi phí kỳ vọng là bao nhiêu? Có phải là chặn tồi nhất không?

*Gợi ý:* `0.9 × 1 + 0.1 × 101 = 11` bước. **Chi phí kỳ vọng là `11`**, còn chi phí tồi nhất vẫn là `101` bước. Đây là tính kỳ vọng theo xác suất, không phải chứng minh khấu hao.

**Bài 4.** Bộ đếm nhị phân tăng từ `0000` qua bốn lần. Viết chi phí đổi bit của từng lần và tính tổng.

*Gợi ý:* `0000→0001` đổi `1` bit; `0001→0010` đổi `2`; `0010→0011` đổi `1`; `0011→0100` đổi `3`. Tổng `7` lần đổi bit cho `4` thao tác, phù hợp với chặn `< 2m = 8`.

## 11. Ghi nhớ để áp dụng

- **Worst-case per operation:** một thao tác riêng lẻ có thể tốn bao nhiêu trong tình huống xấu nhất?
- **Amortized:** tổng chi phí của **mọi chuỗi thao tác hợp lệ** được chặn như thế nào, không cần giả định ngẫu nhiên?
- **Average-case/expected:** chi phí trung bình theo **phân phối xác suất cụ thể** của dữ liệu hoặc quyết định ngẫu nhiên của thuật toán là bao nhiêu?
- **Ba phương pháp khấu hao:** tổng hợp chi phí toàn chuỗi (*aggregate*), thu phí và giữ tín dụng (*accounting*), hoặc dùng hàm thế năng với quy tắc `\hat c_i=c_i+\Phi_i-\Phi_{i-1}`.
- **Mảng động tăng gấp đôi:** lần mở rộng riêng lẻ `O(n)`, nhưng `m` lần thêm từ rỗng tốn `O(m)` tổng cộng, nên `O(1)` khấu hao mỗi lần thêm.

Khi lựa chọn cấu trúc dữ liệu, hãy luôn viết đủ **loại bảo đảm, tập thao tác, trạng thái ban đầu, bất biến, mô hình chi phí và giả định xác suất (nếu có)**. Chỉ khi đó phát biểu về độ phức tạp mới đủ rõ để so sánh thiết kế và dự đoán hiệu năng thực tế.
