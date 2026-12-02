# Tích Descartes, bộ giá trị và biểu diễn dữ liệu có cấu trúc

Một nền tảng học tập có hai cấp độ **cơ bản/nâng cao**, hai ngôn ngữ **tiếng Việt/tiếng Anh** và hai hình thức **bài viết/video**. Có bao nhiêu cách kết hợp ba lựa chọn? Làm sao lưu mỗi cách kết hợp để chương trình không nhầm «nâng cao, tiếng Việt, video» với «cơ bản, tiếng Anh, bài viết»? Và nếu một số cách kết hợp chưa được cung cấp, chúng ta biểu diễn điều đó như thế nào?

Những câu hỏi này nối một khái niệm toán học đơn giản — **tích Descartes** (*Cartesian product*) — với **bộ giá trị có thứ tự** (*tuple*), **quan hệ** (*relation*), bảng cơ sở dữ liệu, cách biểu diễn đối tượng trong chương trình và thuật toán sinh tổ hợp. Hiểu đúng các khái niệm giúp xây dựng nền tảng khoa học máy tính: từ tư duy logic, tập hợp và đếm số trường hợp đến cấu trúc dữ liệu, truy vấn SQL và đánh giá độ phức tạp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết và đọc định nghĩa tích Descartes của hai hoặc nhiều tập hợp.
2. Phân biệt **bộ giá trị có thứ tự** với tập hợp, phân biệt tích Descartes với tập con, tập lũy thừa và cách ghép từng cặp.
3. Tính số phần tử của tích Descartes hữu hạn và xử lý trường hợp tập rỗng.
4. Biểu diễn tuple bằng Python, JSON, bản ghi có tên trường và hàng dữ liệu có lược đồ.
5. Giải thích vì sao một quan hệ là **tập con của tích Descartes**, và vì sao một bảng SQL không hoàn toàn giống tập hợp toán học.
6. Sinh tổ hợp bằng `itertools.product`, hiểu `CROSS JOIN` và tránh sự bùng nổ số trường hợp khi dữ liệu lớn.

## 1. Tích Descartes là gì?

Cho hai tập hợp:

```text
A = {1, 2}
B = {"vi", "en"}
```

**Tích Descartes** của `A` và `B`, ký hiệu `A × B`, là tập hợp **tất cả các cặp có thứ tự** `(a, b)` sao cho `a ∈ A` và `b ∈ B`:

$$
A \times B=\{(a,b)\mid a\in A,\ b\in B\}.
$$

Ta liệt kê được:

```text
A × B = {
  (1, "vi"),
  (1, "en"),
  (2, "vi"),
  (2, "en")
}
```

Mỗi cặp có **hai vị trí mang vai trò khác nhau**: vị trí đầu thuộc `A`, vị trí thứ hai thuộc `B`. Nếu `A` là cấp độ học và `B` là ngôn ngữ, bộ `("co_ban", "vi")` mô tả một cấu hình gồm cấp độ cơ bản và ngôn ngữ tiếng Việt.

Điều kiện thuộc tích Descartes được kiểm tra **theo từng vị trí**:

$$
(a,b)\in A\times B
\quad\Longleftrightarrow\quad
a\in A\ \text{và}\ b\in B.
$$

Không có yêu cầu `A` và `B` phải chứa cùng loại phần tử: tập thứ nhất có thể gồm số, tập thứ hai có thể gồm chuỗi; việc tạo cặp vẫn hợp lệ.

### Hai cách nhìn trực quan

**Dạng bảng:** mỗi hàng đại diện một phần tử của `A`, mỗi cột đại diện một phần tử của `B`.

| Giá trị từ `A` | `"vi"` từ `B` | `"en"` từ `B` |
| --- | --- | --- |
| `1` | `(1, "vi")` | `(1, "en")` |
| `2` | `(2, "vi")` | `(2, "en")` |

**Dạng sơ đồ:** lấy lần lượt **mỗi** phần tử của tập thứ nhất, ghép với **mọi** phần tử của tập thứ hai.

```mermaid
flowchart LR
    A1["1"] --> C1["(1, vi)"]
    A1 --> C2["(1, en)"]
    A2["2"] --> C3["(2, vi)"]
    A2 --> C4["(2, en)"]
```

Đây là nguyên tắc «lựa chọn độc lập ở các vị trí»; nếu có các ràng buộc giữa lựa chọn, tích Descartes tạo **mọi ứng viên**, còn quy tắc sẽ lọc bớt những ứng viên không hợp lệ.

## 2. Bộ giá trị (tuple): thứ tự và vị trí là một phần ý nghĩa

Một **bộ giá trị có thứ tự** (*tuple*) là một dãy hữu hạn gồm các thành phần tại những vị trí xác định. Ví dụ:

```text
(101, "vi")                 cặp (2-tuple)
("nang_cao", "en", "video")  bộ ba (3-tuple)
()                          bộ rỗng (0-tuple)
(7,)                        bộ một phần tử (1-tuple trong Python)
```

### 2.1. Thứ tự có quan trọng không?

**Có.** Nói chung:

$$
(a,b)\ne(b,a)\quad\text{khi }a\ne b.
$$

Ví dụ `("HV01", "BH02")` có thể được quy định là *(mã học viên, mã bài học)*. Đảo thành `("BH02", "HV01")` sẽ đặt giá trị vào sai vai trò, ngay cả khi cả hai cùng có kiểu chuỗi.

Từ đó, **`A × B` không nhất thiết bằng `B × A`** với tư cách là hai tập các cặp có thứ tự, dù khi `A` và `B` hữu hạn thì chúng có cùng số phần tử. Có thể tạo ánh xạ đổi chỗ `(a,b) ↦ (b,a)` giữa hai tích, nhưng ánh xạ này không khiến hai cặp có thứ tự trở thành một.

### 2.2. Tuple khác tập hợp như thế nào?

| Đặc điểm | Bộ giá trị `(a,b)` | Tập hợp `{a,b}` |
| --- | --- | --- |
| **Thứ tự** | Có: thành phần thứ nhất và thứ hai khác vai trò | Không: thứ tự liệt kê không quyết định phần tử |
| **Lặp giá trị** | Được: `(3,3)` có hai vị trí | `{3,3} = {3}` chỉ có một phần tử |
| **Độ dài/số vị trí** | `(x)` có một vị trí, `(x,x)` có hai vị trí | Tập không ghi nhận số lần lặp |
| **Truy cập** | Qua vị trí hoặc tên trường khi có lược đồ | Qua phép thuộc tập hợp |
| **Ý nghĩa điển hình** | Một bản ghi có các vai trò cố định | Một nhóm phần tử không xét thứ tự |

Hai tuple bằng nhau khi **cùng số vị trí** và **các phần tử tương ứng bằng nhau**. Một tuple có thể chứa nhiều loại dữ liệu; vai trò của mỗi vị trí phải được quy định trong lược đồ hoặc hợp đồng.

### 2.3. Bộ ba và tích của ba tập hợp

Cho:

```text
Cấp độ:    L = {"co_ban", "nang_cao"}
Ngôn ngữ:  N = {"vi", "en"}
Hình thức: H = {"bai_viet", "video"}
```

Tích Descartes của ba tập là:

$$
L\times N\times H
=\{(\ell,n,h)\mid \ell\in L,\ n\in N,\ h\in H\}.
$$

Mỗi bộ ba mang thứ tự *(cấp độ, ngôn ngữ, hình thức)*. Ví dụ:

```text
("co_ban",  "vi", "bai_viet")
("co_ban",  "vi", "video")
("co_ban",  "en", "bai_viet")
("co_ban",  "en", "video")
("nang_cao", "vi", "bai_viet")
("nang_cao", "vi", "video")
("nang_cao", "en", "bai_viet")
("nang_cao", "en", "video")
```

**Lưu ý về dấu ngoặc:** một phần tử của `(L × N) × H` có dạng `((\ell,n),h)`, còn một phần tử của `L × (N × H)` có dạng `(\ell,(n,h))`. Chúng là các cấu trúc lồng khác nhau nếu xét nghiêm ngặt, nhưng có cách chuyển đổi tự nhiên, một-một, sang bộ ba phẳng `(\ell,n,h)`. Trong lập trình, không nên nhầm tuple lồng `(("co_ban","vi"),"video")` với tuple phẳng `("co_ban","vi","video")`.

## 3. Quy tắc đếm: bao nhiêu bộ giá trị có thể tạo?

Nếu `A` có `m` phần tử và `B` có `n` phần tử, mỗi lựa chọn trong `A` có thể ghép với `n` lựa chọn từ `B`. Vì vậy:

$$
|A\times B|=|A|\cdot |B|=m n
$$

với hai tập **hữu hạn**. Khái quát cho `k` tập hữu hạn:

$$
\left|A_1\times A_2\times\cdots\times A_k\right|
=\prod_{i=1}^{k}|A_i|.
$$

Chẳng hạn 2 cấp độ × 2 ngôn ngữ × 2 hình thức tạo **`2×2×2=8`** bộ ứng viên. Nếu thêm 5 chủ đề và 3 loại thiết bị, số cách kết hợp là **`2×2×2×5×3=120`**.

### Các trường hợp đặc biệt

- Nếu **một tập thành phần rỗng**, chẳng hạn `A=∅` và `B` bất kỳ, thì `A×B=∅`: không thể tạo cặp vì không có giá trị cho một vị trí.
- Nếu chỉ có **một tập** `A`, tích một thừa số có thể xem là các bộ một thành phần `(a)` với `a∈A`.
- Tích của **không có tập thành phần nào** được quy ước là tập chứa **đúng một bộ rỗng** `{()}`. Quy ước này giúp quy tắc nhân và thuật toán sinh tổ hợp hoạt động nhất quán với phần tử đơn vị của phép nhân là 1.
- Nếu một tập có một phần tử, nó vẫn là **một lựa chọn hợp lệ**, không làm số bộ bằng 0.

Trong ứng dụng, trường hợp **không có tiêu chí** có thể tương ứng một cấu hình rỗng hợp lệ; trường hợp **có tiêu chí nhưng danh sách lựa chọn rỗng** lại tạo ra không cấu hình nào. Phân biệt chúng giúp tránh những lỗi ở màn hình lọc, cấu hình hoặc công cụ sinh dữ liệu kiểm thử.

## 4. Tích Descartes khác những phép toán quen thuộc nào?

Các phép toán sau có thể tạo ra số phần tử tương tự trong một số ví dụ nhưng **cấu trúc kết quả khác nhau**.

| Phép toán | Ý nghĩa | Ví dụ khi `A={1,2}` và `B={"x","y"}` |
| --- | --- | --- |
| `A × B` | Mọi cặp có thứ tự, một phần tử từ mỗi tập | `(1,"x"), (1,"y"), (2,"x"), (2,"y")` |
| `A ∪ B` | Mọi phần tử xuất hiện ở ít nhất một tập | `1, 2, "x", "y"` |
| `A ∩ B` | Các phần tử đồng thời thuộc hai tập | `∅` trong ví dụ này |
| `P(A)` | Tập lũy thừa, chứa mọi tập con của `A` | `∅, {1}, {2}, {1,2}` |
| `A × A` | Mọi cặp có thứ tự từ `A`, cho phép cùng giá trị ở hai vị trí | `(1,1), (1,2), (2,1), (2,2)` |

**Tập con không phải bộ giá trị.** Cụ thể, `{1,2}` và `{2,1}` là cùng một tập, còn `(1,2)` và `(2,1)` là hai tuple khác nhau.

**Tích Descartes cũng không phải «ghép phần tử cùng chỉ số».** Với các dãy:

```text
[1, 2]  và  ["x", "y"]
```

Ghép theo vị trí cho `(1,"x"),(2,"y")` (hai cặp), trong khi tích Descartes tạo **bốn cặp**. Trong Python, thao tác ghép theo vị trí thường dùng `zip`; tạo tích Descartes dùng `itertools.product`.

### Tích và xác suất độc lập không phải một khái niệm

Tích Descartes liệt kê **các kết quả khả dĩ** khi mỗi vị trí có một tập giá trị. Nó **không tự khẳng định các lựa chọn có xác suất độc lập** hoặc mọi tổ hợp đều có thể xảy ra trong thế giới thật. Muốn tính xác suất của mỗi bộ, ta cần mô hình phân bố xác suất và các điều kiện phụ thuộc; muốn kiểm tra khả thi, ta cần ràng buộc nghiệp vụ.

## 5. Từ tích Descartes đến quan hệ toán học

Một **quan hệ hai ngôi** giữa `A` và `B` là một **tập con** của `A×B`:

$$
R\subseteq A\times B.
$$

Tích Descartes đưa ra **tất cả các cặp có thể hình thành theo miền giá trị**; quan hệ `R` chỉ giữ những cặp **thỏa tính chất ta đang mô tả**.

Ví dụ:

```text
Học viên: H = {"HV01", "HV02"}
Bài học:  B = {"BH01", "BH02", "BH03"}

H × B gồm 2 × 3 = 6 cặp ứng viên.

Đã hoàn thành = {
  ("HV01", "BH01"),
  ("HV01", "BH03"),
  ("HV02", "BH02")
}
```

Quan hệ `DaHoanThanh` có **3 cặp**, là tập con của `H×B`. Một cặp **không xuất hiện** trong quan hệ không nhất thiết chứng minh học viên «chưa hoàn thành» nếu dữ liệu chưa được cập nhật hoặc có lỗi thu thập; ý nghĩa của sự vắng mặt cần được quy định.

### 5.1. Thuộc tính của một quan hệ

Quan hệ có thể biểu diễn một thuộc tính như «đã hoàn thành», «là bạn của» hoặc «có quyền truy cập». Tùy bài toán, một quan hệ trên `A×A` có thể được khảo sát về:

- **Phản xạ:** mọi `a` đều có `(a,a)∈R`.
- **Đối xứng:** nếu `(a,b)∈R` thì `(b,a)∈R`.
- **Bắc cầu:** nếu `(a,b)∈R` và `(b,c)∈R` thì `(a,c)∈R`.

Chẳng hạn «bằng nhau» là quan hệ phản xạ, đối xứng và bắc cầu. «Lớn hơn» trên các số không phản xạ, không đối xứng nhưng bắc cầu. Các thuộc tính này giúp biểu diễn cấu trúc logic của dữ liệu, chọn thuật toán kiểm tra và tránh suy diễn sai.

### 5.2. Hàm số là một quan hệ có điều kiện bổ sung

Một hàm `f:A→B` có thể xem là tập các cặp `(a,f(a))` thuộc `A×B`, với điều kiện:

> Với **mỗi** `a∈A` có **đúng một** `b∈B` sao cho `(a,b)` thuộc quan hệ của hàm.

Quan hệ «học viên đã hoàn thành bài học» thường **không phải hàm từ học viên sang bài học**, vì một học viên có thể hoàn thành nhiều bài. Ngược lại, nếu quy định «mỗi mã học viên ánh xạ tới đúng một tên hiển thị hiện hành», ta có mô hình hàm từ mã học viên sang tên hiển thị (trong phạm vi trạng thái và thời điểm được xác định).

Không phải quan hệ nào cũng là hàm. Phân biệt này quan trọng khi chọn giữa một trường đơn, danh sách giá trị và bảng liên kết nhiều-nhiều.

## 6. Tuple trong lập trình: vị trí, kiểu và tên trường

Về toán học, tuple cho biết **có bao nhiêu vị trí và giá trị nào tại mỗi vị trí**. Trong chương trình, ta còn cần biểu diễn kiểu dữ liệu, kiểm tra tính hợp lệ và cách truy cập từng trường.

### 6.1. Tuple trong Python

```python
phien_ban = ("nang_cao", "vi", "video")

print(phien_ban[0])        # nang_cao
print(phien_ban[1])        # vi
print(len(phien_ban))      # 3

bo_mot_phan_tu = ("vi",)
bo_rong = ()

print(type(bo_mot_phan_tu))  # <class 'tuple'>
print((1, 2) == (2, 1))     # False
print((3, 3))                # (3, 3)
```

Trong Python, tuple có **độ dài và danh sách tham chiếu vị trí cố định**: không thể gán lại `phien_ban[0]`. Nhưng **tính bất biến chỉ ở cấu trúc ngoài**; nếu một thành phần là danh sách có thể thay đổi, nội dung của danh sách đó vẫn thay đổi được. Type hint cũng không tự động kiểm tra tất cả kiểu tại thời điểm chạy.

### 6.2. Vì sao tuple theo vị trí dễ bị nhầm?

Xét hai bộ:

```python
ban_ghi_dung = ("HV01", "BH02")
ban_ghi_nham = ("BH02", "HV01")
```

Python nhìn thấy cả hai đều là `tuple[str, str]`; chỉ dựa vào kiểu chuỗi không thể biết đâu là mã học viên, đâu là mã bài học. Nếu mã ở hai miền có định dạng trùng nhau, lỗi đảo vị trí càng khó phát hiện.

Vì vậy, khi dữ liệu trở thành đối tượng dùng xuyên nhiều lớp chương trình, hãy đưa **tên trường** vào cấu trúc thay vì buộc mọi người nhớ ý nghĩa của chỉ số 0, 1, 2.

### 6.3. Bản ghi có tên trường và lược đồ

Một cách viết rõ hơn với `dataclass`:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PhienBanBaiHoc:
    cap_do: str
    ngon_ngu: str
    hinh_thuc: str


ban = PhienBanBaiHoc(
    cap_do="nang_cao",
    ngon_ngu="vi",
    hinh_thuc="video",
)

print(ban.ngon_ngu)  # vi
```

Lớp `PhienBanBaiHoc` mô tả cùng một bộ ba giá trị nhưng cho phép truy cập `ban.ngon_ngu` thay vì `ban[1]`. `frozen=True` không cho gán lại trường theo cơ chế của dataclass, nhưng **không tự xác thực miền giá trị** (ví dụ một chuỗi `"xx"` vẫn có thể được truyền vào nếu không thêm kiểm tra). Với hệ thống thực tế, cần một **lược đồ** (*schema*) và bước kiểm tra những giá trị hợp lệ.

| Cách biểu diễn | Ưu điểm | Điều cần chú ý |
| --- | --- | --- |
| Tuple theo vị trí | Gọn, rõ thứ tự, thuận tiện cho thuật toán | Ý nghĩa của vị trí dễ bị quên; khó mở rộng hợp đồng |
| Dict/object có khóa | Tên trường rõ ràng, thuận tiện trao đổi dữ liệu | Có thể thiếu/thừa trường nếu không xác thực |
| Dataclass/record có tên | Phân biệt vai trò từng thuộc tính, tự mô tả hơn | Type hint không thay thế validation khi chạy |
| Bảng quan hệ | Dùng lược đồ, khóa và các ràng buộc dữ liệu | Cần xác định khóa, quan hệ và ngữ nghĩa NULL |

### 6.4. JSON biểu diễn được gì?

Một bộ ba có thể trao đổi qua JSON dưới dạng mảng:

```json
["nang_cao", "vi", "video"]
```

hoặc đối tượng:

```json
{
  "cap_do": "nang_cao",
  "ngon_ngu": "vi",
  "hinh_thuc": "video"
}
```

**Mảng JSON có thứ tự**, nên có thể mang vai trò tương tự một tuple theo vị trí nếu hợp đồng xác định chính xác số phần tử và kiểu của từng vị trí. Tuy nhiên, JSON không có kiểu tuple cố định riêng: bản thân một mảng không tự nói «phần tử 0 là cấp độ». **Đối tượng JSON** có tên trường, nhưng cũng cần schema để kiểm tra bắt buộc, kiểu, tập giá trị và các quy tắc liên trường.

Trong thiết kế API, việc chuyển `["nang_cao","vi","video"]` thành một đối tượng có tên trường thường dễ bảo trì hơn khi dữ liệu cần đi qua nhiều dịch vụ. Dẫu vậy, chọn cấu trúc nào còn phụ thuộc kích thước, hiệu năng và hợp đồng đã công bố.

## 7. Tích Descartes và cơ sở dữ liệu quan hệ

Mô hình quan hệ toán học xem dữ liệu quan hệ là **tập các tuple** trên những miền thuộc tính xác định. Một bảng có các cột `hoc_vien_id` và `bai_hoc_id` có thể được hiểu như tập những cặp định danh đáp ứng một quan hệ như «đã hoàn thành».

Tuy nhiên, **SQL không hoàn toàn giống quan hệ tập hợp thuần túy**:

- Kết quả SQL thường theo **ngữ nghĩa đa tập (bag)**: các hàng trùng có thể xuất hiện nhiều lần, trừ khi sử dụng `DISTINCT` hoặc ràng buộc loại trùng.
- SQL có `NULL` và logic ba giá trị (*true/false/unknown*) trong nhiều phép so sánh; một phép so sánh với `NULL` thường không cho `TRUE`.
- Các hàng không có thứ tự mặc định bảo đảm; cần `ORDER BY` khi muốn sắp xếp kết quả.
- Lược đồ, khóa chính, khóa ngoại và ràng buộc xác định ý nghĩa và tính toàn vẹn của dữ liệu thực.

### 7.1. CROSS JOIN chính là cách tạo mọi cặp hàng

Giả sử bảng `hoc_vien` có 2 hàng và bảng `bai_hoc` có 3 hàng. Câu truy vấn:

```sql
SELECT h.id AS hoc_vien_id,
       b.id AS bai_hoc_id
FROM hoc_vien AS h
CROSS JOIN bai_hoc AS b;
```

trả về **6 hàng**, mỗi hàng ghép một học viên với một bài học, nếu dữ liệu đúng như giả định. Đây là thao tác tương đương tích Descartes giữa **hai tập hợp hàng đầu vào** về ý tưởng ghép cặp.

```text
hoc_vien     bai_hoc
HV01         BH01
HV02         BH02
             BH03

Kết quả:
HV01, BH01
HV01, BH02
HV01, BH03
HV02, BH01
HV02, BH02
HV02, BH03
```

Kết quả trên chỉ nói **đây là tất cả cặp ứng viên**. Không thể suy ra cả 6 cặp đã đăng ký hoặc đã hoàn thành bài.

### 7.2. Quan hệ thực tế thường là một phần của tích

Nếu có bảng `da_hoan_thanh(hoc_vien_id, bai_hoc_id)` chứa 3 cặp hợp lệ, có thể truy vấn các cặp đã hoàn thành bằng:

```sql
SELECT d.hoc_vien_id, d.bai_hoc_id
FROM da_hoan_thanh AS d;
```

Khi muốn lấy tên học viên và tên bài học tương ứng, dùng `JOIN` có điều kiện khóa:

```sql
SELECT h.ten AS ten_hoc_vien,
       b.tieu_de AS tieu_de_bai_hoc
FROM da_hoan_thanh AS d
JOIN hoc_vien AS h
  ON d.hoc_vien_id = h.id
JOIN bai_hoc AS b
  ON d.bai_hoc_id = b.id;
```

Phép nối có điều kiện này **khác `CROSS JOIN` không điều kiện**: nó chỉ ghép những hàng có khóa phù hợp. Nếu cần tất cả ứng viên rồi lọc, có thể dùng `CROSS JOIN` với `WHERE`, nhưng không nên sinh vô điều kiện số lượng tổ hợp khổng lồ rồi mới lọc trong ứng dụng.

### 7.3. Các phép thao tác quan hệ liên quan

| Thao tác | Ký hiệu/SQL điển hình | Tác dụng |
| --- | --- | --- |
| Tích Descartes | `A × B` / `CROSS JOIN` | Tạo mọi cặp kết hợp |
| Chọn (*selection*) | `σ_điều_kiện(R)` / `WHERE` | Giữ các hàng thỏa điều kiện |
| Chiếu (*projection*) | `π_các_thuộc_tính(R)` / `SELECT` | Giữ các thuộc tính cần dùng; trong đại số quan hệ tập hợp bỏ trùng |
| Nối (*join*) | `R ⋈ S` / `JOIN ... ON` | Ghép các hàng theo quan hệ tương ứng |

Đại số quan hệ tập hợp và kết quả SQL có sự khác nhau về hàng trùng/`NULL`, nên khi chuyển các ký hiệu toán học thành truy vấn thật, phải kiểm tra ngữ nghĩa cụ thể.

### 7.4. Khóa và tính toàn vẹn

Trong bảng `da_hoan_thanh`, nếu mỗi học viên chỉ có một bản ghi hoàn thành cho mỗi bài, cặp `(hoc_vien_id, bai_hoc_id)` có thể là một **khóa ghép** (*composite key*). Một ràng buộc duy nhất trên hai cột giúp ngăn lưu hai hàng giống hệt cặp định danh đó.

Khóa ngoại đến bảng học viên/bài học giúp tránh tham chiếu mã không tồn tại theo chính sách cơ sở dữ liệu. Chúng làm cho tập dữ liệu thực tế gần hơn với quan hệ **được định nghĩa trên các miền giá trị hợp lệ**, nhưng vẫn cần quy tắc nghiệp vụ để bảo đảm một cặp được đánh dấu «hoàn thành» có đủ điều kiện.

## 8. Sinh tích Descartes trong Python

Thư viện chuẩn Python có `itertools.product` để tạo các bộ từ nhiều iterable hữu hạn:

```python
from itertools import product

cap_do = ("co_ban", "nang_cao")
ngon_ngu = ("vi", "en")
hinh_thuc = ("bai_viet", "video")

ung_vien = product(cap_do, ngon_ngu, hinh_thuc)

for bo in ung_vien:
    print(bo)
```

Kết quả là tám bộ ba theo thứ tự vòng lặp:

```text
('co_ban', 'vi', 'bai_viet')
('co_ban', 'vi', 'video')
('co_ban', 'en', 'bai_viet')
('co_ban', 'en', 'video')
('nang_cao', 'vi', 'bai_viet')
('nang_cao', 'vi', 'video')
('nang_cao', 'en', 'bai_viet')
('nang_cao', 'en', 'video')
```

Các giá trị trong mỗi bộ luôn đúng thứ tự **cấp độ → ngôn ngữ → hình thức**. Thứ tự mà generator **phát ra** phụ thuộc thứ tự duyệt của các iterable đầu vào; về mặt **tập hợp toán học**, thứ tự liệt kê các bộ không phải thuộc tính của tích Descartes.

### 8.1. Khác gì với `zip`?

```python
from itertools import product

a = [1, 2]
b = ["x", "y"]

print(list(zip(a, b)))
# [(1, 'x'), (2, 'y')]

print(list(product(a, b)))
# [(1, 'x'), (1, 'y'), (2, 'x'), (2, 'y')]
```

`zip` ghép phần tử ở **cùng vị trí** và dừng khi iterable ngắn nhất hết (trong chế độ mặc định). `product` ghép **mọi phần tử** từ mỗi iterable với nhau.

### 8.2. Ghép một tập với chính nó

```python
print(list(product([0, 1], repeat=2)))
# [(0, 0), (0, 1), (1, 0), (1, 1)]
```

Tham số `repeat=2` tương ứng hai vị trí cùng chọn từ miền `{0,1}`. Nó **cho phép lặp giá trị** như `(0,0)` và vẫn phân biệt `(0,1)` với `(1,0)`. Đây không phải hoán vị không lặp, cũng không phải tổ hợp không xét thứ tự.

### 8.3. Trường hợp rỗng

```python
print(list(product([], ["vi"])))
# []

print(list(product()))
# [()]
```

Trường hợp thứ nhất có một miền lựa chọn rỗng nên không thể sinh bộ hợp lệ. Trường hợp thứ hai có **không miền lựa chọn**, vì vậy cho một bộ rỗng theo quy ước toán học.

### 8.4. Sinh ứng viên rồi áp dụng ràng buộc

Tích Descartes đưa ra mọi cấu hình, nhưng một ứng dụng có thể chỉ hỗ trợ một phần. Giả sử nền tảng chưa cung cấp video **nâng cao bằng tiếng Anh**:

```python
from itertools import product

cap_do = ("co_ban", "nang_cao")
ngon_ngu = ("vi", "en")
hinh_thuc = ("bai_viet", "video")

def duoc_ho_tro(bo: tuple[str, str, str]) -> bool:
    cap, ngon, hinh = bo
    return not (cap == "nang_cao" and ngon == "en" and hinh == "video")

hop_le = [
    bo
    for bo in product(cap_do, ngon_ngu, hinh_thuc)
    if duoc_ho_tro(bo)
]

print(len(hop_le))  # 7
print(("nang_cao", "en", "video") in hop_le)  # False
```

Ở đây:

- **Tích Descartes** có `8` phần tử: miền tất cả các lựa chọn về mặt cấu trúc.
- **Quan hệ được hỗ trợ** có `7` bộ: tập con sau khi áp dụng quy tắc.
- **Dữ liệu đã thực sự xuất bản** có thể còn ít hơn `7` nếu nhóm biên soạn chưa tạo đủ bài tương ứng.

Phân biệt ba lớp «có thể kết hợp», «được phép/hỗ trợ» và «đã tồn tại» giúp không tạo ra các đường dẫn hoặc bản ghi giả trong ứng dụng.

### 8.5. Lưu ý về tính «lười» (*lazy*) và bộ nhớ

`itertools.product` trả về một iterator, vì vậy có thể duyệt từng bộ mà không cần **lưu mọi kết quả đồng thời**. Tuy nhiên, trong cách triển khai Python, nó **thu thập các iterable đầu vào vào các nhóm giá trị (pools)** trước khi sinh kết quả. Do đó nó không phù hợp với đầu vào vô hạn và vẫn dùng bộ nhớ để chứa các miền đầu vào.

```python
from itertools import product

for cap, ngon, hinh in product(
    ("co_ban", "nang_cao"),
    ("vi", "en"),
    ("bai_viet", "video"),
):
    # Có thể xử lý từng bộ ngay tại đây.
    print(cap, ngon, hinh)

# list(product(...)) sẽ giữ tất cả các bộ đã sinh trong bộ nhớ.
```

Với các miền nhỏ, chuyển thành `list` thuận tiện cho giao diện hoặc kiểm thử. Với nhiều miền lớn, nên xử lý từng bộ, giới hạn số ứng viên, hoặc tìm cách kiểm tra điều kiện trước khi sinh toàn bộ tích.

## 9. Kích thước tổ hợp và độ phức tạp

Nếu có `k` miền, miền thứ `i` có `n_i` lựa chọn, số bộ cần sinh là:

$$
N=\prod_{i=1}^{k}n_i.
$$

Đây là số **kết quả cần xem xét**, chưa tính thời gian tính toán bổ sung cho từng kết quả. Nếu tạo bộ dài `k` và xử lý từng vị trí, tổng công việc có thể ở bậc **`O(kN)`**; nếu các kiểm tra trên mỗi bộ tốn nhiều thời gian hơn, chi phí thực còn lớn hơn.

Ví dụ một hệ thống gợi ý cần ghép 100 học viên, 50 khóa học, 20 ca học và 10 phòng:

```text
100 × 50 × 20 × 10 = 1.000.000 bộ ứng viên
```

Một triệu bộ chưa có nghĩa một triệu tổ hợp hợp lệ. Có thể đa số học viên không đủ điều kiện vào nhiều khóa, nhiều phòng không phù hợp sức chứa, hoặc nhiều ca học bị trùng lịch. Nếu xây dựng và lưu mọi bộ trước khi lọc, hệ thống lãng phí thời gian và bộ nhớ.

### 9.1. Khi số chiều tăng

Nếu có `k` tiêu chí, mỗi tiêu chí đều có đúng **2** lựa chọn, số bộ là `2^k`. Khi thêm một tiêu chí hai lựa chọn, số ứng viên **tăng gấp đôi**:

| Số tiêu chí nhị phân `k` | Số bộ `2^k` |
| ---: | ---: |
| 3 | 8 |
| 5 | 32 |
| 10 | 1.024 |
| 20 | 1.048.576 |

Đây là một biểu hiện của **bùng nổ tổ hợp** (*combinatorial explosion*). Nó xuất hiện trong kiểm thử mọi cấu hình, lập lịch, tìm kiếm trạng thái và quy hoạch tổ hợp. Công thức đếm đơn giản nhưng việc duyệt toàn bộ có thể không thực tế.

### 9.2. Giảm công việc bằng ràng buộc sớm

Một số chiến lược:

- **Lọc miền trước:** nếu học viên chỉ đủ điều kiện với ba khóa học, không cần ghép với cả 50 khóa ban đầu.
- **Kiểm tra ràng buộc từng phần:** nếu chọn khóa học đã loại trừ một ca học, có thể dừng nhánh trước khi chọn phòng.
- **Nối theo khóa thay vì CROSS JOIN không điều kiện:** chỉ ghép những bản ghi có liên hệ nghiệp vụ.
- **Chọn truy vấn và chỉ mục phù hợp:** để hệ quản trị cơ sở dữ liệu lọc và nối gần nơi dữ liệu được lưu.
- **Không vật chất hóa toàn bộ kết quả:** duyệt từng bộ hoặc chia thành các đợt khi đầu ra rất lớn.

Trong bài toán lập lịch phức tạp, có thể cần các thuật toán tìm kiếm có cắt tỉa, ràng buộc (*constraint satisfaction*) hoặc tối ưu hóa thay vì duyệt vét cạn.

### 9.3. Đừng nhầm cận đếm với số bản ghi thực tế

`|A×B|=|A||B|` cho ta số **cặp về mặt toán học** khi `A` và `B` là tập hữu hạn. Một bảng SQL có các hàng trùng nhau vẫn có thể cho các cặp hàng trùng trong kết quả `CROSS JOIN`. Tương tự, nếu hai danh sách Python chứa phần tử trùng lặp, `itertools.product` có thể phát ra các tuple bằng nhau nhiều lần. Muốn mô phỏng đúng **tập hợp**, phải xác định và xử lý trùng lặp theo ngữ nghĩa mong muốn.

## 10. Biểu diễn dữ liệu có cấu trúc: đúng kiểu chưa đủ, cần đúng ngữ nghĩa

Một bộ `("HV01","BH02")` có thể hợp lệ về mặt kiểu chuỗi, nhưng bản ghi có nghĩa gì còn phụ thuộc lược đồ:

```text
Schema: (hoc_vien_id: MaHocVien, bai_hoc_id: MaBaiHoc)
Đầu vào: ("HV01", "BH02")
Ý nghĩa: học viên HV01 liên quan đến bài học BH02
```

Nếu đây là quan hệ «đã hoàn thành», cần bổ sung quy tắc xác nhận việc hoàn thành. Nếu là quan hệ «đã đăng ký», cùng cặp mã lại có ý nghĩa khác. Tích Descartes nói về **cấu trúc và miền giá trị**, không tự quyết định nhãn nghiệp vụ của quan hệ.

### Các trường hợp cần làm rõ

| Tình huống | Vấn đề có thể gặp | Quy tắc nên có |
| --- | --- | --- |
| Một trường bị thiếu | Không biết vị trí nào đang không có giá trị | Schema quy định bắt buộc/tùy chọn |
| Giá trị `NULL` / `None` | Chưa rõ «không biết», «chưa đo» hay «không áp dụng» | Phân biệt các trạng thái thiếu dữ liệu |
| Hai định danh có hình thức giống nhau | Có thể đảo vị trí mà không báo lỗi kiểu | Tên trường, kiểu định danh, kiểm tra khóa |
| Một cặp lặp lại trong dữ liệu | Có thể đếm sai hoặc xử lý hai lần | Quy tắc trùng và ràng buộc duy nhất |
| Quan hệ đổi theo thời gian | Cùng bộ mã có thể hợp lệ lúc này, không hợp lệ lúc khác | Thời điểm hiệu lực hoặc trạng thái |
| Dữ liệu từ dịch vụ khác | Kiểu, mã, tập giá trị có thể khác | Hợp đồng API, chuyển đổi và xác thực |

Ví dụ số lượng khóa học hiện có, trạng thái đăng ký hay sức chứa phòng đều có thể thay đổi. Nếu một quan hệ được truy vấn để quyết định quyền truy cập hoặc xếp lịch, phải xét **thời điểm dữ liệu** và **tính nhất quán** khi cập nhật đồng thời.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách nhớ |
| --- | --- | --- |
| «Tuple giống tập hợp, đảo thứ tự không sao» | Tuple có vị trí có nghĩa; tập hợp không xét thứ tự | `(a,b)` thường khác `(b,a)` |
| «Tuple không chứa giá trị lặp» | Hai vị trí được phép nhận cùng giá trị | `(a,a)` là một bộ hợp lệ |
| «Tích Descartes là ghép hai danh sách theo hàng tương ứng» | Ghép theo vị trí chỉ tạo một phần nhỏ | `product` khác `zip` |
| «Mọi bộ trong tích Descartes đều là bản ghi hợp lệ» | Một số bộ vi phạm ràng buộc hoặc chưa tồn tại ngoài đời | Quan hệ thực tế là tập con đã chọn |
| «Một quan hệ luôn là một hàm» | Một phần tử thứ nhất có thể liên hệ nhiều phần tử thứ hai | Hàm cần đúng một giá trị đầu ra cho mỗi đầu vào |
| «Thứ tự hiển thị của các hàng SQL là cố định» | SQL không bảo đảm thứ tự hàng khi thiếu `ORDER BY` | Chỉ sắp xếp khi cần |
| «CROSS JOIN cũng giống JOIN theo khóa» | CROSS JOIN tạo mọi cặp, còn JOIN có điều kiện lọc theo quan hệ | Xác định điều kiện nối rõ ràng |
| «Iterator không dùng bộ nhớ» | `product` lưu các miền đầu vào; dữ liệu duyệt và kết quả xử lý vẫn tốn tài nguyên | Phân biệt *không lưu toàn bộ kết quả* và *không dùng bộ nhớ* |
| «Nhiều cột hơn chỉ tăng thêm một ít kết quả» | Số tổ hợp nhân theo kích thước mỗi miền | Kiểm tra `∏ n_i` trước khi duyệt |

## 12. Bài tập thực hành

### Bài 1 — Liệt kê và đếm

Cho `A={0,1}` và `B={"x","y","z"}`. Hãy viết toàn bộ `A×B` và tính số phần tử của `B×A`. Hai tập kết quả có bằng nhau không?

**Gợi ý:** `A×B` gồm `(0,"x"), (0,"y"), (0,"z"), (1,"x"), (1,"y"), (1,"z")`. Cả `A×B` và `B×A` đều có `2×3=6` phần tử nhưng khác thứ tự thành phần, vì vậy nói chung **không bằng nhau**.

### Bài 2 — Rỗng và bộ rỗng

Hãy phân biệt:

1. `∅×{"vi"}`.
2. Tích của **không có tập thành phần nào**.
3. `{"vi"}×{1}`.

**Đáp án đối chiếu:** lần lượt là `∅`, `{()}` (tập chỉ chứa bộ rỗng) và `{("vi",1)}`.

### Bài 3 — Nhận diện quan hệ

Cho hai học viên `H={H1,H2}` và ba khóa học `K={K1,K2,K3}`. Quan hệ đăng ký là:

```text
R = {(H1,K1), (H1,K3), (H2,K2)}
```

Hãy tính `|H×K|`, `|R|` và quyết định `R` có phải hàm từ học viên sang khóa học không.

**Gợi ý:** `|H×K|=6`, `|R|=3`; `R` không phải hàm từ `H` sang `K` vì `H1` có **hai** khóa học liên hệ, không thỏa điều kiện đúng một giá trị đầu ra cho mỗi đầu vào.

### Bài 4 — Tính số cấu hình

Một ứng dụng có 3 ngôn ngữ, 4 giao diện và 5 phương thức thông báo. Có bao nhiêu cấu hình tổ hợp trước khi lọc? Nếu một ngôn ngữ không hỗ trợ bất kỳ phương thức thông báo nào, số cấu hình hợp lệ có còn bằng kết quả nhân ban đầu không?

**Đáp án đối chiếu:** tổng số ứng viên là `3×4×5=60`. Nếu một ngôn ngữ bị loại hoàn toàn theo quy tắc hỗ trợ, còn `2×4×5=40` cấu hình hợp lệ (giả định mọi cách kết hợp của hai ngôn ngữ còn lại đều hợp lệ).

### Bài 5 — SQL và nguy cơ ghép sai

Hai bảng `hoc_vien` và `bai_hoc` có lần lượt 1.000 và 500 hàng. Truy vấn `CROSS JOIN` có bao nhiêu hàng trước khi lọc? Vì sao không nên dùng kết quả đó để kết luận tất cả học viên đã hoàn thành mọi bài?

**Gợi ý:** `1.000×500=500.000` hàng ứng viên. Quan hệ «đã hoàn thành» phải đến từ bản ghi sự kiện hoặc dữ liệu kết quả học tập, thường được truy vấn qua bảng liên kết theo khóa; tích Descartes chỉ liệt kê mọi cặp có thể hình thành.

### Bài 6 — Xây dựng mô hình dữ liệu

Bạn cần lưu một **lịch học** gồm mã lớp, ngày, ca học và phòng. Hãy:

1. Đặt tên bốn miền giá trị.
2. Viết dạng tổng quát của tích Descartes.
3. Nêu ít nhất ba ràng buộc khiến không phải mọi bộ trong tích đều là lịch học hợp lệ.
4. Đề xuất cách biểu diễn một bộ đã được xác nhận trong Python hoặc JSON.

**Gợi ý:** ràng buộc có thể là phòng đủ sức chứa, phòng không bị đặt trùng ca, lớp không trùng lịch với lớp khác dành cho cùng nhóm học viên. Các quy tắc này còn phụ thuộc dữ liệu **thời gian và trạng thái đăng ký**; không thể kết luận chỉ từ cấu trúc bộ bốn.

### Bài 7 — Chọn cách sinh dữ liệu

Hai dãy `[1,2,3]` và `["vi","en"]` được xử lý bằng:

```python
list(zip([1, 2, 3], ["vi", "en"]))
list(product([1, 2, 3], ["vi", "en"]))
```

Hãy dự đoán số bộ của từng biểu thức và giải thích sự khác nhau.

**Đáp án:** `zip` tạo **2** bộ vì dừng ở dãy ngắn hơn; `product` tạo **6** bộ vì xét đủ `3×2` cách ghép.

## 13. Bảng kiểm khi áp dụng

1. **Miền giá trị:** mỗi vị trí trong tuple thuộc tập nào, có kiểu và ý nghĩa gì?
2. **Thứ tự:** các vị trí đã được đặt tên hay có lược đồ rõ ràng để tránh đảo nhầm chưa?
3. **Quy tắc đếm:** số tổ hợp tính bằng tích các số lựa chọn; có miền nào rỗng không?
4. **Ràng buộc:** tất cả các bộ có hợp lệ không, hay chỉ một quan hệ con của tích?
5. **Lưu trữ:** dùng tuple, record, JSON, bảng liên kết hoặc khóa ghép có phù hợp không?
6. **Truy vấn:** cần `CROSS JOIN` cho mọi cặp hay `JOIN ... ON` cho các bản ghi thực sự liên quan?
7. **Hiệu năng:** kích thước tích có quá lớn để duyệt hoặc lưu toàn bộ không; có thể lọc sớm không?
8. **Ngữ nghĩa dữ liệu:** đã làm rõ giá trị thiếu, trùng lặp, thời gian hiệu lực và các ràng buộc toàn vẹn chưa?

**Ghi nhớ:** **tích Descartes** xác định **mọi bộ giá trị có thứ tự** được chọn từ các miền; **tuple** là một phần tử có vị trí rõ ràng; **quan hệ** giữ những bộ thỏa một tính chất hay quy tắc. Từ ba khái niệm này, ta có thể xây dựng mô hình dữ liệu có cấu trúc, truy vấn cơ sở dữ liệu và thuật toán sinh trường hợp, đồng thời nhận ra khi nào số tổ hợp quá lớn để xử lý bằng cách liệt kê tất cả.
