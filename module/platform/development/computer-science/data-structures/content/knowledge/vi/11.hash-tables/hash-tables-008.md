# Thăm dò bậc hai, băm kép và điều kiện để duyệt được vị trí cần thiết

Trong chương **Bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, bảng băm (*hash table*) là một lựa chọn phổ biến để xây dựng tập hợp (*set*) và ánh xạ khóa → giá trị (*map*). Để tra cứu nhanh, ta tính một vị trí từ khóa; nhưng hai khóa khác nhau hoàn toàn có thể được băm tới cùng một ô. Khi cài bảng băm bằng **địa chỉ mở** (*open addressing*), hệ thống phải chọn **các ô kế tiếp để thử** theo một chuỗi thăm dò (*probe sequence*).

Bài này đi sâu vào hai phương pháp:

- **Thăm dò bậc hai (quadratic probing):** vị trí thử được xác định bằng một biểu thức bậc hai theo số lần thăm dò.
- **Băm kép (double hashing):** dùng một hàm băm phụ để xác định bước nhảy giữa các vị trí thử.

Câu hỏi trọng tâm không chỉ là “tính chỉ số tiếp theo như thế nào?” mà là: **Các chỉ số sinh ra có thật sự đủ khác nhau, có thể tới được ô cần thiết và cho phép kết luận đúng rằng khóa không tồn tại hay không?**

Ta sẽ xây dựng bất biến của thuật toán, chứng minh điều kiện về **số ô `m`**, **bước nhảy**, **hệ số tải `α`**, giải thích **tombstone** khi xóa, phân tích thời gian/bộ nhớ và minh họa bằng mã Python. Những kiến thức này giúp lựa chọn giữa bảng băm, mảng, danh sách liên kết, stack, queue, cây, heap và đồ thị dựa trên thao tác cần nhanh và giới hạn thực tế.

## 1. Ô, bucket, khóa và thăm dò trong bảng băm địa chỉ mở

Một bảng băm địa chỉ mở có `m` ô. Mỗi cặp `(key, value)` được lưu **ngay trong một ô của bảng**, thay vì nhất thiết phải tạo một danh sách liên kết riêng cho mỗi bucket như phương án *separate chaining*.

Một ô có thể ở một trong ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi khi tìm khóa |
|---|---|---|
| **EMPTY** | Ô chưa từng chứa một phần tử đang tham gia chuỗi thăm dò kể từ khi bảng được dựng lại. | Có thể kết luận khóa vắng mặt khi đây là ô đầu tiên gặp trong chuỗi tìm kiếm thích hợp. |
| **OCCUPIED(k, v)** | Ô đang chứa khóa `k` và giá trị `v`. | Nếu khóa bằng khóa cần tìm thì thành công; nếu không, tiếp tục dò. |
| **DELETED** (*tombstone*) | Ô đã từng chứa dữ liệu nhưng bị xóa, cần giữ dấu để không cắt đứt đường tìm kiếm. | Không dừng; tiếp tục dò, nhưng có thể tái sử dụng ô khi thêm khóa mới. |

Gọi `h_1(k)` là vị trí băm ban đầu của khóa `k`, với:

\[
0 \le h_1(k) < m.
\]

Nếu ô `h_1(k)` đã bị chiếm bởi khóa khác, ta phải xem ô tiếp theo. Một **hàm thăm dò** được viết tổng quát là:

\[
p(k,i)\in\{0,1,\ldots,m-1\},\qquad i=0,1,2,\ldots
\]

Trong đó `i` là lần thử thứ `i+1`, vì `i=0` biểu diễn lần thử đầu tiên. Một quy ước phổ biến là `p(k,0)=h_1(k)`.

**Bất biến tìm kiếm:** nếu khóa `k` đang nằm trong bảng, phép tìm `k` phải tái tạo **đúng chuỗi vị trí** được sử dụng khi chèn nó và không dừng trước ô chứa khóa.

**Bất biến duy nhất:** hai cặp có khóa bằng nhau không được đồng thời tồn tại như hai mục độc lập trong một map.

**Bất biến vị trí:** một mục đang tồn tại chỉ được đặt tại ô thuộc chuỗi thăm dò của chính khóa đó, tính theo số bucket và công thức hiện hành.

### 1.1. Hệ số tải và số ô có thể sử dụng

Gọi `n` là số ô đang chứa cặp hợp lệ và `m` là số ô trong bảng. Hệ số tải (*load factor*) là:

\[
\alpha=\frac{n}{m}.
\]

Với địa chỉ mở, về mặt lưu trữ phải có `n\le m`, tức `\alpha\le1`; tuy nhiên bảng gần đầy có thể phải thăm dò rất nhiều lần và một số phương pháp không thể tới mọi ô.

Nếu có `d` tombstone, cần phân biệt:

- **Tải đang hoạt động:** `n/m`, tính các ô OCCUPIED.
- **Mức ô đã từng được sử dụng:** `(n+d)/m`, ảnh hưởng tới khả năng gặp EMPTY và độ dài thăm dò của những phép tìm thất bại.

Một bảng có ít khóa nhưng rất nhiều tombstone vẫn có thể dò lâu. Các cài đặt thực tế có thể phải **rehash** để loại dấu xóa, kể cả khi `n/m` nhỏ.

## 2. Vì sao công thức thăm dò quyết định tính đúng?

Giả sử một bảng có 11 ô, chỉ ba ô đang được dùng. Nếu công thức thăm dò chỉ đi tới **một tập con** các ô và toàn bộ tập con đó đã đầy, thuật toán có thể **không chèn được** một khóa mới, dù còn nhiều ô trống ở nơi khác.

Sơ đồ khái niệm:

```text
Chỉ số:   0  1  2  3  4  5  6  7  8  9  10
Ô:       [-][-][X][X][-][-][X][-][-][-][-]
                  ↑  ↑        ↑
Một chuỗi có thể chỉ lặp đi lặp lại các vị trí đã đánh X.
Các ô khác vẫn trống nhưng không bao giờ được thử.
```

Vì thế, cần phân biệt:

1. **Số ô thực sự trống** trong toàn bảng.
2. **Số ô phân biệt mà chuỗi thăm dò có thể ghé thăm**.
3. **Thứ tự thăm dò** được dùng nhất quán cho `insert`, `find` và `delete`.
4. **Điều kiện dừng:** tìm thấy khóa, gặp EMPTY hợp lệ hoặc đã thử đủ số bước để biết không còn vị trí mới thích hợp.

Một công thức sinh chỉ số hợp lệ trong `[0,m)` **chưa đủ** để đảm bảo nó đi qua tất cả các chỉ số. Chứng minh khả năng bao phủ là một phần quan trọng khi thiết kế địa chỉ mở.

## 3. Tham chiếu: thăm dò tuyến tính

Trước khi xét bậc hai và băm kép, hãy nhắc lại thăm dò tuyến tính (*linear probing*):

\[
p(k,i)=(h_1(k)+i)\bmod m.
\]

Ví dụ `m=7` và `h_1(k)=4`:

```text
i:       0  1  2  3  4  5  6
p(k,i):  4  5  6  0  1  2  3
```

Trong `m` lần thử đầu, mỗi chỉ số xuất hiện **đúng một lần** vì cộng lần lượt `0,1,\ldots,m-1` modulo `m`. Đây là một **chu kỳ đầy đủ** (*full cycle*), bất kể `m` có là số nguyên tố hay không.

Nhược điểm thường gặp là **kết cụm sơ cấp (primary clustering)**: các đoạn ô liên tiếp đã chiếm có xu hướng kéo dài khi nhiều khóa băm vào cùng đoạn đó.

Thăm dò bậc hai và băm kép tìm cách thay đổi đường đi giữa các ô để giảm một số kiểu kết cụm. Đổi lại, ta phải kiểm soát **chu kỳ và điều kiện bao phủ** cẩn thận hơn.

## 4. Thăm dò bậc hai: công thức tổng quát

Một dạng phổ biến của quadratic probing là:

\[
p(k,i)=\big(h_1(k)+c_1i+c_2i^2\big)\bmod m,
\]

với `c_1` và `c_2` là các hằng số được lựa chọn theo chính sách của bảng. `i` bắt đầu từ 0.

Trường hợp đơn giản thường dùng trong bài học là:

\[
p(k,i)=\big(h_1(k)+i^2\big)\bmod m.
\]

Khoảng cách giữa hai chỉ số thử không cố định:

```text
i          = 0, 1, 2, 3, 4, 5, ...
i²         = 0, 1, 4, 9, 16, 25, ...
p(k, i)    = (h1 + i²) mod m
```

Vì `i²` tăng nhanh rồi lấy modulo, đường thăm dò không phải một đoạn tuyến tính liên tiếp. Tuy nhiên, **không được suy rằng đường đi chắc chắn thăm hết `m` ô**.

### 4.1. Ví dụ cụ thể với `m=11`

Giả sử `m=11` và `h_1(k)=2`. Tính từng bước:

| `i` | `i²` | `i² mod 11` | `p(k,i)=(2+i²) mod 11` |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 2 |
| 1 | 1 | 1 | 3 |
| 2 | 4 | 4 | 6 |
| 3 | 9 | 9 | 0 |
| 4 | 16 | 5 | 7 |
| 5 | 25 | 3 | 5 |
| 6 | 36 | 3 | 5 — **lặp lại** |
| 7 | 49 | 5 | 7 — lặp lại |
| 8 | 64 | 9 | 0 — lặp lại |
| 9 | 81 | 4 | 6 — lặp lại |
| 10 | 100 | 1 | 3 — lặp lại |

Trong `11` lượt thử, chỉ có **6 vị trí phân biệt**:

```text
2 → 3 → 6 → 0 → 7 → 5 → 5 → 7 → 0 → 6 → 3 → ...

Các ô không xuất hiện: 1, 4, 8, 9, 10.
```

Nếu sáu khóa khác nhau cùng có `h_1(k)=2` đã chiếm đủ các vị trí `2,3,6,0,7,5`, thì **khóa thứ bảy có cùng điểm bắt đầu không thể chèn** bằng công thức này, dù bảng vẫn còn **5 ô trống**.

Đây là phản ví dụ trực tiếp cho nhận định “số bucket là số nguyên tố thì mọi quadratic probing tự động thăm hết bảng”. Với công thức `i²`, **số nguyên tố chỉ giúp ta chứng minh một giới hạn bao phủ cụ thể**, không tạo chu kỳ đầy đủ.

### 4.2. Tại sao `i²` modulo số nguyên tố lẻ chỉ có khoảng nửa số vị trí?

Gọi `p` là **số nguyên tố lẻ**. Ta xét các giá trị:

\[
0^2,1^2,2^2,\ldots,\left(\frac{p-1}{2}\right)^2\pmod p.
\]

Chúng **đôi một khác nhau**. Chứng minh:

Nếu `i² ≡ j² (mod p)` với `0\le i<j\le (p-1)/2` thì:

\[
p\mid (j^2-i^2)=(j-i)(j+i).
\]

Vì `p` nguyên tố nên `p` phải chia `j-i` hoặc `j+i`. Nhưng:

```text
0 < j-i < p
0 < j+i <= p-1
```

nên không thể xảy ra. Vì thế có đúng **`(p+1)/2` giá trị bình phương phân biệt** trong modulo `p`, tính cả 0.

Với các `i` còn lại, `(p-i)^2 ≡ i^2 (mod p)`, nên chỉ tạo ra giá trị đã xuất hiện. Do cộng thêm `h_1(k)` chỉ dịch các vị trí modulo `p`, chuỗi:

\[
(h_1(k)+i^2)\bmod p
\]

cũng chỉ thăm **`(p+1)/2` ô phân biệt**, chứ không phải `p` ô.

### 4.3. Điều kiện bảo đảm tìm được một ô chưa chiếm

Đặt `m=p` là số nguyên tố lẻ, dùng `p(k,i)=(h_1(k)+i^2)\bmod p`. Mỗi khóa có ít nhất `(p+1)/2` vị trí phân biệt trong `(p+1)/2` lần dò đầu.

Nếu trước khi chèn **toàn bảng đang có không quá `(p-1)/2` ô OCCUPIED**, thì trong những vị trí mà khóa mới thử, **ít nhất một ô không OCCUPIED**. Do đó, phép chèn có thể sử dụng một ô EMPTY hoặc một tombstone tái sử dụng được.

Cách diễn đạt thường thấy là cần giữ **hệ số tải nhỏ hơn 1/2** cho phương án này:

\[
\alpha=\frac{n}{p}<\frac12.
\]

Cẩn thận với tiền điều kiện: kết luận dựa trên **số ô đang chứa mục hợp lệ**, giả định các tombstone có thể được tận dụng đúng cách. Nếu cài đặt **không tái sử dụng tombstone**, các dấu xóa có thể khiến thao tác thất bại dù `n/p` nhỏ.

Khi số mục hiện có vượt ngưỡng nửa bảng, ta không còn bảo đảm sẽ tìm thấy một ô dùng được **trong chuỗi thăm dò của mọi khóa**, dù tổng số ô trống toàn bảng còn nhiều.

**Không được khái quát điều kiện này cho mọi bộ `(c_1,c_2,m)`.** Chứng minh ở trên áp dụng cho công thức đặc biệt `h_1+i²` với `p` nguyên tố lẻ. Công thức có hệ số khác phải được phân tích riêng.

### 4.4. Nếu `m` không phải số nguyên tố?

Ví dụ `m=8` và dùng `i²`:

```text
i:            0 1 2 3 4 5 6 7
i² mod 8:     0 1 4 1 0 1 4 1
```

Chỉ ba độ lệch `0,1,4` được tạo ra. Với `h_1=2`, các vị trí phân biệt chỉ là `2,3,6`. Nếu ba ô này đã chiếm, chèn thêm khóa cùng home thất bại dù bảng còn năm ô trống.

Như vậy, lựa chọn `m` ảnh hưởng trực tiếp tới chu kỳ của công thức. Không thể đổi kích thước bảng tùy ý rồi giữ nguyên giả định bao phủ.

## 5. Một biến thể bậc hai có thể thăm đủ bảng

Không phải **mọi** phương án quadratic probing đều chỉ thăm nửa bảng. Một công thức đặc biệt sử dụng **số tam giác (triangular numbers)**:

\[
T_i=\frac{i(i+1)}{2},
\qquad
p(k,i)=\big(h_1(k)+T_i\big)\bmod m.
\]

Nếu chọn `m=2^r` với `r\ge1`, các giá trị `T_0,T_1,\ldots,T_{m-1}` modulo `m` **đôi một khác nhau**. Do đó, công thức này có thể duyệt **toàn bộ `m` ô trước khi lặp lại**, tức có full cycle.

Ví dụ `m=8`:

| `i` | `T_i = i(i+1)/2` | `T_i mod 8` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 3 | 3 |
| 3 | 6 | 6 |
| 4 | 10 | 2 |
| 5 | 15 | 7 |
| 6 | 21 | 5 |
| 7 | 28 | 4 |

Chuỗi độ lệch là:

```text
0 → 1 → 3 → 6 → 2 → 7 → 5 → 4
```

Tám độ lệch đều khác nhau. Cộng cùng `h_1` modulo 8 cũng chỉ hoán vị các ô này, nên mọi khóa đều có thể tới cả tám ô.

### 5.1. Phác thảo lý do toán học

Xét `0\le i<j<m=2^r`. Hiệu hai số tam giác là:

\[
T_j-T_i=\frac{(j-i)(i+j+1)}{2}.
\]

Hai số `j-i` và `i+j+1` **trái tính chẵn lẻ**:

- Nếu `j-i` chẵn thì `i+j+1` lẻ. Khi chia tích cho 2, số mũ của thừa số 2 còn lại **nhỏ hơn `r`**, do `0<j-i<2^r`.
- Nếu `j-i` lẻ thì `i+j+1` chẵn, và `0<i+j+1<2^{r+1}`. Khi chia cho 2, phần kết quả cũng chứa **ít hơn `r` thừa số 2**.

Vì vậy, `T_j-T_i` không chia hết cho `2^r`, nên `T_i` và `T_j` không đồng dư modulo `m`. Chúng là `m` độ lệch phân biệt.

**Điểm phải nhớ:** đây là bảo đảm của **cặp công thức và kích thước bảng** `(T_i, m=2^r)`. Không được dùng kết quả này để kết luận `i² mod 2^r` cũng có full cycle, hoặc bất kỳ đa thức bậc hai nào đều có full cycle.

### 5.2. Điều kiện bảo đảm không đồng nghĩa hiệu năng luôn tốt

Nếu có full cycle, thuật toán có thể tìm tới một ô trống **khi bảng còn ô trống**, miễn là được phép thử đủ `m` vị trí và không có quy tắc dừng sai. Tuy nhiên, nếu hệ số tải gần 1, số lượt dò có thể rất lớn. Một bảng được thiết kế tốt vẫn cần **ngưỡng tải và chiến lược rehash** để đảm bảo hiệu năng mong muốn.

## 6. Băm kép: dùng một bước nhảy thứ hai

**Double hashing** kết hợp hai hàm:

\[
p(k,i)=\big(h_1(k)+i\cdot h_2(k)\big)\bmod m.
\]

Trong đó:

- `h_1(k)` chọn điểm bắt đầu.
- `h_2(k)` chọn **bước nhảy** giữa hai lần thử.
- `i=0,1,\ldots` là chỉ số lần thăm dò.
- `h_2(k)` phải khác 0 modulo `m`, nếu không chỉ số không thay đổi.

Ví dụ với `m=11`, `h_1(k)=2` và `h_2(k)=4`:

```text
i:       0   1   2   3   4   5   6   7   8   9  10
p(k,i):  2   6  10   3   7   0   4   8   1   5   9
```

Chuỗi này thăm đủ **11 ô** trước khi trở lại vị trí 2.

Khác với linear probing bước nhảy 1 cho mọi khóa, double hashing có thể khiến hai khóa cùng `h_1` nhưng khác `h_2` đi theo **hai đường thăm dò khác nhau**, giảm kiểu kết cụm thứ cấp thường gặp ở một số phương pháp khác.

### 6.1. Định lý chu kỳ: `m / gcd(h_2(k), m)`

Đặt `d=h_2(k)`. Sau `t` bước, chuỗi quay lại điểm bắt đầu khi:

\[
t\,d\equiv0\pmod m.
\]

Giá trị `t` dương nhỏ nhất thỏa điều kiện này là:

\[
L=\frac{m}{\gcd(d,m)}.
\]

Do đó, **số vị trí phân biệt trong một chu kỳ double hashing** là:

\[
\boxed{\text{cycle length}=\frac{m}{\gcd(h_2(k),m)}}.
\]

Để thăm được **tất cả `m` ô**, cần và đủ:

\[
\boxed{\gcd(h_2(k),m)=1}.
\]

Hai số `h_2(k)` và `m` khi đó được gọi là **nguyên tố cùng nhau** (*coprime*).

### 6.2. Phản ví dụ: bảng có ô trống nhưng bước nhảy không phù hợp

Chọn `m=12`, `h_1(k)=1` và `h_2(k)=4`:

```text
p(k,0) = 1
p(k,1) = 5
p(k,2) = 9
p(k,3) = 1  ← lặp lại
```

Vì `gcd(4,12)=4`, chu kỳ chỉ có `12/4=3` vị trí. Nếu các ô `1,5,9` đã đầy, khóa mới không thể chèn được qua chuỗi này dù **9 ô khác còn trống**.

Đổi sang `h_2(k)=5`:

```text
gcd(5,12) = 1

1 → 6 → 11 → 4 → 9 → 2 → 7 → 0 → 5 → 10 → 3 → 8
```

Ta thăm đủ 12 ô trước khi lặp lại. Chỉ thay bước nhảy từ 4 sang 5 đã đổi hoàn toàn **tính bao phủ**.

### 6.3. Những cách chọn kích thước bảng và hàm bước nhảy

**Cách 1 — `m` là số nguyên tố:**

Chọn số nguyên tố `m>2` và thiết kế:

\[
h_2(k)=1+\big(h_{\text{secondary}}(k)\bmod(m-1)\big).
\]

Khi đó `h_2(k)` luôn thuộc `\{1,\ldots,m-1\}`. Do `m` nguyên tố, mọi bước nhảy này đều nguyên tố cùng nhau với `m`. Chuỗi thăm dò của mọi khóa vì thế **đủ `m` vị trí**.

**Cách 2 — `m=2^r`:**

Đảm bảo `h_2(k)` là **số lẻ** trong `[1,m-1]`. Một số lẻ luôn nguyên tố cùng nhau với lũy thừa của 2, nên full cycle được bảo đảm.

**Cách 3 — `m` bất kỳ:**

Có thể tính `gcd(d,m)` và chỉ chấp nhận những bước nhảy `d` thỏa `gcd(d,m)=1`. Tuy nhiên, cách sinh bước nhảy cần được thiết kế ổn định, không phải chọn ngẫu nhiên lại mỗi lần tìm.

**Không bao giờ chọn `h_2(k)=0` modulo `m`.** Khi đó mọi `p(k,i)` đều là `h_1(k)`, và chuỗi chỉ thăm một ô.

### 6.4. Hai hàm phải nhất quán

Với một khóa chưa bị xóa và chưa rehash, `h_1(k)` và `h_2(k)` phải tái tạo cùng kết quả giữa các lần tìm, thêm và xóa. Không thể chọn bước nhảy ngẫu nhiên **mới mỗi lần `get`**: khóa đã được chèn ở một đường dò trước đó có thể không còn tìm thấy.

Khi **rehash** sang số ô `m'` khác, cả điểm bắt đầu và bước nhảy có thể thay đổi, nên phải **đưa lại từng khóa** vào vị trí hợp lệ của bảng mới.

Đồng thời, nếu hai khóa được coi bằng nhau theo `==` thì quy tắc hash phải nhất quán với equality. Một đối tượng thay đổi các thuộc tính quyết định hash trong lúc còn là khóa có thể làm mất khả năng tra cứu.

## 7. Đặt hai phương pháp cạnh nhau

| Tiêu chí | Quadratic `h_1+i²` | Quadratic `h_1+T_i`, `m=2^r` | Double hashing |
|---|---|---|---|
| Công thức | `(h_1+i²) mod m` | `(h_1+i(i+1)/2) mod m` | `(h_1+i\,h_2) mod m` |
| Điều kiện bao phủ | Với `m=p` nguyên tố lẻ: chỉ `(p+1)/2` ô phân biệt. | Thăm toàn bộ `m` ô với `m` là lũy thừa của 2. | Thăm toàn bộ `m` ô **khi và chỉ khi `gcd(h_2,m)=1`**. |
| Điều kiện chèn bảo đảm | Với `p` nguyên tố lẻ và số ô OCCUPIED `<p/2`, có ô thử dùng được (EMPTY hoặc DELETED). | Nếu còn ô trống/dùng lại được, có thể tìm tới khi thử đủ `m` ô. | Tương tự nếu bước nhảy nguyên tố cùng nhau với `m`. |
| Khóa có cùng `h_1` | Có cùng chuỗi vị trí khi dùng chung hệ số. | Có cùng chuỗi vị trí khi dùng chung công thức. | Có thể đi theo các chuỗi khác nhau nếu `h_2` khác nhau. |
| Nguy cơ kết cụm | Có thể có **secondary clustering** do cùng điểm bắt đầu. | Cũng có thể do chuỗi giống nhau với cùng `h_1`. | Có thể giảm secondary clustering nếu hàm phụ phân bố tốt. |
| Khả năng lặp vị trí sớm | Có, ngay cả với bảng còn nhiều ô trống. | Không trong `m` bước đầu khi chọn đúng điều kiện. | Không trong `m` bước đầu khi `gcd=1`. |
| Công thức cần kiểm tra | `m` và các hệ số quadratic. | Cặp `m=2^r` và `T_i`. | `m` và bước `h_2(k)` của **mọi khóa**. |

**Không có phương pháp nào tự động đạt O(1) trong trường hợp xấu nhất cho mọi dữ liệu.** Bảo đảm bao phủ giúp tránh thất bại logic do chu kỳ thiếu ô; hiệu năng còn phụ thuộc tải, chất lượng băm, phân bố khóa, tombstone và chi phí cache.

### 7.1. Secondary clustering không phải collision

- **Collision:** hai khóa có `h_1` trùng nhau, hoặc đường dò đi vào ô đã chứa khóa khác.
- **Secondary clustering:** nhiều khóa có cùng điểm bắt đầu và dùng **cùng chuỗi thử**, làm các lần chèn/truy cập có xu hướng cạnh tranh trên những vị trí giống nhau.
- **Primary clustering:** các cụm ô liên tiếp như trong linear probing có thể phát triển khi khóa băm vào những vị trí gần cụm đó.

Double hashing không loại bỏ mọi collision. Nó chỉ thay đổi quy luật dò để các khóa có thể tránh đi chung một đường nếu bước phụ khác nhau.

## 8. Chèn, tìm, xóa: bất biến chung phải giữ

### 8.1. Tìm khóa

Một thuật toán tìm hợp lệ thực hiện:

```text
find(key):
    for i từ 0 đến giới hạn thăm dò:
        idx = p(key, i)
        if table[idx] == EMPTY:
            return NOT_FOUND
        if table[idx] == DELETED:
            continue
        if table[idx].key == key:
            return table[idx].value
    return NOT_FOUND
```

Dừng khi gặp EMPTY là hợp lệ **nếu thuật toán chèn từ đầu đã đặt khóa vào vị trí đầu tiên có thể dùng theo cùng một chuỗi**, và việc xóa **không biến một vị trí đã dùng giữa đường thành EMPTY**.

Nếu công thức có chu kỳ ngắn, thuật toán cũng phải có giới hạn lần dò; không được chạy vòng lặp vô hạn chỉ vì bảng vẫn còn ô trống ở nơi không thể tới.

### 8.2. Chèn và cập nhật giá trị

Một phiên bản an toàn khi có tombstone:

1. Tính chuỗi `p(key,i)`.
2. Ghi nhớ **vị trí DELETED đầu tiên** trong chuỗi, nếu có.
3. Nếu gặp một khóa bằng `key` đang OCCUPIED: **cập nhật value**, không tạo khóa trùng.
4. Nếu gặp EMPTY: kết luận khóa chưa tồn tại, chèn ở DELETED đã ghi nhớ hoặc chính EMPTY đó.
5. Nếu đã thử đủ chu kỳ mà chưa gặp EMPTY: có thể dùng DELETED đã ghi nhớ; nếu không có ô dùng được, phải **rehash/tăng bảng** hoặc báo thất bại.

Không được chèn ngay vào tombstone đầu tiên mà **bỏ qua việc tìm khóa trùng nằm phía sau nó**: điều đó có thể tạo hai bản ghi cùng khóa và phá invariant map.

### 8.3. Vì sao xóa phải để lại tombstone?

Giả sử ba khóa khác nhau có cùng `h_1=2`, dùng thăm dò bậc hai `i²` với `m=11`:

```text
Khóa A ở ô 2, khóa B ở ô 3, khóa C ở ô 6.

Chuỗi tìm của C:
2 (A) → 3 (B) → 6 (C).
```

Nếu xóa B và đặt **ô 3 thành EMPTY**, tìm C sẽ gặp EMPTY tại ô 3 và có thể trả **không tìm thấy**, dù C vẫn nằm ở ô 6.

Đúng hơn, đặt ô 3 thành **DELETED**:

```text
2 (A) → 3 (DELETED) → 6 (C)
          ↑
       vẫn tiếp tục dò
```

Bây giờ phép tìm C vẫn thành công. Khi chèn khóa mới, ô 3 có thể được tái sử dụng sau khi đã kiểm tra không có bản khóa trùng về sau.

Một số triển khai địa chỉ mở có thuật toán **xóa bằng dịch/bù** thay cho tombstone, nhưng phải chứng minh đường tìm kiếm sau xóa vẫn đúng. Không thể dùng quy tắc “xóa là cho ô rỗng” tùy tiện.

### 8.4. Khi nào nên rehash?

Một số tình huống:

- Hệ số tải sắp vượt ngưỡng được thiết kế cho chuỗi probing (ví dụ dưới 1/2 với dạng `i²` modulo số nguyên tố).
- Bảng gần đầy nên số bước dò tăng mạnh dù chuỗi có full cycle.
- Quá nhiều tombstone khiến phép tìm thất bại phải đi qua nhiều ô DELETED.
- Kích thước `m` thay đổi, nên các chuỗi `p(k,i)` cũng thay đổi.

Rehash cần **tái chèn từng mục đang hoạt động** vào bảng mới bằng công thức thích hợp; không được sao chép mù vị trí cũ sang vị trí mới. Đồng thời loại bỏ tombstone không còn giá trị.

## 9. Cài đặt Python minh họa hai chiến lược

Ví dụ dưới xây một map địa chỉ mở dùng hai chế độ:

- `"quadratic"`: `(h_1+i²) mod p`, bảng có `p` nguyên tố lẻ và chỉ cho tải dưới 1/2 trước khi chèn.
- `"double"`: `(h_1+i\,h_2) mod p`, dùng `h_2` thuộc `[1,p-1]` để bảo đảm `gcd(h_2,p)=1`.

Để đơn giản hóa chính sách tăng capacity, cả hai chế độ đều dùng ngưỡng **không quá khoảng một nửa** số ô. Với double hashing có full cycle, ngưỡng này là lựa chọn hiệu năng của ví dụ, **không phải điều kiện toán học bắt buộc** để có thể chèn khi bảng còn ô trống.

### 9.1. Mã đầy đủ

```python
_EMPTY = object()
_DELETED = object()


def prime_at_least(number: int) -> int:
    """Trả về số nguyên tố >= max(3, number)."""
    candidate = max(3, number)
    while True:
        divisor = 2
        prime = True
        while divisor * divisor <= candidate:
            if candidate % divisor == 0:
                prime = False
                break
            divisor += 1
        if prime:
            return candidate
        candidate += 1


class OpenAddressingMap:
    def __init__(self, strategy: str = "quadratic", capacity: int = 11):
        if strategy not in ("quadratic", "double"):
            raise ValueError("strategy phải là 'quadratic' hoặc 'double'")
        self.strategy = strategy
        self._slots = [_EMPTY] * prime_at_least(capacity)
        self._size = 0
        self._deleted = 0

    def _indices(self, key):
        m = len(self._slots)
        start = hash(key) % m

        if self.strategy == "quadratic":
            for i in range(m):
                yield (start + i * i) % m
        else:
            # m nguyên tố; bước thuộc [1, m-1], nên gcd(step,m)=1.
            step = 1 + hash((key, "secondary")) % (m - 1)
            for i in range(m):
                yield (start + i * step) % m

    def _locate(self, key):
        """Trả về (index, found). index có thể None nếu không có ô dùng được."""
        first_deleted = None

        for index in self._indices(key):
            entry = self._slots[index]

            if entry is _EMPTY:
                # Nếu trước đó thấy tombstone, có thể dùng lại nó.
                if first_deleted is not None:
                    return first_deleted, False
                return index, False

            if entry is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            existing_key, _ = entry
            if existing_key == key:
                return index, True

        # Hết giới hạn dò: tìm đủ khóa trùng trước khi tái dùng tombstone.
        return first_deleted, False

    def _rehash(self, proposed_capacity: int):
        old_entries = [
            entry
            for entry in self._slots
            if entry is not _EMPTY and entry is not _DELETED
        ]

        self._slots = [_EMPTY] * prime_at_least(proposed_capacity)
        self._size = 0
        self._deleted = 0

        for key, value in old_entries:
            index, found = self._locate(key)
            assert index is not None and not found
            self._slots[index] = (key, value)
            self._size += 1

    def put(self, key, value):
        index, found = self._locate(key)
        if found:
            self._slots[index] = (key, value)
            return

        # Với p lẻ, không cho số mục đang hoạt động đạt p/2.
        # Đồng thời tránh bảng quá tải/tốn nhiều bước dò.
        if 2 * (self._size + 1) >= len(self._slots):
            self._rehash(2 * len(self._slots) + 1)
            index, found = self._locate(key)

        if index is None:
            # Phòng vệ nếu thay đổi quy tắc probing trong tương lai.
            self._rehash(2 * len(self._slots) + 1)
            index, found = self._locate(key)
            if index is None:
                raise RuntimeError("Không tìm được ô chèn hợp lệ")

        if self._slots[index] is _DELETED:
            self._deleted -= 1

        self._slots[index] = (key, value)
        self._size += 1

    def get(self, key):
        index, found = self._locate(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def contains_key(self, key):
        _, found = self._locate(key)
        return found

    def discard(self, key):
        index, found = self._locate(key)
        if not found:
            return False

        self._slots[index] = _DELETED
        self._size -= 1
        self._deleted += 1
        return True

    def items(self):
        for entry in self._slots:
            if entry is not _EMPTY and entry is not _DELETED:
                yield entry

    def __len__(self):
        return self._size
```

**Những điểm thiết kế đáng chú ý:**

1. `_EMPTY` và `_DELETED` là hai **sentinel riêng**, dùng so sánh danh tính `is`. Bởi vậy, khóa `None` hoặc value `None` vẫn có thể hợp lệ.
2. `_locate` phải duyệt qua DELETED để tìm khóa đang tồn tại trước khi chọn ô chèn.
3. Với quadratic `i²` trên bảng có `p` nguyên tố lẻ, mã tăng bảng trước khi lần thêm mới có thể vượt ngưỡng khoảng 1/2.
4. Với double hashing, `step` luôn khác 0 và nguyên tố cùng nhau với `m`.
5. `_indices` có giới hạn `m` bước để **không có vòng lặp vô hạn**, kể cả khi các chỉ số lặp ở dạng quadratic.
6. Khi rehash, các khóa được đưa vào lại bằng **hàm probing của bảng mới**; tombstone cũ không được chuyển theo.
7. Đây là cài đặt phục vụ học thuật, không có đảm bảo về đồng thời, rollback khi `hash`/`__eq__` của khóa tự định nghĩa ném ngoại lệ, hay bảo vệ trước các đầu vào cố ý tạo xung đột.

### 9.2. Thử collision, xóa và chèn lại

Để ép nhiều khóa khác nhau có **cùng mã băm**, ta định nghĩa một kiểu khóa như sau:

```python
class CollidingKey:
    def __init__(self, number):
        self.number = number

    def __hash__(self):
        return 17  # Mọi khóa cố ý cùng hash.

    def __eq__(self, other):
        return (
            isinstance(other, CollidingKey)
            and self.number == other.number
        )


for strategy in ("quadratic", "double"):
    table = OpenAddressingMap(strategy, capacity=11)

    for i in range(12):
        table.put(CollidingKey(i), i * 10)

    assert len(table) == 12
    assert all(table.get(CollidingKey(i)) == i * 10
               for i in range(12))

    # Cập nhật khóa bằng nhau, không nhân đôi.
    table.put(CollidingKey(4), 999)
    assert table.get(CollidingKey(4)) == 999
    assert len(table) == 12

    # Xóa bằng tombstone, rồi chèn lại khóa bằng nhau.
    assert table.discard(CollidingKey(4))
    assert not table.contains_key(CollidingKey(4))
    table.put(CollidingKey(4), 444)
    assert table.get(CollidingKey(4)) == 444
    assert len(table) == 12

    assert sorted(k.number for k, value in table.items()) == list(range(12))
```

Trong kiểm thử này, các khóa có cùng hash nhưng khác giá trị `number` vẫn phải được lưu **độc lập**. Nhờ kiểm tra `__eq__`, phép cập nhật `CollidingKey(4)` không tạo một bản sao khóa 4 mới. Rehash diễn ra khi đủ số khóa được thêm.

Một hash phụ sinh từ cùng mã băm của đối tượng có thể vẫn tạo **cùng bước nhảy** cho những khóa cố ý có hash giống nhau. Điều đó không làm sai tính đúng của double hashing vì bước vẫn coprime với `m`, nhưng có thể giảm lợi ích tránh kết cụm. Cần phân biệt **bảo đảm chu kỳ** với **chất lượng phân bố của hàm băm thứ hai**.

### 9.3. Một thử nghiệm ngắn về số lượng vị trí phân biệt

```python
from math import gcd


def quadratic_positions(home, m):
    return [(home + i * i) % m for i in range(m)]


def triangular_positions(home, m):
    return [(home + i * (i + 1) // 2) % m for i in range(m)]


def double_hash_positions(home, step, m):
    return [(home + i * step) % m for i in range(m)]


assert len(set(quadratic_positions(2, 11))) == 6
assert len(set(quadratic_positions(2, 8))) == 3
assert len(set(triangular_positions(2, 8))) == 8

assert len(set(double_hash_positions(1, 4, 12))) == 3
assert len(set(double_hash_positions(1, 5, 12))) == 12

for step in range(1, 12):
    assert len(set(double_hash_positions(0, step, 12))) == 12 // gcd(step, 12)
```

Các kiểm tra này chỉ xác nhận **các ví dụ hữu hạn**. Bảo đảm tổng quát phải dựa trên chứng minh toán học hoặc các định lý tương ứng, không chỉ vào một vài trường hợp test.

## 10. Tìm thành công, tìm thất bại và giới hạn số bước

Một bảng băm có thể chạy rất nhanh khi tìm thấy khóa sớm nhưng chậm nếu khóa vắng mặt.

### 10.1. Tìm thành công

Nếu khóa nằm ở lượt dò thứ `r`, tìm kiếm phải kiểm tra các ô đi trước theo cùng chuỗi để tới đúng vị trí của khóa. Khi ít collision và tải được kiểm soát, `r` thường nhỏ. Nhưng trường hợp xấu nhất vẫn có thể dài tới một tỷ lệ lớn của `m`.

### 10.2. Tìm thất bại

Nếu gặp **EMPTY** theo chuỗi hợp lệ, ta có thể dừng vì nếu khóa từng được chèn theo quy tắc đó và chưa bị xóa, nó phải nằm **trước** ô EMPTY đầu tiên.

Tuy nhiên, nếu đường dò chứa nhiều tombstone, phải tiếp tục kiểm tra. Với bảng rất nhiều dấu xóa, tìm khóa không tồn tại có thể cần gần hết **chu kỳ thăm dò**. Do đó, không được chỉ dùng tải OCCUPIED để dự đoán số bước tìm thất bại.

### 10.3. Phải giới hạn vòng lặp

Với `m` ô, một cài đặt an toàn thường giới hạn tối đa `m` lượt thử cho một chuỗi. Nếu công thức có full cycle, `m` lượt đủ để xem hết mọi ô. Với công thức quadratic `i²` không full cycle, `m` lượt **không tăng thêm khả năng bao phủ** sau khi các giá trị bắt đầu lặp, nhưng giới hạn đó vẫn tránh chạy vô hạn.

Một phiên bản tối ưu có thể dừng khi phát hiện **đã quay lại một vị trí hoặc lặp chu kỳ**, nếu chứng minh được điều kiện dừng không làm bỏ qua ô còn cần thăm. Với `i²`, việc một vị trí trùng xuất hiện ở lượt nào đó không nhất thiết có nghĩa mọi lượt sau đều chỉ là lặp của toàn bộ chuỗi trước; vì vậy không được tùy tiện dừng ngay ở lần trùng đầu tiên mà chưa phân tích công thức.

### 10.4. Cận thời gian

Trong mô hình một lần tính hash và một lần kiểm tra ô tốn O(1):

| Tác vụ | Khi phân bố tốt và tải được kiểm soát | Trường hợp xấu nhất |
|---|---|---|
| `find/get` | Thường O(1) kỳ vọng, với giả định về phân bố chuỗi dò. | O(m), tức O(n) nếu `m=Θ(n)`. |
| `put` không rehash | Thường O(1) kỳ vọng. | O(m), hoặc thất bại nếu chuỗi không tới ô trống và không có chiến lược xử lý. |
| `delete` bằng tombstone | Chi phí tìm khóa, thường O(1) kỳ vọng. | O(m). |
| Rehash toàn bộ bảng | Không phải thao tác hằng số. | O(n+m') trong mô hình khởi tạo `m'` ô và chèn lại `n` mục, nếu tổng công dò được kiểm soát; có thể cao hơn với hashing tệ. |
| Bộ nhớ của bảng | O(m) ô, cộng metadata. | O(m); khi rehash có thể cần cùng lúc bảng cũ và mới. |

**Lưu ý:** “O(1) kỳ vọng” cần những giả định phù hợp về hàm băm và mức tải; chỉ riêng tính full cycle không tự chứng minh các kỳ vọng cụ thể. Đặc biệt, với tải cao hoặc khóa bị chọn để gây collision, hiệu năng có thể suy giảm nghiêm trọng. Rehash tăng dung lượng theo hệ số giúp phân bổ chi phí mở rộng trên nhiều lần chèn, nhưng không xóa rủi ro xung đột tệ.

## 11. Cân nhắc chọn thông số và chiến lược

### 11.1. Khi dùng `i²` modulo số nguyên tố

- Dùng `p` **nguyên tố lẻ**.
- Biết rằng chuỗi chỉ gồm `(p+1)/2` vị trí phân biệt.
- Giữ tải OCCUPIED dưới khoảng **1/2** và sử dụng tombstone đúng cách để bảo đảm có vị trí chèn.
- Rehash khi cần tăng tải, kể cả khi nhìn thấy nhiều ô trống bên ngoài chuỗi của khóa.
- Không tự chuyển từ `p=11` sang `m=8` mà giữ cùng kết luận về số vị trí.

### 11.2. Khi dùng số tam giác với bảng lũy thừa của 2

- Chọn `m=2^r`.
- Dùng **đúng** `T_i=i(i+1)/2`, không thay tùy tiện bằng `i²`.
- Có thể dựa trên full cycle để tìm tới mọi ô.
- Vẫn cần duy trì tải và xử lý tombstone để hiệu năng không suy giảm.

### 11.3. Khi dùng double hashing

- Kiểm tra `h_2(k) \not\equiv 0 \pmod m`.
- Bảo đảm `\gcd(h_2(k),m)=1` với **mọi khóa hợp lệ**.
- Chọn số nguyên tố và bước trong `[1,m-1]`, hoặc bảng lũy thừa của 2 với bước **lẻ**.
- Dùng hàm băm phụ ổn định và có phân bố hợp lý; tránh để tất cả khóa có cùng home và cùng step nếu mục tiêu là giảm clustering.
- Rehash lại khóa khi thay `m`; không tái sử dụng chỉ số cũ một cách máy móc.

### 11.4. So sánh với chaining và cấu trúc khác

**Separate chaining** có thể lưu một danh sách liên kết hoặc mảng nhỏ trong mỗi bucket. Nó không gặp vấn đề “chuỗi thăm dò không ghé được ô trống” như địa chỉ mở, nhưng bucket dài vẫn làm tìm kiếm chậm, và cấp phát thêm node/bucket có overhead.

**Cây tìm kiếm cân bằng** hỗ trợ tìm/chèn/xóa O(log n) trường hợp xấu nhất theo quan hệ thứ tự, phù hợp khi cần duyệt khóa theo thứ tự hoặc truy vấn khoảng. Hash table thường tối ưu cho tra cứu khóa chính xác với chi phí kỳ vọng thấp, nhưng không tự cung cấp thứ tự.

**Mảng đã sắp** cho binary search O(log n) và truy vấn khoảng hiệu quả nếu dữ liệu đọc nhiều; chèn/xóa giữa thường O(n) do dịch chuyển.

**Stack, queue và heap** cung cấp quy tắc lấy phần tử đặc thù (LIFO, FIFO, ưu tiên), không thay thế trực tiếp thao tác `get(key)`. Trong **đồ thị**, bảng băm hoặc set băm thường được dùng cho tập đỉnh đã thăm và ánh xạ ID → đỉnh; chất lượng băm ảnh hưởng trực tiếp tới chi phí của thuật toán duyệt.

## 12. Những lỗi thường gặp

1. **Tưởng rằng quadratic probing với số nguyên tố luôn full cycle.** Công thức `i² mod p` chỉ sinh `(p+1)/2` vị trí phân biệt khi `p` nguyên tố lẻ.
2. **Dùng lại công thức sau khi đổi kích thước bảng mà không kiểm tra chu kỳ.** `i² mod 8` chỉ có ba độ lệch phân biệt, khác hẳn `i² mod 11`.
3. **Chọn bước double hashing bằng 0.** Mọi lượt chỉ dò lại home, không giải quyết collision.
4. **Không kiểm tra `gcd(step,m)`.** Nếu ước chung lớn hơn 1, chu kỳ chỉ dài `m/gcd` và có thể bỏ qua phần lớn bảng.
5. **Dùng bảng lũy thừa của 2 với bước nhảy chẵn.** Bước chẵn không nguyên tố cùng nhau với `2^r`, nên không thể full cycle.
6. **Nhầm “full cycle” với “tìm/chèn O(1) xấu nhất”.** Đủ vị trí để dò không đảm bảo ít lượt dò khi tải cao.
7. **Bỏ qua ngưỡng tải của dạng `i²`.** Có thể không tìm được ô cần dùng dù còn nhiều ô EMPTY ngoài chuỗi.
8. **Xóa bằng cách đặt EMPTY ngay lập tức.** Có thể cắt đứt đường tìm tới khóa nằm sau vị trí xóa; cần tombstone hoặc thuật toán xóa phù hợp.
9. **Gặp tombstone liền chèn và không tìm tiếp khóa trùng.** Có thể tạo hai mục cho cùng một khóa.
10. **Không giới hạn số lần thăm dò.** Công thức có chu kỳ ngắn sẽ lặp vô hạn nếu ô cần thiết không thể tới.
11. **Thay đổi `h_2` giữa lúc chèn và lúc tìm.** Chuỗi truy vấn không khớp chuỗi chèn, làm khóa bị “mất”.
12. **Chỉ sao chép bảng cũ nguyên vị trí khi resize.** Khi `m` thay đổi, cả home và step/độ lệch modulo thay đổi; phải rehash.
13. **Bỏ qua lượng tombstone.** Một bảng rất ít mục nhưng nhiều dấu xóa vẫn có thể tìm thất bại chậm.
14. **Đánh đồng hash bằng nhau với khóa bằng nhau.** Collision vẫn đòi hỏi so sánh equality; quan hệ equality/hash phải nhất quán.
15. **Dùng Big-O kỳ vọng mà không nói giả định.** Phân bố hash và đối tượng khóa có thể quyết định hiệu năng thực tế; input đối nghịch có thể tạo nhiều collision.
16. **Quên giới hạn kiểu số khi tính `i²` hoặc `i \cdot step`.** Trong ngôn ngữ có số nguyên kích thước cố định, cần phép tính modulo an toàn để tránh overflow làm sai chỉ số.

## 13. Tự kiểm tra

**Câu 1.** Trong bảng `m=11`, quadratic probing dùng `p(k,i)=(2+i²) mod 11`. Sáu chỉ số đầu tiên là gì?

**Đáp án:** `2,3,6,0,7,5`. Lượt tiếp theo cho `i=6` lại về `5`; cả chuỗi chỉ có sáu vị trí phân biệt.

**Câu 2.** Vì sao với `m=11` và công thức `h_1+i²` có thể hết vị trí chèn dù vẫn còn năm ô trống?

**Đáp án:** Mỗi khóa chỉ duyệt sáu vị trí thuộc chuỗi của nó. Nếu cả sáu đã bị chiếm, các ô còn lại không thể tới bằng công thức đó.

**Câu 3.** Với `m=p` nguyên tố lẻ, công thức `h_1+i²` bảo đảm tối thiểu bao nhiêu ô phân biệt?

**Đáp án:** Chính xác `(p+1)/2` ô phân biệt khi xét hết các lượt modulo `p`. Sáu ô với `p=11`.

**Câu 4.** Điều kiện tải nào giúp bảo đảm phép chèn tìm được ô dùng được với dạng `h_1+i² mod p`?

**Đáp án:** Khi `p` nguyên tố lẻ và số ô OCCUPIED trước khi chèn nhỏ hơn `p/2`, trong `(p+1)/2` vị trí phân biệt có ít nhất một ô không OCCUPIED. Cài đặt phải tái sử dụng tombstone đúng cách.

**Câu 5.** Dãy số tam giác `i(i+1)/2` modulo 8 cho những độ lệch nào từ `i=0` tới 7?

**Đáp án:** `0,1,3,6,2,7,5,4` — gồm đủ tám giá trị, nên full cycle với bảng `m=8`.

**Câu 6.** Với double hashing, `m=12` và `step=4`, chu kỳ có bao nhiêu ô?

**Đáp án:** `12/gcd(4,12)=12/4=3` ô. Nếu home là 1, chuỗi là `1,5,9` rồi lặp.

**Câu 7.** Nếu `m=16`, bước nhảy `d=7` có full cycle không? Còn `d=6`?

**Đáp án:** `gcd(7,16)=1` nên `d=7` thăm đủ 16 ô. `gcd(6,16)=2` nên `d=6` chỉ thăm `16/2=8` ô.

**Câu 8.** Nếu chọn `m=13` nguyên tố và `h_2(k)=1+(g(k) mod 12)`, có thể bảo đảm full cycle không?

**Đáp án:** Có, vì `h_2(k)` nằm trong `1..12`, mọi giá trị đó đều nguyên tố cùng nhau với 13. Chuỗi có độ dài 13, dù số bước tìm trung bình còn phụ thuộc phân bố hash.

**Câu 9.** Tại sao khi xóa một ô ở giữa chuỗi dò không được tự chuyển nó thành EMPTY?

**Đáp án:** Một khóa khác nằm phía sau có thể bị tìm kiếm bỏ sót, vì phép tìm dừng ngay khi thấy EMPTY. Dùng tombstone hoặc cơ chế xóa bảo toàn bất biến chuỗi dò.

**Câu 10.** Khi chèn gặp tombstone trước một khóa bằng khóa đang chèn, phải làm gì?

**Đáp án:** Tiếp tục tìm qua các ô sau tombstone. Nếu khóa đã tồn tại, cập nhật value tại ô đó; chỉ dùng lại tombstone nếu xác nhận chưa có khóa trùng trong chuỗi theo quy tắc tìm kiếm.

**Câu 11.** Tại sao hai khóa có cùng `h_1` trong quadratic probing dễ theo cùng đường dò, còn double hashing có thể khác?

**Đáp án:** Với công thức quadratic dùng chung hệ số, đường dò chỉ phụ thuộc `h_1` và `i`. Double hashing còn phụ thuộc `h_2(k)`, nên hai khóa có step khác nhau sẽ thử các ô theo thứ tự khác nhau.

**Câu 12.** Vì sao việc bảo đảm `gcd(step,m)=1` chưa đủ để kết luận mọi thao tác hash map O(1) trong trường hợp xấu nhất?

**Đáp án:** Điều kiện đó chỉ bảo đảm có thể đi qua mọi ô, không ngăn nhiều collision, tải cao, tombstone hoặc một chuỗi tìm rất dài. Trường hợp xấu nhất vẫn có thể phải thử O(m) ô.

## Ghi nhớ

- Trong **open addressing**, phép chèn và phép tìm phải dùng **cùng chuỗi thăm dò**, duy trì trạng thái EMPTY/OCCUPIED/DELETED và có điều kiện dừng hữu hạn.
- Với **quadratic probing `h_1+i² mod p`**, `p` là số nguyên tố lẻ, chuỗi chỉ có **`(p+1)/2` vị trí phân biệt**. Giữ tải đang hoạt động dưới **1/2** giúp bảo đảm tìm được ô chèn có thể sử dụng, với chính sách tombstone đúng.
- Với công thức **số tam giác `h_1+i(i+1)/2 mod 2^r`**, các độ lệch thăm đủ **`2^r` ô** trước khi lặp. Công thức và kích thước bảng phải đi cùng nhau.
- Với **double hashing**, độ dài chu kỳ là **`m/gcd(h_2(k),m)`**. Muốn full cycle phải có **`gcd(h_2(k),m)=1`** cho mọi khóa.
- **Khả năng tới mọi ô không đồng nghĩa hiệu năng luôn nhanh.** Cần kiểm soát hệ số tải, chất lượng băm, tombstone, chiến lược rehash và đánh giá độ phức tạp thời gian/bộ nhớ theo workload thực tế.
