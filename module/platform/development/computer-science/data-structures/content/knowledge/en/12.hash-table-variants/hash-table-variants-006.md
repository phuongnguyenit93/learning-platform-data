# Băm hopscotch và vùng lân cận của một ô

Trong chương **Biến thể bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta đã gặp bài toán quan trọng: hai khóa khác nhau có thể được hàm băm đưa tới cùng một vị trí. Với bảng băm địa chỉ mở (*open addressing*), những khóa va chạm phải được đặt ở các ô khác trong **cùng một bảng**. Khi cần tra một khóa, thuật toán phải biết cần xem những ô nào, theo thứ tự nào, và khi nào có thể kết luận khóa không tồn tại.

**Hopscotch hashing (băm hopscotch)** là một biến thể địa chỉ mở tập trung vào ý tưởng:

> Mỗi khóa phải được đặt **trong một vùng lân cận có kích thước giới hạn** tính từ ô gốc `home` do hàm băm xác định. Nếu ô trống đang ở quá xa, thuật toán thử **di chuyển một số khóa khác** trong phạm vi hợp lệ để đưa chỗ trống tiến về gần `home`.

Nhờ giữ các khóa gần ô gốc và duy trì **bitmap vùng lân cận**, phép tìm chỉ cần kiểm tra một số lượng ô hữu hạn do tham số `H` quy định. Đổi lại, phép thêm có thể phải thực hiện nhiều bước di chuyển, thậm chí không chèn được dù bảng vẫn còn ô trống và phải xây lại bảng.

Bài học trình bày đầy đủ cách biểu diễn, bất biến, công thức thăm dò, thuật toán thêm/tìm/xóa, chứng minh tính đúng, ví dụ Python và phân tích độ phức tạp thời gian/bộ nhớ. Các nguyên tắc còn giúp so sánh bảng băm với mảng, danh sách liên kết, stack, queue, cây, heap và đồ thị để chọn cấu trúc phù hợp theo tải sử dụng.

## 1. Ô gốc, vùng lân cận và khoảng cách vòng

Giả sử bảng có `m` ô, đánh số từ `0` tới `m-1`. Với khóa `k`, **ô gốc (home bucket)** được tính:

\[
h(k)=\operatorname{hash}(k)\bmod m.
\]

Chọn một tham số `H`, gọi là **kích thước vùng lân cận** (*neighborhood size*), thỏa:

\[
1\le H\le m.
\]

Trong mô hình **bảng vòng (circular table)** của bài này, vùng lân cận của ô gốc `h` gồm đúng `H` vị trí:

\[
N_H(h)=\{(h+d)\bmod m\mid 0\le d<H\}.
\]

Đặt khoảng cách vòng theo hướng tiến từ `h` đến ô `j` là:

\[
\operatorname{dist}(h,j)=(j-h)\bmod m,\qquad 0\le\operatorname{dist}(h,j)<m.
\]

Một mục có khóa `k` được đặt đúng quy tắc khi:

\[
\operatorname{dist}(h(k),\operatorname{slot}(k))<H.
\]

Đây là **bất biến lân cận** quan trọng nhất của hopscotch hashing.

### 1.1. Ví dụ `m=12`, `H=4`

Khóa `A` có `h(A)=2` chỉ được phép nằm ở một trong bốn ô:

```text
Chỉ số:   0  1  2  3  4  5  6  7  8  9  10 11
               ┌───────────┐
               ▼           ▼
          ... [2][3][4][5] ...
               0  1  2  3    ← độ lệch so với home=2

Vùng N₄(2) = {2, 3, 4, 5}.
Không được lưu khóa có home=2 tại ô 6 nếu giữ H=4.
```

Điểm cần nhớ: **ô gốc không nhất thiết chứa chính khóa có home bằng ô đó**. Một ô đang trống hoặc đang giữ khóa thuộc về ô gốc khác đều có thể có metadata lân cận của riêng nó.

### 1.2. Vùng lân cận có thể đi qua cuối bảng

Với `m=12`, `H=4` và `home=10`:

```text
Chỉ số:   0   1   2   3   4   ...   9  10  11
          ↑   ↑                           ↑   ↑
          d2  d3                          d0  d1

N₄(10) = {10, 11, 0, 1}.
```

Cộng chỉ số rồi lấy modulo `m` bảo đảm thuật toán vẫn đúng khi vùng lân cận **quấn vòng**. Không thể kiểm tra bằng điều kiện số học `slot >= home` trên toàn bảng; phải dùng khoảng cách modulo.

### 1.3. `H` không phải số phần tử hiện có

- `m` là **số ô thực tế** trong bảng.
- `n` là **số khóa đang có**.
- `H` là **số vị trí tối đa mà một khóa được phép chiếm tính từ home**.

Một bảng `m=1.024`, `H=32` có thể lưu nhiều hơn 32 phần tử, vì mỗi khóa có thể có **home khác nhau**. Nhưng nếu hơn 32 khóa khác nhau có **cùng một home**, chúng không thể cùng nằm trong một vùng chỉ có 32 vị trí; việc chèn tất cả là **bất khả thi** dưới quy tắc này, dù nhiều ô khác của bảng còn trống.

## 2. Bitmap lân cận: biết cần tìm ở đâu

Thử lần lượt cả `H` ô trong vùng lân cận là một cách tìm đơn giản. Hopscotch hashing thường lưu thêm **bitmap (hop information)** cho từng ô gốc để biết **độ lệch nào thực sự đang chứa một khóa có home tại đó**.

Với mỗi ô gốc `h`, lưu một số nguyên `hop[h]` gồm `H` bit có ý nghĩa:

\[
\operatorname{bit}_d(hop[h])=1
\iff
\text{ô }(h+d)\bmod m\text{ đang giữ khóa có home }h.
\]

Các bit còn lại bằng 0. Một ô vật lý chứa mục dữ liệu và bản thân nó cũng có một bitmap riêng, vì nó đồng thời có thể là home của các khóa khác.

### 2.1. Minh họa với hai khóa cùng home

Giả sử `H=4` và hai khóa `A`, `B` đều có `home=2`. Chúng được lưu tại ô 2 và 3:

```text
Ô:         0  1  2  3  4  5  6  ...
Dữ liệu:  [-][-][A][B][-][-][-] ...

home(A) = 2, dist(2,2) = 0
home(B) = 2, dist(2,3) = 1

hop[2] = 0011 (nhị phân, bit thấp bên phải)
           ^^
           ||── bit 0 = 1: ô 2 giữ khóa có home 2
           |─── bit 1 = 1: ô 3 giữ khóa có home 2
```

Nếu ô 4 đang giữ khóa `C` với `home(C)=4`, thì `hop[4]` có bit 0 bằng 1. **`hop[2]` không đánh dấu ô 4** vì `C` không có home là 2, dù ô 4 nằm trong vùng lân cận của home 2.

### 2.2. Bất biến bitmap

Với mọi `h` và `d` thuộc `[0,H)`:

1. Nếu bit `d` của `hop[h]` bằng 1 thì ô `(h+d) mod m` **đang chứa một mục hợp lệ** với `home(key)=h`.
2. Nếu một mục có `home(key)=h` đang nằm tại ô `(h+d) mod m` thì bit `d` **phải** bằng 1.
3. Mỗi ô vật lý chứa **tối đa một** mục.
4. Mỗi khóa logic xuất hiện **tối đa một lần** trong bảng, theo quan hệ bằng nhau được định nghĩa.

Tập các bit 1 và tập vị trí thực tế của khóa có home `h` phải **khớp chính xác**. Nếu thiếu bit, tìm kiếm có thể báo vắng mặt sai. Nếu có bit thừa, thuật toán đọc một ô không còn thuộc home đó và có thể trả kết quả sai hoặc vi phạm invariant.

### 2.3. Tại sao bitmap giúp tìm nhanh?

Muốn tìm `key` có `home=h`, thuật toán:

1. Đọc `hop[h]`.
2. Duyệt **chỉ các bit 1** trong bitmap.
3. Với mỗi bit `d`, đọc ô `(h+d) mod m` và so sánh khóa.
4. Nếu không có khóa bằng nhau trong các ô được đánh dấu, kết luận không tìm thấy.

Vì bitmap chỉ có `H` vị trí hợp lệ, số ô phải kiểm tra **không vượt `H`**, chưa tính chi phí của hàm băm và so sánh khóa.

Nếu `H` là một hằng số nhỏ, ví dụ 32 hoặc 64, và bitmap thao tác trong một từ máy, số lần truy cập ô của phép tìm được **chặn bởi một hằng số không phụ thuộc `n`**. Đây là lợi ích nổi bật của hopscotch hashing.

Tuy nhiên, “tìm nhiều nhất `H` ô” **không có nghĩa** mọi lần tìm luôn chỉ mất một lần truy cập bộ nhớ: còn chi phí cache, so sánh các khóa dài, đồng bộ và hàm băm. Nếu `H` thay đổi theo kích thước đầu vào, ta nên ghi **O(H)** cho số ô kiểm tra.

## 3. Phép tìm: đọc bitmap, không dò tới khi gặp EMPTY

Mã giả:

```text
find(key):
    h = hash(key) mod m
    bits = hop[h]

    for mỗi bit d đang bằng 1 trong bits:
        j = (h + d) mod m
        if table[j].key == key:
            return table[j].value

    return NOT_FOUND
```

Trong một **bảng địa chỉ mở tuyến tính** (*linear probing*) thông thường, phép tìm có thể bắt đầu ở `home` rồi dò cho tới khi thấy ô chưa từng sử dụng. Nếu xóa mục giữa đường, thường phải dùng *tombstone* để không cắt đứt chuỗi tìm.

Với thiết kế hopscotch trong bài này, tra cứu **không dừng ở ô EMPTY đầu tiên**. Nó được dẫn trực tiếp bởi bitmap của home. Do đó, các ô trống nằm xen giữa các mục vẫn hoàn toàn hợp lệ.

### 3.1. Ví dụ có ô trống giữa vùng lân cận

```text
home = 5, H = 4
Chỉ số:        5    6    7    8
Dữ liệu:      [A]  [-]  [B]  [-]
Độ lệch:       0    1    2    3

hop[5] = 0101 (bit 0 và bit 2).
```

Tìm khóa `B` phải đọc bitmap, sau đó kiểm tra ô 5 và ô 7. Gặp ô 6 trống **không cho phép kết luận `B` vắng mặt**; nếu dùng cách dừng sớm như linear probing, phép tìm có thể sai.

### 3.2. Phân biệt khóa trùng và hash trùng

Nếu hai khóa khác nhau có cùng home, bitmap sẽ có nhiều bit 1. Phép tìm vẫn phải so sánh **khóa thật**, không được coi cùng hash hay cùng home là cùng khóa.

Một thao tác `put(k,v)` phải tìm xem khóa `k` đã có chưa. Nếu có, cập nhật giá trị ở ô hiện tại, **không thêm bản ghi thứ hai** và không tăng `size`.

## 4. Phép chèn: đặt gần home hoặc kéo ô trống về gần

Giả sử muốn thêm một khóa `X` có `home=h`.

**Trường hợp dễ:** tồn tại ô EMPTY trong vùng `N_H(h)`. Chọn một ô đó, ghi `X`, rồi bật bit tương ứng trong `hop[h]`. Bất biến lân cận được bảo toàn.

**Trường hợp khó:** mọi ô trong vùng `N_H(h)` đều đã có phần tử, nhưng ở **xa hơn** có một ô trống. Thuật toán có thể di chuyển một vài mục đã có, sao cho:

- Mỗi mục được chuyển vẫn nằm **trong vùng lân cận của home riêng của nó**.
- Ô trống vừa được tạo chuyển **gần hơn về phía home của `X`**.
- Bitmap của mọi home bị ảnh hưởng được cập nhật chính xác.

Nếu không thể tìm được cách di chuyển hợp lệ theo chiến lược, phép chèn phải báo thất bại hoặc thử **rehash / mở rộng / đổi chiến lược phân bố khóa**.

### 4.1. Một ví dụ không cần di chuyển

```text
m = 12, H = 4, home(X) = 2

Chỉ số:  2   3   4   5
Dữ liệu: [A] [B] [-] [D]

Ô 4 trống và dist(2,4) = 2 < H.
Đặt X vào ô 4.
Bật bit 2 trong hop[2].
```

Không cần dịch khóa nào. Tuy nhiên, **không được chỉ kiểm tra ô 2 rồi báo va chạm thất bại**: định nghĩa lân cận cho phép `X` ở các ô 2, 3, 4 hoặc 5.

### 4.2. Ví dụ cần di chuyển một khóa

Chọn `m=12`, `H=4` và dữ liệu:

| Ô | Khóa đang lưu | Home của khóa | Độ lệch trong home |
|---:|---|---:|---:|
| 2 | `A` | 2 | 0 |
| 3 | `B` | 2 | 1 |
| 4 | `C` | 4 | 0 |
| 5 | `D` | 5 | 0 |
| 6 | EMPTY | — | — |

Muốn thêm khóa `X` với `home(X)=2`:

```text
Chỉ số:     2     3     4     5     6
Trước:     [A]   [B]   [C]   [D]   [-]
            └───────────────┘
             vùng hợp lệ của X = {2,3,4,5}

Ô trống đầu tiên tính từ home(X) là ô 6.
dist(2,6)=4, không hợp lệ vì H=4.
```

Để đưa ô trống về gần 2, ta xét mục `C` đang ở ô 4 và có home là 4. Chuyển `C` từ ô 4 sang ô 6:

- Khoảng cách mới của `C` tính từ home 4 là `dist(4,6)=2`.
- Vì `2 < H=4`, `C` **vẫn ở trong vùng lân cận hợp lệ** của mình.
- Ô 4 trở thành trống; vị trí đó nằm trong vùng lân cận của `X`.

```text
Bước 1: dời C từ ô 4 sang ô 6
Chỉ số:     2     3     4     5     6
           [A]   [B]   [-]   [D]   [C]

hop[4]: xóa bit 0, bật bit 2

Bước 2: đặt X vào ô 4
Chỉ số:     2     3     4     5     6
           [A]   [B]   [X]   [D]   [C]

hop[2]: bật bit 2
```

Vậy **không cần dời toàn bộ đoạn dữ liệu** như khi chèn giữa mảng đã sắp xếp. Ta chỉ di chuyển một mục phù hợp rồi sử dụng chỗ trống mới. Những mục khác, gồm `A`, `B` và `D`, không cần đổi vị trí.

Điểm tinh tế: **mục `C` có home khác home của `X`**. Ta chỉ được di chuyển `C` vì vị trí mới vẫn hợp lệ **đối với home của `C`**, không phải vì nó gần home của `X`.

## 5. Thuật toán chuyển chỗ trống bằng hoán đổi có điều kiện

Với bảng vòng và khóa mới có home `h`, trước tiên tìm ô trống đầu tiên theo hướng tăng chỉ số vòng:

```text
free = h, h+1, h+2, ... (mod m)
```

Gọi `d = dist(h, free)`. Nếu `d < H`, chèn ngay.

Nếu `d >= H`, ta thử di chuyển một mục cũ từ một vị trí **đứng trước `free`** sang ô `free`, nhưng mục đó phải vẫn nằm trong vùng lân cận của **home riêng**.

### 5.1. Quy tắc chọn ứng viên

Với mỗi `back` trong `H-1, H-2, ..., 1`:

1. Chọn một ô gốc ứng viên:

   \[
   c=(free-back)\bmod m.
   \]

2. Xem bitmap `hop[c]`. Tìm một bit `offset` đang bằng 1 và thỏa:

   \[
   0\le offset<back.
   \]

3. Mục đang nằm ở `source=(c+offset) mod m` có home là `c`. Nếu chuyển nó sang `free`, khoảng cách mới tới home `c` là `back`.

4. Vì `back < H`, phép chuyển **bảo toàn vùng lân cận** của mục cũ. Ta cập nhật:

   - `table[free] ← table[source]`.
   - `table[source] ← EMPTY`.
   - Xóa bit `offset` và bật bit `back` trong `hop[c]`.
   - Coi `source` là vị trí trống mới.

Ô trống đã đi ngược về phía home `h` theo một số bước dương:

\[
\Delta=back-offset\ge1.
\]

Vì `back≤H-1≤d` khi vòng lặp đang chạy, các ứng viên nằm trên đoạn đi từ home mục tiêu đến vị trí trống. Do đó, **khoảng cách từ `h` tới ô trống giảm**:

\[
d_{\mathrm{new}}=d_{\mathrm{old}}-(back-offset).
\]

Lặp cho đến khi `d < H`, khi đó đặt khóa mới vào ô trống và cập nhật bitmap tại `h`.

### 5.2. Mã giả

```text
insert_new(key, value):
    h = home(key)
    free = find_empty_forward_from(h)
    if no_free:
        FAIL_OR_REHASH

    d = dist(h, free)

    while d >= H:
        moved = false

        for back from H-1 down to 1:
            c = (free - back) mod m

            tìm offset có bit 1 trong hop[c] và offset < back
            if không có:
                continue

            source = (c + offset) mod m

            table[free] = table[source]
            table[source] = EMPTY

            clear bit offset in hop[c]
            set bit back in hop[c]

            free = source
            d = d - (back - offset)
            moved = true
            break

        if not moved:
            FAIL_OR_REHASH

    table[free] = (key, value)
    set bit d in hop[h]
```

**Điều kiện an toàn:** trong bài dùng `H≤m` và phép dò trong phạm vi tối đa `m` ô. Phải kiểm tra khóa đã tồn tại **trước** khi tìm chỗ chèn để không phá bất biến duy nhất của map/set.

### 5.3. Vì sao thuật toán không chạy vòng lặp vô hạn?

Trong mỗi lần di chuyển thành công:

\[
d_{\mathrm{new}}<d_{\mathrm{old}}.
\]

`d` là số nguyên không âm và lúc bắt đầu nhỏ hơn `m`. Vì vậy, vòng lặp chỉ có thể di chuyển hữu hạn lần trước khi:

- Đưa ô trống vào vùng `d < H` rồi chèn thành công; hoặc
- Không tìm được ứng viên di chuyển hợp lệ, khi đó phải dừng và thực hiện chính sách thất bại.

Tuy nhiên, **kết thúc hữu hạn không đồng nghĩa luôn thành công**. Một bảng còn nhiều ô trống vẫn có thể không có chuỗi dịch chuyển phù hợp với bất biến `H`.

### 5.4. Không phải lúc nào cũng có khóa để “nhảy” ra xa

Giả sử `H=3` và đã có ba khóa khác nhau đều có home 0, được đặt tại các ô `0,1,2`. Khóa thứ tư cũng có home 0:

```text
home=0, H=3

Ô:    0   1   2   3   4   5   ...
      [A] [B] [C] [-] [-] [-] ...

Bốn khóa cùng home phải nằm trong N₃(0)={0,1,2}.
Nhưng vùng chỉ có ba ô.
```

Không có cách di chuyển nào giữ cả bốn khóa trong vùng đó vì **không đủ số vị trí**. Dù bảng có 100 ô, nếu tất cả bốn khóa luôn băm tới cùng home thì chỉ tăng `m` có thể **không giải quyết** vấn đề.

Khi gặp trường hợp này, cần xem xét **hàm băm, cách trộn hash, seed, kích thước vùng lân cận hoặc phương án dự phòng như chaining**, không chỉ đơn giản tăng số bucket.

## 6. Chứng minh tính đúng của ba thao tác

### 6.1. Khi thêm không cần di chuyển

Nếu ô trống `j` có `dist(home(key),j)<H`:

- Đặt khóa vào `j` bảo toàn bất biến lân cận.
- Bật bit của home ở đúng độ lệch giúp phép tìm nhìn thấy khóa.
- Không thay đổi mục khác.
- Chỉ tăng `size` nếu đây là khóa mới.

### 6.2. Khi thêm có di chuyển

Giả sử trước một bước chuyển, mọi mục cũ đều thỏa bất biến. Ta chuyển một mục có home `c` từ offset `old` sang offset `back` với `0≤old<back<H`:

- Mục mới nằm ở `(c+back) mod m`, vẫn hợp lệ.
- Bitmap `hop[c]` được đổi từ bit `old` sang bit `back`, nên phản ánh đúng chỗ mới.
- Mục khác không thay đổi.
- Ô nguồn trở thành EMPTY và vẫn có thể được dùng làm ô trống tiếp theo.

Bởi vậy, mỗi bước chuyển **bảo toàn invariant cho tất cả mục đang có**. Khi ô trống đủ gần home của khóa mới, đặt khóa mới và bật đúng bit hoàn tất thao tác.

### 6.3. Khi tìm khóa

Nếu khóa đang tồn tại ở ô `j` và có home `h`, bất biến đảm bảo `d=dist(h,j)<H` và bit `d` của `hop[h]` bằng 1. Phép tìm duyệt các bit 1 nên chắc chắn kiểm tra `j`; nếu quan hệ bằng nhau nhất quán, nó tìm thấy khóa.

Nếu không có ô nào được đánh dấu chứa khóa bằng khóa cần tìm, khóa không thể nằm trong bảng hợp lệ vì mọi khóa thuộc home `h` đều được liệt kê bởi bitmap `hop[h]`. Vậy kết luận vắng mặt là đúng.

### 6.4. Khi xóa khóa

Tìm vị trí `j` của khóa, tính `h=home(key)` và `d=dist(h,j)` rồi:

1. Xóa bit `d` trong `hop[h]`.
2. Đặt ô `j` về EMPTY.
3. Giảm `size`.

Mọi mục còn lại giữ nguyên vị trí và bitmap. Vì phép tìm dựa vào bitmap **chứ không dừng khi gặp ô trống đầu tiên**, không cần tombstone trong **thiết kế cơ bản** này.

Nếu một hệ thống hopscotch có cơ chế đồng thời, trạng thái di chuyển và ghi bitmap có thể cần khóa, versioning hoặc memory ordering. Không nên lấy ba dòng cập nhật trên rồi cho rằng phép xóa đã nguyên tử trong môi trường đa luồng.

## 7. Xóa trong hopscotch có cần tombstone không?

Điểm này rất dễ nhầm với linear probing.

**Linear probing thông thường:** tìm từ home và dừng ở ô EMPTY. Nếu xóa một ô ở giữa một chuỗi dò và biến nó ngay thành EMPTY, phép tìm khóa nằm sau có thể dừng quá sớm. Vì vậy, cần **tombstone** hoặc thuật toán xóa và tái sắp xếp hợp lệ.

**Hopscotch với bitmap vùng lân cận:** tìm chỉ đọc các vị trí được đánh dấu trong bitmap home. Xóa một khóa gồm bỏ bit tương ứng và giải phóng ô vật lý; một ô EMPTY ở giữa không cản trở việc xem ô xa hơn đã được đánh dấu.

Ví dụ:

```text
home = 2, H=4

Trước xóa:
Ô:       2   3   4   5
         [A] [B] [X] [-]
hop[2] = 0111

Xóa B:
Ô:       2   3   4   5
         [A] [-] [X] [-]
hop[2] = 0101

Tìm X vẫn kiểm tra bit 2, tức ô 4.
```

Như vậy, **tombstone không phải yêu cầu cơ bản của thuật toán được trình bày**. Một số biến thể thực tế có trạng thái ô bổ sung để quản lý đồng thời hoặc di chuyển; không nên đồng nhất mọi cài đặt hopscotch với đúng ba trường của ví dụ.

## 8. Cài đặt Python tối giản: bảng cố định, bitmap và di chuyển

Mã dưới đây xây một map bằng hopscotch hashing với những quyết định rõ ràng:

- Bảng có `m` ô cố định và không tự mở rộng.
- Vùng lân cận có `H` ô theo hướng tăng chỉ số, tính modulo `m`.
- `hop[h]` là một số nguyên có `H` bit thấp mang ý nghĩa.
- Một ô lưu hoặc **sentinel EMPTY** hoặc cặp `(key,value)`.
- `put` tìm khóa cũ trước khi chèn mới.
- Nếu không thể chèn theo invariant `H`, `put` ném `OverflowError`; các khóa cũ **không bị mất**, dù vài mục có thể đã được di chuyển hợp lệ.
- Phép tìm và xóa không dùng tombstone.

Đây là phiên bản dành cho học tập, không phải bảng băm sản xuất với quản lý capacity, song song hóa và xử lý lỗi phức tạp.

### 8.1. Mã đầy đủ

```python
_EMPTY = object()


class HopscotchMap:
    def __init__(self, capacity=12, neighborhood=4):
        if capacity < 1 or not 1 <= neighborhood <= capacity:
            raise ValueError("Cần 1 <= neighborhood <= capacity")

        self.m = capacity
        self.H = neighborhood
        self._slots = [_EMPTY] * capacity
        self._hop = [0] * capacity
        self._size = 0

    def _home(self, key):
        return hash(key) % self.m

    def _find_slot(self, key):
        """Trả chỉ số ô chứa khóa, hoặc None nếu không thấy."""
        home = self._home(key)
        bits = self._hop[home]

        while bits:
            lowest = bits & -bits
            offset = lowest.bit_length() - 1
            index = (home + offset) % self.m

            entry = self._slots[index]
            assert entry is not _EMPTY
            if entry[0] == key:
                return index

            bits &= bits - 1  # Bỏ bit thấp nhất đã xét.

        return None

    def get(self, key):
        index = self._find_slot(key)
        if index is None:
            raise KeyError(key)
        return self._slots[index][1]

    def contains_key(self, key):
        return self._find_slot(key) is not None

    def put(self, key, value):
        # Cập nhật khóa đã có: không tăng size hoặc thay bitmap.
        existing = self._find_slot(key)
        if existing is not None:
            old_key, _ = self._slots[existing]
            self._slots[existing] = (old_key, value)
            return

        home = self._home(key)

        # Bước 1: tìm ô trống đầu tiên từ home, quét tối đa m ô.
        free = None
        distance = None
        for d in range(self.m):
            index = (home + d) % self.m
            if self._slots[index] is _EMPTY:
                free, distance = index, d
                break

        if free is None:
            raise OverflowError("Bảng đã đầy")

        # Bước 2: nếu quá xa, kéo ô trống về vùng lân cận.
        while distance >= self.H:
            moved = False

            for back in range(self.H - 1, 0, -1):
                candidate_home = (free - back) % self.m

                # Chỉ lấy khóa có offset < back.
                candidates = (
                    self._hop[candidate_home]
                    & ((1 << back) - 1)
                )
                if candidates == 0:
                    continue

                lowest = candidates & -candidates
                old_offset = lowest.bit_length() - 1
                source = (candidate_home + old_offset) % self.m

                # Chuyển một khóa sang ô trống.
                self._slots[free] = self._slots[source]
                self._slots[source] = _EMPTY

                # Bitmap của HOME CỦA KHÓA DI CHUYỂN.
                self._hop[candidate_home] &= ~(1 << old_offset)
                self._hop[candidate_home] |= 1 << back

                # Ô trống đi ngược về gần home của khóa mới.
                distance -= back - old_offset
                free = source
                moved = True
                break

            if not moved:
                # Các di chuyển trước đó vẫn giữ invariant.
                raise OverflowError(
                    "Không kéo được ô trống về vùng lân cận; "
                    "cần rehash hoặc thay chính sách"
                )

        # Bước 3: ghi khóa mới và đánh dấu offset đúng.
        self._slots[free] = (key, value)
        self._hop[home] |= 1 << distance
        self._size += 1

    def remove(self, key):
        index = self._find_slot(key)
        if index is None:
            raise KeyError(key)

        existing_key, value = self._slots[index]
        home = self._home(existing_key)
        offset = (index - home) % self.m

        self._hop[home] &= ~(1 << offset)
        self._slots[index] = _EMPTY
        self._size -= 1
        return value

    def items(self):
        for entry in self._slots:
            if entry is not _EMPTY:
                yield entry

    def __len__(self):
        return self._size
```

### 8.2. Kiểm thử một lần di chuyển đúng ví dụ

Để tạo dữ liệu dễ dự đoán, định nghĩa khóa có hash tùy chọn:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class TestKey:
    name: str
    given_hash: int

    def __hash__(self):
        return self.given_hash


def view_slots(table):
    return [
        "-" if entry is _EMPTY else entry[0].name
        for entry in table._slots
    ]


table = HopscotchMap(capacity=12, neighborhood=4)

A = TestKey("A", 2)
B = TestKey("B", 2)
C = TestKey("C", 4)
D = TestKey("D", 5)
X = TestKey("X", 2)

for key, value in [(A, 10), (B, 20), (C, 30), (D, 40)]:
    table.put(key, value)

assert view_slots(table)[2:7] == ["A", "B", "C", "D", "-"]

table.put(X, 50)
assert view_slots(table)[2:7] == ["A", "B", "X", "D", "C"]

# C được di chuyển từ ô 4 sang ô 6,
# nhưng vẫn được tìm qua hop[4] bit 2.
assert table.get(C) == 30
assert table.get(X) == 50
assert table._hop[2] & 0b0111 == 0b0111
assert table._hop[4] & 0b0100 == 0b0100

# Xóa B không cần tombstone.
assert table.remove(B) == 20
assert not table.contains_key(B)
assert table.get(X) == 50
assert len(table) == 4

# Đưa một khóa mới có home 2 vào ô 3 vừa trống.
Y = TestKey("Y", 2)
table.put(Y, 60)
assert table.get(Y) == 60
assert len(table) == 5
```

Để phục vụ giải thích, ví dụ kiểm tra trực tiếp trường `_hop` và `_slots`. Trong một API sản xuất, các thuộc tính này thường được đóng gói, không cho phía ngoài tự sửa.

### 8.3. Kiểm thử vùng lân cận quấn vòng

```python
wrapped = HopscotchMap(capacity=8, neighborhood=4)

K1 = TestKey("K1", 7)
K2 = TestKey("K2", 7)
K3 = TestKey("K3", 7)

wrapped.put(K1, 1)  # slot 7, offset 0.
wrapped.put(K2, 2)  # slot 0, offset 1.
wrapped.put(K3, 3)  # slot 1, offset 2.

assert view_slots(wrapped)[7] == "K1"
assert view_slots(wrapped)[0] == "K2"
assert view_slots(wrapped)[1] == "K3"
assert wrapped.get(K2) == 2

assert wrapped.remove(K2) == 2
assert not wrapped.contains_key(K2)
assert wrapped.get(K3) == 3
```

Nếu thay công thức `(home+offset)%m` bằng `home+offset` không có modulo, ví dụ sẽ truy cập vượt phạm vi hoặc sai vị trí khi home gần cuối bảng.

### 8.4. Thử trường hợp thật sự không thể chèn

```python
small_H = HopscotchMap(capacity=16, neighborhood=3)

for i in range(3):
    small_H.put(TestKey(f"K{i}", 0), i)

try:
    small_H.put(TestKey("K3", 0), 3)
    assert False, "Phải báo không thể chèn khóa thứ tư"
except OverflowError:
    pass

assert len(small_H) == 3
assert sorted(value for _, value in small_H.items()) == [0, 1, 2]
```

Bảng có `16` ô nhưng `H=3`, tất cả khóa có home 0. Một khóa thứ tư có cùng home không thể nằm trong ba ô hợp lệ. Đây là **giới hạn cấu trúc**, không phải chỉ là lỗi dung lượng tổng.

## 9. Rehash và mở rộng: không phải lỗi nào cũng giải bằng tăng `m`

Một triển khai thực tế thường có chính sách ứng phó khi phép thêm không thể đặt khóa trong vùng:

1. **Thử xây bảng mới có nhiều ô hơn.**
2. **Tính lại home** của từng khóa dưới kích thước mới.
3. **Chèn lại** tất cả mục vào bảng mới theo invariant `H`.
4. Chỉ chuyển bảng mới thành bảng chính sau khi xây thành công.
5. Nếu vẫn thất bại, cân nhắc tăng `H` trong giới hạn metadata, đổi seed/hàm băm hoặc sử dụng phương án dự phòng.

### 9.1. Vì sao không được chép nguyên vị trí cũ?

Bởi vì:

\[
h_{\text{old}}(k)=hash(k)\bmod m,
\qquad
h_{\text{new}}(k)=hash(k)\bmod m'.
\]

Khi `m` thay đổi, vị trí home thường thay đổi. Các bitmap cũ mô tả offset theo home cũ, không còn phản ánh đúng cấu trúc mới. Vì vậy, **rehash cần dựng lại cả vị trí dữ liệu và bitmap**, không chỉ sao chép mảng ô cùng các bit.

### 9.2. Khóa trùng home và hiệu quả của resize

Nếu các khóa có các giá trị hash khác nhau nhưng vô tình cùng home do phép modulo `m`, việc đổi `m` hoặc trộn hash có thể phân tách chúng tốt hơn.

Nhưng nếu tất cả đều có **cùng mã hash chính xác** và `H` nhỏ hơn số khóa, đổi riêng `m` vẫn giữ chúng cùng home. Không có cách nào đặt nhiều hơn `H` khóa ấy **trong cùng vùng `H` ô** nếu giữ công thức home đó.

Trong tình huống xung đột có chủ đích, cần xem xét thuật toán băm khác, dữ liệu khóa, biện pháp bảo vệ hash flooding hoặc một cơ chế xử lý va chạm dự phòng. **Full table** và **không đủ chỗ trong neighborhood** là hai nguyên nhân thất bại khác nhau.

### 9.3. Tránh làm hỏng bảng khi rehash thất bại

Một cách triển khai cẩn thận là:

```text
rebuild(old_table, new_capacity, new_policy):
    candidate = empty_hopscotch_table(new_capacity, new_policy)

    for mỗi mục (key, value) trong old_table:
        if candidate.insert(key, value) không thành công:
            discard candidate
            return FAILURE

    replace old_table with candidate
    return SUCCESS
```

Cách này giữ nguyên bảng cũ khi bảng mới chưa được xây xong. Nó dùng thêm bộ nhớ cho bảng ứng viên trong lúc rehash nhưng giúp tránh trạng thái nửa chừng, đặc biệt khi thay kích thước hay chính sách hash.

Trong mã Python mục 8, một lần `put` không chèn được vẫn có thể đã dịch chuyển một số khóa cũ **trong cùng bảng**. Các dịch chuyển đó đều hợp lệ theo bất biến nên dữ liệu cũ vẫn tìm được, nhưng chương trình sản xuất có thể cần đảm bảo **tính nguyên tử của toàn thao tác**, nhất là nếu có ngoại lệ hoặc nhiều luồng truy cập.

## 10. Độ phức tạp: tìm nhanh, chèn có thể khó

Gọi:

- `m`: số ô hiện có.
- `n`: số mục đang lưu.
- `H`: số vị trí trong neighborhood.
- `W`: số bit trong từ máy; nếu `H≤W`, bitmap mỗi home có thể gói trong một từ máy.

Giả định phép tính hash, so sánh khóa, đọc/ghi một ô và các thao tác bitmap có **chi phí hằng số** với `H` cố định đủ nhỏ để xử lý trong một từ máy.

### 10.1. Tìm và kiểm tra membership

Phép tìm:

1. Tính `home`.
2. Đọc `hop[home]`.
3. Kiểm tra từng ô tương ứng với một bit 1, tối đa `H` ô.

Vậy chi phí xem ô trong trường hợp xấu nhất là:

\[
T_{\mathrm{find}}=O(H).
\]

Nếu `H` cố định, đây là **O(1) theo `n`** trong mô hình đã nêu, ngay cả khi `n` tăng. Phép tìm vẫn có thể kiểm tra tới `H` khóa nếu tất cả chúng cùng home; các khóa dài hoặc phép so sánh tốn kém có thể khiến thời gian thực tế lớn hơn.

Không nên phát biểu “toàn bộ hệ thống luôn có tra cứu O(1) tuyệt đối” nếu hash của khóa dài có chi phí không hằng số, hoặc bảng đang rehash/đồng bộ/đọc dữ liệu ngoài RAM.

### 10.2. Xóa

Xóa cần tìm khóa trước, sau đó chỉ xóa một bit và giải phóng một ô:

\[
T_{\mathrm{remove}}=O(H)
\]

theo cùng giả định bitmap nhỏ. Không cần quét hoặc dịch chuyển các mục phía sau như khi xóa trong mảng đã sắp, cũng không cần tạo tombstone trong mô hình này.

### 10.3. Chèn

Phép thêm có nhiều nguồn chi phí:

- **Tìm khóa cũ:** tối đa O(H) phép kiểm tra ô.
- **Tìm ô trống ban đầu:** có thể phải quét tới `m` ô theo hướng tiến.
- **Kéo ô trống:** mỗi lần chuyển giảm khoảng cách của ô trống tối thiểu 1; tối đa O(m) lần chuyển trong mô hình hữu hạn.
- **Chọn ứng viên di chuyển:** mã minh họa duyệt tối đa `H-1` vị trí home ứng viên và dùng bitmap để chọn offset hợp lệ.

Với bitmap xử lý trong O(1), một cận trên bảo thủ cho thuật toán minh họa là:

\[
T_{\mathrm{insert}}=O(mH)
\]

trong trường hợp xấu nhất, bao gồm tìm ô trống và các lần thử chọn mục dịch chuyển. Nếu `H` là hằng số, cận này trở thành **O(m)**. Nếu không dùng bitmap và phải quét từng offset trong mỗi home ứng viên, cận thao tác có thể cao hơn theo `H`.

**Không có bảo đảm mọi lần `put` đều O(1)**. Dưới phân bố hash và mức tải thuận lợi, việc chèn thường ít va chạm/di chuyển và có thể có chi phí nhỏ, nhưng các cận trung bình/kỳ vọng định lượng phải dựa trên giả định cụ thể về hàm băm và chiến lược phân bố.

### 10.4. Bộ nhớ

- `m` ô cho mục dữ liệu: **O(m)**.
- `m` bitmap, mỗi bitmap mô tả `H` offset: **O(mH) bit metadata** trong mô hình bitmap lý tưởng.
- Nếu `H` cố định và mỗi bitmap nằm trong một từ máy: số từ máy cho metadata là **O(m)**.
- Nếu `H` lớn hơn một từ máy, mỗi home có thể cần `ceil(H/W)` từ, nên phải tính chi phí xử lý/cấp phát bitmap lớn.
- Khi rehash, có thể tạm giữ **bảng cũ và bảng mới**, làm tăng bộ nhớ đỉnh.

Lưu các khóa hoặc giá trị là object bên ngoài bảng còn có bộ nhớ của chính chúng. Trong Python, `list` lưu tham chiếu và số nguyên bitmap là object có overhead runtime; cách tính bit lý tưởng không phải số byte RAM thực tế của ví dụ Python.

### 10.5. Tổng quan Big-O

| Thao tác | Hopscotch với `H` nhỏ cố định | Lưu ý |
|---|---:|---|
| `get/contains` | O(H), thành O(1) theo `n` khi `H` cố định | Chỉ đọc các ô được bitmap home đánh dấu. |
| `remove` | O(H), thành O(1) theo `n` khi `H` cố định | Bỏ bit và giải phóng ô; không cần tombstone trong bản cơ bản. |
| `put` khi vị trí gần home có sẵn | O(H) để kiểm tra khóa cũ và thao tác ghi | Tìm ô trống gần home không vượt H vị trí. |
| `put` trong trường hợp xấu nhất | O(mH) với mã lựa chọn ứng viên trong bài | Có thể thất bại vì giới hạn neighborhood dù chưa đầy bảng. |
| Rehash | Phải xây bảng mới và tái chèn `n` mục | Chi phí phụ thuộc kết quả chèn và chính sách mới; không mặc định O(n) xấu nhất. |
| Bộ nhớ bảng | O(m) ô + O(mH) bit metadata | Với H cố định: O(m) từ/ô. |

Tính cục bộ bộ nhớ được cải thiện vì các khóa cùng home nằm gần nhau theo **chỉ số ô**, nhưng đây là một vùng có tối đa `H` **bucket**, không nhất thiết nằm gọn trong **một cache line**. Kích thước mỗi bucket, số cache line, dữ liệu giá trị có phải object ngoài bảng hay không và kiểu truy vấn đều ảnh hưởng hiệu năng.

## 11. So sánh với các biến thể địa chỉ mở khác

| Phương pháp | Vị trí khóa có thể nằm ở đâu? | Cách tìm | Chi phí/điểm yếu nổi bật |
|---|---|---|---|
| **Linear probing** | Theo chuỗi `home,home+1,\ldots` modulo m. | Dò liên tiếp, thường dừng ở ô EMPTY hợp lệ. | Có thể gặp **primary clustering**; xóa cần tombstone hoặc thuật toán sửa cụm. |
| **Quadratic probing** | Theo `home+c_1i+c_2i²` modulo m. | Lặp theo cùng công thức, có giới hạn lượt dò. | Chuỗi có thể không đi qua tất cả ô; cần xét cặp công thức/kích thước bảng. |
| **Double hashing** | Theo `home+i\cdot step` modulo m. | Dò theo bước thứ hai; cần `gcd(step,m)=1` để full cycle. | Bước phụ không phù hợp có thể bỏ qua nhiều ô; tải/tombstone vẫn ảnh hưởng. |
| **Robin Hood hashing** | Cho phép dời mục để cân bằng khoảng cách dò, thường ưu tiên mục đã đi xa hơn home. | Theo quy tắc của biến thể và metadata tương ứng. | Cần duy trì thông tin khoảng cách/đường dò; không có cùng invariant `H` cứng như hopscotch. |
| **Hopscotch hashing** | **Chỉ trong `H` ô gần home**, theo quy tắc lân cận. | Bitmap home đánh dấu các offset đang chứa khóa. | Lookup bị chặn bởi H, nhưng insert có thể cần nhiều lần chuyển và thất bại cục bộ. |
| **Separate chaining** | Nút/cặp nằm trong bucket hoặc danh sách phụ của home. | Tìm trong bucket, không dùng neighborhood cố định của địa chỉ mở. | Overhead node/bucket, locality và độ dài bucket quyết định chi phí. |

Điểm khác biệt quan trọng với **Robin Hood hashing**: Robin Hood điều chỉnh vị trí để cân bằng độ dài dò theo nguyên tắc “mục đã bị đẩy xa hơn có quyền ưu tiên”, còn hopscotch đặt ràng buộc **mọi khóa phải nằm trong neighborhood giới hạn** và dùng bitmap để hỗ trợ lookup tại home. Cả hai có thể di chuyển khóa khi chèn nhưng **bất biến, cơ chế tìm và cách xử lý thất bại khác nhau**.

## 12. Hiệu năng thực tế và vấn đề đồng thời

Hopscotch hashing thường được quan tâm vì vùng lân cận nhỏ có thể cải thiện số lần truy cập cache và tạo đường tìm kiếm có số vị trí bị chặn. Nhưng một thiết kế thực tế phải xem xét thêm:

### 12.1. Hệ số tải

Gọi `α=n/m`. Khi `α` tăng:

- Ô trống gần home ít đi.
- Phép chèn có thể phải tìm ô trống xa hơn.
- Số lần thử di chuyển có thể tăng.
- Khả năng không đưa được ô trống về neighborhood tăng.

Không nên chọn một con số tải “an toàn tuyệt đối” cho mọi hàm băm, kích thước `H` và phân bố đầu vào. Cần đo xác suất chèn thất bại, số lần chuyển và độ trễ theo tải đại diện.

### 12.2. Kích thước `H`

`H` nhỏ:

- Bitmap gọn.
- Lookup kiểm tra ít vị trí.
- Khó đặt nhiều khóa cùng home; phép chèn có thể thất bại sớm.

`H` lớn:

- Nhiều lựa chọn hơn để đặt và di chuyển.
- Lookup có thể phải kiểm tra nhiều vị trí hơn.
- Bitmap lớn hơn; nếu vượt kích thước từ máy, chi phí thao tác metadata tăng.

Do đó, `H` là **tham số thiết kế**, không phải một giá trị càng lớn càng tốt.

### 12.3. Bí danh tham chiếu và thay đổi khóa

Nếu bảng lưu đối tượng khóa khả biến, sửa những thuộc tính ảnh hưởng tới `hash` hoặc `==` sau khi đưa khóa vào bảng có thể khiến home và bitmap không còn khớp. Cần khóa có quan hệ hash/equality ổn định trong suốt thời gian lưu, hoặc một API cập nhật khóa có tháo mục và chèn lại đúng quy tắc.

Tương tự, khi di chuyển một cặp `(key,value)` giữa các ô, **chỉ số vật lý thay đổi**, nên mọi chỉ mục ngoài bảng trỏ trực tiếp tới slot phải được cập nhật hoặc được thiết kế không phụ thuộc vị trí vật lý. Bản thân object giá trị có thể vẫn là cùng object nếu ta chỉ chuyển tham chiếu.

### 12.4. Đọc/ghi nhiều luồng

Bản minh họa Python chỉ phù hợp với thao tác tuần tự. Trong hệ thống nhiều luồng:

- Một luồng có thể đang đọc `hop[h]` trong khi luồng khác di chuyển mục và đổi bit.
- Nếu nhìn thấy bitmap mới nhưng dữ liệu ô chưa được ghi xong, lookup có thể đọc trạng thái không nhất quán.
- Xóa và chèn cùng lúc có thể tranh chấp ô trống hoặc bitmap home.
- Cần thiết kế khóa, version counter, thao tác nguyên tử và thứ tự bộ nhớ phù hợp với ngôn ngữ/kiến trúc.

**Không thể khẳng định “bitmap nên tự động thread-safe”.** Một phiên bản hopscotch đồng thời cần chứng minh tính đúng riêng (ví dụ tính tuyến tính hóa của thao tác) và kiểm tra an toàn bộ nhớ. Những chi tiết đó nằm ngoài cài đặt tuần tự cơ bản của bài.

### 12.5. Bảng băm không phải luôn là cấu trúc phù hợp nhất

- Cần khóa có thứ tự và truy vấn khoảng: **cây tìm kiếm cân bằng** hoặc **mảng đã sắp** thường thuận lợi hơn.
- Cần thêm ở cuối và truy cập theo chỉ số: **mảng động** phù hợp hơn một map băm.
- Cần thao tác LIFO hoặc FIFO: **stack/queue** cung cấp hợp đồng rõ ràng hơn, dù bên dưới có thể dùng mảng hoặc danh sách liên kết.
- Cần lấy phần tử có độ ưu tiên nhỏ nhất/lớn nhất: **heap** thích hợp hơn vì bảng băm không cung cấp min/max có thứ tự một cách tự nhiên.
- Trong **đồ thị**, hash set/map hữu ích để ghi tập đỉnh đã thăm hoặc ánh xạ ID → đỉnh, nhưng danh sách kề, ma trận kề và các cấu trúc hàng đợi/stack vẫn giữ vai trò riêng.

## 13. Những lỗi thường gặp khi cài hopscotch hashing

1. **Nhầm neighborhood với tổng số ô.** `H` là giới hạn vị trí hợp lệ cho **mỗi home**, không phải sức chứa toàn bảng.
2. **Chỉ đánh dấu “ô đang có dữ liệu” mà không phân biệt home của dữ liệu.** Bitmap `hop[h]` phải đánh dấu đúng các mục **băm về `h`**, không phải tất cả ô OCCUPIED trong vùng.
3. **Quên modulo khi vùng đi qua cuối bảng.** `home=10`, `H=4`, `m=12` cho vùng `10,11,0,1`.
4. **Chèn khóa mới ngay khi gặp ô trống xa hơn `H`.** Điều đó phá invariant và khiến `find` không nhìn thấy khóa.
5. **Di chuyển mục cũ vượt ngoài neighborhood của chính nó.** Phải kiểm tra khoảng cách theo **home của mục được di chuyển**.
6. **Cập nhật ô nhưng quên cập nhật bitmap.** Dữ liệu và bit phải mô tả cùng vị trí; sai một bit có thể làm lookup bỏ sót khóa.
7. **Di chuyển nhầm mục theo home của khóa đang chèn.** Mỗi mục có home riêng; không thể tự giả định tất cả khóa trong một đoạn có cùng home.
8. **Quên kiểm tra khóa đã tồn tại trước khi chèn.** Map/set có thể xuất hiện bản trùng, làm sai `size` và nghĩa của `get`.
9. **Giữ quy tắc “gặp EMPTY thì dừng tìm” từ linear probing.** Với bitmap hopscotch, ô trống có thể nằm giữa hai offset có bit 1.
10. **Dùng tombstone dù không cần, hoặc xóa mà không tắt bit.** Trong mô hình này, xóa cần giải phóng ô **và** xóa đúng bit của home.
11. **Coi mọi thất bại chèn là bảng đã đầy.** Một neighborhood có thể không còn chỗ hợp lệ dù còn nhiều ô EMPTY khác.
12. **Tưởng resize luôn giải quyết hash collision.** Nhiều khóa có đúng cùng hash vẫn có thể cùng home sau đổi `m`.
13. **Không đặt giới hạn số bước tìm ô trống hoặc di chuyển.** Có thể lặp vô hạn trong bảng vòng nếu không kiểm soát `m` và khoảng cách.
14. **Nhầm O(1) lookup với O(1) mọi thao tác.** Lookup bị chặn bởi `H`, nhưng phép thêm có thể phải quét/di chuyển nhiều ô.
15. **Cho rằng `H` bucket luôn nằm trong một dòng cache.** Vùng lân cận tính theo **số bucket**, không theo kích thước cache line.
16. **Bỏ qua đồng thời, lỗi và vòng đời tham chiếu.** Một chuỗi cập nhật bitmap + ô vật lý không tự là thao tác nguyên tử.

## 14. Tự kiểm tra

**Câu 1.** Bảng có `m=12`, `H=4`, một khóa có home bằng 10. Những ô nào nằm trong neighborhood?

**Đáp án:** `10,11,0,1`. Tính `(10+d) mod 12` với `d=0,1,2,3`.

**Câu 2.** Khóa `A` có home 2 và đang ở ô 4. Bitmap `hop[2]` cần bật bit nào?

**Đáp án:** Bit có độ lệch `dist(2,4)=2`. Bật `1<<2` (giá trị nhị phân `0100` trong vùng bốn bit).

**Câu 3.** Ô 4 nằm trong vùng của home 2 nhưng đang chứa khóa có home 4. `hop[2]` có cần bật bit 2 không?

**Đáp án:** Không. Bitmap `hop[2]` chỉ đánh dấu các vị trí đang chứa **khóa có home 2**. Ô 4 sẽ được đánh dấu trong `hop[4]` theo độ lệch của khóa thực sự.

**Câu 4.** Bảng `H=4` đang có `A`, `B` có home 2 tại ô 2, 3; `C` home 4 ở ô 4; `D` home 5 ở ô 5; ô 6 trống. Có thể thêm `X` home 2 bằng cách nào?

**Đáp án:** Chuyển `C` từ ô 4 sang 6 vì `dist(4,6)=2<4`, cập nhật `hop[4]` từ bit 0 sang bit 2, rồi đặt `X` vào ô 4 và bật bit 2 trong `hop[2]`.

**Câu 5.** Vì sao phép di chuyển trong thuật toán không thể làm ô trống cách xa home của khóa mới hơn?

**Đáp án:** Một ứng viên ở offset `old<back` được chuyển tới ô trống ở offset `back` so với home riêng của nó. Ô trống trở về vị trí nguồn, tiến gần home của khóa mới `back-old≥1` bước theo hướng ngược. Khoảng cách cần giảm là một số nguyên không âm.

**Câu 6.** Có cần tombstone sau khi xóa một khóa trong hopscotch dùng bitmap không?

**Đáp án:** Không cần trong thiết kế cơ bản: tắt bit của home ứng với ô bị xóa và đặt ô thành EMPTY. Lookup xem các offset được bitmap đánh dấu nên không dừng sai ở ô trống giữa vùng.

**Câu 7.** Vì sao một bảng có 100 ô với `H=3` vẫn không thể lưu bốn khóa khác nhau đều có cùng home theo invariant bài này?

**Đáp án:** Bốn khóa phải chiếm bốn ô phân biệt, trong khi neighborhood của home đó chỉ có ba vị trí hợp lệ. Thiếu chỗ ngay trong vùng, dù những ô ngoài vùng vẫn trống.

**Câu 8.** Khi tìm khóa chưa tồn tại, phải kiểm tra tối đa bao nhiêu ô theo bitmap?

**Đáp án:** Không quá `H` ô vật lý, và thực tế chỉ các offset có bit 1 trong `hop[home]`. Nếu `H` là hằng số nhỏ và hash/equality O(1), chi phí kiểm tra ô là O(1) theo kích thước bảng.

**Câu 9.** Nếu thuật toán chèn phải tìm ô trống rất xa rồi di chuyển nhiều khóa, có thể khẳng định `put` O(1) trường hợp xấu nhất không?

**Đáp án:** Không. Có thể cần quét O(m) ô và thực hiện nhiều lần di chuyển với công chọn ứng viên; cận của mã minh họa là O(mH) khi bitmap hỗ trợ thao tác hằng số.

**Câu 10.** Khi đổi từ `m=12` lên `m=24`, có được giữ nguyên chỉ số chứa cặp và các bitmap cũ không?

**Đáp án:** Không. `hash(key) mod m` có thể thay đổi, nên phải tái chèn các khóa vào bảng mới, xây lại vị trí và bit của từng home.

**Câu 11.** Hopscotch có thể bỏ qua việc so sánh equality nếu hai khóa có home giống nhau không?

**Đáp án:** Không. Hai khóa khác nhau có thể có cùng hash/home; thuật toán phải so sánh khóa thật để phân biệt cập nhật một khóa cũ với chèn khóa mới.

**Câu 12.** Vì sao một cấu trúc có lookup giới hạn trong `H` ô vẫn có thể gặp vấn đề ở tải cao?

**Đáp án:** Tải cao làm khó tìm ô trống gần home và khó thực hiện các phép di chuyển hợp lệ. Phép chèn có thể chậm hoặc thất bại cục bộ; độ dài lookup được chặn không tự giải quyết chi phí cập nhật.

**Câu 13.** Vì sao hopscotch hashing không tự thay thế được cây tìm kiếm cân bằng trong bài toán truy vấn khóa thuộc một khoảng?

**Đáp án:** Hopscotch tổ chức theo hash, không duy trì thứ tự khóa. Cây cân bằng hỗ trợ tìm vị trí theo thứ tự và duyệt một khoảng với chi phí O(log n + k), khi xuất `k` kết quả.

## Ghi nhớ

- **Hopscotch hashing** duy trì mỗi khóa trong một **neighborhood gồm `H` ô liên tiếp theo vòng** tính từ `home=hash(key)%m`.
- **`hop[home]` là bitmap của các offset đang chứa khóa có chính home đó**. Lookup chỉ kiểm tra các ô được bật bit, tối đa `H` vị trí; với `H` cố định nhỏ, số phép xem ô là O(1) theo `n`.
- Khi không còn ô trống gần home, thuật toán **di chuyển các mục cũ nhưng phải giữ chúng trong neighborhood riêng**, kéo ô trống về gần home của khóa mới. Nếu không thể, cần xử lý thất bại bằng rehash/chính sách khác.
- **Xóa thường không cần tombstone trong mô hình bitmap cơ bản:** xóa mục và tắt bit tương ứng, vì phép tìm không dừng tại ô EMPTY xen giữa.
- **Chèn không được bảo đảm O(1) trường hợp xấu nhất**, kể cả khi tìm nhanh. Phải xét hash collision, tải, kích thước `H`, chi phí di chuyển, bộ nhớ bitmap và yêu cầu đồng thời trước khi chọn biến thể này.
