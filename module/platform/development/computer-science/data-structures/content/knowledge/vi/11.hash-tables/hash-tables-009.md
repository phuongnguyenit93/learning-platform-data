# Hệ số tải và ảnh hưởng đến tìm kiếm, chèn, xóa

## 1. Vì sao cùng một bảng băm có lúc nhanh, lúc chậm?

Một **bảng băm** (*hash table*) dùng hàm băm để xác định vùng tìm kiếm của một khóa. Khi dữ liệu được phân bố hợp lý, các thao tác **tìm kiếm**, **chèn** và **xóa** thường có thời gian kỳ vọng gần hằng số. Nhưng điều đó không có nghĩa cứ có hàm `hash` là mọi thao tác đều luôn `O(1)`.

Giả sử hai bảng băm cùng chứa 700 khóa:

- Bảng thứ nhất có **1.000 ô** để phân bố khóa.
- Bảng thứ hai có **800 ô**.

Bảng thứ hai có mật độ sử dụng cao hơn. Khi các khóa cùng rơi vào một vị trí hoặc phải dò qua các ô đang bị chiếm, công tìm kiếm và chèn có thể tăng. Nếu chọn bảng quá rộng, thời gian có thể tốt hơn nhưng lại dùng nhiều bộ nhớ dự phòng.

Đại lượng mô tả mức sử dụng này là **hệ số tải** (*load factor*). Đây là tham số cốt lõi để cân đối **tốc độ, bộ nhớ và chi phí mở rộng bảng**.

Trong chương **Bảng băm** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài học này gắn với mục tiêu chọn cấu trúc dữ liệu dựa trên **bất biến, thao tác và độ phức tạp thời gian–bộ nhớ**. Bảng băm phục vụ `map`/`set`, nhưng các ứng dụng như bảng ghi nhớ khi duyệt đồ thị, bộ đếm tần suất, cache hay chỉ mục phụ cũng cần hiểu giới hạn của nó; không nên nhầm sự tiện dụng của hash table với đặc tính của mảng, danh sách liên kết, stack, queue, cây hoặc heap.

**Sau bài học, bạn có thể:**

1. Tính `α = n/m` và phân biệt ý nghĩa của nó ở **separate chaining** với **open addressing**.
2. Giải thích hệ số tải tác động thế nào đến tìm kiếm thành công, tìm kiếm thất bại, chèn và xóa.
3. Nhận diện **tombstone** và phân biệt tải theo số phần tử sống với mức chiếm dụng thực tế của dãy dò.
4. Phân tích ngưỡng tăng dung lượng, **rehash**, thu hẹp bảng và độ phức tạp *amortized*.
5. Cài và kiểm tra hai mô hình bảng băm, tránh các lỗi về va chạm, khóa trùng, khóa khả biến và xóa sai.

## 2. Mô hình cơ bản: `n`, `m` và `α`

Ta ký hiệu:

- `n`: số **khóa phân biệt đang tồn tại** trong bảng.
- `m`: số **bucket** hoặc **slot**, tùy phương pháp xử lý va chạm.
- `α`: hệ số tải:

\[
\boxed{\alpha=\frac{n}{m}}
\]

Ví dụ, bảng chứa `n=12` khóa trên `m=16` vị trí có `α=12/16=0{,}75`. Nếu chèn thêm một **khóa mới**, `n` tăng lên 13 và `α=13/16=0{,}8125`, trừ khi thao tác chèn đồng thời làm bảng mở rộng.

Ngược lại, nếu chỉ **thay giá trị của khóa đã có** trong map thì số khóa phân biệt **không đổi**: `n` và `α` đều giữ nguyên.

### 2.1. Cùng công thức, ý nghĩa khác nhau

| Phương pháp xử lý va chạm | `m` là gì? | Hệ số tải có thể lớn hơn 1 không? |
| --- | --- | --- |
| **Separate chaining** (nối chuỗi) | Số bucket; một bucket chứa được nhiều phần tử | **Có.** `α>1` nghĩa là trung bình nhiều hơn một khóa mỗi bucket |
| **Open addressing** (địa chỉ mở) | Số slot trong chính bảng, mỗi slot chứa tối đa một mục sống | Trong bảng hợp lệ, `0≤α≤1`; thường giữ `α<1` để còn slot trống |

Vì vậy, `α=1{,}2` **không phải lỗi** với chaining, nhưng không thể là trạng thái của open addressing nếu mỗi khóa sống dùng một slot và không có nơi lưu trữ phụ.

### 2.2. Hệ số tải không đo trực tiếp số va chạm

`α` chỉ là **tỉ lệ số khóa trên số vị trí**, không cho biết chính xác các khóa phân bố ra sao. Hai bảng có cùng `n` và `m` vẫn có thể rất khác hiệu năng:

```text
Ví dụ chaining: n = 8, m = 4, α = 2

Phân bố tương đối đều:
bucket 0: A → B
bucket 1: C → D
bucket 2: E → F
bucket 3: G → H

Phân bố xấu:
bucket 0: A → B → C → D → E → F → G → H
bucket 1: (rỗng)
bucket 2: (rỗng)
bucket 3: (rỗng)
```

Cả hai đều có `α=2`, nhưng bảng thứ hai có một chuỗi dài 8 phần tử. **Hệ số tải thấp không cứu được hàm băm tệ** hoặc đầu vào đối kháng; ngược lại, chọn hàm băm tốt cũng không xóa được ảnh hưởng khi bảng trở nên quá đầy.

## 3. Trước khi phân tích: va chạm và hai cách xử lý

**Va chạm** (*collision*) xảy ra khi các khóa khác nhau được ánh xạ tới cùng một vị trí ban đầu. Ví dụ với `m=7` và `h(k)=k\bmod 7`:

```text
h(10) = 3
h(17) = 3
h(24) = 3
```

Ba khóa khác nhau cùng có bucket/slot khởi đầu `3`.

**Separate chaining** đặt nhiều mục vào cùng bucket, thường dưới dạng danh sách, mảng động nhỏ hoặc cấu trúc phụ:

```text
bucket 3 ──► (10, A) ──► (17, B) ──► (24, C)
```

**Open addressing** đặt các mục trực tiếp trong mảng slot; khi slot ban đầu bận thì dò sang các slot khác theo một chuỗi `probe`:

```text
Chọn linear probing với m = 7:
slot 0: ·
slot 1: ·
slot 2: ·
slot 3: (10, A)      <- h(10)=3
slot 4: (17, B)      <- h(17)=3, thử slot 3 rồi 4
slot 5: (24, C)      <- h(24)=3, thử 3,4 rồi 5
slot 6: ·
```

**Điểm khác biệt quyết định:** trong chaining, một bucket có thể dài ra. Trong open addressing, các slot của cả bảng là tài nguyên hữu hạn dùng chung; khi ít slot trống, chuỗi dò thường dài ra.

## 4. Separate chaining: `α` và độ dài chuỗi

Với chaining, mỗi bucket chứa một **dãy các mục**. Nếu `n` khóa được phân bố tương đối đều vào `m` bucket, độ dài chuỗi **trung bình** là:

\[
\text{độ dài chuỗi trung bình}=\frac{n}{m}=\alpha.
\]

Ví dụ `m=8`:

| Số khóa `n` | `α=n/m` | Trực giác |
| ---: | ---: | --- |
| 2 | 0,25 | Nhiều bucket rỗng |
| 8 | 1 | Trung bình một khóa/bucket |
| 16 | 2 | Trung bình hai khóa/bucket |
| 40 | 5 | Trung bình năm khóa/bucket |

Từ “trung bình” **không** có nghĩa mọi bucket chứa đúng số mục đó.

### 4.1. Tìm kiếm thành công

Khi tìm khóa đang có, thuật toán:

1. Tính hash và bucket tương ứng.
2. Duyệt các mục trong bucket cho tới khi thấy khóa bằng khóa cần tìm.
3. Trả giá trị hoặc kết quả tìm thấy.

Với phân bố băm gần đều, tìm kiếm trên bucket dạng danh sách có chi phí kỳ vọng `O(1+\alpha)`. Trong mô hình các mục xuất hiện ở vị trí ngẫu nhiên trong chuỗi, số phép so sánh khóa cho một truy vấn thành công có thể xấp xỉ `1+\alpha/2`, tùy giả định về thứ tự chèn và cách chọn khóa cần tìm.

**Trường hợp xấu nhất:** tất cả `n` khóa vào một bucket; tra khóa ở cuối chuỗi có thể tốn `O(n)`.

### 4.2. Tìm kiếm thất bại

Nếu khóa **không có trong bảng**, ta vẫn phải kiểm tra hết bucket tương ứng mới kết luận vắng mặt. Với giả định băm đều, số mục được duyệt trong bucket trung bình là khoảng `α`; tính cả chi phí cố định để chọn bucket, thời gian kỳ vọng là `O(1+\alpha)`.

Khác với tìm thành công có thể dừng giữa chuỗi, **tìm thất bại** thường phải đi hết chuỗi đó. Vì thế tăng `α` có thể khiến truy vấn thất bại tốn công rõ rệt.

### 4.3. Chèn khóa mới và cập nhật khóa cũ

Nếu map không cho khóa trùng:

- Muốn chèn **khóa mới**, thường phải kiểm tra bucket để biết khóa đã tồn tại chưa; sau đó thêm mục mới.
- Nếu **khóa đã tồn tại**, chỉ cập nhật giá trị của mục hiện có, không tăng `n`.

Khi có thao tác `insert` kiểu “cho phép nhiều khóa trùng”, cấu trúc đó có ngữ nghĩa khác `map` thông thường; không được dùng cùng công thức `n` nếu `n` đang định nghĩa là số khóa phân biệt.

Với bucket là danh sách và yêu cầu phát hiện trùng, thao tác chèn map có chi phí kỳ vọng `O(1+\alpha)`; việc gắn node mới vào đầu bucket riêng lẻ có thể `O(1)` nhưng không thay thế chi phí kiểm tra khóa. Chèn rất nhiều khóa có thể cần **rehash** để giữ `α` trong khoảng mong muốn.

### 4.4. Xóa khóa

Để xóa một khóa, tìm đúng bucket, tìm mục tương ứng rồi tháo nó ra. Nếu đã có **tham chiếu tới node và tiền nhiệm**, thao tác nối liên kết có thể `O(1)`; nhưng **xóa theo khóa** vẫn cần tìm mục trong bucket, kỳ vọng `O(1+\alpha)`.

Sau khi xóa thành công, `n` giảm đi một. Các bucket khác không phải dịch chuyển; riêng bucket chứa mục đã xóa được cập nhật.

### 4.5. Bất biến của chaining

1. Mỗi khóa đang có được lưu **đúng một lần** trong bucket xác định bởi hash và `m` hiện tại.
2. Không tồn tại hai mục có khóa **bằng nhau theo quy tắc equality của map**.
3. `n` bằng tổng số mục sống trong tất cả các bucket.
4. Khi resize thay `m`, các khóa phải được **phân phối lại** theo chỉ số bucket mới.
5. Hash và equality phải nhất quán: hai khóa được xem là bằng nhau phải có hash bằng nhau.

## 5. Open addressing: tại sao không nên để `α` tiến sát 1?

Với open addressing, mỗi slot chứa tối đa một mục sống. Ví dụ:

```text
capacity = m = 8
n = 6 mục sống

slot:   0   1   2   3   4   5   6   7
      [ A | B | · | C | D | E | · | F ]

α = 6/8 = 0,75
```

Chỉ còn hai slot trống. Một lần tìm kiếm khóa không tồn tại có thể phải đi qua nhiều slot bị chiếm trước khi gặp **slot thật sự trống** và kết luận thất bại.

Các phương án dò thường gặp:

- **Linear probing:** thử `h(k), h(k)+1, h(k)+2,...` theo modulo `m`.
- **Quadratic probing:** dùng khoảng nhảy phụ thuộc bình phương bước dò; cần thiết kế để chuỗi dò tìm được slot thích hợp.
- **Double hashing:** dùng một hàm băm thứ hai làm bước nhảy; cần bảo đảm bước nhảy và kích thước bảng cho phép thăm đủ vị trí cần thiết.

Khác nhau về chiến lược dò tạo ra hiện tượng **clustering** khác nhau. Hệ số tải cao nói chung làm tăng xác suất phải dò nhiều lần, nhưng số lần dò cụ thể còn phụ thuộc hàm băm và chuỗi dò.

### 5.1. Tìm thành công và không thành công

Với open addressing và **mô hình băm đều lý tưởng** (*uniform hashing*), khi `0≤α<1`, các cận trung bình kinh điển cho số lần dò (bỏ qua chi phí tính hash) là:

- **Tìm thất bại:** tối đa khoảng `1/(1-\alpha)` lần dò kỳ vọng.
- **Tìm thành công:** với `α>0`, tối đa khoảng `(1/\alpha)\ln(1/(1-\alpha))` lần dò kỳ vọng, dưới các giả định ngẫu nhiên và lịch sử chèn phù hợp.

Các biểu thức này **không phải bảo đảm thực nghiệm cho linear probing, quadratic probing hay mọi cài đặt**. Chúng dựa trên mô hình phân bố chuỗi dò lý tưởng, thường được xét khi chưa có tombstone và có thể khác đáng kể với dữ liệu thực.

| `α` | `1/(1-α)` — tham chiếu cho tìm thất bại | Nhận xét |
| ---: | ---: | --- |
| 0,50 | 2 | Còn nửa số slot trống |
| 0,75 | 4 | Khả năng phải dò nhiều hơn |
| 0,90 | 10 | Rất ít slot trống |
| 0,95 | 20 | Chi phí dự kiến nhạy với tăng tải |

Số 2, 4, 10, 20 chỉ **minh họa biểu thức theo giả định**, không phải số lần dò đo được của một bảng cụ thể.

### 5.2. Linear probing và cụm va chạm

Với linear probing, các slot liên tiếp bị chiếm tạo thành **cụm** (*primary clustering*). Cụm dài có thể hút thêm khóa có vị trí băm khởi đầu trong vùng đó, làm nhiều lần dò còn tốn công hơn khi `α` tăng.

Trong mô hình băm ngẫu nhiên thích hợp, **không có xóa**, các công thức xấp xỉ cổ điển cho linear probing là:

\[
\begin{aligned}
E[\text{dò khi tìm thành công}]
&\approx\frac{1}{2}\left(1+\frac{1}{1-\alpha}\right),\\[3pt]
E[\text{dò khi tìm thất bại}]
&\approx\frac{1}{2}\left(1+\frac{1}{(1-\alpha)^2}\right).
\end{aligned}
\]

Ở `α=0{,}9`, biểu thức thứ hai cho khoảng `50{,}5` lần dò — lớn hơn nhiều so với cận minh họa trong mô hình *uniform hashing* ở trên. Không nên đem hai bộ công thức dùng lẫn nhau vì **giả định phân bố khác nhau**. Chúng cùng cho thấy một điều quan trọng: **khi bảng gần đầy, tìm thất bại có thể rất đắt**.

### 5.3. Tác động tới thao tác chèn

Muốn chèn khóa `k`, bảng phải tìm vị trí chứa `k` cũ (để cập nhật) hoặc xác định slot hợp lệ cho khóa mới. Vì thế **chèn khóa mới** thường mang chi phí gần với **tìm kiếm thất bại**, cộng một phép ghi vào slot.

Khi `α` cao, số lần dò tăng; nếu không còn slot có thể chèn, thao tác phải mở rộng bảng hoặc báo đầy, tùy API. Với kiểu bảng động, chiến lược thông thường là kích hoạt **resize/rehash trước khi quá đầy**.

### 5.4. Tác động tới thao tác xóa

Xóa theo khóa vẫn phải **tìm ra khóa**. Nhưng sau khi tìm thấy, không phải lúc nào ta cũng có thể biến slot đó thành `EMPTY` ngay lập tức. Với nhiều kỹ thuật open addressing, điều đó có thể phá chuỗi dò của các khóa phía sau.

Vì vậy ta cần hiểu riêng trạng thái **tombstone**.

## 6. Xóa với tombstone: `α` nhỏ chưa chắc bảng tìm kiếm nhanh

Xét linear probing với `m=7` và `h(k)=k\bmod 7`. Chèn theo thứ tự `10, 17, 24`:

```text
Chỉ số:  0    1    2    3    4    5    6
Slot:   ·    ·    ·   10   17   24    ·
                     ↑
             h(10)=h(17)=h(24)=3
```

Muốn tìm `17`, thuật toán bắt đầu từ slot 3. Nó thấy `10` (không khớp), thử slot 4, thấy `17`.

Nếu xóa `10` bằng cách đánh dấu slot 3 **hoàn toàn trống**, tìm `17` có thể dừng ngay tại slot 3 và **kết luận sai rằng `17` không có**.

### 6.1. Ba trạng thái của một slot

Một thiết kế phổ biến dùng:

- `EMPTY`: slot **chưa từng bị sử dụng** trong chuỗi dò hiện tại kể từ lần xây bảng gần nhất; có thể kết thúc tìm kiếm khóa không tồn tại khi gặp nó.
- `OCCUPIED(key, value)`: slot chứa một mục sống.
- `DELETED` (*tombstone*): trước đây có mục nhưng đã xóa; **không được dùng để dừng** tìm kiếm khóa.

Sau khi xóa `10`:

```text
Chỉ số:  0    1    2       3          4    5    6
Slot:   ·    ·    ·   TOMBSTONE      17   24    ·

Tìm 17:
    3 là TOMBSTONE → tiếp tục
    4 chứa 17     → tìm thấy
```

Khi chèn khóa mới, thuật toán có thể **tái sử dụng tombstone**; nhưng nếu map không cho phép khóa trùng, nó thường phải **dò tiếp để chắc chắn khóa chưa xuất hiện ở phía sau**. Gặp tombstone không đủ để kết luận một khóa mới hoàn toàn.

### 6.2. Hai đại lượng cần theo dõi

Đặt:

- `n`: số mục **sống**.
- `d`: số slot **tombstone**.
- `m`: tổng số slot.

Ta có:

\[
\alpha_{\text{live}}=\frac{n}{m},
\qquad
\beta_{\text{used}}=\frac{n+d}{m}.
\]

`α_live` là hệ số tải tính theo khóa sống; `β_used` mô tả tỷ lệ slot chưa còn ở trạng thái `EMPTY`.

Ví dụ `m=16`, lúc đầu `n=11`, `d=0`:

```text
Trước xóa:
n = 11, d = 0, m = 16
α_live = 11/16 = 0,6875
β_used = 11/16 = 0,6875

Sau khi xóa 7 khóa, để lại 7 tombstone:
n = 4, d = 7, m = 16
α_live =  4/16 = 0,25
β_used = 11/16 = 0,6875
```

Mặc dù chỉ còn bốn khóa sống, các truy vấn đi qua tombstone vẫn có thể phải tiếp tục dò. Vì thế dùng riêng `n/m` để đánh giá chi phí tìm kiếm **sau nhiều lần xóa** có thể quá lạc quan.

**Bất biến:** `n+d≤m`; tombstone không được trả về như một khóa sống; tìm kiếm chỉ được kết thúc khi gặp điều kiện dừng hợp lệ của chuỗi dò, không phải chỉ vì gặp tombstone.

### 6.3. Các cách xử lý khác

Không phải mọi open addressing đều dùng tombstone vĩnh viễn:

- **Rehash cùng kích thước:** xây lại bảng từ các khóa sống, bỏ hết tombstone; `d` trở về 0.
- **Backward-shift deletion** trong một số biến thể linear probing: dồn các mục phía sau theo quy tắc đúng để bảo toàn khả năng tìm kiếm; không thể áp dụng tùy tiện cho mọi chuỗi dò.
- **Robin Hood hashing** hoặc những biến thể hiện đại: có quy tắc dò/xóa/metadata riêng; phải theo đúng bất biến triển khai.

Điểm chung: **xóa phải bảo toàn khả năng tìm thấy các khóa còn sống**. Không thể đánh đổi tính đúng để giảm vài phép gán.

## 7. Rehash, tăng capacity và ngưỡng tải

**Rehash** là quá trình xây lại cách đặt các mục trong bảng. Nó thường diễn ra khi:

1. Hệ số tải vượt **ngưỡng tăng**.
2. Bảng chứa quá nhiều tombstone, cần **làm sạch** dù số khóa sống không nhiều.
3. Bảng quá thưa trong thời gian dài và muốn **thu hẹp bộ nhớ**.

### 7.1. Ví dụ tăng gấp đôi

Giả sử một open addressing có `m=16`, `n=11`, ngưỡng tải dùng cho mô hình là `0{,}70`:

\[
\alpha=\frac{11}{16}=0{,}6875.
\]

Chèn thêm **một khóa mới** mà không resize làm `n=12`, `α=0{,}75>0{,}70`. Nếu chính sách kiểm tra **tải sau chèn**, bảng sẽ mở rộng trước hoặc trong thao tác. Với capacity mới `m'=32`:

\[
\alpha'=\frac{12}{32}=0{,}375.
\]

**Ngưỡng 0,70 chỉ là giá trị minh họa.** Chaining thường chấp nhận hệ số tải cao hơn open addressing; một số biến thể open addressing được thiết kế với ngưỡng khác. Không có ngưỡng bắt buộc áp dụng cho mọi hash table.

### 7.2. Vì sao phải phân bố lại từng khóa?

Nếu chỉ chép nguyên các slot sang buffer dài hơn, không có gì bảo đảm vị trí mới đúng:

```text
m_cũ = 8,  h(13) = 13 mod 8  = 5
m_mới = 16, h(13) = 13 mod 16 = 13
```

Khóa `13` phải được đưa vào chuỗi dò/bucket tương ứng với **kích thước mới**. Với chaining, ta phân bucket lại; với open addressing, ta chèn lại các mục sống vào các slot mới và **không chép tombstone**.

Một quy trình rehash:

```text
REHASH(new_capacity):
    cấp phát bảng mới đủ lớn
    for mỗi mục (key, value) đang sống trong bảng cũ:
        tìm vị trí theo hash và quy tắc va chạm trên bảng mới
        chèn (key, value) vào bảng mới
    thay bảng cũ bằng bảng mới
    cập nhật capacity và metadata
```

Chi phí một lần rehash có thể là `O(m+n)` nếu phải quét `m` slot cũ và xử lý `n` mục sống; với chaining còn có khởi tạo `m'` bucket mới. Nếu `m` và `m'` cùng bậc với `n` theo chính sách duy trì tải, chi phí thường được mô tả gọn là `O(n)`.

### 7.3. Vì sao chèn vẫn `O(1)` *amortized*?

Nếu capacity tăng theo một hệ số cố định `g>1` khi bảng đạt ngưỡng, số mục phải chuyển qua các đợt resize tạo thành tổng gần chuỗi hình học. Sau `N` lần chèn mới, tổng công việc rehash thông thường là `O(N)` trong mô hình khóa băm xử lý hằng số và mức tải được kiểm soát.

Vì vậy:

- **Một lần chèn cụ thể** gây rehash có thể mất `O(n)`.
- **Tổng chi phí phân bổ trên nhiều lần chèn** có thể cho `O(1)` *amortized* cho mỗi lần.
- **Tìm kiếm** không được hưởng lợi trực tiếp từ khái niệm amortized của resize: phải phân tích chi phí truy vấn với tải hiện tại.

Lập luận trên còn dựa vào giả định hash và phân bố dò đủ tốt. Nếu tất cả khóa va chạm bất thường, việc tăng capacity không tự khôi phục chi phí tra cứu kỳ vọng `O(1)`.

### 7.4. Thu hẹp bảng và tránh dao động

Nếu bảng có rất ít khóa sau nhiều lần xóa, có thể thu hẹp để tiết kiệm RAM. Nhưng nếu vừa thu hẹp khi `α<0{,}50` rồi tăng ngay khi `α>0{,}50`, chuỗi thêm/xóa quanh cùng một ngưỡng có thể gây **resize lặp lại**.

Một cách thiết kế là dùng **hysteresis**: ngưỡng thu hẹp thấp hơn đáng kể ngưỡng tăng, ví dụ minh họa tăng khi tải vượt `0{,}70` và chỉ cân nhắc thu hẹp khi tải thấp hơn `0{,}20`, cùng giới hạn capacity tối thiểu. Chọn giá trị chính xác phải theo khối lượng công việc và thư viện đang dùng.

### 7.5. Ảnh hưởng tới bộ nhớ đỉnh

Khi rehash cấp phát bảng mới, bảng cũ và mới có thể tồn tại cùng lúc. Bộ nhớ **đỉnh** lớn hơn đáng kể mức sử dụng sau khi rehash:

```text
Trước:    [m slot cũ] + [n mục sống]
Trong:    [m slot cũ] + [m' slot mới] + dữ liệu/metadata cần chuyển
Sau:                     [m' slot mới] + [n mục sống]
```

Với chaining, mỗi mục có thể cần cấp phát riêng; với open addressing, phần lớn dữ liệu/metadata của slot thường nằm trong buffer. Vì vậy cần đo cả **số byte mỗi slot**, **số mục sống**, **chi phí đối tượng** và **overhead của bộ nhớ trung gian**.

## 8. Độ phức tạp tổng hợp: đừng nhầm kỳ vọng với trường hợp xấu

| Phương pháp | Tìm có khóa | Tìm không có khóa | Chèn khóa mới | Xóa theo khóa |
| --- | --- | --- | --- | --- |
| Chaining, băm đều | `O(1+α)` kỳ vọng | `O(1+α)` kỳ vọng | `O(1+α)` kỳ vọng nếu kiểm tra trùng, chưa tính resize | `O(1+α)` kỳ vọng |
| Open addressing, tải giữ thấp, ít tombstone | `O(1)` kỳ vọng dưới giả định dò tốt | `O(1)` kỳ vọng dưới giả định dò tốt | `O(1)` kỳ vọng/amortized nếu tăng theo hệ số | `O(1)` kỳ vọng để tìm và đánh dấu/xử lý xóa |
| Chaining, trường hợp va chạm xấu | `O(n)` | `O(n)` | `O(n)` nếu phải kiểm tra trùng | `O(n)` |
| Open addressing, trường hợp dò xấu | `O(m)` | `O(m)` | `O(m)` trước resize hoặc khi tìm slot | `O(m)` để tìm khóa |

**Đọc bảng đúng cách:**

- `O(1+α)` không có nghĩa `O(1)` nếu `α` tăng không giới hạn cùng `n`.
- Với chaining, giữ `α≤C` cho một hằng số phù hợp giúp thời gian **kỳ vọng** mỗi thao tác là `O(1)`.
- Với open addressing, giữ tải cách xa 1 **và** xử lý tombstone là điều kiện quan trọng; ngay cả vậy vẫn còn phụ thuộc chất lượng hash/probe.
- Mức `O(m)` biểu thị bảng có thể phải dò tối đa số slot. Với chính sách duy trì `m=\Theta(n)`, nó cũng là `O(n)`.
- Các thuật toán dùng `map`/`set` thường tính thao tác hash là `O(1)` đối với khóa có kích thước cố định. Khóa chuỗi dài có thể cần thêm thời gian tính hash và so sánh.

### 8.1. Bộ nhớ tiệm cận

- **Chaining:** thường `O(m+n)` vì có `m` bucket cùng `n` mục/node. Nếu mỗi node mang con trỏ, header hoặc allocator metadata, overhead có thể đáng kể.
- **Open addressing:** `O(m)` cho mảng slot và metadata kèm theo; ở tải thấp, nhiều slot trống tiêu tốn bộ nhớ dự phòng.
- **Cả hai:** cần tính memory peak khi rehash, overhead của đối tượng khóa/giá trị và chi phí lưu hash nếu triển khai giữ bản hash đã tính.

Tối ưu bộ nhớ bằng tăng `α` có thể làm chậm truy vấn. Giảm `α` để chạy nhanh hơn lại tăng bộ nhớ và có thể làm tăng chi phí quét bảng. Đó là **đánh đổi**, không phải một tối ưu đơn chiều.

## 9. Ví dụ Python 1: bảng băm chaining không tự resize

Ví dụ này **cố tình giữ `m` cố định** để quan sát `α` khi chèn/xóa. Nó không phải lớp tối ưu và không xử lý toàn bộ tình huống production; mục đích là minh họa trực tiếp bucket, khóa trùng và độ dài chuỗi.

```python
class ChainingMap:
    def __init__(self, bucket_count=8):
        if bucket_count <= 0:
            raise ValueError("bucket_count phải dương")
        self._buckets = [[] for _ in range(bucket_count)]
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def load_factor(self):
        return self._size / len(self._buckets)

    def _bucket(self, key):
        index = hash(key) % len(self._buckets)
        return self._buckets[index]

    def put(self, key, value):
        bucket = self._bucket(key)
        for i, (old_key, _) in enumerate(bucket):
            if old_key == key:
                bucket[i] = (key, value)  # Cập nhật, không tăng size.
                return
        bucket.append((key, value))
        self._size += 1

    def get(self, key):
        for old_key, value in self._bucket(key):
            if old_key == key:
                return value
        raise KeyError(key)

    def delete(self, key):
        bucket = self._bucket(key)
        for i, (old_key, value) in enumerate(bucket):
            if old_key == key:
                bucket.pop(i)
                self._size -= 1
                return value
        raise KeyError(key)

    def bucket_lengths(self):
        return [len(bucket) for bucket in self._buckets]


table = ChainingMap(bucket_count=7)
for key in (10, 17, 24):
    table.put(key, str(key))

print(len(table), table.load_factor)  # 3 0.428571...
print(table.bucket_lengths())        # [0, 0, 0, 3, 0, 0, 0]
print(table.get(17))                 # 17

table.put(17, "updated")
print(len(table), table.get(17))     # 3 updated

table.delete(10)
print(len(table), table.load_factor)  # 2 0.285714...
```

Với ví dụ dùng khóa số nguyên nhỏ, `hash(10) % 7`, `hash(17) % 7` và `hash(24) % 7` đều cho cùng bucket `3`, nên tạo ra chuỗi dài 3. Khi **cập nhật khóa `17`**, số mục sống không tăng. Khi xóa `10`, `α` giảm ngay vì `n` giảm, và không cần tombstone ở thiết kế chaining này.

**Vấn đề nếu không resize:** với `m` cố định và `n` tăng liên tục, `α=n/m` tăng không giới hạn. Thời gian duyệt bucket có thể ngày càng lớn. Bảng băm động thật thường có chính sách mở rộng bucket.

## 10. Ví dụ Python 2: linear probing với tombstone và rehash

Lớp dưới đây mô phỏng một hash map dùng **open addressing + linear probing**. Nó phân biệt ba trạng thái bằng hai đối tượng marker riêng `_EMPTY` và `_DELETED`; giá trị `None` vẫn có thể được lưu như dữ liệu thật.

Để giữ ví dụ dễ theo dõi, bảng tăng theo hệ số 2 khi cần và dùng ngưỡng tải `0{,}70`. Khi có nhiều tombstone nhưng số khóa sống còn thấp, lớp có thể **rehash cùng capacity** để loại tombstone.

```python
class LinearProbingMap:
    _EMPTY = object()
    _DELETED = object()
    MAX_USED_LOAD = 0.70

    def __init__(self, capacity=8):
        if capacity < 2:
            raise ValueError("capacity phải ít nhất 2")
        self._slots = [self._EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def live_load(self):
        return self._size / self.capacity

    @property
    def used_load(self):
        return (self._size + self._deleted) / self.capacity

    def _find_slot(self, key):
        """Trả (index, found). Ghi nhớ tombstone đầu tiên nhưng
        không dừng trước khi kiểm tra khóa ở phía sau."""
        start = hash(key) % self.capacity
        first_deleted = None

        for step in range(self.capacity):
            index = (start + step) % self.capacity
            item = self._slots[index]

            if item is self._EMPTY:
                if first_deleted is not None:
                    return first_deleted, False
                return index, False

            if item is self._DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, _ = item
            if stored_key == key:
                return index, True

        # Có thể xảy ra khi mọi slot đều đã được sử dụng.
        return first_deleted, False

    def _rehash(self, new_capacity):
        old_slots = self._slots
        self._slots = [self._EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0

        for item in old_slots:
            if item is self._EMPTY or item is self._DELETED:
                continue
            key, value = item
            index, found = self._find_slot(key)
            assert index is not None and not found
            self._slots[index] = (key, value)
            self._size += 1

    def put(self, key, value):
        index, found = self._find_slot(key)
        if found:
            self._slots[index] = (key, value)
            return

        # Ngưỡng bảo thủ: giả sử chèn thêm một mục sẽ dùng
        # một slot chưa bao giờ sử dụng.
        projected_used = (
            self._size + self._deleted + 1
        ) / self.capacity

        if projected_used > self.MAX_USED_LOAD:
            if (self._size + 1) / self.capacity > self.MAX_USED_LOAD:
                self._rehash(self.capacity * 2)  # Tăng kích thước.
            else:
                self._rehash(self.capacity)      # Dọn tombstone.
            index, found = self._find_slot(key)

        assert index is not None and not found
        if self._slots[index] is self._DELETED:
            self._deleted -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def get(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def delete(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        value = self._slots[index][1]
        self._slots[index] = self._DELETED
        self._size -= 1
        self._deleted += 1
        return value


table = LinearProbingMap(capacity=8)
for key in (3, 11, 19):
    table.put(key, str(key))

print(table.live_load, table.used_load)   # 0.375 0.375
print(table.get(11))                      # 11

table.delete(3)                           # Tạo tombstone.
print(table.live_load, table.used_load)   # 0.25 0.375
print(table.get(11))                      # Vẫn tìm thấy 11.

table.put(11, "updated")                  # Không tạo khóa trùng.
print(len(table), table.get(11))          # 2 updated
```

### 10.1. Đọc đúng ý nghĩa của ví dụ

- `_find_slot` ghi lại tombstone đầu tiên để **tái sử dụng khi chèn**, nhưng vẫn dò tiếp để tìm **khóa đã tồn tại**.
- `get` và `delete` không dừng ở tombstone; vì thế vẫn tìm được khóa nằm sau vị trí vừa xóa.
- Sau `delete`, `live_load` giảm còn `2/8=0{,}25`, nhưng `used_load` vẫn bằng `3/8=0{,}375`.
- Khi rehash, chỉ các mục **đang sống** được đưa sang bảng mới; `_deleted` trở về 0.
- Marker `_EMPTY`, `_DELETED` được so sánh bằng **danh tính `is`**, không so giá trị bằng `==`; một giá trị map là `None` không bị nhầm với ô rỗng.

**Giới hạn mô hình:** lớp không hỗ trợ xóa tự động thu hẹp, iterators, concurrency, đặt giới hạn bộ nhớ hay chiến lược kháng tấn công băm. Trong môi trường sản xuất, nên sử dụng `dict`/`set` hoặc thư viện đã được kiểm thử thay vì tự cài map với mức kiểm chứng minh họa này.

### 10.2. Bất biến quan trọng của ví dụ linear probing

1. Mỗi khóa sống xuất hiện đúng một lần trong một slot dạng `(key, value)`.
2. `_size` đúng bằng số slot sống; `_deleted` đúng bằng số slot tombstone.
3. `0≤_size+_deleted≤capacity`.
4. Chuỗi dò từ `hash(key) % capacity` đến slot chứa khóa **không đi qua một ô `EMPTY` trước đó** theo quy tắc dò.
5. Khi chèn khóa đã có, chỉ thay giá trị; `_size` và `_deleted` không đổi.
6. Khi xóa thành công, số mục sống giảm một và số tombstone tăng một.

Trong code trên, thao tác `put` có thể kích hoạt **rehash chủ động** dựa trên `used_load`. Đây là một chính sách cụ thể để minh họa; các thư viện khác có thể dọn tombstone theo cách và thời điểm khác.

## 11. Những yếu tố ngoài `α` cũng ảnh hưởng hiệu năng

### 11.1. Chất lượng của hàm băm

Nếu nhiều khóa khác nhau có hash trùng hoặc vị trí khởi đầu tập trung, việc giữ `α` nhỏ **không bảo đảm** thao tác nhanh. Một hàm băm tốt cần phân bố khóa tương đối đều trên bucket/slot và tuân thủ quy tắc **khóa bằng nhau phải có hash bằng nhau**.

Với đầu vào có thể bị kẻ tấn công điều khiển, va chạm cố ý có thể gây tiêu tốn CPU. Hệ thống cần xem xét hàm băm phù hợp, randomization hoặc cách xử lý va chạm có giới hạn xấu tốt hơn, tùy ngôn ngữ và yêu cầu an toàn.

### 11.2. Kích thước và tính khả biến của khóa

Tính hash của một chuỗi dài có thể tốn thời gian theo độ dài chuỗi, trừ khi kết quả đã được cache trong cách cài đặt cụ thể. So sánh equality giữa hai khóa cũng có thể không hằng số.

Khóa khả biến là nguồn lỗi nghiêm trọng: nếu hash/equality của khóa thay đổi **sau khi chèn**, bảng có thể không tìm được chính mục đó ở vị trí cũ. Trong Python, list và dict không được dùng làm khóa hash map thông thường; với đối tượng tự định nghĩa cần bảo đảm quan hệ hash/equality nhất quán trong thời gian làm khóa.

### 11.3. Locality và overhead cấp phát

Chaining với mỗi mục là một node có thể phải truy cập nhiều vùng nhớ khác nhau khi duyệt bucket. Open addressing thường lưu các slot trong một buffer, có thể thuận lợi hơn cho tính cục bộ cache; đổi lại phải dành capacity trống và có thể bị clustering.

**Kích thước slot** cũng ảnh hưởng: slot chứa cặp khóa–giá trị trực tiếp, con trỏ tới mục, hash đã tính hay một byte metadata trạng thái sẽ có chi phí khác nhau. Không thể so hai thư viện chỉ bằng số `α` mà bỏ qua bố trí bộ nhớ.

### 11.4. Kiểu truy vấn

Hệ thống có nhiều **tìm kiếm thất bại** (kiểm tra khóa chưa tồn tại) có thể nhạy hơn với tải và tombstone so với hệ thống chủ yếu truy cập khóa đang có. Hệ thống thường xuyên cập nhật **giá trị của khóa sẵn có** không làm `n` tăng, nhưng vẫn trả chi phí dò để xác định mục.

Nếu cần **duyệt có thứ tự** hoặc tìm khóa nhỏ nhất/lớn nhất, hash table thông thường không bảo đảm thứ tự khóa; cây tìm kiếm cân bằng có thể phù hợp hơn, với chi phí `O(log n)` cho thao tác theo khóa nhưng hỗ trợ truy vấn khoảng.

## 12. Tình huống tính toán và quyết định ngưỡng tải

Xét một bảng open addressing với capacity `m=16` và ngưỡng dùng minh họa `0{,}70`.

| Trạng thái | `n` sống | `d` tombstone | `m` | `α_live` | `β_used` | Diễn giải |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Sau 8 lần chèn khóa mới | 8 | 0 | 16 | 0,50 | 0,50 | Còn 8 slot chưa dùng |
| Sau 11 lần chèn | 11 | 0 | 16 | 0,6875 | 0,6875 | Gần ngưỡng |
| Dự tính chèn khóa thứ 12 | 12 | 0 | 16 | 0,75 | 0,75 | Vượt ngưỡng 0,70 nếu không resize |
| Sau khi mở rộng lên 32 rồi chèn | 12 | 0 | 32 | 0,375 | 0,375 | Nhiều slot trống hơn |
| Sau khi xóa 7 khóa, giữ tombstone | 5 | 7 | 32 | 0,15625 | 0,375 | Tải sống thấp nhưng dấu vết dò vẫn còn |
| Rehash cùng 32 slot để dọn | 5 | 0 | 32 | 0,15625 | 0,15625 | Tìm khóa vắng mặt có thể dừng sớm hơn |

Các con số là **một kịch bản tính toán**, không phải log của thư viện Python. Khi áp dụng chính sách cụ thể:

- Ngưỡng tăng cần xem **tải sống** và/hoặc **tải gồm tombstone**, tùy open addressing được chọn.
- Rehash cùng kích thước có ích nếu `d` lớn nhưng `n` còn thấp.
- Thu hẹp bảng chỉ đáng làm nếu tiết kiệm bộ nhớ vượt chi phí rehash và không gây dao động liên tục.
- Nên đo riêng **thời gian tìm thành công**, **tìm thất bại**, **chèn khóa mới** và **xóa**, vì chúng chịu tải khác nhau.

## 13. Lựa chọn cấu trúc và chính sách resize theo bài toán

| Tình huống | Hướng lựa chọn | Lý do |
| --- | --- | --- |
| Map/set thường tra cứu khóa, dữ liệu phân bố khá đều | Hash table, theo dõi load factor | Tra/chèn/xóa kỳ vọng nhanh |
| Chèn/xóa liên tục, cần hạn chế tombstone | Chaining hoặc open addressing có cleanup rõ ràng | Bảo toàn tìm kiếm và giữ chuỗi dò ngắn |
| Bộ nhớ hạn chế, rất nhiều phần tử nhỏ | Cân nhắc open addressing và kích thước slot | Hạn chế node/allocator metadata; không hạ ngưỡng tải quá thấp vô lý |
| Có thể cần xử lý khóa đối kháng | Chọn hàm băm/thiết kế va chạm kháng tấn công | Load factor thấp không đủ chống va chạm cố ý |
| Cần khóa có thứ tự và truy vấn khoảng | Cây tìm kiếm cân bằng hoặc mảng sắp xếp | Hash không bảo đảm thứ tự |
| Miền khóa là số nguyên liên tiếp nhỏ | Mảng đánh dấu hoặc bitset | Truy cập trực tiếp, tránh overhead hash nếu miền phù hợp |
| Chỉ cần quản lý phần tử theo FIFO/LIFO | Queue/stack | Không cần chi phí hash nếu không tra cứu theo khóa |
| Cần lấy phần tử ưu tiên nhất | Heap/priority queue | Hash table không cung cấp thứ tự ưu tiên tự động |

**Quy trình ra quyết định:**

1. Xác định `n` dự kiến, đặc tính khóa, tần suất tăng/giảm dữ liệu.
2. Chọn chaining hoặc open addressing và đặt **ý nghĩa của `m`**.
3. Ước lượng số truy vấn có/không tìm thấy, cùng yêu cầu độ trễ tối đa.
4. Đặt chính sách tăng capacity, xử lý tombstone và, nếu cần, thu hẹp.
5. Kiểm tra hash/equality và khả năng đầu vào tạo nhiều va chạm.
6. Đo trên dữ liệu đại diện: số lần dò, chiều dài bucket, RAM đỉnh khi rehash và throughput.

## 14. Các lỗi suy luận và cài đặt thường gặp

### Lỗi 1 — Coi `α>1` luôn là bảng sai

`α>1` có thể hợp lệ với **chaining**. Với **open addressing** không có lưu trữ phụ, số khóa sống không thể vượt số slot.

### Lỗi 2 — Coi `α` bằng tỉ lệ bucket đã có phần tử

Với chaining, `n/m` là **số mục trung bình trên bucket**, không phải phần trăm bucket không rỗng. Một bucket có thể chứa nhiều khóa, nên “số bucket đang dùng” và `n` khác nhau.

### Lỗi 3 — Cho rằng hash tốt loại bỏ mọi va chạm

Khi số khóa lớn hơn số bucket, va chạm là không thể tránh theo nguyên lý Dirichlet. Hash tốt giúp **phân bố** va chạm thay vì xóa chúng.

### Lỗi 4 — Chỉ đo tìm thành công

Truy vấn khóa vắng mặt có thể phải duyệt hết bucket hoặc chuỗi dò dài. Đo riêng tìm **thành công** và **thất bại**, đặc biệt sau nhiều lần xóa.

### Lỗi 5 — Xóa ô bằng `EMPTY` trong linear probing

Điều này có thể khiến tìm kiếm dừng sớm, bỏ sót mục sống ở phía sau. Dùng tombstone hoặc thuật toán dồn slot được chứng minh đúng cho biến thể đang dùng.

### Lỗi 6 — Chèn ngay vào tombstone đầu tiên mà không tìm khóa trùng

Khóa đang cần cập nhật có thể tồn tại **sau tombstone** trong chuỗi dò. Nếu chèn ngay, map có thể chứa hai mục có cùng khóa, phá bất biến.

### Lỗi 7 — Đổi capacity nhưng không rehash

Đổi `m` làm thay đổi `hash(k) mod m`. Sao chép nguyên vị trí cũ mà không phân bố lại có thể khiến tìm kiếm đi theo chuỗi dò mới và không tìm được khóa.

### Lỗi 8 — Dùng `n/m` để đánh giá open addressing có nhiều tombstone

`n` giảm khi xóa, nhưng tombstone vẫn ảnh hưởng chuỗi dò. Theo dõi thêm `(n+d)/m` hoặc chính sách dọn dẹp phù hợp.

### Lỗi 9 — Nhầm `O(1)` kỳ vọng với `O(1)` trường hợp xấu nhất

Khi khóa va chạm nặng hoặc hash/equality đắt, thao tác có thể tuyến tính. Khi resize, **một lần chèn** cũng có thể phải chuyển toàn bộ mục. Phân biệt **kỳ vọng**, **amortized** và **worst-case**.

### Lỗi 10 — Thu hẹp ngay mỗi khi xóa

Nếu resize quá dễ xảy ra theo hai chiều, chuỗi thêm/xóa gần ngưỡng có thể gây nhiều lần cấp phát lại. Dùng hysteresis, capacity tối thiểu hoặc chiến lược dọn tombstone riêng.

### Lỗi 11 — Coi cập nhật giá trị là chèn khóa mới

Trong map, cập nhật `key` đã tồn tại không làm `n` tăng. Đếm sai khiến `α`, ngưỡng resize và thống kê lệch thực tế.

## 15. Kiểm thử bất biến và đo số lần dò

Khi tự xây dựng hash table, nên viết bài kiểm thử với một **mô hình tham chiếu** (ví dụ `dict` Python) để kiểm tra kết quả logic, đồng thời đo số lần duyệt bucket/slot trong phiên bản tự cài.

### 15.1. Kiểm thử logic map

Với hai lớp minh họa phía trên:

```python
def exercise_map(map_factory):
    table = map_factory()
    table.put("alpha", 1)
    table.put("beta", 2)
    table.put("alpha", 3)        # Cập nhật khóa cũ.

    assert len(table) == 2
    assert table.get("alpha") == 3
    assert table.get("beta") == 2

    assert table.delete("alpha") == 3
    assert len(table) == 1

    try:
        table.get("alpha")
    except KeyError:
        pass
    else:
        raise AssertionError("Khóa đã xóa vẫn tìm thấy")

    table.put("alpha", None)     # Giá trị None hợp lệ.
    assert table.get("alpha") is None
    assert len(table) == 2


exercise_map(lambda: ChainingMap(bucket_count=8))
exercise_map(lambda: LinearProbingMap(capacity=8))
```

Đoạn code trên cần được đặt **sau** định nghĩa `ChainingMap` và `LinearProbingMap` trong cùng chương trình. Đây là kiểm thử hành vi cơ bản, không thay thế toàn bộ kiểm thử ngẫu nhiên, kiểm thử hiệu năng và tình huống cấp phát thất bại.

### 15.2. Bộ trường hợp biên quan trọng

1. Bảng rỗng: tìm/xóa khóa chưa tồn tại.
2. Nhiều khóa khác nhau cùng hash/bucket.
3. Cập nhật một khóa đã có: `size` không tăng.
4. Xóa khóa ở **đầu, giữa, cuối** của chuỗi dò.
5. Chèn khóa vào bảng có tombstone rồi tìm khóa đã có **ở phía sau tombstone**.
6. Kích hoạt rehash khi bảng đang có nhiều khóa; mọi giá trị cũ vẫn tìm thấy.
7. Rehash chỉ để dọn tombstone, không đổi `n`.
8. Xóa rồi chèn lại cùng một khóa nhiều lần.
9. Giá trị `None`, số `0` hoặc chuỗi rỗng: không được lẫn với marker slot.
10. Khóa có hash trùng nhưng equality khác; khóa bằng nhau phải có hash bằng nhau.

### 15.3. Đo đúng đại lượng

Ngoài thời gian chạy, có thể ghi:

- **Chaining:** độ dài bucket trung bình, độ dài bucket dài nhất, số so sánh khóa trên lượt tìm có/không thấy.
- **Open addressing:** số probe trên lượt tìm có/không thấy, chiều dài cụm slot bị chiếm, `α_live` và `β_used`.
- **Rehash:** số lần cấp phát lại, số mục chuyển, thời gian và bộ nhớ đỉnh trong lần resize.
- **Workload:** số khóa mới, số lần cập nhật giá trị khóa cũ, số lần xóa, phần trăm truy vấn thất bại.

Các thống kê này giúp phân biệt **bảng quá đầy**, **tombstone tích lũy**, **hash phân bố tệ** và **khóa quá đắt để hash/so sánh**.

## 16. Bài tập tự kiểm tra

**Bài 1 — Tính hệ số tải.** Một bảng chaining có `m=10` bucket, `n=24` khóa phân biệt. Tính `α`. Trạng thái này có hợp lệ không? Nếu thêm 6 khóa mới, `α` thành bao nhiêu?

**Bài 2 — Cùng tải, khác phân bố.** Hai bảng có `m=5`, `n=10` nhưng một bảng chia đều 2 mục/bucket, bảng kia dồn 8 mục vào một bucket. Vì sao cùng `α=2` nhưng thời gian tìm kiếm có thể khác nhau?

**Bài 3 — Tra thất bại trong open addressing.** Giả sử `α=0{,}75` và `α=0{,}90`. Tính `1/(1-\alpha)` ở mỗi trường hợp; giải thích vì sao kết quả chỉ có ý nghĩa trong mô hình giả định tương ứng.

**Bài 4 — Xóa trong linear probing.** Với `m=7` và khóa `10,17,24` cùng hash về slot 3, hãy mô tả vị trí sau chèn. Nếu xóa `10`, tại sao không được biến slot 3 thành `EMPTY`? Khi tìm `24`, phải đi qua trạng thái nào?

**Bài 5 — Tải sống và tải đã sử dụng.** Một bảng có `m=32`, `n=10` mục sống và `d=12` tombstone. Tính `α_live`, `β_used`. Nếu rehash cùng `m` để dọn tombstone, hai đại lượng đổi thế nào?

**Bài 6 — Chèn khóa cũ.** Map có `n=100`, `m=128`. Gọi `put("A", new_value)` khi `"A"` đã tồn tại có làm `n` tăng không? Điều gì xảy ra nếu thuật toán chèn không tiếp tục dò sau tombstone?

**Bài 7 — Resize.** Với `m=16`, `n=11` và ngưỡng `0{,}70`, một lần chèn khóa mới cần quyết định gì? Nếu tăng `m` lên 32, `α` sau thao tác là bao nhiêu? Tại sao phải rehash?

**Bài 8 — Phân tích tổng chi phí.** Giải thích vì sao một lần chèn có thể `O(n)` do resize nhưng chuỗi chèn nhiều khóa vẫn có thời gian **amortized** `O(1)`, với những giả định cần thiết.

**Bài 9 — Chọn cấu trúc.** Ứng dụng A có nhiều truy vấn khóa vắng mặt; ứng dụng B chèn/xóa liên tục; ứng dụng C cần truy vấn các khóa nằm trong khoảng `[a,b]` theo thứ tự. Bạn sẽ theo dõi đại lượng nào và cân nhắc hash table hay cây cân bằng thế nào?

**Bài 10 — Thiết kế phép đo.** Hãy đề xuất một benchmark so sánh hai ngưỡng tải, chẳng hạn `0{,}55` và `0{,}80`, trên cùng các tập khóa. Phải đo những loại truy vấn và chi phí bộ nhớ nào để tránh kết luận sai?

### Gợi ý đáp án ngắn

- **Bài 1:** `α=24/10=2{,}4`; hợp lệ trong chaining. Sau thêm 6 khóa, `α=30/10=3`.
- **Bài 3:** với `α=0{,}75` được `4`; với `α=0{,}90` được `10`. Đó là giá trị biểu thức tham chiếu theo giả định uniform hashing, không phải đo trực tiếp.
- **Bài 4:** `10,17,24` lần lượt ở slot `3,4,5`. Xóa `10` cần tombstone; tìm `24` phải đi qua tombstone ở 3, khóa `17` ở 4 rồi tới 5.
- **Bài 5:** `α_live=10/32=0{,}3125`, `β_used=22/32=0{,}6875`. Dọn tombstone giữ `α_live`, đưa `β_used` về `0{,}3125`.
- **Bài 7:** nếu không resize thì `12/16=0{,}75>0{,}70`; tăng lên 32 cho `12/32=0{,}375`. Vị trí theo hash và phép modulo thay đổi khi capacity thay đổi.

## 17. Ghi nhớ

**Hệ số tải** `α=n/m` là chỉ báo cơ bản về mật độ sử dụng bảng băm. Với **separate chaining**, `α` là số khóa trung bình trên mỗi bucket và **có thể lớn hơn 1**; tìm/chèn/xóa theo khóa có thời gian kỳ vọng `O(1+\alpha)` khi băm phân bố tốt. Với **open addressing**, `α` phải nhỏ hơn 1 để duy trì slot trống; khi `α` tiến gần 1, đặc biệt với linear probing, số lần dò khi tìm thất bại và chèn có thể tăng mạnh. Sau khi xóa, **tombstone** làm xuất hiện khác biệt giữa tải khóa sống `n/m` và tải slot đã dùng `(n+d)/m`. **Rehash** giúp mở rộng, dọn tombstone hoặc thu hẹp nhưng có chi phí riêng lẻ lớn; chiến lược tăng theo hệ số có thể cho chi phí chèn **amortized `O(1)`** trong điều kiện thích hợp. Hãy đánh giá **phân bố hash, kiểu truy vấn, bộ nhớ đỉnh và bất biến xóa** bên cạnh hệ số tải để lựa chọn và vận hành bảng băm đúng.
