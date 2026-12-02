# Băm Robin Hood và cân bằng khoảng cách thăm dò

Giả sử hai khóa va chạm trong một bảng băm lưu các phần tử ngay trong một mảng. Khóa thứ nhất đã phải đi xa vị trí băm lý tưởng của nó ba ô, còn khóa thứ hai vừa tới ô đang xét và chưa phải đi xa. Nếu bắt buộc một khóa nhường chỗ, nên ưu tiên khóa nào?

**Băm Robin Hood (Robin Hood hashing)** chọn một nguyên tắc thú vị: **khóa đang chèn có khoảng cách thăm dò lớn hơn sẽ được ưu tiên chiếm ô**, còn khóa đang ở ô đó nhưng có khoảng cách nhỏ hơn phải tiếp tục tìm chỗ. Tương tự hình ảnh “lấy của người giàu chia cho người nghèo”, thuật toán cố gắng **cân bằng độ dài quãng đường tìm kiếm của các khóa**, thay vì để một số khóa liên tục bị đẩy đi rất xa.

Bài thuộc chương **Biến thể bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Ở đây, ta đi sâu vào cơ chế **linear probing kết hợp quy tắc Robin Hood**, cách tính khoảng cách, thao tác chèn–tìm–xóa, đánh đổi hiệu năng và điều kiện duy trì tính đúng đắn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hash code**, **home bucket**, **probe sequence** và **probe distance**.
2. Giải thích khi nào Robin Hood hashing **hoán đổi khóa đang chèn với khóa trong ô**, và vì sao chỉ va chạm băm chưa đủ để quyết định hoán đổi.
3. Mô phỏng từng lần chèn trong bảng dùng **linear probing** và tính **DIB (Distance to Initial Bucket)**.
4. Viết thuật toán tìm kiếm có thể **dừng sớm** khi khoảng cách thăm dò của khóa tìm vượt quá khoảng cách của khóa đang gặp, dưới những bất biến thích hợp.
5. Thực hiện **xóa bằng dịch lùi (backward-shift deletion)** mà không tạo lỗ hổng làm đứt chuỗi thăm dò.
6. Phân tích chi phí kỳ vọng, trường hợp xấu, hệ số tải, chi phí di chuyển khóa và những lưu ý về bộ nhớ/cache.
7. Cài đặt một bảng Robin Hood đơn giản bằng Python và kiểm tra bằng các ví dụ có va chạm.

## 2. Nhắc lại: va chạm và linear probing

Một **hash table** đưa một khóa `k` tới một vị trí ban đầu nhờ hàm băm. Để tiện phân tích, giả sử bảng gồm `m > 0` ô, đánh số `0` đến `m-1`, và vị trí mong muốn đầu tiên của khóa là:

\[
\boxed{h(k)=\operatorname{hash}(k)\bmod m.}
\]

Nếu ô `h(k)` đã có khóa khác, xảy ra **va chạm theo vị trí bảng**. Trong chiến lược **open addressing**, các khóa được lưu ngay trong các ô của bảng; chương trình thăm dò một chuỗi ô thay thế thay vì duy trì danh sách nút riêng cho mỗi bucket.

Với **linear probing**, chuỗi vị trí là:

\[
\boxed{p(k,d)=(h(k)+d)\bmod m,\qquad d=0,1,\ldots,m-1.}
\]

Ở đây `d` là số bước đã đi tính từ ô gốc. Ví dụ `m=7`, khóa có `h(k)=5` sẽ thử các ô:

```text
d =       0   1   2   3   4   5   6
index =   5   6   0   1   2   3   4
          └──── quay vòng modulo 7 ────┘
```

Nếu chỉ dùng **linear probing thông thường**, khi gặp ô đã có khóa, phần tử đang chèn tiếp tục đi đến ô trống kế tiếp; **không đổi chỗ với khóa hiện có**. Robin Hood hashing giữ cách thăm dò tuyến tính này, nhưng thêm **quy tắc trao đổi vị trí** để phân phối lại số bước mỗi khóa phải đi.

**Điều quan trọng:** trong ví dụ và mã nguồn của bài, một khóa được xác định bằng số nguyên, nên `h(k)=k\bmod m` chỉ là hàm băm đơn giản để dễ tính. Trong ứng dụng thật, chất lượng hàm băm, phân bố khóa và khả năng chống đầu vào gây va chạm phải được đánh giá riêng.

## 3. Khoảng cách thăm dò DIB là gì?

Giả sử khóa `k` có home bucket `h(k)`, nhưng hiện được lưu ở ô `i` trong bảng dùng linear probing. **DIB (Distance to Initial Bucket)**, còn được gọi là **probe distance** hoặc **displacement**, được tính:

\[
\boxed{\operatorname{DIB}(k,i)=(i-h(k)+m)\bmod m.}
\]

Với `0\le i,h(k)<m`, phép modulo ở đây cho kết quả nằm trong `[0,m-1]`. Nếu khóa ở đúng ô gốc, `DIB=0`. Nếu nó phải đi thêm một ô thì `DIB=1`; nếu đi vòng qua cuối mảng, công thức vẫn chính xác.

Ví dụ `m=7`:

| Khóa | Home `h(k)` | Ô lưu `i` | DIB |
|---|---:|---:|---:|
| `A` | 2 | 2 | 0 |
| `B` | 2 | 4 | 2 |
| `C` | 5 | 0 | 2 |
| `D` | 6 | 1 | 2 |
| `E` | 3 | 3 | 0 |

Với `C`, tính `(0-5+7)\bmod7=2`: khóa thử ô `5`, rồi `6`, rồi tới `0`. Từ “khoảng cách” ở đây là **số bước thăm dò**, không phải khoảng cách theo byte hay số lần gọi hàm băm.

### Probe distance khác số ô phải đọc

Nếu khóa được tìm thấy tại `DIB=d` bằng cách dò từ home theo thứ tự, lần tìm có thể cần đọc **`d+1` ô**, vì còn phải kiểm tra cả ô gốc (bước `d=0`). Khi so sánh hiệu năng, phải ghi rõ đang đo:

- **DIB/displacement**: số bước đi xa khỏi home.
- **Số probes**: số ô được kiểm tra trong một thao tác.
- **Số lần so sánh khóa**: có thể nhỏ hơn số probes nếu có metadata hash để loại ứng viên.
- **Số lần di chuyển/hoán đổi**: phát sinh khi chèn và xóa, không đồng nhất với số probes.

Trong bài này, `DIB` luôn có nghĩa là **khoảng cách thăm dò từ home tới vị trí đang xét**.

## 4. Trực giác Robin Hood: ai đã đi xa hơn được ưu tiên

Giả sử một khóa mới `x` đang được mang đi tìm chỗ trong bảng. Tại ô `i`, ta có:

- `d_x = DIB(x,i)`: số bước mà `x` phải đi để tới ô này.
- `y`: khóa đang chiếm ô `i`.
- `d_y = DIB(y,i)`: số bước mà `y` đã phải đi xa home của nó.

**Quy tắc Robin Hood:**

\[
\boxed{\text{Nếu }d_x>d_y,\ \text{đặt }x\text{ vào ô }i\text{ và mang }y\text{ đi tiếp}.}
\]

Nếu `d_x\le d_y`, giữ `y` tại chỗ và cho `x` đi sang ô kế tiếp.

```text
Khóa đang chèn x: DIB = 3
Ô hiện tại chứa y: DIB = 1

Trước:
... [ y / DIB 1 ] ...
          ▲
          x đang tới, DIB 3

Sau:
... [ x / DIB 3 ] ...
          y trở thành khóa đang chèn tiếp
          và thử ô tiếp theo với DIB tăng lên
```

Người “nghèo” là khóa **bị đẩy đi xa home nhiều hơn**; người “giàu” là khóa **vẫn còn gần home**. Hoán đổi có thể khiến khóa mới bớt bị đẩy đi, nhưng đổi lại làm khóa cũ tăng quãng đường thăm dò.

Khi hai khoảng cách bằng nhau, ví dụ `d_x=d_y=2`, cách triển khai đơn giản là **không hoán đổi**, cho khóa đang mang đi tiếp. Có thể thiết kế tie-break khác, nhưng nó phải được áp dụng nhất quán nếu ảnh hưởng đến hành vi của thuật toán.

**Không hoán đổi chỉ vì hai khóa có cùng hash hoặc cùng bucket.** Điều quyết định là **so sánh khoảng cách hiện tại**, sau khi đã kiểm tra xem khóa thực ra có trùng theo quy tắc equality hay không.

## 5. Ví dụ từng bước với bảng dung lượng 7

Để theo dõi rõ, dùng bảng `m=7` và các khóa nguyên. Dấu `A`, `B`, `C`, `D`, `E` trong ví dụ là **nhãn minh họa**, còn khóa thật là những số sau:

| Nhãn | Khóa nguyên | Home = khóa `%7` |
|---|---:|---:|
| A | 9 | 2 |
| B | 10 | 3 |
| C | 16 | 2 |
| D | 23 | 2 |
| E | 11 | 4 |

Thêm theo thứ tự `A, B, C, D, E` và giả sử bảng chưa cần resize.

### Bước 1 — Chèn A và B

`A` có home `2` nên nằm tại ô `2`, `DIB=0`. `B` có home `3` nên nằm tại ô `3`, `DIB=0`.

```text
index:     0     1       2       3      4     5     6
         ┌─────┬─────┬───────┬───────┬─────┬─────┬─────┐
slot:    │     │     │ A:0   │ B:0   │     │     │     │
         └─────┴─────┴───────┴───────┴─────┴─────┴─────┘
                         ký hiệu A:0 = A có DIB 0
```

### Bước 2 — Chèn C, thấy khóa mới đã “nghèo” hơn

`C` có home `2`:

1. Tại ô `2`, `C` có `DIB=0` còn `A` có `DIB=0`: không đổi chỗ.
2. Tại ô `3`, `C` có `DIB=1`, còn `B` có `DIB=0`.
3. Vì `1>0`, cho `C` chiếm ô `3`; mang `B` sang ô `4` và lưu `B` với `DIB=1`.

```text
index:     0     1       2       3       4     5     6
slot:      ·     ·      A:0     C:1     B:1    ·     ·
```

So với linear probing thông thường, `C` đã nhận một vị trí gần hơn; `B` phải nhường vị trí ban đầu dù `B` được chèn trước.

### Bước 3 — Chèn D, tiếp tục cân bằng

`D` cũng có home `2`:

1. Ô `2`: `DIB(D)=0`, `DIB(A)=0`, giữ `A`.
2. Ô `3`: `DIB(D)=1`, `DIB(C)=1`, giữ `C`.
3. Ô `4`: `DIB(D)=2`, `DIB(B)=1`, nên **hoán đổi**.
4. Đặt `D` tại ô `4` với `DIB=2`; mang `B` sang ô `5` với `DIB=2`.

```text
index:     0     1       2       3       4       5     6
slot:      ·     ·      A:0     C:1     D:2     B:2    ·
```

### Bước 4 — Chèn E

`E` có home `4`:

- Ô `4`: `DIB(E)=0`, gặp `D` có `DIB=2`, không hoán đổi.
- Ô `5`: `DIB(E)=1`, gặp `B` có `DIB=2`, không hoán đổi.
- Ô `6` trống: đặt `E` vào với `DIB=2`.

Bảng hoàn chỉnh:

| Chỉ số ô | Khóa | Nhãn | Home | DIB |
|---:|---:|---|---:|---:|
| 0 | — | — | — | — |
| 1 | — | — | — | — |
| 2 | 9 | A | 2 | 0 |
| 3 | 16 | C | 2 | 1 |
| 4 | 23 | D | 2 | 2 |
| 5 | 10 | B | 3 | 2 |
| 6 | 11 | E | 4 | 2 |

```text
index:       0      1       2       3       4       5       6
           ┌──────┬──────┬───────┬───────┬───────┬───────┬───────┐
table:     │  ·   │  ·   │  A:0  │  C:1  │  D:2  │  B:2  │  E:2  │
           └──────┴──────┴───────┴───────┴───────┴───────┴───────┘
```

Các giá trị DIB của những khóa đang lưu là `0,1,2,2,2`. Tất cả năm khóa vẫn tồn tại, không có khóa nào bị bỏ khi hoán đổi.

## 6. Đối chiếu với linear probing thông thường

Cùng thứ tự chèn `A,B,C,D,E` và cùng home, nếu **không hoán đổi**, linear probing thông thường cho:

| Nhãn | Home | Ô với linear probing thường | DIB thường | Ô với Robin Hood | DIB Robin Hood |
|---|---:|---:|---:|---:|---:|
| A | 2 | 2 | 0 | 2 | 0 |
| B | 3 | 3 | 0 | 5 | 2 |
| C | 2 | 4 | 2 | 3 | 1 |
| D | 2 | 5 | 3 | 4 | 2 |
| E | 4 | 6 | 2 | 6 | 2 |

Hai dãy khoảng cách:

```text
Linear probing thường: 0, 0, 2, 3, 2
Robin Hood:          0, 2, 1, 2, 2
```

Trong ví dụ này, **tổng DIB của cả hai đều bằng 7**, nên DIB trung bình đều là `7/5=1.4`. Nhưng **DIB lớn nhất** giảm từ `3` xuống `2`; các khoảng cách trở nên đồng đều hơn.

Đây là trực giác quan trọng của Robin Hood: **ưu tiên giảm sự chênh lệch lớn giữa các chuỗi thăm dò**. Nó không hứa rằng **tổng số probe hoặc thời gian trung bình giảm trong mọi bộ dữ liệu**. Chèn có thể tốn thêm hoán đổi; lợi ích thường thể hiện ở **phân phối probe distance, độ biến thiên và đuôi dài** của số probe, tùy tải và cách cài đặt.

### Vì sao cần cân bằng thay vì chỉ ưu tiên chèn sớm?

Trong linear probing thường, một khóa đến sau có thể bị đẩy rất xa chỉ vì những khóa đến trước đã chiếm các ô đầu tiên, dù chúng rất gần home riêng. Robin Hood cho khóa bị đẩy xa **chiếm lại một vị trí thuận lợi hơn** bằng cách chuyển một khóa đang có lợi thế về khoảng cách đi tiếp.

Nếu nhiều khóa có khoảng cách lớn, tra cứu thành công cho những khóa ấy phải đọc nhiều ô. Giảm độ lệch khoảng cách có thể giúp **hạn chế các lượt tìm kiếm dài bất thường**, mặc dù mỗi lần đổi chỗ cũng tạo công việc mới trong quá trình chèn.

## 7. Thuật toán chèn tổng quát

Trong bảng mở địa chỉ, một khóa đang chèn phải luôn mang theo **cả giá trị tương ứng**, không chỉ bản thân khóa. Nếu hoán đổi khóa mà không hoán đổi value, ta phá ánh xạ key–value dù cấu trúc vẫn có vẻ đầy đủ khóa.

Mã giả sau mô tả **chèn một khóa mới được biết chắc chưa tồn tại**:

```text
insert_new(key, value):
    require table has at least one EMPTY slot
    candidate_key = key
    candidate_value = value
    i = home(candidate_key)

    repeat at most capacity times:
        if slot[i] is EMPTY:
            slot[i] = (candidate_key, candidate_value)
            size += 1
            return

        resident = slot[i]
        candidate_distance = dib(candidate_key, i)
        resident_distance = dib(resident.key, i)

        if candidate_distance > resident_distance:
            swap(candidate_key, slot[i].key)
            swap(candidate_value, slot[i].value)

        i = (i + 1) mod capacity

    report table full or invariant broken
```

**Tiền điều kiện “khóa mới chưa tồn tại” là rất quan trọng.** Nếu cố chạy vòng chèn có hoán đổi với một khóa đã có mà chưa xác định mục hiện hữu, thuật toán có thể **đổi chỗ các khóa trước khi gặp bản sao cũ**, dẫn đến vi phạm duy nhất. Trong cách cài đơn giản, dùng `find` để kiểm tra khóa trước:

- Tìm thấy khóa: cập nhật **value** tại chỗ, `size` không đổi.
- Không tìm thấy: chạy `insert_new` để đặt cặp mới.

Nhiều thư viện tối ưu có thể kết hợp kiểm tra trùng và chèn trong một vòng với metadata/trạng thái bổ sung, nhưng phải chứng minh bảo toàn bất biến. Tách hai bước giúp ví dụ học thuật dễ kiểm tra hơn.

### Các bất biến trong khi chèn

1. Các ô đã có khóa không bị biến thành trống trong quá trình hoán đổi.
2. Mỗi lần hoán đổi, **cặp khóa–giá trị** đang ở ô và cặp được mang đi được trao đổi trọn vẹn.
3. Khóa vừa bị đẩy khỏi ô tiếp tục thăm dò từ **ô kế tiếp**, không bắt đầu lại từ home.
4. Khoảng cách của khóa đang mang đi được tính theo **home của chính khóa ấy**, không dùng home của khóa ban đầu.
5. Bảng phải có chỗ trống hoặc có cơ chế tăng dung lượng trước khi chèn để vòng lặp có điểm dừng.

## 8. Tìm kiếm và điều kiện dừng sớm

Đối với linear probing thông thường, tìm một khóa `q` bắt đầu từ `h(q)` và đi tiếp tới khi:

- Gặp đúng khóa, hoặc
- Gặp một ô **thật sự trống** chưa bao giờ giữ một phần tử làm đứt chuỗi thăm dò (trong bảng không có tombstone).

Robin Hood hashing có thêm một điều kiện rất hữu ích. Giả sử đang tìm `q` tại ô `i`:

- `d_q = DIB(q,i)`.
- `r` là khóa đang ở ô `i` và `d_r = DIB(r,i)`.

Nếu `q \ne r` và:

\[
\boxed{d_q>d_r,}
\]

ta có thể **kết luận khóa `q` không nằm xa hơn trong cùng chuỗi thăm dò** và dừng tìm.

### Lập luận trực giác

Nếu `q` thực sự được chèn theo thuật toán Robin Hood và nằm **sau** vị trí `i`, thì khi `q` đi qua ô này với khoảng cách `d_q` lớn hơn khoảng cách `d_r` của cư dân, nó đã phải **chiếm chỗ** của cư dân và đẩy cư dân đi. Việc cư dân có DIB nhỏ hơn vẫn đứng tại đây là dấu hiệu rằng **khóa `q` không thể nằm phía sau** trong một bảng giữ đúng bất biến của Robin Hood.

Trong thực tế, có thể có các lần hoán đổi và dịch lùi về sau; cách chèn/xóa hợp lệ phải bảo toàn điều kiện tìm kiếm này. Nó **không được áp dụng tùy tiện** cho linear probing thường hoặc cho bảng có tombstone mà không thiết kế lại logic tìm kiếm.

### Ví dụ dừng sớm từ bảng mục 5

Tìm một khóa chưa có, `q=17`, với `h(q)=17\bmod7=3`:

| Ô | Khóa đang ở ô | DIB của khóa trong ô | DIB của `q` tới ô | Quyết định |
|---:|---|---:|---:|---|
| 3 | C | 1 | 0 | Tiếp tục vì `0≤1` |
| 4 | D | 2 | 1 | Tiếp tục vì `1≤2` |
| 5 | B | 2 | 2 | Tiếp tục vì `2≤2` |
| 6 | E | 2 | 3 | **Dừng: `3>2`** |

Không cần đọc tiếp tới ô `0` vốn đang trống. **Dừng sớm có thể giảm số probe cho những lần tìm thất bại**, đặc biệt khi bảng có các cụm đã được cân bằng theo Robin Hood.

### Mã giả tìm kiếm

```text
find(key):
    i = home(key)

    for distance from 0 to capacity - 1:
        if slot[i] is EMPTY:
            return NOT_FOUND

        resident = slot[i].key
        if resident == key:
            return FOUND_AT(i)

        if distance > dib(resident, i):
            return NOT_FOUND

        i = (i + 1) mod capacity

    return NOT_FOUND
```

Vòng lặp có giới hạn `capacity` bước để không chạy vô hạn khi bảng đầy hoặc dữ liệu có lỗi. Thứ tự kiểm tra **khóa bằng nhau trước khi quyết định dừng** giúp mã thể hiện rõ ngữ nghĩa tìm kiếm.

## 9. Tại sao xóa trực tiếp thành ô trống có thể làm hỏng tìm kiếm?

Giả sử trong bảng `A,C,D,B,E` từ ví dụ, ta muốn xóa khóa `C` ở ô `3`. Nếu chỉ đặt ô `3` thành `EMPTY`, một lần tìm `D` (home `2`) sẽ:

1. Đọc ô `2` chứa `A`, chưa đúng khóa.
2. Đọc ô `3` thấy `EMPTY`.
3. Dừng, báo không có `D`, **dù `D` vẫn nằm ở ô `4`**.

```text
Sai nếu xóa C bằng cách để lỗ trống ngay:
index:       2       3       4       5       6
             A       ·       D       B       E
home(D)=2  ────────▶ gặp EMPTY trước khi đến D
```

Trong open addressing, các ô trên **đường thăm dò** là một phần của bất biến tìm kiếm. Vì vậy, xóa một mục không thể luôn chỉ là “đánh dấu ô trống” mà không sửa các mục xung quanh.

Hai hướng thường gặp:

- **Tombstone:** đánh dấu “đã xóa nhưng chuỗi thăm dò vẫn tiếp tục”; tìm kiếm không được coi tombstone là ô thật sự trống. Cần quy tắc riêng cho chèn, tìm, tái sử dụng và đôi khi giảm/tái băm bảng.
- **Backward-shift deletion:** chuyển các khóa đứng sau **lùi một ô** khi hợp lệ để lấp khoảng trống, khôi phục một cụm không có lỗ hổng.

Ví dụ của bài dùng **backward-shift deletion**, vì phù hợp với tìm kiếm dừng sớm trong Robin Hood không có tombstone.

## 10. Xóa bằng backward shift: từng bước

Xóa `C` đang ở ô `3` trong bảng:

```text
index:       0    1     2     3     4     5     6
             ·    ·    A:0   C:1   D:2   B:2   E:2
```

Sau khi xóa `C`, ta có một **vị trí cần lấp (`hole`)** tại ô `3`. Kiểm tra lần lượt khóa ở ô ngay sau:

1. Ô `4` chứa `D` với `DIB=2>0`. Chuyển `D` lùi về ô `3`; `DIB(D)` giảm từ `2` xuống `1`. Hole chuyển tới ô `4`.
2. Ô `5` chứa `B` với `DIB=2>0`. Chuyển `B` về ô `4`; DIB giảm xuống `1`. Hole ở ô `5`.
3. Ô `6` chứa `E` với `DIB=2>0`. Chuyển `E` về ô `5`; DIB giảm xuống `1`. Hole ở ô `6`.
4. Ô `0` trống. Đặt ô `6` thành `EMPTY` và dừng.

```text
Trước:
index:     0   1    2     3     4     5     6
           ·   ·   A:0   C:1   D:2   B:2   E:2

Sau xóa C và dịch lùi:
index:     0   1    2     3     4     5     6
           ·   ·   A:0   D:1   B:1   E:1    ·
```

Bây giờ, `D` vẫn được tìm từ home `2` qua ô `3`; `B` được tìm từ home `3` qua ô `4`; `E` được tìm từ home `4` qua ô `5`. Không còn một ô trống nằm giữa đường tìm kiếm của những khóa này.

### Khi nào dừng dịch lùi?

Nếu ô kế tiếp:

- **Trống**, không có khóa nào cần chuyển tiếp; hoặc
- Chứa khóa có **`DIB=0`**, tức đã ở đúng home. Không được kéo khóa đó lùi một ô, vì sẽ đưa nó **ra trước home trên vòng thăm dò** và làm sai đường tra cứu của khóa ấy.

Mã giả:

```text
erase_at(index):
    hole = index

    loop:
        next = (hole + 1) mod capacity

        if slot[next] is EMPTY:
            slot[hole] = EMPTY
            break

        if dib(slot[next].key, next) == 0:
            slot[hole] = EMPTY
            break

        slot[hole] = slot[next]  // Di chuyển đủ cặp key-value.
        hole = next

    size -= 1
```

Với bảng có khóa trùng được cập nhật tại chỗ, phải xác định đúng ô cần xóa **trước** khi gọi `erase_at`. Thuật toán này giả sử **không có tombstone**, dùng linear probing và các khóa hiện có vẫn tuân theo các bất biến Robin Hood.

## 11. Cài đặt Python: Robin Hood map dung lượng cố định

Mã sau lưu **khóa số nguyên** và **giá trị bất kỳ**. Dùng sức chứa cố định để tập trung vào cơ chế hoán đổi và dịch lùi; khi bảng đầy, thao tác thêm khóa mới báo `OverflowError` thay vì tự resize.

Để tránh nhầm dữ liệu `None` với ô trống, bảng dùng một đối tượng sentinel riêng `_EMPTY`. Khóa chỉ nhận `int` thật sự (không nhận `bool` dù `bool` là kiểu con của `int` trong Python).

```python
_EMPTY = object()


class RobinHoodMap:
    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity phải > 0")
        self.capacity = capacity
        self.keys = [_EMPTY] * capacity
        self.values = [None] * capacity
        self.size = 0

    def _require_key(self, key):
        if type(key) is not int:
            raise TypeError("Ví dụ này chỉ nhận khóa int")

    def _home(self, key):
        return key % self.capacity

    def _dib(self, key, index):
        return (index - self._home(key)) % self.capacity

    def _find_index(self, key):
        self._require_key(key)
        index = self._home(key)

        for distance in range(self.capacity):
            resident = self.keys[index]
            if resident is _EMPTY:
                return None

            if resident == key:
                return index

            if distance > self._dib(resident, index):
                return None  # Tìm kiếm dừng sớm Robin Hood.

            index = (index + 1) % self.capacity

        return None

    def get(self, key, default=None):
        index = self._find_index(key)
        return default if index is None else self.values[index]

    def contains(self, key):
        return self._find_index(key) is not None

    def put(self, key, value):
        self._require_key(key)
        existing = self._find_index(key)
        if existing is not None:
            self.values[existing] = value  # Cập nhật, không thêm mục.
            return

        if self.size == self.capacity:
            raise OverflowError("Bảng đã đầy")

        carried_key, carried_value = key, value
        index = self._home(carried_key)

        for _ in range(self.capacity):
            resident = self.keys[index]

            if resident is _EMPTY:
                self.keys[index] = carried_key
                self.values[index] = carried_value
                self.size += 1
                return

            if self._dib(carried_key, index) > self._dib(resident, index):
                self.keys[index], carried_key = carried_key, resident
                self.values[index], carried_value = (
                    carried_value,
                    self.values[index],
                )

            index = (index + 1) % self.capacity

        raise RuntimeError("Không tìm được ô trống: bất biến bị lỗi")

    def delete(self, key):
        index = self._find_index(key)
        if index is None:
            raise KeyError(key)

        removed_value = self.values[index]
        hole = index

        while True:
            nxt = (hole + 1) % self.capacity
            next_key = self.keys[nxt]

            if next_key is _EMPTY or self._dib(next_key, nxt) == 0:
                self.keys[hole] = _EMPTY
                self.values[hole] = None
                break

            self.keys[hole] = next_key
            self.values[hole] = self.values[nxt]
            hole = nxt

        self.size -= 1
        return removed_value

    def snapshot(self):
        """Quan sát các ô vật lý, dùng cho học tập."""
        result = []
        for i, key in enumerate(self.keys):
            if key is _EMPTY:
                result.append((i, None, None))
            else:
                result.append((i, key, self._dib(key, i)))
        return result


table = RobinHoodMap(7)
for key, label in [(9, "A"), (10, "B"), (16, "C"),
                   (23, "D"), (11, "E")]:
    table.put(key, label)

print(table.snapshot())
# [(0,None,None), (1,None,None), (2,9,0), (3,16,1),
#  (4,23,2), (5,10,2), (6,11,2)]

print(table.get(10))       # B
print(table.contains(17))  # False: có thể dừng sớm tại ô 6.

table.put(10, "B-new")      # Ghi đè value của cùng khóa.
print(table.size)           # 5, không tăng.
print(table.get(10))        # B-new

print(table.delete(16))     # C
print(table.snapshot())
# [(0,None,None), (1,None,None), (2,9,0), (3,23,1),
#  (4,10,1), (5,11,1), (6,None,None)]
```

### Những gì ví dụ bảo đảm

- Các khóa được ánh xạ bằng `key % capacity`, dễ tính khi xem từng ô.
- `_find_index` kiểm tra khóa trùng bằng equality; `put` **không chèn thêm bản sao của khóa đã có**.
- Khi hoán đổi, cả `key` và `value` được trao đổi để giữ đúng ánh xạ.
- `delete` dùng backward shift, không có tombstone.
- `get` dùng tham số `default`; vì value có thể bằng `None`, cần `contains` nếu phải phân biệt “có khóa với value None” và “không có khóa”.
- Mã chạy trong mô hình đơn luồng, không bảo đảm an toàn khi nhiều luồng cùng sửa.

**Giới hạn:** đây không phải một thư viện hash table hoàn chỉnh. Nó chưa có resize, tối ưu SIMD/hash fingerprint, bộ cấp phát riêng, trình xử lý ngoại lệ kiểu C++ hay bảo đảm thời gian thực. Cấu trúc chỉ chấp nhận khóa `int` để không phải xử lý hợp đồng hash/equality của kiểu khóa tùy biến trong bài minh họa.

## 12. Các bất biến cần kiểm tra sau mọi thao tác

Ngoài bất biến chung của map “mỗi khóa xuất hiện tối đa một lần”, Robin Hood hashing không có tombstone cần giữ các điều kiện sau:

1. **Mọi khóa có home hợp lệ:** `0 \le h(k) < m`.
2. **DIB chính xác:** `DIB(k,i)` khớp vị trí vật lý của khóa hiện tại.
3. **Đường thăm dò không bị đứt:** từ home đến ô đang giữ khóa, không xuất hiện ô `EMPTY` trước khóa đó.
4. **Quy tắc dừng sớm hợp lệ:** nếu khóa tìm kiếm `q` chưa gặp tại ô `i` và `DIB(q,i)>DIB(resident,i)`, thì `q` không thể nằm phía sau trong cùng chuỗi thăm dò.
5. **Hoán đổi luôn giữ cặp key–value:** không được di chuyển riêng khóa làm value “lạc chủ”.
6. **Đã xóa thì không còn mục trùng:** backward shift phải cập nhật lần lượt tới khi gặp ô trống hoặc cư dân `DIB=0`.
7. **Số lượng thống nhất:** `size` bằng số ô chứa khóa thật, `0\le size\le m`.

Không nên nhầm bất biến với câu “dãy DIB phải luôn tăng đều từ trái sang phải trên toàn mảng”. Do mỗi khóa có **home khác nhau**, dãy DIB có thể thay đổi giữa các cụm hoặc có nhiều đoạn, và tính đúng đắn nằm ở **quy tắc chèn/tìm/xóa** chứ không ở một quy luật tăng đơn giản cho mọi cặp ô liền kề.

### Kiểm tra bằng việc tìm lại mọi khóa

Trong giai đoạn phát triển, có thể duyệt mọi ô đang có khóa và xác nhận `find(key)` trả về đúng vị trí, đồng thời so sánh `size` với số ô không trống. Đây là **kiểm tra `O(m)` hoặc nhiều hơn**, hữu ích để gỡ lỗi nhưng không nên chạy sau mỗi thao tác sản phẩm nếu đang cần bảo đảm hiệu năng tra cứu/chèn thường xuyên.

## 13. Hệ số tải tác động mạnh đến probe distance

Đặt `n` là số khóa đang lưu và `m` là số ô của bảng. **Hệ số tải (load factor)**:

\[
\boxed{\alpha=\frac{n}{m}},\qquad 0\le\alpha\le1.
\]

Trong open addressing, khi `\alpha` tiến gần `1`, rất ít ô còn trống. Một khóa mới có thể phải đi qua nhiều ô đã có dữ liệu, và cả tìm kiếm không thành công cũng phải kiểm tra nhiều vị trí trước khi kết luận.

Robin Hood hashing **không làm các ô trống xuất hiện nhiều hơn**. Nó chỉ thay đổi **phần tử nào được giữ ở vị trí nào**, nhằm giảm sự chênh lệch giữa quãng đường thăm dò của các khóa. Hệ số tải vẫn cần được quản lý:

- Khi `\alpha` thấp, va chạm ít; chênh lệch giữa Robin Hood và linear probing đơn giản thường không đáng kể.
- Khi `\alpha` tăng, việc cân bằng khoảng cách có thể hữu ích hơn, nhưng quá trình chèn cũng có thể có nhiều hoán đổi.
- Khi bảng đầy (`\alpha=1`), không thể chèn thêm một **khóa mới** nếu không tăng sức chứa hoặc từ chối.

Các triển khai thực tế thường chọn **ngưỡng tải** để tăng mảng, chẳng hạn một mức nhỏ hơn `1`. Ngưỡng chính xác phụ thuộc thiết kế, bộ nhớ, độ trễ và mô hình truy cập; không nên coi một tỷ lệ cố định là quy tắc bắt buộc cho mọi Robin Hood hash table.

## 14. Độ phức tạp: đừng nhầm kỳ vọng với worst case

Đặt `m` là số ô và `n` là số khóa. Với hash phân bố hợp lý, hệ số tải được giữ dưới một ngưỡng phù hợp và mỗi lần tính hash/so sánh khóa có chi phí `O(1)`, ta thường kỳ vọng:

| Thao tác | Chi phí điển hình trong điều kiện thuận lợi | Trường hợp xấu |
|---|---|---|
| Tìm khóa đã có | Thường gần `O(1)`, số probes phụ thuộc tải | `O(m)` |
| Tìm khóa không có | Thường gần `O(1)`; có thể dừng sớm | `O(m)` |
| Chèn khóa mới vào bảng có chỗ | Thường gần `O(1)` probes/di chuyển theo giả định phù hợp | `O(m)` |
| Cập nhật value của khóa đã có | Phải tìm khóa, sau đó ghi value `O(1)` | `O(m)` để tìm |
| Xóa với backward shift | Tìm khóa rồi dời các phần tử liên quan | `O(m)` |
| Rehash/tăng dung lượng | Cần đưa lại các khóa vào bảng mới | `O(n)` lần xử lý khóa, với giả định thích hợp |

Những nhãn **“thường gần `O(1)`”** là kết luận về **hành vi kỳ vọng/điển hình dưới giả định**, không phải bảo đảm mọi thao tác luôn `O(1)`. Một cụm va chạm dài, hash kém hoặc đầu vào đối kháng có thể đẩy thao tác tới `O(m)`. Khi bảng có `m=\Theta(n)`, cận xấu nhất này cũng là `O(n)`.

### Robin Hood thật sự tối ưu đại lượng nào?

Robin Hood hashing tìm cách **giảm độ biến thiên của probe distance** và giới hạn những khóa bị đẩy quá xa so với các khóa khác. Nó không tự bảo đảm:

- Mọi lần `get` nhanh hơn linear probing thông thường.
- Số byte được cấp phát ít hơn.
- Chèn nhanh hơn, vì chèn có thể phải đổi chỗ nhiều cặp.
- Worst-case tìm kiếm `O(1)` dù bảng gần đầy.
- Không bao giờ cần rehash.

Trong ví dụ mục 6, **DIB trung bình bằng nhau** nhưng **DIB tối đa thấp hơn**. Đó là một minh họa cụ thể cho việc “cân bằng” chứ không phải bằng chứng rằng mọi bảng đều có cùng trung bình như thế hoặc cùng mức cải thiện.

### So sánh phép đo cho đúng

Nếu benchmarking nhiều biến thể, nên đo riêng:

1. Số probes trung bình và phân vị cao (`p95`/`p99`) cho **tra cứu thành công**.
2. Số probes cho **tra cứu thất bại**.
3. Số lần hoán đổi/chuyển cặp trong thao tác **insert**.
4. Số ô dịch lùi trong **delete**.
5. Hệ số tải thực tế, số lần resize và bộ nhớ đỉnh.
6. Thời gian thực trên kiểu khóa/giá trị thật, ảnh hưởng cache và độ dài khóa.

Phải dùng **cùng tập khóa và cùng chuỗi thao tác** khi so sánh để không nhầm lợi ích thuật toán với sự khác nhau của đầu vào.

## 15. Chi phí di chuyển và tính hợp lệ của tham chiếu

Robin Hood hashing có thể **di chuyển cả những mục vốn đã nằm trong bảng** khi chèn một khóa khác. Xóa bằng backward shift cũng có thể dời nhiều mục. Điều này ảnh hưởng đến cách thiết kế API:

- **Chỉ số ô hoặc con trỏ thô tới một entry vật lý** có thể không còn trỏ đến cùng khóa sau các lần chèn/xóa.
- **Iterator/tham chiếu** có quy tắc hiệu lực khác nhau tùy thư viện; không được tự áp dụng hợp đồng của một hash map khác.
- Nếu value là đối tượng lớn hoặc khó di chuyển, hoán đổi có thể tốn đáng kể công việc hoặc phát sinh ngoại lệ.
- Một thiết kế có thể lưu **handle/con trỏ ổn định tới đối tượng riêng** trong bảng, và chỉ di chuyển handle; đổi lại có chi phí cấp phát và bộ nhớ gián tiếp.

Trong ví dụ Python, mảng `keys` và `values` chứa các tham chiếu. Hoán đổi trong mảng không sao chép sâu đối tượng value; nhưng nếu chương trình bên ngoài giữ **chỉ số vật lý**, chỉ số đó có thể không còn biểu diễn khóa trước đó.

**Lưu ý về exception safety:** trong ngôn ngữ có phép move/copy có thể ném lỗi, triển khai chèn theo chuỗi hoán đổi cần cách giữ cấu trúc nhất quán khi thao tác bị gián đoạn. Đây là lý do nhiều bảng băm sản phẩm có lựa chọn về layout, metadata hoặc giới hạn kiểu giá trị khác với mã giả ngắn gọn.

## 16. Tombstone, backward shift và các biến thể xóa

**Tombstone** là một trạng thái ô khác với `EMPTY`: nó báo rằng từng có mục ở đây nhưng đã bị xóa, nên tìm kiếm phải tiếp tục đi qua. Đây là kỹ thuật thường thấy trong open addressing, nhưng với Robin Hood cần thiết kế cẩn thận:

| Tiêu chí | Tombstone | Backward-shift deletion |
|---|---|---|
| Xóa một mục | Thường chỉ đánh dấu ô | Có thể dời cả chuỗi mục phía sau |
| Chi phí xóa tại chỗ | Nhỏ, nếu không tính bảo trì về sau | Phụ thuộc số phần tử phải dịch |
| Tìm kiếm | Phải đi qua tombstone phù hợp chính sách | Có thể dùng điều kiện dừng sớm của bảng không tombstone |
| Dung lượng hữu hiệu | Tombstone tích lũy có thể làm dài probe | Các ô xóa được trả về `EMPTY` |
| Độ phức tạp triển khai | Cần xử lý trạng thái `EMPTY/DELETED/OCCUPIED`, tái sử dụng và rehash | Cần bảo toàn thứ tự thăm dò khi dịch lùi |

**Không thể áp dụng trực tiếp mã `find` dừng sớm và mã `delete` backward shift của bài này cho một bảng có tombstone** mà không xem lại bất biến. Một biến thể Robin Hood dùng tombstone có thể được thiết kế đúng, nhưng phải quy định metadata và quy tắc duy trì DIB/điểm dừng riêng.

### Tại sao dừng dịch lùi khi gặp DIB = 0?

Nếu khóa `y` đang ở đúng ô gốc `h(y)`, kéo nó về ô trước sẽ khiến một lần tìm `y` bắt đầu tại `h(y)` có thể **gặp ô trống hoặc điều kiện dừng khác trước khi đi ngược tới vị trí mới**. Vì vậy, việc dịch lùi chỉ hợp lệ cho các khóa có `DIB>0`: vị trí mới vẫn nằm **sau home của khóa trên chuỗi probing** với khoảng cách giảm một.

## 17. Rehash và thay đổi sức chứa

Khi bảng cần tăng dung lượng từ `m` lên `m'`, home của khóa có thể thay đổi:

\[
h_m(k)=\operatorname{hash}(k)\bmod m,\qquad
h_{m'}(k)=\operatorname{hash}(k)\bmod m'.
\]

Vì vậy, **không thể chỉ cấp phát thêm các ô ở cuối rồi giữ nguyên toàn bộ chỉ số cũ**. Cần xây lại vị trí các cặp trong bảng mới:

```text
resize(new_capacity):
    require new_capacity > size
    new_table = empty RobinHoodTable(new_capacity)

    for each occupied entry (key, value) in old_table:
        new_table.insert_new(key, value)

    replace old storage with new storage
```

Việc chọn `new_capacity > size` để lại ít nhất một ô trống sau khi xây lại. Nếu tăng theo tỷ lệ (chẳng hạn gấp đôi) và duy trì ngưỡng tải thích hợp, tổng chi phí resize có thể được phân bổ trên nhiều lần chèn như mảng động. Tuy nhiên:

- Một lần rehash có thể mất `\Theta(n)` công việc xử lý khóa.
- Trong lúc chuyển bảng có thể cần **cả bộ đệm cũ và mới**, làm tăng bộ nhớ đỉnh.
- Các tham chiếu/chỉ số vật lý tới entry cũ có thể mất hiệu lực.
- Nếu hash/equality của khóa không ổn định thì rehash không phải “phép chữa” đáng tin cậy cho dữ liệu đã bị sai bất biến.

## 18. So sánh Robin Hood với các cách xử lý va chạm khác

| Kỹ thuật | Cách giải quyết xung đột | Điểm mạnh | Đánh đổi cần lưu ý |
|---|---|---|---|
| **Separate chaining** | Nhiều khóa cùng bucket được lưu trong danh sách/nút/nhóm riêng | Xóa mục không bắt buộc dịch cụm open addressing | Overhead nút/con trỏ, cache locality tùy thiết kế |
| **Linear probing thường** | Chèn vào ô trống đầu tiên theo thứ tự tuyến tính | Đơn giản, truy cập mảng liên tiếp | Có thể xuất hiện primary clustering và DIB rất lệch |
| **Robin Hood hashing** | Linear probing, nhưng khóa có DIB lớn hơn được ưu tiên đổi chỗ | Cân bằng probe distance; có điều kiện tìm dừng sớm phù hợp | Chèn/xóa có thể dời nhiều mục; iterator vật lý kém ổn định |
| **Quadratic probing** | Thay bước thăm dò theo dãy không tuyến tính | Có thể giảm một số kiểu kết cụm | Cần bảo đảm chuỗi probe tìm được vị trí theo tải/cấu hình |
| **Double hashing** | Bước thăm dò dựa trên hàm băm thứ hai | Phân tán chuỗi probe tốt hơn với thiết kế phù hợp | Tốn thêm phép băm và cần chú ý tính phủ của chuỗi |
| **Cuckoo hashing** | Khóa có các vị trí ứng viên, có thể đẩy khóa khác theo chuỗi | Tra cứu có số vị trí kiểm tra bị chặn trong nhiều biến thể | Chèn có thể tạo chuỗi đẩy dài, cần rehash khi có vòng |

Robin Hood hashing không phải một “cấu trúc dữ liệu khác hẳn” hash table. Nó là **chính sách xử lý va chạm và cân bằng vị trí lưu trong nhóm open addressing**, thường đi cùng linear probing. Chọn biến thể nào cần xét **khối lượng tra cứu so với cập nhật, hệ số tải, độ dài probe, chi phí di chuyển entry và hợp đồng hiệu lực tham chiếu**.

## 19. Sai lầm và ngộ nhận thường gặp

| Ngộ nhận/lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| “Robin Hood luôn chèn vào ô trống kế tiếp như linear probing thường” | Robin Hood có thể hoán đổi khóa đang chèn với cư dân có DIB nhỏ hơn | So sánh DIB tại từng ô |
| “Khóa mới luôn được ưu tiên” | Chỉ khi `DIB(new) > DIB(resident)` | Giữ cư dân khi khoảng cách không nhỏ hơn |
| “Khoảng cách là `index - home`, không cần modulo” | Sai khi probe quay vòng qua cuối mảng | Tính `(index-home+m)%m` |
| “Swap khóa là đủ; value để nguyên” | Làm sai ánh xạ key–value | Di chuyển cả cặp |
| “Chèn một khóa đã có bằng vòng swap không cần kiểm tra trùng” | Có thể hoán đổi trước khi gặp bản sao cũ | Tìm/update khóa đã có trước hoặc có cơ chế insert kết hợp đúng |
| “DIB toàn bảng luôn tăng đều từ trái sang phải” | Home khác nhau và có các cụm khác nhau | Dựa vào quy tắc chèn/tìm/xóa, không vào suy đoán toàn cục |
| “Hash trùng thì khóa trùng” | Collision không đồng nghĩa equality | So sánh khóa theo hợp đồng |
| “Không thấy ô trống thì cứ probe vô hạn” | Bảng có thể đã đầy | Kiểm tra `size/capacity` hoặc giới hạn số bước |
| “Delete chỉ cần đặt ô thành EMPTY” | Có thể cắt đường tìm của khóa đứng sau | Dùng backward shift hoặc tombstone đúng thiết kế |
| “Có tombstone vẫn dừng sớm y hệt mã không tombstone” | Tombstone làm thay đổi điều kiện dừng | Thiết kế lại invariants/find |
| “Robin Hood luôn có worst-case `O(1)`” | Cụm va chạm có thể dài tới `O(m)` | Nêu đúng các giả định hiệu năng |
| “Giảm DIB tối đa nghĩa là giảm mọi độ trễ” | Chèn/xóa có thêm hoán đổi, cache và chi phí key khác nhau | Đo riêng tra cứu, chèn, xóa và tail latency |

## 20. Quy trình lựa chọn cho một ứng dụng

Giả sử cần xây map tra cứu `product_id → product_info` với nhiều lượt đọc và một số cập nhật:

**Bước 1 — Xác định miền khóa.** Mã sản phẩm là chuỗi, số nguyên hay khóa ghép? Quy tắc equality có ổn định không? Hash có phân bố tốt không?

**Bước 2 — Xem tỷ lệ thao tác.** Hệ thống thiên về `get` (đọc), `put` (chèn/cập nhật) hay `delete`? Nếu có nhiều xóa, hãy đo chi phí backward shift hoặc cân nhắc biến thể xóa khác.

**Bước 3 — Xác định ràng buộc thời gian.** Có cần giới hạn độ trễ từng thao tác hay chỉ cần thông lượng tốt? Chèn Robin Hood và resize có thể dời nhiều entry nên chưa bảo đảm worst-case nhỏ.

**Bước 4 — Đo bộ nhớ và tính ổn định.** Entry chứa value lớn hay chỉ handle? Có thành phần giữ con trỏ/iterator tới vị trí vật lý trong hash table không?

**Bước 5 — Chọn hệ số tải/ngưỡng resize.** Giữ một mức trống đủ để ngăn các chuỗi probe dài bất thường, đồng thời không lãng phí quá nhiều bộ nhớ.

**Bước 6 — So sánh trên cùng tải.** Đo probes, swaps, dịch lùi, số lần resize và bộ nhớ đỉnh với linear probing thường hoặc một thư viện map đã được tối ưu.

**Bước 7 — Kiểm tra đúng đắn.** Thử keys va chạm, khóa trùng update, xóa đầu/giữa/cuối cụm, wrap-around, bảng gần đầy, value `None` và các chuỗi thao tác ngẫu nhiên để bảo đảm kết quả tra cứu khớp map tham chiếu.

Một lựa chọn có thể đúng là **sử dụng hash map tiêu chuẩn của thư viện**, nếu nó đã đáp ứng yêu cầu. Tự triển khai Robin Hood hashing đáng giá khi cần học nguyên lý, điều khiển layout, tối ưu đặc thù hoặc xác minh hiệu năng cụ thể; không nên thay thư viện sản phẩm chỉ dựa trên tên thuật toán.

## 21. Bài tập vận dụng

**Bài 1 — Tính DIB.** Bảng `m=11`, khóa có home `9` và đang nằm tại chỉ số `1`. DIB bằng bao nhiêu?

**Gợi ý:** `(1-9+11)\bmod11=3`; chuỗi thử là `9 → 10 → 0 → 1`.

**Bài 2 — Quy tắc swap.** Khóa mới `x` đến ô `i` với `DIB(x,i)=4`, cư dân `y` có `DIB(y,i)=2`. Có hoán đổi không? Nếu cả hai đều bằng `2` thì sao?

**Gợi ý:** Có, vì `4>2`. Nếu cùng bằng `2`, chính sách đơn giản ở bài này là **không hoán đổi**.

**Bài 3 — Chèn bảng 7 ô.** Dùng `m=7`, chèn lần lượt khóa `9,10,16` với `home=key%7`. Khóa nào nằm ở ô `3` và ô `4`?

**Gợi ý:** Sau khi chèn `16`, nó có `DIB=1` tại ô `3` và đẩy `10` sang ô `4` có `DIB=1`.

**Bài 4 — So sánh độ lệch.** Với bảng đầy đủ của mục 5, DIB lớn nhất của Robin Hood và linear probing thường lần lượt bằng bao nhiêu?

**Gợi ý:** Robin Hood: `2`. Linear probing thường với đúng chuỗi chèn: `3`. Tổng DIB của cả hai trong ví dụ bằng `7`.

**Bài 5 — Dừng sớm.** Tìm `q=17` trong bảng ở mục 5. Vì sao có thể kết luận không tìm thấy ngay tại ô `6`?

**Gợi ý:** `h(17)=3`; tại ô `6`, `DIB(q)=3` còn cư dân `E` có `DIB=2`. Trong bảng không tombstone thỏa bất biến Robin Hood, điều kiện `3>2` cho phép dừng.

**Bài 6 — Xóa và dịch lùi.** Xóa `C=16` ở ô `3` trong bảng mục 5. Hãy ghi các khóa/nhãn mới ở ô `3,4,5,6`.

**Gợi ý:** Ô `3` là `D=23`, ô `4` là `B=10`, ô `5` là `E=11`; ô `6` thành `EMPTY`.

**Bài 7 — Khi nào dừng backward shift?** Vì sao không được kéo một khóa đang có `DIB=0` lùi vào lỗ trống trước nó?

**Gợi ý:** Nó sẽ nằm **trước home** theo chiều probing, khiến lần tìm bắt đầu từ home có thể dừng sai trước khi đi tới vị trí khóa mới.

**Bài 8 — Lỗi key/value.** Một cài đặt Robin Hood swap khóa nhưng giữ nguyên các value tại ô. Chương trình có còn là map đúng không?

**Gợi ý:** Không. Mỗi value phải đi cùng chính khóa của nó; swap thiếu value sẽ làm tra đúng key nhưng trả value của khóa khác.

**Bài 9 — Chọn phương pháp xóa.** Với Robin Hood dùng tìm kiếm dừng sớm như bài, có nên chỉ gắn tombstone rồi giữ nguyên hàm tìm hiện tại không?

**Gợi ý:** Không. Tombstone thay đổi ý nghĩa điểm dừng; phải thiết kế lại metadata/tìm kiếm hoặc dùng backward-shift deletion.

**Bài 10 — Độ phức tạp.** Vì sao Robin Hood hashing có thể cho probe distance cân bằng hơn mà một lần `insert` vẫn tốn `O(n)` trong trường hợp xấu?

**Gợi ý:** Một lần chèn có thể đi qua cụm va chạm dài, hoán đổi nhiều entry và có thể kích hoạt resize/rehash. Bậc thời gian xấu nhất không tự biến thành `O(1)` chỉ nhờ quy tắc ưu tiên DIB.

**Bài 11 — Thử wrap-around.** Bảng `m=5` có một khóa home `4` được lưu tại ô `1`. Tính DIB. Nếu xóa một khóa làm dịch lùi nó từ ô `1` về ô `0`, DIB thay đổi thế nào?

**Gợi ý:** Trước: `(1-4+5)%5=2`. Sau: `(0-4+5)%5=1`, giảm đúng một bước.

**Bài 12 — Lựa chọn theo tải.** Một hệ thống rất nhiều `get` nhưng `delete` hiếm, có nhiều bản ghi nhỏ và quan tâm `p99` độ trễ tìm kiếm. Nên kiểm tra đại lượng nào trước khi cân nhắc Robin Hood?

**Gợi ý:** Hệ số tải, phân phối DIB/số probes, tail latency của `get`, chi phí hoán đổi khi `put`, resize và bộ nhớ đỉnh; so sánh với map thư viện cùng tập khóa.

## 22. Tổng kết

**Robin Hood hashing** là một chiến lược xử lý va chạm của **open addressing**, thường dựa trên **linear probing**. Mỗi khóa có một **home bucket**; khoảng cách từ home tới ô hiện tại được gọi là **DIB**. Khi khóa mới đã đi xa hơn khóa đang chiếm ô, nó **được ưu tiên chiếm ô và đẩy khóa kia đi tiếp**. Quy tắc này giúp **cân bằng khoảng cách thăm dò** giữa các khóa và có thể hạn chế những chuỗi tìm kiếm rất dài.

Từ nguyên tắc đó xuất hiện một lợi ích quan trọng: **tìm kiếm có thể dừng sớm** nếu DIB của khóa đang tìm lớn hơn DIB của cư dân đang gặp, với điều kiện bảng không có tombstone và các bất biến chèn/xóa được giữ đúng. Đổi lại, chèn có thể phải **hoán đổi nhiều cặp key–value** và xóa nên sử dụng cơ chế thích hợp như **backward-shift deletion** để không làm đứt đường thăm dò.

Robin Hood hashing **không loại bỏ va chạm, không biến mọi thao tác thành worst-case `O(1)` và không thay thế yêu cầu quản lý load factor/resize**. Khi đánh giá một biến thể bảng băm, hãy quan sát đồng thời **tính đúng đắn của key–value, số probes, độ phân tán DIB, chi phí hoán đổi/xóa, bộ nhớ và hiệu lực tham chiếu**. Đó chính là cách biến trực giác “công bằng khoảng cách thăm dò” thành một lựa chọn cấu trúc dữ liệu có cơ sở.
