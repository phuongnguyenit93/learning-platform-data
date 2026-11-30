# Địa chỉ mở và quy tắc thăm dò ô

**Bảng băm** (*hash table*) dùng hàm băm để biến một khóa thành vị trí có thể kiểm tra trong một bộ đệm. Tuy nhiên, hai khóa khác nhau có thể cùng hướng tới một ô — hiện tượng **va chạm** (*collision*). Một cách giải quyết là **địa chỉ mở** (*open addressing*): tất cả cặp khóa–giá trị được lưu trực tiếp trong các ô của bảng; nếu ô dự kiến đã bị chiếm, ta **thăm dò** những ô khác theo một quy tắc xác định.

Bài này thuộc chương **Bảng băm** của mô-đun cấu trúc dữ liệu. Trọng tâm không chỉ là công thức băm mà còn là **bất biến tìm kiếm**, cách **chèn/xóa an toàn**, lựa chọn chuỗi thăm dò và sự đánh đổi giữa thời gian, bộ nhớ, khả năng tận dụng cache. Đây là những kiến thức nền để so sánh bảng băm với mảng, danh sách liên kết, tập hợp/ánh xạ dựa trên cây, heap và các cấu trúc lưu chỉ mục khác.

Sau bài học, bạn có thể:

1. Mô tả sự khác nhau giữa **địa chỉ mở** và **nối chuỗi** (*separate chaining*).
2. Tính chuỗi vị trí thăm dò bằng **tuyến tính**, **bậc hai** và **băm kép**.
3. Phân biệt ba trạng thái ô **EMPTY**, **OCCUPIED**, **DELETED** và giải thích vì sao xóa phải cẩn thận.
4. Cài đặt thao tác tra cứu, chèn/cập nhật, xóa và tái băm đúng bất biến.
5. Phân tích chi phí trung bình, trường hợp xấu, hệ số tải và ảnh hưởng của va chạm đến hiệu năng.

## 1. Địa chỉ mở là gì?

Giả sử bảng có `m` ô đánh số từ `0` đến `m-1`. Hàm băm ban đầu `h(k)` chọn **ô gốc** (*home slot*) cho khóa `k`:

\[
h(k)\in\{0,1,\ldots,m-1\}.
\]

Nếu `h(k)` đang trống, ta có thể đặt cặp `(k,v)` vào đó. Nếu ô đã bị một khóa khác chiếm, **không ghi đè** cặp có sẵn: phải thử các vị trí khác theo một **chuỗi thăm dò** (*probe sequence*).

~~~text
        khóa k
           │
           ▼
       hash(k) mod m
           │
           ▼
      ô gốc h(k)
           │
           ├── trống ──────────→ có thể chèn tại đây
           │
           └── đã chiếm ───────→ thử ô tiếp theo theo quy tắc
                                  │
                                  └── tiếp tục đến khi tìm được
                                      khóa hoặc ô phù hợp
~~~

Trong **địa chỉ mở**, những cặp được lưu bên trong **chính mảng ô của bảng**. Trái lại, **nối chuỗi** thường đặt một danh sách hoặc bộ sưu tập tại mỗi bucket và lưu các cặp va chạm trong bộ sưu tập đó.

| Tiêu chí | Địa chỉ mở | Nối chuỗi |
| --- | --- | --- |
| Nơi chứa cặp khóa–giá trị | Trong các ô của bảng | Trong các nhóm/nút liên kết với bucket |
| Khi va chạm | Thăm dò ô khác | Thêm/tìm trong nhóm bucket |
| Mức sử dụng bảng | Phải còn khả năng tìm ô phù hợp; thường giữ tải dưới ngưỡng | Có thể chứa số cặp lớn hơn số bucket |
| Xóa | Cần xử lý chuỗi thăm dò, thường dùng **tombstone** | Xóa phần tử trong nhóm theo cách của bộ sưu tập |
| Bộ nhớ và tính cục bộ | Có thể gọn và truy cập gần nhau, nhất là thăm dò tuyến tính | Có thể cần metadata/con trỏ, các nút có thể rải rác |

**Địa chỉ mở không có nghĩa** bộ cấp phát liên tục mở thêm vùng nhớ ở mỗi lần va chạm. Nó là tên của **chiến lược tìm vị trí trống bên trong bảng** bằng thăm dò. Nếu bảng quá đầy, cấu trúc thường phải **tăng dung lượng và tái băm** để có thêm chỗ.

## 2. Chuỗi thăm dò và điều kiện tra cứu đúng

Đặt `p(k,i)` là **vị trí thử thứ i** của khóa `k`, với `i=0,1,2,\ldots`. Thông thường:

\[
p(k,0)=h(k).
\]

Khi tìm khóa, chương trình phải xét **cùng quy tắc thăm dò** đã dùng khi chèn. Nếu chèn theo một quy tắc nhưng tìm theo quy tắc khác, khóa vẫn nằm trong bảng nhưng có thể **không bao giờ được tìm thấy**.

### Ví dụ mảng bảy ô, thăm dò tuyến tính

Giả sử `m=7` và `h(k)=k\bmod 7` với các khóa nguyên dương. Lần lượt thêm `10,17,24,31`. Cả bốn khóa đều có `h(k)=3`:

~~~text
Thêm 10: thử 3                         → đặt 10 ở ô 3
Thêm 17: thử 3 (bận), 4                → đặt 17 ở ô 4
Thêm 24: thử 3 (bận), 4 (bận), 5       → đặt 24 ở ô 5
Thêm 31: thử 3, 4, 5 (đều bận), 6     → đặt 31 ở ô 6

chỉ số:   0     1     2     3     4     5     6
         ┌─────┬─────┬─────┬─────┬─────┬─────┬─────┐
bảng:    │  .  │  .  │  .  │ 10  │ 17  │ 24  │ 31  │
         └─────┴─────┴─────┴─────┴─────┴─────┴─────┘
                           ▲
                           h(k)=3 cho cả bốn khóa
~~~

Tìm `24` phải thử lần lượt **3 → 4 → 5**, không được kết luận “không có 24” chỉ vì ô gốc chứa khóa 10. Nếu phải kiểm tra ba ô, ta nói thao tác tra cứu này dùng **ba probe**; chi phí thực tế phụ thuộc độ dài chuỗi probe và chi phí so sánh khóa.

### Bất biến quan trọng

Với một khóa `k` đang lưu tại vị trí `p(k,j)`, không được có một ô **EMPTY thực sự** nằm ở vị trí `p(k,i)` với `i<j` trong chuỗi thăm dò có ý nghĩa của khóa. Bởi vì thuật toán tìm kiếm có thể dừng khi gặp **EMPTY**, nên việc đặt một ô thành EMPTY giữa đường đến khóa sẽ khiến khóa phía sau bị “mất” khỏi góc nhìn tra cứu.

Quy tắc này là lý do thao tác **xóa** trong địa chỉ mở không thể đơn giản là “xóa giá trị rồi đánh dấu EMPTY” như đối với ô chưa từng dùng.

## 3. Thăm dò tuyến tính (linear probing)

Với **thăm dò tuyến tính**, mỗi lần thử tiến thêm một ô rồi vòng về đầu bảng:

\[
\boxed{p(k,i)=(h(k)+i)\bmod m,\quad i=0,\ldots,m-1.}
\]

Ví dụ ở `m=7, h(k)=5`:

~~~text
i:            0   1   2   3   4   5   6
p(k,i):       5   6   0   1   2   3   4
~~~

Đối với `m>0`, m giá trị trên đi qua **tất cả m ô đúng một lần**. Vì vậy, nếu có ô trống, một lần chèn tuyến tính có thể tìm thấy nó bằng cách thử tối đa m ô — miễn không dừng sai hoặc bị lỗi thiết kế.

### Ưu điểm

- Công thức đơn giản, dễ cài đặt và chứng minh tính đúng đắn.
- Các ô gần nhau về địa chỉ, có thể tận dụng **tính cục bộ không gian** và cache của CPU.
- Không cần cấp phát một nút riêng mỗi lần va chạm.

### Nhược điểm: gom cụm sơ cấp

Một dải ô đã chiếm liên tiếp được gọi là **cluster**. Với thăm dò tuyến tính, một khóa mới có ô gốc rơi vào bất kỳ vị trí nào của cluster thường tiếp tục thăm dò tới cuối cluster và làm nó dài thêm. Hiện tượng này gọi là **primary clustering** (gom cụm sơ cấp).

~~~text
Ví dụ một cluster:

chỉ số:  0   1   2   3   4   5   6   7
        [ . ][ . ][ K ][ K ][ K ][ K ][ . ][ . ]
                   └──────── cluster ────────┘

Khóa có ô gốc tại 2, 3, 4 hoặc 5 đều có thể phải đi tiếp
đến ô 6 nếu chưa tìm được khóa.
~~~

Khi **hệ số tải** cao, cluster có thể dài, làm tăng số probe cho cả tìm thấy và không tìm thấy. Do đó, việc bảo đảm bảng có nhiều ô chưa dùng quan trọng gần như bản thân hàm băm.

## 4. Thăm dò bậc hai (quadratic probing)

Thăm dò bậc hai thay bước dịch tuyến tính bằng một đa thức theo số lần thăm dò:

\[
\boxed{p(k,i)=(h(k)+c_1i+c_2i^2)\bmod m.}
\]

Trong đó `c_1`, `c_2` là các hằng số do triển khai chọn; các tham số và kích thước bảng phải được chọn phù hợp để tránh lặp quá sớm.

Ví dụ đơn giản lấy `c_1=0,c_2=1`, `m=11`, `h(k)=4`:

| i | i² | (4+i²) mod 11 |
| ---: | ---: | ---: |
| 0 | 0 | 4 |
| 1 | 1 | 5 |
| 2 | 4 | 8 |
| 3 | 9 | 2 |
| 4 | 16 | 9 |
| 5 | 25 | 7 |
| 6 | 36 | 7 (**lặp**) |

Chuỗi đã lặp ở bước i=6: **không phải mọi ô đều được thăm dò** trước khi có vị trí lặp. Vì vậy không thể tự kết luận rằng `m` probe sẽ đi qua m ô khác nhau như thăm dò tuyến tính.

### Lợi ích và giới hạn

- Các bước nhảy trải ra xa hơn, thường **giảm primary clustering** so với bước tuyến tính.
- Các khóa có cùng ô gốc và cùng công thức vẫn đi theo **chuỗi probe giống nhau**; đây là **secondary clustering** (gom cụm thứ cấp).
- **Không bảo đảm chạm mọi ô trống** đối với mọi cấu hình. Kích thước bảng, hằng số thăm dò và ngưỡng tải phải được thiết kế đồng bộ.

Với trường hợp đặc biệt `m` là số nguyên tố lẻ và `p(k,i)=h(k)+i^2\bmod m`, các vị trí tại `i=0,1,\ldots,(m-1)/2` là phân biệt. Vì vậy, nếu **ít hơn một nửa ô đang thực sự có phần tử** và không có vấn đề tombstone làm thay đổi cách chèn, một phép chèn tìm ô trống trong nhóm probe đó sẽ thành công. Đây là **đảm bảo có điều kiện cho một cấu hình cụ thể**, không phải bảo đảm mọi biến thể quadratic probing đều tìm mọi ô còn trống.

Một số thiết kế với `m` là lũy thừa của 2 dùng dãy bước dựa trên **số tam giác** `i(i+1)/2` để đi qua đủ ô theo một quy tắc phù hợp. Nhưng không nên áp dụng kết quả ấy cho công thức `i²` hoặc cho mọi `m` mà không chứng minh.

## 5. Băm kép (double hashing)

**Băm kép** chọn bước nhảy từ một hàm băm thứ hai:

\[
\boxed{p(k,i)=\bigl(h_1(k)+i\,h_2(k)\bigr)\bmod m.}
\]

Khóa khác nhau có thể dùng **bước nhảy khác nhau**, giúp giảm sự phụ thuộc giữa các chuỗi probe. Tuy nhiên, việc chọn `h_2` có một điều kiện số học quan trọng:

\[
\gcd(h_2(k),m)=1.
\]

Nghĩa là bước nhảy và kích thước bảng **nguyên tố cùng nhau**. Khi đó, dãy `h_1(k),h_1(k)+h_2(k),\ldots` (mod m) sẽ đi qua **tất cả m vị trí** trước khi lặp.

### Ví dụ bảy ô

Chọn `m=7` (số nguyên tố) và:

\[
h_1(k)=k\bmod 7,\qquad h_2(k)=1+(k\bmod 6).
\]

Với `k=10`: `h_1(10)=3` và `h_2(10)=5`, ta có:

~~~text
i:       0  1  2  3  4  5  6
vị trí:  3  1  6  4  2  0  5

Giải thích: (3 + i*5) % 7
~~~

Do `gcd(5,7)=1` nên dãy trên thăm đủ cả bảy ô. Với bảng có `m` là số nguyên tố, chọn `h_2` trong khoảng `1..m-1` bảo đảm `h_2` nguyên tố cùng nhau với `m`. Nếu `m` là lũy thừa của 2, bước nhảy phải **lẻ** để không bị kẹt trong một tập con các ô.

**Phản ví dụ:** `m=8` và `h_2(k)=2` cho các vị trí `0,2,4,6,0,\ldots` (nếu `h_1=0`). Dù các ô lẻ còn trống, phép thăm dò này **không bao giờ** tới chúng. Không được dùng bước nhảy bằng 0 hoặc không nguyên tố cùng nhau với m.

### Đánh đổi

Băm kép thường giảm clustering tốt hơn bước tuyến tính, nhưng cần tính hai hàm băm/bước nhảy và truy cập các ô phân tán hơn, có thể kém thuận lợi cho cache. Hiệu năng thực tế tùy kiểu khóa, bảng, CPU, hệ số tải và chất lượng hàm băm; không thể xếp hạng tuyệt đối chỉ từ công thức.

## 6. Ba trạng thái ô: EMPTY, OCCUPIED, DELETED

Một bảng địa chỉ mở hỗ trợ xóa thường cần phân biệt:

| Trạng thái | Ý nghĩa | Có được dừng tìm kiếm tại đây? | Có thể tái sử dụng khi chèn? |
| --- | --- | --- | --- |
| **EMPTY** | Ô **chưa được sử dụng** trong chuỗi tìm kiếm kể từ lần tái băm phù hợp | **Có**: khóa không xuất hiện phía sau trong chuỗi của nó theo bất biến | Có |
| **OCCUPIED** | Ô chứa cặp khóa–giá trị hợp lệ | Chỉ dừng thành công khi khóa khớp; nếu khác, tiếp tục | Không, trừ khi cập nhật đúng khóa đang có |
| **DELETED** (*tombstone*) | Ô từng chứa phần tử, nay đã xóa nhưng cần giữ dấu vết thăm dò | **Không**, phải tiếp tục tìm | Có, **sau khi kiểm tra không có khóa trùng phía sau** |

Trong bảng băm, **EMPTY không đồng nghĩa với giá trị null**. Ví dụ người dùng có thể lưu khóa `None` hay giá trị `None` hợp lệ; cấu trúc cần metadata trạng thái hoặc sentinel riêng để phân biệt. Giá trị ở ô DELETED không còn là phần tử logic dù byte cũ có thể còn tồn tại trong bộ nhớ.

### Tại sao xóa bằng cách đánh dấu EMPTY là sai?

Quay lại ví dụ `m=7`, thăm dò tuyến tính, các khóa 10,17,24,31 có cùng ô gốc 3:

~~~text
Trước xóa:
chỉ số:  0   1   2    3    4    5    6
        [ . ][ . ][ . ][10 ][17 ][24 ][31 ]

Xóa khóa 17, nhưng đánh dấu ô 4 thành EMPTY:
        [ . ][ . ][ . ][10 ][ . ][24 ][31 ]
                             ^
                     khóa 24 vẫn ở ô 5!

Tìm 24: thử ô 3 (10), rồi ô 4 (EMPTY)
=> kết luận sai rằng không có 24.
~~~

Cách an toàn và dễ giải thích là đặt ô 4 thành **DELETED**:

~~~text
Sau xóa đúng:
chỉ số:  0   1   2    3      4      5    6
        [ . ][ . ][ . ][10 ][ DEL ][24 ][31 ]

Tìm 24: ô 3 (10) → ô 4 (DEL, tiếp tục) → ô 5 (24, thấy).
~~~

**Tombstone bảo vệ đường đi tra cứu.** Nó còn báo cho thao tác chèn biết đây là một ô có thể tái sử dụng, nhưng không phải là lý do để kết thúc tìm kiếm khóa.

## 7. Tìm kiếm, chèn/cập nhật và xóa: một quy trình nhất quán

Ba phép toán phải cùng dùng **một quy tắc thăm dò**, cùng cách so sánh khóa và cùng quy ước về trạng thái ô. Các thuật toán dưới đây áp dụng cho địa chỉ mở nói chung, với `probe(k,i)` là vị trí thăm dò đã chọn.

### 7.1. Tìm khóa

~~~text
find(key):
    for i = 0 .. capacity-1:
        index = probe(key, i)
        if state[index] == EMPTY:
            return NOT_FOUND
        if state[index] == OCCUPIED and keys[index] == key:
            return values[index]
        // DELETED hoặc OCCUPIED có khóa khác: tiếp tục
    return NOT_FOUND
~~~

**Giới hạn vòng lặp** bảo đảm không mắc kẹt nếu bảng không có ô EMPTY, ví dụ sau nhiều lần xóa có toàn tombstone. Với thăm dò tuyến tính hoặc băm kép có bước nguyên tố cùng nhau, tối đa `capacity` probe đi qua các ô khác nhau. Với thăm dò bậc hai không đi qua đủ ô, vẫn phải phát hiện lặp hoặc có chính sách tái băm/chuyển chiến lược; thử đủ m lần không bảo đảm gặp ô trống nằm ngoài chuỗi probe.

### 7.2. Chèn mới hoặc cập nhật giá trị của khóa cũ

Thuật toán không được **tái sử dụng tombstone ngay lập tức** nếu hợp đồng map yêu cầu mỗi khóa chỉ tồn tại một lần. Nếu khóa đang nằm **phía sau tombstone**, ghi giá trị mới vào tombstone sẽ sinh hai bản sao của khóa.

Hãy lưu vị trí tombstone đầu tiên nhưng **tiếp tục tìm**:

~~~text
put(key, value):
    first_deleted = NONE

    for i = 0 .. capacity-1:
        index = probe(key, i)
        if state[index] == OCCUPIED:
            if keys[index] == key:
                values[index] = value   // cập nhật, không tăng size
                return UPDATED

        else if state[index] == DELETED:
            if first_deleted == NONE:
                first_deleted = index

        else: // EMPTY: chuỗi tìm khóa dừng ở đây
            target = first_deleted nếu có, ngược lại là index
            ghi (key, value) vào target; đặt OCCUPIED
            size += 1
            return INSERTED

    // Đã thử hết dãy hợp lệ mà không gặp EMPTY.
    if first_deleted != NONE:
        ghi vào first_deleted, đặt OCCUPIED, size += 1
        return INSERTED
    else:
        grow_and_rehash() // hoặc báo FULL nếu bảng có giới hạn
        thử lại put
~~~

Trong cài đặt thực tế, kiểm tra **ngưỡng tải** và có thể tái băm **trước** khi chèn, tránh quét một bảng quá đầy. Nếu `grow_and_rehash` thất bại, cần trả lỗi và giữ dữ liệu cũ. Đoạn giả mã trình bày thứ tự logic; nó chưa bao gồm cách xử lý ngoại lệ của thao tác sao chép payload.

**Ví dụ tombstone:** Sau khi xóa `17` khỏi bảng tuyến tính `[10, DEL, 24, 31]` tại các ô 3,4,5,6, ta thêm `38`, cũng có ô gốc 3.

~~~text
Thăm dò cho 38:
ô 3: 10, không khớp
ô 4: DELETED → ghi nhớ ứng viên 4, vẫn tiếp tục
ô 5: 24, không khớp
ô 6: 31, không khớp
ô 0: EMPTY → chắc chắn không có 38 phía sau trong chuỗi

Chọn ô 4 đã lưu để chèn 38.
~~~

Nếu thay vì `38` ta **thêm lại khóa `24`**, phải tìm đến ô 5 rồi **cập nhật giá trị tại ô 5**, không được đặt một bản sao khóa 24 ở ô 4.

### 7.3. Xóa theo khóa

~~~text
remove(key):
    tìm vị trí OCCUPIED có khóa key theo đúng chuỗi probe
    nếu không có: return NOT_FOUND

    xóa/giải phóng payload theo chính sách sở hữu
    keys[index], values[index] không còn là phần tử logic
    state[index] = DELETED
    size -= 1
    deleted_count += 1
    return REMOVED
~~~

Nếu xóa nhầm bằng cách đặt `EMPTY`, các khóa phía sau trong cùng đường thăm dò có thể không còn tìm được. Một số thuật toán **thăm dò tuyến tính** có thể xóa bằng cách dịch lùi các phần tử sau nó (*backward-shift deletion*), nhưng phải chứng minh từng khóa vẫn được tìm thấy theo chuỗi probe tương ứng. Không áp dụng cách dịch đơn giản này cho mọi biến thể quadratic probing hoặc double hashing.

### Bất biến sau mỗi thao tác

Với một map địa chỉ mở lưu một giá trị cho mỗi khóa:

1. Mỗi khóa logic xuất hiện **tối đa một lần** trong ô OCCUPIED.
2. `size` bằng số ô OCCUPIED.
3. `deleted_count` bằng số ô DELETED.
4. `size + deleted_count \le capacity`.
5. Mọi khóa OCCUPIED đều có thể được tìm thấy bằng đúng chuỗi probe của nó trước khi gặp ô EMPTY thực sự.
6. Tìm khóa bị xóa phải trả NOT_FOUND, còn các khóa khác không bị ảnh hưởng.

Nếu cấu trúc cho phép **các cặp có khóa trùng**, đó là một **multimap** và cần đặc tả khác về tra cứu/xóa. Ví dụ trong bài này là **map/set với khóa duy nhất**.

## 8. Cài đặt Python: linear probing với tombstone

Ví dụ sau minh họa một map sử dụng **thăm dò tuyến tính**. Nó có ba mảng song song: `_states`, `_keys`, `_values`. Ba mã trạng thái phân biệt ô trống, có dữ liệu, đã xóa, nên **khóa hoặc giá trị None vẫn có thể được lưu**.

Chính sách minh họa:

- Dung lượng ban đầu ít nhất 8 ô.
- Chọn ô bằng `hash(key) % capacity` rồi thăm dò tuyến tính.
- Nếu sắp thêm khiến `(size + deleted_count + 1) / capacity` chạm ngưỡng 0,7, thực hiện **grow** hoặc **rehash cùng dung lượng để dọn tombstone**.
- Khi cập nhật khóa cũ thì **không tăng size**.
- Khi xóa một khóa thì đánh dấu tombstone và bỏ tham chiếu tới key/value cũ.

~~~python
class LinearProbingMap:
    EMPTY = 0
    OCCUPIED = 1
    DELETED = 2

    def __init__(self, capacity=8):
        self._capacity = max(8, capacity)
        self._states = [self.EMPTY] * self._capacity
        self._keys = [None] * self._capacity
        self._values = [None] * self._capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    def _find_slot(self, key):
        """Trả (index, found). Khi chưa có khóa, index là vị trí có thể chèn."""
        first_deleted = None
        start = hash(key) % self._capacity

        for step in range(self._capacity):
            index = (start + step) % self._capacity
            state = self._states[index]

            if state == self.OCCUPIED:
                if self._keys[index] == key:
                    return index, True
            elif state == self.DELETED:
                if first_deleted is None:
                    first_deleted = index
            else:  # EMPTY: dừng tìm và ưu tiên tombstone nếu có.
                return (
                    first_deleted if first_deleted is not None else index,
                    False,
                )

        # Không gặp EMPTY. Nếu có tombstone, vẫn còn chỗ để chèn.
        return first_deleted, False

    def _rehash(self, new_capacity):
        """Xây bảng mới rồi mới công bố; bỏ toàn bộ tombstone."""
        new_capacity = max(8, new_capacity)
        states = [self.EMPTY] * new_capacity
        keys = [None] * new_capacity
        values = [None] * new_capacity

        # Chèn lại chỉ các cặp còn sống bằng capacity mới.
        for old_index, state in enumerate(self._states):
            if state != self.OCCUPIED:
                continue

            key = self._keys[old_index]
            value = self._values[old_index]
            start = hash(key) % new_capacity
            for step in range(new_capacity):
                index = (start + step) % new_capacity
                if states[index] == self.EMPTY:
                    states[index] = self.OCCUPIED
                    keys[index] = key
                    values[index] = value
                    break
            else:
                raise RuntimeError("Capacity mới không đủ chỗ")

        # Chỉ commit sau khi đã chuẩn bị xong bảng mới.
        self._states = states
        self._keys = keys
        self._values = values
        self._capacity = new_capacity
        self._deleted = 0
        # _size không đổi: số khóa logic vẫn như trước.

    def put(self, key, value):
        index, found = self._find_slot(key)
        if found:
            self._values[index] = value
            return False  # Cập nhật khóa cũ.

        # Tải hiệu dụng tính cả tombstone vì chúng kéo dài probe.
        if ((self._size + self._deleted + 1) * 10
                >= self._capacity * 7) or index is None:
            if (self._size + 1) * 10 >= self._capacity * 7:
                self._rehash(self._capacity * 2)  # Thêm khóa mới cần chỗ.
            else:
                self._rehash(self._capacity)      # Dọn tombstone.
            index, _ = self._find_slot(key)

        if self._states[index] == self.DELETED:
            self._deleted -= 1
        self._keys[index] = key
        self._values[index] = value
        self._states[index] = self.OCCUPIED
        self._size += 1
        return True  # Thêm khóa mới.

    def get(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)
        return self._values[index]

    def contains(self, key):
        _, found = self._find_slot(key)
        return found

    def remove(self, key):
        index, found = self._find_slot(key)
        if not found:
            raise KeyError(key)

        value = self._values[index]
        self._states[index] = self.DELETED
        self._keys[index] = None
        self._values[index] = None
        self._size -= 1
        self._deleted += 1
        return value

    def debug_slots(self):
        """Chỉ để minh họa: '.' trống, '*' tombstone."""
        result = []
        for index, state in enumerate(self._states):
            if state == self.EMPTY:
                result.append(".")
            elif state == self.DELETED:
                result.append("*")
            else:
                result.append(self._keys[index])
        return result


m = LinearProbingMap(capacity=8)
for key in (10, 18, 26):
    m.put(key, f"v{key}")

print(m.debug_slots())
# ['.', '.', 10, 18, 26, '.', '.', '.']

print(m.remove(18))        # v18
print(m.debug_slots())
# ['.', '.', 10, '*', 26, '.', '.', '.']

print(m.get(26))           # v26: đi xuyên qua tombstone.
m.put(34, "v34")            # 34 % 8 == 2; tái sử dụng ô 3.
print(m.debug_slots())
# ['.', '.', 10, 34, 26, '.', '.', '.']

m.put(26, "updated")       # Cập nhật, không thêm khóa 26 thứ hai.
print(len(m), m.get(26))   # 3 updated
print(m.contains(18))     # False
~~~

### Cách ví dụ bảo vệ bất biến

- `_find_slot` **tiếp tục qua DELETED** và chỉ dừng thất bại ở EMPTY hoặc sau khi hết giới hạn probe.
- Khi gặp tombstone, lưu `first_deleted` nhưng vẫn tiếp tục xem liệu khóa đã có ở vị trí sau hay không.
- `put` chỉ tăng `_size` nếu thật sự thêm khóa mới; cập nhật khóa cũ giữ nguyên số phần tử.
- `remove` giảm `_size` và tăng `_deleted`, đồng thời bỏ tham chiếu Python tới khóa/giá trị cũ.
- `_rehash` tạo **mảng mới**, chèn lại các cặp OCCUPIED theo kích thước mới rồi mới thay trạng thái bảng; không chuyển tombstone sang bảng mới.

**Phạm vi ví dụ:** `hash(key)` và phép so sánh khóa phải **ổn định và nhất quán**; khóa phải hashable. Trong Python, nếu hai khóa bằng nhau thì chúng cần có cùng giá trị hash; không dùng đối tượng mutable có hash/equality thay đổi sau khi chèn. Mã này để học cấu trúc, không hỗ trợ đồng thời, quản lý mọi kiểu ngoại lệ trong hàm hash/so sánh tùy biến, hoặc giới hạn tài nguyên cứng. Cách Python triển khai `dict` thực tế cũng phức tạp hơn và không được suy ra là giống hệt ví dụ.

## 9. Hệ số tải, tombstone và tái băm (rehash)

Đặt:

- `m`: số ô (*capacity*) của bảng.
- `n`: số ô **OCCUPIED**, cũng là số khóa logic của map.
- `d`: số ô **DELETED** (*tombstone*).

**Hệ số tải** thông thường là:

\[
\boxed{\alpha=\frac{n}{m}.}
\]

Trong bảng sử dụng tombstone, đôi khi cần theo dõi thêm **mức sử dụng hiệu dụng**:

\[
\boxed{\alpha_{\mathrm{eff}}=\frac{n+d}{m}.}
\]

Vì tombstone **không chặn chuỗi probe**, nó có thể làm thao tác tìm kiếm tốn nhiều lần thử hơn, ngay cả khi `n` đang nhỏ.

### Ví dụ: ít khóa nhưng rất nhiều tombstone

~~~text
capacity=8
OCCUPIED: 2 ô
DELETED:  5 ô
EMPTY:    1 ô

alpha     = 2/8 = 0,25
alpha_eff = 7/8 = 0,875
~~~

Chỉ nhìn `alpha=0,25` có thể nhầm là bảng rất thưa. Nhưng tra cứu một khóa không tồn tại vẫn có thể phải vượt nhiều tombstone trước khi gặp EMPTY. Chính sách triển khai vì thế nên theo dõi cả số ô đã xóa, không chỉ số khóa còn sống.

### Khi nào phải grow, khi nào chỉ cần dọn tombstone?

**Tăng dung lượng** khi số khóa còn sống đang tới gần ngưỡng tải thiết kế; ví dụ một bảng có thể chọn ngưỡng 0,7 rồi nhân đôi capacity.

**Dọn tombstone** khi còn ít khóa nhưng `d` lớn: tạo bảng mới có **cùng capacity**, chèn lại chỉ n khóa sống và bỏ toàn bộ dấu xóa. Sau dọn, `n` không đổi và `d=0`.

| Tình huống | Hành động hợp lý | Vì sao |
| --- | --- | --- |
| `n/m` cao | **Grow** và rehash | Cần nhiều ô trống thực để các chuỗi probe ngắn lại. |
| `n/m` thấp nhưng `(n+d)/m` cao | **Rehash cùng dung lượng** | Dọn dấu xóa, không cần cấp thêm gấp đôi nếu n ít. |
| Dữ liệu gần như bất biến | Có thể chọn capacity phù hợp trước | Tránh nhiều lần mở rộng khi biết quy mô. |
| Nhiều lần xóa và rất ít chèn | Có thể dọn/thu nhỏ theo chính sách | Tránh giữ quá nhiều ô nhưng không làm lại liên tục. |

Ngưỡng 0,7 là **một lựa chọn minh họa**, không phải định luật cho mọi chiến lược thăm dò. Thăm dò bậc hai có thể cần giới hạn tải thấp hơn tùy cách chọn công thức và kích thước bảng. Với double hashing, điều kiện bước nhảy cũng phải được giữ sau khi capacity đổi.

### Rehash không phải sao chép nguyên xi các ô

Khi `m` thay đổi, công thức `h(k) mod m` và cả chuỗi thăm dò thay đổi. **Không được chép nguyên các vị trí cũ vào mảng lớn hơn rồi giả định chúng vẫn đúng.** Phải:

1. Chọn capacity mới và phân bổ trạng thái EMPTY cho mọi ô.
2. Duyệt các ô **OCCUPIED** trong bảng cũ, bỏ qua EMPTY và DELETED.
3. Với từng cặp, tính **hàm băm/chuỗi probe theo capacity mới** và chèn lại.
4. Chỉ công bố bảng mới sau khi chuẩn bị thành công và bảo toàn các cặp.
5. Cập nhật `capacity`, giữ `size=n`, đặt `deleted_count=0`.

~~~text
Trước:
capacity=7, các cặp có thể ở index 3,5,6 do va chạm.

Sau grow tới capacity=14:
Không bảo đảm những khóa ấy còn có index gốc 3,5,6.
Phải tính lại home slot và probe trong bảng 14 ô.
~~~

### Chi phí của rehash

Tái băm phải xem bảng cũ và chèn lại n cặp: **O(m+n)** thao tác cơ bản trong mô hình đơn giản nếu phải quét tất cả m ô và chèn mỗi cặp tốn O(1) trung bình. Khi tăng hình học và giữ hệ số tải phù hợp, các lần grow đủ thưa để chi phí thêm có thể đạt **O(1) khấu hao kỳ vọng**. **Một lần grow** vẫn có thể cần **O(m+n)** công việc, và trường hợp xấu của va chạm vẫn có thể cao hơn nếu giả định hàm băm không còn tốt.

Nếu bảng đang có nhiều ô EMPTY, một số triển khai có thể duyệt dữ liệu theo một cấu trúc phụ, nhưng không được mặc định rehash chỉ phụ thuộc số khóa mà hoàn toàn không cần xét vùng bảng cũ.

## 10. Độ phức tạp: phụ thuộc độ dài chuỗi probe

Đối với bảng có `m` ô và `n` khóa sống, chi phí tra cứu, chèn hoặc xóa được quyết định chủ yếu bởi **số ô cần thăm dò**, bên cạnh chi phí tính hash và so sánh khóa.

| Thao tác | Trường hợp thường gặp khi băm tốt, tải được kiểm soát | Trường hợp xấu | Giải thích |
| --- | --- | --- | --- |
| Tìm khóa tồn tại | **O(1) kỳ vọng/trung bình** | **O(m)** probe với dãy duyệt đủ m ô | Có thể phải đi qua nhiều khóa va chạm hoặc tombstone. |
| Tìm khóa không tồn tại | **O(1) kỳ vọng/trung bình** | **O(m)** probe | Tìm tới EMPTY hoặc hết giới hạn thăm dò. |
| Chèn khóa mới khi không grow | **O(1) kỳ vọng/trung bình** | **O(m)** probe | Cần tìm ô trống hoặc tombstone và kiểm tra trùng khóa. |
| Cập nhật khóa có sẵn | **O(1) kỳ vọng/trung bình** | **O(m)** probe | Tìm đúng khóa trước khi thay giá trị. |
| Xóa theo khóa | **O(1) kỳ vọng/trung bình** | **O(m)** probe | Tìm khóa, đánh dấu tombstone. |
| Rehash sang bảng mới | **O(m+n)** với chèn lại kỳ vọng O(1) | Có thể cao hơn nếu va chạm xấu | Quét bảng cũ, chèn lại n cặp. |
| Duyệt mọi cặp bằng cách quét ô | **O(m)** | **O(m)** | Phải kiểm tra trạng thái của mỗi ô nếu không có chỉ mục phụ. |

**Giải thích “kỳ vọng/trung bình”:** các đánh giá O(1) thường giả định hàm băm phân tán khóa tốt, tải được giữ dưới ngưỡng phù hợp và phép toán hash/so sánh khóa có chi phí hằng. Chúng **không phải** bảo đảm O(1) cho mọi chuỗi thao tác và mọi khóa. Nếu một người dùng có thể tạo hàng loạt khóa cùng chuỗi probe, chi phí có thể tăng về gần kích thước bảng.

### Tác động của hệ số tải

Khi `\alpha=n/m` nhỏ, nhiều ô EMPTY giúp tìm vị trí trống và xác nhận vắng mặt sớm. Khi `\alpha` tiến gần 1, probe thường dài hơn; với thăm dò tuyến tính, các cụm ô OCCUPIED kéo dài có thể làm thời gian tăng nhanh. Tombstone khiến tình hình tệ hơn vì một ô đã xóa vẫn **không phải điểm dừng**.

Do vậy, một triển khai thực tế cần lựa chọn:

- **Hàm băm tốt** cho tập khóa thực tế.
- **Quy tắc probe phù hợp** với `m` và cấu trúc bộ nhớ.
- **Ngưỡng tăng/dọn bảng** dựa trên `n` và thường cả `d`.
- **Giới hạn số probe**, quy tắc xử lý khi không thể chèn, và cách ứng phó thiếu bộ nhớ.

Không có ngưỡng tải tối ưu chung cho mọi chương trình: giữ bảng thưa giúp giảm số probe nhưng dùng nhiều bộ nhớ; tăng ngưỡng tải tiết kiệm ô trống hơn nhưng có thể giảm hiệu năng.

### Thời gian không chỉ là Big-O

Thăm dò tuyến tính có thể kiểm tra những ô liền kề trên cùng cache line, đôi khi nhanh hơn chiến lược có số probe ít hơn nhưng nhảy tới các vị trí rải rác. Ngược lại, khi clustering trầm trọng, thăm dò tuyến tính có thể đọc nhiều ô liên tiếp và vẫn chậm. Đo thời gian thực tế phải xét cả **số lần so sánh khóa**, cache, kích thước metadata và cách CPU dự đoán nhánh.

Với khóa là chuỗi dài, tính hash hoặc so sánh bằng nhau có thể tốn thời gian theo **độ dài khóa**. Khi đó, O(1) theo số cặp trong bảng **không đồng nghĩa** O(1) theo tổng kích thước byte dữ liệu đầu vào.

## 11. Quy trình chọn quy tắc thăm dò và kiểm thử

### So sánh ba quy tắc

| Tiêu chí | Tuyến tính | Bậc hai | Băm kép |
| --- | --- | --- | --- |
| Công thức điển hình | `(h(k)+i)%m` | `(h(k)+c1*i+c2*i²)%m` | `(h1(k)+i*h2(k))%m` |
| Bao phủ mọi ô? | Có, với `m>0` và tối đa m bước | **Không tự bảo đảm**; phụ thuộc m và hệ số | Có nếu `gcd(h2(k),m)=1` |
| Vấn đề clustering | Có primary clustering | Giảm primary, vẫn có secondary clustering | Thường giảm sự trùng chuỗi probe giữa khóa |
| Tính cục bộ bộ nhớ | Thường thuận lợi | Truy cập phân tán hơn | Có thể phân tán nhiều nhất |
| Độ phức tạp cài đặt | Thấp | Trung bình, cần chọn tham số cẩn thận | Trung bình, cần hàm bước nhảy phù hợp |
| Dễ giải thích và kiểm thử | Rất cao | Cần kiểm tra tập vị trí thăm dò | Cần kiểm tra tính nguyên tố cùng nhau |

**Lựa chọn thực tế:** với bài học đầu tiên hoặc bảng cỡ nhỏ cần mã dễ chứng minh, linear probing là điểm xuất phát tốt. Quadratic probing có thể hữu ích nếu triển khai có bộ tham số đã được kiểm chứng. Double hashing là lựa chọn khi muốn giảm clustering và chấp nhận thêm chi phí tính bước nhảy. Những biến thể hiện đại như **Robin Hood hashing** còn điều chỉnh vị trí phần tử để kiểm soát độ dài probe, nhưng có các bất biến tìm/xóa riêng và không thể ghép tùy tiện với mã giả tombstone cơ bản của bài.

### Kiểm thử không chỉ bằng trường hợp “không va chạm”

Các tình huống nên được kiểm tra độc lập:

| Trường hợp kiểm thử | Điều kiện tạo dữ liệu | Kết quả cần có |
| --- | --- | --- |
| Bảng rỗng | Chưa chèn gì | Tìm khóa bất kỳ trả không có; xóa không làm hỏng bảng. |
| Va chạm nhiều lần | Nhiều khóa có cùng home slot | Không ghi đè khóa khác; tất cả vẫn tìm được. |
| Vòng về đầu mảng | Home slot gần cuối và các ô cuối đã chiếm | Probe tiếp tục đúng ở ô 0. |
| Cập nhật khóa | `put` cùng khóa với giá trị mới | Chỉ cập nhật giá trị, `size` không tăng. |
| Tombstone giữa đường tìm | Xóa khóa ở giữa một cluster | Khóa phía sau vẫn tìm được. |
| Tái sử dụng tombstone | Chèn khóa mới sau một lần xóa | Không tạo khóa trùng, bộ đếm trạng thái chính xác. |
| Bảng không có EMPTY | Tất cả ô là OCCUPIED hoặc DELETED | Tìm kiếm có giới hạn probe; không lặp vô hạn. |
| Rehash khi có tombstone | Tăng hoặc dọn bảng | Chỉ cặp còn sống được chèn lại, `deleted_count=0`. |
| Khóa hoặc giá trị bằng None | Dùng metadata trạng thái độc lập | Không nhầm None với EMPTY/DELETED. |
| Cấp phát thất bại | Grow không thể tạo buffer mới | Dữ liệu và bất biến cũ còn nguyên. |
| Quadratic lặp sớm | Tham số làm probe chỉ phủ một phần ô | Cài đặt không mắc kẹt và có chính sách xử lý. |
| Băm kép có bước nhảy sai | `gcd(step,m)>1` | Phát hiện nguy cơ không đi tới các ô trống khác. |

### Kiểm tra bất biến sau một chuỗi thao tác

Với map có khóa duy nhất, có thể dùng một map tham chiếu độc lập để kiểm tra logic: sau mỗi lần thêm/cập nhật/xóa, với mọi khóa thử nghiệm, kết quả tra cứu phải khớp. Đồng thời kiểm tra:

\[
\begin{aligned}
\text{size} &= \#\{\text{OCCUPIED}\},\\
\text{deleted} &= \#\{\text{DELETED}\},\\
0 &\le \text{size}+\text{deleted}\le m.
\end{aligned}
\]

Với mỗi khóa OCCUPIED, chạy lại chuỗi probe và xác minh **không gặp EMPTY trước khi gặp chính khóa**. Kiểm thử này bắt được lỗi tombstone, lỗi thay đổi capacity mà không rehash và lỗi cập nhật sai metadata.

### Khi nào không nên chọn địa chỉ mở?

Địa chỉ mở không phải lựa chọn tốt nhất trong mọi hệ thống:

- Nếu cần **con trỏ/địa chỉ phần tử ổn định**, rehash và việc di chuyển ô có thể làm các tham chiếu cũ mất hiệu lực. Cấu trúc có nút độc lập đôi khi thuận tiện hơn.
- Nếu phải hỗ trợ **duyệt theo thứ tự khóa** hay truy vấn khoảng khóa, cây tìm kiếm cân bằng có thể phù hợp hơn bảng băm.
- Nếu chỉ cần tìm một phần tử trong **mảng rất nhỏ**, duyệt tuyến tính có thể đơn giản và đôi khi nhanh hơn do ít metadata; cần đo với dữ liệu thật.
- Nếu tải thường xuyên rất cao hoặc số lần chèn/xóa lớn, chính sách tombstone và tái băm cần được thiết kế cẩn thận; lựa chọn **separate chaining** có thể thuận tiện hơn cho một số workload.
- Nếu phải bảo đảm thời gian **trường hợp xấu** với đầu vào do đối thủ kiểm soát, không thể chỉ dựa vào O(1) trung bình của bảng băm. Cần giới hạn tài nguyên, chọn hàm băm và cấu trúc phù hợp, hoặc dùng cây với cận O(log n) khi yêu cầu.

## 12. Bài tập tự kiểm tra

### Bài 1 — Thăm dò tuyến tính

Bảng có `m=7` và `h(k)=k\bmod 7`, ban đầu rỗng. Chèn lần lượt `14,21,28` theo tuyến tính. Mỗi khóa nằm ở ô nào?

**Đáp án:** Cả ba có home slot 0. Khóa 14 vào ô 0, 21 thử 0 rồi vào 1, 28 thử 0 và 1 rồi vào 2.

### Bài 2 — Tại sao cần tombstone?

Sau khi chèn `10,17,24` ở các ô 3,4,5 của bảng `m=7` bằng tuyến tính, ta xóa 17. Nếu ô 4 bị đổi thẳng thành EMPTY, tìm 24 có đúng không?

**Đáp án:** Không. Tìm 24 sẽ kiểm tra ô 3 chứa 10, gặp EMPTY ở ô 4 và dừng thất bại trước khi đến ô 5. Phải dùng DELETED hoặc một thuật toán tái bố trí được chứng minh đúng.

### Bài 3 — Tombstone và khóa trùng

Bảng đã có khóa 10 tại ô 3, ô 4 là DELETED, khóa 24 tại ô 5. Một lệnh `put(24,new_value)` cần làm gì?

**Đáp án:** Đi qua ô 4, phát hiện khóa 24 tại ô 5 rồi **cập nhật giá trị**. Không được đặt thêm khóa 24 vào tombstone ở ô 4.

### Bài 4 — Băm kép và bước nhảy

Với `m=8`, `h_1(k)=0` và `h_2(k)=2`, hãy liệt kê sáu vị trí probe đầu tiên. Vì sao có thể không chèn được dù còn ô trống?

**Đáp án:** `0,2,4,6,0,2`. Dãy chỉ đi qua các ô chẵn vì `gcd(2,8)=2`; các ô lẻ không được thăm dò.

### Bài 5 — Quadratic probing

Với `m=11`, `h(k)=4` và `p(k,i)=(4+i^2)\bmod 11`, hãy liệt kê các vị trí từ `i=0` đến `i=6`. Có đủ 11 vị trí khác nhau không?

**Đáp án:** `4,5,8,2,9,7,7`. Không: vị trí 7 lặp ở i=6; công thức này không tự bảo đảm thăm tất cả các ô.

### Bài 6 — Hệ số tải hiệu dụng

Một bảng có `m=16` ô, `n=5` ô OCCUPIED và `d=3` tombstone. Tính `alpha` và `alpha_eff`.

**Đáp án:** `alpha=5/16=0,3125`; `alpha_eff=(5+3)/16=0,5`. Số phần tử logic là 5, nhưng 8 ô không còn trạng thái EMPTY.

### Bài 7 — Tái băm

Các khóa nguyên `10,17,24` đang nằm trong bảng có `m=7` theo `h(k)=k mod m`. Nếu đổi `m` thành 11, có được sao chép nguyên các vị trí cũ rồi giữ nguyên trạng thái tìm kiếm không?

**Đáp án:** Không. Phải tính lại home slot và probe theo 11 ô. Lúc này các home slot lần lượt là `10,6,2` và không còn va chạm nhau. Việc giữ nguyên vị trí cũ có thể khiến tìm kiếm theo hàm băm mới không thấy khóa.

### Bài 8 — O(1) có phải bảo đảm mọi trường hợp?

Một bảng có hệ số tải dưới 0,7 nhưng rất nhiều khóa tạo cùng home slot. Có thể khẳng định mọi lần tìm kiếm chỉ đọc đúng một ô không?

**Đáp án:** Không. Va chạm vẫn có thể tạo chuỗi probe dài; O(1) thường là đánh giá trung bình/kỳ vọng với giả định phân bố hash thích hợp, còn trường hợp xấu có thể phải thử O(m) ô.

### Bài 9 — Nhận diện yêu cầu cấu trúc

Ứng dụng lưu các bản ghi theo ID, thường tìm ID chính xác, không cần thứ tự khóa và có thể tái cấp phát bảng. Ngược lại, ứng dụng khác cần truy vấn mọi ID từ 1000 đến 2000 theo thứ tự tăng. Cấu trúc nào đáng cân nhắc cho từng trường hợp?

**Gợi ý đáp án:** Bảng băm địa chỉ mở là lựa chọn tốt để thử với truy vấn chính xác và tải được kiểm soát. Cây tìm kiếm cân bằng có thứ tự hoặc một chỉ mục sắp xếp có thể phù hợp hơn với truy vấn khoảng và duyệt theo thứ tự.

### Bài 10 — Phân biệt xóa vật lý và xóa logic

Một phần tử bị xóa được đánh dấu DELETED. Nó còn được tính trong `size` không? Khi rehash chỉ các phần tử OCCUPIED sang bảng mới, số tombstone thay đổi thế nào?

**Đáp án:** Tombstone **không được tính trong size** vì không phải khóa logic còn tồn tại. Sau rehash chỉ cặp đang sống, `size` giữ nguyên và số tombstone trở về 0.

---

**Ghi nhớ:** **Địa chỉ mở** giải quyết va chạm bằng cách **thử các ô trong chính bảng băm**. Tuyến tính đơn giản và tận dụng cache nhưng dễ tạo cluster; thăm dò bậc hai cần chọn tham số để không lặp sớm; băm kép cần **bước nhảy nguyên tố cùng nhau với capacity** để đi qua đủ ô. Khi xóa, **tombstone không phải EMPTY**: phải tiếp tục tìm qua nó, đồng thời không chèn khóa trùng phía trước khóa cũ. Hiệu năng phụ thuộc **hàm băm, chuỗi probe, hệ số tải, tombstone và chính sách tái băm**, không chỉ tên cấu trúc dữ liệu.
