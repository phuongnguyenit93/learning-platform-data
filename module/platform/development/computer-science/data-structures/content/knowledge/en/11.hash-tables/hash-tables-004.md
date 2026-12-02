# Hàm băm tốt, phân bố đều và giả định dùng trong phân tích

> **Chương:** Bảng băm  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Bảng băm (*hash table*) thường được giới thiệu bằng phát biểu: “Thêm, tìm và xóa theo khóa có thời gian trung bình `O(1)`”. Nhưng kết luận ấy **không tự đúng** chỉ vì ta đã viết một hàm `hash(key)`. Cần hỏi: các khóa được phân bố vào bucket ra sao, có bao nhiêu mục đang được lưu, thuật toán xử lý va chạm thế nào, dữ liệu đầu vào có tính đối kháng hay không, và `O(1)` là thời gian **kỳ vọng**, **khấu hao** hay **xấu nhất**?

Một hàm băm có thể rất nhanh nhưng đưa mọi khóa thực tế vào cùng một bucket. Ngược lại, một bảng có **va chạm** không nhất thiết dùng hàm băm kém: khi số khóa lớn so với số bucket, va chạm là điều tự nhiên, thậm chí không thể tránh được.

Bài học giải thích cách nhìn đúng về **hàm băm tốt**, **phân bố đều** và những **giả định xác suất** giúp phân tích hiệu năng của bảng băm. Các khái niệm này phục vụ mục tiêu của `COMPUTER_SCIENCE_DATA_STRUCTURES`: nắm bất biến, thao tác và độ phức tạp thời gian/bộ nhớ của mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị để lựa chọn biểu diễn phù hợp.

## 1. Từ khóa đến vị trí lưu: hai bước cần phân biệt

Một bảng băm lưu các cặp `(key, value)` của map hoặc những khóa duy nhất của set. Khóa được chuyển thành một mã băm rồi thành **vị trí ứng viên** trong vùng lưu.

Giả sử bảng có `m > 0` bucket được đánh số từ `0` đến `m-1`. Có thể mô hình hóa:

\[
\text{key}\xrightarrow{\,H\,}\text{hash code}
\xrightarrow{\,g_m\,}\{0,1,\ldots,m-1\}.
\]

Ký hiệu gộp thường viết:

\[
h:K\longrightarrow\{0,1,\ldots,m-1\}.
\]

Một cách chuyển mã băm nguyên thành bucket là `g_m(z) = z mod m`, nhưng không phải bảng băm nào cũng dùng đúng phép modulo; một số hệ thống dùng mask bit khi `m` là lũy thừa của hai, hoặc đưa mã băm vào một **chuỗi vị trí thăm dò**.

```text
       key = "HS102"
             │
             ▼
       H(key): mã băm
             │
             ▼
       bucket index = g_m(H(key))
             │
             ├── so sánh với khóa ứng viên thứ nhất
             ├── so sánh với khóa ứng viên thứ hai (nếu va chạm)
             └── tìm đúng khóa hoặc kết luận không có
```

**Hàm băm không tự chứng minh một khóa tồn tại.** Nó chỉ định hướng việc tìm. Bảng băm **chính xác** vẫn phải kiểm tra quan hệ bằng nhau của khóa; hai khóa khác nhau có thể có cùng mã băm hoặc cùng vị trí lưu.

### 1.1. Mã băm khác định danh duy nhất

Ví dụ với `m=5` và `h(k)=k mod 5`:

| Khóa `k` | `h(k)` | Bucket |
|---:|---:|---:|
| 7 | 2 | 2 |
| 12 | 2 | 2 |
| 17 | 2 | 2 |
| 9 | 4 | 4 |

Ba khóa `7,12,17` cùng bucket nhưng vẫn là **ba khóa khác nhau**. Bảng băm phải có chiến lược xử lý va chạm như **separate chaining** (mỗi bucket lưu nhiều mục) hoặc **open addressing** (dò đến slot khác theo quy tắc).

Nếu đã có hai khóa khác nhau `a≠b` nhưng `h(a)=h(b)`, không thể chỉ nhìn kết quả `h(a)` mà kết luận `a=b`.

### 1.2. Những tính chất bắt buộc để tra cứu chính xác

Với khóa được xem là bằng nhau theo hợp đồng map/set, phải có:

\[
a=b\quad\Longrightarrow\quad H(a)=H(b).
\]

Trong một lần hoạt động của cấu trúc, cách tính hash và cách kiểm tra bằng nhau phải **nhất quán**. Nếu thuộc tính của khóa ảnh hưởng đến hash/equality bị sửa sau khi chèn, việc tìm lại khóa có thể thất bại dù mục vẫn nằm trong bảng.

Ngược lại:

\[
H(a)=H(b)\quad\not\!\Longrightarrow\quad a=b.
\]

Va chạm không vi phạm tính đúng đắn nếu cơ chế xử lý va chạm và so sánh khóa được thiết kế đúng.

Cũng cần phân biệt **tính đúng đắn** với **hiệu năng**: hàm băm hằng `H(k)=0` cho mọi khóa vẫn có thể dùng trong một bảng chaining **đúng về mặt logic**, miễn so sánh khóa đầy đủ, nhưng thường khiến hiệu năng giảm xuống tương đương tìm tuyến tính.

## 2. “Hàm băm tốt” nghĩa là gì?

Trong ngữ cảnh bảng băm, một hàm băm tốt thường đáp ứng các mục tiêu sau.

1. **Nhất quán với equality:** khóa bằng nhau cho mã băm bằng nhau.
2. **Ổn định trong thời gian khóa được lưu:** cùng khóa, cùng ngữ cảnh của bảng, phải tìm đến được nơi đã chèn.
3. **Phân bố hợp lý trên tập khóa thực tế:** tránh để một nhóm rất nhiều khóa bị dồn vào một ít bucket.
4. **Chi phí tính hash phù hợp:** tốc độ tính mã băm không lớn đến mức triệt tiêu lợi ích tra cứu.
5. **Phù hợp rủi ro đầu vào:** khi người ngoài có thể chọn khóa nhằm gây va chạm, cần xét cả khả năng bị tấn công làm suy giảm hiệu năng.
6. **Hỗ trợ chính sách thay đổi kích thước bảng:** khi `m` đổi sau rehash, việc chọn bucket mới vẫn phải được tính theo cùng quy tắc và dữ liệu đúng.

Các đặc điểm thường được nhắc đến như **avalanche effect** (thay đổi nhỏ ở đầu vào khiến nhiều bit đầu ra thay đổi) hoặc trộn tốt bit cao/thấp là dấu hiệu kỹ thuật đáng quan tâm của nhiều bộ trộn hash. Tuy nhiên, **không phải tiêu chí đủ** để chứng minh phân bố tốt trên mọi loại khóa; một thống kê có histogram đẹp cũng không chứng minh không có tấn công tạo va chạm.

### 2.1. Phân bố đều là thuộc tính tương đối với dữ liệu đầu vào

Giả sử dùng `h(k)=k mod 10`.

- Với khóa `0,1,2,\ldots,999`, số khóa mỗi bucket gần như đều nhau.
- Với khóa `10,20,30,\ldots,990`, **mọi khóa** vào bucket `0`.

```text
Khóa:       10  20  30  40  50  ...
h(k)=k%10:   0   0   0   0   0  ...

Bucket:
0  → [10,20,30,40,50,...]
1  → []
2  → []
...
9  → []
```

Phép modulo tự nó không phải lúc nào cũng xấu. Nó có thể hoạt động tốt khi khóa có phân bố thích hợp và kích thước bảng được chọn hợp lý. Vấn đề là **tương tác giữa hàm băm, cách rút gọn về bucket, giá trị `m` và cấu trúc của tập khóa**.

Ví dụ, những mã được sinh theo bước cố định có thể khiến phép `mod m` lộ ra mẫu. Các bảng dùng `m=2^p` thường lấy một số bit thấp; khi ấy cần bộ trộn bảo đảm bit thấp mang đủ thông tin từ khóa thay vì chỉ dựa vào vài bit cố định.

### 2.2. Chi phí tính mã băm cũng thuộc chi phí thuật toán

Nếu khóa là số nguyên có độ rộng cố định, hash có thể được xem là thao tác `O(1)` trong mô hình RAM. Nếu khóa là một chuỗi chưa có mã băm được lưu sẵn, cần đọc `L` ký tự để tính mã băm; chi phí có thể là `O(L)`.

Khi tra cứu còn phải so sánh khóa để phân biệt các mục va chạm, phép so sánh hai chuỗi dài cũng có thể tốn đến `O(L)` trong trường hợp xấu nhất.

Vì vậy phát biểu “tra cứu hash map kỳ vọng `O(1)`” cần được đọc **theo số mục `n`**, với giả định **hash và so sánh khóa có chi phí hằng số**, hoặc ghi riêng chi phí theo độ dài khóa.

### 2.3. Hàm băm dành cho bảng băm không nhất thiết là hàm băm mật mã

Hàm băm dùng trong cấu trúc dữ liệu thường ưu tiên tốc độ và phân bố. Hàm băm mật mã còn có các mục tiêu khác, như khó tìm đầu vào tạo cùng mã băm theo một mô hình tấn công nhất định.

- **Hàm băm nhanh, không mật mã:** có thể phù hợp với dữ liệu tin cậy và yêu cầu hiệu năng.
- **Hàm băm có khóa bí mật hoặc thiết kế chống đầu vào đối kháng:** hữu ích khi kẻ tấn công có khả năng gửi nhiều khóa bất lợi.
- **Hash mật mã:** không tự bảo đảm rằng lấy `mod m` với một số `m` bất kỳ cho phân bố lý tưởng trong mọi hoàn cảnh; vẫn phải xét cách ánh xạ về bucket.

Đặc biệt, một họ hash ngẫu nhiên “phổ dụng” (*universal hashing*) **không mặc nhiên** là hàm băm mật mã an toàn trước đối thủ thích nghi có khả năng quan sát hoặc suy ra hạt giống.

## 3. Va chạm là điều không thể loại bỏ hoàn toàn

Có `m` bucket và `n` khóa khác nhau. Nếu `n>m`, theo **nguyên lý Dirichlet** (*pigeonhole principle*), chắc chắn có ít nhất hai khóa rơi vào cùng bucket, bất kể hàm băm tốt đến đâu.

Ngay cả khi `n≤m`, va chạm vẫn có thể xảy ra. **Mục tiêu thực tế** không phải bảo đảm “không bao giờ va chạm”, mà là giữ số khóa cần xét trên mỗi thao tác đủ nhỏ, hoặc đảm bảo chiến lược thăm dò hoạt động hiệu quả.

### 3.1. Vì sao có va chạm không chứng minh hash kém?

Giả sử `m=1.000` bucket và ta đưa vào `n=40` khóa khác nhau. Nếu vị trí của mỗi khóa được chọn **độc lập và đều** trên các bucket, số **cặp khóa** va chạm có kỳ vọng:

\[
\mathbb E[\text{số cặp va chạm}]
=\binom{n}{2}\frac{1}{m}
=\frac{n(n-1)}{2m}.
\]

Với `n=40,m=1000`:

\[
\mathbb E[\text{số cặp va chạm}]=\frac{40\cdot39}{2000}=0{,}78.
\]

Con số `0,78` là **số cặp va chạm kỳ vọng**, không phải số bucket có va chạm và cũng không phải xác suất. Để hỏi “xác suất có **ít nhất một** va chạm”, dưới giả định các vị trí độc lập đều và `n≤m` ta có:

\[
P(\text{không va chạm})
=\prod_{i=0}^{n-1}\left(1-\frac{i}{m}\right).
\]

Khi `n` nhỏ so với `m`, thường dùng gần đúng:

\[
P(\text{có ít nhất một va chạm})
\approx1-\exp\!\left(-\frac{n(n-1)}{2m}\right).
\]

Với ví dụ trên, gần đúng cho xác suất va chạm khoảng `1-e^{-0,78}≈54\%`. Điều này minh họa nghịch lý “ngày sinh”: **một va chạm có thể khá dễ xảy ra ngay cả khi hàm băm lý tưởng**. Không nên đánh giá chất lượng hash chỉ dựa vào việc tìm thấy một cặp khóa trùng bucket.

### 3.2. Va chạm mã băm và va chạm bucket

Hai mức cần phân biệt:

- **Va chạm mã băm:** `H(a)=H(b)` trong không gian mã băm gốc.
- **Va chạm bucket:** `g_m(H(a))=g_m(H(b))`, dù mã băm gốc có thể khác nhau.

Vì số bucket thường nhỏ hơn rất nhiều so với không gian mã băm, va chạm bucket thường xảy ra trước khi có va chạm mã băm gốc.

Ví dụ:

```text
H(7)  = 102
H(12) = 202
m = 10

H(7) != H(12)
102 mod 10 = 2
202 mod 10 = 2

→ Hai khóa khác nhau, hai mã hash khác nhau, nhưng cùng bucket 2.
```

## 4. Hệ số tải: đại lượng điều khiển chi phí kỳ vọng

Gọi:

- `n`: số khóa–giá trị đang được lưu;
- `m`: số bucket hoặc slot của bảng, tùy cơ chế giải quyết va chạm;
- `α=n/m`: **hệ số tải** (*load factor*).

\[
\alpha=\frac{n}{m}.
\]

Ví dụ có `n=750` mục, `m=1000` bucket, ta có `α=0,75`.

**Cần phân biệt theo cơ chế va chạm:**

- Với **separate chaining**, một bucket có thể chứa nhiều hơn một mục; `n` có thể lớn hơn `m`, vì vậy `α>1` vẫn hợp lệ.
- Với **open addressing** lưu tối đa một mục trong mỗi slot, thường cần `n<m` để còn slot trống cho việc tìm/chèn; `0≤α<1` là miền phân tích thông dụng.
- Nếu open addressing dùng *tombstone*, hiệu năng còn phụ thuộc số slot đã xóa chưa được dọn, không chỉ `n/m` của khóa còn sống.

### 4.1. Vì sao cần kiểm soát tải?

Nếu giữ `m` không đổi và thêm ngày càng nhiều khóa, xác suất chạm một bucket đông hoặc kéo dài chuỗi dò sẽ tăng. Một hash tốt **không thể bù đắp vô hạn** cho một bảng có tải quá cao.

Ngược lại, tăng số bucket làm giảm tải nhưng tốn thêm bộ nhớ chưa dùng. Đây là đánh đổi giữa thời gian, bộ nhớ và chi phí **rehash** khi thay đổi kích thước.

Một chính sách phổ biến là mở rộng bảng khi `α` vượt ngưỡng do thư viện định nghĩa. Ngưỡng cụ thể phụ thuộc chiến lược va chạm, phần cứng, kiểu khóa và yêu cầu độ trễ; không có một ngưỡng đúng cho tất cả.

## 5. Giả định băm đều đơn giản (*simple uniform hashing*)

Trong phân tích lý thuyết, một mô hình mạnh và tiện dụng là **simple uniform hashing** (SUHA): đối với mỗi khóa khác nhau, vị trí bucket được xem là chọn **đều và độc lập** giữa `m` bucket.

Ta có:

\[
P(h(k)=j)=\frac{1}{m}
\quad\text{với mọi bucket }j,
\]

và vị trí của các khóa khác nhau được giả định độc lập theo mô hình lý tưởng.

**Đây là giả định phân tích**, không phải điều đã được bảo đảm cho một hàm băm tất định và một tập khóa bất kỳ. Nếu một hàm hash cố định chạy trên dữ liệu cố định thì vị trí bucket đã xác định, không còn tính ngẫu nhiên trừ khi ta đặt một mô hình xác suất cho khóa hoặc cho lựa chọn hàm hash.

### 5.1. “Mỗi khóa phân bố đều” chưa đủ để kết luận các khóa độc lập

Xét một phép chọn ngẫu nhiên `J` đều trong `{0,...,m-1}`, rồi gán:

```text
h(k) = J  với mọi khóa k
```

Với **từng khóa riêng lẻ**, `h(k)` vẫn có phân bố đều trên `m` bucket. Nhưng tất cả các khóa **luôn** cùng bucket vì cùng dùng `J`.

Đó là ví dụ chứng minh:

- **Đều về phân bố biên** của mỗi khóa không đủ.
- Cần xét **tương quan giữa những khóa khác nhau**.
- Kỳ vọng va chạm và chiều dài chuỗi thường cần giả định ít nhất về xác suất **va chạm của từng cặp**, đôi khi cần giả định mạnh hơn.

Vì vậy câu “hàm hash phân bố đều” phải nói rõ là trên dữ liệu nào và theo mô hình ngẫu nhiên nào.

### 5.2. Giả định phân bố đều khác bảo đảm thực nghiệm

Thấy histogram 1000 bucket khá đồng đều trên 10.000 khóa thử nghiệm là một dấu hiệu tốt đối với **tập thử nghiệm đó**. Nhưng điều này không chứng minh:

- Mọi tập khóa khác cũng phân bố đều.
- Các khóa độc lập về vị trí.
- Không có đầu vào đối kháng làm mọi khóa về cùng bucket.
- Thời gian trường hợp xấu nhất được chặn bởi hằng số.

Phân tích xác suất cho cận kỳ vọng cần nêu **nguồn ngẫu nhiên** và những điều kiện để xác suất có ý nghĩa.

## 6. Separate chaining: từ phân bố đều đến kỳ vọng `O(1+α)`

Trong **chaining**, bảng có `m` bucket. Mỗi bucket giữ một cấu trúc chứa các khóa được hash về đó, ví dụ một danh sách liên kết, mảng động nhỏ hoặc cấu trúc khác.

```text
Bucket 0 ──▶ []
Bucket 1 ──▶ [(A,10)] ──▶ [(B,20)]
Bucket 2 ──▶ []
Bucket 3 ──▶ [(C,30)]
...
Bucket m-1
```

Với `n` khóa và mô hình phân bố đều, **độ dài kỳ vọng của một bucket** là:

\[
\mathbb E[\text{độ dài bucket}]=\alpha=\frac{n}{m}.
\]

Đặc biệt, nếu hỏi một khóa **không có mặt** ở một bucket đều, chi phí cần xét có thể là tìm bucket `O(1)` cộng với duyệt các mục trong bucket `O(\alpha)` kỳ vọng:

\[
\mathbb E[T_{\text{lookup miss}}]=O(1+\alpha).
\]

Tra cứu thành công, thêm nếu chưa có, và xóa theo khóa cũng thường có kỳ vọng `O(1+\alpha)` trong mô hình chaining phù hợp (với giả định về phân bố, cách sắp xếp mục trong bucket, kiểm tra bằng nhau và chi phí thao tác trên khóa).

Nếu bảng giữ `\alpha≤c` cho một hằng số `c`, suy ra:

\[
O(1+\alpha)=O(1).
\]

Đây là chuỗi suy luận cụ thể đằng sau phát biểu “hash table có tra cứu kỳ vọng `O(1)`” với chaining.

### 6.1. Tại sao kỳ vọng bucket bằng `n/m`?

Với một bucket `j`, đặt biến chỉ báo:

\[
X_i=\begin{cases}
1,&\text{nếu khóa }k_i\text{ rơi vào }j,\\
0,&\text{nếu không}.
\end{cases}
\]

Độ dài bucket là `X=\sum_{i=1}^{n}X_i`. Nếu với mỗi khóa có `P(h(k_i)=j)=1/m`, từ **tính tuyến tính của kỳ vọng**:

\[
\mathbb E[X]
=\sum_{i=1}^{n}\mathbb E[X_i]
=\sum_{i=1}^{n}\frac1m
=\frac nm=\alpha.
\]

Kết luận riêng về **kỳ vọng độ dài bucket cố định** này **không cần** các biến chỉ báo độc lập; chỉ cần đúng xác suất biên. Tuy nhiên, suy ra chi phí truy vấn cho một khóa **được chọn có điều kiện** hoặc bảo đảm tính chống va chạm có thể cần giả định bổ sung về các cặp khóa và chiến lược lưu.

### 6.2. Với một truy vấn bất kỳ, va chạm cặp quan trọng hơn chỉ histogram

Giả sử đang tra khóa `q` không nằm trong `S`. Số khóa cũ va chạm bucket với `q` là:

\[
C_q=\sum_{k\in S}\mathbf1[h(k)=h(q)].
\]

Nếu với mỗi khóa khác `q`, xác suất va chạm `P(h(k)=h(q))≤1/m`, thì:

\[
\mathbb E[C_q]\le\frac{n}{m}=\alpha.
\]

Lập luận này giải thích tại sao **họ hàm băm phổ dụng** có thể đủ để đạt cận kỳ vọng tốt cho tra cứu thất bại trong chaining, ngay cả khi không có tính độc lập hoàn toàn của tất cả các khóa.

### 6.3. Trường hợp xấu nhất vẫn có thể tuyến tính

Nếu tất cả `n` khóa rơi vào cùng một bucket, truy vấn không có mặt trong bucket ấy phải so sánh tới `n` mục nếu bucket là danh sách tuyến tính:

\[
T_{\text{worst}}(n)=\Theta(n).
\]

Cho dù `m` rất lớn, một hàm hash bất lợi hoặc dữ liệu đối kháng có thể tạo hiệu ứng này. Các thư viện khác nhau có thể dùng bucket dạng cây hoặc cơ chế khác để cải thiện trường hợp xấu nhất, nhưng không nên suy từ tên “hash table” rằng mọi triển khai đều có cùng cận.

## 7. Open addressing: hash tốt chưa đủ, chuỗi thăm dò cũng phải tốt

Với **open addressing**, mỗi slot thường giữ tối đa một mục, và khi slot ban đầu đã bị chiếm, thuật toán thử các slot khác trong cùng bảng.

Một **chuỗi thăm dò** phụ thuộc khóa và số lần thử:

\[
h(k,0),h(k,1),h(k,2),\ldots
\]

Các cách thăm dò thường gặp:

- **Linear probing:** thử `h(k),h(k)+1,h(k)+2,...` theo modulo `m`.
- **Quadratic probing:** bước dịch là một hàm bậc hai của số lần thăm dò.
- **Double hashing:** bước nhảy phụ thuộc một hàm băm thứ hai.

Dù phân bố vị trí **đầu tiên** đều, cách tạo chuỗi thăm dò vẫn ảnh hưởng hiệu năng. Đặc biệt, linear probing có hiện tượng **primary clustering**: các cụm slot đã chiếm liên tiếp có xu hướng lớn dần, làm tăng số lần dò.

### 7.1. Giả định *uniform hashing* dành cho open addressing

Trong một mô hình lý tưởng mạnh, với mỗi khóa ta coi thứ tự các slot trong chuỗi thăm dò là một **hoán vị ngẫu nhiên đều** của `m` vị trí, độc lập với chuỗi của các khóa khác.

Đây là giả định về **toàn bộ chuỗi thăm dò**, mạnh hơn nhiều so với “bucket đầu tiên phân bố đều”. Linear probing dùng bước `+1` **không** thỏa mô hình hoán vị ngẫu nhiên đều này.

Nếu `\alpha=n/m<1` và giữ các giả định lý tưởng, các cận kỳ vọng kinh điển cho số slot phải dò là:

- **Tra cứu thất bại** (hoặc chèn vào slot trống):

\[
\mathbb E[\text{số lần dò thất bại}]
\;\le\;\frac{1}{1-\alpha}.
\]

- **Tra cứu thành công**, trong phân tích tiêu chuẩn với các khóa được chèn và phân bố theo mô hình tương ứng:

\[
\mathbb E[\text{số lần dò thành công}]
\;\le\;\frac{1}{\alpha}\ln\frac{1}{1-\alpha},
\quad 0<\alpha<1.
\]

Đây là **cận kỳ vọng dưới mô hình giả định**, không phải thời gian xấu nhất và không được sao chép áp dụng nguyên vẹn cho mọi linear/quadratic probing hoặc mọi chiến lược xóa có tombstone.

### 7.2. Khi tải gần 1, chi phí tăng rất nhanh

Với cận trên thất bại lý tưởng `1/(1-\alpha)`:

| Hệ số tải `α` | Cận số lần dò trung bình cho truy vấn thất bại trong mô hình lý tưởng |
|---:|---:|
| 0,25 | `1/(1-0,25)≈1,33` |
| 0,50 | `2` |
| 0,75 | `4` |
| 0,90 | `10` |
| 0,95 | `20` |
| 0,99 | `100` |

Ngay cả khi vị trí đầu tiên phân bố khá tốt, **open addressing có thể trở nên đắt khi bảng gần đầy**, vì phải tìm slot trống hoặc xác định khóa vắng mặt qua nhiều lần dò.

Với linear probing, clustering có thể khiến chi phí khác đáng kể; khi phân tích chi tiết cần dùng mô hình riêng hoặc đo hiệu năng với cách cài đặt cụ thể.

### 7.3. Xóa cũng ảnh hưởng phân bố quan sát được

Trong bảng open addressing, xóa một khóa rồi đánh dấu slot thành **chưa từng sử dụng** có thể làm hỏng đường dò của những khóa đã được đặt ở vị trí xa hơn do va chạm.

Một cách phổ biến là dùng trạng thái *tombstone*:

```text
EMPTY      = chưa từng dùng, có thể dừng tra cứu tại đây
OCCUPIED   = đang chứa khóa
DELETED    = khóa đã xóa nhưng chuỗi dò có thể đi qua
```

Một bảng có `n` khóa đang sống và nhiều tombstone vẫn có thể phải dò nhiều slot dù `\alpha=n/m` thấp. Cần xét **effective occupancy** hoặc cơ chế dọn tombstone khi đánh giá thực tế.

## 8. Universal hashing: dùng ngẫu nhiên để giảm phụ thuộc vào tập khóa

Một cách tránh việc chọn **một hàm băm cố định dễ bị bộ dữ liệu cụ thể làm hỏng** là chọn ngẫu nhiên một hàm từ một **họ hàm băm**.

Họ `\mathcal H` được gọi là *universal* nếu với mọi cặp khóa **khác nhau** `x≠y`:

\[
P_{h\leftarrow\mathcal H}[h(x)=h(y)]\le\frac1m.
\]

Xác suất lấy trên phép **chọn ngẫu nhiên hàm `h`**, không phải do các khóa tự nhiên “ngẫu nhiên”. Tính chất này đủ hữu ích để chặn **số va chạm kỳ vọng** của một khóa truy vấn cố định với tập khóa cố định trong mô hình chaining.

### 8.1. Một họ hàm ví dụ cho khóa nguyên

Chọn số nguyên tố `p` lớn hơn mọi khóa nguyên không âm đang xét, và `1≤m≤p`. Chọn ngẫu nhiên:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}.
\]

Định nghĩa:

\[
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
\]

Với khóa nằm trong `\{0,\ldots,p-1\}` và chọn `a,b` đều như trên, đây là một họ phổ dụng trong nghĩa cận xác suất va chạm của các khóa phân biệt.

**Hai giới hạn quan trọng:**

1. Nếu khóa có thể lớn hơn hoặc bằng `p`, phải có quy tắc mã hóa vào một miền hợp lệ **không làm đồng nhất khóa khác nhau** một cách vô ý; chỉ lấy `x mod p` có thể khiến các khóa khác nhau trở thành cùng phần dư.
2. Universal hashing **không đồng nghĩa** mọi chuỗi hash đều có tính độc lập đầy đủ, cũng không đồng nghĩa “không thể bị tấn công” nếu đối thủ biết tham số và chọn khóa thích nghi.

### 8.2. Vì sao ngẫu nhiên hóa giúp phân tích?

Với một tập khóa `S` **được cố định độc lập với lựa chọn ngẫu nhiên của `h`**, tính chất universal cho biết mỗi cặp `x≠y` va chạm với xác suất không quá `1/m`.

Do đó số va chạm kỳ vọng liên quan một truy vấn `x` với `n` khóa khác là tối đa khoảng `n/m`. Nếu duy trì `n/m=O(1)`, chaining có thể đạt `O(1)` **kỳ vọng trên việc chọn hàm băm** trong mô hình phù hợp.

Đây là ý nghĩa chặt chẽ hơn của câu “hash map có tốc độ trung bình tốt”. Nguồn xác suất có thể nằm ở **hàm băm được lấy ngẫu nhiên lúc tạo bảng**, không nhất thiết ở việc giả định người dùng gửi các khóa ngẫu nhiên.

## 9. Ví dụ Python: bảng băm chaining với họ hash được chọn ngẫu nhiên

Ví dụ sau cài một **hash set đơn giản** cho khóa nguyên trong miền `0..p-1`. Nó không dùng bảng băm tích hợp làm cấu trúc dữ liệu chính; mỗi bucket là một Python `list` giữ các khóa va chạm.

Chọn `p=1009` là số nguyên tố và `m=7` bucket. Các tham số `a,b` được chọn một lần trong constructor. Mục tiêu là minh họa **hàm băm**, **va chạm**, **bất biến khóa duy nhất** và **chaining** — không phải xây thư viện production.

```python
from __future__ import annotations

from random import SystemRandom


class UniversalChainedIntSet:
    def __init__(self, buckets: int = 7, prime: int = 1009) -> None:
        if not 1 <= buckets <= prime:
            raise ValueError("require 1 <= buckets <= prime")
        # Hợp đồng: prime là số nguyên tố; các khóa nằm trong [0, prime).
        self._prime = prime
        self._bucket_count = buckets
        rng = SystemRandom()
        self._a = rng.randrange(1, prime)
        self._b = rng.randrange(0, prime)
        self._chains: list[list[int]] = [[] for _ in range(buckets)]
        self._size = 0

    def _bucket_index(self, key: int) -> int:
        if not isinstance(key, int) or not 0 <= key < self._prime:
            raise ValueError("key outside supported domain")
        return ((self._a * key + self._b) % self._prime) % self._bucket_count

    def add(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        if key in chain:
            return False  # khóa đã có, không tăng size
        chain.append(key)
        self._size += 1
        return True

    def contains(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        return key in chain

    def discard(self, key: int) -> bool:
        chain = self._chains[self._bucket_index(key)]
        if key not in chain:
            return False
        chain.remove(key)
        self._size -= 1
        return True

    def __len__(self) -> int:
        return self._size

    def bucket_lengths(self) -> list[int]:
        return [len(chain) for chain in self._chains]

    def check_invariants(self) -> None:
        assert sum(map(len, self._chains)) == self._size
        keys = [key for chain in self._chains for key in chain]
        assert len(set(keys)) == len(keys)
        for bucket, chain in enumerate(self._chains):
            assert all(self._bucket_index(key) == bucket for key in chain)


s = UniversalChainedIntSet(buckets=7, prime=1009)
for key in (10, 20, 30, 40, 50, 60, 70):
    assert s.add(key)

assert len(s) == 7
assert s.contains(30)
assert not s.contains(31)
assert not s.add(30)       # không có khóa trùng

assert s.discard(30)
assert not s.contains(30)
assert not s.discard(30)
assert len(s) == 6

s.check_invariants()
assert sum(s.bucket_lengths()) == len(s)
```

**Đọc đúng ý nghĩa của ví dụ:**

- Vị trí bucket có thể **khác nhau giữa các lần chạy** do chọn `a,b` ngẫu nhiên. Các `assert` chỉ kiểm tra tính đúng đắn, không đoán trước một histogram cố định.
- Với một khóa xác định, `_bucket_index` dùng số phép toán số nguyên hữu hạn. Trong mô hình máy RAM với số nguyên độ rộng hữu hạn và `p` cố định, có thể xem chi phí tính hash là `O(1)`.
- Các thao tác `key in chain` và `chain.remove(key)` của Python `list` phải duyệt chain; chi phí là `O(\ell)` với `\ell` là số khóa trong bucket đó.
- Nếu `\ell` lớn, không có cận xấu nhất `O(1)`. Khi phân tích dựa trên universal hashing và `α=n/m` có giới hạn, chi phí **kỳ vọng trên việc chọn hash** có thể tốt.
- Lớp **không tự resize**, nên nếu cứ thêm nhiều khóa, `α` tăng. Thư viện thật thường có chính sách rehash/mở rộng, đồng thời phải giữ nguyên mọi mục logic.
- `SystemRandom` chỉ cung cấp cách chọn tham số ở mức minh họa; họ hàm này **không được tuyên bố là bảo vệ mật mã** cho đầu vào đối kháng.

### 9.1. Quan sát histogram và số cặp va chạm

Một kiểm thử có thể đo độ dài từng bucket:

```python
def collision_pairs(bucket_lengths: list[int]) -> int:
    return sum(length * (length - 1) // 2
               for length in bucket_lengths)


# So sánh với h(k) = k mod 10 trên khóa là bội số của 10.
keys = [10 * i for i in range(40)]
weak_lengths = [0] * 10
for key in keys:
    weak_lengths[key % 10] += 1

assert weak_lengths == [40, 0, 0, 0, 0, 0, 0, 0, 0, 0]
assert collision_pairs(weak_lengths) == 40 * 39 // 2
```

Histogram bộc lộ một tập khóa có cấu trúc làm hàm `k mod 10` hoạt động tệ. Nhưng một histogram tốt ở **một thử nghiệm** không chứng minh tính độc lập giữa các khóa hay chất lượng bảo mật của hàm.

Nếu muốn đánh giá thực nghiệm, hãy kiểm tra cả nhiều phân bố khóa: tuần tự, bội số cố định, khóa có bit thấp giống nhau, dữ liệu thực tế và tải cao. Cũng cần đo **chi phí tính hash**, số lần dò/so sánh, thời gian resize và bộ nhớ thực, không chỉ đếm va chạm.

## 10. Rehash và tính khấu hao: hai lớp kỳ vọng khác nhau

Một bảng băm thường có chính sách **mở rộng** khi hệ số tải vượt ngưỡng. Ví dụ, nếu `n` tăng đến khi `α>0,75`, bảng có thể tăng `m`, rồi tính lại bucket cho mọi khóa đang có.

```text
Bảng cũ: m = 4
bucket 0 → [A, D]
bucket 1 → [B]
bucket 2 → [C]
bucket 3 → [...]

Tăng kích thước m → m' (ví dụ 8)
Rehash từng khóa theo bảng mới:
bucket h_new(A), h_new(B), h_new(C), h_new(D), ...
```

**Rehash không được làm thay đổi tập khóa–giá trị logic**, nhưng vị trí vật lý, bucket và một số iterator/handle có thể thay đổi theo hợp đồng container.

Một lần rehash có thể tốn `Θ(n)` vì cần thăm và phân phối lại `n` mục. Nếu `m` tăng theo một hệ số nhân lớn hơn 1 và các thao tác giữa các lần rehash có chi phí kỳ vọng hằng số, tổng chi phí cấp lại phân bổ qua nhiều lần chèn có thể cho **chi phí khấu hao** tốt.

Cần phân biệt:

- **Kỳ vọng do hashing:** trung bình trên sự ngẫu nhiên của khóa hoặc hàm băm, với giả định phân bố phù hợp.
- **Khấu hao do resize:** phân bổ chi phí của các lần rehash đắt tiền qua một chuỗi thao tác, không cần giả định mỗi lần chèn đều rẻ.
- **Trường hợp xấu nhất của một thao tác:** một lần chèn có thể tạo rehash `Θ(n)`; một tập khóa va chạm nặng có thể khiến tra cứu tuyến tính.
- **Trường hợp xấu nhất của chuỗi thao tác:** còn phụ thuộc chính sách resize, xóa/tombstone, phân bố khóa và chiến lược va chạm.

Nói “insert `O(1)`” mà không phân biệt **kỳ vọng**, **khấu hao** và **xấu nhất** dễ dẫn tới kết luận sai khi thiết kế hệ thống cần độ trễ tối đa dự đoán được.

## 11. Đầu vào đối kháng và rủi ro *hash flooding*

Trong một dịch vụ nhận khóa từ người dùng bên ngoài, kẻ tấn công có thể thử tạo nhiều chuỗi hoặc khóa được băm vào cùng bucket. Nếu một bucket dùng danh sách tuyến tính, xử lý `n` khóa cùng bucket có thể tốn:

```text
Insert theo kiểu kiểm tra không trùng:
khóa thứ 1: kiểm tra 0 mục
khóa thứ 2: kiểm tra 1 mục
...
khóa thứ n: kiểm tra n-1 mục

Tổng phép so sánh ≈ n(n-1)/2 = Θ(n²)
```

Đây là dạng **hash-flooding denial of service** khi dữ liệu không đáng tin và hàm băm/bảng dễ dự đoán. Một số biện pháp thiết kế có thể gồm:

- Dùng thuật toán băm có **khóa bí mật** thích hợp cho dữ liệu đầu vào không tin cậy.
- Hạn chế số lượng/kích thước khóa mỗi yêu cầu và có quota tài nguyên.
- Dùng bucket có chiến lược chống trường hợp va chạm cực đoan nếu môi trường hỗ trợ.
- Theo dõi độ dài chain, số lần dò và độ trễ bất thường.
- Đánh giá mô hình đối thủ: dữ liệu cố định trước khi chọn hash khác với đối thủ thích nghi sau khi quan sát phản hồi.

**Không có một hàm băm tất định từ miền khóa rất lớn vào `m` bucket hữu hạn có thể bảo đảm hoàn toàn không có va chạm.** Một cam kết độ trễ cứng cần phân tích cả cơ chế lưu trữ và mô hình đối thủ, hoặc cân nhắc cấu trúc có cận xấu nhất theo `n` như cây tìm kiếm cân bằng.

### 11.1. Hash dùng trong chương trình không nhất thiết ổn định qua lần chạy

Một số môi trường có thể dùng hạt giống ngẫu nhiên cho hash của kiểu khóa nhất định nhằm chống dữ liệu đối kháng. Vì vậy không nên mặc định giá trị của hàm `hash(...)` trong runtime thích hợp để:

- Lưu làm ID bền vững trong cơ sở dữ liệu.
- Gán phân vùng dữ liệu mà mọi tiến trình phải tính ra kết quả giống nhau qua các phiên chạy.
- Truyền giữa nhiều ngôn ngữ với mong đợi cùng mã băm.

Nếu cần hash **ổn định, có phiên bản và tương thích liên hệ thống**, phải chọn định dạng mã hóa khóa và thuật toán hash với hợp đồng riêng, tách khỏi hàm hash nội bộ của map.

## 12. Bất biến của bảng băm và những lỗi khiến phân bố tốt cũng vô ích

Dù hàm hash có chất lượng cao, một bảng băm vẫn có thể sai nếu các bất biến lưu trữ không đúng.

| Bất biến / quy tắc | Nếu vi phạm sẽ xảy ra gì? |
|---|---|
| Khóa bằng nhau phải tương thích hash | Có thể chèn hai mục logic trùng nhau hoặc không tìm lại được khóa |
| Mỗi khóa logic có đúng một mục trong map/set | `size` sai, update/erase nhắm nhầm mục |
| Mỗi mục nằm ở đúng bucket/chuỗi probe theo trạng thái bảng hiện thời | Tra cứu báo không tìm thấy dù mục vẫn được lưu |
| Resize phải xử lý lại mọi khóa khi quy tắc bucket thay đổi | Mục ở bucket cũ không còn tìm được theo `m` mới |
| `0≤size≤capacity` khi dùng open addressing một mục/slot | Ghi đè hoặc bỏ sót slot |
| Với chaining, `size` bằng tổng số mục trong mọi bucket | Báo độ dài sai và chính sách resize sai |
| Với open addressing, phân biệt EMPTY/OCCUPIED/DELETED | Dò dừng sớm sau khi xóa, mất khả năng tìm khóa |
| Không sửa thuộc tính ảnh hưởng hash/equality của khóa đang lưu | Vị trí hash không tương ứng khóa sau khi đổi |
| Kiểm tra equality sau bước hash | Có thể nhầm hai khóa va chạm thành một |

Lỗi điển hình: sau khi tăng `m` từ 8 lên 16, người viết chỉ mở rộng mảng slot mà **không phân phối lại các mục**. Một khóa từng có `h(k) mod 8 = 3` có thể nay có `h(k) mod 16 = 11`. Nếu không rehash, tìm kiếm theo quy tắc mới sẽ nhìn bucket 11 trong khi khóa vẫn ở bucket 3.

Điểm cần ghi nhớ: **phân bố tốt hỗ trợ hiệu năng, không thay thế bất biến tính đúng đắn**.

## 13. Chọn bảng băm hay cấu trúc khác?

| Nhu cầu / dữ liệu | Cấu trúc đáng cân nhắc | Lý do |
|---|---|---|
| Tra cứu chính xác theo khóa, dữ liệu tin cậy, khóa khá phân tán | **Hash map / hash set** | Thời gian kỳ vọng tốt, cập nhật thuận tiện |
| Cần khóa tăng dần, truy vấn theo khoảng, tiền nhiệm/kế nhiệm | **Cây tìm kiếm cân bằng** | Hỗ trợ thứ tự, chi phí xấu nhất thường `O(log n)` |
| Khóa là ID nguyên liên tiếp trong miền rất nhỏ | **Mảng trực tiếp / bitset** | Truy cập trực tiếp, tránh tính hash và va chạm |
| Dữ liệu gần như bất biến, cần duyệt nhanh và tìm nhị phân | **Mảng khóa sắp xếp** | Locality tốt; tìm `O(log n)`, nhưng cập nhật giữa tốn `O(n)` |
| Cần FIFO/LIFO theo thời điểm | **Queue / stack** | Thứ tự thao tác, không phải tra cứu theo khóa |
| Cần lấy mục có ưu tiên cao nhất | **Heap** | Tối ưu lấy theo ưu tiên; tìm/xóa theo khóa có thể cần chỉ mục bổ trợ |
| Cần quản lý liên kết giữa các đỉnh | **Danh sách kề / ma trận kề đồ thị**, có thể dùng hash set cho láng giềng | Cách biểu diễn cạnh tùy mật độ, tra cứu và duyệt |
| Cần thao tác theo handle nút, chèn/xóa thường xuyên | **Danh sách liên kết**, thường kết hợp hash map để tìm handle | Sửa liên kết `O(1)` sau khi tìm được nút |

### 13.1. Ví dụ thiết kế: tập đỉnh đã thăm trong DFS/BFS

Nếu đồ thị có đỉnh đánh số `0..V-1`, một mảng boolean hoặc bitset làm `visited` thường tiện hơn hash set: mã đỉnh dùng làm chỉ số, không cần hash.

Nếu đỉnh có ID chuỗi, rất thưa hoặc phân tán, hash set giúp lưu các đỉnh đã thăm theo số lượng thực thay vì tạo một mảng cho miền khóa khổng lồ.

Trong cả hai trường hợp, **chi phí duyệt đồ thị** vẫn phụ thuộc số đỉnh và cạnh thực sự xét. Không thể chỉ thay visited bằng bảng băm rồi tuyên bố toàn BFS là `O(1)`.

### 13.2. Ví dụ thiết kế: bộ nhớ đệm LRU

LRU cache thường dùng **hash map** ánh xạ khóa sang nút của **danh sách liên kết kép**:

- Hash map tìm nút theo khóa với kỳ vọng `O(1)` khi giả định băm phù hợp.
- Khi đã có nút, linked list kép chuyển/xóa nút trong `O(1)`.
- Nếu hàng loạt khóa tấn công gây va chạm, thời gian **tìm nút** có thể suy giảm dù thao tác nối liên kết vẫn `O(1)`.

Ví dụ này cho thấy phân tích đầy đủ phải tính **tổng chi phí các cấu trúc kết hợp** và điều kiện của từng cấu trúc, không chỉ nhìn một thao tác riêng.

## 14. Thực nghiệm đánh giá hàm băm: kiểm tra điều gì?

Một thử nghiệm hợp lý có thể đo:

1. **Histogram số khóa mỗi bucket:** có bucket nào đông bất thường không?
2. **Số cặp va chạm:** `\sum_j c_j(c_j-1)/2`, với `c_j` là độ dài bucket.
3. **Chi phí tra cứu thành công/thất bại:** số lần so sánh khóa hoặc số lần dò.
4. **Hệ số tải thực:** `α=n/m` và mức chiếm dụng hiệu quả nếu có tombstone.
5. **Chi phí tính hash:** đặc biệt khi khóa là chuỗi dài.
6. **Thời gian và số lần rehash:** đo các spike độ trễ khi bảng mở rộng.
7. **Bộ nhớ:** bucket rỗng, slot dự trữ, liên kết/nút hoặc metadata.
8. **Sự đa dạng của dữ liệu:** tuần tự, có bước nhảy, khóa có prefix/suffix chung, dữ liệu thật và dữ liệu có khả năng đối kháng.

Đừng chỉ đo thời gian trung bình trên một tập dữ liệu nhỏ, vì một tập khóa có thể vô tình “hợp” với một hàm băm kém. Để kiểm tra rủi ro thiết kế, hãy chủ động tạo các mẫu khóa thể hiện cấu trúc của dữ liệu và đối chiếu với giả định phân tích.

Khi báo cáo kết quả, nên ghi rõ **cấu hình bảng, hàm hash, kích thước `m`, số khóa `n`, phân bố khóa và chiến lược va chạm**. Nếu thiếu các thông số ấy, biểu đồ “hash tốt hơn 30%” có thể không tái lập được và khó khái quát.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Không có va chạm mới là hàm hash tốt.” | Với `n>m`, va chạm chắc chắn; ngay khi `n≤m` cũng có thể xảy ra trong mô hình lý tưởng. |
| “Hai mã hash bằng nhau nghĩa là hai khóa bằng nhau.” | Không; cần kiểm tra equality của khóa. |
| “Hàm `h(k)=k mod m` luôn phân bố đều.” | Phụ thuộc tập khóa và `m`; khóa cùng một lớp đồng dư có thể dồn về một bucket. |
| “Histogram đều ở một mẫu đủ để chứng minh `O(1)` kỳ vọng.” | Cần giả định/xác suất rõ ràng về tương quan, khóa và xử lý va chạm. |
| “Chỉ cần mỗi khóa đều ngẫu nhiên độc lập với bucket.” | Phải làm rõ *độc lập giữa khóa*; phân bố biên đều không đủ. |
| “Chaining đầy thì không thể chèn.” | Với chaining, một bucket có thể giữ nhiều mục; `α>1` vẫn hợp lệ. |
| “Open addressing có thể giữ `α>1`.” | Nếu mỗi slot chứa tối đa một mục, không thể lưu nhiều hơn `m` mục trong `m` slot. |
| “Tải càng gần 1 càng tốt, vì tiết kiệm bộ nhớ.” | Open addressing gần đầy thường phải dò lâu hơn; có đánh đổi đáng kể. |
| “Linear probing tuân theo toàn bộ mô hình hoán vị ngẫu nhiên đều.” | Không; bước nhảy cố định tạo clustering và cần phân tích khác. |
| “Tất cả hash table có trường hợp xấu nhất `O(1)`.” | Chaining tuyến tính và nhiều dạng probing có thể tốn `O(n)`; resize có thể tốn `O(n)`. |
| “Một lần insert luôn `O(1)` nếu trung bình `O(1)`.” | Rehash và va chạm có thể làm một lần insert đắt. |
| “Universal hashing nghĩa là mật mã an toàn.” | Tính phổ dụng là cận xác suất va chạm trên họ hàm; không tự bảo đảm chống đối thủ thích nghi. |
| “Hàm hash càng phức tạp càng tốt.” | Phải cân đối chất lượng phân bố, chi phí tính hash, mô hình đầu vào và rủi ro. |
| “Hash của runtime luôn giống qua các phiên chạy.” | Một số runtime randomize hash; không dùng làm ID bền vững nếu không có hợp đồng ổn định. |
| “Dùng hash tốt thì không cần so sánh khóa khi tra cứu.” | Vẫn cần xác nhận khóa tương đương, xử lý va chạm chính xác. |

## 16. Bài tập tự luyện và gợi ý

**Bài 1 — Va chạm bắt buộc.** Một bảng có `m=20` bucket, chứa `n=21` khóa khác nhau. Có thể thiết kế hàm băm để mọi khóa ở bucket riêng không? Vì sao?

*Gợi ý:* Không. Theo nguyên lý Dirichlet, phải có ít nhất hai khóa cùng bucket.

**Bài 2 — Tập khóa có cấu trúc.** Dùng `h(k)=k mod 8` cho các khóa `8,16,24,32,40`. Hãy tính bucket của từng khóa. Tại sao phép modulo vẫn có thể chạy ổn với một tập khóa khác?

*Gợi ý:* Cả năm vào bucket 0; kết quả phụ thuộc phân bố khóa, không chỉ phép modulo.

**Bài 3 — Tải khác nhau.** Bảng chaining có `n=300,m=100` và open addressing có `n=75,m=100`. Tính `α`. Hai trạng thái có hợp lệ không?

*Gợi ý:* Chaining `α=3` là hợp lệ. Open addressing `α=0,75` là hợp lệ khi còn slot trống.

**Bài 4 — Kỳ vọng bucket.** Nếu `n=1000` khóa được phân bố đều qua `m=250` bucket, độ dài kỳ vọng của một bucket là bao nhiêu? Vì sao không có nghĩa mọi bucket đều dài đúng bằng giá trị đó?

*Gợi ý:* `α=4`; kỳ vọng là trung bình xác suất, các độ dài thực vẫn dao động.

**Bài 5 — Phân bố biên chưa đủ.** Chọn ngẫu nhiên một số `J` đều trong `0..9` và gán `h(k)=J` cho **mọi** khóa. Với từng khóa, phân bố bucket có đều không? Hai khóa khác nhau có va chạm không?

*Gợi ý:* Mỗi khóa có phân bố biên đều, nhưng mọi cặp luôn va chạm vì dùng chung `J`.

**Bài 6 — Cặp va chạm kỳ vọng.** Với `n=50` khóa có bucket độc lập, đều trên `m=1000`, hãy tính số cặp va chạm kỳ vọng. Kết quả này có phải xác suất có ít nhất một va chạm không?

*Gợi ý:* `50·49/(2·1000)=1,225` cặp kỳ vọng. Không: số cặp có thể lớn hơn 1, còn xác suất nằm trong `[0,1]`.

**Bài 7 — Tra cứu chaining.** Một hash set dùng chaining có `n` khóa và `m` bucket, hash thuộc họ universal. Nếu `α=n/m≤0,8`, hãy giải thích vì sao chi phí tra cứu khóa vắng có thể có kỳ vọng `O(1)` với giả định xử lý khóa có chi phí hằng số.

*Gợi ý:* Số khóa va chạm kỳ vọng với truy vấn cố định không quá `n/m≤0,8`, nên tổng công tìm bucket và so sánh có cận hằng số theo `n`.

**Bài 8 — Open addressing gần đầy.** Trong mô hình probing đều lý tưởng, cận kỳ vọng cho tra cứu thất bại là `1/(1-\alpha)`. Tính với `α=0,5`, `0,9` và `0,99`. Rút ra bài học?

*Gợi ý:* Lần lượt `2,10,100`; nên kiểm soát tải, không đợi bảng gần kín mới mở rộng.

**Bài 9 — Xóa trong open addressing.** Giải thích vì sao thay slot vừa xóa bằng trạng thái `EMPTY` có thể khiến một khóa khác không tìm được, dù nó vẫn nằm ở slot xa hơn trong chuỗi dò.

*Gợi ý:* Tra cứu có thể dừng khi gặp `EMPTY` vì cho rằng chưa có khóa nào được đặt sau đó; `DELETED` hoặc thuật toán dồn lại đúng quy tắc sẽ tránh lỗi.

**Bài 10 — Rehash.** Một bảng có `m=8` bucket, sau đó mở lên `m=16`. Vì sao không thể chỉ giữ nguyên các mục trong bucket cũ rồi thay biến `m`?

*Gợi ý:* Quy tắc tính bucket thay đổi; `H(k) mod 8` có thể khác `H(k) mod 16`. Cần phân phối lại mục.

**Bài 11 — Khóa chuỗi.** Tại sao phát biểu “lookup của hash map là `O(1)`” có thể thiếu thông tin khi khóa dài hàng triệu ký tự?

*Gợi ý:* Hash chưa cache và kiểm tra bằng nhau có thể phải đọc nhiều ký tự; cần tính thêm chi phí theo độ dài khóa.

**Bài 12 — Tấn công va chạm.** Một dịch vụ công khai nhận rất nhiều khóa do người dùng đặt. Tại sao dùng một hash dễ dự đoán có thể gây độ trễ cực lớn dù ở dữ liệu bình thường tra cứu nhanh?

*Gợi ý:* Người dùng có thể cố tạo khóa cùng bucket, khiến chain hoặc chuỗi dò dài; cần xem mô hình đối thủ và biện pháp phòng vệ phù hợp.

**Bài 13 — So sánh cấu trúc.** Ứng dụng phải liên tục tìm các khóa trong khoảng `[L,R]` theo thứ tự tăng và đòi cận thời gian xấu nhất rõ. Vì sao cây tìm kiếm cân bằng có thể hợp lý hơn bảng băm thông thường?

*Gợi ý:* Cây giữ thứ tự, hỗ trợ tìm ranh giới và duyệt khoảng; các thao tác theo khóa thường có cận `O(log n)` xấu nhất khi cây cân bằng.

**Bài 14 — Chọn hàm hash trên dữ liệu thật.** Một ứng dụng có ID số nguyên tăng theo bước 256, bảng có `m=256` bucket. Bạn sẽ kiểm tra hiện tượng gì nếu chỉ dùng `h(k)=k mod 256`? Cần thử nghiệm gì trước khi đổi hàm?

*Gợi ý:* Mọi ID có cùng phần dư 0; kiểm tra histogram/độ dài chain, số so sánh, tải, và đo trên dữ liệu thật lẫn mẫu đầu vào có cấu trúc.

---

**Điểm cần nắm:** Một hàm băm **đúng** phải nhất quán với so sánh khóa; một hàm băm **tốt về hiệu năng** cần phân bố thuận lợi cho các khóa thực tế và chiến lược va chạm được dùng. Va chạm tự nó không chứng minh hash kém. Cận kỳ vọng `O(1)` của bảng băm dựa trên **giả định phân bố/xác suất cụ thể**, chi phí xử lý khóa phù hợp và hệ số tải được kiểm soát; một lần rehash có thể tốn `O(n)`, còn va chạm nặng có thể tạo trường hợp xấu nhất tuyến tính. Hãy phân biệt rõ **đều, độc lập, universal hashing, kỳ vọng, khấu hao và xấu nhất** trước khi kết luận nên dùng bảng băm hay cấu trúc khác.
