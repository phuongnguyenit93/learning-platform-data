# Tấn công gây va chạm và vai trò của ngẫu nhiên hóa hàm băm

> **Chương:** Bảng băm  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Bảng băm (*hash table*) thường được chọn để cài tập hợp (*set*) và ánh xạ khóa–giá trị (*map*) vì tra cứu, thêm và xóa theo khóa có thể đạt **`O(1)` kỳ vọng**. Kết luận quen thuộc này dựa trên những điều kiện về chất lượng hàm băm, số bucket, hệ số tải và mô hình đầu vào. Khi một tác nhân có thể cố ý chọn nhiều khóa gây **va chạm**, thời gian xử lý có thể tăng mạnh, thậm chí tạo ra dạng từ chối dịch vụ gọi là **hash flooding**.

**Ngẫu nhiên hóa hàm băm** là một công cụ quan trọng để tránh cho đối tượng bên ngoài dễ dự đoán vị trí của khóa. Tuy nhiên, nó không làm va chạm biến mất, không tự đảm bảo chi phí xấu nhất `O(1)` và không thể thay thế giới hạn tài nguyên, cấu trúc xử lý va chạm hay thiết kế hệ thống an toàn.

Bài học xây dựng kiến thức từ cơ chế bucket, mô hình đối thủ, chứng minh chi phí đến các phương pháp phòng vệ. Ví dụ chỉ sử dụng **dữ liệu nhỏ, cục bộ, giả lập**, không thực hiện yêu cầu tới dịch vụ bên ngoài. Nội dung gắn với mục tiêu học phần `COMPUTER_SCIENCE_DATA_STRUCTURES`: hiểu **bất biến, thao tác, độ phức tạp thời gian và bộ nhớ** để chọn đúng giữa mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị.

## 1. Vì sao va chạm ảnh hưởng tới hiệu năng?

Giả sử một bảng băm có `m > 0` bucket và đang lưu `n` khóa khác nhau. Một hàm băm hoặc một bước ánh xạ mã băm đưa khóa `k` vào bucket:

\[
h(k)\in\{0,1,\ldots,m-1\}.
\]

Ví dụ, với `m=8` và `h(k)=k\bmod8`:

| Khóa | Bucket |
|---:|---:|
| 2 | 2 |
| 7 | 7 |
| 10 | 2 |
| 18 | 2 |

Các khóa `2,10,18` khác nhau nhưng cùng rơi vào bucket 2. Đây là **va chạm bucket** (*bucket collision*), không có nghĩa ba khóa bằng nhau.

Một bảng băm chính xác phải xử lý va chạm. Hai họ cách cài đặt phổ biến:

- **Separate chaining:** một bucket có thể chứa nhiều mục, chẳng hạn trong danh sách liên kết hoặc mảng nhỏ; phải so sánh khóa thật để tìm mục cần thao tác.
- **Open addressing:** mỗi slot giữ tối đa một mục; khi vị trí đầu bị chiếm, thuật toán thăm dò những slot tiếp theo theo quy tắc.

```text
Chaining, bucket 2:
bucket[2] → (2, A) → (10, B) → (18, C)

Open addressing (minh họa):
slot 2 chứa khóa 2
khóa 10 thử slot 2, rồi slot khác theo chuỗi probe
khóa 18 cũng thử theo quy tắc probe của nó
```

**Một va chạm riêng lẻ là bình thường.** Nếu `n>m`, theo nguyên lý Dirichlet, chắc chắn có va chạm khi ánh xạ `n` khóa vào `m` bucket. Vấn đề hiệu năng phát sinh khi quá nhiều khóa **tập trung** vào cùng bucket hoặc cùng chuỗi thăm dò.

### 1.1. Những bất biến không được hy sinh

Cơ chế xử lý va chạm vẫn phải giữ:

1. Mỗi khóa logic xuất hiện **một lần** trong map/set không hỗ trợ khóa trùng.
2. Nếu hai khóa được xem là bằng nhau thì cách tính hash của chúng phải tương thích: `a=b ⇒ H(a)=H(b)`.
3. Mã băm hoặc bucket giống nhau **không** cho phép kết luận hai khóa bằng nhau; phải kiểm tra equality.
4. Tra cứu, cập nhật và xóa phải tìm đúng mục sau các lần chèn/xóa/rehash.
5. Biến `size` phản ánh số mục thực, không phải số bucket hay số lần gọi thêm.

Một hàm băm được ngẫu nhiên hóa nhưng **vi phạm nhất quán với equality** vẫn khiến cấu trúc sai. Hiệu năng chỉ có ý nghĩa sau khi tính đúng đắn được bảo đảm.

## 2. Va chạm tình cờ khác tấn công gây va chạm

**Va chạm tình cờ** xảy ra do nhiều khóa tự nhiên có cùng bucket. Một bảng băm được thiết kế tốt phải chấp nhận và xử lý được tình huống này.

**Tấn công gây va chạm** (*collision attack* hoặc *hash flooding* trong ngữ cảnh bảng băm) xảy ra khi một đối tượng có thể chọn dữ liệu đầu vào nhằm làm số thao tác tra cứu/so sánh trong bucket hoặc chuỗi probe tăng bất thường.

Điểm khác biệt không nhất thiết nằm ở **nội dung một khóa cụ thể** mà ở khả năng **chủ động điều khiển một tập khóa** để tạo ra phân bố bất lợi cho cấu trúc.

### 2.1. Ví dụ giáo dục: công thức hash quá dễ dự đoán

Với `h(k)=k\bmod8`, các khóa `8,16,24,32` đều vào bucket 0:

```text
Khóa:       8     16     24     32
h(k):       0      0      0      0

bucket 0 → [8, 16, 24, 32]
bucket 1 → []
bucket 2 → []
...
bucket 7 → []
```

Đây là ví dụ số học nhỏ để **quan sát sự phân bố**, không phải phương pháp tổng quát tạo va chạm cho mọi thư viện hash. Một hàm băm thực tế có thể trộn bit, dùng hạt giống ngẫu nhiên, thay đổi kích thước bảng hoặc xử lý collision bằng cách khác.

Nếu tập dữ liệu tự nhiên chủ yếu chứa bội số của 8, hiện tượng trên cũng có thể xảy ra **không có kẻ tấn công**. Vì vậy cần phân biệt *nguyên nhân* (dữ liệu ngẫu nhiên, có cấu trúc hay bị chọn đối kháng) với *kết quả* (cụm va chạm).

### 2.2. Tại sao băm tất định có thể là điểm yếu?

Giả sử một dịch vụ dùng hàm `h` đã biết, không thay đổi giữa những lần tạo bảng. Nếu một bên có khả năng chọn nhiều khóa và biết được chúng được ánh xạ thế nào, người ấy có thể ưu tiên những khóa rơi vào một nhóm bucket nhỏ, làm hiệu năng tệ hơn trường hợp đầu vào phân tán đều.

Điều này không có nghĩa **mọi hàm băm tất định đều yếu như nhau**, hoặc dữ liệu do người dùng nhập luôn gây rủi ro. Mức độ rủi ro phụ thuộc:

- Bên ngoài có kiểm soát được **khóa** hay chỉ kiểm soát giá trị không dùng để hash?
- Hàm băm và cách chọn bucket có dễ dự đoán không?
- Bảng có nhận **khối lượng lớn** khóa trong cùng một yêu cầu/khoảng thời gian không?
- Chiến lược collision là chain tuyến tính, probing, hay có cơ chế chặn độ dài?
- Hệ thống có giới hạn số mục, kích thước đầu vào và thời gian xử lý không?

## 3. Phân tích chi phí khi nhiều khóa cùng bucket

Xét riêng một bảng **chaining với bucket lưu danh sách tuyến tính**, mỗi thao tác insert-if-absent phải xác minh khóa chưa có trước khi chèn. Giả sử `n` khóa khác nhau đều rơi vào cùng một bucket và thứ tự chèn không cho phép bỏ qua việc so sánh equality.

Khi chèn lần lượt:

```text
Khóa 1: so sánh với 0 mục có sẵn
Khóa 2: so sánh với 1 mục
Khóa 3: so sánh với 2 mục
...
Khóa n: so sánh với n-1 mục
```

Tổng số so sánh là:

\[
0+1+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Nếu giữ cùng bộ khóa trong bảng rồi thực hiện tra cứu một **khóa không có mặt** nhưng rơi vào bucket ấy, có thể phải xét `n` mục, tức `\Theta(n)` cho một lần tra cứu.

### 3.1. Giới hạn của lập luận trên

Kết luận `\Theta(n^2)` dùng **các giả định cụ thể**:

- Chaining có bucket là **cấu trúc tìm tuyến tính**.
- Mỗi lần insert kiểm tra trùng khóa bằng cách duyệt bucket.
- Các khóa được chọn sao cho vẫn rơi vào cùng bucket trong quá trình xét.
- Mỗi lần so sánh khóa có chi phí được coi là hằng số.
- Không có cơ chế thay bucket tuyến tính bằng cấu trúc hiệu quả hơn hoặc giới hạn số khóa.

Nếu bucket được chuyển thành một cây tìm kiếm cân bằng, hoặc có một chính sách xử lý va chạm khác, cận thời gian có thể thay đổi. Nếu bảng tăng kích thước và **rehash**, các khóa có thể được phân tán lại dưới quy tắc bucket mới.

Với **open addressing**, đầu vào gây nhiều collision có thể tạo chuỗi probe dài. Tuy nhiên không được bê nguyên công thức “một chain dài `n`” sang mọi loại probing; cần phân tích theo chuỗi thăm dò và hệ số tải của cách cài đặt cụ thể.

### 3.2. Chi phí thực tế có thể lớn hơn phép đếm bước

Nếu khóa là chuỗi rất dài, phép tính hash hoặc so sánh equality có thể tốn thời gian theo độ dài chuỗi. Nếu liên tục phân bổ nút, cấp lại bảng, hoặc có cache miss do các nút phân tán, độ trễ thực tế còn phụ thuộc bộ nhớ và phần cứng.

Bởi vậy, khi phân tích rủi ro, cần xét cả **số khóa `n`**, **độ dài khóa `L`**, **cách collision được xử lý**, và **độ trễ các bước cập nhật/rehash**, chứ không chỉ một công thức Big-O.

## 4. Mô hình đối thủ: kẻ tấn công biết và kiểm soát điều gì?

Muốn đánh giá ngẫu nhiên hóa, phải làm rõ nguồn ngẫu nhiên và những gì bên nhập dữ liệu có thể quan sát.

| Mô hình đầu vào | Đặc điểm | Ý nghĩa với phân tích |
|---|---|---|
| Dữ liệu tin cậy hoặc định sẵn | Khóa được tạo từ logic hệ thống, không có chủ đích làm hỏng hash | Đo phân bố thực tế và hiệu năng thông thường |
| Tập khóa cố định **trước khi chọn hash ngẫu nhiên** | Người chọn khóa không biết hàm cụ thể sẽ được chọn | Có thể áp dụng cận kỳ vọng trên phép chọn hàm từ họ phù hợp |
| Đối tượng biết một hàm băm tất định cố định | Có thể lựa chọn khóa dựa trên quy tắc hash đã biết | Một phân bố bình thường không chứng minh chống va chạm có chủ đích |
| Đối tượng **thích nghi** | Chọn khóa tiếp theo dựa trên phản hồi, thời gian hoặc dữ liệu đã quan sát | Một cận kỳ vọng chỉ đúng cho tập khóa cố định có thể không còn áp dụng |
| Đối tượng có thể suy ra/lấy được hạt giống | Ngẫu nhiên hóa trở nên dễ dự đoán | Cần đánh giá tính bí mật của seed và cơ chế quản lý khóa |

**Điểm khó:** một chứng minh xác suất có dạng “với mỗi **tập khóa cố định** `S`, kỳ vọng trên hàm băm được chọn ngẫu nhiên là tốt” không tự suy ra phát biểu “với một đối tượng được quan sát hash và **thích nghi chọn `S`**, kỳ vọng cũng tốt”.

Đó là hai mô hình xác suất khác nhau. Bất kỳ lời bảo đảm an toàn nào cũng cần nêu rõ giả định nào đang được dùng.

### 4.1. Độ trễ có thể làm lộ thông tin gián tiếp

Ngay cả khi chương trình không trả ra bucket index, sự khác nhau về thời gian xử lý có thể tiết lộ thông tin thống kê về tình trạng bảng hoặc số lần dò, tùy môi trường. Điều này **không có nghĩa** mọi API đều có lỗ hổng thực tế; mạng, bộ nhớ đệm và các công đoạn khác có thể gây nhiễu mạnh.

Vì vậy không nên lập luận rằng “không hiển thị hàm hash” là đủ để chống mọi đối tượng thích nghi. Nếu mức độ tin cậy cao được yêu cầu, cần các cơ chế phòng vệ và đánh giá phù hợp với mô hình đe dọa.

## 5. Ngẫu nhiên hóa hàm băm hoạt động theo ý tưởng nào?

Thay vì dùng mãi một hàm băm công khai cố định, chương trình có thể **chọn ngẫu nhiên một hàm** trong một họ hàm, thường tại lúc khởi tạo bảng hoặc tiến trình:

```text
Khởi tạo:
    chọn seed / tham số ngẫu nhiên r
    h_r(key) = hàm băm theo r

Khi thao tác:
    dùng cùng h_r cho insert, lookup, update, delete
    cho tới khi có quy trình rehash/đổi seed đúng
```

Điểm bảo vệ là bên chọn khóa khó **dự đoán trước** cách khóa sẽ rơi vào các bucket, nếu tham số có độ ngẫu nhiên và mức bảo vệ phù hợp.

### 5.1. Vì sao seed phải ổn định trong vòng đời bảng?

Nếu chèn một khóa theo `h_{r_1}` rồi tra cứu bằng `h_{r_2}` mà **không di chuyển lại các mục**, kết quả tra cứu có thể đi tới bucket khác và báo sai “không tồn tại”.

Vì vậy một bất biến cần có:

> Mọi khóa hiện đang lưu phải nằm tại vị trí hợp lệ theo **cùng quy tắc hash/probe hiện hành** của bảng.

Thay hạt giống hoặc thay số bucket phải đi kèm **rehash** những mục cần thiết, hoặc một cơ chế chuyển đổi trạng thái đảm bảo mọi mục vẫn tìm được.

### 5.2. Ngẫu nhiên hóa không xóa xác suất va chạm

Nếu có `m` bucket và `n>m` khóa khác nhau, va chạm **bắt buộc xảy ra**. Ngay khi `n≤m`, các vị trí ngẫu nhiên cũng có thể trùng nhau.

Ngẫu nhiên hóa không tạo ánh xạ một-một cho mọi tập khóa lớn. Vai trò của nó là **giảm khả năng một tập khóa đã được chọn trước có thể ép bảng vào phân bố xấu**, và cho phép phân tích kỳ vọng trong mô hình phù hợp.

### 5.3. Từ “random seed” đến “keyed hash”

Có hai ý tưởng cần tách biệt:

1. **Họ hash chọn ngẫu nhiên trong phân tích xác suất:** chứng minh một cận xác suất va chạm khi hàm được lấy ngẫu nhiên từ họ; mục tiêu chủ yếu là phân tích hiệu năng kỳ vọng.
2. **Hàm băm có khóa bí mật được thiết kế để chịu đầu vào đối kháng:** mục tiêu là khiến việc dự đoán/xây dựng va chạm hữu dụng trở nên khó dưới mô hình bảo mật, kể cả khi thuật toán công khai.

Một họ hàm *universal* đơn giản **không mặc nhiên là hàm băm mật mã an toàn**. Ngược lại, chỉ gắn một số seed vào một hàm có phân bố kém cũng không đủ chứng minh cận kỳ vọng mong muốn.

Trong thực tế, các cơ chế hash có khóa phù hợp cho khóa chuỗi từ bên ngoài (một họ ví dụ là **SipHash**) được dùng trong một số hệ sinh thái để giảm rủi ro hash flooding. Việc một runtime cụ thể có dùng nó hay không là chi tiết phiên bản/nền tảng; không nên tự giả định mọi `dict` hoặc `unordered_map` đều có bảo vệ giống nhau.

## 6. Universal hashing: từ một họ hàm tới cận va chạm

Gọi `\mathcal H` là họ các hàm ánh xạ khóa vào `m` bucket. Một định nghĩa **universal** thường dùng là:

\[
\forall x\ne y,\qquad
\Pr_{h\leftarrow\mathcal H}[h(x)=h(y)]\le\frac1m.
\]

Xác suất này lấy trên việc **chọn ngẫu nhiên `h`** từ họ hàm. Nó không nói mỗi tập khóa đã biết sẽ không va chạm, cũng không nói mọi hàm đơn lẻ trong họ đều phân bố đều.

### 6.1. Chứng minh cận kỳ vọng với một truy vấn không tồn tại

Giả sử tập khóa `S` chứa `n` khóa khác nhau và khóa truy vấn `q\notin S` **được cố định độc lập với phép chọn hàm băm**.

Đặt biến chỉ báo:

\[
X_k=
\begin{cases}
1,& h(k)=h(q),\\
0,&\text{ngược lại}.
\end{cases}
\]

Số khóa trong bảng va chạm với bucket truy vấn:

\[
C_q=\sum_{k\in S}X_k.
\]

Theo tính tuyến tính của kỳ vọng và tính universal:

\[
\mathbb E[C_q]
=\sum_{k\in S}\Pr[h(k)=h(q)]
\le\frac{n}{m}
=\alpha.
\]

Ở đây `\alpha=n/m` là hệ số tải.

Với **chaining tuyến tính** và chi phí tính hash/so sánh khóa được xem hằng số, tra cứu thất bại cần tìm bucket và so sánh các mục trong bucket ấy:

\[
\mathbb E[T_{\mathrm{miss}}]=O(1+\alpha).
\]

Nếu chính sách resize giữ `\alpha=O(1)`, ta có chi phí tra cứu thất bại **`O(1)` kỳ vọng** trong mô hình đã nêu.

### 6.2. Điều gì không nằm trong chứng minh?

Chứng minh trên **không** khẳng định:

- Mọi lần tra cứu riêng lẻ đều chạy `O(1)`.
- Một hàm `h` đã chọn có chất lượng tốt trên mọi tập khóa có thể tưởng tượng.
- Bảng chống được đối tượng **quan sát `h` rồi mới chọn khóa**.
- Mọi cách probing đều có cận trên tương tự chaining.
- Chi phí hash một khóa dài là hằng số.
- Rehash hoàn toàn miễn phí.

Muốn phân tích tra cứu **thành công** hoặc thời gian chèn của một bảng cụ thể, cần xem thêm cách tổ chức bucket, chính sách chèn, thứ tự khóa, resizing và mô hình chọn khóa. Tuy nhiên, cận số va chạm theo cặp là công cụ quan trọng cho các lập luận chi phí kỳ vọng.

### 6.3. Universal không đồng nghĩa độc lập hoàn toàn

Một họ universal chỉ đảm bảo cận xác suất **va chạm cặp khóa**. Mô hình *simple uniform hashing* lý tưởng thường giả định vị trí của các khóa được chọn **đều và độc lập**; mô hình ấy mạnh hơn yêu cầu universal.

Đặc biệt, một họ universal có thể chứa những hàm đơn lẻ gây nhiều va chạm trên một tập khóa nào đó. Mệnh đề bảo đảm là **kỳ vọng trên phép chọn hàm**. Đây là một lý do phải chỉ rõ xác suất đang tính trên thứ gì.

## 7. Ví dụ họ hàm hash được lấy ngẫu nhiên

Đối với khóa nguyên trong `\{0,1,\ldots,p-1\}`, lấy `p` là một số nguyên tố, `1≤m≤p`. Chọn:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}
\]

một cách ngẫu nhiên đều, rồi dùng:

\[
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
\]

Họ hàm này có tính chất universal trong bối cảnh khóa phân biệt thuộc miền trên. Với một cặp khóa cố định, xác suất chúng va chạm qua phép chọn tham số được chặn; tuy nhiên **một lần chọn** vẫn có thể dẫn đến va chạm.

### 7.1. Thử nghiệm offline với miền nhỏ

Ví dụ Python sau chỉ quan sát các **bucket số học của một tập ID nhỏ**. Nó không nhận đầu vào mạng, không gọi dịch vụ và không tìm cách khai thác một hash table thực.

```python
from collections import Counter
from random import SystemRandom


def fixed_bucket(key: int, m: int) -> int:
    if m <= 0:
        raise ValueError("m must be positive")
    return key % m


def universal_bucket(
    key: int, *,
    a: int, b: int, prime: int, m: int
) -> int:
    if not (0 <= key < prime):
        raise ValueError("key outside supported domain")
    if not (1 <= a < prime and 0 <= b < prime and 1 <= m <= prime):
        raise ValueError("invalid parameters")
    return ((a * key + b) % prime) % m


def bucket_histogram(keys: list[int], m: int, bucket_func) -> list[int]:
    counts = [0] * m
    for key in keys:
        counts[bucket_func(key)] += 1
    return counts


def collision_pairs(lengths: list[int]) -> int:
    return sum(n * (n - 1) // 2 for n in lengths)


# Dữ liệu đồ chơi có cấu trúc, chỉ 6 khóa.
keys = [8, 16, 24, 32, 40, 48]
m = 8

fixed = bucket_histogram(
    keys, m, lambda key: fixed_bucket(key, m)
)
assert fixed == [6, 0, 0, 0, 0, 0, 0, 0]
assert collision_pairs(fixed) == 15

# Chọn một hàm ngẫu nhiên từ họ trên miền [0, 100].
rng = SystemRandom()
prime = 101
a = rng.randrange(1, prime)
b = rng.randrange(0, prime)

randomized = bucket_histogram(
    keys, m,
    lambda key: universal_bucket(
        key, a=a, b=b, prime=prime, m=m
    )
)

assert sum(randomized) == len(keys)
assert len(randomized) == m
assert 0 <= collision_pairs(randomized) <= 15

print("Bucket lengths, deterministic:", fixed)
print("Bucket lengths, one random choice:", randomized)
```

Kết quả của nhánh ngẫu nhiên **có thể khác giữa các lần chạy**. Không viết kiểm thử `assert collision_pairs(randomized) < collision_pairs(fixed)`: một hàm được chọn ngẫu nhiên vẫn có thể gây nhiều va chạm trên tập khóa cụ thể; bảo đảm universal là về **xác suất của từng cặp**, không phải “mọi lần thử đều tốt”.

**Giới hạn minh họa:**

- `prime=101` và `m=8` chỉ phục vụ bộ ví dụ nhỏ, không phải cấu hình bảo mật thực tế.
- `a,b` là các tham số nội bộ. Công thức tuyến tính trên trường hữu hạn **không được dùng làm cơ chế bí mật mật mã** chỉ vì chọn bằng `SystemRandom`.
- Hàm `bucket_histogram` đếm phân bố, không tự cài map/set hay chứng minh khả năng chống đầu vào thích nghi.
- Một đồ thị histogram có thể hữu ích để chẩn đoán, nhưng không chứng minh một hàm băm có chống được tấn công thực tế hay không.

### 7.2. Một phép đo va chạm không đủ

Với các bucket có độ dài `c_0,c_1,\ldots,c_{m-1}`, tổng số **cặp khóa** cùng bucket là:

\[
P_{\mathrm{pairs}}=\sum_{j=0}^{m-1}\binom{c_j}{2}
=\sum_{j=0}^{m-1}\frac{c_j(c_j-1)}2.
\]

Nếu một bucket có sáu khóa thì riêng bucket đó đã tạo `6\cdot5/2=15` cặp va chạm. Nhưng tổng số cặp **không** nói trực tiếp số thao tác CPU của một bảng dùng probing, không nói thời gian so sánh khóa và không nói rủi ro tràn tài nguyên. Đây chỉ là một **thước đo phân bố**.

## 8. Kỳ vọng, khấu hao và xấu nhất không phải cùng một kết luận

Ba khái niệm hay bị trộn lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Kỳ vọng** (*expected*) | Trung bình trên một nguồn ngẫu nhiên được xác định rõ | Chọn hash từ họ universal, tập khóa cố định, tra cứu miss có kỳ vọng `O(1+\alpha)` |
| **Khấu hao** (*amortized*) | Phân bổ chi phí của thao tác đắt qua **một chuỗi** thao tác | Rehash đôi lúc `O(n)`, nhưng mở rộng theo cấp số nhân có thể làm chi phí resize khấu hao hằng số trên mỗi lần chèn |
| **Xấu nhất** (*worst-case*) | Cận trên cho mọi đầu vào/trạng thái thuộc mô hình, không lấy trung bình | Bucket chaining chứa `n` khóa có thể khiến một lần tra cứu tốn `O(n)` |

Một bảng băm thường có hai nguồn chi phí tách biệt:

1. **Va chạm:** chi phí tìm đúng khóa trong bucket hoặc chuỗi thăm dò.
2. **Thay đổi dung lượng:** chi phí cấp thêm bảng và phân phối lại các mục (*rehash*).

Ngay cả khi ngẫu nhiên hóa làm số va chạm kỳ vọng nhỏ, một lần chèn gây rehash vẫn có thể tốn `\Theta(n)`. Ngược lại, một chính sách resize tốt không cứu được mọi truy vấn nếu hàm băm cố định đưa dữ liệu vào một bucket.

### 8.1. Bảng so sánh theo mô hình

Đặt `n` là số khóa và `\alpha=n/m`. Giả định hash và equality có chi phí hằng số.

| Biểu diễn / tình huống | Tra cứu theo khóa | Nhận xét |
|---|---|---|
| Chaining với phân bố hash phù hợp, tải `\alpha=O(1)` | `O(1)` kỳ vọng | Theo giả định xác suất đã nêu |
| Chaining tuyến tính, mọi khóa cùng bucket | `\Theta(n)` xấu nhất cho miss tại bucket đó | Chất lượng phân bố bị phá hoặc đầu vào bất lợi |
| Chaining với bucket là cây cân bằng thích hợp | Có thể `O(log n)` theo số khóa trong bucket | Cần điều kiện về thứ tự khóa và cơ chế cây |
| Open addressing, tải thấp, probing phù hợp | Thường nhanh trong mô hình xác suất thích hợp | Khi gần đầy hoặc clustering nặng, số lần dò tăng |
| Cây tìm kiếm cân bằng cho toàn bộ map | `O(log n)` xấu nhất | Có thứ tự khóa, bộ nhớ nút/link khác bảng băm |
| Mảng đánh địa chỉ trực tiếp trên ID miền nhỏ | `O(1)` | Bộ nhớ thường theo kích thước miền ID |

Vì vậy phát biểu “hash table tra cứu `O(1)`” phải được hiểu là **một kết luận có giả định**, không phải định lý xấu nhất áp dụng cho mọi bảng băm.

## 9. Phòng vệ nhiều lớp: không dựa vào một seed

Trong một hệ thống thực, rủi ro không chỉ là “hash nào bị va chạm” mà còn là **có thể tiêu tốn bao nhiêu CPU/bộ nhớ trước khi hệ thống phản hồi hoặc từ chối yêu cầu**. Một thiết kế có thể phối hợp:

### 9.1. Chọn cơ chế hash phù hợp nguồn dữ liệu

- Với khóa nội bộ **đáng tin**, hàm băm nhanh và có phân bố tốt trên dữ liệu thực tế có thể đủ.
- Với khóa có nguồn **không tin cậy**, cân nhắc cơ chế hash có khóa bí mật được thiết kế cho mục tiêu chống thao túng bucket.
- Quản lý seed/secret đúng vòng đời, tránh ghi công khai hoặc tái sử dụng một cách khiến mục tiêu chống dự đoán bị mất.
- Kiểm tra tính nhất quán hash/equality và chính sách thay đổi seed khi rehash.

Một cơ chế ngẫu nhiên hóa có thể giảm rủi ro, nhưng **không được tuyên bố chống mọi đối tượng thích nghi** nếu chưa có lập luận phù hợp.

### 9.2. Giới hạn tài nguyên đầu vào

Có thể áp dụng các giới hạn gắn với yêu cầu nghiệp vụ:

- Số khóa có thể đưa vào một yêu cầu hoặc một phiên.
- Độ dài tối đa của một khóa hoặc kích thước dữ liệu sẽ hash.
- Dung lượng bộ nhớ, thời gian và lượng CPU cấp cho việc phân tích một lô dữ liệu.
- Tốc độ nhận yêu cầu, số yêu cầu đồng thời và cơ chế từ chối/điều tiết quá tải.

Các giới hạn này giúp hạn chế tác động ngay cả khi xảy ra nhiều va chạm, đồng thời cũng giảm rủi ro từ **các thuật toán đắt khác** ngoài bảng băm.

### 9.3. Cơ chế xử lý bucket trường hợp xấu

Một hệ thống có thể theo dõi độ dài bucket hoặc chi phí probe. Khi một bucket quá đông, tùy thiết kế, có thể chuyển sang biểu diễn có cận tốt hơn, chẳng hạn **cây tìm kiếm cân bằng** nếu khóa có bộ so sánh phù hợp, hoặc áp dụng chính sách xây dựng lại bảng.

Không phải map nào cũng hỗ trợ bước chuyển này. Thao tác chuyển đổi cũng có chi phí; cần tính vào giới hạn độ trễ và chứng minh bất biến. Đồng thời, dùng cây cân bằng không loại bỏ chi phí so sánh khóa rất dài nếu phép so sánh không phải hằng số.

### 9.4. Giám sát tín hiệu bất thường

Các chỉ số hữu ích gồm:

- Phân bố độ dài bucket hoặc số bước probe.
- Hệ số tải `\alpha` và số lượng tombstone với open addressing.
- Độ trễ `p95/p99` của thêm, tìm và xóa.
- Tỷ lệ rehash, đỉnh bộ nhớ và số mục.
- Khối lượng khóa và chi phí xử lý đầu vào trên từng yêu cầu.

Giám sát giúp phát hiện suy giảm hiệu năng, nhưng các tín hiệu này có thể do **dữ liệu nghiệp vụ bình thường**, lỗi cấu hình hoặc tải lớn, không nhất thiết chỉ ra có tấn công. Cần phân biệt nguyên nhân trước khi quyết định phản ứng.

## 10. Khi nào ngẫu nhiên hóa không đủ?

### 10.1. Đối thủ có thể quan sát và thích nghi

Nếu một đối tượng có thể học được các đặc điểm của hàm băm đang chạy rồi điều chỉnh đầu vào, một chứng minh kỳ vọng cho tập khóa **cố định trước lúc chọn hash** không còn đủ. Cơ chế bảo mật cần mô hình hóa **khả năng quan sát và học thông tin**, chứ không chỉ chọn một seed bất kỳ.

### 10.2. Hàm có cấu trúc dễ suy ra

Một hàm kiểu `(a k+b)\bmod p` rất hữu ích cho chứng minh universal khi chọn tham số ngẫu nhiên. Nhưng đây là **công thức đại số đơn giản**, không nên sử dụng như một hệ mật mã bí mật chống đối thủ mạnh. Nguồn seed tốt không biến một hàm dễ phân tích thành hàm băm mật mã.

### 10.3. Tải bảng cao hoặc chiến lược probing kém

Nếu open addressing gần đầy, ngay cả một hàm phân bố tốt vẫn có thể cần nhiều bước dò để tìm slot trống hoặc chứng minh khóa vắng. Chi phí phụ thuộc **hệ số tải**, hình dạng cụm slot và việc xử lý tombstone.

Khi `\alpha\to1`, các cận kỳ vọng cho probing trong nhiều mô hình tăng nhanh. Ngẫu nhiên hóa không có nghĩa có thể bỏ qua chính sách mở rộng/thu dọn slot.

### 10.4. Khóa dài, cấp phát và các nút thắt khác

Ngay cả khi chỉ phải xét một mục, tính hash trên một khóa rất dài hoặc so sánh hai khóa gần giống nhau có thể tốn thời gian đáng kể. Một lượng khóa lớn còn đòi bộ nhớ, cập nhật bộ cấp phát và đôi khi công rehash.

Do đó chống va chạm không đồng nghĩa chống được **mọi kiểu quá tải tài nguyên**.

## 11. Mã băm của runtime và tính ổn định giữa các lần chạy

Một số runtime hoặc kiểu khóa có cơ chế chọn seed hash ngẫu nhiên theo tiến trình. Điều đó có thể khiến giá trị hash hoặc thứ tự duyệt một cấu trúc phụ thuộc hash khác nhau giữa các lần chạy. Không nên dựa vào hàm hash nội bộ của một runtime để làm:

- ID **bền vững** lưu vào cơ sở dữ liệu.
- Mã phân vùng dữ liệu cần khớp trên mọi máy và mọi phiên chạy.
- Chữ ký hoặc giá trị xác thực bảo mật.
- Định dạng trao đổi giữa các ngôn ngữ.

Nếu ứng dụng cần một mã hash **ổn định và có phiên bản**, hãy định nghĩa riêng thuật toán, cách mã hóa khóa và các tham số. Khi đó chức năng “hash ổn định cho lưu trữ” và “hash để bảo vệ cấu trúc dữ liệu khỏi đầu vào đối kháng” có thể là **hai nhu cầu khác nhau**, không nên trộn làm một.

### 11.1. Seed phải được dùng nhất quán

Một bảng băm cần bảo đảm mọi thao tác sử dụng cùng quy tắc hash trong một trạng thái nhất định. Nếu ứng dụng đổi seed:

```text
Trước: key nằm ở bucket h_old(key)
Đổi seed:
    phải phân phối lại key theo h_new(key)

Nếu chỉ đổi công thức lookup mà không di chuyển dữ liệu,
key có thể "biến mất" về mặt tra cứu.
```

Đó là lỗi **bất biến biểu diễn**, độc lập với việc seed cũ hay mới có bảo mật tốt đến đâu.

## 12. Liên hệ với các cấu trúc dữ liệu khác

Tấn công gây va chạm nhắc ta rằng **không một cấu trúc nào tốt nhất cho mọi bài toán**. Những lựa chọn khác có thể phù hợp hơn khi cần cận xấu nhất hoặc đặc điểm thao tác khác.

| Bài toán | Cấu trúc có thể phù hợp | Lý do |
|---|---|---|
| Lookup theo khóa với input thông thường | Hash map / hash set | Kỳ vọng nhanh khi hash và tải phù hợp |
| Lookup theo khóa nhưng muốn cận xấu nhất dự đoán được | Cây tìm kiếm cân bằng | `O(log n)` xấu nhất với các giả định so sánh và cân bằng |
| ID nguyên trong miền nhỏ, liên tiếp | Mảng đánh địa chỉ trực tiếp / bitset | Không có va chạm hash; bộ nhớ phụ thuộc kích thước miền |
| Khóa gần như không thay đổi, cần duyệt nhanh | Mảng sắp xếp | Tìm nhị phân `O(log n)`, locality tốt; cập nhật giữa `O(n)` |
| Thứ tự vào/ra theo thời gian | Queue hoặc stack | FIFO/LIFO thay vì tra cứu theo hash |
| Lấy phần tử ưu tiên cao nhất | Heap | Ưu tiên khác thứ tự khóa; xóa theo ID có thể cần map vị trí |
| Cache LRU | Hash map + danh sách liên kết kép | Lookup theo khóa kết hợp thao tác nút `O(1)` sau khi tìm được |
| Đánh dấu đỉnh đã thăm trong đồ thị | Bitset/mảng boolean hoặc hash set | Tùy ID liên tiếp hay rời rạc |

### 12.1. LRU không thoát được chi phí tìm khóa

Trong một cache LRU, danh sách liên kết kép có thể chuyển nút đã biết trong `O(1)`. Nhưng nếu hash map dùng để tìm nút gặp va chạm nghiêm trọng, toàn thao tác theo khóa vẫn có thể chậm. Phân tích cấu trúc kết hợp phải cộng cả chi phí **tìm khóa và thay liên kết**.

### 12.2. Visited trong BFS/DFS

Nếu các đỉnh được mã hóa `0..V-1`, mảng boolean hoặc bitset có thể lưu trạng thái `visited` trực tiếp theo ID mà không cần hash. Nếu ID là chuỗi thưa và khó ánh xạ về số nguyên gọn, hash set thuận tiện nhưng phải xem khả năng đầu vào đối kháng nếu đỉnh/nhãn do bên ngoài cung cấp.

Dù chọn cách nào, độ phức tạp duyệt đồ thị vẫn dựa trên số đỉnh/cạnh và chi phí kiểm tra visited; không thể xem toàn BFS/DFS là `O(1)` chỉ vì một lần tra cứu trung bình nhanh.

## 13. Kiểm tra chất lượng thiết kế bằng các tình huống thực tế

### Tình huống A — Map nội bộ chứa mã số sinh tuần tự

Khóa là số nguyên được hệ thống cấp phát tuần tự, không từ bên ngoài. Bảng băm có phân bố tốt trên loại khóa đó, số mục được giới hạn và không có yêu cầu độ trễ xấu nhất quá nghiêm ngặt.

**Hướng lựa chọn:** có thể dùng hash map tiêu chuẩn. Vẫn kiểm tra tải, bộ nhớ và các lần resize; không nhất thiết chọn cơ chế hash có chi phí cao hơn chỉ vì có thể tưởng tượng một cuộc tấn công không thuộc mô hình đầu vào.

### Tình huống B — Dịch vụ nhận tên khóa người dùng

Một dịch vụ nhận một lượng lớn cặp khóa–giá trị từ yêu cầu bên ngoài. Tính chất khóa khó dự đoán, dữ liệu có thể không đáng tin cậy.

**Hướng lựa chọn:** dùng cấu trúc và cơ chế hash đã được thiết kế cho đầu vào không tin cậy, đồng thời giới hạn kích thước/khối lượng đầu vào, quan sát độ trễ và có cơ chế từ chối quá tải. Không dựa duy nhất vào câu “trung bình bảng băm `O(1)`”.

### Tình huống C — Cần hoàn thành trong giới hạn thời gian cứng

Một thành phần xử lý thời gian thực không chấp nhận một lời gọi bất ngờ kéo dài vì rehash hay một bucket có hàng nghìn mục.

**Hướng lựa chọn:** cân nhắc bộ đệm/dung lượng cấp sẵn, cây cân bằng có cận xấu nhất, hoặc cấu trúc khác phù hợp. Nếu vẫn dùng hash, cần phân tích riêng khả năng tệ nhất của **truy vấn, chèn, xóa và tái phân phối**, không chỉ thời gian kỳ vọng.

### Tình huống D — Khóa thuộc miền số nguyên nhỏ

Tập ID có thể có từ 0 tới 4095, mỗi thao tác chỉ cần đánh dấu có/không.

**Hướng lựa chọn:** bitset dùng khoảng `4096/8=512` byte cho dữ liệu bit và truy cập trực tiếp, không cần xử lý va chạm. Đây là ví dụ mà **đổi biểu diễn** có thể hữu ích hơn tinh chỉnh hàm băm.

## 14. Những sai lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có collision nghĩa là đã bị tấn công.” | Collision bình thường; cần xem nguyên nhân, phân bố và hành vi đầu vào. |
| “Hash tốt không bao giờ va chạm.” | Với nhiều khóa hơn bucket, va chạm là bắt buộc. |
| “Mã băm giống nhau thì khóa giống nhau.” | Phải so sánh equality; va chạm không làm hai khóa trở thành một. |
| “Tra cứu hash map luôn `O(1)`.” | Thường là **kỳ vọng** trong điều kiện phân bố/tải phù hợp; xấu nhất có thể cao. |
| “Cứ thêm seed ngẫu nhiên là tránh hết collision.” | Seed không loại bỏ va chạm và cần một hàm/họ hash có tính chất phù hợp. |
| “Universal hashing là hash mật mã an toàn.” | Universal chỉ chặn xác suất va chạm theo cặp khi chọn hàm ngẫu nhiên. |
| “Chứng minh cho tập khóa cố định cũng đúng với đối thủ chọn khóa sau khi quan sát hash.” | Không tự đúng; cần mô hình đối thủ thích nghi. |
| “Không lộ bucket index thì không có rò rỉ.” | Phản hồi/độ trễ vẫn có thể tiết lộ thông tin tùy môi trường; cần đánh giá. |
| “Chaining insert luôn `O(1)`.” | Nếu phải kiểm tra trùng trong chain dài, insert có thể tuyến tính. |
| “Rehash không ảnh hưởng tới lookup.” | Nếu đổi seed/dung lượng mà không di chuyển lại mục, lookup có thể sai. |
| “Hash mạnh giải quyết cả bảng quá đầy.” | Open addressing gần đầy vẫn có thể dò lâu; cần quản lý load factor. |
| “Chỉ cần đo số cặp va chạm.” | Còn phải đo độ trễ, hash cost, probe, bộ nhớ và phân bố input. |
| “Một lần chèn trung bình nhanh thì mọi lần đều nhanh.” | Rehash có thể tạo chi phí lớn cho một thao tác riêng lẻ. |
| “Dữ liệu do người dùng cung cấp luôn là tấn công.” | Dữ liệu có thể chỉ có cấu trúc tự nhiên; phân tích nguyên nhân và mô hình rủi ro. |
| “Hash của runtime dùng được làm ID lưu trữ.” | Có thể có seed ngẫu nhiên/chi tiết phiên bản; cần hash ổn định có hợp đồng riêng. |

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Collision có bắt buộc?** Một bảng có `m=12` bucket và `n=13` khóa khác nhau. Có thể chọn hash để tất cả khóa ở bucket riêng không? Giải thích.

*Gợi ý:* Không. Theo nguyên lý Dirichlet, ít nhất hai khóa phải cùng bucket.

**Bài 2 — Tác động lên chaining.** Một bucket dạng danh sách chứa `n` khóa khác nhau, mỗi insert-if-absent kiểm tra tất cả khóa cũ trong bucket. Tính tổng số so sánh khi chèn đủ `n` khóa.

*Gợi ý:* `0+1+\cdots+(n-1)=n(n-1)/2=\Theta(n^2)` nếu mọi khóa phải so với các mục đã có.

**Bài 3 — Khóa cấu trúc.** Cho `h(k)=k\bmod8` và tập `\{8,16,24,32\}`. Liệt kê bucket. Đây có tự động là bằng chứng có kẻ tấn công không?

*Gợi ý:* Tất cả vào bucket 0; một tập khóa tự nhiên có cấu trúc cũng có thể gây kết quả này.

**Bài 4 — Tập khóa cố định.** Một hệ thống chọn ngẫu nhiên `h` từ họ universal sau khi đã có sẵn tập `S`. Vì sao điều kiện “`S` được chọn độc lập với `h`” quan trọng trong chứng minh kỳ vọng?

*Gợi ý:* Nếu được quan sát `h` trước khi chọn `S`, một đối tượng có thể ưu tiên các khóa bất lợi cho chính `h` đó.

**Bài 5 — Kỳ vọng số va chạm.** Có `n=600` khóa trong bảng chaining `m=300` bucket. Với họ universal, cận số khóa va chạm kỳ vọng với một khóa truy vấn **khác tất cả khóa đã lưu** là bao nhiêu?

*Gợi ý:* Không quá `n/m=2`, theo tính tuyến tính kỳ vọng và xác suất va chạm cặp ≤ `1/m`.

**Bài 6 — Chi phí tra cứu.** Nếu một bảng chaining giữ `\alpha≤0,75` và dùng hash với bảo đảm va chạm cặp phù hợp, cận kỳ vọng cho tra cứu khóa vắng thuộc bậc nào?

*Gợi ý:* `O(1+\alpha)=O(1)`, với chi phí hash/equality được xem hằng số và mô hình truy vấn cố định.

**Bài 7 — Universal có bảo đảm mọi lần tốt?** Khi chạy ví dụ universal hash với sáu khóa, có được viết `assert max(randomized) < max(fixed)` cho mọi lần chạy không?

*Gợi ý:* Không. Một lựa chọn ngẫu nhiên vẫn có thể gây va chạm bất lợi; định nghĩa universal chặn **xác suất theo cặp**, không bảo đảm từng kết quả.

**Bài 8 — Tách kỳ vọng và khấu hao.** Một lần thêm có thể gặp va chạm hoặc gây rehash. Yếu tố nào thuộc phân tích kỳ vọng, yếu tố nào thuộc phân tích khấu hao?

*Gợi ý:* Phân bố hash ảnh hưởng số lần dò/so sánh kỳ vọng; rehash tốn `O(n)` đôi lúc và có thể phân bổ chi phí qua nhiều lần thêm nếu chính sách tăng trưởng phù hợp.

**Bài 9 — Seed thay đổi.** Một hash map đổi seed mà không di chuyển các mục. Điều gì có thể xảy ra với lookup? Bất biến nào bị phá?

*Gợi ý:* Mục cũ nằm ở bucket theo hash cũ; lookup tính theo hash mới nên có thể không tìm được. Bất biến vị trí mục theo quy tắc hash hiện hành bị vi phạm.

**Bài 10 — Khóa dài.** Tại sao một cơ chế hash tốt về phân bố vẫn có thể xử lý một yêu cầu rất chậm khi khóa là chuỗi cực dài?

*Gợi ý:* Phải đọc ký tự để hash/so sánh, còn có chi phí bộ nhớ và xử lý đầu vào. Hash tốt không loại bỏ chi phí theo độ dài khóa.

**Bài 11 — Chọn cấu trúc.** Ứng dụng lưu các ID nguyên từ 0 đến 2047 và chỉ cần kiểm tra có mặt. Vì sao bitset có thể phù hợp hơn hash set nếu bộ nhớ quan trọng?

*Gợi ý:* Bitset dùng khoảng `2048/8=256` byte cho bit và không có collision, đổi lại miền giá trị phải biết/gọn.

**Bài 12 — Cận xấu nhất.** Một dịch vụ yêu cầu thao tác tìm theo khóa có cận xấu nhất tương đối dự đoán được và cần duyệt khóa theo thứ tự. Cấu trúc nào đáng cân nhắc hơn hash table thông thường?

*Gợi ý:* Cây tìm kiếm cân bằng có cận theo khóa `O(log n)` xấu nhất và hỗ trợ duyệt thứ tự.

**Bài 13 — Phòng vệ nhiều lớp.** Nếu ứng dụng dùng hash có khóa bí mật thích hợp cho dữ liệu không tin cậy, liệu có thể bỏ hết giới hạn số khóa và độ dài input không?

*Gợi ý:* Không. Vẫn có thể quá tải do lượng dữ liệu lớn, tính hash chuỗi dài, cấp phát bộ nhớ hoặc các thuật toán khác.

**Bài 14 — Đánh giá hiệu năng.** Một bảng có histogram bucket khá đều ở 1.000 khóa thử nghiệm. Ta đã chứng minh an toàn trước mọi đầu vào thích nghi chưa? Hãy nêu thêm ba phép đo hoặc kiểm tra nên làm.

*Gợi ý:* Chưa. Có thể xem độ trễ tail, số bước probe, load factor, độ dài khóa, resize, phân bố dữ liệu thật và mô hình đối thủ.

---

**Điểm cần nắm:** Tấn công gây va chạm khai thác **cách các khóa được phân bố và xử lý trong bảng băm**, có thể biến thao tác nhanh trong kỳ vọng thành chi phí tuyến tính cho một lượt tra cứu hoặc bậc hai cho chuỗi chèn trong mô hình chaining tuyến tính. **Ngẫu nhiên hóa** giúp giảm khả năng một tập khóa chọn trước ép bảng vào phân bố bất lợi; **universal hashing** cho cận xác suất va chạm theo cặp, nhưng không tự là bảo vệ mật mã trước đối thủ thích nghi. Cần phân biệt **kỳ vọng, khấu hao và xấu nhất**, giữ bất biến hash/equality/rehash và kết hợp cơ chế hash phù hợp với **giới hạn tài nguyên, xử lý bucket, giám sát và lựa chọn cấu trúc thay thế**.
