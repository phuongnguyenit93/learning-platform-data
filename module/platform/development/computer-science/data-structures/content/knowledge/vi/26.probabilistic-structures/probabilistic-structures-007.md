# Cuckoo filter và lưu dấu vân tay của khóa

> **Chương:** Cấu trúc xác suất
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Cuckoo filter là cấu trúc xác suất dùng để trả lời câu hỏi một khóa có khả năng thuộc tập dữ liệu hay không. Thay vì lưu toàn bộ khóa, filter lưu một dấu vân tay (*fingerprint*) ngắn trong một trong hai bucket ứng viên. Nhờ đó, filter tiết kiệm bộ nhớ và hỗ trợ xóa phần tử, nhưng có thể trả lời “có thể tồn tại” cho một khóa chưa từng được thêm.

Ý tưởng cốt lõi kết hợp **hashing**, **bucket**, **fingerprint** và **cuckoo kicking**. Mỗi khóa có một fingerprint và hai vị trí hợp lệ. Khi cả hai bucket đầy, filter đẩy một fingerprint cũ sang vị trí thay thế của nó. Việc chọn số bit fingerprint, số slot mỗi bucket và tải bảng ảnh hưởng trực tiếp tới xác suất dương tính giả, khả năng chèn và bộ nhớ.

Bài học đặt Cuckoo filter trong nhóm cấu trúc dữ liệu xác suất của `COMPUTER_SCIENCE_DATA_STRUCTURES`. Module còn học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; ở đây ta tập trung vào bất biến của bucket, thao tác và độ phức tạp thời gian/bộ nhớ để hiểu khi nào fingerprint là lựa chọn phù hợp. `SPECIAL_NOTE` được cung cấp rỗng nên bài không thêm ràng buộc riêng.

## 1. Bài toán membership gần đúng

Cho tập khóa `S` và một khóa truy vấn `x`. Cấu trúc membership cần trả lời liệu `x` có thuộc `S` hay không.

Một cấu trúc membership chính xác luôn trả lời đúng nhưng có thể cần lưu toàn bộ khóa hoặc thông tin tương đương. Cấu trúc membership xác suất chấp nhận một loại sai số để giảm bộ nhớ:

| Kết quả | Ý nghĩa |
|---|---|
| Âm tính (*negative*) | Cấu trúc khẳng định khóa không có trong tập |
| Dương tính (*positive*) | Cấu trúc nói khóa có thể có trong tập |
| Dương tính giả (*false positive*) | Khóa không có trong tập nhưng cấu trúc trả positive |
| Âm tính giả (*false negative*) | Khóa đã thêm thành công nhưng cấu trúc trả negative |

Trong giai đoạn chỉ insert, nếu mọi insert thành công và trạng thái không bị hỏng, filter không tạo false negative cho khóa đã thêm. Khi có delete, fingerprint collision có thể khiến thao tác xóa loại nhầm slot; vì vậy bảo đảm không false negative sau delete cần metadata định vị hoặc hợp đồng xóa được quản lý chặt. False positive vẫn có thể xảy ra do hai khóa khác nhau tạo cùng fingerprint và cùng khớp một bucket ứng viên.

Cuckoo filter phù hợp khi ứng dụng cần kiểm tra membership nhanh, chấp nhận xác suất false positive nhỏ và có thể quản lý ràng buộc collision khi xóa. Nó không lưu giá trị đi kèm khóa, không trả lại khóa gốc và không thay thế một map chính xác; nếu cần xóa chính xác từng khóa, phải giữ metadata định vị bổ sung.

### 1.1. Ví dụ sử dụng

Một dịch vụ có thể lưu dấu vân tay của các mã nội dung đã xử lý. Khi nhận mã mới, filter kiểm tra nhanh:

- Nếu trả negative, filter không tìm thấy fingerprint trong hai bucket; trong chế độ chỉ insert và không có trạng thái bị xóa nhầm, đây là căn cứ xác nhận mã chưa được thêm.
- Nếu trả positive, mã có thể đã tồn tại; ứng dụng kiểm tra kho dữ liệu chính xác trước khi quyết định.

Filter giảm số lần truy cập kho chính xác, nhưng positive chỉ là tín hiệu cần kiểm tra thêm.

## 2. Fingerprint: lưu dấu thay vì lưu khóa

Fingerprint là một biểu diễn ngắn được tính từ khóa bằng hàm băm:

`fp(x)=H(x) mod 2^f`

với `f` là số bit fingerprint. Nếu `f=12`, mỗi fingerprint chỉ dùng 12 bit, có `2^12` giá trị có thể.

Hai khóa khác nhau có thể có cùng fingerprint. Filter không thể phân biệt chúng chỉ từ dấu vân tay, vì vậy membership có tính gần đúng. Tăng `f` làm giảm khả năng trùng fingerprint nhưng tăng bộ nhớ trên mỗi slot.

### 2.1. Fingerprint không phải khóa đã mã hóa

Fingerprint không cho phép khôi phục khóa gốc. Nó là phần rút gọn của đầu ra hash, không phải bản mã có thể giải mã. Khi cần hiển thị dữ liệu, truy xuất giá trị hoặc xác minh quyền sở hữu khóa, ứng dụng vẫn cần kho dữ liệu gốc.

### 2.2. Phân biệt ba loại cấu trúc

| Cấu trúc | Lưu gì? | Trả lời | Điểm nổi bật |
|---|---|---|---|
| Hash set/map chính xác | Khóa, có thể kèm giá trị | Chính xác | Có thể tra cứu và lấy giá trị |
| Bloom filter | Các bit đánh dấu từ nhiều hash | Membership gần đúng | Không hỗ trợ xóa phần tử đơn giản trong biến thể cơ bản |
| Cuckoo filter | Fingerprint trong bucket | Membership gần đúng | Hỗ trợ xóa bằng cách loại fingerprint khỏi bucket ứng viên |

Cuckoo filter dùng ý tưởng cuckoo hashing để định vị và di chuyển fingerprint, nhưng không phải bảng băm lưu nguyên khóa. Mục tiêu chính của nó là membership nhỏ gọn.

## 3. Bucket và hai vị trí hợp lệ

Một bucket chứa tối đa `b` fingerprint. Có `m` bucket nên bảng có `m b` slot. Với khóa `x`, filter tính fingerprint `fp(x)`, bucket đầu `i_1` và bucket thay thế `i_2`.

Cách xây dựng thường dùng:

`i_1 = H_idx(x) mod m`

`i_2 = i_1 XOR (H_alt(fp(x)) mod m)`

Nếu `m` là lũy thừa của 2, có thể dùng bit mask để lấy phần dư. Điểm quan trọng là độ lệch thay thế được tính chỉ từ fingerprint, nhờ đó có thể tìm bucket còn lại khi một fingerprint bị đẩy khỏi bucket hiện tại.

### 3.1. Tính chất đảo ngược của XOR

Đặt `Delta=H_alt(fp(x)) mod m`. Khi đó:

`i_2=i_1 XOR Delta`

và:

`i_2 XOR Delta = (i_1 XOR Delta) XOR Delta = i_1`.

XOR cùng một giá trị hai lần đưa ta về chỉ số ban đầu. Vì vậy, nếu fingerprint đang nằm ở một trong hai bucket, filter có thể tính bucket còn lại mà không cần biết khóa gốc.

Nếu bucket count không là lũy thừa của 2, không thể tùy tiện thay XOR bằng modulo rồi vẫn giả định phép đảo ngược này. Bài này chọn bucket count lũy thừa 2 để công thức đơn giản.

### 3.2. Tách miền hash

Trong cài đặt thực tế, nên dùng miền hash riêng cho từng mục đích, ví dụ `fp || key`, `idx || key` và `alt || fingerprint`. Điều này giúp đầu ra fingerprint, chỉ số bucket đầu và offset thay thế không dùng chung một ngữ nghĩa hash.

Hash cần phân bố đều. Nếu khóa đến từ nguồn đối kháng, nên cân nhắc hàm băm có khóa bí mật để giảm khả năng đối thủ cố ý tạo cụm bucket hoặc chuỗi kick dài.

## 4. Các thao tác của Cuckoo filter

### 4.1. Lookup

Để kiểm tra khóa `x`:

1. Tính `fp(x)`.
2. Tính hai bucket `i_1` và `i_2`.
3. So fingerprint với các slot trong cả hai bucket.
4. Nếu có slot trùng, trả “có thể tồn tại”; nếu không, trả “không tồn tại”.

Mỗi bucket có `b` slot, nên lookup kiểm tra tối đa `2b` slot. Với `b` cố định, số phép so sánh là hằng số và không phụ thuộc trực tiếp vào số khóa đã lưu.

### 4.2. Insert khi còn slot trống

Tính fingerprint và hai bucket ứng viên. Nếu một trong hai bucket có slot rỗng, đặt fingerprint vào đó. Nếu cả hai có chỗ, có thể chọn bucket ít đầy hơn hoặc chọn theo quy tắc cài đặt.

### 4.3. Cuckoo kicking khi cả hai bucket đầy

Nếu cả hai bucket đều đầy:

1. Chọn một trong hai bucket ứng viên.
2. Chọn một slot trong bucket đó.
3. Đưa fingerprint mới vào slot và lấy fingerprint cũ ra.
4. Tính bucket thay thế của fingerprint vừa bị đẩy.
5. Nếu bucket thay thế còn chỗ, đặt fingerprint vào đó.
6. Nếu bucket thay thế cũng đầy, tiếp tục đẩy một fingerprint khác.

Quá trình này gọi là *cuckoo kicking*. Mỗi fingerprint luôn phải nằm trong một trong hai bucket hợp lệ của chính nó. Đây là bất biến vị trí cần duy trì sau mỗi lần di chuyển.

### 4.4. Giới hạn kick và thất bại chèn

Đặt giới hạn `L` lần kick để thuật toán không chạy vô hạn khi gặp chuỗi di chuyển dài hoặc chu trình. Nếu hết giới hạn mà không tìm được slot, insert phải báo thất bại.

Cài đặt cần giữ nguyên mọi fingerprint cũ khi thất bại. Có thể ghi log các lần đổi slot và rollback, dùng stash nhỏ, hoặc dựng lại bảng lớn hơn từ nguồn khóa gốc. Không được bỏ fingerprint cuối cùng đang bị đẩy ra; nếu làm vậy, một khóa đã lưu trước đó có thể trở thành false negative.

Cuckoo filter chỉ lưu fingerprint nên không thể tự khôi phục tất cả khóa gốc để resize. Ứng dụng cần giữ nguồn khóa bên ngoài nếu muốn xây lại filter sau khi chèn thất bại.

### 4.5. Delete

Để xóa khóa, tính fingerprint và hai bucket ứng viên như lookup, tìm một slot có fingerprint tương ứng rồi đánh dấu slot đó rỗng. Xóa một slot làm số mục lưu giảm một.

Delete có giới hạn do collision: nếu gọi xóa một khóa chưa từng thêm nhưng fingerprint của nó khớp slot của khóa khác trong bucket ứng viên, thao tác có thể xóa nhầm fingerprint đó. Hai khóa khác nhau nhưng có cùng fingerprint và bucket ứng viên giao nhau cũng tạo ra sự mơ hồ về slot thuộc về khóa nào. Muốn bảo đảm xóa chính xác, ứng dụng cần giữ metadata định vị hoặc dùng một cấu trúc có thêm thông tin phân biệt.

Bản tham khảo bên dưới lưu một slot cho mỗi lần insert. Nếu ứng dụng cần ngữ nghĩa set và có thể insert cùng khóa nhiều lần, cần quy định rõ cách xử lý trùng lặp; filter chỉ lưu fingerprint không tự biết số lần thêm theo khóa gốc.

## 5. Pseudocode cho các thao tác

```text
FINGERPRINT(x):
    return HASH_FINGERPRINT(x) mod 2^f

INDEXES(x):
    fp = FINGERPRINT(x)
    i1 = HASH_INDEX(x) mod m
    delta = HASH_ALTERNATE(fp) mod m
    i2 = i1 XOR delta
    return fp, i1, i2

CONTAINS(x):
    fp, i1, i2 = INDEXES(x)
    return fp occurs in bucket[i1] or bucket[i2]

INSERT(x):
    fp, i1, i2 = INDEXES(x)

    if bucket[i1] has empty slot:
        place fp there
        return SUCCESS

    if bucket[i2] has empty slot:
        place fp there
        return SUCCESS

    index = random_choice(i1, i2)
    current = fp

    repeat at most MAX_KICKS times:
        evicted = random_slot(bucket[index])
        swap(current, evicted)
        current = evicted
        index = index XOR HASH_ALTERNATE(current)

        if bucket[index] has empty slot:
            place current there
            return SUCCESS

    rollback swaps, or preserve current in a stash
    return FAILURE

DELETE(x):
    fp, i1, i2 = INDEXES(x)
    if fp occurs in bucket[i1] or bucket[i2]:
        remove one matching slot
        return SUCCESS
    return NOT_FOUND
```

Bất biến của filter là mọi fingerprint đã chèn thành công phải nằm trong một trong hai bucket ứng viên của khóa tạo ra nó. Mỗi lần kick chỉ di chuyển fingerprint giữa hai vị trí hợp lệ; không được làm rơi fingerprint khi chuỗi kick kết thúc.

## 6. Cài đặt Python tham khảo

Ví dụ sau dùng Python 3.10 trở lên và chỉ nhận khóa kiểu `bytes`. Ứng dụng có thể mã hóa chuỗi bằng UTF-8 trước khi gọi. Bucket count luôn là lũy thừa của 2 để phép XOR tìm bucket thay thế có thể đảo ngược.

Cài đặt dùng BLAKE2b để tạo hash 64 bit có miền tách biệt; `random.Random` chỉ chọn bucket/slot khi kick để ví dụ có thể tái lập. Đây là bản tham khảo để hiểu thuật toán, không phải thư viện đã tối ưu cho môi trường production. Với đầu vào đối kháng, nên dùng hash có khóa bí mật.

```python
from __future__ import annotations

from hashlib import blake2b
from math import ceil
import random


class CuckooFilter:
    def __init__(
        self,
        capacity: int,
        bucket_size: int = 4,
        fingerprint_bits: int = 12,
        max_kicks: int = 500,
        target_load: float = 0.90,
        seed: int = 0,
    ):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if bucket_size <= 0:
            raise ValueError("bucket_size must be positive")
        if not 1 <= fingerprint_bits <= 64:
            raise ValueError("fingerprint_bits must be in [1, 64]")
        if max_kicks < 0:
            raise ValueError("max_kicks must be non-negative")
        if not 0 < target_load < 1:
            raise ValueError("target_load must be between 0 and 1")

        required = max(1, ceil(capacity / (bucket_size * target_load)))
        self.bucket_count = 1 << (required - 1).bit_length()
        self.index_mask = self.bucket_count - 1
        self.bucket_size = bucket_size
        self.fingerprint_bits = fingerprint_bits
        self.fingerprint_mask = (1 << fingerprint_bits) - 1
        self.max_kicks = max_kicks

        self.buckets = [
            [None] * bucket_size
            for _ in range(self.bucket_count)
        ]
        self.size = 0
        self.rng = random.Random(seed)

    @staticmethod
    def _hash64(payload: bytes) -> int:
        digest = blake2b(payload, digest_size=8).digest()
        return int.from_bytes(digest, "little")

    @staticmethod
    def _check_key(key: bytes) -> None:
        if not isinstance(key, bytes):
            raise TypeError("key must be bytes")

    def _fingerprint(self, key: bytes) -> int:
        return self._hash64(b"fp:" + key) & self.fingerprint_mask

    def _index1(self, key: bytes) -> int:
        return self._hash64(b"idx:" + key) & self.index_mask

    def _alternate_index(self, index: int, fingerprint: int) -> int:
        width = (self.fingerprint_bits + 7) // 8
        fp_bytes = fingerprint.to_bytes(width, "little")
        offset = self._hash64(b"alt:" + fp_bytes) & self.index_mask
        return (index ^ offset) & self.index_mask

    def _indexes(self, key: bytes) -> tuple[int, int, int]:
        self._check_key(key)
        fingerprint = self._fingerprint(key)
        first = self._index1(key)
        second = self._alternate_index(first, fingerprint)
        return fingerprint, first, second

    def _empty_slot(self, bucket_index: int) -> int | None:
        for slot, value in enumerate(self.buckets[bucket_index]):
            if value is None:
                return slot
        return None

    def _find_slot(
        self,
        fingerprint: int,
        first: int,
        second: int,
    ) -> tuple[int, int] | None:
        for bucket_index in dict.fromkeys((first, second)):
            for slot, value in enumerate(self.buckets[bucket_index]):
                if value == fingerprint:
                    return bucket_index, slot
        return None

    @property
    def load_factor(self) -> float:
        total_slots = self.bucket_count * self.bucket_size
        return self.size / total_slots

    def contains(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)
        return self._find_slot(fingerprint, first, second) is not None

    def insert(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)

        for bucket_index in dict.fromkeys((first, second)):
            slot = self._empty_slot(bucket_index)
            if slot is not None:
                self.buckets[bucket_index][slot] = fingerprint
                self.size += 1
                return True

        index = self.rng.choice((first, second))
        current = fingerprint
        swaps = []

        for _ in range(self.max_kicks):
            slot = self.rng.randrange(self.bucket_size)
            evicted = self.buckets[index][slot]

            if evicted is None:
                raise RuntimeError("kick invariant violated")

            self.buckets[index][slot] = current
            swaps.append((index, slot, evicted))

            current = evicted
            index = self._alternate_index(index, current)

            empty = self._empty_slot(index)
            if empty is not None:
                self.buckets[index][empty] = current
                self.size += 1
                return True

        # Không tìm được chỗ: hoàn tác mọi lần thay slot.
        for bucket_index, slot, old_value in reversed(swaps):
            self.buckets[bucket_index][slot] = old_value

        return False

    def delete(self, key: bytes) -> bool:
        fingerprint, first, second = self._indexes(key)
        location = self._find_slot(fingerprint, first, second)

        if location is None:
            return False

        bucket_index, slot = location
        self.buckets[bucket_index][slot] = None
        self.size -= 1
        return True


# Ví dụ sử dụng
filter_ = CuckooFilter(
    capacity=100,
    bucket_size=4,
    fingerprint_bits=12,
    max_kicks=500,
    seed=7,
)

keys = [b"alice", b"bob", b"carol", b"dave"]

for key in keys:
    assert filter_.insert(key)

for key in keys:
    assert filter_.contains(key)

# Xóa một fingerprint khớp trong hai bucket ứng viên.
deleted = filter_.delete(b"alice")
assert deleted

print("load factor:", round(filter_.load_factor, 3))
```

### 6.1. Vì sao cần rollback?

Mỗi lần kick ghi lại `(bucket_index, slot, old_value)`. Nếu hết giới hạn kick mà vẫn chưa tìm được slot, duyệt log theo thứ tự ngược và khôi phục giá trị cũ. Vì thế insert thất bại không làm mất fingerprint đã tồn tại, cũng không tăng `size`.

Nếu tìm được slot trống, fingerprint cuối cùng được đặt vào đó và chuỗi di chuyển hoàn tất. Khi đó số slot được chiếm tăng đúng một, nên `size` chỉ tăng một lần.

### 6.2. Ý nghĩa kết quả của API

- `insert(key) == True`: fingerprint của lần thêm này đã được đặt thành công.
- `insert(key) == False`: không tìm được vị trí trong giới hạn kick; bảng không đổi.
- `contains(key) == True`: khóa có thể đã được thêm; đây không phải bằng chứng tuyệt đối.
- `contains(key) == False`: khóa không có fingerprint trong hai bucket ứng viên.
- `delete(key) == True`: đã xóa một fingerprint trùng trong hai bucket ứng viên; cần caller quản lý lịch sử thêm/xóa để hạn chế xóa nhầm do collision.

Bản tham khảo không tự khử trùng lặp khi insert: mỗi lần insert thành công lưu thêm một slot. Điều này giúp mô hình hóa số lần thêm, nhưng ứng dụng dùng semantics của set nên tự quản lý duplicate bằng nguồn dữ liệu chính xác bên ngoài. Không nên dựa vào contains để xác nhận tuyệt đối rằng khóa đã tồn tại vì contains có false positive.

## 7. Xác suất false positive và chọn fingerprint

Lookup chỉ so fingerprint ở hai bucket ứng viên. Nếu mỗi slot đang chứa một fingerprint độc lập, phân bố đều trên `2^f` giá trị, xác suất một fingerprint ngẫu nhiên khớp ít nhất một trong tối đa `2b` slot xấp xỉ:

`p_fp = 1 - (1 - 2^{-f})^{2b}`.

Khi `2b/2^f` nhỏ, có thể dùng gần đúng:

`p_fp ≈ 2b/2^f`.

Đây là mô hình gần đúng với giả định hash phân bố đều và các fingerprint đủ độc lập. Nếu một hoặc cả hai bucket chưa đầy, số slot có thể khớp ít hơn; nếu hash không đều hoặc đầu vào có cấu trúc đặc biệt, xác suất thực tế có thể khác.

### 7.1. Chọn số bit theo mục tiêu lỗi

Nếu muốn false positive không vượt quá mục tiêu `epsilon` theo xấp xỉ trên, chọn:

`f >= ceil(log2(2b/epsilon))`.

Ví dụ bucket có `b=4` slot và mục tiêu khoảng `epsilon=0.001`:

`f >= ceil(log2(8/0.001)) = ceil(log2(8000)) = 13`.

Fingerprint 13 bit cho xác suất xấp xỉ `8/8192 ≈ 0.000977` theo mô hình này. Tăng fingerprint lên 16 bit giảm xác suất xấp xỉ còn `8/65536 ≈ 0.000122`, nhưng tăng số bit lưu trên mỗi slot.

Không nên chọn fingerprint chỉ dựa trên một ví dụ. Hãy xác định trước false positive cho phép, bucket size, tải bảng và mức độ độc lập của hash.

### 7.2. Số slot và tải bảng

Gọi `alpha` là hệ số tải:

`alpha = number_of_stored_fingerprints / (m * b)`.

Tải càng cao, bảng càng tiết kiệm slot trên mỗi mục nhưng càng khó tìm vị trí khi insert phải kick. Cuckoo filter có thể gặp chuỗi kick dài hoặc insert thất bại trước khi mọi slot đều đầy. Vì vậy cần giới hạn kick và có kế hoạch cho stash hoặc rebuild.

Trong code tham khảo, `target_load` dùng để ước lượng số bucket ban đầu. Đây là mục tiêu cấp phát, không phải lời hứa rằng mọi chuỗi insert đều thành công tới đúng ngưỡng đó.

### 7.3. Ước lượng bộ nhớ trên mỗi khóa

Nếu mỗi slot lưu `f` bit và tỷ lệ lấp đầy là `alpha`, chi phí fingerprint lý tưởng trên mỗi mục xấp xỉ:

`bits_per_item ≈ f/alpha`.

Ví dụ `f=13` và `alpha=0.90` cho khoảng `14.44` bit trên mỗi fingerprint, chưa tính metadata, padding, seed, stash và overhead của cấu trúc triển khai.

Code Python dùng list, integer và object nên bộ nhớ thực tế lớn hơn nhiều so với biểu diễn bit-packed. Cài đặt hiệu năng cao thường lưu fingerprint trong mảng số nguyên có độ rộng cố định hoặc vùng nhớ đóng gói.

## 8. Bất biến và tính đúng của thao tác

Một Cuckoo filter cần giữ các bất biến sau:

1. Mỗi fingerprint được lưu trong một trong hai bucket ứng viên của khóa đã tạo ra nó.
2. Mỗi bucket có không quá `b` slot được chiếm.
3. Insert thành công tăng số mục lưu đúng một.
4. Insert thất bại không làm mất fingerprint đã có và không tăng số mục lưu.
5. Lookup kiểm tra cả hai bucket ứng viên.
6. Delete chỉ loại một slot fingerprint trùng, theo hợp đồng xóa mà ứng dụng chấp nhận.

### 8.1. Vì sao lookup không bỏ sót khóa đã thêm?

Khi insert thành công, fingerprint ban đầu được đặt vào một trong hai bucket hợp lệ. Nếu phải kick, mỗi lần fingerprint bị đẩy sẽ chuyển sang bucket thay thế tính từ fingerprint đó. Do tính đảo ngược của XOR, vị trí mới vẫn là bucket ứng viên hợp lệ.

Vì vậy, sau chuỗi kick thành công, fingerprint của khóa vẫn nằm trong một trong hai bucket mà lookup của chính khóa đó kiểm tra. Do đó lookup không bỏ sót khóa đã thêm thành công, miễn là filter không bị xóa nhầm hoặc hỏng trạng thái.

### 8.2. Vì sao rollback cần đi theo thứ tự ngược?

Một chuỗi kick có thể chạm lại cùng bucket hoặc cùng slot. Log lưu trạng thái cũ của từng lần thay. Khôi phục theo thứ tự ngược đảm bảo lần thay gần nhất được hoàn tác trước; sau đó các lần thay trước mới được khôi phục. Nếu khôi phục theo thứ tự xuôi, một giá trị trung gian có thể ghi đè trạng thái ban đầu.

### 8.3. False positive không phải bằng chứng khóa tồn tại

Nếu lookup trả positive, filter chỉ tìm thấy một fingerprint trùng trong bucket ứng viên. Khóa khác có thể đã tạo fingerprint đó. Ứng dụng cần xác minh với kho chính xác nếu quyết định sau đó có chi phí hoặc hậu quả quan trọng.

## 9. Độ phức tạp thời gian và bộ nhớ

Gọi `b` là số slot mỗi bucket, `L` là giới hạn kick, `m` là số bucket và `n` là số fingerprint đang lưu.

| Thao tác | Chi phí |
|---|---:|
| Tính fingerprint và hai bucket | Phụ thuộc độ dài khóa; hash một khóa dài `s` byte tốn `O(s)` |
| Lookup | `O(b)` để kiểm tra tối đa hai bucket |
| Delete | `O(b)` để tìm slot trong hai bucket |
| Insert không kick | `O(b)` để tìm slot trống |
| Insert có kick | Tối đa `O(Lb)` với cách quét bucket đơn giản |
| Bộ nhớ fingerprint | `O(mbf)` bit |
| Bộ nhớ theo số mục | `O(nf/alpha)` bit, bỏ qua metadata |

Khi `b` và `L` là hằng số, lookup, delete và insert có giới hạn số bước là hằng số sau khi tính hash. Insert có thể thất bại do chuỗi kick chạm chu trình hoặc bảng gần đầy; thất bại không đồng nghĩa mọi slot đã được lấp đầy.

### 9.1. So với Bloom filter

| Tiêu chí | Bloom filter cơ bản | Cuckoo filter |
|---|---|---|
| Đơn vị lưu | Bit trong bit array | Fingerprint trong bucket |
| Lookup | Kiểm tra nhiều bit | Kiểm tra hai bucket |
| False positive | Có | Có |
| False negative khi chỉ insert | Không, nếu vận hành đúng | Không, nếu insert thành công và trạng thái không hỏng |
| Xóa một mục | Không có trong biến thể cơ bản | Có thao tác delete, nhưng cần quản lý collision |
| Insert khi gần đầy | Có thể tiếp tục nhưng FPR tăng | Có thể gặp kick dài hoặc insert thất bại |
| Dữ liệu khôi phục | Không lưu khóa | Không lưu khóa |

Cuckoo filter hữu ích khi cần xóa và muốn kiểm tra membership bằng số lần truy cập bucket nhỏ. Bloom filter có thể phù hợp hơn nếu chỉ thêm, không xóa và cần cấu trúc đơn giản. Không có cấu trúc nào luôn thắng; so sánh theo false positive mục tiêu, số lần cập nhật, bộ nhớ và chi phí triển khai.

## 10. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Dùng fingerprint quá ngắn | False positive tăng | Chọn f theo epsilon và bucket size |
| Chỉ kiểm tra bucket đầu | Bỏ sót fingerprint đang ở bucket thay thế | Lookup cả hai bucket |
| Tính alternate index từ khóa gốc trong lúc kick | Không thể tìm bucket thay thế của fingerprint bị đẩy khi không có khóa | Tính offset chỉ từ fingerprint |
| Không giữ tính đảo ngược của alternate index | Fingerprint có thể đi tới bucket mà lookup không kiểm tra | Dùng công thức XOR với m là lũy thừa 2 |
| Đẩy vô hạn | Insert có thể không kết thúc | Giới hạn max kicks |
| Bỏ fingerprint cuối khi hết lượt kick | Tạo false negative cho khóa cũ | Rollback hoặc giữ stash |
| Tăng size ở mỗi lần kick | Bộ đếm mục lưu sai | Chỉ tăng size một lần khi insert thành công |
| Gọi delete cho khóa không chắc đã thêm | Có thể xóa nhầm fingerprint trùng | Quản lý lịch sử insert/delete hoặc metadata định vị |
| Coi positive là chắc chắn tồn tại | Quyết định nghiệp vụ sai khi có false positive | Xác minh bằng kho chính xác |
| Resize chỉ từ fingerprint | Không thể dựng lại khóa gốc | Giữ nguồn dữ liệu gốc bên ngoài |

## 11. Khi nào nên dùng Cuckoo filter?

Cuckoo filter là lựa chọn đáng cân nhắc khi:

- Ứng dụng cần membership gần đúng và chấp nhận false positive có kiểm soát.
- Cần xóa mục, điều mà Bloom filter cơ bản không hỗ trợ trực tiếp.
- Khóa gốc được lưu ở hệ thống khác; filter chỉ làm lớp kiểm tra nhanh.
- Dữ liệu có thể được băm ổn định và phân bố tốt.
- Có thể chọn trước dung lượng, fingerprint bits, bucket size và chính sách khi insert thất bại.

Không nên dùng filter làm nguồn sự thật duy nhất nếu false positive gây hậu quả nghiêm trọng, nếu cần khôi phục khóa gốc, hoặc nếu phải hỗ trợ xóa chính xác mà không có metadata bổ sung. Với yêu cầu membership chính xác, dùng hash set/map hoặc cấu trúc lưu khóa phù hợp.

## 12. Bài tập tự luyện và gợi ý

**Bài 1 — Fingerprint.** Nếu fingerprint có 10 bit, có bao nhiêu giá trị có thể?

*Gợi ý:* `2^10=1024`.

**Bài 2 — Số bucket.** Có 64 bucket, mỗi bucket 4 slot. Tổng số slot là bao nhiêu?

*Gợi ý:* `64*4=256`.

**Bài 3 — Alternate index.** Nếu `i_1=6` và `Delta=3`, tính `i_2` theo XOR.

*Gợi ý:* `6 XOR 3 = 5`.

**Bài 4 — Đảo ngược XOR.** Với kết quả ở Bài 3, XOR tiếp với 3 thu lại chỉ số nào?

*Gợi ý:* 6, vì XOR cùng giá trị hai lần trả về đầu vào.

**Bài 5 — Lookup.** Vì sao phải kiểm tra cả hai bucket ứng viên?

*Gợi ý:* Fingerprint có thể đang ở bucket đầu hoặc đã bị kick sang bucket thay thế.

**Bài 6 — False positive.** Một khóa chưa từng insert nhưng fingerprint trùng một slot trong bucket ứng viên. Lookup trả gì?

*Gợi ý:* Positive giả; filter nói “có thể tồn tại”.

**Bài 7 — Ước lượng FPR.** Với `b=4` và `f=12`, xấp xỉ `2b/2^f` là bao nhiêu?

*Gợi ý:* `8/4096≈0.001953`, tức khoảng 0.195%.

**Bài 8 — Chọn fingerprint.** Với bucket size 4 và mục tiêu false positive xấp xỉ 0.001, cần tối thiểu bao nhiêu bit theo công thức gần đúng?

*Gợi ý:* `ceil(log2(8/0.001))=13` bit.

**Bài 9 — Kick.** Vì sao fingerprint bị đẩy phải đi tới alternate bucket của chính nó?

*Gợi ý:* Hai bucket đó là hai vị trí hợp lệ mà lookup của khóa gốc kiểm tra.

**Bài 10 — Giới hạn kick.** Nếu hết max kicks mà không tìm được slot, tại sao không được bỏ fingerprint đang bị đẩy?

*Gợi ý:* Nó đại diện cho một khóa cũ đã insert; bỏ nó sẽ tạo false negative.

**Bài 11 — Rollback.** Vì sao cần hoàn tác log theo thứ tự ngược?

*Gợi ý:* Các lần thay có thể chạm lại cùng slot; đảo ngược thứ tự khôi phục chính xác trạng thái trước insert.

**Bài 12 — Delete.** Vì sao delete một khóa không tồn tại có thể làm mất fingerprint của khóa khác?

*Gợi ý:* Fingerprint và bucket ứng viên có thể trùng; filter không giữ khóa gốc để phân biệt.

**Bài 13 — Load factor.** Khi tải bảng tăng, vì sao insert dễ gặp chuỗi kick dài hơn?

*Gợi ý:* Ít slot trống hơn nên fingerprint bị đẩy phải tiếp tục tìm chỗ trong các bucket đầy.

**Bài 14 — So sánh Bloom.** Khi ứng dụng chỉ thêm mục và không bao giờ xóa, Bloom filter có thể là lựa chọn nào?

*Gợi ý:* Có thể đơn giản hơn; cần so sánh bộ nhớ và FPR theo workload.

**Bài 15 — Kiểm thử.** Vì sao không nên viết test khẳng định mọi khóa chưa insert đều trả negative?

*Gợi ý:* Cấu trúc cho phép false positive; test cần kiểm tra khóa đã insert không bị bỏ sót và đo tỷ lệ positive giả trên mẫu phù hợp.

---

**Điểm cần nắm:** Cuckoo filter lưu fingerprint ngắn thay cho khóa gốc. Mỗi khóa có hai bucket ứng viên; alternate index được tính từ fingerprint bằng XOR để có thể tìm lại vị trí còn lại khi kick. Lookup kiểm tra cả hai bucket, insert đặt fingerprint vào slot trống hoặc đẩy fingerprint khác theo chuỗi có giới hạn, và delete loại một slot khớp. Số bit fingerprint quyết định false positive; với bucket size b, xác suất gần đúng là 2b/2^f. Bất biến quan trọng là mọi fingerprint đã insert thành công luôn nằm trong một bucket ứng viên hợp lệ và insert thất bại phải rollback hoặc giữ stash. Filter tiết kiệm bộ nhớ và hỗ trợ xóa, nhưng chỉ trả membership gần đúng, không lưu khóa gốc và cần quản lý cẩn thận collision khi delete.
