# Băm lại khi tăng hoặc giảm dung lượng

Một bảng băm đang chứa các cặp khóa–giá trị trong 8 bucket. Ban đầu việc tra cứu khá nhanh, nhưng khi số bản ghi tăng, một số bucket có thể trở nên đông đúc hoặc chuỗi thăm dò kéo dài. Giải pháp quen thuộc là **tăng dung lượng** của bảng rồi **phân phối lại toàn bộ các khóa**. Chiều ngược lại cũng đáng quan tâm: sau khi xóa nhiều dữ liệu, giữ một bảng khổng lồ có thể lãng phí bộ nhớ; một số cách cài đặt sẽ **giảm dung lượng** và băm lại các mục còn sống.

Quá trình đó gọi là **rehashing** (*băm lại*). Điểm dễ nhầm là nó **không chỉ cấp phát thêm hoặc bớt ô**. Vị trí của một khóa phụ thuộc vào số bucket, mặt nạ bit hoặc quy tắc thăm dò, nên khi thay cấu trúc bảng, phải đặt lại những mục đang tồn tại để các phép tìm kiếm sau đó vẫn đúng.

Đây là bài thuộc chương **Bảng băm** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào **thời điểm tăng/giảm dung lượng, quy trình rehash, tính đúng đắn và chi phí phải trả**.

Sau bài học, bạn có thể:

- Phân biệt **số phần tử `n`**, **số bucket/ô `m`** và **hệ số tải `α=n/m`**.
- Giải thích vì sao tăng hoặc giảm `m` khiến vị trí bắt đầu của khóa có thể thay đổi.
- Thực hiện từng bước rehash với **separate chaining** và **open addressing**.
- Thiết kế điều kiện tăng/giảm để kiểm soát độ trễ, bộ nhớ và tránh co giãn liên tục.
- Chứng minh rehash phải bảo toàn các cặp khóa–giá trị và tính duy nhất của khóa.
- Phân biệt **chi phí một lần rehash `O(n)` hoặc `O(n+m')`** với **chi phí thêm khấu hao kỳ vọng**.
- Nhận biết ảnh hưởng lên iterator, pointer/reference, mã băm, dữ liệu đã xóa và thứ tự duyệt.

## 1. Rehash thay đổi điều gì?

Trong bảng băm, hàm băm `H(k)` tạo một mã băm từ khóa `k`. Một mô hình đơn giản để chọn bucket là:

\[
\operatorname{bucket}(k,m)=H(k)\bmod m,
\]

với `m > 0`. Mỗi bucket chứa một chuỗi/mảng các mục va chạm (*separate chaining*) hoặc là điểm bắt đầu một chuỗi dò ô (*open addressing*).

Nếu `m` đổi thành `m'`, công thức định vị trở thành:

\[
\operatorname{bucket}_{\mathrm{new}}(k)=H(k)\bmod m'.
\]

Thông thường:

\[
H(k)\bmod m\ne H(k)\bmod m'.
\]

Do đó, **một khóa có thể phải chuyển bucket hoặc ô, dù giá trị khóa không thay đổi**. Mục tiêu của rehash là tạo biểu diễn mới mà mọi khóa vẫn tìm được bằng đúng thuật toán tra cứu hiện hành.

### 1.1. Rehash có nhất thiết tính lại `H(k)`?

Thuật ngữ “rehash” thường được dùng cho cả việc **tái xây bảng** và **tính lại vị trí** của mọi mục. Nếu bảng lưu sẵn hash code đầy đủ, nó có thể dùng lại `H(k)` và chỉ tính bucket/probe mới. Nếu không lưu sẵn, có thể phải gọi hàm băm lại. Không nên đánh đồng “mọi khóa phải được **đặt lại**” với “mọi mã băm bắt buộc phải được tính lại từ đầu”.

Các thao tác cần phân biệt:

| Thao tác | Điều xảy ra |
| --- | --- |
| **Thêm khóa mới** | Có thể thêm trực tiếp nếu tải và cấu trúc hiện tại cho phép |
| **Cập nhật value của khóa cũ** | Thường không tăng số mục; bình thường không cần tăng bảng chỉ vì cập nhật value |
| **Tăng dung lượng** | Tạo thêm bucket/ô và tái bố trí mục theo cấu trúc mới |
| **Giảm dung lượng** | Tạo bảng nhỏ hơn nếu còn đủ khả năng chứa các mục hiện hành |
| **Rehash cùng số bucket** | Có thể tái xây để loại tombstone, thay layout hoặc bảo trì cấu trúc |
| **Xóa khóa** | Giảm số mục; không có nghĩa phải lập tức thu nhỏ bảng |

**Size khác capacity.** Với bảng băm, “size” thường là số khóa phân biệt hiện có. “Capacity” đôi khi được dùng cho số ô lưu trữ, đôi khi cho số phần tử tối đa trước khi mở rộng; thuật ngữ phụ thuộc thư viện. Để tránh nhập nhằng, bài này dùng `n` cho số mục và `m` cho số bucket/ô.

## 2. Hệ số tải quyết định lúc nào nên thay đổi dung lượng

Gọi:

- `n`: số cặp khóa–giá trị đang tồn tại (hoặc số khóa của một hash set).
- `m`: số bucket nếu dùng chaining, hoặc số ô nếu dùng open addressing.
- `α=n/m`: **hệ số tải** (*load factor*).

Ví dụ `n=6`, `m=8` thì:

\[
\alpha=\frac{6}{8}=0{,}75.
\]

Hệ số tải liên quan đến hiệu năng nhưng cách diễn giải phụ thuộc kiểu bảng:

- **Chaining:** một bucket có thể chứa nhiều mục, do đó `α` có thể lớn hơn `1`. Trong mô hình băm đủ đều, `α` xấp xỉ độ dài bucket trung bình.
- **Open addressing:** một ô hiện hành chứa tối đa một mục, nên `n≤m`. Khi bảng gần đầy, chuỗi probe thường dài hơn; dấu mộ (*tombstone*) sau xóa cũng có thể khiến tìm kiếm chậm ngay cả khi `n` thấp.

### 2.1. Ngưỡng mở rộng

Đặt ngưỡng tải trên là `α_{\max}`, ví dụ `0,75` trong một thiết kế minh họa. Trước khi thêm khóa **mới**, kiểm tra:

```text
if (n + 1) / m > max_load:
    grow_and_rehash()
insert_new_key()
```

Kiểm tra `n+1` là có chủ ý: tránh để thao tác chèn mới đẩy hệ số tải vượt ngưỡng. Nếu khóa đã tồn tại và chỉ cập nhật giá trị, `n` không tăng; một hiện thực có thể cập nhật mà không thay dung lượng.

Ngưỡng `0,75` không phải quy tắc bắt buộc của mọi bảng. Chaining có thể chấp nhận ngưỡng khác, còn linear probing có thể cần giữ phần trống lớn hơn tùy mục tiêu độ trễ.

### 2.2. Ngưỡng thu nhỏ

Đặt ngưỡng thấp `α_{\min}`, chẳng hạn `0,20`. Sau khi xóa thành công:

```text
if n / m < min_load and m > min_bucket_count:
    shrink_and_rehash()
```

Đừng thu nhỏ nếu bảng nhỏ hơn không còn đủ chỗ hoặc ngay lập tức vượt ngưỡng tải trên. Với bảng open addressing còn phải bảo đảm có đủ ô trống cho quy tắc thăm dò.

Giảm kích thước bảng là **một lựa chọn chính sách**, không phải nghĩa vụ của phép `erase`. Một số bảng băm giữ vùng lưu trữ sau khi xóa để tránh cấp phát lại hoặc để sẵn chỗ cho những lần thêm tiếp theo.

### 2.3. Vì sao cần hai ngưỡng khác nhau?

Nếu luôn mở rộng khi tải vừa vượt `0,5` và thu nhỏ ngay khi tải vừa dưới `0,5`, một chuỗi **thêm một khóa, xóa một khóa, thêm lại** có thể khiến bảng liên tục xây mới.

Để tránh *thrashing*, thường dùng **hysteresis** (khoảng trễ):

```text
Ngưỡng thu nhỏ: alpha < 0,20
Vùng ổn định:   0,20 <= alpha <= 0,75
Ngưỡng tăng:    alpha > 0,75
```

Nếu bảng tăng gấp đôi khi tải cao, hệ số tải sau tăng giảm đáng kể; nếu bảng giảm còn một nửa khi rất thưa, hệ số tải sau giảm tăng lên nhưng vẫn cách xa ngưỡng mở rộng. Nhờ vậy những dao động nhỏ về `n` thường không kích hoạt rehash liên tiếp.

## 3. Ví dụ tính tay: tăng rồi giảm số bucket

Chọn bảng **separate chaining**, khóa nguyên không âm, mã băm `H(k)=k` và vị trí bucket `k mod m`. Giả sử `m=5`, cần lưu bốn khóa `10,15,20,4`.

### 3.1. Trước khi tăng

| Khóa | Với `m=5` | Bucket |
| ---: | --- | ---: |
| 10 | `10 mod 5` | 0 |
| 15 | `15 mod 5` | 0 |
| 20 | `20 mod 5` | 0 |
| 4 | `4 mod 5` | 4 |

```text
m = 5, n = 4, alpha = 4/5 = 0,80

bucket 0: (10,A) -> (15,B) -> (20,C)
bucket 1: —
bucket 2: —
bucket 3: —
bucket 4: (4,D)
```

Với chính sách mở rộng khi `α>0,75`, hệ số tải `0,80` đã vượt ngưỡng. Giả sử ta tăng lên `m'=11` bucket.

### 3.2. Sau khi tăng từ 5 lên 11

Từng khóa phải được phân phối theo `k mod 11`:

| Khóa | Bucket cũ với `m=5` | Bucket mới với `m'=11` |
| ---: | ---: | ---: |
| 10 | 0 | 10 |
| 15 | 0 | 4 |
| 20 | 0 | 9 |
| 4 | 4 | 4 |

```text
m = 11, n = 4, alpha = 4/11 ≈ 0,364

bucket  4: (15,B) -> (4,D)
bucket  9: (20,C)
bucket 10: (10,A)
các bucket còn lại: —
```

Lưu ý khóa `15` và `4` vẫn va chạm, nhưng `10` và `20` đã tách ra. **Tăng dung lượng giúp phân bố tốt hơn trong điều kiện phù hợp, chứ không xóa được mọi va chạm theo định nghĩa.**

Nếu chỉ thay biến `m` thành 11 nhưng giữ nguyên các mục ở bucket cũ, `get(10)` sẽ tìm ở bucket 10 thay vì bucket 0 và trả kết quả sai. **Đó là lý do bắt buộc phải tái bố trí theo phép định vị mới.**

### 3.3. Khi xóa nhiều mục rồi giảm lại

Giả sử ta xóa `15` và `4`; bảng còn hai mục `(10,A)` và `(20,C)`:

```text
m = 11, n = 2, alpha = 2/11 ≈ 0,182
bucket  9: (20,C)
bucket 10: (10,A)
```

Với ngưỡng thu nhỏ `α<0,20`, bảng đủ thưa để cân nhắc giảm còn `m'=5`:

```text
m = 5, n = 2, alpha = 2/5 = 0,40
bucket 0: (10,A) -> (20,C)
bucket 1..4: —
```

Lần này hai khóa lại va chạm ở bucket 0, nhưng `n` và các giá trị vẫn không đổi trong **bước rehash**. Bước **xóa** trước đó mới là thao tác làm giảm `n` từ 4 xuống 2.

**Điều quan trọng:** ví dụ tăng từ 5 lên 11 và giảm từ 11 về 5 chỉ là chính sách minh họa. Thư viện chuẩn không có nghĩa vụ chọn đúng những số bucket này.

## 4. Thuật toán rehash với separate chaining

Giả sử bảng đang có `old_buckets`. Mỗi bucket chứa một danh sách/mảng các cặp `(key,value)`, và có một hàm `bucket_index(key, m)` xác định vị trí đúng trong bảng có `m` bucket.

Pseudocode:

```text
REHASH_CHAINING(new_bucket_count):
    require new_bucket_count > 0
    new_buckets = array of new_bucket_count empty buckets

    for each old_bucket in old_buckets:
        for each (key, value) in old_bucket:
            j = bucket_index(key, new_bucket_count)
            add (key, value) to new_buckets[j]

    old_buckets = new_buckets
    // n không đổi; không được tăng n cho từng khóa đã di chuyển.
```

Nếu mục tiêu là tăng/giảm dung lượng, `new_bucket_count` được quyết định bởi chính sách tải. Nếu mục tiêu là dọn cấu trúc, số bucket mới cũng có thể bằng số bucket cũ.

### 4.1. Các bất biến phải giữ

Một rehash đúng phải bảo toàn:

1. **Tập khóa logic:** mọi khóa tồn tại trước rehash đều tồn tại sau rehash.
2. **Giá trị đi kèm:** `get(k)` trước và sau rehash trả cùng một `value` cho mọi khóa đang có.
3. **Tính duy nhất của khóa:** không tạo thêm hai bản ghi có khóa được coi là bằng nhau.
4. **Kích thước:** `n_{\mathrm{after}}=n_{\mathrm{before}}`, vì rehash không phải phép thêm hoặc xóa logic.
5. **Định vị:** mỗi mục nằm trong bucket có chỉ số đúng với `m'`.
6. **Khả năng tìm lại:** `get(k)` và `contains(k)` dùng bảng mới phải hoạt động đúng.

**Bẫy thường gặp:** dùng luôn `put` thông thường để nạp từng mục vào bảng mới, nhưng `put` lại tăng `size` và có thể kích hoạt rehash tiếp. Có thể làm vậy nếu thiết kế rõ việc tạo một **bảng mới rỗng** và cuối cùng thay trạng thái, nhưng trong cài đặt trực tiếp nên dùng hàm “đặt mục nội bộ” không tăng số phần tử và không kiểm tra ngưỡng.

### 4.2. Khi nào phải cấp phát nút mới?

Với chaining dùng **danh sách liên kết các nút**, một số hiện thực có thể tái nối các nút cũ sang bucket mới, không cần sao chép từng đối tượng giá trị. Cách cài khác có thể tạo mảng bucket mới rồi chuyển/copy các cặp vào các bucket mới.

Không nên cho rằng **mọi kiểu rehash** đều di chuyển địa chỉ đối tượng giống `std::vector`. Hợp đồng về iterator và tham chiếu của thư viện quyết định điều gì còn hợp lệ; phần 11 sẽ minh họa bằng `std::unordered_map`.

### 4.3. Khi bảng rỗng

Rehash một bảng `n=0` không cần chuyển bản ghi nào, nhưng vẫn có thể cần khởi tạo mảng mới `m'` bucket/ô. Vì vậy, nếu tính chi phí khởi tạo vùng bảng, công việc không nhất thiết là `O(n)` khi `m'` rất lớn; cận tổng quát thích hợp hơn là `O(n+m')` với mô hình cấp phát/khởi tạo theo số ô.

## 5. Open addressing: vì sao không thể chỉ chép ô cũ?

**Open addressing** lưu mỗi mục trong một ô của chính mảng bảng. Khi xảy ra va chạm, thuật toán thử những ô khác theo một **dãy probe**. Với *linear probing*:

\[
p(k,t)=(H(k)+t)\bmod m,\quad t=0,1,\ldots
\]

Đổi `m` làm thay đổi **cả điểm bắt đầu và dãy probe**. Vì thế phải lấy **từng mục đang chiếm ô** và chèn lại bằng quy tắc probe của bảng mới.

Ví dụ với `m=5` và khóa `10,15,20`, linear probing đặt:

```text
index:  0     1     2     3     4
slot:  (10)  (15)  (20)   —     —
```

Nếu tăng thành `m'=11`, các vị trí bắt đầu là `10,4,9`. Việc chép nguyên mảng 5 ô sang 5 ô đầu của bảng mới không còn phù hợp với quy tắc tìm kiếm; khóa `10` sẽ được tìm từ ô 10, không phải ô 0.

### 5.1. Rehash giúp dọn tombstone

Khi xóa trong open addressing, một ô có thể phải giữ dấu **DELETED/TOMBSTONE** để đường tìm kiếm không bị ngắt. Sau nhiều lần xóa:

```text
EMPTY     : ô chưa từng sử dụng theo chuỗi dò hiện tại
OCCUPIED  : có khóa–giá trị đang sống
DELETED   : từng có mục, nay bị xóa nhưng vẫn phải tiếp tục dò
```

Trong rehash, ta chỉ **chèn lại những ô OCCUPIED**. Các tombstone không đại diện cho khóa hiện hành, nên **không cần và không được chuyển** sang bảng mới.

```text
OLD:
[EMPTY] [A] [DELETED] [B] [DELETED] [C] [...]

REHASH:
Khởi tạo các ô mới là EMPTY
Chèn lại A, B, C theo probe của m' mới
Không chép tombstone
```

Như vậy rehash có thể có ích **ngay cả khi không tăng/giảm số ô**: nó làm sạch dấu mộ và tái xây một chuỗi probe hợp lệ.

### 5.2. Thứ tự thao tác chính xác

1. Chọn `m'` đủ lớn để chứa các khóa hiện hành và đáp ứng hệ số tải mong muốn.
2. Tạo bảng mới với **toàn bộ ô ở trạng thái EMPTY**.
3. Quét các ô cũ; bỏ qua EMPTY và DELETED.
4. Với mỗi OCCUPIED, dùng hàm băm và **dãy probe ứng với `m'`** để chèn vào bảng mới.
5. Sau khi đã chuyển thành công, cập nhật bảng hiện hành và đặt lại bộ đếm tombstone.

Một bảng open addressing **không thể** thu nhỏ xuống dưới số khóa đang hiện hữu; nếu muốn giữ khả năng thăm dò hiệu quả, còn phải dự trữ thêm các ô trống. Nếu `n=m'`, nhiều phương án open addressing không còn một ô EMPTY để báo dừng ở truy vấn vắng mặt, dù vẫn chứa được `n` bản ghi.

### 5.3. Khi xóa và nạp lại, không xử lý trùng như bản ghi mới

Mọi khóa trong bảng cũ đã được bảo đảm là duy nhất ở mức Map/Set. Rehash chỉ cần đưa từng khóa sống vào bảng mới đúng một lần; không thể coi tombstone là khóa hoặc sinh một bản ghi trùng do chuỗi probe va chạm.

Nếu một hiện thực cho phép khóa thay đổi hash/equality khi đang lưu, việc rehash có thể làm lộ vấn đề bất biến đã có. Cách đúng là dùng khóa ổn định và phép so sánh nhất quán, không xem rehash là một phương pháp sửa mọi lỗi định danh.

## 6. Ví dụ Python: bảng băm tự tăng, tự giảm và băm lại

Mã dưới đây xây **Hash Map theo chaining** dành cho khóa số nguyên và giá trị chuỗi. Đây là **mô hình học thuật**: bucket được lưu bằng list Python, hàm định vị đơn giản `key % m`, không phải hàm băm an toàn trước khóa đối kháng.

Quy ước cụ thể:

- Ban đầu có 4 bucket và không giảm dưới 4.
- Khi chèn **khóa mới** khiến `(n+1)/m > 0,75`, tăng gấp đôi số bucket trước khi chèn.
- Sau khi xóa thành công, nếu `n/m < 0,20` và `m > 4`, giảm còn một nửa rồi rehash.
- Khi chỉ cập nhật giá trị cho khóa cũ, `n` không tăng và không cần mở rộng.
- `_rehash` phân bố lại khóa, không sửa `_size`.

```python
class ResizingIntMap:
    """Minh họa chaining, tăng/giảm bucket và rehash."""

    def __init__(self) -> None:
        self._min_buckets = 4
        self._buckets: list[list[tuple[int, str]]] = [
            [] for _ in range(self._min_buckets)
        ]
        self._size = 0

    def _bucket_index(self, key: int, count: int) -> int:
        return key % count  # Python cho kết quả trong [0, count).

    @property
    def size(self) -> int:
        return self._size

    @property
    def bucket_count(self) -> int:
        return len(self._buckets)

    def _rehash(self, new_count: int) -> None:
        """Tạo bucket mới; chỉ chuyển mục hiện có, không đổi size."""
        if new_count < self._min_buckets:
            raise ValueError("new_count nhỏ hơn dung lượng tối thiểu")

        fresh: list[list[tuple[int, str]]] = [
            [] for _ in range(new_count)
        ]
        for old_bucket in self._buckets:
            for key, value in old_bucket:
                target = self._bucket_index(key, new_count)
                fresh[target].append((key, value))

        # Chỉ thay mảng hiện hành sau khi đã nạp xong bảng mới.
        self._buckets = fresh
        # self._size giữ nguyên!

    def put(self, key: int, value: str) -> bool:
        """True nếu thêm khóa mới; False nếu cập nhật giá trị cũ."""
        index = self._bucket_index(key, self.bucket_count)
        bucket = self._buckets[index]

        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return False

        # Không có khóa: chuẩn bị tải cho n + 1 mục.
        if (self._size + 1) * 4 > 3 * self.bucket_count:
            self._rehash(self.bucket_count * 2)

        new_index = self._bucket_index(key, self.bucket_count)
        self._buckets[new_index].append((key, value))
        self._size += 1
        return True

    def get(self, key: int) -> str:
        index = self._bucket_index(key, self.bucket_count)
        for stored_key, value in self._buckets[index]:
            if stored_key == key:
                return value
        raise KeyError(key)  # Phân biệt vắng khóa với một value cụ thể.

    def erase(self, key: int) -> bool:
        index = self._bucket_index(key, self.bucket_count)
        bucket = self._buckets[index]

        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket.pop(i)
                self._size -= 1

                while (
                    self.bucket_count > self._min_buckets
                    and self._size * 5 < self.bucket_count
                ):
                    smaller = max(
                        self._min_buckets, self.bucket_count // 2
                    )
                    self._rehash(smaller)
                return True
        return False


table = ResizingIntMap()
assert (table.size, table.bucket_count) == (0, 4)

table.put(2, "A")
table.put(7, "B")
table.put(12, "C")
assert (table.size, table.bucket_count) == (3, 4)

# Khóa thứ tư làm tải dự kiến 4/4 = 1,0 > 0,75.
table.put(4, "D")
assert (table.size, table.bucket_count) == (4, 8)
assert table.get(2) == "A"
assert table.get(7) == "B"
assert table.get(12) == "C"
assert table.get(4) == "D"

# Cập nhật khóa cũ không đổi size hoặc số bucket.
assert table.put(7, "B2") is False
assert (table.size, table.bucket_count) == (4, 8)
assert table.get(7) == "B2"

# Xóa ba mục; ở n=1, m=8 thì alpha=0,125<0,20.
assert table.erase(2)
assert table.erase(12)
assert table.erase(4)
assert (table.size, table.bucket_count) == (1, 4)
assert table.get(7) == "B2"

# Xóa khóa không có không đổi số phần tử.
assert table.erase(99) is False
assert table.erase(7) is True
assert (table.size, table.bucket_count) == (0, 4)
```

### 6.1. Vì sao mã gọi `_rehash` thay vì sao chép mảng bucket?

Khóa `7` ở bảng có 4 bucket thuộc bucket `7 mod 4 = 3`. Khi bảng tăng lên 8 bucket, `7` thuộc bucket `7 mod 8 = 7`. Nếu chỉ tạo mảng lớn hơn rồi giữ nguyên bucket 3, `get(7)` sẽ tìm sai chỗ.

Mã xây `fresh` hoàn toàn từ các mục sống và chỉ thay `self._buckets` sau khi bố trí xong. Đây là một cách tổ chức giúp không phơi bày bảng mới chưa hoàn chỉnh trong trạng thái tuần tự thông thường; nó **không tự biến thao tác thành an toàn giữa nhiều luồng** và không phải cam kết chống mọi loại ngoại lệ của Python.

### 6.2. Vì sao không dùng `put` để chuyển từng mục?

`put` là thao tác nghiệp vụ có kiểm tra khóa trùng, tăng `size` và kích hoạt ngưỡng mở rộng. Nếu gọi `put` của **chính bảng đang thay đổi** bên trong `_rehash`, rất dễ đếm sai hoặc gây tái rehash đệ quy. Hàm `_rehash` ở đây chèn trực tiếp vào `fresh` và giữ nguyên `_size`.

### 6.3. Độ phức tạp của ví dụ

Với `n` mục và `m'` bucket mới, `_rehash` tạo `m'` list rỗng và quét `n` mục nên cần `O(n+m')` thời gian trong mô hình phép modulo/append hằng số. Nó cần thêm `O(n+m')` bộ nhớ cho cấu trúc `fresh` cùng các cặp chứa trong bucket trước khi bảng cũ được bỏ.

Vì đây là list-of-lists, chi phí `get/put/erase` ngoài rehash phụ thuộc độ dài bucket; trong trường hợp mọi khóa cùng bucket, vẫn có thể là `O(n)`. Không được suy độ phức tạp trung bình của hash table “tự động” cho hàm băm `key % m` với mọi kiểu dữ liệu đầu vào.

## 7. Phân tích chi phí: một lần đắt, nhiều lần có thể rẻ

Giả sử có `n` mục cũ, bảng mới có `m'` bucket/ô. Một lần rehash thường gồm:

1. Cấp và khởi tạo `m'` bucket/ô: chi phí thường tỉ lệ với `m'` trong mô hình khởi tạo tường minh.
2. Duyệt `n` mục đang tồn tại.
3. Tính lại bucket/probe và đặt mỗi mục vào bảng mới.

Với chaining, mỗi lần đặt mục vào bucket mới tốn `O(1)` theo giả định hash, tính vị trí và thao tác nối/chèn cuối hằng số; khi đó:

\[
T_{\mathrm{rehash}}(n,m')=O(n+m').
\]

Nếu `m'=Θ(n)` thì thường viết gọn `O(n)`. Với open addressing, kết quả `O(n+m')` thường là **cận kỳ vọng** dưới giả định phân bố probe và tải phù hợp; va chạm xấu có thể khiến chèn lại các mục tốn nhiều hơn.

### 7.1. Phân tích khấu hao của việc tăng hình học

Giả sử bảng tăng gần gấp đôi dung lượng khi đầy tương đối, và duy trì số bucket tỉ lệ với số mục. Các lần tăng đáng kể có thể phải chuyển khoảng:

```text
Lần mở rộng:       1    2    3    4 ...
Số mục cần chuyển: c   2c   4c   8c ...
```

Nếu đến lúc lưu `N` mục ta đã chuyển qua các kích thước nhân đôi, tổng số mục từng phải chuyển có dạng cấp số nhân:

\[
c+2c+4c+\cdots < 2N
\]

theo hệ số hằng thích hợp. Tổng công việc dời mục là `O(N)`; cộng `N` lần thêm mới cũng `O(N)`. Vì vậy chi phí **tăng bảng** có thể được phân bổ thành `O(1)` **khấu hao mỗi lần thêm**.

Phát biểu này yêu cầu:

- Dung lượng tăng theo hệ số lớn hơn 1 thay vì tăng từng bucket.
- Chính sách giữ tải và phân bố băm phù hợp.
- Tính hash/so sánh và đặt một mục có chi phí theo mô hình đã chọn.
- Không có chuỗi co giãn gây rehash liên tục do ngưỡng sai.

**Không được kết luận “rehash tốn `O(1)`”.** Một lần rehash vẫn có thể cần di chuyển toàn bộ bảng và làm độ trễ riêng của lần cập nhật tăng mạnh; chỉ có **chi phí bình quân khấu hao trên chuỗi thao tác** mới có thể hằng số.

### 7.2. Thu nhỏ cũng cần chính sách khấu hao

Nếu tăng khi tải quá cao và giảm khi quá thấp, với **khoảng trễ** giữa hai ngưỡng, thường phải thực hiện nhiều lần thêm/xóa mới đi từ trạng thái sau một lần rehash tới trạng thái kích hoạt lần rehash ngược lại. Điều đó giúp phân bổ chi phí thu nhỏ cho các thao tác đã xảy ra.

Ví dụ:

```text
GROW nếu n/m > 0,75      (có thể tăng khoảng x2)
SHRINK nếu n/m < 0,20    (có thể giảm khoảng /2)
```

Sau giảm từ `m=16` xuống `m'=8` với `n=3`, tải tăng từ `0,1875` lên `0,375` — vẫn cách xa ngưỡng `0,75`. Thêm hoặc xóa một phần tử sẽ không lập tức ép bảng quay lại `m=16`.

Chính sách chính xác cần kiểm tra các ngưỡng cùng tỉ lệ tăng/giảm để tránh hiện tượng *thrashing*. Ngoài ra, nhiều hệ thống ưu tiên tránh độ trễ của rehash nên có thể **không thu nhỏ tự động**, hoặc chỉ thu nhỏ khi được yêu cầu/bảo trì.

### 7.3. Tổng bộ nhớ trong lúc rehash

Trong cách tái xây vào bảng mới, có giai đoạn **cả bảng cũ và bảng mới cùng tồn tại**. Bộ nhớ đỉnh có thể cao hơn đáng kể mức bộ nhớ ở trạng thái ổn định. Điều này quan trọng khi dữ liệu lớn hoặc khi ứng dụng bị giới hạn bộ nhớ.

Một số hiện thực có kỹ thuật tái sử dụng nút, tái cấp phát hoặc **rehash tăng dần** (*incremental rehash*) để chia công việc qua nhiều thao tác. Tuy nhiên, các chiến lược ấy có bất biến phức tạp hơn: trong lúc di chuyển dần, việc tra cứu có thể phải biết khóa đang ở bảng cũ hay bảng mới. Không thể giả định mọi hash table đều hỗ trợ rehash tăng dần.

## 8. Rehash và bất biến đúng đắn

Hãy xem việc rehash như phép chuyển **biểu diễn vật lý** nhưng không đổi **trạng thái logic** của Map:

\[
M_{\mathrm{after}}=M_{\mathrm{before}}.
\]

Nếu bảng là Set thay vì Map, tập khóa cũng phải giữ nguyên.

### 8.1. Chứng minh đúng cho chaining

Giả sử trước rehash, mỗi khóa xuất hiện đúng một lần, giá trị gắn với nó đúng và phép `index(k,m)` nhất quán. Thuật toán:

1. Tạo bảng rỗng mới; không có khóa trùng.
2. Duyệt mỗi mục sống **đúng một lần**.
3. Đưa mục vào bucket `index(k,m')` mà không thay khóa/value.
4. Sau khi hết các bucket cũ, mọi mục sống đã được đặt trong bảng mới.

Vì mỗi mục chỉ được chuyển một lần, bảng mới chứa đúng tập các khóa cũ với đúng giá trị cũ. Vì mỗi mục nằm ở bucket mới xác định bởi hash hiện hành, tra cứu theo khóa sẽ đi tới đúng bucket rồi so equality và tìm được giá trị.

Điều kiện nền tảng: hàm hash và phép equality phải nhất quán, khóa không bị sửa làm thay đổi định vị trong lúc còn ở bảng, và việc duyệt bảng cũ không bỏ sót mục.

### 8.2. Đặc thù cần chứng minh thêm ở open addressing

Ngoài bảo toàn các mục, cần chứng minh rằng **quy tắc probe mới** sẽ tìm được mỗi khóa đã chèn. Muốn vậy phải dùng đúng thuật toán chèn của bảng mới; chỉ sao chép tọa độ ô là không đủ.

Các ô tombstone không được tính là phần tử logic. Chuyển chúng qua bảng mới không có ích và có thể khiến tình trạng dài probe tiếp diễn.

### 8.3. Không nhầm tái bố trí với thay đổi thứ tự

Hash table thường **không cung cấp thứ tự sắp xếp khóa**; rehash có thể thay thứ tự duyệt bucket và iterator. Với một Map có yêu cầu về thứ tự chèn riêng theo hợp đồng ngôn ngữ, như Python `dict`, thứ tự chèn được duy trì theo hợp đồng API dù cấu trúc nội bộ thay đổi. Không nên suy ra rằng mọi hash table sẽ duyệt theo thứ tự chèn.

## 9. Cập nhật, xóa và bài toán giảm dung lượng

### 9.1. Chèn khóa mới khác cập nhật value cũ

Với Map:

```text
put("A", 10): nếu A chưa có -> n tăng 1
put("A", 20): nếu A đã có -> n không đổi, value của A đổi
```

Vì `α=n/m` phụ thuộc **số khóa**, không phụ thuộc giá trị, cập nhật một value hiện có không cần tăng bảng chỉ vì `α`. Nhưng thao tác cũng có thể kích hoạt những cơ chế nội bộ khác của thư viện; đừng tự giả định toàn bộ chi tiết triển khai chỉ dựa vào ví dụ.

### 9.2. Xóa không nhất thiết giải phóng ngay dung lượng

Xóa `90%` khóa làm `n` giảm nhiều nhưng `m` có thể **giữ nguyên**:

- Để tránh tăng lại ngay khi dữ liệu quay trở lại.
- Vì thu nhỏ/rehash là công việc tốn kém, khó dự đoán độ trễ.
- Vì hợp đồng thư viện không cam kết tự động giảm bộ nhớ sau `erase`.

Vì vậy `size` nhỏ **không chứng minh** vùng bộ nhớ của hash table đã nhỏ. Nếu cần giảm bộ nhớ thật, phải tìm API hỗ trợ và quan sát các cam kết thích hợp; ngay cả khi số bucket giảm, bộ cấp phát còn có thể giữ vùng nhớ cho mục đích riêng.

### 9.3. Giảm dung lượng có thể làm va chạm tăng

Sau thu nhỏ, cùng số khóa được trải trên ít bucket/ô hơn. Với chaining, độ dài bucket trung bình có thể tăng; với open addressing, số bước probe có thể tăng. Mục tiêu thu nhỏ là **tiết kiệm bộ nhớ trong giới hạn hiệu năng chấp nhận được**, không phải làm tìm kiếm nhanh hơn bằng mọi giá.

Nếu ứng dụng có chu kỳ “nạp rất nhiều mục rồi xóa gần hết”, cần cân nhắc giữ dung lượng cao cho đợt nạp tiếp theo hay thu nhỏ để tiết kiệm RAM trong thời gian chờ.

## 10. C++: `reserve`, `rehash` và `max_load_factor`

Trong C++, `std::unordered_map` và `std::unordered_set` cung cấp các API liên quan đến số bucket và tải:

- `size()`: số phần tử đang có.
- `bucket_count()`: số bucket hiện tại.
- `load_factor()`: tải hiện tại, về ý nghĩa là `size()/bucket_count()`.
- `max_load_factor()`: ngưỡng tải tối đa được container dùng cho chính sách rehash.
- `reserve(count)`: yêu cầu chuẩn bị đủ bucket cho **ít nhất `count` phần tử** tại ngưỡng tải tối đa hiện hành; có thể gây rehash.
- `rehash(count)`: yêu cầu bố trí bucket theo số lượng ít nhất phù hợp với `count` và các ràng buộc tải; có thể gây rehash, không bảo đảm bucket count bằng đúng tham số.

### 10.1. Ví dụ

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<int, std::string> stock;
    stock.max_load_factor(0.75f);

    stock.reserve(100);  // Chuẩn bị chỗ cho ~100 mục theo ngưỡng tải.
    stock.emplace(10, "A");
    stock.emplace(15, "B");
    stock.emplace(20, "C");

    const auto old_buckets = stock.bucket_count();
    stock.rehash(old_buckets * 2); // Yêu cầu ít nhất số bucket lớn hơn.

    assert(stock.size() == 3);
    assert(stock.at(10) == "A");
    assert(stock.at(15) == "B");
    assert(stock.at(20) == "C");

    stock.erase(15);
    assert(stock.size() == 2);

    // Yêu cầu số bucket thấp hơn, không hứa kết quả chính xác.
    stock.rehash(2);
    assert(stock.at(10) == "A");
    assert(stock.at(20) == "C");
}
```

**Quan trọng:** `rehash(2)` là một **yêu cầu** và kết quả phải thỏa các ràng buộc của container, gồm tải tối đa; không nên viết `assert(stock.bucket_count()==2)`. Tương tự, xóa bằng `erase` tự nó không bảo đảm giảm bucket count.

Thay đổi `max_load_factor` không phải phép “chuyển tất cả mục ngay lập tức” theo nghĩa tự gọi rehash. Nếu muốn chuẩn bị dung lượng theo ngưỡng tải mới, cần dùng API như `reserve`/`rehash` theo hợp đồng.

### 10.2. Iterator, reference và pointer sau rehash

Đối với `std::unordered_map`:

- Rehash **làm mất hiệu lực các iterator** vào container.
- Tham chiếu và con trỏ đến các **phần tử còn tồn tại** vẫn hợp lệ sau rehash theo bảo đảm của container.
- Xóa một phần tử làm mất hiệu lực các tay nắm đến **chính phần tử bị xóa**.
- Thứ tự duyệt và vị trí bucket có thể thay đổi.

Ví dụ hợp lệ về ý tưởng:

```cpp
#include <cassert>
#include <unordered_map>

int main() {
    std::unordered_map<int, int> m{{1, 100}, {2, 200}};

    int& value_ref = m.at(1);
    auto old_it = m.find(1);

    m.rehash(m.bucket_count() * 2);

    // old_it không được dùng sau rehash.
    assert(value_ref == 100); // Tham chiếu tới phần tử còn sống hợp lệ.
    auto new_it = m.find(1);
    assert(new_it != m.end());
    assert(new_it->second == 100);
}
```

Đừng áp quy tắc này máy móc cho `std::vector` hoặc cho một hash table tự cài dùng cách di chuyển đối tượng khác. **Tính hợp lệ của tay nắm là hợp đồng của container**, không phải hệ quả chung của từ “rehash”.

## 11. Python `dict` và `set`: không có API reserve phổ quát

Python `dict` và `set` có cơ chế quản lý dung lượng nội bộ. Khi thêm nhiều khóa, cấu trúc có thể mở rộng; khi xóa, vùng lưu trữ có thể không thu nhỏ ngay. Python không cung cấp phương thức công khai tương đương `dict.reserve(n)` hoặc `set.rehash(n)` để bắt ép chính xác số bucket.

```python
stock = {"A": 10, "B": 20, "C": 30}
stock["D"] = 40
stock.pop("B")

assert stock == {"A": 10, "C": 30, "D": 40}
assert len(stock) == 3
```

Khi cấu trúc nội bộ tự thay đổi, phép `get`/`in` vẫn phải truy được giá trị đúng. Nhưng không nên suy ra chi tiết bucket count, mức RAM được trả lại hoặc ngưỡng tải từ `len(stock)`.

**Đừng nhầm rehash với việc gọi hàm `hash()` để kiểm tra tính bằng nhau.** Python dùng cả hash và equality; hash code trùng không đủ để coi khóa trùng. Một số loại khóa (ví dụ `list` mutable) không hashable và không thể làm khóa `dict` theo mặc định.

### 11.1. Chuỗi và seed băm

Một số kiểu khóa như chuỗi trong Python có thể nhận giá trị `hash()` khác nhau giữa những tiến trình do cơ chế ngẫu nhiên hóa seed. Đó không phải lý do để lưu mã băm thay vì **khóa gốc** khi xây chỉ mục bền vững.

Khi lưu dữ liệu qua lần khởi động lại hoặc truyền giữa các máy, cần lưu khóa và giá trị theo định dạng thích hợp; bảng băm trong bộ nhớ có thể tái xây từ dữ liệu đó. Không coi bucket index hoặc hash code của một tiến trình là định danh vĩnh viễn.

## 12. Mở rộng và thu nhỏ: đánh đổi theo tải công việc

| Mục tiêu | Lợi ích của tăng/giảm | Chi phí và rủi ro |
| --- | --- | --- |
| Tra cứu nhanh khi nhiều khóa | **Tăng** bucket thường giảm độ dài bucket/probe nếu băm đủ tốt | Tốn thêm RAM, một lần rehash có thể đắt |
| Giữ chỗ cho đợt nạp sắp tới | `reserve`/mở rộng trước có thể tránh nhiều lần rehash trong đợt nạp | Dự trữ quá mức làm tăng mức dùng bộ nhớ |
| Dữ liệu vừa xóa hàng loạt | **Giảm** bucket có thể thu hồi không gian và dọn tombstone | Có thể tăng va chạm và phải mở rộng lại nếu dữ liệu phục hồi |
| Độ trễ cập nhật phải ổn định | Tránh rehash thường xuyên hoặc phân bổ công việc qua nhiều thao tác | Cần thiết kế phức tạp hơn; chi phí nền tăng |
| Nhiều khóa đối kháng | Dùng hash/chiến lược chống va chạm thích hợp | Rehash chỉ thay `m` có thể **không cứu được** một hàm băm phân bố quá xấu |
| Cần duyệt có thứ tự khóa | Hash table không tự đáp ứng yêu cầu đó | Cân nhắc cây có thứ tự hoặc chỉ mục phụ |

### 12.1. Trường hợp nên mở rộng chủ động

Biết trước sẽ nạp 200.000 mục, nhưng bảng đang rất nhỏ: nếu có `reserve` hoặc tính được số bucket mong muốn, một lần chuẩn bị trước có thể giảm các lần rehash giữa quá trình nạp. Tuy nhiên, dự báo sai lên tới hàng triệu mục có thể gây lãng phí bộ nhớ đáng kể.

### 12.2. Trường hợp nên hoãn thu nhỏ

Một bộ nhớ cache có chu kỳ ngày đêm: ban đêm xóa 90% bản ghi, sáng hôm sau lại nạp số lượng tương tự. Nếu thu nhỏ mỗi đêm rồi mở rộng mỗi sáng, hai lần rehash có thể tốn công nhiều hơn lợi ích RAM trong khoảng thời gian ngắn. Chính sách giữ capacity hoặc co giãn theo lịch sử tải có thể thích hợp hơn.

### 12.3. Khác biệt với mảng động

Mảng động như `std::vector` tăng dung lượng để chứa phần tử **liên tiếp**; sau khi reallocate, các con trỏ/iterator tới phần tử có thể mất hiệu lực. Bảng băm tăng dung lượng để giữ **mật độ bucket/probe hợp lý**; việc tái bố trí còn phụ thuộc vào **hàm băm và xử lý va chạm**. Hai cấu trúc đều có phân tích khấu hao khi tăng hình học, nhưng **bất biến lưu trữ và điều kiện invalidation khác nhau**.

## 13. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ sửa biến `m` mà không chuyển mục | `get` dùng bucket mới nên có thể không tìm thấy khóa cũ | Phân phối lại mọi mục sống theo `m'` |
| Chép nguyên các ô của open addressing | Dãy probe thay đổi, khóa có thể không tìm lại được | Chèn lại theo probe của bảng mới |
| Chuyển cả tombstone khi rehash | Giữ ô không còn khóa, kéo dài probe không cần thiết | Chỉ chuyển OCCUPIED, bỏ DELETED |
| Gọi lại `put` bên trong rehash nhưng không quản lý `size` | Đếm đúp hoặc kích hoạt rehash lồng nhau | Dùng hàm chuyển mục nội bộ hoặc bảng mới tách biệt |
| Cập nhật value cũ mà tăng `size` | Sai hệ số tải và trùng khóa logic | Phân biệt cập nhật khóa cũ với thêm khóa mới |
| Thu nhỏ xuống ít ô hơn số khóa | Không đủ khả năng chứa, đặc biệt với open addressing | Kiểm tra tải dự kiến và số ô tối thiểu |
| Tăng và giảm ở cùng một ngưỡng | Thêm/xóa một mục gây co giãn qua lại | Dùng hai ngưỡng có khoảng trễ |
| Xóa một khóa rồi đòi bộ nhớ giảm tức thì | Hiểu sai hợp đồng của container và bộ cấp phát | Dùng API phù hợp nếu có, hoặc đo/thiết kế chính sách riêng |
| Nói “rehash `O(1)` vì thêm là `O(1)` khấu hao” | Nhầm chi phí một lần với chi phí bình quân chuỗi thao tác | Rehash có thể `O(n+m')`, khấu hao chỉ áp dụng cho chuỗi |
| Dùng iterator cũ sau `std::unordered_map::rehash` | Iterator đã mất hiệu lực | Tìm lại iterator bằng khóa |
| Tưởng mọi con trỏ/reference đều mất hiệu lực khi hash table rehash | Đánh giá sai hợp đồng từng container | Tra cứu bảo đảm riêng của container |
| Thay các trường định danh ảnh hưởng hash/equality | Khóa có thể nằm sai bucket ngay cả trước rehash | Dùng khóa ổn định, đổi khóa qua xóa/thêm |
| Giả định rehash loại bỏ mọi collision | Va chạm có thể vẫn còn hoặc do hash kém | Kiểm tra phân bố và chiến lược va chạm |
| Bỏ qua bộ nhớ đỉnh khi tái xây | Có thể thiếu RAM dù bảng mới nhỏ hơn | Dự toán tồn tại đồng thời bảng cũ/mới |
| Thực hiện rehash giữa nhiều luồng mà không đồng bộ | Quan sát trạng thái đang tái cấu trúc, hỏng bảng | Đồng bộ hoặc dùng container/thuật toán concurrent phù hợp |

## 14. Bài tập vận dụng

**Bài 1 — Tính bucket khi tăng.** Với `H(k)=k`, bốn khóa `10,15,20,4` và `m=5`, hãy tính các bucket trước và sau tăng lên `m'=11`. Vì sao chỉ đổi số bucket mà không chuyển mục sẽ làm tìm kiếm sai?

**Bài 2 — Giảm sau khi xóa.** Tiếp bài 1, xóa hai khóa `15` và `4`. Hệ số tải với `m=11` là bao nhiêu? Với ngưỡng thu nhỏ `0,20`, có nên cân nhắc giảm còn 5 bucket không? Hai khóa còn lại nằm ở đâu?

**Bài 3 — Chaining và open addressing.** Giải thích điểm giống và khác giữa quy trình rehash của một bảng chaining và một bảng linear probing. Đặc biệt, ô `DELETED` cần được xử lý thế nào?

**Bài 4 — Bất biến Map.** Hãy viết ít nhất bốn bất biến/hậu điều kiện phải đúng ngay sau rehash. Vì sao `size` không đổi ngay cả khi nhiều bản ghi đổi bucket?

**Bài 5 — Ngưỡng hai chiều.** Một bảng có `m=16`, `n=3`, ngưỡng tăng `0,75` và ngưỡng giảm `0,20`. Nếu thu nhỏ còn `8` bucket, tải trước/sau là bao nhiêu? Tại sao khoảng trễ giúp tránh rehash liên tục?

**Bài 6 — Chi phí khấu hao.** Giả sử bảng tăng dung lượng theo hệ số khoảng 2 khi đạt ngưỡng. Vì sao `N` lần chèn có thể có tổng chi phí chuyển mục `O(N)` dù một lần mở rộng phải chuyển `Θ(n)` mục?

**Bài 7 — C++ iterator.** Sau `std::unordered_map::rehash`, điều gì xảy ra với iterator đã lưu? Còn tham chiếu đến value của một mục vẫn đang tồn tại thì sao? Điều gì xảy ra nếu xóa chính mục ấy?

**Bài 8 — Chính sách cache.** Một hệ thống giữ khoảng 100.000 mục ban ngày, ban đêm chỉ còn 5.000 mục rồi sáng lại nạp 100.000. Hãy so sánh việc thu nhỏ ngay mỗi đêm với giữ dung lượng cho lần nạp tiếp theo.

**Bài 9 — Tìm lỗi mã giả.** Một hàm `rehash` tạo bảng mới rồi với mỗi khóa cũ gọi `self.put(key,value)` trong khi `self.size` vẫn bằng `n`. Nêu ít nhất hai lỗi có thể xảy ra và cách sửa.

**Bài 10 — Ca kiểm thử.** Hãy đề xuất bộ ca thử để xác nhận bảng tăng/giảm đúng với khóa va chạm, cập nhật khóa cũ, xóa không tồn tại, xóa hết và lặp nhiều đợt tăng–giảm.

<details>
<summary>Gợi ý đáp án</summary>

1. Với 5 bucket: `10→0`, `15→0`, `20→0`, `4→4`. Với 11 bucket: `10→10`, `15→4`, `20→9`, `4→4`. Truy vấn theo modulo 11 sẽ tìm sai bucket nếu dữ liệu vẫn nằm ở layout 5 bucket.
2. `n=2`, `m=11`, tải `2/11≈0,182<0,20`. Có thể giảm còn 5 bucket vì tải mới `2/5=0,4`; khóa `10` và `20` đều vào bucket `0`.
3. Cả hai phải xây bảng mới và đặt lại các mục hiện hữu theo `m'`. Chaining đặt vào bucket mới; linear probing phải đi lại dãy dò mới. Tombstone chỉ là dấu xóa, không chuyển sang bảng mới.
4. Tập khóa giữ nguyên; giá trị đi với khóa giữ nguyên; số khóa phân biệt không đổi; mỗi khóa nằm ở vị trí tìm thấy theo hash/probe mới; `get` trả đúng. `size` đếm các khóa logic chứ không phải bucket hay vị trí.
5. Trước giảm: `3/16=0,1875`. Sau giảm: `3/8=0,375`. Tải mới ở giữa hai ngưỡng nên thêm/xóa ít mục thường không lập tức đảo chiều tăng/giảm.
6. Những lần mở rộng nhân đôi phải chuyển số mục theo cấp số nhân `c+2c+4c+...=O(N)`. Phân bổ trên `N` lần chèn, chi phí mở rộng là `O(1)` khấu hao mỗi lần, dưới các giả định hash và tải phù hợp.
7. Iterator cũ mất hiệu lực sau rehash. Tham chiếu/con trỏ đến mục còn tồn tại vẫn hợp lệ theo `std::unordered_map`. Xóa mục ấy làm mất hiệu lực tay nắm đến chính mục.
8. Thu nhỏ tiết kiệm RAM ban đêm nhưng tốn công rehash và phải tăng lại sáng hôm sau; giữ dung lượng tốn RAM nhàn rỗi nhưng tránh hai lần tái xây. Chọn theo hạn mức RAM, độ dài chu kỳ, chi phí rehash và yêu cầu độ trễ.
9. Có thể đếm `size` lần thứ hai hoặc kích hoạt rehash lồng nhau do kiểm tra tải; cũng có thể đặt vào bảng cũ nếu chưa thay con trỏ bảng. Sửa bằng cách xây bảng riêng, chèn thẳng các mục sống theo bucket/probe mới rồi thay bảng; giữ nguyên `size`.
10. Ví dụ: bảng rỗng; chèn đến đúng ngưỡng; chèn thêm một mục để vượt ngưỡng; các khóa cùng bucket trước nhưng tách/sang bucket khác sau; cập nhật khóa có sẵn; xóa khóa vắng mặt; xóa xuống ngay ngưỡng thấp; xóa thêm để thu nhỏ; xóa hết; thêm lại để tăng; kiểm tra mọi `get` và `size` trước/sau các lần rehash. Với open addressing, thêm ca tombstone và dãy probe dài.

</details>

## 15. Ghi nhớ

**Băm lại khi tăng hoặc giảm dung lượng là thao tác tái xây vị trí lưu trữ, không phải thay đổi tập khóa–giá trị logic.** Khi `m` đổi, bucket hay dãy probe của một khóa có thể đổi; vì vậy phải đặt lại **mọi mục đang sống**, giữ nguyên `size`, khóa và value. Với open addressing, rehash còn là cơ hội loại bỏ tombstone.

**Tăng dung lượng** thường giúp hạn chế va chạm hoặc chuỗi probe khi dữ liệu lớn lên; **giảm dung lượng** tiết kiệm bộ nhớ khi bảng thưa nhưng có thể làm va chạm tăng. Cả hai đều cần ngưỡng và chính sách phù hợp để không co giãn liên tục. Một lần rehash có thể tốn `O(n+m')` hoặc hơn tùy mô hình, trong khi việc thêm khóa có thể đạt `O(1)` **khấu hao kỳ vọng** trên một chuỗi thao tác với giả định hash, tải và tăng trưởng phù hợp. Khi sử dụng container thư viện, hãy kiểm tra hợp đồng về `reserve`, `rehash`, iterator, tham chiếu và thu nhỏ tự động thay vì đoán từ tên thao tác.
