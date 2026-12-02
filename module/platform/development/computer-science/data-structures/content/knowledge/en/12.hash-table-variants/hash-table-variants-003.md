# Băm hoàn hảo tối thiểu và đánh đổi khi tập khóa thay đổi

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Biến thể bảng băm

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **băm hoàn hảo (perfect hashing)** và **băm hoàn hảo tối thiểu (minimal perfect hashing, MPHF)** trên một tập khóa đã biết.
2. Phân biệt **không va chạm trên tập khóa S** với **kiểm tra một khóa bất kỳ có thuộc S**, và phân biệt “minimal” với “tốn ít bit nhất”.
3. Giải thích pha **xây chỉ mục tĩnh**, ánh xạ khóa tới vị trí, lưu payload và xác minh thành viên.
4. Phân tích hậu quả khi **thêm, xóa, đổi khóa** hoặc **chỉ cập nhật giá trị**, đặc biệt nguy cơ thay đổi chỉ số sau rebuild.
5. Thiết kế **MPHF nền tĩnh + bảng delta**, hợp nhất theo đợt và chuyển phiên bản nhất quán.
6. Chọn MPHF, bảng băm động, cây tìm kiếm hoặc mảng sắp xếp theo chi phí thời gian, bộ nhớ và đặc tính workload.

## 1. Vì sao cần băm hoàn hảo tối thiểu?

Giả sử một chương trình được phát hành cùng bộ từ điển gồm hàng triệu tên trường, mã thuật ngữ hoặc khóa cấu hình hợp lệ. Chương trình tra cứu hàng triệu lần, nhưng **tập tên hợp lệ gần như không đổi** cho đến khi có phiên bản từ điển mới.

Một hash map thông thường có thể tra cứu O(1) trung bình, song phải dự phòng dung lượng, xử lý va chạm và cập nhật cấu trúc khi khóa thay đổi. Với **tập khóa cố định và biết trước**, ta có thể làm nhiều việc hơn ở **pha xây dựng** để tạo một ánh xạ không va chạm trên chính tập khóa đó.

Mục tiêu điển hình:

- Mỗi khóa hợp lệ có một vị trí tra cứu **riêng**, không trùng khóa khác.
- Có thể đặt các giá trị tương ứng trong một **mảng n phần tử**.
- Sau khi xây, truy vấn có thể tính chỉ số rất nhanh.
- Metadata của hàm băm có thể được nén gọn bằng thuật toán thích hợp.

**Đánh đổi trung tâm:** MPHF hợp với tập khóa **tĩnh**. Khi tập khóa thêm/xóa thường xuyên, xây lại toàn bộ hoặc duy trì cấu trúc thay đổi bên cạnh có thể làm mất một phần lợi ích.

## 2. Định nghĩa perfect và minimal perfect

Cho **S** là một tập gồm **n khóa phân biệt**:

~~~text
S = {k0, k1, ..., k(n-1)}
n = |S|
h(k) = vị trí nguyên mà hàm băm gán cho khóa k
~~~

### 2.1. Perfect hashing

Hàm h là **perfect** trên S nếu hai khóa khác nhau trong S **không nhận cùng vị trí**:

~~~text
Với mọi x, y thuộc S:
    x != y  =>  h(x) != h(y)
~~~

Đây là tính **đơn ánh (injective)**. Nếu dùng miền chỉ số **0..m−1**, cần ít nhất **m ≥ n** để lưu n khóa mà không va chạm.

~~~text
S = {cam, tao, le, xoai}; n = 4

h(cam)  = 1
h(tao)  = 3
h(le)   = 5
h(xoai) = 6

Miền 0..6 có m = 7 vị trí:

Vị trí:  0    1    2    3    4    5    6
         .   cam   .   tao   .    le  xoai
~~~

Hàm trên **perfect** đối với S vì bốn khóa có bốn vị trí khác nhau. Nó chưa minimal vì có nhiều vị trí dư.

### 2.2. Minimal perfect hashing

Hàm băm hoàn hảo **tối thiểu** đưa S vào đúng **n vị trí**, thường là **0..n−1**:

~~~text
h : S -> {0, 1, ..., n-1}

x != y trong S => h(x) != h(y)
~~~

Vì có n khóa và n vị trí, tính đơn ánh còn kéo theo **song ánh (bijective)** giữa S và miền kết quả: mỗi vị trí được dùng đúng một lần.

~~~text
S = {cam, tao, le, xoai}; n = 4

h(cam)  = 2
h(tao)  = 0
h(le)   = 3
h(xoai) = 1

Vị trí:    0      1      2      3
Mảng:     tao    xoai    cam     le
~~~

**Thứ tự chỉ số không phải thứ tự chèn hay thứ tự từ điển.** Không có yêu cầu rằng khóa “cam” phải đứng trước “tao”.

### 2.3. Từ “minimal” nói về miền kết quả, không phải toàn bộ bộ nhớ

Phân biệt:

1. **Minimal perfect:** Chỉ có đúng n vị trí đích cho n khóa.
2. **Succinct/compact representation:** Mô tả hàm h chiếm ít **bit**.

Một MPHF có thể được ghi thành bảng tra cứu tường minh rất lớn và vẫn minimal theo định nghĩa. Các phương pháp MPHF chuyên dụng có thể nén **metadata của hàm** xuống vài bit/khóa, nhưng **payload, khóa xác minh, dữ liệu tạm khi xây và chi phí runtime** là các khoản khác.

## 3. Perfect trên S không đồng nghĩa nhận biết khóa ngoài S

Hãy nhớ định nghĩa chỉ xét **hai khóa đều thuộc S**. Nó **không bảo đảm** hàm h sẽ báo lỗi nếu người dùng hỏi một khóa không có trong tập xây dựng.

~~~text
Tập xây dựng:
    S = {cam, tao, le, xoai}

MPHF:
    h(cam)=2, h(tao)=0, h(le)=3, h(xoai)=1

Một khóa ngoài S:
    h(chuoi) có thể vẫn trả 0, 1, 2 hoặc 3.
~~~

Nếu h(chuoi) = 2 và chương trình trả ngay **values[2]**, nó có thể trả **giá trị của cam** cho chuoi, dù chuoi không hợp lệ.

> **MPHF là cơ chế gán vị trí không va chạm trên tập đã biết; chỉ số h(k) tự nó không chứng minh khóa k thuộc tập.**

### 3.1. Xác minh bằng khóa lưu

Một cách xây từ điển tra cứu **chính xác**:

~~~text
i = h(query)
if stored_keys[i] == query:
    return FOUND(values[i])
return NOT_FOUND
~~~

Cách này cần lưu các khóa hoặc thông tin có khả năng xác minh chính xác, nên tổng bộ nhớ **không chỉ** là số bit để mô tả MPHF.

### 3.2. Kiểm tra bằng fingerprint

Một số cấu trúc lưu **fingerprint f bit** thay vì toàn bộ khóa để giảm chi phí. Nếu khóa ngoài S trùng fingerprint của khóa tại h(query), hệ thống có thể **dương tính giả**.

Trong giả định về hash gần đồng đều, xác suất trùng fingerprint của một lần kiểm tra có thể cỡ **2^(-f)**. Đó không phải bảo đảm bằng 0; phân bố thực tế và đầu vào đối kháng có thể thay đổi rủi ro.

Với khóa nhạy cảm về tính đúng hoặc quyền truy cập, cần cơ chế xác minh thành viên **không cho phép trả nhầm**. Nếu tầng trước **bảo đảm query thuộc S**, có thể không cần kiểm tra thêm, nhưng tiền điều kiện phải được nêu rõ.

## 4. Phân biệt pha xây với pha truy vấn

~~~text
         PHA XÂY (ít lần hoặc offline)

Tập khóa S
    |
    v
Loại trùng và thống nhất cách biểu diễn khóa
    |
    v
Thuật toán dựng MPHF
    |
    +----> seed/metadata/đồ thị phụ của hàm h
    |
    v
Gắn payload đúng vị trí h(k)
    |
    v
Đóng gói phiên bản chỉ mục và dữ liệu

         PHA TRUY VẤN (nhiều lần)

query -> h(query) -> index -> kiểm tra thành viên -> value
~~~

**Pha xây** phải xem xét tất cả khóa, tìm cấu hình không va chạm, lưu metadata và sắp payload vào các vị trí đã chọn. Có thể cần nhiều bộ nhớ tạm hoặc thử nhiều cấu hình.

**Pha truy vấn** thường rất gọn: nhiều thiết kế MPHF cho phép tính vị trí với **O(1) phép tính/truy cập theo số khóa n**. Tuy vậy, nếu khóa dài L byte thì việc **đọc/băm khóa có thể mất O(L)**, và xác minh khóa chính xác cũng có thể mất O(L).

Nói “truy vấn MPHF O(1)” cần hiểu rõ: **hằng số theo n với mô hình xử lý khóa/so sánh đã nêu**, không phải không mất thời gian đọc khóa.

## 5. Trực giác xây MPHF và giới hạn của thử seed toàn cục

Các họ thuật toán chuyên dụng có thể dùng **chia bucket**, **đồ thị**, các hàm băm phụ và quy tắc gán chỉ số để tạo MPHF. Chúng đánh đổi thời gian xây, số bit/khóa, locality, khả năng chia nhóm và độ nhanh khi đánh giá.

### 5.1. Ví dụ thử seed cho tập nhỏ

Một cách dễ hiểu, nhưng **không phù hợp ở quy mô lớn**, là thử seed cho hàm băm:

~~~text
h_seed(k) = hash(seed, k) mod n

for seed = 0, 1, 2, ...:
    tính n vị trí ứng viên của tất cả khóa trong S
    nếu mọi vị trí đều khác nhau:
        chọn seed và dừng
~~~

Nếu n khóa rơi độc lập và gần đồng đều vào n ô, xác suất tất cả khác nhau trong **một lần thử** là:

~~~text
P(không va chạm) = n! / n^n
~~~

Giá trị này giảm rất nhanh khi n lớn, nên tìm một **seed toàn cục** bằng vét cạn không phải chiến lược thực tế cho hàng triệu khóa.

### 5.2. Các thuật toán thực tế tránh bài toán “may mắn toàn cục”

Một ý tưởng là **chia nhỏ tập khóa thành bucket**, tìm cấu hình cho từng bucket rồi phối hợp để các vùng chỉ số không chồng lên nhau. Hướng khác dùng cấu trúc đồ thị/hypergraph và các phép gán dựa trên cạnh để khôi phục chỉ số.

Không có một thuật toán hoặc cận thời gian xây áp dụng cho mọi MPHF. Một số họ thuật toán có thể xây **thời gian kỳ vọng gần O(n)** với giả định phù hợp; phương án khác dành thêm thời gian để giảm bộ nhớ mô tả hàm.

### 5.3. Những điều phải đo khi chọn thư viện

- Số khóa n và kích thước byte trung bình của một khóa.
- Bộ nhớ **đỉnh trong pha xây** và kích thước metadata sau xây.
- Thời gian xây và thời gian đánh giá h.
- Đầu vào có cần được chuẩn hóa hoặc sắp xếp trước không.
- Khả năng cố định seed để tái lập kết quả.
- Khả năng xây hàng loạt khi tập khóa đổi phiên bản.

## 6. Python minh họa MPHF trên tập khóa nhỏ

Lớp sau cố tình dùng phương án **thử seed toàn cục** để kiểm tra trực tiếp tính đơn ánh/minimal. Đây là **mô hình giáo dục**, không cạnh tranh hiệu năng hay bộ nhớ với thư viện MPHF chuyên dụng.

~~~python
import hashlib


class TinyStaticMPH:
    """Ví dụ cho tập rất nhỏ gồm các khóa str."""

    MAX_SEEDS = 50_000

    @staticmethod
    def _position(key, seed, n):
        digest = hashlib.blake2b(
            key.encode("utf-8"),
            digest_size=8,
            key=seed.to_bytes(8, "little"),
        ).digest()
        return int.from_bytes(digest, "little") % n

    def __init__(self, records):
        items = list(records.items())
        if not items:
            raise ValueError("requires at least one key")
        if any(not isinstance(k, str) for k, _ in items):
            raise TypeError("keys must be strings")

        n = len(items)
        keys = [k for k, _ in items]

        for seed in range(self.MAX_SEEDS):
            positions = [self._position(k, seed, n) for k in keys]
            if len(set(positions)) == n:
                break
        else:
            raise RuntimeError("no collision-free seed found")

        self._n = n
        self._seed = seed
        self._keys = [None] * n
        self._values = [None] * n

        for key, value in items:
            index = self._position(key, seed, n)
            self._keys[index] = key
            self._values[index] = value

    def index_for(self, key):
        if not isinstance(key, str):
            raise TypeError("query key must be str")
        return self._position(key, self._seed, self._n)

    def lookup(self, key):
        """Trả (found, value): value có thể là None."""
        index = self.index_for(key)
        if self._keys[index] == key:
            return True, self._values[index]
        return False, None


catalogue = TinyStaticMPH({
    "cam": 12,
    "tao": 5,
    "le": 3,
    "xoai": 8,
})

indexes = [catalogue.index_for(k)
           for k in ("cam", "tao", "le", "xoai")]
assert sorted(indexes) == [0, 1, 2, 3]
assert catalogue.lookup("cam") == (True, 12)
assert catalogue.lookup("xoai") == (True, 8)
assert catalogue.lookup("chuoi") == (False, None)
~~~

### Đọc kết quả đúng cách

Lớp này tìm một seed cho ánh xạ bốn khóa tới **bốn vị trí phân biệt**, nên thỏa định nghĩa MPHF cho tập khóa đã xây. Tuy nhiên:

- **_keys** lưu toàn bộ khóa để kiểm tra thành viên, không phải metadata súc tích.
- Truy vấn khóa lạ vẫn có **index_for** hợp lệ nhưng **lookup** phải kiểm tra khóa ở ô đó.
- Vòng tìm seed có thể thất bại ở tập lớn, đúng như phân tích xác suất.
- **hashlib.blake2b** được dùng để mô phỏng hash ổn định trong ví dụ; nó không biến phương pháp vét cạn thành thuật toán MPHF production.

Nếu giá trị thực của khóa là **None**, việc trả kết quả **(True, None)** vẫn khác **(False, None)**. Hợp đồng này tránh đánh đồng giá trị None với trạng thái không tìm thấy.

## 7. Chi phí phải được đánh giá trên toàn bộ từ điển

Một ứng dụng dùng MPHF thường có ít nhất bốn khoản chi phí:

| Thành phần | Cần lưu/triển khai gì? | Câu hỏi đánh giá |
| --- | --- | --- |
| **Dựng MPHF** | Thuật toán xây h từ toàn bộ tập S | Thời gian và RAM tạm có chấp nhận được? |
| **Metadata của h** | Seed, bảng phụ hoặc biểu diễn đồ thị | Mất bao nhiêu bit trên mỗi khóa? |
| **Payload** | Mảng values tại vị trí h(k) | Mỗi giá trị chiếm bao nhiêu byte? |
| **Kiểm tra membership** | Khóa gốc, fingerprint hoặc cơ chế khác | Cần chính xác tuyệt đối hay chấp nhận xác suất sai? |

Một số thư viện tạo MPHF với **vài bit metadata trên mỗi khóa**, nhưng con số đó **không bao gồm toàn bộ payload**. Ví dụ nếu có 1 triệu giá trị, mỗi giá trị 8 byte, mảng payload riêng đã cần xấp xỉ **8.000.000 byte** (khoảng 7,63 MiB), chưa kể metadata và dữ liệu dùng để xác minh khóa.

### Chi phí xây dựng

Nếu một thuật toán có thời gian dựng O(n) kỳ vọng trên một lớp đầu vào, điều ấy **không suy ra** mọi thuật toán MPHF đều O(n), và cũng không suy ra chi phí pha xây bằng chi phí của **một lookup**.

Khi build, bộ nhớ đỉnh có thể bao gồm:

~~~text
Tập khóa đầu vào
    + workspace của thuật toán
    + seed/metadata MPHF đang xây
    + payload được sắp theo h mới
    + bản chỉ mục cũ nếu vẫn phục vụ truy vấn
~~~

Chi phí bộ nhớ lúc build có thể lớn hơn nhiều so với kích thước MPHF cuối cùng.

### Chi phí truy vấn

Với nhiều thiết kế, số bước tính index có thể O(1) **theo n**. Tuy nhiên, băm một khóa dài L byte có thể mất O(L); so sánh khóa đầy đủ với khóa lưu cũng có thể mất O(L). Đầu ra cuối cùng phụ thuộc cả:

~~~text
T_lookup = T_hash(key) + T_evaluate_MPHF
         + T_verify_membership + T_read_payload
~~~

Nếu đầu vào đã được một tầng khác bảo đảm thuộc S, phép xác minh có thể được loại bỏ theo hợp đồng riêng. Nếu nhận đầu vào tùy ý, đừng bỏ bước xác minh rồi coi kết quả vẫn là dictionary chính xác.

## 8. Thêm, xóa, đổi khóa và sửa giá trị có cùng tác động không?

Giả sử MPHF ban đầu:

~~~text
S0 = {A, B, C}
h0(A) = 1
h0(B) = 2
h0(C) = 0

Miền kết quả: {0, 1, 2}
~~~

### 8.1. Thêm một khóa mới D

Sau khi thêm D, tập khóa có **4 phần tử phân biệt**, nhưng hàm h0 vẫn trả về chỉ số trong **3 ô**.

**Nguyên lý Dirichlet (pigeonhole principle):** Không thể gán 4 khóa phân biệt vào 3 vị trí mà mọi khóa đều có vị trí riêng.

~~~text
S1 = {A, B, C, D}
|S1| = 4

Nếu vẫn chỉ có 3 vị trí 0, 1, 2:
    Ít nhất một cặp khóa trùng vị trí.
~~~

Muốn có MPHF trên S1, phải **mở rộng miền kết quả và thiết kế một ánh xạ phù hợp**, hoặc giữ h0 làm chỉ mục nền và đặt D vào một **cấu trúc bổ sung**. Không thể coi h0 nguyên trạng vẫn là MPHF cho cả bốn khóa.

### 8.2. Xóa khóa C

Nếu chỉ giữ A và B, h0 vẫn **đơn ánh trên tập con**, vì không khóa nào đổi vị trí hay va chạm:

~~~text
h0(A) = 1
h0(B) = 2
~~~

Nhưng tập mới có **2 khóa** và miền mới của một MPHF chuẩn sẽ là **0..1**. Hàm cũ đang dùng vị trí 2, nên **không minimal theo miền mới**.

Đừng khái quát thành “mọi lần xóa chắc chắn làm mất tính minimal”: nếu chỉ xóa phần tử được gán chỉ số cuối n−1, ảnh của tập còn lại có thể tình cờ là 0..n−2. Kết luận tổng quát là **xóa không bảo đảm giữ tính tối thiểu**, dù vẫn giữ tính đơn ánh trên tập con.

### 8.3. Đổi tên khóa C thành D

Đổi bytes/biểu diễn của khóa là thay đổi **tập S**. h0 có thể tình cờ đưa D vào vị trí cũ của C, nhưng **không có bảo đảm perfect cho tập mới** nếu chưa xây hoặc kiểm tra lại. Các quy tắc chuẩn hóa Unicode, phân biệt chữ hoa/chữ thường và định nghĩa khóa bằng nhau cũng phải nhất quán.

### 8.4. Chỉ cập nhật payload

Nếu **không đổi tập khóa**, h0 vẫn là MPHF:

~~~text
Trước: values[h0(A)] = 10
Sau:   values[h0(A)] = 99
~~~

Không cần xây lại hàm chỉ vì giá trị thay đổi. Đây là khác biệt quan trọng giữa **khóa** và **payload**. Trong hệ thống có nhiều người đọc/ghi đồng thời, phải bảo đảm việc thay giá trị tuân thủ chính sách nhất quán; MPHF không tự giải quyết transaction.

### Tóm tắt tác động

| Thay đổi | Bảo đảm không va chạm trên tập sống | Còn minimal không? | Cách xử lý thông dụng |
| --- | --- | --- | --- |
| Chỉ sửa value của khóa cũ | Vẫn giữ | Vẫn giữ | Cập nhật payload đúng ô |
| Thêm khóa mới | Hàm cũ không thể bao quát tập mới nếu miền vẫn n ô | Không | Rebuild hoặc delta |
| Xóa khóa | Hạn chế h cũ vẫn đơn ánh | Không bảo đảm | Đánh dấu xóa, rebuild theo đợt |
| Đổi khóa | Không được bảo đảm trên tập mới | Không được bảo đảm | Coi là xóa + thêm |

## 9. Cảnh báo: chỉ số MPHF không phải ID bền vững

Một MPHF mới xây trên tập S khác có thể **gán lại vị trí của mọi khóa cũ**, ngay cả khi không làm thay đổi giá trị nghiệp vụ.

~~~text
Phiên bản v1 với {A,B,C}:
    A -> 1, B -> 2, C -> 0

Phiên bản v2 với {A,B,C,D}:
    A -> 3, B -> 0, C -> 2, D -> 1
~~~

Cả hai phiên bản đều có thể là MPHF hợp lệ. Nhưng **h_v1(A) != h_v2(A)**.

### Ba khái niệm cần tách biệt

- **Khóa nghiệp vụ:** Ví dụ mã sản phẩm A, ổn định theo hợp đồng của ứng dụng.
- **ID công khai:** Nếu cần, được cấp và quản lý theo quy tắc riêng, không phụ thuộc tình cờ vào vị trí nội bộ.
- **Chỉ số MPHF:** Một vị trí tra cứu trong **phiên bản chỉ mục hiện tại**.

Nếu tệp bên ngoài lưu “ID của A là 1” vì h_v1(A)=1, sau khi rebuild thông tin ấy có thể trở thành sai. Nếu thật sự cần ID bền vững, có thể lưu ID làm **payload tại values[h(k)]**; index chỉ phục vụ truy cập đến ID.

### Không chỉ xây lại h, phải sắp lại values

Giả sử mảng values của phiên bản v1 được sắp theo h_v1. Khi đổi sang h_v2:

~~~text
Với mỗi khóa k còn sống:
    new_values[h_v2(k)] = value_of(k)
~~~

Nếu chỉ cập nhật hàm băm mà giữ nguyên mảng values, lookup có thể tính đúng vị trí mới nhưng **đọc nhầm giá trị của khóa khác**.

Tập giá trị, dữ liệu xác minh thành viên và metadata MPHF cần được xem như **một phiên bản nhất quán**.

## 10. Ba cách thích ứng với tập khóa động

| Chiến lược | Ý tưởng | Lợi ích | Chi phí / giới hạn |
| --- | --- | --- | --- |
| **Rebuild toàn bộ** | Tạo MPHF mới trên tập sống mới | Giữ chỉ mục tĩnh gọn, không cần overlay dài hạn | Tốn build, RAM tạm, có thể đổi mọi chỉ số |
| **MPHF nền + bảng delta** | Dùng MPHF cho phần bất biến, hash map cho các thay đổi | Cập nhật nhỏ nhanh, trì hoãn rebuild | Tra thêm tầng, quản lý xóa và đồng bộ phiên bản |
| **Dùng cấu trúc động** | Hash map, cây tìm kiếm hoặc cấu trúc khác | Thêm/xóa tự nhiên theo hợp đồng | Có thể tốn metadata/dung lượng hơn MPHF tĩnh |

### 10.1. Xây lại theo đợt

Phù hợp với dữ liệu phát hành theo phiên bản:

~~~text
Tập khóa mới S_new
    |
    v
Xây h_new không va chạm trên S_new
    |
    v
Đặt lại payload theo h_new
    |
    v
Xác minh và công bố phiên bản mới
~~~

Không nhất thiết phải ngừng toàn bộ truy vấn trong lúc build: hệ thống có thể tiếp tục phục vụ bằng bản cũ nếu thiết kế cho phép. Tuy nhiên, cần **chuyển cả hàm băm và mảng dữ liệu đồng thời** khi bản mới sẵn sàng.

### 10.2. MPHF nền + delta

Phù hợp khi hầu hết khóa giữ nguyên và chỉ một phần nhỏ thay đổi:

~~~text
                   lookup(k)
                       |
                       v
                 Có trong updates?
                   /          \
                 Có          Không
                 |             |
                 v             v
             Giá trị mới    Có trong deleted?
                              /          \
                            Có          Không
                            |             |
                            v             v
                        NOT_FOUND      Base MPHF
                                          |
                                          v
                                  Xác minh khóa và đọc value
~~~

**Updates** có thể chứa khóa mới và giá trị ghi đè cho khóa nền. **Deleted** ghi nhận các khóa ở base đã bị xóa về mặt logic, để lookup không nhìn thấy bản cũ.

### 10.3. Cấu trúc động hoàn toàn

Nếu rất nhiều khóa đến rồi biến mất mỗi giây, MPHF tĩnh có thể không thích hợp làm cấu trúc chính. Một **hash map động** có thể hỗ trợ thêm/xóa O(1) kỳ vọng với tải được kiểm soát. **Cây cân bằng** thuận lợi nếu cần thứ tự theo khóa. **Trie** có thể thích hợp cho truy vấn tiền tố.

Các thiết kế **dynamic perfect hashing** là một lĩnh vực riêng và có thể hỗ trợ cập nhật với những bảo đảm/đánh đổi cụ thể. Điều đó **không có nghĩa** mọi MPHF tĩnh tự hỗ trợ insert/delete mà không đổi miền chỉ số hoặc metadata.

## 11. Thiết kế overlay: xử lý đúng upsert, delete và lookup

Giả sử:

~~~text
base:
    A -> 10
    B -> 20
    C -> 30

updates = {}        # Key -> value mới, kể cả khóa chỉ có trong delta.
deleted = set()     # Các khóa base bị che khỏi góc nhìn logic.
~~~

### Lookup

~~~text
lookup(k):
    if k in updates:
        return FOUND(updates[k])
    if k in deleted:
        return NOT_FOUND
    return base.lookup_exact(k)
~~~

Không dùng biểu thức kiểu **updates.get(k) is None** để xác định k vắng mặt: **None có thể là giá trị hợp lệ**. Cần dùng membership hoặc kiểu kết quả tách **found** và **value**.

### Upsert

~~~text
upsert(k, value):
    deleted.discard(k)
    updates[k] = value
~~~

Nếu k là khóa mới, nó chỉ nằm trong delta. Nếu k đã có ở base, updates sẽ **ghi đè** giá trị. Nếu k vừa bị xóa, thao tác này **phục hồi** k.

### Delete

~~~text
delete(k):
    nếu k không tồn tại theo góc nhìn logic:
        báo NOT_FOUND hoặc bỏ qua theo hợp đồng

    updates.pop(k, nếu có)

    nếu base có k:
        deleted.add(k)
    ngược lại:
        deleted.discard(k)
~~~

Nếu k chỉ từng có trong updates mà **không có ở base**, xóa khỏi updates là đủ. Nếu k có trong base, cần tombstone **deleted** để lần lookup sau không thấy lại bản nền.

### Theo dõi ví dụ

~~~text
Base:
    A -> 10
    B -> 20
    C -> 30

Thao tác:
    upsert(D, 40)
    upsert(B, 99)
    delete(C)
    delete(D)

Sau đó:
    updates = {B: 99}
    deleted = {C}

lookup(A) -> 10
lookup(B) -> 99
lookup(C) -> NOT_FOUND
lookup(D) -> NOT_FOUND
~~~

Đây là mô hình đơn luồng, một lớp overlay. Với hệ thống thực tế, phải bổ sung chính sách đồng thời, lưu bền, lỗi ghi, phiên bản dữ liệu và cách hợp nhất.

## 12. Tái xây khi nào và hợp nhất thế nào cho an toàn?

Một số tín hiệu để rebuild:

- **Số khóa trong updates/deleted** hoặc tỷ lệ delta so với tập nền vượt ngưỡng đã đo.
- **Số tầng overlay** khiến một lookup phải kiểm tra nhiều nguồn.
- **Chi phí bộ nhớ** của delta lớn, hoặc cần đóng gói phiên bản mới.
- **Thời gian từ lần build trước** và lịch phát hành dữ liệu.
- **Yêu cầu độ trễ** và khả năng dành tài nguyên cho xây chỉ mục mới.

Ví dụ base có **1.000.000 khóa** và delta có **20.000 mục thay đổi**, tỷ lệ là **2%**. Con số ấy **không tự chứng minh** phải rebuild: lựa chọn phụ thuộc thời gian build, khả năng lưu hai bản, tần suất cập nhật và đặc tính tra cứu.

### Quy trình hợp nhất

1. **Chụp snapshot nhất quán** của base và delta tại một phiên bản hoặc thời điểm xác định.
2. Xây **tập khóa sống**: lấy các khóa base chưa bị xóa, áp dụng updates và loại những khóa deleted.
3. Dựng **MPHF mới h_new** trên tập khóa phân biệt của snapshot.
4. **Sắp lại mảng payload** theo h_new, tạo dữ liệu kiểm tra membership tương ứng.
5. **Xác minh**: mỗi khóa hợp lệ có một chỉ số riêng và đúng giá trị; khóa xóa/khóa lạ không bị nhận nhầm.
6. Công bố **h_new + values mới + dữ liệu xác minh** như **một phiên bản thống nhất**, tránh ghép file của hai bản.
7. Các ghi xảy ra **trong lúc build** phải được giữ trong delta mới hoặc phát lại theo log/version; không được làm mất thay đổi sau snapshot.
8. Chỉ thu hồi bản cũ khi **không còn truy vấn** cần dùng nó.

### Chi phí thời gian và bộ nhớ lúc chuyển phiên bản

Một lần hợp nhất có thể cần:

~~~text
Chỉ mục nền cũ đang chạy
  + bảng delta
  + khóa và workspace dùng xây
  + chỉ mục mới và mảng values mới
~~~

Vì vậy, hệ thống có thể dùng MPHF rất gọn trong trạng thái ổn định nhưng vẫn cần **RAM đỉnh lớn** khi rebuild.

## 13. Tính tái lập, chuẩn hóa khóa và khả năng dùng chỉ mục qua phiên bản

Khi lưu MPHF ra tệp hoặc nạp trong nhiều tiến trình, **tập khóa logic** và **biểu diễn byte** phải thống nhất.

### 13.1. Khóa giống nhau về hiển thị chưa chắc giống nhau về byte

Ví dụ ký tự có dấu có thể được mã hóa thành:

~~~text
"é" = U+00E9
"é" = U+0065 + U+0301
~~~

Hai chuỗi có thể trông giống nhau nhưng khác dãy code point/byte nếu chưa chuẩn hóa Unicode. Nếu một hệ thống xây chỉ mục với biểu diễn A, còn truy vấn chuyển sang biểu diễn B, h có thể trả vị trí khác.

**Cần xác định trước khi xây:**

- Mã hóa chuỗi (chẳng hạn UTF-8).
- Có chuẩn hóa Unicode NFC/NFD hay không.
- Chữ hoa và chữ thường có được xem là cùng khóa?
- Khoảng trắng đầu/cuối, dấu phân cách và các ký tự đặc biệt được giữ hay chuẩn hóa?
- Một khóa có thể đổi trong quá trình lưu không?

### 13.2. Metadata và seed là thành phần của phiên bản

Một số runtime sử dụng hash được ngẫu nhiên hóa giữa các tiến trình. Không nên dùng kết quả **hash() nội bộ không cam kết ổn định** làm định dạng lưu trữ mà không có quy tắc cụ thể.

Gói chỉ mục cần đủ thông tin để cùng một khóa cho cùng kết quả khi nạp lại: thuật toán hash, seed, metadata MPHF và phiên bản định dạng.

### 13.3. Khả năng tái lập build

Ngay cả khi **tập S không đổi**, hai lần chạy thuật toán xây ngẫu nhiên hóa có thể tạo **hai MPHF khác nhau**, đều đúng. Nếu yêu cầu file kết quả giống từng byte hoặc chỉ số của khóa không đổi giữa hai build, cần cố định quy trình, thứ tự/chuẩn hóa đầu vào, seed, phiên bản công cụ và các tham số liên quan.

Quan trọng hơn, nếu không cần chỉ số nội bộ ổn định, chỉ cần **mỗi gói h + values luôn đi đôi** và được nạp như một phiên bản nhất quán.

## 14. So sánh MPHF với các cấu trúc dữ liệu khác

Gọi **n** là số khóa và **L** là độ dài khóa. Các cận trong bảng là mô hình thường gặp; chi phí xử lý byte của khóa và chất lượng hash có thể làm thay đổi kết quả thực tế.

| Cấu trúc | Lookup | Thêm/xóa khóa | Thứ tự duyệt | Tình huống hợp lý |
| --- | --- | --- | --- | --- |
| **MPHF tĩnh + mảng** | Thường O(1) theo n để tính index; thêm chi phí băm/xác minh khóa | Không hỗ trợ trực tiếp bằng h cũ trong miền n ô | Không tự bảo đảm | Tập khóa cố định, rất nhiều lookup |
| **Hash map động** | O(1) kỳ vọng với hash tốt/tải hợp lý | O(1) kỳ vọng; có lần rehash đắt | Tùy container | Tập khóa thay đổi thường xuyên |
| **Cây tìm kiếm cân bằng** | O(log n) phép so sánh | O(log n) phép so sánh | Theo comparator | Tra cứu cùng truy vấn khóa có thứ tự |
| **Mảng khóa sắp xếp** | O(log n) so sánh với binary search | Thường O(n) do dịch chuyển | Tăng/giảm theo khóa | Tập tĩnh, cần thứ tự, tối ưu locality |
| **Trie/cây tiền tố** | Thường phụ thuộc độ dài khóa/biểu diễn | Có thể cập nhật theo nhánh | Hỗ trợ bài toán tiền tố | Autocomplete, tra tiền tố |

Nếu mỗi lần so sánh chuỗi tốn tới O(L), binary search có thể tốn tới **O(L log n)** trong trường hợp chung. MPHF cũng cần băm khóa và có thể so sánh chuỗi ở bước xác minh: cần tính đầy đủ chi phí, không nhìn riêng số phép truy cập metadata.

### MPHF có bảo đảm tính thành viên hơn hash map thường không?

Không tự động. **Hash map thông thường** dùng cả hash và so sánh khóa để xác định thành viên. **MPHF trần** đưa một khóa bất kỳ tới một index và chỉ bảo đảm không va chạm với các khóa thuộc S; nếu muốn dictionary chính xác thì cần lưu hoặc suy ra bằng chứng thành viên.

### MPHF có cho duyệt khóa theo thứ tự tăng dần không?

Không. Chỉ số MPHF có thể là một hoán vị tùy ý của 0..n−1. Nếu cần duyệt khóa tăng dần thường xuyên, **cây tìm kiếm có thứ tự** hoặc **mảng khóa đã sắp xếp** có thể dễ đáp ứng hơn. Có thể dùng MPHF để lookup và một cấu trúc khác để xuất có thứ tự, đổi lại bộ nhớ và công duy trì.

## 15. Tình huống lựa chọn thực tế

### 15.1. Danh mục từ khóa đóng gói cùng phần mềm

Một công cụ phân tích cú pháp nhận một tập tên lệnh có định nghĩa cố định theo phiên bản. Tập khóa rất ít thay đổi, nhưng thao tác tra cứu diễn ra thường xuyên.

**Phương án:** Xây MPHF offline, lưu mảng thông tin lệnh theo h(k), nạp read-only khi chạy. Nếu đầu vào đến từ người dùng, vẫn cần kiểm tra khóa hợp lệ hoặc bảo đảm membership ở tầng phân tích.

### 15.2. Từ điển sản phẩm phát hành hằng tuần

Có vài triệu mã sản phẩm, mỗi tuần thay đổi 1% tập khóa và tra cứu rất nhiều. Nếu xây MPHF mới vào đêm cuối tuần là chấp nhận được, **rebuild theo phiên bản** có thể phù hợp.

Nếu cập nhật cần thấy ngay, có thể đặt thay đổi trong **hash map delta** rồi hợp nhất ở kỳ tiếp theo.

### 15.3. Tài khoản người dùng thay đổi liên tục

Tài khoản được tạo, đổi tên và xóa mỗi giây. Độ đúng của lookup và cập nhật quan trọng hơn việc giảm vài bit metadata cho tập khóa tĩnh.

**Phương án:** Hash map động hoặc hệ thống chỉ mục phục vụ cập nhật trực tiếp thường là lựa chọn thực tế hơn một MPHF phải rebuild liên tục.

### 15.4. Bảng mã có khóa tĩnh nhưng giá trị thay đổi

Các khóa mã nghiệp vụ đã cố định, nhưng giá trị đi kèm là số đếm truy cập được cập nhật liên tục.

**Phương án:** MPHF giữ nguyên để xác định vị trí mảng đếm. Chỉ cập nhật **values[h(k)]**; nếu đa luồng, cần cơ chế cập nhật nguyên tử hoặc đồng bộ theo hợp đồng.

### 15.5. Cần duyệt dải khóa hoặc truy vấn tiền tố

Bài toán yêu cầu “liệt kê tất cả mã từ A đến M” hoặc “tìm mọi khóa bắt đầu bằng abc”.

**Phương án:** Cân nhắc mảng có thứ tự, cây cân bằng hoặc trie, vì MPHF không tự tổ chức dữ liệu theo thứ tự từ điển hay tiền tố.

## 16. Những ngộ nhận thường gặp

1. **“Perfect nghĩa là không bao giờ có va chạm với bất kỳ khóa nào.”** Sai: bảo đảm chỉ trên tập S được dùng để xây.
2. **“Minimal nghĩa là toàn bộ từ điển dùng ít bit nhất có thể.”** Sai: minimal nói về miền vị trí đúng n ô.
3. **“Một MPHF tự động cho biết khóa có thuộc S không.”** Sai: khóa lạ vẫn có thể nhận một chỉ số hợp lệ.
4. **“Đã có MPHF thì không cần lưu giá trị.”** Sai nếu ứng dụng phải trả payload; mảng values vẫn cần được lưu.
5. **“MPHF tra nhanh nên chắc chắn xây cũng nhanh.”** Sai: chi phí build phụ thuộc thuật toán, dữ liệu và cấu hình.
6. **“Chỉ cần thử một seed toàn cục cho hàng triệu khóa.”** Không thực tế trong mô hình thử ngẫu nhiên vào đúng n ô.
7. **“Thêm khóa thứ n+1 vẫn không va chạm khi chỉ có n vị trí.”** Sai theo nguyên lý Dirichlet.
8. **“Xóa một khóa nhất định phá tính perfect.”** Sai: h vẫn đơn ánh trên tập con, nhưng không còn bảo đảm minimal.
9. **“Thay value của khóa cũ buộc phải rebuild.”** Sai: tập khóa không đổi thì h vẫn hợp lệ.
10. **“Chỉ số của khóa cũ chắc chắn giữ nguyên sau rebuild.”** Sai: h mới có thể là hoán vị khác.
11. **“Có thể đổi metadata MPHF trước rồi đổi values sau.”** Nguy hiểm: lookup có thể đọc giá trị sai khóa giữa hai phiên bản.
12. **“Dùng delta thì không cần dấu xóa.”** Sai: xóa khóa nền phải được che khỏi base lookup.
13. **“Fingerprint không thể va chạm.”** Sai: nó có thể tạo dương tính giả theo xác suất.
14. **“O(1) lookup nghĩa là không tốn công đọc khóa dài.”** Sai: băm và xác minh có thể phụ thuộc L.
15. **“MPHF luôn tốt hơn cây hoặc hash map động.”** Sai: còn phụ thuộc tần suất thay đổi khóa, thứ tự duyệt, tiền tố, build time và RAM đỉnh.
16. **“Cùng S thì hai lần build ra cùng h.”** Không nhất thiết, nếu thuật toán/seed không được cố định.

## 17. Kiểm thử và checklist triển khai

### 17.1. Bất biến cần kiểm tra

Với một bản MPHF cho tập S:

~~~text
1. n = số khóa PHÂN BIỆT.
2. Với mọi k trong S: 0 <= h(k) < n.
3. Với mọi x != y trong S: h(x) != h(y).
4. Ảnh của S là đầy đủ {0, ..., n-1}.
5. Với mọi k trong S: values[h(k)] thuộc đúng k.
6. Khóa không thuộc S không được trả nhầm nếu API cam kết lookup chính xác.
7. Metadata, values, khóa/fingerprint xác minh thuộc cùng phiên bản.
~~~

### 17.2. Bộ kiểm thử nhỏ

**Kiểm thử xây:**

- Tập một khóa: h(k) phải là 0.
- Nhiều khóa phân biệt: mọi vị trí 0..n−1 xuất hiện đúng một lần.
- Khóa trùng ở đầu vào: phải quy định loại trùng hay báo lỗi trước khi xây.
- Tập rỗng: đặc tả rõ trường hợp không có khóa; lớp Python minh họa ở phần 6 chọn báo lỗi.
- Khóa Unicode có biểu diễn khác nhau: kiểm tra chuẩn hóa nhất quán.

**Kiểm thử truy vấn:**

- Mọi khóa hợp lệ trả đúng value.
- Khóa lạ không được nhận nhầm như khóa hợp lệ.
- Value bằng None vẫn phân biệt được với NOT_FOUND.
- Khóa dài được băm và so sánh đúng.

**Kiểm thử thay đổi và phiên bản:**

- Sửa value khi giữ nguyên S không làm đổi kết quả h.
- Thêm khóa mới bằng delta vẫn tra được.
- Xóa khóa chỉ có trong delta làm khóa biến mất.
- Xóa khóa nằm trong base được che đúng, không “hiện lại”.
- Xóa rồi thêm lại khóa ở base cho giá trị mới.
- Rebuild trên snapshot mới cho ánh xạ không va chạm và payload đúng vị trí.
- Truy vấn trong lúc chuyển bản không bị dùng metadata của phiên bản này với values của phiên bản khác.

### 17.3. Tại sao kiểm thử chỉ số không đủ?

Nếu chỉ assert mỗi khóa có index khác nhau, chương trình vẫn có thể **trả sai payload** do dùng mảng values của lần build cũ. Vì vậy, phải xác minh **toàn bộ cặp khóa–giá trị**, không chỉ tập chỉ số.

### 17.4. Checklist quyết định

1. **Tập khóa ổn định đến mức nào?** Nhiều giờ, nhiều tháng hay thay đổi mỗi giây?
2. **Truy vấn là thành viên chắc chắn hay khóa tùy ý?** Có cần xác minh exact membership?
3. **Chỉ số có được lộ ra ngoài không?** Nếu có, cần cơ chế ID ổn định riêng.
4. **Payload và phần mô tả hàm chiếm bao nhiêu RAM?** Có đủ RAM xây và giữ hai phiên bản không?
5. **Có thể xây offline hay theo đợt không?** Nếu không, cân nhắc cấu trúc động.
6. **Có cần thứ tự/tìm khoảng/tìm tiền tố không?** Nếu có, MPHF thuần có thể không đủ.
7. **Có thể chuyển bản mới nhất quán không?** Ghi trong lúc build sẽ được áp dụng lại thế nào?

## 18. Tự kiểm tra

**Câu 1.** Cho S = {A, B, C}, h(A)=1, h(B)=3, h(C)=4 trên miền 0..4. Hàm này perfect không? Minimal không?

**Câu 2.** Nếu S có n=5 khóa, miền kết quả chuẩn của MPHF 0-based là gì?

**Câu 3.** Tại sao h(k) trả về chỉ số hợp lệ không chứng minh k thuộc S?

**Câu 4.** Nếu h(cam)=2 và h(chuoi)=2, nhưng chuoi không thuộc S, điều đó có vi phạm perfect hashing trên S không?

**Câu 5.** Ngoài metadata MPHF, nêu hai loại dữ liệu có thể cần lưu để tạo dictionary tra cứu chính xác.

**Câu 6.** Vì sao thử nhiều seed toàn cục với hash(seed,k) mod n không phải phương án hiệu quả cho n lớn?

**Câu 7.** MPHF có miền 0..99 trên 100 khóa. Có thể ánh xạ không va chạm cho 101 khóa bằng đúng hàm và miền cũ không?

**Câu 8.** Sau khi xóa một khóa, h cũ có còn đơn ánh trên tập còn lại không? Có chắc minimal không?

**Câu 9.** Chỉ cập nhật value của một khóa đã tồn tại có cần xây lại h không?

**Câu 10.** Xây lại MPHF có thể đổi điều gì ở các khóa cũ? Mảng values cần làm gì?

**Câu 11.** Tại sao xóa khóa B của base cần tombstone trong overlay dù đã xóa B khỏi updates?

**Câu 12.** Tại sao xóa khóa D chỉ tồn tại trong delta có thể không cần tombstone?

**Câu 13.** Vì sao ứng dụng tra cứu bộ mã chuẩn bất biến rất thường xuyên có thể hưởng lợi từ MPHF?

**Câu 14.** Một hệ thống thêm/xóa tài khoản liên tục không thể rebuild. Lựa chọn thay thế nào phù hợp?

**Câu 15.** Tại sao metadata MPHF và values phải được công bố như cùng một phiên bản?

**Câu 16.** Phát biểu “lookup MPHF O(1)” có thể bỏ qua tham số đầu vào quan trọng nào?

**Câu 17.** Fingerprint f bit có bảo đảm phát hiện tuyệt đối mọi khóa ngoài S không?

**Câu 18.** Khi cần duyệt khóa theo thứ tự tăng dần thường xuyên, cấu trúc nào có thể thuận lợi hơn MPHF thuần?

<details>
<summary>Gợi ý đáp án</summary>

1. **Perfect** vì ba khóa có ba vị trí khác nhau; **không minimal** trên miền năm vị trí.
2. Các vị trí **0, 1, 2, 3, 4**, mỗi vị trí ứng với đúng một khóa.
3. Bảo đảm chỉ áp dụng cho **khóa thuộc S**; khóa khác vẫn có thể nhận index 0..n−1.
4. **Không**, vì chuoi không thuộc tập khóa mà perfect được định nghĩa trên đó.
5. **Payload** và **khóa/fingerprint để xác minh thành viên**, bên cạnh metadata/runtime.
6. Xác suất không va chạm là **n!/n^n** trong mô hình băm đều, rất nhỏ khi n lớn.
7. **Không**; 101 khóa phân biệt vào 100 vị trí phải có va chạm.
8. H vẫn **đơn ánh trên tập con**; không chắc **minimal** trên tập mới.
9. **Không**, miễn tập khóa và quy tắc đánh giá h không đổi.
10. **Vị trí của khóa cũ có thể đổi**; phải gán lại payload theo **h_new(k)**.
11. Nếu không che, lookup sẽ rơi xuống base và tìm lại bản ghi B đã xóa.
12. Vì D chưa nằm trong base; xóa khỏi updates là đủ để không còn bản ghi sống.
13. Chi phí xây một lần được phân bổ trên nhiều lookup, metadata của hàm có thể gọn.
14. **Hash map động** là lựa chọn đơn giản thường phù hợp.
15. Dùng h_new với values cũ có thể trả **giá trị của khóa khác**.
16. **Độ dài khóa L** và chi phí băm/so sánh các byte.
17. **Không**; fingerprint có thể trùng, dẫn đến dương tính giả.
18. **Cây tìm kiếm cân bằng theo comparator** hoặc **mảng khóa sắp xếp** có thể thích hợp hơn.

</details>

## Ghi nhớ

**Perfect hashing** bảo đảm **không va chạm trên một tập khóa đã biết**; **minimal perfect hashing (MPHF)** gán n khóa phân biệt vào đúng n vị trí 0..n−1, là song ánh trên tập khóa. Từ “minimal” chỉ nói về **miền vị trí**, không đồng nghĩa mô tả hàm có kích thước bit nhỏ nhất; **một chỉ số h(k) hợp lệ cũng không chứng minh k thuộc tập**.

MPHF phù hợp khi **tập khóa tĩnh, số lần lookup lớn và chấp nhận chi phí xây offline**. Khi tập khóa thay đổi, cần xét **xây lại**, **overlay với bảng băm động**, hoặc chuyển sang **cấu trúc hỗ trợ cập nhật trực tiếp**. Luôn quản lý chính xác membership, payload, chỉ số thay đổi sau rebuild và sự nhất quán giữa các phiên bản; lựa chọn cấu trúc dựa vào yêu cầu thời gian, bộ nhớ và bất biến của toàn bộ vòng đời dữ liệu.
