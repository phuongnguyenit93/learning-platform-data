# Bảng băm, hàm băm, va chạm và tra cứu theo khóa

Một hệ thống quản lý sinh viên cần trả hồ sơ theo mã `student_id`. Nếu lưu hồ sơ trong danh sách và lần lượt so sánh từng mã, truy vấn có thể phải đọc hết \(n\) bản ghi. Nhưng nếu có một **bảng băm** (*hash table*) ánh xạ mã sinh viên tới hồ sơ, việc tìm theo khóa thường chỉ cần một số thao tác nhỏ, không tăng tuyến tính theo số lượng bản ghi khi những giả định thích hợp về hàm băm và hệ số tải được giữ.

Cách làm ấy đặt ra nhiều câu hỏi: làm thế nào một chuỗi như `"SV1024"` dẫn đến vị trí lưu trữ? Nếu hai khóa khác nhau được đưa về cùng một vị trí thì sao? Tại sao việc xóa không đơn giản là xóa một ô? Khi nào hiệu năng có thể giảm từ gần hằng số xuống tuyến tính? Và vì sao hai đối tượng được coi là bằng nhau bắt buộc phải có mã băm tương thích?

Bài học **“Bảng băm, hàm băm, va chạm và tra cứu theo khóa”** thuộc chương **Cấu trúc dữ liệu** trong học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối biểu diễn thông tin, tư duy tính toán, logic, thuật toán và phân tích độ phức tạp với những tình huống thực tế trong ứng dụng, bộ nhớ, mạng, hệ điều hành và cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích mô hình **khóa–giá trị** (*key–value*), bảng băm và sự khác nhau giữa khóa, mã băm, chỉ số ô và giá trị.
2. Tính một hàm băm minh họa, mô phỏng chèn, tìm, cập nhật và xóa trong bảng hữu hạn.
3. Giải thích vì sao **va chạm** (*collision*) là bình thường và không đồng nghĩa dữ liệu phải bị mất.
4. Phân biệt hai nhóm xử lý va chạm: **liên kết riêng** (*separate chaining*) và **địa chỉ mở** (*open addressing*).
5. Mô tả tra cứu tuyến tính (*linear probing*), cụm va chạm, ô đánh dấu đã xóa và điều kiện dừng tra cứu.
6. Tính **hệ số tải** \(\alpha=n/m\), hiểu cách hệ số tải tác động tới chi phí và việc đổi kích thước bảng.
7. Diễn giải đúng độ phức tạp **kỳ vọng**, **trường hợp xấu nhất**, **khấu hao**, cũng như chi phí của khóa lớn và hàm băm.
8. Sử dụng `dict`/`set` trong Python đúng quy tắc khóa có thể băm, tính nhất quán giữa `hash` và `==`.
9. Liên hệ bảng băm với cache, chỉ mục, đếm tần suất, loại trùng và bảo vệ hệ thống trước đầu vào đối kháng.
10. Tự thiết kế phép kiểm thử bất biến, xử lý các trường hợp biên và chọn bảng băm khi phù hợp.

## 2. Từ tìm tuần tự đến tra cứu theo khóa

### 2.1. Bài toán ánh xạ

Giả sử có danh sách sinh viên:

~~~python
students = [
    {"id": "SV01", "name": "An"},
    {"id": "SV07", "name": "Bình"},
    {"id": "SV12", "name": "Chi"},
]
~~~

Tìm bằng cách duyệt tuần tự:

~~~python
def find_student_linear(records: list[dict], student_id: str):
    for record in records:
        if record["id"] == student_id:
            return record
    return None


print(find_student_linear(students, "SV07"))
# {"id": "SV07", "name": "Bình"}
~~~

Nếu có \(n\) hồ sơ và mỗi phép so sánh mã được coi có chi phí hằng số trong mô hình, tra cứu trường hợp xấu nhất cần \(\Theta(n)\) phép so sánh. Khi hồ sơ đứng đầu danh sách, nó có thể được tìm thấy chỉ sau một phép so sánh. Nếu mã là chuỗi dài, phải xét thêm chi phí so sánh chuỗi.

Một bảng băm tổ chức lại việc lưu để từ **khóa** có thể nhanh chóng đi đến một **vùng chứa ứng viên**. Trong Python:

~~~python
students_by_id = {
    "SV01": {"name": "An"},
    "SV07": {"name": "Bình"},
    "SV12": {"name": "Chi"},
}

print(students_by_id["SV07"])   # {"name": "Bình"}
~~~

Ta không còn phải viết vòng lặp duyệt danh sách ở cấp ứng dụng. Nhưng điều đó **không có nghĩa** máy tính thực hiện tra cứu bằng phép thuật hoặc mọi lần tra cứu đều tốn đúng một thao tác. Cấu trúc bảng băm vẫn phải tính mã băm, xác định vị trí, xử lý va chạm và so sánh khóa.

### 2.2. Bốn đối tượng không được nhầm lẫn

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Khóa** (*key*) | Danh tính dùng để tìm bản ghi | `"SV07"` |
| **Giá trị** (*value*) | Dữ liệu gắn với khóa | `{"name": "Bình"}` |
| **Mã băm** (*hash code*) | Số được tính từ khóa theo một hàm | Ví dụ số nguyên `5321` theo hàm minh họa |
| **Vị trí bảng** (*bucket/slot index*) | Nơi bắt đầu tra cứu trong bảng kích thước \(m\) | Ví dụ \(5321\bmod11=8\) |

Mã băm **không phải khóa**: hai khóa có thể cho cùng mã băm. Vị trí bảng **không phải mã băm**: nó thường được suy từ mã băm và kích thước bảng, chẳng hạn lấy phần dư hoặc dùng một phép ánh xạ khác. Giá trị **không nhất thiết tham gia tính mã băm** khi tra cứu theo khóa.

### 2.3. Các thao tác cơ bản và hợp đồng

Với bảng băm kiểu ánh xạ, các thao tác thường là:

- `put(key, value)`: nếu khóa chưa có thì thêm một cặp; nếu đã có thì cập nhật giá trị của **cùng khóa** theo hợp đồng.
- `get(key)`: tìm giá trị của khóa; nếu không có thì trả giá trị quy ước hoặc báo lỗi theo API.
- `contains(key)`: kiểm tra khóa có tồn tại không.
- `delete(key)`: xóa cặp khóa–giá trị và xử lý trường hợp khóa vắng mặt.
- `len(table)`: cho biết số khóa phân biệt đang được lưu.

Cần phân biệt **map/dictionary** và **multimap**: map thông thường có **một giá trị hiện hành cho mỗi khóa phân biệt**; multimap có thể lưu nhiều giá trị cho một khóa. Nếu chèn lại khóa đã tồn tại, bảng băm kiểu map thường **không tăng** số phần tử.

## 3. Hàm băm: chuyển một khóa thành mã băm

Một **hàm băm** \(h\) ánh xạ một khóa trong miền hợp lệ \(K\) tới một giá trị trong miền mã băm \(H\):

\[
h:K\rightarrow H.
\]

Mục tiêu của hàm băm dùng trong bảng băm là tính toán đủ nhanh, **ổn định đối với khóa không đổi trong lúc lưu và tra cứu**, và phân bố các khóa thông dụng đủ tốt để giảm hiện tượng tập trung va chạm.

Một hàm băm không phải hàm **một–một** trên miền khóa lớn: không cần và thường không thể có mã băm phân biệt cho mọi khóa.

### 3.1. Ví dụ đơn giản với khóa nguyên

Dùng một bảng có \(m=7\) ô và hàm xác định chỉ số:

\[
index(k)=k\bmod7.
\]

Với các khóa nguyên:

| Khóa \(k\) | \(k\bmod7\) | Ô bắt đầu |
|---:|---:|---:|
| 10 | 3 | 3 |
| 17 | 3 | 3 |
| 24 | 3 | 3 |
| 5 | 5 | 5 |
| 12 | 5 | 5 |
| 20 | 6 | 6 |

Hai khóa `10` và `17` khác nhau nhưng cùng ô `3`. Đây là **va chạm**, không phải lỗi tính toán. Khi bảng chỉ có bảy ô nhưng miền khóa có vô hạn số nguyên, nguyên lý Dirichlet (*pigeonhole principle*) cho biết không thể ánh xạ mọi khóa tới những ô phân biệt.

Mô hình `k % 7` chỉ dùng cho giảng giải. Hàm này dễ tạo cụm khi dữ liệu có quy luật, ví dụ dãy khóa cách nhau bội của 7. Hàm băm sản phẩm thường cần chiến lược trộn bit hoặc chọn hàm tốt hơn, đồng thời xem xét kích thước bảng và dạng khóa.

### 3.2. Hàm băm chuỗi có thể được hình dung thế nào?

Một cách minh họa rất đơn giản:

\[
h_{\text{sum}}(s)=\sum_{c\in s}code(c),
\]

sau đó lấy phần dư theo \(m\). Với ASCII, `"AB"` và `"BA"` có cùng tổng mã ký tự, nên **va chạm dù khác thứ tự**.

~~~python
def naive_hash_index(text: str, capacity: int) -> int:
    if capacity <= 0:
        raise ValueError("capacity phải dương")
    return sum(ord(ch) for ch in text) % capacity


assert naive_hash_index("AB", 11) == naive_hash_index("BA", 11)
~~~

Điểm quan trọng **không phải** nên dùng thuật toán tổng ký tự này trong sản phẩm. Ngược lại, ví dụ cho thấy một hàm dễ viết có thể phân bố kém. Các hàm băm thực tế thường kết hợp cả **giá trị lẫn vị trí** của ký tự, trộn các bit và cân nhắc nguy cơ đầu vào được thiết kế để gây va chạm.

### 3.3. Chất lượng hàm băm phụ thuộc tập khóa

“Phân bố tốt” không có nghĩa mọi giá trị ô luôn có số phần tử bằng nhau trong một mẫu hữu hạn. Nó thường có nghĩa các khóa **dự kiến gặp** không quá tập trung vào một ít ô, dưới mô hình/giả định thích hợp.

Nếu mọi khóa đều có dạng `7t+3`, hàm `k % 7` đưa tất cả vào ô 3. Khi đó dù bảng có nhiều ô trống, truy vấn tại ô 3 vẫn phải xử lý nhiều khóa.

Một hàm băm tốt cho tập khóa này chưa chắc tốt cho tập khóa khác. Việc lựa chọn hàm băm, chiến lược ánh xạ xuống chỉ số, cách xử lý va chạm và giới hạn tải cần được đánh giá **cùng nhau**.

### 3.4. Mã băm, mã hóa và băm mật mã là ba việc khác

- **Bảng băm** dùng mã băm để xác định nơi lưu và tra cứu khóa.
- **Mã hóa** (*encryption*) dùng khóa mật mã để bảo vệ tính bí mật và thường có cơ chế giải mã thích hợp.
- **Băm mật mã** (*cryptographic hash*) nhắm đến các thuộc tính như khó tìm tiền ảnh, khó tìm va chạm theo mô hình bảo mật.

Không nên coi mã băm dùng cho bảng băm là một mã bảo mật, một ID duy nhất, hay một phép mã hóa có thể giải ngược. Bảng băm cần **giữ khóa gốc hoặc thông tin đủ để đối chiếu khóa** nhằm xử lý va chạm và xác định khóa thực sự khớp. Việc dùng một hàm băm mật mã cũng không tự động làm bảng băm chống được mọi kiểu tấn công hoặc đạt hiệu suất tối ưu.

## 4. Va chạm: vì sao cần kiểm tra khóa thật?

Giả sử bảng chỉ có \(m\) ô nhưng ta chèn \(n>m\) khóa phân biệt. Theo nguyên lý Dirichlet, **chắc chắn có ít nhất hai khóa đi tới cùng một ô** nếu mỗi khóa được gán một ô bắt đầu. Ngay cả khi \(n\le m\), va chạm vẫn có thể xảy ra vì cách phân bố mã băm.

### 4.1. Va chạm không đồng nghĩa hai khóa bằng nhau

Nếu:

\[
h(k_1)=h(k_2),
\]

ta **không được** suy:

\[
k_1=k_2.
\]

Ví dụ `10 % 7 = 17 % 7 = 3` nhưng `10 != 17`. Vì vậy thuật toán tra cứu đúng phải:

1. Tính mã băm/vị trí đầu của khóa cần tìm.
2. Xét ứng viên trong vùng hoặc chuỗi dò liên quan.
3. So sánh **khóa lưu** với **khóa yêu cầu** bằng quy tắc bằng nhau của loại khóa.
4. Chỉ trả giá trị khi đã xác định đúng khóa; nếu hết vùng/chuỗi tìm kiếm hợp lệ thì báo không có.

Nếu chỉ lưu `value` ở vị trí `h(key)%m` rồi ghi đè bất kỳ giá trị cũ khi va chạm, bảng sẽ **đánh mất dữ liệu** và không đáp ứng hợp đồng map.

### 4.2. Hai chiến lược xử lý chính

| Chiến lược | Ý tưởng | Đặc điểm |
|---|---|---|
| **Separate chaining** | Mỗi bucket chứa một tập/danh sách các cặp khóa–giá trị va chạm | Một bucket có thể chứa nhiều phần tử |
| **Open addressing** | Mọi phần tử nằm trong các ô của chính bảng; va chạm thì dò ô kế tiếp theo một quy tắc | Cần quản lý ô trống, ô đã xóa và hệ số tải nhỏ hơn 1 theo cách triển khai chuẩn |

Cả hai phải bảo toàn tính đúng: tìm được đúng khóa, cập nhật không thêm khóa trùng, xóa không phá tra cứu các khóa khác, và duy trì số phần tử chính xác.

### 4.3. Mô hình bảng hữu hạn và số phần tử

Đặt:

- \(m\): số bucket/slot của bảng, tùy chiến lược.
- \(n\): số **khóa phân biệt** đang được lưu.
- \(\alpha=n/m\): **hệ số tải** (*load factor*).

Với liên kết riêng, \(\alpha\) **có thể lớn hơn 1** vì một bucket chứa nhiều cặp.

Với địa chỉ mở lưu mỗi cặp trong một ô và không có kho phụ, cần \(n\le m\), và để còn ô trống phục vụ thuật toán dò thì thông thường giữ \(\alpha<1\). Hai chiến lược dùng cùng công thức \(\alpha\), nhưng **cùng một giá trị \(\alpha\) không đồng nghĩa cùng hiệu năng** vì quy tắc tra cứu khác nhau.

## 5. Xử lý va chạm bằng liên kết riêng (*separate chaining*)

Trong cách này, bảng có \(m\) bucket. Mỗi bucket giữ một danh sách hoặc cấu trúc con gồm những cặp \((key,value)\) có cùng chỉ số bắt đầu.

### 5.1. Mô phỏng từng bước

Dùng \(m=7\) và \(index(k)=k\bmod7\), lần lượt chèn các khóa `10`, `17`, `24`, `31`.

~~~text
bucket 0: []
bucket 1: []
bucket 2: []
bucket 3: [(10,A), (17,B), (24,C), (31,D)]
bucket 4: []
bucket 5: []
bucket 6: []
~~~

Bốn khóa phân biệt cùng rơi vào bucket 3. Để tìm khóa `24`:

1. Tính `24 % 7 = 3`.
2. Đi tới bucket 3.
3. So sánh khóa lần lượt: `10 != 24`, `17 != 24`, `24 == 24`.
4. Trả về giá trị `C`.

Cách lưu này **không mất dữ liệu** dù có va chạm. Nhưng rõ ràng chi phí truy vấn phụ thuộc **chiều dài chuỗi trong bucket**, chứ không chỉ số lượng bucket của toàn bảng.

### 5.2. Chèn, tìm, cập nhật và xóa

Giả mã cho một bucket lưu danh sách cặp:

~~~text
PUT(key, value):
    b = BUCKET(index(key))
    nếu b chứa cặp có khóa bằng key:
        cập nhật value của cặp ấy
        return
    thêm (key, value) vào b
    size = size + 1

GET(key):
    b = BUCKET(index(key))
    duyệt từng (saved_key, value) trong b:
        nếu saved_key == key: return value
    báo không có khóa

DELETE(key):
    b = BUCKET(index(key))
    tìm cặp có khóa bằng key
    nếu không có: báo không tìm thấy
    nếu có: xóa cặp đó và giảm size một lần
~~~

Các bất biến quan trọng:

- Mỗi khóa phân biệt xuất hiện **nhiều nhất một cặp** trong toàn bảng.
- Cặp \((k,v)\) luôn nằm ở bucket được xác định bởi **hàm ánh xạ hiện hành**.
- `size` bằng số khóa phân biệt, **không** phải tổng số lần gọi `PUT`.
- Cập nhật giá trị của một khóa không được làm thay đổi số lượng khóa.
- Xóa một khóa không được xóa nhầm cặp có mã băm trùng.

### 5.3. Độ phức tạp theo chiều dài chuỗi

Nếu bucket cần tìm chứa \(b\) cặp và dùng danh sách tuyến tính, tra cứu hoặc xóa có thể cần \(O(b)\) lần so sánh khóa. Trong trường hợp xấu, mọi \(n\) khóa cùng một bucket, ta có:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

phép so sánh cho tra cứu không thành công tại bucket ấy, giả sử mỗi phép so sánh hằng số.

Dưới giả định băm phân bố đều thích hợp, chiều dài bucket **kỳ vọng** gần \(\alpha=n/m\); chi phí tra cứu điển hình theo mô hình băm đều là:

\[
E[T]=O(1+\alpha)
\]

cho phần tính chỉ số và dò bucket, khi chi phí băm/so sánh khóa là hằng số. Nếu duy trì \(\alpha\le c\) với hằng số \(c\), ta thường tóm tắt là **thời gian kỳ vọng \(O(1)\)**.

**Không bỏ từ “kỳ vọng/giả định”.** Nếu các khóa có cấu trúc bất lợi hoặc kẻ tấn công cố ý gây va chạm, thời gian có thể tiến tới tuyến tính.

### 5.4. Những dạng cấu trúc con khác

Tên gọi “chaining” thường gợi đến danh sách liên kết, nhưng bucket có thể dùng mảng động, danh sách cặp hoặc cấu trúc tìm kiếm khác. Một số hệ thống chuyển bucket quá dài sang cây cân bằng nhằm cải thiện trường hợp nhiều va chạm dưới những điều kiện cụ thể.

Khi đó phân tích phải xét **cấu trúc con thật sự**, cách so sánh khóa và điều kiện chuyển đổi; không tự suy mọi triển khai bảng băm đều có cây hoặc cùng bảo đảm trường hợp xấu.

## 6. Một triển khai bảng băm đơn giản bằng Python

Đoạn mã sau cố ý giới hạn **khóa là số nguyên** và dùng `key % capacity` để thấy rõ cơ chế của bucket. Đây là ví dụ giáo dục, **không thay thế `dict` của Python trong ứng dụng** vì hàm băm minh họa dễ bị dữ liệu có quy luật tạo va chạm.

~~~python
class IntHashMap:
    """Bảng băm minh họa: chaining, khóa int, giá trị tùy ý."""

    def __init__(self, capacity: int = 7):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity phải là số nguyên dương")
        self._buckets = [[] for _ in range(capacity)]
        self._size = 0

    def _index(self, key: int) -> int:
        if type(key) is not int:
            raise TypeError("Khóa phải là int")
        return key % len(self._buckets)

    def _grow(self) -> None:
        old_buckets = self._buckets
        new_capacity = 2 * len(old_buckets)
        self._buckets = [[] for _ in range(new_capacity)]

        # Rehash mọi khóa theo kích thước mới.
        for bucket in old_buckets:
            for key, value in bucket:
                index = self._index(key)
                self._buckets[index].append((key, value))
        # _size không đổi: số khóa vẫn như cũ.

    def put(self, key: int, value) -> None:
        bucket = self._buckets[self._index(key)]

        for i, (saved_key, _) in enumerate(bucket):
            if saved_key == key:
                bucket[i] = (key, value)
                return  # cập nhật, không tăng số khóa

        # Ngưỡng tải minh họa: lớn hơn 3/4 thì tăng dung lượng.
        if 4 * (self._size + 1) > 3 * len(self._buckets):
            self._grow()
            bucket = self._buckets[self._index(key)]

        bucket.append((key, value))
        self._size += 1

    def get(self, key: int):
        bucket = self._buckets[self._index(key)]
        for saved_key, value in bucket:
            if saved_key == key:
                return value
        raise KeyError(key)

    def delete(self, key: int) -> None:
        bucket = self._buckets[self._index(key)]
        for i, (saved_key, _) in enumerate(bucket):
            if saved_key == key:
                bucket.pop(i)
                self._size -= 1
                return
        raise KeyError(key)

    def __len__(self) -> int:
        return self._size


table = IntHashMap(capacity=7)
table.put(10, "A")
table.put(17, "B")
table.put(24, "C")

assert len(table) == 3
assert table.get(17) == "B"
assert table.get(24) == "C"

table.put(17, "B2")
assert len(table) == 3  # cập nhật không chèn khóa mới
assert table.get(17) == "B2"

table.delete(17)
assert len(table) == 2
try:
    table.get(17)
except KeyError:
    print("Khóa 17 đã bị xóa")
~~~

### 6.1. Vì sao dùng `KeyError` thay vì luôn trả `None`?

Giá trị của một map có thể **chính là `None`**. Nếu `get` trả `None` cả khi không có khóa, người dùng không biết đang gặp “khóa vắng mặt” hay “khóa tồn tại và giá trị bằng None”. Ví dụ chọn `KeyError` để phân biệt rõ. Một API khác có thể chọn sentinel riêng hoặc trả cặp `(found, value)`; điều cốt yếu là **hợp đồng phải không mơ hồ**.

### 6.2. Tại sao phải tra cứu khóa trước khi tăng `size`?

Một map bình thường cho phép cập nhật:

~~~python
table.put(10, "A")
table.put(10, "A-new")
~~~

Sau hai lời gọi, vẫn chỉ có **một khóa 10**. Nếu mỗi lần `put` đều tăng số phần tử, hệ số tải và dữ liệu thống kê sẽ sai; thậm chí có thể phát sinh hai cặp cùng khóa gây kết quả tra cứu không nhất quán.

### 6.3. Vì sao đổi kích thước phải băm lại?

Vị trí phụ thuộc `capacity`:

\[
index_m(k)=k\bmod m.
\]

Ví dụ `24 % 7 = 3` nhưng `24 % 14 = 10`. Nếu tăng số bucket từ 7 lên 14 mà **không di chuyển** cặp khóa 24 tới bucket mới, tra cứu theo modulo 14 sẽ đi bucket 10 và không tìm thấy cặp lưu ở bucket 3.

Vì vậy `_grow` phải tính lại vị trí theo kích thước mới cho mọi cặp; **chỉ kéo dài danh sách ô trống không đủ**.

### 6.4. Chi phí của bản minh họa

Trong điều kiện khóa nguyên máy và phép toán chỉ số hằng số:

- Một lần duyệt bucket chi phí theo số phần tử trong bucket, tệ nhất \(O(n)\).
- Băm lại khi lớn bảng cần duyệt các cặp đang lưu và tạo bucket mới, chi phí \(O(n+m)\) ở thời điểm mở rộng (với \(m\) là số bucket cũ).
- Nếu phân bố khóa phù hợp và hệ số tải được giới hạn, thao tác chèn thường có chi phí kỳ vọng nhỏ; qua một chuỗi đủ dài, việc tăng gấp đôi dung lượng cho phép phân bổ chi phí mở rộng thành **khấu hao kỳ vọng \(O(1)\)** theo mô hình thích hợp.

Riêng với hàm `key % capacity` ở đây, giả định phân bố đều **không được bảo đảm**. Ví dụ một số khóa có thể tiếp tục va chạm hàng loạt sau nhiều lần tăng gấp đôi; vì thế không được biến phân tích kỳ vọng lý tưởng thành bảo đảm cho mọi đầu vào của đoạn mã giáo dục.

## 7. Địa chỉ mở (*open addressing*): tìm ô tiếp theo ngay trong bảng

Thay vì để một bucket chứa danh sách nhiều cặp, **địa chỉ mở** lưu các cặp khóa–giá trị trong chính dãy ô của bảng.

Khi ô đầu đã được dùng bởi một khóa khác, thuật toán dò **một chuỗi vị trí** được định nghĩa bởi hàm băm, kích thước bảng và một quy tắc dò. Tra cứu, cập nhật và xóa phải tuân theo **cùng quy tắc chuỗi dò**.

### 7.1. Dò tuyến tính (*linear probing*)

Với bảng \(m\) ô và vị trí bắt đầu \(h(k)\), chuỗi dò là:

\[
p(k,i)=(h(k)+i)\bmod m,
\qquad i=0,1,\ldots,m-1.
\]

Mỗi lượt thử ô kế tiếp theo vòng tròn; nếu tới cuối bảng thì quay về đầu. Để tránh lặp vô hạn trong trường hợp bảng đầy hoặc dữ liệu sai, triển khai nên có giới hạn tối đa số ô cần thăm, chẳng hạn \(m\) lượt trong mô hình này.

### 7.2. Mô phỏng chèn từng khóa

Dùng \(m=7\), \(h(k)=k\bmod7\), chèn lần lượt `10`, `17`, `24`, `5`, `12`:

| Khóa | Ô bắt đầu | Chuỗi ô đã thử | Ô thực sự lưu |
|---:|---:|---|---:|
| 10 | 3 | 3 (trống) | 3 |
| 17 | 3 | 3 (bận), 4 (trống) | 4 |
| 24 | 3 | 3, 4 (bận), 5 (trống) | 5 |
| 5 | 5 | 5 (bận), 6 (trống) | 6 |
| 12 | 5 | 5, 6 (bận), 0 (trống) | 0 |

Bảng cuối:

~~~text
Chỉ số:   0    1      2      3    4    5    6
Khóa:    12  EMPTY  EMPTY   10   17   24    5
~~~

Tìm `12`: bắt đầu ở ô `12 % 7 = 5`, xét ô 5 (khóa 24), ô 6 (khóa 5), rồi ô 0 (khóa 12). Không được chỉ đọc ô đầu và kết luận sai rằng khóa 12 vắng mặt.

Tìm `19` với vị trí bắt đầu `5`: lần lượt gặp khóa 24, 5, 12 rồi ô 1 chưa từng được sử dụng. Khi gặp ô **thực sự trống chưa từng dùng** trong chuỗi dò của mô hình này, có thể kết luận khóa 19 không tồn tại, miễn bảng được xây dựng và cập nhật nhất quán.

### 7.3. Hiện tượng tạo cụm (*clustering*)

Dò tuyến tính có thể tạo các **cụm ô liên tiếp**. Khi nhiều khóa có vị trí đầu hoặc tuyến dò đi vào cùng cụm, các thao tác mới dễ kéo dài cụm, làm tăng số lần dò. Hiện tượng này thường gọi là *primary clustering*.

Vì thế, ngay cả khi hàm băm đưa khóa tới nhiều vị trí khác nhau, chính **chiến lược dò** cũng tác động tới phân bố công việc. Không nên đánh giá chất lượng của bảng chỉ bằng tỷ lệ số bucket ban đầu bị trùng.

## 8. Xóa đúng trong địa chỉ mở: ô trống và tombstone không giống nhau

Xóa một phần tử trong chaining thường chỉ cần bỏ cặp trong bucket. Với địa chỉ mở, **xóa bằng cách biến ô thành “trống như chưa từng sử dụng”** có thể làm mất dấu chuỗi dò của những khóa khác.

### 8.1. Phản ví dụ nhỏ

Bảng \(m=7\), dò tuyến tính, đã chèn:

- `10` vào ô 3;
- `17` va chạm ô 3, được đặt vào ô 4;
- `24` va chạm ô 3 và 4, được đặt vào ô 5.

~~~text
ô:      0     1     2     3    4    5     6
trước: EMPTY EMPTY EMPTY   10   17   24  EMPTY
~~~

Nếu xóa `17` và **đổi ô 4 thành EMPTY**, sau đó tìm `24`:

1. Tính `24 % 7 = 3`.
2. Ô 3 có khóa 10 ⇒ tiếp tục.
3. Ô 4 là EMPTY ⇒ thuật toán tra cứu kết luận không có khóa 24.
4. Nhưng khóa 24 vẫn còn ở ô 5.

Thuật toán đã **mất tính đúng của tra cứu** dù giá trị của khóa 24 chưa bị xóa.

### 8.2. Tombstone: ô từng dùng nhưng đã xóa

Một giải pháp phổ biến là dùng ba trạng thái:

- **EMPTY:** chưa từng có phần tử tại ô này trong chu kỳ xây dựng/dọn bảng hiện hành.
- **OCCUPIED:** đang chứa một cặp khóa–giá trị.
- **DELETED/TOMBSTONE:** từng chứa phần tử, đã xóa, nhưng vẫn giữ dấu để tra cứu không dừng quá sớm.

~~~text
ô:      0     1     2     3       4        5     6
sau:   EMPTY EMPTY EMPTY   10   DELETED    24   EMPTY
~~~

Tra cứu khóa 24 **bỏ qua** tombstone ở ô 4 và tiếp tục tới ô 5. Khi chèn khóa mới, tombstone thường có thể được **tái sử dụng**, nhưng thuật toán phải kiểm tra hết phần cần thiết để tránh tạo hai bản ghi cùng khóa.

### 8.3. Những điều kiện dừng quan trọng khi tra cứu

Một thuật toán dò tuyến tính đúng thường phân biệt:

1. Gặp ô **OCCUPIED có khóa bằng** khóa cần tìm ⇒ thành công.
2. Gặp ô **OCCUPIED nhưng khóa khác** ⇒ tiếp tục.
3. Gặp ô **DELETED** ⇒ tiếp tục; chưa đủ cơ sở kết luận vắng mặt.
4. Gặp ô **EMPTY chưa từng dùng** ⇒ kết luận không có khóa theo bất biến bảng hợp lệ.
5. Đã xét đủ \(m\) vị trí mà chưa tìm thấy ⇒ kết luận không có khóa hoặc xử lý trạng thái đặc biệt tương ứng.

Nếu có quá nhiều tombstone, số lần dò có thể tăng dù số phần tử đang tồn tại không lớn. Một số triển khai dùng **rehash/dọn bảng** để loại tombstone; một số biến thể dùng kỹ thuật dời phần tử sau khi xóa với bất biến phù hợp, nhưng không thể dời tùy tiện mà vẫn giữ tính đúng.

### 8.4. Dò bậc hai và băm kép

Ngoài tuyến tính, có các chuỗi dò khác:

**Dò bậc hai (*quadratic probing*):**

\[
p(k,i)=(h(k)+c_1 i+c_2 i^2)\bmod m.
\]

**Băm kép (*double hashing*):**

\[
p(k,i)=(h_1(k)+i\cdot h_2(k))\bmod m.
\]

Các cách này có thể giảm một số kiểu tạo cụm nhưng cũng có điều kiện thiết kế. Ví dụ ở băm kép, để chuỗi dò có thể đi qua **mọi ô** trong bảng modulo \(m\), bước nhảy \(h_2(k)\) cần nguyên tố cùng nhau với \(m\). Ở dò bậc hai, không phải mọi lựa chọn \(c_1,c_2,m\) đều duyệt đủ \(m\) ô.

**Không được mặc định “cứ đổi công thức dò thì chắc chắn tìm được ô trống”**; cần chứng minh quy tắc dò và chính sách giới hạn tải cung cấp điều kiện tìm/chèn đúng trên những trạng thái bảng được phép.

## 9. Hệ số tải và vì sao bảng cần mở rộng

Hệ số tải (*load factor*) được định nghĩa:

\[
\alpha=\frac{n}{m},
\]

với \(n\) là số khóa phân biệt đang lưu, \(m\) là số bucket/slot.

| \(n\) | \(m\) | \(\alpha\) | Ý nghĩa |
|---:|---:|---:|---|
| 3 | 12 | 0,25 | Ít phần tử so với số ô |
| 6 | 12 | 0,50 | Một nửa số ô tính theo tỷ lệ số phần tử |
| 9 | 12 | 0,75 | Tải tương đối cao trong nhiều thiết kế địa chỉ mở |
| 12 | 12 | 1,00 | Địa chỉ mở lưu một khóa mỗi ô sẽ hết ô chưa chiếm |
| 18 | 12 | 1,50 | Chaining vẫn có thể lưu vì bucket chứa nhiều cặp |

**Lưu ý:** Với chaining, `alpha=0.75` **không có nghĩa** 75% bucket chắc chắn có ít nhất một phần tử: một số bucket có thể rỗng, bucket khác chứa nhiều phần tử. \(\alpha\) là **số phần tử trung bình trên một bucket**, không phải tỷ lệ bucket có dữ liệu.

### 9.1. Chaining: chi phí thường phụ thuộc \(1+\alpha\)

Khi các khóa được phân bố đủ đều, số phần tử phải so sánh trong bucket có quy mô liên hệ với \(\alpha\). Mô hình kỳ vọng cơ bản:

\[
E[T_{\mathrm{lookup}}]=O(1+\alpha).
\]

Nếu giữ \(\alpha\) dưới một hằng số bằng cách tăng \(m\) theo \(n\), chi phí tra cứu kỳ vọng có thể được giữ ở \(O(1)\), **không phải** bảo đảm trường hợp xấu \(O(1)\).

### 9.2. Địa chỉ mở: gần đầy thì chi phí tăng mạnh

Với địa chỉ mở, các chuỗi dò có thể dài ra khi ít ô trống. Trong **mô hình băm đều lý tưởng** cho địa chỉ mở, một cận điển hình cho **số phép dò kỳ vọng khi tìm không thành công** là:

\[
E[\text{probes}_{\mathrm{unsuccessful}}]
\le\frac{1}{1-\alpha},\qquad 0\le\alpha<1.
\]

Khi \(\alpha=0.5\), cận là 2; khi \(\alpha=0.9\), cận là 10. Đây là **kết quả phụ thuộc mô hình lý tưởng**, không phải một cận bảo đảm đúng cho mọi kiểu dò hoặc mọi phân bố khóa. Đặc biệt **linear probing** có ảnh hưởng tạo cụm, nên phải dùng mô hình/công thức phù hợp khi phân tích chi tiết.

Khi bảng gần đầy hoặc đầy, một phép chèn có thể phải thăm rất nhiều ô hoặc không còn vị trí để lưu. Vì vậy địa chỉ mở thường **tăng dung lượng trước khi đầy** và có thể cần dọn tombstone sau nhiều lần xóa.

### 9.3. Đổi kích thước và băm lại (*rehash*)

Khi muốn tăng \(m\), bảng cần:

1. Cấp phát vùng lưu/buckets với kích thước mới.
2. Duyệt từng cặp đang tồn tại.
3. Tính vị trí theo **kích thước và quy tắc mới**.
4. Đặt lại cặp theo chiến lược xử lý va chạm mới.
5. Giữ đúng số khóa, giá trị và các bất biến; loại bỏ tombstone nếu sử dụng địa chỉ mở.

Ví dụ một số nguyên:

\[
24\bmod7=3,\qquad24\bmod14=10.
\]

Nếu chỉ tăng số ô mà giữ khóa 24 ở vị trí cũ, tra cứu theo kích thước mới có thể thất bại. **Rehash là công việc thực**, có thể tốn \(\Theta(n+m)\) khi phải dựng lại bảng gồm \(m\) ô và \(n\) phần tử, trong mô hình mỗi cặp xử lý với chi phí hằng số.

### 9.4. Vì sao vẫn nói chèn có chi phí khấu hao nhỏ?

Giả sử bảng dùng chính sách **tăng dung lượng theo cấp số nhân** khi vượt một ngưỡng tải cố định, và phân phối khóa/hàm băm đủ tốt. Những lần chèn thông thường không phải băm lại; thỉnh thoảng một lần chèn kích hoạt băm lại **toàn bộ** khóa.

Nếu bảng tăng từ dung lượng 8 lên 16, 32, 64, ..., tổng số phần tử được di chuyển qua một chuỗi tăng trưởng có thể được chặn bởi một cấp số nhân:

\[
8+16+32+\cdots+2^k=O(2^k).
\]

Vì tổng số lần chèn dẫn đến dung lượng \(2^k\) cũng cùng bậc theo chính sách ngưỡng tải cố định, **chi phí tái phân bố được khấu hao** trên nhiều lần chèn. Từ đó suy ra chi phí khấu hao nhỏ cho phần tăng dung lượng; kết hợp với giả định tra cứu bucket nhanh, thao tác chèn thường được mô tả là **khấu hao kỳ vọng \(O(1)\)**.

Điều này **không nói mọi lệnh chèn đều \(O(1)\)**. Một lệnh kích hoạt rehash có thể tốn \(O(n)\), và khóa cố tình gây va chạm có thể làm thao tác thường xuyên phải dò dài. Nếu bảng hỗ trợ thu nhỏ, còn phải cân nhắc ngưỡng co giãn để tránh liên tục đổi kích thước khi số phần tử dao động quanh ngưỡng.

## 10. Độ phức tạp: kỳ vọng khác trường hợp xấu

Các phát biểu độ phức tạp chỉ có ý nghĩa khi xác định **mô hình khóa**, **hàm băm**, **hệ số tải**, **kiểu thao tác** và có tính chi phí tạo bảng/rehash hay không.

| Hoạt động | Kỳ vọng với phân bố băm thích hợp, tải được khống chế | Trường hợp xấu có thể gặp |
|---|---|---|
| Tìm khóa | \(O(1)\) | \(O(n)\) do nhiều va chạm/dò dài |
| Kiểm tra tồn tại | \(O(1)\) | \(O(n)\) |
| Chèn mới | Khấu hao kỳ vọng \(O(1)\) khi tăng bảng phù hợp | \(O(n)\) hoặc hơn tùy cài đặt/hàm băm |
| Cập nhật khóa đã có | Kỳ vọng \(O(1)\) | \(O(n)\) |
| Xóa khóa | Kỳ vọng \(O(1)\) | \(O(n)\), hoặc chi phí dọn/rehash |
| Duyệt toàn bộ khóa/giá trị | Ít nhất \(\Omega(n)\) để xuất \(n\) phần tử | Có thể phụ thuộc cả số ô \(m\), ví dụ quét toàn bảng |
| Xây từ \(n\) khóa | Kỳ vọng \(O(n)\) trong điều kiện phù hợp | Phụ thuộc va chạm, tăng bảng và chi phí khóa |

**Các giới hạn trong bảng là định hướng cho mô hình bảng băm thông dụng**, không phải bảo đảm chung cho mọi triển khai. Một hệ thống dùng cây cân bằng trong bucket, hashing được bảo vệ hoặc chiến lược khác có thể cho cận khác. Cũng cần tách **chi phí tính hash** của một khóa khỏi **chi phí dò bucket**.

### 10.1. Chi phí băm và so sánh của khóa dài

Giả sử một khóa là chuỗi dài \(L\) ký tự. Một hàm băm phải đọc/đưa nội dung vào phép tính theo cách phù hợp; tính mã băm **lần đầu** thường cần công việc liên quan đến \(L\), chẳng hạn \(O(L)\) với một thuật toán duyệt từng ký tự.

Vì vậy tra cứu một bảng chứa \(n\) chuỗi dài không thể tự tuyên bố **\(O(1)\) về mọi thước đo kích thước**. Phải phân biệt:

- \(O(1)\) **số phép truy cập bucket/dò kỳ vọng** với khóa có chi phí băm và so sánh được coi là hằng số;
- chi phí tính hash \(H(L)\);
- chi phí so sánh khóa \(E(L)\), có thể tốn đến \(O(L)\) với những chuỗi khác nhau ở cuối;
- chi phí nhớ/cấp phát/copy và ngữ nghĩa Unicode nếu có.

Trong mô hình đơn giản, tổng chi phí có thể viết dạng:

\[
T_{\mathrm{lookup}}\approx H(L)+
E[\text{số ứng viên phải đối chiếu}]\cdot E(L),
\]

với chú ý đây là **cách tách thành phần chi phí**, không phải một công thức xác suất chính xác chung cho mọi loại khóa.

### 10.2. Kỳ vọng, khấu hao và xác suất là ba lớp khái niệm

- **Kỳ vọng (*expected*)**: lấy trung bình theo một phân phối ngẫu nhiên được nêu rõ, ví dụ một họ hàm băm hoặc mô hình đầu vào.
- **Khấu hao (*amortized*)**: phân bổ chi phí đắt trên **một chuỗi thao tác**, ví dụ mở rộng bảng theo cấp số nhân.
- **Trường hợp xấu nhất (*worst-case*)**: xét thao tác hoặc chuỗi đầu vào gây chi phí lớn nhất trong phạm vi đã chọn.

Một cấu trúc có thể đạt **khấu hao kỳ vọng \(O(1)\)** nhưng thỉnh thoảng vẫn có một lệnh chèn cần băm lại nhiều phần tử. Không nên chuyển một phát biểu kỳ vọng thành bảo đảm độ trễ tuyệt đối hay thời gian thực cho từng request.

### 10.3. Bảng băm có nhanh hơn mọi cấu trúc dữ liệu khác?

Không. Nếu cần **duyệt theo thứ tự khóa**, tìm khóa nhỏ nhất/lớn nhất, truy vấn khoảng \([a,b]\), hoặc tìm phần tử kế tiếp theo thứ tự, bảng băm thông thường không duy trì cấu trúc sắp xếp cần thiết.

Một cây tìm kiếm cân bằng có thể hỗ trợ tra cứu/chèn/xóa \(O(\log n)\) trong trường hợp xấu với giả định phù hợp và thuận tiện cho truy vấn thứ tự. Một mảng đã sắp xếp hỗ trợ tìm kiếm nhị phân \(O(\log n)\) nhưng chèn giữa có thể tốn \(\Theta(n)\) do dịch phần tử. Bảng băm thường mạnh khi **truy cập theo khóa chính xác** (*exact-match lookup*), không tự là giải pháp tối ưu cho mọi loại truy vấn.

## 11. Khóa băm được (*hashable*) và quan hệ bằng nhau

Bảng băm cần biết khi nào hai khóa **là cùng một khóa theo hợp đồng**. Điều kiện cốt lõi:

\[
k_1=k_2\ \Longrightarrow\ h(k_1)=h(k_2).
\]

Nếu hai khóa bằng nhau nhưng có mã băm khác nhau, chúng có thể đi những nơi khác và tạo bản ghi trùng hoặc khiến tra cứu thất bại.

**Chiều ngược không bắt buộc đúng**:

\[
h(k_1)=h(k_2)\ \not\Rightarrow\ k_1=k_2.
\]

Đây chính là lý do ta phải xử lý va chạm.

### 11.1. Một khóa tốt thường có đặc tính gì?

- **Bằng nhau ổn định**: trong thời gian khóa được lưu, những thuộc tính tham gia so sánh bằng nhau không thay đổi theo cách làm mất quy tắc.
- **Mã băm ổn định**: cùng một khóa logic phải cho kết quả hash tương thích khi chèn và tìm trong phạm vi sử dụng của bảng.
- **Quan hệ bằng nhau nhất quán**: khi định nghĩa kiểu khóa riêng, nên có tính phản xạ, đối xứng, bắc cầu theo ngữ nghĩa cần dùng; không để so sánh mâu thuẫn.
- **Hàm băm có chi phí và phân bố chấp nhận được**: mã băm quá đắt hoặc va chạm quá dày sẽ làm giảm lợi ích.
- **Không đồng nhất danh tính tham chiếu với giá trị** nếu ứng dụng muốn hai đối tượng có nội dung tương đương được coi cùng khóa.

Ví dụ, nếu mã sinh viên không phân biệt chữ hoa/chữ thường theo nghiệp vụ, cần xác định bước chuẩn hóa khóa như `"sv07"` và `"SV07"` có được coi là cùng mã hay không. Việc chuẩn hóa chuỗi, Unicode và dấu cách phải có quy tắc rõ, nếu không hai tầng hệ thống có thể coi là hai khóa khác nhau.

### 11.2. Khóa mutable gây vấn đề thế nào?

Giả sử khóa có trường `code` được dùng để tính hash. Nếu đã chèn vào bảng khi `code="SV07"` rồi sửa `code="SV08"`, vị trí mà khóa được lưu có thể **không còn phù hợp** với mã băm mới. Bảng có thể không tìm lại được cặp qua chính đối tượng ấy hoặc gây ứng xử bất thường.

Do đó với bảng băm kiểu giá trị, nên dùng khóa **không thay đổi những thành phần tham gia hash/equality** trong suốt thời gian được lưu. Trong Python, các kiểu dựng sẵn `str`, `int` và tuple chỉ gồm phần tử hashable thường phù hợp; còn `list` và `dict` mặc định không hashable.

### 11.3. Python: khóa `dict` và phần tử `set`

~~~python
counts = {"apple": 2, "banana": 1}

counts["apple"] += 1
counts["orange"] = 1

print(counts["apple"])          # 3
print("banana" in counts)       # True
print(len(counts))              # 3

unique = {"apple", "banana", "apple"}
print(len(unique))              # 2
~~~

Dictionary lưu **mỗi khóa phân biệt một giá trị**, còn set lưu **các phần tử phân biệt** (về mặt khái niệm có thể xem như bảng băm khóa không kèm giá trị nghiệp vụ).

~~~python
valid_key = ("SV07", 2026)
data = {valid_key: "Đã đăng ký"}

# Danh sách và từ điển không thể dùng trực tiếp làm khóa:
# data[["SV07", 2026]] = "..."  # TypeError: unhashable type: 'list'

# Tuple chứa list cũng không hashable:
# data[("SV07", [2026])] = "..."  # TypeError
~~~

Tính hashable **không chỉ phụ thuộc container bên ngoài**. Một tuple chứa phần tử không hashable vẫn không dùng được làm khóa.

### 11.4. Quy tắc với kiểu do người dùng định nghĩa

Trong Python, khi định nghĩa `__eq__` theo nội dung và muốn đối tượng có thể dùng làm khóa, cần thiết kế `__hash__` **tương thích với sự bằng nhau**.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class StudentKey:
    school: str
    student_id: str


a = StudentKey("HCM", "SV07")
b = StudentKey("HCM", "SV07")

assert a == b
assert hash(a) == hash(b)

directory = {a: "Lan"}
assert directory[b] == "Lan"
~~~

Với lớp `dataclass(frozen=True)` gồm trường hashable, Python có thể sinh hành vi hash/equality tương ứng. Tuy nhiên `frozen=True` chỉ ngăn gán lại trường theo cơ chế lớp, **không tự tạo bất biến sâu** nếu trường chứa đối tượng mutable.

### 11.5. Hai chi tiết Python dễ gây bất ngờ

**Boolean và số nguyên:**

~~~python
print(True == 1)       # True
print(hash(True) == hash(1))  # True

d = {True: "yes"}
d[1] = "one"
print(len(d))          # 1
~~~

Trong Python, `True` và `1` được coi là bằng nhau theo `==`, do đó không trở thành hai khóa phân biệt trong một dictionary thông thường. Nếu nghiệp vụ cần phân biệt “cờ True” với “mã số 1”, phải tạo kiểu/biểu diễn khóa rõ ràng, ví dụ thêm nhãn loại.

**Mã băm không phải ID bền vững:**

~~~python
key = "SV07"
print(hash(key))  # Không nên lưu như mã định danh ổn định giữa các tiến trình
~~~

Một số kiểu như chuỗi có hash được ngẫu nhiên hóa theo tiến trình trong các phiên bản Python thông dụng; giá trị `hash(key)` không nên dùng làm ID lưu trữ, hợp đồng trao đổi mạng hoặc bằng chứng tính duy nhất. Dùng mã định danh nghiệp vụ rõ ràng, lưu khóa gốc và khi cần kiểm tra tính toàn vẹn thì chọn cơ chế băm phù hợp mục đích đó.

### 11.6. Trường hợp số thực đặc biệt

Giá trị `NaN` trong số thực dấu phẩy động có quan hệ so sánh khác thường, chẳng hạn `nan != nan` theo ngữ nghĩa IEEE 754. Khi dùng số thực, dữ liệu null/NaN hoặc khóa có quy tắc làm tròn, **phải định nghĩa rõ thế nào là hai khóa “bằng nhau”**. Đừng giả định mọi cặp giá trị số đều có quan hệ bằng nhau đơn giản như số nguyên toán học.

## 12. Chèn và tra cứu khi dữ liệu không đáng tin cậy

### 12.1. Tấn công gây va chạm (*hash-flooding*)

Nếu một hệ thống nhận hàng nghìn khóa do bên ngoài kiểm soát, kẻ tấn công có thể cố chọn khóa khiến chúng va chạm vào ít bucket. Nếu mỗi bucket bị xử lý bằng danh sách tuyến tính, việc chèn và tìm có thể trở nên rất đắt:

\[
1+2+\cdots+n=\Theta(n^2)
\]

phép so sánh khóa cho một chuỗi chèn bất lợi, chưa tính chi phí giải mã hay nội dung khóa. Điều này có thể làm tiêu tốn CPU và dẫn tới **từ chối dịch vụ** (*denial of service*).

Các hướng giảm thiểu tùy hệ thống gồm:

- Dùng hàm băm và cơ chế trộn phù hợp, có thể có **seed/secret** khó đoán để hạn chế khóa được thiết kế đối kháng.
- Giới hạn số khóa, độ dài khóa, kích thước request và thời gian xử lý.
- Theo dõi tỷ lệ va chạm/tải nếu cấu trúc và công cụ vận hành cho phép.
- Chọn cấu trúc bucket hoặc phương án dự phòng có bảo đảm tốt hơn khi dữ liệu bất lợi.
- Cân nhắc quota, rate limit và các biện pháp vận hành phù hợp với nguồn dữ liệu.

Không nên đưa một hàm như tổng mã ký tự rồi lấy modulo vào API công khai mà mặc định nó an toàn trước dữ liệu do đối tượng đối kháng cung cấp.

### 12.2. Hash ngẫu nhiên hóa không thay thế validation

Một hàm băm ngẫu nhiên hóa giúp cải thiện một số tình huống, nhưng không ngăn payload hàng gigabyte, cấu trúc lồng nhau quá sâu hoặc yêu cầu truy vấn độc hại theo cách khác. Hệ thống vẫn cần **hợp đồng kích thước, xác thực dữ liệu và giới hạn tài nguyên**.

### 12.3. Mã băm không phải hàng rào bảo mật

Không dùng `hash(password)` của Python để lưu mật khẩu. Hash dùng cho cấu trúc dữ liệu không có các tính chất, định dạng ổn định và cơ chế làm chậm cần thiết của một hệ thống lưu mật khẩu. Với mật khẩu, cần một **hàm dẫn xuất mật khẩu** được thiết kế chuyên biệt theo chính sách bảo mật hiện hành.

Không dùng `hash(key)` để thay kiểm tra quyền truy cập hoặc xác nhận chữ ký. Một khóa có mã băm khớp không chứng minh người gửi là người được phép sử dụng khóa đó.

## 13. Những ứng dụng thường gặp của bảng băm

### 13.1. Đếm tần suất

Cho danh sách các từ, cần đếm số lần xuất hiện của mỗi từ:

~~~python
words = ["cam", "táo", "cam", "lê", "táo", "cam"]
frequency: dict[str, int] = {}

for word in words:
    frequency[word] = frequency.get(word, 0) + 1

print(frequency)
# {"cam": 3, "táo": 2, "lê": 1}
~~~

Khi kiểm tra `word` trong dictionary, bảng băm giúp tìm nhanh số đếm hiện có theo khóa. Trong mô hình khóa có chi phí hash/so sánh hằng số, bảng băm có phân bố tốt và tải phù hợp, tổng \(n\) lượt cập nhật thường có **thời gian kỳ vọng \(O(n)\)**, dùng \(O(u)\) không gian cho \(u\) từ phân biệt.

Nếu từ có độ dài lớn, cần cộng thêm chi phí băm/so sánh và lưu chuỗi. Nếu muốn **đếm không phân biệt chữ hoa/chữ thường hoặc dấu**, phải định nghĩa cách chuẩn hóa trước khi tính khóa; bảng băm không tự quyết định ngữ nghĩa ngôn ngữ.

Thư viện Python có thể làm việc tương tự bằng `collections.Counter`:

~~~python
from collections import Counter

counted = Counter(words)
assert counted["cam"] == 3
~~~

### 13.2. Loại trùng mà vẫn giữ thứ tự xuất hiện đầu tiên

Nếu dùng `set(words)` để lấy các giá trị phân biệt, ta **không nên** coi thứ tự lặp của set là thứ tự gốc được bảo đảm.

Một cách giữ thứ tự lần xuất hiện đầu tiên:

~~~python
def unique_in_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)

    return result


assert unique_in_order(["a", "b", "a", "c", "b"]) == ["a", "b", "c"]
~~~

Hợp đồng được đáp ứng gồm: mọi phần tử trong kết quả là phân biệt, cùng thuộc dữ liệu đầu vào và xuất hiện theo thứ tự lần đầu được gặp. Có thể chứng minh bằng bất biến: sau khi xét \(i\) phần tử, `seen` chứa đúng các giá trị phân biệt của tiền tố ấy, còn `result` liệt kê chúng theo thứ tự xuất hiện đầu tiên.

Khi `n` phần tử có thể hash và được phân bố tốt, thời gian kỳ vọng thường \(O(n)\); bộ nhớ phụ \(O(u)\) với \(u\) giá trị phân biệt.

### 13.3. Ghép nối theo khóa (*hash join*)

Giả sử cần ghép bảng khách hàng với các đơn hàng qua `customer_id`.

Một ý tưởng *hash join*:

1. Xây bảng băm từ ID khách hàng đến bản ghi khách hàng (hoặc danh sách nếu khóa không duy nhất).
2. Duyệt từng đơn hàng và tra cứu khách tương ứng trong bảng băm.
3. Tạo kết quả ghép nếu điều kiện khóa thỏa.

Trong mô hình dữ liệu trong RAM, hash/so sánh rẻ, phân bố tốt và đầu ra không quá lớn, công việc xây bảng và tra cứu có thể liên quan đến \(O(N+M)\) kỳ vọng với \(N,M\) là số hàng hai phía, **cộng chi phí xuất dữ liệu**.

Lưu ý nếu một khóa xuất hiện \(a\) lần ở bảng trái và \(b\) lần ở bảng phải, phép ghép theo khóa có thể sinh ra tới \(a\times b\) dòng cho khóa ấy. Do đó phải tính **kích thước kết quả**: không thể khẳng định mọi hash join có tổng thời gian \(O(N+M)\) bất kể số dòng sinh ra. Hệ quản trị cơ sở dữ liệu còn chịu giới hạn RAM, I/O, phân vùng và chiến lược thực thi.

### 13.4. Cache theo khóa

Một cache có thể ánh xạ:

~~~text
cache_key = (user_id, locale, data_version)
value     = rendered_profile
~~~

Bảng băm giúp tìm dữ liệu cache theo khóa nhanh ở mức cấu trúc. Tuy nhiên một cache hoàn chỉnh còn cần:

- **Chính sách hết hạn** (*TTL*) hoặc vô hiệu hóa khi dữ liệu nguồn thay đổi.
- **Giới hạn kích thước**, quy tắc thay thế phần tử.
- **Đồng bộ** khi nhiều tác vụ truy cập.
- **Phân biệt cache miss với giá trị hợp lệ bằng None/null**.
- **Phân quyền và phân vùng cache** nếu khóa có dữ liệu của nhiều người dùng.

Nếu muốn chính sách LRU với thao tác truy cập/cập nhật có chi phí kỳ vọng hằng số, một thiết kế phổ biến dùng **bảng băm kết hợp danh sách liên kết kép**, chứ không phải bảng băm tự cung cấp mọi hành vi LRU.

### 13.5. Đánh dấu đỉnh đã thăm trong BFS/DFS

Trong thuật toán duyệt đồ thị, tập `visited` có thể dùng `set` hoặc mảng Boolean tùy cách đánh số đỉnh:

~~~python
from collections import deque

def reachable(graph: dict[str, list[str]], start: str) -> set[str]:
    seen = {start}
    queue = deque([start])

    while queue:
        u = queue.popleft()
        for v in graph.get(u, []):
            if v not in seen:
                seen.add(v)
                queue.append(v)

    return seen
~~~

Tập băm cho phép kiểm tra đỉnh đã thăm theo ID chuỗi mà không cần đánh số trước. Trong mô hình băm phù hợp, mỗi đỉnh được thêm vào `seen` một lần và các mục kề được duyệt tương ứng, cho thời gian kỳ vọng thường \(O(V+E)\) đối với vùng đồ thị được xét. Nếu đỉnh đã được mã hóa thành chỉ số nguyên trong \([0,V)\), mảng Boolean có thể đơn giản và tiết kiệm overhead hơn.

### 13.6. Memoization và bảng kết quả trung gian

Khi một hàm thuần túy được gọi lặp lại với **cùng đối số**, có thể lưu kết quả:

~~~python
memo: dict[tuple[int, int], int] = {}

def cached_add(a: int, b: int) -> int:
    key = (a, b)
    if key not in memo:
        memo[key] = a + b
    return memo[key]
~~~

Đây là ví dụ đơn giản nhằm làm rõ khóa tuple. Trong bài toán thật, memoization hữu ích khi phép tính gốc đắt hơn chi phí băm, lưu và tra cứu; với phép cộng hai số nguyên nhỏ, cache thường không có lợi. Khóa cần chứa **đủ các biến ảnh hưởng tới kết quả**, nếu không hai lời gọi khác nhau có thể dùng nhầm cùng kết quả.

### 13.7. Băm phân tán không hoàn toàn là bảng băm nội bộ

Trong hệ thống phân tán, có thể dùng **consistent hashing** để ánh xạ khóa hoặc đối tượng đến các máy chủ sao cho việc thêm/bỏ máy chủ không bắt buộc chuyển **mọi** khóa theo một mô hình nhất định. Đây là ứng dụng ý tưởng băm cho **phân bố dữ liệu giữa các nút**, khác với thao tác giải quyết va chạm của một bảng băm trong RAM.

Một hệ phân tán còn cần xác định replication, nút mất kết nối, failover và tính nhất quán; việc dùng hàm băm không tự giải quyết những vấn đề đó.

## 14. Khi nào nên dùng bảng băm, khi nào nên chọn cấu trúc khác?

### 14.1. Bảng băm so với tra cứu tuyến tính và chỉ mục sắp xếp

| Tình huống | Cấu trúc phù hợp thường gặp | Lý do |
|---|---|---|
| Tra cứu chính xác theo mã trên tập lớn, cập nhật thường xuyên | Map/bảng băm | Tra cứu/chèn/xóa kỳ vọng nhanh khi băm tốt |
| Tập ít phần tử, rất ít truy vấn | Danh sách đơn giản | Tránh chi phí xây và duy trì chỉ mục |
| Khóa nguyên trong miền nhỏ và dày | Mảng đánh địa chỉ trực tiếp | Truy cập \(O(1)\) trường hợp xấu và không cần xử lý va chạm, đổi lại bộ nhớ theo miền khóa |
| Dữ liệu đã sắp xếp, chủ yếu đọc và tra cứu | Mảng sắp xếp + binary search | Tra cứu \(O(\log n)\), thuận lợi khi duyệt theo thứ tự |
| Cần truy vấn phạm vi hoặc duyệt khóa có thứ tự | Cây tìm kiếm cân bằng/chỉ mục B-tree phù hợp | Có cấu trúc thứ tự khóa |
| Cần tìm tiền tố chuỗi | Trie hoặc chỉ mục tiền tố | Khai thác cấu trúc ký tự |
| Cần tìm gần đúng theo khoảng cách | Cấu trúc/chỉ mục theo không gian, tùy bài toán | Hash thông thường hỗ trợ khớp khóa chính xác |
| Cần biểu diễn thứ tự chèn của một tập khóa | Ordered map hoặc kết hợp cấu trúc thứ tự | Không dùng vị trí bucket như một thứ tự nghiệp vụ |

### 14.2. Đánh địa chỉ trực tiếp không phải băm

Nếu khóa là các số nguyên từ \(0\) đến \(M-1\), ta có thể tạo mảng `slots` dài \(M\) và dùng:

~~~text
slots[key] = value
~~~

Không có va chạm vì mỗi khóa hợp lệ có **một vị trí riêng**. Tra cứu chỉ số là \(O(1)\) theo mô hình RAM và không cần hàm phân bố từ miền khóa lớn xuống bảng nhỏ.

Nhưng nếu \(M\) rất lớn còn chỉ có \(n\ll M\) khóa thực sự được dùng, mảng trực tiếp lãng phí \(O(M)\) bộ nhớ. Bảng băm thay bộ nhớ phụ thuộc vào **toàn miền khả dĩ** bằng bộ nhớ liên quan đến **số phần tử đang lưu**, đổi lại phải xử lý va chạm và tải.

### 14.3. Thứ tự lặp không phải thứ tự khóa

Trong Python hiện đại, dictionary giữ **thứ tự chèn** theo hợp đồng ngôn ngữ, nhưng không đồng nghĩa các khóa được sắp xếp tăng dần. Một set không hứa thứ tự lặp ổn định để diễn đạt logic nghiệp vụ.

~~~python
prices = {"P21": 70000, "P07": 150000}

print(list(prices))    # Theo thứ tự chèn, không phải tăng dần theo khóa
print(sorted(prices))  # ["P07", "P21"]
~~~

Nếu cần thứ tự, hãy quy định đó là thứ tự **khóa**, **thời gian chèn**, hay một trường ưu tiên khác. Nếu dùng `sorted`, phải tính thêm chi phí sắp xếp \(O(n\log n)\) phép so sánh trong mô hình thích hợp, không gộp vào một lượt tra cứu hash \(O(1)\).

### 14.4. Đặt đúng câu hỏi trước khi chọn

- Tác vụ chủ đạo là **exact lookup**, **range query**, **prefix search** hay **min/max**?
- Khóa có **ổn định, hashable và dễ so sánh** không?
- Số khóa phân biệt có thể lớn đến đâu? Có giới hạn bộ nhớ không?
- Dữ liệu có do bên ngoài kiểm soát và có rủi ro cố tình gây va chạm không?
- Có cần thứ tự duyệt hoặc khả năng định dạng lưu lâu dài không?
- Kết quả cần trả một giá trị, một danh sách kết quả hay nhiều giá trị cho một khóa?
- Cần bảo đảm độ trễ từng thao tác hay chỉ kỳ vọng/khấu hao tốt?
- Có phải duy trì chỉ mục đồng bộ với dữ liệu nguồn khi cập nhật không?

Bảng băm là công cụ rất mạnh cho truy cập theo khóa, nhưng không nên chọn chỉ vì đã nghe “tra cứu \(O(1)\)”.

## 15. Bất biến và kiểm thử một bảng băm

### 15.1. Bất biến về khóa và vị trí

Với chaining, có thể kiểm tra:

\[
\forall (k,v)\in table,\quad
(k,v)\text{ nằm trong bucket }index_m(k).
\]

Với map có khóa phân biệt:

\[
\forall k,\quad count(k)\le1.
\]

Với địa chỉ mở, các bất biến cần thêm:

- Mỗi cặp đang tồn tại nằm trên **chuỗi dò** của khóa đó.
- Khi tìm khóa hiện hữu, thuật toán không dừng vì một ô `EMPTY` trước khi tới ô chứa khóa.
- Tombstone không bị coi như ô trống chưa từng sử dụng trong tra cứu.
- Số phần tử `size` đếm chính xác các ô đang `OCCUPIED`, không tính tombstone.
- Khi rehash, mọi cặp hiện hữu được đưa lại vào bảng theo kích thước mới.

Một triển khai có thể trả đúng vài ví dụ nhưng vi phạm bất biến sau những chuỗi **chèn → xóa → chèn → mở rộng**.

### 15.2. Kiểm thử tham chiếu bằng dictionary

Với một bảng băm tự cài đặt có API `put/get/delete`, có thể dùng dictionary Python làm mô hình tham chiếu trên một miền khóa đơn giản:

~~~python
table = IntHashMap(capacity=7)
reference: dict[int, str] = {}

operations = [
    ("put", 10, "A"),
    ("put", 17, "B"),
    ("put", 24, "C"),
    ("put", 10, "A2"),
    ("delete", 17, None),
    ("put", 31, "D"),
    ("put", 38, "E"),
    ("put", 45, "F"),
    ("put", 52, "G"),  # khóa mới thứ 6: kích hoạt mở rộng từ 7 bucket
]

for operation, key, value in operations:
    if operation == "put":
        table.put(key, value)
        reference[key] = value
    else:
        table.delete(key)
        del reference[key]

    assert len(table) == len(reference)
    for saved_key, saved_value in reference.items():
        assert table.get(saved_key) == saved_value

for absent_key in (17, 99):
    assert absent_key not in reference
    try:
        table.get(absent_key)
    except KeyError:
        pass
    else:
        raise AssertionError("Phải báo thiếu khóa")
~~~

Đây là phép thử theo **mô hình tham chiếu** trong một số trường hợp, không phải chứng minh hình thức mọi đầu vào đều đúng. Việc kiểm thử còn cần trường hợp:

- Bảng rỗng và tra cứu không có khóa.
- Cập nhật một khóa nhiều lần không tăng `len`.
- Khóa âm, khóa bằng 0, khóa rất lớn và khóa có cùng bucket.
- Xóa khóa đầu/giữa/cuối trong bucket.
- Xóa khóa vắng mặt, chèn lại khóa đã xóa.
- Mở rộng bảng rồi kiểm tra **mọi** cặp trước đó còn tra cứu được.
- Với địa chỉ mở: ô `EMPTY`, `DELETED`, cụm dò vòng qua cuối bảng, bảng gần đầy và giới hạn số lượt dò.
- Khóa mutable hoặc kiểu đặc biệt nếu API có hỗ trợ.
- So sánh khóa/giá trị chứa `None` để tránh nhầm “khóa vắng mặt”.

### 15.3. Kiểm tra bằng tính chất (*property testing*)

Một số tính chất cần đúng cho mọi chuỗi thao tác hợp lệ:

1. **Cập nhật đè:** `put(k,v1); put(k,v2); get(k) == v2` và số phần tử không tăng lần thứ hai.
2. **Tra cứu sau chèn:** sau `put(k,v)`, phải trả `v` nếu không có thao tác tiếp theo đổi/xóa khóa.
3. **Độc lập của khóa va chạm:** xóa `k1` không làm mất `k2` khi `k1 != k2` nhưng `index(k1)==index(k2)`.
4. **Mở rộng bảo toàn ánh xạ:** `rehash` không thay tập các cặp logic.
5. **Xóa rồi tìm:** sau `delete(k)`, tra cứu `k` phải báo không có cho tới khi được chèn lại.
6. **Không làm giả nhiều khóa:** sau \(r\) lần `put` với cùng một khóa, `len` chỉ tăng tối đa 1.
7. **Không vòng vô hạn:** với địa chỉ mở, số lần dò được giới hạn theo khả năng bao phủ của chuỗi dò và trạng thái bảng.

Kiểm thử ngẫu nhiên với một loạt `put/get/delete`, so sánh kết quả với mô hình tham chiếu và **thu nhỏ phản ví dụ** nếu có lỗi giúp phát hiện những sự cố khó thấy trong chuỗi thao tác dài.

## 16. Những lỗi điển hình cần tránh

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Đồng nhất mã băm với khóa | Va chạm làm nhầm dữ liệu | Giữ và so sánh khóa thật |
| Đồng nhất ô bắt đầu với vị trí lưu duy nhất | Không tìm được khóa phải dò tiếp | Triển khai đúng chaining/open addressing |
| Dùng hàm `sum(ord) % m` cho dữ liệu đối kháng | Nhiều chuỗi có thể va chạm dễ dàng | Hàm băm và giới hạn tài nguyên phù hợp |
| Giả định các khóa khác nhau luôn có hash khác nhau | Mất thông tin khi va chạm | Xử lý va chạm như tình huống bình thường |
| Thêm lại khóa cũ thành phần tử mới | Tồn tại nhiều bản ghi cho cùng khóa | Kiểm tra equality trước khi thêm |
| Xóa phần tử dò tuyến tính bằng EMPTY | Có thể làm mất dấu khóa nằm phía sau | Tombstone hoặc thuật toán dời đúng bất biến |
| Dừng tra cứu tại tombstone | Báo vắng mặt sai | Tiếp tục dò, chỉ dừng đúng điều kiện |
| Dò mãi khi bảng đầy | Vòng lặp không dừng | Giới hạn số ô thử và mở rộng thích hợp |
| Dùng một chiến lược dò không bao phủ đủ ô | Có ô trống nhưng vẫn không chèn được | Chứng minh tính bao phủ / chọn tham số đúng |
| Tăng dung lượng mà không rehash | Khóa cũ không còn ở vị trí tìm mới | Tái phân bố toàn bộ cặp |
| Gọi \(O(1)\) là bảo đảm cho mọi truy vấn | Bỏ qua va chạm và chi phí khóa | Ghi rõ kỳ vọng, tải và mô hình |
| Coi `alpha` là tỷ lệ bucket có dữ liệu trong chaining | Diễn giải sai tải | \(\alpha=n/m\) là phần tử trung bình trên bucket |
| Dùng danh sách làm khóa Python | Lỗi unhashable, hoặc ngữ nghĩa mutable | Dùng khóa hashable, ổn định |
| Viết `__eq__` nhưng `__hash__` không nhất quán | Tra cứu lỗi hoặc khóa trùng | Giữ \(a==b\Rightarrow hash(a)==hash(b)\) |
| Dùng `hash()` làm ID bền vững | Giá trị có thể thay đổi và va chạm | Lưu khóa/ID nghiệp vụ thực |
| Trả `None` để báo vắng mặt mà `None` là giá trị hợp lệ | Không phân biệt hai trạng thái | Sentinel, KeyError hoặc cặp found/value |
| Kỳ vọng bảng băm tự sắp xếp | Sai thứ tự báo cáo/kết quả | Dùng ordered structure hoặc sort |
| Chỉ tính số khóa, quên độ dài khóa | Đánh giá thấp chi phí hash/equality | Thêm kích thước byte/bit của khóa |
| Dùng bảng băm để giải quyết mọi truy vấn phạm vi | Không khai thác thứ tự khóa | Chọn cây/chỉ mục thứ tự khi phù hợp |
| Quên giới hạn input ngoài API | Rủi ro hash-flooding và cạn tài nguyên | Dùng hạn mức và cơ chế bảo vệ phù hợp |

## 17. Bài luyện tập có lời giải định hướng

Hãy tính vị trí và mô phỏng từng thao tác **trước khi đọc lời giải**. Với những bài yêu cầu đánh giá độ phức tạp, luôn nêu giả định về chi phí băm, so sánh khóa và phân bố va chạm.

### Bài 1 — Tính chỉ số và tìm va chạm

Một bảng có 7 bucket, dùng `index(k)=k%7`. Chèn các khóa nguyên `10, 17, 24, 5, 12`.

**Yêu cầu:** Tính chỉ số bắt đầu của mỗi khóa. Cặp khóa nào va chạm?

**Lời giải định hướng:**

| Khóa | 10 | 17 | 24 | 5 | 12 |
|---:|---:|---:|---:|---:|---:|
| Chỉ số | 3 | 3 | 3 | 5 | 5 |

Ba khóa 10, 17, 24 cùng bucket 3; hai khóa 5, 12 cùng bucket 5. Va chạm xảy ra dù tổng số khóa ít hơn số bucket.

### Bài 2 — Dò bucket trong chaining

Với \(m=7\), các cặp được thêm vào cuối danh sách tại bucket thích hợp theo thứ tự:

~~~text
(10,"A"), (17,"B"), (24,"C"), (31,"D")
~~~

**Yêu cầu:** Sau khi chèn, bucket 3 chứa gì? Nếu tìm khóa 24 theo thứ tự lưu, cần bao nhiêu lần so sánh khóa?

**Lời giải định hướng:** Bucket 3 chứa danh sách `[(10,"A"),(17,"B"),(24,"C"),(31,"D")]`. Tra cứu 24 so sánh lần lượt với 10, 17, 24, tổng cộng **3 phép so sánh**, trả `"C"`. Nếu dùng chính sách chèn vào đầu danh sách, thứ tự và số so sánh sẽ khác; vì vậy cần nêu chính sách bucket.

### Bài 3 — Cập nhật khóa có va chạm

Một map đã lưu:

~~~text
10 -> "A"
17 -> "B"
24 -> "C"
~~~

Cả ba khóa cùng bucket. Thực hiện `put(17,"B2")`.

**Yêu cầu:** Số phần tử mới là bao nhiêu? Giá trị của 10, 17, 24 thay đổi thế nào?

**Lời giải định hướng:** Số phần tử vẫn **3**, chỉ giá trị của khóa 17 đổi thành `"B2"`. Giá trị của khóa 10 và 24 giữ nguyên. Mã băm trùng **không** có nghĩa những khóa ấy bằng nhau; phải so sánh khóa thật.

### Bài 4 — Dò tuyến tính qua cuối bảng

Bảng 7 ô ban đầu rỗng, `index(k)=k%7` và dùng tuyến dò \((index(k)+i)\%7\). Chèn `10,17,24,5,12`.

**Yêu cầu:** Khóa nào được lưu ở ô 0? Muốn tìm khóa ấy phải xét những ô nào?

**Lời giải định hướng:** Sau lần lượt chèn:

~~~text
ô:    0     1      2      3    4    5    6
khóa: 12   EMPTY  EMPTY   10   17   24    5
~~~

Khóa `12` bắt đầu ở ô 5, rồi ô 6 đều bận, nên lưu tại ô **0** sau khi vòng qua cuối bảng. Tra cứu phải xét đúng **5 → 6 → 0**, không chỉ ô 5.

### Bài 5 — Vì sao xóa ô thành EMPTY là sai?

Dùng bảng của bài trước. Xóa `17` tại ô 4 và biến ô 4 thành EMPTY.

**Yêu cầu:** Tìm khóa 24 có thể sai như thế nào? Cần dùng trạng thái gì?

**Lời giải định hướng:** Tra cứu 24 bắt đầu ở ô 3 (chứa 10), gặp ô 4 EMPTY rồi kết luận vắng mặt, dù 24 vẫn ở ô 5. Cần đặt ô 4 thành **DELETED/TOMBSTONE** hoặc áp dụng một thuật toán dời các phần tử đúng bất biến; tra cứu gặp tombstone phải tiếp tục.

### Bài 6 — Tính hệ số tải

Một bảng có \(m=20\) bucket và \(n=15\) khóa phân biệt.

**Yêu cầu:** Tính \(\alpha\). Sau khi cập nhật giá trị của một khóa đã có, \(\alpha\) bằng bao nhiêu? Nếu thêm một khóa mới thì sao?

**Lời giải định hướng:**

\[
\alpha=\frac{15}{20}=0.75.
\]

Cập nhật khóa có sẵn không tăng \(n\), nên \(\alpha=0.75\). Thêm một khóa mới nếu không thay đổi dung lượng sẽ cho:

\[
\alpha'=\frac{16}{20}=0.80.
\]

Tùy chính sách, bảng có thể **rehash và tăng \(m\)** trước hoặc sau lần chèn ấy, nên hệ số tải thực tế sau thao tác có thể thấp hơn 0.80.

### Bài 7 — Chaining với \(\alpha>1\)

Có 18 khóa lưu trong bảng chaining với 12 bucket.

**Yêu cầu:** Tại sao \(\alpha=1.5\) vẫn có thể hợp lệ? Điều này có nghĩa mọi bucket đều chứa 1 hoặc 2 khóa không?

**Lời giải định hướng:** Chaining cho phép nhiều cặp trong mỗi bucket; \(\alpha=18/12=1.5\) chỉ là **trung bình số khóa mỗi bucket**, không áp đặt cách phân bố cụ thể. Vẫn có thể có bucket rỗng và bucket rất dài. Mô hình băm đều có ý nghĩa khi ước lượng chiều dài kỳ vọng, không chứng minh mọi bucket gần đều.

### Bài 8 — Rehash khi tăng dung lượng

Khóa 24 đang lưu trong bảng 7 bucket ở bucket 3 theo modulo 7. Tăng số bucket lên 14.

**Yêu cầu:** Chỉ số mới của khóa 24 là gì? Nếu chỉ thêm 7 bucket rỗng mà không di chuyển cặp, điều gì xảy ra?

**Lời giải định hướng:**

\[
24\bmod14=10.
\]

Khóa phải được chuyển tới bucket/chuỗi tìm bắt đầu ở chỉ số mới 10. Nếu giữ cặp ở bucket 3, tra cứu theo modulo 14 có thể báo thiếu khóa. Vì thế phải **băm lại các khóa hiện hữu**.

### Bài 9 — Mã băm bằng nhau có chứng minh khóa bằng nhau?

Giả sử \(h(a)=h(b)=105\).

**Yêu cầu:** Kết luận được \(a=b\) không? Chiều logic nào cần bảo đảm để dùng đối tượng làm khóa?

**Lời giải định hướng:** Không thể kết luận \(a=b\), vì đây có thể là va chạm. Với hàm băm và quan hệ bằng nhau nhất quán, yêu cầu:

\[
a=b\Rightarrow h(a)=h(b).
\]

Chiều ngược không bắt buộc. Muốn biết khóa đúng, phải kiểm tra quy tắc equality trên ứng viên.

### Bài 10 — Khóa Python nào không dùng trực tiếp được?

Xét:

~~~python
keys = [
    "SV07",
    17,
    ("SV07", 2026),
    ["SV07", 2026],
    ("SV07", [2026]),
]
~~~

**Yêu cầu:** Phân loại các giá trị có thể dùng làm khóa `dict` dựng sẵn theo ngữ nghĩa mặc định.

**Lời giải định hướng:** Chuỗi, số nguyên và tuple gồm chuỗi+số nguyên là hashable. List không hashable; tuple chứa list cũng không hashable, vì tính hashable đòi các thành phần tham gia tính hash đều phù hợp. Kiểm tra hashable không đồng nghĩa giá trị đã đúng nghiệp vụ hay an toàn làm ID lâu dài.

### Bài 11 — Boolean và khóa số nguyên

Cho:

~~~python
mapping = {True: "A"}
mapping[1] = "B"
~~~

**Yêu cầu:** `len(mapping)` bằng bao nhiêu trong Python? Vì sao?

**Lời giải định hướng:** Bằng **1**, do `True == 1` và mã băm tương thích. Dictionary cập nhật giá trị của khóa logic hiện hữu thay vì thêm khóa thứ hai. Nếu nghiệp vụ bắt buộc phân biệt các loại, hãy gắn thêm nhãn kiểu như `("bool", True)` và `("int", 1)`.

### Bài 12 — Khóa số nguyên âm

Với bảng có \(m=7\), áp dụng Python `key % 7`.

**Yêu cầu:** Khóa `-1` rơi vào chỉ số nào? Vì sao không được tự cho rằng chỉ số phải âm?

**Lời giải định hướng:** Trong Python, `-1 % 7 == 6`, vì phần dư có dấu phù hợp với số chia dương. Do đó chỉ số là **6**, nằm trong khoảng từ 0 tới 6. Khi chuyển ý tưởng sang ngôn ngữ khác, cần xét quy tắc phép dư của ngôn ngữ và chuẩn hóa chỉ số nếu có thể âm.

### Bài 13 — Phân tích chi phí xấu nhất

Một bảng chaining có \(n\) cặp và hàm băm đưa **mọi khóa vào cùng bucket**. Mỗi bucket dùng danh sách tuyến tính.

**Yêu cầu:** Tra cứu khóa không tồn tại cần bao nhiêu phép so sánh khóa? Tổng số so sánh để chèn tuần tự \(n\) khóa phân biệt là bậc nào nếu mỗi lần chèn phải kiểm tra không trùng khóa?

**Lời giải định hướng:** Tra cứu không thành công tại bucket ấy cần **\(n\)** phép so sánh. Khi lần chèn thứ \(i\) phải kiểm tra \(i-1\) khóa đã có, tổng số lần so sánh là:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2).
\]

Điều này minh họa khác biệt giữa kỳ vọng \(O(1)\) mỗi thao tác dưới giả định phân bố tốt và **trường hợp xấu** khi có va chạm tập trung.

### Bài 14 — So sánh bảng băm với tìm kiếm nhị phân

Có \(n\) khóa cố định, dữ liệu đã sắp xếp và cần **truy vấn khoảng** \([a,b]\), không chỉ tìm khóa bằng chính xác.

**Yêu cầu:** Có nên mặc định bảng băm tốt nhất vì tra cứu chính xác thường \(O(1)\) kỳ vọng không?

**Lời giải định hướng:** Không. Bảng băm thường không hỗ trợ duyệt khóa theo thứ tự trực tiếp; truy vấn khoảng có thể phải quét nhiều khóa. Mảng sắp xếp/cây cân bằng hoặc chỉ mục B-tree có thể tìm mốc rồi duyệt vùng phù hợp. Cần tính cả số kết quả \(k\) và chọn cấu trúc theo **thao tác thực tế**.

### Bài 15 — Đếm tần suất và giữ thứ tự

Đầu vào `["b", "a", "b", "c", "a"]`.

**Yêu cầu:** Viết số lần xuất hiện mỗi từ và danh sách giá trị phân biệt theo thứ tự đầu tiên.

**Lời giải định hướng:** Ánh xạ tần suất là:

~~~text
"b" -> 2
"a" -> 2
"c" -> 1
~~~

Danh sách phân biệt theo thứ tự xuất hiện đầu tiên là `["b", "a", "c"]`. Có thể duyệt đầu vào một lần, dùng `dict` để đếm và `set` để đánh dấu đã thấy. Tập băm riêng không tự có hợp đồng về thứ tự trình bày.

### Bài 16 — Dữ liệu đầu vào do bên ngoài điều khiển

Một API công khai nhận danh sách 100.000 khóa chuỗi và chèn vào bảng băm sử dụng hàm `sum(ord(c))%m`.

**Yêu cầu:** Vì sao có rủi ro về hiệu năng và độ an toàn vận hành? Nêu biện pháp.

**Lời giải định hướng:** Nhiều chuỗi khác nhau có cùng tổng mã ký tự, nên kẻ tấn công có thể dễ tạo số lượng lớn khóa va chạm. Với bucket tuyến tính, nhiều lần chèn/tra cứu có thể tăng tới bậc hai tổng số phép so sánh. Cần hàm băm/chính sách chống va chạm phù hợp, giới hạn số lượng/độ dài khóa, hạn mức tài nguyên và các biện pháp bảo vệ request.

### Bài 17 — Hash join và số dòng đầu ra

Có bảng A chứa 3 hàng cùng `customer_id="C1"`, bảng B chứa 4 hàng cùng khóa ấy. Thực hiện inner join trên khóa.

**Yêu cầu:** Với riêng khóa C1, phép ghép có thể sinh bao nhiêu cặp hàng? Vì sao “hash join luôn \(O(N+M)\) tổng thời gian” là một khẳng định thiếu điều kiện?

**Lời giải định hướng:** Có \(3\times4=12\) cặp đầu ra cho khóa C1. Nếu số kết quả rất lớn, riêng việc tạo/ghi kết quả đã có chi phí liên quan đến số dòng xuất. Một phân tích cần cộng **chi phí đầu ra \(K\)**, chẳng hạn kỳ vọng \(O(N+M+K)\) trong mô hình băm phù hợp khi phần khác của thuật toán có chi phí tương ứng; không được bỏ \(K\).

### Bài 18 — Kết thúc của thuật toán dò

Một bảng địa chỉ mở có \(m=5\) ô đều đang bận. Một phép chèn khóa mới thử theo tuyến `(h(k)+i)%5` nhưng không giới hạn số lượt dò.

**Yêu cầu:** Có thể xảy ra gì? Sửa quy tắc thế nào?

**Lời giải định hướng:** Thuật toán có thể lặp lại 5 ô **mãi mãi**, không tìm thấy ô trống. Cần giới hạn tối đa số lượt dò theo quy tắc bao phủ; nếu không tìm được vị trí hợp lệ, tăng bảng/rehash hoặc báo đầy theo hợp đồng. Cũng cần xét tombstone và việc tái sử dụng ô đã xóa.

## 18. Tổng kết và checklist

Năm nguyên tắc quan trọng nhất:

1. **Khóa khác mã băm.** Hàm băm đưa khóa tới vùng lưu/truy xuất, còn việc khớp khóa thật cần một quy tắc bằng nhau nhất quán.
2. **Va chạm là bình thường.** Cần xử lý bằng liên kết riêng hoặc một tuyến dò đúng trong địa chỉ mở; tuyệt đối không âm thầm ghi đè khóa khác.
3. **Tra cứu nhanh có điều kiện.** \(O(1)\) thường là kỳ vọng/khấu hao dưới các giả định về phân bố, hệ số tải và chi phí khóa, không phải cận xấu nhất cho mọi lần.
4. **Xóa và mở rộng không đơn giản.** Tombstone hoặc tái sắp xếp đúng cần thiết trong địa chỉ mở; rehash bảo toàn ánh xạ khi kích thước đổi.
5. **Dùng đúng cấu trúc cho đúng truy vấn.** Hash table tốt cho exact-match lookup; truy vấn thứ tự và khoảng có thể cần cấu trúc khác.

Checklist khi thiết kế hoặc sử dụng bảng băm:

- [ ] **Khóa là gì?** Kiểu, miền hợp lệ, cách chuẩn hóa và quy tắc bằng nhau đã rõ?
- [ ] **Hàm băm có tương thích với equality?** Có giữ \(a==b\Rightarrow h(a)==h(b)\)?
- [ ] **Khóa có ổn định trong thời gian lưu không?** Tránh sửa thành phần tham gia hash/equality.
- [ ] **Có giữ khóa thật để đối chiếu?** Không coi mã băm bằng nhau là khóa bằng nhau.
- [ ] **Va chạm được xử lý thế nào?** Chaining, linear probing hay chiến lược khác?
- [ ] **Mọi thao tác có giữ bất biến không?** Chèn, cập nhật, tra cứu, xóa, chèn lại.
- [ ] **Xóa trong địa chỉ mở có bảo toàn chuỗi dò?** Tombstone khác EMPTY.
- [ ] **Có điều kiện dừng phép dò?** Giới hạn số lượt dò khi bảng đầy hoặc gần đầy.
- [ ] **Hệ số tải đã được giám sát và kiểm soát?** Có chính sách mở rộng/dọn bảng?
- [ ] **Rehash có di chuyển mọi cặp theo kích thước mới không?**
- [ ] **Phân tích chi phí có ghi rõ giả định?** Kỳ vọng, xấu nhất, khấu hao, chi phí khóa dài, số byte và bộ nhớ.
- [ ] **API phân biệt khóa thiếu và giá trị hợp lệ bằng `None`/null?**
- [ ] **Dữ liệu có đến từ nguồn không tin cậy?** Có bảo vệ trước hash-flooding và payload quá lớn?
- [ ] **Có cần thứ tự, phạm vi hay tiền tố?** Nếu có, bảng băm đơn lẻ có đáp ứng tốt không?
- [ ] **Đã kiểm thử những chuỗi thao tác biên?** Va chạm, xóa giữa cụm, cập nhật trùng, mở rộng, khóa âm, bảng rỗng.

**Kết luận:** Bảng băm chuyển một bài toán tra cứu theo khóa thành việc tính vị trí và kiểm tra một số ứng viên. Sức mạnh của nó đến từ sự phối hợp giữa **hàm băm, cách giải quyết va chạm, hệ số tải, quy tắc bằng nhau và chính sách cập nhật bảng**. Hiểu những thành phần này giúp ta giải thích vì sao `dict`/`set` có thể rất hiệu quả, đồng thời nhận biết giới hạn của chúng khi khóa dài, dữ liệu đối kháng, cần thứ tự hoặc bị ràng buộc độ trễ nghiêm ngặt. Đó là nền tảng để dùng cấu trúc dữ liệu đúng đắn trong thuật toán, hệ điều hành, mạng, cơ sở dữ liệu và các hệ thống thực tế.
