# Thăm dò tuyến tính và hiện tượng kết cụm

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Bảng băm

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **thăm dò tuyến tính (linear probing)** trong bảng băm dùng **địa chỉ mở (open addressing)** khi nhiều khóa cạnh tranh cùng vị trí.
2. Tính đúng **chuỗi vị trí thăm dò** theo công thức tuần hoàn và theo dõi quá trình **thêm, tìm, cập nhật và xóa**.
3. Giải thích **kết cụm chính (primary clustering)**: vì sao các dải ô liên tiếp đang chiếm chỗ ngày càng dài và làm thao tác chậm đi.
4. Phân biệt ba trạng thái **EMPTY / OCCUPIED / DELETED**, chứng minh vì sao tìm kiếm không được dừng ở ô đã xóa, và tránh chèn trùng khóa.
5. Phân tích ảnh hưởng của **hệ số tải (load factor)**, cơ chế **rehash**, điều kiện dừng thăm dò và chi phí **trung bình so với trường hợp xấu nhất**.
6. Cài đặt một bảng băm minh họa bằng Python, kiểm tra bất biến, so sánh với chaining, quadratic probing và double hashing, rồi chọn phương pháp phù hợp.

## 1. Tình huống: khi các khóa muốn vào cùng một ô

Giả sử ứng dụng quản lý mã sản phẩm trong một bảng có **11 ô**, đánh số từ **0 đến 10**. Ta dùng hàm băm minh họa:

~~~text
h(k) = k mod 11
~~~

Các khóa nguyên 15, 26 và 37 đều có cùng vị trí ban đầu:

~~~text
15 mod 11 = 4
26 mod 11 = 4
37 mod 11 = 4
~~~

Khi chèn 15 vào ô 4, ô ấy đã được chiếm. Khóa 26 không thể nằm đồng thời trong ô 4 nếu mỗi ô chỉ chứa một bản ghi. Đây là **va chạm băm (hash collision)**.

Một cách giải quyết va chạm là **thăm dò tuyến tính**: nếu ô dự kiến đã có khóa khác, thử **ô kế tiếp**; nếu ô đó cũng bận, thử tiếp; đi hết bảng thì **quay về đầu**.

~~~text
Chèn 15: thử 4 -> ô 4 trống -> đặt 15 ở 4

Chèn 26: thử 4 -> đã có 15
          thử 5 -> trống -> đặt 26 ở 5

Chèn 37: thử 4 -> đã có 15
          thử 5 -> đã có 26
          thử 6 -> trống -> đặt 37 ở 6

Chỉ số: 0  1  2  3  4   5   6   7   8   9  10
Ô:     .  .  .  .  15  26  37  .   .   .   .
~~~

Đó là ý tưởng trực tiếp của linear probing. Nhưng khi nhiều ô cạnh nhau bị lấp đầy, các khóa đến sau sẽ phải đi qua **cả một dải liên tiếp**. Hiện tượng này là trọng tâm của bài.

## 2. Mô hình bảng băm địa chỉ mở

Một **bảng băm (hash table)** dùng hàm băm để xác định vị trí lưu hoặc tìm khóa. Với **địa chỉ mở**, các bản ghi được giữ ngay trong những ô của bảng; va chạm được xử lý bằng cách thăm dò những ô khác trong **cùng mảng ô**.

Giả sử:

- **m:** Số ô của bảng, còn gọi là capacity.
- **n:** Số khóa còn sống đang lưu, với **0 ≤ n ≤ m**.
- **k:** Khóa cần xử lý.
- **h(k):** Vị trí ban đầu hay **home slot/home bucket**, thuộc miền **0..m−1**.
- **i:** Số bước thăm dò tính từ home slot, bắt đầu ở 0.

Với linear probing, chuỗi vị trí là:

~~~text
p(k, i) = (h(k) + i) mod m,  i = 0, 1, ..., m - 1
~~~

Như vậy, khóa có home slot = 9 trong bảng 11 ô sẽ đi qua:

~~~text
i:             0   1   2   3   4   ...
p(k, i):       9  10   0   1   2   ...
~~~

**Phép mod m** bảo đảm thăm dò **tuần hoàn**, không truy cập ra ngoài mảng. Trong tối đa **m** bước, với m > 0, dãy **h(k), h(k)+1, ...** theo mod m sẽ đi qua mọi chỉ số đúng một lần.

### Ba trạng thái của một ô

Để có thể **xóa** mà không làm sai tìm kiếm, mỗi ô cần được hiểu theo một trong các trạng thái:

| Trạng thái | Ý nghĩa | Tìm kiếm gặp ô này |
| --- | --- | --- |
| **EMPTY** | Chưa có bản ghi nào thuộc chuỗi thăm dò đi qua ô kể từ lần xây/rehash phù hợp | Có thể kết luận khóa không tồn tại và dừng |
| **OCCUPIED** | Đang giữ một khóa cùng giá trị | So khóa; khớp thì tìm thấy, không khớp thì đi tiếp |
| **DELETED / tombstone** | Đã từng có bản ghi ở đây nhưng đã xóa | **Không được dừng**, phải thăm dò tiếp |

**EMPTY không đồng nghĩa DELETED.** Chúng có vai trò khác nhau trong thuật toán tìm kiếm và chèn.

Trong cài đặt chỉ hỗ trợ thêm/tìm mà **không hỗ trợ xóa**, ta có thể dùng hai trạng thái EMPTY/OCCUPIED. Khi có xóa, cần xử lý chuỗi thăm dò bằng tombstone, tái sắp xếp cụm hợp lệ hoặc chiến lược tương đương.

## 3. Quy tắc chèn, tìm, cập nhật và xóa

### 3.1. Thêm khóa mới

Từ **h(k)**, kiểm tra các ô theo thứ tự tuyến tính:

1. Nếu thấy **OCCUPIED với đúng khóa k**, cập nhật giá trị theo hợp đồng map, **không thêm bản ghi trùng**.
2. Nếu thấy **OCCUPIED với khóa khác**, sang ô tiếp theo.
3. Nếu thấy **DELETED**, ghi nhớ vị trí tombstone đầu tiên có thể tái sử dụng, nhưng **tiếp tục tìm** vì khóa k có thể đã tồn tại ở phía sau.
4. Khi gặp **EMPTY**, biết rằng khóa k chưa tồn tại trong chuỗi thăm dò hợp lệ; nếu đã thấy tombstone thì tái sử dụng tombstone đầu tiên, nếu không thì dùng EMPTY.
5. Nếu đã xét đủ **m ô**, bảng không còn ô EMPTY; có thể dùng tombstone đã ghi nhớ, hoặc cần mở rộng/rehash nếu không có chỗ.

Điểm khác so với việc “gặp ô trống là chèn” nằm ở **DELETED**: chèn ngay vào tombstone đầu tiên có thể tạo **hai bản ghi cùng khóa** nếu một bản ghi của khóa ấy còn nằm sau đó.

### 3.2. Tìm khóa

~~~text
find(k):
    for i = 0 .. m-1:
        j = (h(k) + i) mod m
        if table[j] == EMPTY:
            return NOT_FOUND
        if table[j] == DELETED:
            continue
        if table[j].key == k:
            return table[j].value
    return NOT_FOUND
~~~

Tại sao có thể dừng khi gặp **EMPTY**? Nếu k đã được chèn từ cùng home slot và không có thao tác phá bất biến, thuật toán chèn **không thể bỏ qua một EMPTY trên đường đi rồi đặt k ở ô phía sau**. Do đó, EMPTY là bằng chứng an toàn rằng khóa đang tìm không tồn tại.

**Nhưng không thể dừng ở DELETED**, vì trước đây một bản ghi có thể đã lấp ô đó, khiến khóa khác bị đẩy đến ô phía sau. Xóa bản ghi không làm khóa phía sau biến mất.

### 3.3. Cập nhật khóa có sẵn

Với map, nếu k đã tồn tại, **put(k, value_mới)** thay **giá trị** của bản ghi đó. Thao tác này không tạo một khóa thứ hai và không tăng n.

~~~text
put(26, "cũ")
put(26, "mới")

Số khóa 26 trong bảng = 1.
Giá trị tương ứng = "mới".
~~~

### 3.4. Xóa khóa

Quy trình cơ bản với tombstone:

1. Tìm đúng ô chứa khóa.
2. Nếu không tìm thấy, báo không tồn tại theo hợp đồng API.
3. Đánh dấu ô là **DELETED**, không đổi thành EMPTY.
4. Giảm số khóa sống **n** đi 1.

Xóa này tránh dịch chuyển ngay các phần tử khác nhưng để lại tombstone. Về lâu dài, nhiều tombstone khiến thăm dò chậm và cần **rehash**.

## 4. Ví dụ chi tiết: một cụm ô liên tiếp hình thành

Xét lại bảng có **m = 11**, dùng **h(k) = k mod 11**, ban đầu toàn EMPTY. Ta chèn lần lượt:

~~~text
15, 26, 37, 16, 27, 17
~~~

| Lần chèn | Khóa | Home slot h(k) | Ô đã thăm dò | Ô đặt khóa |
| ---: | ---: | ---: | --- | ---: |
| 1 | 15 | 4 | 4 | 4 |
| 2 | 26 | 4 | 4 → 5 | 5 |
| 3 | 37 | 4 | 4 → 5 → 6 | 6 |
| 4 | 16 | 5 | 5 → 6 → 7 | 7 |
| 5 | 27 | 5 | 5 → 6 → 7 → 8 | 8 |
| 6 | 17 | 6 | 6 → 7 → 8 → 9 | 9 |

Trạng thái:

~~~text
Chỉ số:  0    1    2    3    4    5    6    7    8    9   10
         ----------------------------------------------------
Ô:      [.]  [.]  [.]  [.] [15] [26] [37] [16] [27] [17] [.]
                             |-----------------------|
                                  cụm liên tiếp

Home:
15,26,37 -> 4
16,27    -> 5
17       -> 6
~~~

Mặc dù ba nhóm khóa có home slot **4, 5, 6** khác nhau, tất cả cuối cùng nằm trong **một cụm dài từ 4 đến 9**.

### Tìm khóa có tồn tại

Muốn tìm khóa **27**:

~~~text
h(27) = 5
Thăm dò: 5 (26), 6 (37), 7 (16), 8 (27)
=> tìm thấy sau 4 ô.
~~~

Muốn tìm khóa **15**:

~~~text
h(15) = 4
Thăm dò: 4 (15)
=> tìm thấy sau 1 ô.
~~~

Hai khóa trong cùng bảng có thể có **chi phí tìm khác nhau đáng kể**, dù thao tác đều là lookup.

### Tìm khóa không tồn tại

Muốn tìm **38** trước khi chèn khóa ấy:

~~~text
h(38) = 5
5: 26
6: 37
7: 16
8: 27
9: 17
10: EMPTY -> dừng, không tìm thấy
~~~

Phải thăm **6 ô** dù bảng mới chứa **6/11 khóa**. Đây là biểu hiện trực tiếp của chi phí do cụm liên tiếp.

## 5. Hiện tượng kết cụm chính (primary clustering)

**Primary clustering** là việc các ô đã chiếm chỗ tạo thành những **dải liên tiếp**, và việc chèn thêm khiến các dải đó có xu hướng **phát triển, thậm chí nhập vào nhau**.

### Cơ chế hình thành

Với linear probing:

1. Một khóa băm vào ô đã bận, nên được đẩy tới ô trống tiếp theo.
2. Một dải ô liên tiếp đã bận sẽ buộc **bất kỳ khóa nào có home slot nằm trong dải đó** phải đi qua phần còn lại của dải để tìm ô trống.
3. Khóa mới được thêm vào **ngay sau đầu mút của dải**, làm dải dài hơn.
4. Khi hai dải tiến gần và ô trống ở giữa bị lấp, chúng có thể **gộp thành một dải lớn**.

~~~text
Ban đầu:
    [X][X][.] [Y][Y][.]
       cụm 1    cụm 2

Chèn khóa có home nằm trong cụm 1:
    [X][X][Z][Y][Y][.]
      \--------------/
          cụm mới dài hơn
~~~

Một cụm dài thu hút **nhiều home slot** hơn một cụm ngắn: càng nhiều vị trí băm khởi đầu rơi trong dải, càng nhiều khóa phải “trượt” qua dải ấy. Đây là **cơ chế tự khuếch đại** của primary clustering.

### Vì sao gọi là “chính”?

Với linear probing, **các khóa có home slot khác nhau** vẫn dễ nhập cùng cụm liên tiếp. Ngược lại, thuật ngữ **secondary clustering** thường chỉ hiện tượng những khóa có **cùng home slot** đi theo cùng chuỗi thăm dò, ví dụ ở một số cách quadratic probing.

Phân biệt:

| Hiện tượng | Nguyên nhân điển hình | Khóa có home slot khác nhau có thể cùng cụm? |
| --- | --- | --- |
| **Primary clustering** | Các ô liên tiếp bận làm các chuỗi thăm dò nối thành dải | **Có**, đặc trưng của linear probing |
| **Secondary clustering** | Khóa có cùng home slot chia sẻ chuỗi vị trí thăm dò | Trọng tâm là các khóa **cùng** home slot |

Tính toán độ dài cụm trong thực tế còn phụ thuộc phân bố hash, tỷ lệ tải, cách chèn, xóa và chiến lược tái xây dựng bảng.

## 6. Hệ số tải α và số bước thăm dò

Gọi **n** là số bản ghi còn sống và **m** là số ô:

~~~text
α = n / m,  0 <= α <= 1
~~~

**α = 0,5** nghĩa là có nửa số ô đang lưu khóa sống; **α = 0,9** nghĩa là bảng gần đầy. Khi α tăng, xác suất gặp ô đang bận tăng, cụm thường dài hơn và chi phí tìm/thêm tăng.

Với linear probing, giữ **α đủ thấp** là biện pháp quan trọng để hạn chế cụm. Không tồn tại một ngưỡng tối ưu cho mọi chương trình; nhiều cài đặt dùng ngưỡng cỡ **0,5–0,8** rồi tăng capacity/rehash tùy mục tiêu.

### Một mô hình ước lượng cổ điển

Trong mô hình phân tích linear probing với các vị trí băm phân bố gần đồng đều, **không có tombstone** và các giả định ngẫu nhiên hóa tiêu chuẩn, số ô thăm dò kỳ vọng thường được xấp xỉ bằng:

~~~text
Tìm THÀNH CÔNG:
    E[probes] ≈ 1/2 * (1 + 1/(1-α))

Tìm KHÔNG THÀNH CÔNG:
    E[probes] ≈ 1/2 * (1 + 1/(1-α)^2)
~~~

Đây là **ước lượng dưới giả định phân bố băm**, không phải cam kết cho mọi bảng hoặc mọi khóa. Khi α tiến sát 1, mẫu số của tìm thất bại còn bị **bình phương**, cho thấy kiểm tra khóa không tồn tại có thể đặc biệt đắt.

| α (không tombstone) | Số ô thăm dò tìm thành công, xấp xỉ | Số ô thăm dò tìm thất bại, xấp xỉ |
| ---: | ---: | ---: |
| 0,50 | 1,5 | 2,5 |
| 0,75 | 2,5 | 8,5 |
| 0,90 | 5,5 | 50,5 |

**Đừng diễn giải bảng như phép đo thực tế của một phiên bản Python dict, Java HashMap hay bất kỳ thư viện cụ thể nào.** Nhiều thư viện dùng các biến thể khác linear probing thuần túy, có cách băm lại hoặc các thuật toán tránh cụm riêng.

### Khi bảng đầy

Nếu **n = m** và không có tombstone, việc thêm khóa mới không thể tìm được ô EMPTY. Nếu mã chỉ lặp “thử ô tiếp theo” mà không giới hạn số lần thăm dò, nó có thể **lặp vô hạn**.

Một cài đặt an toàn phải **giới hạn tối đa m bước**, hoặc **bảo đảm còn ít nhất một EMPTY** bằng việc mở rộng bảng trước khi đạt ngưỡng quá tải. Thực tế thường chọn chính sách **rehash sớm**.

## 7. Tìm kiếm đúng khi chỉ số quay vòng

Cho **m = 7** và h(k) = 6. Chuỗi thăm dò hợp lệ là:

~~~text
6 -> 0 -> 1 -> 2 -> 3 -> 4 -> 5
~~~

Chính sách không được truy cập **table[7]** vì đây là ngoài biên. Công thức mod m vừa giữ đúng chỉ số vừa bảo đảm sau m lần đã xét toàn bộ bảng.

### Mã giả tìm kiếm

~~~text
search(key):
    start = hash(key) mod m

    for step in 0 .. m-1:
        index = (start + step) mod m
        slot = table[index]

        if slot == EMPTY:
            return NOT_FOUND

        if slot == DELETED:
            continue

        if slot.key == key:
            return FOUND(slot.value)

    return NOT_FOUND
~~~

**Đúng vị trí và đúng điều kiện dừng là hai phần độc lập của tính đúng.** Dùng modulo nhưng dừng ở tombstone vẫn sai; không dừng ở EMPTY cũng có thể làm tìm kiếm kém hiệu quả.

### Vì sao không được so sánh khóa bằng vị trí băm?

Hai khóa có cùng h(k) **không nhất thiết bằng nhau**. Bảng cần dùng **quan hệ bằng nhau của khóa** ở ô OCCUPIED:

~~~text
h(15) == h(26) == 4
nhưng 15 != 26
~~~

Một hash map đúng đòi hỏi: nếu hai khóa được xem là **bằng nhau**, chúng phải cho cùng giá trị hash (theo hợp đồng của hệ thống). Chiều ngược lại **không đúng**: hash bằng nhau không chứng minh khóa bằng nhau.

## 8. Xóa: tại sao không được biến ô thành EMPTY?

Xét bảng ở phần 4:

~~~text
index:   4    5    6    7    8    9
        [15] [26] [37] [16] [27] [17]
~~~

Xóa khóa **26** tại ô 5.

### Cách xóa sai

Nếu đặt **table[5] = EMPTY**:

~~~text
index:   4    5        6    7    8    9
        [15] [EMPTY] [37] [16] [27] [17]
~~~

Sau đó tìm **37** có h(37) = 4:

~~~text
ô 4: 15, chưa khớp
ô 5: EMPTY -> thuật toán dừng
=> báo KHÔNG TỒN TẠI, dù 37 vẫn ở ô 6
~~~

Lỗi này phá bất biến: tìm kiếm dựa vào giả định khóa đã chèn **không nằm sau một EMPTY đầu tiên** trên chuỗi thăm dò của chính nó.

### Dùng tombstone

Đúng:

~~~text
index:   4    5          6    7    8    9
        [15] [DELETED]  [37] [16] [27] [17]
~~~

Khi tìm 37, gặp DELETED ở ô 5 thì **tiếp tục** sang ô 6 và tìm thấy.

### Tái sử dụng tombstone: phải tránh trùng khóa

Nếu chèn **38**, h(38) = 5. Ô 5 đang DELETED, có thể dùng lại nó. Nhưng trước khi đặt 38 vào ô 5, thuật toán phải xác nhận **38 chưa nằm ở một vị trí sau ô 5**.

~~~text
Chèn 38:
    ghi nhớ tombstone đầu tiên tại ô 5
    tiếp tục quét 6, 7, 8, 9
    ô 10 là EMPTY -> xác nhận chưa có 38
    đặt 38 vào ô 5
~~~

Tình huống nguy hiểm hơn là **thêm lại khóa đã tồn tại sau tombstone**. Ví dụ chèn lại 37 trong trạng thái trên: nếu vội đặt 37 vào ô 5, bảng sẽ có hai bản ghi khóa 37 ở ô 5 và 6. Một hash map hợp lệ phải **cập nhật ô 6**, không thêm khóa trùng.

**Chính sách xóa khác:** Có thể dùng thuật toán **backward-shift deletion** để dời các phần tử thích hợp sau vị trí xóa và khôi phục chuỗi thăm dò. Tuy nhiên, cần xét home slot và trường hợp quay vòng; không phải cứ dịch mọi ô sang trái là đúng. Tombstone là cách dễ hiểu hơn cho bài nhập môn.

## 9. Rehash: giải quyết cụm dài và tombstone tích tụ

**Rehash** là tạo một bảng ô mới, rồi chèn lại các **khóa còn sống** theo hàm băm và capacity của bảng mới. Tombstone cũ **không** được chuyển sang.

Hai trường hợp thường gặp:

1. **Tăng capacity** khi số khóa sống quá lớn so với capacity.
2. **Tái xây dựng cùng capacity** khi bảng có nhiều tombstone nhưng số khóa sống vẫn tương đối ít.

~~~text
Bảng cũ:   [A] [DELETED] [B] [C] [DELETED] ...
                    |
                    v
          Duyệt tất cả ô cũ
          Chỉ chuyển A, B, C
                    |
                    v
Bảng mới:  [B] [.] [A] [.] [C] ...   (ví dụ)

Không còn tombstone cũ.
~~~

Không nên chỉ sao chép nguyên các ô cũ sang cùng chỉ số nếu capacity hoặc quy tắc băm thay đổi: vị trí mới phải được tính lại để bảo đảm lookup tìm được khóa.

### Theo dõi hai loại “độ đầy”

Gọi:

~~~text
n = số ô OCCUPIED
d = số ô DELETED
m = capacity

α_live = n / m
β_used = (n + d) / m
~~~

**α_live** phản ánh số bản ghi còn sống. **β_used** phản ánh tỷ lệ ô **không phải EMPTY**, giúp nhận diện rủi ro tìm thất bại phải đi qua nhiều tombstone.

Ví dụ:

~~~text
m = 100
n = 20
d = 65

α_live = 20%
β_used = 85%
~~~

Dù chỉ còn 20 bản ghi, có tới 85 ô mà tìm kiếm **không được coi là điểm dừng EMPTY**. Nếu chỉ kiểm tra α_live, bảng có thể trông “rất thưa” nhưng lookup vẫn chậm. Rehash cùng capacity giúp bỏ tombstone và giảm β_used.

### Độ phức tạp rehash

Một lần rehash phải duyệt các ô cũ và đưa các bản ghi sống vào bảng mới, nên chi phí có thể **O(m + n)** theo kích thước bảng cũ và số khóa còn sống, dưới giả định băm/chèn có chi phí phù hợp.

Nếu capacity tăng hình học với ngưỡng tải cố định và hàm băm tốt, chi phí mở rộng có thể được **phân bổ** qua nhiều lần insert. Tuy vậy, **một thao tác kích hoạt rehash vẫn có thể chậm**, và thời gian trường hợp xấu nhất của lookup/insert với va chạm nghiêm trọng vẫn có thể O(n).

## 10. Mô hình Python: linear probing với tombstone và rehash

Lớp sau minh họa map **khóa → giá trị** với ba trạng thái ô:

- **_EMPTY:** Chưa từng dùng từ lần rehash gần nhất.
- **_DELETED:** Đã xóa một khóa, cần tiếp tục dò khi tìm.
- **(key, value):** Bản ghi còn sống.

Để việc thực hành rõ ràng, lớp cho phép cấu hình capacity đầu **11** và dùng hàm **hash(key) % capacity**. Những khóa nguyên nhỏ trong ví dụ có hash bằng chính số nguyên đó trong Python thông dụng, nên bảng trực quan khớp tính toán mod 11.

~~~python
_EMPTY = object()
_DELETED = object()


class LinearProbingMap:
    def __init__(self, capacity=11):
        if capacity < 2:
            raise ValueError("capacity must be at least 2")
        self._slots = [_EMPTY] * capacity
        self._size = 0
        self._deleted = 0

    def __len__(self):
        return self._size

    @property
    def capacity(self):
        return len(self._slots)

    def _locate(self, key):
        """Trả (found, index); index là chỗ cập nhật hoặc chèn."""
        m = self.capacity
        home = hash(key) % m
        first_deleted = None

        for step in range(m):
            index = (home + step) % m
            slot = self._slots[index]

            if slot is _EMPTY:
                if first_deleted is not None:
                    return False, first_deleted
                return False, index

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            stored_key, stored_value = slot
            if stored_key == key:
                return True, index

        if first_deleted is not None:
            return False, first_deleted
        raise RuntimeError("all slots are occupied")

    def _rehash(self, new_capacity):
        old_slots = self._slots
        self._slots = [_EMPTY] * new_capacity
        self._size = 0
        self._deleted = 0

        for slot in old_slots:
            if slot is _EMPTY or slot is _DELETED:
                continue
            key, value = slot
            found, index = self._locate(key)
            assert not found
            self._slots[index] = (key, value)
            self._size += 1

    def __setitem__(self, key, value):
        found, index = self._locate(key)
        if found:
            # Giữ đối tượng khóa đã lưu; chỉ thay giá trị.
            old_key, old_value = self._slots[index]
            self._slots[index] = (old_key, value)
            return

        # Giữ tỷ lệ ô không EMPTY dưới/đúng khoảng 70%.
        # Nếu chủ yếu là tombstone thì dọn cùng capacity;
        # nếu khóa sống quá nhiều thì tăng gấp đôi.
        if (self._size + self._deleted + 1) * 10 > self.capacity * 7:
            if (self._size + 1) * 10 <= self.capacity * 7:
                self._rehash(self.capacity)
            else:
                self._rehash(self.capacity * 2)
            found, index = self._locate(key)
            assert not found

        if self._slots[index] is _DELETED:
            self._deleted -= 1
        self._slots[index] = (key, value)
        self._size += 1

    def __getitem__(self, key):
        found, index = self._locate(key)
        if not found:
            raise KeyError(key)
        return self._slots[index][1]

    def __contains__(self, key):
        found, index = self._locate(key)
        return found

    def __delitem__(self, key):
        found, index = self._locate(key)
        if not found:
            raise KeyError(key)
        self._slots[index] = _DELETED
        self._size -= 1
        self._deleted += 1

    def debug_slots(self):
        """Chỉ dùng cho bài học; không phải API map thông thường."""
        result = []
        for slot in self._slots:
            if slot is _EMPTY:
                result.append(".")
            elif slot is _DELETED:
                result.append("<DELETED>")
            else:
                result.append(slot[0])
        return result
~~~

### Ví dụ chạy đúng các bước bảng 11 ô

~~~python
table = LinearProbingMap(11)

for key in (15, 26, 37, 16, 27, 17):
    table[key] = f"value-{key}"

assert table.debug_slots() == [
    ".", ".", ".", ".", 15, 26, 37, 16, 27, 17, "."
]
assert table[27] == "value-27"
assert 38 not in table
assert len(table) == 6

del table[26]               # Ô 5 trở thành tombstone.
assert table.debug_slots()[5] == "<DELETED>"
assert table[37] == "value-37"  # Vẫn tìm được qua ô 5.

table[37] = "updated"        # Không tạo khóa trùng sau tombstone.
assert table[37] == "updated"
assert len(table) == 5

table[38] = "new"            # Reuse tombstone tại ô 5.
assert table.debug_slots()[5] == 38
assert table[38] == "new"
assert len(table) == 6
~~~

### Tại sao lớp này kiểm tra khóa tồn tại trước khi rehash?

Nếu người gọi chỉ cập nhật **một khóa hiện có**, size không tăng. Lớp tìm khóa trước để cập nhật tại chỗ, tránh việc **mở rộng bảng không cần thiết** chỉ vì một lệnh thay giá trị.

Nếu cần chèn mới, lớp kiểm tra **β_used sau khi thêm** so với ngưỡng 70%. Khi bảng có nhiều tombstone nhưng số khóa sống ít, lớp **rehash cùng capacity**; khi số khóa sống cao, lớp **tăng gấp đôi**.

### Giới hạn của mã minh họa

- Đây là **mô hình giáo dục**, không nhằm cạnh tranh hiệu năng với Python dict.
- Khóa cần **hashable** và phải giữ ngữ nghĩa hash/equality ổn định trong suốt thời gian nằm trong bảng. Sửa trạng thái dùng để tính hash của khóa có thể làm lookup sai.
- Không hỗ trợ iteration theo một thứ tự có cam kết, không hỗ trợ thread-safe, không tối ưu việc thu nhỏ bảng sau khi xóa nhiều.
- **__delitem__** không rehash ngay; nhiều lần xóa liên tiếp có thể để lại nhiều tombstone cho tới khi có lần chèn tiếp theo kích hoạt dọn bảng. Đây là đánh đổi minh họa, không phải chính sách tối ưu trong mọi workload.
- Phương thức **debug_slots** chỉ để quan sát. Mã ứng dụng không nên phụ thuộc thứ tự ô nội bộ hay layout của hash table.

### Vì sao dùng hai sentinel object riêng?

Trong Python, **None** có thể là khóa hoặc giá trị hợp lệ. Nếu dùng None để đại diện EMPTY thì khó phân biệt một khóa None hợp lệ với ô trống. Dùng **object()** làm dấu riêng cho EMPTY và DELETED bảo đảm hai trạng thái này **không trùng với tuple (key, value)** đang lưu.

## 11. Bất biến biểu diễn của linear probing

Một bảng đúng cần giữ những bất biến sau:

1. **m > 0**, các ô chỉ mang trạng thái EMPTY, DELETED hoặc OCCUPIED hợp lệ.
2. **0 ≤ n ≤ m**, trong đó n bằng số ô OCCUPIED; **d** bằng số ô DELETED; **n + d ≤ m**.
3. Không có **hai ô OCCUPIED chứa khóa được xem là bằng nhau**.
4. Với mỗi khóa sống k tại chỉ số j, khi đi theo chuỗi thăm dò từ h(k) đến j, **không được gặp EMPTY trước j**. DELETED trên đường đi được phép.
5. Lookup dùng **cùng hàm băm**, cùng quan hệ bằng nhau và cùng quy tắc thăm dò với insert.
6. Rehash tái chèn **mọi khóa sống đúng một lần**, không chuyển tombstone, giữ nguyên các cặp khóa–giá trị logic.
7. Mọi vòng thăm dò phải có **giới hạn tối đa m bước** hoặc một bảo đảm tương đương, tránh lặp vô hạn.

### Chứng minh ngắn tính đúng của tìm kiếm

Giả sử k đang tồn tại trong bảng ở ô j. Khi k được chèn, thuật toán đã đi từ h(k) tới j và không bỏ qua ô EMPTY trên đường đi. Các thao tác tiếp theo:

- **Cập nhật giá trị:** không thay đổi vị trí khóa.
- **Chèn khóa khác:** lấp thêm ô trống, không biến ô OCCUPIED trước j thành EMPTY.
- **Xóa bằng tombstone:** chỉ chuyển OCCUPIED thành DELETED, nên không tạo EMPTY mới trên chuỗi.
- **Rehash:** xây lại bảng và thiết lập bất biến từ đầu.

Vì thế, nếu k còn sống thì tìm kiếm đi từ h(k) sẽ không gặp EMPTY trước vị trí của k; nó phải tới đúng ô j và so khớp khóa. Ngược lại, khi gặp EMPTY, không thể có k nằm xa hơn trên cùng chuỗi thăm dò hợp lệ. Điều này giải thích vì sao **EMPTY dừng, DELETED không dừng**.

**Tiền điều kiện:** Các khóa phải có hash và equality nhất quán, không bị sửa ngầm theo cách thay đổi vị trí băm logic khi đã nằm trong bảng.

## 12. Độ phức tạp: trung bình, trường hợp xấu nhất và rehash

| Thao tác | Khi hash tốt, tải được kiểm soát | Trường hợp xấu nhất |
| --- | --- | --- |
| Tìm khóa | Thường gần **O(1) kỳ vọng** | **O(n)** hoặc O(m) ô thăm dò |
| Chèn khóa mới | Thường gần **O(1) kỳ vọng**, không tính lần rehash lớn | **O(m)** thăm dò, thêm chi phí rehash |
| Cập nhật khóa | Thường gần **O(1) kỳ vọng** | **O(m)** |
| Xóa bằng tombstone | Tìm ô rồi đánh dấu, thường gần **O(1) kỳ vọng** | **O(m)** để tìm |
| Rehash toàn bảng | Không xảy ra ở mọi lệnh | **O(m + n)** theo kích thước bảng cũ và khóa sống |
| Duyệt toàn bộ ô | **O(m)** | **O(m)** |
| Bộ nhớ bảng | **O(m)** | Cũng là O(m), với m được chọn liên quan tới n |

Nếu hệ số tải được giữ dưới một hằng số nhỏ hơn 1 và hệ thống dùng hash phân bố tốt, ta kỳ vọng số bước thăm dò trung bình nhỏ. Nhưng **Big-O kỳ vọng không phải bảo đảm cho mọi khóa**; khóa có hash kém hoặc dữ liệu được chọn gây va chạm có thể dẫn đến cụm dài.

### Chi phí bộ nhớ

Open addressing sử dụng một mảng ô với metadata trạng thái, thường có lợi về **cache locality** so với danh sách liên kết rời rạc. Đổi lại, nó cần **slot trống** để thao tác nhanh, và tombstone chiếm chỗ về mặt thăm dò ngay cả khi không còn bản ghi sống.

Trong lúc rehash, bộ đệm cũ và mới có thể cùng tồn tại tạm thời, làm **đỉnh bộ nhớ sử dụng** cao hơn trạng thái ổn định.

## 13. Linear probing so với chaining và các cách thăm dò khác

### 13.1. Separate chaining

Trong **separate chaining**, mỗi bucket có thể chứa nhiều khóa, ví dụ qua danh sách liên kết hoặc một cấu trúc chứa các mục của bucket:

~~~text
bucket 4 -> (15) -> (26) -> (37)
~~~

Chaining không cần tìm ô trống kế tiếp trong một mảng địa chỉ mở theo kiểu linear probing. Nếu bucket nhận quá nhiều khóa, chuỗi đó vẫn có thể dài; hiệu quả phụ thuộc hash và cấu trúc bucket.

**Đánh đổi:** Dễ xóa phần tử khỏi bucket hơn, nhưng thường có overhead cho liên kết/cấp phát và tính cục bộ bộ nhớ kém hơn cách giữ các phần tử liền kề trong open addressing.

### 13.2. Quadratic probing

Thay vì thử lần lượt cách home slot một bước, có thể dùng độ lệch tăng theo bình phương, chẳng hạn:

~~~text
p(k, i) = (h(k) + i*i) mod m
~~~

Các bước nhảy xa dần có thể giảm việc nhập các dải ô liên tiếp do primary clustering. Tuy nhiên:

- Khóa có **cùng h(k)** thường vẫn đi theo **cùng chuỗi**; secondary clustering vẫn có thể xảy ra.
- **Không phải mọi lựa chọn m, hàm bước nhảy và tỷ lệ tải đều bảo đảm chuỗi đi qua tất cả m ô.** Cần chọn tham số và điều kiện tải đúng, hoặc thiết kế cách xử lý khi không tìm thấy slot.

### 13.3. Double hashing

Một lựa chọn khác tạo bước nhảy từ **hàm băm thứ hai**:

~~~text
p(k, i) = (h1(k) + i * h2(k)) mod m
~~~

Nếu **h2(k)** phụ thuộc khóa và thỏa điều kiện tương thích với m, các khóa có cùng home slot vẫn có thể có chuỗi thăm dò khác nhau, giảm sự đồng bộ của chuỗi so với một số phương án.

Để duyệt đủ m vị trí trong một chu kỳ, một điều kiện quan trọng là **gcd(h2(k), m) = 1**, với bước nhảy khác 0 theo mod m. Chẳng hạn, khi m là số nguyên tố, chọn bước nhảy trong miền **1..m−1** sẽ tương đối nguyên tố với m.

### Bảng so sánh

| Phương pháp | Ý tưởng | Lợi điểm | Hạn chế |
| --- | --- | --- | --- |
| **Linear probing** | Dò +1 mỗi bước | Đơn giản, truy cập ô liền nhau thuận cache | **Primary clustering** |
| **Quadratic probing** | Dò theo độ lệch bậc hai | Giảm xu hướng tạo dải liên tiếp | Secondary clustering, cần chọn tham số đúng |
| **Double hashing** | Bước nhảy theo hash thứ hai | Giảm sự trùng chuỗi thăm dò | Tính hash bổ sung, locality có thể kém hơn |
| **Separate chaining** | Nhiều mục trong một bucket | Xóa thuận tiện hơn, ít phụ thuộc slot EMPTY | Overhead bucket/nút, chuỗi va chạm có thể dài |

**Không có phương pháp tối ưu tuyệt đối.** Cần xem tỷ lệ tải, tần suất xóa, chi phí so sánh khóa, cách tổ chức bộ nhớ và yêu cầu độ trễ.

## 14. Những sai lầm phổ biến

1. **“Hàm băm giống nhau thì khóa giống nhau.”** Sai. Va chạm là điều có thể xảy ra; cần so sánh khóa.
2. **“Linear probing chỉ tìm thêm một ô.”** Sai. Nó thử một chuỗi ô liên tiếp, có thể đi gần hoặc hết bảng.
3. **“Đến cuối mảng thì dừng.”** Sai. Dùng modulo để quay về ô 0, với giới hạn vòng lặp.
4. **“Xóa khóa thì đặt ô thành EMPTY.”** Sai nếu các khóa khác đã bị đẩy qua ô đó; cần tombstone hoặc thuật toán dồn lại đúng.
5. **“Gặp tombstone thì chắc chắn có thể chèn ngay.”** Chưa chắc. Cần kiểm tra xem khóa đã tồn tại ở phía sau hay không.
6. **“Chỉ theo dõi n/m là đủ khi có nhiều xóa.”** Không. **(n + d)/m** giúp phản ánh tombstone làm thăm dò kéo dài.
7. **“Bảng chưa đầy thì thao tác luôn O(1).”** Không. Cụm dài có thể tạo nhiều lần kiểm tra; trường hợp xấu nhất O(m).
8. **“Tăng capacity chỉ cần kéo dài list giữ nguyên ô cũ.”** Sai nếu h(k) phụ thuộc m; cần rehash các khóa còn sống.
9. **“Rehash phải sao chép cả tombstone.”** Sai. Tombstone không phải khóa sống.
10. **“Primary clustering chỉ xảy ra với khóa có cùng home slot.”** Sai. Nhiều home slot nằm trong cùng dải bị chiếm có thể góp phần mở rộng dải.
11. **“Công thức probe kỳ vọng là bảo đảm tuyệt đối.”** Sai. Các ước lượng phụ thuộc giả định về phân bố băm và trạng thái bảng.
12. **“Bảng băm nào cũng dùng linear probing.”** Sai. Các thư viện có thể dùng chaining, quadratic/biến thể probing hoặc kỹ thuật khác.
13. **“Một khóa có thể đổi hash khi đang nằm trong bảng mà không ảnh hưởng gì.”** Sai. Điều này có thể làm tìm kiếm không tới được vị trí khóa.
14. **“Thăm dò tuyến tính luôn tệ hơn chaining.”** Không thể kết luận chung: linear probing có locality tốt và đơn giản; chaining có đánh đổi khác.

## 15. Quy trình gỡ lỗi khi lookup bất ngờ không tìm thấy

Khi một khóa được báo “không tồn tại” dù mã trước đó đã chèn:

**Bước 1 — Kiểm tra h(k).** Hàm băm và capacity hiện tại có cho đúng home slot không? Khóa có đổi trạng thái dùng trong hash/equality không?

**Bước 2 — In chuỗi thăm dò.** Bắt đầu từ h(k), liệt kê tối đa m chỉ số theo modulo để tránh vượt biên và vòng vô hạn.

**Bước 3 — Phân biệt trạng thái ô.** EMPTY phải dừng; DELETED phải tiếp tục. Đừng dùng cùng một sentinel cho hai trường hợp.

**Bước 4 — Kiểm tra các lần xóa trước.** Có chỗ nào biến tombstone thành EMPTY trực tiếp khiến chuỗi bị đứt không?

**Bước 5 — Kiểm tra cập nhật/chèn trùng.** Có đoạn mã tái sử dụng tombstone trước khi tìm hết khóa đang tồn tại phía sau không?

**Bước 6 — Kiểm tra rehash.** Sau đổi capacity, các khóa đã được tính lại vị trí từ bảng mới chưa, và số lượng n/d có được cập nhật đúng không?

**Bước 7 — Kiểm tra giới hạn tải.** Có quá nhiều tombstone hay cụm dài khiến truy vấn rất chậm? α_live và β_used hiện bao nhiêu?

**Bước 8 — Đối chiếu hợp đồng.** Với map, mỗi khóa có một giá trị; với set, chỉ có kiểm tra thành viên. Thứ tự duyệt các ô **không phải thứ tự chèn được bảo đảm**.

## 16. Kiểm thử biên cho cài đặt

Các trường hợp nên thử:

| Trường hợp | Hành vi mong đợi |
| --- | --- |
| Bảng rỗng, tìm khóa lạ | Báo không tồn tại, không lặp vô hạn |
| Hai khóa có cùng home slot | Cả hai được chèn và tìm đúng |
| Khóa có home slot ở ô cuối | Thăm dò quay về ô 0 qua modulo |
| Xóa ô ở giữa cụm | Tìm khóa phía sau vẫn thành công |
| Chèn khóa đã tồn tại sau tombstone | Chỉ cập nhật, không tạo bản ghi trùng |
| Thêm khóa mới sau tombstone | Có thể tái sử dụng ô tombstone |
| Nhiều tombstone | Rehash/cleanup theo chính sách, không làm mất khóa sống |
| Vượt ngưỡng tải | Tăng bảng trước khi hết ô, rehash các khóa |
| Khóa âm, khóa None và giá trị None | Xử lý theo hợp đồng hash/equality; không lẫn sentinel |

### Ví dụ kiểm thử bổ sung cho lớp Python

~~~python
def verify_linear_probing():
    m = LinearProbingMap(7)

    # Các khóa có home slot 6, rồi quấn vòng qua 0 và 1.
    m[6] = "six"
    m[13] = "thirteen"
    m[20] = "twenty"

    assert m.debug_slots()[6] == 6
    assert m.debug_slots()[0] == 13
    assert m.debug_slots()[1] == 20

    assert m[13] == "thirteen"
    del m[13]
    assert m[20] == "twenty"  # Đi tiếp qua tombstone tại 0.
    assert 13 not in m

    m[20] = "changed"          # Không được tạo khóa trùng.
    assert len(m) == 2
    assert m[20] == "changed"

    m[27] = "twenty-seven"     # Có thể tái sử dụng tombstone.
    assert len(m) == 3
    assert m[27] == "twenty-seven"

    # Thêm nhiều khóa để buộc rehash tăng dung lượng.
    for i in range(100, 140):
        m[i] = i * 10
    assert m.capacity > 7
    assert m[6] == "six"
    assert m[20] == "changed"
    assert m[27] == "twenty-seven"
    assert all(m[i] == i * 10 for i in range(100, 140))

    m[None] = None
    assert None in m
    assert m[None] is None
    del m[None]
    assert None not in m


verify_linear_probing()
~~~

**Ghi chú kỹ thuật:** Đây là ví dụ kiểm thử dựa trên các phương thức trong bài, không phải lời khẳng định đã chạy thử trên môi trường thực. Khi triển khai production, cần thêm kiểm thử tải, khóa có hash cố ý trùng, kiểm thử bất biến sau các chuỗi thao tác ngẫu nhiên và kiểm tra khả năng xử lý lỗi cấp phát.

## 17. Chọn cấu trúc cho bài toán thực tế

### Tra cứu ID đơn giản

Một bảng băm có thể cho **tra cứu trung bình nhanh** khi khóa băm tốt và tải vừa phải. Linear probing có lợi về truy cập liên tiếp trong bộ nhớ; cần quản lý capacity và tombstone nếu có nhiều xóa.

### Xử lý dữ liệu có nhiều lượt thêm/xóa

Nếu workload xóa rất nhiều, tombstone tích tụ nhanh. Cần chiến lược cleanup hoặc phương án xóa khác. Chaining có thể thuận tiện hơn trong một số cách quản lý nút, dù phải trả overhead bộ nhớ.

### Cần thứ tự duyệt

Linear probing **không tự bảo đảm thứ tự chèn hoặc thứ tự sắp xếp**. Nếu phải xuất dữ liệu theo thứ tự xác định, hãy dùng một cấu trúc có hợp đồng thứ tự phù hợp, hoặc sắp xếp các khóa khi xuất.

### Dữ liệu khó dự đoán hoặc gây va chạm

Nếu nhiều khóa có home slot trùng nhau, linear probing có thể tạo cụm dài và làm thao tác chậm. Cần đánh giá **chất lượng hàm băm**, tỷ lệ tải, giới hạn bộ nhớ và khả năng bị đầu vào đối kháng làm suy giảm hiệu năng. Không nên viết lại hash map nhạy cảm bằng một hàm băm đơn giản kiểu **k mod m** chỉ vì nó thuận tiện cho bài tập.

### So với mảng, cây và các cấu trúc khác

- **Mảng động:** Truy cập phần tử theo chỉ số O(1), nhưng không tự tra cứu theo khóa bất kỳ.
- **Bảng băm:** Thường tra cứu theo khóa O(1) kỳ vọng, đổi lại thứ tự duyệt thường không phải thuộc tính cốt lõi của các cài đặt hash.
- **Cây tìm kiếm cân bằng:** Có thể tra cứu/chèn/xóa O(log n) và duyệt theo comparator, phù hợp khi cần thứ tự khóa.
- **Heap:** Tối ưu lấy phần tử ưu tiên tốt nhất, không thay thế vai trò của hash map trong tra cứu theo khóa tùy ý.

Chọn cấu trúc dựa trên **bộ phép toán cần hỗ trợ** cùng yêu cầu thời gian, bộ nhớ và tính đúng.

## 18. Tự kiểm tra

**Câu 1.** Linear probing xử lý va chạm thế nào? Viết công thức vị trí thăm dò thứ i với capacity m.

**Câu 2.** Với m = 11, h(k) = k mod 11, sau khi chèn 15, 26, 37, mỗi khóa nằm tại ô nào?

**Câu 3.** Trong bảng có 15, 26, 37, 16, 27, 17 như phần 4, tìm 27 phải kiểm tra những ô nào và bao nhiêu ô?

**Câu 4.** Tại sao các khóa có home slot khác nhau vẫn có thể tạo cùng một cụm liên tiếp?

**Câu 5.** Phân biệt primary clustering và secondary clustering bằng một câu cho mỗi loại.

**Câu 6.** Nếu xóa 26 bằng cách đặt ô 5 thành EMPTY, tại sao sau đó tìm 37 có thể thất bại dù ô 6 vẫn chứa 37?

**Câu 7.** Trong bảng có tombstone ở ô 5 và khóa 37 ở ô 6, vì sao không được lập tức chèn một bản ghi mới của khóa 37 vào ô 5?

**Câu 8.** Với m = 100, n = 20, d = 65, tính α_live và β_used. Tại sao việc rehash có thể hữu ích dù số khóa sống thấp?

**Câu 9.** Một bảng có capacity m = 7, home slot = 6. Ba vị trí thăm dò đầu tiên là gì?

**Câu 10.** Chi phí tìm thất bại tại α = 0,9 có thể khác nhiều so với α = 0,5 trong mô hình xấp xỉ thế nào? Đây có phải bảo đảm tuyệt đối không?

**Câu 11.** Khi tăng capacity từ m lên 2m, có thể giữ nguyên chỉ số của mọi khóa mà không tính lại hash không? Vì sao?

**Câu 12.** Vì sao tombstone cần được bỏ khi rehash?

**Câu 13.** Linear probing khác quadratic probing và double hashing ở quy tắc tạo chuỗi vị trí như thế nào?

**Câu 14.** Vì sao việc thêm khóa có thể có O(1) kỳ vọng nhưng vẫn có lần tốn O(n)?

**Câu 15.** Một chương trình yêu cầu duyệt khóa theo thứ tự tăng dần. Linear probing tự bảo đảm điều đó không? Nêu lựa chọn thay thế.

**Câu 16.** Định nghĩa một bất biến về vị trí của mỗi khóa sống giúp giải thích vì sao lookup được phép dừng ở EMPTY.

<details>
<summary>Gợi ý đáp án</summary>

1. Nếu home slot bận thì thử các ô kế tiếp; **p(k,i) = (h(k)+i) mod m** với i từ 0 tới m−1.
2. **15 ở ô 4, 26 ở ô 5, 37 ở ô 6**.
3. Kiểm tra **5, 6, 7, 8**; tổng **4 ô**, tìm thấy ở ô 8.
4. Khi một dải ô đã bận, bất kỳ khóa có home slot trong dải cũng bị đẩy ra phía sau, góp phần làm dải dài hơn.
5. Primary clustering là sự hình thành/gộp các **dải ô liên tiếp**; secondary clustering là các khóa **cùng home slot** chia sẻ chuỗi thăm dò trong những chiến lược như quadratic probing.
6. Tìm 37 bắt đầu ở ô 4; gặp EMPTY tại ô 5 thì dừng sớm trước khi tới ô 6.
7. 37 đã tồn tại ở ô 6; chèn ngay tại tombstone sẽ tạo **hai bản ghi cùng khóa** thay vì cập nhật.
8. **α_live = 0,20**, **β_used = 0,85**; các tombstone làm chuỗi thăm dò kéo dài dù ít khóa sống.
9. **6, 0, 1**.
10. Với các giả định mô hình, số probe tìm thất bại tăng từ khoảng **2,5** ở α = 0,5 lên khoảng **50,5** ở α = 0,9. Đây là **ước lượng kỳ vọng**, không phải cận cứng cho mọi bảng.
11. **Không**. Home slot phụ thuộc phép mod capacity mới; phải tính lại để giữ chuỗi thăm dò đúng.
12. Tombstone không phải bản ghi sống, giữ chúng làm tăng β_used và kéo dài lookup; rehash chỉ tái chèn khóa sống.
13. Linear: bước **+1**; quadratic: độ lệch có dạng bậc hai; double hashing: bước nhảy phụ thuộc hàm băm thứ hai.
14. Thao tác có thể đi qua cụm dài hoặc kích hoạt rehash cần di chuyển nhiều bản ghi; kỳ vọng O(1) chỉ dưới các giả định phù hợp.
15. **Không**. Có thể duyệt **sorted(keys)** khi cần, hoặc chọn ordered tree map/set theo comparator.
16. Từ h(k) đến ô chứa k theo chuỗi thăm dò **không có EMPTY trước vị trí k**; vì vậy gặp EMPTY trước khi thấy k chứng tỏ không có k.

</details>

## Ghi nhớ

**Thăm dò tuyến tính** giải quyết va chạm trong bảng băm địa chỉ mở bằng cách thử lần lượt các ô **(h(k) + i) mod m**. Cơ chế đơn giản và có ưu điểm truy cập các ô liền nhau, nhưng dễ gây **primary clustering**: những dải ô liên tiếp đã bận kéo dài và làm số lần thăm dò tăng, đặc biệt khi hệ số tải cao.

Để đúng và hiệu quả, phải phân biệt **EMPTY/OCCUPIED/DELETED**, **không dừng tìm kiếm ở tombstone**, tránh thêm trùng khóa khi tái sử dụng ô đã xóa, giới hạn số bước thăm dò, duy trì tải hợp lý và **rehash** để mở rộng hoặc dọn tombstone. Khi lựa chọn linear probing thay cho chaining hay cách thăm dò khác, hãy cân nhắc cả chất lượng hash, phân bố tải, độ phức tạp thời gian, bộ nhớ và đặc tính workload.
