# Ý tưởng ánh xạ khóa vào vị trí lưu trữ bằng hàm băm

Giả sử kho hàng có hàng trăm nghìn mã sản phẩm và cần trả lời câu hỏi: “Mã `SKU-104` hiện còn bao nhiêu sản phẩm?”. Nếu dữ liệu nằm trong một danh sách không sắp xếp, chương trình có thể phải dò qua rất nhiều bản ghi mới tìm được mã cần tra. **Bảng băm** (*hash table*) chọn hướng khác: dùng một **hàm băm** (*hash function*) để biến khóa thành thông tin định vị, nhờ đó thường chỉ phải kiểm tra một vùng nhỏ trong bộ nhớ.

Điều quan trọng là hàm băm **không hứa mỗi khóa có một vị trí riêng**. Nhiều khóa khác nhau có thể được ánh xạ tới cùng một bucket hoặc một vị trí ban đầu. Bảng băm chỉ hoạt động đúng nếu **xử lý va chạm** (*collision*) và dùng phép **so sánh khóa** để phân biệt những khóa có cùng mã băm.

Bài học thuộc chương **Bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để chọn cấu trúc phù hợp với bài toán. Ở đây, chúng ta làm rõ chính xác chuỗi ánh xạ **khóa → giá trị băm → vị trí lưu trữ**, cách tra cứu và cập nhật, cùng những giả định đằng sau thời gian `O(1)` kỳ vọng.

Sau bài học, bạn có thể:

- Phân biệt **khóa**, **giá trị băm**, **chỉ số bucket/ô nhớ** và **bản ghi khóa–giá trị**.
- Giải thích vì sao các khóa khác nhau có thể va chạm và vì sao so sánh bằng nhau vẫn cần thiết.
- Mô phỏng tra cứu, thêm, cập nhật và xóa với **chaining** và **open addressing**.
- Diễn giải **hệ số tải** `α = n/m`, mở rộng bảng và **rehash**.
- Nêu bất biến đúng của bảng băm, đặc biệt điều kiện “khóa bằng nhau phải có hash bằng nhau”.
- Phân tích chi phí kỳ vọng, trường hợp xấu, chi phí tính hash và bộ nhớ.
- Dùng đúng `dict`/`set` của Python hoặc `std::unordered_map`/`std::unordered_set` của C++ cho tra cứu theo khóa.

## 1. Bài toán cần giải: từ khóa đến dữ liệu

Cho một tập các cặp `(key,value)`, ví dụ:

```text
("SKU-104", 12)
("SKU-205",  7)
("SKU-308", 23)
```

Ta muốn hỗ trợ ít nhất:

- `put(key,value)`: lưu cặp mới hoặc cập nhật giá trị ứng với khóa đã có.
- `get(key)`: tìm giá trị ứng với khóa; báo không tồn tại nếu khóa chưa được lưu.
- `contains(key)`: kiểm tra khóa có mặt.
- `erase(key)`: xóa cặp của khóa.

Đây là giao diện của **Map/Dictionary ADT**. Một **Set** dựa trên bảng băm có thể dùng cùng cơ chế định vị nhưng chỉ cần lưu sự hiện diện của khóa, không nhất thiết có một giá trị riêng đi kèm.

Nếu dữ liệu chỉ là mảng các bản ghi chưa sắp, `get(key)` có thể mất `O(n)` lần so sánh trong trường hợp xấu. Nếu mảng sắp theo khóa, tìm nhị phân được `O(log n)` phép so sánh và truy cập chỉ số, nhưng chèn/xóa có thể cần dịch phần tử. Bảng băm thiết kế một **đường đi ngắn đến vùng cần tìm** bằng cách sử dụng hash.

### 1.1. Không nên hiểu hash như địa chỉ bộ nhớ trực tiếp

Ta thường nói “hàm băm ánh xạ khóa vào vị trí”, nhưng khi mô tả chính xác cần tách các bước:

```text
Khóa k
   |
   v
Hàm băm H(k)               -- một số nguyên/hash code
   |
   v
Ánh xạ về phạm vi bảng      -- ví dụ index = H(k) mod m
   |
   v
Bucket hoặc ô lưu trữ       -- kiểm tra khóa, xử lý va chạm
   |
   v
Giá trị gắn với khóa k
```

Ký hiệu `m` là số bucket/ô ban đầu của bảng. Trong mô hình đơn giản, vị trí bắt đầu là:

\[
\operatorname{index}(k)=H(k)\bmod m,\qquad 0\leq \operatorname{index}(k)<m.
\]

Trong triển khai thực tế, nhiều bảng dùng phép trộn bit, mặt nạ bit, hoặc sơ đồ thăm dò thay vì đúng công thức modulo này. Công thức ở trên là **một mô hình giảng dạy**, không phải yêu cầu mọi hash table đều phải theo.

**Chỉ số bucket cũng không phải địa chỉ vật lý của bản ghi.** Với chaining, bucket chứa tham chiếu đến một chuỗi nút hay vùng lưu các mục. Với open addressing, một bucket ban đầu có thể dẫn tới ô khác sau thăm dò. Cách tổ chức vùng nhớ thuộc về **biểu diễn dữ liệu**.

## 2. Từ hàm băm đến bucket: ví dụ cụ thể

Giả sử khóa là số nguyên không âm, bảng có `m=7` bucket và ta chọn ví dụ đơn giản:

\[
H(k)=k,\qquad \operatorname{index}(k)=k\bmod 7.
\]

Với các khóa `10,17,24,5`:

| Khóa `k` | `H(k)` | `H(k) mod 7` | Bucket ban đầu |
| ---: | ---: | ---: | ---: |
| 10 | 10 | 3 | 3 |
| 17 | 17 | 3 | 3 |
| 24 | 24 | 3 | 3 |
| 5 | 5 | 5 | 5 |

Ba khóa **khác nhau** `10`, `17` và `24` đều về bucket `3`: đó là **va chạm**. Việc va chạm không làm các khóa trở thành cùng một khóa; chúng vẫn có thể gắn với ba giá trị khác nhau.

```text
Bucket 0:  —
Bucket 1:  —
Bucket 2:  —
Bucket 3:  (10, "A") -> (17, "B") -> (24, "C")
Bucket 4:  —
Bucket 5:  (5, "D")
Bucket 6:  —
```

Sơ đồ trên dùng **separate chaining** (mỗi bucket có một chuỗi các cặp). Nó chỉ minh họa một cách giải quyết va chạm; một bảng khác có thể lưu các cặp trong mảng con, hoặc dùng **open addressing** để đặt chúng vào các ô khác.

### 2.1. Hash tốt không có nghĩa “không bao giờ va chạm”

Nếu miền khóa có nhiều hơn `m` giá trị có thể có và mỗi khóa phải đi về một trong `m` bucket, theo nguyên lý ngăn kéo (*pigeonhole principle*), sẽ tồn tại những khóa khác nhau cùng bucket. Kể cả một hàm băm tốt, va chạm vẫn có thể xuất hiện.

Mục tiêu của hàm băm thường là **phân tán khóa đủ đều trên miền bucket** dưới giả định dữ liệu sử dụng, để không phải kiểm tra quá nhiều khóa trong một lần tìm. Hàm băm không cần giải mã ngược ra khóa và không cần duy trì thứ tự khóa: hai khóa gần nhau về số học có thể nằm xa nhau trong bảng.

**Phân biệt:** `H(a)=H(b)` **không suy ra** `a=b`. Quan hệ cần bảo đảm theo chiều ngược:

\[
a=b \quad\Longrightarrow\quad H(a)=H(b).
\]

Nếu hai khóa bằng nhau mà nhận hai hash khác nhau, việc tra cứu khóa đã lưu có thể đi đến vùng khác và thất bại.

## 3. Bất biến và đặc tả logic của bảng băm

Gọi trạng thái logic của một bảng Map là ánh xạ hữu hạn `M` từ tập khóa `K` đến tập giá trị `V`. Mỗi khóa có **tối đa một giá trị hiện hành**:

\[
M:K\rightharpoonup V.
\]

Đây là ánh xạ bộ phận: không phải mọi khóa trong miền đều đang có bản ghi.

Một cách đặc tả thao tác:

| Thao tác | Trường hợp | Kết quả mong muốn |
| --- | --- | --- |
| `put(k,v)` | `k` chưa có | Thêm một cặp mới; kích thước tăng 1 |
| `put(k,v)` | `k` đã có | Cập nhật giá trị thành `v`; không thêm bản sao khóa |
| `get(k)` | `k` có | Trả đúng giá trị gắn với `k` |
| `get(k)` | `k` chưa có | Trả dấu hiệu “không tồn tại” theo hợp đồng |
| `contains(k)` | Bất kỳ | Trả `true` khi và chỉ khi khóa tồn tại |
| `erase(k)` | `k` có | Loại bản ghi; kích thước giảm 1 |
| `erase(k)` | `k` chưa có | Không thay đổi bảng |

Bất biến logic **không chứa hai bản ghi có khóa bằng nhau** được duy trì bằng thao tác `put`: trước khi thêm một mục mới, phải tìm xem khóa ấy đã tồn tại chưa.

### 3.1. Bất biến biểu diễn tối thiểu

Ngoài tính duy nhất ở mức Map, một hash table cần:

1. **Định vị nhất quán:** cách tính hash/index khi tìm phải phù hợp với cách tính lúc chèn, hoặc cơ chế rehash phải di chuyển bản ghi đến đúng vị trí mới.
2. **Phân biệt va chạm:** khi nhiều khóa có cùng bucket hay cùng chuỗi thăm dò, phải kiểm tra **equality** chứ không chỉ so hash.
3. **Không bỏ sót:** đường tìm từ bucket ban đầu phải đến được khóa đang tồn tại nếu không có cập nhật đồng thời không được đồng bộ.
4. **Đếm đúng:** `size` là số khóa phân biệt đang có, không phải số bucket có dữ liệu.
5. **Vòng đời khóa ổn định:** những đặc tính quyết định hash và equality của khóa không được thay đổi theo cách phá định vị trong lúc khóa vẫn đang nằm trong bảng.

Chẳng hạn, sau khi chèn `(17,"B")` vào bucket `3`, tìm `17` phải kiểm tra các mục trong bucket `3` cho đến khi gặp khóa bằng `17`, rồi trả `"B"`. Trả ngay `"A"` chỉ vì `10` cũng thuộc bucket `3` là sai.

## 4. Xử lý va chạm bằng separate chaining

Với **separate chaining**, mỗi bucket giữ một tập/chuỗi các mục có cùng chỉ số băm ban đầu. Có thể tổ chức bằng linked list, mảng nhỏ hoặc cấu trúc khác; về mặt khái niệm, thao tác như sau.

**Tra cứu `get(k)`:**

1. Tính `i = index(k)`.
2. Duyệt các mục trong bucket `i`.
3. So sánh **khóa thực tế** với `k`; nếu bằng nhau, trả giá trị.
4. Duyệt hết bucket mà không khớp thì báo vắng mặt.

**Chèn/cập nhật `put(k,v)`:** tìm bucket và khóa như trên; nếu có khóa, cập nhật giá trị, còn không thì tạo thêm một mục vào bucket.

**Xóa `erase(k)`:** tìm mục có khóa bằng `k` trong bucket và loại mục ấy; không xóa các mục va chạm khác.

Ví dụ, khi `get(17)` trên sơ đồ ở mục 2:

```text
index(17) = 3
bucket 3:
  so khóa 17 với 10 -> khác
  so khóa 17 với 17 -> bằng -> trả "B"
```

**Tính đúng** không phụ thuộc việc các mục trong bucket được sắp xếp; **thời gian** phụ thuộc số mục cần duyệt.

### 4.1. Cài đặt Python tối giản cho khóa nguyên

Ví dụ sau sử dụng danh sách các bucket, mỗi bucket chứa các cặp `(key,value)`. Hàm định vị `key % capacity` được chọn cho dễ theo dõi; nó tương ứng việc lấy khóa số nguyên làm hash code trong mô hình đơn giản. Để tránh trùng khóa, `put` tìm và cập nhật cặp cũ trước khi thêm.

```python
class ChainedIntMap:
    """Hash map phục vụ học tập: khóa int, giá trị str."""

    def __init__(self, capacity: int = 7) -> None:
        if capacity <= 0:
            raise ValueError("capacity phải dương")
        self._buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(capacity)
        ]
        self._size = 0

    def _index(self, key: int) -> int:
        return key % len(self._buckets)

    def _resize(self, new_capacity: int) -> None:
        new_buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(new_capacity)
        ]
        for bucket in self._buckets:
            for key, value in bucket:
                new_buckets[key % new_capacity].append((key, value))
        self._buckets = new_buckets
        # _size không đổi: chỉ chuyển vị trí, không thêm khóa.

    def put(self, key: int, value: str) -> bool:
        """True nếu thêm khóa mới; False nếu cập nhật khóa có sẵn."""
        bucket = self._buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        bucket.append((key, value))
        self._size += 1
        if self._size * 4 > len(self._buckets) * 3:
            self._resize(len(self._buckets) * 2)
        return True

    def get(self, key: int) -> str | None:
        """Trả None nếu khóa không có; giá trị lưu được giới hạn là str."""
        for stored_key, value in self._buckets[self._index(key)]:
            if stored_key == key:
                return value
        return None

    def erase(self, key: int) -> bool:
        bucket = self._buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self._size -= 1
                return True
        return False

    def size(self) -> int:
        return self._size


table = ChainedIntMap(capacity=7)
assert table.put(10, "A") is True
assert table.put(17, "B") is True
assert table.put(24, "C") is True
assert table.put(5, "D") is True
assert table.size() == 4

assert table.get(17) == "B"   # Dù va chạm với 10 và 24.
assert table.get(31) is None # Cũng về bucket 3, nhưng chưa tồn tại.

assert table.put(17, "B2") is False  # Chỉ cập nhật.
assert table.size() == 4
assert table.get(17) == "B2"

assert table.erase(17) is True
assert table.erase(17) is False
assert table.size() == 3
assert table.get(10) == "A"
assert table.get(24) == "C"

# Đưa thêm khóa để vượt hệ số tải 0,75 và kích hoạt _resize.
assert table.put(31, "E") is True
assert table.put(12, "F") is True
assert table.put(19, "G") is True
assert table.get(31) == "E"
assert table.get(12) == "F"
assert table.get(19) == "G"
```

Ở mã này, `_resize` cấp lại mảng bucket và phân phối **tất cả khóa hiện có** theo `new_capacity`. Tên `rehash` thường chỉ quá trình tính lại vị trí và đặt lại các mục khi cấu trúc bảng thay đổi.

**Giới hạn của ví dụ:** `key % capacity` không phải một hàm băm chống phân bố xấu hay khóa đối kháng; các khóa có cấu trúc đặc biệt có thể va chạm hàng loạt. Bộ cài dùng các bucket là list nên xóa mục giữa bucket còn phải dịch phần tử trong list. Đây là mô hình để giải thích ánh xạ và bất biến, không phải một bảng băm tối ưu cho hệ thống thực.

### 4.2. Trường hợp xấu của chaining

Nếu `n` khóa đều vào **cùng một bucket**, tìm khóa cuối hoặc khóa vắng mặt cần kiểm tra `Θ(n)` mục:

```text
bucket 3: k1 -> k2 -> k3 -> ... -> kn
                                       ^
                           tìm kn: có thể duyệt n khóa
```

Vì vậy, “hash table tra cứu `O(1)`” là cách nói thiếu điều kiện. Đối với chaining dưới giả định băm phân bố gần đều, độ dài bucket trung bình nhỏ; nhưng trong trường hợp xấu, tra cứu vẫn có thể `O(n)`.

## 5. Xử lý va chạm bằng open addressing

**Open addressing** (*định địa chỉ mở*) dùng **chính các ô trong một mảng bảng** để đặt bản ghi. Nếu ô ban đầu đã bị chiếm bởi một khóa khác, thuật toán **thăm dò** (*probe*) những ô khác theo một dãy được quy định.

Một quy tắc đơn giản là **linear probing**:

\[
\operatorname{probe}(k,t)=(H(k)+t)\bmod m,\qquad t=0,1,2,\ldots
\]

Giả sử `m=7`, mọi ô ban đầu rỗng, ta chèn lần lượt `10,17,24,5`:

| Khóa | Ô ban đầu | Kiểm tra lần lượt | Ô thực tế được dùng |
| ---: | ---: | --- | ---: |
| 10 | 3 | 3 rỗng | 3 |
| 17 | 3 | 3 đã có 10; 4 rỗng | 4 |
| 24 | 3 | 3 có 10; 4 có 17; 5 rỗng | 5 |
| 5 | 5 | 5 có 24; 6 rỗng | 6 |

Trạng thái:

```text
index:  0    1    2    3     4     5     6
slot:   —    —    —   (10)  (17)  (24)   (5)
```

Muốn tìm `24`, chương trình **không thể chỉ đọc ô 3**. Nó phải đi theo cùng dãy probe: ô `3` khác khóa, ô `4` khác khóa, ô `5` bằng `24`.

### 5.1. Tại sao cần kiểm tra khóa tại từng ô?

Cùng một dãy probe có thể phục vụ nhiều khóa. Nếu dừng ở ô đầu tiên đã chứa dữ liệu và trả ngay giá trị, chương trình sẽ nhầm các khóa va chạm. Điều kiện kết thúc tìm kiếm thường là:

- **Thấy ô đang giữ khóa bằng khóa cần tìm:** tìm thấy.
- **Thấy ô chưa bao giờ được sử dụng:** trong mô hình linear probing không bị phá, khóa không thể nằm ở phía sau ô này trong dãy probe.
- **Đã kiểm tra đủ phạm vi của chuỗi probe:** kết luận vắng mặt hoặc bảng đầy tùy thao tác.

Một ô từng chứa khóa rồi bị xóa **không giống** ô chưa bao giờ sử dụng. Nếu xóa `17` khỏi ô `4` và biến ô `4` thành “rỗng chưa dùng”, tìm `24` có thể dừng sớm ở ô `4` và bỏ sót `24` ở ô `5`.

### 5.2. Dấu mộ (*tombstone*) và xóa

Một cách giải quyết là dùng ba trạng thái ô:

1. **EMPTY:** chưa từng có mục; có thể kết thúc tìm không thấy.
2. **OCCUPIED:** đang chứa cặp khóa–giá trị.
3. **DELETED/TOMBSTONE:** từng có mục nhưng đã xóa; **phải tiếp tục thăm dò** khi tìm.

```text
Sau xóa 17:
index:  0    1    2    3      4          5      6
slot:   —    —    —   (10)  TOMBSTONE   (24)    (5)

Tìm 24: kiểm tra 3 -> qua tombstone 4 -> gặp 24 ở 5.
```

Tombstone còn có thể được tái sử dụng khi chèn, nhưng thao tác chèn phải tìm đủ để bảo đảm không tồn tại **khóa trùng ở một ô xuất hiện muộn hơn** trong dãy probe. Khi có quá nhiều tombstone, chương trình có thể cần tái xây bảng để giữ hiệu năng.

Các phương án khác gồm **quadratic probing** và **double hashing**. Chúng thay đổi thứ tự thăm dò và có điều kiện đúng riêng; không phải mọi công thức bước nhảy đều thăm được mọi ô. Riêng linear probing có nhược điểm **primary clustering**: những đoạn ô đã chiếm liền nhau làm các lần tìm/chèn sau dài hơn.

### 5.3. Chaining và open addressing không thể tráo quy tắc xóa

| Thuộc tính | Separate chaining | Open addressing |
| --- | --- | --- |
| Vị trí lưu bản ghi | Mỗi bucket chứa nhiều mục, ví dụ chuỗi/mảng nhỏ | Các mục nằm trong chính các ô bảng |
| Khi va chạm | Thêm vào bucket và so khóa khi tìm | Theo dãy probe đến ô phù hợp |
| Xóa | Loại đúng mục trong bucket | Phải giữ đường tìm hợp lệ, ví dụ tombstone hoặc dời/rehash thích hợp |
| Khi bảng tải cao | Bucket dài hơn, tìm tốn hơn | Chuỗi probe dài, có thể cần thêm ô trống |
| Bộ nhớ | Mảng bucket cộng vùng các mục | Mảng ô cùng metadata trạng thái |
| Tính cục bộ nhớ | Phụ thuộc cách lưu bucket/nút | Thường có thể hưởng lợi từ mảng ô liên tiếp |

Hai chiến lược đều dựa vào **cùng nguyên lý hash xác định vùng bắt đầu**, nhưng bất biến biểu diễn của chúng rất khác.

## 6. Hệ số tải `α` và khi nào phải mở rộng

Gọi:

- `n`: số cặp khóa–giá trị đang tồn tại.
- `m`: số bucket (đối với chaining) hoặc số ô lưu trữ (đối với open addressing).
- `α=n/m`: **hệ số tải** (*load factor*).

Với `n=4`, `m=7`:

\[
\alpha=\frac{4}{7}\approx 0{,}571.
\]

Hệ số tải cho biết mức độ sử dụng bảng, nhưng cách diễn giải phụ thuộc chiến lược va chạm.

### 6.1. Chaining

Mỗi bucket có thể chứa nhiều khóa, nên `n` có thể lớn hơn `m` và `α` có thể **lớn hơn 1**. Nếu giả định các khóa phân tán gần đều vào các bucket, số mục trung bình của một bucket là `α`; tìm trong bucket thường có thời gian theo số mục ấy.

Khi `α` tăng quá cao, thời gian kiểm tra các bucket tăng. Bảng có thể tăng `m`, rồi phân phối lại toàn bộ `n` khóa để giảm độ dài bucket trung bình.

### 6.2. Open addressing

Mỗi ô chính chỉ chứa tối đa một bản ghi hiện hành, nên số bản ghi `n` không vượt số ô `m`. Để thăm dò hiệu quả, bảng thường phải giữ một tỷ lệ ô trống đủ lớn; khi `α` tiến gần 1, quá trình probe có thể trở nên rất dài.

Nếu dùng tombstone, việc chỉ nhìn `n/m` có thể **đánh giá thấp mức độ cản trở của các ô đã bị xóa**. Một số triển khai theo dõi cả số ô đã từng được sử dụng hoặc số tombstone để quyết định khi nào tái xây bảng.

Không có một ngưỡng tải đúng cho tất cả các kiểu bảng băm. Ngưỡng thích hợp phụ thuộc chiến lược xử lý va chạm, đặc tính bộ nhớ, khóa, dữ liệu thực tế và mục tiêu độ trễ.

## 7. Rehash: vị trí khóa có thể thay đổi dù khóa không đổi

Khi tăng bảng từ `m` lên `m'` bucket, những vị trí ban đầu phải được tính lại:

\[
\operatorname{index}_{\mathrm{new}}(k)=H(k)\bmod m'.
\]

Ví dụ nếu chuyển từ `m=7` sang `m'=13`:

| Khóa | Vị trí với 7 bucket | Vị trí với 13 bucket |
| ---: | ---: | ---: |
| 10 | 3 | 10 |
| 17 | 3 | 4 |
| 24 | 3 | 11 |
| 5 | 5 | 5 |

Ba khóa vốn va chạm ở bucket `3` có thể được tách ra. Nhưng thay kích thước bảng **không bảo đảm mọi va chạm biến mất**: những khóa khác vẫn có thể trùng bucket mới, hoặc phân bố mới có vấn đề.

**Rehash** thường gồm:

1. Cấp phát mảng bucket/ô mới.
2. Lần lượt lấy mọi bản ghi đang tồn tại.
3. Tính vị trí trong bảng mới và áp dụng lại chiến lược xử lý va chạm.
4. Hoàn tất chuyển sang bảng mới và giải phóng hoặc tái sử dụng vùng cũ theo hợp đồng.

Trong mô hình mỗi lần xử lý khóa tốn hằng số, một lần rehash thường cần `O(n+m')` thao tác khi tính cả khởi tạo mảng mới, với `n` bản ghi và `m'` ô mới. Nếu `m'=Θ(n)`, thường tóm tắt là `O(n)`.

### 7.1. Tại sao thêm một mục đôi khi tốn `O(n)`?

Một lần `put` bình thường chỉ tìm trong bucket hoặc probe vài ô. Nhưng nếu thao tác ấy làm hệ số tải vượt ngưỡng và kích hoạt rehash, chương trình có thể phải chuyển lại toàn bộ `n` mục. Vì vậy **một lần thêm đơn lẻ** có thể tốn tuyến tính.

Nếu bảng dùng chính sách tăng trưởng hình học (ví dụ tăng kích thước theo một hệ số lớn hơn 1) và các giả định phân bố/hash thích hợp, chi phí các lần tái cấp phát có thể được phân bổ theo nhiều thao tác: thêm có thể đạt `O(1)` **khấu hao kỳ vọng**. Không được thay phát biểu này thành “mọi lần thêm chắc chắn `O(1)`”.

### 7.2. Rehash và các tay nắm đến phần tử

Khi bảng tổ chức lại, **vị trí bucket, đường probe và thứ tự duyệt** có thể thay đổi. Do đó:

- Không lưu chỉ số bucket như **định danh ổn định** của một khóa.
- Bộ duyệt (*iterator*) có thể bị mất hiệu lực sau rehash, tùy container.
- Quy tắc hợp lệ của **pointer/reference** đến phần tử không nhất thiết giống quy tắc iterator. Ví dụ, trong C++ `std::unordered_map`, rehash làm mất hiệu lực iterator nhưng không làm mất hiệu lực tham chiếu hoặc con trỏ đến phần tử còn tồn tại. Xóa chính phần tử đó vẫn làm những tay nắm đến nó mất hiệu lực.

Vì vậy cần đọc hợp đồng API cụ thể; không được khẳng định mọi địa chỉ phần tử trong mọi hash table đều sẽ đổi sau rehash.

## 8. Vì sao tra cứu “thường là `O(1)`” nhưng không chắc chắn?

Trong phân tích hash table, các giả định có vai trò quyết định:

1. Tính hash của một khóa, định vị bucket/ô, kiểm tra equality và truy cập một vị trí nhớ có chi phí phù hợp.
2. Hash phân tán khóa đủ tốt, hoặc dùng mô hình băm ngẫu nhiên thích hợp.
3. Hệ số tải được giữ trong miền phù hợp bằng chính sách cấp phát/rehash.
4. Các khóa không bị thay đổi theo cách làm hỏng hash/equality khi đang nằm trong bảng.

### 8.1. Separate chaining: theo độ dài bucket

Với chaining, nếu mỗi bucket trung bình chứa `α=n/m` phần tử và phân bố khóa đủ đều, một tìm kiếm có chi phí **kỳ vọng** cỡ:

\[
O(1+\alpha).
\]

Nếu duy trì `α=O(1)`, cận kỳ vọng là `O(1)`. Nếu có `n` khóa cùng vào một bucket, tìm khóa cuối hoặc khóa vắng mặt có thể cần `Θ(n)` phép so sánh.

### 8.2. Open addressing: theo số ô phải probe

Với open addressing, độ dài tìm kiếm phụ thuộc số ô cần probe trước khi gặp khóa hoặc một ô kết thúc hợp lệ. Trong một mô hình băm đều phù hợp và hệ số tải được giữ thấp hơn 1 bằng một hằng số, thời gian **kỳ vọng** cho tìm/thêm có thể là `O(1)`.

Nhưng phân bố khóa không đều, clustering, quá nhiều tombstone hoặc bảng gần đầy đều có thể làm số probe lớn. Với một bảng có `n` mục, trường hợp xấu của một phép tìm có thể đạt `O(n)` hoặc `O(m)` bước, tùy thiết kế và điều kiện bảng.

### 8.3. Đừng quên chi phí của khóa

Nếu khóa là một số nguyên nằm trong một từ máy, hash và so sánh thường được mô hình hóa là `O(1)`. Với khóa là chuỗi `L` ký tự, tính hash có thể cần đọc `Θ(L)` ký tự, còn so sánh hai khóa có thể phải kiểm tra nhiều ký tự.

Do đó, ngay cả khi số bucket cần thăm dò có kỳ vọng hằng số, **thời gian tổng của `get("chuoi-rat-dai")`** không nhất thiết hằng số theo chiều dài khóa. Khi phân tích, hãy nêu rõ kích thước khóa là cố định hay đang được tính vào đầu vào.

### 8.4. Bảng tổng hợp

| Thao tác | Hash table có phân bố tốt, tải được quản lý | Trường hợp xấu có thể xảy ra |
| --- | --- | --- |
| Tra khóa `get/contains` | `O(1)` kỳ vọng, nếu hash/equality khóa coi là hằng số | `O(n)` khi nhiều va chạm (hoặc theo số ô probe) |
| Thêm khóa `put` | `O(1)` kỳ vọng, thường khấu hao qua rehash | `O(n)` hoặc nhiều hơn khi phải rehash/tái tổ chức |
| Xóa khóa `erase` | `O(1)` kỳ vọng | `O(n)` khi phải kiểm tra dãy va chạm dài |
| Duyệt toàn bộ `n` mục | `Θ(n)` mục để xử lý, có thể có chi phí quét bucket/ô | Phụ thuộc số ô/bucket và cách tổ chức |
| Rehash sang `m'` ô | `O(n+m')` khi tính cả khởi tạo ô và phân phối lại | Thêm chi phí hash/equality và cấp phát thực tế |
| Bộ nhớ lưu bảng | Thường `O(n+m)` ô/bucket cùng các mục, nếu m quản lý theo n | Overhead có thể lớn khi để bảng quá thưa |

Các cận ở bảng không phải lời hứa về mọi thư viện: một số triển khai dùng cấu trúc bổ trợ hoặc chiến lược đặc biệt để hạn chế va chạm. Muốn có bảo đảm cụ thể, cần đọc tài liệu của container và mô hình chi phí tương ứng.

## 9. Điều kiện hash/equality phải nhất quán

### 9.1. Khóa bằng nhau phải băm như nhau

Đối với một cấu trúc dùng phép bằng nhau `eq(a,b)` và hàm băm `H`:

\[
eq(a,b)=\mathrm{true}\quad\Longrightarrow\quad H(a)=H(b).
\]

Nếu `H(a)=H(b)`, hai khóa **vẫn có thể khác nhau** và phải được phân biệt bằng `eq`.

Ví dụ, nếu hai người dùng được coi là cùng định danh khi có cùng `tenant_id` và `user_id`, thì cả hash và equality phải dựa trên **cùng ý nghĩa khóa** ấy.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserKey:
    tenant_id: int
    user_id: int


scores: dict[UserKey, int] = {}
scores[UserKey(1, 42)] = 10
scores[UserKey(1, 42)] = 15  # Cập nhật khóa bằng nhau.
scores[UserKey(2, 42)] = 20  # Khác tenant, là khóa khác.

assert len(scores) == 2
assert scores[UserKey(1, 42)] == 15
assert scores[UserKey(2, 42)] == 20
```

`@dataclass(frozen=True)` giúp giữ các trường khóa không bị sửa theo API thông thường. Nếu trường của khóa lại trỏ tới một đối tượng mutable phức tạp hoặc `__hash__`/`__eq__` được viết tùy chỉnh sai, vẫn cần kiểm tra tính ổn định của khóa.

### 9.2. Không sửa khóa trong lúc nó đang nằm trong bảng

Giả sử một đối tượng đã được lưu ở bucket được tính từ `id=42`. Nếu ứng dụng sửa `id` của **chính đối tượng đang làm khóa** thành `99`, lần tra cứu sau có thể đi tới bucket khác. Tùy ngôn ngữ và cách cài, bảng có thể không tìm thấy đối tượng hoặc vi phạm bất biến.

Nguyên tắc an toàn: **dùng khóa có ý nghĩa bất biến**. Khi cần đổi định danh, xóa cặp theo khóa cũ rồi chèn theo khóa mới qua API thích hợp. Nếu bản ghi nghiệp vụ có thuộc tính thay đổi liên tục, tách **khóa ổn định** khỏi **giá trị mutable** được lưu trong map.

### 9.3. Không dùng giá trị hash làm khóa lưu bền vững

Hash thường không duy nhất, và một số runtime có thể **ngẫu nhiên hóa seed băm giữa các lần chạy**. Trong Python, giá trị `hash()` của một số kiểu như chuỗi có thể thay đổi giữa các tiến trình. Bảng băm trong bộ nhớ có thể dùng giá trị băm này nội bộ, nhưng ứng dụng không nên lưu nó làm **ID vĩnh viễn** hay giả định chỉ số bucket cũ vẫn có nghĩa sau khởi động lại.

Hàm băm của hash table thường **không phải hash mật mã**. Nhu cầu lưu mật khẩu, xác thực nội dung hay chống sửa đổi thông điệp dùng các thuật toán và giao thức bảo mật riêng; không thay chúng bằng phép `key % m` hay `hash()` của ngôn ngữ.

## 10. Python `dict` và `set`: dùng bảng băm qua ADT

Python `dict` cung cấp ánh xạ từ khóa hashable sang giá trị; `set` cung cấp sự hiện diện của những phần tử hashable. Các thao tác theo khóa là cách thuận tiện để sử dụng ý tưởng bảng băm mà không tự quản lý bucket.

### 10.1. Map với `dict`

```python
stock: dict[str, int] = {}
stock["SKU-104"] = 12
stock["SKU-205"] = 7
stock["SKU-104"] = 15      # Cập nhật giá trị, không tạo khóa thứ hai.

assert len(stock) == 2
assert stock["SKU-104"] == 15
assert stock.get("SKU-999") is None
assert "SKU-205" in stock

removed = stock.pop("SKU-205")
assert removed == 7
assert "SKU-205" not in stock
```

**Lưu ý về `None`:** nếu cho phép giá trị chính là `None`, kết quả `stock.get(k) is None` không phân biệt được “khóa vắng mặt” với “khóa tồn tại và có giá trị `None`”. Khi đó dùng `k in stock`, một sentinel riêng hoặc API có trạng thái tồn tại tách biệt.

Python `dict` hiện duy trì **thứ tự chèn** theo hợp đồng ngôn ngữ, nhưng đó là đặc tính của **API Python**, không phải tính chất phổ quát của mọi hash map. Việc đổi giá trị của khóa hiện có không biến nó thành một khóa mới; thứ tự khóa cũng không phải thứ tự sắp xếp từ điển.

### 10.2. Set: chỉ cần biết phần tử có tồn tại

```python
processed_ids: set[str] = set()
for event_id in ["E01", "E02", "E01", "E03"]:
    if event_id not in processed_ids:
        processed_ids.add(event_id)

assert processed_ids == {"E01", "E02", "E03"}
assert len(processed_ids) == 3
```

Đối với `set`, một giá trị đã có được thêm lần nữa không làm tăng số phần tử. Bộ lưu trữ không nhất thiết giữ thứ tự chèn; nếu cần duy trì thứ tự sự kiện ban đầu, hãy kết hợp Set với một danh sách kết quả theo thứ tự lần đầu.

### 10.3. Các giới hạn và lỗi thực tế

- Không dùng một `list` mutable làm khóa `dict` hay phần tử `set` trong Python; nó không hashable theo mặc định.
- Không tự ý thay thuộc tính quyết định hash/equality của đối tượng khóa đang lưu.
- Không suy thời gian tìm kiếm **chắc chắn** `O(1)` từ cú pháp `dictionary[key]`; cận phụ thuộc mô hình và triển khai.
- Không dùng hash của khóa để khẳng định hai đối tượng bằng nhau: phải kiểm tra equality.
- Nếu nhiều luồng/tiến trình cùng thao tác trên dữ liệu, việc “kiểm tra trước rồi ghi” gồm nhiều bước không mặc nhiên nguyên tử; cần cơ chế đồng bộ phù hợp.

## 11. C++ `std::unordered_map` và ranh giới hợp đồng API

Trong C++, `std::unordered_map<Key,T>` cung cấp bảng ánh xạ khóa đến giá trị; `std::unordered_set<Key>` cung cấp tập khóa duy nhất. Trái với `std::map` được tổ chức theo thứ tự khóa, các container có chữ `unordered` không cung cấp thứ tự duyệt được sắp xếp.

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> stock;
    stock.emplace("SKU-104", 12);
    stock.emplace("SKU-205", 7);

    auto [it, inserted] = stock.emplace("SKU-104", 99);
    assert(!inserted);            // emplace không cập nhật khóa đã có.
    assert(it->second == 12);

    stock.insert_or_assign("SKU-104", 15); // Cập nhật hoặc thêm mới.
    assert(stock.at("SKU-104") == 15);

    auto found = stock.find("SKU-205");
    assert(found != stock.end());
    assert(found->second == 7);

    stock.erase("SKU-205");
    assert(stock.find("SKU-205") == stock.end());

    stock.reserve(100);           // Có thể gây rehash.
    assert(stock.at("SKU-104") == 15);
}
```

Một số khác biệt API đáng nhớ:

- `emplace` không thay giá trị khi khóa đã tồn tại; dùng `insert_or_assign` nếu muốn hành vi cập nhật.
- `at(k)` ném `std::out_of_range` nếu vắng khóa, còn `find(k)` trả `end()`.
- `operator[](k)` trên `std::unordered_map` có thể **chèn một giá trị mặc định** khi khóa chưa có; không nên dùng chỉ để thử tồn tại nếu không muốn thay đổi bảng.
- `reserve` và `rehash` có thể làm **iterator mất hiệu lực**; những bảo đảm riêng cho tham chiếu/con trỏ đến phần tử còn sống phải được phân biệt với iterator.

So sánh ngắn:

| Cấu trúc | Đặc tính | Tra cứu chính xác |
| --- | --- | --- |
| `std::unordered_map` | Tra theo hash; không duy trì thứ tự sắp khóa | `O(1)` trung bình, trường hợp xấu có thể `O(n)` |
| `std::map` | Duy trì thứ tự khóa bằng cấu trúc có thứ tự | `O(log n)` |
| Mảng bản ghi đã sắp | Truy cập theo chỉ số; tra nhị phân theo khóa | `O(log n)`, cập nhật vị trí có thể `O(n)` |

## 12. Ví dụ thiết kế: kho hàng và tra cứu định danh

Một hệ thống cần:

1. Tra tồn kho theo **mã sản phẩm** hàng nghìn lần mỗi giây.
2. Cập nhật số lượng sản phẩm theo mã.
3. Đôi lúc xuất báo cáo theo **thứ tự tăng của mã**.

Một Hash Map là lựa chọn đáng cân nhắc cho hai nhu cầu đầu, vì tra/cập nhật theo khóa có thể hiệu quả khi phân bố tốt. Nhưng bảng băm **không tự duy trì thứ tự khóa tăng**. Để lập báo cáo có thứ tự, có thể:

- Lấy các cặp từ map rồi sắp xếp theo mã, thường `O(n log n)` phép so sánh theo khóa.
- Hoặc dùng cấu trúc có thứ tự như cây tìm kiếm cân bằng nếu truy vấn khoảng và báo cáo theo thứ tự diễn ra thường xuyên.
- Hoặc duy trì **một chỉ mục phụ** có thứ tự, chấp nhận thêm chi phí đồng bộ cập nhật và bộ nhớ.

### 12.1. Trường hợp không nên chọn Hash Map chỉ vì `O(1)`

Nếu bảng có vài phần tử và chỉ có một truy vấn, duyệt tuyến tính đơn giản có thể rẻ hơn cả việc xây và quản lý bảng băm. Nếu cần tìm “khóa nhỏ nhất lớn hơn `x`” hay mọi khóa trong khoảng `[a,b]`, cấu trúc có thứ tự thường diễn đạt yêu cầu trực tiếp hơn.

Nếu khóa nằm trong miền số nguyên nhỏ, cố định và **đặc**, một mảng truy cập trực tiếp bằng ID (hoặc bitset cho thành viên) có thể bỏ qua chi phí hash và xử lý va chạm, đổi lại phải dùng bộ nhớ theo toàn miền. Nếu miền cực lớn nhưng chỉ vài khóa hiện diện, bảng băm có thể tiết kiệm bộ nhớ hơn một mảng đánh chỉ số toàn miền.

### 12.2. An toàn khi xử lý dữ liệu không tin cậy

Nếu khách hàng có thể kiểm soát khóa gửi đến, một hash quá đơn giản có thể bị tạo nhiều va chạm cố ý, làm chi phí mỗi yêu cầu tăng mạnh. Các triển khai thực tế có thể dùng trộn bit, seed ngẫu nhiên hoặc kỹ thuật phòng chống va chạm tùy môi trường.

Không có chiến lược nào thay thế được giới hạn kích thước dữ liệu đầu vào, giám sát độ trễ và bảo vệ tài nguyên. Khi hiệu năng trường hợp xấu là yêu cầu cứng, cân nhắc cấu trúc có bảo đảm phù hợp hoặc kiến trúc bổ sung thay vì mặc định mọi hash table đều nhanh trong mọi trường hợp.

## 13. Các lỗi thường gặp và cách tự kiểm tra

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Đồng nhất hash code với vị trí chính xác của khóa | Gặp va chạm thì trả nhầm bản ghi | Dùng bước ánh xạ bucket/ô và so equality |
| Cho rằng hash giống nhau nghĩa là khóa bằng nhau | Gộp hai khóa khác thành một | Coi hash là tín hiệu định vị, không phải chứng minh bằng nhau |
| Dùng hàm băm phân bố kém với khóa có quy luật | Bucket dày hoặc dãy probe dài | Thiết kế/kiểm thử phân bố hash và chiến lược xử lý va chạm |
| Chèn khóa trùng mà không kiểm tra | Bất biến một khóa–một giá trị bị phá | Tìm khóa có sẵn rồi cập nhật giá trị |
| Xóa ô open addressing thành EMPTY ngay | Có thể làm mất đường tìm đến khóa khác | Dùng tombstone hoặc quy tắc dời/rehash đúng |
| Không rehash sau khi tăng số bucket | Những khóa cũ nằm sai vị trí theo công thức mới | Phân phối lại tất cả mục khi thay mô hình định vị |
| Tuyên bố “hash table luôn `O(1)`” | Bỏ qua va chạm, tải cao và rehash | Nêu kỳ vọng, giả định và trường hợp xấu |
| Dùng `index = hash % m` với `m=0` | Phép chia lấy dư không hợp lệ | Luôn bảo đảm số bucket/ô dương |
| Quên xử lý số hash âm hoặc khác biệt phép modulo giữa ngôn ngữ | Tạo chỉ số âm hoặc ngoài mảng | Chuẩn hóa chỉ số về `[0,m)`, theo ngôn ngữ đang dùng |
| Sửa trường ảnh hưởng hash/equality khi khóa đã được lưu | Tra lại khóa thất bại hoặc sai | Dùng khóa bất biến, đổi khóa qua xóa/thêm |
| Giả định thứ tự duyệt hash map là thứ tự khóa | Kết quả báo cáo thiếu ổn định hoặc không sắp | Sắp kết quả hoặc dùng ordered map |
| Giữ iterator qua rehash không kiểm tra hợp đồng | Có thể dùng iterator mất hiệu lực | Lấy lại iterator theo khóa sau cập nhật |
| Đo `O(1)` mà bỏ qua chi phí hash chuỗi dài | Ước lượng sai thời gian | Tính thêm kích thước khóa và chi phí so sánh |
| Thao tác kiểm tra-rồi-thêm giữa nhiều luồng không đồng bộ | Có thể cập nhật trùng hoặc mất dữ liệu | Dùng API đồng bộ/khóa/giao dịch thích hợp |

### 13.1. Checklist bất biến khi tự cài bảng băm

Sau mỗi thao tác, có thể kiểm tra:

1. `size` bằng đúng số khóa **phân biệt** hiện đang lưu, không phải số ô không rỗng trong chaining.
2. Mỗi mục đang lưu phải tìm lại được bằng `get(key)` và nhận đúng value.
3. Hai khóa bằng nhau không thể tồn tại thành hai bản ghi logic khác nhau.
4. Nếu dùng chaining, mục phải thuộc đúng bucket theo `index(key)` hiện tại.
5. Nếu dùng open addressing, dãy probe từ vị trí bắt đầu phải dẫn đến mục mà không bị chặn bởi một ô EMPTY được xử lý sai.
6. Sau rehash, toàn bộ cặp khóa–giá trị được bảo toàn và các mục được định vị lại đúng.
7. Xóa một khóa không làm mất khả năng tìm các khóa khác có va chạm.

Một cách kiểm thử mạnh cho hiện thực học tập là tạo nhiều dãy thao tác ngẫu nhiên và đối chiếu trạng thái với `dict` chuẩn, nhưng bước STEP 4 này chỉ xây dựng **nội dung lý thuyết và ví dụ**, không chạy vòng kiểm định chuyên môn của bài.

## 14. Bài tập vận dụng

**Bài 1 — Ánh xạ và va chạm.** Với `m=7`, `H(k)=k`, hãy tính bucket của các khóa `10,17,24,5,31`. Những khóa nào va chạm? Vì sao hash/bucket bằng nhau không có nghĩa là cùng khóa?

**Bài 2 — Dò trong chaining.** Một bảng có bucket `3` chứa các cặp `(10,"A"), (17,"B"), (24,"C")`. Mô tả các phép so sánh khi `get(24)`, `get(31)` và `put(17,"B2")`. Kích thước bảng thay đổi thế nào sau cập nhật?

**Bài 3 — Linear probing.** Cho bảng có `m=7` ô, mọi ô rỗng. Chèn lần lượt `10,17,24,5` với `probe(k,t)=(k+t) mod 7`. Hãy ghi vị trí thực tế và dãy ô được kiểm tra khi tìm `24`.

**Bài 4 — Xóa đúng.** Tiếp bài 3, xóa khóa `17` ở ô `4`. Vì sao đánh dấu ô `4` là EMPTY có thể khiến tìm `24` sai? Mô tả vai trò của tombstone.

**Bài 5 — Hệ số tải.** Với `n=18` khóa và `m=12` bucket theo chaining, tính `α`. Giá trị ấy có hợp lệ không? Nếu chuyển sang open addressing với 12 ô, việc lưu đồng thời 18 khóa có khả thi không?

**Bài 6 — Rehash.** Khi đổi từ 7 sang 13 bucket, các khóa `10,17,24,5` có vị trí ban đầu mới nào? Có thể chỉ thay `m` mà để nguyên các mục trong bucket cũ không?

**Bài 7 — Bằng nhau và băm.** Hai khóa `a` và `b` được coi là bằng nhau theo ID nhưng hàm băm lại dùng cả tên hiển thị có thể thay đổi. Điều gì có thể sai? Hãy đưa ra quy tắc hash/equality phù hợp.

**Bài 8 — Phân tích chi phí.** Vì sao `get` trong hash table có thể là `O(1)` kỳ vọng nhưng `O(n)` trường hợp xấu? Vì sao một `put` có thể gây công việc `O(n)` dù không có va chạm nghiêm trọng?

**Bài 9 — Chọn cấu trúc.** Chọn giữa mảng chưa sắp, mảng đã sắp, bảng băm và cây cân bằng cho: (a) tra chính xác SKU thường xuyên; (b) duyệt SKU trong khoảng `[a,b]` thường xuyên; (c) chỉ tra một lần trong ba bản ghi; (d) ID nguyên trong miền `0..999` với phần lớn ID đều hiện diện. Giải thích.

**Bài 10 — Kiểm thử.** Đề xuất ít nhất sáu ca kiểm thử cho một hash map tự cài, bao gồm khóa trùng, khóa va chạm, xóa và rehash; nêu kỳ vọng về `size` và khả năng tra các khóa còn lại.

<details>
<summary>Gợi ý đáp án</summary>

1. `10,17,24,31` đều về bucket `3`; `5` về bucket `5`. Hash/index chỉ cho biết nơi bắt đầu tìm, không chứng minh các khóa có giá trị bằng nhau.
2. `get(24)` kiểm tra khóa `10`, `17` rồi `24`; `get(31)` kiểm tra hết ba cặp và kết luận vắng. `put(17,"B2")` tìm khóa `17` rồi thay value, không tăng `size`.
3. `10→3`, `17→4`, `24→5`, `5→6`. Tìm `24` đi qua ô `3,4,5` và dừng khi thấy khóa `24`.
4. Nếu ô `4` biến thành EMPTY, tìm từ ô `3` có thể dừng tại `4`, không đến `24` ở `5`. Tombstone nói rằng ô này từng được dùng, nên phải tiếp tục probe.
5. `α=18/12=1,5`. Chaining cho phép nhiều mục mỗi bucket nên hợp lệ. Open addressing với tối đa một mục mỗi ô không lưu đồng thời 18 mục trong 12 ô, phải mở rộng hoặc đổi thiết kế.
6. `10→10`, `17→4`, `24→11`, `5→5`. Không được chỉ thay `m`: đường tìm với modulo mới sẽ dẫn đến bucket khác; cần phân phối lại mục.
7. Hai khóa bằng nhau nhưng hash khác nhau có thể nằm khác bucket và bị coi như hai mục, hoặc không tìm thấy sau thay đổi. Hash phải dựa trên những trường tham gia equality, được giữ ổn định khi là khóa trong bảng.
8. Va chạm có thể làm bucket dài `Θ(n)` hoặc probe phải quét nhiều ô. `put` có thể kích hoạt rehash, phải tái phân phối `n` bản ghi; chi phí hằng số chỉ là kỳ vọng/khấu hao dưới giả định phù hợp.
9. (a) Bảng băm cho tra khóa chính xác nhiều lần; (b) cây cân bằng hoặc mảng đã sắp nếu cập nhật ít; (c) dò trực tiếp mảng nhỏ có thể đơn giản hơn; (d) mảng truy cập trực tiếp bằng ID hoặc bitset nếu chỉ cần kiểm tra hiện diện, vì miền nhỏ và dày.
10. Ví dụ: bảng rỗng; chèn khóa mới; chèn cùng khóa lần hai để cập nhật; chèn nhiều khóa va chạm; tìm khóa va chạm nhưng vắng mặt; xóa một khóa ở giữa chuỗi va chạm; xóa khóa không có; thêm đủ để rehash; tìm lại tất cả khóa sau rehash; khóa số âm nếu API hỗ trợ. `size` chỉ thay đổi khi thêm/xóa khóa đang thực sự hiện diện; những khóa còn lại vẫn phải tìm đúng value.

</details>

## 15. Ghi nhớ

**Hàm băm biến khóa thành thông tin định vị, chứ không biến khóa thành một địa chỉ lưu trữ duy nhất và bất biến.** Một hash table dùng mã băm để chọn bucket hoặc ô bắt đầu, rồi **xử lý va chạm và so sánh khóa** để bảo đảm lấy đúng bản ghi. Hai khóa khác nhau có thể cùng hash; ngược lại, hai khóa được coi là bằng nhau phải có hash nhất quán.

Hiệu năng đến từ sự phối hợp giữa **hàm băm**, **cách giải quyết va chạm**, **hệ số tải** và **chính sách rehash**. Với giả định phù hợp, tra/cập nhật thường có `O(1)` kỳ vọng; nhưng trường hợp xấu có thể `O(n)` và một lần mở rộng có thể phải tái tổ chức toàn bảng. Khi lựa chọn giữa hash table, mảng, cây hay bitset, hãy cân nhắc cả nhu cầu tra khóa chính xác, thứ tự, cập nhật, chi phí khóa, bộ nhớ và yêu cầu về bảo đảm hiệu năng.
