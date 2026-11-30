# Băm tuyến tính và tăng số nhóm khóa từng bước

Giả sử một hệ thống lưu hàng triệu khóa trong bảng băm. Khi dữ liệu tăng, bảng bắt đầu có quá nhiều mục trong một số bucket. Một cách mở rộng quen thuộc là **cấp phát bảng lớn hơn và phân phối lại toàn bộ khóa trong một lượt**. Nhưng nếu mỗi lần mở rộng phải xử lý một lượng dữ liệu lớn, độ trễ của thao tác chèn vừa kích hoạt mở rộng có thể tăng đột biến.

**Băm tuyến tính** (*linear hashing*) là một phương pháp **băm động** (*dynamic hashing*) giải quyết vấn đề theo hướng khác: **mỗi bước chỉ tách một nhóm khóa/bucket**, làm số bucket tăng dần. Bộ định tuyến khóa sử dụng một **mức băm** (*level*) và một **con trỏ tách** (*split pointer*) để biết bucket nào đã được phân tách, bucket nào chưa.

Điều quan trọng: *linear hashing* **không phải** *linear probing*. Hai tên có chữ “linear” nhưng chỉ hai ý tưởng khác nhau. *Linear probing* là cách dò ô khi va chạm trong open addressing; *linear hashing* là cơ chế thay đổi số bucket và phân bố khóa từng bước.

Bài học thuộc chương **Biến thể bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời nhấn mạnh bất biến, phép toán và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, mục tiêu là hiểu **cơ chế tăng trưởng từng bucket**, kiểm tra tính đúng của đường tìm kiếm và đánh giá đánh đổi giữa độ trễ, bộ nhớ, va chạm và số lần phân tách.

Sau bài này, bạn có thể:

- Mô tả cấu trúc bảng băm tuyến tính bằng **số bucket gốc `M`**, **mức `level`** và **con trỏ `split`**.
- Tính bucket của khóa khi có cả bucket đã tách và chưa tách.
- Giải thích quy tắc tách bucket `split`, sinh bucket mới và hoàn thành một **vòng tách**.
- Mô phỏng chèn, tìm, cập nhật, xóa mà không cần bảng chỉ mục toàn cục cho từng khóa.
- Viết phiên bản học tập bằng Python có *separate chaining* và tăng một bucket mỗi lần.
- Phân tích chi phí kỳ vọng, trường hợp xấu, vai trò của bucket tràn và sự khác nhau với **extendible hashing**.
- Nhận diện các trường hợp biên, sai lầm thường gặp và cách kiểm tra bất biến.

## 1. Vì sao muốn tăng số bucket từng bước?

Bảng băm biến khóa `k` thành mã băm `H(k)`, rồi dùng một quy tắc để chọn bucket. Trong mô hình đơn giản với `N` bucket:

\[
\operatorname{bucket}(k)=H(k)\bmod N.
\]

Nếu giữ nguyên `N` nhưng tiếp tục thêm khóa, **số mục trung bình trên một bucket** thường tăng. Với *separate chaining*, điều đó làm chuỗi/mảng con trong bucket dài hơn; với cách tổ chức dựa trên trang đĩa, có thể phải truy cập thêm các trang tràn.

### 1.1. Cách mở rộng đồng loạt

Một hash table thường tăng từ `N` lên khoảng `2N` bucket, cấp vùng mới và chuyển mọi mục theo quy tắc mới:

```text
Trước:  [bucket 0] [bucket 1] [bucket 2] [bucket 3]

Một lần rehash toàn bảng:
Sau:    [0] [1] [2] [3] [4] [5] [6] [7]
         \________________________________/
                phân phối lại mọi mục
```

Điều này hợp lý khi xử lý trong bộ nhớ và chấp nhận được một lần rehash đắt. Nhưng trong hệ thống cần hạn chế **độ trễ của từng thao tác**, ta có thể thích chia công việc mở rộng ra nhiều lần cập nhật.

### 1.2. Cách tăng của linear hashing

Linear hashing làm:

```text
2 bucket -> 3 bucket -> 4 bucket -> 5 bucket -> ...
                  mỗi bước chỉ thêm 1 bucket
```

Mỗi khi cần mở rộng, hệ thống:

1. Chọn **một bucket theo con trỏ `split`**, không nhất thiết là bucket vừa bị tràn.
2. Cấp **một bucket mới** ở cuối dải chỉ số bucket đang dùng.
3. Phân phối lại **chỉ những mục của bucket được tách** giữa bucket cũ và bucket mới.
4. Tăng con trỏ `split`; khi đi hết một vòng thì chuyển sang mức băm cao hơn.

Nhờ vậy không cần di chuyển mọi khóa chỉ vì bảng tăng thêm một bucket. Tuy nhiên, **một lần tách không nhất thiết bảo đảm hết tràn ở mọi bucket**; hệ thống vẫn phải có cách chứa các mục va chạm trong thời gian chờ đến lượt bucket của chúng.

## 2. Mô hình trạng thái: `M`, `level`, `split`

Để diễn giải chính xác, ta xét mô hình phổ biến sau:

- `M`: số bucket **gốc**, là số nguyên dương cố định. Ví dụ `M=2` hoặc `M=4`.
- `level = ℓ`: số vòng tách **đã hoàn tất**.
- `B = M×2^level`: số bucket ở đầu vòng tách hiện tại.
- `split = p`: chỉ số bucket **sắp được tách**, với `0 <= p < B`.
- `N = B+p`: tổng số bucket **đang hoạt động**.

**Bất biến cấu trúc trung tâm**:

\[
N=M\cdot 2^\ell+p,\qquad 0\le p<M\cdot 2^\ell.
\]

Đây là điểm khác biệt so với việc chỉ dùng một phép `H(k) mod N`. Trong thời gian đang ở giữa vòng tách, các bucket có **hai mức định vị**:

- Các bucket có chỉ số **nhỏ hơn `p`** đã được tách theo mức băm cao hơn.
- Các bucket từ `p` đến `B-1` vẫn được định vị theo mức hiện tại.
- Các bucket mới nằm trong khoảng `B` đến `B+p-1`.

### 2.1. Hai hàm định vị liên tiếp

Đặt hai hàm:

\[
h_\ell(k)=H(k)\bmod B,
\]

\[
h_{\ell+1}(k)=H(k)\bmod (2B).
\]

Khi tìm bucket của khóa `k`:

1. Tính `j=h_level(k)`.
2. **Nếu `j<p`:** bucket gốc của `k` đã tách, nên tính lại `j=h_next(k)`.
3. Nếu không, dùng `j` ban đầu.

Pseudocode:

```text
LOCATE(k):
    B = M * 2^level
    j = H(k) mod B
    if j < split:
        j = H(k) mod (2 * B)
    return j
```

Với khóa có `h_level(k)=j`, phép lấy dư ở mức kế tiếp chỉ có thể cho **`j` hoặc `j+B`**. Vì thế, sau khi tách bucket `j`, các mục của nó chỉ cần phân tán giữa:

```text
bucket cũ: j
bucket mới: B + j
```

Không phải tính lại vị trí của toàn bộ các bucket khác.

### 2.2. Vì sao kết quả định vị luôn hợp lệ?

Nếu `j >= p`, `LOCATE` trả `j` với `j < B <= N`, nên bucket tồn tại.

Nếu `j<p`, kết quả ở mức cao hơn là `j` hoặc `j+B`. Vì `j <= p-1`, chỉ số lớn nhất là `B+p-1=N-1`. Vậy mọi kết quả đều thuộc `[0,N-1]`.

Chứng minh ngắn này quan trọng khi cài đặt: nếu code trả ra bucket `>= N` trong trạng thái trung gian, công thức định vị hoặc cách cập nhật `level/split` đã sai.

## 3. Một vòng tách bucket diễn ra như thế nào?

Giả sử `M=2`. Ban đầu:

```text
level = 0
B     = 2
split = 0
N     = B + split = 2
bucket hiện có: [0] [1]
```

Mức băm hiện tại là `H(k) mod 2`, còn mức kế tiếp là `H(k) mod 4`.

### 3.1. Lần tách thứ nhất: bucket 0

Con trỏ `split=0` nên ta tách **bucket 0**:

```text
Trước: [bucket 0] [bucket 1]

Tách bucket 0:
  - cấp bucket mới có chỉ số B + split = 2
  - chuyển các mục của bucket 0 về bucket 0 hoặc bucket 2
    bằng H(k) mod 4

Sau:   [bucket 0] [bucket 1] [bucket 2]
level = 0, split = 1, N = 3
```

Giờ `h_0(k)` trả 0 hoặc 1:

- Nếu trả **0**, vì `0<split=1`, phải kiểm tra tiếp `h_1(k)`; kết quả có thể là 0 hoặc 2.
- Nếu trả **1**, vì `1 >= 1`, vẫn dùng bucket 1.

### 3.2. Lần tách thứ hai: bucket 1

Lượt tiếp theo tách bucket `1` và cấp bucket mới `B+1=3`. Sau khi phân bố mục của bucket 1 bằng `H(k) mod 4`:

```text
bucket hiện có: [0] [1] [2] [3]
split được tăng từ 1 lên 2
```

Vì `split=B=2`, vòng tách hiện tại **hoàn tất**. Ta chuyển:

```text
level = 1
split = 0
B     = M * 2^1 = 4
N     = 4
```

Từ đây mọi bucket 0..3 đều dùng mức băm `H(k) mod 4`. Vòng kế tiếp sẽ lần lượt tách bucket 0, 1, 2, 3 để tăng từ 4 lên 8 bucket.

### 3.3. Quy tắc tổng quát khi tách

Ở mức `level` có `B=M×2^level`:

1. Tách bucket `p`, tạo bucket mới `B+p`.
2. Chia các mục cũ giữa bucket `p` và `B+p` theo `h_next(k)`.
3. Đặt `p=p+1`.
4. Nếu `p=B`, đặt `level=level+1` và `p=0`.

Mỗi lần tách làm **`N` tăng đúng 1**, dù thời điểm chuyển vòng có cập nhật cả `level` và `split`.

## 4. Ví dụ số học: tăng 2 → 3 → 4 bucket

Ta dùng các điều kiện **minh họa**, không phải quy tắc bắt buộc của mọi hiện thực:

- `M=2` bucket gốc, `H(k)=k` cho khóa nguyên không âm.
- Mỗi bucket có sức chứa mục tiêu `C=2`.
- Khi thêm khóa mới khiến `n/(C N)>0,80`, **tách một bucket** theo `split`.
- Bucket có thể tạm chứa hơn `C` mục (hoặc dùng trang tràn), bởi việc tách không nhất thiết xảy ra ngay tại bucket quá tải.

Ta chèn lần lượt các khóa `0,2,4,1,3`.

### 4.1. Chèn ba khóa đầu

Ban đầu `N=2`, mọi khóa chẵn có `k mod 2=0`:

```text
bucket 0: [0, 2, 4]
bucket 1: []

n = 3
C * N = 2 * 2 = 4 chỗ mục tiêu
load = n/(C*N) = 3/4 = 0,75
level = 0, split = 0
```

Bucket 0 hiện có **3 mục**, vượt sức chứa mục tiêu `C=2`, dù tải chung mới là `0,75` và chưa vượt ngưỡng `0,80`. Đây là trường hợp **va chạm/tràn cục bộ**, cần cơ chế chaining hoặc trang tràn để lưu đủ mục. Một chính sách dựa vào tải toàn bảng không tự bảo đảm mọi bucket đều vừa trong một trang.

### 4.2. Thêm khóa 1, kích hoạt split bucket 0

Khóa `1` đi vào bucket 1 theo `h_0(1)=1`. Khi đó `n=4` và tải tạm là `4/(2×2)=1,00`, vượt `0,80`, nên tách bucket `split=0`.

Tính `k mod 4` cho **các khóa cũ trong bucket 0**:

| Khóa trong bucket 0 | `k mod 4` | Sau tách |
| ---: | ---: | --- |
| 0 | 0 | bucket 0 |
| 2 | 2 | bucket 2 (mới) |
| 4 | 0 | bucket 0 |

Kết quả:

```text
bucket 0: [0, 4]
bucket 1: [1]
bucket 2: [2]

level = 0
split = 1
N     = 3
n     = 4
load  = 4/(2*3) ≈ 0,667
```

Lúc này tra `k=2` không được chỉ dùng `2 mod 2=0`. Vì `0<split=1`, phải dùng mức cao hơn: `2 mod 4=2`, tức tìm ở **bucket 2**.

Tra `k=4` cũng bắt đầu ở bucket gốc 0 đã tách, nhưng `4 mod 4=0`, nên nó **vẫn nằm ở bucket 0**.

### 4.3. Thêm khóa 3, hoàn tất vòng

Trước khi tách, `h_0(3)=1`; vì `1 >= split=1` nên khóa 3 được thêm vào bucket 1. Tải tạm `n/(CN)=5/(2×3)≈0,833` lại vượt ngưỡng, kích hoạt **split bucket 1**:

| Khóa trong bucket 1 | `k mod 4` | Sau tách |
| ---: | ---: | --- |
| 1 | 1 | bucket 1 |
| 3 | 3 | bucket 3 (mới) |

Kết quả:

```text
bucket 0: [0, 4]
bucket 1: [1]
bucket 2: [2]
bucket 3: [3]

level = 1
split = 0
N     = 4
n     = 5
load  = 5/(2*4) = 0,625
```

**Bảng trạng thái tóm tắt:**

| Sự kiện | `n` | Bucket `N` sau bước | `level` | `split` | Có tách? |
| --- | ---: | ---: | ---: | ---: | --- |
| Bắt đầu | 0 | 2 | 0 | 0 | Không |
| Chèn 0 | 1 | 2 | 0 | 0 | Không |
| Chèn 2 | 2 | 2 | 0 | 0 | Không |
| Chèn 4 | 3 | 2 | 0 | 0 | Không |
| Chèn 1 | 4 | 3 | 0 | 1 | Tách bucket 0 |
| Chèn 3 | 5 | 4 | 1 | 0 | Tách bucket 1 |

Lưu ý: **con trỏ tách đi theo thứ tự bucket 0,1,...**, không theo thứ tự khóa và không nhất thiết chỉ vào bucket đang chứa nhiều nhất.

## 5. Pseudocode của ba thao tác quan trọng

Mô hình ở đây là **separate chaining**: mỗi bucket có thể chứa nhiều mục `(key,value)`. Để tra cứu đúng, chương trình không chỉ so hash mà còn **so sánh khóa thực sự**.

### 5.1. Tìm một khóa

```text
FIND(key):
    j = LOCATE(key)
    for each entry in buckets[j]:
        if EQUAL(entry.key, key):
            return entry.value
    return NOT_FOUND
```

Không cần tra cả hai bucket `j` và `j+B` một cách mù quáng: **quy tắc `LOCATE` đã chọn đúng một bucket** theo trạng thái hiện tại, miễn bất biến phân phối vẫn đúng.

### 5.2. Chèn hoặc cập nhật

```text
PUT(key, value):
    j = LOCATE(key)
    if key exists in buckets[j]:
        update its value
        return UPDATED

    insert (key, value) into buckets[j]
    n = n + 1

    if SHOULD_SPLIT(n, bucket_count, overflow_state):
        SPLIT_ONE_BUCKET()

    return INSERTED
```

Hàm `SHOULD_SPLIT` là **chính sách**: có thể dựa trên tải toàn bảng, số trang tràn, hoặc kết hợp cả hai. Nó không phải một phần duy nhất, bắt buộc của công thức `LOCATE`.

Với chính sách “một split mỗi lần cập nhật”, có thể xảy ra tình huống tải vẫn còn cao sau split. Tính đúng không bị phá, nhưng độ dài bucket/trang tràn và hiệu năng phải được quản lý bằng chính sách phù hợp.

### 5.3. Tách bucket `split`

```text
SPLIT_ONE_BUCKET():
    B = M * 2^level
    p = split
    new_bucket_id = B + p
    assert new_bucket_id == number_of_buckets

    create empty bucket with index new_bucket_id
    old_entries = remove_all_entries_from_bucket(p)

    for each (key, value) in old_entries:
        j = H(key) mod (2 * B)
        // Vì các mục đều thuộc bucket p trước đó,
        // j chỉ có thể là p hoặc p+B.
        insert entry into bucket(j)

    split = split + 1
    if split == B:
        level = level + 1
        split = 0
```

Tại bước này:

- **Không tăng `n`** khi phân phối lại các mục; số bản ghi logic không đổi.
- **Không cần quét toàn bảng** để xác định khóa nào phải chuyển; chỉ xét những mục thuộc bucket `p`.
- Nếu bucket có chuỗi tràn, phải xử lý **toàn bộ mục thuộc bucket logic đó**, không chỉ một trang đầu.
- Trạng thái mới phải thỏa `N=M×2^level+p` và mọi mục phải tra được qua `LOCATE`.

## 6. Tại sao được tách một bucket mà vẫn tìm đúng mọi khóa?

Bất biến định vị cần giữ:

> Mọi cặp khóa–giá trị đang sống `(k,v)` phải nằm trong đúng bucket `LOCATE(k)` của trạng thái `(level,split)` hiện hành.

### 6.1. Trước khi tách

Giả sử bất biến đúng cho tất cả khóa trước khi tách bucket `p` ở mức `level`. Các bucket đã tách là `0..p-1`; bucket `p` chưa tách.

### 6.2. Khi tách bucket `p`

Với mọi khóa `k` đang ở bucket `p`:

\[
H(k)\bmod B=p.
\]

Vì `2B` là bội của `B`:

\[
H(k)\bmod (2B)\in\{p,p+B\}.
\]

Ta chuyển từng khóa về đúng một trong **hai bucket `p` và `p+B`**. Các bucket khác không đổi.

Sau khi tăng `split` từ `p` lên `p+1`, các khóa có bucket gốc `p` mới đi qua nhánh hàm `h_next`. Do đó đường tìm của mọi khóa trong bucket vừa tách sẽ trùng với nơi chúng vừa được bố trí.

### 6.3. Tại điểm chuyển vòng

Khi tách xong bucket `B-1`, ta có `split=B`. Lúc này **toàn bộ `B` bucket gốc đã tách**, nên tất cả khóa được định vị theo `H(k) mod 2B`.

Ta có thể đổi `level=level+1` và `split=0` mà không chuyển thêm mục nào: hàm băm nền mới đã là `H(k) mod 2B`. Đó là lý do con trỏ quay về 0 nhưng bảng **không mất** những bucket mới tạo.

### 6.4. Những gì tính đúng không tự bảo đảm

Đúng định vị **không có nghĩa** mọi bucket nhỏ, không tràn hoặc tra cứu luôn `O(1)`. Nếu phân bố hash xấu, một bucket có thể giữ nhiều mục ngay cả sau tách; thuật toán vẫn trả đúng `value` nhưng phải so sánh nhiều khóa.

Đây là sự phân biệt giữa **bất biến cấu trúc** và **mục tiêu hiệu năng**: tính đúng cần đúng công thức và các liên kết; hiệu năng còn cần hash tốt, tải hợp lý và cách quản lý tràn.

## 7. Cài đặt Python: tăng từng bucket bằng linear hashing

Ta tự cài một `Map` nhỏ dùng:

- Khóa số nguyên, giá trị chuỗi.
- `M=2` bucket ban đầu và `C=2` mục/bucket **mục tiêu**, không phải giới hạn cứng.
- Mỗi bucket là một Python `list` chứa các cặp `(key,value)`; một bucket có thể nhiều hơn `C` mục để mô phỏng chaining/tràn.
- Khi tải `n/(C N)>0,80` sau khi thêm một **khóa mới**, chỉ thực hiện **một** lần split.
- Không tự thu nhỏ khi xóa, để tập trung vào quá trình tăng số nhóm khóa.

```python
class LinearHashMap:
    def __init__(self, base: int = 2, bucket_capacity: int = 2) -> None:
        if base < 1 or bucket_capacity < 1:
            raise ValueError("base và bucket_capacity phải dương")
        self.base = base
        self.bucket_capacity = bucket_capacity
        self.level = 0
        self.split = 0
        self.buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(base)
        ]
        self.size = 0

    @property
    def bucket_count(self) -> int:
        return len(self.buckets)

    @property
    def load_ratio(self) -> float:
        # Tỷ lệ số mục trên tổng sức chứa mục tiêu C * N.
        return self.size / (self.bucket_capacity * self.bucket_count)

    def _locate(self, key: int) -> int:
        b = self.base * (1 << self.level)
        j = key % b
        if j < self.split:
            j = key % (2 * b)
        return j

    def _split_one(self) -> None:
        """Thêm đúng một bucket và tái phân phối bucket split."""
        b = self.base * (1 << self.level)
        p = self.split
        assert len(self.buckets) == b + p

        old_entries = self.buckets[p]
        self.buckets[p] = []
        self.buckets.append([])  # Bucket mới có chỉ số b+p.

        for key, value in old_entries:
            target = key % (2 * b)
            assert target in (p, p + b)
            self.buckets[target].append((key, value))

        self.split += 1
        if self.split == b:
            self.level += 1
            self.split = 0

        assert len(self.buckets) == (
            self.base * (1 << self.level) + self.split
        )

    def put(self, key: int, value: str) -> bool:
        """Trả True nếu thêm khóa mới, False nếu cập nhật khóa cũ."""
        j = self._locate(key)
        bucket = self.buckets[j]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        bucket.append((key, value))
        self.size += 1
        if self.load_ratio > 0.80:
            self._split_one()
        return True

    def get(self, key: int) -> str:
        for stored_key, value in self.buckets[self._locate(key)]:
            if stored_key == key:
                return value
        raise KeyError(key)

    def erase(self, key: int) -> bool:
        j = self._locate(key)
        bucket = self.buckets[j]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self.size -= 1
                return True
        return False


h = LinearHashMap(base=2, bucket_capacity=2)
assert (h.level, h.split, h.bucket_count) == (0, 0, 2)

for key in [0, 2, 4]:
    assert h.put(key, f"value-{key}")
assert (h.level, h.split, h.bucket_count) == (0, 0, 2)
assert [key for key, _ in h.buckets[0]] == [0, 2, 4]

h.put(1, "value-1")  # Tải 4/4 > 0,80 -> tách bucket 0.
assert (h.level, h.split, h.bucket_count) == (0, 1, 3)
assert h._locate(2) == 2
assert h.get(2) == "value-2"
assert h.get(4) == "value-4"

h.put(3, "value-3")  # Tải 5/6 > 0,80 -> tách bucket 1.
assert (h.level, h.split, h.bucket_count) == (1, 0, 4)
assert h._locate(3) == 3
assert h.size == 5

for key in [0, 1, 2, 3, 4]:
    assert h.get(key) == f"value-{key}"

assert h.put(2, "updated") is False
assert h.size == 5
assert h.get(2) == "updated"
assert h.erase(3) is True
assert h.erase(3) is False
assert h.size == 4
```

### 7.1. Vì sao dùng `key % b` trong ví dụ?

Để thấy rõ công thức `h_level` và `h_next`. Với khóa `int` không âm, `key % b` là ví dụ dễ tính; Python cũng trả số dư không âm khi `b>0` với khóa âm.

**Đây không phải hàm băm chống phân bố xấu.** Nếu nhiều khóa có cùng số dư ở mọi mức đã dùng, chúng vẫn dồn vào một số bucket. Một hiện thực thực tế cần hàm băm thích hợp cho loại khóa và tập dữ liệu, cùng chính sách quản lý tràn.

### 7.2. Vì sao mã `erase` không thu nhỏ bảng?

Vì **tăng** là trọng tâm của ví dụ. Xóa `k` giảm `size` nhưng giữ nguyên `level`, `split` và bucket count. Điều này hoàn toàn có thể là một chính sách hợp lệ: bảng có nhiều bucket trống sau khi xóa nhưng vẫn tìm đúng các khóa còn lại.

Muốn **thu nhỏ** cần định nghĩa thao tác **ghép ngược** với thứ tự tách, không thể chỉ xóa một bucket trống bất kỳ hoặc đổi trực tiếp `level`. Phần 10 sẽ phác thảo quy tắc ghép ngược.

### 7.3. Chi phí và giới hạn của mô hình Python

Một lần `_split_one` cấp thêm một list bucket và duyệt chỉ **`k` mục trong bucket `split`**, không duyệt toàn bộ `n` mục. Với bucket chứa nhiều phần tử, `k` có thể lớn. Ngoài ra, `put` và `get` phải duyệt list trong bucket đã chọn; ở tình huống va chạm cực đoan, chi phí vẫn `O(n)`.

Trong thực tế, linear hashing thường được thảo luận với **bucket trên trang đĩa** và các **trang tràn**; phiên bản list-of-lists trên chỉ tập trung thể hiện đúng hàm định vị và con trỏ tách.

## 8. Tải, bucket tràn và điều kiện kích hoạt split

Ký hiệu:

- `n`: số cặp khóa–giá trị đang tồn tại.
- `N`: số bucket hiện có, với `N=M×2^level+p`.
- `C`: sức chứa mục tiêu của một bucket, ví dụ số mục có thể chứa trong một trang.
- `α=n/N`: số mục trung bình trên một bucket.
- `ρ=n/(CN)`: tỷ lệ so với **tổng sức chứa mục tiêu**.

Hai đại lượng cuối khác nhau:

```text
N=3, C=2, n=4
alpha = n/N   = 4/3 ≈ 1,333 mục/bucket
rho   = n/CN  = 4/6 ≈ 0,667
```

Một bucket vẫn có thể tràn trong khi `ρ` còn nhỏ. Ví dụ, nếu cả bốn khóa cùng về bucket 0, bucket đó có bốn mục, nhiều hơn `C=2`; các bucket khác rỗng.

### 8.1. Chính sách theo tải toàn bảng

Khi `ρ` vượt ngưỡng, thực hiện một split ở `p`. Đây là cách đơn giản, dễ duy trì nhịp tăng trưởng. Tuy nhiên, **bucket bị tràn không nhất thiết được tách ngay**.

Giả sử `split=0` nhưng bucket 1 chứa nhiều khóa. Lần split tiếp theo vẫn xử lý bucket 0; bucket 1 có thể phải dùng trang tràn trong lúc chờ. Chỉ khi `p` đến 1 mới tách bucket 1 theo mức băm cao hơn.

### 8.2. Chính sách theo tràn cục bộ

Một hệ thống khác có thể yêu cầu split khi xuất hiện trang tràn, nhưng vẫn tách **bucket tại `split`**, không phải tùy ý đổi sang bucket vừa tràn. Cũng có thể kết hợp điều kiện tải, độ dài chuỗi tràn và giới hạn độ trễ.

Chiến lược xử lý tràn và điều kiện split là những lựa chọn thiết kế; **ngữ nghĩa định vị hai mức và thứ tự con trỏ `split`** mới là phần cốt lõi chung của mô hình linear hashing này.

### 8.3. Một split có thể không giải quyết ngay va chạm

Nếu các khóa `0,8,16` cùng trong bucket 0 ở mức `B=2`, khi tách bucket 0 theo `mod 4`, cả ba vẫn về bucket 0. Bucket mới `2` có thể rỗng.

Điều này không chứng minh thuật toán sai; nó cho thấy **chất lượng phân bố hash** ảnh hưởng hiệu năng. Với khóa được chọn có chủ đích để cùng số dư qua nhiều mức, chuỗi tràn có thể tồn tại lâu. Tăng số bucket không tự bảo đảm mọi khóa được phân tán đều.

## 9. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số mục trong bảng, `N` là số bucket hiện có, `k_p` là số mục trong bucket tại `split` trước khi tách.

| Thao tác | Chi phí điển hình theo mô hình | Trường hợp xấu / ghi chú |
| --- | --- | --- |
| Tính bucket bằng `LOCATE` | `O(1)` phép tính trên từ máy khi hash có chi phí phù hợp | Hash chuỗi dài phải tính thêm chi phí khóa |
| Tìm một khóa | Kỳ vọng `O(1)` khi tải/va chạm được kiểm soát | `O(n)` nếu một bucket chứa quá nhiều mục |
| Thêm/cập nhật một khóa không split | Kỳ vọng `O(1)` dưới giả định tương tự | Có thể phải duyệt bucket dài |
| Một lần split | `O(k_p)` để phân phối mục của bucket `p` | Nếu bucket dài `Θ(n)`, split có thể tốn `Θ(n)` |
| Xóa một khóa (không ghép) | Kỳ vọng `O(1)` nếu bucket ngắn | `O(n)` xấu nhất trong bucket lớn |
| Một vòng tách `B` bucket | Tổng công chuyển các mục được gặp trong từng bucket | Phụ thuộc phân bố và số mục tại từng thời điểm |
| Bộ nhớ lưu bảng | `O(N+n)` cấu trúc bucket và mục | Thêm trang tràn và overhead metadata nếu cần |

Không nên viết “linear hashing bảo đảm mỗi thao tác `O(1)` xấu nhất”. **Một lần split chỉ xử lý một bucket**, nhưng bucket đó có thể chứa nhiều mục. Điều này khác với tuyên bố “một lần split chỉ tốn hằng số bước”.

### 9.1. Vì sao kỳ vọng có thể tốt?

Dưới giả định:

1. Hash phân bố các khóa tương đối đều giữa các bucket đang hoạt động.
2. Số mục kỳ vọng trong một bucket được giữ ở mức `O(1)` nhờ tăng trưởng theo tải.
3. Tính hash và so sánh khóa có chi phí phù hợp.

thì `k_p` có kỳ vọng bị chặn bởi một hằng số, và **chi phí kỳ vọng của một split** cũng nhỏ. Nếu kích hoạt split không quá dày hoặc mỗi lần chèn chỉ làm một split, chi phí cập nhật có thể đạt **`O(1)` kỳ vọng** trong mô hình ấy.

Không nên đánh đồng hai nhận định:

- **Thời gian kỳ vọng trên phân bố khóa/hàm băm:** phụ thuộc giả định thống kê.
- **Thời gian khấu hao trên một chuỗi thao tác:** phụ thuộc chính sách tăng trưởng và tổng công đã phân bổ.

Một phát biểu có cả hai đặc tính phải nêu rõ cả hai loại giả định. Khóa đối kháng hoặc phân bố rất lệch có thể phá kỳ vọng thông thường.

### 9.2. Chi phí truy cập đĩa và độ trễ

Linear hashing thường được dùng để lý giải băm động cho dữ liệu ngoài bộ nhớ: một bucket có thể tương ứng trang đĩa và có thêm trang tràn.

Khi tìm một khóa:

- Tính địa chỉ bucket là bước số học rất rẻ.
- Đọc trang bucket chính có chi phí I/O.
- Nếu mục nằm trong trang tràn, cần đọc thêm trang liên kết hoặc vùng bổ sung.

Khi split:

- Đọc toàn bộ mục của bucket logic `p`, kể cả chuỗi tràn nếu có.
- Ghi lại nhóm mục thuộc bucket `p` và bucket mới `B+p`.
- Cập nhật metadata `level/split` theo quy trình nhất quán.

Thời gian I/O có thể chiếm ưu thế, nên mục tiêu không chỉ là cận Big-O cho các phép toán trên RAM, mà còn là **tránh đợt phân phối lại toàn bộ chỉ mục** trong một lần.

### 9.3. Vì sao số bucket tăng tuyến tính theo số bước split?

Theo bất biến `N=M×2^level+p` và mỗi lần split làm `N` tăng đúng 1, sau `t` lần split thành công (không ghép ngược), ta có:

\[
N=M+t.
\]

Từ “tuyến tính” trong tên gọi ở đây liên quan đến cách **tăng số bucket tuần tự và con trỏ tách đi lần lượt**, chứ không phải thời gian tìm kiếm bị giới hạn bởi `O(n)`.

## 10. Có thể giảm số bucket bằng cách ghép ngược?

Một số biến thể linear hashing có chính sách **thu nhỏ** bằng thao tác ngược với split. Đây là **lựa chọn thiết kế bổ sung**, không phải mọi hiện thực đều tự động thu nhỏ sau `erase`.

Với mô hình `N=B+p`:

- Nếu `p>0`, bucket mới tạo gần nhất là `B+p-1`; có thể ghép nó trở lại bucket `p-1`, rồi giảm `p` một đơn vị.
- Nếu `p=0` và `level>0`, đang ở đầu một vòng mới. Để ghép ngược một bước, chuyển về vòng trước: giảm `level` một đơn vị, chọn `p=B_new-1`, và ghép bucket cuối vào bucket `p`.

Pseudocode ý tưởng:

```text
MERGE_ONE_BUCKET():
    require N > M                 // Không thấp hơn số bucket gốc.

    old_last = N - 1              // Bucket được tạo sau cùng.

    if split == 0:
        level = level - 1
        B = M * 2^level
        split = B - 1
    else:
        split = split - 1

    // Bây giờ split là bucket "anh em" nhận lại dữ liệu.
    move every live entry of buckets[old_last] to buckets[split]
    remove bucket old_last
    assert N == M * 2^level + split
```

Ví dụ từ trạng thái `M=2`, `level=1`, `split=0`, `N=4`:

```text
Ghép 1 bước:  4 bucket (level=1, split=0)
          ->  3 bucket (level=0, split=1)
Ghép tiếp:    3 bucket (level=0, split=1)
          ->  2 bucket (level=0, split=0)
```

Khi ghép, các khóa của bucket bị bỏ phải được lưu trong bucket còn lại sao cho **`LOCATE` ở trạng thái mới** vẫn tìm được chúng; những mục khác vẫn giữ nguyên. Phải chọn ngưỡng tải và khoảng trễ giữa tăng/giảm để tránh thao tác thêm rồi xóa một khóa làm bảng co giãn liên tục.

**Không được tùy ý xóa bucket cuối vì thấy nó rỗng**, nếu trạng thái `level/split` và công thức `LOCATE` chưa được cập nhật phù hợp. Bất biến định vị luôn là điều kiện phải giữ trước khi tối ưu bộ nhớ.

## 11. Phân biệt linear hashing, linear probing và extendible hashing

Ba khái niệm này đều liên quan bảng băm, nhưng giải quyết những vấn đề khác nhau.

| Đặc điểm | **Linear hashing** | **Linear probing** | **Extendible hashing** |
| --- | --- | --- | --- |
| Ý tưởng chính | **Tăng bucket từng bước** qua `level` và `split` | Xử lý **va chạm** bằng cách dò các ô liên tiếp | Băm động bằng **directory** và độ sâu bit |
| Cơ chế định vị | Hai mức hash, chọn theo `split` | Bắt đầu từ hash, dò ô tiếp theo nếu bị chiếm | Dùng các bit của hash để tra directory |
| Khi mở rộng | Thường thêm một bucket và tách bucket đang đến lượt | Thường cần tăng mảng ô rồi rehash nhiều mục | Tách bucket; directory có thể phải nhân đôi |
| Metadata nổi bật | `level`, `split`, số bucket | Trạng thái ô, dãy probe, tombstone nếu xóa | Global depth, local depth, directory entries |
| Cần directory có kích thước lũy thừa hai? | Không theo mô hình cơ bản | Không có khái niệm directory kiểu extendible | Có directory, kích thước gắn với global depth |
| Bucket tràn có thể cần? | Có, nếu bucket chưa đến lượt hoặc hash lệch | Dùng chuỗi probe/ô trống, không phải chaining theo mô hình cơ bản | Có thể có tùy thiết kế, nhưng split thường nhắm bucket cụ thể |

### 11.1. Linear hashing khác linear probing ra sao?

*Linear probing* có thể dùng:

```text
slot(k, t) = (H(k) + t) mod capacity
```

Nó thử ô tiếp theo khi ô trước đã bị chiếm. **Không có split pointer** và không có yêu cầu “tách bucket 0, rồi 1, rồi 2...”. Khi mở rộng toàn mảng ô, nhiều hiện thực linear probing phải tái bố trí nhiều khóa.

Ngược lại, *linear hashing* có thể dùng **chaining hoặc trang tràn trong mỗi bucket**; chữ “linear” mô tả nhịp tăng bucket và thứ tự tách, **không phải bước cộng 1 trong dãy probe**.

### 11.2. So với extendible hashing

Trong *extendible hashing*, khi bucket tràn, cấu trúc có thể tách **bucket liên quan đến khóa gây tràn**, cập nhật các mục directory và đôi khi nhân đôi directory khi cần thêm bit định vị.

Trong linear hashing theo mô hình cơ bản, thứ tự tách là **`p=0,1,2,...` trong mỗi vòng**, không nhất thiết là bucket vừa tràn. Bù lại, nó không cần directory toàn cục kiểu extendible hashing; đường tìm được tính từ `level/split`.

Không cấu trúc nào tốt hơn trong mọi tình huống. Đánh giá nên xét kiểu truy cập đĩa/RAM, phân bố khóa, tốc độ tăng dữ liệu, mức tải, chi phí directory, số trang tràn và yêu cầu độ trễ riêng từng thao tác.

## 12. Ứng dụng và quyết định thiết kế

### 12.1. Chỉ mục tăng trưởng theo thời gian

Một dịch vụ lưu thông tin theo mã giao dịch và thường xuyên thêm bản ghi có thể cần một chỉ mục băm động. Nếu không muốn mỗi lần tăng dung lượng đều phải chuyển toàn bộ khóa, linear hashing là một lựa chọn về **cơ chế quản lý bucket** đáng xem xét.

Đường xử lý thường là:

```text
Nhận (key, value)
  -> định vị bằng level + split
  -> kiểm tra và chèn/cập nhật
  -> nếu chính sách kích hoạt:
        split đúng một bucket được chỉ định
        cập nhật level + split
```

Ở môi trường thực tế, cần thêm cơ chế cấp phát trang, đồng bộ metadata, ghi log/giao dịch khi cần và xử lý lỗi giữa chừng. Bài học này giải thích **thuật toán cấu trúc dữ liệu**, không tự định nghĩa một giao thức lưu trữ bền vững hay giao dịch an toàn.

### 12.2. Khi không nên ưu tiên linear hashing

- Nếu chỉ có vài trăm khóa và không cần quản lý trang đĩa hay độ trễ rehash, bảng băm thư viện thông dụng thường đơn giản hơn.
- Nếu cần **duyệt khóa theo thứ tự** hoặc truy vấn phạm vi, cây tìm kiếm cân bằng hay chỉ mục có thứ tự có thể phù hợp hơn.
- Nếu khóa nằm trong miền nhỏ, dày và đã đánh số, mảng truy cập trực tiếp hoặc bitset có thể tránh chi phí hash/bucket.
- Nếu phân bố hash rất lệch hoặc phải chịu khóa đối kháng, split tuần tự không tự bảo đảm chuỗi tràn ngắn; cần hàm băm và biện pháp kiểm soát phù hợp.

### 12.3. Câu hỏi trước khi triển khai

1. **Khóa và equality** được định nghĩa như thế nào? Hash có nhất quán với equality không?
2. Mỗi bucket chứa được bao nhiêu mục/trang? Khi tràn thì dùng danh sách hay trang tràn nào?
3. Split do **tải tổng**, **tràn cục bộ** hay một chính sách kết hợp kích hoạt?
4. Độ trễ một lần split có được phép lớn khi bucket đang rất dài không?
5. Dữ liệu có cần tồn tại bền vững, đồng thời nhiều luồng, hay crash-recovery không?
6. Có cần thu nhỏ bảng, và nếu có thì dùng chính sách ghép ngược nào?

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách phòng tránh |
| --- | --- | --- |
| Dùng `H(k) mod N` với mọi khóa khi đang giữa vòng tách | Trong linear hashing, bucket chưa tách và đã tách dùng hai mức khác nhau | Tính `h_level`, chỉ dùng `h_next` nếu bucket gốc `< split` |
| Nhầm `split` với chỉ số bucket vừa bị tràn | Linear hashing tách theo thứ tự vòng | Tách bucket `split` rồi tăng con trỏ |
| Nghĩ split là thêm bucket rỗng, không chuyển mục | Những khóa cần sang bucket mới không được bố trí đúng | Phân phối lại toàn bộ mục của bucket được tách theo `h_next` |
| Tách mọi bucket trong một bước | Mất lợi ích mở rộng từng bước | Một split tạo đúng một bucket mới |
| Tăng `level` sau mỗi split | Đường định vị sai khi chưa hoàn tất vòng | Chỉ tăng `level` khi `split==B`, rồi đặt `split=0` |
| Quên giữ `N=B+split` | Có thể truy cập bucket chưa cấp hoặc mất bucket hiện có | Kiểm tra bất biến sau mọi split/merge |
| Tăng `size` khi phân phối lại mục | Đếm đúp số khóa logic, kéo sai tải | Chỉ tăng `size` khi thêm khóa **mới** |
| Tưởng một bucket không thể quá `C` mục | Thao tác thiếu chỗ trong khi chờ đến lượt tách | Dùng chaining/trang tràn hoặc chính sách kiểm soát phù hợp |
| Cho rằng split luôn chữa được collision | Các khóa có thể trùng hash ở mức tiếp theo | Đánh giá phân bố hash và xử lý tràn |
| Nhầm linear hashing với linear probing | Dùng sai công thức và cơ chế mở rộng | Phân biệt split pointer với dãy probe |
| Gọi mọi thao tác là `O(1)` chắc chắn | Bucket có thể rất dài, split mất `O(k_p)` | Nêu giả định kỳ vọng và trường hợp xấu |
| Xóa một bucket bất kỳ khi thu nhỏ | Phá công thức định vị hai mức | Ghép ngược đúng thứ tự split |
| Không kiểm tra equality trong bucket | Khóa va chạm bị coi như cùng khóa | So khóa thực tế trước khi trả giá trị |
| Thay khóa làm thay đổi hash khi đã lưu | Tra cứu có thể đi bucket khác | Dùng khóa bất biến, đổi khóa qua xóa/thêm |
| Chuyển metadata `level/split` giữa cập nhật chưa hoàn chỉnh | Các truy vấn đồng thời có thể thấy trạng thái sai | Thiết kế đồng bộ/transaction/crash recovery phù hợp |

### 13.1. Checklist kiểm tra bất biến

Sau mỗi lần `put`, `erase` hoặc `split`, có thể kiểm tra:

- `len(buckets) == M * 2**level + split`.
- `0 <= split < M * 2**level`.
- Từ mọi cặp `(k,v)` đang lưu, `LOCATE(k)` trỏ đến bucket thật sự chứa cặp ấy.
- Mỗi khóa logic chỉ tồn tại một lần; mọi `get(k)` trả đúng value.
- `size` bằng đúng tổng số cặp đang sống trong các bucket.
- Một lần split tăng số bucket đúng 1 nhưng không làm thay đổi `size`.
- Sau một vòng tách, `level` tăng 1 và `split` trở về 0; không mất mục nào.

Trong bài học lập trình, có thể đối chiếu trạng thái `Map` với một `dict` chuẩn và tạo các ca khóa va chạm. Ở bước viết Knowledge này, các đoạn mã là **ví dụ để học và phân tích**, không thay thế vòng Content QA/kiểm thử chuyên môn ở giai đoạn tiếp theo.

## 14. Bài tập vận dụng

**Bài 1 — Công thức trạng thái.** Cho `M=4`, `level=1` và `split=3`. Hỏi hiện có bao nhiêu bucket? Các bucket gốc nào đã được tách trong vòng hiện tại? Bucket mới có chỉ số từ bao nhiêu đến bao nhiêu?

**Bài 2 — Định vị hai mức.** Giả sử `M=2`, `level=0`, `split=1`, `H(k)=k`. Hãy tính `LOCATE(k)` cho các khóa `0,1,2,3,4,5`.

**Bài 3 — Mô phỏng.** Với `M=2`, `C=2`, ngưỡng `ρ>0,80` và khóa chèn `0,2,4,1,3`, ghi trạng thái `(level,split,N)` sau mỗi lần thêm. Những khóa nào chuyển bucket trong các lần split?

**Bài 4 — Chỉ bucket nào được tách?** Ở mức `level=1`, `M=2`, `split=1`, bucket 3 đang rất đông, bucket 1 ít mục. Nếu chính sách kích hoạt một split, bucket nào được xử lý? Vì sao?

**Bài 5 — Chứng minh bất biến.** Trước split bucket `p`, một khóa `k` đang ở đó thỏa `H(k) mod B=p`. Chứng minh `H(k) mod 2B` chỉ có hai khả năng `p` hoặc `p+B`.

**Bài 6 — Sửa code.** Một hiện thực tìm bucket bằng `H(k) % len(buckets)` cho mọi khóa. Hãy chỉ ra tại sao công thức này sai khi `M=2`, `level=0`, `split=1`, với `k=4`.

**Bài 7 — Chi phí.** Một split xử lý bucket có `k_p=200` mục, toàn bảng có 1.000.000 mục. Chi phí chính của split phụ thuộc `k_p` hay tổng `n`? Điều gì thay đổi nếu tất cả 1.000.000 mục đều nằm ở bucket được tách?

**Bài 8 — Linear hashing hay linear probing?** Phân biệt hai phương pháp về mục tiêu, công thức định vị và cách mở rộng. Phương pháp nào cần split pointer?

**Bài 9 — Ghép ngược.** Với `M=2`, `level=1`, `split=0`, `N=4`, hãy tìm trạng thái sau một lần merge ngược và cho biết bucket cuối nào được nhập lại vào bucket nào.

**Bài 10 — Lựa chọn cấu trúc.** Một hệ thống index trên đĩa tăng dần, cần tránh rehash toàn bảng trong một thao tác. Một hệ thống khác cần duyệt tất cả khóa theo thứ tự tăng. Với từng hệ thống, hãy giải thích vì sao linear hashing phù hợp hoặc không phù hợp.

**Bài 11 — Thiết kế kiểm thử.** Nêu ít nhất sáu ca kiểm thử cho `LOCATE`, `SPLIT_ONE_BUCKET` và `PUT`, đặc biệt là kết thúc vòng, khóa trùng và bucket tràn.

<details>
<summary>Gợi ý đáp án</summary>

1. `B=M×2^level=4×2=8`, `N=B+p=8+3=11` bucket. Các bucket gốc `0,1,2` đã tách; các bucket mới là `8,9,10`.
2. `h_0(k)=k mod 2`. Nếu được 0 thì dùng `k mod 4`. Kết quả tương ứng `[0,1,2,1,0,1]` cho `k=[0,1,2,3,4,5]`.
3. Các trạng thái sau chèn lần lượt: `(0,0,2)`, `(0,0,2)`, `(0,0,2)`, `(0,1,3)`, `(1,0,4)`. Ở split bucket 0, khóa 2 sang bucket 2; ở split bucket 1, khóa 3 sang bucket 3.
4. Tách bucket `split=1`, không phải bucket 3. Con trỏ đi tuần tự trong vòng; bucket 3 có thể cần chaining/trang tràn trong lúc chờ hoặc chính sách khác để quản lý tràn.
5. Theo phép chia Euclid, `H(k)=qB+p`. Lấy dư cho `2B`: nếu `q` chẵn, kết quả là `p`; nếu `q` lẻ, kết quả là `B+p`.
6. `len(buckets)=3` nên `4 mod 3=1`, nhưng bucket gốc `4 mod 2=0` đã được tách; phải dùng `4 mod 4=0`. Trả bucket 1 bằng `mod 3` là sai.
7. Split trực tiếp xét các mục của bucket `p`, nên việc phân phối `200` mục có chi phí `O(200)` trong mô hình này, không cần quét một triệu mục. Nếu bucket `p` chứa một triệu mục thì lần split có thể tốn `Θ(n)`.
8. Linear hashing tăng bucket tuần tự theo `level/split` và dùng hai mức hash để định vị; linear probing dùng `(H(k)+t) mod capacity` để tìm ô trống/khoá trong open addressing. Chỉ linear hashing ở mô hình này có split pointer.
9. Sau một merge: `level=0`, `split=1`, `N=3`. Bucket cuối số `3` được nhập lại vào bucket `1`.
10. Chỉ mục tăng trưởng trên đĩa có thể hưởng lợi từ split từng bucket, giảm đợt công việc lớn so với rehash toàn bảng. Nhu cầu duyệt theo thứ tự khóa không được linear hashing hỗ trợ trực tiếp; cây tìm kiếm có thứ tự hoặc chỉ mục phụ phù hợp hơn.
11. Ví dụ: bảng rỗng; khóa có hash về bucket chưa tách; khóa có hash về bucket đã tách; chèn nhiều khóa trùng bucket; chèn trùng khóa để cập nhật value mà không tăng `size`; tách bucket rỗng; tách bucket có trang tràn; tách bucket cuối vòng để tăng `level`/đặt `split=0`; tìm lại mọi khóa sau mỗi split; xóa khóa và kiểm tra các khóa còn lại.

</details>

## 15. Ghi nhớ

**Linear hashing tăng số nhóm khóa từng bước bằng cách tách một bucket theo con trỏ `split`.** Với `B=M×2^level` và `N=B+p`, khóa được định vị bằng `H(k) mod B`; nếu bucket gốc đã tách (`j<p`), dùng `H(k) mod 2B`. Mỗi split tạo đúng **một bucket mới `B+p`**, phân phối lại **chỉ bucket `p`**, rồi tăng `p`. Khi hết vòng, tăng `level` và đặt `split=0`.

Điểm mạnh là **không bắt buộc rehash toàn bộ bảng trong một lần tăng dung lượng**. Đổi lại, cần duy trì đúng bất biến hai mức băm, kiểm soát bucket tràn và nhớ rằng split có thể tốn `O(k_p)` nếu bucket được tách chứa nhiều mục. Đây là một dạng **băm động**, khác hẳn *linear probing* và khác với cách dùng directory của *extendible hashing*. Việc lựa chọn phụ thuộc vào phân bố khóa, tải, độ trễ, bộ nhớ và nhu cầu xử lý dữ liệu trên RAM hay đĩa.
