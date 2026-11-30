# Chi phí kỳ vọng, khấu hao và trường hợp xấu nhất

Một bảng băm (*hash table*) thường được giới thiệu bằng câu **“tra cứu, thêm và xóa trong O(1)”**. Câu này hữu ích khi chọn cấu trúc dữ liệu, nhưng nếu bỏ các điều kiện đi kèm thì rất dễ gây hiểu nhầm. Một phép tra cứu có thể phải duyệt nhiều khóa va chạm; một lần chèn có thể phải cấp phát bảng lớn hơn và phân phối lại hàng nghìn mục; một khóa chuỗi dài có thể mất thời gian để tính mã băm ngay cả khi bucket chỉ chứa một phần tử.

Có ba lăng kính phân tích cần tách bạch:

- **Kỳ vọng (*expected*)**: trung bình có trọng số theo một mô hình ngẫu nhiên được nêu rõ, thường về cách phân phối hàm băm hoặc khóa.
- **Khấu hao (*amortized*)**: tổng chi phí trên một chuỗi thao tác; một lần rất đắt có thể được bù bởi nhiều lần rẻ.
- **Trường hợp xấu nhất (*worst-case*)**: cận trên cho tình huống khó nhất trong phạm vi mô hình; không được phép chỉ xét dữ liệu thuận lợi.

Bài học thuộc chương **Bảng băm** của học phần cấu trúc dữ liệu. Việc phân biệt các bảo đảm này giúp lựa chọn giữa bảng băm, mảng, cây tìm kiếm cân bằng, queue, stack và các cấu trúc khác dựa trên **bất biến, thao tác, thời gian và bộ nhớ**, thay vì một nhãn O(1) thiếu ngữ cảnh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đúng O(1) **kỳ vọng** với O(1) **khấu hao** và O(n) **xấu nhất**.
2. Giải thích ảnh hưởng của **hệ số tải** \(\alpha=n/m\), hàm băm và va chạm tới chi phí tra cứu.
3. Chứng minh cận kỳ vọng cho **separate chaining** bằng biến chỉ báo va chạm.
4. Hiểu tại sao **open addressing** phụ thuộc mạnh vào hệ số tải, quy tắc dò và trạng thái tombstone.
5. Chứng minh chi phí **mở rộng bảng theo cấp số nhân** là O(1) khấu hao cho mỗi lần thêm, với các giả định thích hợp.
6. Đặt đúng giới hạn của kết luận O(1), kể cả khóa dài, khóa ác ý, xóa, tái băm và thao tác đòi độ trễ nghiêm ngặt.
7. Đọc, kiểm tra một cài đặt Python đơn giản và chọn cấu trúc phù hợp với yêu cầu thực tế.

## 1. Xác định đúng đại lượng đang đo

Giả sử một bảng băm lưu `n` cặp khóa–giá trị trong `m` bucket hoặc ô. Ta định nghĩa:

\[
n=\text{số mục đang lưu},\qquad
m=\text{số bucket/ô đã cấp phát},\qquad
\alpha=\frac{n}{m}.
\]

`\alpha` là **hệ số tải (*load factor*)**.

- Với **separate chaining**, một bucket có thể giữ nhiều mục, nên `\alpha` có thể lớn hơn 1.
- Với **open addressing** lưu trực tiếp mỗi mục trong một ô, thông thường cần `n < m` để còn ô trống; nhiều cách cài đặt giữ `\alpha` dưới một ngưỡng nhỏ hơn 1.
- Khi xóa theo cơ chế *tombstone*, số ô không thể coi là chưa sử dụng có thể lớn hơn `n`. Chỉ nhìn `\alpha=n/m` có thể chưa mô tả đúng chi phí dò.

Ngoài `n` và `m`, còn có:

- `L`: độ dài khóa cần duyệt để tính hash hoặc so sánh, tính theo đơn vị mà hàm dùng.
- `b`: số mục trong bucket cần khảo sát ở một lần tra cứu chaining.
- `p`: số ô hoặc bước dò trong một lần tra cứu open addressing.

Một lần tra cứu không chỉ có phép tính `index = hash(key) % m`. Nó còn phải tính hash, tìm đúng ứng viên và **kiểm tra khóa bằng nhau**.

```mermaid
flowchart LR
    K["Khóa cần tra"] --> H["Tính mã băm"]
    H --> I["Tính chỉ số bucket"]
    I --> C["Xử lý va chạm / dò"]
    C --> E["So sánh khóa"]
    E --> R["Trả kết quả"]
```

Vì thế, khi tài liệu ghi “lookup O(1)”, câu hỏi đầu tiên phải là: **đã xem tính hash và equality là O(1) chưa, và giả định gì về số lần va chạm?**

## 2. Kỳ vọng, khấu hao, xấu nhất là ba phát biểu khác nhau

### 2.1. Expected time: trung bình theo nguồn ngẫu nhiên

Chi phí kỳ vọng có dạng:

\[
\mathbb{E}[T]=\sum_{\omega}\Pr(\omega)\,T(\omega).
\]

`\omega` là một kết quả của thí nghiệm ngẫu nhiên đã định nghĩa: chẳng hạn chọn hàm băm ngẫu nhiên từ một họ hàm, hoặc chọn khóa theo phân phối xác suất.

Ví dụ, **giữ cố định tập khóa** nhưng chọn hàm băm ngẫu nhiên từ họ có tính phân phối thích hợp. Khi đó `T` là biến ngẫu nhiên do lựa chọn hàm băm. Nếu kỳ vọng số mục cần kiểm tra trong bucket nhỏ, ta có thể nói tra cứu **O(1) kỳ vọng** với hệ số tải được khống chế.

**Không được hiểu “kỳ vọng” là cứ chạy chương trình nhiều lần rồi lấy trung bình, bất kể đầu vào và hash.** Nếu mỗi lần đều dùng cùng hàm băm kém trên cùng bộ khóa gây va chạm, chi phí trung bình thực nghiệm vẫn có thể rất lớn.

### 2.2. Amortized time: chia tổng chi phí cho chuỗi thao tác

Cho một chuỗi `q` thao tác có chi phí thực tế `c_1,\ldots,c_q`. Phân tích khấu hao chứng minh:

\[
\sum_{i=1}^{q}c_i=O(q)
\]

trong một mô hình và phạm vi thao tác xác định. Khi đó chi phí **khấu hao** là O(1) mỗi thao tác.

Không cần các thao tác xuất hiện ngẫu nhiên. Ví dụ, nếu bảng nhân đôi số bucket, đôi khi một lần chèn tốn Θ(n) vì phải **tái phân phối** n mục; nhưng nếu mỗi giai đoạn có đủ nhiều lần chèn rẻ, tổng chi phí tái phân phối qua n lần chèn vẫn O(n).

### 2.3. Worst-case time: tình huống tệ nhất của một thao tác

Một bảng chaining có thể gặp **n khóa khác nhau cùng bucket**. Khi tra khóa ở cuối bucket hoặc tra khóa không có, có thể phải so sánh **n mục**:

\[
T_{\text{lookup,worst}}(n)=\Theta(n)
\]

nếu mỗi phép hash và so sánh khóa có chi phí hằng số. Tăng số bucket chưa chắc giúp ích nếu **mọi khóa vẫn va chạm**.

Với open addressing, một lần dò có thể chạm tới **Θ(m) ô** trong trường hợp xấu nhất; nếu bảng giữ `m=\Theta(n)` thì cũng là Θ(n).

### Bảng đối chiếu

| Lăng kính | Nói về | Có cần xác suất không? | Có cho phép một lần đắt hơn O(1) không? |
|---|---|---|---|
| **Kỳ vọng** | Chi phí trung bình theo mô hình ngẫu nhiên | **Có**, phải xác định nguồn ngẫu nhiên | **Có** |
| **Khấu hao** | Tổng chi phí trên một chuỗi thao tác | **Không bắt buộc** | **Có** |
| **Xấu nhất** | Chi phí lớn nhất trong phạm vi xét | **Không** | Nếu yêu cầu O(1) xấu nhất thì **không** |

**Kỳ vọng và khấu hao không loại trừ nhau.** Một thao tác thêm mới có thể O(1) **kỳ vọng và khấu hao** khi cùng xét va chạm ngẫu nhiên và tái băm theo giai đoạn, trong khi chi phí **xấu nhất của một lần** vẫn O(n).

## 3. Vì sao tra cứu chaining có thể O(1) kỳ vọng?

**Separate chaining** giữ một chuỗi mục trong mỗi bucket. Quy trình tra cứu:

1. Tính `h(key)`.
2. Ánh xạ hash thành bucket index.
3. Duyệt các mục cùng bucket.
4. Kiểm tra equality của khóa để tìm đúng mục.

```text
m = 8 bucket

0: []
1: [("a", 10)] -> [("i", 20)] -> [("q", 30)]
2: []
3: [("z", 40)]
4: []
5: []
6: []
7: []

Tra "q" có thể phải so sánh 3 khóa trong bucket 1.
```

Với ví dụ này, `b=3` cho bucket 1. Nếu phần lớn bucket chỉ có vài mục, chi phí duyệt nhỏ. Nhưng ta cần một **giả định xác suất** để khẳng định điều đó bằng toán học.

### Giả định băm phân phối đều

Ở mức nhập môn, giả sử mỗi khóa được ánh xạ tương đối đều tới một trong `m` bucket; với các khóa khác nhau, xác suất rơi cùng một bucket là khoảng `1/m`. Những mô hình chặt chẽ hơn có thể dùng **họ hàm băm universal** và tính ngẫu nhiên khi chọn hàm.

Cho khóa cần tra là `x` và `n` khóa đã lưu. Với mỗi khóa lưu `k_j`, đặt biến chỉ báo:

\[
I_j=
\begin{cases}
1,& \text{nếu }k_j\text{ cùng bucket với }x,\\
0,& \text{ngược lại}.
\end{cases}
\]

Theo giả định:

\[
\mathbb{E}[I_j]=\Pr(I_j=1)\le\frac{1}{m}.
\]

Số ứng viên cần xét trong bucket là:

\[
X=\sum_{j=1}^{n} I_j.
\]

Nhờ **tính tuyến tính của kỳ vọng**:

\[
\mathbb{E}[X]
=\sum_{j=1}^{n}\mathbb{E}[I_j]
\le\frac{n}{m}=\alpha.
\]

Ta không cần các biến `I_j` hoàn toàn độc lập để sử dụng tính tuyến tính của kỳ vọng; chỉ cần cận xác suất va chạm thích hợp cho từng cặp.

Do còn vài bước cố định để truy cập bucket, tra cứu không thành công có chi phí kỳ vọng:

\[
\boxed{O(1+\alpha)}
\]

**sau khi** tính được mã băm và với phép so sánh khóa có chi phí được coi là hằng số. Tra cứu thành công có cận kỳ vọng cùng bậc O(1+`\alpha`) dưới giả định phân phối và cách chọn truy vấn phù hợp.

Khi giữ hệ số tải `\alpha ≤ C` với `C` là hằng số:

\[
\boxed{\mathbb{E}[T_{\text{lookup}}]=O(1).}
\]

Đây mới là cơ sở của lời nói “hash table lookup trung bình hằng số”.

### Điều gì xảy ra nếu giả định sai?

Nếu tất cả khóa bị ánh xạ vào một bucket, số phần tử trong bucket đó là `n`:

```text
bucket 0: [k1] -> [k2] -> [k3] -> ... -> [kn]
bucket 1: []
...
bucket m-1: []
```

Tra cứu một khóa nằm cuối chuỗi hoặc không tồn tại có thể tốn Θ(n), ngay cả khi `\alpha=n/m` nhỏ. **Hệ số tải thấp không cứu được hàm băm có va chạm tập trung**.

## 4. Trường hợp thành công, thất bại và phép so khóa

Hai loại tra cứu có chi phí khác nhau về hằng số:

- **Tra cứu thất bại:** thường phải xem hết các ứng viên trong bucket rồi mới kết luận khóa không tồn tại.
- **Tra cứu thành công:** có thể dừng khi gặp đúng khóa; số phần tử phải kiểm tra phụ thuộc vị trí của khóa trong chuỗi.

Dưới giả định phân phối đều và tìm kiếm trong một danh sách bucket, cả hai thường có kỳ vọng O(1+`\alpha`), nhưng **không nhất thiết có cùng số phép so sánh chính xác**.

Ngoài số lượng ứng viên, **chi phí mỗi lần so sánh** có thể lớn. Nếu khóa là chuỗi dài `L`, hai chuỗi có tiền tố chung dài có thể mất Θ(L) ký tự để xác định khác nhau. Một số bảng lưu mã băm của mục để loại sớm các khóa khác mã; nhưng **mã băm bằng nhau không chứng minh hai khóa bằng nhau**.

Ví dụ:

```python
class ConstantHash:
    def __init__(self, value: str) -> None:
        self.value = value

    def __hash__(self) -> int:
        return 0  # Cố tình tạo va chạm cho mọi khóa.

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, ConstantHash)
            and self.value == other.value
        )


a = ConstantHash("A")
b = ConstantHash("B")

assert a != b
assert hash(a) == hash(b)

d = {a: 10, b: 20}
assert d[a] == 10
assert d[b] == 20
```

Đoạn mã chỉ minh họa rằng hai khóa khác nhau có thể **chung hash** nhưng vẫn phải lưu được thành hai mục. Nó **không phải phép đo hiệu năng** của Python `dict` hoặc một bảo đảm chi tiết về số phép dò nội bộ.

## 5. Open addressing: hệ số tải làm thay đổi số bước dò

Trong **open addressing**, cặp `(key, value)` nằm trực tiếp trong các ô bảng. Nếu ô đầu tiên theo hash bị chiếm bởi khóa khác, bảng thử các ô tiếp theo theo quy tắc như **linear probing**, **quadratic probing** hoặc **double hashing**.

```text
m = 8

slot 0: empty
slot 1: key A         <- index ban đầu của cả A và B
slot 2: key B         <- B được đặt sau khi dò sang ô 2
slot 3: empty
...
```

Ở đây, chi phí còn phụ thuộc **độ dài dãy dò** `p`. Khi bảng càng đầy, ô trống càng hiếm và số bước dò có xu hướng tăng.

### Cận kỳ vọng trong mô hình uniform hashing lý tưởng

Với hệ số tải `0 < \alpha < 1` và giả định **uniform hashing** lý tưởng cho chuỗi dò, có các cận quen thuộc:

- Số phép dò kỳ vọng cho **tra cứu không thành công**:

\[
\mathbb{E}[P_{\text{unsuccessful}}]\le\frac{1}{1-\alpha}.
\]

- Số phép dò kỳ vọng cho **tra cứu thành công** trong mô hình chuẩn:

\[
\mathbb{E}[P_{\text{successful}}]
\le \frac{1}{\alpha}\ln\frac{1}{1-\alpha}.
\]

Các công thức mô tả một mô hình lý tưởng cho quá trình dò, **không phải bảo đảm chính xác cho mọi kiểu probing** và không mặc nhiên áp dụng cho bảng chứa nhiều tombstone.

| Hệ số tải \(\alpha\) | Cận dò thất bại \(1/(1-\alpha)\) | Cận dò thành công \(\ln(1/(1-\alpha))/\alpha\) |
|---:|---:|---:|
| 0,50 | 2,00 | khoảng 1,39 |
| 0,75 | 4,00 | khoảng 1,85 |
| 0,90 | 10,00 | khoảng 2,56 |

Khi `\alpha` tiến gần 1, cận tra cứu thất bại tăng mạnh. Vì vậy nhiều bảng open addressing chủ động **mở rộng trước khi gần đầy hoàn toàn**.

**Quan trọng:** linear probing có thể gặp **primary clustering**; kết quả thực có thể xấu hơn mô hình dò đều lý tưởng. Các chiến lược dò, hàm băm, xử lý xóa và bố trí cache ảnh hưởng mạnh tới chi phí. Không được gắn công thức uniform hashing vào mọi thư viện chỉ vì thư viện dùng open addressing.

### Trường hợp xấu nhất của probing

Một khóa có thể phải qua Θ(m) ô mới tìm thấy hoặc kết luận không có. Nếu `m=Θ(n)`, đó là Θ(n); nếu bảng giữ nhiều tombstone hoặc quá nhiều ô đã cấp phát so với số mục hiện tại, cận theo `m` diễn đạt đúng hơn cận theo `n`.

## 6. Mở rộng bảng: vì sao một lần chèn có thể Θ(n)?

Giả sử bảng chaining ban đầu có 4 bucket và quy tắc mở rộng là:

> Nếu thêm một khóa mới làm hệ số tải vượt `3/4`, **nhân đôi số bucket** rồi phân phối lại các mục hiện có.

Với capacity `m=4`, sau 3 mục ta có tải `3/4`. Để chèn mục thứ tư, bảng chuyển từ 4 sang 8 bucket, phân phối lại 3 mục cũ. Với capacity 8, chèn mục thứ 7 lại khiến tải dự kiến vượt `3/4`; bảng nhân đôi lên 16 và phân phối lại 6 mục cũ.

```text
Số mục trước khi resize:      3       6       12       24      ...
Capacity trước khi resize:    4       8       16       32      ...
Capacity sau khi resize:      8      16       32       64      ...
```

Một lần resize có thể yêu cầu:

1. Cấp phát mảng bucket mới, kích thước tỷ lệ với `m`.
2. Duyệt `n` mục cũ và xác định bucket theo capacity mới.
3. Đưa mỗi mục vào bucket mới.
4. Thay vùng lưu trữ cũ bằng vùng mới và cập nhật metadata.

Với `n=Θ(m)` ở ngưỡng resize, nếu mỗi mục có mã băm đã lưu hoặc tính hash tốn O(1), việc tạo bảng mới và tái phân phối có chi phí **Θ(n)**. Vì vậy thao tác chèn kích hoạt resize có chi phí thực tế **không phải O(1) trong trường hợp xấu nhất**.

Trong open addressing, các mục cũng cần được bố trí lại theo đường dò của capacity mới. Kỹ thuật và chi phí cụ thể có thể khác, nhưng việc mở rộng thường không miễn phí.

## 7. Chứng minh khấu hao O(1) cho resize theo cấp số nhân

Giả sử thực hiện `N` lần **chèn khóa mới**, bắt đầu từ bảng nhỏ, không xóa, với các giả định:

- Capacity mỗi lần đầy ngưỡng tăng theo một **hệ số cố định lớn hơn 1**, ví dụ nhân đôi.
- Bảng giữ tải trong khoảng phù hợp, mỗi đợt resize được kích hoạt khi có Θ(m) mục trong capacity `m`.
- Khởi tạo bucket và di chuyển **mỗi mục** mất O(1) trong mô hình đang xét (có thể lưu lại mã băm).
- Xét riêng **phần chi phí tái cấp phát/tái phân phối**, chưa gộp tác động va chạm của thao tác tìm vị trí.

Các đợt resize có capacity trước resize lần lượt:

\[
m_0,\ 2m_0,\ 4m_0,\ldots,2^r m_0.
\]

Chi phí mỗi đợt tỷ lệ với capacity hiện tại, vì số mục tại ngưỡng tải cũng tỷ lệ với capacity. Tổng:

\[
C_{\text{resize}}(N)
=O(m_0+2m_0+4m_0+\cdots+2^r m_0).
\]

Đây là cấp số nhân:

\[
m_0(1+2+\cdots+2^r)
=m_0(2^{r+1}-1)
=O(2^r m_0).
\]

Vì lần resize cuối chỉ có thể xảy ra sau khi đã chèn Θ(\(2^r m_0\)) mục, ta có \(2^r m_0=O(N)\). Do đó:

\[
\boxed{C_{\text{resize}}(N)=O(N).}
\]

Nếu mỗi lần thêm bình thường ngoài resize có O(1) chi phí trong mô hình, tổng chi phí chèn và tái phân phối là:

\[
T(N)=O(N)+O(N)=O(N).
\]

Chia cho số lần thêm:

\[
\boxed{\text{Chi phí tái phân phối khấu hao trên mỗi chèn}=O(1).}
\]

### Chứng minh theo cách “trả trước”

Giữa hai lần nhân đôi liên tiếp phải có Θ(m) lần thêm mới. Có thể tính mỗi lần thêm một khoản **tín dụng hằng số** để trả cho lần resize kế, vốn phải chuyển Θ(m) mục. Những lần chèn rẻ trả trước cho lần đắt.

Giống cách mảng động nhân đôi capacity, đây là bảo đảm về **tổng chi phí**. Nó **không cam kết** lần chèn kích hoạt resize hoàn tất trong thời gian hằng số.

### Cảnh báo về chi phí tính mã băm

Nếu mã băm không được lưu lại, phải **tính lại từ khóa** trong quá trình phân phối. Với khóa dài `L_j`, chi phí cho một mục có thể là O(\(L_j\)), không còn là O(1). Cận khấu hao O(1) cho **việc di chuyển một mục** ở trên chỉ đúng khi chi phí xử lý mỗi mục được coi là hằng số.

Tương tự, kết luận **tổng thời gian chèn O(N)** còn cần giả định việc giải quyết va chạm trong mỗi lần chèn có chi phí O(1) phù hợp. Nếu mọi khóa đổ vào cùng một bucket, các lần kiểm tra để chèn khóa mới có thể cộng thành Θ(\(N^2\)) **dù phần resize riêng vẫn chỉ O(N)**.

## 8. Hai bảo đảm độc lập nhưng có thể kết hợp

Ta có thể tưởng tượng tổng chi phí một thao tác chèn là:

\[
c_i
=c_{\text{hash},i}
+c_{\text{collision},i}
+c_{\text{resize},i}
+c_{\text{bookkeeping},i}.
\]

Mỗi khoản có phân tích riêng:

| Thành phần | Điều kiện cho chi phí tốt | Bảo đảm thích hợp |
|---|---|---|
| Tính hash khóa | Khóa có độ dài bị chặn, hoặc mã hash đã được cache an toàn | O(1) theo khóa; nếu khóa dài L thường là O(L). |
| Tìm bucket/đường dò | Phân phối hash tốt, hệ số tải được kiểm soát | **O(1) kỳ vọng** theo số mục. |
| Phân phối lại khi resize | Capacity tăng theo hệ số cố định; mỗi mục chuyển với chi phí bị chặn | **O(1) khấu hao** trên chuỗi thêm mới. |
| Một lần lookup ở bộ khóa đối kháng | Nhiều va chạm, không có bảo vệ trường hợp xấu nhất | **O(n)** chaining hoặc **O(m)** probing có thể xảy ra. |
| Một lần insert ngay mốc resize | Phải chuyển nhiều mục | **Θ(n)** phần resize trong lần gọi đó. |

Nếu **vừa** có phân phối khóa/hàm băm phù hợp **vừa** có resize theo cấp số nhân, có thể suy ra rằng một chuỗi N lần chèn khóa mới có **tổng thời gian kỳ vọng O(N)** trong mô hình hash/equality O(1). Nói ngắn gọn, chi phí thao tác có thể **O(1) kỳ vọng khấu hao**.

Nhưng đó **không** phải O(1) xấu nhất cho từng lệnh, cũng **không** phải bảo đảm độc lập với cách hash và loại khóa.

### Một ví dụ đối lập

Giả sử `N=1000` khóa, hệ số tải được giữ dưới 0,75:

- **Trường hợp phân phối tốt:** các bucket phần lớn ngắn; chèn/tra cứu thường nhanh, tổng resize trải trên nhiều chèn mới.
- **Trường hợp mọi khóa cùng hash:** dù bảng đã tăng rất lớn, tất cả mục vẫn trong một chuỗi; chèn khóa mới phải tìm trùng trong chuỗi dài dần, gây tổng Θ(\(N^2\)) so sánh khóa trong cài đặt chaining duyệt để kiểm tra khóa trùng.

**Resize giải quyết vấn đề bảng quá chật trung bình; nó không sửa được một hàm băm cố tình đưa mọi khóa về cùng một bucket.**

## 9. Ví dụ Python: đo riêng va chạm và công việc resize

Để quan sát mà không phụ thuộc chi tiết bên trong `dict`, ta xây một bảng băm **dạy học** cho khóa số nguyên. Hàm băm được chọn cố ý đơn giản:

\[
h(k)=k,\quad index(k)=k\bmod m.
\]

Python trả chỉ số không âm khi lấy dư với `m>0`, kể cả khóa nguyên âm. Hàm này **không bảo vệ đầu vào đối kháng**; nó giúp tạo va chạm dự đoán được.

```python
class IntChainedMap:
    """Bảng chaining minh họa; không dùng thay cho dict sản phẩm."""

    def __init__(self, initial_capacity: int = 4) -> None:
        if initial_capacity < 1:
            raise ValueError("capacity phải dương")
        self._buckets: list[list[tuple[int, int]]] = [
            [] for _ in range(initial_capacity)
        ]
        self._size = 0
        self.resize_moves = 0  # Chỉ đếm các mục được chuyển khi resize.

    def __len__(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    def _index(self, key: int) -> int:
        return key % self.capacity

    def _grow(self) -> None:
        old = self._buckets
        self._buckets = [[] for _ in range(2 * len(old))]

        for bucket in old:
            for key, value in bucket:
                self._buckets[self._index(key)].append((key, value))
                self.resize_moves += 1

        # Số khóa logic không thay đổi.
        # Không cần so equality khi chuyển mục đã biết là duy nhất.

    def put(self, key: int, value: int) -> None:
        bucket = self._buckets[self._index(key)]

        # Cập nhật giá trị nếu khóa đã tồn tại.
        for pos, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[pos] = (key, value)
                return

        # Chỉ mở rộng trước khi chèn một khóa thật sự mới.
        if 4 * (self._size + 1) > 3 * self.capacity:
            self._grow()
            bucket = self._buckets[self._index(key)]

        bucket.append((key, value))
        self._size += 1

    def get_with_checks(self, key: int) -> tuple[int, int]:
        """Trả về (value, số lần so khóa); lỗi nếu không có khóa."""
        checks = 0
        for stored_key, value in self._buckets[self._index(key)]:
            checks += 1
            if stored_key == key:
                return value, checks
        raise KeyError(key)

    def remove(self, key: int) -> int:
        bucket = self._buckets[self._index(key)]
        for pos, (stored_key, value) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(pos)
                self._size -= 1
                return value
        raise KeyError(key)

    def max_chain_length(self) -> int:
        return max(len(bucket) for bucket in self._buckets)


table = IntChainedMap(initial_capacity=4)

# Ba khóa khác nhau cùng bucket 0 khi m=4.
for k in (0, 4, 8):
    table.put(k, k + 100)

assert table.capacity == 4
assert table.max_chain_length() == 3
assert table.get_with_checks(8) == (108, 3)

# Chèn mục thứ 4 kích hoạt resize 4 -> 8.
table.put(12, 112)
assert table.capacity == 8
assert table.resize_moves == 3   # 3 mục cũ được chuyển.

# Cập nhật khóa cũ không tăng size và không resize.
table.put(4, 400)
assert len(table) == 4
assert table.get_with_checks(4)[0] == 400

# Resize thứ hai 8 -> 16 khi chèn mục thứ 7.
for k in (16, 20, 24):
    table.put(k, k + 100)

assert table.capacity == 16
assert table.resize_moves == 9  # 3 + 6
assert len(table) == 7

assert table.remove(0) == 100
assert len(table) == 6
```

### Đọc kết quả đúng cách

Mã minh họa cho thấy:

- Khi `m=4`, các khóa `0, 4, 8` chung bucket dù chúng là các khóa khác nhau; tra cứu khóa `8` phải so tới 3 mục.
- Khi thêm khóa thứ tư, bảng chuyển 3 mục sang 8 bucket. **Lần thêm đó tốn thêm công việc resize**.
- Khi thêm khóa thứ bảy, bảng chuyển 6 mục. Tổng số mục di chuyển qua hai lần resize là `3+6=9`, phù hợp cấp số nhân.
- `resize_moves` chỉ đo **số mục chuyển do tăng bảng**, không đo thời gian CPU, chi phí so sánh, cấp phát danh sách hay chi phí băm.

Ví dụ dùng khóa nguyên với hash nhận dạng, **không** tạo bằng chứng thống kê rằng mã băm có phân phối đều. Nếu muốn khảo sát giả định kỳ vọng, phải nêu rõ phân phối khóa/hàm băm, thực hiện nhiều phép thử và kiểm tra đặc tính va chạm. Theo yêu cầu bài học, đây là mã giải thích cơ chế, không phải bộ benchmark.

## 10. Worst-case không chỉ do va chạm: khóa, resize và xóa

### Khóa dài

Với khóa chuỗi dài `L`, việc tính hash lần đầu thường cần duyệt O(L) đơn vị đầu vào. Trong bảng chaining có n khóa cùng bucket và mỗi lần so khóa cần tới Θ(L) ký tự, một tra cứu xấu nhất có thể tốn:

\[
O(L+nL)=O(nL)
\]

trong mô hình so sánh chuỗi có tiền tố dài. Nếu mã băm đã được cache và khóa cho phép so equality nhanh, chi phí thực có thể khác; **phải mô tả thao tác cụ thể**.

### Resize

Ngay cả khi không va chạm, một lần chèn kích hoạt mở rộng vẫn có thể mất Θ(n) để tạo bộ bucket mới và phân phối n mục. Điều này không bị che khuất bởi nhận định “trung bình O(1)”.

### Xóa trong chaining

Tra khóa cần xóa thường phải tìm đúng mục trong bucket, có chi phí O(1+`\alpha`) kỳ vọng dưới giả định thích hợp, O(n) xấu nhất. Nếu bucket được cài bằng **Python list**, `pop(i)` ở giữa có thể phải dịch các phần tử còn lại của bucket. Nếu dùng danh sách liên kết và đã có nút trước, bước unlink O(1), nhưng việc tìm nút trước vẫn có thể tốn O(b).

### Xóa trong open addressing

Nếu xóa ô và đánh dấu nó như **ô chưa từng dùng**, việc tra cứu khóa nằm sau đó trên cùng đường dò có thể dừng sớm và trả sai. Nhiều cài đặt dùng:

- **Tombstone:** đánh dấu ô đã xóa để giữ đường dò cho lookup; chèn có thể tái sử dụng theo quy tắc.
- **Backward-shift deletion** hoặc cơ chế di chuyển cụ thể: tái sắp xếp các mục còn lại theo bất biến của chiến lược dò.
- **Tái dựng bảng:** dọn tombstone hoặc thu gọn khi đạt ngưỡng.

Tombstone tích lũy khiến chi phí dò tăng dù số mục `n` đã giảm. Vì vậy, đánh giá hiệu năng cần theo dõi cả ô bị chiếm/tombstone, không chỉ `\alpha=n/m`.

## 11. Thu nhỏ bảng, dao động và chi phí khấu hao

Khi xóa nhiều phần tử, bảng có thể giữ capacity lớn hơn nhu cầu. Nếu không thu nhỏ, chi phí bộ nhớ phụ thuộc vào **đỉnh số mục từng lưu**, không chỉ số mục hiện tại.

Nhưng thu nhỏ quá sớm cũng có vấn đề. Giả sử cứ mỗi lần tải vừa thấp hơn một ngưỡng thì giảm capacity một nửa, rồi ngay sau đó một lần chèn làm bảng vượt ngưỡng mở rộng. Nếu hai ngưỡng quá sát, bảng có thể **mở rộng – thu nhỏ – mở rộng** quanh cùng số mục, tái phân phối nhiều lần.

Một chính sách có **độ trễ ngưỡng (*hysteresis*)** dùng:

- Ngưỡng tải trên để **mở rộng**.
- Ngưỡng tải dưới **thấp hơn đáng kể** để thu nhỏ hoặc dọn bảng.
- Capacity tối thiểu để tránh thu nhỏ vô hạn.

Khoảng cách giữa hai ngưỡng giúp có nhiều thao tác rẻ xen giữa hai lần tái phân phối đắt, cho phép xây dựng chứng minh khấu hao phù hợp. **Không được tự tuyên bố mọi bảng băm đều có O(1) khấu hao khi vừa chèn vừa xóa** nếu chưa biết chính sách resize, tombstone, phần dữ liệu được chuyển và hợp đồng thao tác.

## 12. Đối kháng và độ tin cậy của bảo đảm kỳ vọng

Giả định hàm băm cho phân phối tốt có thể phù hợp với dữ liệu thông thường, nhưng không tự bảo vệ trước **đầu vào có chủ đích**. Nếu đối thủ tạo được nhiều khóa rơi cùng bucket, có thể gây **hash-flooding**: tra cứu/chèn trở nên đắt, thậm chí tổng chèn n khóa tốn Θ(\(n^2\)) trong chaining phải so khóa ở chuỗi dài.

Các hướng giảm rủi ro tùy hệ thống:

- **Hàm băm có seed ngẫu nhiên/bí mật** để khó dự đoán va chạm từ bên ngoài. Đây là giảm rủi ro, không phải chứng minh loại bỏ worst-case.
- **Băm tốt cho tập khóa thực tế** và hệ số tải phù hợp.
- **Giới hạn số khóa, độ dài khóa, tài nguyên hoặc tốc độ yêu cầu** từ nguồn không tin cậy.
- **Cấu trúc bucket có cận xấu nhất tốt hơn**, chẳng hạn dùng cây cân bằng cho bucket đông nếu khóa có quan hệ thứ tự và triển khai hỗ trợ.
- **Theo dõi độ sâu dò và độ dài bucket**, phát hiện tình trạng phân phối bất thường.

Với chaining nếu bucket được chuyển thành cây cân bằng và các khóa có thể so sánh thứ tự theo quy tắc thích hợp, việc tìm kiếm trong một bucket đông có thể đạt O(log n) thay vì O(n), nhưng việc xây dựng/chuyển đổi có chi phí, và **không phải mọi runtime đều thực hiện như vậy**.

### Trường hợp cần độ trễ chặt chẽ

Một chương trình điều khiển có hạn chót nghiêm ngặt không thể chỉ dựa vào “lookup kỳ vọng O(1)” hoặc “insert khấu hao O(1)”. Vẫn tồn tại:

- Lần dò rất dài khi có va chạm.
- Lần chèn kích hoạt resize O(n).
- Chi phí cấp phát, giải phóng hoặc tạm dừng của runtime.

Nếu cần **cận xấu nhất dự đoán được**, có thể xem xét cây cân bằng O(log n), cấu trúc có dung lượng cố định và chính sách xử lý tràn rõ ràng, hoặc những biến thể bảng băm/hệ thống phân bổ công việc tăng trưởng theo từng bước với bảo đảm phù hợp. Cần phân biệt **cận thuật toán** với bảo đảm thời gian chạy thực tế trên phần cứng.

## 13. Đọc đúng bảng độ phức tạp

Với khóa có hash và equality O(1), và m được duy trì tương ứng với n ở mức tải hợp lý:

| Hoạt động | Separate chaining: kỳ vọng | Separate chaining: xấu nhất | Ghi chú |
|---|---|---|---|
| Tra cứu khóa đã có | O(1) | O(n) | Phân phối tốt so với mọi khóa cùng bucket. |
| Tra cứu khóa không có | O(1) | O(n) | Có thể phải kiểm tra hết chuỗi bucket. |
| Chèn khóa mới, không resize | O(1) | O(n) nếu phải tìm trùng qua bucket dài | Nếu API cho phép chèn mục đã biết là mới không cần tìm trùng thì bước chèn liên kết có thể O(1). |
| Cập nhật khóa đã có | O(1) | O(n) | Phải tìm đúng khóa. |
| Xóa theo khóa | O(1) | O(n) | Chưa cộng riêng chi phí của kiểu bucket. |
| Chèn đúng lúc resize | Không O(1) cho riêng lần đó | O(n) cho resize, có thể cộng chi phí va chạm | Resize là công việc theo lô. |
| Resize trải trên chuỗi N lần chèn mới | O(1) **khấu hao** cho riêng phần tái phân phối | Một lần resize vẫn Θ(n) | Nếu mỗi mục chuyển O(1), m tăng theo cấp số nhân. |

Với **open addressing**, trong mô hình probing tốt và hệ số tải thấp, lookup/insert/delete có thể có **O(1) kỳ vọng**; một thao tác đơn có thể tới Θ(m) bước dò. Chi phí xóa và số ô tombstone phải xét theo thiết kế cụ thể.

Cần lưu ý một cột “O(1) kỳ vọng” và một cột “O(n) xấu nhất” có thể **đồng thời đúng** cho cùng một thao tác. Chúng không mâu thuẫn vì trả lời hai câu hỏi khác nhau.

### So với các cấu trúc dữ liệu khác

| Cấu trúc | Tra cứu theo khóa/chỉ số | Tính chất đáng chú ý |
|---|---|---|
| **Mảng** | O(1) khi đã có chỉ số hợp lệ | Không cần hash; khó tra khóa bất kỳ nếu chưa có ánh xạ. |
| **Bảng băm** | Thường O(1) kỳ vọng theo khóa | Không giữ thứ tự sắp xếp theo khóa; phụ thuộc phân phối và tải. |
| **Cây tìm kiếm nhị phân cân bằng** | O(log n) xấu nhất với phép so sánh O(1) | Hỗ trợ thứ tự, min/max và truy vấn khoảng giá trị. |
| **Danh sách liên kết** | O(n) khi tìm theo khóa | Chèn/xóa ở nút đã biết có thể O(1); không trực tiếp cho lookup nhanh. |
| **Trie** | Theo độ dài khóa L và biểu diễn cạnh | Tốt với tiền tố khi chọn kiểu trie phù hợp; tiêu thụ metadata theo cấu trúc. |

Không có lựa chọn “nhanh nhất” cho mọi bài toán. Nếu tra cứu kỳ vọng tốt là đủ, hash table thường hợp lý. Nếu yêu cầu **thứ tự** hoặc **cận xấu nhất rõ ràng**, cây cân bằng có thể phù hợp hơn.

## 14. Quy trình phân tích thực tế

Khi đọc một lời khẳng định về hiệu năng bảng băm hoặc chuẩn bị đánh giá thiết kế, hãy lần lượt kiểm tra:

1. **Thao tác nào?** Lookup, insert, update, delete, enumerate, resize hay clear?
2. **Mô hình khóa nào?** Số nguyên, chuỗi dài, đối tượng có hash tùy chỉnh? Hash và equality tốn bao nhiêu?
3. **Hàm băm nào?** Có phân phối phù hợp với workload không? Có đối thủ chọn khóa không?
4. **Xử lý va chạm ra sao?** Chaining, open addressing, probing gì, tombstone hay chuyển bucket sang cây?
5. **Hệ số tải được giới hạn thế nào?** Bao nhiêu bucket; khi nào tăng/giảm/dọn?
6. **Đang phát biểu expected, amortized hay worst-case?** Đừng thay thế một loại bảo đảm bằng loại khác.
7. **Có đòi hỏi độ trễ xấu nhất hoặc ngân sách RAM không?** Có thể chấp nhận lần resize dài hay không?
8. **Có nhiều luồng cùng sửa không?** An toàn đồng thời và tái phân phối nguyên tử theo API là vấn đề riêng.
9. **Có cần thứ tự sắp xếp hoặc tìm khoảng giá trị không?** Nếu có, hash table đơn thuần có thể không phù hợp.

Một bảng băm có hiệu năng tốt trên bộ dữ liệu nhỏ, ngẫu nhiên chưa chắc giữ được cùng chất lượng khi tải tăng, khóa thay đổi phân phối hoặc có tác nhân gửi khóa được tạo có chủ đích.

## 15. Những ngộ nhận phổ biến

1. **“Hash table luôn O(1).”** Không: O(1) thường là **kỳ vọng**, kèm điều kiện hash/equality và tải; worst-case có thể O(n).
2. **“Amortized O(1) tức 99% lời gọi chạy O(1).”** Không: amortized là cận tổng chi phí, không phải phần trăm hoặc xác suất.
3. **“Expected O(1) có nghĩa mọi tập khóa đều nhanh.”** Không: giả định phân phối không nhất thiết đúng với khóa ác ý.
4. **“Tăng gấp đôi bucket loại được mọi va chạm.”** Không: các khóa có cùng hash vẫn có thể nằm cùng bucket.
5. **“Một lần insert luôn O(1) nhờ resize khấu hao.”** Không: lần resize có thể Θ(n).
6. **“Hash string dài là O(1) vì số trả về chỉ 64 bit.”** Không: để tạo mã, hàm có thể cần đọc Θ(L) ký tự.
7. **“Hệ số tải thấp bảo đảm lookup nhanh.”** Không: nếu hash đưa mọi khóa về một bucket thì chaining vẫn có thể Θ(n).
8. **“Open addressing có cận uniform hashing cho mọi linear probing.”** Không: linear probing có clustering và cách dò thực tế khác giả định lý tưởng.
9. **“Xóa là đưa ô về rỗng ngay.”** Với open addressing, xóa sai cách có thể làm đứt đường dò; cần tombstone hoặc thuật toán xóa hợp lệ.
10. **“Tombstone không ảnh hưởng độ phức tạp.”** Nhiều tombstone có thể kéo dài dãy dò ngay cả khi n nhỏ.
11. **“O(1) kỳ vọng tra cứu và O(1) khấu hao resize là một chứng minh.”** Không: một bên dựa phân phối xác suất, bên kia dựa tổng số lần tái phân phối.
12. **“Có thể lấy benchmark trung bình để chứng minh worst-case.”** Không: benchmark là quan sát hữu hạn, không chứng minh cận cho mọi đầu vào.
13. **“Cùng hash là cùng khóa.”** Không: phải kiểm tra equality; collision là tình huống hợp lệ.
14. **“Thay đổi khóa sau khi chèn không sao.”** Nếu hash/equality của khóa thay đổi trong lúc nằm trong bảng, tra cứu có thể sai.
15. **“Dùng mã băm runtime làm định danh bền vững.”** Không nên vì hash có thể va chạm hoặc thay đổi giữa tiến trình/phiên bản.

## 16. Bài tập tự kiểm tra

**Câu 1.** Giải thích bằng một câu cho từng khái niệm **O(1) kỳ vọng**, **O(1) khấu hao**, **O(1) xấu nhất**. Có thể một thao tác là O(1) kỳ vọng và O(n) xấu nhất cùng lúc không?

**Câu 2.** Bảng chaining chứa `n=120` khóa trong `m=160` bucket. Hệ số tải là bao nhiêu? Với giả định xác suất mỗi khóa khác cùng bucket với khóa tra là `1/m`, kỳ vọng số ứng viên va chạm xấp xỉ bao nhiêu?

**Câu 3.** Một bảng chaining có 100 khóa nhưng tất cả cùng hash. Với lookup một khóa không có và mỗi phép so sánh O(1), độ phức tạp là gì? Việc tăng từ 128 lên 256 bucket có nhất thiết cải thiện tình hình không?

**Câu 4.** Trong mô hình open addressing uniform hashing, nếu `\alpha=0,9`, cận số bước dò kỳ vọng của lookup **không thành công** là bao nhiêu? Nếu `\alpha=0,5` thì sao?

**Câu 5.** Bảng có capacity 4, mở rộng gấp đôi khi một khóa mới làm tải vượt 0,75. Khi chèn lần lượt 13 khóa khác nhau, những lần mở rộng nào xảy ra, và tổng số mục cũ phải chuyển là bao nhiêu (không tính cấp phát bucket)?

**Câu 6.** Vì sao tổng chi phí resize là O(N) qua N lần chèn mới mà một lần chèn vẫn có thể tốn Θ(N)?

**Câu 7.** Nếu hàm hash của khóa chuỗi cần O(L) và equality cũng có thể O(L), vì sao tuyên bố “lookup O(1)” phải có điều kiện bổ sung?

**Câu 8.** Một bảng open addressing có m=1000 ô, chỉ còn n=100 mục nhưng phần lớn ô đã từng được dùng và chứa tombstone. Tại sao không thể dựa riêng vào `\alpha=0,1` để bảo đảm ít bước dò?

**Câu 9.** Hãy cho ví dụ về một cách cài đặt bảng băm có **resize O(1) khấu hao theo mục**, nhưng tổng thời gian chèn N khóa vẫn O(\(N^2\)).

**Câu 10.** Một ứng dụng cần truy vấn khóa theo khoảng `[a,b]` với bảo đảm trường hợp xấu nhất O(log n) cho mỗi phép tìm điểm. Nên chọn bảng băm thường hay cây tìm kiếm cân bằng? Vì sao?

**Câu 11.** Nếu hệ thống nhận khóa từ người dùng không tin cậy, liệt kê ít nhất ba biện pháp giảm rủi ro hash-flooding. Việc chọn hash ngẫu nhiên có biến worst-case thành O(1) tuyệt đối không?

### Gợi ý đáp án

1. **Kỳ vọng:** trung bình theo mô hình xác suất đã định nghĩa. **Khấu hao:** tổng chi phí trên chuỗi chia cho số thao tác. **Xấu nhất:** cận cho tình huống khó nhất. Có, expected O(1) và worst-case O(n) có thể đồng thời đúng.
2. `\alpha=120/160=0,75`. Theo giả định, số khóa khác cùng bucket có kỳ vọng khoảng `n/m=0,75` (hoặc gần `(n-1)/m` khi khóa tra đã nằm trong bảng).
3. Lookup không thành công phải kiểm tra đến 100 khóa, tức Θ(n). Tăng bucket không chắc cải thiện nếu hash của tất cả khóa vẫn đưa về một bucket.
4. Với `\alpha=0,9`: cận `1/(1-0,9)=10` bước. Với `\alpha=0,5`: cận 2 bước, theo mô hình uniform hashing lý tưởng.
5. Mở rộng `4→8` trước khi thêm khóa thứ 4 (chuyển 3 mục), `8→16` trước khóa thứ 7 (chuyển 6), `16→32` trước khóa thứ 13 (chuyển 12). Tổng mục chuyển `3+6+12=21`.
6. Các đợt resize theo cấp số nhân, tổng công việc từ những đợt có kích thước nhỏ tới lớn là O(N). Nhưng đợt cuối vẫn có thể chuyển Θ(N) mục **trong một lệnh**.
7. Mỗi phép tính hash hoặc so sánh toàn khóa có thể cần đọc Θ(L) dữ liệu. “Lookup O(1)” thường tính theo số mục và giả định thao tác trên khóa có chi phí hằng số, hoặc tính O(L) riêng.
8. Tombstone có thể khiến thuật toán phải dò qua nhiều ô trước khi gặp ô chưa từng dùng; n/m không thể hiện lượng tombstone hoặc độ dài cụm dò. Cần dọn/tái xây bảng theo chính sách phù hợp.
9. Tất cả N khóa cố tình có cùng hash và được chèn bằng chaining phải tìm khóa trùng qua chuỗi dài dần: tổng so sánh `1+2+\cdots+(N-1)=Θ(N²)`, dù phần tái phân phối lúc nhân đôi chỉ O(N).
10. **Cây tìm kiếm cân bằng** phù hợp hơn vì duy trì thứ tự, hỗ trợ tra cứu O(log n) xấu nhất và truy vấn khoảng có thể bắt đầu từ vị trí cận. Hash table không duy trì thứ tự khóa tự nhiên.
11. Ví dụ dùng hash có seed bí mật/ngẫu nhiên, giới hạn đầu vào hoặc tài nguyên, theo dõi bucket quá dài, chuyển bucket đông sang cấu trúc có cận tốt hơn. **Không**: ngẫu nhiên hóa chỉ thay đổi mô hình xác suất/rủi ro, không xóa hoàn toàn worst-case.

## Ghi nhớ

Một bảng băm có thể có **tra cứu O(1) kỳ vọng** khi khóa được băm/phân bố tốt và hệ số tải được kiểm soát; **chi phí mở rộng O(1) khấu hao cho mỗi chèn mới** khi capacity tăng theo cấp số nhân; đồng thời vẫn có **tra cứu O(n) xấu nhất** trong chaining hoặc **O(m) bước dò xấu nhất** với open addressing.

Ba phát biểu này **không mâu thuẫn**. Chúng đo những khía cạnh khác nhau: **phân phối va chạm**, **tổng công việc tái phân phối**, và **một tình huống khó nhất**. Khi chọn bảng băm cho bài toán thực, phải cộng chi phí tạo hash/equality của khóa, xét phương pháp xử lý va chạm, xóa, resize, độ trễ và mức độ tin cậy của đầu vào — không được biến “O(1)” thành một cam kết tuyệt đối.
