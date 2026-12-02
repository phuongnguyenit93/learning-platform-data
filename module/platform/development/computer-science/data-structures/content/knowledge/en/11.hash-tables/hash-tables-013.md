# Khóa thay đổi sau khi chèn và nguy cơ không tìm lại được dữ liệu

Một chương trình dùng **bảng băm (hash table)** để lưu hồ sơ theo mã nhân viên. Ban đầu, đối tượng khóa có mã `"E101"` và chương trình chèn `key → hồ sơ` vào bảng. Sau đó, một thành phần khác sửa thuộc tính mã trong **chính đối tượng khóa** thành `"E202"`. Bảng vẫn giữ mục đã chèn, nhưng lần gọi `get(key)` có thể báo **không tìm thấy**. Tệ hơn, một lần chèn tiếp có thể tạo thêm mục mà về mặt logic đáng lẽ phải trùng khóa.

Lỗi nằm ở **bất biến biểu diễn**: bảng băm chọn vị trí lưu và đường tìm kiếm bằng `hash(key)`, đồng thời dùng **quy tắc bằng nhau (equality)** để phân biệt khóa. Nếu những thông tin làm nên hash hoặc equality đổi **trong khi khóa đang nằm trong bảng**, các mục cũ không tự động được tổ chức lại. Một con trỏ vẫn trỏ đến đúng đối tượng không có nghĩa rằng bảng băm vẫn tìm được đối tượng theo khóa ấy.

Bài thuộc chương **Bảng băm** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào **khóa có thể thay đổi**, hậu quả đối với tra cứu/thêm/xóa, cách thiết kế khóa ổn định và những biện pháp sửa lỗi an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vì sao hash table phải dựa vào cả **giá trị băm** và **quy tắc bằng nhau** khi tìm khóa.
2. Phát biểu bất biến **khóa bằng nhau phải có hash tương thích**, cùng yêu cầu khóa giữ ổn định về hash/equality trong thời gian lưu trữ.
3. Giải thích tại sao sửa một trường tham gia `hash` hoặc `equality` sau khi chèn có thể khiến `get`, `contains` và `remove` hoạt động sai kỳ vọng.
4. Phân biệt **sửa giá trị (value)** với **đổi định danh (key)** và với **sửa thuộc tính không liên quan tới định danh**.
5. Chỉ ra những rủi ro khi dùng đối tượng tùy biến làm khóa của Python `dict`, Java `HashMap` và C++ `std::unordered_map`.
6. Áp dụng cách thay khóa an toàn bằng **kiểm tra xung đột, xóa khóa cũ và chèn khóa mới**, thay vì đột ngột sửa đối tượng khóa.
7. Tự kiểm tra các trường hợp biên: khóa ghép, chuẩn hóa chữ, dữ liệu cache, chỉ mục phụ và truy cập đồng thời.

## 2. Nhắc lại: bảng băm tìm một khóa như thế nào?

Một hash map lưu các cặp `(key, value)`. Với một khóa `k`, các bước cơ bản khi tra cứu thường là:

1. Tính `h = hash(k)`.
2. Dựa trên `h` và sức chứa bảng để xác định **vùng/bucket hoặc chuỗi vị trí ứng viên**.
3. So sánh `k` với các khóa ứng viên bằng quy tắc **equality**.
4. Nếu tìm được khóa tương đương, trả giá trị của mục đó; nếu hết vị trí cần kiểm tra, báo thiếu khóa.

Ví dụ đơn giản hóa bằng chỉ số bucket:

\[
\mathrm{bucket}(k)=\mathrm{hash}(k)\bmod m,
\]

với `m` là số bucket. Đây là **mô hình minh họa**, không phải thuật toán xác định vị trí của mọi thư viện. Một số triển khai dùng open addressing, mặt nạ bit, mã hash đã trộn hoặc metadata bổ sung; nhưng nguyên tắc chung vẫn là **khi tìm lại phải dùng thông tin phù hợp với thông tin đã dùng để chèn**.

```text
Lúc chèn:
key.code = "E101"
hash(key) ────────▶ bucket 2 ──▶ [key → hồ sơ]

Sau khi sửa cùng đối tượng key:
key.code = "E202"
hash(key) ────────▶ bucket 6 ──▶ không tìm thấy mục

Trong khi mục cũ vẫn có thể đang nằm ở bucket 2.
```

Nếu hash của khóa đổi từ vị trí dẫn tới bucket 2 sang vị trí dẫn tới bucket 6, việc tra cứu **không tự chuyển mục cũ sang bucket mới**. Tùy thuật toán, ngay cả khi hash không đổi mà quan hệ equality thay đổi, cấu trúc vẫn có thể vi phạm quy tắc khóa duy nhất.

## 3. Bất biến cốt lõi: hash, equality và sự ổn định

Trong hash map, điều kiện quan trọng là:

\[
\boxed{a \equiv b\ \Longrightarrow\ \mathrm{hash}(a)=\mathrm{hash}(b)}.
\]

Ở đây `a \equiv b` nghĩa là hai khóa được map coi là bằng nhau. Chiều ngược lại **không đúng**: hash trùng chưa chắc là khóa bằng nhau, vì **va chạm băm (collision)** là bình thường.

Đối với khóa `k` đã được chèn, còn cần một **bất biến theo thời gian**:

> Trong suốt thời gian `k` đang là khóa của bảng, những thông tin quyết định `hash(k)` và kết quả so sánh `k` với các khóa khác phải giữ ổn định theo hợp đồng của bảng.

Nói cách khác, bảng phải có thể sử dụng **cùng ý nghĩa định danh** để tìm mục ở thời điểm chèn và ở thời điểm tra cứu sau này.

### Điều gì được phép thay đổi?

| Thành phần | Có thể sửa khi mục đang nằm trong map? | Giải thích |
|---|---|---|
| **Value** của cặp khóa–giá trị | Thường **có**, theo API | Bảng tra vị trí bằng khóa, không phải giá trị |
| Trường của đối tượng khóa **tham gia hash/equality** | **Không được sửa trực tiếp** nếu làm thay đổi kết quả | Làm sai vị trí tìm hoặc quan hệ khóa |
| Trường khóa **không tham gia hash/equality** | Có thể, nếu API và quyền sở hữu cho phép | Không đổi cách nhận diện khóa |
| Bản sao độc lập của một khóa không nằm trong bảng | Có thể | Không tác động đến khóa đã lưu, nếu thực sự là bản sao riêng |
| Quy tắc hash/equality/comparator ở môi trường ngoài | Không được đổi theo cách làm thay đổi ý nghĩa khóa đã lưu | Bảng không tự lập chỉ mục lại khi quy tắc đổi |

**Không cần mọi đối tượng phải bất biến tuyệt đối.** Điều cần thiết là **phần trạng thái tham gia nhận diện khóa** không được biến đổi khi đối tượng đang ở trong bảng. Tuy nhiên, dùng **kiểu khóa bất biến** thường giúp bảo đảm nguyên tắc đó dễ hơn và ít lỗi hơn.

## 4. Diễn tiến lỗi: chèn, thay đổi, tra cứu không thành công

Giả sử bảng có `m=8` bucket và mã số nhân viên là số nguyên. Để dễ quan sát, dùng hash minh họa `h(k)=k.code`:

```text
Bước 1 — chèn:
key.code = 11
bucket = 11 % 8 = 3

bucket 3: [key → "An"]

Bước 2 — sửa trực tiếp:
key.code = 20
Lưu ý: không gọi hàm xóa/chèn của bảng.

Bước 3 — tìm:
bucket = 20 % 8 = 4

bucket 4: không có mục phù hợp
bucket 3: vẫn giữ tham chiếu tới key
```

Điều bất ngờ là **bảng có thể vẫn chứa một mục** (kích thước chưa đổi) nhưng `get(key)` không tìm ra mục đó. Đó là một dạng **khóa bị thất lạc về mặt tra cứu**, không nhất thiết là dữ liệu đã được giải phóng hay mất khỏi bộ nhớ.

**Mức độ xảy ra cụ thể phụ thuộc triển khai**: bộ cấp phát, phép trộn hash, cấu trúc bucket và những tối ưu như so sánh nhanh theo identity có thể ảnh hưởng kết quả một lần truy vấn cụ thể. Nhưng nếu hash/equality của khóa thay đổi khi đang nằm trong bảng, **không còn được bảo đảm** các thao tác tra cứu, thêm, xóa giữ đúng hợp đồng ban đầu.

## 5. Ví dụ Python: khóa hashable nhưng vẫn có thể biến đổi

Các kiểu như `list` và `dict` của Python không thể dùng trực tiếp làm khóa của `dict`. Nhưng **một lớp tùy biến** có thể định nghĩa `__hash__` và `__eq__` dựa trên trường có thể sửa, tạo ra lỗi tinh vi.

```python
class EmployeeKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return (
            isinstance(other, EmployeeKey)
            and self.code == other.code
        )


key = EmployeeKey(11)
employees = {key: {"name": "An"}}

print(len(employees))            # 1
print(employees[key])            # {'name': 'An'}

key.code = 20                    # SAI: đổi trường tham gia hash/equality.

# Kể từ đây, KHÔNG ĐƯỢC dựa vào:
# employees[key]
# key in employees
# del employees[key]
# để luôn cho kết quả như trước khi đổi khóa.

print(list(employees.items()))   # Mục có thể vẫn hiện diện khi duyệt.
```

Trong một bảng băm thông dụng, lần `employees[key]` sau khi đổi mã có thể phát sinh `KeyError`, dù `len(employees)` vẫn bằng `1` và việc duyệt `items()` vẫn thấy đối tượng khóa.

**Quan sát quan trọng:** biến `key` vẫn trỏ tới **cùng một đối tượng**, nhưng hash của đối tượng đó không còn là hash đã dùng lúc chèn. **Giữ nguyên identity không cứu được một khóa có ngữ nghĩa hash thay đổi.**

### Vì sao chỉ kiểm tra “có __hash__” là chưa đủ?

Một đối tượng có thể gọi được `hash(key)` và vẫn là **khóa thiết kế sai**. Khả năng hashable chỉ là điều kiện cơ chế; nó không bảo đảm rằng:

- Hash sẽ không thay đổi theo thời gian.
- Equality không phụ thuộc vào một biến toàn cục có thể đổi.
- Hai đối tượng được xem là bằng nhau luôn có cùng hash.
- Quy tắc bằng nhau giữ tính phản xạ, đối xứng và bắc cầu trên miền khóa dự định.

Hãy kiểm tra **hợp đồng theo thời gian** chứ không chỉ kiểm tra có thể chèn ở một khoảnh khắc.

## 6. Hash không đổi nhưng equality đổi vẫn gây lỗi

Thay đổi một trường dùng trong equality có thể làm sai logic ngay cả khi giá trị hash **không đổi**. Ví dụ sau cố ý đặt hash của mọi khóa bằng `0`, để thấy vấn đề độc lập với việc đổi bucket:

```python
class ConstantHashKey:
    def __init__(self, label):
        self.label = label

    def __hash__(self):
        return 0

    def __eq__(self, other):
        return (
            isinstance(other, ConstantHashKey)
            and self.label == other.label
        )


left = ConstantHashKey("A")
right = ConstantHashKey("B")
data = {left: 1, right: 2}
print(len(data))                 # 2: A và B ban đầu khác nhau.

right.label = "A"               # Hai khóa đang lưu nay bằng nhau.
print(left == right)             # True
print(len(data))                 # 2: bảng không tự loại bớt mục.
```

Đây là **vi phạm bất biến khóa duy nhất về mặt logic**: hai đối tượng được equality mới xem là cùng khóa nhưng bảng vẫn có hai mục được tạo ở thời điểm chúng khác nhau. Giá trị đọc ra có thể phụ thuộc đường tìm kiếm và trạng thái nội bộ của bảng; không còn nên dựa vào việc chọn ra một trong hai giá trị như một quy tắc nghiệp vụ.

**Kết luận:** không đủ để đảm bảo mỗi khóa có hash “ổn định”; **quan hệ bằng nhau giữa những khóa đang lưu cũng phải ổn định**. Trường hợp trên có collision liên tục vì hash cố định, nhưng **nguyên nhân phá tính duy nhất** là đổi equality của khóa sau khi chèn, không phải chỉ việc collision xảy ra.

## 7. Dữ liệu không mất khỏi RAM nhưng có thể không thao tác được qua API

Sau khi sửa sai khóa, người lập trình đôi khi thấy:

| Quan sát | Có thể xảy ra? | Cần hiểu gì? |
|---|---|---|
| `len(map)` vẫn bằng số cũ | Có | Mục lưu trữ chưa tự bị xóa |
| Duyệt `items()` vẫn thấy cặp cũ | Có | Duyệt cấu trúc khác với tra bằng hash hiện tại |
| `get(key)` không tìm thấy | Có | Vị trí tìm theo hash/equality mới không khớp vị trí lưu |
| `remove(key)` không xóa được | Có | Thao tác xóa cũng phải định vị mục bằng khóa |
| Chèn lại cùng đối tượng khóa làm `size` tăng | Có thể, tùy triển khai | Bảng có thể coi khóa là mục mới ở đường tìm khác |
| Dùng mã cũ để tra ra đúng mục | Không nên giả định | Đối tượng khóa đang lưu đã đổi trạng thái |
| Tự động `rehash` sẽ luôn chữa dữ liệu | Không được bảo đảm | Bảng không có nghĩa vụ sửa vi phạm hợp đồng của người dùng |

**Không nên coi việc duyệt `items()` hoặc thay đổi ngược thuộc tính khóa là quy trình phục hồi tổng quát.** Chúng có thể hỗ trợ chẩn đoán trong chương trình cụ thể, nhưng phương án khắc phục đáng tin cậy là **khôi phục một tập dữ liệu chuẩn, bảo đảm khóa hợp lệ, rồi xây lại chỉ mục** theo chính sách được kiểm soát.

Nếu đã xuất hiện hai mục nay được xem là cùng khóa, cần quyết định rõ phải giữ giá trị nào, có cần gộp hay báo lỗi không. Bảng băm không thể tự suy ra ý nghĩa nghiệp vụ.

## 8. Khóa không thể sửa trực tiếp và khóa có thể sửa gián tiếp

Một số ngôn ngữ/thư viện cố gắng ngăn lỗi từ lớp kiểu dữ liệu. Ví dụ, khóa của `std::unordered_map` C++ được giữ trong cặp có phần `const Key`, nên các API thông thường **không cho phép sửa trực tiếp đối tượng khóa qua iterator**.

Tuy vậy, `const` ở lớp ngoài không luôn bảo vệ mọi trạng thái liên quan đến định danh:

- Một khóa có thể chứa **con trỏ** tới đối tượng khác; dữ liệu đích có thể vẫn bị sửa.
- Hash/equality có thể phụ thuộc vào **cấu hình bên ngoài**, bộ đếm hoặc locale thay đổi.
- Một kiểu tùy biến có thể có trạng thái nội bộ thay đổi được ngoài ý muốn của API.
- Cơ chế sửa vượt qua ràng buộc kiểu bằng ép kiểu không hợp lệ hoặc sửa bộ nhớ trực tiếp có thể phá hợp đồng của container.

Mấu chốt vẫn là **trạng thái mà hash và equality quan sát phải ổn định**, không chỉ đối tượng khóa trông có vẻ `const` hay thuộc một kiểu được gọi là “immutable”.

## 9. Ví dụ Java: HashMap với khóa có trường mutable

Java `HashMap` dùng `hashCode()` và `equals()` của khóa. Nếu các phương thức đó dựa trên trường có thể sửa, mã sau biểu diễn cùng loại rủi ro:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

class EmployeeKey {
    private String code;

    EmployeeKey(String code) {
        this.code = code;
    }

    void setCode(String newCode) {
        this.code = newCode;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof EmployeeKey)) {
            return false;
        }
        EmployeeKey other = (EmployeeKey) obj;
        return Objects.equals(code, other.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

class Demo {
    public static void main(String[] args) {
        EmployeeKey key = new EmployeeKey("E101");
        Map<EmployeeKey, String> employees = new HashMap<>();

        employees.put(key, "An");
        System.out.println(employees.get(key));  // An

        key.setCode("E202");  // SAI: đổi định danh khóa đang lưu.

        // Từ đây, kết quả get/remove không còn được bảo đảm.
        System.out.println(employees.size());    // Vẫn có thể là 1.
    }
}
```

Trong một triển khai `HashMap` điển hình, mã băm của khóa được sử dụng khi đưa mục vào bucket; sửa `code` sau đó không tự chuyển mục. `get(key)` có thể trả `null` sau khi sửa. Cần lưu ý `null` cũng có thể là giá trị hợp lệ trong một số map, vì vậy dùng `null` làm kết luận “chắc chắn không có mục” phải xét hợp đồng API.

### Cách tốt hơn ở Java

Đối với ID được dùng làm khóa, ưu tiên **`String` hoặc một kiểu value object bất biến**, ví dụ:

```java
Map<String, String> employees = new HashMap<>();
employees.put("E101", "An");

// Nếu nghiệp vụ thực sự đổi mã định danh:
String value = employees.remove("E101");
if (value != null) {
    employees.put("E202", value);
}
```

Đây là mô hình chuyển khóa cơ bản; nó cần được mở rộng nếu `null` là value hợp lệ, có xung đột ở khóa đích hoặc có nhiều luồng cập nhật. Bước chuyển khóa phải có **chính sách kiểm tra tồn tại và nguyên tử** phù hợp hoàn cảnh.

## 10. C++ std::unordered_map: đừng cho hash theo dữ liệu bên ngoài có thể đổi

`std::unordered_map<Key, T>` biểu diễn các khóa bên trong container như phần `const Key` của mục. Điều đó giúp tránh việc sửa khóa thông thường qua iterator:

```cpp
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> ages{
        {"E101", 25},
        {"E202", 30}
    };

    auto it = ages.find("E101");
    if (it != ages.end()) {
        it->second = 26;         // OK: sửa value.
        // it->first = "E303";   // Không hợp lệ: key là const.
    }

    ages.erase("E101");          // Xóa dưới khóa cũ.
    ages.emplace("E303", 26);    // Chèn dưới khóa mới.
}
```

Trường `first` là khóa, còn `second` là giá trị. Khi muốn đổi khóa, **xóa mục cũ và thêm mục mới** là con đường trực tiếp của API. Nếu cần giữ giá trị có chi phí di chuyển lớn, có thể cân nhắc API **node handle** như `extract` từ C++17, rồi đổi khóa trên nút đã tách và `insert` trở lại. Cần xử lý trường hợp chèn trở lại **thất bại vì trùng khóa**, cũng như bảo đảm không làm mất nút khi có lỗi.

### “Khóa const” không bảo vệ mọi quan hệ gián tiếp

Giả sử key là một con trỏ tới `Employee` và hàm băm **đọc trực tiếp trường `employee.code`** của đối tượng được trỏ đến. Khi `code` thay đổi, hash của **con trỏ xét như một khóa nghiệp vụ** cũng đổi dù giá trị địa chỉ con trỏ không đổi. Lỗi nằm ở **hash/equality đọc trạng thái bên ngoài có thể thay đổi**.

Nếu mục tiêu là định danh theo **địa chỉ đối tượng**, hãy sử dụng chính sách hash/equality theo identity phù hợp. Nếu mục tiêu là định danh theo **mã nhân viên**, hãy lưu bản sao **mã ổn định** làm key; không nên dùng con trỏ rồi hash theo thuộc tính có thể sửa của đối tượng đích.

## 11. JavaScript Map: trường hợp khóa đối tượng theo identity

Không phải mọi cấu trúc được gọi là “map” đều quyết định khóa giống nhau. Trong JavaScript, `Map` so sánh khóa đối tượng theo **identity** (cùng tham chiếu đối tượng), không tự hash theo các thuộc tính bên trong.

```javascript
const key = { code: "E101" };
const employees = new Map();

employees.set(key, "An");
key.code = "E202";

console.log(employees.get(key));                 // "An"
console.log(employees.has(key));                 // true
console.log(employees.get({ code: "E202" }));    // undefined
```

Ở ví dụ này, sửa `key.code` **không làm mất khả năng tra cứu qua cùng đối tượng `key`**, vì danh tính khóa là **identity**, không phải nội dung `code`. Nhưng nếu ứng dụng cần tra bằng **một đối tượng mới có cùng mã**, cách thiết kế này lại không đáp ứng nhu cầu.

Đối với ánh xạ theo mã nhân viên, dùng `Map<string, Value>` với khóa chuỗi ID thường rõ ràng hơn:

```javascript
const employees = new Map();
employees.set("E101", { name: "An", department: "ENG" });

// Có thể đổi thuộc tính của value mà không đổi key.
employees.get("E101").department = "OPS";
console.log(employees.get("E101").name); // "An"
```

**Bài học:** “thay đổi đối tượng khóa” chỉ nguy hiểm cho cấu trúc khi nó thay đổi **cách cấu trúc nhận diện khóa**. Với identity-key map, sửa thuộc tính không tham gia identity có thể an toàn về tra cứu, nhưng vẫn có thể gây lỗi **nghiệp vụ** nếu người khác nghĩ `code` chính là khóa logic.

## 12. Khi nào được sửa đối tượng vẫn đang được dùng làm khóa?

Hãy tách **trạng thái định danh** khỏi **trạng thái dữ liệu**. Ví dụ:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class EmployeeId:
    branch: str
    code: str


@dataclass
class EmployeeProfile:
    name: str
    department: str


records = {
    EmployeeId("HN", "007"): EmployeeProfile("An", "ENG")
}

# Sửa value: an toàn với cách xác định key.
records[EmployeeId("HN", "007")].department = "OPS"
print(records[EmployeeId("HN", "007")].department)  # OPS
```

`EmployeeId` là một kiểu **khóa ghép bất biến**. `EmployeeProfile` là value có thể thay đổi mà không ảnh hưởng tới vị trí tìm khóa.

**Giới hạn của `frozen=True`:** nó chặn gán thuộc tính thông thường cho dataclass, nhưng không biến mọi đối tượng lồng bên trong thành bất biến sâu. Trong ví dụ, hai trường khóa đều là `str`, vốn bất biến, nên phù hợp. Nếu một trường khóa chứa danh sách hoặc đối tượng tùy biến có thể sửa, cần kiểm tra sâu hơn; một kiểu `frozen` chứa trường không hashable có thể không dùng được làm khóa.

### Nếu cần “đổi mã” thì đó là đổi key, không phải sửa value

Giả sử người dùng `("HN","007")` được đổi mã thành `("HN","008")`. Quy tắc đúng là **chuyển ánh xạ** từ khóa cũ sang khóa mới, sau khi kiểm tra mã đích chưa thuộc một nhân viên khác. Đây là thao tác nghiệp vụ có khả năng phát sinh xung đột, cần được thực hiện **có chủ đích**.

## 13. Quy trình đổi khóa an toàn: kiểm tra, xóa cũ, chèn mới

Khi chỉ mục không cho trùng khóa và nguồn dữ liệu chính là map, có thể dùng quy trình:

1. Giữ nguyên **khóa cũ còn hợp lệ**, không sửa nó trước.
2. Tạo **khóa mới bất biến** bằng quy tắc chuẩn hóa và equality nhất quán.
3. Kiểm tra khóa cũ tồn tại và khóa mới chưa gây xung đột.
4. Lấy giá trị của mục cũ.
5. Xóa ánh xạ cũ và chèn ánh xạ mới.
6. Nếu có chỉ mục phụ hoặc hệ thống khác, cập nhật chúng như **một đơn vị nhất quán**.

Ví dụ Python:

```python
def rename_key(index, old_key, new_key):
    if old_key not in index:
        raise KeyError(f"Không tìm thấy khóa cũ: {old_key!r}")
    if old_key == new_key:
        return
    if new_key in index:
        raise ValueError(f"Khóa đích đã tồn tại: {new_key!r}")

    # Giả định đây là dict đơn luồng, có keys bất biến/hợp lệ,
    # không bị đổi đồng thời và value có thể chuyển nguyên tham chiếu.
    value = index[old_key]
    del index[old_key]
    index[new_key] = value


index = {
    ("HN", "007"): {"name": "An"},
    ("HN", "009"): {"name": "Bình"},
}

rename_key(index, ("HN", "007"), ("HN", "008"))
print(index[("HN", "008")])  # {'name': 'An'}
print(("HN", "007") in index)  # False
```

Hàm này minh họa **ngữ nghĩa**; nó **không cung cấp giao dịch nguyên tử** hoặc cơ chế rollback khi cấp phát thất bại trong lúc chèn khóa mới. Trong cơ sở dữ liệu hoặc hệ thống đa luồng, cần **transaction**, khóa hoặc thao tác có tính nguyên tử phù hợp. Nếu phải bảo toàn dữ liệu khi xảy ra mọi lỗi giữa chừng, hãy xây dựng/kiểm tra cấu trúc mới hoặc dùng công cụ chuyển khóa có bảo đảm mạnh hơn.

**Không đảo thứ tự thành “sửa key trước, rồi xóa”**: khi thuộc tính định danh đã bị sửa, `remove(old_key_object)` có thể không còn định vị được mục cũ.

## 14. Nếu khóa đã bị sửa sai thì phục hồi thế nào?

Khi phát hiện đối tượng khóa đã đổi hash/equality lúc đang nằm trong bảng, không có một lời gọi `get` hay `rehash` chung nào được bảo đảm sẽ sửa mọi tình huống. Một hướng xử lý đáng tin cậy là:

1. **Ngừng thao tác ghi** vào bảng bị ảnh hưởng hoặc cô lập nó.
2. **Thu thập dữ liệu từ nguồn đáng tin cậy**, như bản ghi chính hoặc bản sao có mã định danh ổn định. Nếu phải duyệt bảng hiện tại để cứu dữ liệu, cần ghi nhận đây là thao tác phục hồi theo đặc tính triển khai, không phải bảo đảm mọi tình huống.
3. **Chuẩn hóa và kiểm tra tính duy nhất** theo quy tắc khóa cuối cùng, giải quyết các bản ghi xung đột.
4. **Tạo bảng băm mới** bằng các khóa bất biến hoặc trạng thái hash/equality đã được ổn định.
5. **Thay thế bảng cũ** một cách nhất quán với chỉ mục liên quan và phép đọc của hệ thống.

Điều này khác với “đổi hash của đối tượng thêm một lần để tìm lại”: cách đó có thể tình cờ giúp một triển khai cụ thể nhưng **không phải chiến lược hệ thống an toàn**.

### Vì sao nên xây mới thay vì cố sửa nội bộ?

Nếu một số khóa đã đổi, bảng hiện tại có thể vừa sai **vị trí bucket**, vừa có **nhiều mục hiện tương đương**, vừa có giá trị cũ/mới mâu thuẫn. Một bảng mới được xây lại từ **khóa chuẩn ổn định** cho phép xác định rõ:

- Có bao nhiêu khóa phân biệt thực sự?
- Phần tử nào được giữ nếu dữ liệu trùng?
- Có cần giữ lịch sử hoặc ghi log những xung đột?
- Các chỉ mục phụ nào phải được xây lại?

Đó là cách chuyển từ **sửa lỗi cục bộ khó kiểm soát** sang **tái thiết lập bất biến** một cách có thể xác minh.

## 15. Khóa ghép: một trường thay đổi cũng có thể làm hỏng hash

Khóa ghép thường có dạng `(branch, employee_id)`. Một trong hai thành phần có thể là thông tin định danh:

```text
("HN", "007")  → hồ sơ A
("HCM", "007") → hồ sơ B
```

Nếu khóa là tuple chứa các `str` bất biến, cách này an toàn hơn một đối tượng mutable mà hash đọc từ hai trường có thể sửa. Cả hai thành phần phải được xác định **trước khi chèn** và dùng nhất quán khi tra cứu.

```python
employees = {
    ("HN", "007"): {"name": "An"},
    ("HCM", "007"): {"name": "Bình"},
}

# Sửa tên — value, không đổi key:
employees[("HN", "007")]["name"] = "An Nguyễn"

# Đổi mã — thao tác chuyển key rõ ràng:
rename_key(employees, ("HN", "007"), ("HN", "008"))
```

Không nên chuyển `"007"` thành số `7` nếu số 0 ở đầu là một phần của mã định danh nghiệp vụ. Không tự ý `casefold`/`strip` khóa nếu yêu cầu của hệ thống coi chữ hoa/thường hoặc khoảng trắng là khác nhau. Một bước chuẩn hóa khóa có thể gộp hai bản ghi; cần dùng cùng chính sách ở thời điểm chèn, tìm và chuyển khóa.

### Sửa kiểu dữ liệu lồng trong tuple cũng không tự an toàn

Tuple trong Python là cấu trúc **không thể thay đổi phần tử của tuple**, nhưng nếu nó chứa **đối tượng tùy biến** có `__hash__` dựa trên trạng thái mutable, hash của tuple vẫn có thể thay đổi theo đối tượng lồng bên trong. **Bất biến vỏ ngoài không đồng nghĩa bất biến ngữ nghĩa hash của mọi thành phần.**

## 16. Từ điển, cache và chỉ mục ngược

Lỗi khóa thay đổi đặc biệt nguy hiểm trong những hệ thống kết hợp nhiều cấu trúc dữ liệu.

### Cache dùng bảng băm

Cache có thể lưu `request_key → result`. Nếu khóa dựa trên một đối tượng yêu cầu bị sửa trong lúc cache còn lưu mục, lần kiểm tra cache sau có thể trả **cache miss giả**, tạo thêm bản ghi trùng logic và tiêu tốn bộ nhớ.

Một cách phòng ngừa:

- Tạo **khóa chuẩn bất biến** từ các tham số ảnh hưởng đến kết quả, ví dụ tuple chứa mã bất biến hoặc một cấu trúc khóa đã freeze.
- Không đưa trực tiếp đối tượng mutable đang được nhiều thành phần chia sẻ vào map khi hash/equality đọc các thuộc tính ấy.
- Khi tham số cấu thành khóa thay đổi, **tạo khóa mới** thay vì sửa đối tượng khóa cũ.

### LRU cache: map và danh sách liên kết đôi

Một LRU cache thường có `hash map: key → node`, cộng danh sách liên kết đôi để thay đổi thứ tự gần đây nhất. Nếu khóa bị đổi trực tiếp:

1. Bảng băm có thể không tìm được `node` theo khóa.
2. Nút LRU vẫn có thể nằm trong danh sách liên kết.
3. Thao tác loại bỏ nút ở cuối có thể không xóa đúng mục của map, gây lệch hai cấu trúc.

Vì vậy, **khóa ổn định là điều kiện để giữ bất biến đồng bộ** giữa bảng băm và danh sách. Khi xóa cache entry phải xóa cả mục map và nút liên kết tương ứng; khi thay khóa phải cập nhật mọi cấu trúc theo cùng chính sách.

### Đồ thị: bảng băm ánh xạ định danh đỉnh

Một cách lưu đồ thị là `vertex_id → adjacency_list`. Nếu sửa trực tiếp ID của đối tượng đang được dùng làm khóa, các cạnh tham chiếu ID cũ có thể trở thành **dangling reference về mặt logic**. Tốt hơn, dùng **ID bất biến** cho đỉnh, còn tên hiển thị hoặc thuộc tính có thể thay đổi nằm trong dữ liệu gắn với đỉnh.

## 17. Đồng thời: khóa ổn định vẫn chưa đủ

Ngay cả khi mỗi khóa là bất biến, chương trình có nhiều luồng vẫn cần **cơ chế đồng bộ** để tránh hai thao tác chèn/xóa xen kẽ sai.

Ví dụ, hai luồng cùng muốn chuyển mã từ `"E101"` sang `"E202"`:

- Luồng A kiểm tra `E202` chưa tồn tại.
- Luồng B chèn `E202`.
- Luồng A tiếp tục xóa `E101` rồi chèn `E202`.

Nếu không có giao thức nguyên tử, kết quả có thể **ghi đè mục của B**, mất dữ liệu hoặc vi phạm quy tắc nghiệp vụ.

**Một hash map thread-safe cho từng thao tác riêng** chưa tự bảo đảm chuỗi `contains → remove → put` là **một giao dịch nguyên tử**. Nếu tính duy nhất quan trọng, phải sử dụng khóa, transaction hoặc thao tác tổng hợp nguyên tử theo hợp đồng của kho lưu trữ.

Ngoài ra, một luồng **đang sửa các trường của một khóa mutable** trong khi luồng khác đọc để hash/equality có thể tạo **data race** trong ngôn ngữ yêu cầu đồng bộ, hoặc kết quả quan sát không nhất quán. Cách an toàn nhất là **không bao giờ sửa trạng thái định danh của khóa đang nằm trong map**.

## 18. Ảnh hưởng đến độ phức tạp và hiệu năng

Với `n` cặp khóa–giá trị và hàm băm có chất lượng phù hợp, hash table thường có:

| Thao tác | Chi phí thường phân tích | Điều kiện |
|---|---|---|
| `get(key)` | Kỳ vọng `O(1)` | Hash/equality hợp lệ, tải được kiểm soát, chi phí hash/so sánh khóa `O(1)` theo mô hình |
| `put(key,value)` | Kỳ vọng `O(1)` hoặc khấu hao phù hợp khi có rehash | Có thể có lần tái phân bố `O(n)` |
| `remove(key)` | Kỳ vọng `O(1)` | Định vị được khóa hợp lệ |
| Duyệt `n` mục | `\Theta(n)` | Mỗi mục cần được thăm một lần |
| Xây lại chỉ mục `n` mục | Kỳ vọng `O(n)` | Chi phí lấy hash/so sánh và cấp phát phù hợp |

Nếu khóa là chuỗi dài `L` ký tự, **tính hash từ nội dung** thường cần `O(L)` nếu chưa có kết quả được lưu phù hợp. Khi đó không nên diễn giải `O(1)` là thời gian tuyệt đối không phụ thuộc độ dài khóa.

**Khi khóa đã bị sửa, các bảo đảm hiệu năng trên không còn liên quan đến việc tra đúng mục mong muốn**: một thao tác `get` chạy rất nhanh và trả “không có” vẫn là sai về **tính đúng đắn**. Ưu tiên đầu tiên là **duy trì bất biến hash/equality**; tối ưu tốc độ chỉ có ý nghĩa sau đó.

### Đổi khóa có chi phí bao nhiêu?

Trong mô hình hash map thông thường, **xóa một khóa hợp lệ rồi chèn khóa mới** tốn kỳ vọng `O(1)` cho thao tác map, nhưng còn có thể:

- Phát hiện xung đột khóa mới.
- Cập nhật nhiều chỉ mục phụ.
- Tái băm khi bảng tăng sức chứa.
- Sao chép hoặc di chuyển giá trị lớn.
- Cập nhật giao dịch ở hệ thống lưu trữ bên ngoài.

Vì vậy, không được đánh đồng “đổi một thuộc tính trong đối tượng `O(1)`” với “đổi định danh khóa an toàn `O(1)` và luôn không có điều kiện”.

## 19. Ngộ nhận và lỗi thường gặp

| Ngộ nhận/lỗi | Vì sao sai? | Cách phòng tránh |
|---|---|---|
| “Có tham chiếu cùng đối tượng là chắc chắn `get` được” | Đường tìm dựa trên hash/equality, không chỉ identity | Giữ phần trạng thái định danh bất biến |
| “Chỉ hash không đổi là đủ” | Equality giữa các khóa vẫn có thể đổi | Giữ cả quan hệ equality ổn định |
| “Hai khóa có hash giống nhau là cùng khóa” | Collision khác trùng khóa | Dùng equality để phân biệt |
| “Mọi đối tượng Python hashable đều an toàn làm khóa” | `__hash__` có thể phụ thuộc trường mutable | Dùng kiểu khóa bất biến và tuân thủ hợp đồng |
| “Sửa value và sửa key là như nhau” | Value không quyết định vị trí tra cứu; key có | Chỉ sửa value khi thay đổi dữ liệu |
| “`const Key` trong C++ bảo vệ cả dữ liệu mà con trỏ khóa trỏ đến” | `const` của phần tử không đóng băng trạng thái ngoài | Không hash theo dữ liệu bên ngoài có thể đổi |
| “Mọi Map với khóa đối tượng hoạt động như Python dict” | JavaScript `Map` so khóa đối tượng theo identity | Xác định hợp đồng equality của từng API |
| “Đổi key trước rồi remove sau sẽ được” | Sau khi đổi, `remove` có thể không tìm được mục | Remove bằng khóa cũ còn hợp lệ trước khi đổi |
| “Cứ rehash là sửa được bảng đã bị hỏng” | Không có bảo đảm phục hồi khóa mutated | Xây lại từ dữ liệu chuẩn đáng tin cậy |
| “Đã `get` trả none/null thì chắc chắn khóa không tồn tại” | Null có thể là value hợp lệ; khi khóa hỏng còn có lookup miss giả | Phân biệt missing/value, giữ invariants |
| “Thao tác map riêng lẻ thread-safe thì chuyển khóa cũng atomic” | Kiểm tra/xóa/chèn là nhiều bước | Đồng bộ hoặc transaction |
| “Bộ nhớ không rò thì không có lỗi” | Mục vẫn ở RAM nhưng không thể tìm đúng | Kiểm tra tính tìm lại được, không chỉ kích thước |

## 20. Checklist khi thiết kế khóa cho bảng băm

Trước khi dùng một kiểu làm key, hãy tự hỏi:

1. **Danh tính khóa là gì?** ID bất biến, tuple các trường hay identity của đối tượng?
2. **Equality so những trường nào?** Có bỏ sót hoặc tính thừa trường biến đổi theo thời gian?
3. **Hash tương thích với equality không?** Hai khóa bằng nhau có luôn có hash bằng nhau?
4. **Những trường đó có sửa được không?** Nếu có, làm sao bảo đảm không sửa khi khóa nằm trong bảng?
5. **Có trạng thái bên ngoài ảnh hưởng không?** Locale, cấu hình, dữ liệu được trỏ đến, đồng hồ hoặc biến toàn cục?
6. **Kiểu khóa có bất biến sâu hợp lý không?** Tuple/frozen object chứa thành phần mutable nguy hiểm không?
7. **Khi đổi ID, API sẽ làm gì?** Xóa–chèn lại, kiểm tra trùng, cập nhật chỉ mục, xử lý rollback?
8. **Có chính sách chuẩn hóa khóa nhất quán không?** Case, Unicode, số 0 ở đầu, khoảng trắng?
9. **Có bản ghi trùng sau đổi khóa không?** Phải reject, merge hay overwrite theo quy tắc?
10. **Kết quả thiếu khóa có thể bị nhầm với value hợp lệ không?** Có dùng `None`, `null` hoặc sentinel riêng?
11. **Có nhiều thành phần cùng giữ khóa không?** Cache, LRU, đồ thị, database index phải được đồng bộ?
12. **Có nhiều luồng không?** Thao tác chuyển khóa có cần atomic/transaction không?

## 21. Bài tập vận dụng

**Bài 1 — Xác định bucket.** Trong hash table minh họa `bucket(k)=k.code % 8`, khóa có `code=11` được chèn vào bucket nào? Nếu sửa `code=20` mà không xóa/chèn lại, việc tra cứu bắt đầu ở bucket nào?

**Gợi ý:** Chèn ở bucket `11%8=3`; sau sửa, tra từ bucket `20%8=4`. Nếu mục còn ở bucket 3, tra cứu có thể không tìm thấy.

**Bài 2 — Trường được sửa có an toàn?** Map dùng khóa `employee_id` dạng chuỗi; value là `{"name":"An","department":"ENG"}`. Sửa `department` thành `"OPS"` có làm đổi hash của key không?

**Gợi ý:** Không, nếu hash/equality dựa trên chuỗi `employee_id` độc lập. Sửa value không đổi vị trí tra cứu theo key.

**Bài 3 — Equality đổi nhưng hash không đổi.** Hai đối tượng khóa có hash luôn bằng `0`, equality so theo `label`. Ban đầu `label` lần lượt `"A"` và `"B"`, đều đã chèn. Nếu sửa nhãn thứ hai thành `"A"`, bất biến nào có thể bị phá?

**Gợi ý:** Hai mục hiện được xem là cùng khóa logic dù `size` vẫn có thể bằng 2; tính duy nhất và ý nghĩa của tra cứu không còn đáng tin cậy.

**Bài 4 — Đọc mã Python lỗi.** Cho lớp có `__hash__` và `__eq__` đều dùng trường `code`. Mã tạo `d={key:value}` rồi đổi `key.code`. Tại sao `key in d` không nhất thiết trả `True`?

**Gợi ý:** Hash tính lúc tìm có thể khác hash dùng để đặt mục ban đầu; mục không tự chuyển bucket.

**Bài 5 — Khóa ghép.** Cần định danh nhân viên theo `(branch, employee_id)`. Chọn giữa (a) tuple hai chuỗi bất biến, (b) đối tượng mutable có hai trường dùng để hash. Phương án nào dễ bảo toàn bất biến hơn?

**Gợi ý:** (a) thường an toàn hơn nếu các chuỗi và tuple bất biến. Với (b), phải bảo đảm không sửa hai trường khi khóa đang lưu.

**Bài 6 — Chuyển khóa.** Map có `("HN","007") → profile`, muốn chuyển thành `("HN","008")`. Viết các bước cần làm, bao gồm xử lý khi mã đích đã tồn tại.

**Gợi ý:** Kiểm tra nguồn tồn tại; kiểm tra đích không trùng; giữ value; xóa nguồn khi khóa cũ còn hợp lệ; chèn khóa mới; đồng bộ các chỉ mục liên quan. Dùng transaction nếu cần tính nguyên tử.

**Bài 7 — JavaScript.** Với `const key={code:"A"}; const m=new Map([[key,1]])`, sửa `key.code="B"` có làm `m.get(key)` mất giá trị không? `m.get({code:"B"})` thì sao?

**Gợi ý:** `m.get(key)` vẫn trả 1 vì dùng identity. Đối tượng mới `{code:"B"}` khác tham chiếu nên không phải cùng key; kết quả `undefined` khi chưa có mục tương ứng.

**Bài 8 — Cache LRU.** Một cache giữ `Map<key,node>` và danh sách đôi. Nếu key bị sửa khiến map không tìm được node, hãy nêu hai bất biến có thể bị ảnh hưởng.

**Gợi ý:** Khả năng tra từ key tới node và sự đồng bộ giữa những mục trong map với các nút đang nằm trong danh sách. Việc loại một node phải tương ứng với loại đúng key ở map.

**Bài 9 — Tìm lỗi thiết kế.** `EmployeeKey.__hash__` lấy hash từ `employee_id`, nhưng `__eq__` so cả `employee_id` và `display_name`. `display_name` thay đổi được. Có rủi ro gì dù `hash` không đổi?

**Gợi ý:** Quan hệ equality giữa các khóa có thể đổi sau khi chèn, phá bất biến duy nhất hoặc ý nghĩa tra cứu. Đưa `display_name` sang value nếu nó không phải định danh, hoặc bảo đảm trường dùng trong equality cũng ổn định.

**Bài 10 — Chính sách phục hồi.** Bảng đã chứa khóa mutated và xuất hiện hai mục nay bằng nhau theo equality. Có thể chỉ gọi `rehash` để quyết định giữ mục nào không?

**Gợi ý:** Không có bảo đảm chung. Cần thu thập dữ liệu đáng tin, giải quyết trùng theo chính sách nghiệp vụ và dựng lại map bằng khóa ổn định.

## 22. Tổng kết

**Một khóa hashable chưa chắc là một khóa an toàn.** Bảng băm phụ thuộc vào **hash và equality** để tổ chức dữ liệu. Nếu những thông tin tạo nên chúng thay đổi **sau khi khóa đã được chèn**, bảng không tự điều chỉnh vị trí mục, nên các thao tác `get`, `contains` hoặc `remove` có thể không tìm được dữ liệu, dù mục vẫn nằm trong cấu trúc. Ngay cả khi hash không đổi, thay đổi equality có thể làm hai mục đang lưu trở thành **khóa trùng logic**.

Giải pháp bền vững là **giữ định danh khóa ổn định**: dùng chuỗi ID, số nguyên hoặc khóa ghép bất biến; đặt thuộc tính thay đổi được vào **value**; và khi thực sự cần đổi định danh, thực hiện **kiểm tra xung đột, xóa khóa cũ, chèn khóa mới**, kèm đồng bộ/transaction khi cần. Sự khác nhau giữa Python `dict`, Java `HashMap`, C++ `unordered_map` và JavaScript `Map` nhắc rằng phải hiểu **hợp đồng nhận diện khóa** của API đang dùng.

Bảo toàn bất biến này là điều kiện tiên quyết để tận dụng tra cứu kỳ vọng `O(1)` của bảng băm mà không đánh đổi tính đúng đắn. Nó cũng giúp các cấu trúc xây trên hash table — như **set, cache LRU, chỉ mục theo ID và bảng tra đỉnh đồ thị** — vận hành nhất quán, an toàn và có thể bảo trì.
