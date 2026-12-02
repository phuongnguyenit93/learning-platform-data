# Băm có thể mở rộng và thư mục các nhóm khóa

Một **bảng băm** thông thường phân phối khóa vào các vị trí hoặc nhóm lưu trữ bằng hàm băm. Khi số khóa tăng, bảng có thể phải cấp lại một mảng lớn rồi tái phân phối dữ liệu. Trong những hệ thống lưu rất nhiều bản ghi, đặc biệt khi mỗi nhóm khóa nằm trên **một trang đĩa**, việc tái băm toàn bộ có thể tốn nhiều I/O.

**Băm có thể mở rộng** (*extendible hashing*) giải quyết vấn đề bằng cách tổ chức dữ liệu thành các **bucket/nhóm khóa** và duy trì một **thư mục (directory)** chứa tham chiếu đến các bucket. Khi một bucket đầy, hệ thống thường chỉ cần **tách bucket đó** và cập nhật các mục thư mục liên quan; thư mục chỉ tăng gấp đôi khi độ sâu hiện tại không còn đủ để phân biệt hai nhóm sau tách.

Bài thuộc chương **Biến thể bảng băm** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mục tiêu là hiểu cách tổ chức các nhóm khóa, bất biến của **độ sâu toàn cục** và **độ sâu cục bộ**, quy trình tìm–chèn–tách–gộp, cùng chi phí thời gian, bộ nhớ và truy cập lưu trữ. Những nguyên tắc này liên kết với mảng, mảng động, danh sách liên kết, stack, queue, set/map, cây, heap và đồ thị: chọn cấu trúc nào phụ thuộc vào **kiểu truy vấn, cách tăng dữ liệu và bất biến phải duy trì**.

## 1. Từ bảng băm cố định đến các nhóm khóa có thể tách

Giả sử hệ thống lưu các cặp **(key, value)** và muốn tìm giá trị bằng khóa trong thời gian kỳ vọng nhỏ. Một bảng băm cố định có thể dùng:

- **Địa chỉ mở:** các cặp khóa–giá trị nằm trực tiếp trong mảng ô, xử lý va chạm bằng chuỗi dò.
- **Nối chuỗi (separate chaining):** mỗi vị trí băm là đầu một chuỗi hoặc container chứa những khóa thuộc bucket đó.
- **Băm có thể mở rộng:** một **directory** hướng đến các bucket, và từng bucket có **dung lượng giới hạn B**; bucket đầy có thể được **tách thành hai** theo các bit tiếp theo của giá trị băm.

Trong băm có thể mở rộng, directory không bắt buộc lưu bản ghi dữ liệu. Nó lưu **địa chỉ/tham chiếu đến nơi giữ dữ liệu**:

~~~text
                      DIRECTORY                       BUCKETS
                   (các mục tra cứu)              (các trang dữ liệu)

                   [ 00 ] ───────────────────────► [K0, K4]
                   [ 01 ] ──────────┐
                   [ 10 ] ───────┐  │               [K2, K6]
                   [ 11 ] ─────┐ │  │
                              │ │  └──────────────► [K1, K3]
                              │ └─────────────────► [K2, K6]
                              └───────────────────► [K1, K3]
~~~

Sơ đồ nhằm nhấn mạnh rằng **nhiều mục directory có thể cùng trỏ đến một bucket**. Các nhãn K0, K1 chỉ là minh họa; ở phần sau ta dùng một ví dụ số nguyên cụ thể để thấy chính xác những mục nào trỏ đến cùng nhóm.

**Chìa khóa của cấu trúc:** chọn bucket bằng **một số bit của mã băm**, không đi dò từng bucket để tìm chỗ trống. Khi tách, cập nhật đường ánh xạ của những khóa thuộc bucket liên quan thay vì tự động di chuyển mọi bản ghi của toàn bộ bảng.

## 2. Hai cấp độ sâu: global depth và local depth

Đặt:

- **h(k):** giá trị băm ổn định của khóa k, được xem như một chuỗi bit.
- **g:** *global depth* — **độ sâu toàn cục**, số bit dùng làm chỉ mục directory.
- **d(b):** *local depth* — **độ sâu cục bộ** của bucket b, số bit quyết định nhóm khóa mà b phụ trách.
- **B:** sức chứa tối đa tính theo số mục của một bucket trong mô hình đơn giản.
- **directory:** mảng có đúng **2^g mục**, mỗi mục chứa tham chiếu tới bucket.

Trong bài này, ta chọn quy ước **lấy g bit thấp nhất** (*least-significant bits*, LSB) của hash để đánh chỉ mục:

\[
\operatorname{dirIndex}(k)=h(k)\ \&\ (2^g-1).
\]

Dấu **&** là phép AND bit; phép toán này tương đương **h(k) mod 2^g** khi h(k) là số nguyên không âm. Những hệ thống khác có thể dùng **g bit cao nhất (MSB)**; hai quy ước đều có thể hợp lệ nếu được thực hiện **nhất quán** từ đầu đến cuối.

Với một bucket b, các khóa thuộc b có **d(b) bit thấp của hash giống nhau**. Những mục directory có chỉ mục trùng nhau ở d bit thấp có thể cùng trỏ vào bucket đó.

Hai bất biến cấu trúc:

\[
0 \le d(b) \le g,
\qquad
|\text{directory}|=2^g.
\]

Nếu các tham chiếu được lập đúng theo tiền tố/hậu tố bit của bucket thì số mục directory trỏ đến một bucket b là:

\[
\operatorname{refs}(b)=2^{g-d(b)}.
\]

Ví dụ g = 3, d(b) = 1: bucket đó có **4 mục directory cùng trỏ tới nó**. Nếu d(b) = g = 3, bucket chỉ có **1 mục directory**.

## 3. Một bucket có thể xuất hiện nhiều lần trong thư mục

Xét g = 3 với directory gồm 8 mục. Giả sử các khóa được phân nhóm theo **bit thấp nhất**:

~~~text
Directory index (3 bit thấp)         Bucket

000 ───────────────────────────────► EVEN, d=1
001 ────────────────┐
010 ───────────────► EVEN, d=1
011 ────────────────┤
100 ───────────────► EVEN, d=1
101 ────────────────┤──────────────► ODD, d=1
110 ───────────────► EVEN, d=1
111 ────────────────┘

EVEN nhận hash có bit cuối 0.
ODD  nhận hash có bit cuối 1.
~~~

Về mặt tổ chức vật lý chỉ có **hai bucket**, nhưng directory có **tám tham chiếu**. Tăng g không tự động tạo 2^g bucket riêng biệt. Việc **nhiều entry trỏ chung** chính là cơ chế giúp mở rộng cục bộ.

### Vì sao cần local depth?

Nếu chỉ biết g = 3, ta không biết một bucket đã được chia đến mức nào. **Local depth d** cho biết:

- Bucket đã phân biệt các nhóm khóa bằng bao nhiêu bit.
- Khi tách bucket cần kiểm tra **bit thứ d** (đánh số từ 0 ở bit thấp nhất).
- Những entry directory nào phải đổi sang bucket mới.
- Hai bucket nào có thể là **buddy** khi muốn gộp sau xóa.

Không nên nhầm **local depth** với **số mục đang chứa**. Bucket có d = 4 vẫn có thể rỗng; bucket d = 1 vẫn có thể đầy.

## 4. Truy vấn tìm khóa: chọn entry, rồi tìm trong bucket

Với quy ước bit thấp, một phép tìm **get(k)** thường gồm:

1. Tính **h(k)**.
2. Lấy **g bit thấp** làm **chỉ mục i**.
3. Truy cập **directory[i]** để lấy bucket.
4. Tìm **khóa đúng bằng k** trong bucket, rồi trả value hoặc báo không tìm thấy.

Mã giả:

~~~text
find(k):
    i = h(k) & ((1 << global_depth) - 1)
    bucket = directory[i]

    for each (stored_key, value) in bucket:
        if stored_key == k:
            return FOUND(value)

    return NOT_FOUND
~~~

**Lưu ý quan trọng:** cùng bucket không có nghĩa các khóa bằng nhau. Chỉ số từ bit hash giúp **khoanh vùng**, còn phép so sánh khóa thực sự quyết định có đúng mục được tìm hay không. Một bucket có thể dùng mảng nhỏ, danh sách liên kết hoặc cấu trúc nội bộ khác.

Nếu mỗi bucket có tối đa **B mục**, tìm kiếm trong bucket bằng quét tuyến tính tốn **O(B)**; với **B được giới hạn cố định**, số công việc này là O(1) theo kích thước tổng dữ liệu. Khi bucket là một trang đĩa, việc tra cứu lý tưởng thường là **truy cập directory rồi đọc một trang bucket**, miễn là directory có thể được truy cập hiệu quả.

## 5. Chèn khi bucket còn chỗ và khi khóa đã tồn tại

Đặc tả **map** yêu cầu **mỗi khóa chỉ có một giá trị hiện hành**. Vì thế khi chèn **(k,v)**:

- Nếu trong bucket đã có **k**, **cập nhật value**, không thêm khóa trùng và không tăng size.
- Nếu chưa có k và bucket có ít hơn **B mục**, thêm cặp mới vào bucket.
- Nếu chưa có k mà bucket đã **đầy**, cần tách bucket hoặc chọn chiến lược xử lý tràn đã định nghĩa.

~~~text
Bucket capacity B = 2

Trước: bucket X = [(10, "a")]
put(10, "b") -> bucket X = [(10, "b")]   (cập nhật, size không đổi)
put(17, "c") -> bucket X có 2 mục       (thêm bình thường)
put(24, "d") -> không thể thêm mục thứ 3 trước khi xử lý tràn
~~~

Trạng thái đầy là **số mục đang có bằng B**, không phải **directory đã dùng hết mọi chỉ mục**. Directory là lớp ánh xạ; một bucket có thể đầy dù nhiều bucket khác vẫn còn chỗ.

Điều này làm nên tính **tăng trưởng theo vùng** của extendible hashing: xử lý nhóm đầy thay vì lập tức tái phân phối tất cả khóa.

## 6. Tách bucket khi local depth nhỏ hơn global depth

Giả sử bucket cũ có **độ sâu d < g** và đã đầy. Vì directory đã sử dụng nhiều bit hơn bucket này, ta **không cần tăng kích thước directory** để tách bucket.

Các bước:

1. Tạo **bucket mới**.
2. Tăng local depth của cả bucket cũ và bucket mới thành **d + 1**.
3. Xét các mục directory trước đây cùng trỏ tới bucket cũ.
4. Những entry có **bit thứ d = 0** tiếp tục trỏ bucket ở nhánh 0, còn **bit thứ d = 1** trỏ bucket nhánh 1.
5. Phân phối lại **chỉ các mục thuộc bucket vừa tách** theo d + 1 bit thấp.
6. Thử chèn khóa đang chờ; nếu lại đầy do các hash chưa phân tách được, có thể tiếp tục tách.

Ví dụ g = 3, bucket ODD đang có d = 1. Bốn directory entry 001, 011, 101, 111 cùng trỏ tới ODD:

~~~text
Trước split:
    directory[001] ─┐
    directory[011] ─┤
    directory[101] ─┤──► ODD, d=1
    directory[111] ─┘

Sau split theo bit thứ 1:
    directory[001] ─┐
    directory[101] ─┴──► ODD-01, d=2

    directory[011] ─┐
    directory[111] ─┴──► ODD-11, d=2

Global depth vẫn là g = 3; directory vẫn có 8 entry.
~~~

Trong ký hiệu các index, bit thấp nhất được viết ở **bên phải**. Các index **001** và **101** đều có hai bit thấp **01**; các index **011** và **111** đều có hai bit thấp **11**.

**Bất biến giữ được:** mỗi entry sau tách trỏ tới bucket có nhãn d bit phù hợp; mọi khóa cũ và khóa mới được tìm theo cùng hàm chỉ mục.

## 7. Khi local depth bằng global depth: phải nhân đôi thư mục

Nếu bucket đầy có **d = g**, bucket ấy chỉ có **một entry directory** trỏ tới. Để chia thành hai nhóm theo bit tiếp theo (bit thứ g), directory phải có thêm một bit chỉ mục:

\[
g\leftarrow g+1,\qquad
|\text{directory mới}|=2^{g}.
\]

Với quy ước **LSB**, khi nhân đôi directory, mỗi entry cũ được tham chiếu lại ở hai vị trí có cùng g bit thấp ban đầu:

~~~text
Trước: g = 2, directory = [A, B, C, D]

Sau:   g = 3, directory = [A, B, C, D, A, B, C, D]

Index mới:        000 001 010 011 100 101 110 111
~~~

Đây là **sao chép tham chiếu**, không sao chép toàn bộ bản ghi trong bucket A, B, C, D. Sau khi nhân đôi, chỉ những entry trỏ đến **bucket bị tách** được cập nhật về hai bucket mới.

Trình tự hợp lệ:

1. Nếu **d == g**, nhân đôi các entry directory, tăng g.
2. Tách bucket đầy, tăng d của hai nhánh từ d lên d + 1.
3. Phân phối lại các mục ở bucket cũ theo bit mới.
4. Chèn mục đang chờ nếu đã có chỗ.

**Không tăng g cho mọi lần thêm.** Việc tăng directory chỉ cần thiết khi **bucket cần tách đã dùng đủ số bit g hiện có**. Một bucket có d < g vẫn tách được bằng cách cập nhật một phần entry của directory.

## 8. Ví dụ từng bước: gấp đôi rồi tách không gấp đôi

Để sơ đồ dễ kiểm tra, chọn:

- Khóa là **số nguyên không âm**, lấy **h(k) = k** cho bài toán minh họa.
- **B = 2 mục/bucket**.
- **g = 1** lúc khởi tạo, hai bucket ban đầu có **d = 1**.
- Directory chọn bucket bằng các **bit thấp**.

**Bước A — chèn 0, 2:**

~~~text
g=1, B=2
dir[0] ──► EVEN, d=1, items=[0,2]
dir[1] ──► ODD,  d=1, items=[]

EVEN đầy.
~~~

**Bước B — chèn 4, buộc tách EVEN:**

Vì **d(EVEN) = g = 1**, nhân đôi directory thành g = 2 rồi tách EVEN bằng bit thứ 1:

~~~text
g=2

dir[00] ──► E00, d=2, items=[0,4]
dir[01] ──► ODD, d=1, items=[]
dir[10] ──► E10, d=2, items=[2]
dir[11] ──► ODD, d=1, items=[]

4 có hai bit thấp là 00 nên vào E00.
~~~

**Bước C — chèn 6 và 8:**

Chèn 6 làm E10 thành **[2,6]**. Sau đó chèn 8 gặp E00 đang có **[0,4]** và đầy. Vì **d(E00) = g = 2**, directory được nhân đôi thành g = 3, rồi E00 tách theo bit thứ 2:

~~~text
g=3

000 ──► E000, d=3, items=[0,8]
001 ──► ODD,  d=1, items=[]
010 ──► E10,  d=2, items=[2,6]
011 ──► ODD,  d=1, items=[]
100 ──► E100, d=3, items=[4]
101 ──► ODD,  d=1, items=[]
110 ──► E10,  d=2, items=[2,6]
111 ──► ODD,  d=1, items=[]
~~~

Đặc biệt, **E10** có d = 2 và hai entry 010, 110 cùng trỏ đến **một bucket chứa [2,6]**. Tương tự, ODD vẫn chỉ có một bucket dù xuất hiện bốn lần trong directory.

**Bước D — chèn 1, 3, 5:**

Ban đầu ODD nhận cả 1,3 nên đầy. Khi thêm 5, **d(ODD) = 1 < g = 3**: chỉ tách ODD theo bit thứ 1, **không nhân đôi directory**.

~~~text
g vẫn bằng 3:

001 và 101 ──► ODD-01, d=2, items=[1,5]
011 và 111 ──► ODD-11, d=2, items=[3]

Các bucket chẵn giữ nguyên.
~~~

Ví dụ thể hiện hai quy tắc riêng biệt:

> **Bucket đầy mà d < g → tách bucket, không tăng directory. Bucket đầy mà d = g → nhân đôi directory rồi tách bucket.**

## 9. Bảng tổng kết cấu trúc sau chuỗi chèn

Sau khi chèn lần lượt **0, 2, 4, 6, 8, 1, 3, 5**:

| Chỉ mục directory (3 bit) | Bucket được tham chiếu | Local depth | Các khóa trong bucket |
| --- | --- | --- | --- |
| 000 | E000 | 3 | 0, 8 |
| 001 | ODD-01 | 2 | 1, 5 |
| 010 | E10 | 2 | 2, 6 |
| 011 | ODD-11 | 2 | 3 |
| 100 | E100 | 3 | 4 |
| 101 | **Cùng ODD-01** | 2 | **Cùng bucket** 1, 5 |
| 110 | **Cùng E10** | 2 | **Cùng bucket** 2, 6 |
| 111 | **Cùng ODD-11** | 2 | **Cùng bucket** 3 |

Tổng có **8 entry directory nhưng chỉ 5 bucket vật lý**. Kích thước dữ liệu là 8 khóa; bucket E100 và ODD-11 chưa đầy, còn các bucket khác đầy. Điều này bình thường: **cùng một g không đồng nghĩa các bucket có cùng local depth hay cùng số mục**.

### Kiểm tra đường tìm

Để tìm khóa 6:

~~~text
h(6) = 6 = ...110 (nhị phân)
g = 3 nên dirIndex = 110
directory[110] -> bucket E10
E10 chứa [2,6] -> so khóa -> tìm thấy 6.
~~~

Để tìm 5:

~~~text
h(5) = ...101
directory[101] -> ODD-01
ODD-01 chứa [1,5] -> tìm thấy 5.
~~~

Không cần quan tâm khóa 5 đến sau hay trước khóa 6: **thứ tự chèn không phải là thứ tự lưu để tra cứu**. Map chỉ cần giữ **đúng cặp khóa–giá trị** và đường ánh xạ tương ứng.

## 10. Thuật toán chèn tổng quát

Viết mã giả với giới hạn sức chứa B:

~~~text
put(k, v):
    repeat:
        i = hash_bits(k, global_depth)
        bucket = directory[i]

        if bucket contains key k:
            update value of k
            return UPDATED

        if bucket.size < B:
            insert (k, v) into bucket
            return INSERTED

        # bucket đầy và k là khóa mới
        if bucket.local_depth == global_depth:
            double_directory()

        split(bucket)
        # Sau split, thử lại với k.
        # Một split có thể chưa phân biệt được các hash xung đột.
~~~

**Điểm tinh tế:** một lần split **không bảo đảm** khóa mới đã có chỗ. Nếu tất cả khóa cũ lẫn khóa mới có cùng d+1 bit thấp, một nhánh sau split vẫn đầy và phải tiếp tục tách. Với một miền hash có số bit hữu hạn, thậm chí hai khóa khác nhau có thể có **toàn bộ hash bằng nhau**; không thể chỉ tăng g mãi mãi.

Các hệ thống sản xuất cần **giới hạn độ sâu**, trang tràn (*overflow page*), chính sách thay hash hoặc cách lưu nhiều khóa có cùng hash mà không phụ thuộc vào một chuỗi bit vô hạn.

### Mã giả tách bucket khi dùng LSB

~~~text
split(i):
    old = directory[i]
    d = old.local_depth

    if d == global_depth:
        double_directory()

    new = create_bucket(local_depth=d+1)
    old.local_depth = d+1

    for each directory index j referencing old:
        if bit d of j == 1:
            directory[j] = new

    redistribute all entries from old between old and new
    according to the directory lookup with the new depth
~~~

Chỉ những **entry vốn tham chiếu old** mới được đổi. Nếu thay tất cả entry có bit d bằng 1 mà không kiểm tra chúng có trỏ old hay không, ta có thể cướp mất đường dẫn của các bucket khác.

## 11. Cài đặt minh họa bằng Python

Để thấy được directory alias, bucket depth và split, ví dụ dưới đây dùng **khóa nguyên không âm trong miền 0..2^max_bits−1** với hàm **h(k) = k**. Đây là **mô hình học thuật**, không phải hàm băm bảo mật hay map tổng quát cho mọi loại khóa.

Mỗi bucket là một đối tượng riêng có **local_depth** và một dict nhỏ lưu cặp khóa–giá trị. Directory chứa **tham chiếu** tới các đối tượng bucket đó; nhiều entry có thể trỏ cùng bucket.

~~~python
class Bucket:
    def __init__(self, local_depth):
        self.local_depth = local_depth
        self.items = {}


class ExtendibleHashMap:
    def __init__(self, bucket_capacity=2, max_bits=8):
        if bucket_capacity < 1 or max_bits < 1:
            raise ValueError("capacity và max_bits phải dương")
        self._bucket_capacity = bucket_capacity
        self._max_bits = max_bits
        self._global_depth = 1
        self._directory = [Bucket(1), Bucket(1)]
        self._size = 0

    def __len__(self):
        return self._size

    @property
    def global_depth(self):
        return self._global_depth

    def _hash(self, key):
        # Thu hẹp miền cho ví dụ; không dùng hash() của Python.
        if type(key) is not int or not (0 <= key < 1 << self._max_bits):
            raise ValueError("Khóa phải là số nguyên trong miền quy định")
        return key

    def _index_from_hash(self, hash_value):
        mask = (1 << self._global_depth) - 1
        return hash_value & mask

    def _bucket_for(self, key):
        return self._directory[self._index_from_hash(self._hash(key))]

    def contains(self, key):
        return key in self._bucket_for(key).items

    def get(self, key):
        # Dùng __getitem__ để khóa thiếu được báo KeyError.
        return self._bucket_for(key).items[key]

    def _split(self, directory_index):
        old = self._directory[directory_index]
        d = old.local_depth

        if d == self._global_depth:
            if self._global_depth == self._max_bits:
                raise OverflowError("Hết bit để phân nhóm; cần xử lý tràn")
            # Với LSB, nửa sau lặp lại các tham chiếu nửa trước.
            self._directory = self._directory + self._directory.copy()
            self._global_depth += 1

        new = Bucket(d + 1)
        old.local_depth = d + 1

        # Chia các entry ĐANG trỏ tới old theo bit thứ d.
        for i, bucket in enumerate(self._directory):
            if bucket is old and ((i >> d) & 1) == 1:
                self._directory[i] = new

        # Chỉ phân phối lại các khóa đã nằm trong old.
        saved_items = list(old.items.items())
        old.items.clear()
        for key, value in saved_items:
            target = self._bucket_for(key)
            target.items[key] = value

    def put(self, key, value):
        hash_value = self._hash(key)
        while True:
            i = self._index_from_hash(hash_value)
            bucket = self._directory[i]

            if key in bucket.items:
                bucket.items[key] = value
                return False  # Cập nhật khóa đã có.

            if len(bucket.items) < self._bucket_capacity:
                bucket.items[key] = value
                self._size += 1
                return True   # Chèn khóa mới.

            self._split(i)

    def debug_directory(self):
        # id(bucket) chỉ dùng trong chương trình để phát hiện alias.
        return [
            (i, id(bucket), bucket.local_depth,
             sorted(bucket.items.keys()))
            for i, bucket in enumerate(self._directory)
        ]


m = ExtendibleHashMap(bucket_capacity=2, max_bits=8)
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    assert m.put(key, f"value-{key}")

assert len(m) == 8
assert m.global_depth == 3
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    assert m.get(key) == f"value-{key}"

assert not m.put(5, "updated")
assert len(m) == 8
assert m.get(5) == "updated"

directory_view = m.debug_directory()
assert len(directory_view) == 8
assert directory_view[1][1] == directory_view[5][1]
assert directory_view[2][1] == directory_view[6][1]
assert directory_view[3][1] == directory_view[7][1]
~~~

### Đọc kết quả alias cho đúng

Trong **debug_directory**, **id(bucket)** là định danh của một đối tượng bucket ở lần chạy này, không phải địa chỉ đĩa và cũng không phải một khóa người dùng. Nếu hai entry có **id(bucket)** giống nhau, chúng cùng giữ **một tham chiếu bucket**, không phải hai bản sao dữ liệu độc lập.

Việc sửa dictionary **items** của bucket được quan sát từ mọi entry directory cùng trỏ vào nó. Đây là lý do nhân đôi directory thường chỉ cần sao chép **con trỏ/tham chiếu**, chứ không cần tạo thêm toàn bộ bucket.

**Giới hạn có chủ đích của ví dụ:** không hỗ trợ xóa/gộp trong lớp ở mục này; không có khóa âm, chuỗi hay hash tổng quát; không xử lý giao dịch, đồng thời, trang đĩa hoặc lưu bền vững. Các phần tiếp theo mô tả quy tắc xóa/gộp và cách kiểm thử bất biến.

## 12. Xóa khóa, gộp bucket và thu nhỏ directory

Việc **xóa một khóa** trong extendible hashing trước hết giống xóa khỏi một bucket thông thường:

1. Tính directory index theo hash.
2. Lấy đúng bucket đang chứa khóa nếu nó tồn tại.
3. Gỡ cặp (key, value) khỏi bucket.
4. Giảm tổng số mục sống; không làm thay đổi các khóa khác.

Nếu bucket trở nên thưa, ta **có thể** cân nhắc gộp với bucket **buddy** (*nhóm anh em*). Gộp không phải điều kiện bắt buộc cho tính đúng đắn của mỗi lần xóa; một cài đặt có thể trì hoãn việc dọn dẹp.

### Buddy được xác định bằng local depth

Hai bucket có thể là buddy theo một quy tắc đơn giản nếu:

- Chúng **khác đối tượng** và có **cùng local depth d > 0**.
- Chúng khác nhau ở **bit thứ d − 1**, nhưng giống nhau ở **d − 1 bit thấp còn lại**.
- Tổng số cặp khóa–giá trị của cả hai bucket **không vượt quá B**.

Để tìm entry directory đại diện phía đối diện của bucket tại chỉ mục i:

\[
\operatorname{buddyIndex}=i\ \mathbin{\mathrm{XOR}}\ 2^{d-1}.
\]

Phép XOR lật bit đang phân biệt hai nhóm. Ta phải dùng **d của bucket**, **không phải tự động dùng g của directory**; khi d < g, một bucket có thể có nhiều entry alias.

~~~text
Trước gộp (g = 3):

000 ──► E000, d=3, items=[0]       (đã xóa 8)
100 ──► E100, d=3, items=[4]

Hai bucket chỉ khác bit thứ 2.
Tổng số mục = 1 + 1 = 2 ≤ B.

Sau gộp:

000 ──┐
      ├──► E00, d=2, items=[0,4]
100 ──┘
~~~

Khi gộp:

1. Chọn một bucket làm nơi giữ dữ liệu, chuyển mục còn sống của buddy vào đó.
2. Đặt **local depth của bucket sống sót = d − 1**.
3. Cập nhật **mọi entry directory** từng tham chiếu bucket bị bỏ để trỏ vào bucket sống sót.
4. Giải phóng/thu hồi bucket cũ theo cơ chế bộ nhớ và lưu trữ của hệ thống.
5. Nếu hai bucket mới tạo thành một cặp buddy khác có thể gộp, quy trình có thể tiếp tục.

**Không gộp chỉ vì hai bucket có cùng số mục hoặc đều gần nhau trên đĩa.** Nếu hai nhóm có local depth không phù hợp, việc gộp có thể khiến một directory index chỉ vào bucket chứa những khóa không cùng d bit và phá bất biến đường tìm.

### Khi nào giảm global depth?

Sau gộp, có thể xảy ra tình huống **không bucket nào còn local depth bằng g**. Khi dùng LSB, điều đó nghĩa là **nửa đầu và nửa sau của directory trỏ từng cặp tới cùng bucket**:

~~~text
Trước thu nhỏ, g = 3:
    directory = [A, B, C, D, A, B, C, D]

Sau thu nhỏ, g = 2:
    directory = [A, B, C, D]
~~~

Để thu nhỏ **một cấp**, điều kiện cụ thể là:

\[
\forall i\in[0,2^{g-1}):\quad
directory[i]\text{ và }directory[i+2^{g-1}]
\text{ trỏ cùng bucket}.
\]

Không thể giảm g chỉ vì **ít khóa đang sống**; các mục directory phải được gộp tương thích. Một bảng có ít dữ liệu nhưng các bucket vẫn cần nhiều bit để phân biệt hash có thể chưa thu nhỏ được ngay nếu không thay đổi tổ chức.

### Quay lại ví dụ phần 8

Sau chuỗi chèn, bucket E000 chứa [0,8], E100 chứa [4], còn g = 3. Xóa 8:

~~~text
E000 còn [0], E100 còn [4]
  → gộp E000 với E100 vì cả hai d=3 và tổng có 2 mục
  → bucket E00 d=2 chứa [0,4]

Sau gộp, tất cả bucket còn lại có local depth ≤ 2.
  → hai nửa directory trùng tham chiếu từng cặp
  → giảm g từ 3 xuống 2.
~~~

Nếu tiếp tục xóa 5 khỏi ODD-01 [1,5], bucket này còn [1] và có thể gộp với ODD-11 [3] thành bucket ODD d=1 chứa [1,3]. Nhưng hai bucket chẵn E00 [0,4] và E10 [2,6] vẫn có d=2 và tổng số mục vượt B, nên **g tiếp tục là 2**.

## 13. Bổ sung thao tác delete/merge cho mã minh họa

Phần dưới là **lớp mở rộng** của ExtendibleHashMap ở mục 11. Nó dùng thuật toán gộp buddy khi tổng số mục vừa sức B và thu nhỏ directory khi các entry có thể gộp theo cặp.

~~~python
class ExtendibleHashMapWithDelete(ExtendibleHashMap):
    def delete(self, key):
        i = self._index_from_hash(self._hash(key))
        bucket = self._directory[i]
        if key not in bucket.items:
            return False

        del bucket.items[key]
        self._size -= 1
        self._merge_from_index(i)
        self._shrink_directory()
        return True

    def _merge_from_index(self, i):
        while True:
            bucket = self._directory[i]
            d = bucket.local_depth
            if d == 0:
                return

            buddy_i = i ^ (1 << (d - 1))
            buddy = self._directory[buddy_i]

            if buddy is bucket or buddy.local_depth != d:
                return
            if (len(bucket.items) + len(buddy.items)
                    > self._bucket_capacity):
                return

            # Giữ bucket thuộc nhánh có bit d-1 bằng 0.
            if i & (1 << (d - 1)):
                keep, remove = buddy, bucket
                i = buddy_i
            else:
                keep, remove = bucket, buddy

            keep.items.update(remove.items)
            keep.local_depth = d - 1

            for pos, ref in enumerate(self._directory):
                if ref is remove:
                    self._directory[pos] = keep
            # Có thể tiếp tục thử gộp ở độ sâu d-1.

    def _shrink_directory(self):
        while self._global_depth > 0:
            half = len(self._directory) // 2
            same_pairs = all(
                self._directory[i] is self._directory[i + half]
                for i in range(half)
            )
            if not same_pairs:
                break
            self._directory = self._directory[:half]
            self._global_depth -= 1


m = ExtendibleHashMapWithDelete(bucket_capacity=2, max_bits=8)
for key in [0, 2, 4, 6, 8, 1, 3, 5]:
    m.put(key, f"value-{key}")

assert m.global_depth == 3
assert m.delete(8)
assert m.global_depth == 2
assert len(m) == 7
assert m.get(4) == "value-4"
assert not m.contains(8)

assert m.delete(5)
assert m.global_depth == 2
assert m.get(1) == "value-1"
assert m.get(3) == "value-3"
assert not m.delete(5)  # Xóa một khóa không tồn tại.
~~~

**Vì sao phải cập nhật tất cả entry trỏ đến buddy?** Khi local depth nhỏ hơn g, mỗi bucket có nhiều alias. Chỉ sửa một entry sẽ để lại tham chiếu tới bucket cũ, khiến một số hash đi tới nơi không còn thuộc cấu trúc.

**Giới hạn hiệu năng của ví dụ:** việc duyệt toàn bộ directory khi split/merge và so cặp khi shrink là **O(2^g)** ở từng lần thao tác đó. Một hệ thống lưu trữ thực tế có thể tổ chức và cập nhật directory hiệu quả hơn, hoặc giảm tần suất gộp để cân bằng I/O. Không được lấy mã học thuật này làm bằng chứng rằng **mọi lần xóa đều O(1) trường hợp xấu**.

## 14. Chứng minh bất biến của directory và bucket

Một mô hình đúng cần giữ đồng thời các bất biến sau:

1. **Dung lượng thư mục:** **len(directory) = 2^g**.
2. **Độ sâu:** mỗi bucket b có **0 ≤ d(b) ≤ g**.
3. **Alias đúng:** các chỉ mục directory cùng tham chiếu b có cùng **d(b) bit thấp**, và có đúng **2^(g−d(b))** mục như vậy.
4. **Đúng đường tìm:** với mỗi khóa k trong bucket b, **directory[h(k) & (2^g−1)] is b**.
5. **Sức chứa:** mỗi bucket có **không quá B khóa phân biệt** trong mô hình không có overflow.
6. **Tập khóa:** mỗi khóa hợp lệ đang tồn tại được lưu đúng một lần, và tổng số mục trên các bucket phân biệt bằng **size**.

### Khởi tạo

Với g = 1 và hai bucket có d = 1, directory gồm hai entry. Mỗi bucket có một alias, không có khóa, và tất cả bất biến đúng.

### Chèn không tách

Tra đúng bucket từ hash, kiểm tra khóa trùng rồi thêm một mục nếu còn chỗ. Đường tìm không đổi; số mục tăng một và vẫn không vượt B.

### Tách bucket

Trước split, mọi khóa trong bucket cũ có cùng d bit thấp. Tách chúng theo **bit thứ d** thành hai bucket có depth d+1. Cập nhật các alias dựa trên chính bit đó. Vì vậy mọi khóa sau tách có đường directory dẫn tới đúng nhánh, và các bucket khác không bị tác động. Nếu một nhánh vẫn đầy khi thêm khóa mới, tiếp tục tách tới khi có chỗ hoặc tới giới hạn hash.

### Gộp buddy

Hai bucket có cùng d bit phân biệt chỉ ở bit thứ d−1, và các khóa của chúng cùng có d−1 bit thấp. Chuyển tất cả vào bucket có depth d−1 vẫn duy trì đường tìm cho cả hai nhóm. Cập nhật mọi alias làm số tham chiếu tăng đúng hệ số 2; điều kiện tổng số mục ≤ B giữ bất biến sức chứa.

### Thu nhỏ directory

Nếu mỗi cặp entry ở hai nửa cùng trỏ một bucket, bỏ nửa trên chỉ loại **các tham chiếu trùng lặp**. Vì không bucket nào yêu cầu bit thứ g−1 để phân biệt, mọi khóa vẫn được tra đúng sau khi giảm g một đơn vị.

Lập luận dựa trên **hàm băm và equality ổn định**. Nếu chương trình thay hash của khóa hoặc định nghĩa equality của khóa giữa các lần thao tác, bất biến lookup không còn được bảo đảm.

## 15. Chi phí thời gian, bộ nhớ và I/O

Đặt **n** là số khóa sống, **B** là số mục tối đa mỗi bucket, **g** là global depth, và **b** là số bucket vật lý phân biệt. Ký hiệu **m = 2^g** là số entry directory.

| Thao tác | Công việc | Chi phí đáng chú ý |
| --- | --- | --- |
| **get(k)** | Tính hash, truy directory, tra trong bucket | O(1 + B) ở mô hình bucket quét tuyến tính; khi B cố định coi là O(1) dự kiến |
| **put cập nhật khóa cũ** | Như get rồi thay value | O(1 + B) theo mô hình trên |
| **put vào bucket còn chỗ** | Chọn bucket và thêm mục | O(1 + B) theo mô hình trên |
| **split một bucket** | Chia tối đa B mục và cập nhật alias | O(B + số entry phải cập nhật), có thể tới O(B + 2^g) với cách quét toàn directory |
| **nhân đôi directory** | Sao chép 2^g tham chiếu | O(2^g) thời gian và vùng tham chiếu mới |
| **delete không gộp** | Tìm rồi xóa mục khỏi bucket | O(1 + B) theo mô hình bucket |
| **delete có gộp** | Xóa rồi có thể gộp nhiều lớp | Phụ thuộc số lớp và công cập nhật directory |
| **thu nhỏ directory** | Kiểm tra các cặp alias và giảm g | Có thể O(2^g) ở cài đặt minh họa |

**Bộ nhớ:**

- Directory có **2^g tham chiếu**: **O(2^g)**.
- Các bucket có **b trang/khối** với sức chứa B: phần lưu trữ có thể xấp xỉ **O(bB)** vị trí, cộng metadata.
- Tổng dữ liệu đang sống là **n cặp khóa–giá trị**; **bB có thể lớn hơn n** vì các bucket còn chỗ dự phòng.
- Trong lúc tăng directory hoặc split, có thể tạm thời cần thêm directory/bucket mới.

### Vì sao không nên nói “mọi thao tác luôn O(1)”?

Ngay cả khi hash phân bố tốt và B nhỏ, **split hoặc nhân đôi directory** vẫn là những thao tác đắt hơn một lần tra cứu. Một chuỗi khóa có chung nhiều bit hash có thể gây các lần split liên tiếp, và nếu g lớn thì directory có thể trở nên rất lớn so với số khóa.

Ở mức tổng quát, extendible hashing hướng tới **tra cứu hiệu quả và tăng trưởng cục bộ**, nhưng hiệu năng phụ thuộc phân bố hash, dung lượng bucket, cách lưu directory, chiến lược split/merge và khả năng giữ directory trong RAM. Không thể khẳng định O(1) tuyệt đối cho thời gian từng phép hay tổng bộ nhớ chỉ O(n) mà bỏ qua điều kiện phân bố.

### Khi bucket là trang đĩa

Một thiết kế phổ biến xem mỗi bucket là **trang lưu trữ**. Nếu directory ở RAM, đường tìm có thể gồm:

~~~text
hash(key)
   │
   ▼
directory index (trong RAM)
   │
   ▼
địa chỉ trang bucket
   │
   ▼
đọc trang -> tìm đúng key -> lấy record/value
~~~

Tra cứu thường có mục tiêu **số lần đọc trang nhỏ**, đặc biệt khi dữ liệu không nằm hết trong bộ nhớ. Lúc split, thông thường **chỉ bucket liên quan** cần đọc/ghi lại dữ liệu, cùng metadata directory thay đổi. Tuy vậy, nếu directory nằm trên đĩa hoặc phải cập nhật nhiều entry, split vẫn có thể tốn nhiều I/O; không nên hứa “luôn đúng một lần đọc đĩa” cho mọi tình huống.

## 16. So sánh băm có thể mở rộng với những phương án khác

| Phương án | Cách tăng trưởng | Chi phí chính | Khi phù hợp |
| --- | --- | --- | --- |
| **Bảng băm mảng cố định + resize** | Cấp bảng lớn rồi tái chèn nhiều mục | Một đợt resize có thể quét lại toàn bộ dữ liệu | Map trong RAM với tốc độ cao và resize phân bổ |
| **Extendible hashing** | Tách bucket đầy, đôi lúc nhân đôi directory | Directory có thể lớn; split và cập nhật alias | Dữ liệu phân nhóm/trang đĩa, muốn tăng trưởng cục bộ |
| **Linear hashing** | Duy trì mức hash và một **con trỏ split** tăng dần, tách bucket theo thứ tự quy định | Quản lý bucket tràn và thứ tự split, có thể không cần directory mảng 2^g | Muốn mở rộng tuần tự, không phải nhân đôi directory |
| **Separate chaining** | Các bucket chứa chuỗi/mảng mục; resize theo chính sách riêng | Va chạm có thể tạo bucket/chuỗi dài | Thiết kế hash map đơn giản, xóa mục thuận tiện |
| **Open addressing** | Dò ô trống trong một mảng, đôi lúc resize | Clustering, tombstone hoặc di chuyển khi xóa | Muốn lưu dữ liệu tập trung trong RAM |
| **B-tree/B+ tree** | Tách trang theo thứ tự khóa | Tìm theo thứ tự, node/page metadata | Truy vấn khoảng, sắp xếp, cần thứ tự khóa |

### Extendible hashing và linear hashing không giống nhau

**Extendible hashing** dùng **directory đánh chỉ mục bằng các bit hash**. Bucket nào đầy thì bucket đó có thể tách, và directory đôi lúc nhân đôi.

**Linear hashing** thường dùng **mức băm hiện tại** cùng **con trỏ chỉ bucket tiếp theo được tách**. Nó mở rộng dần theo tiến trình và thường không duy trì một directory có 2^g tham chiếu như extendible hashing. Hai thuật toán đều là **băm động**, nhưng cách chọn bucket và điều kiện split khác nhau.

### Hashing và cây có mục tiêu khác

Nếu cần tìm chính xác **key → value**, hashing có thể hiệu quả. Nếu ứng dụng cần **liệt kê khóa theo thứ tự**, **tìm cận**, hoặc truy vấn **khoảng [a,b]**, cấu trúc cây cân bằng/B+ tree thường phù hợp hơn. Directory của extendible hashing sắp theo **bit hash**, không theo thứ tự ngữ nghĩa của khóa.

## 17. Những giới hạn và trường hợp khó

### Hash không đủ phân biệt các khóa

Giả sử hai khóa khác nhau **x và y** nhưng **h(x) = h(y)** trên toàn bộ số bit khả dụng. Tăng local/global depth sẽ **không bao giờ** đưa chúng vào hai bucket khác nhau. Nếu có hơn B khóa riêng biệt cùng một hash, không thể đạt bất biến sức chứa chỉ bằng split.

Giải pháp cần được định nghĩa rõ: **bucket tràn**, cấu trúc phụ trong bucket, thay chiến lược hash phù hợp hoặc báo lỗi theo hợp đồng. Ví dụ Python ở mục 11 dùng miền khóa 0..2^max_bits−1 và hash bằng chính khóa nên không gặp hai khóa khác nhau có mã hash trùng hoàn toàn; nhưng vẫn đặt **max_bits** và báo OverflowError nếu không còn bit để tách.

### Hash phân bố lệch

Nếu các khóa thường chia sẻ nhiều bit thấp, phương án LSB có thể phải tăng g liên tiếp cho một bucket. Không nên dùng một hash có các bit thấp kém phân bố, ví dụ lấy trực tiếp ID luôn là bội lớn của 2, mà không đánh giá khả năng trộn bit.

### Khóa có thể thay đổi

Thay đổi trường tham gia hash/equality của một khóa sau khi put có thể khiến get truy sai bucket. Cần khóa bất biến hoặc phương thức **remove theo khóa cũ rồi insert theo khóa mới** với cơ chế đồng bộ thích hợp.

### Payload hoặc record dài không đều

Mô hình **B mục/bucket** giả định các bản ghi có kích thước đủ đồng đều. Với trang đĩa giới hạn theo **số byte**, bucket có thể đầy khi chưa tới B mục nếu có record lớn. Khi ấy quy tắc split cần theo **dung lượng byte thực**, có thể lưu value ở trang ngoài và giữ key/pointer trong bucket.

### Directory phát triển lớn

Directory có **2^g entry**. Tăng g từ 20 lên 21 làm số tham chiếu tăng từ **1.048.576 lên 2.097.152** dù có thể chỉ một bucket cần thêm bit. Một số hệ thống dùng **directory nhiều cấp, bảng trang hoặc cấu trúc phân cấp** để tránh phải giữ mọi entry trong một mảng RAM liên tục, nhưng đó là thiết kế bổ sung với chi phí tra cứu metadata riêng.

### Xóa nhiều không tự bảo đảm thu nhỏ

Một bucket có thể bị để thưa nếu không gộp ngay; directory có thể tiếp tục lớn dù dữ liệu sống đã giảm. Việc gộp cần thoả quy tắc buddy và sức chứa. Nếu mục tiêu tiết kiệm RAM/disk, phải có chính sách bảo trì, không chỉ giảm biến size.

## 18. Đồng thời, lưu bền vững và tính nhất quán

Trong hệ thống thật, split không chỉ là sửa vài đối tượng Python. Khi directory và bucket được chia sẻ giữa luồng hoặc nằm trên đĩa, ta cần bảo đảm **không có truy vấn nào quan sát một đường dẫn nửa cũ, nửa mới** gây mất khóa.

Ví dụ khi split:

~~~text
Trạng thái cũ:
    directory[i] -> bucket cũ chứa khóa K

Trạng thái mới:
    directory[i0] -> bucket 0
    directory[i1] -> bucket 1

Nếu chuyển K sang bucket mới trước khi công bố directory mới,
một truy vấn đồng thời có thể theo đường cũ mà không thấy K.
Nếu công bố directory mới trước khi dữ liệu được chuyển xong,
một truy vấn có thể thấy bucket mới còn thiếu K.
~~~

Một số giải pháp kiến trúc:

- **Khóa/latch bucket và directory** trong các pha thay đổi cấu trúc, theo thứ tự khóa rõ ràng để tránh deadlock.
- **Bản sao metadata và chuyển đổi nguyên tử**: chuẩn bị directory/bucket mới rồi công bố phiên bản mới theo một cơ chế nhất quán.
- **Ghi log (write-ahead logging)** hoặc giao dịch khi lưu bền vững, để khôi phục sau sự cố giữa lúc split/merge.
- **Quy tắc bảo vệ vòng đời trang cũ** để các truy vấn đang dùng directory phiên bản cũ không đọc vùng nhớ đã được tái sử dụng.
- **Hash ổn định qua các lần khởi động** nếu directory và bucket được lưu lâu dài; không được ngầm dựa vào hash runtime có thể đổi theo tiến trình.

Không có cơ chế nào ở trên tự phát sinh từ công thức directory index. **Extendible hashing là cấu trúc tổ chức khóa**, còn đồng thời, phân tán và khôi phục sự cố là các lớp thiết kế bổ sung.

## 19. Kiểm thử cấu trúc và các trường hợp biên

Với một cài đặt học thuật, kiểm thử không nên chỉ so kết quả get. Cần kiểm tra **độ sâu, alias, số mục, và mọi khóa vẫn tìm được** sau những lần split/merge.

### Hàm kiểm tra bất biến cho lớp Python mục 11

~~~python
def assert_structure_ok(table):
    directory = table._directory
    g = table._global_depth
    assert len(directory) == 1 << g
    assert 0 <= g <= table._max_bits

    # Dùng id để chỉ đếm mỗi bucket vật lý một lần.
    buckets = {id(b): b for b in directory}
    assert table._size == sum(
        len(b.items) for b in buckets.values()
    )

    for b in buckets.values():
        assert 0 <= b.local_depth <= g
        assert len(b.items) <= table._bucket_capacity

        indices = [
            i for i, ref in enumerate(directory) if ref is b
        ]
        assert len(indices) == 1 << (g - b.local_depth)

        mask = (1 << b.local_depth) - 1
        assert len({i & mask for i in indices}) == 1

        for key, value in b.items.items():
            assert table._bucket_for(key) is b
            assert table.get(key) == value


t = ExtendibleHashMapWithDelete(bucket_capacity=2)
keys = [0, 2, 4, 6, 8, 1, 3, 5]

for key in keys:
    t.put(key, f"v{key}")
    assert_structure_ok(t)

for key in [8, 5, 0, 1, 2, 3, 4, 6]:
    assert t.delete(key)
    assert not t.contains(key)
    assert_structure_ok(t)

assert len(t) == 0
assert t.global_depth == 0  # Có thể gộp về một bucket.
t.put(7, "new")
assert t.get(7) == "new"
assert_structure_ok(t)
~~~

### Các ca kiểm thử quan trọng

| Tình huống | Điều phải xác minh |
| --- | --- |
| **Bucket vừa đủ B** | Chèn mục thứ B hợp lệ không split nếu chưa đầy trước khi chèn. |
| **Bucket đầy d = g** | Directory nhân đôi rồi bucket tách đúng bit mới. |
| **Bucket đầy d < g** | Chỉ bucket được tách, global depth giữ nguyên. |
| **Nhiều entry alias** | Chúng thực sự trỏ cùng bucket, không phải bản sao rời rạc. |
| **Chèn khóa đã có** | Cập nhật value, size không tăng và không split vô ích. |
| **Xóa khóa không có** | Trả False hoặc báo lỗi theo hợp đồng, không thay đổi trạng thái. |
| **Gộp buddy hợp lệ** | Không mất khóa, local depth giảm, tất cả alias cập nhật đúng. |
| **Buddy quá đầy hoặc khác depth** | Không gộp, các khóa vẫn tra được. |
| **Thu nhỏ directory** | Chỉ thu nhỏ khi mọi cặp entry tương ứng trỏ cùng bucket. |
| **Xóa hết rồi chèn lại** | size trở về 0, không giữ đường dẫn lỗi và có thể tăng trưởng tiếp. |
| **Cùng hash nhiều khóa** | Không lặp split vô hạn; có chính sách tràn hoặc giới hạn bit. |

### Mô hình tham chiếu để phát hiện lỗi logic

Khi kiểm thử ngẫu nhiên, có thể duy trì một **dict** chuẩn song song. Sau mỗi thao tác put/delete, so sánh số khóa và mọi cặp đang có:

~~~python
table = ExtendibleHashMapWithDelete(bucket_capacity=3)
reference = {}

ops = [
    ("put", 0, "A"),
    ("put", 8, "B"),
    ("put", 16, "C"),
    ("put", 24, "D"),
    ("put", 8, "updated"),
    ("delete", 16),
    ("put", 1, "E"),
    ("delete", 0),
    ("put", 32, "F"),
]

for op in ops:
    if op[0] == "put":
        _, key, value = op
        table.put(key, value)
        reference[key] = value
    else:
        _, key = op
        assert table.delete(key) == (key in reference)
        reference.pop(key, None)

    assert len(table) == len(reference)
    assert_structure_ok(table)
    for key, value in reference.items():
        assert table.contains(key)
        assert table.get(key) == value
~~~

Trong bước này, việc dùng dict chuẩn làm “đáp án” giúp kiểm tra **ngữ nghĩa map**, còn **assert_structure_ok** kiểm tra các bất biến nội bộ mà người dùng map không nhìn thấy.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi cân nhắc extendible hashing cho một bài toán mới:

1. **Xác định tải thao tác:** chủ yếu tìm chính xác bằng khóa hay cần duyệt theo thứ tự/range? Hashing không phải lựa chọn mặc định cho truy vấn khoảng.
2. **Xác định đơn vị lưu trữ:** mỗi bucket là mảng nhỏ trong RAM hay trang đĩa? Sức chứa tính theo số mục hay byte?
3. **Chọn hàm băm:** các bit dùng làm index có phân bố đủ tốt và ổn định không? Dùng LSB hay MSB?
4. **Chốt directory và depth:** g, local depth, quy tắc alias và giới hạn số bit hash.
5. **Viết bất biến:** directory có 2^g entry; số alias của bucket là 2^(g−d); mỗi khóa đi đúng bucket; không vượt sức chứa khi không có overflow.
6. **Thiết kế chèn:** thử cập nhật khóa trùng trước; split bucket khi đầy; chỉ nhân đôi directory nếu d = g.
7. **Thiết kế xóa:** xóa trong bucket, tùy chọn gộp buddy và thu nhỏ directory nếu toàn bộ alias tương thích.
8. **Phân tích chi phí:** lookup ở bucket, dữ liệu chuyển khi split, số entry directory, I/O và tình huống hash lệch.
9. **Định nghĩa vận hành an toàn:** cách đồng bộ khi split/merge, lưu bền vững, khôi phục, dọn tham chiếu và đo tải thực tế.

### Câu hỏi tự kiểm tra

1. Directory có g = 4 thì có bao nhiêu entry? Một bucket có d = 2 được trỏ từ bao nhiêu entry?
2. Với quy ước LSB và g = 3, khóa có h(k) = 13 (nhị phân 1101) được tra qua directory index nào?
3. Vì sao không được hiểu **8 entry directory** là **8 bucket dữ liệu khác nhau**?
4. Khi bucket đầy và **d = 1, g = 3**, cần nhân đôi directory không? Phải xét bit thứ mấy để tách?
5. Khi bucket đầy và **d = g = 3**, trình tự nhân đôi directory và split ra sao?
6. Sau khi chèn 0, 2, 4, 6, 8 với B = 2 và g ban đầu bằng 1, vì sao g trở thành 3?
7. Trong ví dụ, vì sao chèn thêm 1, 3, 5 chỉ tách nhóm ODD mà không làm g tăng thêm?
8. Khi xóa 8, điều kiện nào cho phép gộp bucket [0] với bucket [4]? Vì sao có thể thu nhỏ directory?
9. Nếu hai khóa khác nhau có **toàn bộ hash bằng nhau**, chỉ tăng global depth có giải quyết được va chạm không?
10. Tại sao chi phí lookup có thể gần O(1) trong mô hình bucket nhỏ, nhưng một lần split/doubling lại không O(1)?
11. Băm có thể mở rộng khác linear hashing ở vai trò directory và cách chọn bucket cần split thế nào?
12. Vì sao một hệ thống lưu dữ liệu lâu dài phải bảo đảm hàm băm ổn định qua lần khởi động hoặc lưu đủ metadata để tái ánh xạ?

**Ghi nhớ:** **Extendible hashing** dùng **directory gồm 2^g tham chiếu** để tìm các **bucket chứa khóa**. **Global depth g** cho biết số bit chỉ mục, **local depth d** cho biết số bit phân biệt từng bucket; một bucket có thể được nhiều directory entry cùng trỏ tới. Khi bucket đầy, **d < g thì tách tại chỗ**, còn **d = g thì phải nhân đôi directory rồi tách**. Sau xóa, có thể gộp **buddy cùng depth** nếu đủ chỗ và thu nhỏ directory khi các nửa tham chiếu tương ứng trùng nhau. Thiết kế đúng phải bảo toàn đường tìm, bội số tham chiếu, dung lượng bucket và hợp đồng khóa, đồng thời cân nhắc **chi phí directory, split, I/O và phân bố bit hash** thay vì chỉ nhìn vào truy vấn trung bình.
