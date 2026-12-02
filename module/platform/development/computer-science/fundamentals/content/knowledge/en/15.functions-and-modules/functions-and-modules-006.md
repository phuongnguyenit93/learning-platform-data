# Mô-đun, giao diện công khai và chi tiết nội bộ

Khi một chương trình chỉ có vài chục dòng, đặt mọi hàm vào một tệp có thể còn dễ hiểu. Nhưng khi ứng dụng phải xử lý đơn hàng, tính giá, ghi cơ sở dữ liệu, gửi thông báo và giao tiếp mạng, việc để mọi phần cùng biết cách hoạt động của nhau sẽ làm thay đổi một nơi gây hỏng nhiều nơi khác.

Giả sử một hàm tính tổng tiền ban đầu dùng vòng lặp, sau đó được tối ưu bằng một cách cộng khác. Phần chương trình gọi hàm ấy có nhất thiết phải sửa không? **Không, nếu giao diện và những hành vi được cam kết vẫn giữ nguyên.** Ngược lại, nếu hàm tự ý đổi đơn vị từ đồng sang xu, trả `None` thay vì số nguyên hoặc phát sinh lỗi mới mà không công bố, người gọi có thể hỏng dù tên hàm không đổi.

Đó là lý do phải phân biệt **mô-đun (module)**, **giao diện công khai (public interface/API)** và **chi tiết nội bộ (implementation details)**. Tư duy này thuộc nền tảng khoa học máy tính vì nó kết nối trừu tượng hóa với hợp đồng hàm, tính đúng chương trình, đồ thị phụ thuộc, kiểm thử, độ phức tạp và cách phần mềm tương tác với hệ điều hành, mạng, cơ sở dữ liệu.

Mục tiêu của bài là thiết kế được ranh giới mô-đun rõ ràng, sử dụng được mô-đun mà không lệ thuộc vào cách cài đặt, và biết khi nào một thay đổi là **tái cấu trúc an toàn** hoặc **thay đổi hợp đồng cần phối hợp**.

## 1. Mô-đun là đơn vị tổ chức và ranh giới trách nhiệm

Ở mức khái niệm, **mô-đun** là một đơn vị phần mềm gom các thành phần liên quan — hàm, kiểu, hằng số, đối tượng hoặc trạng thái — và cung cấp một cách xác định để phần khác sử dụng chúng.

Trong **Python**, một tệp `pricing.py` là một module thông thường; một package có thể chứa nhiều module và package con. Trong những ngôn ngữ khác, module có thể tương ứng với namespace, thư viện, đơn vị biên dịch hoặc một cơ chế module riêng của ngôn ngữ. **Không được đồng nhất mô-đun với một tệp trong mọi ngôn ngữ.**

Một mô-đun tốt thường có:

- **Trách nhiệm tương đối rõ:** ví dụ tính giá, xác thực đầu vào, lưu trữ đơn hàng.
- **Giao diện sử dụng được:** người gọi biết cần truyền gì, nhận gì, xử lý lỗi ra sao.
- **Chi tiết nội bộ được cô lập:** thuật toán, cấu trúc dữ liệu, cách tổ chức tệp hoặc cơ chế tối ưu không phải kiến thức bắt buộc của người gọi.
- **Phụ thuộc có kiểm soát:** thành phần nào được gọi tới, và phụ thuộc theo chiều nào.

### Ba tầng của một ví dụ

Một chương trình quản lý đơn hàng có thể được nhìn thành:

```text
       Ứng dụng đặt hàng
               |
               | calculate_total(lines)
               v
   +--------------------------+
   | Giao diện công khai      |
   | của mô-đun pricing       |
   +--------------------------+
               |
               v
   +--------------------------+
   | Chi tiết nội bộ          |
   | - duyệt dữ liệu          |
   | - kiểm tra từng dòng     |
   | - cộng tổng              |
   | - tối ưu nếu cần         |
   +--------------------------+
```

Ứng dụng cần phụ thuộc vào ý nghĩa của `calculate_total`, không cần biết bên dưới hàm dùng `for`, `sum` hay chiến lược tính toán khác. Nhờ vậy, ta có thể thay chi tiết nội bộ **mà không sửa mọi nơi sử dụng** nếu hợp đồng không đổi.

### Mô-đun không nhất thiết tạo tường bảo mật

Ranh giới mô-đun là công cụ **tổ chức và đóng gói thiết kế**. Nó không tự biến mọi dữ liệu bên trong thành bí mật được bảo vệ khỏi mã độc hoặc mã có quyền truy cập cùng tiến trình. Đặc biệt trong Python, dấu gạch dưới ở đầu tên chỉ là **quy ước riêng tư**, không phải cơ chế phân quyền bảo mật.

## 2. Giao diện công khai là gì?

**Giao diện công khai** là phần mô-đun chủ động cho phép thành phần khác sử dụng và cam kết ở một mức độ nào đó rằng cách sử dụng ấy sẽ tiếp tục có ý nghĩa.

Giao diện có thể bao gồm:

| Thành phần | Ví dụ | Điều người gọi thường cần biết |
| --- | --- | --- |
| Tên hàm | `calculate_total` | Tên và cách gọi |
| Tham số | `lines`, `discount_minor` | Kiểu, miền giá trị, đơn vị và ý nghĩa |
| Kiểu trả về | `int` | Đơn vị, trường hợp đặc biệt, giới hạn |
| Lỗi có chủ đích | `ValueError` | Khi nào phát sinh và người gọi xử lý thế nào |
| Tác dụng phụ | Ghi dữ liệu, gửi thông báo | Có làm thay đổi trạng thái ngoài hàm không |
| Thứ tự hoặc thời điểm | Thêm vào hàng đợi, xử lý đồng bộ | Điều gì được bảo đảm sau khi gọi |
| Chi phí hoặc giới hạn được công bố | `O(n)`, dung lượng tối đa | Ảnh hưởng đến việc chọn giải pháp |

**Chữ ký hàm không phải toàn bộ hợp đồng.** Hai hàm cùng ký hiệu `calculate_total(lines) -> int` vẫn khác nhau nếu một hàm trả số tiền theo **đồng**, hàm kia trả theo **đơn vị nhỏ nhất**, hoặc nếu một hàm sửa đầu vào còn hàm kia không.

### Giao diện ở nhiều cấp độ

Một mô-đun có thể có giao diện đối với:

- **Người lập trình dùng thư viện:** hàm, lớp, hằng số, ngoại lệ được công bố.
- **Một thành phần của cùng ứng dụng:** các phương thức giữa những lớp/module.
- **Hệ thống ngoài tiến trình:** HTTP endpoint, RPC, sự kiện, cấu trúc thông điệp.
- **Môi trường vận hành:** lệnh CLI, biến cấu hình hoặc file định dạng đầu vào.

Trong bài này, trọng tâm là **giao diện lập trình của module**, nhưng tư duy “bên ngoài chỉ phụ thuộc vào hợp đồng, không phụ thuộc vào chi tiết” cũng áp dụng cho API mạng và cơ sở dữ liệu.

## 3. Chi tiết nội bộ không đồng nghĩa thứ không quan trọng

**Chi tiết nội bộ** là những lựa chọn để hiện thực hành vi đã cam kết, nhưng người dùng mô-đun không nên buộc phải dựa vào chúng.

Ví dụ, để cộng tiền các dòng hàng, cài đặt có thể:

1. Duyệt từng dòng và tăng biến tổng.
2. Dùng hàm tổng hợp có sẵn.
3. Chia dữ liệu thành các lô và tổng hợp kết quả.
4. Chuyển một phần phép tính sang cơ sở dữ liệu khi hợp đồng và ngữ cảnh cho phép.

Các lựa chọn có thể khác đáng kể về **thời gian, bộ nhớ và I/O**, nhưng đều có thể cùng trả tổng nếu giữ đúng ý nghĩa và các điều kiện đã công bố.

Tuy nhiên, “nội bộ” **không có nghĩa được thay tùy tiện**. Ví dụ:

- Đổi thuật toán làm kết quả trên đầu vào hợp lệ khác đi → **vi phạm hợp đồng**.
- Đổi từ không ghi log sang ghi thông tin cá nhân vào log → có thể vi phạm yêu cầu quyền riêng tư hoặc bảo mật.
- Đổi từ thời gian đáp ứng có giới hạn sang chờ vô hạn → có thể vi phạm hợp đồng vận hành.
- Đổi từ không sửa đầu vào sang sắp xếp đầu vào tại chỗ → người gọi có thể quan sát được khác biệt.

Một thay đổi chỉ thực sự là **thay đổi cài đặt tương thích** khi mọi hành vi và bảo đảm mà người gọi được quyền phụ thuộc vẫn được giữ.

### Bảng phân loại thay đổi

| Thay đổi | Thường thuộc phần nào? | Cần kiểm tra gì? |
| --- | --- | --- |
| Đổi tên biến cục bộ | Nội bộ | Không làm thay đổi kết quả |
| Đổi `for` thành `sum` | Có thể là nội bộ | Kết quả, lỗi, thứ tự và độ phức tạp được cam kết |
| Đổi tên hàm công khai | Giao diện | Có phá mã người gọi không? |
| Đổi đơn vị giá trị trả về | Hợp đồng công khai | Mọi nơi gọi có thể phải cập nhật |
| Thêm tham số **bắt buộc** | Giao diện | Lời gọi cũ có còn hợp lệ? |
| Đổi quy tắc làm tròn tiền | Ngữ nghĩa công khai | Có thay số tiền thực tế? |
| Đổi cấu trúc lưu `list` sang cây | Có thể là nội bộ | Thứ tự duyệt, kết quả, thời gian, lỗi |
| Đổi ngoại lệ khi dữ liệu không hợp lệ | Có thể là thay đổi công khai | Người gọi có đang bắt lỗi cũ? |

## 4. Ví dụ xuyên suốt: mô-đun tính giá với hợp đồng rõ ràng

Giả sử ta muốn mô-đun tính **tổng tiền hàng theo đơn vị nhỏ nhất** của một loại tiền có đơn vị nhỏ nhất là số nguyên, không xử lý thuế hay quy đổi tiền tệ.

**Đặc tả yêu cầu:**

- Đầu vào là một dãy `(unit_price_minor, quantity)`.
- Mỗi `unit_price_minor` và `quantity` là số nguyên không âm.
- `discount_minor` là số nguyên không âm, không lớn hơn tổng trước giảm.
- Kết quả là số nguyên đơn vị nhỏ nhất: tổng tiền hàng trừ chiết khấu.
- Không sửa những phần tử đầu vào.
- Đầu vào sai hợp đồng bị từ chối bằng `TypeError` hoặc `ValueError`.
- Danh sách rỗng và giảm giá bằng 0 cho kết quả 0.

Một cài đặt Python:

```python
# pricing.py
from collections.abc import Iterable

__all__ = ["calculate_total"]


def _require_nonnegative_int(name: str, value: int) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} phải là số nguyên")
    if value < 0:
        raise ValueError(f"{name} phải không âm")


def _line_subtotal(unit_price_minor: int, quantity: int) -> int:
    _require_nonnegative_int("unit_price_minor", unit_price_minor)
    _require_nonnegative_int("quantity", quantity)
    return unit_price_minor * quantity


def calculate_total(
    lines: Iterable[tuple[int, int]],
    discount_minor: int = 0,
) -> int:
    """Tổng tiền ở đơn vị nhỏ nhất; không sửa các dòng đầu vào."""
    _require_nonnegative_int("discount_minor", discount_minor)

    subtotal = 0
    for unit_price_minor, quantity in lines:
        subtotal += _line_subtotal(unit_price_minor, quantity)

    if discount_minor > subtotal:
        raise ValueError("Chiết khấu lớn hơn tiền hàng")
    return subtotal - discount_minor
```

Phần chương trình sử dụng:

```python
# app.py
from pricing import calculate_total

lines = [(1250, 2), (300, 3)]
print(calculate_total(lines, discount_minor=200))
# (1250 * 2 + 300 * 3) - 200 = 3200
```

Ở đây:

- **`calculate_total`** là thao tác công khai mà ứng dụng sử dụng.
- **`_require_nonnegative_int`** và **`_line_subtotal`** là các hàm hỗ trợ nội bộ theo quy ước đặt tên.
- **`__all__`** liệt kê những tên được xuất khi dùng `from pricing import *` trong Python; nó giúp thể hiện chủ ý về bề mặt công khai, **không ngăn** việc import trực tiếp tên khác.
- Cấu trúc của các hàm nội bộ có thể được thay đổi mà phần `app.py` không cần biết, miễn giữ hợp đồng `calculate_total`.

**Chú ý quan trọng:** Python `int` có độ chính xác tùy ý trong giới hạn tài nguyên. Nếu đưa thuật toán này sang kiểu nguyên 32/64 bit trong ngôn ngữ khác, hợp đồng phải bổ sung giới hạn/tràn số trước phép nhân và phép cộng. Việc biểu diễn tiền bằng số nguyên tránh sai số nhị phân với các phép cộng/nhân nguyên, nhưng không tự giải quyết mọi phép tính thuế, chia tỷ lệ hoặc làm tròn.

### Một đầu vào sai hợp đồng

```python
calculate_total([(100, -2)])  # ValueError
calculate_total([(100, 1)], discount_minor=200)  # ValueError
```

Người gọi có thể thiết kế biểu mẫu để từ chối số lượng âm hoặc trình bày thông báo lỗi phù hợp. Vì mô-đun quy định rõ hành vi này, chương trình không cần dựa vào cách các biến nội bộ được tính.

## 5. Hợp đồng hàm: chữ ký, ngữ nghĩa, lỗi và tác dụng phụ

Muốn một mô-đun được sử dụng ổn định, tài liệu API cần giải thích **đủ để người gọi biết mình được phép kỳ vọng gì**. Cách nhìn quen thuộc trong độ đúng chương trình là:

\[
\{P\}\ C\ \{Q\},
\]

trong đó `P` là tiền điều kiện, `C` là thao tác/chương trình và `Q` là hậu điều kiện nếu thao tác kết thúc bình thường. Hợp đồng thực tế còn cần mô tả các nhánh lỗi và tác dụng phụ.

Với `calculate_total` ở mục 4:

**Tiền điều kiện:** các dòng có dạng hai số nguyên không âm; chiết khấu là số nguyên không âm và không vượt tổng trước giảm.

**Hậu điều kiện:** trả giá trị:

\[
\mathrm{total}
=\sum_{i=1}^{n}(\mathrm{unitPrice}_i\times\mathrm{quantity}_i)
-\mathrm{discount}.
\]

**Tác dụng phụ:** không sửa các tuple, số nguyên hay nguồn dữ liệu đầu vào; nhưng nếu đối số `lines` là một iterator/generator, việc duyệt **tiêu thụ iterator**. Do đó mô tả “không sửa đầu vào” **không đồng nghĩa có thể lặp lại cùng iterator tùy ý**.

**Nhánh lỗi:** phần tử hoặc chiết khấu sai miền giá trị gây lỗi đã nêu; một iterable sinh ra lỗi I/O hoặc lỗi tùy ý trong lúc duyệt có thể làm lỗi lan ra và không tạo ra kết quả.

### Những yếu tố hợp đồng thường bị quên

| Câu hỏi | Ví dụ cần ghi rõ |
| --- | --- |
| Có cần thứ tự đầu vào không? | Sắp xếp, tính tổng số thực, kết quả trả theo thứ tự nào |
| Có được sửa dữ liệu không? | Hàm `sort_inplace` sửa mảng, hàm `sorted_copy` không sửa |
| Kết quả là bản sao hay tham chiếu? | Trả danh sách nội bộ có thể khiến người gọi sửa trạng thái |
| Có thể gọi nhiều lần không? | Hàm đọc stream sẽ tiến vị trí đọc |
| Khi dữ liệu rỗng thì sao? | Tổng rỗng = 0; trung bình rỗng cần chính sách |
| Thao tác có an toàn đồng thời không? | Hai luồng có thể gọi trên cùng một đối tượng? |
| Lỗi được truyền như thế nào? | Ngoại lệ, kiểu `Result`, mã lỗi hoặc trạng thái trả về |
| Có ràng buộc hiệu năng không? | `O(n)`, bộ nhớ phụ, timeout, giới hạn số mục |

Không phải hàm nào cũng cần một bản đặc tả dài. Mức chi tiết phải đủ để **người dùng API không đoán** những hành vi sẽ ảnh hưởng tính đúng.

### Docstring là một chỗ đặt hợp đồng, không phải máy kiểm chứng

```python
def normalize_range(value: float, minimum: float, maximum: float) -> float:
    """Đưa value về [minimum, maximum].

    Yêu cầu: minimum <= maximum và các giá trị là số hữu hạn.
    Trả: minimum nếu value nhỏ hơn minimum, maximum nếu lớn hơn
         maximum, ngược lại giữ value.
    Không sửa trạng thái ngoài hàm.
    """
    if value < minimum:
        return minimum
    if value > maximum:
        return maximum
    return value
```

**Phân tích một thiếu sót cố ý:** docstring đòi `minimum <= maximum` và giá trị hữu hạn, nhưng mã **chưa xác thực** điều đó. Nếu người gọi truyền NaN hoặc khoảng ngược, kết quả có thể trái lời hứa. Tài liệu, type hint và cài đặt phải được **đối chiếu**; không có cơ chế nào trong ba thứ tự động bảo đảm hai thứ còn lại đúng.

Một phiên bản muốn bảo đảm kiểm tra điều kiện này có thể thêm:

```python
import math


def normalize_range_checked(value: float, minimum: float, maximum: float) -> float:
    if not all(math.isfinite(x) for x in (value, minimum, maximum)):
        raise ValueError("Các giá trị phải hữu hạn")
    if minimum > maximum:
        raise ValueError("minimum không được lớn hơn maximum")
    return min(max(value, minimum), maximum)
```

Ví dụ cho thấy **chi tiết triển khai** gồm kiểm tra miền, nhưng **hành vi công khai** gồm cam kết với đầu vào hợp lệ và quy tắc với đầu vào sai.

## 6. Namespace, import và sự phụ thuộc giữa các mô-đun

**Không gian tên (namespace)** giúp phân biệt các tên định danh thuộc về những nhóm chức năng khác nhau. Nếu hai module đều có hàm `parse`, dùng tên có tiền tố module giúp tránh nhập nhằng:

```python
import json
import urllib.parse

data = json.loads('{"count": 3}')
parts = urllib.parse.urlparse("https://example.org/items?page=2")
```

Tên `json.loads` và `urllib.parse.urlparse` nói rõ thao tác thuộc module nào. Trong Python, dấu chấm còn thể hiện truy cập **thuộc tính** của đối tượng module hoặc package.

### `import module` và `from module import name`

```python
import pricing

print(pricing.calculate_total([(250, 2)]))
```

so với:

```python
from pricing import calculate_total

print(calculate_total([(250, 2)]))
```

Hai cách đều có thể hợp lệ, nhưng có khác biệt:

- `import pricing` giữ tên module trong nơi gọi; khi cần phân biệt nhiều API, `pricing.calculate_total` làm ngữ cảnh rõ hơn.
- `from pricing import calculate_total` đưa tên hàm trực tiếp vào namespace hiện tại; ngắn gọn nhưng dễ đụng tên với các hàm khác.
- Một tên được lấy bằng `from ... import name` là một **ràng buộc tới đối tượng tại thời điểm import**, không phải lời hứa tự cập nhật nếu sau đó gán lại thuộc tính tương ứng của module.

Ví dụ:

```python
# config.py
TIMEOUT_SECONDS = 5
```

```python
# consumer.py
import config
from config import TIMEOUT_SECONDS

config.TIMEOUT_SECONDS = 10
print(config.TIMEOUT_SECONDS)  # 10
print(TIMEOUT_SECONDS)         # 5
```

Giá trị 5 là một số nguyên bất biến được ràng buộc vào tên `TIMEOUT_SECONDS` trong module sử dụng; việc gán lại thuộc tính `config.TIMEOUT_SECONDS` không cập nhật tên đã import riêng. Điều này khác với **sửa nội dung của một đối tượng có thể thay đổi** mà hai tên cùng tham chiếu.

### Hạn chế sử dụng `import *`

```python
from pricing import *
```

Python sẽ dùng `__all__` nếu module công bố nó; nếu không, tên công khai được chọn theo quy tắc import-star của ngôn ngữ. Nhưng câu lệnh ấy **che giấu nguồn gốc các tên**, dễ gây đè tên và làm quan hệ phụ thuộc khó quan sát.

Trong mã ứng dụng, `import pricing` hoặc import có chọn lọc thường rõ hơn, nhất là khi dự án có nhiều module tên gần giống nhau.

## 7. Module, package và cấu trúc thư mục Python

Khi phần mềm tăng kích thước, một module có thể trở thành package chứa nhiều phần trách nhiệm liên quan. Ví dụ minh họa:

```text
shop/
├── __init__.py
├── pricing.py
├── orders.py
├── persistence.py
└── _validation.py

app.py
```

`shop` là package kiểu thông thường có tệp `__init__.py`. Python cũng có **namespace package** có thể không cần `__init__.py` trong những điều kiện phù hợp, nhưng ví dụ ở đây dùng package thông thường cho dễ theo dõi.

### Phân biệt tên import và đường dẫn tương đối

Trong một cấu trúc được cài đặt và chạy đúng theo package path:

```python
# shop/orders.py
from .pricing import calculate_total
```

Dấu chấm đầu trong `.pricing` chỉ **relative import** trong package hiện tại. Nếu chạy riêng tệp `shop/orders.py` như một script độc lập ngoài ngữ cảnh package, import tương đối có thể thất bại vì không có thông tin package như mong đợi.

Một cách chạy ứng dụng dùng package là chạy module trong đúng môi trường Python path/package đã cấu hình; ví dụ:

```text
python -m shop.orders
```

Lệnh này chỉ có ý nghĩa nếu `shop.orders` được thiết kế để chạy như chương trình và môi trường tìm module được thiết lập đúng. **Không có quy tắc rằng mọi module thư viện đều phải chạy trực tiếp được.**

### Dùng `__init__.py` để xác định bề mặt package

Ta có thể công bố một hàm ở cấp package:

```python
# shop/__init__.py
from .pricing import calculate_total

__all__ = ["calculate_total"]
```

Khi đó người sử dụng có thể viết:

```python
from shop import calculate_total
```

Việc tái xuất (**re-export**) giúp người gọi không cần biết hàm ở tệp `pricing.py` nào. Nhưng nó cũng tạo **cam kết ở cấp package**: nếu sau này đổi tên tệp hoặc tách module, package vẫn phải cung cấp `calculate_total` nếu muốn giữ tương thích.

### Package không nhất thiết có cùng ranh giới với service

Một package Python có thể chứa nhiều module cùng tiến trình, còn một **service** trong hệ phân tán là thành phần vận hành có giao tiếp qua mạng. Thư viện, module, package, tiến trình và service là **những đơn vị tổ chức ở các tầng khác nhau**.

Chuyển một hàm trong package thành API HTTP là thay đổi lớn: có serialize dữ liệu, latency, timeout, xác thực, retry và khả năng mất kết nối. Không thể coi nó là “đổi nơi đặt mã” thuần túy.

## 8. Vòng đời import và tác dụng phụ khi nạp module

Trong Python, khi module được import lần đầu theo cơ chế chuẩn, **mã ở cấp module** được thực thi để tạo các tên, đối tượng và trạng thái module. Module thường được lưu trong `sys.modules` để các lần import tiếp theo sử dụng lại, trừ các trường hợp reload hoặc cơ chế nhập tùy biến.

Ví dụ dễ gây tác dụng phụ:

```python
# bad_notifications.py
print("Đang nạp module")
connection = connect_to_external_service()
send_startup_notification(connection)
```

Nếu một bài kiểm thử chỉ cần import một hàm từ file này, nó có thể **mở kết nối hoặc gửi thông báo ngay khi import**, dù chưa gọi thao tác nghiệp vụ nào. Điều đó làm chương trình khó đoán, khó test và dễ phát sinh lỗi do cấu hình môi trường chưa sẵn sàng.

### Tách định nghĩa và khởi chạy

```python
# notifications.py
def send_startup_notification(connection) -> None:
    # Thực hiện hành vi khi được yêu cầu rõ ràng.
    connection.send("service started")


def main() -> None:
    connection = create_connection_from_config()
    send_startup_notification(connection)


if __name__ == "__main__":
    main()
```

Các hàm `create_connection_from_config` và `connection.send` ở đây là **minh họa giao diện**, cần có cài đặt cụ thể trong ứng dụng thật. Điểm chính: khi **import module**, phần trong `if __name__ == "__main__":` không chạy trong trường hợp import thông thường; khi chạy như chương trình chính, nó chạy.

### Những việc có thể hợp lý ở cấp module

- Khai báo hằng số bất biến.
- Định nghĩa hàm, lớp, kiểu và ngoại lệ.
- Thiết lập cấu hình nhẹ, thuần túy, không phụ thuộc tài nguyên bên ngoài.

Những việc nên cân nhắc kỹ:

- Mở kết nối mạng hoặc cơ sở dữ liệu.
- Ghi/xóa tệp.
- Khởi động worker hoặc thread.
- Đọc secret và phát sinh lỗi vì môi trường chưa cấu hình.
- Thực hiện tính toán rất tốn kém.

Không phải mọi tác dụng phụ khi import đều bị cấm tuyệt đối, nhưng chúng phải **có chủ đích, được tài liệu hóa và phù hợp với vòng đời ứng dụng**.

## 9. Đồ thị phụ thuộc: ai được phép biết về ai?

Một dự án có nhiều module có thể được biểu diễn bằng **đồ thị có hướng**:

- Mỗi đỉnh là một module hoặc một nhóm module.
- Cạnh `A → B` nghĩa là `A` sử dụng một giao diện của `B` hoặc phụ thuộc vào `B`.

Ví dụ:

```mermaid
flowchart TD
    UI["Ứng dụng / giao diện người dùng"] --> Checkout["checkout"]
    Checkout --> Pricing["pricing"]
    Checkout --> OrderAPI["Giao diện lưu đơn hàng"]
    SQLite["Cài đặt SQLite"] --> OrderAPI
    Memory["Cài đặt trong bộ nhớ"] --> OrderAPI
```

Đây là **sơ đồ phụ thuộc khái niệm**, không khẳng định Python tự động đảo import từ cài đặt SQLite tới một lớp giao thức. Một cài đặt cụ thể có thể import giao diện để kiểm tra kiểu hoặc chỉ tuân theo giao thức bằng cách cung cấp phương thức tương ứng.

### Độ kết dính và độ phụ thuộc

Hai đặc tính hữu ích khi phân chia module:

**Cohesion (độ kết dính):** những chức năng trong một module có phục vụ một trách nhiệm liên quan hay không? `pricing` chứa quy tắc tính giá là hợp lý; `pricing` chứa cả xử lý giao diện màn hình, mạng và ghi log hệ thống có thể đang ôm quá nhiều vai trò.

**Coupling (mức độ phụ thuộc):** module này biết và phụ thuộc bao nhiêu chi tiết của module kia? Nếu `checkout` trực tiếp truy cập `database._connection._cursor`, việc đổi thư viện database có thể làm `checkout` hỏng.

Mục tiêu không phải **loại mọi phụ thuộc** — chương trình vẫn phải phối hợp để làm việc — mà là **giữ phụ thuộc hướng tới những hợp đồng ổn định và đủ nhỏ**.

### Thay đổi lan truyền thế nào?

Xét hai cách tổ chức:

```text
Cách phụ thuộc chi tiết:
UI -> checkout -> sqlite_driver -> schema cụ thể
                 \-> pricing._internal_discount_table

Cách phụ thuộc hợp đồng:
UI -> checkout -> OrderRepository (giao diện)
               -> calculate_total (giao diện pricing)
SQLiteRepository -> OrderRepository
```

Ở cách thứ hai, đổi SQLite sang công nghệ khác **có thể** chỉ cần thay cài đặt Repository và cách khởi tạo, nếu những cam kết về giao dịch, lỗi và dữ liệu được giữ. Nếu công nghệ mới không đáp ứng cùng bảo đảm nhất quán, việc thay thế không còn là thuần túy nội bộ.

### Đồ thị phụ thuộc có chu trình

Một đồ thị module dễ hiểu hơn khi những quan hệ chính có thể sắp thành tầng và tránh các chu trình không cần thiết. Nếu `A` phụ thuộc `B` và `B` lại phụ thuộc `A`, hai phần có thể khó khởi tạo riêng, khó kiểm thử và dễ bị ràng buộc thay đổi.

**Không phải mọi hệ thống có chu trình đều sai**, nhưng chu trình phụ thuộc là tín hiệu cần xem lại ranh giới trách nhiệm và các tên được sử dụng khi import.

## 10. Import vòng: ví dụ sai và cách sửa

Giả sử có hai module Python:

```python
# a.py
from b import make_b


def make_a():
    return "A"
```

```python
# b.py
from a import make_a


def make_b():
    return "B"
```

Khi `a.py` đang import `b`, `b` cố lấy `make_a` từ `a` trong lúc `a` chưa chạy tới dòng định nghĩa `make_a`. Trong tình huống chạy thông thường, điều đó có thể tạo lỗi liên quan tới **module được khởi tạo một phần** (*partially initialized module*).

### Vì sao không chỉ “import lại”?

Trong Python, một module được đăng ký vào cơ chế cache import khi quá trình nạp/khởi tạo đang diễn ra. Việc module A import B trong lúc A chưa hoàn tất có thể khiến B nhìn thấy A ở trạng thái chưa có những tên mong đợi.

Thay đổi thời điểm import vào trong hàm đôi khi tránh lỗi ở thời điểm khởi tạo, nhưng **không giải quyết nhất thiết vấn đề thiết kế**: hai module vẫn có thể bị ràng buộc và khó tách riêng.

### Các cách tổ chức lại có ý nghĩa

1. **Tách phần dùng chung** sang module thứ ba không phụ thuộc vào A hoặc B.
2. **Hướng phụ thuộc về giao diện** đặt ở tầng chung, rồi truyền một cài đặt từ bên ngoài vào.
3. **Gộp hai module** nếu thực chất chúng cùng phục vụ một trách nhiệm không có ranh giới hợp lý.
4. **Chuyển một số import dùng riêng cho kiểu** sang cách biểu diễn type hint không gây import runtime khi phù hợp với phiên bản Python và bộ kiểm tra kiểu.

Ví dụ rút phần dùng chung:

```text
Trước: a -> b -> a

Sau:   a -> shared
       b -> shared
```

Không phải cứ tách ra thêm file là tốt. Nếu xuất hiện một module `shared.py` khổng lồ chứa đủ thứ không liên quan, vấn đề **kết dính** có thể lại xấu đi. Cần chọn ranh giới theo khái niệm và mục tiêu thay đổi.

## 11. Tiêm phụ thuộc: truyền năng lực thay vì đóng đinh cài đặt

**Dependency injection (tiêm phụ thuộc)** là cách cung cấp thành phần phụ thuộc từ bên ngoài thay vì tạo cứng bên trong module sử dụng. Nó giúp phần mã chính phụ thuộc vào **giao diện**, còn ứng dụng quyết định chọn cài đặt cụ thể lúc khởi tạo.

Ví dụ, nghiệp vụ thanh toán đơn hàng có thể cần lưu một bản ghi. Ta xác định một giao thức:

```python
# repository_api.py
from typing import Protocol


class OrderRepository(Protocol):
    def save(self, order_id: str, total_minor: int) -> None:
        """Lưu đơn theo ID theo ngữ nghĩa đã công bố."""
        ...
```

Module nghiệp vụ không tự tạo kết nối SQLite:

```python
# checkout.py
from repository_api import OrderRepository
from pricing import calculate_total


def checkout(
    repository: OrderRepository,
    order_id: str,
    lines: list[tuple[int, int]],
) -> int:
    if not order_id:
        raise ValueError("Mã đơn không được rỗng")

    total_minor = calculate_total(lines)
    repository.save(order_id, total_minor)
    return total_minor
```

Một cài đặt chỉ dùng trong bộ nhớ:

```python
# memory_repository.py
class MemoryOrderRepository:
    def __init__(self) -> None:
        self.orders: dict[str, int] = {}

    def save(self, order_id: str, total_minor: int) -> None:
        self.orders[order_id] = total_minor
```

Ở điểm ghép ứng dụng:

```python
# app.py
from checkout import checkout
from memory_repository import MemoryOrderRepository

repo = MemoryOrderRepository()
total = checkout(repo, "ORDER-001", [(2000, 2), (500, 1)])
print(total)                 # 4500
print(repo.orders["ORDER-001"])  # 4500
```

Hàm `checkout` không cần đọc `repo.orders` và không biết cách `save` được triển khai. Khi thay bằng một repository dùng SQL, `checkout` có thể được giữ nguyên nếu cài đặt mới tuân theo **hợp đồng lưu trữ** cần thiết.

### Phân biệt cú pháp và hợp đồng thật

`Protocol` ở trên xác định chữ ký, nhưng chưa nêu hết các câu hỏi:

- Nếu `order_id` đã có, `save` ghi đè, từ chối hay kiểm tra phiên bản?
- Khi hàm `save` trả về, dữ liệu đã được ghi bền vững hay chỉ nằm trong bộ đệm?
- Nếu cơ sở dữ liệu mất kết nối, ngoại lệ nào được công bố?
- Có bảo đảm một giao dịch bao gồm nhiều thao tác khác không?

Vì vậy hai repository có cùng `save` **chưa chắc thay thế hoàn toàn** nếu bảo đảm về giao dịch và lỗi khác nhau. Tiêm phụ thuộc giúp thay đổi **cấu trúc phần mềm**, nhưng không tự giải quyết sự khác biệt **ngữ nghĩa hệ thống**.

### Khi không cần tiêm phụ thuộc phức tạp?

Một chương trình ngắn, chỉ có một đường thực thi và không cần thay hay kiểm thử nguồn dữ liệu có thể gọi trực tiếp một hàm nhỏ. Tạo một giao diện và nhiều lớp cho mọi phép cộng sẽ tăng mã và chi phí hiểu.

Hãy sử dụng ranh giới khi có **lý do cụ thể**: nhiều cài đặt, cần kiểm thử độc lập, nguồn dữ liệu có khả năng thay đổi hoặc cần cô lập I/O và trạng thái.

## 12. Mô-đun thuần túy và mô-đun có tác dụng phụ

Một hàm được gọi là **thuần túy (pure)** khi, trong mô hình đang xét, cùng đầu vào cho cùng kết quả và nó không gây tác dụng phụ quan sát được ngoài giá trị trả về.

Ví dụ:

```python
def apply_discount(subtotal_minor: int, discount_minor: int) -> int:
    if subtotal_minor < 0 or not 0 <= discount_minor <= subtotal_minor:
        raise ValueError("Giá trị không hợp lệ")
    return subtotal_minor - discount_minor
```

Hàm này dễ kiểm thử vì không cần database, đồng hồ hay mạng. Ngược lại:

```python
def store_payment(database, order_id: str, amount_minor: int) -> None:
    database.execute(
        "INSERT INTO payments(order_id, amount_minor) VALUES (?, ?)",
        (order_id, amount_minor),
    )
```

Đoạn thứ hai phụ thuộc vào **giao diện database cụ thể**, có tác dụng phụ, có thể lỗi do I/O và còn cần giao dịch. Cú pháp `?` là placeholder của một số API SQL (ví dụ SQLite), không được mặc định mọi driver đều dùng như vậy.

### Tách lõi tính toán khỏi biên I/O

Một cách tổ chức thực dụng:

```text
                    +------------------+
HTTP / CLI / UI --->| Điều phối        |
                    | nhập và kiểm tra |
                    +--------+---------+
                             |
                     +-------v-------+
                     | Tính toán     |
                     | thuần túy     |
                     +-------+-------+
                             |
                    +--------v--------+
                    | Lưu trữ / mạng  |
                    | tác dụng phụ    |
                    +-----------------+
```

Khi đó, có thể kiểm thử quy tắc tính toán trên hàng nghìn đầu vào mà **không cần kết nối thật**. Phần kết nối được kiểm thử riêng bằng các phép thử tích hợp, nơi độ trễ, transaction, timeout và quyền truy cập trở thành đối tượng cần xác minh.

Không có quy tắc rằng mọi module phải hoàn toàn thuần túy. Mô-đun ghi file hay gửi HTTP vốn tồn tại để thực hiện I/O. Điểm quan trọng là **nhận diện rõ tác dụng phụ** và giữ chúng trong ranh giới mà hệ thống có thể quản lý.

### Xử lý tài nguyên là một phần của hợp đồng

Ví dụ một hàm `read_report(path)` có thể hứa rằng nó **tự đóng tệp** sau khi đọc. Nếu thay cài đặt rồi vô tình để file descriptor mở, đó là lỗi quản lý tài nguyên dù chuỗi trả về đúng.

Các cấu trúc như `with open(...) as file:` trong Python giúp xác định vòng đời tài nguyên. Với module database hoặc mạng, cần tương tự làm rõ ai mở, ai đóng kết nối, có tái sử dụng connection pool không và có được gọi đồng thời không.

## 13. Kiểm thử theo giao diện công khai thay vì cấu trúc bên trong

Một mô-đun có thể được tái cấu trúc nhiều lần: đổi vòng lặp, chuyển sang cấu trúc dữ liệu mới, thay tên các hàm hỗ trợ. Nếu test phụ thuộc vào **biến cục bộ hoặc các hàm có tiền tố gạch dưới**, những test đó có thể hỏng dù hành vi công khai vẫn đúng.

### Kiểm thử hộp đen theo hợp đồng

Với `pricing.calculate_total`:

```python
from pricing import calculate_total


def test_calculate_total() -> None:
    assert calculate_total([]) == 0
    assert calculate_total([(100, 0)]) == 0
    assert calculate_total([(250, 2), (100, 3)]) == 800
    assert calculate_total([(250, 2), (100, 3)], 50) == 750
```

Test không cần biết `_line_subtotal` có tồn tại hay không. Nó chỉ kiểm tra kết quả theo công thức đã công bố.

### Kiểm thử đường lỗi cũng là kiểm thử giao diện

```python
import pytest
from pricing import calculate_total


def test_invalid_discount() -> None:
    with pytest.raises(ValueError):
        calculate_total([(100, 1)], discount_minor=200)


def test_negative_quantity() -> None:
    with pytest.raises(ValueError):
        calculate_total([(100, -1)])
```

Đây là mã kiểm thử theo cú pháp **pytest**; để chạy cần môi trường đã cài pytest. Điều quan trọng là lỗi `ValueError` trên các trường hợp này được xem như một phần của hợp đồng mà người gọi có quyền dựa vào.

### Property-based testing: kiểm tra quy luật thay vì vài ví dụ

Với số nguyên không âm và chiết khấu bằng 0, tổng của việc ghép hai danh sách dòng phải bằng tổng riêng của từng danh sách:

\[
\operatorname{total}(A+B,0)
=\operatorname{total}(A,0)+\operatorname{total}(B,0).
\]

Một quan hệ khác:

\[
\operatorname{total}(A,0)\ge0.
\]

Những thuộc tính này có thể được thử trên nhiều bộ dữ liệu sinh ngẫu nhiên trong miền hợp lệ. **Tập test hữu hạn không phải chứng minh toán học đầy đủ**, nhưng giúp tìm phản ví dụ khi thay cài đặt.

### Test cài đặt nội bộ có ích khi nào?

Không có quy tắc “cấm tuyệt đối test hàm riêng tư”. Với thuật toán nội bộ khó, test trực tiếp có thể giúp gỡ lỗi, kiểm chứng tính chất hoặc phát hiện sai số trước khi tích hợp. Tuy nhiên, những test ấy **gắn với cách tổ chức cài đặt**, nên không nên coi mọi thất bại của chúng là bằng chứng API đã bị phá vỡ.

Một chiến lược cân bằng:

1. **Contract tests** bảo vệ hành vi công khai qua những lần thay cài đặt.
2. **Unit tests nội bộ** hỗ trợ phát triển thuật toán và dữ liệu phức tạp.
3. **Integration tests** kiểm tra các module phối hợp với database, mạng, tệp thật.
4. **End-to-end tests** kiểm tra luồng nghiệp vụ dưới những giả định môi trường được công bố.

## 14. Giao diện trong những ngôn ngữ khác nhau

Phân biệt public/internal không phải đặc thù của Python. Mỗi ngôn ngữ có cách biểu diễn ranh giới khác nhau.

### JavaScript ES Modules

```javascript
// pricing.js
function validateQuantity(quantity) {
  if (!Number.isSafeInteger(quantity) || quantity < 0) {
    throw new RangeError("quantity không hợp lệ");
  }
}

export function lineTotalMinor(priceMinor, quantity) {
  if (!Number.isSafeInteger(priceMinor) || priceMinor < 0) {
    throw new RangeError("priceMinor không hợp lệ");
  }
  validateQuantity(quantity);
  const result = priceMinor * quantity;
  if (!Number.isSafeInteger(result)) {
    throw new RangeError("Kết quả vượt miền nguyên an toàn");
  }
  return result;
}
```

```javascript
// app.js
import { lineTotalMinor } from "./pricing.js";

console.log(lineTotalMinor(1250, 3)); // 3750
```

Trong ví dụ này, `lineTotalMinor` được **export** và `validateQuantity` không được export. Người dùng ESM bình thường không thể import trực tiếp tên không xuất qua giao diện module ấy.

**Lưu ý về số học:** JavaScript `Number` biểu diễn số nguyên chính xác chỉ trong miền safe integer. Việc kiểm tra `Number.isSafeInteger(result)` giúp phát hiện kết quả không an toàn theo phép nhân ở đây, nhưng để tính **đúng tổng toán học trong mọi trường hợp đầu vào lớn**, cần sử dụng `BigInt` hoặc một thiết kế số học thích hợp **trước** khi có phép tính làm mất độ chính xác. Không nên xem một phép kiểm tra sau khi kết quả đã làm tròn là giải pháp tổng quát cho mọi tính toán số nguyên.

### Java và mức truy cập

Trong Java, các mức `public`, `protected`, không khai báo (package-private), `private` giúp giới hạn quyền truy cập đến các thành viên theo quy tắc ngôn ngữ. Một lớp công khai có thể giữ trạng thái `private` và chỉ công bố thao tác `public`.

```java
public final class Counter {
    private int value = 0;

    public void increment() {
        value++;
    }

    public int getValue() {
        return value;
    }
}
```

Đoạn mã bảo vệ cách truy cập thuộc tính `value` ở mức nguồn Java thông thường, nhưng **không tự bảo đảm an toàn đồng thời**: hai luồng gọi `increment()` cùng lúc có thể làm mất cập nhật. Ngoài ra `int` vẫn có giới hạn và có thể tràn. Ranh giới truy cập và hợp đồng đúng/hiệu năng là những chiều khác nhau.

### C/C++ và header/source

Trong nhiều dự án C/C++, tệp header công bố **khai báo** của hàm/type mà module khác được phép sử dụng; tệp source giữ phần cài đặt.

```c
/* pricing.h */
#ifndef PRICING_H
#define PRICING_H

int line_total_checked(int unit_price, int quantity, int *out);

#endif
```

```c
/* pricing.c */
#include "pricing.h"
#include <limits.h>

int line_total_checked(int unit_price, int quantity, int *out) {
    if (out == 0 || unit_price < 0 || quantity < 0) return -1;
    if (quantity != 0 && unit_price > INT_MAX / quantity) return -1;
    *out = unit_price * quantity;
    return 0;
}
```

Giao diện ở ví dụ này trả mã trạng thái **0 khi thành công, −1 khi lỗi**, và ghi kết quả qua `out`. Phải công bố rõ giá trị `*out` có thay đổi khi lỗi không; trong cài đặt trên, lỗi được phát hiện trước phép gán nên không thay `*out`.

Tách header/source có ý nghĩa tổ chức và biên dịch, nhưng **không tự đóng kín mọi ký hiệu** ở mức liên kết nhị phân. Trong thư viện đã biên dịch, còn có vấn đề **ABI (Application Binary Interface)**, symbol visibility và tương thích bố trí struct giữa các phiên bản.

### So sánh nhanh

| Ngôn ngữ/cơ chế | Công cụ biểu diễn public/internal | Điểm cần nhớ |
| --- | --- | --- |
| Python | Module, package, `__all__`, quy ước `_name` | Nội bộ chủ yếu là quy ước, không phải tường bảo mật |
| JavaScript ESM | `export` và `import` | Chỉ tên được export mới là giao diện module ESM bình thường |
| Java | `public`, `private`, module/package | Kiểm soát truy cập khác với bảo đảm hành vi hoặc đồng thời |
| C/C++ | Header, phạm vi liên kết, namespace, visibility, cơ chế module khi hỗ trợ | API nguồn và ABI nhị phân cần xem riêng |

Mục tiêu chung là **để người dùng biết phần nào được cam kết**, không phải chọn một cú pháp duy nhất cho mọi ngôn ngữ.

## 15. Thay đổi API và tương thích ngược

Khi một module có người dùng khác — kể cả các module trong cùng dự án — thay đổi giao diện có thể buộc họ sửa mã. Một cách tư duy là phân loại:

- **Thay đổi tương thích:** lời gọi cũ hợp lệ tiếp tục cho hành vi được cam kết, ví dụ cải thiện tốc độ mà không đổi kết quả.
- **Thay đổi có thể tương thích với điều kiện:** thêm tham số tùy chọn với giá trị mặc định hợp lý, nhưng vẫn phải xét cách gọi theo vị trí, hành vi lỗi và môi trường.
- **Thay đổi phá vỡ (breaking change):** xóa tên công khai, đổi thứ tự tham số bắt buộc, đổi đơn vị trả về, đổi ngữ nghĩa ngoại lệ hoặc thay hợp đồng tác dụng phụ.

### Ví dụ thay đổi không tương thích

Ban đầu:

```python
def calculate_total(lines, discount_minor=0) -> int:
    ...
```

Một người sửa thành:

```python
def calculate_total(lines, tax_rate, discount_minor=0) -> int:
    ...
```

Lời gọi cũ `calculate_total(lines, 200)` giờ hiểu `200` là `tax_rate` thay vì `discount_minor`. Ngay cả khi mã vẫn chạy, kết quả có thể **sai nghĩa**.

Một cách phát triển an toàn hơn có thể:

- Giữ chữ ký cũ và thêm tham số **keyword-only** có mặc định phù hợp.
- Tạo hàm mới thể hiện quy tắc mới, đồng thời giữ hàm cũ trong một giai đoạn chuyển đổi.
- Cảnh báo loại bỏ `deprecation` kèm hướng dẫn chuyển đổi.
- Có các test hồi quy cho những lời gọi từ phiên bản trước.

### Ví dụ thêm tham số keyword-only

```python
def calculate_total(
    lines,
    discount_minor=0,
    *,
    shipping_minor=0,
) -> int:
    ...
```

`shipping_minor` chỉ được truyền bằng tên, nên không làm thay đổi cách diễn giải tham số vị trí thứ hai của lời gọi cũ. Tuy nhiên, người bảo trì vẫn phải xác định các quy tắc về đơn vị, tính hợp lệ, thời điểm cộng và xử lý lỗi; **cú pháp tương thích chưa đủ để kết luận ngữ nghĩa tương thích**.

### Semantic Versioning và giới hạn

Một số thư viện dùng **Semantic Versioning** theo quy ước `MAJOR.MINOR.PATCH` để biểu đạt mức thay đổi đối với **public API đã định nghĩa**:

- MAJOR: thay đổi không tương thích.
- MINOR: thêm tính năng tương thích.
- PATCH: sửa lỗi tương thích.

Đây là **quy ước quản lý phiên bản**, không phải cơ chế máy tự bảo đảm tính đúng. Một bản cập nhật PATCH vẫn có thể vô tình gây regression; và nếu public API không được định nghĩa, không thể phân loại thay đổi một cách rõ ràng.

### “Hành vi lỗi” cũng là API

Giả sử module trước đây trả `None` khi không tìm được khóa, sau đó chuyển sang ném `KeyError`. Những nơi gọi có thể đang viết:

```python
result = repository.find("ID-100")
if result is None:
    show_not_found()
```

Sau thay đổi, nhánh `if` không còn chạy khi thiếu khóa vì ngoại lệ đã thoát khỏi hàm. Đây là **thay đổi công khai** ngay cả khi tên phương thức và kiểu thành công giống nhau.

### Khi nào thay đổi nội bộ cũng gây vấn đề?

Nếu người gọi đang **lén phụ thuộc** vào `pricing._line_subtotal`, một lần đổi tên nội bộ có thể làm họ hỏng. Điều này cho thấy hai việc cần làm:

1. Người cung cấp API phải **công bố ranh giới** và cố gắng giữ phần cam kết.
2. Người sử dụng phải **tránh phụ thuộc vào chi tiết không cam kết** khi không có lý do chấp nhận rủi ro.

Việc “đã chạy được trong phiên bản trước” không tự biến mọi thuộc tính nội bộ thành một cam kết được hỗ trợ lâu dài.

## 16. Mô-đun ở ranh giới hệ điều hành, mạng và cơ sở dữ liệu

Một ranh giới mô-đun giúp phần nghiệp vụ **không phải biết mọi chi tiết hạ tầng**, nhưng bản chất của I/O không biến mất. Hợp đồng module phải phản ánh những trường hợp hệ thống có thể gặp.

### 16.1. Hệ điều hành và tài nguyên tệp

Giả sử API công khai:

```python
def load_settings(path: str) -> dict[str, str]:
    ...
```

Một lời hứa “đọc cài đặt từ tệp và trả từ điển” còn thiếu:

- Tệp dùng mã hóa nào? UTF-8 hay định dạng khác?
- Nếu tệp không tồn tại, báo `FileNotFoundError`, trả mặc định hay tạo tệp mới?
- Dữ liệu sai cấu trúc gây lỗi nào?
- API có mở/đóng file descriptor trong phạm vi lời gọi không?
- Có đọc được tệp rất lớn hay giới hạn kích thước?
- Nếu tệp bị tiến trình khác sửa trong lúc đọc, có cần nhất quán snapshot?

**Cách lưu file** (dùng `open`, bộ đệm, parser từng dòng) có thể là chi tiết nội bộ, nhưng **định dạng đầu vào, kết quả, lỗi và điều kiện nhất quán** là phần hợp đồng nếu người gọi dựa vào chúng.

### 16.2. Cơ sở dữ liệu và giao dịch

Một giao diện:

```python
repository.save(order_id, total_minor)
```

có vẻ giống thao tác gán trong Map, nhưng khi cài bằng SQL:

- Có thể mất kết nối hoặc timeout.
- Có thể vi phạm khóa duy nhất hoặc ràng buộc dữ liệu.
- Một thao tác có thể cần transaction để bảo đảm nguyên tử.
- Kết quả đọc ngay sau ghi phụ thuộc cơ chế nhất quán, transaction isolation và kết nối sử dụng.
- Có thể xảy ra cạnh tranh khi hai tiến trình cùng cập nhật một bản ghi.

Nếu ứng dụng cần “ghi đơn và trừ tồn kho hoặc cùng thành công hoặc cùng thất bại”, phương thức `save` đơn lẻ chưa nói đủ. Cần thiết kế **ranh giới giao dịch** rõ ràng hoặc API mức cao thực hiện trọn nghiệp vụ.

### 16.3. Mạng và thời gian chờ

Giao diện gọi từ xa:

```python
result = payment_service.charge(request)
```

khác lời gọi tính toán trong bộ nhớ vì có thể gặp:

1. **Timeout:** bên gọi không nhận phản hồi đúng thời hạn.
2. **Không chắc trạng thái:** máy chủ đã xử lý xong nhưng phản hồi bị mất.
3. **Retry:** gửi lại có thể khiến tác dụng phụ bị lặp.
4. **Rate limit:** dịch vụ không chấp nhận tốc độ gọi hiện tại.
5. **Partial failure:** một bước thành công, bước khác thất bại.

Một hợp đồng tốt phải phân biệt ít nhất **thành công, thất bại xác định và kết quả chưa biết vì lỗi truyền thông** khi nghiệp vụ cần. Với thao tác có tác dụng phụ như thu tiền, cần khóa idempotency hoặc cơ chế đối soát phù hợp, không chỉ “cứ lỗi thì gọi lại”.

### 16.4. Giao diện đồng bộ và bất đồng bộ

Một hàm đồng bộ trả kết quả trực tiếp:

```python
def read_record(record_id: str) -> dict:
    ...
```

Một coroutine bất đồng bộ:

```python
async def read_record_async(record_id: str) -> dict:
    ...
```

không thể thay thế bằng việc đổi mỗi từ khóa `def` thành `async def` mà không sửa người gọi. Trong Python, gọi coroutine function tạo **coroutine object**; người gọi thường phải `await` nó trong ngữ cảnh phù hợp hoặc lên lịch chạy. Đó là **khác biệt giao diện** và vòng đời thao tác, không đơn thuần tối ưu nội bộ.

Ngoài ra, một module thực thi lệnh `async` nhưng bên trong gọi I/O đồng bộ chặn lâu vẫn có thể làm nghẽn event loop. Mức bất đồng bộ phải được thiết kế và kiểm thử thực tế.

### Bảng tổng kết ranh giới hệ thống

| Hạ tầng | Chi tiết có thể giấu | Hành vi thường cần công bố |
| --- | --- | --- |
| File / hệ điều hành | Parser, bộ đệm, cách đọc theo khối | Mã hóa, quyền, lỗi I/O, giới hạn và đóng tài nguyên |
| SQL/database | Driver, lệnh SQL nội bộ, kết nối cụ thể | Kiểu dữ liệu, khóa, transaction, nhất quán, lỗi |
| HTTP/RPC | Thư viện client, định dạng nội bộ, pool | Timeout, retry, auth, idempotency, giới hạn payload |
| Cache | Hash table, chính sách thay thế nội bộ | Độ mới dữ liệu, TTL, lỗi cache và quyền truy cập |
| Message queue | Broker, lưu trữ, số partition | Thứ tự, giao lại, xác nhận, độ bền và xử lý trùng |

## 17. Hiệu năng: ranh giới mô-đun không miễn phí nhưng có thể cải thiện thiết kế

Một lời gọi hàm nhỏ trong cùng tiến trình thường có chi phí khác hẳn một lời gọi module tạo đối tượng lớn hoặc gọi HTTP. Vì vậy, không nên dùng **“mỗi hàm là một module”** hoặc **“mọi module là một service”** như những quy tắc máy móc.

### Đừng chỉ đếm số dòng hàm

Độ phức tạp tính toán của `calculate_total` với `n` dòng là `O(n)` thao tác cộng/nhân trong mô hình số học đơn vị. Nhưng nếu phiên bản khác gọi database **cho từng dòng hàng**, thời gian đầu–cuối có thể bị chi phối bởi:

\[
T(n)\approx n\cdot L_{\mathrm{roundtrip}}+T_{\mathrm{CPU}}+T_{\mathrm{transfer}},
\]

với `L_{\mathrm{roundtrip}}` là overhead/độ trễ mỗi lượt trao đổi theo giả định gọi tuần tự. Cả hai vẫn có thể trông như “một vòng `for`”, nhưng chi phí thực rất khác.

### Giao diện có thể giúp tối ưu

Giả sử mô-đun lưu trữ công bố:

```text
load_one(id) -> record
load_many(ids) -> list[record]
```

Một ứng dụng có 1.000 khóa có thể dùng `load_many` để giảm số round trip nếu backend hỗ trợ. Việc bổ sung thao tác theo lô là **mở rộng bề mặt công khai vì nhu cầu thực tế**, không phải chỉ là chi tiết nội bộ.

Tuy nhiên, `load_many` cần quy định:

- Thứ tự kết quả có trùng thứ tự khóa đầu vào không?
- Khóa thiếu được bỏ qua hay có entry đánh dấu thiếu?
- Một khóa xuất hiện hai lần trả một hay hai kết quả?
- Lỗi một phần có làm thất bại toàn bộ batch?
- Giới hạn số khóa trong một lần gọi là bao nhiêu?

Nếu bỏ qua hợp đồng mới, tối ưu số request có thể tạo lỗi sai dữ liệu.

### Có nên công bố bảo đảm Big O?

Nếu một cấu trúc công bố `find` có `O(\log n)` trường hợp xấu và người gọi dựa vào giới hạn đó, thay cấu trúc bằng quét tuyến tính `O(n)` có thể là **thay đổi bảo đảm**, dù kết quả tra cứu đúng. Cần phân biệt:

- **Hành vi chức năng:** giá trị tìm được đúng.
- **Hành vi phi chức năng được cam kết:** giới hạn thời gian, bộ nhớ hoặc độ trễ.

Không nên hứa `O(1)` cho mọi thao tác nếu thực tế chỉ là **`O(1)` trung bình/kỳ vọng hoặc phân bổ**. Một lời hứa hiệu năng thiếu điều kiện có thể khiến người gọi thiết kế sai.

### Tránh tối ưu quá sớm

Tách module theo trách nhiệm trước giúp dễ đo hiệu năng từng phần. Khi profiling cho thấy bottleneck ở truy vấn database, có thể cải thiện cách lưu hoặc số round trip **sau ranh giới repository**. Nhưng nếu ranh giới quá chặt cắt mỗi phép tính nhỏ thành một RPC, chính kiến trúc module/service có thể tạo overhead lớn.

Quy trình đúng: **đặc tả → thiết kế ranh giới → kiểm thử tính đúng → đo → tối ưu điểm nghẽn → kiểm thử hồi quy**.

## 18. Quy trình thiết kế một mô-đun từ yêu cầu mới

Giả sử nhóm cần bổ sung chức năng **tìm danh sách đơn hàng quá hạn** để hiển thị cho người quản trị và gửi nhắc nhở.

### Bước 1 — Viết yêu cầu người gọi

Ví dụ:

> “Cho danh sách những đơn chưa hoàn thành có `deadline` trước thời điểm `now`, theo thứ tự deadline tăng, với số lượng tối đa `limit`.”

Cần làm rõ ngày giờ, múi giờ, cách phân biệt `<` và `<=`, quyền truy cập và liệu người gọi cần kết quả ổn định khi dữ liệu đang thay đổi.

### Bước 2 — Đề xuất API công khai

```python
def find_overdue_orders(
    now_utc: int,
    limit: int = 100,
) -> list[OrderSummary]:
    ...
```

Trong ví dụ, `now_utc` được quy ước là số nguyên giây UTC kể từ một epoch đã công bố; kiểu `OrderSummary` là một kiểu bản ghi cần được định nghĩa/công bố cùng giao diện.

Đặc tả thêm:

- `limit` là số nguyên trong khoảng `1..500`.
- Chỉ lấy đơn chưa hoàn thành và `deadline < now_utc`.
- Kết quả sắp theo `deadline` tăng, nếu bằng nhau thì theo `order_id` tăng.
- Trường hợp không có đơn phù hợp trả danh sách rỗng.
- Lỗi kết nối được chuyển thành một loại lỗi riêng mà người gọi có thể xử lý.

### Bước 3 — Giữ chi tiết truy vấn sau giao diện

Bên trong có thể:

- Dùng SQL với chỉ mục theo trạng thái, deadline và ID.
- Dùng một Map cùng cấu trúc dữ liệu sắp thứ tự trong bộ nhớ.
- Gọi một API lưu trữ ở dịch vụ khác.

Các cách này có thể khác tốc độ và chi phí, nhưng khi thay cài đặt phải bảo toàn **lọc, thứ tự, giới hạn và quy tắc lỗi**.

### Bước 4 — Tách trách nhiệm gửi nhắc nhở

Tìm đơn quá hạn và **gửi nhắc nhở** không nhất thiết nên bị buộc trong cùng một hàm:

```text
find_overdue_orders(...) -> danh sách đơn
send_reminder(order_id)   -> kết quả gửi
```

Nếu gộp chúng, một lời gọi chỉ muốn xem danh sách có thể vô tình gửi thông báo cho khách hàng. Khi tách thao tác, người gọi kiểm soát **khi nào tác dụng phụ xảy ra**.

### Bước 5 — Thiết kế đường kiểm thử

- Test quy tắc lọc bằng dữ liệu đơn giản, không cần SQL.
- Test ngưỡng `deadline == now_utc`.
- Test thứ tự khi hai đơn có deadline bằng nhau.
- Test `limit=0`, `limit=500` và `limit=501`.
- Test database lỗi, timeout hoặc kết quả trống.
- Test quyền truy cập nếu API còn được gọi từ môi trường bên ngoài.

Đây là ví dụ một **giao diện công khai đủ cụ thể** để người dùng tin cậy, trong khi vẫn cho phép người triển khai thay đổi database hoặc thuật toán bên trong.

## 19. Những ngộ nhận dễ gây thiết kế khó bảo trì

### “Cứ tách mỗi hàm vào một tệp là có kiến trúc module tốt”

Không. Việc tách thành nhiều tệp có thể giúp sắp xếp mã nhưng không tự tạo **ranh giới trách nhiệm**. Nếu một thay đổi nhỏ buộc sửa 20 tệp chỉ vì chúng gọi lẫn nhau, module hóa có thể đã làm tăng coupling thay vì giảm.

### “Hàm bắt đầu bằng dấu gạch dưới trong Python không thể gọi từ ngoài”

Không đúng. `_helper` là **quy ước** không thuộc API hỗ trợ chính thức; Python vẫn cho phép `from module import _helper` trong nhiều trường hợp. Quy ước này giúp người dùng nhận biết ranh giới, không phải cơ chế bảo mật.

### “Có `__all__` tức là những tên khác đã bị khóa”

Không. `__all__` điều khiển những tên được import bởi `from module import *`, đồng thời thể hiện chủ ý thiết kế. Nó không chặn truy cập trực tiếp `module._helper`. Muốn kiểm soát quyền thực thi hoặc dữ liệu, cần cơ chế phân quyền ngoài quy ước tên.

### “Chỉ cần type hints là đã chứng minh API đúng”

Không. Type hints giúp công cụ tĩnh phát hiện một lớp lỗi về kiểu, nhưng không bảo đảm các điều kiện như `quantity >= 0`, “trả đơn theo thời hạn tăng”, “không sửa đầu vào” hay “lưu dữ liệu bền vững”.

### “Hai phương thức cùng tên và cùng kiểu trả về là tương đương”

Không. `save(id,value)` của repository ghi vào RAM và của repository ghi SQL có thể khác nhau về transaction, timeout, độ bền và nhất quán. Khả năng thay thế cần dựa trên **những hành vi mà ứng dụng yêu cầu**.

### “Tất cả thứ viết trong module là public nếu có thể import”

Không nên thiết kế theo cách đó. **Public API là phần được công bố hỗ trợ**, khác với danh sách mọi đối tượng tình cờ có thể truy cập lúc chạy. Người dùng nên dựa trên tài liệu và hợp đồng chính thức của thư viện.

### “Đổi công thức tính từ `for` sang `sum` luôn chỉ là refactor”

Có thể là refactor, nhưng phải kiểm tra kiểu số, thứ tự xử lý, ngoại lệ và tác dụng phụ của nguồn dữ liệu. Ví dụ, thay thứ tự cộng số thực có thể thay đổi kết quả ở bit cuối; dùng một iterator chỉ duyệt được một lần có thể tạo khác biệt nếu phiên bản mới duyệt hai lần.

### “Một module được import một lần nên mã khởi tạo nào cũng an toàn”

Không. Import có thể xảy ra trong môi trường kiểm thử, nạp lại, tiến trình khác hoặc thông qua cơ chế tùy biến. Mã mở kết nối, gửi thông báo hay ghi file ở cấp module có thể gây tác dụng phụ khó kiểm soát ngay lúc sử dụng thư viện.

### “Mọi vòng import đều xử lý bằng chuyển import vào trong hàm”

Chuyển import có thể trì hoãn một lỗi khởi tạo, nhưng thường không thay đổi ranh giới trách nhiệm. Nếu hai module phụ thuộc qua lại về ý nghĩa, cần xem xét **tách phần chung, đảo chiều phụ thuộc hoặc gộp module**.

### “Cứ thêm nhiều interface là code càng dễ bảo trì”

Không. Một giao diện không có nhu cầu thay thế, không có hợp đồng khác với hàm đơn giản và chỉ có một cài đặt duy nhất có thể tạo thêm mã khó hiểu. Mỗi lớp trừu tượng cần **lý do sử dụng và nghĩa vụ rõ**.

### “Bất đồng bộ chỉ là cách tăng tốc cài đặt mà không đổi API”

Đổi `def` sang `async def` trong Python thay đổi cách người gọi nhận và chờ kết quả. Cần kiểm thử và có thể thay mã gọi; không được coi đây là thay đổi nội bộ tuyệt đối.

### “Không cần ghi lỗi trong tài liệu vì người dùng có thể bắt `Exception`”

Một khối bắt mọi ngoại lệ có thể che lỗi lập trình, lỗi hạ tầng và trạng thái không chắc chắn. Hợp đồng cần phân biệt những lỗi **người dùng có thể xử lý** với lỗi nội bộ không được nuốt một cách mù quáng.

### “Test qua giao diện công khai thì chắc chắn module đã đúng”

Không. Test có thể thiếu giá trị biên, dữ liệu lỗi, thứ tự thao tác hoặc tải thực tế. Kiểm thử hợp đồng là công cụ mạnh để giữ khả năng thay thế, nhưng còn cần phân tích bất biến, test tích hợp và các lập luận phù hợp.

### “Module có thể giấu mọi chi phí hiệu năng”

Không. Nếu ứng dụng phải gọi API qua mạng hàng nghìn lần, latency trở thành yếu tố chính. Khi đó có thể cần **mở rộng giao diện** bằng thao tác batch, streaming hoặc thiết kế khác. Trừu tượng hóa tốt không phủ nhận các ràng buộc vật lý.

## 20. Bài tập thực hành

Hãy tự làm trước khi xem phần đáp án. Mỗi bài nên chỉ rõ: **đối tượng nào là người dùng mô-đun, phần nào là giao diện được cam kết, phần nào là lựa chọn cài đặt và khi nào thay đổi có thể phá hợp đồng**.

**Bài 1 — Phân loại thành phần.** Với module `pricing.py` ở mục 4, hãy phân loại `calculate_total`, `_line_subtotal`, `__all__` và biến cục bộ `subtotal` theo vai trò public/internal. `__all__` có chặn được `from pricing import _line_subtotal` không?

**Bài 2 — Đổi cách tính.** Một nhóm chuyển `calculate_total` từ vòng `for` sang dùng hàm `sum`. Điều kiện nào phải được giữ để đó là thay đổi cài đặt tương thích? Nêu một ví dụ lỗi có thể phát sinh nếu nguồn `lines` là generator có tác dụng phụ.

**Bài 3 — Xác thực dữ liệu.** Với `calculate_total([(100, 2)], discount_minor=300)`, tổng trước giảm là bao nhiêu, và hàm phải làm gì theo hợp đồng? Với danh sách rỗng và giảm bằng 0 thì sao?

**Bài 4 — Namespace.** Hai module `json_codec` và `binary_codec` đều có hàm `decode`. So sánh `import json_codec` với `from json_codec import decode` khi một chương trình cũng cần dùng `binary_codec.decode`.

**Bài 5 — Import ràng buộc tên.** Giả sử `config.TIMEOUT_SECONDS = 5`. Một module khác chạy `from config import TIMEOUT_SECONDS`, sau đó `config.TIMEOUT_SECONDS = 10` trong cùng tiến trình. Nếu giá trị 5 là một `int`, tên `TIMEOUT_SECONDS` đã import riêng có tự chuyển thành 10 không?

**Bài 6 — Import vòng.** `orders.py` import một hàm từ `notifications.py` ngay đầu file; `notifications.py` lại import một hằng số chỉ được khai báo sau lệnh import của `orders.py`. Có thể xảy ra lỗi gì? Hãy nêu hai hướng sửa từ góc nhìn thiết kế.

**Bài 7 — Phát hiện thay đổi phá vỡ.** Một hàm ban đầu khai báo `def find_user(id: str) -> User | None` và trả `None` khi không tìm được. Phiên bản mới ném `KeyError` khi thiếu khóa. Đây có thể coi là chỉ thay đổi nội bộ không? Vì sao?

**Bài 8 — Tiêm phụ thuộc.** Với `checkout(repository, order_id, lines)` ở mục 11, việc truyền `MemoryOrderRepository` khi kiểm thử và `SQLiteOrderRepository` khi chạy thật mang lại lợi ích gì? Nêu ít nhất hai vấn đề về ngữ nghĩa vẫn phải đối chiếu trước khi thay thế.

**Bài 9 — Tác dụng phụ lúc import.** Một module tự gửi email “Service started” ngay khi được import. Điều gì có thể xảy ra khi test runner import module để lấy một hàm? Đề xuất cách tổ chức lại.

**Bài 10 — Lỗi và đầu ra có ý nghĩa.** Một hàm có chữ ký `get(k) -> Value | None`. Nếu `None` cũng là một giá trị được phép lưu trong Map, vì sao chữ ký này có thể không đủ để phân biệt “khóa thiếu” với “giá trị đúng bằng `None`”? Đề xuất một hợp đồng thay thế.

**Bài 11 — Test hợp đồng.** Viết tối thiểu năm tình huống kiểm thử `calculate_total` qua API công khai, bao gồm ca thành công, rỗng và đầu vào lỗi. Vì sao không nên chỉ test `_line_subtotal` rồi kết luận API đã đúng?

**Bài 12 — Số học qua API.** Một phiên bản trả tổng bằng **đơn vị nhỏ nhất**; phiên bản mới tự chia cho 100 và trả `float` đơn vị lớn. Tại sao đó là thay đổi ngữ nghĩa, ngay cả khi người dùng nhìn thấy “cùng số tiền”?

**Bài 13 — Hợp đồng hiệu năng.** Một module tra cứu cam kết `O(\log n)` trường hợp xấu, sau đó đổi từ cây cân bằng sang quét tuyến tính. Nếu giá trị trả vẫn đúng, liệu nó có thể vi phạm hợp đồng không?

**Bài 14 — Đồng bộ/bất đồng bộ.** Với một hàm Python chuyển từ `def read_item(id)` sang `async def read_item(id)`, mã gọi cũ `item = read_item("A")` có tiếp tục nhận bản ghi ngay không? Cần thay đổi gì?

**Bài 15 — Phụ thuộc hệ thống.** Tại sao một Map trong RAM và một kho khóa–giá trị qua mạng cùng có `get` và `put` vẫn không được mặc định thay thế hoàn toàn? Nêu ít nhất ba yêu cầu bổ sung cần xác định.

**Bài 16 — Thiết kế module.** Ứng dụng cần tìm các đơn quá hạn và gửi email nhắc. Vì sao tách `find_overdue_orders` và `send_reminder` thường giúp tránh một lớp tác dụng phụ không mong đợi? Nếu muốn gửi chính xác một lần, còn phải giải quyết vấn đề gì?

**Bài 17 — Ranh giới package.** Một package `shop` muốn công bố `calculate_total` ở cấp package. Có thể tổ chức `__init__.py` thế nào? Nếu sau này đổi tên file `pricing.py`, điều gì cần giữ để ứng dụng import theo cấp package không hỏng?

**Bài 18 — Bài toán thiết kế.** Một API ban đầu chỉ có `load_one(id)`. Khách hàng liên tục lấy 5.000 mục qua mạng. Có nên bổ sung `load_many(ids)` không? Hãy phân tích cả hiệu năng, hợp đồng khi thiếu khóa, thứ tự kết quả và giới hạn request.

### Đáp án và gợi ý đối chiếu

**Bài 1.** `calculate_total` là tên API công khai; `_line_subtotal` là hàm hỗ trợ nội bộ theo quy ước Python; `subtotal` là biến cục bộ không thuộc giao diện. `__all__` công bố tên để dùng khi `from pricing import *`, nhưng **không chặn** việc import trực tiếp `_line_subtotal`. Người gọi vẫn không nên phụ thuộc tên riêng tư nếu muốn khả năng tương thích lâu dài.

**Bài 2.** Phải giữ giá trị và đơn vị đầu ra, kiểm tra lỗi, quy tắc xử lý đầu vào, tác dụng phụ và những bảo đảm hiệu năng đã cam kết. Ví dụ dùng `sum(f(x) for x in lines)` có thể tương thích; nhưng nếu cài đặt mới duyệt `lines` một lần để đếm rồi lần thứ hai để cộng, **generator đã bị tiêu thụ ở lượt đầu**, có thể làm kết quả sai. Nếu chuyển thứ tự thao tác và `lines` sinh ra giá trị qua I/O, thứ tự tác dụng phụ cũng có thể thay đổi.

**Bài 3.** Tiền hàng `100*2=200` đơn vị nhỏ; chiết khấu 300 vượt tiền hàng nên hàm phải **ném `ValueError`** thay vì trả số âm. Với danh sách rỗng và chiết khấu bằng 0, kết quả là **0**.

**Bài 4.** `import json_codec` cho phép `json_codec.decode(...)`, ít nhập nhằng với `binary_codec.decode(...)`. `from json_codec import decode` đưa tên `decode` trực tiếp vào namespace, có thể bị đè nếu import tiếp tên `decode` từ module khác. Nên chọn cách giúp nguồn gốc rõ ràng.

**Bài 5.** Không. Tên `TIMEOUT_SECONDS` đã import riêng tiếp tục ràng buộc tới số nguyên 5 trong ví dụ, còn `config.TIMEOUT_SECONDS` là 10. Để luôn tham chiếu tới giá trị thuộc module lúc truy cập, có thể dùng `import config` rồi đọc `config.TIMEOUT_SECONDS`.

**Bài 6.** Có thể xảy ra lỗi import tên từ **module được khởi tạo một phần**, vì tên chưa được định nghĩa khi module kia cần. Hướng sửa: tách hằng số/chức năng chung sang module thứ ba không phụ thuộc hai module kia, hoặc đảo chiều phụ thuộc bằng cách truyền giao diện/callback vào nơi dùng. Nếu thực chất là một trách nhiệm, cũng có thể cân nhắc gộp.

**Bài 7.** Đây là **thay đổi hành vi lỗi công khai**. Người gọi có thể đã xử lý `None` bằng một nhánh điều kiện; phiên bản mới làm ngoại lệ thoát ra trước khi đến nhánh ấy. Cần thông báo thay đổi, chiến lược chuyển đổi hoặc API mới nếu muốn giữ tương thích.

**Bài 8.** Tiêm phụ thuộc giúp kiểm thử `checkout` mà không cần database thật, đồng thời cho phép chọn backend ở điểm khởi tạo. Phải đối chiếu tối thiểu: **quy tắc khi ID trùng**, **lỗi lưu**, **giao dịch/độ bền**, và có thể cả **tính nhất quán đọc sau ghi**; cùng chữ ký `save` chưa bảo đảm các đặc tính đó giống nhau.

**Bài 9.** Chỉ import để kiểm thử có thể **gửi email thật ngoài ý muốn**. Nên đặt chức năng gửi vào một hàm được gọi có chủ đích, tách khởi tạo ứng dụng và dùng `if __name__ == "__main__":` nếu module có điểm chạy trực tiếp phù hợp. Test có thể truyền một cổng email giả để không gửi ra bên ngoài.

**Bài 10.** `None` có thể mang hai nghĩa: khóa không có và khóa có giá trị `None`. Có thể dùng `KeyError` cho khóa thiếu, hoặc một kiểu kết quả có **cờ `found` và giá trị `value`**, hoặc đối tượng `Result`/`Option` phân biệt hai trạng thái theo thiết kế ngôn ngữ.

**Bài 11.** Ít nhất nên test: danh sách rỗng; một dòng; nhiều dòng; số lượng bằng 0; chiết khấu đúng bằng tổng; chiết khấu vượt tổng; giá âm; số lượng âm; kiểu sai; đầu vào iterable/generator được tiêu thụ một lần. Chỉ kiểm tra `_line_subtotal` không xác nhận được **phép cộng nhiều dòng, giảm giá và lỗi ở cấp public API**.

**Bài 12.** `3200` đơn vị nhỏ khác về kiểu và đơn vị so với `32.0` đơn vị lớn; người gọi đang cộng/trừ/ghi database theo số nguyên có thể hiểu sai dữ liệu hoặc gặp sai số `float`. Đổi cách biểu diễn trả về là **breaking change** trừ khi có cơ chế tương thích đã công bố.

**Bài 13.** Có. Nếu `O(\log n)` **trường hợp xấu** là bảo đảm công khai, đổi sang `O(n)` có thể vi phạm hợp đồng phi chức năng trên tập dữ liệu lớn, dù tìm được đúng khóa.

**Bài 14.** Không. Khi gọi `async def`, mã nhận một **coroutine object**, chưa phải bản ghi hoàn tất. Người gọi thường cần `await read_item("A")` trong một hàm bất đồng bộ hoặc đưa coroutine vào cơ chế chạy thích hợp. Đó là thay đổi giao diện.

**Bài 15.** Ngoài ý nghĩa tra khóa, phải quy định timeout/lỗi mạng, quy tắc retry, độ bền ghi, mức nhất quán, quyền truy cập, cách tuần tự hóa, giới hạn kích thước và chính sách khi máy chủ không phản hồi. Ít nhất ba yếu tố trong số này là những cam kết cần thiết tùy ứng dụng.

**Bài 16.** Tách tìm kiếm và gửi email ngăn việc **chỉ đọc danh sách** lại tạo tác dụng phụ gửi email. Nếu muốn mỗi đơn chỉ được nhắc một lần trong môi trường mạng/đa tiến trình, cần thêm định danh/idempotency, lưu trạng thái gửi, quản lý retry và khả năng hồi phục khi phản hồi bị mất; không thể dựa vào mỗi việc “gọi hàm một lần” để bảo đảm hiệu ứng chính xác một lần.

**Bài 17.** Ví dụ trong `shop/__init__.py` viết `from .pricing import calculate_total` và `__all__ = ["calculate_total"]`. Người gọi dùng `from shop import calculate_total` sẽ không cần biết file con. Nếu đổi `pricing.py` sang nơi khác, cần sửa **re-export nội bộ** để cấp package vẫn có tên và ngữ nghĩa `calculate_total` cũ.

**Bài 18.** Có thể đáng bổ sung `load_many` để giảm từ hàng nghìn round trip xuống ít request hơn nếu backend hỗ trợ. Nhưng phải mô tả: kết quả có giữ thứ tự ID không, ID thiếu được biểu diễn ra sao, ID trùng có được giữ, lỗi từng phần thế nào, giới hạn batch và việc phân trang/chia lô. Cần đo chi phí và kiểm tra tính đúng chứ không chỉ tối thiểu hóa số request.

## 21. Checklist khi thiết kế và sử dụng mô-đun

Trước khi công bố hoặc thay đổi một module, hãy tự trả lời:

1. **Trách nhiệm của module có rõ không?** Những hàm bên trong có liên quan tới cùng một khái niệm hay đang gộp quá nhiều vai trò?
2. **Người gọi cần biết những tên nào?** Có thể giảm bề mặt API mà vẫn phục vụ đầy đủ nhu cầu không?
3. **Giao diện công khai được mô tả bằng gì?** Chữ ký, kiểu, đơn vị, tiền/hậu điều kiện, lỗi và tác dụng phụ đã đủ chưa?
4. **Những tên nào là nội bộ?** Có quy ước và tài liệu để người dùng không phụ thuộc vào chúng không?
5. **Các ràng buộc của Python/ngôn ngữ đang dùng là gì?** `__all__`, `export`, `public/private` có ý nghĩa chính xác nào và giới hạn nào?
6. **Module import có an toàn và ít tác dụng phụ không?** Có tự mở kết nối, ghi file hoặc gửi thông điệp ngay lúc import không?
7. **Phụ thuộc có đi theo chiều hợp lý không?** Có import vòng hoặc module cấp cao phụ thuộc trực tiếp cấu trúc riêng tư của module cấp thấp không?
8. **Có cần tiêm phụ thuộc không?** Có nguồn dữ liệu/mạng cần thay trong test hoặc trong môi trường triển khai khác không?
9. **Có thể giữ phần tính toán thuần túy tách khỏi I/O không?** Mô-đun nào sở hữu vòng đời tài nguyên?
10. **Thay cài đặt có giữ kết quả, lỗi và hiệu ứng không?** Có thay thứ tự, đơn vị, tính nhất quán hoặc hành vi với đầu vào rỗng không?
11. **Có thay đổi tương thích ngược không?** Lời gọi theo vị trí, tham số mặc định, loại ngoại lệ và kiểu trả về có thay đổi không?
12. **Giao diện có chi phí phù hợp không?** Có tạo quá nhiều round trip, bản sao dữ liệu hoặc lời gọi nhỏ không cần thiết?
13. **Hợp đồng phi chức năng nào là bắt buộc?** Thời gian, giới hạn kích thước, đồng thời, an toàn dữ liệu và tính bền vững?
14. **Test có dựa trên hành vi công khai không?** Có ca rỗng, biên, lỗi và các thuộc tính quan trọng không?
15. **Phần hạ tầng đã được kiểm thử tích hợp chưa?** Database, mạng, timeout và transaction cần phép thử khác với hàm thuần túy.
16. **Tài liệu có nêu điều không được bảo đảm không?** Ví dụ thứ tự khi bằng ưu tiên, an toàn nhiều luồng hoặc trạng thái khi mạng mất phản hồi.
17. **Phiên bản và quy trình chuyển đổi đã rõ chưa?** Khi thay đổi public API, người sử dụng có hướng dẫn chuyển đổi và thời gian chuẩn bị không?
18. **Có thể thay cách cài đặt mà không sửa mọi người gọi không?** Đây là phép thử thực dụng của một ranh giới trừu tượng tốt.

### Bảng ghi nhớ cuối bài

| Câu hỏi | Giao diện công khai | Chi tiết nội bộ |
| --- | --- | --- |
| Người dùng gọi gì? | Tên hàm, tham số, kiểu và kết quả | Hàm trợ giúp, biến cục bộ |
| Điều gì phải đúng? | Hợp đồng giá trị, lỗi, tác dụng phụ | Thuật toán duy trì các bất biến |
| Khi đổi thuật toán? | Lý tưởng là không cần đổi ở bên gọi | Có thể đổi vòng lặp, dữ liệu, chiến lược |
| Khi đổi database? | Giữ hợp đồng Repository nếu khả thi | Đổi driver, SQL, pool, cấu trúc bảng |
| Khi tối ưu hiệu năng? | Giữ mọi bảo đảm được cam kết | Thay cache, batch, indexing, bố trí bộ nhớ |
| Khi nâng phiên bản? | Công bố thay đổi phá vỡ và cách chuyển đổi | Có thể refactor nhiều lần không công bố từng biến |
| Khi kiểm thử? | Contract tests kiểm tra hành vi từ bên ngoài | Unit tests có thể hỗ trợ kiểm chứng thuật toán |

**Mô-đun** giúp tổ chức phần mềm theo những trách nhiệm có thể hiểu và kiểm soát. **Giao diện công khai** cho phép các phần của hệ thống hợp tác trên những cam kết rõ ràng; **chi tiết nội bộ** là nơi có thể thay đổi cấu trúc dữ liệu, thuật toán, cơ chế tối ưu hoặc công nghệ lưu trữ. Ranh giới ấy phát huy giá trị khi người dùng không phải biết điều không thuộc hợp đồng, người cài đặt không phá hành vi đã cam kết và các phép kiểm thử có thể kiểm tra sự tương thích. Nhờ đó, chương trình vừa có khả năng thay đổi để phù hợp với thực tế, vừa giữ được **tính đúng, khả năng bảo trì và độ tin cậy** của toàn hệ thống.
