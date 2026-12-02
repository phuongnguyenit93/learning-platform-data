# Dấu mốc đã xóa và lý do không thể đơn giản đặt ô về rỗng

Trong **bảng băm** (*hash table*) dùng **địa chỉ mở** (*open addressing*), hai khóa khác nhau có thể va chạm và phải cùng đi qua một **chuỗi vị trí dò** (*probe sequence*). Khi xóa một khóa ở giữa chuỗi, liệu có thể chỉ đặt ô đó thành **EMPTY (rỗng)**?

Câu trả lời là **không, nếu thuật toán tìm kiếm đang coi EMPTY là dấu hiệu “khóa không tồn tại”**. Việc đặt ô về EMPTY có thể cắt đứt đường dò đến một khóa vẫn còn trong bảng. Để phân biệt **ô chưa từng được sử dụng trong chuỗi dò** với **ô từng chứa khóa nhưng đã xóa**, nhiều cài đặt sử dụng trạng thái thứ ba: **DELETED**, còn gọi là **tombstone** (*dấu mốc đã xóa*).

Bài học thuộc chương **Bảng băm** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xác định bất biến của chuỗi dò, chứng minh lỗi khi xóa sai, thiết kế ba phép **tìm – chèn – xóa**, phân tích chi phí thời gian/bộ nhớ và chính sách tái băm. Kiến thức này liên hệ tới mảng, mảng động, danh sách liên kết, stack, queue, set/map, cây, heap và đồ thị: mỗi cấu trúc có quy tắc duy trì trạng thái khác nhau, nên không thể mang nguyên cách xóa của cấu trúc này áp vào cấu trúc khác.

## 1. Bối cảnh: va chạm và địa chỉ mở

Bảng băm biến khóa thành vị trí ban đầu bằng **hàm băm**. Với bảng có **m ô**, mô hình đơn giản là:

\[
h(k)=\operatorname{hash}(k)\bmod m.
\]

Nếu hai khóa có cùng vị trí ban đầu, xảy ra **va chạm** (*collision*). Một hướng xử lý là **địa chỉ mở**: giữ các mục **ngay trong dãy ô của bảng**, lần lượt dò các vị trí khác cho đến khi tìm được khóa hoặc chỗ có thể đặt khóa.

Với **dò tuyến tính** (*linear probing*):

\[
p_j(k)=\bigl(h(k)+j\bigr)\bmod m,\qquad j=0,1,\ldots,m-1.
\]

Ví dụ m = 7, h(k) = k mod 7. Ba khóa 10, 17 và 24 cùng có h = 3:

~~~text
Chỉ mục:    0      1      2      3      4      5      6
          ┌──────┬──────┬──────┬──────┬──────┬──────┬──────┐
Ô:        │EMPTY │EMPTY │EMPTY │ 10   │ 17   │ 24   │EMPTY │
          └──────┴──────┴──────┴──────┴──────┴──────┴──────┘
                                ▲      ▲      ▲
Chuỗi dò của 24:                3  →   4  →   5
~~~

Để tìm **24**, chương trình kiểm tra vị trí 3, thấy khóa 10; sang 4, thấy 17; tới 5 mới gặp 24. Chính **quy tắc dò** làm cho khóa 24 được lưu ở 5 dù vị trí băm ban đầu là 3.

**Lưu ý:** đây là ví dụ dò tuyến tính. Dò bậc hai, băm kép hoặc những chiến lược địa chỉ mở khác dùng chuỗi vị trí khác, nhưng cùng cần bảo toàn khả năng **tìm lại khóa theo quy tắc đã dùng lúc chèn**.

## 2. Ba trạng thái của một ô: EMPTY, OCCUPIED, DELETED

Khi có thao tác xóa, biểu diễn một ô chỉ bằng “có khóa” hoặc “không có khóa” là chưa đủ cho cách dò có dừng sớm tại ô rỗng.

| Trạng thái | Ý nghĩa | Tìm kiếm gặp trạng thái này | Chèn gặp trạng thái này |
| --- | --- | --- | --- |
| **EMPTY** | Ô trống **chưa từng chứa mục trong chuỗi lịch sử từ lần khởi tạo/tái băm gần nhất** của mô hình tombstone | Có thể **kết luận khóa không có** và dừng tại đây | Có thể chèn vào ô này nếu chưa thấy khóa trùng trước đó |
| **OCCUPIED** | Ô đang chứa cặp **(key, value)** hợp lệ | So sánh khóa; nếu khác thì dò tiếp | Nếu cùng khóa thì cập nhật; nếu khác thì dò tiếp |
| **DELETED** | Ô đã từng được dùng, mục cũ đã bị xóa về mặt logic | **Không được dừng**: phải dò tiếp | Có thể ghi nhớ như vị trí tái sử dụng, nhưng cần xét khóa trùng phía sau |

Trong nhiều cài đặt, **DELETED** là một **mốc trạng thái**, không còn chứa phần tử hợp lệ. Nó phải được phân biệt với **khóa có giá trị None/null** hoặc **giá trị dữ liệu None/null** nếu API cho phép các giá trị đó.

~~~text
EMPTY      = chưa có mục nào từng đi qua vị trí này theo quy tắc lưu trữ
OCCUPIED   = hiện chứa mục còn tồn tại
DELETED    = đã có mục, mục đó không còn tồn tại,
             nhưng ta phải giữ dấu vết để quá trình dò không bị cắt
~~~

**Phân biệt “rỗng logic” và “EMPTY của thuật toán”:** cả EMPTY lẫn DELETED đều **không có phần tử còn sống**; tuy nhiên chỉ EMPTY mới được dùng làm **mốc kết thúc tìm kiếm** trong thiết kế đang xét.

## 3. Xóa sai: một ô EMPTY khiến tìm khóa còn sống thất bại

Quay lại bảng có 10, 17, 24 ở các vị trí 3, 4, 5:

~~~text
Trước khi xóa:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ 17 ][ 24 ][ E ]
                               └──────┬──────┘
                              chuỗi va chạm
~~~

Giả sử **xóa 17 bằng cách đặt ô 4 về EMPTY**:

~~~text
Sau khi xóa SAI:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ E ][ 24 ][ E ]

find(24):
    kiểm tra index 3 -> OCCUPIED(10), không trùng 24
    kiểm tra index 4 -> EMPTY
    DỪNG: "không có 24"       <-- SAI: 24 vẫn nằm ở index 5.
~~~

Lỗi xuất hiện vì thuật toán dò có quy tắc:

> **Khi gặp EMPTY, ta có thể dừng vì một khóa đang tồn tại không thể được chèn vượt qua ô EMPTY đó theo cùng quy tắc chèn và dò.**

Trước khi xóa, việc 24 nằm ở 5 là hợp lệ vì ô 4 đã bị chiếm bởi 17. Sau khi đánh dấu 4 là EMPTY, ta đã làm sai **điều kiện cho phép tìm kiếm dừng sớm**, dù 24 chưa hề bị xóa.

Giải pháp sử dụng dấu mốc:

~~~text
Sau khi xóa ĐÚNG với tombstone:

index:       0      1      2      3      4      5      6
           [ E ][ E ][ E ][ 10 ][ D ][ 24 ][ E ]
                                     ▲
                              DELETED, không phải EMPTY

find(24):
    3 -> OCCUPIED(10) => tiếp tục
    4 -> DELETED      => tiếp tục
    5 -> OCCUPIED(24) => TÌM THẤY
~~~

Đây là lý do cốt lõi của **tombstone**: **bảo toàn khả năng đi xuyên qua ô từng được sử dụng để tìm các mục nằm xa hơn trên cùng chuỗi dò**.

## 4. Bất biến tìm kiếm: không có EMPTY trước khóa còn sống

Gọi **P(k) = (p₀, p₁, …)** là chuỗi vị trí dò mà thuật toán dùng cho khóa k. Với một khóa k đang tồn tại ở vị trí pⱼ, bất biến thiết yếu là:

\[
\forall\, i<j:\quad state[p_i]\ne EMPTY.
\]

Nói cách khác: **không có ô EMPTY nằm trước vị trí lưu k trên đường dò của chính k**.

Những vị trí trước k có thể đang **OCCUPIED bởi khóa khác** hoặc **DELETED**, nhưng không được mang trạng thái khiến thuật toán tìm kiếm kết luận “đến đây là hết”.

### Vì sao điều kiện này đủ để tìm kiếm không bỏ sót?

Giả sử tìm k bằng cách:

1. Dò đúng chuỗi vị trí P(k).
2. Nếu gặp OCCUPIED cùng khóa thì trả kết quả.
3. Nếu gặp OCCUPIED khác khóa hoặc DELETED thì tiếp tục.
4. Nếu gặp EMPTY thì kết luận không tìm thấy.

Nếu k thật sự tồn tại tại pⱼ, theo bất biến mọi vị trí trước đó đều khác EMPTY. Do đó thuật toán **không thể dừng tại EMPTY trước khi tới pⱼ**. Khi tới pⱼ, nó nhận ra đúng khóa k.

### Xóa bằng tombstone giữ bất biến thế nào?

Khi thay một ô OCCUPIED bằng DELETED, ô đó **vẫn khác EMPTY**, nên không tạo ra một mốc dừng mới trên đường dò của bất kỳ khóa còn sống nào. Điều này khác hoàn toàn với việc thay bằng EMPTY.

**Giả định quan trọng:** tất cả các phép chèn, tìm và xóa phải dùng **cùng quy tắc hash/probe**, và khóa không bị thay đổi theo cách làm đổi hash/equality sau khi được lưu.

## 5. Thuật toán tìm kiếm: EMPTY thì dừng, DELETED thì đi tiếp

Mã giả tìm khóa k với khả năng gặp tombstone:

~~~text
find(k):
    for mỗi vị trí p trong chuỗi dò P(k), tối đa m lượt:
        if slot[p] == EMPTY:
            return NOT_FOUND

        if slot[p] == DELETED:
            continue

        # OCCUPIED:
        if slot[p].key == k:
            return slot[p].value

    return NOT_FOUND
~~~

**Vì sao phải giới hạn số bước dò?** Một bảng có thể không còn ô EMPTY nào, ví dụ mọi ô đều OCCUPIED hoặc DELETED. Khi đó thuật toán không có EMPTY để dừng; nếu chỉ viết vòng lặp vô hạn “đi cho đến khi thấy EMPTY” thì phép tìm khóa vắng mặt có thể **treo mãi mãi**.

Với dò tuyến tính và m ô, duyệt tối đa m vị trí là đủ để kiểm tra từng ô đúng một lần. Với một chiến lược dò khác, cần xét **độ dài và tính bao phủ của chuỗi dò**; không phải mọi công thức dò đều đi qua đủ m ô nếu tham số không phù hợp.

### Tìm khóa không có trong bảng

Giả sử xóa 17 và còn bảng:

~~~text
[ E ][ E ][ E ][ 10 ][ D ][ 24 ][ E ]
~~~

Tìm khóa **31** (cũng băm về 3):

~~~text
3: OCCUPIED(10) -> tiếp tục
4: DELETED      -> tiếp tục
5: OCCUPIED(24) -> tiếp tục
6: EMPTY        -> kết luận 31 không tồn tại
~~~

DELETED giúp bảo toàn tính đúng đắn, nhưng cũng khiến tìm kiếm thất bại phải dò thêm. Nếu tombstone tích tụ nhiều, chi phí của những lượt tìm khóa không tồn tại có thể tăng đáng kể.

## 6. Xóa đúng: thay OCCUPIED bằng DELETED

Quy trình xóa khóa k:

1. **Tìm k** theo chuỗi dò đúng.
2. Nếu không tìm thấy, trả kết quả theo hợp đồng API: báo lỗi hoặc trả False.
3. Nếu tìm thấy ở vị trí p, **loại bỏ cặp (key, value) còn sống** và đặt **state[p] = DELETED**.
4. Giảm **số mục còn sống (live size)** một đơn vị; tăng số tombstone.
5. Cân nhắc tái băm nếu tombstone đã tích tụ vượt chính sách.

~~~text
delete(17):

index 3: OCCUPIED(10)
index 4: OCCUPIED(17) -> thay bằng DELETED
index 5: OCCUPIED(24) -> giữ nguyên

live = live - 1
tombstones = tombstones + 1
~~~

**Không nhất thiết phải giữ giá trị đã xóa bên trong tombstone.** Một triển khai tốt có thể chỉ lưu trạng thái DELETED, còn tham chiếu tới **khóa và giá trị cũ** được xóa khỏi ô. Điều này giúp không giữ đối tượng đã bị loại khỏi map một cách ngoài ý muốn. Bản thân metadata DELETED là thứ cần giữ cho thuật toán, không phải payload cũ.

Lưu ý, **xóa mục hiện có** tốn thời gian **tìm vị trí** trước. Đặt trạng thái DELETED tại vị trí đã biết là O(1), nhưng tìm vị trí có thể phải dò nhiều ô.

## 7. Chèn khóa mới: tái sử dụng tombstone nhưng phải chống trùng khóa

Tombstone tạo ra một chỗ có thể sử dụng lại. Tuy nhiên, **gặp DELETED không đồng nghĩa được chèn ngay và dừng** nếu map yêu cầu **mỗi khóa có đúng một mục**.

Ví dụ vẫn ở bảng:

~~~text
index:       3      4      5      6
           [ 10 ][ D ][ 24 ][ E ]
~~~

Nếu gọi **put(24, "mới")** và thuật toán chèn **ngay vào ô 4 vừa thấy DELETED**, bảng sẽ chứa **hai mục có khóa 24**:

~~~text
SAI:       [ 10 ][ 24 mới ][ 24 cũ ][ E ]
~~~

Sau đó find(24), delete(24) hoặc tính số khóa trong map sẽ có hành vi không nhất quán. Vì thế thuật toán chèn cần:

1. Ghi nhớ **vị trí DELETED đầu tiên** trên đường dò.
2. **Tiếp tục dò** để chắc chắn khóa chưa tồn tại ở phía sau.
3. Nếu tìm thấy khóa trùng, **cập nhật tại chỗ**, không tạo thêm mục mới.
4. Nếu gặp EMPTY mà chưa thấy khóa trùng, chèn vào **tombstone đầu tiên** đã ghi nhớ, hoặc vào EMPTY nếu chưa có tombstone.
5. Nếu đã dò hết chuỗi hợp lệ mà không thấy EMPTY, vẫn có thể chèn vào tombstone đã ghi nhớ; nếu không có chỗ dùng được thì bảng đầy theo chiến lược hiện tại.

Mã giả:

~~~text
put(k, v):
    first_deleted = NONE

    for p trong chuỗi dò P(k), giới hạn m vị trí:
        if slot[p] == OCCUPIED:
            if slot[p].key == k:
                slot[p].value = v   # Cập nhật, không tăng số khóa.
                return UPDATED

        else if slot[p] == DELETED:
            if first_deleted == NONE:
                first_deleted = p

        else:  # EMPTY
            target = first_deleted nếu có, ngược lại p
            slot[target] = OCCUPIED(k, v)
            return INSERTED

    if first_deleted != NONE:
        slot[first_deleted] = OCCUPIED(k, v)
        return INSERTED

    return TABLE_FULL
~~~

**Tại sao được dừng khi gặp EMPTY ở phép chèn?** Với bất biến đang xét, nếu khóa k đã tồn tại **sau** một EMPTY trên cùng đường dò thì bất biến tìm kiếm đã bị phá. Do đó khi gặp EMPTY, ta biết không có khóa k còn sống xa hơn, nên có thể chọn ô DELETED đã gặp trước đó để tái sử dụng.

## 8. Bốn tình huống chèn cần phân biệt

### 8.1. Không có tombstone và gặp EMPTY

~~~text
Trước: [10][17][ E ][ E ]   (cùng hash ban đầu)
put(24):
Sau:   [10][17][24 ][ E ]
~~~

Chèn vào EMPTY đầu tiên, tăng **live** thêm 1; số tombstone không đổi.

### 8.2. Có tombstone và chèn một khóa chưa tồn tại

~~~text
Trước: [10][ D ][24 ][ E ]
put(31):
Sau:   [10][31 ][24 ][ E ]
~~~

Phải dò qua 24 để chắc chắn 31 chưa có. Sau đó tái sử dụng D, nên **live tăng 1, tombstones giảm 1**.

### 8.3. Có tombstone nhưng khóa đã tồn tại phía sau

~~~text
Trước: [10][ D ][24:cũ][ E ]
put(24, mới):
Sau:   [10][ D ][24:mới][ E ]
~~~

Không tăng live, không giảm tombstones. Đây là trường hợp bắt lỗi **chèn ngay vào tombstone**.

### 8.4. Không còn EMPTY

~~~text
Trước: [D][20][D][13][D]

put(k) phải dò hữu hạn:
- Nếu k đã có, cập nhật.
- Nếu chưa có, tái sử dụng một D hợp lệ.
- Nếu mọi ô đều OCCUPIED bởi khóa khác, báo đầy hoặc resize.
~~~

Một bảng có nhiều DELETED vẫn có **chỗ lưu vật lý** cho mục mới, nhưng **chi phí dò** có thể rất cao vì không còn EMPTY làm mốc dừng sớm.

## 9. Cài đặt minh họa: hash map dò tuyến tính với tombstone

Để nhìn rõ quy tắc, ví dụ Python dưới đây dùng **mảng cố định dung lượng** và hai đối tượng marker riêng biệt. Mỗi ô là một trong ba dạng:

- **_EMPTY**: chưa dùng.
- **_DELETED**: từng dùng, đã xóa.
- **(key, value)**: mục còn sống.

**Không dùng None làm marker**, bởi khóa hoặc giá trị dữ liệu có thể hợp lệ bằng None.

~~~python
_EMPTY = object()
_DELETED = object()


class TombstoneHashMap:
    """Hash map địa chỉ mở, dò tuyến tính, không tự resize.

    Lớp được dùng để quan sát rõ EMPTY và DELETED.
    """

    def __init__(self, capacity=7):
        if capacity <= 0:
            raise ValueError("capacity phải dương")
        self._slots = [_EMPTY] * capacity
        self._live = 0
        self._deleted = 0

    def __len__(self):
        return self._live

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def tombstones(self):
        return self._deleted

    def _probe_indices(self, key):
        m = self.capacity
        start = hash(key) % m
        for step in range(m):
            yield (start + step) % m

    def _find_index(self, key):
        for index in self._probe_indices(key):
            slot = self._slots[index]
            if slot is _EMPTY:
                return None
            if slot is _DELETED:
                continue
            stored_key, _ = slot
            if stored_key == key:
                return index
        return None

    def contains(self, key):
        return self._find_index(key) is not None

    def get(self, key, default=None):
        index = self._find_index(key)
        if index is None:
            return default
        return self._slots[index][1]

    def put(self, key, value):
        first_deleted = None

        for index in self._probe_indices(key):
            slot = self._slots[index]

            if slot is _DELETED:
                if first_deleted is None:
                    first_deleted = index
                continue

            if slot is _EMPTY:
                target = (
                    first_deleted if first_deleted is not None
                    else index
                )
                self._slots[target] = (key, value)
                self._live += 1
                if first_deleted is not None:
                    self._deleted -= 1
                return

            stored_key, _ = slot
            if stored_key == key:
                # Khóa đã tồn tại: chỉ thay giá trị.
                self._slots[index] = (key, value)
                return

        # Dò đủ capacity ô mà không gặp EMPTY.
        if first_deleted is not None:
            self._slots[first_deleted] = (key, value)
            self._live += 1
            self._deleted -= 1
            return

        raise OverflowError("Bảng đầy: cần tăng dung lượng hoặc tái băm")

    def delete(self, key):
        index = self._find_index(key)
        if index is None:
            raise KeyError(key)
        self._slots[index] = _DELETED
        self._live -= 1
        self._deleted += 1

    def debug_states(self):
        result = []
        for slot in self._slots:
            if slot is _EMPTY:
                result.append("EMPTY")
            elif slot is _DELETED:
                result.append("DELETED")
            else:
                result.append("OCCUPIED")
        return result


table = TombstoneHashMap(capacity=7)
table.put(10, "mười")
table.put(17, "mười bảy")
table.put(24, "hai mươi bốn")
assert table.get(24) == "hai mươi bốn"
assert table.debug_states()[3:6] == [
    "OCCUPIED", "OCCUPIED", "OCCUPIED"
]

table.delete(17)
assert table.debug_states()[4] == "DELETED"
assert table.contains(24)     # Vẫn đi xuyên qua vị trí 4.
assert not table.contains(17)
assert table.tombstones == 1

table.put(24, "cập nhật")
assert len(table) == 2        # Không tạo khóa 24 lần thứ hai.
assert table.tombstones == 1
assert table.get(24) == "cập nhật"

table.put(31, "ba mươi mốt")
assert table.debug_states()[4] == "OCCUPIED"
assert table.tombstones == 0
assert len(table) == 3
~~~

**Mục đích của ví dụ:** cho phép quan sát ba trạng thái và cơ chế dò. Lớp này **không tự tăng dung lượng**, không tối ưu cho dữ liệu sản xuất và không bảo đảm an toàn khi các luồng cùng sửa. Phần tiếp theo sẽ giải thích vì sao cài đặt thực tế cần thêm chính sách **resize/rehash**.

### Thử khi khóa hoặc giá trị là None

~~~python
another = TombstoneHashMap()
another.put(None, None)

assert another.contains(None)
assert another.get(None) is None
assert len(another) == 1

another.delete(None)
assert not another.contains(None)
assert len(another) == 0
~~~

Không thể dùng phép kiểm tra **get(key) is None** để suy ra khóa không tồn tại, vì giá trị **None** có thể là dữ liệu hợp lệ. Cần **contains**, **sentinel riêng** hoặc kiểu kết quả phân biệt có/không.

## 10. Tình huống đặc biệt: toàn bộ ô đều DELETED

Giả sử capacity = 3, lần lượt chèn các khóa 0, 1, 2 rồi xóa hết:

~~~text
Ban đầu:            [E][E][E]      live=0, deleted=0
Sau chèn 0,1,2:    [0][1][2]      live=3, deleted=0
Sau xóa 0,1,2:     [D][D][D]      live=0, deleted=3
~~~

Bảng **rỗng về mặt logic** vì không còn khóa nào, nhưng **không có ô EMPTY**. Phép tìm một khóa vắng mặt phải kết thúc sau khi đã dò tối đa 3 vị trí; phép chèn phải có khả năng **tái sử dụng DELETED ngay cả khi không thấy EMPTY**.

~~~python
small = TombstoneHashMap(capacity=3)
for key in [0, 1, 2]:
    small.put(key, str(key))

for key in [0, 1, 2]:
    small.delete(key)

assert len(small) == 0
assert small.tombstones == 3
assert small.debug_states() == ["DELETED", "DELETED", "DELETED"]

assert not small.contains(99)   # Kết thúc hữu hạn.
small.put(3, "three")            # Dùng một tombstone.
assert small.get(3) == "three"
assert len(small) == 1
assert small.tombstones == 2
~~~

**Sai lầm phổ biến:** viết một vòng lặp chèn chỉ chấp nhận vị trí EMPTY, hoặc vòng lặp tìm khóa chỉ dừng khi gặp EMPTY. Cả hai có thể sai hoặc không kết thúc khi bảng chứa toàn DELETED.

## 11. Độ phức tạp: sống, đã xóa và ô từng sử dụng

Đặt:

- **m**: tổng số ô của bảng.
- **n**: số mục **OCCUPIED** còn sống.
- **t**: số ô **DELETED**.
- **e**: số ô **EMPTY**.

Bất biến đếm trạng thái:

\[
m=n+t+e,\qquad 0\le n+t\le m.
\]

Ta có thể định nghĩa hai tỷ lệ:

\[
\alpha_{\mathrm{live}}=\frac{n}{m},\qquad
\alpha_{\mathrm{used}}=\frac{n+t}{m}.
\]

**Live load factor** nói bao nhiêu ô đang chứa dữ liệu hợp lệ. **Used/effective load factor** nói bao nhiêu ô **không còn là EMPTY**, kể cả tombstone. Với chiến lược dò dừng tại EMPTY, tỷ lệ thứ hai có ý nghĩa lớn đối với chi phí **tìm khóa không tồn tại**.

Ví dụ:

~~~text
capacity = 10
OCCUPIED = 3
DELETED  = 6
EMPTY    = 1

alpha_live = 3/10 = 0,30
alpha_used = 9/10 = 0,90
~~~

Nhìn riêng **0,30** có thể tưởng bảng rất thoáng; thực tế việc tìm nhiều khóa không tồn tại vẫn có thể phải đi qua nhiều tombstone trước khi gặp EMPTY. **Tombstone tích tụ khiến bảng chậm đi dù số khóa còn sống rất nhỏ**.

Trong mô hình hash phân bố tốt, hệ số tải được giữ phù hợp và chính sách tái sử dụng/tái băm hợp lý, tìm/chèn/xóa có thể đạt **O(1) kỳ vọng**. Tuy nhiên **trường hợp xấu là O(m) cho một lần dò**, chẳng hạn khóa va chạm nặng hoặc bàn chứa quá nhiều vị trí không EMPTY.

| Thao tác | Công việc thực tế | Chi phí lý tưởng thường nhắm tới | Trường hợp xấu |
| --- | --- | --- | --- |
| Tìm có/không | Dò cho đến khóa hoặc EMPTY/hết chuỗi | O(1) kỳ vọng | O(m) |
| Chèn/cập nhật | Dò, tránh khóa trùng, chọn EMPTY/DELETED | O(1) kỳ vọng | O(m) |
| Xóa theo khóa | Tìm rồi đánh dấu DELETED | O(1) kỳ vọng | O(m) |
| Đánh dấu ô khi **đã biết chỉ mục** | Đổi OCCUPIED thành DELETED | O(1) | O(1) |
| Tái băm toàn bảng | Quét m ô và chèn lại n mục sống | O(m+n) kỳ vọng, cộng chi phí cấp bảng mới | Tùy chiến lược băm và xử lý va chạm |

Big-O theo m không kể chi phí băm hoặc so sánh một khóa phức tạp. Nếu khóa là chuỗi dài L, một phép hash/so sánh có thể phát sinh công việc liên quan L; cần xét mô hình chi phí cụ thể.

## 12. Tại sao phải tái băm để dọn tombstone?

**Tái băm (rehash)** tạo một bảng mới với các ô ban đầu EMPTY, rồi **chỉ chèn lại những mục OCCUPIED đang còn sống**. Tombstone **không được sao chép** sang bảng mới:

~~~text
Bảng cũ:
    [D][10][D][24][E][D][31]   live=3, tombstones=3

Tạo bảng mới:
    [E][E][E][E][E][E][E]       live=0, tombstones=0

Chèn lại đúng ba cặp (key, value) còn sống:
    [ ... 10 ... 24 ... 31 ... ]  tombstones=0
~~~

Vì vị trí lưu phụ thuộc **hash(key) mod capacity** và chuỗi dò, khi **capacity thay đổi**, không thể giữ nguyên mọi chỉ mục cũ; các mục còn sống phải được **đặt lại theo quy tắc của bảng mới**. Ngay cả khi giữ capacity cũ để chỉ dọn tombstone, việc chèn lại cũng khôi phục những đường dò không bị rải rác bởi dấu DELETED.

Một chính sách minh họa:

- **Tăng dung lượng** khi tỷ lệ ô đã dùng \((n+t)/m\) vượt ngưỡng, chẳng hạn 0,70–0,80 tùy cài đặt.
- **Rehash cùng capacity** nếu n còn thấp nhưng t lớn, nhằm loại tombstone mà không cần tăng bộ nhớ lâu dài.
- **Thu hẹp** khi n thấp kéo dài và chính sách bộ nhớ cho phép, tránh co/nở liên tục khi kích thước dao động quanh một ngưỡng.

Các ngưỡng trên là **ví dụ thiết kế**, không phải hằng số bắt buộc hay cấu hình mặc định của mọi thư viện.

### Pseudocode rehash

~~~text
rehash(new_capacity):
    old_slots = slots
    slots = array(new_capacity, EMPTY)
    live = 0
    tombstones = 0

    for old_slot in old_slots:
        if old_slot == OCCUPIED:
            insert_without_recursive_rehash(
                old_slot.key, old_slot.value
            )

    assert live == số mục còn sống trước rehash
    assert tombstones == 0
~~~

**Bộ nhớ:** trong lúc tái băm, bảng cũ và mới có thể cùng tồn tại, nên cần bộ nhớ tạm theo kích thước vùng chứa. Việc đặt lại toàn bộ m ô và phân phối n mục là công việc tuyến tính theo vùng phải xử lý, không phải O(1).

**Không nên rehash toàn bộ ngay sau mỗi lần xóa:** một lần xóa sẽ biến thành O(m), làm mất lợi ích của tombstone. Thông thường cần cân bằng giữa **trì hoãn dọn mốc** và **chi phí dò tăng dần**.

## 13. Không phải mọi bảng băm đều cần tombstone

Tombstone thường gắn với **địa chỉ mở**, nơi phần tử có thể bị đẩy đi xa hơn vị trí băm đầu và tìm kiếm dựa vào **chuỗi dò qua các ô**. Trong **băm nối chuỗi** (*separate chaining*), mỗi bucket lưu một tập các mục, ví dụ bằng danh sách liên kết:

~~~text
Địa chỉ mở:

bucket 3 --> [10][17][24][E]   (các ô trên cùng mảng)
                      ▲
             Xóa ở giữa cần bảo toàn đường dò.

Nối chuỗi:

bucket 3 --> 10 -> 17 -> 24 -> null
                    ▲
             Xóa 17 bằng cách nối 10 trực tiếp đến 24.
~~~

Với chaining, xóa một nút đã tìm thấy thường là **thay đổi liên kết trong chuỗi**. Không cần đặt một trạng thái DELETED trong **mảng bucket** chỉ để cho phép tìm mục phía sau, vì tìm kiếm đi theo **next** của các nút còn tồn tại. Mô hình liên kết giữ đường đi tới 24 sau khi gỡ nút 17.

Tuy nhiên, phải giữ đúng bất biến của **danh sách liên kết**: cập nhật head, tail hoặc các liên kết nếu cần. Xóa một nút khỏi chaining không được biến bucket thành null nếu vẫn còn nút khác trong chuỗi.

### Có cách xóa trong địa chỉ mở mà không giữ tombstone không?

**Có**, nhưng đó phải là một **thuật toán xóa có phục hồi đường dò**, không phải đặt EMPTY một cách tùy tiện.

Với **dò tuyến tính**, một số cài đặt dùng **backward-shift deletion**: sau khi xóa, xét các mục phía sau trong cụm va chạm, di chuyển những mục thích hợp về phía ô trống để bảo đảm chúng vẫn tìm được từ vị trí hash ban đầu. Việc quyết định mục nào được dời phụ thuộc **vị trí băm gốc và khoảng cách dò**, đặc biệt khi cụm chạy vòng qua cuối buffer. Không phải cứ dịch mọi ô bên phải sang trái một vị trí là luôn đúng.

~~~text
Trước: [10][17][24][E], cả ba cùng hash về vị trí 3
Xóa 17:
       [10][H ][24][E]
       [10][24][E ][E]   (có thể dời 24 về ô 4 trong ví dụ này)

Lúc này find(24) kiểm tra 3 rồi 4, nên vẫn đúng.
~~~

Một số biến thể như **Robin Hood hashing** có quy tắc khoảng cách dò đặc biệt và chiến lược xóa/di chuyển riêng. Không thể áp dụng thuật toán lùi cụm đơn giản của một kiểu dò cho mọi kiểu băm địa chỉ mở.

**So sánh đánh đổi:** tombstone cho phép **đánh dấu xóa nhanh sau khi tìm thấy ô**, nhưng cần quản lý mốc và rehash; dời các mục sau khi xóa có thể loại mốc ngay, nhưng phải tốn công sửa cụm và chứng minh giữ bất biến dò.

## 14. Dò tuyến tính, bậc hai và băm kép: quy tắc nào phải giữ?

Tombstone không chỉ xuất hiện trong dò tuyến tính. Với bất kỳ chiến lược **open addressing** dùng EMPTY làm mốc dừng, thuật toán phải dùng **cùng chuỗi dò cho cả chèn, tìm và xóa**.

### Dò tuyến tính

\[
p_j(k)=(h(k)+j)\bmod m.
\]

Mọi ô liên tiếp theo vòng modulo có thể được thăm; nếu xét đủ **m** bước sẽ thăm đủ **m vị trí**. Ưu điểm là đơn giản và có tính cục bộ bộ nhớ; nhược điểm là dễ hình thành **cụm liên tục (primary clustering)**.

### Dò bậc hai

Một dạng tổng quát:

\[
p_j(k)=\bigl(h(k)+c_1j+c_2j^2\bigr)\bmod m.
\]

Chuỗi dò có thể giúp giảm một số kiểu cụm, nhưng **không phải mọi lựa chọn hệ số và m đều bảo đảm ghé đủ m ô khác nhau**. Khi thiết kế, cần kiểm tra quy tắc và ngưỡng tải để tránh tình huống còn ô EMPTY ở nơi khác nhưng chuỗi dò của một khóa lại không có vị trí dùng được.

### Băm kép

Một dạng:

\[
p_j(k)=\bigl(h_1(k)+j\cdot h_2(k)\bigr)\bmod m.
\]

Để đi qua đủ các vị trí khi cần, **bước nhảy h₂(k)** thường phải **nguyên tố cùng nhau với m** và khác 0 modulo m. Nếu bước nhảy chỉ đi qua một tập con các ô, dò có thể lặp một số vị trí và bỏ sót chỗ trống.

Trong mọi biến thể:

- **DELETED** không kết thúc tìm kiếm.
- **EMPTY** chỉ kết thúc tìm kiếm khi bất biến chèn bảo đảm khóa không thể tồn tại phía sau EMPTY trên cùng chuỗi dò.
- **Chèn qua tombstone** phải kiểm tra khóa trùng tiếp theo.
- **Số lượt dò** phải bị chặn theo số vị trí hữu hạn trong chuỗi hợp lệ.

**Không tùy tiện đổi chiến lược dò chỉ cho một phép toán.** Nếu put dùng băm kép nhưng find lại dùng dò tuyến tính, hai bên có thể không tìm thấy nhau dù trạng thái ô được ghi đúng.

## 15. Xóa logic, dọn tham chiếu và quản lý bộ nhớ

Tại ô chứa mục (key, value), có hai tầng trạng thái khác nhau:

1. **Mục có thuộc map logic không?** Sau delete, câu trả lời phải là **không**.
2. **Bảng còn giữ tham chiếu đến key/value cũ không?** Nếu không cần, câu trả lời nên là **không**.

Tombstone chỉ cần **metadata cho thuật toán dò**. Trong mã mẫu, lệnh:

~~~python
self._slots[index] = _DELETED
~~~

đã thay thế cả tuple (key, value) bằng một marker duy nhất; slot không còn giữ trực tiếp hai đối tượng cũ. Nếu người gọi hoặc một container khác còn tham chiếu tới chúng, chúng vẫn sống theo cơ chế quản lý bộ nhớ của ngôn ngữ. **Xóa khỏi map không có nghĩa buộc hủy đối tượng ngay lập tức**.

Một cài đặt khác có thể dùng ba mảng song song:

~~~text
states: [EMPTY, OCCUPIED, DELETED, ...]
keys:   [null,  key42,  null,   ...]
values: [null,  obj42,  null,   ...]
~~~

Khi đánh dấu DELETED, nên **dọn trường key/value của ô tương ứng** nếu các trường đó giữ tham chiếu mạnh và việc dọn không ảnh hưởng hợp đồng iterator hay cơ chế di chuyển của triển khai.

Đừng để một tombstone giữ lại đối tượng lớn chỉ vì đã cập nhật **state = DELETED**. Khi đó **bảng không còn trả đối tượng qua API**, nhưng vùng chứa có thể vẫn giữ đối tượng không cần thiết, gây **retention bộ nhớ**.

### Tránh nhầm sentinel với dữ liệu hợp lệ

Nếu dùng **None** làm dấu EMPTY, một mục có **key=None** có thể bị hiểu nhầm là ô chưa sử dụng. Cách an toàn cho mô hình tổng quát là:

- Marker **_EMPTY** và **_DELETED** là hai đối tượng riêng với mọi khóa hợp lệ.
- Hoặc lưu **state** ở một vùng riêng, còn key/value chỉ có ý nghĩa khi state = OCCUPIED.

**Không dùng value=None để biểu diễn xóa khóa** nếu map cho phép người dùng lưu giá trị None. Đặc tả tồn tại/không tồn tại phải dựa trên **trạng thái hoặc khóa**, không dựa vào giá trị trả về có thể trùng dữ liệu hợp lệ.

## 16. Tại sao tombstone tích tụ gây giảm hiệu năng?

Tombstone tăng sau mỗi lần xóa và giảm khi được chèn đè hoặc rehash. Với nhiều chuỗi **chèn → xóa → chèn → xóa**, số tombstone có thể tăng mạnh dù số phần tử còn sống gần như không đổi.

Giả sử một ứng dụng lưu các phiên làm việc đang hoạt động:

~~~text
Tại một thời điểm:
    live sessions    = 1.000
    table capacity   = 8.192
    deleted markers  = 5.000
    EMPTY slots      = 2.192

alpha_live = 1.000 / 8.192 ≈ 0,122
alpha_used = 6.000 / 8.192 ≈ 0,732
~~~

Nếu chỉ theo dõi **live** thì có vẻ còn rất nhiều chỗ. Nhưng các phép tìm thất bại phải dò xuyên qua DELETED thay vì dừng tại những vị trí đó; chuỗi dò có thể dài hơn đáng kể.

Một chính sách kiểm soát có thể theo dõi:

- **n**: số mục còn sống.
- **t**: số tombstone.
- **n + t**: số ô không còn EMPTY.
- **Số bước dò trung bình / phần trăm truy vấn thất bại** trong tải thực tế.
- **Chi phí cấp phát, thời gian tạm dừng** do rehash.

Sau đó quyết định **rehash cùng dung lượng** khi t lớn so với n, hoặc **tăng dung lượng** nếu cả n + t đã quá cao. Khi kích thước giảm lâu dài, có thể cân nhắc thu hẹp sau một ngưỡng thấp, tránh dao động co/nở liên tục.

### Một chính sách minh họa, không phải công thức bắt buộc

~~~text
Trước khi chèn:
    nếu (live + deleted) / capacity > 0.75:
        nếu live / capacity < 0.40:
            rehash cùng capacity   # dọn tombstone
        ngược lại:
            rehash capacity lớn hơn

Khi đã tạo bảng mới:
    live = số mục hiện có
    deleted = 0
~~~

Trong thực tế, **điều kiện kiểm tra trước/sau khi chèn**, số vị trí EMPTY luôn còn, cách tránh rehash lặp và ngưỡng khi capacity nhỏ cần được thiết kế chi tiết. Bảng có thể **tái sử dụng tombstone ngay trong lượt chèn**, nhưng điều đó không thay thế việc quản lý tổng chi phí dò.

## 17. Kiểm thử trường hợp biên theo bất biến

Bảng băm có thể hoạt động tốt khi chỉ chèn nhưng sai ngay sau lần xóa đầu tiên. Bài kiểm thử cần kiểm tra **chuỗi thao tác**, không chỉ từng hàm độc lập.

### Chuỗi A: xóa giữa cụm va chạm

~~~text
put(10), put(17), put(24)      (m = 7, cùng vị trí băm 3)
delete(17)
assert contains(24) == true   # Không được dừng ở ô 4.
assert contains(17) == false
~~~

### Chuỗi B: chèn trùng khóa sau tombstone

~~~text
put(10), put(17), put(24)
delete(17)
put(24, new_value)

Kỳ vọng:
    chỉ có một khóa 24
    giá trị khóa 24 được cập nhật
    số mục live không tăng
    tombstone tại ô của 17 vẫn có thể còn
~~~

### Chuỗi C: tái sử dụng mốc

~~~text
put(10), put(17), put(24)
delete(17)
put(31)

Kỳ vọng:
    31 có thể chiếm lại ô DELETED ở vị trí 4
    10 và 24 vẫn tìm được
    live tăng 1, tombstone giảm 1
~~~

### Chuỗi D: không có EMPTY

~~~text
Chèn đầy m ô, rồi xóa mọi khóa.
Bảng chỉ còn toàn DELETED.

find(missing) phải kết thúc sau tối đa m lượt dò.
put(new) phải dùng tombstone hoặc thực hiện rehash,
không được vòng lặp vô hạn.
~~~

### Chuỗi E: key/value bằng None

~~~text
put(None, None)
contains(None) == true
get(None) == None
delete(None)
contains(None) == false
~~~

Với API get trả None cho khóa không tồn tại, **giá trị trả về của get không đủ** để phân biệt hai trạng thái; phải dùng contains hoặc marker riêng.

### Kiểm tra với mô hình tham chiếu dict

Khi kiểm tra cài đặt minh họa ở mục 9, có thể duy trì một **dict Python** làm mô hình kỳ vọng. Mỗi phép chèn/xóa trên map tự viết được thực hiện tương ứng trên dict, sau đó so sánh:

~~~python
table = TombstoneHashMap(capacity=11)
reference = {}

operations = [
    ("put", 1, "one"),
    ("put", 12, "twelve"),
    ("put", 23, "twenty-three"),
    ("delete", 12),
    ("put", 23, "updated"),
    ("put", 34, "thirty-four"),
    ("delete", 1),
    ("put", 45, "forty-five"),
]

for operation in operations:
    if operation[0] == "put":
        _, key, value = operation
        table.put(key, value)
        reference[key] = value
    else:
        _, key = operation
        table.delete(key)
        del reference[key]

    assert len(table) == len(reference)
    assert table.tombstones >= 0
    assert len(table) + table.tombstones <= table.capacity
    for key, expected in reference.items():
        assert table.contains(key)
        assert table.get(key) == expected

for key in [1, 12, 1000]:
    assert table.contains(key) == (key in reference)
~~~

**Không chỉ so một số giá trị get trả về.** Nên kiểm tra thêm **đúng số khóa, số tombstone, không có khóa trùng, và việc tìm các khóa vắng mặt kết thúc hữu hạn**.

### Những thuộc tính tổng quát

1. **Số trạng thái:** n + t + e = m.
2. **Đúng tập khóa:** mọi khóa có trong mô hình tham chiếu đều tìm thấy, mọi khóa đã xóa không còn.
3. **Không có khóa trùng:** mỗi khóa còn sống xuất hiện ở đúng một ô OCCUPIED của map.
4. **Bất biến đường dò:** với khóa ở vị trí pⱼ, không có EMPTY tại pᵢ với i < j.
5. **Không giữ payload đã xóa:** slot DELETED không tham chiếu tới cặp key/value cũ trong thiết kế đã chọn.
6. **Dò hữu hạn:** mọi find/put/delete kết thúc theo giới hạn của chuỗi dò, kể cả khi không có EMPTY.
7. **Rehash tương đương logic:** sau rehash, mọi cặp khóa–giá trị còn sống giữ nguyên và t = 0.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đặt ô bị xóa về **EMPTY** | Khóa phía sau cùng chuỗi dò có thể không tìm thấy | Dùng DELETED hoặc thuật toán xóa có dời cụm đúng |
| Tìm gặp DELETED rồi dừng | Báo không tồn tại sai | Đi tiếp qua tombstone |
| Chèn ngay vào DELETED đầu tiên | Có thể tạo **khóa trùng** khi khóa cũ tồn tại phía sau | Nhớ tombstone, dò tiếp để phát hiện cập nhật |
| Chỉ chèn vào EMPTY, bỏ qua DELETED | Báo đầy dù có ô tái sử dụng | Sau khi dò và chắc không có khóa trùng, dùng tombstone |
| Dò mãi đến khi gặp EMPTY | Treo khi bảng không còn ô EMPTY | Giới hạn số bước và xử lý đầy chuỗi |
| Dùng None làm marker khi None là khóa/giá trị hợp lệ | Nhầm dữ liệu với trạng thái ô | Marker riêng hoặc state riêng |
| Chỉ giảm live mà quên tăng tombstone | Thống kê sai, chính sách rehash sai | Cập nhật n/t cùng mỗi thay đổi trạng thái |
| Dùng tombstone nhưng giữ key/value cũ | Giữ tham chiếu đối tượng ngoài ý muốn | Xóa payload cũ và giữ metadata cần thiết |
| Chỉ kiểm tra tỷ lệ live n/m | Bỏ qua tombstone tích tụ | Theo dõi thêm (n+t)/m và chi phí dò |
| Rehash nhưng sao chép cả DELETED | Không dọn được tombstone | Chỉ chuyển các mục OCCUPIED |
| Đổi hàm băm/bước dò giữa tìm và chèn | Không tìm lại được khóa đã chèn | Dùng cùng quy tắc hash/probe |
| Áp dụng cách xóa của chaining cho open addressing | Phá mốc dừng và đường dò | Phân biệt hai chiến lược xử lý va chạm |
| Tự dời mọi ô liền sau một khoảng trống | Có thể làm sai home/probe invariant | Dùng thuật toán backward-shift đã chứng minh đúng |

## 19. Khi nào nên chọn tombstone hay cấu trúc khác?

| Yêu cầu | Lựa chọn nên cân nhắc | Lý do |
| --- | --- | --- |
| Hash map địa chỉ mở có tìm/chèn/xóa thường xuyên | **Tombstone + chính sách tái sử dụng/rehash** | Xóa nhanh sau khi tìm thấy và giữ đúng đường dò |
| Muốn tránh tombstone, dùng dò tuyến tính với chính sách phù hợp | **Backward-shift deletion** | Dời mục hợp lệ để phục hồi đường dò, đổi chi phí xóa |
| Đã dùng separate chaining | **Gỡ nút/mục trong bucket** | Đường đi được duy trì bằng liên kết, không cần mốc DELETED của open addressing |
| Miền khóa là số nguyên nhỏ, cố định | **Direct-address array / mảng đếm** | Có thể truy cập theo chỉ mục trực tiếp, không cần chuỗi dò băm |
| Cần duyệt khóa có thứ tự và tìm cận | **Cây tìm kiếm cân bằng** | Bảo đảm thứ tự khóa, tìm/chèn/xóa O(log n) theo giả định |
| Cần lấy cực tiểu/cực đại ưu tiên | **Heap / priority queue** | Thao tác dựa trên ưu tiên thay vì tra cứu khóa |
| Chỉ cần đánh dấu thuộc tập trong miền dày | **Bitset** | Tiết kiệm bộ nhớ cho nhiều cờ, thao tác bit nhanh |
| Cần FIFO/LIFO | **Queue/stack** | Đặc tả thứ tự thêm/lấy, không phải tìm khóa |

Tombstone là **chi tiết cài đặt bên trong** một kiểu hash table, không phải khái niệm người dùng của map bắt buộc phải nhìn thấy. Khi dùng **dict** hoặc **set** chuẩn của ngôn ngữ, hãy tuân thủ API công khai; không suy rằng thư viện hiện tại phải dùng chính cách bố trí ba trạng thái trong bài. Các runtime có thể dùng biểu diễn điều khiển, chiến lược xóa hoặc tái băm khác nhau.

## 20. Quy trình thiết kế bảng băm có xóa an toàn

Khi tự xây một bảng băm địa chỉ mở, hãy kiểm tra theo trình tự:

1. **Chốt phép dò:** tuyến tính, bậc hai hay băm kép? Có đảm bảo các vị trí cần thiết được thăm theo đúng điều kiện tải không?
2. **Định nghĩa ba trạng thái:** EMPTY, OCCUPIED, DELETED. Tách trạng thái khỏi miền khóa/giá trị hợp lệ.
3. **Viết bất biến tìm kiếm:** khóa ở pⱼ không được có EMPTY trước nó trên chuỗi dò P(k).
4. **Thiết kế find:** dừng ở EMPTY, đi xuyên qua DELETED, so khóa ở OCCUPIED, giới hạn số bước.
5. **Thiết kế put:** ghi nhớ tombstone đầu, dò tìm khóa trùng, chỉ sau đó chọn chỗ chèn phù hợp.
6. **Thiết kế delete:** tìm đúng khóa, bỏ payload, đặt tombstone, cập nhật live và số mốc đã xóa.
7. **Thiết kế resize/rehash:** dựa trên live, tombstone, tỷ lệ ô từng dùng và yêu cầu độ trễ; chỉ chèn lại mục OCCUPIED.
8. **Kiểm thử chuỗi va chạm/xóa/chèn lại:** bao gồm khóa phía sau mục đã xóa, khóa trùng và bảng không có EMPTY.
9. **Kiểm tra hiệu năng:** đo số bước dò ở lượt tìm thành công/thất bại và độ trễ rehash trong tải thực tế.

### Câu hỏi tự kiểm tra

1. Với bảng m = 7, h(k) = k mod 7 và các khóa 10, 17, 24, vì sao xóa 17 rồi đặt vị trí của nó thành EMPTY khiến find(24) trả sai?
2. Khi tìm khóa, tại sao **EMPTY** cho phép dừng còn **DELETED** thì không?
3. Phát biểu bất biến “không có EMPTY trước khóa còn sống trên đường dò” bằng lời hoặc ký hiệu.
4. Vì sao khi chèn một khóa mới không được dừng ngay tại tombstone đầu tiên?
5. Sau khi xóa 17 trong bảng chứa 10, 17, 24, thao tác **put(24, giá trị mới)** phải thay đổi những gì?
6. Với capacity = 10, live = 3 và tombstone = 6, tính **alpha_live** và **alpha_used**. Tỷ lệ nào cảnh báo tốt hơn chi phí dò thất bại?
7. Vì sao phép find phải có giới hạn số lượt dò dù bảng không chứa khóa cần tìm?
8. Nếu tất cả ô đều DELETED, bảng có còn chỗ để thêm khóa mới không? Thuật toán cần làm gì?
9. Khi rehash, có nên chép các tombstone sang bảng mới? Vì sao?
10. Vì sao xóa trong separate chaining thường không cần tombstone kiểu địa chỉ mở?
11. Có thể dùng backward-shift deletion thay tombstone trong mọi chiến lược dò không? Giải thích.
12. Vì sao việc đặt trạng thái DELETED nhưng vẫn giữ tham chiếu tới payload cũ có thể gây tiêu tốn bộ nhớ?

**Ghi nhớ:** trong bảng băm dùng địa chỉ mở, **EMPTY mang ý nghĩa kết thúc đường dò**, còn **DELETED chỉ có nghĩa ô không còn mục sống nhưng đường dò phải tiếp tục**. Đặt một ô từng chứa khóa về EMPTY một cách tùy tiện có thể khiến những khóa nằm phía sau va chạm **không thể được tìm lại**. Tombstone bảo vệ bất biến tìm kiếm, nhưng thao tác chèn phải dò đủ để tránh trùng khóa và bảng phải có chính sách **tái sử dụng mốc, giới hạn dò và rehash** để kiểm soát hiệu năng. Cốt lõi không phải nhớ tên DELETED, mà là **bảo toàn cùng một quy tắc dò qua mọi lần tìm, chèn và xóa**.
