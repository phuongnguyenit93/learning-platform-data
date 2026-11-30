# Phân biệt mã băm của khóa với chỉ số ô trong bảng

Khi sử dụng **bảng băm** (*hash table*), ta thường nghe câu “lấy hash của khóa để tìm ô lưu dữ liệu”. Cách nói này hữu ích để hình dung nhưng chưa chính xác: **mã băm** (*hash code*) không nhất thiết là **chỉ số ô** (*bucket index*) và chỉ số ô ban đầu cũng chưa chắc là **vị trí vật lý cuối cùng** của phần tử.

Ví dụ, khóa `"a"` có thể được một hàm băm minh họa đổi thành số `97`. Với bảng có `8` bucket, chỉ số được tính bằng `97 % 8 = 1`. Nếu bảng mở rộng thành `16` bucket, chỉ số lại là `97 % 16 = 1`. Với khóa `"i"` có mã băm `105`, chỉ số ban đầu cũng là `105 % 8 = 1`, nhưng sau mở rộng trở thành `105 % 16 = 9`. **Mã băm không đổi trong ví dụ này; chỉ số phụ thuộc sức chứa bảng**.

Đây là một phân biệt nền tảng của chương **Bảng băm** trong học phần cấu trúc dữ liệu. Nó liên hệ trực tiếp đến bất biến khóa, va chạm, tái băm khi mở rộng, thời gian truy cập kỳ vọng và cách lựa chọn bảng băm so với mảng, cây hoặc các cấu trúc dữ liệu khác.

Sau bài học, bạn có thể:

- Chỉ rõ **khóa**, **mã băm**, **chỉ số bucket** và **vị trí lưu thực tế** trong từng bước tra cứu.
- Tính chỉ số từ mã băm bằng phép chia lấy dư hoặc phép lấy bit trong mô hình thích hợp.
- Phân biệt **hai khóa trùng mã băm** với **hai mã băm khác nhau cùng ánh xạ vào một bucket**.
- Giải thích vì sao phải kiểm tra **khóa bằng nhau**, không chỉ so mã băm hoặc chỉ số bucket.
- Mô tả điều gì xảy ra với chỉ số khi bảng tăng sức chứa và vì sao phải phân bố lại phần tử.
- Viết một bảng băm nhỏ dùng **separate chaining** và phân tích giới hạn của ví dụ.
- Đánh giá chi phí tính hash, chi phí xử lý va chạm, bộ nhớ, hệ số tải và điều kiện để thao tác đạt O(1) kỳ vọng.

## 1. Bốn khái niệm trên đường đi của một khóa

Để không nhầm lẫn, hãy tách từng lớp:

| Khái niệm | Ký hiệu gợi ý | Chức năng |
|---|---|---|
| **Khóa** (*key*) | `k` | Dữ liệu cần định danh, như `"user:42"` hoặc mã sinh viên. |
| **Mã băm** (*hash code*) | `h(k)` | Số nguyên hoặc chuỗi bit do hàm băm tính từ khóa. |
| **Chỉ số bucket ban đầu** | `i = c(h(k), m)` | Ánh xạ mã băm vào một phạm vi có `m` bucket, thường `0..m-1`. |
| **Vị trí / mục lưu thực tế** | Phụ thuộc cách xử lý va chạm | Một mục trong chuỗi của bucket hoặc một ô trên đường dò. |

Ta thường hình dung luồng sau:

```mermaid
flowchart LR
    K["Khóa k"] --> H["Hàm băm h(k)"]
    H --> C["Ánh xạ theo capacity m"]
    C --> B["Chỉ số bucket ban đầu i"]
    B --> R["Xử lý va chạm / so khóa"]
    R --> V["Mục chứa khóa và giá trị"]
```

Ví dụ số học:

```text
khóa k = "a"
       |
       v
hash minh họa: h("a") = 97
       |
       v
bucket index, m = 8: 97 % 8 = 1
       |
       v
bucket[1] chứa hoặc dẫn tới một hay nhiều mục (key, value)
       |
       v
so sánh key thực tế để tìm đúng "a"
```

**Hàm băm không tự chọn một “ô vĩnh viễn” cho khóa.** Nó tạo mã trung gian. Cách bảng biến mã đó thành vị trí phụ thuộc số bucket, chính sách trộn bit, cách xử lý va chạm và đôi khi cả trạng thái bảng.

### Chỉ số bucket khác chỉ số phần tử trong mảng thông thường

Trong mảng, `a[5]` trực tiếp truy cập ô logic thứ 5 vì người gọi **đã có chỉ số**. Trong bảng băm, người gọi đưa **khóa**, hệ thống tính một mã băm rồi quyết định nơi tìm. Khóa chuỗi `"a"` không phải chỉ số 97 và số 97 cũng không có nghĩa bảng phải cấp ít nhất 98 ô.

Với **bảng địa chỉ trực tiếp** (*direct-address table*) cho khóa nguyên nhỏ trong khoảng `0..m-1`, có thể dùng luôn `table[key]`. Đây là một thiết kế riêng, **không phải** quy tắc chung của bảng băm xử lý không gian khóa lớn hơn số ô lưu trữ.

## 2. Mã băm là gì và cần bảo đảm điều gì?

Hàm băm `h` ánh xạ khóa sang một miền mã, thường là số nguyên có số bit cố định trong thực thi:

\[
h: K \rightarrow H
\]

Trong đó `K` có thể chứa vô số chuỗi hoặc đối tượng, còn `H` là miền các mã băm mà triển khai sử dụng. Một hàm băm phù hợp cho bảng băm phải đáp ứng các yêu cầu quan trọng:

1. **Nhất quán trong lúc khóa đang được lưu:** cùng một khóa với trạng thái không đổi phải cho cùng mã băm theo quy tắc của bảng.
2. **Tương thích với so sánh bằng nhau:** nếu hai khóa được coi là bằng nhau, chúng phải có mã băm như nhau.
3. **Phân phối đủ tốt với tập khóa dự kiến:** tránh nhiều khóa thường gặp hoặc khóa do đối tượng tấn công chọn rơi cùng một số ít bucket.
4. **Chi phí tính hợp lý:** tính mã băm của khóa phải đủ nhanh so với lợi ích tra cứu.

**Bất biến bắt buộc:**

\[
a = b \Longrightarrow h(a) = h(b).
\]

Chiều ngược lại **không đúng**:

\[
h(a)=h(b) \centernot\Longrightarrow a=b.
\]

Hai khóa khác nhau hoàn toàn có thể chung mã băm, đặc biệt vì số khóa có thể nhiều hơn số giá trị hash hữu hạn. Bảng băm vì thế cần **so sánh khóa thực tế** khi tìm mục, thay vì tin rằng mã băm là định danh duy nhất.

### Hàm băm minh họa và hàm băm dùng thật

Một hàm rất đơn giản để giảng giải là tổng mã Unicode của các ký tự:

```python
def simple_checksum(key: str) -> int:
    return sum(ord(ch) for ch in key)


assert simple_checksum("ab") == 195
assert simple_checksum("ba") == 195
assert "ab" != "ba"
```

`"ab"` và `"ba"` có cùng mã vì phép cộng không phụ thuộc thứ tự. **Đây là một va chạm mã băm**, và hàm này có phân phối yếu; **không nên dùng trong bảng băm thực tế**.

Các hàm băm dùng trong runtime thường có cách phối hợp giá trị và vị trí phức tạp hơn, có thể trộn bit hoặc dùng hạt giống ngẫu nhiên. Tuy vậy, **hàm tốt không loại bỏ hoàn toàn va chạm**; nó chỉ cố làm cho phân phối và khả năng bị khai thác phù hợp hơn với yêu cầu của hệ thống.

## 3. Ánh xạ mã băm thành chỉ số bucket

Giả sử bảng có `m > 0` bucket đánh số `0` đến `m-1`. Một cách ánh xạ đơn giản là:

\[
i = h(k) \bmod m.
\]

Trong công thức này, ta giả sử `h(k)` đã được chuẩn hóa hoặc dùng phép modulo cho kết quả thuộc `0..m-1`. **Python** xử lý `h % m` với `m > 0` cho kết quả không âm; trong các ngôn ngữ khác, phép dư của số âm có thể cho giá trị âm, nên cần chuẩn hóa phù hợp.

Ví dụ:

| Khóa | Mã băm minh họa `h(k)` | Số bucket `m` | Chỉ số `h(k) % m` |
|---|---:|---:|---:|
| `"a"` | 97 | 8 | 1 |
| `"i"` | 105 | 8 | 1 |
| `"a"` | 97 | 16 | 1 |
| `"i"` | 105 | 16 | 9 |
| `"z"` | 122 | 8 | 2 |
| `"z"` | 122 | 16 | 10 |

Ở đây dùng mã `ord` của ký tự ASCII đơn để dễ tính, **không phải kết quả của `hash("a")` trong Python**.

Có ba nhận xét quan trọng:

- **Hai mã khác nhau có thể cùng chỉ số:** `97 != 105` nhưng `97 % 8 = 105 % 8 = 1`.
- **Một mã băm có thể đổi bucket khi m thay đổi:** với mã `105`, chỉ số từ 1 thành 9 khi `m` từ 8 lên 16.
- **Chỉ số không thể vượt ngoài phạm vi bảng:** bảng 8 bucket chỉ có các vị trí `0..7`, dù mã băm lớn đến đâu.

### Khi m là lũy thừa của 2

Với mã băm **không âm** và `m = 2^p`, có thể tính:

\[
i=h(k)\ \&\ (m-1).
\]

Đây là phép **AND bit**, tương đương lấy `p` bit thấp của mã băm. Chẳng hạn `97 & 7 = 1` và `105 & 7 = 1`.

Phép AND có thể rẻ nhưng tạo vấn đề nếu **bit thấp của hash phân phối kém**. Ví dụ, nếu mọi mã băm của dữ liệu đều là bội số của 8 và bảng có 8 bucket, tất cả sẽ rơi vào bucket 0. Một bảng băm thực tế có thể **trộn các bit của mã băm trước khi lấy chỉ số** hoặc chọn chính sách ánh xạ khác.

**Không nên kết luận mọi bảng băm đều dùng `hash % capacity` hoặc `hash & (capacity-1)`.** Công thức là mô hình học tập phổ biến; triển khai thực có thể kết hợp hàm trộn, phép nhân, dò vị trí và các kỹ thuật khác.

## 4. Hai cấp độ va chạm khác nhau

Có hai hiện tượng dễ bị gọi chung là “collision”.

### 4.1. Va chạm của mã băm (*hash collision*)

Hai khóa khác nhau cho **cùng một mã băm**:

\[
k_1\neq k_2,\quad h(k_1)=h(k_2).
\]

Ví dụ với `simple_checksum`:

```text
"ab" --> h = 195
"ba" --> h = 195
```

Dù bảng có 8, 16 hay 1024 bucket, nếu chỉ dựa vào **mã băm đó** để chọn vị trí, hai khóa trên vẫn cùng đầu vào cho bước ánh xạ bucket.

### 4.2. Va chạm tại bucket (*bucket collision*)

Hai khóa có mã băm khác nhau nhưng **cùng chỉ số sau khi nén**:

\[
h(k_1)\neq h(k_2),\quad c(h(k_1),m)=c(h(k_2),m).
\]

Ví dụ:

```text
h("a") = 97  --\
                +--> index = 1 khi m = 8
h("i") = 105 --/
```

Ở đây **không có va chạm mã băm** nhưng **có va chạm bucket**.

Nếu hai khóa có cùng mã băm, chúng cũng có cùng bucket ban đầu với một hàm ánh xạ chỉ phụ thuộc mã băm và capacity. Nhưng hai khóa có cùng bucket **không nhất thiết** có cùng mã băm.

| Tình huống | Mã băm có bằng nhau? | Bucket ban đầu có bằng nhau? |
|---|---|---|
| `"ab"` và `"ba"` với hàm tổng `ord` | **Có** | Có, với cùng hàm ánh xạ mã băm. |
| `"a"` và `"i"` với mã 97, 105, bảng 8 bucket | **Không** | **Có**, cùng bucket 1. |
| `"a"` và `"i"` với mã 97, 105, bảng 16 bucket | Không | Không, lần lượt 1 và 9. |

**Mấu chốt:** dù ở cấp nào, bảng không được lấy mã băm hoặc bucket index làm bằng chứng đủ rằng **hai khóa bằng nhau**.

## 5. Bucket là gì và “ô thực tế” nằm ở đâu?

Khái niệm bucket còn phụ thuộc phương pháp **xử lý va chạm**.

### Separate chaining: bucket chứa nhiều mục

Với **separate chaining** (*nối chuỗi*), mỗi bucket giữ một danh sách hoặc cấu trúc các mục `(key, value)`. Khi hai khóa ánh xạ cùng bucket, chúng có thể cùng tồn tại:

```text
Mảng 8 bucket:

index   nội dung
  0     []
  1     [("a", 10)] -> [("i", 20)]
  2     []
  3     []
  4     []
  5     []
  6     []
  7     []
```

Để tìm `"i"`, bảng tính mã băm rồi bucket 1, sau đó **duyệt các mục của bucket và kiểm tra key**. Bucket index là vị trí của **chuỗi chứa các ứng viên**, không phải định danh duy nhất của một mục.

Một bucket có thể chứa 0, 1 hoặc nhiều phần tử; số bucket `m` không buộc số mục tối đa bằng `m`.

### Open addressing: chỉ số đầu tiên chưa chắc là ô cuối cùng

Với **open addressing** (*địa chỉ mở*), các cặp `(key, value)` nằm trực tiếp trong mảng ô. Nếu ô ứng với chỉ số ban đầu đã chứa khóa khác, thuật toán **dò ô khác** theo một chuỗi vị trí.

Ví dụ **linear probing** trên bảng có 8 ô:

```text
h("a") = 97  => 97 % 8 = 1
h("i") = 105 => 105 % 8 = 1

Ô 1: ("a", 10)
Ô 2: ("i", 20)  <-- "i" phải dò qua ô 1 mới lưu ở ô 2
```

Do đó, với khóa `"i"`:

- **Mã băm:** 105 trong mô hình ví dụ.
- **Chỉ số ban đầu:** 1.
- **Ô vật lý đang giữ phần tử:** 2.

Khi tra cứu `"i"`, bảng phải đi theo **cùng quy tắc dò**, so sánh các khóa gặp được và dừng theo điều kiện của thuật toán.

Nếu xóa phần tử trong bảng open addressing, không thể tùy tiện để lại một ô “rỗng chưa từng sử dụng” ở giữa đường dò: điều đó có thể làm tra cứu dừng sớm. Nhiều cài đặt dùng **tombstone** (*dấu đã xóa*) hoặc thuật toán dịch dồn phù hợp.

**Phân biệt quan trọng:** “bucket index” có thể là chỉ số của danh sách ứng viên trong chaining, hoặc là **điểm bắt đầu quá trình dò** trong open addressing. Không nên đồng nhất nó với vị trí lưu cuối cùng.

## 6. Quy trình tra cứu và cập nhật: phải so sánh khóa

Một thao tác `get(key)` trong bảng dùng chaining thường có các bước:

1. **Tính mã băm** `h(key)`.
2. **Tính bucket index** `i = c(h(key), m)`.
3. **Lấy chuỗi các mục ở bucket `i`**.
4. **So sánh khóa** của từng mục với khóa cần tìm.
5. Trả giá trị khi tìm thấy mục có khóa bằng nhau; nếu hết chuỗi, báo không tìm thấy.

```text
get("i")
   |
   v
h("i") = 105
   |
   v
105 % 8 = 1
   |
   v
bucket[1] = [("a", 10), ("i", 20)]
   |                |
   | "a" != "i"    | "i" == "i"
   v                v
bỏ qua            trả 20
```

Nếu chỉ trả về **mục đầu bucket 1**, yêu cầu `get("i")` có thể trả sai giá trị của `"a"`. Đó là lý do **so sánh khóa** là một phần bắt buộc của bảng băm.

Khi `put(key, value)` gặp một bucket đã có mục cùng khóa, nó phải **cập nhật giá trị** thay vì tự động thêm bản ghi thứ hai (đối với đặc tả map: mỗi khóa xuất hiện một lần). Nếu khóa khác nhưng cùng bucket, cần lưu cả hai bằng phương thức xử lý va chạm đã chọn.

**Hash có thể giúp lọc ứng viên**, nhưng không thể thay thế hoàn toàn kiểm tra bằng nhau. Một số cài đặt lưu thêm hash trong mỗi mục để nhanh chóng bỏ qua những mục chắc chắn khác hash, sau đó vẫn kiểm tra equality khi hash trùng.

## 7. Minh họa Python: bảng băm dùng chaining

Dưới đây là cài đặt **giáo dục** dành cho khóa `str` và giá trị số nguyên. Nó tách rõ:

- Hàm `_hash_code(key)` tạo **mã băm 64-bit không âm**.
- Hàm `bucket_index(key)` ánh xạ mã băm theo **số bucket hiện tại**.
- Mảng `_buckets` lưu các chuỗi `(key, value)`.
- Khi hệ số tải vượt ngưỡng, bảng **tăng gấp đôi số bucket và phân phối lại các mục**.

Hàm băm có phép nhân và cắt 64-bit để đơn giản hóa ví dụ. **Không dùng nó cho mục đích mật mã, xử lý khóa đối kháng hoặc thay thế `dict` sản phẩm**; đây chỉ là một hàm minh họa có thể tạo va chạm và không có bảo đảm chống tấn công.

```python
class TeachingHashMap:
    def __init__(self, capacity: int = 8) -> None:
        if capacity < 1:
            raise ValueError("capacity phải dương")
        self._buckets: list[list[tuple[str, int]]] = [
            [] for _ in range(capacity)
        ]
        self._size = 0

    @staticmethod
    def _hash_code(key: str) -> int:
        # Mã băm minh họa, giữ trong miền 0..2**64-1.
        h = 0
        mask = (1 << 64) - 1
        for ch in key:
            h = (h * 31 + ord(ch)) & mask
        return h

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    def __len__(self) -> int:
        return self._size

    def bucket_index(self, key: str) -> int:
        return self._hash_code(key) % self.capacity

    def _grow(self) -> None:
        old = self._buckets
        self._buckets = [[] for _ in range(2 * len(old))]

        # Mỗi key được đưa về bucket theo capacity MỚI.
        for bucket in old:
            for key, value in bucket:
                index = self.bucket_index(key)
                self._buckets[index].append((key, value))

        # _size không đổi vì không thêm hoặc xóa khóa logic.

    def put(self, key: str, value: int) -> None:
        index = self.bucket_index(key)
        bucket = self._buckets[index]

        # Cập nhật nếu đã có khóa: không tăng size.
        for pos, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[pos] = (key, value)
                return

        # Chỉ mở rộng khi sắp chèn một khóa thực sự mới.
        if (self._size + 1) * 4 > self.capacity * 3:
            self._grow()
            index = self.bucket_index(key)
            bucket = self._buckets[index]

        bucket.append((key, value))
        self._size += 1

    def get(self, key: str) -> int:
        bucket = self._buckets[self.bucket_index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        raise KeyError(key)

    def remove(self, key: str) -> int:
        bucket = self._buckets[self.bucket_index(key)]
        for pos, (stored_key, value) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(pos)
                self._size -= 1
                return value
        raise KeyError(key)


table = TeachingHashMap(capacity=8)

# Với khóa một ký tự ASCII, _hash_code trả đúng ord.
assert table._hash_code("a") == 97
assert table._hash_code("i") == 105
assert table.bucket_index("a") == 1
assert table.bucket_index("i") == 1

table.put("a", 10)
table.put("i", 20)
assert table.get("a") == 10
assert table.get("i") == 20

table.put("i", 21)  # Cập nhật, không chèn khóa trùng.
assert len(table) == 2
assert table.get("i") == 21

# Chèn đủ khóa mới để kích hoạt tăng số bucket.
for offset, key in enumerate(("b", "c", "d", "e", "f")):
    table.put(key, 100 + offset)

assert table.capacity == 16
assert table.bucket_index("a") == 1
assert table.bucket_index("i") == 9
assert table.get("a") == 10
assert table.get("i") == 21

assert table.remove("a") == 10
assert len(table) == 6
```

### Tại sao cần phân phối lại sau mở rộng?

Trước khi tăng capacity:

```text
m = 8
h("a") = 97  => bucket 1
h("i") = 105 => bucket 1
```

Sau khi tăng capacity:

```text
m = 16
h("a") = 97  => bucket 1
h("i") = 105 => bucket 9
```

Nếu chỉ thay `capacity` từ 8 thành 16 nhưng **để các mục nằm trong bucket cũ**, `get("i")` sẽ tìm ở bucket 9 trong khi `"i"` vẫn nằm ở bucket 1, dẫn đến kết quả sai. Vì thế, **tăng số bucket phải đi kèm tái phân bố** hoặc một cơ chế tổ chức đặc biệt bảo đảm tra cứu nhất quán.

**Mã băm của khóa không nhất thiết phải thay đổi trong quá trình mở rộng.** Thông thường, bảng tính lại **chỉ số** bằng capacity mới; có thể lưu lại mã băm cũ trong mục để tránh tính lại toàn bộ khóa, tùy triển khai.

### Giới hạn của ví dụ

- `TeachingHashMap` dùng **chaining** và mảng các danh sách Python, không phản ánh bố trí bộ nhớ chính xác của `dict`.
- Hàm `_hash_code` minh họa tính theo **code point Python của chuỗi**, không phải chính sách băm Unicode/bytes chuẩn của hệ thống khác.
- Mỗi lần tính hash của khóa dài `L` cần O(L) thao tác; ví dụ này không cache hash trong mục.
- Xóa khỏi một bucket có nhiều mục có thể cần dịch phần tử trong danh sách Python của bucket; với bucket dài `b`, `list.pop(pos)` cũng có chi phí O(b).
- Không có cơ chế thu hẹp bảng, giới hạn tài nguyên hoặc an toàn đa luồng. Những phần đó phải được thiết kế riêng nếu đưa vào sản phẩm.

## 8. Mã băm bằng nhau không đồng nghĩa khóa bằng nhau

Một bảng kiểu map giữ bất biến: **mỗi khóa logic chỉ ánh xạ tới một giá trị**. Để thực hiện điều đó, cần một quan hệ **bằng nhau** nhất quán, không chỉ mã băm.

Với một cặp khóa `a` và `b`, tính chất bắt buộc của API băm thông thường là:

\[
a == b \Longrightarrow hash(a) == hash(b).
\]

Nếu `a != b`, chúng **có thể** có cùng hash và phải được xử lý như hai khóa khác nhau.

Trong Python, lớp người dùng tự định nghĩa `__eq__` và `__hash__` cần tuân thủ quy tắc này. Một đối tượng có trường tham gia hash mà vẫn có thể sửa sau khi chèn vào bảng sẽ gây rủi ro: sau sửa, mã băm có thể thay đổi và tra cứu theo hash mới sẽ đi tới bucket/đường dò khác.

Ví dụ khóa bất biến:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class StudentKey:
    school: str
    student_id: int


k1 = StudentKey("A", 42)
k2 = StudentKey("A", 42)
k3 = StudentKey("B", 42)

assert k1 == k2
assert hash(k1) == hash(k2)
assert k1 != k3

students = {k1: "Đang học"}
assert students[k2] == "Đang học"
```

Không có yêu cầu rằng `hash(k1) != hash(k3)`: chúng có thể trùng mã băm và dictionary vẫn phải phân biệt được bằng so sánh khóa.

### Vì sao khóa mutable nguy hiểm?

Giả sử mã băm của một `UserKey` phụ thuộc `user_id`. Nếu một đối tượng đang được dùng làm khóa trong bảng rồi `user_id` bị thay đổi, `hash(key)` có thể chuyển sang giá trị khác. Khi tra cứu, bảng dùng hash mới, không đi đúng vùng lưu ban đầu; các thao tác tra cứu hoặc xóa có thể hành xử bất ngờ.

Giải pháp phổ biến là:

- Dùng khóa **bất biến** hoặc chỉ băm những thuộc tính không thay đổi trong thời gian khóa nằm trong bảng.
- Nếu cần thay thuộc tính định danh, **xóa khóa cũ rồi chèn khóa mới** theo hợp đồng dữ liệu.
- Bảo đảm `__eq__` và `__hash__` nhất quán trong cùng một phiên hoạt động.

Lưu ý: việc một khóa có kiểu immutable **không tự bảo đảm phân phối hash tốt**; nó chỉ giúp giữ bất biến về định danh.

## 9. Độ phức tạp: phải tính cả bước tạo hash và tìm trong bucket

Câu “tra cứu bảng băm O(1)” chỉ chính xác khi nói rõ **giả định phân phối**, **độ dài khóa** và **cách xử lý va chạm**.

Đặt:

- `n`: số mục hiện có trong bảng.
- `m`: số bucket/ô mà bảng đang cấp phát.
- `L`: độ dài khóa được đưa vào hàm băm (theo byte/code unit/code point mà hàm duyệt).
- `\alpha=n/m`: **hệ số tải** (*load factor*) trong mô hình chaining thông thường.

Với chaining và giả thiết các khóa phân phối tương đối đều:

1. **Tính hash:** thường O(L) nếu phải đọc toàn bộ khóa dài `L`.
2. **Tính index:** O(1) sau khi đã có mã băm.
3. **Tìm trong bucket:** độ dài bucket kỳ vọng phụ thuộc `\alpha`; với phân phối phù hợp, là O(1 + `\alpha`) lượt xem mục.
4. **So sánh khóa:** có thể cần kiểm tra nội dung khóa; không phải mọi phép so sánh chuỗi đều O(1).

Khi giữ `\alpha` bị chặn bởi hằng số và giả định mã băm phân phối tốt, lookup thường được mô tả là **O(1) kỳ vọng** theo số mục, **nếu chi phí hash/equality của khóa được xem là O(1)**. Với khóa chuỗi dài, cần cộng chi phí đọc khóa và các lần so sánh thực tế.

| Thao tác / trường hợp | Chi phí thường nêu | Điều kiện và hạn chế |
|---|---|---|
| Tính index từ một mã băm đã có | **O(1)** | Một phép modulo/mask hoặc trộn bit kích thước cố định. |
| Tính hash một chuỗi dài L | **O(L)** | Nếu hàm phải duyệt toàn bộ L đơn vị của khóa. |
| Tra cứu/chèn/xóa trong bảng băm | **O(1) kỳ vọng** | Hàm phân phối tốt, kiểm soát tải, coi hash/equality cơ bản là O(1). |
| Tra cứu khi mọi khóa cùng bucket | **O(n)** | Va chạm nặng, cần tìm tuyến tính trong chuỗi. |
| Mở rộng và tái phân phối n khóa | Thường **O(n)** nếu hash khóa O(1) | Có thể tốn thêm tổng độ dài khóa nếu phải băm lại chuỗi. |
| Chèn qua nhiều lần mở rộng nhân hệ số | **O(1) khấu hao** cho chi phí tái phân phối mỗi mục | Giả định tăng dung lượng theo hệ số cố định và phân phối phù hợp. |
| Bộ nhớ bảng chaining | **O(n + m)** | Có n mục và m bucket; thêm chi phí đối tượng/metadata tùy triển khai. |

**Phân biệt “kỳ vọng” và “khấu hao”:**

- **O(1) kỳ vọng** của lookup thường dựa vào **mô hình phân phối hash** để số phần tử cùng bucket nhỏ.
- **O(1) khấu hao** cho việc tăng bảng dựa vào **tổng chi phí các lần mở rộng** trên một chuỗi thao tác.

Hai nhận định có lý do khác nhau. Một bảng có thể mở rộng thưa dần nhưng vẫn tra cứu chậm nếu hash quá kém; hoặc hash phân phối tốt nhưng chính sách mở rộng gây chi phí sao chép không hợp lý.

### Khi hệ số tải tăng

Nếu `n` tăng mà `m` cố định, `\alpha=n/m` tăng. Với chaining, số mục trung bình mỗi bucket cũng tăng, làm tra cứu và cập nhật đắt hơn. Tăng `m` giúp phân tán các mục trên nhiều bucket hơn, đổi lại cần thêm bộ nhớ và công sức tái phân bố.

Với **open addressing**, số ô thực sự có thể chứa mục chịu ràng buộc khác chaining (không thể để nhiều mục độc lập trong cùng một ô). Hệ số tải quá cao khiến dãy dò dài; cần duy trì ngưỡng tải phù hợp với chính sách dò và xóa.

## 10. Phân phối bit và lựa chọn hàm ánh xạ

Giả sử bảng có `m=8` và chọn index bằng `h & 7`. Nếu mã băm của tập khóa lần lượt là:

```text
8, 16, 24, 32, 40, ...
```

thì **ba bit thấp luôn bằng 0**. Tất cả khóa rơi vào bucket 0, mặc dù mã băm **khác nhau**.

```text
h         h & 7
8           0
16          0
24          0
32          0
40          0
```

Đây là ví dụ cho thấy **độ phân tán của mã băm phải được đánh giá cùng phương pháp nén thành chỉ số**. Một hàm băm có thông tin phân biệt khóa nằm ở bit cao có thể hoạt động kém nếu bảng chỉ lấy bit thấp mà không trộn.

Một số kỹ thuật ánh xạ có thể dùng:

- **Modulo:** `index = h % m`, với `m > 0` và chuẩn hóa số âm khi cần.
- **Bit mask:** `index = h & (m-1)` khi `m` là lũy thừa 2, với giả thiết bit thấp đã được phân phối hợp lý.
- **Trộn bit trước khi lấy chỉ số:** kết hợp bit cao/thấp hoặc các phép nhân/xoay/shift để cải thiện phân phối trong miền index.
- **Hàm băm phụ thuộc seed:** thay đổi ngẫu nhiên hóa trong phiên chạy để giảm khả năng đoán trước các va chạm có chủ đích.

Không có lựa chọn nào tự động bảo đảm chống va chạm cho **mọi bộ khóa**. Trong môi trường nhận khóa từ người dùng không tin cậy, cần chú ý **tấn công gây quá nhiều va chạm** làm suy giảm hiệu năng. Hash dành cho bảng dữ liệu và hash **mật mã** có mục tiêu khác nhau; không tự coi mọi mã băm thông thường là an toàn trước đối thủ.

## 11. Thay đổi số bucket: mã băm, chỉ số và tái băm

Giả sử bảng tăng từ `m=8` lên `m=16` bucket khi đạt ngưỡng tải. Ta giữ cùng hàm `h` và cùng khóa:

```text
Bảng cũ: m = 8
------------------------
"a": h=97  -> bucket 1
"i": h=105 -> bucket 1
"z": h=122 -> bucket 2

Bảng mới: m = 16
------------------------
"a": h=97  -> bucket 1
"i": h=105 -> bucket 9
"z": h=122 -> bucket 10
```

**Tái băm (*rehash*)** trong ngữ cảnh tăng bảng thường là **phân phối lại các mục theo bố trí mới**. Thuật ngữ này không nhất thiết có nghĩa **thay đổi giá trị hash code của từng khóa**: bảng có thể giữ hoặc tính lại cùng mã băm, rồi tính index dựa trên `m` mới.

Một thiết kế open addressing cũng cần xây dựng lại cấu trúc các đường dò theo kích thước bảng mới; không được lấy các vị trí vật lý cũ làm chỉ số cố định.

### Tại sao không lưu “index cũ” trong đối tượng làm định danh bền vững?

- Index phụ thuộc sức chứa và chính sách nén của bảng.
- Index có thể thay đổi khi bảng tăng/thu nhỏ, hoặc sau khi xóa và dịch vị trí trong open addressing.
- Một index có thể được nhiều khóa chia sẻ (chaining) hoặc chỉ là điểm bắt đầu dò (open addressing).
- Bảng khác, phiên chạy khác hoặc hàm băm khác có thể dùng bố trí hoàn toàn khác.

Vì vậy, nếu cần **ID bền vững** cho một đối tượng, hãy dùng ID ứng dụng được thiết kế riêng (số định danh, UUID, khóa dữ liệu...), **không dùng bucket index** hay giá trị `hash()` của runtime làm ID.

## 12. Python `hash()` và `dict`: điều gì có thể, không thể suy ra?

Python cung cấp `hash(key)` cho các đối tượng hashable và `dict` để ánh xạ khóa tới giá trị. Nhưng **không thể suy ra ô thực tế của `dict` chỉ bằng `hash(key) % len(dict)`**:

- `len(dict)` là **số mục**, không phải số bucket vật lý đang cấp phát.
- `dict` có cách xử lý va chạm, bố trí ô và tối ưu hóa riêng; **không phải** mảng chaining trong ví dụ.
- Giá trị `hash()` có thể âm; **mã băm không phải array index**.
- Một số kiểu, đặc biệt chuỗi và bytes trong các cấu hình Python phổ biến, sử dụng randomization/seed khiến hash **có thể khác giữa các phiên chạy**. Không nên dùng `hash()` để tạo ID lưu lâu dài hoặc làm checksum ổn định giữa tiến trình.
- Một phép `hash(key)` không bảo đảm luôn O(1) cho mọi kiểu khóa. Nếu cần đọc toàn bộ dữ liệu để tạo mã, chi phí tính hash có thể phụ thuộc độ dài; một số đối tượng/runtime lưu cache mã để tái sử dụng.

Ví dụ an toàn về mặt ngữ nghĩa:

```python
m = {"a": 10, "i": 20}

assert m["a"] == 10
assert m["i"] == 20
assert len(m) == 2

# Chỉ minh họa hash là một mã, không phải ô vật lý.
code = hash("a")
index_in_demo = code % 8
assert 0 <= index_in_demo < 8

# Không có cam kết rằng "a" nằm ở ô index_in_demo trong dict!
```

Một tình huống nữa: hai đối tượng thuộc lớp tùy chỉnh được xem là **bằng nhau** bởi `__eq__` phải có `__hash__` tương thích. Nếu không, bảng có thể không tìm lại khóa đúng cách dù người dùng thấy chúng “bằng nhau”.

**Đọc bảng băm qua giao diện trừu tượng, không dựa trên vị trí nội bộ của runtime.** Chi tiết vị trí ô có thể thay đổi theo phiên bản thư viện, nền tảng, lịch sử chèn/xóa hoặc chiến lược cấp phát.

## 13. Khi nào cần xem xét cấu trúc khác?

Bảng băm thường phù hợp khi cần **tra cứu, cập nhật, xóa theo khóa** với hiệu năng kỳ vọng tốt. Nhưng có những nhu cầu mà một cấu trúc khác đơn giản hoặc bảo đảm hơn:

| Nhu cầu | Cấu trúc đáng cân nhắc | Lý do |
|---|---|---|
| Khóa số nguyên nhỏ, liên tục và đã biết giới hạn | Mảng / bảng địa chỉ trực tiếp | Có thể dùng index trực tiếp, không cần hash. |
| Tra cứu theo khóa tổng quát, không cần thứ tự sắp xếp | Bảng băm | Thường O(1) kỳ vọng với hash và tải phù hợp. |
| Duyệt khóa theo thứ tự hoặc truy vấn khoảng giá trị | Cây tìm kiếm cân bằng | Có thể hỗ trợ tra cứu/cập nhật O(log n) và duyệt theo thứ tự. |
| Lấy phần tử có độ ưu tiên cao nhất | Heap / hàng đợi ưu tiên | Bất biến theo độ ưu tiên, không phải theo bucket index. |
| Duyệt theo thứ tự FIFO | Queue / deque | Bảo đảm thứ tự đến trước, không phải thứ tự hash. |
| Chỉ cần duyệt tuần tự với kích thước nhỏ | Mảng hoặc danh sách đơn giản | Chi phí băm và cấp bucket có thể không mang lại lợi ích. |
| Cần tra cứu tiền tố chuỗi thường xuyên | Trie hoặc chỉ mục tiền tố | Cấu trúc theo ký tự/đơn vị mã hóa thay vì mã băm toàn khóa. |

Điều cần học từ chủ đề này không phải “hash luôn nhanh hơn”, mà là **cách ánh xạ khóa thành vị trí chịu các bất biến và đánh đổi riêng**. Nếu thứ tự, kích thước khóa, phân phối đầu vào hoặc ràng buộc trường hợp xấu nhất quan trọng, hãy chọn cấu trúc dựa trên toàn bộ thao tác thay vì một con số O(1) đơn lẻ.

## 14. Những hiểu nhầm thường gặp

1. **“Mã băm chính là chỉ số bucket.”** Sai: thường cần ánh xạ mã băm theo số bucket.
2. **“Hash của khóa phải nằm trong `0..m-1`.”** Không: hash có thể là số lớn hoặc có dấu, còn index mới bị giới hạn bởi capacity.
3. **“Hai khóa có chung bucket tức là hash bằng nhau.”** Không nhất thiết: `97` và `105` đều vào bucket 1 khi `m=8`.
4. **“Hai khóa có hash bằng nhau tức là cùng khóa.”** Không: `"ab"` và `"ba"` có thể va chạm trong hàm tổng mã ký tự.
5. **“Một bucket luôn chứa đúng một giá trị.”** Không đúng với chaining; bucket có thể giữ nhiều mục.
6. **“Index ban đầu là vị trí vật lý cuối cùng.”** Không chắc đúng với open addressing khi có dò ô.
7. **“Tăng capacity thì chỉ cần đổi m.”** Không: phải cập nhật bố trí để tra cứu theo index mới tìm đúng mục.
8. **“Cùng khóa luôn có hash giống nhau trong mọi phiên chạy.”** Không được bảo đảm khi runtime dùng randomization hoặc quy tắc hash thay đổi; chỉ cần nhất quán theo hợp đồng trong thời gian sử dụng bảng.
9. **“Hash khác nhau nghĩa là không thể gặp nhau trong bảng.”** Vẫn có thể nén về một bucket.
10. **“Hash tốt nghĩa là không bao giờ collision.”** Va chạm không thể loại bỏ hoàn toàn khi số khả năng khóa vượt miền hash/bucket.
11. **“Tra cứu hash table luôn O(1) kể cả với chuỗi rất dài.”** Phải tính chi phí đọc/hash/so sánh khóa.
12. **“`len(dict)` cho số bucket.”** Nó cho số cặp khóa–giá trị, không phải capacity vật lý.
13. **“Mã băm có thể dùng làm ID lưu vĩnh viễn.”** Không nên, vì va chạm và sự khác biệt giữa môi trường chạy.
14. **“Chỉ cần so hash là đủ khi lookup.”** Phải so equality của khóa nếu hash hoặc bucket trùng.
15. **“Khóa thay đổi sau khi chèn không ảnh hưởng gì.”** Nếu thay đổi thuộc tính tham gia hash/equality, bất biến tra cứu có thể bị phá.

## 15. Bài tập tự kiểm tra

**Câu 1.** Một hàm băm cho `h("alpha") = 214`. Bảng có `m=10` bucket và dùng `i=h % m`. Mã băm là bao nhiêu, bucket index là bao nhiêu? Nếu tăng `m` lên 16 thì index mới là bao nhiêu?

**Câu 2.** Hai khóa `k1` và `k2` có `h(k1)=42`, `h(k2)=50`. Với bảng 8 bucket, chúng có va chạm **mã băm** hay va chạm **bucket**? Sau khi tăng thành 16 bucket, hai index là gì?

**Câu 3.** Hai chuỗi `"ab"` và `"ba"` có cùng mã băm theo hàm tổng `ord`. Có thể kết luận chúng là cùng một khóa không? Một bảng chaining cần làm gì để phân biệt?

**Câu 4.** Trong open addressing, `h(k)=25` và `m=8`. Chỉ số ban đầu là 1, nhưng ô 1 đã chứa khóa khác, còn ô 2 đang trống. Với linear probing, mục mới được lưu ở đâu? Khi tìm lại, bảng phải bắt đầu từ đâu?

**Câu 5.** Một bảng có `m=8` và các mã băm `8,16,24,32`. Nếu dùng `index=h & 7`, các mã đi vào những bucket nào? Vấn đề nằm ở mã băm hay cách ánh xạ bit (hoặc ở cả sự kết hợp của chúng)?

**Câu 6.** Vì sao chỉ thay `capacity=8` thành `capacity=16` mà không phân phối lại mục có thể làm `get("i")` thất bại trong ví dụ `h("i")=105`?

**Câu 7.** Trong Python, vì sao không thể xác định vị trí lưu khóa `"a"` của một `dict` bằng `hash("a") % len(dict)`?

**Câu 8.** Nếu hash của một chuỗi dài `L` cần O(L), nhưng bucket chỉ chứa trung bình một mục, có được khẳng định tổng thời gian tra cứu luôn O(1) theo `L` không? Nêu các khoản chi phí.

**Câu 9.** Một đối tượng dùng trường `id` để tạo `__hash__` rồi bị sửa `id` trong lúc còn ở bảng. Bất biến nào có nguy cơ bị phá và cách thiết kế an toàn hơn là gì?

**Câu 10.** Phân biệt ngắn gọn **O(1) kỳ vọng của tra cứu** và **O(1) khấu hao của việc mở rộng bảng**. Mỗi bảo đảm dựa vào giả định nào?

### Gợi ý đáp án

1. Mã băm là **214**. Với `m=10`, index `214 % 10=4`. Với `m=16`, index `214 % 16=6`. Mã băm không đổi trong bài toán, chỉ số phụ thuộc m.
2. `42 != 50` nên **không va chạm mã băm**, nhưng `42 % 8 = 50 % 8 = 2` nên va chạm bucket. Khi `m=16`, index lần lượt là `10` và `2`.
3. **Không**. Cùng mã băm chưa bảo đảm khóa bằng nhau. Bucket phải chứa được nhiều mục và so `stored_key == query_key` để tìm đúng.
4. Chỉ số bắt đầu là `25 % 8 = 1`; với linear probing, mục có thể nằm ở **ô 2**. Khi tìm, bảng phải tính lại chỉ số đầu 1 rồi dò theo cùng quy tắc.
5. Cả bốn mã đều cho index **0** vì ba bit thấp bằng 0. Cần xem tính phân phối của hash **cùng** chính sách chỉ lấy ba bit thấp; có thể cải thiện bằng trộn bit hoặc hàm ánh xạ khác.
6. Trước resize, `105 % 8=1`. Sau resize, `105 % 16=9`; nếu mục vẫn nằm bucket 1 mà lookup tìm bucket 9, kết quả sẽ sai. Phải phân phối lại các mục.
7. `len(dict)` là **số mục**, không phải số bucket. Ngoài ra, `dict` có thuật toán nội bộ xử lý va chạm và bố trí vị trí không cam kết là modulo trực tiếp như ví dụ.
8. **Không**. Tính hash từ khóa có thể O(L); còn chi phí lấy bucket O(1), duyệt bucket và so sánh khóa tùy số mục và độ dài chuỗi. O(1) kỳ vọng thường giả định thao tác hash/equality của khóa có chi phí hằng số hoặc tính riêng.
9. Thay `id` có thể làm hash của khóa thay đổi, phá bất biến nhất quán hash/equality và khả năng tra cứu. Dùng **khóa bất biến** hoặc xóa khóa cũ rồi chèn khóa mới một cách nhất quán.
10. O(1) **kỳ vọng** dựa vào phân phối hash phù hợp và hệ số tải được giữ hợp lý. O(1) **khấu hao** cho tăng bảng dựa vào tổng số lần tái phân bố trên chuỗi chèn khi capacity tăng theo hệ số cố định; chúng là hai lập luận khác nhau.

## Ghi nhớ

**Mã băm không phải chỉ số ô trong bảng.** Mã băm `h(key)` là kết quả của hàm băm; bảng dùng một phép ánh xạ phụ thuộc sức chứa và chính sách cài đặt để chọn **bucket ban đầu**. Nếu có va chạm, **separate chaining** tiếp tục tìm trong chuỗi mục còn **open addressing** tiếp tục dò ô — vị trí vật lý thực tế có thể khác chỉ số ban đầu.

Hai khóa **khác mã băm** vẫn có thể chung bucket; hai khóa **cùng mã băm** chưa chắc bằng nhau. Khi **capacity thay đổi**, chỉ số có thể thay đổi dù mã băm vẫn giữ nguyên, nên bảng phải tổ chức lại dữ liệu. Muốn phân tích hiệu năng đầy đủ, phải cộng **chi phí băm khóa**, **xử lý va chạm**, **so sánh equality**, **hệ số tải** và **tái phân bố khi mở rộng**, thay vì xem một phép lấy dư là toàn bộ bảng băm.
