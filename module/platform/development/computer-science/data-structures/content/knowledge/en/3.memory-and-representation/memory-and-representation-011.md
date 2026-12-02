# So sánh bằng nhau, thứ tự toàn phần và tính nhất quán của khóa

## 1. Vì sao chủ đề này quan trọng?

Giả sử một kho hàng nhận hai mã sản phẩm **SP-001** và **sp-001**. Chúng có phải cùng một sản phẩm không? Nếu nghiệp vụ quyết định rằng chữ hoa/chữ thường không tạo mã khác nhau, cả **hash map**, **hash set**, **cây tìm kiếm**, **hàm sắp xếp** và **bộ chỉ mục** đều phải hiểu cùng một quy tắc. Nếu bộ so sánh của cây coi hai khóa là một nhưng phép so sánh của bảng băm lại cho rằng chúng khác nhau, dữ liệu có thể bị gộp hoặc nhân đôi ngoài ý muốn.

Module **COMPUTER_SCIENCE_DATA_STRUCTURES** xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; tập trung vào bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để lựa chọn cấu trúc phù hợp. Trong chương **Bộ nhớ và biểu diễn**, ba khái niệm **equality**, **total order** và **key consistency** kết nối mô hình dữ liệu trong bộ nhớ với tính đúng đắn của các cấu trúc đó.

Sau bài học, bạn có thể:

1. Phân biệt hai tham chiếu trỏ cùng đối tượng, hai đối tượng bằng nhau về giá trị và hai bản ghi có cùng khóa nghiệp vụ.
2. Phát biểu tính chất của quan hệ tương đương và thứ tự toàn phần.
3. Giải thích hợp đồng giữa phép bằng nhau, hàm băm và bộ so sánh thứ tự.
4. Thiết kế khóa bất biến, chuẩn hóa có chủ đích và xử lý trường hợp đặc biệt như NaN, Unicode và null.
5. Xây các phép kiểm thử tính nhất quán và nhận ra tác động tới hash map, binary search, cây, heap và đồ thị.

## 2. Ba ý nghĩa khác nhau của “bằng nhau”

### 2.1. Identity và value equality

**Identity** hỏi hai tham chiếu có trỏ tới cùng một đối tượng trong bộ nhớ không. **Value equality** hỏi nội dung của hai đối tượng có bằng nhau theo quy tắc của kiểu dữ liệu không.

~~~python
a = ["x", "y"]
b = ["x", "y"]
c = a

assert a == b       # Danh sách có nội dung bằng nhau
assert a is not b   # Nhưng là hai đối tượng khác nhau
assert a is c       # Cùng một đối tượng
~~~

Trong Python, toán tử **is** kiểm tra identity; **==** gọi quy tắc bằng nhau của kiểu dữ liệu. Không nên tự suy rằng hai đối tượng khác identity thì khác khóa, hoặc hai bản ghi giống tên hiển thị thì là cùng thực thể.

### 2.2. Equality theo khóa nghiệp vụ

Một bản ghi sản phẩm có thể gồm **tenant_id**, **sku**, **display_name** và **stock**. Khóa định danh có thể chỉ là cặp **(tenant_id, sku)**. Khi cập nhật tên hiển thị hoặc số lượng tồn kho, sản phẩm vẫn giữ nguyên định danh.

Hãy định nghĩa hàm **K(x)** trả về dạng khóa chuẩn. Quan hệ “cùng khóa” được xác định:

\[
x \sim y \iff K(x)=K(y).
\]

Để dùng như **equality của khóa**, quan hệ này cần là một **quan hệ tương đương**:

| Tính chất | Phát biểu | Vì sao cần |
| --- | --- | --- |
| Phản xạ (reflexive) | \(x \sim x\) | Một khóa phải bằng chính nó |
| Đối xứng (symmetric) | \(x \sim y \Rightarrow y \sim x\) | Đảo thứ tự hai toán hạng không đổi kết quả |
| Bắc cầu (transitive) | \(x \sim y\) và \(y \sim z\) suy ra \(x \sim z\) | Có thể gom các giá trị thành nhóm khóa nhất quán |

**Phản ví dụ:** Nếu cho rằng hai số bằng nhau khi chênh lệch dưới 0,1, ta có 0,00 gần 0,09 và 0,09 gần 0,18, nhưng 0,00 không gần 0,18. Quan hệ “gần bằng” này **không bắc cầu**, vì vậy không thích hợp làm equality cho khóa của hash map hoặc set.

**Nguyên tắc:** Định nghĩa khóa theo quy tắc nghiệp vụ rõ ràng. Nếu cần làm tròn hoặc chuẩn hóa, hãy tạo ra **giá trị khóa chuẩn** trước, rồi dùng phép bằng nhau trên giá trị đó.

### 2.3. Equality không nhất thiết so toàn bộ trường

Hai bản ghi có cùng user_id nhưng khác display_name có thể đại diện **cùng một người dùng**. Hai bản ghi có cùng display_name nhưng user_id khác nhau có thể đại diện **hai người dùng**. Vì vậy thiết kế tốt thường tách:

- **Key:** những trường tạo định danh, nên nhỏ và ổn định.
- **Value/record:** những trường nghiệp vụ có thể thay đổi.
- **Sort key:** những trường dùng để quyết định thứ tự hiển thị, có thể khác key định danh.

Ví dụ, định danh đơn hàng là **(tenant_id, order_id)**; thứ tự hiển thị đơn hàng có thể theo **(created_at, tenant_id, order_id)**. Không nên vô tình dùng created_at như một phần của equality định danh.

## 3. Thứ tự toàn phần: một phép so sánh được coi là hợp lệ khi nào?

Một quan hệ **không lớn hơn** \(\le\) là **thứ tự toàn phần (total order)** nếu thỏa:

1. **Phản xạ:** \(a\le a\).
2. **Phản đối xứng:** nếu \(a\le b\) và \(b\le a\) thì \(a=b\), với equality đang xét.
3. **Bắc cầu:** nếu \(a\le b\) và \(b\le c\) thì \(a\le c\).
4. **So sánh được mọi cặp:** với mọi a, b, ít nhất một trong \(a\le b\) và \(b\le a\) là đúng.

Nếu dùng quan hệ **nhỏ hơn** \(<\), một cách phát biểu tương đương là **không phản xạ**, **bắc cầu** và **tam phân**: với mọi a, b, đúng một trong \(a<b\), \(a=b\), \(b<a\) đúng.

Số nguyên có thứ tự tự nhiên. Khóa đa trường có thể so sánh theo **thứ tự từ điển**: so trường thứ nhất, nếu bằng so trường thứ hai, tiếp tục đến khi phân biệt được hai khóa. Chẳng hạn, trên cặp **(tenant_id, sku)** với các trường có thứ tự hợp lệ, thứ tự từ điển cho phép tìm kiếm và sắp xếp nhất quán.

### 3.1. Bộ so sánh ba chiều

Nhiều thư viện biểu diễn thứ tự bằng hàm **compare(a, b)**:

| Giá trị trả về | Diễn giải |
| --- | --- |
| Âm | a đứng trước b |
| 0 | a và b tương đương **theo comparator** |
| Dương | a đứng sau b |

Thông thường chỉ **dấu** của kết quả quan trọng; không cần trả đúng -1 và 1. Một comparator hợp lệ phải đảo chiều đúng khi đổi hai toán hạng, có tính bắc cầu và nhất quán khi gặp giá trị ngang hạng. Một phép so sánh phụ thuộc ngẫu nhiên hoặc thay đổi theo thời gian có thể phá vỡ bất biến của cấu trúc có thứ tự.

### 3.2. Thứ tự yếu nghiêm ngặt và các nhóm ngang hạng

Một số API như comparator cho container có thứ tự trong C++ yêu cầu **strict weak ordering**, có thể coi hai đối tượng khác nhau là **tương đương theo comparator** nếu không đối tượng nào đứng trước đối tượng kia. Phép so sánh vẫn xác định thứ tự trên các **lớp tương đương**, nhưng không buộc phân biệt từng đối tượng.

Điều đó phù hợp để **sắp xếp danh sách theo giá**: hai sản phẩm cùng giá vẫn có thể cùng tồn tại. Nhưng nếu dùng chính comparator chỉ theo giá trong **ordered set** phân biệt khóa, hai sản phẩm có giá bằng nhau có thể bị coi là cùng một khóa và một mục không được giữ lại. Nếu muốn chúng là hai khóa khác nhau, cần bổ sung tiêu chí phân biệt, chẳng hạn **product_id**.

## 4. Ba hợp đồng: equality, hash và comparator

### 4.1. Bằng nhau thì bắt buộc có cùng hash

Hợp đồng nền tảng của bảng băm là:

\[
a=b \Rightarrow \operatorname{hash}(a)=\operatorname{hash}(b).
\]

Đây là điều kiện **một chiều**. Hai khóa khác nhau có thể có cùng hash vì **va chạm**. Bảng băm cần so sánh equality thực sự sau khi xác định vùng lưu trữ ứng viên; trùng hash không đủ để kết luận trùng khóa.

Nếu equality coi **ABC** và **abc** là bằng nhau, nhưng hash được tính từ chuỗi gốc có phân biệt chữ hoa, chúng có thể tới hai bucket khác nhau. Khi đó tra cứu, chèn hoặc xóa có thể thất bại. Phải dùng cùng **khóa chuẩn hóa** cho cả equality và hash.

### 4.2. Quan hệ giữa comparator và equality

Khi **một kiểu khóa dùng chung** trong hash map và ordered map/set với mong muốn hai cấu trúc hiểu định danh giống nhau, quy tắc thiết kế dễ kiểm chứng là:

\[
\operatorname{compare}(a,b)=0 \iff a=b.
\]

- Nếu equality coi a và b là một khóa, comparator cũng phải trả 0.
- Nếu comparator trả 0, hash map và ordered map cũng phải đồng ý đó là một khóa logic.
- Nếu comparator phân biệt hai khóa, chúng phải có khả năng cùng tồn tại khi kiểu container cho phép hai khóa phân biệt.

Đây là **quy ước nhất quán cần chọn khi dùng chung một kiểu khóa**, không phải điều kiện bắt buộc cho mọi phép **sắp xếp bản ghi**. Ví dụ, sort theo giá được phép đặt hai sản phẩm khác ID ngang hạng. Vấn đề phát sinh khi chính quy tắc sort theo giá ấy được dùng làm **quy tắc duy nhất của ordered set/map**.

### 4.3. Bất biến trong thời gian cấu trúc tồn tại

Khóa cần giữ **giá trị equality/hash/order ổn định** khi đang được lưu. Nếu thay đổi một trường tham gia hash sau khi thêm vào hash set, phần tử có thể nằm ở bucket cũ nhưng lần tra cứu tiếp theo dùng hash mới. Nếu sửa khóa nút BST trực tiếp, nút có thể nằm sai nhánh. Nếu sửa mức ưu tiên trong heap mà không sắp lại, gốc có thể không còn là phần tử ưu tiên nhất.

Khi cần thay khóa: **xóa theo khóa cũ → tạo khóa mới → chèn lại → cập nhật chỉ mục phụ**. Nếu chỉ sửa trường không thuộc khóa, có thể cập nhật value mà không thay đổi định danh.

~~~mermaid
flowchart TD
    A["Dữ liệu nhập: tenant và SKU"] --> B["Kiểm tra kiểu và quy tắc nghiệp vụ"]
    B --> C["Chuẩn hóa thành khóa K bất biến"]
    C --> D["Equality dựa trên K"]
    C --> E["Hash dựa trên K"]
    C --> F["Order dựa trên K"]
    D --> G["Hash map / hash set"]
    E --> G
    F --> H["BST / ordered map / binary search"]
    C --> I["Lưu định danh chuẩn và phiên bản quy tắc"]
~~~

**Thiết kế cốt lõi:** một nơi chịu trách nhiệm tạo khóa chuẩn; equality, hash và comparator đều dựa trên kết quả của nơi đó, tránh ba phép chuẩn hóa được viết độc lập và vô tình khác nhau.

## 5. Ví dụ Python: kiểu khóa bất biến và tự nhất quán

Giả sử nghiệp vụ quy định SKU cùng mã nếu chỉ khác **khoảng trắng biên**, **hoa/thường** hoặc **cách biểu diễn Unicode tương đương**. Đây là chính sách cụ thể của ví dụ, không phải quy tắc đúng cho mọi loại mã.

~~~python
from dataclasses import dataclass
import unicodedata

def canonical_sku(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("SKU phải là chuỗi")
    normalized = unicodedata.normalize("NFC", raw.strip())
    return unicodedata.normalize("NFC", normalized.casefold())

@dataclass(frozen=True, order=True)
class ProductKey:
    tenant_id: int
    sku: str

    def __post_init__(self):
        if type(self.tenant_id) is not int:
            raise TypeError("tenant_id phải là số nguyên")
        object.__setattr__(self, "sku", canonical_sku(self.sku))

a = ProductKey(7, "  ÁO-01 ")
b = ProductKey(7, "áo-01")
c = ProductKey(8, "Áo-01")

assert a == b
assert hash(a) == hash(b)
assert a != c
assert sorted([c, a]) == [a, c]

stock = {a: 15}
assert stock[b] == 15
assert len({a, b, c}) == 2
~~~

Giải thích thiết kế:

- **frozen=True** ngăn gán lại các trường khóa theo cách thông thường.
- **order=True** tạo so sánh thứ tự theo các trường đã khai báo; **equality** và **hash** cũng xuất phát từ những trường này.
- Vì **int** và **str** là kiểu bất biến, thành phần của ProductKey không âm thầm đổi giá trị trong thời gian được dùng làm khóa.
- Kiểm tra **type(tenant_id) is int** tránh việc Python coi boolean True bằng số nguyên 1 trong bối cảnh định danh cần phân biệt kiểu.
- SKU được chuẩn hóa ngay khi tạo khóa; trong ví dụ này, cả hash, equality và thứ tự đều nhìn thấy **cùng giá trị chuẩn**.

**Giới hạn:** Việc đóng băng lớp bên ngoài **không đủ** nếu bên trong có trường chứa đối tượng có thể sửa mà vẫn tham gia equality/hash. Ngoài ra, hash của chuỗi và các giá trị hợp thành trong Python có thể khác giữa các tiến trình do cơ chế ngẫu nhiên hóa; không dùng hash runtime như mã định danh lưu bền.

## 6. Khi khóa có thể thay đổi: lỗi về bộ nhớ và chỉ mục

Giả sử một đối tượng được hash theo trường **sku**. Sau khi thêm vào set với sku = A, ứng dụng sửa sku thành B. Phần tử đã được đặt theo hash cũ; tra cứu bằng hash mới có thể không tìm thấy nó.

~~~text
Trước: sku = "A"  -> hash(A) -> bucket 3
Lưu đối tượng vào bucket 3
Sau:   sku = "B"  -> hash(B) -> bucket 9
Tra cứu theo B tới bucket 9, nhưng đối tượng vẫn ở bucket 3
~~~

Các số bucket chỉ minh họa tình huống hash khác nhau, không phải giá trị thật của một runtime. Dù đôi khi hai hash tình cờ vào cùng bucket, kiểu khóa có thể sửa vẫn **không bảo đảm hợp đồng**.

Trong **cây tìm kiếm**, thay khóa một nút trực tiếp có thể làm sai quy tắc trái nhỏ hơn gốc, phải lớn hơn gốc. Trong **heap**, thay priority trực tiếp có thể vi phạm quan hệ cha–con. Vì vậy các API thường phải thực hiện **remove + insert**, **decrease/increase key** có phục hồi cấu trúc, hoặc duy trì **chỉ mục phụ** rồi sửa vị trí đúng.

Giữa định danh và giá trị dữ liệu phải có ranh giới rõ: đổi **stock** của sản phẩm không đổi **ProductKey**; đổi chính **sku** là đổi định danh và có thể tác động đến mọi quan hệ tham chiếu tới sản phẩm đó.

## 7. Số thực đặc biệt: NaN, -0.0 và sai số

### 7.1. NaN không có thứ tự số học thông thường

Theo ngữ nghĩa số thực IEEE 754, **NaN (Not a Number)** không bằng chính nó trong phép so sánh số học thông thường. Kết quả so sánh nhỏ hơn/lớn hơn với NaN cũng đều sai:

~~~python
import math

x = float("nan")
assert x != x
assert not (x < 10.0)
assert not (x > 10.0)
assert math.isnan(x)
~~~

Vì vậy, phép so sánh số thực mặc định **không tạo thứ tự toàn phần** trên tập chứa NaN. Cây tìm kiếm và heap không thể dựa vào thứ tự ấy một cách an toàn nếu đầu vào có NaN.

Cách xử lý:

1. **Từ chối NaN** khi miền nghiệp vụ chỉ chấp nhận giá trị số hợp lệ.
2. Hoặc **định nghĩa riêng chính sách NaN**: ví dụ gom mọi NaN thành một lớp tương đương và đặt lớp ấy sau tất cả giá trị số thường; áp dụng chính sách nhất quán cho equality, hash và comparator.

Không suy từ hành vi một thư viện với NaN rằng tất cả ngôn ngữ và cấu trúc dữ liệu hoạt động giống nhau.

### 7.2. +0.0 và -0.0

Trong so sánh số học, **+0.0 bằng -0.0**, dù biểu diễn bit của chúng có thể khác. Nếu khóa nghiệp vụ coi chúng là cùng một số, hàm hash phải cho **cùng kết quả**. Một hàm băm tùy biến dựa trên byte thô mà không chuẩn hóa có thể vi phạm hợp đồng.

### 7.3. Không dùng so sánh gần bằng làm equality

Quan hệ “sai số tuyệt đối dưới epsilon” có thể **không bắc cầu**, nên không thích hợp làm equality của hash key. Khi cần nhóm các giá trị theo độ chính xác cố định, hãy xác định **quy tắc lượng tử hóa/làm tròn** rồi dùng kết quả đã lượng tử hóa làm khóa. Phải công bố cả cách xử lý điểm biên. Với tiền tệ, thường nên dùng **số nguyên đơn vị nhỏ nhất** hoặc kiểu thập phân có quy tắc làm tròn rõ ràng.

## 8. Unicode, chữ hoa/thường và thứ tự theo ngôn ngữ

### 8.1. Hiển thị giống nhau vẫn có thể khác dãy code point

Một chữ Unicode có dấu có thể dùng **code point dựng sẵn** hoặc **chữ cơ sở kèm dấu kết hợp**. Hai cách viết có thể hiển thị như nhau nhưng khác nhau ở cấp byte và cấp chuỗi nếu chưa chuẩn hóa:

~~~python
import unicodedata

composed = "\u00e9"      # é: một code point
decomposed = "e\u0301"   # e và dấu sắc kết hợp

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == \
       unicodedata.normalize("NFC", decomposed)
~~~

**NFC** thường dùng để chuẩn hóa những biểu diễn Unicode tương đương. **NFKC** còn gộp một số ký tự tương thích và có thể làm mất sự phân biệt mà nghiệp vụ muốn giữ. Không tự động bỏ dấu, loại khoảng trắng trong chuỗi hoặc thay mọi ký tự nhìn giống nhau nếu chưa có yêu cầu.

### 8.2. Quy tắc hoa/thường là quyết định nghiệp vụ

Một số SKU có thể không phân biệt **ABC** với **abc**; mật khẩu hoặc mã kỹ thuật khác lại có thể cần phân biệt. **casefold** hỗ trợ so sánh chuỗi Unicode không phân biệt hoa/thường rộng hơn phép **lowercase** đơn giản, nhưng nó có thể gộp những chuỗi nghiệp vụ cần phân biệt.

Đặc tả phải trả lời: có phân biệt hoa/thường, có bỏ khoảng trắng biên, có cho phép rỗng, có chuẩn hóa Unicode và có phân biệt theo tenant không? Nếu cần giữ cách viết người dùng nhập để hiển thị, hãy lưu **chuỗi gốc** riêng và dùng **khóa chuẩn** riêng để tra cứu.

### 8.3. Thứ tự code point không phải thứ tự ngôn ngữ

Sắp xếp theo code point Unicode có thể khác sắp xếp tên theo tiếng Việt hoặc locale khác. Bộ quy tắc **collation** theo ngôn ngữ còn có thể xem một số chuỗi là ngang hạng dù chúng khác byte.

Nên phân biệt:

- **Thứ tự định danh/index:** xác định và ổn định; dùng để giữ bất biến BST hoặc chỉ mục.
- **Thứ tự hiển thị:** dùng collation theo ngôn ngữ, có thể thêm ID làm tiêu chí cuối để kết quả ổn định.

Nếu đổi comparator hoặc phiên bản collation của một cây đã chứa dữ liệu mà không xây lại, các nút có thể không còn ở vị trí hợp lệ. Vì vậy thay đổi quy tắc sắp xếp cần **migration hoặc rebuild chỉ mục**.

## 9. Null, kiểu hỗn hợp và thứ tự đa trường

Một tổng thứ tự chỉ có ý nghĩa trên **miền dữ liệu được định nghĩa rõ**. Nếu một trường có thể là số, chuỗi hoặc null, quy tắc so sánh phải xử lý tất cả trường hợp được phép.

| Trường hợp | Quyết định cần ghi trong đặc tả |
| --- | --- |
| **null/None** | Từ chối hay đặt trước/sau các giá trị hợp lệ? |
| **Số và chuỗi lẫn nhau** | Kiểm tra và từ chối kiểu sai hay chuyển về cùng kiểu chuẩn? |
| **Chuỗi rỗng** | Là định danh hợp lệ hay lỗi dữ liệu? |
| **Khóa nhiều trường** | Trường nào so trước, trường nào làm tie-breaker? |
| **Khóa trùng** | Cập nhật, từ chối hay giữ nhiều bản ghi cho một khóa? |
| **Thời gian** | Chuẩn hóa múi giờ, đơn vị và độ chính xác thế nào? |

Ví dụ hệ thống cần sắp đơn hàng theo **created_at_utc**, sau đó theo tenant và ID để ổn định khi nhiều đơn có cùng thời gian:

~~~python
orders = [
    {"tenant": 2, "id": 9, "created_at_utc": 100},
    {"tenant": 1, "id": 5, "created_at_utc": 100},
    {"tenant": 1, "id": 2, "created_at_utc": 90},
]

by_time = sorted(
    orders,
    key=lambda x: (x["created_at_utc"], x["tenant"], x["id"])
)
assert [x["id"] for x in by_time] == [2, 5, 9]
~~~

Khóa **định danh** đơn hàng có thể vẫn chỉ là **(tenant, id)**. Bộ ba có thêm thời gian là **khóa sắp xếp**, không nhất thiết là equality. Khi cần lookup theo ID và liệt kê theo thời gian, có thể dùng hash map và một chỉ mục sắp xếp riêng, nhưng phải cập nhật cả hai khi trường liên quan thay đổi.

## 10. Ảnh hưởng tới từng cấu trúc dữ liệu

| Cấu trúc | Hợp đồng phải giữ | Hậu quả nếu sai |
| --- | --- | --- |
| **Mảng** | Equality đúng khi tìm/loại trùng; nếu binary search thì cùng comparator đã dùng để sort | Tìm thiếu phần tử dù dữ liệu có tồn tại |
| **Linked list** | Equality đúng khi chọn nút cần tìm/xóa | Sửa hoặc xóa nhầm nút |
| **Stack/queue** | LIFO/FIFO không cần tổng thứ tự; chỉ mục phụ theo ID vẫn cần equality/hash | Chỉ mục không đồng bộ với phần tử |
| **Hash map/set** | Equality là tương đương; bằng nhau thì hash bằng nhau; key ổn định | Tra cứu sai hoặc nhân đôi khóa logic |
| **BST/ordered map/set** | Comparator bắc cầu, nhất quán, xác định khóa ngang hạng | Tìm sai nhánh hoặc gộp nhầm khóa |
| **Heap/priority queue** | Quy tắc ưu tiên nhất quán; heap property được phục hồi sau cập nhật | Không lấy đúng phần tử ưu tiên |
| **Đồ thị dùng map/set làm đỉnh** | Định danh đỉnh nhất quán trong map và visited | Tách một đỉnh logic thành nhiều đỉnh |

### 10.1. Binary search phải dùng cùng thứ tự với sort

Nếu mảng được sắp xếp không phân biệt hoa/thường nhưng hàm binary search lại so sánh phân biệt hoa/thường, tiền điều kiện “dữ liệu được sắp theo comparator của phép tìm” không còn đúng. Thuật toán có thể loại nhầm nửa mảng chứa giá trị cần tìm. Hãy dùng cùng **key extractor/comparator** cho cả sort và search, và sắp lại dữ liệu nếu quy tắc đổi.

### 10.2. Ordered map và hash map có thể khác nhau về khóa

Nếu equality dựa trên **user_id** nhưng comparator của ordered map chỉ dựa trên **display_name**, hai người khác ID nhưng trùng tên sẽ là hai khóa trong hash map và có thể bị coi là cùng khóa trong ordered map.

Muốn hai container chứa cùng tập định danh, hãy dùng chính **ID** để phân biệt khóa. Muốn sắp theo tên, tạo một chỉ mục hiển thị riêng với tie-breaker ID. Nếu nghiệp vụ muốn hợp nhất các tên trùng, phải quy định rõ cách gộp dữ liệu.

### 10.3. Heap có thể cho phép nhiều phần tử cùng ưu tiên

Heap không nhất thiết cần phân biệt **ID** để so mức ưu tiên. Nếu muốn ổn định khi ngang hạng, thêm **sequence number** vào khóa ưu tiên:

~~~python
import heapq

pending = []
heapq.heappush(pending, (2, 0, "task-A"))
heapq.heappush(pending, (1, 1, "task-B"))
heapq.heappush(pending, (2, 2, "task-C"))

assert heapq.heappop(pending)[2] == "task-B"
assert heapq.heappop(pending)[2] == "task-A"
assert heapq.heappop(pending)[2] == "task-C"
~~~

**(priority, sequence)** là khóa thứ tự, còn **task_id** là khóa định danh. Nếu cần sửa mức ưu tiên của phần tử đang trong heap, phải sửa vị trí đúng hoặc chèn phiên bản mới và bỏ qua mục cũ để bảo toàn heap property.

### 10.4. Đồ thị cũng phụ thuộc equality của định danh đỉnh

Đồ thị lưu danh sách kề bằng hash map và thuật toán BFS/DFS dùng **visited set**. Nếu một biến thể ID như **Node-A** và **node-a** được coi là cùng đỉnh ở lúc thêm cạnh nhưng khác đỉnh ở lúc duyệt, kết quả có thể sai dù độ phức tạp vẫn được phân tích là O(V + E). Cùng một quy tắc khóa chuẩn phải được dùng khi tạo đỉnh, thêm cạnh và tra cứu visited.

## 11. Bộ nhớ, biểu diễn và tính nhất quán giữa các hệ thống

### 11.1. Cùng giá trị logic có thể có biểu diễn byte khác nhau

Khi truyền khóa qua mạng, lưu vào cơ sở dữ liệu hay chuyển giữa ngôn ngữ lập trình, phải xác định chi tiết biểu diễn:

| Thành phần | Quy tắc cần đặc tả | Rủi ro nếu thiếu |
| --- | --- | --- |
| Số nguyên | Độ rộng, signed/unsigned, byte order | Tràn số hoặc đổi cách hiểu giá trị |
| Chuỗi | Encoding UTF-8 hay loại khác, Unicode normalization, chữ hoa/thường | Hai hệ thống xem hai biến thể là các khóa khác nhau |
| Số thực | NaN, ±0.0, vô hạn, cách làm tròn | Equality, hash hoặc thứ tự không khớp |
| Ngày giờ | Múi giờ, độ chính xác, định dạng | Hai thời điểm tương đương bị so như hai giá trị khác |
| Khóa nhiều trường | Thứ tự trường, loại kiểu, ranh giới giữa trường | Hai bộ trường khác nhau có cùng chuỗi ghép |
| Quy tắc chuẩn hóa | Phiên bản và cách nâng cấp | Dữ liệu cũ và dữ liệu mới bất đồng định danh |

**Ví dụ nhập nhằng:** Ghép hai chuỗi không có độ dài hay dấu phân cách sẽ làm cặp **("ab", "c")** và **("a", "bc")** đều thành **"abc"**. Hãy dùng tuple có kiểu rõ ràng, một định dạng có trường riêng hoặc serialization đặc tả ranh giới của từng trường.

Khi phải thay quy tắc canonicalization của dữ liệu đã lưu, hệ thống cần xem xét **migration**: chuẩn hóa lại khóa, phát hiện va chạm logic mới và xây lại chỉ mục hash hoặc chỉ mục thứ tự. Không thể chỉ sửa comparator ở đầu đọc rồi giả định chỉ mục cũ vẫn hợp lệ.

### 11.2. Hash runtime không phải ID lâu dài

Một số runtime ngẫu nhiên hóa seed hash hoặc thay đổi thuật toán giữa phiên bản. Vì vậy, kết quả **hash mặc định** có thể khác giữa các tiến trình dù khóa logic giống nhau.

- Để **tra cứu nội bộ**, dùng hash do thư viện quản lý và tuân hợp đồng equality/hash.
- Để **lưu định danh lâu dài**, dùng chính khóa chuẩn hoặc một ID nghiệp vụ bền vững.
- Để **phân vùng ổn định giữa máy**, cần định nghĩa serialization, thuật toán hash và phiên bản riêng. Không dùng mặc định hash của object làm giao thức giữa các dịch vụ.

Hash dùng trong bảng băm cũng không tự là một cơ chế xác thực hay bảo vệ dữ liệu. Các yêu cầu an toàn cần cơ chế mật mã thích hợp, ngoài phạm vi phép băm cấu trúc dữ liệu của bài học.

### 11.3. Độ phức tạp còn phụ thuộc chi phí của khóa

Với khóa số nguyên có kích thước cố định, phép hash và so sánh thường được coi **O(1)**. Nhưng khi khóa là chuỗi dài **L**, chuẩn hóa, hash và so sánh có thể tốn **O(L)**. Vì thế, kết luận tra cứu hash map **O(1) kỳ vọng** thường ngầm giả định xử lý khóa có chi phí hằng số hoặc được tính riêng.

Tương tự, trong BST cân bằng, tìm kiếm đi qua O(log n) mức; nếu mỗi lần so sánh hai chuỗi tốn tối đa O(L), tổng chi phí xấu nhất trong mô hình đơn giản là **O(L log n)**. Khi chọn cấu trúc, hãy tính cả chi phí **biểu diễn và thao tác trên khóa**, đặc biệt với khóa chuỗi lớn.

## 12. Kiểm thử thuộc tính cho equality, hash và thứ tự

Với lớp **ProductKey** ở mục 5, có thể dùng một bộ mẫu kiểm tra các hợp đồng. Tập kiểm thử hữu hạn chỉ chứng minh các mẫu đã chọn hoạt động đúng; chưa thay thế được lập luận tổng quát hoặc **property-based testing**.

~~~python
from itertools import product

samples = [
    ProductKey(1, " SP-01 "),
    ProductKey(1, "sp-01"),
    ProductKey(1, "SP-02"),
    ProductKey(2, "SP-01"),
]

for a, b in product(samples, repeat=2):
    assert a == a                        # Phản xạ
    assert (a == b) == (b == a)           # Đối xứng
    if a == b:
        assert hash(a) == hash(b)        # Hợp đồng hash
    assert sum((a < b, a == b, a > b)) == 1  # Tam phân

for a, b, c in product(samples, repeat=3):
    if a == b and b == c:
        assert a == c                    # Bắc cầu equality
    if a < b and b < c:
        assert a < c                     # Bắc cầu thứ tự

assert len(set(samples)) == 3
assert sorted(set(samples))[0] == ProductKey(1, "sp-01")
~~~

### 12.1. Các ca biên quan trọng

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Hai object khác identity nhưng cùng ID | Cùng khóa trong map/set |
| Hai ID khác nhau nhưng cùng tên hiển thị | Không bị gộp nếu tên không thuộc định danh |
| Unicode dựng sẵn và dấu kết hợp | Cùng/khác đúng theo quy tắc chuẩn hóa |
| Chữ hoa/chữ thường | Nhất quán giữa equality, hash và comparator |
| Null, chuỗi rỗng và kiểu sai | Từ chối hoặc xử lý theo đặc tả |
| NaN, ±0.0 và số cực lớn | Không âm thầm làm sai quan hệ thứ tự |
| Cập nhật trường ngoài khóa | Không thay đổi kết quả tra cứu bằng key |
| Thay đổi khóa thật sự | Có remove/insert và đồng bộ chỉ mục |
| Serialize rồi deserialize | Dạng chuẩn và phiên bản còn đúng |
| Sort rồi binary search | Cùng phép so sánh và tìm ra khóa đã lưu |

Không viết kiểm thử yêu cầu **hai khóa khác nhau luôn phải có hash khác nhau**, bởi va chạm hash được phép xảy ra. Thay vào đó, kiểm rằng **khóa bằng nhau có hash bằng nhau** và các thao tác map/set hoạt động đúng ngay cả khi có va chạm.

## 13. Mini project: chỉ mục sản phẩm có nhiều cách truy cập

**Bối cảnh:** Ứng dụng nhiều tenant có thể tìm sản phẩm theo SKU, xem danh sách mã SKU tăng dần và thay đổi tên hoặc số lượng. Hệ thống cần giữ cách viết hiển thị gốc nhưng chống nhập trùng SKU theo quy tắc nghiệp vụ.

**Giai đoạn 1 — Đặc tả định danh.** Chọn khóa **(tenant_id, sku chuẩn hóa)**, định nghĩa rõ kiểu tenant, khoảng trắng, Unicode, hoa/thường và chuỗi rỗng. Lưu **display_sku** riêng nếu cần hiển thị cách viết gốc.

**Giai đoạn 2 — Hash map.** Xây map từ ProductKey đến bản ghi sản phẩm. Thử thêm cùng mã ở hai tenant khác nhau; thêm hai SKU chỉ khác hoa/thường; kiểm tra quyết định từ chối/cập nhật trùng khóa. Phân tích chi phí lookup kỳ vọng O(1), lưu ý độ dài chuỗi khóa.

**Giai đoạn 3 — Truy vấn có thứ tự.** Tạo danh sách key được sort theo comparator trên ProductKey, hoặc duy trì BST cân bằng nếu có nhiều lần thêm/xóa và truy vấn theo khoảng. Ghi nhận chi phí xây danh sách sắp xếp O(n log n) so với chi phí cập nhật cây cân bằng O(log n) theo mô hình khóa có chi phí so sánh hằng số.

**Giai đoạn 4 — Cập nhật.** Đổi display_name và stock không đổi khóa. Đổi SKU phải xóa key cũ, tạo key mới và cập nhật đồng bộ map cùng chỉ mục có thứ tự. Với quy tắc mới khiến hai mã cũ được coi là một, hệ thống phải có chính sách giải quyết va chạm nghiệp vụ.

**Giai đoạn 5 — Kiểm chứng.** Viết ca thử cho Unicode, hai tenant, thay key, lưu/đọc lại và hai mã phân biệt bởi các trường hợp biên. Xác nhận phép so sánh ở dữ liệu lưu trữ và ở thuật toán tìm kiếm vẫn là một quy tắc.

**Tiêu chí hoàn thành:** Bảo vệ được định nghĩa khóa trước các phương án khác, phân biệt đúng equality/hash/order, giữ bất biến của mỗi chỉ mục sau cập nhật và giải thích chi phí thời gian/bộ nhớ đi kèm.

## 14. Các lỗi thường gặp

- **“Khác đối tượng thì khác khóa.”** Nhầm identity với equality theo giá trị và định danh nghiệp vụ.
- **“Hash giống nhau nghĩa là hai khóa giống nhau.”** Bỏ qua khả năng hash collision.
- **“Comparator trả 0 nghĩa là hai bản ghi giống toàn bộ.”** Comparator chỉ theo giá hoặc tên có thể gom nhiều ID vào một nhóm ngang hạng.
- **“Có thể dùng epsilon để xác định hai khóa số thực bằng nhau.”** Quan hệ gần bằng có thể không bắc cầu.
- **“Mọi float đều có thứ tự toàn phần mặc định.”** NaN khiến các phép so sánh thông thường không đáp ứng điều kiện.
- **“Sửa trường của key trong map không sao.”** Việc sửa trường dùng để hash/order có thể làm mất khả năng tra cứu.
- **“Các chuỗi nhìn giống nhau luôn bằng nhau.”** Unicode có nhiều cách biểu diễn; cần chính sách chuẩn hóa.
- **“Đổi quy tắc so sánh không cần xây lại chỉ mục.”** BST hoặc mảng đã sắp theo quy tắc cũ có thể không còn đúng.
- **“Hash của ngôn ngữ luôn giữ nguyên sau khi khởi động lại.”** Không phải hợp đồng chung của runtime.

## 15. Câu hỏi tự đánh giá

1. Vì sao hai bản ghi người dùng khác identity nhưng cùng user_id vẫn có thể được coi là cùng khóa?
2. Ba tính chất của quan hệ tương đương là gì? Phép gần bằng theo epsilon vi phạm tính chất nào?
3. Bốn tính chất của thứ tự toàn phần là gì? Comparator chỉ theo giá có thể tạo nhóm ngang hạng như thế nào?
4. Phát biểu đúng mối quan hệ giữa equality và hash. Tại sao chiều ngược lại không đúng?
5. Nếu hash map và ordered map bất đồng về việc hai SKU có trùng nhau hay không, nên kiểm tra những thành phần nào?
6. Tại sao binary search có thể thất bại trên mảng vốn đã được sắp xếp?
7. NaN và -0.0 tạo ra những vấn đề khác nhau nào với khóa số thực?
8. Khi nào cần tách định danh bản ghi, khóa sắp xếp và chuỗi hiển thị?
9. Tại sao không nên dùng hash mặc định của Python làm ID lưu lâu dài?
10. Trong một ứng dụng có cả hash map và BST, cần làm gì khi thay đổi giá trị thuộc khóa?

## 16. Checklist thiết kế khóa nhất quán

1. **Định danh:** có phát biểu rõ ràng khi nào hai dữ liệu là cùng khóa?
2. **Equality:** có phản xạ, đối xứng, bắc cầu và không phụ thuộc trạng thái có thể đổi?
3. **Hash:** mọi khóa bằng nhau có hash bằng nhau; có hiểu va chạm hợp lệ?
4. **Comparator:** có thứ tự bắc cầu, nhất quán, cách xử lý ngang hạng rõ ràng?
5. **Container dùng chung:** comparator trả 0 có tương thích equality khi cần cùng tập định danh?
6. **Bất biến:** khóa không đổi khi nằm trong hash map, BST, heap hoặc chỉ mục phụ?
7. **Chuẩn hóa:** Unicode, chữ hoa/thường, kiểu, null, chuỗi rỗng và số đặc biệt được xử lý nhất quán?
8. **Biểu diễn:** có đặc tả serialization, encoding, khóa đa trường và phiên bản?
9. **Cập nhật:** thay đổi khóa có xóa/chèn lại và cập nhật mọi chỉ mục liên quan?
10. **Kiểm thử:** có ca biên, kiểm tra tính chất và chạy trên thao tác cấu trúc thực tế?

**Kết luận:** Quyết định **khi nào hai khóa bằng nhau** là một phần của đặc tả dữ liệu. Quan hệ tương đương quyết định định danh; hash phải tôn trọng quan hệ đó; comparator phải tạo thứ tự nhất quán cho cây và thuật toán sắp xếp. Khóa chuẩn hóa, bất biến và được kiểm tra đúng hợp đồng giúp giữ bất biến của các cấu trúc dữ liệu, tránh sai lệch tra cứu và làm cho phân tích chi phí có ý nghĩa.
