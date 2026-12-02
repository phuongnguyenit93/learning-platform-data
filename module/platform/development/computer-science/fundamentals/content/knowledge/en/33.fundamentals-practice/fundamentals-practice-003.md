# Xây dựng lời giải vét cạn rồi cải tiến dựa trên cấu trúc bài toán

> **Chương:** Thực hành nền tảng  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Trọng tâm:** Từ lời giải chắc chắn đúng nhưng chậm, nhận diện phần tính toán bị lặp, tìm quan hệ toán học, chọn cấu trúc dữ liệu thích hợp và chứng minh lời giải nhanh hơn vẫn giữ nguyên kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển một bài toán đời thường thành đặc tả rõ ràng về đầu vào, đầu ra và trường hợp biên.
2. Xây dựng lời giải **vét cạn** làm mốc kiểm chứng và phân tích độ phức tạp của nó.
3. Phát hiện tính toán trùng lặp, tái sử dụng kết quả trung gian và nhận ra quy luật giữa các nghiệm.
4. Dùng **tổng tiền tố (prefix sum)** kết hợp **bảng tần suất (hash map)** để giảm độ phức tạp từ bậc ba hoặc bậc hai xuống tuyến tính trong một bài toán cụ thể.
5. Giải thích được vì sao thuật toán tối ưu đúng, trong những điều kiện nào nó hiệu quả và cách so sánh với thuật toán vét cạn bằng kiểm thử.
6. Liên hệ lựa chọn thuật toán với cấu trúc dữ liệu, chi phí bộ nhớ và cách xử lý dữ liệu trong chương trình thực tế.

**Sản phẩm của bài thực hành:** ba cách giải cùng một yêu cầu, một bảng truy vết, một lập luận tính đúng đắn, phân tích thời gian/bộ nhớ và một bộ kiểm thử đối chiếu.

## 1. Vì sao nên bắt đầu bằng vét cạn?

Khi gặp bài toán mới, ta thường chưa biết cấu trúc nào cho phép tối ưu. **Vét cạn (brute force)** là cách xét tất cả ứng viên hợp lệ rồi kiểm tra từng ứng viên theo định nghĩa.

Vét cạn có ba giá trị:

- **Định nghĩa đúng bài toán:** buộc ta trả lời “một nghiệm là gì?” và “hai nghiệm khác nhau ở đâu?”.
- **Có lời giải mốc:** với dữ liệu nhỏ, kết quả của chương trình vét cạn là điểm tham chiếu để đối chiếu bản tối ưu.
- **Phơi bày chi phí lặp lại:** nhìn vào vòng lặp để biết điều gì đang được tính từ đầu nhiều lần.

Vét cạn không nhất thiết là chương trình cuối cùng. Điểm xuất phát tốt là một cách giải dễ giải thích và kiểm chứng, sau đó tối ưu **dựa vào đặc trưng của bài toán**, không dựa vào việc đoán rằng một kỹ thuật nổi tiếng nào đó chắc chắn phù hợp.

Ta dùng xuyên suốt bài toán **đếm đoạn con liên tiếp có tổng bằng một giá trị cho trước**. Ví dụ này kết nối logic về chỉ số, tính chất của phép cộng, mảng, từ điển, độ phức tạp và kiểm thử.

## 2. Đặc tả bài toán và các điều kiện quan trọng

Cho mảng số nguyên `a` có `n` phần tử và một số nguyên `K`. Hãy đếm **số đoạn con liên tiếp, không rỗng** có tổng các phần tử bằng `K`.

Một đoạn con được xác định bởi cặp chỉ số `(l, r)` thỏa:

\[
0 \le l \le r < n
\]

Tổng của đoạn đó là:

\[
S(l,r)=a_l+a_{l+1}+\cdots+a_r
\]

Cần trả về:

\[
\text{answer} =
\bigl|\{(l,r)\mid 0\le l\le r<n,\ S(l,r)=K\}\bigr|
\]

**Quy ước để không hiểu nhầm:**

- Chỉ đếm **đoạn liên tiếp**, không chọn các phần tử rời rạc.
- Hai đoạn khác cặp chỉ số được tính là **hai đoạn khác nhau**, dù các giá trị giống hệt nhau.
- Các đoạn được phép **chồng lấn**; không có yêu cầu chọn các đoạn không giao nhau.
- Mảng có thể chứa **số dương, số âm và số 0**, kể cả mảng rỗng.
- Đoạn rỗng không được tính, ngay cả khi `K = 0`.
- Kết quả là **số lượng đoạn**, không phải vị trí của một đoạn bất kỳ.

Ví dụ:

```text
a = [1, -1, 0, 2, -2]
K = 0

Các đoạn có tổng bằng 0 (chỉ số tính từ 0):
(0,1)  -> [1,-1]
(0,2)  -> [1,-1,0]
(0,4)  -> [1,-1,0,2,-2]
(2,2)  -> [0]
(2,4)  -> [0,2,-2]
(3,4)  -> [2,-2]

Kết quả: 6
```

Một giới hạn minh họa để đánh giá hiệu năng là `0 ≤ n ≤ 100.000`, `|a[i]| ≤ 10^9` và `|K| ≤ 10^14`. Đây là giả định của bài thực hành, không phải giới hạn chung của mọi biến thể. Ở giới hạn này, cách lặp qua mọi đoạn sẽ quá tốn kém; tổng tiền tố và số đoạn cũng cần kiểu số nguyên đủ rộng trong các ngôn ngữ có giới hạn số nguyên cố định.

## 3. Lời giải 1: vét cạn trực tiếp — O(n³)

### 3.1. Ý tưởng

Mỗi đoạn con không rỗng tương ứng với đúng một cặp chỉ số `(l,r)`. Vì vậy:

1. Chọn điểm đầu `l`.
2. Chọn điểm cuối `r ≥ l`.
3. Cộng các phần tử từ `l` đến `r`.
4. Nếu tổng bằng `K`, tăng biến đếm.

```python
def count_cubic(a: list[int], k: int) -> int:
    n = len(a)
    answer = 0

    for left in range(n):
        for right in range(left, n):
            total = 0
            for i in range(left, right + 1):
                total += a[i]

            if total == k:
                answer += 1

    return answer
```

**Tính đúng đắn:** Mọi đoạn hợp lệ `(l,r)` đều được hai vòng lặp đầu duyệt qua **đúng một lần**. Vòng lặp thứ ba tính đúng tổng của đoạn đó. Điều kiện `total == k` tăng biến đếm đúng và chỉ đúng với các đoạn thỏa yêu cầu. Vì vậy kết quả trả về bằng số đoạn cần tìm.

**Chi phí:** Có `n(n+1)/2` cặp `(l,r)`. Mỗi cặp có thể cần cộng tới `n` số, nên thời gian tổng quát là `O(n^3)`; bộ nhớ phụ là `O(1)`. Với dữ liệu lớn, hầu hết thời gian được tiêu vào việc cộng lại các phần tử đã cộng ở đoạn khác.

### 3.2. Chỗ lãng phí nằm ở đâu?

Khi `left = 0`, ba đoạn đầu là:

```text
[ a0 ]              -> tổng = a0
[ a0, a1 ]          -> tổng = a0 + a1
[ a0, a1, a2 ]      -> tổng = a0 + a1 + a2
```

Nếu đã biết tổng của đoạn `[a0, a1]`, khi mở rộng thêm `a2` ta chỉ cần **cộng một phần tử**. Việc cộng lại `a0 + a1` là tính trùng lặp.

Đây là dấu hiệu đầu tiên để cải tiến: khi dịch **điểm cuối** sang phải một vị trí, tổng mới bằng **tổng cũ cộng phần tử vừa thêm**.

## 4. Lời giải 2: giữ tổng đang chạy — O(n²)

Cố định `left`, đặt `total = 0`. Khi tăng `right`, cập nhật `total += a[right]`. Không cần vòng lặp thứ ba:

```python
def count_quadratic(a: list[int], k: int) -> int:
    n = len(a)
    answer = 0

    for left in range(n):
        total = 0
        for right in range(left, n):
            total += a[right]
            if total == k:
                answer += 1

    return answer
```

**Bất biến của vòng lặp trong:** ngay sau câu lệnh `total += a[right]`, biến `total` chính là tổng của đoạn `a[left:right+1]`. Khi `right` tăng thêm một đơn vị, bất biến vẫn đúng vì ta cộng đúng phần tử mới. Vậy thuật toán vẫn xét mọi đoạn một lần, và điều kiện đếm không đổi.

- **Thời gian:** `O(n^2)` vì vẫn phải xét từng cặp `(left,right)`, nhưng mỗi lần xét chỉ cần cập nhật tổng `O(1)`.
- **Bộ nhớ phụ:** `O(1)`, bỏ qua mảng đầu vào.
- **Khả năng áp dụng:** vẫn đúng với số âm và số 0; không dựa vào tính tăng dần của tổng.

Mốc này cho thấy một tối ưu có thể đến từ **loại bỏ tính toán lặp** trước khi cần một cấu trúc dữ liệu phức tạp.

### 4.1. Một cách nhìn khác: tổng tiền tố

Định nghĩa tổng tiền tố `P` với `n+1` phần tử:

\[
P_0=0,\qquad P_j=\sum_{i=0}^{j-1}a_i
\quad (1\le j\le n)
\]

Ví dụ:

```text
a = [ 1, -1,  0,  2, -2 ]
P = [ 0,  1,  0,  0,  2,  0 ]
     P0  P1  P2  P3  P4  P5
```

Với mọi đoạn `[l,r]`:

\[
S(l,r) = P_{r+1} - P_l
\]

Thay vì cộng từng phần tử, ta lấy hiệu hai tổng tiền tố. Có thể xây dựng mảng `P` trong `O(n)` thời gian, `O(n)` bộ nhớ, rồi kiểm tra tất cả các cặp `(l,r)` trong `O(n^2)` thời gian.

**Lưu ý:** tổng tiền tố làm truy vấn tổng của **một đoạn đã biết** nhanh thành `O(1)`; nó chưa tự động giải quyết bài toán **đếm tất cả đoạn** trong `O(n)`. Muốn giảm thêm bậc độ phức tạp, cần khai thác cấu trúc của điều kiện `S(l,r) = K`.

## 5. Chìa khóa: biến bài toán đoạn con thành tìm giá trị đã xuất hiện

Đoạn `[l,r]` có tổng `K` khi và chỉ khi:

\[
P_{r+1}-P_l=K
\quad\Longleftrightarrow\quad
P_l=P_{r+1}-K
\]

Khi đang xét điểm cuối `r`, giá trị `P_{r+1}` đã biết. Thay vì thử lần lượt từng `l`, câu hỏi trở thành:

> **Đã có bao nhiêu tổng tiền tố đứng trước, bằng `P_{r+1}-K`?**

Đây là chỗ cấu trúc bài toán mở ra thuật toán nhanh hơn. Ta không chỉ quan tâm **một giá trị có xuất hiện hay không**; ta cần biết **số lần xuất hiện**, vì mỗi vị trí tiền tố khác nhau tạo thành một đoạn khác nhau.

Ví dụ `a = [1,-1,0]` có các tổng tiền tố `[0,1,0,0]`. Khi xét đoạn kết thúc ở vị trí 2 và `K = 0`, tổng tiền tố hiện tại bằng 0. Có **hai** tổng tiền tố 0 ở các vị trí trước đó, tương ứng với **hai đoạn** `[0,2]` và `[2,2]`. Dùng một `set` chỉ ghi “đã từng gặp 0” sẽ làm thiếu kết quả. Ta cần **bảng tần suất**.

### 5.1. Vì sao bảng băm phù hợp?

Một `dict` / hash map lưu ánh xạ:

```text
Giá trị tổng tiền tố -> số lần tổng đó đã xuất hiện
```

Khi xử lý từng phần tử từ trái sang phải:

1. Cộng phần tử hiện tại vào tổng tiền tố `prefix`.
2. Tra `freq[prefix - K]` để biết số đoạn mới kết thúc tại phần tử này.
3. Cộng số đó vào `answer`.
4. **Sau khi đếm**, tăng `freq[prefix]` để phục vụ các điểm cuối tiếp theo.

Ban đầu cần `freq[0] = 1` vì có một tổng tiền tố rỗng `P_0 = 0`. Nó giúp đếm đoạn bắt đầu tại chỉ số 0.

Thứ tự ở bước 2 và 4 **không được đảo**. Nếu ghi nhận tiền tố hiện tại trước khi tìm, khi `K=0` thuật toán sẽ tự ghép cùng một vị trí tiền tố với chính nó và đếm nhầm **đoạn rỗng**, vốn bị loại khỏi yêu cầu.

### 5.2. Thuật toán tuyến tính

```python
def count_fast(a: list[int], k: int) -> int:
    freq: dict[int, int] = {0: 1}
    prefix = 0
    answer = 0

    for value in a:
        prefix += value

        # Các tiền tố cũ có giá trị prefix - k
        # tạo ra đúng các đoạn mới có tổng k.
        answer += freq.get(prefix - k, 0)

        # Ghi nhận tiền tố hiện tại SAU khi đã đếm.
        freq[prefix] = freq.get(prefix, 0) + 1

    return answer
```

**Đặc điểm:** không cần lưu toàn bộ mảng tổng tiền tố `P`. Có thể duyệt lần lượt các giá trị đầu vào; bảng tần suất ghi lại thông tin cần thiết từ lịch sử.

### 5.3. Truy vết một ví dụ có số âm và số 0

Với `a = [1,-1,0,2,-2]` và `K = 0`, ban đầu `prefix = 0`, `answer = 0`, `freq = {0: 1}`.

| Bước, chỉ số `r` | `a[r]` | `prefix = P[r+1]` | Cần tìm `prefix-K` | Số lần đã gặp | `answer` sau bước |
|---|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | -1 | 0 | 0 | 1 | 1 |
| 2 | 0 | 0 | 0 | 2 | 3 |
| 3 | 2 | 2 | 2 | 0 | 3 |
| 4 | -2 | 0 | 0 | 3 | **6** |

Sau mỗi dòng, bảng `freq` được cập nhật với tiền tố của dòng đó. Ở bước cuối, số lần đã gặp tiền tố 0 là 3, nên xuất hiện **ba đoạn mới** kết thúc tại chỉ số 4. Tổng cộng ta được 6 đoạn, khớp hoàn toàn với cách vét cạn ở mục 2.

Lưu ý rằng cùng một giá trị tiền tố có thể xuất hiện nhiều lần. **Tần suất**, chứ không phải tính duy nhất, là yếu tố quyết định số nghiệm.

### 5.4. Chứng minh tính đúng đắn bằng bất biến

Gọi `P_j` là tổng của `j` phần tử đầu, với `P_0=0`. Trước vòng lặp xử lý phần tử có chỉ số `r`, đặt `j=r`.

**Bất biến trước mỗi bước:**

1. `prefix = P_j`.
2. Với mọi giá trị `x`, `freq[x]` bằng số chỉ số `i` trong khoảng `0 ≤ i ≤ j` sao cho `P_i=x`.
3. `answer` đếm đúng mọi đoạn không rỗng có tổng `K` và có điểm cuối nhỏ hơn `j`.

**Khởi tạo:** Trước phần tử đầu, `j=0`, `prefix=P_0=0`, `freq={0:1}` và `answer=0`. Chưa có đoạn kết thúc trước vị trí 0; cả ba điều đúng.

**Duy trì:** Khi nhận `a[j]`, cập nhật `prefix=P_{j+1}`. Mọi đoạn kết thúc tại `j` có dạng `[i,j]` với `0 ≤ i ≤ j`. Đoạn đó có tổng `K` khi và chỉ khi `P_i=P_{j+1}-K`. Bảng `freq` đang lưu đúng số chỉ số `i` như vậy; cộng `freq[prefix-K]` vào `answer` sẽ đếm đúng tất cả đoạn mới, không thiếu và không trùng. Sau đó thêm `P_{j+1}` vào bảng, nên bảng đã sẵn sàng cho bước tiếp theo.

**Kết thúc:** Khi đã duyệt hết `n` phần tử, không còn đoạn có điểm cuối chưa xét. Theo bất biến, `answer` là số tất cả đoạn hợp lệ cần tìm.

Lập luận này giải thích **vì sao thuật toán đúng**, thay vì chỉ chứng minh rằng kết quả khớp một vài ví dụ.

## 6. Phân tích độ phức tạp và đánh đổi

| Phương pháp | Ý tưởng chính | Thời gian | Bộ nhớ phụ |
|---|---|---|---|
| Vét cạn ba vòng | Với mỗi `(l,r)`, cộng lại toàn bộ đoạn | `O(n³)` | `O(1)` |
| Tổng đang chạy | Cố định `l`, mở rộng `r` và cộng dồn | `O(n²)` | `O(1)` |
| Tiền tố lưu trong mảng | Lấy hiệu `P[r+1]-P[l]`, vẫn xét các cặp | `O(n²)` | `O(n)` |
| Tiền tố + hash map | Đếm số tiền tố cũ thỏa hiệu bằng `K` | **`O(n)` kỳ vọng** | **`O(n)`** trong trường hợp xấu |

Độ phức tạp `O(n)` của lời giải cuối là theo giả định phép tra cứu/cập nhật hash map có chi phí trung bình `O(1)`. Trường hợp bảng băm hoạt động bất lợi có thể chậm hơn; cách phân tích trên cũng xem phép toán số nguyên là chi phí hằng số trong giới hạn số thông thường.

**Không có tối ưu miễn phí:** cách vét cạn dùng rất ít bộ nhớ, còn bản dùng hash map có thể cần lưu tới `n+1` giá trị tiền tố khác nhau. Nếu dữ liệu cực lớn hoặc bộ nhớ bị giới hạn, đây là đánh đổi cần cân nhắc.

**Vì sao phải xét phạm vi kiểu số?** Số đoạn con không rỗng nhiều nhất là:

\[
\frac{n(n+1)}{2}
\]

Với `n=100.000`, giá trị lớn nhất là **5.000.050.000**, vượt giới hạn số nguyên có dấu 32-bit. Ngoài ra, nếu mỗi phần tử có trị tuyệt đối tới `10^9`, tổng tiền tố có thể đạt trị tuyệt đối `10^{14}`. Trong Java/C++ và các ngôn ngữ dùng kiểu nguyên cố định, cần dùng kiểu đủ rộng (chẳng hạn số nguyên có dấu 64-bit cho giới hạn đã nêu). Python có số nguyên độ chính xác tùy ý nên ví dụ code không bị tràn theo cùng cách.

### 6.1. Điều gì khiến một tối ưu trở nên hợp lệ?

Một số kỹ thuật thường gặp cũng nhìn như “duyệt một lần”, nhưng phải kiểm tra **điều kiện áp dụng**:

| Cấu trúc nhận ra | Kỹ thuật có thể phù hợp | Điều kiện/giới hạn cần kiểm tra |
|---|---|---|
| Các đoạn kế tiếp dùng chung phần lớn phép cộng | Tổng đang chạy | Phép toán có thể cập nhật khi mở rộng đoạn |
| Tổng đoạn bằng hiệu hai tiền tố | Tổng tiền tố | Dữ liệu có thứ tự, phép cộng có cấu trúc tương ứng |
| Cần biết bao nhiêu tiền tố bằng một giá trị | Bảng tần suất | Có thể lưu và tra giá trị tổng tiền tố |
| Tổng tăng theo chiều mở rộng cửa sổ | Hai con trỏ/cửa sổ trượt | Cần giả thiết về phần tử, thường là không âm; đếm đúng số đoạn còn phải xử lý số 0 cẩn thận |
| Dữ liệu đã được sắp xếp và điều kiện có tính đơn điệu | Hai con trỏ hoặc tìm kiếm nhị phân | Phải bảo toàn ngữ nghĩa vị trí hoặc thứ tự mà bài toán yêu cầu |
| Nhiều bài toán con giống nhau lặp lại | Ghi nhớ kết quả/quy hoạch động | Phải xác định trạng thái và quan hệ chuyển hợp lệ |

**Không nên sắp xếp mảng rồi dùng hai con trỏ** cho bài toán hiện tại: sắp xếp làm thay đổi khái niệm *đoạn liên tiếp theo thứ tự gốc*. Cũng không thể sử dụng trực tiếp quy tắc “tổng quá lớn thì thu nhỏ cửa sổ” nếu có số âm: bỏ một phần tử âm ở đầu có thể làm tổng tăng, phá vỡ lập luận đơn điệu.

## 7. Các lỗi rất dễ mắc khi tối ưu

### Lỗi 1: khởi tạo bảng tần suất rỗng

Sai:

```python
freq = {}  # Thiếu tiền tố P0 = 0
```

Nếu `a=[3]` và `K=3`, thuật toán sẽ không đếm được đoạn `[0,0]`. Đúng là:

```python
freq = {0: 1}
```

### Lỗi 2: cập nhật bảng trước khi đếm

Sai:

```python
prefix += value
freq[prefix] = freq.get(prefix, 0) + 1
answer += freq.get(prefix - k, 0)
```

Khi `K=0`, dòng cuối cho phép chọn cùng vị trí tiền tố cho cả đầu và cuối, tương ứng đoạn rỗng. Ví dụ `a=[5]`, `K=0` phải trả 0, nhưng cách viết sai có thể trả 1.

### Lỗi 3: dùng tập hợp thay vì bảng tần suất

Sai về số lượng:

```text
seen = {tổng tiền tố từng xuất hiện}
```

Tập hợp chỉ trả lời “đã xuất hiện chưa”, trong khi một giá trị có thể xuất hiện nhiều lần tại các chỉ số khác nhau. Với `a=[0,0,0], K=0`, đáp án là 6, không phải 3.

### Lỗi 4: áp dụng cửa sổ trượt khi có số âm

Ví dụ `a=[4,-3,2], K=3` có đoạn toàn mảng tổng bằng 3. Nếu thuật toán bỏ `4` ngay khi tổng tạm thời bằng `4 > K`, nó sẽ bỏ mất nghiệm này. Với số âm, việc thêm phần tử không bảo đảm tổng tăng.

### Lỗi 5: nhầm “giá trị giống nhau” với “đoạn giống nhau”

Với `a=[1,1,1], K=2`, có hai đoạn tổng bằng 2: `[0,1]` và `[1,2]`. Dù đều mang giá trị `[1,1]`, chúng là hai đoạn hợp lệ ở vị trí khác nhau.

### Lỗi 6: chỉ nhìn tốc độ của thao tác trong RAM

Trong chương trình thực tế, dữ liệu có thể đến từ tệp, mạng hoặc cơ sở dữ liệu. Thời gian đọc dữ liệu, phân tích cú pháp, truyền mạng hoặc ghi kết quả có thể chi phối tổng thời gian. Thuật toán `O(n)` là bước quan trọng, nhưng phép đo hiệu năng cuối cùng phải tính **toàn bộ đường đi của dữ liệu**.

## 8. Kiểm thử để chứng minh bản tối ưu giữ nguyên kết quả

### 8.1. Các ca chấp nhận cơ bản

| Mảng `a` | `K` | Đáp án | Điều cần kiểm tra |
|---|---:|---:|---|
| `[]` | 0 | 0 | Không đếm đoạn rỗng |
| `[0]` | 0 | 1 | Một đoạn độ dài 1 |
| `[0,0,0]` | 0 | 6 | Tiền tố trùng nhau nhiều lần |
| `[1,2,3]` | 3 | 2 | Đoạn `[1,2]` và `[3]` |
| `[1,1,1]` | 2 | 2 | Hai đoạn cùng giá trị nhưng khác vị trí |
| `[-2,-1,-3]` | -3 | 2 | Tổng âm |
| `[1,-1,0,2,-2]` | 0 | 6 | Kết hợp âm, 0 và lặp tiền tố |
| `[2,4]` | 9 | 0 | Không có nghiệm |
| `[3,-3,3]` | 3 | 3 | Đoạn chồng lấn, tiền tố lặp lại |

### 8.2. Kiểm thử đối chiếu với vét cạn

Khi tối ưu một thuật toán, việc viết một bộ ví dụ thủ công là chưa đủ. Có thể tạo nhiều mảng nhỏ và so sánh **ba lời giải độc lập về mức tối ưu** trên cùng dữ liệu:

```python
from itertools import product

# Giả sử ba hàm count_cubic, count_quadratic và count_fast
# đã được định nghĩa như ở các mục trước.

for n in range(6):
    for candidate in product((-1, 0, 1), repeat=n):
        a = list(candidate)
        for k in range(-3, 4):
            slow = count_cubic(a, k)
            medium = count_quadratic(a, k)
            fast = count_fast(a, k)

            assert slow == medium == fast, (
                a, k, slow, medium, fast
            )

print("Tất cả phép đối chiếu đều khớp.")
```

Đây là **kiểm thử bằng vét cạn trên không gian đầu vào nhỏ**: mọi mảng dài từ 0 đến 5 với giá trị thuộc `{-1,0,1}` và mọi `K` từ -3 đến 3. Các ví dụ này không chứng minh đúng cho mọi đầu vào, nhưng rất hữu ích để bắt lỗi thứ tự cập nhật bảng, khởi tạo tiền tố, xử lý số 0 và âm.

Bài này không yêu cầu chạy benchmark để tin một kết quả đo lường chưa quan sát được. So sánh bậc độ phức tạp là lập luận phân tích; nếu đo thực tế, cần mô tả thiết bị, trình thông dịch, bộ dữ liệu, số lần lặp và phạm vi đo.

### 8.3. Một số tính chất bất biến có thể kiểm tra thêm

- Kết quả không âm và không vượt `n(n+1)/2`.
- Với `a` toàn số 0 và `K=0`, kết quả bằng đúng `n(n+1)/2`.
- Với `a=[]`, kết quả luôn là 0 cho mọi `K`.
- Nếu nhân mọi phần tử và `K` với cùng một số nguyên **khác 0**, số đoạn thỏa điều kiện không thay đổi.
- Nếu nối thêm một phần tử vào cuối mảng, các đoạn cũ vẫn còn; số đoạn thỏa điều kiện không thể giảm.

Các tính chất này là ví dụ **kiểm thử theo thuộc tính (property-based testing)**, giúp phát hiện lỗi ngay cả khi chưa biết trước đáp án của mỗi đầu vào lớn.

## 9. Liên hệ với cách chương trình xử lý dữ liệu thật

Trong chương trình, thuật toán không chạy biệt lập: nó sống trong một hệ thống có giới hạn thời gian, RAM và cách nhận dữ liệu.

**Luồng dữ liệu:** lời giải dùng bảng tần suất chỉ cần đọc từng giá trị theo thứ tự, nên có thể xử lý một luồng số nguyên từ tệp hoặc kết nối mạng khi các giá trị lần lượt đến. Tuy nhiên, bộ nhớ vẫn có thể tăng tới `O(n)` vì phải ghi nhớ các tổng tiền tố khác nhau. “Chỉ duyệt một lượt” không đồng nghĩa “chỉ dùng bộ nhớ hằng số”.

**Biểu diễn thông tin:** miền giá trị của tổng tiền tố có thể gồm số âm và số rất lớn. Một mảng đếm với chỉ số trực tiếp không nhất thiết phù hợp; hash map hỗ trợ khóa số nguyên mà không phải dành bộ nhớ cho toàn bộ khoảng giá trị.

**Cơ sở dữ liệu:** nếu nhiều lần cần trả lời truy vấn tổng đoạn, có thể lưu các tổng tiền tố để tra hiệu nhanh. Nếu phải trả lời nhiều truy vấn với `K` khác nhau, mỗi lượt quét bảng tần suất có thể tốn `O(n)`; việc xây dựng chỉ mục hay tiền xử lý khác sẽ phụ thuộc số lượng truy vấn và ngân sách bộ nhớ. Không có một cấu trúc tối ưu cho mọi dạng truy vấn.

**Hệ điều hành và hiệu năng:** số lần truy cập bộ nhớ, phân bổ đối tượng hash map, tốc độ đọc tệp và cách tổ chức dữ liệu tác động đến thời gian thực tế. Các ký hiệu `O(n)`, `O(n²)` chỉ mô tả xu hướng tăng theo kích thước đầu vào, không cho biết số mili giây tuyệt đối.

## 10. Bài thực hành tự làm: biến thể chia hết

### 10.1. Đề bài

Cho mảng số nguyên `a` và một số nguyên dương `m`. Đếm số đoạn con liên tiếp, không rỗng, có tổng **chia hết cho `m`**.

Ví dụ `a=[2,-2,0]` và `m=3`, đáp án là 3: các đoạn `[2,-2]`, `[2,-2,0]` và `[0]`.

Hãy tự triển khai theo quy trình:

1. Viết phiên bản vét cạn ba vòng lặp và giải thích tại sao nó đếm đúng.
2. Loại vòng cộng tổng bên trong bằng cách giữ tổng đang chạy.
3. Đặt `P_0=0` và `P_j` là tổng của `j` phần tử đầu. Chuyển điều kiện `P_{r+1}-P_l` chia hết cho `m` thành một quan hệ giữa **phần dư của hai tổng tiền tố**.
4. Chọn cấu trúc dữ liệu đếm số lần xuất hiện của từng phần dư, xác định giá trị khởi tạo và **thứ tự tra cứu/cập nhật**.
5. Phân tích độ phức tạp thời gian/bộ nhớ, xét cả `m` nhỏ và `m` lớn.
6. Viết các ca kiểm thử cho mảng rỗng, số âm, số 0, `m=1`, phần dư lặp lại; đối chiếu kết quả với vét cạn.

**Gợi ý toán học:**

\[
P_{r+1}-P_l \text{ chia hết cho } m
\quad\Longleftrightarrow\quad
P_{r+1}\bmod m=P_l\bmod m
\]

Khi hiện thực với số âm, kiểm tra quy tắc `mod` của ngôn ngữ. Nếu ngôn ngữ có phép chia lấy dư có thể trả số âm, chuẩn hóa phần dư về khoảng `[0,m-1]` trước khi dùng làm khóa.

### 10.2. Câu hỏi mở rộng

- Nếu chỉ có phần tử **dương**, cửa sổ trượt có thể phù hợp với những biến thể nào? Sự có mặt của **số 0** ảnh hưởng thế nào đến việc đếm số đoạn?
- Nếu bài toán thay thành **tìm một đoạn bất kỳ** thay vì **đếm tất cả đoạn**, cấu trúc dữ liệu và điều kiện dừng có thể thay đổi ra sao?
- Nếu có một triệu phần tử nhưng máy chỉ có rất ít RAM, cần cân nhắc gì khi chọn giữa bản `O(n²), O(1)` bộ nhớ và bản `O(n), O(n)` bộ nhớ?
- Nếu dữ liệu đi qua mạng và cần kết quả cập nhật sau từng phần tử, thuật toán nào xử lý được theo luồng? Thông tin trạng thái cần duy trì là gì?

### 10.3. Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Đặc tả | Nêu rõ đoạn liên tiếp, đầu vào, đầu ra và trường hợp biên |
| Vét cạn | Xét đủ mọi đoạn, không đếm trùng cặp chỉ số |
| Nhận dạng cấu trúc | Chỉ ra phép tính lặp hoặc quan hệ hiệu tiền tố |
| Tối ưu | Chọn đúng cấu trúc dữ liệu và thứ tự cập nhật |
| Chứng minh | Phát biểu được bất biến và lý giải kết quả sau mỗi bước |
| Phân tích | Ghi đúng thời gian, bộ nhớ, điều kiện áp dụng và kiểu số |
| Kiểm thử | Có đối chiếu với vét cạn trên đầu vào nhỏ và ca âm, 0, rỗng |

## 11. Quy trình có thể tái sử dụng cho bài toán khác

```mermaid
flowchart TD
    A[Đọc yêu cầu và ràng buộc] --> B[Định nghĩa nghiệm và kiểm tra điều kiện]
    B --> C[Viết vét cạn đúng]
    C --> D[Phân tích vòng lặp và chi phí]
    D --> E{Nhận ra cấu trúc nào?}
    E --> F[Tính toán lặp: cộng dồn / tiền tố]
    E --> G[Tra cứu lặp: hash map / chỉ mục]
    E --> H[Đơn điệu: hai con trỏ / tìm kiếm]
    E --> I[Bài toán con lặp: quy hoạch động]
    F --> J[Thiết kế lời giải cải tiến]
    G --> J
    H --> J
    I --> J
    J --> K[Chứng minh bất biến và độ phức tạp]
    K --> L[Kiểm thử đối chiếu với vét cạn]
    L --> M[Đánh giá hiệu năng và giới hạn thực tế]
```

Một câu hỏi hữu ích sau khi viết từng vòng lặp là: **“Thông tin nào ở vòng trước có thể giữ lại để lần này khỏi tính từ đầu?”**. Câu hỏi thứ hai: **“Điều kiện để một ứng viên hợp lệ có thể được viết lại thành phép tra cứu hay quan hệ đơn điệu không?”**. Hai câu hỏi này thường dẫn tới cải tiến hiệu quả hơn việc thử thay đổi ngôn ngữ lập trình hoặc sử dụng thư viện không đúng chỗ.

## Kết luận

Với bài toán đếm đoạn con có tổng `K`, quá trình cải tiến đi qua ba ý tưởng rõ ràng: **liệt kê mọi đoạn** `O(n³)`; **giữ tổng đang chạy** để bỏ phép cộng lặp `O(n²)`; rồi **biến điều kiện tổng đoạn thành hiệu hai tiền tố và đếm tần suất tiền tố bằng hash map** để đạt `O(n)` kỳ vọng.

Bài học cốt lõi không nằm ở việc thuộc một mẹo cụ thể. Người học cần rèn quy trình: đặc tả đúng → viết lời giải mốc → nhìn ra tính toán trùng lặp hoặc quan hệ toán học → chọn cấu trúc dữ liệu → chứng minh đúng → kiểm thử và đánh giá đánh đổi. Quy trình này là nền tảng chung để tiếp cận thuật toán, cấu trúc dữ liệu và độ phức tạp trong nhiều bài toán thực tế.
